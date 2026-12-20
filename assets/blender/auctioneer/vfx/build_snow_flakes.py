"""Falling-snow VFX for the intro (owner 2026-12-20: "Add snow falling down too"; VFX are made in Blender).

Research notes (stylized snow in games): falling snow is a lot of small camera-facing sprites, usually two or three
layers at low rates instead of one dense emitter; stylized games keep the art in a small grid (2x2 / 4x4) and let the
particle system add size, spin and fade. Roblox plays a Grid2x2 sheet per emitter; FlipbookStartRandom with framerate 0
keeps each particle on one random design.

Two 512 px sheets, white on transparent so Studio can tint them:
  snow_crystals.png  2x2 cartoon six-arm crystals, each a white flake over a pale-blue outline (near layer)
  snow_soft.png      2x2 soft flakes: two fluffy clumps and two round bokeh flakes (mid and far layers)
Plus previews: both sheets on navy, and a mock night-alley frame full of falling flakes.

  blender --background --factory-startup --python vfx/build_snow_flakes.py -- --out <ABSOLUTE out/vfx dir>
"""
import bpy, math, os, sys, random

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[ARGS.index("--out") + 1]
os.makedirs(OUT, exist_ok=True)
PREV = os.path.join(OUT, "previews")
os.makedirs(PREV, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filter_size = 1.2
    return sc


def emit_mat(name, rgb, strength=1.0, alpha_tex=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    if alpha_tex is None:
        nt.links.new(em.outputs[0], out.inputs[0])
    else:
        # radial falloff from a spherical gradient in object space
        tc = nt.nodes.new("ShaderNodeTexCoord")
        grad = nt.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "SPHERICAL"
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp.color_ramp.elements[1].position = alpha_tex
        ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tc.outputs["Object"], grad.inputs[0])
        nt.links.new(grad.outputs["Fac"], ramp.inputs[0])
        nt.links.new(ramp.outputs["Color"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        elif hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
    return m


WHITE = (1.0, 1.0, 1.0)
EDGE = (0.62, 0.80, 1.0)


def bar(verts, faces, x0, y0, x1, y1, w):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    i = len(verts)
    verts += [(x0 + nx, y0 + ny, 0), (x1 + nx, y1 + ny, 0), (x1 - nx, y1 - ny, 0), (x0 - nx, y0 - ny, 0)]
    faces.append((i, i + 1, i + 2, i + 3))


def hexagon(verts, faces, cx, cy, r, rot=0.0):
    i = len(verts)
    verts.append((cx, cy, 0))
    for k in range(6):
        a = rot + k * math.pi / 3
        verts.append((cx + r * math.cos(a), cy + r * math.sin(a), 0))
    for k in range(6):
        faces.append((i, i + 1 + k, i + 1 + (k + 1) % 6))


def crystal(name, design, widen=0.0):
    """Six-arm dendrite. design: arm length, width, side branches [(t, len)], tip plate, core plate."""
    v, f = [], []
    w = design["w"] + widen
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 2
        ca, sa = math.cos(a), math.sin(a)
        L = design["arm"]
        bar(v, f, 0, 0, L * ca, L * sa, w)
        for t, bl in design["branches"]:
            px, py = t * L * ca, t * L * sa
            for s in (-1, 1):
                b = a + s * math.radians(60)
                bar(v, f, px, py, px + (bl + widen) * math.cos(b), py + (bl + widen) * math.sin(b), w * 0.8)
        if design.get("tip"):
            hexagon(v, f, L * ca, L * sa, design["tip"] + widen * 0.6, a)
    if design.get("core"):
        hexagon(v, f, 0, 0, design["core"] + widen * 0.6, math.pi / 6)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


DESIGNS = [
    dict(arm=1.0, w=0.12, branches=[(0.45, 0.32), (0.72, 0.2)], tip=0.09, core=0.2),
    dict(arm=1.0, w=0.14, branches=[(0.55, 0.38)], tip=0.16, core=0.28),
    dict(arm=1.0, w=0.1, branches=[(0.3, 0.22), (0.55, 0.3), (0.8, 0.16)], tip=0.0, core=0.16),
    dict(arm=0.92, w=0.16, branches=[(0.62, 0.26)], tip=0.2, core=0.34),
]


def ortho_cam(span):
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = span
    cam.location = (0, 0, 10)
    bpy.context.scene.camera = cam
    return cam


def render(path, res):
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def build_crystals(scale=0.86):
    white, edge = emit_mat("FlakeWhite", WHITE), emit_mat("FlakeEdge", EDGE)
    for i, d in enumerate(DESIGNS):
        cx, cy = ((-1, 1), (1, 1), (-1, -1), (1, -1))[i]
        for layer, mat, widen, dz in (("edge", edge, 0.07, -0.01), ("face", white, 0.0, 0.0)):
            o = crystal(f"crystal{i}_{layer}", d, widen)
            o.data.materials.append(mat)
            o.location = (cx, cy, dz)
            o.scale = (scale, scale, 1)
            o.rotation_euler = (0, 0, math.radians(i * 9))


def disc(name, r, mat, loc, rot=(0, 0, 0)):
    # unit disc scaled up, so the object-space spherical gradient reaches 0 exactly at the rim
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=1.0, fill_type="TRIFAN", location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = (r, r, r)
    o.name = name
    o.data.materials.append(mat)
    return o


def build_soft():
    rnd = random.Random(7)
    # fluffy clumps (top row): overlapping soft blobs with a few tiny crystals stuck on
    for i, (cx, cy) in enumerate(((-1, 1), (1, 1))):
        blob = emit_mat(f"Blob{i}", WHITE, 1.0, alpha_tex=0.45)
        for k in range(9 if i == 0 else 7):
            a, r = rnd.uniform(0, math.tau), rnd.uniform(0, 0.42)
            disc(f"clump{i}_{k}", rnd.uniform(0.36, 0.56), blob, (cx + r * math.cos(a), cy + r * math.sin(a), 0.01 * k))
        for k in range(3):
            o = crystal(f"clumpbit{i}_{k}", dict(arm=0.22, w=0.05, branches=[(0.55, 0.08)], tip=0.0, core=0.06))
            o.data.materials.append(emit_mat(f"Bit{i}{k}", WHITE))
            a, r = rnd.uniform(0, math.tau), rnd.uniform(0.15, 0.4)
            o.location = (cx + r * math.cos(a), cy + r * math.sin(a), 0.2)
            o.rotation_euler = (0, 0, rnd.uniform(0, 1))
    # bokeh flakes (bottom row): a soft round glow, and one with a brighter core
    disc("bokeh0", 0.8, emit_mat("Bokeh", WHITE, 1.0, alpha_tex=0.85), (-1, -1, 0))
    disc("bokeh1", 0.8, emit_mat("BokehHalo", WHITE, 1.0, alpha_tex=0.6), (1, -1, 0))
    disc("bokeh1_core", 0.36, emit_mat("BokehCore", WHITE, 1.0, alpha_tex=0.95), (1, -1, 0.02))


def preview_bg(color=(0.05, 0.07, 0.16)):
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*color, 1)
    bpy.context.scene.world = w


sc = reset()
ortho_cam(4.0)
build_crystals()
render(os.path.join(OUT, "snow_crystals.png"), 512)
sc.render.film_transparent = False
preview_bg()
render(os.path.join(PREV, "snow_crystals_on_navy.png"), 512)

sc = reset()
ortho_cam(4.0)
build_soft()
render(os.path.join(OUT, "snow_soft.png"), 512)
sc.render.film_transparent = False
preview_bg()
render(os.path.join(PREV, "snow_soft_on_navy.png"), 512)

# mock falling-snow frame: flakes at three depths, perspective camera, night-alley colour
sc = reset()
sc.render.film_transparent = False
preview_bg((0.07, 0.06, 0.14))
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
cam.location = (0, -12, 2)
cam.rotation_euler = (math.radians(90), 0, 0)
cam.data.lens = 35
sc.camera = cam
rnd = random.Random(3)
white, edge = emit_mat("W", WHITE), emit_mat("E", EDGE)
haze = emit_mat("H", WHITE, 1.0, alpha_tex=0.85)
for n in range(160):
    y = rnd.uniform(-8, 14)
    x = rnd.uniform(-7, 7) * (1 + (y + 8) / 12)
    z = rnd.uniform(-3, 7) * (1 + (y + 8) / 14)
    s = rnd.uniform(0.06, 0.13)
    if y > 6:
        disc(f"far{n}", s * 1.6, haze, (x, y, z), (math.radians(90), 0, 0))
        continue
    d = DESIGNS[n % 4]
    for mat, widen, dy in ((edge, 0.07, 0.01), (white, 0.0, 0.0)):
        o = crystal(f"f{n}_{widen}", d, widen)
        o.data.materials.append(mat)
        o.location = (x, y + dy, z)
        o.scale = (s, s, s)
        o.rotation_euler = (math.radians(90), rnd.uniform(0, 6.28), 0)
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.filepath = os.path.join(PREV, "snow_mock_frame.png")
bpy.ops.render.render(write_still=True)
print("SNOW DONE", OUT)
