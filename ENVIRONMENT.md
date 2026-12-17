# Execution Environment & Evaluated Node Matrix

## Software Toolchain
- **OS / Kernel**: Linux with cgroup v2 (`cgroup2` unified hierarchy, `cpu` controller, mainline `cpu.max.burst`). Tested on Linux `6.1` (CFS) and `6.12` / `6.18` (EEVDF).
- **C Compiler**: GCC supporting `-O2 -Wall -Wextra -Werror -std=c11` (`micro_work.c`, `http_work.c` use standard POSIX + Linux `epoll` only; zero external libraries).
- **Python Runtime**: Python `3.9+` standard library for all experiment drivers and evaluators (`harnesses/round12/`, `harnesses/round13/`, `harnesses/round14/`). Plotting/analysis scripts (`analysis/gen_figs.py`) use `numpy` and `matplotlib`.
- **Redis Server**: Stock `redis-server` (`8.x` / `7.x`) bound to private Unix domain sockets (`--save "" --appendonly no`).
- **CPU Frequency Governance**: All evaluated nodes are isolated KVM guests where no guest `cpufreq` sysfs interface is exposed (`Host (N/A)`); measured hypervisor `steal%` is recorded per node below.

## Rounds 12–14 Evaluated Node Matrix

| Node Alias | Arch / CPU Model / Kernel | Scheduler | Governor / vCPUs | Admission Status (R12 → R13 → R14) | Key Baseline Telemetry |
|---|---|---|---|---|---|
| `LEC-069` | `x86_64` AMD EPYC 7K62 (2595 MHz) / `6.12.107+deb13-amd64` | EEVDF | Host (`N/A`) / 2 | `full` (R12, R13) → `C_ablation` + `C_live_10` (R14) | `load1=0.00–0.09`, `idle=96–100%`, `steal=0.0%` |
| `LEC-058` | `x86_64` Intel Xeon Plat. (Fam.6 Mod.85 Step.4, 2500 MHz) / `6.12.105+deb13-amd64` | EEVDF | Host (`N/A`) / 2 | `core` (R12, R13) → `C_live_10` (R14) | `load1=0.05–0.34`, `idle=96–100%`, `steal=0.0%` |
| `LEC-018` | `aarch64` Neoverse-N1 / `6.1.0-47-arm64` | CFS | Host (`N/A`) / 1 | `micro1` / `micro13` (R12, R13) | `load1=0.00–0.26`, `idle=98–100%`, `steal=0.11–0.14%` (1.96% R13 pre) |
| `LEC-039` | `x86_64` QEMU vCPU 2.5+ (2100 MHz) / `6.1.0-50-cloud-amd64` | CFS | Host (`N/A`) / 1 | `SKIP` (R12) → `micro13+micro1` (R13) | `load1=0.24`, `idle=100%`, `steal=0.19–0.55%` |
| `LEC-005` | `x86_64` Intel vCPU / `6.18.37-xanmod1` | EEVDF | Host (`N/A`) / 2 | `SKIP` (R12, R13, R14) | Busy host (`load1=1.18–1.45`, external bash 99.3% CPU); untouched |
| `LEC-021,070,073,038,045` | `aarch64` / `x86_64` | — | — / 1 | Excluded (R12–R14) | SSH public-key auth unreachable |
| `LEC-065` | — | — | — / 1 | Pre-excluded | Non-cgroup2 (`sysfs`), `<300 MB` free disk |

Physical bare-metal servers were unavailable during Rounds 12–14 (`--profile baremetal` unexecuted). Exact host JSON snapshots live in `data/round12_results/<NODE>/preflight*.json`, `data/round13_results/`, and `data/round14_results/<NODE>/preflight.json`.
