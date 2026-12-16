# Round 12 Evaluation Report (`localhost`)

- **Node / Arch / Kernel**: `localhost` / `aarch64` / `6.1.0-47-arm64` (CPUs: 1)

## Suite `micro1` (1-vCPU Continuous Gap & `cpu.max.burst`)

| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (µs) | Burst used (µs) |
|---|---:|---:|---:|---:|---:|---:|
| `H10_Bpc` | 5 | 28.02 | 64.0 | 372.52 | 4810645 | 319870 |
| `H25_Bpc` | 5 | 44.16 | 221.0 | 373.49 | 3127836 | 840852 |
| `H5` | 5 | 12.02 | 6.0 | 367.95 | 5510940 | 0 |
| `H50` | 5 | 33.13 | 200.0 | 370.74 | 2697815 | 0 |
| `H5_Bc` | 5 | 16.16 | 70.0 | 368.61 | 4905699 | 301166 |
| `H5_Bpc` | 5 | 16.05 | 50.0 | 371.70 | 5290423 | 180240 |
| `S5_B` | 5 | 7.33 | 0.0 | 368.50 | 5963930 | 8241 |
| `free` | 5 | 6.54 | 0.0 | 738.47 | 0 | 0 |

