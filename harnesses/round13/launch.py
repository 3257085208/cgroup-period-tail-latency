#!/usr/bin/env python3
"""One-command preflight, freeze, formal multi-track execution, evaluation, and chunked packaging for Round 13."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from evaluate import evaluate_and_pack, sha256_file
from preflight import run_preflight
from protocol import TRACK_SPECS, build_micro1_plan, build_track_plan
from run_suite import run_app_track, run_k_burst_track, run_m_model_track, run_micro1_suite

PROFILES = {
    "full": ["K_burst", "M_model", "Q_sens", "W_ratio", "H_sib", "B_mix", "C_live_rate"],
    "core": ["K_burst", "M_model", "Q_sens", "H_sib", "B_mix"],
    "baremetal": ["K_burst", "Q_sens", "B_mix", "C_live_rate"],
    "micro_plus": ["K_burst"],
}


def verify_kit_hashes(kit_dir: Path) -> dict:
    sums = kit_dir / "KIT.sha256"
    if not sums.exists():
        raise RuntimeError(f"Missing {sums}")
    checked = 0
    for line in sums.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        expected, rel = line.split(None, 1)
        rel = rel.lstrip("*./")
        fp = kit_dir / rel
        if not fp.exists():
            raise RuntimeError(f"KIT missing file: {rel}")
        actual = sha256_file(fp)
        if actual != expected:
            raise RuntimeError(f"KIT.sha256 mismatch on {rel}: {actual} != {expected}")
        checked += 1
    return {"verified_files": checked, "kit_sha256": sha256_file(sums)}


def verify_results_hashes(out_dir: Path) -> int:
    sums = out_dir / "SHA256SUMS.txt"
    checked = 0
    for line in sums.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        expected, rel = line.split(None, 1)
        actual = sha256_file(out_dir / rel)
        if actual != expected:
            raise RuntimeError(f"Result SHA256 mismatch on {rel}: {actual} != {expected}")
        checked += 1
    return checked


class _Tee:
    def __init__(self, log_path: Path, orig) -> None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._fp = log_path.open("a", encoding="utf-8")
        self._orig = orig

    def write(self, data: str) -> int:
        self._orig.write(data)
        self._fp.write(data)
        self._fp.flush()
        return len(data)

    def flush(self) -> None:
        self._orig.flush()
        self._fp.flush()

    def close(self) -> None:
        self._fp.close()


def main() -> None:
    kit_dir = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--subtree", type=Path, default=Path(os.environ["DELEGATED_SUBTREE"]) if "DELEGATED_SUBTREE" in os.environ else None)
    ap.add_argument("--suite", choices=("auto", "micro13", "app13"), default="auto")
    ap.add_argument("--profile", choices=tuple(PROFILES), default="full")
    ap.add_argument("--tracks", default=None)
    ap.add_argument("--work-dir", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--build-dir", type=Path, default=Path("/tmp/r13_bin"))
    ap.add_argument("--trace-mode", choices=("full", "audit", "none"), default="audit")
    ap.add_argument("--blocks", type=int, default=None)
    ap.add_argument("--scale-s", type=float, default=1.0)
    ap.add_argument("--include-micro1", action="store_true")
    ap.add_argument("--skip-kit-check", action="store_true")
    ap.add_argument("--allow-busy", action="store_true")
    ap.add_argument("--preflight-only", action="store_true")
    ap.add_argument("--local-mock", action="store_true")
    args = ap.parse_args()

    kit_meta = verify_kit_hashes(kit_dir) if not args.skip_kit_check else {"verified_files": 0, "kit_sha256": "skipped"}
    subprocess.check_call([sys.executable, str(kit_dir / "test_r13.py"), "--quick"], cwd=str(kit_dir))

    eff_subtree = None if args.local_mock else args.subtree
    if not args.local_mock and not args.preflight_only and eff_subtree is None:
        raise RuntimeError("Real runs require --subtree or DELEGATED_SUBTREE environment variable")

    pre = run_preflight(
        kit_dir=kit_dir,
        subtree=eff_subtree,
        build_dir=args.build_dir,
        calibrate=not args.preflight_only or args.local_mock,
        allow_busy=args.allow_busy,
    )
    node = pre["node"]
    if args.preflight_only:
        print(json.dumps(pre, indent=2))
        if pre["recommended_role"] == "SKIP":
            raise SystemExit(1)
        return

    if pre["recommended_role"] == "SKIP" and not args.local_mock:
        print(json.dumps(pre, indent=2))
        raise RuntimeError(f"Host {node} failed preflight safety/role check: {pre['skip_reasons']}")

    work_dir = args.work_dir or Path(f"/tmp/r13_work_{node}")
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir = args.out_dir or (kit_dir / "results" / node)

    tee = _Tee(work_dir / "launch.log", sys.stdout)
    orig_stdout = sys.stdout
    sys.stdout = tee
    try:
        print(f"=== Round 13 launch on {node} at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} ===")
        (work_dir / "preflight.json").write_text(json.dumps(pre, indent=2) + "\n", encoding="utf-8")

        suite = args.suite
        if suite == "auto":
            suite = "app13" if pre["recommended_role"] == "2vcpu_app" else "micro13"

        if args.tracks:
            tracks = [t.strip() for t in args.tracks.split(",") if t.strip()]
        elif suite == "micro13":
            tracks = list(PROFILES["micro_plus"])
        else:
            tracks = list(PROFILES[args.profile])

        cal = pre.get("calibration") or {}
        lua_us = (cal.get("redis_lua") or {}).get("us_per_req", 95.0)
        freeze_obj = {
            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "node": node,
            "arch": pre["arch"],
            "cpus": pre["cpus"],
            "kernel": pre["kernel"],
            "host_telemetry": pre["host_telemetry"],
            "python": pre["python"],
            "redis": pre["redis"],
            "kit": kit_meta,
            "suite": suite,
            "profile": args.profile if suite == "app13" else "micro13",
            "tracks": tracks,
            "trace_mode": args.trace_mode,
            "calibration": cal,
            "burst_matrix": pre.get("burst_matrix"),
            "plan": {
                "micro1": build_micro1_plan(blocks=args.blocks) if (suite == "micro13" or args.include_micro1) else [],
                "tracks": {t: build_track_plan(t, blocks=args.blocks) for t in tracks},
            },
        }
        with (work_dir / "freeze.json").open("x", encoding="utf-8") as f:
            f.write(json.dumps(freeze_obj, indent=2) + "\n")

        micro_bin = Path(pre["compiled"]["micro_work"])
        http_bin = Path(pre["compiled"]["http_work"])
        has_redis = bool(pre["redis"]) and not args.local_mock

        if suite == "micro13" or args.include_micro1:
            run_micro1_suite(
                work_dir=work_dir,
                micro_bin=micro_bin,
                subtree=eff_subtree,
                blocks=args.blocks,
                warmup_ms=200 if args.local_mock else None,
                run_ms=400 if args.local_mock else None,
            )

        for tr in tracks:
            spec = TRACK_SPECS[tr]
            if spec["kind"] == "kernel_micro":
                run_k_burst_track(work_dir, micro_bin, eff_subtree, blocks_override=args.blocks, scale_s=args.scale_s)
            elif spec["kind"] == "model_val":
                run_m_model_track(work_dir, micro_bin, eff_subtree, lua_us=lua_us, has_redis=has_redis, blocks_override=args.blocks, scale_s=args.scale_s)
            else:
                if args.local_mock and str(spec.get("workload", "")) == "redis_lua":
                    continue
                if args.local_mock and tr == "B_mix":
                    # Run C http_mem portion in mock mode when no redis server
                    cal_mock = dict(cal)
                    run_app_track(work_dir, tr, http_bin, eff_subtree, cal_mock, blocks_override=args.blocks, scale_s=args.scale_s, trace_mode=args.trace_mode)
                else:
                    run_app_track(work_dir, tr, http_bin, eff_subtree, cal, blocks_override=args.blocks, scale_s=args.scale_s, trace_mode=args.trace_mode)

        res = evaluate_and_pack(work_dir=work_dir, out_dir=out_dir, node=node)
        n_verified = verify_results_hashes(out_dir)
        print(f"=== Completed Round 13 on {node}: {n_verified} result hashes verified in {out_dir} ===")
        print(json.dumps(res["manifest"], indent=2))
    finally:
        sys.stdout = orig_stdout
        tee.close()


if __name__ == "__main__":
    main()
