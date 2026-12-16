"""Round 13 async Unix-socket drivers (strict RESP2 framing, Lua, SORT, ListMix, HTTP SHA256, HTTP Mem+SHA256),
1 ms cpu.stat sampler, legacy APC_400ms, and arrival/occupancy-decoupled APC_rate live controller.
"""

from __future__ import annotations

import asyncio as aio
import contextlib
import json
import math
import os
import random
import shutil
import statistics
import subprocess
import threading
import time
from pathlib import Path

from cgroups import (
    add_pid_to_cgroup,
    read_proc_sched_stats,
    switch_child_arm,
)
from protocol import APC_400MS_CFG, APC_RATE_CFG


def resp_cmd(*args: str) -> bytes:
    parts = [f"*{len(args)}\r\n".encode("ascii")]
    for a in args:
        b = a.encode("utf-8")
        parts.append(f"${len(b)}\r\n".encode("ascii") + b + b"\r\n")
    return b"".join(parts)


async def read_resp_value(reader: aio.StreamReader):
    """Complete recursive RESP2 reply parser (+simple, -err, :int, $bulk, *array)."""
    line = await reader.readline()
    if not line:
        raise EOFError("Unexpected EOF reading RESP header")
    if not line.endswith(b"\r\n"):
        raise RuntimeError(f"Malformed RESP line terminator: {line!r}")
    prefix = line[:1]
    payload = line[1:-2]
    if prefix == b"+":
        return payload.decode("utf-8", errors="replace")
    if prefix == b"-":
        raise RuntimeError(f"Redis RESP error: {payload.decode('utf-8', errors='replace')}")
    if prefix == b":":
        return int(payload)
    if prefix == b"$":
        n = int(payload)
        if n == -1:
            return None
        data = await reader.readexactly(n)
        crlf = await reader.readexactly(2)
        if crlf != b"\r\n":
            raise RuntimeError("Missing CRLF after RESP bulk string")
        return data
    if prefix == b"*":
        count = int(payload)
        if count == -1:
            return None
        return [await read_resp_value(reader) for _ in range(count)]
    raise RuntimeError(f"Unknown RESP prefix {prefix!r} in line {line!r}")


def quantile_sorted(xs_sorted: list[float], q: float) -> float:
    if not xs_sorted:
        return 0.0
    if len(xs_sorted) == 1:
        return xs_sorted[0]
    pos = q * (len(xs_sorted) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(xs_sorted) - 1)
    frac = pos - lo
    return xs_sorted[lo] * (1.0 - frac) + xs_sorted[hi] * frac


def summarize_latencies_ms(lats_ms: list[float]) -> dict:
    if not lats_ms:
        return {"n": 0, "mean": 0.0, "p50": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0, "p999": 0.0, "max": 0.0}
    s = sorted(lats_ms)
    return {
        "n": len(s),
        "mean": round(sum(s) / len(s), 4),
        "p50": round(quantile_sorted(s, 0.50), 4),
        "p90": round(quantile_sorted(s, 0.90), 4),
        "p95": round(quantile_sorted(s, 0.95), 4),
        "p99": round(quantile_sorted(s, 0.99), 4),
        "p999": round(quantile_sorted(s, 0.999), 4),
        "max": round(s[-1], 4),
    }


def _pin_affinity_cpu0() -> None:
    if hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {0})
        except OSError:
            pass


class CpuStatSampler:
    """Samples child (and optional parent) cpu.stat at ~1 ms resolution from CPU 1."""

    def __init__(self, child_dir: Path | None, parent_dir: Path | None, ref_ns: int, interval_s: float = 0.001) -> None:
        self.child_dir = child_dir
        self.parent_dir = parent_dir
        self.ref_ns = ref_ns
        self.interval_s = interval_s
        self.samples: list[tuple[int, int, int, int, int, int, int, int, int]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, pin_cpu: int | None = None) -> None:
        if self.child_dir is None:
            return
        self._thread = threading.Thread(target=self._run, args=(pin_cpu,), daemon=True)
        self._thread.start()

    def _run(self, pin_cpu: int | None) -> None:
        if pin_cpu is not None and hasattr(os, "sched_setaffinity"):
            try:
                os.sched_setaffinity(0, {pin_cpu})
            except OSError:
                pass
        c_stat = self.child_dir / "cpu.stat"
        p_stat = (self.parent_dir / "cpu.stat") if self.parent_dir is not None else None
        next_t = time.monotonic_ns()
        step_ns = int(self.interval_s * 1e9)
        while not self._stop.is_set():
            ts = time.monotonic_ns()
            try:
                cs = {}
                for ln in c_stat.read_text(encoding="utf-8").splitlines():
                    k, v = ln.split()
                    cs[k] = int(v)
                ps_thr, ps_us = 0, 0
                if p_stat is not None:
                    for ln in p_stat.read_text(encoding="utf-8").splitlines():
                        k, v = ln.split()
                        if k == "nr_throttled":
                            ps_thr = int(v)
                        elif k == "throttled_usec":
                            ps_us = int(v)
                self.samples.append((
                    ts - self.ref_ns,
                    cs.get("usage_usec", 0),
                    cs.get("nr_periods", 0),
                    cs.get("nr_throttled", 0),
                    cs.get("throttled_usec", 0),
                    cs.get("nr_bursts", 0),
                    cs.get("burst_usec", 0),
                    ps_thr,
                    ps_us,
                ))
            except OSError:
                break
            next_t += step_ns
            rem = (next_t - time.monotonic_ns()) / 1e9
            if rem > 0.0001:
                time.sleep(rem)
            else:
                next_t = time.monotonic_ns()

    def stop(self) -> list[tuple[int, int, int, int, int, int, int, int, int]]:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        return self.samples


@contextlib.contextmanager
def managed_redis_server(sock_path: Path, cgroup_ctx: dict, cgroup_key: str = "child", pin_cpu0: bool = True, stats_out: dict | None = None):
    redis_bin = shutil.which("redis-server")
    if not redis_bin:
        raise RuntimeError("redis-server not found in PATH")
    if sock_path.exists():
        sock_path.unlink()
    cmd = [
        redis_bin,
        "--port", "0",
        "--unixsocket", str(sock_path),
        "--unixsocketperm", "700",
        "--save", "",
        "--appendonly", "no",
        "--protected-mode", "no",
        "--daemonize", "no",
    ]
    preexec = _pin_affinity_cpu0 if pin_cpu0 else None
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, preexec_fn=preexec)
    try:
        add_pid_to_cgroup(cgroup_ctx, proc.pid, key=cgroup_key)
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                raise RuntimeError(f"redis-server exited early ({proc.returncode}): {err}")
            if sock_path.exists():
                break
            time.sleep(0.02)
        else:
            raise RuntimeError("timed out waiting for redis Unix socket")
        yield proc
    finally:
        if stats_out is not None and proc.poll() is None:
            stats_out.update(read_proc_sched_stats(proc.pid))
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3.0)
        if sock_path.exists():
            sock_path.unlink()


@contextlib.contextmanager
def managed_http_server(
    binary_path: Path,
    sock_path: Path,
    rounds: int,
    cgroup_ctx: dict,
    mem_kb: int = 0,
    mem_touches: int = 0,
    pin_cpu0: bool = True,
    stats_out: dict | None = None,
):
    if sock_path.exists():
        sock_path.unlink()
    cmd = [str(binary_path), "--unix", str(sock_path), "--rounds", str(rounds)]
    if mem_kb > 0:
        cmd.extend(["--mem-kb", str(mem_kb), "--mem-touches", str(mem_touches)])
    preexec = _pin_affinity_cpu0 if pin_cpu0 else None
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, preexec_fn=preexec)
    try:
        add_pid_to_cgroup(cgroup_ctx, proc.pid)
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                raise RuntimeError(f"http_work exited early ({proc.returncode}): {err}")
            if sock_path.exists():
                break
            time.sleep(0.02)
        else:
            raise RuntimeError("timed out waiting for http_work Unix socket")
        yield proc
    finally:
        if stats_out is not None and proc.poll() is None:
            stats_out.update(read_proc_sched_stats(proc.pid))
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3.0)
        if sock_path.exists():
            sock_path.unlink()


class WorkloadAdapter:
    """Uniform async connection setup, request emission, and verified reply framing (RESP2 + HTTP/1.1)."""

    def __init__(
        self,
        kind: str,
        sort_n: int = 512,
        mix_k: int = 64,
        http_rounds: int = 200,
        mem_touches: int = 96,
    ) -> None:
        self.kind = kind
        self.sort_n = sort_n
        self.mix_k = mix_k
        self.http_rounds = http_rounds
        self.mem_touches = mem_touches
        self._expected_redis_line: bytes | None = None
        self._fixed_cmd: bytes | None = None
        if kind in ("http_c", "http_mem"):
            payload = {"id": 1, "rounds": http_rounds, "payload": "r13"}
            if kind == "http_mem":
                payload["mem_touches"] = mem_touches
            body = json.dumps(payload).encode("ascii")
            hdr = (
                f"POST /compute HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
                f"Content-Length: {len(body)}\r\nConnection: keep-alive\r\n\r\n"
            ).encode("ascii")
            self._fixed_cmd = hdr + body

    async def prepare(self, sock_path: Path) -> None:
        r, w = await aio.open_unix_connection(str(sock_path))
        try:
            if self.kind == "redis_lua":
                script = "local t=0 for i=1,10000 do t=t+i end return t"
                w.write(resp_cmd("SCRIPT", "LOAD", script))
                await w.drain()
                sha_b = await read_resp_value(r)
                sha = sha_b.decode("ascii") if isinstance(sha_b, bytes) else str(sha_b)
                self._fixed_cmd = resp_cmd("EVALSHA", sha, "0")
                self._expected_redis_line = b":50005000\r\n"
            elif self.kind == "redis_sort":
                w.write(resp_cmd("DEL", "r13:list", "r13:out"))
                await w.drain()
                await read_resp_value(r)
                rng = random.Random(13042)
                vals = [str(rng.randrange(1000000)) for _ in range(self.sort_n)]
                for idx in range(0, len(vals), 256):
                    w.write(resp_cmd("RPUSH", "r13:list", *vals[idx : idx + 256]))
                    await w.drain()
                    await read_resp_value(r)
                self._fixed_cmd = resp_cmd("SORT", "r13:list", "STORE", "r13:out")
                self._expected_redis_line = f":{self.sort_n}\r\n".encode("ascii")
                w.write(self._fixed_cmd)
                await w.drain()
                res = await read_resp_value(r)
                if res != self.sort_n:
                    raise RuntimeError(f"SORT precheck got {res} != {self.sort_n}")
            elif self.kind == "redis_mix":
                # Native Redis memory/pointer/I/O mix: LPUSH + LTRIM + multi-bulk LRANGE (complete RESP2 array)
                w.write(resp_cmd("DEL", "r13:mix"))
                await w.drain()
                await read_resp_value(r)
                payload_item = "x" * 128
                init_vals = [payload_item] * max(32, self.mix_k)
                w.write(resp_cmd("RPUSH", "r13:mix", *init_vals))
                await w.drain()
                await read_resp_value(r)
                keep_idx = max(16, self.mix_k - 1)
                self._fixed_cmd = (
                    resp_cmd("LPUSH", "r13:mix", payload_item)
                    + resp_cmd("LTRIM", "r13:mix", "0", str(keep_idx))
                    + resp_cmd("LRANGE", "r13:mix", "0", str(keep_idx))
                )
                w.write(self._fixed_cmd)
                await w.drain()
                r1 = await read_resp_value(r)
                r2 = await read_resp_value(r)
                r3 = await read_resp_value(r)
                if not isinstance(r1, int) or r2 != "OK" or not isinstance(r3, list) or len(r3) == 0:
                    raise RuntimeError(f"redis_mix precheck failed: {(r1, r2, type(r3))}")
            elif self.kind in ("http_c", "http_mem"):
                w.write(b"GET /healthz HTTP/1.1\r\nHost: localhost\r\n\r\n")
                await w.drain()
                body = await self.read_http_body(r)
                parsed = json.loads(body.decode("ascii"))
                if not parsed.get("ok"):
                    raise RuntimeError(f"HTTP /healthz failed: {body!r}")
            else:
                raise ValueError(f"Unknown workload kind: {self.kind}")
        finally:
            w.close()
            await w.wait_closed()

    def build_request(self, req_id: int) -> bytes:
        assert self._fixed_cmd is not None
        return self._fixed_cmd

    @staticmethod
    async def read_http_body(reader: aio.StreamReader) -> bytes:
        hdr = await reader.readuntil(b"\r\n\r\n")
        cl = -1
        for line in hdr.split(b"\r\n")[1:]:
            if line.lower().startswith(b"content-length:"):
                cl = int(line.split(b":", 1)[1].strip())
                break
        if cl < 0:
            raise RuntimeError(f"HTTP response missing Content-Length: {hdr!r}")
        return await reader.readexactly(cl)

    async def read_reply(self, reader: aio.StreamReader) -> None:
        if self.kind in ("redis_lua", "redis_sort"):
            line = await reader.readline()
            if line != self._expected_redis_line:
                raise RuntimeError(f"{self.kind} bad reply {line!r} != {self._expected_redis_line!r}")
        elif self.kind == "redis_mix":
            r1 = await read_resp_value(reader)
            r2 = await read_resp_value(reader)
            r3 = await read_resp_value(reader)
            if not isinstance(r1, int) or r2 != "OK" or not isinstance(r3, list):
                raise RuntimeError(f"redis_mix malformed multi-reply: {(r1, r2, type(r3))}")
        elif self.kind in ("http_c", "http_mem"):
            body = await self.read_http_body(reader)
            if not body.startswith(b'{"ok":true'):
                raise RuntimeError(f"{self.kind} bad reply body: {body!r}")


class Apc400Controller:
    """Legacy Round 11/12 latency-threshold controller kept as side-by-side aliasing baseline."""

    def __init__(self, baseline_closed_p99_ms: float | None, initial: str = "H5") -> None:
        self.cfg = APC_400MS_CFG
        self.current = initial
        self.baseline = baseline_closed_p99_ms
        self.candidate: str | None = None
        self.confirm_count = 0
        self.cooldown = 0
        self.bad_closed = 0

    def step(self, n: int, q99_ms: float, duration_s: float) -> tuple[str, dict]:
        rps = n / max(duration_s, 1e-6)
        unsafe = False
        desired = self.current
        rollback = False

        if self.current == self.cfg["fixed"]:
            inferred_mode = (
                "burst"
                if (rps <= self.cfg["burst_rps_ceiling"] and q99_ms >= self.cfg["burst_p99_threshold_ms"])
                else "closed"
            )
        else:
            inferred_mode = "burst" if (rps <= self.cfg["burst_rps_ceiling"] and q99_ms < 45.0) else "closed"
            unsafe_thresh = max(35.0, (self.baseline or 12.0) * self.cfg["closed_unsafe_factor"])
            if inferred_mode == "closed" and q99_ms > unsafe_thresh:
                unsafe = True

        target = "H100" if inferred_mode == "burst" else self.cfg["fixed"]
        if unsafe:
            self.bad_closed += 1
            if self.bad_closed >= 2:
                desired = self.cfg["fixed"]
                rollback = True
                self.candidate = None
                self.confirm_count = 0
                self.cooldown = self.cfg["rollback_cooldown"]
                self.bad_closed = 0
        else:
            self.bad_closed = 0
            if self.cooldown > 0:
                self.cooldown -= 1
            elif target != self.current:
                if self.candidate == target:
                    self.confirm_count += 1
                else:
                    self.candidate = target
                    self.confirm_count = 1
                if self.confirm_count >= self.cfg["confirm_windows"]:
                    desired = target
                    self.candidate = None
                    self.confirm_count = 0
                    self.cooldown = self.cfg["switch_cooldown"]
            else:
                self.candidate = None
                self.confirm_count = 0

        prev = self.current
        switched = desired != prev
        self.current = desired
        return desired, {
            "previous": prev,
            "target": desired,
            "rps": round(rps, 2),
            "q99_ms": round(q99_ms, 4),
            "unsafe": unsafe,
            "switched": switched,
            "rollback": rollback,
            "inferred_mode": inferred_mode,
        }


class ApcRateLiveController:
    """Rate-and-occupancy-decoupled online controller (Round 13).

    Fixes BOTH Round 12 q99<45ms classifier aliasing AND B7 CPU-throttled comp_rps blindness:
    - Classifies burst vs. continuous closed saturation primarily from offered sub-slot occupancy
      (fraction of 20 ms slots with arrivals or active in-flight demand) and sub-slot dispersion (slot_cv),
      backed by offered arrival rate (sched_rps) rather than completion rate alone.
    - Never uses static latency bounds inside burst mode to force H100->H5 rollbacks; reserves fast
      closed-mode exit strictly for true continuous-occupancy or high-rate saturation invariants.
    """

    def __init__(self, confirm_windows: int = 1, initial: str = "H5") -> None:
        self.cfg = APC_RATE_CFG
        self.confirm_windows = confirm_windows
        self.current = initial
        self.candidate: str | None = None
        self.confirm_count = 0
        self.cooldown = 0

    def step(
        self,
        n_completed: int,
        n_offered: int,
        active_slot_frac: float,
        slot_cv: float,
        q99_ms: float,
        duration_s: float,
    ) -> tuple[str, dict]:
        comp_rps = n_completed / max(duration_s, 1e-6)
        sched_rps = n_offered / max(duration_s, 1e-6)
        desired = self.current
        rollback = False

        # Continuous closed saturation occupies >=85% of 20ms sub-slots (or drives high offered rate >4200 rps),
        # even if server CPU quota throttles completion rate comp_rps down below 3800 rps!
        if active_slot_frac >= self.cfg["closed_min_active_frac"] or sched_rps >= self.cfg["closed_rps_floor"]:
            inferred_mode = "closed"
        elif active_slot_frac <= self.cfg["burst_max_active_frac"] and sched_rps <= self.cfg["burst_rps_ceiling"]:
            inferred_mode = "burst"
        elif slot_cv >= 1.0 and sched_rps <= self.cfg["burst_rps_ceiling"]:
            inferred_mode = "burst"
        else:
            inferred_mode = "burst" if self.current == "H100" else "closed"

        target = "H100" if inferred_mode == "burst" else self.cfg["fixed"]

        # Asymmetric safety exit: if closed saturation hits while running coarse H100, immediately exit to H5
        if self.current == "H100" and inferred_mode == "closed":
            desired = self.cfg["fixed"]
            rollback = True
            self.candidate = None
            self.confirm_count = 0
            self.cooldown = self.cfg["rollback_cooldown"]
        else:
            if self.cooldown > 0:
                self.cooldown -= 1
            elif target != self.current:
                if self.candidate == target:
                    self.confirm_count += 1
                else:
                    self.candidate = target
                    self.confirm_count = 1
                if self.confirm_count >= self.confirm_windows:
                    desired = target
                    self.candidate = None
                    self.confirm_count = 0
                    self.cooldown = (
                        self.cfg["switch_cooldown_1w"] if self.confirm_windows == 1 else self.cfg["switch_cooldown_2w"]
                    )
            else:
                self.candidate = None
                self.confirm_count = 0

        prev = self.current
        switched = desired != prev
        self.current = desired
        return desired, {
            "previous": prev,
            "target": desired,
            "sched_rps": round(sched_rps, 2),
            "comp_rps": round(comp_rps, 2),
            "active_slot_frac": round(active_slot_frac, 4),
            "slot_cv": round(slot_cv, 4),
            "q99_ms": round(q99_ms, 4),
            "switched": switched,
            "rollback": rollback,
            "inferred_mode": inferred_mode,
        }


def build_burst_schedule_ns(
    total_s: float,
    arrival: str,
    jitter_seed: int,
    offset_us: int,
    reqs_per_frame: int = 600,
    frame_ms: int = 200,
    burst_ms: int = 40,
) -> list[int]:
    """Generate sorted scheduled arrival offsets (ns from stage start) for burst/jitter schedules."""
    n_frames = int(round(total_s * 1000.0 / frame_ms))
    frame_ns = frame_ms * 1_000_000
    burst_ns = burst_ms * 1_000_000
    rng = random.Random(jitter_seed)
    phase_shift_ns = (offset_us % frame_ms) * 1000 if not arrival.startswith("jitter") else 0

    sched: list[int] = []
    for f in range(n_frames):
        if arrival == "periodic_200ms":
            base = f * frame_ns + phase_shift_ns
            if base + burst_ns > int(total_s * 1e9):
                base = f * frame_ns
        elif arrival == "jitter_200ms_pm50ms":
            center = f * frame_ns + 50_000_000
            jitter = rng.randint(-50_000_000, 50_000_000)
            base = max(0, min(int(total_s * 1e9) - burst_ns - 1_000_000, center + jitter))
        else:
            raise ValueError(f"Unknown arrival mode: {arrival}")
        for i in range(reqs_per_frame):
            sched.append(base + (2 * i + 1) * burst_ns // (2 * reqs_per_frame))
    return sched


async def run_burst_stage(
    sock_path: Path,
    adapter: WorkloadAdapter,
    warm_s: float,
    meas_s: float,
    arrival: str,
    jitter_seed: int,
    offset_us: int,
    n_conns: int = 16,
    reqs_per_frame: int = 600,
    sampler: CpuStatSampler | None = None,
) -> dict:
    """Execute open-loop burst stage recording both scheduled arrival rate and completion rate."""
    conns = [await aio.open_unix_connection(str(sock_path)) for _ in range(n_conns)]
    try:
        if warm_s > 0:
            warm_sched = build_burst_schedule_ns(warm_s, "periodic_200ms", jitter_seed + 1, 0, reqs_per_frame=reqs_per_frame)
            t0_w = time.monotonic_ns() + 20_000_000

            async def _warm_conn(k: int) -> None:
                r, w = conns[k]
                sem = aio.Semaphore(64)
                in_flight_cnt = 0
                cond = aio.Condition()
                finished_sending = False

                async def _rx() -> None:
                    nonlocal in_flight_cnt
                    while True:
                        async with cond:
                            await cond.wait_for(lambda: in_flight_cnt > 0 or finished_sending)
                            if in_flight_cnt == 0 and finished_sending:
                                return
                        await adapter.read_reply(r)
                        sem.release()
                        async with cond:
                            in_flight_cnt -= 1
                            cond.notify_all()

                rx_task = aio.create_task(_rx())
                for idx in range(k, len(warm_sched), n_conns):
                    target = t0_w + warm_sched[idx]
                    while time.monotonic_ns() < target:
                        rem_s = (target - time.monotonic_ns()) / 1e9
                        if rem_s > 0.0005:
                            await aio.sleep(rem_s - 0.0002)
                        else:
                            await aio.sleep(0)
                    await sem.acquire()
                    async with cond:
                        in_flight_cnt += 1
                        cond.notify_all()
                    w.write(adapter.build_request(idx))
                    await w.drain()
                async with cond:
                    finished_sending = True
                    cond.notify_all()
                await rx_task

            await aio.gather(*(_warm_conn(k) for k in range(n_conns)))

        meas_sched = build_burst_schedule_ns(meas_s, arrival, jitter_seed, offset_us, reqs_per_frame=reqs_per_frame)
        ref_ns = time.monotonic_ns() + 30_000_000
        if sampler is not None:
            sampler.ref_ns = ref_ns
            sampler.start(pin_cpu=1)

        records: list[tuple[int, int, int, int, int]] = []

        async def _meas_conn(k: int) -> None:
            r, w = conns[k]
            sem = aio.Semaphore(64)
            pending: list[tuple[int, int, int]] = []
            finished_sending = False
            cond = aio.Condition()

            async def _rx() -> None:
                while True:
                    async with cond:
                        await cond.wait_for(lambda: len(pending) > 0 or finished_sending)
                        if not pending and finished_sending:
                            return
                        idx_i, a_ns, s_ns = pending.pop(0)
                    await adapter.read_reply(r)
                    d_ns = time.monotonic_ns() - ref_ns
                    sem.release()
                    records.append((k, idx_i, a_ns, s_ns, d_ns))

            rx_task = aio.create_task(_rx())
            for idx in range(k, len(meas_sched), n_conns):
                a_ns = meas_sched[idx]
                target = ref_ns + a_ns
                while time.monotonic_ns() < target:
                    rem_s = (target - time.monotonic_ns()) / 1e9
                    if rem_s > 0.0004:
                        await aio.sleep(rem_s - 0.00015)
                    else:
                        await aio.sleep(0)
                await sem.acquire()
                s_ns = time.monotonic_ns() - ref_ns
                async with cond:
                    pending.append((idx, a_ns, s_ns))
                    cond.notify_all()
                w.write(adapter.build_request(idx))
                await w.drain()
            async with cond:
                finished_sending = True
                cond.notify_all()
            await rx_task

        await aio.gather(*(_meas_conn(k) for k in range(n_conns)))
        samples = sampler.stop() if sampler is not None else []
        lats_ms = [(d - a) / 1e6 for (_, _, a, _, d) in records]
        disp_ms = [max(0, s - a) / 1e6 for (_, _, a, s, _) in records]
        resp_ms = [(d - s) / 1e6 for (_, _, _, s, d) in records]
        return {
            "mode": "burst",
            "n": len(records),
            "sched_n": len(meas_sched),
            "sched_rps": round(len(meas_sched) / meas_s, 3),
            "comp_rps": round(len(records) / meas_s, 3),
            "rps": round(len(records) / meas_s, 3),
            "latency": summarize_latencies_ms(lats_ms),
            "dispatch": summarize_latencies_ms(disp_ms),
            "response": summarize_latencies_ms(resp_ms),
            "records": records,
            "timeline": samples,
        }
    finally:
        for _, w in conns:
            w.close()
        for _, w in conns:
            try:
                await w.wait_closed()
            except Exception:
                pass


async def run_closed_stage(
    sock_path: Path,
    adapter: WorkloadAdapter,
    warm_s: float,
    meas_s: float,
    n_conns: int = 16,
) -> dict:
    """Execute closed-loop saturation stage recording offered & completed metrics."""
    conns = [await aio.open_unix_connection(str(sock_path)) for _ in range(n_conns)]
    try:
        if warm_s > 0:
            warm_end = time.monotonic_ns() + int(warm_s * 1e9)

            async def _warm_closed(k: int) -> None:
                r, w = conns[k]
                cmd = adapter.build_request(k)
                while time.monotonic_ns() < warm_end:
                    w.write(cmd)
                    await w.drain()
                    await adapter.read_reply(r)

            await aio.gather(*(_warm_closed(k) for k in range(n_conns)))

        ref_ns = time.monotonic_ns()
        meas_end = ref_ns + int(meas_s * 1e9)
        records: list[tuple[int, int, int, int, int]] = []

        async def _meas_closed(k: int) -> None:
            r, w = conns[k]
            idx = 0
            while True:
                s_ns = time.monotonic_ns() - ref_ns
                if ref_ns + s_ns >= meas_end:
                    break
                w.write(adapter.build_request(idx))
                await w.drain()
                await adapter.read_reply(r)
                d_ns = time.monotonic_ns() - ref_ns
                records.append((k, idx, s_ns, s_ns, d_ns))
                idx += 1

        await aio.gather(*(_meas_closed(k) for k in range(n_conns)))
        lats_ms = [(d - s) / 1e6 for (_, _, _, s, d) in records]
        return {
            "mode": "closed",
            "n": len(records),
            "sched_n": len(records),
            "sched_rps": round(len(records) / meas_s, 3),
            "comp_rps": round(len(records) / meas_s, 3),
            "rps": round(len(records) / meas_s, 3),
            "latency": summarize_latencies_ms(lats_ms),
            "dispatch": summarize_latencies_ms([0.0]),
            "response": summarize_latencies_ms(lats_ms),
            "records": records,
        }
    finally:
        for _, w in conns:
            w.close()
        for _, w in conns:
            try:
                await w.wait_closed()
            except Exception:
                pass


async def run_clive_rate(
    sock_path: Path,
    adapter: WorkloadAdapter,
    cfg: dict,
    cgroup_ctx: dict,
    baseline_closed_p99_ms: float | None = None,
    n_conns: int = 16,
) -> dict:
    """Execute 4-stage alternating burst/closed run comparing live APC_rate_1w/2w vs APC_400ms vs H5/H100."""
    conns = [await aio.open_unix_connection(str(sock_path)) for _ in range(n_conns)]
    arm_name = cfg["arm"]
    controller = None
    if arm_name == "APC_400ms":
        controller = Apc400Controller(baseline_closed_p99_ms)
    elif arm_name == "APC_rate_2w":
        controller = ApcRateLiveController(confirm_windows=2)
    elif arm_name == "APC_rate_1w":
        controller = ApcRateLiveController(confirm_windows=1)

    window_ns = APC_RATE_CFG["window_ms"] * 1_000_000
    n_slots = APC_RATE_CFG["n_slots"]
    slot_ns = window_ns // n_slots
    stage_ns = int(cfg["stage_s"] * 1e9)
    n_stages = len(cfg["stages"])
    per_stage_wins = int(round(cfg["stage_s"] * 1000.0 / APC_RATE_CFG["window_ms"]))
    total_wins = n_stages * per_stage_wins

    try:
        if cfg["warm_s"] > 0:
            warm_sched = build_burst_schedule_ns(cfg["warm_s"], "periodic_200ms", cfg["jitter_seed"] + 7, 0)
            t0_w = time.monotonic_ns() + 20_000_000

            async def _warm(k: int) -> None:
                r, w = conns[k]
                sem = aio.Semaphore(64)
                in_flight = 0
                finished = False
                cond = aio.Condition()

                async def _rx() -> None:
                    nonlocal in_flight
                    while True:
                        async with cond:
                            await cond.wait_for(lambda: in_flight > 0 or finished)
                            if in_flight == 0 and finished:
                                return
                        await adapter.read_reply(r)
                        sem.release()
                        async with cond:
                            in_flight -= 1
                            cond.notify_all()

                rx = aio.create_task(_rx())
                for idx in range(k, len(warm_sched), n_conns):
                    tgt = t0_w + warm_sched[idx]
                    while time.monotonic_ns() < tgt:
                        rem = (tgt - time.monotonic_ns()) / 1e9
                        if rem > 0.0004:
                            await aio.sleep(rem - 0.00015)
                        else:
                            await aio.sleep(0)
                    await sem.acquire()
                    async with cond:
                        in_flight += 1
                        cond.notify_all()
                    w.write(adapter.build_request(idx))
                    await w.drain()
                async with cond:
                    finished = True
                    cond.notify_all()
                await rx

            await aio.gather(*(_warm(k) for k in range(n_conns)))

        ref_ns = time.monotonic_ns() + 50_000_000
        stage_records: list[list[tuple[int, int, int, int, int]]] = [[] for _ in range(n_stages)]
        win_lats: list[list[float]] = [[] for _ in range(total_wins)]
        win_offered: list[int] = [0 for _ in range(total_wins)]
        win_slots: list[list[int]] = [[0] * n_slots for _ in range(total_wins)]
        win_rows: list[dict] = []

        def _mark_offer(ts_rel_ns: int) -> None:
            if 0 <= ts_rel_ns < total_wins * window_ns:
                gw = ts_rel_ns // window_ns
                sl = min(n_slots - 1, (ts_rel_ns % window_ns) // slot_ns)
                win_offered[gw] += 1
                win_slots[gw][sl] += 1

        async def _worker(k: int) -> None:
            r, w = conns[k]
            for stg_idx, label in enumerate(cfg["stages"]):
                origin = stg_idx * stage_ns
                if label == "burst":
                    sched = build_burst_schedule_ns(cfg["stage_s"], "periodic_200ms", cfg["jitter_seed"] + stg_idx, cfg["offset_us"])
                    sem = aio.Semaphore(64)
                    pending: list[tuple[int, int, int]] = []
                    finished = False
                    cond = aio.Condition()

                    async def _rx() -> None:
                        while True:
                            async with cond:
                                await cond.wait_for(lambda: len(pending) > 0 or finished)
                                if not pending and finished:
                                    return
                                idx_i, a_abs, s_rel = pending.pop(0)
                            await adapter.read_reply(r)
                            d_rel = time.monotonic_ns() - ref_ns
                            sem.release()
                            stage_records[stg_idx].append((k, idx_i, a_abs, s_rel, d_rel))
                            if 0 <= d_rel < total_wins * window_ns:
                                win_lats[d_rel // window_ns].append((d_rel - a_abs) / 1e6)

                    rx = aio.create_task(_rx())
                    for idx in range(k, len(sched), n_conns):
                        a_abs = origin + sched[idx]
                        tgt = ref_ns + a_abs
                        while time.monotonic_ns() < tgt:
                            rem = (tgt - time.monotonic_ns()) / 1e9
                            if rem > 0.0004:
                                await aio.sleep(rem - 0.00015)
                            else:
                                await aio.sleep(0)
                        await sem.acquire()
                        s_rel = time.monotonic_ns() - ref_ns
                        _mark_offer(s_rel)
                        async with cond:
                            pending.append((idx, a_abs, s_rel))
                            cond.notify_all()
                        w.write(adapter.build_request(idx))
                        await w.drain()
                    async with cond:
                        finished = True
                        cond.notify_all()
                    await rx
                else:
                    stg_end = ref_ns + (stg_idx + 1) * stage_ns
                    idx = 0
                    while True:
                        s_rel = time.monotonic_ns() - ref_ns
                        if ref_ns + s_rel >= stg_end:
                            break
                        _mark_offer(s_rel)
                        w.write(adapter.build_request(idx))
                        await w.drain()
                        await adapter.read_reply(r)
                        d_rel = time.monotonic_ns() - ref_ns
                        stage_records[stg_idx].append((k, idx, s_rel, s_rel, d_rel))
                        if 0 <= d_rel < total_wins * window_ns:
                            win_lats[d_rel // window_ns].append((d_rel - s_rel) / 1e6)
                        idx += 1

        async def _supervisor() -> None:
            win_s = APC_RATE_CFG["window_ms"] / 1000.0
            for gw in range(total_wins):
                due = ref_ns + (gw + 1) * window_ns
                while time.monotonic_ns() < due:
                    rem = (due - time.monotonic_ns()) / 1e9
                    if rem > 0.001:
                        await aio.sleep(rem - 0.0005)
                    else:
                        await aio.sleep(0)
                wakes_rel = time.monotonic_ns() - ref_ns
                delay_ns = max(0, wakes_rel - (gw + 1) * window_ns)
                lats = sorted(win_lats[gw])
                q99 = quantile_sorted(lats, 0.99)
                slot_counts = win_slots[gw]
                active_frac = sum(1 for c in slot_counts if c > 0) / n_slots
                mean_sc = sum(slot_counts) / n_slots
                slot_cv = (statistics.pstdev(slot_counts) / mean_sc) if mean_sc > 0 else 0.0
                n_off = win_offered[gw]
                stg_idx = gw // per_stage_wins
                lbl = cfg["stages"][stg_idx]

                if isinstance(controller, ApcRateLiveController):
                    desired, info = controller.step(len(lats), n_off, active_frac, slot_cv, q99, win_s)
                    cost_ns = switch_child_arm(cgroup_ctx, desired) if info["switched"] else 0
                    win_rows.append({
                        "stage": stg_idx,
                        "win_global": gw,
                        "win_local": gw % per_stage_wins,
                        "label": lbl,
                        "n": len(lats),
                        "n_offered": n_off,
                        "sched_rps": info["sched_rps"],
                        "comp_rps": info["comp_rps"],
                        "active_slot_frac": info["active_slot_frac"],
                        "slot_cv": info["slot_cv"],
                        "q99_ms": info["q99_ms"],
                        "previous": info["previous"],
                        "target": info["target"],
                        "switched": info["switched"],
                        "rollback": info["rollback"],
                        "inferred_mode": info["inferred_mode"],
                        "cost_ns": cost_ns,
                        "delay_ns": delay_ns,
                    })
                elif isinstance(controller, Apc400Controller):
                    desired, info = controller.step(len(lats), q99, win_s)
                    cost_ns = switch_child_arm(cgroup_ctx, desired) if info["switched"] else 0
                    win_rows.append({
                        "stage": stg_idx,
                        "win_global": gw,
                        "win_local": gw % per_stage_wins,
                        "label": lbl,
                        "n": len(lats),
                        "n_offered": n_off,
                        "sched_rps": round(n_off / win_s, 2),
                        "comp_rps": info["rps"],
                        "active_slot_frac": round(active_frac, 4),
                        "slot_cv": round(slot_cv, 4),
                        "q99_ms": info["q99_ms"],
                        "previous": info["previous"],
                        "target": info["target"],
                        "switched": info["switched"],
                        "rollback": info["rollback"],
                        "inferred_mode": info["inferred_mode"],
                        "cost_ns": cost_ns,
                        "delay_ns": delay_ns,
                    })
                else:
                    win_rows.append({
                        "stage": stg_idx,
                        "win_global": gw,
                        "win_local": gw % per_stage_wins,
                        "label": lbl,
                        "n": len(lats),
                        "n_offered": n_off,
                        "sched_rps": round(n_off / win_s, 2),
                        "comp_rps": round(len(lats) / win_s, 2),
                        "active_slot_frac": round(active_frac, 4),
                        "slot_cv": round(slot_cv, 4),
                        "q99_ms": round(q99, 4),
                        "previous": arm_name,
                        "target": arm_name,
                        "switched": False,
                        "rollback": False,
                        "inferred_mode": lbl,
                        "cost_ns": 0,
                        "delay_ns": delay_ns,
                    })

        await aio.gather(_supervisor(), *(_worker(k) for k in range(n_conns)))

        stage_summaries = []
        for stg_idx, lbl in enumerate(cfg["stages"]):
            recs = stage_records[stg_idx]
            origin = stg_idx * stage_ns
            lats_all = [(d - a) / 1e6 for (_, _, a, _, d) in recs]
            disp_all = [max(0, s - a) / 1e6 for (_, _, a, s, _) in recs]
            resp_all = [(d - s) / 1e6 for (_, _, _, s, d) in recs]
            # Steady >= 1.0 s within stage (isolates closed-to-burst transition drain seam cleanly alongside all)
            recs_steady = [r for r in recs if (r[2] - origin) >= 1_000_000_000]
            lats_st = [(d - a) / 1e6 for (_, _, a, _, d) in recs_steady]
            stage_summaries.append({
                "stage": stg_idx,
                "mode": lbl,
                "n": len(recs),
                "rps": round(len(recs) / cfg["stage_s"], 3),
                "latency": summarize_latencies_ms(lats_all),
                "steady_latency": summarize_latencies_ms(lats_st),
                "dispatch": summarize_latencies_ms(disp_all),
                "response": summarize_latencies_ms(resp_all),
            })

        return {
            "stage_summaries": stage_summaries,
            "stage_records": stage_records,
            "windows": win_rows,
        }
    finally:
        for _, w in conns:
            w.close()
        for _, w in conns:
            try:
                await w.wait_closed()
            except Exception:
                pass
