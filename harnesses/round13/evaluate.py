#!/usr/bin/env python3
"""Round 13 pure-stdlib evaluator, multi-quantile/rate contrasts, model error summaries,
REPORT.md generator, and <= 10.5 MiB chunked SHA-256 packager.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
import statistics
import zipfile
from collections import defaultdict
from pathlib import Path

MAX_PART_BYTES = 10_500_000


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def bootstrap_geom_ratio(ratios: list[float], n_boot: int = 10000, seed: int = 13013) -> dict:
    if not ratios:
        return {"n": 0, "est": 0.0, "lo": 0.0, "hi": 0.0}
    logs = [math.log(max(r, 1e-9)) for r in ratios]
    n = len(logs)
    est = math.exp(sum(logs) / n)
    if n == 1:
        return {"n": 1, "est": round(est, 4), "lo": round(est, 4), "hi": round(est, 4)}
    s = seed
    boots = []
    for _ in range(n_boot):
        acc = 0.0
        for _ in range(n):
            s ^= (s << 13) & 0xFFFFFFFF
            s ^= (s >> 17) & 0xFFFFFFFF
            s ^= (s << 5) & 0xFFFFFFFF
            acc += logs[s % n]
        boots.append(math.exp(acc / n))
    boots.sort()
    return {
        "n": n,
        "est": round(est, 4),
        "lo": round(boots[int(0.025 * n_boot)], 4),
        "hi": round(boots[int(0.975 * n_boot) - 1], 4),
    }


def _read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def evaluate_micro1(work_dir: Path) -> dict | None:
    mcsv = work_dir / "micro1_runs.csv"
    if not mcsv.exists():
        return None
    rows = _read_csv(mcsv)
    by_arm = defaultdict(list)
    by_blk_arm = {}
    for r in rows:
        by_arm[r["arm"]].append(r)
        by_blk_arm[(int(r["block"]), r["arm"])] = r
    blocks = sorted({int(r["block"]) for r in rows})
    summary = {}
    contrasts = []
    for arm, items in sorted(by_arm.items()):
        summary[arm] = {
            "blocks": len(items),
            "median_ge_10ms": round(statistics.median(int(x["ge_10ms"]) for x in items), 2),
            "median_max_gap_ms": round(statistics.median(float(x["max_gap_ms"]) for x in items), 3),
            "median_throughput_mops": round(statistics.median(float(x["throughput_mops"]) for x in items), 3),
            "median_burst_usec": int(statistics.median(int(x["cg_burst_usec"]) for x in items)),
            "median_throttled_usec": int(statistics.median(int(x["cg_throttled_usec"]) for x in items)),
        }
        if arm != "H5":
            ratios_max = [
                float(by_blk_arm[(b, arm)]["max_gap_ms"]) / max(float(by_blk_arm[(b, "H5")]["max_gap_ms"]), 1e-6)
                for b in blocks
                if (b, arm) in by_blk_arm and (b, "H5") in by_blk_arm
            ]
            if ratios_max:
                ci_max = bootstrap_geom_ratio(ratios_max)
                contrasts.append({
                    "track": "micro1",
                    "scope": "max_gap_ms_vs_H5",
                    "arm": arm,
                    "ratio": ci_max["est"],
                    "lo": ci_max["lo"],
                    "hi": ci_max["hi"],
                    "n_blocks": ci_max["n"],
                })
    return {"arm_summary": summary, "contrasts": contrasts}


def evaluate_k_burst(track_dir: Path) -> dict | None:
    scsv = track_dir / "k_burst_runs.csv"
    if not scsv.exists():
        return None
    rows = _read_csv(scsv)
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    arm_stats = {}
    for arm, items in sorted(by_arm.items()):
        wait_vals = [float(x["sched_wait_sum_ms"]) for x in items if x.get("sched_wait_sum_ms") not in ("", "None", None)]
        vctx = [int(x["voluntary_ctxt_switches"]) for x in items if x.get("voluntary_ctxt_switches") not in ("", "None", None)]
        nvctx = [int(x["nonvoluntary_ctxt_switches"]) for x in items if x.get("nonvoluntary_ctxt_switches") not in ("", "None", None)]
        arm_stats[arm] = {
            "blocks": len(items),
            "median_max_gap_ms": round(statistics.median(float(x["max_gap_ms"]) for x in items), 3),
            "median_throttled_usec": int(statistics.median(int(x["cg_throttled_usec"]) for x in items)),
            "median_nr_throttled": int(statistics.median(int(x["cg_nr_throttled"]) for x in items)),
            "median_sched_wait_ms": round(statistics.median(wait_vals), 3) if wait_vals else None,
            "median_vol_ctxt": int(statistics.median(vctx)) if vctx else None,
            "median_nonvol_ctxt": int(statistics.median(nvctx)) if nvctx else None,
            "median_steal_pct": round(statistics.median(float(x["steal_pct"]) for x in items), 3),
        }
    return {"scheduler_arm_stats": arm_stats}


def evaluate_m_model(track_dir: Path) -> dict | None:
    mcsv = track_dir / "model_validation.csv"
    if not mcsv.exists():
        return None
    rows = _read_csv(mcsv)
    by_kind = defaultdict(list)
    for r in rows:
        by_kind[(r["kind"], int(r["period_us"]), r["phase_label"])].append(r)
    summary = {}
    all_abs_err = []
    for (kind, per_us, ph), items in sorted(by_kind.items()):
        errs = [float(x["e_model_ms"]) for x in items]
        rel_errs = [abs(float(x["rel_err_pct"])) for x in items]
        all_abs_err.extend(abs(e) for e in errs)
        summary[f"{kind}|P{per_us//1000}|{ph}"] = {
            "n": len(items),
            "median_t_pred_ms": round(statistics.median(float(x["t_pred_ms"]) for x in items), 3),
            "median_t_meas_ms": round(statistics.median(float(x["t_meas_ms"]) for x in items), 3),
            "median_e_model_ms": round(statistics.median(errs), 3),
            "mae_ms": round(sum(abs(e) for e in errs) / len(errs), 3),
            "median_abs_rel_err_pct": round(statistics.median(rel_errs), 2),
        }
    overall_mae = round(sum(all_abs_err) / len(all_abs_err), 3) if all_abs_err else 0.0
    return {"overall_mae_ms": overall_mae, "cells": summary}


def evaluate_app_tracks(work_dir: Path) -> tuple[dict, list[dict]]:
    tracks_dir = work_dir / "tracks"
    if not tracks_dir.exists():
        return {}, []
    track_summaries: dict = {}
    all_contrasts: list[dict] = []

    kb = tracks_dir / "K_burst"
    if kb.exists():
        kres = evaluate_k_burst(kb)
        if kres:
            track_summaries["K_burst"] = kres
    mm = tracks_dir / "M_model"
    if mm.exists():
        mres = evaluate_m_model(mm)
        if mres:
            track_summaries["M_model"] = mres

    for tdir in sorted(tracks_dir.iterdir()):
        if not tdir.is_dir() or tdir.name in ("K_burst", "M_model"):
            continue
        track = tdir.name
        scsv = tdir / "stages.csv"
        rcsv = tdir / "runs.csv"
        if not scsv.exists():
            continue
        srows = _read_csv(scsv)
        rrows = _read_csv(rcsv) if rcsv.exists() else []

        # Partition cleanly by subgroup (e.g. tuple_name in Q_sens, reqs_per_frame in W_ratio, sibling_mode in H_sib, workload in B_mix)
        def _subgroup(r: dict) -> str:
            if track == "Q_sens":
                return r.get("subgroup", "default")
            if track == "W_ratio":
                return f"rpf={r.get('subgroup', '600')}"
            if track == "H_sib":
                return r.get("subgroup", "none")
            if track == "B_mix":
                return r.get("workload", "mix")
            return r.get("arrival", "periodic_200ms")

        grouped = defaultdict(list)
        arm_mode_vals = defaultdict(list)
        subgroups = sorted({_subgroup(r) for r in srows})
        for r in srows:
            sg = _subgroup(r)
            grouped[(sg, int(r["block"]), r["arm"], r["mode"])].append(r)
            arm_mode_vals[(sg, r["arm"], r["mode"])].append(r)

        arm_table = {}
        for (sg, arm, mode), items in sorted(arm_mode_vals.items()):
            arm_table[f"{sg}|{arm}|{mode}"] = {
                "subgroup": sg,
                "arm": arm,
                "mode": mode,
                "stages": len(items),
                "median_p50_ms": round(statistics.median(float(x["lat_p50"]) for x in items), 3),
                "median_p95_ms": round(statistics.median(float(x["lat_p95"]) for x in items), 3),
                "median_p99_ms": round(statistics.median(float(x["lat_p99"]) for x in items), 3),
                "median_p999_ms": round(statistics.median(float(x["lat_p999"]) for x in items), 3),
                "median_steady_p99_ms": round(statistics.median(float(x.get("steady_p99", x["lat_p99"])) for x in items), 3),
                "median_steady_p999_ms": round(statistics.median(float(x.get("steady_p999", x["lat_p999"])) for x in items), 3),
                "median_sched_rps": round(statistics.median(float(x.get("sched_rps", x["rps"])) for x in items), 1),
                "median_comp_rps": round(statistics.median(float(x.get("comp_rps", x["rps"])) for x in items), 1),
                "max_disp_p99_ms": round(max(float(x["disp_p99"]) for x in items), 3),
            }

        track_contrasts = []
        blocks = sorted({int(r["block"]) for r in srows})
        modes = sorted({r["mode"] for r in srows})
        for sg in subgroups:
            sg_arms = sorted({r["arm"] for r in srows if _subgroup(r) == sg})
            base_arm = next((a for a in sg_arms if a == "H5" or a.endswith("_P5") or a.startswith("A5_")), sg_arms[0] if sg_arms else None)
            if not base_arm:
                continue
            for mode in modes:
                for arm in sg_arms:
                    if arm == base_arm:
                        continue
                    r_p99, r_p999, r_st99, r_st999 = [], [], [], []
                    for b in blocks:
                        n_it = grouped.get((sg, b, arm, mode), [])
                        d_it = grouped.get((sg, b, base_arm, mode), [])
                        if n_it and d_it:
                            def _g(items, col, fallback=None):
                                return math.exp(sum(math.log(max(float(x.get(col, x.get(fallback, 1.0))), 1e-6)) for x in items) / len(items))
                            r_p99.append(_g(n_it, "lat_p99") / _g(d_it, "lat_p99"))
                            r_p999.append(_g(n_it, "lat_p999") / _g(d_it, "lat_p999"))
                            r_st99.append(_g(n_it, "steady_p99", "lat_p99") / _g(d_it, "steady_p99", "lat_p99"))
                            r_st999.append(_g(n_it, "steady_p999", "lat_p999") / _g(d_it, "steady_p999", "lat_p999"))
                    if r_p99:
                        for metric_name, vals in [("p99", r_p99), ("p999", r_p999), ("steady_p99", r_st99), ("steady_p999", r_st999)]:
                            if track != "C_live_rate" and metric_name.startswith("steady_"):
                                continue
                            ci = bootstrap_geom_ratio(vals)
                            track_contrasts.append({
                                "track": track,
                                "scope": f"{sg}|{mode}|{metric_name}_vs_{base_arm}",
                                "arm": arm,
                                "ratio": ci["est"],
                                "lo": ci["lo"],
                                "hi": ci["hi"],
                                "n_blocks": ci["n"],
                            })

            # Combined end-to-end & steady contrast in C_live_rate
            if track == "C_live_rate" and "burst" in modes and "closed" in modes:
                for arm in sg_arms:
                    if arm == base_arm:
                        continue
                    both_all, both_st = [], []
                    for b in blocks:
                        bn = grouped.get((sg, b, arm, "burst"), [])
                        bd = grouped.get((sg, b, base_arm, "burst"), [])
                        cn = grouped.get((sg, b, arm, "closed"), [])
                        cd = grouped.get((sg, b, base_arm, "closed"), [])
                        if bn and bd and cn and cd:
                            def _g(items, col):
                                return math.exp(sum(math.log(max(float(x[col]), 1e-6)) for x in items) / len(items))
                            both_all.append(math.sqrt((_g(bn, "lat_p99") / _g(bd, "lat_p99")) * (_g(cn, "lat_p99") / _g(cd, "lat_p99"))))
                            both_st.append(math.sqrt((_g(bn, "steady_p99") / _g(bd, "steady_p99")) * (_g(cn, "steady_p99") / _g(cd, "steady_p99"))))
                    if both_all:
                        ci_a = bootstrap_geom_ratio(both_all)
                        ci_s = bootstrap_geom_ratio(both_st)
                        track_contrasts.append({"track": track, "scope": f"{sg}|both_all|p99_vs_{base_arm}", "arm": arm, "ratio": ci_a["est"], "lo": ci_a["lo"], "hi": ci_a["hi"], "n_blocks": ci_a["n"]})
                        track_contrasts.append({"track": track, "scope": f"{sg}|both_steady|p99_vs_{base_arm}", "arm": arm, "ratio": ci_s["est"], "lo": ci_s["lo"], "hi": ci_s["hi"], "n_blocks": ci_s["n"]})

        # Special H_sib cross-sibling interference contrast: active sibling vs isolated 'none' at fixed childA period
        if track == "H_sib" and "none" in subgroups:
            for p_prefix in sorted({r["arm"].split("_", 1)[0] for r in srows}):
                base_arm = f"{p_prefix}_none"
                for sm in [s for s in subgroups if s != "none"]:
                    cmp_arm = f"{p_prefix}_{sm}"
                    for mode in modes:
                        r_sib = []
                        for b in blocks:
                            n_it = grouped.get((sm, b, cmp_arm, mode), [])
                            d_it = grouped.get(("none", b, base_arm, mode), [])
                            if n_it and d_it:
                                r_sib.append(float(n_it[0]["lat_p99"]) / max(float(d_it[0]["lat_p99"]), 1e-6))
                        if r_sib:
                            ci = bootstrap_geom_ratio(r_sib)
                            track_contrasts.append({"track": track, "scope": f"sib_vs_none|{p_prefix}|{mode}|p99", "arm": cmp_arm, "ratio": ci["est"], "lo": ci["lo"], "hi": ci["hi"], "n_blocks": ci["n"]})

        # Window telemetry summary for C_live_rate
        ctrl_telemetry = None
        wcsv = tdir / "windows.csv"
        if wcsv.exists():
            wrows = _read_csv(wcsv)
            by_w_arm = defaultdict(list)
            for w in wrows:
                by_w_arm[(w["arm"], w["label"])].append(w)
            ctrl_telemetry = {}
            for (warm, lbl), wl in sorted(by_w_arm.items()):
                ctrl_telemetry[f"{warm}|{lbl}"] = {
                    "n_windows": len(wl),
                    "switches": sum(1 for x in wl if x["switched"] == "True"),
                    "rollbacks": sum(1 for x in wl if x["rollback"] == "True"),
                    "pct_H100": round(100.0 * sum(1 for x in wl if x["target"] == "H100") / max(1, len(wl)), 2),
                }

        track_summaries[track] = {
            "arm_table": arm_table,
            "contrasts": track_contrasts,
            "ctrl_telemetry": ctrl_telemetry,
            "steal_pct_max": round(max((float(r.get("steal_pct", 0.0)) for r in rrows), default=0.0), 3),
        }
        all_contrasts.extend(track_contrasts)

    return track_summaries, all_contrasts


def _write_comparison_csv(path: Path, contrasts: list[dict]) -> None:
    fields = ["track", "scope", "arm", "ratio", "lo", "hi", "n_blocks"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(contrasts)


def render_report(node: str, freeze: dict | None, micro1: dict | None, tracks: dict) -> str:
    lines = [f"# Round 13 Evaluation Report (`{node}`)", ""]
    if freeze:
        ht = freeze.get("host_telemetry") or {}
        lines.append(
            f"- **Node / Arch / Kernel / Sched**: `{freeze.get('node')}` / `{freeze.get('arch')}` / `{freeze.get('kernel')}` / `{ht.get('scheduler_family')}` (CPU: `{ht.get('cpu_model')}`, virt: `{ht.get('virtualization')}`, gov: `{ht.get('cpufreq_governor')}`)"
        )
        bm = freeze.get("burst_matrix") or {}
        if bm:
            lines.append(f"- **Burst Matrix**: Order-A=`{bm.get('order_a_tests')}` | Order-B shrink=`{bm.get('order_b_shrink_test')}`")
    lines.append("")

    if micro1:
        lines.extend(["## Suite `micro1`", "", "| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (us) | Burst used (us) |", "|---|---:|---:|---:|---:|---:|---:|"])
        for arm, s in micro1["arm_summary"].items():
            lines.append(f"| `{arm}` | {s['blocks']} | {s['median_max_gap_ms']:.2f} | {s['median_ge_10ms']:.1f} | {s['median_throughput_mops']:.2f} | {s['median_throttled_usec']} | {s['median_burst_usec']} |")
        lines.append("")

    for tr, info in sorted(tracks.items()):
        lines.append(f"## Track `{tr}`")
        if tr == "K_burst":
            lines.extend(["", "| Arm | Max gap med (ms) | Throttled (us) | Wait sum (ms) | Vol ctxt | Nonvol ctxt | Steal % |", "|---|---:|---:|---:|---:|---:|---:|"])
            for arm, s in info["scheduler_arm_stats"].items():
                lines.append(f"| `{arm}` | {s['median_max_gap_ms']:.2f} | {s['median_throttled_usec']} | {s['median_sched_wait_ms']} | {s['median_vol_ctxt']} | {s['median_nonvol_ctxt']} | {s['median_steal_pct']:.2f} |")
            lines.append("")
            continue
        if tr == "M_model":
            lines.extend([f"- Overall MAE across all impulses & waves: **{info['overall_mae_ms']:.3f} ms**", "", "| Cell | N | T_pred (ms) | T_meas (ms) | E_model (ms) | MAE (ms) | Med Abs Rel Err % |", "|---|---:|---:|---:|---:|---:|---:|"])
            for cell, s in info["cells"].items():
                lines.append(f"| `{cell}` | {s['n']} | {s['median_t_pred_ms']:.2f} | {s['median_t_meas_ms']:.2f} | {s['median_e_model_ms']:.2f} | {s['mae_ms']:.2f} | {s['median_abs_rel_err_pct']:.1f}% |")
            lines.append("")
            continue

        lines.extend(["", "| Subgroup | Arm | Mode | p50 | p95 | p99 | p99.9 | Steady p99 | Sched RPS | Comp RPS | Max disp p99 |", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for _, row in info["arm_table"].items():
            lines.append(
                f"| `{row['subgroup']}` | `{row['arm']}` | `{row['mode']}` | {row['median_p50_ms']:.2f} | {row['median_p95_ms']:.2f} | {row['median_p99_ms']:.2f} | {row['median_p999_ms']:.2f} | {row['median_steady_p99_ms']:.2f} | {row['median_sched_rps']:.1f} | {row['median_comp_rps']:.1f} | {row['max_disp_p99_ms']:.2f} |"
            )
        if info.get("contrasts"):
            lines.extend(["", "| Scope | Arm | Ratio | 95% CI | Blocks |", "|---|---|---:|---|---:|"])
            for c in info["contrasts"]:
                lines.append(f"| `{c['scope']}` | `{c['arm']}` | **{c['ratio']:.3f}** | [{c['lo']:.3f}, {c['hi']:.3f}] | {c['n_blocks']} |")
        if info.get("ctrl_telemetry"):
            lines.extend(["", f"- Window telemetry: `{info['ctrl_telemetry']}`"])
        lines.append("")
    return "\n".join(lines) + "\n"


def package_results(work_dir: Path, out_dir: Path, node: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("round13_*.zip"):
        old.unlink()

    meta_zip = out_dir / f"round13_{node}_meta.zip"
    pilot_zip = out_dir / f"round13_{node}_pilot.zip"
    meta_files, pilot_files, heavy_files = [], [], []
    for p in sorted(work_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(work_dir)
        if rel.parts[0] == "packaged":
            continue
        if rel.parts[0] == "pilot":
            pilot_files.append(p)
        elif p.suffix == ".gz":
            heavy_files.append(p)
        else:
            meta_files.append(p)

    with zipfile.ZipFile(meta_zip, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in meta_files:
            z.write(p, arcname=str(p.relative_to(work_dir)))
    if pilot_files:
        with zipfile.ZipFile(pilot_zip, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for p in pilot_files:
                z.write(p, arcname=str(p.relative_to(work_dir)))

    parts: list[Path] = []
    if heavy_files:
        part_idx = 1
        cur_zip_path = out_dir / f"round13_{node}_part{part_idx:02d}.zip"
        cur_z = zipfile.ZipFile(cur_zip_path, "w", compression=zipfile.ZIP_STORED)
        cur_bytes = 256
        try:
            for p in heavy_files:
                sz = p.stat().st_size
                if cur_bytes > 256 and cur_bytes + sz + 256 > MAX_PART_BYTES:
                    cur_z.close()
                    parts.append(cur_zip_path)
                    part_idx += 1
                    cur_zip_path = out_dir / f"round13_{node}_part{part_idx:02d}.zip"
                    cur_z = zipfile.ZipFile(cur_zip_path, "w", compression=zipfile.ZIP_STORED)
                    cur_bytes = 256
                cur_z.write(p, arcname=str(p.relative_to(work_dir)))
                cur_bytes += sz + 128
        finally:
            cur_z.close()
        parts.append(cur_zip_path)

    top_files = []
    for fname in ("REPORT.md", "comparison.csv", "summary.json", "freeze.json", "preflight.json"):
        src = work_dir / fname
        if src.exists():
            dst = out_dir / fname
            shutil.copy2(src, dst)
            top_files.append(dst)

    all_outputs = [meta_zip] + ([pilot_zip] if pilot_files else []) + parts + top_files
    for zp in [meta_zip] + ([pilot_zip] if pilot_files else []) + parts:
        if zp.stat().st_size > 12 * 1024 * 1024:
            raise RuntimeError(f"Archive {zp} exceeded 12 MB limit: {zp.stat().st_size} bytes")

    sums_lines, manifest_entries = [], []
    for fp in sorted(all_outputs):
        h = sha256_file(fp)
        sz = fp.stat().st_size
        sums_lines.append(f"{h}  {fp.name}")
        manifest_entries.append({"file": fp.name, "bytes": sz, "sha256": h})

    (out_dir / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
    manifest = {"node": node, "archives": manifest_entries, "max_archive_bytes": max(e["bytes"] for e in manifest_entries)}
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def evaluate_and_pack(work_dir: Path, out_dir: Path | None = None, node: str | None = None) -> dict:
    freeze = json.loads((work_dir / "freeze.json").read_text(encoding="utf-8")) if (work_dir / "freeze.json").exists() else None
    eff_node = node or (freeze["node"] if freeze else "node")
    micro1 = evaluate_micro1(work_dir)
    tracks, track_contrasts = evaluate_app_tracks(work_dir)
    all_contrasts = []
    if micro1:
        all_contrasts.extend(micro1["contrasts"])
    all_contrasts.extend(track_contrasts)
    _write_comparison_csv(work_dir / "comparison.csv", all_contrasts)
    summary = {"node": eff_node, "micro1": micro1, "tracks": tracks}
    (work_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (work_dir / "REPORT.md").write_text(render_report(eff_node, freeze, micro1, tracks), encoding="utf-8")
    manifest = package_results(work_dir, out_dir, eff_node) if out_dir is not None else None
    return {"summary": summary, "manifest": manifest}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--node", default=None)
    args = ap.parse_args()
    res = evaluate_and_pack(args.work_dir, out_dir=args.out_dir, node=args.node)
    print(json.dumps({"node": res["summary"]["node"], "manifest": res["manifest"]}, indent=2))


if __name__ == "__main__":
    main()
