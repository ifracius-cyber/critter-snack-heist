"""Export approved furniture pack 2 (owner OK 2026-12-20; bed only after its own OK) as ONE Roblox model upload
+ one LOD1 upload. Glass (<name>__glass) and neon (<name>__neon) stay separate MeshParts; Studio sets them to
Glass/transparent and Neon. --skip a,b leaves pieces out (e.g. the bed while it awaits approval).

Same palette-atlas approach as vehicles/export_vehicles.py: every mesh gets one material sampling a
flat-colour atlas (UVs collapsed onto each colour's swatch) so the toon colours survive the FBX upload.
Each piece is moved to the origin and turned 180 degrees so its front faces Roblox -Z (the build
system's rule); its origin stays at the bottom centre of its catalog hitbox.

    blender --background --factory-startup --python export_furniture_pack2_roblox.py -- --out <abs out/furniture_pack2> [--skip furn_bed_double] [--tag v1]
"""
import json
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from export_fbx import _export  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[argv.index("--out") + 1]
SKIP = set(argv[argv.index("--skip") + 1].split(",")) if "--skip" in argv else set()
TAG = argv[argv.index("--tag") + 1] if "--tag" in argv else ""
EXP = os.path.join(OUT, "roblox")
os.makedirs(EXP, exist_ok=True)
SW, GRID = 8, 16


def mat_color(m):
    col, glow = list(m.diffuse_color), False
    if m.use_nodes and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bc = n.inputs["Base Color"]
                if not bc.is_linked:
                    col = list(bc.default_value)
                es, ec = n.inputs.get("Emission Strength"), n.inputs.get("Emission Color")
                if es and es.default_value > 0.5 and ec and not ec.is_linked and max(ec.default_value[:3]) > 0.05:
                    col, glow = list(ec.default_value), True
                break
            if n.type == "EMISSION":
                c = n.inputs["Color"]
                if not c.is_linked:
                    col, glow = list(c.default_value), True
                break
    return col, glow


bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "furniture_pack2.blend"))
W = GRID * SW
atlas = bpy.data.images.new("furniture_pack2_palette", W, W, alpha=False)
flat = bpy.data.materials.new("Furn2_PaletteMat")
flat.use_nodes = True
tex = flat.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = atlas
tex.interpolation = "Closest"
flat.node_tree.links.new(tex.outputs["Color"], flat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
palette, pal_index = [], {}


def swatch(rgb):
    key = tuple(round(c, 3) for c in rgb[:3])
    if key not in pal_index:
        pal_index[key] = len(palette)
        palette.append(key)
    return pal_index[key]


report = {"pieces": {}}
hi, lo = [], []
for o in sorted(bpy.data.objects, key=lambda x: x.name):
    if o.type != "MESH" or not o.name.startswith("furn_"):
        continue
    base = o.name.replace("_LOD1", "").split("__")[0]
    if base in SKIP:
        o.select_set(False)
        bpy.data.objects.remove(o)
        continue
    o.parent = None
    o.location = (0, 0, 0)
    o.rotation_euler = (0, 0, math.pi)  # front (Blender -Y) -> Blender +Y -> Roblox -Z
    me = o.data.copy()
    o.data = me
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    if me.uv_layers.active is None:
        me.uv_layers.active = me.uv_layers[0]
    uv = me.uv_layers.active.data
    slots, glow_any = [], False
    for s in o.material_slots:
        rgba, glow = mat_color(s.material) if s.material else ([0.8, 0.8, 0.8, 1], False)
        glow_any |= glow
        slots.append(swatch(rgba))
    slots = slots or [swatch((0.8, 0.8, 0.8))]
    for poly in me.polygons:
        i = slots[min(poly.material_index, len(slots) - 1)]
        u = ((i % GRID) * SW + SW / 2) / W
        v = ((i // GRID) * SW + SW / 2) / W
        for li in poly.loop_indices:
            uv[li].uv = (u, v)
    me.materials.clear()
    me.materials.append(flat)
    (lo if o.name.endswith("_LOD1") else hi).append(o)
    if not o.name.endswith("_LOD1"):
        report["pieces"][o.name] = {"glow": glow_any, "tris": sum(len(p.vertices) - 2 for p in me.polygons)}

px = [0.0] * (W * W * 4)
for i, c in enumerate(palette):
    x0, y0 = (i % GRID) * SW, (i // GRID) * SW
    for y in range(y0, y0 + SW):
        for x in range(x0, x0 + SW):
            k = (y * W + x) * 4
            px[k:k + 4] = [v ** (1 / 2.2) for v in c[:3]] + [1.0]  # sRGB: material colours are linear (auc_common.hexrgb)
atlas.pixels = px
atlas.filepath_raw = os.path.join(EXP, "furniture_pack2_palette.png")
atlas.file_format = "PNG"
atlas.save()


def unhide(lc):
    lc.exclude = False
    lc.hide_viewport = False
    for ch in lc.children:
        unhide(ch)


unhide(bpy.context.view_layer.layer_collection)


def sel(objs):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


sel(hi)
_export(os.path.join(EXP, "furniture_pack2%s.fbx" % TAG), 0.01, embed=False)
sel(lo)
_export(os.path.join(EXP, "furniture_pack2%s_LOD1.fbx" % TAG), 0.01, embed=False)
report["palette_colors"] = len(palette)
with open(os.path.join(EXP, "export_report%s.json" % TAG), "w") as f:
    json.dump(report, f, indent=1)
print("FURN EXPORT", len(hi), "pieces", len(lo), "lods", "palette", len(palette), flush=True)
