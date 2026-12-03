# A1 Batch 2 — 待决事项（owner 填）

> 用途：A1 只剩三个语义决策 + 一个签字条件。你只需在每项选一个字母（或写一句），
> 我把结果写进契约、`DECISIONS.md` 和验收记录，然后重跑 A1。
> 状态：draft；生成于 2026-12-03。不是 DRC/LVS/PEX。

## 怎么决定

- 每项都有 **A / B / C** 选项，括号里是代价；带 ★ 的是推荐项。
- 在"选择"后写字母，或直接写你的做法。需要改数值的，写出数值。
- 7 条 `review_resolution` 逐条选 `accept` / `defer` / `reject`；`defer` 必须写验证计划。
- 填完把本文件交回；我据此改契约、升 `schema`、重跑 A1 并生成新 packet。

---

## D5 — 连接关系怎么放

现状：`annotation.json` 有 33 条 net、每个器件的 `d/g/s/b`；契约只有器件和 8 个端口。

| 选项 | 做法 | 代价 | 影响 |
| --- | --- | --- | --- |
| **A ★** | 契约只保留 `ports`；连接关系以 lock 住的 `annotation.json` 为准，A2 直接读它 | 轻；A2 需要读第二个文件 | 无重复，hash 可追溯 |
| B | 把 33 条 net + 48 个器件 terminals 复制进契约 | 重；契约变大，两处需同步 | 单文件自包含 |
| C | 完全不入契约，只记一条 blocking U-xxx 留给 A2 | 最省；A1 无法核对 S/D | 最弱 |

- 选择：____
- 备注：

---

## D6 — 7 条 review_queue 逐条结论

来源：`netlistlabel-overlay/annotation.json#review_queue`。契约里目前全部是 `pending`。

| item | 源证据 | 已知覆盖 | 建议 | 你的结论 |
| --- | --- | --- | --- | --- |
| device:XM60 | current_mirror 置信度 0.50 / margin 0.10 | eval 的 44 个器件里 41 个 MOS role 全在，推断已覆盖 | accept（依据 eval） | |
| device:XM70 | bias 置信度 0.55 | 同上 | accept（依据 eval） | |
| device:XM79 | current_mirror 置信度 0.50 | 同上 | accept（依据 eval） | |
| device:XM82 | bias 置信度 0.55 | 同上 | accept（依据 eval） | |
| device:XC1 | decap；"capacitance value not stated" | eval 的 decap 只有 1 个，无法确定是 XC1 还是 XC3 | accept 版图意图、值记为 U-002；或 defer | |
| device:XC3 | 契约已标 `user_confirmed`，但源仍 `confirm`；值未给出 | 同上 | 同上；并补一句"确认的是 footprint 还是值" | |
| net:VERR | signal 置信度 0.65 | 契约没有 net 账本 | 取决于 D5；D5=A 时 accept 源的 class | |

- 结论格式：`XM60=accept, XM70=accept, ..., VERR=accept/defer`
- 若是 `defer`，写验证计划（谁、什么证据、什么阶段）：

---

## D7 — passive 值是否阻塞 A1

现状：XR4/XR5/XC1/XC3/XR6 的 `value=null, unit=unknown`；footprint 已有。

| 选项 | 做法 | 代价 |
| --- | --- | --- |
| **A ★** | 不阻塞：值记为 U-002，A3 用 footprint 做版图 | 电学值留到 A3/A5 |
| B | 阻塞 A1，直到 XC1/XC3 的值补齐 | 需要额外测量/查证 |

- 选择：____
- 备注：

---

## D8 — 是否接受剩余 non-blocking 条件

签字时以下 4 条会作为条件保留：

1. overlay 仍是 `PROPOSAL`、sampled review；
2. x1/x2 是 5×5 placeholder，不是 LEF/GDS；
3. passive 几何在 bank-specs 仍是 draft（XR_GROUP 冻结记录单独存在）；
4. 12/12 bank 的 port 侧向仍 pending（阻塞 routing，不阻塞 A1）。

- 接受为条件：是 / 否（否的话说明哪条必须先进 A1 解决）

---

## 签字信息

- owner（写入 lock / 验收记录）：____
- 日期：____
- 签字类型：accept / conditional accept（对应 D8）
