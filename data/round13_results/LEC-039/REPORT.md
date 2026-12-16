# Round 13 Evaluation Report (`localhost`)

- **Node / Arch / Kernel / Sched**: `localhost` / `x86_64` / `6.1.0-50-cloud-amd64` / `CFS` (CPU: `QEMU Virtual CPU version 2.5+`, virt: `kvm`, gov: `None`)
- **Burst Matrix**: Order-A=`[{'label': 'eq_quota', 'cpu_max': '5000 10000', 'write_burst': 5000, 'status': 'accepted', 'readback_burst': '5000', 'error': ''}, {'label': 'quota_plus_1', 'cpu_max': '5000 10000', 'write_burst': 5001, 'status': 'errno_22', 'readback_burst': '5000', 'error': '[Errno 22] Invalid argument'}, {'label': 'eq_period', 'cpu_max': '5000 10000', 'write_burst': 10000, 'status': 'errno_22', 'readback_burst': '5000', 'error': '[Errno 22] Invalid argument'}]` | Order-B shrink=`{'initial_cpu_max': '25000 50000', 'initial_burst': 25000, 'shrink_target': '5000 10000', 'status': 'errno_22', 'readback_cpu_max': '25000 50000', 'readback_burst': '25000', 'error': '[Errno 22] Invalid argument'}`

## Suite `micro1`

| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (us) | Burst used (us) |
|---|---:|---:|---:|---:|---:|---:|
| `H10_Bpc` | 5 | 31.91 | 67.0 | 103.92 | 4861921 | 299475 |
| `H25_Bpc` | 5 | 46.04 | 235.0 | 104.89 | 3255176 | 782871 |
| `H5` | 5 | 17.28 | 10.0 | 100.94 | 5527539 | 0 |
| `H50` | 5 | 35.00 | 200.0 | 101.95 | 2660948 | 0 |
| `H5_Bc` | 5 | 46.30 | 72.0 | 103.55 | 4893537 | 323565 |
| `H5_Bpc` | 5 | 24.55 | 49.0 | 107.77 | 5300889 | 186513 |
| `S5_B` | 5 | 12.60 | 8.0 | 99.62 | 5926631 | 23712 |
| `free` | 5 | 35.67 | 100.0 | 184.62 | 0 | 0 |

## Track `K_burst`

| Arm | Max gap med (ms) | Throttled (us) | Wait sum (ms) | Vol ctxt | Nonvol ctxt | Steal % |
|---|---:|---:|---:|---:|---:|---:|
| `H100` | 58.92 | 0 | None | 0 | 627 | 0.55 |
| `H25` | 30.55 | 2922678 | None | 0 | 863 | 0.53 |
| `H5` | 14.00 | 4074044 | None | 0 | 1585 | 0.19 |
| `H50` | 35.41 | 2021241 | None | 0 | 857 | 0.22 |

