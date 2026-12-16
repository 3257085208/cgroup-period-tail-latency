#!/usr/bin/env python3
"""Stage-0 host preflight, C binary build, cpu.max.burst kernel check, and workload calibration."""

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
    cgroup_context,
    probe_burst_kernel_cap,
)
from clients import (
    WorkloadAdapter,
    managed_http_server,
    managed_redis_server,
    resp_cmd,
    run_burst_stage,
)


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


async def _bench_pipelined(sock_path: Path, adapter: WorkloadAdapter, batches: int = 35, batch_size: int = 32) -> float:
    """Measure server-side CPU cost per request by pipelining batches of requests."""
    r, w = await aio.open_unix_connection(str(sock_path))
    try:
        cmd = adapter.build_request(0) * batch_size
        for _ in range(4):
            w.write(cmd)
            await w.drain()
            for _ in range(batch_size):
                await adapter.read_reply(r)
        t0 = time.monotonic_ns()
        for _ in range(batches):
            w.write(cmd)
            await w.drain()
            for _ in range(batch_size):
                await adapter.read_reply(r)
        dt_ns = time.monotonic_ns() - t0
        return (dt_ns / (batches * batch_size)) / 1000.0
    finally:
        w.close()
        await w.wait_closed()


def calibrate_2vcpu_workloads(http_bin: Path, has_redis: bool) -> dict:
    """Calibrate http_rounds and native redis SORT list length to match Lua ~95-110 us/req."""
    res: dict = {}
    with tempfile.TemporaryDirectory(prefix="r12_cal_") as td:
        td_path = Path(td)
        null_ctx = {"parent": None, "child": None, "spec": None}
        target_us = 98.0

        # 1. Measure Redis Lua & calibrate native Redis SORT first so HTTP matches Lua CPU demand
        if has_redis:
            r_sock = td_path / "redis.sock"
            with managed_redis_server(r_sock, cgroup_ctx=null_ctx, pin_cpu0=True):
                ad_lua = WorkloadAdapter("redis_lua")
                aio.run(ad_lua.prepare(r_sock))
                lua_us = aio.run(_bench_pipelined(r_sock, ad_lua))
                target_us = min(140.0, max(70.0, lua_us))

                best_n = 512
                best_us = 0.0
                best_diff = 1e9
                candidates = [128, 192, 256, 384, 512, 768, 1024, 1536, 2048]
                tried = []
                for n_items in candidates:
                    ad_sort = WorkloadAdapter("redis_sort", sort_n=n_items)
                    aio.run(ad_sort.prepare(r_sock))
                    u = aio.run(_bench_pipelined(r_sock, ad_sort, batches=25, batch_size=32))
                    tried.append({"sort_n": n_items, "us_per_req": round(u, 2)})
                    diff = abs(u - target_us)
                    if diff < best_diff:
                        best_diff = diff
                        best_n = n_items
                        best_us = u
                    if u > target_us * 1.4:
                        break
            res["redis_lua"] = {"us_per_req": round(lua_us, 2)}
            res["redis_sort"] = {
                "target_us": round(target_us, 2),
                "calibrated_sort_n": best_n,
                "calibrated_us_per_req": round(best_us, 2),
                "sweep": tried,
            }

        # 2. Calibrate HTTP C microservice SHA-256 rounds to match target_us
        http_sock = td_path / "http.sock"
        with managed_http_server(http_bin, http_sock, rounds=200, cgroup_ctx=null_ctx, pin_cpu0=True):
            ad = WorkloadAdapter("http_c", http_rounds=200)
            aio.run(ad.prepare(http_sock))
            us_at_200 = aio.run(_bench_pipelined(http_sock, ad))
        target_rounds = max(40, min(2000, int(round(200.0 * (target_us / max(us_at_200, 1.0))))))
        with managed_http_server(http_bin, http_sock, rounds=target_rounds, cgroup_ctx=null_ctx, pin_cpu0=True):
            ad2 = WorkloadAdapter("http_c", http_rounds=target_rounds)
            aio.run(ad2.prepare(http_sock))
            us_cal_http = aio.run(_bench_pipelined(http_sock, ad2))
            burst_smoke = aio.run(
                run_burst_stage(http_sock, ad2, warm_s=0.4, meas_s=1.0, arrival="periodic_200ms", jitter_seed=1, offset_us=0)
            )
        res["http_c"] = {
            "target_us": round(target_us, 2),
            "us_at_200_rounds": round(us_at_200, 2),
            "calibrated_rounds": target_rounds,
            "calibrated_us_per_req": round(us_cal_http, 2),
            "unthrottled_burst_disp_p99_ms": burst_smoke["dispatch"]["p99"],
        }
        return res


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

    burst_probe = None
    subtree_err = None
    if subtree is not None:
        try:
            burst_probe = probe_burst_kernel_cap(subtree)
        except Exception as e:
            subtree_err = str(e)

    calibration = None
    cal_err = None
    if calibrate and compiled.get("http_work") and cpus >= 2 and safety["ok"]:
        try:
            calibration = calibrate_2vcpu_workloads(Path(compiled["http_work"]), has_redis=bool(redis_path))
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

    if skip_reasons:
        role = "SKIP"
    elif cpus >= 2 and redis_path and compiled.get("http_work"):
        role = "2vcpu_app"
    elif compiled.get("micro_work"):
        role = "1vcpu_micro"
    else:
        role = "SKIP"
        skip_reasons.append("missing compiler/binaries")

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
        "gcc": gcc_path,
        "redis": redis_ver,
        "safety": safety,
        "compiled": compiled,
        "compile_err": compile_err,
        "micro_smoke": micro_smoke,
        "subtree": str(subtree) if subtree else None,
        "subtree_err": subtree_err,
        "burst_probe": burst_probe,
        "calibration": calibration,
        "cal_err": cal_err,
        "recommended_role": role,
        "skip_reasons": skip_reasons,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    kit_dir = Path(__file__).resolve().parent
    ap.add_argument("--subtree", type=Path, default=Path(os.environ["DELEGATED_SUBTREE"]) if "DELEGATED_SUBTREE" in os.environ else None)
    ap.add_argument("--build-dir", type=Path, default=Path("/tmp/r12_bin"))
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
