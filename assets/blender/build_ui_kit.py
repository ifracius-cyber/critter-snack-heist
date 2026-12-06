"""Critter Snack Heist: 3D-rendered UI icon kit (PLAYBOOK 5, theme "Candy Shop").

    blender --background --factory-startup --python build_ui_kit.py -- --out <repo>/assets/ui
            [--props <repo>/assets/blender/out/critter_snack_props.blend] [--only a,b] [--samples 64]

Every icon is a small 3D scene rendered with Eevee on a transparent film from ONE fixed 3/4
camera direction with ONE light rig (warm key, cool fill, two rims, sky-gradient world), then
finished in numpy with the same sticker treatment: thin inverted-hull inner lines (Solidify,
flipped normals, #1A1A2E, backface culled), a 7 px outer outline (#1A1A2E at 512), an optional
soft colour halo and a soft drop shadow. Outputs straight-alpha RGBA PNGs:

    <out>/icons/512/<name>.png    512 x 512
    <out>/icons/256/<name>.png    256 x 256 (2x2 premultiplied box downscale)
    <out>/ui_kit_contact.png      every icon on mid-gray

Snack and prop icons reuse the baked PBR models in critter_snack_props.blend (build_prop_kit.py).
All motifs are original. No text, numerals, logos or question-mark boxes are rendered.
"""

import math
import os
import random
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

RES = 512
VIEW = Vector((0.55, -1.0, 0.62)).normalized()      # object -> camera, shared by every icon
FILL = 0.76                                         # object span as a fraction of the frame
OUTLINE_PX = 7
OUTLINE_HEX = "#1A1A2E"
SHADOW_HEX = "#0B0D18"

PINK, TEAL, ORANGE, SKY, YELLOW, GREEN, RED, PURPLE = (
    "#F25CA2", "#2EC4A6", "#FFA726", "#7EC8F2", "#FFD54A", "#3BD16F", "#E5484D", "#A04BFF")
GUM_COLORS = [PINK, TEAL, ORANGE, SKY, YELLOW, PURPLE]
GOLD = "#FFC94A"


# ============================================================ colour + materials

def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def lin4(h, mul=1.0):
    r, g, b = lin(hex_rgb(h))
    return (r * mul, g * mul, b * mul, 1.0)


_MATS = {}


def _set(node, name, value):
    try:
        node.inputs[name].default_value = value
    except (KeyError, TypeError, ValueError):
        pass


def material(key, color, rough=0.45, metal=0.0, coat=0.0, coat_rough=0.12, sheen=0.0, sss=0.0,
             emission=None, estrength=0.0, alpha=1.0, var=0.18, var_scale=5.0, bump=0.0,
             bump_scale=40.0, bump_kind="noise", pattern=None, color2=None, cull=False):
    """Cached Principled material. pattern: None | 'wood' | 'wicker' | 'fabric' | 'stripes'."""
    if key in _MATS:
        return _MATS[key]
    mat = bpy.data.materials.new("UI_" + key)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    tc = nodes.new("ShaderNodeTexCoord")
    _set(bsdf, "Metallic", metal)
    _set(bsdf, "Roughness", rough)
    _set(bsdf, "Coat Weight", coat)
    _set(bsdf, "Coat Roughness", coat_rough)
    _set(bsdf, "Sheen Weight", sheen)
    _set(bsdf, "Subsurface Weight", sss)
    if sss:
        _set(bsdf, "Subsurface Radius", Vector(lin(hex_rgb(color))) * 0.6 + Vector((0.2, 0.1, 0.1)))
        _set(bsdf, "Subsurface Scale", 0.05)
    if emission:
        _set(bsdf, "Emission Color", lin4(emission))
        _set(bsdf, "Emission Strength", estrength)
    c1 = lin4(color)
    c2 = lin4(color2) if color2 else tuple(v * (1.0 - var) ** 2.2 for v in c1[:3]) + (1.0,)

    def ramp(fac_socket, a, b, p0=0.3, p1=0.7):
        r = nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].position = p0
        r.color_ramp.elements[0].color = b
        r.color_ramp.elements[1].position = p1
        r.color_ramp.elements[1].color = a
        links.new(fac_socket, r.inputs["Fac"])
        return r

    height = None
    if pattern == "wood":
        w = nodes.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        try:
            w.bands_direction = "X"
        except TypeError:
            pass
        _set(w, "Scale", 4.5)
        _set(w, "Distortion", 3.5)
        _set(w, "Detail", 4.0)
        _set(w, "Detail Scale", 1.5)
        links.new(tc.outputs["Object"], w.inputs["Vector"])
        r = ramp(w.outputs["Fac"], c1, c2, 0.05, 0.95)
        links.new(r.outputs["Color"], bsdf.inputs["Base Color"])
        height = w.outputs["Fac"]
    elif pattern == "wicker":
        sep = nodes.new("ShaderNodeSeparateXYZ")
        links.new(tc.outputs["Object"], sep.inputs["Vector"])
        at = nodes.new("ShaderNodeMath")
        at.operation = "ARCTAN2"
        links.new(sep.outputs["Y"], at.inputs[0])
        links.new(sep.outputs["X"], at.inputs[1])
        comb = nodes.new("ShaderNodeCombineXYZ")
        mu = nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        mu.inputs[1].default_value = 0.55
        links.new(at.outputs[0], mu.inputs[0])
        links.new(mu.outputs[0], comb.inputs["X"])
        links.new(sep.outputs["Z"], comb.inputs["Y"])
        br = nodes.new("ShaderNodeTexBrick")
        _set(br, "Scale", 9.0)
        _set(br, "Mortar Size", 0.03)
        _set(br, "Mortar Smooth", 0.6)
        _set(br, "Color1", c1)
        _set(br, "Color2", tuple(v * 0.8 for v in c1[:3]) + (1.0,))
        _set(br, "Mortar", c2)
        br.offset = 0.5
        br.squash = 1.0
        _set(br, "Row Height", 0.12)
        _set(br, "Brick Width", 0.3)
        links.new(comb.outputs["Vector"], br.inputs["Vector"])
        links.new(br.outputs["Color"], bsdf.inputs["Base Color"])
        height = br.outputs["Fac"]
    elif pattern == "stripes":
        w = nodes.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        try:
            w.bands_direction = "DIAGONAL"
            w.wave_profile = "SIN"
        except TypeError:
            pass
        _set(w, "Scale", 2.2)
        _set(w, "Distortion", 0.0)
        links.new(tc.outputs["Object"], w.inputs["Vector"])
        r = ramp(w.outputs["Fac"], c1, c2, 0.47, 0.53)
        links.new(r.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        n = nodes.new("ShaderNodeTexNoise")
        _set(n, "Scale", var_scale)
        _set(n, "Detail", 5.0)
        _set(n, "Roughness", 0.55)
        links.new(tc.outputs["Object"], n.inputs["Vector"])
        r = ramp(n.outputs["Fac"], c1, c2, 0.3, 0.72)
        links.new(r.outputs["Color"], bsdf.inputs["Base Color"])
        # roughness breakup so highlights are not uniform
        rr = nodes.new("ShaderNodeMapRange")
        rr.inputs["To Min"].default_value = max(0.02, rough - 0.12)
        rr.inputs["To Max"].default_value = min(1.0, rough + 0.12)
        links.new(n.outputs["Fac"], rr.inputs["Value"])
        links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    if key.startswith("candy_"):
        vo = nodes.new("ShaderNodeTexVoronoi")
        _set(vo, "Scale", 170.0)
        links.new(tc.outputs["Object"], vo.inputs["Vector"])
        sp = nodes.new("ShaderNodeMapRange")
        sp.inputs["From Min"].default_value = 0.0
        sp.inputs["From Max"].default_value = 0.11
        sp.inputs["To Min"].default_value = 0.55
        sp.inputs["To Max"].default_value = 0.0
        links.new(vo.outputs["Distance"], sp.inputs["Value"])
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        links.new(sp.outputs["Result"], mix.inputs[0])
        links.new(bsdf.inputs["Base Color"].links[0].from_socket, mix.inputs[6])
        mix.inputs[7].default_value = (1.0, 0.97, 0.95, 1.0)
        links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    if bump:
        if pattern == "fabric":
            hb = nodes.new("ShaderNodeTexWave")
            _set(hb, "Scale", bump_scale)
            _set(hb, "Distortion", 1.5)
        elif bump_kind == "voronoi":
            hb = nodes.new("ShaderNodeTexVoronoi")
            _set(hb, "Scale", bump_scale)
        else:
            hb = nodes.new("ShaderNodeTexNoise")
            _set(hb, "Scale", bump_scale)
            _set(hb, "Detail", 6.0)
        links.new(tc.outputs["Object"], hb.inputs["Vector"])
        height = hb.outputs[0] if bump_kind != "voronoi" else hb.outputs["Distance"]
    if height is not None:
        bp = nodes.new("ShaderNodeBump")
        _set(bp, "Strength", bump if bump else 0.25)
        _set(bp, "Distance", 0.02)
        links.new(height, bp.inputs["Height"])
        links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    if alpha < 1.0:
        _set(bsdf, "Alpha", alpha)
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(mat, attr, val)
            except (AttributeError, TypeError):
                pass
    mat.use_backface_culling = cull
    _MATS[key] = mat
    return mat


def candy(h):
    return material("candy_" + h, h, rough=0.42, coat=0.7, coat_rough=0.2, sss=0.25, var=0.22,
                    var_scale=3.0, bump=0.12, bump_scale=420.0, bump_kind="voronoi", sheen=0.35)


def gold():
    return material("gold", GOLD, rough=0.24, metal=1.0, var=0.25, var_scale=6.0, bump=0.05, bump_scale=60)


def wood(key="wood", c1="#B4743F", c2="#7E4A26"):
    return material(key, c1, rough=0.58, color2=c2, pattern="wood", bump=0.25)


def outline_mat():
    m = material("outline", OUTLINE_HEX, rough=1.0, emission=OUTLINE_HEX, estrength=1.0, var=0.0, cull=True)
    try:
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
    except KeyError:
        pass
    return m


# ============================================================ geometry

COLL = None


def _obj(name, bm, mat, smooth=True, subsurf=0, bevel=0.0, bevel_seg=3, harden=False):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if bevel:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = bevel_seg
        m.limit_method = "ANGLE"
        try:
            m.harden_normals = harden
        except AttributeError:
            pass
    if subsurf:
        m = ob.modifiers.new("subsurf", "SUBSURF")
        m.levels = subsurf
        m.render_levels = subsurf
    return ob


def xf(ob, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), order="XYZ"):
    """Bake scale, rotation (radians, Euler) and location into the mesh."""
    from mathutils import Euler
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    m = Matrix.Translation(Vector(loc)) @ Euler(rot, order).to_matrix().to_4x4() @ Matrix.Diagonal(Vector(scale)).to_4x4()
    ob.data.transform(m)
    ob.data.update()
    return ob


def group(objs, m):
    for ob in objs:
        if ob.type == "MESH" and ob.data.users == 1:
            ob.data.transform(m)
        else:
            ob.matrix_world = m @ ob.matrix_world
    return objs


def rot_m(rx=0.0, ry=0.0, rz=0.0, loc=(0, 0, 0)):
    from mathutils import Euler
    return Matrix.Translation(Vector(loc)) @ Euler((rx, ry, rz), "XYZ").to_matrix().to_4x4()


def face_cam(tilt_deg, roll_deg=0.0, extra_yaw=0.0):
    """Rotation that tips a part's +Z up-vector toward the camera by tilt_deg."""
    yaw = math.atan2(VIEW.x, -VIEW.y) + math.radians(extra_yaw)
    return (Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.radians(tilt_deg), 4, "X")
            @ Matrix.Rotation(math.radians(roll_deg), 4, "Z"))


def lathe(name, prof, mat, seg=48, rmod=None, subsurf=1, closed_loop=False, smooth=True):
    bm = bmesh.new()
    rings = []
    angs = [2 * math.pi * j / seg for j in range(seg)]
    for i, (r, z) in enumerate(prof):
        if r < 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            ring = []
            for a in angs:
                rr = r * (rmod(i, a, z) if rmod else 1.0)
                ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
            rings.append(ring)
    pairs = list(range(len(rings) - 1))
    if closed_loop:
        pairs.append(-1)
    for i in pairs:
        a, b = rings[i], rings[i + 1] if i >= 0 else rings[0]
        if len(a) == 1 and len(b) == 1:
            continue
        for j in range(seg):
            jn = (j + 1) % seg
            if len(a) == 1:
                bm.faces.new((a[0], b[jn], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[j], a[jn], b[0]))
            else:
                bm.faces.new((a[j], a[jn], b[jn], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat, smooth=smooth, subsurf=subsurf)


def rbox(name, size, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.04, seg=4):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    ob = _obj(name, bm, mat, smooth=True, bevel=bevel, bevel_seg=seg, harden=True)
    return xf(ob, loc, rot, size)


def sphere(name, r, mat, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), seg=32, rings=16, subsurf=0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    ob = _obj(name, bm, mat, subsurf=subsurf)
    return xf(ob, loc, rot, scale)


def ico(name, r, mat, subdiv=2, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    return bm


def cone(name, r1, r2, h, mat, seg=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    return _obj(name, bm, mat)


def prism(name, poly, depth, mat, bevel=0.03, seg=4):
    """poly: list of (x, y) CCW; extruded along +Z from 0 to depth."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0.0)) for x, y in poly]
    f = bm.faces.new(vs)
    ret = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, depth))
    bmesh.ops.triangulate(bm, faces=[fc for fc in bm.faces if len(fc.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat, smooth=True, bevel=bevel, bevel_seg=seg, harden=True)


def tube(name, pts, radius, mat, seg=14, flat=1.0, taper=None, closed=False, caps=True):
    """Sweep a circle (or ellipse, flat = y/x ratio) along pts (list of 3-tuples)."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tans = []
    for i in range(n):
        if closed:
            t = pts[(i + 1) % n] - pts[i - 1]
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        tans.append(t.normalized())
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = tans[0].cross(ref).normalized()
    bm = bmesh.new()
    rings = []
    for i in range(n):
        t = tans[i]
        nrm = (nrm - t * nrm.dot(t)).normalized()
        bi = t.cross(nrm)
        r = radius * (taper(i / max(n - 1, 1)) if taper else 1.0)
        ring = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            ring.append(bm.verts.new(pts[i] + nrm * math.cos(a) * r + bi * math.sin(a) * r * flat))
        rings.append(ring)
    last = n if closed else n - 1
    for i in range(last):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(seg):
            jn = (j + 1) % seg
            bm.faces.new((a[j], a[jn], b[jn], b[j]))
    if caps and not closed:
        for ring, p in ((rings[0], pts[0]), (rings[-1], pts[-1])):
            c = bm.verts.new(p)
            for j in range(seg):
                bm.faces.new((ring[j], ring[(j + 1) % seg], c))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat)


def circle_pts(r, n=48, a0=0.0, a1=2 * math.pi, plane="XY", center=(0, 0, 0)):
    out = []
    for i in range(n):
        a = a0 + (a1 - a0) * i / (n - 1 if a1 - a0 < 2 * math.pi - 1e-6 else n)
        x, y = r * math.cos(a), r * math.sin(a)
        p = {"XY": (x, y, 0), "XZ": (x, 0, y), "YZ": (0, x, y)}[plane]
        out.append(tuple(c + d for c, d in zip(center, p)))
    return out


def star_poly(points, r_out, r_in, rot=math.pi / 2):
    out = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + math.pi * i / points
        out.append((r * math.cos(a), r * math.sin(a)))
    return out


# ============================================================ reusable parts

def sparkle(loc, size, color="#FFE27A"):
    m = material("sparkle_" + color, color, rough=0.3, emission=color, estrength=1.1, var=0.0)
    ob = prism("sparkle", star_poly(4, 1.0, 0.24), 0.1, m, bevel=0.03, seg=2)
    xf(ob, (0, 0, 0), (0, 0, 0), size)
    ob.data.transform(Matrix.Translation((0, 0, -0.05 * size)))
    ob.location = loc
    c = ob.constraints.new("DAMPED_TRACK")
    c.target = bpy.context.scene.camera
    c.track_axis = "TRACK_Z"
    ob["no_outline"] = False
    return ob


def gumdrop(loc, s, color, tilt=(0.0, 0.0), yaw=0.0):
    prof = [(0, 0), (0.47, 0), (0.53, 0.02), (0.56, 0.07), (0.54, 0.14), (0.47, 0.27), (0.39, 0.39),
            (0.29, 0.49), (0.18, 0.56), (0.08, 0.59), (0, 0.6)]
    prof = [(r * s, z * s) for r, z in prof]
    ob = lathe("gumdrop", prof, candy(color), seg=40, subsurf=1)
    ob.data.transform(rot_m(tilt[0], tilt[1], yaw, loc))
    return ob


def heap(center, r, h, n, s, seed, colors=GUM_COLORS):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        t = (i + 0.5) / n
        d = r * math.sqrt(t)
        a = i * 2.39996 + rnd.uniform(-0.2, 0.2)
        x, y = center[0] + d * math.cos(a), center[1] + d * math.sin(a)
        z = center[2] + h * (1.0 - (d / r) ** 2) - s * 0.25
        lean = 0.55 * (d / r) + rnd.uniform(0.0, 0.25)
        out.append(gumdrop((x, y, z), s * rnd.uniform(0.88, 1.08), colors[(i * 7 + seed) % len(colors)]))
        # lean outward: rotate around axis perpendicular to radial direction
        ob = out[-1]
        ob.data.transform(Matrix.Translation((-x, -y, -z)))
        axis = Vector((-math.sin(a), math.cos(a), 0.0))
        ob.data.transform(Matrix.Translation((x, y, z)) @ Matrix.Rotation(lean, 4, axis)
                          @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z"))
    # top one sits upright
    out.append(gumdrop((center[0], center[1], center[2] + h - s * 0.2), s * 1.05, colors[seed % len(colors)]))
    return out


def chunk(loc, size, seed, chips=True, glow=0.0):
    """Broken cookie fragment: jagged outline, baked thickness, domed top, chocolate chips."""
    rnd = random.Random(seed)
    n = 11
    poly = []
    for k in range(n):
        a = 2 * math.pi * k / n + rnd.uniform(-0.12, 0.12)
        r = size * rnd.uniform(0.72, 1.08)
        poly.append((r * math.cos(a), r * math.sin(a)))
    th = size * 0.42
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0.0)) for x, y in poly]
    f = bm.faces.new(vs)
    ret = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, th))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges], cuts=2, use_grid_fill=True)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y) / size
        if v.co.z > th * 0.5:
            v.co.z += th * 0.35 * max(0.0, 1.0 - d * d) + rnd.uniform(-0.04, 0.04) * size
        v.co.x += rnd.uniform(-0.03, 0.03) * size
        v.co.y += rnd.uniform(-0.03, 0.03) * size
    em = "#FF9F43" if glow else None
    m = material("cookie%s" % ("_glow" if glow else ""), "#E8A85A", rough=0.75, color2="#A8622A",
                 var_scale=6.0, var=0.3, bump=0.55, bump_scale=34.0, emission=em, estrength=glow)
    ob = _obj("chunk", bm, m, subsurf=1)
    mm = rot_m(rnd.uniform(-0.45, 0.45), rnd.uniform(-0.45, 0.45), rnd.uniform(0, 6.3), loc) @ Matrix.Translation((0, 0, -th * 0.5))
    ob.data.transform(mm)
    out = [ob]
    if chips:
        cm = material("chip", "#4A2614", rough=0.3, coat=0.5, var=0.2)
        for k in range(rnd.randint(2, 3)):
            a = rnd.uniform(0, 6.28)
            d = rnd.uniform(0.1, 0.55) * size
            p = Vector((d * math.cos(a), d * math.sin(a), th * 0.5 + th * 0.3 * (1 - (d / size) ** 2)))
            c = sphere("chip", size * 0.17, cm, (0, 0, 0), (1, 1, 0.75), seg=12, rings=8)
            c.data.transform(mm @ Matrix.Translation(p))
            out.append(c)
    return out


def crumb_pile(off=(0, 0, 0), s=1.0, glow=0.0):
    spots = [(-0.36, 0.06, 0.12, 0.3), (0.32, 0.12, 0.12, 0.32), (0.0, -0.32, 0.12, 0.3), (0.05, 0.36, 0.1, 0.28),
             (-0.32, -0.3, 0.1, 0.22), (0.4, -0.26, 0.1, 0.22), (-0.1, 0.05, 0.36, 0.3), (0.2, -0.06, 0.34, 0.26),
             (0.04, 0.0, 0.58, 0.24)]
    out = []
    for i, (x, y, z, r) in enumerate(spots):
        out += chunk((off[0] + x * s, off[1] + y * s, off[2] + z * s), r * s, 11 + i, glow=glow)
    return out


def coin(face_hex, s=1.0, rim=None):
    """Gold-rimmed token lying in XY, face up (+Z), radius 0.56 s."""
    rim = rim or gold()
    prof = [(0, 0), (0.5, 0), (0.55, 0.03), (0.56, 0.1), (0.55, 0.17), (0.5, 0.2), (0.46, 0.185), (0.44, 0.16), (0, 0.16)]
    a = lathe("coin_rim", [(r * s, z * s) for r, z in prof], rim, seg=56)
    face = material("coinface_" + face_hex, face_hex, rough=0.3, coat=0.8, var=0.25, var_scale=3)
    b = lathe("coin_face", [(0, 0.15 * s), (0.45 * s, 0.15 * s), (0.45 * s, 0.17 * s), (0, 0.172 * s)], face, seg=56, subsurf=0)
    return [a, b]


def bottle_cap(color, s=1.0):
    prof = [(0.0, 0.02), (0.4, 0.02), (0.44, 0.0), (0.475, 0.02), (0.48, 0.16), (0.47, 0.22), (0.44, 0.27),
            (0.38, 0.3), (0.0, 0.31)]
    m = material("cap_" + color, color, rough=0.26, metal=0.8, coat=0.6, var=0.2, var_scale=4)

    def crimp(i, a, z):
        return 1.0 + 0.055 * max(0.0, math.cos(21 * a)) ** 0.6 if z < 0.2 else 1.0
    cap = lathe("cap", [(r * s, z * s) for r, z in prof], m, seg=126, rmod=crimp, subsurf=1)
    st = prism("cap_star", star_poly(5, 0.24 * s, 0.11 * s), 0.035 * s, gold(), bevel=0.012 * s, seg=3)
    st.data.transform(Matrix.Translation((0, 0, 0.3 * s)))
    return [cap, st]


def jar(glow=0.0, s=1.0):
    prof = [(0, 0), (0.38, 0), (0.44, 0.04), (0.46, 0.12), (0.46, 0.6), (0.42, 0.72), (0.34, 0.78), (0.34, 0.84), (0, 0.84)]
    glass = material("glass", "#DDF3FF", rough=0.06, coat=1.0, alpha=0.22, var=0.0)
    j = lathe("jar", [(r * s, z * s) for r, z in prof], glass, seg=56)
    j["no_outline"] = True
    lid = lathe("jar_lid", [(r * s, z * s) for r, z in
                            [(0, 0.8), (0.38, 0.8), (0.4, 0.83), (0.4, 0.95), (0.37, 0.98), (0, 0.99)]],
                gold(), seg=56, rmod=lambda i, a, z: 1.0 + 0.02 * math.cos(24 * a))
    knob = sphere("jar_knob", 0.09 * s, wood("wood_knob", "#C98A4B", "#8A5428"), (0, 0, 1.02 * s), (1, 1, 0.7))
    out = [j, lid, knob]
    rnd = random.Random(5)
    for i in range(26):
        a = rnd.uniform(0, 6.28)
        d = rnd.uniform(0, 0.28) * s
        z = (0.1 + (i / 26.0) * 0.5) * s
        out += chunk((d * math.cos(a), d * math.sin(a), z), 0.14 * s, 40 + i, chips=(i % 3 == 0), glow=glow)
    return out


def wheel(loc, r, tire_hex="#2B2B3A", hub=None, axis="Y"):
    tm = material("tire_" + tire_hex, tire_hex, rough=0.6, var=0.15, bump=0.2, bump_scale=30)
    t = tube("tire", circle_pts(r * 0.78, 40), r * 0.22, tm, seg=16, closed=True)
    h = lathe("hub", [(0, -0.07 * r), (0.62 * r, -0.07 * r), (0.62 * r, 0.07 * r), (0.3 * r, 0.11 * r), (0, 0.12 * r)],
              hub or gold(), seg=32)
    m = Matrix.Translation(loc) @ (Matrix.Rotation(math.pi / 2, 4, "X") if axis == "Y" else Matrix.Rotation(math.pi / 2, 4, "Y"))
    return group([t, h], m)


# ============================================================ icon builders

def icon_currency_crumbs():
    out = crumb_pile()
    out += [sparkle((0.42, -0.2, 0.78), 0.16), sparkle((-0.5, -0.1, 0.5), 0.1)]
    return out


def icon_currency_gumdrops():
    out = [gumdrop((-0.34, 0.2, 0), 0.78, PINK, (0.0, -0.12)),
           gumdrop((0.34, 0.24, 0), 0.72, TEAL, (0.0, 0.12)),
           gumdrop((0.02, -0.3, 0), 0.82, ORANGE, (0.08, 0.0))]
    out += [sparkle((0.45, -0.25, 0.75), 0.15), sparkle((-0.55, -0.15, 0.55), 0.09)]
    return out


def icon_currency_shinycaps():
    out = []
    a = bottle_cap(SKY, 0.85)
    group(a, rot_m(0.0, 0.0, 0.3, (-0.42, 0.28, 0.0)))
    b = bottle_cap("#FF6B5B", 0.85)
    group(b, rot_m(0.0, 0.0, 1.0, (0.4, 0.32, 0.0)))
    c = bottle_cap(GOLD, 0.85)
    group(c, Matrix.Translation((0.12, -0.22, 0.36)) @ face_cam(50.0, 0.0, 0.0) @ Matrix.Translation((0, 0, -0.15)))
    out += a + b + c
    out += [sparkle((0.62, -0.2, 0.95), 0.14), sparkle((-0.55, 0.0, 0.55), 0.09)]
    return out


def icon_paw_xp():
    parts = coin(TEAL)
    glowm = material("paw_glow", "#DFFFF6", rough=0.35, emission="#9FFFE6", estrength=2.5, var=0.0)
    parts.append(sphere("paw_pad", 0.17, glowm, (0, -0.07, 0.17), (1.0, 0.85, 0.32)))
    for ang, d in ((-52, 0.24), (-18, 0.27), (18, 0.27), (52, 0.24)):
        a = math.radians(90 + ang)
        parts.append(sphere("paw_toe", 0.068, glowm, (d * math.cos(a), d * math.sin(a) - 0.04, 0.17), (1, 1.15, 0.36)))
    group(parts, Matrix.Translation((0, 0, 0.5)) @ face_cam(62.0))
    parts += [sparkle((0.55, -0.3, 1.05), 0.13, "#C9FFF2"), sparkle((-0.55, -0.2, 0.3), 0.09, "#C9FFF2"),
              sparkle((0.62, -0.1, 0.2), 0.07, "#C9FFF2")]
    return parts


def icon_pack_handful():
    pos = [(-0.3, 0.1, 0, PINK, 0.0), (0.28, 0.15, 0, TEAL, 0.2), (0.0, -0.28, 0, ORANGE, -0.1),
           (-0.02, 0.12, 0.3, YELLOW, 0.3), (0.38, -0.25, 0.0, SKY, 0.15)]
    out = []
    for x, y, z, c, t in pos:
        out.append(gumdrop((x, y, z), 0.5, c, (t, -t * 0.6)))
    out.append(sparkle((0.45, -0.2, 0.62), 0.12))
    return out


def icon_pack_pouch():
    fab = material("pouch", "#8E4FC4", rough=0.75, sheen=1.0, var=0.25, var_scale=4.0, bump=0.18, bump_scale=90.0,
                   pattern="fabric", color2="#5E2E8C")

    def pleat(i, a, z):
        return 1.0 + (0.06 * math.sin(9 * a) if z > 0.62 else 0.015 * math.sin(5 * a + z * 6))
    prof = [(0, 0), (0.36, 0), (0.5, 0.07), (0.57, 0.24), (0.56, 0.44), (0.45, 0.62), (0.27, 0.74), (0.21, 0.79),
            (0.26, 0.86), (0.34, 0.93), (0.36, 0.97), (0.31, 0.95)]
    p = lathe("pouch", prof, fab, seg=72, rmod=pleat)
    rope = material("rope", "#F2C14E", rough=0.55, sheen=0.5, var=0.25, bump=0.4, bump_scale=60)
    out = [p, tube("tie", circle_pts(0.235, 40), 0.035, rope, closed=True)]
    out[-1].data.transform(Matrix.Translation((0, 0, 0.79)))
    out.append(tube("tie_tail", [(0.2, -0.13, 0.79), (0.3, -0.2, 0.7), (0.33, -0.24, 0.56), (0.3, -0.25, 0.46)], 0.03, rope,
                    taper=lambda t: 1.0 - 0.3 * t))
    out.append(sphere("tie_knot", 0.06, rope, (0.21, -0.14, 0.79)))
    out += heap((0, 0, 0.83), 0.26, 0.1, 5, 0.27, 3)
    out += [gumdrop((0.55, -0.32, 0), 0.32, PINK, (0.1, 0.3)), gumdrop((-0.5, -0.3, 0), 0.3, TEAL, (-0.2, 0.1))]
    out.append(sparkle((0.5, -0.3, 1.1), 0.12))
    return out


def icon_pack_basket():
    wick = material("wicker", "#D3A05C", rough=0.7, color2="#6B4220", pattern="wicker", bump=0.4)
    prof = [(0, 0.0), (0.4, 0.0), (0.53, 0.08), (0.62, 0.26), (0.66, 0.44), (0.62, 0.44), (0.57, 0.27), (0.48, 0.12), (0, 0.1)]
    out = [lathe("basket", prof, wick, seg=64, subsurf=1)]
    rim = material("wicker_rim", "#B07A3E", rough=0.7, color2="#6B4220", var=0.3, bump=0.6, bump_scale=40)
    out.append(tube("basket_rim", circle_pts(0.64, 64), 0.05, rim, closed=True))
    out[-1].data.transform(Matrix.Translation((0, 0, 0.45)))
    hp = [(0.6 * math.cos(t), 0.0, 0.45 + 0.62 * math.sin(t)) for t in [math.pi * i / 30 for i in range(31)]]
    h = tube("handle", hp, 0.04, rim)
    h.data.transform(Matrix.Rotation(math.radians(-62), 4, "Z"))
    out.append(h)
    out += heap((0, 0, 0.4), 0.55, 0.22, 14, 0.27, 5)
    out.append(gumdrop((0.6, -0.42, 0), 0.28, YELLOW, (0.2, 0.2)))
    out.append(sparkle((-0.55, -0.3, 0.95), 0.12))
    return out


def icon_pack_crate():
    out = []
    wa = wood("crate_a", "#C88A50", "#7A4A24")
    wb = wood("crate_b", "#B97A42", "#6A3C1C")
    W, D, H = 1.1, 0.86, 0.62
    for k, z in enumerate((0.11, 0.32, 0.53)):
        out.append(rbox("plank", (W - 0.1, 0.06, 0.18), wa if k % 2 == 0 else wb, (0, -D / 2, z), bevel=0.018, seg=2))
        out.append(rbox("plank", (W - 0.1, 0.06, 0.18), wb, (0, D / 2, z), bevel=0.018, seg=2))
        out.append(rbox("plank", (0.06, D - 0.1, 0.18), wb if k % 2 == 0 else wa, (-W / 2, 0, z), bevel=0.018, seg=2))
        out.append(rbox("plank", (0.06, D - 0.1, 0.18), wa, (W / 2, 0, z), bevel=0.018, seg=2))
    dark = wood("crate_dark", "#8A5A30", "#4E2C14")
    for sx in (-1, 1):
        for sy in (-1, 1):
            out.append(rbox("post", (0.12, 0.12, H + 0.04), dark, (sx * W / 2, sy * D / 2, (H + 0.04) / 2), bevel=0.02, seg=2))
    brace = rbox("brace", (math.hypot(W - 0.1, H - 0.1), 0.05, 0.11), dark, (0, -D / 2 - 0.045, H / 2),
                 (0, -math.atan2(H - 0.12, W - 0.1), 0), bevel=0.015, seg=2)
    out.append(brace)
    nail = material("nail", "#9AA3AD", rough=0.3, metal=1.0, var=0.1)
    for sx in (-1, 1):
        for z in (0.11, 0.32, 0.53):
            out.append(sphere("nail", 0.018, nail, (sx * (W / 2 - 0.12), -D / 2 - 0.032, z), (1, 0.5, 1), seg=10, rings=6))
    out.append(rbox("crate_fill", (W - 0.1, D - 0.1, 0.45), dark, (0, 0, 0.3), bevel=0.0, seg=1))
    out += heap((0, 0, 0.6), 0.58, 0.28, 22, 0.27, 7)
    out += [gumdrop((0.75, -0.55, 0), 0.27, PINK, (0.3, 0.1)), gumdrop((-0.72, -0.5, 0), 0.25, ORANGE, (0.1, -0.3))]
    out.append(sparkle((0.62, -0.4, 1.12), 0.13))
    return out


def icon_pack_wagon():
    paint = material("wagon_red", RED, rough=0.32, coat=0.5, color2="#B8323A", var=0.2, bump=0.08, bump_scale=8)
    trim = material("wagon_trim", "#FFF1D6", rough=0.45, var=0.08)
    L, Wd, Hh, z0 = 1.3, 0.8, 0.3, 0.36
    out = [rbox("bed", (L, Wd, 0.07), paint, (0, 0, z0), bevel=0.025),
           rbox("side", (L, 0.07, Hh), paint, (0, -Wd / 2, z0 + Hh / 2), bevel=0.025),
           rbox("side", (L, 0.07, Hh), paint, (0, Wd / 2, z0 + Hh / 2), bevel=0.025),
           rbox("side", (0.07, Wd, Hh), paint, (-L / 2, 0, z0 + Hh / 2), bevel=0.025),
           rbox("side", (0.07, Wd, Hh), paint, (L / 2, 0, z0 + Hh / 2), bevel=0.025)]
    for y in (-Wd / 2, Wd / 2):
        out.append(rbox("trim", (L + 0.06, 0.1, 0.05), trim, (0, y, z0 + Hh), bevel=0.02))
    for x in (-L / 2, L / 2):
        out.append(rbox("trim", (0.1, Wd + 0.06, 0.05), trim, (x, 0, z0 + Hh), bevel=0.02))
    for x in (-0.42, 0.42):
        for y in (-0.44, 0.44):
            out += wheel(Vector((x, y, 0.22)), 0.22, hub=material("hub_teal", TEAL, rough=0.3, coat=0.6, var=0.15))
    metal = material("steel", "#AEB6C2", rough=0.3, metal=1.0, var=0.15)
    out.append(tube("tongue", [(L / 2, 0, 0.36), (L / 2 + 0.25, -0.05, 0.42), (L / 2 + 0.42, -0.12, 0.62),
                               (L / 2 + 0.48, -0.15, 0.8)], 0.035, metal))
    out.append(tube("grip", [(L / 2 + 0.48, -0.32, 0.8), (L / 2 + 0.48, 0.02, 0.8)], 0.055, material("grip", "#2B2B3A", rough=0.5, var=0.1)))
    out += heap((0, 0, 0.62), 0.66, 0.32, 30, 0.27, 9)
    out.append(sparkle((-0.6, -0.4, 1.12), 0.13))
    return out


def icon_pack_trove():
    wd = wood("chest", "#A8653A", "#74401F")
    gm = gold()
    W, D, H = 1.2, 0.78, 0.52
    out = [rbox("chest_base", (W, D, H), wd, (0, 0, H / 2), bevel=0.05)]
    for x in (-0.38, 0.38):
        out.append(rbox("band", (0.12, D + 0.04, H + 0.03), gm, (x, 0, H / 2), bevel=0.02))
    for sx in (-1, 1):
        out.append(rbox("corner", (0.06, D + 0.05, H + 0.04), gm, (sx * (W / 2 - 0.02), 0, H / 2), bevel=0.02))
    out.append(rbox("lock", (0.2, 0.06, 0.24), gm, (0, -D / 2 - 0.02, H - 0.1), bevel=0.03))
    out.append(sphere("keyhole", 0.03, material("keyhole", "#1A1A2E", rough=0.8, var=0.0), (0, -D / 2 - 0.055, H - 0.1), (1, 0.4, 1.3)))
    # lid: half cylinder along X, then opened back about the hinge
    R = D / 2
    bm = bmesh.new()
    n = 24
    prof = [(R * math.cos(math.pi * i / n), R * math.sin(math.pi * i / n)) for i in range(n + 1)]
    left = [bm.verts.new((-W / 2, y, z)) for y, z in prof]
    right = [bm.verts.new((W / 2, y, z)) for y, z in prof]
    for i in range(n):
        bm.faces.new((left[i], left[i + 1], right[i + 1], right[i]))
    bm.faces.new(list(reversed(left)))
    bm.faces.new(right)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lid = _obj("lid", bm, wd, bevel=0.03, bevel_seg=3, harden=True)
    lid_parts = [lid]
    for x in (-0.38, 0.38):
        lid_parts.append(tube("lid_band", [(x, R * 1.03 * math.cos(math.pi * i / 20), R * 1.03 * math.sin(math.pi * i / 20))
                                           for i in range(21)], 0.045, gm, flat=1.0))
    hinge = Vector((0, D / 2, H))
    m = Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(-102), 4, "X") @ Matrix.Translation(-hinge) @ Matrix.Translation((0, 0, H))
    group(lid_parts, m)
    out += lid_parts
    em = material("trove_glow", "#FFE7A0", rough=0.5, emission="#FFC94A", estrength=3.0, var=0.0)
    out.append(rbox("glow", (W - 0.12, D - 0.12, 0.04), em, (0, 0, H - 0.08), bevel=0.0, seg=1))
    out += heap((0, -0.02, H - 0.05), 0.5, 0.3, 22, 0.25, 11)
    gem_p = material("gem_pink", PINK, rough=0.05, coat=1.0, emission=PINK, estrength=0.4, var=0.1)
    gem_t = material("gem_teal", TEAL, rough=0.05, coat=1.0, emission=TEAL, estrength=0.4, var=0.1)
    for loc, gm2 in (((0.38, -0.1, H + 0.22), gem_p), ((-0.36, -0.12, H + 0.2), gem_t)):
        bmg = ico("gem", 0.09, None, subdiv=1)
        g = _obj("gem", bmg, gm2, smooth=False)
        xf(g, loc, (0.3, 0.2, 0.0), (1, 1, 1.3))
        out.append(g)
    pl = bpy.data.lights.new("trove_light", "POINT")
    pl.energy = 60.0
    pl.color = (1.0, 0.8, 0.45)
    pl.shadow_soft_size = 0.3
    lo = bpy.data.objects.new("trove_light", pl)
    lo.location = (0, -0.3, H + 0.7)
    COLL.objects.link(lo)
    out.append(lo)
    out += [sparkle((0.62, -0.4, 1.18), 0.14), sparkle((-0.68, -0.3, 0.85), 0.09)]
    return out


def icon_pass_crumbmult():
    out = crumb_pile((-0.15, 0.1, 0), 1.0)
    badge = coin(GREEN, 0.75)
    arrow = [(-0.09, -0.2), (0.09, -0.2), (0.09, 0.02), (0.2, 0.02), (0.0, 0.24), (-0.2, 0.02), (-0.09, 0.02)]
    a = prism("arrow", arrow, 0.06, material("white_glossy", "#FFFFFF", rough=0.25, coat=0.6, var=0.05), bevel=0.02, seg=3)
    a.data.transform(Matrix.Translation((0, 0, 0.125)))
    badge.append(a)
    group(badge, Matrix.Translation((0.48, -0.42, 0.42)) @ face_cam(70.0, -8.0))
    out += badge
    out.append(sparkle((0.9, -0.3, 0.95), 0.12))
    return out


def icon_pass_denmult():
    out = jar(glow=0.7)
    pl = bpy.data.lights.new("jar_light", "POINT")
    pl.energy = 40.0
    pl.color = (1.0, 0.75, 0.4)
    pl.shadow_soft_size = 0.2
    lo = bpy.data.objects.new("jar_light", pl)
    lo.location = (0, 0, 0.4)
    COLL.objects.link(lo)
    out.append(lo)
    out += [sparkle((0.5, -0.2, 1.0), 0.14), sparkle((-0.55, -0.1, 0.7), 0.1), sparkle((0.55, -0.1, 0.3), 0.08)]
    return out


def icon_pass_autopilot():
    out = jar(glow=0.0)
    am = material("loop_mint", TEAL, rough=0.28, coat=0.7, var=0.18)
    tilt = Matrix.Translation((0, 0, 0.48)) @ Matrix.Rotation(math.radians(-14), 4, "X") @ Matrix.Rotation(math.radians(8), 4, "Y")
    for a0 in (0.35, math.pi + 0.35):
        pts = circle_pts(0.68, 30, a0, a0 + math.radians(135))
        t = tube("loop", pts, 0.05, am, flat=0.6)
        end = Vector(pts[-1])
        tang = (Vector(pts[-1]) - Vector(pts[-2])).normalized()
        c = cone("loop_head", 0.12, 0.0, 0.2, am, seg=24)
        c.data.transform(Matrix.Translation(end + tang * 0.08) @ tang.to_track_quat("Z", "Y").to_matrix().to_4x4()
                         @ Matrix.Diagonal((1, 0.6, 1, 1)))
        out += group([t, c], tilt)
    out.append(sparkle((0.62, -0.3, 1.05), 0.12))
    return out


def icon_pass_backpack():
    canvas = material("pack_canvas", ORANGE, rough=0.7, sheen=0.6, var=0.22, var_scale=3.0, bump=0.12, bump_scale=120,
                      pattern="fabric", color2="#E07A12")
    flapm = material("pack_flap", "#F28C1C", rough=0.7, sheen=0.6, var=0.2, bump=0.12, bump_scale=120, pattern="fabric",
                     color2="#C9620C")
    leather = material("leather", "#7A4426", rough=0.45, coat=0.3, var=0.25, bump=0.15, bump_scale=50)
    pocketm = material("pack_pocket", TEAL, rough=0.65, sheen=0.6, var=0.2, bump=0.12, bump_scale=120, pattern="fabric",
                       color2="#1E9C84")
    gm = gold()
    out = [rbox("pack_body", (0.92, 0.58, 1.0), canvas, (0, 0, 0.52), bevel=0.24, seg=6),
           rbox("pack_flap", (0.96, 0.64, 0.24), flapm, (0, -0.02, 0.98), (0.12, 0, 0), bevel=0.11, seg=5),
           rbox("pack_pocket", (0.66, 0.2, 0.42), pocketm, (0, -0.3, 0.33), bevel=0.09, seg=5)]
    for x in (-0.24, 0.24):
        out.append(rbox("strap", (0.09, 0.04, 0.46), leather, (x, -0.36, 0.84), (0.25, 0, 0), bevel=0.015, seg=2))
        out.append(rbox("buckle", (0.15, 0.05, 0.1), gm, (x, -0.43, 0.66), (0.25, 0, 0), bevel=0.02, seg=2))
    out.append(rbox("pocket_band", (0.68, 0.22, 0.06), leather, (0, -0.3, 0.52), bevel=0.02, seg=2))
    out.append(tube("pack_handle", [(-0.16, 0, 1.08), (-0.14, 0, 1.24), (0.0, 0, 1.3), (0.14, 0, 1.24), (0.16, 0, 1.08)],
                    0.035, leather))
    group(out, Matrix.Rotation(math.radians(-14), 4, "Z"))
    out.append(sparkle((0.6, -0.4, 1.25), 0.12))
    return out


def icon_pass_vip():
    gm = gold()
    out = [lathe("crown_band", [(0.42, 0.0), (0.5, 0.0), (0.53, 0.04), (0.53, 0.22), (0.5, 0.27), (0.42, 0.27)], gm,
                 seg=64, closed_loop=True)]
    vel = material("velvet", "#7A2E9C", rough=0.8, sheen=1.0, var=0.25, bump=0.1, bump_scale=60)
    out.append(sphere("cushion", 0.45, vel, (0, 0, 0.18), (1, 1, 0.6)))
    gp = material("gem_pink", PINK, rough=0.05, coat=1.0, emission=PINK, estrength=0.4, var=0.1)
    gt = material("gem_teal", TEAL, rough=0.05, coat=1.0, emission=TEAL, estrength=0.4, var=0.1)
    for i in range(5):
        a = 2 * math.pi * i / 5 + math.atan2(-VIEW.y, -VIEW.x) * 0 - math.pi / 2 + math.atan2(VIEW.x, -VIEW.y)
        d = Vector((math.cos(a), math.sin(a), 0))
        sp = cone("spike", 0.12, 0.03, 0.36, gm, seg=24)
        sp.data.transform(Matrix.Translation(d * 0.47 + Vector((0, 0, 0.42))) @ Matrix.Rotation(0.18, 4, Vector((-d.y, d.x, 0))))
        out.append(sp)
        out.append(sphere("spike_ball", 0.065, gm, d * 0.52 + Vector((0, 0, 0.63))))
        bmg = ico("gem", 0.065, None, subdiv=1)
        g = _obj("gem", bmg, gp if i % 2 == 0 else gt, smooth=False)
        xf(g, d * 0.54 + Vector((0, 0, 0.13)), (0, 0, a), (0.6, 1, 1))
        out.append(g)
    right = Vector((-VIEW.y, VIEW.x, 0)).normalized()
    fwd = Vector((VIEW.x, VIEW.y, 0)).normalized()
    for side in (-1, 1):
        base = right * side * 0.5
        for k, dz in enumerate((0.16, -0.02)):
            p0 = base + Vector((0, 0, 0.17 - k * 0.08))
            pts = []
            for i in range(16):
                t = i / 15.0
                p = (p0 + right * side * (0.36 * t) + fwd * 0.06 * t
                     + Vector((0, 0, dz * t + 0.1 * t * t)))
                pts.append(p)
            out.append(tube("whisker", pts, 0.03, gm, seg=10, taper=lambda t: 1.0 - 0.75 * t))
            out.append(sphere("whisker_tip", 0.026, gm, pts[-1]))
    group(out, Matrix.Translation((0, 0, 0.1)))
    out += [sparkle((0.55, -0.35, 1.0), 0.13), sparkle((-0.6, -0.2, 0.95), 0.09)]
    return out


def icon_pass_basement():
    wa = wood("floor_a", "#B98250", "#7A4A24")
    wb = wood("floor_b", "#A87142", "#653A1A")
    out = []
    S, hole = 1.5, 0.74
    pw = (S - hole) / 2
    for i, x in enumerate([-S / 2 + pw * (k + 0.5) / 2 for k in range(4)]):
        pass
    # frame of planks around the hole
    out.append(rbox("fl", (S, pw, 0.12), wa, (0, -(hole + pw) / 2, -0.06), bevel=0.02, seg=2))
    out.append(rbox("fl", (S, pw, 0.12), wb, (0, (hole + pw) / 2, -0.06), bevel=0.02, seg=2))
    out.append(rbox("fl", (pw, hole, 0.12), wb, (-(hole + pw) / 2, 0, -0.06), bevel=0.02, seg=2))
    out.append(rbox("fl", (pw, hole, 0.12), wa, ((hole + pw) / 2, 0, -0.06), bevel=0.02, seg=2))
    for x in (-0.55, 0.55):
        out.append(rbox("seam", (0.012, S, 0.122), wood("seam", "#5A3418", "#3A1E0C"), (x, 0, -0.06), bevel=0.0, seg=1))
    stone = material("cellar", "#6A5A4E", rough=0.8, var=0.3, bump=0.5, bump_scale=12, color2="#3E322A")
    for sx, sy, sz, lx, ly in ((hole, 0.04, 0.7, 0, hole / 2), (0.04, hole, 0.7, -hole / 2, 0), (0.04, hole, 0.7, hole / 2, 0),
                               (hole, 0.04, 0.7, 0, -hole / 2)):
        w = rbox("shaft", (sx, sy, sz), stone, (lx, ly, -0.42), bevel=0.0, seg=1)
        w["no_outline"] = True
        out.append(w)
    for k in range(4):
        out.append(rbox("step", (hole - 0.06, 0.18, 0.05), wa, (0, -0.24 + k * 0.17, -0.16 - k * 0.15), bevel=0.012, seg=2))
    em = material("cellar_glow", "#FFD9A0", rough=0.6, emission="#FFA94D", estrength=9.0, var=0.0)
    out.append(rbox("cellar_floor", (hole, hole, 0.02), em, (0, 0, -0.76), bevel=0.0, seg=1))
    pl = bpy.data.lights.new("cellar_light", "POINT")
    pl.energy = 140.0
    pl.color = (1.0, 0.7, 0.35)
    lo = bpy.data.objects.new("cellar_light", pl)
    lo.location = (0, 0.1, -0.35)
    COLL.objects.link(lo)
    out.append(lo)
    # hatch, hinged on the back edge, open ~112 degrees
    hatch = [rbox("hatch", (hole + 0.04, hole + 0.04, 0.07), wb, (0, 0, 0.035), bevel=0.02, seg=2)]
    for x in (-0.22, 0.22):
        hatch.append(rbox("hatch_slat", (0.05, hole, 0.015), wood("seam", "#5A3418", "#3A1E0C"), (x, 0, 0.07), bevel=0.0, seg=1))
    gm = gold()
    for x in (-0.24, 0.24):
        hatch.append(rbox("hinge", (0.12, 0.2, 0.03), gm, (x, hole / 2 - 0.1, 0.08), bevel=0.01, seg=2))
    hatch.append(tube("ring", circle_pts(0.07, 24, plane="XZ"), 0.016, gm, closed=True))
    hatch[-1].data.transform(Matrix.Translation((0, -hole / 2 + 0.12, 0.08)) @ Matrix.Rotation(math.radians(70), 4, "X"))
    hinge = Vector((0, hole / 2 + 0.02, 0.0))
    group(hatch, Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(-112), 4, "X") @ Matrix.Translation(-hinge))
    out += hatch
    group(out, Matrix.Translation((0, 0, 0.8)) @ face_cam(28.0, 0.0, -14.0))
    out.append(sparkle((0.3, -0.4, 1.2), 0.11, "#FFE7A0"))
    return out


def icon_pass_rides():
    toy = material("duck", YELLOW, rough=0.3, coat=0.8, var=0.15, var_scale=2.5)
    toy2 = material("duck_wing", "#F5C02E", rough=0.3, coat=0.8, var=0.15)
    beak = material("beak", ORANGE, rough=0.3, coat=0.7, var=0.15)
    ink = material("ink", "#1A1A2E", rough=0.2, coat=1.0, var=0.0)
    white = material("white_glossy", "#FFFFFF", rough=0.25, coat=0.6, var=0.05)
    cheek = material("cheek", "#FF8FB1", rough=0.5, var=0.05)
    out = [sphere("duck_body", 0.5, toy, (0, 0, 0.6), (1.25, 0.85, 0.72), subsurf=1),
           sphere("duck_head", 0.27, toy, (0.46, 0, 1.0), subsurf=1),
           sphere("beak", 0.12, beak, (0.72, 0, 0.95), (1.3, 1.05, 0.42)),
           sphere("wing", 0.25, toy2, (-0.06, -0.4, 0.66), (1.3, 0.22, 0.7), (0, 0, 0.0))]
    tail = cone("tail", 0.16, 0.02, 0.3, toy, seg=24)
    tail.data.transform(Matrix.Translation((-0.66, 0, 0.84)) @ Matrix.Rotation(math.radians(-55), 4, "Y"))
    out.append(tail)
    for y in (-0.15, 0.15):
        out.append(sphere("eye", 0.05, ink, (0.64, y, 1.07)))
        out.append(sphere("eye_hi", 0.016, white, (0.68, y - 0.02, 1.1)))
        out.append(sphere("cheek", 0.045, cheek, (0.62, y * 1.55, 0.96), (1, 0.4, 0.6)))
    leather = material("leather", "#7A4426", rough=0.45, coat=0.3, var=0.25, bump=0.15, bump_scale=50)
    out.append(rbox("saddle", (0.42, 0.5, 0.1), leather, (-0.12, 0, 0.98), bevel=0.05, seg=4))
    steel = material("steel", "#AEB6C2", rough=0.3, metal=1.0, var=0.15)
    out.append(tube("stem", [(0.32, 0, 1.12), (0.34, 0, 1.3), (0.36, 0, 1.38)], 0.03, steel))
    out.append(tube("bar", [(0.36, -0.3, 1.4), (0.36, 0.3, 1.4)], 0.028, steel))
    grip = material("grip_red", RED, rough=0.45, coat=0.3, var=0.1)
    for y in (-0.3, 0.3):
        out.append(tube("grip", [(0.36, y * 0.8, 1.4), (0.36, y * 1.22, 1.4)], 0.045, grip))
    hub = material("hub_teal", TEAL, rough=0.3, coat=0.6, var=0.15)
    out += wheel(Vector((0.48, -0.12, 0.2)), 0.2, hub=hub)
    out += wheel(Vector((-0.48, -0.12, 0.2)), 0.2, hub=hub)
    group(out, Matrix.Rotation(math.radians(-18), 4, "Z"))
    out.append(sparkle((-0.7, -0.4, 1.25), 0.12))
    return out


def icon_tab_passes():
    w, h, r, nr = 1.2, 0.72, 0.09, 0.12
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for k in range(7):
            a = math.radians(a0 + 90 * k / 6)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        if a0 == -90:   # right notch between bottom-right and top-right corners
            for k in range(1, 12):
                a = math.radians(-90 - 180 * k / 12)
                pts.append((w / 2 + nr * math.cos(a), nr * math.sin(a)))
        if a0 == 90:
            for k in range(1, 12):
                a = math.radians(90 - 180 * k / 12)
                pts.append((-w / 2 + nr * math.cos(a), nr * math.sin(a)))
    tm = material("ticket", "#FFC93C", rough=0.3, metal=0.55, coat=0.5, var=0.25, var_scale=3.0, color2="#E89A1A")
    t = prism("ticket", pts, 0.07, tm, bevel=0.022, seg=3)
    st = prism("ticket_star", star_poly(5, 0.22, 0.1), 0.05, material("star_pink", PINK, rough=0.3, coat=0.7, var=0.15),
               bevel=0.015, seg=3)
    st.data.transform(Matrix.Translation((-0.12, 0, 0.07)))
    out = [t, st]
    dot = material("perf", "#C27A10", rough=0.5, var=0.0)
    for k in range(7):
        out.append(sphere("perf", 0.022, dot, (0.3, -0.27 + k * 0.09, 0.072), (1, 1, 0.3), seg=10, rings=6))
    group(out, Matrix.Translation((0, 0, 0.45)) @ face_cam(68.0, -14.0))
    out += [sparkle((0.62, -0.3, 0.95), 0.12)]
    return out


def icon_tab_gumdrops():
    return [gumdrop((0, 0, 0), 1.0, PINK, (0.05, -0.05)), sparkle((0.48, -0.25, 0.75), 0.15), sparkle((-0.5, -0.1, 0.45), 0.09)]


def icon_tab_boosts():
    bolt = [(-0.12, 0.62), (0.3, 0.62), (0.08, 0.14), (0.32, 0.14), (-0.22, -0.62), (-0.04, -0.1), (-0.3, -0.1)]
    m = material("bolt_candy", YELLOW, rough=0.28, coat=0.9, coat_rough=0.08, sss=0.2, pattern="stripes", color2=ORANGE)
    b = prism("bolt", bolt, 0.2, m, bevel=0.05, seg=5)
    b.data.transform(Matrix.Translation((0, 0, -0.1)))
    stick = material("stick", "#FFF6E6", rough=0.6, var=0.05)
    s = tube("stick", [(-0.13, -0.5, 0), (-0.2, -0.95, 0)], 0.04, stick)
    out = group([b, s], Matrix.Translation((0, 0, 0.62)) @ face_cam(80.0, -16.0))
    out += [sparkle((0.45, -0.2, 1.05), 0.13), sparkle((-0.45, -0.2, 0.75), 0.1), sparkle((0.42, -0.1, 0.25), 0.07)]
    return out


def icon_tab_bundles(lib):
    out = []
    src = lib.get("snack_cookie_choc")
    if src is not None:
        ck = src.copy()
        COLL.objects.link(ck)
        ck.hide_render = False
        ck["_copy"] = True
        ck.matrix_world = Matrix.Translation((-0.05, 0.25, 0.45)) @ face_cam(70.0) @ Matrix.Diagonal((0.75, 0.75, 0.75, 1)) @ Matrix.Translation((0, 0, -0.12))
        out.append(ck)
    out.append(gumdrop((-0.38, -0.2, 0), 0.6, TEAL, (0.1, -0.15)))
    cap = bottle_cap(GOLD, 0.7)
    group(cap, rot_m(0.15, 0.1, 0.4, (0.36, -0.22, 0.0)))
    out += cap
    out.append(gumdrop((-0.05, -0.5, 0), 0.45, PINK, (0.15, 0.1)))
    out.append(sparkle((0.55, -0.3, 0.95), 0.12))
    return out


def icon_tab_codes():
    gm = gold()
    out = [tube("key_bow", circle_pts(0.22, 48, plane="XZ", center=(-0.45, 0, 0)), 0.065, gm, closed=True, flat=0.7),
           tube("key_shaft", [(-0.24, 0, 0), (0.6, 0, 0)], 0.055, gm),
           rbox("key_tooth", (0.07, 0.07, 0.18), gm, (0.42, 0, -0.1), bevel=0.015, seg=2),
           rbox("key_tooth", (0.07, 0.07, 0.13), gm, (0.54, 0, -0.08), bevel=0.015, seg=2)]
    bmg = ico("gem", 0.09, None, subdiv=1)
    g = _obj("gem", bmg, material("gem_teal", TEAL, rough=0.05, coat=1.0, emission=TEAL, estrength=0.4, var=0.1), smooth=False)
    xf(g, (-0.45, 0, 0), (math.pi / 2, 0, 0), (1, 1, 0.55))
    out.append(g)
    tag_m = material("tag_paper", "#7EC8F2", rough=0.65, var=0.15, bump=0.1, bump_scale=80)
    tag = prism("tag", [(-0.17, -0.26), (0.17, -0.26), (0.17, 0.16), (0.0, 0.28), (-0.17, 0.16)], 0.035, tag_m, bevel=0.012, seg=2)
    tag.data.transform(Matrix.Translation((-0.72, 0.02, -0.52)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(0.3, 4, "Y") @ Matrix.Translation((0, 0, -0.02)))
    tag_m2 = material("tag_paw", "#FFFFFF", rough=0.5, var=0.0)
    out.append(tag)
    out.append(sphere("tag_dot", 0.06, tag_m2, (-0.71, -0.03, -0.55), (1, 0.3, 1)))
    out.append(tube("tag_string", [(-0.6, 0, -0.18), (-0.64, 0, -0.26), (-0.68, 0, -0.32)], 0.012,
                    material("string", "#FFF1D6", rough=0.7, var=0.0)))
    group(out, Matrix.Translation((0.05, 0, 0.6)) @ face_cam(0.0) @ Matrix.Rotation(math.radians(28), 4, "Y"))
    out.append(sparkle((0.55, -0.3, 1.0), 0.12))
    return out


# ------------------------------------------------------------ heist-location icons (HUD zone rings)
# One per heist zone, drawn small (≈60% of a 56-64 px ring), so silhouettes are chunky and simple.

def icon_zone_bakery():
    """Croissant: seven baked segments along a crescent, alternating crust tones, glossy egg-wash."""
    crust = material("croissant", "#E9A04C", rough=0.42, coat=0.45, coat_rough=0.3, color2="#B8682A",
                     var=0.3, var_scale=4.0, bump=0.35, bump_scale=55.0)
    crust2 = material("croissant_dk", "#C97B33", rough=0.45, coat=0.4, coat_rough=0.3, color2="#94511F",
                      var=0.3, var_scale=4.0, bump=0.35, bump_scale=55.0)
    out = []
    R = 0.6
    n = 11
    for i in range(n):
        t = -1.0 + 2.0 * i / (n - 1)
        a = -math.pi / 2 + t * 1.55
        s = 0.31 * (1.0 - 0.78 * t * t) + 0.09
        p = (R * math.cos(a), R * math.sin(a) + R * 0.55, s * 0.55)
        yaw = a + math.pi / 2
        out.append(sphere("croissant_seg", s, crust if i % 2 == 0 else crust2, p, (0.62, 1.0, 0.78),
                          (0.0, 0.0, yaw), seg=28, rings=14, subsurf=1))
    group(out, face_cam(58.0, 0.0, 0.0))
    return out


def icon_zone_candy():
    """Giant swirl lollipop, facing the camera, on a white stick."""
    disc = lathe("lolly_disc", [(0, -0.09), (0.5, -0.09), (0.56, -0.05), (0.58, 0.0), (0.56, 0.05),
                                (0.5, 0.09), (0, 0.1)], candy("#FF4FA3"), seg=64)
    swirl_m = material("lolly_swirl", "#FFF4FA", rough=0.3, coat=0.8, var=0.05)
    pts = []
    turns = 2.4
    for k in range(90):
        u = k / 89
        a = u * turns * 2 * math.pi
        r = 0.05 + 0.45 * u
        pts.append((r * math.cos(a), r * math.sin(a), 0.095))
    sw = tube("lolly_swirl", pts, 0.055, swirl_m, seg=10, flat=0.45, taper=lambda u: 0.55 + 0.45 * u)
    stick_m = material("lolly_stick", "#FFF1D6", rough=0.5, var=0.06)
    stick = tube("lolly_stick", [(0, -0.5, -0.0), (0, -0.85, 0.0), (0, -1.15, 0.0)], 0.06, stick_m, seg=14)
    out = [disc, sw, stick]
    group(out, Matrix.Translation((0, 0, 0.7)) @ face_cam(78.0, 0.0, 0.0) @ Matrix.Rotation(math.radians(-18), 4, "Z"))
    return out


def icon_zone_trucks():
    """Orange food truck with a striped awning over the serving hatch, side facing the camera."""
    body_m = material("truck_body", "#FF9A1F", rough=0.35, coat=0.6, var=0.12)
    cream = material("truck_cream", "#FFF1D6", rough=0.45, var=0.08)
    glass = material("truck_glass", "#3D5A80", rough=0.12, coat=1.0, var=0.1)
    dark = material("truck_hatch", "#4A2A16", rough=0.6, var=0.15)
    awn = material("truck_awning", "#FF5A5F", rough=0.45, color2="#FFF1D6", pattern="stripes")
    out = [rbox("truck_body", (1.35, 0.72, 0.72), body_m, (-0.12, 0, 0.62), bevel=0.09),
           rbox("truck_stripe", (1.37, 0.74, 0.12), cream, (-0.12, 0, 0.42), bevel=0.04),
           rbox("truck_cab", (0.42, 0.7, 0.52), body_m, (0.74, 0, 0.52), bevel=0.09),
           rbox("truck_windshield", (0.06, 0.56, 0.24), glass, (0.95, 0, 0.66), bevel=0.03),
           rbox("truck_sidewin", (0.26, 0.04, 0.2), glass, (0.74, -0.355, 0.66), bevel=0.02),
           rbox("truck_hatch", (0.72, 0.04, 0.32), dark, (-0.12, -0.37, 0.72), bevel=0.03),
           rbox("truck_counter", (0.8, 0.14, 0.05), cream, (-0.12, -0.42, 0.55), bevel=0.02)]
    aw = prism("truck_awning", [(-0.46, 0.0), (0.46, 0.0), (0.46, 0.05), (-0.46, 0.05)], 0.3, awn, bevel=0.02)
    aw.data.transform(Matrix.Translation((-0.12, -0.37, 0.94)) @ Matrix.Rotation(math.radians(-115), 4, "X"))
    out.append(aw)
    sign = rbox("truck_sign", (0.5, 0.08, 0.22), cream, (-0.12, 0, 1.1), bevel=0.05)
    out.append(sign)
    out.append(sphere("truck_sign_dot", 0.08, candy("#FF4FA3"), (-0.12, -0.05, 1.12), (1, 0.6, 1)))
    hub = material("hub_cream", "#FFF1D6", rough=0.35, coat=0.5, var=0.1)
    out += wheel(Vector((0.62, -0.3, 0.2)), 0.2, hub=hub)
    out += wheel(Vector((-0.5, -0.3, 0.2)), 0.2, hub=hub)
    group(out, Matrix.Rotation(math.radians(-8), 4, "Z"))
    return out


def icon_zone_donuts():
    """Sprinkle donut: baked ring, magenta frosting with wavy edge, rainbow sprinkles."""
    dough = material("donut_dough", "#E0A45C", rough=0.6, color2="#B06A2C", var=0.3, bump=0.3, bump_scale=40)
    frost = material("donut_frost", "#D946EF", rough=0.28, coat=0.7, var=0.12, sss=0.15)
    ring = tube("donut_ring", circle_pts(0.4, 56), 0.22, dough, seg=24, flat=0.85, closed=True)
    fpts = []
    for k in range(64):
        a = 2 * math.pi * k / 64
        r = 0.4 + 0.012 * math.sin(a * 7)
        fpts.append((r * math.cos(a), r * math.sin(a), 0.07))
    fr = tube("donut_frost", fpts, 0.2, frost, seg=24, flat=0.62, closed=True)
    out = [ring, fr]
    rnd = random.Random(7)
    cols = ["#FFFFFF", "#FFD54A", "#2EC4A6", "#7EC8F2", "#FF8A3D", "#3BD16F"]
    for k in range(26):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.3, 0.52)
        z = 0.07 + 0.2 * 0.62 * math.sqrt(max(0.0, 1 - ((r - 0.4) / 0.2) ** 2)) + 0.01
        c = (r * math.cos(a), r * math.sin(a), z)
        d = rnd.uniform(0, math.pi)
        L = 0.045
        sm = material("sprinkle_" + cols[k % len(cols)], cols[k % len(cols)], rough=0.35, coat=0.6, var=0.0)
        sp = tube("sprinkle", [(c[0] - L * math.cos(d), c[1] - L * math.sin(d), c[2]),
                               (c[0] + L * math.cos(d), c[1] + L * math.sin(d), c[2])], 0.022, sm, seg=8)
        sp["no_outline"] = True
        out.append(sp)
    group(out, Matrix.Translation((0, 0, 0.5)) @ face_cam(52.0))
    return out


def icon_zone_creamery():
    """Waffle cone with two scoops (mint + strawberry), a drip and a cherry."""
    waffle = material("waffle", "#D9A05B", rough=0.65, color2="#A8682C", var=0.3, bump=0.6, bump_scale=14.0,
                      bump_kind="voronoi")
    c = cone("cone", 0.03, 0.36, 0.95, waffle, seg=40)
    c.data.transform(Matrix.Translation((0, 0, 0.5)))
    rim = tube("cone_rim", circle_pts(0.36, 48, center=(0, 0, 0.97)), 0.05, waffle, seg=12, closed=True)
    mint = material("scoop_mint", "#6FE3BF", rough=0.55, var=0.15, bump=0.35, bump_scale=18, sss=0.1)
    berry = material("scoop_berry", "#FF8FB8", rough=0.55, var=0.15, bump=0.35, bump_scale=18, sss=0.1)
    out = [c, rim,
           sphere("scoop1", 0.4, mint, (0, 0, 1.18), (1, 1, 0.86), subsurf=1),
           sphere("scoop2", 0.33, berry, (0.02, -0.03, 1.6), (1, 1, 0.9), subsurf=1)]
    drip = tube("drip", [(0.2, -0.3, 1.05), (0.23, -0.32, 0.95), (0.24, -0.32, 0.9)], 0.05, mint, seg=12,
                taper=lambda u: 1.0 - 0.25 * u)
    out.append(drip)
    out.append(sphere("cherry", 0.11, candy("#E5484D"), (0.06, -0.05, 1.96)))
    out.append(tube("cherry_stem", [(0.06, -0.05, 2.04), (0.1, -0.03, 2.14), (0.16, 0.0, 2.2)], 0.015,
                    material("stem", "#3BA55C", rough=0.5, var=0.1), seg=8))
    group(out, Matrix.Rotation(math.radians(-6), 4, "X"))
    return out


def icon_zone_cereal():
    """Sky-blue cereal bowl, milk surface, coloured cereal rings piled on top, spoon handle."""
    bowl_m = material("bowl", "#4FB6F0", rough=0.22, coat=0.8, var=0.1)
    bowl = lathe("bowl", [(0.0, 0.0), (0.3, 0.0), (0.34, 0.04), (0.52, 0.22), (0.66, 0.5), (0.68, 0.56),
                          (0.62, 0.56), (0.6, 0.5), (0.0, 0.5)], bowl_m, seg=56)
    rim = tube("bowl_rim", circle_pts(0.66, 56, center=(0, 0, 0.56)), 0.035,
               material("bowl_rim", "#FFF1D6", rough=0.3, coat=0.6, var=0.05), seg=10, closed=True)
    milk = lathe("milk", [(0, 0.5), (0.6, 0.5), (0.6, 0.52), (0, 0.53)],
                 material("milk", "#FFFDF6", rough=0.25, coat=0.4, var=0.03), seg=56, subsurf=0)
    out = [bowl, rim, milk]
    rnd = random.Random(3)
    cols = ["#FFD83A", "#FF6B5B", "#3BD16F", "#A04BFF", "#FF9A1F", "#FFD83A", "#FF6B5B"]
    spots = [(-0.25, 0.1, 0.58), (0.05, 0.2, 0.6), (0.3, -0.05, 0.58), (-0.05, -0.18, 0.6), (0.18, 0.26, 0.6),
             (-0.3, -0.2, 0.57), (0.02, 0.0, 0.7), (0.24, -0.3, 0.57), (-0.18, 0.32, 0.57)]
    for i, (x, y, z) in enumerate(spots):
        col = cols[i % len(cols)]
        m = material("cereal_" + col, col, rough=0.6, var=0.25, bump=0.5, bump_scale=60)
        o = tube("cereal_o", circle_pts(0.075, 20), 0.04, m, seg=10, closed=True)
        o.data.transform(rot_m(rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), rnd.uniform(0, 6.3), (x, y, z)))
        out.append(o)
    spoon_m = material("spoon", "#D8DEE6", rough=0.25, metal=1.0, var=0.1)
    out.append(tube("spoon", [(0.12, 0.25, 0.62), (0.45, 0.45, 0.85), (0.7, 0.6, 1.02)], 0.035, spoon_m, seg=10))
    group(out, Matrix.Rotation(math.radians(10), 4, "Z"))
    return out


CUSTOM = [
    ("zone_bakery", icon_zone_bakery, None),
    ("zone_candy", icon_zone_candy, None),
    ("zone_trucks", icon_zone_trucks, None),
    ("zone_donuts", icon_zone_donuts, None),
    ("zone_creamery", icon_zone_creamery, None),
    ("zone_cereal", icon_zone_cereal, None),
    ("currency_crumbs", icon_currency_crumbs, None),
    ("currency_gumdrops", icon_currency_gumdrops, None),
    ("currency_shinycaps", icon_currency_shinycaps, None),
    ("paw_xp", icon_paw_xp, "#5CF2D0"),
    ("pack_handful", icon_pack_handful, None),
    ("pack_pouch", icon_pack_pouch, None),
    ("pack_basket", icon_pack_basket, None),
    ("pack_crate", icon_pack_crate, None),
    ("pack_wagon", icon_pack_wagon, None),
    ("pack_trove", icon_pack_trove, "#FFC94A"),
    ("pass_crumbmult", icon_pass_crumbmult, None),
    ("pass_denmult", icon_pass_denmult, "#FFB547"),
    ("pass_backpack", icon_pass_backpack, None),
    ("pass_vip", icon_pass_vip, "#FFD54A"),
    ("pass_basement", icon_pass_basement, "#FFA94D"),
    ("pass_autopilot", icon_pass_autopilot, None),
    ("pass_rides", icon_pass_rides, None),
    ("tab_passes", icon_tab_passes, None),
    ("tab_gumdrops", icon_tab_gumdrops, None),
    ("tab_boosts", icon_tab_boosts, "#FFD54A"),
    ("tab_bundles", icon_tab_bundles, None),
    ("tab_codes", icon_tab_codes, None),
]
NEEDS_LIB = {"tab_bundles"}
LEGENDARY = {"snack_golden_burger", "snack_golden_cheese", "snack_golden_pie"}


# ============================================================ scene, camera, lights

def setup_scene(samples):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scene = bpy.context.scene
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = name
            break
        except TypeError:
            continue
    for attr, val in (("taa_render_samples", samples), ("use_shadows", True), ("use_raytracing", True),
                      ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_gtao", True)):
        try:
            setattr(scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    r = scene.render
    r.resolution_x = r.resolution_y = RES
    r.resolution_percentage = 100
    r.film_transparent = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except TypeError:
        try:
            scene.view_settings.view_transform = "Standard"
        except TypeError:
            pass
    scene.view_settings.exposure = -0.15
    world = bpy.data.worlds.new("UI_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.30, 0.26, 0.24, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.85, 0.9, 1.0, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.9
    cam = bpy.data.objects.new("UI_cam", bpy.data.cameras.new("UI_cam"))
    cam.data.lens = 70
    cam.data.sensor_fit = "AUTO"
    scene.collection.objects.link(cam)
    scene.camera = cam
    lights = {}
    for name, kind, color in (("key", "AREA", (1.0, 0.93, 0.84)), ("fill", "AREA", (0.78, 0.86, 1.0)),
                              ("rim", "AREA", (0.9, 0.95, 1.0)), ("rim2", "AREA", (1.0, 0.9, 0.8)),
                              ("top", "AREA", (1.0, 1.0, 1.0))):
        ld = bpy.data.lights.new("UI_" + name, kind)
        lo = bpy.data.objects.new("UI_" + name, ld)
        scene.collection.objects.link(lo)
        lights[name] = lo
    return scene, cam, lights


def _look_at(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def eval_points(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objs:
        if ob.type != "MESH" or ob.get("is_outline_only"):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        step = max(1, len(me.vertices) // 3000)
        mw = ev.matrix_world
        pts += [mw @ v.co for v in me.vertices[::step]]
        ev.to_mesh_clear()
    return pts


def fit(scene, cam, lights, objs):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    pts = eval_points(objs)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.2)
    dist = radius * 5.0
    cam.data.shift_x = cam.data.shift_y = 0.0
    for _ in range(6):
        cam.location = center + VIEW * dist
        _look_at(cam, center)
        bpy.context.view_layer.update()
        co = [world_to_camera_view(scene, cam, p) for p in pts]
        xs, ys = [c.x for c in co], [c.y for c in co]
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        dist *= span / FILL
        cam.data.shift_x += ((max(xs) + min(xs)) / 2 - 0.5) * 0.9
        cam.data.shift_y += ((max(ys) + min(ys)) / 2 - 0.53) * 0.9
    cam.location = center + VIEW * dist
    _look_at(cam, center)
    bpy.context.view_layer.update()
    # light rig in camera space
    m = cam.matrix_world.to_3x3()
    right, up, back = m.col[0], m.col[1], m.col[2]
    R = radius
    rig = {"key": ((-1.3 * right + 1.5 * up + 1.1 * back), 1.0, 2.4),
           "fill": ((1.7 * right - 0.1 * up + 1.0 * back), 0.32, 3.0),
           "rim": ((1.1 * right + 1.0 * up - 1.6 * back), 1.25, 1.2),
           "rim2": ((-1.4 * right + 0.4 * up - 1.4 * back), 0.7, 1.2),
           "top": ((0.2 * right + 2.2 * up + 0.2 * back), 0.35, 3.0)}
    for name, (off, energy, size) in rig.items():
        ob = lights[name]
        d = off.normalized() * R * 3.2
        ob.location = center + d
        _look_at(ob, center)
        ob.data.size = size * R
        ob.data.energy = 190.0 * energy * (R * 3.2) ** 2 / 4.0
    return center, radius


def add_outlines(objs, radius):
    om = outline_mat()
    for ob in objs:
        if ob.type != "MESH" or ob.get("no_outline"):
            continue
        if om.name not in [m.name for m in ob.data.materials if m]:
            if ob.data.users > 1:
                continue
            ob.data.materials.append(om)
        mod = ob.modifiers.new("ui_outline", "SOLIDIFY")
        mod.thickness = radius * 0.012
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.material_offset = len(ob.data.materials) - 1
        mod.use_quality_normals = True


def add_outline_to_lib(ob, radius):
    om = outline_mat()
    if om.name not in [m.name for m in ob.data.materials if m]:
        ob.data.materials.append(om)
    mod = ob.modifiers.new("ui_outline", "SOLIDIFY")
    mod.thickness = radius * 0.012 / max(ob.matrix_world.to_scale())
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(ob.data.materials) - 1


# ============================================================ 2D finishing (numpy)

def load_px(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1].copy()


def save_px(arr, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w = arr.shape[:2]
    img = bpy.data.images.new("_ui_save", width=w, height=h, alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(np.clip(arr[::-1], 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def box_blur(a, r):
    if r < 1:
        return a
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
        if axis == 0:
            a = (c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)
        else:
            a = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
    return a


def gauss(a, sigma):
    r = max(1, int(round(sigma * 0.95)))
    for _ in range(3):
        a = box_blur(a, r)
    return a


def dilate(a, rad):
    R = int(math.ceil(rad)) + 1
    p = np.pad(a, R)
    out = np.zeros_like(a)
    h, w = a.shape
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            wgt = min(1.0, max(0.0, rad + 0.5 - math.hypot(dx, dy)))
            if wgt <= 0:
                continue
            out = np.maximum(out, p[R + dy:R + dy + h, R + dx:R + dx + w] * wgt)
    return out


def over(top_rgb, top_a, bot_rgb, bot_a):
    a = top_a + bot_a * (1 - top_a)
    rgb = (top_rgb * top_a[..., None] + bot_rgb * (bot_a * (1 - top_a))[..., None]) / np.maximum(a, 1e-6)[..., None]
    return rgb, a


def finish(px, glow_hex=None):
    rgb, a = px[..., :3], px[..., 3]
    sil = dilate(a, OUTLINE_PX)
    h, w = a.shape
    sh = np.zeros_like(sil)
    off = int(RES * 0.022)
    sh[off:] = sil[:-off]
    sh = gauss(sh, RES * 0.014) * 0.42
    base_rgb = np.broadcast_to(np.array(hex_rgb(SHADOW_HEX), np.float32), rgb.shape).copy()
    base_a = sh
    if glow_hex:
        g = gauss(dilate(a, 4), RES * 0.035)
        g = np.clip(g * 1.6, 0, 1) * 0.85
        gc = np.broadcast_to(np.array(hex_rgb(glow_hex), np.float32), rgb.shape)
        base_rgb, base_a = over(gc, g, base_rgb, base_a)
    oc = np.broadcast_to(np.array(hex_rgb(OUTLINE_HEX), np.float32), rgb.shape)
    base_rgb, base_a = over(oc, sil, base_rgb, base_a)
    out_rgb, out_a = over(rgb, a, base_rgb, base_a)
    return np.dstack([out_rgb, out_a])


def downscale(arr):
    pm = arr[..., :3] * arr[..., 3:4]
    a = arr[..., 3]
    pm = (pm[0::2, 0::2] + pm[1::2, 0::2] + pm[0::2, 1::2] + pm[1::2, 1::2]) / 4
    a = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4
    return np.dstack([pm / np.maximum(a, 1e-6)[..., None], a])


def contact_sheet(paths, out_path, tile=192, cols=8, bg="#808080"):
    rows = int(math.ceil(len(paths) / cols))
    gap = 12
    W, H = cols * (tile + gap) + gap, rows * (tile + gap) + gap
    sheet = np.zeros((H, W, 4), np.float32)
    sheet[..., :3] = hex_rgb(bg)
    sheet[..., 3] = 1.0
    # subtle checker tiles so transparent edges are easy to judge
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        y0, x0 = gap + r * (tile + gap), gap + c * (tile + gap)
        sheet[y0:y0 + tile, x0:x0 + tile, :3] = np.array(hex_rgb("#8A8A8A"))
        im = load_px(p)
        while im.shape[0] > tile * 2 - 1:
            im = downscale(im)
        if im.shape[0] != tile:     # 256 -> 192 nearest-area resample
            idx = (np.arange(tile) * im.shape[0] / tile).astype(int)
            im = im[idx][:, idx]
        cell = sheet[y0:y0 + tile, x0:x0 + tile]
        rgb, a = over(im[..., :3], im[..., 3], cell[..., :3], cell[..., 3])
        cell[..., :3] = rgb
    save_px(sheet, out_path)


# ============================================================ main

def load_library(path):
    lib = {}
    if not path or not os.path.exists(path):
        print("[ui_kit] props blend not found:", path)
        return lib
    root = os.path.dirname(os.path.abspath(path))
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if not n.endswith("_LOD1")]
    coll = bpy.data.collections.new("_lib")
    bpy.context.scene.collection.children.link(coll)
    for ob in dst.objects:
        if ob is None:
            continue
        coll.objects.link(ob)
        ob.hide_render = True
        ob.location = (0, 0, 0)
        lib[ob.name] = ob
    for img in bpy.data.images:
        if img.source != "FILE":
            continue
        base = img.name.rsplit("_", 1)[0]
        cand = os.path.join(root, "fbx", base, img.name + ".png")
        if os.path.exists(cand):
            img.filepath = cand
            img.reload()
    return lib


def cleanup(objs):
    for ob in objs:
        if ob.name in bpy.data.objects and (not ob.get("_lib") or ob.get("_copy")):
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)


def render_icon(scene, cam, lights, name, objs, glow, out_dir, tmp_dir):
    for ob in objs:
        if ob.type == "MESH":
            ob.hide_render = False
    center, radius = fit(scene, cam, lights, objs)
    add_outlines([o for o in objs if not o.get("_lib")], radius)
    for o in objs:
        if o.get("_lib"):
            add_outline_to_lib(o, radius)
    tmp = os.path.join(tmp_dir, name + ".png")
    scene.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    px = finish(load_px(tmp), glow)
    p512 = os.path.join(out_dir, "icons", "512", name + ".png")
    save_px(px, p512)
    save_px(downscale(px), os.path.join(out_dir, "icons", "256", name + ".png"))
    for o in objs:
        if o.get("_lib"):
            for mod in [m for m in o.modifiers if m.name == "ui_outline"]:
                o.modifiers.remove(mod)
            o.hide_render = True
    print("[ui_kit] wrote", p512)
    return p512


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(_HERE, "..", "ui"))
    p.add_argument("--props", default=os.path.join(_HERE, "out", "critter_snack_props.blend"))
    p.add_argument("--only", default="")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--no-sheet", action="store_true")
    return p.parse_args(argv)


def main():
    global COLL
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    tmp_dir = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    scene, cam, lights = setup_scene(args.samples)
    lib = load_library(os.path.abspath(args.props))
    for ob in lib.values():
        ob["_lib"] = True
    only = set(filter(None, args.only.split(",")))
    jobs = []
    for name, fn, glow in CUSTOM:
        jobs.append((name, fn, glow, None))
    for src in sorted(lib):
        nm = (src + "_icon") if src.startswith("snack_") else ("prop_%s_icon" % src)
        jobs.append((nm, None, "#FFD54A" if src in LEGENDARY else None, src))
    written = []
    for name, fn, glow, src in jobs:
        if only and name not in only:
            continue
        COLL = bpy.data.collections.new("icon_" + name)
        scene.collection.children.link(COLL)
        if fn is None:
            objs = [lib[src]]
        elif name in NEEDS_LIB:
            objs = fn(lib)
        else:
            objs = fn()
        written.append(render_icon(scene, cam, lights, name, objs, glow, out_dir, tmp_dir))
        cleanup(objs)
        bpy.data.collections.remove(COLL)
    if not args.no_sheet and not only:
        contact_sheet(written, os.path.join(out_dir, "ui_kit_contact.png"))
        print("[ui_kit] contact sheet", os.path.join(out_dir, "ui_kit_contact.png"))
    for f in os.listdir(tmp_dir):
        os.remove(os.path.join(tmp_dir, f))
    try:
        os.rmdir(tmp_dir)
    except OSError:
        pass
    print("[ui_kit] done:", len(written), "icons")


if __name__ == "__main__":
    main()
