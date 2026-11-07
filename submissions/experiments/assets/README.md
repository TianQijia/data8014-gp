# 权重、原始记录与源码下载

组内统一下载入口：[experiments-20261107 Release](https://github.com/TianQijia/data8014-gp/releases/tag/experiments-20261107)。仓库为私有，协作者登录自己的 GitHub 账号后访问；不需要 AOSS 密钥。实际发布状态、大小和 SHA-256 见 [manifest.json](manifest.json)。

| 资产 | 内容 | 运行来源 |
| --- | --- | --- |
| [云端权重](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/cloud-weights-20261106.zip) | 25 份原始训练权重、13 份独立标识的重建初始化和对应清单 | 云端训练；初始化在 CPU 重建 |
| [旧本地 pilot](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/legacy-local-pilot-20261023.zip) | 27 个 run 的 checkpoint、主预测、干预、日志、配置和旧源码 | 本地 |
| [实验源码](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/experiment-sources-20261107.zip) | 按代码版本分开的历史源码快照和归档/显存检查源码 | 本地与云端，分别标识 |
| [云端原始记录](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/cloud-scientific-records-20261107.zip) | 570 份数据、运行记录和评估输出；含 F0 18 份逐样本预测及 Posthoc B 24 个单元记录 | 云端 |

## 校验与选择

下载后先核对 ZIP 的 SHA-256，再解包检查包内文件清单。Windows 可用 `Get-FileHash -Algorithm SHA256 <downloaded-file>`，Linux 可用 `sha256sum <downloaded-file>`；与本目录清单中的完整值逐字符比较。ZIP CRC 检查和模型加载不是同一回事。

正式结果对应 `7a5ec458` 的九个 F0 checkpoint。按[正式 gate](../results/cloud/formal/formal-gate-shareable-20261106-v1.json)中的条件、seed 和 checkpoint SHA 选择原始权重。云端权重包中的 13 份 `reconstructed/` 文件只有初始化参数，不含训练成果；需要复核正式成绩时使用 `original/`。

各包保留原始字节与脱敏发布件的不同 hash。checkpoint 字节保留，未通过反序列化来修改 metadata。文本中的机器路径与私有定位只在逐项记录转换后发布。旧源码快照的依赖记录用于解释历史运行，不能自动作为本仓库新运行环境的锁定声明。

## AOSS 备份

已有 288,583,680 字节云端原始权重包保存在私有 AOSS，AFS 原件也保留。2026-11-07 三次完整下载大小/SHA 一致。Release 用于组员查阅和下载，AOSS 用于备份和云内中转；两处副本不增加实验次数。不将对象存储读写成功解释为费用全免，不把私有桶或签名 URL 写入共享清单。详见[文件传输经验](../experience/file-transfer.md)。
