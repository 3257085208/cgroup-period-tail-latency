# Round 14 Evaluation Report (`iZwz9a7qbq8w6z0cj035o1Z`)

- **Node / Arch / Kernel / Sched**: `iZwz9a7qbq8w6z0cj035o1Z` / `x86_64` / `6.12.105+deb13-amd64` / `EEVDF` (CPU: `Intel(R) Xeon(R) Platinum`, virt: `kvm`, gov: `None`)

## Track `C_live_10`

| Subgroup | Arm | Mode | p50 | p95 | p99 | p99.9 | Steady p99 | Sched RPS | Comp RPS | Max disp p99 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `periodic_200ms` | `APC_rate_1w` | `burst` | 53.16 | 78.80 | 86.48 | 106.22 | 83.56 | 3000.0 | 3000.0 | 1.12 |
| `periodic_200ms` | `APC_rate_1w` | `closed` | 1.62 | 7.53 | 9.70 | 13.20 | 9.66 | 5157.9 | 5157.9 | 0.00 |
| `periodic_200ms` | `APC_rate_2w` | `burst` | 39.76 | 65.73 | 87.42 | 111.46 | 77.37 | 3000.0 | 3000.0 | 1.10 |
| `periodic_200ms` | `APC_rate_2w` | `closed` | 1.62 | 7.41 | 10.99 | 14.10 | 10.98 | 5158.1 | 5158.1 | 0.00 |
| `periodic_200ms` | `H100` | `burst` | 36.99 | 77.46 | 85.99 | 125.38 | 84.78 | 3000.0 | 3000.0 | 1.41 |
| `periodic_200ms` | `H100` | `closed` | 1.51 | 1.91 | 52.76 | 53.98 | 52.76 | 5226.1 | 5226.1 | 0.00 |
| `periodic_200ms` | `H5` | `burst` | 77.30 | 100.59 | 106.12 | 110.18 | 105.96 | 3000.0 | 3000.0 | 1.02 |
| `periodic_200ms` | `H5` | `closed` | 1.62 | 7.86 | 9.58 | 15.23 | 9.59 | 5155.6 | 5155.6 | 0.00 |

| Scope | Arm | Ratio | 95% CI | Blocks |
|---|---|---:|---|---:|
| `periodic_200ms|burst|p99_vs_H5` | `APC_rate_1w` | **0.812** | [0.723, 0.903] | 10 |
| `periodic_200ms|burst|p999_vs_H5` | `APC_rate_1w` | **1.092** | [0.884, 1.332] | 10 |
| `periodic_200ms|burst|steady_p99_vs_H5` | `APC_rate_1w` | **0.770** | [0.664, 0.883] | 10 |
| `periodic_200ms|burst|steady_p999_vs_H5` | `APC_rate_1w` | **0.957** | [0.766, 1.169] | 10 |
| `periodic_200ms|burst|p99_vs_H5` | `APC_rate_2w` | **0.827** | [0.778, 0.880] | 10 |
| `periodic_200ms|burst|p999_vs_H5` | `APC_rate_2w` | **1.057** | [0.884, 1.256] | 10 |
| `periodic_200ms|burst|steady_p99_vs_H5` | `APC_rate_2w` | **0.712** | [0.625, 0.806] | 10 |
| `periodic_200ms|burst|steady_p999_vs_H5` | `APC_rate_2w` | **0.908** | [0.705, 1.150] | 10 |
| `periodic_200ms|burst|p99_vs_H5` | `H100` | **0.744** | [0.624, 0.880] | 10 |
| `periodic_200ms|burst|p999_vs_H5` | `H100` | **0.966** | [0.867, 1.094] | 10 |
| `periodic_200ms|burst|steady_p99_vs_H5` | `H100` | **0.738** | [0.618, 0.874] | 10 |
| `periodic_200ms|burst|steady_p999_vs_H5` | `H100` | **0.854** | [0.770, 0.940] | 10 |
| `periodic_200ms|closed|p99_vs_H5` | `APC_rate_1w` | **1.028** | [0.909, 1.171] | 10 |
| `periodic_200ms|closed|p999_vs_H5` | `APC_rate_1w` | **0.937** | [0.820, 1.088] | 10 |
| `periodic_200ms|closed|steady_p99_vs_H5` | `APC_rate_1w` | **1.019** | [0.901, 1.159] | 10 |
| `periodic_200ms|closed|steady_p999_vs_H5` | `APC_rate_1w` | **0.919** | [0.789, 1.078] | 10 |
| `periodic_200ms|closed|p99_vs_H5` | `APC_rate_2w` | **1.091** | [0.997, 1.202] | 10 |
| `periodic_200ms|closed|p999_vs_H5` | `APC_rate_2w` | **0.971** | [0.890, 1.075] | 10 |
| `periodic_200ms|closed|steady_p99_vs_H5` | `APC_rate_2w` | **1.086** | [0.993, 1.195] | 10 |
| `periodic_200ms|closed|steady_p999_vs_H5` | `APC_rate_2w` | **0.948** | [0.878, 1.034] | 10 |
| `periodic_200ms|closed|p99_vs_H5` | `H100` | **5.336** | [4.871, 5.801] | 10 |
| `periodic_200ms|closed|p999_vs_H5` | `H100` | **3.725** | [3.390, 4.125] | 10 |
| `periodic_200ms|closed|steady_p99_vs_H5` | `H100` | **5.316** | [4.847, 5.792] | 10 |
| `periodic_200ms|closed|steady_p999_vs_H5` | `H100` | **3.725** | [3.391, 4.127] | 10 |
| `periodic_200ms|both_all|p99_vs_H5` | `APC_rate_1w` | **0.914** | [0.839, 1.002] | 10 |
| `periodic_200ms|both_steady|p99_vs_H5` | `APC_rate_1w` | **0.885** | [0.806, 0.982] | 10 |
| `periodic_200ms|both_all|p99_vs_H5` | `APC_rate_2w` | **0.950** | [0.899, 1.009] | 10 |
| `periodic_200ms|both_steady|p99_vs_H5` | `APC_rate_2w` | **0.879** | [0.812, 0.956] | 10 |
| `periodic_200ms|both_all|p99_vs_H5` | `H100` | **1.992** | [1.792, 2.202] | 10 |
| `periodic_200ms|both_steady|p99_vs_H5` | `H100` | **1.980** | [1.779, 2.191] | 10 |

| Arm | Mode | Windows | Switches | Rollbacks | %H100 | Slot Frac | Slot CV | Sched RPS | Comp RPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `APC_rate_1w` | `burst` | 2240 | 21 | 1 | 99.02% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_rate_1w` | `closed` | 2240 | 17 | 16 | 0.31% | 1.000 | 0.152 | 5145.0 | 5145.0 |
| `APC_rate_2w` | `burst` | 2240 | 20 | 0 | 98.21% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `APC_rate_2w` | `closed` | 2240 | 15 | 15 | 0.27% | 1.000 | 0.141 | 5152.5 | 5152.5 |
| `H100` | `burst` | 2240 | 0 | 0 | 100.00% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `H100` | `closed` | 2240 | 0 | 0 | 100.00% | 0.800 | 0.855 | 5210.0 | 5210.0 |
| `H5` | `burst` | 2240 | 0 | 0 | 0.00% | 0.300 | 1.992 | 3000.0 | 3000.0 |
| `H5` | `closed` | 2240 | 0 | 0 | 0.00% | 1.000 | 0.144 | 5155.0 | 5155.0 |

