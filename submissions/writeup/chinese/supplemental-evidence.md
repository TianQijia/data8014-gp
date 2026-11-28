# 补充证据

## 寄存器未暴露函数的复验敏感性

旧 [函数曝光清单](../../experiments/results/local/register-programs-20261113/pretest-semantic-exposure.json)识别了 133 个留出查询函数中与训练期中间标量函数重合的 8 个，覆盖原 6,144 行中的 448 行。在六新 seed 的 18 份已验收预测上合用同一 5,696 行遮罩。逐文件 SHA 与 [工件清单](../../experiments/results/research-cluster/register-six-seed-replication-20261114/artifact-manifest.json)一致。用已有的 `register_formatting.parse_prediction` 检查格式和 EOS，用 `register_task.execute` 重算终答，并核对 110,592 条原预测的正确性标志。下表为过滤后的未加权正确数，每格分母为 5,696。

| Seed | Direct | Filler | State |
| ---: | ---: | ---: | ---: |
| 45 | 1,394 | 1,559 | 5,073 |
| 46 | 2,095 | 1,736 | 5,293 |
| 47 | 2,312 | 1,547 | 5,093 |
| 48 | 2,031 | 1,522 | 4,847 |
| 49 | 1,984 | 1,199 | 4,555 |
| 50 | 1,418 | 1,097 | 5,599 |
| EM（均值 ± 样本 SD，%） | 32.8710 ± 6.6424 | 25.3394 ± 4.2688 | 89.1269 ± 6.3046 |

## Q2 两条案例的来源

两例均来自历史 Narrow 2D State seed 102 的原留出面板。checkpoint SHA-256 为 `bc62caf01423dcff1b8a50147eeb66420df4ed3f0fcbfbb34597d6e10035d48a`，自然预测 SHA-256 为 `04e5ddbf20a7a1db136e3abd48ffa1e826f4905375e50222764a8a5ccefffc48`。案例字段随正文表列出。

| ID | 解读 | 已归档的探针文件 SHA-256 |
| --- | --- | --- |
| `test_heldout:f007:n8:0:RC` | 原提示首步错误，独立 R 正确，重置终答正确 | `c2c9dd287d02f3aaa1766c0f8a044c348a57be6d7925cc3fae033b57d86fe78d` |
| `test_heldout:f007:n10:0:RC` | 原提示首步正确，独立 C 与重置终答正确，原程序金前驱探针仍答错 | `73e6a6c3fc862fb14d7a47ec0dcc855f0d208930c597be61a42a4dfd014762c7` |

第二例亦见[原项目例表](../../../results/core_three_questions/data/examples.md)。历史 Narrow 的逐类频数及固定点分析来自组内已保存的 `636b3cf`、`8b2d5af` 两个本地归档提交。
