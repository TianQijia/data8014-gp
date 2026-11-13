# 寄存器程序六新种子复验（2026-11-14）

状态：18 个模型和 90 项评估已完成并通过独立验收；修订图注后的最终图件已完成视觉检查。在结果出现前固定 seed 45–50，每个 seed 新训练 Direct、Filler、State，共 18 个模型；历史 42–44 为发现队列，seed 42 曾用于选定设置。不得按表现选种子或更改预算。机器可读计划为 [配置](../../configs/register-six-seed-replication-20261114.json)。

沿用历史 `segment_reset_2d`、12,000 步、batch 64、FP32 和贪心完整前缀评估 batch 32；数据 manifest SHA-256 为 `edee8916923a0f594b1fe2dfa4f94c34132490200ffdfe14939267c95aad7d49`，训练源码闭包指纹为 `7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a`，历史源码修订 `11d7ce87ffbfbe39eaec46be65f2006de099a8f1`。配置字节沿用 [历史配置](../../submissions/experiments/results/local/register-programs-20261113/research-segment_reset_2d-12000.json)，SHA-256 `453b5ed57056be9ecff1be1080e2ca020659eb0d0416cb9b8cc33900c3855aa2`。源码指纹覆盖全部 `src`、`scripts`、`configs` 中的 py/json/sh 及根目录 pyproject/lock；新控制器、训练配置副本、数据与运行目录必须在冻结源码目录之外。若从 Release 原始快照重建，仅称重建的源码快照，并记录历史修订与核验结果；不得伪称历史 Git checkout。

每个 seed 绑定一块 GPU、一个运行时配置，三条件串行；不同 seed 可以并行。计划环境 RTX 3090 与历史 RTX 5060 不同，结果解释须明确硬件和运行时差异。控制器记录 GPU 型号、驱动、PyTorch/CUDA、TF32、SDPA 设置、命令与启动前设备快照；运行时匹配失败即停止。设备快照不等于独占保证或峰值测量。保持训练器原有 FP32 执行，不引入 AMP、图捕获或缓存改动。初始 checkpoint 必须保留，验收时核对每个 seed 三条件的初始张量一致。

[控制器](../../submissions/experiments/tools/register_seed_replication.py)要求所有 worker 使用同一共享运行根目录。每个 worker 指定一个 seed 和 GPU UUID，先以 `--phase validation` 运行，18 个训练和全部 36 个 validation_seen / validation_atomic 生成评估完成后，才允许 `--phase test`，完成全部 54 个测试评估。测试阶段不允许根据结果调整设置；held-out 命令明确带授权开关。`STOP` 文件阻止新任务启动，不中断正在运行的任务。设备和任务使用锁，GPU 空闲检查是启动时快照，不能防止外部进程之后进入；启动后 POSIX worker 每两秒检查外部计算进程或未知遥测，暂停自身子进程并在空闲时恢复；轮询间隙不能排除短暂干扰，暂停时自身显存仍驻留，不终止其他进程。本机临时目录的 GPU 锁只约束采用相同锁约定的控制器。锁或意图在异常中断后可能保留，必须先核实实际进程和工件再人工处理，禁止自动重跑已完成或无法确认的任务。

训练失败仅可显式使用 `--resume-task seedN-condition` 原任务的 `final.pt`，训练器继续检查配置、源码、数据、设备绑定及 RNG/优化器状态。无 checkpoint 的失败不能自动重新启动。若 checkpoint 已到 12,000 步而验证摘要缺失，同源 `--resume` 只执行尚缺的训练器内部验证，不增加梯度步。评估失败保留原目录和记录，不自动覆盖。每次训练/评估的永久意图含完整命令、源码与配置哈希、环境和日志；训练器保留源码快照、初始/最终权重与优化器/RNG 状态。控制器完成标记校验文件哈希，但这不代替独立语义验收。

分析应分别报告发现队列 n=3、新复验队列 n=6、合并 n=9 的各 seed 结果、均值、样本 SD、范围，以及 State−Direct、State−Filler 的同 seed 配对差值；不得把校准 seed 42 当作独立确认数据。共同 5,696 ID 的历史 census 子集仅作描述性补充，需固定新队列分析计划和独立重判，不能静默复用硬编码旧 seed 的分析配置。完成后需核实 18 组 step 0/12,000 checkpoint、参数数目、完整源码快照闭包、90 个评估和预测，独立重算语义与指标、核对 manifest，并保存运行记录和哈希；文件完整性不等于训练复现。

完整工作目录已同步并独立验收，修订后的最终图件已通过人工视觉检查。

## 数据重建与验收工具

若使用确定性生成重建数据，先分别保存生成的 LF manifest 与已归档的历史 manifest 原始字节；确认两者 JSON 内容相同且全部六个 JSONL 与历史 manifest 中的 SHA-256 一致，再以已归档的原始 manifest 字节恢复固定 `edee...` 哈希并运行重建审计。将数据明确标记为“重建并逐文件哈希核验”，不称作已从 Release 下载的原始数据，也不补造历史审计。保留生成前后 manifest 的单独哈希和审计结果。

完成后，[只读同步工具](../../submissions/experiments/tools/sync_register_six_seed_replication.py)要求全部完成标记且无 worker 锁，传输前后核对远程清单，在本地逐文件核对 SHA-256；[独立验收器](../../submissions/experiments/tools/accept_register_six_seed_replication.py)核验 18 个初始与最终 checkpoint、各 seed 初始张量、冻结源码闭包与 90 项完整预测，再调用固定哈希的历史分析器逐例重判。checkpoint 必须来自可信来源：PyTorch 的加载涉及 pickle。历史队列使用 Git 中固定哈希的已发布精简摘要，并非本轮重新验收历史原始预测。保存每项生成命令、输入哈希和输出哈希。

[Python 出图脚本](../../submissions/experiments/tools/plot_register_six_seed_replication.py)只接受包含完整 81 行测试数据的已验收 JSON，输出可编辑 SVG、PDF、600 dpi PNG/TIFF、源 CSV、双语说明和 PDF 预览；结果存在后必须人工检查 PDF 预览与标签。图表是三个数据分割的配对模型表现，发现与复验分开标记，合并九 seed 对照仅描述均值和样本 SD。真实批次已完成端到端验收；修订后的最终 PNG 与 PDF 预览已通过人工视觉检查。

## 运行记录与中途观察

正式批次已在 research25 启动，使用会话 `data8014-register-six-seeds-20261114`；以 `$BASE` 表示远端外部批次根目录，冻结源码位于 `$BASE/source-checkout`，共享运行目录为 `$BASE/batch/work`。公开记录不展开机器特定的绝对路径；完整命令、启动记录及确切开始时间保存在已同步批次的 `control` 副本中。该源码 checkout 使用 Git 修订 `11d7ce87ffbfbe39eaec46be65f2006de099a8f1`，与本记录的源码闭包指纹一致。

三条固定 lane 分别为 GPU 0：45→48、GPU 2：46→49、GPU 7：47→50；每个 seed 三条件固定在同一块卡上串行。18 个模型及其验证、测试均已完成并通过独立验收。所有 18 次训练及 36 项生成验证完成前不启动测试。research20 在初始空闲预检后、正式启动前变为满载，因此该机器执行了 **0 次科学训练**；随后将相同源码、数据和运行时迁至 research25。

实际执行环境为 RTX 3090、驱动 580.126.20、Python 3.12.14、PyTorch 2.7.1+cu128、CUDA 12.8、NumPy 2.2.6、tqdm 4.67.1；历史发现队列使用 RTX 5060，需保留跨硬件差异。使用的官方 CPython 工件 SHA-256 为 `3297691ae34f75fed81ac424e040145fccb0bafe8e581cd5cadbddfa1c0766c0`。冻结 worker SHA-256 为 `43bab961eacc63b666fd232278d861c93f6409071181efdfcf3102847be98125`，计划为 `72a546fabcb10a4e0ca122e50111278e9198cc38f4fcc71ad14f6089cf271ef1`，训练配置为 `453b5ed57056be9ecff1be1080e2ca020659eb0d0416cb9b8cc33900c3855aa2`，[三 lane launcher](../../submissions/experiments/tools/launch_register_seed_replication.sh) 为 `d1571c3f43fc39597263da0b9b3152383f1099a78a2585c5b79e1f1700bee28a`。worker、计划和配置不因部署而改变；测试全部完成后 launcher 再核对 54 项完成标记。

数据由原始 Python 3.10 生成器确定性重建，六个 JSONL 的数量和 SHA-256 与历史 manifest 一致，并通过 `--rebuild` 审计。生成的 LF manifest SHA-256 为 `bd48bd0a88aec953bca9e24fc0dc42d2dc10f2cb3814df5cab54d870b82b2580`，与历史 manifest JSON 内容一致后，恢复了历史原始 manifest 字节，SHA-256 为 `edee8916923a0f594b1fe2dfa4f94c34132490200ffdfe14939267c95aad7d49`；LF 版本单独保留。research25 重复审计通过，本地短路径数据集亦核验为 `edee...`。这些是重建及逐字节核验的数据，不声称已下载原始 Release 数据，也不补造历史审计。

初始协议提交 `5d024` 已推送，已创建面向 main 的 [PR #31](https://github.com/TianQijia/data8014-gp/pull/31)，未自动合并。可用的 Anaconda Python 3.11 / PyTorch 2.5 / NumPy 1.26 环境中，完整测试报告 914 passed、20 skipped、3 subtests、2 failed；随后目标 pilot 诊断在短路径和范围限定的 `core.longpaths=true` 同时改变的条件下 1 passed，不能据此单独归因于任一条件；CUDA 无效设备用例仍未解决。新增相关 CPU 测试 11 项通过。这不是 README 所述 Python 3.12 / PyTorch 2.8 CPU 环境的完整套件验证。

用于本地 checkpoint 读取与验收的独立 CPU 环境为 Python 3.11 / PyTorch 2.5 / NumPy 2.2.6；绘图使用另一套 Anaconda 基础环境中的 Matplotlib 3.9.2 / PyMuPDF 1.27.2.3，以避免 NumPy ABI 冲突。以上为工具环境；中途观察不代表当时整批结果已完成或验收，最终状态见下。

## 最终训练与验收

18 个科学模型和 90 项完整评估已完成；独立验收覆盖 535,680 条逐例预测，并检查 18 组初始/最终 checkpoint、84 文件源码闭包、每 seed 三条件初始张量、原始配置和数据、启动 pin 与全局时序。[结果与复核范围](../../submissions/experiments/results/research-cluster/register-six-seed-replication-20261114/README.md)和 [机器可读验收 JSON](../../submissions/experiments/results/research-cluster/register-six-seed-replication-20261114/accepted-results.json)记录分队列、逐 seed、原始 EM 与 function-macro。结果 JSON SHA-256 `37a8923e48a01fc6aaf4438d9f06da9c16cf3cef80a65364b860f471140bc6b4`。

新六 seed 完整 held-out 原始 EM 均值±样本 SD：Direct 33.72%±6.88%、Filler 25.91%±4.58%、State 89.33%±6.27%；State−Direct 和 State−Filler 的同 seed 均值差分别 +55.61±11.07、+63.41±7.67 pp，两个对照的六个差值均为正。State 本身范围 80.32%–98.32%，不应称为对 seed 不敏感。新六 seed seen 均值 Direct 72.66%、Filler 65.55%、State 96.09%；两个队列 Direct/Filler seen 均不完全，加上固定更新并不等于监督 token 数相等，held-out 差异不能单独归因于组合泛化。历史发现队列 seed 42 曾用于配置选择，合并九 seed 仅作描述，且旧 RTX 5060 与新 RTX 3090 有硬件差异；准确率不能证明内部状态使用或唯一因果机制。

由同机启动记录核得第一条训练意图 2026-11-13 18:53:36 UTC，最后生成验证完成 19:33:06 UTC，首条测试意图 19:33:16 UTC，最后测试完成 19:46:21 UTC；时间顺序依赖运行主机时钟，不是性能基准。原始命令及 bootstrap 保留在私有批次 control；公共文件清单仅含相对路径、文件大小与哈希。同步的 work 根目录共 2,259 文件、1,321,370,484 字节，包括其 control 副本与 worker 工件，不代表外层 batch 全部 control；现有远端及本地备份，尚未上传新 Release。传输 tar 哈希仅证明该次传输记录，不是发布资产。初版已私有保存；修订图注后的最终 PNG 与 PyMuPDF PDF 预览已于 2026-11-13 19:59:49 UTC 记录人工视觉检查通过，无裁切或重叠。
