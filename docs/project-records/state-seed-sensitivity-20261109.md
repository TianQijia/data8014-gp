# State 新增三种子的敏感性实验

## 执行前固定的设计

2026-11-09，用户授权在 research10 新增三个 State 模型并测试，要求提高资源利用效率且不干扰其他用户。批次标识为 `state-seeds-research10-20261109`，新增训练 seed 固定为 **41、53、67**；不根据结果增删、替换种子或延长单个模型。

- 只训练 State，三个模型从头初始化；每模型固定 30,000 更新。
- 使用原 F0 revision `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，源码指纹 `383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b`。
- 使用原 `configs/formal-30000-candidate.json`；模型、优化器、batch 128、BF16、辅助损失权重、数据顺序规则和训练预算均不改。seed 同时影响参数初始化和训练样本顺序，不能把本实验解释成只隔离初始化的效应。
- 历史数据 manifest SHA-256 为 `6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07`；Release 中私有路径脱敏后的发布 manifest 为 `d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8`，本批训练绑定后者，不冒充历史字节身份。train_broad SHA-256 为 `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`，七份数据文件哈希均与历史一致。从发布原始记录恢复，逐文件验收，不重新抽取测试集。
- 终点完成 train/shared-seen/broad-seen 评估，沿用 F0 六项 seen 门槛并逐 seed 报告；随后对同一终点 checkpoint 运行 test_seen / test_heldout。保留不达标模型，不据 test 补训或选模型；若不达标，其测试只能作为明确标注的探索性敏感性结果。
- 使用原预定加权最终答案 EM；保存逐行预测、checkpoint、训练/评估命令和数据/源码/配置/环境哈希。报告每个 seed、均值、样本标准差、极差及 seen/held-out 差距；三个新 seed 单独汇总，历史 State 11/23/37 另组展示，合并六个 seed 仅作描述。
- 原 F0 的三条件对照、配对 bootstrap 和 `heldout_advantage=false` 保持原义。新增 State 没有同 seed Direct/Filler 对照，不制造新的配对条件优势。

## 环境与资源安排

research10 配有 RTX 3090，原 F0 使用 H100；实际 Python/PyTorch/CUDA/驱动及运行策略必须随本批次记录。跨环境合并的波动同时含环境/批次差异，不是纯训练 seed 方差估计。

只选没有其他计算进程、连续观察空闲的一个 GPU，并用 UUID 绑定。启动前和运行期间检查 GPU 进程；发现其他任务进入同卡时停止本批次自己的进程并保留可恢复 checkpoint，不终止或调整其他用户任务，不更改设备全局配置。限制 CPU 线程和亲和性，使用低 CPU/I/O 优先级及独立输出目录。

效率安排先在独立合成输入上测短窗口：比较同一总工作量的一个进程顺序执行与两个独立进程并发。只在吞吐确有收益且资源余量足够时采用并发；不改变正式 batch、精度或训练算法。评估分阶段记录，短基准不用于挑 seed 或读取 held-out。

## 执行记录

- 已确认 SSH 可达；初次检查没有 Slurm 命令，其他用户 GPU 负载动态变化，不能把单次 util=0 或显存余量视为可用资源。
- 已通过显式 `git fetch origin 7a5ec458c3211fcfdaf96318d589ad34c0916c6d` 取回 F0 及其祖先对象；历史源码 Release 的 37 个指纹文件与 F0 对照一致。当前 main 多出诊断文件，因此不会用 main 的总体指纹冒充 F0。
- 当前处于环境、数据与资源预检；尚未启动新增模型训练。后续在此追加实际基准、启动、完成及测试结果。
- 已在研究账号下建立独立 Python 3.12.4 环境，安装 PyTorch 2.8.0+cu126、CUDA build 12.6、NumPy 2.2.6、tqdm 4.67.1；主机驱动 550.54.15。没有修改共享环境或其他用户任务。
- 发布 manifest 的父指针仍指历史未脱敏父 manifest。新的检查工具只在临时审计副本中将该指针改为发布父 manifest 的实际 SHA，调用原 F0 完整隔离/覆盖检查；原发布数据与 manifest 均不改写。报告分别保留历史、发布和临时审计副本身份，不能称为原历史审计重放。
- 新增结果验收工具通过 16 项定向测试；该工具及资源控制器均位于冻结 checkout 外，不改变 F0 源码指纹。
