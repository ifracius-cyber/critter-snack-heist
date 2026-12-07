"""Crumbton street TREE GRATE v2 (owner: "Fix the underline of the trees as well").

Replaces the old dt_tree_grate (flat 5 x 0.08 x 5 plate on the dark trim texture, read as a jet-black square hole
that overhung the curb). New look: cartoony cast-iron grate in soft slate teal-grey, chunky bevelled square frame,
concentric + radial bars over a warm brown mulch bed (the slots are real recesses with mulch showing under them,
never see-through), a mulch mound in the round trunk opening and a thin warm-brass collar ring that echoes the gold
ring players already know from the street lamps.

Same pipeline as build_pickup_props.py: pure-Python mesh soup with palette zones -> procedural layered materials
(palette.ensure_pbr_material) -> Smart UV -> Cycles bake of Color / Normal / Roughness / Metalness (pbr_bake.bake_maps)
-> one tree_grate_v2_PBR image material -> LOD1 -> FBX (export_fbx._export, Roblox settings).

    blender --background --factory-startup --python build_tree_grate.py -- --out <assets/blender/out>
    python build_tree_grate.py --dry-run          (pure-Python raw tri count / size; writes nothing)

Flags (after --): --no-previews  --no-export  --no-fail  --bake-samples N (default 32)  --map-size N (default 512)

Outputs (<out> = assets/blender/out):
    <out>/tree_grate_v2.blend                         collection tree_grate_v2: LOD0 + tree_grate_v2_LOD1
    <out>/tree_grate_v2_report.json                   tris, LOD1 tris, size, map paths, checks
    <out>/fbx/tree_grate_v2/tree_grate_v2.fbx, tree_grate_v2_LOD1.fbx, tree_grate_v2_{Color,Normal,Roughness,Metalness}.png
    <out>/previews/tree_grate_v2.png                  3/4 top-down view on pale pavers, full 4-stud size + 2.4-stud inset

Conventions: 1 Blender unit = 1 stud, Z up, origin = bottom centre (z = 0) = centre of the trunk hole, identity
transforms, outward normals, triangulated, one material. Footprint 4 x 4 studs, height 0.12 studs. Studio may scale
it uniformly in X/Z down to ~2.4 studs on narrow sidewalks (pivot stays at the trunk centre). Walkable: no collision
needed (CanCollide off / CollisionFidelity Box at most).
"""

import json
import math
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import palette  # noqa: E402
import build_prop_kit as P  # noqa: E402  (Mesh + primitives; importing does not run its main)
import build_pickup_props as PP  # noqa: E402  (torus/loft helpers, FBX export loop; importing does not run its main)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

P.REALISTIC = True
P.SEG_MULT = 1.0

ASSET_ID = "tree_grate_v2"
TRI_BUDGET = 660          # brief: ~600 LOD0
LOD1_TARGET = 150
SIZE_RANGE = (3.9, 4.1)   # largest dimension, studs

# --------------------------------------------------------------- dimensions (studs)
HALF = 2.0                # outer frame half size -> 4 x 4 footprint
FRAME_IN = 1.62           # inner edge of the frame
FRAME_H = 0.12            # total height
FRAME_CH = 0.22           # outer corner chamfer (soft cartoon corners)
BED_TOP = 0.035           # mulch bed under the bars (shows through the slots)
BAR_LO, BAR_TOP = 0.02, 0.092
HOLE_R = 0.55             # trunk opening radius (diameter 1.1)
BRASS_OUT = 0.67
MULCH_TOP = 0.085         # mulch mound peak, lower than the frame (0.12)

# --------------------------------------------------------------- palette zones (runtime only; palette.py untouched)
# name: (base hex, variation hex, roughness, metallic, pattern, pattern scale, bump)  -- see palette.PBR
EXTRA_PBR = {
    "grate_iron":  ("#506462", "#43534F", 0.55, 0.0, "noise", 6, 0.06),     # soft slate teal-grey, RGB ~70-100
    "grate_mulch": ("#8E5E36", "#5E3E22", 0.95, 0.0, "voronoi", 22, 0.60),  # warm brown bark mulch / soil
    "grate_brass": ("#E8B24C", "#C48C32", 0.26, 1.0, "noise", 8, 0.03),     # warm brass, like the lamp trim gold
}
EXTRA_FEATURES = {
    "grate_iron":  [("smudge", 4, "#5E7572", 0, -0.08, 0.35), ("specks", 55, "#3F4E4B", -1, 0.08, 0.12)],
    "grate_mulch": [("specks", 40, "#B88050", 1, 0.0, 0.55), ("pores", 28, "#4A2E18", -1, 0.0, 0.35),
                    ("streaks", 12, "#A06E40", 1, 0.0, 0.30)],
    "grate_brass": list(getattr(palette, "_METAL_FEATURES", [])),
}


def register_zones():
    for name, rec in EXTRA_PBR.items():
        if name not in palette.INDEX:
            palette.COLORS.append((name, rec[0]))
            palette.INDEX[name] = len(palette.COLORS) - 1
        palette.PBR[name] = rec
    palette.FEATURES.update(EXTRA_FEATURES)


register_zones()


# =============================================================== primitives

def _chamfer_square(h, c):
    """CCW 8-point square of half size h with corner chamfer c (c <= 0 -> plain 4-point square)."""
    if c <= 1e-6:
        return [(-h, -h), (h, -h), (h, h), (-h, h)]
    return [(-h + c, -h), (h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c)]


def square_annulus(profile, c0, h0, color):
    """Closed square ring swept around +Z. profile = [(half, z) ...] CCW in the (half right, z up) plane:
    bottom -> outside -> top -> inside. Corner chamfer is c0 at half h0 and keeps a constant 45-degree offset
    elsewhere, so inner loops stay parallel. Tris = 2 * 8 * len(profile)."""
    rings, verts = [], []
    for h, z in profile:
        c = max(c0 - (h0 - h) * (math.sqrt(2.0) - 1.0), 0.03)
        ring = []
        for x, y in _chamfer_square(h, c):
            ring.append(len(verts))
            verts.append((x, y, z))
        rings.append(ring)
    faces = []
    n = len(profile)
    for li in range(n):
        lo, hi = rings[li], rings[(li + 1) % n]
        k = len(lo)
        for i in range(k):
            i1 = (i + 1) % k
            faces.append((lo[i], lo[i1], hi[i1], hi[i]))
    return verts, faces, [color] * len(faces)


def bar(x0, x1, width, z0, z1, color):
    """Bar along +X from x0 to x1 (centred on Y), no bottom face (it sits on the mulch bed). Tris = 10."""
    hy = width / 2.0
    v = [(x0, -hy, z0), (x1, -hy, z0), (x1, hy, z0), (x0, hy, z0),
         (x0, -hy, z1), (x1, -hy, z1), (x1, hy, z1), (x0, hy, z1)]
    f = [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
    return v, f, [color] * len(f)


# =============================================================== the grate

def build_tree_grate():
    m = P.Mesh(ASSET_ID)
    hi = FRAME_IN

    # chunky raised frame, bevelled top edges (6-level profile)
    frame = [(hi, 0.0), (HALF, 0.0), (HALF, FRAME_H - 0.035), (HALF - 0.035, FRAME_H),
             (hi + 0.035, FRAME_H), (hi, FRAME_H - 0.035)]
    m.add(square_annulus(frame, FRAME_CH, HALF, "grate_iron"), label="frame")

    # mulch bed under the bars (closes the bottom: nothing is see-through) + soft mound in the trunk opening
    m.add(P.box(2 * hi + 0.04, 2 * hi + 0.04, BED_TOP, "grate_mulch"), loc=(0, 0, BED_TOP / 2.0), label="bed")
    mound = [(BRASS_OUT - 0.04, BED_TOP), (HOLE_R - 0.02, 0.07), (0.32, MULCH_TOP - 0.005), (0.0, MULCH_TOP)]
    m.add(P.lathe(mound, 12, "grate_mulch", exact=True), label="mound")

    # warm brass collar around the trunk opening (rounded top)
    brass = [(HOLE_R, 0.02), (BRASS_OUT, 0.02), (BRASS_OUT, 0.085), (0.5 * (HOLE_R + BRASS_OUT), 0.112), (HOLE_R, 0.085)]
    m.add(P.lathe(brass, 14, "grate_brass", closed=True, exact=True), label="brass_ring")

    # concentric cast bars: a round ring and a square band
    ring = [(0.90, BAR_LO), (1.02, BAR_LO), (1.02, BAR_TOP), (0.90, BAR_TOP)]
    m.add(P.lathe(ring, 12, "grate_iron", closed=True, exact=True), label="round_ring")
    band = [(1.20, BAR_LO), (1.34, BAR_LO), (1.34, BAR_TOP), (1.20, BAR_TOP)]
    m.add(square_annulus(band, 0.30, 1.34, "grate_iron"), label="square_band")

    # 12 radial spokes brass collar -> square band (the gaps between them read as radial slots)
    for k in range(12):
        a = 30.0 * k + 15.0
        ca, sa = abs(math.cos(math.radians(a))), abs(math.sin(math.radians(a)))
        reach = 1.27 / max(ca, sa)                       # into the middle of the square band
        m.add(bar(BRASS_OUT - 0.03, reach, 0.10, BAR_LO, BAR_TOP - 0.006, "grate_iron"), rot=(0, 0, a),
              label="spoke%d" % k)
    # 4 diagonal ties square band -> frame corners
    for k in range(4):
        a = 45.0 + 90.0 * k
        m.add(bar(1.25 * math.sqrt(2.0) - 0.1, (hi + 0.02) * math.sqrt(2.0) - 0.05, 0.12, BAR_LO, BAR_TOP - 0.006,
                  "grate_iron"), rot=(0, 0, a), label="tie%d" % k)
    return m


# =============================================================== validation / report

def validate(tris, bb_min, bb_max, volume):
    size = tuple(bb_max[i] - bb_min[i] for i in range(3))
    issues, notes = [], []
    if tris > TRI_BUDGET:
        issues.append("over budget (%d > %d)" % (tris, TRI_BUDGET))
    if volume <= 0:
        issues.append("negative volume: normals point inward")
    if abs(bb_min[2]) > 0.005:
        issues.append("base not at z=0 (min z %.3f)" % bb_min[2])
    if abs((bb_min[0] + bb_max[0]) / 2.0) > 0.01 or abs((bb_min[1] + bb_max[1]) / 2.0) > 0.01:
        issues.append("not centred on origin (%.3f, %.3f)" % ((bb_min[0] + bb_max[0]) / 2.0,
                                                              (bb_min[1] + bb_max[1]) / 2.0))
    if not SIZE_RANGE[0] <= max(size) <= SIZE_RANGE[1]:
        issues.append("footprint %.2f outside %.2f-%.2f" % ((max(size),) + SIZE_RANGE))
    if not 0.10 <= size[2] <= 0.14:
        issues.append("height %.3f outside 0.10-0.14" % size[2])
    return {"id": ASSET_ID, "kind": "StreetProp", "budget": TRI_BUDGET, "tris": tris,
            "size": [round(s, 3) for s in size], "ok": not issues, "issues": issues, "notes": notes}


def print_row(r, title):
    print("")
    print("=" * 90)
    print(title)
    print("-" * 90)
    status = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
    if r["notes"]:
        status += "  (" + "; ".join(r["notes"]) + ")"
    print("%-16s %6d tris  LOD1 %s  size %.2f/%.2f/%.2f  %s" % (r["id"], r["tris"], r.get("lod1_tris", "-"),
                                                              r["size"][0], r["size"][1], r["size"][2], status))
    print("=" * 90, flush=True)
    return [] if r["ok"] else [r["id"]]


# =============================================================== Blender stage

def _soft_detail_nodes(obj, mats):
    """Flat 4-stud plate: keep AO / curvature local so the slots read as soft darker recesses, not black holes."""
    for mat in mats:
        nodes = mat.node_tree.nodes
        if "CSH_AO" in nodes:
            nodes["CSH_AO"].inputs["Distance"].default_value = 0.07
        if "CSH_THICK" in nodes:
            nodes["CSH_THICK"].inputs["Distance"].default_value = 0.06
        if "CSH_BEVEL" in nodes:
            nodes["CSH_BEVEL"].inputs["Radius"].default_value = 0.014


def _paver_material():
    import bpy as _bpy
    mat = _bpy.data.materials.new("_paver_mat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Color1"].default_value = (0.80, 0.74, 0.64, 1.0)
    brick.inputs["Color2"].default_value = (0.74, 0.68, 0.58, 1.0)
    brick.inputs["Mortar"].default_value = (0.62, 0.58, 0.52, 1.0)
    brick.inputs["Mortar Size"].default_value = 0.025
    brick.inputs["Brick Width"].default_value = 1.4
    brick.inputs["Row Height"].default_value = 0.7
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    return mat


def _render_preview(obj, lod, path):
    """3/4 top-down perspective on pale sidewalk pavers: full size grate (left) and the same mesh at 2.4 studs
    (right, 0.6 scale), each with a stub trunk; LOD1 small in the back for reference."""
    import bpy as _bpy
    import pbr_bake
    scene = _bpy.context.scene
    engine = pbr_bake.set_engine(prefer_eevee=True)
    if engine == "CYCLES":
        scene.cycles.samples = 64
    else:
        try:
            scene.eevee.taa_render_samples = 64
        except AttributeError:
            pass
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = True
    stage = _bpy.data.collections.new("_preview_stage")
    scene.collection.children.link(stage)

    def place(src, loc, s):
        o = src.copy()                     # linked duplicate: same mesh data
        o.name = "_pv_" + src.name
        o.location = loc
        o.scale = (s, s, s)
        o.hide_render = False
        stage.objects.link(o)
        return o

    place(obj, (-1.7, 0.0, 0.0), 1.0)
    place(obj, (2.6, 0.2, 0.0), 0.6)
    place(lod, (2.6, 3.3, 0.0), 0.6)

    trunk_mat = _bpy.data.materials.new("_trunk_mat")
    trunk_mat.use_nodes = True
    tb = trunk_mat.node_tree.nodes.get("Principled BSDF")
    tb.inputs["Base Color"].default_value = (0.24, 0.14, 0.08, 1.0)
    tb.inputs["Roughness"].default_value = 0.9
    for (x, y), r in (((-1.7, 0.0), 0.32), ((2.6, 0.2), 0.2), ((2.6, 3.3), 0.2)):
        _bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=2.4, location=(x, y, 1.2))
        t = _bpy.context.active_object
        t.data.materials.append(trunk_mat)
        for c in list(t.users_collection):
            c.objects.unlink(t)
        stage.objects.link(t)

    me = _bpy.data.meshes.new("_ground")
    s = 30.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(_paver_material())
    ground = _bpy.data.objects.new("_ground", me)
    ground.location = (0, 0, -0.001)
    stage.objects.link(ground)

    cam = _bpy.data.objects.new("_cam", _bpy.data.cameras.new("_cam"))
    cam.data.lens = 50
    cam.location = (0.4, -9.2, 8.4)
    stage.objects.link(cam)
    pbr_bake._look_at(cam, (0.45, 0.6, 0.0))
    scene.camera = cam

    sun = _bpy.data.objects.new("_sun", _bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 3.4
    try:
        sun.data.angle = math.radians(6.0)
    except AttributeError:
        pass
    sun.rotation_euler = (math.radians(40), math.radians(-12), math.radians(-35))
    stage.objects.link(sun)
    world = scene.world or _bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.72, 0.80, 0.92, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    _bpy.ops.render.render(write_still=True)
    return path


def run_blender(args):
    import bpy as _bpy
    import pbr_bake

    out = os.path.abspath(args.out)
    folder = os.path.join(out, "fbx", ASSET_ID)
    os.makedirs(folder, exist_ok=True)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    t0 = time.time()

    data = build_tree_grate()
    coll = _bpy.data.collections.new(ASSET_ID)
    scene.collection.children.link(coll)
    obj = pbr_bake.make_object(data, coll)
    raw = pbr_bake.tri_count(obj)
    pbr_bake.triangulate(obj)
    pbr_bake.decimate_to(obj, TRI_BUDGET)
    pbr_bake.triangulate(obj)
    pbr_bake.shade(obj, sharp_deg=35.0)
    _bpy.context.view_layer.update()      # no modifier was applied: refresh the view layer before selecting
    pbr_bake.smart_uv(obj)

    real_scale = pbr_bake._scale_detail_nodes
    pbr_bake._scale_detail_nodes = _soft_detail_nodes
    try:
        paths = pbr_bake.bake_maps(obj, args.map_size, folder, samples=args.bake_samples)
    finally:
        pbr_bake._scale_detail_nodes = real_scale
    mat = pbr_bake.final_material(ASSET_ID, paths)
    pbr_bake.use_single_material(obj, mat)
    tris0 = pbr_bake.tri_count(obj)
    lod = pbr_bake.make_lod(obj, LOD1_TARGET / float(tris0))
    obj["csh_kind"] = "StreetProp"
    obj["csh_tri_budget"] = TRI_BUDGET

    tris, non_tri, vol, bb_min, bb_max, xform_ok = P._measure_blender(obj)
    row = validate(tris, bb_min, bb_max, vol)
    row["lod1_tris"] = pbr_bake.tri_count(lod)
    row["texture"] = "%dx%d" % (args.map_size, args.map_size)
    row["maps"] = [os.path.relpath(p_, out).replace("\\", "/") for p_ in paths.values()]
    row["fbx"] = ["fbx/%s/%s.fbx" % (ASSET_ID, ASSET_ID), "fbx/%s/%s_LOD1.fbx" % (ASSET_ID, ASSET_ID)]
    row["notes"].append("raw %d tris, %.0fs" % (raw, time.time() - t0))
    if non_tri:
        row["issues"].append("%d non-triangle faces" % non_tri)
        row["ok"] = False
    if not xform_ok:
        row["issues"].append("rotation/scale not identity")
        row["ok"] = False
    failed = print_row(row, "Tree grate v2, PBR (Blender %s)" % _bpy.app.version_string)

    blend_path = os.path.join(out, ASSET_ID + ".blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path, flush=True)

    exported = [] if args.no_export else PP._export_assets([ASSET_ID], out)
    preview = None
    if not args.no_previews:
        preview = _render_preview(obj, lod, os.path.join(out, "previews", ASSET_ID + ".png"))
        print("saved preview: %s" % preview, flush=True)

    report_path = os.path.join(out, ASSET_ID + "_report.json")
    with open(report_path, "w") as fh:
        json.dump({"blender": _bpy.app.version_string, "style": "stylized PBR (cartoon cast iron)",
                   "tri_budget": TRI_BUDGET, "lod1_target": LOD1_TARGET,
                   "replaces": "dt_tree_grate (build_crumbton_island.py k_tree_grate)",
                   "studio": {"pivot": "trunk centre, bottom (y=0)", "footprint_studs": [4.0, 4.0],
                              "narrow_sidewalk_scale": "uniform X/Z to ~2.4 studs (0.6)",
                              "collision": "none needed (walkable); CanCollide off or Box"},
                   "blend": os.path.relpath(blend_path, out).replace("\\", "/"),
                   "preview": os.path.relpath(preview, out).replace("\\", "/") if preview else None,
                   "fbx_written": [os.path.relpath(p_, out).replace("\\", "/") for p_ in exported],
                   "assets": [row]}, fh, indent=2)
    print("saved: %s" % report_path, flush=True)
    return failed


def run_dry(args):
    data = build_tree_grate()
    bb_min, bb_max = data.bbox()
    row = validate(data.tris, bb_min, bb_max, P._signed_volume(data.verts, data.faces))
    return print_row(row, "Tree grate v2 (dry run, raw tris)")


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build tree_grate_v2 (street tree grate).")
    p.add_argument("--out", help="output directory (assets/blender/out)")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--bake-samples", type=int, default=32)
    p.add_argument("--map-size", type=int, default=512)
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else (sys.argv[1:] if not IN_BLENDER else [])
    args = _parse(argv)
    if args.dry_run or not IN_BLENDER:
        failed = run_dry(args)
    else:
        if not args.out:
            print("error: --out <dir> is required (pass it after '--')")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
