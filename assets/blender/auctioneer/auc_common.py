"""Auctioneer Blender helpers: scene reset, materials, primitives, turnaround renders, contact sheets, LOD + FBX.

Conventions: 1 Blender unit = 1 stud, Z up, pivot at bottom centre, front faces -Y in Blender (-> -Z in Roblox).
Run scripts with:  blender --background --factory-startup --python <script> -- --out <dir> [--export]
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    if "--out" in a:
        out = a[a.index("--out") + 1]
    os.makedirs(out, exist_ok=True)
    return out, ("--export" in a), a


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()


def hexrgb(h):
    h = h.lstrip("#")
    return [(int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)] + [1.0]


_MATS = {}


def mat(name, color="#FFFFFF", rough=0.6, metal=0.0, emit=0.0, transmission=0.0, coat=0.0, rainbow=False, alpha=1.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = hexrgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit > 0:
        b.inputs["Emission Color"].default_value = hexrgb(color)
        b.inputs["Emission Strength"].default_value = emit
    if transmission > 0:
        b.inputs["Transmission Weight"].default_value = transmission
        b.inputs["IOR"].default_value = 1.45
    if coat > 0:
        b.inputs["Coat Weight"].default_value = coat
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    if rainbow:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.6
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        nt.links.new(lw.outputs["Facing"], add.inputs[0])
        nt.links.new(sep.outputs["X"], add.inputs[1])
        add2 = nt.nodes.new("ShaderNodeMath")
        add2.operation = "ADD"
        nt.links.new(add.outputs[0], add2.inputs[0])
        nt.links.new(sep.outputs["Z"], add2.inputs[1])
        fr = nt.nodes.new("ShaderNodeMath")
        fr.operation = "FRACT"
        nt.links.new(add2.outputs[0], fr.inputs[0])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cols = ["#FF6FB5", "#FFD166", "#7CFFB2", "#5CD6FF", "#B28CFF", "#FF6FB5"]
        while len(cr.elements) < len(cols):
            cr.elements.new(0.5)
        for i, c in enumerate(cols):
            cr.elements[i].position = i / (len(cols) - 1)
            cr.elements[i].color = hexrgb(c)
        nt.links.new(fr.outputs[0], ramp.inputs[0])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.35
        b.inputs["Metallic"].default_value = 0.5
        b.inputs["Roughness"].default_value = 0.25
    _MATS[name] = m
    return m


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_obj(name, verts, faces, material=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = link(bpy.data.objects.new(name, me))
    if material is not None:
        o.data.materials.append(material)
    return o


def apply_tf(o):
    o.data.transform(o.matrix_basis)
    o.matrix_basis.identity()


def place(o, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o.scale = scale
    o.rotation_euler = [math.radians(v) for v in rot]
    o.location = loc
    apply_tf(o)
    return o


def fix_normals(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


def rounded_rect(w, h, r, seg=5):
    r = max(1e-3, min(r, w / 2 - 1e-4, h / 2 - 1e-4))
    pts = []
    for cx, cy, a0 in [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)]:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def prism(name, pts, depth, material=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Extrude a 2D outline (X/Y) from z=0 to z=depth, then rotate/move. rot=(90,0,0) stands it up facing -Y."""
    n = len(pts)
    verts = [(x, y, 0.0) for x, y in pts] + [(x, y, depth) for x, y in pts]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    o = mesh_obj(name, verts, faces, material)
    place(o, loc, rot)
    fix_normals(o)
    return o


def panel(name, w, h, depth, r, material, loc, seg=5):
    """Upright rounded panel in the X/Z plane, front face at y = loc.y - depth/2 (faces -Y)."""
    return prism(name, rounded_rect(w, h, r, seg), depth, material,
                 loc=(loc[0], loc[1] + depth / 2, loc[2]), rot=(90, 0, 0))


def box(name, size, loc=(0, 0, 0), material=None, bevel=0.0, seg=2, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    o.scale = size
    apply_tf(o)
    if bevel > 0:
        md = o.modifiers.new("bev", "BEVEL")
        md.width = bevel
        md.segments = seg
        md.limit_method = "ANGLE"
        apply_mods(o)
    place(o, loc, rot)
    if material is not None:
        o.data.materials.append(material)
    return o


def cyl(name, r, depth, loc=(0, 0, 0), material=None, verts=16, rot=(0, 0, 0), r2=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r,
                          radius2=r if r2 is None else r2, depth=depth)
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    place(o, loc, rot)
    if material is not None:
        o.data.materials.append(material)
    return o


def sphere(name, r, loc=(0, 0, 0), material=None, seg=16, rings=8, scale=(1, 1, 1)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    o.scale = scale
    apply_tf(o)
    place(o, loc)
    if material is not None:
        o.data.materials.append(material)
    return o


def torus(name, R, r, loc=(0, 0, 0), material=None, seg=24, rseg=8, rot=(0, 0, 0)):
    verts, faces = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            verts.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    for i in range(seg):
        for j in range(rseg):
            i1, j1 = (i + 1) % seg, (j + 1) % rseg
            faces.append((i * rseg + j, i1 * rseg + j, i1 * rseg + j1, i * rseg + j1))
    o = mesh_obj(name, verts, faces, material)
    place(o, loc, rot)
    return o


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)


def join(objs, name):
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.data.name = name
    return o


def star_pts(r_out, r_in, n=5, rot=90):
    return [((r_out if i % 2 == 0 else r_in) * math.cos(math.radians(rot + 180.0 * i / n)),
             (r_out if i % 2 == 0 else r_in) * math.sin(math.radians(rot + 180.0 * i / n))) for i in range(2 * n)]


def circle_pts(r, n=20):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def bounds(objs):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, w))
            mx = Vector(map(max, mx, w))
    return mn, mx


def to_floor(o):
    """Move object so its bounding box sits on z=0, centred on X/Y."""
    mn, mx = bounds([o])
    o.location = (-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z)
    apply_tf(o)


# ---------------------------------------------------------------- rendering

def setup_render(res=640):
    sc = bpy.context.scene
    for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = e
            break
        except Exception:
            pass
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = hexrgb("#DCE5EE")
    bg.inputs["Strength"].default_value = 1.0
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    for nm, en, rot in (("sun", 3.0, (50, 10, 35)), ("fill", 1.0, (60, 0, -150))):
        L = bpy.data.lights.new(nm, "SUN")
        L.energy = en
        lo = link(bpy.data.objects.new(nm, L))
        lo.rotation_euler = [math.radians(v) for v in rot]
    cam = bpy.data.cameras.new("cam")
    cam.lens = 60
    co = link(bpy.data.objects.new("cam", cam))
    sc.camera = co
    return co


VIEWS = [("front", 0, 6), ("back", 180, 6), ("left", -90, 6), ("right", 90, 6), ("three_quarter", -35, 24),
         ("top", 0, 89)]


def look_at(cam, target, az_deg, el_deg, dist):
    az, el = math.radians(az_deg), math.radians(el_deg)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = target + d * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


def turnaround(objs, prefix, cam, views=VIEWS):
    sc = bpy.context.scene
    keep = set(objs)
    for o in sc.objects:
        if o.type == "MESH":
            o.hide_render = o not in keep
    mn, mx = bounds(objs)
    c = (mn + mx) / 2
    dist = ((mx - mn).length / 2) / math.tan(math.radians(15)) * 1.05
    paths = []
    for name, az, el in views:
        look_at(cam, c, az, el, dist)
        p = "%s_%s.png" % (prefix, name)
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    return paths


def contact_sheet(paths, out_path, cols=3):
    imgs = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        imgs.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    h, w = imgs[0].shape[:2]
    rows = (len(imgs) + cols - 1) // cols
    pad = 6
    sheet = np.ones(((h + pad) * rows + pad, (w + pad) * cols + pad, 4), dtype=np.float32)
    sheet[..., :3] = 0.2
    H = sheet.shape[0]
    for i, a in enumerate(imgs):
        r, cc = divmod(i, cols)
        y0 = H - (r + 1) * (h + pad)
        x0 = pad + cc * (w + pad)
        sheet[y0:y0 + h, x0:x0 + w] = a
    img = bpy.data.images.new("sheet", sheet.shape[1], H, alpha=True)
    img.pixels = sheet.ravel()
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out_path


# ---------------------------------------------------------------- LOD + export

def make_lod(o, ratio, name=None):
    c = o.copy()
    c.data = o.data.copy()
    c.name = name or (o.name + "_LOD1")
    link(c)
    md = c.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    apply_mods(c)
    return c


def export_fbx(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_render = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_unit_scale=True, global_scale=1.0,
                             axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_mesh_modifiers=True,
                             bake_anim=False, object_types={"MESH"})
