# Problem Record — F-002

[方案 C 实测与复现](../../docs/experiments/ldo-scheme-c/README.md) · LDO 候选已消除 18 条间距警告，原基线保留。

**模块**：SKY130 LDO / white-line placement
**状态**：open
**Owner**：analog + layout
**来源**：placement artifact 独立检查（2026-11-21），`placement-check.json`

## 1. 现象

white-line 的 21 个 box 全部标记为 `draft`，bbox 129.2 × 110.7 µm、利用率 83.6%，
但独立检查发现 **18 对同级 box 的间距低于声明的 `min_gap_um=2.0`**：

- 11 对竖向间距 **0 µm**（边界相接）：`XR4/XC1`、`XR5/XC1`、`XR5/XR6`、
  `NMOS_1X10/XR4` 等；
- 其余为 0.6、0.8、1.2、1.7 µm；其中一对为对角 0.601 µm
  （`NMOS_2X0.5` / `PMOS_1X10`）。

此外 11 个 MOS bank 的几何在 `bank-specs.json` 与 `bank-library.json` 之间不一致
（例：`PMOS_1X7_BANK` 11.68 × 12.20 vs 12.94 × 11.51 µm），见 `P030`。

## 2. 机制

- 已确认：`make_white_line.py` 的 `shelf_pack()` 换行时只累加行高
  （`y += sh["h"]`），`GROUP_GAP=2.0` 只用于同一行内的 `x` 方向；因此行与行之间
  可能相接。短器件所在行的高度由该行最高器件决定，其下方出现 0–1.7 µm 的空隙。
- 候选：0 µm 相接是否真的违规，取决于两个同名/异名 ring 是否允许共享边界；
  `group_gap_um` 的语义（行内 / 所有对象）尚未由 owner 确认。
- 未知：相接的 ring 在 SKY130 上是否等价于一个合法合并的 well/tap；
  是否有金属/AA 跨越该边界。

## 3. 版图动作

没有改动任何坐标。本轮只把现有排布复制为 `placement.json` 并做独立检查，
没有重排、没有改 bank/rule 数值、没有覆盖 white-line 基线。

## 4. 为什么有效/无效

检查本身是有效的：`P010` 从坐标重算间距，不读取生成器写下的
`checks_geometry.block_overlap=false`；`P030` 对比第二份几何来源。
但它只证明“坐标间距小于声明值”，不证明电气或 DRC 后果。

## 5. Guideline 缺口

- 缺的是：rule（gap 语义）+ verification recipe
- 具体缺什么：`group_gap_um` 是否适用于跨行、是否允许 ring 相接、
  共享 ring 的合并条件；
- 应该怎么写：在 `white-line-input.json` 的 `constraints` 中把
  `group_gap_um` 拆成 `row_gap_um` / `column_gap_um`（或声明为“同一行”），
  并在 `placement` 的 rules 中带 provenance；检查器按声明执行。

## 6. 重复问题

- recurrence_of：none
- 同类问题次数：1
- 如果重复：把 gap 语义升级为 rules fixture，并在 bank 检查中复用。

## 7. Patch

| 文件 | 改什么 | 版本 |
| --- | --- | --- |
| `a2l/layout/placement_checks.py` | `P010` 间距检查（已实现） | 0.1 |
| `docs/16-placement-artifact.md` | 记录 0 行距与 canonical 几何问题 | 2026-11-21 |
| `examples/sky130_ldo_01v8/white-line-input.json` | **未改**；gap 语义待 owner 确认 | — |

## 8. 验证

- 证据：`examples/sky130_ldo_01v8/placement/placement-check.json`（18 条 `P010`，
  11 条 `P030`）；`tests/test_layout_placement.py` 覆盖重叠、越界、bbox、间距负例。
- 适用边界：当前 white-line 排布与同口径的 shelf 生成器。
- 未验证项：相接 ring 的工艺后果、共享 ring 规则、metal/AA 跨越。
