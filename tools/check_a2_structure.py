#!/usr/bin/env python3
"""A2 structure acceptance: normalize entities/IDs/states and check them.

A2 does not draw or place geometry.  It reads the committed A1 input, the bank
spec and the draft placement, then writes:

    examples/sky130_ldo_01v8/a2-structure.json
    examples/sky130_ldo_01v8/a2-check.json
    examples/sky130_ldo_01v8/a2-check.md
    examples/sky130_ldo_01v8/a2-review-packet.html

The checker is independent of the generators.  It never approves the stage; the
owner signs A2 separately.

    python3 tools/check_a2_structure.py            # write artifacts + report
    python3 tools/check_a2_structure.py --check    # compare committed artifacts
    python3 tools/check_a2_structure.py --strict   # warnings also fail
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from html import escape
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from a2l.layout.structure import (  # noqa: E402
    StructureReport,
    build_structure,
    check_structure,
    write_structure,
)

DEFAULT_TARGET = ROOT / "examples/sky130_ldo_01v8"


def packet_html(structure: dict, report: StructureReport) -> str:
    counts = {
        "blocks": len(structure.get("blocks", [])),
        "banks": len(structure.get("banks", [])),
        "devices": len(structure.get("devices", [])),
        "passives": len(structure.get("passives", [])),
        "blackboxes": len(structure.get("blackboxes", [])),
    }
    bank_rows = "".join(
        "<tr>" + "".join(f"<td>{escape(value)}</td>" for value in (
            bank["id"], bank["block"], ", ".join(bank["members"]),
            ", ".join(bank["aliases"]), "是" if bank["singleton"] else "—", bank["state"],
        )) + "</tr>" for bank in structure["banks"]
    )
    rows = []
    for issue in report.issues:
        rows.append(
            f"<tr><td>{issue.severity}</td><td><code>{issue.code}</code></td>"
            f"<td>{escape(issue.subject or '')}</td><td>{escape(issue.message)}</td></tr>"
        )
    status = "PASS" if report.ok else "FAIL"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>A2 结构验收 — {escape(structure.get('module'))}</title>
<style>
  body {{ margin:0; background:#f8fafc; color:#0f172a;
    font:15px/1.55 system-ui,-apple-system,"Segoe UI","Noto Sans SC",sans-serif; }}
  main {{ max-width:1100px; margin:0 auto; padding:32px 24px 56px; }}
  h1 {{ font-size:26px; margin:0 0 6px; }}
  h2 {{ font-size:17px; margin:28px 0 10px; }}
  .sub {{ color:#64748b; margin:0; }}
  .banner {{ border-radius:12px; padding:14px 18px; margin:18px 0; border:1px solid #e2e8f0; }}
  .ok {{ background:#ecfdf5; border-color:#a7f3d0; }}
  .bad {{ background:#fef2f2; border-color:#fecaca; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; }}
  .card {{ background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:12px 14px; }}
  .k {{ color:#64748b; font-size:11px; text-transform:uppercase; letter-spacing:.06em; }}
  .v {{ font-size:20px; font-weight:650; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; background:#fff; }}
  th,td {{ text-align:left; padding:7px 9px; border-bottom:1px solid #e2e8f0; vertical-align:top; }}
  th {{ color:#64748b; font-size:11px; text-transform:uppercase; }}
  code {{ font:12px ui-monospace,Menlo,monospace; background:#f1f5f9; padding:1px 5px; border-radius:4px; }}
  .sign {{ margin-top:18px; border:1px dashed #cbd5e1; border-radius:12px; padding:14px 18px; }}
</style>
</head>
<body><main>
<h1>A2 结构验收 — {escape(structure.get('module'))}</h1>
<p class="sub">A2 候选预检 · D-033–D-037 与几何来源待确认 · 不生成几何</p>
<div class="banner {'ok' if report.ok else 'bad'}">
  <b>结构检查：{status}</b> · {len(report.errors)} errors · {len(report.warnings)} warnings · {len(report.infos)} infos
</div>
<div class="grid">
  <div class="card"><div class="k">Blocks</div><div class="v">{counts['blocks']}</div></div>
  <div class="card"><div class="k">Banks</div><div class="v">{counts['banks']}</div></div>
  <div class="card"><div class="k">Devices</div><div class="v">{counts['devices']}</div></div>
  <div class="card"><div class="k">Passives</div><div class="v">{counts['passives']}</div></div>
  <div class="card"><div class="k">Blackboxes</div><div class="v">{counts['blackboxes']}</div></div>
</div>
<h2>Bank 归属与成员</h2>
<table><thead><tr><th>Bank</th><th>父块</th><th>成员</th><th>别名</th><th>单器件标记</th><th>状态</th></tr></thead>
<tbody>{bank_rows}</tbody></table>
<h2>检查</h2>
<table><thead><tr><th>severity</th><th>code</th><th>subject</th><th>finding</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>说明</h2>
<ul>
  <li>A2 只规范化结构：module / block / bank / device / passive / blackbox、ID、alias、状态、singleton。</li>
  <li><code>match == bank</code> 是迁移期不变量；电气匹配以 <code>match_group</code> 为准。</li>
  <li><code>accepted_for_geometry</code> 是 A1 input status，不是 artifact State。</li>
  <li>A2 不检查 overlap / gap / DRC；那是 A3/A4。</li>
</ul>
<div class="sign"><b>Owner 签字</b>：pending · 阶段门由 owner 推进</div>
<p class="sub">详细数据：<code>a2-structure.json</code> · <code>a2-check.json</code> · <code>a2-check.md</code></p>
</main></body></html>
"""


def _texts(structure: dict, report: StructureReport) -> dict[str, str]:
    return {
        "a2-structure.json": json.dumps(structure, indent=2, ensure_ascii=False) + "\n",
        "a2-check.json": json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
        "a2-check.md": report.to_markdown(),
        "a2-review-packet.html": packet_html(structure, report),
    }


def a1_problems(target, input_path, bank_specs_path):
    """Check the signed A1 inputs without regenerating or signing any record."""
    from a2l.a1 import run_a1, verify_artifacts

    acceptance, lock = run_a1(target, root=ROOT)
    issues = verify_artifacts(acceptance, lock, out_dir=target,
                              packet_path=target / "a1-review-packet.html")
    if issues:
        return issues
    record = json.loads((target / "annotation-acceptance.json").read_text(encoding="utf-8"))
    signature = record.get("signed_by") or {}
    if record.get("input_status") != "accepted_for_geometry" or acceptance.recommendation in ("FAIL", "BLOCKED"):
        issues.append("A1 has no valid geometry acceptance")
    digest = sha256((target / "input-lock.json").read_bytes()).hexdigest()
    if not signature.get("owner") or signature.get("lock_sha256") != digest:
        issues.append("A1 signature does not match the lock")
    for path, name in ((input_path, "white-line-input.json"), (bank_specs_path, "bank-specs.json")):
        if path.read_bytes() != (target / name).read_bytes():
            issues.append(f"{name} differs from signed input")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--bank-specs", type=Path, default=None)
    parser.add_argument("--placement", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--check", action="store_true", help="compare committed artifacts; write nothing")
    parser.add_argument("--strict", action="store_true", help="warnings also fail")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    target = Path(args.target).resolve()
    input_path = args.input or target / "white-line-input.json"
    bank_specs_path = args.bank_specs or target / "bank-specs.json"
    placement_path = args.placement or target / "placement/placement.json"
    out_dir = args.out or target

    try:
        problems = a1_problems(target, input_path, bank_specs_path)
        if problems:
            print("A2 BLOCKED by A1: " + " | ".join(problems), file=sys.stderr)
            return 1
        structure = build_structure(
            input_path,
            target / "bank-specs.json",
            placement_path=placement_path,
            root=ROOT,
        )
        placement = json.loads(placement_path.read_text(encoding="utf-8"))
        report = check_structure(structure, placement=placement)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"A2 structure: FAIL — {exc}", file=sys.stderr)
        return 1

    texts = _texts(structure, report)
    if args.check:
        missing = [name for name in texts if not (out_dir / name).exists()]
        if missing:
            print(f"A2 CHECK: FAIL — missing artifacts: {', '.join(missing)}")
            print("  run: python3 tools/check_a2_structure.py")
            return 1
        stale = []
        for name, text in texts.items():
            if (out_dir / name).read_text(encoding="utf-8") != text:
                stale.append(name)
        if stale:
            print(f"A2 CHECK: FAIL — stale artifacts: {', '.join(stale)}")
            print("  run: python3 tools/check_a2_structure.py")
            return 1
        if args.strict and report.warnings:
            print(f"A2 CHECK: FAIL — --strict treats {len(report.warnings)} warnings as failure")
            return 1
        print(
            f"A2 CHECK: artifacts current — {'PASS' if report.ok else 'FAIL'}, "
            f"{len(report.errors)} errors, {len(report.warnings)} warnings, {len(report.infos)} infos"
        )
        return 0 if report.ok else 1

    paths = write_structure(structure, report, out_dir=out_dir, packet_html=texts["a2-review-packet.html"])
    if not args.quiet:
        print(f"A2 structure: {'PASS' if report.ok else 'FAIL'} — {len(report.errors)} errors, "
              f"{len(report.warnings)} warnings, {len(report.infos)} infos")
        for issue in report.errors:
            print(f"  error   {issue.code}: {escape(issue.message)}")
        for issue in report.warnings:
            print(f"  warning {issue.code}: {escape(issue.message)}")
        for label, path in paths.items():
            print(f"  {label}: {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    return 0 if report.ok and not (args.strict and report.warnings) else 1


if __name__ == "__main__":
    raise SystemExit(main())
