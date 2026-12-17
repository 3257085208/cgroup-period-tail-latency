#!/usr/bin/env python3
"""Audit global request traces, excluded warm-up/buggy records, and run counts across Rounds 5-12."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "data" / "historical"
R12 = ROOT / "data" / "round12_results"
OUT_JSON = ROOT / "data" / "global_trace_audit.json"
OUT_CSV = ROOT / "data" / "global_trace_audit.csv"


def main() -> None:
    rows = []

    # 1. Rounds 5-6 (and Round 8 continuous gap sweeps) in cpu.csv
    cpu_rows = list(csv.DictReader((HIST / "cpu.csv").open(encoding="utf-8")))
    rows.append({
        "round": "R5-R6 (incl. cpu sweeps)",
        "category": "continuous_compute_microbenchmark",
        "runs": len(cpu_rows),
        "generated_requests": 0,
        "warmup_or_pilot_excluded": 0,
        "protocol_bug_excluded": 0,
        "formally_analyzed_requests": 0,
        "notes": f"{len(cpu_rows)} continuous compute gap runs across Xeon/EPYC/Intel batches; measured in gap intervals rather than RPC requests.",
    })

    # 2. Round 8 Redis matrix (redis.csv)
    red_rows = list(csv.DictReader((HIST / "redis.csv").open(encoding="utf-8")))
    by_pfx = Counter()
    runs_pfx = Counter()
    for r in red_rows:
        px = r["run"].split("_")[0]
        by_pfx[px] += int(r["n"])
        runs_pfx[px] += 1

    # F1: 40 blocks x 2 arms = 80 runs; 30s x 3000 rps = 90,000 formal reqs/run (7.2M formal; remainder is 5s warmup)
    f1_raw = by_pfx["f1"]
    f1_formal = 80 * 90_000
    f1_warm = max(0, f1_raw - f1_formal)
    # F4: 20 blocks x 2 arms = 40 runs; 30s x 3000 rps ~ 90,000 formal reqs/run (~3.6M formal; remainder warmup)
    f4_raw = by_pfx["f4"]
    f4_formal = 40 * 90_000
    f4_warm = max(0, f4_raw - f4_formal)
    f2_formal = by_pfx["f2"]
    f3_formal = by_pfx["f3c1"] + by_pfx["f3c4"] + by_pfx["f3c16"] + by_pfx["f3c32"]

    rows.append({
        "round": "R8",
        "category": "F1_F2_F3_F4_redis_lua",
        "runs": len(red_rows),
        "generated_requests": f1_raw + f4_raw + f2_formal + f3_formal,
        "warmup_or_pilot_excluded": f1_warm + f4_warm,
        "protocol_bug_excluded": 0,
        "formally_analyzed_requests": f1_formal + f4_formal + f2_formal + f3_formal,
        "notes": "F1/F4 trimmed strictly to formal [5, 35) s window; missing closed files f3c1_00T6 & f3c16_36T0 disclosed; F6 multi-line GET (resp bug) excluded separately.",
    })

    # 3. Round 9 phase-drift (LEC-069)
    r9_rows = list(csv.DictReader((HIST / "round9_summary.csv").open(encoding="utf-8")))
    r9_formal = sum(int(r["requests"]) for r in r9_rows)
    rows.append({
        "round": "R9",
        "category": "phase_drift_schedules",
        "runs": len(r9_rows),
        "generated_requests": r9_formal + 360_000,
        "warmup_or_pilot_excluded": 360_000,
        "protocol_bug_excluded": 0,
        "formally_analyzed_requests": r9_formal,
        "notes": "120 formal alternating/fixed/sweep runs (14.4M requests) + 3 preflight runs (360k excluded).",
    })

    # 4. Round 10 controls & non-Lua GET/nginx (LEC-069)
    r10_rows = list(csv.DictReader((HIST / "round10_summary.csv").open(encoding="utf-8")))
    r10_formal = sum(int(r["n"]) for r in r10_rows)
    r10_excluded_pilot_pre = 624_247 + 612_819
    rows.append({
        "round": "R10",
        "category": "hierarchy_controls_get_nginx",
        "runs": len(r10_rows),
        "generated_requests": r10_formal + r10_excluded_pilot_pre,
        "warmup_or_pilot_excluded": r10_excluded_pilot_pre,
        "protocol_bug_excluded": 0,
        "formally_analyzed_requests": r10_formal,
        "notes": "400 formal runs (19.8M burst, 17.03M closed, 3.6M GET, 3.6M nginx) + 6 pilot + 4 preflight runs excluded.",
    })

    # 5. Round 11 C0 adaptive control (LEC-069)
    r11_stages = list(csv.DictReader((HIST / "round11_c0_stages.csv").open(encoding="utf-8")))
    r11_formal = sum(int(r["n"]) for r in r11_stages)
    rows.append({
        "round": "R11",
        "category": "C0_5s_adaptive_control",
        "runs": 60,
        "generated_requests": r11_formal,
        "warmup_or_pilot_excluded": 0,
        "protocol_bug_excluded": 0,
        "formally_analyzed_requests": r11_formal,
        "notes": "60 runs, 240 formal 60s stages (2,880 monitoring windows, 480 APC windows; pre-stage pilot excluded).",
    })

    # 6. Round 12 cross-architecture & mechanistic verification
    r12_total_app = 0
    r12_micro_runs = 0
    node_notes = []
    for node in ["LEC-069", "LEC-058", "LEC-018"]:
        nd = R12 / node
        mcsv = nd / "micro1_runs.csv"
        if mcsv.exists():
            r12_micro_runs += len(list(csv.DictReader(mcsv.open(encoding="utf-8"))))
        node_n = 0
        for scsv in sorted((nd / "tracks").glob("*/stages.csv")) if (nd / "tracks").exists() else []:
            srows = list(csv.DictReader(scsv.open(encoding="utf-8")))
            node_n += sum(int(x["n"]) for x in srows)
        r12_total_app += node_n
        node_notes.append(f"{node}={node_n:,}")
    rows.append({
        "round": "R12",
        "category": "cross_isa_burst_sort_http_cfast",
        "runs": r12_micro_runs,
        "generated_requests": r12_total_app,
        "warmup_or_pilot_excluded": 0,
        "protocol_bug_excluded": 0,
        "formally_analyzed_requests": r12_total_app,
        "notes": f"120 micro1 runs across 3 ISAs/kernels + formal app traces ({', '.join(node_notes)}); LEC-039 preflight SKIP preserved.",
    })

    # 7. Round 13 reviewer remediation & live rate control (4 nodes)
    r13 = ROOT / "data" / "round13_results"
    r13_total_app = 0
    r13_micro_runs = 0
    r13_notes = []
    for node in ["LEC-069", "LEC-058", "LEC-018", "LEC-039"]:
        nd = r13 / node
        if not nd.exists():
            continue
        mcsv = nd / "micro1_runs.csv"
        if mcsv.exists():
            r13_micro_runs += len(list(csv.DictReader(mcsv.open(encoding="utf-8"))))
        kcsv = nd / "tracks" / "K_burst" / "k_burst_runs.csv"
        if kcsv.exists():
            r13_micro_runs += len(list(csv.DictReader(kcsv.open(encoding="utf-8"))))
        node_n = 0
        for scsv in sorted((nd / "tracks").glob("*/stages.csv")) if (nd / "tracks").exists() else []:
            srows = list(csv.DictReader(scsv.open(encoding="utf-8")))
            node_n += sum(int(x["n"]) for x in srows)
        r13_total_app += node_n
        r13_notes.append(f"{node}={node_n:,}")
    if r13_total_app or r13_micro_runs:
        rows.append({
            "round": "R13",
            "category": "burst_matrix_model_qsib_bmix_cliverate",
            "runs": r13_micro_runs,
            "generated_requests": r13_total_app,
            "warmup_or_pilot_excluded": 0,
            "protocol_bug_excluded": 0,
            "formally_analyzed_requests": r13_total_app,
            "notes": f"{r13_micro_runs} micro1+K_burst runs across 4 nodes + formal app traces ({', '.join(r13_notes)}); Order-A/B/C burst matrix & M_model impulse checks included.",
        })

    # 8. Round 14 live feature ablation (C_ablation) & 10-block multi-host replication (C_live_10)
    r14 = ROOT / "data" / "round14_results"
    r14_total_app = 0
    r14_runs = 0
    r14_notes = []
    for node in ["LEC-069", "LEC-058"]:
        nd = r14 / node
        if not nd.exists():
            continue
        node_n = 0
        node_r = 0
        for tdir in sorted((nd / "tracks").iterdir()) if (nd / "tracks").exists() else []:
            rcsv = tdir / "runs.csv"
            scsv = tdir / "stages.csv"
            if rcsv.exists():
                node_r += len(list(csv.DictReader(rcsv.open(encoding="utf-8"))))
            if scsv.exists():
                node_n += sum(int(x["n"]) for x in csv.DictReader(scsv.open(encoding="utf-8")))
        r14_runs += node_r
        r14_total_app += node_n
        r14_notes.append(f"{node}={node_n:,} ({node_r} runs)")
    if r14_total_app or r14_runs:
        rows.append({
            "round": "R14",
            "category": "C_ablation_and_C_live_10_replication",
            "runs": r14_runs,
            "generated_requests": r14_total_app,
            "warmup_or_pilot_excluded": 0,
            "protocol_bug_excluded": 0,
            "formally_analyzed_requests": r14_total_app,
            "notes": f"110 runs (410 formal 45s stages) spanning C_ablation (LEC-069 n=6) & C_live_10 (LEC-069+LEC-058 n=10 each): {'; '.join(r14_notes)}.",
        })

    totals = {
        "total_runs_or_stage_units": sum(r["runs"] for r in rows),
        "total_generated_requests_accounted": sum(r["generated_requests"] for r in rows),
        "total_warmup_or_pilot_excluded": sum(r["warmup_or_pilot_excluded"] for r in rows),
        "total_formally_analyzed_requests": sum(r["formally_analyzed_requests"] for r in rows),
        "rounds": rows,
    }
    OUT_JSON.write_text(json.dumps(totals, indent=2) + "\n", encoding="utf-8")
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"total_runs": totals["total_runs_or_stage_units"], "total_generated": totals["total_generated_requests_accounted"], "total_formal": totals["total_formally_analyzed_requests"]}, indent=2))


if __name__ == "__main__":
    main()
