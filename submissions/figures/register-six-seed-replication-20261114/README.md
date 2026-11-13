# 寄存器程序六新种子复验图

[论文图 PDF](register-replication.pdf)、[可编辑 SVG](register-replication.svg)、[600 dpi PNG](register-replication.png)、[600 dpi 无损 LZW TIFF](register-replication.tiff) 展示 held-out、seen、atomic 三个 split 的原始答案精确匹配；每条线连接同一模型 seed 的三个条件。新复验 seed 45–50 与发现 seed 42–44 分开展示。页脚首行报告新六 seed 的 held-out 配对差值均值和样本 SD；九 seed 合并仅为描述。seed 42 曾参与选择配置。

[双语图注](caption.txt) 和 [逐 seed 及分队列统计](results.md)补充实际 seen 均值、各条件监督 token 不等及解释边界。[源数据 CSV](source-data.csv)同时保存原始 EM 与长度平衡 function-macro EM；[完整结果与方法](../../experiments/results/research-cluster/register-six-seed-replication-20261114/README.md)和 [验收 JSON](../../experiments/results/research-cluster/register-six-seed-replication-20261114/accepted-results.json)给出数据、实验条件和独立重判范围。

[provenance.json](provenance.json)记录输入验收 JSON、绘图脚本与所有导出文件哈希，及 Python 3.11.9、NumPy 1.26.4、Matplotlib 3.9.2、PyMuPDF 1.27.2.3。最终 PNG 和 [PDF 预览](pdf-qa.png)于 2026-11-13 19:59:49 UTC 记录人工视觉检查通过，未见裁切或重叠。审查范围为可视布局，不是独立数据再分析；再生成会在来源记录中重新标记为待人工检查。

从验收 JSON 复画时指定一个**不存在**的输出目录，以免覆盖已验收图件；绘图环境需安装上述依赖：

```sh
python submissions/experiments/tools/plot_register_six_seed_replication.py \
  --accepted submissions/experiments/results/research-cluster/register-six-seed-replication-20261114/accepted-results.json \
  --output-dir "$NEW_FIGURE_DIR"
```

训练未形成逐卡独占性能基准；模型表现差异不能单独归因于组合泛化或内部状态使用。图件不含原始权重或完整预测；新批次尚未上传 Release。
