"""Critter Snack Heist: FINAL critter game meshes (owner picks 2026-12-06: Squirrel, Raccoon, Hamster, Red Panda).

Builds on build_character_concepts.py (species table, clay builders, outfits) and produces, per species:
  * one continuous QuadriFlow quad body (even edge loops through shoulders/elbows/hips/knees/neck/tail base)
    split into the 15 Roblox R15 parts (<Part>_Geo) + HumanoidRootPart_Geo, sharing ONE armature whose
    bones carry the R15 names (Root > HumanoidRootPart > LowerTorso > ...), a Tail1-4 chain and face bones
    (Eye_L/R gaze, Lid_L/R blink, Brow_L/R, Mouth_L/R corners). Starter weights: rigid per segment,
    smooth along the tail, final for the face. The rigger-animator does body skinning.
  * PBR maps baked from the high-poly sculpt (selected-to-active): Color (albedo x baked AO, fur strands),
    Normal (sculpt clumps + strand detail, tangent/OpenGL), Roughness (fur 0.74, skin 0.36, eyes/nose glossy).
    1024 masters + 512 game copies (PERF_BUDGET: critters 512).
  * all 6 role outfits fitted to the species, UV'd into ONE shared outfit atlas (1024, 8x8 cells), exported
    per piece (origin = R15 joint pivot) and per role (rigid-skinned to the same armature).
Renders: hamster_recolor.png, lineup_final.png, outfits_on_all4.png, face_expressions.png.

Run (PowerShell, from assets/blender):
  & $blender --background --factory-startup --python build_character_final.py -- [--only squirrel,hamster] [--quick]
"""

import json
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_character_concepts as CC  # noqa: E402

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in ARGV
ONLY = ARGV[ARGV.index("--only") + 1].split(",") if "--only" in ARGV else None
FINAL = ["squirrel", "raccoon", "hamster", "redpanda"]
KEYS = [k for k in FINAL if not ONLY or k in ONLY]
OUT = os.path.join(CC.REPO, "Assets", "blender", "out", "characters")
TEX = os.path.join(OUT, "textures")
FBX = os.path.join(OUT, "fbx")
REN = os.path.join(OUT, "final")
BAKE = 512 if QUICK else 1024
GAME = 512
BODY_QUADS = 2600 if QUICK else 5300
HI = 8

CC.ARGS["quick"] = False
CC.ARGS["bake"] = False
CC.FUR_STRAND_SCALE = 32.0
CC.POSES["rest"] = {}

R15 = ["Head", "UpperTorso", "LowerTorso", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm",
       "RightLowerArm", "RightHand", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg",
       "RightLowerLeg", "RightFoot"]
SEG = {n: i for i, n in enumerate(R15)}
FACE_BONES = ["", "Eye_L", "Eye_R", "Lid_L", "Lid_R", "Brow_L", "Brow_R", "Mouth"]
FB = {n: i for i, n in enumerate(FACE_BONES)}
LID_TUCK = -22.0


# ============================================================== utilities
def log(*a):
    print("[final]", *a, flush=True)


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def new_coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def only(names, stage=True):
    keep = set(names) | {"_tmp"} | ({"_stage"} if stage else set())
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = lc.name not in keep


def activate(o):
    vl = bpy.context.view_layer
    for x in vl.objects:
        if x is not None:
            x.select_set(False)
    vl.objects.active = o
    o.select_set(True)


def world_mesh(o, name):
    me = o.data.copy()
    me.transform(o.matrix_world)
    me.name = name
    return me


def ensure_layers(me):
    a = me.attributes
    if "seg" not in a:
        a.new("seg", "INT", "FACE")
    if "fbone" not in a:
        a.new("fbone", "INT", "POINT")
    if "tailt" not in a:
        a.new("tailt", "FLOAT", "POINT")
        a["tailt"].data.foreach_set("value", [-1.0] * len(me.vertices))


def set_attr(me, name, values):
    me.attributes[name].data.foreach_set("value", values)


def get_attr(me, name):
    n = len(me.attributes[name].data)
    out = [0] * n if me.attributes[name].data_type == "INT" else [0.0] * n
    me.attributes[name].data.foreach_get("value", out)
    return out


def setup_gpu():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for t in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = t
                prefs.get_devices()
                devs = [d for d in prefs.devices if d.type == t]
                if devs:
                    for d in prefs.devices:
                        d.use = d.type == t
                    scene.cycles.device = "GPU"
                    log("cycles device", t)
                    return
            except TypeError:
                continue
    except Exception as e:  # noqa: BLE001
        log("gpu setup failed", e)
    scene.cycles.device = "CPU"


# ============================================================== high-poly sculpt
_orig_sculpt = CC.sculpt_mesh


def _hi_sculpt(name, bm, voxel, target, clump=0.018, smooth=(0.55, 5)):
    return _orig_sculpt(name, bm, min(voxel, 0.016), target * HI, clump, smooth)


def build_high(key):
    CC.sculpt_mesh = _hi_sculpt
    try:
        B = CC.build_species(key)
    finally:
        CC.sculpt_mesh = _orig_sculpt
    coll = new_coll("_hi_" + key)
    inst = CC.instantiate(B, coll, key + "_hi", "rest")
    bpy.context.view_layer.update()
    return B, inst, coll


# ============================================================== lids (blink)
def lid_mesh(rec, color, name):
    """Upper-lid shell over the eyeball, tucked back at rest; Lid bone rotates it ~95 deg to blink."""
    bm = bmesh.new()
    CC.add_ell(bm, (0, 0, 0), (1.09, 1.09, 1.09), seg=20, rings=12)
    kill = [v for v in bm.verts if v.co.z < 0.42]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    sol = bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.06)
    del sol
    rot = Matrix.Rotation(math.radians(LID_TUCK), 3, "X")
    E = Euler(rec["rot"]).to_matrix()
    S = Matrix.Diagonal(rec["scale"])
    for v in bm.verts:
        v.co = rec["loc"] + E @ (S @ (rot @ v.co))
    me = CC.rigid_mesh(name, bm)
    CC.init_attrs(me, color)
    return me, E


# ============================================================== low-poly game mesh
def seg_classifier(B):
    D, sp = B.D, B.sp
    J = D["J"]
    Hc, Hr = D["H"]
    ells = [D["LT"], D["UT"]]
    limbs = []
    for side, s in (("Left", 1), ("Right", -1)):
        S, E, W = J[side + "UpperArm"], J[side + "LowerArm"], J[side + "Hand"]
        hand_tip = W + Vector((s * 0.06, -0.1, -0.32))
        H, K, A = J[side + "UpperLeg"], J[side + "LowerLeg"], J[side + "Foot"]
        toe = Vector((s * (abs(A.x) + 0.02), -0.52, 0.12))
        limbs += [(side + "UpperArm", S, E, 0.2), (side + "LowerArm", E, W, 0.17), (side + "Hand", W, hand_tip, 0.21),
                  (side + "UpperLeg", H, K, 0.27), (side + "LowerLeg", K, A, 0.21), (side + "Foot", A, toe, 0.22)]
    td = sp["tail"]
    tp = [J["Tail"] + Vector(p) for p in td["pts"]]
    tails = [(tp[i], tp[i + 1], td["radii"][i], td["radii"][i + 1]) for i in range(len(tp) - 1)]
    L = [0.0]
    for i in range(1, len(tp)):
        L.append(L[-1] + (tp[i] - tp[i - 1]).length)

    def segd(p, a, b):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        return (p - (a + ab * t)).length, t

    def ell(p, c, r):
        return Vector(((p.x - c.x) / r.x, (p.y - c.y) / r.y, (p.z - c.z) / r.z)).length

    bridge_c = Vector((0, 0, D["waist_z"] + 0.06))
    bridge_r = Vector(((D["LT"][1].x + D["UT"][1].x) * 0.5, (D["LT"][1].y + D["UT"][1].y) * 0.5, 0.55))

    def classify(p):
        best, name, tt = 1e9, None, -1.0
        dt = min(ell(p, c, r) for c, r in ells + [(bridge_c, bridge_r)])
        best, name = dt, "torso"
        dh = ell(p, Hc, Hr) * 0.92
        if dh < best:
            best, name = dh, "Head"
        for n, a, b, r in limbs:
            d, _ = segd(p, a, b)
            if d / r < best:
                best, name = d / r, n
        for i, (a, b, ra, rb) in enumerate(tails):
            d, t = segd(p, a, b)
            dn = d / (ra + (rb - ra) * t)
            if dn < best * 0.95:
                best, name = dn, "Tail"
                tt = (L[i] + (L[i + 1] - L[i]) * t) / L[-1]
        if name == "torso":
            if p.z > D["neck_z"] + 0.02:
                name = "Head"
            else:
                name = "UpperTorso" if p.z > D["waist_z"] else "LowerTorso"
        elif name == "Head" and p.z < D["neck_z"] - 0.1:
            name = "UpperTorso"
        return name, tt
    return classify, tp


def build_low(key, B, inst, low_coll):
    sp = B.sp
    body_tags = {""}
    body = [o for o in inst["objs"] if o.get("tag", "") in body_tags and o.type == "MESH"]
    bm = bmesh.new()
    for o in body:
        me = world_mesh(o, "_w")
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    src = bpy.data.meshes.new(key + "_union")
    bm.to_mesh(src)
    bm.free()
    ob = bpy.data.objects.new(key + "_lowtmp", src)
    CC._tmp_coll().objects.link(ob)
    m = ob.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size, m.adaptivity = "VOXEL", 0.03, 0.0
    s = ob.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = 0.6, 6
    vm = CC._eval(ob)
    ob.modifiers.clear()
    ob.data = vm
    bpy.data.meshes.remove(src)
    activate(ob)
    bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=BODY_QUADS, use_mesh_symmetry=False,
                                     use_preserve_sharp=False, use_preserve_boundary=False, seed=3)
    body_me = ob.data
    body_me.name = key + "_body_low"
    body_me.use_fake_user = True
    bpy.data.objects.remove(ob)
    body_me.use_fake_user = False
    log(key, "quad body", len(body_me.polygons), "quads")
    # classify faces -> R15 segment; tail param per vertex
    classify, tail_pts = seg_classifier(B)
    ensure_layers(body_me)
    vt = []
    vseg = []
    for v in body_me.vertices:
        n, t = classify(v.co)
        vseg.append(n)
        vt.append(t if n == "Tail" else -1.0)
    fseg = []
    for p in body_me.polygons:
        c = p.center
        n, _ = classify(c)
        if n == "Tail":
            n = "LowerTorso"
        fseg.append(SEG[n])
    set_attr(body_me, "seg", fseg)
    set_attr(body_me, "tailt", vt)
    set_attr(body_me, "fbone", [0] * len(body_me.vertices))
    # face details (low = same meshes as the sculpt set, world-applied), glints stay high-only (baked in)
    parts = [body_me]
    head_rec_col = None
    head_obj = next(o for o in inst["objs"] if o.data.name.split(".")[0].endswith("_Head") and o.get("tag", "") == "")
    hv = head_obj.data
    kd = KDTree(len(hv.vertices))
    for i, v in enumerate(hv.vertices):
        kd.insert(head_obj.matrix_world @ v.co, i)
    kd.balance()
    colattr = hv.color_attributes["Col"].data
    detail_objs = []
    for o in inst["objs"]:
        tag = o.get("tag", "")
        if tag in ("", "glint", "outfit", "prop") or o.type != "MESH":
            continue
        me = world_mesh(o, key + "_" + tag)
        ensure_layers(me)
        fb = {"eyeL": "Eye_L", "eyeR": "Eye_R", "browL": "Brow_L", "browR": "Brow_R", "mouth": "Mouth"}.get(tag, "")
        set_attr(me, "fbone", [FB[fb]] * len(me.vertices))
        set_attr(me, "seg", [SEG["Head"]] * len(me.polygons))
        parts.append(me)
    lids = {}
    for side in ("L", "R"):
        rec = next(r for r in B.recs if r["tag"] == "eye" + side)
        top = rec["loc"] + Vector((0, 0, rec["scale"].z * 1.15))
        _, idx, _ = kd.find(top)
        col = tuple(colattr[idx].color[:3])
        me, E = lid_mesh(rec, col, key + "_lid" + side)
        ensure_layers(me)
        set_attr(me, "fbone", [FB["Lid_" + side]] * len(me.vertices))
        set_attr(me, "seg", [SEG["Head"]] * len(me.polygons))
        parts.append(me)
        lids[side] = (rec, E)
        # high copy for the bake (fur material, same colour)
        lo = bpy.data.objects.new(key + "_lidhi" + side, me.copy())
        lo.data.materials.clear()
        lo.data.materials.append(CC.mat_fur())
        inst["coll"].objects.link(lo)
    bm = bmesh.new()
    for me in parts:
        bm.from_mesh(me)
    low = bpy.data.meshes.new(key + "_LOW")
    bm.to_mesh(low)
    bm.free()
    for me in parts:
        if me.users == 0:
            bpy.data.meshes.remove(me)
    low.shade_smooth()
    lo = bpy.data.objects.new(key + "_LOW", low)
    low_coll.objects.link(lo)
    # UVs: smart project over the whole low (body + face details) -> one atlas
    activate(lo)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=0.004, rotate=True)
    except TypeError:
        bpy.ops.uv.pack_islands(margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    return lo, tail_pts, lids


# ============================================================== bake
def img(name, size, noncolor):
    im = bpy.data.images.new(name, size, size, alpha=False)
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    return im


def bake_species(key, lo, inst):
    scene = bpy.context.scene
    if "--gpu" in ARGV:
        setup_gpu()
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    mat = bpy.data.materials.new(key + "_bake")
    nt, bsdf = CC._principled(mat)
    node = nt.nodes.new("ShaderNodeTexImage")
    lo.data.materials.clear()
    lo.data.materials.append(mat)
    hi = [o for o in inst["coll"].objects if o.type == "MESH"]
    vl = bpy.context.view_layer
    for o in vl.objects:
        if o is not None:
            o.select_set(False)
    for o in hi:
        o.select_set(True)
    lo.select_set(True)
    vl.objects.active = lo
    rb = scene.render.bake
    rb.use_selected_to_active = True
    rb.cage_extrusion = 0.07
    rb.max_ray_distance = 0.16
    rb.margin = 8
    out = {}
    for pas, nc, kw in (("Color", False, dict(type="DIFFUSE", pass_filter={"COLOR"})),
                        ("Normal", True, dict(type="NORMAL", normal_space="TANGENT")),
                        ("Roughness", True, dict(type="ROUGHNESS")),
                        ("AO", True, dict(type="AO"))):
        im = img(f"{key}_{pas}", BAKE, nc)
        node.image = im
        nt.nodes.active = node
        scene.cycles.samples = (24 if QUICK else 64) if pas == "AO" else 4
        t = time.time()
        if pas == "AO":   # AO on the clean low surface itself: no crease speckle from overlapping sculpt shells
            for o in hi:
                o.hide_render = True
                o.select_set(False)
            bpy.ops.object.bake(use_selected_to_active=False, margin=8, **kw)
            for o in hi:
                o.hide_render = False
        else:
            bpy.ops.object.bake(use_selected_to_active=True, cage_extrusion=0.09, max_ray_distance=0.22, margin=8, **kw)
        log(key, "baked", pas, f"{time.time() - t:.1f}s")
        out[pas] = im
    # albedo x AO (soft), save masters + game copies
    n = BAKE * BAKE * 4
    c = np.empty(n, dtype=np.float32)
    a = np.empty(n, dtype=np.float32)
    out["Color"].pixels.foreach_get(c)
    out["AO"].pixels.foreach_get(a)
    c = c.reshape(-1, 4)
    a = a.reshape(-1, 4)[:, :1]
    c[:, :3] *= 0.3 + 0.7 * a
    out["Color"].pixels.foreach_set(c.ravel())
    d = os.path.join(TEX, key)
    os.makedirs(os.path.join(d, "game_512"), exist_ok=True)
    files = {}
    for pas in ("Color", "Normal", "Roughness"):
        im = out[pas]
        p = os.path.join(d, f"{key}_{pas}.png")
        im.filepath_raw = p
        im.file_format = "PNG"
        im.save()
        g = im.copy()
        g.scale(GAME, GAME)
        gp = os.path.join(d, "game_512", f"{key}_{pas}.png")
        g.filepath_raw = gp
        g.file_format = "PNG"
        g.save()
        files[pas] = (p, gp)
    bpy.data.images.remove(out["AO"])
    # final image material
    fm = image_material(key + "_PBR", out["Color"], out["Normal"], out["Roughness"])
    lo.data.materials.clear()
    lo.data.materials.append(fm)
    bpy.data.materials.remove(mat)
    return files


def image_material(name, col, nor, rough, metal=None):
    mat = bpy.data.materials.new(name)
    nt, b = CC._principled(mat)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = col
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nor
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = rough
    nt.links.new(tr.outputs["Color"], b.inputs["Roughness"])
    if metal is not None:
        tm = nt.nodes.new("ShaderNodeTexImage"); tm.image = metal
        nt.links.new(tm.outputs["Color"], b.inputs["Metallic"])
    return mat


# ============================================================== armature + split
def build_rig(key, B, lo, tail_pts, lids, coll):
    D = B.D
    J = D["J"]
    Hc, Hr = D["H"]
    ad = bpy.data.armatures.new(key + "_rig")
    arm = bpy.data.objects.new(B.sp["title"].title().replace(" ", ""), ad)
    coll.objects.link(arm)
    activate(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones

    def bone(name, h, t, parent=None, roll_to=None, deform=True):
        b = eb.new(name)
        b.head, b.tail = Vector(h), Vector(t)
        if parent:
            b.parent = eb[parent]
        b.use_deform = deform
        if roll_to is not None:
            b.align_roll(roll_to)
        return b
    hip = J["LowerTorso"]
    bone("Root", (0, 0, 0), (0, 0, 0.4), deform=False)
    bone("HumanoidRootPart", hip, hip + Vector((0, 0, 0.4)), "Root")
    bone("LowerTorso", J["LowerTorso"], J["UpperTorso"], "HumanoidRootPart")
    bone("UpperTorso", J["UpperTorso"], J["Head"], "LowerTorso")
    bone("Head", J["Head"], J["Head"] + Vector((0, 0, Hr.z * 1.6)), "UpperTorso")
    for side, s in (("Left", 1), ("Right", -1)):
        S, E, W = J[side + "UpperArm"], J[side + "LowerArm"], J[side + "Hand"]
        bone(side + "UpperArm", S, E, "UpperTorso")
        bone(side + "LowerArm", E, W, side + "UpperArm")
        bone(side + "Hand", W, W + Vector((s * 0.05, -0.08, -0.3)), side + "LowerArm")
        H, K, A = J[side + "UpperLeg"], J[side + "LowerLeg"], J[side + "Foot"]
        bone(side + "UpperLeg", H, K, "LowerTorso")
        bone(side + "LowerLeg", K, A, side + "UpperLeg")
        bone(side + "Foot", A, Vector((A.x, -0.5, 0.1)), side + "LowerLeg")
    # tail chain: 4 bones along the tail curve
    dense = []
    for i in range(len(tail_pts) - 1):
        for k in range(20):
            dense.append(tail_pts[i].lerp(tail_pts[i + 1], k / 20))
    dense.append(tail_pts[-1])
    Ls = [0.0]
    for i in range(1, len(dense)):
        Ls.append(Ls[-1] + (dense[i] - dense[i - 1]).length)

    def at(f):
        target = f * Ls[-1]
        for i in range(1, len(dense)):
            if Ls[i] >= target:
                return dense[i]
        return dense[-1]
    prev = "LowerTorso"
    for i in range(4):
        bone(f"Tail{i + 1}", at(i / 4) if i else tail_pts[0], at((i + 1) / 4), prev)
        if i:
            eb[f"Tail{i + 1}"].use_connect = True
        prev = f"Tail{i + 1}"
    # face bones
    me = lo.data
    fbv = get_attr(me, "fbone")
    pts = {k: [] for k in FACE_BONES}
    for v, f in zip(me.vertices, fbv):
        if f:
            pts[FACE_BONES[f]].append(v.co.copy())
    for side in ("L", "R"):
        rec, E = lids[side]
        c = rec["loc"]
        fwd = (E @ Vector((0, -1, 0))).normalized()
        up = (E @ Vector((0, 0, 1))).normalized()
        bone("Eye_" + side, c, c + fwd * 0.25, "Head")
        bone("Lid_" + side, c, c + up * 0.25, "Head", roll_to=-(E @ Vector((0, 1, 0))))
        bc = sum(pts["Brow_" + side], Vector()) / max(1, len(pts["Brow_" + side]))
        bone("Brow_" + side, bc, bc + Vector((0, -0.15, 0)), "Head")
    mp = pts["Mouth"]
    cl = max(mp, key=lambda p: p.x)
    cr = min(mp, key=lambda p: p.x)
    bone("Mouth_L", cl, cl + Vector((0, -0.12, 0)), "Head")
    bone("Mouth_R", cr, cr + Vector((0, -0.12, 0)), "Head")
    bpy.ops.object.mode_set(mode="OBJECT")
    mouth_half = (cl.x - cr.x) * 0.5
    # split the low into the 15 R15 parts
    seg = get_attr(me, "seg")
    tailt = get_attr(me, "tailt")
    parts = {}
    for name in R15:
        idx = SEG[name]
        bm = bmesh.new()
        bm.from_mesh(me)
        segl = bm.faces.layers.int.get("seg")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[segl] != idx], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        pm = bpy.data.meshes.new(f"{key}__{name}_Geo")
        bm.to_mesh(pm)
        bm.free()
        pm.materials.append(me.materials[0])
        po = bpy.data.objects.new(f"{key}__{name}_Geo", pm)
        coll.objects.link(po)
        po.parent = arm
        weights(po, name, mouth_half)
        mod = po.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        parts[name] = po
    # HumanoidRootPart proxy (invisible in game): 2 x 1 x 1 studs centred on the root joint
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(hip) @ Matrix.Diagonal((2.0, 1.0, 1.0, 1)))
    hm = bpy.data.meshes.new(f"{key}__HumanoidRootPart_Geo")
    bm.to_mesh(hm)
    bm.free()
    ho = bpy.data.objects.new(f"{key}__HumanoidRootPart_Geo", hm)
    coll.objects.link(ho)
    ho.parent = arm
    vg = ho.vertex_groups.new(name="HumanoidRootPart")
    vg.add(list(range(len(hm.vertices))), 1.0, "REPLACE")
    ho.modifiers.new("Armature", "ARMATURE").object = arm
    ho.hide_render = True
    parts["HumanoidRootPart"] = ho
    return arm, parts


def weights(po, part, mouth_half):
    me = po.data
    fb = get_attr(me, "fbone")
    tt = get_attr(me, "tailt")
    groups = {}

    def g(n):
        if n not in groups:
            groups[n] = po.vertex_groups.new(name=n)
        return groups[n]
    for i, v in enumerate(me.vertices):
        if part == "LowerTorso" and tt[i] >= 0:
            t = tt[i]
            wl = max(0.0, 1.0 - t / 0.08)
            if wl > 0:
                g("LowerTorso").add([i], wl, "REPLACE")
            for k in range(4):
                c = 0.125 + 0.25 * k
                w = max(0.0, 1.0 - abs(t - c) / 0.25)
                if k == 0 and t < c:
                    w = 1.0 - wl
                if k == 3 and t > c:
                    w = 1.0
                if w > 0:
                    g(f"Tail{k + 1}").add([i], w, "REPLACE")
            continue
        f = FACE_BONES[fb[i]] if part == "Head" else ""
        if f == "Mouth":
            w = min(1.0, (abs(v.co.x) / max(mouth_half, 1e-4))) ** 1.5
            g("Mouth_L" if v.co.x > 0 else "Mouth_R").add([i], w, "REPLACE")
            if w < 1:
                g("Head").add([i], 1 - w, "REPLACE")
        elif f:
            g(f).add([i], 1.0, "REPLACE")
        else:
            g(part).add([i], 1.0, "REPLACE")


# ============================================================== expressions
def pose_face(arm, lids, expr):
    """neutral / blink / happy / worried via face bones (armature-space pose matrices)."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    if expr == "neutral":
        return
    lid_a = {"blink": 100, "happy": 42, "worried": 18}[expr]
    for side in ("L", "R"):
        rec, E = lids[side]
        c = rec["loc"]
        ax = (E @ Vector((1, 0, 0))).normalized()
        b = pb["Lid_" + side]
        rest = b.bone.matrix_local
        b.matrix = Matrix.Translation(c) @ Matrix.Rotation(math.radians(lid_a), 4, ax) @ Matrix.Translation(-c) @ rest
        bpy.context.view_layer.update()
    s_of = {"L": 1, "R": -1}
    for side in ("L", "R"):
        b = pb["Brow_" + side]
        rest = b.bone.matrix_local
        c = rest.to_translation()
        if expr == "happy":
            m = Matrix.Translation((0, 0, 0.07)) @ Matrix.Translation(c) @ \
                Matrix.Rotation(math.radians(-10 * s_of[side]), 4, "Y") @ Matrix.Translation(-c)
        elif expr == "worried":
            m = Matrix.Translation((0, 0, 0.05)) @ Matrix.Translation(c) @ \
                Matrix.Rotation(math.radians(24 * s_of[side]), 4, "Y") @ Matrix.Translation(-c)
        else:
            m = Matrix.Translation((0, 0, -0.02))
        b.matrix = m @ rest
        bpy.context.view_layer.update()
    for side in ("L", "R"):
        b = pb["Mouth_" + side]
        rest = b.bone.matrix_local
        dz = {"blink": 0.0, "happy": 0.07, "worried": -0.07}[expr]
        dx = {"blink": 0.0, "happy": 0.03, "worried": -0.02}[expr] * s_of[side]
        b.matrix = Matrix.Translation((dx, 0, dz)) @ rest
        bpy.context.view_layer.update()


def store_actions(arm, lids):
    """Single-frame face actions for the rigger (Face_Neutral/Blink/Happy/Worried)."""
    arm.animation_data_create()
    names = []
    for expr in ("neutral", "blink", "happy", "worried"):
        pose_face(arm, lids, expr)
        act = bpy.data.actions.new(f"Face_{expr.title()}")
        act.use_fake_user = True
        arm.animation_data.action = act
        for b in arm.pose.bones:
            if b.name.split("_")[0] in ("Lid", "Brow", "Mouth"):
                for path in ("location", "rotation_quaternion", "scale"):
                    try:
                        b.keyframe_insert(path, frame=1)
                    except Exception:  # noqa: BLE001
                        pass
        names.append(act.name)
    arm.animation_data.action = None
    pose_face(arm, lids, "neutral")
    return names


# ============================================================== outfit atlas
TILE_SPECS = {
    # key: (c1, c2, pattern, n, rough, metal, weave)
    "tee_teal": ("#3FB7B0", "#F4F1E6", "stripes", 6, 0.85, 0, 0.6), "denim": ("#3E5F93", None, "twill", 0, 0.8, 0, 1.0),
    "gingham": ("#E23B3B", "#FFF6EC", "gingham", 7, 0.85, 0, 0.6), "candy_vest": ("#F35DA0", "#FFF1F7", "vstripes", 4, 0.8, 0, 0.5),
    "baker_check": ("#3A3A44", "#E9E6DF", "gingham", 10, 0.85, 0, 0.5), "halfapron": ("#F4F1E8", "#D9D2C4", "gingham", 8, 0.85, 0, 0.5),
    "shoe_red": ("#E0503F", None, "solid", 0, 0.6, 0, 0.3), "burlap": ("#C4A06A", None, "solid", 0, 0.95, 0, 1.4),
    "ranger_shirt": ("#C9B27A", None, "solid", 0, 0.85, 0, 0.7), "ranger_shorts": ("#5E6B3A", None, "solid", 0, 0.85, 0, 0.7),
    "boot": ("#6B4A2E", None, "solid", 0, 0.55, 0, 0.2), "kerchief": ("#F2933A", None, "solid", 0, 0.85, 0, 0.5),
    "felt": ("#B08A52", None, "solid", 0, 0.9, 0, 0.3), "net": ("#F4F1E8", None, "solid", 0, 0.8, 0, 0.0),
    "baker_white": ("#F6F2EA", None, "solid", 0, 0.85, 0, 0.5), "apron_cream": ("#FBF6EC", None, "solid", 0, 0.85, 0, 0.5),
    "toque": ("#FFFFFF", None, "solid", 0, 0.9, 0, 0.3), "cashier_shorts": ("#5BC4E8", None, "solid", 0, 0.85, 0, 0.6),
    "swirl": ("#FF5FA2", "#FFF3A6", "vstripes", 9, 0.15, 0, 0.0), "cook_red": ("#D8402F", None, "solid", 0, 0.85, 0, 0.6),
    "cook_pants": ("#2F3442", None, "solid", 0, 0.85, 0, 0.6), "paper": ("#FBFAF5", None, "solid", 0, 0.7, 0, 0.1),
    "sole": ("#F2EEE6", None, "solid", 0, 0.6, 0, 0.0), "sole_dark": ("#3A2A1E", None, "solid", 0, 0.7, 0, 0.0),
    "gold": ("#E2B84C", None, "solid", 0, 0.28, 1, 0.0), "leather": ("#6A4428", None, "solid", 0, 0.55, 0, 0.15),
    "hatband": ("#5A3A22", None, "solid", 0, 0.6, 0, 0.1), "wood": ("#9A6A3A", "#7A4E28", "grain", 0, 0.55, 0, 0.3),
    "hoop": ("#3E8E5A", None, "solid", 0, 0.35, 0.3, 0.0), "btn": ("#C9A46A", None, "solid", 0, 0.4, 0, 0.0),
    "pinwood": ("#D9A866", "#B9874A", "grain", 0, 0.5, 0, 0.2), "bow": ("#E2304A", None, "solid", 0, 0.45, 0, 0.2),
    "tag": ("#FFFFFF", None, "solid", 0, 0.4, 0, 0.0), "visor": ("#F35DA0", None, "solid", 0, 0.35, 0, 0.2),
    "stick": ("#FFFFFF", None, "solid", 0, 0.4, 0, 0.0), "handle": ("#2B2B30", None, "solid", 0, 0.5, 0, 0.0),
    "steel": ("#C9CDD2", None, "solid", 0, 0.25, 1, 0.0), "hatstripe": ("#D8402F", None, "solid", 0, 0.5, 0, 0.2),
    "rope": ("#8A5A2B", None, "solid", 0, 0.8, 0, 0.8), "choc": ("#3A2015", None, "solid", 0, 0.4, 0, 0.0),
    "cookie": ("#C98A45", None, "solid", 0, 0.7, 0, 0.5),
}
BIG = ["tee_teal", "denim", "gingham", "candy_vest", "baker_check", "halfapron"]
ATLAS = 1024
CELL = 128
TILES = {}


def layout_tiles():
    used = set()
    big_pos = [(0, 0), (2, 0), (4, 0), (6, 0), (0, 2), (2, 2)]
    for k, (cx, cy) in zip(BIG, big_pos):
        TILES[k] = (cx, cy, 2, 2)
        used |= {(cx + i, cy + j) for i in range(2) for j in range(2)}
    free = [(x, y) for y in range(8) for x in range(8) if (x, y) not in used]
    for k in TILE_SPECS:
        if k in TILES:
            continue
        TILES[k] = (*free.pop(0), 1, 1)


def _hex(h):
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)], dtype=np.float32)


def _noise(h, w, cell, rng):
    lo = rng.random((h // cell + 2, w // cell + 2)).astype(np.float32)
    ys = np.linspace(0, h / cell, h)
    xs = np.linspace(0, w / cell, w)
    y0 = ys.astype(int); x0 = xs.astype(int)
    fy = (ys - y0)[:, None]; fx = (xs - x0)[None, :]
    a = lo[y0][:, x0]; b = lo[y0][:, x0 + 1]; c = lo[y0 + 1][:, x0]; d = lo[y0 + 1][:, x0 + 1]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


def build_atlas():
    layout_tiles()
    rng = np.random.default_rng(5)
    col = np.zeros((ATLAS, ATLAS, 3), np.float32)
    hgt = np.zeros((ATLAS, ATLAS), np.float32)
    rgh = np.zeros((ATLAS, ATLAS), np.float32)
    met = np.zeros((ATLAS, ATLAS), np.float32)
    for k, (cx, cy, w, h) in TILES.items():
        c1, c2, pat, n, r, m, weave = TILE_SPECS[k]
        H, W = h * CELL, w * CELL
        v = (np.arange(H, dtype=np.float32) + 0.5)[:, None] / H
        u = (np.arange(W, dtype=np.float32) + 0.5)[None, :] / W
        a, b = _hex(c1), _hex(c2) if c2 else None
        f = np.zeros((H, W), np.float32)
        if pat == "stripes":
            f = (np.sin(v * n * 2 * np.pi) > 0).astype(np.float32) + 0 * u
        elif pat == "vstripes":
            f = (np.sin(u * n * 2 * np.pi) > 0).astype(np.float32) + 0 * v
        elif pat == "gingham":
            f = ((np.sin(u * n * 2 * np.pi) > 0).astype(np.float32) + (np.sin(v * n * 2 * np.pi) > 0)) * 0.5
        elif pat == "grain":
            f = np.clip(np.sin((u * 14 + _noise(H, W, 24, rng) * 2.5) * 2 * np.pi) * 0.5 + 0.5, 0, 1) ** 3
        tile = a[None, None, :] * (1 - f[..., None]) + (b if b is not None else a)[None, None, :] * f[..., None]
        var = _noise(H, W, 16, rng) * 0.12 + _noise(H, W, 4, rng) * 0.06 + 0.88
        if pat == "twill":
            tw = (np.sin((u * W + v * H) * 2 * np.pi / 6) * 0.5 + 0.5)
            var = var * (0.9 + 0.12 * tw)
        tile = tile * var[..., None]
        px, py = cx * CELL, cy * CELL
        col[py:py + H, px:px + W] = np.clip(tile, 0, 1)
        if weave > 0:
            P = 4.0
            wv = (np.sin(u * W * 2 * np.pi / P) + np.sin(v * H * 2 * np.pi / P)) * 0.5
            if pat == "twill":
                wv = np.sin((u * W + v * H) * 2 * np.pi / 6)
            hgt[py:py + H, px:px + W] = wv * weave * 0.5 + _noise(H, W, 8, rng) * weave * 0.4
        else:
            hgt[py:py + H, px:px + W] = _noise(H, W, 32, rng) * 0.15
        rgh[py:py + H, px:px + W] = np.clip(r + (_noise(H, W, 12, rng) - 0.5) * 0.08, 0.02, 1)
        met[py:py + H, px:px + W] = m
    gy, gx = np.gradient(hgt)
    s = 1.2
    nrm = np.dstack((-gx * s, -gy * s, np.ones_like(hgt)))
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    nrm = nrm * 0.5 + 0.5
    d = os.path.join(TEX, "outfit_atlas")
    os.makedirs(os.path.join(d, "game_512"), exist_ok=True)
    imgs = {}
    for name, arr, nc in (("Color", col, False), ("Normal", nrm, True), ("Roughness", np.dstack([rgh] * 3), True),
                          ("Metalness", np.dstack([met] * 3), True)):
        im = bpy.data.images.new("OutfitAtlas_" + name, ATLAS, ATLAS, alpha=False)
        if nc:
            im.colorspace_settings.name = "Non-Color"
        rgba = np.dstack((arr, np.ones((ATLAS, ATLAS), np.float32))).astype(np.float32)
        im.pixels.foreach_set(rgba.ravel())
        p = os.path.join(d, f"OutfitAtlas_{name}.png")
        im.filepath_raw, im.file_format = p, "PNG"
        im.save()
        if name != "Color":
            g = im.copy()
            g.scale(GAME, GAME)
            g.filepath_raw, g.file_format = os.path.join(d, "game_512", f"OutfitAtlas_{name}.png"), "PNG"
            g.save()
        imgs[name] = im
    mat = image_material("CSH_OutfitAtlas", imgs["Color"], imgs["Normal"], imgs["Roughness"], imgs["Metalness"])
    return mat


def mat_key(mat):
    n = mat.name.split(".")[0]
    for pre in ("CSH_Fab_", "CSH_"):
        if n.startswith(pre):
            return n[len(pre):]
    return n


def atlas_uv(me):
    """Box-project each material group into its atlas cell (pattern follows the piece, stripes stay level)."""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    keys = [mat_key(m) if m else "tag" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    groups = {}
    for f in bm.faces:
        k = keys[f.material_index] if f.material_index < len(keys) else "tag"
        if k not in TILE_SPECS:
            log("  unknown outfit material", k)
            k = "tag"
        groups.setdefault(k, []).append(f)
    for k, faces in groups.items():
        vs = {v for f in faces for v in f.verts}
        lo = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
        hi = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
        ext = max(hi - lo) or 1.0
        cx, cy, w, h = TILES[k]
        mg = 3.0 / ATLAS
        x0, y0 = cx * CELL / ATLAS + mg, cy * CELL / ATLAS + mg
        sx, sy = w * CELL / ATLAS - 2 * mg, h * CELL / ATLAS - 2 * mg
        for f in faces:
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                p = (l.vert.co - lo) / ext
                a, b = ((p.y, p.z) if ax == 0 else (p.x, p.z) if ax == 1 else (p.x, p.y))
                l[uvl].uv = (x0 + min(1, a) * sx, y0 + min(1, b) * sy)
    bm.to_mesh(me)
    bm.free()


def build_outfits(key, B, arm, coll, atlas):
    """Fit all 6 roles to this species; returns {role: [(obj, segment)]}."""
    roles = {}
    for role, *_ in CC.ROLES:
        tmpc = new_coll("_dress_tmp")
        inst = CC.instantiate(B, tmpc, f"{key}_{role}", "rest")
        CC.dress(inst, role)
        bpy.context.view_layer.update()
        inv = {e: jn for jn, e in inst["joints"].items()}
        items = []
        for o in inst["objs"]:
            if o.get("tag") not in ("outfit", "prop"):
                continue
            jn = inv.get(o.parent, "Head")
            piece = o.data.name.replace(inst["name"] + "_", "").replace(f"_{inst['name']}", "").split(".")[0]
            me = world_mesh(o, f"{key}__{role}__{piece}")
            if not me.color_attributes:
                CC.init_attrs(me)
            atlas_uv(me)
            me.materials.clear()
            me.materials.append(atlas)
            for p in me.polygons:
                p.material_index = 0
            po = bpy.data.objects.new(me.name, me)
            coll.objects.link(po)
            po.parent = arm
            po["segment"] = jn
            po["role"] = role
            po["piece"] = piece
            items.append(po)
        for o in list(tmpc.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(tmpc)
        roles[role] = items
    return roles


# ============================================================== export
def fbx_export(path, objs, kinds):
    vl = bpy.context.view_layer
    for o in vl.objects:
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    vl.objects.active = objs[0]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    kw = dict(filepath=path, use_selection=True, object_types=kinds, global_scale=0.01, apply_unit_scale=True,
              apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", use_space_transform=True,
              bake_space_transform=False, mesh_smooth_type="FACE", use_mesh_modifiers=False, use_triangles=True,
              use_tspace=True, add_leaf_bones=False, use_armature_deform_only=False, bake_anim=False,
              primary_bone_axis="Y", secondary_bone_axis="X", path_mode="STRIP", embed_textures=False)
    for _ in range(len(kw)):
        try:
            bpy.ops.export_scene.fbx(**kw)
            return os.path.getsize(path) / 1e6
        except TypeError as exc:
            bad = next((k for k in list(kw) if k in str(exc)), None)
            if not bad or bad == "filepath":
                raise
            kw.pop(bad)
    return 0.0


def export_species(key, arm, parts, roles):
    d = os.path.join(FBX, key)
    report = {}
    names = {}
    for name, o in parts.items():
        names[o] = o.name
        o.name = f"{name}_Geo"
        o.data.name = f"{name}_Geo"
    mb = fbx_export(os.path.join(d, f"{key}_R15.fbx"), [arm] + list(parts.values()), {"ARMATURE", "MESH"})
    report["rig_fbx"] = (os.path.join(d, f"{key}_R15.fbx"), round(mb, 3))
    for o, n in names.items():
        o.name = n
        o.data.name = n
    report["outfits"] = {}
    J = None
    for role, items in roles.items():
        rd = os.path.join(d, "outfits", role)
        rr = {"pieces": [], "tris": 0}
        # rigid-skinned role FBX (pieces 100% on their segment bone)
        for o in items:
            vg = o.vertex_groups.get(o["segment"]) or o.vertex_groups.new(name=o["segment"])
            vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
            if not o.modifiers.get("Armature"):
                o.modifiers.new("Armature", "ARMATURE").object = arm
        mbr = fbx_export(os.path.join(rd, f"{key}_{role}_skinned.fbx"), [arm] + items, {"ARMATURE", "MESH"})
        rr["skinned_fbx"] = (os.path.join(rd, f"{key}_{role}_skinned.fbx"), round(mbr, 3))
        # per piece: mesh only, origin = R15 joint pivot of its segment
        for o in items:
            seg = o["segment"]
            piv = arm.data.bones[seg].head_local.copy() if seg in arm.data.bones else Vector()
            me = o.data.copy()
            me.transform(Matrix.Translation(-piv))
            po = bpy.data.objects.new(f"{role}__{o['piece']}__{seg}", me)
            bpy.context.scene.collection.objects.link(po)
            po.location = piv
            p = os.path.join(rd, f"{role}__{o['piece']}__{seg}.fbx")
            pmb = fbx_export(p, [po], {"MESH"})
            lo = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
            hi = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
            ctr = (lo + hi) / 2
            rr["pieces"].append(dict(file=p, segment=seg, tris=tris(me), mb=round(pmb, 4),
                                     bbox_center_from_joint_studs=[round(ctr.x, 3), round(ctr.z, 3), round(-ctr.y, 3)]))
            rr["tris"] += tris(me)
            bpy.data.objects.remove(po)
            bpy.data.meshes.remove(me)
        report["outfits"][role] = rr
    return report


# ============================================================== renders
def copy_char(S, coll, loc, rotz, part_filter=None, pieces=()):
    arm = S["arm"].copy()
    coll.objects.link(arm)
    arm.location = loc
    arm.rotation_euler = (0, 0, math.radians(rotz))
    for name, o in S["parts"].items():
        if name == "HumanoidRootPart" or (part_filter and name not in part_filter):
            continue
        c = o.copy()
        coll.objects.link(c)
        c.parent = arm
        c.matrix_parent_inverse = Matrix.Identity(4)
        c.location = (0, 0, 0)
        c.modifiers["Armature"].object = arm
    for o in pieces:
        c = o.copy()
        coll.objects.link(c)
        c.parent = arm
        c.matrix_parent_inverse = Matrix.Identity(4)
        c.location = (0, 0, 0)
        if c.modifiers.get("Armature"):
            c.modifiers["Armature"].object = arm
    return arm


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    log("wrote", path)


def eevee():
    CC.setup_render()


# ============================================================== main
def main():
    t0 = time.time()
    for d in (OUT, TEX, FBX, REN):
        os.makedirs(d, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    CC.TMP = None
    CC.MATS.clear()
    CC.build_stage()
    report = {"species": {}, "atlas": {}, "memory": {}, "renders": []}

    # ---- 1. hamster recolour before/after (concept pipeline, procedural shading)
    if "hamster" in KEYS:
        v2 = dict(CC.SPECIES["hamster"]["colors"])
        CC.SPECIES["hamster"]["colors"] = dict(CC.HAMSTER_V1_COLORS)
        Bold = CC.build_species("hamster")
        CC.SPECIES["hamster"]["colors"] = v2
        Bnew = CC.build_species("hamster")
        Bsq = CC.build_species("squirrel")
        rc = new_coll("recolor")
        for B, x, lab, sub in ((Bold, -5.2, "BEFORE", "v1 orange"), (Bnew, 0.0, "AFTER", "honey-cream + white, pink accents"),
                               (Bsq, 5.2, "SQUIRREL", "for contrast")):
            CC.instantiate(B, rc, "rc_" + lab, "neutral", loc=(x, 0, 0), rot_z=-15)
            CC.text(rc, lab, x, 6.9, 0.5, align="CENTER")
            CC.text(rc, sub, x, 6.4, 0.24, align="CENTER", bold=False, col="#4A4752")
        CC.text(rc, "HAMSTER RECOLOUR", -8.2, 8.6, 0.7)
        only(["recolor"])
        eevee()
        CC.set_stage("#EEF0E6", (0.0, 4.9), 17.0, (2400, 1350))
        render(os.path.join(REN, "hamster_recolor.png"))
        report["renders"].append(os.path.join(REN, "hamster_recolor.png"))
        for o in list(rc.objects):
            bpy.data.objects.remove(o)
    atlas = build_atlas()
    report["atlas"] = {"size": ATLAS, "cells": {k: list(v) for k, v in TILES.items()},
                       "files": sorted(os.listdir(os.path.join(TEX, "outfit_atlas")))}
    S = {}
    for key in KEYS:
        t = time.time()
        log("=== ", key)
        B, inst, hic = build_high(key)
        lowc = new_coll("_low_" + key)
        only([hic.name, lowc.name], stage=False)
        lo, tail_pts, lids = build_low(key, B, inst, lowc)
        files = bake_species(key, lo, inst)
        rigc = new_coll("rig_" + key)
        only([rigc.name, hic.name, lowc.name], stage=False)
        arm, parts = build_rig(key, B, lo, tail_pts, lids, rigc)
        actions = store_actions(arm, lids)
        roles = build_outfits(key, B, arm, rigc, atlas)
        hi_tris = sum(tris(o.data) for o in inst["coll"].objects if o.type == "MESH")
        for o in list(hic.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(hic)
        bpy.data.objects.remove(lo)
        bpy.data.collections.remove(lowc)
        ex = export_species(key, arm, parts, roles)
        S[key] = dict(arm=arm, parts=parts, roles=roles, lids=lids, B=B, coll=rigc)
        ptris = {n: tris(o.data) for n, o in parts.items() if n != "HumanoidRootPart"}
        D = B.D
        report["species"][key] = dict(
            title=B.sp["title"], tris_total=sum(ptris.values()), tris_by_part=ptris, highpoly_tris=hi_tris,
            hip_height=round(D["hip_z"] - 0.5, 3), height_studs=round(max((o.matrix_world @ Vector(c)).z for o in parts.values()
                                                                           for c in o.bound_box), 2),
            bones=[b.name for b in arm.data.bones], face_actions=actions,
            textures={k: {"master_1024": v[0], "game_512": v[1]} for k, v in files.items()},
            tex_mb_on_disk={k: round(os.path.getsize(v[0]) / 1e6, 2) for k, v in files.items()},
            export=ex)
        log(key, f"done in {time.time() - t:.0f}s")

    # ---- renders with the baked game materials
    eevee()
    keys = list(S)
    lc = new_coll("lineup_final")
    xs = [-6.9, -2.3, 2.3, 6.9][:len(keys)]
    for x, k in zip(xs, keys):
        copy_char(S[k], lc, (x, 0, 0), -16)
        CC.text(lc, S[k]["B"].sp["title"], x, 6.75, 0.5, align="CENTER")
        CC.text(lc, f"{report['species'][k]['tris_total']:,} tris  |  512 maps", x, 6.3, 0.22, align="CENTER", bold=False,
                col="#4A4752")
    CC.text(lc, "FINAL CRITTERS: baked PBR game meshes", -9.8, 8.6, 0.62)
    CC.text(lc, "QuadriFlow quad bodies, R15 split + Tail1-4 + face bones. Rest pose, Eevee, game textures only.",
            -9.8, 8.05, 0.24, bold=False, col="#4A4752")
    only(["lineup_final"])
    CC.set_stage("#E4E8EE", (0.0, 4.4), 20.0, (2560, 1280))
    render(os.path.join(REN, "lineup_final.png"))
    report["renders"].append(os.path.join(REN, "lineup_final.png"))

    oc = new_coll("outfits_all")
    combos = [("squirrel", "ranger"), ("raccoon", "bandit"), ("hamster", "baker"), ("redpanda", "cashier"),
              ("hamster", "cook"), ("squirrel", "civilian")]
    combos = [c for c in combos if c[0] in S]
    xsl = [-9.6 + i * 3.85 for i in range(len(combos))]
    titles = {r[0]: r[1] for r in CC.ROLES}
    for x, (k, role) in zip(xsl, combos):
        copy_char(S[k], oc, (x, 0, 0), -18, pieces=S[k]["roles"][role])
        CC.text(oc, titles[role], x, 7.0, 0.38, align="CENTER")
        CC.text(oc, S[k]["B"].sp["title"].title(), x, 6.6, 0.24, align="CENTER", bold=False, col="#4A4752")
    CC.text(oc, "OUTFITS ON ALL 4: one shared outfit atlas", -11.5, 10.2, 0.75)
    CC.text(oc, "Each outfit is generated from the species' body dims, so all 6 roles exist for every species (FBX per piece).",
            -11.5, 9.62, 0.28, bold=False, col="#4A4752")
    only(["outfits_all"])
    CC.set_stage("#E9E4F2", (0.0, 5.3), 24.0, (2560, 1280))
    render(os.path.join(REN, "outfits_on_all4.png"))
    report["renders"].append(os.path.join(REN, "outfits_on_all4.png"))

    fc = new_coll("faces")
    exprs = ["neutral", "blink", "happy", "worried"]
    for r, k in enumerate(keys):
        Hc = S[k]["B"].D["H"][0]
        for ci, e in enumerate(exprs):
            a = copy_char(S[k], fc, (-6.0 + ci * 4.0, 0, 1.2 + r * 3.5 - Hc.z + 1.6), -12, part_filter={"Head"})
            bpy.context.view_layer.update()
            # pose this copy's face (lid axes come from the species rest data; copy shares rest)
            pose_face(a, S[k]["lids"], e)
        CC.text(fc, S[k]["B"].sp["title"], -8.4, 1.2 + r * 3.5 + 1.3, 0.3, align="RIGHT")
    for ci, e in enumerate(exprs):
        CC.text(fc, e.upper(), -6.0 + ci * 4.0, 1.2 + len(keys) * 3.5 + 0.6, 0.4, align="CENTER")
    only(["faces"])
    CC.set_stage("#ECE8E1", (-1.4, 1.2 + len(keys) * 1.75 + 0.6), 19.0, (2000, 2000))
    render(os.path.join(REN, "face_expressions.png"))
    report["renders"].append(os.path.join(REN, "face_expressions.png"))

    # ---- memory (PERF_BUDGET: critters 512 per set, ~40 MB allowance)
    def mb(px):
        return px * px * 4 * 4 / 3 / 1e6
    n = len(keys)
    report["memory"] = {
        "per_species_game_512_CNR_MB": round(3 * mb(512), 2),
        "per_species_master_1024_CNR_MB": round(3 * mb(1024), 2),
        "outfit_atlas_game_MB(C1024+N/R/M 512)": round(mb(1024) + 3 * mb(512), 2),
        "all_species_game_plus_atlas_MB": round(n * 3 * mb(512) + mb(1024) + 3 * mb(512), 2),
        "if_all_masters_1024_MB": round(n * 3 * mb(1024) + 4 * mb(1024), 2),
        "note": "uncompressed RGBA8 + mips upper bound; PERF_BUDGET critter line = 512 maps, ~40 MB allowance shared with Ranger/VFX",
    }
    with open(os.path.join(OUT, "character_final_report.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    only([f"rig_{k}" for k in keys])
    for k in keys:
        pose_face(S[k]["arm"], S[k]["lids"], "neutral")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "character_final.blend"), compress=True)
    log(f"ALL DONE in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
