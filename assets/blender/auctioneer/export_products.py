"""Export approved Auctioneer products (Gunnu's ModelIds) for Roblox (owner 2026-12-20 approved the STYLE v2 set).

Opens out/products/products_<set>.blend, takes every object named like STYLE_001 / ELEC_001 / CARD_001, and for each:
  * decimates it under Roblox's 20k-tri mesh cap (target 18k) when needed,
  * flattens its materials onto one flat-colour palette atlas (one swatch per material colour; UVs collapsed onto
    the swatch centre) so the toon colours survive the upload,
  * writes one FBX for the whole set (one MeshPart per product, named by ModelId, pivot bottom centre) plus an
    LOD1 FBX (45%), the palette PNG and a report (tris, sizes).
    blender --background --factory-startup --python export_products.py -- --out <abs auctioneer/out> --set style
"""
import json
import os
import re
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from export_fbx import _export  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[argv.index("--out") + 1]
SET = argv[argv.index("--set") + 1]
CAP = 18000     # per MeshPart (Roblox limit 20k)
BUDGET = 40000  # per product; split into several MeshParts under CAP
SW, GRID = 8, 16
W = SW * GRID
EXP = os.path.join(OUT, "products", "export")
os.makedirs(EXP, exist_ok=True)


def mat_rgb(m):
    col = list(m.diffuse_color)[:3]
    if m.use_nodes and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bc = n.inputs["Base Color"]
                if not bc.is_linked:
                    col = list(bc.default_value)[:3]
                es, ec = n.inputs.get("Emission Strength"), n.inputs.get("Emission Color")
                if es and es.default_value > 0.5 and ec and not ec.is_linked and max(ec.default_value[:3]) > 0.05:
                    col = list(ec.default_value)[:3]
                break
    return col


bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "products", "products_%s.blend" % SET))


def unhide(lc):
    lc.exclude = False
    lc.hide_viewport = False
    for ch in lc.children:
        unhide(ch)


unhide(bpy.context.view_layer.layer_collection)
objs = sorted([o for o in bpy.data.objects if o.type == "MESH" and re.fullmatch(r"(STYLE|ELEC|CARD)_\d{3}", o.name)],
              key=lambda o: o.name)
atlas = bpy.data.images.new("products_%s_palette" % SET, W, W, alpha=False)
flat = bpy.data.materials.new("products_%s_PaletteMat" % SET)
flat.use_nodes = True
tex = flat.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = atlas
tex.interpolation = "Closest"
flat.node_tree.links.new(tex.outputs["Color"], flat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
palette, idx = [], {}
chunks = []


def ntris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def split_cap(o):
    """Copy o into pieces of at most CAP tris: loose parts packed greedily; an oversized loose part is decimated."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    seen, islands = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            isl.append(g.index)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        islands.append(isl)
    tri = [len(f.verts) - 2 for f in bm.faces]
    bm.free()
    islands.sort(key=lambda isl: -sum(tri[i] for i in isl))
    bins = []
    for isl in islands:
        n = sum(tri[i] for i in isl)
        for b in bins:
            if b[0] + n <= CAP:
                b[0] += n
                b[1].extend(isl)
                break
        else:
            bins.append([n, list(isl)])
    out = []
    for k, (n, faces) in enumerate(bins):
        keep = set(faces)
        pc = o.copy()
        pc.data = o.data.copy()
        pc.name = "%s__%d" % (o.name, k + 1)
        bpy.context.scene.collection.objects.link(pc)
        b2 = bmesh.new()
        b2.from_mesh(pc.data)
        b2.faces.ensure_lookup_table()
        bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in keep], context="FACES")
        b2.to_mesh(pc.data)
        b2.free()
        if ntris(pc) > CAP:
            d = pc.modifiers.new("cap", "DECIMATE")
            d.ratio = CAP / ntris(pc) * 0.97
            bpy.context.view_layer.objects.active = pc
            bpy.ops.object.modifier_apply(modifier=d.name)
        out.append(pc)
    return out
report = {"set": SET, "products": {}}
lods = []
for o in objs:
    o.hide_set(False)
    o.hide_viewport = False
    o.hide_render = False
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=m.name)
        except RuntimeError:
            o.modifiers.remove(m)
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if tris > BUDGET:
        d = o.modifiers.new("cap", "DECIMATE")
        d.ratio = BUDGET / tris
        bpy.ops.object.modifier_apply(modifier=d.name)
    me = o.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers.active = me.uv_layers[0]
    uv = me.uv_layers[0].data
    sw = []
    for s in o.material_slots:
        rgb = tuple(round(c, 3) for c in (mat_rgb(s.material) if s.material else (0.8, 0.8, 0.8)))
        if rgb not in idx:
            idx[rgb] = len(palette)
            palette.append(rgb)
        sw.append(idx[rgb])
    if not sw:
        sw = [0]
        if not palette:
            palette.append((0.8, 0.8, 0.8))
    for poly in me.polygons:
        i = sw[min(poly.material_index, len(sw) - 1)]
        u, v = ((i % GRID) * SW + SW / 2) / W, ((i // GRID) * SW + SW / 2) / W
        for li in poly.loop_indices:
            uv[li].uv = (u, v)
    me.materials.clear()
    me.materials.append(flat)
    t2 = sum(len(p.vertices) - 2 for p in me.polygons)
    pieces = split_cap(o)
    for pc in pieces:
        chunks.append(pc)
    c = o.copy()
    c.data = me.copy()
    c.name = o.name + "_LOD1"
    bpy.context.scene.collection.objects.link(c)
    d = c.modifiers.new("dec", "DECIMATE")
    d.ratio = 0.45
    lods.append(c)
    report["products"][o.name] = {"tris_before": tris, "tris": t2, "parts": [p.name for p in pieces],
                                 "part_tris": [ntris(p) for p in pieces], "size": [round(v, 3) for v in o.dimensions],
                                 "location": [round(v, 3) for v in o.location]}
    print("PRODUCT", o.name, tris, "->", t2, flush=True)
assert len(palette) <= GRID * GRID
px = [0.0] * (W * W * 4)
for i, c in enumerate(palette):
    x0, y0 = (i % GRID) * SW, (i // GRID) * SW
    for y in range(y0, y0 + SW):
        for x in range(x0, x0 + SW):
            k = (y * W + x) * 4
            px[k:k + 4] = [v ** (1 / 2.2) for v in c[:3]] + [1.0]  # sRGB: material colours are linear (auc_common.hexrgb)
atlas.pixels = px
atlas.filepath_raw = os.path.join(EXP, "products_%s_palette.png" % SET)
atlas.file_format = "PNG"
atlas.save()


def sel(lst):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in lst:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lst[0]


sel(chunks)
_export(os.path.join(EXP, "products_%s.fbx" % SET), 0.01, embed=False)
sel(lods)
_export(os.path.join(EXP, "products_%s_LOD1.fbx" % SET), 0.01, embed=False)
report["palette_colors"] = len(palette)
json.dump(report, open(os.path.join(EXP, "products_%s_report.json" % SET), "w"), indent=1)
print("PRODUCTS DONE", len(objs), "palette", len(palette),
      "KB", os.path.getsize(os.path.join(EXP, "products_%s.fbx" % SET)) // 1024, flush=True)
