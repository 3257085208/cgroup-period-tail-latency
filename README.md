# cgroup-period-tail-latency

Public artifact and reproducibility repository for:

> **Fewer CPU Stalls, Higher Tail Latency? Workload-Dependent Effects and Control Boundaries of Hierarchical cgroup v2 Quota Periods**  
> Author: Kaixiang Nie (`me@niekaixiang.com`)

## Contents

- `harnesses/round12/` — Frozen C11 workers (`micro_work.c`, `http_work.c`) and Python stdlib benchmarking suite used to produce Round 12 cross-architecture (`aarch64` / `x86_64`), scheduler (`CFS` / `EEVDF`), 1 ms `cpu.stat`, `cpu.max.burst`, and `C_fast` sub-second telemetry.
- `harnesses/round13/` — Remediation & extension suite implementing kernel burst write-order/runtime probes (`K_burst`), model prediction error verification (`M_model`), quota-ratio sensitivity (`Q_sens`), burst-ratio scaling (`W_ratio`), multi-child shared-parent sibling contention (`H_sib`), mixed memory/list workloads (`B_mix`), and live rate/occupancy-decoupled control (`C_live_rate`).
- `harnesses/round14/` — Live causal feature ablation (`C_ablation`: `APC_rate_only`, `APC_slot_only`, `APC_combined` across periodic burst, equal-rate `3,000 req/s` Poisson, and saturated closed regimes) and 10-block dual-host replication (`C_live_10`).
- `harnesses/historical/` — Analysis, window-filtering, and statistical verification scripts for Rounds 8–11 (`verify.py`, `window.py`, `bounds.py`, `round11_c0_decompose.py`).
- `data/historical/` — Anonymized per-run and per-stage summaries across Rounds 5–11 (`cpu.csv`, `redis.csv`, `round9_summary.csv`, `round10_summary.csv`, `round11_c0_*`).
- `data/round12_results/` — Complete Round 12 per-node preflight audits (`preflight*.json`), immutable plans (`freeze.json`), block bootstrap contrasts (`comparison.csv`), stage summaries (`stages.csv`, `windows.csv`), all `micro1` runnable-gap dumps, all `20` `A2` 1 ms `cpu.stat` timelines, and Block 0 raw `A2` packet traces.
- `data/round13_results/` — Complete Round 13 per-node execution summaries across `LEC-069`, `LEC-058`, `LEC-018`, and `LEC-039`: kernel `burst_matrix` (`Order-A/B/C`), `K_burst`, `M_model`, `Q_sens`, `W_ratio`, `H_sib`, `B_mix`, and live `C_live_rate` window telemetry (`r13_derived.json`, `comparison.csv`, `stages.csv`, `windows.csv`, `SHA256SUMS.txt`).
- `data/round14_results/` — Complete Round 14 `C_ablation` (`LEC-069`, $n=6$) and dual-host `C_live_10` (`LEC-069` & `LEC-058`, $n=10$/host) derived summaries, unfiltered per-block tables (`block_effects_*.csv`), stage/window logs, and `r14_derived.json`.
- `data/global_trace_audit.json` & `.csv` — Complete per-round request trace ledger accounting for **298,423,879** generated requests (**295,026,417** formally analyzed) across **1,927** run/stage units alongside excluded warm-up and buggy records.
- `analysis/` — Reproducibility scripts (`verify_repro.py`, `audit_global_traces.py`, `gen_figs.py`) and regenerated `figures/` (`v1.5.0`).
- `supplementary.pdf` — Accompanying JSA Online Supplementary Material (Tables S1–S13, including host admission matrix, per-block `C_live_10`, and `dispatch_p99` vs.\ `resp_p99` stage audits).

## Quick One-Minute Checks

```bash
sha256sum -c SHA256SUMS.txt
python3 -B analysis/audit_global_traces.py
python3 -B analysis/verify_repro.py
python3 -B analysis/gen_figs.py
(cd harnesses/round12 && sha256sum -c KIT.sha256 && python3 -B test_r12.py)
(cd harnesses/round13 && sha256sum -c KIT.sha256 && python3 -B test_r13.py)
(cd harnesses/round14 && sha256sum -c KIT.sha256 && python3 -B test_r14.py --quick)
```

See [REPRODUCE.md](REPRODUCE.md) and [ENVIRONMENT.md](ENVIRONMENT.md) for full details and hardware/OS environment specifications.
