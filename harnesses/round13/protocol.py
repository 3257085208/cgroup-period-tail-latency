"""Round 13 experimental arms, analytical Proposition 2 / Corollary 1 predictors,
and deterministic multi-track study plans (K_burst, M_model, Q_sens, W_ratio, H_sib, B_mix, C_live_rate).
"""

from __future__ import annotations

import math
import random

PARENT_CPU_MAX = "50000 100000"
PARENT_QUOTA_US = 50000
PARENT_PERIOD_US = 100000


def make_arm(
    child_quota: int | None,
    child_period: int,
    child_burst: int = 0,
    parent_quota: int | None = PARENT_QUOTA_US,
    parent_period: int = PARENT_PERIOD_US,
    parent_burst: int = 0,
    hierarchical: bool = True,
    controller: str | None = None,
) -> dict:
    return {
        "hierarchical": hierarchical,
        "child_quota": child_quota,
        "child_period": child_period,
        "child_burst": child_burst,
        "parent_quota": parent_quota,
        "parent_period": parent_period,
        "parent_burst": parent_burst,
        "controller": controller,
    }


ARMS = {
    "H5": make_arm(2550, 5000),
    "H5_Bc": make_arm(2550, 5000, child_burst=2550, parent_burst=0),
    "H5_Bpc": make_arm(2550, 5000, child_burst=2550, parent_burst=50000),
    "H10": make_arm(5100, 10000),
    "H10_Bpc": make_arm(5100, 10000, child_burst=5100, parent_burst=50000),
    "H25": make_arm(12750, 25000),
    "H25_Bpc": make_arm(12750, 25000, child_burst=12750, parent_burst=50000),
    "H50": make_arm(25500, 50000),
    "H50_Bpc": make_arm(25500, 50000, child_burst=25500, parent_burst=50000),
    "H100": make_arm(51000, 100000),
    "S5": make_arm(2500, 5000, hierarchical=False, parent_quota=None, parent_burst=0),
    "S5_B": make_arm(2500, 5000, child_burst=2500, hierarchical=False, parent_quota=None, parent_burst=0),
    "free": make_arm(None, 100000, hierarchical=False, parent_quota=None, parent_burst=0),
    # Live online controllers tested in C_live_rate
    "APC_400ms": make_arm(2550, 5000, controller="apc_400ms"),
    "APC_rate_2w": make_arm(2550, 5000, controller="apc_rate_2w"),
    "APC_rate_1w": make_arm(2550, 5000, controller="apc_rate_1w"),
}

# Round 12 legacy aliased controller (kept solely as side-by-side failure control)
APC_400MS_CFG = {
    "window_ms": 400,
    "fixed": "H5",
    "candidates": ["H5", "H100"],
    "confirm_windows": 2,
    "switch_cooldown": 3,
    "rollback_cooldown": 6,
    "closed_unsafe_factor": 2.0,
    "burst_rps_ceiling": 3400.0,
    "burst_p99_threshold_ms": 15.0,
}

# Round 13 occupancy-and-arrival-decoupled controller:
# Classifies arrival structure from offered duty-cycle / active 20ms slot occupancy + arrival CV
# rather than relying solely on CPU-throttled completion RPS or workload-dependent q99 bounds.
APC_RATE_CFG = {
    "window_ms": 400,
    "n_slots": 20,  # 20 ms slots inside 400 ms window
    "fixed": "H5",
    "candidates": ["H5", "H100"],
    "burst_max_active_frac": 0.72,  # periodic/jittered 200ms burst active slots <= ~0.45-0.65
    "closed_min_active_frac": 0.85,  # saturated closed pools saturate >= 0.90 of 20ms slots regardless of quota RPS
    "burst_rps_ceiling": 3800.0,
    "closed_rps_floor": 4200.0,
    "switch_cooldown_1w": 1,
    "switch_cooldown_2w": 2,
    "rollback_cooldown": 3,
}


def validate_arm(name: str, spec: dict | None = None, enforce_burst_cap: bool = True) -> dict:
    s = ARMS[name] if spec is None else spec
    q = s["child_quota"]
    p = s["child_period"]
    cb = s.get("child_burst", 0)
    pq = s.get("parent_quota", PARENT_QUOTA_US)
    pp = s.get("parent_period", PARENT_PERIOD_US)
    pb = s.get("parent_burst", 0)
    if p <= 0:
        raise ValueError(f"{name}: child period must be positive")
    if q is not None:
        if q <= 0 or q > p:
            raise ValueError(f"{name}: child quota {q} out of (0, {p}]")
        if cb < 0 or (enforce_burst_cap and cb > q):
            raise ValueError(f"{name}: Linux requires child burst ({cb}) <= child quota ({q})")
    elif cb != 0:
        raise ValueError(f"{name}: unthrottled arm must have child_burst=0")

    if s.get("hierarchical", True):
        if pp <= 0:
            raise ValueError(f"{name}: parent period must be positive")
        if pq is not None:
            if pq <= 0 or pq > pp:
                raise ValueError(f"{name}: parent quota {pq} out of (0, {pp}]")
            if pb < 0 or (enforce_burst_cap and pb > pq):
                raise ValueError(f"{name}: Linux requires parent burst ({pb}) <= parent quota ({pq})")
        elif pb != 0:
            raise ValueError(f"{name}: unthrottled parent cannot specify parent_burst={pb}")
    elif pb != 0:
        raise ValueError(f"{name}: non-hierarchical arm cannot specify parent_burst={pb}")
    return s


for _arm_name in ARMS:
    validate_arm(_arm_name)


def cpu_max_str(spec: dict, parent: bool = False) -> str:
    if parent:
        pq = spec.get("parent_quota", PARENT_QUOTA_US)
        pp = spec.get("parent_period", PARENT_PERIOD_US)
        return f"max {pp}" if pq is None else f"{pq} {pp}"
    cq = spec["child_quota"]
    cp = spec["child_period"]
    return f"max {cp}" if cq is None else f"{cq} {cp}"


def predict_prop2_wall_us(work_us: float, quota_us: float, period_us: float, r0_us: float, tau0_us: float) -> dict:
    """Exact Proposition 2 (Eq. 2-3) wall-clock completion predictor for impulse W at state (r0, tau0)."""
    if quota_us >= period_us or quota_us <= 0:
        return {"r_init_us": work_us, "w0_us": 0.0, "n_barriers": 0, "t_pred_us": float(work_us)}
    if r0_us <= tau0_us:
        r_init = float(r0_us)
        w0 = float(tau0_us - r0_us)
    else:
        r_init = float(tau0_us + quota_us)
        w0 = float(period_us - quota_us)
    if work_us <= r_init:
        return {"r_init_us": r_init, "w0_us": w0, "n_barriers": 0, "t_pred_us": float(work_us)}
    extra_periods = max(0, math.ceil((work_us - r_init) / quota_us - 1.0))
    t_pred = work_us + w0 + extra_periods * (period_us - quota_us)
    return {"r_init_us": r_init, "w0_us": w0, "n_barriers": 1 + extra_periods, "t_pred_us": float(t_pred)}


def predict_cor1_finite_wave_us(
    w_burst_us: float,
    t_arr_us: float,
    quota_us: float,
    period_us: float,
    r0_us: float,
    tau0_us: float,
) -> dict:
    """Exact Corollary 1 (Eq. 4) supply-backlog completion predictor over finite arrival wave [0, t_arr]."""
    if quota_us >= period_us or quota_us <= 0:
        return {"t_pred_us": float(max(w_burst_us, t_arr_us)), "alpha": w_burst_us / max(t_arr_us, 1.0)}
    alpha = w_burst_us / max(t_arr_us, 1.0)
    if alpha >= 1.0:
        p2 = predict_prop2_wall_us(w_burst_us, quota_us, period_us, r0_us, tau0_us)
        p2["alpha"] = alpha
        return p2
    # Discrete event scan over arrival [0, t_arr] vs piecewise linear supply S(t)
    dt = 50.0  # 50 us resolution
    t = 0.0
    backlog = 0.0
    rem_r = r0_us
    next_tick = tau0_us
    last_done = 0.0
    for _ in range(int(5_000_000 / dt)):
        arr_inc = (w_burst_us / max(t_arr_us, dt)) * dt if t < t_arr_us else 0.0
        backlog += arr_inc
        if backlog > 1e-6:
            avail = min(dt, rem_r, backlog)
            backlog -= avail
            rem_r -= avail
            if backlog <= 1e-6:
                last_done = t + avail
        t += dt
        if t + 1e-9 >= next_tick:
            rem_r = quota_us
            next_tick += period_us
        if t >= t_arr_us and backlog <= 1e-6:
            return {"t_pred_us": float(last_done if last_done > 0 else t_arr_us), "alpha": alpha}
    return {"t_pred_us": float(t), "alpha": alpha}


# 1-vCPU continuous microbenchmark + K_burst
MICRO1_SPEC = {
    "suite": "micro1",
    "arms": ["H5", "H5_Bc", "H5_Bpc", "H10_Bpc", "H25_Bpc", "H50", "S5_B", "free"],
    "blocks": 5,
    "warmup_ms": 2000,
    "run_ms": 10000,
    "thresh_us": 200,
}

# Round 13 Track Registry
TRACK_SPECS = {
    # A.1 / R1-2 / R1-3: Kernel burst write-order matrix + matched scheduler dispatch/context-switch telemetry
    "K_burst": {
        "kind": "kernel_micro",
        "arms": ["H5", "H25", "H50", "H100"],
        "blocks": 4,
        "warmup_ms": 1000,
        "run_ms": 8000,
        "thresh_us": 200,
    },
    # A.2 / R1-1: Theoretical vs measured prediction error E_model across periods, phases, and burst waves
    "M_model": {
        "kind": "model_val",
        "periods_us": [5000, 10000, 25000, 50000, 100000],
        "quota_ratio": 0.51,
        "impulse_work_us": [10000, 20000, 35000],
        "phases_frac": [0.0, 0.5],  # aligned tick (r0=Q,tau0=P) vs mid-period remaining slice
        "wave_arms": ["H5", "H25", "H50", "H100"],
        "blocks": 4,
        "wave_warm_s": 2,
        "wave_meas_s": 8,
    },
    # B.4 / R1-4: Quota & parent period parameter sensitivity beyond 50%/51%
    "Q_sens": {
        "kind": "app",
        "workload": "redis_lua",
        "tuples": [
            ("P50C50_100", 50000, 100000, 0.50),
            ("P80C40_100", 80000, 100000, 0.40),
            ("P50C51_50", 25000, 50000, 0.51),
            ("P60C51_100", 60000, 100000, 0.51),
        ],
        "periods_us": [5000, 25000, 100000],
        "blocks": 4,
        "warm_burst_s": 2,
        "burst_s": 10,
        "warm_closed_s": 2,
        "closed_s": 8,
        "arrival": "periodic_200ms",
    },
    # B.5: Burst size ratio W_burst / Q_c sweep at fixed unit work
    "W_ratio": {
        "kind": "app",
        "workload": "redis_lua",
        "reqs_per_frame": [100, 250, 450, 600, 800],
        "arms": ["H5", "H10", "H25", "H50", "H100"],
        "blocks": 4,
        "warm_burst_s": 2,
        "burst_s": 10,
        "arrival": "periodic_200ms",
    },
    # B.6 / R1-4: Multi-child sibling cgroups sharing a constrained parent cgroup
    "H_sib": {
        "kind": "sibling",
        "workload": "redis_lua",
        "parent_quota_us": 60000,
        "parent_period_us": 100000,
        "childA_ratio": 0.35,
        "childB_ratio": 0.35,
        "childA_periods_us": [5000, 25000, 100000],
        "sibling_modes": ["none", "cont_H5", "cont_H100"],
        "blocks": 4,
        "warm_burst_s": 2,
        "burst_s": 10,
        "warm_closed_s": 2,
        "closed_s": 8,
    },
    # R2-2: Mixed memory-access HTTP + native Redis list mix
    "B_mix": {
        "kind": "app_mix",
        "workloads": ["http_mem", "redis_mix"],
        "arms": ["H5", "H25_Bpc", "H50", "H100"],
        "blocks": 6,
        "warm_burst_s": 3,
        "burst_s": 12,
        "warm_closed_s": 2,
        "closed_s": 10,
        "arrival": "periodic_200ms",
    },
    # R3-2 / R3-3 / B.7: Live online deployment of rate/occupancy-decoupled controller (D = 45 s so 0.4 s < 0.01*45 s)
    "C_live_rate": {
        "kind": "control_live",
        "workload": "redis_lua",
        "arms": ["H5", "H100", "APC_400ms", "APC_rate_2w", "APC_rate_1w"],
        "blocks": 4,
        "warm_s": 4,
        "stage_s": 45,
        "arrival": "periodic_200ms",
    },
}


def build_micro1_plan(blocks: int | None = None, seed: int = 13001) -> list[dict]:
    rng = random.Random(seed)
    n_blk = MICRO1_SPEC["blocks"] if blocks is None else blocks
    arms = list(MICRO1_SPEC["arms"])
    plan = []
    for b in range(n_blk):
        order_arms = list(arms)
        rng.shuffle(order_arms)
        for order, arm in enumerate(order_arms):
            plan.append({
                "track": "micro1",
                "block": b,
                "order": order,
                "arm": arm,
                "warmup_ms": MICRO1_SPEC["warmup_ms"],
                "run_ms": MICRO1_SPEC["run_ms"],
                "thresh_us": MICRO1_SPEC["thresh_us"],
                "seed": rng.randrange(1 << 30),
            })
    return plan


def build_track_plan(track: str, blocks: int | None = None, seed_base: int = 13100) -> list[dict]:
    spec = TRACK_SPECS[track]
    n_blk = spec["blocks"] if blocks is None else blocks
    rng = random.Random(seed_base + sum(ord(c) for c in track))
    plan: list[dict] = []

    if track == "K_burst":
        for b in range(n_blk):
            arms = list(spec["arms"])
            rng.shuffle(arms)
            for order, arm in enumerate(arms):
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "arm": arm,
                    "warmup_ms": spec["warmup_ms"],
                    "run_ms": spec["run_ms"],
                    "thresh_us": spec["thresh_us"],
                })
        return plan

    if track == "M_model":
        for b in range(n_blk):
            imp_combos = [
                (p_us, w_us, ph)
                for p_us in spec["periods_us"]
                for w_us in spec["impulse_work_us"]
                for ph in spec["phases_frac"]
            ]
            rng.shuffle(imp_combos)
            wave_arms = list(spec["wave_arms"])
            rng.shuffle(wave_arms)
            plan.append({
                "track": track,
                "block": b,
                "impulses": imp_combos,
                "wave_arms": wave_arms,
                "offset_us": rng.randrange(100000),
                "jitter_seed": b * 977 + 13,
                "warm_s": spec["wave_warm_s"],
                "meas_s": spec["wave_meas_s"],
            })
        return plan

    if track == "Q_sens":
        for b in range(n_blk):
            combos = [
                (t_name, pq, pp, cr, cp)
                for (t_name, pq, pp, cr) in spec["tuples"]
                for cp in spec["periods_us"]
            ]
            rng.shuffle(combos)
            offset_us = rng.randrange(100000)
            for order, (t_name, pq, pp, cr, cp) in enumerate(combos):
                cq = int(round(cp * cr))
                arm_label = f"{t_name}_P{cp // 1000}"
                arm_spec = make_arm(cq, cp, child_burst=0, parent_quota=pq, parent_period=pp, parent_burst=0)
                validate_arm(arm_label, arm_spec)
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "tuple_name": t_name,
                    "arm": arm_label,
                    "arm_spec": arm_spec,
                    "workload": spec["workload"],
                    "arrival": spec["arrival"],
                    "warm_burst_s": spec["warm_burst_s"],
                    "burst_s": spec["burst_s"],
                    "warm_closed_s": spec["warm_closed_s"],
                    "closed_s": spec["closed_s"],
                    "offset_us": offset_us,
                    "jitter_seed": b * 991 + 29,
                })
        return plan

    if track == "W_ratio":
        for b in range(n_blk):
            combos = [(rpf, arm) for rpf in spec["reqs_per_frame"] for arm in spec["arms"]]
            rng.shuffle(combos)
            offset_us = rng.randrange(100000)
            for order, (rpf, arm) in enumerate(combos):
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "reqs_per_frame": rpf,
                    "arm": arm,
                    "workload": spec["workload"],
                    "arrival": spec["arrival"],
                    "warm_burst_s": spec["warm_burst_s"],
                    "burst_s": spec["burst_s"],
                    "offset_us": offset_us,
                    "jitter_seed": b * 983 + rpf,
                })
        return plan

    if track == "H_sib":
        for b in range(n_blk):
            combos = [(p_a, sm) for p_a in spec["childA_periods_us"] for sm in spec["sibling_modes"]]
            rng.shuffle(combos)
            offset_us = rng.randrange(100000)
            for order, (p_a, sm) in enumerate(combos):
                arm_label = f"A{p_a // 1000}_{sm}"
                q_a = int(round(p_a * spec["childA_ratio"]))
                spec_a = make_arm(q_a, p_a, child_burst=0, parent_quota=spec["parent_quota_us"], parent_period=spec["parent_period_us"])
                validate_arm(arm_label, spec_a)
                p_b = 5000 if sm == "cont_H5" else 100000
                q_b = int(round(p_b * spec["childB_ratio"]))
                spec_b = make_arm(q_b, p_b, child_burst=0, parent_quota=spec["parent_quota_us"], parent_period=spec["parent_period_us"])
                validate_arm(f"{arm_label}_B", spec_b)
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "arm": arm_label,
                    "sibling_mode": sm,
                    "period_a_us": p_a,
                    "period_b_us": p_b,
                    "spec_a": spec_a,
                    "spec_b": spec_b,
                    "parent_quota_us": spec["parent_quota_us"],
                    "parent_period_us": spec["parent_period_us"],
                    "workload": spec["workload"],
                    "warm_burst_s": spec["warm_burst_s"],
                    "burst_s": spec["burst_s"],
                    "warm_closed_s": spec["warm_closed_s"],
                    "closed_s": spec["closed_s"],
                    "offset_us": offset_us,
                    "jitter_seed": b * 967 + 41,
                })
        return plan

    if track == "B_mix":
        for b in range(n_blk):
            combos = [(wl, arm) for wl in spec["workloads"] for arm in spec["arms"]]
            rng.shuffle(combos)
            offset_us = rng.randrange(100000)
            for order, (wl, arm) in enumerate(combos):
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "workload": wl,
                    "arm": arm,
                    "arrival": spec["arrival"],
                    "warm_burst_s": spec["warm_burst_s"],
                    "burst_s": spec["burst_s"],
                    "warm_closed_s": spec["warm_closed_s"],
                    "closed_s": spec["closed_s"],
                    "offset_us": offset_us,
                    "jitter_seed": b * 953 + 7,
                })
        return plan

    if track == "C_live_rate":
        starts = ["burst", "closed"] * ((n_blk + 1) // 2)
        starts = starts[:n_blk]
        rng.shuffle(starts)
        for b in range(n_blk):
            arms = list(spec["arms"])
            rng.shuffle(arms)
            offset_us = rng.randrange(100000)
            for order, arm in enumerate(arms):
                first = starts[b]
                second = "closed" if first == "burst" else "burst"
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "workload": spec["workload"],
                    "arm": arm,
                    "arrival": spec["arrival"],
                    "stages": [first, second, first, second],
                    "stage_s": spec["stage_s"],
                    "warm_s": spec["warm_s"],
                    "offset_us": offset_us,
                    "jitter_seed": rng.randrange(1 << 30),
                })
        return plan

    raise ValueError(f"Unknown Round 13 track: {track}")
