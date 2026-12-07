"""Critter Snack Heist: smooth skinning + shared animation set for the 4 final critters.

Input : out/characters/character_final.blend (from build_character_final.py: one armature per species with R15 bone
        names, Tail1-4, face bones, rigid starter weights, 6 role outfits).
Output: out/characters/character_anim.blend (re-skinned rigs + every clip as an Action on the Raccoon / species rigs)
        fbx/<species>/<species>_R15.fbx                     body only, smooth weights
        fbx/<species>/<species>_<role>_R15.fbx              body + merged Outfit_Geo + Prop_*_Geo (6 roles)
        fbx/<species>/<species>_LootSack_skinned.fbx        armature + Prop_LootSack_Geo (rides the right hand)
        fbx/<species>/outfits/<role>/<species>_<role>_skinned.fbx   (re-exported with the body weights)
        anim/anim_<clip>.fbx (+ anim_<clip>_<species>.fbx style variants), anim/anim_clips.json
        final/anim_poses.png, final/anim_strips_<species>.png, final/skin_test.png
        anim_report.json

Conventions (authoring): every joint rotation is an XYZ Euler in degrees expressed in the *parent-aligned rest frame*
(Blender armature axes: +X = character's left, -Y = forward, +Z = up), applied about the joint pivot. That is exactly
what a Roblox Motor6D.Transform is for an axis-aligned R15 rig, so the same numbers retarget to every species.
Only LowerTorso carries translation (in place, root motion off); HumanoidRootPart / Root are never keyed.

Run (from assets/blender):
  & $blender --background --factory-startup out/characters/character_final.blend --python build_character_anim.py -- [--preview] [--no-renders] [--no-export]
"""

import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_character_concepts as CC  # noqa: E402

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = "--preview" in ARGV
DO_RENDERS = "--no-renders" not in ARGV
DO_EXPORT = "--no-export" not in ARGV and not PREVIEW
OUT = os.path.join(CC.REPO, "Assets", "blender", "out", "characters")
FBXD = os.path.join(OUT, "fbx")
ANIMD = os.path.join(OUT, "anim")
REN = os.path.join(OUT, "final")
FPS = 30
SPECIES = ["squirrel", "raccoon", "hamster", "redpanda"]
ARM_NAME = {"squirrel": "Squirrel", "raccoon": "Raccoon", "hamster": "Hamster", "redpanda": "RedPanda"}
ROLES = ["civilian", "bandit", "ranger", "baker", "cashier", "cook"]
# Per-species tuning (2026-12-06 owner notes): the squirrel's tall tail swept into the head and filled the camera
# view, and its "Paws up!" arms stayed beside the cheeks. TAIL_TUNE scales every Tail1-4 key and caps the upward
# lift per bone (degrees, after scaling); species listed here get an anim_<clip>_<species>.fbx for every body clip
# whose tail keys change. PAWS_UP holds the hold-up pose per species ("default" = shared base clip).
TAIL_TUNE = {"squirrel": dict(scale=0.5, max_lift=6.0, max_sway=14.0)}
PAWS_UP = {
    "default": dict(swing=14, rais=112, sweep=0, elbow=58, wrist=32, ftw=6, ut=-6, head=-8, tail=30),
    # squirrel: arms are 1.25 studs vs a ~2.5 stud head, so paws can't clear the head top. Instead: arms high and wide
    # (out past the cheeks), forearms up, paws facing forward, slight lean back so the face + paws read from the front.
    "squirrel": dict(swing=12, rais=135, sweep=-16, elbow=45, wrist=28, ftw=18, ut=-6, head=0, tail=14),
}
R15 = ["Head", "UpperTorso", "LowerTorso", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm",
       "RightLowerArm", "RightHand", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg",
       "RightLowerLeg", "RightFoot"]
TAIL = ["Tail1", "Tail2", "Tail3", "Tail4"]
FACE = ["Eye_L", "Eye_R", "Lid_L", "Lid_R", "Brow_L", "Brow_R", "Mouth_L", "Mouth_R"]
BODY_KEYED = [b for b in R15] + TAIL
UPPER_MASK = ["UpperTorso", "Head", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm", "RightLowerArm",
              "RightHand"]
# Roblox R15 Motor6D joint name for each bone (KeyframeSequence Poses are named after the *part*, i.e. the bone)
MOTOR = {"LowerTorso": "Root", "UpperTorso": "Waist", "Head": "Neck", "LeftUpperArm": "LeftShoulder",
         "LeftLowerArm": "LeftElbow", "LeftHand": "LeftWrist", "RightUpperArm": "RightShoulder",
         "RightLowerArm": "RightElbow", "RightHand": "RightWrist", "LeftUpperLeg": "LeftHip",
         "LeftLowerLeg": "LeftKnee", "LeftFoot": "LeftAnkle", "RightUpperLeg": "RightHip",
         "RightLowerLeg": "RightKnee", "RightFoot": "RightAnkle"}
PARENT = {"HumanoidRootNode": "Root", "LowerTorso": "HumanoidRootNode", "UpperTorso": "LowerTorso",
          "Head": "UpperTorso", "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm",
          "LeftHand": "LeftLowerArm", "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm",
          "RightHand": "RightLowerArm", "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg",
          "LeftFoot": "LeftLowerLeg", "RightUpperLeg": "LowerTorso", "RightLowerLeg": "RightUpperLeg",
          "RightFoot": "RightLowerLeg", "Tail1": "LowerTorso", "Tail2": "Tail1", "Tail3": "Tail2", "Tail4": "Tail3"}
for _f in FACE:
    PARENT[_f] = "Head"


def log(*a):
    print("[anim]", *a, flush=True)


def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def pos(x):
    return x if x > 0 else 0.0


# ======================================================================= scene access
def rig_parts(key):
    coll = bpy.data.collections["rig_" + key]
    arm = bpy.data.objects[ARM_NAME[key]]
    parts = {}
    roles = {r: [] for r in ROLES}
    for o in coll.objects:
        if o.type != "MESH":
            continue
        n = o.name
        if n.startswith(key + "__") and n.endswith("_Geo"):
            parts[n[len(key) + 2:-4]] = o
        elif o.get("role") in roles and "." not in n:
            roles[o["role"]].append(o)
    return arm, parts, roles


def vgroup_weights(o):
    names = {g.index: g.name for g in o.vertex_groups}
    out = []
    for v in o.data.vertices:
        out.append({names[g.group]: g.weight for g in v.groups if g.weight > 1e-6})
    return out


def write_weights(o, weights):
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    groups = {}
    for i, wd in enumerate(weights):
        for n, w in wd.items():
            if n not in groups:
                groups[n] = o.vertex_groups.new(name=n)
            groups[n].add([i], w, "REPLACE")


def cap4(wd):
    items = sorted(wd.items(), key=lambda kv: -kv[1])[:4]
    s = sum(w for _, w in items) or 1.0
    return {n: round(w / s, 5) for n, w in items if w / s > 0.004}


# ======================================================================= 1. skinning
# how far (studs) each part's influence reaches past its seam into the neighbouring part
SEAM_W = {"Head": 0.10, "UpperTorso": 0.17, "LowerTorso": 0.19, "LeftUpperArm": 0.15, "RightUpperArm": 0.15,
          "LeftLowerArm": 0.10, "RightLowerArm": 0.10, "LeftHand": 0.06, "RightHand": 0.06,
          "LeftUpperLeg": 0.17, "RightUpperLeg": 0.17, "LeftLowerLeg": 0.11, "RightLowerLeg": 0.11,
          "LeftFoot": 0.07, "RightFoot": 0.07}
HIER = {(PARENT[b], b) for b in R15 if PARENT.get(b) in R15}


def reskin(key):
    """Seam-distance skinning: each part blends into its neighbours across the shared seam loops (50/50 on the seam,
    smoothstep falloff over SEAM_W), coincident seam verts get identical weights (no cracks), max 4 influences.
    Tail keeps its chain weights with a wider LowerTorso->Tail1 base blend; face shells keep their final weights."""
    arm, parts, _ = rig_parts(key)
    info = {}
    data = {}
    for name in R15:
        o = parts[name]
        mw = o.matrix_world
        wts = vgroup_weights(o)
        co = [mw @ v.co for v in o.data.vertices]
        face = [any(k in FACE for k in wd) for wd in wts]
        tail = [any(k in TAIL for k in wd) for wd in wts]
        data[name] = dict(o=o, co=co, w=wts, face=face, tail=tail)
    # seam detection (coincident verts between different parts)
    allv = []
    for name, d in data.items():
        for i, c in enumerate(d["co"]):
            if not d["face"][i]:
                allv.append((name, i, c))
    kd = KDTree(len(allv))
    for j, (_, _, c) in enumerate(allv):
        kd.insert(c, j)
    kd.balance()
    seam = {}      # (S, X) -> list of positions (on S's side)
    coinc = []     # groups of (part, idx) at the same position
    seen = set()
    for j, (n, i, c) in enumerate(allv):
        if (n, i) in seen:
            continue
        grp = [(allv[k][0], allv[k][1]) for (_, k, _) in kd.find_range(c, 2e-4)]
        if len({g[0] for g in grp}) > 1:
            coinc.append(grp)
            for g in grp:
                seen.add(g)
            ps = {g[0] for g in grp}
            for a in ps:
                for b in ps:
                    if a != b:
                        seam.setdefault((a, b), []).append(c)
    seam_kd = {}
    for pair, pts in seam.items():
        t = KDTree(len(pts))
        for k, p in enumerate(pts):
            t.insert(p, k)
        t.balance()
        seam_kd[pair] = t
    def is_hier(a, b):
        return (a, b) in HIER or (b, a) in HIER
    nbrs = {}
    for (a, b) in seam:
        if is_hier(a, b):       # fused non-adjacent parts (paw resting on the hip...) are cut apart and capped
            nbrs.setdefault(a, set()).add(b)
    nonhier = sorted({tuple(sorted(p)) for p in seam if not is_hier(*p)})
    cut = {}
    for grp in coinc:
        ps = {g[0] for g in grp}
        if any(not is_hier(a, b) for a in ps for b in ps if a != b):
            for (n, i) in grp:
                cut.setdefault(n, set()).add(i)
    # per-vertex raw weights
    for name, d in data.items():
        new = []
        for i, c in enumerate(d["co"]):
            if d["face"][i]:
                new.append(cap4(d["w"][i]))
                continue
            if d["tail"][i] and name == "LowerTorso":
                new.append(None)   # filled below
                continue
            raw = {name: 1.0}
            for x in nbrs.get(name, ()):
                _, _, dist = seam_kd[(name, x)].find(c)
                hier = (name, x) in HIER or (x, name) in HIER
                w = SEAM_W[x] if hier else 0.05
                if dist < w:
                    raw[x] = raw.get(x, 0) + smooth01(1.0 - dist / w)
            new.append(cap4(raw))
        d["new"] = new
    # tail: recompute from the stored tail parameter with a wider base blend
    lt = data["LowerTorso"]
    me = lt["o"].data
    tt = [0.0] * len(me.vertices)
    if "tailt" in me.attributes and len(me.attributes["tailt"].data) == len(me.vertices):
        me.attributes["tailt"].data.foreach_get("value", tt)
    for i in range(len(me.vertices)):
        if lt["new"][i] is not None:
            continue
        t = tt[i]
        if t < 0:      # no parameter: keep the old chain weights
            lt["new"][i] = cap4(lt["w"][i])
            continue
        wd = {}
        wl = 1.0 - smooth01(t / 0.16)
        if wl > 0:
            wd["LowerTorso"] = wl
        for k in range(4):
            cc = 0.125 + 0.25 * k
            w = max(0.0, 1.0 - abs(t - cc) / 0.25)
            if k == 0 and t < cc:
                w = 1.0 - wl
            if k == 3 and t > cc:
                w = 1.0
            if w > 0:
                wd[f"Tail{k + 1}"] = w
        lt["new"][i] = cap4(wd)
    # identical weights on coincident seam verts (within each hierarchy-connected sub-group)
    for grp in coinc:
        comps = []
        for g in grp:
            for comp in comps:
                if any(is_hier(g[0], h[0]) or g[0] == h[0] for h in comp):
                    comp.append(g)
                    break
            else:
                comps.append([g])
        for comp in comps:
            acc = {}
            for (n, i) in comp:
                for b, w in data[n]["new"][i].items():
                    acc[b] = acc.get(b, 0) + w / len(comp)
            acc = cap4(acc)
            for (n, i) in comp:
                data[n]["new"][i] = dict(acc)
    blended = 0
    maxinf = 0
    caps = 0
    for name, d in data.items():
        write_weights(d["o"], d["new"])
        blended += sum(1 for wd in d["new"] if len(wd) > 1)
        maxinf = max(maxinf, max(len(wd) for wd in d["new"]))
        caps += cap_cut_holes(d["o"], cut.get(name, set()))
    info.update(seam_pairs=sorted({tuple(sorted(p)) for p in seam}), nonhier_seams_cut_and_capped=nonhier,
                cap_faces=caps, blended_verts=blended, max_influences=maxinf,
                verts=sum(len(d["co"]) for d in data.values()))
    log(key, "reskinned", info["verts"], "verts,", blended, "blended, max inf", maxinf, "non-hier seams", nonhier)
    return data, info


def cap_cut_holes(o, cut_idx):
    """Close the boundary loops left where fused non-adjacent parts were cut apart (UVs copied from the vert's own
    existing loops, so the cap takes the local fur colour)."""
    if not cut_idx:
        return 0
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    vuv = {}
    for f in bm.faces:
        for lp in f.loops:
            vuv.setdefault(lp.vert.index, lp[uvl].uv.copy())
    bedges = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in bedges:
        for v in e.verts:
            adj.setdefault(v.index, []).append(e)
    seen = set()
    new_faces = []
    for e in bedges:
        if e.index in seen:
            continue
        comp, stack = [], [e]
        while stack:
            x = stack.pop()
            if x.index in seen:
                continue
            seen.add(x.index)
            comp.append(x)
            for v in x.verts:
                stack.extend(y for y in adj[v.index] if y.index not in seen)
        if any(v.index in cut_idx for x in comp for v in x.verts):
            res = bmesh.ops.holes_fill(bm, edges=comp, sides=0)
            new_faces += res.get("faces", [])
    if new_faces:
        tri = bmesh.ops.triangulate(bm, faces=new_faces)
        for f in tri.get("faces", new_faces):
            f.smooth = True
            for lp in f.loops:
                lp[uvl].uv = vuv.get(lp.vert.index, lp[uvl].uv)
    n = len(new_faces)
    bm.to_mesh(me)
    bm.free()
    return n


ALLOW_CACHE = {}


def allowed_parts(seg):
    kids = {b for b, p in PARENT.items() if p == seg and b in R15}
    par = {PARENT[seg]} if PARENT.get(seg) in R15 else set()
    return {seg} | kids | par


def body_weight_kd(data, seg=None):
    """KD over body verts (no face shells, no tail) limited to the outfit piece's segment + its R15 neighbours, so a
    paw resting on the hip never drags the shorts along."""
    allow = allowed_parts(seg) if seg in R15 else set(R15)
    pts = []
    for name, d in data.items():
        if name not in allow:
            continue
        for i, c in enumerate(d["co"]):
            if not d["face"][i] and not d["tail"][i]:
                pts.append((c, d["new"][i]))
    kd = KDTree(len(pts))
    for j, (c, _) in enumerate(pts):
        kd.insert(c, j)
    kd.balance()
    return kd, pts


def transfer_weights(o, kd, pts, k=4):
    mw = o.matrix_world
    out = []
    for v in o.data.vertices:
        p = mw @ v.co
        acc = {}
        tot = 0.0
        for (_, j, dist) in kd.find_n(p, k):
            w = 1.0 / max(dist, 1e-3) ** 2
            tot += w
            for b, x in pts[j][1].items():
                acc[b] = acc.get(b, 0) + x * w
        out.append(cap4({b: x / tot for b, x in acc.items()}))
    write_weights(o, out)


def is_prop(o):
    return str(o.get("segment", "")).endswith("Hand")


def merge_outfit(key, role, pieces, arm, coll):
    """Join the non-prop pieces of a role into one skinned mesh (fewer MeshParts on phones); props stay separate."""
    cloth = [o for o in pieces if not is_prop(o)]
    props = [o for o in pieces if is_prop(o)]
    copies = []
    for o in cloth:
        c = o.copy()
        c.data = o.data.copy()
        coll.objects.link(c)
        copies.append(c)
    vl = bpy.context.view_layer
    for x in vl.objects:
        x.select_set(False)
    for c in copies:
        c.select_set(True)
    vl.objects.active = copies[0]
    with bpy.context.temp_override(active_object=copies[0], selected_editable_objects=copies,
                                   selected_objects=copies):
        bpy.ops.object.join()
    merged = copies[0]
    merged.name = f"{key}__{role}__Outfit"
    merged.data.name = merged.name
    merged["role"] = role
    merged["piece"] = "Outfit"
    merged["segment"] = "UpperTorso"
    merged.parent = arm
    if not merged.modifiers.get("Armature"):
        merged.modifiers.new("Armature", "ARMATURE")
    merged.modifiers["Armature"].object = arm
    for p in props:
        for g in list(p.vertex_groups):
            p.vertex_groups.remove(g)
        p.vertex_groups.new(name=p["segment"]).add(list(range(len(p.data.vertices))), 1.0, "REPLACE")
        if not p.modifiers.get("Armature"):
            p.modifiers.new("Armature", "ARMATURE")
        p.modifiers["Armature"].object = arm
    return merged, props


# ======================================================================= 1b. lid UV fix
def split_tail(key):
    """Moves the tail faces out of LowerTorso_Geo into their own skinned Tail_Geo MeshPart (same armature, same
    weights), so the game can fade the tail for the local camera and keep it out of raycasts. A face goes to the tail
    when every vertex has more Tail1-4 weight than anything else; the seam verts keep identical weights on both
    sides, so nothing cracks."""
    arm, parts, _ = rig_parts(key)
    lt = parts["LowerTorso"]
    tail_idx = {g.index for g in lt.vertex_groups if g.name in TAIL}
    if not tail_idx:
        return 0

    def is_tail(v):
        tw = sum(g.weight for g in v.groups if g.group in tail_idx)
        ow = sum(g.weight for g in v.groups if g.group not in tail_idx)
        return tw > ow

    vt = [is_tail(v) for v in lt.data.vertices]
    faces = [f.index for f in lt.data.polygons if all(vt[i] for i in f.vertices)]
    if not faces:
        return 0
    tail_o = lt.copy()
    tail_o.data = lt.data.copy()
    tail_o.name = tail_o.data.name = f"{key}__Tail_Geo"
    for c in lt.users_collection:
        c.objects.link(tail_o)
    keep = set(faces)
    for o, drop in ((tail_o, lambda i: i not in keep), (lt, lambda i: i in keep)):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if drop(f.index)], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    tail_o["segment"] = "LowerTorso"
    return len(faces)


def fix_lids(key):
    """Closed lids showed head+eye texels (baked while tucked inside the head). Re-map every lid loop into a tiny box
    inside the UV of the head-skin polygon right above that eye, so a closed lid reads as the surrounding fur."""
    arm, parts, _ = rig_parts(key)
    o = parts["Head"]
    me = o.data
    wts = vgroup_weights(o)
    face_v = [any(k in FACE for k in wd) for wd in wts]
    uv = me.uv_layers.active.data
    body_polys = [p for p in me.polygons if not any(face_v[i] for i in p.vertices)]
    verts = [v.co.copy() for v in me.vertices]
    bvh = BVHTree.FromPolygons(verts, [tuple(p.vertices) for p in body_polys])
    fixed = 0
    for side in ("L", "R"):
        lid_v = {i for i, wd in enumerate(wts) if wd.get("Lid_" + side, 0) > 0.5}
        lid_p = [p for p in me.polygons if all(i in lid_v for i in p.vertices)]
        b = arm.data.bones["Lid_" + side]
        c = b.head_local
        up = b.matrix_local.to_3x3().col[1].normalized()
        r = max((verts[i] - c).length for i in lid_v)
        _, _, idx, _ = bvh.find_nearest(c + up * r * 1.85 + (c - Vector((0, 0, c.z))).normalized() * 0.0)
        src = body_polys[idx]
        suv = [uv[li].uv.copy() for li in src.loop_indices]
        u0 = sum(suv, Vector((0, 0))) / len(suv)
        ext = max(max(u.x for u in suv) - min(u.x for u in suv), max(u.y for u in suv) - min(u.y for u in suv))
        luv = [uv[li].uv.copy() for p in lid_p for li in p.loop_indices]
        lo = Vector((min(u.x for u in luv), min(u.y for u in luv)))
        hi = Vector((max(u.x for u in luv), max(u.y for u in luv)))
        lc = (lo + hi) / 2
        s = 0.3 * ext / max(hi.x - lo.x, hi.y - lo.y, 1e-6)
        for p in lid_p:
            for li in p.loop_indices:
                uv[li].uv = u0 + (uv[li].uv - lc) * s
                fixed += 1
    log(key, "lid loops remapped", fixed)
    return fixed


# ======================================================================= 2. pose math
class Rig:
    """Rest data + FK for one armature (fast, no depsgraph)."""

    def __init__(self, arm):
        self.arm = arm
        self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.r3 = {n: m.to_3x3() for n, m in self.rest.items()}
        self.i3 = {n: m.inverted() for n, m in self.r3.items()}
        self.order = [b.name for b in arm.data.bones]   # parents come first in bone order
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        self.hip = self.rest["LowerTorso"].to_translation().z

    def basis(self, pose):
        """pose dict -> {bone: (Quaternion, Vector loc)} in Blender pose-bone basis space."""
        out = {}
        for bn, val in pose.items():
            if bn == "LTp" or bn.startswith("_"):
                continue
            if bn not in self.r3:
                continue
            if isinstance(val, tuple) and len(val) == 2 and isinstance(val[0], Matrix):   # (R3, t) face entries
                R, t = val
            else:
                R = Euler([math.radians(x) for x in val], "XYZ").to_matrix()
                t = None
            q = (self.i3[bn] @ R @ self.r3[bn]).to_quaternion()
            loc = self.i3[bn] @ t if t is not None else Vector()
            out[bn] = (q, loc)
        if "LTp" in pose:
            q, _ = out.get("LowerTorso", (Quaternion(), Vector()))
            out["LowerTorso"] = (q, self.i3["LowerTorso"] @ Vector(pose["LTp"]))
        return out

    def fk(self, basis):
        M = {}
        for n in self.order:
            q, loc = basis.get(n, (Quaternion(), Vector()))
            B = Matrix.Translation(loc) @ q.to_matrix().to_4x4()
            p = self.parent[n]
            if p:
                M[n] = M[p] @ (self.rest[p].inverted() @ self.rest[n]) @ B
            else:
                M[n] = self.rest[n] @ B
        return M

    def apply(self, basis, arm=None):
        arm = arm or self.arm
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            q, loc = basis.get(pb.name, (Quaternion(), Vector()))
            pb.rotation_quaternion = q
            pb.location = loc
            pb.scale = (1, 1, 1)


# ---------------------------------------------------------------- pose building helpers
def P():
    return {}


def add(p, bone, rx=0.0, ry=0.0, rz=0.0):
    v = p.get(bone)
    if v is None:
        v = [0.0, 0.0, 0.0]
        p[bone] = v
    v[0] += rx
    v[1] += ry
    v[2] += rz
    return p


def addp(p, x=0.0, y=0.0, z=0.0):
    return add(p, "LTp", x, y, z)


def arm_(p, side, swing=0.0, rais=0.0, sweep=0.0, elbow=0.0, wrist=0.0, wside=0.0, ftw=0.0):
    """swing + = arm forward, rais + = out to the side, sweep + = across the front (towards the midline),
    elbow + = forearm folds forward/up, wrist + = paw tips back/up."""
    s = 1 if side == "L" else -1
    S = "Left" if side == "L" else "Right"
    add(p, S + "UpperArm", -swing, -s * rais, -s * sweep)
    add(p, S + "LowerArm", -elbow, 0, -s * ftw)
    add(p, S + "Hand", -wrist, -s * wside, 0)
    return p


def leg_(p, side, swing=0.0, spread=0.0, knee=0.0, toes=0.0, turn=0.0):
    """swing + = thigh forward, knee + = shin folds back, toes + = toes up (relative to the shin)."""
    s = 1 if side == "L" else -1
    S = "Left" if side == "L" else "Right"
    add(p, S + "UpperLeg", -swing, -s * spread, s * turn)
    add(p, S + "LowerLeg", knee, 0, 0)
    add(p, S + "Foot", -toes, 0, 0)
    return p


def body_(p, lt=(0, 0, 0), ut=(0, 0, 0), head=(0, 0, 0)):
    """(forward bend, lean to own left, turn to own left) for LowerTorso / UpperTorso / Head."""
    add(p, "LowerTorso", *lt)
    add(p, "UpperTorso", *ut)
    add(p, "Head", *head)
    return p


def tail_(p, lift=0.0, sway=0.0, wave=0.0, ph=0.0, lag=0.7, curl=0.0, wave_lift=0.0):
    """lift + = up (per bone), sway + = to own left, wave = travelling side wave, curl adds lift down the chain."""
    for k in range(4):
        a = ph - k * lag
        add(p, TAIL[k], lift * (0.6 if k == 0 else 0.35) + curl * k * 0.5 + wave_lift * math.sin(a), 0,
            -(sway * (0.5 if k == 0 else 0.3) + wave * math.sin(a)))
    return p


def padd(a, b, k=1.0):
    for n, v in b.items():
        add(a, n, v[0] * k, v[1] * k, v[2] * k)
    return a


def plerp(a, b, t):
    out = {}
    for n in set(a) | set(b):
        va = a.get(n, [0, 0, 0])
        vb = b.get(n, [0, 0, 0])
        out[n] = [va[i] + (vb[i] - va[i]) * t for i in range(3)]
    return out


def keyed(keys, f, loop_T=None):
    """Hermite spline through key poses [(frame, pose)], finite-difference tangents (Catmull-Rom like), zero tangents
    at the ends of one-shots, wrapped tangents for loops (the last key must be at loop_T)."""
    fr = [k[0] for k in keys]
    chans = set()
    for _, p in keys:
        for n in p:
            chans.add(n)
    if f <= fr[0]:
        return {n: list(keys[0][1].get(n, [0, 0, 0])) for n in chans}
    if f >= fr[-1]:
        return {n: list(keys[-1][1].get(n, [0, 0, 0])) for n in chans}
    i = max(j for j in range(len(fr) - 1) if fr[j] <= f)
    t0, t1 = fr[i], fr[i + 1]
    u = (f - t0) / (t1 - t0)
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    n_ = len(keys)

    def val(j, n):
        return keys[j][1].get(n, [0, 0, 0])

    def tangent(j, n, c):
        if 0 < j < n_ - 1:
            return (val(j + 1, n)[c] - val(j - 1, n)[c]) / (fr[j + 1] - fr[j - 1])
        if loop_T is not None:   # wrap: key 0 == key n-1
            a, b = (n_ - 2, 1)
            return (val(b, n)[c] - val(a, n)[c]) / ((fr[b] - fr[0]) + (loop_T - fr[a]))
        return 0.0
    out = {}
    dt = t1 - t0
    for n in chans:
        v = []
        for c in range(3):
            p0, p1 = val(i, n)[c], val(i + 1, n)[c]
            m0, m1 = tangent(i, n, c) * dt, tangent(i + 1, n, c) * dt
            v.append(h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1)
        out[n] = v
    return out


def stepped(f, T, seed, hold=12, amp=1.0, snap=0.3):
    """Periodic stepped noise (quick snap then hold): jittery squirrel glances / tail flicks."""
    n = max(2, int(round(T / hold)))
    rnd = random.Random(seed)
    tg = [rnd.uniform(-1, 1) for _ in range(n)]
    seg = T / n
    i = int(f // seg) % n
    u = (f - i * seg) / seg
    a, b = tg[i - 1], tg[i]
    return amp * (a + (b - a) * smooth01(u / snap))


# ======================================================================= 3. the clips
CLIPS = {}


def clip(name, frames, loop, priority, mask="full", markers=(), desc="", style=False, ground=False, face=False,
         tuned=()):
    """tuned = species that get their own variant of this clip because the generator reads c["species"]."""
    def deco(fn):
        CLIPS[name] = dict(name=name, T=frames, loop=loop, priority=priority, mask=mask, markers=list(markers),
                           desc=desc, gen=fn, style=style, ground=ground, face=face, tuned=tuple(tuned))
        return fn
    return deco


def S(c, k, d=0.0):
    return c["style"].get(k, d)


RELAX = {}
arm_(RELAX, "L", rais=3, elbow=12)
arm_(RELAX, "R", rais=3, elbow=12)
CARRY = dict(swing=40.0, rais=40.0, sweep=0.0, elbow=140.0, wrist=20.0)   # replaced by the IK solve at startup


def carry_arm(p, bounce=0.0):
    arm_(p, "R", CARRY["swing"], CARRY["rais"], CARRY["sweep"], CARRY["elbow"] + bounce, CARRY["wrist"])
    return p


def style_layer(p, f, T, c, kind):
    """Additive species layers (on top of the shared clip)."""
    st = c["style"]
    if not st:
        return p
    ph = 2 * math.pi * f / T
    loco = kind in ("walk", "run", "sneak", "carry_walk", "carry_run", "carry_walk_heavy")
    if st.get("sneaky"):      # raccoon: hunched, paws held up front, side glances, low tail
        body_(p, ut=(7, 0, 0), head=(-7, 0, 0))
        if kind not in ("run", "carry_run"):
            for sd in "LR":
                if kind.startswith("carry") and sd == "R":
                    continue
                arm_(p, sd, swing=14, elbow=34, wrist=-18)
        add(p, "Head", 0, 0, stepped(f, T, 11, hold=max(T / 3, 10), amp=14))
        tail_(p, lift=-8)
        addp(p, z=-0.03)
    if st.get("waddle"):      # hamster: side-to-side rock over the stance foot, stubby arms out
        k = 7.0 if loco else 2.5
        rock = math.cos(ph) if loco else math.sin(ph)
        body_(p, lt=(0, -k * rock, 0), ut=(0, 0.4 * k * rock, 0), head=(0, 0.3 * k * rock, 0))
        addp(p, x=-0.03 * rock if loco else 0.0)
        for sd in "LR":
            if kind.startswith("carry") and sd == "R":
                continue
            arm_(p, sd, rais=10)
    if st.get("jitter"):      # squirrel: snappy glances and tail flicks
        add(p, "Head", stepped(f, T, 21, hold=11, amp=7), 0, stepped(f, T, 22, hold=13, amp=16))
        fl = stepped(f, T, 23, hold=9, amp=1.0, snap=0.18)
        add(p, "Tail3", 12 * fl, 0, 0)
        add(p, "Tail4", 18 * fl, 0, 0)
        add(p, "UpperTorso", 0, 0, stepped(f, T, 24, hold=15, amp=4))
    if st.get("showy"):       # red panda: chest out, chin up, big swishy tail, flourish
        body_(p, ut=(-5, 0, 0), head=(-6, 0, 0))
        tail_(p, lift=10, wave=10 if loco else 6, ph=ph * (2 if loco else 1))
        if kind in ("idle", "walk"):
            body_(p, lt=(0, 0, 4 * math.sin(ph)))
            for sd, sg in (("L", 1), ("R", -1)):
                arm_(p, sd, rais=6, wrist=10 * math.sin(ph + sg))
    return refine_layer(p, f, T, c, kind)


def refine_layer(p, f, T, c, kind):
    """Owner feedback #2 D19 (2026-12-06): stronger per-animal idle / walk / run so each moves like itself.
    squirrel: springy bounding run, hop in the walk, paws at the chest nibbling when idle.
    hamster: round and busy: arms paddling out wide on the run, belly breathing, bobbing head.
    raccoon: low, head-forward lope, rubs its paws together when idle (the classic raccoon fidget).
    red panda: prancing high knees on the walk, big balancing tail on the run, tail curled round when idle."""
    st = c["style"]
    if not st:
        return p
    ph = 2 * math.pi * f / T
    if st.get("jitter"):
        if kind == "run":
            body_(p, lt=(8 * math.sin(2 * ph), 0, 0), ut=(-4 * math.sin(2 * ph), 0, 0))
            addp(p, z=0.05 * abs(math.sin(ph)))
            tail_(p, lift=8, wave_lift=10, ph=2 * ph, lag=0.9)
        elif kind == "walk":
            addp(p, z=0.03 * abs(math.sin(ph)))
            tail_(p, wave_lift=6, ph=2 * ph)
        elif kind == "idle":
            for sd, sg in (("L", 1), ("R", -1)):
                arm_(p, sd, swing=34, sweep=14, elbow=88, wrist=-14 + 7 * math.sin(6 * ph + sg))
            add(p, "Head", -6 + 3 * math.sin(6 * ph), 0, 0)
    if st.get("waddle"):
        if kind == "run":
            for sd, sg in (("L", 1), ("R", -1)):
                arm_(p, sd, rais=16 + 10 * math.sin(2 * ph + sg), elbow=10)
            body_(p, lt=(-5, 0, 0), head=(4 * math.sin(2 * ph), 0, 0))
        elif kind == "walk":
            body_(p, head=(3 * math.sin(2 * ph), 0, 0))
        elif kind == "idle":
            body_(p, lt=(-3 + 2.5 * math.sin(ph), 0, 0), ut=(-2 * math.sin(ph), 0, 0))
            addp(p, z=0.02 * math.sin(ph))
    if st.get("sneaky"):
        if kind == "run":
            body_(p, lt=(6, 0, 0), ut=(4, 0, 0), head=(-10, 0, 0))
            addp(p, z=-0.04)
            for sd in "LR":
                arm_(p, sd, swing=8, elbow=12)
        elif kind == "idle":
            for sd, sg in (("L", 1), ("R", -1)):
                arm_(p, sd, swing=26, sweep=22, elbow=62 + 8 * math.sin(4 * ph + sg * 1.6),
                     wrist=14 * math.sin(4 * ph + sg * 1.6))
    if st.get("showy"):
        if kind == "walk":
            for sd, sg in (("L", 1), ("R", -1)):
                a = ph if sg == 1 else ph + math.pi
                k = pos(math.cos(a))
                leg_(p, sd, swing=14 * k, knee=22 * k, toes=-8 * k)
            addp(p, z=0.02 * abs(math.sin(ph)))
        elif kind == "run":
            tail_(p, lift=6, wave=8, wave_lift=8, ph=ph, lag=0.9)
        elif kind == "idle":
            tail_(p, sway=26, curl=6)
    return p


def air_layer(p, f, T, c, kind):
    """D19: per-animal jump and ledge climb (on top of the shared one-shot keys). t = 0..1 through the clip;
    every layer fades to zero at the clip end so the hand-off to idle / walk is unchanged."""
    st = c["style"]
    if not st:
        return p
    t = min(max(f / T, 0.0), 1.0)
    bell = math.sin(math.pi * t)
    if kind == "jump":
        if st.get("jitter"):      # squirrel: springy, tail whips straight up, paws high
            addp(p, z=0.05 * bell)
            tail_(p, lift=24 * bell, curl=8 * bell)
            for sd in "LR":
                arm_(p, sd, swing=20 * bell, rais=18 * bell)
        if st.get("waddle"):      # hamster: stubby hop, little legs stay down, arms flap out wide
            body_(p, lt=(-6 * bell, 0, 0))
            for sd, sg in (("L", 1), ("R", -1)):
                arm_(p, sd, swing=-30 * bell, rais=(40 + 18 * math.sin(4 * math.pi * t + sg)) * bell)
                leg_(p, sd, swing=-18 * bell, knee=-24 * bell)
        if st.get("sneaky"):      # raccoon: compact and quiet, paws reach forward like grabbing a ledge
            body_(p, lt=(6 * bell, 0, 0), head=(-8 * bell, 0, 0))
            for sd in "LR":
                arm_(p, sd, swing=-40 * bell, rais=-30 * bell, elbow=26 * bell, wrist=-20 * bell)
        if st.get("showy"):       # red panda: arms spread, chest out, a little twist, tail swish
            body_(p, lt=(0, 0, 14 * bell), ut=(-8 * bell, 0, 0), head=(-6 * bell, 0, 0))
            for sd in "LR":
                arm_(p, sd, swing=-50 * bell, rais=46 * bell)
            tail_(p, lift=10 * bell, wave=18 * bell, ph=2 * math.pi * t)
    elif kind == "climb":
        mid = smooth01(min(max((f - 4) / 18.0, 0.0), 1.0)) * (1 - smooth01(min(max((f - 22) / 8.0, 0.0), 1.0)))
        end = smooth01(min(max((f - 22) / 8.0, 0.0), 1.0)) * (1 - t) * 3   # rises after the pull, 0 at the end
        if st.get("jitter"):      # squirrel: quick scrabble up, tail high for balance
            for sd, sg in (("L", 1), ("R", -1)):
                arm_(p, sd, swing=14 * sg * math.sin(1.7 * f) * mid)
                leg_(p, sd, swing=18 * sg * math.sin(1.7 * f + 1) * mid, knee=16 * mid)
            tail_(p, lift=18 * mid, wave=10 * mid, ph=f * 0.9)
        if st.get("waddle"):      # hamster: struggles, legs kick, then a happy butt-wiggle on top
            for sd, sg in (("L", 1), ("R", -1)):
                leg_(p, sd, swing=22 * sg * math.sin(1.2 * f) * mid, knee=20 * mid)
            body_(p, lt=(0, 0, 12 * math.sin(1.6 * f) * end))
        if st.get("sneaky"):      # raccoon: smooth expert pull, then a glance left / right on top
            body_(p, ut=(8 * mid, 0, 0))
            add(p, "Head", 0, 0, 26 * math.sin(2 * math.pi * (f - 22) / 8.0) * end)
        if st.get("showy"):       # red panda: tail swings for balance, chest-out flourish at the top
            tail_(p, lift=12 * mid, wave=20 * mid, ph=f * 0.5)
            body_(p, ut=(-8 * end, 0, 0))
            for sd in "LR":
                arm_(p, sd, rais=30 * end, wrist=20 * end)
    return p


# ---------------------------------------------------------------- locomotion
GAIT = {
    #            T  thigh fwd_bias knee_sw knee_st bob   lean arm   elbow raise tail_lift
    "walk": dict(T=32, th=25, bias=2, ksw=42, kst=6, bob=0.05, lean=3, arm=28, elb=16, rais=5, tl=0, crouch=0.0),
    "run": dict(T=20, th=44, bias=10, ksw=88, kst=22, bob=0.07, lean=13, arm=40, elb=82, rais=10, tl=-18, crouch=0.04),
    "sneak": dict(T=48, th=32, bias=10, ksw=58, kst=28, bob=0.04, lean=15, arm=0, elb=0, rais=0, tl=-6, crouch=0.2),
    "carry_walk": dict(T=36, th=20, bias=2, ksw=36, kst=10, bob=0.055, lean=9, arm=24, elb=22, rais=12, tl=-6,
                       crouch=0.04),
    "carry_run": dict(T=24, th=36, bias=8, ksw=76, kst=24, bob=0.07, lean=15, arm=38, elb=78, rais=14, tl=-16,
                      crouch=0.06),
    "carry_walk_heavy": dict(T=44, th=15, bias=1, ksw=30, kst=16, bob=0.07, lean=16, arm=18, elb=20, rais=26, tl=-14,
                             crouch=0.1),
}


def gait(f, c, kind):
    g = GAIT[kind]
    T = g["T"]
    ph = 2 * math.pi * f / T
    st = c["style"]
    stride = 0.85 if st.get("waddle") else 0.92 if st.get("sneaky") else 1.0
    bounce = 1.25 if st.get("jitter") else 1.0
    armk = 1.3 if st.get("showy") else 1.0
    p = P()
    run = kind in ("run", "carry_run")
    for sd, sg in (("L", 1), ("R", -1)):
        a = ph if sg == 1 else ph + math.pi
        th = g["bias"] + g["th"] * stride * math.sin(a)
        if run:
            knee = g["kst"] + g["ksw"] * pos(math.cos(a - 0.35)) ** 1.3
        else:
            knee = g["kst"] + g["ksw"] * pos(math.cos(a)) ** 1.5 + 6 * pos(math.sin(a - 0.4))
        world = (14 if not run else 10) * math.sin(a) + (6 if not run else -4)
        if kind == "sneak":
            world = -22 + 16 * math.sin(a)      # tiptoe
        leg_(p, sd, swing=th, knee=knee, toes=world - th + knee)
        if kind == "sneak":
            arm_(p, sd, swing=55, rais=8, elbow=72 + 6 * math.sin(a), wrist=-62)
        elif kind.startswith("carry") and sd == "R":
            carry_arm(p, bounce=4 * math.sin(2 * ph))
        else:
            ad = a - 0.25
            arm_(p, sd, swing=-g["arm"] * armk * math.sin(ad), rais=g["rais"],
                 elbow=g["elb"] + (12 if not run else 10) * pos(-math.sin(ad)), wrist=4)
    # pelvis / spine
    if run:
        z = -g["crouch"] - 0.05 - g["bob"] * bounce * math.cos(2 * (ph - math.pi / 2 - 0.35))
    else:
        z = -g["crouch"] - 0.03 * bounce + g["bob"] * bounce * math.cos(2 * ph)
    sway = 0.035 if not run else 0.02
    addp(p, x=-sway * math.cos(ph), z=z)
    yaw = 7 if not run else 10
    body_(p, lt=(g["lean"] * 0.45, 3 * math.cos(ph), -yaw * math.sin(ph)),
          ut=(g["lean"] * 0.55 + 1.5 * math.cos(2 * ph), -2 * math.cos(ph), (yaw + 4) * math.sin(ph)),
          head=(-g["lean"] * 0.8 - 1.5 * math.cos(2 * ph), 0, -3 * math.sin(ph)))
    if kind == "sneak":
        add(p, "Head", -8, 0, 16 * math.sin(ph))
    if kind.startswith("carry"):
        body_(p, lt=(0, 3, 0), ut=(0, 2, 0))
        if kind == "carry_walk_heavy":
            body_(p, lt=(0, 5 * math.cos(ph), 0))
            addp(p, x=-0.04 * math.cos(ph))
    tail_(p, lift=g["tl"], wave=9 if not run else 12, ph=ph, lag=0.8)
    return style_layer(p, f, T, c, kind)


for _k, _desc in (("walk", "walk cycle, in place"), ("run", "run / sprint cycle"),
                  ("sneak", "tiptoe sneak (Snack Bandit mode)"),
                  ("carry_walk", "walk with the loot sack over the right shoulder"),
                  ("carry_run", "run with the loot sack"),
                  ("carry_walk_heavy", "heavy sack: slower, deeper bob, waddle")):
    _T = GAIT[_k]["T"]
    _mk = [("Footstep", _T // 4, "L"), ("Footstep", 3 * _T // 4, "R")]
    clip(_k, _T, True, "Movement", markers=_mk, desc=_desc, style=_k in ("walk", "run", "sneak", "carry_walk"))(
        (lambda kk: (lambda f, c: gait(f, c, kk)))(_k))


@clip("idle", 120, True, "Idle", desc="breathing idle, weight shift, tail sway", style=True)
def c_idle(f, c):
    ph = 2 * math.pi * f / 120
    p = padd(P(), RELAX)
    body_(p, lt=(1, -1.5 * math.sin(ph), 0), ut=(1 + 1.6 * math.sin(2 * ph), 0.8 * math.sin(ph), 1.5 * math.sin(ph)),
          head=(2 - 1.4 * math.sin(2 * ph + 0.6), 0, 3 * math.sin(ph + 0.8)))
    addp(p, x=0.03 * math.sin(ph), z=0.012 * math.sin(2 * ph))
    for sd, sg in (("L", 1), ("R", -1)):
        arm_(p, sd, rais=1.5 * math.sin(2 * ph), elbow=2 * math.sin(2 * ph + 0.5))
        leg_(p, sd, knee=4 + 2.5 * sg * math.sin(ph), swing=1.5 * sg * math.sin(ph), toes=-1)
    tail_(p, lift=2 * math.sin(2 * ph), wave=6, ph=2 * ph, lag=0.6)
    return style_layer(p, f, 120, c, "idle")


@clip("idle2", 180, True, "Idle", desc="idle variant: look around, tail flick")
def c_idle2(f, c):

    ov = keyed([(0, P()), (25, body_(P(), ut=(0, 0, 10), head=(-4, 4, 32))),
                (70, body_(P(), ut=(0, 0, 10), head=(-6, 6, 34))),
                (92, body_(P(), ut=(0, 0, -9), head=(2, -5, -30))),
                (100, tail_(body_(P(), ut=(0, 0, -9), head=(2, -5, -30)), lift=18, curl=10)),
                (108, body_(P(), ut=(0, 0, -9), head=(2, -5, -30))),
                (140, body_(P(), ut=(0, 0, -9), head=(0, -6, -32))),
                (162, P()), (180, P())], f, loop_T=180)
    # the base idle is 120 frames: blend it to a 180-frame loop by re-phasing (180 = 1.5 cycles; keep it seamless)
    base = c_idle(f * 120 / 180, dict(c, style={}))
    return padd(base, ov)


# ---------------------------------------------------------------- air / water / climb
def crouch_pose(depth=0.25, lean=18, knee=70, arms_back=35):
    p = P()
    addp(p, z=-depth)
    body_(p, lt=(lean, 0, 0), ut=(lean * 0.5, 0, 0), head=(-lean * 0.8, 0, 0))
    th = knee * 0.62
    for sd in "LR":
        leg_(p, sd, swing=th, knee=knee, toes=-th + knee)
        arm_(p, sd, swing=-arms_back, rais=10, elbow=20)
    return p


@clip("jump", 12, False, "Movement", desc="take-off into tuck (Roblox plays it as the jump starts)", style=True)
def c_jump(f, c):
    k0 = crouch_pose(0.18, 14, 56, 30)
    tail_(k0, lift=-10)
    k1 = P()
    addp(k1, z=0.05)
    body_(k1, lt=(-4, 0, 0), ut=(-8, 0, 0), head=(-10, 0, 0))
    for sd in "LR":
        leg_(k1, sd, swing=-12, knee=6, toes=-38)
        arm_(k1, sd, swing=150, rais=24, elbow=14, wrist=10)
    tail_(k1, lift=26, curl=6)
    k2 = P()
    addp(k2, z=0.1)
    body_(k2, lt=(8, 0, 0), ut=(4, 0, 0), head=(-10, 0, 0))
    leg_(k2, "L", swing=58, knee=86, toes=10)
    leg_(k2, "R", swing=40, knee=70, toes=6)
    for sd in "LR":
        arm_(k2, sd, swing=40, rais=70, elbow=38)
    tail_(k2, lift=18, curl=8)
    k3 = P()
    addp(k3, z=0.08)
    body_(k3, lt=(6, 0, 0), ut=(2, 0, 0), head=(-6, 0, 0))
    leg_(k3, "L", swing=44, knee=64, toes=6)
    leg_(k3, "R", swing=30, knee=52)
    for sd in "LR":
        arm_(k3, sd, swing=24, rais=64, elbow=32)
    tail_(k3, lift=16, curl=8)
    return air_layer(keyed([(0, k0), (3, k1), (7, k2), (12, k3)], f), f, 12, c, "jump")


@clip("fall", 24, True, "Movement", desc="falling: paws flail, legs bicycle")
def c_fall(f, c):
    ph = 2 * math.pi * f / 24
    p = P()
    body_(p, lt=(-4, 0, 0), ut=(-4 + 2 * math.sin(2 * ph), 0, 0), head=(12, 0, 0))
    for sd, sg in (("L", 1), ("R", -1)):
        a = ph if sg == 1 else ph + math.pi
        arm_(p, sd, swing=22 + 10 * math.sin(a), rais=108 + 16 * math.sin(a), elbow=30 + 22 * math.sin(a + 1),
             wrist=10 * math.sin(a))
        leg_(p, sd, swing=26 + 16 * math.sin(a), knee=46 + 22 * math.cos(a), toes=-14)
    tail_(p, lift=30, wave=14, ph=ph, lag=0.9, curl=6)
    return p


@clip("land", 14, False, "Movement", desc="landing squash and recover", markers=[("Footstep", 1, "L"),
                                                                               ("Footstep", 2, "R")])
def c_land(f, c):
    k0 = P()
    for sd in "LR":
        leg_(k0, sd, swing=24, knee=28, toes=-6)
        arm_(k0, sd, swing=22, rais=90, elbow=30)
    tail_(k0, lift=26)
    k1 = crouch_pose(0.3, 22, 84, -30)
    for sd in "LR":
        arm_(k1, sd, rais=50, elbow=-10)
    tail_(k1, lift=-14, curl=-4)
    k2 = P()
    addp(k2, z=0.03)
    body_(k2, lt=(2, 0, 0), head=(2, 0, 0))
    padd(k2, RELAX)
    tail_(k2, lift=12)
    k3 = padd(P(), RELAX)
    addp(k3, z=-0.03)
    k4 = padd(P(), RELAX)
    return keyed([(0, k0), (2, k1), (6, k2), (10, k3), (14, k4)], f)


@clip("swim", 36, True, "Movement", desc="surface dog-paddle, head up, tail rudder")
def c_swim(f, c):
    ph = 2 * math.pi * f / 36
    p = P()
    body_(p, lt=(28, 0, 3 * math.sin(ph)), ut=(10, 0, -4 * math.sin(ph)), head=(-34, 0, 2 * math.sin(ph)))
    addp(p, z=0.04 * math.sin(2 * ph))
    for sd, sg in (("L", 1), ("R", -1)):
        a = ph if sg == 1 else ph + math.pi
        arm_(p, sd, swing=72 + 34 * math.sin(a), rais=14, sweep=8, elbow=46 - 30 * math.cos(a), wrist=-10 + 25 * math.cos(a))
        b = 2 * ph + (0 if sg == 1 else math.pi)
        leg_(p, sd, swing=18 + 18 * math.sin(b), knee=30 + 16 * math.cos(b), toes=-30)
    tail_(p, lift=-12, wave=18, ph=ph, lag=0.8)
    return p


@clip("climb", 30, False, "Action", desc="short ledge mantle: reach, pull, knee up, stand (script moves the HRP)",
      markers=[("GrabFrame", 4, "ledge"), ("Footstep", 22, "L"), ("Footstep", 28, "R")], style=True)
def c_climb(f, c):
    k0 = P()
    addp(k0, z=0.08)
    body_(k0, lt=(8, 0, 0), ut=(4, 0, 0), head=(-26, 0, 0))
    for sd in "LR":
        arm_(k0, sd, swing=158, rais=16, elbow=10, wrist=-10)
        leg_(k0, sd, swing=8, knee=12, toes=-10)
    tail_(k0, lift=10)
    k1 = P()
    addp(k1, z=-0.12)
    body_(k1, lt=(18, 0, 0), ut=(6, 0, 0), head=(-28, 0, 0))
    for sd in "LR":
        arm_(k1, sd, swing=112, rais=14, elbow=96, wrist=-10)
    leg_(k1, "L", swing=52, knee=84, toes=20)
    leg_(k1, "R", swing=2, knee=30, toes=-20)
    tail_(k1, lift=20, wave=4)
    k2 = P()
    addp(k2, z=0.14)
    body_(k2, lt=(34, 0, 0), ut=(18, 0, 0), head=(-36, 0, 0))
    for sd in "LR":
        arm_(k2, sd, swing=36, rais=12, elbow=18, wrist=40)
    leg_(k2, "L", swing=86, knee=112, toes=24)
    leg_(k2, "R", swing=-12, knee=42, toes=-24)
    tail_(k2, lift=14)
    k3 = P()
    addp(k3, z=0.04)
    body_(k3, lt=(14, 0, 0), ut=(6, 0, 0), head=(-14, 0, 0))
    for sd in "LR":
        arm_(k3, sd, swing=18, rais=8, elbow=26)
    leg_(k3, "L", swing=36, knee=46, toes=-10)
    leg_(k3, "R", swing=30, knee=70, toes=-40)
    tail_(k3, lift=8)
    k4 = padd(P(), RELAX)
    return air_layer(keyed([(0, k0), (8, k1), (15, k2), (22, k3), (30, k4)], f), f, 30, c, "climb")


# ---------------------------------------------------------------- carry
def carry_base(f=0.0, T=90):
    ph = 2 * math.pi * f / T
    p = P()
    body_(p, lt=(4, 3, 0), ut=(8 + 2.2 * math.sin(ph), 2, 0), head=(-7 - 1.5 * math.sin(ph + 0.6), 0, 2 * math.sin(ph)))
    addp(p, z=-0.04 + 0.018 * math.sin(ph))
    carry_arm(p, bounce=2.5 * math.sin(ph + 0.4))
    arm_(p, "L", swing=6, rais=16 + 2 * math.sin(ph), elbow=22)
    for sd in "LR":
        leg_(p, sd, knee=9, swing=3, toes=6)
    tail_(p, lift=-6, wave=5, ph=ph, lag=0.6)
    return p


@clip("carry_idle", 90, True, "Idle", desc="standing with the loot sack over the right shoulder")
def c_carry_idle(f, c):
    return carry_base(f, 90)


@clip("grab", 18, False, "Action", desc="reach, snatch, sling the sack onto the shoulder (ends in carry_idle)",
      markers=[("GrabFrame", 7, "snatch")])
def c_grab(f, c):
    k0 = padd(P(), RELAX)
    k1 = crouch_pose(0.24, 26, 60, 0)
    body_(k1, ut=(18, 0, 0), head=(-6, 0, 0))
    for sd in "LR":
        arm_(k1, sd, swing=74, rais=12, sweep=14, elbow=10, wrist=-24)
    tail_(k1, lift=20)
    k2 = crouch_pose(0.22, 24, 58, 0)
    body_(k2, ut=(16, 0, 0), head=(-4, 0, 0))
    for sd in "LR":
        arm_(k2, sd, swing=66, rais=10, sweep=18, elbow=34, wrist=28)
    tail_(k2, lift=24, curl=6)
    k3 = P()
    addp(k3, z=-0.06)
    body_(k3, lt=(8, 0, 0), ut=(6, 0, -10), head=(-4, 0, 6))
    arm_(k3, "R", swing=CARRY["swing"] * 0.8 + 30, rais=CARRY["rais"] * 0.6, elbow=CARRY["elbow"] * 0.6, wrist=10)
    arm_(k3, "L", swing=24, rais=14, elbow=44)
    for sd in "LR":
        leg_(k3, sd, swing=12, knee=18, toes=6)
    tail_(k3, lift=8)
    return keyed([(0, k0), (5, k1), (7, k2), (12, k3), (18, carry_base(0, 90))], f)


@clip("drop", 14, False, "Action", desc="shrug the sack off the shoulder (detach the sack at HitFrame)",
      markers=[("HitFrame", 7, "release")])
def c_drop(f, c):
    k1 = P()
    addp(k1, z=-0.05)
    body_(k1, lt=(6, -4, -6), ut=(6, -6, -14), head=(-4, 4, 8))
    arm_(k1, "R", swing=42, rais=50, elbow=92, wrist=10)
    arm_(k1, "L", swing=10, rais=20, elbow=24)
    for sd in "LR":
        leg_(k1, sd, knee=14, swing=6, toes=8)
    k2 = P()
    addp(k2, z=-0.08)
    body_(k2, lt=(12, -2, -4), ut=(10, -4, -8), head=(-8, 0, 4))
    arm_(k2, "R", swing=46, rais=24, elbow=20, wrist=-10)
    arm_(k2, "L", swing=8, rais=16, elbow=20)
    for sd in "LR":
        leg_(k2, sd, knee=22, swing=10, toes=12)
    tail_(k2, lift=10)
    return keyed([(0, carry_base(0, 90)), (4, k1), (7, k2), (14, padd(P(), RELAX))], f)


@clip("throw", 22, False, "Action", desc="two-paw heave of the sack forward (detach at HitFrame)",
      markers=[("HitFrame", 10, "release")])
def c_throw(f, c):
    k1 = P()
    addp(k1, z=-0.06)
    body_(k1, lt=(-12, 0, 0), ut=(-10, 0, 0), head=(-8, 0, 0))
    arm_(k1, "R", swing=150, rais=30, elbow=82)
    arm_(k1, "L", swing=140, rais=26, elbow=80)
    leg_(k1, "L", swing=24, knee=20, toes=-20)
    leg_(k1, "R", swing=-10, knee=22, toes=4)
    tail_(k1, lift=22)
    k2 = P()
    addp(k2, y=-0.08, z=-0.03)
    body_(k2, lt=(22, 0, 0), ut=(16, 0, 0), head=(-14, 0, 0))
    for sd in "LR":
        arm_(k2, sd, swing=72, rais=10, sweep=8, elbow=6, wrist=12)
    leg_(k2, "L", swing=36, knee=32, toes=-30)
    leg_(k2, "R", swing=-22, knee=26, toes=10)
    tail_(k2, lift=-10)
    k3 = P()
    addp(k3, y=-0.06, z=-0.04)
    body_(k3, lt=(24, 0, 0), ut=(14, 0, 0), head=(-12, 0, 0))
    for sd in "LR":
        arm_(k3, sd, swing=40, rais=12, sweep=10, elbow=12)
    leg_(k3, "L", swing=32, knee=30, toes=-26)
    leg_(k3, "R", swing=-18, knee=24, toes=8)
    return keyed([(0, carry_base(0, 90)), (6, k1), (10, k2), (14, k3), (22, padd(P(), RELAX))], f)


# ---------------------------------------------------------------- combat (kid-safe magic)
def ready_pose():
    p = P()
    addp(p, z=-0.05)
    body_(p, lt=(4, 0, 0), ut=(4, 0, 0), head=(-4, 0, 0))
    for sd in "LR":
        arm_(p, sd, swing=34, rais=10, elbow=72, wrist=6)
        leg_(p, sd, swing=6, knee=12, toes=6, spread=3)
    tail_(p, lift=10)
    return p


@clip("paw_swipe", 16, False, "Action", mask="upper",
      desc="Paw Swipe: wind-up, glowing paw arc across the front", markers=[("VFXTrigger", 2, "PawGlow"),
                                                                           ("HitFrame", 6, "swipe")])
def c_paw_swipe(f, c):
    k0 = ready_pose()
    k1 = ready_pose()
    body_(k1, lt=(0, 0, -10), ut=(0, 6, -30), head=(0, 0, 18))
    arm_(k1, "R", swing=-54, rais=44, elbow=-12, wrist=-26)
    arm_(k1, "L", swing=6, elbow=6)
    tail_(k1, sway=-30)
    k2 = ready_pose()
    addp(k2, y=-0.08)
    body_(k2, lt=(10, 0, 12), ut=(6, -4, 34), head=(0, 0, -20))
    arm_(k2, "R", swing=36, rais=28, sweep=64, elbow=-50, wrist=20)
    arm_(k2, "L", swing=-10, rais=10, elbow=-30)
    tail_(k2, sway=30)
    k3 = ready_pose()
    addp(k3, y=-0.06)
    body_(k3, lt=(12, 0, 16), ut=(6, -4, 42), head=(0, 0, -26))
    arm_(k3, "R", swing=16, rais=18, sweep=96, elbow=-44, wrist=24)
    arm_(k3, "L", swing=-16, rais=12, elbow=-34)
    tail_(k3, sway=40)
    return keyed([(0, k0), (3, k1), (6, k2), (9, k3), (16, ready_pose())], f)


@clip("charge_dash", 24, False, "Action", desc="Charge Dash: crouch wind-up (rune ring), zoom lean, recover",
      markers=[("VFXTrigger", 1, "RuneRing"), ("VFXTrigger", 8, "DashStreak"), ("HitFrame", 9, "dash")])
def c_charge_dash(f, c):
    k1 = crouch_pose(0.22, 26, 72, 46)
    body_(k1, head=(-14, 0, 0))
    tail_(k1, lift=30, curl=10)

    def zoom(j):
        p = P()
        addp(p, y=-0.1, z=-0.05 + 0.01 * j)
        body_(p, lt=(40, 0, 0), ut=(14 + j, 0, 0), head=(-40 - j, 0, 0))
        leg_(p, "L", swing=62, knee=42 + 2 * j, toes=-8)
        leg_(p, "R", swing=-38, knee=64 - 2 * j, toes=-20)
        for sd in "LR":
            arm_(p, sd, swing=-72 + j, rais=14, elbow=-4, wrist=-22)
        tail_(p, lift=-18, wave=6 * j, ph=j)
        return p
    rec = P()
    addp(rec, z=-0.04)
    body_(rec, lt=(14, 0, 0), ut=(6, 0, 0), head=(-12, 0, 0))
    for sd in "LR":
        leg_(rec, sd, swing=18, knee=26, toes=4)
        arm_(rec, sd, swing=6, rais=18, elbow=24)
    tail_(rec, lift=10)
    return keyed([(0, padd(P(), RELAX)), (6, k1), (9, zoom(0)), (13, zoom(1.5)), (17, zoom(-1)), (24, rec)], f)


@clip("energy_bolt", 24, False, "Action", mask="upper",
      desc="Energy Bolt: two-paw gather at the chest, push both paws forward",
      markers=[("VFXTrigger", 2, "BoltCharge"), ("HitFrame", 13, "release")])
def c_energy_bolt(f, c):
    def gather(j):
        p = P()
        addp(p, z=-0.05)
        body_(p, lt=(-6, 0, 0), ut=(-8 + j, 0, j * 0.5), head=(-4, 0, 0))
        for sd in "LR":
            arm_(p, sd, swing=48, rais=4, sweep=44, elbow=112 + j, wrist=-10)
            leg_(p, sd, swing=6, knee=16, toes=8, spread=3)
        tail_(p, lift=26, curl=8, wave=4 * j, ph=j)
        return p
    push = P()
    addp(push, y=-0.08, z=-0.05)
    body_(push, lt=(10, 0, 0), ut=(12, 0, 0), head=(-14, 0, 0))
    for sd in "LR":
        arm_(push, sd, swing=86, rais=4, sweep=20, elbow=6, wrist=38)
    leg_(push, "L", swing=26, knee=16, toes=-14)
    leg_(push, "R", swing=-16, knee=22, toes=8)
    tail_(push, lift=-16)
    return keyed([(0, padd(P(), RELAX)), (4, gather(0)), (7, gather(1.5)), (10, gather(-1.5)), (13, push),
                  (18, push), (24, padd(P(), RELAX))], f)


@clip("hit_react", 14, False, "Action", desc="cartoon flinch back and recover")
def c_hit(f, c):
    k1 = P()
    addp(k1, y=0.12, z=-0.04)
    body_(k1, lt=(-12, 0, 6), ut=(-15, 4, 8), head=(-20, 6, 10))
    for sd in "LR":
        arm_(k1, sd, swing=22, rais=46, elbow=70, wrist=20)
        leg_(k1, sd, knee=16, swing=-4)
    tail_(k1, lift=34, curl=12)
    k2 = padd(P(), RELAX)
    body_(k2, lt=(6, 0, 0), ut=(5, 0, 0), head=(4, 0, 0))
    return keyed([(0, padd(P(), RELAX)), (2, k1), (7, k2), (14, padd(P(), RELAX))], f)


def lying(c, j=0.0, breathe=0.0, lol=0.0, twitch=0.0):
    p = P()
    drop = c["hip"] - 0.5
    addp(p, y=0.3, z=-drop)
    body_(p, lt=(-84, 0, 0), ut=(4 + breathe, 0, 0), head=(18, 8 * lol, 6 * lol))
    for sd in "LR":
        arm_(p, sd, swing=-12, rais=78 + 4 * breathe, elbow=16)
        leg_(p, sd, swing=36 + j, knee=44 + (twitch if sd == "L" else 0), toes=10, spread=8)
    tail_(p, lift=30, sway=60)
    return p


@clip("ko", 40, False, "Action4", ground=True,
      desc="KO: dizzy wobble, legs buckle, flop onto the back (no injury), ends in ko_loop",
      markers=[("VFXTrigger", 26, "Stars")])
def c_ko(f, c):
    k1 = P()
    addp(k1, x=0.05)
    body_(k1, lt=(0, -5, 0), ut=(2, 8, 0), head=(10, 15, 6))
    for sd in "LR":
        arm_(k1, sd, rais=30, elbow=30)
        leg_(k1, sd, knee=15, swing=4)
    k2 = P()
    addp(k2, x=-0.05)
    body_(k2, lt=(0, 6, 0), ut=(2, -10, 0), head=(12, -15, -6))
    for sd in "LR":
        arm_(k2, sd, rais=34, elbow=26)
        leg_(k2, sd, knee=18, swing=6)
    k3 = P()
    addp(k3, z=-0.3)
    body_(k3, lt=(10, 0, 0), ut=(4, 0, 0), head=(22, 6, 0))
    for sd in "LR":
        arm_(k3, sd, rais=40, elbow=20)
        leg_(k3, sd, swing=40, knee=64, toes=-24)
    k4 = lying(c, j=0)
    k5 = lying(c, j=18)
    addp(k5, z=0.06)
    return keyed([(0, padd(P(), RELAX)), (6, k1), (12, k2), (18, k3), (26, k4), (32, k5), (40, lying(c))], f)


@clip("ko_loop", 60, True, "Action4", ground=True, desc="KO lying loop: head lolls, chest breathes, foot twitch",
      markers=[("VFXTrigger", 0, "Stars")])
def c_ko_loop(f, c):
    ph = 2 * math.pi * f / 60
    return lying(c, breathe=2 * math.sin(2 * ph), lol=math.sin(ph), twitch=12 * pos(math.sin(2 * ph)) ** 4)


@clip("get_up", 30, False, "Action4", ground=True, desc="KO recovery: sit up, squat, pop up, head shake")
def c_get_up(f, c):
    k1 = P()
    sit_drop = c["hip"] - 0.45
    addp(k1, y=0.1, z=-sit_drop)
    body_(k1, lt=(-22, 0, 0), ut=(10, 0, 0), head=(10, 0, 0))
    for sd in "LR":
        arm_(k1, sd, swing=-40, rais=20, elbow=0, wrist=40)
        leg_(k1, sd, swing=84, knee=22, toes=4)
    tail_(k1, lift=10, sway=30)
    k2 = crouch_pose(0.35, 26, 108, -30)
    for sd in "LR":
        arm_(k2, sd, rais=24, elbow=10)
    k3 = padd(P(), RELAX)
    addp(k3, z=0.04)
    body_(k3, lt=(-4, 0, 0), head=(-4, 0, 0))
    tail_(k3, lift=16)
    k4 = padd(P(), RELAX)
    add(k4, "Head", 0, 6, 20)
    k5 = padd(P(), RELAX)
    add(k5, "Head", 0, -6, -20)
    return keyed([(0, lying(c)), (8, k1), (16, k2), (21, k3), (24, k4), (27, k5), (30, padd(P(), RELAX))], f)


# ---------------------------------------------------------------- social
@clip("paws_up", 40, True, "Action", tuned=("squirrel",),
      desc='hold-up reaction "Paws up!": paws raised, frozen, nervous tremble')
def c_paws_up(f, c):
    k = PAWS_UP.get(c.get("species"), PAWS_UP["default"])
    ph = 2 * math.pi * f / 40
    tr = math.sin(5 * ph)
    p = P()
    addp(p, z=0.02 + 0.004 * tr)
    body_(p, lt=(-4, 0, 0), ut=(k["ut"], 0, 1.2 * tr), head=(k["head"] + tr, 0, 0))
    for sd, sg in (("L", 1), ("R", -1)):
        arm_(p, sd, swing=k["swing"], rais=k["rais"] + 2 * tr * sg, sweep=k["sweep"], elbow=k["elbow"],
             wrist=k["wrist"], ftw=k["ftw"])
        leg_(p, sd, spread=-3, knee=6, toes=-8, turn=-6)
    tail_(p, lift=k["tail"], wave=7, ph=5 * ph, lag=0.5, curl=6)
    return p


@clip("wave", 36, True, "Action", mask="upper", desc="friendly wave (right paw)")
def c_wave(f, c):
    ph = 2 * math.pi * f / 36
    p = padd(P(), RELAX)
    body_(p, ut=(-2, -4, 4), head=(-4, 6 + 2 * math.sin(ph), 8))
    addp(p, z=0.015 * math.sin(2 * ph))
    arm_(p, "R", swing=18, rais=128 + 10 * math.sin(2 * ph), elbow=42 + 26 * math.sin(2 * ph + 0.6), wrist=20)
    arm_(p, "L", rais=4, elbow=14)
    tail_(p, lift=10, wave=14, ph=2 * ph, lag=0.6)
    return p


@clip("dance", 64, True, "Action", desc="bouncy side-step dance with arm pumps and tail wag")
def c_dance(f, c):
    b = 2 * math.pi * f / 16
    h = 2 * math.pi * f / 32
    w = 2 * math.pi * f / 64
    p = P()
    addp(p, x=0.14 * math.sin(w), z=-0.07 - 0.06 * math.cos(b))
    body_(p, lt=(2, -6 * math.sin(w), 10 * math.sin(h)), ut=(2 + 3 * math.cos(b), 6 * math.sin(w), -12 * math.sin(h)),
          head=(4 * math.cos(b), 10 * math.sin(h), 6 * math.sin(h)))
    for sd, sg in (("L", 1), ("R", -1)):
        a = h if sg == 1 else h + math.pi
        arm_(p, sd, swing=24 + 20 * math.cos(a), rais=72 + 38 * math.sin(a), elbow=88, wrist=14 * math.sin(b))
        lift = pos(math.sin(a))
        leg_(p, sd, swing=16 * lift, knee=14 + 34 * lift + 6 * (1 - math.cos(b)) / 2, toes=-6 * lift)
    tail_(p, lift=16, wave=24, ph=b, lag=0.7)
    return p


@clip("cheer", 40, True, "Action", desc="happy hop with both paws up")
def c_cheer(f, c):
    a = 2 * math.pi * f / 20
    up = pos(math.sin(a))
    p = P()
    addp(p, z=0.28 * up ** 0.8 - 0.08 * pos(-math.sin(a)))
    body_(p, lt=(-2, 0, 0), ut=(-6, 0, 0), head=(-16 + 4 * up, 0, 0))
    for sd in "LR":
        arm_(p, sd, swing=20, rais=132 + 12 * math.sin(2 * a), elbow=16, wrist=10)
        leg_(p, sd, swing=30 * up, knee=12 + 44 * up + 20 * pos(-math.sin(a)), toes=-20 * up)
    tail_(p, lift=26, wave=16, ph=a, lag=0.6)
    return p


@clip("laugh", 30, True, "Action", desc="belly laugh: paws on tummy, chuckling bob")
def c_laugh(f, c):
    s = math.sin(2 * math.pi * 3 * f / 30)
    big = math.sin(2 * math.pi * f / 30)
    p = P()
    addp(p, z=0.015 * s)
    body_(p, lt=(-2, 0, 0), ut=(-12 + 5 * s - 4 * big, 0, 3 * big), head=(-16 + 6 * s - 4 * big, 4 * big, 0))
    for sd in "LR":
        arm_(p, sd, swing=34, sweep=40, elbow=84, rais=6 + 3 * s)
        leg_(p, sd, knee=6, toes=0)
    tail_(p, lift=10, wave=10, ph=2 * math.pi * 3 * f / 30)
    return p


@clip("sit", 90, True, "Idle", desc="seated (bench / Roblox Seat): paws on knees, breathing")
def c_sit(f, c):
    ph = 2 * math.pi * f / 90
    p = P()
    body_(p, lt=(-4, 0, 0), ut=(4 + 1.5 * math.sin(ph), 0, 0), head=(-4 - math.sin(ph + 0.5), 0, 2 * math.sin(ph)))
    for sd in "LR":
        leg_(p, sd, swing=88, knee=88, toes=0, spread=4)
        arm_(p, sd, swing=46, rais=6, elbow=34, wrist=-8)
    tail_(p, lift=14, sway=20, wave=4, ph=ph)
    return p


@clip("ride_sit", 40, True, "Movement", desc="astride an animal ride: legs wrapped, paws on the reins, gait bob")
def c_ride_sit(f, c):
    ph = 2 * math.pi * f / 40
    g = math.sin(2 * ph)
    p = P()
    addp(p, z=0.04 * g)
    body_(p, lt=(8, 0, 0), ut=(6 + 3 * math.sin(2 * ph + 0.8), 0, 0), head=(-6 - 2 * math.sin(2 * ph + 1.2), 0, 0))
    for sd in "LR":
        leg_(p, sd, swing=56, spread=34, knee=76, toes=10, turn=10)
        arm_(p, sd, swing=52, rais=10, sweep=24, elbow=56 + 4 * g, wrist=-6)
    tail_(p, lift=24, wave=12, ph=2 * ph, lag=0.7)
    return p


@clip("ranger_net_throw", 26, False, "Action", mask="upper",
      desc="Ranger butterfly-net swing (net in the right paw)", markers=[("HitFrame", 13, "net")])
def c_net(f, c):
    def rdy():
        p = P()
        addp(p, z=-0.03)
        arm_(p, "R", swing=40, rais=6, elbow=70)
        arm_(p, "L", rais=8, elbow=18)
        for sd in "LR":
            leg_(p, sd, knee=10, swing=4)
        tail_(p, lift=8)
        return p
    k1 = P()
    addp(k1, z=-0.04)
    body_(k1, lt=(-8, 0, -12), ut=(-4, 4, -35), head=(0, 0, 26))
    arm_(k1, "R", swing=140, rais=40, elbow=50)
    arm_(k1, "L", swing=30, rais=30, elbow=30)
    leg_(k1, "L", swing=20, knee=14)
    leg_(k1, "R", swing=-10, knee=16)
    tail_(k1, sway=-26, lift=12)
    k2 = P()
    addp(k2, y=-0.1, z=-0.08)
    body_(k2, lt=(22, 0, 8), ut=(12, -4, 25), head=(-16, 0, -14))
    arm_(k2, "R", swing=96, rais=6, sweep=34, elbow=4, wrist=24)
    arm_(k2, "L", swing=-12, rais=14, elbow=24)
    leg_(k2, "L", swing=40, knee=36, toes=-18)
    leg_(k2, "R", swing=-20, knee=26, toes=8)
    tail_(k2, sway=24, lift=-8)
    k3 = P()
    addp(k3, y=-0.08, z=-0.07)
    body_(k3, lt=(24, 0, 10), ut=(12, -4, 30), head=(-16, 0, -18))
    arm_(k3, "R", swing=62, rais=6, sweep=50, elbow=8, wrist=20)
    arm_(k3, "L", swing=-16, rais=14, elbow=24)
    leg_(k3, "L", swing=38, knee=34, toes=-16)
    leg_(k3, "R", swing=-18, knee=24, toes=8)
    return keyed([(0, rdy()), (8, k1), (13, k2), (17, k3), (26, rdy())], f)


@clip("ranger_whistle_point", 44, False, "Action", mask="upper",
      desc="Ranger whistle (paw to mouth) then point ahead", markers=[("VFXTrigger", 8, "Whistle")])
def c_whistle(f, c):
    def whistle(j):
        p = P()
        addp(p, z=0.03)
        body_(p, ut=(-8, 0, 0), head=(-10 + j, 0, 0))
        arm_(p, "L", swing=74, sweep=56, elbow=128 + j, wrist=20)
        arm_(p, "R", rais=6, elbow=16)
        for sd in "LR":
            leg_(p, sd, toes=-14, knee=4)
        tail_(p, lift=28, curl=10, wave=3 * j, ph=j)
        return p

    def point(j):
        p = P()
        addp(p, y=-0.04)
        body_(p, lt=(8, 0, 0), ut=(8, 0, 4), head=(-6, 0, -2))
        arm_(p, "R", swing=90 + j, rais=6, sweep=10, elbow=0, wrist=8)
        arm_(p, "L", swing=-10, rais=38, elbow=96, sweep=-30)
        leg_(p, "L", swing=20, knee=10, toes=-6)
        leg_(p, "R", swing=-6, knee=8)
        tail_(p, lift=16, sway=-10)
        return p
    return keyed([(0, padd(P(), RELAX)), (6, whistle(0)), (10, whistle(3)), (14, whistle(-2)), (20, point(0)),
                  (23, point(5)), (28, point(0)), (44, point(0))], f)


# ---------------------------------------------------------------- workers
@clip("baker_knead", 40, True, "Action", desc="baker kneading dough at a table (alternating pushes)",
      markers=[("VFXTrigger", 10, "Flour"), ("VFXTrigger", 30, "Flour")])
def c_knead(f, c):
    ph = 2 * math.pi * f / 40
    p = P()
    addp(p, y=-0.04 * abs(math.sin(ph)), z=-0.03 - 0.03 * abs(math.sin(ph)))
    body_(p, lt=(16, 0, 0), ut=(12 + 2 * abs(math.sin(ph)), 0, 6 * math.sin(ph)), head=(16, 0, -3 * math.sin(ph)))
    for sd, sg in (("L", 1), ("R", -1)):
        pu = pos(math.sin(ph) * sg)
        arm_(p, sd, swing=54 + 18 * pu, rais=6, sweep=20, elbow=44 - 30 * pu, wrist=26)
        leg_(p, sd, knee=8, swing=4, toes=4)
    tail_(p, lift=4, wave=5, ph=ph)
    return p


@clip("cashier_idle", 120, True, "Idle", desc="cashier behind the counter: paws on the counter, finger taps, glances",
      markers=[("Footstep", 64, "tap"), ("Footstep", 70, "tap"), ("Footstep", 76, "tap")])
def c_cashier(f, c):
    ph = 2 * math.pi * f / 120
    p = P()
    addp(p, z=0.01 * math.sin(2 * ph))
    look = keyed([(0, P()), (24, add(P(), "Head", -3, 3, 16)), (50, add(P(), "Head", -3, 3, 16)),
                  (68, add(P(), "Head", 2, -2, -12)), (92, add(P(), "Head", 2, -2, -12)), (110, P()), (120, P())],
                 f, loop_T=120)
    body_(p, lt=(3, 0, 0), ut=(4 + 1.2 * math.sin(2 * ph), 0, 0), head=(4, 0, 0))
    padd(p, look)
    tap = 14 * pos(math.sin(2 * math.pi * (f - 60) / 12)) if 60 <= f < 84 else 0.0
    arm_(p, "L", swing=40, rais=4, sweep=14, elbow=56, wrist=-10)
    arm_(p, "R", swing=40, rais=4, sweep=14, elbow=56, wrist=-10 + tap)
    for sd in "LR":
        leg_(p, sd, knee=5, toes=0)
    tail_(p, lift=4, wave=5, ph=2 * ph)
    return p


@clip("cook_flip", 40, True, "Action", desc="cook flipping with the spatula (right paw), other paw on the hip",
      markers=[("HitFrame", 15, "flip"), ("VFXTrigger", 30, "Sizzle")])
def c_cook(f, c):
    def base(j=0):
        p = P()
        body_(p, lt=(6, 0, 0), ut=(6, 0, 0), head=(12, 0, 0))
        arm_(p, "R", swing=46, rais=10, elbow=70, wrist=-10)
        arm_(p, "L", swing=-14, rais=46, sweep=-20, elbow=96)
        for sd in "LR":
            leg_(p, sd, knee=8, toes=4)
        tail_(p, lift=6)
        return p
    k1 = base()
    addp(k1, z=-0.03)
    arm_(k1, "R", swing=-4, elbow=-6, wrist=-26)
    k2 = base()
    addp(k2, z=0.02)
    body_(k2, head=(-14, 0, 0))
    arm_(k2, "R", swing=16, elbow=26, wrist=64)
    tail_(k2, lift=10)
    k3 = base()
    body_(k3, head=(-22, 0, 0))
    arm_(k3, "R", swing=8, elbow=16, wrist=20)
    k4 = base()
    addp(k4, z=-0.02)
    body_(k4, head=(-2, 0, 0))
    arm_(k4, "R", swing=-2, elbow=4, wrist=-14)
    return keyed([(0, base()), (10, k1), (15, k2), (22, k3), (30, k4), (40, base())], f, loop_T=40)


# ---------------------------------------------------------------- face (face bones only, layered on top)
EXPR = {
    "neutral": dict(),
    "blink": dict(lid=100, brow_z=-0.02),
    "happy": dict(lid=42, brow_z=0.07, brow_roll=-10, mouth_dz=0.07, mouth_dx=0.03),
    "worried": dict(lid=18, brow_z=0.05, brow_roll=12, mouth_dz=-0.07, mouth_dx=-0.02),   # roll 24 -> 12 (twist fix)
    "surprised": dict(lid=-12, brow_z=0.11, brow_roll=-3, mouth_dz=-0.035, mouth_dx=-0.035),
    "dizzy": dict(lid=38, brow_z=0.03, brow_roll=10, mouth_dz=-0.04, mouth_dx=-0.01),
}


def face_pose(rig, prm, gaze=(0.0, 0.0)):
    p = {}
    for side, s in (("L", 1), ("R", -1)):
        lid = prm.get("lid", 0.0)
        ax = rig.r3["Lid_" + side].col[0].normalized()
        p["Lid_" + side] = (Matrix.Rotation(math.radians(lid), 3, ax), Vector())
        br = prm.get("brow_roll", 0.0)
        p["Brow_" + side] = (Matrix.Rotation(math.radians(br * s), 3, "Y"), Vector((0, 0, prm.get("brow_z", 0.0))))
        p["Mouth_" + side] = (Matrix.Identity(3), Vector((prm.get("mouth_dx", 0.0) * s, 0, prm.get("mouth_dz", 0.0))))
        gx, gz = gaze
        p["Eye_" + side] = (Euler((math.radians(gx * (1 if side == "L" else -1)), 0,
                                   math.radians(gz * (1 if side == "L" else -1))), "XYZ").to_matrix(), Vector())
    return p


def mix_expr(a, b, t):
    ka = EXPR[a]
    kb = EXPR[b]
    return {k: ka.get(k, 0.0) + (kb.get(k, 0.0) - ka.get(k, 0.0)) * t for k in set(ka) | set(kb)}


@clip("face_blink", 120, True, "Action4", face=True, desc="blink loop (blink at 3.2 s)")
def c_blink(f, c):
    if 96 <= f <= 104:
        t = smooth01((f - 96) / 3) if f <= 99 else (1.0 if f <= 100 else 1.0 - smooth01((f - 100) / 4))
    else:
        t = 0.0
    return face_pose(c["rig"], mix_expr("neutral", "blink", t))


for _e in ("neutral", "happy", "worried", "surprised"):
    clip("face_" + _e, 2, True, "Action4", face=True, desc=f"{_e} expression (hold)")(
        (lambda e: (lambda f, c: face_pose(c["rig"], EXPR[e])))(_e))


@clip("face_dizzy", 30, True, "Action4", face=True, desc="KO dizzy eyes (eyes roll in circles, half lids)")
def c_dizzy(f, c):
    a = 2 * math.pi * f / 30
    return face_pose(c["rig"], EXPR["dizzy"], gaze=(12 * math.sin(a), 14 * math.cos(a)))


# ======================================================================= 4. carry IK + loot sack
def solve_carry(rig):
    """Pick the right-arm angles that put the paw on top of / just behind the right shoulder (sack neck grip)."""
    sh = rig.rest["RightUpperArm"].to_translation()
    target = Vector((sh.x - 0.17, sh.y + 0.16, sh.z + 0.3))
    x = [40.0, 40.0, 0.0, 140.0]
    lim = [(-40, 130), (0, 120), (-30, 60), (0, 160)]

    def cost(v):
        p = arm_(P(), "R", v[0], v[1], v[2], v[3], 20)
        M = rig.fk(rig.basis(p))
        grip = M["RightHand"] @ Vector((0, 0.12, 0))
        elb = M["RightLowerArm"].to_translation()
        pen = pos(elb.z - (sh.z + 0.1)) ** 2 * 4 + pos(elb.y + 0.15) ** 2 * 2
        return (grip - target).length_squared + pen
    best = cost(x)
    step = 16.0
    while step > 0.25:
        improved = False
        for i in range(4):
            for d in (-step, step):
                y = list(x)
                y[i] = max(lim[i][0], min(lim[i][1], y[i] + d))
                cy = cost(y)
                if cy < best:
                    best, x, improved = cy, y, True
        if not improved:
            step *= 0.5
    CARRY.update(swing=round(x[0], 1), rais=round(x[1], 1), sweep=round(x[2], 1), elbow=round(x[3], 1), wrist=20.0)
    log("carry IK", CARRY, "residual", round(math.sqrt(best), 3))
    return dict(CARRY, residual=round(math.sqrt(best), 3))


def build_loot_sack(key, rig, coll):
    """Re-use the species' bandit snack-bag meshes (sculpted, atlas UVs), sling them over the right shoulder in the
    carry pose and store them in rest space, 100% on RightHand (so every carry clip carries them)."""
    pieces = [bpy.data.objects.get(f"{key}__bandit__{n}") for n in ("SnackBag", "SnackBagTie", "SnackBagChips")]
    pieces = [p for p in pieces if p]
    bag = pieces[0]
    vs = [bag.matrix_world @ v.co for v in bag.data.vertices]
    zmax = max(v.z for v in vs)
    neck = sum((v for v in vs if v.z > zmax - 0.15), Vector()) / max(1, len([v for v in vs if v.z > zmax - 0.15]))
    body = sum(vs, Vector()) / len(vs)
    down = (body - neck).normalized()
    D = Vector((-0.12, 0.62, -0.78)).normalized()
    R1 = down.rotation_difference(D).to_matrix().to_4x4()
    basis = rig.basis(carry_base(0, 90))
    M = rig.fk(basis)
    Mh = M["RightHand"]
    grip = Mh @ Vector((0, 0.1, 0))
    T = Matrix.Translation(grip) @ R1 @ Matrix.Diagonal((1.25, 1.25, 1.25, 1)) @ Matrix.Translation(-neck)
    G = rig.rest["RightHand"] @ Mh.inverted() @ T
    objs = []
    me_all = []
    for o in pieces:
        me = o.data.copy()
        me.transform(o.matrix_world)
        me.transform(G)
        me_all.append(me)
    bm = bmesh.new()
    for me in me_all:
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(f"{key}__LootSack")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials["CSH_OutfitAtlas"])
    for p in me.polygons:
        p.material_index = 0
    so = bpy.data.objects.new(f"{key}__LootSack", me)
    coll.objects.link(so)
    so.parent = rig.arm
    so["segment"] = "RightHand"
    so["piece"] = "LootSack"
    so.vertex_groups.new(name="RightHand").add(list(range(len(me.vertices))), 1.0, "REPLACE")
    so.modifiers.new("Armature", "ARMATURE").object = rig.arm
    objs.append(so)
    return so


# ======================================================================= 5. actions + export
def ctx_for(key, rig, style=True):
    st = {"raccoon": {"sneaky": 1}, "hamster": {"waddle": 1}, "squirrel": {"jitter": 1},
          "redpanda": {"showy": 1}}[key] if style else {}
    return dict(species=key, style=st, hip=rig.hip, rig=rig, tail_tune=TAIL_TUNE.get(key))


def eval_clip(cl, f, c):
    p = cl["gen"](float(f), c)
    tt = c.get("tail_tune")
    if tt and not cl["face"]:
        for bn in TAIL:
            v = p.get(bn)
            if v:
                v[0] = min(v[0] * tt["scale"], tt["max_lift"])
                v[2] = max(-tt["max_sway"], min(tt["max_sway"], v[2] * tt["scale"]))
    return p


def tail_tune_changes(cl, rig, key):
    """True when the species tail tune changes this clip's tail keys by more than 1 degree somewhere."""
    if cl["face"] or key not in TAIL_TUNE:
        return False
    a = ctx_for(key, rig, style=cl["style"])
    b = dict(a, tail_tune=None)
    for fr in range(0, cl["T"] + 1, max(1, cl["T"] // 12)):
        pa, pb = eval_clip(cl, fr, a), eval_clip(cl, fr, b)
        for bn in TAIL:
            va, vb = pa.get(bn, [0, 0, 0]), pb.get(bn, [0, 0, 0])
            if max(abs(va[i] - vb[i]) for i in range(3)) > 1.0:
                return True
    return False


def tail_head_clearance(rig, cl, c):
    """Smallest distance (studs) from the Tail2-4 bone heads/tips to the Head bone segment over the clip."""
    bl = {b.name: b.length for b in rig.arm.data.bones}
    best = (1e9, 0)
    for fr in range(0, cl["T"] + 1, max(1, cl["T"] // 16)):
        M = rig.fk(rig.basis(eval_clip(cl, fr, c)))
        h0 = M["Head"].to_translation()
        h1 = (M["Head"] @ Vector((0, bl["Head"], 0, 1))).to_3d()
        for bn in TAIL[1:]:
            for pt in (M[bn].to_translation(), (M[bn] @ Vector((0, bl[bn], 0, 1))).to_3d()):
                seg = h1 - h0
                t = max(0.0, min(1.0, (pt - h0).dot(seg) / max(1e-9, seg.length_squared)))
                d = (pt - (h0 + seg * t)).length
                if d < best[0]:
                    best = (d, fr)
    return round(best[0], 3), best[1]


def paws_up_metrics(rig, c):
    """Paw height over the top of the Head bone (studs, + = above) and paw-to-head distance, frame 0."""
    cl = CLIPS["paws_up"]
    M = rig.fk(rig.basis(eval_clip(cl, 0, c)))
    bl = {b.name: b.length for b in rig.arm.data.bones}
    top = (M["Head"] @ Vector((0, bl["Head"], 0, 1))).to_3d()
    out = {}
    for sd in ("Left", "Right"):
        hand = (M[sd + "Hand"] @ Vector((0, bl[sd + "Hand"], 0, 1))).to_3d()
        out[sd] = dict(above_head_top=round(hand.z - top.z, 3), to_head_top=round((hand - top).length, 3))
    return out


def frames_of(cl):
    return list(range(0, cl["T"] + 1)) if cl["T"] > 1 else [0, 1]


def make_action(rig, cl, c, name):
    act = bpy.data.actions.get(name)
    if act:
        bpy.data.actions.remove(act)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm = rig.arm
    arm.animation_data_create()
    arm.animation_data.action = act
    frs = frames_of(cl)
    if cl["T"] <= 2:
        frs = [0, 1]
    series = {}
    prevq = {}
    for fr in frs:
        src = fr % cl["T"] if (cl["loop"] and fr == cl["T"]) else fr
        if cl["T"] <= 2:
            src = 0
        pose = eval_clip(cl, src, c)
        b = rig.basis(pose)
        keyset = FACE if cl["face"] else BODY_KEYED
        for bn in keyset:
            q, loc = b.get(bn, (Quaternion(), Vector()))
            if bn in prevq and prevq[bn].dot(q) < 0:
                q = -q
            prevq[bn] = q
            s = series.setdefault(bn, ([], []))
            s[0].append((fr, q))
            s[1].append((fr, loc))
    for bn, (qs, ls) in series.items():
        chans = [("rotation_quaternion", i, [(f_, q[i]) for f_, q in qs]) for i in range(4)]
        if bn == "LowerTorso" or bn in FACE:
            chans += [("location", i, [(f_, l[i]) for f_, l in ls]) for i in range(3)]
        for prop, i, pts in chans:
            path = f'pose.bones["{bn}"].{prop}'
            try:
                fc = act.fcurve_ensure_for_datablock(arm, path, index=i, group_name=bn)
            except AttributeError:
                fc = act.fcurves.new(path, index=i, action_group=bn)
            fc.keyframe_points.add(len(pts))
            fc.keyframe_points.foreach_set("co", [x for pt in pts for x in pt])
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            fc.update()
    for (mname, mf, mval) in cl["markers"]:
        m = act.pose_markers.new(f"{mname}:{mval}")
        m.frame = mf
    arm.animation_data.action = None
    return act


def fbx_kw(path, anim=False):
    kw = dict(filepath=path, use_selection=True, global_scale=0.01, apply_unit_scale=True,
              apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", use_space_transform=True,
              bake_space_transform=False, mesh_smooth_type="FACE", use_mesh_modifiers=False, use_triangles=True,
              use_tspace=True, add_leaf_bones=False, use_armature_deform_only=False, primary_bone_axis="Y",
              secondary_bone_axis="X", path_mode="STRIP", embed_textures=False, bake_anim=anim)
    if anim:
        kw.update(object_types={"ARMATURE"}, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                  bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                  bake_anim_simplify_factor=0.0)
    else:
        kw.update(object_types={"ARMATURE", "MESH"})
    return kw


def run_fbx(kw):
    for _ in range(len(kw)):
        try:
            bpy.ops.export_scene.fbx(**kw)
            return os.path.getsize(kw["filepath"]) / 1e6
        except TypeError as exc:
            bad = next((k for k in list(kw) if k in str(exc)), None)
            if not bad or bad == "filepath":
                raise
            kw.pop(bad)
    return 0.0


def select_only(objs):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.hide_viewport = False
        o.select_set(True)
    vl.objects.active = objs[0]


def export_anim(arm, act, cl, path):
    rig_rest(arm)
    arm.animation_data_create()
    arm.animation_data.action = act
    ad = arm.animation_data
    if hasattr(ad, "action_slot") and ad.action_slot is None and len(getattr(act, "slots", [])):
        ad.action_slot = act.slots[0]
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = max(1, cl["T"]) if cl["T"] > 2 else 1
    select_only([arm])
    mb = run_fbx(fbx_kw(path, anim=True))
    arm.animation_data.action = None
    return mb


def rig_rest(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)


def face_armature(src):
    keep = {"Root", "HumanoidRootNode", "LowerTorso", "UpperTorso", "Head"} | set(FACE)
    o = src.copy()
    o.data = src.data.copy()
    o.name = src.name + "_FaceOnly"
    bpy.context.scene.collection.objects.link(o)
    select_only([o])
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in list(o.data.edit_bones):
        if eb.name not in keep:
            o.data.edit_bones.remove(eb)
    bpy.ops.object.mode_set(mode="OBJECT")
    o.animation_data_clear()
    return o


def export_rig(path, arm, objs_named):
    """objs_named: [(obj, export_name)] renamed for the duration of the export (Roblox reads <Part>_Geo)."""
    olds = []
    for o, nm in objs_named:
        clash = bpy.data.objects.get(nm)
        if clash and clash is not o:
            clash.name = nm + "_tmpclash"
            olds.append((clash, nm, clash.data.name if clash.data else None))
        olds.append((o, o.name, o.data.name))
        o.name = nm
        o.data.name = nm
    rig_rest(arm)
    select_only([arm] + [o for o, _ in objs_named])
    mb = run_fbx(fbx_kw(path))
    for o, nm, dn in reversed(olds):
        o.name = nm
        if dn and o.data:
            o.data.name = dn
    return mb


# ======================================================================= 6. checks
def eval_world_mesh(o):
    dg = bpy.context.evaluated_depsgraph_get()
    oe = o.evaluated_get(dg)
    me = oe.to_mesh()
    mw = o.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    ps = [tuple(p.vertices) for p in me.polygons]
    oe.to_mesh_clear()
    return vs, ps


def penetration(body_objs, cloth):
    verts, polys = [], []
    for o in body_objs:
        vs, ps = eval_world_mesh(o)
        off = len(verts)
        verts += vs
        polys += [tuple(i + off for i in p) for p in ps]
    bvh = BVHTree.FromPolygons(verts, polys)
    # orientation probe: a point far in front of the chest must read as "outside"
    votes = 0
    for probe in (Vector((0, -6, 2.0)), Vector((0, 6, 2.0)), Vector((6, 0, 2.0)), Vector((-6, 0, 2.0)),
                  Vector((0, 0, 9)), Vector((4, -4, 1.0)), Vector((-4, 4, 3.0))):
        hit = bvh.find_nearest(probe)
        votes += 1 if (probe - hit[0]).dot(hit[1]) > 0 else -1
    sgn = 1.0 if votes >= 0 else -1.0
    vs, _ = eval_world_mesh(cloth)
    inside = set()
    for i, v in enumerate(vs):
        hit = bvh.find_nearest(v)
        if hit[0] is not None and sgn * (v - hit[0]).dot(hit[1]) < -0.03:
            inside.add(i)
    return inside, len(vs)


def fbx_roundtrip_error(path, rig, cl, c, frame):
    """Re-import an exported clip and compare its world-space bone heads at `frame` with the authored pose."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    sc = bpy.context.scene
    M = rig.fk(rig.basis(eval_clip(cl, frame, c)))
    ref = M["LowerTorso"].to_translation()
    best = 1e9
    for fr in (frame, frame + 1):
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        mw = arm.matrix_world
        lt = mw @ arm.pose.bones["LowerTorso"].head
        hu = mw @ arm.data.bones["UpperTorso"].head_local
        hl = mw @ arm.data.bones["LowerTorso"].head_local
        s = (hu - hl).length / max(1e-6, (rig.rest["UpperTorso"].to_translation()
                                          - rig.rest["LowerTorso"].to_translation()).length)
        err = 0.0
        for bn in BODY_KEYED:
            pb = arm.pose.bones.get(bn)
            if not pb:
                continue
            hw = (mw @ pb.head - lt) / s
            err = max(err, (hw - (M[bn].to_translation() - ref)).length)
        best = min(best, err)
    for o in new:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o)
    return round(best, 4)


# ======================================================================= 7. renders
def setup_stage():
    old = bpy.data.collections.get("_stage")
    if old:
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(old)
    CC.build_stage()
    CC.setup_render()
    sc = bpy.context.scene
    try:
        sc.eevee.taa_render_samples = 24 if PREVIEW else 64
    except AttributeError:
        pass


def show(colls):
    keep = set(colls) | {"_stage"}
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = lc.name not in keep


def copy_rig(key, coll, rig, loc, rotz, extra=()):
    arm, parts, _ = rig_parts(key)
    a = arm.copy()
    a.animation_data_clear()
    coll.objects.link(a)
    a.location = loc
    a.rotation_euler = (0, 0, math.radians(rotz))
    for name, o in list(parts.items()) + [(x.name, x) for x in extra]:
        if name == "HumanoidRootPart":
            continue
        cpy = o.copy()
        coll.objects.link(cpy)
        cpy.parent = a
        cpy.matrix_parent_inverse = Matrix.Identity(4)
        cpy.location = (0, 0, 0)
        cpy.rotation_euler = (0, 0, 0)
        cpy.hide_render = False
        if cpy.modifiers.get("Armature"):
            cpy.modifiers["Armature"].object = a
    return a


def render_row(coll_name, width, height, px_w, path, cz=None):
    show([coll_name])
    h_px = int(px_w * height / width)
    CC.set_stage("#E8E6EE", (0.0, cz if cz is not None else height * 0.5 - 0.6), width, (px_w, h_px))
    sc = bpy.context.scene
    sc.render.resolution_percentage = 100
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def stack_rows(paths, out):
    imgs = [bpy.data.images.load(p) for p in paths]
    w = max(i.size[0] for i in imgs)
    rows = []
    for im in imgs:
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(im.size[1], im.size[0], 4)
        if im.size[0] < w:
            pad = np.ones((im.size[1], w - im.size[0], 4), np.float32)
            a = np.concatenate([a, pad], axis=1)
        rows.append(a)
    full = np.concatenate(list(reversed(rows)), axis=0)   # Blender pixels are bottom-up
    res = bpy.data.images.new(os.path.basename(out), w, full.shape[0], alpha=False)
    res.pixels.foreach_set(full.ravel())
    res.filepath_raw = out
    res.file_format = "PNG"
    res.save()
    for im in imgs:
        bpy.data.images.remove(im)
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass
    log("wrote", out)
    return out


def clear_coll(name):
    c = bpy.data.collections.get(name)
    if c:
        for o in list(c.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(c)
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


# ======================================================================= main
def main():
    t0 = time.time()
    for d in (ANIMD, REN):
        os.makedirs(d, exist_ok=True)
    report = {"species": {}, "clips": {}, "carry": {}, "checks": {}, "exports": {}}
    for a in [a for a in bpy.data.actions if a.name.startswith("Face_")]:
        bpy.data.actions.remove(a)
    # Roblox avatar spec: Root > HumanoidRootNode > LowerTorso ... (the HumanoidRootPart is the part, not the bone)
    for k in SPECIES:
        arm = bpy.data.objects[ARM_NAME[k]]
        b = arm.data.bones.get("HumanoidRootPart")
        if b:
            b.name = "HumanoidRootNode"
        for o in bpy.data.collections["rig_" + k].objects:
            g = o.vertex_groups.get("HumanoidRootPart") if o.type == "MESH" else None
            if g:
                g.name = "HumanoidRootNode"
    report["bone_rename"] = "HumanoidRootPart -> HumanoidRootNode (Roblox character spec)"
    rigs = {k: Rig(bpy.data.objects[ARM_NAME[k]]) for k in SPECIES}
    report["carry"] = solve_carry(rigs["raccoon"])
    merged = {}
    sacks = {}
    for key in SPECIES:
        data, info = reskin(key)
        info["lid_loops_remapped"] = fix_lids(key)
        info["tail_geo_faces"] = split_tail(key)
        kds = {}
        arm, parts, roles = rig_parts(key)
        coll = bpy.data.collections["rig_" + key]
        merged[key] = {}
        for role in ROLES:
            for o in roles[role]:
                if not is_prop(o):
                    seg = o.get("segment", "UpperTorso")
                    if seg not in kds:
                        kds[seg] = body_weight_kd(data, seg)
                    transfer_weights(o, *kds[seg])
            m, props = merge_outfit(key, role, roles[role], arm, coll)
            merged[key][role] = (m, props)
            for o in roles[role]:
                o.hide_render = True
                o.hide_set(True)
        sacks[key] = build_loot_sack(key, rigs[key], coll)
        info["hip_z"] = round(rigs[key].hip, 3)
        report["species"][key] = info

    # ---- actions
    actions = {}
    base_rig = rigs["raccoon"]
    for name, cl in CLIPS.items():
        c = ctx_for("raccoon", base_rig, style=False)
        actions[(name, None)] = make_action(base_rig, cl, c, "anim_" + name)
        for key in SPECIES:
            if cl["style"] or cl["ground"] or key in cl["tuned"] or tail_tune_changes(cl, rigs[key], key):
                cs = ctx_for(key, rigs[key], style=cl["style"])
                actions[(name, key)] = make_action(rigs[key], cl, cs, f"anim_{name}_{key}")
        report["clips"][name] = dict(frames=cl["T"], seconds=round(cl["T"] / FPS, 3), loop=cl["loop"],
                                     priority=cl["priority"], mask=cl["mask"], desc=cl["desc"],
                                     markers=[dict(name=m[0], frame=m[1], time=round(m[1] / FPS, 3), value=m[2])
                                              for m in cl["markers"]],
                                     channels="face" if cl["face"] else "body",
                                     variants=[k for k in SPECIES if (name, k) in actions])
    log("actions built", len(actions))

    # ---- clipping check (outfits vs body over sampled frames)
    chk = {}
    probe = ["idle", "walk", "run", "sneak", "carry_walk", "carry_walk_heavy", "grab", "paw_swipe", "charge_dash",
             "energy_bolt", "ko", "get_up", "paws_up", "wave", "dance", "cheer", "laugh", "sit", "ride_sit", "swim",
             "climb", "ranger_net_throw", "baker_knead", "cook_flip"]
    for key in (["raccoon"] if PREVIEW else SPECIES):
        rig = rigs[key]
        arm, parts, _ = rig_parts(key)
        body = [o for n, o in parts.items() if n != "HumanoidRootPart"]
        for role in (["civilian"] if PREVIEW else ROLES):
            cloth = merged[key][role][0]
            rig_rest(arm)
            bpy.context.view_layer.update()
            base, nv = penetration(body, cloth)
            worst = (0.0, "")
            tot = []
            for name in (probe[:6] if PREVIEW else probe):
                cl = CLIPS[name]
                c = ctx_for(key, rig, style=cl["style"])
                for fr in np.linspace(0, cl["T"], 4):
                    rig.apply(rig.basis(eval_clip(cl, int(fr), c)))
                    bpy.context.view_layer.update()
                    ins, _ = penetration(body, cloth)
                    pen = len(ins - base) / nv
                    tot.append(pen)
                    if pen > worst[0]:
                        worst = (pen, f"{name}@{int(fr)}")
            chk[f"{key}/{role}"] = dict(rest_inside_pct=round(100 * len(base) / nv, 2),
                                        mean_new_inside_pct=round(100 * sum(tot) / max(1, len(tot)), 2),
                                        worst_new_inside_pct=round(100 * worst[0], 2), worst_at=worst[1])
            log("clip check", key, role, chk[f"{key}/{role}"])
        rig_rest(arm)
    report["checks"]["outfit_penetration"] = chk

    # ---- squirrel fixes: tail vs head clearance (tune off / on) and paws-up paw height, per species
    tc = {}
    for key in SPECIES:
        rig = rigs[key]
        row = {}
        for name in ("idle", "idle2", "walk", "run", "jump", "fall", "land", "grab", "paws_up", "cheer", "dance",
                     "laugh", "charge_dash", "hit_react", "sit"):
            cl = CLIPS[name]
            on = ctx_for(key, rig, style=cl["style"])
            off = dict(on, tail_tune=None)
            row[name] = dict(tune_off=tail_head_clearance(rig, cl, off), tune_on=tail_head_clearance(rig, cl, on))
        tc[key] = row
    report["checks"]["tail_head_clearance_studs"] = tc
    report["checks"]["paws_up"] = {k: paws_up_metrics(rigs[k], ctx_for(k, rigs[k], style=False)) for k in SPECIES}
    log("paws_up", report["checks"]["paws_up"])
    log("tail clearance squirrel", {n: v["tune_on"] for n, v in tc["squirrel"].items()})

    # ---- exports
    if DO_EXPORT:
        ex = report["exports"]
        for key in SPECIES:
            arm, parts, _ = rig_parts(key)
            d = os.path.join(FBXD, key)
            named = [(o, f"{n}_Geo") for n, o in parts.items()]
            ex[f"{key}_R15"] = export_rig(os.path.join(d, f"{key}_R15.fbx"), arm, named)
            for role in ROLES:
                m, props = merged[key][role]
                extra = [(m, "Outfit_Geo")] + [(p, f"Prop_{p['piece']}_Geo") for p in props]
                ex[f"{key}_{role}_R15"] = export_rig(os.path.join(d, f"{key}_{role}_R15.fbx"), arm, named + extra)
                ex[f"{key}_{role}_skinned"] = export_rig(
                    os.path.join(d, "outfits", role, f"{key}_{role}_skinned.fbx"), arm, extra)
            ex[f"{key}_LootSack"] = export_rig(os.path.join(d, f"{key}_LootSack_skinned.fbx"), arm,
                                               [(sacks[key], "Prop_LootSack_Geo")])
            log("rig fbx done", key)
        face_arm = face_armature(base_rig.arm)
        for (name, key), act in actions.items():
            cl = CLIPS[name]
            fn = f"anim_{name}.fbx" if key is None else f"anim_{name}_{key}.fbx"
            if cl["face"] and key is None:
                arm = face_arm
            else:
                arm = rigs[key or "raccoon"].arm
            ex[fn] = round(export_anim(arm, act, cl, os.path.join(ANIMD, fn)), 3)
        bpy.data.objects.remove(face_arm)
        log("anim fbx done", len(actions))
        # round-trip check: walk + paw_swipe
        rt = {}
        for name, fr in (("walk", 9), ("paw_swipe", 6), ("ko", 30)):
            cl = CLIPS[name]
            rt[name] = fbx_roundtrip_error(os.path.join(ANIMD, f"anim_{name}.fbx"), base_rig, cl,
                                           ctx_for("raccoon", base_rig, style=False), fr)
        report["checks"]["fbx_roundtrip_max_bone_head_error_studs"] = rt
        log("roundtrip", rt)
        with open(os.path.join(ANIMD, "anim_clips.json"), "w") as fh:
            json.dump(dict(fps=FPS, clips=report["clips"], carry_arm=report["carry"],
                           channels=dict(body=BODY_KEYED, face=FACE, upper_mask=UPPER_MASK),
                           motor6d=MOTOR), fh, indent=1)

    # ---- renders
    if DO_RENDERS:
        setup_stage()
        tmpd = os.path.join(REN, "_rows")
        os.makedirs(tmpd, exist_ok=True)
        render_poses(rigs, merged, sacks, tmpd)
        for key in ([] if "--d19-sheet" in ARGV else ["raccoon"] if PREVIEW else SPECIES):
            render_strip(key, rigs, merged, sacks, tmpd)
        if "--d19-sheet" not in ARGV:
            render_skin_test(rigs, merged, tmpd)
        try:
            os.rmdir(tmpd)
        except OSError:
            pass

    for key in SPECIES:
        rig_rest(rigs[key].arm)
    with open(os.path.join(OUT, "anim_report.json"), "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    if not PREVIEW:
        for n in ("_poses", "_strip", "_skin"):
            c = bpy.data.collections.get(n)
            if c:
                for o in list(c.objects):
                    bpy.data.objects.remove(o)
                bpy.data.collections.remove(c)
        show(["rig_" + k for k in SPECIES])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "character_anim.blend"), compress=True)
    log(f"ALL DONE in {time.time() - t0:.0f}s")


POSE_SHEET = [
    # (label, clip, frame, species, role, sack, props)
    ("IDLE", "idle", 30, "raccoon", "civilian", False, False),
    ("WALK", "walk", 8, "squirrel", "civilian", False, False),
    ("RUN / SPRINT", "run", 5, "redpanda", "civilian", False, False),
    ("JUMP", "jump", 7, "hamster", "civilian", False, False),
    ("CARRY", "carry_walk", 9, "raccoon", "bandit", True, False),
    ("GRAB", "grab", 6, "hamster", "bandit", False, False),
    ("PAW SWIPE", "paw_swipe", 7, "redpanda", "bandit", False, False),
    ("CHARGE DASH", "charge_dash", 12, "squirrel", "bandit", False, False),
    ("ENERGY BOLT", "energy_bolt", 14, "raccoon", "bandit", False, False),
    ("KO (dizzy flop)", "ko_loop", 15, "hamster", "civilian", False, False),
    ('"PAWS UP!"', "paws_up", 0, "squirrel", "cashier", False, False),
    ("CHEER", "cheer", 5, "redpanda", "civilian", False, False),
    ("RIDE (saddle)", "ride_sit", 0, "raccoon", "civilian", False, False),
    ("NET SWING", "ranger_net_throw", 13, "squirrel", "ranger", False, True),
    ("WHISTLE / POINT", "ranger_whistle_point", 24, "redpanda", "ranger", False, False),
    ("BAKER KNEAD", "baker_knead", 10, "hamster", "baker", False, False),
    ("COOK FLIP", "cook_flip", 15, "raccoon", "cook", False, True),
    ("SWIM", "swim", 9, "redpanda", "civilian", False, False),
    ("CLIMB", "climb", 15, "squirrel", "civilian", False, False),
    ("DANCE", "dance", 20, "hamster", "civilian", False, False),
]


def place_char(key, rigs, merged, sacks, coll, x, rotz, clipname, frame, role="civilian", sack=False, props=False,
               style=True, z=0.0):
    cl = CLIPS[clipname]
    m, prs = merged[key][role]
    extra = [m] + (list(prs) if props else []) + ([sacks[key]] if sack else [])
    a = copy_rig(key, coll, rigs[key], (x, 0, z), rotz, extra)
    c = ctx_for(key, rigs[key], style=style and (cl["style"] or cl["ground"]))
    if not cl["style"]:
        c["style"] = {}
    rigs[key].apply(rigs[key].basis(eval_clip(cl, frame, c)), arm=a)
    return a


def render_poses(rigs, merged, sacks, tmpd):
    sheet = POSE_SHEET[:4] if PREVIEW else POSE_SHEET
    if "--paws-sheet" in ARGV:  # quick look: hold-up pose on every species + squirrel tail-heavy clips
        sheet = [('"PAWS UP!"', "paws_up", 0, k, "cashier", False, False) for k in SPECIES] + [
            ("CHEER", "cheer", 10, "squirrel", "civilian", False, False),
            ("JUMP", "jump", 3, "squirrel", "civilian", False, False),
            ("HIT REACT", "hit_react", 4, "squirrel", "civilian", False, False),
            ("LAUGH", "laugh", 7, "squirrel", "civilian", False, False)]
    per_row = 4
    if "--d19-sheet" in ARGV:  # D19 quick look: idle / walk / run / jump / climb on every species
        sheet = [(f"{lb} {k.upper()}", cn, fr, k, "civilian", False, False) for k in SPECIES
                 for (lb, cn, fr) in (("IDLE", "idle", 40), ("WALK", "walk", 8), ("RUN", "run", 5),
                                      ("JUMP", "jump", 6), ("CLIMB", "climb", 26))]
        per_row = 5
    angles = (-30, 90, 160)
    cell = 9.6
    rows = []
    for r in range(0, len(sheet), per_row):
        coll = clear_coll("_poses")
        items = sheet[r:r + per_row]
        width = cell * per_row
        for i, (label, cn, fr, key, role, sack, props) in enumerate(items):
            cx = -width / 2 + cell * (i + 0.5)
            for j, ang in enumerate(angles):
                place_char(key, rigs, merged, sacks, coll, cx + (j - 1) * 2.95, ang, cn, fr, role, sack, props)
            CC.text(coll, label, cx, 6.55, 0.42, align="CENTER")
            CC.text(coll, f"{key} / {role}  |  anim_{cn} f{fr}", cx, 6.05, 0.3, align="CENTER", bold=False,
                    col="#4A4752")
        if r == 0:
            CC.text(coll, "CRITTER ANIMATION SET: key poses (front 3/4, side, back 3/4)", -width / 2 + 0.3, 7.55, 0.5)
        bpy.context.view_layer.update()
        p = render_row("_poses", width, 8.4, 3600 if not PREVIEW else 1800, os.path.join(tmpd, f"poses_{r}.png"),
                       cz=3.6)
        rows.append(p)
    stack_rows(rows, os.path.join(REN, "anim_poses.png"))


def render_strip(key, rigs, merged, sacks, tmpd):
    rows = []
    n = 8
    sp = 3.3
    for (cn, role, sack, label) in (("walk", "civilian", False, "WALK"), ("run", "civilian", False, "RUN"),
                                    ("carry_walk", "bandit", True, "CARRY WALK (loot sack)")):
        coll = clear_coll("_strip")
        cl = CLIPS[cn]
        width = sp * n + 3.6
        for i in range(n):
            fr = int(round(i * cl["T"] / n))
            x = -width / 2 + 3.0 + sp * i
            place_char(key, rigs, merged, sacks, coll, x, 72, cn, fr, role, sack)
            CC.text(coll, f"f{fr}", x, 5.95, 0.36, align="CENTER", bold=False, col="#4A4752")
        CC.text(coll, label, -width / 2 + 0.3, 6.6, 0.4)
        CC.text(coll, f"{key}: anim_{cn}_{key}  ({cl['T']} f @30 fps, loop)", width / 2 - 0.3, 6.6, 0.24,
                align="RIGHT", bold=False, col="#4A4752")
        bpy.context.view_layer.update()
        rows.append(render_row("_strip", width, 7.3, 3000 if not PREVIEW else 1500,
                               os.path.join(tmpd, f"strip_{key}_{cn}.png"), cz=3.2))
    stack_rows(rows, os.path.join(REN, f"anim_strips_{key}.png"))


def skin_pose(kind):
    p = P()
    if kind == "arms_up":
        for sd in "LR":
            arm_(p, sd, swing=20, rais=150, elbow=20)
    elif kind == "arms_fwd":
        for sd in "LR":
            arm_(p, sd, swing=95, sweep=25, elbow=60)
    elif kind == "squat":
        addp(p, z=-0.45)
        body_(p, lt=(30, 0, 0), ut=(15, 0, 0), head=(-30, 0, 0))
        for sd in "LR":
            leg_(p, sd, swing=80, knee=125, toes=45, spread=10)
            arm_(p, sd, swing=60, elbow=40)
    elif kind == "kick":
        leg_(p, "L", swing=95, knee=10, toes=10)
        leg_(p, "R", swing=-30, knee=60)
        arm_(p, "L", swing=-60, rais=40)
        arm_(p, "R", swing=60, rais=40)
    elif kind == "twist":
        body_(p, lt=(0, 0, 20), ut=(35, 15, 40), head=(-20, 20, 45))
        arm_(p, "L", swing=-40, rais=80, elbow=90)
        arm_(p, "R", swing=80, rais=20, elbow=120)
        tail_(p, lift=40, curl=25, sway=60)
    return p


def render_skin_test(rigs, merged, tmpd):
    coll = clear_coll("_skin")
    kinds = ["arms_up", "arms_fwd", "squat", "kick", "twist"]
    keys = ["raccoon", "hamster"] if not PREVIEW else ["raccoon"]
    sp = 3.6
    width = sp * len(kinds) * len(keys) + 1.0
    i = 0
    for key in keys:
        for k in kinds:
            for role in (["civilian"] if (i % 2 == 0) else ["ranger"]):
                x = -width / 2 + 2.3 + sp * i
                m, _ = merged[key][role]
                a = copy_rig(key, coll, rigs[key], (x, 0, 0), -35, [m])
                rigs[key].apply(rigs[key].basis(skin_pose(k)), arm=a)
                CC.text(coll, f"{key}: {k.replace('_', ' ')}", x, 6.1, 0.34, align="CENTER", bold=False,
                        col="#4A4752")
            i += 1
    CC.text(coll, "SKIN TEST: smooth seam weights, extreme poses, outfits follow the body weights", -width / 2 + 0.3,
            6.75, 0.36)
    bpy.context.view_layer.update()
    p = render_row("_skin", width, 7.4, 3600 if not PREVIEW else 1800, os.path.join(tmpd, "skin.png"), cz=3.3)
    # face row: closed lids (lid UV fix), worried (brow roll 12), surprised, dizzy
    coll = clear_coll("_skin")
    exprs = [("blink (closed)", "blink"), ("worried", "worried"), ("surprised", "surprised")]
    sp2 = 2.75
    width2 = sp2 * len(SPECIES) * len(exprs) + 0.6
    i = 0
    for key in SPECIES:
        for lab, e in exprs:
            x = -width2 / 2 + 0.3 + sp2 * (i + 0.5)
            a = copy_rig(key, coll, rigs[key], (x, 0, 0), -8)
            rigs[key].apply(rigs[key].basis(face_pose(rigs[key], EXPR[e])), arm=a)
            CC.text(coll, f"{key}: {lab}", x, 5.25, 0.22, align="CENTER", bold=False, col="#4A4752")
            i += 1
    bpy.context.view_layer.update()
    p2 = render_row("_skin", width2, 3.2, 3600 if not PREVIEW else 1800, os.path.join(tmpd, "faces.png"), cz=3.85)
    stack_rows([p, p2], os.path.join(REN, "skin_test.png"))


if __name__ == "__main__":
    main()
