"""Plot upgrade Tier 2 "Fixed-Up Garage": the Blender pieces that make the starter garage look done up.

Research notes (2026-12-20):
- Full-view garage doors (Clopay, C.H.I. "Full-View Aluminum", Amarr Vista) are the same 4-section
  sectional door, but each section is an aluminium frame: ~2" rails top and bottom, stiles at the ends,
  vertical mullions splitting it into 4 lites of frosted / obscure glass. Glass sits in a rubber glazing
  bead. Same hinges, rollers and track as a steel door, so our existing track + GarageDoorClient animation
  keep working: panel size stays 21.6 x 2.7 x 0.28.
- Streamer acoustic panels: felt hexagons (PET felt, bevelled edges) stuck to the wall in a honeycomb
  cluster, two or three colours. ~1 stud radius at Roblox scale reads as a ~30 cm tile.
- Edge-lit LED ceiling panels: thin aluminium frame, flat opal diffuser that glows evenly, surface-mounted
  with a slim box behind it. In Studio each gets a downward SpotLight + soft glow (lights rule).

Pieces (prefix t2_): t2_door_panel_1..4, t2_led_panel, t2_hex_cluster.
Blender: front faces -Y, pivot bottom centre (door panels: bottom centre of the panel, like the old door).

    blender --background --factory-startup --python build_plot_tier2.py -- --out <abs dir>
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Vector  # noqa: E402

OUT, EXPORT, _ = A.args()
A.reset()

W, H, T = 21.6, 2.7, 0.28
N = 4

ALU = A.mat("t2_alu", "#C9CED6", rough=0.3, metal=0.85)
ALU_DK = A.mat("t2_alu_dark", "#4A505A", rough=0.35, metal=0.7)
FROST = A.mat("t2_frost", "#BFE0F0", rough=0.25, emit=0.15)
GLINT = A.mat("t2_glint", "#F6FCFF", rough=0.1, emit=0.7)
BEAD = A.mat("t2_bead", "#2B2E35", rough=0.9)
STEEL = A.mat("t2_steel", "#AEB4BC", rough=0.35, metal=0.8)
NYLON = A.mat("t2_roller", "#F0F0EA", rough=0.4)
DIFFUSE = A.mat("t2_diffuser", "#FFF8EC", rough=0.5, emit=2.2)
FELT_NAVY = A.mat("t2_felt_navy", "#2F3A66", rough=1.0)
FELT_MINT = A.mat("t2_felt_mint", "#7FD6C2", rough=1.0)
FELT_CORAL = A.mat("t2_felt_coral", "#FF8A73", rough=1.0)


def shade(o, angle=35):
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


# ================================================================ full-view door panels
def door_panel(i):
    p = []
    front, back = -T / 2, T / 2
    rail, stile, mull = 0.3, 0.42, 0.22
    lites = 4
    p.append(A.box("rail_b", (W, T, rail), loc=(0, 0, rail / 2 + 0.01), material=ALU, bevel=0.04, seg=2))
    p.append(A.box("rail_t", (W, T, rail), loc=(0, 0, H - rail / 2 - 0.01), material=ALU, bevel=0.04, seg=2))
    for sx in (-1, 1):
        p.append(A.box("stile", (stile, T, H - 0.02), loc=(sx * (W / 2 - stile / 2), 0, H / 2), material=ALU, bevel=0.04,
                       seg=2))
    inner = W - 2 * stile
    lw = (inner - (lites - 1) * mull) / lites
    gh = H - 2 * rail
    for k in range(1, lites):
        x = -inner / 2 + k * lw + (k - 0.5) * mull
        p.append(A.box("mullion", (mull, T * 0.9, gh + 0.02), loc=(x, 0, H / 2), material=ALU, bevel=0.03, seg=1))
    for k in range(lites):
        x = -inner / 2 + lw / 2 + k * (lw + mull)
        p.append(A.box("glass", (lw - 0.04, 0.06, gh - 0.04), loc=(x, 0, H / 2), material=FROST))
        for sz in (-1, 1):
            p.append(A.box("bead_h", (lw, 0.05, 0.05), loc=(x, front - 0.01, H / 2 + sz * (gh / 2 - 0.025)), material=BEAD))
        for sx in (-1, 1):
            p.append(A.box("bead_v", (0.05, 0.05, gh), loc=(x + sx * (lw / 2 - 0.025), front - 0.01, H / 2), material=BEAD))
        for gx in (-0.3, -0.1):
            p.append(A.box("glint", (0.1, 0.02, gh * 0.7), loc=(x + gx * lw, front + 0.02, H / 2), material=GLINT,
                           rot=(0, 25, 0)))
    if i == 0:
        p.append(A.box("seal", (W, T + 0.08, 0.12), loc=(0, 0, 0.06), material=BEAD, bevel=0.03, seg=1))
        p.append(A.box("handle", (1.6, 0.1, 0.12), loc=(0, front - 0.22, rail / 2 + 0.02), material=ALU_DK, bevel=0.04,
                       seg=2))
        for sx in (-0.7, 0.7):
            p.append(A.box("handle_post", (0.1, 0.2, 0.1), loc=(sx, front - 0.12, rail / 2 + 0.02), material=ALU_DK))
    if i < N - 1:
        for x in (-7.2, -2.4, 2.4, 7.2):
            p.append(A.box("hinge", (0.5, 0.05, 0.5), loc=(x, back + 0.025, H - 0.05), material=STEEL, bevel=0.02, seg=1))
    for z in (0.28, H - 0.28):
        for sx in (-1, 1):
            p.append(A.cyl("axle", 0.035, 0.42, loc=(sx * (W / 2 + 0.08), 0, z), material=STEEL, verts=8, rot=(0, 90, 0)))
            p.append(A.cyl("roller", 0.12, 0.08, loc=(sx * (W / 2 + 0.16), 0, z), material=NYLON, verts=14, rot=(0, 90, 0)))
    o = A.join(p, "t2_door_panel_%d" % (i + 1))
    shade(o)
    return o


# ================================================================ edge-lit LED ceiling panel
def led_panel():
    w, d, t = 6.0, 3.0, 0.16
    p = [A.box("back_box", (w - 0.6, d - 0.6, 0.18), loc=(0, 0, t + 0.09), material=ALU_DK, bevel=0.03, seg=1),
         A.box("frame", (w, d, t), loc=(0, 0, t / 2), material=ALU, bevel=0.04, seg=2),
         A.box("diffuser", (w - 0.3, d - 0.3, 0.04), loc=(0, 0, -0.005), material=DIFFUSE, bevel=0.02, seg=1)]
    o = A.join(p, "t2_led_panel")
    shade(o)
    return o


# ================================================================ hexagon felt acoustic panels
def hex_tile(name, r, depth, material, loc):
    o = A.prism(name, A.circle_pts(r, 6), depth, material=material, loc=loc, rot=(90, 0, 0))
    md = o.modifiers.new("bv", "BEVEL")
    md.width = 0.08
    md.segments = 2
    md.limit_method = "ANGLE"
    A.apply_mods(o)
    return o


def hex_cluster():
    r, depth, gap = 1.0, 0.22, 0.12
    dx = math.sqrt(3) * r + gap
    layout = [((0, 0), FELT_NAVY), ((1, 0), FELT_MINT), ((-1, 0), FELT_NAVY), ((0, 1), FELT_NAVY), ((1, 1), FELT_CORAL),
              ((0, -1), FELT_MINT), ((-1, -1), FELT_NAVY), ((2, 1), FELT_NAVY), ((-2, -1), FELT_MINT)]
    p = []
    for (q, s), m in layout:
        p.append(hex_tile("hex", r, depth, m, (dx * (q - s * 0.5), -depth / 2, s * dx * math.sqrt(3) / 2)))
    o = A.join(p, "t2_hex_cluster")
    mn, mx = A.bounds([o])
    for v in o.data.vertices:  # pivot: back centre on the wall, bottom of the cluster at z 0
        v.co.z -= mn.z
        v.co.x -= (mn.x + mx.x) / 2
    shade(o, 40)
    return o


panels = [door_panel(i) for i in range(N)]
for i, o in enumerate(panels):
    o.location = (0, 0, i * H)
led = led_panel()
hexes = hex_cluster()
assets = panels + [led, hexes]

cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)


def sheet(objs, name):
    views = A.VIEWS + [("below", 0, -60), ("below_back", 160, -35), ("three_quarter_back", 145, 20)]
    paths = A.turnaround(objs, os.path.join(prev, name), cam, views)
    A.contact_sheet(paths, os.path.join(prev, name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)


sheet(panels, "t2_fullview_door")
sheet([led], "t2_led_panel")
sheet([hexes], "t2_hex_cluster")

# ---------------------------------------------------------------- mock-up of the done-up garage (Studio builds the real shell)
GW, GD, GH = 23.4, 25.6, 11.8
EPOXY = A.mat("mock_epoxy", "#6E7F99", rough=0.15)
FLAKE = A.mat("mock_flake", "#C9D3E3", rough=0.3)
PAINT = A.mat("mock_paint", "#F1ECE4", rough=0.8)
ACCENT = A.mat("mock_accent", "#3E4C7A", rough=0.8)
BASE = A.mat("mock_base", "#FFFFFF", rough=0.6)
CEIL = A.mat("mock_ceiling", "#FAF8F4", rough=0.9)
mock = [A.box("floor", (GW, GD, 0.2), loc=(0, GD / 2, -0.1), material=EPOXY)]
random.seed(7)
for k in range(140):
    mock.append(A.box("flake", (0.12, 0.12, 0.01), loc=(random.uniform(-GW / 2, GW / 2), random.uniform(0, GD), 0.005),
                      material=FLAKE, rot=(0, 0, random.uniform(0, 90))))
mock.append(A.box("back_wall", (GW, 0.3, GH), loc=(0, GD + 0.15, GH / 2), material=ACCENT))
for sx in (-1, 1):
    mock.append(A.box("side_wall", (0.3, GD, GH), loc=(sx * (GW / 2 + 0.15), GD / 2, GH / 2), material=PAINT))
    mock.append(A.box("baseboard", (0.1, GD, 0.5), loc=(sx * (GW / 2 - 0.05), GD / 2, 0.25), material=BASE))
mock.append(A.box("baseboard_b", (GW, 0.1, 0.5), loc=(0, GD - 0.05, 0.25), material=BASE))
mock.append(A.box("ceiling", (GW, GD, 0.3), loc=(0, GD / 2, GH + 0.15), material=CEIL))


def inst(src, loc, rotz=0.0):
    c = src.copy()
    c.data = src.data
    c.location = loc
    c.rotation_euler = (0, 0, rotz)
    A.link(c)
    return c


mock += [inst(o, (0, 0, i * H)) for i, o in enumerate(panels)]
mock += [inst(led, (x, y, GH - 0.34)) for x in (-5.5, 5.5) for y in (7.0, 17.0)]
mock.append(inst(hexes, (0, GD, 4.6)))
sc = bpy.context.scene
for o in sc.objects:
    if o.type == "MESH":
        o.hide_render = o not in mock
L = bpy.data.lights.new("garage_fill", "AREA")
L.energy = 1500
L.size = 14
lo = A.link(bpy.data.objects.new("garage_fill", L))
lo.location = (0, GD / 2, GH - 1)
sc.render.resolution_x, sc.render.resolution_y = 1100, 700
cam.data.lens = 22
for name, tgt, az, el, dist in (("from_door", (0, 18.0, 4.5), 0, 8, 16), ("corner", (0, 14.0, 4.0), -40, 16, 12),
                                ("from_back", (0, 6.0, 4.5), 180, 10, 16)):
    A.look_at(cam, Vector(tgt), az, el, dist)
    sc.render.filepath = os.path.join(prev, "t2_mockup_%s.png" % name)
    bpy.ops.render.render(write_still=True)
for o in mock:
    bpy.data.objects.remove(o)
bpy.data.objects.remove(lo)

report = {}
for o in assets:
    mn, mx = A.bounds([o])
    report[o.name] = {"tris": A.tris(o), "size_xyz": [round(v, 3) for v in (mx - mn)]}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "plot_tier2.blend"))
with open(os.path.join(OUT, "plot_tier2_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
