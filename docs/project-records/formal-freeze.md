# 正式实验冻结记录

状态：**研究负责人已于 2026-11-06 11:23:20 UTC（北京时间 19:23:20）冻结正式预算、源码、配置和数据身份；冻结时正式训练尚未开始。**最终只读审阅未发现阻断问题。同版本数据隔离审计与云端实际运行环境核验仍是启动前条件；本记录不自行启动任务。[机器可读冻结记录](formal-freeze.json)保存相同身份和待核验状态。

冻结时同版本隔离审计尚未完成；随后云端报告审计退出码 0、通过，报告 SHA-256 `21e45a25a7c6ba6790ddbba598df5d894a22d9148bc4dde6f3585210b35cd93d`，原报告留在云端、未在本机复算。每个正式作业的实际 GPU、驱动和软件仍需单独核验；最新任务状态见[实验台账](experiment-ledger.md)。

| 项目 | 冻结值 / 证据 |
| --- | --- |
| 预算依据 | pilot 在 25,000 和 30,000 步连续两次三条件共同通过；云端 gate 报告 SHA-256 `06d82166617673cb7b57bdc42091f5ccaa0a31b2e17ec208e9c86f79d08b13a2`，原报告未在本机复算。 |
| 冻结代码 | 干净 Git revision `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`；源码指纹 SHA-256 `383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b`。冻结后需在实际 checkout 再核对。 |
| 冻结配置 | `configs/formal-30000-candidate.json`，与 pilot 的模型、优化器、数据设置相同，`max_steps=30000`；文件 SHA-256 `158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60`，去 seed 规范化配置 SHA-256 `89ec3d6a700574833ff33eca228d3a1a68a393d03ca7353dc44eefb3ecd63401`。 |
| 冻结数据 | 扩展 manifest SHA-256 `6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07`；训练文件 SHA-256 `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`；原 parent manifest SHA-256 `19ac489a423ed7a9496aa5514f04589cca91d436f4c71f1370c5c88eb7b43165`。 |
| 九格 | Direct、State、Filler 各用 seed 11、23、37，从头建立独立 run；冻结配置文件默认 seed 17，由每格 `--seed` 覆盖。中断后仅允许恢复该正式 run 的自身 checkpoint，不复用 pilot 权重。 |
| 预期环境 | 参考此前已运行的官方镜像 `registry.cn-sh-01g.sensecore.cn/lepton-trainingjob/ngc-pytorch:25.06-cu12.9-py3.12-ubuntu24.04`、H100 80GB、Python 3.12.3、PyTorch `2.8.0a0+5228986c39.nv25.06`、CUDA build 12.9、NumPy 1.26.4、tqdm 4.67.1。每个正式 run 及重试仍须核对实际镜像、软件、GPU 和驱动；历史环境不等于已验证正式环境。 |
| 门槛 | 完整九格各自完成终点并在 shared/broad seen 上通过全部六项检查，才能进入测试评估阶段；运行环境和配置冻结记录还需逐项核对。这是本轮在正式运行前明确的规则，不倒写成最早协议逐条已有。 |
| 资源安排 | 免费 GPU 优先速度；在实际核实的额度内，最多四个独立单卡 H100 作业并行。平台调度和资源状态由云端负责人实时核对，不预设共享 GPU 或顺序包装器。 |

以最终冻结版本重新检查现有数据隔离；数据不必重生成。以下命令为执行模板，路径、环境和作业时限须由云端负责人填写并核验：

```bash
python "$FORMAL_CHECKOUT/scripts/check_data_isolation.py" \
  --parent "$PARENT_DATA" --candidate "$DATA_DIR" \
  --parent-manifest-sha256 "$PARENT_MANIFEST_SHA256" > "$FORMAL_AUDIT_JSON"

# 一个独立 run；对每个 CONDITION × SEED 使用唯一的新 RUN_DIR。
python "$FORMAL_CHECKOUT/scripts/run_pilot.py" \
  --repo "$FORMAL_CHECKOUT" --revision "$FORMAL_REVISION" \
  --root "$APPROVED_ROOT" --data "$DATA_DIR" --run "$RUN_DIR" \
  --config configs/formal-30000-candidate.json --manifest-sha256 "$MANIFEST_SHA256" \
  --condition "$CONDITION" --seed "$SEED" --final-only \
  --budget-seconds "$JOB_BUDGET_SECONDS" --grace-seconds 45 --image "$IMAGE_URI"

# 九格全部到齐后；映射 JSON 的九个条目格式见 CONTRIBUTING。
python "$FORMAL_CHECKOUT/scripts/check_formal_gate.py" \
  --manifest "$DATA_DIR/manifest.json" --audit "$FORMAL_AUDIT_JSON" \
  --protocol "$PROTOCOL_JSON" --config "$FORMAL_CONFIG_JSON" \
  --revision "$FORMAL_REVISION" --source "$FORMAL_SOURCE_SHA256" \
  --budget "$FORMAL_BUDGET" --runs "$FORMAL_RUNS_JSON" --output "$REPORT_JSON"
```

初始 run 记录与工件哈希是可信来源证据，不是签名证明；工具不读取或运行 test，metric gate 通过也不自动证明冻结记录和各次运行环境已核对。该实现只经合成和 CPU 测试，尚无真实正式九格的端到端验证。详见 [CONTRIBUTING](../../CONTRIBUTING.md) 和[实验台账](experiment-ledger.md)。

## Seen gate 与后续分析的连接

全部九格运行后执行上面的 seen gate；`metric_gate_pass` 只表示九格指标和工件一致性检查通过，仍须核对冻结记录和每次运行的 GPU、镜像、软件与驱动。test 评估必须逐格使用 gate 报告中相同的 checkpoint；将每格条件、seed、checkpoint、数据 manifest、源码、配置和终点预算与 gate 报告逐项对照。然后在 analysis 配置中明确填写 11、23、37 三个配对 seed，并核验 test seen / held-out 均绑定同一格 checkpoint 和冻结身份。

配对 bootstrap 的区间描述固定函数、数据及这三个配对 seed 下的输入不确定性；九个模型不是九个独立重复。当前不从这些准备工作宣称 narrow-context 或 intervention 结论。正式用户授权已涵盖达标后的必要 test 评估，无需增加一次用户批准流程；gate 本身不执行评估。
