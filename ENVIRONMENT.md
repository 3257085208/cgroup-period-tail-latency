# Execution Environment & Evaluated Node Matrix

## Software Toolchain
- **OS / Kernel**: Linux with cgroup v2 (`cgroup2` unified hierarchy, `cpu` controller, mainline `cpu.max.burst`). Tested on Linux `6.1` (CFS) and `6.12` / `6.18` (EEVDF).
- **C Compiler**: GCC supporting `-O2 -Wall -Wextra -Werror -std=c11` (`micro_work.c`, `http_work.c` use standard POSIX + Linux `epoll` only; zero external libraries).
- **Python Runtime**: Python `3.9+` standard library for all experiment drivers and evaluators (`harnesses/round12/`, `harnesses/round13/`). Plotting/analysis scripts (`analysis/gen_figs.py`) use `numpy` and `matplotlib`.
- **Redis Server**: Stock `redis-server` (`8.x` / `7.x`) bound to private Unix domain sockets (`--save "" --appendonly no`).

## Round 12 Evaluated Node Matrix

| Node Alias | Arch / Kernel | Scheduler | vCPUs / Role | Admission Status | Key Baseline Telemetry |
|---|---|---|---|---|---|
| `LEC-069` | `x86_64` / `6.12.107+deb13-amd64` | EEVDF | 2 / Primary App+Micro | Accepted (`full`) | `load1=0.00`, `idle=98.0%`, `steal=0.0%`, burst probe OK |
| `LEC-058` | `x86_64` / `6.12.105+deb13-amd64` | EEVDF | 2 / Secondary Replication | Accepted (`core`) | `load1=0.05`, `idle=96.1%`, `steal=0.0%`, burst probe OK |
| `LEC-018` | `aarch64` / `6.1.0-47-arm64` | CFS | 1 / Cross-ISA Micro | Accepted (`micro1`) | `load1=0.00`, `idle=100.0%`, `steal=0.0%`, burst probe OK |
| `LEC-039` | `x86_64` / `6.1.0-50-cloud-amd64` | CFS | 1 (470 MB RAM) | `SKIP` | Excluded by preflight (`ps` probe triggered on 470 MB guest; JSON preserved) |
| `LEC-005` | `x86_64` / `6.18.37-xanmod1` | EEVDF | 2 (legacy R5/R6 host) | `SKIP` | Busy host (`load1=1.45`, external bash 99.3% CPU); untouched in R12 |
| `LEC-021,070,073,038,045` | `aarch64` / `x86_64` | — | 1 | Excluded | SSH public-key auth unreachable |
| `LEC-065` | — | — | 1 | Pre-excluded | Non-cgroup2 (`sysfs`), `<300 MB` free disk |

Exact host JSON snapshots for all probed nodes live in `data/round12_results/<NODE>/preflight*.json`.
