# 本地 RTX 5060 8GB

**当前从零训练的小 Transformer 在这张卡上有充分的显存可行性证据。** 2026-10-23 的旧 pilot 已完整运行；2026-11-07 又用 F0 模型源码做了训练张量探针。后者没有加载项目数据或 checkpoint，也没有重跑正式实验。可复核数值见[本地结果与探针](../results/local/README.md)。

## 已经运行的负载

| 负载 | 规模与设置 | 已观察结果 | 范围 |
| --- | --- | --- | --- |
| 旧本地 pilot | 810,752 参数；4 层、width 128、4 heads；batch 256；FP32；最多 96 个位置 | 27/27 run 完成，总墙钟求和约 2,302.5 秒；PyTorch peak allocated 最大 414.62 MiB | 三划分 × 三 seed × 三条件的小任务完整训练与评估 |
| F0 原尺寸显存探针 | 813,312 参数；4 层、width 128、4 heads；batch 128；序列长 128；BF16 autocast、FP32 参数 | 两次 optimizer step 均完成；peak allocated 362.01 MiB，reserved 410.00 MiB | 随机 token、fresh initialization 的合成探针 |
| width 256 候选显存探针 | 3,199,488 参数；其余探针设置同上 | 两次 optimizer step 均完成；peak allocated 716.70 MiB，reserved 794.00 MiB | 仅容量可行性；未做项目数据训练或模型选择 |

两项探针都检查了 loss、梯度和参数有限；synthetic seed 为 8014。它们覆盖了最大序列长度的训练张量，但未覆盖完整评估解码、checkpoint I/O、长期训练或吞吐。PyTorch allocated/reserved 不包括桌面、CUDA context 与其他进程；不能用表中数值代替整张显卡总占用。显存需求也不会随参数量简单线性增长。

因此，现阶段本地适合开发、单 run 验证及后续小模型实验；云端适合需要并行、长时运行或更多独立种子的工作。是否把 F0 全流程迁到本地，应先在新输出目录验收同一冻结配置的数据读取、完整评估和保存/恢复；现有探针不等于这项验收已经完成。

## 环境确实有差异

| 项目 | 已记录本地环境 | 云端既有实验环境 |
| --- | --- | --- |
| OS / Python | Windows 11 / Python 3.12.10 | Ubuntu 24.04 镜像 / Python 3.12.3 |
| PyTorch | 2.7.1+cu128 | 2.8.0a0+5228986c39.nv25.06 |
| PyTorch CUDA build | 12.8 | 12.9 |
| GPU | GeForce RTX 5060，compute capability 12.0，约 8GB | H100 80GB |

本地历史矩阵乘法检查成功，旧 pilot 与本轮探针也实际执行了 CUDA 运算。判断兼容性时应检查**当前解释器所加载的** PyTorch/CUDA 与真实运算；`nvidia-smi` 显示驱动能支持的 CUDA 版本，不能代替 PyTorch 的 build 版本。

这些是两个已用环境的记录，不能直接称为同一锁文件环境复现。迁移时保存实际版本和数据/源码/配置身份，先跑有明确预期的小检查；不要仅凭 GPU 可用或 loss 有限宣布科学结果一致。固定 seed 也不能保证不同设备、库版本和精度下逐位相同。

## 科学结论不要随硬件记录混合

旧 pilot 的 held-out 均值为 Direct 18.16%、Scratchpad 39.09%、Filler 21.59%，每条件 9 个 run。它说明旧任务里中间步骤有可观察的收益，但旧任务与 F0 的任务/数据/停止/评估均不同。F0 的结论应只引用[云端正式结果](../results/cloud/README.md)，不能把旧 pilot 的正向结果作为 F0 已成功的证据。

本地重跑若改变模型宽度、训练预算、数据生成或评价，另起实验系列，保留原始 F0。更换显卡不应顺便改变研究问题或事后挑选成功 seed。
