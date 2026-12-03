# A1 Batch 2 — 决策记录与待补项

状态（2026-12-03）：D5 / D7 / D8 已定；D6 部分待定（4 个 MOS 角色、2 个电容值）；
**A1 暂不签字**，owner 先审查文件。

## 1. 你的回答（已落账）

| 项 | 你的决定 | 落到哪里 |
| --- | --- | --- |
| D5 连接关系 | **A：只保留在 `annotation.json`** | `semantic_source.connectivity` 指向该文件；A1 校验它在 lock 里 |
| D6 四个 MOS | 你人工判断（看图后定） | `review_resolution` 仍是 `pending` |
| D6 两个电容 | 看原始网表 | 网表只有 W/L/m，没有值；`XC1/XC3` 仍 `pending`，并触发 U-002 |
| D6 节点 VERR | **参考（reference）** | `review_resolution` 记为 `accepted`，备注“源 class=signal 只是提案标签” |
| D7 passive 值 | **B：卡住 A1，你补齐** | U-002 改为 `blocking: true, status: open` |
| D8 已知状态 | **现阶段接受** | 签字时作为条件写入验收记录 |
| 签字 | **暂不签，等审查** | `input_status` 保持未签 |

## 2. 当前 A1 门状态

```text
recommendation  FAIL          ← 唯一的 FAIL 是 U-002（passive 值未给）
input_status    rejected
checks          44 · 1 FAIL · 7 WARN
review.queue    6/7 仍 pending（XM60/XC1/XM70/XC3/XM79/XM82）
```

这不是“输入有错”，而是“按你的决定，值补齐前 A1 不放行”。

## 3. 待你补齐的第一组：五个 passive 值

原始网表只有几何，没有欧姆/法拉值；`pdk/sky130/facts.json` 也没有登记
xhigh_po 的方块电阻或 MIM 密度。

| 器件 | 类型 | 源网表行 | 已有 | 缺 |
| --- | --- | --- | --- | --- |
| XR4 | 电阻 | `ldo.sp:15` L=180, xhigh_po_0p35 | 长 180 µm、footprint | Ω |
| XR5 | 电阻 | `ldo.sp:16` L=360, xhigh_po_0p35 | 长 360 µm、footprint | Ω |
| XR6 | 电阻 | `ldo.sp:37` L=40, xhigh_po_0p35 | 长 40 µm、footprint | Ω |
| XC1 | MIM 电容 | `ldo.sp:18` W=15 L=15 m=3 | 675 µm² 总面积 | fF/pF |
| XC3 | MIM 电容 | `ldo.sp:36` W=5 L=5 m=1 | 25 µm² | fF/pF |

给法二选一：

1. 直接给 5 个值（我写进契约，关闭 U-002）；
2. 给 xhigh_po 方块电阻和 `cap_mim_m3_1` 密度（我按面积换算，并把这两个常量登记进 `pdk/sky130/facts.json`，注明来源）。

## 4. 待你补齐的第二组：四个 MOS 的角色

图：[schematic.png](../../docs/targets/sky130-ldo/schematic.png)（块级重建图，不是管级原理图）。
角色只能从 `role` 列表里选：`adj_switch, bias, cascode, compensation, current_mirror, decap, dummy, enable_switch, esd, input_pair, output_stage, sense, tail_current, unknown`。

| 器件 | D / G / S / B | 图中所在块 | 工具猜 | 需要你判断的点 |
| --- | --- | --- | --- | --- |
| XM60 | VPASS / VBIAS_P / AVDD / AVDD | Buffer（XM59 驱动 + XM60 电流源） | current_mirror | 栅极接镜像节点，但它是 VPASS 的电流源：算 current_mirror 还是 bias？ |
| XM70 | VDD_START / VSTART / VBIAS_N / AVSS | Start-up（XM70–XM74） | bias | 源极在 VBIAS_N、漏极驱动 VDD_START：是启动开关还是偏置？ |
| XM79 | VREF_INT / VBIAS_P / AVDD / AVDD | 1.2V reference（XM79–XM82） | current_mirror | 把 VBIAS_P 镜像到 VREF_INT：算镜像还是参考支路偏置？ |
| XM82 | net9 / VREF_INT / AVSS / AVSS | 1.2V reference | bias | 栅极接 VREF_INT，属参考核心：bias 是否合适？ |

回答格式（一行即可）：

```text
XM60=current_mirror, XM70=bias, XM79=current_mirror, XM82=bias
```

若你认为角色不用改，直接写 `全部保持`。

## 5. 你审查完后

1. 补齐 §3、§4；
2. 我更新契约 → 关闭 U-002、更新 `review_resolution` → 重跑 A1；
3. A1 变成 `CONDITIONAL_PASS` 后，再执行签字：

```bash
python3 tools/check_a1_input.py --accept --owner <你的名字>
```

签字内容：owner、日期、当时的 input lock hash、6 条开放项（D8 条件 + 剩余 warning）。
