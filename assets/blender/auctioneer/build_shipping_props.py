"""Auctioneer shipping props for the hands-on packing mini-game (Trello "[3D] Shipping props").

Matches Gunnu's packing steps (OrderService): Box -> Insert -> Pad (Basic / Standard / Extra) -> Tape -> Label -> Deliver.
  Basic padding    = kraft crinkle paper   ship_paper_wad, ship_paper_fill
  Standard padding = bubble wrap           ship_bubble_roll, ship_bubble_wrap
  Extra padding    = packing peanuts       ship_peanuts_carton, ship_peanut_fill
  Tape             = ship_tape_gun, ship_tape_roll, ship_tape_seal (H-seal strip, scale X to the box width)
  Label            = ship_label (4x6 style, fictional "SHIP IT!" carrier), ship_label_printer
  Deliver          = ship_dropoff_bin
Boxes already exist, so they are only stand-ins in the flow render.

Research notes (2026-12-20): tape gun anatomy = pistol grip, side frame plates, hub + tension knob, top pressure
roller, wipe-down flap, serrated blade under a guard. 4x6 labels = payment/branding block, addressing block, barcode
block. Bubble wrap = hemispherical domes in a staggered grid on thin film. Loose fill = S-shaped peanuts. Crinkle
paper = crumpled kraft with sharp folds (faceted shading sells it). Hard-surface parts use chamfers + Weighted Normal.

    blender --background --factory-startup --python build_shipping_props.py -- --out <ABS dir>            renders
    blender --background --factory-startup --python build_shipping_props.py -- --out <ABS dir> --export   + LOD1
    extra flags: --only=name1,name2   --no-turn   --no-lineup
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

OUT, EXPORT, ARGS = A.args()
A.reset()
random.seed(20261220)

# ---------------------------------------------------------------- materials
CARD = A.mat("cardboard", "#C8935A", rough=0.85)
CARD_DK = A.mat("cardboard_dark", "#A9743F", rough=0.9)
CARD_IN = A.mat("cardboard_inner", "#D9AE78", rough=0.9)
KRAFT = A.mat("kraft_paper", "#D7AB6E", rough=0.8)
TAPE = A.mat("packing_tape", "#E2AE5C", rough=0.2, coat=0.6)
CORE = A.mat("tape_core", "#B98A55", rough=0.85)
GUN = A.mat("tapegun_red", "#FF5446", rough=0.4)
GRIP = A.mat("grip_rubber", "#2B2F38", rough=0.9)
STEEL = A.mat("steel", "#A7AFB8", rough=0.3, metal=0.85)
GUARD = A.mat("guard_yellow", "#FFC23D", rough=0.45)
DARK = A.mat("dark_plastic", "#30343E", rough=0.5)
FILM = A.mat("bubble_film", "#D6EEFB", rough=0.15, coat=0.8)
FILM_DK = A.mat("bubble_film_edge", "#A9D3EE", rough=0.2)
PEANUT = A.mat("peanut_cream", "#F5EFDF", rough=0.7)
PEANUT_M = A.mat("peanut_mint", "#BDEBD6", rough=0.7)
PAPER = A.mat("label_paper", "#FFFFFF", rough=0.6)
INK = A.mat("ink", "#1E2230", rough=0.6)
TEAL = A.mat("brand_teal", "#22BFB0", rough=0.45)
TEAL_DK = A.mat("brand_teal_dark", "#14897F", rough=0.5)
WHITE = A.mat("white_plastic", "#F2F3F6", rough=0.4)
LED = A.mat("led_green", "#39FF88", emit=3.0)
ORANGE = A.mat("bin_orange", "#FF7A2F", rough=0.45)
CREAM = A.mat("bin_cream", "#FFF1D6", rough=0.5)

CATALOG = {}  # name -> suggested Roblox hitbox (X, Y height, Z depth)


# ---------------------------------------------------------------- helpers
def tube(name, p0, p1, r, material, verts=12, r2=None):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    o = A.cyl(name, r, d.length, material=material, verts=verts, r2=r2)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.location = (v0 + v1) / 2
    A.apply_tf(o)
    return o


def shade(o, angle=40):
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


def flat(o):
    for p in o.data.polygons:
        p.use_smooth = False


def finish(parts, name, smooth=True):
    o = A.join(parts, name)
    A.to_floor(o)
    if smooth:
        shade(o)
    return o


def boolean_cut(o, cutter):
    md = o.modifiers.new("b", "BOOLEAN")
    md.operation = "DIFFERENCE"
    md.object = cutter
    md.solver = "EXACT"
    A.apply_mods(o)
    bpy.data.objects.remove(cutter)
    return o


def stamp(name, tverts, tfaces, mats, material):
    """Copy one template mesh many times (one Matrix each) into a single mesh object. Fast for domes/peanuts."""
    verts, faces = [], []
    for M in mats:
        base = len(verts)
        verts.extend([tuple(M @ Vector(v)) for v in tverts])
        faces.extend([tuple(base + i for i in f) for f in tfaces])
    return A.mesh_obj(name, verts, faces, material)


def dome_template(r, h, seg=8, rings=2):
    """Bubble: a squashed hemisphere sitting on z=0, open bottom (it sits on the film)."""
    verts, faces = [], []
    for j in range(rings):
        el = (math.pi / 2) * j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((r * math.cos(el) * math.cos(a), r * math.cos(el) * math.sin(a), h * math.sin(el)))
    verts.append((0, 0, h))
    for j in range(rings - 1):
        for i in range(seg):
            i1 = (i + 1) % seg
            faces.append((j * seg + i, j * seg + i1, (j + 1) * seg + i1, (j + 1) * seg + i))
    top = len(verts) - 1
    last = (rings - 1) * seg
    for i in range(seg):
        faces.append((last + i, last + (i + 1) % seg, top))
    return verts, faces


def align_z(n, loc, spin=0.0):
    q = Vector(n).normalized().to_track_quat("Z", "Y")
    return Matrix.Translation(loc) @ q.to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, "Z")


def sweep(name, pts, w, h, material, taper=3, seg=6):
    """Tube along a polyline in the XY plane; elliptical section (w in-plane, h along Z); rounded ends."""
    n = len(pts)
    verts, faces = [], []
    for k, p in enumerate(pts):
        a = Vector(pts[min(k + 1, n - 1)]) - Vector(pts[max(k - 1, 0)])
        t = Vector((a.x, a.y, 0)).normalized()
        nrm = Vector((-t.y, t.x, 0))
        s = 1.0
        e = min(k, n - 1 - k)
        if e < taper:
            s = math.sin((math.pi / 2) * (e + 0.35) / (taper + 0.35))
        for i in range(seg):
            b = 2 * math.pi * i / seg
            v = Vector((p[0], p[1], 0)) + nrm * (w * s * math.cos(b)) + Vector((0, 0, h * s * math.sin(b)))
            verts.append(tuple(v))
    for k in range(n - 1):
        for i in range(seg):
            i1 = (i + 1) % seg
            faces.append((k * seg + i, k * seg + i1, (k + 1) * seg + i1, (k + 1) * seg + i))
    faces.append(tuple(range(seg))[::-1])
    faces.append(tuple(range((n - 1) * seg, n * seg)))
    o = A.mesh_obj(name, verts, faces, material)
    A.fix_normals(o)
    return o


def text_mesh(name, body, size, depth, material, loc=(0, 0, 0), rot=(90, 0, 0), align="CENTER"):
    """Extruded text as a mesh. Default rot stands it up facing -Y."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.resolution_u = 2
    co = A.link(bpy.data.objects.new(name + "_c", cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(co.evaluated_get(dg))
    bpy.data.objects.remove(co)
    bpy.data.curves.remove(cu)
    o = A.link(bpy.data.objects.new(name, me))
    o.data.materials.clear()
    o.data.materials.append(material)
    A.place(o, loc, rot)
    return o


def crumple(name, r, material, subdiv=3, seed=0, squash=(1, 1, 1)):
    """Crumpled paper ball: icosphere + random sharp fold planes (|sin|) pushed along the normal, faceted."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    rnd = random.Random(seed)
    folds = []
    for _ in range(8):
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
        folds.append((d, rnd.uniform(2.5, 6.0) / r, rnd.uniform(0, 6.28), rnd.uniform(0.03, 0.07) * r))
    for v in bm.verts:
        nrm = v.co.normalized()
        off = 0.0
        for d, k, ph, amp in folds:
            off += amp * (abs(math.sin(k * v.co.dot(d) + ph)) - 0.6)
        off += rnd.uniform(-0.025, 0.025) * r
        v.co = v.co + nrm * off
        v.co.x *= squash[0]
        v.co.y *= squash[1]
        v.co.z *= squash[2]
    bm.to_mesh(me)
    bm.free()
    o = A.link(bpy.data.objects.new(name, me))
    o.data.materials.append(material)
    flat(o)
    return o


def mesh_data(o):
    return [tuple(v.co) for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]


def copy_of(o, name):
    c = o.copy()
    c.data = o.data.copy()
    c.name = name
    A.link(c)
    return c


# ================================================================ TAPE
def tape_ring(name, R, r_core, width, axis_rot=(90, 0, 0), loc=(0, 0, 0)):
    """Tape roll: tan tape (outer R) wound on a cardboard core (inner r_core). Axis along Z before axis_rot."""
    p = []
    t = boolean_cut(A.cyl(name + "_tape", R, width, material=TAPE, verts=40),
                    A.cyl("cut", r_core + 0.035, width + 0.2, verts=40))
    p.append(t)
    for side in (-1, 1):  # faint wound-layer grooves on both faces
        for rr in (r_core + 0.035 + (R - r_core) * 0.35, r_core + 0.035 + (R - r_core) * 0.65):
            p.append(A.torus("groove", rr, 0.004, loc=(0, 0, side * width / 2), material=CORE, seg=40, rseg=4))
    c = boolean_cut(A.cyl(name + "_core", r_core + 0.035, width + 0.012, material=CORE, verts=32),
                    A.cyl("cut", r_core, width + 0.2, verts=32))
    p.append(c)
    o = A.join(p, name)
    A.place(o, loc, axis_rot)
    return o


def tape_roll():
    o = tape_ring("roll", 0.27, 0.15, 0.2, axis_rot=(0, 0, 0))
    # loose tail peeling off the outside of the roll
    tail = A.box("tail", (0.14, 0.012, 0.2), loc=(0.0, -0.276, 0.0), material=TAPE)
    tab = A.box("tailTab", (0.1, 0.012, 0.2), loc=(0.11, -0.3, 0.0), material=TAPE, rot=(0, 0, -25))
    CATALOG["ship_tape_roll"] = (0.6, 0.25, 0.65)
    return finish([o, tail, tab], "ship_tape_roll")


def tape_gun():
    p = []
    hub = Vector((0.0, 0.0, 0.62))
    p.append(tape_ring("roll", 0.3, 0.155, 0.2, axis_rot=(90, 0, 0), loc=hub))
    # side frame plates (profile in X/Z, extruded along Y)
    prof = [(-0.26, 0.40), (-0.12, 0.30), (0.30, 0.13), (0.50, 0.13), (0.53, 0.24), (0.38, 0.31), (0.16, 0.42),
            (0.15, 0.62), (0.07, 0.75), (-0.08, 0.76), (-0.17, 0.66), (-0.27, 0.52)]
    for side in (-1, 1):
        pl = A.prism("plate", prof, 0.028, GUN, loc=(0, 0.143 if side > 0 else -0.115, 0), rot=(90, 0, 0))
        md = pl.modifiers.new("bev", "BEVEL")
        md.width = 0.01
        md.segments = 2
        A.apply_mods(pl)
        p.append(pl)
    p.append(A.box("braceRear", (0.1, 0.26, 0.07), loc=(-0.2, 0, 0.42), material=GUN, bevel=0.015))
    p.append(A.box("nose", (0.16, 0.26, 0.06), loc=(0.44, 0, 0.16), material=GUN, bevel=0.015))
    # hub axle + knurled tension knob on the -Y side
    p.append(A.cyl("axle", 0.05, 0.3, loc=hub, material=STEEL, verts=16, rot=(90, 0, 0)))
    p.append(A.cyl("knob", 0.085, 0.05, loc=hub + Vector((0, -0.17, 0)), material=DARK, verts=24, rot=(90, 0, 0)))
    for i in range(12):
        a = 2 * math.pi * i / 12
        p.append(A.box("knurl", (0.02, 0.05, 0.025), loc=hub + Vector((0.085 * math.cos(a), -0.17, 0.085 * math.sin(a))),
                       material=DARK, rot=(0, -math.degrees(a), 0)))
    p.append(A.cyl("knobCap", 0.04, 0.02, loc=hub + Vector((0, -0.2, 0)), material=STEEL, verts=16, rot=(90, 0, 0)))
    p.append(A.cyl("nut", 0.04, 0.03, loc=hub + Vector((0, 0.16, 0)), material=STEEL, verts=6, rot=(90, 0, 0)))
    # pistol grip with rubber finger ridges
    g0, g1 = Vector((-0.2, 0, 0.38)), Vector((-0.36, 0, -0.02))
    p.append(tube("grip", g0, g1, 0.072, GRIP, verts=16))
    p.append(A.sphere("gripEnd", 0.074, loc=g1, material=GRIP, seg=16, rings=8))
    d = (g1 - g0).normalized()
    for k in range(4):
        rg = A.torus("ridge", 0.072, 0.012, material=GRIP, seg=16, rseg=6)
        rg.rotation_mode = "QUATERNION"
        rg.rotation_quaternion = d.to_track_quat("Z", "Y")
        rg.location = g0.lerp(g1, 0.25 + 0.17 * k)
        A.apply_tf(rg)
        p.append(rg)
    p.append(A.box("gripCollar", (0.16, 0.2, 0.05), loc=(-0.2, 0, 0.36), material=GUN, bevel=0.02, rot=(0, 22, 0)))
    # top pressure roller + wipe-down flap
    p.append(A.cyl("roller", 0.045, 0.22, loc=(0.34, 0, 0.115), material=DARK, verts=16, rot=(90, 0, 0)))
    p.append(A.cyl("rollerAxle", 0.016, 0.25, loc=(0.34, 0, 0.115), material=STEEL, verts=8, rot=(90, 0, 0)))
    p.append(A.box("wipeFlap", (0.11, 0.2, 0.012), loc=(0.2, 0, 0.13), material=STEEL, rot=(0, -12, 0)))
    # tape path: off the roll, round the roller, out to the blade
    p.append(A.box("tapeRun", (0.42, 0.198, 0.006), loc=(0.17, 0, 0.21), material=TAPE, rot=(0, 31, 0)))
    p.append(A.box("tapeOut", (0.2, 0.198, 0.006), loc=(0.44, 0, 0.073), material=TAPE, rot=(0, -6, 0)))
    # serrated blade: teeth point +X, width along Y
    nT = 9
    teeth = []
    for i in range(nT):
        y0 = -0.11 + 0.22 * i / nT
        teeth += [(y0 + 0.22 / nT / 2, 0.035), (y0 + 0.22 / nT, 0.0)]
    blade_pts = [(-0.11, -0.03), (-0.11, 0.0)] + teeth + [(0.11, -0.03)]
    p.append(A.prism("blade", blade_pts, 0.008, STEEL, loc=(0.53, 0, 0.09), rot=(0, 0, -90)))
    p.append(A.box("guard", (0.08, 0.24, 0.022), loc=(0.53, 0, 0.165), material=GUARD, bevel=0.008, rot=(0, -25, 0)))
    p.append(A.box("guardLip", (0.022, 0.24, 0.06), loc=(0.575, 0, 0.135), material=GUARD, bevel=0.008))
    CATALOG["ship_tape_gun"] = (1.0, 1.0, 0.45)
    return finish(p, "ship_tape_gun")


def tape_seal():
    """H-seal strip for a 1-stud-wide box: across the top seam and 0.28 down each end. Scale X to the box width."""
    p = []
    W, d, th, wd = 1.0, 0.28, 0.012, 0.45
    p.append(A.box("top", (W, wd, th), loc=(0, 0, th / 2), material=TAPE))
    for sx in (-1, 1):
        p.append(A.box("drop", (th, wd, d), loc=(sx * (W / 2 + th / 2), 0, th - d / 2), material=TAPE))
    o = A.join(p, "ship_tape_seal")
    CATALOG["ship_tape_seal"] = (1.05, 0.3, 0.45)
    A.to_floor(o)
    flat(o)
    return o


# ================================================================ BUBBLE WRAP
DOME = dome_template(0.042, 0.03, seg=8, rings=2)


def bubble_grid_on_plane(nx, ny, pitch, z):
    mats = []
    for j in range(ny):
        for i in range(nx):
            x = (i - (nx - 1) / 2 + (0.5 if j % 2 else 0)) * pitch
            y = (j - (ny - 1) / 2) * pitch * 0.87
            mats.append(Matrix.Translation((x, y, z)))
    return mats


def bubble_roll():
    p = []
    L, R = 1.5, 0.4
    p.append(A.cyl("film", R, L, material=FILM, verts=40, rot=(0, 90, 0)))
    for side in (-1, 1):  # wound layers on the end faces
        for rr in (R - 0.06, R - 0.13, R - 0.2, R - 0.26):
            p.append(A.torus("layer", rr, 0.006, loc=(side * L / 2, 0, 0), material=FILM_DK, seg=40, rseg=4,
                             rot=(0, 90, 0)))
    p.append(boolean_cut(A.cyl("core", 0.13, L + 0.04, material=CARD, verts=24, rot=(0, 90, 0)),
                         A.cyl("cut", 0.1, L + 0.3, verts=24, rot=(0, 90, 0))))
    mats = []
    pitch = 0.105
    nA = int(2 * math.pi * R / pitch)
    nL = int((L - 0.08) / (pitch * 0.87))
    for j in range(nL):
        x = -L / 2 + 0.06 + j * pitch * 0.87
        for i in range(nA):
            a = 2 * math.pi * (i + (0.5 if j % 2 else 0)) / nA
            n = Vector((0, math.cos(a), math.sin(a)))
            mats.append(align_z(n, Vector((x, 0, 0)) + n * (R - 0.004)))
    p.append(stamp("domes", DOME[0], DOME[1], mats, FILM))
    # tail sheet unrolled along the floor toward the front
    tail_len = 0.75
    sh = A.box("tail", (L - 0.04, tail_len, 0.012), material=FILM)
    td = stamp("tailDomes", DOME[0], DOME[1], bubble_grid_on_plane(int((L - 0.1) / 0.105), int(tail_len / 0.091),
                                                                   0.105, 0.006), FILM)
    tail = A.join([sh, td], "tailSheet")
    A.place(tail, loc=(0, -tail_len / 2 - 0.05, -R + 0.006))
    p.append(tail)
    CATALOG["ship_bubble_roll"] = (1.6, 0.85, 1.3)
    o = A.join(p, "ship_bubble_roll")
    A.to_floor(o)
    shade(o, 50)
    return o


def bubble_wrap():
    """Bubble-wrapped padding bundle (Standard padding in the box): soft pillow wrap, fold flap, seam tape."""
    p = []
    W, D, H = 1.1, 0.8, 0.32
    p.append(A.box("pillow", (W, D, H), loc=(0, 0, H / 2), material=FILM, bevel=0.12, seg=4))
    mats = list(bubble_grid_on_plane(int((W - 0.18) / 0.105), int((D - 0.16) / 0.091), 0.105, H - 0.002))
    nx = int((W - 0.2) / 0.105)
    for side in (-1, 1):
        for i in range(nx):
            for k in range(2):
                x = (i - (nx - 1) / 2 + 0.5 * k) * 0.105
                mats.append(align_z((0, side, 0), Vector((x, side * (D / 2 - 0.002), 0.11 + k * 0.09))))
    p.append(stamp("domes", DOME[0], DOME[1], mats, FILM))
    fw, fd = W * 0.92, 0.32
    flap = A.box("flap", (fw, fd, 0.014), material=FILM_DK)
    fdom = stamp("flapDomes", DOME[0], DOME[1], bubble_grid_on_plane(int((fw - 0.1) / 0.105), 3, 0.105, 0.007), FILM)
    fl = A.join([flap, fdom], "flapAll")
    A.place(fl, loc=(0, -D / 2 + fd / 2 + 0.03, H + 0.045), rot=(-8, 0, 0))
    p.append(fl)
    for sz, lc in (((0.16, D - 0.2, 0.01), (0.25, 0.04, H + 0.004)),
                   ((0.16, 0.01, H - 0.22), (0.25, -D / 2 - 0.004, H / 2)),
                   ((0.16, 0.01, H - 0.22), (0.25, D / 2 + 0.004, H / 2))):
        p.append(A.box("seamTape", sz, loc=lc, material=TAPE))
    CATALOG["ship_bubble_wrap"] = (1.15, 0.45, 0.85)
    o = A.join(p, "ship_bubble_wrap")
    A.to_floor(o)
    shade(o, 50)
    return o


# ================================================================ PACKING PEANUTS
def _peanut_template():
    pts = []
    n = 9
    L, amp = 0.16, 0.03
    for k in range(n):
        t = k / (n - 1)
        pts.append(((t - 0.5) * L, amp * math.sin(2 * math.pi * (t - 0.5))))
    o = sweep("pt", pts, 0.032, 0.022, PEANUT, taper=3)
    for pp in o.data.polygons:
        pp.use_smooth = True
    v, f = mesh_data(o)
    bpy.data.objects.remove(o)
    return v, f


PEANUT_T = _peanut_template()


def peanut_heap(name, radius_x, radius_y, height, count, base_z=0.0, seed=1):
    rnd = random.Random(seed)
    cream, mint = [], []
    for _ in range(count):
        for _try in range(20):
            x, y = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
            if x * x + y * y <= 1:
                break
        r2 = x * x + y * y
        zmax = height * (1 - r2) ** 0.8
        z = base_z + rnd.uniform(0.25, 1.0) * zmax + 0.02
        M = (Matrix.Translation((x * radius_x, y * radius_y, z))
             @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z")
             @ Matrix.Rotation(rnd.uniform(-0.9, 0.9), 4, "X")
             @ Matrix.Rotation(rnd.uniform(-0.9, 0.9), 4, "Y"))
        (mint if rnd.random() < 0.16 else cream).append(M)
    parts = [stamp(name + "_c", PEANUT_T[0], PEANUT_T[1], cream, PEANUT)]
    if mint:
        parts.append(stamp(name + "_m", PEANUT_T[0], PEANUT_T[1], mint, PEANUT_M))
    return parts


def peanut_fill():
    """Loose-fill mound for a 1 x 1 stud box opening (scale X/Z to the box). Extra padding."""
    o = A.join(peanut_heap("fill", 0.48, 0.48, 0.28, 120, seed=7), "ship_peanut_fill")
    CATALOG["ship_peanut_fill"] = (1.05, 0.4, 1.05)
    A.to_floor(o)
    shade(o, 60)
    return o


def open_carton(W, D, H, t=0.035, flap_open=115):
    p = [A.box("bottom", (W, D, t), loc=(0, 0, t / 2), material=CARD)]
    for sy in (-1, 1):
        p.append(A.box("wallF", (W, t, H), loc=(0, sy * (D / 2 - t / 2), H / 2), material=CARD))
        fl = A.box("flapL", (W - 0.02, t, D * 0.5), loc=(0, 0, D * 0.25), material=CARD_DK)
        fl.rotation_euler = (math.radians(sy * -flap_open), 0, 0)
        fl.location = (0, sy * (D / 2 - t / 2), H)
        A.apply_tf(fl)
        p.append(fl)
    for sx in (-1, 1):
        p.append(A.box("wallS", (t, D - 2 * t, H), loc=(sx * (W / 2 - t / 2), 0, H / 2), material=CARD))
        fs = A.box("flapS", (t, D - 0.06, W * 0.45), loc=(0, 0, W * 0.225), material=CARD_DK)
        fs.rotation_euler = (0, math.radians(sx * (flap_open - 10)), 0)
        fs.location = (sx * (W / 2 - t / 2), 0, H)
        A.apply_tf(fs)
        p.append(fs)
    p.append(A.box("inner", (W - 2 * t - 0.002, D - 2 * t - 0.002, 0.004), loc=(0, 0, t + 0.002), material=CARD_IN))
    return p


def peanuts_carton():
    """Open carton of packing peanuts, heaped up and spilling a few: the Extra padding supply."""
    W, D, H = 0.95, 0.85, 0.8
    p = open_carton(W, D, H)
    p += peanut_heap("heap", W / 2 - 0.06, D / 2 - 0.06, 0.32, 130, base_z=H - 0.12, seed=3)
    rnd = random.Random(9)
    spill = [Matrix.Translation((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.75, -0.5), 0.022))
             @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z") for _ in range(9)]
    p.append(stamp("spill", PEANUT_T[0], PEANUT_T[1], spill, PEANUT))
    for dx in (-0.06, 0.06):  # printed peanut icon
        p.append(A.cyl("icon", 0.07, 0.006, loc=(dx, -D / 2 - 0.003, H * 0.45), material=CREAM, verts=20,
                       rot=(90, 0, 0)))
    CATALOG["ship_peanuts_carton"] = (1.6, 1.4, 1.7)
    return finish(p, "ship_peanuts_carton")


# ================================================================ CRINKLE PAPER
def paper_wad():
    o = crumple("ship_paper_wad", 0.22, KRAFT, subdiv=4, seed=11, squash=(1.15, 0.95, 0.85))
    CATALOG["ship_paper_wad"] = (0.55, 0.45, 0.5)
    A.to_floor(o)
    return o


def _shred_template():
    """Crinkle-cut paper shred: a thin zig-zag ribbon (solid, 4 verts per joint)."""
    n, L, a, h, t = 10, 0.34, 0.022, 0.03, 0.006
    verts, faces = [], []
    for k in range(n):
        x = (k / (n - 1) - 0.5) * L
        y = a if k % 2 else -a
        for dy, dz in ((-t / 2, -h / 2), (t / 2, -h / 2), (t / 2, h / 2), (-t / 2, h / 2)):
            verts.append((x, y + dy, dz))
    for k in range(n - 1):
        for i in range(4):
            i1 = (i + 1) % 4
            faces.append((k * 4 + i, k * 4 + i1, (k + 1) * 4 + i1, (k + 1) * 4 + i))
    faces.append((3, 2, 1, 0))
    faces.append(tuple((n - 1) * 4 + i for i in range(4)))
    o = A.mesh_obj("shred", verts, faces, KRAFT)
    A.fix_normals(o)
    v, f = mesh_data(o)
    bpy.data.objects.remove(o)
    return v, f


SHRED_T = _shred_template()
KRAFT_DK = A.mat("kraft_paper_dark", "#B98B4E", rough=0.85)


def shred_heap(name, rx, ry, height, count, seed=1, base_z=0.0):
    rnd = random.Random(seed)
    light, dark = [], []
    for _ in range(count):
        for _try in range(20):
            x, y = rnd.uniform(-1, 1), rnd.uniform(-1, 1)
            if x * x + y * y <= 1:
                break
        zmax = height * (1 - (x * x + y * y)) ** 0.7
        M = (Matrix.Translation((x * rx, y * ry, base_z + rnd.uniform(0.2, 1.0) * zmax + 0.02))
             @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z")
             @ Matrix.Rotation(rnd.uniform(-1.2, 1.2), 4, "X")
             @ Matrix.Rotation(rnd.uniform(-0.5, 0.5), 4, "Y"))
        (dark if rnd.random() < 0.3 else light).append(M)
    return [stamp(name + "_l", SHRED_T[0], SHRED_T[1], light, KRAFT),
            stamp(name + "_d", SHRED_T[0], SHRED_T[1], dark, KRAFT_DK)]


def paper_fill():
    """Crinkle-cut kraft paper nest for a 1 x 1 stud box opening (scale X/Z to the box). Basic padding.
    Shreds make the bed; two crumpled sheets sit on top so it reads as paper from far away."""
    p = shred_heap("shreds", 0.48, 0.48, 0.26, 170, seed=5)
    for i, (x, y, r) in enumerate(((-0.2, -0.12, 0.17), (0.22, 0.15, 0.15))):
        w = crumple("w%d" % i, r, KRAFT, subdiv=3, seed=100 + i, squash=(1.2, 1.0, 0.75))
        A.place(w, loc=(x, y, 0.2), rot=(0, 0, 40 * i))
        p.append(w)
    o = A.join(p, "ship_paper_fill")
    flat(o)
    CATALOG["ship_paper_fill"] = (1.05, 0.5, 1.05)
    A.to_floor(o)
    return o


# ================================================================ LABEL + PRINTER
def label_parts(W=0.9, H=1.35, th=0.01):
    """4x6-style label in the X/Z plane, printed face toward -Y. Fictional carrier "SHIP IT!"."""
    p = []
    fy = -th / 2 - 0.002
    s = W / 0.9  # layout was drawn for W = 0.9

    def bar(name, w, h, x, z, m=INK):
        return A.box(name, (w * s, 0.004, h * s), loc=(x * s, fy, z * s), material=m)

    p.append(A.panel("sheet", W, H, th, 0.04 * s, PAPER, loc=(0, 0, 0)))
    top = H / 2 / s
    p.append(A.panel("band", W - 0.06 * s, 0.22 * s, 0.004, 0.025 * s, TEAL, loc=(0, fy + 0.002, (top - 0.15) * s)))
    p.append(text_mesh("brand", "SHIP IT!", 0.13 * s, 0.004, PAPER, loc=(-0.1 * s, fy - 0.003, (top - 0.15) * s)))
    p.append(A.box("logoBox", (0.1 * s, 0.004, 0.085 * s), loc=(0.25 * s, fy - 0.003, (top - 0.15) * s),
                   material=PAPER))
    p.append(A.box("logoTape", (0.02 * s, 0.004, 0.085 * s), loc=(0.25 * s, fy - 0.004, (top - 0.15) * s),
                   material=TEAL_DK))
    p.append(bar("rule1", 0.82, 0.008, 0, top - 0.29))
    p.append(text_mesh("from", "FROM", 0.04 * s, 0.003, INK, loc=(-0.4 * s, fy - 0.002, (top - 0.33) * s),
                       align="LEFT"))
    for k, w in enumerate((0.34, 0.28, 0.3)):
        p.append(bar("fromL", w, 0.018, -0.4 + w / 2, top - 0.37 - k * 0.035))
    p.append(bar("routeBox", 0.24, 0.2, 0.29, top - 0.41))
    p.append(text_mesh("route", "A1", 0.12 * s, 0.004, PAPER, loc=(0.29 * s, fy - 0.003, (top - 0.41) * s)))
    p.append(bar("rule2", 0.82, 0.008, 0, top - 0.53))
    p.append(text_mesh("to", "TO", 0.06 * s, 0.003, INK, loc=(-0.4 * s, fy - 0.002, (top - 0.58) * s), align="LEFT"))
    for k, w in enumerate((0.6, 0.5, 0.56)):
        p.append(bar("toL", w, 0.03, -0.25 + w / 2, top - 0.58 - k * 0.06))
    p.append(bar("rule3", 0.82, 0.008, 0, top - 0.8))
    rnd = random.Random(42)
    x = -0.37
    while x < 0.36:
        w = rnd.choice((0.006, 0.006, 0.012, 0.018))
        p.append(bar("bc", w, 0.24, x + w / 2, top - 0.97))
        x += w + rnd.choice((0.006, 0.01, 0.014))
    p.append(text_mesh("track", "SI 4821 7730 9015", 0.035 * s, 0.003, INK, loc=(0, fy - 0.002, (top - 1.13) * s)))
    qx, qz = 0.32, -top + 0.13
    p.append(bar("qrBg", 0.17, 0.17, qx, qz, PAPER))
    for i in range(7):
        for j in range(7):
            if i in (0, 6) or j in (0, 6) or rnd.random() < 0.45:
                p.append(A.box("qr", (0.021 * s, 0.004, 0.021 * s),
                               loc=((qx - 0.063 + i * 0.021) * s, fy - 0.001, (qz - 0.063 + j * 0.021) * s),
                               material=INK))
    p.append(text_mesh("svc", "PRIORITY", 0.05 * s, 0.003, TEAL_DK, loc=(-0.4 * s, fy - 0.002, qz * s),
                       align="LEFT"))
    return p


def label():
    o = A.join(label_parts(), "ship_label")
    CATALOG["ship_label"] = (0.9, 1.35, 0.03)
    A.to_floor(o)
    flat(o)
    return o


def label_printer():
    """Thermal label printer: rounded body, clamshell lid seam, a fresh label feeding out the front slot."""
    p = []
    W, D, H = 0.95, 0.9, 0.55
    p.append(A.box("body", (W, D, H * 0.55), loc=(0, 0, H * 0.275), material=WHITE, bevel=0.08, seg=4))
    p.append(A.box("lid", (W - 0.02, D - 0.06, H * 0.5), loc=(0, 0.02, H * 0.75), material=WHITE, bevel=0.12, seg=5))
    p.append(A.box("lidSeam", (W + 0.004, D - 0.02, 0.018), loc=(0, 0.01, H * 0.55), material=DARK))
    p.append(A.box("accent", (W - 0.1, 0.03, 0.06), loc=(0, D / 2, H * 0.3), material=TEAL, bevel=0.012))
    p.append(A.box("window", (0.4, 0.3, 0.02), loc=(0, 0.1, H - 0.005), material=FILM_DK, bevel=0.008))
    p.append(A.box("slot", (0.62, 0.05, 0.04), loc=(0, -D / 2 + 0.02, H * 0.45), material=DARK, bevel=0.01))
    p.append(A.cyl("button", 0.055, 0.04, loc=(0.32, -D / 2 + 0.02, H * 0.22), material=TEAL, verts=20,
                   rot=(90, 0, 0)))
    p.append(A.cyl("led", 0.018, 0.03, loc=(0.32, -D / 2 + 0.01, H * 0.33), material=LED, verts=12, rot=(90, 0, 0)))
    p.append(text_mesh("brand", "SHIP IT!", 0.07, 0.01, TEAL_DK, loc=(-0.2, -D / 2 + 0.03, H * 0.22)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.cyl("foot", 0.05, 0.03, loc=(sx * (W / 2 - 0.12), sy * (D / 2 - 0.12), 0.0), material=DARK,
                           verts=12))
    # fresh label feeding out of the slot, tilted down 12 degrees, printed side up
    lw, lh, tilt = 0.5, 0.75, 12
    lab = A.join(label_parts(lw, lh, 0.008), "lab")
    lab.rotation_euler = (math.radians(-90 + tilt), 0, 0)
    lab.location = (0, -D / 2 + 0.03 - lh / 2 * math.cos(math.radians(tilt)),
                    H * 0.45 - lh / 2 * math.sin(math.radians(tilt)))
    A.apply_tf(lab)
    p.append(lab)
    CATALOG["ship_label_printer"] = (1.0, 0.7, 1.75)
    o = A.join(p, "ship_label_printer")
    A.to_floor(o)
    shade(o, 40)
    return o


# ================================================================ DROP-OFF BIN
def dropoff_bin():
    """Parcel drop box: chunky rounded body on legs, domed top, pull-down hopper, access door, brand panel."""
    p = []
    W, D, H0, H = 2.8, 2.3, 0.55, 3.2
    p.append(A.box("body", (W, D, H), loc=(0, 0, H0 + H / 2), material=ORANGE, bevel=0.18, seg=4))
    # domed lid: half-ellipse profile (Y/Z) extruded along X, closed at both ends
    R = D / 2 - 0.02
    arc = [(R * math.cos(math.pi * i / 24), 0.45 * R * math.sin(math.pi * i / 24)) for i in range(25)]
    top = A.prism("dome", arc, W - 0.1, ORANGE, loc=(-(W - 0.1) / 2, 0, H0 + H - 0.05), rot=(90, 0, 90))
    p.append(top)
    # back: pickup-times plate + hinge strip
    p.append(A.panel("schedule", 1.3, 0.9, 0.04, 0.08, CREAM, loc=(0, D / 2 + 0.02, H0 + H * 0.6)))
    p.append(A.box("schedTitle", (1.0, 0.03, 0.12), loc=(0, D / 2 + 0.045, H0 + H * 0.6 + 0.28), material=TEAL))
    for k in range(4):
        p.append(A.box("schedLine", (0.9 - 0.12 * (k % 2), 0.03, 0.05),
                       loc=(0, D / 2 + 0.045, H0 + H * 0.6 + 0.08 - k * 0.12), material=DARK))
    p.append(A.box("hinge", (W - 0.5, 0.08, 0.1), loc=(0, D / 2 + 0.02, H0 + H - 0.25), material=DARK, bevel=0.03))
    p.append(A.box("topTrim", (W + 0.06, D + 0.06, 0.12), loc=(0, 0, H0 + H - 0.04), material=CREAM, bevel=0.05))
    p.append(A.box("baseTrim", (W + 0.06, D + 0.06, 0.14), loc=(0, 0, H0 + 0.06), material=DARK, bevel=0.05))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.box("leg", (0.3, 0.3, H0), loc=(sx * (W / 2 - 0.3), sy * (D / 2 - 0.3), H0 / 2),
                           material=DARK, bevel=0.05))
            p.append(A.box("foot", (0.42, 0.42, 0.06), loc=(sx * (W / 2 - 0.3), sy * (D / 2 - 0.3), 0.03),
                           material=DARK, bevel=0.02))
    fy = -D / 2
    # hopper recess + pull-down chute door tilted out 14 degrees, with handle
    hz = H0 + H * 0.74
    tilt = math.radians(14)
    p.append(A.box("hopperRecess", (2.0, 0.08, 0.95), loc=(0, fy + 0.02, hz), material=DARK, bevel=0.06))
    pivot = Vector((0, fy - 0.08, hz - 0.43))
    up = Vector((0, -math.sin(tilt), math.cos(tilt)))
    out = Vector((0, -math.cos(tilt), -math.sin(tilt)))
    hop = A.box("hopper", (1.9, 0.12, 0.85), loc=(0, 0, 0.425), material=CREAM, bevel=0.05)
    A.place(hop, loc=pivot, rot=(14, 0, 0))
    p.append(hop)
    htop = pivot + up * 0.85
    hb = htop + out * 0.14 - up * 0.1
    p.append(tube("handle", (-0.6, hb.y, hb.z), (0.6, hb.y, hb.z), 0.045, DARK, verts=12))
    for sx in (-0.6, 0.6):
        base = htop + out * 0.05 - up * 0.16
        p.append(tube("hpost", (sx, hb.y, hb.z), (sx, base.y, base.z), 0.04, DARK, verts=10))
    tc = pivot + up * 0.4 + out * 0.07
    p.append(text_mesh("drop", "DROP PACKAGES", 0.15, 0.02, TEAL_DK, loc=tuple(tc), rot=(90 + 14, 0, 0)))
    # brand panel on the front
    pz = H0 + H * 0.36
    p.append(A.panel("brandPanel", 2.1, 0.75, 0.05, 0.12, CREAM, loc=(0, fy - 0.01, pz)))
    p.append(text_mesh("brand", "SHIP IT!", 0.42, 0.05, ORANGE, loc=(-0.25, fy - 0.05, pz)))
    p.append(A.box("logoBox", (0.42, 0.05, 0.36), loc=(0.72, fy - 0.05, pz), material=TEAL, bevel=0.03))
    p.append(A.box("logoTape", (0.08, 0.06, 0.36), loc=(0.72, fy - 0.06, pz), material=TAPE))
    # access door outline + lock low on the front
    dz = H0 + 0.55
    for (w, h, x, z) in ((2.0, 0.035, 0, dz + 0.2), (2.0, 0.035, 0, dz - 0.2), (0.035, 0.4, -1.0, dz),
                         (0.035, 0.4, 1.0, dz)):
        p.append(A.box("doorLine", (w, 0.03, h), loc=(x, fy - 0.005, z), material=DARK))
    p.append(A.cyl("lock", 0.07, 0.06, loc=(0.85, fy - 0.03, dz), material=STEEL, verts=16, rot=(90, 0, 0)))
    for sx in (-1, 1):  # side package glyph + stripe
        x = sx * (W / 2 + 0.01)
        p.append(A.box("sideGlyph", (0.04, 0.9, 0.75), loc=(x, 0, H0 + H * 0.5), material=CREAM, bevel=0.06))
        p.append(A.box("sideTape", (0.05, 0.16, 0.75), loc=(x, 0, H0 + H * 0.5), material=TAPE))
        p.append(A.box("sideStripe", (0.03, D - 0.3, 0.12), loc=(x, 0, H0 + H * 0.18), material=TEAL))
    CATALOG["ship_dropoff_bin"] = (3.0, 4.6, 2.7)
    o = A.join(p, "ship_dropoff_bin")
    A.to_floor(o)
    shade(o, 40)
    return o


# ================================================================ SHIPPING BOXES (owner 2026-12-20: Small + Medium, no Large)
# Regular slotted container (FEFCO 0201): four walls, a manufacturer's joint glued down one corner, every flap
# half the box depth so the two major (long-side) flaps meet in the middle and the minor flaps tuck under them.
# Prints in one brown ink like a real carton: ISO "this way up" arrows, a fragile glass, a box-maker's certificate
# ring; plus a big coloured size badge (S teal / M orange) so players can tell the sizes apart at a glance.
PRINT = A.mat("carton_print", "#4A2E1C", rough=0.7)
BOX_SIZES = {  # L (X), D (Y), H (Z), badge letter, badge material
    "small": (1.8, 1.5, 1.4, "S", TEAL),
    "medium": (2.6, 2.2, 2.0, "M", ORANGE),
}
BT = 0.05  # board thickness


def zigzag(name, length, z, amp, pitch=0.035, w=0.008):
    """Fluted edge: a zig-zag ribbon along X at height z, wiggling +-amp in Y (the corrugation seen on a cut edge)."""
    n = max(2, int(length / pitch))
    verts, faces = [], []
    for i in range(n + 1):
        x = -length / 2 + length * i / n
        y = amp if i % 2 else -amp
        verts += [(x - w / 2, y, z), (x + w / 2, y, z)]
    for i in range(n):
        a = 2 * i
        faces.append((a, a + 1, a + 3, a + 2))
    o = A.mesh_obj(name, verts, faces, CARD_DK)
    return o


def board(name, length, height, inner=True):
    """Upright board piece along X (thickness Y, rising +Z from z=0) with a lighter inner liner on +Y and a
    fluted top edge."""
    p = [A.box(name, (length, BT, height), loc=(0, 0, height / 2), material=CARD)]
    if inner:
        p.append(A.box(name + "In", (length - 0.01, 0.004, height - 0.01), loc=(0, BT / 2 + 0.002, height / 2),
                       material=CARD_IN))
    p.append(A.box(name + "Edge", (length - 0.004, BT - 0.012, 0.004), loc=(0, 0, height + 0.001),
                   material=CARD_IN))
    p.append(zigzag(name + "Flute", length - 0.02, height + 0.0035, BT * 0.3))
    return A.join(p, name)


def tf(o, rz=0.0, rx=0.0, loc=(0, 0, 0)):
    """Rotate a board about its bottom edge (X tilt), then spin about Z, then move."""
    o.matrix_world = (Matrix.Translation(loc) @ Matrix.Rotation(math.radians(rz), 4, "Z")
                      @ Matrix.Rotation(math.radians(rx), 4, "X")) @ o.matrix_world
    A.apply_tf(o)
    return o


FACES = {  # face -> (rotation for prism/text, function(u, v, L, D) -> location on the face)
    "front": ((90, 0, 0), lambda u, v, L, D: (u, -D / 2 - 0.001, v)),
    "back": ((90, 0, 180), lambda u, v, L, D: (-u, D / 2 + 0.001, v)),
    "left": ((90, 0, -90), lambda u, v, L, D: (-L / 2 - 0.001, -u, v)),
    "right": ((90, 0, 90), lambda u, v, L, D: (L / 2 + 0.001, u, v)),
}
DEP = 0.006


def decal_prism(name, face, pts, u, v, L, D, material, depth=DEP):
    rot, at = FACES[face]
    return A.prism(name, pts, depth, material, loc=at(u, v, L, D), rot=rot)


def decal_text(name, face, body, size, u, v, L, D, material):
    rot, at = FACES[face]
    o = text_mesh(name, body, size, DEP, material, loc=(0, 0, 0), rot=(0, 0, 0))
    # text_mesh is centred on its depth: push it out by half the depth along the face normal
    x, y, z = at(u, v, L, D)
    nrm = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}[face]
    o.rotation_euler = tuple(math.radians(a) for a in rot)
    o.location = (x + nrm[0] * DEP / 2, y + nrm[1] * DEP / 2, z)
    A.apply_tf(o)
    return o


def this_way_up(face, u, v, s, L, D):
    """ISO 780 'this way up': two arrows over a bar."""
    arrow = [(-0.035, -0.12), (0.035, -0.12), (0.035, 0.03), (0.085, 0.03), (0.0, 0.13), (-0.085, 0.03),
             (-0.035, 0.03)]
    p = []
    for du in (-0.1, 0.1):
        p.append(decal_prism("upArrow", face, [(x * s, y * s) for x, y in arrow], u + du * s, v + 0.02 * s, L, D,
                             PRINT))
    p.append(decal_prism("upBar", face, [(-0.2 * s, -0.02 * s), (0.2 * s, -0.02 * s), (0.2 * s, 0.02 * s),
                                         (-0.2 * s, 0.02 * s)], u, v - 0.14 * s, L, D, PRINT))
    return p


def fragile_glass(face, u, v, s, L, D):
    """ISO 780 'fragile': a wine glass with a crack, inside a thin frame."""
    bowl = [(math.cos(a) * 0.09, math.sin(a) * 0.11 + 0.07)
            for a in [math.radians(180 + 180 * i / 10) for i in range(11)]] + [(0.09, 0.16), (-0.09, 0.16)]
    p = [decal_prism("glassBowl", face, [(x * s, y * s) for x, y in bowl], u, v, L, D, PRINT),
         decal_prism("glassStem", face, [(-0.012 * s, -0.12 * s), (0.012 * s, -0.12 * s), (0.012 * s, -0.04 * s),
                                         (-0.012 * s, -0.04 * s)], u, v, L, D, PRINT),
         decal_prism("glassFoot", face, [(-0.07 * s, -0.14 * s), (0.07 * s, -0.14 * s), (0.07 * s, -0.115 * s),
                                         (-0.07 * s, -0.115 * s)], u, v, L, D, PRINT)]
    crack = [(-0.02, 0.16), (0.01, 0.11), (-0.015, 0.08), (0.02, 0.03), (0.03, 0.035), (-0.005, 0.08),
             (0.02, 0.11), (-0.008, 0.16)]
    p.append(decal_prism("glassCrack", face, [(x * s, y * s) for x, y in crack], u, v, L, D, CARD, depth=DEP * 1.6))
    for (w, h, du, dv) in ((0.32, 0.012, 0, 0.19), (0.32, 0.012, 0, -0.18), (0.012, 0.38, -0.16, 0),
                           (0.012, 0.38, 0.16, 0)):
        p.append(decal_prism("glassFrame", face, [(-w / 2 * s, -h / 2 * s), (w / 2 * s, -h / 2 * s),
                                                  (w / 2 * s, h / 2 * s), (-w / 2 * s, h / 2 * s)],
                             u + du * s, v + dv * s, L, D, PRINT))
    return p


def size_badge(face, letter, mat_badge, u, v, r, L, D):
    p = [decal_prism("badgeRing", face, A.circle_pts(r * 1.12, 28), u, v, L, D, PRINT),
         decal_prism("badge", face, A.circle_pts(r, 28), u, v, L, D, mat_badge, depth=DEP * 1.5)]
    rot, at = FACES[face]
    p.append(decal_text("badgeTxt", face, letter, r * 1.45, u, v - r * 0.02, L, D, PAPER))
    # push the letter out past the badge disc
    nrm = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}[face]
    p[-1].location = (nrm[0] * DEP, nrm[1] * DEP, 0)
    A.apply_tf(p[-1])
    return p


def cert_stamp(face, u, v, r, L, D):
    """Box-maker's certificate: a ring with a few lines of tiny print."""
    ring = A.circle_pts(r, 28) + A.circle_pts(r * 0.86, 28)[::-1]
    p = [decal_prism("certOuter", face, A.circle_pts(r, 28), u, v, L, D, PRINT),
         decal_prism("certInner", face, A.circle_pts(r * 0.87, 28), u, v, L, D, CARD, depth=DEP * 1.4)]
    for k, w in enumerate((0.9, 1.2, 1.1, 0.8)):
        hw = r * w * 0.6
        dv = r * (0.45 - k * 0.3)
        p.append(decal_prism("certLine", face, [(-hw, -0.012), (hw, -0.012), (hw, 0.012), (-hw, 0.012)], u, v + dv,
                             L, D, PRINT, depth=DEP * 1.8))
    del ring
    return p


def box_prints(L, D, H, letter, mat_badge):
    s = min(L, H) / 2.0
    p = []
    # front: arrows top-left, fragile top-right, size badge centre
    p += this_way_up("front", -L / 2 + 0.38 * s + 0.1, H - 0.32 * s - 0.08, s, L, D)
    p += fragile_glass("front", L / 2 - 0.32 * s - 0.1, H - 0.3 * s - 0.08, s, L, D)
    p += size_badge("front", letter, mat_badge, 0, H * 0.42, 0.3 * s, L, D)
    # back: arrows + badge
    p += this_way_up("back", 0, H - 0.32 * s - 0.08, s, L, D)
    p += size_badge("back", letter, mat_badge, 0, H * 0.4, 0.26 * s, L, D)
    # ends: badge + arrows; the left end also carries the box-maker's certificate low in a corner
    p += size_badge("left", letter, mat_badge, 0, H * 0.5, 0.24 * s, L, D)
    p += this_way_up("right", 0, H - 0.3 * s - 0.08, s * 0.8, L, D)
    p += size_badge("right", letter, mat_badge, 0, H * 0.42, 0.22 * s, L, D)
    p += cert_stamp("left", D / 2 - 0.2 * s - 0.08, 0.2 * s + 0.08, 0.17 * s, L, D)
    return p


def mfr_joint(L, D, H):
    """Glued manufacturer's joint: a narrow tab down the back-right corner on the right end."""
    return [A.box("mfrJoint", (0.006, 0.16, H - 0.06), loc=(L / 2 + 0.003, D / 2 - 0.1, H / 2), material=CARD_DK),
            A.box("mfrEdge", (0.008, 0.006, H - 0.06), loc=(L / 2 + 0.004, D / 2 - 0.18, H / 2), material=CARD_IN)]


def box_closed_model(size):
    L, D, H, letter, mb = BOX_SIZES[size]
    p = [A.box("body", (L, D, H - BT), loc=(0, 0, (H - BT) / 2), material=CARD, bevel=0.02, seg=2)]
    # the two major flaps folded flat on top, meeting in a seam down the middle (minor flaps hidden below)
    for sy in (-1, 1):
        p.append(A.box("majorFlap", (L - 0.004, D / 2 - 0.008, BT), loc=(0, sy * (D / 4 + 0.002), H - BT / 2),
                       material=CARD, bevel=0.012, seg=2))
        p.append(A.box("foldLine", (L - 0.04, 0.008, 0.008), loc=(0, sy * (D / 2 + 0.001), H - BT - 0.001),
                       material=CARD_DK))
    p.append(A.box("seam", (L - 0.02, 0.012, BT * 0.6), loc=(0, 0, H - BT * 0.35), material=CARD_DK))
    for sx in (-1, 1):  # minor-flap fold lines on the ends
        p.append(A.box("minorFold", (0.008, D - 0.04, 0.008), loc=(sx * (L / 2 + 0.001), 0, H - BT - 0.001),
                       material=CARD_DK))
        for sy in (-1, 1):  # flute showing on the flap ends at the seam
            z = zigzag("seamFlute", D / 2 - 0.03, 0, BT * 0.3)
            z.rotation_euler = (math.radians(90), 0, math.radians(90))
            z.location = (sx * (L / 2 + 0.0015), sy * (D / 4 + 0.002), H - BT / 2)
            A.apply_tf(z)
            p.append(z)
    p += mfr_joint(L, D, H - BT)
    p += box_prints(L, D, H - BT, letter, mb)
    name = "ship_box_%s_closed" % size
    o = finish(p, name, smooth=False)
    CATALOG[name] = (round(L + 0.02, 2), round(H, 2), round(D + 0.02, 2))
    return o


FLAP_TILT = {"small": (112, 104, 118, 108), "medium": (110, 102, 116, 106)}


def box_open_model(size):
    L, D, H, letter, mb = BOX_SIZES[size]
    fh = D / 2  # every RSC flap is half the depth
    a = FLAP_TILT[size]
    p = [A.box("bottom", (L - 2 * BT, D - 2 * BT, BT), loc=(0, 0, BT / 2), material=CARD)]
    p.append(A.box("floor", (L - 2 * BT - 0.004, D - 2 * BT - 0.004, 0.004), loc=(0, 0, BT + 0.002),
                   material=CARD_IN))
    p.append(A.box("floorSeam", (L - 2 * BT - 0.02, 0.012, 0.004), loc=(0, 0, BT + 0.004), material=CARD_DK))
    # long walls (front/back) with major flaps hinged at the top, tilted out and slightly down
    for i, sy in enumerate((-1, 1)):
        w = board("wallLong", L, H)
        tf(w, rz=0 if sy < 0 else 180, loc=(0, sy * (D / 2 - BT / 2), 0))
        p.append(w)
        f = board("majorFlap", L - 0.01, fh)
        tf(f, rz=0 if sy < 0 else 180, rx=a[i], loc=(0, sy * (D / 2 - BT / 2), H))
        p.append(f)
    # short walls (ends) with minor flaps
    for i, sx in enumerate((-1, 1)):
        w = board("wallEnd", D - 2 * BT, H)
        tf(w, rz=90 * sx, loc=(sx * (L / 2 - BT / 2), 0, 0))
        p.append(w)
        f = board("minorFlap", D - 0.04, fh)
        tf(f, rz=90 * sx, rx=a[2 + i], loc=(sx * (L / 2 - BT / 2), 0, H))
        p.append(f)
    p += mfr_joint(L, D, H)
    p += box_prints(L, D, H, letter, mb)
    name = "ship_box_%s_open" % size
    o = finish(p, name, smooth=False)
    mn, mx = A.bounds([o])
    CATALOG[name] = (round(mx.x - mn.x, 2), round(mx.z - mn.z, 2), round(mx.y - mn.y, 2))
    return o


# ================================================================ build all
BUILDERS = {
    "ship_box_small_closed": lambda: box_closed_model("small"),
    "ship_box_small_open": lambda: box_open_model("small"),
    "ship_box_medium_closed": lambda: box_closed_model("medium"),
    "ship_box_medium_open": lambda: box_open_model("medium"),
    "ship_tape_gun": tape_gun, "ship_tape_roll": tape_roll, "ship_tape_seal": tape_seal,
    "ship_bubble_roll": bubble_roll, "ship_bubble_wrap": bubble_wrap,
    "ship_peanuts_carton": peanuts_carton, "ship_peanut_fill": peanut_fill,
    "ship_paper_wad": paper_wad, "ship_paper_fill": paper_fill,
    "ship_label": label, "ship_label_printer": label_printer,
    "ship_dropoff_bin": dropoff_bin,
}
only = [a for a in ARGS if a.startswith("--only=")]
only = only[0].split("=", 1)[1].split(",") if only else None
assets = {}
for name, fn in BUILDERS.items():
    if only is None or name in only:
        assets[name] = fn()
        print("BUILT", name, A.tris(assets[name]))

cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)
report = {}
for name, o in assets.items():
    mn, mx = A.bounds([o])
    sz = mx - mn
    report[name] = {"tris": A.tris(o), "size_xyz_blender": [round(v, 3) for v in sz],
                    "hitbox_roblox": list(CATALOG.get(name, ())), "min_z": round(mn.z, 4)}
    if "--no-turn" in ARGS:
        continue
    paths = A.turnaround([o], os.path.join(prev, name), cam)
    A.contact_sheet(paths, os.path.join(prev, name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)

sc = bpy.context.scene


def render_group(objs, path, az=-25, el=18, res=(1600, 800), lens=60):
    for o2 in sc.objects:
        if o2.type == "MESH":
            o2.hide_render = o2 not in objs
    mn, mx = A.bounds(objs)
    c = (mn + mx) / 2
    sc.render.resolution_x, sc.render.resolution_y = res
    cam.data.lens = lens
    dist = max((mx - mn).x / 2 / 0.3, (mx - mn).z / 2 / 0.16) * 1.3
    A.look_at(cam, c, az, el, dist)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    sc.render.resolution_x = sc.render.resolution_y = 560


def lineup(names, path, gap=0.5):
    objs = [assets[n] for n in names if n in assets]
    if not objs:
        return
    x = 0.0
    for o in objs:
        mn, mx = A.bounds([o])
        o.location.x = x - mn.x
        x += (mx.x - mn.x) + gap
    bpy.context.view_layer.update()
    for o in objs:
        o.location.x -= (x - gap) / 2
    bpy.context.view_layer.update()
    render_group(objs, path)
    for o in objs:
        o.location.x = 0
    bpy.context.view_layer.update()


if "--no-lineup" not in ARGS and only is None:
    # stand-in for the existing in-game carton (3.4 x 3 x 2.6 studs) for true scale; not exported
    assets["zz_ref_box"] = A.join([A.box("refBox", (3.4, 2.6, 3.0), loc=(0, 0, 1.5), material=CARD, bevel=0.05)],
                                  "zz_ref_box")
    lineup(["ship_tape_gun", "ship_tape_roll", "ship_label_printer", "ship_label", "ship_paper_wad",
            "ship_bubble_wrap", "ship_bubble_roll", "ship_peanuts_carton", "zz_ref_box"],
           os.path.join(prev, "shipping_lineup_supplies.png"), gap=0.35)
    lineup(["ship_dropoff_bin", "zz_ref_box"], os.path.join(prev, "shipping_lineup_bin.png"), gap=0.8)

    # packing-flow demo: three open boxes (paper / bubble / peanuts) + one sealed, labelled box
    demo = []
    BW, BD, BH = 1.6, 1.3, 1.1
    for i, fill in enumerate(("ship_paper_fill", "ship_bubble_wrap", "ship_peanut_fill")):
        x = (i - 1.5) * 2.1
        bx = A.join(open_carton(BW, BD, BH, flap_open=120), "demoBox%d" % i)
        A.place(bx, loc=(x, 0, 0))
        f = copy_of(assets[fill], "demoFill%d" % i)
        mn, mx = A.bounds([f])
        sx = (BW - 0.12) / (mx.x - mn.x)
        sy = (BD - 0.12) / (mx.y - mn.y)
        f.scale = (sx, sy, min(sx, sy) * (0.8 if fill == "ship_bubble_wrap" else 1.0))
        bpy.context.view_layer.update()
        mn, mx = A.bounds([f])
        f.location = (x - (mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, BH - 0.25 - mn.z)
        bpy.context.view_layer.update()
        demo += [bx, f]
    x = 1.5 * 2.1
    demo.append(A.box("sealed", (BW, BD, BH), loc=(x, 0, BH / 2), material=CARD, bevel=0.03))
    demo.append(A.box("seam", (BW + 0.005, 0.02, 0.01), loc=(x, 0, BH + 0.002), material=CARD_DK))
    tp = copy_of(assets["ship_tape_seal"], "demoTape")
    tp.scale = (BW, 0.9, 1.0)
    bpy.context.view_layer.update()
    mn, mx = A.bounds([tp])
    tp.location = (x, 0, BH + 0.012 - mx.z)
    lb = copy_of(assets["ship_label"], "demoLabel")
    lb.scale = (0.55, 0.55, 0.55)
    bpy.context.view_layer.update()
    mn, mx = A.bounds([lb])
    lb.location = (x - 0.25, -BD / 2 - mx.y - 0.002, 0.2)
    demo += [tp, lb]
    bpy.context.view_layer.update()
    render_group(demo, os.path.join(prev, "shipping_flow_demo.png"), az=-18, el=30)

BOXES = ["ship_box_small_closed", "ship_box_small_open", "ship_box_medium_closed", "ship_box_medium_open"]
if "--no-lineup" not in ARGS and all(b in assets for b in BOXES):
    if "zz_ref_box" not in assets:
        assets["zz_ref_box"] = A.join([A.box("refBox", (3.4, 2.6, 3.0), loc=(0, 0, 1.5), material=CARD, bevel=0.05)],
                                      "zz_ref_box")
    lineup(BOXES + ["zz_ref_box"], os.path.join(prev, "shipping_boxes_lineup.png"), gap=0.6)


if EXPORT:
    for name, o in list(assets.items()):
        if name.startswith("ship_"):
            lod = A.make_lod(o, 0.35)
            report[name]["lod1_tris"] = A.tris(lod)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "shipping_props.blend"))
with open(os.path.join(OUT, "shipping_props_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
