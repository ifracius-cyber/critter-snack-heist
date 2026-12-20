"""Export the approved Auctioneer vehicles (owner 2026-12-20: "car models are also good") for Roblox.

For each vehicle .blend in out/vehicles (sportscar, sportbike, sedan, scooter, bike):
  * every skin collection is moved to the origin (bike skins sit on offset root empties),
  * every mesh is flattened to one material that samples a flat-colour palette atlas (one swatch per
    material colour, UVs collapsed onto the swatch centre), so the toon colours survive the FBX upload,
  * one FBX per vehicle holds every skin's parts, named "<Skin>__<Part>" (one MeshPart each), origins kept
    (wheels at the axle, steering wheel at its hub), plus a decimated LOD1 FBX,
  * out/vehicles/export/<vehicle>_report.json lists parts, glowing parts, seats and flame nozzles.

    blender --background --factory-startup --python export_vehicles.py -- --out <abs auctioneer/out>
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from export_fbx import _export  # noqa: E402  (Assets/blender/export_fbx.py, the repo preset)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[argv.index("--out") + 1]
ONLY = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
VEH = os.path.join(OUT, "vehicles")
EXP = os.path.join(VEH, "export")
os.makedirs(EXP, exist_ok=True)
SW = 8          # swatch size in px
GRID = 16       # 16 x 16 swatches -> 128 px atlas


def mat_color(m):
    """(rgba, glow) of a material: Principled base colour, or emission colour when it glows."""
    col, glow = list(m.diffuse_color), False
    if m.use_nodes and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bc = n.inputs["Base Color"]
                if not bc.is_linked:
                    col = list(bc.default_value)
                es = n.inputs.get("Emission Strength")
                ec = n.inputs.get("Emission Color")
                if es and es.default_value > 0.5 and ec and not ec.is_linked and max(ec.default_value[:3]) > 0.05:
                    col, glow = list(ec.default_value), True
                break
            if n.type == "EMISSION":
                c = n.inputs["Color"]
                if not c.is_linked:
                    col, glow = list(c.default_value), True
                break
    return col, glow


def skin_name(col_name):
    for pre in ("Skin_", "Sedan_", "Scooter_", "Bike_"):
        if col_name.startswith(pre):
            return col_name[len(pre):]
    return col_name


def part_name(obj_name, skin):
    n = obj_name.replace("__" + skin, "").replace(skin + "_", "").replace("_" + skin, "")
    if n == "Scooter_Body" or n == "Frame":
        n = "Body"
    return n


def export_vehicle(veh):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(VEH, veh + ".blend"))
    palette, pal_index = [], {}
    W = GRID * SW
    atlas = bpy.data.images.new(veh + "_palette", W, W, alpha=False)
    flat = bpy.data.materials.new(veh + "_PaletteMat")
    flat.use_nodes = True
    tex = flat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = atlas
    tex.interpolation = "Closest"
    flat.node_tree.links.new(tex.outputs["Color"], flat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])

    def swatch(rgb):
        key = tuple(round(c, 3) for c in rgb[:3])
        if key not in pal_index:
            pal_index[key] = len(palette)
            palette.append(key)
        return pal_index[key]

    report = {"vehicle": veh, "units": "studs; Blender (x,y,z) -> Roblox (x,z,-y); front Blender -Y = Roblox +Z", "skins": {}}
    parts, lods = [], []
    for col in list(bpy.data.collections):
        if col.name == "Preview_only" or not any(o.type == "MESH" for o in col.objects):
            continue
        skin = skin_name(col.name)
        roots = [o for o in col.objects if o.type == "EMPTY" and o.name.endswith("_Root")]
        off = roots[0].matrix_world.translation.copy() if roots else None
        info = {"parts": {}, "glow_parts": [], "empties": {}}
        for o in list(col.objects):
            if o.type == "EMPTY":
                p = o.matrix_world.translation.copy()
                if off is not None:
                    p -= off
                info["empties"][o.name] = [round(v, 3) for v in p]
                d = o.matrix_world.to_3x3() @ __import__("mathutils").Vector((0, 0, 1))
                info["empties"][o.name + "#z"] = [round(v, 4) for v in d.normalized()]
                continue
            if o.type != "MESH":
                continue
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            if off is not None:
                o.location -= off
            for m in o.modifiers:
                pass
            me = o.data.copy()
            o.data = me
            if not me.uv_layers:
                me.uv_layers.new(name="UVMap")
            uv = me.uv_layers.active.data
            glow_any = False
            slot_sw = []
            for s in o.material_slots:
                rgba, glow = mat_color(s.material) if s.material else ([0.8, 0.8, 0.8, 1], False)
                glow_any |= glow
                slot_sw.append(swatch(rgba))
            if not slot_sw:
                slot_sw = [swatch((0.8, 0.8, 0.8))]
            for poly in me.polygons:
                i = slot_sw[min(poly.material_index, len(slot_sw) - 1)]
                u = ((i % GRID) * SW + SW / 2) / W
                v = ((i // GRID) * SW + SW / 2) / W
                for li in poly.loop_indices:
                    uv[li].uv = (u, v)
            me.materials.clear()
            me.materials.append(flat)
            pn = part_name(o.name, skin)
            o.name = skin + "__" + pn
            tris = sum(len(p.vertices) - 2 for p in me.polygons)
            info["parts"][pn] = {"tris": tris, "origin": [round(v, 3) for v in o.location]}
            if glow_any:
                info["glow_parts"].append(pn)
            parts.append(o)
            if tris > 1500:
                c = o.copy()
                c.data = me.copy()
                c.name = o.name + "_LOD1"
                bpy.context.scene.collection.objects.link(c)
                d = c.modifiers.new("dec", "DECIMATE")
                d.ratio = 0.45
                lods.append(c)
            else:
                lods.append(o)
        report["skins"][skin] = info
    assert len(palette) <= GRID * GRID, "palette overflow"
    px = [0.0] * (W * W * 4)
    for i, c in enumerate(palette):
        x0, y0 = (i % GRID) * SW, (i // GRID) * SW
        for y in range(y0, y0 + SW):
            for x in range(x0, x0 + SW):
                k = (y * W + x) * 4
                px[k:k + 4] = [v ** (1 / 2.2) for v in c[:3]] + [1.0]  # sRGB: material colours are linear (auc_common.hexrgb)
    atlas.pixels = px
    atlas.filepath_raw = os.path.join(EXP, veh + "_palette.png")
    atlas.file_format = "PNG"
    atlas.save()

    def sel(objs):
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in objs:
            o.hide_set(False)
            o.hide_viewport = False
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]

    for c in bpy.data.collections:
        c.hide_viewport = False
    def unhide(lc):
        lc.exclude = False
        lc.hide_viewport = False
        for ch in lc.children:
            unhide(ch)
    unhide(bpy.context.view_layer.layer_collection)
    sel(parts)
    _export(os.path.join(EXP, veh + ".fbx"), 0.01, embed=False)
    sel(lods)
    _export(os.path.join(EXP, veh + "_LOD1.fbx"), 0.01, embed=False)
    report["palette_colors"] = len(palette)
    report["mesh_count"] = len(parts)
    with open(os.path.join(EXP, veh + "_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    print("VEH", veh, "parts", len(parts), "palette", len(palette), "max tris",
          max(p["tris"] for s in report["skins"].values() for p in s["parts"].values()),
          "fbx KB", os.path.getsize(os.path.join(EXP, veh + ".fbx")) // 1024, flush=True)


for v in ONLY or ("sportscar", "sportbike", "sedan", "scooter", "bike"):
    export_vehicle(v)
print("EXPORT DONE", flush=True)
