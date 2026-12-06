"""Crumbton foliage kit: grass clumps, flower patches, bushes + trimmed hedge, four trees and a potted planter,
all on ONE shared 1024 foliage atlas (Color+alpha, Normal 512, Roughness 512). Realistic-stylized PBR, kid-safe,
original designs. 1 Blender unit = 1 stud, Z up, origin = bottom centre of each asset, front faces Blender -Y.

    blender --background --factory-startup --python build_foliage.py -- --out <dir>
    python build_foliage.py --dry-run          (tri counts / budgets only, no Blender)

Flags (after --): --no-previews  --no-fail

Assets (MeshPart = <asset>_<Group>; Group "Leaves"/"Grass"/"Flowers"/"Plant" are the wind-sway parts):
    fol_grass_clump_s   7 crossed blade cards, d ~2.2, h 1.4                      Grass
    fol_grass_clump_m   12 cards, d ~3.6, h 1.9                                  Grass
    fol_grass_patch_l   30 cards spread over 7 x 7 (one big clump = few instances) Grass
    fol_grass_tall      14 tall cards with seed heads, h 3.2                       Grass
    fol_flowers_sunny   grass + yellow/white/orange flower cards, 4 x 4            Flowers
    fol_flowers_berry   grass + pink/violet/blue flower cards, 4 x 4               Flowers
    fol_bush_round      lumpy leaf-mass core + leaf cards, 6.8 x 5.6 (HideSpot bush visual)   Leaves
    fol_bush_flowering  smaller core + blossom/leaf cards, 4.6 x 4.2                Leaves
    fol_hedge_trimmed   12 x 4 x 4.5 clipped hedge segment (tiles end to end)      Hedge
    fol_tree_shade      broadleaf shade tree, h ~22, canopy d ~19                  Trunk + Leaves
    fol_tree_palm_twin  twin-trunk palm (variant of prop_palm), h 19 / 14          Trunk + Leaves
    fol_tree_blossom    flowering tree (pink blossom), h ~16                       Trunk + Leaves
    fol_tree_sapling    young tree, h ~9                                           Trunk + Leaves
    fol_planter_pot     terracotta pot + flowering plant, d 3.4, h ~4.3            Pot + Plant
    fol_grass_edge      8-stud verge strip, 22 one-segment cards (lawn / path edges) Grass      (v2)
    fol_grass_tuft      clustered tuft, 4 sub-clumps in ~3.6 studs (round trees)    Grass      (v2)
v2 (2026-12-06): fol_bush_round / fol_bush_flowering rebuilt (core 0.72 of the leaf volume, stand-off cards,
outline sprigs, base skirt, extra lobes) and the two grass assets added; V2 meshes also go to foliage_kit_v2.fbx.

Cards are single-sided: set MeshPart.DoubleSided = true in Studio (scriptable; PlaceFoliage.luau does it).
Every MeshPart uses the same SurfaceAppearance (atlas ColorMap/NormalMap/RoughnessMap, AlphaMode Transparency),
so each mesh instances into one draw call. Opaque regions (bark, cores, hedge, pot) have alpha 1.

Outputs (<out>/fbx/foliage_kit/): foliage_kit.fbx (all LOD0 MeshParts), foliage_kit_LOD1.fbx, foliage_atlas_Color.png
(RGBA 1024), foliage_atlas_Normal.png (512), foliage_atlas_Roughness.png (512), foliage_kit_PartCentres.json,
foliage_kit_Collision.json; <out>/foliage_kit_report.json; previews <out>/previews/foliage_*.png.
"""

import json
import math
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

NAME = "foliage_kit"
ATLAS = 1024
PAD = 6
# atlas regions: (x, y, w, h) in pixels, y measured from the bottom (v up)
REG = {
    "grass_a": (0, 768, 256, 256), "grass_b": (256, 768, 256, 256),
    "flower_sun": (512, 768, 256, 256), "flower_berry": (768, 768, 256, 256),
    "leaf_bush": (0, 512, 256, 256), "blossom": (256, 512, 256, 256),
    "palm_frond": (512, 512, 256, 256), "hedge": (768, 512, 256, 256),
    "bark": (0, 256, 256, 256), "palm_bark": (256, 256, 256, 256),
    "pot": (512, 256, 256, 256), "canopy": (768, 256, 256, 256),
    "leaf_tree": (0, 0, 512, 256), "blossom_core": (512, 0, 256, 256), "bush_core": (768, 0, 256, 256),
}
OPAQUE = {"hedge", "bark", "palm_bark", "pot", "canopy", "blossom_core", "bush_core"}

BUDGET = {
    "fol_grass_clump_s": 150, "fol_grass_clump_m": 150, "fol_grass_patch_l": 150, "fol_grass_tall": 150,
    "fol_flowers_sunny": 200, "fol_flowers_berry": 200,
    "fol_bush_round": 560, "fol_bush_flowering": 500, "fol_hedge_trimmed": 500,
    "fol_grass_edge": 80, "fol_grass_tuft": 80,
    "fol_tree_shade": 1200, "fol_tree_palm_twin": 1200, "fol_tree_blossom": 1200, "fol_tree_sapling": 600,
    "fol_planter_pot": 300,
}
SWAY = {"Leaves", "Grass", "Flowers", "Plant"}


def uv(reg, s, t):
    x, y, w, h = REG[reg]
    return ((x + PAD + s * (w - 2 * PAD)) / ATLAS, (y + PAD + t * (h - 2 * PAD)) / ATLAS)


# =============================================================== geometry (pure Python)
def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def v_norm(a):
    l = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


class G:
    """Polygon soup per group (one group = one MeshPart)."""

    def __init__(self):
        self.groups = {}

    def poly(self, g, pts, uvs):
        self.groups.setdefault(g, []).append(([tuple(map(float, p)) for p in pts], list(uvs)))

    def tris(self):
        return sum(len(p) - 2 for polys in self.groups.values() for p, _ in polys)

    def group_tris(self):
        return {g: sum(len(p) - 2 for p, _ in polys) for g, polys in self.groups.items()}

    def bounds(self, g=None):
        pts = [p for gg, polys in self.groups.items() if g is None or gg == g for ps, _ in polys for p in ps]
        lo = tuple(min(p[i] for p in pts) for i in range(3))
        hi = tuple(max(p[i] for p in pts) for i in range(3))
        return lo, hi

    def card(self, g, reg, base, right, up, w, h, lean=(0, 0, 0), segs=2, s0=0.0, s1=1.0):
        rows = []
        for i in range(segs + 1):
            t = i / float(segs)
            c = v_add(v_add(base, v_mul(up, h * t)), v_mul(lean, t * t))
            rows.append((v_add(c, v_mul(right, -w / 2)), v_add(c, v_mul(right, w / 2)), t))
        for i in range(segs):
            (la, ra, ta), (lb, rb, tb) = rows[i], rows[i + 1]
            self.poly(g, [la, ra, rb, lb], [uv(reg, s0, ta), uv(reg, s1, ta), uv(reg, s1, tb), uv(reg, s0, tb)])

    def leaf_card(self, g, reg, centre, normal, roll, w, h, fold=0.0):
        n = v_norm(normal)
        ref = (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0)
        r0 = v_norm(v_cross(ref, n))
        u0 = v_cross(n, r0)
        cr, sr = math.cos(roll), math.sin(roll)
        r = v_add(v_mul(r0, cr), v_mul(u0, sr))
        u = v_add(v_mul(r0, -sr), v_mul(u0, cr))
        if fold:   # V-fold along the card's vertical axis (2 quads) for more volume
            mid_b = v_add(v_add(centre, v_mul(u, -h / 2)), v_mul(n, fold))
            mid_t = v_add(v_add(centre, v_mul(u, h / 2)), v_mul(n, fold))
            lb = v_add(v_add(centre, v_mul(u, -h / 2)), v_mul(r, -w / 2))
            lt = v_add(v_add(centre, v_mul(u, h / 2)), v_mul(r, -w / 2))
            rb = v_add(v_add(centre, v_mul(u, -h / 2)), v_mul(r, w / 2))
            rt = v_add(v_add(centre, v_mul(u, h / 2)), v_mul(r, w / 2))
            self.poly(g, [lb, mid_b, mid_t, lt], [uv(reg, 0, 0), uv(reg, 0.5, 0), uv(reg, 0.5, 1), uv(reg, 0, 1)])
            self.poly(g, [mid_b, rb, rt, mid_t], [uv(reg, 0.5, 0), uv(reg, 1, 0), uv(reg, 1, 1), uv(reg, 0.5, 1)])
            return
        pts = [v_add(v_add(centre, v_mul(r, sx * w / 2)), v_mul(u, sy * h / 2)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.poly(g, pts, [uv(reg, 0, 0), uv(reg, 1, 0), uv(reg, 1, 1), uv(reg, 0, 1)])

    def ellipsoid(self, g, reg, c, rx, ry, rz, seg, rings, zcut=None, srep=1.0, trep=1.0):
        def pt(i, k):
            lat = -math.pi / 2 + math.pi * i / rings
            lon = 2 * math.pi * k / seg
            z = c[2] + rz * math.sin(lat)
            if zcut is not None:
                z = max(z, zcut)
            return (c[0] + rx * math.cos(lat) * math.cos(lon), c[1] + ry * math.cos(lat) * math.sin(lon), z)
        i0 = 1 if zcut is not None else 0
        for i in range(i0, rings):
            for k in range(seg):
                ta, tb = (i / rings) * trep % 1.0, None
                tb = ta + trep / rings
                if tb > 1.0:
                    ta, tb = 0.0, trep / rings
                sa = (k / seg) * srep % 1.0
                sb = sa + srep / seg
                if sb > 1.0:
                    sa, sb = 0.0, srep / seg
                p = [pt(i, k), pt(i, k + 1), pt(i + 1, k + 1), pt(i + 1, k)]
                q = [uv(reg, sa, ta), uv(reg, sb, ta), uv(reg, sb, tb), uv(reg, sa, tb)]
                if i == 0:
                    p, q = [p[0], p[2], p[3]], [q[0], q[2], q[3]]
                elif i == rings - 1:
                    p, q = p[:3], q[:3]
                self.poly(g, p, q)
        if zcut is not None:   # flat bottom cap
            ring = [pt(1, k) for k in range(seg)]
            self.poly(g, ring[::-1], [uv(reg, 0.5 + 0.4 * math.cos(2 * math.pi * k / seg), 0.5) for k in range(seg)][::-1])

    def tube(self, g, reg, path, radii, seg, vrep=6.0, cap=False):
        frames = []
        for i, p in enumerate(path):
            a = path[max(i - 1, 0)]
            b = path[min(i + 1, len(path) - 1)]
            d = v_norm((b[0] - a[0], b[1] - a[1], b[2] - a[2]))
            ref = (1, 0, 0) if abs(d[0]) < 0.9 else (0, 1, 0)
            x = v_norm(v_cross(ref, d))
            y = v_cross(d, x)
            frames.append((x, y))
        rings = []
        for p, (x, y), r in zip(path, frames, radii):
            rings.append([v_add(p, v_add(v_mul(x, r * math.cos(2 * math.pi * k / seg)), v_mul(y, r * math.sin(2 * math.pi * k / seg))))
                          for k in range(seg + 1)])
        L = 0.0
        for i in range(len(path) - 1):
            dl = math.dist(path[i], path[i + 1])
            t0 = (L / vrep) % 1.0
            t1 = t0 + dl / vrep
            if t1 > 1.0:
                t0, t1 = 0.0, min(dl / vrep, 1.0)
            L += dl
            for k in range(seg):
                s0, s1 = k / seg, (k + 1) / seg
                self.poly(g, [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]],
                          [uv(reg, s0, t0), uv(reg, s1, t0), uv(reg, s1, t1), uv(reg, s0, t1)])
        if cap:
            top = rings[-1][:seg]
            self.poly(g, top, [uv(reg, 0.5 + 0.3 * math.cos(2 * math.pi * k / seg), 0.5 + 0.3 * math.sin(2 * math.pi * k / seg))
                               for k in range(seg)])


def _ell_point(rng, c, rx, ry, rz, zmin_frac=-0.35):
    while True:
        a = rng.uniform(0, 2 * math.pi)
        zf = rng.uniform(zmin_frac, 1.0)
        rr = math.sqrt(max(0.0, 1 - zf * zf))
        n = (math.cos(a) * rr, math.sin(a) * rr, zf)
        p = (c[0] + rx * n[0], c[1] + ry * n[1], c[2] + rz * n[2])
        nn = v_norm((n[0] / rx, n[1] / ry, n[2] / rz))
        return p, nn


def scatter_cards(b, g, rng, blobs, n, regs, size, aspect=1.0, out=0.25, zmin=-0.35, fold=0.0):
    """Leaf cards on blob surfaces, facing outward (normal tilted up a little)."""
    weights = [rx * ry * rz for _, rx, ry, rz in blobs]
    tot = sum(weights)
    for i in range(n):
        x = rng.uniform(0, tot)
        for (c, rx, ry, rz), wgt in zip(blobs, weights):
            if x <= wgt:
                break
            x -= wgt
        p, nn = _ell_point(rng, c, rx, ry, rz, zmin)
        s = rng.uniform(*size)
        nn2 = v_norm((nn[0] + rng.uniform(-0.35, 0.35), nn[1] + rng.uniform(-0.35, 0.35), nn[2] + 0.25))
        cen = v_add(p, v_mul(nn, s * out))
        reg = regs[i % len(regs)] if isinstance(regs, (list, tuple)) else regs
        b.leaf_card(g, reg, cen, nn2, rng.uniform(0, 2 * math.pi), s * aspect, s, fold=fold)


# ---------------------------------------------------------------- grass + flowers
def grass_clump(lod, seed, n, radius, h, regs, w=(1.2, 1.8), spread=0.5, g="Grass", hj=(0.75, 1.1)):
    rng = random.Random(seed)
    b = G()
    n = n if lod == 0 else max(3, n // 2)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.4, 0.4)
        r0 = rng.uniform(0, radius * spread)
        da = rng.uniform(0, 2 * math.pi)
        base = (r0 * math.cos(da), r0 * math.sin(da), 0.0)
        right = (math.cos(a), math.sin(a), 0.0)
        out = (-math.sin(a), math.cos(a), 0.0)
        out = out if (out[0] * base[0] + out[1] * base[1]) >= 0 else v_mul(out, -1)
        hh = h * rng.uniform(*hj)
        lean = v_mul(out, hh * rng.uniform(0.15, 0.35))
        reg = regs[i % len(regs)]
        b.card(g, reg, base, right, (0, 0, 1), rng.uniform(*w), hh, lean=lean, segs=2 if lod == 0 else 1)
    return b


def grass_patch(lod, seed=31, n=36, half=3.5, h=1.6):
    rng = random.Random(seed)
    b = G()
    n = n if lod == 0 else n // 2
    for i in range(n):
        base = (rng.uniform(-half, half), rng.uniform(-half, half), 0.0)
        a = rng.uniform(0, math.pi)
        right = (math.cos(a), math.sin(a), 0.0)
        hh = h * rng.uniform(0.7, 1.15)
        lean = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.0)
        b.card("Grass", "grass_a" if i % 3 else "grass_b", base, right, (0, 0, 1), rng.uniform(1.4, 2.0), hh, lean=lean,
               segs=2 if lod == 0 else 1)
    return b


def flower_patch(lod, seed, freg):
    rng = random.Random(seed)
    b = G()
    ng, nf = (12, 11) if lod == 0 else (6, 6)
    for i in range(ng + nf):
        flower = i >= ng
        base = (rng.uniform(-1.7, 1.7), rng.uniform(-1.7, 1.7), 0.0)
        a = rng.uniform(0, math.pi)
        hh = rng.uniform(1.4, 1.9) if flower else rng.uniform(0.9, 1.4)
        b.card("Flowers", freg if flower else "grass_a", base, (math.cos(a), math.sin(a), 0.0), (0, 0, 1),
               rng.uniform(1.3, 1.8), hh, lean=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0), segs=2 if lod == 0 else 1)
    return b


# ---------------------------------------------------------------- bushes + hedge
def _skirt(b, g, rng, n, r, z, regs, size):
    """Leaf cards round the base, leaning out and down: hides the core's ground line, breaks the round outline."""
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.25, 0.25)
        rr = r * rng.uniform(0.85, 1.1)
        s = rng.uniform(*size)
        c = (rr * math.cos(a), rr * math.sin(a), z * rng.uniform(0.8, 1.3))
        nrm = (math.cos(a), math.sin(a), rng.uniform(0.15, 0.6))
        reg = regs[i % len(regs)]
        b.leaf_card(g, reg, c, nrm, rng.uniform(0, 2 * math.pi), s, s)


def _sprigs(b, g, rng, blobs, n, regs, size, reach=0.55):
    """Cards pushed well past the blob surface (outline breakup): the silhouette reads as leaves, not a dome."""
    scatter_cards(b, g, rng, blobs, n, regs, size, out=reach, zmin=0.05)


def bush_round(lod):
    """v2 (2026-12-06 park polish): the opaque core shrinks to 0.72 of the leaf volume, two irregular lobes, cards
    stand off the core (out 0.24) + outline sprigs + a base skirt, so the bush reads as leaves, not a green dome."""
    rng = random.Random(41)
    b = G()
    blobs = [((0, 0, 2.5), 3.0, 3.0, 2.6), ((1.3, 0.9, 3.4), 1.9, 1.8, 1.8), ((-1.5, -0.7, 3.1), 2.0, 1.9, 1.7),
             ((0.2, -1.6, 2.2), 1.8, 1.6, 1.6), ((-0.6, 1.5, 2.4), 1.7, 1.7, 1.5)]
    lobes = [((1.9, -1.3, 3.9), 1.3, 1.2, 1.15), ((-0.5, 0.4, 4.4), 1.4, 1.3, 0.9), ((-2.4, 1.0, 2.2), 1.1, 1.1, 1.0)]
    k = 0.72
    for i, (c, rx, ry, rz) in enumerate(blobs):
        seg, rings = (8, 5) if i == 0 else (6, 4)
        if lod:
            seg, rings = (6, 3) if i == 0 else (5, 3)
        cc = (c[0], c[1], c[2] * (0.92 if i else 1.0))
        b.ellipsoid("Leaves", "bush_core", cc, rx * k, ry * k, rz * k, seg, rings, zcut=0.0 if i == 0 else None, srep=2.0)
    allb = blobs + lobes
    scatter_cards(b, "Leaves", rng, allb, 96 if lod == 0 else 40, ["leaf_bush"], (1.6, 2.4), out=0.24, zmin=-0.25)
    _sprigs(b, "Leaves", rng, allb, 22 if lod == 0 else 8, ["leaf_bush"], (1.2, 1.8), reach=0.4)
    _skirt(b, "Leaves", rng, 14 if lod == 0 else 6, 2.7, 0.75, ["leaf_bush"], (1.4, 1.9))
    return b


def bush_flowering(lod):
    """v2: same treatment as bush_round (smaller core, stand-off cards, sprigs, skirt, two lobes)."""
    rng = random.Random(43)
    b = G()
    blobs = [((0, 0, 1.9), 2.2, 2.1, 1.9), ((0.9, 0.5, 2.7), 1.4, 1.3, 1.3), ((-1.0, -0.4, 2.5), 1.4, 1.4, 1.2)]
    lobes = [((0.2, -1.1, 3.0), 1.0, 1.0, 0.85), ((-1.4, 1.0, 1.6), 0.9, 0.9, 0.8)]
    k = 0.72
    for i, (c, rx, ry, rz) in enumerate(blobs):
        seg, rings = (8, 5) if i == 0 else (6, 4)
        if lod:
            seg, rings = (6, 3) if i == 0 else (5, 3)
        b.ellipsoid("Leaves", "bush_core", c, rx * k, ry * k, rz * k, seg, rings, zcut=0.0 if i == 0 else None, srep=2.0)
    allb = blobs + lobes
    regs = ["blossom", "blossom", "leaf_bush"]
    scatter_cards(b, "Leaves", rng, allb, 80 if lod == 0 else 34, regs, (1.2, 1.8), out=0.24, zmin=-0.15)
    _sprigs(b, "Leaves", rng, allb, 16 if lod == 0 else 6, regs, (1.0, 1.5), reach=0.4)
    _skirt(b, "Leaves", rng, 10 if lod == 0 else 5, 2.1, 0.6, ["leaf_bush", "blossom"], (1.2, 1.7))
    return b


def grass_edge(lod, seed=71, length=8.0, half_w=0.75):
    """Lawn-edge / path-edge strip: one-segment cards along local X (8 studs), tallest in the middle third,
    ragged ends, so strips laid end to end read as a continuous uneven verge (few instances, few tris)."""
    rng = random.Random(seed)
    b = G()
    n = 22 if lod == 0 else 11
    for i in range(n):
        x = -length / 2 + length * (i + rng.uniform(0.1, 0.9)) / n
        y = rng.uniform(-half_w, half_w)
        e = 1.0 - abs(x) / (length / 2)
        hh = (0.8 + 1.0 * e ** 0.6) * rng.uniform(0.75, 1.15)
        a = rng.uniform(0, math.pi)
        reg = "grass_b" if rng.random() < 0.18 else "grass_a"
        b.card("Grass", reg, (x, y, 0.0), (math.cos(a), math.sin(a), 0.0), (0, 0, 1), rng.uniform(1.1, 1.6), hh,
               lean=(rng.uniform(-0.25, 0.25), rng.uniform(-0.3, 0.3), 0.0), segs=1)
    return b


def grass_tuft(lod, seed=73):
    """Clustered tuft: 3-4 sub-clumps in a 3.6-stud cluster (one instance = what used to be 3-4 clumps)."""
    rng = random.Random(seed)
    b = G()
    subs = [(0.0, 0.0, 1.0), (1.2, 0.5, 0.75), (-0.9, 0.9, 0.7), (0.3, -1.2, 0.8)]
    per = 6 if lod == 0 else 3
    for sx, sy, s in subs:
        for i in range(per):
            a = 2 * math.pi * i / per + rng.uniform(-0.5, 0.5)
            base = (sx + rng.uniform(-0.35, 0.35), sy + rng.uniform(-0.35, 0.35), 0.0)
            right = (math.cos(a), math.sin(a), 0.0)
            out = (base[0] - sx, base[1] - sy, 0.0)
            hh = (1.0 + 1.1 * s) * rng.uniform(0.75, 1.1)
            reg = "grass_b" if (i == 0 and s > 0.9) else "grass_a"
            b.card("Grass", reg, base, right, (0, 0, 1), rng.uniform(1.0, 1.5), hh,
                   lean=v_mul(v_norm((out[0] + 0.01, out[1], 0.0)), hh * rng.uniform(0.1, 0.3)), segs=1)
    return b


def hedge_trimmed(lod):
    """12 x 4 x 4.5, chamfered top edges, hedge region tiled every 4 studs (atlas: one region per 4-stud face)."""
    rng = random.Random(47)
    b = G()
    hx, hy, hz, ch = 6.0, 2.0, 4.5, 0.6
    R = "hedge"
    for k in range(3):
        x0, x1 = -hx + 4 * k, -hx + 4 * (k + 1)
        # front (-y) and back (+y) walls up to the chamfer
        b.poly("Hedge", [(x0, -hy, 0), (x1, -hy, 0), (x1, -hy, hz - ch), (x0, -hy, hz - ch)],
               [uv(R, 0, 0), uv(R, 1, 0), uv(R, 1, (hz - ch) / 4.5), uv(R, 0, (hz - ch) / 4.5)])
        b.poly("Hedge", [(x1, hy, 0), (x0, hy, 0), (x0, hy, hz - ch), (x1, hy, hz - ch)],
               [uv(R, 0, 0), uv(R, 1, 0), uv(R, 1, (hz - ch) / 4.5), uv(R, 0, (hz - ch) / 4.5)])
        # chamfers
        tc = (hz - ch) / 4.5
        b.poly("Hedge", [(x0, -hy, hz - ch), (x1, -hy, hz - ch), (x1, -hy + ch, hz), (x0, -hy + ch, hz)],
               [uv(R, 0, tc), uv(R, 1, tc), uv(R, 1, 1), uv(R, 0, 1)])
        b.poly("Hedge", [(x1, hy, hz - ch), (x0, hy, hz - ch), (x0, hy - ch, hz), (x1, hy - ch, hz)],
               [uv(R, 0, tc), uv(R, 1, tc), uv(R, 1, 1), uv(R, 0, 1)])
        # top
        b.poly("Hedge", [(x0, -hy + ch, hz), (x1, -hy + ch, hz), (x1, hy - ch, hz), (x0, hy - ch, hz)],
               [uv(R, 0, 0.1), uv(R, 1, 0.1), uv(R, 1, 0.8), uv(R, 0, 0.8)])
    for sx in (-1, 1):   # ends
        x = sx * hx
        pts = [(x, -hy, 0), (x, hy, 0), (x, hy, hz - ch), (x, hy - ch, hz), (x, -hy + ch, hz), (x, -hy, hz - ch)]
        uvs = [uv(R, (p[1] + hy) / 4.0, p[2] / 4.5) for p in pts]
        if sx < 0:
            pts, uvs = pts[::-1], uvs[::-1]
        b.poly("Hedge", pts, uvs)
    # a few clipped tufts so the silhouette is not a perfect box
    for i in range(18 if lod == 0 else 8):
        x = rng.uniform(-hx + 0.6, hx - 0.6)
        side = rng.choice((-1, 1, 0, 0))
        if side == 0:
            c, n = (x, rng.uniform(-hy + 0.8, hy - 0.8), hz + 0.05), (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 1)
        else:
            c, n = (x, side * (hy + 0.05), rng.uniform(1.0, hz - 0.8)), (0, side, rng.uniform(-0.2, 0.4))
        b.leaf_card("Hedge", "leaf_bush", c, n, rng.uniform(0, 6.28), 1.3, 1.3)
    return b


# ---------------------------------------------------------------- trees
def _trunk(b, path, radii, seg, reg="bark", vrep=6.0):
    b.tube("Trunk", reg, path, radii, seg, vrep=vrep)


def _curve(p0, p1, bend, n):
    out = []
    for i in range(n + 1):
        t = i / n
        out.append((p0[0] + (p1[0] - p0[0]) * t + bend[0] * math.sin(math.pi * t),
                    p0[1] + (p1[1] - p0[1]) * t + bend[1] * math.sin(math.pi * t),
                    p0[2] + (p1[2] - p0[2]) * t))
    return out


def tree_shade(lod):
    rng = random.Random(51)
    b = G()
    seg = 7 if lod == 0 else 5
    path = [(0.08 * (z / 11.0) ** 2, 0.0, z) for z in (0.0, 0.6, 2.0, 4.5, 7.0, 9.5, 12.0)]
    radii = [1.4, 1.05, 0.92, 0.82, 0.72, 0.62, 0.5]
    _trunk(b, path, radii, seg)
    blobs = [((0.2, 0.0, 16.0), 7.0, 6.8, 5.2), ((-4.6, 1.4, 13.8), 4.6, 4.4, 3.7), ((4.4, -1.2, 14.2), 4.8, 4.5, 3.8),
             ((1.0, 3.8, 17.6), 4.3, 4.0, 3.4), ((-1.6, -3.6, 18.2), 4.1, 4.0, 3.2)]
    for (c, rx, ry, rz) in blobs[1:4]:   # branches into the side lobes
        p0 = (0.0, 0.0, rng.uniform(8.5, 10.5))
        p1 = (c[0] * 0.75, c[1] * 0.75, c[2] - 1.5)
        _trunk(b, _curve(p0, p1, (0, 0, 0), 3 if lod == 0 else 2), [0.45, 0.36, 0.28, 0.2][: (4 if lod == 0 else 3)], 5 if lod == 0 else 4)
    for i, (c, rx, ry, rz) in enumerate(blobs):
        seg_b, rings = (10, 6) if i == 0 else (8, 5)
        if lod:
            seg_b, rings = 6, 4
        b.ellipsoid("Leaves", "canopy", c, rx, ry, rz, seg_b, rings, srep=2.0)
    scatter_cards(b, "Leaves", rng, blobs, 170 if lod == 0 else 70, ["leaf_tree"], (3.0, 4.2), aspect=1.8, out=0.12, zmin=-0.45)
    return b


def tree_blossom(lod):
    rng = random.Random(53)
    b = G()
    seg = 7 if lod == 0 else 5
    path = [(0.0, 0.0, 0.0), (0.1, 0.0, 0.6), (0.35, 0.1, 2.5), (0.2, 0.25, 4.5), (-0.15, 0.1, 6.5), (0.0, 0.0, 8.5)]
    _trunk(b, path, [1.0, 0.78, 0.66, 0.58, 0.5, 0.4], seg)
    blobs = [((0.0, 0.0, 11.6), 5.4, 5.2, 3.9), ((-3.6, 1.0, 10.4), 3.4, 3.2, 2.8), ((3.4, -0.8, 10.6), 3.5, 3.3, 2.8),
             ((0.6, 2.8, 13.0), 3.2, 3.0, 2.6), ((-0.8, -2.9, 13.2), 3.1, 3.0, 2.5), ((0.0, 0.2, 14.4), 3.0, 3.0, 2.0)]
    for (c, rx, ry, rz) in blobs[1:5]:
        p0 = (0.0, 0.0, rng.uniform(6.0, 7.5))
        p1 = (c[0] * 0.8, c[1] * 0.8, c[2] - 1.2)
        _trunk(b, _curve(p0, p1, (0, 0, 0.0), 3 if lod == 0 else 2), [0.38, 0.3, 0.23, 0.17][: (4 if lod == 0 else 3)], 5 if lod == 0 else 4)
    for i, (c, rx, ry, rz) in enumerate(blobs):
        seg_b, rings = (9, 6) if i == 0 else (7, 4)
        if lod:
            seg_b, rings = 6, 3
        b.ellipsoid("Leaves", "blossom_core", c, rx, ry, rz, seg_b, rings, srep=2.0)
    scatter_cards(b, "Leaves", rng, blobs, 160 if lod == 0 else 66, ["blossom", "blossom", "blossom", "leaf_tree"], (2.2, 3.2),
                  aspect=1.0, out=0.12, zmin=-0.45)
    return b


def tree_sapling(lod):
    rng = random.Random(57)
    b = G()
    seg = 6 if lod == 0 else 4
    _trunk(b, [(0, 0, 0), (0.05, 0, 2.0), (0.12, 0.05, 4.5), (0.1, 0.05, 6.6)], [0.36, 0.3, 0.24, 0.16], seg, vrep=4.0)
    blobs = [((0.1, 0.0, 7.4), 2.5, 2.4, 2.2), ((-0.9, 0.5, 6.4), 1.5, 1.4, 1.3), ((1.0, -0.4, 6.5), 1.4, 1.4, 1.2),
             ((0.2, 0.2, 9.0), 1.5, 1.5, 1.2)]
    for i, (c, rx, ry, rz) in enumerate(blobs):
        b.ellipsoid("Leaves", "canopy", c, rx, ry, rz, (8 if i == 0 else 6) if lod == 0 else 5, (5 if i == 0 else 4) if lod == 0 else 3, srep=1.0)
    scatter_cards(b, "Leaves", rng, blobs, 90 if lod == 0 else 40, ["leaf_bush", "leaf_tree"], (1.4, 2.1), aspect=1.3, out=0.12, zmin=-0.5)
    return b


def tree_palm_twin(lod):
    rng = random.Random(59)
    b = G()
    seg = 6 if lod == 0 else 5
    rings = 9 if lod == 0 else 5
    crowns = []
    for (h, lean, ang, rb) in ((19.0, 3.2, 0.15, 0.8), (14.0, 2.6, math.pi + 0.5, 0.72)):
        dx, dy = math.cos(ang), math.sin(ang)
        path = [(0.5 * dx + lean * dx * (i / rings) ** 1.7, 0.5 * dy + lean * dy * (i / rings) ** 1.7, h * i / rings)
                for i in range(rings + 1)]
        rad = [rb - 0.26 * (i / rings) + (0.05 if i % 2 == 0 and 0 < i < rings else 0.0) for i in range(rings + 1)]
        rad[0] += 0.25
        _trunk(b, path, rad, seg, reg="palm_bark", vrep=3.0)
        top = path[-1]
        crowns.append(top)
        # boot (frond bases) as a short cone, opaque bark
        r0 = rad[-1]
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            b.poly("Trunk", [(top[0] + r0 * math.cos(a0), top[1] + r0 * math.sin(a0), top[2]),
                             (top[0] + r0 * math.cos(a1), top[1] + r0 * math.sin(a1), top[2]),
                             (top[0], top[1], top[2] + 1.1)],
                   [uv("palm_bark", k / seg, 0.0), uv("palm_bark", (k + 1) / seg, 0.0), uv("palm_bark", (k + 0.5) / seg, 0.4)])
        # coconuts
        for k in range(3 if lod == 0 else 2):
            a = 2 * math.pi * k / 3 + 0.5
            b.ellipsoid("Trunk", "bark", (top[0] + 0.6 * math.cos(a), top[1] + 0.6 * math.sin(a), top[2] - 0.3),
                        0.4, 0.4, 0.46, 5, 3)
        # fronds: V-folded strips on the palm_frond region (rachis at s 0.5)
        nf = 9 if lod == 0 else 6
        S = 4 if lod == 0 else 3
        for f in range(nf):
            phi = 2 * math.pi * f / nf + rng.uniform(-0.2, 0.2) + ang
            L = rng.uniform(6.4, 8.0) * (1.0 if h > 15 else 0.85)
            rise = rng.uniform(0.3, 0.55)
            droop = rng.uniform(0.6, 0.9)
            W = 1.5
            d = (math.cos(phi), math.sin(phi))
            s = (-d[1], d[0])
            sts = []
            for i in range(S + 1):
                t = i / float(S)
                r = 0.2 + L * t
                z = top[2] + 0.9 + L * (rise * t - droop * t * t)
                w = W * math.sin(math.pi * (0.12 + 0.86 * t)) ** 0.55
                sts.append(((top[0] + d[0] * r, top[1] + d[1] * r, z), w, 0.38 * w, t))
            for i in range(S):
                (ca, wa, fa, ta), (cb, wb, fb, tb) = sts[i], sts[i + 1]
                for side, ue in ((-1, 0.0), (1, 1.0)):
                    ea = (ca[0] + side * s[0] * wa, ca[1] + side * s[1] * wa, ca[2] - fa)
                    eb = (cb[0] + side * s[0] * wb, cb[1] + side * s[1] * wb, cb[2] - fb)
                    b.poly("Leaves", [ca, cb, eb, ea], [uv("palm_frond", 0.5, ta), uv("palm_frond", 0.5, tb),
                                                       uv("palm_frond", ue, tb), uv("palm_frond", ue, ta)])
    return b


def planter_pot(lod):
    rng = random.Random(61)
    b = G()
    n = 10 if lod == 0 else 8
    R = "pot"
    rb, rt, h, rr, ri, zs = 1.15, 1.55, 2.2, 1.72, 1.42, 2.3
    ring = lambda r, z: [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for k in range(n + 1)]  # noqa: E731
    bot, top, rim_o_lo, rim_o_hi, rim_i = ring(rb, 0.0), ring(rt, h), ring(rr, h - 0.05), ring(rr, h + 0.4), ring(ri, h + 0.4)
    soil = ring(ri, zs)
    for k in range(n):
        s0, s1 = k / n, (k + 1) / n
        b.poly("Pot", [bot[k], bot[k + 1], top[k + 1], top[k]], [uv(R, s0, 0), uv(R, s1, 0), uv(R, s1, 0.62), uv(R, s0, 0.62)])
        b.poly("Pot", [top[k], top[k + 1], rim_o_lo[k + 1], rim_o_lo[k]], [uv(R, s0, 0.62), uv(R, s1, 0.62), uv(R, s1, 0.66), uv(R, s0, 0.66)])
        b.poly("Pot", [rim_o_lo[k], rim_o_lo[k + 1], rim_o_hi[k + 1], rim_o_hi[k]], [uv(R, s0, 0.66), uv(R, s1, 0.66), uv(R, s1, 0.74), uv(R, s0, 0.74)])
        b.poly("Pot", [rim_o_hi[k], rim_o_hi[k + 1], rim_i[k + 1], rim_i[k]], [uv(R, s0, 0.74), uv(R, s1, 0.74), uv(R, s1, 0.77), uv(R, s0, 0.77)])
        b.poly("Pot", [rim_i[k], rim_i[k + 1], soil[k + 1], soil[k]], [uv(R, s0, 0.66), uv(R, s1, 0.66), uv(R, s1, 0.7), uv(R, s0, 0.7)])
    b.poly("Pot", soil[:n], [uv(R, 0.5 + 0.48 * math.cos(2 * math.pi * k / n), 0.89 + 0.1 * math.sin(2 * math.pi * k / n)) for k in range(n)])
    b.poly("Pot", bot[:n][::-1], [uv(R, 0.5, 0.3)] * n)
    for i in range(12 if lod == 0 else 6):
        a = math.pi * i / 6 + rng.uniform(-0.2, 0.2)
        base = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), zs - 0.05)
        reg = ("flower_berry" if i % 4 == 0 else "flower_sun") if i % 2 else "leaf_bush"
        b.card("Plant", reg, base, (math.cos(a), math.sin(a), 0), (0, 0, 1), rng.uniform(1.4, 1.8), rng.uniform(1.4, 2.0),
               lean=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0), segs=2 if lod == 0 else 1)
    return b


ASSETS = {
    "fol_grass_clump_s": lambda lod: grass_clump(lod, 11, 10, 1.0, 1.4, ["grass_a", "grass_a", "grass_b"], w=(1.1, 1.5)),
    "fol_grass_clump_m": lambda lod: grass_clump(lod, 13, 18, 1.7, 1.9, ["grass_a", "grass_b"], w=(1.4, 2.0)),
    "fol_grass_patch_l": lambda lod: grass_patch(lod),
    "fol_grass_tall": lambda lod: grass_clump(lod, 17, 18, 1.8, 3.2, ["grass_b"], w=(1.3, 1.9), hj=(0.8, 1.05)),
    "fol_flowers_sunny": lambda lod: flower_patch(lod, 21, "flower_sun"),
    "fol_flowers_berry": lambda lod: flower_patch(lod, 23, "flower_berry"),
    "fol_bush_round": bush_round, "fol_bush_flowering": bush_flowering, "fol_hedge_trimmed": hedge_trimmed,
    "fol_tree_shade": tree_shade, "fol_tree_palm_twin": tree_palm_twin, "fol_tree_blossom": tree_blossom,
    "fol_tree_sapling": tree_sapling, "fol_planter_pot": planter_pot,
    "fol_grass_edge": lambda lod: grass_edge(lod), "fol_grass_tuft": lambda lod: grass_tuft(lod),
}
# v2 (2026-12-06 park polish): the meshes that changed or are new; exported alone as foliage_kit_v2.fbx and uploaded
# as one Model (same atlas, no new textures). The other 12 assets keep their foliage_kit (v1) uploads.
V2 = ["fol_bush_round", "fol_bush_flowering", "fol_grass_edge", "fol_grass_tuft"]
# invisible collision proxy per placement (Roblox size X, Y, Z, centred at (0, Y/2, 0) above the pivot); None = no collider
COLLISION = {
    "fol_tree_shade": [2.4, 12.0, 2.4], "fol_tree_blossom": [1.8, 8.0, 1.8], "fol_tree_sapling": [0.8, 6.0, 0.8],
    "fol_tree_palm_twin": [3.0, 12.0, 3.0], "fol_hedge_trimmed": [12.0, 4.5, 4.0], "fol_planter_pot": [3.4, 2.7, 3.4],
}


# =============================================================== textures (numpy)
class Canvas:
    def __init__(self, w, h, seed):
        import numpy as np
        self.np = np
        self.w, self.h = w, h
        self.col = np.zeros((h, w, 3), np.float32)
        self.a = np.zeros((h, w), np.float32)
        self.ht = np.zeros((h, w), np.float32)
        self.rgh = np.full((h, w), 0.6, np.float32)
        self.rng = np.random.default_rng(seed)
        self.layer = 0.0

    def _offsets(self, cx, cy, R, wrap):
        if not wrap:
            return [(cx, cy)]
        out = []
        for ox in (-self.w, 0, self.w):
            for oy in (-self.h, 0, self.h):
                x, y = cx + ox, cy + oy
                if x + R >= 0 and x - R <= self.w and y + R >= 0 and y - R <= self.h:
                    out.append((x, y))
        return out

    def _win(self, x0, x1, y0, y1):
        np = self.np
        x0, x1 = max(int(math.floor(x0)), 0), min(int(math.ceil(x1)) + 1, self.w)
        y0, y1 = max(int(math.floor(y0)), 0), min(int(math.ceil(y1)) + 1, self.h)
        if x0 >= x1 or y0 >= y1:
            return None
        X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32) + 0.5, np.arange(y0, y1, dtype=np.float32) + 0.5)
        return (slice(y0, y1), slice(x0, x1)), X, Y

    def _put(self, sl, m, col, ht, rough):
        np = self.np
        self.layer += 0.004
        c = self.col[sl]
        c[m] = col[m]
        self.a[sl][m] = 1.0
        hh = self.ht[sl]
        hh[m] = ht[m] + self.layer
        self.rgh[sl][m] = rough

    def leaf(self, cx, cy, L, W, ang, c0, c1, bright=1.0, wrap=False, rough=0.5, vein=True):
        np = self.np
        for px, py in self._offsets(cx, cy, L, wrap):
            win = self._win(px - L, px + L, py - L, py + L)
            if win is None:
                continue
            sl, X, Y = win
            dx, dy = X - px, Y - py
            ca, sa = math.cos(ang), math.sin(ang)
            s = (dx * ca + dy * sa) / L
            t = -dx * sa + dy * ca
            hw = W * np.clip(np.sin(math.pi * np.clip(s, 0, 1)), 0, 1) ** 0.7
            m = (s > 0) & (s < 1) & (np.abs(t) < hw)
            if not m.any():
                continue
            tn = np.abs(t) / np.maximum(hw, 1e-3)
            k = s[..., None]
            col = np.asarray(c0, np.float32) * (1 - k) + np.asarray(c1, np.float32) * k
            shade = (1.0 - 0.2 * tn ** 2) * (1.0 + 0.07 * np.sign(t)) * bright
            if vein:
                shade = np.where(tn < 0.1, shade * 1.12, shade)
                side = np.abs(((s * 7 - tn * 2.2) % 1.0) - 0.5) < 0.06
                shade = np.where(side & (tn > 0.15) & (tn < 0.85), shade * 0.94, shade)
            col = col * shade[..., None]
            self._put(sl, m, col, np.sqrt(np.clip(1 - tn ** 2, 0, 1)) * 0.8, rough)

    def blade(self, x0, h, wb, dx, c0, c1, y0=0.0, rough=0.55, ao=True):
        np = self.np
        xa, xb = min(x0, x0 + dx) - wb - 1, max(x0, x0 + dx) + wb + 1
        win = self._win(xa, xb, y0, y0 + h)
        if win is None:
            return
        sl, X, Y = win
        t = (Y - y0) / h
        cen = x0 + dx * np.clip(t, 0, 1) ** 2
        hw = wb * np.clip(1 - t, 0, 1) ** 0.85 + 0.35
        m = (t >= 0) & (t <= 1) & (np.abs(X - cen) < hw)
        if not m.any():
            return
        tn = np.abs(X - cen) / hw
        k = (np.clip(t, 0, 1) ** 0.8)[..., None]
        col = np.asarray(c0, np.float32) * (1 - k) + np.asarray(c1, np.float32) * k
        shade = 1.0 - 0.2 * tn
        shade = np.where(tn < 0.14, shade * 1.1, shade)
        if ao:
            shade = shade * (0.5 + 0.5 * np.clip(t * 3.5, 0, 1))
        self._put(sl, m, col * shade[..., None], 1 - tn ** 2, rough)

    def disc(self, cx, cy, r, col, rough=0.5, hgt=0.6):
        np = self.np
        win = self._win(cx - r, cx + r, cy - r, cy + r)
        if win is None:
            return
        sl, X, Y = win
        d = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) / r
        m = d < 1
        c = np.broadcast_to(np.asarray(col, np.float32), X.shape + (3,)) * (1.05 - 0.25 * d)[..., None]
        self._put(sl, m, c, (1 - d ** 2) * hgt, rough)

    def flower(self, cx, cy, r, petal, centre, n=5, rot=0.0):
        p0 = tuple(c * 0.8 for c in petal)
        for i in range(n):
            a = rot + 2 * math.pi * i / n
            self.leaf(cx, cy, r, r * 0.42, a, p0, petal, vein=False, rough=0.45)
        self.disc(cx, cy, r * 0.32, centre)


def _hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _jit(rng, c, amt=0.08):
    f = 1.0 + rng.uniform(-amt, amt)
    hshift = rng.uniform(-amt, amt) * 0.5
    return (min(c[0] * f * (1 - hshift), 1), min(c[1] * f, 1), min(c[2] * f * (1 + hshift), 1))


def paint_grass(w, h, seed, tall):
    cv = Canvas(w, h, seed)
    rng = cv.rng
    nb = 46 if tall else 60
    for i in range(nb):
        x0 = rng.uniform(0.06, 0.94) * w
        hh = rng.uniform(0.55, 0.98) * h if tall else rng.uniform(0.45, 0.97) * h
        wb = rng.uniform(4.5, 8.0) if not tall else rng.uniform(3.5, 6.0)
        dx = rng.normal(0, 0.12) * w
        base = _jit(rng, _hx("#2E5A1C"))
        tip = _jit(rng, _hx("#C4C66E") if (tall and rng.random() < 0.45) else _hx("#93C653"), 0.1)
        cv.blade(x0, hh, wb, dx, base, tip)
        if tall and rng.random() < 0.35:   # seed head
            tx, ty = x0 + dx, hh
            cv.leaf(tx, ty - 26, 26, 4.2, math.pi / 2 + rng.normal(0, 0.15), _hx("#B49A5A"), _hx("#E2CF8E"), rough=0.7)
    return cv


def paint_flowers(w, h, seed, petals, centres):
    cv = Canvas(w, h, seed)
    rng = cv.rng
    for i in range(30):
        cv.blade(rng.uniform(0.05, 0.95) * w, rng.uniform(0.25, 0.55) * h, rng.uniform(4, 7), rng.normal(0, 0.08) * w,
                 _jit(rng, _hx("#2E5A1C")), _jit(rng, _hx("#86BD4C")))
    heads = []
    for i in range(11):
        x = rng.uniform(0.12, 0.88) * w
        y = rng.uniform(0.5, 0.88) * h
        r = rng.uniform(11, 17)
        stem_dx = rng.normal(0, 6)
        cv.blade(x - stem_dx, y, 1.6, stem_dx, _hx("#2F5E22"), _hx("#4E8A36"), ao=False)
        cv.leaf(x - stem_dx * 0.5, y * 0.45, rng.uniform(16, 24), 5, math.radians(rng.choice([35, 145])), _hx("#3E7A2C"), _hx("#7BB34A"))
        heads.append((x, y, r))
    for x, y, r in heads:
        k = int(rng.integers(len(petals)))
        cv.flower(x, y, r, _hx(petals[k]), _hx(centres[k % len(centres)]), n=int(rng.choice([5, 5, 6])), rot=rng.uniform(0, 6.28))
    return cv


def paint_cluster(w, h, seed, n, L, cols, flowers=None, nflowers=0, ry=0.42):
    np = __import__("numpy")
    cv = Canvas(w, h, seed)
    rng = cv.rng
    cx, cy = w / 2, h / 2
    R = min(w, h) * 0.5
    leaves = []
    for i in range(n):
        while True:
            u, v = rng.uniform(-1, 1), rng.uniform(-1, 1)
            if u * u + v * v < 1:
                break
        px, py = cx + u * (w * 0.4), cy + v * (h * ry)
        ang = math.atan2(py - cy, (px - cx) * (h / w)) + rng.normal(0, 0.5)
        d = math.sqrt(u * u + v * v)
        leaves.append((d, px, py, ang))
    leaves.sort(key=lambda e: -e[0] + rng.normal(0, 0.25))
    for d, px, py, ang in leaves:
        ll = rng.uniform(*L)
        bright = 0.72 + 0.28 * (1 - d) + 0.12 * (py - cy) / (h / 2)
        c0, c1 = cols[int(rng.integers(len(cols)))]
        cv.leaf(px - ll * 0.5 * math.cos(ang), py - ll * 0.5 * math.sin(ang), ll, ll * rng.uniform(0.28, 0.36), ang,
                _jit(rng, _hx(c0)), _jit(rng, _hx(c1)), bright=bright)
    if flowers:
        for i in range(nflowers):
            while True:
                u, v = rng.uniform(-1, 1), rng.uniform(-1, 1)
                if u * u + v * v < 0.85:
                    break
            r = rng.uniform(7, 11)
            k = int(rng.integers(len(flowers)))
            cv.flower(cx + u * w * 0.4, cy + v * h * ry, r, _hx(flowers[k]), _hx("#FFE38A"), n=5, rot=rng.uniform(0, 6.28))
    return cv


def paint_mass(w, h, seed, bg, cols, n, L, flowers=None, nflowers=0, rough=0.65):
    np = __import__("numpy")
    cv = Canvas(w, h, seed)
    rng = cv.rng
    cv.col[:] = np.asarray(_hx(bg), np.float32)
    cv.a[:] = 1.0
    cv.rgh[:] = rough + 0.1
    for i in range(n):
        ll = rng.uniform(*L)
        c0, c1 = cols[int(rng.integers(len(cols)))]
        cv.leaf(rng.uniform(0, w), rng.uniform(0, h), ll, ll * rng.uniform(0.3, 0.4), rng.uniform(0, 2 * math.pi),
                _jit(rng, _hx(c0)), _jit(rng, _hx(c1)), bright=rng.uniform(0.75, 1.1), wrap=True, rough=rough)
    if flowers:
        for i in range(nflowers):
            k = int(rng.integers(len(flowers)))
            x, y, r = rng.uniform(8, w - 8), rng.uniform(8, h - 8), rng.uniform(6, 10)
            cv.flower(x, y, r, _hx(flowers[k]), _hx("#FFE38A"), rot=rng.uniform(0, 6.28))
    return cv


def _pn(n, seed, **kw):
    import build_building_kit as K
    return K.pnoise(n, seed, **kw)


def paint_bark(w, h, seed, palm=False):
    np = __import__("numpy")
    cv = Canvas(w, h, seed)
    X, Y = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    if not palm:
        streak = _pn(w, seed, beta=1.1, kmin=2, ax=1.0, ay=9.0)
        fine = _pn(w, seed + 1, beta=0.6, kmin=30)
        ridges = np.abs(np.sin((X * 9 + 0.15 * streak) * math.pi))
        base = np.asarray(_hx("#6E4C33"), np.float32)
        shade = 0.72 + 0.22 * ridges + 0.07 * fine + 0.06 * streak
        cv.col[:] = base * shade[..., None]
        cv.ht[:] = ridges * 0.8 + 0.2 * fine
        cv.rgh[:] = 0.88
    else:
        fine = _pn(w, seed + 2, beta=0.6, kmin=30)
        lv = (Y * 4.0) % 1.0
        weave = np.abs(np.sin((X * 12 + lv) * math.pi)) * np.abs(np.sin((X * 12 - lv) * math.pi))
        scar = np.clip(1 - np.abs(lv - 0.05) / 0.08, 0, 1)
        base = np.asarray(_hx("#8E6C4A"), np.float32)
        shade = (0.82 + 0.16 * weave + 0.06 * fine) * (1 - 0.35 * scar)
        cv.col[:] = base * shade[..., None]
        cv.ht[:] = weave * 0.6 - scar * 0.6
        cv.rgh[:] = 0.85
    cv.a[:] = 1.0
    return cv


def paint_pot(w, h, seed):
    np = __import__("numpy")
    cv = Canvas(w, h, seed)
    X, Y = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    fine = _pn(w, seed, beta=0.7, kmin=20)
    mid = _pn(w, seed + 1, beta=1.4, kmin=2)
    terra = np.asarray(_hx("#C4643A"), np.float32) * (0.93 + 0.05 * mid + 0.04 * fine)[..., None]
    terra = np.where((Y < 0.62)[..., None], terra * (0.86 + 0.14 * np.clip(Y / 0.62, 0, 1))[..., None], terra * 1.06)
    band = (np.abs(Y - 0.5) < 0.02)
    terra = np.where(band[..., None], terra * 0.82, terra)
    soil = np.asarray(_hx("#3E2B1F"), np.float32) * (0.8 + 0.2 * fine + 0.08 * mid)[..., None]
    specks = fine > 1.8
    soil = np.where(specks[..., None], np.asarray(_hx("#8A6A4E"), np.float32), soil)
    cv.col[:] = np.where((Y > 0.78)[..., None], soil, terra)
    cv.ht[:] = np.where(Y > 0.78, 0.5 * fine, 0.15 * fine - band * 0.5)
    cv.rgh[:] = np.where(Y > 0.78, 0.96, 0.78)
    cv.a[:] = 1.0
    return cv


def paint_frond(w, h, seed):
    cv = Canvas(w, h, seed)
    rng = cv.rng
    for i in range(34):
        t = 0.04 + 0.92 * i / 34
        y = t * h
        L = (0.47 * w) * math.sin(math.pi * (0.12 + 0.84 * t)) ** 0.6
        for side in (-1, 1):
            ang = math.pi / 2 - side * math.radians(rng.uniform(50, 64))
            cv.leaf(w / 2, y, L, max(3.2, L * 0.11), ang, _jit(rng, _hx("#3F7A2E")), _jit(rng, _hx("#9CCB57")), rough=0.5)
    cv.blade(w / 2, h * 0.99, 4.0, 0.0, _hx("#A9A55C"), _hx("#C8C27A"), ao=False)
    return cv


def build_atlas(folder):
    """Paint every region, assemble RGBA 1024 + Normal 512 + Roughness 512 PNGs. Returns paths."""
    import numpy as np
    import bpy
    import build_building_kit as K
    A = np.zeros((ATLAS, ATLAS, 3), np.float32)
    AL = np.zeros((ATLAS, ATLAS), np.float32)
    HT = np.zeros((ATLAS, ATLAS), np.float32)
    RG = np.full((ATLAS, ATLAS), 0.6, np.float32)
    leafy = [("#2F6A27", "#7DB548"), ("#356F2A", "#93C556"), ("#2B5F25", "#6FA843")]
    painters = {
        "grass_a": lambda w, h: paint_grass(w, h, 101, False),
        "grass_b": lambda w, h: paint_grass(w, h, 102, True),
        "flower_sun": lambda w, h: paint_flowers(w, h, 103, ["#FFD23F", "#FFFFFF", "#FF9F1C", "#FFE877"], ["#B5651D", "#FFB703"]),
        "flower_berry": lambda w, h: paint_flowers(w, h, 104, ["#FF5DA2", "#C77DFF", "#6F8CFF", "#FF8FB1"], ["#FFE066", "#FFF3B0"]),
        "leaf_bush": lambda w, h: paint_cluster(w, h, 105, 70, (30, 46), leafy),
        "blossom": lambda w, h: paint_cluster(w, h, 106, 40, (26, 40), leafy, ["#FFB3D1", "#FF8DBB", "#FFFFFF", "#FFC9DE"], 75),
        "palm_frond": lambda w, h: paint_frond(w, h, 107),
        "hedge": lambda w, h: paint_mass(w, h, 108, "#1F4419", [("#2C5F24", "#5E9A3B"), ("#2A5A22", "#4F8C34")], 520, (12, 20)),
        "bark": lambda w, h: paint_bark(w, h, 109),
        "palm_bark": lambda w, h: paint_bark(w, h, 110, palm=True),
        "pot": lambda w, h: paint_pot(w, h, 111),
        "canopy": lambda w, h: paint_mass(w, h, 112, "#22491C", [("#2F6A27", "#76B045"), ("#2B6024", "#5E9C3B"), ("#3A7A2E", "#8CC152")], 300, (20, 34)),
        "leaf_tree": lambda w, h: paint_cluster(w, h, 113, 150, (34, 54), leafy, ry=0.4),
        "blossom_core": lambda w, h: paint_mass(w, h, 114, "#E489AE", [("#F2A2C2", "#FFD3E4"), ("#EC93B8", "#FFC6DC")], 420, (12, 20),
                                                ["#FFFFFF", "#FFE0EC", "#FFB3D1"], 110, rough=0.55),
        "bush_core": lambda w, h: paint_mass(w, h, 115, "#1E4518", [("#2D6426", "#6AA843"), ("#285A21", "#558F36")], 360, (16, 26)),
    }
    for name, (x, y, w, h) in REG.items():
        cv = painters[name](w, h)
        col = cv.col
        if name not in OPAQUE:    # bleed: fill transparent pixels with the mean opaque colour (mip fringe guard)
            m = cv.a > 0.5
            mean = col[m].mean(0) if m.any() else np.array([0.3, 0.5, 0.2], np.float32)
            col = np.where(m[..., None], col, mean * 0.8)
        A[y:y + h, x:x + w] = np.clip(col, 0, 1)
        AL[y:y + h, x:x + w] = cv.a
        HT[y:y + h, x:x + w] = cv.ht
        RG[y:y + h, x:x + w] = np.where(cv.a > 0.5, cv.rgh, 0.8)
    os.makedirs(folder, exist_ok=True)
    paths = {}

    def save(fname, rgba, w, non_color):
        img = bpy.data.images.new("_fol_" + fname, width=w, height=w, alpha=True)
        if non_color:
            try:
                img.colorspace_settings.name = "Non-Color"
            except TypeError:
                pass
        img.pixels.foreach_set(rgba.ravel())
        p = os.path.join(folder, fname)
        img.filepath_raw = p
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        return p

    rgba = np.concatenate([A, AL[..., None]], -1)
    paths["Color"] = save("foliage_atlas_Color.png", rgba, ATLAS, False)
    h2 = HT.reshape(ATLAS // 2, 2, ATLAS // 2, 2).mean((1, 3))
    nrm = K.normal_map(h2 * 6.0, 0.55)
    paths["Normal"] = save("foliage_atlas_Normal.png", np.concatenate([nrm, np.ones(nrm.shape[:2] + (1,), np.float32)], -1),
                           ATLAS // 2, True)
    r2 = RG.reshape(ATLAS // 2, 2, ATLAS // 2, 2).mean((1, 3))
    paths["Roughness"] = save("foliage_atlas_Roughness.png", np.stack([r2, r2, r2, np.ones_like(r2)], -1), ATLAS // 2, True)
    # drifting-leaf / petal / pollen ParticleEmitter sheet: 256 RGBA, Grid2x2 flipbook (FlipbookMode Random)
    #   cells (top-left, top-right, bottom-left, bottom-right) = green leaf, yellow-green leaf, pink petal, pollen puff
    S = 128
    sheet = np.zeros((2 * S, 2 * S, 4), np.float32)
    cells = [(0, 1), (1, 1), (0, 0), (1, 0)]          # (col, row from the bottom)
    for i, (cx, cy) in enumerate(cells):
        cv = Canvas(S, S, 300 + i)
        if i < 2:
            c0, c1 = (_hx("#3E7E2C"), _hx("#8CC152")) if i == 0 else (_hx("#9DB43A"), _hx("#E2D86A"))
            cv.leaf(S * 0.18, S * 0.22, S * 0.8, S * 0.22, math.radians(45), c0, c1)
            cv.blade(S * 0.18, S * 0.12, 2.0, 0.0, _hx("#5B4A2A"), _hx("#6E5A30"), y0=S * 0.1, ao=False)
        elif i == 2:
            cv.leaf(S * 0.2, S * 0.2, S * 0.75, S * 0.3, math.radians(45), _hx("#FF9CC4"), _hx("#FFE0EC"), vein=False)
        else:
            Y, X = np.mgrid[0:S, 0:S]
            d = np.sqrt((X - S / 2) ** 2 + (Y - S / 2) ** 2) / (S * 0.42)
            cv.col[:] = np.asarray(_hx("#FFF4B0"), np.float32)
            cv.a[:] = np.clip(1 - d, 0, 1) ** 1.5
        a = cv.a if i == 3 else (cv.a > 0.5).astype(np.float32)
        sheet[cy * S:(cy + 1) * S, cx * S:(cx + 1) * S, :3] = np.clip(cv.col, 0, 1)
        sheet[cy * S:(cy + 1) * S, cx * S:(cx + 1) * S, 3] = a
    paths["Particles"] = save("foliage_particles.png", sheet, 2 * S, False)
    return paths


# =============================================================== Blender objects
def foliage_material(paths):
    import bpy
    mat = bpy.data.materials.get("foliage_atlas")
    if mat:
        return mat
    mat = bpy.data.materials.new("foliage_atlas")
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    img = bpy.data.images.load(paths["Color"], check_existing=True)
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = img
    nt.links.new(tc.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tc.outputs["Alpha"], bs.inputs["Alpha"])
    imr = bpy.data.images.load(paths["Roughness"], check_existing=True)
    imr.colorspace_settings.name = "Non-Color"
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = imr
    nt.links.new(tr.outputs["Color"], bs.inputs["Roughness"])
    imn = bpy.data.images.load(paths["Normal"], check_existing=True)
    imn.colorspace_settings.name = "Non-Color"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = imn
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    for attr, val in (("blend_method", "CLIP"), ("surface_render_method", "DITHERED"), ("use_backface_culling", False)):
        try:
            setattr(mat, attr, val)
        except (AttributeError, TypeError):
            pass
    return mat


def make_objects(b, base, coll, mat, suffix=""):
    import bpy
    import bmesh
    import pbr_bake
    objs = {}
    for g in sorted(b.groups):
        verts, polys, uvs = [], [], []
        for pts, puv in b.groups[g]:
            i0 = len(verts)
            verts.extend(pts)
            polys.append(list(range(i0, i0 + len(pts))))
            uvs.extend(puv)
        name = "%s_%s%s" % (base, g, suffix)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", [c for p in uvs for c in p])
        me.materials.append(mat)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(me)
        bm.free()
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        pbr_bake.shade(ob, 50.0)
        objs[g] = ob
    return objs


def roblox_centre(lo, hi):
    c = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
    s = (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
    return [round(c[0], 4), round(c[2], 4), round(-c[1], 4)], [round(s[0], 4), round(s[2], 4), round(s[1], 4)]


def run_blender(args):
    import bpy
    import pbr_bake
    import build_building_kit as K
    out = os.path.abspath(args.out)
    folder = os.path.join(out, "fbx", NAME)
    pbr_bake.clear_scene()
    paths = build_atlas(folder)
    mat = foliage_material(paths)
    errs, rows, lod0, lod1, centres, cols = [], {}, [], [], [], {}
    for base, fn in ASSETS.items():
        b0, b1 = fn(0), fn(1)
        c = bpy.data.collections.new(base)
        bpy.context.scene.collection.children.link(c)
        o0 = make_objects(b0, base, c, mat)
        o1 = make_objects(b1, base, c, mat, suffix="_LOD1")
        for o in o1.values():
            o.hide_set(True)
            o.hide_render = True
        cols[base] = (c, o0)
        lod0 += list(o0.values())
        lod1 += list(o1.values())
        t0 = sum(K.tri_count(o) for o in o0.values())
        t1 = sum(K.tri_count(o) for o in o1.values())
        lo, hi = b0.bounds()
        rows[base] = dict(meshparts=len(o0), parts={o.name: K.tri_count(o) for o in o0.values()}, tris_lod0=t0, tris_lod1=t1,
                          size_studs=roblox_centre(lo, hi)[1], sway_parts=[o.name for g, o in o0.items() if g in SWAY])
        if t0 > BUDGET[base]:
            errs.append("%s LOD0 %d > %d" % (base, t0, BUDGET[base]))
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        for g in b0.groups:
            glo, ghi = b0.bounds(g)
            cc, ss = roblox_centre(glo, ghi)
            centres.append(dict(meshpart="%s_%s" % (base, g), asset=base, group=g, centre=cc, size=ss, sway=g in SWAY))
    p0 = os.path.join(folder, NAME + ".fbx")
    p1 = os.path.join(folder, NAME + "_LOD1.fbx")
    K.export_objects(lod0, p0, embed=False)
    for o in lod1:
        o.hide_set(False)
    K.export_objects(lod1, p1, embed=False)
    for o in lod1:
        o.hide_set(True)
    v2_0 = [o for o in lod0 if any(o.name.startswith(a + "_") for a in V2)]
    v2_1 = [o for o in lod1 if any(o.name.startswith(a + "_") for a in V2)]
    K.export_objects(v2_0, os.path.join(folder, NAME + "_v2.fbx"), embed=False)
    for o in v2_1:
        o.hide_set(False)
    K.export_objects(v2_1, os.path.join(folder, NAME + "_v2_LOD1.fbx"), embed=False)
    for o in v2_1:
        o.hide_set(True)
    note = "pivot = bottom centre of each asset (ground contact); Roblox axes, studs; place part.CFrame = pivot * CFrame.new(centre) * Rpi"
    with open(os.path.join(folder, NAME + "_PartCentres.json"), "w") as fh:
        json.dump(dict(pivot_note=note, parts=centres), fh, indent=2)
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(note="one invisible Box Part per placement, centred (0, Y/2, 0) above the pivot, scaled with the placement; "
                            "assets not listed have no collider (grass, flowers, bushes are walk-through)", proxy_size=COLLISION), fh, indent=2)
    sizes = {k: H_fbx_mb(v) for k, v in (("lod0", p0), ("lod1", p1))}
    report = dict(name=NAME, assets=rows, atlas=dict(color="1024 RGBA", normal="512", roughness="512",
                                                     gpu_mb_estimate=round((1024 * 1024 * 4 + 2 * 512 * 512 * 4) * 4 / 3 / 2 ** 20, 1)),
                  fbx_mb=sizes, errors=errs)
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))
    print("\nFoliage kit")
    for k, r in rows.items():
        print("  %-20s LOD0 %5d LOD1 %5d MP %d size %s" % (k, r["tris_lod0"], r["tris_lod1"], r["meshparts"], r["size_studs"]))
    print("  FBX MB", sizes)
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        render_previews(out, cols, mat)
    return bool(errs)


def H_fbx_mb(p):
    return round(os.path.getsize(p) / 2 ** 20, 2) if os.path.exists(p) else None


def render_previews(out, cols, mat):
    import bpy
    import pbr_bake
    scene = bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=True)
    for attr, val in (("taa_render_samples", 48), ("use_shadows", True), ("use_gtao", True), ("use_raytracing", True)):
        try:
            setattr(scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.42, 0.62, 0.95, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    stage = bpy.data.collections.new("_preview")
    scene.collection.children.link(stage)
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.color = (1.0, 0.95, 0.85)
    sun.data.angle = math.radians(2)
    stage.objects.link(sun)
    sun.location = (40, -60, 70)
    pbr_bake._look_at(sun, (0, 0, 0))
    gm = bpy.data.materials.new("_ground")
    gm.use_nodes = True
    gb = gm.node_tree.nodes.get("Principled BSDF")
    gb.inputs["Base Color"].default_value = (0.16, 0.32, 0.1, 1)
    gb.inputs["Roughness"].default_value = 0.95
    me = bpy.data.meshes.new("_ground")
    me.from_pydata([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(gm)
    stage.objects.link(bpy.data.objects.new("_ground", me))
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    cam.data.clip_end = 2000
    prev = os.path.join(out, "previews")
    os.makedirs(prev, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    for base, (c, o0) in cols.items():
        for b2, (c2, o2) in cols.items():
            for o in o2.values():
                o.hide_render = b2 != base
        lo = [min(o.bound_box[i][k] for o in o0.values() for i in range(8)) for k in range(3)]
        hi = [max(o.bound_box[i][k] for o in o0.values() for i in range(8)) for k in range(3)]
        size = max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
        tgt = (0, 0, (hi[2] + lo[2]) * 0.45)
        d = size * 1.9 + 2
        cam.location = (d * 0.55, -d * 0.85, tgt[2] + d * 0.35)
        cam.data.lens = 45
        pbr_bake._look_at(cam, tgt)
        scene.render.resolution_x = scene.render.resolution_y = 512
        scene.render.filepath = os.path.join(prev, "foliage_%s.png" % base.replace("fol_", ""))
        bpy.ops.render.render(write_still=True)
    # contact: everything in one scene, trees at the back
    layout = {"fol_tree_shade": (-26, 30), "fol_tree_palm_twin": (0, 34), "fol_tree_blossom": (22, 28), "fol_tree_sapling": (36, 14),
              "fol_bush_round": (-20, 6), "fol_bush_flowering": (-8, 4), "fol_hedge_trimmed": (8, 8), "fol_planter_pot": (22, 2),
              "fol_grass_patch_l": (-24, -10), "fol_grass_clump_m": (-12, -10), "fol_grass_clump_s": (-6, -14), "fol_grass_tall": (2, -10),
              "fol_flowers_sunny": (10, -12), "fol_flowers_berry": (18, -12),
              "fol_grass_edge": (28, -6), "fol_grass_tuft": (30, -14)}
    for base, (c, o0) in cols.items():
        for o in o0.values():
            o.hide_render = True
            x, y = layout[base]
            ob = bpy.data.objects.new(o.name + "_c", o.data)
            ob.location = (x, y, 0)
            stage.objects.link(ob)
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    cam.location = (4, -78, 26)
    cam.data.lens = 38
    pbr_bake._look_at(cam, (2, 8, 6))
    scene.render.filepath = os.path.join(prev, "foliage_contact.png")
    bpy.ops.render.render(write_still=True)
    print("  previews written to", prev)


def run_dry():
    errs = []
    for base, fn in ASSETS.items():
        b0, b1 = fn(0), fn(1)
        lo, hi = b0.bounds()
        print("  %-20s LOD0 %5d LOD1 %5d groups %s size %s" % (base, b0.tris(), b1.tris(), b0.group_tris(), roblox_centre(lo, hi)[1]))
        if b0.tris() > BUDGET[base]:
            errs.append("%s LOD0 %d > %d" % (base, b0.tris(), BUDGET[base]))
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


def main():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description="Build the Crumbton foliage kit.")
    p.add_argument("--out")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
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
