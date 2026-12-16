#!/usr/bin/env python3
"""Local unit & integration tests for Round 12 (protocol constraints, C workers, HTTP/1.1 framing, APC_400ms, packer)."""

from __future__ import annotations

import argparse
import asyncio as aio
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from clients import (
    Apc400Controller,
    WorkloadAdapter,
    build_burst_schedule_ns,
    managed_http_server,
    run_burst_stage,
    run_closed_stage,
)
from evaluate import evaluate_and_pack, sha256_file
from preflight import compile_c_workers
from protocol import ARMS, TRACK_SPECS, build_micro1_plan, build_track_plan, validate_arm
from run_suite import run_app2_track, run_micro1_suite


class Round12UnitTests(unittest.TestCase):
    def test_burst_bounds_enforced(self) -> None:
        for name in ARMS:
            validate_arm(name)
        with self.assertRaises(ValueError):
            validate_arm("bad_child", {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 2551, "parent_burst": 0})
        with self.assertRaises(ValueError):
            validate_arm("bad_parent", {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 2550, "parent_burst": 50001})

    def test_plans_deterministic_and_balanced(self) -> None:
        m1 = build_micro1_plan()
        m2 = build_micro1_plan()
        self.assertEqual(m1, m2)
        self.assertEqual(len(m1), 5 * 8)

        c1 = build_track_plan("C_fast")
        c2 = build_track_plan("C_fast")
        self.assertEqual(c1, c2)
        starts = [next(x["stages"][0] for x in c1 if x["block"] == b) for b in range(TRACK_SPECS["C_fast"]["blocks"])]
        self.assertEqual(starts.count("burst"), 3)
        self.assertEqual(starts.count("closed"), 3)

    def test_jitter_schedule_non_overlapping_and_in_bounds(self) -> None:
        sched_p = build_burst_schedule_ns(15.0, "periodic_200ms", 10, 50000)
        sched_j = build_burst_schedule_ns(15.0, "jitter_200ms_pm50ms", 17, 50000)
        self.assertEqual(len(sched_p), 75 * 600)
        self.assertEqual(len(sched_j), 75 * 600)
        self.assertGreaterEqual(min(sched_j), 0)
        self.assertLess(max(sched_j), 15_000_000_000)
        self.assertEqual(sched_j, sorted(sched_j))

    def test_apc_400ms_hysteresis_and_rollback(self) -> None:
        ctl = Apc400Controller(baseline_closed_p99_ms=11.5, initial="H5")
        # 2 burst windows at ~3000 rps with high H5 latency -> switch H5 -> H100
        a1, info1 = ctl.step(1200, 75.0, 0.4)
        self.assertEqual((a1, info1["switched"]), ("H5", False))
        a2, info2 = ctl.step(1200, 76.0, 0.4)
        self.assertEqual((a2, info2["switched"]), ("H100", True))
        # Stay in H100 while burst latency is low/normal (even < 15 ms) and rps ~ 3000
        a3, info3 = ctl.step(1200, 12.0, 0.4)
        self.assertEqual((a3, info3["unsafe"]), ("H100", False))
        # Closed onset triggers 2 unsafe windows -> safety rollback back to H5 ignoring cooldown
        a4, info4 = ctl.step(2200, 51.0, 0.4)
        self.assertTrue(info4["unsafe"])
        self.assertFalse(info4["rollback"])
        a5, info5 = ctl.step(2200, 52.0, 0.4)
        self.assertEqual((a5, info5["rollback"]), ("H5", True))


class Round12EndToEndLocalTests(unittest.TestCase):
    def test_c_workers_and_http_e2e_mock_pipeline(self) -> None:
        kit_dir = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix="r12_test_") as td:
            td_path = Path(td)
            bins = compile_c_workers(kit_dir / "c_workers", td_path / "bin")
            work_dir = td_path / "work"
            out_dir = td_path / "out"
            work_dir.mkdir()

            # 1. Mock micro1 pipeline (no cgroup subtree)
            run_micro1_suite(work_dir, bins["micro_work"], subtree=None, blocks=1, warmup_ms=50, run_ms=150)

            # 2. Mock B4 C HTTP microservice pipeline (burst + closed + trace gz)
            run_app2_track(
                work_dir=work_dir,
                track="B4",
                http_bin=bins["http_work"],
                subtree=None,
                sort_n=128,
                http_rounds=80,
                blocks_override=1,
                scale_s=0.05,
                trace_mode="full",
            )

            # 3. Evaluate & pack into <= 10.5 MiB archives and verify SHA256SUMS.txt
            res = evaluate_and_pack(work_dir=work_dir, out_dir=out_dir, node="testnode")
            self.assertTrue((out_dir / "REPORT.md").exists())
            self.assertTrue((out_dir / "comparison.csv").exists())
            self.assertLessEqual(res["manifest"]["max_archive_bytes"], 10_500_000)

            # Verify every hash in SHA256SUMS.txt & readable zips
            for ln in (out_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
                exp, fname = ln.split(None, 1)
                self.assertEqual(sha256_file(out_dir / fname), exp)
            with zipfile.ZipFile(out_dir / "round12_testnode_meta.zip") as z:
                names = z.namelist()
                self.assertIn("micro1_runs.csv", names)
                self.assertIn("tracks/B4/stages.csv", names)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="Run fast unit tests only (skip C compile e2e)")
    args, rest = ap.parse_known_args()
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(Round12UnitTests))
    if not args.quick:
        suite.addTests(loader.loadTestsFromTestCase(Round12EndToEndLocalTests))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        sys.exit(1)


if __name__ == "__main__":
    main()
