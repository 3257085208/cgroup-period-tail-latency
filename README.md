# cgroup-period-tail-latency

Public artifact and reproducibility repository for:

> **Fewer CPU Stalls, Higher Tail Latency? Workload-Dependent Effects and Control Boundaries of Hierarchical cgroup v2 Quota Periods**  
> Author: Kaixiang Nie (`me@niekaixiang.com`)

## Contents

- `harnesses/round12/` — Frozen C11 workers (`micro_work.c`, `http_work.c`) and Python stdlib benchmarking suite used to produce Round 12 cross-architecture (`aarch64` / `x86_64`), scheduler (`CFS` / `EEVDF`), 1 ms `cpu.stat`, `cpu.max.burst`, and `C_fast` sub-second telemetry.
- `harnesses/round13/` — Remediation & extension suite implementing kernel burst write-order/runtime probes (`K_burst`), model prediction error verification (`M_model`), quota-ratio sensitivity (`Q_sens`), burst-ratio scaling (`W_ratio`), multi-child shared-parent sibling contention (`H_sib`), mixed memory/list workloads (`B_mix`), and live rate/occupancy-decoupled control (`C_live_rate`).
- `harnesses/historical/` — Analysis, window-filtering, and statistical verification scripts for Rounds 8–11 (`verify.py`, `window.py`, `bounds.py`, `round11_c0_decompose.py`).
- `data/historical/` — Anonymized per-run and per-stage summaries across Rounds 5–11 (`cpu.csv`, `redis.csv`, `round9_summary.csv`, `round10_summary.csv`, `round11_c0_*`).
- `data/round12_results/` — Complete Round 12 per-node preflight audits (`preflight*.json`), immutable plans (`freeze.json`), block bootstrap contrasts (`comparison.csv`), stage summaries (`stages.csv`, `windows.csv`), all `micro1` runnable-gap dumps, all `20` `A2` 1 ms `cpu.stat` timelines, and Block 0 raw `A2` packet traces.
- `data/global_trace_audit.json` & `.csv` — Complete per-round request trace ledger accounting for >180 million measured requests and excluded warm-up/buggy records.
- `analysis/` — Reproducibility scripts (`verify_repro.py`, `audit_global_traces.py`, `gen_figs.py`).

## Quick One-Minute Checks

```bash
sha256sum -c SHA256SUMS.txt
python3 analysis/audit_global_traces.py
python3 analysis/verify_repro.py
python3 analysis/gen_figs.py
python3 harnesses/round12/test_r12.py --quick
python3 harnesses/round13/test_r13.py
```

See [REPRODUCE.md](REPRODUCE.md) and [ENVIRONMENT.md](ENVIRONMENT.md) for full details and hardware/OS environment specifications.
