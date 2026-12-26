# CURRENT_TASK

## 当前目标与授权

保持 Analog2Layout 为模拟/版图技术交互与早期图形规划工作区。
当前方向：把 bank 图形与规则结构化，让算法求坐标，再由程序检查、AI 解释和人工验收。
不扩展为 GDS 生成、DRC/LVS/PEX signoff 或自动修改原理图的工具。

2026-12-26 用户授权接手、修复、合并并推送 GitHub。保留 A1 签字输入、现有坐标和规则。
[接手前的任务与授权记录](docs/history/current-task-2026-12-26-before-a2.md)

## 当前入口

- [A1 输入验收流程](docs/15-a1-input-acceptance.md) ·
  [一页 review packet](examples/sky130_ldo_01v8/a1-review-packet.html)
- [A2 结构决策卡](docs/17-a2-structure-decisions.md)
- [Canonical geometry 方案](docs/18-canonical-geometry-options.md)
- [A1 验收记录](examples/sky130_ldo_01v8/annotation-acceptance.md) ·
  [input lock](examples/sky130_ldo_01v8/input-lock.json)
- [排布产物（placement artifact）](docs/16-placement-artifact.md)
- [LDO placement 产物](examples/sky130_ldo_01v8/placement/README.md)
- [F-002 跨行间距 0 µm](layout-guideline/07-problems/F-002-placement-row-gap.md)
- [AI + 约束求解讨论与实验总结](docs/13-constraint-packing.md)
- [SKY130 白线检查规则（draft v0.1）](docs/14-sky130-rule-check.md)
- [F-001 AA/poly 非预期重叠](layout-guideline/07-problems/F-001-aa-poly-overlap.md)
- [A0–A5 验收流程](WORKFLOW.md)
- [Decision card](layout-guideline/05-templates/decision-card.md) ·
  [Kernel card](layout-guideline/05-templates/kernel-card.md) ·
  [Review packet](layout-guideline/05-templates/review-packet.md)
- [实测结果与证据](docs/experiments/2026-11-08-packing/RESULTS.md)
- [架构](ARCHITECTURE.md)、[阶段门](WORKFLOW.md)、[决策](DECISIONS.md)
- [LDO 产物状态](examples/sky130_ldo_01v8/ARTIFACTS.md)
- [完整前序任务入口](docs/history/current-task-2026-11-08-before-packing.md)

## 最新验收状态

- A1 于 2026-12-03 签字为 `accepted_for_geometry`。复核 44 项，CONDITIONAL_PASS，
  6 条警告。7 条 review_resolution 均已接受。R/C 电学值不进入 A1。
- [A2 结构预检](examples/sky130_ldo_01v8/a2-check.md)通过，覆盖 41 个器件、12 个 bank、
  5 个无源对象、2 个黑盒和 3 个块。[审阅页](examples/sky130_ldo_01v8/a2-review-packet.html)
  列出成员、别名与单器件标记。A2 尚未签字，A3 未开放。
- placement 仍为 21 个 draft，129.2 × 110.7 µm，利用率 83.63%。18 条 P010 间距警告、
  签字库有 12 条 P030 外框冲突（含 PASS_XM61）。方案 C 已选，候选库 12/12 外框一致，P030 为 0。
  `assembly.ready=false`，G4/G5 暂停。

## 仍生效的项目事实与边界

- LDO 是主目标；SKY130 OP 和 16-MOS class-A 是参考案例。
- NetlistLabel overlay 仍是 PROPOSAL，局部抽样不等于全部批准。
- 12 个 MOS bank 的映射及既有 dummy/ring 选择已记录 owner 确认；
  这不等于全部几何产物已冻结。见 DECISIONS.md D-024 和 LDO matching-review.md。
- DNW1 poly 方向竖直，禁止单个 bank 旋转；sd_mode=shared 有既有确认，
  不自动推广到所有未来阵列。端口及 S/D 连接细节仍待完成。
- XR_GROUP 已结构冻结：40×17、阶梯轮廓、10 个长边 dummy、周边 AA；
  见 [冻结记录](examples/sky130_ldo_01v8/passive-banks/XR_GROUP_FROZEN.md)。
  注意：placement 当前使用 XR4/XR5/XR6 独立 passive 块，不是 XR_GROUP 整体。
- MOS 库、XC1/XC3 仍为草稿；XC1 单元拆分待确认。
- DNW1 studies 是 exploratory；正式装配继续暂停。
- 先批准 golden primitive，再批准单个 bank，之后批量生成。
- `a2l/layout/contracts.py` 与 placement 已存在，但旧 LDO 生成脚本尚未迁移到契约；
  不可宣称已全面遵守单 writer/冻结门。
- A1 是输入门：检查器只出证据，`accepted_for_geometry` 必须由 owner 执行
  `--accept --owner` 写入；已提交的 lock/acceptance/packet 用 `--check` 防过期。
- 不发明 PDK 值；heuristic 与工艺事实分开；不改变原始证据或批准状态。
- 保留既有用户文件。

## 方案 C 实验与下一步

[复现实验及坐标](docs/experiments/ldo-scheme-c/README.md) 已完成，标准库可回放。
候选 12 个 Bank 已机器复核，A1 隔离预演仅 bank_library 变化，未签字。
同级外框至少一个轴间距 2 µm，不共边。新候选 P010 和 P030 均为 0。
XM61 下方为 13688.24 µm²（可行），右侧为 13866.96 µm²（该受限模型最优）。

1. 复核 A2 决策及 XM52/53 单排接触空间差 0.09 µm 的假设，确认是否仅接受规划框。
2. 由 owner 决定间距语义和 PASS 方位。若改尺寸或共享边界，重跑约束求解。
3. 正式切换库需重锁 A1，由 owner 重新签字并复核 A2。G1/G2 未冻结，G4/G5 暂停。

## 待解决

- A1 的追溯适用：docs/15 规定几何生成器在 A1 通过前不得运行，但既有 white-line
  基线早于 A1，且 `verify_ldo --rebuild` 会用同一生成器复算哈希。需要 owner 明确
  "既有基线 grandfather、只拦新增/改版几何"，或暂停重建。当前验证清单按前者执行。
- A1 后续策略待确认，包括 waiver、A1.8 registry、lock 版本及逐条规则分级。
  连接以 annotation.json 为准，结构预检不做连通性验收。
- C 候选在 `out/ldo-scheme-c/`，尚未替换签字库。旧图的局部检查结果不可沿用。
- 跨行间距 0 µm 是否符合工艺/设计意图；共享 ring 与相接边界的规则未定。
- `docs/14` §9 的剩余规则问题：difftap.2、MIM cap、metal/density、NE、owner/reviewer。
- F-001 的具体现象/根因/验证证据，由项目运行中补充。
- placement 尚未覆盖端口、S/D 连接、metal、routing、旋转与共享 ring。
- OR-Tools 目前仅用于独立实验，XR_GROUP、布线、共享环和例外间距尚未纳入。
- 阶梯凹口可否容纳其他对象、各类间距及可接触边界，需要明确规则。
- local-empty 的 any-dimension/area 解释尚未闭合。
- 候选图输出策略、下一面积 benchmark、shared 模式是否推广等旧问题保留在归档；
  不属于当前实验的完成条件。

## 复现

```bash
python3 tools/check_a1_input.py --check
python3 tools/check_a2_structure.py --check --strict
python3 tools/build_placement.py --check
python3 examples/sky130_ldo_01v8/make_bank_library.py
python3 tools/pack_ldo.py --replay
python3 tools/verify_ldo.py --rebuild
```

完整项目验证命令仍以 AGENTS.md 为准；历史面积和测试计数见归档，不作为本轮新测值。
