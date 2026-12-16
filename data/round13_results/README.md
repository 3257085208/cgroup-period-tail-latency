# Round 13 Results Directory

Verified Round 13 reviewer-remediation artifacts produced on `LEC-069` (`app13 --profile full`), `LEC-058` (`app13 --profile core --include-micro1`), `LEC-018` (`micro13 --include-micro1`), and `LEC-039` (`micro13 --include-micro1` after fixing the `ps` self-probe false positive).

Each node directory contains `preflight.json` (with `burst_matrix` Order A/B/C probes), `freeze.json`, `comparison.csv`, `summary.json`, `REPORT.md`, `MANIFEST.json`, all extracted `tracks/*/*.csv` tables (`K_burst`, `M_model`, `Q_sens`, `W_ratio`, `H_sib`, `B_mix`, `C_live_rate`), and representative `micro1_gaps/*.csv.gz` logs. Full summary contrasts across all 4 nodes are consolidated in `ROUND13_STATUS.md`.
