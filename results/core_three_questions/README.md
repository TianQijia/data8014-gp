# 三个研究问题的 2D 实验

本目录保存实验配置、审计、代码、表格与论文图。运行数据和权重保存在未纳入 Git 的 `artifacts/`。

[实验报告](report.md)汇总三个问题的实测结果。[训练与来源复现](TRAINING_REPRODUCIBILITY.md)列出精确源码恢复、断点记录、自然预测核验和运行测量范围。

从本地已验证的原 Broad 数据生成三套新数据，输出目录必须不存在。原数据清单逐文件哈希会在生成前核验。

```powershell
.venv/Scripts/python.exe results/core_three_questions/code/data_panels.py --source ORIGINAL_DATA --output results/core_three_questions/artifacts/panels
```

[audit.md](data/audit.md) 和 [audit.json](data/audit.json) 给出模板、位置频数、精确函数别名、测试切分和分母。[baseline_registry.json](data/baseline_registry.json) 保留 15 份既有 checkpoint 的配置及哈希，实际文件路径保存在本地 `artifacts/baseline_registry.json`。

每次生成所用代码和源数据清单的 SHA-256 均保存在输出 manifest，数据文件内容可用同一源码和源数据重建。manifest 的生成时间会随运行而变化。历史模型的可核验环境资料和历史结果保留在原 checkpoint、结果文件或归档中，未被记录的逐进程峰值显存、RSS 和分阶段耗时按缺失处理。

本轮 Q2/Q3 推理、派生和绘图的逐字节代码保存在 [冻结分析源码包](data/frozen_analysis_implementations.zip)，索引及可编辑副本与实训原文件的差异见 [SHA 清单](data/analysis_implementation_manifest.json)。如需按本次运行的原始字节重建，可在仓库根目录运行以下代码，目标路径必须为空：

```python
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

study = Path("results/core_three_questions")
destination = study / "artifacts/replay-analysis"
destination.mkdir(parents=True, exist_ok=False)
with ZipFile(study / "data/frozen_analysis_implementations.zip") as archive:
    for name, digest in json.loads(archive.read("mapping.json")).items():
        content = archive.read(digest)
        assert hashlib.sha256(content).hexdigest() == digest
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
```

训练时实际使用的 `model_training.py` 可直接在当前工作树通过 `analysis_source_guard.py` 的哈希检查；如果换行转换造成不一致，将训练源码包恢复到独立源码根，再将 source guard 的 `--source-root`、`--model-code` 和 `--evaluation-root` 分别指向该恢复目录、其中的模型文件及含 `src/` 的评测源码根。不要更改 checkpoint 的来源记录。

错误案例选择脚本另见 [源码补充包](data/frozen_analysis_supplement.zip)，其索引和哈希也记录在上述 SHA 清单。所有样本案例仅展示实际预测，频率以完整统计表为准。
