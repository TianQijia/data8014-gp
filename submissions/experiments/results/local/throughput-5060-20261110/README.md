# RTX 5060 缓存组批验收（2026-11-10）

这是本地有界技术测试，不是新的科学训练种子或 30,000 步复现。两份代码均使用同一个 `train_broad.jsonl` 字节、seed 88014、4 线程、batch 128、BF16，以及 4 层宽 128 的 State `segment_reset_2d` 模型（829,696 参数）。每份代码各执行三对 300 步；每对 legacy/cached 顺序交替；另有 legacy→cached 与 cached→cached 各在第 73 步暂停、恢复至 300 步。三次重复使用同一个 seed，用于技术计时，不是三次独立研究实验。

| 代码与后端 | 300 步训练段中位数（范围，秒） | 子进程墙钟范围（秒） |
| --- | ---: | ---: |
| f38ac12 legacy | 7.313（7.313–7.657） | 9.614–12.685 |
| f38ac12 cached | 3.891（3.875–3.922） | 6.215–6.356 |
| 755da9c 通用接口 legacy | 7.204（7.203–7.234） | 9.526–9.601 |
| 755da9c 通用接口 cached | 3.906（3.875–3.906） | 6.228–6.270 |

相同代码内的 legacy/cached 中位数之比分别是 **1.879×** 和 **1.844×**。两次独立测试的 cached 中位数相差 0.015 秒；短测会受桌面和进程启动等波动影响，不能据此断定其他模型或机器的速度。训练段从构建缓存之前开始，包含组批、更新、检查点和日志，但不包含模型/优化器初始化；子进程墙钟另外包含 Python 进程启动和初始化。

每份代码内，300 步终点的模型参数、AdamW、Python/NumPy/Torch/CUDA RNG、计数和全部已记录 loss 均逐位一致，两种恢复也相同；loss 每 10 步记录，不能称为检查了每一步 loss。另直接比较 f38ac12 legacy 与 755da9c cached 的 300 步权重、优化器、RNG 和 30 个已记录 loss，除预期的源码指纹外均一致。短程位置检查还比较了 legacy、GPU padded、CPU packed、GPU 预算为零时的自动回退，以及 GPU→CPU / CPU→GPU 位置切换后第 7→20 步恢复；六种终点状态及两个记录时点的 loss 一致。三条件在 CPU/CUDA 的变长、重复、乱序组批与通用合成标签/掩码测试通过。

本机环境为 Windows WDDM、RTX 5060 8 GiB、驱动 595.95、Python 3.12.10、PyTorch 2.8.0+cu128。GPU padded cache 的张量载荷为 17,694,720 字节（16.875 MiB），CPU packed cache 为 9,653,592 字节（约 9.206 MiB）；预算不包含 Python 对象、批次临时张量、模型/激活和分配器开销。约每秒一次的 `nvidia-smi` 整卡抽样在基线后半段及结束后为 1,877–2,458 MiB，在通用代码测试段为 1,948–2,642 MiB，均含桌面等其他进程；这不是单进程的显存峰值，也不保证捕获瞬时峰值。

本地数据文件 SHA-256 为 `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`，配置为 `4292b691dd0cfca20176945910967cb2603c3d6e58042755dbff65d00726909a`。f38ac12 完整 checkout 的源码指纹与同学原有 research10 快照不同：22 个共同文件的哈希一致，但本地完整 checkout 另含 33 个源码或配置文件；数据 manifest 也是本地重新生成，训练 JSONL 字节相同。这是本机同字节数据对照，不是原 run 的完全复现。新旧源码指纹、完整文件哈希、环境及抽样范围在 [provenance.json](provenance.json)；原脚本结果和跨源码比较在同目录的三个 summary 与 [cross-source.json](cross-source.json)。

从仓库根目录运行以下标准库命令，可复核已归档小摘要的计算、来源指纹和比较完整性；它不加载权重，也不重新训练：

```powershell
python submissions/experiments/tools/verify_5060_cache_validation.py
```

本次原始 checkpoint 和完整日志已存入[私有 Release](https://github.com/TianQijia/data8014-gp/releases/tag/local-5060-validation-20261110)，不提交 Git。[训练验收包](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/training-cache-validation-20261110.zip) SHA-256 为 `26109edc49ad67d9a99817233c7311803d4531e11d2eab2b49f313a8f0422d72`；[源码快照](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/local-validation-sources-20261110.zip) SHA-256 为 `7218c60467806ac9b4984a00ea209d2e55ab0744e0a35b1fec15f1fec2a9aff1`；[逐文件清单](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/manifest-local-5060-validation-20261110.json) SHA-256 为 `7fb1837512341dadacdb97cc5d8678cb3c1dd877c0a57e454f0d75421a2ef1cf`。清单记录归档文件大小和 SHA，并记录命令路径脱敏前的原始文件 SHA。为保持 checkpoint 绑定的 SHA，数据 manifest 保留历史 output 路径；此路径不用于定位文件。

将三个压缩包解至同一目录后，从该目录运行以下命令，在 CPU 上重新加载**可信的本次** checkpoint，逐项比较权重、优化器、RNG、loss、暂停边界、训练状态和缓存元数据；它核对已记录的墙钟数字，但无法事后独立重测当时墙钟：

```powershell
python sources/throughput-check/submissions/experiments/tools/verify_5060_cache_validation.py --baseline-output outputs/baseline --generic-output outputs/generic --placement-output outputs/placements
```

冻结格式化文件的 CI 修复及随后 20 步、7→20 步恢复验收另见 [guard-fix-validation.md](guard-fix-validation.md)。[补充归档](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/guard-fix-validation-20261110.zip) 包含修复时源码、六份完整技术 checkpoint、原始日志和离线复核器，SHA-256 为 `8892471d6f9c4179f683f8cdab16ca6f4556a33d3e4f4ba3639029c8b08a5036`；[补充清单](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/guard-fix-manifest-20261110.json) SHA-256 为 `911e8243f55e45cc4d113faa865a8678743971ed8ac2c3d47ad2778af4efdf0c`；[补充说明](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/guard-fix-README-20261110.md) 给出来源和解包后的复核命令。此短测不提供新的 300 步性能结论，上述原计时仍只适用于当时记录的代码版本。

复做有界对照时先按项目数据生成器准备数据与相邻 manifest，然后在独占设备、新输出目录上使用以下命令（两者均会写私有 checkpoint）：

```powershell
python submissions/experiments/tools/benchmark_training_throughput.py --code . --data DATA/train_broad.jsonl --config configs/state-segment_reset_2d-30000.json --output NEW_PRIVATE_BENCHMARK --steps 300 --repeats 3 --seed 88014 --resume-step 73 --device cuda
python submissions/experiments/tools/validate_token_cache_training.py --code . --data DATA/train_broad.jsonl --config configs/state-segment_reset_2d-30000.json --output NEW_PRIVATE_PLACEMENTS --device cuda --steps 20 --resume-step 7 --seed 88014
```

原 throughput 工具检查恢复后的最终状态，但没有断言首次暂停返回的状态；本次私有输出复核补查两段日志中的实际 73 步暂停与 300 步终点。旧源码 checkpoint 仍受源码指纹保护，跨源码恢复需使用原冻结 checkout，不能静默绕过。
