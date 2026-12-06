"""build_water_fx.py  (world-builder, 2026-12-06): Crumbton ocean surface detail + shoreline foam.

Everything is generated in Blender (numpy in Blender's Python + bpy images/meshes) so the textures are tileable by
construction (FFT band-limited noise is periodic on the tile):

  water_ripple_color.png    512x512 RGBA  soft swell crests (light) + troughs (dark teal), low alpha. Texture layer 1.
  water_sparkle_color.png   512x512 RGBA  sparse sun glints on thin ripple ridges. Texture layer 2 (other direction).
  water_ripple_normal.png   512x512       tangent-space normal of the same swell field (kept for a future
                                          SurfaceAppearance water plane; a Roblox Texture instance can't use it).
  foam_strip_color.png      512x128 RGBA  shore foam: U tiles along the strip, V 0 = beach edge -> 1 = sea.
  foam_strip_normal.png     512x128       bubble normal detail.   foam_strip_roughness.png  512x128
  fx_foam_strip.fbx (+_LOD1)              16 x 8 stud ribbon, origin at centre, U = one tile per 16 studs.

Run:  & $blender --background --factory-startup --python build_water_fx.py -- --out "$PWD\\out"
Outputs: out/water_fx/*.png, out/fbx/water_fx/*.fbx, out/previews/water_fx_*.png
"""
import os
import sys
import argparse

import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(HERE, "out"))
    return p.parse_args(argv)


RNG = np.random.default_rng(20261206)


# ---------------------------------------------------------------- periodic noise
def band_noise(h, w, lo, hi, aniso=(1.0, 1.0)):
    """Tileable noise: random spectrum in the ring lo..hi (cycles per tile), inverse FFT. Returns -1..1."""
    fy = np.fft.fftfreq(h)[:, None] * h * aniso[1]
    fx = np.fft.fftfreq(w)[None, :] * w * aniso[0]
    r = np.sqrt(fx * fx + fy * fy)
    amp = np.exp(-0.5 * ((r - (lo + hi) / 2) / max((hi - lo) / 2, 0.5)) ** 2)
    amp[0, 0] = 0
    spec = amp * np.exp(2j * np.pi * RNG.random((h, w)))
    n = np.real(np.fft.ifft2(spec))
    return n / (np.abs(n).max() + 1e-9)


def ridge(n, power):
    return (1.0 - np.abs(n)) ** power


def smooth(a, e0, e1):
    t = np.clip((a - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def normal_from_height(hgt, strength):
    gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * 0.5 * strength
    gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * 0.5 * strength
    nz = np.ones_like(hgt)
    l = np.sqrt(gx * gx + gy * gy + nz * nz)
    return np.stack([(-gx / l) * 0.5 + 0.5, (-gy / l) * 0.5 + 0.5, (nz / l) * 0.5 + 0.5], -1)


# ---------------------------------------------------------------- images
def save_png(name, rgba, folder, non_color=False):
    h, w = rgba.shape[:2]
    if rgba.shape[2] == 3:
        rgba = np.concatenate([rgba, np.ones((h, w, 1))], -1)
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    # numpy row 0 = top of the picture; Blender pixel row 0 = bottom
    img.pixels.foreach_set(np.ascontiguousarray(np.flipud(rgba).astype(np.float32)).ravel())
    path = os.path.join(folder, name + ".png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    return img, path


def ripple_maps():
    S = 512
    swell = band_noise(S, S, 3, 6, aniso=(1.0, 1.6))       # long soft swell, stretched across the wind
    chop = band_noise(S, S, 10, 18)                          # small chop
    web = ridge(band_noise(S, S, 7, 12), 10)                 # caustic-like ripple web on crests
    hgt = swell * 0.7 + chop * 0.3
    crest = smooth(hgt, 0.15, 0.75)
    trough = smooth(-hgt, 0.25, 0.85)
    light = np.clip(crest * 0.55 + web * crest * 0.9 + web * 0.18, 0, 1)
    dark = trough * 0.6
    a = np.clip(light * 0.75 + dark * 0.3, 0, 0.85)
    lc = np.array([0.86, 0.98, 1.0])
    dc = np.array([0.04, 0.30, 0.42])
    mix = (light / (light + dark + 1e-6))[..., None]
    rgb = dc * (1 - mix) + lc * mix
    color = np.concatenate([rgb, a[..., None]], -1)
    normal = normal_from_height(hgt, 6.0)
    # sparkle: thin bright glints where a fast ridge field crosses the crests, sparse mask
    glint = ridge(band_noise(S, S, 22, 40), 40) * ridge(band_noise(S, S, 22, 40), 6) * smooth(band_noise(S, S, 4, 8), 0.35, 0.8)
    glint = np.clip(glint * 3.0, 0, 1)
    sp = np.concatenate([np.ones((S, S, 3)) * np.array([1.0, 0.99, 0.94]), (glint * 0.95)[..., None]], -1)
    return color, sp, normal


def foam_maps():
    W, H = 512, 128
    u = np.linspace(0, 1, W, endpoint=False)[None, :]
    v = (np.arange(H) + 0.5)[:, None] / H              # 0 = beach edge (top row), 1 = sea side
    edge_wob = band_noise(H, W, 2, 5)[H // 2][None, :]  # periodic in U only (one row of a periodic field)
    band_c = 0.24 + 0.07 * edge_wob                      # dense foam line position
    dense = np.exp(-((v - band_c) / 0.11) ** 2) * 1.15
    cells = ridge(band_noise(H, W, 14, 24, aniso=(1.0, 4.0)), 3)          # lacy bubble network
    lace = smooth(cells, 0.55, 0.85) * smooth(1 - v, 0.05, 0.75) * (v > band_c)
    bubbles = smooth(band_noise(H, W, 30, 48, aniso=(1.0, 4.0)), 0.55, 0.9) * smooth(1 - v, 0.2, 0.9)
    wash = smooth(v, 0.0, 0.16) * smooth(band_c - v + 0.05, 0.0, 0.1) * 0.35   # thin wet sheen beach-side
    a = np.clip(dense * (0.85 + 0.15 * cells) + lace * 0.7 + bubbles * 0.45 + wash, 0, 1)
    a *= smooth(v, 0.0, 0.06) * smooth(1 - v, 0.0, 0.12)
    tint = np.clip(1 - a, 0, 1)[..., None]
    rgb = np.array([0.97, 0.99, 1.0]) * (1 - tint * 0.25) + np.array([0.70, 0.92, 0.95]) * tint * 0.25
    color = np.concatenate([rgb, a[..., None]], -1)
    normal = normal_from_height(a, 3.0)
    rough = np.repeat((0.35 + 0.45 * a)[..., None], 3, -1)
    return color, normal, rough


# ---------------------------------------------------------------- strip mesh
def strip_mesh(name, nx, nz, length=16.0, width=8.0):
    verts, faces, uvs = [], [], []
    for j in range(nz + 1):
        for i in range(nx + 1):
            x = -length / 2 + length * i / nx
            y = -width / 2 + width * j / nz                  # Blender Y = Roblox -Z after export (-Y beach side)
            verts.append((x, y, 0.0))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vx, vy, _ = verts[me.loops[li].vertex_index]
            uv.data[li].uv = ((vx + length / 2) / length, 1 - (vy + width / 2) / width)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def material(name, color_img, normal_img=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = color_img
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if normal_img is not None:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = normal_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        m.blend_method = "BLEND"
    return m


def preview(out_dir, ripple_img, sparkle_img, foam_mat):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.render.film_transparent = False
    world = bpy.data.worlds.new("W") if sc.world is None else sc.world
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.8, 1.0, 1)
    # sea base + tiled ripple + sparkle layers
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 18, -0.05))
    sea = bpy.context.active_object
    sm = bpy.data.materials.new("Sea")
    sm.use_nodes = True
    sb = sm.node_tree.nodes["Principled BSDF"]
    sb.inputs["Base Color"].default_value = (0.02, 0.32, 0.42, 1)
    sea.data.materials.append(sm)
    for k, img in enumerate((ripple_img, sparkle_img)):
        bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 18, 0.01 + 0.01 * k))
        p = bpy.context.active_object
        for loop in p.data.uv_layers.active.data:
            loop.uv = (loop.uv[0] * 4, loop.uv[1] * 4)
        mat = material("Layer%d" % k, img)
        mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0
        p.data.materials.append(mat)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, -44, 0.2))
    sand = bpy.context.active_object
    sdm = bpy.data.materials.new("Sand")
    sdm.use_nodes = True
    sdm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.85, 0.74, 0.52, 1)
    sand.data.materials.append(sdm)
    for i in range(-3, 3):
        s = strip_mesh("prev_foam_%d" % i, 8, 2)
        s.location = (i * 16 + 8, -3.2, 0.05)
        s.data.materials.append(foam_mat)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    cam.location = (0, -30, 16)
    cam.rotation_euler = (np.radians(62), 0, 0)
    sc.camera = cam
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (np.radians(40), 0, np.radians(30))
    sc.collection.objects.link(sun)
    sc.render.filepath = os.path.join(out_dir, "water_fx_preview.png")
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath


def main():
    a = args()
    tex_dir = os.path.join(a.out, "water_fx")
    fbx_dir = os.path.join(a.out, "fbx", "water_fx")
    prev_dir = os.path.join(a.out, "previews")
    for d in (tex_dir, fbx_dir, prev_dir):
        os.makedirs(d, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    rc, sp, rn = ripple_maps()
    fc, fn, fr = foam_maps()
    ripple_img, _ = save_png("water_ripple_color", rc, tex_dir)
    sparkle_img, _ = save_png("water_sparkle_color", sp, tex_dir)
    save_png("water_ripple_normal", rn, tex_dir, non_color=True)
    foam_img, _ = save_png("foam_strip_color", fc, tex_dir)
    foam_n, _ = save_png("foam_strip_normal", fn, tex_dir, non_color=True)
    save_png("foam_strip_roughness", fr, tex_dir, non_color=True)

    from export_fbx import _export
    foam_mat = material("FoamStrip", foam_img, foam_n)
    for name, nx, nz in (("fx_foam_strip", 8, 2), ("fx_foam_strip_LOD1", 2, 1)):
        bpy.ops.object.select_all(action="DESELECT")
        ob = strip_mesh(name, nx, nz)
        ob.data.materials.append(foam_mat)
        ob.select_set(True)
        _export(os.path.join(fbx_dir, name + ".fbx"), 0.01, embed=False)
        print("[water_fx] %s tris %d" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))
        bpy.data.objects.remove(ob)
    try:
        print("[water_fx] preview", preview(prev_dir, ripple_img, sparkle_img, foam_mat))
    except Exception as exc:  # previews are optional
        print("[water_fx] preview failed:", exc)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(tex_dir, "water_fx.blend"))
    print("[water_fx] done", tex_dir)


main()
