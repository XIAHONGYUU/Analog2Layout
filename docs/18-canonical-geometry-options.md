# Canonical bank geometry — options memo

状态：**proposal**；2026-12-19；目标 `examples/sky130_ldo_01v8`。

## 1. 问题

placement 的 `P030` 目前报告 **11 条 canonical geometry 冲突**：同一个 bank 在
`bank-specs.json` 与 `bank-library.json` 中外框不同。

更严重的是，`P030` 只检查 `box.kind == "well"`，**PASS_XM61 没有被覆盖**；而
它的冲突不是常数差异，是排列方向差异。

## 2. 证据

| bank | bank-specs / placement | bank-library | 差异 |
| --- | --- | --- | --- |
| `PMOS_1X7_BANK` | 11.68 × 12.20 | 12.94 × 11.51 | 宽高都不同 |
| `NMOS_2X0.5_BANK` | 6.04 × 5.20 | 7.81 × 4.86 | 宽高都不同 |
| `NMOS_1X9_BANK` | 23.04 × 31.40 | 24.81 × 29.87 | 宽高都不同 |
| `PASS_XM61` | 84.48 × 107.33 | 103.92 × 31.78 | 排列方向不同 |

`PASS_XM61` 在 placement/bank-specs 中是 3 行 × 2 列的竖向排列；在
bank-library 中是横向 103.92 × 31.78。这不是同一组 primitive 常数能解释的。

## 3. 根因：两套 primitive 配方

### `make_white_line.py`（当前 white-line / placement 基线）

```text
fw = L + PITCH        PITCH = 0.36 µm
fh = W + 0.60
dummy width = dummy_l + PITCH = 0.86 µm
cell spacing = 0
ring = 0.50 / 0.80 µm
```

### `make_bank_library.py`（bank 级示意图）

```text
cw = L + 2×0.30 = L + 0.60
ch = W + 2×0.13 = W + 0.26
SP = 0.27 µm
dummy width = 0.50 + 0.60 = 1.10 µm
ring = 0.50 / 0.80 µm
```

以 `PMOS_1X7_BANK` 为例：

- white-line：core 9.08 × 9.60 → outer 11.68 × 12.20；
- bank-library：core 10.34 × 8.91 → outer 12.94 × 11.51。

两者都用了 ring 0.5/0.8，但 active finger 宽、cell 高、dummy 宽、cell 间距
不同，所以外框不同。

## 4. 选项

| 选项 | 做法 | 坐标变化 | 优点 | 风险 |
| --- | --- | --- | --- | --- |
| **A** | `bank-specs` 作为 canonical，bank-library 改为消费 bank-specs 外框 | 无 | 最快清零 11 条 P030 | bank-library 内部 primitive 可能与外框不自洽 |
| **B** | `bank-library` 作为 canonical，重算 white-line/placement | 有 | bank-library 的 primitive 更接近 DRC-aware 示意 | 面积/坐标变，A1 lock 失效，工作量大 |
| **C（推荐起步）** | 抽共享 primitive 模块，先用 bank-specs/white-line 常数 | 无 | 一个来源、永久消除双 writer、坐标不变 | 需要重构两个生成器 |
| **D** | 共享 primitive 模块，但采用 bank-library 常数 | 有 | 架构最干净，若 bank-library 常数更正确 | 坐标/面积变，需 owner 确认常数 |

## 5. 建议

**先做 C**：

1. 新建 `a2l/layout/primitive.py`，把 `PITCH/SD/EXT/SP/dummy/ring` 常数和
   `outer_size()` 收进去；
2. `make_white_line.py` 与 `make_bank_library.py` 都从它取常数；
3. 第一版采用 **white-line/bank-specs 的常数**，因为它是当前已验收的基线，
   坐标不变；
4. `bank-specs.json` 增加 `geometry_source` / `primitive_recipe` 字段；
5. 重生成 bank-library，使 11 条 P030 归零；
6. 扩展 `P030` 覆盖 `pass_bank`（以及有第二来源的 passive/blackbox）。

**PASS_XM61 单独决策**：它的 84.48×107.33（竖向 3×2）与 103.92×31.78
（横向）不是同一问题。需要 owner 确认哪个排列是设计意图；不能靠改常数解决。

**后续**：如果 owner 确认 bank-library 的 SD/SP/EXT/dummy 口径更接近真实
版图，再把 C 的常数切成 D，并重算 white-line/placement。这是第二次变更，
不是现在这一步。

## 6. 验收测试

- 11 个 MOS bank：`bank-specs.outer_um == bank-library.outer_um`；
- `PASS_XM61` 有显式 `arrangement` 和 canonical 外框；
- `placement-check` 的 `P030 = 0`；
- 新增检查覆盖 `pass_bank`，不再只看 `well`；
- 采用 C 时 white-line bbox/面积不变（129.2 × 110.7 / 14,302.4 µm²）；
- `verify_ldo.py --rebuild` PASS，hash 更新；
- 不宣称 DRC/LVS/PEX。

## 7. 影响与代价

- 采用 A 或 C 都会改变 `bank-library.json` 的 hash；
- `input-lock.json` 里 `bank_library` 是 optional source，hash 变化会让
  `check_a1_input.py --check` 失败，需要重跑 A1 并由 owner 重新签字；
- 采用 B/D 还会改变 white-line/placement 坐标和 A1 lock，代价更大；
- 因此建议 C：只动 bank-library 和共享常数，不动已验收坐标。

## 8. 需要 owner 决定

1. 哪套 primitive 常数是 canonical：white-line（L+0.36、W+0.60、dummy 0.86、
   SP=0）还是 bank-library（L+0.60、W+0.26、dummy 1.10、SP=0.27）？
2. `PASS_XM61` 用竖向 84.48×107.33 还是横向 103.92×31.78？
3. 是否接受 C 作为第一步，并在之后需要时再切 D？
4. 是否同意扩展 `P030` 覆盖 `pass_bank` / passive / blackbox？

## 9. 实现草图（批准后）

```text
a2l/layout/primitive.py
  MOSPrimitive = namedtuple(... PITCH, SD, EXT, SP, DUMMY_L, ...)
  outer_size(L, W, rows, cols, dummy_sides, ring_w, ring_gap)

make_white_line.py       import primitive
make_bank_library.py     import primitive; consume bank-specs outer
bank-specs.json          add geometry_source / primitive_recipe
placement_checks.py      P030 covers pass_bank + optional second sources
tests/test_canonical_geometry.py
```
