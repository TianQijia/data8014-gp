# 训练吞吐优化与等价验证

用户于2026-11-10要求定位训练慢的原因，在不改变训练结果的前提下提速，并保留后续可复用实现。本记录保存方案、问题处理、实测和限制，不修改当前 Argon 有限复验的冻结 checkout 或训练协议。

## 预定工作

1. 分开测量数据组批、前向/反向/优化器、日志/checkpoint 与等待资源时间，避免用 GPU 利用率推断唯一原因。
2. 优先消除每步重复的 Python 编码和逐行小张量 CPU→GPU 传输；预编码缓存必须保留原顺序、当前 minibatch 的最大长度、PAD、label、segment、连续内存布局和 token 计数。
3. 保留模型、loss 归约、AdamW、精度、batch、shuffle、RNG、裁剪、非有限检查、checkpoint 周期及恢复保护；不以 fused optimizer、不同 attention、TF32、torch.compile 或重排样本来换取未经验证的近似等价。
4. 测试全部三种 condition、变长/短末批次、全部三种位置编码及 dropout/RNG/恢复；对固定运行环境做逐张量严格相等检查。性能验证使用隔离、短预算技术基准，不作为第四个研究模型，不读取 fresh panel 或按测试成绩选方案。
5. research10 基准在独立临时目录、空闲资源和低优先级运行，不改正在训练的模型或他人进程；如资源不够则等待。明确报告同步墙钟、缓存初始化开销、额外显存、实测范围与未覆盖的保证。

## 初步代码证据

现 `formatting.collate` 每一步重新编码128行，并逐行创建三份目标 device 小张量再写入 batch：一个完整 minibatch 有384次小张量创建/传输及384次切片赋值。30,000步会重复处理同一8192条静态数据。该路径是具体待测候选瓶颈；还未将理论次数当实测耗时比例，也不降低checkpoint可靠性。

## 实施与结果

已实现 `src/data8014/batching.py` 的 `EncodedBatchCache`。完整8192条原训练数据只编码一次，整型矩阵驻留当前 device；每步只传索引并进行三次 gather。`train.py` 默认 `--batching cached`，保留 `--batching legacy` 作为参考，不改变任何模型浮点运算、优化器或训练设置。`batching.json` 和 checkpoint 的 `batching_backend` 记录实际后端及缓存字节。

问题与修复：原型先 gather 全宽、再裁切并调用 `.contiguous()`，单条短 batch 的 leading stride 仍可能保留全局宽度。改为**先裁切、再 index_select**，使单条末批次也与旧 `collate` 值、shape、dtype、stride、storage offset 完全一致。25项新 CPU 测试覆盖三条件、三种位置编码、dropout0.2、跨 epoch、重复索引、全部合成输入行、四种连续/恢复后端组合及改变训练数据后的拒绝保护；全部通过。

### research10 实测

在独立目录 `/var/tmp/ysfeng-data8014-throughput-20261110` 使用原 Python3.12.4 / PyTorch2.8.0+cu126 / CUDA12.6、RTX3090，四个空闲物理核、nice10、I/O7。专门等待七次持续空闲 GPU 观测并持有协作 GPU/CPU 锁；没有与其他计算进程共卡，监测竞争只让出自己。当前 Argon 研究批次的冻结源码和三个模型预算均未改。

基准使用原8192条训练数据、原 State/2D 的829,696参数配置、BF16、batch128、AdamW及原更新/日志/checkpoint规则，技术 seed88014。三个配对重复，交错 legacy/cached 顺序，每次仅跑原30,000步预算的前300步；另做两条第73步恢复到300步的技术验证（legacy→cached、cached→cached）。合计2400次技术优化器更新、零次 held-out/fresh 评估，非第四个研究模型或泛化复验。原研究 seed102/103/104 和模型额度不受影响。

| 重复 | legacy 300步训练计时 | cached 300步训练计时 | 成对提速 |
| --- | ---: | ---: | ---: |
| 1 | 11.334656 s | 5.841971 s | 1.940× |
| 2 | 16.375255 s | 7.290279 s | 2.246× |
| 3 | 15.741534 s | 8.472654 s | 1.858× |
| 各后端中位数 | **15.741534 s** | **7.290279 s** | **中位耗时之比2.159×** |

成对比值的中位数为1.940×，范围1.858–2.246×；不能将中位耗时之比与成对比值中位数混称。包含 Python/CUDA 启动的进程墙钟中位数另记于JSON/CSV，约21.01→11.21秒。缓存为17,694,720字节（16.875 MiB）；初始化开销包含在 trainer 计时中。此处不是CPU组批约47倍的单项加速，亦不是包含排队和自回归评估的全作业2.159倍承诺。

所有七组对照（含 legacy 自复现、cached 与两组恢复）均验证：最终 model、完整 AdamW moments/step、Python/NumPy/Torch/CUDA RNG、config/source/data、step/epoch/offset/tokens 逐位/逐项相等；所有记录的 answer/auxiliary/total loss 和 tokens 也完全相等。固定300步跨过64步epoch、10步日志及100步checkpoint边界。没有调低精度、减少检查、改变保存频率或偷减训练步数。该证据是指定环境和前缀上的严格验证，没有为此再完整重跑30,000步，也不保证跨硬件/运行时逐位复现。

工件：[原始小型摘要](../../submissions/experiments/results/research10/training-throughput-20261110/summary.json)、[完整精度CSV](../../submissions/experiments/results/research10/training-throughput-20261110/timings.csv)、[源码快照清单](../../submissions/experiments/results/research10/training-throughput-20261110/source-files.json)、[来源与预算](../../submissions/experiments/results/research10/training-throughput-20261110/provenance.json)。摘要 SHA `804fbb6fed6507abe6a1e333fc29e54c98c2fb8388111d1fc6b1cac5a6afee56`，服务器源码快照清单 SHA `f7f2eda85ff89b5644593cb0dc2592499a5e39e9f9574d39464c607f353eeae4`，训练 source SHA `bcfd6e167ef93ae868571d31973924e20cd6ddc659b0f43bb01042a5eca6d1b1`。本地私有备份在 `D:/tmp/data8014-throughput-20261110`；原技术 checkpoint/日志仍保留服务器，不提交权重到Git。

### 复用与检查

新代码上直接运行原命令即启用缓存：

```powershell
python scripts/train.py --config configs/state-segment_reset_2d-30000.json --data DATA/train_broad.jsonl --condition state --output NEW_RUN --device cuda
```

显式追加 `--batching legacy` 可用旧路径作对照；本版本中两后端可在同 source 的合法 checkpoint 上切换恢复，继续记录真实后端。旧 source SHA 的研究 checkpoint 仍必须用旧冻结 checkout 恢复，禁止改写来源校验来混用。本次没有替换正在运行的 Argon 三 seed 复验，也没有修改自动化的科学验收协议。

可复用的短程基准（会写私有技术 checkpoint，先明确分配空闲device）：

```powershell
python submissions/experiments/tools/benchmark_training_throughput.py --code CHECKOUT --data DATA/train_broad.jsonl --config CHECKOUT/configs/state-segment_reset_2d-30000.json --output NEW_PRIVATE_BENCHMARK --steps 300 --repeats 3 --device cuda
```

`run_throughput_benchmark.py --root PRIVATE_PREPARED_ROOT --resource-code FROZEN_RESOURCE_CHECKOUT` 提供Linux空闲卡/四核/锁/低优先级监督；只加载已pin资源函数，不启动旧seed daemon。实际已执行的 tmux 创建命令：

```bash
ssh research10 'tmux new-session -d -s data8014-throughput-benchmark "cd /var/tmp/ysfeng-data8014-throughput-20261110 && exec sh control/start-benchmark.sh"'
```

原训练/位置编码/pilot相关56项回归加新增25项等价测试通过。Windows上的一项旧 `git clone --local` 测试因D盘到C盘硬链接失败，保持源码不改，使用D盘独立测试目录重跑后通过；不把该文件系统限制归因于训练逻辑。交付前 `verify_archive.py` 通过（184份JSON、117份发布哈希，无错误），`git diff --check` 通过，当前实现及基准工具与GPU实际验证的24文件快照逐字节SHA一致。没有自动commit/push/merge，用户文档保持原样。


## 后续并行与流水线审查（2026-11-10）

用户追问独立训练能否并行，以及数据准备、传输与GPU计算能否重叠。本次检查现有缓存、训练循环、2D坐标生成和原子checkpoint实现；以下是代码审查结论与待验证方向，没有新增性能实测、启动训练或改变冻结批次。

### 并行的单位

- **多个独立实验分卡并行：优先方向。** 每个进程独立seed/RNG、输出目录、checkpoint、GPU及CPU资源锁，保持每模型batch128与原30,000更新。可减少整批实验的完成时间，不等于单模型每步变快。初始并发上限宜为2，资源不足自动退到1；CPU、磁盘与GPU准入分别检查，保留全局训练总额度与启动意图的原子预留。分卡仍需在同型号/运行时做串行对照，不能仅凭seed声称跨设备逐位一致。
- **一个模型多卡DDP：当前不优先。** 模型约83万参数，多卡通信可能抵消计算收益；分拆batch及梯度归约顺序可能改变浮点结果，不能归入当前严格等价优化。
- **一张卡上多个自有训练进程：需另测整批吞吐。** 低利用率不等于可用算力或无竞争，可能只是CPU等待；显存富余也不能保证速度。保留他人进程遥测与只让出自己，不开启全局MPS或更改设备设置。
- 当前Argon复验的控制器/台账按单任务冻结，尚未实现并发安全的全局预留；本次不启动第二控制器、不复制已启动seed。后续并发调度需新版本及恢复/互斥验证，不能靠多开tmux实现安全并发。

### 数据准备、传输与计算

当前路径是一次CPU编码→16.875MiB整数缓存上传GPU→每步上传128个int64索引（1KiB）→GPU gather→模型计算。已经消除了每步整批数据编码与384次逐行小张量传输。因此当前不优先增加DataLoader workers；多进程IPC和调度可能超过这份静态小数据的准备成本。

| 优先级 | 候选 | 严格保留事项与验证要求 |
| --- | --- | --- |
| 高 | 每epoch上传完整样本顺序，并预计算batch宽度/token计数 | 原CPU random.Random(seed+epoch).shuffle不变；8192个int64为64KiB，每64步一次上传替代每步1KiB；总字节基本不减，减少的是调用/同步次数。保留offset恢复、末批、切片后gather布局；收益待测。 |
| 中 | 缓存2D段编号与段内位置的整数结果 | 当前每次forward都重新cumsum/cummax。仅训练整数元数据可缓存，浮点embedding查找及相加次序不改；必须精确匹配PAD坐标、长度与恢复，推理仍依赖实际已生成前缀，不能使用gold未来信息。收益待测。 |
| 条件性 | 独立CUDA stream预取下一batch，双缓冲 | 当前只有小索引传输，event/stream管理本身可能更贵。须有时间线证明可隐藏等待；显式wait_event/生命周期管理，禁止缓冲提前覆盖或预取改变RNG/offset。 |
| 大数据时 | CPU workers预处理＋pinned内存＋non_blocking传输＋独立stream | 用于数据无法驻留GPU或有在线昂贵预处理时；固定样本顺序与worker随机源，CPU线程额度受控，预取深度从2起。当前数据规模不默认引入。 |
| 测量后再定 | 日志与checkpoint I/O重叠 | 当前每步loss有限性及梯度有限性检查有同步语义，日志转float亦等待GPU；不能删除安全检查来换数字。异步保存必须先得到同一步完整且不可变的模型/AdamW/RNG快照，写入异常传播并原子落盘，不能把活state_dict直接交给后台线程。 |

真正的copy/compute重叠通常需要pinned源内存、独立stream和正确依赖；单加non_blocking=True不代表已产生重叠。参考[PyTorch官方传输教程](https://docs.pytorch.org/tutorials/intermediate/pinmem_nonblock.html)及[性能指南](https://docs.pytorch.org/tutorials/recipes/recipes/tuning_guide)。文档为最新指南，本项目运行环境仍固定torch2.8，不因指南版本升级运行时。

下一次技术验证应先采集少量warmup后CPU/CUDA profiler时间线，定位H2D、gather、前后向、优化器、主机同步和保存开销；profiler用于归因，独立关闭profiler的配对计时用于速度报告。先测epoch索引预上传，再决定是否值得做stream预取。每项变更独立比较batch值/shape/stride、完整权重/AdamW/RNG、日志loss、跨epoch和断点恢复。torch.compile、fused optimizer、更换attention、增大batch或精度变更不作为已经证明等价的优化。尚未宣称这些候选有额外加速，已有2.159倍仅指上一节300步的实测中位耗时之比。
