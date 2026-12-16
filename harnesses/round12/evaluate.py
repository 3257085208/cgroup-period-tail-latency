#!/usr/bin/env python3
"""Round 12 pure-stdlib evaluator, bootstrap contrasts, REPORT.md generator, and <10.5 MiB chunked packer."""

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

MAX_PART_BYTES = 10_500_000  # Strictly below 12 MB repository push guard


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def bootstrap_geom_ratio(ratios: list[float], n_boot: int = 10000, seed: int = 12012) -> dict:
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
        ge10 = [int(x["ge_10ms"]) for x in items]
        ge2 = [int(x["ge_2ms"]) for x in items]
        maxg = [float(x["max_gap_ms"]) for x in items]
        mops = [float(x["throughput_mops"]) for x in items]
        bu = [int(x["cg_burst_usec"]) for x in items]
        th = [int(x["cg_throttled_usec"]) for x in items]
        summary[arm] = {
            "blocks": len(items),
            "median_ge_2ms": round(statistics.median(ge2), 2),
            "median_ge_10ms": round(statistics.median(ge10), 2),
            "median_max_gap_ms": round(statistics.median(maxg), 3),
            "median_throughput_mops": round(statistics.median(mops), 3),
            "median_burst_usec": int(statistics.median(bu)),
            "median_throttled_usec": int(statistics.median(th)),
        }
        if arm != "H5":
            ratios_max = [
                float(by_blk_arm[(b, arm)]["max_gap_ms"]) / max(float(by_blk_arm[(b, "H5")]["max_gap_ms"]), 1e-6)
                for b in blocks
                if (b, arm) in by_blk_arm and (b, "H5") in by_blk_arm
            ]
            ratios_mops = [
                float(by_blk_arm[(b, arm)]["throughput_mops"]) / max(float(by_blk_arm[(b, "H5")]["throughput_mops"]), 1e-6)
                for b in blocks
                if (b, arm) in by_blk_arm and (b, "H5") in by_blk_arm
            ]
            ci_max = bootstrap_geom_ratio(ratios_max)
            ci_mops = bootstrap_geom_ratio(ratios_mops)
            contrasts.append({
                "track": "micro1",
                "scope": "max_gap_ms_vs_H5",
                "arm": arm,
                "ratio": ci_max["est"],
                "lo": ci_max["lo"],
                "hi": ci_max["hi"],
                "n_blocks": ci_max["n"],
            })
            contrasts.append({
                "track": "micro1",
                "scope": "throughput_mops_vs_H5",
                "arm": arm,
                "ratio": ci_mops["est"],
                "lo": ci_mops["lo"],
                "hi": ci_mops["hi"],
                "n_blocks": ci_mops["n"],
            })
    return {"arm_summary": summary, "contrasts": contrasts}


def evaluate_tracks(work_dir: Path) -> tuple[dict, list[dict]]:
    tracks_dir = work_dir / "tracks"
    if not tracks_dir.exists():
        return {}, []
    track_summaries = {}
    all_contrasts = []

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

        # Map (block, arm, arrival, mode) -> list of stage metrics (handles C_fast having 2 burst + 2 closed stages per block)
        grouped = defaultdict(list)
        arm_mode_vals = defaultdict(list)
        for r in srows:
            key = (int(r["block"]), r["arm"], r["arrival"], r["mode"])
            grouped[key].append(r)
            arm_mode_vals[(r["arm"], r["arrival"], r["mode"])].append(r)

        arm_table = {}
        for (arm, arr, mode), items in sorted(arm_mode_vals.items()):
            arm_table[f"{arm}|{arr}|{mode}"] = {
                "arm": arm,
                "arrival": arr,
                "mode": mode,
                "stages": len(items),
                "median_p99_ms": round(statistics.median(float(x["lat_p99"]) for x in items), 3),
                "median_p999_ms": round(statistics.median(float(x["lat_p999"]) for x in items), 3),
                "median_rps": round(statistics.median(float(x["rps"]) for x in items), 1),
                "max_disp_p99_ms": round(max(float(x["disp_p99"]) for x in items), 3),
            }

        # Paired block contrasts against H5 (or periodic_200ms baseline inside A1)
        blocks = sorted({int(r["block"]) for r in srows})
        arms = sorted({r["arm"] for r in srows})
        arrivals = sorted({r["arrival"] for r in srows})
        modes = sorted({r["mode"] for r in srows})

        track_contrasts = []
        for mode in modes:
            for arr in arrivals:
                if "H5" not in arms:
                    continue
                for arm in arms:
                    if arm == "H5":
                        continue
                    ratios_p99 = []
                    ratios_p999 = []
                    for b in blocks:
                        num_items = grouped.get((b, arm, arr, mode), [])
                        den_items = grouped.get((b, "H5", arr, mode), [])
                        if num_items and den_items:
                            num_g = math.exp(sum(math.log(max(float(x["lat_p99"]), 1e-6)) for x in num_items) / len(num_items))
                            den_g = math.exp(sum(math.log(max(float(x["lat_p99"]), 1e-6)) for x in den_items) / len(den_items))
                            ratios_p99.append(num_g / den_g)
                            num_g999 = math.exp(sum(math.log(max(float(x["lat_p999"]), 1e-6)) for x in num_items) / len(num_items))
                            den_g999 = math.exp(sum(math.log(max(float(x["lat_p999"]), 1e-6)) for x in den_items) / len(den_items))
                            ratios_p999.append(num_g999 / den_g999)
                    if ratios_p99:
                        ci = bootstrap_geom_ratio(ratios_p99)
                        ci999 = bootstrap_geom_ratio(ratios_p999)
                        track_contrasts.append({
                            "track": track,
                            "scope": f"{mode}|{arr}|p99_vs_H5",
                            "arm": arm,
                            "ratio": ci["est"],
                            "lo": ci["lo"],
                            "hi": ci["hi"],
                            "n_blocks": ci["n"],
                        })
                        track_contrasts.append({
                            "track": track,
                            "scope": f"{mode}|{arr}|p999_vs_H5",
                            "arm": arm,
                            "ratio": ci999["est"],
                            "lo": ci999["lo"],
                            "hi": ci999["hi"],
                            "n_blocks": ci999["n"],
                        })

        # Special A1 contrast: jitter_200ms_pm50ms / periodic_200ms within each arm
        if track == "A1" and "periodic_200ms" in arrivals and "jitter_200ms_pm50ms" in arrivals:
            for arm in arms:
                ratios_jit = []
                for b in blocks:
                    j_it = grouped.get((b, arm, "jitter_200ms_pm50ms", "burst"), [])
                    p_it = grouped.get((b, arm, "periodic_200ms", "burst"), [])
                    if j_it and p_it:
                        ratios_jit.append(float(j_it[0]["lat_p99"]) / max(float(p_it[0]["lat_p99"]), 1e-6))
                if ratios_jit:
                    ci = bootstrap_geom_ratio(ratios_jit)
                    track_contrasts.append({
                        "track": track,
                        "scope": "burst|jitter_over_periodic|p99",
                        "arm": arm,
                        "ratio": ci["est"],
                        "lo": ci["lo"],
                        "hi": ci["hi"],
                        "n_blocks": ci["n"],
                    })

        # Special C_fast contrasts: combined burst+closed ratio vs H5, and hindsight posthoc
        cfast_telemetry = None
        if track == "C_fast":
            for arm in arms:
                if arm == "H5":
                    continue
                both_ratios = []
                for b in blocks:
                    b_n = grouped.get((b, arm, "periodic_200ms", "burst"), [])
                    b_d = grouped.get((b, "H5", "periodic_200ms", "burst"), [])
                    c_n = grouped.get((b, arm, "periodic_200ms", "closed"), [])
                    c_d = grouped.get((b, "H5", "periodic_200ms", "closed"), [])
                    if b_n and b_d and c_n and c_d:
                        rb = math.exp(sum(math.log(float(x["lat_p99"])) for x in b_n) / len(b_n)) / math.exp(
                            sum(math.log(float(x["lat_p99"])) for x in b_d) / len(b_d)
                        )
                        rc = math.exp(sum(math.log(float(x["lat_p99"])) for x in c_n) / len(c_n)) / math.exp(
                            sum(math.log(float(x["lat_p99"])) for x in c_d) / len(c_d)
                        )
                        both_ratios.append(math.sqrt(rb * rc))
                if both_ratios:
                    ci = bootstrap_geom_ratio(both_ratios)
                    track_contrasts.append({
                        "track": track,
                        "scope": "both|periodic_200ms|p99_vs_H5",
                        "arm": arm,
                        "ratio": ci["est"],
                        "lo": ci["lo"],
                        "hi": ci["hi"],
                        "n_blocks": ci["n"],
                    })
            wcsv = tdir / "windows.csv"
            if wcsv.exists():
                wrows = [w for w in _read_csv(wcsv) if w["arm"] == "APC_400ms"]
                cfast_telemetry = {
                    "apc_windows": len(wrows),
                    "switches": sum(1 for w in wrows if w["switched"] == "True"),
                    "rollbacks": sum(1 for w in wrows if w["rollback"] == "True"),
                    "unsafe_windows": sum(1 for w in wrows if w["unsafe"] == "True"),
                }

        # Aggregate cpu.stat telemetry by arm
        cpu_by_arm = defaultdict(list)
        for r in rrows:
            cpu_by_arm[(r["arm"], r["arrival"])].append(r)
        cpu_summary = {
            f"{a}|{arr}": {
                "median_nr_throttled": int(statistics.median(int(x["nr_throttled"]) for x in items)),
                "median_throttled_usec": int(statistics.median(int(x["throttled_usec"]) for x in items)),
                "median_nr_bursts": int(statistics.median(int(x["nr_bursts"]) for x in items)),
                "median_burst_usec": int(statistics.median(int(x["burst_usec"]) for x in items)),
                "median_parent_nr_throttled": int(statistics.median(int(x["parent_nr_throttled"]) for x in items)),
            }
            for (a, arr), items in sorted(cpu_by_arm.items())
        }

        track_summaries[track] = {
            "arm_table": arm_table,
            "cpu_stat": cpu_summary,
            "contrasts": track_contrasts,
            "cfast_telemetry": cfast_telemetry,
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
    lines = [f"# Round 12 Evaluation Report (`{node}`)", ""]
    if freeze:
        lines.append(
            f"- **Node / Arch / Kernel**: `{freeze.get('node')}` / `{freeze.get('arch')}` / `{freeze.get('kernel')}` (CPUs: {freeze.get('cpus')})"
        )
        cal = freeze.get("calibration") or {}
        if cal:
            lines.append(f"- **Workload Calibration**: `{json.dumps(cal)}`")
    lines.append("")

    if micro1:
        lines.extend(["## Suite `micro1` (1-vCPU Continuous Gap & `cpu.max.burst`)", "", "| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (µs) | Burst used (µs) |", "|---|---:|---:|---:|---:|---:|---:|"])
        for arm, s in micro1["arm_summary"].items():
            lines.append(
                f"| `{arm}` | {s['blocks']} | {s['median_max_gap_ms']:.2f} | {s['median_ge_10ms']:.1f} | {s['median_throughput_mops']:.2f} | {s['median_throttled_usec']} | {s['median_burst_usec']} |"
            )
        lines.append("")

    for tr, info in sorted(tracks.items()):
        lines.extend([f"## Track `{tr}`", "", "| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |", "|---|---|---|---:|---:|---:|---:|"])
        for _, row in info["arm_table"].items():
            lines.append(
                f"| `{row['arm']}` | `{row['arrival']}` | `{row['mode']}` | {row['median_p99_ms']:.2f} | {row['median_p999_ms']:.2f} | {row['median_rps']:.1f} | {row['max_disp_p99_ms']:.2f} |"
            )
        if info["contrasts"]:
            lines.extend(["", "| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |", "|---|---|---:|---|---:|"])
            for c in info["contrasts"]:
                lines.append(f"| `{c['scope']}` | `{c['arm']}` | **{c['ratio']:.3f}** | [{c['lo']:.3f}, {c['hi']:.3f}] | {c['n_blocks']} |")
        if info.get("cfast_telemetry"):
            lines.extend(["", f"- `APC_400ms` telemetry: `{info['cfast_telemetry']}`"])
        lines.append("")

    return "\n".join(lines) + "\n"


def package_results(work_dir: Path, out_dir: Path, node: str) -> dict:
    """Package metadata + pilot + chunked <= 10.5 MiB trace zips with SHA256SUMS.txt."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove old zips/manifests in out_dir cleanly
    for old in out_dir.glob("round12_*.zip"):
        old.unlink()

    meta_zip = out_dir / f"round12_{node}_meta.zip"
    pilot_zip = out_dir / f"round12_{node}_pilot.zip"

    # Identify trace/timeline/gap heavy files vs lightweight metadata/CSVs
    meta_files: list[Path] = []
    pilot_files: list[Path] = []
    heavy_files: list[Path] = []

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
        cur_zip_path = out_dir / f"round12_{node}_part{part_idx:02d}.zip"
        cur_z = zipfile.ZipFile(cur_zip_path, "w", compression=zipfile.ZIP_STORED)
        cur_bytes = 256
        try:
            for p in heavy_files:
                sz = p.stat().st_size
                if cur_bytes > 256 and cur_bytes + sz + 256 > MAX_PART_BYTES:
                    cur_z.close()
                    parts.append(cur_zip_path)
                    part_idx += 1
                    cur_zip_path = out_dir / f"round12_{node}_part{part_idx:02d}.zip"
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

    sums_lines = []
    manifest_entries = []
    for fp in sorted(all_outputs):
        h = sha256_file(fp)
        sz = fp.stat().st_size
        sums_lines.append(f"{h}  {fp.name}")
        manifest_entries.append({"file": fp.name, "bytes": sz, "sha256": h})

    (out_dir / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
    manifest = {
        "node": node,
        "archives": manifest_entries,
        "max_archive_bytes": max(e["bytes"] for e in manifest_entries),
    }
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def evaluate_and_pack(work_dir: Path, out_dir: Path | None = None, node: str | None = None) -> dict:
    freeze = json.loads((work_dir / "freeze.json").read_text(encoding="utf-8")) if (work_dir / "freeze.json").exists() else None
    eff_node = node or (freeze["node"] if freeze else "node")
    micro1 = evaluate_micro1(work_dir)
    tracks, track_contrasts = evaluate_tracks(work_dir)

    all_contrasts = []
    if micro1:
        all_contrasts.extend(micro1["contrasts"])
    all_contrasts.extend(track_contrasts)

    _write_comparison_csv(work_dir / "comparison.csv", all_contrasts)
    summary = {"node": eff_node, "micro1": micro1, "tracks": tracks}
    (work_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (work_dir / "REPORT.md").write_text(render_report(eff_node, freeze, micro1, tracks), encoding="utf-8")

    manifest = None
    if out_dir is not None:
        manifest = package_results(work_dir, out_dir, eff_node)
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
