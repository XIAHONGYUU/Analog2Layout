归档自仓库根目录 CURRENT_TASK.md，2026-12-26。以下保留原文和当时相对路径。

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
2026-12-03 授权并完成：推送 placement 提交；清理任务账本；实现 A1.1–A1.7
（input lock / 独立 checker / 一页 packet）并纳入验证门。
2026-12-19 A2 启动：起草 D-033–D-037 决策卡与 canonical geometry A/B/C/D 方案；
等待 owner 批复后再实现 A2 结构契约与 checker。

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
- 2026-12-03 推送 `5a5edf9`（placement 一等化）到 origin/main。
- 2026-12-03 实现 A1 v0.2：`a2l/a1.py` + `tools/check_a1_input.py` +
  `schemas/input_lock.schema.json` + `tests/test_a1_input.py`（53 tests）。
  - LDO 当前：**CONDITIONAL_PASS，已签字 `accepted_for_geometry`（2026-12-03）**；
    44 checks，0 blocking / 6 warning；Batch 2 已关：7 条 review_resolution 全部
    accepted、U-002 关闭（R/C 值不进 A1，版图只用 footprint/面积）；
  - A 档补强：raw↔overlay、非 MOS 器件、role/group 源一致性、bank 成员集合、
    单器件 bank 五项交叉核对；`--check` 现在重渲染 packet/markdown，
    packet 渲染签字人与状态表；CI 增加 A1 步骤；
  - Batch 2 已记录：D5=A（连接关系以 annotation.json 为唯一来源）、D8 接受 6 条已知状态；
    VERR 定为参考节点；4 个 MOS 角色确认工具判断；R/C 电学值明确不进入 A1；
  - Batch 1 收口：契约升 v1.1，新增 `ports`（8）、`match_group`（16）、
    passive/blackbox `terminals`、`decision_refs`、`review_resolution`，
    `unknowns` 结构化；lock 扩展到 12 个源（含 annotation/eval/provenance）；
    `source_line` 校验补上 R/XC 不可解析的漏洞；
  - 9 条 warning：4 条是 docs/15 §6.2 已登记的 non-blocking 状态，5 条是
    账本结构/规则分级/映射透明度的新发现（见"待解决"）；均不 blocking；
  - `--check` 已纳入 AGENTS.md 验证清单；`--strict` 当前按设计失败。
- 2026-12-03 对账：`examples/classa_opamp/classa_opamp.sp` 纳入 Git 并在该目录
  README 引用；4 张过期/重复版本 PNG 移到 `out/legacy-white-line-previews/`（未删除）。
- 2026-12-19 A2 提案：`docs/17` 给出 D-033–D-037 决策卡；`docs/18` 给出
  canonical geometry A/B/C/D 方案，并指出 PASS_XM61 是排列方向冲突、P030 只查 well。
- 本轮发布检查：159 个 unittest 通过；`verify_ldo.py --rebuild` PASS；
  `build_placement.py --check` PASS；`check_a1_input.py --check` PASS。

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
2. 批复后实现 A2 结构契约与独立 checker：`a2l/layout/structure.py`、
   `tools/check_a2_structure.py`、schema、tests、A2 review packet。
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
- A1 仍开放：7 条 `review_resolution` 全部 pending；两套 bank 键名
  （`NMOS_5X0.5_BANK` / `PASS_XM61`）；两个单器件 bank 未标 singleton；
  33 条 net 与器件 d/g/s/b 仍未进入契约；passive 值未知；rules 无逐条 grade。
- A1 B 档遗留（需 owner 定策略）：waiver 机制、A1.8 registry 落点、lock 版本号、
  `unknowns` 结构化（当前 schema 只允许 string，与 A1.4 冲突）。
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
python3 tools/build_placement.py --check
python3 tools/verify_ldo.py --rebuild
```

完整项目验证命令仍以 AGENTS.md 为准；历史面积和测试计数见归档，不作为本轮新测值。
