"""Async Unix-socket workload drivers (Redis Lua, native Redis SORT, C HTTP/1.1),
sub-second APC controller, and quantile/bootstrap helpers. Python 3.9+ stdlib only.
"""

from __future__ import annotations

import asyncio as aio
import contextlib
import json
import os
import random
import shutil
import statistics
import subprocess
import time
from pathlib import Path

from cgroups import add_pid_to_cgroup, read_cpu_stat, switch_child_arm
from protocol import APC_400MS_CFG


def resp_cmd(*args: str) -> bytes:
    parts = [f"*{len(args)}\r\n".encode("ascii")]
    for a in args:
        b = a.encode("utf-8")
        parts.append(f"${len(b)}\r\n".encode("ascii") + b + b"\r\n")
    return b"".join(parts)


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


@contextlib.contextmanager
def managed_redis_server(sock_path: Path, cgroup_ctx: dict, pin_cpu0: bool = True):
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
        add_pid_to_cgroup(cgroup_ctx, proc.pid)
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
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3.0)
        if sock_path.exists():
            sock_path.unlink()


@contextlib.contextmanager
def managed_http_server(binary_path: Path, sock_path: Path, rounds: int, cgroup_ctx: dict, pin_cpu0: bool = True):
    if sock_path.exists():
        sock_path.unlink()
    cmd = [str(binary_path), "--unix", str(sock_path), "--rounds", str(rounds)]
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
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3.0)
        if sock_path.exists():
            sock_path.unlink()


class WorkloadAdapter:
    """Uniform async connection setup, request emission, and verified reply framing."""

    def __init__(self, kind: str, sort_n: int = 512, http_rounds: int = 200) -> None:
        self.kind = kind
        self.sort_n = sort_n
        self.http_rounds = http_rounds
        self._expected_redis_line: bytes | None = None
        self._fixed_cmd: bytes | None = None
        if kind == "http_c":
            body = json.dumps({"id": 1, "rounds": http_rounds, "payload": "r12"}).encode("ascii")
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
                hdr = await r.readline()
                if hdr != b"$40\r\n":
                    raise RuntimeError(f"Unexpected SCRIPT LOAD hdr: {hdr!r}")
                sha = (await r.readline()).strip().decode("ascii")
                self._fixed_cmd = resp_cmd("EVALSHA", sha, "0")
                self._expected_redis_line = b":50005000\r\n"
            elif self.kind == "redis_sort":
                # Reset and load deterministic list of pseudo-random integer strings
                w.write(resp_cmd("DEL", "r12:list", "r12:out"))
                await w.drain()
                await r.readline()
                rng = random.Random(12042)
                vals = [str(rng.randrange(1000000)) for _ in range(self.sort_n)]
                chunk = 256
                for idx in range(0, len(vals), chunk):
                    w.write(resp_cmd("RPUSH", "r12:list", *vals[idx : idx + chunk]))
                    await w.drain()
                    line = await r.readline()
                    if not line.startswith(b":"):
                        raise RuntimeError(f"RPUSH unexpected reply: {line!r}")
                # Verify SORT STORE single-line integer reply before formal measurement
                self._fixed_cmd = resp_cmd("SORT", "r12:list", "STORE", "r12:out")
                self._expected_redis_line = f":{self.sort_n}\r\n".encode("ascii")
                w.write(self._fixed_cmd)
                await w.drain()
                check = await r.readline()
                if check != self._expected_redis_line:
                    raise RuntimeError(f"SORT precheck expected {self._expected_redis_line!r}, got {check!r}")
            elif self.kind == "http_c":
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
        elif self.kind == "http_c":
            body = await self.read_http_body(reader)
            if not body.startswith(b'{"ok":true'):
                raise RuntimeError(f"http_c bad reply body: {body!r}")


class Apc400Controller:
    """400 ms sub-second hysteresis controller matching Round 11 Selector logic."""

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

        # In 400 ms (2 x 200 ms burst frames) windows, burst stays at ~3000 rps <= 3400 ceiling,
        # whereas saturated closed reaches >4500 rps (or stalls >=45 ms under H100).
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


def build_burst_schedule_ns(
    total_s: float,
    arrival: str,
    jitter_seed: int,
    offset_us: int,
    reqs_per_frame: int = 600,
    frame_ms: int = 200,
    burst_ms: int = 40,
) -> list[int]:
    """Generate sorted scheduled arrival offsets (ns from stage start) at 3000 rps mean."""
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
            # Uniformly jitter frame onset across +/- 50 ms inside [0, total_s - burst]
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
    sampler=None,
) -> dict:
    """Execute open-loop burst stage (warm_s warmup + meas_s measurement) across n_conns."""
    conns = [await aio.open_unix_connection(str(sock_path)) for _ in range(n_conns)]
    try:
        if warm_s > 0:
            warm_sched = build_burst_schedule_ns(warm_s, "periodic_200ms", jitter_seed + 1, 0)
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

        meas_sched = build_burst_schedule_ns(meas_s, arrival, jitter_seed, offset_us)
        ref_ns = time.monotonic_ns() + 30_000_000
        if sampler is not None:
            sampler.ref_ns = ref_ns
            sampler.start(pin_cpu=1)

        records: list[tuple[int, int, int, int, int]] = []  # (conn, idx, sched_ns, sent_ns, done_ns)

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
    """Execute closed-loop saturation stage with n_conns synchronous workers."""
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


async def run_cfast_replay(
    sock_path: Path,
    adapter: WorkloadAdapter,
    cfg: dict,
    cgroup_ctx: dict,
    baseline_closed_p99_ms: float | None = None,
    n_conns: int = 16,
) -> dict:
    """Execute 4-stage alternating burst/closed C_fast run with 500 ms window telemetry & optional APC_500ms."""
    conns = [await aio.open_unix_connection(str(sock_path)) for _ in range(n_conns)]
    arm_name = cfg["arm"]
    is_apc = arm_name == "APC_400ms"
    controller = Apc400Controller(baseline_closed_p99_ms) if is_apc else None
    window_ns = APC_400MS_CFG["window_ms"] * 1_000_000
    stage_ns = int(cfg["stage_s"] * 1e9)
    n_stages = len(cfg["stages"])
    per_stage_wins = int(round(cfg["stage_s"] * 1000.0 / APC_400MS_CFG["window_ms"]))
    total_wins = n_stages * per_stage_wins

    try:
        # Initial 4s burst warmup in initial arm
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
        win_rows: list[dict] = []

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
                        w.write(adapter.build_request(idx))
                        await w.drain()
                        await adapter.read_reply(r)
                        d_rel = time.monotonic_ns() - ref_ns
                        stage_records[stg_idx].append((k, idx, s_rel, s_rel, d_rel))
                        if 0 <= d_rel < total_wins * window_ns:
                            win_lats[d_rel // window_ns].append((d_rel - s_rel) / 1e6)
                        idx += 1

        async def _supervisor() -> None:
            win_s = APC_400MS_CFG["window_ms"] / 1000.0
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
                stg_idx = gw // per_stage_wins
                lbl = cfg["stages"][stg_idx]
                if controller is not None:
                    desired, info = controller.step(len(lats), q99, win_s)
                    cost_ns = 0
                    if info["switched"]:
                        cost_ns = switch_child_arm(cgroup_ctx, desired)
                    win_rows.append({
                        "stage": stg_idx,
                        "win_global": gw,
                        "win_local": gw % per_stage_wins,
                        "label": lbl,
                        "n": len(lats),
                        "q99_ms": round(q99, 4),
                        "previous": info["previous"],
                        "target": info["target"],
                        "switched": info["switched"],
                        "rollback": info["rollback"],
                        "unsafe": info["unsafe"],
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
                        "q99_ms": round(q99, 4),
                        "previous": arm_name,
                        "target": arm_name,
                        "switched": False,
                        "rollback": False,
                        "unsafe": False,
                        "cost_ns": 0,
                        "delay_ns": delay_ns,
                    })

        await aio.gather(_supervisor(), *(_worker(k) for k in range(n_conns)))

        stage_summaries = []
        for stg_idx, lbl in enumerate(cfg["stages"]):
            recs = stage_records[stg_idx]
            lats = [(d - a) / 1e6 for (_, _, a, _, d) in recs]
            disp = [max(0, s - a) / 1e6 for (_, _, a, s, _) in recs]
            resp = [(d - s) / 1e6 for (_, _, _, s, d) in recs]
            stage_summaries.append({
                "stage": stg_idx,
                "mode": lbl,
                "n": len(recs),
                "rps": round(len(recs) / cfg["stage_s"], 3),
                "latency": summarize_latencies_ms(lats),
                "dispatch": summarize_latencies_ms(disp),
                "response": summarize_latencies_ms(resp),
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
