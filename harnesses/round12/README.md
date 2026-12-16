# Round 12 Execution Kit

Self-contained zero-external-dependency suite (Python 3.9+ stdlib + pure C11 `gcc`) for Round 12 across 2-vCPU app nodes and 1-vCPU cross-ISA/kernel nodes.

## Files
- `c_workers/micro_work.c`: Cross-ISA continuous runnable CPU gap microbenchmark (`CLOCK_MONOTONIC` ticks + `cpu.stat` bursts).
- `c_workers/http_work.c`: Standalone `epoll` HTTP/1.1 Keep-Alive JSON+SHA256 microservice (no OpenSSL dependency).
- `protocol.py`: Arm definitions (enforcing Linux `cpu.max.burst <= quota`), `APC_400ms` config, and seeded paired block plans.
- `cgroups.py`: Delegated cgroup v2 manager, `cpu.max.burst` kernel probe, 1 ms `CpuStatSampler`, and live host idleness/steal safety gate.
- `clients.py`: Async Unix-socket RESP (`redis_lua`, native `redis_sort`) & `Content-Length`-framed `http_c` drivers, `Apc400Controller`, burst/jitter schedules.
- `preflight.py`: Stage-0 audit (`load1`, `idle%`, `steal%`, `cgroup2`, `cpu.max.burst` probe, C compilation, pipelined workload calibration).
- `run_suite.py`: Unified formal executor for `micro1` and `app2` tracks (`A2, A3, A1, B1, B4, C_fast`).
- `evaluate.py`: Paired block geometric ratio + 10k-rep deterministic bootstrap CI evaluator, `REPORT.md` generator, and `<= 10.5 MiB` chunked zipper (`SHA256SUMS.txt`).
- `launch.py`: One-command entrypoint (`KIT.sha256` check -> `test_r12.py --quick` -> `preflight` -> `freeze.json` -> `pilot` -> `formal` -> `evaluate` -> hash verify).
- `test_r12.py`: Unit & live compiled C-worker local mock integration tests.

## Quick Usage
```bash
# 1. Verify kit integrity and run local unit + C-worker integration tests
sha256sum -c KIT.sha256
python3 test_r12.py

# 2. Stage-0 read-only preflight on a target VPS (pass DELEGATED_SUBTREE)
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r12_delegated python3 preflight.py --out preflight_$(hostname).json

# 3. Full automated run (auto-selects 2vcpu_app + micro1 or 1vcpu_micro)
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r12_delegated python3 launch.py --suite auto --profile full
# Or core subset on secondary 2-vCPU nodes (~60 min):
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r12_delegated python3 launch.py --suite auto --profile core
```

## Estimated Wall-Clock Runtime per Node
- `1vcpu_micro` (`LEC-018, 021, 070, 073, 038, 039, 045`): `micro1` ~`8 min`.
- `2vcpu_app --profile full` (`LEC-069`, optionally `LEC-058`): `micro1` (~`8 min`) + `A2, A3, A1, B1, B4, C_fast` (~`130 min` total).
- `2vcpu_app --profile core` (`LEC-058`, `LEC-005`): `micro1` (~`8 min`) + `A3, B1, B4` (~`60 min`).
