"""Plot upgrade Tier 3 "Loft Studio": Blender pieces for the new loft room built on top of the garage.

Research notes (2026-12-21):
- Garage loft / carriage-house apartments are usually reached by a straight exterior stair up the side of the
  garage to a small top landing with a door. Kits (e.g. Jamaica Cottage Shop's two-bay garage stair system)
  are post-and-beam: two stringers, plank treads, posts and a handrail on both sides.
- Codes: stair at least ~36" wide, landing at the top of the flight, guard/handrail ~34-38" tall, a light at the
  upper landing. Our scale (avatar ~5.5 studs = 1.8 m): 4.6 stud wide stair, ~0.875 stud risers, 3 stud rail.
- Loft fronts on carriage houses get one wide multi-pane window over the garage door so the loft reads from
  the street; a half-glass entry door with a small barn-style lantern beside it.

Pieces (prefix t3_): t3_stair (flight + top landing + rails), t3_loft_window, t3_loft_door, t3_lantern.
Blender: front faces -Y, pivot bottom centre. The stair climbs toward +Y from its pivot (first riser).
Studio builds the loft shell (walls, floor, roof) from parts.

    blender --background --factory-startup --python build_plot_tier3.py -- --out <abs dir>
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Vector  # noqa: E402

OUT, EXPORT, _ = A.args()
A.reset()

WOOD = A.mat("t3_wood", "#B98A5A", rough=0.8)
WOOD_DK = A.mat("t3_wood_dark", "#8A6240", rough=0.8)
PAINT = A.mat("t3_trim_white", "#F4F1EA", rough=0.6)
IRON = A.mat("t3_iron", "#2C2F35", rough=0.5, metal=0.6)
GLASS = A.mat("t3_glass", "#BFE0F0", rough=0.15, emit=0.15)
GLINT = A.mat("t3_glint", "#F6FCFF", rough=0.1, emit=0.7)
DOOR = A.mat("t3_door_teal", "#3E8C8A", rough=0.6)
BRASS = A.mat("t3_brass", "#D8B45A", rough=0.3, metal=0.9)
BULB = A.mat("t3_bulb", "#FFE2A8", rough=0.4, emit=3.0)
PLANTER = A.mat("t3_planter", "#5A7A4A", rough=0.9)
FLOWER_A = A.mat("t3_flower_coral", "#FF8A73", rough=0.8)
FLOWER_B = A.mat("t3_flower_butter", "#FFD873", rough=0.8)


def shade(o, angle=35):
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


# ================================================================ exterior stair with top landing
SW, RISE, RUN, N = 4.6, 17.5 / 18, 1.2, 18  # 18 risers = 17.5 studs up (loft floor sits on the raised 18-stud garage, 2026-12-21)
LAND = 4.6  # landing depth


def stair():
    p = []
    top = RISE * N
    flight = RUN * (N - 1)
    for i in range(N - 1):
        z = RISE * (i + 1)
        y = RUN * i + RUN / 2
        p.append(A.box("tread", (SW - 0.5, RUN + 0.08, 0.22), loc=(0, y, z - 0.11), material=WOOD, bevel=0.04, seg=1))
    ang = math.degrees(math.atan2(top - RISE, flight))
    length = math.hypot(flight, top - RISE) + 1.2
    for sx in (-1, 1):
        p.append(A.box("stringer", (0.3, length, 0.9), loc=(sx * (SW / 2 - 0.15), flight / 2, (top - RISE) / 2 + 0.1),
                       material=WOOD_DK, bevel=0.04, seg=1, rot=(ang, 0, 0)))
    ly = flight + LAND / 2
    p.append(A.box("landing", (SW, LAND, 0.3), loc=(0, ly, top - 0.15), material=WOOD, bevel=0.04, seg=1))
    for k in range(6):
        p.append(A.box("deck_gap", (SW - 0.1, 0.04, 0.02), loc=(0, flight + 0.4 + k * 0.75, top + 0.005), material=WOOD_DK))
    for sx in (-1, 1):
        for y in (flight + 0.3, flight + LAND - 0.3):
            p.append(A.box("post", (0.45, 0.45, top - 0.3), loc=(sx * (SW / 2 - 0.25), y, (top - 0.3) / 2),
                           material=WOOD_DK, bevel=0.05, seg=1))
        p.append(A.box("beam", (0.35, LAND, 0.6), loc=(sx * (SW / 2 - 0.2), ly, top - 0.6), material=WOOD_DK, bevel=0.04,
                       seg=1))
    p.append(A.box("foot", (SW, 0.6, 0.15), loc=(0, -0.1, 0.075), material=WOOD_DK, bevel=0.03, seg=1))
    RH = 3.0
    for sx in (-1, 1):
        x = sx * (SW / 2 - 0.1)
        p.append(A.box("rail_flight", (0.16, length - 1.0, 0.16), loc=(x, flight / 2, (top - RISE) / 2 + RH + 0.5),
                       material=IRON, bevel=0.05, seg=2, rot=(ang, 0, 0)))
        p.append(A.box("mid_flight", (0.08, length - 1.4, 0.08), loc=(x, flight / 2, (top - RISE) / 2 + 0.85),
                       material=IRON, rot=(ang, 0, 0)))
        for i in range(N - 1):
            p.append(A.box("baluster", (0.07, 0.07, RH), loc=(x, RUN * i + RUN / 2, RISE * (i + 1) + RH / 2), material=IRON))
        p.append(A.box("newel", (0.22, 0.22, RH + 0.5), loc=(x, 0.1, RISE + (RH + 0.5) / 2 - 0.3), material=IRON,
                       bevel=0.05, seg=1))
        p.append(A.box("newel_cap", (0.32, 0.32, 0.12), loc=(x, 0.1, RISE + RH + 0.2), material=IRON, bevel=0.04, seg=1))
        p.append(A.box("rail_landing", (0.16, LAND, 0.16), loc=(x, ly, top + RH), material=IRON, bevel=0.05, seg=2))
        for k in range(8):
            p.append(A.box("baluster_l", (0.07, 0.07, RH), loc=(x, flight + 0.3 + k * (LAND - 0.6) / 7, top + RH / 2),
                           material=IRON))
    o = A.join(p, "t3_stair")
    shade(o)
    return o


# ================================================================ wide loft window (front, over the garage door)
def loft_window():
    w, h, d = 12.0, 4.8, 0.5
    p = []
    fr = 0.4
    p.append(A.box("head", (w + 0.6, d + 0.1, fr + 0.1), loc=(0, 0, h - fr / 2 + 0.05), material=PAINT, bevel=0.05, seg=1))
    p.append(A.box("sill", (w + 0.9, d + 0.5, 0.25), loc=(0, -0.2, 0.12), material=PAINT, bevel=0.05, seg=1))
    for sx in (-1, 1):
        p.append(A.box("jamb", (fr, d, h), loc=(sx * (w / 2 - fr / 2), 0, h / 2), material=PAINT, bevel=0.05, seg=1))
    inner = w - 2 * fr
    lites, mull = 3, 0.3
    lw = (inner - (lites - 1) * mull) / lites
    gh = h - fr - 0.25
    for k in range(1, lites):
        x = -inner / 2 + k * lw + (k - 0.5) * mull
        p.append(A.box("mullion", (mull, d * 0.9, gh), loc=(x, 0, 0.25 + gh / 2), material=PAINT, bevel=0.04, seg=1))
    for k in range(lites):
        x = -inner / 2 + lw / 2 + k * (lw + mull)
        p.append(A.box("glass", (lw, 0.06, gh), loc=(x, 0, 0.25 + gh / 2), material=GLASS))
        p.append(A.box("muntin_h", (lw, 0.1, 0.1), loc=(x, -0.06, 0.25 + gh * 0.62), material=PAINT))
        p.append(A.box("glint", (0.12, 0.02, gh * 0.6), loc=(x - lw * 0.25, -0.05, 0.25 + gh / 2), material=GLINT,
                       rot=(0, 25, 0)))
    p.append(A.box("planter", (w * 0.8, 0.9, 0.8), loc=(0, -0.75, -0.4), material=PLANTER, bevel=0.06, seg=1))
    for k in range(14):
        x = -w * 0.38 + k * (w * 0.76 / 13)
        p.append(A.cyl("flower", 0.28, 0.25, loc=(x, -0.75 + (0.15 if k % 2 else -0.15), 0.1),
                       material=FLOWER_A if k % 3 else FLOWER_B, verts=8))
    o = A.join(p, "t3_loft_window")
    mn, _ = A.bounds([o])
    for v in o.data.vertices:  # pivot at the bottom of the flower box
        v.co.z -= mn.z
    shade(o)
    return o


# ================================================================ half-glass loft entry door + casing
def loft_door():
    w, h, d = 3.4, 7.2, 0.25
    p = [A.box("slab_lower", (w, d, h * 0.5), loc=(0, 0, h * 0.25), material=DOOR, bevel=0.04, seg=1)]
    for sx in (-1, 1):
        p.append(A.box("stile", (0.45, d, h * 0.5), loc=(sx * (w / 2 - 0.225), 0, h * 0.75), material=DOOR, bevel=0.04,
                       seg=1))
    p.append(A.box("top_rail", (w, d, 0.45), loc=(0, 0, h - 0.225), material=DOOR, bevel=0.04, seg=1))
    gh = h * 0.5 - 0.45
    p.append(A.box("glass", (w - 0.9, 0.06, gh), loc=(0, 0, h * 0.5 + gh / 2), material=GLASS))
    for z in (0.33, 0.66):
        p.append(A.box("muntin", (w - 0.9, 0.1, 0.08), loc=(0, -0.05, h * 0.5 + gh * z), material=DOOR))
    p.append(A.box("muntin_v", (0.08, 0.1, gh), loc=(0, -0.05, h * 0.5 + gh / 2), material=DOOR))
    for k in range(2):
        p.append(A.box("panel", (w - 1.2, 0.06, h * 0.18), loc=(0, -d / 2 - 0.02, h * (0.12 + k * 0.22)), material=DOOR,
                       bevel=0.03, seg=1))
    p.append(A.cyl("knob", 0.14, 0.2, loc=(w / 2 - 0.45, -d / 2 - 0.1, h * 0.48), material=BRASS, verts=12, rot=(90, 0, 0)))
    p.append(A.box("plate", (0.18, 0.04, 0.7), loc=(w / 2 - 0.45, -d / 2 - 0.02, h * 0.48), material=BRASS))
    for sx in (-1, 1):
        p.append(A.box("casing", (0.4, 0.4, h + 0.4), loc=(sx * (w / 2 + 0.2), 0, (h + 0.4) / 2), material=PAINT, bevel=0.04,
                       seg=1))
    p.append(A.box("casing_top", (w + 1.0, 0.45, 0.45), loc=(0, 0, h + 0.4), material=PAINT, bevel=0.04, seg=1))
    o = A.join(p, "t3_loft_door")
    shade(o)
    return o


# ================================================================ barn-style wall lantern (landing light)
def lantern():
    p = [A.box("wall_plate", (0.5, 0.12, 0.8), loc=(0, 0.06, 1.2), material=IRON, bevel=0.03, seg=1),
         A.box("arm", (0.1, 0.9, 0.1), loc=(0, -0.4, 1.45), material=IRON),
         A.cyl("shade", 0.6, 0.45, loc=(0, -0.85, 1.32), material=IRON, verts=20, r2=0.14),  # barn-light dome
         A.cyl("shade_rim", 0.62, 0.05, loc=(0, -0.85, 1.1), material=IRON, verts=20),
         A.cyl("bulb", 0.18, 0.3, loc=(0, -0.85, 1.05), material=BULB, verts=12)]
    o = A.join(p, "t3_lantern")
    for v in o.data.vertices:  # 1.8x: a landing light that reads next to the 7 stud door
        v.co *= 1.8
    mn, _ = A.bounds([o])
    for v in o.data.vertices:
        v.co.z -= mn.z
    shade(o)
    return o


st = stair()
win = loft_window()
door = loft_door()
lamp = lantern()
assets = [st, win, door, lamp]

cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)


def sheet(objs, name):
    views = A.VIEWS + [("below", 0, -40), ("three_quarter_back", 145, 20)]
    paths = A.turnaround(objs, os.path.join(prev, name), cam, views)
    A.contact_sheet(paths, os.path.join(prev, name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)


sheet([st], "t3_stair")
sheet([win], "t3_loft_window")
sheet([door], "t3_loft_door")
sheet([lamp], "t3_lantern")

# ---------------------------------------------------------------- mock-up: garage with the loft on top (Studio builds the shell)
GW, GD, GH, LH = 24.0, 26.0, 12.25, 9.0
PITCH = math.radians(32)
BRICK = A.mat("mock_brick", "#B9473A", rough=0.9)
SIDING = A.mat("mock_siding", "#F1E6CF", rough=0.8)
ROOF = A.mat("mock_roof", "#3A4052", rough=0.9)
GDOOR = A.mat("mock_gdoor", "#F4F1EA", rough=0.6)
GRASS = A.mat("mock_grass", "#7BC96F", rough=1.0)
rise = GW / 2 * math.tan(PITCH)
mock = [A.box("ground", (80, 80, 0.2), loc=(8, 10, -0.1), material=GRASS),
        A.box("garage", (GW, GD, GH), loc=(0, GD / 2, GH / 2), material=BRICK),
        A.box("gdoor", (21.6, 0.2, 10.8), loc=(0, -0.05, 5.4), material=GDOOR),
        A.box("loft", (GW + 0.4, GD + 0.4, LH), loc=(0, GD / 2, GH + LH / 2), material=SIDING)]
for sx in (-1, 1):
    mock.append(A.box("roof", (GW / 2 / math.cos(PITCH) + 1.4, GD + 1.6, 0.5),
                      loc=(sx * GW / 4, GD / 2, GH + LH + rise / 2 + 0.3), material=ROOF, rot=(0, sx * math.degrees(PITCH), 0)))
for y in (-0.2, GD + 0.2):
    mock.append(A.prism("gable", [(-GW / 2, 0), (GW / 2, 0), (0, rise)], 0.4, material=SIDING, loc=(0, y, GH + LH),
                        rot=(90, 0, 0)))


def inst(src, loc, rotz=0.0):
    c = src.copy()
    c.data = src.data
    c.location = loc
    c.rotation_euler = (0, 0, math.radians(rotz))
    A.link(c)
    return c


flight = RUN * (N - 1)
mock.append(inst(win, (0, -0.3, GH + 1.4)))
mock.append(inst(st, (GW / 2 + SW / 2 + 0.3, 1.0, 0)))
mock.append(inst(door, (GW / 2 + 0.3, 1.0 + flight + LAND / 2, GH), rotz=-90))
mock.append(inst(lamp, (GW / 2 + 0.25, 1.0 + flight + 0.5, GH + 5.0), rotz=-90))
sc = bpy.context.scene
for o in sc.objects:
    if o.type == "MESH":
        o.hide_render = o not in mock
sc.render.resolution_x, sc.render.resolution_y = 1100, 700
cam.data.lens = 24
for name, tgt, az, el, dist in (("street", (4, 10, 10), -25, 12, 56), ("stair_side", (14, 10, 9), 70, 14, 42),
                                ("back_corner", (6, 14, 11), -140, 22, 54)):
    A.look_at(cam, Vector(tgt), az, el, dist)
    sc.render.filepath = os.path.join(prev, "t3_mockup_%s.png" % name)
    bpy.ops.render.render(write_still=True)
for o in mock:
    bpy.data.objects.remove(o)
for o in assets:
    o.hide_render = False

report = {}
for o in assets:
    mn, mx = A.bounds([o])
    report[o.name] = {"tris": A.tris(o), "size_xyz": [round(v, 3) for v in (mx - mn)]}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "plot_tier3.blend"))
with open(os.path.join(OUT, "plot_tier3_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
