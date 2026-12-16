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


def main() -> None:
    res = {
        "a2_repeated_measures": verify_a2_repeated_measures(),
        "cfast_window_audit": verify_cfast_windows(),
        "a2_1ms_timelines": verify_timeline_sample(),
    }
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
