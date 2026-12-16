# Round 12 Agent Execution Prompt (DeepSeek / Remote Executor)

Use this prompt when running Round 12 on the 11 pre-selected idle VPSs:

1. **Strict Scope & Preconditions**:
   - Work strictly inside the `round12/` kit in this repository (`manuscript/quota_periods/round12/`).
   - First verify kit hashes (`sha256sum -c KIT.sha256`) and local self-tests (`python3 test_r12.py`). Do NOT modify protocol constants (`protocol.py`), arms, or sample schedules unless fixing an explicit runtime blocker reported first.
   - Restrict execution strictly to the **11 pre-selected idle VPSs**:
     - **2-vCPU app + micro candidates**: `LEC-069`, `LEC-058`, `LEC-005`
     - **1-vCPU cross-ISA/kernel micro candidates**: `LEC-018`, `LEC-021`, `LEC-070`, `LEC-073` (ARM64 `6.1`), `LEC-038`, `LEC-039`, `LEC-045` (x86-64 `6.1`/`6.12`)
     - **Do NOT use `LEC-065`** (Alpine `sysfs`, <300 MB disk) and do **NOT** touch any production host or purchase/create servers.
   - Before touching any workload on a node, ensure a dedicated empty delegated subtree exists (`mkdir -p /sys/fs/cgroup/r12_delegated && echo +cpu > /sys/fs/cgroup/cgroup.subtree_control && echo +cpu > /sys/fs/cgroup/r12_delegated/cgroup.subtree_control` or delegate cleanly via systemd slice) and run **Stage-0 preflight**:
     `sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r12_delegated python3 preflight.py --out preflight_<NODE>.json`
   - If `preflight` reports `SKIP` (`load1 > 0.35`, `idle_pct < 88%`, `steal_pct > 2%`, active service CPU, disk `< 1024 MB`, or `cgroup2` missing — pay special attention to `LEC-005` load/idle!), **skip that node immediately** and record the saved `preflight_<NODE>.json` skip reason cleanly. Do NOT force `--allow-busy`.

2. **Execution Plan by Eligible Role**:
   - **`LEC-069` (2-vCPU primary)**: Run `launch.py --suite auto --profile full` (`micro1` + `A2, A3, A1, B1, B4, C_fast`).
   - **`LEC-058` (2-vCPU Intel 6.12)**: Run `launch.py --suite auto --profile core` (or `full` if time permits; must include `micro1, A3, B1, B4`; add `A1, C_fast` if budget allows).
   - **`LEC-005` (2-vCPU Intel 6.18 XanMod)**: Only run if Stage-0 preflight passes `idle_pct >= 88%` & `load1 <= 0.35`; execute `launch.py --suite auto --profile core` (`micro1, A3, B1, B4`).
   - **All eligible 1-vCPU nodes (`LEC-018, LEC-021, LEC-070, LEC-073, LEC-038, LEC-039, LEC-045`)**: Run `launch.py --suite micro1` (~8 min/node, pure C `micro_work` — no Redis needed; wait: only `gcc`, `python3`, and `cgroup2` are required; if `gcc` is missing on an apt host, check before installing or report cleanly).

3. **Integrity, Packaging & Git Push**:
   - Every finished node must produce `manuscript/quota_periods/round12/results/<NODE>/` containing `REPORT.md`, `comparison.csv`, `summary.json`, `freeze.json`, `preflight.json`, `MANIFEST.json`, `SHA256SUMS.txt`, and chunked zips strictly `<= 10.5 MiB` (never commit any file `>= 12 MB`!).
   - Verify `sha256sum -c SHA256SUMS.txt` inside each node's results directory before committing.
   - Clean up temporary `/sys/fs/cgroup/r12_delegated` subdirectories and `/tmp/r12_*` scratch dirs on every VPS after verifying outputs.
   - Report exact per-node outcomes, skipped nodes (if any), and verified `comparison.csv` tables without hiding outliers or failures.
