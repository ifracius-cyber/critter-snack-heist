"""Crumbton cartoon skybox: six 1024 cube faces for a Roblox Sky + a stylized warm sun texture.

    blender --background --factory-startup --python build_skybox.py -- --out <dir>

Look: bright saturated blue sky (smooth gradient, lighter at the horizon), puffy painted cartoon cumulus clouds with
hard-edged toon shading (3 flat bands: white / pale blue / lavender shadow, lit from the in-game sun direction),
a low cloud bank on the horizon, a soft warm glow around the sun. Original art, no photo sources.

Face orientation was measured in Studio with labelled test faces (2026-12-06). Roblox world axes:
    SkyboxFt looks -Z, SkyboxBk +Z, SkyboxLf +X, SkyboxRt -X (image right = Roblox +X / +Z / -X / -Z respectively,
    image top = +Y); SkyboxUp: image top = +X, image right = -Z; SkyboxDn: image top = -X, image right = -Z.
Sun: Lighting.ClockTime 14.5 at GeographicLatitude 30 -> GetSunDirection() = (-0.605, 0.788, 0.113) (Roblox).

Outputs: <out>/sky/crumbton_sky_{Bk,Dn,Ft,Lf,Rt,Up}.png (1024), <out>/sky/crumbton_sun.png (256 RGBA),
<out>/previews/sky_faces.png (cross layout) + sky_strip.png (the four horizon faces side by side).
"""

import math
import os
import random
import sys

SUN_ROBLOX = (-0.6048, 0.7883, 0.1132)
RES = 1024


def r2b(v):
    """Roblox (X, Y, Z) -> Blender (X, -Z, Y)."""
    return (v[0], -v[2], v[1])


# face: (forward, right, up) in Roblox axes
FACES = {
    "Ft": ((0, 0, -1), (1, 0, 0), (0, 1, 0)),
    "Lf": ((1, 0, 0), (0, 0, 1), (0, 1, 0)),
    "Bk": ((0, 0, 1), (-1, 0, 0), (0, 1, 0)),
    "Rt": ((-1, 0, 0), (0, 0, -1), (0, 1, 0)),
    "Up": ((0, 1, 0), (0, 0, -1), (1, 0, 0)),
    "Dn": ((0, -1, 0), (0, 0, -1), (-1, 0, 0)),
}


def _hex(h, a=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (lin[0], lin[1], lin[2], a)


def world_shader(bpy, sun_b):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("cartoon_sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    nt.links.new(tc.outputs["Generated"], nrm.inputs[0])
    nt.links.new(nrm.outputs["Vector"], sep.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.02
    mr.inputs["From Max"].default_value = 1.0
    mr.clamp = True
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, _hex("#D4F1FF")
    els[1].position, els[1].color = 1.0, _hex("#2272E0")
    for pos, col in ((0.05, "#A8E0FF"), (0.22, "#6BC0FF"), (0.55, "#3F96F2")):
        e = els.new(pos)
        e.color = _hex(col)
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    # warm glow around the sun direction
    sunv = nt.nodes.new("ShaderNodeCombineXYZ")
    sunv.inputs[0].default_value, sunv.inputs[1].default_value, sunv.inputs[2].default_value = sun_b
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(nrm.outputs["Vector"], dot.inputs[0])
    nt.links.new(sunv.outputs["Vector"], dot.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    mx0 = nt.nodes.new("ShaderNodeMath")
    mx0.operation = "MAXIMUM"
    mx0.inputs[1].default_value = 0.0
    nt.links.new(dot.outputs["Value"], mx0.inputs[0])
    nt.links.new(mx0.outputs["Value"], pw.inputs[0])
    pw.inputs[1].default_value = 22.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    sc = nt.nodes.new("ShaderNodeMath")
    sc.operation = "MULTIPLY"
    sc.inputs[1].default_value = 0.8
    nt.links.new(pw.outputs["Value"], sc.inputs[0])
    nt.links.new(sc.outputs["Value"], mix.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = _hex("#FFF1C2")
    nt.links.new(mix.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return world


def toon_material(bpy, sun_b):
    mat = bpy.data.materials.new("toon_cloud")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    # Unlit toon bands from the surface normal (no shadow maps, so no self-shadow streaks):
    # fac = 0.5 + 0.5 * dot(N, normalize(0.6 * up + 0.4 * sun))
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    key = nt.nodes.new("ShaderNodeCombineXYZ")
    kv = [0.6 * u + 0.4 * s for u, s in zip((0.0, 0.0, 1.0), sun_b)]
    kl = math.sqrt(sum(c * c for c in kv))
    key.inputs[0].default_value, key.inputs[1].default_value, key.inputs[2].default_value = [c / kl for c in kv]
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    nt.links.new(key.outputs["Vector"], dot.inputs[1])
    fac = nt.nodes.new("ShaderNodeMapRange")
    fac.inputs["From Min"].default_value = -1.0
    fac.inputs["From Max"].default_value = 1.0
    nt.links.new(dot.outputs["Value"], fac.inputs["Value"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, _hex("#A9B5EA")
    els[1].position, els[1].color = 0.52, _hex("#FFFFFF")
    e = els.new(0.36)
    e.color = _hex("#DCE6FB")
    nt.links.new(fac.outputs["Result"], ramp.inputs["Fac"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_cloud(bpy, bmesh, name, centre, width, height, rng, mat, coll, flat=True):
    """Cumulus: a row of overlapping spheres (big in the middle) + a flattened base; billboarded toward the origin."""
    from mathutils import Matrix, Vector
    c = Vector(centre)
    fwd = (-c).normalized()                     # toward the camera
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fwd).normalized()
    bm = bmesh.new()
    n = rng.randint(5, 8)
    puffs = []
    for i in range(n):
        t = (i / (n - 1)) * 2 - 1 if n > 1 else 0
        r = height * (0.55 - 0.28 * abs(t) ** 1.4) * rng.uniform(0.85, 1.15)
        x = t * width * 0.42 + rng.uniform(-0.04, 0.04) * width
        z = r * 0.35 + rng.uniform(-0.05, 0.12) * height
        y = rng.uniform(-0.15, 0.15) * width * 0.3
        puffs.append((x, y, z, r))
    for _ in range(rng.randint(2, 4)):       # top puffs
        x = rng.uniform(-0.22, 0.22) * width
        r = height * rng.uniform(0.3, 0.42)
        puffs.append((x, rng.uniform(-0.1, 0.1) * width * 0.3, height * rng.uniform(0.45, 0.65), r))
    if flat:
        puffs.append((0.0, 0.0, height * 0.12, None))   # base slab marker
    for x, y, z, r in puffs:
        if r is None:
            mtx = Matrix.Diagonal((width * 0.5, width * 0.22, height * 0.22, 1.0))
        else:
            mtx = Matrix.Diagonal((r, r, r * 0.88, 1.0))
        geom = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1.0)
        verts = geom["verts"]
        bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector((x, y, z))) @ mtx, verts=verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    rot = Matrix((right, fwd * -1, up)).transposed()   # local x -> right, local y -> away, local z -> up
    ob.matrix_world = Matrix.Translation(c) @ rot.to_4x4()
    coll.objects.link(ob)
    return ob


def sun_texture(bpy, path, n=256):
    import numpy as np
    Y, X = np.mgrid[0:n, 0:n]
    d = np.sqrt((X - n / 2 + 0.5) ** 2 + (Y - n / 2 + 0.5) ** 2) / (n / 2)
    core = d < 0.42
    ring = (d >= 0.42) & (d < 0.5)
    glow = np.clip(1 - (d - 0.5) / 0.5, 0, 1) ** 2.2 * 0.75
    rgb = np.zeros((n, n, 3), np.float32)
    a = np.zeros((n, n), np.float32)
    rgb[...] = np.array([1.0, 0.86, 0.45])
    rgb[core] = np.array([1.0, 0.98, 0.84])
    rgb[ring] = np.array([1.0, 0.9, 0.55])
    a[core | ring] = 1.0
    halo = ~(core | ring)
    a[halo] = glow[halo]
    img = bpy.data.images.new("_sun", n, n, alpha=True)
    img.pixels.foreach_set(np.concatenate([rgb, a[..., None]], -1).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def main():
    import bpy
    import bmesh
    from mathutils import Matrix, Vector
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = os.path.abspath(argv[argv.index("--out") + 1]) if "--out" in argv else os.path.join(os.getcwd(), "out")
    sky_dir = os.path.join(out, "sky")
    prev_dir = os.path.join(out, "previews")
    os.makedirs(sky_dir, exist_ok=True)
    os.makedirs(prev_dir, exist_ok=True)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    scene = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue
    try:
        scene.eevee.taa_render_samples = 32
    except AttributeError:
        pass
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x = scene.render.resolution_y = RES
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    sun_b = Vector(r2b(SUN_ROBLOX)).normalized()
    world_shader(bpy, tuple(sun_b))
    coll = bpy.data.collections.new("clouds")
    scene.collection.children.link(coll)
    mat = toon_material(bpy, tuple(sun_b))
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.4
    sun.data.angle = 0.0
    sun.data.use_shadow = False
    coll.objects.link(sun)
    sun.rotation_euler = (-sun_b).to_track_quat("-Z", "Y").to_euler()
    # keep the world from lighting the clouds (flat toon bands come from the sun only)
    try:
        scene.world.light_settings.distance = 0
    except AttributeError:
        pass
    rng = random.Random(7)
    D = 900.0
    sun_az = math.atan2(sun_b.y, sun_b.x)
    k = 0
    # main ring of cumulus (elevation 5-24 deg), gaps kept around the sun azimuth
    az = rng.uniform(0, 2 * math.pi)
    while k < 13:
        az += rng.uniform(0.38, 0.62)
        el = math.radians(rng.uniform(6, 22))
        if abs((az - sun_az + math.pi) % (2 * math.pi) - math.pi) < 0.25 and el > math.radians(14):
            continue
        dirv = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        w = rng.uniform(280, 440)
        make_cloud(bpy, bmesh, "cu_%d" % k, dirv * D, w, w * rng.uniform(0.36, 0.48), rng, mat, coll)
        k += 1
    # a few high small puffs (30-55 deg)
    for i in range(8):
        az = rng.uniform(0, 2 * math.pi)
        el = math.radians(rng.uniform(30, 55))
        if abs((az - sun_az + math.pi) % (2 * math.pi) - math.pi) < 0.5:
            az += 1.2
        dirv = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        w = rng.uniform(170, 260)
        make_cloud(bpy, bmesh, "hi_%d" % i, dirv * D, w, w * 0.38, rng, mat, coll)
    # horizon bank: many low humps all around (elevation ~1-4 deg)
    for i in range(30):
        az = 2 * math.pi * i / 30 + rng.uniform(-0.05, 0.05)
        el = math.radians(rng.uniform(0.5, 2.5))
        dirv = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        w = rng.uniform(300, 420)
        make_cloud(bpy, bmesh, "bank_%d" % i, dirv * (D * 1.15), w, w * 0.3, rng, mat, coll)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.angle = math.pi / 2
    cam.data.clip_start = 1.0
    cam.data.clip_end = 5000
    paths = {}
    for face, (fwd, right, up) in FACES.items():
        f, r, u = Vector(r2b(fwd)), Vector(r2b(right)), Vector(r2b(up))
        rot = Matrix((r, u, -f)).transposed()
        cam.matrix_world = rot.to_4x4()
        p = os.path.join(sky_dir, "crumbton_sky_%s.png" % face)
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths[face] = p
    sun_texture(bpy, os.path.join(sky_dir, "crumbton_sun.png"))
    # previews: horizon strip (Ft, Lf, Bk, Rt = -Z, +X, +Z, -X going clockwise seen from above) + cross
    import numpy as np
    imgs = {}
    for face, p in paths.items():
        im = bpy.data.images.load(p)
        a = np.array(im.pixels[:], np.float32).reshape(RES, RES, 4)
        imgs[face] = a[::4, ::4]
        bpy.data.images.remove(im)
    s = RES // 4
    strip = np.concatenate([imgs[f] for f in ("Rt", "Ft", "Lf", "Bk")], 1)
    cross = np.ones((3 * s, 4 * s, 4), np.float32)
    cross[s:2 * s, :] = strip
    cross[2 * s:3 * s, s:2 * s] = np.rot90(imgs["Up"], 1)
    cross[0:s, s:2 * s] = np.rot90(imgs["Dn"], -1)
    for name, arr in (("sky_strip.png", strip), ("sky_faces.png", cross)):
        h, w = arr.shape[:2]
        im = bpy.data.images.new("_p", w, h, alpha=True)
        im.pixels.foreach_set(np.ascontiguousarray(arr).ravel())
        im.filepath_raw = os.path.join(prev_dir, name)
        im.file_format = "PNG"
        im.save()
    print("sky faces:", paths)


if __name__ == "__main__":
    main()
