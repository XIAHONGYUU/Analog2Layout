# 排布产物（placement artifact）

日期：2026-11-21。状态：**draft 候选**；不是 DRC/LVS/PEX，也不是装配基线。
产物目录：[`examples/sky130_ldo_01v8/placement/`](../examples/sky130_ldo_01v8/placement/)。

## 1. 为什么现在做

LDO 的“最佳排布”其实已经存在：`white-line-manifest.json` 里有 12 个 bank、
pass bank、passive、blackbox 和两个 DNW 的坐标，bbox 129.2 × 110.7 µm、
利用率 83.6%。但它一直是**图 + 生成脚本的副产物**：

- `a2l build` 的 floorplan 草图仍是角色条带：605.6 × 104.0 µm、利用率 14.0%；
- 旧脚本把“排布”和“检查”写在同一个生成器里，无法独立复核；
- 下游（装配、可视化、对比）没有稳定的机器可读输入。

本产物的目标只有一个：**把已有最佳排布固化成可检查、可渲染、可版本化的数据**。
它不是新的排布算法，也不改变任何坐标或 bank/rule 数值。

## 2. 产物内容

`placement.json` 描述 21 个 box：

| kind | 数量 | 含义 |
| --- | ---: | --- |
| `well` | 11 | MOS bank 的 well 外框（成员来自 `device_clusters`） |
| `passive` | 5 | XR4 / XR5 / XR6 / XC1 / XC3 |
| `blackbox` | 2 | x1 / x2 控制占位块 |
| `dnw` | 2 | DNW1 与 XM61 的 DNW2 |
| `pass_bank` | 1 | XM61 pass bank 外框（含 guard） |

父子关系：

```text
DNW1            (top)   放置 18 个 bank/passive/blackbox
PASS_XM61       (top)   XM61 外框，含 4 µm guard
└── DNW2                XM61 的 DNW 区，父级 inset = guard
```

`placement.json` 的字段：

| 字段 | 说明 |
| --- | --- |
| `format` / `units` / `grid_um` | `a2l-placement/0.1`、µm、1e-6 网格 |
| `source` | 来源 kind/path/sha256；坐标为复制，不重排 |
| `boxes[]` | `id, kind, role, group, parent, x, y, w, h, state, well, members, geometry_source` |
| `rules` | `min_gap_um`、`dnw_gap_um`、`guard_um` 及 provenance |
| `metrics` | bbox、面积、effective、利用率、cell 外框和、box 统计 |
| `assembly` | G4/G5 门：`ready` 与 `blocked_by` |
| `open_items` | 未闭合的工程问题 |

所有坐标按 1e-6 µm 量化；`state` 使用 [`a2l/layout/contracts.py`](../a2l/layout/contracts.py)
的五个状态。当前 21 个 box 全部是 `draft`。JSON Schema：
[`schemas/placement.schema.json`](../schemas/placement.schema.json)、
[`schemas/placement_check.schema.json`](../schemas/placement_check.schema.json)。

## 3. 三个消费者，一份数据

| 文件 | 职责 | 不做什么 |
| --- | --- | --- |
| [`a2l/layout/placement.py`](../a2l/layout/placement.py) | schema、父子关系、指标、white-line 适配器 | 不重排、不冻结 |
| [`a2l/layout/placement_checks.py`](../a2l/layout/placement_checks.py) | 独立几何/规则检查（不信任生成器布尔值） | 不改数据 |
| [`a2l/layout/placement_svg.py`](../a2l/layout/placement_svg.py) | 只读坐标渲染 SVG | 不加几何 |

入口：

```bash
python3 tools/build_placement.py            # 生成 placement/* 并检查
python3 tools/build_placement.py --check    # 只检查、不写文件
python3 tools/build_placement.py --strict   # warning 也算失败
python3 tools/verify_ldo.py --rebuild       # 重建 + 哈希校验（含 placement）
```

## 4. 检查项

| code | 级别 | 检查 |
| --- | --- | --- |
| `P000` | error | schema（format/units/grid/kind/state/父子存在/无环） |
| `P001` | error | 重复 id |
| `P002` | error | 非有限或非正尺寸 |
| `P003` | error | 未知 parent |
| `P004` | error | 子框不在父框内 |
| `P005` | error | 同级 box 真重叠（面积 > 1e-9 µm²） |
| `P010` | warning | 同级间距低于声明的 `min_gap_um` |
| `P011` | warning | DNW 间距低于声明的 `dnw_gap_um` |
| `P012` | warning | 子区域相对父区域的 inset 低于声明的 `guard_um` |
| `P020` | error | 声明 bbox 与坐标重算的包络不一致 |
| `P021` | error | 面积、利用率或占用面积与坐标重算不一致 |
| `P030` | warning | 外框与第二来源不一致。well 优先按 group 匹配，其余 pass_bank、passive、blackbox 按 ID 匹配 |
| `P031` | info | 仍有未冻结 box，装配保持阻塞 |

`P000`–`P021` 由坐标重算；`P030` 对比第二份几何来源；没有任何检查读取生成器写下的
`checks.*` 布尔值。

## 5. 签字输入的检查结果（2026-12-26）

`placement-check.json`：**PASS**，0 error / 30 warning / 1 info。

两个真实发现：

1. **跨行间距为 0**（18 条 `P010`）。white-line 的 shelf 换行只累加行高，
   `group_gap_um=2.0` 只作用于同一行；因此 11 对 box 边界相接，另有 0.6–1.7 µm
   的竖向/对角间距。83.6% 的利用率建立在这个前提上，是否可接受需要 owner 决定。
2. **canonical 几何未统一**（12 条 `P030`，含 11 个 well 和 PASS_XM61）。例：`PMOS_1X7_BANK` 在 placement
   （`bank-specs` 口径）是 11.68 × 12.20 µm，在 `bank-library.json` 是
   12.94 × 11.51 µm。装配前必须确定唯一几何来源。

另有 1 条 `P031`：21/21 box 仍是 `draft`，G4/G5 不允许进入装配。

## 6. 与阶段门的关系

```text
white-line-manifest.json   L0/L1 现有输入（draft）
        │  adapter（复制坐标，不改几何）
        ▼
placement.json             L2 一等数据（draft）
        ├── placement_checks.py   L4 独立检查
        └── placement_svg.py      L3 渲染
        ▼
装配（G5）                 仍被阻塞：box 未冻结 + 几何冲突未解决
```

适配器是**迁移步骤**，不是长期权威。正式装配层应从冻结宏块读取几何；届时
placement 只保留坐标和关系，不复制宏块内部细节。XM61 的 6 个 sub-bank 因此
不展开，内部结构仍归 `white-line-manifest.json` 所有。

## 7. 不宣称

- 不是 DRC/LVS/PEX，也不是 signoff；
- 不是最终装配，不改变 white-line 基线或任何 bank/rule 数值；
- 0 µm 相接不等于电气/工艺合法，检查只覆盖本页列出的规则；
- `effective_um2` 沿用 white-line 口径，不是重新计算的面积模型；
- 未覆盖端口、S/D 连接、metal、routing、共享 ring 与旋转。

## 8. 复现与哈希

```bash
python3 tools/verify_ldo.py --rebuild
```

`artifact-lock.json` 记录 `placement.json`、`placement.svg`、
`placement-check.json/md` 的 sha256；`verify_ldo.py` 同时检查：

- placement 与 white-line manifest 的 bbox 一致；
- `source.sha256` 等于当前 manifest 哈希（防止 stale）；
- 21 个 box、全部 `draft`、`assembly.ready=false`；
- 检查报告 `ok=true`。

## 9. 开放项

- canonical 几何：`bank-specs.json` 与 `bank-library.json` 必须先统一；
- `group_gap_um` 是否适用于跨行/所有对象，需要 owner 决策；
- MOS bank（除 `XR_GROUP`）与 XC1/XC3 冻结后才能进入装配；
- 端口、S/D 连接、metal 与 routing 属于后续阶段；
- OR-Tools/CP-SAT 只在这份 canonical 输入稳定后才作为可选后端接入，
  当前不新增依赖、不进 CLI。
