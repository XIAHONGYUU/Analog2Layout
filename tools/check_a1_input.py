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
    packet_html,
    run_a1,
    sha256_bytes,
    sha256_file,
    write_acceptance,
)

DEFAULT_TARGET = ROOT / "examples/sky130_ldo_01v8"
PACKET_NAME = "a1-review-packet.html"


def _fingerprint(acceptance: Acceptance) -> dict:
    return {
        "counts": acceptance.counts,
        "recommendation": acceptance.recommendation,
        "checks": [c.to_dict() for c in acceptance.checks],
    }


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

    acceptance_path = target / "annotation-acceptance.json"
    lock_path = target / "input-lock.json"
    problems: list[str] = []

    if not acceptance_path.is_file():
        problems.append(f"missing {acceptance_path.relative_to(ROOT)}")
    if not lock_path.is_file():
        problems.append(f"missing {lock_path.relative_to(ROOT)}")
    if not packet_path.is_file():
        problems.append(f"missing {packet_path.relative_to(ROOT)}")

    if acceptance_path.is_file():
        committed = json.loads(acceptance_path.read_text(encoding="utf-8"))
        have = _fingerprint(acceptance)
        for key in ("counts", "recommendation", "checks"):
            if committed.get(key) != have[key]:
                problems.append(f"annotation-acceptance.json drifted at {key!r}")
        stored_packet = (committed.get("artifacts") or {}).get("packet_sha256")
        if not stored_packet:
            problems.append("annotation-acceptance.json has no packet_sha256")
        elif packet_path.is_file() and sha256_file(packet_path) != stored_packet:
            problems.append("a1-review-packet.html is stale (hash mismatch)")
        if committed.get("input_status") != acceptance.input_status and not committed.get("signed_by"):
            problems.append(
                f"input_status drifted: {committed.get('input_status')} vs {acceptance.input_status}"
            )

    if lock_path.is_file():
        committed_lock = json.loads(lock_path.read_text(encoding="utf-8"))
        committed_sources = {
            (s.get("id"), s.get("path"), s.get("sha256")) for s in committed_lock.get("sources", [])
        }
        current_sources = {
            (s.get("id"), s.get("path"), s.get("sha256")) for s in lock.get("sources", [])
        }
        if committed_sources != current_sources:
            problems.append("input-lock.json source hashes are stale")

    if problems:
        print("A1 CHECK: FAIL")
        for problem in problems:
            print(f"  {problem}")
        print("  run: python3 tools/check_a1_input.py")
        return 1

    hard_fail = acceptance.recommendation in {"FAIL", "BLOCKED"}
    strict_fail = strict and bool(acceptance.warnings)
    status = "FAIL" if hard_fail else ("CONDITIONAL_PASS" if acceptance.warnings else "PASS")
    if strict_fail:
        status = "FAIL"
    print(
        f"A1 CHECK: {status} — artifacts current, {len(acceptance.checks)} checks, "
        f"{len(acceptance.warnings)} warnings"
    )
    return 1 if strict_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
