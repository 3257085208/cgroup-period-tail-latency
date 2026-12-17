"""Round 14 experimental arms and deterministic two-track protocol plans:
- C_ablation: 6 blocks x 5 arms (H5, H100, APC_rate_only, APC_slot_only, APC_combined)
  across 3 regimes (periodic 3000 RPS burst, 3000 RPS Poisson, closed saturation).
- C_live_10:  10 blocks x 4 arms (H5, H100, APC_rate_1w, APC_rate_2w)
  across 4 alternating burst/closed 45s stages (independent LEC-069 & LEC-058 validation).
"""

from __future__ import annotations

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
    "H100": make_arm(51000, 100000),
    # Live multi-window controls (C_live_10)
    "APC_rate_1w": make_arm(2550, 5000, controller="apc_rate_1w"),
    "APC_rate_2w": make_arm(2550, 5000, controller="apc_rate_2w"),
    # Classifier feature-ablation controls (C_ablation)
    "APC_rate_only": make_arm(2550, 5000, controller="apc_rate_only"),
    "APC_slot_only": make_arm(2550, 5000, controller="apc_slot_only"),
    "APC_combined": make_arm(2550, 5000, controller="apc_combined"),
}

APC_RATE_CFG = {
    "window_ms": 400,
    "n_slots": 20,  # 20 ms observation sub-slots inside 400 ms control window
    "fixed": "H5",
    "candidates": ["H5", "H100"],
    "burst_max_active_frac": 0.72,
    "closed_min_active_frac": 0.85,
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


TRACK_SPECS = {
    "C_ablation": {
        "kind": "live_control",
        "blocks": 6,
        "arms": ["H5", "H100", "APC_rate_only", "APC_slot_only", "APC_combined"],
        "rotations": [
            ["burst", "poisson_3k", "closed"],
            ["poisson_3k", "closed", "burst"],
            ["closed", "burst", "poisson_3k"],
        ],
        "workload": "redis_lua",
        "arrival": "burst_poisson3k_closed",
        "poisson_rps": 3000.0,
        "stage_s": 45.0,
        "warm_s": 5.0,
    },
    "C_live_10": {
        "kind": "live_control",
        "blocks": 10,
        "arms": ["H5", "H100", "APC_rate_1w", "APC_rate_2w"],
        "workload": "redis_lua",
        "arrival": "periodic_200ms",
        "poisson_rps": 3000.0,
        "stage_s": 45.0,
        "warm_s": 5.0,
    },
}


def build_track_plan(track: str, seed: int = 202614, blocks: int | None = None) -> list[dict]:
    if track not in TRACK_SPECS:
        raise ValueError(f"Unknown Round 14 track: {track}")
    spec = TRACK_SPECS[track]
    rng = random.Random(f"{seed}:{track}")
    n_blk = spec["blocks"] if blocks is None else blocks
    plan: list[dict] = []

    if track == "C_ablation":
        rots = spec["rotations"]
        stage_orders = [rots[i % len(rots)] for i in range(n_blk)]
        rng.shuffle(stage_orders)
        for b in range(n_blk):
            arms = list(spec["arms"])
            rng.shuffle(arms)
            offset_us = rng.randrange(100000)
            for order, arm in enumerate(arms):
                plan.append({
                    "track": track,
                    "block": b,
                    "order": order,
                    "workload": spec["workload"],
                    "arm": arm,
                    "arrival": spec["arrival"],
                    "poisson_rps": spec["poisson_rps"],
                    "stages": list(stage_orders[b]),
                    "stage_s": spec["stage_s"],
                    "warm_s": spec["warm_s"],
                    "offset_us": offset_us,
                    "jitter_seed": rng.randrange(1 << 30),
                })
        return plan

    # C_live_10: balanced alternating burst <-> closed 4-stage runs
    starts = ["burst", "closed"] * ((n_blk + 1) // 2)
    starts = starts[:n_blk]
    rng.shuffle(starts)
    for b in range(n_blk):
        arms = list(spec["arms"])
        rng.shuffle(arms)
        offset_us = rng.randrange(100000)
        first = starts[b]
        second = "closed" if first == "burst" else "burst"
        for order, arm in enumerate(arms):
            plan.append({
                "track": track,
                "block": b,
                "order": order,
                "workload": spec["workload"],
                "arm": arm,
                "arrival": spec["arrival"],
                "poisson_rps": spec["poisson_rps"],
                "stages": [first, second, first, second],
                "stage_s": spec["stage_s"],
                "warm_s": spec["warm_s"],
                "offset_us": offset_us,
                "jitter_seed": rng.randrange(1 << 30),
            })
    return plan
