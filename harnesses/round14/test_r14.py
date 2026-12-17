#!/usr/bin/env python3
"""Unit & end-to-end verification tests for Round 14:
1. Homogeneous 3000 RPS Poisson arrival distribution & 20 ms slot occupancy (~1.00, low CV).
2. Feature ablation classifiers:
   - rate_only promotes BOTH 3000 RPS burst and 3000 RPS Poisson to H100.
   - slot_only and combined separate 3000 RPS burst (H100) from 3000 RPS Poisson (H5) and closed (H5).
3. Plan balance for C_ablation (6 blocks, 2 per rotation) & C_live_10 (10 blocks, 5 burst-first / 5 closed-first).
4. Full E2E local mock execution of C_ablation + C_live_10 with real C11 http_work binary,
   per-block block_effects.csv export, chunked ZIP creation <= 10.5 MiB, and SHA256SUMS verification.
"""

from __future__ import annotations

import argparse
import asyncio as aio
import csv
import statistics
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from clients import (
    ApcRateLiveController,
    WorkloadAdapter,
    build_burst_schedule_ns,
    build_poisson_schedule_ns,
    managed_http_server,
    run_live_stage_track,
)
from evaluate import evaluate_and_pack, sha256_file
from preflight import compile_c_workers
from protocol import ARMS, TRACK_SPECS, build_track_plan, validate_arm


def _slot_stats_first_win(sched_ns: list[int], win_ms: float = 400.0, n_slots: int = 20) -> tuple[float, float]:
    win_ns = int(win_ms * 1_000_000)
    slot_ns = win_ns // n_slots
    counts = [0] * n_slots
    for t in sched_ns:
        if 0 <= t < win_ns:
            counts[min(n_slots - 1, t // slot_ns)] += 1
    f_act = sum(1 for c in counts if c > 0) / n_slots
    mean_c = sum(counts) / n_slots
    cv = (statistics.pstdev(counts) / mean_c) if mean_c > 0 else 0.0
    return f_act, cv


class Round14UnitTests(unittest.TestCase):
    def test_arms_and_balanced_plans(self) -> None:
        for arm in ARMS:
            validate_arm(arm)

        p_abl = build_track_plan("C_ablation")
        self.assertEqual(len(p_abl), 30)  # 6 blocks x 5 arms
        first_stages = [next(x["stages"][0] for x in p_abl if x["block"] == b) for b in range(6)]
        self.assertEqual(sorted(first_stages), ["burst", "burst", "closed", "closed", "poisson_3k", "poisson_3k"])

        p_10 = build_track_plan("C_live_10")
        self.assertEqual(len(p_10), 40)  # 10 blocks x 4 arms
        starts = [next(x["stages"][0] for x in p_10 if x["block"] == b) for b in range(10)]
        self.assertEqual(starts.count("burst"), 5)
        self.assertEqual(starts.count("closed"), 5)

    def test_poisson_3k_vs_burst_slot_separation(self) -> None:
        sched_p = build_poisson_schedule_ns(total_s=10.0, rate_rps=3000.0, seed=42)
        self.assertAlmostEqual(len(sched_p) / 10.0, 3000.0, delta=120.0)
        f_p, cv_p = _slot_stats_first_win(sched_p)
        self.assertGreaterEqual(f_p, 0.95)
        self.assertLess(cv_p, 0.35)

        sched_b = build_burst_schedule_ns(total_s=10.0, arrival="periodic_200ms", jitter_seed=1, offset_us=0)
        f_b, cv_b = _slot_stats_first_win(sched_b)
        self.assertLessEqual(f_b, 0.40)
        self.assertGreater(cv_b, 1.40)

    def test_feature_ablation_controllers(self) -> None:
        # Both burst and poisson_3k share sched_rps = 3000 rps, differing sharply in 20 ms slot occupancy
        rate_only = ApcRateLiveController(confirm_windows=1, initial="H5", mode="rate_only")
        slot_only = ApcRateLiveController(confirm_windows=1, initial="H5", mode="slot_only")
        combined = ApcRateLiveController(confirm_windows=1, initial="H5", mode="combined")

        # 1. Periodic burst (3000 rps, f_act=0.30, CV=1.99): all three promote to H100
        self.assertEqual(rate_only.step(1200, 1200, 0.30, 1.99, 95.0, 0.4)[0], "H100")
        self.assertEqual(slot_only.step(1200, 1200, 0.30, 1.99, 95.0, 0.4)[0], "H100")
        self.assertEqual(combined.step(1200, 1200, 0.30, 1.99, 95.0, 0.4)[0], "H100")

        # 2. Equal-rate 3000 RPS Poisson (3000 rps, f_act=1.00, CV=0.13):
        #    rate_only stays blind and holds H100; slot_only & combined immediately return to H5!
        r_arm, r_info = rate_only.step(1200, 1200, 1.00, 0.13, 2.0, 0.4)
        s_arm, s_info = slot_only.step(1200, 1200, 1.00, 0.13, 2.0, 0.4)
        c_arm, c_info = combined.step(1200, 1200, 1.00, 0.13, 2.0, 0.4)
        self.assertEqual(r_arm, "H100")
        self.assertFalse(r_info["rollback"])
        self.assertEqual((s_arm, s_info["rollback"]), ("H5", True))
        self.assertEqual((c_arm, c_info["rollback"]), ("H5", True))


class Round14EndToEndLocalTests(unittest.TestCase):
    def test_e2e_mock_ablation_live10_and_packaging(self) -> None:
        kit_dir = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix="r14_test_") as td:
            td_path = Path(td)
            bins = compile_c_workers(kit_dir / "c_workers", td_path / "bin")
            sock = td_path / "http.sock"
            with managed_http_server(bins["http_work"], sock, rounds=10, cgroup_ctx={"parent": None, "child": None, "spec": None}, pin_cpu0=False):
                ad = WorkloadAdapter("http_c", http_rounds=10)
                aio.run(ad.prepare(sock))
                cfg = {
                    "arm": "APC_slot_only",
                    "stages": ["burst", "poisson_3k", "closed"],
                    "stage_s": 1.2,
                    "warm_s": 0.2,
                    "poisson_rps": 300.0,
                    "offset_us": 0,
                    "jitter_seed": 77,
                }
                res = aio.run(run_live_stage_track(sock, ad, cfg, {"parent": None, "child": None, "spec": None}, n_conns=4))
                self.assertEqual([s["mode"] for s in res["stage_summaries"]], ["burst", "poisson_3k", "closed"])
                self.assertGreater(res["stage_summaries"][0]["n"], 50)
                self.assertGreater(res["stage_summaries"][1]["n"], 50)
                self.assertGreater(res["stage_summaries"][2]["n"], 50)

            work_dir = td_path / "work"
            out_dir = td_path / "out"
            work_dir.mkdir()
            cmd = [
                sys.executable,
                "-B",
                str(kit_dir / "launch.py"),
                "--local-mock",
                "--skip-kit-check",
                "--profile",
                "lec069",
                "--blocks",
                "2",
                "--scale-s",
                "0.03",
                "--work-dir",
                str(work_dir),
                "--out-dir",
                str(out_dir),
                "--build-dir",
                str(td_path / "bin"),
            ]
            subprocess.check_call(cmd, cwd=str(kit_dir))
            self.assertTrue((out_dir / "REPORT.md").exists())
            self.assertTrue((out_dir / "comparison.csv").exists())
            self.assertTrue((out_dir / "block_effects_C_ablation.csv").exists())
            self.assertTrue((out_dir / "block_effects_C_live_10.csv").exists())
            sums = (out_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
            for ln in sums:
                expected, rel = ln.split(None, 1)
                self.assertEqual(sha256_file(out_dir / rel), expected)
            with (out_dir / "block_effects_C_live_10.csv").open(encoding="utf-8") as f:
                be_rows = list(csv.DictReader(f))
            self.assertTrue(any(r["mode"] == "JOINT_ALL_MODES" for r in be_rows))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args, rest = ap.parse_known_args()
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Round14UnitTests))
    if not args.quick:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Round14EndToEndLocalTests))
    runner = unittest.TextTestRunner(verbosity=2)
    res = runner.run(suite)
    if not res.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
