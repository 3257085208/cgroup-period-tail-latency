# Round 13 Evaluation Report (`localhost`)

- **Node / Arch / Kernel / Sched**: `localhost` / `aarch64` / `6.1.0-47-arm64` / `CFS` (CPU: `Neoverse-N1`, virt: `kvm`, gov: `None`)
- **Burst Matrix**: Order-A=`[{'label': 'eq_quota', 'cpu_max': '5000 10000', 'write_burst': 5000, 'status': 'accepted', 'readback_burst': '5000', 'error': ''}, {'label': 'quota_plus_1', 'cpu_max': '5000 10000', 'write_burst': 5001, 'status': 'errno_22', 'readback_burst': '5000', 'error': '[Errno 22] Invalid argument'}, {'label': 'eq_period', 'cpu_max': '5000 10000', 'write_burst': 10000, 'status': 'errno_22', 'readback_burst': '5000', 'error': '[Errno 22] Invalid argument'}]` | Order-B shrink=`{'initial_cpu_max': '25000 50000', 'initial_burst': 25000, 'shrink_target': '5000 10000', 'status': 'errno_22', 'readback_cpu_max': '25000 50000', 'readback_burst': '25000', 'error': '[Errno 22] Invalid argument'}`

## Suite `micro1`

| Arm | Blocks | Max gap med (ms) | Gaps >= 10 ms | Mops/s | Throttled (us) | Burst used (us) |
|---|---:|---:|---:|---:|---:|---:|
| `H10_Bpc` | 5 | 28.01 | 64.0 | 372.06 | 4822715 | 311915 |
| `H25_Bpc` | 5 | 44.20 | 227.0 | 372.67 | 3283232 | 796765 |
| `H5` | 5 | 12.01 | 3.0 | 368.44 | 5503795 | 0 |
| `H50` | 5 | 32.56 | 200.0 | 370.90 | 2711573 | 0 |
| `H5_Bc` | 5 | 16.02 | 73.0 | 368.21 | 4889329 | 299572 |
| `H5_Bpc` | 5 | 16.02 | 45.0 | 371.68 | 5292092 | 175454 |
| `S5_B` | 5 | 7.21 | 0.0 | 368.94 | 5970897 | 8946 |
| `free` | 5 | 4.96 | 0.0 | 738.21 | 0 | 0 |

## Track `K_burst`

| Arm | Max gap med (ms) | Throttled (us) | Wait sum (ms) | Vol ctxt | Nonvol ctxt | Steal % |
|---|---:|---:|---:|---:|---:|---:|
| `H100` | 52.54 | 280042 | None | 0 | 799 | 0.11 |
| `H25` | 20.40 | 3073286 | None | 0 | 909 | 0.11 |
| `H5` | 12.02 | 4125704 | None | 0 | 1569 | 0.14 |
| `H50` | 32.41 | 2102683 | None | 0 | 819 | 0.11 |

