"""Auctioneer starter house: sectional garage door (4 hinged panels) + its rails, for the auto-opening garage.

Researched layout of a residential sectional door: 3-5 horizontal panels joined by hinges at every seam,
a roller on each end hinge riding a track that runs vertical, curves, then runs horizontal under the
ceiling; a glazed "window lite" row on top, weather seal on the bottom, extension springs beside the
horizontal tracks.

Sizes are the real starter-house opening: the door is 21.6 wide (overlaps behind the 1-stud trims) and
4 x 2.7 = 10.8 tall. In Studio each panel follows the same track maths as the preview pose below
(vertical run 10.8, bend radius 0.5, then horizontal into the garage), animated on the client.

Blender: door plane at y = 0, street side (outer face) towards -Y, garage inside towards +Y.
Each panel's pivot is its bottom centre (z = 0..2.7). The track's origin is the floor point under the
middle of the closed door.

    blender --background --factory-startup --python build_garage_door.py -- --out <abs dir>
    blender --background --factory-startup --python build_garage_door.py -- --out <abs dir> --export
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

OUT, EXPORT, _ = A.args()
A.reset()

W, H, T = 21.6, 2.7, 0.28  # panel width, height, thickness
N = 4
LV, R, LH = N * H, 0.5, 11.4  # vertical run, bend radius, horizontal run

CREAM = A.mat("door_cream", "#F3ECDD", rough=0.6)
FIELD = A.mat("door_field", "#FBF7EE", rough=0.55)
GROOVE = A.mat("door_groove", "#BFAE92", rough=0.7)
GLASS = A.mat("door_glass", "#9FD6F2", rough=0.1, emit=0.25)
GLINT = A.mat("door_glint", "#F2FBFF", rough=0.1, emit=0.6)
SEAL = A.mat("door_seal", "#2B2E35", rough=0.9)
STEEL = A.mat("door_steel", "#AEB4BC", rough=0.35, metal=0.8)
STEEL_DK = A.mat("door_steel_dark", "#6F7680", rough=0.4, metal=0.7)
NYLON = A.mat("door_roller", "#F0F0EA", rough=0.4)
SPRING = A.mat("door_spring", "#D8B24A", rough=0.35, metal=0.8)
HANDLE = A.mat("door_handle", "#3A3D44", rough=0.4, metal=0.5)


def shade(o, angle=35):
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


def rod(name, p0, p1, r, material, verts=10):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    o = A.cyl(name, r, d.length, material=material, verts=verts)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.location = (v0 + v1) / 2
    A.apply_tf(o)
    return o


def bar(name, p0, p1, w, d, material):
    """Box from p0 to p1 (in the Y/Z plane), w wide in X, d thick across the run."""
    v0, v1 = Vector(p0), Vector(p1)
    run = v1 - v0
    o = A.box(name, (w, d, run.length + 0.01), material=material)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = run.to_track_quat("Z", "X")
    o.location = (v0 + v1) / 2
    A.apply_tf(o)
    return o


# ================================================================ panels
def panel(i):
    p = [A.box("slab", (W, T, H - 0.02), loc=(0, 0, H / 2), material=CREAM, bevel=0.05, seg=2)]
    front = -T / 2
    # tongue-and-groove seam line along the bottom edge (outer face)
    p.append(A.box("seam", (W - 0.1, 0.03, 0.07), loc=(0, front - 0.005, 0.05), material=GROOVE))
    cols, gap = 6, 0.42
    pw = (W - (cols + 1) * gap) / cols
    if i == N - 1:
        # window lite row: cream frames, sky-blue glass with a glint stripe
        wh = H - 0.95
        for c in range(cols):
            x = -W / 2 + gap + pw / 2 + c * (pw + gap)
            p.append(A.box("win_frame", (pw, 0.1, wh), loc=(x, front - 0.04, H / 2 + 0.05), material=FIELD, bevel=0.05, seg=2))
            p.append(A.box("win_glass", (pw - 0.36, 0.06, wh - 0.36), loc=(x, front - 0.07, H / 2 + 0.05), material=GLASS,
                           bevel=0.03, seg=1))
            p.append(A.box("win_mullion", (0.12, 0.08, wh - 0.36), loc=(x, front - 0.09, H / 2 + 0.05), material=FIELD))
            for gx in (-0.55, -0.25):
                p.append(A.box("glint", (0.12, 0.02, wh - 0.6), loc=(x + gx * pw / 2, front - 0.105, H / 2 + 0.05),
                               material=GLINT, rot=(0, 28, 0)))
    else:
        # raised "carriage" panels: a bevelled frame with a proud field inside
        ph = H - 0.72
        for c in range(cols):
            x = -W / 2 + gap + pw / 2 + c * (pw + gap)
            p.append(A.box("recess", (pw, 0.05, ph), loc=(x, front - 0.02, H / 2 + 0.03), material=GROOVE, bevel=0.04, seg=1))
            p.append(A.box("field", (pw - 0.22, 0.09, ph - 0.22), loc=(x, front - 0.05, H / 2 + 0.03), material=FIELD,
                           bevel=0.07, seg=3))
    if i == 0:
        p.append(A.box("seal", (W, T + 0.08, 0.12), loc=(0, 0, 0.06), material=SEAL, bevel=0.03, seg=1))
        # pull handle + T lock in the middle of the bottom panel
        p.append(A.box("handle_bar", (1.1, 0.1, 0.14), loc=(0, front - 0.32, 0.95), material=HANDLE, bevel=0.05, seg=2))
        for sx in (-0.5, 0.5):
            p.append(A.box("handle_post", (0.12, 0.3, 0.12), loc=(sx, front - 0.18, 0.95), material=HANDLE, bevel=0.03))
        p.append(A.cyl("lock_plate", 0.2, 0.06, loc=(0, front - 0.09, 1.55), material=STEEL, verts=18, rot=(90, 0, 0)))
        p.append(A.box("lock_t", (0.42, 0.12, 0.09), loc=(0, front - 0.16, 1.55), material=STEEL_DK, bevel=0.03))
    # inside: hinges on the top seam, roller brackets at both ends of both edges
    back = T / 2
    if i < N - 1:
        for x in (-7.2, -2.4, 2.4, 7.2):
            p.append(A.box("hinge", (0.5, 0.05, 0.62), loc=(x, back + 0.025, H - 0.02), material=STEEL, bevel=0.02, seg=1))
            p.append(A.cyl("hinge_pin", 0.06, 0.5, loc=(x, back + 0.07, H - 0.02), material=STEEL_DK, verts=8, rot=(0, 90, 0)))
    for z in (0.28, H - 0.28):
        for sx in (-1, 1):
            p.append(A.box("bracket", (0.45, 0.05, 0.5), loc=(sx * (W / 2 - 0.32), back + 0.025, z), material=STEEL,
                           bevel=0.02, seg=1))
            p.append(A.cyl("axle", 0.035, 0.42, loc=(sx * (W / 2 + 0.08), 0, z), material=STEEL_DK, verts=8, rot=(0, 90, 0)))
            p.append(A.cyl("roller", 0.12, 0.08, loc=(sx * (W / 2 + 0.16), 0, z), material=NYLON, verts=14, rot=(0, 90, 0)))
    # a steel strut across the top panel stops it bowing
    if i == N - 1:
        p.append(A.box("strut", (W - 1.2, 0.12, 0.22), loc=(0, back + 0.06, H * 0.55), material=STEEL, bevel=0.02, seg=1))
    o = A.join(p, "gdoor_panel_%d" % (i + 1))
    shade(o)
    return o


# ================================================================ track (static, bolted to the garage walls)
def track_point(s):
    """Same maths as the Studio animation: distance s along the track -> (y, z) in the door's own frame."""
    if s <= LV:
        return Vector((0, 0, s))
    arc = math.pi / 2 * R
    if s <= LV + arc:
        a = (s - LV) / R
        return Vector((0, R - R * math.cos(a), LV + R * math.sin(a)))
    return Vector((0, R + (s - LV - arc), LV + R))


def track():
    p = []
    xr = W / 2 + 0.16
    samples = [0.0, LV * 0.5, LV] + [LV + math.pi / 2 * R * k / 6 for k in range(1, 7)] + [LV + math.pi / 2 * R + LH]
    for sx in (-1, 1):
        x = sx * xr
        pts = [track_point(s) for s in samples]
        for a, b in zip(pts, pts[1:]):
            # C-channel: back web + two lips
            p.append(bar("web", (x + sx * 0.1, a.y, a.z), (x + sx * 0.1, b.y, b.z), 0.04, 0.34, STEEL))
            n = Vector((0, -(b.z - a.z), b.y - a.y)).normalized()  # normal inside the Y/Z plane
            for side in (-1, 1):
                o = side * 0.15 * n
                p.append(bar("lip", (x + sx * 0.03, a.y + o.y, a.z + o.z), (x + sx * 0.03, b.y + o.y, b.z + o.z), 0.16,
                             0.04, STEEL))
        # jamb brackets on the vertical run
        for z in (1.2, 4.6, 8.0):
            p.append(A.box("jamb", (0.5, 0.08, 0.36), loc=(x + sx * 0.33, 0.05, z), material=STEEL_DK, bevel=0.02, seg=1))
        # ceiling hanger at the back end of the horizontal run
        yend = R + LH - 0.3
        p.append(A.box("hanger", (0.08, 0.12, 0.2), loc=(x, yend, LV + R + 0.13), material=STEEL_DK))
        p.append(A.box("hanger_plate", (0.6, 0.4, 0.06), loc=(x, yend, LV + R + 0.22), material=STEEL_DK))
        # extension spring + cable pulley alongside the horizontal run
        xs = sx * (W / 2 + 0.55)
        z = LV + R
        p.append(rod("spring_cable", (xs, 1.0, z), (xs, 2.2, z), 0.025, STEEL_DK, 6))
        for k in range(26):
            p.append(A.torus("coil", 0.13, 0.03, loc=(xs, 2.3 + k * 0.24, z), material=SPRING, seg=12, rseg=5, rot=(90, 0, 0)))
        p.append(rod("spring_rod", (xs, 8.6, z), (xs, yend, z), 0.025, STEEL_DK, 6))
        p.append(A.cyl("pulley", 0.2, 0.06, loc=(xs, 1.0, z), material=STEEL, verts=16, rot=(0, 90, 0)))
    o = A.join(p, "gdoor_track")
    shade(o, 30)
    return o


panels = [panel(i) for i in range(N)]
rails = track()
assets = panels + [rails]


def pose(offset):
    """Put the panels where the Studio script would, `offset` studs up the track (0 = closed)."""
    for i, o in enumerate(panels):
        s = offset + i * H
        b, t = track_point(s), track_point(s + H)
        up = (t - b).normalized()
        out = Vector((1, 0, 0)).cross(up)  # outer face normal (towards -Y when closed)
        m = Matrix((Vector((1, 0, 0)), -out, up)).transposed()
        o.matrix_world = Matrix.Translation(b) @ m.to_4x4()


cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)
report = {}

# whole closed door with its rails, every angle
pose(0)
paths = A.turnaround(assets, os.path.join(prev, "garage_door"), cam)
A.contact_sheet(paths, os.path.join(prev, "garage_door_closed_turnaround.png"))
for pth in paths:
    os.remove(pth)

# half open and fully open, seen from inside the garage
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 1100, 700
for name, off in (("half_open", 5.4), ("open", 11.8)):
    pose(off)
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = o not in assets
    cam.data.lens = 32
    A.look_at(cam, Vector((0, 4.0, 5.5)), 155, 16, 36)
    sc.render.filepath = os.path.join(prev, "garage_door_%s_inside.png" % name)
    bpy.ops.render.render(write_still=True)
    A.look_at(cam, Vector((0, 3.0, 5.5)), -25, 10, 36)
    sc.render.filepath = os.path.join(prev, "garage_door_%s_outside.png" % name)
    bpy.ops.render.render(write_still=True)
sc.render.resolution_x = sc.render.resolution_y = 560
cam.data.lens = 60

# close-ups: bottom panel (handle, lock, seal) and the window panel
for o in panels:
    o.matrix_world = Matrix.Identity(4)
for o in (panels[0], panels[-1]):
    paths = A.turnaround([o], os.path.join(prev, o.name), cam)
    A.contact_sheet(paths, os.path.join(prev, o.name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)

for o in assets:
    mn, mx = A.bounds([o])
    report[o.name] = {"tris": A.tris(o), "size_xyz": [round(v, 3) for v in (mx - mn)],
                      "min": [round(v, 3) for v in mn], "max": [round(v, 3) for v in mx]}
report["_track"] = {"W": W, "H": H, "T": T, "LV": LV, "R": R, "LH": LH, "open_offset": 11.8}

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "garage_door.blend"))
with open(os.path.join(OUT, "garage_door_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
