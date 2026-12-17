# Round 14 Experimental Kit (`round14/`)

Minimal, self-contained addendum to Round 12 and Round 13 addressing the remaining live-control and cross-host replication questions from the Round 2 peer review:

1. **`C_ablation` (Feature-Isolated Live Controller Ablation, `LEC-069`, 6 blocks × 5 arms × 3×45 s)**  
   Directly tests whether `20 ms` sub-slot occupancy/dispersion adds discriminative signal **beyond** average offered rate (`sched_rps`) at equal mean request rate (`3,000 RPS`). Each run executes a rotated 3-stage sequence across:
   - `burst`: `periodic_200ms` (`600` requests in `40 ms` every `200 ms`, `3,000 RPS` average)
   - `poisson_3k`: homogeneous Poisson arrivals (`3,000 RPS` average)
   - `closed`: 16-connection closed-loop saturation (`redis_lua`)
   Comparing five arms (`H5`, `H100`, `APC_rate_only`, `APC_slot_only`, `APC_combined`), all controllers use 1-window confirmation (`400 ms`) with asymmetric closed/saturated rollback to `H5`. Expected runtime: **~71–75 min** on `LEC-069`.

2. **`C_live_10` (10-Block Multi-Host Live Control Replication, `LEC-069` & `LEC-058`, 10 blocks × 4 arms × 4×45 s)**  
   Scales Round 13's `C_live_rate` (`4` blocks on `LEC-069` only) to **`10` paired blocks** (5 burst-first, 5 closed-first) on **two independent 2-vCPU KVM hosts** (`LEC-069` AMD EPYC + `LEC-058` Intel Xeon) across `H5`, `H100`, `APC_rate_1w`, and `APC_rate_2w`, exporting explicit per-block contrast breakdowns (`block_effects_C_live_10.csv` & `block_effects_C_ablation.csv`). Expected runtime: **~124–130 min** per host.

---

## Target Hosts & Execution Boundaries

- **Only run on 2-vCPU Redis hosts**: `LEC-069` (`--profile lec069`, ~3h 15m) and `LEC-058` (`--profile lec058`, ~2h 05m), executed in parallel.
- **Do not re-run** `LEC-018`, `LEC-039`, `LEC-005`, unreachable nodes, or any bare-metal host unless separately instructed.
- **Do not touch `LEC-065`** under any circumstances.
- **Do not modify** any parameters, thresholds, seeds, controllers, or files under `v11/`, `v12/`, `v13/`, `round12/`, or `round13/`.

---

## Quick Verification & Usage

Verify kit integrity and run unit + local end-to-end mock tests:

```bash
sha256sum -c KIT.sha256
python3 -B test_r14.py
```

Prepare a delegated cgroup v2 subtree (`cpu` controller enabled) and run host preflight + execution (see `AGENT_PROMPT.md` for full SOP):

```bash
sudo mkdir -p /sys/fs/cgroup/r14_delegated
echo "+cpu" | sudo tee /sys/fs/cgroup/cgroup.subtree_control >/dev/null
echo "+cpu" | sudo tee /sys/fs/cgroup/r14_delegated/cgroup.subtree_control >/dev/null

# Stage-0 read-only preflight
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r14_delegated \
  python3 -B preflight.py --out /tmp/r14_pre_LEC-069.json --strict

# Execute host profile
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r14_delegated \
  python3 -B launch.py --profile lec069 --trace-mode audit --out-dir results/LEC-069
```

---

## Kit Inventory

| File | Purpose |
|---|---|
| `protocol.py` | Arm definitions (`H5`, `H100`, `APC_*`), `APC_RATE_CFG`, balanced `build_track_plan()` |
| `cgroups.py` | cgroup v2 parent/child setup, `cpu.max.burst` probes, safety & host telemetry |
| `clients.py` | Async Unix-socket RESP2 client, `build_poisson_schedule_ns()`, `ApcRateLiveController`, `run_live_stage_track()` |
| `preflight.py` | Stage-0 telemetry, C-worker build, kernel burst probe, Redis Lua latency calibration |
| `run_suite.py` | Stage/window/run CSV + audit `.csv.gz` recorder (`block < 2`) |
| `evaluate.py` | `block_effects_<track>.csv`, 10k block-bootstrap `comparison.csv`, `ctrl_telemetry`, `<=10.5 MiB` zip packager |
| `launch.py` | Integrity verify -> `test_r14.py --quick` -> preflight -> freeze -> execute -> package |
| `test_r14.py` | Unit tests + local C11 `http_work` E2E mock pipeline + ZIP/SHA-256 checks |
| `c_workers/` | `micro_work.c`, `http_work.c` |
| `PROTOCOL.md` | Exact formal specification of tracks, classifiers, metrics, and packaging |
| `AGENT_PROMPT.md` | Execution SOP and reporting requirements |
| `KIT.sha256` | SHA-256 manifest of all kit files |
