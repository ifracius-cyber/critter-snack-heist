"""Blender-only helpers for the realistic PBR prop pipeline (Blender 4.2+ / 5.x).

Used by build_prop_kit.py. Steps per asset:
  1. object from the pure-Python mesh soup, one procedural material per palette zone
     (palette.ensure_pbr_material), outward normals
  2. bevel (angle limited) -> decimate to the tri budget if needed -> triangulate
  3. smooth shading with sharp edges above 40 degrees
  4. Smart UV Project
  5. Cycles bake: Color + Roughness + Metalness (emission trick) and tangent Normal
  6. swap to one image-based material <name>_PBR (what the FBX/Studio import sees)
  7. LOD1 = decimated copy at ~50% tris, same UVs/material
Previews: Eevee renders on a neutral studio backdrop + a contact sheet.
"""

import math
import os

import bmesh
import bpy

import palette

MAPS = ("Color", "Normal", "Roughness", "Metalness")


# ------------------------------------------------------------------ scene helpers

def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights, bpy.data.cameras):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def _activate(obj):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    vl.objects.active = obj
    obj.select_set(True)


def set_engine(prefer_eevee):
    scene = bpy.context.scene
    names = ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE") if prefer_eevee else ("CYCLES",)
    for name in names:
        try:
            scene.render.engine = name
            return name
        except TypeError:
            continue
    scene.render.engine = "CYCLES"
    return "CYCLES"


# ------------------------------------------------------------------ build + geometry

def orient_islands(bm):
    """Make every connected island face outward: flip an island whose signed volume is
    negative. (bmesh.ops.recalc_face_normals guessed wrong on shallow dishes.)"""
    bm.faces.ensure_lookup_table()
    seen = set()
    flipped = 0
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, island = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            island.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        vol = sum(g.calc_area() * g.normal.dot(g.calc_center_median()) for g in island)
        if vol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=island)
            flipped += 1
    return flipped


def make_object(mesh_data, collection):
    name = mesh_data.name
    zones = []
    for c in mesh_data.colors:
        if c not in zones:
            zones.append(c)
    me = bpy.data.meshes.new(name)
    me.from_pydata(mesh_data.verts, [], mesh_data.faces)
    me.polygons.foreach_set("material_index", [zones.index(c) for c in mesh_data.colors])
    me.validate(clean_customdata=False)
    me.update()
    for z in zones:
        me.materials.append(palette.ensure_pbr_material(z))
    bm = bmesh.new()
    bm.from_mesh(me)
    orient_islands(bm)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    return obj


def apply_modifiers(obj):
    """Bake the modifier stack into the mesh without operators (background safe)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    new.name = old.name
    obj.data = new
    if old.users == 0:
        bpy.data.meshes.remove(old)


def triangulate(obj):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    orient_islands(bm)
    bm.to_mesh(me)
    bm.free()
    me.update()


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def bevel(obj, width):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = 2
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(35)
    try:
        mod.use_clamp_overlap = True
    except AttributeError:
        pass
    apply_modifiers(obj)


def decimate_to(obj, target):
    tris = tri_count(obj)
    if tris <= target:
        return tris
    for attempt in range(4):
        ratio = max(min(target / float(tri_count(obj)) * (0.97 - 0.03 * attempt), 1.0), 0.02)
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        try:
            mod.use_collapse_triangulate = True
        except AttributeError:
            pass
        apply_modifiers(obj)
        if tri_count(obj) <= target:
            break
    return tri_count(obj)


def shade(obj, sharp_deg=40.0):
    me = obj.data
    try:
        me.shade_smooth()
    except AttributeError:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    try:
        me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    except (AttributeError, TypeError):
        try:                                     # pre-4.1
            me.use_auto_smooth = True
            me.auto_smooth_angle = math.radians(sharp_deg)
        except AttributeError:
            pass
    me.update()


def smart_uv(obj, margin=0.006):
    _activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=False)
    except TypeError:
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


# ------------------------------------------------------------------ baking

def _new_image(name, size, non_color, fill):
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    img.generated_color = fill
    if non_color:
        try:
            img.colorspace_settings.name = "Non-Color"
        except TypeError:
            img.colorspace_settings.is_data = True
    return img


def _prepare_bake_nodes(mat, image):
    nt = mat.node_tree
    node = nt.nodes.get("CSH_BAKE_IMG")
    if node is None:
        node = nt.nodes.new("ShaderNodeTexImage")
        node.name = "CSH_BAKE_IMG"
        node.location = (900, 400)
    node.image = image
    for n in nt.nodes:
        n.select = False
    node.select = True
    nt.nodes.active = node


def _route_emission(mat, channel):
    """channel: 'Color' | 'Roughness' | 'Metalness' -> emission; None restores the BSDF."""
    nt = mat.node_tree
    out = nt.nodes["CSH_OUT"]
    bsdf = nt.nodes["CSH_BSDF"]
    emit = nt.nodes.get("CSH_EMIT")
    if emit is None:
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.name = "CSH_EMIT"
        emit.location = (600, 300)
    for link in list(emit.inputs["Color"].links):
        nt.links.remove(link)
    if channel is None:
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return
    emit.inputs["Strength"].default_value = 1.0
    if channel == "Color":
        nt.links.new(palette.node_out(nt.nodes["CSH_COLOR"]), emit.inputs["Color"])
    elif channel == "Roughness":
        nt.links.new(palette.node_out(nt.nodes["CSH_ROUGH"]), emit.inputs["Color"])
    else:
        m = bsdf.inputs["Metallic"].default_value
        emit.inputs["Color"].default_value = (m, m, m, 1.0)
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])


def _scale_detail_nodes(obj, mats):
    """AO / thickness / curvature radii follow the asset size (materials are shared)."""
    dims = obj.dimensions
    size = max(min(max(dims), 12.0), 0.3)
    for mat in mats:
        nodes = mat.node_tree.nodes
        if "CSH_AO" in nodes:
            nodes["CSH_AO"].inputs["Distance"].default_value = max(min(size * 0.08, 0.6), 0.05)
        if "CSH_THICK" in nodes:
            nodes["CSH_THICK"].inputs["Distance"].default_value = max(min(size * 0.12, 0.5), 0.06)
        if "CSH_BEVEL" in nodes:
            nodes["CSH_BEVEL"].inputs["Radius"].default_value = max(min(size * 0.012, 0.05), 0.008)


def bake_maps(obj, size, folder, samples=24, margin=8):
    """Bake the 4 PBR maps for obj's procedural materials. Returns {map: path}.
    Color and Roughness use `samples` (AO/curvature/thickness are sampled effects)."""
    scene = bpy.context.scene
    set_engine(prefer_eevee=False)
    scene.cycles.samples = samples
    try:
        scene.cycles.use_denoising = False
    except AttributeError:
        pass
    scene.render.bake.margin = margin
    try:
        scene.render.bake.margin_type = "EXTEND"
    except (AttributeError, TypeError):
        pass
    _activate(obj)
    mats = [s.material for s in obj.material_slots if s.material]
    _scale_detail_nodes(obj, mats)
    paths = {}
    os.makedirs(folder, exist_ok=True)
    for map_name in MAPS:
        non_color = map_name != "Color"
        fill = (0.5, 0.5, 1.0, 1.0) if map_name == "Normal" else (0.0, 0.0, 0.0, 1.0)
        img = _new_image("%s_%s" % (obj.name, map_name), size, non_color, fill)
        for mat in mats:
            _prepare_bake_nodes(mat, img)
            _route_emission(mat, None if map_name == "Normal" else map_name)
        scene.cycles.samples = {"Color": samples, "Roughness": samples, "Normal": 4, "Metalness": 1}[map_name]
        if map_name == "Normal":
            scene.render.bake.normal_space = "TANGENT"
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=margin, use_clear=True)
        else:
            bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True)
        path = os.path.join(folder, "%s_%s.png" % (obj.name, map_name))
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        img.filepath = path
        paths[map_name] = path
    for mat in mats:
        _route_emission(mat, None)
    return paths


def final_material(name, paths):
    """One image-based Principled material, the form the FBX exporter and Studio read."""
    mat_name = name + "_PBR"
    old = bpy.data.materials.get(mat_name)
    if old is not None:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(mat_name)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(map_name, y, non_color):
        img = bpy.data.images.get("%s_%s" % (name, map_name))
        if img is None or not img.filepath:
            img = bpy.data.images.load(paths[map_name], check_existing=True)
        if non_color:
            try:
                img.colorspace_settings.name = "Non-Color"
            except TypeError:
                pass
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        node.location = (-400, y)
        return node

    nt.links.new(tex("Color", 300, False).outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex("Roughness", 0, True).outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tex("Metalness", -300, True).outputs["Color"], bsdf.inputs["Metallic"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.location = (-50, -600)
    nt.links.new(tex("Normal", -600, True).outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def use_single_material(obj, mat):
    me = obj.data
    me.materials.clear()
    me.materials.append(mat)
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.update()


def make_lod(obj, ratio=0.5):
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = obj.name + "_LOD1"
    lod.data.name = obj.name + "_LOD1"
    for coll in obj.users_collection:
        coll.objects.link(lod)
    mod = lod.modifiers.new("Decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    try:
        mod.use_collapse_triangulate = True
    except AttributeError:
        pass
    apply_modifiers(lod)
    triangulate(lod)
    shade(lod)
    return lod


# ------------------------------------------------------------------ previews

def _look_at(obj, target):
    from mathutils import Vector
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _studio(scene):
    """Neutral grey cyclorama, three area lights, grey world."""
    stage = bpy.data.collections.new("_preview_stage")
    scene.collection.children.link(stage)
    me = bpy.data.meshes.new("_backdrop")
    bm = bmesh.new()
    prof = [(-1.0, 0.0), (0.6, 0.0)] + [(0.6 + 0.4 * math.sin(math.radians(a)), 0.4 - 0.4 * math.cos(math.radians(a)))
                                        for a in range(15, 91, 15)] + [(1.0, 1.2)]
    rows = []
    for y, z in prof:
        rows.append([bm.verts.new((x, y, z)) for x in (-1.5, 1.5)])
    for i in range(len(rows) - 1):
        bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth() if hasattr(me, "shade_smooth") else None
    mat = bpy.data.materials.new("_backdrop_mat")
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (0.32, 0.32, 0.33, 1.0)
        b.inputs["Roughness"].default_value = 0.7
    me.materials.append(mat)
    backdrop = bpy.data.objects.new("_backdrop", me)
    stage.objects.link(backdrop)

    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    cam.data.lens = 60
    stage.objects.link(cam)
    scene.camera = cam
    lights = []
    for name, energy, size in (("_key", 1.0, 1.0), ("_fill", 0.35, 1.5), ("_rim", 0.7, 0.8)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        stage.objects.link(lo)
        lights.append((lo, energy))
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.42, 0.43, 0.45, 1.0)
        bg.inputs["Strength"].default_value = 0.8
    return backdrop, cam, lights


def render_previews(objects, folder, res=512):
    """objects: list of LOD0 objects. Writes <name>.png per asset and contact_sheet.png."""
    from mathutils import Vector
    scene = bpy.context.scene
    os.makedirs(folder, exist_ok=True)
    engine = set_engine(prefer_eevee=True)
    if engine == "CYCLES":
        scene.cycles.samples = 48
    else:
        for attr, val in (("taa_render_samples", 48),):
            try:
                setattr(scene.eevee, attr, val)
            except AttributeError:
                pass
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    backdrop, cam, lights = _studio(scene)
    all_objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
    written = []
    for obj in objects:
        for o in all_objs:
            o.hide_render = o is not obj
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
        hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
        center = (lo + hi) / 2.0
        radius = max((hi - lo).length / 2.0, 0.3)
        span = radius * 4.0
        backdrop.scale = (span, span, span)
        backdrop.location = (center.x, center.y - span * 0.2, lo.z)
        fov = 2.0 * math.atan(cam.data.sensor_width / (2.0 * cam.data.lens))
        dist = radius / math.sin(fov / 2.0) * 1.08
        d = Vector((0.45, -1.0, 0.55)).normalized()
        cam.location = center + d * dist
        _look_at(cam, center)
        s = radius
        for (lo_obj, energy), offset in zip(lights, ((2.2, -2.6, 3.0), (-3.0, -1.6, 1.4), (0.5, 3.0, 2.6))):
            lo_obj.location = center + Vector(offset) * s
            lo_obj.data.size = 2.0 * s
            lo_obj.data.energy = 220.0 * energy * s * s
            _look_at(lo_obj, center)
        scene.render.filepath = os.path.join(folder, obj.name + ".png")
        bpy.ops.render.render(write_still=True)
        written.append(scene.render.filepath)
    for o in all_objs:
        o.hide_render = False
    contact_sheet(written, os.path.join(folder, "contact_sheet.png"))
    return written


def contact_sheet(paths, out_path, tile=256, cols=7):
    import numpy as np
    rows = int(math.ceil(len(paths) / float(cols)))
    sheet = np.full((rows * tile, cols * tile, 4), 0.12, dtype=np.float32)
    sheet[..., 3] = 1.0
    for i, p in enumerate(paths):
        img = bpy.data.images.load(p, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        step = max(1, w // tile)
        px = px[::step, ::step][:tile, :tile]
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * tile        # Blender pixel rows start at the bottom
        sheet[y0:y0 + px.shape[0], c * tile:c * tile + px.shape[1]] = px
        bpy.data.images.remove(img)
    out = bpy.data.images.new("_contact", width=cols * tile, height=rows * tile, alpha=False)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = out_path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    return out_path
