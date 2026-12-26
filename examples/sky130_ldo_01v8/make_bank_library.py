#!/usr/bin/env python3
"""Generate draft scheme C views under out/, leaving the signed library intact."""
from html import escape
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from a2l.layout.primitive import MosRecipe, core_size, pass_finger_width
from tools.check_a2_structure import a1_problems
from tools.build_placement import build

LDO = Path(__file__).resolve().parent
INPUT = LDO / "white-line-input.json"
SPEC = LDO / "bank-specs.json"
MANIFEST = LDO / "white-line-manifest.json"
OUT = ROOT / "out/ldo-scheme-c"
CONT = .17  # inherited schematic contact marker only


def calculate(name, b, devs, recipe):
    array = b["array"]
    rows, cols = array["rows"], array["cols"]
    dummy = b["dummy"]
    sides = dummy["sides"]
    length = b["active_l_um"]
    device = devs[b["members"][0]]
    width = device["W_um"]
    extra = {}
    if name == "PASS_XM61":
        sub = b["sub_banks"]
        br, bc = sub["arrangement"]
        if br * bc != sub["count"] or rows * cols != sub["fingers_each"]:
            raise ValueError("inconsistent XM61 subdivision")
        width = pass_finger_width(device, sub["count"], sub["fingers_each"])
        if width != sub["finger_w_um"]:
            raise ValueError("XM61 finger width mismatch")
        extra = {"arrangement": [br, bc]}
    fw, fh = recipe.cell(length, width)
    dw = dummy["L_um"] + recipe.pitch if sides else 0.0
    core = core_size(rows, cols, fw, fh, sides, dw)
    if extra:
        _, dnw, outer = recipe.pass_sizes(*core, br, bc)
        if dnw != (b["dnw"]["width_um"], b["dnw"]["height_um"]):
            raise ValueError("XM61 DNW mismatch")
    else:
        outer = recipe.outer_size(*core)
        if list(core) != b["core_um"] or dw != dummy["W_um"]:
            raise ValueError(f"{name} core or dummy mismatch")
    if list(outer) != b["outer_um"]:
        raise ValueError(f"{name} outer mismatch: {outer}")
    return dict(bank=name, core_um=list(core), outer_um=list(outer), rows=rows,
                cols=cols, dummy_sides=sides, L=length, W=width, **extra)


def txt(x,y,s,size=12,c='#0f172a',w=400,anchor='start',mono=False):
    fam="'DejaVu Sans Mono',monospace" if mono else "'DejaVu Sans',sans-serif"
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" font-weight="{w}" fill="{c}" text-anchor="{anchor}">{escape(str(s))}</text>'
def rect(x,y,w,h,fill='none',stroke='#0f172a',sw=1,rx=0,dash=None):
    d=f' stroke-dasharray="{dash}"' if dash else ''
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'

def draw_bank(record, b, path, recipe, labels):
    name = record["bank"]
    L, W = record["L"], record["W"]
    rows, cols, ds = record["rows"], record["cols"], record["dummy_sides"]
    cw, ch = recipe.cell(L, W)
    RING, GAP = recipe.ring, recipe.gap
    SD = recipe.pitch / 2
    edge = [b["dummy"]["W_um"]] if ds else []
    widths = edge + [cw] * cols + edge
    slots = len(widths)
    corew, coreh = record["core_um"]
    ow, oh = record["outer_um"]
    # scale
    S=min(900/ow,620/oh,130)
    Wpx=1200; Hpx=800; ox=90; oy=150
    def X(x): return ox+x*S
    def Y(y): return oy+y*S
    def R(x,y,w,h,fill='none',stroke='#0f172a',sw=1,rx=0):
        return rect(X(x),Y(y),w*S,h*S,fill,stroke,sw,rx)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wpx}" height="{Hpx}" viewBox="0 0 {Wpx} {Hpx}">',rect(0,0,Wpx,Hpx,'#f8fafc','none',0)]
    out.append(txt(28,36,f'{name} — bank white-line template',22,'#0f172a',700))
    out.append(txt(28,58,f'{b["type"]} · {rows}×{cols} · {L:g}/{W:g} · dummy {ds} side(s) · vertical poly',9,'#475569',mono=True))
    out.append(txt(28,76,f'core {corew:.2f}×{coreh:.2f} µm · outer {ow:.2f}×{oh:.2f} µm · schematic primitive, not full DRC',8,'#b91c1c',mono=True))
    out.append(R(0,0,ow,oh,'#d1fae5','#0f766e',1.2,2))
    out.append(R(RING,RING,ow-2*RING,oh-2*RING,'#f8fafc','#0f766e',.5,1))
    cx0,cy0=RING+GAP,RING+GAP
    out.append(R(cx0,cy0,corew,coreh,'#f8fafc','#94a3b8',.5,0))
    if len(labels) != b["array"]["fingers"] or set(labels) != set(b["members"]):
        raise ValueError(f"{name} sequence mismatch")
    for r in range(rows):
        xpos=cx0
        for c,cellw in enumerate(widths):
            idx = r * cols + c - len(edge)
            is_dummy = (ds and c in (0, slots-1)) or idx >= len(labels)
            label = "DM" if is_dummy else labels[idx]
            y = cy0 + r * ch
            out.append(R(xpos,y,cellw,ch,'#bbf7d0' if not is_dummy else '#e2e8f0','#16a34a' if not is_dummy else '#94a3b8',.5,0))
            cellL = b["dummy"]["L_um"] if is_dummy else L
            gx=xpos+(cellw-cellL)/2
            out.append(R(gx,y,cellL,ch,'#fecaca' if not is_dummy else '#e2e8f0','#dc2626' if not is_dummy else '#94a3b8',.5,0))
            if not is_dummy:
                n=3 if W>=1.5 else 1
                for j in range(n):
                    yy=y+(ch*(j+1)/(n+1))-CONT/2
                    for xx in (xpos+SD/2, xpos+cellw-SD/2):
                        out.append(R(xx-CONT/2,yy,CONT,CONT,'#111827','none',0,0))
                out.append(txt(X(xpos+cellw/2),Y(y+ch/2)+3,label,8,'#7f1d1d',700,'middle',True))
            xpos += cellw
    # distributed tap contacts on ring
    xs=[RING/2+k*.55 for k in range(int((ow-RING)/.55)+1)]
    ys=[RING/2+k*.55 for k in range(int((oh-RING)/.55)+1)]
    for x in xs:
        for y in (RING/2,oh-RING/2): out.append(R(x-CONT/2,y-CONT/2,CONT,CONT,'#0f766e','none',0,0))
    for y in ys:
        for x in (RING/2,ow-RING/2): out.append(R(x-CONT/2,y-CONT/2,CONT,CONT,'#0f766e','none',0,0))
    out.append(txt(28,790,'diff / poly / licon / dummy / tap ring · no S/D metal route · global placement and DNW are later',8,'#64748b',mono=True))
    out.append('</svg>')
    path.write_text('\n'.join(out),encoding='utf-8')


def draw_pass(record, path, recipe):
    rows, cols = record["arrangement"]
    aw, ah = record["core_um"]
    dw, dh = record["outer_um"]
    ring, gap = recipe.pass_ring, recipe.pass_gap
    wall = ring + 2 * gap
    offset = ring + gap + recipe.margin
    scale = min(900 / dw, 650 / dh)
    def box(x, y, w, h, color):
        return rect(100+x*scale, 150+y*scale, w*scale, h*scale, color, "#475569", .7)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="850">',
           rect(0, 0, 900, 850, "#f8fafc", "none"),
           txt(40, 45, "PASS_XM61   /   Scheme C   /   draft", 23),
           txt(40, 80, f"{rows} x {cols} shared rings   |   {record['cols']} fingers per core   |   outer {dw:.2f} x {dh:.2f} um", 15),
           box(0, 0, dw, dh, "#fce7f3"),
           box(ring, ring, dw-2*ring, dh-2*ring, "#ffffff"),
           box(ring+gap, ring+gap, dw-2*(ring+gap), dh-2*(ring+gap), "#e0e7ff"),
           box(offset, offset, dw-2*offset, dh-2*offset, "#99e1cd")]
    for k in range(rows * cols):
        r, c = divmod(k, cols)
        x = offset + ring + gap + c * (aw + wall)
        y = offset + ring + gap + r * (ah + wall)
        out.extend([box(x-gap, y-gap, aw+2*gap, ah+2*gap, "#ffffff"),
                    box(x, y, aw, ah, "#deedf8"),
                    txt(100+(x+aw/2)*scale, 150+(y+ah/2)*scale, f"XM61 / {k+1}", 14, anchor="middle")])
    path.write_text("\n".join(out + ["</svg>"]))


def validate_coverage(placement, records):
    expected = [box.group if box.kind == "well" else box.id
                for box in placement.boxes if box.kind in ("well", "pass_bank")]
    if sorted(expected) != sorted(r["bank"] for r in records):
        raise ValueError("candidate and placement bank IDs differ")


def main():
    issues = a1_problems(LDO, INPUT, SPEC)
    if issues:
        raise SystemExit("A1 blocked: " + " | ".join(issues))
    data = json.loads(INPUT.read_text())
    banks = json.loads(SPEC.read_text())["banks"]
    recipe = MosRecipe.from_rules(data["rules"])
    devices = {d["name"]: d for d in data["devices"]}
    sequences = {c["group"]: c["sequence"] for c in json.loads(MANIFEST.read_text())["device_clusters"]}
    records = [calculate(k, b, devices, recipe) for k, b in banks.items()]
    OUT.mkdir(parents=True, exist_ok=True)
    for rec in records:
        name = rec["bank"]
        path = OUT / f"{name}.svg"
        if name == "PASS_XM61":
            draw_pass(rec, path, recipe)
        else:
            draw_bank(rec, banks[name], path, recipe, sequences[name])
    library = OUT / "bank-library.json"
    library.write_text(json.dumps(records, indent=2) + "\n")
    placement, report = build(MANIFEST, INPUT, library)
    validate_coverage(placement, records)
    (OUT / "placement-check.md").write_text(report.to_markdown())
    conflicts = [f for f in report.warnings if f.code == "P030"]
    print(f"{len(records)} banks, {len(conflicts)} P030, {len(report.warnings)} warnings, "
          f"bbox {placement.metrics['bbox_um']} -> {OUT}")
    if conflicts or not report.ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
