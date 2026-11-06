# 正式实验冻结记录候选

状态：**研究负责人已决定正式预算为 30,000 步；正式源码与配置仍待最终审阅和冻结，正式训练尚未开始。**本文件是可核对的候选记录，不自行启动任务或宣称冻结已完成。

| 项目 | 当前候选 / 证据 |
| --- | --- |
| 预算依据 | pilot 在 25,000 和 30,000 步连续两次三条件共同通过；云端 gate 报告 SHA-256 `06d82166617673cb7b57bdc42091f5ccaa0a31b2e17ec208e9c86f79d08b13a2`，原报告未在本机复算。 |
| 代码候选 | 干净 Git revision `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`；源码指纹 SHA-256 `383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b`。冻结后需在实际 checkout 再核对。 |
| 配置候选 | `configs/formal-30000-candidate.json`，与 pilot 的模型、优化器、数据设置相同，`max_steps=30000`；文件 SHA-256 `158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60`，去 seed 规范化配置 SHA-256 `89ec3d6a700574833ff33eca228d3a1a68a393d03ca7353dc44eefb3ecd63401`。 |
| 数据候选 | 扩展 manifest SHA-256 `6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07`；训练文件 SHA-256 `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`；原 parent manifest SHA-256 `19ac489a423ed7a9496aa5514f04589cca91d436f4c71f1370c5c88eb7b43165`。 |
| 九格 | Direct、State、Filler 各用 seed 11、23、37，从头建立独立 run；候选配置默认 seed 17，由每格 `--seed` 覆盖。中断后仅允许恢复该正式 run 的自身 checkpoint，不复用 pilot 权重。 |
| 门槛 | 完整九格各自完成终点并在 shared/broad seen 上通过全部六项检查，才能进入测试评估阶段；运行环境和配置冻结记录还需逐项核对。这是本轮在正式运行前明确的规则，不倒写成最早协议逐条已有。 |
| 资源安排 | 免费 GPU 优先速度；在实际核实的额度内，最多四个独立单卡 H100 作业并行。平台调度和资源状态由云端负责人实时核对，不预设共享 GPU 或顺序包装器。 |

以最终冻结版本重新检查现有数据隔离；数据不必重生成。以下命令仅是候选模板，路径、环境、作业时限与实际冻结值须由云端负责人填写并核验：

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

初始 run 记录与工件哈希是可信来源证据，不是签名证明；工具不读取或运行 test，metric gate 通过也不自动证明冻结记录和各次运行环境已核对。候选实现只经合成和 CPU 测试，尚无真实正式九格的端到端验证。详见 [CONTRIBUTING](../../CONTRIBUTING.md) 和[实验台账](experiment-ledger.md)。
