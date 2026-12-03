# A1 — 输入验收固定流程

状态：**v0.2；2026-12-03 实现 checker / lock / packet；目标 `examples/sky130_ldo_01v8`**。
首轮结果：`CONDITIONAL_PASS`；2026-12-03 owner 回答 Batch 2 后仍为
**`CONDITIONAL_PASS`（44 checks / 0 blocking / 6 warnings）**，
并已签字 `accepted_for_geometry`（D-032 代录，basis 记录在 `signed_by`）。

A1 是 A0 准备阶段之后、任何白线几何生成之前的硬门。它回答：

> 这份标注网表和配套输入，是否足够完整、可追溯、可批准，可以进入结构/几何阶段？

A1 **不生成白线图**。`make_white_line.py`、`make_bank_library.py` 等几何生成器
在 A1 通过前不得运行。

## 1. 定位

旧流程是：

```text
overlay
→ make_white_line_input.py
→ white-line-input.json
→ make_white_line.py
```

A1 在中间插入：

```text
source lock
→ parse + coverage
→ decision / unknown ledger
→ contract build
→ independent checks
→ HTML review packet
→ owner acceptance
→ 才允许 A2/A3 几何
```

## 2. 入口条件

- A0 已接受：`docs/14-sky130-rule-check.md`、D-029/D-030、decision/kernel/review 模板。
- 目标明确：`examples/sky130_ldo_01v8`。
- 输入齐全：raw netlist、overlay、`white-line-input.json`、bank map、rule pack。
- 没有生成任何 A1 阶段的白线几何。
- owner 可参加 A1 阶段门。

缺任何一项：A1 状态 `BLOCKED`。

## 3. 固定步骤

| 步骤 | 目的 | 产物 | 门 |
| --- | --- | --- | --- |
| **A1.1 Source lock** | 锁定来源与版本 | `input-lock.json` | 所有源文件/hash/版本已记录 |
| **A1.2 解析与结构校验** | 网表可解析、参数合法 | parse report | 0 error |
| **A1.3 语义覆盖** | role/match/group/bank/passive/blackbox 完整 | coverage matrix | 100% 覆盖，或 owner 批准的 unknown |
| **A1.4 决策/假设/未知** | 非事实选择显式化 | D/A/U 记录 | 无 blocking unknown |
| **A1.5 输入契约归一化** | 生成/刷新 `white-line-input.json` | schema-valid input | schema PASS |
| **A1.6 独立验收检查** | 不依赖生成器重新核对 | `annotation-acceptance.json` | 无 FAIL |
| **A1.7 一页 HTML packet** | owner 一次看完 | `a1-review-packet.html` | owner 可评审 |
| **A1.8 Owner acceptance** | 阶段门 | `input_status=accepted_for_geometry` | owner 签字 |
| **A1.9 变更控制** | 输入变了就重跑 | 新 lock/version | 不允许静默改输入 |

### A1.1 Source lock

记录：

- raw netlist：`ldo.sp` 路径 + sha256；
- overlay：`netlistlabel-overlay/ldo.annotated.sp` 路径 + sha256 + status；
- `white-line-input.json` hash；
- bank map / owner decision IDs；
- rule pack：路径、版本、hash；
- PDK facts：`pdk/sky130/facts.json` + hash；
- owner、date、A1 status。

### A1.2 解析与结构校验

- 网表可解析，器件名唯一；
- W/L/nf/m 为正数，`fingers = nf × m`；
- 单位统一为 µm；
- device type 来自 model（`pfet`/`nfet`），不是名字；
- passives/blackboxes 可识别；
- ideal source、testbench load、supply 等非布局器件被排除或标记；
- 不支持的语法显式报错。

### A1.3 语义覆盖

- 每个器件有 role；`unknown` 必须显式且 owner 接受；
- match group 与 functional group 分开；
- 每个器件属于且只属于一个 group；
- 每个 MOS 属于且只属于一个 bank；
- 单器件 bank 必须显式标 singleton；
- edge switch、dummy sides、`sd_mode`、well、ring、DNW class 明确；
- passive 的 type/footprint/ring/DNW/status 明确；
- blackbox 的 footprint/status/ports 明确，或标 placeholder；
- bank map 与 owner decision 一致。

LDO 预期基线：

```text
41 MOS
12 bank clusters
5 passives
2 blackboxes
9 groups
```

### A1.4 决策 / 假设 / 未知

- 每个非事实选择 → `D-xxx` 决策卡；
- 每个暂时假设 → `A-xxx`；
- 每个未定项 → `U-xxx`，带 owner、blocking 标志、验证计划；
- 特别检查 `make_white_line_input.py` 中的硬编码 owner 决策（bank map、
  no-dummy、edge switch、sd_mode、电阻折叠等）是否能追溯到 D-xxx。
- 生成器里有、账本里没有的选择，A1 不能通过。

### A1.5 输入契约归一化

生成/刷新 `white-line-input.json`，但不生成几何。至少包含：

- `devices`、`groups`、`passives`、`blackboxes`；
- `rules`（source/version）；
- `constraints`、`priorities`；
- `semantic_source`（overlay、hash、status、review）；
- `unknowns`、`assumptions`。

### A1.6 独立验收检查

A1 checker 不能复用 `make_white_line_input.py` 的推导逻辑。至少检查：

- 器件数量、bank 数量、passive/blackbox 数量；
- group 覆盖唯一性；
- bank map 完整性；
- W/L/nf/m/fingers 一致性；
- model type vs well；
- passive/blackbox 状态；
- unknown/assumption 是否在账本；
- rule pack 与 heuristic 是否分开；
- source hash 匹配；
- 是否误把 testbench/ideal source 放进布局。

输出 `annotation-acceptance.json`：

```json
{
  "stage": "A1",
  "input_status": "accepted_for_geometry | rejected",
  "checks": [
    {"id": "coverage.devices", "status": "PASS | FAIL | WARN | WAIVED", "evidence": "..."}
  ],
  "unknowns": ["U-001"],
  "waivers": []
}
```

### A1.7 一页 HTML packet

内容固定：

- A1、目标、日期、owner；
- 待决：accept / conditional accept / reject；
- 推荐结论；
- source identity + hashes；
- 覆盖表（41 MOS / 12 banks / 5 passives / 2 blackboxes / 9 groups）；
- 状态表（proposal / sampled / confirmed / placeholder）；
- blocking / non-blocking 清单；
- decision cards（D-xxx）；
- unknowns/assumptions（U/A-xxx）；
- 签字区。

模板：`layout-guideline/05-templates/review-packet.md`。

### A1.8 Owner acceptance

- `input_status = accepted_for_geometry`；
- 记录 owner、日期、basis、hash、open items；
- 写入 `ARTIFACTS.md` 或 input registry；
- 只有这个状态，A2/A3 才能开始。

2026-12-03 owner 授权（D-032）：owner 在会话中明确确认后，agent 可以代录
签字（`--accept --owner <label> --basis <确认来源>`）。签名是**记录动作**，不是
工程批准：检查器仍只出 PASS/FAIL，agent 不得把 FAIL 签成通过，也不得在未确认时签。

拒绝则记录原因，回 A1.2–A1.5，新版本，不覆盖旧 lock。

### A1.9 变更控制

以下任一变化触发 A1 重跑：

- raw netlist；
- overlay/annotation；
- bank map / owner decision；
- rule pack / PDK facts；
- passive/blackbox footprint；
- port/connectivity 约定。

几何不能用来补输入的洞。

## 4. 阶段状态

| 状态 | 含义 | 下一步 |
| --- | --- | --- |
| `PASS` | 所有 blocking 检查通过，无 blocking unknown | owner 签字后进 A2 |
| `CONDITIONAL_PASS` | blocking 通过，但有非 blocking unknown/waiver | owner 明确接受条件后进 A2 |
| `FAIL` | 有 blocking 检查失败 | 修输入，重跑 A1 |
| `BLOCKED` | 缺源文件、缺 owner 决策、无法检查 | 补输入/补决策 |

## 5. 出口条件

- [ ] `input-lock.json` 完整，source hash 匹配；
- [ ] 网表解析 0 error；
- [ ] 器件 role 覆盖 100%，或 unknown 已 owner 明确接受；
- [ ] 每个器件属于且只属于一个 group；
- [ ] 每个 MOS 属于且只属于一个 bank；
- [ ] bank map 与 owner decision 一致；
- [ ] passive/blackbox footprint/status 明确；
- [ ] 无 blocking unknown；
- [ ] `white-line-input.json` schema PASS；
- [ ] 独立 A1 checker 无 FAIL；
- [ ] 一页 HTML packet 已生成；
- [ ] owner 已签字；
- [ ] 写入 registry，状态 `accepted_for_geometry`。

## 6. Blocking / non-blocking

### 6.1 LDO 首轮 blocking

- 网表无法解析；
- 器件名重复；
- W/L/nf/m 非法，或 `fingers != nf × m`；
- 器件没有 role，且 owner 没有明确接受 `unknown`；
- 器件不在任何 group；
- MOS 不在任何 bank，或 bank map 与 owner decision 冲突；
- passive/blackbox 完全没有 footprint 或 status；
- source hash 不匹配；
- rule pack / PDK facts 缺失。

### 6.2 LDO 首轮 non-blocking（需记录）

- overlay 仍是 `PROPOSAL`、sampled review；
- ports / S-D 连接仍 pending；
- x1/x2 是 5×5 placeholder；
- passive 值未知；
- XC1/XC3 仍是 draft；
- `output_outer` 是 soft；
- local-empty 解释未闭合。

这些不阻止 A1，但必须在 packet 里出现，并在 A3/A4/A5 继续跟踪。

## 7. 固定记录

```text
examples/sky130_ldo_01v8/input-lock.json
examples/sky130_ldo_01v8/annotation-acceptance.json
examples/sky130_ldo_01v8/annotation-acceptance.md
examples/sky130_ldo_01v8/a1-review-packet.html
examples/sky130_ldo_01v8/white-line-input.json   （刷新，但不是几何）
```

packet 与验收记录放在同一目录，便于 owner 评审和版本化；早期草稿曾放在
`out/`，但那里不进入 Git，评审证据会丢。

## 8. 角色

| 角色 | 做什么 | 不能做什么 |
| --- | --- | --- |
| Subagent | source lock、解析、覆盖检查、报告/packet | 不能批准阶段门 |
| Independent checker | 独立核对，不复用 builder | 不能改输入 |
| Owner | 批 role/match/group/bank map、blocking unknown、A1 gate | 不能跳过 A1 直接看几何 |
| Geometry generator | A1 通过后运行 | A1 阶段不得运行 |

## 9. LDO 首轮 runbook

1. 锁定 `ldo.sp`、overlay、`white-line-input.json`、`bank-specs.json`、
   `matching-review.md`、rule pack。
2. 跑 `python3 -m a2l validate examples/sky130_ldo_01v8/ldo.annotated.sp --require-known-roles`。
3. 对比 `white-line-input.json` 的预期计数：41 MOS / 12 banks / 5 passives /
   2 blackboxes / 9 groups。
4. 对照 `matching-review.md` 和 D-024，检查 12 个 bank map。
5. 标出所有 status：proposal / sampled / confirmed / placeholder。
6. 列出 unknowns/assumptions，分 blocking / non-blocking。
7. 跑独立 A1 checker。
8. 生成 `annotation-acceptance.json` 和 A1 HTML packet。
9. Owner review；PASS/CONDITIONAL_PASS 后进入 A2。

## 10. 实现（2026-12-03）

| 组件 | 位置 | 说明 |
| --- | --- | --- |
| 核心检查 | `a2l/a1.py` | 纯函数 `evaluate()`；解析 overlay、比对契约、生成报告 |
| CLI | `tools/check_a1_input.py` | `--check` 复算并比对已提交产物；`--strict` 让 warning 也失败 |
| lock schema | `schemas/input_lock.schema.json` | 源文件 / hash / 必选标记 |
| 测试 | `tests/test_a1_input.py` | 53 个：真目标 + 负例 + packet 转义 + 产物漂移检测 |

```bash
python3 tools/check_a1_input.py            # 重写 lock/acceptance/packet
python3 tools/check_a1_input.py --check    # 只校验产物是否过期（CI 用）
python3 tools/check_a1_input.py --strict   # warning 也算失败
python3 tools/check_a1_input.py --accept --owner <name>   # owner 签字，A1.8
```

设计约束：

- 检查器不 import `make_white_line_input.py`，避免复用生成器的推导逻辑；
- 设备类型取自 model（`pfet`/`nfet`），不取自实例名；
- 预期计数是 A1 基线常量，输入有意变化时必须同时改 `docs/15` 与 `a2l/a1.py`；
- 检查器只能判 `FAIL`/`rejected`；`accepted_for_geometry` 必须由 owner 用
  `--accept --owner` 写入，`signed_by` 记录 owner、日期、lock hash 与开放项；
- 第一轮 44 checks / 6 条 warning：4 条是 §6.2 已登记的 non-blocking 状态
  （overlay PROPOSAL、x1/x2 placeholder、passive draft、ports pending），
  3 条是账本问题（review_queue 待决、单器件 bank 未标 singleton、rules 无逐条 grade）；
  均不 blocking。
- `--check` 会重渲染 packet 与 markdown 再比对，不只比 JSON；
  代码/模板改动导致的漂移也会失败。CI 有独立步骤。

A 档补强（同日，42 checks）：检查器不再只验证“契约自洽”，还做交叉核对：

| 检查 | 内容 |
| --- | --- |
| `parse.raw_netlist` | 解析 `ldo.sp` 并与 overlay 比器件集合和 W/L/nf/m |
| `parse.passive_devices` | 源里的非 MOS 器件必须落在 passives/blackboxes |
| `parse.source_lines` | 每个实体的 `source_line` 必须指向含该名字的实例行 |
| `coverage.semantics_source` | 契约的 role/group 必须等于 overlay |
| `coverage.match_group` | overlay 的功能 match token 必须原样进入 `match_group` |
| `coverage.banks` | 同名 bank 的成员集合必须等于 bank-specs（不只比键名） |
| `ports.coverage` | 8 个模块端口必须进入契约，name/direction 一致 |
| `source.annotation_hash` / `source.eval_hash` | `semantic_source` 里的 hash 必须等于锁定的 annotation/eval |
| `review.queue` | 源 review_queue 的每一项都必须在 `review_resolution` 有结论 |
| `ledger.decisions` | `decision_refs` 的 D-xxx 必须存在于 `DECISIONS.md` |

契约随之升到 v1.1：新增 `ports`、`match_group`、passive/blackbox `terminals`、
`decision_refs`、`review_resolution`，`unknowns` 必须是结构化对象。
A1 lock 从 9 个源扩到 12 个（含 `annotation.json`、`eval/eval.json`、`provenance.json`）。

## 11. 首轮发现

`CONDITIONAL_PASS`，0 blocking、9 warnings。除 §6.2 已登记的状态外，checker 额外
暴露了五件事：

1. `match=` 在契约里实际存的是 **bank key**：14 个与 overlay 的功能 match group
   不同，27 个是 overlay 没有而契约新增的；功能 match 目前只存在于 overlay。
2. `NMOS_5X0.5_BANK` 在 `white-line-input.json` 与 bank-specs 的 `PASS_XM61`
   是同一组器件的两个键名；checker 按成员集合识别为 alias 并放行，但两个契约
   应统一命名。
3. 契约的 `unknowns` 是 4 条散文，没有 U-id/owner/blocking/验证计划；`D-xxx`
   引用为零。A1.4 要求显式账本，当前只做到“记录”，没做到“可追踪”。
4. `rules` 只有 source/source_version，没有逐条 grade；ring/pass_ring 等
   heuristic 与 PDK 事实仍混在同一对象里（D-021）。
5. `NMOS_3X9_BANK`、`PMOS_1X10_BANK` 是单器件 bank，但 bank-specs 没有
   `singleton` 标记；A1.3 要求显式。

### Batch 1 收口（2026-12-03）

已解决：

- 8 个模块端口、16 个功能 match token、5 个 passive/2 个 blackbox 的
  `terminals` 已进入契约，并由 overlay 交叉核对；
- `unknowns` 改为 U-001–U-004 结构化对象（owner/blocking/verification）；
- `decision_refs` 挂 D-021/D-023/D-024，checker 校验 D 号存在；
- `review_queue` 的 7 项逐条进入 `review_resolution`（当前全部 `pending`）；
- `annotation.json`、`eval/eval.json`、`provenance.json` 进入 A1 lock；
- R/XC 行无法被 SPICE 解析的漏洞，用 `source_line` 校验补上。

Batch 2（2026-12-03 owner 回答）：

- 连接关系 **只保留在 `annotation.json`**（D5=A），契约只引用，不复制；
- 7 条 `review_resolution` 全部 `accepted`：4 个 MOS 由 owner 确认工具判断，
  2 个电容按“版图只用 footprint/面积”处理，`VERR` 定为 reference；
- R/C 电学值 **不进入 A1**（owner：不影响版图与面积），U-002 关闭为
  “not modelled: layout uses footprint/area only”；
- 单器件 bank 的 `singleton` 标记（A2 结构）与 `rules` 逐条 grade 仍开放，
  但不 blocking A1。

## 12. 待确认

- overlay 仍是 PROPOSAL/sampled review 时，A1 是否允许 `accepted_for_geometry`？
  建议：允许，但 `semantic_status` 与 `input_status` 分开记录。
- ports / S-D 在 A1 是否必须完成？
  建议：允许显式 deferred，但标 blocking for routing/assembly。
- A1 的 blocking 清单是否按 §6.1 执行？
- A1 packet 字段是否按 §A1.7 固定？
- 既有 white-line 基线（2026-11-04）早于 A1：是否 grandfather 它，允许
  `verify_ldo.py --rebuild` 继续用同一生成器复算哈希，只把新增/改版几何拦在
  A1 之后？建议 grandfather；否则验证清单与 A1 门互相矛盾。
