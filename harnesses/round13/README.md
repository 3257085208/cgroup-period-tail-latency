# Round 13 Execution Kit

Self-contained C11 + Python 3.9+ stdlib suite implementing Round 13 reviewer verification tracks (`K_burst`, `M_model`, `Q_sens`, `W_ratio`, `H_sib`, `B_mix`, `C_live_rate`) alongside `micro1`.

## Quick Verification
```bash
sha256sum -c KIT.sha256
python3 test_r13.py
```

## Example Live Invocation (per host role)
```bash
sudo mkdir -p /sys/fs/cgroup/r13_delegated
sudo sh -c 'echo +cpu > /sys/fs/cgroup/cgroup.subtree_control && echo +cpu > /sys/fs/cgroup/r13_delegated/cgroup.subtree_control'
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 preflight.py --out preflight_<NODE>.json --strict

# 2-vCPU primary (e.g., LEC-069):
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 launch.py --suite app13 --profile full --trace-mode audit
# 2-vCPU secondary (e.g., LEC-058):
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 launch.py --suite app13 --profile core --include-micro1 --trace-mode audit
# 1-vCPU CFS/EEVDF nodes (e.g., LEC-018, LEC-039):
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 launch.py --suite micro13 --include-micro1
```
