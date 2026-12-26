# LDO 方案 C 排布实验

2026-12-26，采用 `2b7d6da` 的 LDO 位置、规则和候选库生成器。
[实测记录](runs.json)保留输入摘要、坐标、求解状态和下界。坐标以 DNW1 内边距为原点，
每单位 0.01 µm。所有结果仅供规划，未覆盖布线、电性、共享环、DRC/LVS/PEX。

## 同规则对照

| PASS 位置约束 | 合规分行面积 µm² | CP-SAT 面积 µm² | 下界 µm² | 状态 | 求解秒数 |
| --- | ---: | ---: | ---: | --- | ---: |
| 右侧或下方 | 14364.08 | 13688.24 | 13433.12 | FEASIBLE，下方 | 45.05 |
| 仅右侧 | 14609.68 | 13866.96 | 13866.96 | OPTIMAL | 0.86 |
| 仅下方 | 14364.08 | 13713.59 | 13432.27 | FEASIBLE | 45.04 |

自由选择方向时，面积比同规则分行方案减少 675.84 µm²（4.71%）。原草图 14302.44 µm²
有 18 条 P010，不能作合规算法对照。仅下方的独立限时运行未找回自由运行中的更好解。
两次下方结果都没有最优证明。右侧的最优证明只适用于当前离散模型。
三个场景使用同一组器件，各运行一次，不能据此推断通用性能。

## 模型与限制

- 固定 DNW1 内 11 个 well、5 个无源块、2 个黑盒的大小和朝向。沿用 XR4/5/6 独立框，
  尚未替换为冻结的阶梯 XR_GROUP。PASS_XM61 与 DNW2 刚性平移，子阵列保持 3×2。
- 采用 white-line-input 的 group_gap_um 作为同级框间距，横向或纵向至少 2 µm。
  对角线也要求至少一个轴满足，比分离距离的欧氏检查更保守。不同 Bank 不共边。
  DNW1 四边各留 2 µm，DNW 间至少 8 µm，DNW2 内缩 4 µm，故 PASS 外框距 DNW1 为 4 µm。
  这是实验假设，未经 owner 确认为正式规则。
- 枚举行列两种扫描、输入顺序和高度降序，按 0.1 µm 步长扫描分行容量。取最小合规面积
  作为 CP-SAT 的上界和位置提示。NoOverlap2D 对每个矩形向右、向下扩张一个间距。
  目标为整个外框宽乘高，保留 placement 的 PASS 高度至 0.000001 µm。
- 三组共六个排布由独立检查器复核，均为零错误零警告。另查身份、边距、轴向间距、
  库覆盖、刚性外框与 A2 层级。P031 仍提示全部 draft。OR-Tools 9.15.6755，
  8 workers、seed 0、每次 45 秒上限。并行搜索结果可能变化。回放验证坐标，不重证最优性。

## Bank 验收边界

12 个 Bank 的成员、指宽、阵列、dummy 侧数、核心及外框和图中文字已复核。
A1 隔离预演仅替换 bank_library，44 项、6 警告、CONDITIONAL_PASS，未签字。
原 A1 锁和签字继续覆盖旧库。

NMOS_2X0.5_BANK 的 XM52/XM53 共源 net1、漏端 VX/VY。以仓库 facts 中的 poly.7、
poly.2、licon.1/5/11 做单排接触必要条件筛查。若两侧 dummy 各独占 0.86 µm，
两个 0.5 µm 栅、两个独立漏端各 0.265 µm 和共源接触区 0.28 µm 需要 1.81 µm，
比可用 1.72 µm 多 0.09 µm。该条件不覆盖其他接触和 dummy 方案。
建议按早期外框候选审阅，保留局部尺寸问题。若改外框，需重跑优化。
正式签字和冻结仍由 owner 完成。

## 复现

从仓库根目录执行。前两条只需标准库，后两条用于重新求解。

```bash
python3 examples/sky130_ldo_01v8/make_bank_library.py
python3 tools/pack_ldo.py --replay
python3 -m pip install --target .tools/solver ortools==9.15.6755
PYTHONPATH=.tools/solver python3 tools/pack_ldo.py --seconds 45
```

加 `--side right` 或 `--side below` 可限制方向。查看 `out/ldo-bank-review/review.md`、
`out/ldo-bank-review/a1-review-packet.html` 和 `out/ldo-packing/replay/*/placement.svg`。
求解输出与回放分开，均不会覆盖签字库和原 placement。
