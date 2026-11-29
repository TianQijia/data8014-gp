# 权重、原始记录与源码下载

首批资产位于 [experiments-20261107 Release](https://github.com/TianQijia/data8014-gp/releases/tag/experiments-20261107)。仓库为私有，协作者登录自己的 GitHub 账号后访问；不需要 AOSS 密钥。首批资产的大小和 SHA-256 见 [manifest.json](manifest.json)。

| 资产 | 内容 | 运行来源 |
| --- | --- | --- |
| [云端权重](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/cloud-weights-20261106.zip) | 25 份原始训练权重、13 份独立标识的重建初始化和对应清单 | 云端训练；初始化在 CPU 重建 |
| [旧本地 pilot](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/legacy-local-pilot-20261023.zip) | 27 个 run 的 checkpoint、主预测、干预、日志、配置和旧源码 | 本地 |
| [实验源码](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/experiment-sources-20261107.zip) | 按代码版本分开的历史源码快照和归档/显存检查源码 | 本地与云端，分别标识 |
| [云端原始记录](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/cloud-scientific-records-20261107.zip) | 570 份数据、运行记录和评估输出；含 F0 18 份逐样本预测及 Posthoc B 24 个单元记录 | 云端 |

后续补档的 Release、资产大小、SHA-256、成员数量和来源见 [补档索引](release-backfill-20261129.json)。

| Release | 内容 |
| --- | --- |
| [长度与固定位置](https://github.com/TianQijia/data8014-gp/releases/tag/rtc-length-placement-20261128-v1) | 长度推理和固定位置训练记录，复用已发布数据及权重 |
| [Narrow Direct 103/104](https://github.com/TianQijia/data8014-gp/releases/tag/narrow-direct-pair-20261112-v1) | 终点、独立标识的中断恢复节点及 fresh 逐例预测 |
| [字符串对照](https://github.com/TianQijia/data8014-gp/releases/tag/optional-string-controls-20261129-v1) | 新终点、恢复节点及逐例预测，复用已发布权重和预测 |
| [Decoder parity 基准](https://github.com/TianQijia/data8014-gp/releases/tag/decoder-parity-benchmarks-20261111-v1) | 技术基准记录及分别标识的回放与重建源码 |

## 校验与选择

下载后先核对 ZIP 的 SHA-256，再解包检查包内文件清单。Windows 可用 `Get-FileHash -Algorithm SHA256 <downloaded-file>`，Linux 可用 `sha256sum <downloaded-file>`；与本目录清单中的完整值逐字符比较。ZIP CRC 检查和模型加载不是同一回事。

前三批补档需把同一 Release 的全部 ZIP、清单和验证脚本下载至同一目录。将以下变量设为下载目录及索引中的 `manifest_name`（各批次可能为 `artifacts-manifest.json` 或 `release-manifest.json`），从仓库根目录运行。

```powershell
python submissions/experiments/tools/verify_followup_release.py --manifest (Join-Path $assetDir $manifestName) --assets-dir $assetDir
```

该脚本检查清单内资产和成员的完整性，不执行模型或重现实验。清单自身及脚本也须按补档索引核对 SHA-256。

Decoder parity 包先按索引核对 ZIP 的 SHA-256，解压到新目录后在该目录运行 `python verify.py`。包内清单列出其余 62 个成员，清单自身由 ZIP 哈希覆盖。

正式结果对应 `7a5ec458` 的九个 F0 checkpoint。按[正式 gate](../results/cloud/formal/formal-gate-shareable-20261106-v1.json)中的条件、seed 和 checkpoint SHA 选择原始权重。云端权重包中的 13 份 `reconstructed/` 文件只有初始化参数，不含训练成果；需要复核正式成绩时使用 `original/`。

各包保留原始字节与脱敏发布件的不同 hash。checkpoint 字节保留，未通过反序列化来修改 metadata。文本中的机器路径与私有定位只在逐项记录转换后发布。旧源码快照的依赖记录用于解释历史运行，不能自动作为本仓库新运行环境的锁定声明。

## AOSS 备份

已有 288,583,680 字节云端原始权重包保存在私有 AOSS，AFS 原件也保留。2026-11-07 三次完整下载大小/SHA 一致。Release 用于组员查阅和下载，AOSS 用于备份和云内中转；两处副本不增加实验次数。不将对象存储读写成功解释为费用全免，不把私有桶或签名 URL 写入共享清单。详见[文件传输经验](../experience/file-transfer.md)。
