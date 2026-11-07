# 归档核验工具

`verify_archive.py` 只使用 Python 标准库，检查已经发布的小型记录，不导入 PyTorch、不加载 checkpoint、不训练、不访问网络，也不改写输入。

从仓库根目录运行：

```text
python submissions/experiments/tools/verify_archive.py
```

检查包括 JSON 语法和重复字段、local/cloud 来源清单中的发布件大小与 SHA-256、相对 Markdown 链接、本地 27-run 矩阵和汇总、F0 配对差值/三 seed 均值/README 表格、gate 与权重清单身份、Posthoc 面板计数、下载清单字段、窄范围凭据/本机路径扫描，以及源目录中不得包含权重或 ZIP/TAR 等大资产。发现问题返回退出码 1；全部通过返回 0。来源清单里的原件 hash 不用于替代脱敏发布件 hash。

下载并解包资产不是默认检查的一部分。若已经按 [资产清单](../assets/manifest.json)下载所有 Release 文件，可另验大小和 SHA-256：

```text
python submissions/experiments/tools/verify_archive.py --asset-dir downloaded-assets
```

`downloaded-assets` 可以是仓库外的下载目录；不要把大资产提交到 Git。`--root` 可以指定另一份 `submissions/experiments` 副本。

输出的 `remote_availability_checked=false` 表示没有请求 GitHub；`--asset-dir` 只证明本机文件与清单一致，不能验收远端权限或当前下载可用性。工具也不从原始预测重新计算加权 EM 或 bootstrap，不检查所有文字推断，更不能代替训练复现。历史原始记录的逐行核对范围见[本地结果](../results/local/README.md)，其他科学限制见[云端结果](../results/cloud/README.md)。
