#!/usr/bin/env python3
"""Local unit & integration tests for Round 13 (bounds, RESP2 array parser, Prop2/Cor1 math,
ApcRateLiveController aliasing & throttled-closed edge cases, micro_work impulse/burst_probe,
http_work memory+SHA256 E2E, M_model & K_burst mock tracks, and chunked packager).
"""

from __future__ import annotations

import argparse
import asyncio as aio
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from clients import (
    ApcRateLiveController,
    WorkloadAdapter,
    managed_http_server,
    read_resp_value,
    run_burst_stage,
    run_clive_rate,
    run_closed_stage,
)
from evaluate import evaluate_and_pack, sha256_file
from preflight import compile_c_workers
from protocol import (
    ARMS,
    TRACK_SPECS,
    build_micro1_plan,
    build_track_plan,
    predict_cor1_finite_wave_us,
    predict_prop2_wall_us,
    validate_arm,
)
from run_suite import run_k_burst_track, run_m_model_track, run_micro1_suite


class Round13UnitTests(unittest.TestCase):
    def test_arms_and_prop2_cor1_math(self) -> None:
        for name in ARMS:
            validate_arm(name)
        with self.assertRaises(ValueError):
            validate_arm("bad_b", {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 2551, "parent_quota": 50000, "parent_period": 100000, "parent_burst": 0})

        p_zero = predict_prop2_wall_us(work_us=20000, quota_us=25500, period_us=50000, r0_us=25500, tau0_us=50000)
        self.assertEqual(p_zero["n_barriers"], 0)
        self.assertAlmostEqual(p_zero["t_pred_us"], 20000.0)

        p_frag = predict_prop2_wall_us(work_us=20000, quota_us=2550, period_us=5000, r0_us=2550, tau0_us=5000)
        self.assertEqual(p_frag["n_barriers"], 7)
        self.assertAlmostEqual(p_frag["t_pred_us"], 37150.0, places=1)

        c_wave = predict_cor1_finite_wave_us(w_burst_us=46800, t_arr_us=40000, quota_us=2550, period_us=5000, r0_us=2550, tau0_us=5000)
        self.assertGreater(c_wave["alpha"], 1.0)
        self.assertGreater(c_wave["t_pred_us"], 80000.0)

    def test_apc_rate_live_fixes_aliasing_and_throttled_closed(self) -> None:
        ctl = ApcRateLiveController(confirm_windows=1, initial="H5")
        arm1, info1 = ctl.step(n_completed=1200, n_offered=1200, active_slot_frac=0.30, slot_cv=1.45, q99_ms=95.0, duration_s=0.4)
        self.assertEqual((arm1, info1["switched"], info1["inferred_mode"]), ("H100", True, "burst"))

        arm2, info2 = ctl.step(n_completed=1200, n_offered=1200, active_slot_frac=0.35, slot_cv=1.30, q99_ms=82.0, duration_s=0.4)
        self.assertEqual((arm2, info2["rollback"], info2["inferred_mode"]), ("H100", False, "burst"))

        arm3, info3 = ctl.step(n_completed=360, n_offered=360, active_slot_frac=1.00, slot_cv=0.12, q99_ms=52.0, duration_s=0.4)
        self.assertEqual((arm3, info3["rollback"], info3["inferred_mode"]), ("H5", True, "closed"))

    def test_resp2_array_parser(self) -> None:
        async def _check():
            sr = aio.StreamReader()
            sr.feed_data(b":5\r\n+OK\r\n*2\r\n$3\r\nfoo\r\n$4\r\nbar!\r\n")
            sr.feed_eof()
            self.assertEqual(await read_resp_value(sr), 5)
            self.assertEqual(await read_resp_value(sr), "OK")
            self.assertEqual(await read_resp_value(sr), [b"foo", b"bar!"])

        aio.run(_check())

    def test_plans_balanced_and_valid(self) -> None:
        self.assertEqual(len(build_micro1_plan()), 40)
        for tr in TRACK_SPECS:
            p = build_track_plan(tr, blocks=2)
            self.assertGreater(len(p), 0)


class Round13EndToEndLocalTests(unittest.TestCase):
    def test_c_workers_tracks_and_packaging(self) -> None:
        import json as _json
        import subprocess as _sub

        kit_dir = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix="r13_test_") as td:
            td_path = Path(td)
            bins = compile_c_workers(kit_dir / "c_workers", td_path / "bin")
            work_dir = td_path / "work"
            out_dir = td_path / "out"
            work_dir.mkdir()

            # Test micro_work burst_probe mode compiles & runs cleanly
            bp_out = _sub.check_output([str(bins["micro_work"]), "--mode", "burst_probe", "--trickle-ms", "50", "--trickle-us", "300", "--run-ms", "40"], text=True)
            self.assertEqual(_json.loads(bp_out.strip())["mode"], "burst_probe")

            run_micro1_suite(work_dir, bins["micro_work"], subtree=None, blocks=1, warmup_ms=40, run_ms=120)
            run_k_burst_track(work_dir, bins["micro_work"], subtree=None, blocks_override=1, scale_s=0.04)
            run_m_model_track(work_dir, bins["micro_work"], subtree=None, lua_us=90.0, has_redis=False, blocks_override=1, scale_s=0.1)

            # Test http_mem + live run_clive_rate path over Unix sockets
            sock = td_path / "hm.sock"
            with managed_http_server(bins["http_work"], sock, rounds=15, mem_kb=512, mem_touches=32, cgroup_ctx={"child": None}):
                ad = WorkloadAdapter("http_mem", http_rounds=15, mem_touches=32)
                aio.run(ad.prepare(sock))
                bres = aio.run(run_burst_stage(sock, ad, 0.2, 0.4, "periodic_200ms", 1, 0, n_conns=4, reqs_per_frame=40))
                cres = aio.run(run_closed_stage(sock, ad, 0.1, 0.3, n_conns=4))
                self.assertGreater(bres["n"], 0)
                self.assertGreater(cres["n"], 0)
                clive_cfg = {"arm": "APC_rate_1w", "stages": ["burst", "closed"], "stage_s": 0.8, "warm_s": 0.4, "offset_us": 0, "jitter_seed": 1}
                clive_res = aio.run(run_clive_rate(sock, ad, clive_cfg, {"child": None, "parent": None}, n_conns=4))
                self.assertEqual(len(clive_res["windows"]), 4)

            res = evaluate_and_pack(work_dir=work_dir, out_dir=out_dir, node="testnode")
            self.assertTrue((out_dir / "REPORT.md").exists())
            self.assertTrue((out_dir / "comparison.csv").exists())
            self.assertLessEqual(res["manifest"]["max_archive_bytes"], 10_500_000)
            for ln in (out_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
                exp, fname = ln.split(None, 1)
                self.assertEqual(sha256_file(out_dir / fname), exp)
            with zipfile.ZipFile(out_dir / "round13_testnode_meta.zip") as z:
                names = z.namelist()
                self.assertIn("micro1_runs.csv", names)
                self.assertIn("tracks/K_burst/k_burst_runs.csv", names)
                self.assertIn("tracks/M_model/model_validation.csv", names)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args, _ = ap.parse_known_args()
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(Round13UnitTests))
    if not args.quick:
        suite.addTests(loader.loadTestsFromTestCase(Round13EndToEndLocalTests))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        sys.exit(1)


if __name__ == "__main__":
    main()
