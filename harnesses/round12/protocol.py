"""Round 12 experimental arms, Linux cgroup v2 constraints, and deterministic plans."""

from __future__ import annotations

import random

# Parent limit (microseconds): 50% CPU over 100 ms period.
PARENT_CPU_MAX = "50000 100000"
PARENT_QUOTA_US = 50000
PARENT_PERIOD_US = 100000

# Child quota ratio = 51% (identical across H5..H100 so effective long-term capacity is fixed at min(50%, 51%) = 50%).
# S5 uses a single non-hierarchical level with 50% (2500 / 5000).
# Linux mainline enforces cpu.max.burst <= cpu.max quota. Every burst setting here is validated against this bound.
ARMS = {
    "H5": {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 0, "parent_burst": 0},
    "H5_Bc": {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 2550, "parent_burst": 0},
    "H5_Bpc": {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 2550, "parent_burst": 50000},
    "H10": {"hierarchical": True, "child_quota": 5100, "child_period": 10000, "child_burst": 0, "parent_burst": 0},
    "H10_Bpc": {"hierarchical": True, "child_quota": 5100, "child_period": 10000, "child_burst": 5100, "parent_burst": 50000},
    "H25": {"hierarchical": True, "child_quota": 12750, "child_period": 25000, "child_burst": 0, "parent_burst": 0},
    "H25_Bpc": {"hierarchical": True, "child_quota": 12750, "child_period": 25000, "child_burst": 12750, "parent_burst": 50000},
    "H50": {"hierarchical": True, "child_quota": 25500, "child_period": 50000, "child_burst": 0, "parent_burst": 0},
    "H50_Bpc": {"hierarchical": True, "child_quota": 25500, "child_period": 50000, "child_burst": 25500, "parent_burst": 50000},
    "H100": {"hierarchical": True, "child_quota": 51000, "child_period": 100000, "child_burst": 0, "parent_burst": 0},
    "S5": {"hierarchical": False, "child_quota": 2500, "child_period": 5000, "child_burst": 0, "parent_burst": 0},
    "S5_B": {"hierarchical": False, "child_quota": 2500, "child_period": 5000, "child_burst": 2500, "parent_burst": 0},
    "free": {"hierarchical": False, "child_quota": None, "child_period": 100000, "child_burst": 0, "parent_burst": 0},
    # Online adaptive policies (start at H5, switch H5 <-> H100)
    "APC_400ms": {"hierarchical": True, "child_quota": 2550, "child_period": 5000, "child_burst": 0, "parent_burst": 0, "controller": "apc_400ms"},
}

APC_CANDIDATES = ("H5", "H100")

# Sub-second hysteresis controller configuration for C_fast (400 ms = 2 x 200 ms burst frames; 2-window confirm = 0.8 s lag)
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


def validate_arm(name: str, spec: dict | None = None) -> dict:
    s = ARMS[name] if spec is None else spec
    q = s["child_quota"]
    p = s["child_period"]
    cb = s["child_burst"]
    pb = s["parent_burst"]
    if p <= 0:
        raise ValueError(f"{name}: period must be positive")
    if q is not None:
        if q <= 0 or q > p:
            raise ValueError(f"{name}: child quota {q} out of (0, {p}]")
        if cb < 0 or cb > q:
            raise ValueError(f"{name}: Linux requires child burst ({cb}) <= child quota ({q})")
    else:
        if cb != 0:
            raise ValueError(f"{name}: unthrottled arm must have child_burst=0")
    if s["hierarchical"]:
        if pb < 0 or pb > PARENT_QUOTA_US:
            raise ValueError(f"{name}: Linux requires parent burst ({pb}) <= parent quota ({PARENT_QUOTA_US})")
    elif pb != 0:
        raise ValueError(f"{name}: non-hierarchical arm cannot specify parent_burst={pb}")
    return s


for _arm_name in ARMS:
    validate_arm(_arm_name)


def cpu_max_str(spec: dict) -> str:
    if spec["child_quota"] is None:
        return f"max {spec['child_period']}"
    return f"{spec['child_quota']} {spec['child_period']}"


# Track definitions for micro1 (1-vCPU cross-ISA/kernel) and app2 (2-vCPU full mechanism/generalization)
MICRO1_SPEC = {
    "suite": "micro1",
    "arms": ["H5", "H5_Bc", "H5_Bpc", "H10_Bpc", "H25_Bpc", "H50", "S5_B", "free"],
    "blocks": 5,
    "warmup_ms": 2000,
    "run_ms": 10000,
    "thresh_us": 200,
}

TRACK_SPECS = {
    # A2: 1 ms cpu.stat throttling timeline + request correlation (Lua 10k)
    "A2": {
        "workload": "redis_lua",
        "arms": ["H5", "H5_Bpc", "H25_Bpc", "H50", "H100"],
        "blocks": 4,
        "warm_burst_s": 3,
        "burst_s": 10,
        "warm_closed_s": 0,
        "closed_s": 0,
        "arrival": "periodic_200ms",
        "sample_1ms": True,
    },
    # A3: cpu.max.burst factorial ablation across burst + closed (Lua 10k)
    "A3": {
        "workload": "redis_lua",
        "arms": ["H5", "H5_Bc", "H5_Bpc", "H10_Bpc", "H25_Bpc", "S5_B", "H50", "H100"],
        "blocks": 6,
        "warm_burst_s": 3,
        "burst_s": 12,
        "warm_closed_s": 2,
        "closed_s": 12,
        "arrival": "periodic_200ms",
        "sample_1ms": False,
    },
    # A1: Harmonic phase-lock vs randomized arrival phase jitter (+/- 50 ms)
    "A1": {
        "workload": "redis_lua",
        "arms": ["H5", "H50", "H100"],
        "arrivals": ["periodic_200ms", "jitter_200ms_pm50ms"],
        "blocks": 8,
        "warm_burst_s": 3,
        "burst_s": 15,
        "warm_closed_s": 0,
        "closed_s": 0,
        "sample_1ms": False,
    },
    # B1: Native non-Lua Redis SORT workload across burst + closed
    "B1": {
        "workload": "redis_sort",
        "arms": ["H5", "H25_Bpc", "H50", "H100"],
        "blocks": 8,
        "warm_burst_s": 3,
        "burst_s": 15,
        "warm_closed_s": 2,
        "closed_s": 12,
        "arrival": "periodic_200ms",
        "sample_1ms": False,
    },
    # B4: Standalone compiled C epoll HTTP/1.1 JSON+SHA256 microservice
    "B4": {
        "workload": "http_c",
        "arms": ["H5", "H25_Bpc", "H50", "H100"],
        "blocks": 8,
        "warm_burst_s": 3,
        "burst_s": 15,
        "warm_closed_s": 2,
        "closed_s": 12,
        "arrival": "periodic_200ms",
        "sample_1ms": False,
    },
    # C_fast: 400 ms sub-second control-window adaptive replay + passive burst arm against fixed H5/H100
    "C_fast": {
        "workload": "redis_lua",
        "arms": ["H5", "H100", "H25_Bpc", "APC_400ms"],
        "blocks": 6,
        "warm_s": 4,
        "stage_s": 30,
        "arrival": "periodic_200ms",
        "sample_1ms": False,
    },
}


def build_micro1_plan(blocks: int | None = None, seed: int = 12001) -> list[dict]:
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


def build_track_plan(track: str, blocks: int | None = None, seed_base: int = 12100) -> list[dict]:
    spec = TRACK_SPECS[track]
    n_blk = spec["blocks"] if blocks is None else blocks
    rng = random.Random(seed_base + sum(ord(c) for c in track))
    plan = []

    if track == "C_fast":
        starts = ["burst", "closed"] * ((n_blk + 1) // 2)
        starts = starts[:n_blk]
        rng.shuffle(starts)
        for b in range(n_blk):
            order_arms = list(spec["arms"])
            rng.shuffle(order_arms)
            offset_us = rng.randrange(100000)
            for order, arm in enumerate(order_arms):
                first = starts[b]
                second = "closed" if first == "burst" else "burst"
                plan.append({
                    "track": track,
                    "workload": spec["workload"],
                    "block": b,
                    "order": order,
                    "arm": arm,
                    "arrival": spec["arrival"],
                    "stages": [first, second, first, second],
                    "stage_s": spec["stage_s"],
                    "warm_s": spec["warm_s"],
                    "offset_us": offset_us,
                    "jitter_seed": rng.randrange(1 << 30),
                    "sample_1ms": False,
                })
        return plan

    for b in range(n_blk):
        if track == "A1":
            combos = [(arm, arr) for arm in spec["arms"] for arr in spec["arrivals"]]
        else:
            combos = [(arm, spec["arrival"]) for arm in spec["arms"]]
        rng.shuffle(combos)
        offset_us = rng.randrange(100000)
        for order, (arm, arr) in enumerate(combos):
            plan.append({
                "track": track,
                "workload": spec["workload"],
                "block": b,
                "order": order,
                "arm": arm,
                "arrival": arr,
                "warm_burst_s": spec["warm_burst_s"],
                "burst_s": spec["burst_s"],
                "warm_closed_s": spec["warm_closed_s"],
                "closed_s": spec["closed_s"],
                "offset_us": offset_us,
                "jitter_seed": b * 997 + (17 if arr.startswith("jitter") else 0),
                "sample_1ms": spec["sample_1ms"],
            })
    return plan
