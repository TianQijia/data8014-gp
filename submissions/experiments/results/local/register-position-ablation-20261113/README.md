# 寄存器程序位置编码配置对照（2026-11-13）

本研究只比较 State 条件：新训练 learned absolute 三个模型，并复用[既有寄存器研究](../register-programs-20261113/README.md)的三个 segment-reset 2D 模型。2D 测试结果在本对照方案冻结前已知，因此这是**事后配置对照**，不是盲法或预注册的独立确认。数据、12,000 更新、batch、学习率、宽度、层数、精度与 seed 配对一致；absolute 有 823,552 参数，2D 有 848,128 参数，不能将差异解释为只由位置编码造成的容量匹配因果效应。

## 自然生成：完整 held-out

主指标为 6,144 个 held-out 样本的原始答案精确匹配（EM），差值为 2D 减 absolute：

| seed | absolute | 2D | 配对差（百分点） |
| --- | ---: | ---: | ---: |
| 42 | 80.70% | 96.03% | +15.33 |
| 43 | 85.90% | 99.22% | +13.31 |
| 44 | 98.71% | 87.43% | −11.28 |

三 seed 差值均值 +5.79、样本 SD 14.82、范围 −11.28 至 +15.33 个百分点，方向并不一致。预先定义的 5,696 例共同未暴露子集为次要分析：均值差 +6.02、样本 SD 15.40 个百分点。此处“未暴露”仅指枚举的标量函数未与训练期间 State 输出的中间函数相同，不排除共享规则或其他可复用结构。[完整比较](position-comparison.json) 包含各 split、函数宏平均、分层、证据哈希及逐 seed 差值。

![配对自然生成及固定前缀探针](ablation-overview.png)

## seed 44 的事后诊断

所有六个模型、已保存输出的配对长度×依赖深度及 opcode 分层、训练日志窗口和 trace/answer 分解见[诊断结果](diagnostics/saved-prediction-diagnostics.json)。held-out 长度 6 的 2,048 例中，seed 44 的 2D 有 1,849 例前四个状态正确，其中 637 例首次在第 5 个状态出错；absolute 相应为 1,994 例及 25 例。2D 的 637 个错误均只涉及第 5 条指令的目标寄存器（ADD 244、MUL 150、SUB 243），非目标寄存器正确。这些 637 例之前四个状态已经正确，因此不能全部归因于更早状态的自由生成误差。诊断按已知结果选题，属于探索性分析。

在预先固定的全部 2,048 个长度 6 样本上，给定前四个真实状态后生成第 5 个状态（含分隔符），2D 正确 1,325/2,048（64.70%），absolute 正确 2,023/2,048（98.78%）。给定五个真实状态后生成答案和 EOS，2D 正确 2,025/2,048（98.88%），absolute 正确 2,042/2,048（99.71%）。作为对照，两者在相同长度 6 样本上的**自然完整输出**答案 EM 分别为 1,455/2,048（71.04%）和 1,981/2,048（96.73%）。六个模型的已生成前缀重放均无不一致。[探针计划](diagnostics/gold-prefix-plan.json) 及 seed 44 的 [2D](diagnostics/probe-seed44-2d.json) / [absolute](diagnostics/probe-seed44-absolute.json) 汇总保存分母、输出与哈希；其余四个汇总同目录保存。真实前缀是受控的**输出前缀干预**；上述比例不是新的自然生成测试成绩，也不能证明内部状态使用或确定位置编码的根本机制。

一个事后挑选、仅用于说明的例子：[样本 01bc…72de](diagnostics/example-seed44-01bc.json) 从 `(6,2,1)` 开始；前四步后两模型均输出 `(6,3,4)`。第五步 `R0 = R2 − R1`（模 7）的真实值是 `4 − 3 = 1`；2D 输出 0，absolute 输出 1。最终真实答案为 5，2D 输出 4、absolute 输出 5。这是单例，不代表所有错误。

## 复核与范围

- 源码提交 `00fd6a8a4728b3209e003ce19953b7473f411d0b`，实验源指纹 `7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a`。见[冻结方案](frozen-protocol.json)、[配置](config-learned-absolute.json) 及[来源与转换清单](archive-sources.json)。
- 三个配对 seed 的 53 个共同初始模型张量逐位相同。新的 absolute seed 42 与历史校准模型的最终张量逐位相同，两个验证 split 的预测 token 序列一致；不同 checkpoint 绑定会使文件哈希不同。历史校准不是额外独立 seed。
- 运行环境为 RTX 5060、PyTorch 2.7.1+cu128、FP32，训练 batch 64、贪心完整前缀评估 batch 32。训练 GPU 可共享；快照是共享设备瞬时值，不是进程显存峰值。Torch peak allocated 和 reserved 分开报告，CPU RSS 和采样设备峰值未测。训练时间包含组批与 checkpoint I/O；评估耗时包含加载、初始化、生成和输出 I/O。
- 冻结探针原始汇总中的计时字段名偏宽：该区间从输入哈希和 panel 载入之后开始，涵盖模型载入及生成直到 CUDA 同步，**不含**输出文件写入与 GPU 后快照，也不是独立的纯推理计时。[执行补充记录](diagnostics/invocation-records.json) 是事后记录，并非当时保存的原始 stdout/stderr；另有[重建命令参考](diagnostics/reconstructed-command-reference.json)，不应视为原始命令日志。
- 归档中六个探针汇总仅为 Git 将 CRLF 转为 LF；[archive-sources.json](archive-sources.json) 分别记录原始和归档哈希。诊断、探针、重打分脚本均在 `tools/`；详细使用见各脚本 `--help`。文件校验和重打分不等于重新训练复现。

## 独立 Release 与再验证

[位置编码对照 Release](https://github.com/TianQijia/data8014-gp/releases/tag/register-position-ablation-20261113-v1) 只包含三个新模型的初始与最终 checkpoint、15 组评估预测/汇总、诊断及来源记录；不复制旧 2D 模型或数据。需先下载[先前寄存器研究 Release](https://github.com/TianQijia/data8014-gp/releases/tag/register-programs-20261113-v1)，两者均独立于 RTC 资产。[本 Release 索引](release-index.json) 与[逐文件 manifest](release-manifest.json) 固定各资产、原始/发布大小和 SHA-256。18 个训练/评估调用记录及一个探针补充记录的机器用户名根路径被脱敏；原始科学输出和 source snapshots 保持字节不变。

在提交 `00fd6a8a4728b3209e003ce19953b7473f411d0b` 的独立干净 checkout 下，先获取并验证先前 Release，再验证本 Release。PowerShell 示例：

```powershell
gh release download register-programs-20261113-v1 --repo TianQijia/data8014-gp --dir register-release-download
if ((Get-FileHash register-release-download/register-release-manifest.json -Algorithm SHA256).Hash.ToLower() -ne 'e7b9ec6d0eecf946050ce3771cac607b24ca6c1f824934fb947783a86bc7f329') { throw 'Prior manifest hash mismatch' }
if ((Get-FileHash register-release-download/verify-register-release.py -Algorithm SHA256).Hash.ToLower() -ne 'b2646a51f9a9cb5693b7b4ca836381ae9915f7e47692e57388f2900c9ef3a089') { throw 'Prior verifier hash mismatch' }
python register-release-download/verify-register-release.py --manifest register-release-download/register-release-manifest.json --assets-dir register-release-download --extract-to .
gh release download register-position-ablation-20261113-v1 --repo TianQijia/data8014-gp --dir ablation-release-download
if ((Get-FileHash ablation-release-download/ablation-release-manifest.json -Algorithm SHA256).Hash.ToLower() -ne 'b340792b09db23df8d728a4ac56ea7c17f68a5514acdf59c8d87db173bd2159f') { throw 'Ablation manifest hash mismatch' }
if ((Get-FileHash ablation-release-download/verify-ablation-release.py -Algorithm SHA256).Hash.ToLower() -ne 'a36eddc45942c75a538241ec79b65b5cced4bcc4e089ea1ec5eaabd7b313cd8c') { throw 'Ablation verifier hash mismatch' }
python ablation-release-download/verify-ablation-release.py --manifest ablation-release-download/ablation-release-manifest.json --assets-dir ablation-release-download --extract-to .
```

验证器检查资产、成员和 source snapshot 哈希及安全路径，拒绝覆盖已有不同字节。安装仓库依赖后，可用新文件名重判已保存的预测，不重新训练：

```powershell
python runs/register-position-ablation/20261113/tools/compare_positions.py --output runs/register-position-ablation/20261113/analysis/reproduced-position-comparison.json
```
