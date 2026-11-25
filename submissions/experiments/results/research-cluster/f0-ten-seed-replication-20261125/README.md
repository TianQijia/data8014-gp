# 字符串 F0 十新种子配对复验

Direct、Filler、State 各训练十个模型。每个种子内匹配运行环境，原 F0 的 30,000 步、绝对位置编码、数据和评测规则均沿用。两台 research 主机使用 RTX 3090，历史 H100 结果单列。30 个模型均通过原六项资格检查，60 个测试的 1,192,320 条预测已独立重判。[运行记录](../../../../../docs/project-records/f0-ten-seed-replication-20261125.md)

- [验收结果](accepted-results.json)保存逐种子成绩、配对统计、区间和测试工件哈希。
- [训练资格](seen-gate.json)保存测试开放前的验收。
- [终点绑定核验](final-binding-audit.json)记录两台主机的测试来源及最终备份清单核验。大文件、逐例输出和权重保存在私有备份。
- [逐种子结果表与图件](../../../../figures/f0-ten-seed-replication-20261125/results.md)包含绘图数据、图注和导出件。

从仓库根目录用冻结验收结果重新导出。输出目录须为新目录。

```sh
python submissions/experiments/tools/plot_f0_seed_replication.py --accepted submissions/experiments/results/research-cluster/f0-ten-seed-replication-20261125/accepted-results.json --output-dir runs/f0-ten-seed-figure
```
