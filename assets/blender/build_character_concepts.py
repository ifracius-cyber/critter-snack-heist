"""Critter Snack Heist: character concept builder (Blender 5.x, bpy).

Builds SIX original critter species as R15-segmented, sculpted-look game meshes and renders
concept boards. No rig, no animation yet (poses use joint empties at R15 pivot points only).

Pipeline per species
  1. Each R15 segment (Head, UpperTorso, LowerTorso, L/R UpperArm, LowerArm, Hand,
     L/R UpperLeg, LowerLeg, Foot) + Tail is a union of primitive volumes ("clay")
     -> voxel remesh (sculpt-style merge) -> smooth -> fur-clump displace (sculpt detail)
     -> decimate to the per-segment game budget. Total <= ~14k tris (PERF: hero char 10k-20k).
  2. Markings painted procedurally into a colour attribute ("Col"); skin zones
     (nose pads, inner ears, bald tails, spines) get the skin material slot.
  3. Ambient occlusion baked (Cycles) into a second colour attribute ("AO").
  4. Materials: fur = Col x AO x strand albedo + strand normal (bump), sheen + light subsurface;
     skin = soft subsurface; glossy coat eyes with catch lights. NO hair particles.
     (Game export step, later: bake these to 512/1024 Color/Normal/Roughness PNGs.)
Outfits are modular: every piece is generated from the species' body dims and parented to an
R15 segment, so the same function dresses any species.

Outputs (default Assets/blender/out/characters/concepts/):
  concept_<species>.png  x6, lineup_species.png, roles_lineup.png,
  character_concepts.blend, character_concepts_report.json

Run (PowerShell, from assets/blender):
  $blender = "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe"
  & $blender --background --factory-startup --python build_character_concepts.py -- [--only raccoon,possum]
        [--quick] [--no-bake] [--boards sheets,lineup,roles] [--out DIR]

Orientation: character faces Blender -Y, Z up, feet at Z=0, 1 unit = 1 stud. Character LEFT = +X.
"""

import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_OUT = os.path.join(REPO, "Assets", "blender", "out", "characters", "concepts")


# ============================================================== args
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"only": None, "quick": False, "bake": True, "boards": {"sheets", "lineup", "roles"}, "out": DEFAULT_OUT}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--only":
            a["only"] = argv[i + 1].split(","); i += 1
        elif k == "--quick":
            a["quick"] = True
        elif k == "--no-bake":
            a["bake"] = False
        elif k == "--boards":
            a["boards"] = set(argv[i + 1].split(",")); i += 1
        elif k == "--out":
            a["out"] = argv[i + 1]; i += 1
        i += 1
    return a


ARGS = parse_args()


# ============================================================== colour helpers
def lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def lerp3(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# ============================================================== species definitions
# Coordinates in anchor-relative studs. Face forward is -Y. Character left is +X.
SPECIES = {
    "raccoon": dict(
        title="RACCOON", nick="the Mastermind",
        tag="Plans every heist on a napkin. Rummages anything, sneaks nothing quietly.",
        k_leg=1.0, k_body=1.0, k_head=1.0, chub=1.1, uw=1.0, head_shape=(1.1, 0.95, 0.95),
        snout=dict(len=0.42, w=0.40, h=0.30, drop=0.28), cheek=0.30, nose_r=0.13,
        ear=dict(type="pointed", size=0.52, el=52, az=40, tilt=10), teeth=False, spines=False,
        colors=dict(fur="#8D919C", belly="#E3DED6", mask="#2C2D34", dark="#3B3C44", nose="#18181D",
                    inner="#6B5A60", skin="#4E4348", iris="#6B4423", wall="#D3E6F4"),
        swatches=["fur", "belly", "mask", "dark", "inner", "iris"],
        marks=[
            dict(a="lt", c=(0, -0.55, 0.0), r=(0.52, 0.42, 0.55), col="belly"),
            dict(a="ut", c=(0, -0.45, 0.05), r=(0.40, 0.35, 0.5), col="belly"),
            dict(a="snout", c=(0, 0, 0), r=(1.25, 1.25, 1.4), col="belly", soft=0.25),
            dict(a="head", c=(0, -0.62, 0.12), r=(1.12, 0.55, 0.27), col="mask", soft=0.18, noise=0.08),
            dict(a="head", c=(0.36, -0.86, 0.46), r=(0.30, 0.3, 0.12), col="belly", soft=0.3),
            dict(a="head", c=(-0.36, -0.86, 0.46), r=(0.30, 0.3, 0.12), col="belly", soft=0.3),
            dict(a="earL", c=(0, 0, 0.12), r=(0.35, 0.35, 0.22), col="dark", soft=0.3),
            dict(a="earR", c=(0, 0, 0.12), r=(0.35, 0.35, 0.22), col="dark", soft=0.3),
            dict(parts="hands", col="dark"), dict(parts="feet", col="dark"),
            dict(parts="lowerarms", col="dark", grad=("z", 0.6)),
        ],
        tail=dict(pts=[(0, 0, 0), (0, 0.38, 0.08), (0, 0.78, 0.42), (0, 0.98, 0.92), (0, 0.92, 1.42)],
                  radii=[0.17, 0.30, 0.34, 0.32, 0.20], rings=(6, "fur", "dark"), tip="dark", voxel=0.022, tris=1200,
                  clump=0.045),
    ),
    "possum": dict(
        title="POSSUM", nick="the Drama Flopper",
        tag="Plays dead the second a Ranger looks over. Then grins and grabs the cookie.",
        k_leg=0.92, k_body=1.0, k_head=0.98, chub=1.05, uw=0.95, head_shape=(0.92, 1.0, 0.9),
        snout=dict(len=0.78, w=0.30, h=0.26, drop=0.22, taper=True), cheek=0.22, nose_r=0.14,
        ear=dict(type="round", size=0.46, el=48, az=50, tilt=-5, thin=0.28), teeth=True, spines=False,
        colors=dict(fur="#B4B1BA", belly="#F4EFE9", mask="#3A3640", dark="#2B272D", nose="#F09AAC",
                    inner="#EBA2B2", skin="#F2B6C1", iris="#2A1D17", wall="#F4DFE9"),
        swatches=["fur", "belly", "dark", "skin", "nose", "iris"],
        marks=[
            dict(a="head", c=(0, -0.78, 0.0), r=(1.25, 0.8, 1.2), col="belly", soft=0.22, noise=0.1),
            dict(a="snout", c=(0, 0, 0), r=(1.4, 1.4, 1.4), col="belly"),
            dict(a="eyeL", c=(0, 0, 0), r=(0.30, 0.3, 0.30), col="mask", soft=0.4),
            dict(a="eyeR", c=(0, 0, 0), r=(0.30, 0.3, 0.30), col="mask", soft=0.4),
            dict(a="earL", c=(0, 0, 0), r=(0.7, 0.7, 0.7), col="dark", soft=0.1),
            dict(a="earR", c=(0, 0, 0), r=(0.7, 0.7, 0.7), col="dark", soft=0.1),
            dict(a="lt", c=(0, -0.5, 0.0), r=(0.5, 0.4, 0.5), col="belly", soft=0.5),
            dict(parts="hands", col="skin", skin=True), dict(parts="feet", col="dark"),
            dict(parts="lowerarms", col="dark"), dict(parts="lowerlegs", col="dark"),
        ],
        tail=dict(pts=[(0, 0, 0), (0.05, 0.38, 0.08), (0.2, 0.72, 0.3), (0.38, 0.92, 0.7), (0.46, 0.84, 1.08),
                       (0.34, 0.66, 1.2), (0.24, 0.62, 1.0)],
                  radii=[0.16, 0.12, 0.095, 0.08, 0.065, 0.055, 0.045], base_fur=0.2, skin_col="skin",
                  voxel=0.012, tris=900, clump=0.0),
    ),
    "squirrel": dict(
        title="SQUIRREL", nick="the Hyper Hoarder",
        tag="Fastest paws in Crumbton. Stashes snacks in places even she forgets.",
        k_leg=1.05, k_body=0.92, k_head=0.98, chub=0.9, uw=0.92, head_shape=(0.98, 0.92, 1.0),
        snout=dict(len=0.34, w=0.38, h=0.30, drop=0.26), cheek=0.30, nose_r=0.11,
        ear=dict(type="tufted", size=0.58, el=62, az=34, tilt=4), teeth=True, spines=False,
        colors=dict(fur="#C9652F", belly="#F3DEC2", mask="#7A3A1C", dark="#8A4321", nose="#2E1E1A",
                    inner="#E5A487", skin="#5A3426", iris="#3B2416", tip="#EBA65E", wall="#F7E8CB"),
        swatches=["fur", "belly", "tip", "mask", "inner", "iris"],
        marks=[
            dict(a="lt", c=(0, -0.5, 0.0), r=(0.5, 0.42, 0.58), col="belly"),
            dict(a="ut", c=(0, -0.42, 0.05), r=(0.38, 0.35, 0.55), col="belly"),
            dict(a="snout", c=(0, 0, -0.05), r=(1.3, 1.3, 1.3), col="belly"),
            dict(a="eyeL", c=(0, 0, 0), r=(0.34, 0.3, 0.34), col="belly", soft=0.3),
            dict(a="eyeR", c=(0, 0, 0), r=(0.34, 0.3, 0.34), col="belly", soft=0.3),
            dict(a="earL", c=(0, 0, 0.3), r=(0.3, 0.3, 0.35), col="mask", soft=0.4),
            dict(a="earR", c=(0, 0, 0.3), r=(0.3, 0.3, 0.35), col="mask", soft=0.4),
            dict(parts="hands", col="dark"), dict(parts="feet", col="dark"),
        ],
        tail=dict(pts=[(0, 0, 0), (0.05, 0.5, 0.15), (0.15, 0.98, 0.72), (0.25, 1.1, 1.6), (0.3, 0.98, 2.55),
                       (0.3, 1.12, 3.45), (0.25, 1.55, 3.95)],
                  radii=[0.20, 0.46, 0.64, 0.72, 0.70, 0.58, 0.34], tip="tip", tip_from=0.75,
                  voxel=0.026, tris=1700, clump=0.065),
    ),
    "hedgehog": dict(
        title="HEDGEHOG", nick="the Prickly Tank",
        tag="Small, round and grumpy-cute. Curls into a spiky ball and bonks through doors.",
        k_leg=0.8, k_body=0.95, k_head=1.0, chub=1.15, uw=1.05, head_shape=(1.0, 1.0, 0.95),
        snout=dict(len=0.55, w=0.30, h=0.27, drop=0.25, taper=True), cheek=0.24, nose_r=0.12,
        ear=dict(type="round", size=0.30, el=40, az=58, tilt=0, thin=0.4), teeth=False, spines=True,
        colors=dict(fur="#A27A5A", belly="#F2DFC4", mask="#5B3F2E", dark="#6A4A36", nose="#221A19",
                    inner="#E7A99A", skin="#E7B7A5", iris="#1E140F", spine="#4E3627", spinetip="#EBDDC2",
                    wall="#DDEBD3"),
        swatches=["spine", "spinetip", "fur", "belly", "skin", "iris"],
        marks=[
            dict(a="head", c=(0, -0.72, -0.05), r=(0.98, 0.72, 0.88), col="belly", soft=0.25, noise=0.06),
            dict(a="lt", c=(0, -0.45, 0.0), r=(0.62, 0.45, 0.62), col="belly", soft=0.3),
            dict(a="ut", c=(0, -0.4, 0.0), r=(0.5, 0.4, 0.6), col="belly", soft=0.3),
            dict(parts="hands", col="skin", skin=True), dict(parts="feet", col="skin", skin=True),
        ],
        tail=dict(pts=[(0, 0, 0), (0, 0.16, -0.04)], radii=[0.10, 0.07], voxel=0.012, tris=200),
    ),
    "hamster": dict(
        title="HAMSTER", nick="the Cheek Stuffer",
        tag="Chonky optimist. Carries a whole bakery in her cheeks and still says 'one more!'",
        k_leg=0.74, k_body=1.05, k_head=1.02, chub=1.35, uw=1.1, head_shape=(1.12, 1.0, 0.97),
        snout=dict(len=0.24, w=0.40, h=0.28, drop=0.30), cheek=0.56, nose_r=0.10,
        ear=dict(type="round", size=0.34, el=56, az=48, tilt=-8, thin=0.35), teeth=True, spines=False,
        # v2 (owner 2026-12-06): honey-cream + white patch dwarf-hamster look, pink accents, away from the
        # squirrel's russet. v1 was fur #E8A05A / mask #C97C3C (see HAMSTER_V1_COLORS).
        colors=dict(fur="#E9C682", belly="#FFF8EE", mask="#D7A866", dark="#D9AE70", nose="#F48FA6",
                    inner="#F7A9BC", skin="#F7B8C6", iris="#2A1911", wall="#EFF1E2"),
        swatches=["fur", "belly", "mask", "skin", "nose", "iris"],
        marks=[
            dict(a="head", c=(0, -0.66, -0.42), r=(1.18, 0.7, 0.55), col="belly", soft=0.3, noise=0.08),
            dict(a="snout", c=(0, 0, 0), r=(1.4, 1.4, 1.4), col="belly"),
            dict(a="head", c=(0, -0.9, 0.55), r=(0.16, 0.3, 0.46), col="belly", soft=0.5),
            dict(a="head", c=(0, 0.0, 0.62), r=(0.34, 1.2, 0.3), col="mask", soft=0.6),
            dict(a="ut", c=(0, -0.3, 0.45), r=(0.62, 0.45, 0.3), col="belly", soft=0.4),
            dict(a="lt", c=(0, -0.45, -0.02), r=(0.64, 0.45, 0.55), col="belly", soft=0.3),
            dict(a="ut", c=(0, -0.38, 0.0), r=(0.55, 0.42, 0.6), col="belly", soft=0.3),
            dict(parts="hands", col="skin", skin=True), dict(parts="feet", col="skin", skin=True),
        ],
        tail=dict(pts=[(0, 0, 0), (0, 0.12, 0.02)], radii=[0.09, 0.06], voxel=0.012, tris=160),
    ),
    "redpanda": dict(
        title="RED PANDA", nick="the Show-off Acrobat",
        tag="Climbs gutters, poses on rooftops, waves at Rangers. Never drops a crumb.",
        k_leg=1.0, k_body=0.98, k_head=1.0, chub=1.0, uw=1.0, head_shape=(1.12, 0.95, 0.95),
        snout=dict(len=0.34, w=0.44, h=0.30, drop=0.30), cheek=0.34, nose_r=0.12,
        ear=dict(type="round", size=0.48, el=50, az=46, tilt=0, thin=0.3), teeth=False, spines=False,
        colors=dict(fur="#C94A1F", belly="#FFF5EA", mask="#7E2B10", dark="#3B1F16", nose="#1D1414",
                    inner="#FFF5EA", skin="#3A2A26", iris="#3A2215", wall="#F7DED2"),
        swatches=["fur", "belly", "mask", "dark", "iris"],
        marks=[
            dict(a="snout", c=(0, 0, 0), r=(1.35, 1.35, 1.4), col="belly"),
            dict(a="head", c=(0.62, -0.55, -0.18), r=(0.34, 0.45, 0.32), col="belly", soft=0.25),
            dict(a="head", c=(-0.62, -0.55, -0.18), r=(0.34, 0.45, 0.32), col="belly", soft=0.25),
            dict(a="head", c=(0.34, -0.86, 0.38), r=(0.16, 0.2, 0.11), col="belly", soft=0.25),
            dict(a="head", c=(-0.34, -0.86, 0.38), r=(0.16, 0.2, 0.11), col="belly", soft=0.25),
            dict(a="eyeL", c=(0.05, 0, -0.32), r=(0.12, 0.3, 0.3), col="mask", soft=0.4),
            dict(a="eyeR", c=(-0.05, 0, -0.32), r=(0.12, 0.3, 0.3), col="mask", soft=0.4),
            dict(a="lt", c=(0, -0.42, -0.22), r=(0.55, 0.4, 0.42), col="dark", soft=0.35),
            dict(parts="arms", col="dark"), dict(parts="legs", col="dark"),
        ],
        tail=dict(pts=[(0, 0, 0), (0.1, 0.45, 0.0), (0.35, 0.95, 0.2), (0.6, 1.25, 0.6), (0.7, 1.35, 1.1)],
                  radii=[0.20, 0.32, 0.36, 0.34, 0.24], rings=(7, "fur", "mask"), tip="mask",
                  voxel=0.022, tris=1200, clump=0.045),
    ),
}
HAMSTER_V1_COLORS = dict(fur="#E8A05A", belly="#FFF4E3", mask="#C97C3C", dark="#C98245", nose="#EE8C9B",
                         inner="#F3ABAB", skin="#F4B5B2", iris="#2A1911", wall="#FFF1CB")
FUR_STRAND_SCALE = 70.0   # build_character_final sets ~32 so strands survive a 1024 bake
ORDER = ["raccoon", "possum", "squirrel", "hedgehog", "hamster", "redpanda"]
OUTFIT_SPECIES = "raccoon"

PART_GROUPS = {
    "hands": {"LeftHand", "RightHand"}, "feet": {"LeftFoot", "RightFoot"},
    "lowerarms": {"LeftLowerArm", "RightLowerArm"}, "lowerlegs": {"LeftLowerLeg", "RightLowerLeg"},
    "arms": {"LeftUpperArm", "RightUpperArm", "LeftLowerArm", "RightLowerArm", "LeftHand", "RightHand"},
    "legs": {"LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg", "LeftFoot", "RightFoot"},
}
JOINT_PARENT = {
    "LowerTorso": None, "UpperTorso": "LowerTorso", "Head": "UpperTorso",
    "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm", "LeftHand": "LeftLowerArm",
    "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm", "RightHand": "RightLowerArm",
    "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg",
    "RightUpperLeg": "LowerTorso", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg",
    "Tail": "LowerTorso",
}
JOINT_ORDER = list(JOINT_PARENT.keys())


# ============================================================== body dimensions
def make_dims(sp):
    kl, kb, kh, ch, uw = sp["k_leg"], sp["k_body"], sp["k_head"], sp["chub"], sp["uw"]
    D = {}
    ankle_z = 0.28
    knee_z = ankle_z + 0.42 * kl
    hip_z = knee_z + 0.50 * kl
    waist_z = hip_z + 0.55 * kb
    D["LT"] = (Vector((0, 0, hip_z + 0.2 * kb)), Vector((0.74 * ch * kb, 0.62 * ch * kb, 0.58 * kb)))
    D["UT"] = (Vector((0, 0, waist_z + 0.38 * kb)), Vector((0.66 * kb * uw, 0.54 * kb * min(ch, 1.15), 0.6 * kb)))
    neck_z = waist_z + 0.98 * kb
    hs = sp["head_shape"]
    D["H"] = (Vector((0, 0, neck_z + 0.82 * kh)), Vector((1.05 * kh * hs[0], 0.95 * kh * hs[1], 0.98 * kh * hs[2])))
    J = {"LowerTorso": Vector((0, 0, hip_z)), "UpperTorso": Vector((0, 0, waist_z)), "Head": Vector((0, 0, neck_z))}
    sx = 0.6 * kb * uw
    sz = waist_z + 0.72 * kb
    hx = 0.36 * ch * kb
    for side, s in (("Left", 1), ("Right", -1)):
        S = Vector((s * sx, 0.02, sz))
        E = S + Vector((s * 0.2, 0.02, -0.46))
        W = E + Vector((s * 0.07, -0.07, -0.42))
        J[side + "UpperArm"], J[side + "LowerArm"], J[side + "Hand"] = S, E, W
        H = Vector((s * hx, 0, hip_z))
        K = Vector((s * (hx + 0.03), -0.02, knee_z))
        A = Vector((s * (hx + 0.04), 0.0, ankle_z))
        J[side + "UpperLeg"], J[side + "LowerLeg"], J[side + "Foot"] = H, K, A
    ltc, ltr = D["LT"]
    J["Tail"] = Vector((0, ltc.y + ltr.y * 0.82, hip_z + 0.05))
    D["J"] = J
    D["waist_z"], D["neck_z"], D["hip_z"], D["knee_z"], D["ankle_z"] = waist_z, neck_z, hip_z, knee_z, ankle_z
    return D


def ell_surface_y(c, r, x, z, front=True, push=0.0):
    """y on ellipsoid (c, r) at (x, z), front (-Y) or back; push > 0 moves off the surface."""
    q = 1.0 - ((x - c.x) / r.x) ** 2 - ((z - c.z) / r.z) ** 2
    q = math.sqrt(max(q, 0.0))
    return c.y - (r.y * q + push) if front else c.y + (r.y * q + push)


def ell_point(c, r, az, el, push=0.0):
    """Surface point by azimuth (0 = front -Y, + toward +X) and elevation (deg)."""
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    p = Vector((c.x + r.x * d.x, c.y + r.y * d.y, c.z + r.z * d.z))
    n = Vector((d.x / r.x, d.y / r.y, d.z / r.z)).normalized()
    return p + n * push, n


# ============================================================== geometry primitives
def add_ell(bm, c, r, M=None, seg=24, rings=14):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    for v in ret["verts"]:
        p = Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
        if M is not None:
            p = M @ p
        v.co = p + Vector(c)
    return ret["verts"]


def add_sweep(bm, pts, radii, sides=12, cap=True):
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tans = []
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        tans.append(t.normalized())
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = (ref - tans[0] * ref.dot(tans[0])).normalized()
    rings = []
    for i in range(n):
        t = tans[i]
        nrm = (nrm - t * nrm.dot(t)).normalized()
        b = t.cross(nrm)
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ring.append(bm.verts.new(pts[i] + (nrm * math.cos(a) + b * math.sin(a)) * radii[i]))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return rings


def add_capsule(bm, a, b, ra, rb, steps=6):
    a, b = Vector(a), Vector(b)
    pts = [a.lerp(b, i / steps) for i in range(steps + 1)]
    rad = [ra + (rb - ra) * i / steps for i in range(steps + 1)]
    add_sweep(bm, pts, rad, sides=14)
    add_ell(bm, a, (ra, ra, ra), seg=14, rings=8)
    add_ell(bm, b, (rb, rb, rb), seg=14, rings=8)


def add_cyl(bm, c, r1, r2, depth, M=None, seg=32):
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=depth)
    for v in ret["verts"]:
        p = v.co.copy()
        if M is not None:
            p = M @ p
        v.co = p + Vector(c)
    return ret["verts"]


def frame(z_axis, y_hint=Vector((0, -1, 0))):
    z = Vector(z_axis).normalized()
    x = y_hint.cross(z)
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


# ============================================================== mesh processing
TMP = None
CLUMP_TEX = None


def _tmp_coll():
    global TMP, CLUMP_TEX
    if TMP is None:
        TMP = bpy.data.collections.new("_tmp")
        bpy.context.scene.collection.children.link(TMP)
        CLUMP_TEX = bpy.data.textures.new("fur_clumps", "CLOUDS")
        CLUMP_TEX.noise_scale = 0.07
        CLUMP_TEX.noise_depth = 2
    return TMP


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def _eval(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return bpy.data.meshes.new_from_object(ob.evaluated_get(dg))


def sculpt_mesh(name, bm, voxel, target, clump=0.018, smooth=(0.55, 5)):
    """Clay primitives -> voxel remesh -> smooth -> fur-clump displace -> decimate to target."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    src = bpy.data.meshes.new(name + "_src")
    bm.to_mesh(src)
    bm.free()
    ob = bpy.data.objects.new(name + "_tmp", src)
    _tmp_coll().objects.link(ob)
    m = ob.modifiers.new("remesh", "REMESH")
    m.mode = "VOXEL"
    m.voxel_size = voxel
    m.adaptivity = 0.0
    s = ob.modifiers.new("smooth", "SMOOTH")
    s.factor, s.iterations = smooth
    if clump > 0:
        d = ob.modifiers.new("clump", "DISPLACE")
        d.texture = CLUMP_TEX
        d.texture_coords = "GLOBAL"
        d.strength = clump
        d.mid_level = 0.5
    hi = _eval(ob)
    ob.modifiers.clear()
    ob.data = hi
    bpy.data.meshes.remove(src)
    n = tri_count(hi)
    if n > target:
        dm = ob.modifiers.new("dec", "DECIMATE")
        dm.ratio = target / float(n)
        dm.use_collapse_triangulate = True
    tri = ob.modifiers.new("tri", "TRIANGULATE")
    lo = _eval(ob)
    lo.name = name
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(hi)
    lo.shade_smooth()
    return lo


def rigid_mesh(name, bm, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    return me


def cut(me, co, no):
    """Remove geometry on the +no side of the plane."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(co),
                           plane_no=Vector(no).normalized(), clear_outer=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()


def init_attrs(me, col=(1, 1, 1)):
    if "Col" not in me.color_attributes:
        me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
    if "AO" not in me.color_attributes:
        me.color_attributes.new(name="AO", type="BYTE_COLOR", domain="POINT")
    n = len(me.vertices)
    me.color_attributes["Col"].data.foreach_set("color", [c for _ in range(n) for c in (*col, 1.0)])
    me.color_attributes["AO"].data.foreach_set("color", [1.0] * (4 * n))
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")


def set_cols(me, cols):
    me.color_attributes["Col"].data.foreach_set("color", [c for col in cols for c in (*col, 1.0)])


# ============================================================== materials
MATS = {}


def _principled(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    return nt, bsdf


def _inp(bsdf, *names):
    for n in names:
        if n in bsdf.inputs:
            return bsdf.inputs[n]
    return None


def _set(bsdf, name, val):
    i = _inp(bsdf, name)
    if i is not None:
        i.default_value = val


def _attr(nt, name):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "GEOMETRY"
    a.attribute_name = name
    return a


def _math(nt, op, a, b=None, v=None):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            m.inputs[i].default_value = x
        else:
            nt.links.new(x, m.inputs[i])
    return m.outputs[0]


def _mix_rgb(nt, mode, a, b, fac=1.0):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = mode
    m.inputs["Factor"].default_value = fac
    for sock, x in ((m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(x, tuple):
            sock.default_value = (*x[:3], 1.0)
        else:
            nt.links.new(x, sock)
    return m.outputs[2]


def _noise(nt, scale_vec, scale, detail=3.0, rough=0.55, coord="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale_vec
    nt.links.new(tc.outputs[coord], mp.inputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = rough
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    return nz.outputs["Fac"]


def _bump(nt, h, strength, dist):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    nt.links.new(h, b.inputs["Height"])
    return b.outputs["Normal"]


def _ao_base(nt, ao_pow=1.15):
    col = _attr(nt, "Col").outputs["Color"]
    ao = _attr(nt, "AO").outputs["Fac"]
    aop = _math(nt, "POWER", ao, ao_pow)
    return _mix_rgb(nt, "MULTIPLY", col, _combine_gray(nt, aop)), aop


def _combine_gray(nt, f):
    c = nt.nodes.new("ShaderNodeCombineColor")
    for i in range(3):
        nt.links.new(f, c.inputs[i])
    return c.outputs[0]


def mat_fur():
    if "fur" in MATS:
        return MATS["fur"]
    mat = bpy.data.materials.new("CSH_Fur")
    nt, b = _principled(mat)
    base, ao = _ao_base(nt)
    strands = _noise(nt, (1.0, 1.0, 0.16), FUR_STRAND_SCALE, detail=4, rough=0.6)            # long fur strands
    clumps = _noise(nt, (1.0, 1.0, 0.5), 9.0, detail=2, rough=0.5)               # clump variation
    sv = _math(nt, "MULTIPLY_ADD", strands, 0.32, 0.76)
    cv = _math(nt, "MULTIPLY_ADD", clumps, 0.22, 0.89)
    var = _math(nt, "MULTIPLY", sv, cv)
    col = _mix_rgb(nt, "MULTIPLY", base, _combine_gray(nt, var))
    nt.links.new(col, b.inputs["Base Color"])
    h = _math(nt, "ADD", _math(nt, "MULTIPLY", strands, 0.8), _math(nt, "MULTIPLY", clumps, 0.6))
    nt.links.new(_bump(nt, h, 0.42, 0.03), b.inputs["Normal"])
    _set(b, "Roughness", 0.74)
    _set(b, "Sheen Weight", 0.55)
    _set(b, "Sheen Roughness", 0.45)
    _set(b, "Subsurface Weight", 0.06)
    _set(b, "Subsurface Scale", 0.04)
    _set(b, "Specular IOR Level", 0.35)
    MATS["fur"] = mat
    return mat


def mat_skin():
    if "skin" in MATS:
        return MATS["skin"]
    mat = bpy.data.materials.new("CSH_Skin")
    nt, b = _principled(mat)
    base, ao = _ao_base(nt, 1.0)
    nt.links.new(base, b.inputs["Base Color"])
    fine = _noise(nt, (1, 1, 1), 140.0, detail=2)
    nt.links.new(_bump(nt, fine, 0.12, 0.01), b.inputs["Normal"])
    _set(b, "Roughness", 0.36)
    _set(b, "Subsurface Weight", 0.35)
    _set(b, "Subsurface Radius", (1.0, 0.35, 0.22))
    _set(b, "Subsurface Scale", 0.06)
    _set(b, "Coat Weight", 0.15)
    MATS["skin"] = mat
    return mat


def mat_simple(key, hexcol, rough=0.5, metal=0.0, coat=0.0, emit=0.0, sss=0.0, ao=True, bump=0.0):
    if key in MATS:
        return MATS[key]
    mat = bpy.data.materials.new("CSH_" + key)
    nt, b = _principled(mat)
    c = lin(hexcol)
    if ao:
        aoat = _attr(nt, "AO").outputs["Fac"]
        nt.links.new(_mix_rgb(nt, "MULTIPLY", c, _combine_gray(nt, aoat)), b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*c, 1.0)
    _set(b, "Roughness", rough)
    _set(b, "Metallic", metal)
    _set(b, "Coat Weight", coat)
    _set(b, "Coat Roughness", 0.05)
    _set(b, "Subsurface Weight", sss)
    if emit:
        _set(b, "Emission Color", (*c, 1.0))
        _set(b, "Emission Strength", emit)
    if bump:
        nz = _noise(nt, (1, 1, 1), 60.0, detail=4)
        nt.links.new(_bump(nt, nz, bump, 0.02), b.inputs["Normal"])
    MATS[key] = mat
    return mat


def mat_eye(iris_hex):
    key = "eye_" + iris_hex
    if key in MATS:
        return MATS[key]
    mat = bpy.data.materials.new("CSH_Eye_" + iris_hex.strip("#"))
    nt, b = _principled(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    t = _math(nt, "MULTIPLY_ADD", sep.outputs["Y"], -0.5, 0.5)        # 1 at front pole (-Y)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    iris = lin(iris_hex)
    stops = [(0.0, (0.86, 0.85, 0.84)), (0.80, (0.94, 0.93, 0.92)), (0.815, (0.03, 0.02, 0.02)),
             (0.83, tuple(x * 0.6 for x in iris)), (0.9, iris), (0.925, (0.01, 0.008, 0.008)),
             (1.0, (0.0, 0.0, 0.0))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*col, 1)
    nt.links.new(t, ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    _set(b, "Roughness", 0.18)
    _set(b, "Coat Weight", 1.0)
    _set(b, "Coat Roughness", 0.02)
    _set(b, "Subsurface Weight", 0.1)
    MATS[key] = mat
    return mat


def mat_fabric(key, hexcol, pattern=None, hex2=None, scale=6.0, rough=0.85, sheen=0.4, weave=0.25):
    """Cloth: AO x pattern (stripes / gingham / candy) + weave normal + sheen."""
    if key in MATS:
        return MATS[key]
    mat = bpy.data.materials.new("CSH_Fab_" + key)
    nt, b = _principled(mat)
    c1 = lin(hexcol)
    col = None
    if pattern:
        c2 = lin(hex2 or "#FFFFFF")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])

        def bands(axis):
            s = _math(nt, "SINE", _math(nt, "MULTIPLY", sep.outputs[axis], scale * math.pi))
            return _math(nt, "GREATER_THAN", s, 0.0)
        if pattern == "stripes":
            f = bands("Z")
        elif pattern == "vstripes":
            f = bands("X")
        else:  # gingham
            f = _math(nt, "MULTIPLY", _math(nt, "ADD", bands("X"), bands("Z")), 0.5)
        m = nt.nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        nt.links.new(f, m.inputs["Factor"])
        m.inputs[6].default_value = (*c1, 1)
        m.inputs[7].default_value = (*c2, 1)
        col = m.outputs[2]
    else:
        col = c1
    ao = _attr(nt, "AO").outputs["Fac"]
    base = _mix_rgb(nt, "MULTIPLY", col, _combine_gray(nt, _math(nt, "POWER", ao, 1.2)))
    var = _noise(nt, (1, 1, 1), 5.0, detail=3)
    base = _mix_rgb(nt, "MULTIPLY", base, _combine_gray(nt, _math(nt, "MULTIPLY_ADD", var, 0.18, 0.91)))
    nt.links.new(base, b.inputs["Base Color"])
    # weave: two crossed fine sine waves
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    wx = _math(nt, "SINE", _math(nt, "MULTIPLY", _math(nt, "ADD", sep.outputs["X"], sep.outputs["Y"]), 260.0))
    wz = _math(nt, "SINE", _math(nt, "MULTIPLY", sep.outputs["Z"], 260.0))
    h = _math(nt, "ADD", wx, wz)
    nt.links.new(_bump(nt, h, weave, 0.004), b.inputs["Normal"])
    _set(b, "Roughness", rough)
    _set(b, "Sheen Weight", sheen)
    _set(b, "Specular IOR Level", 0.3)
    MATS[key] = mat
    return mat


def mat_text(hexcol="#2B2A33"):
    return mat_simple("text_" + hexcol, hexcol, rough=0.9, ao=False)


# ============================================================== painting
def anchors_for(D, extra):
    A = {"head": D["H"][0], "lt": D["LT"][0], "ut": D["UT"][0], "world": Vector((0, 0, 0))}
    A.update(extra)
    return A


def paint(me, part, base_hex, sp, anchors):
    C = sp["colors"]
    base = lin(C[base_hex] if base_hex in C else base_hex)
    cols, skin = [], []
    for v in me.vertices:
        p = v.co
        col, sk = base, 0.0
        for m in sp["marks"]:
            parts = m.get("parts")
            if parts:
                group = PART_GROUPS.get(parts, {parts})
                if part not in group:
                    continue
                t = 1.0
                if "grad" in m:
                    ax, span = m["grad"]
                    jz = anchors["J"][part].z
                    t = max(0.0, min(1.0, (jz - p.z) / span + 0.2))
            else:
                if part not in ("Head", "UpperTorso", "LowerTorso") or m["a"] not in anchors:
                    continue
                if m["a"] in ("lt", "ut") and part == "Head":
                    continue
                k = anchors.get("_scale_" + m["a"], Vector((1, 1, 1)))   # snout marks are relative to snout size
                c = anchors[m["a"]] + Vector((m["c"][0] * k.x, m["c"][1] * k.y, m["c"][2] * k.z))
                r = (m["r"][0] * k.x, m["r"][1] * k.y, m["r"][2] * k.z)
                d = Vector(((p.x - c.x) / r[0], (p.y - c.y) / r[1], (p.z - c.z) / r[2])).length
                d += noise.noise(p * 6.0) * m.get("noise", 0.05)
                soft = m.get("soft", 0.2)
                t = max(0.0, min(1.0, (1.0 + soft - d) / soft))
                if "shell" in m:  # ring only (ear rims): fade inside radius
                    t *= max(0.0, min(1.0, (d - m["shell"]) / 0.12))
            if t <= 0:
                continue
            col = lerp3(col, lin(C[m["col"]]), t)
            if m.get("skin"):
                sk = max(sk, t)
        cols.append(col)
        skin.append(sk)
    init_attrs(me)
    set_cols(me, cols)
    for poly in me.polygons:
        s = sum(skin[i] for i in poly.vertices) / len(poly.vertices)
        poly.material_index = 1 if s > 0.5 else 0


def paint_tail(me, pts, sp, td, root):
    C = sp["colors"]
    dense, tv = [], []
    P = [root + Vector(p) for p in pts]
    L = [0.0]
    for i in range(1, len(P)):
        L.append(L[-1] + (P[i] - P[i - 1]).length)
    for i in range(len(P) - 1):
        for k in range(10):
            f = k / 10.0
            dense.append(P[i].lerp(P[i + 1], f))
            tv.append((L[i] + (L[i + 1] - L[i]) * f) / L[-1])
    dense.append(P[-1]); tv.append(1.0)
    kd = KDTree(len(dense))
    for i, p in enumerate(dense):
        kd.insert(p, i)
    kd.balance()
    cols, skin = [], []
    for v in me.vertices:
        _, idx, _ = kd.find(v.co)
        t = tv[idx]
        col, sk = lin(C["fur"]), 0.0
        if "rings" in td:
            n, ca, cb = td["rings"]
            band = (math.sin(t * n * 2 * math.pi + noise.noise(v.co * 3) * 0.6) + 1) * 0.5
            band = max(0.0, min(1.0, (band - 0.35) / 0.3))
            col = lerp3(lin(C[ca]), lin(C[cb]), band)
        if "tip" in td:
            t0 = td.get("tip_from", 0.86)
            col = lerp3(col, lin(C[td["tip"]]), max(0.0, min(1.0, (t - t0) / 0.1)))
        if "skin_col" in td:
            f = max(0.0, min(1.0, (t - td["base_fur"]) / 0.06))
            col = lerp3(col, lin(C[td["skin_col"]]), f)
            sk = f
        cols.append(col)
        skin.append(sk)
    init_attrs(me)
    set_cols(me, cols)
    for poly in me.polygons:
        s = sum(skin[i] for i in poly.vertices) / len(poly.vertices)
        poly.material_index = 1 if s > 0.5 else 0


# ============================================================== species build
class Build:
    """Rest-pose meshes for one species: list of records (mesh, joint, loc, rot, scale, tag)."""

    def __init__(self, key, sp, D):
        self.key, self.sp, self.D = key, sp, D
        self.recs = []
        self.tris = {}

    def add(self, me, joint, tag="", loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), mats=None):
        if mats:
            for m in mats:
                me.materials.append(m)
        me.use_fake_user = True
        self.recs.append(dict(mesh=me, joint=joint, tag=tag, loc=Vector(loc), rot=rot, scale=Vector(scale)))
        self.tris[me.name] = tri_count(me)


def build_species(key):
    sp = SPECIES[key]
    D = make_dims(sp)
    B = Build(key, sp, D)
    J = D["J"]
    Hc, Hr = D["H"]
    C = sp["colors"]
    fur, skin = mat_fur(), mat_skin()
    FS = [fur, skin]
    pre = key[:3] + "_"
    vox = 0.02 if not ARGS["quick"] else 0.03

    # ---- head: cranium + snout + cheeks + ears + brow ridge, one sculpted piece
    sn = sp["snout"]
    sc = Vector((0, Hc.y - Hr.y * 0.84 - sn["len"] * 0.42, Hc.z - sn["drop"] * Hr.z))
    srad = Vector((sn["w"], sn["len"] * 0.62 + 0.15, sn["h"]))
    bm = bmesh.new()
    add_ell(bm, Hc, Hr, seg=32, rings=20)
    add_ell(bm, Hc + Vector((0, 0.05, -0.32 * Hr.z)), Hr * 0.86)                       # jaw / neck mass
    add_ell(bm, sc, srad)
    if sn.get("taper"):
        tip = sc + Vector((0, -srad.y * 0.95, 0.02))
        add_ell(bm, tip, (sn["w"] * 0.55, 0.28, sn["h"] * 0.62))
        nose_p = tip + Vector((0, -0.26, 0.04))
    else:
        nose_p = sc + Vector((0, -srad.y * 0.92, srad.z * 0.42))
    cr = sp["cheek"]
    for s in (1, -1):
        add_ell(bm, Hc + Vector((s * Hr.x * 0.52, -Hr.y * 0.52, -Hr.z * 0.36)), (cr * 1.05, cr * 0.9, cr * 0.85))
    # ears
    ear = sp["ear"]
    extra = {"J": J, "snout": sc, "_scale_snout": srad}
    inner_meshes = []
    for side, s in (("L", 1), ("R", -1)):
        root, n = ell_point(Hc, Hr, s * ear["az"], ear["el"], push=-0.04)
        up = (n + Vector((0, 0.1, 0.55))).normalized()
        up = (Matrix.Rotation(math.radians(-s * ear["tilt"]), 3, "Y") @ up).normalized()
        M = frame(up, Vector((0, -1, 0)))           # z = ear up, y ~ face forward
        sz = ear["size"] * 1.75
        thin = ear.get("thin", 0.34)
        if ear["type"] in ("pointed", "tufted"):
            prof = [(0.0, 0.42), (0.28, 0.36), (0.55, 0.24), (0.78, 0.12), (0.92, 0.05)]
            if ear["type"] == "tufted":
                prof = [(0.0, 0.36), (0.3, 0.30), (0.6, 0.18), (0.85, 0.08)]
        else:
            prof = [(0.05, 0.42), (0.3, 0.55), (0.52, 0.50), (0.68, 0.32)]
        for h, rr in prof:
            add_ell(bm, root + M @ Vector((0, 0, h * sz)), (rr * sz, rr * sz * thin, rr * sz), M=M, seg=18, rings=10)
        if ear["type"] == "tufted":
            for k, (dx, dz) in enumerate(((0, 1.05), (0.07, 0.98), (-0.07, 0.98), (0.0, 1.2))):
                add_ell(bm, root + M @ Vector((dx * sz, 0, dz * sz)), (0.06 * sz * 2, 0.05, 0.18 * sz * 2), M=M,
                        seg=10, rings=6)
        mid = root + M @ Vector((0, 0, prof[len(prof) // 2][0] * sz))
        extra["ear" + side] = mid
        # inner ear (skin), separate crisp piece
        ib = bmesh.new()
        ih = prof[1][0] * sz + 0.06
        irad = prof[1][1] * sz * (0.62 if ear["type"] in ("pointed", "tufted") else 0.7)
        add_ell(ib, root + M @ Vector((0, prof[1][1] * sz * thin * 0.74, ih + 0.02)),
                (irad * 0.8, 0.05, irad * (1.25 if ear["type"] in ("pointed", "tufted") else 0.95)), M=M, seg=14, rings=8)
        ime = rigid_mesh(pre + "InnerEar" + side, ib)
        init_attrs(ime, lin(C["inner"]))
        inner_meshes.append(ime)
    # eyes (positions needed for paint anchors)
    er = 0.25 * (Hr.x / 1.1) ** 0.5
    eyes = []
    for side, s in (("L", 1), ("R", -1)):
        ex, ez = s * Hr.x * 0.40, Hc.z + Hr.z * 0.14
        ey = ell_surface_y(Hc, Hr, ex, ez) + er * 0.42
        eyes.append((side, s, Vector((ex, ey, ez))))
        extra["eye" + side] = Vector((ex, ey, ez))
    head_me = sculpt_mesh(pre + "Head", bm, vox, 3400, clump=0.016)
    A = anchors_for(D, extra)
    paint(head_me, "Head", "fur", sp, A)
    B.add(head_me, "Head", mats=FS)
    for ime in inner_meshes:
        ime.materials.append(skin)
        for p in ime.polygons:
            p.material_index = 0
        B.add(ime, "Head", tag="inner")

    # eyes + catch lights
    for side, s, ep in eyes:
        eb = bmesh.new()
        add_ell(eb, (0, 0, 0), (1, 1, 1), seg=22, rings=14)
        eme = rigid_mesh(pre + "Eye" + side, eb)
        init_attrs(eme)
        eme.materials.append(mat_eye(C["iris"]))
        B.add(eme, "Head", tag="eye" + side, loc=ep, rot=(math.radians(8), 0, math.radians(s * 12)),
              scale=(er, er * 0.82, er * 1.06))
        cb = bmesh.new()
        add_ell(cb, (0, 0, 0), (1, 1, 1), seg=10, rings=6)
        cme = rigid_mesh(pre + "Glint" + side, cb)
        init_attrs(cme)
        cme.materials.append(mat_simple("glint", "#FFFFFF", emit=7.0, ao=False))
        gp = ep + Vector((s * er * 0.1 - er * 0.28, -er * 0.86, er * 0.38))
        B.add(cme, "Head", tag="glint", loc=gp, scale=(er * 0.17, er * 0.08, er * 0.2))
    # brows (fur-coloured darker), mouth, nose, teeth
    for side, s, ep in eyes:
        pts = []
        for k in range(6):
            f = k / 5.0
            x = ep.x + s * (-0.18 + 0.42 * f) * er * 2.2 * 0.5
            z = ep.z + er * 1.25 + 0.08 * math.sin(f * math.pi)
            pts.append(Vector((x, ell_surface_y(Hc, Hr, x, z, push=0.025), z)))
        bb = bmesh.new()
        c0 = sum(pts, Vector()) / len(pts)
        add_sweep(bb, [p - c0 for p in pts], [0.035, 0.05, 0.055, 0.055, 0.045, 0.03], sides=8)
        bme = rigid_mesh(pre + "Brow" + side, bb)
        init_attrs(bme, lerp3(lin(C["mask"]), (0, 0, 0), 0.35))
        bme.materials.append(fur)
        B.add(bme, "Head", tag="brow" + side, loc=c0)
    # nose
    nb = bmesh.new()
    nr = sp["nose_r"]
    add_ell(nb, nose_p, (nr * 1.25, nr * 0.85, nr * 0.85), seg=18, rings=10)
    nme = rigid_mesh(pre + "Nose", nb)
    init_attrs(nme)
    nme.materials.append(mat_simple("nose_" + key, C["nose"], rough=0.22, coat=0.7, sss=0.2))
    B.add(nme, "Head", tag="nose")
    # mouth: smile on the muzzle surface
    mc = (nose_p + Vector((0, 0.06, -nr * 0.9))) if sn.get("taper") else sc + Vector((0, 0, -srad.z * 0.3))
    mrx = sn["w"] * 0.62
    pts = []
    for k in range(9):
        f = (k / 8.0) * 2 - 1
        x = f * mrx
        z = mc.z + 0.07 * f * f - 0.02
        ry = srad.y if not sn.get("taper") else srad.y * 1.0
        y = ell_surface_y(sc if not sn.get("taper") else Vector((0, nose_p.y + 0.3, sc.z)),
                          Vector((srad.x, ry, srad.z)) if not sn.get("taper") else Vector((sn["w"] * 0.62, 0.34, sn["h"] * 0.8)),
                          x, z, push=0.0)
        pts.append(Vector((x, y, z)))
    mb = bmesh.new()
    add_sweep(mb, pts, [0.018, 0.026, 0.03, 0.032, 0.032, 0.032, 0.03, 0.026, 0.018], sides=6)
    mme = rigid_mesh(pre + "Mouth", mb)
    init_attrs(mme)
    mme.materials.append(mat_simple("mouth", "#2A0E10", rough=0.5))
    B.add(mme, "Head", tag="mouth")
    if sp["teeth"]:
        tb = bmesh.new()
        lowest = pts[4]
        for s in (1, -1):
            bmesh.ops.create_cube(tb, size=1.0, matrix=Matrix.Translation(lowest + Vector((s * 0.045, 0.0, -0.06)))
                                  @ Matrix.Diagonal((0.075, 0.04, 0.1, 1)))
        tme = rigid_mesh(pre + "Teeth", tb, smooth=False)
        init_attrs(tme)
        tme.materials.append(mat_simple("teeth", "#FFF8EC", rough=0.3, coat=0.3))
        B.add(tme, "Head", tag="teeth")

    # ---- torso
    ltc, ltr = D["LT"]
    utc, utr = D["UT"]
    bm = bmesh.new()
    add_ell(bm, ltc, ltr, seg=28, rings=16)
    bridge = (Vector((0, 0, D["waist_z"] + 0.06)), Vector(((ltr.x + utr.x) * 0.5, (ltr.y + utr.y) * 0.5, 0.55)))
    add_ell(bm, *bridge)
    for s in (1, -1):
        add_ell(bm, J[("Left" if s > 0 else "Right") + "UpperLeg"] + Vector((0, 0, 0.05)), (0.3, 0.3, 0.3))
    me = sculpt_mesh(pre + "LowerTorso", bm, vox, 1000, smooth=(0.7, 12))
    paint(me, "LowerTorso", "fur", sp, A)
    B.add(me, "LowerTorso", mats=FS)
    bm = bmesh.new()
    add_ell(bm, utc, utr, seg=28, rings=16)
    add_ell(bm, *bridge)
    for s in (1, -1):
        add_ell(bm, J[("Left" if s > 0 else "Right") + "UpperArm"], (0.25, 0.25, 0.25))
    add_ell(bm, Vector((0, 0, D["neck_z"])), (0.36, 0.34, 0.3))
    me = sculpt_mesh(pre + "UpperTorso", bm, vox, 1200, smooth=(0.7, 12))
    paint(me, "UpperTorso", "fur", sp, A)
    B.add(me, "UpperTorso", mats=FS)

    # ---- limbs
    lv = vox * 0.75
    for side, s in (("Left", 1), ("Right", -1)):
        S, E, W = J[side + "UpperArm"], J[side + "LowerArm"], J[side + "Hand"]
        bm = bmesh.new(); add_capsule(bm, S, E, 0.2, 0.17)
        me = sculpt_mesh(pre + side + "UpperArm", bm, lv, 260, clump=0.012)
        paint(me, side + "UpperArm", "fur", sp, A); B.add(me, side + "UpperArm", mats=FS)
        bm = bmesh.new(); add_capsule(bm, E, W, 0.17, 0.15)
        me = sculpt_mesh(pre + side + "LowerArm", bm, lv, 240, clump=0.012)
        paint(me, side + "LowerArm", "fur", sp, A); B.add(me, side + "LowerArm", mats=FS)
        bm = bmesh.new()
        hc = W + Vector((s * 0.03, -0.04, -0.15))
        add_ell(bm, hc, (0.2, 0.19, 0.21))
        for k, dx in enumerate((-0.09, 0.0, 0.09)):
            add_ell(bm, hc + Vector((s * dx * 0.8, -0.1, -0.15 + abs(dx) * 0.25)), (0.075, 0.075, 0.09), seg=12, rings=8)
        add_ell(bm, hc + Vector((-s * 0.14, -0.09, -0.02)), (0.07, 0.07, 0.08), seg=12, rings=8)
        me = sculpt_mesh(pre + side + "Hand", bm, vox * 0.55, 340, clump=0.008)
        paint(me, side + "Hand", "fur", sp, A); B.add(me, side + "Hand", mats=FS)
        H, K, Ak = J[side + "UpperLeg"], J[side + "LowerLeg"], J[side + "Foot"]
        bm = bmesh.new(); add_capsule(bm, H, K, 0.27, 0.21)
        me = sculpt_mesh(pre + side + "UpperLeg", bm, lv, 280, clump=0.012)
        paint(me, side + "UpperLeg", "fur", sp, A); B.add(me, side + "UpperLeg", mats=FS)
        bm = bmesh.new(); add_capsule(bm, K, Ak, 0.21, 0.17)
        me = sculpt_mesh(pre + side + "LowerLeg", bm, lv, 240, clump=0.012)
        paint(me, side + "LowerLeg", "fur", sp, A); B.add(me, side + "LowerLeg", mats=FS)
        bm = bmesh.new()
        fc = Vector((s * (abs(Ak.x) + 0.02), -0.17, 0.15))
        add_ell(bm, fc, (0.25, 0.38, 0.16))
        add_ell(bm, Ak + Vector((0, 0.02, 0)), (0.18, 0.18, 0.16))
        for dx in (-0.12, 0.0, 0.12):
            add_ell(bm, fc + Vector((dx, -0.32, -0.02)), (0.085, 0.1, 0.09), seg=12, rings=8)
        me = sculpt_mesh(pre + side + "Foot", bm, vox * 0.6, 360, clump=0.008)
        paint(me, side + "Foot", "fur", sp, A); B.add(me, side + "Foot", mats=FS)

    # ---- tail
    td = sp["tail"]
    root = J["Tail"]
    P = [root + Vector(p) for p in td["pts"]]
    bm = bmesh.new()
    dense, drad = [], []
    for i in range(len(P) - 1):
        for k in range(4):
            f = k / 4.0
            dense.append(P[i].lerp(P[i + 1], f))
            drad.append(td["radii"][i] + (td["radii"][i + 1] - td["radii"][i]) * f)
    dense.append(P[-1]); drad.append(td["radii"][-1])
    add_sweep(bm, dense, drad, sides=16)
    add_ell(bm, P[-1], (td["radii"][-1],) * 3, seg=14, rings=8)
    add_ell(bm, P[0], (td["radii"][0],) * 3, seg=14, rings=8)
    me = sculpt_mesh(pre + "Tail", bm, td.get("voxel", 0.02) * (1.4 if ARGS["quick"] else 1.0), td["tris"],
                     clump=td.get("clump", 0.03))
    paint_tail(me, td["pts"], sp, td, root)
    B.add(me, "Tail", mats=FS)

    # ---- hedgehog spines (instanced cones, coloured base->tip)
    if sp["spines"]:
        rnd = random.Random(7)
        for seg_name, (ec, erad), zone in (("Head", D["H"], "head"), ("UpperTorso", D["UT"], "ut"),
                                           ("LowerTorso", D["LT"], "lt")):
            sb = bmesh.new()
            cols = []
            N = {"head": 300, "ut": 200, "lt": 180}[zone]
            gold = math.pi * (3 - math.sqrt(5))
            for i in range(N):
                zz = 1 - 2 * (i + 0.5) / N
                rr = math.sqrt(1 - zz * zz)
                th = gold * i
                u = Vector((math.cos(th) * rr, math.sin(th) * rr, zz))
                if zone == "head":
                    ok = (u.y > -0.05 or (u.z > 0.62 and u.y > -0.45)) and u.z > -0.35
                    if abs(u.x) > 0.55 and u.z < 0.3 and u.y < 0.35:
                        ok = False
                else:
                    ok = u.y > 0.15 and (u.z > -0.25 if zone == "lt" else True)
                if not ok:
                    continue
                p = Vector((ec.x + erad.x * u.x, ec.y + erad.y * u.y, ec.z + erad.z * u.z))
                n = Vector((u.x / erad.x, u.y / erad.y, u.z / erad.z)).normalized()
                d = (n + Vector((0, 0.75, -0.25))).normalized()
                L = rnd.uniform(0.38, 0.52) * (1.08 if zone == "head" else 1.0)
                M = frame(d, Vector((1, 0, 0)))
                base = p - n * 0.05
                ret = bmesh.ops.create_cone(sb, cap_ends=True, cap_tris=True, segments=6, radius1=0.075,
                                            radius2=0.0, depth=L)
                for v in ret["verts"]:
                    t = (v.co.z + L / 2) / L
                    v.co = base + M @ Vector((v.co.x, v.co.y, v.co.z + L / 2))
                    cols.append((v.index, t))
            sb.verts.index_update()
            sme = rigid_mesh(pre + "Spines" + seg_name, sb, smooth=False)
            init_attrs(sme)
            # colour by height along spine: recompute from geometry order (create_cone verts are contiguous)
            spine_c, tip_c = lin(C["spine"]), lin(C["spinetip"])
            base_c = lin(C["spinetip"])
            out = []
            # each cone: 6 base ring verts + 1 tip (+ cap centre) -> classify by distance from body centre
            for v in sme.vertices:
                dd = Vector(((v.co.x - ec.x) / erad.x, (v.co.y - ec.y) / erad.y, (v.co.z - ec.z) / erad.z)).length
                t = max(0.0, min(1.0, (dd - 1.0) / 0.45))
                c = lerp3(base_c, spine_c, min(1.0, t * 2.2))
                c = lerp3(c, tip_c, max(0.0, (t - 0.75) / 0.25))
                out.append(c)
            set_cols(sme, out)
            sme.materials.append(skin)
            for p_ in sme.polygons:
                p_.material_index = 0
            B.add(sme, seg_name, tag="spines")
    return B


# ============================================================== instancing + posing
def joint_world(B, name):
    return B.D["J"][name]


def instantiate(B, coll, name, pose, loc=(0, 0, 0), rot_z=0.0, scale=1.0, only_head=False):
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = 0.5
    coll.objects.link(root)
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(rot_z))
    root.scale = (scale,) * 3
    joints = {}
    J = B.D["J"]
    for jn in JOINT_ORDER:
        e = bpy.data.objects.new(name + "_" + jn, None)
        e.empty_display_size = 0.15
        coll.objects.link(e)
        par = JOINT_PARENT[jn]
        e.parent = joints[par] if par else root
        e.location = J[jn] - (J[par] if par else Vector((0, 0, 0)))
        e.rotation_mode = "XYZ"
        joints[jn] = e
    objs = []
    for r in B.recs:
        if only_head and r["joint"] != "Head":
            continue
        o = bpy.data.objects.new(name + "_" + r["mesh"].name, r["mesh"])
        coll.objects.link(o)
        o.parent = joints[r["joint"]]
        o.location = r["loc"] - J[r["joint"]]
        o.rotation_euler = r["rot"]
        o.scale = r["scale"]
        o["tag"] = r["tag"]
        objs.append(o)
    inst = dict(root=root, joints=joints, objs=objs, B=B, name=name, coll=coll)
    apply_pose(inst, pose)
    return inst


POSES = {
    "neutral": {
        "Head": (4, 0, 0), "LeftUpperArm": (0, 0, 0), "RightUpperArm": (0, 0, 0),
        "LeftLowerArm": (-10, 0, 0), "RightLowerArm": (-10, 0, 0),
    },
    "sneak": {
        "_root": (0, 0, -0.16), "LowerTorso": (14, 0, 0), "UpperTorso": (10, 0, 0), "Head": (-18, 0, 24),
        "LeftUpperLeg": (-42, 0, 0), "LeftLowerLeg": (58, 0, 0), "LeftFoot": (-28, 0, 0),
        "RightUpperLeg": (12, 0, -4), "RightLowerLeg": (42, 0, 0), "RightFoot": (32, 0, 0),
        "LeftUpperArm": (22, -14, 0), "LeftLowerArm": (-18, 0, 0), "LeftHand": (0, 0, 0),
        "RightUpperArm": (-75, 10, 0), "RightLowerArm": (-70, 0, 0), "RightHand": (-20, 0, 0),
        "Tail": (-18, 0, 10),
        "_eyes": (0, 0, 26), "_browL": (0, 18, 0), "_browR": (0, 14, 0),
    },
    "hold_net": {
        "Head": (2, 0, 0), "RightUpperArm": (-40, 0, -8), "RightLowerArm": (-70, 0, 0),
        "LeftLowerArm": (-10, 0, 0), "Tail": (0, 0, 0),
        "_browL": (0, -8, 0), "_browR": (0, 8, 0),
    },
    "hold_item": {
        "Head": (2, 0, -6), "RightUpperArm": (-25, 0, -5), "RightLowerArm": (-80, 0, 0),
        "LeftLowerArm": (-10, 0, 0),
    },
}


def apply_pose(inst, pose_name):
    pose = POSES[pose_name]
    J = inst["B"].D["J"]
    for jn, e in inst["joints"].items():
        r = pose.get(jn, (0, 0, 0))
        e.rotation_euler = tuple(math.radians(x) for x in r)
        par = JOINT_PARENT[jn]
        e.location = J[jn] - (J[par] if par else Vector((0, 0, 0)))
    if "_root" in pose:
        inst["joints"]["LowerTorso"].location += Vector(pose["_root"])
    for o in inst["objs"]:
        t = o.get("tag", "")
        base = next(r for r in inst["B"].recs if inst["name"] + "_" + r["mesh"].name == o.name)["rot"]
        if t in ("eyeL", "eyeR") and "_eyes" in pose:
            o.rotation_euler = tuple(base[i] + math.radians(pose["_eyes"][i]) for i in range(3))
        elif t in ("browL", "browR") and "_" + t in pose:
            o.rotation_euler = tuple(math.radians(x) for x in pose["_" + t])
        else:
            o.rotation_euler = base
    inst["pose"] = pose_name


def attach_world(inst, obj, joint, world_m):
    bpy.context.view_layer.update()
    j = inst["joints"][joint]
    obj.parent = j
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = world_m


def joint_mw(inst, joint):
    bpy.context.view_layer.update()
    return inst["joints"][joint].matrix_world.copy()


# ============================================================== outfits (modular: any species)
def _obj(inst, me, joint, mats, tag="outfit"):
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(inst["name"] + "_" + me.name, me)
    inst["coll"].objects.link(o)
    o.parent = inst["joints"][joint]
    o.location = -inst["B"].D["J"][joint]
    o["tag"] = tag
    inst["objs"].append(o)
    inst.setdefault("outfit_tris", 0)
    inst["outfit_tris"] += tri_count(me)
    return o


def _loose(inst, me, mats, tag="prop"):
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(inst["name"] + "_" + me.name, me)
    inst["coll"].objects.link(o)
    o["tag"] = tag
    inst["objs"].append(o)
    inst.setdefault("outfit_tris", 0)
    inst["outfit_tris"] += tri_count(me)
    return o


def _uid(inst, s):
    return inst["name"] + "_" + s


def cloth_shell(inst, name, prims, cuts, target, voxel=0.024):
    bm = bmesh.new()
    for fn in prims:
        fn(bm)
    me = sculpt_mesh(_uid(inst, name), bm, voxel, target, clump=0.004, smooth=(0.6, 6))
    for co, no in cuts:
        cut(me, co, no)
    init_attrs(me)
    return me


def tee(inst, mat, sleeves=True, hem=-0.12, infl=0.07):
    D = inst["B"].D
    J = D["J"]
    utc, utr = D["UT"]
    ltc, ltr = D["LT"]
    neck = D["neck_z"]
    me = cloth_shell(inst, "Tee", [
        lambda bm: add_ell(bm, utc, utr + Vector((infl,) * 3), seg=28, rings=16),
        lambda bm: add_ell(bm, utc + Vector((0, 0, -0.32)), utr * Vector((0.95, 0.95, 0.6)) + Vector((infl,) * 3)),
        lambda bm: add_ell(bm, ltc + Vector((0, 0, 0.15)), ltr * Vector((1.0, 1.0, 0.7)) + Vector((infl,) * 3)),
        lambda bm: [add_ell(bm, J[s + "UpperArm"], (0.3, 0.3, 0.3)) for s in ("Left", "Right")],
    ], [((0, 0, neck + 0.02), (0, 0, 1)), ((0, 0, D["waist_z"] + hem), (0, 0, -1))], 1000)
    _obj(inst, me, "UpperTorso", [mat])
    if sleeves:
        for side in ("Left", "Right"):
            S, E = J[side + "UpperArm"], J[side + "LowerArm"]
            mid = S.lerp(E, 0.55)
            m2 = cloth_shell(inst, side + "Sleeve", [lambda bm, S=S, mid=mid: add_capsule(bm, S, mid, 0.27, 0.25)],
                             [(mid, (E - S))], 200, voxel=0.018)
            _obj(inst, m2, side + "UpperArm", [mat])


def shorts(inst, mat, leg_len=0.55):
    D = inst["B"].D
    J = D["J"]
    ltc, ltr = D["LT"]
    me = cloth_shell(inst, "Shorts", [
        lambda bm: add_ell(bm, ltc, ltr + Vector((0.07,) * 3), seg=28, rings=16),
        lambda bm: [add_ell(bm, J[s + "UpperLeg"] + Vector((0, 0, 0.05)), (0.36, 0.36, 0.36)) for s in ("Left", "Right")],
    ], [((0, 0, D["waist_z"] + 0.02), (0, 0, 1))], 700)
    _obj(inst, me, "LowerTorso", [mat])
    for side in ("Left", "Right"):
        H, K = J[side + "UpperLeg"], J[side + "LowerLeg"]
        e = H.lerp(K, leg_len)
        m2 = cloth_shell(inst, side + "ShortLeg", [lambda bm, H=H, e=e: add_capsule(bm, H, e, 0.33, 0.29)],
                         [(e, (K - H)), (H + Vector((0, 0, 0.05)), (0, 0, 1))], 200, voxel=0.018)
        _obj(inst, m2, side + "UpperLeg", [mat])


def sneakers(inst, mat, sole_mat):
    J = inst["B"].D["J"]
    for side, s in (("Left", 1), ("Right", -1)):
        Ak = J[side + "Foot"]
        fc = Vector((s * (abs(Ak.x) + 0.02), -0.17, 0.15))
        me = cloth_shell(inst, side + "Shoe", [
            lambda bm, fc=fc: add_ell(bm, fc + Vector((0, 0, 0.02)), (0.31, 0.47, 0.21)),
            lambda bm, Ak=Ak: add_ell(bm, Ak + Vector((0, 0.02, 0.02)), (0.23, 0.23, 0.2)),
        ], [((0, 0, Ak.z + 0.12), (0, 0, 1))], 360, voxel=0.016)
        _obj(inst, me, side + "Foot", [mat])
        sb = bmesh.new()
        add_ell(sb, fc + Vector((0, -0.02, -0.11)), (0.33, 0.5, 0.07), seg=16, rings=6)
        sme = rigid_mesh(_uid(inst, side + "Sole"), sb)
        cut(sme, (0, 0, 0.0), (0, 0, -1))
        init_attrs(sme)
        _obj(inst, sme, side + "Foot", [sole_mat])


def bandana(inst, mat):
    """Snack Bandana: a checked snack napkin over the muzzle, knotted behind. Eyes stay visible."""
    D = inst["B"].D
    Hc, Hr = D["H"]
    rec = [r for r in inst["B"].recs if r["tag"] == "eyeL"][0]
    eye_z = rec["loc"].z
    er = rec["scale"].x
    band_z = eye_z - er * 1.05
    sn = inst["B"].sp["snout"]
    me = cloth_shell(inst, "Bandana", [
        lambda bm: add_ell(bm, Hc + Vector((0, -0.05, -0.12 * Hr.z)), Hr * Vector((1.03, 1.04, 0.98)) + Vector((0.05,) * 3)),
        lambda bm: add_ell(bm, Vector((0, Hc.y - Hr.y * 0.78 - sn["len"] * 0.32, Hc.z - sn["drop"] * Hr.z)),
                           Vector((sn["w"] + 0.12, sn["len"] * 0.62 + 0.27, sn["h"] + 0.14))),
        lambda bm: add_ell(bm, Vector((0, Hc.y - Hr.y * 0.55, band_z - 0.65)), (0.5, 0.45, 0.42)),  # napkin point
    ], [((0, 0, band_z), (0, 0, 1)), ((0, Hc.y + Hr.y * 0.35, 0), (0, 1, -0.9))], 1100)
    _obj(inst, me, "Head", [mat])
    kb = bmesh.new()
    kz = band_z - 0.12
    ky = Hc.y + Hr.y * 0.98
    add_ell(kb, (0, ky, kz), (0.14, 0.12, 0.12))
    for s in (1, -1):
        add_ell(kb, (s * 0.2, ky + 0.05, kz + 0.05), (0.16, 0.06, 0.1), M=Matrix.Rotation(math.radians(s * 25), 3, "Y"))
        add_sweep(kb, [(s * 0.04, ky + 0.02, kz - 0.05), (s * 0.12, ky + 0.12, kz - 0.3), (s * 0.18, ky + 0.16, kz - 0.5)],
                  [0.07, 0.06, 0.04], sides=8)
    km = sculpt_mesh(_uid(inst, "BandanaKnot"), kb, 0.014, 360, clump=0.0)
    init_attrs(km)
    _obj(inst, km, "Head", [mat])


def snack_bag_mesh(tag):
    bm = bmesh.new()
    rnd = random.Random(3)
    add_ell(bm, (0, 0, -0.62), (0.5, 0.42, 0.55))
    for i in range(7):
        a = rnd.uniform(0, 2 * math.pi)
        add_ell(bm, (math.cos(a) * 0.3, math.sin(a) * 0.25, rnd.uniform(-0.85, -0.4)), (0.26,) * 3)
    add_ell(bm, (0, 0, -0.12), (0.16, 0.14, 0.14))
    for k in range(5):
        a = 2 * math.pi * k / 5
        add_ell(bm, (math.cos(a) * 0.1, math.sin(a) * 0.1, 0.02), (0.07, 0.07, 0.13),
                M=Matrix.Rotation(math.radians(30), 3, Vector((-math.sin(a), math.cos(a), 0))))
    me = sculpt_mesh("SnackBag_" + tag, bm, 0.02, 1200, clump=0.02)
    init_attrs(me)
    # tie + cookie patch
    pb = bmesh.new()
    ring = [(math.cos(2 * math.pi * k / 16) * 0.16, math.sin(2 * math.pi * k / 16) * 0.14, -0.14) for k in range(17)]
    add_sweep(pb, ring, [0.035] * 17, sides=6)
    add_cyl(pb, (0, -0.47, -0.62), 0.22, 0.22, 0.05, M=Matrix.Rotation(math.radians(90), 3, "X"), seg=20)
    tme = rigid_mesh("SnackBagTie_" + tag, pb)
    init_attrs(tme)
    cb = bmesh.new()
    for (x, z) in ((-0.07, -0.56), (0.08, -0.6), (0.0, -0.7), (-0.06, -0.73), (0.1, -0.5)):
        add_ell(cb, (x, -0.5, z), (0.035, 0.03, 0.035), seg=8, rings=5)
    chips = rigid_mesh("SnackBagChips_" + tag, cb)
    init_attrs(chips)
    return me, tme, chips


def add_snack_bag(inst, hand="LeftHand"):
    me, tme, chips = snack_bag_mesh(inst["name"])
    mats = [mat_fabric("burlap", "#C4A06A", weave=0.6, rough=0.9, sheen=0.2)]
    bpy.context.view_layer.update()
    root_m = inst["root"].matrix_world
    hm = joint_mw(inst, hand)
    grip = hm @ Vector((0, -0.04, -0.2))
    rot = inst["root"].rotation_euler.z
    s = inst["root"].scale.x * 1.15
    M = Matrix.Translation(grip) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Rotation(math.radians(-25), 4, "Z") \
        @ Matrix.Rotation(math.radians(-8), 4, "Y") @ Matrix.Diagonal((s, s, s, 1))
    out = []
    for m_, mats_ in ((me, mats), (tme, [mat_simple("rope", "#8A5A2B", rough=0.8, bump=0.3)]),
                      (chips, [mat_simple("choc", "#3A2015", rough=0.4)])):
        o = _loose(inst, m_, mats_)
        attach_world(inst, o, hand, M)
        out.append(o)
    # patch colour: the tie mesh includes the cookie disk -> second material for disk via index
    tme.materials.append(mat_simple("cookie", "#C98A45", rough=0.7, bump=0.4))
    for p in tme.polygons:
        c = sum((tme.vertices[i].co for i in p.vertices), Vector()) / len(p.vertices)
        p.material_index = 1 if c.y < -0.4 else 0
    return out


def campaign_hat(inst, felt, band):
    D = inst["B"].D
    Hc, Hr = D["H"]
    z0 = Hc.z + Hr.z * 0.62
    bm = bmesh.new()
    add_cyl(bm, (0, 0, z0), Hr.x * 1.42, Hr.x * 1.38, 0.07, seg=40)
    me = rigid_mesh(_uid(inst, "HatBrim"), bm)
    init_attrs(me)
    _obj(inst, me, "Head", [felt])
    cb = bmesh.new()
    ret = add_cyl(cb, (0, 0, z0 + 0.42), Hr.x * 0.68, Hr.x * 0.2, 0.84, seg=40)
    for v in ret:
        rel = v.co - Vector((0, 0, z0))
        if rel.z > 0.1:
            a = math.atan2(rel.y, rel.x)
            k = 1.0 - 0.18 * max(0.0, math.cos(4 * a)) * (rel.z / 0.84)
            v.co.x, v.co.y = rel.x * k, rel.y * k
    crown = rigid_mesh(_uid(inst, "HatCrown"), cb)
    init_attrs(crown)
    _obj(inst, crown, "Head", [felt])
    bb = bmesh.new()
    add_cyl(bb, (0, 0, z0 + 0.1), Hr.x * 0.7, Hr.x * 0.66, 0.14, seg=40)
    bme = rigid_mesh(_uid(inst, "HatBand"), bb)
    init_attrs(bme)
    _obj(inst, bme, "Head", [band])


def toque(inst, mat):
    D = inst["B"].D
    Hc, Hr = D["H"]
    z0 = Hc.z + Hr.z * 0.55
    rx = Hr.x * 0.72

    def prims(bm):
        add_cyl(bm, (0, 0, z0 + 0.22), rx, rx * 1.05, 0.5, seg=32)
        add_ell(bm, (0, 0, z0 + 0.75), (rx * 0.75, rx * 0.75, 0.42))
        for k in range(6):
            a = 2 * math.pi * k / 6
            add_ell(bm, (math.cos(a) * rx * 0.72, math.sin(a) * rx * 0.72, z0 + 0.72), (0.42, 0.42, 0.38))
    me = cloth_shell(inst, "Toque", [prims], [((0, 0, z0 - 0.02), (0, 0, -1))], 900, voxel=0.022)
    _obj(inst, me, "Head", [mat])


def visor(inst, mat):
    """Candy-shop cap: soft dome + front brim (ears poke through)."""
    D = inst["B"].D
    Hc, Hr = D["H"]
    zc = Hc.z + Hr.z * 0.38
    me = cloth_shell(inst, "Cap", [lambda bm: add_ell(bm, Hc + Vector((0, 0.02, 0.04)), Hr + Vector((0.06, 0.06, 0.06)), seg=32, rings=18)],
                     [((0, 0, zc), (0, 0, -1))], 900, voxel=0.022)
    _obj(inst, me, "Head", [mat])
    k = math.sqrt(1 - ((zc - Hc.z) / Hr.z) ** 2)
    bm = bmesh.new()
    fy = Hc.y - Hr.y * k
    add_cyl(bm, (0, fy - 0.18, zc - 0.02), Hr.x * 0.62, Hr.x * 0.62, 0.05,
            M=Matrix.Rotation(math.radians(-12), 3, "X") @ Matrix.Diagonal((1.0, 0.85, 1.0)), seg=32)
    add_ell(bm, (0, Hc.y, Hc.z + Hr.z + 0.08), (0.1, 0.1, 0.06), seg=12, rings=6)
    bme = rigid_mesh(_uid(inst, "CapBrim"), bm)
    cut(bme, (0, fy + 0.25, 0), (0, 1, 0))
    init_attrs(bme)
    _obj(inst, bme, "Head", [mat])


def paper_hat(inst, mat, stripe):
    D = inst["B"].D
    Hc, Hr = D["H"]
    z0 = Hc.z + Hr.z * 0.58
    k0 = math.sqrt(1 - ((z0 - Hc.z) / Hr.z) ** 2)

    def prims(bm):
        add_ell(bm, (0, 0.0, z0 + 0.32), (Hr.x * 0.3, Hr.y * k0 + 0.02, 0.62))
        add_ell(bm, (0, 0.0, z0 + 0.05), (Hr.x * k0 + 0.05, Hr.y * k0 + 0.05, 0.24))
    me = cloth_shell(inst, "PaperHat", [prims], [((0, 0, z0 - 0.05), (0, 0, -1))], 900, voxel=0.02)
    _obj(inst, me, "Head", [mat])
    bm = bmesh.new()
    ring = [(math.cos(2 * math.pi * i / 32) * (Hr.x * 0.3 * 0.93 + 0.02), math.sin(2 * math.pi * i / 32) * (Hr.y * k0 * 0.93 + 0.03), z0 + 0.55)
            for i in range(33)]
    add_sweep(bm, ring, [0.05] * 33, sides=6)
    sm = rigid_mesh(_uid(inst, "PaperHatStripe"), bm)
    init_attrs(sm)
    _obj(inst, sm, "Head", [stripe])


def apron(inst, mat, top=True, length=0.55):
    D = inst["B"].D
    J = D["J"]
    ltc, ltr = D["LT"]
    utc, utr = D["UT"]
    zt = (utc.z + utr.z * 0.45) if top else D["waist_z"] + 0.05
    zb = D["knee_z"] + (0.65 - length) * 0.4

    def prims(bm):
        if top:
            add_ell(bm, utc, utr + Vector((0.12,) * 3), seg=28, rings=16)
        add_ell(bm, ltc, ltr + Vector((0.13,) * 3), seg=28, rings=16)
        add_ell(bm, ltc + Vector((0, -0.12, -0.55)), Vector((ltr.x * 0.95, ltr.y * 0.9, 0.6)))
    me = cloth_shell(inst, "Apron" if top else "HalfApron", [prims],
                     [((0, 0, zt), (0, 0, 1)), ((0, 0, zb), (0, 0, -1)), ((0, ltc.y - 0.12, 0), (0, 1, 0))], 900)
    _obj(inst, me, "LowerTorso", [mat])
    if top:
        bm = bmesh.new()
        nz = D["neck_z"] + 0.02
        ring = [(math.cos(2 * math.pi * i / 24) * 0.42, math.sin(2 * math.pi * i / 24) * 0.38, nz) for i in range(25)]
        add_sweep(bm, ring, [0.04] * 25, sides=6)
        sm = rigid_mesh(_uid(inst, "ApronStrap"), bm)
        init_attrs(sm)
        _obj(inst, sm, "UpperTorso", [mat])
    # waist tie
    bm = bmesh.new()
    wz = D["waist_z"] + 0.0
    k = math.sqrt(max(0.05, 1 - ((wz - ltc.z) / (ltr.z + 0.13)) ** 2))
    ring = [(math.cos(2 * math.pi * i / 32) * (ltr.x + 0.13) * k + 0.0, ltc.y + math.sin(2 * math.pi * i / 32) * (ltr.y + 0.13) * k, wz)
            for i in range(33)]
    add_sweep(bm, ring, [0.04] * 33, sides=6)
    add_ell(bm, (0, ltc.y + (ltr.y + 0.13) * k + 0.03, wz), (0.12, 0.06, 0.08))
    sm = rigid_mesh(_uid(inst, "ApronTie"), bm)
    init_attrs(sm)
    _obj(inst, sm, "LowerTorso", [mat])


def chest_bits(inst, kind, mats):
    """Badges, buttons, pockets, bow tie, kerchief, name tag on the chest surface."""
    D = inst["B"].D
    utc, utr = D["UT"]
    infl = Vector((0.08,) * 3)
    R = utr + infl

    def surf(x, z, push=0.02):
        return Vector((x, ell_surface_y(utc, R, x, z, push=push), z))
    bm = bmesh.new()
    if kind == "badge":
        p = surf(utr.x * 0.42, utc.z + utr.z * 0.22)
        n = 10
        verts = []
        for i in range(n):
            a = math.pi / 2 + 2 * math.pi * i / n
            r = 0.17 if i % 2 == 0 else 0.075
            verts.append(Vector((math.cos(a) * r, 0, math.sin(a) * r)))
        top = [bm.verts.new(p + v + Vector((0, -0.03, 0))) for v in verts]
        bot = [bm.verts.new(p + v + Vector((0, 0.02, 0))) for v in verts]
        bm.faces.new(top)
        bm.faces.new(list(reversed(bot)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((top[i], bot[i], bot[j], top[j]))
        me = rigid_mesh(_uid(inst, "Badge"), bm, smooth=False)
    elif kind == "buttons":
        for z in (0.35, 0.05, -0.25):
            add_cyl(bm, surf(0.0, utc.z + z * utr.z), 0.05, 0.05, 0.035,
                    M=Matrix.Rotation(math.radians(90), 3, "X"), seg=12)
        me = rigid_mesh(_uid(inst, "Buttons"), bm)
    elif kind == "pockets":
        for s in (1, -1):
            p = surf(s * utr.x * 0.4, utc.z - utr.z * 0.05, push=0.0)
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(p) @ Matrix.Diagonal((0.32, 0.06, 0.3, 1)))
        me = rigid_mesh(_uid(inst, "Pockets"), bm, smooth=False)
    elif kind == "bowtie":
        p = surf(0, utc.z + utr.z * 0.78, push=0.04)
        add_ell(bm, p, (0.07, 0.06, 0.07))
        for s in (1, -1):
            add_ell(bm, p + Vector((s * 0.17, 0.01, 0)), (0.15, 0.06, 0.12), seg=14, rings=8)
        me = rigid_mesh(_uid(inst, "BowTie"), bm)
    elif kind == "kerchief":
        p = surf(0, utc.z + utr.z * 0.62, push=0.0)
        add_ell(bm, p + Vector((0, 0, -0.08)), (0.3, 0.09, 0.26), seg=16, rings=10)
        add_ell(bm, p + Vector((0, -0.05, 0.12)), (0.1, 0.08, 0.08))
        me = sculpt_mesh(_uid(inst, "Kerchief"), bm, 0.014, 360, clump=0.0)
    elif kind == "nametag":
        p = surf(-utr.x * 0.42, utc.z + utr.z * 0.22, push=0.0)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(p) @ Matrix.Diagonal((0.36, 0.05, 0.2, 1)))
        me = rigid_mesh(_uid(inst, "NameTag"), bm, smooth=False)
    elif kind == "belt":
        ltc, ltr = D["LT"]
        wz = D["waist_z"] - 0.02
        k = math.sqrt(max(0.05, 1 - ((wz - ltc.z) / (ltr.z + 0.08)) ** 2))
        ring = [(math.cos(2 * math.pi * i / 32) * (ltr.x + 0.09) * k, ltc.y + math.sin(2 * math.pi * i / 32) * (ltr.y + 0.09) * k, wz)
                for i in range(33)]
        add_sweep(bm, ring, [0.07] * 33, sides=6)
        me = rigid_mesh(_uid(inst, "Belt"), bm)
        bb = bmesh.new()
        bmesh.ops.create_cube(bb, size=1.0, matrix=Matrix.Translation((0, ltc.y - (ltr.y + 0.09) * k - 0.02, wz))
                              @ Matrix.Diagonal((0.22, 0.06, 0.17, 1)))
        bk = rigid_mesh(_uid(inst, "Buckle"), bb, smooth=False)
        init_attrs(bk)
        _obj(inst, bk, "LowerTorso", [mat_simple("gold", "#E2B84C", rough=0.28, metal=1.0)])
        init_attrs(me)
        _obj(inst, me, "LowerTorso", mats)
        return
    init_attrs(me)
    _obj(inst, me, "UpperTorso", mats)


def prop_net():
    bm = bmesh.new()
    add_sweep(bm, [(0, 0, -0.7), (0, 0, 1.7)], [0.05, 0.045], sides=10)
    me = rigid_mesh("NetPole", bm)
    hb = bmesh.new()
    ring = [(math.cos(2 * math.pi * i / 28) * 0.5, -0.0, 2.15 + math.sin(2 * math.pi * i / 28) * 0.5) for i in range(29)]
    add_sweep(hb, ring, [0.04] * 29, sides=8)
    add_sweep(hb, [(0, 0, 1.68), (0, 0, 1.66)], [0.06, 0.06], sides=8)
    hoop = rigid_mesh("NetHoop", hb)
    # net bag: cone hanging behind the hoop, wireframe mesh
    nb = bmesh.new()
    ret = bmesh.ops.create_cone(nb, cap_ends=False, segments=14, radius1=0.49, radius2=0.05, depth=0.9)
    for v in ret["verts"]:
        v.co = Matrix.Rotation(math.radians(-90), 3, "X") @ v.co + Vector((0, 0.45, 2.15))
    bmesh.ops.subdivide_edges(nb, edges=[e for e in nb.edges if abs((e.verts[0].co - e.verts[1].co).normalized().y) > 0.5],
                              cuts=3)
    nme = bpy.data.meshes.new("NetBag_src")
    nb.to_mesh(nme)
    nb.free()
    ob = bpy.data.objects.new("NetBag_tmp", nme)
    _tmp_coll().objects.link(ob)
    w = ob.modifiers.new("w", "WIREFRAME")
    w.thickness = 0.022
    ob.modifiers.new("t", "TRIANGULATE")
    net = _eval(ob)
    net.name = "NetBag"
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(nme)
    for m in (me, hoop, net):
        init_attrs(m)
    return me, hoop, net


def prop_simple(kind):
    bm = bmesh.new()
    if kind == "rollingpin":
        add_sweep(bm, [(-0.45, 0, 0), (0.45, 0, 0)], [0.11, 0.11], sides=14)
        for s in (1, -1):
            add_sweep(bm, [(s * 0.45, 0, 0), (s * 0.72, 0, 0)], [0.045, 0.04], sides=10)
            add_ell(bm, (s * 0.74, 0, 0), (0.06, 0.06, 0.06), seg=10, rings=6)
        return rigid_mesh("RollingPin", bm), None
    if kind == "spatula":
        add_sweep(bm, [(0, 0, -0.35), (0, 0, 0.5)], [0.045, 0.04], sides=10)
        h = rigid_mesh("SpatulaHandle", bm)
        b2 = bmesh.new()
        bmesh.ops.create_cube(b2, size=1.0, matrix=Matrix.Translation((0, 0, 0.78)) @ Matrix.Diagonal((0.32, 0.025, 0.4, 1)))
        return h, rigid_mesh("SpatulaBlade", b2, smooth=False)
    if kind == "lollipop":
        add_sweep(bm, [(0, 0, -0.3), (0, 0, 0.6)], [0.025, 0.025], sides=8)
        h = rigid_mesh("LolliStick", bm)
        b2 = bmesh.new()
        add_cyl(b2, (0, 0, 0.8), 0.28, 0.28, 0.1, M=Matrix.Rotation(math.radians(90), 3, "X"), seg=24)
        return h, rigid_mesh("LolliCandy", b2)
    return None, None


def hold(inst, objs_mats, hand="RightHand", rot=(0, 0, 0), offset=(0, -0.05, -0.17)):
    bpy.context.view_layer.update()
    hm = joint_mw(inst, hand)
    s = inst["root"].scale.x
    p = hm @ Vector(offset)
    M = Matrix.Translation(p) @ Matrix.Rotation(inst["root"].rotation_euler.z, 4, "Z") \
        @ Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") \
        @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Diagonal((s, s, s, 1))
    for me, mats in objs_mats:
        if me is None:
            continue
        if not me.color_attributes:
            init_attrs(me)
        o = _loose(inst, me, mats)
        attach_world(inst, o, hand, M)


def dress(inst, role):
    F = mat_fabric
    if role in ("civilian", "bandit"):
        tee(inst, F("tee_teal", "#3FB7B0", "stripes", "#F4F1E6", scale=5.0))
        shorts(inst, F("denim", "#3E5F93", weave=0.45))
        sneakers(inst, F("shoe_red", "#E0503F"), mat_simple("sole", "#F2EEE6", rough=0.6))
    if role == "bandit":
        bandana(inst, F("gingham", "#E23B3B", "gingham", "#FFF6EC", scale=7.0))
        add_snack_bag(inst)
    if role == "ranger":
        tee(inst, F("ranger_shirt", "#C9B27A", weave=0.4))
        shorts(inst, F("ranger_shorts", "#5E6B3A", weave=0.4), leg_len=0.6)
        sneakers(inst, F("boot", "#6B4A2E", rough=0.6, weave=0.1), mat_simple("sole_dark", "#3A2A1E", rough=0.7))
        chest_bits(inst, "pockets", [F("ranger_shirt", "#C9B27A")])
        chest_bits(inst, "badge", [mat_simple("gold", "#E2B84C", rough=0.28, metal=1.0)])
        chest_bits(inst, "kerchief", [F("kerchief", "#F2933A", weave=0.3)])
        chest_bits(inst, "belt", [mat_simple("leather", "#6A4428", rough=0.55, bump=0.2)])
        campaign_hat(inst, F("felt", "#B08A52", weave=0.15, rough=0.9), mat_simple("hatband", "#5A3A22", rough=0.6))
        pole, hoop, net = prop_net()
        hold(inst, [(pole, [mat_simple("wood", "#9A6A3A", rough=0.55, bump=0.5)]),
                    (hoop, [mat_simple("hoop", "#3E8E5A", rough=0.35, metal=0.3)]),
                    (net, [F("net", "#F4F1E8", rough=0.8, weave=0.0)])],
             rot=(0, 0, 0), offset=(0, -0.06, -0.15))
    if role == "baker":
        tee(inst, F("baker_white", "#F6F2EA", weave=0.3))
        shorts(inst, F("baker_check", "#3A3A44", "gingham", "#E9E6DF", scale=10.0))
        apron(inst, F("apron_cream", "#FBF6EC", weave=0.3), top=True)
        chest_bits(inst, "buttons", [mat_simple("btn", "#C9A46A", rough=0.4)])
        toque(inst, F("toque", "#FFFFFF", weave=0.2, rough=0.9))
        pin, _ = prop_simple("rollingpin")
        hold(inst, [(pin, [mat_simple("pinwood", "#D9A866", rough=0.5, bump=0.3)])], rot=(0, 0, 90))
    if role == "cashier":
        tee(inst, F("candy_vest", "#F35DA0", "vstripes", "#FFF1F7", scale=4.0), sleeves=False)
        shorts(inst, F("cashier_shorts", "#5BC4E8", weave=0.35))
        chest_bits(inst, "bowtie", [mat_simple("bow", "#E2304A", rough=0.45, sss=0.1)])
        chest_bits(inst, "nametag", [mat_simple("tag", "#FFFFFF", rough=0.4)])
        visor(inst, mat_simple("visor", "#F35DA0", rough=0.35))
        stick, candy = prop_simple("lollipop")
        hold(inst, [(stick, [mat_simple("stick", "#FFFFFF", rough=0.4)]),
                    (candy, [F("swirl", "#FF5FA2", "vstripes", "#FFF3A6", scale=9.0, rough=0.15, sheen=0.0, weave=0.0)])],
             rot=(0, 0, 0))
    if role == "cook":
        tee(inst, F("cook_red", "#D8402F", weave=0.35))
        shorts(inst, F("cook_pants", "#2F3442", weave=0.35))
        apron(inst, F("halfapron", "#F4F1E8", "gingham", "#D9D2C4", scale=8.0), top=False)
        paper_hat(inst, F("paper", "#FBFAF5", weave=0.05, rough=0.7), mat_simple("hatstripe", "#D8402F", rough=0.5))
        h, blade = prop_simple("spatula")
        hold(inst, [(h, [mat_simple("handle", "#2B2B30", rough=0.5)]),
                    (blade, [mat_simple("steel", "#C9CDD2", rough=0.25, metal=1.0)])], rot=(0, 0, 0))


# ============================================================== stage, text, render
def font():
    for f in ("C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(f):
            try:
                return bpy.data.fonts.load(f, check_existing=True)
            except Exception:
                pass
    return None


def font_regular():
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(f):
            try:
                return bpy.data.fonts.load(f, check_existing=True)
            except Exception:
                pass
    return None


def text(coll, body, x, z, size, align="LEFT", y=None, bold=True, col="#2B2A33"):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    f = font() if bold else font_regular()
    if f:
        cu.font = f
    cu.materials.append(mat_text(col))
    o = bpy.data.objects.new("txt_" + body[:12], cu)
    coll.objects.link(o)
    o.location = (x, WALL_Y - 0.02 if y is None else y, z)
    o.rotation_euler = (math.radians(90), 0, 0)
    return o


WALL_Y = 3.2
STAGE = {}


def build_stage():
    scene = bpy.context.scene
    coll = bpy.data.collections.new("_stage")
    scene.collection.children.link(coll)
    me = bpy.data.meshes.new("cyc")
    bm = bmesh.new()
    prof = [(-30.0, 0.0), (WALL_Y - 2.5, 0.0)]
    for a in range(10, 91, 10):
        prof.append((WALL_Y - 2.5 + 2.5 * math.sin(math.radians(a)), 2.5 - 2.5 * math.cos(math.radians(a))))
    prof.append((WALL_Y, 40.0))
    rows = [[bm.verts.new((x, y, z)) for x in (-60, 60)] for y, z in prof]
    for i in range(len(rows) - 1):
        bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    mat = bpy.data.materials.new("cyc_mat")
    nt, b = _principled(mat)
    b.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
    _set(b, "Roughness", 0.92)
    _set(b, "Specular IOR Level", 0.2)
    me.materials.append(mat)
    cyc = bpy.data.objects.new("cyc", me)
    coll.objects.link(cyc)
    STAGE["cyc_mat"] = b
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.clip_end = 400
    coll.objects.link(cam)
    scene.camera = cam
    STAGE["cam"] = cam
    lights = []
    for name, loc, energy, size, col in (("key", (-14, -22, 22), 9000, 14, (1.0, 0.96, 0.9)),
                                         ("fill", (18, -20, 10), 3500, 18, (0.9, 0.95, 1.0)),
                                         ("rim", (6, 14, 18), 5000, 10, (1.0, 0.95, 0.9)),
                                         ("rim2", (-10, 14, 12), 2500, 10, (0.9, 0.95, 1.0))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size, ld.color = energy, size, col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        coll.objects.link(lo)
        d = Vector((0, 0, 4)) - lo.location
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)
    STAGE["lights"] = lights
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = 0.55
    STAGE["bg"] = bg
    world.light_settings.distance = 0.5   # AO bake distance
    return coll


def set_stage(wall_hex, cam_center, ortho, res):
    c = lin(wall_hex)
    STAGE["cyc_mat"].inputs["Base Color"].default_value = (*c, 1)
    STAGE["bg"].inputs["Color"].default_value = (*lerp3(c, (1, 1, 1), 0.3), 1)
    cam = STAGE["cam"]
    cam.data.ortho_scale = ortho
    tilt = math.radians(7)
    cx, cz = cam_center
    cam.location = (cx, -80 * math.cos(tilt), cz + 80 * math.sin(tilt))
    cam.rotation_euler = (math.radians(90) - tilt, 0, 0)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 50 if ARGS["quick"] else 100


def setup_render():
    scene = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue
    ee = scene.eevee
    for attr, val in (("taa_render_samples", 24 if ARGS["quick"] else 96), ("use_raytracing", True),
                      ("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 8),
                      ("use_fast_gi", True), ("fast_gi_distance", 1.5)):
        try:
            setattr(ee, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        ee.ray_tracing_options.resolution_scale = "1"
    except Exception:
        pass
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    for vt, look in (("AgX", "AgX - Medium High Contrast"), ("AgX", "Medium High Contrast"), ("Filmic", "None")):
        try:
            scene.view_settings.view_transform = vt
            scene.view_settings.look = look
            break
        except TypeError:
            continue


def render(path):
    scene = bpy.context.scene
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("  wrote", path)


def show_only(coll_name):
    vl = bpy.context.view_layer
    for lc in vl.layer_collection.children:
        if lc.name.startswith("_"):
            lc.exclude = lc.name not in ("_stage", "_tmp")
            continue
        lc.exclude = lc.name != coll_name


def bake_ao(objs, samples=32):
    """Bake AO into the "AO" colour attribute. The two torso halves overlap (R15 split), so each is
    baked with the other hidden: no dark seam where the shells intersect."""
    if not ARGS["bake"]:
        return
    scene = bpy.context.scene
    prev = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12 if ARGS["quick"] else samples
    vl = bpy.context.view_layer
    seen, uniq = set(), []
    for o in objs:
        if o.type == "MESH" and "AO" in o.data.color_attributes and o.data.name not in seen:
            seen.add(o.data.name)
            uniq.append(o)
    if not uniq:
        scene.render.engine = prev
        return
    lt = [o for o in uniq if o.data.name.endswith("LowerTorso")]
    ut = [o for o in uniq if o.data.name.endswith("UpperTorso")]
    rest = [o for o in uniq if o not in lt and o not in ut]
    scene.render.bake.target = "VERTEX_COLORS"
    for targets, hide in ((lt, ut), (ut, lt), (rest, [])):
        if not targets:
            continue
        for h in hide:
            h.hide_render = True
        for o in vl.objects:
            o.select_set(False)
        for o in targets:
            o.select_set(True)
            o.data.color_attributes.active_color_name = "AO"
        vl.objects.active = targets[0]
        try:
            bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
        except Exception as e:  # noqa: BLE001
            print("  AO bake failed:", e)
        for h in hide:
            h.hide_render = False
    for o in uniq:
        o.data.color_attributes.active_color_name = "Col"
    scene.render.engine = prev



# ============================================================== boards
def _disk(coll, name, x, z, r, hexcol, y_off=0.08):
    bm = bmesh.new()
    add_cyl(bm, (x, WALL_Y - y_off, z), r, r, 0.1, M=Matrix.Rotation(math.radians(90), 3, "X"), seg=64)
    me = rigid_mesh(name, bm)
    me.materials.append(mat_simple("disk_" + hexcol, hexcol, rough=0.9, ao=False))
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def _lighter(hexcol, k=0.45):
    c = [int(hexcol[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join("%02X" % int(v + (255 - v) * k) for v in c)


def board_species(B, coll):
    sp = B.sp
    C = sp["colors"]
    insts = []
    insts.append(instantiate(B, coll, B.key + "_front", "neutral", loc=(-9.6, 0, 0), rot_z=0))
    insts.append(instantiate(B, coll, B.key + "_34", "neutral", loc=(-5.9, 0, 0), rot_z=-38))
    insts.append(instantiate(B, coll, B.key + "_back", "neutral", loc=(-2.2, 0, 0), rot_z=180))
    act = instantiate(B, coll, B.key + "_action", "sneak", loc=(1.9, -0.4, 0), rot_z=-30)
    add_snack_bag(act)
    insts.append(act)
    Hc = B.D["H"][0]
    fs = 1.45
    fz = 8.05
    face = instantiate(B, coll, B.key + "_face", "neutral", loc=(8.5, -0.6, fz - Hc.z * fs), rot_z=-16, scale=fs,
                       only_head=True)
    insts.append(face)
    _disk(coll, B.key + "_facedisk", 8.5, fz + 0.1, 2.85, _lighter(C["wall"], 0.5))
    text(coll, sp["title"], -11.5, 11.0, 1.45)
    text(coll, sp["nick"], -11.45, 10.28, 0.5, bold=False, col="#4A4752")
    text(coll, sp["tag"], -11.45, 9.7, 0.32, bold=False, col="#4A4752")
    text(coll, "PALETTE", -11.45, 9.0, 0.24, col="#6A6672")
    for i, key in enumerate(sp["swatches"]):
        x = -11.0 + i * 1.15
        _disk(coll, B.key + "_sw" + key, x, 8.35, 0.42, C[key], y_off=0.12)
        text(coll, C[key].upper(), x, 7.68, 0.19, align="CENTER", bold=False, col="#4A4752")
        text(coll, key, x, 7.42, 0.19, align="CENTER", col="#6A6672")
    for x, label in ((-9.6, "FRONT"), (-5.9, "3/4"), (-2.2, "BACK")):
        text(coll, label, x, 6.55, 0.34, align="CENTER")
        text(coll, "neutral pose", x, 6.2, 0.2, align="CENTER", bold=False, col="#6A6672")
    text(coll, "ACTION", 2.0, 6.55, 0.34, align="CENTER")
    text(coll, "sneaking with a snack bag", 2.0, 6.2, 0.2, align="CENTER", bold=False, col="#6A6672")
    text(coll, "FACE", 8.5, 4.75, 0.34, align="CENTER")
    tris = sum(B.tris.values())
    lines = ["GAME MESH  %s tris" % f"{tris:,}", "R15: 15 segments + tail, no rig yet",
             "Sculpted clay -> voxel remesh -> decimate", "PBR fur: strand normal + albedo, baked AO",
             "Glossy coat eyes, soft-subsurface skin"]
    for i, ln in enumerate(lines):
        text(coll, ln, 5.75, 3.75 - i * 0.42, 0.24 if i else 0.27, bold=(i == 0), col="#4A4752")
    return insts


SLOTS6 = [-9.6 + i * 3.85 for i in range(6)]


def board_lineup(builds, coll):
    xs = SLOTS6[:len(builds)]
    insts = []
    for x, B in zip(xs, builds):
        insts.append(instantiate(B, coll, B.key + "_lu", "neutral", loc=(x, 0, 0), rot_z=-18))
        text(coll, B.sp["title"], x, 7.05, 0.48, align="CENTER")
        text(coll, B.sp["nick"], x, 6.6, 0.25, align="CENTER", bold=False, col="#4A4752")
        text(coll, f"{sum(B.tris.values()):,} tris", x, 0.05, 0.24, align="CENTER", y=-3.2, bold=False, col="#4A4752")
    text(coll, "CRITTER SPECIES LINEUP", -11.5, 10.2, 0.85)
    text(coll, "Same scale, 1 unit = 1 stud. Owner picks 4.", -11.5, 9.62, 0.34, bold=False, col="#4A4752")
    bm = bmesh.new()
    for z in range(0, 7):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((11.55, WALL_Y - 0.05, z))
                              @ Matrix.Diagonal((0.4 if z % 2 == 0 else 0.25, 0.02, 0.035, 1)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((11.55, WALL_Y - 0.05, 3.0)) @ Matrix.Diagonal((0.035, 0.02, 6.0, 1)))
    rme = rigid_mesh("ruler", bm, smooth=False)
    rme.materials.append(mat_text("#6A6672"))
    o = bpy.data.objects.new("ruler", rme)
    coll.objects.link(o)
    for z in (2, 4, 6):
        text(coll, str(z), 11.0, z - 0.1, 0.24, align="RIGHT", bold=False, col="#6A6672")
    return insts


ROLES = [("civilian", "CIVILIAN", "casual tee, shorts, sneakers", "neutral"),
         ("bandit", "SNACK BANDIT", "snack-napkin bandana + snack bag", "sneak"),
         ("ranger", "RANGER", "campaign hat, badge, butterfly net", "hold_net"),
         ("baker", "BAKER", "apron, chef toque, rolling pin", "hold_item"),
         ("cashier", "CANDY CASHIER", "striped vest, bow tie, candy cap", "hold_item"),
         ("cook", "FOOD TRUCK COOK", "paper hat, half apron, spatula", "hold_item")]


def board_roles(B, coll):
    insts = []
    report = {}
    for x, (role, title, desc, pose) in zip(SLOTS6, ROLES):
        inst = instantiate(B, coll, "role_" + role, pose, loc=(x, 0, 0), rot_z=-20 if role != "bandit" else -30)
        dress(inst, role)
        insts.append(inst)
        report[role] = inst.get("outfit_tris", 0)
        text(coll, title, x, 7.25, 0.4, align="CENTER")
        text(coll, desc, x, 6.85, 0.21, align="CENTER", bold=False, col="#4A4752")
        text(coll, f"+{inst.get('outfit_tris', 0):,} tris", x, 0.05, 0.24, align="CENTER", y=-3.2, bold=False,
             col="#4A4752")
    text(coll, "ROLE OUTFITS on the " + B.sp["title"].title(), -11.5, 10.2, 0.85)
    text(coll, "Modular pieces generated from body dims and parented to R15 segments, so they fit any species. "
               "No guns, kid-safe.", -11.5, 9.62, 0.3, bold=False, col="#4A4752")
    return insts, report



# ============================================================== main
def main():
    t0 = time.time()
    out = ARGS["out"]
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    build_stage()
    setup_render()
    keys = [k for k in ORDER if not ARGS["only"] or k in ARGS["only"]]
    builds = []
    for k in keys:
        t = time.time()
        B = build_species(k)
        # AO bake on a temporary rest-pose instance
        tmp = bpy.data.collections.new("_bake")
        scene.collection.children.link(tmp)
        inst = instantiate(B, tmp, "bake_" + k, "neutral")
        bake_ao(inst["objs"])
        for o in list(tmp.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(tmp)
        builds.append(B)
        print(f"[{k}] {sum(B.tris.values()):,} tris  ({time.time() - t:.1f}s)")
    report = {"species": {}, "roles": {}, "files": []}
    for B in builds:
        report["species"][B.key] = {"title": B.sp["title"], "nick": B.sp["nick"], "tris_total": sum(B.tris.values()),
                                    "tris_by_mesh": B.tris}
    if "sheets" in ARGS["boards"]:
        for B in builds:
            coll = bpy.data.collections.new("sheet_" + B.key)
            scene.collection.children.link(coll)
            board_species(B, coll)
            show_only(coll.name)
            set_stage(B.sp["colors"]["wall"], (0.0, 5.75), 24.0, (2560, 1440))
            p = os.path.join(out, f"concept_{B.key}.png")
            render(p)
            report["files"].append(p)
    if "lineup" in ARGS["boards"] and len(builds) > 1:
        coll = bpy.data.collections.new("lineup")
        scene.collection.children.link(coll)
        board_lineup(builds, coll)
        show_only("lineup")
        set_stage("#E4E8EE", (0.0, 5.3), 24.0, (2560, 1280))
        p = os.path.join(out, "lineup_species.png")
        render(p)
        report["files"].append(p)
    if "roles" in ARGS["boards"]:
        B = next((b for b in builds if b.key == OUTFIT_SPECIES), builds[0])
        coll = bpy.data.collections.new("roles")
        scene.collection.children.link(coll)
        insts, rr = board_roles(B, coll)
        show_only("roles")
        outfit_objs = [o for i in insts for o in i["objs"] if o.get("tag") in ("outfit", "prop")]
        bake_ao(outfit_objs)
        report["roles"] = {"species": B.key, "outfit_tris": rr}
        set_stage("#E9E4F2", (0.0, 5.3), 24.0, (2560, 1280))
        p = os.path.join(out, "roles_lineup.png")
        render(p)
        report["files"].append(p)
    vl = bpy.context.view_layer
    for lc in vl.layer_collection.children:
        lc.exclude = lc.name in ("_tmp",)
    blend = os.path.join(out, "character_concepts.blend")
    try:
        bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
        report["files"].append(blend)
    except Exception as e:  # noqa: BLE001
        print("save failed", e)
    with open(os.path.join(out, "character_concepts_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
