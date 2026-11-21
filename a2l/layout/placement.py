"""Placement artifact: machine-readable coordinates for a placed arrangement.

This module owns the *data*: boxes, parent/child containment, declared rules,
metrics and provenance. It deliberately does not re-pack, resize or freeze
anything. Two independent consumers read the same JSON:

- ``placement_checks.py`` recomputes overlaps, containment, gaps and metrics;
- ``placement_svg.py`` draws the boxes without adding geometry of its own.

The current adapter captures the arrangement produced by the draft LDO
white-line compiler. That is a migration step, not a new placement authority:
the artifact stays ``draft`` until the owner freezes the placed macros, and it
does not become an assembly baseline or a DRC/LVS/PEX claim (see ``WORKFLOW.md``
and ``ARCHITECTURE.md``).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .contracts import State

PLACEMENT_FORMAT = "a2l-placement/0.1"
UNITS = "um"
GRID_UM = 1e-6
EPS = 1e-6

KNOWN_KINDS = ("dnw", "pass_bank", "well", "passive", "blackbox")
KNOWN_STATES = tuple(state.value for state in State)


class PlacementError(ValueError):
    """Raised when a placement document cannot be interpreted."""


def _r(value: float) -> float:
    """Round to the 1e-6 um grid and normalise negative zero."""
    rounded = round(float(value), 6)
    return 0.0 if rounded == 0 else rounded


def _finite(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


@dataclass(frozen=True)
class Box:
    """An axis-aligned rectangle in micrometres, y down."""

    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def area(self) -> float:
        return self.w * self.h

    @property
    def center(self) -> tuple[float, float]:
        return (self.x + self.w / 2.0, self.y + self.h / 2.0)

    def to_dict(self) -> dict[str, float]:
        return {"x": _r(self.x), "y": _r(self.y), "w": _r(self.w), "h": _r(self.h)}

    def quantized(self) -> "Box":
        """Snap to the declared 1e-6 um grid (sub-picometre rounding)."""
        return Box(_r(self.x), _r(self.y), _r(self.w), _r(self.h))

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Box":
        try:
            return cls(
                x=float(data["x"]),
                y=float(data["y"]),
                w=float(data["w"]),
                h=float(data["h"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PlacementError(f"box needs numeric x/y/w/h: {data!r}") from exc

    def is_valid(self) -> bool:
        return all(_finite(v) for v in (self.x, self.y, self.w, self.h)) and self.w > 0 and self.h > 0

    def contains(self, other: "Box", eps: float = EPS) -> bool:
        return (
            other.x >= self.x - eps
            and other.y >= self.y - eps
            and other.right <= self.right + eps
            and other.bottom <= self.bottom + eps
        )

    def intersection_area(self, other: "Box") -> float:
        ox = min(self.right, other.right) - max(self.x, other.x)
        oy = min(self.bottom, other.bottom) - max(self.y, other.y)
        if ox <= 0.0 or oy <= 0.0:
            return 0.0
        return ox * oy

    def gap_to(self, other: "Box") -> tuple[float, str]:
        """Return (gap, relation) with relation in overlap/horizontal/vertical/diagonal.

        A ``gap`` of zero means the boxes touch along one side. The value is
        negative only when the boxes overlap.
        """
        ox = min(self.right, other.right) - max(self.x, other.x)
        oy = min(self.bottom, other.bottom) - max(self.y, other.y)
        if ox > 0.0 and oy > 0.0:
            return -min(ox, oy), "overlap"
        if ox > 0.0:
            return -oy, "vertical"
        if oy > 0.0:
            return -ox, "horizontal"
        return math.hypot(-ox, -oy), "diagonal"


@dataclass(frozen=True)
class PlacedBox:
    """One placed node: a macro, a passive, a block or a containing region."""

    id: str
    kind: str
    box: Box
    state: str = State.DRAFT.value
    role: str = ""
    group: str = ""
    parent: str | None = None
    well: str | None = None
    members: tuple[str, ...] = ()
    geometry_source: str = ""
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "kind": self.kind,
            "role": self.role,
            "group": self.group,
            "parent": self.parent,
            "state": self.state,
            **self.box.to_dict(),
        }
        if self.well:
            data["well"] = self.well
        if self.members:
            data["members"] = list(self.members)
        if self.geometry_source:
            data["geometry_source"] = self.geometry_source
        if self.note:
            data["note"] = self.note
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PlacedBox":
        try:
            box_id = str(data["id"]).strip()
            kind = str(data["kind"]).strip()
        except KeyError as exc:
            raise PlacementError(f"placed box needs id/kind: {data!r}") from exc
        if not box_id:
            raise PlacementError("placed box id must not be empty")
        parent = data.get("parent")
        return cls(
            id=box_id,
            kind=kind,
            box=Box.from_dict(data),
            state=str(data.get("state") or State.DRAFT.value),
            role=str(data.get("role") or ""),
            group=str(data.get("group") or ""),
            parent=None if parent in (None, "") else str(parent),
            well=(str(data["well"]) if data.get("well") else None),
            members=tuple(str(m) for m in (data.get("members") or ())),
            geometry_source=str(data.get("geometry_source") or ""),
            note=str(data.get("note") or ""),
        )


@dataclass(frozen=True)
class Placement:
    """A complete candidate arrangement with provenance and declared rules."""

    module: str
    boxes: tuple[PlacedBox, ...]
    rules: Mapping[str, Any] = field(default_factory=dict)
    metrics: Mapping[str, Any] = field(default_factory=dict)
    source: Mapping[str, Any] = field(default_factory=dict)
    status: str = "candidate arrangement for review"
    assembly: Mapping[str, Any] = field(default_factory=dict)
    open_items: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    format: str = PLACEMENT_FORMAT
    units: str = UNITS
    grid_um: float = GRID_UM

    # -- queries ---------------------------------------------------------
    def by_id(self) -> dict[str, PlacedBox]:
        return {box.id: box for box in self.boxes}

    def get(self, box_id: str) -> PlacedBox:
        try:
            return self.by_id()[box_id]
        except KeyError as exc:
            raise PlacementError(f"unknown box: {box_id}") from exc

    def children(self, parent: str | None) -> tuple[PlacedBox, ...]:
        return tuple(box for box in self.boxes if box.parent == parent)

    def leaves(self) -> tuple[PlacedBox, ...]:
        """Nodes with no children (includes empty containing regions)."""
        parents = {box.parent for box in self.boxes if box.parent}
        return tuple(box for box in self.boxes if box.id not in parents)

    def cells(self) -> tuple[PlacedBox, ...]:
        """Placed macros/cells: everything that is not a containing region."""
        return tuple(box for box in self.boxes if box.kind not in ("dnw", "pass_bank"))

    def count_by_kind(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for box in self.boxes:
            counts[box.kind] = counts.get(box.kind, 0) + 1
        return dict(sorted(counts.items()))

    def envelope(self) -> Box:
        """Union of the top-level boxes; the placement's real bounding box."""
        top = [box.box for box in self.boxes if box.parent is None]
        if not top:
            top = [box.box for box in self.boxes]
        if not top:
            return Box(0.0, 0.0, 0.0, 0.0)
        x0 = min(box.x for box in top)
        y0 = min(box.y for box in top)
        x1 = max(box.right for box in top)
        y1 = max(box.bottom for box in top)
        return Box(x0, y0, x1 - x0, y1 - y0)

    def is_assembly_ready(self) -> bool:
        return bool(self.boxes) and all(
            box.state in (State.FROZEN_STRUCTURAL.value, State.VERIFIED_SELECTED_RULES.value)
            for box in self.boxes
        )

    def with_boxes(self, boxes: Iterable[PlacedBox]) -> "Placement":
        return replace(self, boxes=tuple(boxes))

    # -- schema ----------------------------------------------------------
    def validate_schema(self) -> list[str]:
        """Structural validation only; geometry belongs to the checker."""
        errors: list[str] = []
        if self.format != PLACEMENT_FORMAT:
            errors.append(f"unsupported format: {self.format!r}")
        if self.units != UNITS:
            errors.append(f"units must be {UNITS!r}, got {self.units!r}")
        if not self.module:
            errors.append("module is required")
        if not (_finite(self.grid_um) and self.grid_um > 0):
            errors.append(f"grid_um must be positive, got {self.grid_um!r}")
        seen: set[str] = set()
        for box in self.boxes:
            if box.id in seen:
                errors.append(f"duplicate box id: {box.id}")
            seen.add(box.id)
            if box.kind not in KNOWN_KINDS:
                errors.append(f"{box.id}: unknown kind {box.kind!r}")
            if box.state not in KNOWN_STATES:
                errors.append(f"{box.id}: unknown state {box.state!r}")
            if not box.box.is_valid():
                errors.append(f"{box.id}: invalid box {box.box!r}")
            if self.grid_um > 0:
                for name, value in (
                    ("x", box.box.x),
                    ("y", box.box.y),
                    ("w", box.box.w),
                    ("h", box.box.h),
                ):
                    units = value / self.grid_um
                    if abs(units - round(units)) > 1e-6:
                        errors.append(f"{box.id}.{name} is off the {self.grid_um:g} um grid: {value!r}")
        ids = {box.id for box in self.boxes}
        by_id = self.by_id()
        for box in self.boxes:
            if box.parent is not None:
                if box.parent == box.id:
                    errors.append(f"{box.id}: cannot be its own parent")
                elif box.parent not in ids:
                    errors.append(f"{box.id}: unknown parent {box.parent!r}")
        # parent cycles
        for box in self.boxes:
            seen_ids: set[str] = set()
            cursor: str | None = box.id
            while cursor is not None and cursor in by_id:
                if cursor in seen_ids:
                    errors.append(f"parent cycle at {cursor}")
                    break
                seen_ids.add(cursor)
                cursor = by_id[cursor].parent
        if not isinstance(self.metrics, Mapping) or "bbox_um" not in self.metrics:
            errors.append("metrics.bbox_um is required")
        return errors

    def require_valid(self) -> None:
        errors = self.validate_schema()
        if errors:
            raise PlacementError("; ".join(errors))

    # -- serialisation ---------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "module": self.module,
            "status": self.status,
            "units": self.units,
            "grid_um": _r(self.grid_um),
            "source": dict(self.source),
            "rules": dict(self.rules),
            "boxes": [box.to_dict() for box in self.boxes],
            "metrics": dict(self.metrics),
            "assembly": dict(self.assembly),
            "open_items": list(self.open_items),
            "notes": list(self.notes),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Placement":
        try:
            boxes = tuple(PlacedBox.from_dict(item) for item in data.get("boxes", ()))
        except TypeError as exc:
            raise PlacementError("boxes must be a list") from exc
        placement = cls(
            module=str(data.get("module") or ""),
            boxes=boxes,
            rules=dict(data.get("rules") or {}),
            metrics=dict(data.get("metrics") or {}),
            source=dict(data.get("source") or {}),
            status=str(data.get("status") or ""),
            assembly=dict(data.get("assembly") or {}),
            open_items=tuple(str(item) for item in (data.get("open_items") or ())),
            notes=tuple(str(item) for item in (data.get("notes") or ())),
            format=str(data.get("format") or PLACEMENT_FORMAT),
            units=str(data.get("units") or UNITS),
            grid_um=float(data.get("grid_um") or GRID_UM),
        )
        placement.require_valid()
        return placement

    @classmethod
    def load(cls, path: str | Path) -> "Placement":
        target = Path(path)
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PlacementError(f"cannot read placement {target}: {exc}") from exc
        if not isinstance(data, Mapping):
            raise PlacementError(f"{target}: top-level JSON must be an object")
        return cls.from_dict(data)


def _members_by_group(manifest: Mapping[str, Any]) -> dict[str, tuple[str, ...]]:
    members: dict[str, list[str]] = {}
    for cluster in manifest.get("device_clusters") or ():
        if not isinstance(cluster, Mapping):
            continue
        group = str(cluster.get("group") or "")
        for member in cluster.get("members") or ():
            bucket = members.setdefault(group, [])
            name = str(member)
            if name not in bucket:
                bucket.append(name)
    return {group: tuple(names) for group, names in members.items()}


def _box_from(manifest: Mapping[str, Any], key: str) -> Box:
    try:
        return Box(
            x=float(manifest[key]["x"]),
            y=float(manifest[key]["y"]),
            w=float(manifest[key]["w"]),
            h=float(manifest[key]["h"]),
        ).quantized()
    except (KeyError, TypeError, ValueError) as exc:
        raise PlacementError(f"white-line manifest has no usable {key!r} geometry") from exc


def rules_from_white_line_input(data: Mapping[str, Any]) -> dict[str, Any]:
    """Declared rules with provenance, copied from the white-line constraints."""
    rules = data.get("rules") or {}
    return {
        "min_gap_um": _r(rules.get("group_gap_um", 2.0)),
        "min_gap_scope": "siblings",
        "dnw_gap_um": _r(rules.get("dnw_gap_um", 8.0)),
        "guard_um": {
            "PASS_XM61": _r(float(rules.get("pass_ring_width_um", 2.0)) + float(rules.get("pass_ring_gap_um", 2.0)))
        },
        "provenance": [
            "min_gap_um = white-line-input rules.group_gap_um",
            "dnw_gap_um = white-line-input rules.dnw_gap_um",
            "guard_um = pass_ring_width_um + pass_ring_gap_um",
            "layout heuristics, not SKY130 PDK rules",
        ],
    }


def placement_from_white_line(
    manifest: Mapping[str, Any],
    *,
    source: Mapping[str, Any],
    rules: Mapping[str, Any] | None = None,
    states: Mapping[str, str] | None = None,
    open_items: Sequence[str] = (),
    notes: Sequence[str] = (),
) -> Placement:
    """Capture the existing white-line arrangement as a placement artifact.

    Coordinates are copied, not recomputed. Nothing is re-packed or resized;
    the adapter only assigns parent/child relations and provenance.
    """
    if not isinstance(manifest, Mapping) or not manifest.get("blocks"):
        raise PlacementError("white-line manifest has no blocks")
    states = dict(states or {})

    def state_of(box_id: str) -> str:
        state = str(states.get(box_id, State.DRAFT.value))
        if state not in KNOWN_STATES:
            raise PlacementError(f"{box_id}: unknown state {state!r}")
        return state

    members = _members_by_group(manifest)
    boxes: list[PlacedBox] = []

    dnw1 = _box_from(manifest, "dnw1")
    boxes.append(
        PlacedBox(
            id="DNW1",
            kind="dnw",
            role="core_region",
            box=dnw1,
            state=state_of("DNW1"),
            geometry_source="white-line-manifest.dnw1",
            note="DNW1 enclosure of the MOS banks and passives",
        )
    )

    pass_box = _box_from(manifest, "pass")
    boxes.append(
        PlacedBox(
            id="PASS_XM61",
            kind="pass_bank",
            role="pass",
            group="PASS",
            box=pass_box,
            state=state_of("PASS_XM61"),
            members=("XM61",),
            geometry_source="white-line-manifest.pass",
            note="pass bank outer envelope including its guard; arrangement %s"
            % (manifest.get("pass", {}).get("arrangement") or "?"),
        )
    )

    dnw2 = _box_from(manifest, "dnw2")
    boxes.append(
        PlacedBox(
            id="DNW2",
            kind="dnw",
            role="pass_bank",
            group="PASS",
            parent="PASS_XM61",
            box=dnw2,
            state=state_of("DNW2"),
            geometry_source="white-line-manifest.dnw2",
            note="DNW2 around XM61; parent inset is the pass guard",
        )
    )

    for block in manifest["blocks"]:
        if not isinstance(block, Mapping) or not block.get("name"):
            raise PlacementError(f"malformed white-line block: {block!r}")
        name = str(block["name"])
        kind = str(block.get("kind") or "")
        if kind not in ("well", "passive", "blackbox"):
            raise PlacementError(f"{name}: unsupported white-line block kind {kind!r}")
        group = str(block.get("group") or "")
        boxes.append(
            PlacedBox(
                id=name,
                kind=kind,
                role=kind,
                group=group,
                parent="DNW1",
                box=Box(
                    x=float(block["x"]),
                    y=float(block["y"]),
                    w=float(block["w"]),
                    h=float(block["h"]),
                ).quantized(),
                state=state_of(name),
                well=(str(block["well"]) if block.get("well") else None),
                members=members.get(group, ()) if kind == "well" else (),
                geometry_source="white-line-manifest.blocks",
            )
        )

    bbox = [float(manifest.get("bbox_um", [0.0, 0.0])[0]), float(manifest.get("bbox_um", [0.0, 0.0])[1])]
    area = float(manifest.get("area_um2", bbox[0] * bbox[1]))
    effective = float(manifest.get("effective_um2", 0.0))
    utilization = float(manifest.get("utilization", effective / area if area else 0.0))
    aspect = float(manifest.get("aspect_w_over_h", bbox[0] / bbox[1] if bbox[1] else 0.0))
    occupied = sum(box.box.area for box in boxes if box.kind not in ("dnw", "pass_bank"))
    metrics = {
        "bbox_um": [_r(bbox[0]), _r(bbox[1])],
        "area_um2": _r(area),
        "effective_um2": _r(effective),
        "utilization": round(utilization, 6),
        "aspect_w_over_h": round(aspect, 6),
        "cells_bbox_um2": _r(occupied),
        "placed_boxes": len(boxes),
        "by_kind": dict(sorted({k: sum(1 for b in boxes if b.kind == k) for k in {b.kind for b in boxes}}.items())),
        "source": "white-line-manifest",
    }
    placement = Placement(
        module=str(manifest.get("module") or source.get("module") or ""),
        boxes=tuple(boxes),
        rules=dict(rules or {}),
        metrics=metrics,
        source=dict(source),
        status="candidate arrangement for review; not DRC/LVS/PEX; not an assembly baseline",
        open_items=tuple(str(item) for item in open_items),
        notes=tuple(str(item) for item in notes),
    )
    draft = [box.id for box in boxes if box.state not in (State.FROZEN_STRUCTURAL.value, State.VERIFIED_SELECTED_RULES.value)]
    placement = replace(
        placement,
        assembly={
            "gate": "G4/G5: only frozen_structural or verified_selected_rules boxes may feed assembly",
            "ready": placement.is_assembly_ready(),
            "blocked_by": ([] if not draft else [f"{len(draft)} of {len(boxes)} boxes are not frozen"]),
        },
    )
    return placement
