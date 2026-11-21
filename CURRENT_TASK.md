# CURRENT_TASK

## 当前目标与授权

保持 Analog2Layout 为模拟/版图技术交互与早期图形规划工作区。
当前方向：把 bank 图形与规则结构化，让算法求坐标，再由程序检查、AI 解释和人工验收。
不扩展为 GDS 生成、DRC/LVS/PEX signoff 或自动修改原理图的工具。

2026-11-08 授权：整理讨论和实验、更新顶层文档、提交并推送 GitHub。
2026-11-09 授权：完成 11-08 批次收尾并提交；评估 OR-Tools 与项目的结合方式。
2026-11-09 方向确认：目标 LDO 为 `examples/sky130_ldo_01v8`；接受 SKY130 规则分级/waiver；
A0–A5 暂定；review packet 用 HTML；检查文档可进入公开仓库。
2026-11-21 方向确认：把现有电路结构的最佳排布做成一等数据产物（placement），
用独立检查器复核；不新增运行依赖、不进 CLI、不修改 bank/rule 数值。

## 当前入口

- [排布产物（placement artifact）](docs/16-placement-artifact.md)
- [LDO placement 产物](examples/sky130_ldo_01v8/placement/README.md)
- [F-002 跨行间距 0 µm](layout-guideline/07-problems/F-002-placement-row-gap.md)
- [AI + 约束求解讨论与实验总结](docs/13-constraint-packing.md)
- [SKY130 白线检查规则（draft v0.1）](docs/14-sky130-rule-check.md)
- [A1 输入验收固定流程](docs/15-a1-input-acceptance.md)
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

- 2026-11-08 文档/实验批次已提交为 30ca477；2026-11-09 收尾提交补齐打包、决策与文档状态。
- 2026-11-09 建立 A0 准备包；owner 接受规则分级/waiver，A0–A5 暂定；不替代 DRC。
- 2026-11-09 A0 视为通过；A1 输入验收固定流程归档到 `docs/15-a1-input-acceptance.md`。
- 2026-11-21 完成 placement 一等化：`placement.json`（21 个 box）、独立 checker、
  只读 SVG 渲染器、`tools/build_placement.py` 与哈希锁。
  - 现有最佳排布：bbox 129.2 × 110.7 µm、14 302.4 µm²、利用率 83.63%、AR 1.17；
  - 检查：**PASS**，0 error / 29 warning / 1 info；
  - 29 条 warning 是两个真实发现：18 条跨行/对角间距低于声明的 2.0 µm（F-002），
    11 条 `bank-specs` 与 `bank-library` 的 canonical 几何冲突；
  - 21/21 box 仍为 `draft`，`assembly.ready=false`，G4/G5 继续阻塞；
  - 未改 white-line 坐标、未改 bank/rule 数值、未新增依赖或 CLI。
- 本轮发布检查：106 个 unittest 通过；`tools/verify_ldo.py --rebuild` PASS（含
  placement 的确定性重建与哈希）；AGENTS.md 的七条 CLI 命令此前校验仍有效。
- 仅完成独立合成实验：8 矩形、关系约束、阶梯形三个案例（OR-Tools 仍未接入）。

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
- 不发明 PDK 值；heuristic 与工艺事实分开；不改变原始证据或批准状态。
- 保留既有用户文件。本轮开始已有四张 white-line-v20261104-*.png 未跟踪，
  不纳入本次讨论/实验提交。

## 下一步

1. 确定 canonical bank 几何：在 `bank-specs.json` 与 `bank-library.json` 之间选定唯一来源，
   重跑 placement 并消除 11 条 `P030`。
2. 由 owner 决定 `group_gap_um` 的语义（仅同行，还是所有相邻对象）；据此更新
   `white-line-input.json` 的 constraints 与 placement rules，处理 F-002 的 18 条 `P010`。
3. 冻结一个 MOS bank（G1/G2）后，用 placement 的 `state` 体现冻结，验证
   `assembly.ready` 的翻转路径；再按 G3 批量。
4. 完成 A1 固定件：`tools/check_a1_input.py`、`input-lock` schema、A1 HTML packet generator。
5. OR-Tools/placement 求解仍后置；先完成 A1/A2 与 canonical geometry。

## 待解决

- canonical 几何冲突：11 个 bank 在两个来源中尺寸不同，装配前必须统一。
- 跨行间距 0 µm 是否符合工艺/设计意图；共享 ring 与相接边界的规则未定。
- `docs/14` §9 的剩余规则问题：difftap.2、MIM cap、metal/density、NE、owner/reviewer。
- F-001 的具体现象/根因/验证证据，由项目运行中补充。
- A1 checker / input-lock / HTML packet 尚未实现；A1 输入验收尚未开始。
- placement 尚未覆盖端口、S/D 连接、metal、routing、旋转与共享 ring。
- OR-Tools 接入的 canonical geometry、gap 表、目标函数与 optional 依赖策略待评估。
- 阶梯凹口可否容纳其他对象、各类间距及可接触边界，需要明确规则。
- local-empty 的 any-dimension/area 解释尚未闭合。
- 候选图输出策略、下一面积 benchmark、shared 模式是否推广等旧问题保留在归档；
  不属于当前实验的完成条件。

## 复现

```bash
python3 tools/build_placement.py --check
python3 tools/verify_ldo.py --rebuild
```

完整项目验证命令仍以 AGENTS.md 为准；历史面积和测试计数见归档，不作为本轮新测值。
