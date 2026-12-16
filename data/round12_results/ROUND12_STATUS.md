# Round 12 — execution status (LEC-069 / LEC-058 / LEC-018; skipped and unreachable nodes)

Kit: commit `4886787e2f9d9880ec45c6e615da9c100376bab4`, `Round12-kit.zip` unpacked unchanged. On every reachable node: `sha256sum -c KIT.sha256` 13/13 OK and `test_r12.py --quick` 4 tests OK before `launch.py`. No protocol constant, arm or schedule was modified; nothing was re-run or dropped.

Note: on macOS the full `test_r12.py` cannot build `http_work.c` because `sys/epoll.h` does not exist there. This is a local-platform limitation only; the Linux nodes ran the real tests.

## Stage-0 preflight (`preflight.py --out preflight_<NODE>.json`, DELEGATED_SUBTREE=/sys/fs/cgroup/r12_delegated)

| Node | Arch / kernel | Role | load1 | idle% | steal% | disk free | Notes |
|------|---------------|------|-------|-------|--------|-----------|-------|
| LEC-069 | x86_64 / 6.12.107 | `2vcpu_app` | 0.00 | 98.0 | 0.0 | 39.1 GB | burst probe OK (2550 accepted, 2551 EINVAL); calibrated Lua 77.9 us → sort n=384, http rounds=253 |
| LEC-058 | x86_64 / 6.12.105 | `2vcpu_app` | 0.05 | 96.1 | 0.0 | 34.4 GB | burst probe OK; Lua 110.4 us → sort n=384, http rounds=211 |
| LEC-018 | aarch64 / 6.1.0-47 | `1vcpu_micro` | 0.00 | 100.0 | 0.0 | 20.7 GB | burst probe OK |
| LEC-039 | x86_64 / 6.1.0-50 | **SKIP** | 0.00 / 0.12 | 100 / 98 | 0.0 | 7.7 GB | two runs (fresh + rerun) both flagged `active_services=[{"comm":"ps","pcpu":100.0}]` — the gate's own `ps` probe on a 470 MB, 1-vCPU box; skipped per red line, both JSON kept in `results/LEC-039/` |
| LEC-005 | x86_64 / 6.18.37-xanmod1 | **not run → skip** | 1.45 | — | — | 9.9 GB | no `python3`, no `gcc` on the host; a `bash` process at 99.3% CPU for 2 d 21 h. Would fail `load1 > 0.35` and active-service gates. Nothing installed, nothing executed. |
| LEC-021 | aarch64 | **unreachable** | — | — | — | — | SSH unreachable (`Permission denied (publickey)` across candidate keys/accounts)
| LEC-070 | aarch64 | **unreachable** | — | — | — | — | same (`Permission denied (publickey)`) |
| LEC-073 | aarch64 | **unreachable** | — | — | — | — | same |
| LEC-038 | x86_64 | **unreachable** | — | — | — | — | same |
| LEC-045 | x86_64 | **unreachable** | — | — | — | — | SSH unreachable (`Permission denied` / direct connect refused) |
| LEC-065 | — | excluded by instruction | — | — | — | — | never contacted |


## Formal runs completed

| Node | Out dir | Suite / profile | Tracks | Artifacts | Size | SHA256SUMS |
|------|---------|-----------------|--------|-----------|------|------------|
| LEC-069 | `results/LEC-069/` | auto / `full` | micro1, A2, A3, A1, B1, B4, C_fast | 37 files | 254 MB | 35/35 OK |
| LEC-058 | `results/LEC-058/` | auto / `core` | micro1, A3, B1, B4 | 20 files | 103 MB | 18/18 OK |
| LEC-018 | `results/LEC-018/` | `micro1` | micro1 | 9 files | 0.25 MB | all OK |

Each directory contains `REPORT.md`, `comparison.csv`, `summary.json`, `freeze.json`, `preflight.json`, `MANIFEST.json`, `SHA256SUMS.txt` and `round12_<node>_*.zip` chunks (max 10.5 MiB, stored, unmodified).

File-name prefix inside a directory is the `node` field recorded by the kit in `freeze.json` (the host's `platform.node()`): `VM-16-7-debian` for LEC-069, `iZwz9a7qbq8w6z0cj035o1Z` for LEC-058, `localhost` for LEC-018. Names were kept exactly as produced; `SHA256SUMS.txt` refers to them.

## Cleanup

On LEC-069, LEC-058, LEC-018 and LEC-039 after results were pulled and verified: `/tmp/r12_bin`, `/tmp/r12_work_*`, `/tmp/r12_cal_*` removed; `/sys/fs/cgroup/r12_delegated` (empty, no child cgroups, `cgroup.procs` empty) removed with `rmdir`. No service, scheduler or kernel setting was changed on any node; the only package installed was none on any node in this round (gcc/python3/redis were pre-existing on the nodes that ran).

## Anomalies to read alongside the numbers

- 058 `REPORT.md` shows elevated dispatch p99 in a few burst arms (e.g. `H5_Bc` burst max disp p99 115.6 ms, `S5_B` 135.2 ms); these are recorded as measured and included in ratios, not filtered.
- Some rounds' arms have wide intervals (e.g. 058 A3 `H25_Bpc` burst p99 0.993 [0.795, 1.474]); blocks are reported as computed by `evaluate.py` (10,000-rep bootstrap, exploratory).
- 069 `C_fast` uses 400 ms windows; its primary contrast is reported against the fixed H5 arm of the same track.

Raw per-contrast values: `results/<NODE>/comparison.csv`; per-arm medians: `results/<NODE>/REPORT.md`.
