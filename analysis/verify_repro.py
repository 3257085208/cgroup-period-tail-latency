#!/usr/bin/env python3
"""Standalone reproducibility verifier for key Round 12 telemetry & statistical claims."""

from __future__ import annotations

import csv
import gzip
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R12_69 = ROOT / "data" / "round12_results" / "LEC-069"
DERIVED = json.loads((ROOT / "data" / "r12_derived.json").read_text(encoding="utf-8"))


def verify_a2_repeated_measures() -> dict:
    srows = list(csv.DictReader((R12_69 / "tracks" / "A2" / "stages.csv").open(encoding="utf-8")))
    rrows = list(csv.DictReader((R12_69 / "tracks" / "A2" / "runs.csv").open(encoding="utf-8")))
    rmap = {(int(r["block"]), r["arm"]): r for r in rrows}

    pts = []
    for s in srows:
        blk, arm = int(s["block"]), s["arm"]
        r = rmap[(blk, arm)]
        pts.append((blk, arm, int(r["throttled_usec"]) / 1e6, float(s["lat_p99"])))

    # Fixed-effects block demeaning (repeated-measures correlation)
    by_blk = {}
    for blk, arm, xs, ys in pts:
        by_blk.setdefault(blk, []).append((xs, ys))
    dx, dy = [], []
    for blk, vals in by_blk.items():
        mx = statistics.mean(v[0] for v in vals)
        my = statistics.mean(v[1] for v in vals)
        for xs, ys in vals:
            dx.append(xs - mx)
            dy.append(ys - my)
    num = sum(a * b for a, b in zip(dx, dy))
    den = math.sqrt(sum(a * a for a in dx) * sum(b * b for b in dy))
    r_rm = num / den
    df = len(pts) - len(by_blk) - 1  # N - k - 1 = 20 - 4 - 1 = 15
    t_stat = r_rm * math.sqrt(df / max(1e-12, 1.0 - r_rm * r_rm))

    # Pooled correlation
    px = [v[2] for v in pts]
    py = [v[3] for v in pts]
    mpx, mpy = statistics.mean(px), statistics.mean(py)
    r_pool = sum((a - mpx) * (b - mpy) for a, b in zip(px, py)) / math.sqrt(
        sum((a - mpx) ** 2 for a in px) * sum((b - mpy) ** 2 for b in py)
    )
    assert abs(r_rm - DERIVED["mechanisms"]["a2"]["rm_corr_throttled_s_p99"]) < 1e-3
    assert df == DERIVED["mechanisms"]["a2"]["rm_df"]
    return {"n_obs": len(pts), "blocks": len(by_blk), "df": df, "r_rm": round(r_rm, 4), "t_stat": round(t_stat, 3), "r_pooled": round(r_pool, 4)}


def verify_cfast_windows() -> dict:
    wrows = list(csv.DictReader((R12_69 / "tracks" / "C_fast" / "windows.csv").open(encoding="utf-8")))
    closed_static = [int(w["n"]) / 0.4 for w in wrows if w["arm"] != "APC_400ms" and w["label"] == "closed"]
    apc_burst_rb = sum(1 for w in wrows if w["arm"] == "APC_400ms" and w["label"] == "burst" and w["rollback"] == "True")
    apc_burst_sw = sum(1 for w in wrows if w["arm"] == "APC_400ms" and w["label"] == "burst" and w["switched"] == "True" and w["rollback"] != "True")
    assert min(closed_static) > 4800.0
    assert apc_burst_rb == 93
    return {
        "total_windows": len(wrows),
        "min_closed_static_rps": round(min(closed_static), 1),
        "closed_below_4800": sum(1 for x in closed_static if x < 4800.0),
        "apc_400ms_burst_promotions": apc_burst_sw,
        "apc_400ms_burst_false_rollbacks": apc_burst_rb,
    }


def verify_timeline_sample() -> dict:
    tl_files = sorted((R12_69 / "tracks" / "A2").glob("timeline_*.csv.gz"))
    assert len(tl_files) == 20
    with gzip.open(tl_files[0], "rt", encoding="utf-8") as f:
        n_lines = sum(1 for _ in f) - 1
    return {"a2_timeline_files": len(tl_files), "first_timeline_samples": n_lines}


def verify_round13_claims() -> dict:
    r13_69 = ROOT / "data" / "round13_results" / "LEC-069"
    r13_58 = ROOT / "data" / "round13_results" / "LEC-058"
    mv69 = list(csv.DictReader((r13_69 / "tracks" / "M_model" / "model_validation.csv").open(encoding="utf-8")))
    mv58 = list(csv.DictReader((r13_58 / "tracks" / "M_model" / "model_validation.csv").open(encoding="utf-8")))
    imp69_mae = statistics.mean(abs(float(r["e_model_ms"])) for r in mv69 if r["kind"] == "impulse")
    imp58_mae = statistics.mean(abs(float(r["e_model_ms"])) for r in mv58 if r["kind"] == "impulse")
    assert abs(imp69_mae - 2.520) < 0.01
    assert abs(imp58_mae - 2.609) < 0.01

    cw = list(csv.DictReader((r13_69 / "tracks" / "C_live_rate" / "windows.csv").open(encoding="utf-8")))
    burst_frac = statistics.median(float(w["active_slot_frac"]) for w in cw if w["label"] == "burst")
    closed_frac = statistics.median(float(w["active_slot_frac"]) for w in cw if w["label"] == "closed")
    assert burst_frac <= 0.35 and closed_frac >= 0.90
    apc_rb_400 = sum(1 for w in cw if w["arm"] == "APC_400ms" and w["label"] == "burst" and w["rollback"] == "True")
    apc_rb_1w = sum(1 for w in cw if w["arm"] == "APC_rate_1w" and w["label"] == "burst" and w["rollback"] == "True")
    apc_rb_2w = sum(1 for w in cw if w["arm"] == "APC_rate_2w" and w["label"] == "burst" and w["rollback"] == "True")
    assert apc_rb_400 == 88 and apc_rb_1w == 1 and apc_rb_2w == 0

    hs69 = list(csv.DictReader((r13_69 / "tracks" / "H_sib" / "runs.csv").open(encoding="utf-8")))
    par_a5_h100 = statistics.median(int(r["parent_throttled_usec"]) for r in hs69 if r["arm"] == "A5_cont_H100") / 1e6
    return {
        "m_model_impulse_mae_ms": {"LEC-069": round(imp69_mae, 3), "LEC-058": round(imp58_mae, 3)},
        "c_live_rate_burst_rollbacks": {"APC_400ms": apc_rb_400, "APC_rate_1w": apc_rb_1w, "APC_rate_2w": apc_rb_2w},
        "c_live_rate_active_slot_frac_med": {"burst": round(burst_frac, 3), "closed": round(closed_frac, 3)},
        "h_sib_a5_cont_h100_parent_thr_s": round(par_a5_h100, 3),
    }


def verify_round14_claims() -> dict:
    from pathlib import Path
    repo_root = Path(__file__).resolve().parents[1]
    gta = json.loads((repo_root / "data" / "global_trace_audit.json").read_text(encoding="utf-8"))
    assert gta["total_runs_or_stage_units"] == 1927
    assert gta["total_generated_requests_accounted"] == 298423879
    assert gta["total_formally_analyzed_requests"] == 295026417

    r14_dir = repo_root / "data" / "round14_results"
    wins = list(csv.DictReader((r14_dir / "LEC-069" / "tracks" / "C_ablation" / "windows.csv").open(encoding="utf-8")))
    ablation = {}
    for arm in ("APC_rate_only", "APC_slot_only", "APC_combined"):
        p3k = [w for w in wins if w["arm"] == arm and w["label"] == "poisson_3k"]
        cls = [w for w in wins if w["arm"] == arm and w["label"] == "closed"]
        pct_h100 = round(100.0 * sum(1 for w in p3k if w["target"] == "H100") / len(p3k), 2)
        cls_rb = sum(1 for w in cls if w["rollback"] == "True")
        ablation[arm] = {"poisson_3k_pct_H100": pct_h100, "closed_rollbacks": cls_rb}
    assert ablation["APC_rate_only"]["poisson_3k_pct_H100"] == 100.0
    assert ablation["APC_slot_only"]["poisson_3k_pct_H100"] < 1.0
    assert ablation["APC_combined"]["poisson_3k_pct_H100"] < 1.0
    assert ablation["APC_combined"]["closed_rollbacks"] == 0

    live10 = {}
    for host in ("LEC-069", "LEC-058"):
        comp_rows = {
            (r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"]))
            for r in csv.DictReader((r14_dir / host / "comparison.csv").open(encoding="utf-8"))
            if r["track"] == "C_live_10"
        }
        summ = json.loads((r14_dir / host / "summary.json").read_text(encoding="utf-8"))["tracks"]["C_live_10"]
        be = list(csv.DictReader((r14_dir / host / "block_effects_C_live_10.csv").open(encoding="utf-8")))
        st = list(csv.DictReader((r14_dir / host / "tracks" / "C_live_10" / "stages.csv").open(encoding="utf-8")))
        b1w = [r for r in be if r["arm"] == "APC_rate_1w" and r["mode"] == "burst"]
        st_1w = [r for r in st if r["arm"] == "APC_rate_1w" and r["mode"] == "burst"]
        st_h5 = [r for r in st if r["arm"] == "H5" and r["mode"] == "burst"]
        ba = comp_rows[("periodic_200ms|both_all|p99_vs_H5", "APC_rate_1w")]
        bs = comp_rows[("periodic_200ms|both_steady|p99_vs_H5", "APC_rate_1w")]
        live10[host] = {
            "steal_pct_max": summ["steal_pct_max"],
            "1w_burst_all": comp_rows[("periodic_200ms|burst|p99_vs_H5", "APC_rate_1w")][0],
            "1w_burst_steady": comp_rows[("periodic_200ms|burst|steady_p99_vs_H5", "APC_rate_1w")][0],
            "1w_both_all": ba[0],
            "1w_both_all_ci": [ba[1], ba[2]],
            "1w_both_steady": bs[0],
            "1w_both_steady_ci": [bs[1], bs[2]],
            "2w_both_steady": comp_rows[("periodic_200ms|both_steady|p99_vs_H5", "APC_rate_2w")][0],
            "1w_burst_wins_whole": f"{sum(1 for r in b1w if float(r['ratio_all_vs_H5']) < 1.0)}/{len(b1w)}",
            "1w_burst_wins_steady": f"{sum(1 for r in b1w if float(r['ratio_steady_vs_H5']) < 1.0)}/{len(b1w)}",
            "stages_disp_gt3ms": sum(1 for r in st if float(r["disp_p99"]) > 3.0),
            "h5_burst_disp_p99_med": round(statistics.median(float(r["disp_p99"]) for r in st_h5), 3),
            "1w_burst_disp_p99_med": round(statistics.median(float(r["disp_p99"]) for r in st_1w), 3),
            "h5_burst_resp_p99_med": round(statistics.median(float(r["resp_p99"]) for r in st_h5), 3),
            "1w_burst_resp_p99_med": round(statistics.median(float(r["resp_p99"]) for r in st_1w), 3),
        }
        assert float(live10[host]["steal_pct_max"]) == 0.0
        assert live10[host]["1w_both_steady_ci"][1] < 1.0
    assert live10["LEC-069"]["1w_both_all_ci"][1] < 1.0
    assert live10["LEC-058"]["1w_both_all_ci"][1] > 1.0
    assert live10["LEC-069"]["stages_disp_gt3ms"] == 9
    assert live10["LEC-058"]["stages_disp_gt3ms"] == 0
    return {
        "global_totals": {
            "runs": gta["total_runs_or_stage_units"],
            "generated": gta["total_generated_requests_accounted"],
            "formal": gta["total_formally_analyzed_requests"],
        },
        "c_ablation_poisson_3k": ablation,
        "c_live_10_dual_host": live10,
    }


def main() -> None:
    res = {
        "a2_repeated_measures": verify_a2_repeated_measures(),
        "cfast_window_audit": verify_cfast_windows(),
        "a2_1ms_timelines": verify_timeline_sample(),
        "round13_remediation_audit": verify_round13_claims(),
        "round14_ablation_and_dual_host": verify_round14_claims(),
    }
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
