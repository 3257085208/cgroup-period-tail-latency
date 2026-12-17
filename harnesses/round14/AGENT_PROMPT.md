# Round 14 Execution SOP (`AGENT_PROMPT.md`)

Execute Round 14 cleanly on **only two 2-vCPU hosts: `LEC-069` and `LEC-058`** (in parallel). Round 14 runs the minimal targeted experiments needed for the final manuscript: `C_ablation` (`6` blocks, 3-regime equal-rate Poisson/burst/closed ablation) + `C_live_10` (`10`-block independent replication).

---

## 0. Hard Boundaries & Redlines

1. **Do NOT alter** `protocol.py`, `clients.py`, `cgroups.py`, `preflight.py`, `run_suite.py`, `evaluate.py`, `launch.py`, `test_r14.py`, `c_workers/*`, or any files in `v11/`, `v12/`, `v13/`, `round12/`, or `round13/`.
2. **Do NOT use `--allow-busy`**, `--skip-kit-check`, `--blocks` override, or `--scale-s` override on real runs. If preflight fails or reports busy host (`SKIP`), stop on that host and preserve its preflight JSON.
3. **Do NOT drop, filter, or selectively rerun individual blocks/arms.** Report all measured values honestly, including high `max_disp_p99_ms` or noise on `LEC-058`.
4. **Do NOT run** on `LEC-018`, `LEC-039`, `LEC-005`, unreachable nodes, bare-metal nodes, or newly rented servers. **NEVER touch `LEC-065`.**
5. **Do NOT force-push** (`git push --force`) and never push any file larger than `10.5 MiB` (GitHub web/push safety).
6. **Do NOT inject SSH keys, persistent cron jobs, packages, or global sysctl/governor changes** onto target nodes.

---

## 1. Local Kit Pull & Verification

```bash
git pull --ff-only origin master
cd manuscript/quota_periods/round14
sha256sum -c KIT.sha256          # All 13 kit files must report OK
python3 -B test_r14.py --quick   # Unit tests pass (0 failures)
# On a Linux x86_64/arm64 host with gcc, also run full E2E C11 mock suite:
python3 -B test_r14.py           # Full unit + E2E C11 mock + ZIP/SHA256 tests OK
```

---

## 2. Stage-0 Host Preflight (`LEC-069` & `LEC-058`)

On both `LEC-069` and `LEC-058` (Linux root / sudo):

1. Check `/tmp` has no stale `/tmp/r14_*` directories and create an empty delegated cgroup v2 subtree:
   ```bash
   sudo rm -rf /tmp/r14_*
   sudo mkdir -p /sys/fs/cgroup/r14_delegated
   echo "+cpu" | sudo tee /sys/fs/cgroup/cgroup.subtree_control >/dev/null
   echo "+cpu" | sudo tee /sys/fs/cgroup/r14_delegated/cgroup.subtree_control >/dev/null
   ```
   (Verify `/sys/fs/cgroup/r14_delegated` contains no child directories before starting.)
2. Run kit check + preflight on each node:
   ```bash
   sha256sum -c KIT.sha256
   sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r14_delegated \
     python3 -B preflight.py --out /tmp/r14_pre_LEC-069.json --strict
   ```
   (Replace `LEC-069` with `LEC-058` on the second host.)
   - Confirm `recommended_role == "2vcpu_app"` and `steal_pct == 0` / low `load1`.
   - If `recommended_role == "SKIP"`, save that JSON into `results/<NODE>/preflight_<NODE>.json` and STOP that node.

---

## 3. Parallel Production Execution

Run both nodes concurrently inside `tmux`/`nohup` sessions (`--trace-mode audit` keeps full traces for `block < 2`):

- **`LEC-069` (`C_ablation` + `C_live_10`, ~3h 15m):**
  ```bash
  sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r14_delegated \
    python3 -B launch.py --profile lec069 --trace-mode audit --out-dir results/LEC-069
  ```
- **`LEC-058` (`C_live_10`, ~2h 05m):**
  ```bash
  sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r14_delegated \
    python3 -B launch.py --profile lec058 --trace-mode audit --out-dir results/LEC-058
  ```

Monitor completion via `launch.log` and final `SHA256SUMS.txt` in `results/LEC-069/` and `results/LEC-058/`.

---

## 4. Verification, Node Cleanup, and Batched Push

1. On each host after `launch.py` finishes:
   ```bash
   (cd results/LEC-069 && sha256sum -c SHA256SUMS.txt)
   (cd results/LEC-058 && sha256sum -c SHA256SUMS.txt)
   ```
   Confirm every generated file inside `results/LEC-069` and `results/LEC-058` is `<= 10.5 MiB` (verify `MANIFEST.json` `"max_archive_bytes" <= 10500000`).
2. Clean up temporary directories and empty cgroups on both nodes:
   ```bash
   sudo rm -rf /tmp/r14_*
   sudo rmdir /sys/fs/cgroup/r14_delegated
   ```
3. Pull `results/LEC-069/` and `results/LEC-058/` back into `manuscript/quota_periods/round14/results/`, ensure no `__pycache__` directories exist anywhere in `round14/`, and write `manuscript/quota_periods/round14/results/ROUND14_STATUS.md` summarizing:
   - Exact kit commit SHA + `KIT.sha256` verification + `test_r14.py` status.
   - Preflight summary (`node`, `kernel`, `cpu_model`, `load1`, `idle_pct`, `steal_pct`, `redis_lua_us`, `recommended_role`).
   - Full `comparison.csv` contrasts for `C_ablation` (`LEC-069`, incl. `poisson_3k` whole-stage & steady, `joint3`) and `C_live_10` (`LEC-069` & `LEC-058`).
   - Full `ctrl_telemetry` (`switches`, `rollbacks`, `pct_H100`, `median_slot_frac`, `median_slot_cv`, `median_sched_rps`, `median_comp_rps`) across `burst`, `poisson_3k`, and `closed`.
   - Per-block summary referencing `block_effects_C_ablation.csv` and `block_effects_C_live_10.csv`, plus explicit anomaly/noise notes (e.g., `max_disp_p99_ms`, `steal_pct_max`).
4. Push in clean batches (no batch exceeding `~12–20 MiB`, no single file `>= 10.5 MiB`, never `git push --force`) to `origin master` and report the final remote commit SHA plus all `REPORT.md` / `comparison.csv` / `block_effects_*.csv` / `ctrl_telemetry` summaries.
