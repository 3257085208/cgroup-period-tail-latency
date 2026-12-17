#!/usr/bin/env python3
"""Round 14 pure-stdlib evaluator: per-block effects (block_effects.csv),
paired block-bootstrap contrasts (comparison.csv), rich 20ms-slot/rate window
telemetry (ctrl_telemetry), REPORT.md generator, and <=10.5 MiB SHA-256 packager.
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


def bootstrap_geom_ratio(ratios: list[float], n_boot: int = 10000, seed: int = 14014) -> dict:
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


def _write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    if not rows:
        return
    cols = fields or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def _geom_col(items: list[dict], col: str, fallback: str | None = None) -> float:
    return math.exp(sum(math.log(max(float(x.get(col, x.get(fallback, 1.0))), 1e-6)) for x in items) / len(items))


def evaluate_app_tracks(work_dir: Path) -> tuple[dict, list[dict]]:
    tracks_dir = work_dir / "tracks"
    if not tracks_dir.exists():
        return {}, []
    track_summaries: dict = {}
    all_contrasts: list[dict] = []

    for tdir in sorted(tracks_dir.iterdir()):
        if not tdir.is_dir():
            continue
        track = tdir.name
        scsv = tdir / "stages.csv"
        rcsv = tdir / "runs.csv"
        if not scsv.exists():
            continue
        srows = _read_csv(scsv)
        rrows = _read_csv(rcsv) if rcsv.exists() else []

        grouped = defaultdict(list)
        arm_mode_vals = defaultdict(list)
        subgroups = sorted({r.get("subgroup", r.get("arrival", "default")) for r in srows})
        for r in srows:
            sg = r.get("subgroup", r.get("arrival", "default"))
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
        block_effect_rows = []
        blocks = sorted({int(r["block"]) for r in srows})
        modes = sorted({r["mode"] for r in srows})

        for sg in subgroups:
            sg_arms = sorted({r["arm"] for r in srows if r.get("subgroup", r.get("arrival", "default")) == sg})
            base_arm = "H5" if "H5" in sg_arms else (sg_arms[0] if sg_arms else None)
            if not base_arm:
                continue

            # Explicit per-block paired breakdown (addresses R2 block-effect transparency)
            for b in blocks:
                for arm in sg_arms:
                    mode_ratios_all = []
                    mode_ratios_st = []
                    for mode in modes:
                        n_it = grouped.get((sg, b, arm, mode), [])
                        d_it = grouped.get((sg, b, base_arm, mode), [])
                        if n_it and d_it:
                            ap99 = _geom_col(n_it, "lat_p99")
                            bp99 = _geom_col(d_it, "lat_p99")
                            sp99 = _geom_col(n_it, "steady_p99", "lat_p99")
                            sbp99 = _geom_col(d_it, "steady_p99", "lat_p99")
                            r_all = ap99 / max(bp99, 1e-6)
                            r_st = sp99 / max(sbp99, 1e-6)
                            mode_ratios_all.append(r_all)
                            mode_ratios_st.append(r_st)
                            block_effect_rows.append({
                                "track": track,
                                "subgroup": sg,
                                "block": b,
                                "arm": arm,
                                "mode": mode,
                                "arm_all_p99_ms": round(ap99, 3),
                                "h5_all_p99_ms": round(bp99, 3),
                                "ratio_all_vs_H5": round(r_all, 4),
                                "arm_steady_p99_ms": round(sp99, 3),
                                "h5_steady_p99_ms": round(sbp99, 3),
                                "ratio_steady_vs_H5": round(r_st, 4),
                                "sched_rps": round(statistics.mean(float(x["sched_rps"]) for x in n_it), 1),
                                "comp_rps": round(statistics.mean(float(x["comp_rps"]) for x in n_it), 1),
                            })
                    if len(mode_ratios_all) == len(modes) and arm != base_arm and len(modes) >= 2:
                        j_all = math.exp(sum(math.log(max(x, 1e-9)) for x in mode_ratios_all) / len(modes))
                        j_st = math.exp(sum(math.log(max(x, 1e-9)) for x in mode_ratios_st) / len(modes))
                        block_effect_rows.append({
                            "track": track,
                            "subgroup": sg,
                            "block": b,
                            "arm": arm,
                            "mode": "JOINT_ALL_MODES",
                            "arm_all_p99_ms": "",
                            "h5_all_p99_ms": "",
                            "ratio_all_vs_H5": round(j_all, 4),
                            "arm_steady_p99_ms": "",
                            "h5_steady_p99_ms": "",
                            "ratio_steady_vs_H5": round(j_st, 4),
                            "sched_rps": "",
                            "comp_rps": "",
                        })

            for mode in modes:
                for arm in sg_arms:
                    if arm == base_arm:
                        continue
                    r_p99, r_p999, r_st99, r_st999 = [], [], [], []
                    for b in blocks:
                        n_it = grouped.get((sg, b, arm, mode), [])
                        d_it = grouped.get((sg, b, base_arm, mode), [])
                        if n_it and d_it:
                            r_p99.append(_geom_col(n_it, "lat_p99") / _geom_col(d_it, "lat_p99"))
                            r_p999.append(_geom_col(n_it, "lat_p999") / _geom_col(d_it, "lat_p999"))
                            r_st99.append(_geom_col(n_it, "steady_p99", "lat_p99") / _geom_col(d_it, "steady_p99", "lat_p99"))
                            r_st999.append(_geom_col(n_it, "steady_p999", "lat_p999") / _geom_col(d_it, "steady_p999", "lat_p999"))
                    for metric_name, vals in [("p99", r_p99), ("p999", r_p999), ("steady_p99", r_st99), ("steady_p999", r_st999)]:
                        if vals:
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

            # Two-mode burst+closed joint contrast
            if "burst" in modes and "closed" in modes:
                for arm in sg_arms:
                    if arm == base_arm:
                        continue
                    both_all, both_st = [], []
                    for b in blocks:
                        bn, bd = grouped.get((sg, b, arm, "burst"), []), grouped.get((sg, b, base_arm, "burst"), [])
                        cn, cd = grouped.get((sg, b, arm, "closed"), []), grouped.get((sg, b, base_arm, "closed"), [])
                        if bn and bd and cn and cd:
                            both_all.append(math.sqrt((_geom_col(bn, "lat_p99") / _geom_col(bd, "lat_p99")) * (_geom_col(cn, "lat_p99") / _geom_col(cd, "lat_p99"))))
                            both_st.append(math.sqrt((_geom_col(bn, "steady_p99", "lat_p99") / _geom_col(bd, "steady_p99", "lat_p99")) * (_geom_col(cn, "steady_p99", "lat_p99") / _geom_col(cd, "steady_p99", "lat_p99"))))
                    if both_all:
                        ci_a = bootstrap_geom_ratio(both_all)
                        ci_s = bootstrap_geom_ratio(both_st)
                        track_contrasts.append({"track": track, "scope": f"{sg}|both_all|p99_vs_{base_arm}", "arm": arm, "ratio": ci_a["est"], "lo": ci_a["lo"], "hi": ci_a["hi"], "n_blocks": ci_a["n"]})
                        track_contrasts.append({"track": track, "scope": f"{sg}|both_steady|p99_vs_{base_arm}", "arm": arm, "ratio": ci_s["est"], "lo": ci_s["lo"], "hi": ci_s["hi"], "n_blocks": ci_s["n"]})

            # Three-mode joint contrast (when poisson_3k is present in C_ablation)
            if set(["burst", "poisson_3k", "closed"]).issubset(set(modes)):
                for arm in sg_arms:
                    if arm == base_arm:
                        continue
                    j3_all, j3_st = [], []
                    for b in blocks:
                        ratios_a, ratios_s = [], []
                        ok = True
                        for m in ("burst", "poisson_3k", "closed"):
                            ni, di = grouped.get((sg, b, arm, m), []), grouped.get((sg, b, base_arm, m), [])
                            if not ni or not di:
                                ok = False
                                break
                            ratios_a.append(_geom_col(ni, "lat_p99") / _geom_col(di, "lat_p99"))
                            ratios_s.append(_geom_col(ni, "steady_p99", "lat_p99") / _geom_col(di, "steady_p99", "lat_p99"))
                        if ok:
                            j3_all.append(math.exp(sum(math.log(max(x, 1e-9)) for x in ratios_a) / 3.0))
                            j3_st.append(math.exp(sum(math.log(max(x, 1e-9)) for x in ratios_s) / 3.0))
                    if j3_all:
                        ci_a3 = bootstrap_geom_ratio(j3_all)
                        ci_s3 = bootstrap_geom_ratio(j3_st)
                        track_contrasts.append({"track": track, "scope": f"{sg}|joint3_all|p99_vs_{base_arm}", "arm": arm, "ratio": ci_a3["est"], "lo": ci_a3["lo"], "hi": ci_a3["hi"], "n_blocks": ci_a3["n"]})
                        track_contrasts.append({"track": track, "scope": f"{sg}|joint3_steady|p99_vs_{base_arm}", "arm": arm, "ratio": ci_s3["est"], "lo": ci_s3["lo"], "hi": ci_s3["hi"], "n_blocks": ci_s3["n"]})

        _write_csv(tdir / "block_effects.csv", block_effect_rows)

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
                    "median_slot_frac": round(statistics.median(float(x["active_slot_frac"]) for x in wl), 3),
                    "median_slot_cv": round(statistics.median(float(x["slot_cv"]) for x in wl), 3),
                    "median_sched_rps": round(statistics.median(float(x["sched_rps"]) for x in wl), 1),
                    "median_comp_rps": round(statistics.median(float(x["comp_rps"]) for x in wl), 1),
                }

        track_summaries[track] = {
            "arm_table": arm_table,
            "contrasts": track_contrasts,
            "block_effects_rows": block_effect_rows,
            "ctrl_telemetry": ctrl_telemetry,
            "steal_pct_max": round(max((float(r.get("steal_pct", 0.0)) for r in rrows), default=0.0), 3),
        }
        all_contrasts.extend(track_contrasts)

    return track_summaries, all_contrasts


def render_report(node: str, freeze: dict | None, tracks: dict) -> str:
    lines = [f"# Round 14 Evaluation Report (`{node}`)", ""]
    if freeze:
        ht = freeze.get("host_telemetry") or {}
        lines.append(
            f"- **Node / Arch / Kernel / Sched**: `{freeze.get('node')}` / `{freeze.get('arch')}` / `{freeze.get('kernel')}` / `{ht.get('scheduler_family')}` (CPU: `{ht.get('cpu_model')}`, virt: `{ht.get('virtualization')}`, gov: `{ht.get('cpufreq_governor')}`)"
        )
    lines.append("")

    for tr, info in sorted(tracks.items()):
        lines.append(f"## Track `{tr}`")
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
            lines.extend(["", "| Arm | Mode | Windows | Switches | Rollbacks | %H100 | Slot Frac | Slot CV | Sched RPS | Comp RPS |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
            for k, ct in info["ctrl_telemetry"].items():
                arm, lbl = k.split("|", 1)
                lines.append(f"| `{arm}` | `{lbl}` | {ct['n_windows']} | {ct['switches']} | {ct['rollbacks']} | {ct['pct_H100']:.2f}% | {ct['median_slot_frac']:.3f} | {ct['median_slot_cv']:.3f} | {ct['median_sched_rps']:.1f} | {ct['median_comp_rps']:.1f} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def package_results(work_dir: Path, out_dir: Path, node: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("round14_*.zip"):
        old.unlink()

    meta_zip = out_dir / f"round14_{node}_meta.zip"
    meta_files, heavy_files = [], []
    for p in sorted(work_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(work_dir)
        if rel.parts[0] == "packaged":
            continue
        if p.suffix == ".gz":
            heavy_files.append(p)
        else:
            meta_files.append(p)

    with zipfile.ZipFile(meta_zip, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in meta_files:
            z.write(p, arcname=str(p.relative_to(work_dir)))

    parts: list[Path] = []
    if heavy_files:
        part_idx = 1
        cur_zip_path = out_dir / f"round14_{node}_part{part_idx:02d}.zip"
        cur_z = zipfile.ZipFile(cur_zip_path, "w", compression=zipfile.ZIP_STORED)
        cur_bytes = 256
        try:
            for p in heavy_files:
                sz = p.stat().st_size
                if cur_bytes > 256 and cur_bytes + sz + 256 > MAX_PART_BYTES:
                    cur_z.close()
                    parts.append(cur_zip_path)
                    part_idx += 1
                    cur_zip_path = out_dir / f"round14_{node}_part{part_idx:02d}.zip"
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

    for be in sorted((work_dir / "tracks").glob("*/block_effects.csv")):
        dst = out_dir / f"block_effects_{be.parent.name}.csv"
        shutil.copy2(be, dst)
        top_files.append(dst)

    all_outputs = [meta_zip] + parts + top_files
    for zp in [meta_zip] + parts:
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
    tracks, track_contrasts = evaluate_app_tracks(work_dir)
    _write_csv(work_dir / "comparison.csv", track_contrasts, fields=["track", "scope", "arm", "ratio", "lo", "hi", "n_blocks"])
    summary = {"node": eff_node, "tracks": tracks}
    (work_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (work_dir / "REPORT.md").write_text(render_report(eff_node, freeze, tracks), encoding="utf-8")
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
