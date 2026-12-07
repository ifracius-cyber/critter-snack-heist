"""Owner feedback #2 item C12: ambient birds (seagulls at the coast, pigeons downtown).

Two chunky cartoon birds, each exported as THREE separate meshes so the game can flap the wings in code (no armature):
    <bird>_body     body + head + beak + eyes + tail + legs/feet (one mesh)
    <bird>_wing_l   left wing, mesh origin = shoulder hinge, spread wing extends along -X, flat-ish in Roblox XZ
    <bird>_wing_r   right wing, mirror (+X)

    blender --background --factory-startup --python build_birds.py -- --out <assets/blender/out>
    flags (after --): --no-previews  --no-fail

Style: big head, round body, short beak, dot eyes; flat palette colours from one small shared atlas PNG
(fbx/birds/birds_Color.png, 8 x 8 cells of 32 px). Every face's UVs sit inside its colour cell.

Conventions (same as build_feedback2_props.py): 1 Blender unit = 1 stud, Z up, FRONT = Blender +Y which the FBX
export (axis_forward -Z, axis_up Y) turns into Roblox -Z. Roblox axes of a Blender point (x, y, z) are (x, z, -y).
Body origin = bottom centre between the feet (on the ground). Wing origin = shoulder hinge.
The report gives hinge offsets relative to the body origin in Roblox axes.

Outputs (<out> = assets/blender/out):
    birds.blend, birds_report.json
    previews/birds/<bird>_spread.png, <bird>_folded.png, contact_sheet.png
    fbx/birds/<piece>.fbx, fbx/birds/birds_Color.png
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import pbr_bake as PB  # noqa: E402
import export_fbx as EX  # noqa: E402

NAME = "birds"

# --------------------------------------------------------------------------------------------- palette (sRGB hex)
PAL = [
    ("gull_white", "#FAFCFF"), ("gull_belly", "#E9EEF5"), ("gull_wing", "#AEB9C8"), ("gull_wing_under", "#D6DDE7"),
    ("gull_tip", "#373C48"), ("gull_beak", "#FFD23F"), ("gull_feet", "#FF8F3A"), ("eye", "#211D2A"),
    ("pig_body", "#8E9DBC"), ("pig_head", "#75839F"), ("pig_belly", "#A3B0CB"), ("pig_wing", "#6E7892"),
    ("pig_wing_under", "#98A3BC"), ("pig_band", "#2C3040"), ("pig_tip", "#4A5168"), ("pig_neck_g", "#3FC79A"),
    ("pig_neck_p", "#A35FCB"), ("pig_feet", "#FF8FAA"), ("pig_beak", "#3A3440"), ("pig_cere", "#EDEAF2"),
    ("pig_tail_tip", "#3A3F52"),
]
ZONES = [z for z, _ in PAL]
CELLS = 8
ATLAS = 256

def rb(v):
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]

def rb_size(s):
    return [round(s[0], 3), round(s[2], 3), round(s[1], 3)]

def rot(rx=0.0, ry=0.0, rz=0.0):
    return (Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Rotation(math.radians(ry), 4, "Y")
            @ Matrix.Rotation(math.radians(rx), 4, "X"))

def S(x, y, z):
    return Matrix.Diagonal((x, y, z, 1.0))

# --------------------------------------------------------------------------------------------- primitives
def bm_sphere(r, u, v):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    return bm

def bm_cone(r1, r2, h, seg):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h)
    return bm

def bm_prism_xy(profile, th):
    """Star-shaped XY profile (from its centroid), thickness th along Z centred on z = 0."""
    bm = bmesh.new()
    n = len(profile)
    cx = sum(p[0] for p in profile) / n
    cy = sum(p[1] for p in profile) / n
    ct, cb = bm.verts.new((cx, cy, th / 2)), bm.verts.new((cx, cy, -th / 2))
    top = [bm.verts.new((p[0], p[1], th / 2)) for p in profile]
    bot = [bm.verts.new((p[0], p[1], -th / 2)) for p in profile]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ct, top[i], top[j]))
        bm.faces.new((cb, bot[j], bot[i]))
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

class Soup:
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, bm, zone, M=None, zfn=None):
        base = len(self.v)
        bm.verts.index_update()
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        for vert in bm.verts:
            co = (M @ vert.co) if M is not None else vert.co
            self.v.append((co.x, co.y, co.z))
        for face in bm.faces:
            self.f.append([base + vv.index for vv in face.verts])
            self.m.append(zfn(face.calc_center_median()) if zfn else zone)
        bm.free()

# --------------------------------------------------------------------------------------------- birds
BIRDS = {
    "gull": dict(
        leg_h=0.30, leg_r=0.045, leg_sep=0.15,
        foot=[(-0.035, -0.05), (0.035, -0.05), (0.12, 0.17), (0.045, 0.13), (0.0, 0.21), (-0.045, 0.13), (-0.12, 0.17)],
        body_r=(0.42, 0.62, 0.40), body_y=-0.05, sink=0.88,
        head_r=0.34, head_y=0.52, head_dz=0.40,
        beak_len=0.34, beak_r=0.095, beak_drop=0.06,
        eye_r=0.055, eye_dir=(0.62, 0.62, 0.35),
        tail=[(-0.17, -0.40), (0.17, -0.40), (0.26, -1.02), (0.0, -0.96), (-0.26, -1.02)], tail_th=0.09, tail_dz=0.08,
        tail_tilt=12.0,
        span=1.95, chord0=0.62, chord_tip=0.14, tip_sweep=-0.30, dihedral=0.10, wing_th=0.07,
        chord_fracs=[0.0, 0.35, 0.7, 1.0], stations=8,
        shoulder=(0.34, 0.12, 0.26),     # (x from centre, y from body centre, z from body centre)
        zones=dict(body="gull_white", belly="gull_belly", head="gull_white", beak="gull_beak", feet="gull_feet",
                   tail="gull_white", tail_tip="gull_tip", wing="gull_wing", wing_under="gull_wing_under",
                   wing_tip="gull_tip"),
        tip_from=0.70, bands=[],
    ),
    "pigeon": dict(
        leg_h=0.13, leg_r=0.03, leg_sep=0.09,
        foot=[(-0.022, -0.04), (0.022, -0.04), (0.075, 0.10), (0.025, 0.08), (0.0, 0.13), (-0.025, 0.08), (-0.075, 0.10)],
        body_r=(0.28, 0.38, 0.28), body_y=-0.04, sink=0.85,
        head_r=0.20, head_y=0.30, head_dz=0.27,
        beak_len=0.13, beak_r=0.045, beak_drop=0.03,
        eye_r=0.035, eye_dir=(0.62, 0.55, 0.42),
        tail=[(-0.10, -0.25), (0.10, -0.25), (0.13, -0.66), (-0.13, -0.66)], tail_th=0.06, tail_dz=0.02,
        tail_tilt=-6.0,
        span=1.02, chord0=0.42, chord_tip=0.16, tip_sweep=-0.14, dihedral=0.04, wing_th=0.05,
        chord_fracs=[0.0, 0.28, 0.40, 0.55, 0.67, 1.0], stations=6,
        shoulder=(0.22, 0.08, 0.17),
        zones=dict(body="pig_body", belly="pig_belly", head="pig_head", beak="pig_beak", feet="pig_feet",
                   tail="pig_body", tail_tip="pig_tail_tip", wing="pig_wing", wing_under="pig_wing_under",
                   wing_tip="pig_tip", band="pig_band"),
        tip_from=0.72, bands=[1, 3],
    ),
}

def body_centre(P):
    return Vector((0.0, P["body_y"], P["leg_h"] + P["body_r"][2] * P["sink"]))

def build_body(kind, P):
    Z = P["zones"]
    s = Soup()
    bc = body_centre(P)
    rx, ry, rz = P["body_r"]
    # body: lighter belly underneath
    s.add(bm_sphere(1.0, 10, 8), None, Matrix.Translation(bc) @ S(rx, ry, rz),
          zfn=lambda c: Z["belly"] if c.z < -0.45 else Z["body"])
    # head
    hc = Vector((0.0, P["head_y"], bc.z + P["head_dz"]))
    hr = P["head_r"]
    s.add(bm_sphere(hr, 10, 7), Z["head"], Matrix.Translation(hc))
    # pigeon: iridescent neck ring between head and body (green on top, purple below)
    if kind == "pigeon":
        nc = Vector((0.0, (hc.y + bc.y) * 0.5 + 0.06, (hc.z + bc.z) * 0.5 + 0.03))
        s.add(bm_sphere(1.0, 10, 5), None, Matrix.Translation(nc) @ rot(rx=-30) @ S(hr * 1.05, hr * 0.95, hr * 0.9),
              zfn=lambda c: Z_PIG_NECK(c))
    # beak: cone pointing +Y (slightly down)
    bl, br = P["beak_len"], P["beak_r"]
    bbase = hc + Vector((0.0, hr * 0.80, -P["beak_drop"]))
    M = Matrix.Translation(bbase + Vector((0, bl / 2, -bl * 0.12))) @ rot(rx=-90 + 12)
    s.add(bm_cone(br, br * 0.18, bl, 8), Z["beak"], M)
    if kind == "pigeon":      # white cere bump on top of the beak
        s.add(bm_sphere(br * 0.75, 6, 4), "pig_cere", Matrix.Translation(bbase + Vector((0, br * 0.4, br * 0.55))))
    # dot eyes
    for sx in (-1, 1):
        d = Vector((sx * P["eye_dir"][0], P["eye_dir"][1], P["eye_dir"][2])).normalized()
        s.add(bm_sphere(P["eye_r"], 6, 4), "eye", Matrix.Translation(hc + d * hr * 0.93) @ S(1.0, 1.0, 1.25))
    # tail (top-view profile), tilted, dark tip band on the last 30 %
    tail = P["tail"]
    ymin = min(p[1] for p in tail)
    ymax = max(p[1] for p in tail)
    cut = ymax + (ymin - ymax) * 0.72
    M = Matrix.Translation(Vector((0, bc.y, bc.z + P["tail_dz"]))) @ rot(rx=P["tail_tilt"])
    s.add(bm_prism_xy([(x, y - 0.0) for x, y in tail], P["tail_th"]), None, M,
          zfn=lambda c: Z["tail_tip"] if c.y < cut else Z["tail"])
    # legs + webbed feet
    for sx in (-1, 1):
        x = sx * P["leg_sep"]
        lh = P["leg_h"] + P["body_r"][2] * 0.3
        s.add(bm_cone(P["leg_r"], P["leg_r"] * 0.85, lh, 6), Z["feet"], Matrix.Translation((x, 0.0, lh / 2)))
        th = P["leg_r"] * 0.9
        s.add(bm_prism_xy(P["foot"], th), Z["feet"], Matrix.Translation((x, 0.0, th / 2)) @ rot(rz=-sx * 8))
    return s

def Z_PIG_NECK(c):
    return "pig_neck_g" if c.z > -0.05 else "pig_neck_p"

def build_wing(P, side):
    """side = -1 (left, -X) or +1 (right, +X). Hinge at the origin. Grid of span stations x chord points, top and
    bottom surfaces sharing leading/trailing edge verts, closed at root and tip."""
    Z = P["zones"]
    n = P["stations"]
    fr = P["chord_fracs"]
    L = P["span"]
    inset = 0.06      # root starts slightly inside the hinge so no gap opens while flapping
    s = Soup()
    bm = bmesh.new()
    top, bot = [], []
    for i in range(n + 1):
        t = i / float(n)
        x = side * (-inset + (L + inset) * t)
        # planform: leading edge stays forward, tip rounds and sweeps back
        c = P["chord0"] + (P["chord_tip"] - P["chord0"]) * (t ** 1.6)
        ymid = P["tip_sweep"] * (t ** 2)
        y_le = ymid + c * 0.42
        y_te = ymid - c * 0.58
        zoff = P["dihedral"] * t
        th = P["wing_th"] * (1.0 - 0.65 * t)
        rt, rb_ = [], []
        for k, u in enumerate(fr):
            y = y_le + (y_te - y_le) * u
            bump = math.sin(math.pi * u) if 0 < k < len(fr) - 1 else 0.0
            camber = 0.35 * th * bump
            if bump == 0.0:
                v = bm.verts.new((x, y, zoff))
                rt.append(v)
                rb_.append(v)
            else:
                rt.append(bm.verts.new((x, y, zoff + camber + th * 0.55 * bump)))
                rb_.append(bm.verts.new((x, y, zoff + camber - th * 0.45 * bump)))
        top.append(rt)
        bot.append(rb_)
    zone_of = {}
    for i in range(n):
        tmid = (i + 0.5) / n
        for k in range(len(fr) - 1):
            if tmid >= P["tip_from"]:
                zt = Z["wing_tip"]
                zb = Z["wing_tip"]
            else:
                zt = Z["band"] if (k in P["bands"] and tmid < 0.62) else Z["wing"]
                zb = Z["wing_under"]
            f = bm.faces.new((top[i][k], top[i + 1][k], top[i + 1][k + 1], top[i][k + 1]))
            zone_of[f] = zt
            f = bm.faces.new((bot[i][k + 1], bot[i + 1][k + 1], bot[i + 1][k], bot[i][k]))
            zone_of[f] = zb
    for i, zz in ((0, Z["wing_under"]), (n, Z["wing_tip"])):
        for k in range(1, len(fr) - 2):
            f = bm.faces.new((top[i][k], top[i][k + 1], bot[i][k + 1], bot[i][k]))
            zone_of[f] = zz
        # end triangles at leading/trailing edges
        f = bm.faces.new((top[i][0], top[i][1], bot[i][1]))
        zone_of[f] = zz
        k = len(fr) - 1
        f = bm.faces.new((top[i][k - 1], top[i][k], bot[i][k - 1]))
        zone_of[f] = zz
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.index_update()
    base = 0
    h = hinge_point(P, side)            # soup is in body space; soup_to_object re-centres it on the hinge pivot
    for vert in bm.verts:
        s.v.append(tuple(vert.co + h))
    for face in bm.faces:
        s.f.append([base + vv.index for vv in face.verts])
        s.m.append(zone_of[face])
    bm.free()
    return s

def hinge_point(P, side):
    bc = body_centre(P)
    sh = P["shoulder"]
    return Vector((side * sh[0], bc.y + sh[1], bc.z + sh[2]))

# --------------------------------------------------------------------------------------------- atlas + material
def _lin(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

def cell_uv(zone):
    i = ZONES.index(zone)
    cx, cy = i % CELLS, i // CELLS
    return (cx + 0.5) / CELLS, 1.0 - (cy + 0.5) / CELLS

def make_atlas(path):
    import numpy as np
    cs = ATLAS // CELLS
    px = np.ones((ATLAS, ATLAS, 4), dtype=np.float32)
    px[..., :3] = 0.5
    for zone, hx in PAL:
        i = ZONES.index(zone)
        cx, cy = i % CELLS, i // CELLS
        # blender pixel rows start at the bottom
        r0 = ATLAS - (cy + 1) * cs
        px[r0:r0 + cs, cx * cs:(cx + 1) * cs, :3] = _lin(hx)
    img = bpy.data.images.new("birds_Color", width=ATLAS, height=ATLAS, alpha=True)
    img.pixels.foreach_set(px.ravel())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.source = "FILE"
    img.filepath = path
    img.reload()
    return img

def atlas_material(img):
    mat = bpy.data.materials.new("birds_Atlas")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.75
    try:
        bsdf.inputs["Metallic"].default_value = 0.0
    except KeyError:
        pass
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat

def soup_to_object(name, soup, pivot, coll, mat, shade_deg=60.0):
    px, py, pz = pivot
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - px, y - py, z - pz) for x, y, z in soup.v], [], soup.f)
    me.validate(clean_customdata=False)
    me.update()
    me.materials.append(mat)
    # zone per polygon -> UVs inside that zone's atlas cell (small triangle around the cell centre)
    uvl = me.uv_layers.new(name="UVMap")
    d = 0.25 / CELLS
    offs = [(-d, -d), (d, -d), (0.0, d), (-d, d)]
    for poly, zone in zip(me.polygons, soup.m):
        cu, cv = cell_uv(zone)
        for j, li in enumerate(poly.loop_indices):
            o = offs[j % 4]
            uvl.data[li].uv = (cu + o[0], cv + o[1])
    obj = bpy.data.objects.new(name, me)
    coll.objects.link(obj)
    obj.location = pivot
    bm = bmesh.new()
    bm.from_mesh(me)
    flipped = PB.orient_islands(bm)
    bm.to_mesh(me)
    bm.free()
    PB.triangulate(obj)
    PB.shade(obj, shade_deg)
    obj["flipped"] = flipped
    return obj

def bbox(objs):
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector([min(lo[i], w[i]) for i in range(3)])
            hi = Vector([max(hi[i], w[i]) for i in range(3)])
    return lo, hi

# --------------------------------------------------------------------------------------------- previews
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
    backdrop.rotation_euler = (0, 0, math.pi)
    return backdrop, cam, lights

def render_view(objs, path, studio, d=(0.75, 1.0, 0.55)):
    backdrop, cam, lights = studio
    scene = bpy.context.scene
    show = set(o.name for o in objs)
    for o in scene.objects:
        if o.type == "MESH" and not o.name.startswith("_"):
            o.hide_render = o.name not in show
    lo, hi = bbox(objs)
    center = (lo + hi) / 2.0
    r = max((hi - lo).length / 2.0, 0.3)
    span = r * 4.0
    backdrop.scale = (span, span, span)
    backdrop.location = (center.x, center.y + span * 0.2, 0.0 - 0.002)
    fov = 2.0 * math.atan(cam.data.sensor_width / (2.0 * cam.data.lens))
    cam.location = center + Vector(d).normalized() * (r / math.sin(fov / 2.0) * 1.05)
    PB._look_at(cam, center)
    for (lo_obj, energy), off in zip(lights, ((2.6, 2.4, 3.2), (-3.0, 1.8, 1.4), (-0.5, -3.0, 2.6))):
        lo_obj.location = center + Vector(off) * r
        lo_obj.data.size = 2.0 * r
        lo_obj.data.energy = 240.0 * energy * r * r
        PB._look_at(lo_obj, center)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path

# fold pose (Blender/Roblox-equivalent angles: Blender X = Roblox X, Blender Z = Roblox Y)
FOLD = {-1: (10.0, 88.0, -60.0), 1: (10.0, -88.0, 60.0)}   # (pitch about X, yaw about Z/Y, roll about X) applied outer->inner

def fold_matrix(side):
    a, b, c = FOLD[side]
    return (Matrix.Rotation(math.radians(a), 4, "X") @ Matrix.Rotation(math.radians(b), 4, "Z")
            @ Matrix.Rotation(math.radians(c), 4, "X"))

# --------------------------------------------------------------------------------------------- main
def _args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(_HERE, "out"))
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    return p.parse_args(argv)

BUDGET = {"body": 600, "wing": 150}
TARGET = {"gull": dict(length=2.2, span=4.4), "pigeon": dict(length=1.3, span=2.4)}

def main():
    a = _args()
    out = os.path.abspath(a.out)
    prev_dir = os.path.join(out, "previews", "birds")
    fbx_dir = os.path.join(out, "fbx", "birds")
    os.makedirs(prev_dir, exist_ok=True)
    os.makedirs(fbx_dir, exist_ok=True)
    PB.clear_scene()
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)
    scene = bpy.context.scene
    atlas_path = os.path.join(fbx_dir, "birds_Color.png")
    mat = atlas_material(make_atlas(atlas_path))
    report = {
        "style": "chunky cartoon birds, flat palette colours from one shared %dpx atlas (%s); no N/R/M maps"
                 % (ATLAS, atlas_path),
        "axes": "Roblox axes; bird faces Roblox -Z (NormalId.Front), up +Y. Body pivot = bottom centre between the "
                "feet (ground). Wing pivot = shoulder hinge. Blender (x,y,z) -> Roblox (x,z,-y).",
        "wing_motion": {
            "place": "wingCFrame = bodyPivotCFrame * CFrame.new(hinge_offset_from_body_origin)",
            "flap": "left wing: * CFrame.Angles(0, 0, -a) raises it (a > 0); right wing: * CFrame.Angles(0, 0, a) "
                    "raises it. Rotation is about the hinge's Roblox Z (front-back) axis.",
            "fold_left": "* CFrame.Angles(math.rad(10),0,0) * CFrame.Angles(0, math.rad(88), 0) * "
                         "CFrame.Angles(math.rad(-60),0,0)   (tip points back along +Z, wing hugs the body side)",
            "fold_right": "* CFrame.Angles(math.rad(10),0,0) * CFrame.Angles(0, math.rad(-88), 0) * "
                          "CFrame.Angles(math.rad(60),0,0)",
        },
        "birds": {},
    }
    failures = []
    objs_by_bird = {}
    for kind, P in BIRDS.items():
        coll = bpy.data.collections.new(kind)
        scene.collection.children.link(coll)
        body = soup_to_object(kind + "_body", build_body(kind, P), (0.0, 0.0, 0.0), coll, mat)
        wl = soup_to_object(kind + "_wing_l", build_wing(P, -1), tuple(hinge_point(P, -1)), coll, mat)
        wr = soup_to_object(kind + "_wing_r", build_wing(P, 1), tuple(hinge_point(P, 1)), coll, mat)
        objs = [body, wl, wr]
        objs_by_bird[kind] = objs
        bpy.context.view_layer.update()      # matrix_world of the new wing objects
        entry = {"pieces": {}}
        for o in objs:
            tris = PB.tri_count(o)
            lo, hi = bbox([o])
            role = "body" if o.name.endswith("_body") else "wing"
            pe = {"tris": tris, "budget": BUDGET[role], "size_studs": rb_size(hi - lo),
                  "bounds_min": rb(lo - o.location), "bounds_max": rb(hi - o.location),
                  "note": "bounds are relative to the piece's own pivot (Roblox axes)"}
            if role == "wing":
                pe["hinge_offset_from_body_origin"] = rb(o.location)
                pe["spread_direction"] = "-X" if o.name.endswith("_l") else "+X"
            entry["pieces"][o.name] = pe
            if tris > BUDGET[role]:
                failures.append("%s: %d tris > %d" % (o.name, tris, BUDGET[role]))
        lo, hi = bbox(objs)
        entry["spread_size_studs_WxHxD"] = rb_size(hi - lo)
        blo, bhi = bbox([body])
        entry["length_studs"] = round(bhi.y - blo.y, 3)
        entry["wingspan_studs"] = round(hi.x - lo.x, 3)
        entry["target"] = TARGET[kind]
        if abs(blo.z) > 0.01:
            failures.append("%s: body lowest z=%.3f" % (kind, blo.z))
        if abs(entry["length_studs"] - TARGET[kind]["length"]) > 0.15 * TARGET[kind]["length"]:
            failures.append("%s: length %.2f vs %.2f" % (kind, entry["length_studs"], TARGET[kind]["length"]))
        if abs(entry["wingspan_studs"] - TARGET[kind]["span"]) > 0.15 * TARGET[kind]["span"]:
            failures.append("%s: span %.2f vs %.2f" % (kind, entry["wingspan_studs"], TARGET[kind]["span"]))
        report["birds"][kind] = entry
    # ---------------------------------------------------------------- previews
    previews = []
    if not a.no_previews:
        studio = _setup_studio()
        for kind, objs in objs_by_bird.items():
            previews.append(render_view(objs, os.path.join(prev_dir, kind + "_spread.png"), studio))
            saved = [o.matrix_world.copy() for o in objs[1:]]
            for o, side in zip(objs[1:], (-1, 1)):
                o.matrix_world = Matrix.Translation(o.location) @ fold_matrix(side)
            bpy.context.view_layer.update()
            previews.append(render_view(objs, os.path.join(prev_dir, kind + "_folded.png"), studio,
                                        d=(1.0, 0.55, 0.35)))
            for o, m in zip(objs[1:], saved):
                o.matrix_world = m
            bpy.context.view_layer.update()
        sheet = os.path.join(prev_dir, "contact_sheet.png")
        PB.contact_sheet(previews, sheet, tile=256, cols=2)
        report["previews"] = previews
        report["contact_sheet"] = sheet
        for o in scene.objects:
            o.hide_render = False
    # ---------------------------------------------------------------- FBX (each piece at its own pivot)
    vl = bpy.context.view_layer
    for kind, objs in objs_by_bird.items():
        for o in objs:
            for x in scene.objects:
                x.select_set(False)
            saved = o.location.copy()
            o.location = (0, 0, 0)
            o.select_set(True)
            vl.objects.active = o
            path = os.path.join(fbx_dir, o.name + ".fbx")
            try:
                EX._export(path, 0.01, embed=True)
            except Exception as exc:
                print("[export] embedded export failed (%s); retrying relative" % exc)
                EX._export(path, 0.01, embed=False)
            o.location = saved
            report["birds"][kind]["pieces"][o.name]["fbx"] = path
    # ---------------------------------------------------------------- save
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
    print("\n==== birds ====")
    for kind, e in report["birds"].items():
        print("%-7s length %.2f span %.2f" % (kind, e["length_studs"], e["wingspan_studs"]))
        for pn, pe in e["pieces"].items():
            print("   %-16s %4d tris  size %s  hinge %s" % (pn, pe["tris"], pe["size_studs"],
                                                          pe.get("hinge_offset_from_body_origin", "-")))
    print("report:", rpath)
    if failures:
        print("FAILURES:")
        for f in failures:
            print("  -", f)
        if not a.no_fail:
            sys.exit(1)

if __name__ == "__main__":
    main()
