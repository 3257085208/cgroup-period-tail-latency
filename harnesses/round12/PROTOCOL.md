# Round 12 Protocol — Mechanism, Non-Lua Workloads, Burst Headroom, Cross-ISA Continuity, and Sub-Second Control

## 1. Objective & Scope
Round 12 resolves five reviewer risks using **only the 11 pre-selected idle VPSs** (no new hardware purchases, no touching production hosts, no modifying legacy Round 1–11 raw data):

1. **R1 — Cross-kernel & Cross-ISA Execution Continuity (`suite=micro1`)**:
   Compare Linux 6.1 CFS (ARM64 Neoverse-N1 `LEC-018/021/070/073`; x86-64 `LEC-038/039`) vs Linux 6.12 / 6.18 EEVDF (`LEC-069` AMD EPYC, `LEC-058` Intel Xeon, `LEC-005` Intel XanMod, `LEC-045` x86-64) on continuous runnable gap distributions and mainline `cpu.max.burst` headroom (`micro_work.c`).
   - Node exclusion gate: `LEC-065` is excluded (`cgroup=sysfs`, 278.9 MB free disk); any node failing live `preflight.py` gates (`load1 > 0.35`, `idle_pct < 88%`, `steal_pct > 2%`, `disk < 1024 MB`, missing `cgroup2` `cpu` controller) is skipped cleanly.
2. **R2 — Request-Aligned Kernel Throttling Timeline (`Track A2`, 2-vCPU)**:
   Sample child & parent `cpu.stat` (`usage_usec`, `nr_periods`, `nr_throttled`, `throttled_usec`, `nr_bursts`, `burst_usec`) at **1 ms resolution on CPU 1** while the service executes on **CPU 0** under `H5`, `H5_Bpc`, `H25_Bpc`, `H50`, and `H100`.
3. **R3 — Mainline `cpu.max.burst` & Parent/Child Hierarchy Interaction (`Track A3`, 2-vCPU)**:
   Linux mainline enforces `cpu.max.burst <= cpu.max quota` (`EINVAL` above quota). We verify that boundary in `preflight.py` (`probe_burst_kernel_cap`) and test factorial burst settings across burst and closed stages:
   - `H5` (`2550 5000`, `cb=0, pb=0`)
   - `H5_Bc` (`2550 5000`, `cb=2550, pb=0`) — child burst alone vs `pb=0`
   - `H5_Bpc` (`2550 5000`, `cb=2550, pb=50000`) — hierarchical child+parent max burst
   - `H10_Bpc` (`5100 10000`, `cb=5100, pb=50000`) — 10.2 ms max burst headroom
   - `H25_Bpc` (`12750 25000`, `cb=12750, pb=50000`) — 25.5 ms max burst headroom
   - `S5_B` (non-hierarchical single-level `2500 5000`, `cb=2500`)
   - `H50` (`25500 50000`, `b=0`), `H100` (`51000 100000`, `b=0`).
4. **R4 — Harmonic Phase-Lock Breaking (`Track A1`, 2-vCPU)**:
   Compare fixed periodic `200 ms` burst frames (`periodic_200ms`) against uniformly jittered frame onsets (`jitter_200ms_pm50ms`, ±50 ms uniform shift across `100 ms` range spanning `5/10/25/50/100 ms` cgroup boundaries) on `H5`, `H50`, `H100`.
5. **R5 — Non-Lua & Non-Redis Workload Generalization (`Tracks B1 & B4`, 2-vCPU)**:
   Per-node preflight calibrates unthrottled server CPU cost per request (`_bench_pipelined`, 32x pipeline) to match that host's 10k-iter Redis Lua demand (~95–110 µs/req):
   - **`B1` (`redis_sort`)**: Native C `SORT r12:list STORE r12:out` (zero `EVAL`/`EVALSHA`, single-line integer reply `:<sort_n>\r\n`).
   - **`B4` (`http_c`)**: Standalone compiled C11 `epoll` HTTP/1.1 Keep-Alive JSON+SHA256 server (`http_work.c`, explicit `Content-Length` framing).
6. **R6 — Sub-Second Controller Without Frame Aliasing (`Track C_fast`, 2-vCPU)**:
   Round 11's C0 decomposition established that a `5 s` window × 2-window confirm caused `10 s` burst lag and `10 s` post-burst closed overshoot (~16.7% of stage traffic, driving `p99.9` to `2.730×`), while cgroup writes cost only ~`0.25 ms`. `C_fast` uses **`400 ms` windows** (exact integer multiple `2 × 200 ms` burst frames -> `0` arrival aliasing; `0.8 s` confirm/rollback lag -> `2.7%` of `30 s` stage) competing against fixed `H5`, `H100`, and passive burst-enabled `H25_Bpc` across alternating balanced 4-stage sequences.

## 2. Guardrails & Reproducibility Rules
- `DELEGATED_SUBTREE` must reside strictly inside `/sys/fs/cgroup` (`!= /sys/fs/cgroup`), have `cpu` enabled in `cgroup.subtree_control`, and be empty before each run.
- CPU pinning on 2-vCPU hosts: worker strictly on `CPU 0`; load driver and 1 ms `cpu.stat` sampler on `CPU 1`.
- Zero `pandas`/`numpy`/`OpenSSL` external dependencies: C11 workers use standard POSIX/libc (`gcc -O2 -Wall -Wextra -Werror`); harness uses Python 3.9+ standard library only.
- Pilot runs pass gate (`dispatch p99 <= 25 ms`) and remain isolated in `pilot/` (excluded from `comparison.csv`).
- Formal runs log immutable `freeze.json` BEFORE execution, preserve raw traces (`gzip` microsecond deltas), verify `KIT.sha256` & `SHA256SUMS.txt`, and chunk result archives strictly **<= 10.5 MiB**.
