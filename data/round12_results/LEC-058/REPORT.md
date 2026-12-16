# Round 12 Evaluation Report (`iZwz9a7qbq8w6z0cj035o1Z`)

- **Node / Arch / Kernel**: `iZwz9a7qbq8w6z0cj035o1Z` / `x86_64` / `6.12.105+deb13-amd64` (CPUs: 2)
- **Workload Calibration**: `{"redis_lua": {"us_per_req": 86.27}, "redis_sort": {"target_us": 86.27, "calibrated_sort_n": 384, "calibrated_us_per_req": 95.4, "sweep": [{"sort_n": 128, "us_per_req": 31.72}, {"sort_n": 192, "us_per_req": 47.3}, {"sort_n": 256, "us_per_req": 67.99}, {"sort_n": 384, "us_per_req": 95.4}, {"sort_n": 512, "us_per_req": 132.8}]}, "http_c": {"target_us": 86.27, "us_at_200_rounds": 78.91, "calibrated_rounds": 219, "calibrated_us_per_req": 84.54, "unthrottled_burst_disp_p99_ms": 2.1171}}`

## Suite `micro1` (1-vCPU Continuous Gap & `cpu.max.burst`)

| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (µs) | Burst used (µs) |
|---|---:|---:|---:|---:|---:|---:|
| `H10_Bpc` | 5 | 77.90 | 65.0 | 194.08 | 4933738 | 231822 |
| `H25_Bpc` | 5 | 65.92 | 237.0 | 191.10 | 3669093 | 561487 |
| `H5` | 5 | 47.73 | 19.0 | 194.31 | 5651692 | 0 |
| `H50` | 5 | 33.21 | 200.0 | 187.35 | 3137692 | 0 |
| `H5_Bc` | 5 | 46.63 | 87.0 | 196.32 | 4854631 | 359338 |
| `H5_Bpc` | 5 | 38.13 | 22.0 | 194.24 | 5745202 | 59483 |
| `S5_B` | 5 | 66.43 | 10.0 | 197.77 | 6032429 | 12349 |
| `free` | 5 | 22.64 | 1.0 | 404.52 | 0 | 0 |

## Track `A3`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 109.39 | 116.80 | 3000.0 | 3.50 |
| `H100` | `periodic_200ms` | `closed` | 52.49 | 55.27 | 4559.8 | 0.00 |
| `H10_Bpc` | `periodic_200ms` | `burst` | 125.15 | 135.10 | 3000.0 | 2.66 |
| `H10_Bpc` | `periodic_200ms` | `closed` | 26.73 | 32.11 | 4487.3 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 114.97 | 132.31 | 3000.0 | 29.61 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 47.26 | 52.74 | 4823.3 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 134.44 | 142.78 | 3000.0 | 3.56 |
| `H5` | `periodic_200ms` | `closed` | 12.15 | 17.65 | 4518.5 | 0.00 |
| `H50` | `periodic_200ms` | `burst` | 130.42 | 146.82 | 3000.0 | 8.02 |
| `H50` | `periodic_200ms` | `closed` | 40.49 | 43.57 | 4665.1 | 0.00 |
| `H5_Bc` | `periodic_200ms` | `burst` | 139.46 | 156.25 | 3000.0 | 115.64 |
| `H5_Bc` | `periodic_200ms` | `closed` | 17.13 | 20.55 | 4559.2 | 0.00 |
| `H5_Bpc` | `periodic_200ms` | `burst` | 148.34 | 164.78 | 3000.0 | 76.10 |
| `H5_Bpc` | `periodic_200ms` | `closed` | 14.66 | 20.45 | 4611.5 | 0.00 |
| `S5_B` | `periodic_200ms` | `burst` | 151.45 | 172.42 | 3000.0 | 135.24 |
| `S5_B` | `periodic_200ms` | `closed` | 9.36 | 15.57 | 4419.2 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.743** | [0.636, 0.852] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.787** | [0.715, 0.858] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H10_Bpc` | **1.025** | [0.877, 1.211] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H10_Bpc` | **1.116** | [0.867, 1.528] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.993** | [0.795, 1.474] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **1.077** | [0.831, 1.652] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **1.065** | [0.912, 1.282] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **1.135** | [0.931, 1.385] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H5_Bc` | **1.258** | [0.980, 1.835] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H5_Bc` | **1.431** | [1.010, 2.180] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H5_Bpc` | **1.195** | [0.953, 1.608] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H5_Bpc` | **1.353** | [0.958, 2.098] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `S5_B` | **1.420** | [1.000, 2.034] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `S5_B` | **1.528** | [1.015, 2.426] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **4.314** | [3.838, 4.841] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **2.925** | [2.313, 3.583] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H10_Bpc` | **2.186** | [1.916, 2.475] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H10_Bpc` | **1.717** | [1.360, 2.106] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **3.724** | [3.152, 4.435] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **2.739** | [2.103, 3.490] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H50` | **3.211** | [2.405, 4.276] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H50` | **2.265** | [1.537, 3.184] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H5_Bc` | **1.423** | [1.268, 1.550] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H5_Bc` | **1.089** | [0.870, 1.345] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H5_Bpc` | **1.193** | [0.973, 1.372] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H5_Bpc` | **1.072** | [0.755, 1.404] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `S5_B` | **0.798** | [0.674, 0.973] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `S5_B` | **0.881** | [0.633, 1.242] | 6 |

## Track `B1`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 98.29 | 103.30 | 3000.0 | 12.94 |
| `H100` | `periodic_200ms` | `closed` | 52.15 | 54.44 | 4579.3 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 104.83 | 121.72 | 3000.0 | 1.91 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 46.04 | 50.28 | 4609.4 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 142.67 | 162.87 | 3000.0 | 26.73 |
| `H5` | `periodic_200ms` | `closed` | 12.13 | 16.63 | 4434.7 | 0.00 |
| `H50` | `periodic_200ms` | `burst` | 171.41 | 257.47 | 3000.0 | 135.70 |
| `H50` | `periodic_200ms` | `closed` | 30.41 | 34.62 | 4534.3 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.676** | [0.446, 1.010] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.637** | [0.396, 0.996] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.738** | [0.560, 0.919] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.707** | [0.497, 0.909] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **1.259** | [0.782, 1.968] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **1.332** | [0.726, 2.212] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **4.523** | [4.112, 5.086] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **3.252** | [2.848, 3.722] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **4.003** | [3.608, 4.461] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **2.955** | [2.543, 3.464] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H50` | **2.866** | [2.551, 3.224] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H50` | **2.208** | [2.018, 2.399] | 8 |

## Track `B4`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 85.44 | 97.31 | 3000.0 | 8.84 |
| `H100` | `periodic_200ms` | `closed` | 52.61 | 55.63 | 4615.2 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 67.16 | 82.34 | 3000.0 | 5.52 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 43.39 | 53.55 | 4640.0 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 99.88 | 115.40 | 3000.0 | 9.25 |
| `H5` | `periodic_200ms` | `closed` | 11.89 | 18.43 | 4593.1 | 0.00 |
| `H50` | `periodic_200ms` | `burst` | 84.10 | 97.25 | 3000.0 | 2.34 |
| `H50` | `periodic_200ms` | `closed` | 36.67 | 40.81 | 4624.4 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.764** | [0.565, 1.071] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.800** | [0.560, 1.213] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.646** | [0.565, 0.718] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.702** | [0.589, 0.838] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **0.854** | [0.726, 1.002] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **0.897** | [0.693, 1.231] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **4.352** | [3.933, 4.762] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **3.267** | [2.946, 3.691] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **3.635** | [3.164, 4.149] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **3.068** | [2.803, 3.458] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H50` | **3.226** | [2.686, 3.821] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H50` | **2.499** | [2.128, 2.990] | 8 |

