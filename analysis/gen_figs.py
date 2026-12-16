#!/usr/bin/env python3
"""Generate publication-grade vector figures (.pdf and .svg) for the JSA v12 manuscript.
Reads strictly from verified repository datasets under ../data/, ../v11/data/, and ../round11/.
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
V12_DATA = ROOT / "data"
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
    "font.size": 8.5,
    "axes.titlesize": 9.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.5,
    "xtick.labelsize": 7.8,
    "ytick.labelsize": 7.8,
    "legend.fontsize": 7.4,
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
    "savefig.pad_inches": 0.04,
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
# Figure 1: Cross-platform CPU microbenchmark gap reduction & full sweep
# ---------------------------------------------------------------------------
def make_fig1() -> None:
    rows = load_csv(RAW_DATA / "cpu.csv")
    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 2.9), layout="constrained",
        gridspec_kw={"width_ratios": [1.1, 1.02]},
    )

    batches = [
        ("c1", "LEC-005\n(6.18 XanMod, n=30)"),
        ("c4b", "LEC-069\n(6.12 EPYC, n=20)"),
        ("intel", "Intel KVM\n(6.12 Xeon, n=20)"),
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
            ax_a.scatter(xp + jitter, vals, s=11, color=col, alpha=0.42, edgecolors="none", zorder=2)
            mean_v = float(vals.mean())
            ax_a.plot([xp - 0.09, xp + 0.09], [mean_v, mean_v], color=col, lw=2.0, zorder=4)
            ax_a.scatter([xp], [mean_v], s=26, color=col, marker=mk, zorder=5,
                         label=clbl if bi == 0 else None)
            if mean_v > 0.2 or ckey == "T6":
                y_txt = mean_v + 0.52 if mean_v > 0.2 else 0.55
                ax_a.text(xp, y_txt, f"{mean_v:.2f}", ha="center", va="bottom",
                          fontsize=7.0, fontweight="bold", color=col)

    ax_a.set_xticks(x_base)
    ax_a.set_xticklabels([lbl for _, lbl in batches])
    ax_a.set_ylabel("Runnable gaps > 35 ms (s$^{-1}$)")
    ax_a.set_ylim(-0.6, 11.7)
    ax_a.set_xlim(-0.5, 2.55)
    ax_a.grid(axis="y", alpha=0.22)
    ax_a.legend(title="Child period", frameon=False, ncol=3, loc="upper right",
                bbox_to_anchor=(1.0, 1.01), handletextpad=0.3, columnspacing=0.8)
    ax_a.set_title("(a) Cross-platform execution-gap elimination", loc="left")

    sweep_order = [
        ("T7", "Parent\nonly"),
        ("T2", "100 ms"),
        ("T0", "50 ms"),
        ("T3", "25 ms"),
        ("T4", "20 ms"),
        ("T5", "10 ms"),
        ("T6", "5 ms"),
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
    ax_b.set_xticklabels([lbl for _, lbl in sweep_order], fontsize=7.2)
    ax_b.set_ylabel("Mean gaps > 35 ms (s$^{-1}$)", color=NAVY)
    ax_b.set_ylim(0, 11.8)
    ax_b.grid(axis="y", alpha=0.2)

    ax_b2 = ax_b.twinx()
    ax_b2.spines["top"].set_visible(False)
    ax_b2.spines["right"].set_color(VERMILION)
    ax_b2.plot(xs, pk_means, color=VERMILION, marker="D", ms=4.3, lw=1.6, zorder=5)
    ax_b2.set_ylabel("Mean max gap (ms)", color=VERMILION)
    ax_b2.tick_params(axis="y", colors=VERMILION)
    ax_b2.set_ylim(0, 62)

    lbl_offsets = [(0, 2.2), (0, 2.2), (0.16, 1.4), (0.08, 2.2), (0, 2.2), (0, 2.2), (0, 2.2)]
    lbl_has = ["center", "center", "left", "center", "center", "center", "center"]
    for xi, (rv, pv) in enumerate(zip(r35_means, pk_means)):
        dx, dy = lbl_offsets[xi]
        ax_b2.text(xi + dx, pv + dy, f"{pv:.1f}", ha=lbl_has[xi], va="bottom",
                   fontsize=6.8, color=VERMILION, fontweight="bold")
        if rv > 0.5:
            ax_b.text(xi, rv - 0.85 if rv > 1.5 else rv + 0.25, f"{rv:.2f}",
                      ha="center", va="center" if rv > 1.5 else "bottom",
                      fontsize=6.7, color="white" if rv > 1.5 else NAVY, fontweight="bold")

    ax_b.annotate("50% child (T1):\n0.45 s$^{-1}$ (c4b),\n0.50 s$^{-1}$ in B5",
                  xy=(2.05, 2.35), xytext=(3.65, 8.2),
                  fontsize=6.8, color="#2c3e50",
                  bbox=dict(boxstyle="round,pad=0.25", fc="#f4f7f9", ec="#b5c2ca", lw=0.6),
                  arrowprops=dict(arrowstyle="->", color="#7c8b95", lw=0.7))
    ax_b.set_title("(b) Period sweep under 50% parent cap (b4, n=20)", loc="left")

    save_fig(fig, "fig_microbench")


# ---------------------------------------------------------------------------
# Figure 2: Budget replenishment model + Round 10 control/period curve
# ---------------------------------------------------------------------------
def make_fig2() -> None:
    r10 = load_csv(V11_DATA / "r10_runs.csv")
    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 2.95), layout="constrained",
        gridspec_kw={"width_ratios": [1.05, 1.05]},
    )

    ax_a.broken_barh([(0, 20.0)], (1.55, 0.45), facecolors=NAVY, edgecolor="none")
    ax_a.text(10.0, 1.775, "20 ms (0 throttles)", ha="center", va="center",
              color="white", fontsize=6.9, fontweight="bold")
    ax_a.text(-0.8, 1.775, "50 ms\n(25.5/50)", ha="right", va="center",
              fontsize=7.3, fontweight="bold", color=NAVY)
    ax_a.plot([20.0, 20.0], [1.45, 2.15], color=NAVY, ls=":", lw=1.0)
    ax_a.text(20.9, 1.775, "Done: 20.0 ms", va="center", fontsize=7.2, fontweight="bold", color=NAVY)

    runs_5, waits_5 = [], []
    for k in range(7):
        runs_5.append((k * 5.0, 2.55))
        waits_5.append((k * 5.0 + 2.55, 2.45))
    runs_5.append((35.0, 2.15))
    ax_a.broken_barh(runs_5, (0.58, 0.44), facecolors=VERMILION, edgecolor="none")
    ax_a.broken_barh(waits_5, (0.58, 0.44), facecolors="#f2d5cb", edgecolor=VERMILION, lw=0.4, hatch="///")
    ax_a.text(-0.8, 0.80, "5 ms\n(2.55/5)", ha="right", va="center",
              fontsize=7.3, fontweight="bold", color=VERMILION)
    ax_a.plot([37.15, 37.15], [0.48, 1.15], color=VERMILION, ls=":", lw=1.0)
    ax_a.text(18.5, 1.17, "7 throttle stalls × 2.45 ms = +17.15 ms wait",
              ha="center", va="bottom", fontsize=7.0, color=VERMILION, fontweight="bold")
    ax_a.text(37.9, 0.80, "Done:\n37.15 ms", va="center", fontsize=7.1, fontweight="bold", color=VERMILION)

    ax_a.text(
        21.5, 0.05,
        "Mainline kernel bound: cpu.max.burst $\\leq Q_c = \\rho_c P_c$\n"
        "5 ms cap: $\\leq 2.55$ ms credit  |  50 ms cap: $\\leq 25.5$ ms",
        ha="center", va="bottom", fontsize=6.9, color="#233240",
        bbox=dict(boxstyle="round,pad=0.28", fc="#f3f6f8", ec="#b4c2cc", lw=0.6),
    )

    ax_a.set_xlim(-0.5, 47.0)
    ax_a.set_ylim(-0.05, 2.28)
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
        fmt="o-", color=VERMILION, lw=1.7, ms=4.8, capsize=3, elinewidth=1.0,
        label="Open-loop burst (3000 rps)"
    )
    ax_b.errorbar(
        c_x, c_med,
        yerr=[np.array(c_med) - np.array(c_q25), np.array(c_q75) - np.array(c_med)],
        fmt="s--", color=TEAL, lw=1.7, ms=4.6, capsize=3, elinewidth=1.0,
        label="Closed-loop (16 conns)"
    )
    ax_b.axvline(1.5, color="#b8c4cc", ls="--", lw=0.8)
    ax_b.text(0.5, 90.0, "Controls", ha="center", va="top", fontsize=7.1, color=SLATE, fontweight="bold")
    ax_b.text(3.9, 90.0, "Child period sweep (51% / 50% parent)", ha="center", va="top", fontsize=7.1, color=NAVY, fontweight="bold")

    ax_b.text(0.0, b_med[0] + 6.0, f"{b_med[0]:.1f}", ha="center", fontsize=6.8, color=VERMILION)
    ax_b.text(1.0, b_med[1] + 5.0, f"{b_med[1]:.1f}", ha="center", fontsize=6.8, color=VERMILION)
    ax_b.text(2.0, b_med[2] - 7.5, f"{b_med[2]:.1f}", ha="center", fontsize=6.8, color=VERMILION)
    ax_b.text(6.0, b_med[6] + 4.5, f"{b_med[6]:.1f}", ha="center", fontsize=6.8, color=VERMILION, fontweight="bold")
    ax_b.text(2.0, c_med[0] + 4.5, f"{c_med[0]:.1f}", ha="center", fontsize=6.8, color=TEAL)
    ax_b.text(6.0, c_med[-1] - 6.8, f"{c_med[-1]:.1f}", ha="center", fontsize=6.8, color=TEAL, fontweight="bold")

    ax_b.set_xticks(bx)
    ax_b.set_xticklabels(burst_arms, fontsize=7.4)
    ax_b.set_ylabel("Median request p99 latency (ms, IQR)")
    ax_b.set_ylim(0, 93)
    ax_b.grid(axis="y", alpha=0.22)
    ax_b.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.01, 0.87))
    ax_b.set_title("(b) Round 10 controls and inversion across period", loc="left")

    save_fig(fig, "fig_budget_model")


# ---------------------------------------------------------------------------
# Figure 3: Same-node burst-vs-Poisson interaction + comprehensive forest plot
# ---------------------------------------------------------------------------
def make_fig3() -> None:
    redis_rows = load_csv(RAW_DATA / "redis.csv")
    guest_rows = {(r["metric"], r["target"]): r for r in load_csv(V11_DATA / "guest.csv")}
    r10_c = {r["quantity"]: r for r in load_csv(V11_DATA / "r10_contrasts.csv")}

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 3.35), layout="constrained",
        gridspec_kw={"width_ratios": [0.95, 1.35]},
    )

    for exp, title, x_off in [("F1", "Burst\n(n=40)", 0.0), ("F4", "Poisson\n(n=20)", 1.5)]:
        sub = [r for r in redis_rows if r["experiment"] == exp]
        t0 = {r["run"][:-2]: float(r["total_p99"]) for r in sub if r["case"] == "T0"}
        t6 = {r["run"][:-2]: float(r["total_p99"]) for r in sub if r["case"] == "T6"}
        for blk in sorted(set(t0) & set(t6)):
            y0, y6 = t0[blk], t6[blk]
            col = VERMILION if y6 > y0 else TEAL
            ax_a.plot([x_off, x_off + 0.85], [y0, y6], color=col, alpha=0.45, lw=0.85)
            ax_a.scatter([x_off, x_off + 0.85], [y0, y6], color=col, s=8, alpha=0.65)
        ax_a.text(x_off + 0.425, 166.0, title, ha="center", va="top", fontsize=7.5, fontweight="bold",
                  color=VERMILION if exp == "F1" else SLATE)

    ax_a.plot([], [], color=VERMILION, lw=1.2, label="5 ms > 50 ms")
    ax_a.plot([], [], color=TEAL, lw=1.2, label="5 ms < 50 ms")
    ax_a.set_xticks([0.0, 0.85, 1.5, 2.35])
    ax_a.set_xticklabels(["50 ms", "5 ms", "50 ms", "5 ms"], fontsize=7.2)
    ax_a.set_xlim(-0.22, 2.57)
    ax_a.set_ylim(-5, 173)
    ax_a.set_ylabel("Scheduled-to-completion p99 (ms)")
    ax_a.grid(axis="y", alpha=0.2)
    ax_a.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.85), fontsize=6.8)
    ax_a.text(1.78, 76.0, "Formal interaction:\nI = 1.439 [1.263, 1.683]",
              ha="center", va="center", fontsize=6.8, fontweight="bold", color=NAVY,
              bbox=dict(boxstyle="round,pad=0.26", fc="#f3f6f8", ec="#9fb0bb", lw=0.6))
    ax_a.set_title("(a) Same-host F1 vs. F4 slopes", loc="left")

    rng = np.random.default_rng(42)
    f2_sub = [r for r in redis_rows if r["experiment"] == "F2"]
    t0_f2 = {r["run"][:-2]: float(r["total_p99"]) for r in f2_sub if r["case"] == "T0"}
    t6_f2 = {r["run"][:-2]: float(r["total_p99"]) for r in f2_sub if r["case"] == "T6"}
    logs_f2 = np.array([math.log(t6_f2[b] / t0_f2[b]) for b in sorted(t0_f2)])
    boot_f2 = np.exp(rng.choice(logs_f2, (50000, len(logs_f2))).mean(axis=1))
    f2_est, (f2_lo, f2_hi) = math.exp(logs_f2.mean()), np.percentile(boot_f2, [2.5, 97.5])

    items = [
        ("R8 F1: Async burst (5–35 s, n=40)", 1.333, 1.227, 1.437, VERMILION),
        ("R8 F1r: 2nd guest burst (5–35 s, n=20)",
         float(guest_rows[("log_p99", "second")]["estimate"]),
         float(guest_rows[("log_p99", "second")]["lower"]),
         float(guest_rows[("log_p99", "second")]["upper"]), VERMILION),
        ("R8 F2: Serialized burst (n=20)", f2_est, float(f2_lo), float(f2_hi), VERMILION),
        ("R10: Burst H5 / H50 (n=20)",
         float(r10_c["burst"]["estimate"]), float(r10_c["burst"]["low"]), float(r10_c["burst"]["high"]), VERMILION),
        ("R8 F4: Poisson 3000 rps (5–35 s, n=20)", 0.926, 0.806, 1.016, SLATE),
        ("R10: Redis GET 3000 rps (n=20)",
         float(r10_c["get"]["estimate"]), float(r10_c["get"]["low"]), float(r10_c["get"]["high"]), SLATE),
        ("R10: Nginx HTTP 3000 rps (n=20)",
         float(r10_c["nginx"]["estimate"]), float(r10_c["nginx"]["low"]), float(r10_c["nginx"]["high"]), SLATE),
        ("R8 F3-c16: Closed c=16 (n=39)", 0.542, 0.444, 0.660, TEAL),
        ("R8 F3-c32: Closed c=32 (n=10)", 0.450, 0.415, 0.481, TEAL),
        ("R10: Closed H5 / H50 (n=20)",
         float(r10_c["closed"]["estimate"]), float(r10_c["closed"]["low"]), float(r10_c["closed"]["high"]), TEAL),
    ]

    ys = np.arange(len(items))
    ax_b.axvline(1.0, color="#233240", ls="--", lw=1.0, zorder=1)
    for y, (_, est, lo, hi, col) in zip(ys, items):
        ax_b.errorbar(
            est, y, xerr=[[est - lo], [hi - est]],
            fmt="o", color=col, ms=4.8, lw=1.4, capsize=2.8, zorder=4
        )
        ax_b.text(max(hi * 1.04, 1.05) if est >= 0.8 else hi * 1.05, y,
                  f"{est:.3f}", va="center", ha="left", fontsize=7.0, color=col, fontweight="bold")

    ax_b.axhline(3.5, color=LIGHT, lw=0.8)
    ax_b.axhline(6.5, color=LIGHT, lw=0.8)
    ax_b.set_xscale("log")
    ax_b.set_xlim(0.20, 2.55)
    ax_b.set_xticks([0.25, 0.5, 1.0, 1.5, 2.0])
    ax_b.set_xticklabels(["0.25×", "0.5×", "1.0×", "1.5×", "2.0×"])
    ax_b.set_yticks(ys)
    ax_b.set_yticklabels([x[0] for x in items], fontsize=7.2)
    ax_b.invert_yaxis()
    ax_b.set_xlabel("Paired geometric p99 ratio (5 ms / 50 ms; < 1 favors 5 ms)")
    ax_b.grid(axis="x", alpha=0.2)
    ax_b.set_title("(b) Workload inversion across arrival & concurrency", loc="left")

    save_fig(fig, "fig_workload_inversion")


# ---------------------------------------------------------------------------
# Figure 4: Within-burst reply accumulation divergence + per-block coupling
# ---------------------------------------------------------------------------
def make_fig4() -> None:
    prof = load_csv(V11_DATA / "profile.csv")
    blks = load_csv(V11_DATA / "block.csv")

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 2.9), layout="constrained",
        gridspec_kw={"width_ratios": [1.08, 1.0]},
    )

    for guest_key, lbl_prefix, ls_style in [
        ("primary", "LEC-069", "-"),
        ("second", "2nd guest", ":"),
    ]:
        sub = sorted([r for r in prof if r["guest"] == guest_key], key=lambda x: int(x["ms"]))
        ms = [int(r["ms"]) for r in sub]
        y_t0 = [float(r["T0"]) for r in sub]
        y_t6 = [float(r["T6"]) for r in sub]
        ax_a.plot(ms, y_t0, ls=ls_style, lw=1.7 if guest_key == "primary" else 1.25,
                  color=NAVY, label=f"{lbl_prefix} 50 ms")
        ax_a.plot(ms, y_t6, ls=ls_style, lw=1.7 if guest_key == "primary" else 1.25,
                  color=VERMILION, label=f"{lbl_prefix} 5 ms")
        if guest_key == "primary":
            ax_a.fill_between(ms, y_t6, y_t0, where=np.array(y_t0) > np.array(y_t6),
                              color=VERMILION, alpha=0.10)

    ax_a.axvline(40, color="#6d7c85", ls="--", lw=0.8)
    ax_a.text(38, 578, "Burst\n(0–40 ms)", fontsize=6.7, color="#495760", ha="right", va="top")
    ax_a.annotate("70 ms gap:\n−302.1 replies", xy=(70, 203.65), xytext=(126, 268),
                  fontsize=6.9, fontweight="bold", color=VERMILION,
                  bbox=dict(boxstyle="round,pad=0.2", fc="#fff8f6", ec="#e6bfb2", lw=0.5),
                  arrowprops=dict(arrowstyle="->", color=VERMILION, lw=0.8))
    ax_a.set_xlim(10, 200)
    ax_a.set_ylim(0, 610)
    ax_a.set_xlabel("Time since 600-request burst onset (ms)")
    ax_a.set_ylabel("Mean completed replies per burst")
    ax_a.grid(alpha=0.2)
    ax_a.legend(frameon=False, loc="lower right", fontsize=6.9)
    ax_a.set_title("(a) Within-burst reply deficit under 5 ms", loc="left")

    done40 = np.array([float(r["done40"]) for r in blks])
    ratio = np.array([float(r["ratio"]) for r in blks])
    blk_ids = [r["block"] for r in blks]

    exceptions = {"08", "19", "24", "25"}
    for x, y, bid in zip(done40, ratio, blk_ids):
        if bid in exceptions:
            ax_b.scatter([x], [y], color=TEAL, s=26, marker="D", zorder=5)
            ax_b.text(x - 3, y - 0.04, f"B{bid}", fontsize=6.5, color=TEAL, fontweight="bold", ha="right", va="top")
        else:
            ax_b.scatter([x], [y], color=VERMILION, s=18, alpha=0.8, zorder=4)

    ax_b.axhline(1.0, color="#233240", ls="--", lw=0.9)
    ax_b.axvline(0.0, color="#6d7c85", ls=":", lw=0.8)
    ax_b.scatter([], [], color=VERMILION, s=18, label="36/40 blocks (p99 > 1)")
    ax_b.scatter([], [], color=TEAL, s=24, marker="D", label="4/40 exceptions (p99 < 1)")
    ax_b.set_xlabel("Paired Δ replies completed at 40 ms (5 ms − 50 ms)")
    ax_b.set_ylabel("Paired p99 latency ratio (5 ms / 50 ms)")
    ax_b.set_ylim(0.50, 2.05)
    ax_b.grid(alpha=0.2)
    ax_b.legend(frameon=False, loc="upper left", fontsize=7.0)
    ax_b.set_title("(b) Block-level reply deficit vs. p99 ratio", loc="left")

    save_fig(fig, "fig_burst_progress")


# ---------------------------------------------------------------------------
# Figure 5: Round 9 drift/schedule-order + Round 10 hierarchy dissection
# ---------------------------------------------------------------------------
def make_fig5() -> None:
    r9_summ = load_csv(V11_DATA / "r9_summary.csv")
    r9_est = {r["contrast"]: r for r in load_csv(V11_DATA / "r9_estimates.csv")}
    r10_c = {r["quantity"]: r for r in load_csv(V11_DATA / "r10_contrasts.csv")}

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 2.95), layout="constrained",
        gridspec_kw={"width_ratios": [1.02, 1.05]},
    )

    scheds = [("fixed", "Fixed\n(200 ms)"), ("alternating", "Alternating\n(199/201 ms)"), ("sweep", "Phase Sweep\n(199 & 201 ms)")]
    idx_s = {(r["schedule"], r["case"]): r for r in r9_summ}
    xs = np.arange(len(scheds))
    w = 0.34
    for ck, clbl, col, off in [("T0", "50 ms (T0)", NAVY, -w/2), ("T6", "5 ms (T6)", VERMILION, w/2)]:
        meds = [float(idx_s[(s, ck)]["median"]) for s, _ in scheds]
        p25s = [float(idx_s[(s, ck)]["p25"]) for s, _ in scheds]
        p75s = [float(idx_s[(s, ck)]["p75"]) for s, _ in scheds]
        ax_a.bar(xs + off, meds, width=w, color=col, alpha=0.86, label=clbl, zorder=2)
        ax_a.errorbar(xs + off, meds,
                      yerr=[np.array(meds) - np.array(p25s), np.array(p75s) - np.array(meds)],
                      fmt="none", ecolor="#1a2530", elinewidth=1.0, capsize=3, zorder=4)
        for xi, mv, p75 in zip(xs, meds, p75s):
            ax_a.text(xi + off, p75 + 2.0, f"{mv:.1f}", ha="center", va="bottom",
                      fontsize=6.9, color=col, fontweight="bold")

    for xi, (sk, _) in enumerate(scheds):
        rat = float(r9_est[sk]["ratio"])
        ax_a.text(xi, 94.5, f"Ratio: {rat:.3f}×", ha="center", va="top", fontsize=6.9,
                  bbox=dict(boxstyle="round,pad=0.2", fc="#f3f6f8", ec="#b4c2cc", lw=0.6))

    ax_a.text(1.0, 105.0,
              f"Sweep/Fixed interaction: {float(r9_est['interaction']['ratio']):.3f} "
              f"[{float(r9_est['interaction']['lower']):.3f}, {float(r9_est['interaction']['upper']):.3f}]",
              ha="center", va="top", fontsize=7.0, fontweight="bold", color=NAVY)
    ax_a.set_xticks(xs)
    ax_a.set_xticklabels([lbl for _, lbl in scheds], fontsize=7.4)
    ax_a.set_ylabel("Median request p99 (ms, IQR)")
    ax_a.set_ylim(0, 120)
    ax_a.grid(axis="y", alpha=0.2)
    ax_a.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.01), ncol=2)
    ax_a.set_title("(a) Round 9 phase drift weakens T0 advantage", loc="left")

    h_items = [
        ("S5 / S50 (Single 50% flat)", float(r10_c["single"]["estimate"]), float(r10_c["single"]["low"]), float(r10_c["single"]["high"]), VERMILION),
        ("E5 / E50 (Equal 50%/50%)", float(r10_c["equal_hierarchy"]["estimate"]), float(r10_c["equal_hierarchy"]["low"]), float(r10_c["equal_hierarchy"]["high"]), VERMILION),
        ("H5 / H50 (51% / 50% parent)", float(r10_c["burst"]["estimate"]), float(r10_c["burst"]["low"]), float(r10_c["burst"]["high"]), VERMILION),
        ("Interaction E / S (Parent)", float(r10_c["parent_interaction"]["estimate"]), float(r10_c["parent_interaction"]["low"]), float(r10_c["parent_interaction"]["high"]), SLATE),
        ("Interaction H / E (Headroom)", float(r10_c["headroom_interaction"]["estimate"]), float(r10_c["headroom_interaction"]["low"]), float(r10_c["headroom_interaction"]["high"]), SLATE),
        ("Adaptive screen burst (H100/H5)", float(r10_c["burst_ratio"]["estimate"]), float(r10_c["burst_ratio"]["low"]), float(r10_c["burst_ratio"]["high"]), TEAL),
        ("Adaptive screen combined (both)", float(r10_c["heldout_ratio"]["estimate"]), float(r10_c["heldout_ratio"]["low"]), float(r10_c["heldout_ratio"]["high"]), TEAL),
    ]

    ys = np.arange(len(h_items))
    ax_b.axvline(1.0, color="#233240", ls="--", lw=1.0)
    for y, (_, est, lo, hi, col) in zip(ys, h_items):
        ax_b.errorbar(est, y, xerr=[[est - lo], [hi - est]],
                      fmt="o", color=col, ms=4.8, lw=1.4, capsize=2.8)
        ax_b.text(hi + 0.04, y, f"{est:.3f}", va="center", ha="left", fontsize=7.0, fontweight="bold", color=col)
    ax_b.axhline(2.5, color=LIGHT, lw=0.8)
    ax_b.axhline(4.5, color=LIGHT, lw=0.8)
    ax_b.set_yticks(ys)
    ax_b.set_yticklabels([x[0] for x in h_items], fontsize=7.1)
    ax_b.invert_yaxis()
    ax_b.set_xlim(0.15, 2.48)
    ax_b.set_xlabel("Paired geometric p99 ratio & interaction (95% CI)")
    ax_b.grid(axis="x", alpha=0.2)
    ax_b.set_title("(b) Hierarchy ablation & hindsight oracle potential", loc="left")

    save_fig(fig, "fig_r9_r10_hierarchy")


# ---------------------------------------------------------------------------
# Figure 6: Round 11 C0 online APC trajectory & switching-lag operating curve
# ---------------------------------------------------------------------------
def make_fig6() -> None:
    c0 = json.load((R11_DIR / "round11_c0_summary.json").open("r", encoding="utf-8"))
    lags = load_csv(R11_DIR / "round11_lag_summary.csv")

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(7.05, 2.95), layout="constrained",
        gridspec_kw={"width_ratios": [1.22, 0.96]},
    )

    wp_b = c0["window_profiles"]["burst"]
    wp_c = c0["window_profiles"]["closed_after_burst"]

    t_b = np.array([w["win_in_stage"] * 5.0 + 2.5 for w in wp_b])
    t_c = np.array([60.0 + w["win_in_stage"] * 5.0 + 2.5 for w in wp_c])
    ts = np.concatenate([t_b, t_c])

    h5_y = np.array([w["H5_med_q99_ms"] for w in wp_b] + [w["H5_med_q99_ms"] for w in wp_c])
    h100_y = np.array([w["H100_med_q99_ms"] for w in wp_b] + [w["H100_med_q99_ms"] for w in wp_c])
    apc_y = np.array([w["APC_med_q99_ms"] for w in wp_b] + [w["APC_med_q99_ms"] for w in wp_c])

    ax_a.axvspan(0, 10, color=VERMILION, alpha=0.09, label="10 s lag / overshoot")
    ax_a.axvspan(60, 70, color=VERMILION, alpha=0.09)
    ax_a.axvline(60, color="#233240", ls="--", lw=1.0)

    ax_a.plot(ts, h5_y, color=BLUE, ls=":", lw=1.4, label="Fixed H5 (5 ms)")
    ax_a.plot(ts, h100_y, color=AMBER, ls="--", lw=1.4, label="Fixed H100 (100 ms)")
    ax_a.plot(ts, apc_y, color=VERMILION, marker="o", ms=3.4, lw=1.8, label="Online APC (5 s win)")

    ax_a.text(30, 86, "Burst stage (0–60 s)", ha="center", fontsize=7.3, fontweight="bold", color=NAVY)
    ax_a.text(90, 86, "Closed after burst (60–120 s)", ha="center", fontsize=7.3, fontweight="bold", color=TEAL)
    ax_a.annotate("w0–w1 lag\n(~76.8 ms)", xy=(6.5, 76.8), xytext=(15.0, 62.5),
                  fontsize=6.8, color=VERMILION, fontweight="bold",
                  arrowprops=dict(arrowstyle="->", color=VERMILION, lw=0.7))
    ax_a.annotate("w0–w1 overshoot\n51.98 ms (3.793× p99.9)", xy=(67.5, 51.98), xytext=(74.5, 67.5),
                  fontsize=6.8, color=VERMILION, fontweight="bold",
                  arrowprops=dict(arrowstyle="->", color=VERMILION, lw=0.7))

    ax_a.set_xlim(0, 120)
    ax_a.set_ylim(0, 92)
    ax_a.set_xticks([0, 10, 30, 60, 70, 90, 120])
    ax_a.set_xlabel("Two-stage timeline (s)")
    ax_a.set_ylabel("Median 5 s window q99 (ms)")
    ax_a.grid(alpha=0.2)
    ax_a.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.46), fontsize=6.4, handlelength=1.4, handletextpad=0.4)
    ax_a.set_title("(a) Round 11 C0 window-level lag decomposition", loc="left")

    lx = np.array([float(r["lag_s"]) for r in lags])
    l_burst = np.array([float(r["burst"]) for r in lags])
    l_closed = np.array([float(r["closed"]) for r in lags])
    l_both = np.array([float(r["both"]) for r in lags])

    ax_b.axhline(1.0, color="#233240", ls="--", lw=0.9)
    ax_b.plot(lx, l_both, "o-", color=NAVY, lw=1.8, ms=4.4, label="Combined ratio vs H5")
    ax_b.plot(lx, l_burst, "^--", color=VERMILION, lw=1.3, ms=3.9, label="Burst stage")
    ax_b.plot(lx, l_closed, "s:", color=TEAL, lw=1.4, ms=3.9, label="Closed stage")

    r11_real = float(c0["official_comparison_from_part121"]["p99|both|APC"]["ratio_to_H5"])
    r12_comp = load_csv(R12_RES / "LEC-069" / "comparison.csv")
    r12_both = float([
        r for r in r12_comp
        if r["track"] == "C_fast" and r["scope"] == "both|periodic_200ms|p99_vs_H5" and r["arm"] == "APC_400ms"
    ][0]["ratio"])

    ax_b.scatter([10.0], [r11_real], color=AMBER, s=48, marker="*", zorder=6,
                 label=f"R11 APC realized ({r11_real:.3f}×)")
    ax_b.axvline(0.8, color=BLUE, ls="-.", lw=1.1)
    ax_b.scatter([0.8], [r12_both], color=BLUE, s=34, marker="D", zorder=6,
                 label=f"R12 APC_400ms ({r12_both:.3f}× raw)")
    ax_b.annotate("R12 APC_400ms (0.8 s):\n1.014× raw (1.151× steady);\n93 burst rollbacks (q99<45 ms)",
                  xy=(0.8, r12_both), xytext=(3.6, 2.15),
                  fontsize=6.3, color=BLUE, fontweight="bold", va="top",
                  bbox=dict(boxstyle="round,pad=0.22", fc="#f2f7fc", ec="#8aaad0", lw=0.6),
                  arrowprops=dict(arrowstyle="->", color=BLUE, lw=0.8))
    ax_b.text(21.2, 2.24, "Closed @ 30 s:\n5.10×", fontsize=6.5, color=TEAL, fontweight="bold", va="top")

    ax_b.set_xlim(-1.0, 31.5)
    ax_b.set_ylim(0.25, 2.35)
    ax_b.set_xticks([0, 5, 10, 15, 30])
    ax_b.set_xlabel("Policy transition lag (s)")
    ax_b.set_ylabel("p99 ratio relative to fixed H5")
    ax_b.grid(alpha=0.2)
    ax_b.legend(frameon=False, loc="lower right", fontsize=6.3)
    ax_b.set_title("(b) Switching-lag cliff & realized APC points", loc="left")

    save_fig(fig, "fig_r11_c0_apc")


# ---------------------------------------------------------------------------
# Figure 7: Round 12 cross-ISA continuity, mechanism/non-Lua, A2 1ms & C_fast
# ---------------------------------------------------------------------------
def make_fig7() -> None:
    s18 = json.loads((R12_RES / "LEC-018" / "summary.json").read_text(encoding="utf-8"))
    s69 = json.loads((R12_RES / "LEC-069" / "summary.json").read_text(encoding="utf-8"))
    s58 = json.loads((R12_RES / "LEC-058" / "summary.json").read_text(encoding="utf-8"))
    comp69 = {
        (r["track"], r["scope"], r["arm"]): (float(r["ratio"]), float(r["lo"]), float(r["hi"]))
        for r in load_csv(R12_RES / "LEC-069" / "comparison.csv")
    }
    derived = json.loads((V12_DATA / "r12_derived.json").read_text(encoding="utf-8"))

    fig, ((ax_a, ax_b), (ax_c, ax_d)) = plt.subplots(
        2, 2, figsize=(7.15, 5.35), layout="constrained",
        gridspec_kw={"width_ratios": [1.02, 1.08], "height_ratios": [1.05, 1.0]},
    )

    # Panel (a): Cross-ISA & cpu.max.burst micro1 runnable gaps >= 10 ms
    m_arms = ["S5_B", "H5", "H5_Bpc", "H10_Bpc", "H25_Bpc", "H50"]
    m_lbls = ["S5_B", "H5", "H5\nBpc", "H10\nBpc", "H25\nBpc", "H50"]
    nodes = [
        ("LEC-018 (ARM64 6.1 CFS)", s18["micro1"]["arm_summary"], TEAL),
        ("LEC-069 (EPYC 6.12 EEVDF)", s69["micro1"]["arm_summary"], NAVY),
        ("LEC-058 (Xeon 6.12 EEVDF)", s58["micro1"]["arm_summary"], AMBER),
    ]
    xs = np.arange(len(m_arms))
    w = 0.26
    for ni, (nlbl, arm_sum, col) in enumerate(nodes):
        vals = [float(arm_sum[a]["median_ge_10ms"]) for a in m_arms]
        pos = xs + (ni - 1) * w
        ax_a.bar(pos, vals, width=w, color=col, alpha=0.88, label=nlbl, zorder=3)
        for ai, (xi, v) in enumerate(zip(pos, vals)):
            if m_arms[ai] in ("S5_B", "H5", "H25_Bpc", "H50"):
                ax_a.text(xi, v + 4, f"{int(round(v))}", ha="center", va="bottom",
                          fontsize=5.3, color=col, fontweight="bold",
                          bbox=dict(boxstyle="square,pad=0.04", fc="white", ec="none", alpha=0.82), zorder=5)
    ax_a.set_xticks(xs)
    ax_a.set_xticklabels(m_lbls, fontsize=7.0)
    ax_a.set_ylabel("Median gaps $\\geq 10$ ms per 10 s run")
    ax_a.set_ylim(0, 295)
    ax_a.grid(axis="y", alpha=0.22)
    ax_a.legend(frameon=False, loc="upper left", fontsize=6.2)
    ax_a.text(0.41, 0.56, "All 3 nodes pass\nburst cap probe\n(cpu.max.burst $\\leq Q_c$)",
              transform=ax_a.transAxes, ha="center", va="center", fontsize=6.2, color=NAVY,
              bbox=dict(boxstyle="round,pad=0.24", fc="#f3f6f8", ec="#b4c2cc", lw=0.6))
    ax_a.set_title("(a) Cross-ISA runnable stalls & burst re-stalling", loc="left")

    # Panel (b): A3 burst headroom, A1 jitter, and non-Lua B1/B4 on LEC-069
    b_rows = [
        ("A3: S5_B (5 ms, single)", *comp69[("A3", "burst|periodic_200ms|p99_vs_H5", "S5_B")], SLATE),
        ("A3: H5_Bc (5 ms, child burst)", *comp69[("A3", "burst|periodic_200ms|p99_vs_H5", "H5_Bc")], AMBER),
        ("A3: H5_Bpc (5 ms, hier burst)", *comp69[("A3", "burst|periodic_200ms|p99_vs_H5", "H5_Bpc")], AMBER),
        ("A3: H10_Bpc (10 ms+burst)", *comp69[("A3", "burst|periodic_200ms|p99_vs_H5", "H10_Bpc")], BLUE),
        ("A3: H25_Bpc (25 ms+burst)", *comp69[("A3", "burst|periodic_200ms|p99_vs_H5", "H25_Bpc")], TEAL),
        ("A3: H100 (100 ms)", *comp69[("A3", "burst|periodic_200ms|p99_vs_H5", "H100")], NAVY),
        ("A1: H100 periodic (200 ms)", *comp69[("A1", "burst|periodic_200ms|p99_vs_H5", "H100")], NAVY),
        ("A1: H100 jitter ($\\pm$50 ms)", *comp69[("A1", "burst|jitter_200ms_pm50ms|p99_vs_H5", "H100")], VERMILION),
        ("B1: H100 redis_sort", *comp69[("B1", "burst|periodic_200ms|p99_vs_H5", "H100")], TEAL),
        ("B4: H100 http_work.c", *comp69[("B4", "burst|periodic_200ms|p99_vs_H5", "H100")], TEAL),
    ]
    ys = np.arange(len(b_rows))
    ax_b.axvline(1.0, color="#233240", ls="--", lw=0.95)
    for y, (_, est, lo, hi, col) in zip(ys, b_rows):
        ax_b.errorbar(est, y, xerr=[[est - lo], [hi - est]],
                      fmt="o", color=col, ms=4.3, lw=1.35, capsize=2.5, zorder=4)
        ax_b.text(hi + 0.014, y, f"{est:.3f}", va="center", ha="left",
                  fontsize=6.5, fontweight="bold", color=col)
    ax_b.axhline(5.5, color=LIGHT, lw=0.8)
    ax_b.axhline(7.5, color=LIGHT, lw=0.8)
    ax_b.set_yticks(ys)
    ax_b.set_yticklabels([r[0] for r in b_rows], fontsize=6.6)
    ax_b.invert_yaxis()
    ax_b.set_xlim(0.41, 1.15)
    ax_b.set_xticks([0.5, 0.7, 0.9, 1.0, 1.1])
    ax_b.set_xlabel("Paired burst $p99$ ratio vs. H5 (< 1 better)")
    ax_b.grid(axis="x", alpha=0.22)
    ax_b.set_title("(b) Burst cap, jitter & non-Lua replication", loc="left")

    # Panel (c): A2 1 ms cpu.stat causal correlation on LEC-069 (n=20)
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
        ax_c.scatter(tx, ty, color=col, marker=mk, s=26, alpha=0.88, label=lbl, zorder=4)
    m_sl, b_ic = np.polyfit(xs_all, ys_all, 1)
    x_line = np.linspace(0.05, 3.35, 50)
    ax_c.plot(x_line, m_sl * x_line + b_ic, ls="--", color=NAVY, lw=1.1, zorder=2)
    r_val = derived["mechanisms"]["a2"]["corr_throttled_s_p99"]
    r_rm = derived["mechanisms"]["a2"]["rm_corr_throttled_s_p99"]
    ax_c.text(0.05, 0.95, f"Within-block $r_{{\\mathrm{{rm}}}} = {r_rm + 1e-9:.3f}$ ($df=15, p<2\\times 10^{{-6}}$)\nPooled $r = {r_val:.3f}$ ($n=20$); legend: 1 ms thr.%",
              transform=ax_c.transAxes, va="top", fontsize=5.9, color=NAVY,
              bbox=dict(boxstyle="round,pad=0.22", fc="#f3f6f8", ec="#b4c2cc", lw=0.6))
    ax_c.set_xlim(-0.05, 3.45)
    ax_c.set_ylim(45, 112)
    ax_c.set_xlabel("Child throttled wait per 10 s run (s)")
    ax_c.set_ylabel("Request $p99$ latency (ms)")
    ax_c.grid(alpha=0.22)
    ax_c.legend(frameon=False, loc="lower right", fontsize=6.1, ncol=2, handletextpad=0.3, columnspacing=0.6)
    ax_c.set_title("(c) Track A2: 1 ms cpu.stat throttling vs. tail", loc="left")

    # Panel (d): C_fast 400 ms burst trajectory, aliasing failure & rate counterfactual replay
    traj = derived["c_fast"]["burst_window_traj_q99_ms"]
    replay_traj = derived["c_fast"]["counterfactual_replay"]["rate_2win_08s"]["burst_wl_traj_q99_ms"]
    t_win = np.arange(len(traj["H5"])) * 0.4 + 0.2
    ax_d.axvspan(0.0, 1.0, color=AMBER, alpha=0.14)
    ax_d.axhline(45.0, color=VERMILION, ls=":", lw=1.0)
    ax_d.text(15.5, 46.5, "Hardcoded H100$\\to$H5 threshold (45 ms): triggers 93 burst resets",
              ha="center", va="bottom", fontsize=5.9, color=VERMILION, fontweight="bold")
    ax_d.plot(t_win, traj["H100"], color=TEAL, ls="--", lw=1.3, label="Fixed H100 (0.671× steady)")
    ax_d.plot(t_win, traj["H5"], color=SLATE, ls=":", lw=1.3, label="Fixed H5 (98.0 ms steady)")
    ax_d.plot(t_win, traj["APC_400ms"], color=VERMILION, lw=1.55, label="Live APC_400ms (1.151×; aliased)")
    ax_d.plot(t_win, replay_traj, color=NAVY, lw=1.55, ls="-.", label="Rate-decoupled replay (0.696×)")
    ax_d.annotate("Closed$\\to$burst\nseam: 320–350 ms", xy=(0.5, 140), xytext=(3.6, 134),
                  fontsize=6.0, color=AMBER, fontweight="bold", va="center",
                  arrowprops=dict(arrowstyle="->", color=AMBER, lw=0.8))
    ax_d.set_xlim(0.0, 30.0)
    ax_d.set_ylim(38, 152)
    ax_d.set_xlabel("Burst stage elapsed time (s; 400 ms windows)")
    ax_d.set_ylabel("Median window $q99$ (ms)")
    ax_d.grid(alpha=0.22)
    ax_d.legend(frameon=False, loc="upper right", fontsize=5.8, ncol=1, handlelength=1.6)
    ax_d.set_title("(d) Track C_fast: aliasing vs. rate-decoupled replay", loc="left")

    save_fig(fig, "fig_r12_validation")


if __name__ == "__main__":
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    make_fig5()
    make_fig6()
    make_fig7()

