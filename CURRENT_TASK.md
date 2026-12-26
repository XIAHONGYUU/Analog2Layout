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
  11 条 P030 外框冲突。P030 仅覆盖 well，另有 PASS_XM61 排列冲突。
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

## 下一步

1. Owner review `docs/17` 的 D-033–D-037 与 `docs/18` 的 canonical geometry 方案；
   一次批复，不逐条来回。
2. 按批复校正候选结构并复核，交由 owner 签字。涉及 A1 锁定源的变更须重新验收。
3. 按选定方案处理 canonical geometry：优先 C（共享 primitive + bank-specs 常数），
   重生成 bank-library、扩展 P030 覆盖 pass_bank，并重锁 A1。
4. 由 owner 决定 `group_gap_um` 语义与 `PASS_XM61` 排列；据此处理 F-002 的
   18 条 `P010`。
5. 冻结一个 MOS bank（G1/G2）后，用 placement 的 `state` 体现冻结，验证
   `assembly.ready` 的翻转路径；再按 G3 批量。OR-Tools 仍后置。

## 待解决

- A2 的 D-033–D-037 待 owner 批复；canonical primitive 常数与 `PASS_XM61`
  排列方向待定（`docs/18`）。
- A1 的追溯适用：docs/15 规定几何生成器在 A1 通过前不得运行，但既有 white-line
  基线早于 A1，且 `verify_ldo --rebuild` 会用同一生成器复算哈希。需要 owner 明确
  "既有基线 grandfather、只拦新增/改版几何"，或暂停重建。当前验证清单按前者执行。
- A1 后续策略待确认，包括 waiver、A1.8 registry、lock 版本及逐条规则分级。
  连接以 annotation.json 为准，结构预检不做连通性验收。
- canonical 几何冲突：11 个 bank 在两个来源中尺寸不同，装配前必须统一。
- 跨行间距 0 µm 是否符合工艺/设计意图；共享 ring 与相接边界的规则未定。
- `docs/14` §9 的剩余规则问题：difftap.2、MIM cap、metal/density、NE、owner/reviewer。
- F-001 的具体现象/根因/验证证据，由项目运行中补充。
- placement 尚未覆盖端口、S/D 连接、metal、routing、旋转与共享 ring。
- OR-Tools 接入的 canonical geometry、gap 表、目标函数与 optional 依赖策略待评估。
- 阶梯凹口可否容纳其他对象、各类间距及可接触边界，需要明确规则。
- local-empty 的 any-dimension/area 解释尚未闭合。
- 候选图输出策略、下一面积 benchmark、shared 模式是否推广等旧问题保留在归档；
  不属于当前实验的完成条件。

## 复现

```bash
python3 tools/check_a1_input.py --check
python3 tools/check_a2_structure.py --check --strict
python3 tools/build_placement.py --check
python3 tools/verify_ldo.py --rebuild
```

完整项目验证命令仍以 AGENTS.md 为准；历史面积和测试计数见归档，不作为本轮新测值。
