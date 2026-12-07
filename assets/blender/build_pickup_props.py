"""Critter Snack Heist: PICKUP PROPS (ingredients, snack crates, crumb pouch, key).

Replaces the plain coloured cubes PickupService.buildGeneric spawns when ReplicatedStorage.Assets has no model.
Same pipeline and look as the snack FBXs (build_prop_kit.py, realistic-PBR mode): pure-Python mesh soup with
palette zones -> procedural layered materials (palette.ensure_pbr_material) -> light bevel -> Smart UV ->
Cycles bake of Color / Normal / Roughness / Metalness (pbr_bake.bake_maps) -> one <id>_PBR image material ->
LOD1 (~50%) -> FBX per asset (export_fbx._export, Roblox settings).

    blender --background --factory-startup --python build_pickup_props.py -- --out <dir>
    python build_pickup_props.py --dry-run          (pure-Python raw tri counts / sizes; writes nothing)

Flags (after --): --only id,id  --no-previews  --no-export  --no-fail  --bake-samples N (default 24)

Outputs (<out> = assets/blender/out):
    <out>/pickup_props.blend                 one collection per asset: <id> (LOD0) + <id>_LOD1
    <out>/pickup_props_report.json           tris, LOD1 tris, size, map paths, checks
    <out>/fbx/<id>/<id>.fbx, <id>_LOD1.fbx, <id>_{Color,Normal,Roughness,Metalness}.png
    <out>/previews/pickup_props.png          all props in a row (Eevee)

Conventions: 1 Blender unit = 1 stud, Z up, origin bottom centre (z = 0), identity transforms, front = Blender -Y,
outward normals, triangulated, one material per asset. Original designs only, no text on meshes.

Asset ids = the names PickupService looks up (ReplicatedStorage.Assets.<Folder>.<name>):
    Ingredients/ing_*   Crates/crate_t1..t3, Crates/heist_cargo_crate   Pickups/CrumbPouch
    Keys/key  (ONE neutral light mesh; Studio clones it per colour as key_green / key_purple / key_gold ... and
               tints it with SurfaceAppearance.Color, so the Color map is a near-white enamel)
New palette zones (burlap, wicker, honey, butter ...) are registered at runtime below; palette.py is untouched.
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
import build_prop_kit as P  # noqa: E402  (Mesh + primitives; importing does not run its main)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

P.REALISTIC = True     # no cartoon faces on food (owner rule: realistic food, cute critters)
P.SEG_MULT = 1.0       # segment counts below are chosen for the 300-800 tri budget

TRI_BUDGET = 800
BUDGET_FILL = 0.95     # decimate only if the bevelled mesh is above 95% of the budget


# =============================================================== extra palette zones (runtime only)
# name: (base hex, variation hex, roughness, metallic, pattern, pattern scale, bump)  -- see palette.PBR
EXTRA_PBR = {
    "burlap":        ("#CDAE7C", "#9C7C4E", 0.90, 0.0, "wave", 30, 0.45),
    "flour":         ("#F7F3EA", "#E3DACA", 0.92, 0.0, "voronoi", 50, 0.25),
    "twine":         ("#B88E58", "#7E5E36", 0.85, 0.0, "wave", 40, 0.50),
    "wheat":         ("#E8BE5A", "#B8862E", 0.60, 0.0, "noise", 30, 0.20),
    "wicker":        ("#C89A5C", "#8A5E30", 0.70, 0.0, "wave", 14, 0.50),
    "wicker_dark":   ("#9A6A38", "#64421E", 0.70, 0.0, "wave", 14, 0.50),
    "blueberry":     ("#3A4A9A", "#232E6A", 0.40, 0.0, "noise", 12, 0.05),
    "raspberry":     ("#D2305A", "#9A1A3E", 0.35, 0.0, "voronoi", 30, 0.40),
    "leaf_green":    ("#5DAE3E", "#3C8028", 0.45, 0.0, "noise", 15, 0.15),
    "butter":        ("#F6DA78", "#E6C45A", 0.30, 0.0, "noise", 10, 0.06),
    "wax_paper":     ("#F3EEDF", "#DCD3BE", 0.55, 0.0, "wave", 20, 0.12),
    "tin_cocoa":     ("#8C3A2A", "#6A2418", 0.30, 0.0, "noise", 10, 0.04),
    "label_cream":   ("#F2E6C8", "#DCCBA4", 0.60, 0.0, "noise", 20, 0.06),
    "cocoa_powder":  ("#6A4030", "#4A2A1C", 0.95, 0.0, "voronoi", 60, 0.35),
    "pot_glaze":     ("#F1E6CC", "#DCCCA8", 0.16, 0.0, "noise", 8, 0.03),
    "band_blue":     ("#4F86C6", "#3A6AA6", 0.38, 0.0, "noise", 10, 0.04),
    "honey":         ("#E8960E", "#B86A06", 0.07, 0.0, "smooth", 6, 0.02),
    "vanilla_cream": ("#F8EBC4", "#EAD39A", 0.22, 0.0, "noise", 10, 0.05),
    "vanilla_bean":  ("#3E2616", "#24140A", 0.50, 0.0, "wave", 30, 0.40),
    "orchid":        ("#FBF5E6", "#EBDFC0", 0.40, 0.0, "noise", 12, 0.05),
    "canvas_tan":    ("#D9B47C", "#B08A54", 0.85, 0.0, "noise", 40, 0.35),
    "patch_cream":   ("#F0E2C0", "#D8C8A0", 0.75, 0.0, "noise", 30, 0.20),
    "stencil_cream": ("#EFE4CC", "#D2C4A6", 0.70, 0.0, "noise", 20, 0.10),
    "key_light":     ("#EEEBE4", "#D4CEC2", 0.30, 0.0, "noise", 12, 0.03),
    "crate_pine":    ("#D4A766", "#A47640", 0.65, 0.0, "wave", 4, 0.20),
    "crate_walnut":  ("#5A3A22", "#3A2414", 0.55, 0.0, "wave", 4, 0.20),
}
EXTRA_FEATURES = {
    "burlap":        [("streaks", 22, "#E2C796", 1, 0.05, 0.5), ("pores", 70, "#6E5434", -1, 0.05, 0.35)],
    "flour":         [("specks", 120, "#FFFFFF", 1, 0.0, 0.5)],
    "twine":         [("streaks", 30, "#D8B07A", 1, 0.05, 0.5)],
    "wheat":         [("streaks", 20, "#F6D88A", 1, -0.05, 0.4)],
    "wicker":        [("streaks", 12, "#E2BA7E", 1, 0.05, 0.5), ("pores", 30, "#5A3A1A", -1, 0.1, 0.3)],
    "wicker_dark":   [("streaks", 12, "#B88A54", 1, 0.05, 0.5)],
    "blueberry":     [("smudge", 4, "#8A9AD0", 0, 0.25, 0.45)],                       # dusty bloom
    "raspberry":     [("specks", 50, "#F07A9A", 1, -0.1, 0.4)],
    "leaf_green":    [("streaks", 10, "#9AD070", 1, -0.1, 0.5)],
    "butter":        [("smudge", 5, "#FFEB9A", 0, -0.12, 0.5), ("pores", 60, "#D8B048", -1, 0.05, 0.2)],
    "wax_paper":     [("streaks", 16, "#FFFFFF", 1, -0.1, 0.4), ("smudge", 4, "#E8D8A8", 0, -0.1, 0.3)],
    "tin_cocoa":     [("smudge", 4, "#A84A36", 0, -0.1, 0.5), ("specks", 40, "#4A1A10", -1, 0.2, 0.15)],
    "label_cream":   [("streaks", 18, "#FFF6E0", 1, 0.05, 0.3)],
    "cocoa_powder":  [("specks", 90, "#8A5A44", 1, 0.0, 0.5)],
    "pot_glaze":     [("specks", 45, "#B8A27A", -1, 0.15, 0.35), ("smudge", 4, "#FFFFFF", 0, -0.08, 0.4)],
    "band_blue":     [("smudge", 4, "#6A9CD8", 0, -0.08, 0.4)],
    "honey":         [("smudge", 3, "#FFB830", 0, 0.05, 0.6)],
    "vanilla_cream": [("specks", 90, "#FFF6C0", 1, -0.15, 0.55), ("specks", 40, "#3A2414", -1, 0.1, 0.25)],
    "vanilla_bean":  [("streaks", 18, "#5A3A22", 1, -0.1, 0.5)],
    "orchid":        [("streaks", 8, "#F6E6A8", 1, 0.0, 0.3)],
    "canvas_tan":    [("streaks", 26, "#E8CA98", 1, 0.05, 0.45), ("pores", 80, "#7A5A34", -1, 0.05, 0.3)],
    "patch_cream":   [("streaks", 30, "#FFF6E0", 1, 0.05, 0.4)],
    "stencil_cream": [("smudge", 5, "#C8B890", 0, 0.1, 0.4)],
    "key_light":     [("streaks", 30, "#FFFFFF", 1, 0.1, 0.4), ("specks", 40, "#BDB6A8", -1, 0.15, 0.2)],
    "crate_pine":    [("spots", 1.4, "#7A4A22", -1, 0.05, 0.6), ("streaks", 3, "#E8C090", 1, 0.15, 0.4)],
    "crate_walnut":  [("spots", 1.4, "#24140A", -1, 0.05, 0.6), ("streaks", 3, "#7A5236", 1, 0.15, 0.4)],
}
EXTRA_SSS = {
    "butter": ("#FFE890", 0.45), "honey": ("#FFB020", 0.7), "blueberry": ("#6A5AC0", 0.2),
    "raspberry": ("#FF5080", 0.5), "leaf_green": ("#B0F060", 0.5), "vanilla_cream": ("#FFF4D0", 0.45),
    "orchid": ("#FFF8E8", 0.5),
}


def register_zones():
    for name, rec in EXTRA_PBR.items():
        if name not in palette.INDEX:
            palette.COLORS.append((name, rec[0]))
            palette.INDEX[name] = len(palette.COLORS) - 1
        palette.PBR[name] = rec
    palette.FEATURES.update(EXTRA_FEATURES)
    palette.SSS.update(EXTRA_SSS)


register_zones()


# =============================================================== extra primitives

def torus(R, r, n, m, color):
    """Ring around +Z centred on the origin (major radius R, tube r). Tris = 2*n*m."""
    prof = [(R + r * math.cos(math.radians(-90 + 360.0 * i / m)), r * math.sin(math.radians(-90 + 360.0 * i / m)))
            for i in range(m)]
    return P.lathe(prof, n, color, closed=True, exact=True)


def loft(levels, color):
    """levels = [(z, [(x, y) ... CCW]) ...] ascending, same point count. Capped. Tris = 2*k*(L-1) + 2*(k-2)."""
    k = len(levels[0][1])
    verts, rings = [], []
    for z, poly in levels:
        ring = []
        for x, y in poly:
            ring.append(len(verts))
            verts.append((x, y, z))
        rings.append(ring)
    faces = []
    for li in range(len(levels) - 1):
        lo, hi = rings[li], rings[li + 1]
        for i in range(k):
            i1 = (i + 1) % k
            faces.append((lo[i], lo[i1], hi[i1], hi[i]))
    faces.append(tuple(reversed(rings[0])))
    faces.append(tuple(rings[-1]))
    return verts, faces, [color] * len(faces)


def _octagon(ax, ay, c):
    return [(-ax + c, -ay), (ax - c, -ay), (ax, -ay + c), (ax, ay - c),
            (ax - c, ay), (-ax + c, ay), (-ax, ay - c), (-ax, -ay + c)]


def rbox(sx, sy, sz, color, ch=0.05):
    """Chamfered box centred on the origin. Tris = 60."""
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    ch = min(ch, hx * 0.45, hy * 0.45, hz * 0.45)
    levels = [(-hz, _octagon(hx - ch, hy - ch, ch * 0.5)), (-hz + ch, _octagon(hx, hy, ch)),
              (hz - ch, _octagon(hx, hy, ch)), (hz, _octagon(hx - ch, hy - ch, ch * 0.5))]
    return loft(levels, color)


def circle(r, k, ry=None):
    ry = r if ry is None else ry
    return [(r * math.cos(2 * math.pi * i / k), ry * math.sin(2 * math.pi * i / k)) for i in range(k)]


def puffy_star(size, thick, color, inner=0.5):
    """Plump 5-point star in XY, thickness along Z with rounded sides. Tris = 136."""
    pts = []
    for i in range(10):
        r = size if i % 2 == 0 else size * inner
        a = math.radians(90.0 + 36.0 * i)
        pts.append((r * math.cos(a), r * math.sin(a)))
    t = thick / 2.0
    levels = [(-t, 0.80), (-t * 0.7, 0.93), (-t * 0.3, 0.99), (t * 0.3, 0.99), (t * 0.7, 0.93), (t, 0.80)]
    return P.prism(pts, levels, color)


def square_ring(half_a, half_b, width, thick, color):
    """Rectangular strap ring around +Z: half sizes half_a (X) x half_b (Y), `width` along Z. Tris = 32."""
    s2 = math.sqrt(2.0)
    prof = [(s2 * (1.0 - thick), -width / 2.0), (s2, -width / 2.0), (s2, width / 2.0), (s2 * (1.0 - thick), width / 2.0)]
    v, f, c = P.lathe(prof, 4, color, start=45.0, closed=True, exact=True)
    return [(x * half_a, y * half_b, z) for x, y, z in v], f, c


# =============================================================== ingredients

def build_ing_flour():
    """Flour Sack: plump burlap sack, twine-tied neck, flour heaped in the open top, wheat sprig, a little spill."""
    m = P.Mesh("ing_flour")
    sy = 0.78
    body = [(0.0, 0.0), (0.30, 0.0), (0.42, 0.05), (0.48, 0.22), (0.48, 0.45), (0.42, 0.66), (0.28, 0.80),
            (0.13, 0.88), (0.0, 0.88)]
    m.add(P.lathe(body, 12, "burlap", exact=True), scale=(1.0, sy, 1.0), label="sack")
    flare = [(0.11, 0.85), (0.16, 0.95), (0.24, 1.03), (0.28, 1.08), (0.23, 1.09), (0.15, 1.03), (0.0, 1.01)]
    m.add(P.lathe(flare, 12, "burlap", exact=True), scale=(1.0, sy, 1.0), label="flare")
    m.add(torus(0.135, 0.032, 10, 4, "twine"), loc=(0, 0, 0.89), scale=(1.0, sy, 1.0), label="tie")
    m.add(P.sphere(0.18, 8, 3, "flour"), loc=(0, 0, 1.03), scale=(1.0, sy, 0.5), label="flour_top")
    m.add(P.sphere(0.16, 8, 3, "flour"), loc=(0.26, -0.36, 0.0), scale=(1.3, 1.0, 0.35), label="spill")
    # wheat sprig emblem on the front
    yf = -0.355
    m.add(P.box(0.025, 0.03, 0.30, "wheat"), loc=(0.0, yf, 0.40), label="stem")
    for i, (x, z, rot) in enumerate(((-0.035, 0.50, 28), (0.035, 0.55, -28), (-0.035, 0.60, 28),
                                     (0.035, 0.65, -28), (0.0, 0.70, 0))):
        m.add(P.sphere(0.03, 5, 3, "wheat"), loc=(x, yf - 0.01, z), rot=(0, rot, 0), scale=(0.8, 0.6, 1.6),
              label="grain%d" % i)
    return m


def build_ing_berry():
    """Berry Basket: woven basket heaped with strawberries, blueberries and raspberries, arched handle."""
    m = P.Mesh("ing_berry")
    rng = random.Random(7)
    basket = [(0.0, 0.0), (0.30, 0.0), (0.36, 0.03), (0.46, 0.34), (0.0, 0.34)]
    m.add(P.lathe(basket, 12, "wicker", exact=True), label="basket")
    m.add(torus(0.46, 0.04, 12, 4, "wicker_dark"), loc=(0, 0, 0.34), label="rim")
    path = [(0.46 * math.cos(math.radians(a)), 0.0, 0.34 + 0.52 * math.sin(math.radians(a)))
            for a in P._linspace(180, 0, 7)]
    m.add(P.sweep(path, circle(0.035, 5), "wicker_dark", ref=(0.0, 1.0, 0.0)), label="handle")
    mz, mr, mh = 0.34, 0.43, 0.17
    m.add(P.sphere(mr, 10, 4, "blueberry"), loc=(0, 0, mz), scale=(1.0, 1.0, mh / mr), label="mound")

    def surf(x, y):
        d = min(math.hypot(x, y) / mr, 0.98)
        return mz + mh * math.sqrt(1.0 - d * d)

    for i, (x, y) in enumerate(((-0.18, -0.12), (0.12, -0.2), (0.02, 0.12))):          # strawberries
        straw = P.Mesh("straw")
        straw.add(P.lathe([(0.0, 0.0), (0.05, 0.03), (0.075, 0.08), (0.065, 0.12), (0.0, 0.135)], 6,
                          "strawberry", exact=True))
        straw.add(P.cone(0.065, 0.025, 5, "leaf_green"), loc=(0, 0, 0.125))
        m.add(straw, loc=(x, y, surf(x, y) - 0.03), rot=(rng.uniform(-150, -110), 0, rng.uniform(0, 360)),
              label="strawberry%d" % i)
    for i, (x, y) in enumerate(((-0.02, -0.28), (0.28, -0.02), (-0.30, 0.08), (0.22, 0.2), (-0.12, 0.28),
                                (0.04, -0.06))):                                           # blueberries
        m.add(P.sphere(0.055, 6, 3, "blueberry"), loc=(x, y, surf(x, y) + 0.02), label="blueberry%d" % i)
    for i, (x, y) in enumerate(((-0.27, -0.2), (0.3, -0.22))):                             # raspberries
        m.add(P.sphere(0.06, 6, 3, "raspberry"), loc=(x, y, surf(x, y) + 0.02), scale=(1, 1, 1.15),
              label="raspberry%d" % i)
    for i, (x, y, yaw) in enumerate(((-0.06, -0.3, 20), (0.16, 0.06, -40))):              # leaves
        m.add(P.sphere(0.09, 6, 3, "leaf_green"), loc=(x, y, surf(x, y) + 0.01), rot=(0, 0, yaw),
              scale=(1.0, 0.45, 0.18), label="leaf%d" % i)
    return m


def build_ing_butter():
    """Butter Block: soft-cornered butter block on opened wax paper, a fresh pat and a butter curl on top."""
    m = P.Mesh("ing_butter")
    m.add(P.box(1.0, 0.62, 0.02, "wax_paper"), loc=(0, 0, 0.01), label="paper")
    c35, s35 = math.cos(math.radians(35)), math.sin(math.radians(35))
    for side in (-1, 1):
        m.add(P.box(1.0, 0.18, 0.015, "wax_paper"), loc=(0, side * (0.31 + 0.09 * c35), 0.02 + 0.09 * s35),
              rot=(side * 35, 0, 0), label="flap_long")
        m.add(P.box(0.16, 0.62, 0.015, "wax_paper"), loc=(side * (0.5 + 0.08 * c35), 0, 0.02 + 0.08 * s35),
              rot=(0, -side * 35, 0), label="flap_end")
    m.add(rbox(0.78, 0.44, 0.34, "butter", ch=0.06), loc=(0, 0.02, 0.02 + 0.17), label="block")
    m.add(rbox(0.26, 0.07, 0.22, "butter", ch=0.025), loc=(0.26, -0.27, 0.02 + 0.105), rot=(-14, 0, 8),
          label="pat")
    path = []
    for i, a in enumerate(P._linspace(200, 520, 9)):
        r = 0.075 - 0.03 * i / 8.0
        path.append((-0.08 + r * math.cos(math.radians(a)), 0.02, 0.36 + 0.07 + r * math.sin(math.radians(a))))
    m.add(P.sweep(path, circle(0.012, 6, 0.08), "butter", ref=(0.0, 1.0, 0.0)), label="curl")
    return m


def build_ing_cocoa():
    """Cocoa Tin: lacquered tin with rolled rims, cream label with cocoa beans, lid hinged open over cocoa powder."""
    m = P.Mesh("ing_cocoa")
    m.add(P.lathe([(0.0, 0.0), (0.30, 0.0), (0.30, 0.68), (0.0, 0.68)], 14, "tin_cocoa", exact=True), label="body")
    m.add(torus(0.305, 0.025, 12, 4, "steel"), loc=(0, 0, 0.03), label="rim_low")
    m.add(torus(0.305, 0.025, 12, 4, "steel"), loc=(0, 0, 0.665), label="rim_top")
    m.add(P.lathe([(0.30, 0.20), (0.322, 0.21), (0.322, 0.49), (0.30, 0.50)], 14, "label_cream", exact=True),
          label="label")
    yf = -0.318
    for i, (x, z, rot) in enumerate(((-0.06, 0.35, 30), (0.06, 0.35, -30))):
        m.add(P.sphere(0.05, 6, 3, "choc"), loc=(x, yf, z), rot=(0, rot, 0), scale=(0.75, 0.45, 1.2),
              label="bean%d" % i)
    m.add(P.lathe([(0.29, 0.66), (0.2, 0.72), (0.1, 0.755), (0.0, 0.765)], 12, "cocoa_powder", exact=True),
          label="powder")
    ang = 35.0
    lid_r = 0.335
    cy = 0.32 - lid_r * math.cos(math.radians(ang))
    cz = 0.68 + lid_r * math.sin(math.radians(ang))
    m.add(P.disc(lid_r, 0.05, 14, "tin_cocoa"), loc=(0, cy, cz), rot=(-ang, 0, 0), label="lid")
    for i, (x, y) in enumerate(((0.36, -0.2), (0.24, -0.36))):
        m.add(P.sphere(0.05, 6, 3, "choc"), loc=(x, y, 0.025), rot=(0, 0, 40 * i), scale=(0.75, 1.2, 0.5),
              label="loose_bean%d" % i)
    return m


def build_ing_honey():
    """Honey Pot: speckled cream stoneware pot with a blue band, honey brimming and dripping, honey dipper."""
    m = P.Mesh("ing_honey")
    pot = [(0.0, 0.0), (0.26, 0.0), (0.34, 0.06), (0.46, 0.30), (0.44, 0.52), (0.32, 0.66), (0.27, 0.70),
           (0.30, 0.76), (0.30, 0.80), (0.25, 0.80), (0.0, 0.76)]
    m.add(P.lathe(pot, 12, "pot_glaze", exact=True), label="pot")
    m.add(P.lathe([(0.445, 0.25), (0.47, 0.27), (0.47, 0.39), (0.455, 0.41)], 12, "band_blue", exact=True),
          label="band")
    m.add(P.lathe([(0.265, 0.775), (0.0, 0.79)], 12, "honey", exact=True), label="honey_top")
    m.add(torus(0.29, 0.035, 12, 4, "honey"), loc=(0, 0, 0.80), label="honey_rim")
    for i, (a, z, ln) in enumerate(((-100, 0.66, 0.16), (-55, 0.70, 0.11), (205, 0.68, 0.14))):
        r = 0.335
        m.add(P.sphere(0.04, 6, 3, "honey"), loc=(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z),
              scale=(1.0, 1.0, ln / 0.04 * 0.5), label="drip%d" % i)
    dip = P.Mesh("dipper")
    dip.add(P.cylinder(0.025, 0.62, 6, "wood"))
    head = [(0.0, 0.0), (0.05, 0.0), (0.075, 0.03), (0.05, 0.05), (0.075, 0.07), (0.05, 0.09), (0.07, 0.11),
            (0.03, 0.14), (0.0, 0.14)]
    dip.add(P.lathe(head, 6, "honey", exact=True), loc=(0, 0, 0.6))
    m.add(dip, loc=(0.02, 0.04, 0.42), rot=(0, 24, 0), label="dipper")
    return m


def build_ing_vanilla():
    """Vanilla Star (Epic): plump sparkly vanilla-cream star, vanilla orchid on the front, two vanilla pods
    fanned behind, three little gold sparkle stars (rarity glow/beam comes from in-game VFX)."""
    m = P.Mesh("ing_vanilla")
    size, thick = 0.60, 0.26
    cz = size * math.sin(math.radians(54)) * 0.99     # lower points rest on z = 0 (widest level scale 0.99)
    m.add(puffy_star(size, thick, "vanilla_cream"), loc=(0, 0, cz), rot=(90, 0, 0), label="star")
    yb = thick / 2.0 + 0.02
    for side in (-1, 1):
        path = []
        for t in P._linspace(0.0, 1.0, 6):
            x = side * (-0.66 + 1.32 * t)
            z = 0.12 + 0.86 * t + 0.10 * math.sin(math.pi * t)
            path.append((x, yb, z))
        m.add(P.sweep(path, circle(0.035, 5, 0.022), "vanilla_bean", ref=(0.0, 1.0, 0.0)), label="pod")
    yf = -thick / 2.0 * 0.80 - 0.01
    for k in range(5):
        a = math.radians(72.0 * k)
        m.add(P.sphere(0.06, 6, 3, "orchid"), loc=(0.075 * math.sin(a), yf, cz + 0.075 * math.cos(a)),
              rot=(0, 72.0 * k, 0), scale=(0.75, 0.35, 1.35), label="petal%d" % k)
    m.add(P.sphere(0.035, 6, 3, "sprinkle_yellow"), loc=(0, yf - 0.02, cz), label="orchid_heart")
    for i, (x, z, s) in enumerate(((-0.55, 0.98, 0.085), (0.58, 0.84, 0.075), (0.16, 1.18, 0.065))):
        m.add(P.star(s, 0.035, "gold"), loc=(x, -0.02, z), rot=(90, 0, 15 * i), label="sparkle%d" % i)
    return m


# =============================================================== crumb pouch + key

def build_crumb_pouch():
    """CrumbPouch: small canvas drawstring pouch with a stitched paw patch, crumbs peeking out and spilled."""
    m = P.Mesh("CrumbPouch")
    body = [(0.0, 0.0), (0.22, 0.0), (0.36, 0.10), (0.42, 0.30), (0.38, 0.50), (0.24, 0.64), (0.15, 0.70),
            (0.0, 0.70)]
    m.add(P.lathe(body, 12, "canvas_tan", exact=True), label="body")
    ruffle = [(0.14, 0.67), (0.21, 0.77), (0.30, 0.85), (0.27, 0.88), (0.17, 0.81), (0.0, 0.79)]
    m.add(P.lathe(ruffle, 12, "canvas_tan", exact=True), label="ruffle")
    m.add(torus(0.155, 0.03, 10, 4, "twine"), loc=(0, 0, 0.69), label="drawstring")
    for side in (-1, 1):
        path = [(side * 0.06, -0.15, 0.69), (side * 0.10, -0.2, 0.62), (side * 0.13, -0.25, 0.52),
                (side * 0.15, -0.28, 0.44)]
        m.add(P.sweep(path, circle(0.018, 4), "twine", ref=(1.0, 0.0, 0.0)), label="string")
        m.add(P.sphere(0.035, 6, 3, "wood"), loc=(side * 0.15, -0.285, 0.42), label="bead")
    P.paw(m, (0.0, -0.395, 0.32), "patch_cream", size=0.55)
    rng = random.Random(3)
    for i, (x, y, z) in enumerate(((-0.08, 0.02, 0.84), (0.07, -0.05, 0.85), (0.02, 0.09, 0.83),
                                   (0.36, -0.30, 0.03), (-0.33, -0.28, 0.03))):
        m.add(P.sphere(0.06, 5, 3, "crumb"), loc=(x, y, z), rot=(rng.uniform(0, 40), 0, rng.uniform(0, 360)),
              scale=(1.0, 0.8, 0.7), label="crumb%d" % i)
    return m


def build_key():
    """Key: cute standing key with a paw-bean bow, collar, two teeth. Neutral near-white enamel for tinting."""
    m = P.Mesh("key")
    z0 = 0.0
    m.add(P.lathe([(0.0, z0), (0.03, z0 + 0.005), (0.045, z0 + 0.03), (0.045, 0.50)], 8, "key_light", exact=True),
          label="shaft")
    m.add(P.box(0.13, 0.06, 0.07, "key_light"), loc=(0.10, 0, 0.09), label="tooth_a")
    m.add(P.box(0.09, 0.06, 0.06, "key_light"), loc=(0.08, 0, 0.20), label="tooth_b")
    m.add(torus(0.06, 0.025, 8, 4, "key_light"), loc=(0, 0, 0.49), label="collar")
    bow_z, bow_R, bow_r = 0.635, 0.13, 0.045
    m.add(torus(bow_R, bow_r, 12, 6, "key_light"), loc=(0, 0, bow_z), rot=(90, 0, 0), label="bow")
    for i, a in enumerate((50, 90, 130)):
        ar = math.radians(a)
        m.add(P.sphere(0.042, 6, 3, "key_light"),
              loc=((bow_R + bow_r * 0.9) * math.cos(ar), 0.0, bow_z + (bow_R + bow_r * 0.9) * math.sin(ar)),
              label="bean%d" % i)
    return m


# =============================================================== crates

def build_crate(name, plank, frame, band=None, corners=None, stencil="stencil_cream", cargo=False):
    """Snack crate ~2.4 x 1.8 x 1.76 studs: dark core, chamfered corner posts, 3 planks per side, lid planks,
    side braces, optional painted/gold straps and corner caps, paw stencil (or cargo medallion + ropes)."""
    m = P.Mesh(name)
    W, D, H = 2.4, 1.8, 1.7
    m.add(P.box(W - 0.1, D - 0.1, H - 0.04, "burrow_dark"), loc=(0, 0, (H - 0.04) / 2.0), label="core")
    px, py = W / 2.0 - 0.09, D / 2.0 - 0.09
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.add(rbox(0.18, 0.18, H, frame, ch=0.03), loc=(sx * px, sy * py, H / 2.0), label="post")
    gap = 0.035
    ph = (H - 0.08 - 2 * gap) / 3.0
    for k in range(3):
        z = 0.04 + ph / 2.0 + k * (ph + gap)
        for sy in (-1, 1):
            m.add(P.box(W - 0.36, 0.06, ph, plank), loc=(0, sy * (D / 2.0 - 0.03), z), label="plank_fb")
        for sx in (-1, 1):
            m.add(P.box(0.06, D - 0.36, ph, plank), loc=(sx * (W / 2.0 - 0.03), 0, z), label="plank_lr")
    n_lid = 3 if cargo else 4
    lw = (D - 0.04 - (n_lid - 1) * gap) / n_lid
    for k in range(n_lid):
        y = -D / 2.0 + 0.02 + lw / 2.0 + k * (lw + gap)
        m.add(P.box(W - 0.02, lw, 0.06, plank), loc=(0, y, H + 0.03), label="lid")
    blen = math.hypot(D - 0.36, H - 0.2)
    bang = math.degrees(math.atan2(H - 0.2, D - 0.36))
    for sx in (-1, 1):
        m.add(P.box(0.05, blen, 0.14, frame), loc=(sx * (W / 2.0 + 0.02), 0, H / 2.0), rot=(sx * bang, 0, 0),
              label="brace")
    top = H + 0.06
    if band:
        for bx in (-0.72, 0.72):
            hz, hy = top / 2.0 + 0.012, D / 2.0 + 0.018
            m.add(square_ring(hz, hy, 0.16, 0.028, band), loc=(bx, 0, hz), rot=(0, 90, 0), label="strap")
    if corners:
        for sx in (-1, 1):
            for sy in (-1, 1):
                for z in (0.12, top - 0.11):
                    m.add(P.box(0.24, 0.24, 0.24, corners), loc=(sx * (W / 2.0 - 0.1), sy * (D / 2.0 - 0.1), z),
                          label="corner")
    yf = -D / 2.0 - 0.005
    if cargo:
        m.add(P.disc(0.2, 0.05, 10, "gold"), loc=(0, yf - 0.02, H / 2.0), rot=(90, 0, 0), label="medallion")
        m.add(P.star(0.12, 0.03, "gold_light"), loc=(0, yf - 0.05, H / 2.0), rot=(90, 0, 0), label="medallion_star")
        for sx in (-1, 1):
            path = [(sx * -0.95, -D / 2.0 - 0.03, H - 0.25), (sx * -0.88, -D / 2.0 + 0.06, top + 0.03),
                    (0.0, 0.0, top + 0.045), (sx * 0.88, D / 2.0 - 0.06, top + 0.03),
                    (sx * 0.95, D / 2.0 + 0.03, H - 0.25)]
            ref = (-D * sx, W, 0.0)
            ln = math.hypot(ref[0], ref[1])
            m.add(P.sweep(path, circle(0.04, 4), "twine", ref=(ref[0] / ln, ref[1] / ln, 0.0)), label="rope")
    else:
        P.paw(m, (0.0, yf, H / 2.0), stencil, size=1.5)
    return m


def build_crate_t1():
    return build_crate("crate_t1", "crate_pine", "wood")


def build_crate_t2():
    return build_crate("crate_t2", "wood", "wood_dark", band="band_blue")


def build_crate_t3():
    return build_crate("crate_t3", "wood", "wood_dark", band="gold", corners="gold")


def build_heist_cargo_crate():
    return build_crate("heist_cargo_crate", "wood_dark", "crate_walnut", band="gold", corners="gold_dark", cargo=True)


# (id, kind, size range of the largest dimension in studs, baked map size, bevel width, builder)
ASSETS = [
    ("ing_flour", "Ingredient", (0.9, 1.45), 512, 0.01, build_ing_flour),
    ("ing_berry", "Ingredient", (0.9, 1.45), 512, 0.01, build_ing_berry),
    ("ing_butter", "Ingredient", (0.9, 1.45), 512, 0.01, build_ing_butter),
    ("ing_cocoa", "Ingredient", (0.9, 1.45), 512, 0.01, build_ing_cocoa),
    ("ing_honey", "Ingredient", (0.9, 1.45), 512, 0.01, build_ing_honey),
    ("ing_vanilla", "Ingredient", (0.9, 1.45), 1024, 0.01, build_ing_vanilla),
    ("CrumbPouch", "Pickup", (0.8, 1.2), 512, 0.01, build_crumb_pouch),
    ("key", "Key", (0.7, 0.95), 512, 0.008, build_key),
    ("crate_t1", "Crate", (2.2, 2.7), 1024, 0.0, build_crate_t1),
    ("crate_t2", "Crate", (2.2, 2.7), 1024, 0.0, build_crate_t2),
    ("crate_t3", "Crate", (2.2, 2.7), 1024, 0.0, build_crate_t3),
    ("heist_cargo_crate", "Crate", (2.2, 2.7), 1024, 0.0, build_heist_cargo_crate),
]
ASSET_IDS = [a[0] for a in ASSETS]


# =============================================================== validation

def validate(asset_id, kind, size_range, tris, bb_min, bb_max, volume):
    size = tuple(bb_max[i] - bb_min[i] for i in range(3))
    issues, notes = [], []
    if tris > TRI_BUDGET:
        issues.append("over budget (%d > %d)" % (tris, TRI_BUDGET))
    elif tris < 300:
        notes.append("light (%d tris)" % tris)
    if volume <= 0:
        issues.append("negative volume: normals point inward")
    if abs(bb_min[2]) > 0.06:
        issues.append("base not at z=0 (min z %.3f)" % bb_min[2])
    if abs((bb_min[0] + bb_max[0]) / 2.0) > 0.15 or abs((bb_min[1] + bb_max[1]) / 2.0) > 0.15:
        notes.append("bbox centre off origin (%.2f, %.2f)" % ((bb_min[0] + bb_max[0]) / 2.0,
                                                               (bb_min[1] + bb_max[1]) / 2.0))
    biggest = max(size)
    if not size_range[0] <= biggest <= size_range[1]:
        issues.append("size %.2f studs outside %.2f-%.2f" % ((biggest,) + tuple(size_range)))
    return {"id": asset_id, "kind": kind, "budget": TRI_BUDGET, "tris": tris,
            "size": [round(s, 3) for s in size], "ok": not issues, "issues": issues, "notes": notes}


def print_report(rows, title):
    print("")
    print("=" * 100)
    print(title)
    print("=" * 100)
    print("%-20s %-11s %6s %6s  %-20s %s" % ("asset", "kind", "tris", "LOD1", "size x/y/z studs", "status"))
    print("-" * 100)
    for r in rows:
        status = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
        if r["notes"]:
            status += "  (" + "; ".join(r["notes"]) + ")"
        print("%-20s %-11s %6d %6s  %-20s %s" % (r["id"], r["kind"], r["tris"], r.get("lod1_tris", "-"),
                                                 "%.2f/%.2f/%.2f" % tuple(r["size"]), status))
    print("-" * 100)
    failed = [r["id"] for r in rows if not r["ok"]]
    print("total tris: %d   assets: %d   failed: %d %s" % (sum(r["tris"] for r in rows), len(rows), len(failed),
                                                          ("(" + ", ".join(failed) + ")") if failed else ""))
    print("=" * 100, flush=True)
    return failed


# =============================================================== Blender stage

def _bevel(obj, width, segments=1):
    import pbr_bake
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(50)   # low-segment lathes (<=8 sides) stay unbevelled
    try:
        mod.use_clamp_overlap = True
    except AttributeError:
        pass
    pbr_bake.apply_modifiers(obj)


def _export_assets(ids, out):
    import bpy as _bpy
    import export_fbx
    vl = _bpy.context.view_layer
    written = []
    for asset_id in ids:
        coll = _bpy.data.collections.get(asset_id)
        if coll is None:
            continue
        folder = os.path.join(out, "fbx", asset_id)
        os.makedirs(folder, exist_ok=True)
        meshes = [o for o in coll.all_objects if o.type == "MESH"]
        groups = {asset_id: [o for o in meshes if not o.name.endswith("_LOD1")],
                  asset_id + "_LOD1": [o for o in meshes if o.name.endswith("_LOD1")]}
        for fname, objs in groups.items():
            if not objs:
                continue
            for o in vl.objects:
                o.select_set(False)
            saved = []
            for o in objs:
                o.hide_set(False)
                saved.append((o, o.location.copy()))
                o.location = (0.0, 0.0, 0.0)
                o.select_set(True)
            vl.objects.active = objs[0]
            path = os.path.join(folder, fname + ".fbx")
            try:
                export_fbx._export(path, 0.01, embed=True)
            except Exception as exc:
                print("[export] embedded export failed (%s); retrying with relative texture paths" % exc)
                export_fbx._export(path, 0.01, embed=False)
            for o, loc in saved:
                o.location = loc
            written.append(path)
            print("[export] %s (%.1f KB)" % (os.path.relpath(path, out), os.path.getsize(path) / 1024.0), flush=True)
    return written


def _render_row(objs, path):
    """All LOD0 props side by side (front = -Y) on a grey floor, orthographic 3/4-high view."""
    import bpy as _bpy
    import pbr_bake
    scene = _bpy.context.scene
    engine = pbr_bake.set_engine(prefer_eevee=True)
    if engine == "CYCLES":
        scene.cycles.samples = 64
    else:
        try:
            scene.eevee.taa_render_samples = 48
        except AttributeError:
            pass
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o not in objs
    saved = [(o, o.location.copy()) for o in objs]
    gap = 0.45
    x = 0.0
    hmax = 0.0
    for o in objs:
        w = o.dimensions.x
        o.location = (x + w / 2.0, 0.0, 0.0)
        x += w + gap
        hmax = max(hmax, o.dimensions.z)
    total = x - gap
    cx = total / 2.0

    stage = _bpy.data.collections.new("_preview_row")
    scene.collection.children.link(stage)
    me = _bpy.data.meshes.new("_floor")
    s = total * 2.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    mat = _bpy.data.materials.new("_floor_mat")
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (0.34, 0.34, 0.36, 1.0)
        b.inputs["Roughness"].default_value = 0.8
    me.materials.append(mat)
    floor = _bpy.data.objects.new("_floor", me)
    floor.location = (cx, 0, -0.002)
    stage.objects.link(floor)

    cam = _bpy.data.objects.new("_row_cam", _bpy.data.cameras.new("_row_cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = total * 1.04
    tilt = 22.0
    cam.rotation_euler = (math.radians(90.0 - tilt), 0.0, 0.0)
    dist = 40.0
    zc = hmax * 0.45
    cam.location = (cx, -dist * math.cos(math.radians(tilt)), zc + dist * math.sin(math.radians(tilt)))
    cam.data.clip_end = 200.0
    stage.objects.link(cam)
    scene.camera = cam

    sun = _bpy.data.objects.new("_row_sun", _bpy.data.lights.new("_row_sun", "SUN"))
    sun.data.energy = 3.2
    try:
        sun.data.angle = math.radians(8.0)
    except AttributeError:
        pass
    sun.rotation_euler = (math.radians(48), math.radians(-18), math.radians(-28))
    stage.objects.link(sun)
    fill = _bpy.data.objects.new("_row_fill", _bpy.data.lights.new("_row_fill", "SUN"))
    fill.data.energy = 0.9
    fill.rotation_euler = (math.radians(70), math.radians(30), math.radians(150))
    stage.objects.link(fill)
    world = scene.world or _bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.55, 0.58, 0.63, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    res_x = 3200
    vis_h = 3.0
    res_y = int(res_x * vis_h / cam.data.ortho_scale) if cam.data.ortho_scale > vis_h else res_x
    res_y = max(480, min(res_y, 900))
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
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
    for o, loc in saved:
        o.location = loc
    return path


def run_blender(args):
    import bpy as _bpy
    import pbr_bake

    out = os.path.abspath(args.out)
    fbx_root = os.path.join(out, "fbx")
    os.makedirs(fbx_root, exist_ok=True)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    rows, lod0 = [], []
    for asset_id, kind, size_range, tex, bevel_w, builder in ASSETS:
        if args.only and asset_id not in args.only:
            continue
        t0 = time.time()
        try:
            data = builder()
            coll = _bpy.data.collections.new(asset_id)
            scene.collection.children.link(coll)
            obj = pbr_bake.make_object(data, coll)
            raw = pbr_bake.tri_count(obj)
            if bevel_w > 0:
                _bevel(obj, bevel_w)
            pbr_bake.triangulate(obj)
            beveled = pbr_bake.tri_count(obj)
            pbr_bake.decimate_to(obj, int(TRI_BUDGET * BUDGET_FILL))
            pbr_bake.triangulate(obj)
            pbr_bake.shade(obj)
            pbr_bake.smart_uv(obj)
            folder = os.path.join(fbx_root, asset_id)
            paths = pbr_bake.bake_maps(obj, tex, folder, samples=args.bake_samples)
            mat = pbr_bake.final_material(asset_id, paths)
            pbr_bake.use_single_material(obj, mat)
            lod = pbr_bake.make_lod(obj, 0.5)
            obj["csh_kind"] = kind
            obj["csh_tri_budget"] = TRI_BUDGET
            tris, non_tri, vol, bb_min, bb_max, xform_ok = P._measure_blender(obj)
            row = validate(asset_id, kind, size_range, tris, bb_min, bb_max, vol)
            row["lod1_tris"] = pbr_bake.tri_count(lod)
            row["texture"] = "%dx%d" % (tex, tex)
            row["maps"] = [os.path.relpath(p_, out) for p_ in paths.values()]
            row["fbx"] = [os.path.join("fbx", asset_id, asset_id + ".fbx"),
                          os.path.join("fbx", asset_id, asset_id + "_LOD1.fbx")]
            row["notes"].append("raw %d, bevel %d, decimated %s, %.0fs" % (
                raw, beveled, "yes" if tris < beveled - 2 else "no", time.time() - t0))
            if non_tri:
                row["issues"].append("%d non-triangle faces" % non_tri)
                row["ok"] = False
            if not xform_ok:
                row["issues"].append("rotation/scale not identity")
                row["ok"] = False
            lod0.append(obj)
        except Exception as exc:   # keep going; report the failure
            import traceback
            traceback.print_exc()
            row = {"id": asset_id, "kind": kind, "budget": TRI_BUDGET, "tris": 0, "size": [0, 0, 0], "ok": False,
                   "issues": ["build failed: %s" % exc], "notes": []}
        rows.append(row)
        print("[pickup] %s: %d tris (LOD1 %s) %s" % (asset_id, row["tris"], row.get("lod1_tris", "-"),
                                                   "OK" if row["ok"] else row["issues"]), flush=True)

    failed = print_report(rows, "Pickup props, realistic PBR (Blender %s)" % _bpy.app.version_string)
    blend_path = os.path.join(out, "pickup_props.blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path, flush=True)

    exported = []
    if not args.no_export:
        exported = _export_assets([r["id"] for r in rows if r["tris"] > 0], out)
    preview = None
    if not args.no_previews and lod0:
        preview = _render_row(lod0, os.path.join(out, "previews", "pickup_props.png"))
        print("saved preview: %s" % preview, flush=True)

    report_path = os.path.join(out, "pickup_props_report.json")
    with open(report_path, "w") as fh:
        json.dump({"blender": _bpy.app.version_string, "style": "realistic", "tri_budget": TRI_BUDGET,
                   "blend": os.path.relpath(blend_path, out),
                   "preview": os.path.relpath(preview, out) if preview else None,
                   "fbx_written": [os.path.relpath(p_, out) for p_ in exported],
                   "assets": rows}, fh, indent=2)
    print("saved: %s" % report_path, flush=True)
    return failed


def run_dry(args):
    rows = []
    for asset_id, kind, size_range, _tex, _bw, builder in ASSETS:
        if args.only and asset_id not in args.only:
            continue
        data = builder()
        bb_min, bb_max = data.bbox()
        rows.append(validate(asset_id, kind, size_range, data.tris, bb_min, bb_max,
                             P._signed_volume(data.verts, data.faces)))
    return print_report(rows, "Pickup props (dry run, raw tris before bevel/decimate)")


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the pickup props (ingredients, crates, pouch, key).")
    p.add_argument("--out", help="output directory (assets/blender/out)")
    p.add_argument("--only", default="", help="comma-separated asset ids")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--bake-samples", type=int, default=24)
    args = p.parse_args(argv)
    args.only = [s.strip() for s in args.only.split(",") if s.strip()]
    unknown = [s for s in args.only if s not in ASSET_IDS]
    if unknown:
        p.error("unknown asset id(s): %s" % ", ".join(unknown))
    return args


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
