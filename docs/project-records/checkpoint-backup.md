# 正式检查点备份索引

**状态：云端归档并逐项校验；本地尚未下载或复算权重。** 平台尚未找到可用的正常下载入口，原始检查点继续留在云端。不要将权重、压缩包或大输出提交到 Git。

云端交接的归档包名称为 `formal-checkpoint-backup-7a5ec458-20261106-v1.tar`，大小为 88,606,720 字节，SHA-256 为 `76540687e2b5d3b4f8fa4f56c03dcca9142a0149927d7e02ce14bc4fbe2057a7`。云端报告逐项回读九个原始 checkpoint，哈希与正式 gate 和完成标记一致；归档包和 checkpoint 原始字节尚未在本机取得、复算或解包。包内各检查点相对归档名待交接，以下条件和 seed 是语义索引，不假定实际成员文件名。

正式代码 revision `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，训练步数 30,000；其余源码、配置和数据身份见[冻结记录](formal-freeze.md)。下表哈希来自已回传的[脱敏 gate 摘要](../../submissions/results/formal-gate-shareable-20261106-v1.json)，本机核对的是摘要字节和内容，不是 checkpoint 原件。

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

[机器可读备份索引](../../submissions/results/formal-checkpoint-backup-local-index-20261106-v1.json)记录云端大小、哈希与未本机下载状态。后续若正常下载通道可用，先核包大小和原包 SHA-256，再按条件及 seed 核对九个检查点的原始字节哈希，记录文件名和核验时间；解包前检查路径与链接，避免覆盖已有文件。此索引不包含本机绝对路径、凭据或私有云资源定位。
