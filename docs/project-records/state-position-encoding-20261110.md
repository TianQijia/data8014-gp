# State 位置编码对照（seed 101）

## 固定方案

用户于 2026-11-10 确认只比较 State 的三种位置编码，训练在 research10 进行，绘图沿用 Python。固定 seed **101**（持续批次事前分配的首个 seed），原 F0 数据、30,000 更新、batch 128、模型宽度 128、4 层、4 头、学习率、损失和两套测试不变。该试验是单 seed 探索性架构消融，不修改原 F0 条件比较，也不根据测试分数搜索 seed 或位置超参数。

1. **Learned absolute**：原始可学习绝对位置编码。复用持续批次已经完成、归档逐成员验收的 seed 101；同一 RTX 3090 软件环境。复用基线会明确标注，不声称本轮重新训练了它。
2. **RoPE + relative bias**：不加绝对位置 embedding；每层 Q/K 使用完整 head 维的 RoPE，预先固定 theta=100；每层、每头学习距离 0–127 的因果相对偏置，初始为零。theta=100 是针对短序列的设计选择，未做调优，效果须由本次测试判断。
3. **Segment-reset 2D**：token embedding 加“段内位置 embedding + 段编号 embedding”。仅从已经出现的 BOS、PROGRAM、TARGET 和 `|` 推导边界；边界 token 的段内位置为 0，后续字符从 1 开始。程序、输入及各状态段可沿局部坐标对齐；不读取真值长度、未来分隔符、答案起点或 loss 标签。

公共 token、attention、FFN、norm 和输出层保持同 seed 初始参数逐元素相等；新参数不改变公共层的随机初始化。参数量和实际训练吞吐单独报告，新增参数量不强行伪装成等量。主结果比较同一 checkpoint 的 test_seen/test_heldout EM 以及相对基线的百分点差异，不画 n=1 的误差条。

参考：[RoFormer](https://arxiv.org/abs/2104.09864)、[T5](https://arxiv.org/abs/1910.10683)。本实现是预先固定的组合方案，不宣称复现论文的完整模型或已证明最优。

## 执行与验收

- 独立运行根目录放在 research10 的私有 `/var/tmp`，避免继续占用紧张的 `/home`。冻结代码 checkout、数据 hash、配置、协议、运行环境与命令；权重、预测和大日志不入 Git。
- 只在连续七次确认无其他计算进程、低显存占用且空闲的 RTX 3090 上串行训练两个新方案；4 个空闲物理 CPU 核、nice 10、低 I/O 优先级。持续 seed 实验保持独立；发现同卡其他进程立即让出自己的任务，不操作他人进程或设备全局设置。
- 每模型完成训练与 train_broad/validation_seen/validation_broad 三套终点评估，应用原六项 seen 门槛（未达标仍测试并标注），再测试 test_seen/test_heldout。原始输出独立重判、完整覆盖检查、checkpoint/config/source/data/runtime 校验通过后才接收结果。
- 两方案顺序和预算固定，不由测试分数驱动。中断恢复同一方案、同一 seed；重复无进展失败或身份变化阻断。持久 `control/STOP` 禁止自动恢复。
- 图另存为 `submissions/figures/state-position-encoding/`，保存 Python 脚本、完整精度 CSV、SVG/PDF/PNG/TIFF 和中英文图注；既有 seed 敏感性论文图保持不变。

## 验证与结果

实现已加入可选模型配置；默认路径与冻结 F0 的 state dict、RNG 和 logits 逐位一致。RoPE 与 2D 方案分别为 798,976 和 829,696 个参数，原模型为 813,312。因果性、前缀坐标一致性、RoPE 数学性质、梯度、BF16 与 checkpoint 兼容性已覆盖。服务器实训结果待验收，训练完成前不填入模拟分数或预判哪个方案更好。

旧 posthoc-prefix 工具严格绑定 F0 推理源码，在本实验 checkout 会拒绝运行；原保护 hash 与验证器不变。要复现原诊断需继续使用冻结 F0 checkout，新位置编码实验使用独立验收工具。Windows 完整测试首次遇到 D 盘 repo 向 C 盘临时目录 hardlink 失败，后续将临时目录放在 D 盘重跑。


### 部署与已执行检查

- 实验代码提交 `d9f21d560cbfe7f10080b313c220ab800712de4e`，服务器 clean checkout 的 source SHA 为 `24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260`；固定协议 SHA 为 `0be99d7c7a4a020aebabc2ff47bab0e84e5182a9a8b665b5d98859698ebbd78e`。后续绘图及同步工具不修改该实训 checkout。
- 本机完整测试（同 D 盘临时目录）329 passed、6 skipped、3 subtests passed；归档一致性检查通过。research10 相同隔离环境专项测试 84 passed。
- 于北京时间 2026-11-10 01:23 启动 tmux `data8014-state-pe`，运行根目录 `/var/tmp/ysfeng-data8014-pe-20261110`。连续七次空闲检查后选择 GPU 5，CPU 亲和性为 40/58/61/62；首次训练采样无其他计算 PID。后续阶段会重新检查并可等待其他空闲卡，不共用占用卡。
- 原始基线 seed 101：test seen 99.70843782150206%，held-out 63.75626929012346%；checkpoint SHA `1765be2547b0997430dbef554d537a88aac70cbcaaea10f60afbe0b9c70220fb`。基线归档 SHA 与成员 SHA 已通过复核。训练 token 数固定应为 192,385,846，图数据额外核对所有模型相同。
- 新方案仍在训练时不产生最终图或声称改善；结果齐全后在独立图目录导出并执行视觉 QA。

- 已手动验证只读同步工具：成功同步并逐成员复核基线归档；新增同步器 11 项测试通过。实况目录为 `runs/state-position-encoding-20261110/`，私有本地备份为 `D:/tmp/data8014-pe-20261110`。首轮同步时 RoPE 已完成 6,200/30,000 更新，尚无新模型测试结果。
- 已将有限 PE 批次接入现有每 30 分钟后台跟进；仅在三编码结果/归档均验收后出图、检查 PNG/PDF、更新文档并报告一次结果。正常训练静默；交付状态记录于 PE 自身 monitor-state.json。此跟进不自动提交 Git，服务器训练不依赖 SSH。


### 2026-11-10 02:17：首个新编码结果

RoPE＋相对偏置已完成 30,000 更新、原六项 seen 资格及两套测试，私有归档的 145 个成员校验通过；本机再次从归档中的生成 token 独立重判两套测试，共 39,744 条，无标签差异，权重 EM 一致。

| 编码（State，seed 101） | Test seen EM | Held-out EM | 相对原始基线 held-out 差值 |
| --- | ---: | ---: | ---: |
| 原始绝对位置（复用） | 99.70843782150206% | 63.75626929012346% | 0 pp |
| RoPE＋相对偏置，theta=100 | 99.91560570987654% | 8.508150077160494% | -55.24811921296297 pp |

此单 seed 下，熟悉程序成绩仍高，未见组合表现大幅下降。保留负结果，不调整 seed、theta 或训练预算；不能由一个 seed 推断所有 RoPE 变体的效果。新模型训练 token 数 192,385,846，与基线相同；训练耗时 1,323.261 秒，为共享服务器描述性记录，不是严格吞吐基准。归档 SHA `8bae6f6b4baeb7b6f4f9ceb3499af825b4148d8ef20d33aca75d30787f7ce4d8`，checkpoint SHA `4c0d492c299494a685667b217f685d5a77be44153fa15728db61a1dba721f213`。

分段重置 2D 已开始训练；本次同步时为 3,350/30,000 更新。三编码最终图等待最后一个模型测试及归档验收，不用占位分数补齐。两个已完成结果已保存到 `submissions/experiments/results/research10/state-position-encoding-20261110/`。

### 2026-11-10 10:01 后：完整结果与图验收

分段重置 2D 已完成原定 30,000 更新及 192,385,846 个训练 token，原六项资格检查全部通过，测试 seen EM 为 **99.99437371399177%**，held-out EM 为 **99.85532407407408%**。相对复用绝对位置基线，held-out 增加 **36.09905478395061 pp**；RoPE＋偏置下降 **55.24811921296296 pp**。该明显改善仅来自固定 seed 101；编码参数量不同，不能宣称跨 seed 稳定提升或内部机制已被证明。

2D checkpoint SHA `742cbf38704072c63413fb2041d0803393d1717cfd958fefbe3354fa84d4f281`；归档 25,963,277 字节，151 个成员逐一校验通过，归档 SHA `c8b8808e28f1dd0575b71c227cdc7d143496c5ebd966839b600fd2715a65944e`。三份公开结果均为同步结果的逐字节副本。训练累计计时 1,099.437 秒，仅作共享服务器描述性记录。控制器正常完成后 tmux 会话退出；不是异常会话消失。GPU 忙碌期间保留 7,040 步 checkpoint 等待，未共用被占用 GPU，未改变实训 checkout 或协议。

[最终位置编码图、CSV 与中英文图注](../../submissions/figures/state-position-encoding/README.md)已生成。导出时发现坐标轴外自动刻度和低值标签挨横轴的问题，仅修正绘图脚本；PNG 与 Python/PyMuPDF 渲染的 PDF 分别检查，无裁剪/重叠，数值与 CSV 和源 JSON 一致。导出保留 SVG/PDF/600 dpi PNG/TIFF 和 provenance。

同时完成[三模型保存输出诊断](../../submissions/experiments/results/research10/argon-loop-20261110-shortcut-agreement-with-2d.json)及[独立图与图注](../../submissions/figures/argon-shortcut-agreement-with-2d-20261110/README.md)：119,232 条输出重判一致，2D 首状态内容正确率 99.96383101851851%，全部状态内容正确率 99.84085648148148%。首 C 删除规则的条件错误匹配率 19.0476%，但其分母仅占总权重 0.00075955，不能直接与原模型的条件错误比例作因果比较。原两模型快照、六 seed 图与 F0 结论未改。

监控期间一次 SSH/同步超时已记录在本地监控台账，随后只读同步恢复；没有重启或重复提交。该有限批次在图、诊断、文档及归档检查全部通过后结束跟进；不自动提交 Git，不恢复随机 seed stream。

最终复核：两个图包的 12 个 CSV/provenance/导出件跨工作目录逐字节复现；三组公开 JSON 与同步原件逐字节一致，PDF 数值与 CSV 一致，UTF-8 无替换字符。`verify_archive.py`（162 个 JSON）及 `git diff --check` 通过。新的离线上下文 SHA 为 `bb29794b388acb36c90119036ac8f55321b97bc619522708c255110821b6a172`，16 个来源，只保存未发送 API。
