#!/usr/bin/env python3
"""Build and check the placement artifact for the LDO example.

The tool captures the arrangement already produced by the draft white-line
compiler, writes a machine-readable placement plus an SVG, and runs the
independent checker. It does not re-pack, resize, freeze or claim DRC/LVS/PEX.

    python3 tools/build_placement.py            # write placement/* and report
    python3 tools/build_placement.py --check    # check only, write nothing
    python3 tools/build_placement.py --strict   # warnings also fail

Exit code: 0 when the checker reports no errors (and, with --strict, no
warnings); 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from a2l.layout.placement import (  # noqa: E402
    PlacementError,
    placement_from_white_line,
    rules_from_white_line_input,
)
from a2l.layout.placement_checks import check_placement  # noqa: E402
from a2l.layout.placement_svg import render_placement_svg  # noqa: E402

LDO = ROOT / "examples/sky130_ldo_01v8"
DEFAULT_MANIFEST = LDO / "white-line-manifest.json"
DEFAULT_INPUT = LDO / "white-line-input.json"
DEFAULT_LIBRARY = LDO / "banks" / "bank-library.json"
DEFAULT_OUT = LDO / "placement"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def build(manifest_path: Path, input_path: Path, library_path: Path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    constraints = json.loads(input_path.read_text(encoding="utf-8"))
    library = json.loads(library_path.read_text(encoding="utf-8"))
    rules = rules_from_white_line_input(constraints)
    source = {
        "kind": "white-line-manifest",
        "path": relative(manifest_path),
        "sha256": sha256_file(manifest_path),
        "arrangement": "copied coordinates; the adapter does not re-pack or resize",
    }
    placement = placement_from_white_line(
        manifest,
        source=source,
        rules=rules,
        open_items=(
            "canonical bank geometry is unresolved: bank-library outer sizes differ from bank-specs",
            "white-line shelf rows touch at 0 um while the declared sibling min gap is 2.0 um",
            "all boxes are draft; G4/G5 require frozen macros before assembly",
            "ports, S/D connections and metal are outside this artifact",
        ),
        notes=(
            "captures the existing best-known arrangement as data; no new packing",
            "one canonical source per box: white-line-manifest blocks/dnw regions",
        ),
    )
    report = check_placement(placement, library_geometry=library)
    return placement, report


def write(placement, report, out_dir: Path) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    sizes: dict[str, str] = {}
    files = {
        "placement.json": placement.to_json(),
        "placement.svg": render_placement_svg(placement),
        "placement-check.json": json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
        "placement-check.md": report.to_markdown(),
    }
    for name, text in files.items():
        target = out_dir / name
        target.write_text(text, encoding="utf-8")
        sizes[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return sizes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="run the checker without writing artifacts")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        placement, report = build(args.manifest, args.input, args.library)
    except (OSError, json.JSONDecodeError, PlacementError) as exc:
        print(f"build placement: FAIL — {exc}", file=sys.stderr)
        return 1

    if not args.check:
        hashes = write(placement, report, args.out)
        if not args.quiet:
            print(f"wrote {relative(args.out)}/ (placement.json, placement.svg, placement-check.json/md)")
            for name, digest in hashes.items():
                print(f"  {name:24s} sha256 {digest}")

    strict_failure = args.strict and bool(report.warnings)
    status = "FAIL" if (not report.ok or strict_failure) else "PASS"
    suffix = " (--strict: warnings fail)" if strict_failure and report.ok else ""
    print(
        f"placement check: {status}{suffix} — {len(report.errors)} errors, "
        f"{len(report.warnings)} warnings, {len(report.infos)} infos"
    )
    for finding in report.errors:
        print(f"  error   {finding.code}: {finding.message}")
    if not args.quiet:
        for finding in report.warnings:
            print(f"  warning {finding.code}: {finding.message}")

    if not report.ok:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
