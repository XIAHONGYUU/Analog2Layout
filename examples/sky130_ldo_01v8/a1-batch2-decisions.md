# A1 Batch 2 — 决策记录（已关闭）

状态（2026-12-03）：5 项全部回答；**A1 回到 `CONDITIONAL_PASS`**（44 checks /
0 blocking / 6 warnings），只差 owner 签字。

## 1. 最终回答

| 项 | 你的回答 | 落地 |
| --- | --- | --- |
| D5 连接关系 | **A：只保留在 `annotation.json`** | `semantic_source.connectivity` 指向它；A1 校验它在 lock 里 |
| D6 四个 MOS | **工具判断正确**（XM60/XM70/XM79/XM82 保持 current_mirror/bias/current_mirror/bias） | 4 条 `review_resolution=accepted`，basis “owner confirmed 2026-12-03” |
| D6 两个电容 | **值不影响版图，只看面积** | XC1/XC3 `accepted`，basis “layout uses footprint/area only” |
| D6 节点 VERR | **参考（reference）** | `accepted`；备注源 class=signal 只是提案标签 |
| D7 passive 值 | **不需要补齐**（R/C 值不影响 layout/面积） | U-002 关闭为 “not modelled: layout uses footprint/area only” |
| D8 已知状态 | **现阶段接受** | 签字时作为条件写入 |
| 签字 | 待你审查后 | 未签 |

## 2. 当前门禁

```text
recommendation  CONDITIONAL_PASS
input_status    pending_owner_acceptance
checks          44 · 0 FAIL · 6 WARN
review.queue    7/7 accepted
```

## 3. 仍需跟踪的 6 条（都不是 A1 阻塞项）

| 检查 | 含义 | 关闭阶段 |
| --- | --- | --- |
| `coverage.bank_singleton` | NMOS_3X9、PMOS_1X10 是单器件 bank，bank-specs 没标 singleton | A2 |
| `blackboxes.placeholder` | x1/x2 是 5×5 占位块，不是 LEF/GDS | A5 前 |
| `rules.heuristic_split` | 规则没有逐条 grade（PDK 事实 vs heuristic） | 规则 owner / A2 |
| `source.semantic_status` | overlay 仍是 PROPOSAL、sampled review | A5 前 |
| `geometry.passive_status` | bank-specs 里 5 个 passive 仍是 draft（XR_GROUP 冻结另记） | A3/A4 |
| `geometry.ports_pending` | 12/12 bank 的端口侧向未定（阻塞 routing） | A2/A4 |

## 4. 还需要你给什么

**A1 只差一项**：签字用的 owner 名 + 日期。

可选、不影响 A1：

- 确认 `NMOS_3X9_BANK`、`PMOS_1X10_BANK` 是“故意的单器件 bank”——确认后我在 A2
  给 bank-specs 加 `singleton: true`，这条 warning 会消失；
- A2 开工前要定的 4 个结构决策（实体 ID、XM61 键名、`match` 语义、状态词表），
  到时另开一张卡，不在 A1 里。

## 附录 A：四个 MOS 的证据（已确认）

| 器件 | D / G / S / B | 块 | 最终 role |
| --- | --- | --- | --- |
| XM60 | VPASS / VBIAS_P / AVDD / AVDD | Buffer | current_mirror |
| XM70 | VDD_START / VSTART / VBIAS_N / AVSS | Start-up | bias |
| XM79 | VREF_INT / VBIAS_P / AVDD / AVDD | 1.2V reference | current_mirror |
| XM82 | net9 / VREF_INT / AVSS / AVSS | 1.2V reference | bias |

## 附录 B：R/C 的源数据（只作记录）

| 器件 | 源行 | 网表里有 | 值 |
| --- | --- | --- | --- |
| XR4 | `ldo.sp:15` | L=180, xhigh_po_0p35 | 不建模（版图用 footprint） |
| XR5 | `ldo.sp:16` | L=360 | 不建模 |
| XR6 | `ldo.sp:37` | L=40 | 不建模 |
| XC1 | `ldo.sp:18` | W=15 L=15 m=3（675 µm²） | 不建模 |
| XC3 | `ldo.sp:36` | W=5 L=5 m=1（25 µm²） | 不建模 |
