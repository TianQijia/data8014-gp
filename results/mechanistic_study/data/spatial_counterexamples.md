# Broad 有效错误示例

以下按保存预测顺序选取，均已终止且输出格式有效；样本不能代表错误总体。原始 token ID、checkpoint 和预测文件哈希见同名 JSON。

## 1D-RoPE-IndexTags-VarLen State，seed 102

- ID: `test_heldout:f007:n8:0:RC`
- 输入: `babadcda`（长度 8）
- 程序: `RC`
- 真实轨迹: `adcdabab | adcdabbb`
- 模型完整生成 token: `idx_0 a idx_1 d idx_2 c idx_3 d idx_4 a idx_5 b idx_6 a idx_7 b | idx_0 a idx_1 d idx_2 c idx_3 a idx_4 b idx_5 a idx_6 b idx_7 d <eos>`
- 真实最终答案: `adcdabbb`；生成最终答案: `adcababd`

## 1D-RoPE-FixedLen State，seed 103

- ID: `test_heldout:f007:n8:0:RC`
- 输入: `cbdbbaaddbca`（长度 12）
- 程序: `RC`
- 真实轨迹: `acbddaabbdbc | acbddaabbdbc`
- 模型完整生成 token: `a c b d d a a b b d c a | c b d d a a b b d c a a <eos>`
- 真实最终答案: `acbddaabbdbc`；生成最终答案: `cbddaabbdcaa`

定长面板保留来源面板的 ID；ID 中的 `n8` 是原行标识，不是新输入长度，定长示例实际长度为 12。
