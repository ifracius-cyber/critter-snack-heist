"""Crumbton BEACH PROPS kit (owner: "Add props to the beach"; "Make sure beaches dont have any trees or anything.
Instead add beach props like sand castles, seats, umbrellas, sand plants, etc.").

18 props, prefix beach_, each its own MeshPart in ONE uploaded Model, all sharing ONE 1024 PBR texture set
(beach_props_kit_{Color,Normal,Roughness,Metalness}). Cartoon proportions, chunky chamfers, warm Crumbton palette
(coral / cream / mint / teal / butter / sky), kid-safe. No palm or other trees (owner: no trees on beaches).

    beach_umbrella_a / _b       striped parasol, coral+cream / teal+butter (8 gores, valance, finial), 7.9 tall
    beach_towel_a / _b          flat towel, coral/cream/butter stripes / mint gingham, fringed ends
    beach_lounger               wooden sun lounger, striped sling, raised back
    beach_deck_chair            folding deck chair (seat), striped canvas sling
    beach_sandcastle_a          bucket towers + walls + keep with a coral flag
    beach_sandcastle_b          bigger: moat ring with water, two-tier keep, 4 towers, 2 flags, plank bridge
    beach_lifeguard_tower       ~14 studs: splayed legs, X braces, deck, railing, mint hut, striped roof, flag,
                                life ring, front ladder
    beach_snack_cart            mint cart on wheels, handle, striped parasol, ice-cream cones on the counter
    beach_surf_rack             wooden rack with 3 boards (coral, mint, butter, centre stripes)
    beach_ball                  6-gore beach ball
    beach_bucket_spade          bucket with handle + spade
    beach_rocks                 cluster of 4 rounded rocks
    beach_driftwood             bleached bent log with branch stubs
    beach_dune_grass            dune grass clump (<= 400 tris)
    beach_sea_oats              sea oats tuft with drooping seed heads (<= 400 tris)
    beach_ice_plant             succulent ice-plant patch with pink flowers (<= 400 tris)

Pipeline = build_tree_grate.py / build_shipwreck.py (shared helpers imported from build_shipwreck): pure-Python mesh
soup with palette zones -> procedural layered materials -> multi-object Smart UV pack -> one Cycles bake of
Color / Normal / Roughness / Metalness for the whole kit -> beach_props_kit_PBR -> LOD1 per prop -> FBX.

    blender --background --factory-startup --python build_beach_props.py -- --out <assets/blender/out>
    blender --background --factory-startup --python build_beach_props.py -- --dry-run

Outputs (<out> = assets/blender/out):
    <out>/beach_props/beach_props.blend, beach_props_report.json
    <out>/beach_props/beach_props_kit.fbx            UPLOAD: 18 MeshParts in a row (x spacing), one Model
    <out>/beach_props/beach_props_kit_LOD1.fbx       LOD1 reference
    <out>/beach_props/textures/beach_props_kit_{Color,Normal,Roughness,Metalness}.png (1024)
    <out>/previews/beach_props.png                   3/4 beach scene

Conventions: 1 BU = 1 stud, Z up, each prop's origin = bottom centre (z 0 = sand), front = -Y, outward normals,
triangulated. In Studio a MeshPart's pivot is its bbox centre: set PivotOffset = CFrame.new(0, -Size.Y/2, 0) to pivot
on the base.
"""

import json
import math
import os
import random
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import palette  # noqa: E402
import build_prop_kit as P  # noqa: E402
import build_pickup_props as PP  # noqa: E402
import build_shipwreck as S  # noqa: E402  (shared bake / export / preview helpers, sheet / rope / broken_post)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

P.REALISTIC = True
P.SEG_MULT = 1.0

KIT_ID = "beach_props_kit"
PROP_BUDGET = 1500
PLANT_BUDGET = 400
LOD1_RATIO = 0.45

EXTRA_PBR = {
    "bz_fab_coral":  ("#F0705A", "#D85A46", 0.80, 0.0, "noise", 9.0, 0.20),
    "bz_fab_cream":  ("#F7EDD6", "#E4D6B8", 0.82, 0.0, "noise", 9.0, 0.20),
    "bz_fab_mint":   ("#7FD8C4", "#62BCA8", 0.80, 0.0, "noise", 9.0, 0.20),
    "bz_fab_mintlt": ("#BDEDE0", "#A2DACB", 0.80, 0.0, "noise", 9.0, 0.20),
    "bz_fab_teal":   ("#3FA7A0", "#2F8A84", 0.80, 0.0, "noise", 9.0, 0.20),
    "bz_fab_butter": ("#F7D774", "#E6C058", 0.80, 0.0, "noise", 9.0, 0.20),
    "bz_fab_white":  ("#FBF8F0", "#E8E2D4", 0.82, 0.0, "noise", 9.0, 0.20),
    "bz_fab_sky":    ("#7EC8F0", "#62AED8", 0.80, 0.0, "noise", 9.0, 0.20),
    "bz_wood":       ("#B47C4A", "#8E5E36", 0.66, 0.0, "noise", 2.5, 0.30),
    "bz_wood_white": ("#F2EEE4", "#D8D0BE", 0.62, 0.0, "noise", 3.0, 0.20),
    "bz_paint_mint": ("#7ED3BD", "#5EB49E", 0.58, 0.0, "noise", 4.0, 0.15),
    "bz_paint_coral": ("#EE6E58", "#CC5644", 0.58, 0.0, "noise", 4.0, 0.15),
    "bz_paint_butter": ("#F6D46E", "#E0BA50", 0.58, 0.0, "noise", 4.0, 0.15),
    "bz_plas_red":   ("#E8483C", "#C8362C", 0.32, 0.0, "smooth", 3.0, 0.02),
    "bz_plas_blue":  ("#3E8EE0", "#2E74C0", 0.32, 0.0, "smooth", 3.0, 0.02),
    "bz_plas_yellow": ("#F7CF3A", "#E0B428", 0.32, 0.0, "smooth", 3.0, 0.02),
    "bz_plas_white": ("#FBFAF6", "#E6E2DA", 0.32, 0.0, "smooth", 3.0, 0.02),
    "bz_plas_mint":  ("#6FD6BE", "#52BAA2", 0.32, 0.0, "smooth", 3.0, 0.02),
    "bz_plas_coral": ("#F27A62", "#D8604A", 0.32, 0.0, "smooth", 3.0, 0.02),
    "bz_sand":       ("#E2C48E", "#C8A870", 0.92, 0.0, "voronoi", 14.0, 0.55),
    "bz_sand_wet":   ("#C9A36C", "#A88650", 0.85, 0.0, "voronoi", 14.0, 0.55),
    "bz_water":      ("#5CC6D4", "#3EA8BC", 0.10, 0.0, "smooth", 2.0, 0.02),
    "bz_rock":       ("#A49A8C", "#7E766A", 0.80, 0.0, "voronoi", 2.5, 0.65),
    "bz_rock_dark":  ("#857C70", "#625A50", 0.84, 0.0, "voronoi", 2.5, 0.65),
    "bz_drift":      ("#CDBFA8", "#A89A84", 0.82, 0.0, "noise", 2.0, 0.45),
    "bz_grass":      ("#A2BC5C", "#7E9A40", 0.70, 0.0, "noise", 6.0, 0.15),
    "bz_grass_dry":  ("#D8C47E", "#BCA460", 0.75, 0.0, "noise", 6.0, 0.15),
    "bz_oat":        ("#D9B66A", "#B8944A", 0.75, 0.0, "noise", 10.0, 0.30),
    "bz_succ":       ("#6FAE62", "#548E4A", 0.45, 0.0, "noise", 8.0, 0.10),
    "bz_succ_red":   ("#C0584A", "#9A4038", 0.45, 0.0, "noise", 8.0, 0.10),
    "bz_flower":     ("#F05AA6", "#D44088", 0.50, 0.0, "noise", 12.0, 0.10),
    "bz_flower_mid": ("#F7D774", "#E0BA50", 0.60, 0.0, "noise", 12.0, 0.20),
    "bz_shell":      ("#F8C8C0", "#E8A8A0", 0.50, 0.0, "noise", 8.0, 0.20),
    "bz_metal":      ("#C8D0D8", "#A8B2BC", 0.30, 1.0, "noise", 20.0, 0.05),
    "bz_icecream":   ("#FFE6EE", "#F8C8D8", 0.55, 0.0, "noise", 10.0, 0.25),
    "bz_cone":       ("#E0A050", "#B87A34", 0.70, 0.0, "voronoi", 10.0, 0.40),
}
_FAB = [("streaks", 24, "#FFFFFF", 1, 0.04, 0.18), ("pores", 70, "#000000", -1, 0.05, 0.10)]
_WOOD = [("streaks", 3.0, "#D8A070", 1, 0.12, 0.4), ("spots", 1.3, "#4A2A12", -1, 0.05, 0.45)]
_PAINT = [("smudge", 3.0, "#B48A60", -1, 0.12, 0.30)]
EXTRA_FEATURES = {k: _FAB for k in EXTRA_PBR if k.startswith("bz_fab")}
EXTRA_FEATURES.update({
    "bz_wood": _WOOD, "bz_wood_white": [("smudge", 3.0, "#B8A88C", -1, 0.1, 0.35), ("streaks", 3.0, "#FFFFFF", 1, 0.0, 0.3)],
    "bz_paint_mint": _PAINT, "bz_paint_coral": _PAINT, "bz_paint_butter": _PAINT,
    "bz_plas_red": [("smudge", 3, "#F06A5A", 0, -0.08, 0.4)], "bz_plas_blue": [("smudge", 3, "#6AAAF0", 0, -0.08, 0.4)],
    "bz_plas_yellow": [("smudge", 3, "#FFE070", 0, -0.08, 0.4)], "bz_plas_white": [("smudge", 3, "#FFFFFF", 0, -0.08, 0.4)],
    "bz_plas_mint": [("smudge", 3, "#9AE8D4", 0, -0.08, 0.4)], "bz_plas_coral": [("smudge", 3, "#FF9C84", 0, -0.08, 0.4)],
    "bz_sand": [("specks", 40, "#FFF2D0", 1, 0.0, 0.45), ("pores", 25, "#9A7A4A", -1, 0.0, 0.4)],
    "bz_sand_wet": [("specks", 40, "#E8D0A0", 1, 0.0, 0.35), ("pores", 25, "#7A5A34", -1, 0.0, 0.4)],
    "bz_water": [("smudge", 2.0, "#9EE6EE", 0, 0.05, 0.5)],
    "bz_rock": [("pores", 10, "#5A544C", -1, 0.1, 0.5), ("specks", 25, "#E8E0D0", 1, 0.05, 0.35),
                ("spots", 2.0, "#7E8A60", 0, 0.05, 0.25)],
    "bz_rock_dark": [("pores", 10, "#3E3A34", -1, 0.1, 0.5), ("specks", 25, "#D0C8B8", 1, 0.05, 0.3)],
    "bz_drift": [("streaks", 3.0, "#EDE2CC", 1, 0.1, 0.55), ("spots", 1.2, "#6A5A48", -1, 0.05, 0.5),
                 ("pores", 18, "#8A7A64", -1, 0.05, 0.3)],
    "bz_grass": [("streaks", 10, "#C8D880", 1, -0.05, 0.4)], "bz_grass_dry": [("streaks", 10, "#F0DFA0", 1, 0.0, 0.4)],
    "bz_oat": [("pores", 40, "#8A6A30", -1, 0.05, 0.4)], "bz_succ": [("streaks", 8, "#9ACC80", 1, -0.05, 0.35)],
    "bz_flower": [("streaks", 14, "#FFA0D0", 1, 0.0, 0.35)], "bz_flower_mid": [("specks", 40, "#C08A20", -1, 0.0, 0.5)],
    "bz_shell": [("streaks", 8, "#FFFFFF", 1, -0.05, 0.4)], "bz_icecream": [("smudge", 3, "#FFFFFF", 1, -0.1, 0.4)],
    "bz_cone": [("pores", 18, "#8A5420", -1, 0.05, 0.5)],
})
EXTRA_SSS = {"bz_grass": ("#D0F080", 0.4), "bz_grass_dry": ("#FFF0A0", 0.35), "bz_succ": ("#B0F090", 0.4),
             "bz_flower": ("#FF90C8", 0.45), "bz_fab_coral": ("#FFB0A0", 0.2), "bz_fab_cream": ("#FFF8E8", 0.2),
             "bz_icecream": ("#FFF0F4", 0.4)}
S.register_zones(EXTRA_PBR, EXTRA_FEATURES, EXTRA_SSS)


# =============================================================== helpers

def tube(path, radii, n, color, cap=True):
    """Round tube with per-point radius along a 3D path (ref = world Z or Y). Tris = 2n(k-1) + 2(n-2)."""
    k = len(path)
    verts, rings = [], []
    for i in range(k):
        t = P._norm(P._v_sub(path[min(i + 1, k - 1)], path[max(i - 1, 0)]))
        ref = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (0.0, 1.0, 0.0)
        nn = P._norm(P._cross(t, ref))
        bb = P._cross(t, nn)
        ring = []
        for j in range(n):
            a = 2.0 * math.pi * j / n
            ring.append(len(verts))
            verts.append(P._v_add(path[i], P._v_add(P._v_scale(nn, radii[i] * math.cos(a)),
                                                    P._v_scale(bb, radii[i] * math.sin(a)))))
        rings.append(ring)
    faces = []
    for i in range(k - 1):
        for j in range(n):
            j1 = (j + 1) % n
            faces.append((rings[i][j], rings[i + 1][j], rings[i + 1][j1], rings[i][j1]))
    cols = [color] * len(faces)
    # fix winding to outward using the ring centre
    fixed = []
    for f in faces:
        ctr = tuple(sum(verts[v][d] for v in f) / 4.0 for d in range(3))
        i = min(range(k), key=lambda q: P._dot(P._v_sub(path[q], ctr), P._v_sub(path[q], ctr)))
        fixed.append(S.face_toward(verts, f, P._v_sub(ctr, path[i])))
    faces = fixed
    if cap:
        t0 = P._v_sub(path[0], path[1])
        t1 = P._v_sub(path[-1], path[-2])
        faces.append(S.face_toward(verts, tuple(rings[0]), t0))
        cols.append(color)
        faces.append(S.face_toward(verts, tuple(rings[-1]), t1))
        cols.append(color)
    return verts, faces, cols


def blade(base, direction, length, width, bend, color, back_color=None):
    """Grass blade: curved tapering ribbon, double sided. 10 tris."""
    d = P._norm(direction)
    side = P._norm(P._cross(d, (0.0, 0.0, 1.0))) if abs(d[2]) < 0.99 else (1.0, 0.0, 0.0)
    out = P._norm((d[0], d[1], 0.0)) if abs(d[2]) < 0.999 else (0.0, -1.0, 0.0)
    pts = []
    for t in (0.0, 0.45, 0.8, 1.0):
        p = P._v_add(base, P._v_scale(d, length * t))
        p = P._v_add(p, P._v_scale(out, bend * length * t * t))
        p = (p[0], p[1], p[2] - bend * length * 0.35 * t * t)
        pts.append(p)
    ws = [width, width * 0.8, width * 0.45, 0.0]
    verts = []
    for p, w in zip(pts, ws):
        verts.append(P._v_add(p, P._v_scale(side, -w / 2)))
        verts.append(P._v_add(p, P._v_scale(side, w / 2)))
    faces = [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 6)]
    back = [tuple(reversed(f)) for f in faces]
    # second side gets its own vertices pushed slightly back so normals stay clean
    nrm = P._norm(P._cross(side, d))
    vb = [P._v_sub(v, P._v_scale(nrm, 0.015)) for v in verts]
    base_i = len(verts)
    verts += vb
    back = [tuple(i + base_i for i in f) for f in back]
    # orient: front faces toward nrm
    faces = [S.face_toward(verts, f, nrm) for f in faces]
    back = [S.face_toward(verts, f, P._v_scale(nrm, -1.0)) for f in back]
    return verts, faces + back, [color] * 3 + [back_color or color] * 3


def canopy(radius, z_rim, z_tip, n, col_fn, valance=0.42):
    """Parasol canopy: closed shell (top + underside) with striped gores + a short valance ring."""
    r = radius
    zr = z_rim
    h = z_tip - z_rim
    prof = [(0.12, zr + h * 0.72), (0.45 * r / 3.9, zr + h * 0.75), (1.7 * r / 3.9, zr + h * 0.5),
            (2.9 * r / 3.9, zr + h * 0.22), (r - 0.05, zr - 0.04), (r, zr + 0.04), (3.0 * r / 3.9, zr + h * 0.3),
            (1.8 * r / 3.9, zr + h * 0.65), (0.6 * r / 3.9, zr + h * 0.93), (0.0, z_tip)]
    m = P.Mesh("_canopy")
    m.add(P.lathe(prof, n, lambda b, k: col_fn(k // 2), exact=True))
    m.add(P.lathe([(r - 0.07, zr - valance), (r + 0.02, zr - valance), (r + 0.02, zr + 0.02), (r - 0.07, zr + 0.02)],
                  n, lambda b, k: col_fn(k // 2 + 1), closed=True, exact=True))
    return m


def surfboard_outline(L, W, npts=11):
    pts = []
    ys = [-L / 2 + L * i / (npts - 1) for i in range(npts)]
    for y in ys:
        t = (y - 0.08 * L) / (L / 2 + 0.08 * L) if y > 0.08 * L else (y - 0.08 * L) / (L / 2 - 0.08 * L)
        hw = W / 2 * max(1.0 - abs(t) ** 2.2, 0.0) ** 0.55
        pts.append((max(hw, 0.04), y))
    right = [(x, y) for x, y in pts]
    left = [(-x, y) for x, y in reversed(pts)]
    return right + left


def lumpy_rock(r, sx, sy, sz, seed, color):
    rng = random.Random(seed)
    v, f, c = P.lathe(P.sphere_profile(r, 5), 8, color, exact=True)
    out = []
    phase = [rng.uniform(0, 6.28) for _ in range(6)]
    for x, y, z in v:
        a = math.atan2(y, x)
        e = math.atan2(z, math.hypot(x, y))
        k = 1.0 + 0.13 * math.sin(3 * a + phase[0]) * math.cos(2 * e + phase[1]) + 0.08 * math.sin(5 * a + phase[2])
        out.append((x * k * sx, y * k * sy, z * k * sz))
    return out, f, c


# =============================================================== props

def build_umbrella(name, a, b):
    m = P.Mesh(name)
    m.add(P.cylinder(0.11, 7.5, 8, "bz_wood"), label="pole")
    m.add(P.cylinder(0.2, 0.35, 8, "bz_metal"), loc=(0, 0, 6.95), label="hub")
    m.add(P.cylinder(0.17, 0.25, 8, "bz_metal"), loc=(0, 0, 3.4), label="clamp")
    m.add(canopy(3.9, 6.15, 7.75, 16, lambda k: a if k % 2 == 0 else b), label="canopy")
    m.add(P.sphere(0.17, 8, 4, "bz_wood"), loc=(0, 0, 7.85), label="finial")
    # ribs under the canopy
    for k in range(8):
        ang = 360.0 * k / 8 - 90.0 - 22.5 + 22.5
        tip = (3.6 * math.cos(math.radians(ang)), 3.6 * math.sin(math.radians(ang)), 6.25)
        m.add(S.rope([(0, 0, 7.15), (tip[0] * 0.5, tip[1] * 0.5, 6.95), tip], 0.045, "bz_metal"), label="rib")
    return m


def build_towel(name, pattern):
    m = P.Mesh(name)
    nu, nv, W, L, H = 7, 13, 3.4, 6.2, 0.06
    rng = random.Random(len(name))
    verts, faces, cols = [], [], []
    grid = []
    for r in range(nv + 1):
        row = []
        y = -L / 2 + L * r / nv
        for c in range(nu + 1):
            x = -W / 2 + W * c / nu
            z = H + 0.025 * math.sin(r * 1.3 + c * 0.7) + rng.uniform(-0.008, 0.008)
            row.append(len(verts))
            verts.append((x, y, z))
        grid.append(row)

    def col_a(r, c):
        return ["bz_fab_coral", "bz_fab_cream", "bz_fab_butter", "bz_fab_cream"][(r // 1 + 0) % 4] \
            if 1 <= r < nv - 1 else "bz_fab_teal"

    def col_b(r, c):
        if r in (0, nv - 1):
            return "bz_fab_teal"
        if r % 2 and c % 2:
            return "bz_fab_mint"
        if r % 2 or c % 2:
            return "bz_fab_mintlt"
        return "bz_fab_white"
    cf = col_a if pattern == "a" else col_b
    for r in range(nv):
        for c in range(nu):
            f = (grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c])
            faces.append(S.face_toward(verts, f, (0, 0, 1)))
            cols.append(cf(r, c))
    # skirt down to the sand
    edge = [grid[0][c] for c in range(nu + 1)] + [grid[r][nu] for r in range(1, nv + 1)] + \
           [grid[nv][c] for c in range(nu - 1, -1, -1)] + [grid[r][0] for r in range(nv - 1, 0, -1)]
    low = []
    for v in edge:
        x, y, z = verts[v]
        low.append(len(verts))
        verts.append((x, y, 0.0))
    for i in range(len(edge)):
        i1 = (i + 1) % len(edge)
        f = (edge[i], edge[i1], low[i1], low[i])
        ctr = tuple(sum(verts[q][d] for q in f) / 4.0 for d in range(3))
        faces.append(S.face_toward(verts, f, (ctr[0], ctr[1], 0.0)))
        cols.append("bz_fab_teal")
    m.add((verts, faces, cols), label="towel")
    # fringe tabs at both ends
    for sy in (-1, 1):
        for c in range(nu + 1):
            x = -W / 2 + W * c / nu
            m.add(P.box(0.12, 0.38, 0.03, "bz_fab_white"), loc=(x * 0.96, sy * (L / 2 + 0.17), 0.015),
                  rot=(0, 0, rng.uniform(-12, 12)), label="fringe")
    return m


def build_lounger():
    m = P.Mesh("beach_lounger")
    path = [(-3.0, 1.25), (-1.2, 1.18), (0.9, 1.25), (1.8, 2.0), (2.7, 2.95)]
    rows = []
    for y, z in path:
        rows.append([(x, y, z) for x in (-1.0, -0.5, 0.0, 0.5, 1.0)])
    rows = [[(p[0], p[1], p[2]) for p in row] for row in rows]
    cols5 = ["bz_fab_teal", "bz_fab_white", "bz_fab_teal", "bz_fab_white"]
    sl = P.Mesh("_sling")
    for c in range(4):
        sub = [[row[c], row[c + 1]] for row in rows]
        sl.add(S.sheet(sub, cols5[c], offset=0.05))
    m.add(sl, label="sling")
    for sx in (-1, 1):
        rail = [(sx * 1.15, y, z - 0.05) for y, z in path]
        m.add(P.sweep(rail, [(-0.11, -0.13), (0.11, -0.13), (0.11, 0.13), (-0.11, 0.13)], "bz_wood",
                      ref=(1.0, 0.0, 0.0)), label="rail")
        for y in (-2.8, 0.8):
            m.add(PP.rbox(0.24, 0.24, 1.2, "bz_wood", ch=0.05), loc=(sx * 1.15, y, 0.6), label="leg")
        m.add(PP.rbox(0.2, 1.8, 0.2, "bz_wood", ch=0.05), loc=(sx * 1.15, 1.75, 1.45), rot=(-40, 0, 0), label="strut")
    for y, z in ((-3.0, 1.15), (0.9, 1.15), (2.7, 2.85)):
        m.add(PP.rbox(2.5, 0.22, 0.2, "bz_wood", ch=0.05), loc=(0, y, z), label="crossbar")
    return m


def build_deck_chair():
    m = P.Mesh("beach_deck_chair")
    # side frames: front legs (lean back), back legs/backrest bars, seat rails, armrests
    for sx in (-1, 1):
        x = sx * 1.15
        m.add(PP.rbox(0.2, 0.2, 2.2, "bz_wood", ch=0.05), loc=(x, -0.9, 1.05), rot=(-18, 0, 0), label="front_leg")
        m.add(PP.rbox(0.2, 0.2, 3.9, "bz_wood", ch=0.05), loc=(x, 0.55, 1.85), rot=(28, 0, 0), label="back_bar")
        m.add(PP.rbox(0.18, 2.5, 0.18, "bz_wood", ch=0.05), loc=(x, -0.25, 1.15), rot=(-6, 0, 0), label="seat_rail")
        m.add(PP.rbox(0.36, 1.8, 0.16, "bz_wood", ch=0.05), loc=(x * 1.04, -0.55, 2.05), label="armrest")
    for (y, z) in ((-1.45, 0.12), (-1.25, 1.25), (1.4, 0.12), (1.35, 3.55)):
        m.add(PP.rbox(2.5, 0.18, 0.18, "bz_wood", ch=0.05), loc=(0, y, z), label="crossbar")
    # sagging canvas sling from the front crossbar to the backrest top
    path = [(-1.25, 1.3), (-0.6, 0.95), (0.1, 0.95), (0.7, 1.8), (1.25, 3.45)]
    rows = [[(x, y, z) for x in (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0)] for y, z in path]
    cz = ["bz_fab_coral", "bz_fab_white", "bz_fab_coral", "bz_fab_white", "bz_fab_coral"]
    for c in range(5):
        m.add(S.sheet([[row[c], row[c + 1]] for row in rows], cz[c], offset=0.05), label="sling")
    return m


def bucket_tower(r_bot, r_top, h, color, crenels=4, cren_color=None):
    m = P.Mesh("_tower")
    prof = [(r_bot, 0.0), (r_bot * 0.97, h * 0.25), (r_bot * 1.02, h * 0.28), (r_top * 1.05, h * 0.62),
            (r_top, h * 0.65), (r_top, h), (0.0, h)]
    m.add(P.lathe(prof, 10, color, exact=True))
    for k in range(crenels):
        a = 2 * math.pi * k / crenels
        m.add(PP.rbox(0.34, 0.34, 0.32, cren_color or color, ch=0.06),
              loc=(r_top * 0.82 * math.cos(a), r_top * 0.82 * math.sin(a), h + 0.15), rot=(0, 0, math.degrees(a)))
    return m


def flag(m, x, y, z, h, color, color2=None):
    m.add(P.cylinder(0.05, h, 5, "bz_wood"), loc=(x, y, z), label="flagpole")
    m.add(P.prism([(0, 0), (0.9, -0.28), (0, -0.56)], [(-0.02, 1.0), (0.02, 1.0)], color),
          loc=(x + 0.04, y, z + h - 0.02), rot=(90, 0, 0), label="flag")


def build_sandcastle_a():
    m = P.Mesh("beach_sandcastle_a")
    m.add(P.lathe([(2.6, 0.0), (2.3, 0.3), (1.9, 0.48), (0.0, 0.5)], 12, "bz_sand_wet", exact=True), label="mound")
    pts = [(-1.3, -1.3), (1.3, -1.3), (1.3, 1.3), (-1.3, 1.3)]
    for x, y in pts:
        m.add(bucket_tower(0.62, 0.48, 1.6, "bz_sand", 4), loc=(x, y, 0.4), label="tower")
    for i in range(4):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % 4]
        ln = math.hypot(x1 - x0, y1 - y0) - 0.9
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        m.add(PP.rbox(ln, 0.42, 0.85, "bz_sand", ch=0.08), loc=((x0 + x1) / 2, (y0 + y1) / 2, 0.85),
              rot=(0, 0, ang), label="wall")
    m.add(bucket_tower(0.85, 0.65, 2.2, "bz_sand", 6), loc=(0, 0, 0.45), label="keep")
    flag(m, 0, 0, 2.7, 1.5, "bz_fab_coral")
    m.add(PP.puffy_star(0.28, 0.1, "bz_paint_coral", inner=0.45), loc=(-0.6, -1.85, 0.42), rot=(-70, 0, 10),
          label="starfish")
    m.add(P.lathe([(0.0, 0.0), (0.25, 0.02), (0.2, 0.12), (0.0, 0.16)], 7, "bz_shell", exact=True),
          loc=(0.7, -1.9, 0.3), rot=(-40, 0, 0), label="shell")
    return m


def build_sandcastle_b():
    m = P.Mesh("beach_sandcastle_b")
    # outer bank + water ring (moat) + castle island
    m.add(P.lathe([(4.7, 0.0), (4.45, 0.32), (4.1, 0.38), (3.85, 0.16), (3.8, 0.06), (0.0, 0.06)], 16,
                  lambda b, k: "bz_sand_wet" if b < 3 else "bz_sand_wet", exact=True), label="bank")
    m.add(P.lathe([(3.86, 0.1), (3.2, 0.1), (0.0, 0.1)], 16, "bz_water", exact=True), label="moat_water")
    m.add(P.lathe([(3.2, 0.05), (3.0, 0.6), (2.7, 0.85), (0.0, 0.88)], 14, "bz_sand", exact=True), label="island")
    pts = [(-1.9, -1.9), (1.9, -1.9), (1.9, 1.9), (-1.9, 1.9)]
    for x, y in pts:
        m.add(bucket_tower(0.72, 0.56, 2.0, "bz_sand", 4), loc=(x, y, 0.8), label="tower")
    for i in range(4):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % 4]
        ln = math.hypot(x1 - x0, y1 - y0) - 1.0
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        m.add(PP.rbox(ln, 0.5, 1.1, "bz_sand", ch=0.1), loc=((x0 + x1) / 2, (y0 + y1) / 2, 1.35),
              rot=(0, 0, ang), label="wall")
        for t in (0.3, 0.7):
            m.add(PP.rbox(0.36, 0.5, 0.3, "bz_sand", ch=0.06), loc=(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 2.0),
                  rot=(0, 0, ang), label="merlon")
    m.add(bucket_tower(1.35, 1.1, 2.0, "bz_sand", 6), loc=(0, 0, 0.85), label="keep_lo")
    m.add(bucket_tower(0.85, 0.66, 1.6, "bz_sand_wet", 5), loc=(0, 0, 2.85), label="keep_hi")
    flag(m, 0, 0, 4.4, 1.6, "bz_fab_teal")
    flag(m, 1.9, 1.9, 2.95, 1.2, "bz_fab_coral")
    # gate + plank bridge over the moat at the front
    m.add(PP.rbox(0.9, 0.2, 0.9, "bz_wood", ch=0.06), loc=(0, -2.15, 1.25), label="gate")
    m.add(PP.rbox(1.0, 2.3, 0.14, "bz_wood", ch=0.04), loc=(0, -3.65, 0.3), rot=(6, 0, 0), label="bridge")
    for k, (x, y) in enumerate(((-3.0, -3.4), (3.2, -2.9), (-3.4, 2.6))):
        m.add(P.lathe([(0.0, 0.0), (0.24, 0.02), (0.2, 0.12), (0.0, 0.15)], 7, "bz_shell", exact=True),
              loc=(x, y, 0.55), rot=(-30, 0, k * 60), label="shell")
    return m


def build_lifeguard_tower():
    m = P.Mesh("beach_lifeguard_tower")
    deck_z = 7.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = (sx * 2.35, sy * 2.35, 0.0)
            b = (sx * 1.85, sy * 1.85, deck_z)
            d = P._norm(P._v_sub(b, a))
            m.add(PP.rbox(0.46, 0.46, math.dist(a, b), "bz_wood_white", ch=0.08),
                  loc=tuple((a[i] + b[i]) / 2 for i in range(3)), rot=S.align_rot(d), label="leg")
    # X braces on the four sides
    for side in range(4):
        ang = 90.0 * side
        for flip in (-1, 1):
            m.add(P.box(0.16, 0.18, 6.6, "bz_wood"), loc=(2.15 * math.cos(math.radians(ang - 90)),
                                                         2.15 * math.sin(math.radians(ang - 90)), 3.4),
                  rot=(flip * 34.0, 0, ang), label="brace")
    m.add(PP.rbox(4.8, 4.8, 0.36, "bz_wood", ch=0.08), loc=(0, 0, deck_z + 0.18), label="deck")
    # railing (front has the ladder gap)
    rz = deck_z + 0.36
    for x, y in ((-2.25, -2.25), (2.25, -2.25), (2.25, 2.25), (-2.25, 2.25), (-0.65, -2.25), (0.65, -2.25)):
        m.add(P.box(0.18, 0.18, 1.3, "bz_wood_white"), loc=(x, y, rz + 0.65), label="rail_post")
    m.add(P.box(4.7, 0.2, 0.16, "bz_paint_coral"), loc=(0, 2.25, rz + 1.25), label="rail")
    for sx in (-1, 1):
        m.add(P.box(0.2, 4.7, 0.16, "bz_paint_coral"), loc=(sx * 2.25, 0, rz + 1.25), label="rail")
        m.add(P.box(1.6, 0.2, 0.16, "bz_paint_coral"), loc=(sx * 1.45, -2.25, rz + 1.25), label="rail")
    # hut: back + side walls, front frame with a big window, floor trim
    hz = rz
    m.add(P.box(3.6, 0.22, 2.9, "bz_paint_mint"), loc=(0, 2.0, hz + 1.45), label="hut_back")
    for sx in (-1, 1):
        m.add(P.box(0.22, 2.6, 2.9, "bz_paint_mint"), loc=(sx * 1.7, 0.8, hz + 1.45), label="hut_side")
        m.add(P.box(0.5, 0.24, 2.9, "bz_wood_white"), loc=(sx * 1.55, -0.45, hz + 1.45), label="hut_post")
    m.add(P.box(3.6, 0.24, 1.0, "bz_paint_mint"), loc=(0, -0.45, hz + 0.5), label="hut_sill")
    m.add(P.box(3.6, 0.24, 0.5, "bz_wood_white"), loc=(0, -0.45, hz + 2.65), label="hut_lintel")
    # striped octagonal roof + flag
    roof_z = hz + 2.9
    m.add(P.lathe([(3.0, 0.0), (3.05, 0.2), (0.0, 1.7)], 8, lambda b, k: "bz_paint_coral" if k % 2 else "bz_wood_white",
                  start=22.5, exact=True), loc=(0, 0.8, roof_z), label="roof")
    m.add(P.cylinder(0.07, 2.4, 6, "bz_wood_white"), loc=(0, 0.8, roof_z + 1.5), label="flagpole")
    m.add(P.prism([(0, 0), (1.3, 0), (1.3, -0.8), (0, -0.8)], [(-0.03, 1.0), (0.03, 1.0)],
                  lambda la, e: "bz_fab_coral"), loc=(0.07, 0.8, roof_z + 3.85), rot=(90, 0, 0), label="flag")
    m.add(P.prism([(0, -0.4), (1.3, -0.4), (1.3, -0.8), (0, -0.8)], [(-0.04, 1.0), (0.04, 1.0)], "bz_fab_butter"),
          loc=(0.07, 0.8, roof_z + 3.85), rot=(90, 0, 0), label="flag_band")
    # life ring on the hut side
    m.add(PP.torus(0.62, 0.17, 12, 6, "bz_plas_white"), loc=(1.84, 0.8, hz + 1.6), rot=(0, 90, 0), label="ring")
    m.add(P.lathe([(0.62 - 0.19, -0.19), (0.62 + 0.19, -0.19), (0.62 + 0.19, 0.19), (0.62 - 0.19, 0.19)], 12,
                  lambda b, k: "bz_plas_coral" if k % 3 == 0 else "bz_plas_white", closed=True, exact=True),
          loc=(1.86, 0.8, hz + 1.6), rot=(0, 90, 0), label="ring_bands")
    # ladder to the front gap
    top, foot = (0.0, -2.3, deck_z + 0.3), (0.0, -5.2, 0.0)
    d = P._norm(P._v_sub(top, foot))
    ln = math.dist(top, foot)
    for sx in (-1, 1):
        m.add(PP.rbox(0.2, 0.26, ln, "bz_wood_white", ch=0.06),
              loc=(sx * 0.6, (top[1] + foot[1]) / 2, (top[2] + foot[2]) / 2), rot=S.align_rot(d), label="ladder_rail")
    for i in range(1, 10):
        t = i / 10.0
        m.add(P.box(1.2, 0.3, 0.12, "bz_wood"), loc=(0, foot[1] + (top[1] - foot[1]) * t,
                                                     foot[2] + (top[2] - foot[2]) * t), label="rung")
    return m


def build_snack_cart():
    m = P.Mesh("beach_snack_cart")
    m.add(PP.rbox(4.2, 2.2, 1.9, "bz_paint_mint", ch=0.16), loc=(0, 0, 2.05), label="body")
    m.add(PP.rbox(4.36, 2.36, 0.3, "bz_paint_butter", ch=0.08), loc=(0, 0, 2.15), label="band")
    m.add(PP.rbox(4.5, 2.5, 0.22, "bz_wood_white", ch=0.07), loc=(0, 0, 3.11), label="counter")
    m.add(PP.rbox(3.0, 0.08, 1.0, "bz_paint_coral", ch=0.06), loc=(0, -1.12, 1.95), label="front_panel")
    for sx in (-1, 1):
        m.add(P.lathe([(0.95, -0.14), (0.95, 0.14), (0.3, 0.16), (0.0, 0.16)], 12, "bz_plas_white", exact=True),
              loc=(1.1, sx * 1.22, 0.95), rot=(sx * -90, 0, 0), label="wheel")
        m.add(P.cylinder(0.98, 0.22, 12, "bz_plas_coral"), loc=(1.1, sx * 1.12, 0.95), rot=(sx * -90, 0, 0),
              label="tyre")
    m.add(PP.rbox(0.3, 0.3, 1.1, "bz_wood_white", ch=0.06), loc=(-1.7, 0, 0.55), label="stand")
    m.add(P.sweep([(-2.1, -0.8, 2.6), (-2.9, -0.8, 2.85), (-2.9, 0.8, 2.85), (-2.1, 0.8, 2.6)],
                  [(-0.07, -0.07), (0.07, -0.07), (0.07, 0.07), (-0.07, 0.07)], "bz_metal", ref=(0, 0, 1)),
          label="handle")
    m.add(P.cylinder(0.09, 3.9, 8, "bz_metal"), loc=(0.6, 0.4, 3.2), label="parasol_pole")
    m.add(canopy(2.4, 6.4, 7.3, 12, lambda k: "bz_fab_coral" if k % 2 == 0 else "bz_fab_cream", valance=0.3),
          loc=(0.6, 0.4, 0.0), label="parasol")
    for k, (x, scoop) in enumerate(((-1.2, "bz_icecream"), (-0.6, "bz_fab_mint"), (0.0, "bz_fab_butter"))):
        m.add(P.lathe([(0.0, 0.0), (0.22, 0.6)], 6, "bz_cone", exact=True), loc=(x, -0.6, 3.22), label="cone")
        m.add(P.sphere(0.27, 8, 4, scoop), loc=(x, -0.6, 3.92), label="scoop")
    return m


def build_surf_rack():
    m = P.Mesh("beach_surf_rack")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.add(PP.rbox(0.26, 0.26, 3.4, "bz_wood", ch=0.06), loc=(sx * 2.6, sy * 0.75, 1.7), rot=(sy * -6, 0, 0),
                  label="post")
        m.add(PP.rbox(0.22, 1.9, 0.22, "bz_wood", ch=0.05), loc=(sx * 2.6, 0, 3.1), label="top_bar")
        m.add(PP.rbox(0.22, 1.9, 0.22, "bz_wood", ch=0.05), loc=(sx * 2.6, 0, 0.45), label="low_bar")
    for sy in (-1, 1):
        m.add(PP.rbox(5.5, 0.24, 0.24, "bz_wood", ch=0.05), loc=(0, sy * 0.62, 0.45), label="rail")
    m.add(PP.rbox(5.5, 0.24, 0.24, "bz_wood", ch=0.05), loc=(0, 0.6, 3.0), label="back_rail")
    outline = surfboard_outline(6.2, 1.55)
    for k, (x, body, stripe) in enumerate(((-1.6, "bz_plas_coral", "bz_plas_white"),
                                           (0.0, "bz_plas_mint", "bz_plas_white"),
                                           (1.6, "bz_plas_yellow", "bz_plas_blue"))):
        board = P.Mesh("_board")
        board.add(P.prism(outline, [(-0.12, 0.86), (-0.07, 0.99), (0.07, 0.99), (0.12, 0.86)], body))
        thin = [(xx * 0.14, yy * 0.93) for xx, yy in outline]
        board.add(P.prism(thin, [(0.115, 1.0), (0.14, 1.0)], stripe))
        board.add(P.prism(thin, [(-0.14, 1.0), (-0.115, 1.0)], stripe))
        m.add(board, loc=(x, 0.1, 3.55), rot=(80.0, 0.0, 0.0), label="board%d" % k)
    return m


def build_beach_ball():
    m = P.Mesh("beach_ball")
    gores = ["bz_plas_red", "bz_plas_white", "bz_plas_blue", "bz_plas_white", "bz_plas_yellow", "bz_plas_white"]

    def col(b, k):
        if b == 0 or b == 7:
            return "bz_plas_white"
        return gores[(k // 2) % 6]
    m.add(P.lathe(P.sphere_profile(0.85, 8), 12, col, exact=True), loc=(0, 0, 0.85), label="ball")
    return m


def build_bucket_spade():
    m = P.Mesh("beach_bucket_spade")
    prof = [(0.0, 0.0), (0.45, 0.0), (0.6, 1.0), (0.68, 1.04), (0.64, 1.12), (0.55, 1.06), (0.42, 0.14), (0.0, 0.14)]
    m.add(P.lathe(prof, 12, lambda b, k: "bz_plas_coral" if b != 3 else "bz_plas_yellow", exact=True), label="bucket")
    m.add(P.lathe([(0.4, 0.0), (0.0, 0.06)], 10, "bz_sand"), loc=(0, 0, 0.6), label="sand_fill")
    arc = [(0.62 * math.cos(math.radians(a)), 0.0, 1.0 + 0.55 * math.sin(math.radians(a))) for a in range(0, 181, 30)]
    m.add(S.rope(arc, 0.05, "bz_plas_yellow"), label="handle")
    sp = P.Mesh("_spade")
    sp.add(PP.rbox(0.14, 1.2, 0.1, "bz_plas_blue", ch=0.03), loc=(0, 0.6, 0))
    sp.add(PP.rbox(0.42, 0.12, 0.12, "bz_plas_blue", ch=0.03), loc=(0, 1.2, 0))
    sp.add(P.prism([(-0.3, 0.0), (0.3, 0.0), (0.26, -0.55), (0.0, -0.75), (-0.26, -0.55)],
                   [(-0.04, 1.0), (0.04, 1.0)], "bz_plas_blue"), loc=(0, 0.0, 0.0))
    m.add(sp, loc=(1.15, -0.2, 0.08), rot=(0, 0, 35), label="spade")
    return m


def build_rocks():
    m = P.Mesh("beach_rocks")
    for k, (x, y, r, sx, sy, sz, col) in enumerate(((0.0, 0.0, 1.5, 1.2, 1.0, 0.85, "bz_rock"),
                                                     (1.9, 0.6, 1.0, 1.1, 1.0, 0.8, "bz_rock_dark"),
                                                     (-1.6, 0.8, 0.9, 1.2, 1.0, 0.75, "bz_rock"),
                                                     (0.9, -1.4, 0.6, 1.1, 1.0, 0.8, "bz_rock_dark"))):
        m.add(lumpy_rock(r, sx, sy, sz, k + 3, col), loc=(x, y, r * sz * 0.55), label="rock")
    return m


def build_driftwood():
    m = P.Mesh("beach_driftwood")
    path = [(-3.6, 0.2, 0.5), (-1.8, -0.1, 0.62), (0.0, 0.15, 0.66), (1.8, 0.5, 0.55), (3.4, 0.3, 0.4)]
    m.add(tube(path, [0.42, 0.52, 0.5, 0.42, 0.3], 8, "bz_drift"), label="log")
    rng = random.Random(4)
    for (x, y, z), d in (((-1.2, 0.2, 0.9), (0.2, 0.5, 0.8)), ((1.5, 0.6, 0.85), (0.4, -0.3, 0.9)),
                         ((-3.2, 0.3, 0.6), (-0.9, -0.5, 0.3))):
        post = S.broken_post(0.2, 0.13, 1.1, 6, 0.25, "bz_drift", rng, top_color="bz_drift")
        m.add(S.place(post, rot=S.align_rot(P._norm(d))), loc=(x, y, z), label="stub")
    return m


def build_dune_grass():
    m = P.Mesh("beach_dune_grass")
    rng = random.Random(12)
    m.add(P.lathe([(0.65, 0.0), (0.45, 0.16), (0.0, 0.2)], 7, "bz_sand", exact=True), label="mound")
    for k in range(24):
        a = 2 * math.pi * k / 24 + rng.uniform(-0.2, 0.2)
        r0 = rng.uniform(0.05, 0.35)
        lean = rng.uniform(0.25, 0.75)
        d = (math.cos(a) * lean, math.sin(a) * lean, 1.0)
        m.add(blade((r0 * math.cos(a), r0 * math.sin(a), 0.1), d, rng.uniform(1.6, 2.6), rng.uniform(0.1, 0.16),
                    rng.uniform(0.15, 0.45), "bz_grass" if k % 3 else "bz_grass_dry"), label="blade")
    return m


def build_sea_oats():
    m = P.Mesh("beach_sea_oats")
    rng = random.Random(21)
    m.add(P.lathe([(0.55, 0.0), (0.35, 0.14), (0.0, 0.17)], 7, "bz_sand", exact=True), label="mound")
    for k in range(6):
        a = 2 * math.pi * k / 6 + rng.uniform(-0.3, 0.3)
        lean = rng.uniform(0.08, 0.25)
        h = rng.uniform(2.8, 3.6)
        base = (0.12 * math.cos(a), 0.12 * math.sin(a), 0.1)
        tip = (base[0] + math.cos(a) * lean * h, base[1] + math.sin(a) * lean * h, h)
        mid = ((base[0] + tip[0]) / 2, (base[1] + tip[1]) / 2, h * 0.55)
        m.add(S.rope([base, mid, tip], 0.035, "bz_grass_dry"), label="stem")
        for j in range(4):
            t = 0.78 + 0.07 * j
            p = tuple(base[i] + (tip[i] - base[i]) * t for i in range(3))
            sa = a + (1 if j % 2 else -1) * 0.9
            d = P._norm((math.cos(sa) * 0.7, math.sin(sa) * 0.7, -0.7))
            m.add(S.place(P.lathe([(0.0, 0.0), (0.075, 0.18), (0.0, 0.38)], 4, "bz_oat", exact=True),
                          rot=S.align_rot(d)), loc=p, label="seedhead")
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        m.add(blade((0.1 * math.cos(a), 0.1 * math.sin(a), 0.1), (math.cos(a) * 0.8, math.sin(a) * 0.8, 1.0),
                    rng.uniform(1.0, 1.5), 0.12, 0.5, "bz_grass"), label="leaf")
    return m


def build_ice_plant():
    m = P.Mesh("beach_ice_plant")
    rng = random.Random(33)
    m.add(P.lathe([(1.5, 0.0), (1.2, 0.18), (0.0, 0.24)], 8, "bz_succ", exact=True), loc=(0, 0, 0), scale=(1.1, 0.85, 1.0),
          label="mat")
    for k in range(16):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.2, 1.3)
        p = (r * math.cos(a) * 1.1, r * math.sin(a) * 0.85, 0.12)
        d = P._norm((math.cos(a) * 0.9, math.sin(a) * 0.9, rng.uniform(0.6, 1.2)))
        m.add(S.place(P.lathe([(0.07, 0.0), (0.06, 0.4), (0.0, 0.55)], 3, "bz_succ" if k % 4 else "bz_succ_red",
                              exact=True), rot=S.align_rot(d)), loc=p, label="leaf")
    for k, (x, y) in enumerate(((-0.6, -0.3), (0.5, 0.35), (0.2, -0.55), (-0.3, 0.5))):
        z = 0.42
        m.add(P.lathe([(0.0, -0.02), (0.36, 0.0), (0.0, 0.05)], 8, "bz_flower", exact=True), loc=(x, y, z),
              label="flower")
        m.add(P.lathe([(0.0, 0.0), (0.12, 0.04), (0.0, 0.1)], 5, "bz_flower_mid", exact=True), loc=(x, y, z + 0.02),
              label="flower_mid")
    return m


PROPS = [
    ("beach_umbrella_a", lambda: build_umbrella("beach_umbrella_a", "bz_fab_coral", "bz_fab_cream"), PROP_BUDGET),
    ("beach_umbrella_b", lambda: build_umbrella("beach_umbrella_b", "bz_fab_teal", "bz_fab_butter"), PROP_BUDGET),
    ("beach_towel_a", lambda: build_towel("beach_towel_a", "a"), PROP_BUDGET),
    ("beach_towel_b", lambda: build_towel("beach_towel_b", "b"), PROP_BUDGET),
    ("beach_lounger", build_lounger, PROP_BUDGET),
    ("beach_deck_chair", build_deck_chair, PROP_BUDGET),
    ("beach_sandcastle_a", build_sandcastle_a, PROP_BUDGET),
    ("beach_sandcastle_b", build_sandcastle_b, PROP_BUDGET),
    ("beach_lifeguard_tower", build_lifeguard_tower, PROP_BUDGET),
    ("beach_snack_cart", build_snack_cart, PROP_BUDGET),
    ("beach_surf_rack", build_surf_rack, PROP_BUDGET),
    ("beach_ball", build_beach_ball, PROP_BUDGET),
    ("beach_bucket_spade", build_bucket_spade, PROP_BUDGET),
    ("beach_rocks", build_rocks, PROP_BUDGET),
    ("beach_driftwood", build_driftwood, PROP_BUDGET),
    ("beach_dune_grass", build_dune_grass, PLANT_BUDGET),
    ("beach_sea_oats", build_sea_oats, PLANT_BUDGET),
    ("beach_ice_plant", build_ice_plant, PLANT_BUDGET),
]


def grounded(mesh):
    """Shift so the bottom is at z 0 and the footprint is centred on the origin."""
    lo, hi = mesh.bbox()
    cx, cy = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
    mesh.verts = [(x - cx, y - cy, z - lo[2]) for x, y, z in mesh.verts]
    return mesh


def build_props():
    return [(pid, grounded(fn()), budget) for pid, fn, budget in PROPS]


def validate(pid, mesh, budget):
    lo, hi = mesh.bbox()
    size = [round(hi[d] - lo[d], 3) for d in range(3)]
    issues = []
    if mesh.tris > budget:
        issues.append("over budget (%d > %d)" % (mesh.tris, budget))
    if abs(lo[2]) > 0.005:
        issues.append("base not at z 0")
    if pid == "beach_lifeguard_tower" and not 13.0 <= size[2] <= 15.0:
        issues.append("height %.2f outside 13-15" % size[2])
    return {"id": pid, "tris": mesh.tris, "budget": budget, "size": size, "ok": not issues, "issues": issues,
            "notes": []}


def print_rows(rows, title):
    print("")
    print("=" * 96)
    print(title)
    print("-" * 96)
    failed = []
    for r in rows:
        status = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
        print("%-24s %5d tris (budget %4d)  LOD1 %5s  size %6.2f %6.2f %6.2f  %s" % (
            r["id"], r["tris"], r["budget"], r.get("lod1_tris", "-"), r["size"][0], r["size"][1], r["size"][2], status))
        if not r["ok"]:
            failed.append(r["id"])
    print("-" * 96)
    print("kit total %d tris, %d props" % (sum(r["tris"] for r in rows), len(rows)))
    print("=" * 96, flush=True)
    return failed


def uv_overlap_check(objs, res=256):
    """Rasterise each object's UV triangles; count cells claimed by more than one object (should be ~0)."""
    owner = {}
    clash = 0
    for oi, o in enumerate(objs):
        me = o.data
        uv = me.uv_layers.active.data
        cells = set()
        for p in me.polygons:
            us = [uv[li].uv for li in p.loop_indices]
            ctr = (sum(u[0] for u in us) / len(us), sum(u[1] for u in us) / len(us))
            cells.add((int(ctr[0] * res), int(ctr[1] * res)))
        for c in cells:
            if c in owner and owner[c] != oi:
                clash += 1
            owner[c] = oi
    return clash


def run_blender(args):
    import bpy as _bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    root = os.path.join(out, "beach_props")
    tex = os.path.join(root, "textures")
    os.makedirs(tex, exist_ok=True)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    t0 = time.time()
    coll = _bpy.data.collections.new(KIT_ID)
    scene.collection.children.link(coll)
    rows, objs = [], []
    x = 0.0
    for pid, mesh, budget in build_props():
        row = validate(pid, mesh, budget)
        o, raw = S.prep_object(mesh, coll, budget, sharp=40.0)
        w = o.dimensions.x
        o.location = (x + w / 2.0, 0.0, 0.0)
        x += w + 2.0
        row["notes"].append("raw %d" % raw)
        rows.append(row)
        objs.append(o)
    paths, _imgs = S.bake_set(objs, KIT_ID, args.map_size, tex, args.bake_samples, ao=0.3, thick=0.2, bevel=0.03)
    S.finish_set(objs, KIT_ID, paths)
    clash = uv_overlap_check(objs)
    print("[uv] cross-object overlap cells: %d" % clash, flush=True)
    lods = []
    for o, row in zip(objs, rows):
        lod = S.make_lod_raw(o, LOD1_RATIO)
        lods.append(lod)
        row["tris"] = pbr_bake.tri_count(o)
        row["lod1_tris"] = pbr_bake.tri_count(lod)
        row["size"] = [round(v, 3) for v in o.dimensions]
        row["kit_location"] = [round(v, 3) for v in o.location]
    failed = print_rows(rows, "Beach props kit, PBR (Blender %s)" % _bpy.app.version_string)

    blend_path = os.path.join(root, "beach_props.blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    written = []
    if not args.no_export:
        written.append(S.export_objs(objs, os.path.join(root, KIT_ID + ".fbx")))
        written.append(S.export_objs(lods, os.path.join(root, KIT_ID + "_LOD1.fbx")))
    preview = None
    if not args.no_previews:
        preview = render_preview(objs, os.path.join(out, "previews", "beach_props.png"))
    rel = lambda p: os.path.relpath(p, out).replace("\\", "/")  # noqa: E731
    report = {"blender": _bpy.app.version_string, "style": "stylized PBR beach kit, one shared 1024 texture set",
              "texture_set": [rel(p) for p in paths.values()], "uv_overlap_cells": clash,
              "studio": {"pivot": "bottom centre of each prop (Blender z 0); MeshPart pivot is bbox centre, so set "
                                  "PivotOffset = CFrame.new(0, -Size.Y/2, 0)",
                         "front": "Blender -Y", "no_trees": "owner: no palms/trees on beaches; none in this kit",
                         "collision": "umbrella/towels/plants/ball: CanCollide false; others Box or Hull"},
              "blend": rel(blend_path), "preview": rel(preview) if preview else None,
              "fbx_written": [rel(p) for p in written], "assets": rows, "seconds": round(time.time() - t0, 1)}
    with open(os.path.join(root, "beach_props_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    return failed


def render_preview(objs, path):
    import bpy as _bpy
    scene = S.render_setup((1800, 1050), 64)
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o not in objs
    by = {o.name: o for o in objs}
    layout = {
        "beach_lifeguard_tower": (2.0, 16.0, 200), "beach_umbrella_a": (-12.0, 2.0, 10),
        "beach_towel_a": (-13.5, -1.0, 80), "beach_umbrella_b": (-4.0, 6.0, 0), "beach_towel_b": (-6.0, 4.0, 95),
        "beach_lounger": (-21.0, 4.0, 60), "beach_deck_chair": (-17.0, -6.0, 30),
        "beach_sandcastle_a": (-6.0, -8.0, 15), "beach_sandcastle_b": (5.0, -6.0, -10),
        "beach_snack_cart": (14.0, 6.0, 200), "beach_surf_rack": (20.0, 14.0, 190),
        "beach_beach_ball": (0, 0, 0), "beach_ball": (-9.0, -3.5, 0), "beach_bucket_spade": (-2.0, -11.0, 20),
        "beach_rocks": (24.0, -2.0, 0), "beach_driftwood": (14.0, -9.0, 25),
        "beach_dune_grass": (-24.0, 12.0, 0), "beach_sea_oats": (-20.0, 14.0, 0), "beach_ice_plant": (-26.0, 8.0, 0),
    }
    saved = [(o, o.location.copy(), o.rotation_euler.copy()) for o in objs]
    for name, (x, y, yaw) in layout.items():
        o = by.get(name)
        if o is None:
            continue
        o.location = (x, y, 0.0)
        o.rotation_euler = (0.0, 0.0, math.radians(yaw))
    stage = S.beach_stage(scene, 600.0, sea_y=26.0)
    S.scale_marker(stage, (-9.5, -9.0))
    S.add_camera(stage, (-30.0, -52.0, 26.0), (-1.0, 3.0, 2.5), lens=30.0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    _bpy.ops.render.render(write_still=True)
    for o, loc, rot in saved:
        o.location, o.rotation_euler = loc, rot
    print("saved preview: %s" % path, flush=True)
    return path


def run_dry(args):
    rows = [validate(pid, mesh, budget) for pid, mesh, budget in build_props()]
    return print_rows(rows, "Beach props kit (dry run, raw tris)")


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the beach props kit.")
    p.add_argument("--out")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--bake-samples", type=int, default=32)
    p.add_argument("--map-size", type=int, default=1024)
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else (sys.argv[1:] if not IN_BLENDER else [])
    args = _parse(argv)
    if args.dry_run or not IN_BLENDER:
        failed = run_dry(args)
    else:
        if not args.out:
            print("error: --out <dir> is required")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
