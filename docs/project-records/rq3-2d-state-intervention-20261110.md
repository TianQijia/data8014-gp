# RQ3 2D State 等长状态干预

使用已验收的 segment-reset 2D State checkpoint，seed102、103、104。每条样本保留原始输入和程序，提供执行器的前 `t−1` 段和第 `t` 段，在其后自由生成。对照使用原状态。干预只把第 `t` 段替换为同模板、同长度另一输入的第 `t` 段。替换不能触及字符段以外的 token。将剩余程序作用于替换状态得反事实答案 `y′`，原答案为 `y`。两者相等的候选在面板生成时排除。最终答案按原 State 评分约定处理，无法提取有效答案归入「其他」。

面板采用原 seen 和已冻结的新输入 held-out。按模板组、程序模板、输入长度和 `t∈{1,…,L−1}` 分格，以 SHA 排序选 4 个可区分样本。用同一确定性规则选 donor。面板共 6,336 个干预对，所有 seed 共用。分组内使用原权重，三 seed 均值按 seed 等权。由于 `t` 增大时较短程序退出样本集，跨 `t` 的差异同时含程序组成变化。

每份模型的 6,336 对原始与替换前缀均独立重算段编号和段内位置，两个坐标数组完全一致。冻结 Decoder 每次收到完整 token 前缀，在前向中用当前 token 计算坐标，没有 KV cache 入口。继续生成后续状态及 EOS，生成预算只取程序长度、字符长度和剩余上下文。每列一致率的分母为包含该字符位置的样本权重。缺失、非等长或非法的下一段计未匹配。重点分析新旧预期字符不同的列，并另取其中 C 实际改写替换字符的列，与直接复制替换字符的结果对照。

[冻结清单](../../configs/rq3-2d-state-intervention-20261110.json)绑定面板、checkpoint、源码和数据哈希。面板生成、推理、调度及重判入口分别见 `run_2d_state_intervention.py`、`supervise_2d_state_intervention.py` 和 `summarize_2d_state_intervention.py`，均位于 `submissions/experiments/tools/`。原始面板与预测备份保留在私有运行目录。

research10 使用空闲 GPU 6 和 7，四物理核、GPU／CPU 协作锁及低优先级。实际提交命令如下。

```bash
for seed in 102 103 104; do
  ssh research10 "tmux new-session -d -s data8014-rq3-2d-$seed 'cd /var/tmp/ysfeng-data8014-rq3-2d-20261110 && exec sh control/start.sh $seed'"
done
```

三个 seed 均完成，checkpoint 和续写哈希通过，复算 38,016 条续写。原状态对照在六个主分组的平均原答案率为 98.86%–99.96%。干预后输出原答案很少，输出反事实答案为 72.15%–86.60%，错误和无效输出归入其他。在留出模板中替换首个 `RC` 的 R 输出时，每 seed 共 972 个对，其中 496 个新输入上的 C 会改写字符。区分列匹配新预期为 99.55%–99.83%；在 C 改写且新旧预期不同的列上，新预期匹配为 99.10%–100.00%，直接复制为 0.00%–0.26%。这表明在受控前缀下，下一步行为跟随替换状态并执行 C。该条件性干预不能单独证明自由生成时的每条中间轨迹都忠实。

[分组与逐 seed 结果](../../submissions/experiments/results/research10/rq3-2d-state-intervention-20261110/report.md) · [逐列 CSV](../../submissions/experiments/results/research10/rq3-2d-state-intervention-20261110/next_columns.csv) · [完整结果及验收凭证](../../submissions/experiments/results/research10/rq3-2d-state-intervention-20261110/results.json)。

## 一致前缀和扩大替换范围

保持同一批 6,336 个原样本、donor、程序和 seed。通过原数据中已冻结的 donor ID 取回 donor 输入与真实状态，逐条复核输入长度、程序、split、原替换段和反事实后缀。四种范围依次为仅换末段、换最近两段中间状态、换全部已供给的中间状态、同时换输入和全部已供给的中间状态。最近两段只计中间状态，因而 (t=1) 前三档相同，(t=2) 中间两档相同。相同 token 前缀复用一次结果。

[扩展清单](../../configs/rq3-2d-context-scopes-20261110.json)保留旧面板 SHA、新面板 SHA、checkpoint 与执行工具身份。每 seed 校验 25,344 个前缀的长度和两轴坐标，并新增 11,808 个不同前缀的完整前向续写。复核 35,424 条新续写及 19,008 条已验收的末段干预续写。没有参数更新。research10 在独立根目录 `/var/tmp/ysfeng-data8014-rq3-context-20261110` 使用空闲 GPU 1、6、7 和协作锁。沿用原 supervisor，按其约定文件名部署新 worker，实际提交命令如下。

```bash
for seed in 102 103 104; do
  ssh research10 "tmux new-session -d -s data8014-rq3-context-$seed 'cd /var/tmp/ysfeng-data8014-rq3-context-20261110 && exec sh control/start.sh $seed'"
done
```

一致前缀的 (y') 命中率 Seen 为 99.95%，留出为 98.90%。(t=1) 保留原输入时，三个等价范围的命中率分别为 72.57% 和 78.96%，只改输入后升到 99.92% 和 98.93%。(t=2,3) 保留原输入、扩至最近两段即可恢复到 98.79%–99.69%。留出 (t=3) 最近两段为 99.12%，全部中间状态为 98.98%，一致前缀为 98.80%，保留这两次小幅下降。上下文依赖随替换位置变化。给定相同 (s_t') 改动更早前缀可以改变输出，故在此干预下仅凭上一状态不足以预测模型行为。该结果不定位内部读写路径。

只换末段时，Seen 的下一步整串 EM 为 72.58%，最终 (y') 为 72.54%；留出分别为 81.04% 和 80.79%。对最终「其他」直接做交叉统计，Seen 的 99.58%、留出的 97.54% 在下一步已整串出错。下一步为 R 时的整串 EM 为 45.73%／41.74%，T 为 99.44%／98.38%，留出 C 为 97.60%。按 seed 平均，R 子组贡献「其他」权重的 93.25%／78.48%。剩余一步的下一步即最终答案，二者相等由定义决定。

可解析下一段中，对「其他」样本的错误字符划为仅命中原路径、仅复制替换字符、同时命中、均不命中。留出总体分别为 53.82%、10.95%、12.57%、22.66%，Seen 为 54.17%、10.31%、10.88%、24.64%。匹配类别描述字符行为，不能把相同字符唯一归因为注意力读回或跳过运算。无效下一段在「其他」中为零，分母和重合项均保留。

[完整表](../../submissions/experiments/results/research10/rq3-2d-context-scopes-20261110/report.md)含操作和剩余步数分组。[范围图](../../submissions/figures/rq3-2d-context-scopes-20261110/scope_response.pdf)与[错误图](../../submissions/figures/rq3-2d-context-scopes-20261110/next_step_errors.pdf)附 SVG、600 dpi PNG／TIFF、双语图注和来源 SHA。
