# 固定 2D 编码的 Direct／Filler／State 配对实验

比较同一个训练 seed 内三种监督方式的最终答案表现。分段重置 2D 编码、模型宽度、训练数据、30,000 次更新、batch128、BF16、优化器配置及采样顺序固定。训练目标不同使每种方式的监督序列长度和 token 数不同，按原定义记录。独立训练重复为 seed102、103、104 三对。三个 State 已由[上一轮结果](../../submissions/experiments/results/research-loop/round-002/replication-results.json)核验，复用原模型与相同输入的评估。六个新 Direct／Filler 使用[已验证的缓存版](training-throughput-20261110.md)。缓存等价性的 GPU 证据来自短程基准，报告中标明复用与新训练的来源。

[冻结清单](../../configs/paired-2d-conditions-20261110.json)记录六个任务、训练快照、数据、三份 State 权重及来源指纹。固定三套评估为原 seen、原 held-out、上一轮冻结的新输入 held-out。分析保留全部配对分数和差值，按 seed 描述均值、样本标准差及范围。该比较适用于固定 2D 编码和指定任务分布。

## research10 队列

独立批次根目录为 `/var/tmp/ysfeng-data8014-2d-conditions-20261110`，清单 SHA256 为 `b8857bb392f37b25568e4f3bc30fb1623bdab28185da692aa04ae8e03b46f2f7`。服务器已逐文件校验快照与评估集。队列在独立 tmux 会话运行，允许六任务并行，每任务需要一张持续七次空闲的 GPU 和四个空闲物理核。每卡最多一个本批次进程，持有 GPU 和 CPU 协作锁，以 nice10、ionice7 执行。检测到外来 GPU 计算后让出自己的进程，失败或中断保留证据。控制器留有任务启动意图，已有批次状态阻止重复启动。

实际启动命令如下。

```bash
ssh research10 'tmux new-session -d -s data8014-2d-conditions "cd /var/tmp/ysfeng-data8014-2d-conditions-20261110 && exec sh control/start.sh"'
```

首次核对六个任务均在排队。当时八张 GPU 都有现有工作。后台跟进将在完成后下载并逐文件核对模型、原始预测和指标，再复算生成 token 的评分。原始工件保存在私有备份，仓库记录小型汇总、表和图。

## 结果与验收

北京时间 18:17，六个新任务的训练和三套评估均完成。轮询观测到 GPU 1、4、6 上有三个任务同时运行。新模型均按冻结配置完成 30,000 步。已核对每份 checkpoint、评估数据及原始输出的 SHA，复算 331,776 条新预测的生成 token、EOS 和评分，与服务器记录一致。三个 State 结果与上轮验收凭证绑定，全部九行进入比较。

| Seed | 新面板 Direct | 新面板 Filler | 新面板 State |
| ---: | ---: | ---: | ---: |
| 102 | 25.36% | 20.98% | 96.04% |
| 103 | 49.08% | 38.01% | 100.00% |
| 104 | 47.55% | 14.54% | 99.90% |

新面板上 State 对 Direct 的平均配对增益为 57.98 pp，样本 SD 为 11.02 pp，范围为 50.92–70.68 pp。State 对 Filler 的平均增益为 74.13 pp，样本 SD 为 11.71 pp，范围为 61.99–85.36 pp。原 held-out 的平均配对增益分别为 57.67 pp 和 74.00 pp。Filler 在两套 held-out 上的三个 seed 均低于 Direct，新面板的平均差值为 −16.15 pp。原 seen 上 Filler 在 seed102 高于 Direct，完整表保留该差异。

这组结果描述固定 2D 编码下的三个同 seed 比较。训练重复数为三，新面板沿用同一未见程序分布。State 来自此前冻结训练，Direct 和 Filler 由缓存版训练。本实验与 F0 的设定不同，分别报告。

[完整结果表](../../submissions/figures/paired-2d-conditions-20261110/results.md)及[源 JSON](../../submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json)含三套评估、全部差值和描述统计。[配对图 PDF](../../submissions/figures/paired-2d-conditions-20261110/paired_2d_conditions.pdf)附有 SVG、600 dpi PNG／TIFF、全精度 CSV、双语图注和导出 SHA。已用 Python 核对 PNG 和 PyMuPDF 渲染的 PDF，并验证 CSV、配对统计和分辨率。

## 首个 RC 中 C 的作用

用同一批九个模型在原 held-out 和新输入 held-out 上的 279,936 条已保存预测做离线分析。先按真实执行器的中间状态和删去首个 `RC` 中 C 后的最终答案确定三层，再从保存 token 重判预测。每个模型在两个面板上的分层贡献均加回已验收的原总体 EM。新面板的三层权重依次为 49.42%、11.27%、39.31%，原 held-out 为 50.34%、10.98%、38.67%。删指定 C 的 oracle 在新面板上仍能答对 60.69%，删全部 C 的 oracle 为 41.70%。两个操作在多 C 程序中对应不同的反事实。

新面板上，Direct 的正确权重有 81.44%–87.04% 来自前两层，Filler 为 80.08%–90.40%，State 为 60.69%–61.75%。「影响答案」层的 EM 分别为 Direct 9.22%–22.45%、Filler 3.55%–17.72%、State 93.46%–100.00%。Direct 在这层仍有正确答案。Direct 错误中等于删指定 C 答案的加权比例在 seed102／103／104 分别为 21.81%、51.79%、37.37%，删全部 C 的对应比例为 15.17%、34.92%、23.56%。因此，三个 seed 的成绩来源支持前两层占主导的判断，只有 seed103 的第一种删 C 匹配超过一半。输出匹配无法单独识别模型采用的内部步骤。

[分层表](../../submissions/figures/paired-2d-c-relevance-20261110/results.md)、[四面板图](../../submissions/figures/paired-2d-c-relevance-20261110/c_relevance.pdf)和[全精度汇总](../../submissions/experiments/results/research10/paired-2d-conditions-20261110/c-relevance.json)保留每个 seed 和条件的结果及错误分母。
