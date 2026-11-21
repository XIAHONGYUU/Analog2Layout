"""Render a placement artifact to SVG.

The renderer reads coordinates from the placement JSON; it never re-packs or
adjusts a box. Solid outlines are placed boxes, dashed outlines are containing
regions (DNW / pass envelope), and a right-hand index keeps full names readable
without writing over small boxes.
"""
from __future__ import annotations

from ..svg import FAINT, GUIDE, INK, MUTED, SVGCanvas
from .placement import Box, PlacedBox, Placement

PAPER = "#ffffff"
WELL_FILL = "#dbeafe"
WELL_INK = "#2563eb"
PASSIVE_FILL = "#dcfce7"
PASSIVE_INK = "#15803d"
BLACKBOX_FILL = "#f3f4f6"
BLACKBOX_INK = "#6b7280"
PASS_FILL = "#fee2e2"
PASS_INK = "#dc2626"
DNW_INK = "#9ca3af"

SHORT_SUFFIXES = ("_BANK_NW", "_BANK_PW", "_BANK", "_NW", "_PW")


def _short(name: str) -> str:
    for suffix in SHORT_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def _estimate_width(text: str, size: float) -> float:
    return len(text) * size * 0.62


def _fits(text: str, size: float, box: Box) -> bool:
    return _estimate_width(text, size) <= box.w - 1.2 and size + 0.8 <= box.h


def _label(canvas: SVGCanvas, x: float, y: float, text: str, *, size: float, fill: str, weight: str = "normal") -> None:
    """Text with a paper backing so a container label survives later boxes."""
    width = _estimate_width(text, size)
    canvas.rect(x - 0.5, y - size * 0.75, width + 1.0, size * 1.5, fill=PAPER, stroke="none", stroke_width=0.0)
    canvas.text(x, y, text, size=size, fill=fill, weight=weight)


def _depth(placement: Placement, placed: PlacedBox) -> int:
    depth = 0
    cursor = placed.parent
    by_id = placement.by_id()
    while cursor is not None and cursor in by_id:
        depth += 1
        cursor = by_id[cursor].parent
    return depth


def _draw_box(canvas: SVGCanvas, placed: PlacedBox, ox: float, oy: float) -> None:
    box = placed.box
    x, y = ox + box.x, oy + box.y
    if placed.kind == "dnw":
        canvas.rect(x, y, box.w, box.h, fill="none", stroke=PASS_INK if placed.role == "pass_bank" else GUIDE,
                    stroke_width=0.45, dash="3.0,2.0")
        return
    if placed.kind == "pass_bank":
        canvas.rect(x, y, box.w, box.h, fill=PASS_FILL, stroke=PASS_INK, stroke_width=0.45, dash="2.5,1.6", opacity=0.75)
        return

    fill, stroke = {
        "well": (WELL_FILL, WELL_INK),
        "passive": (PASSIVE_FILL, PASSIVE_INK),
        "blackbox": (BLACKBOX_FILL, BLACKBOX_INK),
    }.get(placed.kind, (PAPER, INK))
    canvas.rect(
        x,
        y,
        box.w,
        box.h,
        fill=fill,
        stroke=stroke,
        stroke_width=0.4,
        dash="1.6,1.2" if placed.kind == "blackbox" else None,
    )

    label = _short(placed.id)
    size = 2.0
    if _fits(label, size, box):
        canvas.text(x + box.w / 2.0, y + box.h / 2.0, label, size=size, fill=INK, anchor="middle")
    elif _fits(label, 1.8, Box(0.0, 0.0, box.h, box.w)):
        canvas.text(x + box.w / 2.0, y + box.h / 2.0, label, size=1.8, fill=INK, anchor="middle", rotate=-90)
    if placed.well:
        canvas.text(x + box.w - 0.9, y + box.h - 1.2, placed.well, size=1.5, fill=MUTED, anchor="end")
    elif placed.members:
        canvas.text(
            x + box.w - 0.9,
            y + box.h - 1.2,
            f"{len(placed.members)} dev",
            size=1.5,
            fill=MUTED,
            anchor="end",
        )


def _draw_dimensions(canvas: SVGCanvas, envelope: Box, ox: float, oy: float) -> None:
    left = ox + envelope.x
    right = ox + envelope.right
    top = oy + envelope.y
    bottom = oy + envelope.bottom

    canvas.line(left, top - 6.0, right, top - 6.0, stroke=MUTED, stroke_width=0.35, marker_start=True, marker_end=True)
    canvas.text((left + right) / 2.0, top - 8.4, f"W = {envelope.w:.2f} µm", size=2.2, fill=MUTED, anchor="middle")

    canvas.line(left - 4.0, top, left - 4.0, bottom, stroke=MUTED, stroke_width=0.35, marker_start=True, marker_end=True)
    canvas.text(left - 5.8, (top + bottom) / 2.0, f"H = {envelope.h:.2f} µm", size=2.2, fill=MUTED, anchor="middle", rotate=-90)


def _draw_index(canvas: SVGCanvas, placement: Placement, x: float, y: float, width: float) -> None:
    canvas.text(x, y, "PLACED BOXES", size=2.3, fill=INK, weight="bold")
    canvas.line(x, y + 2.2, x + width, y + 2.2, stroke=FAINT, stroke_width=0.3)
    row = y + 6.0
    ordered = sorted(placement.boxes, key=lambda item: (item.box.y, item.box.x, item.id))
    swatch = {
        "well": WELL_FILL,
        "passive": PASSIVE_FILL,
        "blackbox": BLACKBOX_FILL,
        "pass_bank": PASS_FILL,
        "dnw": PAPER,
    }
    for placed in ordered:
        region = placed.kind in ("dnw", "pass_bank")
        canvas.rect(
            x,
            row - 1.4,
            2.2,
            2.2,
            fill=swatch.get(placed.kind, PAPER),
            stroke=INK,
            stroke_width=0.25,
            dash="0.9,0.7" if region else None,
        )
        canvas.text(x + 3.4, row, _short(placed.id), size=1.9, fill=INK)
        detail = f"{placed.box.w:.2f}×{placed.box.h:.2f}"
        canvas.text(x + width, row, detail, size=1.6, fill=MUTED, anchor="end")
        row += 3.5


def render_placement_svg(placement: Placement, *, title: str | None = None) -> str:
    envelope = placement.envelope()
    pad_left, pad_top, pad_right, pad_bottom = 10.0, 44.0, 4.0, 14.0
    index_width = 74.0
    width = envelope.w + pad_left + pad_right + index_width
    index_height = len(placement.boxes) * 3.5 + pad_top + pad_bottom
    height = max(envelope.h + pad_top + pad_bottom, index_height, 96.0)
    canvas = SVGCanvas(width, height, scale=6.0)
    ox, oy = pad_left, pad_top

    meta = placement.metrics or {}
    counts = placement.count_by_kind()
    subtitle = (
        f"{meta.get('placed_boxes', len(placement.boxes))} boxes "
        f"(well {counts.get('well', 0)} · passive {counts.get('passive', 0)} · blackbox {counts.get('blackbox', 0)} · "
        f"dnw {counts.get('dnw', 0)} · pass {counts.get('pass_bank', 0)})  ·  "
        f"bbox {envelope.w:.2f} × {envelope.h:.2f} µm  ·  {float(meta.get('area_um2', 0.0)):.1f} µm²  ·  "
        f"util {float(meta.get('utilization', 0.0)) * 100:.1f}%  ·  AR {float(meta.get('aspect_w_over_h', 0.0)):.2f}"
    )
    canvas.text(6.0, 8.0, title or f"{placement.module} — placement (draft candidate)", size=4.4, fill=INK, weight="bold")
    canvas.text(6.0, 14.6, subtitle, size=2.6, fill=MUTED)
    canvas.text(
        6.0,
        19.6,
        "candidate arrangement for review  ·  not DRC/LVS/PEX  ·  not an assembly baseline",
        size=2.3,
        fill=MUTED,
    )

    ordered = sorted(
        placement.boxes,
        key=lambda item: (_depth(placement, item), item.box.y, item.box.x, item.id),
    )
    for placed in ordered:
        _draw_box(canvas, placed, ox, oy)

    # container labels last, so a covering leaf cannot hide them
    for placed in ordered:
        if placed.kind == "dnw":
            _label(canvas, ox + placed.box.x + 0.8, oy + placed.box.y - 1.4, placed.id, size=2.0, fill=MUTED)
        elif placed.kind == "pass_bank":
            _label(
                canvas,
                ox + placed.box.x + 1.2,
                oy + placed.box.y - 1.6,
                f"{placed.id} · XM61",
                size=2.1,
                fill=PASS_INK,
                weight="bold",
            )

    pass_region = next((item for item in placement.boxes if item.kind == "pass_bank"), None)
    if pass_region is not None:
        cx = ox + pass_region.box.x + pass_region.box.w / 2.0
        cy = oy + pass_region.box.y + pass_region.box.h / 2.0
        canvas.text(cx, cy - 1.4, "XM61 pass bank · 6 sub-banks", size=2.2, fill=PASS_INK, anchor="middle")
        canvas.text(cx, cy + 2.2, "internals stay in white-line-manifest", size=2.0, fill=MUTED, anchor="middle")

    _draw_dimensions(canvas, envelope, ox, oy)
    _draw_index(canvas, placement, ox + envelope.w + 8.0, oy, index_width - 10.0)

    rules = placement.rules or {}
    guards = rules.get("guard_um") or {}
    guard_text = ", ".join(f"{key} {value:g} µm" for key, value in guards.items()) if guards else "n/a"
    footer = (
        f"declared rules: min_gap {rules.get('min_gap_um', '?')} µm (siblings) · "
        f"dnw_gap {rules.get('dnw_gap_um', '?')} µm · guard {guard_text}  ·  "
        f"source {placement.source.get('kind', '?')} · checks in placement-check.md"
    )
    canvas.text(6.0, height - 5.0, footer, size=2.0, fill=MUTED)
    return canvas.render(
        title=title or f"{placement.module} — placement",
        aria_label=f"Placement artifact for {placement.module}",
    )
