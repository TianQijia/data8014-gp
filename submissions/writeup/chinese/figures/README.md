# 定量图说明

在仓库根目录运行 `python submissions/writeup/chinese/figures/plot_results.py`，从仓库中现存验收文件再生成三张图的 PDF、SVG、PNG 和逐点 CSV。SVG 文本保持可编辑；图中线仅连接同一个训练 seed 在各条件或设置下的结果。图中的每个点代表一个训练模型在该面板下的指标，测试样本不是训练重复。

## q1-performance

a 为原 F0 配方十个新 seed 的原 held-out，b 为另一个 Broad 2D 队列的三个 seed 在新输入 held-out 的结果，c 为 b 的答案相关子集。b、c 的圆、方、三角分别表示 seed 102、103、104。三面板均为各自面板原权重下的最终答案 EM，c 按子集权重重新归一化，6,299 行/seed。a 与 b 使用不同队列和测试输入，跨面板差异不单独估计编码的因果效果。源数据来自 `accepted-results.json`、`paired-results.json` 和 `c-relevance.json`。

## q1-conditions

a 为同程序、6,000 更新的单段监督放置实验，3 个配对 seed，各 6,912 行，按留出集权重归一化。b 为固定各深度 C 总次数的 24 个训练模型，横轴是训练集晚位 C 行数占 8,192 行的比例，纵轴是原 held-out 的加权最终答案 EM。c 为同一 2D State 三个 checkpoint 对不同输入长度的 RC 测试，64 个字符串/长度，纵轴是逐行 EM；虚线标出训练长度上限。三个面板使用不同实验和不同评估集，不能将其纵轴解释为同一个比较。圆、方、三角分别为 seed 102、103、104。不同覆盖臂还有模板、操作频率等变化。

## q2-diagnosis

固定三个 Narrow State 权重，按 seed 在同一 held-out 程序面板上比较自然生成终答、对金前驱字符串单独执行目标 C、外部逐步重置的终答，15,552 行/seed，原权重 EM。单步 C 是中间目标，另外两列是终答；外部重置改变提示、位置与调度。各点和颜色标记为单个模型 seed；线条只帮助追踪同一权重。
