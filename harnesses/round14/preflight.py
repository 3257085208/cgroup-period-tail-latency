#!/usr/bin/env python3
"""Stage-0 host preflight, hardware/scheduler/steal telemetry, C worker build,
burst probe health check, and lightweight Redis Lua sanity check for Round 14.
"""

from __future__ import annotations

import argparse
import asyncio as aio
import json
import os
import platform
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from cgroups import (
    check_live_host_safety,
    get_host_telemetry,
    probe_burst_kernel_matrix,
)
from clients import WorkloadAdapter, managed_redis_server


def compile_c_workers(c_src_dir: Path, build_dir: Path) -> dict[str, Path]:
    gcc = shutil.which("gcc")
    if not gcc:
        raise RuntimeError("gcc not found in PATH")
    build_dir.mkdir(parents=True, exist_ok=True)
    bins = {}
    for name in ("micro_work", "http_work"):
        src = c_src_dir / f"{name}.c"
        dst = build_dir / name
        subprocess.check_call([gcc, "-O2", "-Wall", "-Wextra", "-Werror", "-std=c11", str(src), "-o", str(dst)])
        bins[name] = dst
    return bins


def measure_micro_smoke(micro_bin: Path) -> dict:
    out = subprocess.check_output([str(micro_bin), "--warmup-ms", "200", "--run-ms", "600", "--thresh-us", "200"], text=True)
    return json.loads(out.strip())


async def _bench_lua(sock_path: Path, batches: int = 35, batch_size: int = 32) -> float:
    ad = WorkloadAdapter("redis_lua")
    await ad.prepare(sock_path)
    r, w = await aio.open_unix_connection(str(sock_path))
    try:
        cmd = ad.build_request(0) * batch_size
        for _ in range(4):
            w.write(cmd)
            await w.drain()
            for _ in range(batch_size):
                await ad.read_reply(r)
        t0 = time.monotonic_ns()
        for _ in range(batches):
            w.write(cmd)
            await w.drain()
            for _ in range(batch_size):
                await ad.read_reply(r)
        dt_ns = time.monotonic_ns() - t0
        return (dt_ns / (batches * batch_size)) / 1000.0
    finally:
        w.close()
        await w.wait_closed()


def run_preflight(
    kit_dir: Path,
    subtree: Path | None,
    build_dir: Path,
    calibrate: bool = True,
    allow_busy: bool = False,
) -> dict:
    node = platform.node() or "unknown"
    arch = platform.machine()
    cpus = os.cpu_count() or 1
    kernel = platform.release()
    disk = shutil.disk_usage(kit_dir)
    disk_free_mb = round(disk.free / (1 << 20), 1)

    mem_mb = 0.0
    try:
        for ln in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if ln.startswith("MemTotal:"):
                mem_mb = round(int(ln.split()[1]) / 1024.0, 1)
                break
    except OSError:
        pass

    cgroup_fstype = "missing"
    try:
        for ln in Path("/proc/mounts").read_text(encoding="utf-8").splitlines():
            parts = ln.split()
            if len(parts) >= 3 and parts[1] == "/sys/fs/cgroup":
                cgroup_fstype = parts[2]
                break
    except OSError:
        pass

    safety = check_live_host_safety(allow_busy=allow_busy)
    host_telemetry = get_host_telemetry()
    gcc_path = shutil.which("gcc")
    redis_path = shutil.which("redis-server")
    redis_ver = None
    if redis_path:
        try:
            redis_ver = subprocess.check_output([redis_path, "--version"], text=True).strip()
        except Exception:
            redis_ver = "error"

    compiled = {}
    compile_err = None
    micro_smoke = None
    if gcc_path:
        try:
            bins = compile_c_workers(kit_dir / "c_workers", build_dir)
            compiled = {k: str(v) for k, v in bins.items()}
            micro_smoke = measure_micro_smoke(bins["micro_work"])
        except Exception as e:
            compile_err = str(e)

    burst_matrix = None
    subtree_err = None
    if subtree is not None:
        try:
            micro_p = Path(compiled["micro_work"]) if compiled.get("micro_work") else None
            burst_matrix = probe_burst_kernel_matrix(subtree, micro_bin=micro_p)
        except Exception as e:
            subtree_err = str(e)

    lua_us = None
    cal_err = None
    if calibrate and redis_path and cpus >= 2 and safety["ok"]:
        try:
            with tempfile.TemporaryDirectory(prefix="r14_cal_") as td:
                sock = Path(td) / "redis.sock"
                with managed_redis_server(sock, {"parent": None, "child": None, "spec": None}, pin_cpu0=True):
                    lua_us = round(aio.run(_bench_lua(sock)), 2)
        except Exception as e:
            cal_err = str(e)

    skip_reasons = []
    if cgroup_fstype != "cgroup2":
        skip_reasons.append(f"cgroup_fstype={cgroup_fstype} != cgroup2")
    if disk_free_mb < 1024.0:
        skip_reasons.append(f"disk_free_mb={disk_free_mb} < 1024")
    if not safety["ok"]:
        skip_reasons.extend(safety["reasons"])
    if compile_err:
        skip_reasons.append(f"compile_err={compile_err}")
    if subtree is not None and subtree_err:
        skip_reasons.append(f"subtree_err={subtree_err}")
    if cpus < 2:
        skip_reasons.append(f"cpus={cpus} < 2 (Round 14 targets 2-vCPU app hosts only)")
    if not redis_path:
        skip_reasons.append("redis-server missing")

    role = "SKIP" if skip_reasons else "2vcpu_app"
    return {
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "node": node,
        "arch": arch,
        "cpus": cpus,
        "kernel": kernel,
        "python": platform.python_version(),
        "mem_mb": mem_mb,
        "disk_free_mb": disk_free_mb,
        "cgroup_fstype": cgroup_fstype,
        "host_telemetry": host_telemetry,
        "gcc": gcc_path,
        "redis": redis_ver,
        "safety": safety,
        "compiled": compiled,
        "compile_err": compile_err,
        "micro_smoke": micro_smoke,
        "subtree": str(subtree) if subtree else None,
        "subtree_err": subtree_err,
        "burst_matrix": burst_matrix,
        "redis_lua_us": lua_us,
        "cal_err": cal_err,
        "recommended_role": role,
        "skip_reasons": skip_reasons,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    kit_dir = Path(__file__).resolve().parent
    ap.add_argument("--subtree", type=Path, default=Path(os.environ["DELEGATED_SUBTREE"]) if "DELEGATED_SUBTREE" in os.environ else None)
    ap.add_argument("--build-dir", type=Path, default=Path("/tmp/r14_bin"))
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--no-calibrate", action="store_true")
    ap.add_argument("--allow-busy", action="store_true")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    res = run_preflight(
        kit_dir=kit_dir,
        subtree=args.subtree,
        build_dir=args.build_dir,
        calibrate=not args.no_calibrate,
        allow_busy=args.allow_busy,
    )
    txt = json.dumps(res, indent=2)
    print(txt)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(txt + "\n", encoding="utf-8")
    if args.strict and res["recommended_role"] == "SKIP":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
