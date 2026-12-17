"""Round 14 async Unix-socket drivers, homogeneous 3000 RPS Poisson arrival scheduler,
and live controller feature-ablation variants (rate_only, slot_only, combined).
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

from cgroups import add_pid_to_cgroup, read_proc_sched_stats, switch_child_arm
from protocol import APC_RATE_CFG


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
        if proc.stderr:
            proc.stderr.close()
        if sock_path.exists():
            sock_path.unlink()


@contextlib.contextmanager
def managed_http_server(
    binary_path: Path,
    sock_path: Path,
    rounds: int,
    cgroup_ctx: dict,
    pin_cpu0: bool = True,
    stats_out: dict | None = None,
):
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
        if stats_out is not None and proc.poll() is None:
            stats_out.update(read_proc_sched_stats(proc.pid))
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3.0)
        if proc.stderr:
            proc.stderr.close()
        if sock_path.exists():
            sock_path.unlink()


class WorkloadAdapter:
    """Uniform async connection setup, request emission, and verified reply framing (Redis Lua + HTTP mock)."""

    def __init__(self, kind: str, http_rounds: int = 120) -> None:
        self.kind = kind
        self.http_rounds = http_rounds
        self._expected_redis_line: bytes | None = None
        self._fixed_cmd: bytes | None = None
        if kind == "http_c":
            body = json.dumps({"id": 1, "rounds": http_rounds, "payload": "r14"}).encode("ascii")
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
        if self.kind == "redis_lua":
            line = await reader.readline()
            if line != self._expected_redis_line:
                raise RuntimeError(f"redis_lua bad reply {line!r} != {self._expected_redis_line!r}")
        elif self.kind == "http_c":
            body = await self.read_http_body(reader)
            if not body.startswith(b'{"ok":true'):
                raise RuntimeError(f"http_c bad reply body: {body!r}")


class ApcRateLiveController:
    """Rate-and-occupancy online controller supporting exact feature-ablation modes:
      - 'combined':  20ms sub-slot occupancy/CV + offered sched_rps guard (APC_rate_1w / APC_rate_2w / APC_combined)
      - 'rate_only': window sched_rps ONLY (blind to equal-rate burst vs Poisson arrival shapes)
      - 'slot_only': 20ms sub-slot active_slot_frac & slot_cv ONLY (distinguishes burst vs Poisson at equal RPS)
    """

    def __init__(self, confirm_windows: int = 1, initial: str = "H5", mode: str = "combined") -> None:
        if mode not in ("combined", "rate_only", "slot_only"):
            raise ValueError(f"Invalid controller mode: {mode}")
        self.cfg = APC_RATE_CFG
        self.confirm_windows = confirm_windows
        self.mode = mode
        self.current = initial
        self.candidate: str | None = None
        self.confirm_count = 0
        self.cooldown = 0

    def classify(self, sched_rps: float, active_slot_frac: float, slot_cv: float) -> str:
        if self.mode == "rate_only":
            if sched_rps >= self.cfg["closed_rps_floor"]:
                return "closed"
            if sched_rps <= self.cfg["burst_rps_ceiling"]:
                return "burst"
            return "burst" if self.current == "H100" else "closed"

        if self.mode == "slot_only":
            if active_slot_frac >= self.cfg["closed_min_active_frac"]:
                return "closed"
            if active_slot_frac <= self.cfg["burst_max_active_frac"] or slot_cv >= 1.0:
                return "burst"
            return "burst" if self.current == "H100" else "closed"

        # combined
        if active_slot_frac >= self.cfg["closed_min_active_frac"] or sched_rps >= self.cfg["closed_rps_floor"]:
            return "closed"
        if active_slot_frac <= self.cfg["burst_max_active_frac"] and sched_rps <= self.cfg["burst_rps_ceiling"]:
            return "burst"
        if slot_cv >= 1.0 and sched_rps <= self.cfg["burst_rps_ceiling"]:
            return "burst"
        return "burst" if self.current == "H100" else "closed"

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

        inferred_mode = self.classify(sched_rps, active_slot_frac, slot_cv)
        target = "H100" if inferred_mode == "burst" else self.cfg["fixed"]

        # Asymmetric safety exit: continuous/saturated classification triggers immediate exit to H5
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
            "classifier_mode": self.mode,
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
    """Generate sorted scheduled arrival offsets (ns from stage start) for periodic burst."""
    n_frames = max(1, int(round(total_s * 1000.0 / frame_ms)))
    frame_ns = frame_ms * 1_000_000
    burst_ns = burst_ms * 1_000_000
    phase_shift_ns = (offset_us % frame_ms) * 1000
    limit_ns = int(total_s * 1e9)

    sched: list[int] = []
    for f in range(n_frames):
        base = f * frame_ns + phase_shift_ns
        if base + burst_ns > limit_ns:
            base = f * frame_ns
        if base >= limit_ns:
            continue
        eff_burst_ns = min(burst_ns, limit_ns - base)
        for i in range(reqs_per_frame):
            t_ns = base + (2 * i + 1) * eff_burst_ns // (2 * reqs_per_frame)
            if t_ns < limit_ns:
                sched.append(t_ns)
    return sched


def build_poisson_schedule_ns(total_s: float, rate_rps: float = 3000.0, seed: int = 0) -> list[int]:
    """Generate homogeneous Poisson arrival offsets (ns from stage start) at exact mean rate_rps."""
    rng = random.Random(seed)
    limit_ns = int(total_s * 1e9)
    t_s = 0.0
    sched: list[int] = []
    while True:
        t_s += rng.expovariate(rate_rps)
        t_ns = int(t_s * 1e9)
        if t_ns >= limit_ns:
            break
        sched.append(t_ns)
    return sched


def make_controller_for_arm(arm_name: str) -> ApcRateLiveController | None:
    if arm_name == "APC_rate_1w":
        return ApcRateLiveController(confirm_windows=1, mode="combined")
    if arm_name == "APC_rate_2w":
        return ApcRateLiveController(confirm_windows=2, mode="combined")
    if arm_name == "APC_rate_only":
        return ApcRateLiveController(confirm_windows=1, mode="rate_only")
    if arm_name == "APC_slot_only":
        return ApcRateLiveController(confirm_windows=1, mode="slot_only")
    if arm_name == "APC_combined":
        return ApcRateLiveController(confirm_windows=1, mode="combined")
    return None


async def run_live_stage_track(
    sock_path: Path,
    adapter: WorkloadAdapter,
    cfg: dict,
    cgroup_ctx: dict,
    n_conns: int = 16,
) -> dict:
    """Execute continuous multi-stage alternating run (supports burst, poisson_3k, closed)
    with a live 400 ms control supervisor sampling 20 ms sub-slots.
    """
    conns = [await aio.open_unix_connection(str(sock_path)) for _ in range(n_conns)]
    arm_name = cfg["arm"]
    controller = make_controller_for_arm(arm_name)

    stage_s = float(cfg["stage_s"])
    stage_ns = int(round(stage_s * 1e9))
    n_stages = len(cfg["stages"])
    n_slots = APC_RATE_CFG["n_slots"]
    if stage_s >= 5.0:
        per_stage_wins = int(round(stage_s * 1000.0 / APC_RATE_CFG["window_ms"]))
        window_ns = APC_RATE_CFG["window_ms"] * 1_000_000
    else:
        per_stage_wins = max(2, int(round(stage_s * 1000.0 / 250.0)))
        window_ns = max(50_000_000, stage_ns // per_stage_wins)
    slot_ns = max(1_000_000, window_ns // n_slots)
    win_s = window_ns / 1e9
    total_wins = n_stages * per_stage_wins
    poisson_rps = float(cfg.get("poisson_rps", 3000.0))

    # Precompute all open-loop schedules once before clock origin to avoid stage-entry jitter
    stage_scheds: list[list[int] | None] = []
    for stg_idx, lbl in enumerate(cfg["stages"]):
        if lbl == "burst":
            stage_scheds.append(build_burst_schedule_ns(stage_s, "periodic_200ms", cfg["jitter_seed"] + stg_idx, cfg["offset_us"]))
        elif lbl == "poisson_3k":
            stage_scheds.append(build_poisson_schedule_ns(stage_s, rate_rps=poisson_rps, seed=cfg["jitter_seed"] + 1009 * (stg_idx + 1)))
        elif lbl == "closed":
            stage_scheds.append(None)
        else:
            raise ValueError(f"Unknown stage label: {lbl}")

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
                sched = stage_scheds[stg_idx]
                if sched is not None:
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

                if controller is not None:
                    desired, info = controller.step(len(lats), n_off, active_frac, slot_cv, q99, win_s)
                    cost_ns = switch_child_arm(cgroup_ctx, desired) if info["switched"] else 0
                    win_rows.append({
                        "stage": stg_idx,
                        "win_global": gw,
                        "win_local": gw % per_stage_wins,
                        "label": lbl,
                        "classifier_mode": info["classifier_mode"],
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
                else:
                    win_rows.append({
                        "stage": stg_idx,
                        "win_global": gw,
                        "win_local": gw % per_stage_wins,
                        "label": lbl,
                        "classifier_mode": "static",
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

        steady_cutoff_ns = 1_000_000_000 if stage_s >= 5.0 else int(0.2 * stage_ns)
        stage_summaries = []
        for stg_idx, lbl in enumerate(cfg["stages"]):
            recs = stage_records[stg_idx]
            origin = stg_idx * stage_ns
            lats_all = [(d - a) / 1e6 for (_, _, a, _, d) in recs]
            disp_all = [max(0, s - a) / 1e6 for (_, _, a, s, _) in recs]
            resp_all = [(d - s) / 1e6 for (_, _, _, s, d) in recs]
            recs_steady = [r for r in recs if (r[2] - origin) >= steady_cutoff_ns]
            lats_st = [(d - a) / 1e6 for (_, _, a, _, d) in recs_steady]
            sched_ref = stage_scheds[stg_idx]
            sched_n = len(sched_ref) if sched_ref is not None else len(recs)
            stage_summaries.append({
                "stage": stg_idx,
                "mode": lbl,
                "n": len(recs),
                "sched_n": sched_n,
                "sched_rps": round(sched_n / stage_s, 3),
                "comp_rps": round(len(recs) / stage_s, 3),
                "rps": round(len(recs) / stage_s, 3),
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
