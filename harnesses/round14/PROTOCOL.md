# Round 14 Experimental Protocol (`round14/`)

## 1. Hierarchical cgroup v2 Resource Configuration

All arms run under a delegated parent cgroup configured with `cpu.max = "50000 100000"` (`50%` parent quota over `P_p = 100 ms`, `parent_burst = 0`) and `cgroup.subtree_control = +cpu`. Child service cgroups share long-term quota share `rho_c = 51%` (`child_burst = 0`):

| Arm | Child `cpu.max` | Controller Role | Track Usage |
|---|---|---|---|
| `H5` | `2550 5000` | Static baseline (`P_c = 5 ms`) | `C_ablation`, `C_live_10` |
| `H100` | `51000 100000` | Static long-period (`P_c = 100 ms`) | `C_ablation`, `C_live_10` |
| `APC_rate_1w` | Starts `2550 5000` | Combined rate + occupancy, 1-window confirm (`0.4 s`) | `C_live_10` |
| `APC_rate_2w` | Starts `2550 5000` | Combined rate + occupancy, 2-window confirm (`0.8 s`) | `C_live_10` |
| `APC_rate_only` | Starts `2550 5000` | Offered window RPS only, 1-window confirm | `C_ablation` |
| `APC_slot_only` | Starts `2550 5000` | `20 ms` sub-slot occupancy/CV only, 1-window confirm | `C_ablation` |
| `APC_combined` | Starts `2550 5000` | Equivalent to `APC_rate_1w`, explicit combined arm | `C_ablation` |

Both Redis server and workers inside closed/open stages use the deterministic `redis_lua` workload (`10,000` Lua loop iterations, pinned to CPU 0 with `16` Unix-socket connections).

---

## 2. Live Supervisor & Classifier Ablation Rules (`APC_RATE_CFG`)

- **Control window**: `400 ms` (`window_ms = 400`), divided into `20` observation sub-slots (`n_slots = 20`, `20 ms` each).
- **Thresholds**:
  - `burst_max_active_frac = 0.72`
  - `closed_min_active_frac = 0.85`
  - `burst_rps_ceiling = 3800.0`
  - `closed_rps_floor = 4200.0`
  - `switch_cooldown_1w = 1`, `switch_cooldown_2w = 2`, `rollback_cooldown = 3` (with immediate safety rollback on `H100` whenever `inferred_mode == "closed"`).

Exact `classify(sched_rps, active_slot_frac, slot_cv)` logic in `clients.py`:

1. **`rate_only`** (`APC_rate_only`):
   - `sched_rps >= 4200` -> `closed`
   - `sched_rps <= 3800` -> `burst`
   - hysteresis band `(3800, 4200)`: hold current regime (`burst` if `H100` else `closed`).
   - *Design consequence*: Under both `periodic_200ms` burst (`3,000 RPS`) and homogeneous `poisson_3k` (`3,000 RPS`), `sched_rps <= 3800`, so `rate_only` promotes both to `H100`.
2. **`slot_only`** (`APC_slot_only`):
   - `active_slot_frac >= 0.85` -> `closed`
   - `active_slot_frac <= 0.72` or `slot_cv >= 1.0` -> `burst`
   - hysteresis band: hold current regime.
   - *Design consequence*: Under `poisson_3k` (`f_act >= 0.95`, `CV < 0.35`), `slot_only` triggers immediate asymmetric rollback/hold to `H5`, distinguishing equal-rate Poisson from `periodic_200ms` burst (`f_act <= 0.40`, `CV > 1.40`).
3. **`combined`** (`APC_combined`, `APC_rate_1w`, `APC_rate_2w`):
   - `(active_slot_frac >= 0.85 or sched_rps >= 4200)` -> `closed`
   - `((active_slot_frac <= 0.72 and sched_rps <= 3800) or (slot_cv >= 1.0 and sched_rps <= 3800))` -> `burst`
   - otherwise hold current regime.

---

## 3. Track Specifications (`seed = 202614`)

### Track A: `C_ablation` (`LEC-069`)
- **Blocks**: `6` paired blocks (`b = 0..5`), randomized arm order and shared phase offset (`offset_us`) per block.
- **Balanced 3-stage rotations**: 2 blocks each starting with `burst`, `poisson_3k`, and `closed` (`[burst, poisson_3k, closed]`, `[poisson_3k, closed, burst]`, `[closed, burst, poisson_3k]`), shuffled deterministically.
- **Stage geometry**: `warm_s = 5.0 s`, followed by `3 × 45.0 s` stages continuously without draining connections (`stage_scheds` precomputed before `ref_ns`).
- **Poisson generator**: `build_poisson_schedule_ns(stage_s=45.0, rate_rps=3000.0, seed=jitter_seed + 1009*(stg_idx+1))`.

### Track B: `C_live_10` (`LEC-069` & `LEC-058`)
- **Blocks**: `10` paired blocks (`b = 0..9`), balanced `5` burst-first `[burst, closed, burst, closed]` and `5` closed-first `[closed, burst, closed, burst]`, randomized arm order per block.
- **Stage geometry**: `warm_s = 5.0 s`, followed by `4 × 45.0 s` alternating stages.
- Notice `stage_s = 45.0 s` satisfies the Round 13 lag condition `L_lag = 0.4 s < (1 - 0.99) * 45 s = 0.45 s` for 1-window switches (`0.8 s` for 2-window confirmation trades transient overshoot for switching stability).

---

## 4. Metrics, Auditing, and Packaging

- **Latency windows**:
  - `whole-stage` (`lat_p50`, `lat_p90`, `lat_p95`, `lat_p99`, `lat_p999`, `lat_max`) across every completed request in a stage.
  - `steady` (`steady_p99`, `steady_p999`) restricted to requests with scheduled/dispatch timestamp `>= 1.0 s` into the `45 s` stage (`steady_cutoff_ns = 1_000_000_000` when `stage_s >= 5.0 s`).
- **Throughput definitions**: `sched_rps = sched_n / stage_s` (offered schedule / closed dispatches) and `comp_rps = n / stage_s` (completed responses).
- **Paired inference (`evaluate.py`)**:
  - Geometric mean of stage ratios within each block per mode, then paired block-bootstrap (`10,000` resamples, `seed = 14014`) across blocks for `p99`, `p999`, `steady_p99`, `steady_p999`, `both_all`/`both_steady`, and `joint3_all`/`joint3_steady`.
  - Per-block raw/ratio rows exported directly to `tracks/<track>/block_effects.csv` and top-level `block_effects_<track>.csv`.
- **Trace retention & GitHub size cap**: `--trace-mode audit` compresses full per-request traces (`b{blk:02d}_{arm}.csv.gz`) for `block < 2` per track; `package_results()` packs `round14_<node>_meta.zip` + stored `.zip` parts strictly `<= 10.5 MiB` (raising above `12 MiB`) and generates `SHA256SUMS.txt` + `MANIFEST.json`.
