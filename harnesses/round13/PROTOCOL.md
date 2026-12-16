# Round 13 Protocol — Reviewer Remediation Matrix (R1–R3 & JSA Section V)

Round 13 resolves the formal reviewer and JSA editorial requirements using pure C11 (`micro_work.c`, `http_work.c`) and Python 3.9+ standard library harnesses without altering any historical Round 5–12 data.

## 1. Tracks and Addressed Review Requirements

| Track / Module | Requirement Mapped | Experimental Design & Observables |
|---|---|---|
| `burst_matrix` (`preflight.py`) | **R1-2 / V.A.1** (Proposition 3 kernel version boundary) | Order-A (`cpu.max="5000 10000"` then `burst` in `{Q_c, Q_c+1, P_c}`), Order-B reverse write (`burst=25000` under `25000 50000` then shrink `cpu.max` -> `5000 10000`), Order-C runtime `trickle -> spin` probe measuring kernel `burst_usec` & `first_stall_cpu_ns` ($B_{\mathrm{effective}}$). |
| `K_burst` (`suite=micro13` & `app13`) | **R1-3 / R2-1** (CFS vs EEVDF matched stats & host metadata) | Matched `H5/H25/H50/H100` `micro_work` continuous runs collecting `/proc/<pid>/status` context switches, `/proc/<pid>/sched` `wait_sum` / `nr_switches`, `cpu.stat`, `steal_pct`, CPU model, `cpufreq` governor, NUMA nodes, virtualization type. |
| `M_model` | **R1-1 / V.A.2** (Theory prediction error $E_{\mathrm{model}}$) | Kernel tick-synchronized `micro_work --mode impulse` across $P_c \in \{5,10,25,50,100\}$ ms, $W \in \{10,20,35\}$ ms, phases $\{0\%, 50\% Q_c\}$ + finite open-loop Redis Lua waves (`1 ms cpu.stat`), computing `T_pred`, `T_meas`, and $E_{\mathrm{model}} = T_{\mathrm{meas}} - T_{\mathrm{pred}}$ (`model_validation.csv`). |
| `Q_sens` | **R1-4 / V.B.4** (Quota ratio sensitivity) | Paired burst+closed runs across `P50C50_100` ($\rho_p=\rho_c=50\%$), `P80C40_100` ($\rho_p>\rho_c$), `P50C51_50` ($P_p=50$ ms), `P60C51_100` ($60\%/51\%$) at $P_c \in \{5, 25, 100\}$ ms. |
| `W_ratio` | **V.B.5** ($W_{\mathrm{burst}} / Q_c$ threshold scan) | Sweep `reqs_per_frame` $\in \{100, 250, 450, 600, 800\}$ across $P_c \in \{5,10,25,50,100\}$ ms mapping the exact Proposition 2 / Corollary 1 crossover curve. |
| `H_sib` | **R1-4 / V.B.6** (Multi-child shared parent) | Two child cgroups pinned to CPU 0 under shared parent `60000 100000` (`childA` 35% Redis Lua $\times$ `childB` 35% `micro_work` in `{none, cont_H5, cont_H100}`), reporting child/sibling/parent `cpu.stat` and interference ratios (`sib_vs_none`). |
| `B_mix` | **R2-2** (Non-CPU-pure memory/list mix) | Calibrated `http_mem` (4 MiB L3/DRAM pointer-stride arena + SHA-256) and native Redis `redis_mix` (`LPUSH+LTRIM+LRANGE` parsed with full RESP2 array framing) across `H5, H25_Bpc, H50, H100`. |
| `C_live_rate` | **R3-2 / R3-3 / V.B.7** (Live occupancy/rate controller) | Genuine online runs ($D=45$ s alternating burst/closed stages, obeying $L_{\mathrm{lag}} = 0.4\ \mathrm{s} < (1-0.99)\cdot 45\ \mathrm{s}$) comparing `APC_rate_1w` (0.4 s) & `APC_rate_2w` (0.8 s) vs `APC_400ms`, `H5`, `H100`, logging offered `sched_rps`, `comp_rps`, `active_slot_frac`, `slot_cv`, all-window & steady `p50/p95/p99/p99.9`. |

## 2. Guardrails
- `DELEGATED_SUBTREE` must be an empty cgroup v2 subtree (`!= /sys/fs/cgroup`) with `+cpu` enabled.
- Server tasks pinned to `CPU 0`; load driver and 1 ms telemetry poller pinned to `CPU 1` on 2-vCPU nodes.
- All outputs checksummed in `SHA256SUMS.txt` and chunked strictly `<= 10.5 MiB`.
