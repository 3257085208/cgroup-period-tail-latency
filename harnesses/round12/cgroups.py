"""Linux cgroup v2 hierarchy management, cpu.stat 1 ms sampling, and host safety checks."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import threading
import time
from pathlib import Path

from protocol import ARMS, PARENT_CPU_MAX, cpu_max_str, validate_arm

IGNORED_PROCS = {
    "systemd", "init", "kthreadd", "sshd", "bash", "sh", "zsh", "dash", "tmux",
    "screen", "python3", "python", "sudo", "su", "login", "agetty", "cron",
    "rsyslogd", "dbus-daemon", "systemd-journald", "systemd-udevd", "systemd-logind",
    "systemd-resolved", "systemd-timesyncd", "chronyd", "dhclient", "NetworkManager",
    "qemu-ga", "waagent", "irqbalance", "acpid", "unattended-upgr",
}


def set_checked(path: Path, value: str) -> None:
    path.write_text(f"{value}\n", encoding="utf-8")
    got = path.read_text(encoding="utf-8").strip()
    if got != value:
        raise RuntimeError(f"cgroup write readback mismatch on {path}: wrote {value!r}, got {got!r}")


def read_cpu_stat(cgroup_dir: Path) -> dict[str, int]:
    out = {}
    for line in (cgroup_dir / "cpu.stat").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2:
            out[parts[0]] = int(parts[1])
    return out


def validate_delegated_subtree(root: Path) -> Path:
    root = root.resolve()
    cgroup_base = Path("/sys/fs/cgroup")
    if root == cgroup_base or cgroup_base not in root.parents:
        raise RuntimeError(f"DELEGATED_SUBTREE must be a dedicated subtree inside /sys/fs/cgroup, got {root}")
    if not root.is_dir():
        raise RuntimeError(f"DELEGATED_SUBTREE does not exist: {root}")
    ctrl_file = root / "cgroup.subtree_control"
    if not ctrl_file.exists():
        raise RuntimeError(f"cgroup v2 subtree_control missing at {ctrl_file}")
    ctrls = ctrl_file.read_text(encoding="utf-8").split()
    if "cpu" not in ctrls:
        raise RuntimeError(f"'cpu' not enabled in {ctrl_file}: {ctrls}")
    leftovers = [p.name for p in root.iterdir() if p.is_dir()]
    if leftovers:
        raise RuntimeError(f"DELEGATED_SUBTREE must be empty before run; found: {leftovers}")
    return root


def _kill_cgroup_procs(cg: Path) -> None:
    procs_file = cg / "cgroup.procs"
    if not procs_file.exists():
        return
    for _ in range(5):
        pids = [int(x) for x in procs_file.read_text(encoding="utf-8").split() if x.strip()]
        if not pids:
            return
        for pid in pids:
            if pid == os.getpid():
                continue
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(0.05)


@contextlib.contextmanager
def cgroup_context(subtree_root: Path | None, arm_name: str, study_name: str = "study12"):
    """Create isolated parent/child or single-level cgroup hierarchy for one run."""
    spec = validate_arm(arm_name)
    if subtree_root is None:
        yield {"parent": None, "child": None, "spec": spec}
        return

    root = validate_delegated_subtree(subtree_root)
    parent = root / study_name
    parent.mkdir()
    try:
        if spec["hierarchical"]:
            set_checked(parent / "cpu.max", PARENT_CPU_MAX)
            burst_p = parent / "cpu.max.burst"
            if burst_p.exists():
                set_checked(burst_p, str(spec["parent_burst"]))
            elif spec["parent_burst"] != 0:
                raise RuntimeError("cpu.max.burst unavailable on parent cgroup")
            (parent / "cgroup.subtree_control").write_text("+cpu\n", encoding="utf-8")
            child = parent / "service"
            child.mkdir()
            try:
                set_checked(child / "cpu.max", cpu_max_str(spec))
                burst_c = child / "cpu.max.burst"
                if burst_c.exists():
                    set_checked(burst_c, str(spec["child_burst"]))
                elif spec["child_burst"] != 0:
                    raise RuntimeError("cpu.max.burst unavailable on child cgroup")
                yield {"parent": parent, "child": child, "spec": spec}
            finally:
                _kill_cgroup_procs(child)
                child.rmdir()
        else:
            set_checked(parent / "cpu.max", cpu_max_str(spec))
            burst_c = parent / "cpu.max.burst"
            if burst_c.exists():
                set_checked(burst_c, str(spec["child_burst"]))
            elif spec["child_burst"] != 0:
                raise RuntimeError("cpu.max.burst unavailable on non-hierarchical cgroup")
            yield {"parent": None, "child": parent, "spec": spec}
    finally:
        _kill_cgroup_procs(parent)
        parent.rmdir()


def switch_child_arm(ctx: dict, target_arm: str) -> int:
    """Dynamically update child cpu.max (keeping parent intact) and return actuation cost in ns."""
    spec = validate_arm(target_arm)
    child = ctx["child"]
    t0 = time.monotonic_ns()
    if child is not None:
        if ctx["parent"] is not None:
            got_p = (ctx["parent"] / "cpu.max").read_text(encoding="utf-8").strip()
            if got_p != PARENT_CPU_MAX:
                raise RuntimeError(f"parent cpu.max mutated unexpectedly: {got_p}")
        set_checked(child / "cpu.max", cpu_max_str(spec))
        if (child / "cpu.max.burst").exists():
            set_checked(child / "cpu.max.burst", str(spec["child_burst"]))
    return time.monotonic_ns() - t0


def add_pid_to_cgroup(ctx: dict, pid: int) -> None:
    child = ctx["child"]
    if child is not None:
        (child / "cgroup.procs").write_text(f"{pid}\n", encoding="utf-8")


def probe_burst_kernel_cap(subtree_root: Path) -> dict:
    """Empirically verify cpu.max.burst exists and kernel enforces burst <= quota."""
    root = validate_delegated_subtree(subtree_root)
    probe = root / "_r12_burst_probe"
    probe.mkdir()
    try:
        set_checked(probe / "cpu.max", "2550 5000")
        bpath = probe / "cpu.max.burst"
        if not bpath.exists():
            return {"supported": False, "reason": "cpu.max.burst file missing"}
        set_checked(bpath, "2550")
        exceeded_rejected = False
        try:
            bpath.write_text("2551\n", encoding="utf-8")
        except OSError:
            exceeded_rejected = True
        set_checked(bpath, "0")
        return {
            "supported": True,
            "quota_2550_accepted": True,
            "quota_plus_1_rejected_einval": exceeded_rejected,
        }
    finally:
        probe.rmdir()


def check_live_host_safety(allow_busy: bool = False) -> dict:
    """Inspect /proc/loadavg, /proc/stat CPU steal/idle, and active workloads."""
    load1, load5, load15 = (float(x) for x in Path("/proc/loadavg").read_text(encoding="utf-8").split()[:3])

    def _read_stat() -> list[int]:
        for line in Path("/proc/stat").read_text(encoding="utf-8").splitlines():
            if line.startswith("cpu "):
                return [int(x) for x in line.split()[1:]]
        return []

    s1 = _read_stat()
    time.sleep(0.5)
    s2 = _read_stat()
    deltas = [b - a for a, b in zip(s1, s2)]
    tot = max(1, sum(deltas))
    idle_pct = 100.0 * (deltas[3] + (deltas[4] if len(deltas) > 4 else 0)) / tot
    steal_pct = 100.0 * (deltas[7] if len(deltas) > 7 else 0) / tot

    # Detect active Redis / web / container services
    active_services = []
    try:
        ps_out = subprocess.check_output(["ps", "-eo", "pid,pcpu,comm", "--no-headers"], text=True)
        for line in ps_out.splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            pid, pcpu, comm = int(parts[0]), float(parts[1]), parts[2]
            if pid == os.getpid():
                continue
            if (
                comm in {"http_work", "micro_work", "containerd-shim"}
                or (comm in {"redis-server", "nginx", "postgres", "mysqld", "mariadbd", "dockerd"} and pcpu >= 1.5)
                or pcpu > 10.0
            ):
                if comm not in IGNORED_PROCS:
                    active_services.append({"pid": pid, "pcpu": pcpu, "comm": comm})
    except Exception:
        pass

    reasons = []
    if load1 > 0.35:
        reasons.append(f"load1={load1:.2f} > 0.35")
    if steal_pct > 2.0:
        reasons.append(f"steal_pct={steal_pct:.2f}% > 2.0%")
    if idle_pct < 88.0:
        reasons.append(f"idle_pct={idle_pct:.1f}% < 88.0%")
    if active_services:
        reasons.append(f"active_services={active_services}")

    ok = (len(reasons) == 0) or allow_busy
    return {
        "ok": ok,
        "load1": load1,
        "load5": load5,
        "load15": load15,
        "idle_pct": round(idle_pct, 2),
        "steal_pct": round(steal_pct, 2),
        "active_services": active_services,
        "reasons": reasons,
    }


class CpuStatSampler:
    """Samples child (and optional parent) cpu.stat at ~1 ms resolution from CPU 1."""

    def __init__(self, child_dir: Path | None, parent_dir: Path | None, ref_ns: int, interval_s: float = 0.001) -> None:
        self.child_dir = child_dir
        self.parent_dir = parent_dir
        self.ref_ns = ref_ns
        self.interval_s = interval_s
        self.samples: list[tuple[int, int, int, int, int, int, int, int, int]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, pin_cpu: int | None = None) -> None:
        if self.child_dir is None:
            return
        self._thread = threading.Thread(target=self._run, args=(pin_cpu,), daemon=True)
        self._thread.start()

    def _run(self, pin_cpu: int | None) -> None:
        if pin_cpu is not None and hasattr(os, "sched_setaffinity"):
            try:
                os.sched_setaffinity(0, {pin_cpu})
            except OSError:
                pass
        c_stat = self.child_dir / "cpu.stat"
        p_stat = (self.parent_dir / "cpu.stat") if self.parent_dir is not None else None
        next_t = time.monotonic_ns()
        step_ns = int(self.interval_s * 1e9)
        while not self._stop.is_set():
            ts = time.monotonic_ns()
            try:
                cs = {}
                for ln in c_stat.read_text(encoding="utf-8").splitlines():
                    k, v = ln.split()
                    cs[k] = int(v)
                ps_thr, ps_us = 0, 0
                if p_stat is not None:
                    for ln in p_stat.read_text(encoding="utf-8").splitlines():
                        k, v = ln.split()
                        if k == "nr_throttled":
                            ps_thr = int(v)
                        elif k == "throttled_usec":
                            ps_us = int(v)
                self.samples.append((
                    ts - self.ref_ns,
                    cs.get("usage_usec", 0),
                    cs.get("nr_periods", 0),
                    cs.get("nr_throttled", 0),
                    cs.get("throttled_usec", 0),
                    cs.get("nr_bursts", 0),
                    cs.get("burst_usec", 0),
                    ps_thr,
                    ps_us,
                ))
            except OSError:
                break
            next_t += step_ns
            rem = (next_t - time.monotonic_ns()) / 1e9
            if rem > 0.0001:
                time.sleep(rem)
            else:
                next_t = time.monotonic_ns()

    def stop(self) -> list[tuple[int, int, int, int, int, int, int, int, int]]:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        return self.samples
