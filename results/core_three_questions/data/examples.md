# 可复核错误案例

案例按固定 ID 顺序选取，用于展示实际输出；样本不代表该类错误的频率。权重、分母和完整频率见主结果表。

## narrow_pure_compositional（seed 102）

- ID：`test_heldout:f007:n10:0:RC`
- 输入：`bdcdaabdca`，程序：`RC`
- 真实轨迹：`acdbaadcdb | acdbbadcdb`
- 实际输出：`acdbaadcdb|bdcdaabdca`
- 真实终答：`acdbbadcdb`
- 权重 SHA-256：`bc62caf01423dcff1b8a50147eeb66420df4ed3f0fcbfbb34597d6e10035d48a`
- 逐例预测 SHA-256：`04e5ddbf20a7a1db136e3abd48ffa1e826f4905375e50222764a8a5ccefffc48`
- 观察：同一黄金前驱的单步C成功，完整程序的黄金前缀探针失败。
- 黄金前缀探针：`bdcdaabdca`，合法=True，边界token=2
- 同串单步探针：`acdbbadcdb`，合法=True，边界token=2
- 替代上下文：`bacdbaadcd` / `TC`，输出 `bbdcdabdca`
- 重置循环终答：`acdbbadcdb`

## narrow_primitive_execution（seed 102）

- ID：`test_heldout:f007:n14:7:RC`
- 输入：`bacaaabadcacac`，程序：`RC`
- 真实轨迹：`cacacdabaaacab | cacacdabbaacab`
- 实际输出：`cacacdabaaacab|bbcaaabbdcacbc`
- 真实终答：`cacacdabbaacab`
- 权重 SHA-256：`bc62caf01423dcff1b8a50147eeb66420df4ed3f0fcbfbb34597d6e10035d48a`
- 逐例预测 SHA-256：`04e5ddbf20a7a1db136e3abd48ffa1e826f4905375e50222764a8a5ccefffc48`
- 观察：同一黄金前驱的单步C未能以正确格式输出真实状态。
- 黄金前缀探针：`bbcaaabbdcacbc`，合法=True，边界token=2
- 同串单步探针：`cacacdabbbacab`，合法=True，边界token=2
- 替代上下文：`bcacacdabaaaca` / `TC`，输出 `bbacabbbadcabc`
- 重置循环终答：`cacacdabbbacab`

## coarse_state_uncut_relevant（seed 103）

- ID：`test_heldout:f007:n10:0:RCRR`
- 输入：`bdcdaabdca`，程序：`RCRR`
- 真实轨迹：`acdbaadcdb | acdbbadcdb | bdcdabbdca | acdbbadcdb`
- 实际输出：`acdbaadcdb|acdbaadcdb`
- 真实终答：`acdbbadcdb`
- 权重 SHA-256：`5370b4ebf9ca10dd3be66b97bcc766cc0953b4a043f1c7f66933de6f658ffdd1`
- 逐例预测 SHA-256：`b8befbc88cd1845ee45b8329e7c29dcfc29e7f3c00edf39bad6bb1cbb9878eca`
- 观察：未见RC落在单次跨步内部，省略C会改变最终答案。

## tc_only_low_seed（seed 103）

- ID：`test_heldout:f007:n10:4:RC`
- 输入：`acacdaddab`，程序：`RC`
- 真实轨迹：`baddadcaca | bbddadcaca`
- 实际输出：`baddadcaca|bdddadcaca`
- 真实终答：`bbddadcaca`
- 权重 SHA-256：`afcb7a4f8eedab3f6e4d1866c263bfa29562ae8c688f2fd0fe076112232b9bb5`
- 逐例预测 SHA-256：`996e3b43c0added8a46da537e4dfd6f5970824035be3f3e8e1b9b076f8025dea`
- 观察：训练覆盖TC后，此seed仍有未见RC的具体失败。

## masked_trace_correct_final_wrong（seed 102）

- ID：`test_heldout:f007:n10:0:RC`
- 输入：`bdcdaabdca`，程序：`RC`
- 真实轨迹：`acdbaadcdb | acdbbadcdb`
- 实际输出：`acdbaadcdb|ccdbadcdbb`
- 真实终答：`acdbbadcdb`
- 权重 SHA-256：`95eec84aa46d012563b6ab7fe6451ff177bb2c7f60baa6c4195e80ba75ac2389`
- 逐例预测 SHA-256：`efaf9fecdddab79b0c9f50b0fbe86655bf70d25899df4ca2db7dc4010150694f`
- 观察：中间状态及分隔符均正确，最终答案错误。

## multic_direct_second_c_active_wrong（seed 102）

- ID：`multi_c_heldout:f004:n10:7:CC`
- 输入：`baabbccaad`，程序：`CC`
- 真实轨迹：`bbabbccaad | bbbbbccaad`
- 实际输出：`bbabbccaad`
- 真实终答：`bbbbbccaad`
- 权重 SHA-256：`85fcbbd449ad0402c8989fb165ae4c3c6462e4ee9868e16814511bb24d437839`
- 逐例预测 SHA-256：`b069deddc4138650ba68400e37630c687a8e84969d2f6eeba08e9e97dc5eaabc`
- 观察：第二个C确实改写字符，Direct最终答案错误。
