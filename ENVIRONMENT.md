# Execution Environment & Evaluated Node Matrix

## Software Toolchain
- **OS / Kernel**: Linux with cgroup v2 (`cgroup2` unified hierarchy, `cpu` controller, mainline `cpu.max.burst`). Tested on Linux `6.1` (CFS) and `6.12` / `6.18` (EEVDF).
- **C Compiler**: GCC supporting `-O2 -Wall -Wextra -Werror -std=c11` (`micro_work.c`, `http_work.c` use standard POSIX + Linux `epoll` only; zero external libraries).
- **Python Runtime**: Python `3.9+` standard library for all experiment drivers and evaluators (`harnesses/round12/`, `harnesses/round13/`). Plotting/analysis scripts (`analysis/gen_figs.py`) use `numpy` and `matplotlib`.
- **Redis Server**: Stock `redis-server` (`8.x` / `7.x`) bound to private Unix domain sockets (`--save "" --appendonly no`).

## Round 12–13 Evaluated Node Matrix

| Node Alias | Arch / Kernel | Scheduler | vCPUs / Role | Admission Status (R12 → R13) | Key Baseline Telemetry |
|---|---|---|---|---|---|
| `LEC-069` | `x86_64` / `6.12.107+deb13-amd64` | EEVDF | 2 / Primary App+Micro | Accepted `full` (R12 & R13) | `load1=0.00–0.09`, `idle=98–100%`, `steal=0.0%`, Order-A/B/C OK |
| `LEC-058` | `x86_64` / `6.12.105+deb13-amd64` | EEVDF | 2 / Secondary Replication | Accepted `core` (R12 & R13) | `load1=0.05–0.11`, `idle=96–100%`, `steal=0.0%`, Order-A/B/C OK |
| `LEC-018` | `aarch64` / `6.1.0-47-arm64` | CFS | 1 / Cross-ISA Micro | Accepted `micro1` / `micro13` (R12 & R13) | `load1=0.00–0.26`, `idle=98–100%`, `steal=0.11–0.14%` (1.96% R13 pre) |
| `LEC-039` | `x86_64` / `6.1.0-50-cloud-amd64` | CFS | 1 (470 MB RAM) | `SKIP` (R12) → Accepted `micro13+micro1` (R13) | `load1=0.24`, `idle=100%`, `steal=0.19–0.55%`, Order-A/B/C OK |
| `LEC-005` | `x86_64` / `6.18.37-xanmod1` | EEVDF | 2 (legacy R5/R6 host) | `SKIP` (R12 & R13) | Busy host (`load1=1.18–1.45`, external bash 99.3% CPU); untouched |
| `LEC-021,070,073,038,045` | `aarch64` / `x86_64` | — | 1 | Excluded (R12 & R13) | SSH public-key auth unreachable |
| `LEC-065` | — | — | 1 | Pre-excluded | Non-cgroup2 (`sysfs`), `<300 MB` free disk |

Physical bare-metal servers were unavailable during Round 12–13 (`--profile baremetal` unexecuted). Exact host JSON snapshots live in `data/round12_results/<NODE>/preflight*.json` and Round 13 summaries in `data/round13_results/`.
