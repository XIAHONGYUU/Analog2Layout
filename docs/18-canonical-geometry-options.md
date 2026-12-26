# Canonical bank geometry — options memo

[方案 C 实测与复现](experiments/ldo-scheme-c/README.md) · LDO 候选已消除 18 条间距警告，原基线保留。

2026-12-26 已选 C，候选库通过外框复核。目标为 `examples/sky130_ldo_01v8`。

## 1. 复现与边界

```bash
python3 examples/sky130_ldo_01v8/make_bank_library.py
python3 tools/build_placement.py --check --library out/ldo-scheme-c/bank-library.json
```

第一条命令检查 A1，输出到 `out/ldo-scheme-c/`，保留签字版 `banks/`。
候选 JSON 沿用原库的列表形式，PASS_XM61 增加 arrangement，W 为折算后的单指宽度。
共享公式在 [primitive.py](../a2l/layout/primitive.py)，原始常数取自 white-line-input 的 rules，
高度余量 0.60 µm 沿用白线估算。普通阵列的宽为列数乘单指宽再加两侧 dummy 总宽，
高度为行数乘单指高。外框两侧各加 ring 宽度和 gap。示意接触孔不代表规则验证。

| 同一 placement | P030 外框冲突 | P010 间距警告 |
| --- | ---: | ---: |
| A1 签字库，扩大检查范围后 | 12 | 18 |
| C 候选库 | 0 | 18 |

12 个 bank 逐项复算并核对 bank-specs、placement。白线图、manifest 和 placement 坐标保持原哈希。
P030 也支持具有第二来源的 passive 和 blackbox，本次 MOS 库不含这两类对象。

## 2. 证据

| bank | bank-specs / placement / C | 旧 bank-library | 差异 |
| --- | --- | --- | --- |
| `PMOS_1X7_BANK` | 11.68 × 12.20 | 12.94 × 11.51 | 宽高都不同 |
| `NMOS_2X0.5_BANK` | 6.04 × 5.20 | 7.81 × 4.86 | 宽高都不同 |
| `NMOS_1X9_BANK` | 23.04 × 31.40 | 24.81 × 29.87 | 宽高都不同 |
| `PASS_XM61` | 84.48 × 107.33 | 103.92 × 31.78 | 指宽与外框计算不同 |

更正原提案的方向判断。旧脚本的 divmod(k, 2) 同样是 3 行 × 2 列。
旧库用原始 W=5 µm 和普通 ring 参数。白线把 5000 µm 总宽分到 6 × 34 指，
每指约 24.5098 µm。各子块核心为 29.24 × 25.1098 µm。相邻核心之间留两份 gap 和
一份共享环宽，外围再加 DNW 边距与外圈，得到 84.48 × 107.3294 µm。
现有排列沿用 bank-specs，未另行旋转。

## 3. 根因：两套 primitive 配方

### `make_white_line.py`（当前 white-line / placement 基线）

```text
fw = L + PITCH        PITCH = 0.36 µm
fh = W + 0.60
dummy width = dummy_l + PITCH = 0.86 µm
cell spacing = 0
ring = 0.50 / 0.80 µm
```

### 旧版 `make_bank_library.py`（bank 级示意图）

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

## 5. 正式替换前

- 候选沿用 A2 元数据中的 white-line-v1 标识，未向已签字的 bank-specs 追加字段。
- 先复核 A2 决策和一个代表性 bank。原 NMOS_2X0.5 的局部规则检查不自动适用于新图。
- 替换 banks/bank-library.json 会改变 A1 锁定源。正式切换时需重建相关报告和锁，
  由 owner 重新签字，再更新依赖它的验收产物。
- 18 个 P010 留给间距策略决策。当前结果不代表装配批准、面积优化或 DRC/LVS/PEX。
