# 训练与自然评估复现

本轮固定四层、四头、宽度 128 的 segment-reset 2D Transformer，训练 batch 128、30,000 次更新，三种 seed 为 102、103、104。原 Broad 和 Narrow 对照权重保存在经过校验的旧研究归档中；新产生的 30 个模型权重、训练日志、自然预测和逐文件传输收据保存在本目录下的本机 `artifacts/`。完整实验方法、数据切分和结果解释以本轮报告为准。

## 固定源码与数据身份

[训练部署清单](data/training_deployment.json)记录训练计划、30 个任务的 seed、条件和数据哈希，以及每份源代码的 SHA-256。[自然评估与 MaskedAns 干预部署清单](data/evaluation_deployment.json)记录各计划和源码包的 SHA-256。数据生成方式和函数等价审计见 `data/audit.json`。原始数据、权重和逐例预测不纳入 Git，需从已校验本地备份取得。

[训练源码包](data/frozen_training_implementations.zip)、[评估源码包](data/frozen_evaluation_implementations.zip)和[审计与恢复源码包](data/frozen_audit_and_recovery_implementations.zip)均含 `mapping.json`。训练包从相对路径映射到内容哈希，另外两包先按队列或审计名称再映射相对路径。其余成员以内容哈希命名。训练和评估程序要求源码与原 checkpoint 守卫逐字节一致，Windows 的换行符转换会改变源码哈希。请在空目录还原并校验，不覆盖现有源码。以下示例恢复自然评估的一份源码快照。

```python
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

study = Path("results/core_three_questions")
destination = study / "artifacts/replay-natural"
destination.mkdir(parents=True, exist_ok=False)
with ZipFile(study / "data/frozen_evaluation_implementations.zip") as archive:
    mapping = json.loads(archive.read("mapping.json"))["natural-02"]
    for name, digest in mapping.items():
        content = archive.read(digest)
        assert hashlib.sha256(content).hexdigest() == digest
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
```

## 权重与自然预测验收

训练从保存的初始 checkpoint 开始。每个新任务在 200 步保存完整 checkpoint，使用真实验证样本检查坐标、损失、完整生成和 Q2/Q3 部分调用路径，通过后从该 checkpoint 继续。实际保留 `initial.pt`、`step-200.pt`、`last.pt` 及优化器、采样偏移与 RNG。训练前 200 步门禁的具体覆盖见各任务的 `preflight.json`。训练完成后，另在实际 200 步 checkpoint 上回归全部三级干预和逐步单算子路径，见[事后技术回归](data/post_training_200_regression.json)。该后续回归不会替代训练前门禁。

[训练验收](data/training_acceptance.json)核对了 30 个新模型的计划、checkpoint、源与数据哈希、200 步门禁和传输清单；[自然预测验收](data/new_natural_acceptance.json)另将 30 个模型的 seen 与 held-out 预测逐例按 token、执行器和评分规则重新计算。[训练首批一致性](data/training_parity.json)记录三 seed × Direct/Filler/State 的初始化、实际首批、loss 与一次 AdamW 更新的逐位比较。

从仓库根目录，在已备齐 `artifacts/` 和原始面板的情况下可执行以下验收。`ORIGINAL_DATA` 应指向原始 Broad 面板目录。

```sh
python results/core_three_questions/code/accept_training.py
python results/core_three_questions/code/accept_natural.py ORIGINAL_DATA
```

输出文件若已存在，验收入口拒绝覆盖；如需重新执行，先将既有结果保存在独立位置，使用新空目录或调整输出路径。

## 资源、恢复与边界

[环境说明](data/runtime_environments.json)记录 PyTorch、CUDA、GPU 与精度。训练器分别记录初始化、缓存、训练和 invocation 时间，以及进程内 PyTorch 显存分配峰值与保留峰值；CPU RSS 和整卡设备峰值未测。跨设备一致性采用同一 checkpoint 的固定样本逐 token 比较。

调度器使用 GPU/CPU 协作锁。出现未确认的其他计算进程时，原任务交出设备并保留文件。两个训练任务从原 200 步 checkpoint 在独立恢复台账继续，其中一个原空恢复队列经 operator STOP 退休后迁至另一台账。旧 STOP、checkpoint、日志和恢复收据保留。[资源与调度记录](data/resource_schedule_note.json)给出调度修正与证据范围；训练验收表记录模型与恢复队列映射。自然评估有三项因同类资源冲突恢复，其中两项直接复核已有完整结果，一项只补缺失的 held-out。

完整自然预测输出使用 `analysis_source_guard.py` 核对 checkpoint 及其实际加载的模型源码，再执行 `analysis_generate.py`；具体参数由备份中的队列计划记录。Q2/Q3 独立结果和对应审核以本轮实验统计及其独立运行记录为准。文件哈希检查验证的是这些文件的身份与传输完整性。
