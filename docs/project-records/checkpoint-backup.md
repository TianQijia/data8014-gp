# 正式检查点备份索引

**状态：全部已发现权重的归档已下载至本机并逐项校验；原始检查点继续留在云端。**不要将权重、压缩包或大输出提交到 Git。

最初仅在云端验收的九格单独包为 `formal-checkpoint-backup-7a5ec458-20261106-v1.tar`，大小为 88,606,720 字节，SHA-256 为 `76540687e2b5d3b4f8fa4f56c03dcca9142a0149927d7e02ce14bc4fbe2057a7`。云端报告逐项回读九个原始 checkpoint，哈希与正式 gate 和完成标记一致。本机随后从下述全量包取得并核对了同一组检查点。旧单独包的下载状态保留在原索引中。[旧九格归档索引](../../submissions/experiments/results/cloud/checkpoints/formal-checkpoint-backup-local-index-20261106-v1.json)

## 全部已发现权重的云端归档

云端另建立包含 25 份按 SHA 去重的原始权重、13 份 CPU 零训练重建初始化权重和 3 份清单／核验元数据的归档，共 41 个成员；云端报告已逐项回读核验。归档大小 288,583,680 字节，SHA-256 `0648c009a0a90d3822211cafd9eaf276ecb06aa122b2733998febf108ce22264`。本机已校验归档大小和 SHA-256，检查成员安全性后解包，并对 41 个成员逐项重算哈希；38 份权重与云端清单一致，其中九个正式检查点与 gate 的哈希一致。未反序列化检查点。旧交接索引记录的本机核验时间为 `2026-11-07T00:08:24+08:00`，并注明哈希在本机独立复算，13 份 CPU 重建初始化缺少历史 step 0 快照校验。带这两项附注的旧索引 SHA-256 为 `571957706685af75e7cd1621b4c1199f2b36e58b7356deba0a6acaff43d1154f`。[本机逐项核验索引](../../submissions/experiments/results/cloud/checkpoints/local-verification.json)

重建初始化文件是使用 CPU 重新生成的结果，历史运行使用 GPU，历史原始参数哈希未验证；它们不是找到的原始 step 0 快照。原始权重和重建权重需分开标识。经临时 SSH 通道取得归档，严格核对云端主机公钥；原始文件和云端归档仍保留。接收过程初期出现连接兼容问题，云端实例曾退出；完成交接后云端确认临时规则已解绑、实例已停止，原白名单保持不变。

## 正式九格索引

正式代码 revision `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，训练步数 30,000。下表哈希来自脱敏 gate 摘要，全量包验收时已逐一与检查点原件核对。[冻结记录](formal-freeze.md)、[脱敏 gate 摘要](../../submissions/experiments/results/cloud/formal/formal-gate-shareable-20261106-v1.json)

| 条件 | seed | 字节数（云端） | 原始 checkpoint SHA-256（云端核验） |
| --- | ---: | ---: | --- |
| direct | 11 | 9,837,651 | `4b87aa78e4806d9d9f27fa3b483287a77c33a8a8f54c174acfb37239d4248788` |
| direct | 23 | 9,837,011 | `10a62efa4cae4b53bbe10b1e9507d486ec9eabadd8adc04789e6a53edf71d1cc` |
| direct | 37 | 9,837,139 | `4525aae0fe00c581237bdf7d9c26d87230080fb48352013b4e0fe7ec6964af87` |
| state | 11 | 9,837,651 | `bce73b90ba00c60621a036a180bed1aeb9260a0ac70c7a2510728b53c76df5b8` |
| state | 23 | 9,837,011 | `aff59eea866cb6c25e69db74751eb231df447ebb273edc4b4fed51f7f12a038d` |
| state | 37 | 9,837,139 | `f466ab3b149396812a9674074651ad941225f31c512c65b4a4ecf51fab18cd1c` |
| filler | 11 | 9,837,651 | `a641c184be0204025846022c22ad232b494d3788325a9260e331a726beab1d19` |
| filler | 23 | 9,837,011 | `84c3c3d3df16fe25e2382db631973a252bc6576e530764234b6e187fb468244b` |
| filler | 37 | 9,837,139 | `1349be59c8c6b0d83762e864f07d9c6f4558a513c4102ac56639fd488a0afdb1` |

组内下载使用 Release 的重新打包资产。核对资产清单中的大小和 SHA-256，再按条件及 seed 验证包内检查点的原始字节哈希。解包前检查成员路径与链接，避免覆盖已有文件。[下载资产与校验清单](../../submissions/experiments/assets/README.md)
