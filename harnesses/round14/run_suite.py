#!/usr/bin/env python3
"""Round 14 experiment executor for C_ablation and C_live_10."""

from __future__ import annotations

import asyncio as aio
import csv
import gzip
import json
import os
import tempfile
import time
from pathlib import Path

from cgroups import (
    cgroup_context,
    proc_stat_steal_idle,
    read_cpu_stat,
    read_proc_stat_cpu,
)
from clients import (
    WorkloadAdapter,
    managed_http_server,
    managed_redis_server,
    run_live_stage_track,
)
from protocol import build_track_plan


def _pin_client_cpu1() -> None:
    if (os.cpu_count() or 1) >= 2 and hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {1})
        except OSError:
            pass


def _diff_stat(after: dict[str, int], before: dict[str, int]) -> dict[str, int]:
    keys = ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec", "nr_bursts", "burst_usec")
    return {k: after.get(k, 0) - before.get(k, 0) for k in keys}


def _write_trace_gz(path: Path, stage_records: list[tuple[int, list[tuple[int, int, int, int, int]]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=5) as f:
        f.write("stage,conn,idx,sched_us,sent_us,done_us\n")
        for stg, recs in stage_records:
            for conn, idx, a_ns, s_ns, d_ns in recs:
                f.write(f"{stg},{conn},{idx},{a_ns // 1000},{s_ns // 1000},{d_ns // 1000}\n")


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def run_live_track(
    work_dir: Path,
    track: str,
    http_bin: Path | None,
    subtree: Path | None,
    blocks_override: int | None = None,
    scale_s: float = 1.0,
    trace_mode: str = "audit",
    local_mock: bool = False,
) -> Path:
    _pin_client_cpu1()
    plan = build_track_plan(track, blocks=blocks_override)
    if scale_s != 1.0:
        for cfg in plan:
            cfg["stage_s"] = round(max(0.4, cfg["stage_s"] * scale_s), 3)
            cfg["warm_s"] = round(cfg["warm_s"] * scale_s, 3)

    track_dir = work_dir / "tracks" / track
    track_dir.mkdir(parents=True, exist_ok=True)
    trace_dir = track_dir / "traces"

    run_rows: list[dict] = []
    stage_rows: list[dict] = []
    window_rows: list[dict] = []

    by_block: dict[int, list[dict]] = {}
    for item in plan:
        by_block.setdefault(item["block"], []).append(item)

    with tempfile.TemporaryDirectory(prefix=f"r14_{track}_") as td:
        sock = Path(td) / "srv.sock"
        for blk, items in sorted(by_block.items()):
            for cfg in sorted(items, key=lambda x: x["order"]):
                arm = cfg["arm"]
                wl = "http_c" if local_mock else cfg["workload"]
                arr = cfg["arrival"]
                t_start = time.monotonic()
                s_pre = read_proc_stat_cpu()
                sched_stats: dict = {}

                with cgroup_context(subtree, arm, study_name=f"study14_{track}") as cg_ctx:
                    if local_mock:
                        assert http_bin is not None
                        mgr = managed_http_server(http_bin, sock, rounds=15, cgroup_ctx=cg_ctx, pin_cpu0=(subtree is not None), stats_out=sched_stats)
                    else:
                        mgr = managed_redis_server(sock, cgroup_ctx=cg_ctx, stats_out=sched_stats)

                    with mgr:
                        ad = WorkloadAdapter(wl, http_rounds=15)
                        aio.run(ad.prepare(sock))
                        stat_pre = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                        pstat_pre = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}

                        res = aio.run(run_live_stage_track(sock, ad, cfg, cg_ctx))

                        stat_post = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                        pstat_post = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}
                        dc = _diff_stat(stat_post, stat_pre)
                        dp = _diff_stat(pstat_post, pstat_pre)

                s_post = read_proc_stat_cpu()
                idle_pct, steal_pct = proc_stat_steal_idle(s_pre, s_post)
                elapsed_s = round(time.monotonic() - t_start, 3)

                for ss in res["stage_summaries"]:
                    stage_rows.append({
                        "track": track,
                        "subgroup": arr,
                        "block": blk,
                        "order": cfg["order"],
                        "arm": arm,
                        "workload": wl,
                        "arrival": arr,
                        "stage": ss["stage"],
                        "mode": ss["mode"],
                        "n": ss["n"],
                        "sched_n": ss["sched_n"],
                        "sched_rps": ss["sched_rps"],
                        "comp_rps": ss["comp_rps"],
                        "rps": ss["rps"],
                        "lat_p50": ss["latency"]["p50"],
                        "lat_p90": ss["latency"]["p90"],
                        "lat_p95": ss["latency"]["p95"],
                        "lat_p99": ss["latency"]["p99"],
                        "lat_p999": ss["latency"]["p999"],
                        "lat_max": ss["latency"]["max"],
                        "steady_p99": ss["steady_latency"]["p99"],
                        "steady_p999": ss["steady_latency"]["p999"],
                        "disp_p99": ss["dispatch"]["p99"],
                        "resp_p99": ss["response"]["p99"],
                    })

                for wr in res["windows"]:
                    window_rows.append({"block": blk, "arm": arm, **wr})

                # In audit mode, keep full per-request traces for blocks 0 and 1 per track so zip size stays < 10.5 MiB
                if trace_mode == "full" or (trace_mode == "audit" and blk < 2):
                    _write_trace_gz(trace_dir / f"b{blk:02d}_{arm}.csv.gz", [(i, r) for i, r in enumerate(res["stage_records"])])

                run_rows.append({
                    "track": track,
                    "subgroup": arr,
                    "block": blk,
                    "order": cfg["order"],
                    "arm": arm,
                    "workload": wl,
                    "cpu_usage_usec": dc["usage_usec"],
                    "nr_periods": dc["nr_periods"],
                    "nr_throttled": dc["nr_throttled"],
                    "throttled_usec": dc["throttled_usec"],
                    "nr_bursts": dc["nr_bursts"],
                    "burst_usec": dc["burst_usec"],
                    "parent_nr_throttled": dp["nr_throttled"],
                    "parent_throttled_usec": dp["throttled_usec"],
                    "sched_wait_sum_ms": sched_stats.get("sched_wait_sum_ms"),
                    "voluntary_ctxt_switches": sched_stats.get("voluntary_ctxt_switches"),
                    "nonvoluntary_ctxt_switches": sched_stats.get("nonvoluntary_ctxt_switches"),
                    "idle_pct": idle_pct,
                    "steal_pct": steal_pct,
                    "duration_s": elapsed_s,
                })

                last_stages = [r for r in stage_rows if r["block"] == blk and r["order"] == cfg["order"]]
                msg = " ".join(f"{r['mode']}:p99={r['lat_p99']:.2f}(st={r['steady_p99']:.2f})ms" for r in last_stages)
                print(f"[{track}] b={blk:02d} arm={arm:14s} {msg} dt={elapsed_s:.1f}s")

    _write_csv(track_dir / "runs.csv", run_rows)
    _write_csv(track_dir / "stages.csv", stage_rows)
    _write_csv(track_dir / "windows.csv", window_rows)
    return track_dir
