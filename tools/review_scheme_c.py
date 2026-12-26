#!/usr/bin/env python3
"""Review the local scheme C candidate and simulate an unsigned A1 replacement."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from a2l.a1 import run_a1, write_acceptance
from tools.check_a2_structure import a1_problems

TARGET = ROOT / "examples/sky130_ldo_01v8"
CANDIDATE = ROOT / "out/ldo-scheme-c"
OUTPUT = ROOT / "out/ldo-bank-review"


def inspect_banks(records, directory):
    """Cross-check the rendered device sequence and the signed geometry inputs."""
    specs = json.loads((TARGET / "bank-specs.json").read_text())["banks"]
    data = json.loads((TARGET / "white-line-input.json").read_text())
    devices = {d["name"]: d for d in data["devices"]}
    manifest = json.loads((TARGET / "white-line-manifest.json").read_text())
    sequences = {b["group"]: b["sequence"] for b in manifest["device_clusters"]}
    if Counter(r["bank"] for r in records) != Counter(specs.keys()):
        raise ValueError("missing, extra or duplicate candidate bank")
    if Counter(n for b in specs.values() for n in b["members"]) != Counter(devices.keys()):
        raise ValueError("device coverage mismatch")
    lines = []
    for record in records:
        name = record["bank"]
        spec = specs[name]
        members = [devices[n] for n in spec["members"]]
        labels = [t.text for t in ElementTree.parse(directory / f"{name}.svg").findall("./{*}text")]
        rows, cols = record["rows"], record["cols"]
        sides = record["dummy_sides"]
        if ((rows, cols) != (spec["array"]["rows"], spec["array"]["cols"])
                or sides != spec["dummy"]["sides"] or record["outer_um"] != spec["outer_um"]
                or any(d["L_um"] != record["L"] or d["dummy_sides"] != sides for d in members)):
            raise ValueError(f"{name} array, length, dummy or outer mismatch")
        if name == "PASS_XM61":
            sub = spec["sub_banks"]
            count = sub["count"]
            expected = [f"XM61 / {i+1}" for i in range(count)]
            total = members[0]["W_um"] * members[0]["m"]
            if (spec["members"] != ["XM61"] or labels[2:] != expected
                    or record["arrangement"] != sub["arrangement"]
                    or record["W"] != sub["finger_w_um"]
                    or abs(record["W"] * count * rows * cols - total) > 1e-9):
                raise ValueError("XM61 arrangement, labels or total width mismatch")
            pitch = data["rules"]["gate_pitch_extra_um"]
            # The height allowance is the historical white-line heuristic (docs/18).
            core = [(record["L"] + pitch) * cols, (record["W"] + 0.60) * rows]
        else:
            core = spec["core_um"]
            expected = {d["name"]: d["fingers"] for d in members}
            sequence = [label for label in labels if label and label.startswith("XM")]
            if (sequence != sequences[name] or Counter(sequence) != expected
                    or rows * cols - len(sequence) != spec["dummy"]["extra_cells"]
                    or any(d["W_um"] != record["W"] for d in members)):
                raise ValueError(f"{name} SVG sequence, finger count or width mismatch")
        if record["core_um"] != core:
            raise ValueError(f"{name} core mismatch")
        w, h = record["outer_um"]
        lines.append(f"| {name} | {len(members)} | {rows} × {cols} | {record['W']:.5g} "
                     f"| {sides} | {w:.2f} × {h:.2f} |")
    return lines


def rehearse(raw):
    """Copy lock sources only. Keep relative paths identical to the actual target."""
    original = json.loads((TARGET / "input-lock.json").read_text())
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for source in original["sources"]:
            if not source["exists"]:
                continue
            relative = Path(source["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("unexpected lock path")
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw if source["id"] == "bank_library" else (ROOT / relative).read_bytes())
        acceptance, lock = run_a1(root / TARGET.relative_to(ROOT), root=root)
    before = {s["id"]: s for s in original["sources"]}
    after = {s["id"]: s for s in lock["sources"]}
    if before.keys() != after.keys() or [k for k in before if before[k] != after[k]] != ["bank_library"]:
        raise ValueError("expected only bank_library to change")
    if acceptance.signed_by or acceptance.input_status != "pending_owner_acceptance" or acceptance.failures:
        raise ValueError("unsigned A1 rehearsal failed")
    return acceptance, lock


def sample_screen(records):
    """Necessary conditions if the illustrative slots were isolated diffusion."""
    values = json.loads((ROOT / "pdk/sky130/facts.json").read_text())["rules"]
    rule = {r["drc_rule"]: r["value"] for r in values.values() if "drc_rule" in r}
    row = next(r for r in records if r["bank"] == "NMOS_2X0.5_BANK")
    slot = row["core_um"][0] / (row["cols"] + row["dummy_sides"])
    edge = (slot - row["L"]) / 2
    contact = rule["licon.1"] + rule["licon.5"] + rule["licon.11"]
    annotation = json.loads((TARGET / "netlistlabel-overlay/annotation.json").read_text())
    pair = {d["name"]: d["terminals"] for d in annotation["devices"] if d["name"] in ("XM52", "XM53")}
    a, b = pair["XM52"], pair["XM53"]
    if a["s"] != b["s"] or a["d"] == b["d"]:
        raise ValueError("XM52/53 terminal assumptions changed")
    end = max(contact, rule["poly.7"])
    shared = max(rule["poly.2"], rule["licon.1"] + 2 * rule["licon.11"])
    need = 2 * row["L"] + 2 * end + shared
    room = row["cols"] * slot
    return [
        "## NMOS_2X0.5_BANK 局部尺寸筛查", "",
        "假设每个等宽槽位单独容纳完整源漏区，栅居中。仅作必要条件筛查，未推断共享扩散或连接。",
        "阈值来自 pdk/sky130/facts.json。尺寸单位为 µm。", "",
        "| 检查 | 可用 | 需要 | 结果 |", "| --- | ---: | ---: | --- |",
        *[f"| {name} | {edge:.3f} | {minimum:.3f} | {'不足' if edge < minimum else '满足'} |"
          for name, minimum in (("单侧扩散 poly.7", rule["poly.7"]),
                                ("接触孔及两边余量 licon.1 + licon.5 + licon.11", contact))],
        "", f"annotation.json 中两管共源 {a['s']}，漏端分别为 {a['d']} 和 {b['d']}。",
        f"若两端各放一个独立漏接触，中间共用一个源接触，单排至少需要 "
        f"2 × {row['L']:.3f} + 2 × {end:.3f} + {shared:.3f} = {need:.3f} µm。",
        f"保持两侧 dummy 各占 {slot:.3f} µm，剩余 {room:.3f} µm。"
        f"该假设下需另找 {max(0, need-room):.3f} µm。未授权借用 dummy 或 ring 空间。",
        "该筛查只针对单排接触假设。旧版局部报告不适用于新图。", "",
    ]


def review(directory=CANDIDATE, out=OUTPUT):
    issues = a1_problems(TARGET, TARGET / "white-line-input.json", TARGET / "bank-specs.json")
    if issues:
        raise ValueError("signed A1 unavailable: " + " | ".join(issues))
    raw = (directory / "bank-library.json").read_bytes()
    rows = inspect_banks(json.loads(raw), directory)
    acceptance, lock = rehearse(raw)
    write_acceptance(acceptance, lock, out_dir=out, packet_path=out / "a1-review-packet.html")
    lines = [
        "# 方案 C 外框复核与 A1 替换预演", "",
        f"**未签字**。预演结果为 {acceptance.recommendation}，共 {len(acceptance.checks)} 项，"
        f"{len(acceptance.warnings)} 条警告。详见 [A1 预演](a1-review-packet.html)。", "",
        f"仅 bank_library 源变化。候选 JSON SHA-256 为 `{sha256(raw).hexdigest()}`。", "",
        "表中尺寸单位为 µm。普通 bank 核对 SVG 成员顺序和指数量。XM61 仅核对 3 × 2 子块标签、"
        "单块阵列和总宽，图内未逐指绘制。", "",
        "| Bank | 成员数 | 单阵列行 × 列 | 指宽 | dummy 侧数 | 外框 |",
        "| --- | ---: | --- | ---: | ---: | --- |", *rows, "",
        *sample_screen(json.loads(raw)),
        "请复核 NMOS_2X0.5_BANK 的 XM52、XM53、双侧 dummy 及 XM61 折算方式。"
        "本次只核对数据与图中文字，未验证 SVG 多边形、连通性或 DRC。"
        "正式切换后须重新生成并由 owner 签署 A1。当前签字只覆盖原库。", "",
    ]
    (out / "review.md").write_text("\n".join(lines), encoding="utf-8")
    return acceptance


if __name__ == "__main__":
    try:
        result = review()
    except (OSError, ValueError, TypeError, KeyError, ElementTree.ParseError) as exc:
        raise SystemExit(f"Scheme C review failed: {exc}")
    print(f"A1 rehearsal: {result.recommendation}, unsigned, {OUTPUT / 'review.md'}")
