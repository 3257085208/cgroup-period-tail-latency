# Reproduction Guide

This guide describes how to verify statistical integrity, regenerate derived audit summaries and publication figures, and run the benchmarking harnesses.

## 1. Offline Data & Statistical Verification (< 1 minute)

```bash
# Verify checksums of every published dataset and script
sha256sum -c SHA256SUMS.txt

# Recompute global per-round request trace ledger (Rounds 5-12)
python3 analysis/audit_global_traces.py

# Recompute A2 repeated-measures correlation (r_rm = 0.8905, df=15) & C_fast window counts
python3 analysis/verify_repro.py

# Verify Round 12 & Round 13 kit SHA-256 manifests and run local unit/E2E suites
(cd harnesses/round12 && sha256sum -c KIT.sha256 && python3 test_r12.py)
(cd harnesses/round13 && sha256sum -c KIT.sha256 && python3 test_r13.py)
```

## 2. Regenerating Figures

Requires Python 3.9+ with `numpy` and `matplotlib`:

```bash
python3 analysis/gen_figs.py
```

Vector `.pdf` and `.svg` outputs are written to `figures/`.

## 3. Running Harnesses on Linux Hosts with cgroup v2

Running live kernel quota-period measurements requires root/delegated `cgroup v2` with the `cpu` controller enabled on an isolated empty subtree:

```bash
sudo mkdir -p /sys/fs/cgroup/r13_delegated
sudo sh -c 'echo +cpu > /sys/fs/cgroup/cgroup.subtree_control && echo +cpu > /sys/fs/cgroup/r13_delegated/cgroup.subtree_control'
cd harnesses/round13
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 preflight.py --out preflight.json --strict
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 launch.py --suite auto --profile full --trace-mode audit
```

## 4. Archival Raw Packet Data Note

Multi-gigabyte raw packet archives exceeding GitHub per-file limits (full Round 8–12 gzipped request dumps outside the sampled `A2` traces and `micro1` gaps) are retained in institutional storage and deposited alongside manuscript publication via persistent DOI links / on reasonable request.
