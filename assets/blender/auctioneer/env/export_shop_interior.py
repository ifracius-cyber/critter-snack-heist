"""Export the approved shop interior fixture kit (owner OK 2026-12-20: "The piece look good.").

Opens out/shop_interior/shop_interior.blend, flattens every fixture (and its *_Glass part) onto one flat-colour palette
atlas and writes out/shop_interior/export/shop_interior.fbx (one MeshPart per piece, pivot = base centre),
shop_interior_LOD1.fbx (decimated copies for low-end devices), shop_interior_palette.png and a report.
    blender --background --factory-startup --python export_shop_interior.py -- --out <abs auctioneer/out>
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from export_fbx import _export  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.join(argv[argv.index("--out") + 1], "shop_interior")
EXP = os.path.join(OUT, "export")
os.makedirs(EXP, exist_ok=True)
SW, GRID = 8, 8
W = SW * GRID

bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "shop_interior.blend"))
objs = sorted([o for o in bpy.data.objects if o.type == "MESH" and True
               and not o.name.endswith("_LOD1")], key=lambda o: o.name)


def rgb(m):
    col = list(m.diffuse_color)[:3]
    if m.use_nodes and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and not n.inputs["Base Color"].is_linked:
                col = list(n.inputs["Base Color"].default_value)[:3]
    return tuple(round(c, 3) for c in col)


atlas = bpy.data.images.new("shop_interior_palette", W, W, alpha=False)
flat = bpy.data.materials.new("shop_interior_PaletteMat")
palette, idx, report = [], {}, {}
for o in objs:
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    me = o.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers[0].data
    sw = []
    for s in o.material_slots:
        c = rgb(s.material) if s.material else (0.6, 0.6, 0.6)
        if c not in idx:
            idx[c] = len(palette)
            palette.append(c)
        sw.append(idx[c])
    for p in me.polygons:
        i = sw[min(p.material_index, len(sw) - 1)] if sw else 0
        u, v = ((i % GRID) * SW + SW / 2) / W, ((i // GRID) * SW + SW / 2) / W
        for li in p.loop_indices:
            uv[li].uv = (u, v)
    me.materials.clear()
    me.materials.append(flat)
    report[o.name] = {"tris": sum(len(p.vertices) - 2 for p in me.polygons),
                      "size": [round(d, 2) for d in o.dimensions], "location": [round(d, 2) for d in o.location]}
    print("PIECE", o.name, report[o.name], flush=True)
px = [0.0] * (W * W * 4)
for i, c in enumerate(palette):
    x0, y0 = (i % GRID) * SW, (i // GRID) * SW
    for y in range(y0, y0 + SW):
        for x in range(x0, x0 + SW):
            k = (y * W + x) * 4
            px[k:k + 4] = [v ** (1 / 2.2) for v in c[:3]] + [1.0]  # sRGB: material colours are linear (auc_common.hexrgb)
atlas.pixels = px
atlas.filepath_raw = os.path.join(EXP, "shop_interior_palette.png")
atlas.file_format = "PNG"
atlas.save()
for o in bpy.context.view_layer.objects:
    o.select_set(o in objs)
bpy.context.view_layer.objects.active = objs[0]
_export(os.path.join(EXP, "shop_interior.fbx"), 0.01, embed=False)
lods = []
for o in objs:
    c = o.copy()
    c.data = o.data.copy()
    c.name = o.name + "_LOD1"
    bpy.context.collection.objects.link(c)
    md = c.modifiers.new("dec", "DECIMATE")
    md.ratio = 0.45
    lods.append(c)
for o in bpy.context.view_layer.objects:
    o.select_set(o in lods)
bpy.context.view_layer.objects.active = lods[0]
_export(os.path.join(EXP, "shop_interior_LOD1.fbx"), 0.01, embed=False)
json.dump({"pieces": report, "palette": palette}, open(os.path.join(EXP, "shop_interior_report.json"), "w"), indent=1)
print("SHOP KIT EXPORTED", len(objs), "palette", len(palette), flush=True)
