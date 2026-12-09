# 中文会议论文配图清单与数据溯源

本目录存放中文论文 [`../main.tex`](../main.tex) 使用的全部 6 幅统一配色矢量图及其生成脚本与中间源数据表。所有图表采用统一克制的学术配色，不含图内箭头强调框或装饰性组件。

## 图表清单

1. **`architecture.pdf`**（由 [`architecture.tex`](architecture.tex) 经 `xelatex` 编译）：
   - 复用仓库 4 层 Pre-LN 因果 Transformer 主干结构，左侧展示共同输入序列与一维/分段重置二维位置编码对比，右侧展示同随机种子配对的 `Direct`、`Filler`、`State` 与屏蔽状态读取对照 `MaskedAns`。
2. **`fig2-rq1-alignment.pdf`**（由 [`plot_results.py`](plot_results.py) 生成，导出数据见 `fig2-rq1-alignment.csv`）：
   - 面板 a：五种位置编码在未见 `RC` 上的准确率对比（源数据：`results/mechanistic_study/data/spatial_results.csv`）；
   - 面板 b：一维绝对编码（10 独立种子）与分段重置二维编码（3 配对种子）的跨种子稳定性（源数据：`f0-ten-seed-replication-20261125/accepted-results.json`、`paired-2d-conditions-20261110/paired-results.json`）；
   - 面板 c：分段重置 2D 在新输入未见测试集上按首个 `RC` 中 `C` 是否实际改变终答的三层拆解（源数据：`paired-2d-conditions-20261110/c-relevance.json`）。
3. **`fig3-rq1-boundaries.pdf`**（导出数据见 `fig3-rq1-boundaries.csv`）：
   - 面板 a：单状态监督位置对比（置于 `R` 后切开 `RC` vs. 置于 `C` 后 vs. `#` Filler，源数据：`rtc-length-placement-20261128/placement-results.json`）；
   - 面板 b：训练集中非首步 `C` 样本占比与未见组合准确率的过渡曲线（源数据：`fixed-moment-c-coverage-20261112/performance-final/seed-values.csv`）；
   - 面板 c：输入长度 $n=14\dots 19$ 外推边界（源数据：`rtc-length-placement-20261128/length-composition.json`）；
   - 面板 d：程序步数 $L=4,5,6$ 外推边界（源数据：`optional-string-controls-20261129/depth-results.json`）。
4. **`fig4-rq2-diagnosis.pdf`**（导出数据见 `fig4-rq2-diagnosis.csv`）：
   - 面板 a：同一组冻结权重在连续生成、单独测试单步 `C` 与外部逐步重置下的表现（源数据：`eval_baseline_natural_v2.csv`、`eval_new_natural.csv`、`eval_q2_models.csv`）；
   - 面板 b：两步未见程序 `RC`（每种子 576 题）的出错阶段分布（源数据见 [`../supplemental-evidence.md`](../supplemental-evidence.md)）。
5. **`fig5-rq3-faithfulness.pdf`**（导出数据见 `fig5-rq3-faithfulness.csv`）：
   - 面板 a：正常 `State`、屏蔽状态读取模型 `MaskedAns` 与 `Direct` 在分布内和未见组合上的轨迹及终答准确率；
   - 面板 b：公共正确前缀面板（未见组合 $N=1,067$，分布内 $N=1,816$）上修改中间状态后转向新答案的比例（源数据：`eval_q3_heldout.csv`、`eval_q3_seen.csv`）；
   - 面板 c–d：6,336 例整段替换中的历史替换步数范围、紧邻下一步操作（全局反转 `R` vs. 局部操作 `T/C`）分化及错误字符来源占比（源数据：`rq3-2d-context-scopes-20261110/results.json`）。
6. **`fig6-register-replication.pdf`**（导出数据见 `fig6-register-replication.csv`）：
   - 面板 a：模 7 寄存器程序 6 独立种子（Seeds 45–50）在单步、分布内与未见组合上的配对复现（源数据：`register-six-seed-replication-20261114/source-data.csv`）；
   - 面板 b：冻结寄存器权重在连续历史与独立单步 / 状态重启下的准确率对比（源数据：`register-matched-ops-20261117/rendered/per-seed.csv`、`semantic-followup-20261117/README.md`）；
   - 面板 c：修改下游读取寄存器 vs. 修改无关寄存器后的响应比例（源数据：`semantic-followup-20261117/summary.json`）。
