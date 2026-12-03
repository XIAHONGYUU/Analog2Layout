#!/usr/bin/env python3
"""A1 input acceptance: source lock, independent checks and one-page packet.

A1 gates the annotated netlist/overlay *before* any white-line geometry is
regenerated.  This tool writes:

    examples/sky130_ldo_01v8/input-lock.json
    examples/sky130_ldo_01v8/annotation-acceptance.json
    examples/sky130_ldo_01v8/annotation-acceptance.md
    examples/sky130_ldo_01v8/a1-review-packet.html

It never regenerates geometry and never signs the gate: only the owner can pass
``--accept --owner NAME``.  Not DRC/LVS/PEX.

    python3 tools/check_a1_input.py                  # write artifacts + report
    python3 tools/check_a1_input.py --check          # verify artifacts are current
    python3 tools/check_a1_input.py --strict         # warnings also fail
    python3 tools/check_a1_input.py --accept --owner NAME
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from a2l.a1 import (  # noqa: E402
    Acceptance,
    run_a1,
    sha256_bytes,
    verify_artifacts,
    write_acceptance,
)

DEFAULT_TARGET = ROOT / "examples/sky130_ldo_01v8"
PACKET_NAME = "a1-review-packet.html"


def _print_report(acceptance: Acceptance, lock: dict, paths: dict[str, Path] | None) -> None:
    counts = acceptance.counts
    print(
        f"A1 {acceptance.target}: {acceptance.recommendation} "
        f"(input_status={acceptance.input_status})"
    )
    print(
        f"  {counts.get('devices', 0)} MOS · {counts.get('banks', 0)} banks · "
        f"{counts.get('passives', 0)} passives · {counts.get('blackboxes', 0)} blackboxes · "
        f"{counts.get('groups', 0)} groups"
    )
    fails = acceptance.failures
    print(
        f"  checks: {len(acceptance.checks)} total · {len(fails)} fail · "
        f"{len(acceptance.warnings)} warn · sources {len(lock.get('sources', []))}"
    )
    for check in fails:
        print(f"  FAIL {check.id}: {check.evidence}")
    for check in acceptance.warnings:
        print(f"  WARN {check.id}: {check.evidence}")
    if paths:
        for label, path in paths.items():
            print(f"  {label}: {path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", default=str(DEFAULT_TARGET), help="example directory (default: LDO)")
    parser.add_argument("--check", action="store_true", help="verify the committed artifacts; write nothing")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failure")
    parser.add_argument("--owner", default="unassigned", help="owner recorded in the input lock")
    parser.add_argument("--date", default="", help="lock date (default: today, ISO)")
    parser.add_argument(
        "--accept",
        action="store_true",
        help="owner signature: set input_status=accepted_for_geometry (requires --owner)",
    )
    parser.add_argument(
        "--basis",
        default="owner confirmation in session",
        help="where the approval came from, recorded in signed_by",
    )
    args = parser.parse_args(argv)

    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"error: target directory not found: {target}", file=sys.stderr)
        return 2

    date = args.date or _dt.date.today().isoformat()
    acceptance, lock = run_a1(target, root=ROOT, owner=args.owner, date=date)
    packet_path = target / PACKET_NAME

    if args.accept:
        if args.owner in ("", "unassigned"):
            print("error: --accept requires --owner NAME", file=sys.stderr)
            return 2
        if acceptance.recommendation in {"FAIL", "BLOCKED"}:
            print(
                f"error: cannot accept A1 while the recommendation is {acceptance.recommendation}",
                file=sys.stderr,
            )
            return 2
        acceptance.input_status = "accepted_for_geometry"
        acceptance.signed_by = {
            "owner": args.owner,
            "date": date,
            "basis": args.basis,
            "lock_sha256": sha256_bytes(
                (json.dumps(lock, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            ),
            "open_items": [c.id for c in acceptance.warnings],
        }

    if args.check:
        return _check(target, acceptance, lock, packet_path, strict=args.strict)

    paths = write_acceptance(
        acceptance,
        lock,
        out_dir=target,
        packet_path=packet_path,
    )
    _print_report(acceptance, lock, paths)

    hard_fail = acceptance.recommendation in {"FAIL", "BLOCKED"}
    strict_fail = args.strict and bool(acceptance.warnings)
    return 1 if hard_fail or strict_fail else 0


def _check(
    target: Path,
    acceptance: Acceptance,
    lock: dict,
    packet_path: Path,
    *,
    strict: bool,
) -> int:
    """Compare the recomputed result with the committed artifacts."""

    problems = verify_artifacts(
        acceptance, lock, out_dir=target, packet_path=packet_path
    )
    if problems:
        print("A1 CHECK: FAIL")
        for problem in problems:
            print(f"  {problem}")
        print("  run: python3 tools/check_a1_input.py")
        return 1

    if strict and (acceptance.failures or acceptance.warnings):
        print(
            f"A1 CHECK: FAIL — --strict treats {len(acceptance.failures)} failures and "
            f"{len(acceptance.warnings)} warnings as failure"
        )
        return 1
    print(
        f"A1 CHECK: artifacts current — verdict {acceptance.recommendation}, "
        f"{len(acceptance.checks)} checks, {len(acceptance.warnings)} warnings"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
