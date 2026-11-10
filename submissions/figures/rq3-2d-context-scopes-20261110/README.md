# RQ3 前缀替换范围与下一步错误

**范围图。** 左右两幅分别为 Seen 和留出模板。纵轴为反事实答案 (y') 的加权精确匹配率，线条区分 (t=1,2,3)，点为三个 seed 的等权平均。标记略作横向错开。四档范围分别替换末段、最近两段中间状态、全部已供给的中间状态、输入和全部已供给的中间状态。对于 (t=1)，前三档的前缀完全相同。对于 (t=2)，中间两档相同。完整同样本差值及每 seed 结果在源表中。

**错误图。** 上排比较只换末段时的下一步整串准确率和最终 (y') 命中率，分别按下一步运算 R／T／C 分组。下排只取最终落入「其他」的样本，将可解析下一段中的错误字符互斥分为仅命中原路径、仅复制替换字符、两者皆是、两者皆非。百分比先在每 seed 的对应组内按字符和原样本权重求率，再对有分母的 seed 等权平均。Seen 面板没有下一步为 C 的样本。

**English captions.** The scope figure shows weighted counterfactual answer exact match over four nested intermediate-state replacements and the final input-consistent prefix. Points are means over three seeds. Marker offsets are for legibility. The error figure compares next-state exact match and final counterfactual exact match by next operation under the last-state-only substitution. Its lower panels classify wrong characters among scorable next segments of outputs in the “other” category. Old-path and copied-input matches are split into disjoint categories, including their overlap. An absent group is labeled “No cases.”

用 `python submissions/figures/rq3-2d-context-scopes-20261110/plot_context_scopes.py` 从[验收结果](../../experiments/results/research10/rq3-2d-context-scopes-20261110/results.json)生成 PDF、SVG、600 dpi PNG 和 TIFF。剩余步数和操作交叉结果见[报告及数据表](../../experiments/results/research10/rq3-2d-context-scopes-20261110/report.md)。输出文件与来源 SHA 见 [provenance.json](provenance.json)。
