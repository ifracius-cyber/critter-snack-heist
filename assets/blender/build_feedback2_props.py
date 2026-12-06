"""Owner feedback #2 props (FEEDBACK_2 items 9, 10, 11, 13 + item 18 cartoon look).

Four Blender meshes that replace orange placeholder Parts:
    heist_snackomatic   Big Heist "Snack-o-Matic" vending machine   (+ heist_snackomatic_door, hinged glass door)
    sell_stand          Sell Station market stall                    (blank hanging sign plate)
    exit_gate           Exit Point burrow arch                       (+ exit_gate_ring, flat ground ring)
    spin_machine        Den spin machine (gumball / prize wheel)     (+ spin_machine_wheel, + spin_machine_dome glass)

    blender --background --factory-startup --python build_feedback2_props.py -- --out <assets/blender/out>
    flags (after --): --only a,b  --no-previews  --no-fail  --map-size 1024  --bake-samples 48

Style (FEEDBACK_2 item 18, supersedes realistic PBR for these props): cartoony. Chunky rounded bevelled shapes,
saturated pastel palette, one small baked COLOUR map per asset (shared by the asset's pieces) holding flat colour +
a hard 2-tone ambient-occlusion step (cool shadow tone in crevices and at ground contact) + light edge highlights
(Bevel-node curvature). No photo grain, no gradients, no text (sign plates are blank; Studio adds SurfaceGui text).
Glass (snackomatic door pane, spin machine dome) carries alpha in the colour map (light cyan, white glint stripes).

Conventions: 1 Blender unit = 1 stud, Z up, origin = bottom centre on the ground. FRONT = Blender +Y, which the FBX
export (axis_forward -Z, axis_up Y) turns into Roblox -Z, i.e. the Roblox "Front" face. Roblox axes of a Blender
point (x, y, z) are (x, z, -y). Separate pieces keep their own pivot as the object origin (door: hinge, wheel: centre,
ring: ground centre, dome: sphere centre); the report gives each pivot relative to the parent's pivot in Roblox axes.

Outputs (<out> = assets/blender/out):
    feedback2_props.blend, feedback2_props_report.json
    previews/feedback2/<asset>.png (512 px), extra review shots, contact_sheet.png
    fbx/<asset>/<object>.fbx (+ _LOD1.fbx) for the body and each piece, fbx/<asset>/<asset>_Color.png (RGBA)
"""

import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import pbr_bake as PB  # noqa: E402  (scene helpers, triangulate, shade, LOD, studio, contact sheet)
import export_fbx as EX  # noqa: E402  (Roblox-friendly FBX settings)

NAME = "feedback2_props"

# --------------------------------------------------------------------------------------------- palette (sRGB hex)
PAL = {
    "cherry": "#FF6474", "pink": "#FF9EC8", "butter": "#FFD45C", "mint": "#5FDDB2", "sky": "#6EC3FF",
    "lilac": "#B394FF", "orange": "#FF9F52", "teal": "#2EC1C1", "cream": "#FFF1D6", "white": "#FFFFFF",
    "plum": "#6A4A93", "interior": "#4B3C7A", "dark": "#2F2740", "chrome": "#D5E0EA", "gold": "#FFC23A",
    "wood": "#D98E52", "wood_dark": "#A8683E", "wood_light": "#F3C58C", "cookie": "#E9B46E", "choc": "#6B3F2A",
    "stone": "#BFB4A8", "stone_warm": "#D8BE98", "stone_light": "#E6DCCD", "earth": "#5E4334",
    "root": "#8F5D3B", "leaf": "#62C95A", "leaf_dark": "#3EA65B", "leaf_light": "#A3E36E",
    "ring_white": "#FFFFFF", "ring_grey": "#BEC4DC", "glass": "#C8F2FF",
}
GLASS_ZONES = {"glass"}

def _lin(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def rb(v):
    """Blender (x, y, z) -> Roblox (x, y, z)."""
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]

def rb_size(s):
    return [round(s[0], 3), round(s[2], 3), round(s[1], 3)]

# --------------------------------------------------------------------------------------------- geometry primitives
def _bevel(bm, edges, off, segs):
    edges = [e for e in edges if e.is_valid]
    if off <= 0 or not edges:
        return
    bmesh.ops.bevel(bm, geom=edges, offset=off, offset_type="OFFSET", segments=segs, profile=0.5,
                    affect="EDGES", clamp_overlap=True)

def _sharp(bm, deg=35.0):
    lim = math.radians(deg)
    out = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            try:
                if e.calc_face_angle(0.0) > lim:
                    out.append(e)
            except ValueError:
                pass
    return out

def _fix(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def bm_box(sx, sy, sz, r=0.0, segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    r = min(r, 0.45 * min(sx, sy, sz))
    if r > 0:
        _bevel(bm, bm.edges[:], r, segs)
    return _fix(bm)

def bm_cyl(r, h, seg, r2=None, bev=0.0, bsegs=1):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    if bev > 0:
        _bevel(bm, _sharp(bm, 50.0), min(bev, 0.45 * h, 0.45 * min(r, r if r2 is None else max(r2, 1e-3))), bsegs)
    return _fix(bm)

def bm_sphere(r, u, v, scale=(1.0, 1.0, 1.0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    for vv in bm.verts:
        vv.co = Vector((vv.co.x * scale[0], vv.co.y * scale[1], vv.co.z * scale[2]))
    return _fix(bm)

def bm_arc(r_in, r_out, a0, a1, n, t, closed=False, bev=0.0, bsegs=1):
    """Annular sector in the XZ plane (angles from +X towards +Z), thickness t along Y, centred on y = 0."""
    bm = bmesh.new()
    rings = []
    count = n if closed else n + 1
    for i in range(count):
        a = a0 + (a1 - a0) * i / float(n)
        ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * ca, y, r * sa)) for r in (r_in, r_out) for y in (-t / 2.0, t / 2.0)])
    # ring verts: 0 in-back, 1 in-front, 2 out-back, 3 out-front
    segs = n
    for i in range(segs):
        a, b = rings[i], rings[(i + 1) % count]
        bm.faces.new((a[1], a[3], b[3], b[1]))   # front
        bm.faces.new((a[0], b[0], b[2], a[2]))   # back
        bm.faces.new((a[2], b[2], b[3], a[3]))   # outer
        bm.faces.new((a[0], a[1], b[1], b[0]))   # inner
    if not closed:
        for rr in (rings[0], rings[-1]):
            bm.faces.new((rr[0], rr[1], rr[3], rr[2]))
    _fix(bm)
    if bev > 0:
        _bevel(bm, _sharp(bm, 50.0), bev, bsegs)
        _fix(bm)
    return bm

def bm_fan(profile, t, bev=0.0, bsegs=1):
    """Star-shaped (from its centroid) XZ profile, thickness t along Y centred on y = 0."""
    bm = bmesh.new()
    cx = sum(p[0] for p in profile) / len(profile)
    cz = sum(p[1] for p in profile) / len(profile)
    n = len(profile)
    cb, cf = bm.verts.new((cx, -t / 2, cz)), bm.verts.new((cx, t / 2, cz))
    back = [bm.verts.new((p[0], -t / 2, p[1])) for p in profile]
    front = [bm.verts.new((p[0], t / 2, p[1])) for p in profile]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((cf, front[i], front[j]))
        bm.faces.new((cb, back[j], back[i]))
        bm.faces.new((back[i], back[j], front[j], front[i]))
    _fix(bm)
    if bev > 0:
        _bevel(bm, _sharp(bm, 50.0), bev, bsegs)
        _fix(bm)
    return bm

def _frames(pts):
    frames = []
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        t = (Vector(b) - Vector(a)).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        n = t.cross(ref).normalized()
        frames.append((Vector(p), n, t.cross(n).normalized()))
    return frames

def bm_tube(pts, radii, sides=6, closed=False):
    bm = bmesh.new()
    if closed:
        ext = [pts[-1]] + list(pts) + [pts[0]]
        frames = _frames(ext)[1:-1]
    else:
        frames = _frames(pts)
    rings = []
    for (p, n, b), r in zip(frames, radii):
        rings.append([bm.verts.new(p + (n * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides)) * r)
                      for k in range(sides)])
    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        a, c = rings[i], rings[(i + 1) % len(rings)]
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], c[(k + 1) % sides], c[k]))
    if not closed:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    return _fix(bm)

def bm_torus(R, r, seg, sides):
    pts = [(R * math.cos(2 * math.pi * i / seg), R * math.sin(2 * math.pi * i / seg), 0.0) for i in range(seg)]
    return bm_tube(pts, [r] * seg, sides, closed=True)

def rot(rx=0.0, ry=0.0, rz=0.0):
    return (Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Rotation(math.radians(ry), 4, "Y")
            @ Matrix.Rotation(math.radians(rx), 4, "X"))

AX_Y = rot(rx=90)      # primitive Z axis -> Blender -Y/+Y (cylinder facing the front)
AX_X = rot(ry=90)      # primitive Z axis -> X

# --------------------------------------------------------------------------------------------- mesh soup
class Soup:

    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, bm, mat, M=None, matfn=None):
        base = len(self.v)
        bm.verts.index_update()
        for vert in bm.verts:
            co = (M @ vert.co) if M is not None else vert.co
            self.v.append((co.x, co.y, co.z))
        for face in bm.faces:
            self.f.append([base + vv.index for vv in face.verts])
            self.m.append(matfn(face) if matfn else mat)
        bm.free()
    # convenience builders (absolute coordinates)
    def box(self, mat, x0, x1, y0, y1, z0, z1, r=0.1, segs=2, matfn=None):
        self.add(bm_box(x1 - x0, y1 - y0, z1 - z0, r, segs), mat,
                 Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), matfn)

    def obox(self, mat, c, size, R, r=0.1, segs=2):
        self.add(bm_box(size[0], size[1], size[2], r, segs), mat, Matrix.Translation(c) @ R)

    def cyl(self, mat, c, r, h, seg=12, R=None, r2=None, bev=0.0, bsegs=1, matfn=None):
        M = Matrix.Translation(c) @ (R if R is not None else Matrix())
        self.add(bm_cyl(r, h, seg, r2, bev, bsegs), mat, M, matfn)

    def sphere(self, mat, c, r, u=8, v=6, scale=(1, 1, 1), R=None, matfn=None):
        M = Matrix.Translation(c) @ (R if R is not None else Matrix())
        self.add(bm_sphere(r, u, v, scale), mat, M, matfn)

    def arc(self, mat, c, r_in, r_out, a0, a1, n, t, R=None, closed=False, bev=0.0, bsegs=1, matfn=None):
        M = Matrix.Translation(c) @ (R if R is not None else Matrix())
        self.add(bm_arc(r_in, r_out, math.radians(a0), math.radians(a1), n, t, closed, bev, bsegs), mat, M, matfn)

    def fan(self, mat, c, profile, t, R=None, bev=0.0, bsegs=1):
        M = Matrix.Translation(c) @ (R if R is not None else Matrix())
        self.add(bm_fan(profile, t, bev, bsegs), mat, M)

    def tube(self, mat, pts, radii, sides=6):
        self.add(bm_tube(pts, radii, sides), mat)

    def rod(self, mat, p0, p1, r, sides=6):
        self.add(bm_tube([p0, p1], [r, r], sides), mat)

def _zfn(test, a, b):
    """Material by face centre (primitive-local coordinates)."""
    return lambda f: a if test(f.calc_center_median()) else b

# =============================================================================================== ASSET 1
# heist_snackomatic: 6 W x 9 H x 4 D. Glass door on the viewer's LEFT (+X), coin/crank column on the viewer's RIGHT (-X).
DOOR_HINGE = (2.68, 2.0, 4.5)

def build_snackomatic():
    body, door = Soup(), Soup()
    b = body
    # feet + base band
    for x in (-2.45, 2.45):
        for y in (-1.45, 1.4):
            b.cyl("plum", (x, y, 0.16), 0.32, 0.32, seg=8)
    # back block (cabinet) and the front frame blocks around the glass cavity
    b.box("cherry", -2.9, 2.9, -1.9, 1.05, 0.3, 7.8, r=0.3, segs=2)
    b.box("cherry", -2.9, -0.5, 0.8, 1.7, 0.3, 7.75, r=0.25, segs=2)      # coin column
    b.box("cherry", 2.45, 2.9, 0.8, 1.7, 0.3, 7.75, r=0.18, segs=1)       # outer jamb (hinge side)
    b.box("cherry", -0.6, 2.9, 0.8, 1.7, 0.3, 1.55, r=0.2, segs=1)        # sill under the door
    b.box("cherry", -0.6, 2.9, 0.8, 1.7, 7.45, 7.75, r=0.0)       # header
    b.box("cream", -3.0, 3.0, -2.0, 1.78, 0.5, 0.82, r=0.12, segs=1)      # cream band
    # rounded top: half-ellipse prism along Y, bottom buried in the cabinet
    prof = [(2.9 * math.cos(math.pi * i / 16), 7.55 + 1.45 * math.sin(math.pi * i / 16)) for i in range(17)]
    b.add(_prism(prof, -1.9, 1.78, bev=0.18, bsegs=2), "cherry")
    # blank name plate on the dome front (Studio adds the "Snack-o-Matic" text)
    b.box("pink", -2.0, 2.0, 1.72, 1.84, 7.72, 8.56, r=0.14, segs=2)
    b.box("cream", -1.88, 1.88, 1.8, 1.92, 7.82, 8.46, r=0.12, segs=2)
    # interior back panel + shelves + snacks
    b.box("interior", -0.55, 2.5, 0.95, 1.12, 1.5, 7.5, r=0.0)
    items = [[("can", "sky"), ("bag", "pink"), ("can", "mint")],
             [("bag", "butter"), ("bag", "lilac"), ("bag", "orange")],
             [("can", "cherry"), ("box", "mint"), ("can", "butter")],
             [("bag", "sky"), ("bag", "pink"), ("bag", "teal")]]
    for row, top in enumerate((1.65, 3.05, 4.45, 5.85)):
        if row:
            b.box("cream", -0.55, 2.5, 1.12, 1.62, top - 0.1, top, r=0.0)
        b.box("mint", -0.55, 2.5, 1.56, 1.66, top - 0.16, top + 0.04, r=0.0)    # shelf lip
        for (kind, col), x in zip(items[row], (0.2, 0.98, 1.76)):
            if kind == "bag":
                b.sphere(col, (x, 1.37, top + 0.47), 1.0, u=8, v=5, scale=(0.36, 0.17, 0.46),
                         matfn=_zfn(lambda c: abs(c.z) < 0.14, "white", col))
                b.box(col, x - 0.29, x + 0.29, 1.32, 1.42, top + 0.84, top + 0.96, r=0.0)
            elif kind == "can":
                b.cyl(col, (x, 1.37, top + 0.37), 0.27, 0.74, seg=8, bev=0.05,
                      matfn=_zfn(lambda c: abs(c.z) > 0.3, "chrome", col))
            else:
                b.box(col, x - 0.32, x + 0.32, 1.22, 1.52, top, top + 0.9, r=0.07, segs=1)
                b.box("white", x - 0.2, x + 0.2, 1.5, 1.54, top + 0.3, top + 0.6, r=0.0)
    # coin / crank panel on the right column
    b.box("butter", -2.6, -0.8, 1.64, 1.82, 4.05, 7.25, r=0.14, segs=1)
    b.box("sky", -2.4, -1.0, 1.78, 1.88, 6.5, 7.02, r=0.07, segs=1)                    # blank display
    b.box("chrome", -1.55, -1.0, 1.78, 1.9, 5.55, 6.2, r=0.08, segs=1)                 # coin plate
    b.box("dark", -1.33, -1.22, 1.86, 1.93, 5.7, 6.06, r=0.0)                 # coin slot
    for (x, z), col in zip(((-2.25, 5.75), (-1.85, 5.75), (-2.25, 6.15), (-1.85, 6.15)),
                           ("cherry", "mint", "sky", "lilac")):
        b.sphere(col, (x, 1.8, z), 0.15, u=6, v=4, scale=(1, 0.6, 1))
    b.cyl("chrome", (-1.7, 1.86, 4.75), 0.5, 0.2, seg=14, R=AX_Y, bev=0.06)          # crank hub
    b.box("chrome", -2.45, -1.7, 1.9, 2.04, 4.67, 4.83, r=0.0)                # crank arm
    b.cyl("chrome", (-2.42, 2.05, 4.75), 0.07, 0.16, seg=8, R=AX_Y)                    # knob peg
    b.sphere("cherry", (-2.42, 2.2, 4.75), 0.19, u=8, v=6)                            # crank knob
    # emblem (blank badge) and dispenser flap
    b.cyl("pink", (-1.7, 1.76, 3.25), 0.72, 0.14, seg=16, R=AX_Y, bev=0.05)
    b.cyl("cream", (-1.7, 1.83, 3.25), 0.58, 0.1, seg=16, R=AX_Y)
    b.box("chrome", -2.5, -0.9, 1.64, 1.8, 0.95, 2.4, r=0.1, segs=1)
    b.box("dark", -2.3, -1.1, 1.76, 1.84, 1.12, 2.2, r=0.0)
    b.box("sky", -2.27, -1.13, 1.8, 1.9, 1.55, 2.17, r=0.04, segs=1)                   # flap (upper half)
    b.box("chrome", -1.9, -1.5, 1.88, 1.98, 1.5, 1.6, r=0.0)                  # flap lip
    # body-side hinge knuckles + leaves (coaxial with the door knuckles)
    hx, hy, _ = DOOR_HINGE
    for z0, z1 in ((2.47, 2.77), (6.67, 6.97)):
        b.cyl("chrome", (hx, hy, (z0 + z1) / 2), 0.11, z1 - z0, seg=8)
        b.box("chrome", 2.7, 2.86, 1.6, 1.98, z0 + 0.03, z1 - 0.03, r=0.0)
    # ---- door (its own mesh, pivot on the hinge)
    d = door
    d.add(_frame(-0.45, 2.65, 1.6, 7.4, 0.3, 1.72, 2.0, bev=0.07, segs=1), "cherry")
    d.box("glass", -0.2, 2.4, 1.83, 1.88, 1.85, 7.15, r=0.0)
    d.box("chrome", -0.4, -0.2, 1.98, 2.2, 3.9, 5.3, r=0.07, segs=1)                   # handle bar
    for z0, z1 in ((2.15, 2.45), (6.35, 6.65)):
        d.cyl("chrome", (hx, hy, (z0 + z1) / 2), 0.11, z1 - z0, seg=8)
    plate = dict(center=(0.0, 1.92, 8.14), size=(3.76, 0.64), normal="front")
    return [("heist_snackomatic", body, (0, 0, 0)), ("heist_snackomatic_door", door, DOOR_HINGE)], \
        {"sign_plate": plate,
         "glass": {"heist_snackomatic_door": dict(dir=(1.0, 0.0, 0.8), c=(-1.9, -1.45), w=(0.16, 0.06), front=None)}}

def _prism(prof, y0, y1, bev=0.0, bsegs=1):
    """Closed prism of a convex XZ polygon, extruded y0..y1, cap rims bevelled."""
    bm = bmesh.new()
    back = [bm.verts.new((x, y0, z)) for x, z in prof]
    front = [bm.verts.new((x, y1, z)) for x, z in prof]
    n = len(prof)
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((back[i], back[j], front[j], front[i]))
    _fix(bm)
    if bev > 0:
        _bevel(bm, _sharp(bm, 50.0), bev, bsegs)
        _fix(bm)
    return bm

def _frame(x0, x1, z0, z1, w, y0, y1, bev=0.06, segs=2):
    """Rectangular picture frame (outer x0..x1 / z0..z1, bar width w) as one closed mesh, depth y0..y1."""
    bm = bmesh.new()
    o = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    i = [(x0 + w, z0 + w), (x1 - w, z0 + w), (x1 - w, z1 - w), (x0 + w, z1 - w)]
    vb = {}
    for tag, pts in (("o", o), ("i", i)):
        for k, (x, z) in enumerate(pts):
            vb[(tag, k, 0)] = bm.verts.new((x, y0, z))
            vb[(tag, k, 1)] = bm.verts.new((x, y1, z))
    for k in range(4):
        j = (k + 1) % 4
        bm.faces.new((vb["o", k, 1], vb["o", j, 1], vb["i", j, 1], vb["i", k, 1]))   # front
        bm.faces.new((vb["o", k, 0], vb["i", k, 0], vb["i", j, 0], vb["o", j, 0]))   # back
        bm.faces.new((vb["o", k, 0], vb["o", j, 0], vb["o", j, 1], vb["o", k, 1]))   # outer
        bm.faces.new((vb["i", k, 0], vb["i", k, 1], vb["i", j, 1], vb["i", j, 0]))   # inner
    _fix(bm)
    _bevel(bm, bm.edges[:], bev, segs)
    return _fix(bm)

# =============================================================================================== ASSET 2
# sell_stand: 7 W x 8 H x 5 D market stall. Customer side = front (+Y).
AW_BACK, AW_FRONT = (-2.45, 7.45), (2.6, 6.45)        # awning centre line (y, z)

def _aw_z(y):
    return AW_BACK[1] + (y - AW_BACK[0]) * (AW_FRONT[1] - AW_BACK[1]) / (AW_FRONT[0] - AW_BACK[0])

def build_sell_stand():
    s = Soup()
    # counter
    s.box("wood_dark", -3.3, 3.3, 0.4, 2.5, 0.0, 0.26, r=0.08, segs=1)                     # kick base
    s.box("wood_dark", -3.2, 3.2, 0.5, 2.3, 0.2, 3.16, r=0.12, segs=2)                     # carcass
    for i in range(6):
        x0 = -3.18 + i * 1.06
        s.box("wood" if i % 2 == 0 else "wood_light", x0, x0 + 1.04, 2.22, 2.42, 0.3, 3.12, r=0.07, segs=1)
    s.box("wood_light", -3.45, 3.45, 0.3, 2.65, 3.1, 3.46, r=0.13, segs=2)                 # counter top
    # posts, beams, back rail
    for x in (-3.15, 3.15):
        s.box("wood", x - 0.16, x + 0.16, 2.2, 2.5, 3.44, _aw_z(2.35) - 0.05, r=0.07, segs=1)
        s.box("wood", x - 0.17, x + 0.17, -2.37, -2.03, 0.0, _aw_z(-2.2) - 0.05, r=0.07, segs=1)
        s.box("wood_dark", x - 0.24, x + 0.24, -2.44, -1.96, 0.0, 0.22, r=0.06, segs=1)   # post foot
        L = math.hypot(4.6, _aw_z(-2.2) - _aw_z(2.4))
        ang = math.degrees(math.atan2(_aw_z(2.4) - _aw_z(-2.2), 4.6))
        s.obox("wood_dark", (x, 0.1, _aw_z(0.1) - 0.2), (0.24, L, 0.24), rot(rx=ang), r=0.05, segs=1)
    s.box("wood_dark", -3.0, 3.0, -2.33, -2.07, 3.0, 3.3, r=0.0)
    # striped awning (7 strips) + scalloped valance
    L = math.hypot(AW_FRONT[0] - AW_BACK[0], AW_FRONT[1] - AW_BACK[1])
    ang = math.degrees(math.atan2(AW_FRONT[1] - AW_BACK[1], AW_FRONT[0] - AW_BACK[0]))
    yc = (AW_BACK[0] + AW_FRONT[0]) / 2
    w = 7.2 / 7
    for i in range(7):
        x = -3.6 + w * (i + 0.5)
        col = "pink" if i % 2 == 0 else "cream"
        s.obox(col, (x, yc, _aw_z(yc)), (w + 0.01, L, 0.14), rot(rx=ang), r=0.045, segs=1)
        semi = [(x + (w / 2 - 0.01) * math.cos(math.pi + math.pi * k / 6), 6.5 + (w / 2 - 0.01) * math.sin(math.pi + math.pi * k / 6))
                for k in range(7)]
        s.fan(col, (0, 2.56, 0), semi, 0.12)
    # blank hanging sign plate (4 x 1.2) on the awning front
    s.box("wood_dark", -2.12, 2.12, 2.58, 2.78, 6.43, 7.87, r=0.12, segs=2)
    s.box("cream", -2.0, 2.0, 2.74, 2.88, 6.55, 7.75, r=0.13, segs=2)
    for x in (-1.6, 1.6):
        s.cyl("gold", (x, 2.9, 7.6), 0.06, 0.1, seg=8, R=AX_Y)                                 # nail heads
    # cartoon balance scale (left of the counter) with a cookie and gumdrops
    cx, cy = -1.7, 1.45
    s.box("gold", cx - 0.55, cx + 0.55, cy - 0.4, cy + 0.4, 3.45, 3.68, r=0.09, segs=2)
    s.cyl("gold", (cx, cy, 4.33), 0.09, 1.3, seg=8)
    s.box("gold", cx - 0.82, cx + 0.82, cy - 0.07, cy + 0.07, 4.94, 5.08, r=0.04, segs=1)
    s.sphere("cherry", (cx, cy, 5.12), 0.15, u=10, v=6)
    for side, px in ((-1, cx - 0.76), (1, cx + 0.76)):
        s.cyl("chrome", (px, cy, 4.33), 0.42, 0.12, seg=12, r2=0.32, R=rot(rx=180), bev=0.03)  # pan (wide top)
        for dx in (-0.36, 0.36):
            s.rod("chrome", (px, cy, 4.96), (px + dx, cy, 4.39), 0.025, 4)
    lp, rp = cx - 0.76, cx + 0.76
    s.cyl("cookie", (lp, cy, 4.44), 0.27, 0.1, seg=12, bev=0.03)
    for dx, dy in ((-0.1, 0.05), (0.09, -0.08), (0.06, 0.12)):
        s.sphere("choc", (lp + dx, cy + dy, 4.49), 0.05, u=5, v=3)
    for (dx, dy), col in zip(((-0.12, 0.02), (0.13, 0.06), (0.0, -0.12)), ("mint", "pink", "butter")):
        s.cyl(col, (rp + dx, cy + dy, 4.47), 0.11, 0.16, seg=6, r2=0.06)
    # snack crate (right): buns + a frosted donut
    x0, x1, y0, y1 = 1.0, 2.4, 1.0, 2.0
    s.box("wood_dark", x0, x1, y0, y1, 3.45, 3.56, r=0.0)
    for bx in ((x0, x0 + 0.1, y0, y1), (x1 - 0.1, x1, y0, y1), (x0, x1, y0, y0 + 0.1), (x0, x1, y1 - 0.1, y1)):
        s.box("wood_light", bx[0], bx[1], bx[2], bx[3], 3.45, 4.02, r=0.0)
    for (bx, by) in ((1.38, 1.3), (1.98, 1.3), (1.4, 1.72), (2.0, 1.72)):
        s.sphere("cookie", (bx, by, 3.92), 1.0, u=7, v=4, scale=(0.3, 0.27, 0.22))
    s.add(bm_torus(0.25, 0.12, 12, 6), "pink", Matrix.Translation((1.7, 1.5, 4.22)) @ rot(rx=12),
          matfn=_zfn(lambda c: c.z > 0.0, "pink", "cookie"))
    plate = dict(center=(0.0, 2.88, 7.15), size=(4.0, 1.2), normal="front")
    return [("sell_stand", s, (0, 0, 0))], {"sign_plate": plate, "glass": {}}

# =============================================================================================== ASSET 3
# exit_gate: 10 W x 9 H x 3 D burrow arch + exit_gate_ring (10 across, 0.2 tall).
ARC_Z = 4.0

def build_exit_gate():
    g, ring = Soup(), Soup()
    rng = random.Random(7)
    # legs: two stacked rounded stones per side + a dark earthy tunnel lining
    for sgn in (-1, 1):
        g.box("stone", *sorted((sgn * 2.95, sgn * 5.0)), -1.5, 1.5, 0.0, 2.15, r=0.38, segs=2)
        g.box("stone_warm", *sorted((sgn * 3.05, sgn * 4.9)), -1.42, 1.42, 2.05, 4.2, r=0.38, segs=2)
        g.box("earth", *sorted((sgn * 2.8, sgn * 3.1)), -1.25, 1.25, 0.0, 4.1, r=0.05, segs=1)
    g.arc("earth", (0, 0, ARC_Z), 2.8, 3.1, 0, 180, 14, 2.5)
    # voussoirs (7 stones, keystone tallest)
    n = 7
    for i in range(n):
        a0 = 180.0 * i / n + 1.2
        a1 = 180.0 * (i + 1) / n - 1.2
        key = i == n // 2
        r_out = 5.0 if key else 4.8 + 0.08 * (i % 2)
        r_in = 2.95 if key else 3.0
        col = "stone_light" if key else ("stone" if i % 2 == 0 else "stone_warm")
        g.arc(col, (0, 0, ARC_Z), r_in, r_out, a0, a1, 3, 3.0 if key else 2.88, bev=0.3, bsegs=1)
    # roots crawling over the front and the top
    def apt(a, r, y):
        return (r * math.cos(math.radians(a)), y, ARC_Z + r * math.sin(math.radians(a)))
    roots = [
        [apt(128, 4.1, 1.47), apt(138, 4.2, 1.49), apt(150, 4.05, 1.47), apt(170, 4.15, 1.48), (-4.2, 1.53, 3.4), (-4.0, 1.47, 2.3)],
        [apt(50, 4.2, 1.47), apt(42, 4.05, 1.49), apt(28, 4.2, 1.47), apt(12, 4.0, 1.49), (4.15, 1.49, 3.1)],
        [apt(100, 4.92, -1.45), apt(100, 4.99, -0.6), apt(99, 4.99, 0.4), apt(98, 4.96, 1.3)],
        [apt(80, 4.8, -1.3), apt(79, 4.85, -0.2), apt(78, 4.82, 0.9), apt(77, 4.78, 1.3)],
    ]
    rad = [[0.16, 0.15, 0.13, 0.11, 0.09, 0.06], [0.15, 0.13, 0.11, 0.09, 0.06],
           [0.14, 0.16, 0.15, 0.12], [0.11, 0.12, 0.11, 0.09]]
    for pts, rr in zip(roots, rad):
        g.tube("root", pts, rr, 6)
    # leaf clusters on the crown and both shoulders
    def leaf(a, r, y, size):
        c = Vector(apt(a, r, y))
        nrm = Vector((math.cos(math.radians(a)), 0.0, math.sin(math.radians(a))))
        q = nrm.to_track_quat("Z", "Y")
        R = q.to_matrix().to_4x4() @ rot(rz=rng.uniform(0, 360), rx=rng.uniform(-25, 25))
        col = rng.choice(("leaf", "leaf", "leaf_dark", "leaf_light"))
        g.sphere(col, tuple(c), 1.0, u=6, v=3, scale=(size, size * 0.5, 0.07), R=R)
    for _ in range(15):
        leaf(rng.uniform(62, 118), rng.uniform(4.98, 5.08), rng.uniform(-1.3, 0.8), rng.uniform(0.4, 0.55))
    for _ in range(7):
        leaf(rng.uniform(150, 168), rng.uniform(4.82, 4.92), rng.uniform(-1.1, 1.2), rng.uniform(0.35, 0.5))
    for _ in range(5):
        leaf(rng.uniform(16, 32), rng.uniform(4.82, 4.92), rng.uniform(-1.0, 1.1), rng.uniform(0.35, 0.48))
    # blank sign plate on top (5 x 1.2) + pegs
    g.box("wood_dark", -2.62, 2.62, 1.38, 1.6, 7.48, 8.92, r=0.14, segs=2)
    g.box("wood_light", -2.5, 2.5, 1.55, 1.72, 7.6, 8.8, r=0.14, segs=2)
    for x in (-2.15, 2.15):
        g.cyl("wood_dark", (x, 1.76, 8.55), 0.08, 0.14, seg=6, R=AX_Y)
    # grass tufts + a spotted mushroom
    for bx, by in ((3.3, 1.62), (-3.3, -1.62), (3.3, -1.62)):      # inside the ring hole, clear of the ring mesh
        for k, (dx, h, tilt) in enumerate(((-0.12, 0.55, -14), (0.0, 0.75, 4), (0.13, 0.5, 16))):
            g.cyl("leaf_dark" if k == 1 else "leaf", (bx + dx, by, h / 2 + 0.035), 0.11, h, seg=5, r2=0.0,
                  R=rot(ry=tilt))
    g.cyl("cream", (-3.42, 1.72, 0.17), 0.1, 0.34, seg=8)
    g.sphere("cherry", (-3.42, 1.72, 0.4), 0.27, u=10, v=6, scale=(1, 1, 0.62),
             matfn=lambda f: "white" if (f.index % 5 == 0 and f.calc_center_median().z > 0.05) else "cherry")
    # ---- ground ring (own mesh, pivot = ground centre = the arch pivot)
    ring.arc("ring_white", (0, 0, 0.1), 4.0, 5.0, 0, 360, 48, 0.2, R=rot(rx=90), closed=True,
             matfn=lambda f: "ring_grey" if int((math.degrees(math.atan2(f.calc_center_median().z, f.calc_center_median().x)) + 360.0) / 15.0) % 2 else "ring_white")
    plate = dict(center=(0.0, 1.72, 8.2), size=(5.0, 1.2), normal="front")
    return [("exit_gate", g, (0, 0, 0)), ("exit_gate_ring", ring, (0, 0, 0))], {"sign_plate": plate, "glass": {}}

# =============================================================================================== ASSET 4
# spin_machine: 6 W x 8 H x 5 D gumball / prize-wheel machine. Lever on the viewer's RIGHT (-X).
WHEEL_C = (0.0, 2.02, 3.05)
WHEEL_R = 1.45
DOME_C = (0.0, 0.0, 6.0)
DOME_R = 1.95

def build_spin_machine():
    body, wheel, dome = Soup(), Soup(), Soup()
    b = body
    b.box("plum", -2.6, 2.6, -2.2, 2.2, 0.0, 0.42, r=0.15, segs=2)
    b.box("cherry", -2.3, 2.3, -1.9, 1.9, 0.38, 4.95, r=0.45, segs=3)
    b.cyl("butter", (0, 0, 5.1), 1.9, 0.36, seg=24, bev=0.1, bsegs=1)                 # collar
    b.cyl("cherry", (0, 0, 7.86), 0.55, 0.3, seg=14, bev=0.08, bsegs=1)               # top cap
    # capsules: two-tone balls packed on the collar floor inside the dome
    rng = random.Random(11)
    cr, gap = 0.36, 0.78
    cols = ("cherry", "mint", "butter", "sky", "lilac", "orange", "pink", "teal")
    layers = [(5.28 + cr, 0.0, 1.0), (5.28 + cr + 0.6, 0.39, 1.0), (5.28 + cr + 1.2, 0.0, 0.4)]
    for li, (z, off, keep) in enumerate(layers):
        lim = math.sqrt(max((DOME_R - cr - 0.04) ** 2 - (z - DOME_C[2]) ** 2, 0.0))
        for iy in range(-4, 5):
            for ix in range(-4, 5):
                x = (ix + (0.5 if iy % 2 else 0.0)) * gap + off
                y = iy * gap * 0.866 + off * 0.5
                if math.hypot(x, y) > lim or rng.random() > keep:
                    continue
                col = cols[rng.randrange(len(cols))]
                R = rot(rx=rng.uniform(-35, 35), ry=rng.uniform(-35, 35))
                b.sphere(col, (x, y, z), cr, u=7, v=4, R=R, matfn=_zfn(lambda c: c.z > 0.0, col, "white"))
    # wheel rim, axle, pointer
    wx, wy, wz = WHEEL_C
    b.add(bm_torus(WHEEL_R + 0.17, 0.1, 28, 5), "gold", Matrix.Translation((wx, 1.98, wz)) @ AX_Y)
    b.cyl("chrome", (wx, 1.83, wz), 0.14, 0.14, seg=10, R=AX_Y)
    b.box("cherry", -0.22, 0.22, 1.72, 2.32, 4.66, 4.92, r=0.06, segs=1)
    b.fan("cherry", (0, 2.32, 0), [(-0.2, 4.86), (0.0, 4.42), (0.2, 4.86)], 0.12, bev=0.03)
    # capsule chute (front, below the wheel)
    b.box("butter", -0.85, 0.85, 1.7, 2.65, 0.4, 1.22, r=0.2, segs=2)
    b.box("dark", -0.6, 0.6, 2.55, 2.68, 0.55, 1.06, r=0.08, segs=1)
    b.box("sky", -0.58, 0.58, 2.62, 2.74, 0.8, 1.06, r=0.04, segs=1)
    # lever on the right (-X)
    b.box("chrome", -2.55, -2.2, -0.45, 0.45, 2.6, 3.6, r=0.1, segs=2)
    b.cyl("cherry", (-2.68, 0, 3.1), 0.32, 0.3, seg=14, R=AX_X, bev=0.06)
    b.rod("chrome", (-2.78, 0, 3.1), (-2.93, 0, 5.28), 0.12, 8)
    b.sphere("cherry", (-2.95, 0, 5.5), 0.33, u=10, v=7)
    # star badges on the left side (+X) and back
    star = [(0.9 * math.cos(math.radians(90 + 36 * k)) * (1.0 if k % 2 == 0 else 0.45),
             0.9 * math.sin(math.radians(90 + 36 * k)) * (1.0 if k % 2 == 0 else 0.45)) for k in range(10)]
    b.fan("butter", (2.33, 0, 2.7), star, 0.12, R=rot(rz=90), bev=0.03)
    b.fan("butter", (0, -1.93, 2.7), star, 0.12, bev=0.03)
    # ---- prize wheel (own mesh, pivot = wheel centre). 8 coloured wedges, white dividers, hub and pegs.
    wcols = ("cherry", "butter", "mint", "sky", "lilac", "orange", "pink", "teal")
    for k in range(8):
        wheel.arc(wcols[k], (wx, wy, wz), 0.25, WHEEL_R, 45 * k, 45 * (k + 1), 3, 0.2)
    for k in range(8):
        a = math.radians(45 * k)
        c = (wx + 0.82 * math.cos(a), wy + 0.115, wz + 0.82 * math.sin(a))
        wheel.obox("white", c, (1.26, 0.04, 0.07), rot(ry=-45 * k), r=0.0)
        wheel.sphere("white", (wx + 1.33 * math.cos(a), wy + 0.12, wz + 1.33 * math.sin(a)), 0.075, u=5, v=3)
    wheel.cyl("cream", (wx, wy + 0.15, wz), 0.32, 0.14, seg=12, R=AX_Y, bev=0.05)
    wheel.cyl("gold", (wx, wy + 0.23, wz), 0.13, 0.06, seg=10, R=AX_Y, bev=0.02)
    # ---- glass dome (own mesh so it can use AlphaMode Transparency without sorting the capsules)
    dome.sphere("glass", DOME_C, DOME_R, u=18, v=11)
    return [("spin_machine", body, (0, 0, 0)), ("spin_machine_wheel", wheel, WHEEL_C),
            ("spin_machine_dome", dome, DOME_C)], \
        {"sign_plate": None,
         "glass": {"spin_machine_dome": dict(dir=(0.7, 0.0, 0.7), c=(0.55, 0.95), w=(0.13, 0.05), front=0.0)}}

# =============================================================================================== asset table
ASSETS = [
    # name, builder, budget (all LOD0 pieces together), target size W x H x D (studs, Roblox X/Y/Z)
    ("heist_snackomatic", build_snackomatic, 3000, (6, 9, 4)),
    ("sell_stand", build_sell_stand, 3000, (7, 8, 5)),
    ("exit_gate", build_exit_gate, 3000, (10, 9, 3)),
    ("spin_machine", build_spin_machine, 4000, (6, 8, 5)),
]

SHADE_ANGLE = {"spin_machine": 60.0}     # low-poly capsules read smooth; its flat parts are all bevelled
PIECE_ROLE = {"heist_snackomatic_door": "hinge (door left edge, vertical axis = Roblox +Y)",
              "exit_gate_ring": "ground centre (same as the arch pivot)",
              "spin_machine_wheel": "wheel centre (spin axis = Roblox Z, through the face)",
              "spin_machine_dome": "dome sphere centre (extra piece: glass, see notes)"}

# =============================================================================================== materials (bake)
def _sock_rgba(node, outputs=False):
    socks = node.outputs if outputs else node.inputs
    return [s for s in socks if s.type == "RGBA"]

def _mix(nt, fac, a, b):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.clamp_factor = True
    fac_in = m.inputs[0]
    if isinstance(fac, (int, float)):
        fac_in.default_value = fac
    else:
        nt.links.new(fac, fac_in)
    ia, ib = _sock_rgba(m)[:2]
    for sock, val in ((ia, a), (ib, b)):
        if isinstance(val, tuple):
            sock.default_value = val + (1.0,) if len(val) == 3 else val
        else:
            nt.links.new(val, sock)
    return _sock_rgba(m, True)[0]

def _maprange(nt, val, f0, f1, t0=0.0, t1=1.0):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.clamp = True
    nt.links.new(val, n.inputs["Value"])
    n.inputs["From Min"].default_value = f0
    n.inputs["From Max"].default_value = f1
    n.inputs["To Min"].default_value = t0
    n.inputs["To Max"].default_value = t1
    return n.outputs["Result"]

def _math(nt, op, a, b=0.0):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]

def _new_mat(name):
    old = bpy.data.materials.get(name)
    if old is not None:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return mat, nt

GLASS_DROP = 500.0          # glass verts are moved down this far during the bake so they never occlude

def zone_material(zone, glass=None):
    """Cartoon bake material: emission = toon colour (COL) or alpha (ALPHA). Routed by _route()."""
    mat, nt = _new_mat("F2_" + zone + ("_" + glass["key"] if glass else ""))
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.name = "F2_OUT"
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.name = "F2_EMIT"
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    base = _lin(PAL[zone])
    if glass is None:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.name = "F2_AO"
        ao.samples = 16
        ao.only_local = False
        ao.inputs["Distance"].default_value = 0.45
        lit = _maprange(nt, ao.outputs["AO"], 0.5, 0.6)                       # hard 2-tone step
        shadow = tuple(c * k for c, k in zip(base, (0.66, 0.64, 0.8)))
        col = _mix(nt, lit, shadow, base)
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.name = "F2_BEVEL"
        bev.samples = 8
        bev.inputs["Radius"].default_value = 0.07
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        nt.links.new(bev.outputs["Normal"], dot.inputs[0])
        nt.links.new(geo.outputs["Normal"], dot.inputs[1])
        edge = _maprange(nt, dot.outputs["Value"], 0.985, 0.93, 0.0, 0.5)    # light edge highlight
        light = tuple(c + (1.0 - c) * 0.6 for c in base)
        col = _mix(nt, edge, col, light)
        alpha = 1.0
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        off = nt.nodes.new("ShaderNodeVectorMath")
        off.operation = "ADD"
        nt.links.new(tc.outputs["Object"], off.inputs[0])
        off.inputs[1].default_value = (0.0, 0.0, GLASS_DROP)
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        nt.links.new(off.outputs[0], dot.inputs[0])
        dot.inputs[1].default_value = glass["dir"]
        v = dot.outputs["Value"]
        bands = []
        for c, w in zip(glass["c"], glass["w"]):
            d = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", v, c))
            bands.append(_maprange(nt, d, w, w - 0.015, 0.0, 1.0))
        glint = _math(nt, "MAXIMUM", bands[0], bands[1])
        if glass.get("front") is not None:
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(off.outputs[0], sep.inputs[0])
            glint = _math(nt, "MULTIPLY", glint, _maprange(nt, sep.outputs["Y"], glass["front"], glass["front"] + 0.3))
        col = _mix(nt, glint, base, (1.0, 1.0, 1.0))
        alpha = _maprange(nt, glint, 0.0, 1.0, 0.16, 0.85)
    rgb = nt.nodes.new("ShaderNodeRGB")       # holds the routed source sockets by name
    rgb.name = "F2_HOLD"
    mat["f2_col"] = 1
    mat["f2_alpha_const"] = float(alpha) if isinstance(alpha, float) else -1.0
    # keep sockets reachable: a Mix node whose output is col, and a value node chain for alpha
    hold_c = nt.nodes.new("ShaderNodeMix")
    hold_c.name = "F2_COL"
    hold_c.data_type = "RGBA"
    hold_c.inputs[0].default_value = 1.0
    nt.links.new(col, _sock_rgba(hold_c)[1])
    hold_a = nt.nodes.new("ShaderNodeMath")
    hold_a.name = "F2_ALPHA"
    hold_a.operation = "ADD"
    if isinstance(alpha, float):
        hold_a.inputs[0].default_value = alpha
    else:
        nt.links.new(alpha, hold_a.inputs[0])
    hold_a.inputs[1].default_value = 0.0
    return mat

def _route(mat, which):
    nt = mat.node_tree
    emit = nt.nodes["F2_EMIT"]
    for l in list(emit.inputs["Color"].links):
        nt.links.remove(l)
    if which == "col":
        nt.links.new(_sock_rgba(nt.nodes["F2_COL"], True)[0], emit.inputs["Color"])
    else:
        nt.links.new(nt.nodes["F2_ALPHA"].outputs[0], emit.inputs["Color"])

def _bake_image_node(mat, img):
    nt = mat.node_tree
    node = nt.nodes.get("F2_BAKE")
    if node is None:
        node = nt.nodes.new("ShaderNodeTexImage")
        node.name = "F2_BAKE"
    node.image = img
    for n in nt.nodes:
        n.select = False
    node.select = True
    nt.nodes.active = node

def final_material(asset, img_path, has_alpha):
    mat, nt = _new_mat(asset + "_Toon")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    img = bpy.data.images.load(img_path, check_existing=True)
    img.name = os.path.splitext(os.path.basename(img_path))[0]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.6
    for key in ("Specular IOR Level", "Specular"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = 0.25
            break
    if has_alpha:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"), ("use_backface_culling", True)):
            try:
                setattr(mat, attr, val)
            except (AttributeError, TypeError):
                pass
    return mat

# =============================================================================================== object build + checks
def soup_to_object(name, soup, pivot, coll, mats):
    px, py, pz = pivot
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - px, y - py, z - pz) for x, y, z in soup.v], [], soup.f)
    zones = []
    for z in soup.m:
        if z not in zones:
            zones.append(z)
    me.polygons.foreach_set("material_index", [zones.index(z) for z in soup.m])
    me.validate(clean_customdata=False)
    me.update()
    for z in zones:
        me.materials.append(mats[z])
    obj = bpy.data.objects.new(name, me)
    coll.objects.link(obj)
    obj.location = pivot
    bm = bmesh.new()
    bm.from_mesh(me)
    flipped = PB.orient_islands(bm)
    bm.to_mesh(me)
    bm.free()
    PB.triangulate(obj)
    PB.shade(obj, SHADE_ANGLE.get(name, 40.0))
    obj["f2_flipped_islands_at_build"] = flipped
    return obj

def islands(obj):
    """World-space AABBs of connected islands."""
    me = obj.data
    mw = obj.matrix_world
    parent = list(range(len(me.vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            parent[a] = b
    boxes = {}
    for v in me.vertices:
        co = mw @ v.co
        r = find(v.index)
        bx = boxes.get(r)
        if bx is None:
            boxes[r] = [co.x, co.y, co.z, co.x, co.y, co.z]
        else:
            bx[0], bx[1], bx[2] = min(bx[0], co.x), min(bx[1], co.y), min(bx[2], co.z)
            bx[3], bx[4], bx[5] = max(bx[3], co.x), max(bx[4], co.y), max(bx[5], co.z)
    return list(boxes.values())

def check_normals(obj):
    """Count edges whose two faces disagree on winding, and islands with negative volume."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = 0
    nonman = 0
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2:
            nonman += 1
            continue
        v0, v1 = e.verts
        dirs = []
        for f in lf:
            vs = list(f.verts)
            i = vs.index(v0)
            dirs.append(vs[(i + 1) % len(vs)] is v1)
        if dirs[0] == dirs[1]:
            bad += 1
    neg = 0
    bm.faces.ensure_lookup_table()
    seen = set()
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        if sum(g.calc_area() * g.normal.dot(g.calc_center_median()) for g in isl) < 0:
            neg += 1
    bm.free()
    return bad, nonman, neg

def floating_islands(objs, tol=0.03):
    boxes = []
    for o in objs:
        for b in islands(o):
            boxes.append((o.name, b))
    n = len(boxes)
    grounded = [b[2] <= 0.02 for _, b in boxes]
    adj = [[] for _ in range(n)]
    for i in range(n):
        a = boxes[i][1]
        for j in range(i + 1, n):
            c = boxes[j][1]
            if all(a[k] - tol <= c[k + 3] and c[k] - tol <= a[k + 3] for k in range(3)):
                adj[i].append(j)
                adj[j].append(i)
    seen = set(i for i in range(n) if grounded[i])
    stack = list(seen)
    while stack:
        i = stack.pop()
        for j in adj[i]:
            if j not in seen:
                seen.add(j)
                stack.append(j)
    return [(boxes[i][0], [round(x, 2) for x in boxes[i][1]]) for i in range(n) if i not in seen], n

def door_swing_check(door, body, steps=(10, 30, 50, 70, 90, 110)):
    """Rotate the door about its hinge (opening towards the front) and count door vertices entering body islands."""
    boxes = [b for b in islands(body)]
    hits = {}
    hinge = door.matrix_world.translation.copy()
    for ang in steps:
        R = Matrix.Rotation(math.radians(-ang), 3, "Z")
        n = 0
        for v in door.data.vertices:
            p = hinge + R @ v.co
            for b in boxes:
                if b[0] + 0.02 < p.x < b[3] - 0.02 and b[1] + 0.02 < p.y < b[4] - 0.02 and b[2] + 0.02 < p.z < b[5] - 0.02:
                    n += 1
                    break
        hits[ang] = n
    return hits

def wheel_clearance(wheel, body):
    """Body vertices inside the volume the spinning wheel sweeps (radial bins of the wheel's depth range)."""
    c = wheel.matrix_world.translation
    prof = {}
    rmax = 0.0
    for v in wheel.data.vertices:
        r = math.hypot(v.co.x, v.co.z)
        rmax = max(rmax, r)
        k = int(r / 0.05)
        lo, hi = prof.get(k, (1e9, -1e9))
        prof[k] = (min(lo, v.co.y), max(hi, v.co.y))
    disc = (min(p[0] for p in prof.values()), 0.1)       # wedge slab (front of wedges = +0.1)
    hits = 0
    for v in body.data.vertices:
        p = body.matrix_world @ v.co - c
        r = math.hypot(p.x, p.z)
        if r > rmax + 0.01:
            continue
        lo, hi = disc
        for k in (int(r / 0.05) - 1, int(r / 0.05), int(r / 0.05) + 1):
            if k in prof:
                lo, hi = min(lo, prof[k][0]), max(hi, prof[k][1])
        if lo - 0.005 < p.y < hi + 0.005:
            hits += 1
    return hits

# =============================================================================================== bake
def _check_uv_overlap(objs, res=256):
    """Rasterise UV triangle centroids per object on a grid; report cells claimed by more than one object."""
    owner = {}
    clashes = 0
    for o in objs:
        uv = o.data.uv_layers.active.data
        for p in o.data.polygons:
            u = sum(uv[li].uv[0] for li in p.loop_indices) / p.loop_total
            v = sum(uv[li].uv[1] for li in p.loop_indices) / p.loop_total
            cell = (int(u * res), int(v * res))
            prev = owner.setdefault(cell, o.name)
            if prev != o.name:
                clashes += 1
    if clashes:
        print("[uv] WARNING: %d face centroids share UV cells across pieces" % clashes)
    return clashes


def bake_asset(asset, objs, size, samples, folder, ground):
    scene = bpy.context.scene
    PB.set_engine(prefer_eevee=False)
    scene.cycles.samples = samples
    try:
        scene.cycles.use_denoising = False
    except AttributeError:
        pass
    scene.render.bake.margin = 6
    try:
        scene.render.bake.margin_type = "EXTEND"
    except (AttributeError, TypeError):
        pass
    for o in scene.objects:
        o.hide_render = not (o in objs or o is ground)
    # drop glass verts out of the way (glass materials add GLASS_DROP back for their glint pattern)
    moved = []
    for o in objs:
        gidx = {i for i, m in enumerate(o.data.materials) if m and m.name.split("_")[1] in GLASS_ZONES}
        if not gidx:
            continue
        vs = set()
        for p in o.data.polygons:
            if p.material_index in gidx:
                vs.update(p.vertices)
        for i in vs:
            o.data.vertices[i].co.z -= GLASS_DROP
        moved.append((o, vs))
    # one shared UV layout for all pieces of the asset
    vl = bpy.context.view_layer
    for o in scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.006, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=False)
    except TypeError:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.006)
    # smart_project packs every object on its own: re-pack all pieces of the asset into one shared layout
    bpy.ops.uv.select_all(action="SELECT")
    try:
        bpy.ops.uv.average_islands_scale()
    except RuntimeError as exc:
        print("[uv] average_islands_scale failed:", exc)
    for kw in (dict(margin=0.006, rotate=True, margin_method="FRACTION"), dict(margin=0.006, rotate=True), dict(margin=0.006)):
        try:
            bpy.ops.uv.pack_islands(**kw)
            break
        except TypeError:
            continue
    bpy.ops.object.mode_set(mode="OBJECT")
    _check_uv_overlap(objs)
    mats = []
    for o in objs:
        for m in o.data.materials:
            if m and m not in mats:
                mats.append(m)
    import numpy as np
    result = {}
    for which in ("col", "alpha"):
        img = bpy.data.images.new("F2_%s_%s" % (asset, which), width=size, height=size, alpha=False)
        img.generated_color = (0, 0, 0, 1)
        for m in mats:
            _bake_image_node(m, img)
            _route(m, which)
        bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
        px = np.empty(size * size * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        result[which] = px.reshape(size, size, 4)
        bpy.data.images.remove(img)
    for o, vs in moved:
        for i in vs:
            o.data.vertices[i].co.z += GLASS_DROP
        o.data.update()
    bpy.context.view_layer.update()
    rgba = result["col"].copy()
    rgba[..., 3] = np.clip(result["alpha"][..., 0], 0.0, 1.0)
    has_alpha = bool(moved)
    out = bpy.data.images.new(asset + "_Color_out", width=size, height=size, alpha=True)
    out.alpha_mode = "STRAIGHT"
    out.pixels.foreach_set(rgba.ravel())
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, asset + "_Color.png")
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    for o in scene.objects:
        o.hide_render = False
    return path, has_alpha

# =============================================================================================== previews
def _setup_studio():
    scene = bpy.context.scene
    PB.set_engine(prefer_eevee=True)
    try:
        scene.eevee.taa_render_samples = 64
    except AttributeError:
        pass
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    for vt in ("Standard", "AgX"):
        try:
            scene.view_settings.view_transform = vt
            break
        except TypeError:
            continue
    backdrop, cam, lights = PB._studio(scene)
    backdrop.rotation_euler = (0, 0, math.pi)          # our fronts face +Y: wall behind = -Y
    return backdrop, cam, lights

def render_view(objs, path, studio, d=(0.55, 1.0, 0.42), zoom=1.0, focus=None):
    backdrop, cam, lights = studio
    scene = bpy.context.scene
    show = set(o.name for o in objs)
    for o in scene.objects:
        if o.type == "MESH" and not o.name.startswith("_"):
            o.hide_render = o.name not in show
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    center = (lo + hi) / 2.0 if focus is None else Vector(focus)
    radius = max((hi - lo).length / 2.0, 0.3) / zoom
    span = max((hi - lo).length / 2.0, 0.3) * 4.0
    backdrop.scale = (span, span, span)
    backdrop.location = (center.x, center.y + span * 0.2, lo.z - 0.002)
    fov = 2.0 * math.atan(cam.data.sensor_width / (2.0 * cam.data.lens))
    dist = radius / math.sin(fov / 2.0) * 1.05
    dv = Vector(d).normalized()
    cam.location = center + dv * dist
    PB._look_at(cam, center)
    s = max((hi - lo).length / 2.0, 0.3)
    for (lo_obj, energy), off in zip(lights, ((2.6, 2.4, 3.2), (-3.0, 1.8, 1.4), (-0.5, -3.0, 2.6))):
        lo_obj.location = center + Vector(off) * s
        lo_obj.data.size = 2.0 * s
        lo_obj.data.energy = 240.0 * energy * s * s
        PB._look_at(lo_obj, center)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path

# =============================================================================================== main
def _args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(_HERE, "out"))
    p.add_argument("--only", default="")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--map-size", type=int, default=1024)
    p.add_argument("--bake-samples", type=int, default=48)
    a = p.parse_args(argv)
    a.only = [s.strip() for s in a.only.split(",") if s.strip()]
    return a

def main():
    a = _args()
    out = os.path.abspath(a.out)
    prev_dir = os.path.join(out, "previews", "feedback2")
    os.makedirs(prev_dir, exist_ok=True)
    PB.clear_scene()
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)
    scene = bpy.context.scene
    # bake ground (contact shadow)
    gme = bpy.data.meshes.new("_ground")
    gme.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("_ground", gme)
    scene.collection.objects.link(ground)
    gm, gnt = _new_mat("_ground_mat")
    gout = gnt.nodes.new("ShaderNodeOutputMaterial")
    gd = gnt.nodes.new("ShaderNodeBsdfDiffuse")
    gnt.links.new(gd.outputs[0], gout.inputs["Surface"])
    gme.materials.append(gm)
    report = {"style": "cartoon: flat pastel colour + hard 2-tone AO step + light edge highlights baked into one "
                       "RGBA colour map per asset; no Normal/Roughness/Metalness maps",
              "axes": "Roblox axes; front of every asset faces Roblox -Z (NormalId.Front). Pivot = bottom centre on "
                      "the ground unless noted. Blender (x,y,z) -> Roblox (x,z,-y).",
              "assets": {}}
    failures = []
    all_objs = {}
    for name, builder, budget, target in ASSETS:
        if a.only and name not in a.only:
            continue
        parts, info = builder()
        coll = bpy.data.collections.new(name)
        scene.collection.children.link(coll)
        mats = {}
        for _, soup, _ in parts:
            for z in set(soup.m):
                if z in mats:
                    continue
                if z in GLASS_ZONES:
                    continue
                mats[z] = zone_material(z)
        objs = []
        for oname, soup, pivot in parts:
            gl = info["glass"].get(oname)
            local = dict(mats)
            if "glass" in soup.m:
                local["glass"] = zone_material("glass", dict(gl, key=oname) if gl else
                                               dict(dir=(1, 0, 0), c=(99.0, 99.0), w=(0.1, 0.1), key=oname))
            objs.append(soup_to_object(oname, soup, pivot, coll, local))
        all_objs[name] = objs
        fbx_dir = os.path.join(out, "fbx", name)
        glass_objs = {o.name for o in objs if any(m and m.name.split("_")[1] in GLASS_ZONES for m in o.data.materials)}
        color_path, has_alpha = bake_asset(name, objs, a.map_size, a.bake_samples, fbx_dir, ground)
        fmat = final_material(name, color_path, False)
        gmat = final_material(name + "_Glass", color_path, True) if glass_objs else None
        for o in objs:
            PB.use_single_material(o, gmat if o.name in glass_objs else fmat)
        # checks
        entry = {"budget_lod0_tris": budget, "colour_map": color_path, "colour_map_size": a.map_size,
                 "colour_map_has_alpha": has_alpha, "alpha_pieces": sorted(glass_objs), "objects": {}}
        total = 0
        for o in objs:
            tris = PB.tri_count(o)
            total += tris
            bad, nonman, neg = check_normals(o)
            rot_ok = all(abs(x) < 1e-6 for x in o.rotation_euler) and all(abs(x - 1.0) < 1e-6 for x in o.scale)
            corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
            lo = Vector([min(c[i] for c in corners) for i in range(3)])
            hi = Vector([max(c[i] for c in corners) for i in range(3)])
            piv = o.matrix_world.translation
            ctr = (lo + hi) / 2
            od = {"lod0_tris": tris, "size_studs": rb_size(hi - lo),
                  "bounds_min": rb(lo), "bounds_max": rb(hi),
                  "pivot_in_parent": rb(piv),
                  "bbox_centre_minus_pivot": rb(ctr - piv),
                  "rotation_scale_identity": rot_ok, "winding_errors": bad, "open_edges": nonman,
                  "inside_out_islands": neg, "islands_flipped_at_build": int(o.get("f2_flipped_islands_at_build", 0))}
            if o.name in PIECE_ROLE:
                od["pivot_role"] = PIECE_ROLE[o.name]
            entry["objects"][o.name] = od
            if not rot_ok or bad or neg or nonman:
                failures.append("%s: transform/normal check (rot_ok=%s winding=%d open=%d inside_out=%d)"
                                % (o.name, rot_ok, bad, nonman, neg))
        entry["lod0_tris_total"] = total
        if total > budget:
            failures.append("%s: %d tris > budget %d" % (name, total, budget))
        # size vs target (W x H x D)
        lo = Vector((1e9,) * 3)
        hi = Vector((-1e9,) * 3)
        for o in objs:
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                lo = Vector([min(lo[i], w[i]) for i in range(3)])
                hi = Vector([max(hi[i], w[i]) for i in range(3)])
        size = rb_size(hi - lo)
        entry["size_studs_WxHxD_all_pieces"] = size
        size = entry["objects"][name]["size_studs"]
        if name == "spin_machine":          # the dome sits on top of the body: height of body + dome
            size = [size[0], round(max(size[1], hi.z - lo.z), 3), size[2]]
        entry["size_studs_WxHxD"] = size
        entry["target_WxHxD"] = list(target)
        for got, want, ax in zip(size, target, "WHD"):
            if abs(got - want) > 0.25 * want:
                failures.append("%s: %s %.2f vs target %.2f" % (name, ax, got, want))
        if abs(lo.z) > 0.01:
            failures.append("%s: lowest point z=%.3f (should sit on the ground)" % (name, lo.z))
        floating, n_isl = floating_islands(objs)
        entry["islands"] = n_isl
        entry["floating_islands"] = floating
        if floating:
            failures.append("%s: %d floating islands" % (name, len(floating)))
        if name == "heist_snackomatic":
            hits = door_swing_check(objs[1], objs[0])
            entry["door_swing_vertex_hits_by_angle"] = hits
            if any(hits.values()):
                failures.append("heist_snackomatic: door hits body while swinging %s" % hits)
            entry["door_open"] = ("rotate about the hinge's +Y axis by a NEGATIVE angle to swing it out towards the "
                                  "front, e.g. hingeCFrame * CFrame.Angles(0, math.rad(-100), 0)")
        if name == "spin_machine":
            hits = wheel_clearance(objs[1], objs[0])
            entry["wheel_sweep_body_vertex_hits"] = hits
            if hits:
                failures.append("spin_machine: %d body verts inside the wheel's swept volume" % hits)
            entry["wheel_spin"] = "rotate about the wheel pivot's Z axis (Roblox), e.g. pivot * CFrame.Angles(0, 0, theta)"
        if info.get("sign_plate"):
            sp = info["sign_plate"]
            entry["sign_plate"] = {"centre": rb(sp["center"]), "size_w_h": list(sp["size"]),
                                   "faces": "Roblox -Z (SurfaceGui Face = Front)",
                                   "note": "blank plate; put a SurfaceGui on an invisible Part of this size here"}
        # LOD1
        lods = {}
        for o in list(objs):
            lod = PB.make_lod(o, 0.5)
            lod.location = o.location
            lods[lod.name] = PB.tri_count(lod)
            entry["objects"][o.name]["lod1_tris"] = lods[lod.name]
        entry["lod1_tris_total"] = sum(lods.values())
        report["assets"][name] = entry
        for o in objs + [bpy.data.objects[n] for n in lods]:
            o.hide_render = False
    # ---------------------------------------------------------------- previews
    previews = []
    if not a.no_previews:
        studio = _setup_studio()
        lod_objs = [o for o in scene.objects if o.name.endswith("_LOD1")]
        for o in lod_objs:
            o.hide_render = True
        ground.hide_render = True
        for name, objs in all_objs.items():
            previews.append(render_view(objs, os.path.join(prev_dir, name + ".png"), studio))
        extra = []
        if "heist_snackomatic" in all_objs:
            body, door = all_objs["heist_snackomatic"]
            door.rotation_euler.z = math.radians(-75)
            extra.append(render_view([body, door], os.path.join(prev_dir, "heist_snackomatic_door_open.png"), studio,
                                     d=(0.15, 1.0, 0.3)))
            door.rotation_euler.z = 0.0
        if "spin_machine" in all_objs:
            objs = all_objs["spin_machine"]
            objs[1].rotation_euler.y = math.radians(22.5)
            extra.append(render_view(objs, os.path.join(prev_dir, "spin_machine_side.png"), studio, d=(-1.0, 0.5, 0.35)))
            objs[1].rotation_euler.y = 0.0
        if "exit_gate" in all_objs:
            extra.append(render_view(all_objs["exit_gate"], os.path.join(prev_dir, "exit_gate_top.png"), studio,
                                     d=(-0.4, 0.6, 1.0)))
        if "sell_stand" in all_objs:
            extra.append(render_view(all_objs["sell_stand"], os.path.join(prev_dir, "sell_stand_back.png"), studio,
                                     d=(-0.6, -1.0, 0.5)))
        lod_shots = []
        for name, objs in all_objs.items():
            lods = [bpy.data.objects[o.name + "_LOD1"] for o in objs]
            for o in lods:
                o.hide_render = False
            lod_shots.append(render_view(lods, os.path.join(prev_dir, name + "_LOD1.png"), studio))
            for o in lods:
                o.hide_render = True
        sheet = os.path.join(prev_dir, "contact_sheet.png")
        PB.contact_sheet(previews + extra + lod_shots, sheet, tile=256, cols=4)
        report["previews"] = previews + extra + lod_shots
        report["contact_sheet"] = sheet
        for o in scene.objects:
            o.hide_render = False
    # ---------------------------------------------------------------- export FBX (each object at its own pivot)
    vl = bpy.context.view_layer
    exported = []
    for name, objs in all_objs.items():
        folder = os.path.join(out, "fbx", name)
        for o in objs + [bpy.data.objects[o.name + "_LOD1"] for o in objs]:
            for x in scene.objects:
                x.select_set(False)
            saved = o.location.copy()
            o.location = (0, 0, 0)
            o.select_set(True)
            vl.objects.active = o
            path = os.path.join(folder, o.name + ".fbx")
            try:
                EX._export(path, 0.01, embed=True)
            except Exception as exc:
                print("[export] embedded export failed (%s); retrying with relative texture paths" % exc)
                EX._export(path, 0.01, embed=False)
            o.location = saved
            exported.append(path)
            key = o.name[:-5] if o.name.endswith("_LOD1") else o.name
            report["assets"][name]["objects"][key].setdefault("fbx", []).append(path)
    report["fbx"] = exported
    # ---------------------------------------------------------------- save
    ground_name = ground.name
    bpy.data.objects.remove(ground, do_unlink=True)
    for img in bpy.data.images:
        if img.filepath:
            try:
                img.pack()
            except RuntimeError:
                pass
    blend = os.path.join(out, NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, check_existing=False)
    report["blend"] = blend
    report["failures"] = failures
    rpath = os.path.join(out, NAME + "_report.json")
    with open(rpath, "w") as fh:
        json.dump(report, fh, indent=2)
    print("\n==== feedback2 props ====")
    for name, e in report["assets"].items():
        print("%-18s LOD0 %5d / %d  LOD1 %5d  size %s" % (name, e["lod0_tris_total"], e["budget_lod0_tris"],
                                                         e["lod1_tris_total"], e["size_studs_WxHxD"]))
        for on, od in e["objects"].items():
            print("    %-26s %5d tris  pivot %s" % (on, od["lod0_tris"], od["pivot_in_parent"]))
    print("report:", rpath)
    if failures:
        print("FAILURES:")
        for f in failures:
            print("  -", f)
        if not a.no_fail:
            sys.exit(1)
    del ground_name

if __name__ == "__main__":
    main()
