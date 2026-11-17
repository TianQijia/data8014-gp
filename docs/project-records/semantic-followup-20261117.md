# Q1–Q5 后续实验索引（2026-11-17）

本轮已完成两种编码各60k的RTC State训练（配对seed102）、固定30k/60k端点的12次完整自由生成评估，以及寄存器12份checkpoint的语义干预/同输出格式重启诊断。没有替换seed或挑选最佳测试checkpoint。

- [完整实验、逐模型表和结论](../../submissions/experiments/results/local/semantic-followup-20261117/README.md)
- [结构化结果与四格计数](../../submissions/experiments/results/local/semantic-followup-20261117/summary.json)
- [寄存器独立重算验收](../../submissions/experiments/results/local/semantic-followup-20261117/register-independent-audit.json)
- [RTC独立重算验收](../../submissions/experiments/results/local/semantic-followup-20261117/rtc-independent-audit.json)
- [条件与八篇相关文献](intermediate-supervision-conditions-literature-20261117.md)

两个重要修正：后期字符串任务已有明确成功结果，早期负结果不能代表全部字符串实验；过去的6336对donor干预属于字符串，而本轮才为寄存器补了独立语义干预。

原始数据、checkpoint、协议、case清单和raw/repeat tokens保留在本工作树 `runs/semantic-followup-20261117/`，没有删除既有运行。13项针对性测试通过；寄存器27648个计分短段和RTC210816条预测均完成独立语义/格式重算。本轮未执行全仓库测试或远端CI，也未上传大型工件。

## 复现入口

GPU Python使用项目既有 `data8014-gp/pilot_46b/.venv/Scripts/python.exe`；新增安装了固定版本tqdm4.67.1，没有更换torch。CPU测试环境为`data8014-gp-registers/.venv/Scripts/python.exe`。

寄存器依次执行 `register_causal_followup.py prepare`、`run`、`audit_register_causal_followup.py`。`prepare`读取历史matched-op plan以验证模型/数据/源码身份；`run`必须使用打印的protocol SHA。复放已有冻结协议应使用该run内的`algorithm.py`快照，而不是改动后的脚本。已有输出目录拒绝覆盖。

RTC执行 `rtc_long_budget_followup.py` 后，用 `evaluate_rtc_long_budget.py`评估所有固定端点，再运行 `audit_rtc_long_budget.py`。本轮的种子仅102；将来扩展重复可固定103、104，使用新输出目录并完整保留两编码和两个端点，不能混称为本轮已完成结果。训练数据入口为已有 `narrow-direct-pair-20261112/data/train_broad.jsonl`，具体路径及全部命令在run的plan中。当前工具保存完整优化器和随机数状态，源码未改动历史训练器。

`render_semantic_followup.py`只从已通过审计的结果生成小型报告，不运行模型、不选择checkpoint。
