# Round 13 Agent Execution Prompt (DeepSeek / Remote Executor)

请严格按照以下流程在目标实验主机上执行 **Round 13（审稿人意见补实验与内核机制实证套件）**。所有实验代码均已打包并完成单元测试，置于仓库 `3257085208/SCI-II`（`master` 分支）下的 `manuscript/quota_periods/round13/`（含 `Round13-kit.zip` 与 `KIT.sha256`）。

---

## 一、严格执行边界（不可违反）

1. **禁止篡改代码与参数**：先在本机与每台远端节点校验 `sha256sum -c KIT.sha256` 并运行 `python3 test_r13.py`（Linux 节点须全部 5 项通过；macOS 本地可用 `--quick`）。严禁私自修改 `protocol.py`、`clients.py`、`cgroups.py`、`c_workers/*.c` 中的任何参数、随机种子、窗口或阈值，也严禁重跑挑选结果或删除异常/高抖动区组。
2. **禁止擅自安装服务或触碰无关机器**：
   - 仅限使用已有候选池节点（**绝对禁止触碰 `LEC-065`**、严禁购买新服务器、严禁改动生产主机或修改宿主机调度器/内核启动参数）。
   - 如果需要补充 **R2-1 独立物理机（bare-metal）** 验证，仅在用户额外提供了专属物理服务器 SSH 凭据时用 `--profile baremetal --include-micro1` 执行；若用户未提供物理机，不要自行采购或捏造结果，如实在状态汇总中标明即可。
3. **文件体积与分支规范**：严禁强推（`git push --force`），严禁提交任何 `>= 12 MB` 的单文件；`evaluate.py` 已内置 `<= 10.5 MiB` 自动分片与 `SHA256SUMS.txt` 校验。

---

## 二、阶段 0：只读预检与环境清理准备

在每个拟用候选节点上，先建立空的隔离委托子树（如尚未创建）：
```bash
sudo mkdir -p /sys/fs/cgroup/r13_delegated
sudo sh -c 'echo +cpu > /sys/fs/cgroup/cgroup.subtree_control && echo +cpu > /sys/fs/cgroup/r13_delegated/cgroup.subtree_control'
```
运行只读预检 + `burst_matrix`（Order A 正向写入、Order B 先写大 burst 再缩小 `cpu.max`、Order C 实际 `trickle -> spin` 有效 $B_{\mathrm{effective}}$ 实测，以及完整 CPU/governor/NUMA/virt/steal 信息收集）：
```bash
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated python3 preflight.py --out preflight_<NODE>.json
```

**各节点准入策略：**
- **`LEC-069`（x86_64 Linux 6.12.107 EEVDF，2 vCPU）**：预检通过后执行完整主套件（见阶段 1）。
- **`LEC-058`（x86_64 Linux 6.12.105 EEVDF，2 vCPU）**：预检通过后执行 `core` + `micro1`（作为第二台 2-vCPU 对照）。
- **`LEC-018`（aarch64 Linux 6.1.0-47 CFS，1 vCPU）**：预检通过后执行 `micro13` + `micro1`（含 `K_burst` 内核 burst 写入矩阵与 CFS `/proc/<pid>/sched` 统计，用于 **R1-2/R1-3** 同条件对比）。
- **`LEC-039`（x86_64 Linux 6.1.0-50 CFS，1 vCPU，470 MB RAM）**：Round 13 的 `cgroups.py` 已修复 `ps` 自身误触发问题。请重跑 `preflight.py`：若真实 `load1 <= 0.35`、`idle >= 88%` 且无真实活跃服务，则执行 `--suite micro13 --include-micro1`（**关键：提供与 `LEC-069/058` 同架构 x86_64 的 Linux 6.1 CFS 对照！**）；若仍未通过准入，按红线跳过并保留 `preflight_LEC-039.json`。
- **`LEC-005`（x86_64 Linux 6.18.37-xanmod1）**：先只读检查 `uptime` 与 `ps`。Round 12 期间其存在 99.3% CPU 的长驻 `bash` 进程（`load1=1.45`）且缺 `python3`/`gcc`。**除非用户明确确认该节点已清理空闲并同意安装编译工具**，否则不要安装软件或运行重负载；若仅想采 `6.18` 的 `cpu.max` / `cpu.max.burst` Order-A/Order-B 内核校验返回值，须在空闲且获授权前提下用 `sh` 写入临时空子组读取 `EINVAL` 后立刻 `rmdir` 清理。
- **`LEC-021 / 070 / 073 / 038 / 045`**：仅在用户补充新 SSH 密钥时尝试预检，否则直接沿用不可达记录并跳过。

若 `preflight` 因高负载、`steal_pct > 2%` 等原因判定 `SKIP`，**禁止强制 `--allow-busy`**，保留 `preflight_<NODE>.json` 至 `results/<NODE>/` 并跳过该机。

---

## 三、阶段 1：正式运行命令（`launch.py`）

1. **`LEC-069`（主力 2-vCPU 全套，涵盖 `K_burst` + `M_model` + `Q_sens` + `W_ratio` + `H_sib` + `B_mix` + `C_live_rate`，预计 ~60–75 分钟）**：
```bash
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated \
  python3 launch.py --suite app13 --profile full --trace-mode audit \
  --out-dir results/LEC-069
```
2. **`LEC-058`（第二节点 2-vCPU 验证，涵盖 `micro1` + `K_burst` + `M_model` + `Q_sens` + `H_sib` + `B_mix`，预计 ~30 分钟）**：
```bash
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated \
  python3 launch.py --suite app13 --profile core --include-micro1 --trace-mode audit \
  --out-dir results/LEC-058
```
3. **`LEC-018` 与（若准入通过的）`LEC-039`（1-vCPU 跨内核/同架构 CFS 对照：`micro1` + `K_burst`，每台预计 ~8–10 分钟）**：
```bash
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated \
  python3 launch.py --suite micro13 --include-micro1 \
  --out-dir results/<NODE>
```
4. **（可选）若用户额外提供 1 台无虚拟化物理服务器（Bare-Metal，解决 R2-1）**：
```bash
sudo DELEGATED_SUBTREE=/sys/fs/cgroup/r13_delegated \
  python3 launch.py --suite app13 --profile baremetal --include-micro1 --trace-mode audit \
  --out-dir results/<BAREMETAL_NODE>
```

---

## 四、阶段 2：校验、清理、回传与最终汇报

1. **逐节点校验结果完整性**：
   在每台节点对应的 `manuscript/quota_periods/round13/results/<NODE>/` 下执行：
   `sha256sum -c SHA256SUMS.txt`
   确认全部 `OK`，且没有任何单文件超过 `10.5 MiB`（`round13_*_partXX.zip`）。
2. **清理远端节点临时环境**：
   结果拉回本地后，删除每台 VPS 上的 `/tmp/r13_*`，确认 `/sys/fs/cgroup/r13_delegated` 为空后执行 `sudo rmdir /sys/fs/cgroup/r13_delegated`。不修改任何系统服务与持久化配置。
3. **汇总并提交推送**：
   - 将节点原始对比表与状态写入 `manuscript/quota_periods/round13/results/ROUND13_STATUS.md`。
   - 仅提交 `manuscript/quota_periods/round13/` 下产物，普通分批 `git push origin master` 至 `3257085208/SCI-II`（不碰 `v11/`、`v12/`、`round12/`）。
4. **最终汇报必须按表如实列出**：
   - **A1 内核 Burst 写入矩阵（Order A / Order B / Order C 实测 $B_{\mathrm{effective}}$）** 在 `6.1`、`6.12`（及可选 `6.18`）上的确切返回值；
   - **K_burst 调度器对照表**：`LEC-018`/`039` (CFS) vs `LEC-069`/`058` (EEVDF) 的 `wait_sum_ms`、`voluntary/nonvoluntary ctxt_switches`、`throttled_usec` 与 `steal_pct`；
   - **M_model 理论误差汇总**：`impulse` 与 `finite_wave` 的 `T_pred`、`T_meas`、$E_{\mathrm{model}} = T_{\mathrm{meas}} - T_{\mathrm{pred}}$ 与总体 `MAE`；
   - **Q_sens & W_ratio**：非 `50%/51%` 配额组合（`P50C50`, `P80C40`, `P50C51_50`, `P60C51_100`）和不同 $W_{\mathrm{burst}}/Q_c$ 反转阈值；
   - **H_sib 多子组共享父组竞争**：不同 `childA` 周期与 `childB` 干扰下的 `p99` 比值及 `sib_vs_none` 恶化倍数与父级 `throttled_usec`；
   - **B_mix 混合内存/列表负载**：`http_mem`（4 MiB RAM + SHA256）与 `redis_mix` 的 `p50/p95/p99/p99.9`；
   - **C_live_rate 真机在线控制结果**：`APC_rate_1w`（0.4 s）与 `APC_rate_2w`（0.8 s）对比 `APC_400ms`、`H5`、`H100` 在 `45 s` 阶段下的全窗与稳态 `p99` / `p99.9`、`sched_rps` vs `comp_rps`、`active_slot_frac` 及实际切换/误回退次数，如有异常须原文汇报，不得过滤。
