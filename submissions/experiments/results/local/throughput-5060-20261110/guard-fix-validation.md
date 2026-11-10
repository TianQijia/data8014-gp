# 冻结格式化文件修复：本地短程验收

PR 的 CPU CI 暴露两项回归：缓存适配重构改变了历史固定的 `formatting.py` 字节，使 prefix 与 shortcut 诊断先因格式化哈希不符而拒绝。修复将该文件恢复至上游原字节（SHA-256 `1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9`），并在缓存适配器使用该文件现有的 `prompt_ids` 和 `target_ids` 构造行；两处历史 guard 和其哈希均未改动。

验收代码 revision 为 `85de607dfa08d0c78262737eebce103e65654e31`，完整源码指纹为 `31419825488c80696e09cb53b660401fdd82fa641a84b22c927a0ccddd1fe55f`。缓存、训练与两类 guard 的 CPU 回归共 58 项通过；CPU/CUDA 三条件组批和通用变长组批 19 项通过。此前两项 CI 失败均在修复前本机重现。

使用与原本地验收相同的 State 2D 配置、训练数据字节、seed 88014、BF16 和 RTX 5060，比较 legacy、GPU padded、CPU packed、预算回退及 GPU↔CPU 切换共六种 20 步轨迹；切换轨迹在第 7 步暂停、恢复到第 20 步。模型、AdamW、Python/NumPy/Torch/CUDA RNG、进度计数和两个记录时点的 loss 均一致。还直接比较修复前 `755da9c` 和修复后的 20 步权重、优化器、RNG 与日志，除预期的源码指纹外一致。环境和完整文件指纹见 [guard-fix-provenance.json](guard-fix-provenance.json)，结果见 [guard-fix-summary.json](guard-fix-summary.json)。这次短测只验证等价性；原 300 步测速和 1.844× 结果仍只归属于当时的 `755da9c` 源码，不能作为修复后的测速结论。

从仓库根目录执行以下标准库命令可核对小摘要及源码指纹；不加载 checkpoint、不训练：

```powershell
python submissions/experiments/tools/verify_5060_guard_fix.py
```

若保留本次可信原始输出，追加 `--private-output TRUSTED_GUARD_FIX_OUTPUT` 可在 CPU 重新加载各 checkpoint 并核对 loss、状态和恢复边界；再追加 `--prior-output TRUSTED_755DA9C_OUTPUT` 可重新比较修复前后的 20 步状态。原始 checkpoint 及日志不提交 Git。
