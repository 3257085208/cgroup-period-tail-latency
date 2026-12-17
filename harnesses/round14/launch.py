#!/usr/bin/env python3
"""One-command preflight, freeze, Round 14 controller ablation/replication execution,
evaluation, and <=10.5 MiB chunked packaging.
"""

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
from protocol import TRACK_SPECS, build_track_plan
from run_suite import run_live_track

PROFILES = {
    "lec069": ["C_ablation", "C_live_10"],
    "lec058": ["C_live_10"],
    "ablation_only": ["C_ablation"],
    "live10_only": ["C_live_10"],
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
    ap.add_argument("--profile", choices=tuple(PROFILES), default="lec069")
    ap.add_argument("--tracks", default=None)
    ap.add_argument("--work-dir", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--build-dir", type=Path, default=Path("/tmp/r14_bin"))
    ap.add_argument("--trace-mode", choices=("full", "audit", "none"), default="audit")
    ap.add_argument("--blocks", type=int, default=None)
    ap.add_argument("--scale-s", type=float, default=1.0)
    ap.add_argument("--skip-kit-check", action="store_true")
    ap.add_argument("--allow-busy", action="store_true")
    ap.add_argument("--preflight-only", action="store_true")
    ap.add_argument("--local-mock", action="store_true")
    args = ap.parse_args()

    kit_meta = verify_kit_hashes(kit_dir) if not args.skip_kit_check else {"verified_files": 0, "kit_sha256": "skipped"}
    subprocess.check_call([sys.executable, "-B", str(kit_dir / "test_r14.py"), "--quick"], cwd=str(kit_dir))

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
        raise RuntimeError(f"Host {node} failed preflight check: {pre['skip_reasons']}")

    work_dir = args.work_dir or Path(f"/tmp/r14_work_{node}")
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir = args.out_dir or (kit_dir / "results" / node)

    tee = _Tee(work_dir / "launch.log", sys.stdout)
    orig_stdout = sys.stdout
    sys.stdout = tee
    try:
        print(f"=== Round 14 launch on {node} profile={args.profile} at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} ===")
        (work_dir / "preflight.json").write_text(json.dumps(pre, indent=2) + "\n", encoding="utf-8")

        tracks = [t.strip() for t in args.tracks.split(",") if t.strip()] if args.tracks else list(PROFILES[args.profile])
        for t in tracks:
            if t not in TRACK_SPECS:
                raise ValueError(f"Unknown track {t}")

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
            "profile": args.profile,
            "tracks": tracks,
            "trace_mode": args.trace_mode,
            "redis_lua_us": pre.get("redis_lua_us"),
            "burst_matrix": pre.get("burst_matrix"),
            "plan": {t: build_track_plan(t, blocks=args.blocks) for t in tracks},
        }
        with (work_dir / "freeze.json").open("x", encoding="utf-8") as f:
            f.write(json.dumps(freeze_obj, indent=2) + "\n")

        http_bin = Path(pre["compiled"]["http_work"]) if pre["compiled"].get("http_work") else None
        for tr in tracks:
            run_live_track(
                work_dir=work_dir,
                track=tr,
                http_bin=http_bin,
                subtree=eff_subtree,
                blocks_override=args.blocks,
                scale_s=args.scale_s,
                trace_mode=args.trace_mode,
                local_mock=args.local_mock,
            )

        res = evaluate_and_pack(work_dir=work_dir, out_dir=out_dir, node=node)
        n_verified = verify_results_hashes(out_dir)
        print(f"=== Completed Round 14 on {node}: {n_verified} result hashes verified in {out_dir} ===")
        print(json.dumps(res["manifest"], indent=2))
    finally:
        sys.stdout = orig_stdout
        tee.close()


if __name__ == "__main__":
    main()
