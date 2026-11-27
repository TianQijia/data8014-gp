# 交错停止符诊断复现

本诊断不训练模型，也不替换实验 1B 的主评估。冻结抽样和干预的完整定义见 [stop_diagnostic_protocol.md](stop_diagnostic_protocol.md)。小面板及其哈希清单保存在 `artifacts/stop-diagnostic/panel-v2/`；全量原预测、检查点和 collector 收据由主实验工件提供。输入路径必须指向同一原始数据清单，代码会验证 SHA-256、执行器、检查点、收据和逐例 token 评分。

在仓库根目录使用项目 Python 环境，将以下占位符替换为已核验文件的本地路径；输出目录须不存在。`SPLIT` 为 `seen` 或 `heldout`。

```sh
# 根据原始 seen/heldout 重新冻结抽样面板。
python results/mechanistic_study/code/narrow_stop_diagnostic.py freeze --seen ORIGINAL/test_seen.jsonl --heldout ORIGINAL/test_heldout.jsonl --output PANEL

# 对一个模型和一个 split 统计完整原预测，不进行新推理。
python results/mechanistic_study/code/narrow_stop_diagnostic.py census --job COLLECTED_JOB --data ORIGINAL/test_SPLIT.jsonl --split SPLIT --output CENSUS_OUTPUT

# 对同一检查点的固定小面板作本地自由与停止符控制配对。
python results/mechanistic_study/code/narrow_stop_diagnostic.py compare --job COLLECTED_JOB --panel PANEL/SPLIT.jsonl --split SPLIT --output PAIRED_OUTPUT --device cpu --threads 2 --batch-size 32

# 批量监听已收集的六模型，并保存设备选择的预检记录。
python results/mechanistic_study/code/narrow_stop_watch.py ORIGINAL

# 六个模型、两个 split 均完成并按 artifacts 中的目录布局保存后汇总。
python results/mechanistic_study/code/narrow_stop_aggregate.py --input STOP_DIAGNOSTIC_DIR --output SUMMARY_DIR
python results/mechanistic_study/code/narrow_stop_ceiling.py --data ORIGINAL --output CEILING_DIR
```

`compare` 使用 float32、完整前缀、无 KV 缓存的贪心解码；可在空闲 CUDA 设备上改用 `--device cuda` 并调整 batch。不同设备和批处理形状可能改变模型的极近 argmax，结果同时保存与历史自然 token 的逐例一致性，不能假定完全一致。小面板是按程序模板与输入长度分层、每层抽 1 条的设计加权描述；模型结果和样本 N 不应被解释为单个模型的无条件总体保证。

逐字符计数以真实状态的 n 个位置为分母，逐位置比较生成的前 n 个 token；缺失或非法位置计错，超长部分不增加字符分母，但整段精确匹配会失败。分段数、EOS 时点和完整格式另行记录。正确前缀条件要求前面各状态精确匹配且相应分隔符实际出现。

结果字段 `boundary_correct` 只表示出现 L−1 个分隔符并最终出现 EOS；它不要求各段的长度或字符正确。早／晚 EOS 按名义 token 位置分类，另列 `eos_before_final_segment` 和 `eos_after_final_segment` 以便区分段数异常。

批量监听器会为每个配对输出写入 `gpu_preflight.json`；汇总器要求该文件存在并记录其哈希。手工调用 `compare` 时，须在推理前独立记录实际设备选择和资源状况，并将该记录保存为同名文件，才能使用汇总器。
