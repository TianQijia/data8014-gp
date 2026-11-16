# 寄存器程序：六新种子复验（2026-11-14）

在固定架构、预算和数据下，新训练 seed 45–50 的 18 个模型，完成 Direct、Filler、State 的配对复验。新六 seed 的完整 held-out 原始答案精确匹配（EM）中，State 对 Direct 和 Filler 的同 seed 差值均为正。这个结果描述固定协议下的模型表现，不证明模型内部机制，也不能把差异完全归因于组合泛化。

## 新六 seed：完整 held-out

单位为百分比；`±` 为六个模型种子的样本标准差，范围为这六个种子的最小值至最大值。

| 条件或同 seed 配对差 | 均值 ± 样本 SD | 范围 |
| --- | ---: | ---: |
| Direct | 33.72 ± 6.88 | 24.95–41.60 |
| Filler | 25.91 ± 4.58 | 19.63–31.49 |
| State | 89.33 ± 6.27 | 80.32–98.32 |
| State − Direct | +55.61 ± 11.07 pp | +44.37–+72.87 pp |
| State − Filler | +63.41 ± 7.67 pp | +57.62–+78.69 pp |

| seed | Direct | Filler | State | State − Direct | State − Filler |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 45 | 24.95 | 28.06 | 89.40 | +64.45 pp | +61.34 pp |
| 46 | 37.78 | 31.49 | 93.34 | +55.57 pp | +61.85 pp |
| 47 | 41.60 | 27.78 | 89.50 | +47.90 pp | +61.72 pp |
| 48 | 36.57 | 27.46 | 85.07 | +48.50 pp | +57.62 pp |
| 49 | 35.95 | 21.06 | 80.32 | +44.37 pp | +59.26 pp |
| 50 | 25.46 | 19.63 | 98.32 | +72.87 pp | +78.69 pp |

新六 seed 的 held-out 长度平衡 function-macro EM 均值分别为 Direct 33.40%、Filler 25.92%、State 89.32%；同 seed State−Direct、State−Filler 均值分别为 +55.92、+63.40 pp。Function-macro 先在每个长度内对查询函数等权，再对长度等权；不是另一个独立训练样本。全部 split、逐 seed、原始 EM 与 function-macro 统计见 [图件结果表](../../../../figures/register-six-seed-replication-20261114/results.md)、[源数据 CSV](../../../../figures/register-six-seed-replication-20261114/source-data.csv) 和 [验收 JSON](accepted-results.json)。

| 新六 seed，原始答案 EM 均值 | Direct | Filler | State |
| --- | ---: | ---: | ---: |
| test_seen | 72.66% | 65.55% | 96.09% |
| test_atomic | 99.98% | 99.13% | 99.87% |

两个队列的 Direct 和 Filler seen 准确率均不完全，因此 held-out 差异也反映模型在参考任务上的有限能力。Atomic State−Direct 的新六 seed 均值为 −0.11 pp，保留负值；这不是所有 split 上 State 都胜出的结论。固定更新步数不等于各条件监督目标 token 数相同。

## 队列与解释范围

历史 seed 42–44 为[发现队列](../../local/register-programs-20261113/README.md)，其中 seed 42 曾用于配置选择；六个新 seed 在结果出现前固定，构成复验队列。旧三 seed held-out 原始 EM 均值为 Direct 29.22%、Filler 20.90%、State 94.23%；同 seed State−Direct、State−Filler 均值分别 +65.01、+73.33 pp。九 seed 合并仅为描述：Direct 32.22%、Filler 24.24%、State 90.96%，对应配对差均值 +58.74、+66.72 pp。合并不消除发现队列的选择背景。新六 seed 中 State held-out 范围 80.32%–98.32%，不应称为对 seed 不敏感。

复验使用 RTX 3090，历史研究使用 RTX 5060；训练均为 FP32、PyTorch 2.7.1+cu128 / CUDA 12.8，但硬件和驱动不同。固定预算下各条件目标 token 数不等；seen 与 held-out 的程序分布亦不同。准确率不能证明模型使用了内部状态，也不能辨别唯一因果机制。配对模型种子的 SD 和范围为描述性离散度，不是总体置信区间。

## 复验与核验

18 模型全部完成 12,000 次更新；每模型完成两项生成验证及其后三项测试，共 90 项评估、535,680 条逐例预测。严格验收核对初始与最终 checkpoint 的绑定和实际模型张量、848,128 参数、同 seed 三条件初始张量逐位一致、84 文件源码闭包、数据及计划/启动 pin、完成标记以及训练→验证→测试时间顺序。固定哈希的历史分析器针对数据、oracle、token、预测与摘要逐例重判。Function ID 依据已固定哈希的数据，并未在本轮重新枚举语义签名。原发现队列使用已发布精简摘要，未在此次验收中重新读取历史权重及预测。

第一条训练意图为 2026-11-13 18:53:36 UTC；最后一项验证成功记录为 19:33:06 UTC，首次测试意图为 19:33:16 UTC；最后一项测试成功记录为 19:46:21 UTC。上述顺序来自同机启动意图和结果记录，依赖该机时钟；不是性能基准。训练 loop 时间含周期 checkpoint I/O，最终调用的 validation、whole-process 时间与 torch peak allocated/reserved 单独记录；设备级峰值及 CPU RSS 未测。逐模型字段在验收 JSON `checkpoint_evidence[].run_audit` 中。验收在 CPU 上运行，Python 3.11.9、PyTorch 2.5.1+cu121；CUDA build 字符串不表示验收时使用 GPU。

[accepted-results.json](accepted-results.json) SHA-256 `37a8923e48a01fc6aaf4438d9f06da9c16cf3cef80a65364b860f471140bc6b4`。本轮数据由历史 Python 3.10 生成器重建，六个 JSONL 的行数及 SHA-256 与历史 manifest 一致，`--rebuild` 审计通过；保留生成的 LF manifest（SHA-256 `bd48bd0a88aec953bca9e24fc0dc42d2dc10f2cb3814df5cab54d870b82b2580`）及恢复的历史 manifest 原始字节（SHA-256 `edee8916923a0f594b1fe2dfa4f94c34132490200ffdfe14939267c95aad7d49`）。该数据为重建并逐文件核验，非本次从 Release 下载的原始数据。

## 工件和复核

[批次文件清单](artifact-manifest.json)列出 2,259 个相对路径文件、合计 1,321,370,484 字节及逐文件 SHA-256，范围为同步的 work 根目录，包括其中的 control 记录副本和 worker 工件，不代表外层 batch 的全部 control；数据集与源码 bundle 另存，不包含在该清单内。远端及本地均保留批次备份；**新批次尚未上传 Release**。清单中的传输 tar SHA-256 是本地传输校验记录，不是已发布 Release 资产。清单哈希核对不能替代重新运行训练。原发现队列另有其既有 Release，勿与本批次混淆。

启动使用冻结源码修订 `11d7ce87ffbfbe39eaec46be65f2006de099a8f1` 和源码指纹 `7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a`。环境变量 `$BASE`、`$GPU0`、`$GPU2`、`$GPU7` 代表原始记录中的实际部署路径及三块 GPU UUID；原始完整命令在私有批次 control 中。经路径脱敏的启动结构如下，并非本地可直接复制运行的命令：

```sh
tmux new-session -d -s data8014-register-six-seeds-20261114 \
  'env ROOT=$BASE/batch/work PYTHON=$BASE/venv312/bin/python SOURCE=$BASE/source-checkout DATA=$BASE/data-generated CONFIG=$BASE/training_config.json PLAN=$BASE/batch/plan.json CONTROLLER=$BASE/batch/control/register_seed_replication.py GPU0=$GPU0 GPU2=$GPU2 GPU7=$GPU7 /bin/sh $BASE/batch/control/launch_register_seed_replication.sh'
```

[项目记录](../../../../../docs/project-records/register-six-seed-replication-20261114.md)保留环境、数据、失败诊断与范围；[图件说明](../../../../figures/register-six-seed-replication-20261114/README.md)记录导出和视觉 QA 状态。修订图注后的最终 PNG 和 PDF 预览已通过人工视觉检查。
