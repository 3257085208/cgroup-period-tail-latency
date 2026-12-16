#!/usr/bin/env python3
"""Round 13 experiment executor across all 7 review tracks (K_burst, M_model, Q_sens, W_ratio, H_sib, B_mix, C_live_rate)."""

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

from cgroups import (
    add_pid_to_cgroup,
    cgroup_context,
    proc_stat_steal_idle,
    read_cpu_stat,
    read_proc_sched_stats,
    read_proc_stat_cpu,
    sibling_cgroup_context,
)
from clients import (
    CpuStatSampler,
    WorkloadAdapter,
    managed_http_server,
    managed_redis_server,
    run_burst_stage,
    run_clive_rate,
    run_closed_stage,
)
from protocol import (
    ARMS,
    TRACK_SPECS,
    build_micro1_plan,
    build_track_plan,
    predict_cor1_finite_wave_us,
    predict_prop2_wall_us,
)


def _pin_client_cpu1() -> None:
    if (os.cpu_count() or 1) >= 2 and hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {1})
        except OSError:
            pass


def _pin_cpu0() -> None:
    if hasattr(os, "sched_setaffinity"):
        try:
            os.sched_setaffinity(0, {0})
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


def _write_timeline_gz(path: Path, samples: list[tuple[int, int, int, int, int, int, int, int, int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=5) as f:
        f.write("t_us,usage_usec,nr_periods,nr_throttled,throttled_usec,nr_bursts,burst_usec,parent_nr_throttled,parent_throttled_usec\n")
        for row in samples:
            t_ns, u, np_, nt, tu, nb, bu, pnt, ptu = row
            f.write(f"{t_ns // 1000},{u},{np_},{nt},{tu},{nb},{bu},{pnt},{ptu}\n")


def _save_trace_if_selected(trace_mode: str, block: int, track: str, path: Path, stage_records) -> None:
    if trace_mode == "none":
        return
    if trace_mode == "audit" and track not in ("M_model", "C_live_rate") and block >= 2:
        return
    _write_trace_gz(path, stage_records)


def run_micro1_suite(
    work_dir: Path,
    micro_bin: Path,
    subtree: Path | None,
    blocks: int | None = None,
    warmup_ms: int | None = None,
    run_ms: int | None = None,
    study_name: str = "study13_micro",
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
        "idle_pct", "steal_pct",
    ]
    rows_out = []

    with tempfile.TemporaryDirectory(prefix="r13_micro_") as td:
        tmp_csv = Path(td) / "gaps.csv"
        for item in plan:
            arm = item["arm"]
            blk = item["block"]
            if tmp_csv.exists():
                tmp_csv.unlink()
            with cgroup_context(subtree, arm, study_name=study_name) as cg_ctx:
                pre_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                pre_p = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}
                s_pre = read_proc_stat_cpu()
                cmd = [
                    str(micro_bin),
                    "--warmup-ms", str(item["warmup_ms"]),
                    "--run-ms", str(item["run_ms"]),
                    "--thresh-us", str(item["thresh_us"]),
                    "--gaps-csv", str(tmp_csv),
                ]
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, preexec_fn=_pin_cpu0)
                add_pid_to_cgroup(cg_ctx, proc.pid)
                stdout_txt, stderr_txt = proc.communicate()
                if proc.returncode != 0:
                    raise RuntimeError(f"micro_work failed ({proc.returncode}): {stderr_txt}")
                summary = json.loads(stdout_txt.strip())
                s_post = read_proc_stat_cpu()
                idle_pct, steal_pct = proc_stat_steal_idle(s_pre, s_post)
                post_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                post_p = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}
                dc, dp = _diff_stat(post_c, pre_c), _diff_stat(post_p, pre_p)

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
                "idle_pct": idle_pct,
                "steal_pct": steal_pct,
            }
            rows_out.append(row)
            print(f"[micro1] b={blk:02d} arm={arm:8s} ratio={row['cpu_ratio']:.3f} max={row['max_gap_ms']:.2f}ms steal={steal_pct:.2f}%")

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows_out)
    return out_csv


def run_k_burst_track(
    work_dir: Path,
    micro_bin: Path,
    subtree: Path | None,
    blocks_override: int | None = None,
    scale_s: float = 1.0,
) -> Path:
    """Matched 4-arm scheduler dispatch & context-switch telemetry track (CFS vs EEVDF cross-node contrast)."""
    track_dir = work_dir / "tracks" / "K_burst"
    track_dir.mkdir(parents=True, exist_ok=True)
    plan = build_track_plan("K_burst", blocks=blocks_override)
    rows_out = []
    for item in plan:
        arm = item["arm"]
        blk = item["block"]
        warm_ms = max(100, int(round(item["warmup_ms"] * scale_s)))
        run_ms = max(200, int(round(item["run_ms"] * scale_s)))
        with cgroup_context(subtree, arm, study_name="study13_k") as cg_ctx:
            pre_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
            s_pre = read_proc_stat_cpu()
            cmd = [
                str(micro_bin),
                "--mode", "continuous",
                "--warmup-ms", str(warm_ms),
                "--run-ms", str(run_ms),
                "--thresh-us", str(item["thresh_us"]),
            ]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, preexec_fn=_pin_cpu0)
            add_pid_to_cgroup(cg_ctx, proc.pid)
            sched_snap: dict = {}
            while proc.poll() is None:
                sched_snap = read_proc_sched_stats(proc.pid)
                time.sleep(0.05)
            stdout_txt, stderr_txt = proc.communicate()
            if proc.returncode != 0:
                raise RuntimeError(f"K_burst micro failed ({proc.returncode}): {stderr_txt}")
            summary = json.loads(stdout_txt.strip())
            s_post = read_proc_stat_cpu()
            idle_pct, steal_pct = proc_stat_steal_idle(s_pre, s_post)
            post_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
            dc = _diff_stat(post_c, pre_c)

        rows_out.append({
            "block": blk,
            "order": item["order"],
            "arm": arm,
            "max_gap_ms": summary["max_gap_ms"],
            "gap_p99_ms": summary["gap_p99_ms"],
            "throughput_mops": summary["throughput_mops"],
            "cg_usage_usec": dc["usage_usec"],
            "cg_nr_periods": dc["nr_periods"],
            "cg_nr_throttled": dc["nr_throttled"],
            "cg_throttled_usec": dc["throttled_usec"],
            "voluntary_ctxt_switches": sched_snap.get("voluntary_ctxt_switches"),
            "nonvoluntary_ctxt_switches": sched_snap.get("nonvoluntary_ctxt_switches"),
            "sched_nr_switches": sched_snap.get("sched_nr_switches"),
            "sched_wait_sum_ms": sched_snap.get("sched_wait_sum_ms"),
            "sched_wait_count": sched_snap.get("sched_wait_count"),
            "idle_pct": idle_pct,
            "steal_pct": steal_pct,
        })
        print(f"[K_burst] b={blk:02d} arm={arm:5s} max_gap={summary['max_gap_ms']:.2f}ms wait_ms={sched_snap.get('sched_wait_sum_ms')} thr_us={dc['throttled_usec']}")

    out_csv = track_dir / "k_burst_runs.csv"
    fields = list(rows_out[0].keys())
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows_out)
    return track_dir


def run_m_model_track(
    work_dir: Path,
    micro_bin: Path,
    subtree: Path | None,
    lua_us: float,
    has_redis: bool = True,
    blocks_override: int | None = None,
    scale_s: float = 1.0,
) -> Path:
    """Validate Proposition 2 (impulse E_model) and Corollary 1 (finite-wave E_model) against kernel measurements."""
    _pin_client_cpu1()
    track_dir = work_dir / "tracks" / "M_model"
    track_dir.mkdir(parents=True, exist_ok=True)
    plan = build_track_plan("M_model", blocks=blocks_override)
    rows_out = []

    with tempfile.TemporaryDirectory(prefix="r13_model_") as td:
        td_path = Path(td)
        for b_cfg in plan:
            blk = b_cfg["block"]
            # Part 1: C11 impulse validation (Proposition 2 across periods, impulse sizes, phases)
            for p_us, w_us, ph in b_cfg["impulses"]:
                q_us = int(round(p_us * 0.51))
                pre_burn = int(round(ph * q_us))
                r0_us = float(q_us - pre_burn)
                tau0_us = float(p_us - pre_burn)
                pred = predict_prop2_wall_us(w_us, q_us, p_us, r0_us, tau0_us)
                arm_label = f"M_P{p_us//1000}"
                arm_spec = {"hierarchical": True, "child_quota": q_us, "child_period": p_us, "child_burst": 0, "parent_quota": 50000, "parent_period": 100000, "parent_burst": 0}
                eff_w = max(1000, int(round(w_us * min(1.0, max(0.25, scale_s))))) if scale_s < 0.2 else w_us
                eff_pre = int(round(pre_burn * (eff_w / w_us))) if eff_w != w_us else pre_burn
                eff_pred = predict_prop2_wall_us(eff_w, q_us, p_us, float(q_us - eff_pre), float(p_us - eff_pre))

                with cgroup_context(subtree, arm_label, arm_spec=arm_spec, study_name="study13_m") as cg_ctx:
                    pre_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                    cmd = [
                        str(micro_bin),
                        "--mode", "impulse",
                        "--quota-us", str(q_us),
                        "--period-us", str(p_us),
                        "--pre-work-us", str(eff_pre),
                        "--work-us", str(eff_w),
                        "--repeats", "3" if scale_s < 0.5 else "5",
                    ]
                    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, preexec_fn=_pin_cpu0)
                    add_pid_to_cgroup(cg_ctx, proc.pid)
                    so, se = proc.communicate(timeout=30)
                    if proc.returncode != 0:
                        raise RuntimeError(f"M_model impulse failed: {se}")
                    post_c = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                    dc = _diff_stat(post_c, pre_c)
                    res_j = json.loads(so.strip())
                    walls_ms = [t["wall_ns"] / 1e6 for t in res_j["trials"]]
                    cpus_ms = [t["cpu_ns"] / 1e6 for t in res_j["trials"]]
                    t_meas_ms = statistics.median(walls_ms)
                    t_pred_ms = eff_pred["t_pred_us"] / 1000.0
                    e_ms = t_meas_ms - t_pred_ms
                    rows_out.append({
                        "kind": "impulse",
                        "block": blk,
                        "period_us": p_us,
                        "quota_us": q_us,
                        "phase_label": f"pre_{int(ph*100)}pct",
                        "work_us": eff_w,
                        "cpu_meas_ms": round(statistics.median(cpus_ms), 4),
                        "t_pred_ms": round(t_pred_ms, 4),
                        "t_meas_ms": round(t_meas_ms, 4),
                        "e_model_ms": round(e_ms, 4),
                        "rel_err_pct": round(100.0 * e_ms / max(t_pred_ms, 1e-6), 2),
                        "cg_nr_throttled": dc["nr_throttled"],
                        "cg_throttled_usec": dc["throttled_usec"],
                    })

            # Part 2: Corollary 1 finite-wave completion check over Redis Lua bursts with 1ms cpu.stat
            if has_redis:
                for arm in b_cfg["wave_arms"]:
                    spec = ARMS[arm]
                    sock = td_path / f"wave_b{blk}_{arm}.sock"
                    warm_s = max(0.4, round(b_cfg["warm_s"] * scale_s, 2))
                    meas_s = max(0.6, round(b_cfg["meas_s"] * scale_s, 2))
                    with cgroup_context(subtree, arm, study_name="study13_mw") as cg_ctx:
                        with managed_redis_server(sock, cgroup_ctx=cg_ctx):
                            ad = WorkloadAdapter("redis_lua")
                            aio.run(ad.prepare(sock))
                            sampler = CpuStatSampler(cg_ctx["child"], cg_ctx["parent"], ref_ns=0, interval_s=0.001)
                            b_res = aio.run(
                                run_burst_stage(sock, ad, warm_s=warm_s, meas_s=meas_s, arrival="periodic_200ms", jitter_seed=b_cfg["jitter_seed"], offset_us=0, sampler=sampler)
                            )
                            if b_res["timeline"]:
                                _write_timeline_gz(track_dir / f"wave_timeline_b{blk:02d}_{arm}.csv.gz", b_res["timeline"])
                    # Group completions by 200 ms burst frame to measure actual wave drain duration
                    by_frame = {}
                    for (_, _, a_ns, _, d_ns) in b_res["records"]:
                        f_idx = a_ns // 200_000_000
                        by_frame.setdefault(f_idx, []).append((a_ns, d_ns))
                    frame_durs_ms = [
                        (max(d for (_, d) in pts) - min(a for (a, _) in pts)) / 1e6
                        for pts in by_frame.values()
                        if len(pts) >= 500
                    ]
                    if frame_durs_ms:
                        w_burst_us = 600.0 * lua_us
                        cor1 = predict_cor1_finite_wave_us(
                            w_burst_us=w_burst_us,
                            t_arr_us=40000.0,
                            quota_us=float(spec["child_quota"]),
                            period_us=float(spec["child_period"]),
                            r0_us=float(spec["child_quota"]),
                            tau0_us=float(spec["child_period"]),
                        )
                        t_pred_ms = cor1["t_pred_us"] / 1000.0
                        t_meas_ms = statistics.median(frame_durs_ms)
                        e_ms = t_meas_ms - t_pred_ms
                        rows_out.append({
                            "kind": "finite_wave",
                            "block": blk,
                            "period_us": spec["child_period"],
                            "quota_us": spec["child_quota"],
                            "phase_label": "idle_wave",
                            "work_us": int(round(w_burst_us)),
                            "cpu_meas_ms": round(w_burst_us / 1000.0, 4),
                            "t_pred_ms": round(t_pred_ms, 4),
                            "t_meas_ms": round(t_meas_ms, 4),
                            "e_model_ms": round(e_ms, 4),
                            "rel_err_pct": round(100.0 * e_ms / max(t_pred_ms, 1e-6), 2),
                            "cg_nr_throttled": len(frame_durs_ms),
                            "cg_throttled_usec": 0,
                        })

    out_csv = track_dir / "model_validation.csv"
    fields = ["kind", "block", "period_us", "quota_us", "phase_label", "work_us", "cpu_meas_ms", "t_pred_ms", "t_meas_ms", "e_model_ms", "rel_err_pct", "cg_nr_throttled", "cg_throttled_usec"]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows_out)
    print(f"[M_model] wrote {len(rows_out)} model validation rows -> {out_csv}")
    return track_dir


def run_app_track(
    work_dir: Path,
    track: str,
    http_bin: Path,
    subtree: Path | None,
    cal: dict,
    blocks_override: int | None = None,
    scale_s: float = 1.0,
    trace_mode: str = "full",
    baseline_closed_p99_ms: float | None = None,
) -> Path:
    _pin_client_cpu1()
    plan = build_track_plan(track, blocks=blocks_override)
    if scale_s != 1.0:
        for cfg in plan:
            for k in ("warm_burst_s", "burst_s", "warm_closed_s", "closed_s", "stage_s", "warm_s"):
                if k in cfg and cfg[k] > 0:
                    cfg[k] = max(0.4, round(cfg[k] * scale_s, 2))

    sort_n = (cal.get("redis_sort") or {}).get("calibrated_sort_n", 512)
    mix_k = (cal.get("redis_mix") or {}).get("calibrated_mix_k", 64)
    http_rounds = (cal.get("http_c") or {}).get("calibrated_rounds", 200)
    http_mem_rounds = (cal.get("http_mem") or {}).get("calibrated_rounds", 70)
    http_mem_touches = (cal.get("http_mem") or {}).get("calibrated_touches", 96)

    track_dir = work_dir / "tracks" / track
    trace_dir = work_dir / "traces" / track
    track_dir.mkdir(parents=True, exist_ok=True)
    trace_dir.mkdir(parents=True, exist_ok=True)

    run_rows, stage_rows, window_rows = [], [], []

    with tempfile.TemporaryDirectory(prefix=f"r13_{track}_") as td:
        td_path = Path(td)
        for cfg in plan:
            arm = cfg["arm"]
            blk = cfg["block"]
            wl = cfg["workload"]
            arr = cfg.get("arrival", "periodic_200ms")
            rpf = cfg.get("reqs_per_frame", 600)
            subgroup = cfg.get("tuple_name") or (str(rpf) if track == "W_ratio" else cfg.get("sibling_mode") or wl)
            sock = td_path / f"b{blk}_{cfg['order']}_{arm}.sock"
            t_start = time.monotonic()
            s_pre = read_proc_stat_cpu()
            sched_stats: dict = {}

            if track == "H_sib":
                with sibling_cgroup_context(subtree, cfg["spec_a"], cfg["spec_b"]) as sib_ctx:
                    ca_pre = read_cpu_stat(sib_ctx["child_a"]) if sib_ctx["child_a"] is not None else {}
                    cb_pre = read_cpu_stat(sib_ctx["child_b"]) if sib_ctx["child_b"] is not None else {}
                    p_pre = read_cpu_stat(sib_ctx["parent"]) if sib_ctx["parent"] is not None else {}
                    sib_proc = None
                    if cfg["sibling_mode"] != "none":
                        micro_bin = http_bin.parent / "micro_work"
                        tot_ms = int((cfg["warm_burst_s"] + cfg["burst_s"] + cfg["warm_closed_s"] + cfg["closed_s"] + 2.0) * 1000)
                        sib_proc = subprocess.Popen(
                            [str(micro_bin), "--mode", "continuous", "--warmup-ms", "200", "--run-ms", str(tot_ms), "--thresh-us", "500"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            preexec_fn=_pin_cpu0,
                        )
                        add_pid_to_cgroup(sib_ctx, sib_proc.pid, key="child_b")
                    try:
                        with managed_redis_server(sock, cgroup_ctx=sib_ctx, cgroup_key="child_a", stats_out=sched_stats):
                            ad = WorkloadAdapter(wl, sort_n=sort_n, mix_k=mix_k, http_rounds=http_rounds, mem_touches=http_mem_touches)
                            aio.run(ad.prepare(sock))
                            b_res = aio.run(run_burst_stage(sock, ad, cfg["warm_burst_s"], cfg["burst_s"], arr, cfg["jitter_seed"], cfg["offset_us"], reqs_per_frame=rpf))
                            c_res = aio.run(run_closed_stage(sock, ad, cfg["warm_closed_s"], cfg["closed_s"]))
                            for st_idx, res_obj in [(0, b_res), (1, c_res)]:
                                stage_rows.append(_stage_row(track, subgroup, cfg, st_idx, res_obj))
                            _save_trace_if_selected(trace_mode, blk, track, trace_dir / f"b{blk:02d}_{arm}.csv.gz", [(0, b_res["records"]), (1, c_res["records"])])
                    finally:
                        if sib_proc is not None:
                            sib_proc.terminate()
                            sib_proc.wait(timeout=3.0)
                    ca_post = read_cpu_stat(sib_ctx["child_a"]) if sib_ctx["child_a"] is not None else {}
                    cb_post = read_cpu_stat(sib_ctx["child_b"]) if sib_ctx["child_b"] is not None else {}
                    p_post = read_cpu_stat(sib_ctx["parent"]) if sib_ctx["parent"] is not None else {}
                    dc, db, dp = _diff_stat(ca_post, ca_pre), _diff_stat(cb_post, cb_pre), _diff_stat(p_post, p_pre)
            else:
                arm_spec = cfg.get("arm_spec")
                with cgroup_context(subtree, arm, arm_spec=arm_spec, study_name=f"study13_{track}") as cg_ctx:
                    if wl == "http_c":
                        mgr = managed_http_server(http_bin, sock, rounds=http_rounds, cgroup_ctx=cg_ctx, stats_out=sched_stats)
                    elif wl == "http_mem":
                        mgr = managed_http_server(http_bin, sock, rounds=http_mem_rounds, mem_kb=4096, mem_touches=http_mem_touches, cgroup_ctx=cg_ctx, stats_out=sched_stats)
                    else:
                        mgr = managed_redis_server(sock, cgroup_ctx=cg_ctx, stats_out=sched_stats)

                    with mgr:
                        ad = WorkloadAdapter(wl, sort_n=sort_n, mix_k=mix_k, http_rounds=http_rounds, mem_touches=http_mem_touches)
                        aio.run(ad.prepare(sock))
                        stat_pre = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                        pstat_pre = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}

                        if track == "C_live_rate":
                            res = aio.run(run_clive_rate(sock, ad, cfg, cg_ctx, baseline_closed_p99_ms=baseline_closed_p99_ms or 12.0))
                            for ss in res["stage_summaries"]:
                                stage_rows.append({
                                    "track": track,
                                    "subgroup": subgroup,
                                    "block": blk,
                                    "order": cfg["order"],
                                    "arm": arm,
                                    "workload": wl,
                                    "arrival": arr,
                                    "stage": ss["stage"],
                                    "mode": ss["mode"],
                                    "n": ss["n"],
                                    "sched_rps": ss["rps"],
                                    "comp_rps": ss["rps"],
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
                            _save_trace_if_selected(trace_mode, blk, track, trace_dir / f"b{blk:02d}_{arm}.csv.gz", [(i, r) for i, r in enumerate(res["stage_records"])])
                        else:
                            all_stage_recs = []
                            if cfg.get("burst_s", 0) > 0:
                                b_res = aio.run(run_burst_stage(sock, ad, cfg["warm_burst_s"], cfg["burst_s"], arr, cfg["jitter_seed"], cfg["offset_us"], reqs_per_frame=rpf))
                                stage_rows.append(_stage_row(track, subgroup, cfg, 0, b_res))
                                all_stage_recs.append((0, b_res["records"]))
                            if cfg.get("closed_s", 0) > 0:
                                c_res = aio.run(run_closed_stage(sock, ad, cfg["warm_closed_s"], cfg["closed_s"]))
                                stage_rows.append(_stage_row(track, subgroup, cfg, 1, c_res))
                                all_stage_recs.append((1, c_res["records"]))
                            _save_trace_if_selected(trace_mode, blk, track, trace_dir / f"b{blk:02d}_{subgroup}_{arm}.csv.gz", all_stage_recs)

                        stat_post = read_cpu_stat(cg_ctx["child"]) if cg_ctx["child"] is not None else {}
                        pstat_post = read_cpu_stat(cg_ctx["parent"]) if cg_ctx["parent"] is not None else {}
                        dc, db, dp = _diff_stat(stat_post, stat_pre), {"usage_usec": 0, "nr_throttled": 0, "throttled_usec": 0}, _diff_stat(pstat_post, pstat_pre)

            s_post = read_proc_stat_cpu()
            idle_pct, steal_pct = proc_stat_steal_idle(s_pre, s_post)
            elapsed_s = round(time.monotonic() - t_start, 3)
            run_rows.append({
                "track": track,
                "subgroup": subgroup,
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
                "sibling_usage_usec": db["usage_usec"],
                "parent_nr_throttled": dp["nr_throttled"],
                "parent_throttled_usec": dp["throttled_usec"],
                "sched_wait_sum_ms": sched_stats.get("sched_wait_sum_ms"),
                "voluntary_ctxt_switches": sched_stats.get("voluntary_ctxt_switches"),
                "nonvoluntary_ctxt_switches": sched_stats.get("nonvoluntary_ctxt_switches"),
                "idle_pct": idle_pct,
                "steal_pct": steal_pct,
                "duration_s": elapsed_s,
            })
            last_stages = [r for r in stage_rows if r["block"] == blk and r["order"] == cfg["order"] and r["subgroup"] == subgroup]
            msg = " ".join(f"{r['mode']}:p99={r['lat_p99']:.2f}ms" for r in last_stages)
            print(f"[{track}] b={blk:02d} {subgroup} arm={arm:14s} {msg} dt={elapsed_s:.1f}s")

    _write_csv(track_dir / "runs.csv", run_rows)
    _write_csv(track_dir / "stages.csv", stage_rows)
    if window_rows:
        _write_csv(track_dir / "windows.csv", window_rows)
    return track_dir


def _stage_row(track: str, subgroup: str, cfg: dict, st_idx: int, res_obj: dict) -> dict:
    return {
        "track": track,
        "subgroup": subgroup,
        "block": cfg["block"],
        "order": cfg["order"],
        "arm": cfg["arm"],
        "workload": cfg["workload"],
        "arrival": cfg.get("arrival", "periodic_200ms"),
        "stage": st_idx,
        "mode": res_obj["mode"],
        "n": res_obj["n"],
        "sched_rps": res_obj["sched_rps"],
        "comp_rps": res_obj["comp_rps"],
        "rps": res_obj["rps"],
        "lat_p50": res_obj["latency"]["p50"],
        "lat_p90": res_obj["latency"]["p90"],
        "lat_p95": res_obj["latency"]["p95"],
        "lat_p99": res_obj["latency"]["p99"],
        "lat_p999": res_obj["latency"]["p999"],
        "lat_max": res_obj["latency"]["max"],
        "steady_p99": res_obj["latency"]["p99"],
        "steady_p999": res_obj["latency"]["p999"],
        "disp_p99": res_obj["dispatch"]["p99"],
        "resp_p99": res_obj["response"]["p99"],
    }


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
