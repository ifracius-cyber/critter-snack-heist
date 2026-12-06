"""Crumbton GAMEPLAY PROPS KIT: Blender replacements for the graybox gameplay parts the Blender audit found
(docs/progress/BLENDER_AUDIT.md section 3). Stylized realism: cartoon proportions, sunny pastel art-deco snack town,
real-feeling surfaces. Original designs only, all-ages, no text baked into meshes (signs carry blank plates; Studio
puts the words on SurfaceGui plates listed in _Layout.json).

    blender --background --factory-startup --python build_gameplay_props.py -- --out <dir>
    python build_gameplay_props.py --dry-run        (tri counts, budgets, footprints; no Blender)

Flags (after --): --no-previews  --no-fail  --regen-textures  --only <family,...>  --bake-samples N  --cpu

Texture pipeline (owner rule 2026-12-06: full PBR, baked AO + curvature edge wear, hand-painted grime, real normal detail):
  1. Geometry is a face soup (build_building_kit.MB). Every face names a MeshPart group, a SOURCE surface and a tint.
  2. SOURCE surfaces are 31 tileable 512 px procedural PBR sets (oak planks, enamel, brick, canvas weave + stitching,
     brushed steel, bread crust, sugar glass...), box-projected in world studs (grain follows each face's long axis).
     They are bake inputs only and never ship.
  3. Per FAMILY (6 atlases: Bakery, Candy, Trucks, Interior, Swap, Exterior) all assets are unwrapped together (Smart UV
     + average scale + pack; undersides shrunk; small parts and glossy candy/plastic/glass share one swatch cell per
     material) into ONE shared atlas, Cycles-baked at 1024: Color (source x tint x colour variation x baked AO x
     curvature edge wear x grime/dust), tangent Normal (source normal + bevel-rounded edges), Roughness, Metalness.
     Shipped sizes (memory budget <= 45 MB, all 6 loaded): Color 1024, Normal 512, Roughness 256, Metalness 256 (not
     written when ~0 everywhere). One SurfaceAppearance per family, shared by every MeshPart in it, so placements instance.
  4. *_Glow MeshParts (lenses, oven embers, lamps) are not baked: Studio sets Material Neon, no SurfaceAppearance.

Conventions: 1 unit = 1 stud, Z up, origin bottom centre, front = Blender -Y (Roblox +Z at yaw 0), the footprint of the
graybox part it replaces, axis-aligned the same way. Exceptions (pivot = the graybox CFrame frame, Blender +Y = the frame's
LookVector, so place at the frame with no extra yaw): gp_pantry_*, gp_swap_cart_*, gp_crate_dock, gp_ranger_desk,
gp_tunnel_mouth, gp_night_light_head (pivot = lamp centre). See _Layout.json "placement" per asset.

Outputs (<out>/gameplay_props/): <asset>.fbx + <asset>_LOD1.fbx, gameplay_props_PartCentres.json, _Collision.json,
_Layout.json, gameplay_props_report.json, gameplay_props.blend, textures/gp_<family>_{Color,Normal,Roughness,Metalness}.png;
previews <out>/previews/gameplay_props.png (contact sheet) + gameplay_props_closeups.png (texture detail).
"""

import json
import math
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import build_building_kit as K  # noqa: E402
import hero_common as H  # noqa: E402
from build_building_kit import MB  # noqa: E402

NAME = "gameplay_props"
MESHPART_MAX_TRIS = 4000
BAKE_SIZE = 1024
MAP_SIZE = {"Color": 1024, "Normal": 512, "Roughness": 256, "Metalness": 256}   # shipped sizes (bake at 1024)
SRC_SIZE = 512


# =============================================================== source surfaces (bake inputs, tileable)
# name: (studs per tile, wear kind, directional grain)
SOURCES = {
    "oak": (4.0, "wood", True), "oak_planks": (4.0, "wood", True), "walnut": (4.0, "wood", True),
    "paint_wood": (4.0, "paint", True), "enamel": (3.0, "enamel", False), "steel": (2.0, "metal", True),
    "brass": (2.0, "metal", True), "iron": (2.0, "metal", False), "canvas": (1.5, "fabric", False),
    "burlap": (1.5, "fabric", False), "brick": (4.0, "stone", False), "tile_check": (4.0, "stone", False),
    "glass": (4.0, "none", False), "plastic": (3.0, "plastic", False), "marble": (6.0, "stone", False),
    "rubber": (2.0, "fabric", False), "sign": (4.0, "paint", True), "bread": (1.5, "food", False),
    "cookie": (1.5, "food", False), "sugar": (1.0, "food", False), "flour": (1.0, "food", False),
    "chocolate": (2.0, "food", False), "frosting": (1.0, "food", False), "chalk": (4.0, "paint", False),
    "grille": (1.0, "metal", False), "concrete": (4.0, "stone", False), "crumbs": (1.0, "food", False),
    "paper": (2.0, "fabric", True), "earth": (4.0, "stone", False), "stone": (4.0, "stone", False),
    "corrugated": (2.0, "enamel", True), "plaster": (4.0, "stone", False),
}
SMOOTH_SRC = {"bread", "cookie", "sugar", "flour", "frosting", "crumbs", "canvas", "burlap", "plastic", "chocolate"}
LOWDETAIL_SRC = {"plastic", "sugar", "glass", "frosting", "chocolate"}     # one shared swatch cell per material
TINTABLE = {"paint_wood", "enamel", "canvas", "plastic", "sugar", "frosting", "tile_check", "corrugated", "sign", "plaster"}
# wear kind -> (edge wear strength, wear colour (linear) or None = brighten base, AO floor, grime strength)
WEAR = {"wood": (0.55, None, 0.45, 0.8), "paint": (0.75, (0.62, 0.48, 0.34), 0.45, 0.8),
        "enamel": (0.7, (0.55, 0.56, 0.58), 0.45, 0.7), "metal": (0.6, None, 0.4, 0.6),
        "fabric": (0.25, None, 0.42, 0.6), "stone": (0.45, None, 0.4, 0.9), "plastic": (0.3, None, 0.5, 0.4),
        "food": (0.0, None, 0.6, 0.15), "none": (0.0, None, 0.65, 0.2)}

# pastel art-deco palette (sRGB hex)
C = dict(coral="#E8806A", mint="#8FD3BC", butter="#F4D27A", pink="#F4A6BE", sky="#8EC5E8", cream="#F3EAD8",
         cocoa="#6B4A3A", teal="#4BA3A0", cherry="#D9475B", lilac="#B8A2DE", ranger="#4C78B8", white="#F7F4EE",
         navy="#2F4A6E", gold="#E0B45A", red="#D24B45", leaf="#6FA857", orange="#F09A4A", choc="#7A4A32",
         lemon="#F6E27A", berry="#B04A7A", green_key="#4FB06A", purple_key="#8E5CC8", gold_key="#E8B93A",
         grey="#B8B4AC", charcoal="#45464A", peach="#F7BE98", rose="#E97A93", sage="#A9C7A0")


def _np():
    import numpy as np
    return np


def _src(name, s, seed):
    """One tileable source set at s px: col (sRGB 0..1), height, rough, metal, normal strength."""
    np = _np()
    X, Y = K._grid(s)
    one = np.ones_like(X)
    hx = lambda h: K._hex(h) * one[..., None]  # noqa: E731
    fine = K.pnoise(s, seed, beta=0.6, kmin=24)
    mid = K.pnoise(s, seed + 1, beta=1.4, kmin=2)
    ss, mix = K._ss, K._mix
    metal, tgt = 0.0 * one, 0.16

    def grain(base, dark, rings=9.0):
        warp = K.pnoise(s, seed + 2, beta=1.6, kmin=1, ax=8.0, ay=1.0)
        fg = K.pnoise(s, seed + 3, beta=0.5, kmin=20, ax=10.0, ay=1.0)
        g = np.sin((Y * rings + 0.9 * warp) * 2 * math.pi) * 0.5 + 0.5
        g = g ** 2.2
        c = mix(hx(base), hx(dark), g * 0.75 + 0.15 * (fg * 0.5 + 0.5))
        c = c * (1 + 0.05 * fg)[..., None]
        knot = ss(2.4, 3.0, K.pnoise(s, seed + 4, beta=1.2, kmin=3))
        c = mix(c, hx(dark) * 0.8, knot * 0.6)
        return c, 0.35 * g + 0.25 * fg - 0.4 * knot

    if name in ("oak", "walnut", "oak_planks"):
        base, dark = ("#C08A55", "#7E5130") if name != "walnut" else ("#7A4D33", "#3F2617")
        col, h = grain(base, dark, 7.0 if name == "walnut" else 9.0)
        rough = 0.62 + 0.08 * fine
        if name == "oak_planks":
            n = 4
            row = np.floor(Y * n)
            fy = Y * n - row
            rng = np.random.default_rng(seed)
            tone = (0.82 + 0.3 * rng.random(n))[row.astype(int) % n]
            off = rng.random(n)[row.astype(int) % n]
            fx = (X + off) % 1.0
            gap = ss(0.0, 0.05, np.minimum(fy, 1 - fy))
            joint = ss(0.0, 0.012, np.minimum(fx, 1 - fx))
            nail = ss(0.02, 0.012, np.sqrt(((fx - 0.03) * 4) ** 2 + (fy - 0.25) ** 2 * 0.2)) + \
                ss(0.02, 0.012, np.sqrt(((fx - 0.03) * 4) ** 2 + (fy - 0.75) ** 2 * 0.2))
            col = col * (tone * (0.35 + 0.65 * gap * joint))[..., None]
            col = mix(col, hx("#3A3A3C"), np.clip(nail, 0, 1))
            h = h + 1.2 * gap * joint - 0.3 * nail
            rough = rough * gap + 0.9 * (1 - gap)
    elif name == "paint_wood":
        col0, h0 = grain("#B89A78", "#8A6A4A")
        brush = K.pnoise(s, seed + 5, beta=0.9, kmin=6, ax=1.0, ay=14.0)
        paint = hx("#F4F1EA") * (0.97 + 0.025 * brush + 0.015 * fine)[..., None]
        chip = ss(2.0, 2.4, K.pnoise(s, seed + 6, beta=0.8, kmin=6))
        col = mix(paint, col0, chip * 0.85)
        h = 0.25 * h0 + 0.2 * brush - 0.6 * chip
        rough = 0.5 + 0.06 * brush + 0.3 * chip
    elif name in ("enamel", "corrugated"):
        peel = K.pnoise(s, seed + 5, beta=0.3, kmin=60)
        scr = ss(0.03, 0.0, np.abs(K.pnoise(s, seed + 6, beta=0.9, kmin=10, ax=1.0, ay=7.0))) * \
            ss(1.0, 2.0, K.pnoise(s, seed + 7, beta=1.0, kmin=3))
        col = hx("#F5F3EF") * (0.975 + 0.02 * mid + 0.01 * peel)[..., None]
        col = mix(col, hx("#D9D6D0"), scr * 0.6)
        h = 0.12 * peel - 0.4 * scr
        rough = 0.26 + 0.05 * mid + 0.25 * scr
        tgt = 0.06
        if name == "corrugated":
            wav = np.sin(Y * 2 * math.pi * 8)
            col = col * (0.93 + 0.07 * wav)[..., None]
            h = h + 2.0 * wav
            tgt = 0.35
    elif name in ("steel", "brass"):
        br = K.pnoise(s, seed + 2, beta=0.8, kmin=4, ax=1.0, ay=16.0)
        base = "#B9BEC3" if name == "steel" else "#C9A25E"
        col = hx(base) * (0.93 + 0.06 * br + 0.02 * fine)[..., None]
        if name == "brass":
            col = mix(col, hx("#7D6A40"), ss(1.2, 2.4, mid) * 0.45)
        metal, h = 0.95 * one, 0.25 * br
        rough = (0.3 if name == "steel" else 0.26) + 0.06 * br + 0.05 * ss(1.0, 2.0, mid)
    elif name == "iron":
        pit = ss(1.6, 2.4, K.pnoise(s, seed + 2, beta=0.3, kmin=40))
        col = hx("#3E4043") * (0.92 + 0.06 * mid + 0.04 * fine)[..., None]
        col = mix(col, hx("#7B4E33"), ss(1.4, 2.6, K.pnoise(s, seed + 3, beta=1.1, kmin=3)) * 0.35)
        metal, h, rough = 0.8 * one, -0.5 * pit + 0.15 * fine, 0.5 + 0.1 * pit
    elif name in ("canvas", "burlap", "rubber"):
        f = 64 if name == "canvas" else 36
        wx, wy = np.sin(X * 2 * math.pi * f), np.sin(Y * 2 * math.pi * f)
        weave = np.where((np.floor(X * f * 2) + np.floor(Y * f * 2)) % 2 == 0, wx, wy)
        if name == "canvas":
            col = hx("#F2EEE5") * (0.95 + 0.04 * weave + 0.03 * mid)[..., None]
            seam = ss(0.012, 0.004, np.abs(Y - 0.5))
            stitch = seam * (np.sin(X * 2 * math.pi * 40) > 0.2)
            col = mix(col, hx("#CFC8BA"), seam * 0.5 + stitch * 0.4)
            h, rough, tgt = 0.5 * weave + 1.0 * stitch - 0.6 * seam, 0.88 + 0.05 * fine, 0.22
        elif name == "burlap":
            col = hx("#B39A6C") * (0.9 + 0.12 * weave + 0.08 * mid + 0.04 * fine)[..., None]
            seam = ss(0.016, 0.006, np.abs(X - 0.5))
            stitch = seam * (np.sin(Y * 2 * math.pi * 24) > 0.0)
            col = mix(col, hx("#7C6646"), seam * 0.4)
            col = mix(col, hx("#E8DCC0"), stitch * 0.8)
            h, rough, tgt = 0.9 * weave + 1.4 * stitch - 0.8 * seam, 0.95 * one, 0.32
        else:
            col = hx("#2B2B2E") * (0.94 + 0.05 * fine + 0.03 * mid)[..., None]
            h, rough = 0.2 * weave * 0.2 + 0.3 * fine, 0.82 + 0.05 * fine
    elif name == "brick":
        rows, cols = 8, 4
        r = np.floor(Y * rows)
        fx = (X * cols + 0.5 * (r % 2)) % 1.0
        fy = Y * rows - r
        idx = (r * 7 + np.floor(X * cols + 0.5 * (r % 2))).astype(int) % 23
        rng = np.random.default_rng(seed)
        tone = (0.82 + 0.3 * rng.random(23))[idx]
        mort = ss(0.0, 0.07, np.minimum(fy, 1 - fy)) * ss(0.0, 0.035, np.minimum(fx, 1 - fx))
        col = hx("#B9634A") * (tone * (0.94 + 0.08 * fine))[..., None]
        col = mix(hx("#DCD2C2") * (0.95 + 0.05 * fine)[..., None], col, mort)
        col = mix(col, hx("#E7CDB4"), ss(1.4, 2.6, mid) * 0.18)
        h, rough, tgt = 1.0 * mort + 0.2 * fine, 0.82 * one, 0.3
    elif name == "tile_check":
        n = 8
        cx_, cy_ = np.floor(X * n), np.floor(Y * n)
        chk = ((cx_ + cy_) % 2).astype(np.float32)
        fx, fy = X * n - cx_, Y * n - cy_
        grout = ss(0.0, 0.05, np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)))
        col = mix(hx("#FAF7F0"), hx("#BFBCB6"), chk) * (0.97 + 0.03 * fine)[..., None]
        col = mix(hx("#A8A29A"), col, grout)
        h, rough, tgt = 0.8 * grout + 0.05 * fine, 0.22 + 0.55 * (1 - grout), 0.2
    elif name == "glass":
        col = mix(hx("#2E4A55"), hx("#9CC4D2"), Y ** 1.3)
        band = ss(0.07, 0.0, np.abs(((X * 0.9 + Y * 0.6) * 1.6) % 1.0 - 0.35))
        col = col + band[..., None] * 0.12
        h, rough, tgt = 0.0 * one, 0.05 + 0.05 * ss(0.5, 2.0, mid), 0.02
    elif name == "plastic":
        col = hx("#F6F4F0") * (0.98 + 0.02 * mid)[..., None]
        h, rough, tgt = 0.1 * fine, 0.2 + 0.04 * fine, 0.03
    elif name == "marble":
        v = np.abs(np.sin((X * 2.0 + Y * 1.4 + 0.9 * K.pnoise(s, seed + 2, beta=1.6, kmin=1)) * 2 * math.pi))
        vein = ss(0.1, 0.0, v)
        col = mix(hx("#F4F0EA"), hx("#A9998F"), vein * 0.7) * (0.98 + 0.02 * mid)[..., None]
        h, rough, tgt = -0.2 * vein, 0.12 + 0.05 * fine, 0.03
    elif name == "sign":
        g = K.pnoise(s, seed + 2, beta=0.9, kmin=3, ax=10.0, ay=1.0)
        col = hx("#F6EEDC") * (0.98 + 0.02 * g + 0.01 * fine)[..., None]
        h, rough, tgt = 0.15 * g, 0.55 * one, 0.04
    elif name in ("bread", "cookie", "crumbs"):
        crack = ss(0.07, 0.0, np.abs(K.pnoise(s, seed + 3, beta=1.2, kmin=4)))
        if name == "bread":
            col = mix(hx("#B06E2C"), hx("#DCA35C"), ss(-1.2, 1.2, mid))
            col = mix(col, hx("#F0D7A6"), crack * 0.7)
            dust = ss(1.8, 2.6, K.pnoise(s, seed + 4, beta=0.4, kmin=30))
            col = mix(col, hx("#F4EEE2"), dust * 0.7)
            h, rough = 0.5 * mid - 0.7 * crack + 0.3 * fine, 0.62 + 0.2 * dust
        elif name == "cookie":
            col = hx("#C98A4C") * (1 + 0.08 * mid + 0.06 * fine)[..., None]
            chips = ss(1.6, 2.3, K.pnoise(s, seed + 2, beta=0.9, kmin=8))
            col = mix(col, hx("#4A2C1E"), chips)
            col = mix(col, hx("#8E5730"), crack * 0.6)
            h, rough = 0.6 * chips - 0.6 * crack + 0.3 * mid, 0.75 - 0.25 * chips
        else:
            bits = K.pnoise(s, seed + 2, beta=0.2, kmin=30)
            col = mix(hx("#9C6434"), hx("#E2B171"), ss(-1.0, 1.4, bits + 0.5 * mid))
            col = mix(col, hx("#4A2C1E"), ss(1.9, 2.5, K.pnoise(s, seed + 5, beta=0.6, kmin=12)))
            h, rough, tgt = 1.0 * bits + 0.3 * mid, 0.8 * one, 0.4
    elif name == "sugar":
        cr = ss(1.9, 2.7, K.pnoise(s, seed + 2, beta=0.1, kmin=90))
        col = hx("#F4F1EC") * (0.97 + 0.03 * mid)[..., None]
        col = mix(col, hx("#FFFFFF"), cr * 0.8)
        h, rough, tgt = 0.4 * cr + 0.1 * mid, 0.14 + 0.2 * cr, 0.1
    elif name == "flour":
        puff = K.pnoise(s, seed + 2, beta=1.0, kmin=4)
        col = hx("#F3EFE6") * (0.97 + 0.03 * puff + 0.02 * fine)[..., None]
        h, rough, tgt = 0.4 * puff + 0.2 * fine, 0.95 * one, 0.12
    elif name == "chocolate":
        col = hx("#5A3524") * (0.95 + 0.06 * mid)[..., None]
        col = mix(col, hx("#7A4C33"), ss(1.5, 2.5, K.pnoise(s, seed + 2, beta=1.0, kmin=3)) * 0.3)
        h, rough, tgt = 0.15 * mid, 0.28 + 0.06 * fine, 0.05
    elif name == "frosting":
        sw = np.sin((X * 3 + 0.8 * mid) * 2 * math.pi)
        col = hx("#F8F5F0") * (0.97 + 0.03 * sw)[..., None]
        h, rough, tgt = 0.6 * sw + 0.2 * mid, 0.3 * one, 0.18
    elif name == "chalk":
        smudge = ss(0.8, 2.6, K.pnoise(s, seed + 3, beta=1.0, kmin=6, ax=1.0, ay=4.0))
        col = mix(hx("#26342E"), hx("#71837A"), smudge * 0.22) * (0.97 + 0.03 * fine)[..., None]
        h, rough, tgt = 0.1 * fine, 0.88 * one, 0.04
    elif name == "grille":
        n = 6
        fx, fy = (X * n) % 1.0, (Y * n) % 1.0
        hole = ss(0.3, 0.26, np.sqrt((fx - 0.5) ** 2 + (fy - 0.5) ** 2))
        col = mix(hx("#B4B8BC") * (0.95 + 0.04 * fine)[..., None], hx("#1C1D20"), hole)
        metal, h, rough, tgt = 0.9 * (1 - hole), -1.0 * hole, 0.35 + 0.4 * hole, 0.3
    elif name in ("concrete", "stone", "earth"):
        agg = ss(1.5, 2.4, K.pnoise(s, seed + 2, beta=0.3, kmin=40))
        if name == "stone":
            bx_, by_ = (X * 2) % 1.0, (Y * 4 + 0.5 * (np.floor(X * 2) % 2)) % 1.0
            joint = ss(0.0, 0.04, np.minimum(np.minimum(bx_, 1 - bx_), np.minimum(by_, 1 - by_) * 2))
            col = hx("#CDBFA5") * (0.93 + 0.06 * mid + 0.04 * fine - 0.1 * agg)[..., None]
            col = mix(hx("#9C9080"), col, joint)
            h, rough, tgt = 1.0 * joint + 0.25 * mid - 0.4 * agg, 0.85 * one, 0.3
        elif name == "earth":
            peb = ss(1.7, 2.3, K.pnoise(s, seed + 3, beta=0.4, kmin=16))
            col = hx("#5A4030") * (0.9 + 0.12 * mid + 0.05 * fine)[..., None]
            col = mix(col, hx("#9A8670"), peb * 0.7)
            h, rough, tgt = 0.6 * mid + 0.8 * peb, 0.95 * one, 0.35
        else:
            col = hx("#C4BDB1") * (0.95 + 0.05 * mid + 0.03 * fine - 0.08 * agg)[..., None]
            h, rough, tgt = 0.2 * fine - 0.4 * agg, 0.86 * one, 0.14
    elif name == "plaster":
        trowel = K.pnoise(s, seed + 2, beta=1.3, kmin=2)
        col = hx("#F3EEE4") * (0.965 + 0.025 * trowel + 0.015 * fine)[..., None]
        col = mix(col, hx("#D8CFC0"), ss(1.6, 2.6, mid) * 0.25)
        h, rough, tgt = 0.5 * trowel + 0.2 * fine, 0.78 + 0.06 * fine, 0.1
    elif name == "paper":
        fib = K.pnoise(s, seed + 2, beta=0.4, kmin=30, ax=1.0, ay=6.0)
        col = hx("#D7BE92") * (0.96 + 0.04 * fib + 0.03 * mid)[..., None]
        h, rough, tgt = 0.2 * fib, 0.85 * one, 0.06
    else:
        raise ValueError(name)
    return np.clip(col, 0, 1), h * one, np.clip(rough * one, 0, 1), np.clip(metal * one, 0, 1), tgt


# =============================================================== face families
def F(group, src, tint=None):
    """Face family: MeshPart group | source surface | tint hex ('' = none). Group 'Glow' = Neon, unbaked."""
    assert src in SOURCES or src == "glow", src
    if tint and tint in C:
        tint = C[tint]
    return "%s|%s|%s" % (group, src, tint or "")


def GLOW(tint="#FFD9A0", group="Glow"):
    return "%s|glow|%s" % (group, C.get(tint, tint))


def parse(fam):
    g, s, t = fam.split("|")
    return g, s, t


def groups(mb):
    out = {}
    for pts, fam, _ in mb.faces:
        g = parse(fam)[0]
        out[g] = out.get(g, 0) + len(pts) - 2
    return out


def src_uv(pts, src):
    """Box projection in studs / tile; directional sources run their grain (texture u) along the face's long axis."""
    tile = SOURCES[src][0]
    n = K._newell(pts)
    ax = max(range(3), key=lambda i: abs(n[i]))
    if ax == 2:
        uv = [(p[0], p[1]) for p in pts]
    elif ax == 0:
        sg = 1.0 if n[0] > 0 else -1.0
        uv = [(sg * p[1], p[2]) for p in pts]
    else:
        sg = -1.0 if n[1] > 0 else 1.0
        uv = [(sg * p[0], p[2]) for p in pts]
    if SOURCES[src][2]:
        eu = max(u for u, _ in uv) - min(u for u, _ in uv)
        ev = max(v for _, v in uv) - min(v for _, v in uv)
        if ev > eu * 1.15:
            uv = [(v, -u) for u, v in uv]
    return [(u / tile, v / tile) for u, v in uv]


# =============================================================== geometry helpers (pure Python)
def bx(b, x0, y0, z0, x1, y1, z1, fam, faces="-x+x-y+y+z"):
    b.box(x0, y0, z0, x1, y1, z1, fam, faces)


def cbox(b, x0, y0, z0, x1, y1, z1, c, fam, bottom=False, top=True, fams=None):
    """Chamfered box (45 deg chamfer c on every edge). bottom=False: flat open base sitting on the ground.
    fams = {'+x': fam, ...} per main face."""
    lo = [min(x0, x1), min(y0, y1), min(z0, z1)]
    hi = [max(x0, x1), max(y0, y1), max(z0, z1)]
    c = max(0.0, min(c, (hi[0] - lo[0]) * 0.45, (hi[1] - lo[1]) * 0.45, (hi[2] - lo[2]) * 0.45))
    ilo = [lo[0] + c, lo[1] + c, lo[2] + (c if bottom else 0.0)]
    ihi = [hi[0] - c, hi[1] - c, hi[2] - (c if top else 0.0)]
    fams = fams or {}

    def v(full, sg):
        return tuple((hi[i] if sg[i] > 0 else lo[i]) if i == full else (ihi[i] if sg[i] > 0 else ilo[i]) for i in range(3))

    def skip(sg):
        return (sg[2] < 0 and not bottom) or (sg[2] > 0 and not top)
    for a in range(3):
        for s in (-1, 1):
            sg0 = [0, 0, 0]
            sg0[a] = s
            if skip(sg0):
                continue
            o = [i for i in range(3) if i != a]
            pts = []
            for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                sg = [0, 0, 0]
                sg[a], sg[o[0]], sg[o[1]] = s, s1, s2
                pts.append(v(a, sg))
            key = ("+" if s > 0 else "-") + "xyz"[a]
            b.face(pts, fams.get(key, fam), None, tuple(sg0))
    if c <= 1e-6:
        return
    for a, bb in ((0, 1), (0, 2), (1, 2)):
        cc = 3 - a - bb
        for sa in (-1, 1):
            for sb in (-1, 1):
                sg0 = [0, 0, 0]
                sg0[a], sg0[bb] = sa, sb
                if skip(sg0):
                    continue
                if (a == 2 or bb == 2) and not top and (sg0[2] > 0):
                    continue
                q = []
                for sc in (-1, 1):
                    sg = list(sg0)
                    sg[cc] = sc
                    q.append((v(a, sg), v(bb, sg)))
                b.face([q[0][0], q[0][1], q[1][1], q[1][0]], fam, None, tuple(sg0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                sg = [sx, sy, sz]
                if skip(sg) or (sz < 0 and not bottom):
                    continue
                b.face([v(0, sg), v(1, sg), v(2, sg)], fam, None, tuple(sg))


def cyl(b, cx, cy, z0, z1, r, seg, fam, top=True, bottom=False, r1=None, bevel=0.0, cap=None):
    """Vertical cylinder (optional taper to r1, optional top bevel)."""
    r1 = r if r1 is None else r1
    if bevel > 0:
        prof = [(z0, r), (z1 - bevel, r1), (z1, max(r1 - bevel, 0.01))]
        lathe(b, cx, cy, prof, seg, fam, cap=top, cap_fam=cap)
    else:
        H.cyl_z(b, cx, cy, z0, z1, r, seg, fam, top=(cap or fam) if top else None, bottom=fam if bottom else None, r1=r1, st=False)


def lathe(b, cx, cy, prof, seg, fam, cap=True, cap_fam=None, fams=None):
    """Surface of revolution from [(z, r)] bottom -> top; fams = per-segment family list."""
    n = len(prof)
    for j in range(n - 1):
        (za, ra), (zb, rb) = prof[j], prof[j + 1]
        fm = fams[j] if fams else fam
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            pts = [(cx + ra * math.cos(a0), cy + ra * math.sin(a0), za), (cx + ra * math.cos(a1), cy + ra * math.sin(a1), za),
                   (cx + rb * math.cos(a1), cy + rb * math.sin(a1), zb), (cx + rb * math.cos(a0), cy + rb * math.sin(a0), zb)]
            am = (a0 + a1) / 2
            dz = zb - za
            nz = (ra - rb) / dz if abs(dz) > 1e-6 else (1.0 if rb < ra else -1.0)
            want = (math.cos(am), math.sin(am), nz) if abs(dz) > 1e-6 else (0, 0, 1 if rb < ra else -1)
            if rb < 1e-6:
                b.face(pts[:3], fm, None, want)
            elif ra < 1e-6:
                b.face([pts[0], pts[2], pts[3]], fm, None, want)
            else:
                b.face(pts, fm, None, want)
    if cap and prof[-1][1] > 1e-6:
        z, r = prof[-1]
        b.face([(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)],
               cap_fam or fam, None, (0, 0, 1))


def sphere(b, cx, cy, cz, rx, ry, rz, seg, rings, fam, z_min=None):
    H.sphere(b, cx, cy, cz, rx, ry, rz, seg, rings, fam, st=False, z_min=z_min)


def xform(mb, yaw=0.0, tilt=0.0, roll=0.0, origin=(0, 0, 0)):
    """Rotate about X (tilt), then Y (roll), then Z (yaw), degrees; then translate."""
    out = MB()
    ct, st_ = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for pts, fam, uv in mb.faces:
        new = []
        for x, y, z in pts:
            y, z = y * ct - z * st_, y * st_ + z * ct
            x, z = x * cr + z * sr, -x * sr + z * cr
            x, y = x * cy_ - y * sy_, x * sy_ + y * cy_
            new.append((x + origin[0], y + origin[1], z + origin[2]))
        out.faces.append((new, fam, uv))
    return out


def put(b, sub, yaw=0.0, tilt=0.0, roll=0.0, at=(0, 0, 0)):
    b.faces += xform(sub, yaw, tilt, roll, at).faces


def rod(b, p0, p1, r, sides, fam, caps=True):
    """Cylinder between two 3D points (any axis)."""
    H.tube(b, [p0, p1], r, sides, fam, closed=False, st=False)
    if caps:
        for a, c in ((p0, p1), (p1, p0)):
            d = K._norm(K._sub(a, c))
            up = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
            u = K._norm(K._cross(d, up))
            w = K._cross(d, u)
            pts = [(a[0] + r * (math.cos(2 * math.pi * k / sides) * u[0] + math.sin(2 * math.pi * k / sides) * w[0]),
                    a[1] + r * (math.cos(2 * math.pi * k / sides) * u[1] + math.sin(2 * math.pi * k / sides) * w[1]),
                    a[2] + r * (math.cos(2 * math.pi * k / sides) * u[2] + math.sin(2 * math.pi * k / sides) * w[2]))
                   for k in range(sides)]
            b.face(pts, fam, None, d)


def disc_y(b, cx, cy, cz, r, t, seg, fam, rim=None):
    """Disc facing -Y (front) / +Y, thickness t centred on cy."""
    sub = MB()
    cyl(sub, 0, 0, -t / 2, t / 2, r, seg, rim or fam, top=True, bottom=True, cap=fam)
    put(b, sub, tilt=90, at=(cx, cy, cz))


def pillow(b, cx, cy, cz, sx, sy, sz, fam, seg=10, rings=6, e=0.35, seed=0, sag=0.0):
    """Superellipsoid (boxy pillow / sack / loaf) with gentle lumps; sag pulls the top centre down."""
    rng = random.Random(seed)
    ph = [rng.uniform(0, 6.28) for _ in range(4)]

    def sgn_pow(v, p):
        return math.copysign(abs(v) ** p, v)

    def pt(i, k):
        th = -math.pi / 2 + math.pi * k / rings
        fi = 2 * math.pi * i / seg
        x = sgn_pow(math.cos(th), e) * sgn_pow(math.cos(fi), e)
        y = sgn_pow(math.cos(th), e) * sgn_pow(math.sin(fi), e)
        z = sgn_pow(math.sin(th), e)
        lump = 1.0 + 0.05 * math.sin(3 * fi + ph[0]) * math.cos(th) + 0.04 * math.sin(2 * th + ph[1])
        zz = z * sz / 2 * lump
        if sag and z > 0:
            zz -= sag * (1 - min(1.0, (x * x + y * y))) * z
        return (cx + x * sx / 2 * lump, cy + y * sy / 2 * lump, cz + zz)
    for k in range(rings):
        for i in range(seg):
            a, b2, c, d = pt(i, k), pt(i + 1, k), pt(i + 1, k + 1), pt(i, k + 1)
            mid = ((a[0] + c[0]) / 2 - cx, (a[1] + c[1]) / 2 - cy, (a[2] + c[2]) / 2 - cz)
            if k == 0:
                b.face([a, c, d], fam, None, mid)
            elif k == rings - 1:
                b.face([a, b2, c], fam, None, mid)
            else:
                b.face([a, b2, c, d], fam, None, mid)


def plate(b, x0, x1, z0, z1, y, fam, t=0.12, c=0.04, facing=-1):
    """Thin chamfered board in the XZ plane whose face is at y (facing -Y by default)."""
    if facing < 0:
        cbox(b, x0, y, z0, x1, y + t, z1, c, fam, bottom=True)
    else:
        cbox(b, x0, y - t, z0, x1, y, z1, c, fam, bottom=True)


def stripes_x(b, x0, x1, n, fn, fams):
    """Split [x0, x1] into n stripes; fn(b, xa, xb, fam) builds each with alternating fams."""
    w = (x1 - x0) / n
    for i in range(n):
        fn(b, x0 + i * w, x0 + (i + 1) * w, fams[i % len(fams)])


def awning(b, x0, x1, y_back, y_front, z_back, z_front, n, fams, valance=0.5, arch=0.25, scallops=True, seg=3):
    """Striped canvas awning sloping from the back (y_back, z_back) to the front edge, gently arched across the
    depth, scalloped valance hanging from the front edge. Stripes run front-to-back (along Y)."""
    w = (x1 - x0) / n
    for i in range(n):
        fam = fams[i % len(fams)]
        xa, xb = x0 + i * w, x0 + (i + 1) * w
        prev = None
        for k in range(seg + 1):
            t = k / float(seg)
            y = y_back + (y_front - y_back) * t
            z = z_back + (z_front - z_back) * t + arch * math.sin(math.pi * t)
            if prev:
                b.face([(xa, prev[0], prev[1]), (xb, prev[0], prev[1]), (xb, y, z), (xa, y, z)], fam, None, (0, 0, 1))
                b.face([(xa, prev[0], prev[1] - 0.06), (xa, y, z - 0.06), (xb, y, z - 0.06), (xb, prev[0], prev[1] - 0.06)],
                       fam, None, (0, 0, -1))
            prev = (y, z)
        yf, zf = y_front, z_front
        sgn = -1 if y_front < y_back else 1
        if scallops:
            m = 4
            pts = [(xa, yf, zf), (xb, yf, zf)]
            for kk in range(m + 1):
                xx = xb - (xb - xa) * kk / m
                pts.append((xx, yf, zf - valance + 0.18 * math.sin(math.pi * kk / m)))
            b.face(pts, fam, None, (0, sgn, 0))
            b.face(pts[::-1], fam, None, (0, -sgn, 0))
        else:
            b.face([(xa, yf, zf), (xb, yf, zf), (xb, yf, zf - valance), (xa, yf, zf - valance)], fam, None, (0, sgn, 0))


def slats_between(b, x0, x1, y0, y1, z0, z1, n, gap, fam, along="x", c=0.03):
    """n parallel boards filling a rectangle with gaps (along = board length axis)."""
    if along == "x":
        w = ((y1 - y0) - gap * (n - 1)) / n
        for i in range(n):
            ya = y0 + i * (w + gap)
            cbox(b, x0, ya, z0, x1, ya + w, z1, c, fam, bottom=True)
    else:
        w = ((x1 - x0) - gap * (n - 1)) / n
        for i in range(n):
            xa = x0 + i * (w + gap)
            cbox(b, xa, y0, z0, xa + w, y1, z1, c, fam, bottom=True)


def legs4(b, x0, y0, x1, y1, z0, z1, t, fam, c=0.03):
    for x in (x0, x1 - t):
        for y in (y0, y1 - t):
            cbox(b, x, y, z0, x + t, y + t, z1, c, fam)


def caster(b, x, y, fam_wheel, fam_fork, r=0.28):
    disc_y(b, x, y, r, r, 0.18, 8, fam_wheel)
    bx(b, x - 0.08, y - 0.14, r, x + 0.08, y + 0.14, 2 * r + 0.12, fam_fork)


def loaf(b, kind, x, y, z, s, fam, rng, yaw=0.0, lod=0):
    """Bread on a surface at z: baguette / boule / tin loaf / roll. s = size scale."""
    sub = MB()
    seg, rings = (10, 6) if lod == 0 else (6, 4)
    if kind == "baguette":
        sphere(sub, 0, 0, 0.22 * s, 1.6 * s, 0.26 * s, 0.24 * s, seg, rings, fam)
    elif kind == "boule":
        sphere(sub, 0, 0, 0.0, 0.62 * s, 0.62 * s, 0.52 * s, seg, rings, fam, z_min=0.0)
    elif kind == "tin":
        cbox(sub, -0.55 * s, -0.32 * s, 0, 0.55 * s, 0.32 * s, 0.42 * s, 0.06 * s, fam)
        pillow(sub, 0, 0, 0.42 * s, 1.12 * s, 0.66 * s, 0.4 * s, fam, seg=8, rings=4, e=0.5, seed=rng.randint(0, 99))
    else:  # roll
        sphere(sub, 0, 0, 0.0, 0.3 * s, 0.3 * s, 0.24 * s, max(6, seg - 2), max(4, rings - 1), fam, z_min=0.0)
    put(b, sub, yaw=yaw, at=(x, y, z))


# =============================================================== 1. heist zone interiors
B = "Body"
CANDY_T = ["cherry", "lemon", "mint", "sky", "lilac", "orange", "pink", "leaf", "berry", "white"]


def gp_bakery_oven():
    """Three-deck bakery oven, mint enamel with steel doors, brass handles, ember-lit windows. 10 x 10 x 6."""
    b, rng = MB(), random.Random(11)
    body, cream, steel, brass = F(B, "enamel", "mint"), F(B, "enamel", "cream"), F(B, "steel"), F(B, "brass")
    for x in (-4.7, 4.3):
        for y in (-2.7, 2.3):
            cbox(b, x, y, 0.12, x + 0.4, y + 0.4, 2.05, 0.05, steel)
            cyl(b, x + 0.2, y + 0.2, 0, 0.14, 0.3, 8, F(B, "rubber"))
    cbox(b, -4.85, -2.85, 0.6, 4.85, 2.85, 0.78, 0.04, steel, bottom=True)
    for i, x in enumerate((-3.1, 0.0, 3.1)):
        cbox(b, x - 1.3, -2.3, 0.78, x + 1.3, 2.3, 0.9, 0.03, steel, bottom=True)
        for k in range(3):
            for j in range(2):
                loaf(b, "roll" if i != 1 else "boule", x - 0.75 + 0.75 * k, -1.2 + 2.2 * j, 0.9, 1.4 if i != 1 else 0.7,
                     F(B, "bread"), rng, yaw=rng.uniform(0, 90), lod=1)
    cbox(b, -5, -3, 2.0, 5, 3, 9.3, 0.3, body)
    cbox(b, -5.12, -3.12, 2.0, 5.12, 3.12, 2.45, 0.08, cream)
    cbox(b, -5.18, -3.18, 9.15, 5.18, 3.18, 9.6, 0.12, cream, bottom=True)
    cbox(b, -4.4, -2.4, 9.6, 4.4, 2.4, 9.9, 0.08, body)
    for sx in (-1, 1):
        for y in (-1.6, 0.0, 1.6):
            bx(b, min(sx * 5.0, sx * 5.1), y - 0.09, 2.7, max(sx * 5.0, sx * 5.1), y + 0.09, 8.9, steel, "-x+x-y+y+z-z")
    cyl(b, 3.0, 1.6, 9.9, 11.5, 0.42, 10, steel, top=False)
    cyl(b, 3.0, 1.6, 11.5, 11.8, 0.62, 10, steel, bevel=0.08)
    for z0 in (2.75, 5.0, 7.25):
        zt = z0 + 1.9
        cbox(b, -4.55, -3.3, z0, 3.25, -2.95, zt, 0.1, steel, bottom=True)
        b.rect_y(-3.31, -3.7, 2.4, z0 + 0.5, zt - 0.4, -1, F(B, "glass"))
        b.rect_y(-3.315, -3.6, 2.3, z0 + 0.55, z0 + 0.78, -1, GLOW("#FF9A4A"))
        for x in (-3.6, 2.4):
            rod(b, (x, -3.32, zt - 0.25), (x, -3.62, zt - 0.25), 0.06, 6, brass)
        rod(b, (-3.75, -3.66, zt - 0.25), (2.55, -3.66, zt - 0.25), 0.1, 8, brass)
        for dz in (0.55, 1.3):
            disc_y(b, 4.1, -3.08, z0 + dz, 0.3, 0.18, 10, F(B, "plastic", "charcoal"), rim=brass)
        bx(b, 3.9, -3.1, z0 + 1.7, 4.3, -3.02, z0 + 1.82, GLOW("#FF5A3A"), "-y+z-x+x")
    cbox(b, -1.6, -3.36, 9.62, 1.6, -3.18, 9.88, 0.04, brass, bottom=True)
    return b


def gp_bakery_bread_rack():
    """Rolling speed rack of fresh bread: 5 grille shelves, baguettes, boules, tin loaves, rolls. 3 x 9 x 16."""
    b, rng = MB(), random.Random(12)
    steel, bread = F(B, "steel"), F(B, "bread")
    for x in (-1.45, 1.15):
        for y in (-7.95, -0.15, 7.65):
            cbox(b, x, y, 0.65, x + 0.3, y + 0.3, 8.6, 0.05, steel)
    for x in (-1.3, 1.3):
        for y in (-7.8, 7.8):
            caster(b, x, y, F(B, "rubber"), steel)
    for i, z in enumerate((1.0, 2.6, 4.2, 5.8, 7.4)):
        bx(b, -1.4, -7.9, z - 0.06, 1.4, 7.9, z, F(B, "grille"), "+z-z")
        for y in (-7.95, 7.95):
            rod(b, (-1.45, y, z + 0.05), (1.45, y, z + 0.05), 0.06, 6, steel)
        for x in (-1.45, 1.45):
            rod(b, (x, -7.95, z + 0.05), (x, 7.95, z + 0.05), 0.06, 6, steel)
        kind = ("baguette", "boule", "tin", "roll", "baguette")[i]
        if kind == "baguette":
            for k in range(9):
                loaf(b, kind, rng.uniform(-0.1, 0.1), -7.0 + k * 1.75 + rng.uniform(-0.2, 0.2), z, 0.82, bread, rng,
                     yaw=rng.uniform(-6, 6), lod=0)
        elif kind == "boule":
            for k in range(6):
                for x in (-0.68, 0.68):
                    loaf(b, kind, x, -6.6 + k * 2.6 + rng.uniform(-0.2, 0.2), z, 0.95, bread, rng, lod=0)
        elif kind == "tin":
            for k in range(6):
                for x in (-0.7, 0.7):
                    loaf(b, kind, x, -6.5 + k * 2.6, z, 0.95, bread, rng, yaw=90 + rng.uniform(-5, 5), lod=0)
        else:
            for k in range(10):
                for x in (-0.85, 0.0, 0.85):
                    if rng.random() < 0.85:
                        loaf(b, kind, x + rng.uniform(-0.1, 0.1), -7.2 + k * 1.6, z, 1.2, bread, rng, lod=0)
    cbox(b, -1.5, -8.0, 8.6, 1.5, 8.0, 8.95, 0.08, F(B, "paint_wood", "butter"), bottom=True)
    return b


def gp_bakery_flour_sacks():
    """Flour and sugar sacks stacked on a wooden pallet, tied tops, a scoop, a little flour spill. 6 x 3 x 8."""
    b, rng = MB(), random.Random(13)
    for x in (-2.6, -0.2, 2.2):
        cbox(b, x, -3.95, 0, x + 0.45, 3.95, 0.32, 0.03, F(B, "oak"))
    slats_between(b, -3.0, 3.0, -4.0, 4.0, 0.32, 0.45, 7, 0.18, F(B, "oak"), along="y")
    kinds = [F(B, "canvas", "cream"), F(B, "burlap"), F(B, "canvas", "#F4E4D0")]
    for i, y in enumerate((-2.65, 0.0, 2.65)):
        for j, x in enumerate((-1.48, 1.48)):
            pillow(b, x + rng.uniform(-0.08, 0.08), y, 1.0, 2.85, 2.55, 1.1, kinds[(i + j) % 3], seg=12, rings=6, e=0.32,
                   seed=i * 3 + j, sag=0.08)
    for k, (x, y, yaw) in enumerate(((-0.75, -1.3, 8), (0.8, 1.35, -6))):
        sub = MB()
        pillow(sub, 0, 0, 0, 2.8, 2.5, 1.0, kinds[k], seg=12, rings=6, e=0.32, seed=20 + k, sag=0.06)
        put(b, sub, yaw=yaw, at=(x, y, 2.05))
    for x, y in ((-2.05, -1.3), (2.15, 1.35)):
        cyl(b, x, y, 1.9, 2.4, 0.16, 6, F(B, "burlap"), r1=0.24)
        sphere(b, x, y, 2.45, 0.2, 0.2, 0.12, 6, 4, F(B, "burlap"))
    cbox(b, -0.2, -2.3, 2.5, 0.7, -1.8, 2.58, 0.02, F(B, "steel"), bottom=True)
    rod(b, (0.7, -2.05, 2.55), (1.4, -2.05, 2.7), 0.06, 6, F(B, "oak"))
    sphere(b, -2.2, -3.6, 0.45, 0.8, 0.35, 0.08, 10, 4, F(B, "flour"), z_min=0.45)
    return b


def _counter_base(b, x0, x1, d, h, front, accent, top_src=("marble", None), flutes=5.0):
    """Shop counter: walnut kick, painted carcass with fluted art-deco pilasters, raised panels with brass trim, top slab.
    front = -Y. Returns the top height."""
    walnut, brass = F(B, "walnut"), F(B, "brass")
    hd = d / 2.0
    cbox(b, x0 + 0.15, -hd + 0.25, 0, x1 - 0.15, hd - 0.1, 0.42, 0.05, walnut)
    cbox(b, x0 + 0.05, -hd + 0.1, 0.42, x1 - 0.05, hd - 0.05, h - 0.36, 0.07, front)
    n = max(1, int(round((x1 - x0) / flutes)))
    w = (x1 - x0) / n
    for i in range(n + 1):
        xc = x0 + i * w
        xa, xb = max(x0, xc - 0.32), min(x1, xc + 0.32)
        cbox(b, xa, -hd - 0.06, 0.42, xb, -hd + 0.2, h - 0.36, 0.05, accent)
        for f in (-0.16, 0.0, 0.16):
            if xa + 0.05 < xc + f < xb - 0.05:
                bx(b, xc + f - 0.035, -hd - 0.1, 0.6, xc + f + 0.035, -hd - 0.04, h - 0.6, F(B, "enamel", "cream"), "-y-x+x+z-z")
    for i in range(n):
        xa, xb = x0 + i * w + 0.55, x0 + (i + 1) * w - 0.55
        cbox(b, xa, -hd - 0.02, 0.85, xb, -hd + 0.15, h - 0.8, 0.06, front, bottom=True)
        for z in (0.8, h - 0.85):
            bx(b, xa - 0.05, -hd - 0.05, z, xb + 0.05, -hd + 0.1, z + 0.05, brass, "-y+z-z-x+x")
    cbox(b, x0 - 0.2, -hd - 0.25, h - 0.36, x1 + 0.2, hd + 0.1, h, 0.06, F(B, top_src[0], top_src[1]))
    bx(b, x0 - 0.05, -hd - 0.27, h - 0.5, x1 + 0.05, -hd - 0.1, h - 0.36, brass, "-y-z")
    return h


def _bell(b, x, y, h):
    cyl(b, x, y, h, h + 0.08, 0.45, 10, F(B, "walnut"))
    lathe(b, x, y, [(h + 0.08, 0.38), (h + 0.3, 0.34), (h + 0.45, 0.18), (h + 0.5, 0.0)], 10, F(B, "brass"))


def gp_bakery_counter():
    """Butterbun bakery counter 30 x 3.5 x 4: cream carcass, mint fluted pilasters, marble top; snack spawns stay clear at
    x -10, 0, 10. Decor: frosted cake on a stand, bread basket, service bell, cookie tray."""
    b, rng = MB(), random.Random(14)
    h = _counter_base(b, -15, 15, 4.0, 3.5, F(B, "paint_wood", "cream"), F(B, "paint_wood", "mint"))
    cyl(b, -13.4, 0.2, h, h + 0.12, 0.85, 12, F(B, "brass"), bevel=0.03)
    cyl(b, -13.4, 0.2, h + 0.12, h + 0.9, 0.12, 8, F(B, "brass"))
    cyl(b, -13.4, 0.2, h + 0.9, h + 1.0, 1.05, 14, F(B, "plastic", "cream"), bevel=0.03)
    cyl(b, -13.4, 0.2, h + 1.0, h + 1.75, 0.9, 14, F(B, "frosting", "pink"), bevel=0.12, cap=F(B, "frosting", "cream"))
    for k in range(8):
        a = k * math.pi / 4
        sphere(b, -13.4 + 0.65 * math.cos(a), 0.2 + 0.65 * math.sin(a), h + 1.8, 0.12, 0.12, 0.12, 6, 4, F(B, "sugar", "cherry"))
    lathe(b, 5.0, 0.4, [(h, 0.7), (h + 0.15, 0.95), (h + 0.55, 1.05)], 12, F(B, "burlap"), cap=False)
    for k in range(5):
        loaf(b, "roll", 5.0 + 0.45 * math.cos(k * 1.25), 0.4 + 0.45 * math.sin(k * 1.25), h + 0.25, 1.2, F(B, "bread"), rng)
    loaf(b, "boule", 5.0, 0.4, h + 0.35, 0.8, F(B, "bread"), rng)
    _bell(b, 13.6, 0.5, h)
    cbox(b, -6.2, -0.6, h, -3.8, 1.0, h + 0.1, 0.03, F(B, "steel"), bottom=True)
    for k in range(6):
        cyl(b, -5.6 + (k % 3) * 0.8, -0.15 + (k // 3) * 0.8, h + 0.1, h + 0.22, 0.36, 10, F(B, "cookie"))
    return b


def _island(b, rng, theme):
    """Display island 14 x 4 x 10; snack spawns at x +-4 on the centre line stay clear."""
    body = F(B, "paint_wood", "butter" if theme == "bakery" else "pink")
    acc = F(B, "paint_wood", "mint" if theme == "bakery" else "lilac")
    walnut, brass = F(B, "walnut"), F(B, "brass")
    cbox(b, -6.6, -4.6, 0, 6.6, 4.6, 0.4, 0.05, walnut)
    cbox(b, -6.75, -4.75, 0.4, 6.75, 4.75, 3.6, 0.35, body)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cbox(b, sx * 6.75 - 0.35, sy * 4.75 - 0.35, 0.4, sx * 6.75 + 0.35, sy * 4.75 + 0.35, 3.6, 0.12, acc)
    for sy in (-1, 1):
        for xa in (-5.6, -1.1, 3.4):
            cbox(b, xa, sy * 4.75 - 0.1, 1.0, xa + 2.2, sy * 4.75 + 0.1, 3.0, 0.06, acc, bottom=True)
    cbox(b, -7.0, -5.0, 3.6, 7.0, 5.0, 4.0, 0.08, F(B, "marble"))
    h = 4.0
    if theme == "bakery":
        for k, (r, z) in enumerate(((1.6, h), (1.15, h + 1.3), (0.75, h + 2.5))):
            cyl(b, 0, 0, z, z + 0.08, r, 16, F(B, "plastic", "cream"), bevel=0.02)
            if k < 2:
                cyl(b, 0, 0, z + 0.08, z + 1.3, 0.08, 6, brass, top=False)
                m = int(4 + 3 * r)
                for i in range(m):
                    a = 2 * math.pi * i / m
                    loaf(b, "roll" if k == 0 else "boule", 0.95 * r * math.cos(a), 0.95 * r * math.sin(a), z + 0.08,
                         1.1 if k == 0 else 0.45, F(B, "bread"), rng, lod=1)
        cyl(b, 0, 0, h + 2.58, h + 3.0, 0.55, 12, F(B, "frosting", "pink"), bevel=0.1, cap=F(B, "frosting"))
        sphere(b, 0, 0, h + 3.12, 0.13, 0.13, 0.13, 6, 4, F(B, "sugar", "cherry"))
        for sx, sy in ((-5.6, -3.6), (5.6, -3.6), (-5.6, 3.6), (5.6, 3.6)):
            lathe(b, sx, sy, [(h, 0.6), (h + 0.1, 0.85), (h + 0.45, 0.95)], 10, F(B, "burlap"), cap=False)
            for k in range(3):
                loaf(b, "baguette", sx + rng.uniform(-0.2, 0.2), sy - 0.3 + 0.3 * k, h + 0.3, 0.55, F(B, "bread"), rng,
                     yaw=70 + rng.uniform(-15, 15), lod=1)
    else:
        lathe(b, 0, 0, [(h, 1.3), (h + 0.3, 1.45), (h + 2.6, 1.45), (h + 3.0, 1.1), (h + 3.15, 1.15)], 14, F(B, "glass"),
              cap=False)
        pillow(b, 0, 0, h + 1.4, 2.6, 2.6, 2.4, F(B, "sugar", "pink"), seg=12, rings=6, e=0.7, seed=3)
        for i in range(14):
            a, zz = rng.uniform(0, 6.28), rng.uniform(h + 0.6, h + 2.6)
            sphere(b, 1.42 * math.cos(a), 1.42 * math.sin(a), zz, 0.22, 0.22, 0.22, 6, 4,
                   F(B, "sugar", rng.choice(["cherry", "lemon", "mint", "sky", "lilac", "orange"])))
        cyl(b, 0, 0, h + 3.15, h + 3.4, 1.25, 14, F(B, "brass"), bevel=0.05)
        sphere(b, 0, 0, h + 3.55, 0.25, 0.25, 0.22, 8, 5, F(B, "brass"))
        for sx, sy in ((-5.6, -3.6), (5.6, -3.6), (-5.6, 3.6), (5.6, 3.6)):
            lathe(b, sx, sy, [(h, 0.55), (h + 1.3, 0.6), (h + 1.45, 0.45)], 10, F(B, "glass"), cap=True,
                  cap_fam=F(B, "sugar", rng.choice(["cherry", "lemon", "mint", "sky"])))
            cyl(b, sx, sy, h + 1.45, h + 1.65, 0.5, 10, F(B, "plastic", "coral"), bevel=0.05)


def gp_bakery_display_island():
    b, rng = MB(), random.Random(15)
    _island(b, rng, "bakery")
    return b


def gp_candy_display_island():
    b, rng = MB(), random.Random(16)
    _island(b, rng, "candy")
    return b


def _candy_bins(sx, sy):
    """Bulk candy bin cabinet sx x 3 x sy: walnut base, pink cabinet, slanted clear bin fronts, candy mounds (top ~3)."""
    b, rng = MB(), random.Random(int(sx * 10 + sy))
    hx_, hy_ = sx / 2.0, sy / 2.0
    cbox(b, -hx_ + 0.1, -hy_ + 0.1, 0, hx_ - 0.1, hy_ - 0.1, 0.3, 0.04, F(B, "walnut"))
    cbox(b, -hx_, -hy_, 0.3, hx_, hy_, 2.25, 0.12, F(B, "paint_wood", "pink"))
    along_x = sx >= sy
    L, D = (sx, hy_) if along_x else (sy, hx_)
    n = max(2, int(round(L / 2.0)))
    w = L / n
    for side in (-1, 1):
        for i in range(n):
            a0, a1 = -L / 2 + i * w + 0.08, -L / 2 + (i + 1) * w - 0.08
            d0, d1 = (0.06, D - 0.1) if side > 0 else (-(D - 0.1), -0.06)
            x0, x1, y0, y1 = (a0, a1, d0, d1) if along_x else (d0, d1, a0, a1)
            cbox(b, x0, y0, 2.25, x1, y1, 2.62, 0.05, F(B, "paint_wood", "cream"), bottom=True)
            tint = CANDY_T[(i * 2 + (side > 0)) % len(CANDY_T)]
            pillow(b, (x0 + x1) / 2, (y0 + y1) / 2, 2.62, (x1 - x0) * 0.98, (y1 - y0) * 0.98, 0.7 + rng.uniform(0, 0.25),
                   F(B, "sugar", tint), seg=8, rings=4, e=0.45, seed=i + side)
            for k in range(4):
                H.octa(b, rng.uniform(x0 + 0.3, x1 - 0.3), rng.uniform(y0 + 0.3, y1 - 0.3), 2.95, 0.2, 0.2, 0.13, F(B, "sugar", tint))
            if along_x:
                ye, sgn = (y0, -1) if side < 0 else (y1, 1)
                b.face([(x0, ye, 2.2), (x1, ye, 2.2), (x1, ye + sgn * 0.12, 2.95), (x0, ye + sgn * 0.12, 2.95)], F(B, "glass"),
                       None, (0, sgn, 0.3))
                yy = -hy_ if side < 0 else hy_
                bx(b, (x0 + x1) / 2 - 0.45, min(yy, yy + sgn * 0.08), 1.55, (x0 + x1) / 2 + 0.45, max(yy, yy + sgn * 0.08), 1.95,
                   F(B, "brass"), "-y+y+z-z-x+x")
            else:
                xe, sgn = (x0, -1) if side < 0 else (x1, 1)
                b.face([(xe, y0, 2.2), (xe, y1, 2.2), (xe + sgn * 0.12, y1, 2.95), (xe + sgn * 0.12, y0, 2.95)], F(B, "glass"),
                       None, (sgn, 0, 0.3))
                xx = -hx_ if side < 0 else hx_
                bx(b, min(xx, xx + sgn * 0.08), (y0 + y1) / 2 - 0.45, 1.55, max(xx, xx + sgn * 0.08), (y0 + y1) / 2 + 0.45, 1.95,
                   F(B, "brass"), "-x+x+z-z-y+y")
    sub = MB()
    rod(sub, (0, 0, 0), (0, 0, 0.9), 0.05, 6, F(B, "steel"))
    cbox(sub, -0.18, -0.35, -0.05, 0.18, 0.15, 0.25, 0.04, F(B, "steel"), bottom=True)
    put(b, sub, roll=-70, at=(hx_ - 0.7, -hy_ + 0.7, 2.95))
    return b


def gp_candy_bin_wide():
    return _candy_bins(8.0, 5.0)


def gp_candy_bin_long():
    return _candy_bins(5.0, 10.0)


def gp_gumball_tower():
    """Giant gumball machine (12 dia x 12): cherry enamel pedestal, brass cage globe packed with gumballs, crank, chute."""
    b, rng = MB(), random.Random(17)
    red, brass, cream = F(B, "enamel", "cherry"), F(B, "brass"), F(B, "enamel", "cream")
    lathe(b, 0, 0, [(0, 5.6), (0.35, 5.7), (0.55, 5.2), (0.75, 4.2), (1.0, 3.4), (1.2, 3.3)], 24, red,
          fams=[cream, red, red, red, red], cap=False)
    seg = 20
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        r = 3.3 if i % 2 == 0 else 3.15
        fam = red if i % 2 == 0 else cream
        pts = [(r * math.cos(a0), r * math.sin(a0), 1.2), (r * math.cos(a1), r * math.sin(a1), 1.2),
               (r * math.cos(a1), r * math.sin(a1), 3.7), (r * math.cos(a0), r * math.sin(a0), 3.7)]
        am = (a0 + a1) / 2
        b.face(pts, fam, None, (math.cos(am), math.sin(am), 0))
    lathe(b, 0, 0, [(3.7, 3.3), (3.95, 3.9), (4.3, 4.3), (4.55, 4.3), (4.7, 3.6)], 24, red,
          fams=[brass, red, red, brass], cap=True, cap_fam=F(B, "steel"))
    cbox(b, -1.2, -3.55, 1.5, 1.2, -2.7, 3.1, 0.15, brass, bottom=True)
    b.rect_y(-3.56, -0.9, 0.9, 1.7, 2.6, -1, F(B, "iron"))
    rod(b, (0, -3.0, 3.35), (0, -4.0, 3.35), 0.2, 8, F(B, "steel"))
    disc_y(b, 0, -4.05, 3.35, 0.75, 0.2, 14, brass)
    rod(b, (0, -4.2, 3.35), (0.6, -4.2, 3.95), 0.09, 6, brass)
    sphere(b, 0.6, -4.3, 3.95, 0.22, 0.22, 0.22, 8, 5, F(B, "plastic", "cream"))
    R, cz = 3.55, 8.15
    for k in range(10):
        a = math.pi * 2 * k / 10
        path = [(R * math.cos(th) * math.cos(a), R * math.cos(th) * math.sin(a), cz + R * math.sin(th))
                for th in [math.radians(t) for t in range(-60, 71, 13)]]
        H.tube(b, path, 0.09, 5, brass, closed=False, st=False)
    for zz, rr in ((cz - R * math.sin(math.radians(60)), R * math.cos(math.radians(60))), (cz, R), (cz + 1.8, R * 0.86)):
        path = [(rr * math.cos(2 * math.pi * i / 24), rr * math.sin(2 * math.pi * i / 24), zz) for i in range(24)]
        H.tube(b, path, 0.12, 5, brass, closed=True, st=False)
    n, gr = 110, 0.55
    for i in range(n):
        yv = 1 - (i + 0.5) / n * 1.75
        rr = math.sqrt(max(0.0, 1 - yv * yv))
        th = math.pi * (3 - math.sqrt(5)) * i
        rad = R - gr * 0.85
        sphere(b, math.cos(th) * rr * rad, math.sin(th) * rr * rad, cz + yv * rad, gr, gr, gr, 6, 4,
               F(B, "plastic", rng.choice(["cherry", "lemon", "mint", "sky", "lilac", "orange", "pink", "leaf"])))
    lathe(b, 0, 0, [(cz + R * 0.86, 2.4), (cz + R * 0.95, 2.0), (cz + R + 0.15, 1.0), (cz + R + 0.3, 0.0)], 18, red)
    cyl(b, 0, 0, cz + R + 0.25, cz + R + 0.45, 0.25, 8, brass)
    sphere(b, 0, 0, cz + R + 0.7, 0.32, 0.32, 0.32, 10, 6, F(B, "plastic", "cherry"))
    return b


def gp_lollipop_display():
    """Giant swirl lollipop on a striped stick in a candy-rock pot, ribbon bow. 1 x 10 x 1 footprint."""
    b, rng = MB(), random.Random(18)
    lathe(b, 0, 0, [(0, 0.55), (0.1, 0.7), (0.75, 0.62), (0.85, 0.66)], 12, F(B, "enamel", "mint"), cap=False)
    pillow(b, 0, 0, 0.72, 1.15, 1.15, 0.35, F(B, "sugar", "white"), seg=10, rings=4, e=0.6, seed=2)
    for k in range(5):
        H.octa(b, rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), 0.9, 0.15, 0.15, 0.1, F(B, "sugar", rng.choice(CANDY_T)))
    for k in range(10):
        z0 = 0.85 + k * 0.62
        cyl(b, 0, 0, z0, z0 + 0.62, 0.16, 8, F(B, "plastic", "white" if k % 2 == 0 else "pink"), top=(k == 9))
    R, cz, t = 1.95, 8.0, 0.5
    rings, seg = 7, 28
    for side in (-1, 1):
        y = side * t / 2
        for k in range(rings):
            r0, r1 = R * k / rings, R * (k + 1) / rings
            for i in range(seg):
                a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
                band = int(math.floor((i / seg + (k + 0.5) / rings * 1.1) * 6)) % 2
                fam = F(B, "sugar", "cherry" if band == 0 else "white")
                d0, d1 = side * 0.12 * (1 - (r0 / R) ** 2), side * 0.12 * (1 - (r1 / R) ** 2)
                pts = [(r0 * math.cos(a0), y + d0, cz + r0 * math.sin(a0)), (r1 * math.cos(a0), y + d1, cz + r1 * math.sin(a0)),
                       (r1 * math.cos(a1), y + d1, cz + r1 * math.sin(a1)), (r0 * math.cos(a1), y + d0, cz + r0 * math.sin(a1))]
                if k == 0:
                    pts = pts[:3]
                b.face(pts, fam, None, (0, side, 0))
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        b.face([(R * math.cos(a0), -t / 2, cz + R * math.sin(a0)), (R * math.cos(a1), -t / 2, cz + R * math.sin(a1)),
                (R * math.cos(a1), t / 2, cz + R * math.sin(a1)), (R * math.cos(a0), t / 2, cz + R * math.sin(a0))],
               F(B, "sugar", "white"), None, (math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)))
    for sx in (-1, 1):
        sub = MB()
        pillow(sub, 0, 0, 0, 0.9, 0.35, 0.5, F(B, "canvas", "pink"), seg=8, rings=4, e=0.5, seed=5)
        put(b, sub, roll=sx * 25, at=(sx * 0.5, 0, 5.9))
        rod(b, (sx * 0.1, -0.05, 5.85), (sx * 0.45, -0.1, 5.1), 0.08, 5, F(B, "canvas", "pink"))
    sphere(b, 0, 0, 5.9, 0.22, 0.22, 0.22, 6, 4, F(B, "canvas", "pink"))
    return b


def _product(b, kind, x, y, z, rng, side):
    t = rng.choice(CANDY_T)
    if kind == "jar":
        cyl(b, x, y, z, z + 0.85, 0.32, 8, F(B, "glass"), top=False)
        cyl(b, x, y, z + 0.05, z + 0.7, 0.29, 8, F(B, "sugar", t), top=True)
        cyl(b, x, y, z + 0.85, z + 1.0, 0.34, 8, F(B, "plastic", rng.choice(["coral", "mint", "lilac", "butter"])), bevel=0.03)
    elif kind == "box":
        w, h = rng.uniform(0.5, 0.75), rng.uniform(0.6, 1.0)
        fam = F(B, "paper") if rng.random() < 0.3 else F(B, "enamel", rng.choice(["pink", "sky", "butter", "mint", "lilac", "coral"]))
        cbox(b, x - w / 2, y - 0.3, z, x + w / 2, y + 0.3, z + h, 0.03, fam)
        yy = y - 0.31 if side < 0 else y + 0.3
        bx(b, x - w / 2 + 0.06, yy, z + h * 0.3, x + w / 2 - 0.06, yy + 0.01, z + h * 0.7, F(B, "sign"), "-y" if side < 0 else "+y")
    elif kind == "bag":
        pillow(b, x, y, z + 0.45, 0.7, 0.35, 0.9, F(B, "plastic", t), seg=6, rings=4, e=0.55, seed=rng.randint(0, 99))
        bx(b, x - 0.33, y - 0.06, z + 0.85, x + 0.33, y + 0.06, z + 1.0, F(B, "paper"), "-y+y+z-x+x")
    else:  # pops
        for k in range(3):
            px = x - 0.25 + 0.25 * k
            rod(b, (px, y, z), (px + rng.uniform(-0.1, 0.1), y, z + 0.8), 0.03, 4, F(B, "paper"), caps=False)
            disc_y(b, px, y, z + 0.95, 0.2, 0.08, 8, F(B, "sugar", rng.choice(CANDY_T)))


def gp_candy_shelf_row():
    """Double-sided candy gondola 20 x 8 x 3: pink end posts, lilac spine, striped shelf lips, stocked with jars, boxes,
    bags and lollipop bunches; blank header plate on both sides."""
    b, rng = MB(), random.Random(19)
    cbox(b, -9.8, -1.4, 0, 9.8, 1.4, 0.5, 0.05, F(B, "walnut"))
    cbox(b, -9.6, -0.15, 0.5, 9.6, 0.15, 7.2, 0.04, F(B, "paint_wood", "lilac"))
    for sx in (-1, 1):
        cbox(b, sx * 10 - 0.25, -1.5, 0, sx * 10 + 0.25, 1.5, 7.3, 0.1, F(B, "paint_wood", "pink"))
        lathe(b, sx * 10, 0, [(7.3, 0.3), (7.6, 0.32), (7.85, 0.0)], 10, F(B, "brass"))
    for z in (0.5, 2.3, 4.05, 5.8):
        for side in (-1, 1):
            y0, y1 = (0.15, 1.45) if side > 0 else (-1.45, -0.15)
            cbox(b, -9.75, y0, z, 9.75, y1, z + 0.1, 0.02, F(B, "paint_wood", "cream"), bottom=True)
            ye = y1 if side > 0 else y0
            for i in range(8):
                xa, xb = -9.75 + i * 2.4375, -9.75 + (i + 1) * 2.4375
                bx(b, xa, ye - 0.03, z - 0.05, xb, ye + 0.03, z + 0.32, F(B, "enamel", "coral" if i % 2 == 0 else "cream"), "-y+y+z-z")
            x = -9.2
            while x < 9.0:
                _product(b, ["jar", "box", "bag", "pops"][rng.randrange(4)], x + 0.4, (y0 + y1) / 2 + rng.uniform(-0.1, 0.1),
                         z + 0.1, rng, side)
                x += 1.45 + rng.uniform(-0.1, 0.25)
    for side in (-1, 1):
        ye = 0.15 if side > 0 else -0.15
        cbox(b, -9.6, min(ye, ye + side * 0.12), 7.2, 9.6, max(ye, ye + side * 0.12), 8.0, 0.04, F(B, "sign"), bottom=True)
        for i in range(12):
            xa = -9.6 + i * 1.6
            yy = ye + side * 0.13
            b.face([(xa, yy, 7.2), (xa + 1.6, yy, 7.2), (xa + 0.8, yy, 6.85)], F(B, "enamel", "pink"), None, (0, side, 0))
    return b


def gp_candy_counter():
    """Sugarplum candy counter 22 x 3.5 x 4: pink carcass, mint pilasters, marble top, lollipop jar + bell; spawns at x +-6 clear."""
    b, rng = MB(), random.Random(20)
    h = _counter_base(b, -11, 11, 4.0, 3.5, F(B, "paint_wood", "pink"), F(B, "paint_wood", "mint"), flutes=5.5)
    lathe(b, -9.6, 0.3, [(h, 0.75), (h + 1.4, 0.8), (h + 1.55, 0.55)], 12, F(B, "glass"), cap=True, cap_fam=F(B, "sugar", "pink"))
    for k in range(7):
        a = k * 2 * math.pi / 7
        px, py = -9.6 + 0.35 * math.cos(a), 0.3 + 0.35 * math.sin(a)
        rod(b, (px, py, h + 1.4), (px + 0.3 * math.cos(a), py + 0.3 * math.sin(a), h + 2.6), 0.035, 4, F(B, "paper"), caps=False)
        sub = MB()
        disc_y(sub, 0, 0, 0, 0.32, 0.1, 10, F(B, "sugar", rng.choice(CANDY_T)))
        put(b, sub, yaw=math.degrees(a) + 90, at=(px + 0.33 * math.cos(a), py + 0.33 * math.sin(a), h + 2.85))
    lathe(b, 0.0, 0.5, [(h, 0.5), (h + 0.15, 0.75), (h + 0.6, 0.95)], 14, F(B, "glass"), cap=False)
    pillow(b, 0.0, 0.5, h + 0.45, 1.6, 1.6, 0.5, F(B, "sugar", "white"), seg=10, rings=4, e=0.6, seed=4)
    for k in range(9):
        H.octa(b, rng.uniform(-0.55, 0.55), 0.5 + rng.uniform(-0.55, 0.55), h + 0.72, 0.18, 0.18, 0.12, F(B, "sugar", rng.choice(CANDY_T)))
    _bell(b, 9.8, 0.4, h)
    return b


def gp_condiment_kiosk():
    """Food-truck condiment island 12 x 7 x 12: teal enamel counter, oak top, pumps, squeeze bottles, napkins, straws,
    striped octagonal canopy on a brass pole."""
    b, rng = MB(), random.Random(21)
    teal, steel = F(B, "enamel", "teal"), F(B, "steel")
    cbox(b, -5.6, -5.6, 0, 5.6, 5.6, 0.4, 0.06, F(B, "rubber"))
    cbox(b, -5.5, -5.5, 0.4, 5.5, 5.5, 3.1, 0.25, teal)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cbox(b, sx * 5.5 - 0.3, sy * 5.5 - 0.3, 0.4, sx * 5.5 + 0.3, sy * 5.5 + 0.3, 3.1, 0.1, steel)
    for z in (1.2, 2.4):
        for s in (-1, 1):
            bx(b, -5.2, min(s * 5.5, s * 5.56), z, 5.2, max(s * 5.5, s * 5.56), z + 0.08, steel, "-y+y+z-z")
            bx(b, min(s * 5.5, s * 5.56), -5.2, z, max(s * 5.5, s * 5.56), 5.2, z + 0.08, steel, "-x+x+z-z")
    cbox(b, -5.9, -5.9, 3.1, 5.9, 5.9, 3.45, 0.08, F(B, "oak_planks"))
    h = 3.45
    cyl(b, 0, 0, h, 6.4, 0.22, 10, F(B, "brass"))
    cyl(b, 0, 0, h, h + 0.3, 0.6, 12, F(B, "brass"), bevel=0.05)
    for sx, sy, yaw in ((0, -4.3, 0), (4.3, 0, 90), (0, 4.3, 180), (-4.3, 0, 270)):
        sub = MB()
        for xo in (-2.6, -1.4):
            cyl(sub, xo, 0, 0, 1.1, 0.42, 10, steel, bevel=0.05)
            cyl(sub, xo, 0, 1.1, 1.6, 0.08, 6, steel)
            rod(sub, (xo, 0, 1.55), (xo, -0.45, 1.5), 0.06, 5, steel)
            cbox(sub, xo - 0.25, -0.15, 1.6, xo + 0.25, 0.15, 1.72, 0.03, F(B, "plastic", "charcoal"), bottom=True)
        for xo, t in ((-0.1, "red"), (0.5, "lemon"), (1.1, "leaf")):
            cyl(sub, xo, 0.1, 0, 0.9, 0.22, 8, F(B, "plastic", t), bevel=0.05)
            lathe(sub, xo, 0.1, [(0.9, 0.12), (1.2, 0.05), (1.3, 0.0)], 6, F(B, "plastic", "white"))
        cbox(sub, 1.8, -0.35, 0, 2.6, 0.35, 0.9, 0.06, steel)
        bx(sub, 1.85, -0.25, 0.9, 2.55, 0.25, 1.05, F(B, "paper"), "+z-x+x-y+y")
        put(b, sub, yaw=yaw, at=(sx, sy, h))
    cyl(b, 2.6, 2.6, h, h + 0.6, 0.3, 10, steel, top=False)
    for k in range(6):
        a = k * math.pi / 3
        rod(b, (2.6 + 0.12 * math.cos(a), 2.6 + 0.12 * math.sin(a), h), (2.6 + 0.2 * math.cos(a), 2.6 + 0.2 * math.sin(a), h + 1.1),
            0.04, 4, F(B, "plastic", "coral" if k % 2 else "white"), caps=False)
    n, R, zc, zr = 8, 4.2, 6.2, 7.0
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        fam = F(B, "canvas", "coral" if i % 2 == 0 else "cream")
        p0, p1 = (R * math.cos(a0), R * math.sin(a0), zc), (R * math.cos(a1), R * math.sin(a1), zc)
        b.face([p0, p1, (0, 0, zr)], fam, None, (0, 0, 1))
        b.face([p1, p0, (0, 0, zr - 0.06)], fam, None, (0, 0, -1))
        mx_, my_ = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        b.face([p0, p1, (p1[0], p1[1], zc - 0.45), (mx_, my_, zc - 0.25), (p0[0], p0[1], zc - 0.45)], fam, None, (mx_, my_, 0))
        b.face([p0, (p0[0], p0[1], zc - 0.45), (mx_, my_, zc - 0.25), (p1[0], p1[1], zc - 0.45), p1], fam, None, (-mx_, -my_, 0))
    sphere(b, 0, 0, zr + 0.1, 0.18, 0.18, 0.18, 6, 4, F(B, "brass"))
    return b


def gp_ticket_kiosk():
    """Order-ticket kiosk 6 x 9 x 5: butter enamel booth, service window inset with chalk menu, take-a-number roll,
    striped mini awning, blank crest plate."""
    b = MB()
    body, cream, steel = F(B, "enamel", "butter"), F(B, "enamel", "cream"), F(B, "steel")
    cbox(b, -2.8, -2.3, 0, 2.8, 2.3, 0.45, 0.06, F(B, "rubber"))
    cbox(b, -2.7, -2.2, 0.45, 2.7, 2.2, 7.6, 0.2, body)
    cbox(b, -2.3, -2.35, 3.4, 2.3, -2.0, 6.6, 0.08, cream, bottom=True)
    b.rect_y(-2.36, -1.9, 1.9, 3.8, 6.2, -1, F(B, "chalk"))
    cbox(b, -2.6, -3.0, 3.25, 2.6, -2.0, 3.45, 0.04, F(B, "oak"), bottom=True)
    cbox(b, -2.9, -2.4, 7.6, 2.9, 2.4, 8.0, 0.1, cream, bottom=True)
    cbox(b, -2.0, -2.5, 8.0, 2.0, -1.6, 9.0, 0.12, body)
    plate(b, -1.7, 1.7, 8.15, 8.85, -2.62, F(B, "sign"), t=0.12)
    awning(b, -2.8, 2.8, -2.2, -3.6, 7.5, 6.9, 6, [F(B, "canvas", "coral"), F(B, "canvas", "cream")], valance=0.45, arch=0.15)
    cyl(b, 2.2, -2.45, 4.3, 5.0, 0.35, 10, F(B, "enamel", "cherry"), bevel=0.05)
    bx(b, 2.05, -2.85, 4.4, 2.35, -2.45, 4.55, F(B, "paper"), "-y+z-z-x+x")
    for z in (1.2, 2.2):
        bx(b, -2.71, -2.0, z, 2.71, 2.0, z + 0.1, steel, "-x+x")
        bx(b, -2.6, -2.21, z, 2.6, -2.15, z + 0.1, steel, "-y+z-z")
    return b


def gp_order_booth():
    """Food-truck pick-up booth 10 x 10 x 6: sky enamel walls, deep service window with shelves and chalk menu,
    striped awning, roof crest with blank plate, string of bulbs."""
    b = MB()
    body, cream, oak = F(B, "enamel", "sky"), F(B, "enamel", "cream"), F(B, "oak")
    cbox(b, -5, -3, 0, 5, 3, 0.5, 0.06, F(B, "concrete"))
    hx_, hy_ = 4.8, 2.8
    K.wall_holes(b, -hx_, hx_, 0.5, 8.6, [(-3.4, 3.4, 3.4, 6.8)], body, y=-hy_, facing=-1)
    for x in (-hx_, hx_):
        b.rect_x(x, -hy_, hy_, 0.5, 8.6, 1 if x > 0 else -1, body)
    b.rect_y(hy_, -hx_, hx_, 0.5, 8.6, 1, body)
    b.rect_x(-3.4, -hy_, -hy_ + 1.2, 3.4, 6.8, 1, cream)
    b.rect_x(3.4, -hy_, -hy_ + 1.2, 3.4, 6.8, -1, cream)
    b.rect_z(6.8, -3.4, 3.4, -hy_, -hy_ + 1.2, -1, cream)
    b.rect_y(-hy_ + 1.2, -3.4, 3.4, 3.4, 6.8, -1, F(B, "plaster", "cream"))
    b.rect_y(-hy_ + 1.19, -2.6, 0.4, 4.6, 6.4, -1, F(B, "chalk"))
    for z in (4.2, 5.4):
        cbox(b, 0.8, -hy_ + 0.9, z, 3.2, -hy_ + 1.2, z + 0.08, 0.01, oak, bottom=True)
        for k in range(3):
            cyl(b, 1.2 + 0.8 * k, -hy_ + 1.05, z + 0.08, z + 0.6, 0.18, 8, F(B, "paper"))
    cbox(b, -3.8, -hy_ - 0.9, 3.1, 3.8, -hy_ + 1.2, 3.4, 0.05, oak, bottom=True)
    cbox(b, -5.0, -3.0, 0.5, 5.0, -2.75, 1.0, 0.04, cream, bottom=True)
    cbox(b, -5.1, -3.1, 8.6, 5.1, 3.1, 9.0, 0.1, cream, bottom=True)
    cbox(b, -3.5, -3.2, 9.0, 3.5, -2.4, 10.0, 0.15, body)
    plate(b, -3.1, 3.1, 9.15, 9.85, -3.32, F(B, "sign"))
    awning(b, -4.2, 4.2, -hy_, -hy_ - 2.2, 8.1, 7.3, 8, [F(B, "canvas", "sky"), F(B, "canvas", "cream")], valance=0.5, arch=0.2)
    for k in range(9):
        sphere(b, -4.4 + k * 1.1, -3.15, 8.45 - 0.12 * math.sin(math.pi * k / 8), 0.13, 0.13, 0.17, 6, 4, GLOW("#FFE1A8"))
    for sx in (-1, 1):
        cbox(b, sx * 4.95 - 0.2, -3.05, 0.5, sx * 4.95 + 0.2, -2.6, 8.6, 0.06, F(B, "steel"))
    return b


def gp_picnic_table():
    """Picnic table 10 x 3 x 6: oak plank top and benches, painted A-frames, gingham runner (spawn on top stays clear)."""
    b = MB()
    oak, frame = F(B, "oak"), F(B, "paint_wood", "coral")
    slats_between(b, -5.0, 5.0, -1.45, 1.45, 2.7, 3.0, 4, 0.08, oak, along="x")
    for sy in (-1, 1):
        slats_between(b, -4.9, 4.9, sy * 2.1 - 0.5, sy * 2.1 + 0.5, 1.55, 1.78, 2, 0.08, oak, along="x")
    for x in (-3.7, 3.7):
        for sy in (-1, 1):
            H.slanted_bar(b, x - 0.15, x + 0.15, sy * 2.6, 0.0, sy * 0.4, 2.7, 0.3, frame)
        cbox(b, x - 0.15, -2.75, 1.25, x + 0.15, 2.75, 1.55, 0.04, frame, bottom=True)
        cbox(b, x - 0.15, -1.45, 2.45, x + 0.15, 1.45, 2.7, 0.04, frame, bottom=True)
    bx(b, -3.4, -0.9, 3.0, 3.4, 0.9, 3.03, F(B, "tile_check", "#E87070"), "+z-y+y-x+x")
    return b


# =============================================================== shared interior pieces
def _int_wall(w, h, upper, wains, base_t="walnut"):
    """Interior wall lining module: inner face at y 0 (room = -Y), lining 0.3 deep. Baseboard, beadboard wainscot,
    chair rail, upper wall, picture rail, stepped crown. Tiles along X every w studs."""
    b = MB()
    hw = w / 2.0
    bx(b, -hw, 0.0, 0, hw, 0.3, h, upper, "-y+z")
    bx(b, -hw, -0.06, 0.6, hw, 0.0, 4.0, wains, "-y+z")
    n = int(round(w / 0.5))
    for i in range(n):
        xa = -hw + i * w / n
        bx(b, xa + 0.01, -0.1, 0.62, xa + 0.04, -0.06, 3.98, wains, "-y-x+x")
    cbox(b, -hw, -0.16, 0, hw, 0.0, 0.6, 0.03, F(B, base_t), bottom=False)
    cbox(b, -hw, -0.2, 3.95, hw, 0.0, 4.25, 0.05, F(B, "paint_wood", "cream"), bottom=True)
    cbox(b, -hw, -0.1, h - 2.2, hw, 0.0, h - 2.05, 0.03, F(B, "paint_wood", "cream"), bottom=True)
    cbox(b, -hw, -0.2, h - 0.9, hw, 0.0, h - 0.55, 0.05, F(B, "paint_wood", "cream"), bottom=True)
    cbox(b, -hw, -0.42, h - 0.55, hw, 0.0, h, 0.12, F(B, "paint_wood", "cream"), bottom=True)
    return b


def gp_int_wall_8x16():
    return _int_wall(8.0, 16.0, F(B, "plaster", "#F6E2C4"), F(B, "paint_wood", "mint"))


def gp_int_wall_8x12():
    return _int_wall(8.0, 12.0, F(B, "brick"), F(B, "tile_check", "#CFE9E0"), base_t="walnut")


def gp_int_doorway_8x16():
    """Doorway module for the 8 x 10 gameplay doorways (opening stays clear): lintel panel, walnut casing with deco
    keystone, jamb linings through the 2-stud wall. Inner face at y 0, the opening x -4..4, 0..10."""
    b = MB()
    up = F(B, "plaster", "#F6E2C4")
    bx(b, -4.0, 0.0, 10.0, 4.0, 0.3, 16.0, up, "-y+z")
    for sx in (-1, 1):
        bx(b, min(sx * 4.0, sx * 4.05), 0.0, 0.0, max(sx * 4.0, sx * 4.05), 2.0, 10.0, F(B, "paint_wood", "cream"), "-x+x")
        cbox(b, min(sx * 4.0, sx * 4.6), -0.22, 0.0, max(sx * 4.0, sx * 4.6), 0.0, 10.6, 0.06, F(B, "walnut"))
    bx(b, -4.0, 0.0, 9.95, 4.0, 2.0, 10.0, F(B, "paint_wood", "cream"), "-z")
    cbox(b, -4.6, -0.24, 10.0, 4.6, 0.0, 10.65, 0.06, F(B, "walnut"), bottom=True)
    cbox(b, -0.5, -0.32, 10.0, 0.5, -0.05, 11.1, 0.08, F(B, "brass"), bottom=True)
    cbox(b, -4.0, -0.2, 16 - 0.9, 4.0, 0.0, 16 - 0.55, 0.05, F(B, "paint_wood", "cream"), bottom=True)
    cbox(b, -4.0, -0.42, 16 - 0.55, 4.0, 0.0, 16, 0.12, F(B, "paint_wood", "cream"), bottom=True)
    return b


def gp_int_floor_check_8():
    """8 x 8 floor module: glazed checker tiles over a thin slab (top at 0.15)."""
    b = MB()
    bx(b, -4, -4, 0, 4, 4, 0.15, F(B, "tile_check", "#F4D9A8"), "+z")
    return b


def gp_int_floor_planks_8():
    b = MB()
    bx(b, -4, -4, 0, 4, 4, 0.15, F(B, "oak_planks"), "+z")
    return b


def gp_int_ceiling_8():
    """8 x 8 pressed-tin ceiling tile: underside at z 0 (place at the ceiling height), raised coffers hang down 0.12."""
    b = MB()
    tin = F(B, "enamel", "cream")
    b.rect_z(0.0, -4, 4, -4, 4, -1, tin)
    for i in range(2):
        for j in range(2):
            x0, y0 = -4 + i * 4 + 0.4, -4 + j * 4 + 0.4
            cbox(b, x0, y0, -0.14, x0 + 3.2, y0 + 3.2, 0.0, 0.1, tin, bottom=True, top=False)
            cbox(b, x0 + 0.9, y0 + 0.9, -0.24, x0 + 2.3, y0 + 2.3, -0.14, 0.08, tin, bottom=True, top=False)
    for y0, y1 in ((-4.0, -3.85), (3.85, 4.0)):
        bx(b, -4, y0, -0.2, 4, y1, 0.0, F(B, "paint_wood", "cream"), "-z-y+y")
    return b


def gp_int_corner_16():
    """Inner-corner fluted pilaster 1.1 x 16 x 1.1, pivot = bottom centre; place it centred on the inner room corner
    (it hides the wall-module seam there)."""
    b = MB()
    cbox(b, -0.5, -0.5, 0, 0.5, 0.5, 0.7, 0.05, F(B, "walnut"))
    cbox(b, -0.42, -0.42, 0.7, 0.42, 0.42, 15.0, 0.1, F(B, "paint_wood", "cream"))
    for k in range(6):
        a = k * 2 * math.pi / 6
        x, y = 0.43 * math.cos(a), 0.43 * math.sin(a)
        cyl(b, x, y, 1.0, 14.6, 0.06, 5, F(B, "paint_wood", "mint"))
    cbox(b, -0.55, -0.55, 15.0, 0.55, 0.55, 16.0, 0.12, F(B, "paint_wood", "cream"), bottom=True)
    return b


def gp_pantry_closet():
    """Pantry closet 10 x 10 x 5. Pivot = PantryDoor frame (Blender +Y = the frame LookVector, into the room). Painted
    panelled facade with deco pediment (blank plate for the pantry name), 6 x 8 doorway, shelves of jars and sacks inside
    (seen when the door is open)."""
    b, rng = MB(), random.Random(31)
    paint, trim, walnut = F(B, "paint_wood", "cream"), F(B, "paint_wood", "butter"), F(B, "walnut")
    K.wall_holes(b, -5, 5, 0, 10, [(-3, 3, 0, 8)], paint, y=0.0, facing=1)
    for x in (-5, 5):
        b.rect_x(x, -5, 0, 0, 10, 1 if x > 0 else -1, paint)
    b.rect_z(10, -5, 5, -5, 0, 1, paint)
    for sx in (-1, 1):
        b.rect_x(sx * 3, -4.6, 0, 0, 8, -sx, F(B, "plaster", "#E8DCC8"))
    b.rect_z(8, -3, 3, -4.6, 0, -1, F(B, "plaster", "#E8DCC8"))
    b.rect_y(-4.6, -3, 3, 0, 8, 1, F(B, "plaster", "#D8C8B0"))
    b.rect_z(0.02, -3, 3, -4.6, 0, 1, F(B, "oak_planks"))
    for z in (1.6, 3.4, 5.2):
        cbox(b, -3, -4.6, z, 3, -2.4, z + 0.12, 0.02, F(B, "oak"), bottom=True)
        x = -2.6
        while x < 2.4:
            if rng.random() < 0.55:
                cyl(b, x + 0.3, -3.5, z + 0.12, z + 0.95, 0.3, 8, F(B, "glass"), top=False)
                cyl(b, x + 0.3, -3.5, z + 0.15, z + 0.8, 0.27, 8, F(B, "crumbs") if rng.random() < 0.5 else
                    F(B, "sugar", rng.choice(CANDY_T)))
                cyl(b, x + 0.3, -3.5, z + 0.95, z + 1.08, 0.33, 8, F(B, "plastic", rng.choice(["coral", "mint", "butter"])), bevel=0.03)
            else:
                pillow(b, x + 0.35, -3.5, z + 0.5, 0.7, 0.6, 0.8, F(B, "burlap"), seg=6, rings=4, e=0.45, seed=rng.randint(0, 99))
            x += 0.8
    for xa, xb in ((-3.55, -3.0), (3.0, 3.55)):
        cbox(b, xa, 0.0, 0, xb, 0.25, 8.5, 0.06, walnut)
    for xa, xb in ((-5.0, -4.5), (4.5, 5.0)):
        cbox(b, xa, 0.0, 0, xb, 0.18, 9.2, 0.05, trim)
    cbox(b, -3.55, 0.0, 8.0, 3.55, 0.28, 8.6, 0.06, walnut, bottom=True)
    cbox(b, -5.1, -0.1, 9.2, 5.1, 0.3, 10.0, 0.1, trim, bottom=True)
    cbox(b, -2.4, 0.0, 8.6, 2.4, 0.3, 9.9, 0.12, trim, bottom=True)
    plate(b, -2.0, 2.0, 8.75, 9.7, 0.42, F(B, "sign"), facing=1)
    for sx in (-1, 1):
        for z in (1.0, 4.6):
            cbox(b, sx * 4.0 - 0.35, 0.0, z, sx * 4.0 + 0.35, 0.12, z + 2.8, 0.05, trim, bottom=True)
    return b


def _pantry_door(color):
    """Pantry door 6 x 8 x 0.4 in the key colour (Green / Purple / Gold). Pivot = PantryDoor frame (door at y 0.05..0.45,
    Blender +Y = into the room); hinge on the -X edge. Raised panels, brass knob, keyhole plate with a key-colour gem."""
    b = MB()
    paint = F(B, "paint_wood", color)
    cbox(b, -3.0, 0.05, 0.0, 3.0, 0.45, 8.0, 0.06, paint, bottom=True)
    for x0, x1 in ((-2.5, -0.25), (0.25, 2.5)):
        for z0, z1 in ((0.6, 3.6), (4.3, 7.4)):
            cbox(b, x0, 0.4, z0, x1, 0.52, z1, 0.08, paint, bottom=True)
            cbox(b, x0 + 0.35, 0.5, z0 + 0.35, x1 - 0.35, 0.56, z1 - 0.35, 0.04, F(B, "paint_wood", "cream"), bottom=True)
    cbox(b, 1.95, 0.45, 3.5, 2.45, 0.55, 4.6, 0.05, F(B, "brass"), bottom=True)
    rod(b, (2.2, 0.55, 4.2), (2.2, 0.8, 4.2), 0.06, 6, F(B, "brass"))
    sphere(b, 2.2, 0.85, 4.2, 0.2, 0.14, 0.2, 10, 6, F(B, "brass"))
    sphere(b, 2.2, 0.58, 3.8, 0.09, 0.05, 0.09, 8, 4, GLOW(color))
    for z in (1.0, 7.0):
        cbox(b, -3.08, 0.1, z, -2.92, 0.4, z + 0.6, 0.02, F(B, "brass"), bottom=True)
    cbox(b, -1.0, 0.46, 7.55, 1.0, 0.58, 7.85, 0.04, F(B, "brass"), bottom=True)
    return b


def gp_pantry_door_green():
    return _pantry_door("green_key")


def gp_pantry_door_purple():
    return _pantry_door("purple_key")


def gp_pantry_door_gold():
    return _pantry_door("gold_key")


def gp_alarm_squeak_pad():
    """Alarm 'squeak pad' on the floor (AlarmSlot 1.5 x 0.4 x 1.5): rubber mat, butter ring, red domed button, LED."""
    b = MB()
    cyl(b, 0, 0, 0, 0.1, 0.74, 16, F(B, "rubber"), bevel=0.03)
    for i in range(8):
        a = i * math.pi / 4
        bx(b, 0.5 * math.cos(a) - 0.04, 0.5 * math.sin(a) - 0.04, 0.1, 0.5 * math.cos(a) + 0.04, 0.5 * math.sin(a) + 0.04, 0.13,
           F(B, "rubber"), "+z-x+x-y+y")
    lathe(b, 0, 0, [(0.1, 0.6), (0.2, 0.58), (0.24, 0.5)], 16, F(B, "enamel", "butter"), cap=False)
    lathe(b, 0, 0, [(0.2, 0.47), (0.3, 0.44), (0.37, 0.3), (0.4, 0.0)], 14, F(B, "plastic", "cherry"))
    sphere(b, 0.52, 0.0, 0.25, 0.05, 0.05, 0.04, 6, 4, GLOW("#FF4A3A"))
    return b


def gp_alarm_bell_box():
    """Wall alarm bell box (decor next to squeak pads / zone doors): red enamel box, brass bell dome, siren lamp.
    Pivot = wall surface, bottom centre; box sticks out to -Y."""
    b = MB()
    cbox(b, -0.8, -0.65, 0.0, 0.8, 0.0, 1.9, 0.12, F(B, "enamel", "cherry"), bottom=True)
    cbox(b, -0.9, -0.1, -0.1, 0.9, 0.0, 2.0, 0.03, F(B, "iron"), bottom=True)
    sub = MB()
    lathe(sub, 0, 0, [(0, 0.62), (0.1, 0.6), (0.35, 0.45), (0.45, 0.2), (0.5, 0.0)], 14, F(B, "brass"))
    put(b, sub, tilt=90, at=(0, -0.65, 0.95))
    rod(b, (0, -0.65, 0.95), (0, -1.25, 0.95), 0.06, 6, F(B, "iron"))
    cyl(b, 0, -0.33, 1.9, 2.0, 0.28, 10, F(B, "iron"))
    lathe(b, 0, -0.33, [(2.0, 0.24), (2.25, 0.24), (2.4, 0.0)], 10, GLOW("#FF4A3A"))
    for z in (0.3, 1.6):
        sphere(b, -0.6, -0.66, z, 0.05, 0.03, 0.05, 6, 4, F(B, "steel"))
        sphere(b, 0.6, -0.66, z, 0.05, 0.03, 0.05, 6, 4, F(B, "steel"))
    return b


def gp_night_light_head():
    """Zone NightLight head (1.6 cube): navy enamel spot housing with cooling fins, brass bezel, Glow lens, yoke + mount
    plate behind. Pivot = lamp centre, Blender +Y = beam direction (the NightLight LookVector, SpotLight Face Front)."""
    b = MB()
    navy, brass = F(B, "enamel", "navy"), F(B, "brass")
    rod(b, (0, -0.55, 0), (0, 0.5, 0), 0.52, 14, navy)
    for y in (-0.45, -0.25, -0.05):
        rod(b, (0, y, 0), (0, y + 0.08, 0), 0.6, 14, F(B, "iron"), caps=True)
    rod(b, (0, 0.5, 0), (0, 0.66, 0), 0.6, 14, brass)
    rod(b, (0, 0.66, 0), (0, 0.7, 0), 0.47, 14, GLOW("#FFF1C8"))
    for sx in (-1, 1):
        cbox(b, min(sx * 0.6, sx * 0.72), -0.25, -0.12, max(sx * 0.6, sx * 0.72), 0.05, 0.12, 0.02, F(B, "iron"), bottom=True)
        rod(b, (sx * 0.7, -0.1, 0), (sx * 0.7, -0.75, -0.55), 0.07, 6, F(B, "iron"))
    rod(b, (-0.7, -0.75, -0.55), (0.7, -0.75, -0.55), 0.07, 6, F(B, "iron"))
    cbox(b, -0.3, -0.85, -0.8, 0.3, -0.7, -0.3, 0.03, F(B, "iron"), bottom=True)
    return b


# =============================================================== 2. Snack Swap cart, crumb jar, loose pile
CART_WAYS = {"a": "#E8806A", "b": "#7FCDB2", "c": "#86BDE6"}   # SurfaceAppearance.Color of gp_swap_cart_canopy_Paint


def _wheel(b, x, y, z, r, w, rim, spoke, tire):
    rod(b, (x - w / 2, y, z), (x + w / 2, y, z), r, 18, tire)
    rod(b, (x - w / 2 - 0.02, y, z), (x + w / 2 + 0.02, y, z), r - 0.18, 18, rim)
    rod(b, (x - w / 2 - 0.12, y, z), (x + w / 2 + 0.12, y, z), 0.22, 10, rim)
    for k in range(8):
        a = k * math.pi / 4
        p = (x, y + (r - 0.2) * math.cos(a), z + (r - 0.2) * math.sin(a))
        rod(b, (x, y, z), p, 0.05, 4, spoke, caps=False)


def gp_swap_cart_frame():
    """Snack Swap cart, shared frame (hero). Pivot = CartSpot frame, Blender +Y = LookVector (customer side). Steel
    chassis, two big spoked wheels, push bar, oak counter top with baskets of swap snacks and a cookie jar, awning
    poles. Pair with gp_swap_cart_canopy_<a|b|c> at the same pivot."""
    b, rng = MB(), random.Random(41)
    steel, brass, oak = F(B, "steel"), F(B, "brass"), F(B, "oak_planks")
    cbox(b, -4.0, -2.0, 0.45, 4.0, 2.0, 0.7, 0.05, steel, bottom=True)
    rod(b, (-4.55, -0.7, 1.4), (4.55, -0.7, 1.4), 0.12, 8, steel)
    for sx in (-1, 1):
        _wheel(b, sx * 4.4, -0.7, 1.4, 1.4, 0.35, F(B, "enamel", "cream"), steel, F(B, "rubber"))
        cbox(b, sx * 3.6 - 0.15, 1.3, 0.0, sx * 3.6 + 0.15, 1.6, 0.6, 0.04, steel)
        cyl(b, sx * 3.6, 1.45, 0.0, 0.08, 0.3, 8, F(B, "rubber"))
        rod(b, (sx * 3.6, -2.0, 3.9), (sx * 3.6, -3.1, 4.4), 0.1, 8, steel)
        rod(b, (sx * 4.0, -1.6, 4.55), (sx * 4.0, -1.6, 7.5), 0.11, 8, brass)
        cyl(b, sx * 4.0, -1.6, 4.55, 4.75, 0.2, 8, brass, bevel=0.04)
    rod(b, (-3.7, -3.1, 4.4), (3.7, -3.1, 4.4), 0.12, 8, steel)
    rod(b, (-2.5, -3.1, 4.4), (2.5, -3.1, 4.4), 0.17, 10, F(B, "rubber"), caps=True)
    cbox(b, -4.25, -2.25, 4.4, 4.25, 2.35, 4.62, 0.06, oak, bottom=True)
    for k, (x, kind) in enumerate(((-2.7, "bread"), (-0.2, "cookie"), (2.2, "candy"))):
        lathe(b, x, 0.7, [(4.62, 0.65), (4.72, 0.95), (5.15, 1.05)], 12, F(B, "burlap"), cap=False)
        lathe(b, x, 0.7, [(5.15, 1.02), (4.75, 0.9)], 12, F(B, "burlap"), cap=False)
        if kind == "bread":
            for i in range(4):
                loaf(b, "roll", x + 0.45 * math.cos(i * 1.6), 0.7 + 0.45 * math.sin(i * 1.6), 4.85, 1.15, F(B, "bread"), rng)
            loaf(b, "baguette", x, 0.7, 5.0, 0.55, F(B, "bread"), rng, yaw=35)
        elif kind == "cookie":
            for i in range(6):
                sub = MB()
                cyl(sub, 0, 0, -0.06, 0.06, 0.38, 10, F(B, "cookie"), bottom=True)
                put(b, sub, tilt=rng.uniform(10, 35), yaw=i * 60, at=(x + 0.35 * math.cos(i), 0.7 + 0.35 * math.sin(i), 4.95))
        else:
            for i in range(9):
                H.octa(b, x + rng.uniform(-0.6, 0.6), 0.7 + rng.uniform(-0.6, 0.6), 4.95 + rng.uniform(0, 0.15), 0.2, 0.2, 0.14,
                       F(B, "sugar", rng.choice(CANDY_T)))
    lathe(b, 3.55, -1.2, [(4.62, 0.45), (4.75, 0.55), (5.6, 0.55), (5.8, 0.42)], 12, F(B, "enamel", "cream"))
    lathe(b, 3.55, -1.2, [(5.8, 0.46), (5.95, 0.4), (6.05, 0.0)], 12, F(B, "enamel", "coral"))
    _bell(b, -3.7, 1.7, 4.62)
    return b


def gp_swap_cart_canopy():
    """Snack Swap cart shell: painted body panels with deco trim, striped scalloped awning, hanging sign board (blank
    plate, text = SNACK SWAP via SurfaceGui). Same pivot as gp_swap_cart_frame. The *_Paint MeshPart is baked in
    white paint / white canvas: its SurfaceAppearance.Color gives the 3 colourways (CART_WAYS); *_Body (cream trim,
    brass, sign) stays untinted. One mesh + one atlas for all three carts."""
    b = MB()
    paint, trim, canvas = F("Paint", "paint_wood", "#FBF8F2"), F(B, "paint_wood", "cream"), F("Paint", "canvas", "#FBF8F2")
    cbox(b, -4.0, -2.0, 0.7, 4.0, 2.0, 4.4, 0.12, paint, bottom=True, top=False)
    for sy in (-1, 1):
        for xa in (-3.6, -1.2, 1.2):
            cbox(b, xa, min(sy * 2.0, sy * 2.08), 1.1, xa + 2.2, max(sy * 2.0, sy * 2.08), 3.9, 0.05, trim, bottom=True)
            cbox(b, xa + 0.3, min(sy * 2.06, sy * 2.12), 1.4, xa + 1.9, max(sy * 2.06, sy * 2.12), 3.6, 0.04, paint, bottom=True)
    for sx in (-1, 1):
        cbox(b, min(sx * 4.0, sx * 4.08), -1.6, 1.1, max(sx * 4.0, sx * 4.08), 1.6, 3.9, 0.05, trim, bottom=True)
    for z in (0.9, 4.15):
        cbox(b, -4.1, -2.1, z, 4.1, 2.1, z + 0.18, 0.04, F(B, "brass"), bottom=True)
    awning(b, -4.6, 4.6, -2.5, 3.5, 7.85, 7.25, 8, [canvas, F(B, "canvas", "cream")], valance=0.55, arch=0.35, seg=4)
    for sx in (-1, 1):
        rod(b, (sx * 4.6, -2.5, 7.85), (sx * 4.6, 3.5, 7.25), 0.07, 6, F(B, "brass"))
        rod(b, (sx * 2.8, 2.3, 7.0), (sx * 2.8, 2.3, 6.85), 0.04, 4, F(B, "brass"))
    cbox(b, -3.55, 2.15, 4.75, 3.55, 2.45, 6.85, 0.1, trim, bottom=True)
    plate(b, -3.2, 3.2, 5.0, 6.6, 2.58, F(B, "sign"), facing=1)
    plate(b, -3.2, 3.2, 5.0, 6.6, 2.02, F(B, "sign"), facing=-1)
    return b


def gp_crumb_jar():
    """Den Crumb Jar (3.5 dia x 4 + lid): glazed cookie-jar crock with a coral band and a blank front label plate
    ('Panel': StoredCrumbs text), separate Lid MeshPart (pops when collected) with a cookie knob."""
    b = MB()
    glaze, band = F(B, "enamel", "cream"), F(B, "enamel", "coral")
    lathe(b, 0, 0, [(0.0, 1.5), (0.15, 1.7), (0.5, 1.78), (1.0, 1.78), (1.15, 1.79), (2.8, 1.79), (2.95, 1.78),
                    (3.5, 1.72), (3.75, 1.5), (3.85, 1.45), (4.0, 1.52)], 24, glaze,
          fams=[glaze, glaze, glaze, band, glaze, band, glaze, glaze, glaze, glaze], cap=True, cap_fam=F(B, "crumbs"))
    sub = MB()
    cbox(sub, -0.95, -0.1, -0.7, 0.95, 0.0, 0.7, 0.08, F(B, "sign"), bottom=True)
    put(b, sub, at=(0, -1.8, 1.95))
    L = "Lid"
    lathe(b, 0, 0, [(3.95, 1.88), (4.1, 1.9), (4.3, 1.75), (4.5, 1.2), (4.6, 0.5), (4.62, 0.0)], 24, F(L, "enamel", "cream"),
          fams=[F(L, "enamel", "coral"), F(L, "enamel", "cream"), F(L, "enamel", "cream"), F(L, "enamel", "cream"),
                F(L, "enamel", "cream")])
    sub = MB()
    cyl(sub, 0, 0, -0.13, 0.13, 0.55, 14, F(L, "cookie"), bottom=True)
    put(b, sub, tilt=90, at=(0, 0, 5.15))
    cyl(b, 0, 0, 4.58, 4.7, 0.2, 8, F(L, "enamel", "cream"))
    return b


def gp_loose_pile():
    """Den LoosePile (3 x 1.5 x 3, raid target): a heap of crumbs with cookie chunks, two whole cookies leaning,
    chocolate bits and gumdrops. Scale per SizeTier in Studio."""
    b, rng = MB(), random.Random(43)
    sphere(b, 0, 0, 0, 1.45, 1.35, 0.95, 14, 8, F(B, "crumbs"), z_min=0.0)
    for i in range(10):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.3, 1.3)
        x, y = r * math.cos(a), r * math.sin(a)
        z = max(0.05, 0.95 * math.sqrt(max(0.0, 1 - (r / 1.45) ** 2)) - 0.05)
        sub = MB()
        s = rng.uniform(0.18, 0.32)
        cbox(sub, -s, -s * 0.8, -s * 0.5, s, s * 0.8, s * 0.5, s * 0.25, F(B, "cookie"), bottom=True)
        put(b, sub, yaw=rng.uniform(0, 90), tilt=rng.uniform(-30, 30), at=(x, y, z))
    for k, (x, y, yaw) in enumerate(((0.55, -0.7, 20), (-0.6, -0.55, -35))):
        sub = MB()
        cyl(sub, 0, 0, -0.08, 0.08, 0.6, 14, F(B, "cookie"), bottom=True)
        put(b, sub, tilt=65, yaw=yaw, at=(x, y, 0.55))
    for i in range(6):
        a = rng.uniform(0, 6.28)
        H.octa(b, 1.0 * math.cos(a), 1.0 * math.sin(a), 0.45, 0.12, 0.12, 0.1, F(B, "chocolate"))
    for i in range(4):
        a = rng.uniform(0, 6.28)
        sphere(b, 0.8 * math.cos(a), 0.8 * math.sin(a), 0.6, 0.18, 0.18, 0.16, 6, 4, F(B, "sugar", rng.choice(CANDY_T)), z_min=None)
    return b


def gp_snack_swap_counter():
    """Snack Swap counter 16 x 4 x 4: candy-stripe front, oak top, baskets of swap snacks, chalk price board on a stand
    (blank), brass bell. Front = -Y."""
    b, rng = MB(), random.Random(44)
    cbox(b, -7.85, -1.75, 0, 7.85, 1.85, 0.4, 0.05, F(B, "walnut"))
    cbox(b, -7.95, -1.9, 0.4, 7.95, 1.9, 3.6, 0.08, F(B, "paint_wood", "cream"))
    for i in range(16):
        if i % 2 == 0:
            cbox(b, -7.9 + i * 0.99, -1.98, 0.5, -7.9 + (i + 1) * 0.99, -1.88, 3.5, 0.03, F(B, "paint_wood", "coral"), bottom=True)
    cbox(b, -8.2, -2.2, 3.6, 8.2, 2.1, 4.0, 0.06, F(B, "oak_planks"))
    h = 4.0
    for x, kind in ((-5.5, "bread"), (-2.0, "cookie"), (5.6, "candy")):
        lathe(b, x, 0.2, [(h, 0.75), (h + 0.12, 1.05), (h + 0.55, 1.15)], 12, F(B, "burlap"), cap=False)
        if kind == "bread":
            for i in range(5):
                loaf(b, "roll", x + 0.5 * math.cos(i * 1.25), 0.2 + 0.5 * math.sin(i * 1.25), h + 0.25, 1.2, F(B, "bread"), rng)
        elif kind == "cookie":
            for i in range(7):
                cyl(b, x + 0.45 * math.cos(i), 0.2 + 0.45 * math.sin(i), h + 0.2 + 0.08 * i, h + 0.3 + 0.08 * i, 0.38, 10, F(B, "cookie"))
        else:
            for i in range(10):
                H.octa(b, x + rng.uniform(-0.7, 0.7), 0.2 + rng.uniform(-0.7, 0.7), h + 0.35, 0.2, 0.2, 0.14, F(B, "sugar", rng.choice(CANDY_T)))
    for sx in (-1, 1):
        rod(b, (1.8 + sx * 1.3, 1.3, h), (1.8 + sx * 1.3, 1.3, h + 3.0), 0.08, 6, F(B, "brass"))
    cbox(b, 0.3, 1.2, h + 1.0, 3.3, 1.45, h + 3.1, 0.06, F(B, "walnut"), bottom=True)
    plate(b, 0.5, 3.1, h + 1.2, h + 2.9, 1.2, F(B, "chalk"))
    _bell(b, 7.2, -1.2, h)
    return b


# =============================================================== 3. Lost & Found Pen
def gp_pen_wall_7():
    """Pen wall module 7 long x 15 x 1 (4 per side): brick plinth, stone coping, mint iron bars with brass ball
    finials, mid rail, cream top beam with scallop trim. See-through between the bars; both faces finished."""
    b = MB()
    cbox(b, -3.5, -0.5, 0, 3.5, 0.5, 3.0, 0.06, F(B, "brick"))
    cbox(b, -3.5, -0.62, 3.0, 3.5, 0.62, 3.4, 0.08, F(B, "stone"), bottom=True)
    iron = F(B, "enamel", "mint")
    for i in range(6):
        x = -3.5 + (i + 0.5) * 7.0 / 6
        cyl(b, x, 0, 3.4, 13.0, 0.11, 6, iron, top=False)
        sphere(b, x, 0, 3.55, 0.18, 0.18, 0.15, 8, 4, F(B, "brass"))
    for z in (8.2,):
        cbox(b, -3.5, -0.14, z, 3.5, 0.14, z + 0.3, 0.04, iron, bottom=True)
        for i in range(6):
            x = -3.5 + (i + 0.5) * 7.0 / 6
            sphere(b, x, 0, z + 0.15, 0.2, 0.2, 0.2, 8, 4, F(B, "brass"))
    cbox(b, -3.5, -0.45, 13.0, 3.5, 0.45, 14.2, 0.1, F(B, "paint_wood", "cream"), bottom=True)
    for sy in (-1, 1):
        for i in range(7):
            xa = -3.5 + i
            yy = sy * 0.46
            pts = [(xa, yy, 13.0), (xa + 1.0, yy, 13.0)] + [(xa + 1.0 - k / 6.0, yy, 13.0 - 0.3 * math.sin(math.pi * k / 6.0)) for k in range(1, 6)]
            b.face(pts, F(B, "paint_wood", "pink"), None, (0, sy, 0))
    cbox(b, -3.5, -0.6, 14.2, 3.5, 0.6, 15.0, 0.12, F(B, "paint_wood", "mint"), bottom=True)
    return b


def gp_pen_corner_post():
    """Pen corner pier 1.6 x 16.6 x 1.6: brick pier, stone bands, cream cap, brass ball finial."""
    b = MB()
    cbox(b, -0.8, -0.8, 0, 0.8, 0.8, 14.2, 0.08, F(B, "brick"))
    for z in (3.0, 8.2):
        cbox(b, -0.92, -0.92, z, 0.92, 0.92, z + 0.4, 0.08, F(B, "stone"), bottom=True)
    cbox(b, -0.95, -0.95, 14.2, 0.95, 0.95, 15.2, 0.12, F(B, "paint_wood", "cream"), bottom=True)
    cyl(b, 0, 0, 15.2, 15.5, 0.4, 10, F(B, "paint_wood", "mint"), bevel=0.05)
    sphere(b, 0, 0, 15.9, 0.45, 0.45, 0.45, 12, 8, F(B, "brass"))
    return b


def gp_pen_roof_14():
    """Pen roof quarter 14 x 14 (pergola: no transparency, the slat gaps let light through). Pivot = pen centre on the
    ground; covers +X/+Y; place 4 times at yaw 0 / 90 / 180 / 270. Beams z 15..15.6, slats to 16.0, fascia 15..16.2."""
    b = MB()
    mint, cream = F(B, "paint_wood", "mint"), F(B, "paint_wood", "cream")
    for x in (0.0, 6.7, 13.3):
        cbox(b, x, 0, 15.0, x + 0.7, 14.0, 15.6, 0.06, cream, bottom=True)
    for i in range(12):
        y = 0.35 + i * 1.15
        cbox(b, 0, y, 15.6, 14.0, y + 0.55, 15.9, 0.04, mint, bottom=True)
    for (x0, y0, x1, y1) in ((13.6, 0, 14.15, 14.15), (0, 13.6, 14.15, 14.15)):
        cbox(b, x0, y0, 14.8, x1, y1, 16.2, 0.06, cream, bottom=True)
    for k in range(7):
        sphere(b, 14.15, 1.0 + k * 2.0, 14.75, 0.14, 0.14, 0.14, 6, 4, GLOW("#FFE1A8"))
        sphere(b, 1.0 + k * 2.0, 14.15, 14.75, 0.14, 0.14, 0.14, 6, 4, GLOW("#FFE1A8"))
    return b


def gp_pen_floor_7():
    """Pen floor module 7 x 1 x 7 (16 per pen, top at 1): stone-edged slab with glazed butter/cream checker tiles."""
    b = MB()
    bx(b, -3.5, -3.5, 0, 3.5, 3.5, 0.95, F(B, "stone"), "-x+x-y+y")
    bx(b, -3.5, -3.5, 0.95, 3.5, 3.5, 1.0, F(B, "tile_check", "butter"), "+z-x+x-y+y")
    return b


def gp_pen_sign():
    """LOST & FOUND sign 20 x 4 (blank plate, SurfaceGui text): stepped deco board, brass frame, bulb lights.
    Pivot = bottom centre; place at the PenSign graybox (bottom y 16), front = -Y (south)."""
    b = MB()
    cbox(b, -10, -0.2, 0, 10, 0.2, 3.2, 0.12, F(B, "paint_wood", "mint"), bottom=True)
    cbox(b, -6, -0.2, 3.2, 6, 0.2, 3.7, 0.1, F(B, "paint_wood", "mint"), bottom=True)
    cbox(b, -2.5, -0.2, 3.7, 2.5, 0.2, 4.0, 0.08, F(B, "paint_wood", "mint"), bottom=True)
    cbox(b, -9.5, -0.3, 0.3, 9.5, -0.15, 2.9, 0.06, F(B, "brass"), bottom=True)
    plate(b, -9.2, 9.2, 0.45, 2.75, -0.32, F(B, "sign"))
    for k in range(13):
        sphere(b, -9.0 + k * 1.5, -0.25, 3.0 if abs(-9.0 + k * 1.5) > 6 else 3.5, 0.13, 0.1, 0.13, 6, 4, GLOW("#FFE1A8"))
    for sx in (-1, 1):
        cbox(b, sx * 7 - 0.2, -0.1, -2.0, sx * 7 + 0.2, 0.1, 0.0, 0.04, F(B, "iron"), bottom=True)
    return b


def gp_pen_exit_gate():
    """Pen exit marker (PenExit pad 6 x 6 + EXIT sign at its north edge): painted landing disc with an arrow inlay,
    a little arch with the sign board (blank plate) at Blender +Y 3.2 facing the pad, lantern on top."""
    b = MB()
    cyl(b, 0, 0, 0, 0.12, 2.8, 24, F(B, "concrete"), bevel=0.04)
    cyl(b, 0, 0, 0.12, 0.14, 2.4, 24, F(B, "enamel", "mint"))
    b.face([(-0.6, -1.4, 0.15), (0.6, -1.4, 0.15), (0.6, 0.4, 0.15), (1.3, 0.4, 0.15), (0.0, 1.7, 0.15), (-1.3, 0.4, 0.15),
            (-0.6, 0.4, 0.15)], F(B, "enamel", "cream"), None, (0, 0, 1))
    for sx in (-1, 1):
        cbox(b, sx * 2.5 - 0.25, 2.95, 0, sx * 2.5 + 0.25, 3.45, 6.0, 0.06, F(B, "paint_wood", "mint"))
        sphere(b, sx * 2.5, 3.2, 6.15, 0.3, 0.3, 0.3, 8, 6, F(B, "brass"))
    cbox(b, -2.3, 3.0, 3.0, 2.3, 3.4, 5.0, 0.08, F(B, "paint_wood", "cream"), bottom=True)
    plate(b, -2.0, 2.0, 3.2, 4.8, 2.95, F(B, "sign"))
    path = [(2.5 * math.cos(math.pi * k / 10), 3.2, 6.0 + 1.0 * math.sin(math.pi * k / 10)) for k in range(11)]
    H.tube(b, path, 0.12, 6, F(B, "brass"), closed=False, st=False)
    cyl(b, 0, 3.2, 6.95, 7.1, 0.3, 8, F(B, "iron"))
    cyl(b, 0, 3.2, 7.1, 7.6, 0.22, 8, GLOW("#FFE1A8"), top=False)
    lathe(b, 0, 3.2, [(7.6, 0.32), (7.8, 0.0)], 8, F(B, "iron"))
    return b


# =============================================================== 4. travel
def gp_tunnel_mouth():
    """Burrow Tunnel mouth (28 x 14 frame). Pivot = BurrowTunnel frame on the ground, Blender +Y = walk-in direction.
    Cut-stone piers, iron-strapped timber lintel with a blank name plate (front face, Blender -Y), timber arch ribs and
    plank lining, plank floor, dark earth back plate, lanterns."""
    b = MB()
    for sx in (-1, 1):
        cbox(b, sx * 13 - 1.1, -1.1, 0, sx * 13 + 1.1, 1.1, 12.0, 0.15, F(B, "stone"))
        cbox(b, sx * 13 - 1.25, -1.25, 0, sx * 13 + 1.25, 1.25, 1.0, 0.12, F(B, "stone"))
        cbox(b, sx * 13 - 1.25, -1.25, 11.6, sx * 13 + 1.25, 1.25, 12.1, 0.1, F(B, "stone"), bottom=True)
        rod(b, (sx * 13, -1.1, 9.0), (sx * 13, -1.7, 9.0), 0.08, 6, F(B, "iron"))
        cyl(b, sx * 13, -1.9, 8.4, 8.55, 0.3, 8, F(B, "iron"))
        cyl(b, sx * 13, -1.9, 8.55, 9.25, 0.24, 8, GLOW("#FFD9A0"), top=False)
        lathe(b, sx * 13, -1.9, [(9.25, 0.34), (9.5, 0.0)], 8, F(B, "iron"))
    cbox(b, -14.2, -1.1, 12.0, 14.2, 1.1, 14.2, 0.15, F(B, "walnut"), bottom=True)
    for x in (-10.5, -5.0, 5.0, 10.5):
        bx(b, x - 0.25, -1.16, 12.0, x + 0.25, 1.16, 14.25, F(B, "iron"), "-y+y+z")
        for z in (12.5, 13.7):
            sphere(b, x, -1.2, z, 0.1, 0.06, 0.1, 6, 4, F(B, "iron"))
    plate(b, -8.0, 8.0, 12.4, 13.8, -1.24, F(B, "sign"))
    for y in (0.6, 2.4):
        for sx in (-1, 1):
            cbox(b, sx * 11.9 - 0.4, y - 0.3, 0, sx * 11.9 + 0.4, y + 0.3, 11.4, 0.06, F(B, "oak"))
        cbox(b, -12.3, y - 0.3, 11.4, 12.3, y + 0.3, 12.0, 0.06, F(B, "oak"), bottom=True)
        for sx in (-1, 1):
            sub = MB()
            cbox(sub, -0.25, -0.25, -1.6, 0.25, 0.25, 1.6, 0.05, F(B, "oak"), bottom=True)
            put(b, sub, roll=sx * 45, at=(sx * 10.9, y, 10.4))
    for sx in (-1, 1):
        bx(b, min(sx * 11.5, sx * 11.6), 0.0, 0.0, max(sx * 11.5, sx * 11.6), 3.0, 11.4, F(B, "oak_planks"), "-x+x")
    bx(b, -11.5, 0.0, 11.3, 11.5, 3.0, 11.4, F(B, "oak_planks"), "-z")
    bx(b, -13, 3.0, 0, 13, 4.0, 14, F(B, "earth", "#5A4A40"), "-y+z")
    cbox(b, -12, -3, 0, 12, 3.0, 0.3, 0.04, F(B, "oak_planks"))
    return b


def gp_lobby_wall_6():
    """Tunnel lobby wall module 6.5 x 13 (4 per side): timber-braced burrow wall, earthen plaster, plank wainscot,
    half posts at both edges (meet as full posts when tiled), top beam. Inner face at y 0, room = -Y."""
    b = MB()
    bx(b, -3.25, 0.0, 0, 3.25, 0.3, 13, F(B, "plaster", "#D9C2A0"), "-y+z")
    bx(b, -3.25, -0.12, 0, 3.25, 0.0, 3.0, F(B, "oak_planks"), "-y+z")
    for sx in (-1, 1):
        bx(b, min(sx * 3.25, sx * 2.85), -0.45, 0, max(sx * 3.25, sx * 2.85), 0.0, 12.2, F(B, "walnut"), "-y-x+x+z")
    cbox(b, -3.25, -0.6, 12.2, 3.25, 0.0, 13.0, 0.08, F(B, "walnut"), bottom=True)
    sub = MB()
    cbox(sub, -0.2, -0.2, -3.0, 0.2, 0.2, 3.0, 0.04, F(B, "walnut"), bottom=True)
    put(b, sub, roll=50, at=(0, -0.2, 7.5))
    for x in (-2.0, 2.0):
        sphere(b, x, -0.3, 7.5, 0.08, 0.05, 0.08, 6, 4, F(B, "iron"))
    return b


def gp_lobby_floor_7():
    """Tunnel lobby floor module 7 x 1 x 7 (top at 1; place bottom at y -41): plank deck over an earth slab."""
    b = MB()
    bx(b, -3.5, -3.5, 0, 3.5, 3.5, 0.85, F(B, "earth"), "-x+x-y+y")
    slats_between(b, -3.5, 3.5, -3.5, 3.5, 0.85, 1.0, 5, 0.04, F(B, "oak_planks"), along="x")
    return b


def gp_lobby_ceiling_7():
    """Tunnel lobby ceiling module 7 x 7: plank ceiling, underside at z 0 (place at y -27), beams hang 0.6 below."""
    b = MB()
    b.rect_z(0.0, -3.5, 3.5, -3.5, 3.5, -1, F(B, "oak_planks"))
    cbox(b, -3.5, -0.4, -0.6, 3.5, 0.4, 0.0, 0.08, F(B, "walnut"), bottom=True, top=False)
    for y in (-3.5, 3.1):
        cbox(b, -3.5, y, -0.35, 3.5, y + 0.4, 0.0, 0.05, F(B, "walnut"), bottom=True, top=False)
    return b


def gp_lobby_lamp():
    """Tunnel lobby pendant lantern (graybox Lamp 2 x 1 x 2). Pivot = ceiling hook (z 0); hangs to z -1.8."""
    b = MB()
    rod(b, (0, 0, 0), (0, 0, -0.5), 0.05, 4, F(B, "iron"))
    cyl(b, 0, 0, -0.62, -0.5, 0.4, 10, F(B, "brass"), top=True)
    lathe(b, 0, 0, [(-1.5, 0.55), (-0.62, 0.7)], 10, GLOW("#FFD9A0"), cap=False)
    for k in range(5):
        a = k * 2 * math.pi / 5
        rod(b, (0.57 * math.cos(a), 0.57 * math.sin(a), -1.5), (0.72 * math.cos(a), 0.72 * math.sin(a), -0.62), 0.04, 4,
            F(B, "brass"), caps=False)
    cyl(b, 0, 0, -1.62, -1.5, 0.6, 10, F(B, "brass"), top=True, bottom=True)
    sphere(b, 0, 0, -1.75, 0.15, 0.15, 0.15, 6, 4, F(B, "brass"))
    return b


def gp_lobby_sign():
    """TUNNEL LOBBY sign 14 x 3 (blank plate) with a burrow-arch top; pivot bottom centre, front = -Y."""
    b = MB()
    cbox(b, -7, -0.2, 0, 7, 0.2, 2.6, 0.1, F(B, "walnut"), bottom=True)
    path = [(6.5 * math.cos(math.pi * k / 12), -0.25, 2.6 + 0.9 * math.sin(math.pi * k / 12)) for k in range(13)]
    for k in range(12):
        p0, p1 = path[k], path[k + 1]
        b.face([(p0[0], -0.2, 2.6), (p1[0], -0.2, 2.6), (p1[0], -0.2, p1[2]), (p0[0], -0.2, p0[2])], F(B, "walnut"), None, (0, -1, 0))
        b.face([(p0[0], 0.2, 2.6), (p0[0], 0.2, p0[2]), (p1[0], 0.2, p1[2]), (p1[0], 0.2, 2.6)], F(B, "walnut"), None, (0, 1, 0))
        b.face([(p0[0], -0.2, p0[2]), (p1[0], -0.2, p1[2]), (p1[0], 0.2, p1[2]), (p0[0], 0.2, p0[2])], F(B, "walnut"), None, (0, 0, 1))
    plate(b, -6.5, 6.5, 0.3, 2.3, -0.32, F(B, "sign"))
    for sx in (-1, 1):
        sphere(b, sx * 6.6, -0.28, 1.3, 0.16, 0.1, 0.16, 6, 4, F(B, "brass"))
    return b


def gp_trolley_stop_pad():
    """Trolley stop platform 12 x 8 x 0.35: cast concrete with a butter tactile edge strip and brass corner guards."""
    b = MB()
    cbox(b, -6, -4, 0, 6, 4, 0.35, 0.06, F(B, "concrete"))
    cbox(b, -5.8, -3.8, 0.35, 5.8, -3.0, 0.4, 0.02, F(B, "enamel", "butter"), bottom=True)
    for i in range(23):
        for j in range(2):
            cyl(b, -5.5 + i * 0.5, -3.6 + j * 0.4, 0.4, 0.46, 0.08, 6, F(B, "enamel", "butter"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cbox(b, sx * 6 - 0.35, sy * 4 - 0.35, 0.1, sx * 6 + 0.35, sy * 4 + 0.35, 0.42, 0.05, F(B, "brass"), bottom=True)
    bx(b, -5.0, 2.6, 0.35, 5.0, 2.8, 0.37, F(B, "enamel", "coral"), "+z")
    return b


def gp_trolley_stop_pole():
    """Trolley stop pole (0.6 x 9) + two-sided sign 5 x 2 at 8..10 (blank plates) + roundel + timetable box."""
    b = MB()
    cyl(b, 0, 0, 0, 0.3, 0.6, 12, F(B, "iron"), bevel=0.05)
    cyl(b, 0, 0, 0.3, 10.3, 0.22, 10, F(B, "enamel", "navy"))
    for z in (0.3, 3.2, 7.9):
        cyl(b, 0, 0, z, z + 0.15, 0.3, 10, F(B, "brass"), bevel=0.03)
    cbox(b, -2.5, -0.15, 8.0, 2.5, 0.15, 10.0, 0.1, F(B, "enamel", "butter"), bottom=True)
    plate(b, -2.25, 2.25, 8.2, 9.8, -0.25, F(B, "sign"))
    plate(b, -2.25, 2.25, 8.2, 9.8, 0.25, F(B, "sign"), facing=1)
    disc_y(b, 0, 0, 10.75, 0.6, 0.2, 16, F(B, "enamel", "coral"), rim=F(B, "brass"))
    cbox(b, -0.55, -0.45, 4.2, 0.55, -0.15, 5.8, 0.05, F(B, "enamel", "navy"), bottom=True)
    plate(b, -0.45, 0.45, 4.35, 5.65, -0.5, F(B, "paper"), t=0.06)
    return b


def gp_trolley_bench():
    """Trolley stop bench 6 x 3.4 x 2: butter enamel deco end frames, perforated steel seat and back, brass armrests."""
    b = MB()
    frame, seat = F(B, "enamel", "butter"), F(B, "grille")
    for x in (-2.8, 2.8):
        cbox(b, x - 0.15, -0.9, 0, x + 0.15, 0.7, 0.25, 0.04, frame)
        H.slanted_bar(b, x - 0.12, x + 0.12, -0.75, 0.2, -0.45, 1.5, 0.22, frame)
        H.slanted_bar(b, x - 0.12, x + 0.12, 0.55, 0.2, 0.7, 3.3, 0.22, frame)
        cbox(b, x - 0.15, -0.95, 1.45, x + 0.15, 0.75, 1.6, 0.03, frame, bottom=True)
        cbox(b, x - 0.18, -1.0, 2.2, x + 0.18, 0.4, 2.38, 0.05, F(B, "brass"), bottom=True)
        rod(b, (x, -0.85, 1.6), (x, -0.85, 2.2), 0.06, 6, frame)
    cbox(b, -3.0, -0.95, 1.6, 3.0, 0.65, 1.72, 0.03, seat, bottom=True)
    sub = MB()
    cbox(sub, -3.0, -0.06, 0, 3.0, 0.06, 1.5, 0.03, seat, bottom=True)
    put(b, sub, tilt=-12, at=(0, 0.72, 1.9))
    return b


def gp_ride_garage():
    """Ride garage carport (pad 12 x 16, roof 14 x 18 at 9.7..10.3): painted concrete pad with bay stripes and wheel
    stops, 4 cast deco posts, corrugated sky-blue canopy, cream fascia with a blank RIDES plate, under-roof light bar."""
    b = MB()
    cbox(b, -6, -8, 0, 6, 8, 0.15, 0.04, F(B, "concrete"))
    for x in (-5.6, 0.0, 5.6):
        bx(b, x - 0.12, -7.6, 0.15, x + 0.12, 7.6, 0.17, F(B, "enamel", "white"), "+z")
    for x in (-2.8, 2.8):
        cbox(b, x - 1.3, 6.2, 0.15, x + 1.3, 6.8, 0.55, 0.08, F(B, "concrete"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 6.5, sy * 8.5
            cbox(b, x - 0.45, y - 0.45, 0, x + 0.45, y + 0.45, 0.6, 0.06, F(B, "iron"))
            cyl(b, x, y, 0.6, 9.4, 0.25, 10, F(B, "enamel", "cream"))
            for z in (0.6, 9.2):
                cyl(b, x, y, z, z + 0.2, 0.36, 10, F(B, "brass"), bevel=0.04)
    for y in (-8.5, 8.5):
        cbox(b, -7.0, y - 0.2, 9.4, 7.0, y + 0.2, 9.75, 0.04, F(B, "iron"), bottom=True)
    b.rect_z(10.2, -7.0, 7.0, -9.0, 9.0, 1, F(B, "corrugated", "sky"))
    b.rect_z(10.15, -7.0, 7.0, -9.0, 9.0, -1, F(B, "corrugated", "sky"))
    for (x0, y0, x1, y1) in ((-7.15, -9.15, 7.15, -8.85), (-7.15, 8.85, 7.15, 9.15), (-7.15, -8.85, -6.85, 8.85), (6.85, -8.85, 7.15, 8.85)):
        cbox(b, x0, y0, 9.7, x1, y1, 10.45, 0.04, F(B, "enamel", "cream"), bottom=True)
    plate(b, -3.0, 3.0, 9.78, 10.38, -9.2, F(B, "sign"), t=0.08)
    cbox(b, -0.3, -6.0, 9.6, 0.3, 6.0, 9.75, 0.03, F(B, "steel"), bottom=True)
    bx(b, -0.2, -5.8, 9.55, 0.2, 5.8, 9.6, GLOW("#FFF1C8"), "-z")
    return b


# =============================================================== 5. dock, yard, boards, hub furniture
def _crate(b, x0, y0, z0, x1, y1, z1, rng, slat_gap=0.0, top=True):
    """Shipping crate: oak plank panels inside a sturdier frame, steel corner brackets."""
    oak, frame, steel = F(B, "oak_planks"), F(B, "oak"), F(B, "iron")
    t = 0.28
    if slat_gap <= 0:
        cbox(b, x0 + 0.05, y0 + 0.05, z0, x1 - 0.05, y1 - 0.05, z1 - 0.05, 0.03, oak, top=top)
    else:
        for side in ("-y", "+y", "-x", "+x"):
            if side in ("-y", "+y"):
                yy = y0 + 0.05 if side == "-y" else y1 - 0.15
                slats_between(b, x0 + t, x1 - t, yy, yy + 0.1, z0, z1 - t, 4, slat_gap, oak, along="y")
            else:
                xx = x0 + 0.05 if side == "-x" else x1 - 0.15
                slats_between(b, xx, xx + 0.1, y0 + t, y1 - t, z0, z1 - t, 4, slat_gap, oak, along="y")
    for (xa, ya) in ((x0, y0), (x1 - t, y0), (x0, y1 - t), (x1 - t, y1 - t)):
        cbox(b, xa, ya, z0, xa + t, ya + t, z1, 0.04, frame)
    for z in (z0, z1 - t):
        for ya in (y0, y1 - t):
            cbox(b, x0 + t, ya, z, x1 - t, ya + t, z + t, 0.04, frame, bottom=True)
        for xa in (x0, x1 - t):
            cbox(b, xa, y0 + t, z, xa + t, y1 - t, z + t, 0.04, frame, bottom=True)
    for (xa, ya) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        for z in (z0 + 0.05, z1 - 0.55):
            sx = -1 if xa == x0 else 1
            sy = -1 if ya == y0 else 1
            bx(b, min(xa, xa - sx * 0.6), min(ya + sy * 0.02, ya), z, max(xa, xa - sx * 0.6), max(ya + sy * 0.02, ya), z + 0.5, steel, "-y+y+z-z")
            bx(b, min(xa + sx * 0.02, xa), min(ya, ya - sy * 0.6), z, max(xa + sx * 0.02, xa), max(ya, ya - sy * 0.6), z + 0.5, steel, "-x+x+z-z")


def gp_dock_crate():
    """Crate Dock crate 4 x 4 x 4 (CrateStack_i): oak shipping crate, framed edges, steel corner brackets, rope handles."""
    b, rng = MB(), random.Random(51)
    _crate(b, -2, -2, 0, 2, 2, 4, rng)
    for sx in (-1, 1):
        path = [(sx * 2.05, -0.6, 2.6), (sx * 2.2, -0.3, 2.3), (sx * 2.2, 0.3, 2.3), (sx * 2.05, 0.6, 2.6)]
        H.tube(b, path, 0.07, 5, F(B, "burlap"), closed=False, st=False)
    return b


def gp_yard_crate():
    """Bakery yard crate 6 x 5 x 6: open-top slatted delivery crate full of loaves and rolls, burlap cover folded back."""
    b, rng = MB(), random.Random(52)
    _crate(b, -3, -3, 0, 3, 3, 4.4, rng, slat_gap=0.18, top=True)
    bx(b, -2.7, -2.7, 0.3, 2.7, 2.7, 3.2, F(B, "oak_planks"), "+z")
    for i in range(7):
        loaf(b, "baguette", rng.uniform(-1.0, 1.0), -2.0 + i * 0.65, 3.2 + 0.15 * (i % 2), 0.9, F(B, "bread"), rng,
             yaw=rng.uniform(-12, 12), lod=1)
    for i in range(6):
        loaf(b, "boule", -1.6 + (i % 3) * 1.5, 1.4 + (i // 3) * 0.9 - 0.4, 3.55, 0.7, F(B, "bread"), rng, lod=1)
    pillow(b, 2.2, 0.0, 4.35, 1.4, 5.6, 0.35, F(B, "burlap"), seg=8, rings=4, e=0.5, seed=7)
    return b


def gp_crate_dock():
    """Crate Dock (deck 24 x 1 x 12 + crane). Pivot = CrateDock frame, Blender +Y = LookVector. Steel-edged plank deck,
    rubber bumpers and bollards on the front edge, lattice crane post with arm, rope and hook, sign board on two posts
    at the back edge facing +Y (blank plate), coiled rope and a life ring."""
    b, rng = MB(), random.Random(53)
    steel, iron = F(B, "steel"), F(B, "iron")
    cbox(b, -12, -6, 0, 12, 6, 0.65, 0.05, F(B, "enamel", "navy"))
    slats_between(b, -12, 12, -6, 6, 0.65, 1.0, 12, 0.06, F(B, "oak_planks"), along="x")
    for x in (-10, -5, 0, 5, 10):
        cbox(b, x - 0.9, 6.0, 0.1, x + 0.9, 6.5, 0.9, 0.12, F(B, "rubber"))
    for x in (-11, 11):
        lathe(b, x, 5.2, [(1.0, 0.45), (1.6, 0.4), (1.75, 0.55), (1.9, 0.0)], 10, iron)
    px, py = 10.0, -4.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(b, px + sx * 0.6, py + sy * 0.6, 1.0, 16.0, 0.12, 6, F(B, "enamel", "butter"), top=False)
    for z in range(2, 16, 2):
        for (a, c) in (((-0.6, -0.6), (0.6, 0.6)), ((0.6, -0.6), (-0.6, 0.6))):
            rod(b, (px + a[0], py + a[1], z), (px + c[0], py + c[1], z + 2), 0.05, 4, F(B, "enamel", "butter"), caps=False)
    cbox(b, px - 0.9, py - 0.9, 1.0, px + 0.9, py + 0.9, 1.5, 0.06, iron, bottom=True)
    cbox(b, px - 0.85, py - 0.85, 15.6, px + 0.85, py + 0.85, 16.2, 0.06, iron, bottom=True)
    cbox(b, px - 0.45, -5.0, 16.2, px + 0.45, 5.0, 16.9, 0.06, F(B, "enamel", "butter"), bottom=True)
    cyl(b, px, 4.3, 14.0, 16.2, 0.03, 4, F(B, "burlap"), top=False)
    cbox(b, px - 0.3, 4.0, 13.4, px + 0.3, 4.6, 14.0, 0.05, iron, bottom=True)
    H.tube(b, [(px, 4.3, 13.4), (px, 4.3, 12.9), (px + 0.35, 4.3, 12.6), (px + 0.4, 4.3, 12.95)], 0.07, 5, steel, closed=False, st=False)
    for sx in (-1, 1):
        cyl(b, sx * 5.5, -5.6, 1.0, 7.4, 0.2, 8, iron)
    cbox(b, -6.2, -5.8, 5.0, 6.2, -5.4, 7.2, 0.1, F(B, "enamel", "sky"), bottom=True)
    plate(b, -5.8, 5.8, 5.2, 7.0, -5.32, F(B, "sign"), facing=1)
    for k in range(4):
        lathe(b, -9.0, -3.5, [(1.0 + k * 0.22, 0.9 - k * 0.05), (1.22 + k * 0.22, 0.9 - k * 0.05)], 12, F(B, "burlap"), cap=(k == 3),
              cap_fam=F(B, "burlap"))
    ring = [(0.75 * math.cos(2 * math.pi * k / 16), 0.0, 0.75 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
    sub = MB()
    H.tube(sub, ring, 0.22, 8, F(B, "enamel", "coral"), closed=True, st=False)
    put(b, sub, at=(-4.0, -5.35, 4.2))
    return b


def gp_upgrade_board():
    """UPGRADES board (14 x 8 board on posts, 6..14): fluted cast posts with gold rings, walnut frame, cork panel with a
    blank SurfaceGui plate, deco sunburst crest. Front = -Y."""
    b = MB()
    for sx in (-1, 1):
        cbox(b, sx * 6 - 0.7, -0.7, 0, sx * 6 + 0.7, 0.7, 0.8, 0.1, F(B, "stone"))
        cyl(b, sx * 6, 0, 0.8, 14.6, 0.38, 12, F(B, "enamel", "navy"))
        for z in (0.8, 5.6, 14.3):
            cyl(b, sx * 6, 0, z, z + 0.3, 0.5, 12, F(B, "brass"), bevel=0.05)
        sphere(b, sx * 6, 0, 15.0, 0.45, 0.45, 0.45, 10, 6, F(B, "brass"))
    cbox(b, -7.0, -0.5, 6.0, 7.0, 0.5, 14.0, 0.15, F(B, "walnut"), bottom=True)
    plate(b, -6.5, 6.5, 6.4, 13.6, -0.56, F(B, "sign", "#E9D8B6"))
    for k in range(9):
        a0, a1 = math.pi * k / 9, math.pi * (k + 1) / 9
        fam = F(B, "brass") if k % 2 == 0 else F(B, "enamel", "coral")
        pts = [(0, -0.3, 14.0), (3.2 * math.cos(a0), -0.3, 14.0 + 1.6 * math.sin(a0)), (3.2 * math.cos(a1), -0.3, 14.0 + 1.6 * math.sin(a1))]
        b.face(pts, fam, None, (0, -1, 0))
        b.face([(p[0], 0.3, p[2]) for p in pts], fam, None, (0, 1, 0))
    for k in range(18):
        a0, a1 = math.pi * k / 18, math.pi * (k + 1) / 18
        b.face([(3.2 * math.cos(a0), -0.3, 14.0 + 1.6 * math.sin(a0)), (3.2 * math.cos(a1), -0.3, 14.0 + 1.6 * math.sin(a1)),
                (3.2 * math.cos(a1), 0.3, 14.0 + 1.6 * math.sin(a1)), (3.2 * math.cos(a0), 0.3, 14.0 + 1.6 * math.sin(a0))],
               F(B, "brass"), None, (math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)))
    return b


def gp_ranger_desk():
    """Ranger HQ desk 10 x 4 x 4. Pivot = RangerHQ frame, Blender +Y = LookVector (visitor side). Oak desk, ranger-blue
    enamel front with a brass roundel (blank), logbook, brass desk lamp, service bell, a ranger hat."""
    b, rng = MB(), random.Random(55)
    cbox(b, -4.8, -1.8, 0, 4.8, 1.8, 0.4, 0.05, F(B, "walnut"))
    cbox(b, -4.9, -1.9, 0.4, 4.9, 1.9, 3.6, 0.1, F(B, "oak"))
    cbox(b, -4.7, 1.85, 0.6, 4.7, 2.0, 3.4, 0.06, F(B, "enamel", "ranger"), bottom=True)
    for x in (-3.0, 3.0):
        cbox(b, x - 1.1, 1.95, 1.0, x + 1.1, 2.06, 3.0, 0.05, F(B, "enamel", "sky"), bottom=True)
    disc_y(b, 0, 2.1, 2.0, 0.9, 0.12, 20, F(B, "brass"))
    disc_y(b, 0, 2.18, 2.0, 0.62, 0.06, 20, F(B, "enamel", "cream"))
    cbox(b, -5.1, -2.1, 3.6, 5.1, 2.2, 4.0, 0.08, F(B, "oak_planks"))
    h = 4.0
    cbox(b, -2.6, -0.6, h, -0.8, 0.6, h + 0.25, 0.04, F(B, "enamel", "ranger"), bottom=True)
    bx(b, -2.55, -0.55, h + 0.25, -0.85, 0.55, h + 0.27, F(B, "paper"), "+z")
    cyl(b, 3.6, -0.8, h, h + 0.12, 0.45, 10, F(B, "brass"))
    rod(b, (3.6, -0.8, h + 0.12), (3.4, -0.5, h + 1.6), 0.06, 6, F(B, "brass"))
    lathe(b, 3.2, -0.2, [(h + 1.1, 0.55), (h + 1.5, 0.35), (h + 1.7, 0.2)], 10, F(B, "enamel", "leaf"))
    sphere(b, 3.2, -0.2, h + 1.15, 0.18, 0.18, 0.15, 6, 4, GLOW("#FFE1A8"))
    _bell(b, 1.2, 1.0, h)
    cyl(b, -3.8, 0.9, h, h + 0.08, 0.9, 16, F(B, "canvas", "#A8875A"), bevel=0.03)
    lathe(b, -3.8, 0.9, [(h + 0.08, 0.5), (h + 0.6, 0.42), (h + 0.75, 0.0)], 12, F(B, "canvas", "#A8875A"))
    cyl(b, -3.8, 0.9, h + 0.1, h + 0.25, 0.52, 12, F(B, "canvas", "ranger"), top=False)
    return b


def gp_night_light_post():
    """NightLight post (0.8 x 10, Food Truck Alley): cast plinth, fluted navy pole, brass collars, yoke cup at the top
    for gp_night_light_head (head centre at the post top)."""
    b = MB()
    cbox(b, -0.65, -0.65, 0, 0.65, 0.65, 0.8, 0.08, F(B, "iron"))
    cyl(b, 0, 0, 0.8, 9.1, 0.26, 10, F(B, "enamel", "navy"), r1=0.2)
    for z in (0.8, 4.5, 8.8):
        cyl(b, 0, 0, z, z + 0.2, 0.34, 10, F(B, "brass"), bevel=0.04)
    lathe(b, 0, 0, [(9.1, 0.22), (9.2, 0.4), (9.25, 0.4)], 10, F(B, "iron"))
    return b


def gp_park_bench():
    """Park bench 6 x 3.6 x 2.2: cast-iron scroll ends, oak slats, brass knobs. Front (sitter faces) = -Y."""
    b = MB()
    iron, oak = F(B, "iron"), F(B, "oak")
    for x in (-2.7, 2.7):
        H.slanted_bar(b, x - 0.12, x + 0.12, -0.95, 0.0, -0.75, 1.6, 0.25, iron)
        H.slanted_bar(b, x - 0.12, x + 0.12, 0.75, 0.0, 0.55, 1.6, 0.25, iron)
        cbox(b, x - 0.12, -1.0, 1.5, x + 0.12, 0.8, 1.65, 0.03, iron, bottom=True)
        H.slanted_bar(b, x - 0.12, x + 0.12, 0.55, 1.55, 0.95, 3.6, 0.22, iron)
        H.tube(b, [(x, -1.0, 2.35), (x, -0.4, 2.55), (x, 0.4, 2.5), (x, 0.7, 2.3)], 0.1, 6, iron, closed=False, st=False)
        sphere(b, x, -1.05, 2.33, 0.16, 0.16, 0.16, 8, 5, F(B, "brass"))
        rod(b, (x, -0.95, 1.65), (x, -1.0, 2.35), 0.08, 6, iron)
    slats_between(b, -3.0, 3.0, -1.0, 0.75, 1.65, 1.85, 4, 0.08, oak, along="x")
    for z in (2.3, 2.85, 3.4):
        sub = MB()
        cbox(sub, -3.0, -0.06, -0.22, 3.0, 0.06, 0.22, 0.03, oak, bottom=True)
        put(b, sub, tilt=-12, at=(0, 0.6 + 0.2 * (z - 1.7), z))
    return b


def gp_patrol_beacon():
    """Ranger patrol beacon (post 1.5 x 10 + 3-stud light at 11): cast base, navy pole with ranger-blue bands, brass
    lamp cage around a Glow light lens (the lens is its own *_Glow MeshPart), dome cap and finial."""
    b = MB()
    cbox(b, -0.9, -0.9, 0, 0.9, 0.9, 0.6, 0.1, F(B, "concrete"))
    cyl(b, 0, 0, 0.6, 1.1, 0.7, 12, F(B, "iron"), bevel=0.06)
    cyl(b, 0, 0, 1.1, 9.4, 0.42, 12, F(B, "enamel", "navy"), r1=0.36)
    for z in (2.5, 4.0, 5.5):
        cyl(b, 0, 0, z, z + 0.6, 0.45, 12, F(B, "enamel", "ranger"), top=False)
    lathe(b, 0, 0, [(9.3, 0.45), (9.5, 1.3), (9.7, 1.35)], 16, F(B, "brass"))
    sphere(b, 0, 0, 11.0, 1.25, 1.25, 1.25, 16, 10, GLOW("#9FD4FF"))
    for k in range(8):
        a = k * math.pi / 4
        path = [(1.4 * math.cos(th) * math.cos(a), 1.4 * math.cos(th) * math.sin(a), 11.0 + 1.4 * math.sin(th))
                for th in [math.radians(t) for t in range(-60, 61, 20)]]
        H.tube(b, path, 0.08, 5, F(B, "brass"), closed=False, st=False)
    for zz, rr in ((11.0, 1.42),):
        H.tube(b, [(rr * math.cos(2 * math.pi * i / 20), rr * math.sin(2 * math.pi * i / 20), zz) for i in range(20)], 0.1, 5,
               F(B, "brass"), closed=True, st=False)
    lathe(b, 0, 0, [(12.15, 1.0), (12.4, 1.15), (12.6, 0.9), (12.85, 0.4), (12.95, 0.0)], 16, F(B, "enamel", "navy"))
    sphere(b, 0, 0, 13.15, 0.22, 0.22, 0.22, 8, 5, F(B, "brass"))
    return b


# =============================================================== asset table
# name, builder, family, LOD0 tri budget, graybox parts it replaces, placement
FRAME = "pivot = the graybox CFrame frame (Blender +Y = LookVector); no extra yaw"
ASSETS = [
    ("gp_bakery_oven", gp_bakery_oven, "Bakery", 5000, "zone_bakery Oven1-3 (10 x 10 x 6)", "graybox part bottom centre, yaw 0"),
    ("gp_bakery_bread_rack", gp_bakery_bread_rack, "Bakery", 6500, "zone_bakery BreadRack (3 x 9 x 16)", "bottom centre, yaw 0"),
    ("gp_bakery_flour_sacks", gp_bakery_flour_sacks, "Bakery", 4000, "zone_bakery FlourSacks (6 x 3 x 8)", "bottom centre, yaw 0"),
    ("gp_bakery_counter", gp_bakery_counter, "Bakery", 5000, "zone_bakery Counter (30 x 3.5 x 4)", "bottom centre, yaw 0"),
    ("gp_bakery_display_island", gp_bakery_display_island, "Bakery", 5000, "zone_bakery DisplayIsland (14 x 4 x 10)",
     "bottom centre, yaw 0"),
    ("gp_yard_crate", gp_yard_crate, "Bakery", 3500, "zone_bakery YardCrate1-3 (6 x 5 x 6)", "bottom centre, any yaw"),
    ("gp_candy_bin_wide", gp_candy_bin_wide, "Candy", 3500, "zone_candy CandyBin1 (8 x 3 x 5)", "bottom centre, yaw 0"),
    ("gp_candy_bin_long", gp_candy_bin_long, "Candy", 3500, "zone_candy CandyBin2 (5 x 3 x 10)", "bottom centre, yaw 0"),
    ("gp_gumball_tower", gp_gumball_tower, "Candy", 10000, "zone_candy GumballTower (cylinder 12 x 12)", "bottom centre, yaw 0"),
    ("gp_lollipop_display", gp_lollipop_display, "Candy", 2500, "zone_candy Lollipop (1 x 10 x 1)", "bottom centre, yaw 0"),
    ("gp_candy_display_island", gp_candy_display_island, "Candy", 5000, "candy display island (14 x 4 x 10)", "bottom centre"),
    ("gp_candy_shelf_row", gp_candy_shelf_row, "Candy", 9000, "zone_candy ShelfRow1-3 (20 x 8 x 3)", "bottom centre, yaw 0"),
    ("gp_candy_counter", gp_candy_counter, "Candy", 5000, "zone_candy Counter (22 x 3.5 x 4)", "bottom centre, yaw 0"),
    ("gp_condiment_kiosk", gp_condiment_kiosk, "Trucks", 5000, "zone_trucks CondimentKiosk (12 x 7 x 12)", "bottom centre"),
    ("gp_ticket_kiosk", gp_ticket_kiosk, "Trucks", 3000, "Food Truck Alley Kiosk (new 6 x 9 x 5)", "bottom centre, front -Y"),
    ("gp_order_booth", gp_order_booth, "Trucks", 3500, "Food Truck Alley Booth (new 10 x 10 x 6)", "bottom centre, front -Y"),
    ("gp_picnic_table", gp_picnic_table, "Trucks", 2500, "zone_trucks PicnicTable1-2 (10 x 3 x 6)", "bottom centre, yaw 0"),
    ("gp_int_wall_8x16", gp_int_wall_8x16, "Interior", 1500, "zone shell Walls (16 high), interior face",
     "pivot = inner wall face at floor level (y 0.5), room = local -Z after the wall's yaw; tile every 8"),
    ("gp_int_wall_8x12", gp_int_wall_8x12, "Interior", 1500, "zone_trucks shell Walls (12 high)", "as gp_int_wall_8x16"),
    ("gp_int_doorway_8x16", gp_int_doorway_8x16, "Interior", 1500, "zone shell doorways + Lintels (8 x 10 opening)",
     "pivot = doorway centre on the inner face"),
    ("gp_int_floor_check_8", gp_int_floor_check_8, "Interior", 200, "zone FloorPad (bakery / candy), 8 x 8 tiles",
     "bottom at the FloorPad top (y 0.5); tile on an 8 grid"),
    ("gp_int_floor_planks_8", gp_int_floor_planks_8, "Interior", 200, "zone FloorPad (trucks), 8 x 8 tiles", "as above"),
    ("gp_int_ceiling_8", gp_int_ceiling_8, "Interior", 800, "zone Ceilings, 8 x 8 tiles", "pivot = ceiling underside"),
    ("gp_int_corner_16", gp_int_corner_16, "Interior", 600, "zone shell inner corners", "pivot = room corner"),
    ("gp_pantry_closet", gp_pantry_closet, "Interior", 4500, "PantryDoor Closet (10 x 10 x 5)", FRAME),
    ("gp_pantry_door_green", gp_pantry_door_green, "Interior", 800, "PantryDoor Door, KeyColor Green (6 x 8 x 0.4)",
     FRAME + "; hinge on local -X edge"),
    ("gp_pantry_door_purple", gp_pantry_door_purple, "Interior", 800, "PantryDoor Door, KeyColor Purple", FRAME),
    ("gp_pantry_door_gold", gp_pantry_door_gold, "Interior", 800, "PantryDoor Door, KeyColor Gold", FRAME),
    ("gp_alarm_squeak_pad", gp_alarm_squeak_pad, "Interior", 600, "AlarmSlot_* squeak pads (1.5 x 0.4 x 1.5)",
     "AlarmSlot centre, bottom at the floor"),
    ("gp_alarm_bell_box", gp_alarm_bell_box, "Interior", 600, "alarm box (wall decor near squeak pads)",
     "pivot = wall surface, box faces local +Z"),
    ("gp_night_light_head", gp_night_light_head, "Interior", 1200, "NightLight_* heads (1.6 cube)",
     "pivot = head centre = the NightLight CFrame (SpotLight Face Front = Blender +Y)"),
    ("gp_swap_cart_frame", gp_swap_cart_frame, "Swap", 7000, "SnackSwapCart Body/Pole (shared frame)", FRAME),
    ("gp_swap_cart_canopy", gp_swap_cart_canopy, "Swap", 2500, "SnackSwapCart Awning/Sign/Body panels (3 colourways by tint)",
     FRAME + "; same pivot as the frame; *_Paint SurfaceAppearance.Color = CART_WAYS a/b/c"),
    ("gp_crumb_jar", gp_crumb_jar, "Swap", 2500, "Den CrumbJar Jar/Lid/Panel (3.5 x 4, lid 3.8)", "jar bottom centre"),
    ("gp_loose_pile", gp_loose_pile, "Swap", 2000, "Den LoosePile (3 x 1.5 x 3)", "bottom centre; scale per SizeTier"),
    ("gp_snack_swap_counter", gp_snack_swap_counter, "Trucks", 3500, "SnackSwap Counter (16 x 4 x 4)", "bottom centre, front -Y"),
    ("gp_pen_wall_7", gp_pen_wall_7, "Exterior", 2500, "LostFoundPen PenWallN/S/E/W (4 modules per side)",
     "wall centre line; modules at -10.5, -3.5, 3.5, 10.5 along each side"),
    ("gp_pen_corner_post", gp_pen_corner_post, "Exterior", 800, "Pen corners (4)", "wall corners"),
    ("gp_pen_roof_14", gp_pen_roof_14, "Exterior", 2500, "PenRoof (4 quarters)", "pen centre on the ground, yaw 0/90/180/270"),
    ("gp_pen_floor_7", gp_pen_floor_7, "Exterior", 100, "PenFloor (16 modules)", "bottom at y 0, 7-stud grid"),
    ("gp_pen_sign", gp_pen_sign, "Exterior", 1200, "PenSign (20 x 4 at y 16)", "bottom centre at the PenSign bottom, front -Y"),
    ("gp_pen_exit_gate", gp_pen_exit_gate, "Exterior", 1500, "PenExit_1-3 pads + PenExitSign_1-3",
     "PenExit pad centre on the ground; sign side = local -Z (north)"),
    ("gp_tunnel_mouth", gp_tunnel_mouth, "Exterior", 3500, "BurrowTunnel Posts/Lintel/BackPlate/MouthFloor", FRAME),
    ("gp_lobby_wall_6", gp_lobby_wall_6, "Exterior", 600, "TunnelLobby Walls (4 x 6.5 per side)", "inner face, floor y -40"),
    ("gp_lobby_floor_7", gp_lobby_floor_7, "Exterior", 300, "TunnelLobby Floor (16 modules)", "bottom at y -41"),
    ("gp_lobby_ceiling_7", gp_lobby_ceiling_7, "Exterior", 300, "TunnelLobby Ceiling (16 modules)", "underside at y -27"),
    ("gp_lobby_lamp", gp_lobby_lamp, "Exterior", 600, "TunnelLobby Lamp", "hook at the ceiling (y -27)"),
    ("gp_lobby_sign", gp_lobby_sign, "Exterior", 800, "TunnelLobby LobbySign (14 x 3)", "bottom centre, front -Y"),
    ("gp_trolley_stop_pad", gp_trolley_stop_pad, "Exterior", 2000, "TrolleyStop_* pads (12 x 8)", "pad centre on the ground"),
    ("gp_trolley_stop_pole", gp_trolley_stop_pole, "Exterior", 1200, "TrolleyStopPole + TrolleyStopSign, TrolleyPadPole/Sign",
     "pole base, sign faces local +Z"),
    ("gp_trolley_bench", gp_trolley_bench, "Exterior", 1200, "trolley stop bench (new)", "bottom centre, front -Y"),
    ("gp_ride_garage", gp_ride_garage, "Exterior", 3000, "RideGarage pad + RideGarageRoof + 4 RideGaragePost",
     "RideGarage pad centre on the ground, yaw 0"),
    ("gp_crate_dock", gp_crate_dock, "Exterior", 5000, "CrateDock Deck/CranePost/CraneArm/Sign", FRAME),
    ("gp_dock_crate", gp_dock_crate, "Swap", 1500, "CrateDock CrateStack_1-3 (4 x 4 x 4)", "bottom centre"),
    ("gp_upgrade_board", gp_upgrade_board, "Swap", 2500, "UpgradeBoard PostL/PostR/Board", "bottom centre, front -Y"),
    ("gp_ranger_desk", gp_ranger_desk, "Swap", 2500, "RangerHQ Desk (10 x 4 x 4)", FRAME),
    ("gp_night_light_post", gp_night_light_post, "Exterior", 800, "NightLightPost_* (0.8 x 10)", "bottom centre; head on top"),
    ("gp_park_bench", gp_park_bench, "Exterior", 1500, "hub / park benches", "bottom centre, sitter faces local +Z"),
    ("gp_patrol_beacon", gp_patrol_beacon, "Exterior", 3500, "PatrolBeacon_* + PatrolBeaconTop_* (1.5 x 10, light 3)", "bottom centre"),
]
BUILDERS = {a[0]: a[1] for a in ASSETS}
FAMILY = {a[0]: a[2] for a in ASSETS}
BUDGET = {a[0]: a[3] for a in ASSETS}
FAMILIES = ["Bakery", "Candy", "Trucks", "Interior", "Swap", "Exterior"]
FRAME_ASSETS = {"gp_pantry_closet", "gp_pantry_door_green", "gp_pantry_door_purple", "gp_pantry_door_gold", "gp_swap_cart_frame",
                "gp_swap_cart_canopy", "gp_tunnel_mouth", "gp_crate_dock",
                "gp_ranger_desk", "gp_night_light_head"}

# collision boxes (Blender axes, from the pivot). "graybox" = keep the existing graybox Part (Transparency 1) as collision.
GRAYBOX_COLLISION = {"gp_int_wall_8x16", "gp_int_wall_8x12", "gp_int_doorway_8x16", "gp_int_floor_check_8", "gp_int_floor_planks_8",
                     "gp_int_ceiling_8", "gp_pen_wall_7", "gp_pen_roof_14", "gp_pen_floor_7", "gp_lobby_wall_6", "gp_lobby_floor_7",
                     "gp_lobby_ceiling_7"}
NO_COLLISION = {"gp_pantry_door_green", "gp_pantry_door_purple", "gp_pantry_door_gold", "gp_alarm_squeak_pad", "gp_alarm_bell_box",
                "gp_night_light_head", "gp_swap_cart_canopy", "gp_loose_pile",
                "gp_pen_sign", "gp_lobby_lamp", "gp_lobby_sign", "gp_int_corner_16"}
COLLISION = {
    "gp_bakery_oven": [("Body", -5, -3, 0, 5, 3, 10)],
    "gp_bakery_bread_rack": [("Body", -1.5, -8, 0, 1.5, 8, 9)],
    "gp_bakery_flour_sacks": [("Body", -3, -4, 0, 3, 4, 3)],
    "gp_bakery_counter": [("Body", -15, -2, 0, 15, 2, 3.5)],
    "gp_bakery_display_island": [("Body", -7, -5, 0, 7, 5, 4)],
    "gp_candy_display_island": [("Body", -7, -5, 0, 7, 5, 4)],
    "gp_yard_crate": [("Body", -3, -3, 0, 3, 3, 5)],
    "gp_candy_bin_wide": [("Body", -4, -2.5, 0, 4, 2.5, 3)],
    "gp_candy_bin_long": [("Body", -2.5, -5, 0, 2.5, 5, 3)],
    "gp_gumball_tower": [("Base", -5, -5, 0, 5, 5, 4.7), ("Globe", -3.6, -3.6, 4.7, 3.6, 3.6, 12)],
    "gp_lollipop_display": [("Stick", -0.5, -0.5, 0, 0.5, 0.5, 10)],
    "gp_candy_shelf_row": [("Body", -10, -1.5, 0, 10, 1.5, 8)],
    "gp_candy_counter": [("Body", -11, -2, 0, 11, 2, 3.5)],
    "gp_condiment_kiosk": [("Counter", -6, -6, 0, 6, 6, 3.45), ("Pole", -0.3, -0.3, 3.45, 0.3, 0.3, 7)],
    "gp_ticket_kiosk": [("Body", -2.8, -2.3, 0, 2.8, 2.3, 9)],
    "gp_order_booth": [("Body", -5, -3, 0, 5, 3, 10)],
    "gp_picnic_table": [("Body", -5, -3, 0, 5, 3, 3)],
    "gp_pantry_closet": [("Closet", -5, -5, 0, 5, 0, 10)],
    "gp_swap_cart_frame": [("Body", -4, -2, 0, 4, 2, 4.4)],
    "gp_crumb_jar": [("Jar", -1.75, -1.75, 0, 1.75, 1.75, 4)],
    "gp_snack_swap_counter": [("Body", -8, -2, 0, 8, 2, 4)],
    "gp_pen_corner_post": [("Post", -0.8, -0.8, 0, 0.8, 0.8, 15.2)],
    "gp_pen_exit_gate": [("PostL", -2.75, 2.95, 0, -2.25, 3.45, 6), ("PostR", 2.25, 2.95, 0, 2.75, 3.45, 6)],
    "gp_tunnel_mouth": [("PostL", -14, -1, 0, -12, 1, 13), ("PostR", 12, -1, 0, 14, 1, 13), ("BackPlate", -13, 3, 0, 13, 4, 14)],
    "gp_trolley_stop_pad": [("Pad", -6, -4, 0, 6, 4, 0.35)],
    "gp_trolley_stop_pole": [("Pole", -0.3, -0.3, 0, 0.3, 0.3, 10)],
    "gp_trolley_bench": [("Seat", -3, -1, 0, 3, 0.8, 1.72), ("Back", -3, 0.5, 1.72, 3, 0.95, 3.4)],
    "gp_ride_garage": [("Post%d" % i, x - 0.45, y - 0.45, 0, x + 0.45, y + 0.45, 9.7)
                       for i, (x, y) in enumerate(((-6.5, -8.5), (6.5, -8.5), (-6.5, 8.5), (6.5, 8.5)))],
    "gp_crate_dock": [("Deck", -12, -6, 0, 12, 6, 1), ("Crane", 9.25, -4.75, 1, 10.75, -3.25, 16.2)],
    "gp_dock_crate": [("Body", -2, -2, 0, 2, 2, 4)],
    "gp_upgrade_board": [("PostL", -6.5, -0.5, 0, -5.5, 0.5, 14.6), ("PostR", 5.5, -0.5, 0, 6.5, 0.5, 14.6), ("Board", -7, -0.5, 6, 7, 0.5, 14)],
    "gp_ranger_desk": [("Body", -5, -2, 0, 5, 2, 4)],
    "gp_night_light_post": [("Post", -0.4, -0.4, 0, 0.4, 0.4, 9.2)],
    "gp_park_bench": [("Seat", -3, -1, 0, 3, 0.8, 1.85), ("Back", -3, 0.5, 1.85, 3, 1.1, 3.6)],
    "gp_patrol_beacon": [("Post", -0.75, -0.75, 0, 0.75, 0.75, 9.5)],
}
# blank text plates: asset, plate centre (Blender), size (w, h), facing, text
PLATES = [
    ("gp_ticket_kiosk", (0, -2.62, 8.5), (3.4, 0.7), "-Y", "TICKETS"),
    ("gp_order_booth", (0, -3.32, 9.5), (6.2, 0.7), "-Y", "PICK-UP"),
    ("gp_pantry_closet", (0, 0.42, 9.225), (4.0, 0.95), "+Y", "PANTRY (key colour)"),
    ("gp_swap_cart_canopy", (0, 2.58, 5.8), (6.4, 1.6), "+Y", "SNACK SWAP"),
    ("gp_swap_cart_canopy", (0, 2.02, 5.8), (6.4, 1.6), "-Y", "SNACK SWAP (back)"),
    ("gp_crumb_jar", (0, -1.9, 1.95), (1.9, 1.4), "-Y", "StoredCrumbs count"),
    ("gp_snack_swap_counter", (1.8, 1.2, 6.05), (2.6, 1.7), "-Y", "SWAP board"),
    ("gp_candy_shelf_row", (0, -0.27, 7.6), (19.2, 0.8), "-Y", "SWEETS"),
    ("gp_candy_shelf_row", (0, 0.27, 7.6), (19.2, 0.8), "+Y", "SWEETS"),
    ("gp_pen_sign", (0, -0.32, 1.6), (18.4, 2.3), "-Y", "LOST & FOUND"),
    ("gp_pen_exit_gate", (0, 2.95, 4.0), (4.0, 1.6), "-Y", "EXIT n"),
    ("gp_tunnel_mouth", (0, -1.24, 13.1), (16.0, 1.4), "-Y", "<NAME> TUNNEL"),
    ("gp_lobby_sign", (0, -0.32, 1.3), (13.0, 2.0), "-Y", "TUNNEL LOBBY"),
    ("gp_trolley_stop_pole", (0, -0.25, 9.0), (4.5, 1.6), "-Y", "TROLLEY"),
    ("gp_trolley_stop_pole", (0, 0.25, 9.0), (4.5, 1.6), "+Y", "TROLLEY"),
    ("gp_ride_garage", (0, -9.2, 10.08), (6.0, 0.6), "-Y", "RIDES"),
    ("gp_crate_dock", (0, -5.32, 6.1), (11.6, 1.8), "+Y", "CRATE DOCK"),
    ("gp_upgrade_board", (0, -0.56, 10.0), (13.0, 7.2), "-Y", "UPGRADES (board UI)"),
]


# =============================================================== mesh split / checks (pure Python)
def split_groups(mb):
    """{object suffix: faces}; groups over MESHPART_MAX_TRIS are chunked (Body, Body2, ...)."""
    by = {}
    for f in mb.faces:
        by.setdefault(parse(f[1])[0], []).append(f)
    out = {}
    for g in sorted(by):
        cur, n, k = [], 0, 1
        for f in by[g]:
            t = len(f[0]) - 2
            if n + t > MESHPART_MAX_TRIS - 100 and cur:
                out[g if k == 1 else "%s%d" % (g, k)] = cur
                cur, n, k = [], 0, k + 1
            cur.append(f)
            n += t
        out[g if k == 1 else "%s%d" % (g, k)] = cur
    return out


def bounds_of(faces):
    xs = [p[0] for f in faces for p in f[0]]
    ys = [p[1] for f in faces for p in f[0]]
    zs = [p[2] for f in faces for p in f[0]]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def face_area(pts):
    n = K._newell(pts)
    return 0.5 * math.sqrt(K._dot(n, n))


def baked_area(mb):
    return sum(face_area(f[0]) for f in mb.faces if parse(f[1])[1] != "glow")


def roblox_c_s(lo, hi):
    return H.roblox_box(lo, hi)


def build_all():
    return {n: f() for n, f, _, _, _, _ in ASSETS}


def run_checks(mbs):
    errs, warns, rows = [], [], {}
    for n, fam, bud in ((a[0], a[2], a[3]) for a in ASSETS):
        mb = mbs[n]
        t = mb.tris()
        parts = {k: sum(len(f[0]) - 2 for f in v) for k, v in split_groups(mb).items()}
        lo, hi = bounds_of(mb.faces)
        rows[n] = dict(family=fam, tris=t, budget=bud, parts=parts,
                       size_roblox=[round(hi[0] - lo[0], 2), round(hi[2] - lo[2], 2), round(hi[1] - lo[1], 2)])
        if t > bud:
            errs.append("%s LOD0 %d > budget %d" % (n, t, bud))
        if len(COLLISION.get(n, [])) > 8:
            errs.append("%s collision > 8" % n)
        if n not in COLLISION and n not in GRAYBOX_COLLISION and n not in NO_COLLISION:
            errs.append("%s has no collision rule" % n)
        for name, x0, y0, z0, x1, y1, z1 in COLLISION.get(n, []):
            over = max(lo[0] - x0, x1 - hi[0], lo[1] - y0, y1 - hi[1])
            if over > 1.2:
                warns.append("%s collision %s extends %.1f past the mesh" % (n, name, over))
    return errs, warns, rows


def run_dry():
    mbs = build_all()
    errs, warns, rows = run_checks(mbs)
    print("Gameplay props kit (dry run): %d assets" % len(ASSETS))
    for n, r in rows.items():
        print("  %-26s %-8s LOD0 %5d / %5d  %s  size %s" % (n, r["family"], r["tris"], r["budget"], r["parts"], r["size_roblox"]))
    for fam in FAMILIES:
        area = sum(baked_area(mbs[n]) for n in BUILDERS if FAMILY[n] == fam)
        print("  family %-9s baked surface %7.0f sq studs -> ~%.0f px/stud at %d (65%% pack)" %
              (fam, area, math.sqrt(BAKE_SIZE * BAKE_SIZE * 0.65 / max(area, 1)), BAKE_SIZE))
    print("  total LOD0 %d" % sum(r["tris"] for r in rows.values()))
    for w in warns:
        print("  warn:", w)
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


# =============================================================== Blender: source maps + materials
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    h = h.lstrip("#")
    return tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def gen_sources(src_dir, regen):
    os.makedirs(src_dir, exist_ok=True)
    made = 0
    for i, name in enumerate(sorted(SOURCES)):
        paths = {m: os.path.join(src_dir, "src_%s_%s.png" % (name, m)) for m in ("Color", "Normal", "Roughness", "Metalness")}
        if not regen and all(os.path.exists(p) for p in paths.values()):
            continue
        col, h, r, m, tgt = _src(name, SRC_SIZE, 3000 + i * 37)
        K.save_png(paths["Color"], col)
        K.save_png(paths["Normal"], K.normal_map(h, tgt), True)
        K.save_png(paths["Roughness"], r, True)
        K.save_png(paths["Metalness"], m, True)
        made += 1
    print("[src] %d source sets written (%d total) in %s" % (made, len(SOURCES), src_dir))


class G:
    """Tiny node-graph helper."""

    def __init__(self, nt):
        self.nt, self.N, self.L = nt, nt.nodes, nt.links

    def node(self, kind, **props):
        nd = self.N.new(kind)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.L.new(a, b)

    def _in(self, sock, v):
        if hasattr(v, "is_output"):
            self.link(v, sock)
        else:
            sock.default_value = v

    def vm(self, op, a, b=None, c=None):
        nd = self.node("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self._in(nd.inputs[i], v)
        return nd.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else nd.outputs["Vector"]

    def m(self, op, a, b=None, c=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self._in(nd.inputs[i], v)
        return nd.outputs[0]

    def mr(self, v, a, b, c, d, smooth=False):
        nd = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR", clamp=True)
        self._in(nd.inputs[0], v)
        for i, x in enumerate((a, b, c, d)):
            nd.inputs[i + 1].default_value = x
        return nd.outputs[0]

    def mix(self, a, b, f):
        return self.vm("MULTIPLY_ADD", self.vm("SUBTRACT", b, a), f, a)

    def noise(self, vec, scale, detail):
        nd = self.node("ShaderNodeTexNoise")
        self.link(vec, nd.inputs["Vector"])
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        return nd.outputs["Fac"]


def src_material(src, tint, src_dir):
    import bpy
    name = "gpsrc_%s_%s" % (src, (tint or "none").lstrip("#"))
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    g = G(mat.node_tree)
    for nd in list(g.N):
        g.N.remove(nd)
    out = g.node("ShaderNodeOutputMaterial", name="GP_OUT")
    bsdf = g.node("ShaderNodeBsdfPrincipled", name="GP_BSDF")
    g.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    uv = g.node("ShaderNodeUVMap", uv_map="UVMap")

    def img(m, nonc):
        t = g.node("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(src_dir, "src_%s_%s.png" % (src, m)), check_existing=True)
        if nonc:
            t.image.colorspace_settings.name = "Non-Color"
        t.extension = "REPEAT"
        g.link(uv.outputs["UV"], t.inputs["Vector"])
        return t.outputs["Color"]
    tcol, trough, tmetal, tnrm = img("Color", False), img("Roughness", True), img("Metalness", True), img("Normal", True)
    nm = g.node("ShaderNodeNormalMap", uv_map="UVMap")
    g.link(tnrm, nm.inputs["Color"])
    bev = g.node("ShaderNodeBevel", samples=8)
    bev.inputs["Radius"].default_value = 0.045
    g.link(nm.outputs["Normal"], bev.inputs["Normal"])
    g.link(bev.outputs["Normal"], bsdf.inputs["Normal"])
    kind = SOURCES[src][1]
    wear_k, wear_col, ao_floor, grime_k = WEAR[kind]
    geo = g.node("ShaderNodeNewGeometry")
    bev2 = g.node("ShaderNodeBevel", samples=8)
    bev2.inputs["Radius"].default_value = 0.08
    dot = g.vm("DOT_PRODUCT", bev2.outputs["Normal"], geo.outputs["True Normal"])
    edge = g.m("MULTIPLY", g.m("SUBTRACT", 1.0, dot), 9.0, clamp=True)
    aon = g.node("ShaderNodeAmbientOcclusion", samples=16, only_local=False)
    aon.inputs["Distance"].default_value = 0.7
    ao = aon.outputs["AO"]
    convex = g.m("MULTIPLY", edge, g.mr(ao, 0.72, 0.95, 0.0, 1.0, True))
    obj = g.node("ShaderNodeTexCoord").outputs["Object"]
    n_var, n_spl, n_fine = g.noise(obj, 0.35, 2.0), g.noise(obj, 1.4, 4.0), g.noise(obj, 7.0, 3.0)
    z = g.node("ShaderNodeSeparateXYZ")
    g.link(obj, z.inputs[0])
    ground = g.mr(z.outputs["Z"], 0.0, 0.9, 1.0, 0.0)
    grime = g.m("MULTIPLY", g.m("ADD", g.m("MULTIPLY", g.m("SUBTRACT", 1.0, ao), 1.4), g.m("MULTIPLY", ground, 0.6)),
                g.mr(n_spl, 0.3, 0.7, 0.35, 1.25), clamp=True)
    wear = g.m("MULTIPLY", g.m("MULTIPLY", convex, g.mr(n_fine, 0.35, 0.65, 0.15, 1.0)), wear_k, clamp=True)
    nz = g.node("ShaderNodeSeparateXYZ")
    g.link(geo.outputs["True Normal"], nz.inputs[0])
    dust = g.m("MULTIPLY", g.mr(nz.outputs["Z"], 0.65, 1.0, 0.0, 1.0), g.mr(n_spl, 0.45, 0.75, 0.0, 0.14 * grime_k))
    base = g.vm("MULTIPLY", tcol, hex_lin(tint) if tint else (1.0, 1.0, 1.0))
    base = g.vm("SCALE", base, None)
    sc = base.node
    g.link(g.m("MULTIPLY_ADD", n_var, 0.2, 0.9), sc.inputs["Scale"])
    wc = wear_col if wear_col else g.vm("MULTIPLY_ADD", base, (1.35, 1.32, 1.28), (0.03, 0.03, 0.03))
    c1 = g.mix(base, wc, wear)
    c2 = g.mix(c1, g.vm("MULTIPLY", base, (0.42, 0.36, 0.3)), g.m("MULTIPLY", grime, 0.7 * grime_k))
    c3 = g.vm("SCALE", c2, None)
    g.link(g.mr(ao, 0.0, 1.0, ao_floor, 1.0), c3.node.inputs["Scale"])
    c4 = g.mix(c3, (0.74, 0.69, 0.6), dust)
    g.link(c4, bsdf.inputs["Base Color"])
    r1 = g.m("ADD", trough, g.m("ADD", g.m("MULTIPLY", grime, 0.12), g.m("MULTIPLY", dust, 2.0)), clamp=True)
    if kind in ("metal",):
        r1 = g.m("SUBTRACT", r1, g.m("MULTIPLY", wear, 0.12), clamp=True)
    elif kind in ("paint", "enamel"):
        r1 = g.m("ADD", r1, g.m("MULTIPLY", wear, 0.25), clamp=True)
    g.link(r1, bsdf.inputs["Roughness"])
    m1 = g.m("ADD", tmetal, g.m("MULTIPLY", wear, 0.85 if kind == "enamel" else 0.0), clamp=True)
    g.link(m1, bsdf.inputs["Metallic"])
    c4.node.name, r1.node.name, m1.node.name = "GP_COLOR", "GP_ROUGH", "GP_METAL"
    emit = g.node("ShaderNodeEmission", name="GP_EMIT")
    emit.inputs["Strength"].default_value = 1.0
    return mat


def glow_material(tint):
    import bpy
    name = "gp_glow_%s" % tint.lstrip("#")
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    c = hex_lin(tint) + (1.0,)
    bs.inputs["Base Color"].default_value = c
    for key in ("Emission Color", "Emission"):
        if key in bs.inputs:
            bs.inputs[key].default_value = c
            break
    if "Emission Strength" in bs.inputs:
        bs.inputs["Emission Strength"].default_value = 5.0
    return mat


def route(mat, channel):
    """channel None = BSDF (normal bake), else 'Color' | 'Roughness' | 'Metalness' through the emission node."""
    nt = mat.node_tree
    out, emit = nt.nodes["GP_OUT"], nt.nodes["GP_EMIT"]
    for lk in list(emit.inputs["Color"].links):
        nt.links.remove(lk)
    if channel is None:
        nt.links.new(nt.nodes["GP_BSDF"].outputs["BSDF"], out.inputs["Surface"])
        return
    src = {"Color": "GP_COLOR", "Roughness": "GP_ROUGH", "Metalness": "GP_METAL"}[channel]
    nt.links.new(nt.nodes[src].outputs[0], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])


def make_object(name, faces, coll, src_dir):
    import bpy
    import bmesh
    import pbr_bake
    keys, verts, polys, uvs, mi = [], [], [], [], []
    for pts, fam, _ in faces:
        g, src, tint = parse(fam)
        key = (src, tint)
        if key not in keys:
            keys.append(key)
        i0 = len(verts)
        verts.extend(pts)
        polys.append(list(range(i0, i0 + len(pts))))
        uvs.extend(src_uv(pts, src) if src != "glow" else [(0.0, 0.0)] * len(pts))
        mi.append(keys.index(key))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], polys)
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", [c for p in uvs for c in p])
    for src, tint in keys:
        me.materials.append(glow_material(tint) if src == "glow" else src_material(src, tint, src_dir))
    me.polygons.foreach_set("material_index", mi)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    pbr_bake.shade(ob, 35.0)
    soft = {i for i, (src, _) in enumerate(keys) if src in SMOOTH_SRC}
    if soft:
        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            if e.link_faces and all(fc.material_index in soft for fc in e.link_faces):
                e.smooth = True
        bm.to_mesh(me)
        bm.free()
        me.update()
    return ob


def setup_gpu(cpu=False):
    import bpy
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    if cpu:
        scene.cycles.device = "CPU"
        return "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for t in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = t
                prefs.get_devices()
                ok = False
                for d in prefs.devices:
                    d.use = d.type == t
                    ok = ok or d.use
                if ok:
                    scene.cycles.device = "GPU"
                    return t
            except (TypeError, ValueError):
                continue
    except Exception as exc:                       # noqa: BLE001
        print("[gpu] fallback to CPU:", exc)
    scene.cycles.device = "CPU"
    return "CPU"


def _select(objs, active):
    import bpy
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    vl.objects.active = active


def cull_buried(objs):
    """Delete faces buried inside the asset's own solids (overlapping kit boxes): a face goes only if every sample
    point on it, ray-cast along 3 directions in its normal hemisphere, hits the BACK of another face. Saves tris and
    atlas space, never opens visible holes (partially covered faces stay)."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    verts, polys = [], []
    for o in objs:
        me = o.data
        base = len(verts)
        verts.extend([o.matrix_world @ v.co for v in me.vertices])
        polys.extend([[base + i for i in p.vertices] for p in me.polygons])
    tree = BVHTree.FromPolygons(verts, polys, all_triangles=False, epsilon=0.0)
    removed = 0
    for o in objs:
        if o.name.split("_")[-1].startswith("Glow"):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        kill = []
        for f in bm.faces:
            n = f.normal.normalized()
            if n.length < 0.5:
                continue
            t1 = n.orthogonal().normalized()
            t2 = n.cross(t1)
            c = f.calc_center_median()
            pts = [c] + [c.lerp(v.co, 0.75) for v in f.verts]
            dirs = [n, (n + t1 * 0.9).normalized(), (n - t1 * 0.6 + t2 * 0.7).normalized(), (n - t2 * 0.9).normalized()]
            buried = True
            for p in pts:
                for d in dirs:
                    hit = tree.ray_cast(o.matrix_world @ (p + n * 0.004), d, 200.0)
                    if hit[0] is None or hit[1].dot(d) <= 0.0:
                        buried = False
                        break
                if not buried:
                    break
            if buried:
                kill.append(f)
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            removed += len(kill)
            bm.to_mesh(o.data)
            o.data.update()
        bm.free()
    return removed


def shrink_down_faces(objs, k=0.4, sw=None):
    """Undersides (normal z < -0.7) are rarely seen: scale their BakeUV faces about their own centre before packing."""
    import bmesh
    for o in objs:
        low = (sw or {}).get(o.name, set())
        bm = bmesh.new()
        bm.from_mesh(o.data)
        lay = bm.loops.layers.uv.get("BakeUV")
        for f in bm.faces:
            if f.normal.z < -0.7 and f.index not in low:
                uv = [l[lay].uv.copy() for l in f.loops]
                cx = sum(t.x for t in uv) / len(uv)
                cy = sum(t.y for t in uv) / len(uv)
                for l in f.loops:
                    l[lay].uv.x = cx + (l[lay].uv.x - cx) * k
                    l[lay].uv.y = cy + (l[lay].uv.y - cy) * k
        bm.to_mesh(o.data)
        bm.free()


def tinted_copy(mat, hexv):
    m2 = mat.copy()
    m2.name = mat.name + "_" + hexv.lstrip("#")
    nt = m2.node_tree
    bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    lk = bsdf.inputs["Base Color"].links[0]
    src = lk.from_socket
    nt.links.remove(lk)
    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "MULTIPLY"
    nt.links.new(src, vm.inputs[0])
    vm.inputs[1].default_value = hex_lin(hexv)
    nt.links.new(vm.outputs["Vector"], bsdf.inputs["Base Color"])
    return m2


SWATCH_MAX = 1.3        # connected parts smaller than this (studs) share a swatch cell instead of their own UV island
KEEP_ISLAND_SRC = {"bread", "cookie", "crumbs", "burlap", "canvas", "flour"}   # small food / fabric keep real islands


def swatch_faces(o):
    """Face indices that bake into shared swatch cells: glossy low-detail materials (candy, plastic, glass), undersides
    (normal z < -0.7, rarely seen) and every small connected part (shelf products, knobs, gumballs, bulbs). Tiny islands
    waste most of their space on margins."""
    import bmesh
    low = {i for i, sl in enumerate(o.material_slots) if sl.material and any(
        sl.material.name.startswith("gpsrc_%s_" % s) for s in LOWDETAIL_SRC)}
    keep = {i for i, sl in enumerate(o.material_slots) if sl.material and any(
        sl.material.name.startswith("gpsrc_%s_" % s) for s in KEEP_ISLAND_SRC)}
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    out, seen = set(), set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        comp, stack = [], [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        vs = [v.co for f in comp for v in f.verts]
        ext = max(max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3))
        if ext < SWATCH_MAX and not any(f.material_index in keep for f in comp):
            out.update(f.index for f in comp)
    out.update(f.index for f in bm.faces if f.material_index in low or f.normal.z < -0.7)
    bm.free()
    return out


def _select_faces(objs, sw):
    for o in objs:
        me = o.data
        sel = [p.index not in sw[o.name] for p in me.polygons]
        vsel = [False] * len(me.vertices)
        for p, s in zip(me.polygons, sel):
            if s:
                for v in p.vertices:
                    vsel[v] = True
        me.polygons.foreach_set("select", sel)
        me.vertices.foreach_set("select", vsel)
        me.edges.foreach_set("select", [vsel[e.vertices[0]] and vsel[e.vertices[1]] for e in me.edges])
        me.update()


def shelf_pack(objs, sw, width, margin=6.0 / 1024):
    """Deterministic shelf packer over BakeUV islands (UV-connected faces, all objects together) into
    [0, width] x [0, 1]: islands laid long side horizontal, sorted by height, uniform scale found by bisection.
    Replaces bpy.ops.uv.pack_islands, which left large parts of the atlas empty with many small islands."""
    import bmesh
    bms, isl = {}, []
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        lay = bm.loops.layers.uv.get("BakeUV")
        bms[o.name] = (bm, lay)
        par = list(range(len(bm.faces)))

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for e in bm.edges:
            ls = e.link_loops
            if len(ls) != 2:
                continue
            l1, l2 = ls
            if l1.face.index in sw[o.name] or l2.face.index in sw[o.name]:
                continue
            if (l1[lay].uv - l2.link_loop_next[lay].uv).length < 1e-5 and (l1.link_loop_next[lay].uv - l2[lay].uv).length < 1e-5:
                par[find(l1.face.index)] = find(l2.face.index)
        groups = {}
        for f in bm.faces:
            if f.index not in sw[o.name]:
                groups.setdefault(find(f.index), []).append(f)
        for fs in groups.values():
            us = [l[lay].uv.x for f in fs for l in f.loops]
            vs = [l[lay].uv.y for f in fs for l in f.loops]
            w, h = max(us) - min(us), max(vs) - min(vs)
            rot = h > w
            isl.append(dict(o=o.name, faces=fs, x0=min(us), y0=min(vs), w=max(w, h) if rot else w, h=min(w, h) if rot else h,
                            rot=rot, sw=w, sh=h))
    isl.sort(key=lambda d: -d["h"])

    def layout(s, place=False):
        x = y = rowh = 0.0
        for d in isl:
            w, h = d["w"] * s + margin, d["h"] * s + margin
            if x + w > width and x > 0:
                y += rowh
                x, rowh = 0.0, 0.0
            if place:
                d["ox"], d["oy"] = x + margin / 2, y + margin / 2
            x += w
            rowh = max(rowh, h)
        return y + rowh
    lo, hi = 0.0, 50.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if layout(mid) <= 1.0:
            lo = mid
        else:
            hi = mid
    s = lo
    layout(s, place=True)
    for d in isl:
        bm, lay = bms[d["o"]]
        for f in d["faces"]:
            for l in f.loops:
                u, v = l[lay].uv.x - d["x0"], l[lay].uv.y - d["y0"]
                if d["rot"]:
                    u, v = v, d["sw"] - u
                l[lay].uv = (d["ox"] + u * s, d["oy"] + v * s)
    for o in objs:
        bm, lay = bms[o.name]
        bm.to_mesh(o.data)
        bm.free()
    return len(isl)


def unwrap_family(objs):
    """Shared atlas UVs ('BakeUV'): Smart UV, uniform texel density, packed together. Swatch faces
    (see swatch_faces) overlap in one small cell per material in a strip on the right edge; the packed islands get
    the rest. Returns {object name: swatch face indices}."""
    import bpy
    import bmesh
    for o in objs:
        uvl = o.data.uv_layers.new(name="BakeUV")
        o.data.uv_layers.active = uvl
        uvl.active_render = True
    sw = {o.name: swatch_faces(o) for o in objs}
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    _select_faces(objs, sw)
    _select(objs, objs[0])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(80.0), island_margin=0.0, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    names = sorted({o.material_slots[o.data.polygons[i].material_index].material.name for o in objs for i in sw[o.name]})
    rows = 32
    ncol = max(1, int(math.ceil(len(names) / float(rows)))) if names else 0
    cs = 1.0 / rows
    x_main = 1.0 - ncol * cs - (0.003 if names else 0.0)
    cell = {n: (x_main + 0.003 + (k // rows) * cs, (k % rows) * cs) for k, n in enumerate(names)}
    n_isl = shelf_pack(objs, sw, x_main)
    print("[uv] %d islands packed, %d swatch materials" % (n_isl, len(names)))
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        lay, src = bm.loops.layers.uv.get("BakeUV"), bm.loops.layers.uv.get("UVMap")
        for f in bm.faces:
            if f.index in sw[o.name]:
                cx, cy = cell[o.material_slots[f.material_index].material.name]
                for l in f.loops:
                    u, v = l[src].uv
                    l[lay].uv = (cx + cs * (0.2 + 0.6 * (u % 1.0)), cy + cs * (0.2 + 0.6 * (v % 1.0)))
        bm.to_mesh(o.data)
        bm.free()
    return sw


def texel_density(objs, size, sw):
    """(px per stud on packed faces, UV fill of packed faces)."""
    import bmesh
    a3, a2 = 0.0, 0.0
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        lay = bm.loops.layers.uv.get("BakeUV")
        for f in bm.faces:
            if f.index in sw[o.name]:
                continue
            a3 += f.calc_area()
            uv = [l[lay].uv for l in f.loops]
            s = 0.0
            for i in range(len(uv)):
                s += uv[i].x * uv[(i + 1) % len(uv)].y - uv[(i + 1) % len(uv)].x * uv[i].y
            a2 += abs(s) / 2
        bm.free()
    return round(math.sqrt(a2 * size * size / max(a3, 1e-6)), 1), round(a2, 3)


def bake_family(fam, objs, tex_dir, samples):
    """Bake Color / Normal / Roughness / Metalness at 1024 into one shared atlas, then ship at MAP_SIZE. A Metalness map
    that is ~0 everywhere is not written (SurfaceAppearance without MetalnessMap)."""
    import bpy
    scene = bpy.context.scene
    scene.render.bake.margin = 2  # < half the 6 px island gap: per-object dilation must not overwrite neighbours
    try:
        scene.render.bake.margin_type = "EXTEND"
    except (AttributeError, TypeError):
        pass
    scene.render.bake.target = "IMAGE_TEXTURES"
    scene.render.bake.use_clear = True
    try:
        scene.cycles.use_denoising = False
    except AttributeError:
        pass
    mats = []
    for o in objs:
        for s in o.material_slots:
            if s.material and s.material.name.startswith("gpsrc_") and s.material not in mats:
                mats.append(s.material)
    paths = {}
    for m_name in ("Color", "Normal", "Roughness", "Metalness"):
        nonc = m_name != "Color"
        iname = "gp_%s_%s" % (fam.lower(), m_name)
        old = bpy.data.images.get(iname)
        if old:
            bpy.data.images.remove(old)
        img = bpy.data.images.new(iname, BAKE_SIZE, BAKE_SIZE, alpha=False)
        img.generated_color = (0.5, 0.5, 1.0, 1.0) if m_name == "Normal" else (0.0, 0.0, 0.0, 1.0)
        if nonc:
            img.colorspace_settings.name = "Non-Color"
        for mat in mats:
            nt = mat.node_tree
            nd = nt.nodes.get("GP_BAKE") or nt.nodes.new("ShaderNodeTexImage")
            nd.name = "GP_BAKE"
            nd.image = img
            for n in nt.nodes:
                n.select = False
            nd.select = True
            nt.nodes.active = nd
            route(mat, None if m_name == "Normal" else m_name)
        scene.cycles.samples = {"Color": samples, "Roughness": max(8, samples // 2), "Normal": 16, "Metalness": 8}[m_name]
        _select(objs, objs[0])
        if m_name == "Normal":
            scene.render.bake.normal_space = "TANGENT"
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=2, use_clear=True)
        else:
            bpy.ops.object.bake(type="EMIT", margin=2, use_clear=True)
        p = os.path.join(tex_dir, "gp_%s_%s.png" % (fam.lower(), m_name))
        if m_name == "Metalness":
            import numpy as np
            px = np.empty(BAKE_SIZE * BAKE_SIZE * 4, np.float32)
            img.pixels.foreach_get(px)
            if float(np.percentile(px.reshape(-1, 4)[:, 0], 99.5)) < 0.04:
                if os.path.exists(p):
                    os.remove(p)
                print("[bake] %s Metalness ~0 everywhere: map dropped" % fam)
                continue
        size = MAP_SIZE[m_name]
        if size != BAKE_SIZE:
            img.scale(size, size)
        img.filepath_raw = p
        img.file_format = "PNG"
        img.save()
        img.filepath = p
        paths[m_name] = p
        print("[bake] %s %s %d" % (fam, m_name, size))
    for mat in mats:
        route(mat, None)
    return paths


def family_material(fam, paths):
    """Image-based material the FBX / Studio import sees (no Metalness link when the map was dropped)."""
    import bpy
    name = "gp_%s_PBR" % fam.lower()
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(key, nonc):
        img = bpy.data.images.load(paths[key], check_existing=True)
        if nonc:
            img.colorspace_settings.name = "Non-Color"
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        return t.outputs["Color"]
    nt.links.new(tex("Color", False), bsdf.inputs["Base Color"])
    nt.links.new(tex("Roughness", True), bsdf.inputs["Roughness"])
    if "Metalness" in paths:
        nt.links.new(tex("Metalness", True), bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Metallic"].default_value = 0.0
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex("Normal", True), nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def finalize_uv(o, mat):
    me = o.data
    me.uv_layers.remove(me.uv_layers["UVMap"])
    me.uv_layers["BakeUV"].name = "UVMap"
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.materials.clear()
    me.materials.append(mat)
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.update()


def finalize_glow(o):
    """Glow parts keep one emissive material (Neon in Studio), UVs zeroed, single slot per tint is fine."""
    o.data.uv_layers["UVMap"].name = "UVMap"


# =============================================================== Blender: run
def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    folder = os.path.join(out, NAME)
    tex_dir = os.path.join(folder, "textures")
    src_dir = os.path.join(folder, "_src_textures")
    os.makedirs(tex_dir, exist_ok=True)
    pbr_bake.clear_scene()
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    gen_sources(src_dir, args.regen_textures)
    dev = setup_gpu(args.cpu)
    print("[bake] device", dev)
    mbs = build_all()
    errs, warns, rows = run_checks(mbs)
    only = set(args.only.split(",")) if args.only else set(FAMILIES)
    objs, glows, fam_info = {}, {}, {}
    for fi, fam in enumerate(FAMILIES):
        if fam not in only:
            continue
        names = [a[0] for a in ASSETS if a[2] == fam]
        baked = []
        for ai, n in enumerate(names):
            coll = H.make_collection(n)
            parts = split_groups(mbs[n])
            o0 = {}
            for g, faces in parts.items():
                o = make_object("%s_%s" % (n, g), faces, coll, src_dir)
                o.location = (fi * 400.0, ai * 45.0, 0.0)
                o0[g] = o
            bpy.context.view_layer.update()
            culled = cull_buried(list(o0.values()))
            rows[n]["culled_faces"] = culled
            baked.extend(o for g, o in o0.items() if not g.startswith("Glow"))
            objs[n] = (coll, o0)
        sw = unwrap_family(baked)
        dens, uv_used = texel_density(baked, BAKE_SIZE, sw)
        paths = bake_family(fam, baked, tex_dir, args.bake_samples)
        mat = family_material(fam, paths)
        for o in baked:
            finalize_uv(o, mat)
        fam_info[fam] = dict(px_per_stud=dens, uv_fill=uv_used, maps={k: os.path.relpath(v, folder) for k, v in paths.items()},
                             assets=names)
        print("[family] %s: %d objects, %.1f px/stud, uv fill %.2f" % (fam, len(baked), dens, uv_used))
    paths_fbx, centres, lod1c = {}, [], {}
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    for n, (coll, o0) in objs.items():
        for o in o0.values():
            o.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
        o1 = {}
        for g, o in o0.items():
            ratio = 0.5 if K.tri_count(o) > 60 else 1.0
            o1[g] = pbr_bake.make_lod(o, ratio)
        H.hide(list(o1.values()))
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, n + ".fbx"), os.path.join(folder, n + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=False)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths_fbx[n], paths_fbx[n + "_LOD1"] = p0, p1
        rows[n].update(tris_lod0=t(o0), tris_lod1=t(o1), meshparts={o.name: K.tri_count(o) for o in o0.values()})
        if rows[n]["tris_lod0"] > BUDGET[n]:
            errs.append("%s LOD0 %d > %d" % (n, rows[n]["tris_lod0"], BUDGET[n]))
        if max(rows[n]["meshparts"].values()) > MESHPART_MAX_TRIS:
            errs.append("%s MeshPart > %d tris" % (n, MESHPART_MAX_TRIS))
        for g, faces in split_groups(mbs[n]).items():
            lo, hi = bounds_of(faces)
            c, s = H.roblox_box(lo, hi)
            centres.append(dict(meshpart="%s_%s" % (n, g), centre=c, size=s))
        objs[n] = (coll, o0)
    note = "offsets from each asset pivot (bottom centre unless the asset's placement says otherwise); Roblox axes X, Y up, Z = -Blender Y"
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), centres, note)
    rb = lambda boxes: [dict(name=nm, size=[round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3)],  # noqa: E731
                             offset=[round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round(-(y0 + y1) / 2, 3)])
                        for nm, x0, y0, z0, x1, y1, z1 in boxes]
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note=note, boxes={n: rb(v) for n, v in COLLISION.items()},
                       keep_graybox_part=sorted(GRAYBOX_COLLISION), none=sorted(NO_COLLISION),
                       rules="Box Parts: Anchored, Transparency 1, CanTouch false, CanQuery true only for walls/LOS blockers. "
                             "keep_graybox_part: the existing graybox Part stays as the collider (set Transparency 1). "
                             "Visual MeshParts: CanCollide/CanTouch/CanQuery false, CollisionFidelity Box."), fh, indent=2)
    layout = dict(
        conventions=__doc__.split("Conventions:")[1].split("Outputs")[0].strip(),
        assets=[dict(mesh=a[0], family=a[2], replaces=a[4], placement=a[5]) for a in ASSETS],
        text_plates=[dict(mesh=m, offset=[round(c[0], 3), round(c[2], 3), round(-c[1], 3)], size=list(sz),
                          face="+Z (front)" if f == "-Y" else "-Z (back)", text=tx) for m, c, sz, f, tx in PLATES],
        glow="*_Glow MeshParts: Material Neon, no SurfaceAppearance, Color = the bulb tint in the FBX material name "
             "(gp_glow_<hex>). Lights: oven embers 255,154,74; night light / beacon lens 255,241,200 / 159,212,255 "
             "(+ the existing SpotLight / PointLight, Shadows false); pantry door gem = key colour.",
        motion=["gp_crumb_jar_Lid: separate MeshPart, pop/tilt tween on collect",
                "gp_pantry_door_*: hinge at local x -3 (left edge), swing 100 deg toward local -Z on open",
                "gp_patrol_beacon_Glow: client-side slow pulse", "gp_swap_cart_*: frame + one canopy colourway per cart"],
        groupings=dict(lost_found_pen="16 x gp_pen_floor_7 (7-grid), 16 x gp_pen_wall_7 (4 per side, centres at +-10.5 / +-3.5 on "
                                      "the wall line), 4 x gp_pen_corner_post, 4 x gp_pen_roof_14 (yaw 0/90/180/270 about "
                                      "the pen centre), gp_pen_sign at the PenSign, 3 x gp_pen_exit_gate",
                       tunnel_lobby="16 x gp_lobby_floor_7, 16 x gp_lobby_ceiling_7, 16 x gp_lobby_wall_6 (4 per side, inner "
                                    "faces at +-13), gp_lobby_lamp, gp_lobby_sign",
                       zone_interior="gp_int_wall_* along every shell wall run (8 grid), gp_int_doorway_8x16 at each 8 x 10 "
                                     "doorway, gp_int_floor_* on the FloorPad, gp_int_ceiling_8 at the shell height, "
                                     "gp_int_corner_16 in corners"),
        import_checklist=[
            "Import each FBX with the repo importer preset (scale 0.01 FBX = 1 stud, -Z forward, Y up); LOD1 is optional "
            "(RenderFidelity Automatic also makes LODs).",
            "Upload the maps per family once (textures/gp_<family>_*.png; Color 1024, Normal 512, Roughness + Metalness 256; no Metalness file = leave MetalnessMap empty). "
            "One SurfaceAppearance per family, reused by every MeshPart of that family (instancing).",
            "Visual MeshParts: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box, RenderFidelity Automatic, "
            "CastShadow off for pieces < 4 studs (pads, jars, crates, lamps, signs).",
            "Collision from _Collision.json (box Parts, Transparency 1) or keep the listed graybox Parts invisible.",
            "*_Glow MeshParts: Material Neon, no SurfaceAppearance.",
            "Signs: invisible plate Parts + SurfaceGui per _Layout.json text_plates (size x 0.05, 0.05 proud of the face).",
            "Upload each mesh once and Clone() per placement; heist interiors stream with their zone model (Atomic).",
        ],
        families=fam_info,
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    sizes = {k: H.fbx_size_mb(v) for k, v in paths_fbx.items()}
    mb = lambda px: px * px * 4 * 4 / 3.0 / 2 ** 20  # noqa: E731  RGBA8 + mips (PERF_BUDGET 6)
    per_fam = {fm: round(sum(mb(MAP_SIZE[k]) for k in fi["maps"]), 2) for fm, fi in fam_info.items()}
    for fm, fi in fam_info.items():
        fi["memory_mb"] = per_fam[fm]
    report = dict(name=NAME, assets=rows, families=fam_info, total_unique_lod0=sum(r.get("tris_lod0", r["tris"]) for r in rows.values()),
                  texture_memory_mb=dict(per_family=per_fam, total=round(sum(per_fam.values()), 1),
                                         before=dict(per_family=13.33, atlases=9, total=120.0,
                                                     note="v1: 9 atlases, Color + Normal 1024, Roughness + Metalness 512"),
                                         note="RGBA8 + mips estimate (PERF_BUDGET 6), worst case all atlases loaded"),
                  fbx_mb=sizes, warnings=warns, errors=errs)
    with open(os.path.join(folder, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, NAME + ".blend"))
    print("")
    print("Gameplay props kit")
    for n, r in rows.items():
        if "tris_lod0" in r:
            print("  %-26s %-8s LOD0 %5d LOD1 %5d MP %d" % (n, r["family"], r["tris_lod0"], r["tris_lod1"], len(r["meshparts"])))
    for w in warns:
        print("  warn:", w)
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        prev = os.path.join(out, "previews")
        os.makedirs(prev, exist_ok=True)
        render_sheet(objs, [a[0] for a in ASSETS if a[0] in objs], os.path.join(prev, NAME + ".png"),
                     os.path.join(folder, "_tmp_contact"), res=320, cols=8)
        render_closeups(objs, os.path.join(prev, NAME + "_closeups.png"), os.path.join(folder, "_tmp_close"))
    return bool(errs)


# =============================================================== previews
def _studio_setup(res):
    import bpy
    import pbr_bake
    scene = bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=True)
    for attr, val in (("taa_render_samples", 48), ("use_raytracing", True), ("use_gtao", True)):
        try:
            setattr(scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    scene.render.resolution_x = scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    return pbr_bake._studio(scene)


def _frame(names, objs, view, scene_objs, backdrop, cam, lights, target=None, radius=None, lens=None):
    import pbr_bake
    from mathutils import Vector
    show = [o for n in names for o in objs[n][1].values()]
    for o in scene_objs:
        o.hide_render = o not in show
    cs = [o.matrix_world @ Vector(c) for o in show for c in o.bound_box]
    lo = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
    hi = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
    center = Vector(target) if target else (lo + hi) / 2.0
    rad = radius or max((hi - lo).length / 2.0, 0.5)
    span = max((hi - lo).length, 4.0) * 2.2
    v = Vector(view).normalized()
    backdrop.scale = (span, span, span)
    backdrop.rotation_euler = (0, 0, 0 if v.y < 0 else math.pi)
    backdrop.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2 + (span * 0.25 if v.y < 0 else -span * 0.25), lo.z - 0.01)
    cam.data.lens = lens or 60
    fov = 2.0 * math.atan(cam.data.sensor_width / (2.0 * cam.data.lens))
    cam.location = center + v * (rad / math.sin(fov / 2.0))
    pbr_bake._look_at(cam, center)
    sy = 1 if v.y < 0 else -1
    for (lo_obj, energy), off in zip(lights, ((2.2, -2.6 * sy, 3.0), (-3.0, -1.6 * sy, 1.4), (0.5, 3.0 * sy, 2.6))):
        lo_obj.location = center + Vector(off) * rad
        lo_obj.data.size = 2.0 * rad
        lo_obj.data.energy = 240.0 * energy * rad * rad
        pbr_bake._look_at(lo_obj, center)


def render_sheet(objs, names, out_png, tmp_dir, res=320, cols=8):
    import bpy
    import pbr_bake
    backdrop, cam, lights = _studio_setup(res)
    scene = bpy.context.scene
    scene_objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
    hidden = {o.name: o.hide_render for o in scene_objs}
    os.makedirs(tmp_dir, exist_ok=True)
    paths = []
    for n in names:
        group = [n]
        view = (0.5, 1.0, 0.45) if n in FRAME_ASSETS else (0.5, -1.0, 0.45)
        if n == "gp_night_light_head":
            view = (0.6, 1.0, 0.3)
        ways = [None]
        if n == "gp_swap_cart_canopy":
            group = [n, "gp_swap_cart_frame"]
            ways = sorted(CART_WAYS)
        for way in ways:
            paint = objs[n][1].get("Paint") if way else None
            keep = paint.data.materials[0] if paint else None
            if paint:
                paint.data.materials[0] = tinted_copy(keep, CART_WAYS[way])
            _frame(group, objs, view, scene_objs, backdrop, cam, lights)
            scene.render.filepath = os.path.join(tmp_dir, n + (("_" + way) if way else "") + ".png")
            bpy.ops.render.render(write_still=True)
            paths.append(scene.render.filepath)
            if paint:
                paint.data.materials[0] = keep
    for o in scene_objs:
        o.hide_render = hidden[o.name]
    for ob in list(backdrop.users_collection[0].objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    pbr_bake.contact_sheet(paths, out_png, tile=res, cols=cols)


CLOSEUPS = [  # assets, target (Blender, from pivot), view direction, radius, lens
    (["gp_bakery_oven"], (0.0, -3.3, 6.2), (0.35, -1.0, 0.25), 2.6, 70),
    (["gp_bakery_bread_rack"], (0.0, -3.5, 4.3), (1.0, -0.35, 0.35), 2.6, 70),
    (["gp_bakery_flour_sacks"], (0.0, -2.0, 1.8), (0.5, -1.0, 0.6), 2.6, 70),
    (["gp_swap_cart_frame", "gp_swap_cart_canopy"], (3.6, 1.2, 3.0), (0.7, 1.0, 0.25), 3.2, 70),
    (["gp_gumball_tower"], (0.0, -2.5, 7.0), (0.3, -1.0, 0.2), 3.2, 70),
    (["gp_candy_bin_wide"], (1.0, -2.0, 2.4), (0.3, -1.0, 0.7), 2.4, 70),
    (["gp_pen_wall_7"], (0.0, -0.5, 3.6), (0.4, -1.0, 0.3), 2.8, 70),
    (["gp_dock_crate"], (1.2, -1.2, 2.2), (0.8, -1.0, 0.55), 2.6, 70),
    (["gp_tunnel_mouth"], (-12.0, -1.0, 9.5), (0.5, -1.0, 0.15), 3.6, 70),
    (["gp_patrol_beacon"], (0.0, 0.0, 10.8), (0.5, -1.0, 0.2), 2.4, 70),
]


def render_closeups(objs, out_png, tmp_dir, res=448):
    import bpy
    import pbr_bake
    backdrop, cam, lights = _studio_setup(res)
    scene = bpy.context.scene
    scene_objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
    hidden = {o.name: o.hide_render for o in scene_objs}
    os.makedirs(tmp_dir, exist_ok=True)
    paths = []
    for i, (names, tgt, view, rad, lens) in enumerate(CLOSEUPS):
        if not all(n in objs for n in names):
            continue
        paint = objs[names[-1]][1].get("Paint")
        keep = paint.data.materials[0] if paint else None
        if paint:
            paint.data.materials[0] = tinted_copy(keep, CART_WAYS["a"])
        _frame(names, objs, view, scene_objs, backdrop, cam, lights, target=tgt, radius=rad, lens=lens)
        scene.render.filepath = os.path.join(tmp_dir, "close_%02d.png" % i)
        if paint:
            bpy.ops.render.render(write_still=True)
            paint.data.materials[0] = keep
            paths.append(scene.render.filepath)
            continue
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)
    for o in scene_objs:
        o.hide_render = hidden[o.name]
    for ob in list(backdrop.users_collection[0].objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    if paths:
        pbr_bake.contact_sheet(paths, out_png, tile=res, cols=5)


def main():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description="Build the Crumbton gameplay props kit.")
    p.add_argument("--out")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--regen-textures", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--only", default="")
    p.add_argument("--bake-samples", type=int, default=64)
    p.add_argument("--cpu", action="store_true")
    args = p.parse_args(argv)
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False
    if args.dry_run or not in_blender:
        failed = run_dry()
    else:
        if not args.out:
            print("error: --out <dir> is required")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
