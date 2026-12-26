# A2 结构阶段 — 决策卡与验收口径

状态：**proposal**；2026-12-19；目标 `examples/sky130_ldo_01v8`；A1 已
`accepted_for_geometry`。

A2 不生成几何。它只把 **module / block / bank / array / device** 的结构、ID、
语义和状态规范化，给 A3/A4 一个稳定的结构契约。

## 1. A2 要解决的五件事

| ID | 问题 | 为什么现在必须定 |
| --- | --- | --- |
| D-033 | 实体层级与稳定 ID | placement、bank-specs、annotation 各有一套名字 |
| D-034 | XM61 键名 | `PASS_XM61` 与 `NMOS_5X0.5_BANK` 并存 |
| D-035 | `match` 与 `bank` 的语义 | 当前 `match` 仍镜像 layout bank |
| D-036 | 状态词表 | `draft_frozen_geometry` / `frozen_for_now` 不在契约状态里 |
| D-037 | 单器件 bank | 两个 singleton bank 未显式标记 |

## 2. 决策摘要

| ID | 建议 | 是否阻塞 A2 checker |
| --- | --- | --- |
| D-033 | 人类可读稳定 ID + 显式 alias registry | 是 |
| D-034 | canonical `PASS_XM61`，保留 `NMOS_5X0.5_BANK` alias | 是 |
| D-035 | `match` = 电气匹配组，`bank` = layout bank；迁移期保留兼容 | 是 |
| D-036 | 统一映射到 `contracts.State`；`accepted_for_geometry` 只作 input status | 是 |
| D-037 | 确认 singleton，并在 bank-specs 加 `singleton: true` | 否（warning 可留） |

## 3. 决策卡

### D-033 — 实体层级与稳定 ID

**问题**：module/block/bank/array/device/finger/primitive 的 ID 怎么定，才能跨
annotation、bank-specs、white-line、placement 保持稳定？

**选项**

- A. 人类可读 ID：沿用 `sky130_ldo_01v8`、`PMOS_1X7_BANK`、`XM46`，array/finger
  用派生 ID（如 `PMOS_1X7_BANK:a0`、`XM46:f1`）。
- B. 不透明 ID：`BANK-001`、`DEV-041`，人类名字只作 alias。
- C. 混合：人类 ID + artifact UUID。

**建议**：**A + 显式 alias registry**。理由：

- 评审、调试、跨文件追踪需要可读名字；
- 不透明 ID 会把可读性推给另一个映射表，增加出错面；
- 但 ID 不能编码状态/版本，且 alias 必须显式，不能靠字符串猜测。

**层级约定**

```text
module      sky130_ldo_01v8
block       DNW1 / PASS_XM61
bank        PMOS_1X7_BANK / ... / PASS_XM61
array       <bank>            当前每 bank 一个 array；多 array 时用 <bank>:a0
device      XM46
finger      XM46:f1 ...       派生，不单独登记
primitive   mos_sky130 / res_poly / cap_mim / blackbox_placeholder
```

**规则**

- ID 跨版本稳定；改名创建新 ID，不静默复用；
- alias 写在 registry，不写在生成器里；
- `group` 继续表示 functional group，不与 `bank` 混用；
- placement 的 `<bank>_NW/_PW` 是 well block ID，保留。

### D-034 — XM61 键名

**现状**

- `bank-specs.json` / placement：`PASS_XM61`；
- `white-line-input.json`：`NMOS_5X0.5_BANK`；
- A1 checker：用 alias `NMOS_5X0.5_BANK → PASS_XM61` 通过。

**选项**

- A. canonical `PASS_XM61`，`NMOS_5X0.5_BANK` 作为 alias。
- B. canonical `NMOS_5X0.5_BANK`，`PASS_XM61` 作为 alias。
- C. 新键名 `XM61_PASS_BANK`。

**建议**：**A**。`PASS_XM61` 已经用于 bank-specs 和 placement，且能区分
pass device 与普通 NMOS bank；`NMOS_5X0.5_BANK` 保留为 alias，由 A2 checker
解析，不删除旧数据。

**影响**：bank-specs key、placement ID、white-line input 的 `match`/`bank`、
A1 alias 检查。坐标不变。

### D-035 — `match` 与 `bank` 的语义

**现状**

`white-line-input.json` v1.1 已经同时有：

- `bank`：layout bank（如 `PMOS_1X7_BANK`）；
- `match_group`：电气/功能匹配组（16 个）；
- `match`：仍然镜像 layout bank。

A1 的 `semantics.match_is_bank` 目前是 PASS 但 non-blocking，说明这是已知
语义债。

**选项**

- A. 保持 `match` = layout bank；`match_group` = 电气匹配。
- B. `match` = 电气匹配组；`bank` = layout bank；迁移期 `match` 兼容旧值。
- C. 重命名 `match` → `layout_bank`，只保留 `match_group`。

**建议**：**B 作为目标语义，迁移期保留兼容**。

- 权威字段：`match_group`（电气）+ `bank`（版图）；
- 过渡期 checker 断言 `match == bank`，等生成器迁移后再弃用 `match`；
- 不再把 `match` 当作“电气匹配”的唯一来源。

**影响**：`make_white_line.py` 的聚类、`make_white_line_input.py`、A1 checker、
placement source；需要回归测试，坐标不应变化。

### D-036 — 状态词表

**现状**

- `bank-specs.json`：`draft_frozen_geometry`；
- `XR_GROUP_FROZEN.json`：`frozen_for_now`；
- A1：`accepted_for_geometry`；
- placement/WORKFLOW：`draft` / `frozen_structural` / `verified_selected_rules`。

**选项**

- A. 全部映射到 `a2l/layout/contracts.py` 的 `State`，旧词只作 `legacy_state`。
- B. 新增 `accepted_for_geometry`、`draft_frozen_geometry` 到状态枚举。
- C. 每种 artifact 一套状态机。

**建议**：**A**。一个状态枚举，加 `state_source` / `state_note` / `legacy_state`。

映射建议：

| 旧词 | 新状态 | 说明 |
| --- | --- | --- |
| `draft_frozen_geometry` | `draft` | 几何锁定的草稿；另加 `geometry_locked=true` |
| `frozen_for_now` | `frozen_structural` | 结构冻结，不是 signoff |
| `draft` | `draft` | — |
| `verified_selected_rules` | `verified_selected_rules` | — |
| `accepted_for_geometry` | **不是 State** | 只作 `input_status`，属于 A1 门 |

**影响**：bank-specs、XR_GROUP 记录、placement、ARTIFACTS；checker 可统一校验。

### D-037 — 单器件 bank

**现状**

`NMOS_3X9_BANK`（XM54）和 `PMOS_1X10_BANK`（XM68）只有一个成员，A1
`coverage.bank_singleton` 是 warning。

**选项**

- A. 确认是故意的 singleton，bank-specs 加 `singleton: true` 和原因。
- B. 合并到其他 bank。
- C. 保留 warning。

**建议**：**A，待 owner 确认**。加：

```json
"singleton": true,
"singleton_reason": "unique W/L or role; owner-confirmed"
```

**影响**：bank-specs、white-line input、A1 checker；坐标不变。

## 4. A2 checker 最小检查

A2 checker 只检查结构，不检查几何：

- 每个 device 属于且只属于一个 bank；
- 每个 bank 属于一个 block（DNW1 或 PASS_XM61）；
- 每个 passive/blackbox 属于一个 block；
- ID 唯一、alias 可解析、parent/child 无环；
- 状态合法，旧词有映射；
- singleton 标记与成员数一致；
- `match_group` 与 `bank` 分离，迁移期 `match == bank`；
- source/provenance 可追溯；
- 不检查 overlap/gap/DRC（那是 A3/A4）。

输出：

```text
a2-structure.json
a2-check.json
a2-review-packet.html
```

## 5. A2 候选预检

2026-12-26 已实现 LDO 预检。第 6 节仍约束正式验收。运行以下命令可以复核候选结果。

```bash
python3 tools/check_a2_structure.py --check --strict
```

去掉 `--check` 可重新生成报告。工具先复算 A1、检查签字和锁文件摘要，失败时停止写入。
[候选元数据](../examples/sky130_ldo_01v8/a2-metadata.json) 按原 ID 与签字输入在内存合并。
仅允许 draft、bank 别名、单器件标记和说明。旧稿中的 singleton_reason 含确认字样，
仅作历史注释，不能作为签字。geometry_source 和 primitive_recipe 也仅保留作方案记录。
结构文件的 source 记录输入、bank-specs、候选元数据及 placement 的路径和 SHA-256。
[结构 schema](../schemas/structure.schema.json) 约束输出。报告 JSON 使用
`a2l-structure-check/0.1`，按 errors、warnings、infos 分类，checks 保留完整顺序。

[本地打开审阅页](../examples/sky130_ldo_01v8/a2-review-packet.html) 逐行核对成员。
PASS 仅表示当前结构一致。另跑 `python3 tools/build_placement.py --check` 复核间距与外框。


```text
a2l/layout/structure.py
tools/check_a2_structure.py
schemas/structure.schema.json
examples/sky130_ldo_01v8/a2-structure.json
examples/sky130_ldo_01v8/a2-check.json
examples/sky130_ldo_01v8/a2-review-packet.html
tests/test_a2_preflight.py
```

## 6. 入口 / 出口

**入口**

- A1 `accepted_for_geometry`；
- D-033–D-037 有 owner 答复；
- canonical geometry 方案已选（至少 bank 外框来源确定）。

**出口**

- A2 checker PASS；
- owner 签字；
- 结构契约冻结，A3 可以开始 primitive/bank 几何。

## 7. 需要 owner 批复

1. D-033：接受人类可读 ID + alias registry？
2. D-034：canonical 用 `PASS_XM61`？
3. D-035：接受 `match`=电气、`bank`=版图，迁移期兼容？
4. D-036：接受状态映射，`accepted_for_geometry` 只作 input status？
5. D-037：两个 singleton bank 是否确认？
6. canonical geometry 选 A/B/C/D 哪个（见 `docs/18`）？
