# 有限寄存器程序：本地研究结果（2026-11-13）

固定 `segment_reset_2d`、12,000 更新，在 RTX 5060 上对 Direct、State、Filler 使用 seed 42、43、44，得到三组配对、九个新训练模型。主指标是完整 held-out 6,144 例的答案精确匹配（EM）；生成采用最终 checkpoint、贪心解码和完整前缀。

## 完整 held-out：原始答案 EM

| 条件 | seed 42 | seed 43 | seed 44 | 三 seed 均值 |
| --- | ---: | ---: | ---: | ---: |
| Direct | 32.36% | 24.09% | 31.20% | 29.22% |
| State | 96.03% | 99.22% | 87.43% | 94.23% |
| Filler | 21.74% | 21.32% | 19.63% | 20.90% |

同 seed 配对差值（百分点；均值、样本 SD、范围均描述这三个模型种子）：

| 对照 | seed 42 | seed 43 | seed 44 | 均值 | 样本 SD | 范围 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| state - direct | +63.67 | +75.13 | +56.23 | +65.01 | 9.52 | +56.23 至 +75.13 |
| state - filler | +74.28 | +77.90 | +67.81 | +73.33 | 5.11 | +67.81 至 +77.90 |

![各条件及种子的原始答案准确率](research-primary-raw.png)

## 次要结果与范围

长度平衡 function-macro 先在每个长度内对查询函数等权，再对长度等权；[次要图](research-secondary-macro.png) 和 [完整精简结果](test-results.json) 包含各 split、seed、分层和配对差值。原始答案 EM：

| Split | Direct 均值 | State 均值 | Filler 均值 |
| --- | ---: | ---: | ---: |
| test_seen | 68.27% | 97.85% | 60.22% |
| test_atomic | 100.00% | 99.29% | 98.12% |

Direct、Filler 在 seen 上并未普遍达到高准确率；Filler seed 44 的 atomic 答案 EM 为 95.29%。因此不能把差异仅归为组合泛化困难。Atomic 长度为 1，不输出中间状态，其 trace EM 是空序列的平凡匹配，故这里只报告答案 EM。

预测试语义审计枚举 343 个初始状态；训练多步模板实际输出的中间寄存器标量函数覆盖了 133 个 held-out 查询函数中的 8 个，涉及 448/6,144 个样本。对其余 **5,696** 个共同 ID 的补充分析保持三条件相同子集；这不是最初的预注册，也不改变全量主分析。函数相同不等于提示相同；未暴露仅指审计所枚举的标量函数，不排除共享原子规则或其他可复用结构。

| 子集对照 | 三 seed 均值差（百分点） | 样本 SD | 范围 |
| --- | ---: | ---: | ---: |
| state - direct | +65.33 | 9.70 | +56.34 至 +75.61 |
| state - filler | +73.22 | 5.44 | +67.35 至 +78.09 |

[预测试 census](pretest-semantic-exposure.json)、[补充计划](supplemental-pretest-analysis-plan.json) 和 [严格子集结果](unexposed-results.json) 给出 ID、精确指标与哈希。Held-out 的最终查询函数与 seen 函数集不重合，禁止的 MUL→ADD 数据依赖边不在训练集；但两个 split 的依赖深度及操作频率不保证匹配，跨 split 差距不构成纯粹的因果难度测量。

## 选择、预算与测量范围

架构及预算基于 **State seed 42 验证**选定，未分别为每种条件寻找最优超参数；比较限于这一共同选定配置。seed 42 曾用于校准，但研究的九个模型均为新训练；校准不增加独立研究 seed。状态表示是否在模型内部被使用，以及其因果机制，不能由本次准确率证明。

模型 848,128 参数，FP32，训练 batch 64、评估 batch 32。固定更新不等于固定监督 token：Direct 每 seed 1,536,000，State 与 Filler 对应 seed 分别 8,269,308、8,280,176、8,286,496，故计算与监督预算不等。数据、完整预测、权重和日志已通过独立的寄存器程序 Release 分发；运行记录的隐私脱敏范围见下文。

实际环境为 RTX 5060、PyTorch 2.7.1+cu128 / CUDA 12.8，驱动 595.95；驱动报告 CUDA 13.2 是其支持能力，不是框架运行时。最多两个训练进程共享 GPU，非性能基准。训练 loop 时间包括组批及周期 checkpoint I/O；评估 `summary.seconds` 含加载、数据哈希、初始化、生成及预测 I/O，并非纯推理时间。初始化、生成、I/O 单项耗时未测；进程总耗时单列。Torch allocator 的 peak allocated 与 reserved 分开记录，不能当作设备显存占用；设备峰值及 CPU RSS 未测，nvidia 读数只是共享设备快照，不是每进程峰值。[运行审计](run-audit.json) 保留测量字段。最初目录冲突预检零训练步；原始错误日志未保留，恢复说明不能当完整失败日志。

首次 test_seen / seed 42 / Direct 的单格命令字符串未保留；共同测试阶段的环境、batch 32、checkpoint 及时间有记录，不应将其当作该单格的原始命令记录。

## 来源与复核

- [冻结协议](frozen-protocol.json)、[研究配置](research-segment_reset_2d-12000.json)、[数据 manifest](dataset-manifest.json)、[重建数据审计](audit-register-pilot.json)。原始数据 `audit.json` 早于 seed rebuild；此处使用本轮重建审计。
- [2D 12k 校准](calibration/2d-12000-analysis.json)、[absolute 30k 校准](calibration/absolute-30000-analysis.json)：选择仅使用验证，不使用测试结果。
- 代码修订 `11d7ce87ffbfbe39eaec46be65f2006de099a8f1`；实验源指纹 `7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a`。文件与本地大工件哈希见 [工件清单](artifact-manifest.json)。
- `tools/analyze_registers.py` 对显式 manifest 重判预测；`tools/analyze_unexposed.py` 验证同一完整分析和 census 后计算公共子集；`tools/render_register_results.py` 从已验证 JSON 绘图。参见各工具 `--help`。再生需该修订的源码以及 Release 中对应的数据、checkpoint 和预测；哈希核对不是重新训练复现。`tools/compact_results.py` 从完整分析生成精简 JSON，保留源分析 SHA-256。

从仓库根目录已检查以下命令：

```powershell
.venv/Scripts/python.exe submissions/experiments/results/local/register-programs-20261113/tools/test_analyzer.py
.venv/Scripts/python.exe submissions/experiments/results/local/register-programs-20261113/tools/test_unexposed.py
.venv/Scripts/python.exe submissions/experiments/results/local/register-programs-20261113/tools/test_portability.py
python submissions/experiments/tools/verify_archive.py
```

## Release 下载与复核

[寄存器程序 Release](https://github.com/TianQijia/data8014-gp/releases/tag/register-programs-20261113-v1) 与 RTC 的既有 Release 分开。五个 ZIP 分别保存数据集、研究 checkpoint、研究评估、校准、来源及日志；完整的 [逐文件 Release manifest](release-manifest.json) 记录源文件和发布副本的大小及 SHA-256，[Release 索引](release-index.json) 固定各资产地址与哈希。科学数据、权重、预测和 source snapshot 保持原始字节；20 个运行环境记录仅替换机器用户名根路径，38 个 GPU 快照删除进程表并保留设备读数。脱敏记录的原始和发布哈希分别列出；原始记录保留本地。

在新的仓库 checkout 使用冻结源码 `11d7ce87ffbfbe39eaec46be65f2006de099a8f1`，从该仓库根目录下载。先核对 manifest 和独立验证器的已固定哈希，再检查并解压；示例为 PowerShell：

```powershell
gh release download register-programs-20261113-v1 --repo TianQijia/data8014-gp --dir register-release-download
if ((Get-FileHash register-release-download/register-release-manifest.json -Algorithm SHA256).Hash.ToLower() -ne 'e7b9ec6d0eecf946050ce3771cac607b24ca6c1f824934fb947783a86bc7f329') { throw 'Manifest hash mismatch' }
if ((Get-FileHash register-release-download/verify-register-release.py -Algorithm SHA256).Hash.ToLower() -ne 'b2646a51f9a9cb5693b7b4ca836381ae9915f7e47692e57388f2900c9ef3a089') { throw 'Verifier hash mismatch' }
python register-release-download/verify-register-release.py --manifest register-release-download/register-release-manifest.json --assets-dir register-release-download
python register-release-download/verify-register-release.py --manifest register-release-download/register-release-manifest.json --assets-dir register-release-download --extract-to .
```

验证器核对 ZIP 及成员哈希、source snapshot 的原始源码绑定和安全路径；目标已有不同字节时拒绝覆盖。安装适合该 checkout 的依赖后，以下使用新的输出文件重判保存的测试预测，不重新训练：

```powershell
python runs/register-programs/20261113/tools/analyze_registers.py --manifest runs/register-programs/20261113/research/2d-12000/analysis/all-test-manifest.json --output runs/register-programs/20261113/research/2d-12000/analysis/reproduced-primary.json
python runs/register-programs/20261113/tools/analyze_unexposed.py --manifest runs/register-programs/20261113/research/2d-12000/analysis/all-test-manifest.json --verified-analysis runs/register-programs/20261113/research/2d-12000/analysis/reproduced-primary.json --census runs/register-programs/20261113/pretest-semantic-exposure.json --plan runs/register-programs/20261113/supplemental-pretest-analysis-plan.json --protocol runs/register-programs/20261113/frozen-protocol.json --output runs/register-programs/20261113/research/2d-12000/analysis/reproduced-unexposed.json
```
