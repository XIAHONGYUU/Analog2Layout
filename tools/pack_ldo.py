"""Optional scheme C LDO experiment. All outputs are draft, outside signed inputs."""
from __future__ import annotations

import argparse
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from a2l.layout.placement import Box, Placement
from a2l.layout.placement_checks import check_placement
from a2l.layout.placement_svg import render_placement_svg
from a2l.layout.structure import check_structure

LDO = ROOT / "examples/sky130_ldo_01v8"
BASE = LDO / "placement/placement.json"
LIB = ROOT / "out/ldo-scheme-c/bank-library.json"
OUT = ROOT / "out/ldo-packing"
S = 100  # exact 0.01 um DNW1 grid
MICRO = 1000000  # preserve PASS height from placement.json


def units(x, scale=S):
    value = Decimal(str(x)) * scale
    if value != int(value):
        raise ValueError(f"{x} is off the 1/{scale} grid")
    return int(value)


def dimensions(p):
    return {b.id: (units(b.box.w), units(b.box.h)) for b in p.children("DNW1")}


def rules(p):
    margin = json.loads((LDO / "white-line-input.json").read_text())["rules"]["dnw_margin_um"]
    gap = p.rules["min_gap_um"]
    guard = p.rules["guard_um"]["PASS_XM61"]
    return units(gap), units(margin), units(max(gap, p.rules["dnw_gap_um"] - guard))


def materialize(p, coords, mode):
    sizes = dimensions(p)
    if set(coords) != set(sizes) or mode not in ("right", "below"):
        raise ValueError("incomplete coordinates or unknown mode")
    _, margin, sep = rules(p)
    w, h = [max(coords[k][i] + size[i] for k, size in sizes.items()) + 2*margin
            for i in (0, 1)]
    guard = p.rules["guard_um"]["PASS_XM61"]
    x, y = ((w+sep)/S, 0) if mode == "right" else (0, (h+sep)/S)
    boxes = {"DNW1": Box(0, 0, w/S, h/S),
             "PASS_XM61": replace(p.get("PASS_XM61").box, x=x, y=y),
             "DNW2": replace(p.get("DNW2").box, x=x+guard, y=y+guard)}
    for key, (cx, cy) in coords.items():
        boxes[key] = replace(p.get(key).box, x=(cx+margin)/S, y=(cy+margin)/S)
    trial = p.with_boxes(replace(b, box=boxes[b.id].quantized(), geometry_source="scheme C draft")
                         for b in p.boxes)
    env = trial.envelope()
    metrics = dict(p.metrics, bbox_um=[env.w, env.h], area_um2=round(env.area, 6),
                   utilization=round(p.metrics["effective_um2"]/env.area, 6),
                   aspect_w_over_h=round(env.w/env.h, 6), source="scheme C draft")
    return replace(trial, metrics=metrics, source=dict(p.source, kind="scheme C",
                   path=str(BASE.relative_to(ROOT)), sha256=sha256(BASE.read_bytes()).hexdigest(),
                   arrangement=mode), open_items=("Owner review pending. Draft macros, no routing.",),
                   notes=("No rotation or shared boundaries. Separate XR4/XR5/XR6.",))


def validate(base, trial, library):
    """Recheck serialized placements without importing OR-Tools."""
    trial.require_valid()
    if trial.metrics["effective_um2"] != base.metrics["effective_um2"]:
        raise ValueError("effective area drift")
    if trial.rules != base.rules or trial.by_id().keys() != base.by_id().keys():
        raise ValueError("rules or identity drift")
    expected = {}
    margin = rules(base)[1]/S
    for b in trial.boxes:
        old = base.get(b.id)
        if replace(b, box=old.box, geometry_source=old.geometry_source) != old:
            raise ValueError(f"identity drift: {b.id}")
        if b.id != "DNW1" and (b.box.w, b.box.h) != (old.box.w, old.box.h):
            raise ValueError(f"resized {b.id}")
        if b.parent == "DNW1":
            d = trial.get("DNW1").box
            if min(b.box.x-d.x, b.box.y-d.y, d.right-b.box.right, d.bottom-b.box.bottom) < margin-1e-6:
                raise ValueError(f"margin: {b.id}")
        if b.kind in ("well", "pass_bank"):
            expected[b.group if b.kind == "well" else b.id] = b.box
    if sorted(expected) != sorted(row["bank"] for row in library):
        raise ValueError("incomplete library")
    for row in library:
        box = expected[row["bank"]]
        if [units(v, MICRO) for v in (box.w, box.h)] != [round(v*MICRO) for v in row["outer_um"]]:
            raise ValueError("library size mismatch")
    parent = trial.get("PASS_XM61").box
    child = trial.get("DNW2").box
    guard = base.rules["guard_um"]["PASS_XM61"]
    if any(abs(x - guard) > 1e-6 for x in (child.x-parent.x, child.y-parent.y,
                                           parent.right-child.right, parent.bottom-child.bottom)):
        raise ValueError("pass guard changed")
    for a, b in combinations(trial.children("DNW1"), 2):
        u, v = a.box, b.box
        if max(v.x-u.right, u.x-v.right, v.y-u.bottom, u.y-v.bottom) < base.rules["min_gap_um"]-1e-6:
            raise ValueError(f"axis spacing: {a.id} and {b.id}")
    structure = json.loads((LDO / "a2-structure.json").read_text())
    if not check_structure(structure, placement=trial.to_dict()).ok:
        raise ValueError("A2 mismatch")
    report = check_placement(trial, library_geometry=library)
    if not report.ok or report.warnings or trial.assembly.get("ready"):
        raise ValueError(report.to_markdown())
    return report


def shelf(p, side=None):
    """First-fit rows, with a transposed sweep for columns. Never rotate a cell."""
    sizes = dimensions(p)
    gap, margin, sep = rules(p)
    bank = p.get("PASS_XM61").box
    best = None
    for axis in (0, 1):
        for order in (list(sizes), sorted(sizes, key=lambda k: -sizes[k][1-axis])):
            for cap in range(max(v[axis] for v in sizes.values()),
                             sum(v[axis]+gap for v in sizes.values())+1, 10):
                rows, coords = [], {}
                for key in order:
                    a, b = sizes[key][axis], sizes[key][1-axis]
                    row = next((r for r in rows if r[0]+gap+a <= cap and r[1] >= b), None)
                    if row is None:
                        row = [-gap, b, sum(r[1]+gap for r in rows)]
                        rows.append(row)
                    xy = row[0]+gap, row[2]
                    coords[key] = xy[::-1] if axis else xy
                    row[0] += gap+a
                dw, dh = [(max(coords[k][i]+v[i] for k, v in sizes.items())+2*margin)/S
                          for i in (0, 1)]
                for mode, area in (("right", (dw+sep/S+bank.w)*max(dh,bank.h)),
                                   ("below", max(dw,bank.w)*(dh+sep/S+bank.h))):
                    if side and mode != side:
                        continue
                    if best is None or area < best[0]:
                        best = area, coords, mode
    return best[1:]


def solve(p, seed_coords, seed_mode, seconds, side=None):
    import ortools
    from ortools.sat.python import cp_model as cp
    m = cp.CpModel()
    sizes = dimensions(p)
    gap, margin, sep = rules(p)
    max_w, max_h = [sum(v[i]+gap for v in sizes.values())+2*margin for i in (0, 1)]
    axes = []
    for i, limit in enumerate((max_w, max_h)):
        pos = {k: m.new_int_var(0, limit-v[i], f"{i}_{k}") for k, v in sizes.items()}
        intervals = [m.new_fixed_size_interval_var(pos[k], v[i]+gap, f"i{i}_{k}")
                     for k, v in sizes.items()]
        extent = m.new_int_var(0, limit, f"extent{i}")
        m.add_max_equality(extent, [pos[k]+v[i]+2*margin for k, v in sizes.items()])
        for k, var in pos.items():
            m.add_hint(var, seed_coords[k][i])
        axes.append((pos, intervals, extent))
    (xs, xi, w), (ys, yi, h) = axes
    m.add_no_overlap_2d(xi, yi)
    padded = m.new_int_var(0, max_w*max_h, "padded")
    m.add_multiplication_equality(padded, [w-2*margin+gap, h-2*margin+gap])
    m.add(padded >= sum((a+gap)*(b+gap) for a,b in sizes.values()))
    bank = p.get("PASS_XM61").box
    right = m.new_bool_var("right")
    if side:
        m.add(right == int(side == "right"))
    m.add_hint(right, seed_mode == "right")
    # Width in 0.01 um, height in 1e-6 um. No rounding the pass envelope down.
    bw, bh = units(bank.w), units(bank.h, MICRO)
    factor = MICRO//S
    width = m.new_int_var(bw, max_w+sep+bw, "width")
    height = m.new_int_var(bh, (max_h+sep)*factor+bh, "height")
    m.add_max_equality(width, [w+right*(sep+bw), bw])
    m.add_max_equality(height, [h*factor+(1-right)*(sep*factor+bh), bh])
    start = materialize(p, seed_coords, seed_mode).envelope()
    area = m.new_int_var(0, round(start.area*S*MICRO), "area")
    m.add_multiplication_equality(area, [width, height])
    m.minimize(area)
    solver = cp.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = 0
    status = solver.solve(m)
    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        raise RuntimeError(solver.status_name(status))
    coords = {k: [solver.value(xs[k]), solver.value(ys[k])] for k in sizes}
    mode = "right" if solver.value(right) else "below"
    info = dict(version=ortools.__version__, status=solver.status_name(status), seconds=solver.wall_time,
                lower_um2=solver.best_objective_bound/(S*MICRO), area_um2=solver.objective_value/(S*MICRO))
    return coords, mode, info


def save(p, trial, library, name):
    trial = Placement.from_dict(json.loads(trial.to_json()))
    report = validate(p, trial, library)
    dest = OUT / name
    dest.mkdir(parents=True, exist_ok=True)
    (dest/"placement.json").write_text(trial.to_json())
    (dest/"placement-check.md").write_text(report.to_markdown())
    (dest/"placement.svg").write_text(render_placement_svg(trial, title=f"LDO / scheme C / {name}"))
    print(name, trial.metrics, flush=True)


def replay(p, library, output=True):
    """Reconstruct the recorded coordinates without a solver installation."""
    raw = (ROOT / "docs/experiments/ldo-scheme-c/runs.json").read_text()
    data = json.loads(raw)
    if (data["base_sha256"] != sha256(BASE.read_bytes()).hexdigest()
            or data["grid_um"] != 1/S
            or data["library_sha256"] != sha256(LIB.read_bytes()).hexdigest()):
        raise ValueError("recorded inputs changed")
    for name, run in data["runs"].items():
        trial = materialize(p, run["xy"], run["mode"])
        if trial.metrics["area_um2"] != run["area"]:
            raise ValueError("recorded area mismatch")
        if "solver" in run and abs(run["solver"]["area_um2"] - run["area"]) > 1e-6:
            raise ValueError("recorded objective mismatch")
        validate(p, trial, library)
        if output:
            save(p, trial, library, "replay/" + name)
    return len(data["runs"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--side", choices=("right", "below"))
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    suffix = "-" + args.side if args.side else ""
    from tools.check_a2_structure import main as check_a2
    if check_a2(["--check", "--strict"]):
        raise SystemExit("A2 artifacts stale")
    from tools.review_scheme_c import review
    review()
    p = Placement.load(BASE)
    library = json.loads(LIB.read_text())
    if args.replay:
        replay(p, library)
        return
    coords, mode = shelf(p, args.side)
    save(p, materialize(p, coords, mode), library, "shelf"+suffix)
    coords, mode, info = solve(p, coords, mode, args.seconds, args.side)
    trial = materialize(p, coords, mode)
    if abs(info["area_um2"] - trial.envelope().area) > 1e-6:
        raise ValueError("solver objective mismatch")
    save(p, trial, library, "cp-sat"+suffix)
    print(info)
    (OUT/f"solve{suffix}.json").write_text(json.dumps(info, indent=2)+"\n")


if __name__ == "__main__":
    main()
