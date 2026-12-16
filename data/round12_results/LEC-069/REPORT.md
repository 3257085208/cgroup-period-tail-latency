# Round 12 Evaluation Report (`VM-16-7-debian`)

- **Node / Arch / Kernel**: `VM-16-7-debian` / `x86_64` / `6.12.107+deb13-amd64` (CPUs: 2)
- **Workload Calibration**: `{"redis_lua": {"us_per_req": 77.94}, "redis_sort": {"target_us": 77.94, "calibrated_sort_n": 384, "calibrated_us_per_req": 83.68, "sweep": [{"sort_n": 128, "us_per_req": 26.96}, {"sort_n": 192, "us_per_req": 40.22}, {"sort_n": 256, "us_per_req": 55.39}, {"sort_n": 384, "us_per_req": 83.68}, {"sort_n": 512, "us_per_req": 111.23}]}, "http_c": {"target_us": 77.94, "us_at_200_rounds": 61.53, "calibrated_rounds": 253, "calibrated_us_per_req": 76.44, "unthrottled_burst_disp_p99_ms": 1.2851}}`

## Suite `micro1` (1-vCPU Continuous Gap & `cpu.max.burst`)

| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (µs) | Burst used (µs) |
|---|---:|---:|---:|---:|---:|---:|
| `H10_Bpc` | 5 | 28.52 | 64.0 | 230.90 | 4571682 | 317903 |
| `H25_Bpc` | 5 | 50.62 | 196.0 | 230.89 | 2877553 | 777711 |
| `H5` | 5 | 11.55 | 20.0 | 229.05 | 5424943 | 0 |
| `H50` | 5 | 49.35 | 158.0 | 230.10 | 2786338 | 0 |
| `H5_Bc` | 5 | 19.61 | 98.0 | 229.25 | 4794530 | 277349 |
| `H5_Bpc` | 5 | 17.05 | 50.0 | 230.56 | 5347460 | 172790 |
| `S5_B` | 5 | 7.41 | 0.0 | 229.17 | 5979445 | 5000 |
| `free` | 5 | 1.94 | 0.0 | 459.58 | 0 | 0 |

## Track `A1`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `jitter_200ms_pm50ms` | `burst` | 91.89 | 98.78 | 3000.0 | 1.30 |
| `H100` | `periodic_200ms` | `burst` | 51.43 | 58.07 | 3000.0 | 1.05 |
| `H5` | `jitter_200ms_pm50ms` | `burst` | 97.14 | 101.64 | 3000.0 | 0.87 |
| `H5` | `periodic_200ms` | `burst` | 96.49 | 100.81 | 3000.0 | 0.79 |
| `H50` | `jitter_200ms_pm50ms` | `burst` | 90.14 | 97.06 | 3000.0 | 0.82 |
| `H50` | `periodic_200ms` | `burst` | 89.41 | 97.14 | 3000.0 | 1.59 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|jitter_200ms_pm50ms|p99_vs_H5` | `H100` | **0.945** | [0.938, 0.953] | 8 |
| `burst|jitter_200ms_pm50ms|p999_vs_H5` | `H100` | **0.967** | [0.956, 0.979] | 8 |
| `burst|jitter_200ms_pm50ms|p99_vs_H5` | `H50` | **0.930** | [0.922, 0.939] | 8 |
| `burst|jitter_200ms_pm50ms|p999_vs_H5` | `H50` | **0.951** | [0.940, 0.960] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.562** | [0.524, 0.629] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.594** | [0.555, 0.652] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **0.903** | [0.850, 0.952] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **0.931** | [0.884, 0.972] | 8 |
| `burst|jitter_over_periodic|p99` | `H100` | **1.687** | [1.523, 1.803] | 8 |
| `burst|jitter_over_periodic|p99` | `H5` | **1.004** | [0.991, 1.014] | 8 |
| `burst|jitter_over_periodic|p99` | `H50` | **1.034** | [0.981, 1.098] | 8 |

## Track `A2`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 54.54 | 60.77 | 3000.0 | 1.19 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 70.24 | 75.41 | 3000.0 | 1.61 |
| `H5` | `periodic_200ms` | `burst` | 101.38 | 106.16 | 3000.0 | 0.76 |
| `H50` | `periodic_200ms` | `burst` | 92.32 | 98.62 | 3000.0 | 0.78 |
| `H5_Bpc` | `periodic_200ms` | `burst` | 97.78 | 101.74 | 3000.0 | 1.03 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.608** | [0.518, 0.805] | 4 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.640** | [0.556, 0.806] | 4 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.694** | [0.680, 0.704] | 4 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.711** | [0.699, 0.725] | 4 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **0.923** | [0.897, 0.954] | 4 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **0.937** | [0.927, 0.945] | 4 |
| `burst|periodic_200ms|p99_vs_H5` | `H5_Bpc` | **0.962** | [0.949, 0.981] | 4 |
| `burst|periodic_200ms|p999_vs_H5` | `H5_Bpc` | **0.957** | [0.942, 0.976] | 4 |

## Track `A3`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 64.82 | 83.57 | 3000.0 | 1.58 |
| `H100` | `periodic_200ms` | `closed` | 52.21 | 52.61 | 5712.3 | 0.00 |
| `H10_Bpc` | `periodic_200ms` | `burst` | 83.41 | 88.98 | 3000.0 | 0.58 |
| `H10_Bpc` | `periodic_200ms` | `closed` | 22.95 | 29.30 | 5776.3 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 69.73 | 73.97 | 3000.0 | 1.74 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 47.23 | 52.57 | 5765.1 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 95.34 | 100.00 | 3000.0 | 0.81 |
| `H5` | `periodic_200ms` | `closed` | 9.11 | 12.32 | 5871.2 | 0.00 |
| `H50` | `periodic_200ms` | `burst` | 87.99 | 97.57 | 3000.0 | 1.36 |
| `H50` | `periodic_200ms` | `closed` | 49.76 | 52.46 | 5740.1 | 0.00 |
| `H5_Bc` | `periodic_200ms` | `burst` | 89.84 | 94.49 | 3000.0 | 1.04 |
| `H5_Bc` | `periodic_200ms` | `closed` | 13.69 | 18.91 | 5729.8 | 0.00 |
| `H5_Bpc` | `periodic_200ms` | `burst` | 90.19 | 95.15 | 3000.0 | 1.34 |
| `H5_Bpc` | `periodic_200ms` | `closed` | 13.63 | 18.91 | 5720.7 | 0.00 |
| `S5_B` | `periodic_200ms` | `burst` | 93.05 | 96.76 | 3000.0 | 1.11 |
| `S5_B` | `periodic_200ms` | `closed` | 8.31 | 8.64 | 5705.2 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.707** | [0.576, 0.872] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.777** | [0.642, 0.922] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H10_Bpc` | **0.871** | [0.854, 0.888] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H10_Bpc` | **0.885** | [0.871, 0.899] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.714** | [0.670, 0.756] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.733** | [0.703, 0.761] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **0.919** | [0.883, 0.953] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **0.939** | [0.889, 0.982] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H5_Bc` | **0.944** | [0.933, 0.955] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H5_Bc` | **0.945** | [0.931, 0.959] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H5_Bpc` | **0.942** | [0.921, 0.955] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H5_Bpc` | **0.945** | [0.923, 0.963] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `S5_B` | **0.972** | [0.944, 0.992] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `S5_B` | **0.967** | [0.939, 0.994] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **5.376** | [4.581, 6.166] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **4.369** | [3.848, 4.930] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H10_Bpc` | **2.479** | [2.197, 2.785] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H10_Bpc` | **2.409** | [2.171, 2.641] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **4.718** | [4.066, 5.513] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **4.180** | [3.604, 4.723] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H50` | **4.593** | [3.794, 5.658] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H50` | **3.903** | [3.256, 4.564] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H5_Bc` | **1.421** | [1.202, 1.690] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H5_Bc` | **1.557** | [1.350, 1.805] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H5_Bpc` | **1.442** | [1.233, 1.659] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H5_Bpc` | **1.541** | [1.315, 1.829] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `S5_B` | **0.856** | [0.735, 0.985] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `S5_B` | **0.717** | [0.636, 0.810] | 6 |

## Track `B1`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 50.75 | 56.74 | 3000.0 | 1.34 |
| `H100` | `periodic_200ms` | `closed` | 52.84 | 53.18 | 5541.6 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 71.15 | 74.98 | 3000.0 | 1.58 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 47.76 | 52.47 | 5593.4 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 101.32 | 105.74 | 3000.0 | 0.79 |
| `H5` | `periodic_200ms` | `closed` | 10.13 | 14.19 | 5488.1 | 0.00 |
| `H50` | `periodic_200ms` | `burst` | 91.40 | 97.04 | 3000.0 | 1.34 |
| `H50` | `periodic_200ms` | `closed` | 30.57 | 34.10 | 5540.5 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.538** | [0.497, 0.617] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.632** | [0.552, 0.746] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.694** | [0.673, 0.714] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.703** | [0.686, 0.720] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **0.879** | [0.828, 0.920] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **0.889** | [0.832, 0.937] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **5.289** | [4.844, 5.790] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **3.739** | [3.371, 4.174] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **4.725** | [4.309, 5.238] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **3.582** | [3.308, 3.896] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H50` | **3.648** | [3.111, 4.372] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H50` | **2.640** | [2.166, 3.241] | 8 |

## Track `B4`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `H100` | `periodic_200ms` | `burst` | 39.20 | 48.22 | 3000.0 | 1.69 |
| `H100` | `periodic_200ms` | `closed` | 52.99 | 54.54 | 5418.7 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 54.89 | 64.28 | 3000.0 | 1.95 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 45.06 | 52.85 | 5440.2 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 80.78 | 93.72 | 3000.0 | 0.97 |
| `H5` | `periodic_200ms` | `closed` | 11.67 | 14.18 | 5390.7 | 0.00 |
| `H50` | `periodic_200ms` | `burst` | 67.17 | 77.12 | 3000.0 | 1.52 |
| `H50` | `periodic_200ms` | `closed` | 31.27 | 34.85 | 5407.3 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.504** | [0.446, 0.606] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **0.606** | [0.509, 0.743] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.645** | [0.592, 0.696] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.668** | [0.622, 0.714] | 8 |
| `burst|periodic_200ms|p99_vs_H5` | `H50` | **0.809** | [0.760, 0.855] | 8 |
| `burst|periodic_200ms|p999_vs_H5` | `H50` | **0.811** | [0.767, 0.856] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **4.660** | [4.404, 4.944] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **3.792** | [3.543, 4.036] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **3.965** | [3.581, 4.405] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **3.561** | [3.250, 3.888] | 8 |
| `closed|periodic_200ms|p99_vs_H5` | `H50` | **3.103** | [2.643, 3.647] | 8 |
| `closed|periodic_200ms|p999_vs_H5` | `H50` | **2.659** | [2.273, 3.183] | 8 |

## Track `C_fast`

| Arm | Arrival | Mode | Median p99 (ms) | Median p99.9 (ms) | Median RPS | Max disp p99 (ms) |
|---|---|---|---:|---:|---:|---:|
| `APC_400ms` | `periodic_200ms` | `burst` | 161.68 | 314.98 | 3000.0 | 94.06 |
| `APC_400ms` | `periodic_200ms` | `closed` | 9.99 | 15.43 | 5535.8 | 0.00 |
| `H100` | `periodic_200ms` | `burst` | 156.11 | 346.11 | 3000.0 | 114.81 |
| `H100` | `periodic_200ms` | `closed` | 51.70 | 53.24 | 5664.0 | 0.00 |
| `H25_Bpc` | `periodic_200ms` | `burst` | 141.21 | 314.70 | 3000.0 | 112.39 |
| `H25_Bpc` | `periodic_200ms` | `closed` | 42.85 | 52.19 | 5538.2 | 0.00 |
| `H5` | `periodic_200ms` | `burst` | 162.83 | 312.49 | 3000.0 | 98.42 |
| `H5` | `periodic_200ms` | `closed` | 10.18 | 15.82 | 5623.1 | 0.00 |

| Scope | Arm | Paired ratio vs H5 (or baseline) | 95% CI | Blocks |
|---|---|---:|---|---:|
| `burst|periodic_200ms|p99_vs_H5` | `APC_400ms` | **1.021** | [0.930, 1.093] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `APC_400ms` | **0.998** | [0.965, 1.022] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H100` | **0.951** | [0.868, 1.039] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H100` | **1.063** | [1.011, 1.114] | 6 |
| `burst|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **0.847** | [0.766, 0.922] | 6 |
| `burst|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **0.995** | [0.945, 1.040] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `APC_400ms` | **1.007** | [0.872, 1.170] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `APC_400ms` | **1.035** | [0.923, 1.157] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H100` | **4.912** | [4.381, 5.493] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H100` | **3.577** | [3.213, 4.142] | 6 |
| `closed|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **4.165** | [3.825, 4.459] | 6 |
| `closed|periodic_200ms|p999_vs_H5` | `H25_Bpc` | **3.363** | [2.929, 3.973] | 6 |
| `both|periodic_200ms|p99_vs_H5` | `APC_400ms` | **1.014** | [0.955, 1.088] | 6 |
| `both|periodic_200ms|p99_vs_H5` | `H100` | **2.162** | [1.978, 2.350] | 6 |
| `both|periodic_200ms|p99_vs_H5` | `H25_Bpc` | **1.878** | [1.797, 1.973] | 6 |

- `APC_400ms` telemetry: `{'apc_windows': 1800, 'switches': 192, 'rollbacks': 96, 'unsafe_windows': 192}`

