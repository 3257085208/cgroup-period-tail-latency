# Round 14 — execution status (LEC-069 + LEC-058, parallel)

Kit: repository 3257085208/SCI-II, master at 95c3cc77d1dbd206267f946c3f2b11462af8c24c. sha256sum -c KIT.sha256 = 13/13 OK on local and both nodes. Local python3 -B test_r14.py --quick: 3 tests OK. On each node python3 -B test_r14.py: Ran 4 tests, OK (includes C11 http_work E2E mock and ZIP/SHA256 packaging checks).

Red lines: no round14 source/parameter/seed/threshold was modified; v11, v12, v13, round12, round13 untouched; --allow-busy / --skip-kit-check / --blocks / --scale-s were never passed; no block, arm or stage was dropped, filtered or re-run; only LEC-069 and LEC-058 were contacted (LEC-018, LEC-039, LEC-005, unreachable hosts, bare-metal and newly rented hosts were not touched; LEC-065 was not touched); no force-push; no file above 10.5 MiB.

## Stage-0 preflight (preflight.py --strict, DELEGATED_SUBTREE=/sys/fs/cgroup/r14_delegated with an empty subtree)

| Node | Host key (platform.node) | Arch / kernel / scheduler | CPU model / virt | vCPU / RAM / disk free | Role | load1 | idle % | steal % | redis_lua_us | Redis / gcc |
|---|---|---|---|---|---|---:|---:|---:|---:|---|
| LEC-069 | VM-16-7-debian | x86_64 / 6.12.107+deb13-amd64 / EEVDF | AMD EPYC 7K62 48-Core Processor / kvm | 2 / 1973.6 MB / 38699.2 MB | 2vcpu_app | 0.03 | 95.96 | 0.0 | 83.54 | 8.0.2 / /usr/bin/gcc |
| LEC-058 | iZwz9a7qbq8w6z0cj035o1Z | x86_64 / 6.12.105+deb13-amd64 / EEVDF | Intel(R) Xeon(R) Platinum / kvm | 2 / 1746.9 MB / 34218.3 MB | 2vcpu_app | 0.14 | 99.0 | 0.0 | 82.27 | 8.0.2 / /usr/bin/gcc |

Both: skip_reasons = [], active_services = [], no warnings. The launch-time preflight written by launch.py into results/<NODE>/preflight.json reports for LEC-069 load1 0.09, idle 100.0 %, steal 0.0 %, redis_lua_us 79.66; for LEC-058 load1 0.34, idle 100.0 %, steal 0.0 %, redis_lua_us 80.72; both recommended_role 2vcpu_app and both passed the built-in gate (launch.py raises if recommended_role == SKIP and --allow-busy was not passed). The stage-0 JSON files lived at /tmp/r14_pre_<NODE>.json and were removed by the instructed /tmp/r14_* cleanup; the retained per-node preflight.json is the launch-time record.

## Formal runs

| Node | Profile / trace | Tracks | Started (UTC) | Finished | Result dir | Files | Size | SHA256SUMS | max_archive_bytes |
|---|---|---|---|---|---|---:|---:|---|---:|
| LEC-069 | lec069 / audit | C_ablation (6 blocks) then C_live_10 (10 blocks) | 2026-12-17T02:38:57Z | 2026-12-17T05:54Z (SHA256SUMS.txt present at 13:54 local; watcher check) | results/LEC-069/ | 26 | 111 MB | 26/26 OK | 7,592,472 |
| LEC-058 | lec058 / audit | C_live_10 (10 blocks) | 2026-12-17T02:38:57Z | before 2026-12-17T04:58Z (SHA256SUMS.txt present at the 12:58 local watcher check) | results/LEC-058/ | 15 | 57 MB | 15/15 OK | 7,332,300 |

Archive names use the kit node field: round14_VM-16-7-debian_* (LEC-069) and round14_iZwz9a7qbq8w6z0cj035o1Z_* (LEC-058). Each result directory also contains REPORT.md, comparison.csv, summary.json, freeze.json, preflight.json, MANIFEST.json, SHA256SUMS.txt, block_effects_C_ablation.csv (069 only) and block_effects_C_live_10.csv. No __pycache__ is present.

## LEC-069 — C_ablation (6 paired blocks, 5 arms, 3 regimes each: burst / poisson_3k / closed)

Arm medians (median over blocks of per-arm medians), node LEC-069, track C_ablation:

| arm | mode | p50 ms | p95 ms | p99 ms | p99.9 ms | steady p99 ms | steady p99.9 ms | sched RPS | comp RPS | max disp p99 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| APC_combined | burst | 43.04 | 66.473 | 72.749 | 96.574 | 71.044 | 74.677 | 3000.0 | 3000.0 | 1.551 |
| APC_combined | closed | 1.557 | 7.172 | 10.601 | 13.876 | 10.602 | 13.879 | 5374.0 | 5374.0 | 0.0 |
| APC_combined | poisson_3k | 0.621 | 1.429 | 3.933 | 18.099 | 3.123 | 14.657 | 2996.8 | 2996.8 | 0.947 |
| APC_rate_only | burst | 41.64 | 65.361 | 88.358 | 119.907 | 86.244 | 120.212 | 3000.0 | 3000.0 | 6.9 |
| APC_rate_only | closed | 1.541 | 7.223 | 9.121 | 12.617 | 9.112 | 11.728 | 5445.6 | 5445.6 | 0.0 |
| APC_rate_only | poisson_3k | 0.616 | 1.393 | 2.527 | 13.234 | 2.485 | 13.448 | 3009.8 | 3009.8 | 0.943 |
| APC_slot_only | burst | 35.173 | 56.921 | 74.455 | 101.067 | 63.473 | 93.419 | 3000.0 | 3000.0 | 3.954 |
| APC_slot_only | closed | 1.536 | 7.712 | 9.836 | 13.803 | 9.862 | 13.815 | 5434.4 | 5434.4 | 0.0 |
| APC_slot_only | poisson_3k | 0.618 | 1.418 | 3.231 | 15.037 | 3.153 | 14.98 | 2996.9 | 2996.9 | 0.945 |
| H100 | burst | 35.017 | 56.571 | 65.776 | 113.341 | 65.494 | 88.881 | 3000.0 | 3000.0 | 5.994 |
| H100 | closed | 1.438 | 2.023 | 52.633 | 53.456 | 52.636 | 53.461 | 5417.6 | 5417.6 | 0.0 |
| H100 | poisson_3k | 0.611 | 1.376 | 2.235 | 10.383 | 2.242 | 10.409 | 2996.8 | 2996.8 | 0.945 |
| H5 | burst | 73.554 | 96.996 | 104.811 | 118.565 | 104.731 | 118.614 | 3000.0 | 3000.0 | 0.717 |
| H5 | closed | 1.521 | 7.299 | 10.819 | 13.995 | 10.823 | 14.021 | 5460.0 | 5460.0 | 0.0 |
| H5 | poisson_3k | 0.618 | 1.417 | 3.035 | 14.415 | 2.994 | 14.269 | 2997.2 | 2997.2 | 0.954 |

ctrl_telemetry, node LEC-069, track C_ablation (steal_pct_max = 0.0):

| arm | mode | n_windows | switches | rollbacks | pct_H100 | median_slot_frac | median_slot_cv | median_sched_rps | median_comp_rps |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| APC_combined | burst | 672 | 6 | 0 | 99.4 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_combined | closed | 672 | 0 | 0 | 0.0 | 1.0 | 0.16 | 5386.2 | 5386.2 |
| APC_combined | poisson_3k | 672 | 4 | 4 | 0.6 | 1.0 | 0.127 | 3000.0 | 3000.0 |
| APC_rate_only | burst | 672 | 6 | 0 | 99.4 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_rate_only | closed | 672 | 4 | 4 | 0.45 | 1.0 | 0.132 | 5435.0 | 5435.0 |
| APC_rate_only | poisson_3k | 672 | 2 | 0 | 100.0 | 1.0 | 0.127 | 3005.0 | 3007.5 |
| APC_slot_only | burst | 672 | 6 | 0 | 99.7 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_slot_only | closed | 672 | 0 | 0 | 0.0 | 1.0 | 0.164 | 5446.2 | 5446.2 |
| APC_slot_only | poisson_3k | 672 | 4 | 4 | 0.6 | 1.0 | 0.127 | 2995.0 | 2995.0 |
| H100 | burst | 672 | 0 | 0 | 100.0 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| H100 | closed | 672 | 0 | 0 | 100.0 | 0.75 | 0.855 | 5452.5 | 5452.5 |
| H100 | poisson_3k | 672 | 0 | 0 | 100.0 | 1.0 | 0.129 | 2992.5 | 2992.5 |
| H5 | burst | 672 | 0 | 0 | 0.0 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| H5 | closed | 672 | 0 | 0 | 0.0 | 1.0 | 0.12 | 5480.0 | 5480.0 |
| H5 | poisson_3k | 672 | 0 | 0 | 0.0 | 1.0 | 0.128 | 3000.0 | 3000.0 |

Complete comparison.csv rows for C_ablation (64 rows):

track: C_ablation | node: LEC-069 | rows: 64

| scope | arm | ratio | lo | hi | n_blocks |
|---|---|---:|---:|---:|---:|
| burst_poisson3k_closed|burst|p99_vs_H5 | APC_combined | 0.6785 | 0.5887 | 0.7883 | 6 |
| burst_poisson3k_closed|burst|p999_vs_H5 | APC_combined | 0.8114 | 0.7438 | 0.895 | 6 |
| burst_poisson3k_closed|burst|steady_p99_vs_H5 | APC_combined | 0.6569 | 0.5608 | 0.7732 | 6 |
| burst_poisson3k_closed|burst|steady_p999_vs_H5 | APC_combined | 0.6318 | 0.5692 | 0.7051 | 6 |
| burst_poisson3k_closed|burst|p99_vs_H5 | APC_rate_only | 0.8084 | 0.6934 | 0.938 | 6 |
| burst_poisson3k_closed|burst|p999_vs_H5 | APC_rate_only | 0.9645 | 0.8306 | 1.0996 | 6 |
| burst_poisson3k_closed|burst|steady_p99_vs_H5 | APC_rate_only | 0.7505 | 0.6049 | 0.9096 | 6 |
| burst_poisson3k_closed|burst|steady_p999_vs_H5 | APC_rate_only | 0.9331 | 0.7545 | 1.1026 | 6 |
| burst_poisson3k_closed|burst|p99_vs_H5 | APC_slot_only | 0.7079 | 0.5936 | 0.8431 | 6 |
| burst_poisson3k_closed|burst|p999_vs_H5 | APC_slot_only | 0.8707 | 0.7872 | 0.9651 | 6 |
| burst_poisson3k_closed|burst|steady_p99_vs_H5 | APC_slot_only | 0.6641 | 0.5524 | 0.8037 | 6 |
| burst_poisson3k_closed|burst|steady_p999_vs_H5 | APC_slot_only | 0.7466 | 0.6061 | 0.9064 | 6 |
| burst_poisson3k_closed|burst|p99_vs_H5 | H100 | 0.6601 | 0.5516 | 0.794 | 6 |
| burst_poisson3k_closed|burst|p999_vs_H5 | H100 | 0.9102 | 0.7976 | 1.0527 | 6 |
| burst_poisson3k_closed|burst|steady_p99_vs_H5 | H100 | 0.6549 | 0.5453 | 0.7926 | 6 |
| burst_poisson3k_closed|burst|steady_p999_vs_H5 | H100 | 0.6979 | 0.5513 | 0.867 | 6 |
| burst_poisson3k_closed|closed|p99_vs_H5 | APC_combined | 1.0388 | 0.8855 | 1.2664 | 6 |
| burst_poisson3k_closed|closed|p999_vs_H5 | APC_combined | 1.0066 | 0.887 | 1.1471 | 6 |
| burst_poisson3k_closed|closed|steady_p99_vs_H5 | APC_combined | 1.0388 | 0.8853 | 1.2654 | 6 |
| burst_poisson3k_closed|closed|steady_p999_vs_H5 | APC_combined | 1.0063 | 0.8877 | 1.1453 | 6 |
| burst_poisson3k_closed|closed|p99_vs_H5 | APC_rate_only | 0.9179 | 0.7677 | 1.1504 | 6 |
| burst_poisson3k_closed|closed|p999_vs_H5 | APC_rate_only | 0.9585 | 0.8195 | 1.2175 | 6 |
| burst_poisson3k_closed|closed|steady_p99_vs_H5 | APC_rate_only | 0.9151 | 0.7641 | 1.1482 | 6 |
| burst_poisson3k_closed|closed|steady_p999_vs_H5 | APC_rate_only | 0.9036 | 0.767 | 1.1338 | 6 |
| burst_poisson3k_closed|closed|p99_vs_H5 | APC_slot_only | 0.9327 | 0.81 | 1.0471 | 6 |
| burst_poisson3k_closed|closed|p999_vs_H5 | APC_slot_only | 0.9764 | 0.9175 | 1.0424 | 6 |
| burst_poisson3k_closed|closed|steady_p99_vs_H5 | APC_slot_only | 0.9337 | 0.8108 | 1.0475 | 6 |
| burst_poisson3k_closed|closed|steady_p999_vs_H5 | APC_slot_only | 0.9827 | 0.925 | 1.0441 | 6 |
| burst_poisson3k_closed|closed|p99_vs_H5 | H100 | 5.0238 | 4.6356 | 5.6097 | 6 |
| burst_poisson3k_closed|closed|p999_vs_H5 | H100 | 3.8684 | 3.5138 | 4.3199 | 6 |
| burst_poisson3k_closed|closed|steady_p99_vs_H5 | H100 | 5.0228 | 4.6344 | 5.6077 | 6 |
| burst_poisson3k_closed|closed|steady_p999_vs_H5 | H100 | 3.8641 | 3.5146 | 4.31 | 6 |
| burst_poisson3k_closed|poisson_3k|p99_vs_H5 | APC_combined | 1.1065 | 0.9648 | 1.2727 | 6 |
| burst_poisson3k_closed|poisson_3k|p999_vs_H5 | APC_combined | 1.451 | 1.0421 | 2.4414 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5 | APC_combined | 1.0215 | 0.9104 | 1.1616 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5 | APC_combined | 1.0739 | 0.906 | 1.2376 | 6 |
| burst_poisson3k_closed|poisson_3k|p99_vs_H5 | APC_rate_only | 0.7699 | 0.644 | 0.8937 | 6 |
| burst_poisson3k_closed|poisson_3k|p999_vs_H5 | APC_rate_only | 0.8258 | 0.6906 | 0.9767 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5 | APC_rate_only | 0.7637 | 0.6401 | 0.8828 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5 | APC_rate_only | 0.8282 | 0.6876 | 0.9848 | 6 |
| burst_poisson3k_closed|poisson_3k|p99_vs_H5 | APC_slot_only | 0.9894 | 0.8199 | 1.1803 | 6 |
| burst_poisson3k_closed|poisson_3k|p999_vs_H5 | APC_slot_only | 1.0027 | 0.7729 | 1.2601 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5 | APC_slot_only | 0.9635 | 0.788 | 1.1689 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5 | APC_slot_only | 0.9813 | 0.7503 | 1.2682 | 6 |
| burst_poisson3k_closed|poisson_3k|p99_vs_H5 | H100 | 0.695 | 0.6022 | 0.7869 | 6 |
| burst_poisson3k_closed|poisson_3k|p999_vs_H5 | H100 | 0.71 | 0.5856 | 0.8466 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5 | H100 | 0.6993 | 0.6004 | 0.8048 | 6 |
| burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5 | H100 | 0.7066 | 0.5763 | 0.8572 | 6 |
| burst_poisson3k_closed|both_all|p99_vs_H5 | APC_combined | 0.8395 | 0.7379 | 0.9586 | 6 |
| burst_poisson3k_closed|both_steady|p99_vs_H5 | APC_combined | 0.8261 | 0.7238 | 0.9468 | 6 |
| burst_poisson3k_closed|both_all|p99_vs_H5 | APC_rate_only | 0.8614 | 0.7614 | 1.0106 | 6 |
| burst_poisson3k_closed|both_steady|p99_vs_H5 | APC_rate_only | 0.8287 | 0.7138 | 0.98 | 6 |
| burst_poisson3k_closed|both_all|p99_vs_H5 | APC_slot_only | 0.8125 | 0.7147 | 0.9225 | 6 |
| burst_poisson3k_closed|both_steady|p99_vs_H5 | APC_slot_only | 0.7874 | 0.6891 | 0.9033 | 6 |
| burst_poisson3k_closed|both_all|p99_vs_H5 | H100 | 1.821 | 1.5997 | 2.0907 | 6 |
| burst_poisson3k_closed|both_steady|p99_vs_H5 | H100 | 1.8137 | 1.5888 | 2.0855 | 6 |
| burst_poisson3k_closed|joint3_all|p99_vs_H5 | APC_combined | 0.9205 | 0.838 | 0.9865 | 6 |
| burst_poisson3k_closed|joint3_steady|p99_vs_H5 | APC_combined | 0.8867 | 0.8121 | 0.9626 | 6 |
| burst_poisson3k_closed|joint3_all|p99_vs_H5 | APC_rate_only | 0.8298 | 0.7721 | 0.8883 | 6 |
| burst_poisson3k_closed|joint3_steady|p99_vs_H5 | APC_rate_only | 0.8065 | 0.7376 | 0.8732 | 6 |
| burst_poisson3k_closed|joint3_all|p99_vs_H5 | APC_slot_only | 0.8677 | 0.8271 | 0.9284 | 6 |
| burst_poisson3k_closed|joint3_steady|p99_vs_H5 | APC_slot_only | 0.8422 | 0.7854 | 0.9137 | 6 |
| burst_poisson3k_closed|joint3_all|p99_vs_H5 | H100 | 1.3209 | 1.243 | 1.3957 | 6 |
| burst_poisson3k_closed|joint3_steady|p99_vs_H5 | H100 | 1.32 | 1.2387 | 1.4028 | 6 |

## LEC-069 — C_live_10 (10 blocks)

Arm medians (median over blocks of per-arm medians), node LEC-069, track C_live_10:

| arm | mode | p50 ms | p95 ms | p99 ms | p99.9 ms | steady p99 ms | steady p99.9 ms | sched RPS | comp RPS | max disp p99 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| APC_rate_1w | burst | 40.764 | 77.817 | 83.961 | 108.566 | 82.773 | 107.001 | 3000.0 | 3000.0 | 6.371 |
| APC_rate_1w | closed | 1.525 | 7.748 | 11.165 | 15.425 | 11.103 | 15.317 | 5465.3 | 5465.3 | 0.0 |
| APC_rate_2w | burst | 43.059 | 90.739 | 96.62 | 104.647 | 96.516 | 104.578 | 3000.0 | 3000.0 | 6.064 |
| APC_rate_2w | closed | 1.531 | 7.466 | 10.353 | 14.557 | 10.346 | 14.536 | 5434.5 | 5434.5 | 0.0 |
| H100 | burst | 37.754 | 71.839 | 84.969 | 112.244 | 81.438 | 100.496 | 3000.0 | 3000.0 | 9.529 |
| H100 | closed | 1.435 | 1.818 | 51.052 | 54.067 | 51.052 | 54.071 | 5466.9 | 5466.9 | 0.0 |
| H5 | burst | 73.763 | 97.709 | 105.428 | 115.411 | 105.423 | 115.565 | 3000.0 | 3000.0 | 3.389 |
| H5 | closed | 1.539 | 7.545 | 9.433 | 14.052 | 9.49 | 14.04 | 5435.4 | 5435.4 | 0.0 |

ctrl_telemetry, node LEC-069, track C_live_10 (steal_pct_max = 0.0):

| arm | mode | n_windows | switches | rollbacks | pct_H100 | median_slot_frac | median_slot_cv | median_sched_rps | median_comp_rps |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| APC_rate_1w | burst | 2240 | 20 | 0 | 99.11 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_rate_1w | closed | 2240 | 15 | 15 | 0.27 | 1.0 | 0.142 | 5465.0 | 5465.0 |
| APC_rate_2w | burst | 2240 | 20 | 0 | 98.21 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_rate_2w | closed | 2240 | 15 | 15 | 0.22 | 1.0 | 0.143 | 5442.5 | 5442.5 |
| H100 | burst | 2240 | 0 | 0 | 100.0 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| H100 | closed | 2240 | 0 | 0 | 100.0 | 0.75 | 0.859 | 5480.0 | 5480.0 |
| H5 | burst | 2240 | 0 | 0 | 0.0 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| H5 | closed | 2240 | 0 | 0 | 0.0 | 1.0 | 0.146 | 5440.0 | 5440.0 |

Per-block distribution, node LEC-069, track C_live_10 (n = blocks; min/median/max of per-block p99 ratio vs the H5 arm of the same block; k = number of blocks with ratio < 1). JOINT_ALL_MODES rows contain only ratios.

| arm | mode | n | all-window ratio min/med/max | k<1 | steady ratio min/med/max | k<1 | arm p99 range ms | H5 p99 range ms |
|---|---|---:|---|---:|---|---:|---|---|
| H5 | burst | 10 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 99.53..171.94 | 99.53..171.94 |
| H5 | closed | 10 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 7.99..12.14 | 7.99..12.14 |
| H100 | burst | 10 | 0.525 / 0.660 / 1.155 | 9 | 0.513 / 0.655 / 1.149 | 9 | 54.97..122.76 | 99.53..171.94 |
| H100 | closed | 10 | 4.288 / 5.455 / 6.385 | 0 | 4.287 / 5.441 / 6.386 | 0 | 49.92..52.80 | 7.99..12.14 |
| H100 | JOINT_ALL_MODES | 10 | 1.693 / 1.882 / 2.560 | 0 | 1.678 / 1.848 / 2.546 | 0 | - | - |
| APC_rate_1w | burst | 10 | 0.369 / 0.775 / 0.999 | 10 | 0.353 / 0.739 / 1.009 | 9 | 60.07..104.95 | 99.53..171.94 |
| APC_rate_1w | closed | 10 | 0.705 / 1.090 / 1.456 | 3 | 0.698 / 1.090 / 1.422 | 3 | 8.38..12.76 | 7.99..12.14 |
| APC_rate_1w | JOINT_ALL_MODES | 10 | 0.733 / 0.851 / 1.147 | 7 | 0.708 / 0.832 / 1.146 | 7 | - | - |
| APC_rate_2w | burst | 10 | 0.570 / 0.826 / 1.020 | 9 | 0.519 / 0.761 / 1.015 | 9 | 72.28..104.94 | 99.53..171.94 |
| APC_rate_2w | closed | 10 | 0.697 / 1.097 / 1.282 | 3 | 0.696 / 1.096 / 1.278 | 3 | 8.11..12.42 | 7.99..12.14 |
| APC_rate_2w | JOINT_ALL_MODES | 10 | 0.766 / 0.923 / 1.119 | 8 | 0.635 / 0.847 / 1.117 | 8 | - | - |

Complete comparison.csv rows for C_live_10, LEC-069 (30 rows):

track: C_live_10 | node: LEC-069 | rows: 30

| scope | arm | ratio | lo | hi | n_blocks |
|---|---|---:|---:|---:|---:|
| periodic_200ms|burst|p99_vs_H5 | APC_rate_1w | 0.7393 | 0.6115 | 0.8633 | 10 |
| periodic_200ms|burst|p999_vs_H5 | APC_rate_1w | 0.8283 | 0.6875 | 0.9431 | 10 |
| periodic_200ms|burst|steady_p99_vs_H5 | APC_rate_1w | 0.6985 | 0.5672 | 0.8398 | 10 |
| periodic_200ms|burst|steady_p999_vs_H5 | APC_rate_1w | 0.7615 | 0.5868 | 0.921 | 10 |
| periodic_200ms|burst|p99_vs_H5 | APC_rate_2w | 0.8263 | 0.7438 | 0.9079 | 10 |
| periodic_200ms|burst|p999_vs_H5 | APC_rate_2w | 0.8159 | 0.6886 | 0.9314 | 10 |
| periodic_200ms|burst|steady_p99_vs_H5 | APC_rate_2w | 0.7314 | 0.6251 | 0.8564 | 10 |
| periodic_200ms|burst|steady_p999_vs_H5 | APC_rate_2w | 0.7691 | 0.6336 | 0.9104 | 10 |
| periodic_200ms|burst|p99_vs_H5 | H100 | 0.7334 | 0.6236 | 0.8697 | 10 |
| periodic_200ms|burst|p999_vs_H5 | H100 | 0.873 | 0.6933 | 1.0746 | 10 |
| periodic_200ms|burst|steady_p99_vs_H5 | H100 | 0.7248 | 0.6125 | 0.8654 | 10 |
| periodic_200ms|burst|steady_p999_vs_H5 | H100 | 0.7442 | 0.6043 | 0.914 | 10 |
| periodic_200ms|closed|p99_vs_H5 | APC_rate_1w | 1.0878 | 0.9489 | 1.2312 | 10 |
| periodic_200ms|closed|p999_vs_H5 | APC_rate_1w | 1.0501 | 0.9336 | 1.1781 | 10 |
| periodic_200ms|closed|steady_p99_vs_H5 | APC_rate_1w | 1.0828 | 0.9448 | 1.2237 | 10 |
| periodic_200ms|closed|steady_p999_vs_H5 | APC_rate_1w | 1.0436 | 0.9295 | 1.1691 | 10 |
| periodic_200ms|closed|p99_vs_H5 | APC_rate_2w | 1.04 | 0.9128 | 1.1597 | 10 |
| periodic_200ms|closed|p999_vs_H5 | APC_rate_2w | 1.0413 | 0.9365 | 1.1494 | 10 |
| periodic_200ms|closed|steady_p99_vs_H5 | APC_rate_2w | 1.0386 | 0.9117 | 1.1577 | 10 |
| periodic_200ms|closed|steady_p999_vs_H5 | APC_rate_2w | 1.0013 | 0.9004 | 1.1033 | 10 |
| periodic_200ms|closed|p99_vs_H5 | H100 | 5.2748 | 4.8446 | 5.6979 | 10 |
| periodic_200ms|closed|p999_vs_H5 | H100 | 3.8412 | 3.5665 | 4.1333 | 10 |
| periodic_200ms|closed|steady_p99_vs_H5 | H100 | 5.2729 | 4.8456 | 5.695 | 10 |
| periodic_200ms|closed|steady_p999_vs_H5 | H100 | 3.8446 | 3.5677 | 4.1376 | 10 |
| periodic_200ms|both_all|p99_vs_H5 | APC_rate_1w | 0.8968 | 0.8233 | 0.9804 | 10 |
| periodic_200ms|both_steady|p99_vs_H5 | APC_rate_1w | 0.8697 | 0.7851 | 0.9671 | 10 |
| periodic_200ms|both_all|p99_vs_H5 | APC_rate_2w | 0.927 | 0.8671 | 0.9918 | 10 |
| periodic_200ms|both_steady|p99_vs_H5 | APC_rate_2w | 0.8716 | 0.7894 | 0.9598 | 10 |
| periodic_200ms|both_all|p99_vs_H5 | H100 | 1.9669 | 1.8329 | 2.1387 | 10 |
| periodic_200ms|both_steady|p99_vs_H5 | H100 | 1.9549 | 1.8171 | 2.1308 | 10 |

## LEC-058 — C_live_10 (10 blocks)

Arm medians (median over blocks of per-arm medians), node LEC-058, track C_live_10:

| arm | mode | p50 ms | p95 ms | p99 ms | p99.9 ms | steady p99 ms | steady p99.9 ms | sched RPS | comp RPS | max disp p99 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| APC_rate_1w | burst | 53.165 | 78.804 | 86.483 | 106.215 | 83.562 | 105.79 | 3000.0 | 3000.0 | 1.12 |
| APC_rate_1w | closed | 1.625 | 7.533 | 9.699 | 13.199 | 9.66 | 12.761 | 5157.9 | 5157.9 | 0.0 |
| APC_rate_2w | burst | 39.757 | 65.73 | 87.425 | 111.459 | 77.371 | 106.863 | 3000.0 | 3000.0 | 1.101 |
| APC_rate_2w | closed | 1.621 | 7.41 | 10.986 | 14.098 | 10.984 | 13.861 | 5158.1 | 5158.1 | 0.0 |
| H100 | burst | 36.987 | 77.463 | 85.989 | 125.379 | 84.783 | 107.607 | 3000.0 | 3000.0 | 1.406 |
| H100 | closed | 1.515 | 1.912 | 52.759 | 53.984 | 52.761 | 53.987 | 5226.1 | 5226.1 | 0.0 |
| H5 | burst | 77.3 | 100.59 | 106.125 | 110.182 | 105.958 | 110.121 | 3000.0 | 3000.0 | 1.024 |
| H5 | closed | 1.619 | 7.86 | 9.584 | 15.231 | 9.591 | 15.234 | 5155.6 | 5155.6 | 0.0 |

ctrl_telemetry, node LEC-058, track C_live_10 (steal_pct_max = 0.0):

| arm | mode | n_windows | switches | rollbacks | pct_H100 | median_slot_frac | median_slot_cv | median_sched_rps | median_comp_rps |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| APC_rate_1w | burst | 2240 | 21 | 1 | 99.02 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_rate_1w | closed | 2240 | 17 | 16 | 0.31 | 1.0 | 0.152 | 5145.0 | 5145.0 |
| APC_rate_2w | burst | 2240 | 20 | 0 | 98.21 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| APC_rate_2w | closed | 2240 | 15 | 15 | 0.27 | 1.0 | 0.141 | 5152.5 | 5152.5 |
| H100 | burst | 2240 | 0 | 0 | 100.0 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| H100 | closed | 2240 | 0 | 0 | 100.0 | 0.8 | 0.855 | 5210.0 | 5210.0 |
| H5 | burst | 2240 | 0 | 0 | 0.0 | 0.3 | 1.992 | 3000.0 | 3000.0 |
| H5 | closed | 2240 | 0 | 0 | 0.0 | 1.0 | 0.144 | 5155.0 | 5155.0 |

Per-block distribution, node LEC-058, track C_live_10 (n = blocks; min/median/max of per-block p99 ratio vs the H5 arm of the same block; k = number of blocks with ratio < 1). JOINT_ALL_MODES rows contain only ratios.

| arm | mode | n | all-window ratio min/med/max | k<1 | steady ratio min/med/max | k<1 | arm p99 range ms | H5 p99 range ms |
|---|---|---:|---|---:|---|---:|---|---|
| H5 | burst | 10 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 104.01..107.12 | 104.01..107.12 |
| H5 | closed | 10 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 8.45..12.62 | 8.45..12.62 |
| H100 | burst | 10 | 0.539 / 0.815 / 1.017 | 9 | 0.532 / 0.804 / 1.012 | 9 | 56.84..106.32 | 104.01..107.12 |
| H100 | closed | 10 | 4.142 / 5.531 / 6.397 | 0 | 4.140 / 5.528 / 6.397 | 0 | 50.98..54.06 | 8.45..12.62 |
| H100 | JOINT_ALL_MODES | 10 | 1.495 / 2.068 / 2.453 | 0 | 1.488 / 2.042 / 2.446 | 0 | - | - |
| APC_rate_1w | burst | 10 | 0.575 / 0.824 / 1.001 | 9 | 0.538 / 0.773 / 1.001 | 9 | 60.13..106.01 | 104.01..107.12 |
| APC_rate_1w | closed | 10 | 0.768 / 1.029 / 1.473 | 4 | 0.764 / 1.025 / 1.471 | 4 | 8.03..12.61 | 8.45..12.62 |
| APC_rate_1w | JOINT_ALL_MODES | 10 | 0.752 / 0.911 / 1.192 | 8 | 0.742 / 0.878 / 1.191 | 8 | - | - |
| APC_rate_2w | burst | 10 | 0.718 / 0.839 / 1.003 | 9 | 0.534 / 0.761 / 1.002 | 9 | 75.06..106.88 | 104.01..107.12 |
| APC_rate_2w | closed | 10 | 0.883 / 1.063 / 1.450 | 3 | 0.884 / 1.062 / 1.450 | 3 | 8.25..13.23 | 8.45..12.62 |
| APC_rate_2w | JOINT_ALL_MODES | 10 | 0.836 / 0.950 / 1.139 | 7 | 0.721 / 0.849 / 1.089 | 7 | - | - |

Complete comparison.csv rows for C_live_10, LEC-058 (30 rows):

track: C_live_10 | node: LEC-058 | rows: 30

| scope | arm | ratio | lo | hi | n_blocks |
|---|---|---:|---:|---:|---:|
| periodic_200ms|burst|p99_vs_H5 | APC_rate_1w | 0.8121 | 0.7232 | 0.9029 | 10 |
| periodic_200ms|burst|p999_vs_H5 | APC_rate_1w | 1.0917 | 0.8839 | 1.3318 | 10 |
| periodic_200ms|burst|steady_p99_vs_H5 | APC_rate_1w | 0.7697 | 0.6644 | 0.8831 | 10 |
| periodic_200ms|burst|steady_p999_vs_H5 | APC_rate_1w | 0.9569 | 0.7659 | 1.1694 | 10 |
| periodic_200ms|burst|p99_vs_H5 | APC_rate_2w | 0.8272 | 0.7781 | 0.88 | 10 |
| periodic_200ms|burst|p999_vs_H5 | APC_rate_2w | 1.0567 | 0.8842 | 1.2562 | 10 |
| periodic_200ms|burst|steady_p99_vs_H5 | APC_rate_2w | 0.712 | 0.6247 | 0.8058 | 10 |
| periodic_200ms|burst|steady_p999_vs_H5 | APC_rate_2w | 0.9082 | 0.7052 | 1.1501 | 10 |
| periodic_200ms|burst|p99_vs_H5 | H100 | 0.744 | 0.6244 | 0.8803 | 10 |
| periodic_200ms|burst|p999_vs_H5 | H100 | 0.9663 | 0.867 | 1.0943 | 10 |
| periodic_200ms|burst|steady_p99_vs_H5 | H100 | 0.7375 | 0.6177 | 0.8744 | 10 |
| periodic_200ms|burst|steady_p999_vs_H5 | H100 | 0.8537 | 0.7696 | 0.9398 | 10 |
| periodic_200ms|closed|p99_vs_H5 | APC_rate_1w | 1.0282 | 0.9092 | 1.1711 | 10 |
| periodic_200ms|closed|p999_vs_H5 | APC_rate_1w | 0.9372 | 0.82 | 1.0878 | 10 |
| periodic_200ms|closed|steady_p99_vs_H5 | APC_rate_1w | 1.0186 | 0.9007 | 1.1589 | 10 |
| periodic_200ms|closed|steady_p999_vs_H5 | APC_rate_1w | 0.9189 | 0.7886 | 1.0779 | 10 |
| periodic_200ms|closed|p99_vs_H5 | APC_rate_2w | 1.091 | 0.9967 | 1.2018 | 10 |
| periodic_200ms|closed|p999_vs_H5 | APC_rate_2w | 0.9713 | 0.8901 | 1.0746 | 10 |
| periodic_200ms|closed|steady_p99_vs_H5 | APC_rate_2w | 1.0856 | 0.9932 | 1.1949 | 10 |
| periodic_200ms|closed|steady_p999_vs_H5 | APC_rate_2w | 0.9484 | 0.8785 | 1.034 | 10 |
| periodic_200ms|closed|p99_vs_H5 | H100 | 5.3362 | 4.8711 | 5.8008 | 10 |
| periodic_200ms|closed|p999_vs_H5 | H100 | 3.7246 | 3.3899 | 4.1255 | 10 |
| periodic_200ms|closed|steady_p99_vs_H5 | H100 | 5.316 | 4.8469 | 5.7917 | 10 |
| periodic_200ms|closed|steady_p999_vs_H5 | H100 | 3.7249 | 3.3907 | 4.1269 | 10 |
| periodic_200ms|both_all|p99_vs_H5 | APC_rate_1w | 0.9138 | 0.8394 | 1.0025 | 10 |
| periodic_200ms|both_steady|p99_vs_H5 | APC_rate_1w | 0.8855 | 0.8058 | 0.9822 | 10 |
| periodic_200ms|both_all|p99_vs_H5 | APC_rate_2w | 0.9499 | 0.8993 | 1.0092 | 10 |
| periodic_200ms|both_steady|p99_vs_H5 | APC_rate_2w | 0.8792 | 0.8116 | 0.9555 | 10 |
| periodic_200ms|both_all|p99_vs_H5 | H100 | 1.9925 | 1.7915 | 2.2017 | 10 |
| periodic_200ms|both_steady|p99_vs_H5 | H100 | 1.98 | 1.7793 | 2.1908 | 10 |

## Per-block distribution — LEC-069 C_ablation

Per-block distribution, node LEC-069, track C_ablation (n = blocks; min/median/max of per-block p99 ratio vs the H5 arm of the same block; k = number of blocks with ratio < 1). JOINT_ALL_MODES rows contain only ratios.

| arm | mode | n | all-window ratio min/med/max | k<1 | steady ratio min/med/max | k<1 | arm p99 range ms | H5 p99 range ms |
|---|---|---:|---|---:|---|---:|---|---|
| H5 | burst | 6 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 103.63..107.70 | 103.63..107.70 |
| H5 | closed | 6 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 8.17..11.99 | 8.17..11.99 |
| H5 | poisson_3k | 6 | 1.000 / 1.000 / 1.000 | 0 | 1.000 / 1.000 / 1.000 | 0 | 2.71..4.74 | 2.71..4.74 |
| H100 | burst | 6 | 0.505 / 0.631 / 0.916 | 6 | 0.494 / 0.628 / 0.915 | 6 | 53.96..97.03 | 103.63..107.70 |
| H100 | closed | 6 | 4.474 / 4.839 / 6.434 | 0 | 4.474 / 4.838 / 6.432 | 0 | 51.48..53.83 | 8.17..11.99 |
| H100 | poisson_3k | 6 | 0.509 / 0.736 / 0.837 | 6 | 0.511 / 0.726 / 0.875 | 6 | 2.14..2.45 | 2.71..4.74 |
| H100 | JOINT_ALL_MODES | 6 | 1.188 / 1.341 / 1.432 | 0 | 1.181 / 1.355 / 1.434 | 0 | - | - |
| APC_combined | burst | 6 | 0.535 / 0.684 / 0.917 | 6 | 0.512 / 0.668 / 0.912 | 6 | 55.86..97.07 | 103.63..107.70 |
| APC_combined | closed | 6 | 0.803 / 0.971 / 1.617 | 4 | 0.807 / 0.969 / 1.616 | 4 | 9.53..13.20 | 8.17..11.99 |
| APC_combined | poisson_3k | 6 | 0.882 / 1.072 / 1.460 | 2 | 0.845 / 1.013 / 1.332 | 3 | 2.64..4.18 | 2.71..4.74 |
| APC_combined | JOINT_ALL_MODES | 6 | 0.741 / 0.954 / 1.013 | 5 | 0.734 / 0.884 / 1.013 | 5 | - | - |
| APC_rate_only | burst | 6 | 0.638 / 0.826 / 1.021 | 5 | 0.508 / 0.808 / 0.991 | 6 | 66.58..107.45 | 103.63..107.70 |
| APC_rate_only | closed | 6 | 0.703 / 0.842 / 1.518 | 4 | 0.695 / 0.843 / 1.515 | 4 | 8.42..12.40 | 8.17..11.99 |
| APC_rate_only | poisson_3k | 6 | 0.513 / 0.798 / 0.977 | 6 | 0.512 / 0.802 / 0.950 | 6 | 2.30..2.72 | 2.71..4.74 |
| APC_rate_only | JOINT_ALL_MODES | 6 | 0.736 / 0.842 / 0.927 | 6 | 0.677 / 0.826 / 0.904 | 6 | - | - |
| APC_slot_only | burst | 6 | 0.524 / 0.710 / 0.946 | 6 | 0.501 / 0.607 / 0.948 | 6 | 54.29..98.70 | 103.63..107.70 |
| APC_slot_only | closed | 6 | 0.695 / 1.018 / 1.066 | 3 | 0.695 / 1.019 / 1.066 | 3 | 8.01..12.37 | 8.17..11.99 |
| APC_slot_only | poisson_3k | 6 | 0.690 / 1.077 / 1.271 | 2 | 0.652 / 1.033 / 1.286 | 2 | 2.54..4.00 | 2.71..4.74 |
| APC_slot_only | JOINT_ALL_MODES | 6 | 0.815 / 0.852 / 1.014 | 5 | 0.742 / 0.839 / 1.012 | 5 | - | - |


## Notes, anomalies and cleanup (all values as measured; nothing filtered or re-run)

- **steal_pct_max = 0.0** for every track on both nodes (C_ablation and C_live_10 on LEC-069; C_live_10 on LEC-058).
- **max_disp_p99_ms per arm (from summary.json arm_table).** LEC-069 C_ablation burst regime: APC_combined 1.551, APC_rate_only 6.900, APC_slot_only 3.954, H100 5.994, H5 0.717; poisson_3k regime: 0.947 / 0.943 / 0.945 / 0.945 / 0.954; closed regime: 0.0 for all. LEC-069 C_live_10 burst: APC_rate_1w 6.371, APC_rate_2w 6.064, H100 9.529, H5 3.389 (closed 0.0 for all). LEC-058 C_live_10 burst: APC_rate_1w 1.120, APC_rate_2w 1.101, H100 1.406, H5 1.024 (closed 0.0 for all). No high dispatch p99 was excluded.
- **LEC-069 C_live_10 H5-baseline variability.** Per-block H5 burst p99 spans 99.53–171.94 ms (block geometric structure is reported in block_effects_C_live_10.csv); LEC-058 H5 burst p99 spans 104.01–107.12 ms. The larger spread on LEC-069 is kept in all paired ratios and CIs.
- **C_ablation regime behaviour on poisson_3k (LEC-069).** APC_rate_only stays at H100 for 100.0% of windows (2 switches, 0 rollbacks) and its poisson_3k p99 ratio is 0.7699 [0.6440, 0.8937], steady 0.7637 [0.6401, 0.8828]. APC_slot_only and APC_combined spend poisson_3k at pct_H100 0.6% (each 4 switches, 4 rollbacks, median_slot_frac 1.0) — i.e. the slot-based decision treats equal-rate Poisson arrivals like the closed regime; their poisson_3k p99 ratios are 0.9894 [0.8199, 1.1803] (steady 0.9635) and 1.1065 [0.9648, 1.2727] (steady 1.0215; p999 1.4510 [1.0421, 2.4414]) respectively. On burst, all three controllers stay at H100 for 99.4–99.7% of windows with 6 switches and 0 rollbacks; on closed, APC_combined is at H100 0.0% with 0 switches/0 rollbacks, while APC_rate_only (0.45% H100, 4/4) and APC_slot_only (0.0% H100, 0/0) differ in switch counts. All these are raw telemetry counts from summary.json.
- **Rollbacks on closed stages (C_live_10).** LEC-069: APC_rate_1w closed 15 switches / 15 rollbacks (H100 0.27%), APC_rate_2w closed 15/15 (H100 0.22%). LEC-058: APC_rate_1w closed 17 switches / 16 rollbacks (H100 0.31%), burst 21 switches / 1 rollback (H100 99.02%); APC_rate_2w closed 15/15 (H100 0.27%), burst 20 switches / 0 rollbacks (H100 98.21%). LEC-069 burst: APC_rate_1w 20 switches / 0 rollbacks (H100 99.11%); APC_rate_2w 20 / 0 (H100 98.21%). These are reported unchanged.
- **sched_rps vs comp_rps** are equal (to the printed precision) in every arm/mode on both nodes: burst 3000.0; closed medians 5434.5–5466.9 on LEC-069 and 5155.6–5226.1 on LEC-058 for C_live_10; C_ablation closed 5374.0–5460.0 and poisson_3k 2996.8–3009.8. No offered-vs-completed divergence was recorded in the telemetry.
- **Stage-0 preflight JSON.** The strict stage-0 files were written to /tmp/r14_pre_LEC-069.json and /tmp/r14_pre_LEC-058.json and were deleted by the instructed rm -rf /tmp/r14_* cleanup after the runs; results/<NODE>/preflight.json is the launch-time preflight record written by launch.py (same schema, recommended_role 2vcpu_app, steal 0.0, skip_reasons []).
- **Cleanup.** On both nodes after pulling and verifying: /tmp/r14_bin, /tmp/r14_work_* and all /tmp/r14_* removed; /sys/fs/cgroup/r14_delegated verified to have no child directories and removed with rmdir. /root/r14 (kit and results) left in place; no service, package, key, cron, sysctl or governor was changed.
- **Git hygiene.** All commits since 95c3cc77 touch only manuscript/quota_periods/round14/results/ (verified with git diff --name-only). Chunks were pushed in small ordinary pushes (no force). The automated chunk-pusher used a generic commit-message template that reads 'round12: add results …'; the commit messages are cosmetic labels only — the tree contents of those commits are round14 result archives, as confirmed by the path listing. History was not rewritten.

