#!/usr/bin/env python3
"""Round 12 experiment executor for micro1 (1-vCPU cross-ISA/kernel) and app2 (2-vCPU tracks A/B/C)."""

from __future__ import annotations

import argparse
import asyncio as aio
import csv
import gzip
import json
import os
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from cgroups import CpuStatSampler, add_pid_to_cgroup, cgroup_context, read_cpu_stat
from clients import (
    WorkloadAdapter,
    managed_http_server,
    managed_redis_server,
    run_burst_stage,
    run_cfast_replay,
    run_closed_stage,
)
from protocol import ARMS, TRACK_SPECS, build_micro1_plan, build_track_plan


def _pin_client_cpu1() -> None:
    if (os.cpu_count() or 1) >= 2 and hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {1})
        except OSError:
            pass


def _diff_stat(after: dict[str, int], before: dict[str, int]) -> dict[str, int]:
    keys = (
        "usage_usec",
        "nr_periods",
        "nr_throttled",
        "throttled_usec",
        "nr_bursts",
        "burst_usec",
    )
    return {k: after.get(k, 0) - before.get(k, 0) for k in keys}


def _write_trace_gz(path: Path, stage_records: list[tuple[int, list[tuple[int, int, int, int, int]]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=5) as f:
        f.write("stage,conn,idx,sched_us,sent_us,done_us\n")
        for stg, recs in stage_records:
            for conn, idx, a_ns, s_ns, d_ns in recs:
                f.write(f"{stg},{conn},{idx},{a_ns // 1000},{s_ns // 1000},{d_ns // 1000}\n")


def _write_timeline_gz(path: Path, samples: list[tuple[int, int, int, int, int, int, int, int, int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=5) as f:
        f.write("t_us,usage_usec,nr_periods,nr_throttled,throttled_usec,nr_bursts,burst_usec,parent_nr_throttled,parent_throttled_usec\n")
        for row in samples:
            t_ns, u, np_, nt, tu, nb, bu, pnt, ptu = row
            f.write(f"{t_ns // 1000},{u},{np_},{nt},{tu},{nb},{bu},{pnt},{ptu}\n")


def run_micro1_suite(
    work_dir: Path,
    micro_bin: Path,
    subtree: Path | None,
    blocks: int | None = None,
    warmup_ms: int | None = None,
    run_ms: int | None = None,
    study_name: str = "study12_micro",
) -> Path:
    plan = build_micro1_plan(blocks=blocks)
    if warmup_ms is not None:
        for item in plan:
            item["warmup_ms"] = warmup_ms
    if run_ms is not None:
        for item in plan:
            item["run_ms"] = run_ms

    out_csv = work_dir / "micro1_runs.csv"
    gaps_dir = work_dir / "micro1_gaps"
    gaps_dir.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "block", "order", "arm", "wall_ns", "cpu_ns", "cpu_ratio", "throughput_mops",
        "n_gaps", "max_gap_ms", "gap_p50_ms", "gap_p95_ms", "gap_p99_ms",
        "ge_1ms", "ge_2ms", "ge_5ms", "ge_10ms", "ge_20ms", "ge_50ms",
        "cg_usage_usec", "cg_nr_periods", "cg_nr_throttled", "cg_throttled_usec",
        "cg_nr_bursts", "cg_burst_usec", "parent_nr_throttled", "parent_throttled_usec",
    ]
    rows_out = []

    with tempfile.TemporaryDirectory(prefix="r12_micro_") as td:
        tmp_csv = Path(td) / "gaps.csv"
        for item in plan:
            arm = item["arm"]
            blk = item["block"]
            if tmp_csv.exists():
                tmp_csv.unlink()
            with cgroup_context(subtree, arm, study_name=study_name) as cg_ctx:
                pre_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                pre_p = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}

                def _preexec() -> None:
                    if hasattr(os, "sched_setaffinity"):
                        try:
                            os.sched_setaffinity(0, {0})
                        except OSError:
                            pass

                cmd = [
                    str(micro_bin),
                    "--warmup-ms", str(item["warmup_ms"]),
                    "--run-ms", str(item["run_ms"]),
                    "--thresh-us", str(item["thresh_us"]),
                    "--gaps-csv", str(tmp_csv),
                ]
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, preexec_fn=_preexec)
                add_pid_to_cgroup(cg_ctx, proc.pid)
                stdout_txt, stderr_txt = proc.communicate()
                if proc.returncode != 0:
                    raise RuntimeError(f"micro_work failed ({proc.returncode}): {stderr_txt}")
                summary = json.loads(stdout_txt.strip())

                post_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                post_p = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}
                dc = _diff_stat(post_c, pre_c)
                dp = _diff_stat(post_p, pre_p)

            gz_path = gaps_dir / f"b{blk:02d}_{arm}_gaps.csv.gz"
            with tmp_csv.open("rb") as src_f, gzip.open(gz_path, "wb", compresslevel=5) as dst_f:
                dst_f.write(src_f.read())

            row = {
                "block": blk,
                "order": item["order"],
                "arm": arm,
                "wall_ns": summary["wall_ns"],
                "cpu_ns": summary["cpu_ns"],
                "cpu_ratio": summary["cpu_ratio"],
                "throughput_mops": summary["throughput_mops"],
                "n_gaps": summary["n_gaps"],
                "max_gap_ms": summary["max_gap_ms"],
                "gap_p50_ms": summary["gap_p50_ms"],
                "gap_p95_ms": summary["gap_p95_ms"],
                "gap_p99_ms": summary["gap_p99_ms"],
                "ge_1ms": summary["ge_1ms"],
                "ge_2ms": summary["ge_2ms"],
                "ge_5ms": summary["ge_5ms"],
                "ge_10ms": summary["ge_10ms"],
                "ge_20ms": summary["ge_20ms"],
                "ge_50ms": summary["ge_50ms"],
                "cg_usage_usec": dc["usage_usec"],
                "cg_nr_periods": dc["nr_periods"],
                "cg_nr_throttled": dc["nr_throttled"],
                "cg_throttled_usec": dc["throttled_usec"],
                "cg_nr_bursts": dc["nr_bursts"],
                "cg_burst_usec": dc["burst_usec"],
                "parent_nr_throttled": dp["nr_throttled"],
                "parent_throttled_usec": dp["throttled_usec"],
            }
            rows_out.append(row)
            print(f"[micro1] b={blk:02d} arm={arm:8s} ratio={row['cpu_ratio']:.3f} max={row['max_gap_ms']:.2f}ms ge10={row['ge_10ms']} thr={row['cg_nr_throttled']} burst_us={row['cg_burst_usec']}")

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows_out)
    return out_csv


def run_app2_pilot(
    pilot_dir: Path,
    http_bin: Path,
    subtree: Path | None,
    has_redis: bool,
    sort_n: int,
    http_rounds: int,
    study_name: str = "study12_pilot",
) -> dict:
    """Fast sanity pilot across workloads and H5/H100 (excluded from formal analysis)."""
    _pin_client_cpu1()
    pilot_dir.mkdir(parents=True, exist_ok=True)
    checks = []
    workloads = ["http_c"] + (["redis_lua", "redis_sort"] if has_redis else [])

    with tempfile.TemporaryDirectory(prefix="r12_pilot_") as td:
        td_path = Path(td)
        for wl in workloads:
            for arm in ("H5", "H100"):
                sock = td_path / f"{wl}_{arm}.sock"
                with cgroup_context(subtree, arm, study_name=study_name) as cg_ctx:
                    mgr = (
                        managed_http_server(http_bin, sock, rounds=http_rounds, cgroup_ctx=cg_ctx)
                        if wl == "http_c"
                        else managed_redis_server(sock, cgroup_ctx=cg_ctx)
                    )
                    with mgr:
                        ad = WorkloadAdapter(wl, sort_n=sort_n, http_rounds=http_rounds)
                        aio.run(ad.prepare(sock))
                        b_res = aio.run(run_burst_stage(sock, ad, warm_s=0.6, meas_s=2.0, arrival="periodic_200ms", jitter_seed=42, offset_us=0))
                        c_res = aio.run(run_closed_stage(sock, ad, warm_s=0.4, meas_s=2.0))
                checks.append({
                    "workload": wl,
                    "arm": arm,
                    "burst_n": b_res["n"],
                    "burst_p99_ms": b_res["latency"]["p99"],
                    "burst_disp_p99_ms": b_res["dispatch"]["p99"],
                    "closed_n": c_res["n"],
                    "closed_rps": c_res["rps"],
                    "closed_p99_ms": c_res["latency"]["p99"],
                })
                if b_res["dispatch"]["p99"] > 25.0:
                    raise RuntimeError(f"Pilot failed dispatch backlog gate: {checks[-1]}")

    out = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "passed": True, "checks": checks}
    (pilot_dir / "pilot_summary.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def _save_trace_if_selected(trace_mode: str, block: int, track: str, path: Path, stage_records) -> None:
    if trace_mode == "none":
        return
    if trace_mode == "audit" and track not in ("A2", "C_fast") and block >= 2:
        return
    _write_trace_gz(path, stage_records)


def run_app2_track(
    work_dir: Path,
    track: str,
    http_bin: Path,
    subtree: Path | None,
    sort_n: int,
    http_rounds: int,
    blocks_override: int | None = None,
    scale_s: float = 1.0,
    trace_mode: str = "full",
    baseline_closed_p99_ms: float | None = None,
    study_name: str = "study12",
) -> Path:
    _pin_client_cpu1()
    plan = build_track_plan(track, blocks=blocks_override)
    if scale_s != 1.0:
        for cfg in plan:
            for k in ("warm_burst_s", "burst_s", "warm_closed_s", "closed_s", "stage_s", "warm_s"):
                if k in cfg and cfg[k] > 0:
                    cfg[k] = max(0.4, round(cfg[k] * scale_s, 2))

    track_dir = work_dir / "tracks" / track
    trace_dir = work_dir / "traces" / track
    track_dir.mkdir(parents=True, exist_ok=True)
    trace_dir.mkdir(parents=True, exist_ok=True)

    run_rows = []
    stage_rows = []
    window_rows = []

    with tempfile.TemporaryDirectory(prefix=f"r12_{track}_") as td:
        td_path = Path(td)
        for cfg in plan:
            arm = cfg["arm"]
            blk = cfg["block"]
            wl = cfg["workload"]
            arr = cfg["arrival"]
            sock = td_path / f"b{blk}_{cfg['order']}_{arm}.sock"
            t_start = time.monotonic()

            with cgroup_context(subtree, arm, study_name=study_name) as cg_ctx:
                mgr = (
                    managed_http_server(http_bin, sock, rounds=http_rounds, cgroup_ctx=cg_ctx)
                    if wl == "http_c"
                    else managed_redis_server(sock, cgroup_ctx=cg_ctx)
                )
                with mgr:
                    ad = WorkloadAdapter(wl, sort_n=sort_n, http_rounds=http_rounds)
                    aio.run(ad.prepare(sock))
                    stat_pre = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                    pstat_pre = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}

                    if track == "C_fast":
                        # Dynamically estimate H5 closed baseline p99 from pilot or prior H5 runs in this block if not set
                        eff_base = baseline_closed_p99_ms or 12.0
                        res = aio.run(run_cfast_replay(sock, ad, cfg, cg_ctx, baseline_closed_p99_ms=eff_base))
                        stat_post = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                        pstat_post = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}

                        for ss in res["stage_summaries"]:
                            stage_rows.append({
                                "track": track,
                                "block": blk,
                                "order": cfg["order"],
                                "arm": arm,
                                "workload": wl,
                                "arrival": arr,
                                "stage": ss["stage"],
                                "mode": ss["mode"],
                                "n": ss["n"],
                                "rps": ss["rps"],
                                "lat_p50": ss["latency"]["p50"],
                                "lat_p90": ss["latency"]["p90"],
                                "lat_p95": ss["latency"]["p95"],
                                "lat_p99": ss["latency"]["p99"],
                                "lat_p999": ss["latency"]["p999"],
                                "lat_max": ss["latency"]["max"],
                                "disp_p99": ss["dispatch"]["p99"],
                                "resp_p99": ss["response"]["p99"],
                            })
                        for wr in res["windows"]:
                            window_rows.append({"block": blk, "arm": arm, **wr})
                        _save_trace_if_selected(
                            trace_mode,
                            blk,
                            track,
                            trace_dir / f"b{blk:02d}_{arm}.csv.gz",
                            [(i, r) for i, r in enumerate(res["stage_records"])],
                        )
                    else:
                        sampler = CpuStatSampler(cg_ctx["child"], cg_ctx["parent"], ref_ns=0, interval_s=0.001) if cfg["sample_1ms"] else None
                        all_stage_recs = []
                        if cfg["burst_s"] > 0:
                            b_res = aio.run(
                                run_burst_stage(
                                    sock,
                                    ad,
                                    warm_s=cfg["warm_burst_s"],
                                    meas_s=cfg["burst_s"],
                                    arrival=arr,
                                    jitter_seed=cfg["jitter_seed"],
                                    offset_us=cfg["offset_us"],
                                    sampler=sampler,
                                )
                            )
                            stage_rows.append({
                                "track": track,
                                "block": blk,
                                "order": cfg["order"],
                                "arm": arm,
                                "workload": wl,
                                "arrival": arr,
                                "stage": 0,
                                "mode": "burst",
                                "n": b_res["n"],
                                "rps": b_res["rps"],
                                "lat_p50": b_res["latency"]["p50"],
                                "lat_p90": b_res["latency"]["p90"],
                                "lat_p95": b_res["latency"]["p95"],
                                "lat_p99": b_res["latency"]["p99"],
                                "lat_p999": b_res["latency"]["p999"],
                                "lat_max": b_res["latency"]["max"],
                                "disp_p99": b_res["dispatch"]["p99"],
                                "resp_p99": b_res["response"]["p99"],
                            })
                            all_stage_recs.append((0, b_res["records"]))
                            if cfg["sample_1ms"] and b_res["timeline"]:
                                _write_timeline_gz(track_dir / f"timeline_b{blk:02d}_{arm}.csv.gz", b_res["timeline"])
                        if cfg["closed_s"] > 0:
                            c_res = aio.run(
                                run_closed_stage(
                                    sock,
                                    ad,
                                    warm_s=cfg["warm_closed_s"],
                                    meas_s=cfg["closed_s"],
                                )
                            )
                            stage_rows.append({
                                "track": track,
                                "block": blk,
                                "order": cfg["order"],
                                "arm": arm,
                                "workload": wl,
                                "arrival": arr,
                                "stage": 1,
                                "mode": "closed",
                                "n": c_res["n"],
                                "rps": c_res["rps"],
                                "lat_p50": c_res["latency"]["p50"],
                                "lat_p90": c_res["latency"]["p90"],
                                "lat_p95": c_res["latency"]["p95"],
                                "lat_p99": c_res["latency"]["p99"],
                                "lat_p999": c_res["latency"]["p999"],
                                "lat_max": c_res["latency"]["max"],
                                "disp_p99": c_res["dispatch"]["p99"],
                                "resp_p99": c_res["response"]["p99"],
                            })
                            all_stage_recs.append((1, c_res["records"]))

                        stat_post = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                        pstat_post = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}
                        tag = f"b{blk:02d}_{arm}_{arr}" if track == "A1" else f"b{blk:02d}_{arm}"
                        _save_trace_if_selected(trace_mode, blk, track, trace_dir / f"{tag}.csv.gz", all_stage_recs)

                dc = _diff_stat(stat_post, stat_pre)
                dp = _diff_stat(pstat_post, pstat_pre)
                elapsed_s = round(time.monotonic() - t_start, 3)
                run_rows.append({
                    "track": track,
                    "block": blk,
                    "order": cfg["order"],
                    "arm": arm,
                    "workload": wl,
                    "arrival": arr,
                    "cpu_usage_usec": dc["usage_usec"],
                    "nr_periods": dc["nr_periods"],
                    "nr_throttled": dc["nr_throttled"],
                    "throttled_usec": dc["throttled_usec"],
                    "nr_bursts": dc["nr_bursts"],
                    "burst_usec": dc["burst_usec"],
                    "parent_nr_throttled": dp["nr_throttled"],
                    "parent_throttled_usec": dp["throttled_usec"],
                    "duration_s": elapsed_s,
                })
                last_stages = [r for r in stage_rows if r["block"] == blk and r["order"] == cfg["order"]]
                summary_str = " ".join(f"{r['mode']}:p99={r['lat_p99']:.2f}ms" for r in last_stages)
                print(f"[{track}] b={blk:02d} arm={arm:8s} arr={arr:17s} {summary_str} dt={elapsed_s:.1f}s")

    runs_csv = track_dir / "runs.csv"
    with runs_csv.open("w", newline="", encoding="utf-8") as f:
        fields = [
            "track", "block", "order", "arm", "workload", "arrival",
            "cpu_usage_usec", "nr_periods", "nr_throttled", "throttled_usec",
            "nr_bursts", "burst_usec", "parent_nr_throttled", "parent_throttled_usec", "duration_s",
        ]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(run_rows)

    stages_csv = track_dir / "stages.csv"
    with stages_csv.open("w", newline="", encoding="utf-8") as f:
        fields = [
            "track", "block", "order", "arm", "workload", "arrival",
            "stage", "mode", "n", "rps",
            "lat_p50", "lat_p90", "lat_p95", "lat_p99", "lat_p999", "lat_max",
            "disp_p99", "resp_p99",
        ]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(stage_rows)

    if window_rows:
        win_csv = track_dir / "windows.csv"
        with win_csv.open("w", newline="", encoding="utf-8") as f:
            fields = [
                "block", "arm", "stage", "win_global", "win_local", "label",
                "n", "q99_ms", "previous", "target", "switched", "rollback",
                "unsafe", "cost_ns", "delay_ns",
            ]
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(window_rows)

    return track_dir


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=("micro1", "app2"), required=True)
    ap.add_argument("--tracks", default="A2,A3,A1,B1,B4,C_fast")
    ap.add_argument("--work-dir", type=Path, required=True)
    ap.add_argument("--subtree", type=Path, default=None)
    ap.add_argument("--build-dir", type=Path, default=Path("/tmp/r12_bin"))
    ap.add_argument("--sort-n", type=int, default=512)
    ap.add_argument("--http-rounds", type=int, default=200)
    ap.add_argument("--blocks", type=int, default=None)
    ap.add_argument("--scale-s", type=float, default=1.0)
    ap.add_argument("--trace-mode", choices=("full", "audit", "none"), default="full")
    ap.add_argument("--skip-pilot", action="store_true")
    args = ap.parse_args()

    args.work_dir.mkdir(parents=True, exist_ok=True)
    if args.suite == "micro1":
        micro_bin = args.build_dir / "micro_work"
        run_micro1_suite(args.work_dir, micro_bin, args.subtree, blocks=args.blocks)
    else:
        http_bin = args.build_dir / "http_work"
        tracks = [t.strip() for t in args.tracks.split(",") if t.strip()]
        has_redis = any(TRACK_SPECS[t]["workload"].startswith("redis") for t in tracks)
        base_p99 = None
        if not args.skip_pilot:
            pilot_res = run_app2_pilot(args.work_dir / "pilot", http_bin, args.subtree, has_redis, args.sort_n, args.http_rounds)
            lua_h5 = [c["closed_p99_ms"] for c in pilot_res["checks"] if c["workload"] == "redis_lua" and c["arm"] == "H5"]
            if lua_h5:
                base_p99 = lua_h5[0]
        for tr in tracks:
            run_app2_track(
                work_dir=args.work_dir,
                track=tr,
                http_bin=http_bin,
                subtree=args.subtree,
                sort_n=args.sort_n,
                http_rounds=args.http_rounds,
                blocks_override=args.blocks,
                scale_s=args.scale_s,
                trace_mode=args.trace_mode,
                baseline_closed_p99_ms=base_p99,
            )


if __name__ == "__main__":
    main()
