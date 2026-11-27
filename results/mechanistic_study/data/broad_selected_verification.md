# Broad 同法对照的独立验收

本对照的实际训练代码和技术门禁分别由 `frozen_additional_implementations.zip` 中以 SHA-256 命名的条目保存。验收器逐字节核对冻结条目、每个 checkpoint、训练源码快照和数据清单；工作树中为了格式整理而去除多余文件尾空行的可编辑副本不被当作训练原件。原始收据和 checkpoint 均不改写。

在仓库根目录、已取得已校验的收集目录和原始 F0 数据目录时：

```sh
python results/mechanistic_study/code/accept_broad_selected.py \
  --collected results/mechanistic_study/artifacts/collected \
  --original <原始F0数据目录> \
  --method markov \
  --output <新的验收结果JSON路径>
```

`--original` 所指目录应直接包含原始 `manifest.json`、`train_broad.jsonl`、`test_seen.jsonl` 和 `test_heldout.jsonl`。输出路径必须不存在。命令检查两份面板逐行 token 及替换干预、原面板和逆抽样概率权重、远端文件清单与收据、初始和最终 checkpoint、优化器与 RNG 状态。实际的 100 步 checkpoint 字节没有单独保留，因此其 preflight 收据和记录的哈希可核对，但不能重新哈希该中间 checkpoint。
