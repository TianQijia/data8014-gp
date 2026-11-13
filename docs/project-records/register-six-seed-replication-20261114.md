# 寄存器程序六新种子复验（2026-11-14）

状态：计划与控制器开发；尚未启动训练或测试。计划在结果出现前固定 seed 45–50，每个 seed 新训练 Direct、Filler、State，共 18 个模型；历史 42–44 为发现队列，seed 42 曾用于选定设置。不得按表现选种子或更改预算。机器可读计划为 [配置](../../configs/register-six-seed-replication-20261114.json)。

沿用历史 `segment_reset_2d`、12,000 步、batch 64、FP32 和贪心完整前缀评估 batch 32；数据 manifest SHA-256 为 `edee8916923a0f594b1fe2dfa4f94c34132490200ffdfe14939267c95aad7d49`，训练源码闭包指纹为 `7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a`，历史源码修订 `11d7ce87ffbfbe39eaec46be65f2006de099a8f1`。配置字节沿用 [历史配置](../../submissions/experiments/results/local/register-programs-20261113/research-segment_reset_2d-12000.json)，SHA-256 `453b5ed57056be9ecff1be1080e2ca020659eb0d0416cb9b8cc33900c3855aa2`。源码指纹覆盖全部 `src`、`scripts`、`configs` 中的 py/json/sh 及根目录 pyproject/lock；新控制器、训练配置副本、数据与运行目录必须在冻结源码目录之外。若从 Release 原始快照重建，仅称重建的源码快照，并记录历史修订与核验结果；不得伪称历史 Git checkout。

每个 seed 绑定一块 GPU、一个运行时配置，三条件串行；不同 seed 可以并行。计划环境 RTX 3090 与历史 RTX 5060 不同，结果解释须明确硬件和运行时差异。控制器记录 GPU 型号、驱动、PyTorch/CUDA、TF32、SDPA 设置、命令与启动前设备快照；运行时匹配失败即停止。设备快照不等于独占保证或峰值测量。保持训练器原有 FP32 执行，不引入 AMP、图捕获或缓存改动。初始 checkpoint 必须保留，验收时核对每个 seed 三条件的初始张量一致。

[控制器](../../submissions/experiments/tools/register_seed_replication.py)要求所有 worker 使用同一共享运行根目录。每个 worker 指定一个 seed 和 GPU UUID，先以 `--phase validation` 运行，18 个训练和全部 36 个 validation_seen / validation_atomic 生成评估完成后，才允许 `--phase test`，完成全部 54 个测试评估。测试阶段不允许根据结果调整设置；held-out 命令明确带授权开关。`STOP` 文件阻止新任务启动，不中断正在运行的任务。设备和任务使用锁，GPU 空闲检查是启动时快照，不能防止外部进程之后进入；启动后 POSIX worker 每两秒检查外部计算进程或未知遥测，暂停自身子进程并在空闲时恢复；轮询间隙不能排除短暂干扰，暂停时自身显存仍驻留，不终止其他进程。本机临时目录的 GPU 锁只约束采用相同锁约定的控制器。锁或意图在异常中断后可能保留，必须先核实实际进程和工件再人工处理，禁止自动重跑已完成或无法确认的任务。

训练失败仅可显式使用 `--resume-task seedN-condition` 原任务的 `final.pt`，训练器继续检查配置、源码、数据、设备绑定及 RNG/优化器状态。无 checkpoint 的失败不能自动重新启动。若 checkpoint 已到 12,000 步而验证摘要缺失，同源 `--resume` 只执行尚缺的训练器内部验证，不增加梯度步。评估失败保留原目录和记录，不自动覆盖。每次训练/评估的永久意图含完整命令、源码与配置哈希、环境和日志；训练器保留源码快照、初始/最终权重与优化器/RNG 状态。控制器完成标记校验文件哈希，但这不代替独立语义验收。

分析应分别报告发现队列 n=3、新复验队列 n=6、合并 n=9 的各 seed 结果、均值、样本 SD、范围，以及 State−Direct、State−Filler 的同 seed 配对差值；不得把校准 seed 42 当作独立确认数据。共同 5,696 ID 的历史 census 子集仅作描述性补充，需固定新队列分析计划和独立重判，不能静默复用硬编码旧 seed 的分析配置。完成后需核实 18 组 step 0/12,000 checkpoint、参数数目、完整源码快照闭包、90 个评估和预测，独立重算语义与指标、核对 manifest，并保存运行记录和哈希；文件完整性不等于训练复现。

启动前仍需核验目标环境、冻结源码及数据，独立验收工具和恢复路径，并在此记录实际命令、源码/控制器版本、时间、资源、状态与限制；完成后更新本记录。当前未执行科学训练或评估。

## 数据重建与验收工具

若使用确定性生成重建数据，先分别保存生成的 LF manifest 与已归档的历史 manifest 原始字节；确认两者 JSON 内容相同且全部六个 JSONL 与历史 manifest 中的 SHA-256 一致，再以已归档的原始 manifest 字节恢复固定 `edee...` 哈希并运行重建审计。将数据明确标记为“重建并逐文件哈希核验”，不称作已从 Release 下载的原始数据，也不补造历史审计。保留生成前后 manifest 的单独哈希和审计结果。

完成后，[只读同步工具](../../submissions/experiments/tools/sync_register_six_seed_replication.py)要求全部完成标记且无 worker 锁，传输前后核对远程清单，在本地逐文件核对 SHA-256；[独立验收器](../../submissions/experiments/tools/accept_register_six_seed_replication.py)核验 18 个初始与最终 checkpoint、各 seed 初始张量、冻结源码闭包与 90 项完整预测，再调用固定哈希的历史分析器逐例重判。checkpoint 必须来自可信来源：PyTorch 的加载涉及 pickle。历史队列使用 Git 中固定哈希的已发布精简摘要，并非本轮重新验收历史原始预测。保存每项生成命令、输入哈希和输出哈希。

[Python 出图脚本](../../submissions/experiments/tools/plot_register_six_seed_replication.py)只接受包含完整 81 行测试数据的已验收 JSON，输出可编辑 SVG、PDF、600 dpi PNG/TIFF、源 CSV、双语说明和 PDF 预览；结果存在后必须人工检查 PDF 预览与标签。图表是三个数据分割的配对模型表现，发现与复验分开标记，合并九 seed 对照仅描述均值和样本 SD。当前工具尚无真实结果的端到端运行记录，也未生成图表。
