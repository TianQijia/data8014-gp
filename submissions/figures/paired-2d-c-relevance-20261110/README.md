# 固定 2D 编码的 C 作用分层

图 a 和 b 报告原 held-out 与新输入 held-out 的加权最终答案精确匹配率，逐个显示 Direct、Filler、State 在 seed102、103、104 的结果。以程序第一个 `RC` 中的 C 为干预对象，R 及其余运算保持原序。

- **没起作用**。这个 C 执行前后的状态相同。判定看的是 C 的实际输入，通常已被前面的 R 改写。
- **被抹掉**。这个 C 改变了中间状态，但删掉它后最终答案相同。例如某些 `RCC` 输入上，剩下的 C 可以完成同样的修改。
- **影响答案**。删掉这个 C 后最终答案不同。

图 c 将新面板总体 EM 拆为各层贡献，条长等于「层权重占比 × 层内 EM」的百分点，三段相加为总体 EM。前两层的正确权重占比衡量多少分来自删除指定 C 仍保留答案的样本。它不能判断模型在这些样本上实际执行了什么。

图 d 仅看新面板「影响答案」层的 Direct 错误。分子是预测最终答案恰好等于删 C 后的真值的权重，分母是该层全部错误的权重，包括无法提取有效最终答案的输出。分别计算只删首个 `RC` 的 C 与删全部 C，保留剩余运算。虚线表示 50%。命中反事实答案与省略该运算的行为一致，也可能由其他错误产生。

**English caption.** Panels a and b show weighted final-answer exact match within each of three strata of the first `RC` C, for each condition and seed. The strata denote no immediate change, an immediate change with the same final answer after deletion, and a different final answer after deletion. Panel c decomposes fresh-panel overall exact match into the stratum weight fraction times the within-stratum exact match. Panel d shows how often Direct errors in the answer-relevant stratum match the answer from deleting the first `RC` C or all C operations. All answer-relevant errors, including invalid answers, enter the weighted denominator. The dashed line denotes 50%. The three seeds are the training replicates.

[完整结果表](results.md)报告两套面板的行数和权重、全部分层 EM 与贡献、Direct 错误的加权比例及原始计数。全精度结果在 [strata.csv](strata.csv) 和 [oracle_errors.csv](oracle_errors.csv)。使用冻结数据和已验收的预测备份可重新运行 `submissions/experiments/tools/analyze_2d_c_relevance.py`。随后执行 `python submissions/figures/paired-2d-c-relevance-20261110/plot_c_relevance.py` 生成表、PDF、SVG、600 dpi PNG 和 TIFF。来源及文件校验和见 [provenance.json](provenance.json)。
