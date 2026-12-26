"""Independent geometry and rule checks for a placement artifact.

The checker consumes the serialised placement only. It recomputes overlaps,
containment, the bounding box, the declared gaps and the self-reported metrics
from coordinates; it never imports the builder and never trusts a boolean that
was written by the producer. A green report is a statement about the checks
listed here, not about DRC/LVS/PEX.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .contracts import State
from .placement import Box, Placement, PlacementError

CHECK_FORMAT = "a2l-placement-check/0.1"
GEOM_EPS = 1e-6
AREA_EPS = 1e-3

FROZEN_STATES = (State.FROZEN_STRUCTURAL.value, State.VERIFIED_SELECTED_RULES.value)


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # error | warning | info
    message: str
    boxes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
        }
        if self.boxes:
            data["boxes"] = list(self.boxes)
        return data


@dataclass
class PlacementCheck:
    module: str
    findings: list[Finding] = field(default_factory=list)
    only_draft: bool = False

    def add(self, code: str, severity: str, message: str, *boxes: str) -> None:
        self.findings.append(Finding(code, severity, message, tuple(boxes)))

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "warning"]

    @property
    def infos(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "info"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": CHECK_FORMAT,
            "module": self.module,
            "ok": self.ok,
            "counts": {
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "infos": len(self.infos),
            },
            "findings": [finding.to_dict() for finding in self.findings],
        }

    def to_markdown(self) -> str:
        lines = [
            f"# Placement check — {self.module}",
            "",
            "Independent geometry/rule report for `placement.json`. "
            "Not DRC/LVS/PEX and not an assembly sign-off.",
            "",
            f"- result: **{'PASS' if self.ok else 'FAIL'}**",
            f"- errors: {len(self.errors)} · warnings: {len(self.warnings)} · infos: {len(self.infos)}",
            "",
        ]
        if not self.findings:
            lines.append("No findings.")
        else:
            lines.extend(["| severity | code | finding |", "| --- | --- | --- |"])
            for finding in self.findings:
                message = finding.message.replace("|", "\\|")
                lines.append(f"| {finding.severity} | `{finding.code}` | {message} |")
        lines.append("")
        return "\n".join(lines)


def _is_ancestor(placement: Placement, ancestor: str, node: str) -> bool:
    by_id = placement.by_id()
    cursor = by_id[node].parent if node in by_id else None
    seen: set[str] = set()
    while cursor is not None and cursor in by_id and cursor not in seen:
        if cursor == ancestor:
            return True
        seen.add(cursor)
        cursor = by_id[cursor].parent
    return False


def _describe(box: Box) -> str:
    return f"{box.w:g}×{box.h:g} µm at ({box.x:g}, {box.y:g})"


def _declared_number(rules: Mapping[str, Any], key: str) -> float | None:
    value = rules.get(key)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def check_placement(
    placement: Placement,
    *,
    library_geometry: Iterable[Mapping[str, Any]] | None = None,
    min_gap_um: float | None = None,
) -> PlacementCheck:
    report = PlacementCheck(module=placement.module)

    # -- schema ---------------------------------------------------------
    try:
        schema_errors = placement.validate_schema()
    except PlacementError as exc:  # pragma: no cover - validate_schema returns errors
        schema_errors = [str(exc)]
    for error in schema_errors:
        report.add("P000", "error", f"schema: {error}")

    by_id = placement.by_id()
    if len(by_id) != len(placement.boxes):
        report.add("P001", "error", "duplicate box ids make the placement ambiguous")

    for box in placement.boxes:
        if not box.box.is_valid():
            report.add("P002", "error", "invalid rectangle", box.id)
        if box.parent is not None and box.parent not in by_id:
            report.add("P003", "error", f"unknown parent {box.parent!r}", box.id)

    if not report.ok:
        # Geometry results would be noise while the structure is broken.
        return report

    # -- containment ----------------------------------------------------
    for box in placement.boxes:
        if box.parent is None:
            continue
        parent = by_id[box.parent]
        if not parent.box.contains(box.box):
            report.add(
                "P004",
                "error",
                f"{box.id} ({_describe(box.box)}) is not inside its parent {parent.id} "
                f"({_describe(parent.box)})",
                box.id,
                parent.id,
            )

    # -- overlap --------------------------------------------------------
    for parent_id in sorted({box.parent for box in placement.boxes}, key=lambda v: (v is not None, v or "")):
        siblings = [box for box in placement.boxes if box.parent == parent_id]
        for index, left in enumerate(siblings):
            for right in siblings[index + 1 :]:
                area = left.box.intersection_area(right.box)
                if area > GEOM_EPS:
                    report.add(
                        "P005",
                        "error",
                        f"overlap of {area:.6g} µm² between {left.id} and {right.id}",
                        left.id,
                        right.id,
                    )

    # -- declared spacing ----------------------------------------------
    rules = placement.rules or {}
    gap = min_gap_um if min_gap_um is not None else _declared_number(rules, "min_gap_um")
    if gap is not None:
        for parent_id in sorted({box.parent for box in placement.boxes}, key=lambda v: (v is not None, v or "")):
            siblings = [box for box in placement.boxes if box.parent == parent_id]
            for index, left in enumerate(siblings):
                for right in siblings[index + 1 :]:
                    actual, relation = left.box.gap_to(right.box)
                    if actual < gap - GEOM_EPS:
                        shown = 0.0 if actual < GEOM_EPS else actual
                        report.add(
                            "P010",
                            "warning",
                            f"{relation} gap {shown:g} µm between {left.id} and {right.id} "
                            f"is below declared min_gap_um={gap:g}",
                            left.id,
                            right.id,
                        )

    dnw_gap = _declared_number(rules, "dnw_gap_um")
    if dnw_gap is not None:
        dnws = [box for box in placement.boxes if box.kind == "dnw"]
        for index, left in enumerate(dnws):
            for right in dnws[index + 1 :]:
                if _is_ancestor(placement, left.id, right.id) or _is_ancestor(placement, right.id, left.id):
                    continue
                actual, relation = left.box.gap_to(right.box)
                if actual < dnw_gap - GEOM_EPS:
                    shown = 0.0 if actual < GEOM_EPS else actual
                    report.add(
                        "P011",
                        "warning",
                        f"DNW {relation} gap {shown:g} µm between {left.id} and {right.id} "
                        f"is below declared dnw_gap_um={dnw_gap:g}",
                        left.id,
                        right.id,
                    )

    guards = rules.get("guard_um") or {}
    if isinstance(guards, Mapping):
        for child_id, guard_value in guards.items():
            child = by_id.get(str(child_id))
            if child is None or child.parent is None:
                continue
            parent = by_id[child.parent]
            inset = min(
                child.box.x - parent.box.x,
                child.box.y - parent.box.y,
                parent.box.right - child.box.right,
                parent.box.bottom - child.box.bottom,
            )
            try:
                required = float(guard_value)
            except (TypeError, ValueError):
                continue
            if inset < required - GEOM_EPS:
                report.add(
                    "P012",
                    "warning",
                    f"{child.id} inset {inset:g} µm inside {parent.id} is below declared guard_um={required:g}",
                    child.id,
                    parent.id,
                )

    # -- envelope and metrics -------------------------------------------
    envelope = placement.envelope()
    bbox = placement.metrics.get("bbox_um") if isinstance(placement.metrics, Mapping) else None
    try:
        declared_w, declared_h = float(bbox[0]), float(bbox[1])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError):
        declared_w = declared_h = None
    if declared_w is None or declared_h is None:
        report.add("P020", "error", "metrics.bbox_um is missing or malformed")
    elif abs(declared_w - envelope.w) > GEOM_EPS or abs(declared_h - envelope.h) > GEOM_EPS:
        report.add(
            "P020",
            "error",
            f"declared bbox {declared_w:g}×{declared_h:g} µm disagrees with computed "
            f"{envelope.w:g}×{envelope.h:g} µm",
        )

    area = float(placement.metrics.get("area_um2", 0.0) or 0.0)
    computed_area = envelope.w * envelope.h
    if abs(area - computed_area) > AREA_EPS:
        report.add(
            "P021",
            "error",
            f"declared area {area:g} µm² disagrees with bbox area {computed_area:g} µm²",
        )

    effective = float(placement.metrics.get("effective_um2", 0.0) or 0.0)
    utilization = placement.metrics.get("utilization")
    if computed_area > 0 and utilization is not None:
        expected = effective / computed_area
        if abs(float(utilization) - expected) > 1e-6:
            report.add(
                "P021",
                "error",
                f"declared utilization {float(utilization):.6f} disagrees with effective/area {expected:.6f}",
            )

    cells = placement.cells()
    occupied = sum(box.box.area for box in cells)
    declared_cells = placement.metrics.get("cells_bbox_um2")
    if declared_cells is not None and abs(float(declared_cells) - occupied) > AREA_EPS:
        report.add(
            "P021",
            "error",
            f"declared cells bbox area {float(declared_cells):g} µm² disagrees with "
            f"the sum of placed cell boxes {occupied:g} µm²",
        )

    # -- known geometry sources -----------------------------------------
    if library_geometry is not None:
        library = {
            str(item.get("bank")): item.get("outer_um")
            for item in library_geometry
            if isinstance(item, Mapping) and item.get("bank")
        }
        for box in placement.boxes:
            if box.kind not in ("well", "pass_bank", "passive", "blackbox"):
                continue
            # Only wells use bank names as groups. Other groups can span several boxes.
            key = box.group if box.kind == "well" and box.group in library else box.id
            if key not in library:
                continue
            try:
                lib_w, lib_h = (float(library[key][0]), float(library[key][1]))
            except (TypeError, ValueError, IndexError):
                continue
            if abs(lib_w - box.box.w) > GEOM_EPS or abs(lib_h - box.box.h) > GEOM_EPS:
                report.add(
                    "P030",
                    "warning",
                    f"canonical geometry is unresolved for {key}: placement has "
                    f"{box.box.w:g}×{box.box.h:g} µm, bank-library has {lib_w:g}×{lib_h:g} µm",
                    box.id,
                )

    # -- states ---------------------------------------------------------
    draft = [box.id for box in placement.boxes if box.state not in FROZEN_STATES]
    if draft:
        report.only_draft = len(draft) == len(placement.boxes)
        report.add(
            "P031",
            "info",
            f"{len(draft)} of {len(placement.boxes)} boxes are not frozen; "
            "assembly stays blocked until each macro is frozen",
        )
    return report
