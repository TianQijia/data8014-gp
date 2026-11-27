# 中间执行步骤与组合泛化实验

研究对象为 Narrow 的零晚位 C 修复、Broad 的位置对齐和 p-Narrow 的反事实状态替换。研究结果见[中文报告](mechanistic_report.md)，实验定义见[口径说明](protocol.md)。`data/` 保存逐模型统计、案例、面板及数值来源，`figures/` 保存图片和图注，`code/` 保存训练、评测与分析入口。本机 `artifacts/` 保留模型、逐例预测、训练日志、运行清单与逐文件校验收据。

## 复核输入与源码

原始数据清单的 SHA-256 为 `d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8`。[面板清单](data/panel_census.json)列出程序、行数、长度和 C 活性分层。[环境记录](data/runtime_environments.json)给出每台实训机器与本地单步探针的版本和设备。训练采用四层、四头、宽度 128、batch 128、30,000 次更新。

源码指纹按原始字节计算。Windows 检出时可能转换换行符；需要精确还原时，使用[冻结源码包](data/frozen_implementations.zip)。包内 `mapping.json` 按队列给出各文件相对路径和 SHA-256，其余成员按内容 SHA-256 命名。以下代码从仓库根目录恢复一份 Narrow 源码。

```python
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

study = Path("results/mechanistic_study")
destination = study / "artifacts" / "replay-narrow"
destination.mkdir(parents=True, exist_ok=False)
with ZipFile(study / "data" / "frozen_implementations.zip") as archive:
    for name, digest in json.loads(archive.read("mapping.json"))["narrow"].items():
        content = archive.read(digest)
        assert hashlib.sha256(content).hexdigest() == digest
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
```

Broad 同方法控制、额外 15 个模型的 seen 干预及补评使用[补充源码包](data/frozen_additional_implementations.zip)。格式与上面的源码包相同。将文件名和 `mapping.json` 的队列键换为需要的版本即可，例如 `broad-selected`。每次实际部署的计划、命令、数据和机器专有文件哈希保存在本机 `artifacts/deployment/` 对应的队列目录。

## 重算结果

- **Narrow。** `narrow.py train` 支持 `--stop-after 100` 与 `--resume`；`narrow_preflight.py` 检查掩码和解码；`narrow.py evaluate` 生成自然预测与反事实预测。统计和作图入口分别为[验收代码](code/accept_narrow.py)、[汇总代码](code/summarize_narrow.py)和[图 1 代码](code/plot_fig1.py)。
- **Broad。** 定长面板、自然评估、共享单步探针、图 2 和逐 seed 表格的命令见 [Broad 复现指南](spatial_reproduction.md)。
- **反事实与覆盖比例。** [匹配干预比较](code/diagnose_matched3a.py)、[逐 checkpoint 关联分析](code/diagnose_phase_aggregate.py)和[图 3 代码](code/diagnose_figure3.py)提供独立命令行入口。统计定义和分母见[诊断说明](data/diag_notes.md)。

### 图 3B registry 与敏感性复算

原始聚合使用的 SciPy 版本未记录，不能从当前机器推断。此次修订用 Python
3.12、NumPy 2.2.6 和 SciPy 1.15.3 计算敏感性行；保留原有 51 项 pooled
系数及 registry SHA-256。以下命令从已提交的模型汇总重算敏感性及表格，
不需要模型备份，也不是从逐例数据完整重现：

```sh
python results/mechanistic_study/code/diagnose_sensitivity.py --data results/mechanistic_study/data
python results/mechanistic_study/code/diagnose_tables.py --data results/mechanistic_study/data
```

完整重建需要私有备份与 `artifacts/` 部署和收集结果。`diagnose_registry.py`
从已提交 accepted ledger 和 `deployment/seen-historical/{research10,research20,research25}/plan.json`
验证并加入 36 个历史模型。其余 15 项须从 `seen-extra`、`seen-recovery-10`
及 `mix` 的部署计划、训练/评估备份和收集结果中定位；具体本地路径不公开。
以 [逐模型表](data/diag3b_models.csv) 为身份清单，选出 seed 不属于
102、103、104 的 15 行，按 checkpoint SHA-256 与计划和 receipt 匹配。
创建私有 `supplemental.json`，格式为 `{"models": [...]}`：每项复制表中
`cohort`, `dose`, `seed`, `checkpoint_sha256`, `training_sha256`,
`seen_prediction_sha256`, `heldout_prediction_sha256`，并设置 `primary: true`；
再填入对应的 `train_path`, `seen_prediction_path`, `heldout_prediction_path`,
`intervention_dir`。路径指向备份中真实文件和包含 `receipt.json`, `panel.jsonl`,
`predictions.jsonl` 的收集目录。不要提交这个含本地路径的文件。构建器会
核对 15 项和全部 51 项的公开哈希、训练与自然预测文件，以及干预 receipt
和文件；聚合器还检查逐例覆盖、模板与共同支持。实际使用的 `primary` 全部
为 true，不用于原三种子筛选。不传 `--supplemental` 时，构建器仍输出原有
36 项历史 registry；完整 51 项重建必须提供该参数。示例路径应按备份实际位置替换：

```sh
python results/mechanistic_study/code/diagnose_registry.py --corrected-backup BACKUP_CORRECTED --narrow-backup BACKUP_NARROW --artifacts results/mechanistic_study/artifacts --supplemental PRIVATE_SUPPLEMENTAL.json --output PRIVATE_REGISTRY.json
python results/mechanistic_study/code/diagnose_phase_aggregate.py --registry PRIVATE_REGISTRY.json --output PRIVATE_OUTPUT
```

原 registry 包含机器专有路径，所以重建的 JSON 字节及其 SHA-256 可能不同；
应比较每个 checkpoint、输入和干预哈希及统计结果，而非要求 registry 文件
哈希相等。备份不可用时不能声称完成完整重现。
