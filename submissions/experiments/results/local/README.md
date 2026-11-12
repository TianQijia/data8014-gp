# 本地实验记录

这里保存 2026-10-23 的旧本地 pilot、2026-11-07 对正式模型做的两步显存检查，以及 [2026-11-10 既有 State 2D 模型的 k=1 干预](state-interventions-20261110/README.md)和后续技术验收。**旧 pilot 与云端 F0 使用不同任务和训练协议，不能合并统计，也不能作为 F0 的本地复现。**

2026-11-10 的 [RTX 5060 缓存组批短程验收](throughput-5060-20261110/README.md)记录代码等价、配对时间与缓存容量，不计作新的科学实验。

2026-11-12 的 [Narrow Direct 配对跟进](narrow-direct-pair-20261112/README.md)记录两个本地新 seed 与已归档 State 的描述性比较，以及恢复和验收范围。

## 旧本地 pilot：27 个 run

RTX 5060 8GB 上完成 3 个条件 × 3 个任务划分 × 3 个训练种子。各条件的 9 个 run 等权汇总；下表为准确率均值 ± 样本标准差，单位为百分比。SD 描述这九次运行的离散程度，不是置信区间。

| 条件 | 单操作 | 已见两步组合 | 留出两步组合 |
|---|---:|---:|---:|
| direct | 99.87 ± 0.16 | 99.85 ± 0.16 | 18.16 ± 14.02 |
| scratchpad | 99.93 ± 0.07 | 99.84 ± 0.08 | 39.09 ± 7.65 |
| filler | 99.76 ± 0.46 | 99.86 ± 0.16 | 21.59 ± 14.12 |

Scratchpad 的留出准确率高于两个对照，但仍有约六成样本答错；不同任务划分带来的差异也较大。这组结果支持继续研究中间步骤，不能据此声称已经解决组合泛化。

模型为 4 层、宽度 128、4 个 attention head、810,752 个参数；FP32 训练，batch 256。训练只见单操作和部分两步组合；每个划分将 3 对无序操作组合的两个顺序同时留出。字符串长度为 6–10，字母表为 `abcdefgh`，操作为 `R/L/S/I/M`。训练集在线生成，数据种子和各划分的留出组合均保存在记录中。

每个 run 最多 20,000 步；每 1,000 步检查 19 个已见任务，所有任务验证准确率达到 98% 就提前停止。27 个 run 均在 2,000–8,000 步结束。每个 run 的最终评估包含单操作 1,000 条、已见组合 2,800 条、留出组合 3,000 条。同一个划分和训练种子下，三个条件共享测试输入。主评估使用模型自由生成的最终答案做 exact match；scratchpad 干预是另一项诊断。

所有 run 的累计耗时为 **2,302.50 秒（38.37 分钟）**，包括初始化、训练、验证、检查点写入和最终评估；不是纯 GPU 计算时间。历史 `torch.cuda.max_memory_allocated` 最大值为 direct **304.49 MiB**、scratchpad/filler **414.62 MiB**，不包含桌面、CUDA context 和其他进程。

可查看：

- [汇总与本次归档核对范围](legacy-pilot/summary.json)：准确率、各划分结果、耗时和显存。
- [逐 run 索引](legacy-pilot/index.json)：27 个 result、config、完整验证历史及便携形式的重建命令。
- [数据来源与随机数规则](legacy-pilot/data-provenance.json)：在线生成方式、测试与干预种子、模型版本及可比性限制。
- [历史环境](legacy-pilot/environment.json)和[历史依赖](legacy-pilot/dependencies-historical.json)：Python 3.12.10、PyTorch 2.7.1+cu128、CUDA 12.8；这是旧 pilot 的实际环境记录，不是项目通用依赖要求。
- [最初环境失败记录](legacy-pilot/environment_initial.json)和[安装记录](legacy-pilot/environment_setup.json)：最初未安装 torch，之后环境检查通过。
- [历史调度状态](legacy-pilot/state.json)和[历史审计结果](legacy-pilot/audit-historical.json)：原记录按原样保留；后者不是本次重新运行审计脚本的产物。
- [来源与转换清单](legacy-pilot/source-manifest.json)：原件与发布件分别记录 SHA-256；验证历史从 JSONL 转为 JSON 数组，数值和顺序未改。

2026-11-07 的归档检查重新读取了 **183,600 条主预测、9,000 条干预记录和 120 条验证记录**，核对参考答案、记录的正确性、计数、均值/SD、提前停止门槛、9 组配对测试输入及历史源码摘要。没有重新训练、生成预测或加载 checkpoint。原始审计还包含 token 解析等检查；其历史结论与这次核对的范围须分别理解。

`config.json` 中的 `run.status=running` 和 `steps=0` 是启动时快照；完成状态与最终步数以同目录的 `result.json` 为准。`source_sha256` 是按旧训练器算法对排序后的顶层 Python 文件名和字节做的摘要，不是 Git commit。

## 正式模型的本地显存检查

[检查结果](memory-probe/result.json)记录了 2026-11-07 在 RTX 5060 8GB、PyTorch 2.7.1+cu128 / CUDA 12.8 环境中，用正式 F0 代码执行的合成输入检查。两种宽度均为 4 层、batch 128、长度 128、BF16 autocast、FP32 参数，各执行两步 AdamW 更新。

| 宽度 | 参数 | Torch allocated 峰值 | Torch reserved 峰值 |
|---:|---:|---:|---:|
| 128 | 813,312 | 362.01 MiB | 410 MiB |
| 256 | 3,199,488 | 716.70 MiB | 794 MiB |

两组 loss、梯度及参数有限。这说明当前正式模型与加宽版本都有充足显存余量。它使用随机 token，没有加载项目数据或权重；不能用于评价准确率、长时稳定性、完整评估流程或加宽后的 OOD 表现。[检查来源清单](memory-probe/source-manifest.json)保留原始结果、脚本及正式代码模块的 hash。

## 完整资料与重新整理

[实验 Release](https://github.com/TianQijia/data8014-gp/releases/tag/experiments-20261107)提供：

- [legacy-local-pilot-20261023.zip](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/legacy-local-pilot-20261023.zip)：旧 pilot 的原始预测、干预、checkpoint、日志、源码和环境记录。这里的轻量记录不包含 checkpoint 和完整预测。
- [experiment-sources-20261107.zip](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/experiment-sources-20261107.zip)：归档源码与显存检查脚本。显存脚本位于 `tmp/results-review-20261107/probe_memory.py`。

机器本地路径已从发布版环境记录和显存检查命令中移除；hash 清单明确区分原件与转换后的文件。原始训练命令未单独捕获，索引中的命令是根据当时 launcher 和 config 重建的便携等价形式。

归档程序只使用 Python 标准库。下载并解包上述资料后，从仓库根目录运行以下命令，可重新核对原始记录并生成轻量 JSON；本次已使用同样参数结构在实际原件上执行通过。输入位置可由 `--pilot`、`--memory-result` 和 `--memory-script` 指向解包后的文件：

```text
python submissions/experiments/results/local/archive_records.py --pilot pilot_46b --memory-result tmp/results-review-20261107/local/memory-probe.json --memory-script tmp/results-review-20261107/probe_memory.py --output submissions/experiments/results/local
```

此命令重新整理现有记录，不启动训练。旧 pilot 的训练入口及依赖按其 Release 内 README 使用；直接在带有已完成结果的原目录执行旧 `run_all.py` 会跳过已经完成的 run。
