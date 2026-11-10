# State 2D 中间状态干预：k=1 探索性面板

2026-11-10 在本地 RTX 5060 对既有 State 2D seed 102、103、104 的 30,000 步 checkpoint 做自由续写，没有训练。观察到替换首个中间状态后，模型经常输出由替换状态执行余下程序得到的答案；这为模型输出受该状态影响提供行为证据。差异明显依赖 seed 和替换方式，不能证明内部使用何种算法，也不改变原 F0 的条件比较结论。

## 固定面板与干预

先按输入和元数据的 SHA 排序选面板，不使用模型输出：fresh heldout 的 24 个函数 × 长度 8/12/16 各取 8 个输入簇，保留同函数别名，共 **648 行、288 个输入对**；原 test_seen 的 42 个程序 × 三个长度各取 4 个输入，共 **504 行、252 个输入对**。每层另按独立 SHA 排序，将相邻输入两两双向交换。别名共用输入对；同一 split 内如不同输入对共享字符串则合并为连通簇，最终为 heldout 288 簇、seen 251 簇。原输入权重在各 split 的选中行内重新归一化；结果是这个固定面板的加权描述，不是新总体或跨 seed 置信区间。

`k=1` 对每条原 prompt 保持原程序、长度、分隔符、2D 坐标规则、greedy 和 FP32 evaluator 精度。分别生成自然输出、自然首状态重放、强制 gold 首状态、同模板同长度 donor 首状态、用原输入 `s0` 等长替代 `s1` 的跳步。donor 的完整 gold 对照复用同一面板中对应 donor 的 gold 续写；不因模型输出选行。替换前坐标完全一致，自由续写后由生成分隔符决定的坐标变化是下游结果。

令 `y` 为原输入的答案、`y'` 为从供给状态执行余下程序的答案。主分母只含 `y != y'`；无效或非两者的答案计入 `other`，另报格式/EOS。donor 的全部 648/504 行可辨别；跳步分别为 heldout **575/648 行、排除 11.63% 权重**，seen **419/504 行、排除 17.31% 权重**。严格 `no_input_or_state_copy` 子集另要求 `y'` 不等于原输入且不等于供给状态；它排除的是整串直接复制，不排除其他捷径。下一步严格子集同样要求该步 oracle 不等于原输入或供给状态。

## 本地结果

百分比均为 split 内面板权重。自然和 gold 列是全选中行的原答案率；donor 和跳步列依次为可辨别分母上的 `y / y' / other`。donor coherent 为同一 donor 的 gold 续写中 `y'` 的比例，使用对应目标行的配对权重。

| seed | split | 自然 `y` | gold `y` | donor `y / y' / other` | donor coherent `y'` | 跳步 `y / y' / other` |
| ---: | --- | ---: | ---: | --- | ---: | --- |
| 102 | fresh heldout | 93.58 | 94.18 | 0.17 / 64.06 / 35.76 | 94.18 | 1.93 / 75.08 / 22.99 |
| 103 | fresh heldout | 100.00 | 100.00 | 0.00 / 96.38 / 3.62 | 100.00 | 0.00 / 100.00 / 0.00 |
| 104 | fresh heldout | 99.65 | 99.65 | 0.00 / 73.96 / 26.04 | 99.65 | 0.00 / 97.41 / 2.59 |
| 102 | seen | 98.59 | 99.19 | 0.00 / 50.02 / 49.98 | 99.19 | 0.35 / 61.19 / 38.46 |
| 103 | seen | 100.00 | 100.00 | 0.00 / 93.98 / 6.02 | 100.00 | 0.00 / 100.00 / 0.00 |
| 104 | seen | 100.00 | 100.00 | 0.00 / 67.38 / 32.62 | 100.00 | 0.00 / 98.30 / 1.70 |

| seed | split | donor 严格非复制 `y'` | 跳步严格非复制 `y'` | donor 下一步一致 | 跳步下一步一致 | donor 严格非复制下一步 | 跳步严格非复制下一步 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 102 | fresh heldout | 64.70 | 75.41 | 67.27 | 79.70 | 56.04 | 71.08 |
| 103 | fresh heldout | 96.13 | 100.00 | 96.56 | 100.00 | 95.35 | 100.00 |
| 104 | fresh heldout | 73.93 | 97.10 | 74.36 | 97.77 | 66.86 | 97.39 |
| 102 | seen | 52.31 | 63.04 | 50.29 | 61.19 | 50.29 | 61.19 |
| 103 | seen | 94.11 | 100.00 | 94.52 | 100.00 | 94.52 | 100.00 |
| 104 | seen | 68.18 | 98.20 | 67.38 | 98.30 | 67.38 | 98.30 |

严格最终答案子集的行数分别为 heldout donor **568**、跳步 **498**，seen donor **468**、跳步 **388**；下一步子集和权重分母见 [逐行重算](full-rescore.json)。所有可辨别行的 EOS 终止率和完整格式合法率均为 100%。自然首状态均可解析，三 seed 各 **1,152/1,152** 重放 token 相同；seed102 有 1,140/1,152 首状态等于 gold，103/104 均为 1,152/1,152。旧 CUDA 逐 token 文件未取得，因此没有进行跨设备 token 复现比较；本机自然输出是配对基线。

`full-*/summary.json` 保留完整面板的输出 hash 和运行元数据；[full-rescore.json](full-rescore.json) 由只读验收器从全部本地逐行 token 和执行器重算，包含正式的严格非复制子集。旧 summary 的 `no_copy` 仅排除复制供给状态，是更宽的描述，不能代替严格子集。`smoke-*` 保存每 seed 预定 12 行的自然、重放和三类强制轨迹及 hash，供审阅和离线重判；完整逐行结果和固定 panel 归档在 [本次私有 Release](https://github.com/TianQijia/data8014-gp/releases/tag/local-5060-validation-20261110)，批量输出和权重不加入 Git。

## 完整归档

[完整干预轨迹与面板](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/state-interventions-20261110.zip) 的 SHA-256 为 `6851cd5ee17f4d2dc4e8efd261b71ee1fcf4185c12a65558c437782e30007dbb`；它包含三 seed 的全部自然、重放和干预逐行输出、固定 panel、fresh 数据及离线复核所需的原始数据子集。[源码快照](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/local-validation-sources-20261110.zip) SHA-256 为 `7218c60467806ac9b4984a00ea209d2e55ab0744e0a35b1fec15f1fec2a9aff1`，包含本探针和 CPU 重判器。[逐文件清单](https://github.com/TianQijia/data8014-gp/releases/download/local-5060-validation-20261110/manifest-local-5060-validation-20261110.json) SHA-256 为 `7fb1837512341dadacdb97cc5d8678cb3c1dd877c0a57e454f0d75421a2ef1cf`，记录每个归档文件的字节数和哈希。命令元数据中的个人目录已替换，清单同时记录其原始文件哈希；逐行数据、panel 和模型字节未改。Release 说明给出解包后的离线重判命令；三份科学模型仍从既有 Release 下载，未重复上传。

## 相关实验

[research10 的 2D 状态干预与上下文范围分析](https://github.com/TianQijia/data8014-gp/blob/b7bbb544a41cb8b7309c3c6880e19b1330bf6159/docs/project-records/rq3-2d-state-intervention-20261110.md)使用相同的三个 checkpoint 和 fresh heldout 数据池，但另行选取了 **6,336 对**、覆盖 `t=1,2,3` 的面板，并在 research10 GPU 上运行；本实验使用本机 RTX 5060 上的 **1,152 行** `k=1` 面板。两项工作是相关的探索性分析，未新增独立训练；由于来自同一数据池，也不能把面板当作独立样本。

## 来源和复核

模型文件来自私有 [paired-2d-conditions-20261110 Release](https://github.com/TianQijia/data8014-gp/releases/tag/paired-2d-conditions-20261110)。seed 102、103、104 checkpoint SHA-256 分别为 `d666ff47ea58b50a5ff179070ab1f50d19fdd0214ae42092959f698dec4cf4dc`、`490fd62cf92aa63d7e8600e322817a4e0203350034292435a811ccad814899fd`、`3972700e551257b5385bf6ed62d9f4eea1724a64770b266b8eeb8f5974e9e539`。checkpoint 的 condition、seed、步数、配置、词表和训练来源均已核对；训练源码为 `d9f21d560cbfe7f10080b313c220ab800712de4e`，训练 source SHA 为 `24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260`。

原始数据取自 [experiments-20261107 Release](https://github.com/TianQijia/data8014-gp/releases/tag/experiments-20261107) 的 `cloud-scientific-records-20261107.zip`，压缩包 SHA 为 `5a6ec1cf315043a1c377523bb3f3b74880a244cc40f3c1a890fab0da0361d3fc`；使用其中 `data/pilot-a3a5d1ce-s8015/` 的八个原文件。既有 CPU 生成器恢复 fresh 文件，SHA 为 `cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb`，与原记录一致。新干预 panel SHA 为 `9205dafb293f2cefee2aa9ae1e9404e92d8efeaad87778d230f194ffde5776b2`。

实际运行环境为 Windows、Python 3.12.10、PyTorch 2.8.0+cu128、CUDA 12.8、batch 32；推理未启用 autocast。运行时 checkout 为 `f38ac120fcec3252d4ebeaf16871cc9fd252e106` 加未提交的本探针文件：`src/data8014/state_interventions.py` 的 LF 归一化 SHA 为 `73148afd64cfc84e28090589580683befa1006682216afe979208ebb501716ac`，`scripts/evaluate_state_interventions.py` 为 `43da1c1175e3045cfe624a5654356096907f12acd931bd23c7fb96eb4a53336f`，协议配置为 `927de5c2aa7e54e901771315aebf7843c09ca192dfecd001d562b36fed941097`。冻结的模型、格式、执行器和 evaluator 文件 hash 由入口校验；先前 F0 前缀诊断的 SHA 保护未修改。

下面的相对路径示例对应已实际运行的入口与参数结构；先将原始八个文件解包到 `$original`，将三份 Release 权重放在 `$checkpoints`，并使用已安装与本机 GPU 兼容的 PyTorch 环境。输出路径必须是新路径。`--smoke` 只取每个 split/长度一对，正式全量运行不加此选项。

```powershell
$python = ".venv/Scripts/python.exe"
$original = "data/formal-original"
$fresh = "data/replication-fresh"
$checkpoints = "checkpoints/state-2d"
$attempts = "runs/state-interventions-20261110"
& $python submissions/experiments/tools/build_replication_panel.py --original-data $original --output-dir $fresh
& $python scripts/evaluate_state_interventions.py freeze --fresh "$fresh/test_heldout.jsonl" --fresh-manifest "$fresh/panel-manifest.json" --seen "$original/test_seen.jsonl" --train-manifest "$original/manifest.json" --output "$attempts/panel/panel.json"
foreach ($seed in 102, 103, 104) {
  & $python scripts/evaluate_state_interventions.py evaluate --fresh "$fresh/test_heldout.jsonl" --fresh-manifest "$fresh/panel-manifest.json" --seen "$original/test_seen.jsonl" --train-manifest "$original/manifest.json" --panel "$attempts/panel/panel.json" --checkpoint "$checkpoints/state-seed-$seed-last.pt" --seed $seed --device cuda --batch-size 32 --output "$attempts/full-$seed"
  if ($LASTEXITCODE -ne 0) { throw "Evaluation failed for seed $seed" }
}
& $python scripts/verify_state_interventions.py --fresh "$fresh/test_heldout.jsonl" --fresh-manifest "$fresh/panel-manifest.json" --seen "$original/test_seen.jsonl" --train-manifest "$original/manifest.json" --panel "$attempts/panel/panel.json" --checkpoint-dir $checkpoints --attempt-root $attempts
```

对仓库内轻量轨迹作相同 CPU 重判时，将最后一行的 `--attempt-root` 改为 `submissions/experiments/results/local/state-interventions-20261110` 并增加 `--smoke`。验收器校验数据、panel、各 checkpoint 和原始输出 SHA，并重新执行和计分；它不执行模型。相关测试 66 项通过。本机 CPU oneDNN 不支持既有 BF16 反向测试，测试进程关闭 MKLDNN 后重跑通过；这不改变本次 FP32 模型评估。
