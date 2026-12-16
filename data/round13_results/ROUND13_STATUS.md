# Round 13 — execution status (LEC-069, LEC-058, LEC-018, LEC-039)

Kit: commit db15f4e (master). sha256sum -c KIT.sha256 13/13 OK on every node; python3 -B test_r13.py 5/5 OK on every node (local macOS: --quick 4/4 OK; the full local run needs Linux). No file under protocol.py, clients.py, cgroups.py, c_workers/*.c was modified; no block was removed, no run repeated, --allow-busy never used.

## Nodes

| Node | Arch / kernel / sched | Preflight role | load1 / idle% / steal% | Run | Artifacts | SHA256SUMS |
|---|---|---|---|---|---|---|
| LEC-069 | x86_64 / 6.12.107 / EEVDF (AMD EPYC 7K62, kvm) | 2vcpu_app | 0.09 / 100.0 / 0.0 | app13 full (K_burst, M_model, Q_sens, W_ratio, H_sib, B_mix, C_live_rate), trace audit | 32 files, 198 MB | 32/32 OK |
| LEC-058 | x86_64 / 6.12.105 / EEVDF (Intel Xeon Platinum, kvm) | 2vcpu_app | 0.11 / 100.0 / 0.0 | app13 core + micro1 (K_burst, M_model, Q_sens, H_sib, B_mix) | 11 files, 42 MB | 11/11 OK |
| LEC-018 | aarch64 / 6.1.0-47 / CFS (Neoverse-N1, kvm) | 1vcpu_micro | 0.26 / 98.0 / 1.96 | micro13 + micro1 (micro1, K_burst) | 9 files, 0.31 MB | 7/7 OK |
| LEC-039 | x86_64 / 6.1.0-50 / CFS (QEMU virtual CPU, kvm) | 1vcpu_micro | 0.24 / 100.0 / 0.0 | micro13 + micro1 (micro1, K_burst) | 9 files, 0.40 MB | 7/7 OK |

Skipped / not run:

- **LEC-005** — read-only check only: a bash process at 99.3% CPU running for 3 d 02 h, load1 1.18, no python3/gcc. Not installed, not executed.
- **LEC-021 / LEC-070 / LEC-073 / LEC-038 / LEC-045** — no new keys; SSH still Permission denied (publickey) (LEC-045: IPv6:22 direct close; via relay also denied). No preflight possible.
- **LEC-065** — excluded by instruction; never contacted.
- **Bare-metal profile** — not run: no physical host was provided. --profile baremetal results do not exist in this round.

## A1 — kernel burst write matrix (preflight burst_matrix)

| Node | kernel | Order A: eq_quota write 5000 | Order A: Q+1 = 5001 | Order A: =P (10000) | Order B shrink 25000->5000 | Order C baseline first_stall_cpu_ns / nr_bursts / burst_usec | Order C with burst=Q first_stall_cpu_ns / nr_bursts / burst_usec |
|---|---|---|---|---|---|---|---|
| LEC-069 | 6.12.107 | accepted (readback 5000) | errno_22 | errno_22 | errno_22, readback cpu.max=25000 50000 burst=25000 | 8094707 / 0 / 0 | 9003933 / 2 / 5000 |
| LEC-058 | 6.12.105 | accepted (readback 5000) | errno_22 | errno_22 | errno_22, readback cpu.max=25000 50000 burst=25000 | 3277047 / 0 / 0 | 10607576 / 3 / 7550 |
| LEC-018 | 6.1.0-47 | accepted (readback 5000) | errno_22 | errno_22 | errno_22, readback cpu.max=25000 50000 burst=25000 | 3780320 / 0 / 0 | 8013480 / 2 / 5000 |
| LEC-039 | 6.1.0-50 | accepted (readback 5000) | errno_22 | errno_22 | errno_22, readback cpu.max=25000 50000 burst=25000 | 3990805 / 0 / 0 | 7563450 / 5 / 12459 |

All errno_22 = EINVAL. Order-B: shrinking cpu.max below the existing burst is rejected and the old values remain (25000 50000, burst 25000). Order-C: the worker with burst=Q (quota 5000 us, period 10000 us) starts spending burst tokens (nr_bursts 2-5, burst_usec 5.0-12.5 ms) and its first stall moves later than the no-burst baseline; first_stall_cpu_ns is CPU-time at first stall.

## Results per node (complete comparison tables, verbatim from each node comparison.csv)

### LEC-069 (172 rows)

| track | scope | arm | ratio | lo | hi | n_blocks |
|---|---|---|---|---|---|---|
| B_mix | http_mem|burst|p99_vs_H5 | H100 | 0.7644 | 0.6148 | 0.8808 | 6 |
| B_mix | http_mem|burst|p999_vs_H5 | H100 | 0.8523 | 0.8295 | 0.8885 | 6 |
| B_mix | http_mem|burst|p99_vs_H5 | H25_Bpc | 0.6313 | 0.581 | 0.6719 | 6 |
| B_mix | http_mem|burst|p999_vs_H5 | H25_Bpc | 0.6869 | 0.624 | 0.7354 | 6 |
| B_mix | http_mem|burst|p99_vs_H5 | H50 | 0.8541 | 0.8196 | 0.9026 | 6 |
| B_mix | http_mem|burst|p999_vs_H5 | H50 | 0.8619 | 0.7957 | 0.9336 | 6 |
| B_mix | http_mem|closed|p99_vs_H5 | H100 | 4.9573 | 4.5399 | 5.4121 | 6 |
| B_mix | http_mem|closed|p999_vs_H5 | H100 | 3.8552 | 3.6675 | 4.0807 | 6 |
| B_mix | http_mem|closed|p99_vs_H5 | H25_Bpc | 4.3283 | 3.8809 | 4.7743 | 6 |
| B_mix | http_mem|closed|p999_vs_H5 | H25_Bpc | 3.6401 | 3.369 | 3.9051 | 6 |
| B_mix | http_mem|closed|p99_vs_H5 | H50 | 4.0161 | 3.152 | 4.9082 | 6 |
| B_mix | http_mem|closed|p999_vs_H5 | H50 | 3.1671 | 2.6423 | 3.7628 | 6 |
| B_mix | redis_mix|burst|p99_vs_H5 | H100 | 0.7979 | 0.6373 | 0.9548 | 6 |
| B_mix | redis_mix|burst|p999_vs_H5 | H100 | 0.7136 | 0.5594 | 0.9062 | 6 |
| B_mix | redis_mix|burst|p99_vs_H5 | H25_Bpc | 0.8018 | 0.6462 | 0.9579 | 6 |
| B_mix | redis_mix|burst|p999_vs_H5 | H25_Bpc | 0.7633 | 0.5955 | 0.9683 | 6 |
| B_mix | redis_mix|burst|p99_vs_H5 | H50 | 0.853 | 0.6776 | 1.08 | 6 |
| B_mix | redis_mix|burst|p999_vs_H5 | H50 | 0.8685 | 0.6199 | 1.1803 | 6 |
| B_mix | redis_mix|closed|p99_vs_H5 | H100 | 1.0109 | 0.9952 | 1.022 | 6 |
| B_mix | redis_mix|closed|p999_vs_H5 | H100 | 1.0517 | 0.9234 | 1.2049 | 6 |
| B_mix | redis_mix|closed|p99_vs_H5 | H25_Bpc | 1.0159 | 0.9961 | 1.0343 | 6 |
| B_mix | redis_mix|closed|p999_vs_H5 | H25_Bpc | 1.0884 | 0.9005 | 1.3068 | 6 |
| B_mix | redis_mix|closed|p99_vs_H5 | H50 | 1.0004 | 0.9885 | 1.0133 | 6 |
| B_mix | redis_mix|closed|p999_vs_H5 | H50 | 1.0045 | 0.9062 | 1.1183 | 6 |
| C_live_rate | periodic_200ms|burst|p99_vs_H5 | APC_400ms | 1.0724 | 1.007 | 1.1266 | 4 |
| C_live_rate | periodic_200ms|burst|p999_vs_H5 | APC_400ms | 1.0176 | 0.9945 | 1.0394 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p99_vs_H5 | APC_400ms | 1.2007 | 1.0832 | 1.3443 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p999_vs_H5 | APC_400ms | 1.2985 | 1.147 | 1.5114 | 4 |
| C_live_rate | periodic_200ms|burst|p99_vs_H5 | APC_rate_1w | 0.9812 | 0.8375 | 1.1057 | 4 |
| C_live_rate | periodic_200ms|burst|p999_vs_H5 | APC_rate_1w | 0.9985 | 0.972 | 1.0256 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p99_vs_H5 | APC_rate_1w | 0.8953 | 0.8066 | 0.9494 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p999_vs_H5 | APC_rate_1w | 0.8053 | 0.7191 | 0.9117 | 4 |
| C_live_rate | periodic_200ms|burst|p99_vs_H5 | APC_rate_2w | 1.0189 | 0.9361 | 1.0864 | 4 |
| C_live_rate | periodic_200ms|burst|p999_vs_H5 | APC_rate_2w | 1.0049 | 0.9831 | 1.0288 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p99_vs_H5 | APC_rate_2w | 0.7427 | 0.6117 | 0.9029 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p999_vs_H5 | APC_rate_2w | 0.8155 | 0.6394 | 0.978 | 4 |
| C_live_rate | periodic_200ms|burst|p99_vs_H5 | H100 | 0.9937 | 0.8855 | 1.1279 | 4 |
| C_live_rate | periodic_200ms|burst|p999_vs_H5 | H100 | 1.0586 | 1.039 | 1.0947 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p99_vs_H5 | H100 | 0.7468 | 0.6716 | 0.8304 | 4 |
| C_live_rate | periodic_200ms|burst|steady_p999_vs_H5 | H100 | 0.7923 | 0.7092 | 0.8791 | 4 |
| C_live_rate | periodic_200ms|closed|p99_vs_H5 | APC_400ms | 1.0702 | 0.8099 | 1.4141 | 4 |
| C_live_rate | periodic_200ms|closed|p999_vs_H5 | APC_400ms | 1.0408 | 0.9253 | 1.1939 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p99_vs_H5 | APC_400ms | 1.0741 | 0.8095 | 1.4251 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p999_vs_H5 | APC_400ms | 1.0412 | 0.926 | 1.1964 | 4 |
| C_live_rate | periodic_200ms|closed|p99_vs_H5 | APC_rate_1w | 0.9935 | 0.9462 | 1.0345 | 4 |
| C_live_rate | periodic_200ms|closed|p999_vs_H5 | APC_rate_1w | 1.0088 | 0.9273 | 1.0967 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p99_vs_H5 | APC_rate_1w | 0.9922 | 0.9457 | 1.0327 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p999_vs_H5 | APC_rate_1w | 0.9948 | 0.9134 | 1.0853 | 4 |
| C_live_rate | periodic_200ms|closed|p99_vs_H5 | APC_rate_2w | 1.1069 | 1.0208 | 1.2004 | 4 |
| C_live_rate | periodic_200ms|closed|p999_vs_H5 | APC_rate_2w | 1.1423 | 0.9326 | 1.4083 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p99_vs_H5 | APC_rate_2w | 1.1015 | 1.0128 | 1.198 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p999_vs_H5 | APC_rate_2w | 1.1283 | 0.9214 | 1.3976 | 4 |
| C_live_rate | periodic_200ms|closed|p99_vs_H5 | H100 | 5.1238 | 4.4762 | 5.8375 | 4 |
| C_live_rate | periodic_200ms|closed|p999_vs_H5 | H100 | 3.8966 | 3.5268 | 4.4772 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p99_vs_H5 | H100 | 5.1235 | 4.4716 | 5.8417 | 4 |
| C_live_rate | periodic_200ms|closed|steady_p999_vs_H5 | H100 | 3.899 | 3.5306 | 4.4802 | 4 |
| C_live_rate | periodic_200ms|both_all|p99_vs_H5 | APC_400ms | 1.0713 | 0.9113 | 1.2593 | 4 |
| C_live_rate | periodic_200ms|both_steady|p99_vs_H5 | APC_400ms | 1.1356 | 1.0379 | 1.2425 | 4 |
| C_live_rate | periodic_200ms|both_all|p99_vs_H5 | APC_rate_1w | 0.9874 | 0.89 | 1.0697 | 4 |
| C_live_rate | periodic_200ms|both_steady|p99_vs_H5 | APC_rate_1w | 0.9425 | 0.8983 | 0.9848 | 4 |
| C_live_rate | periodic_200ms|both_all|p99_vs_H5 | APC_rate_2w | 1.062 | 1.0285 | 1.1172 | 4 |
| C_live_rate | periodic_200ms|both_steady|p99_vs_H5 | APC_rate_2w | 0.9045 | 0.7941 | 1.039 | 4 |
| C_live_rate | periodic_200ms|both_all|p99_vs_H5 | H100 | 2.2564 | 2.1423 | 2.3473 | 4 |
| C_live_rate | periodic_200ms|both_steady|p99_vs_H5 | H100 | 1.9561 | 1.8931 | 2.0211 | 4 |
| H_sib | cont_H100|burst|p99_vs_A5_cont_H100 | A100_cont_H100 | 0.1815 | 0.1314 | 0.2816 | 4 |
| H_sib | cont_H100|burst|p999_vs_A5_cont_H100 | A100_cont_H100 | 0.1729 | 0.1207 | 0.2785 | 4 |
| H_sib | cont_H100|burst|p99_vs_A5_cont_H100 | A25_cont_H100 | 0.4139 | 0.2603 | 0.6673 | 4 |
| H_sib | cont_H100|burst|p999_vs_A5_cont_H100 | A25_cont_H100 | 0.4376 | 0.2731 | 0.6736 | 4 |
| H_sib | cont_H100|closed|p99_vs_A5_cont_H100 | A100_cont_H100 | 1.4337 | 1.379 | 1.5081 | 4 |
| H_sib | cont_H100|closed|p999_vs_A5_cont_H100 | A100_cont_H100 | 1.3019 | 1.2447 | 1.3791 | 4 |
| H_sib | cont_H100|closed|p99_vs_A5_cont_H100 | A25_cont_H100 | 1.4818 | 1.441 | 1.5399 | 4 |
| H_sib | cont_H100|closed|p999_vs_A5_cont_H100 | A25_cont_H100 | 1.4113 | 1.3194 | 1.5266 | 4 |
| H_sib | cont_H5|burst|p99_vs_A5_cont_H5 | A100_cont_H5 | 0.6946 | 0.5665 | 0.7854 | 4 |
| H_sib | cont_H5|burst|p999_vs_A5_cont_H5 | A100_cont_H5 | 0.6955 | 0.5705 | 0.7988 | 4 |
| H_sib | cont_H5|burst|p99_vs_A5_cont_H5 | A25_cont_H5 | 0.8713 | 0.7938 | 0.9407 | 4 |
| H_sib | cont_H5|burst|p999_vs_A5_cont_H5 | A25_cont_H5 | 0.8977 | 0.7614 | 1.0712 | 4 |
| H_sib | cont_H5|closed|p99_vs_A5_cont_H5 | A100_cont_H5 | 2.0334 | 1.8378 | 2.2497 | 4 |
| H_sib | cont_H5|closed|p999_vs_A5_cont_H5 | A100_cont_H5 | 1.6806 | 1.4018 | 2.0149 | 4 |
| H_sib | cont_H5|closed|p99_vs_A5_cont_H5 | A25_cont_H5 | 1.2052 | 1.1061 | 1.3371 | 4 |
| H_sib | cont_H5|closed|p999_vs_A5_cont_H5 | A25_cont_H5 | 1.2065 | 1.0961 | 1.3281 | 4 |
| H_sib | none|burst|p99_vs_A5_none | A100_none | 0.6797 | 0.4908 | 0.8109 | 4 |
| H_sib | none|burst|p999_vs_A5_none | A100_none | 0.7064 | 0.5004 | 0.8499 | 4 |
| H_sib | none|burst|p99_vs_A5_none | A25_none | 0.8466 | 0.7189 | 0.9415 | 4 |
| H_sib | none|burst|p999_vs_A5_none | A25_none | 0.788 | 0.5279 | 0.984 | 4 |
| H_sib | none|closed|p99_vs_A5_none | A100_none | 5.4627 | 5.2932 | 5.6377 | 4 |
| H_sib | none|closed|p999_vs_A5_none | A100_none | 4.2599 | 3.6637 | 4.9696 | 4 |
| H_sib | none|closed|p99_vs_A5_none | A25_none | 1.641 | 1.5959 | 1.6875 | 4 |
| H_sib | none|closed|p999_vs_A5_none | A25_none | 1.3301 | 1.1402 | 1.5329 | 4 |
| H_sib | sib_vs_none|A100|burst|p99 | A100_cont_H100 | 1.682 | 1.3119 | 2.6521 | 4 |
| H_sib | sib_vs_none|A100|closed|p99 | A100_cont_H100 | 0.692 | 0.6744 | 0.7102 | 4 |
| H_sib | sib_vs_none|A100|burst|p99 | A100_cont_H5 | 1.0625 | 0.7938 | 1.4484 | 4 |
| H_sib | sib_vs_none|A100|closed|p99 | A100_cont_H5 | 0.7089 | 0.5979 | 0.8404 | 4 |
| H_sib | sib_vs_none|A25|burst|p99 | A25_cont_H100 | 3.0794 | 1.806 | 5.2934 | 4 |
| H_sib | sib_vs_none|A25|closed|p99 | A25_cont_H100 | 2.3807 | 2.3 | 2.4652 | 4 |
| H_sib | sib_vs_none|A25|burst|p99 | A25_cont_H5 | 1.07 | 0.9998 | 1.1446 | 4 |
| H_sib | sib_vs_none|A25|closed|p99 | A25_cont_H5 | 1.3986 | 1.2688 | 1.6235 | 4 |
| H_sib | sib_vs_none|A5|burst|p99 | A5_cont_H100 | 6.2997 | 4.6284 | 8.0198 | 4 |
| H_sib | sib_vs_none|A5|closed|p99 | A5_cont_H100 | 2.6365 | 2.5179 | 2.7304 | 4 |
| H_sib | sib_vs_none|A5|burst|p99 | A5_cont_H5 | 1.0397 | 0.9474 | 1.1093 | 4 |
| H_sib | sib_vs_none|A5|closed|p99 | A5_cont_H5 | 1.9044 | 1.7744 | 2.0439 | 4 |
| Q_sens | P50C50_100|burst|p99_vs_P50C50_100_P5 | P50C50_100_P100 | 0.528 | 0.3977 | 0.7922 | 4 |
| Q_sens | P50C50_100|burst|p999_vs_P50C50_100_P5 | P50C50_100_P100 | 0.6079 | 0.4717 | 0.8364 | 4 |
| Q_sens | P50C50_100|burst|p99_vs_P50C50_100_P5 | P50C50_100_P25 | 0.8393 | 0.7376 | 0.9424 | 4 |
| Q_sens | P50C50_100|burst|p999_vs_P50C50_100_P5 | P50C50_100_P25 | 0.8423 | 0.7314 | 0.956 | 4 |
| Q_sens | P50C50_100|closed|p99_vs_P50C50_100_P5 | P50C50_100_P100 | 5.345 | 4.4696 | 5.9626 | 4 |
| Q_sens | P50C50_100|closed|p999_vs_P50C50_100_P5 | P50C50_100_P100 | 4.5322 | 3.6159 | 5.5114 | 4 |
| Q_sens | P50C50_100|closed|p99_vs_P50C50_100_P5 | P50C50_100_P25 | 2.0491 | 1.9945 | 2.0973 | 4 |
| Q_sens | P50C50_100|closed|p999_vs_P50C50_100_P5 | P50C50_100_P25 | 1.79 | 1.6724 | 1.9305 | 4 |
| Q_sens | P50C51_50|burst|p99_vs_P50C51_50_P5 | P50C51_50_P100 | 0.9131 | 0.864 | 0.9619 | 4 |
| Q_sens | P50C51_50|burst|p999_vs_P50C51_50_P5 | P50C51_50_P100 | 0.8814 | 0.8352 | 0.9302 | 4 |
| Q_sens | P50C51_50|burst|p99_vs_P50C51_50_P5 | P50C51_50_P25 | 0.8793 | 0.843 | 0.9407 | 4 |
| Q_sens | P50C51_50|burst|p999_vs_P50C51_50_P5 | P50C51_50_P25 | 0.8516 | 0.7777 | 0.9396 | 4 |
| Q_sens | P50C51_50|closed|p99_vs_P50C51_50_P5 | P50C51_50_P100 | 2.9675 | 2.7926 | 3.1991 | 4 |
| Q_sens | P50C51_50|closed|p999_vs_P50C51_50_P5 | P50C51_50_P100 | 2.2055 | 1.8543 | 2.5 | 4 |
| Q_sens | P50C51_50|closed|p99_vs_P50C51_50_P5 | P50C51_50_P25 | 2.4562 | 2.1881 | 2.8236 | 4 |
| Q_sens | P50C51_50|closed|p999_vs_P50C51_50_P5 | P50C51_50_P25 | 1.8467 | 1.6961 | 2.0105 | 4 |
| Q_sens | P60C51_100|burst|p99_vs_P60C51_100_P5 | P60C51_100_P100 | 0.7163 | 0.5809 | 0.8832 | 4 |
| Q_sens | P60C51_100|burst|p999_vs_P60C51_100_P5 | P60C51_100_P100 | 0.7505 | 0.6122 | 0.9396 | 4 |
| Q_sens | P60C51_100|burst|p99_vs_P60C51_100_P5 | P60C51_100_P25 | 0.9492 | 0.8718 | 1.0199 | 4 |
| Q_sens | P60C51_100|burst|p999_vs_P60C51_100_P5 | P60C51_100_P25 | 0.9875 | 0.8882 | 1.0979 | 4 |
| Q_sens | P60C51_100|closed|p99_vs_P60C51_100_P5 | P60C51_100_P100 | 6.1145 | 5.892 | 6.2693 | 4 |
| Q_sens | P60C51_100|closed|p999_vs_P60C51_100_P5 | P60C51_100_P100 | 4.7836 | 4.0664 | 5.2616 | 4 |
| Q_sens | P60C51_100|closed|p99_vs_P60C51_100_P5 | P60C51_100_P25 | 1.9613 | 1.8992 | 2.0279 | 4 |
| Q_sens | P60C51_100|closed|p999_vs_P60C51_100_P5 | P60C51_100_P25 | 1.587 | 1.3145 | 1.7728 | 4 |
| Q_sens | P80C40_100|burst|p99_vs_P80C40_100_P5 | P80C40_100_P100 | 0.5948 | 0.4469 | 0.7916 | 4 |
| Q_sens | P80C40_100|burst|p999_vs_P80C40_100_P5 | P80C40_100_P100 | 0.7019 | 0.5172 | 0.8807 | 4 |
| Q_sens | P80C40_100|burst|p99_vs_P80C40_100_P5 | P80C40_100_P25 | 0.8628 | 0.8376 | 0.8833 | 4 |
| Q_sens | P80C40_100|burst|p999_vs_P80C40_100_P5 | P80C40_100_P25 | 0.8504 | 0.8117 | 0.8791 | 4 |
| Q_sens | P80C40_100|closed|p99_vs_P80C40_100_P5 | P80C40_100_P100 | 6.2587 | 5.4743 | 6.8596 | 4 |
| Q_sens | P80C40_100|closed|p999_vs_P80C40_100_P5 | P80C40_100_P100 | 4.4546 | 3.8808 | 5.1134 | 4 |
| Q_sens | P80C40_100|closed|p99_vs_P80C40_100_P5 | P80C40_100_P25 | 1.9357 | 1.7207 | 2.0732 | 4 |
| Q_sens | P80C40_100|closed|p999_vs_P80C40_100_P5 | P80C40_100_P25 | 1.4276 | 1.2425 | 1.6403 | 4 |
| W_ratio | rpf=100|burst|p99_vs_H5 | H10 | 0.867 | 0.7035 | 1.0684 | 4 |
| W_ratio | rpf=100|burst|p999_vs_H5 | H10 | 0.3393 | 0.146 | 0.7244 | 4 |
| W_ratio | rpf=100|burst|p99_vs_H5 | H100 | 0.8377 | 0.7021 | 0.9996 | 4 |
| W_ratio | rpf=100|burst|p999_vs_H5 | H100 | 0.3883 | 0.1615 | 1.2349 | 4 |
| W_ratio | rpf=100|burst|p99_vs_H5 | H25 | 1.2592 | 0.8345 | 1.9 | 4 |
| W_ratio | rpf=100|burst|p999_vs_H5 | H25 | 0.7156 | 0.2113 | 1.6294 | 4 |
| W_ratio | rpf=100|burst|p99_vs_H5 | H50 | 1.3296 | 1.0318 | 1.7246 | 4 |
| W_ratio | rpf=100|burst|p999_vs_H5 | H50 | 0.8147 | 0.3828 | 1.6042 | 4 |
| W_ratio | rpf=250|burst|p99_vs_H5 | H10 | 0.7378 | 0.5869 | 0.8438 | 4 |
| W_ratio | rpf=250|burst|p999_vs_H5 | H10 | 0.7378 | 0.5836 | 0.8601 | 4 |
| W_ratio | rpf=250|burst|p99_vs_H5 | H100 | 0.1151 | 0.0328 | 0.4041 | 4 |
| W_ratio | rpf=250|burst|p999_vs_H5 | H100 | 0.369 | 0.2309 | 0.5414 | 4 |
| W_ratio | rpf=250|burst|p99_vs_H5 | H25 | 0.4692 | 0.3243 | 0.6789 | 4 |
| W_ratio | rpf=250|burst|p999_vs_H5 | H25 | 0.4436 | 0.2988 | 0.6609 | 4 |
| W_ratio | rpf=250|burst|p99_vs_H5 | H50 | 0.2957 | 0.1341 | 0.5304 | 4 |
| W_ratio | rpf=250|burst|p999_vs_H5 | H50 | 0.3264 | 0.1634 | 0.5602 | 4 |
| W_ratio | rpf=450|burst|p99_vs_H5 | H10 | 0.8093 | 0.6574 | 0.9275 | 4 |
| W_ratio | rpf=450|burst|p999_vs_H5 | H10 | 0.8198 | 0.6418 | 0.993 | 4 |
| W_ratio | rpf=450|burst|p99_vs_H5 | H100 | 0.8444 | 0.5592 | 1.2752 | 4 |
| W_ratio | rpf=450|burst|p999_vs_H5 | H100 | 0.9329 | 0.6517 | 1.4387 | 4 |
| W_ratio | rpf=450|burst|p99_vs_H5 | H25 | 0.93 | 0.6217 | 1.184 | 4 |
| W_ratio | rpf=450|burst|p999_vs_H5 | H25 | 1.0295 | 0.633 | 1.3714 | 4 |
| W_ratio | rpf=450|burst|p99_vs_H5 | H50 | 0.6388 | 0.4323 | 0.824 | 4 |
| W_ratio | rpf=450|burst|p999_vs_H5 | H50 | 0.66 | 0.4121 | 0.9463 | 4 |
| W_ratio | rpf=600|burst|p99_vs_H5 | H10 | 1.0349 | 0.9632 | 1.1339 | 4 |
| W_ratio | rpf=600|burst|p999_vs_H5 | H10 | 1.0336 | 0.873 | 1.1983 | 4 |
| W_ratio | rpf=600|burst|p99_vs_H5 | H100 | 0.8248 | 0.6528 | 1.0325 | 4 |
| W_ratio | rpf=600|burst|p999_vs_H5 | H100 | 0.8445 | 0.6319 | 1.1287 | 4 |
| W_ratio | rpf=600|burst|p99_vs_H5 | H25 | 0.9214 | 0.8515 | 0.997 | 4 |
| W_ratio | rpf=600|burst|p999_vs_H5 | H25 | 0.9265 | 0.7643 | 1.0692 | 4 |
| W_ratio | rpf=600|burst|p99_vs_H5 | H50 | 0.8232 | 0.7351 | 0.9115 | 4 |
| W_ratio | rpf=600|burst|p999_vs_H5 | H50 | 0.8081 | 0.718 | 0.9096 | 4 |
| W_ratio | rpf=800|burst|p99_vs_H5 | H10 | 0.8939 | 0.8391 | 0.9522 | 4 |
| W_ratio | rpf=800|burst|p999_vs_H5 | H10 | 0.8609 | 0.793 | 0.9346 | 4 |
| W_ratio | rpf=800|burst|p99_vs_H5 | H100 | 0.7382 | 0.683 | 0.792 | 4 |
| W_ratio | rpf=800|burst|p999_vs_H5 | H100 | 0.739 | 0.7118 | 0.7728 | 4 |
| W_ratio | rpf=800|burst|p99_vs_H5 | H25 | 0.8991 | 0.8611 | 0.932 | 4 |
| W_ratio | rpf=800|burst|p999_vs_H5 | H25 | 0.8864 | 0.8384 | 0.9295 | 4 |
| W_ratio | rpf=800|burst|p99_vs_H5 | H50 | 0.7913 | 0.7553 | 0.8436 | 4 |
| W_ratio | rpf=800|burst|p999_vs_H5 | H50 | 0.7774 | 0.7192 | 0.8364 | 4 |

### LEC-058 (99 rows)

| track | scope | arm | ratio | lo | hi | n_blocks |
|---|---|---|---|---|---|---|
| micro1 | max_gap_ms_vs_H5 | H10_Bpc | 0.6487 | 0.338 | 1.4736 | 5 |
| micro1 | max_gap_ms_vs_H5 | H25_Bpc | 1.1925 | 0.5585 | 2.546 | 5 |
| micro1 | max_gap_ms_vs_H5 | H50 | 1.3149 | 0.8618 | 2.1385 | 5 |
| micro1 | max_gap_ms_vs_H5 | H5_Bc | 1.0846 | 0.3382 | 2.8415 | 5 |
| micro1 | max_gap_ms_vs_H5 | H5_Bpc | 0.6558 | 0.2372 | 1.8131 | 5 |
| micro1 | max_gap_ms_vs_H5 | S5_B | 0.6396 | 0.2764 | 1.6184 | 5 |
| micro1 | max_gap_ms_vs_H5 | free | 1.3072 | 0.5707 | 3.0683 | 5 |
| B_mix | http_mem|burst|p99_vs_H5 | H100 | 0.591 | 0.4751 | 0.753 | 6 |
| B_mix | http_mem|burst|p999_vs_H5 | H100 | 0.7536 | 0.5867 | 0.9358 | 6 |
| B_mix | http_mem|burst|p99_vs_H5 | H25_Bpc | 0.7298 | 0.6533 | 0.8059 | 6 |
| B_mix | http_mem|burst|p999_vs_H5 | H25_Bpc | 0.7425 | 0.655 | 0.8439 | 6 |
| B_mix | http_mem|burst|p99_vs_H5 | H50 | 0.9278 | 0.7929 | 1.1576 | 6 |
| B_mix | http_mem|burst|p999_vs_H5 | H50 | 0.9867 | 0.7958 | 1.3277 | 6 |
| B_mix | http_mem|closed|p99_vs_H5 | H100 | 4.2074 | 3.9306 | 4.5989 | 6 |
| B_mix | http_mem|closed|p999_vs_H5 | H100 | 2.464 | 1.6632 | 3.3837 | 6 |
| B_mix | http_mem|closed|p99_vs_H5 | H25_Bpc | 3.7196 | 3.2734 | 4.2807 | 6 |
| B_mix | http_mem|closed|p999_vs_H5 | H25_Bpc | 2.2971 | 1.5603 | 3.2629 | 6 |
| B_mix | http_mem|closed|p99_vs_H5 | H50 | 2.9291 | 2.5712 | 3.3007 | 6 |
| B_mix | http_mem|closed|p999_vs_H5 | H50 | 1.905 | 1.1334 | 2.8629 | 6 |
| B_mix | redis_mix|burst|p99_vs_H5 | H100 | 1.6361 | 0.9599 | 2.8869 | 6 |
| B_mix | redis_mix|burst|p999_vs_H5 | H100 | 1.6596 | 0.9515 | 3.0424 | 6 |
| B_mix | redis_mix|burst|p99_vs_H5 | H25_Bpc | 0.9253 | 0.6286 | 1.2385 | 6 |
| B_mix | redis_mix|burst|p999_vs_H5 | H25_Bpc | 0.8878 | 0.597 | 1.2451 | 6 |
| B_mix | redis_mix|burst|p99_vs_H5 | H50 | 1.5842 | 1.1018 | 2.2295 | 6 |
| B_mix | redis_mix|burst|p999_vs_H5 | H50 | 1.4285 | 0.9013 | 2.2845 | 6 |
| B_mix | redis_mix|closed|p99_vs_H5 | H100 | 1.0433 | 0.6359 | 1.6599 | 6 |
| B_mix | redis_mix|closed|p999_vs_H5 | H100 | 1.2514 | 0.6679 | 2.1946 | 6 |
| B_mix | redis_mix|closed|p99_vs_H5 | H25_Bpc | 1.0526 | 0.6383 | 1.7787 | 6 |
| B_mix | redis_mix|closed|p999_vs_H5 | H25_Bpc | 1.084 | 0.5408 | 2.206 | 6 |
| B_mix | redis_mix|closed|p99_vs_H5 | H50 | 0.9058 | 0.6755 | 1.0848 | 6 |
| B_mix | redis_mix|closed|p999_vs_H5 | H50 | 0.9482 | 0.6626 | 1.2806 | 6 |
| H_sib | cont_H100|burst|p99_vs_A5_cont_H100 | A100_cont_H100 | 0.1386 | 0.1288 | 0.149 | 4 |
| H_sib | cont_H100|burst|p999_vs_A5_cont_H100 | A100_cont_H100 | 0.1268 | 0.1145 | 0.1447 | 4 |
| H_sib | cont_H100|burst|p99_vs_A5_cont_H100 | A25_cont_H100 | 0.3219 | 0.2099 | 0.4936 | 4 |
| H_sib | cont_H100|burst|p999_vs_A5_cont_H100 | A25_cont_H100 | 0.3149 | 0.1945 | 0.51 | 4 |
| H_sib | cont_H100|closed|p99_vs_A5_cont_H100 | A100_cont_H100 | 1.346 | 1.2464 | 1.5097 | 4 |
| H_sib | cont_H100|closed|p999_vs_A5_cont_H100 | A100_cont_H100 | 1.095 | 0.8916 | 1.3848 | 4 |
| H_sib | cont_H100|closed|p99_vs_A5_cont_H100 | A25_cont_H100 | 1.4703 | 1.3478 | 1.6194 | 4 |
| H_sib | cont_H100|closed|p999_vs_A5_cont_H100 | A25_cont_H100 | 1.2703 | 1.0257 | 1.6236 | 4 |
| H_sib | cont_H5|burst|p99_vs_A5_cont_H5 | A100_cont_H5 | 0.7402 | 0.7069 | 0.775 | 4 |
| H_sib | cont_H5|burst|p999_vs_A5_cont_H5 | A100_cont_H5 | 0.7314 | 0.678 | 0.7714 | 4 |
| H_sib | cont_H5|burst|p99_vs_A5_cont_H5 | A25_cont_H5 | 0.8502 | 0.8198 | 0.8749 | 4 |
| H_sib | cont_H5|burst|p999_vs_A5_cont_H5 | A25_cont_H5 | 0.8203 | 0.7604 | 0.8576 | 4 |
| H_sib | cont_H5|closed|p99_vs_A5_cont_H5 | A100_cont_H5 | 1.6696 | 1.318 | 2.1851 | 4 |
| H_sib | cont_H5|closed|p999_vs_A5_cont_H5 | A100_cont_H5 | 1.6689 | 1.3334 | 2.0888 | 4 |
| H_sib | cont_H5|closed|p99_vs_A5_cont_H5 | A25_cont_H5 | 1.2356 | 1.0501 | 1.4324 | 4 |
| H_sib | cont_H5|closed|p999_vs_A5_cont_H5 | A25_cont_H5 | 1.2227 | 0.9616 | 1.8161 | 4 |
| H_sib | none|burst|p99_vs_A5_none | A100_none | 0.4512 | 0.2604 | 0.782 | 4 |
| H_sib | none|burst|p999_vs_A5_none | A100_none | 0.4676 | 0.2647 | 0.8262 | 4 |
| H_sib | none|burst|p99_vs_A5_none | A25_none | 0.6743 | 0.3493 | 1.3018 | 4 |
| H_sib | none|burst|p999_vs_A5_none | A25_none | 0.7434 | 0.3275 | 1.6875 | 4 |
| H_sib | none|closed|p99_vs_A5_none | A100_none | 5.1926 | 4.9558 | 5.3944 | 4 |
| H_sib | none|closed|p999_vs_A5_none | A100_none | 3.7672 | 3.286 | 4.3189 | 4 |
| H_sib | none|closed|p99_vs_A5_none | A25_none | 1.6069 | 1.5218 | 1.6932 | 4 |
| H_sib | none|closed|p999_vs_A5_none | A25_none | 1.4006 | 1.2422 | 1.5686 | 4 |
| H_sib | sib_vs_none|A100|burst|p99 | A100_cont_H100 | 1.2269 | 1.1615 | 1.2904 | 4 |
| H_sib | sib_vs_none|A100|closed|p99 | A100_cont_H100 | 0.6999 | 0.6931 | 0.7047 | 4 |
| H_sib | sib_vs_none|A100|burst|p99 | A100_cont_H5 | 1.0043 | 0.957 | 1.0458 | 4 |
| H_sib | sib_vs_none|A100|closed|p99 | A100_cont_H5 | 0.6069 | 0.4982 | 0.7408 | 4 |
| H_sib | sib_vs_none|A25|burst|p99 | A25_cont_H100 | 1.9073 | 1.2398 | 2.9342 | 4 |
| H_sib | sib_vs_none|A25|closed|p99 | A25_cont_H100 | 2.4708 | 2.3619 | 2.5847 | 4 |
| H_sib | sib_vs_none|A25|burst|p99 | A25_cont_H5 | 0.772 | 0.6514 | 0.8856 | 4 |
| H_sib | sib_vs_none|A25|closed|p99 | A25_cont_H5 | 1.4515 | 1.2885 | 1.6054 | 4 |
| H_sib | sib_vs_none|A5|burst|p99 | A5_cont_H100 | 3.9956 | 2.3038 | 6.9297 | 4 |
| H_sib | sib_vs_none|A5|closed|p99 | A5_cont_H100 | 2.7003 | 2.4904 | 2.9279 | 4 |
| H_sib | sib_vs_none|A5|burst|p99 | A5_cont_H5 | 0.6123 | 0.3544 | 1.058 | 4 |
| H_sib | sib_vs_none|A5|closed|p99 | A5_cont_H5 | 1.8876 | 1.7673 | 2.0146 | 4 |
| Q_sens | P50C50_100|burst|p99_vs_P50C50_100_P5 | P50C50_100_P100 | 0.6242 | 0.4625 | 0.8426 | 4 |
| Q_sens | P50C50_100|burst|p999_vs_P50C50_100_P5 | P50C50_100_P100 | 0.6213 | 0.4774 | 0.8086 | 4 |
| Q_sens | P50C50_100|burst|p99_vs_P50C50_100_P5 | P50C50_100_P25 | 0.8714 | 0.8296 | 0.915 | 4 |
| Q_sens | P50C50_100|burst|p999_vs_P50C50_100_P5 | P50C50_100_P25 | 0.8932 | 0.8377 | 0.9654 | 4 |
| Q_sens | P50C50_100|closed|p99_vs_P50C50_100_P5 | P50C50_100_P100 | 5.3464 | 4.7898 | 5.9676 | 4 |
| Q_sens | P50C50_100|closed|p999_vs_P50C50_100_P5 | P50C50_100_P100 | 4.462 | 3.6977 | 5.0778 | 4 |
| Q_sens | P50C50_100|closed|p99_vs_P50C50_100_P5 | P50C50_100_P25 | 1.8681 | 1.7932 | 1.9462 | 4 |
| Q_sens | P50C50_100|closed|p999_vs_P50C50_100_P5 | P50C50_100_P25 | 1.7225 | 1.3447 | 2.1226 | 4 |
| Q_sens | P50C51_50|burst|p99_vs_P50C51_50_P5 | P50C51_50_P100 | 1.1096 | 0.8276 | 1.8309 | 4 |
| Q_sens | P50C51_50|burst|p999_vs_P50C51_50_P5 | P50C51_50_P100 | 1.0985 | 0.798 | 1.8246 | 4 |
| Q_sens | P50C51_50|burst|p99_vs_P50C51_50_P5 | P50C51_50_P25 | 1.1414 | 0.9069 | 1.6007 | 4 |
| Q_sens | P50C51_50|burst|p999_vs_P50C51_50_P5 | P50C51_50_P25 | 1.3172 | 0.932 | 2.3373 | 4 |
| Q_sens | P50C51_50|closed|p99_vs_P50C51_50_P5 | P50C51_50_P100 | 2.7253 | 2.2758 | 3.2634 | 4 |
| Q_sens | P50C51_50|closed|p999_vs_P50C51_50_P5 | P50C51_50_P100 | 2.161 | 1.7838 | 2.7428 | 4 |
| Q_sens | P50C51_50|closed|p99_vs_P50C51_50_P5 | P50C51_50_P25 | 2.216 | 1.9963 | 2.4866 | 4 |
| Q_sens | P50C51_50|closed|p999_vs_P50C51_50_P5 | P50C51_50_P25 | 1.7017 | 1.6134 | 1.7653 | 4 |
| Q_sens | P60C51_100|burst|p99_vs_P60C51_100_P5 | P60C51_100_P100 | 0.6186 | 0.5012 | 0.7634 | 4 |
| Q_sens | P60C51_100|burst|p999_vs_P60C51_100_P5 | P60C51_100_P100 | 0.6336 | 0.5193 | 0.7731 | 4 |
| Q_sens | P60C51_100|burst|p99_vs_P60C51_100_P5 | P60C51_100_P25 | 0.9481 | 0.8591 | 1.0275 | 4 |
| Q_sens | P60C51_100|burst|p999_vs_P60C51_100_P5 | P60C51_100_P25 | 0.9454 | 0.8639 | 1.0292 | 4 |
| Q_sens | P60C51_100|closed|p99_vs_P60C51_100_P5 | P60C51_100_P100 | 6.1053 | 5.876 | 6.3438 | 4 |
| Q_sens | P60C51_100|closed|p999_vs_P60C51_100_P5 | P60C51_100_P100 | 5.4826 | 5.2176 | 5.7461 | 4 |
| Q_sens | P60C51_100|closed|p99_vs_P60C51_100_P5 | P60C51_100_P25 | 1.9743 | 1.915 | 2.0096 | 4 |
| Q_sens | P60C51_100|closed|p999_vs_P60C51_100_P5 | P60C51_100_P25 | 2.1762 | 1.7732 | 3.1336 | 4 |
| Q_sens | P80C40_100|burst|p99_vs_P80C40_100_P5 | P80C40_100_P100 | 0.542 | 0.2637 | 0.8299 | 4 |
| Q_sens | P80C40_100|burst|p999_vs_P80C40_100_P5 | P80C40_100_P100 | 0.5536 | 0.2548 | 0.8648 | 4 |
| Q_sens | P80C40_100|burst|p99_vs_P80C40_100_P5 | P80C40_100_P25 | 0.7403 | 0.499 | 0.9869 | 4 |
| Q_sens | P80C40_100|burst|p999_vs_P80C40_100_P5 | P80C40_100_P25 | 0.7075 | 0.465 | 0.9507 | 4 |
| Q_sens | P80C40_100|closed|p99_vs_P80C40_100_P5 | P80C40_100_P100 | 5.2827 | 4.9118 | 5.6816 | 4 |
| Q_sens | P80C40_100|closed|p999_vs_P80C40_100_P5 | P80C40_100_P100 | 3.8621 | 3.2747 | 4.5549 | 4 |
| Q_sens | P80C40_100|closed|p99_vs_P80C40_100_P5 | P80C40_100_P25 | 1.6461 | 1.5446 | 1.7543 | 4 |
| Q_sens | P80C40_100|closed|p999_vs_P80C40_100_P5 | P80C40_100_P25 | 1.2745 | 1.0338 | 1.5712 | 4 |

### LEC-018 (7 rows)

| track | scope | arm | ratio | lo | hi | n_blocks |
|---|---|---|---|---|---|---|
| micro1 | max_gap_ms_vs_H5 | H10_Bpc | 2.2625 | 2.1293 | 2.3323 | 5 |
| micro1 | max_gap_ms_vs_H5 | H25_Bpc | 3.71 | 3.6693 | 3.7832 | 5 |
| micro1 | max_gap_ms_vs_H5 | H50 | 2.7873 | 2.7091 | 2.9026 | 5 |
| micro1 | max_gap_ms_vs_H5 | H5_Bc | 1.3636 | 1.3334 | 1.4213 | 5 |
| micro1 | max_gap_ms_vs_H5 | H5_Bpc | 1.3485 | 1.3336 | 1.3738 | 5 |
| micro1 | max_gap_ms_vs_H5 | S5_B | 0.657 | 0.5875 | 0.7737 | 5 |
| micro1 | max_gap_ms_vs_H5 | free | 0.389 | 0.2296 | 0.5863 | 5 |

### LEC-039 (7 rows)

| track | scope | arm | ratio | lo | hi | n_blocks |
|---|---|---|---|---|---|---|
| micro1 | max_gap_ms_vs_H5 | H10_Bpc | 1.6625 | 1.1299 | 2.7299 | 5 |
| micro1 | max_gap_ms_vs_H5 | H25_Bpc | 2.4071 | 1.1538 | 4.7622 | 5 |
| micro1 | max_gap_ms_vs_H5 | H50 | 1.611 | 0.8762 | 2.755 | 5 |
| micro1 | max_gap_ms_vs_H5 | H5_Bc | 1.8066 | 0.6209 | 3.9945 | 5 |
| micro1 | max_gap_ms_vs_H5 | H5_Bpc | 1.1144 | 0.66 | 1.8815 | 5 |
| micro1 | max_gap_ms_vs_H5 | S5_B | 0.5556 | 0.3051 | 0.9362 | 5 |
| micro1 | max_gap_ms_vs_H5 | free | 1.5978 | 0.9077 | 2.6336 | 5 |


## Notes and anomalies (kept as measured, nothing filtered)

- **wait_sum_ms is `None` on all four kernels.** `/proc/<pid>/sched` on these kernels does not expose `se.wait_sum` to the parser; the K_burst table therefore reports max gap, throttled_usec, nonvoluntary context switches and steal only. Voluntary switches are 0 in every arm on every node (the worker never sleeps).
- **K_burst medians (4 blocks).** LEC-069 (EEVDF): H5 gap 13.66 ms / throttled 4,113,130 us / nonvol 1228; H25 28.74 / 2,587,606 / 389; H50 50.62 / 2,213,378 / 196; H100 55.59 / 401,844 / 182; steal 0.00%. LEC-058 (EEVDF): H5 43.65 / 4,155,880 / 1296; H25 42.38 / 2,581,044 / 342; H50 47.89 / 1,863,467 / 258; H100 64.42 / 168,611 / 134; steal 0.00%. LEC-018 (CFS aarch64): H5 12.02 / 4,125,704 / 1569; H25 20.40 / 3,073,286 / 909; H50 32.41 / 2,102,683 / 819; H100 52.54 / 280,042 / 799; steal 0.11–0.14%. LEC-039 (CFS x86_64): H5 14.00 / 4,074,044 / 1585; H25 30.55 / 2,922,678 / 863; H50 35.41 / 2,021,241 / 857; H100 58.92 / 0 / 627; steal 0.19–0.55%.
- **M_model overall MAE.** LEC-069: 5.125 ms across all impulses and waves (finite-wave E_model +18.30 to +37.01 ms; impulses E_model 0.00–6.16 ms, median absolute relative error 0.0–17.9%). LEC-058: 4.125 ms. Full per-cell tables are in each node REPORT.md.
- **C_live_rate window telemetry (LEC-069, 896 windows per arm/mode).** APC_400ms burst: 176 switches, 88 rollbacks, 19.64% of windows at H100; closed: 0/0. APC_rate_1w burst: 10 switches, 1 rollback, 98.55% H100; closed: 6 switches, 6 rollbacks, 0.33% H100. APC_rate_2w burst: 8 switches, 0 rollbacks, 97.32% H100; closed: 6 switches, 6 rollbacks, 0.22% H100. H5/H100 fixed arms: 0 switches. sched_rps equals comp_rps in every arm (burst 3000.0; closed 5449.7–5543.7).
- **058 micro1 and K_burst are noisier than 018/039/069** (e.g. micro1 H5 max-gap median 43.65 ms, wide CIs); they are reported as computed and not excluded.
- **File naming**: chunk names use the kit node field (hostname): `round13_VM-16-7-debian_*` (LEC-069), `round13_iZwz9a7qbq8w6z0cj035o1Z_*` (LEC-058), `round13_localhost_*` (LEC-018 and LEC-039). Directories are named by LEC code; SHA256SUMS.txt refers to the original names. Largest chunk 10,490,716 bytes (< 10.5 MiB).
- **Cleanup** (after pulling and verifying): /tmp/r13_bin, /tmp/r13_work_*, /tmp/r13_* removed on LEC-069, LEC-058, LEC-018, LEC-039; empty /sys/fs/cgroup/r13_delegated removed with rmdir. No service, governor, scheduler or kernel parameter was changed; nothing was installed on any node.
- **Trace mode**: LEC-069 and LEC-058 ran with --trace-mode audit; LEC-018/LEC-039 ran micro13 with the default, which is also audit. The kit has no separate pilot stage; launch.py ran the tracks directly.

