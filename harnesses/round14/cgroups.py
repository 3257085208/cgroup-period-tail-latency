"""Round 13 Linux cgroup v2 hierarchy, kernel burst write-order/runtime probes,
sibling cgroups, scheduler telemetry (/proc/<pid>/sched + cpu.stat), and host safety gates.
"""

from __future__ import annotations

import contextlib
import json
import os
import platform
import shutil
import signal
import subprocess
import time
from pathlib import Path

from protocol import ARMS, PARENT_CPU_MAX, cpu_max_str, validate_arm

IGNORED_PROCS = {
    "systemd", "init", "kthreadd", "sshd", "bash", "sh", "zsh", "dash", "tmux",
    "screen", "python3", "python", "sudo", "su", "login", "agetty", "cron",
    "rsyslogd", "dbus-daemon", "systemd-journald", "systemd-udevd", "systemd-logind",
    "systemd-resolved", "systemd-timesyncd", "chronyd", "dhclient", "NetworkManager",
    "qemu-ga", "waagent", "irqbalance", "acpid", "unattended-upgr", "ps",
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


def read_proc_sched_stats(pid: int) -> dict[str, int | float | None]:
    """Read context switches and runqueue wait telemetry from /proc/<pid>/status & /proc/<pid>/sched."""
    out: dict[str, int | float | None] = {
        "voluntary_ctxt_switches": None,
        "nonvoluntary_ctxt_switches": None,
        "sched_nr_switches": None,
        "sched_wait_sum_ms": None,
        "sched_wait_count": None,
        "sched_sum_exec_ms": None,
    }
    try:
        for ln in Path(f"/proc/{pid}/status").read_text(encoding="utf-8").splitlines():
            if ln.startswith("voluntary_ctxt_switches:"):
                out["voluntary_ctxt_switches"] = int(ln.split(":", 1)[1].strip())
            elif ln.startswith("nonvoluntary_ctxt_switches:"):
                out["nonvoluntary_ctxt_switches"] = int(ln.split(":", 1)[1].strip())
    except OSError:
        pass
    try:
        for ln in Path(f"/proc/{pid}/sched").read_text(encoding="utf-8").splitlines():
            if ":" not in ln:
                continue
            k, v = [x.strip() for x in ln.split(":", 1)]
            if k == "nr_switches":
                out["sched_nr_switches"] = int(float(v))
            elif k == "se.statistics.wait_sum":
                out["sched_wait_sum_ms"] = float(v)
            elif k == "se.statistics.wait_count":
                out["sched_wait_count"] = int(float(v))
            elif k == "se.sum_exec_runtime":
                out["sched_sum_exec_ms"] = float(v)
    except (OSError, ValueError):
        pass
    return out


def validate_delegated_subtree(root: Path) -> Path:
    root = root.resolve()
    cgroup_base = Path("/sys/fs/cgroup")
    if root == cgroup_base or cgroup_base not in root.parents:
        raise RuntimeError(f"DELEGATED_SUBTREE must be inside /sys/fs/cgroup (!= root), got {root}")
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
def cgroup_context(
    subtree_root: Path | None,
    arm_name: str,
    arm_spec: dict | None = None,
    study_name: str = "study13",
):
    """Create isolated parent/child or single-level cgroup hierarchy for one run."""
    spec = validate_arm(arm_name, spec=arm_spec)
    if subtree_root is None:
        yield {"parent": None, "child": None, "spec": spec}
        return

    root = validate_delegated_subtree(subtree_root)
    parent = root / study_name
    parent.mkdir()
    try:
        if spec.get("hierarchical", True):
            set_checked(parent / "cpu.max", cpu_max_str(spec, parent=True))
            burst_p = parent / "cpu.max.burst"
            if burst_p.exists():
                set_checked(burst_p, str(spec["parent_burst"]))
            elif spec["parent_burst"] != 0:
                raise RuntimeError("cpu.max.burst unavailable on parent cgroup")
            (parent / "cgroup.subtree_control").write_text("+cpu\n", encoding="utf-8")
            child = parent / "service"
            child.mkdir()
            try:
                set_checked(child / "cpu.max", cpu_max_str(spec, parent=False))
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
            set_checked(parent / "cpu.max", cpu_max_str(spec, parent=False))
            burst_c = parent / "cpu.max.burst"
            if burst_c.exists():
                set_checked(burst_c, str(spec["child_burst"]))
            elif spec["child_burst"] != 0:
                raise RuntimeError("cpu.max.burst unavailable on non-hierarchical cgroup")
            yield {"parent": None, "child": parent, "spec": spec}
    finally:
        _kill_cgroup_procs(parent)
        parent.rmdir()


@contextlib.contextmanager
def sibling_cgroup_context(
    subtree_root: Path | None,
    spec_a: dict,
    spec_b: dict,
    study_name: str = "study13_sib",
):
    """Create a shared parent cgroup hosting two sibling child cgroups (childA & childB)."""
    if subtree_root is None:
        yield {"parent": None, "child_a": None, "child_b": None}
        return
    root = validate_delegated_subtree(subtree_root)
    parent = root / study_name
    parent.mkdir()
    try:
        set_checked(parent / "cpu.max", cpu_max_str(spec_a, parent=True))
        if (parent / "cpu.max.burst").exists():
            set_checked(parent / "cpu.max.burst", str(spec_a.get("parent_burst", 0)))
        (parent / "cgroup.subtree_control").write_text("+cpu\n", encoding="utf-8")
        ca = parent / "child_a"
        cb = parent / "child_b"
        ca.mkdir()
        cb.mkdir()
        try:
            set_checked(ca / "cpu.max", cpu_max_str(spec_a, parent=False))
            set_checked(cb / "cpu.max", cpu_max_str(spec_b, parent=False))
            if (ca / "cpu.max.burst").exists():
                set_checked(ca / "cpu.max.burst", str(spec_a.get("child_burst", 0)))
            if (cb / "cpu.max.burst").exists():
                set_checked(cb / "cpu.max.burst", str(spec_b.get("child_burst", 0)))
            yield {"parent": parent, "child_a": ca, "child_b": cb}
        finally:
            _kill_cgroup_procs(ca)
            _kill_cgroup_procs(cb)
            ca.rmdir()
            cb.rmdir()
    finally:
        _kill_cgroup_procs(parent)
        parent.rmdir()


def switch_child_arm(ctx: dict, target_arm: str) -> int:
    spec = validate_arm(target_arm)
    child = ctx["child"]
    t0 = time.monotonic_ns()
    if child is not None:
        set_checked(child / "cpu.max", cpu_max_str(spec, parent=False))
        if (child / "cpu.max.burst").exists():
            set_checked(child / "cpu.max.burst", str(spec["child_burst"]))
    return time.monotonic_ns() - t0


def add_pid_to_cgroup(ctx: dict, pid: int, key: str = "child") -> None:
    cg = ctx.get(key)
    if cg is not None:
        (cg / "cgroup.procs").write_text(f"{pid}\n", encoding="utf-8")


def probe_burst_kernel_matrix(subtree_root: Path, micro_bin: Path | None = None) -> dict:
    """Verify cpu.max.burst write-order validation (Order A & Order B) and runtime B_effective across kernels."""
    root = validate_delegated_subtree(subtree_root)
    probe = root / "_r13_burst_matrix"
    probe.mkdir()
    out: dict = {
        "kernel_release": platform.release(),
        "kernel_version": platform.version(),
        "order_a_tests": [],
        "order_b_shrink_test": {},
        "runtime_effective_probe": {},
    }
    try:
        bpath = probe / "cpu.max.burst"
        cpath = probe / "cpu.max"
        if not bpath.exists():
            out["supported"] = False
            out["reason"] = "cpu.max.burst file missing"
            return out
        out["supported"] = True

        # Order A: write quota first ("5000 10000"), then probe burst = Q_c, Q_c+1, P_c
        set_checked(cpath, "5000 10000")
        for label, bval in [("eq_quota", 5000), ("quota_plus_1", 5001), ("eq_period", 10000)]:
            status = "accepted"
            err_msg = ""
            try:
                bpath.write_text(f"{bval}\n", encoding="utf-8")
            except OSError as e:
                status = f"errno_{e.errno}"
                err_msg = str(e)
            out["order_a_tests"].append({
                "label": label,
                "cpu_max": "5000 10000",
                "write_burst": bval,
                "status": status,
                "readback_burst": bpath.read_text(encoding="utf-8").strip(),
                "error": err_msg,
            })
        set_checked(bpath, "0")

        # Order B: write large quota+burst ("25000 50000", burst=25000), then attempt shrink cpu.max="5000 10000"
        set_checked(cpath, "25000 50000")
        set_checked(bpath, "25000")
        shrink_status = "accepted"
        shrink_err = ""
        try:
            cpath.write_text("5000 10000\n", encoding="utf-8")
        except OSError as e:
            shrink_status = f"errno_{e.errno}"
            shrink_err = str(e)
        out["order_b_shrink_test"] = {
            "initial_cpu_max": "25000 50000",
            "initial_burst": 25000,
            "shrink_target": "5000 10000",
            "status": shrink_status,
            "readback_cpu_max": cpath.read_text(encoding="utf-8").strip(),
            "readback_burst": bpath.read_text(encoding="utf-8").strip(),
            "error": shrink_err,
        }
        # Clean reset
        bpath.write_text("0\n", encoding="utf-8")
        cpath.write_text("max 100000\n", encoding="utf-8")

        # Order C: Runtime effective burst probe using trickle -> spin micro_work
        if micro_bin is not None and micro_bin.exists():
            runtime_rows = {}
            for cfg_name, q_str, b_str in [("baseline_b0", "2550 5000", "0"), ("burst_bq", "2550 5000", "2550")]:
                set_checked(bpath, "0")
                set_checked(cpath, q_str)
                set_checked(bpath, b_str)
                pre_st = read_cpu_stat(probe)
                cmd = [
                    str(micro_bin),
                    "--mode", "burst_probe",
                    "--trickle-ms", "200",
                    "--trickle-us", "400",
                    "--trickle-period-us", "5000",
                    "--run-ms", "100",
                ]
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                (probe / "cgroup.procs").write_text(f"{proc.pid}\n", encoding="utf-8")
                so, se = proc.communicate(timeout=15)
                if proc.returncode != 0:
                    raise RuntimeError(f"burst_probe failed ({proc.returncode}): {se}")
                post_st = read_cpu_stat(probe)
                runtime_rows[cfg_name] = {
                    "worker": json.loads(so.strip()),
                    "cg_delta": {k: post_st.get(k, 0) - pre_st.get(k, 0) for k in ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec", "nr_bursts", "burst_usec")},
                }
            out["runtime_effective_probe"] = runtime_rows
        return out
    finally:
        _kill_cgroup_procs(probe)
        try:
            (probe / "cpu.max.burst").write_text("0\n", encoding="utf-8")
        except Exception:
            pass
        probe.rmdir()


def get_host_telemetry() -> dict:
    """Collect hardware, cpufreq governor, NUMA, virtualization, scheduler, and proc/stat baselines."""
    cpu_model = "unknown"
    cpu_mhz = None
    try:
        for ln in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if (ln.startswith("model name") or ln.startswith("Model") or ln.startswith("Processor")) and cpu_model == "unknown":
                cpu_model = ln.split(":", 1)[1].strip()
            elif ln.startswith("cpu MHz") and cpu_mhz is None:
                cpu_mhz = float(ln.split(":", 1)[1].strip())
    except OSError:
        pass

    gov = None
    gov_p = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    if gov_p.exists():
        try:
            gov = gov_p.read_text(encoding="utf-8").strip()
        except OSError:
            pass

    numa_nodes = len(list(Path("/sys/devices/system/node").glob("node[0-9]*"))) if Path("/sys/devices/system/node").exists() else 1

    virt = "unknown"
    sdv = shutil.which("systemd-detect-virt")
    if sdv:
        try:
            r = subprocess.run([sdv], capture_output=True, text=True, timeout=3)
            virt = r.stdout.strip() or ("none" if r.returncode != 0 else "unknown")
        except Exception:
            pass

    krel = platform.release()
    try:
        parts = krel.split("-", 1)[0].split(".")
        maj, min_ = int(parts[0]), int(parts[1])
        sched_family = "EEVDF" if (maj, min_) >= (6, 6) else "CFS"
    except Exception:
        sched_family = "unknown"

    lscpu_out = None
    lscpu_bin = shutil.which("lscpu")
    if lscpu_bin:
        try:
            lscpu_out = subprocess.check_output([lscpu_bin], text=True, timeout=3).strip()
            for ln in lscpu_out.splitlines():
                if ln.startswith("Model name:") and cpu_model == "unknown":
                    cpu_model = ln.split(":", 1)[1].strip()
                elif ln.startswith("Hypervisor vendor:") and virt in ("unknown", "none"):
                    virt = ln.split(":", 1)[1].strip()
        except Exception:
            pass

    return {
        "cpu_model": cpu_model,
        "cpu_mhz": cpu_mhz,
        "cpufreq_governor": gov,
        "numa_nodes": numa_nodes,
        "virtualization": virt,
        "scheduler_family": sched_family,
        "kernel_version_full": platform.version(),
        "lscpu": lscpu_out,
    }


def read_proc_stat_cpu() -> list[int]:
    for line in Path("/proc/stat").read_text(encoding="utf-8").splitlines():
        if line.startswith("cpu "):
            return [int(x) for x in line.split()[1:]]
    return []


def proc_stat_steal_idle(before: list[int], after: list[int]) -> tuple[float, float]:
    deltas = [b - a for a, b in zip(before, after)]
    tot = max(1, sum(deltas))
    idle_pct = 100.0 * (deltas[3] + (deltas[4] if len(deltas) > 4 else 0)) / tot
    steal_pct = 100.0 * (deltas[7] if len(deltas) > 7 else 0) / tot
    return round(idle_pct, 3), round(steal_pct, 3)


def check_live_host_safety(allow_busy: bool = False) -> dict:
    """Inspect /proc/loadavg, /proc/stat CPU steal/idle, and active workloads (excluding self & ps probe)."""
    load1, load5, load15 = (float(x) for x in Path("/proc/loadavg").read_text(encoding="utf-8").split()[:3])
    s1 = read_proc_stat_cpu()
    time.sleep(0.5)
    s2 = read_proc_stat_cpu()
    idle_pct, steal_pct = proc_stat_steal_idle(s1, s2)

    active_services = []
    my_pid = os.getpid()
    try:
        ps_out = subprocess.check_output(["ps", "-eo", "pid,ppid,pcpu,comm", "--no-headers"], text=True)
        for line in ps_out.splitlines():
            parts = line.split()
            if len(parts) < 4:
                continue
            pid, ppid, pcpu, comm = int(parts[0]), int(parts[1]), float(parts[2]), parts[3]
            if pid == my_pid or ppid == my_pid or comm in IGNORED_PROCS:
                continue
            if (
                comm in {"http_work", "micro_work", "containerd-shim"}
                or (comm in {"redis-server", "nginx", "postgres", "mysqld", "mariadbd", "dockerd"} and pcpu >= 1.5)
                or pcpu > 10.0
            ):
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
        "idle_pct": idle_pct,
        "steal_pct": steal_pct,
        "active_services": active_services,
        "reasons": reasons,
    }
