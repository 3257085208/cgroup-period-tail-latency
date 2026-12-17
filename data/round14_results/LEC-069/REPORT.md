# Round 14 Evaluation Report (`VM-16-7-debian`)

- **Node / Arch / Kernel / Sched**: `VM-16-7-debian` / `x86_64` / `6.12.107+deb13-amd64` / `EEVDF` (CPU: `AMD EPYC 7K62 48-Core Processor`, virt: `kvm`, gov: `None`)

## Track `C_ablation`

| Subgroup | Arm | Mode | p50 | p95 | p99 | p99.9 | Steady p99 | Sched RPS | Comp RPS | Max disp p99 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `burst_poisson3k_closed` | `APC_combined` | `burst` | 43.04 | 66.47 | 72.75 | 96.57 | 71.04 | 3000.0 | 3000.0 | 1.55 |
| `burst_poisson3k_closed` | `APC_combined` | `closed` | 1.56 | 7.17 | 10.60 | 13.88 | 10.60 | 5374.0 | 5374.0 | 0.00 |
| `burst_poisson3k_closed` | `APC_combined` | `poisson_3k` | 0.62 | 1.43 | 3.93 | 18.10 | 3.12 | 2996.8 | 2996.8 | 0.95 |
| `burst_poisson3k_closed` | `APC_rate_only` | `burst` | 41.64 | 65.36 | 88.36 | 119.91 | 86.24 | 3000.0 | 3000.0 | 6.90 |
| `burst_poisson3k_closed` | `APC_rate_only` | `closed` | 1.54 | 7.22 | 9.12 | 12.62 | 9.11 | 5445.6 | 5445.6 | 0.00 |
| `burst_poisson3k_closed` | `APC_rate_only` | `poisson_3k` | 0.62 | 1.39 | 2.53 | 13.23 | 2.48 | 3009.8 | 3009.8 | 0.94 |
| `burst_poisson3k_closed` | `APC_slot_only` | `burst` | 35.17 | 56.92 | 74.45 | 101.07 | 63.47 | 3000.0 | 3000.0 | 3.95 |
| `burst_poisson3k_closed` | `APC_slot_only` | `closed` | 1.54 | 7.71 | 9.84 | 13.80 | 9.86 | 5434.4 | 5434.4 | 0.00 |
| `burst_poisson3k_closed` | `APC_slot_only` | `poisson_3k` | 0.62 | 1.42 | 3.23 | 15.04 | 3.15 | 2996.9 | 2996.9 | 0.94 |
| `burst_poisson3k_closed` | `H100` | `burst` | 35.02 | 56.57 | 65.78 | 113.34 | 65.49 | 3000.0 | 3000.0 | 5.99 |
| `burst_poisson3k_closed` | `H100` | `closed` | 1.44 | 2.02 | 52.63 | 53.46 | 52.64 | 5417.6 | 5417.6 | 0.00 |
| `burst_poisson3k_closed` | `H100` | `poisson_3k` | 0.61 | 1.38 | 2.23 | 10.38 | 2.24 | 2996.8 | 2996.8 | 0.94 |
| `burst_poisson3k_closed` | `H5` | `burst` | 73.55 | 97.00 | 104.81 | 118.56 | 104.73 | 3000.0 | 3000.0 | 0.72 |
| `burst_poisson3k_closed` | `H5` | `closed` | 1.52 | 7.30 | 10.82 | 13.99 | 10.82 | 5460.0 | 5460.0 | 0.00 |
| `burst_poisson3k_closed` | `H5` | `poisson_3k` | 0.62 | 1.42 | 3.04 | 14.41 | 2.99 | 2997.2 | 2997.2 | 0.95 |

| Scope | Arm | Ratio | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst_poisson3k_closed|burst|p99_vs_H5` | `APC_combined` | **0.678** | [0.589, 0.788] | 6 |
| `burst_poisson3k_closed|burst|p999_vs_H5` | `APC_combined` | **0.811** | [0.744, 0.895] | 6 |
| `burst_poisson3k_closed|burst|steady_p99_vs_H5` | `APC_combined` | **0.657** | [0.561, 0.773] | 6 |
| `burst_poisson3k_closed|burst|steady_p999_vs_H5` | `APC_combined` | **0.632** | [0.569, 0.705] | 6 |
| `burst_poisson3k_closed|burst|p99_vs_H5` | `APC_rate_only` | **0.808** | [0.693, 0.938] | 6 |
| `burst_poisson3k_closed|burst|p999_vs_H5` | `APC_rate_only` | **0.965** | [0.831, 1.100] | 6 |
| `burst_poisson3k_closed|burst|steady_p99_vs_H5` | `APC_rate_only` | **0.750** | [0.605, 0.910] | 6 |
| `burst_poisson3k_closed|burst|steady_p999_vs_H5` | `APC_rate_only` | **0.933** | [0.754, 1.103] | 6 |
| `burst_poisson3k_closed|burst|p99_vs_H5` | `APC_slot_only` | **0.708** | [0.594, 0.843] | 6 |
| `burst_poisson3k_closed|burst|p999_vs_H5` | `APC_slot_only` | **0.871** | [0.787, 0.965] | 6 |
| `burst_poisson3k_closed|burst|steady_p99_vs_H5` | `APC_slot_only` | **0.664** | [0.552, 0.804] | 6 |
| `burst_poisson3k_closed|burst|steady_p999_vs_H5` | `APC_slot_only` | **0.747** | [0.606, 0.906] | 6 |
| `burst_poisson3k_closed|burst|p99_vs_H5` | `H100` | **0.660** | [0.552, 0.794] | 6 |
| `burst_poisson3k_closed|burst|p999_vs_H5` | `H100` | **0.910** | [0.798, 1.053] | 6 |
| `burst_poisson3k_closed|burst|steady_p99_vs_H5` | `H100` | **0.655** | [0.545, 0.793] | 6 |
| `burst_poisson3k_closed|burst|steady_p999_vs_H5` | `H100` | **0.698** | [0.551, 0.867] | 6 |
| `burst_poisson3k_closed|closed|p99_vs_H5` | `APC_combined` | **1.039** | [0.885, 1.266] | 6 |
| `burst_poisson3k_closed|closed|p999_vs_H5` | `APC_combined` | **1.007** | [0.887, 1.147] | 6 |
| `burst_poisson3k_closed|closed|steady_p99_vs_H5` | `APC_combined` | **1.039** | [0.885, 1.265] | 6 |
| `burst_poisson3k_closed|closed|steady_p999_vs_H5` | `APC_combined` | **1.006** | [0.888, 1.145] | 6 |
| `burst_poisson3k_closed|closed|p99_vs_H5` | `APC_rate_only` | **0.918** | [0.768, 1.150] | 6 |
| `burst_poisson3k_closed|closed|p999_vs_H5` | `APC_rate_only` | **0.959** | [0.820, 1.218] | 6 |
| `burst_poisson3k_closed|closed|steady_p99_vs_H5` | `APC_rate_only` | **0.915** | [0.764, 1.148] | 6 |
| `burst_poisson3k_closed|closed|steady_p999_vs_H5` | `APC_rate_only` | **0.904** | [0.767, 1.134] | 6 |
| `burst_poisson3k_closed|closed|p99_vs_H5` | `APC_slot_only` | **0.933** | [0.810, 1.047] | 6 |
| `burst_poisson3k_closed|closed|p999_vs_H5` | `APC_slot_only` | **0.976** | [0.917, 1.042] | 6 |
| `burst_poisson3k_closed|closed|steady_p99_vs_H5` | `APC_slot_only` | **0.934** | [0.811, 1.048] | 6 |
| `burst_poisson3k_closed|closed|steady_p999_vs_H5` | `APC_slot_only` | **0.983** | [0.925, 1.044] | 6 |
| `burst_poisson3k_closed|closed|p99_vs_H5` | `H100` | **5.024** | [4.636, 5.610] | 6 |
| `burst_poisson3k_closed|closed|p999_vs_H5` | `H100` | **3.868** | [3.514, 4.320] | 6 |
| `burst_poisson3k_closed|closed|steady_p99_vs_H5` | `H100` | **5.023** | [4.634, 5.608] | 6 |
| `burst_poisson3k_closed|closed|steady_p999_vs_H5` | `H100` | **3.864** | [3.515, 4.310] | 6 |
| `burst_poisson3k_closed|poisson_3k|p99_vs_H5` | `APC_combined` | **1.107** | [0.965, 1.273] | 6 |
| `burst_poisson3k_closed|poisson_3k|p999_vs_H5` | `APC_combined` | **1.451** | [1.042, 2.441] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5` | `APC_combined` | **1.022** | [0.910, 1.162] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5` | `APC_combined` | **1.074** | [0.906, 1.238] | 6 |
| `burst_poisson3k_closed|poisson_3k|p99_vs_H5` | `APC_rate_only` | **0.770** | [0.644, 0.894] | 6 |
| `burst_poisson3k_closed|poisson_3k|p999_vs_H5` | `APC_rate_only` | **0.826** | [0.691, 0.977] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5` | `APC_rate_only` | **0.764** | [0.640, 0.883] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5` | `APC_rate_only` | **0.828** | [0.688, 0.985] | 6 |
| `burst_poisson3k_closed|poisson_3k|p99_vs_H5` | `APC_slot_only` | **0.989** | [0.820, 1.180] | 6 |
| `burst_poisson3k_closed|poisson_3k|p999_vs_H5` | `APC_slot_only` | **1.003** | [0.773, 1.260] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5` | `APC_slot_only` | **0.964** | [0.788, 1.169] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5` | `APC_slot_only` | **0.981** | [0.750, 1.268] | 6 |
| `burst_poisson3k_closed|poisson_3k|p99_vs_H5` | `H100` | **0.695** | [0.602, 0.787] | 6 |
| `burst_poisson3k_closed|poisson_3k|p999_vs_H5` | `H100` | **0.710** | [0.586, 0.847] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p99_vs_H5` | `H100` | **0.699** | [0.600, 0.805] | 6 |
| `burst_poisson3k_closed|poisson_3k|steady_p999_vs_H5` | `H100` | **0.707** | [0.576, 0.857] | 6 |
| `burst_poisson3k_closed|both_all|p99_vs_H5` | `APC_combined` | **0.840** | [0.738, 0.959] | 6 |
| `burst_poisson3k_closed|both_steady|p99_vs_H5` | `APC_combined` | **0.826** | [0.724, 0.947] | 6 |
| `burst_poisson3k_closed|both_all|p99_vs_H5` | `APC_rate_only` | **0.861** | [0.761, 1.011] | 6 |
| `burst_poisson3k_closed|both_steady|p99_vs_H5` | `APC_rate_only` | **0.829** | [0.714, 0.980] | 6 |
| `burst_poisson3k_closed|both_all|p99_vs_H5` | `APC_slot_only` | **0.812** | [0.715, 0.922] | 6 |
| `burst_poisson3k_closed|both_steady|p99_vs_H5` | `APC_slot_only` | **0.787** | [0.689, 0.903] | 6 |
| `burst_poisson3k_closed|both_all|p99_vs_H5` | `H100` | **1.821** | [1.600, 2.091] | 6 |
| `burst_poisson3k_closed|both_steady|p99_vs_H5` | `H100` | **1.814** | [1.589, 2.086] | 6 |
| `burst_poisson3k_closed|joint3_all|p99_vs_H5` | `APC_combined` | **0.920** | [0.838, 0.987] | 6 |
| `burst_poisson3k_closed|joint3_steady|p99_vs_H5` | `APC_combined` | **0.887** | [0.812, 0.963] | 6 |
| `burst_poisson3k_closed|joint3_all|p99_vs_H5` | `APC_rate_only` | **0.830** | [0.772, 0.888] | 6 |
| `burst_poisson3k_closed|joint3_steady|p99_vs_H5` | `APC_rate_only` | **0.806** | [0.738, 0.873] | 6 |
| `burst_poisson3k_closed|joint3_all|p99_vs_H5` | `APC_slot_only` | **0.868** | [0.827, 0.928] | 6 |
| `burst_poisson3k_closed|joint3_steady|p99_vs_H5` | `APC_slot_only` | **0.842** | [0.785, 0.914] | 6 |
| `burst_poisson3k_closed|joint3_all|p99_vs_H5` | `H100` | **1.321** | [1.243, 1.396] | 6 |
| `burst_poisson3k_closed|joint3_steady|p99_vs_H5` | `H100` | **1.320** | [1.239, 1.403] | 6 |

| Arm | Mode | Windows | Switches | Rollbacks | %H100 | Slot Frac | Slot CV | Sched RPS | Comp RPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `APC_combined` | `burst` | 672 | 6 | 0 | 99.40% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_combined` | `closed` | 672 | 0 | 0 | 0.00% | 1.000 | 0.160 | 5386.2 | 5386.2 |
| `APC_combined` | `poisson_3k` | 672 | 4 | 4 | 0.60% | 1.000 | 0.127 | 3000.0 | 3000.0 |
| `APC_rate_only` | `burst` | 672 | 6 | 0 | 99.40% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_rate_only` | `closed` | 672 | 4 | 4 | 0.45% | 1.000 | 0.132 | 5435.0 | 5435.0 |
| `APC_rate_only` | `poisson_3k` | 672 | 2 | 0 | 100.00% | 1.000 | 0.127 | 3005.0 | 3007.5 |
| `APC_slot_only` | `burst` | 672 | 6 | 0 | 99.70% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_slot_only` | `closed` | 672 | 0 | 0 | 0.00% | 1.000 | 0.164 | 5446.2 | 5446.2 |
| `APC_slot_only` | `poisson_3k` | 672 | 4 | 4 | 0.60% | 1.000 | 0.127 | 2995.0 | 2995.0 |
| `H100` | `burst` | 672 | 0 | 0 | 100.00% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `H100` | `closed` | 672 | 0 | 0 | 100.00% | 0.750 | 0.855 | 5452.5 | 5452.5 |
| `H100` | `poisson_3k` | 672 | 0 | 0 | 100.00% | 1.000 | 0.129 | 2992.5 | 2992.5 |
| `H5` | `burst` | 672 | 0 | 0 | 0.00% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `H5` | `closed` | 672 | 0 | 0 | 0.00% | 1.000 | 0.120 | 5480.0 | 5480.0 |
| `H5` | `poisson_3k` | 672 | 0 | 0 | 0.00% | 1.000 | 0.128 | 3000.0 | 3000.0 |

## Track `C_live_10`

| Subgroup | Arm | Mode | p50 | p95 | p99 | p99.9 | Steady p99 | Sched RPS | Comp RPS | Max disp p99 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `periodic_200ms` | `APC_rate_1w` | `burst` | 40.76 | 77.82 | 83.96 | 108.57 | 82.77 | 3000.0 | 3000.0 | 6.37 |
| `periodic_200ms` | `APC_rate_1w` | `closed` | 1.52 | 7.75 | 11.16 | 15.43 | 11.10 | 5465.3 | 5465.3 | 0.00 |
| `periodic_200ms` | `APC_rate_2w` | `burst` | 43.06 | 90.74 | 96.62 | 104.65 | 96.52 | 3000.0 | 3000.0 | 6.06 |
| `periodic_200ms` | `APC_rate_2w` | `closed` | 1.53 | 7.47 | 10.35 | 14.56 | 10.35 | 5434.5 | 5434.5 | 0.00 |
| `periodic_200ms` | `H100` | `burst` | 37.75 | 71.84 | 84.97 | 112.24 | 81.44 | 3000.0 | 3000.0 | 9.53 |
| `periodic_200ms` | `H100` | `closed` | 1.44 | 1.82 | 51.05 | 54.07 | 51.05 | 5466.9 | 5466.9 | 0.00 |
| `periodic_200ms` | `H5` | `burst` | 73.76 | 97.71 | 105.43 | 115.41 | 105.42 | 3000.0 | 3000.0 | 3.39 |
| `periodic_200ms` | `H5` | `closed` | 1.54 | 7.54 | 9.43 | 14.05 | 9.49 | 5435.4 | 5435.4 | 0.00 |

| Scope | Arm | Ratio | 95% CI | Blocks |
|---|---|---:|---|---:|
| `periodic_200ms|burst|p99_vs_H5` | `APC_rate_1w` | **0.739** | [0.612, 0.863] | 10 |
| `periodic_200ms|burst|p999_vs_H5` | `APC_rate_1w` | **0.828** | [0.688, 0.943] | 10 |
| `periodic_200ms|burst|steady_p99_vs_H5` | `APC_rate_1w` | **0.699** | [0.567, 0.840] | 10 |
| `periodic_200ms|burst|steady_p999_vs_H5` | `APC_rate_1w` | **0.761** | [0.587, 0.921] | 10 |
| `periodic_200ms|burst|p99_vs_H5` | `APC_rate_2w` | **0.826** | [0.744, 0.908] | 10 |
| `periodic_200ms|burst|p999_vs_H5` | `APC_rate_2w` | **0.816** | [0.689, 0.931] | 10 |
| `periodic_200ms|burst|steady_p99_vs_H5` | `APC_rate_2w` | **0.731** | [0.625, 0.856] | 10 |
| `periodic_200ms|burst|steady_p999_vs_H5` | `APC_rate_2w` | **0.769** | [0.634, 0.910] | 10 |
| `periodic_200ms|burst|p99_vs_H5` | `H100` | **0.733** | [0.624, 0.870] | 10 |
| `periodic_200ms|burst|p999_vs_H5` | `H100` | **0.873** | [0.693, 1.075] | 10 |
| `periodic_200ms|burst|steady_p99_vs_H5` | `H100` | **0.725** | [0.613, 0.865] | 10 |
| `periodic_200ms|burst|steady_p999_vs_H5` | `H100` | **0.744** | [0.604, 0.914] | 10 |
| `periodic_200ms|closed|p99_vs_H5` | `APC_rate_1w` | **1.088** | [0.949, 1.231] | 10 |
| `periodic_200ms|closed|p999_vs_H5` | `APC_rate_1w` | **1.050** | [0.934, 1.178] | 10 |
| `periodic_200ms|closed|steady_p99_vs_H5` | `APC_rate_1w` | **1.083** | [0.945, 1.224] | 10 |
| `periodic_200ms|closed|steady_p999_vs_H5` | `APC_rate_1w` | **1.044** | [0.929, 1.169] | 10 |
| `periodic_200ms|closed|p99_vs_H5` | `APC_rate_2w` | **1.040** | [0.913, 1.160] | 10 |
| `periodic_200ms|closed|p999_vs_H5` | `APC_rate_2w` | **1.041** | [0.936, 1.149] | 10 |
| `periodic_200ms|closed|steady_p99_vs_H5` | `APC_rate_2w` | **1.039** | [0.912, 1.158] | 10 |
| `periodic_200ms|closed|steady_p999_vs_H5` | `APC_rate_2w` | **1.001** | [0.900, 1.103] | 10 |
| `periodic_200ms|closed|p99_vs_H5` | `H100` | **5.275** | [4.845, 5.698] | 10 |
| `periodic_200ms|closed|p999_vs_H5` | `H100` | **3.841** | [3.567, 4.133] | 10 |
| `periodic_200ms|closed|steady_p99_vs_H5` | `H100` | **5.273** | [4.846, 5.695] | 10 |
| `periodic_200ms|closed|steady_p999_vs_H5` | `H100` | **3.845** | [3.568, 4.138] | 10 |
| `periodic_200ms|both_all|p99_vs_H5` | `APC_rate_1w` | **0.897** | [0.823, 0.980] | 10 |
| `periodic_200ms|both_steady|p99_vs_H5` | `APC_rate_1w` | **0.870** | [0.785, 0.967] | 10 |
| `periodic_200ms|both_all|p99_vs_H5` | `APC_rate_2w` | **0.927** | [0.867, 0.992] | 10 |
| `periodic_200ms|both_steady|p99_vs_H5` | `APC_rate_2w` | **0.872** | [0.789, 0.960] | 10 |
| `periodic_200ms|both_all|p99_vs_H5` | `H100` | **1.967** | [1.833, 2.139] | 10 |
| `periodic_200ms|both_steady|p99_vs_H5` | `H100` | **1.955** | [1.817, 2.131] | 10 |

| Arm | Mode | Windows | Switches | Rollbacks | %H100 | Slot Frac | Slot CV | Sched RPS | Comp RPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `APC_rate_1w` | `burst` | 2240 | 20 | 0 | 99.11% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_rate_1w` | `closed` | 2240 | 15 | 15 | 0.27% | 1.000 | 0.142 | 5465.0 | 5465.0 |
| `APC_rate_2w` | `burst` | 2240 | 20 | 0 | 98.21% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_rate_2w` | `closed` | 2240 | 15 | 15 | 0.22% | 1.000 | 0.143 | 5442.5 | 5442.5 |
| `H100` | `burst` | 2240 | 0 | 0 | 100.00% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `H100` | `closed` | 2240 | 0 | 0 | 100.00% | 0.750 | 0.859 | 5480.0 | 5480.0 |
| `H5` | `burst` | 2240 | 0 | 0 | 0.00% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `H5` | `closed` | 2240 | 0 | 0 | 0.00% | 1.000 | 0.146 | 5440.0 | 5440.0 |

