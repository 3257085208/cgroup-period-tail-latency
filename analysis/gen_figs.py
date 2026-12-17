#!/usr/bin/env python3
"""Generate compact, publication-grade vector figures (.pdf and .svg) for the v14 JSA manuscript.
Reads strictly from verified repository datasets across historical data and Rounds 11-14.
No external dependencies beyond Python stdlib + numpy + matplotlib.
"""

from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "data" / "historical"
V11_DATA = HIST / "v11"
RAW_DATA = HIST
R11_DIR = HIST
R12_RES = ROOT / "data" / "round12_results"
R13_RES = ROOT / "data" / "round13_results"
V14_DATA = ROOT / "data"
OUT_DIR = ROOT / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#1b3a57"
VERMILION = "#c84b18"
TEAL = "#00806e"
BLUE = "#2b6cb0"
AMBER = "#b7791f"
SLATE = "#5c6b73"
LIGHT = "#d7e0e6"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Liberation Sans", "DejaVu Sans", "Arial"],
    "font.size": 8.0,
    "axes.titlesize": 8.6,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.0,
    "xtick.labelsize": 7.2,
    "ytick.labelsize": 7.2,
    "legend.fontsize": 6.9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#8b99a3",
    "axes.linewidth": 0.7,
    "axes.labelcolor": "#1a2530",
    "text.color": "#1a2530",
    "xtick.color": "#33414d",
    "ytick.color": "#33414d",
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.035,
})


def load_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_fig(fig: plt.Figure, stem: str) -> None:
    for ext in ("pdf", "svg"):
        fig.savefig(OUT_DIR / f"{stem}.{ext}", format=ext)
    plt.close(fig)
    print(f"generated {stem}.pdf/.svg")


# ---------------------------------------------------------------------------
# Figure 1: Budget replenishment model + Round 10 control/period curve
# ---------------------------------------------------------------------------
def make_fig1() -> None:
    r10 = load_csv(V11_DATA / "r10_runs.csv")
    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 2.65), layout="constrained",
        gridspec_kw={"width_ratios": [1.05, 1.05]},
    )

    ax_a.broken_barh([(0, 20.0)], (1.55, 0.44), facecolors=NAVY, edgecolor="none")
    ax_a.text(10.0, 1.77, "20 ms (0 throttles)", ha="center", va="center",
              color="white", fontsize=6.7, fontweight="bold")
    ax_a.text(-0.8, 1.77, "50 ms\n(25.5/50)", ha="right", va="center",
              fontsize=7.0, fontweight="bold", color=NAVY)
    ax_a.plot([20.0, 20.0], [1.45, 2.13], color=NAVY, ls=":", lw=1.0)
    ax_a.text(20.8, 1.77, "Done: 20.0 ms", va="center", fontsize=6.9, fontweight="bold", color=NAVY)

    runs_5, waits_5 = [], []
    for k in range(7):
        runs_5.append((k * 5.0, 2.55))
        waits_5.append((k * 5.0 + 2.55, 2.45))
    runs_5.append((35.0, 2.15))
    ax_a.broken_barh(runs_5, (0.58, 0.43), facecolors=VERMILION, edgecolor="none")
    ax_a.broken_barh(waits_5, (0.58, 0.43), facecolors="#f2d5cb", edgecolor=VERMILION, lw=0.4, hatch="///")
    ax_a.text(-0.8, 0.79, "5 ms\n(2.55/5)", ha="right", va="center",
              fontsize=7.0, fontweight="bold", color=VERMILION)
    ax_a.plot([37.15, 37.15], [0.48, 1.14], color=VERMILION, ls=":", lw=1.0)
    ax_a.text(18.5, 1.14, "7 throttle stalls × 2.45 ms = +17.15 ms wait",
              ha="center", va="bottom", fontsize=6.8, color=VERMILION, fontweight="bold")
    ax_a.text(37.9, 0.79, "Done:\n37.15 ms", va="center", fontsize=6.8, fontweight="bold", color=VERMILION)

    ax_a.text(
        21.5, 0.04,
        "Tested LTS 6.1/6.12 bound: cpu.max.burst $\\leq Q_c = \\rho_c P_c$\n"
        "5 ms cap: $\\leq 2.55$ ms credit  |  50 ms cap: $\\leq 25.5$ ms",
        ha="center", va="bottom", fontsize=6.5, color="#233240",
        bbox=dict(boxstyle="round,pad=0.24", fc="#f3f6f8", ec="#b4c2cc", lw=0.6),
    )

    ax_a.set_xlim(-0.5, 47.0)
    ax_a.set_ylim(-0.04, 2.24)
    ax_a.set_yticks([])
    ax_a.set_xlabel("Elapsed wall time since 20 ms batch arrival (ms)")
    ax_a.set_title("(a) Sub-period slicing vs. 20 ms burst demand", loc="left")

    burst_arms = ["free", "parent", "H100", "H50", "H25", "H10", "H5"]
    b_med, b_q25, b_q75 = [], [], []
    for a in burst_arms:
        vals = [float(r["p99"]) for r in r10 if r["work"] == "burst" and r["case"] == a]
        b_med.append(float(np.median(vals)))
        b_q25.append(float(np.percentile(vals, 25)))
        b_q75.append(float(np.percentile(vals, 75)))

    closed_arms = ["H100", "H50", "H25", "H10", "H5"]
    c_x = [2, 3, 4, 5, 6]
    c_med, c_q25, c_q75 = [], [], []
    for a in closed_arms:
        vals = [float(r["p99"]) for r in r10 if r["work"] == "closed" and r["case"] == a]
        c_med.append(float(np.median(vals)))
        c_q25.append(float(np.percentile(vals, 25)))
        c_q75.append(float(np.percentile(vals, 75)))

    bx = np.arange(len(burst_arms))
    ax_b.errorbar(
        bx, b_med,
        yerr=[np.array(b_med) - np.array(b_q25), np.array(b_q75) - np.array(b_med)],
        fmt="o-", color=VERMILION, lw=1.6, ms=4.4, capsize=2.8, elinewidth=0.9,
        label="Open-loop burst (3000 rps)",
    )
    ax_b.errorbar(
        c_x, c_med,
        yerr=[np.array(c_med) - np.array(c_q25), np.array(c_q75) - np.array(c_med)],
        fmt="s--", color=TEAL, lw=1.6, ms=4.2, capsize=2.8, elinewidth=0.9,
        label="Closed-loop (16 conns)",
    )
    ax_b.axvline(1.5, color="#b8c4cc", ls="--", lw=0.8)
    ax_b.text(0.5, 90.0, "Controls", ha="center", va="top", fontsize=6.7, color=SLATE, fontweight="bold")
    ax_b.text(3.9, 90.0, "Child period sweep (51% / 50% parent)", ha="center", va="top", fontsize=6.7, color=NAVY, fontweight="bold")

    ax_b.text(0.0, b_med[0] + 6.0, f"{b_med[0]:.1f}", ha="center", fontsize=6.5, color=VERMILION)
    ax_b.text(1.0, b_med[1] + 5.0, f"{b_med[1]:.1f}", ha="center", fontsize=6.5, color=VERMILION)
    ax_b.text(2.0, b_med[2] - 7.8, f"{b_med[2]:.1f}", ha="center", fontsize=6.5, color=VERMILION)
    ax_b.text(6.0, b_med[6] + 4.5, f"{b_med[6]:.1f}", ha="center", fontsize=6.5, color=VERMILION, fontweight="bold")
    ax_b.text(2.0, c_med[0] + 4.5, f"{c_med[0]:.1f}", ha="center", fontsize=6.5, color=TEAL)
    ax_b.text(6.0, c_med[-1] - 7.0, f"{c_med[-1]:.1f}", ha="center", fontsize=6.5, color=TEAL, fontweight="bold")

    ax_b.set_xticks(bx)
    ax_b.set_xticklabels(burst_arms, fontsize=7.0)
    ax_b.set_ylabel("Median request p99 latency (ms, IQR)")
    ax_b.set_ylim(0, 93)
    ax_b.grid(axis="y", alpha=0.22)
    ax_b.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.01, 0.87), fontsize=6.6)
    ax_b.set_title("(b) Round 10 controls & inversion across period", loc="left")

    save_fig(fig, "fig_budget_model")


# ---------------------------------------------------------------------------
# Figure 2: Cross-platform continuous CPU compute (1x3: R5/6 gaps, b4 sweep, R12/13 micro1 cross-ISA)
# ---------------------------------------------------------------------------
def make_fig2() -> None:
    rows = load_csv(RAW_DATA / "cpu.csv")
    s18_13 = json.loads((R13_RES / "LEC-018" / "summary.json").read_text(encoding="utf-8"))
    s39_13 = json.loads((R13_RES / "LEC-039" / "summary.json").read_text(encoding="utf-8"))
    s69_12 = json.loads((R12_RES / "LEC-069" / "summary.json").read_text(encoding="utf-8"))
    s58_12 = json.loads((R12_RES / "LEC-058" / "summary.json").read_text(encoding="utf-8"))

    fig, (ax_a, ax_b, ax_c) = plt.subplots(
        1, 3, figsize=(7.55, 2.55), layout="constrained",
        gridspec_kw={"width_ratios": [1.0, 1.0, 1.15]},
    )

    batches = [
        ("c1", "LEC-005\n(6.18)"),
        ("c4b", "LEC-069\n(6.12)"),
        ("intel", "Xeon KVM\n(6.12)"),
    ]
    cases = [("T0", "50 ms", NAVY, "o"), ("T3", "25 ms", BLUE, "s"), ("T6", "5 ms", TEAL, "^")]
    x_base = np.arange(len(batches))
    offsets = [-0.24, 0.0, 0.24]
    rng = np.random.default_rng(12)

    for bi, (bkey, _) in enumerate(batches):
        sub = [r for r in rows if r["batch"] == bkey]
        for ci, (ckey, clbl, col, mk) in enumerate(cases):
            vals = np.array([float(r["rate35"]) for r in sub if r["case"] == ckey])
            xp = x_base[bi] + offsets[ci]
            jitter = rng.uniform(-0.055, 0.055, size=len(vals))
            ax_a.scatter(xp + jitter, vals, s=9, color=col, alpha=0.4, edgecolors="none", zorder=2)
            mean_v = float(vals.mean())
            ax_a.plot([xp - 0.09, xp + 0.09], [mean_v, mean_v], color=col, lw=1.8, zorder=4)
            ax_a.scatter([xp], [mean_v], s=22, color=col, marker=mk, zorder=5,
                         label=clbl if bi == 0 else None)
            if mean_v > 0.2 or ckey == "T6":
                y_txt = mean_v + 0.55 if mean_v > 0.2 else 0.55
                ax_a.text(xp, y_txt, f"{mean_v:.2f}", ha="center", va="bottom",
                          fontsize=6.0, fontweight="bold", color=col)

    ax_a.set_xticks(x_base)
    ax_a.set_xticklabels([lbl for _, lbl in batches], fontsize=6.8)
    ax_a.set_ylabel("Runnable gaps > 35 ms (s$^{-1}$)")
    ax_a.set_ylim(-0.6, 11.7)
    ax_a.set_xlim(-0.5, 2.55)
    ax_a.grid(axis="y", alpha=0.22)
    ax_a.legend(frameon=False, ncol=3, loc="upper right",
                bbox_to_anchor=(1.02, 1.02), fontsize=6.0, handletextpad=0.2, columnspacing=0.45)
    ax_a.set_title("(a) >35 ms compute stall elimination", loc="left")

    sweep_order = [
        ("T7", "Par."),
        ("T2", "100"),
        ("T0", "50"),
        ("T3", "25"),
        ("T4", "20"),
        ("T5", "10"),
        ("T6", "5"),
    ]
    b4 = [r for r in rows if r["batch"] == "b4"]
    r35_means, pk_means = [], []
    for ck, _ in sweep_order:
        sub = [r for r in b4 if r["case"] == ck]
        r35_means.append(float(np.mean([float(r["rate35"]) for r in sub])))
        pk_means.append(float(np.mean([float(r["peak"]) for r in sub])))

    xs = np.arange(len(sweep_order))
    ax_b.bar(xs, r35_means, width=0.52,
             color=[SLATE, VERMILION, AMBER, BLUE, BLUE, TEAL, TEAL],
             alpha=0.82, zorder=2)
    ax_b.set_xticks(xs)
    ax_b.set_xticklabels([lbl for _, lbl in sweep_order], fontsize=6.8)
    ax_b.set_xlabel("Child period $P_c$ (ms)")
    ax_b.set_ylabel("Mean gaps > 35 ms (s$^{-1}$)", color=NAVY)
    ax_b.set_ylim(0, 11.8)
    ax_b.grid(axis="y", alpha=0.2)

    ax_b2 = ax_b.twinx()
    ax_b2.spines["top"].set_visible(False)
    ax_b2.spines["right"].set_color(VERMILION)
    ax_b2.plot(xs, pk_means, color=VERMILION, marker="D", ms=3.8, lw=1.4, zorder=5)
    ax_b2.set_ylabel("Max gap (ms)", color=VERMILION)
    ax_b2.tick_params(axis="y", colors=VERMILION, labelsize=6.8)
    ax_b2.set_ylim(0, 62)

    for xi, (rv, pv) in enumerate(zip(r35_means, pk_means)):
        ax_b2.text(xi + (0.14 if xi == 2 else 0.0), pv + 2.2, f"{pv:.1f}",
                   ha="left" if xi == 2 else "center", va="bottom",
                   fontsize=5.9, color=VERMILION, fontweight="bold")
    ax_b.set_title("(b) Period sweep under 50% parent", loc="left")

    # Panel (c): Cross-ISA & Cross-Scheduler micro1 (6.1 CFS ARM64 & x86_64 vs 6.12 EEVDF)
    m_arms = ["S5_B", "H5", "H5_Bpc", "H10_Bpc", "H25_Bpc", "H50"]
    m_lbls = ["S5\nB", "H5", "H5\nBpc", "H10\nBpc", "H25\nBpc", "H50"]
    nodes = [
        ("018 ARM 6.1 CFS", s18_13["micro1"]["arm_summary"], TEAL),
        ("039 x86 6.1 CFS", s39_13["micro1"]["arm_summary"], BLUE),
        ("069 EPYC 6.12", s69_12["micro1"]["arm_summary"], NAVY),
        ("058 Xeon 6.12", s58_12["micro1"]["arm_summary"], AMBER),
    ]
    xc = np.arange(len(m_arms))
    w = 0.20
    for ni, (nlbl, arm_sum, col) in enumerate(nodes):
        vals = [float(arm_sum[a]["median_ge_10ms"]) for a in m_arms]
        pos = xc + (ni - 1.5) * w
        ax_c.bar(pos, vals, width=w, color=col, alpha=0.88, label=nlbl, zorder=3)
    ax_c.set_xticks(xc)
    ax_c.set_xticklabels(m_lbls, fontsize=6.5)
    ax_c.set_ylabel("Median gaps $\\geq 10$ ms (10 s run)")
    ax_c.set_ylim(0, 290)
    ax_c.grid(axis="y", alpha=0.22)
    ax_c.legend(frameon=False, loc="upper left", fontsize=5.8, handlelength=1.0, labelspacing=0.25)
    ax_c.text(0.45, 0.56, "burst cap $\\leq Q_c$\nre-stalls at H25_Bpc",
              transform=ax_c.transAxes, ha="center", va="center", fontsize=5.9, color=NAVY,
              bbox=dict(boxstyle="round,pad=0.2", fc="#f3f6f8", ec="#b4c2cc", lw=0.6))
    ax_c.set_title("(c) Cross-ISA 6.1 CFS vs. 6.12 EEVDF", loc="left")

    save_fig(fig, "fig_microbench")


# ---------------------------------------------------------------------------
# Figure 3: Application Tail Latency Inversion across Arrivals, Memory & Quota Geometry
# ---------------------------------------------------------------------------
def make_fig3() -> None:
    redis_rows = load_csv(RAW_DATA / "redis.csv")
    guest_rows = {(r["metric"], r["target"]): r for r in load_csv(V11_DATA / "guest.csv")}
    r10_c = {r["quantity"]: r for r in load_csv(V11_DATA / "r10_contrasts.csv")}
    comp_r12_69 = {(r["track"], r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"]))
                   for r in load_csv(R12_RES / "LEC-069" / "comparison.csv")}
    r13 = json.loads((V14_DATA / "r13_derived.json").read_text(encoding="utf-8"))

    fig, (ax_a, ax_b, ax_c) = plt.subplots(
        1, 3, figsize=(7.65, 3.15), layout="constrained",
        gridspec_kw={"width_ratios": [0.78, 1.15, 1.12]},
    )

    # Panel (a): Same-host F1 vs F4 slopes
    for exp, title, x_off in [("F1", "Burst\n(n=40)", 0.0), ("F4", "Poisson\n(n=20)", 1.35)]:
        sub = [r for r in redis_rows if r["experiment"] == exp]
        t0 = {r["run"][:-2]: float(r["total_p99"]) for r in sub if r["case"] == "T0"}
        t6 = {r["run"][:-2]: float(r["total_p99"]) for r in sub if r["case"] == "T6"}
        for blk in sorted(set(t0) & set(t6)):
            y0, y6 = t0[blk], t6[blk]
            col = VERMILION if y6 > y0 else TEAL
            ax_a.plot([x_off, x_off + 0.75], [y0, y6], color=col, alpha=0.45, lw=0.8)
            ax_a.scatter([x_off, x_off + 0.75], [y0, y6], color=col, s=7, alpha=0.65)
        ax_a.text(x_off + 0.375, 168.0, title, ha="center", va="top", fontsize=7.0, fontweight="bold",
                  color=VERMILION if exp == "F1" else SLATE)

    ax_a.plot([], [], color=VERMILION, lw=1.1, label="5 ms > 50 ms")
    ax_a.plot([], [], color=TEAL, lw=1.1, label="5 ms < 50 ms")
    ax_a.set_xticks([0.0, 0.75, 1.35, 2.10])
    ax_a.set_xticklabels(["50", "5", "50", "5"], fontsize=7.0)
    ax_a.set_xlabel("Period (ms)")
    ax_a.set_xlim(-0.18, 2.28)
    ax_a.set_ylim(-5, 174)
    ax_a.set_ylabel("Scheduled-to-completion $p99$ (ms)")
    ax_a.grid(axis="y", alpha=0.2)
    ax_a.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.02, 0.84), fontsize=6.2)
    ax_a.text(1.62, 74.0, "Interaction:\n$I=1.439$\n[1.26, 1.68]",
              ha="center", va="center", fontsize=6.3, fontweight="bold", color=NAVY,
              bbox=dict(boxstyle="round,pad=0.22", fc="#f3f6f8", ec="#9fb0bb", lw=0.6))
    ax_a.set_title("(a) Same-host F1 vs. F4", loc="left")

    # Panel (b): R8 & R10 (5 ms / 50 ms ratio)
    rng = np.random.default_rng(42)
    f2_sub = [r for r in redis_rows if r["experiment"] == "F2"]
    t0_f2 = {r["run"][:-2]: float(r["total_p99"]) for r in f2_sub if r["case"] == "T0"}
    t6_f2 = {r["run"][:-2]: float(r["total_p99"]) for r in f2_sub if r["case"] == "T6"}
    logs_f2 = np.array([math.log(t6_f2[b] / t0_f2[b]) for b in sorted(t0_f2)])
    boot_f2 = np.exp(rng.choice(logs_f2, (50000, len(logs_f2))).mean(axis=1))
    f2_est, (f2_lo, f2_hi) = math.exp(logs_f2.mean()), np.percentile(boot_f2, [2.5, 97.5])

    items_b = [
        ("F1 Async burst (n=40)", 1.333, 1.227, 1.437, VERMILION),
        ("F1r 2nd guest (n=20)", float(guest_rows[("log_p99", "second")]["estimate"]),
         float(guest_rows[("log_p99", "second")]["lower"]),
         float(guest_rows[("log_p99", "second")]["upper"]), VERMILION),
        ("F2 Serialized (n=20)", f2_est, float(f2_lo), float(f2_hi), VERMILION),
        ("R10 Burst H5/H50", float(r10_c["burst"]["estimate"]), float(r10_c["burst"]["low"]), float(r10_c["burst"]["high"]), VERMILION),
        ("F4 Poisson (n=20)", 0.926, 0.806, 1.016, SLATE),
        ("R10 GET (n=20)", float(r10_c["get"]["estimate"]), float(r10_c["get"]["low"]), float(r10_c["get"]["high"]), SLATE),
        ("R10 nginx (n=20)", float(r10_c["nginx"]["estimate"]), float(r10_c["nginx"]["low"]), float(r10_c["nginx"]["high"]), SLATE),
        ("F3 Closed c=16 (n=39)", 0.542, 0.444, 0.660, TEAL),
        ("F3 Closed c=32 (n=10)", 0.450, 0.415, 0.481, TEAL),
        ("R10 Closed H5/H50", float(r10_c["closed"]["estimate"]), float(r10_c["closed"]["low"]), float(r10_c["closed"]["high"]), TEAL),
    ]
    ys_b = np.arange(len(items_b))
    ax_b.axhspan(-0.5, 3.5, color=VERMILION, alpha=0.045, zorder=0)
    ax_b.axhspan(3.5, 6.5, color=SLATE, alpha=0.04, zorder=0)
    ax_b.axhspan(6.5, 9.5, color=TEAL, alpha=0.045, zorder=0)
    ax_b.axvline(1.0, color="#233240", ls="--", lw=0.95, zorder=1)
    for y, (_, est, lo, hi, col) in zip(ys_b, items_b):
        ax_b.errorbar(est, y, xerr=[[est - lo], [hi - est]], fmt="o", color=col, ms=4.0, lw=1.3, capsize=2.3, zorder=4)
        ax_b.text(hi * 1.05, y, f"{est:.3f}", va="center", ha="left", fontsize=6.2, fontweight="bold", color=col)
    ax_b.set_xscale("log")
    ax_b.minorticks_off()
    ax_b.set_xlim(0.20, 2.75)
    ax_b.set_xticks([0.25, 0.5, 1.0, 1.5, 2.0])
    ax_b.set_xticklabels(["0.25×", "0.5×", "1.0×", "1.5×", "2.0×"], fontsize=6.8)
    ax_b.set_yticks(ys_b)
    ax_b.set_yticklabels([x[0] for x in items_b], fontsize=6.5)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Ratio 5 ms / 50 ms (<1 favors 5 ms)")
    ax_b.grid(axis="x", alpha=0.22)
    ax_b.set_title("(b) R8/R10 Lua & I/O boundaries", loc="left")

    # Panel (c): R12 & R13 Non-Lua, Memory Mix & Quota Ratio (P100 / P5 on LEC-069; <1 favors 100 ms)
    q_map = {(r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"])) for r in r13["q_sens"]["LEC-069"]["contrasts"]}
    b_map = {(r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"])) for r in r13["b_mix"]["LEC-069"]["contrasts"]}
    items_c = [
        ("B1: Redis SORT (burst)", *comp_r12_69[("B1", "burst|periodic_200ms|p99_vs_H5", "H100")], VERMILION),
        ("B4: C11 HTTP (burst)", *comp_r12_69[("B4", "burst|periodic_200ms|p99_vs_H5", "H100")], VERMILION),
        ("B_mix: 4M RAM HTTP", *b_map[("http_mem|burst|p99_vs_H5", "H100")], VERMILION),
        ("B_mix: Redis List", *b_map[("redis_mix|burst|p99_vs_H5", "H100")], VERMILION),
        ("Q_sens: P50C50_100", *q_map[("P50C50_100|burst|p99_vs_P50C50_100_P5", "P50C50_100_P100")], BLUE),
        ("Q_sens: P80C40_100", *q_map[("P80C40_100|burst|p99_vs_P80C40_100_P5", "P80C40_100_P100")], BLUE),
        ("Q_sens: P50C51_50", *q_map[("P50C51_50|burst|p99_vs_P50C51_50_P5", "P50C51_50_P100")], BLUE),
        ("Q_sens: P60C51_100", *q_map[("P60C51_100|burst|p99_vs_P60C51_100_P5", "P60C51_100_P100")], BLUE),
        ("Closed: B4 HTTP", *comp_r12_69[("B4", "closed|periodic_200ms|p99_vs_H5", "H100")], TEAL),
        ("Closed: Q P80C40", *q_map[("P80C40_100|closed|p99_vs_P80C40_100_P5", "P80C40_100_P100")], TEAL),
    ]
    ys_c = np.arange(len(items_c))
    ax_c.axvline(1.0, color="#233240", ls="--", lw=0.95, zorder=1)
    for y, (_, est, lo, hi, col) in zip(ys_c, items_c):
        ax_c.errorbar(est, y, xerr=[[max(0, est - lo)], [max(0, hi - est)]], fmt="o", color=col, ms=3.9, lw=1.25, capsize=2.2, zorder=4)
        if est < 1.0:
            ax_c.text(lo * 0.90, y, f"{est:.3f}", va="center", ha="right", fontsize=6.0, fontweight="bold", color=col)
        else:
            ax_c.text(hi * 1.07, y, f"{est:.2f}", va="center", ha="left", fontsize=6.0, fontweight="bold", color=col)
    ax_c.axhline(7.5, color=LIGHT, lw=0.8)
    ax_c.set_xscale("log")
    ax_c.minorticks_off()
    ax_c.set_xlim(0.18, 12.0)
    ax_c.set_xticks([0.25, 0.5, 1.0, 2.0, 5.0])
    ax_c.set_xticklabels(["0.25×", "0.5×", "1.0×", "2.0×", "5.0×"], fontsize=6.8)
    ax_c.set_yticks(ys_c)
    ax_c.set_yticklabels([x[0] for x in items_c], fontsize=6.4)
    ax_c.invert_yaxis()
    ax_c.set_xlabel("Ratio P100 / P5 (<1 favors 100 ms)")
    ax_c.grid(axis="x", alpha=0.22)
    ax_c.set_title("(c) Non-Lua, RAM & quota ratios", loc="left")

    save_fig(fig, "fig_workload_inversion")


# ---------------------------------------------------------------------------
# Figure 4 (merged): Burst completion deficit + R9 phase drift + R10 hierarchy ablation (2x2)
# ---------------------------------------------------------------------------
def make_fig4() -> None:
    prof = load_csv(V11_DATA / "profile.csv")
    blks = load_csv(V11_DATA / "block.csv")
    r9_summ = load_csv(V11_DATA / "r9_summary.csv")
    r9_est = {r["contrast"]: r for r in load_csv(V11_DATA / "r9_estimates.csv")}
    r10_c = {r["quantity"]: r for r in load_csv(V11_DATA / "r10_contrasts.csv")}

    fig, ((ax_a, ax_b), (ax_c, ax_d)) = plt.subplots(
        2, 2, figsize=(7.15, 4.75), layout="constrained",
        gridspec_kw={"width_ratios": [1.05, 1.0], "height_ratios": [1.0, 1.0]},
    )

    # Panel (a): Within-burst reply deficit
    for guest_key, lbl_prefix, ls_style in [("primary", "LEC-069", "-"), ("second", "2nd guest", ":")]:
        sub = sorted([r for r in prof if r["guest"] == guest_key], key=lambda x: int(x["ms"]))
        ms = [int(r["ms"]) for r in sub]
        y_t0 = [float(r["T0"]) for r in sub]
        y_t6 = [float(r["T6"]) for r in sub]
        ax_a.plot(ms, y_t0, ls=ls_style, lw=1.6 if guest_key == "primary" else 1.2, color=NAVY, label=f"{lbl_prefix} 50 ms")
        ax_a.plot(ms, y_t6, ls=ls_style, lw=1.6 if guest_key == "primary" else 1.2, color=VERMILION, label=f"{lbl_prefix} 5 ms")
        if guest_key == "primary":
            ax_a.fill_between(ms, y_t6, y_t0, where=np.array(y_t0) > np.array(y_t6), color=VERMILION, alpha=0.10)
    ax_a.axvline(40, color="#6d7c85", ls="--", lw=0.8)
    ax_a.annotate("70 ms gap:\n−302.1 replies", xy=(70, 203.65), xytext=(118, 265),
                  fontsize=6.4, fontweight="bold", color=VERMILION,
                  bbox=dict(boxstyle="round,pad=0.18", fc="#fff8f6", ec="#e6bfb2", lw=0.5),
                  arrowprops=dict(arrowstyle="->", color=VERMILION, lw=0.75))
    ax_a.set_xlim(10, 200)
    ax_a.set_ylim(0, 610)
    ax_a.set_xlabel("Time since 600-request burst onset (ms)")
    ax_a.set_ylabel("Mean replies per burst")
    ax_a.grid(alpha=0.2)
    ax_a.legend(frameon=False, loc="lower right", fontsize=6.4)
    ax_a.set_title("(a) Within-burst reply deficit under 5 ms", loc="left")

    # Panel (b): Block-by-block reply loss at 40 ms vs p99 ratio
    done40 = np.array([float(r["done40"]) for r in blks])
    ratio = np.array([float(r["ratio"]) for r in blks])
    blk_ids = [r["block"] for r in blks]
    exceptions = {"08", "19", "24", "25"}
    for x, y, bid in zip(done40, ratio, blk_ids):
        if bid in exceptions:
            ax_b.scatter([x], [y], color=TEAL, s=24, marker="D", zorder=5)
            ax_b.text(x - 3, y - 0.04, f"B{bid}", fontsize=6.0, color=TEAL, fontweight="bold", ha="right", va="top")
        else:
            ax_b.scatter([x], [y], color=VERMILION, s=15, alpha=0.8, zorder=4)
    ax_b.axhline(1.0, color="#233240", ls="--", lw=0.9)
    ax_b.axvline(0.0, color="#6d7c85", ls=":", lw=0.8)
    ax_b.scatter([], [], color=VERMILION, s=15, label="36/40 blocks (p99 > 1)")
    ax_b.scatter([], [], color=TEAL, s=22, marker="D", label="4/40 exceptions (p99 < 1)")
    ax_b.set_xlabel("Paired Δ replies at 40 ms (5 ms − 50 ms)")
    ax_b.set_ylabel("Paired p99 ratio (5 ms / 50 ms)")
    ax_b.set_ylim(0.50, 2.05)
    ax_b.grid(alpha=0.2)
    ax_b.legend(frameon=False, loc="upper left", fontsize=6.5)
    ax_b.set_title("(b) Block-level deficit vs. p99 ratio (F1, n=40)", loc="left")

    # Panel (c): Round 9 phase-drift sweep
    scheds = [("fixed", "Fixed\n(200 ms)"), ("alternating", "Alternating\n(199/201)"), ("sweep", "Phase Sweep\n(199 & 201)")]
    idx_s = {(r["schedule"], r["case"]): r for r in r9_summ}
    xs = np.arange(len(scheds))
    w = 0.34
    for ck, clbl, col, off in [("T0", "50 ms (T0)", NAVY, -w/2), ("T6", "5 ms (T6)", VERMILION, w/2)]:
        meds = [float(idx_s[(s, ck)]["median"]) for s, _ in scheds]
        p25s = [float(idx_s[(s, ck)]["p25"]) for s, _ in scheds]
        p75s = [float(idx_s[(s, ck)]["p75"]) for s, _ in scheds]
        ax_c.bar(xs + off, meds, width=w, color=col, alpha=0.86, label=clbl, zorder=2)
        ax_c.errorbar(xs + off, meds, yerr=[np.array(meds) - np.array(p25s), np.array(p75s) - np.array(meds)],
                      fmt="none", ecolor="#1a2530", elinewidth=0.9, capsize=2.6, zorder=4)
        for xi, mv, p75 in zip(xs, meds, p75s):
            ax_c.text(xi + off, p75 + 1.8, f"{mv:.1f}", ha="center", va="bottom", fontsize=6.3, color=col, fontweight="bold")
    for xi, (sk, _) in enumerate(scheds):
        ax_c.text(xi, 93.0, f"{float(r9_est[sk]['ratio']):.3f}×", ha="center", va="top", fontsize=6.4,
                  bbox=dict(boxstyle="round,pad=0.16", fc="#f3f6f8", ec="#b4c2cc", lw=0.5))
    ax_c.text(1.0, 105.0, f"Sweep/Fixed interaction: {float(r9_est['interaction']['ratio']):.3f} "
                          f"[{float(r9_est['interaction']['lower']):.3f}, {float(r9_est['interaction']['upper']):.3f}]",
              ha="center", va="top", fontsize=6.4, fontweight="bold", color=NAVY)
    ax_c.set_xticks(xs)
    ax_c.set_xticklabels([lbl for _, lbl in scheds], fontsize=6.9)
    ax_c.set_ylabel("Median request p99 (ms, IQR)")
    ax_c.set_ylim(0, 120)
    ax_c.grid(axis="y", alpha=0.2)
    ax_c.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.02), ncol=2, fontsize=6.4)
    ax_c.set_title("(c) Round 9 phase-drift sweep (14.4M reqs)", loc="left")

    # Panel (d): Round 10 hierarchy ablation
    h_items = [
        ("S5 / S50 (Single 50%)", float(r10_c["single"]["estimate"]), float(r10_c["single"]["low"]), float(r10_c["single"]["high"]), VERMILION),
        ("E5 / E50 (Equal 50/50)", float(r10_c["equal_hierarchy"]["estimate"]), float(r10_c["equal_hierarchy"]["low"]), float(r10_c["equal_hierarchy"]["high"]), VERMILION),
        ("H5 / H50 (51/50 hier.)", float(r10_c["burst"]["estimate"]), float(r10_c["burst"]["low"]), float(r10_c["burst"]["high"]), VERMILION),
        ("Interaction E / S", float(r10_c["parent_interaction"]["estimate"]), float(r10_c["parent_interaction"]["low"]), float(r10_c["parent_interaction"]["high"]), SLATE),
        ("Interaction H / E", float(r10_c["headroom_interaction"]["estimate"]), float(r10_c["headroom_interaction"]["low"]), float(r10_c["headroom_interaction"]["high"]), SLATE),
        ("Oracle Burst H100/H5", float(r10_c["burst_ratio"]["estimate"]), float(r10_c["burst_ratio"]["low"]), float(r10_c["burst_ratio"]["high"]), TEAL),
        ("Oracle Combined", float(r10_c["heldout_ratio"]["estimate"]), float(r10_c["heldout_ratio"]["low"]), float(r10_c["heldout_ratio"]["high"]), TEAL),
    ]
    ys = np.arange(len(h_items))
    ax_d.axvline(1.0, color="#233240", ls="--", lw=0.95)
    for y, (_, est, lo, hi, col) in zip(ys, h_items):
        ax_d.errorbar(est, y, xerr=[[est - lo], [hi - est]], fmt="o", color=col, ms=4.2, lw=1.3, capsize=2.4)
        ax_d.text(hi + 0.04, y, f"{est:.3f}", va="center", ha="left", fontsize=6.4, fontweight="bold", color=col)
    ax_d.axhline(2.5, color=LIGHT, lw=0.8)
    ax_d.axhline(4.5, color=LIGHT, lw=0.8)
    ax_d.set_yticks(ys)
    ax_d.set_yticklabels([x[0] for x in h_items], fontsize=6.6)
    ax_d.invert_yaxis()
    ax_d.set_xlim(0.18, 2.48)
    ax_d.set_xlabel("Paired geometric p99 ratio / interaction (95% CI)")
    ax_d.grid(axis="x", alpha=0.2)
    ax_d.set_title("(d) Round 10 hierarchy ablation & oracle", loc="left")

    save_fig(fig, "fig_burst_r9_r10")


# ---------------------------------------------------------------------------
# Figure 5: Mechanistic attribution: A2 1ms r_rm, M_model error, W_ratio valley & H_sib collapse (2x2)
# ---------------------------------------------------------------------------
def make_fig5() -> None:
    d12 = json.loads((V14_DATA / "r12_derived.json").read_text(encoding="utf-8"))
    r13 = json.loads((V14_DATA / "r13_derived.json").read_text(encoding="utf-8"))
    fig, ((ax_a, ax_b), (ax_c, ax_d)) = plt.subplots(
        2, 2, figsize=(7.15, 4.85), layout="constrained",
        gridspec_kw={"width_ratios": [1.02, 1.04], "height_ratios": [1.0, 1.0]},
    )

    # Panel (a): Track A2 1 ms cpu.stat repeated-measures correlation (n=20)
    a2_runs = load_csv(R12_RES / "LEC-069" / "tracks" / "A2" / "runs.csv")
    a2_stg = {(r["block"], r["arm"]): float(r["lat_p99"])
              for r in load_csv(R12_RES / "LEC-069" / "tracks" / "A2" / "stages.csv")}
    a2_styles = {
        "H100": ("H100 (0.3%)", TEAL, "o"),
        "H25_Bpc": ("H25_Bpc (1.1%)", BLUE, "s"),
        "H50": ("H50 (0.9%)", SLATE, "D"),
        "H5_Bpc": ("H5_Bpc (9.4%)", AMBER, "^"),
        "H5": ("H5 (9.7%)", VERMILION, "v"),
    }
    xs_all, ys_all = [], []
    for arm, (lbl, col, mk) in a2_styles.items():
        sub = [r for r in a2_runs if r["arm"] == arm]
        tx = [float(r["throttled_usec"]) / 1e6 for r in sub]
        ty = [a2_stg[(r["block"], arm)] for r in sub]
        xs_all.extend(tx)
        ys_all.extend(ty)
        ax_a.scatter(tx, ty, color=col, marker=mk, s=22, alpha=0.88, label=lbl, zorder=4)
    m_sl, b_ic = np.polyfit(xs_all, ys_all, 1)
    x_line = np.linspace(0.05, 3.35, 50)
    ax_a.plot(x_line, m_sl * x_line + b_ic, ls="--", color=NAVY, lw=1.0, zorder=2)
    r_rm = d12["mechanisms"]["a2"]["rm_corr_throttled_s_p99"]
    ax_a.text(0.04, 0.95, f"$r_{{\\mathrm{{rm}}}} = {r_rm:.4f}$ ($df=15, p<2\\times 10^{{-6}}$)\nPooled $r={d12['mechanisms']['a2']['corr_throttled_s_p99']:.3f}$ ($n=20$)",
              transform=ax_a.transAxes, va="top", fontsize=6.0, color=NAVY,
              bbox=dict(boxstyle="round,pad=0.2", fc="#f3f6f8", ec="#b4c2cc", lw=0.5))
    ax_a.set_xlim(-0.05, 3.45)
    ax_a.set_ylim(45, 112)
    ax_a.set_xlabel("Child throttled wait per 10 s run (s)")
    ax_a.set_ylabel("Request $p99$ latency (ms)")
    ax_a.grid(alpha=0.22)
    ax_a.legend(frameon=False, loc="lower right", fontsize=5.8, ncol=2, handletextpad=0.2, columnspacing=0.5)
    ax_a.set_title("(a) Track A2: 1 ms cpu.stat vs. burst p99", loc="left")

    # Panel (b): M_model Prop. 2 impulse vs Cor. 1 wave validation (LEC-069)
    pts = r13["m_model"]["LEC-069"]["points"]
    imp = [p for p in pts if p["kind"] == "impulse"]
    fw = [p for p in pts if p["kind"] == "finite_wave"]
    ax_b.plot([0, 125], [0, 125], color="#233240", ls="--", lw=0.95, label="Exact fit ($y = x$)")
    ax_b.fill_between([0, 125], [0, 125], [5, 130], color=TEAL, alpha=0.07)
    ax_b.fill_between([0, 125], [0, 120], [0, 125], color=TEAL, alpha=0.07)
    ax_b.scatter([p["t_pred_ms"] for p in imp], [p["t_meas_ms"] for p in imp],
                 color=NAVY, s=14, alpha=0.72, label=f"Impulses (MAE={r13['m_model']['LEC-069']['by_kind']['impulse']['mae_ms']:.2f} ms)", zorder=4)
    ax_b.scatter([p["t_pred_ms"] for p in fw], [p["t_meas_ms"] for p in fw],
                 color=VERMILION, marker="^", s=30, alpha=0.88, label=f"40 ms waves (MAE={r13['m_model']['LEC-069']['by_kind']['finite_wave']['mae_ms']:.1f} ms)", zorder=5)
    ax_b.text(12.5, 95, "40 ms wave lag:\n+18 to +37 ms\n(Redis + dispatch)", fontsize=5.9, color=VERMILION, fontweight="bold")
    ax_b.set_xlim(10, 122)
    ax_b.set_ylim(10, 122)
    ax_b.set_xlabel("Predicted completion $T_{\\mathrm{pred}}$ (ms)")
    ax_b.set_ylabel("Measured $T_{\\mathrm{meas}}$ (ms)")
    ax_b.grid(alpha=0.22)
    ax_b.legend(frameon=False, loc="lower right", fontsize=5.9)
    ax_b.set_title("(b) Track M_model: Prop. 2 & Cor. 1 audit", loc="left")

    # Panel (c): W_ratio burst-size vs Qc scaling valley
    wc_map = r13["w_ratio"]["LEC-069"]["wave_cpu_ms_approx"]
    c_map = {(r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"]))
             for r in r13["w_ratio"]["LEC-069"]["contrasts"]}
    rpfs = ["100", "250", "450", "600", "800"]
    xs = [wc_map[r] for r in rpfs]
    ax_c.axhline(1.0, color="#233240", ls="--", lw=0.9)
    for arm, lbl, col, mk in [
        ("H10", "H10 (5.1 ms)", AMBER, "^"),
        ("H25", "H25 (12.8 ms)", BLUE, "s"),
        ("H50", "H50 (25.5 ms)", TEAL, "D"),
        ("H100", "H100 (51.0 ms)", NAVY, "o"),
    ]:
        ys = [c_map[(f"rpf={r}|burst|p99_vs_H5", arm)][0] for r in rpfs]
        ax_c.plot(xs, ys, marker=mk, ms=4.1, lw=1.4, color=col, label=lbl)
    ax_c.annotate("W=23.6 ms < Qc(H50,H100):\nH100 plunges to 0.115×",
                  xy=(wc_map["250"], 0.115), xytext=(wc_map["250"] + 6.0, 0.24),
                  fontsize=6.1, color=NAVY, fontweight="bold",
                  arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.8),
                  bbox=dict(boxstyle="round,pad=0.2", fc="#f3f6f8", ec="#b4c2cc", lw=0.5))
    ax_c.set_xlim(6, 63)
    ax_c.set_ylim(0.05, 1.56)
    ax_c.set_xlabel("Wave CPU demand $W_{\\mathrm{burst}}$ per 200 ms frame (ms)")
    ax_c.set_ylabel("Burst p99 ratio vs. H5")
    ax_c.grid(alpha=0.22)
    ax_c.legend(frameon=False, loc="upper right", fontsize=5.8, ncol=2, handletextpad=0.25, columnspacing=0.45)
    ax_c.set_title("(c) Track W_ratio: $W_{\\mathrm{burst}}/Q_c$ scaling valley", loc="left")

    # Panel (d): H_sib multi-child shared-parent collapse (LEC-069 burst p99 ms)
    hm = r13["h_sib"]["LEC-069"]["stage_medians"]
    sib_groups = ["none", "cont_H5", "cont_H100"]
    sib_labels = ["No sibling\n(alone)", "Sibling cont_H5\n(5 ms compute)", "Sibling cont_H100\n(100 ms compute)"]
    x_pos = np.arange(len(sib_groups))
    bw = 0.25
    for idx, (apfx, lbl, col) in enumerate([("A5", "childA = 5 ms", VERMILION), ("A25", "childA = 25 ms", BLUE), ("A100", "childA = 100 ms", TEAL)]):
        vals = [hm[f"{apfx}_{sg}|burst"] for sg in sib_groups]
        ax_d.bar(x_pos + (idx - 1) * bw, vals, width=bw, color=col, alpha=0.88, label=lbl)
        for bx, v in zip(x_pos + (idx - 1) * bw, vals):
            if v > 300 or apfx == "A100":
                ax_d.text(bx, v + 18, f"{v:.0f}" if v >= 100 else f"{v:.1f}",
                          ha="center", va="bottom", fontsize=5.9, fontweight="bold", color=col)
    ax_d.text(2 - bw, 1088, "6.300× vs none", ha="center", fontsize=6.2, fontweight="bold", color=VERMILION)
    ax_d.set_xticks(x_pos)
    ax_d.set_xticklabels(sib_labels, fontsize=6.7)
    ax_d.set_ylim(0, 1185)
    ax_d.set_ylabel("childA burst p99 latency (ms)")
    ax_d.grid(axis="y", alpha=0.22)
    ax_d.legend(frameon=False, loc="upper left", fontsize=6.0)
    ax_d.set_title("(d) Track H_sib: shared parent exhaustion", loc="left")

    save_fig(fig, "fig_r12_r13_mechanisms")


# ---------------------------------------------------------------------------
# Figure 6: Control failures & offline bound (1x3: R11 C0, Eq.(lag) cliff, R12 C_fast aliasing vs replay)
# ---------------------------------------------------------------------------
def make_fig6() -> None:
    c0 = json.load((R11_DIR / "round11_c0_summary.json").open("r", encoding="utf-8"))
    lags = load_csv(R11_DIR / "round11_lag_summary.csv")
    d12 = json.loads((V14_DATA / "r12_derived.json").read_text(encoding="utf-8"))

    fig, (ax_a, ax_b, ax_c) = plt.subplots(
        1, 3, figsize=(7.65, 2.55), layout="constrained",
        gridspec_kw={"width_ratios": [1.05, 0.92, 1.05]},
    )

    # Panel (a): C0 5s window timeline
    wp_b = c0["window_profiles"]["burst"]
    wp_c = c0["window_profiles"]["closed_after_burst"]
    t_b = np.array([w["win_in_stage"] * 5.0 + 2.5 for w in wp_b])
    t_c = np.array([60.0 + w["win_in_stage"] * 5.0 + 2.5 for w in wp_c])
    ts = np.concatenate([t_b, t_c])
    h5_y = np.array([w["H5_med_q99_ms"] for w in wp_b] + [w["H5_med_q99_ms"] for w in wp_c])
    h100_y = np.array([w["H100_med_q99_ms"] for w in wp_b] + [w["H100_med_q99_ms"] for w in wp_c])
    apc_y = np.array([w["APC_med_q99_ms"] for w in wp_b] + [w["APC_med_q99_ms"] for w in wp_c])

    ax_a.axvspan(0, 10, color=VERMILION, alpha=0.09, label="10 s lag/overshoot")
    ax_a.axvspan(60, 70, color=VERMILION, alpha=0.09)
    ax_a.axvline(60, color="#233240", ls="--", lw=0.9)
    ax_a.plot(ts, h5_y, color=BLUE, ls=":", lw=1.25, label="Fixed H5")
    ax_a.plot(ts, h100_y, color=AMBER, ls="--", lw=1.25, label="Fixed H100")
    ax_a.plot(ts, apc_y, color=VERMILION, marker="o", ms=2.6, lw=1.55, label="APC (5 s)")
    ax_a.annotate("3.793× p99.9\novershoot", xy=(67.5, 51.98), xytext=(72.0, 68.5),
                  fontsize=5.9, color=VERMILION, fontweight="bold",
                  arrowprops=dict(arrowstyle="->", color=VERMILION, lw=0.65))
    ax_a.set_xlim(0, 120)
    ax_a.set_ylim(0, 92)
    ax_a.set_xticks([0, 30, 60, 90, 120])
    ax_a.set_xlabel("Two-stage time (s)")
    ax_a.set_ylabel("Median 5 s q99 (ms)")
    ax_a.grid(alpha=0.2)
    ax_a.legend(frameon=False, loc="lower left", fontsize=5.7, handlelength=1.2)
    ax_a.set_title("(a) C0 5 s hysteresis lag", loc="left")

    # Panel (b): Switching lag cliff
    lx = np.array([float(r["lag_s"]) for r in lags])
    ax_b.axhline(1.0, color="#233240", ls="--", lw=0.85)
    ax_b.plot(lx, [float(r["both"]) for r in lags], "o-", color=NAVY, lw=1.5, ms=3.8, label="Both")
    ax_b.plot(lx, [float(r["burst"]) for r in lags], "^--", color=VERMILION, lw=1.2, ms=3.4, label="Burst")
    ax_b.plot(lx, [float(r["closed"]) for r in lags], "s:", color=TEAL, lw=1.2, ms=3.4, label="Closed")
    r11_real = float(c0["official_comparison_from_part121"]["p99|both|APC"]["ratio_to_H5"])
    ax_b.scatter([10.0], [r11_real], color=AMBER, s=42, marker="*", zorder=6, label=f"C0 ({r11_real:.3f}×)")
    ax_b.scatter([0.8], [1.014], color=BLUE, s=26, marker="D", zorder=6, label="APC_400ms")
    ax_b.set_xlim(-1.0, 31.5)
    ax_b.set_ylim(0.25, 2.35)
    ax_b.set_xticks([0, 5, 10, 15, 30])
    ax_b.set_xlabel("Transition lag $L_{\\mathrm{lag}}$ (s)")
    ax_b.set_ylabel("p99 ratio vs. H5")
    ax_b.grid(alpha=0.2)
    ax_b.legend(frameon=False, loc="lower right", fontsize=5.6, ncol=2, handlelength=1.1, columnspacing=0.45)
    ax_b.set_title("(b) Quantile lag cliff", loc="left")

    # Panel (c): C_fast aliasing failure vs offline counterfactual replay
    traj = d12["c_fast"]["burst_window_traj_q99_ms"]
    replay_traj = d12["c_fast"]["counterfactual_replay"]["rate_2win_08s"]["burst_wl_traj_q99_ms"]
    t_win = np.arange(len(traj["H5"])) * 0.4 + 0.2
    ax_c.axvspan(0.0, 1.0, color=AMBER, alpha=0.14)
    ax_c.axhline(45.0, color=VERMILION, ls=":", lw=0.95)
    ax_c.text(16.0, 46.5, "Static q99<45 ms -> 93 resets", ha="center", va="bottom", fontsize=5.7, color=VERMILION, fontweight="bold")
    ax_c.plot(t_win, traj["H100"], color=TEAL, ls="--", lw=1.2, label="H100 (0.671×)")
    ax_c.plot(t_win, traj["H5"], color=SLATE, ls=":", lw=1.2, label="H5 (98.0 ms)")
    ax_c.plot(t_win, traj["APC_400ms"], color=VERMILION, lw=1.4, label="APC_400ms (1.151×)")
    ax_c.plot(t_win, replay_traj, color=NAVY, lw=1.45, ls="-.", label="Rate replay (0.696×)")
    ax_c.set_xlim(0.0, 30.0)
    ax_c.set_ylim(38, 150)
    ax_c.set_xlabel("Burst time (s; 400 ms windows)")
    ax_c.set_ylabel("Median window q99 (ms)")
    ax_c.grid(alpha=0.22)
    ax_c.legend(frameon=False, loc="upper right", fontsize=5.6, handlelength=1.2)
    ax_c.set_title("(c) C_fast aliasing vs. replay", loc="left")

    save_fig(fig, "fig_r11_r12_control_failure")


# ---------------------------------------------------------------------------
# Figure 7 (Hero Round 14): C_ablation Poisson/burst separation + C_live_10 dual-host replication (2x2)
# ---------------------------------------------------------------------------
def make_fig7_r14_live() -> None:
    r14 = json.loads((V14_DATA / "r14_derived.json").read_text(encoding="utf-8"))
    cab = r14["tracks"]["C_ablation"]["LEC-069"]
    c10_69 = r14["tracks"]["C_live_10"]["LEC-069"]
    c10_58 = r14["tracks"]["C_live_10"]["LEC-058"]

    fig, ((ax_a, ax_b), (ax_c, ax_d)) = plt.subplots(
        2, 2, figsize=(7.25, 5.05), layout="constrained",
        gridspec_kw={"width_ratios": [1.0, 1.08], "height_ratios": [1.0, 1.08]},
    )

    # Panel (a): C_ablation feature-isolated H100 occupancy across equal-rate 3000 rps Burst vs Poisson & Closed
    ct_ab = cab["ctrl_telemetry"]
    regimes = [("burst", "Burst\n(3,000 rps)"), ("poisson_3k", "Poisson\n(3,000 rps)"), ("closed", "Closed\n(~5.4k rps)")]
    ab_arms = [
        ("APC_rate_only", "Rate-only (RPS)", AMBER),
        ("APC_slot_only", "Slot-only (20 ms)", BLUE),
        ("APC_combined", "Combined", TEAL),
    ]
    xr = np.arange(len(regimes))
    bw = 0.24
    for i, (ak, lbl, col) in enumerate(ab_arms):
        vals = [ct_ab[f"{ak}|{m}"]["pct_H100"] for m, _ in regimes]
        pos = xr + (i - 1) * bw
        ax_a.bar(pos, vals, width=bw, color=col, alpha=0.88, label=lbl, zorder=3)
        for p, v in zip(pos, vals):
            if v > 5 or ak == "APC_combined":
                ax_a.text(p, v + 2.0, f"{v:.1f}%" if v in (0.6, 99.4, 99.7) else f"{v:.0f}%",
                          ha="center", va="bottom", fontsize=5.2, fontweight="bold", color=col)
    ax_a.annotate("Fails to separate\nequal-rate Poisson\n(holds 100% H100)",
                  xy=(1.0 - bw, 96), xytext=(1.12, 62),
                  ha="left", va="center", fontsize=5.8, color=AMBER, fontweight="bold",
                  bbox=dict(boxstyle="round,pad=0.18", fc="#fffaf0", ec=AMBER, lw=0.5),
                  arrowprops=dict(arrowstyle="->", color=AMBER, lw=0.7))
    ax_a.set_xticks(xr)
    ax_a.set_xticklabels([lbl for _, lbl in regimes], fontsize=6.9)
    ax_a.set_ylabel("Controller time spent in H100 (%)")
    ax_a.set_ylim(0, 120)
    ax_a.grid(axis="y", alpha=0.22)
    ax_a.legend(frameon=False, loc="upper right", fontsize=5.9)
    ax_a.set_title("(a) R14 C_ablation: 20 ms slot separation at 3k rps", loc="left")

    # Panel (b): C_ablation steady p99 ratios vs H5 (Burst, Poisson_3k, Closed, Joint3)
    cmap_ab = {(r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"])) for r in cab["contrasts"]}
    arm_rows_b = [
        ("H100 (static)", "H100", NAVY),
        ("APC_rate_only", "APC_rate_only", AMBER),
        ("APC_slot_only", "APC_slot_only", BLUE),
        ("APC_combined", "APC_combined", TEAL),
    ]
    ax_b.axvline(1.0, color="#233240", ls="--", lw=0.95)
    yb = np.arange(len(arm_rows_b))
    for i, (lbl, ak, col) in enumerate(arm_rows_b):
        pts_spec = [
            (-0.24, cmap_ab[("burst_poisson3k_closed|burst|steady_p99_vs_H5", ak)], "^", "Steady burst" if i == 0 else None, col),
            (-0.08, cmap_ab[("burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5", ak)], "D", "Steady Poisson 3k" if i == 0 else None, "#6b46c1"),
            (+0.08, cmap_ab[("burst_poisson3k_closed|joint3_steady|p99_vs_H5", ak)], "o", "Joint 3-regime steady" if i == 0 else None, col),
            (+0.24, cmap_ab[("burst_poisson3k_closed|closed|steady_p99_vs_H5", ak)], "s", "Steady closed" if i == 0 else None, SLATE),
        ]
        for off, (est, lo, hi), mk, mlbl, mcol in pts_spec:
            ax_b.errorbar(est, i + off, xerr=[[max(0, est - lo)], [max(0, hi - est)]],
                          fmt=mk, color=mcol, ms=3.9, lw=1.2, capsize=2.0, label=mlbl, zorder=4)
        j3 = cmap_ab[("burst_poisson3k_closed|joint3_steady|p99_vs_H5", ak)]
        pois_hi = cmap_ab[("burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5", ak)][2]
        cl_hi = cmap_ab[("burst_poisson3k_closed|closed|steady_p99_vs_H5", ak)][2]
        x_lbl = max(j3[2], pois_hi, cl_hi if ak != "H100" else 0.0) + 0.06
        ax_b.text(x_lbl, i, f"J3: {j3[0]:.3f}×", va="center", ha="left",
                  fontsize=6.1, fontweight="bold", color=col)
    ax_b.set_xscale("log")
    ax_b.minorticks_off()
    ax_b.set_xlim(0.45, 7.6)
    ax_b.set_xticks([0.5, 0.7, 1.0, 2.0, 5.0])
    ax_b.set_xticklabels(["0.5×", "0.7×", "1.0×", "2.0×", "5.0×"])
    ax_b.set_yticks(yb)
    ax_b.set_yticklabels([r[0] for r in arm_rows_b], fontsize=6.7)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Steady p99 ratio vs. H5 (LEC-069, n=6 blocks)")
    ax_b.grid(axis="x", alpha=0.22)
    ax_b.legend(frameon=False, loc="lower right", fontsize=5.8, handletextpad=0.25)
    ax_b.set_title("(b) R14 C_ablation steady p99 & joint-3 gain", loc="left")

    # Panel (c): R14 C_live_10 (n=10 blocks) independent replication on LEC-069 & LEC-058
    cm69 = {(r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"])) for r in c10_69["contrasts"]}
    cm58 = {(r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"])) for r in c10_58["contrasts"]}
    c_rows = [
        ("069 H100 (static)", cm69, "H100", SLATE),
        ("069 APC_rate_1w", cm69, "APC_rate_1w", NAVY),
        ("069 APC_rate_2w", cm69, "APC_rate_2w", TEAL),
        ("058 H100 (static)", cm58, "H100", SLATE),
        ("058 APC_rate_1w", cm58, "APC_rate_1w", BLUE),
        ("058 APC_rate_2w", cm58, "APC_rate_2w", VERMILION),
    ]
    ax_c.axvline(1.0, color="#233240", ls="--", lw=0.95)
    ax_c.axhline(2.5, color=LIGHT, lw=0.9)
    yc = np.arange(len(c_rows))
    for i, (lbl, cmap, ak, col) in enumerate(c_rows):
        items_row = [
            (-0.22, cmap[("periodic_200ms|burst|steady_p99_vs_H5", ak)], "^", "Burst steady" if i == 1 else None, col),
            (0.00, cmap[("periodic_200ms|both_steady|p99_vs_H5", ak)], "o", "Both steady" if i == 1 else None, col),
            (+0.22, cmap[("periodic_200ms|both_all|p99_vs_H5", ak)], "s", "Both whole-stage" if i == 1 else None, AMBER),
        ]
        for off, (est, lo, hi), mk, mlbl, mcol in items_row:
            ax_c.errorbar(est, i + off, xerr=[[max(0, est - lo)], [max(0, hi - est)]],
                          fmt=mk, color=mcol, ms=3.8, lw=1.2, capsize=2.0, label=mlbl, zorder=4)
        bs = cmap[("periodic_200ms|both_steady|p99_vs_H5", ak)]
        ba = cmap[("periodic_200ms|both_all|p99_vs_H5", ak)]
        if ak != "H100":
            ax_c.text(max(bs[2], ba[2]) + 0.05, i, f"st:{bs[0]:.3f} / all:{ba[0]:.3f}",
                      va="center", ha="left", fontsize=5.8, fontweight="bold", color=col)
        else:
            ax_c.text(ba[2] + 0.06, i, f"{ba[0]:.2f}× (closed>5×)", va="center", ha="left", fontsize=5.8, color=SLATE)
    ax_c.set_xscale("log")
    ax_c.minorticks_off()
    ax_c.set_xlim(0.50, 3.85)
    ax_c.set_xticks([0.5, 0.7, 1.0, 1.5, 2.0, 3.0])
    ax_c.set_xticklabels(["0.5×", "0.7×", "1.0×", "1.5×", "2.0×", "3.0×"])
    ax_c.set_yticks(yc)
    ax_c.set_yticklabels([r[0] for r in c_rows], fontsize=6.5)
    ax_c.invert_yaxis()
    ax_c.set_xlabel("Live p99 ratio vs. H5 (10 paired blocks per host)")
    ax_c.grid(axis="x", alpha=0.22)
    ax_c.legend(frameon=False, loc="lower right", fontsize=5.8)
    ax_c.set_title("(c) R14 C_live_10 dual-host replication (n=10)", loc="left")

    # Panel (d): Unfiltered per-block distributions (n=10 each host) for APC_rate_1w & APC_rate_2w
    be_groups = []
    for host_lbl, tr_obj, base_col in [("069", c10_69, NAVY), ("058", c10_58, VERMILION)]:
        be = tr_obj["block_effects"]
        for ak, m_mode, lbl in [
            ("APC_rate_1w", "burst", f"{host_lbl} 1w\nburst"),
            ("APC_rate_1w", "JOINT_ALL_MODES", f"{host_lbl} 1w\nboth"),
            ("APC_rate_2w", "JOINT_ALL_MODES", f"{host_lbl} 2w\nboth"),
        ]:
            vals_st = [float(r["ratio_steady_vs_H5"]) for r in be if r["arm"] == ak and r["mode"] == m_mode]
            vals_al = [float(r["ratio_all_vs_H5"]) for r in be if r["arm"] == ak and r["mode"] == m_mode]
            be_groups.append((lbl, vals_st, vals_al, base_col))

    xd = np.arange(len(be_groups))
    rng = np.random.default_rng(14)
    ax_d.axhline(1.0, color="#233240", ls="--", lw=0.95)
    for i, (lbl, vst, val, col) in enumerate(be_groups):
        jit = rng.uniform(-0.07, 0.07, size=len(vst))
        ax_d.scatter(i - 0.15 + jit, vst, color=col, s=15, alpha=0.75, label="Steady ratio" if i == 0 else None, zorder=4)
        ax_d.scatter(i + 0.15 + jit, val, color=AMBER, marker="^", s=15, alpha=0.75, label="Whole-stage ratio" if i == 0 else None, zorder=4)
        ax_d.plot([i - 0.25, i - 0.05], [np.median(vst), np.median(vst)], color=col, lw=2.0, zorder=5)
        ax_d.plot([i + 0.05, i + 0.25], [np.median(val), np.median(val)], color=AMBER, lw=2.0, zorder=5)
        k_st = sum(1 for x in vst if x < 1.0)
        k_al = sum(1 for x in val if x < 1.0)
        ax_d.text(i, 1.23, f"st:{k_st}/10\nall:{k_al}/10", ha="center", va="bottom", fontsize=5.2, fontweight="bold", color=col)
    ax_d.axvline(2.5, color=LIGHT, lw=0.9)
    ax_d.set_xticks(xd)
    ax_d.set_xticklabels([g[0] for g in be_groups], fontsize=6.1)
    ax_d.set_ylim(0.24, 1.42)
    ax_d.set_ylabel("Per-block p99 ratio vs. H5")
    ax_d.grid(axis="y", alpha=0.22)
    ax_d.legend(frameon=False, loc="lower left", ncol=2, fontsize=5.7, handletextpad=0.25, columnspacing=0.6)
    ax_d.set_title("(d) Unfiltered block ratios (<1 win counts / 10)", loc="left")

    save_fig(fig, "fig_r14_live_control")


# ---------------------------------------------------------------------------
# Graphical Abstract (compact & updated with R14 + 295.0M requests)
# ---------------------------------------------------------------------------
def make_graphical_abstract() -> None:
    fig, ax = plt.subplots(figsize=(8.8, 3.5), layout="constrained")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 42)
    ax.axis("off")

    from matplotlib.patches import FancyBboxPatch

    def box(x, y, w, h, fc, ec, title, body, title_col=NAVY):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.4",
                           facecolor=fc, edgecolor=ec, linewidth=1.2)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=8.8, fontweight="bold", color=title_col)
        ax.text(x + w / 2, y + h - 5.5, body, ha="center", va="top", fontsize=7.2, color="#1a2530", linespacing=1.32)

    ax.text(50, 40.5, "Hierarchical Linux cgroup v2 Quota Periods: Workload-Dependent Tail Inversion & Control Boundaries",
            ha="center", va="top", fontsize=10.0, fontweight="bold", color=NAVY)
    ax.text(50, 38.0, "Capacity invariant: min($\\rho_p, \\rho_c$) across Linux 6.1 CFS (aarch64/x86_64) & 6.12/6.18 EEVDF | 295.0M analyzed requests",
            ha="center", va="top", fontsize=7.7, color=SLATE)

    box(1.5, 4.0, 29.0, 31.0, "#f4f7f9", "#8ea2b0",
        "1. Period-Coupled Constraints",
        "Equal utilization, different $P_c$:\n5 ms vs. 25 ms vs. 50/100 ms\n\n"
        "• LTS burst ceiling (Prop. 3):\n  6.1 & 6.12 enforce burst ≤ $Q_c$\n  atomically ($Q+1$ returns EINVAL)\n  → 5 ms caps credit at 2.55 ms\n\n"
        "• Sub-period slicing (Prop. 2):\n  Impulses $W > Q_c$ fragment\n  across stalls (MAE = 2.52 ms)",
        NAVY)

    box(35.0, 4.0, 30.0, 31.0, "#fff8f6", "#d68a6c",
        "2. Workload Tail Inversion",
        "5 ms vs. 50/100 ms p99 flips:\n\n"
        "(+) Compute & saturated closed ($c \\geq 16$):\n    5 ms eliminates >35 ms stalls\n    and cuts closed p99 by 46–73%\n\n"
        "(–) Open bursts (Lua, SORT, HTTP):\n    5 ms degrades p99 +33–106%\n    Poisson stays neutral ($I = 1.439$)\n\n"
        "(!) Shared parent sibling (H_sib):\n    100 ms sibling inflates A5 6.30×",
        VERMILION)

    box(69.5, 4.0, 29.0, 31.0, "#f2faf8", "#5ea89b",
        "3. Live 400 ms / 20 ms Control",
        "20 ms slot sensing (400 ms ctrl):\n\n"
        "• Feature ablation (C_ablation, 3k):\n  Rate-only fails on Poisson (100%)\n  Slot occupancy isolates (0.6% H100)\n\n"
        "• Dual-host n=10 (LEC-069 & 058):\n  069: 0.897× whole / 0.870× steady\n  058: 0.914× whole / 0.886× steady\n\n"
        "Scope: pinned KVM single-core hosts\n(multi-core clusters future work)",
        TEAL)

    for x0, x1 in [(31.1, 34.4), (65.6, 68.9)]:
        ax.annotate("", xy=(x1, 19.5), xytext=(x0, 19.5),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.6,head_length=0.8", color=NAVY, lw=1.6))

    save_fig(fig, "graphical_abstract")


if __name__ == "__main__":
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    make_fig5()
    make_fig6()
    make_fig7_r14_live()
    make_graphical_abstract()
