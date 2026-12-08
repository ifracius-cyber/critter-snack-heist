"""Crumbton beach SHIPWRECK + "COMING SOON" sign (owner: "Add a nicely detailed shipwreck with a coming soon sign").

A beached cartoon wooden sailing ship, rolled ~24 degrees onto its port side on the sand, bow slightly up. The
starboard side (faces the viewer at -Y and up) is broken open: a jagged staircase hole through clinker planks shows
the hold (dark interior, ribs, lower deck, a closed treasure chest). Snapped main mast with the yard and a torn,
patched sail hanging under gravity, shrouds + slack rope, snapped foremast and bowsprit, the broken top mast with its
crow's nest lying on the sand. Barnacles and seaweed along the low strakes, algae stain at the waterline, painted teal
stripe + coral rail + coral transom with cream stern windows. Cargo spilled on the sand in front of the hole: crates,
barrels, an anchor, loose planks and a few golden crumb-coins. It is a future heist site: entry is blocked by
collision boxes (COL meshes exported with the kit; use them as invisible CanCollide boxes).

Separate prop: shipwreck_sign_v1, a wooden board on two posts with "COMING / SOON!" painted in big friendly letters
(coral fill, navy outline, drop shadow), baked into the Color map (the letters are rendered from a rounded font and
composited onto the baked board; paint is glossier in the Roughness map).

Same pipeline as build_tree_grate.py / build_pickup_props.py: pure-Python mesh soup with palette zones -> procedural
layered materials (palette.ensure_pbr_material) -> Smart UV (all objects of a texture set packed together) -> Cycles
bake of Color / Normal / Roughness / Metalness into ONE shared image set per texture set -> <set>_PBR image material
-> LOD1 -> FBX (export_fbx._export, Roblox settings).

    blender --background --factory-startup --python build_shipwreck.py -- --out <assets/blender/out>
    blender --background --factory-startup --python build_shipwreck.py -- --dry-run   (tri counts / sizes only)

Flags (after --): --no-previews  --no-export  --no-fail  --bake-samples N (default 32)  --map-size N (default 1024)

Outputs (<out> = assets/blender/out):
    <out>/shipwreck/shipwreck_v1.blend               wreck parts + LOD1 + COL boxes + sign
    <out>/shipwreck/shipwreck_v1_report.json         tris, LOD1 tris, sizes, centres, collision boxes, maps, checks
    <out>/shipwreck/shipwreck_v1_kit.fbx             UPLOAD: 4 MeshParts + 7 COL boxes, one Model
    <out>/shipwreck/shipwreck_v1_kit_LOD1.fbx        LOD1 of the 4 parts (reference, not uploaded)
    <out>/shipwreck/shipwreck_sign_v1.fbx            UPLOAD: the sign (+ _LOD1.fbx reference)
    <out>/shipwreck/textures/<set>_{Color,Normal,Roughness,Metalness}.png   sets: shipwreck_v1_hull, shipwreck_v1_props,
                                                     shipwreck_sign_v1 (all 1024)
    <out>/previews/shipwreck_v1.png                  3/4 view on sand with the sign and a 3.5-stud critter marker

Conventions: 1 Blender unit = 1 stud, Z up (Roblox Y), identity transforms after export prep, outward normals,
triangulated, one material per MeshPart. Model ground line = z 0: the hull is modelled 1.2 studs below it (buried in
sand), cargo and sign stand on z 0. Parts keep their relative positions in the kit FBX (one Model).
Texture sets: shipwreck_v1_hull (hull part) and shipwreck_v1_props (deck + mast + cargo share one set).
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
import build_pickup_props as PP  # noqa: E402  (rbox / torus / loft / circle; registers crate_pine etc.)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

P.REALISTIC = True
P.SEG_MULT = 1.0

WRECK_ID = "shipwreck_v1"
SIGN_ID = "shipwreck_sign_v1"
PART_IDS = ["shipwreck_v1_hull", "shipwreck_v1_deck", "shipwreck_v1_mast", "shipwreck_v1_cargo"]
BUDGET = {"shipwreck_v1_hull": 4150, "shipwreck_v1_deck": 1300, "shipwreck_v1_mast": 1200,
          "shipwreck_v1_cargo": 1300}
TOTAL_BUDGET = 8000
LOD1_TOTAL = 2000
SIGN_BUDGET = 900
SIGN_LOD1 = 320
TEX_SETS = {"shipwreck_v1_hull": ["shipwreck_v1_hull"],
            "shipwreck_v1_props": ["shipwreck_v1_deck", "shipwreck_v1_mast", "shipwreck_v1_cargo"]}
FONT_CANDIDATES = ["C:/Windows/Fonts/ARLRDBD.TTF", "C:/Windows/Fonts/comicbd.ttf", "C:/Windows/Fonts/seguibl.ttf"]

# --------------------------------------------------------------- palette zones (runtime only; palette.py untouched)
# name: (base hex, variation hex, roughness, metallic, pattern, pattern scale, bump)
EXTRA_PBR = {
    "wk_plank":       ("#9C6B45", "#7A5234", 0.74, 0.0, "noise", 2.2, 0.35),
    "wk_plank_b":     ("#8A5D3B", "#6A462C", 0.76, 0.0, "noise", 2.2, 0.35),
    "wk_plank_dark":  ("#5C3F2A", "#3E2A1C", 0.82, 0.0, "noise", 2.2, 0.30),
    "wk_splinter":    ("#D2A06A", "#B07E4C", 0.80, 0.0, "noise", 4.0, 0.45),
    "wk_bleach":      ("#BCA27E", "#9A8262", 0.78, 0.0, "noise", 2.2, 0.30),
    "wk_bleach_b":    ("#AA906C", "#8A7254", 0.80, 0.0, "noise", 2.2, 0.30),
    "wk_teal":        ("#3E9E98", "#2E7C78", 0.62, 0.0, "noise", 5.0, 0.15),
    "wk_coral":       ("#DC664F", "#B44E3E", 0.60, 0.0, "noise", 5.0, 0.15),
    "wk_cream":       ("#EADBB8", "#CDBB94", 0.60, 0.0, "noise", 7.0, 0.12),
    "wk_glass":       ("#2A4C58", "#1C343E", 0.18, 0.0, "smooth", 3.0, 0.00),
    "wk_algae":       ("#6E7C4A", "#4A5832", 0.86, 0.0, "noise", 4.0, 0.40),
    "wk_barnacle":    ("#E8DEC8", "#BCB098", 0.90, 0.0, "voronoi", 12.0, 0.70),
    "wk_seaweed":     ("#4F8F3C", "#33682A", 0.50, 0.0, "noise", 7.0, 0.20),
    "wk_canvas":      ("#F0E4C8", "#D6C6A2", 0.86, 0.0, "noise", 8.0, 0.25),
    "wk_patch_coral": ("#E8735E", "#C85A48", 0.80, 0.0, "noise", 8.0, 0.25),
    "wk_patch_mint":  ("#7ED3BD", "#5EB49E", 0.80, 0.0, "noise", 8.0, 0.25),
    "wk_rope":        ("#CDA66A", "#9E7C48", 0.88, 0.0, "noise", 14.0, 0.55),
    "wk_iron":        ("#4E535B", "#353940", 0.58, 1.0, "noise", 9.0, 0.20),
    "wk_chest":       ("#A8452F", "#843424", 0.55, 0.0, "noise", 3.0, 0.20),
    "wk_barrel":      ("#AC733F", "#86562E", 0.66, 0.0, "noise", 3.0, 0.25),
    "sign_panel":     ("#F4E6C4", "#DECBA4", 0.72, 0.0, "noise", 3.0, 0.15),
    "sign_wood":      ("#8E5F3B", "#6C4630", 0.76, 0.0, "noise", 2.5, 0.35),
}
_GRAIN = [("streaks", 3.0, "#C48E5E", 1, 0.12, 0.45), ("spots", 1.3, "#3E2410", -1, 0.05, 0.55)]
EXTRA_FEATURES = {
    "wk_plank":      _GRAIN + [("smudge", 2.0, "#B88C64", 0, 0.05, 0.35)],
    "wk_plank_b":    _GRAIN,
    "wk_plank_dark": [("streaks", 3.0, "#7A5638", 1, 0.1, 0.4), ("spots", 1.3, "#22140A", -1, 0.05, 0.5)],
    "wk_splinter":   [("streaks", 6.0, "#F0C890", 1, 0.1, 0.6)],
    "wk_bleach":     [("streaks", 3.0, "#E0CCA8", 1, 0.1, 0.5), ("spots", 1.3, "#5A4030", -1, 0.05, 0.5)],
    "wk_bleach_b":   [("streaks", 3.0, "#D0BA96", 1, 0.1, 0.5), ("spots", 1.3, "#4A3426", -1, 0.05, 0.5)],
    "wk_teal":       [("smudge", 3.0, "#8A5E3A", -1, 0.15, 0.55), ("streaks", 4.0, "#6CC4BC", 1, 0.0, 0.3)],
    "wk_coral":      [("smudge", 3.0, "#8A5E3A", -1, 0.15, 0.5), ("streaks", 4.0, "#F08A72", 1, 0.0, 0.3)],
    "wk_cream":      [("smudge", 3.0, "#A88A62", -1, 0.12, 0.35)],
    "wk_glass":      [("smudge", 2.0, "#5A8A96", 0, 0.15, 0.5)],
    "wk_algae":      [("spots", 2.0, "#3E4A26", -1, 0.05, 0.5), ("specks", 18, "#B8C080", 1, 0.0, 0.35),
                      ("streaks", 3.0, "#8A9460", 1, 0.0, 0.35)],
    "wk_barnacle":   [("pores", 16, "#7A6E5A", -1, 0.05, 0.6), ("specks", 30, "#FFFFFF", 1, -0.05, 0.3)],
    "wk_seaweed":    [("streaks", 6.0, "#7AB85A", 1, -0.1, 0.45)],
    "wk_canvas":     [("streaks", 22, "#FFF6E0", 1, 0.05, 0.4), ("smudge", 2.0, "#BCA884", 0, 0.05, 0.45),
                      ("pores", 60, "#A89070", -1, 0.05, 0.25)],
    "wk_patch_coral": [("streaks", 22, "#F49A84", 1, 0.05, 0.4)],
    "wk_patch_mint":  [("streaks", 22, "#A8E6D4", 1, 0.05, 0.4)],
    "wk_rope":       [("streaks", 18, "#EAC890", 1, 0.05, 0.6), ("pores", 40, "#6A4E2A", -1, 0.05, 0.3)],
    "wk_iron":       [("specks", 20, "#B06A3A", -1, 0.3, 0.45), ("smudge", 3, "#8A5A3A", 0, 0.25, 0.4)],
    "wk_chest":      [("streaks", 3.0, "#C8644A", 1, 0.1, 0.4), ("spots", 1.5, "#4A1A10", -1, 0.05, 0.4)],
    "wk_barrel":     _GRAIN,
    "sign_panel":    [("streaks", 3.0, "#FFF6E0", 1, 0.05, 0.35), ("smudge", 2.5, "#C9AE84", -1, 0.1, 0.45),
                      ("spots", 1.2, "#8A6A48", -1, 0.05, 0.3)],
    "sign_wood":     _GRAIN,
}
WOOD_ZONES = {"wk_plank", "wk_plank_b", "wk_plank_dark", "wk_splinter", "wk_bleach", "wk_bleach_b", "wk_teal",
              "wk_coral", "wk_algae", "wk_barrel", "sign_panel", "sign_wood"}


def register_zones(pbr, features, sss=None):
    for name, rec in pbr.items():
        if name not in palette.INDEX:
            palette.COLORS.append((name, rec[0]))
            palette.INDEX[name] = len(palette.COLORS) - 1
        palette.PBR[name] = rec
    palette.FEATURES.update(features)
    if sss:
        palette.SSS.update(sss)


register_zones(EXTRA_PBR, EXTRA_FEATURES)


# =============================================================== small helpers

def face_toward(verts, face, direction):
    """Return `face` (index tuple) wound so its normal has a positive dot with `direction`."""
    a, b, c = verts[face[0]], verts[face[1]], verts[face[2]]
    n = P._cross(P._v_sub(b, a), P._v_sub(c, a))
    if len(face) > 3 and P._dot(n, n) < 1e-12:
        n = P._cross(P._v_sub(c, a), P._v_sub(verts[face[3]], a))
    return tuple(reversed(face)) if P._dot(n, direction) < 0 else tuple(face)


def soup(verts, faces, cols):
    return verts, faces, cols


def broken_post(r0, r1, h, n, jag, color, rng, top_color="wk_splinter"):
    """Tapered round post along +Z (base at z 0) snapped at the top: jagged splinter crown + a sunken crater.
    Tris = 2n (side) + 3n (top) + n-2 (base)."""
    verts, faces, cols = [], [], []
    bot, top, spk = [], [], []
    for k in range(n):
        a = 2.0 * math.pi * k / n
        bot.append(len(verts))
        verts.append((r0 * math.cos(a), r0 * math.sin(a), 0.0))
    for k in range(n):
        a = 2.0 * math.pi * k / n
        top.append(len(verts))
        verts.append((r1 * math.cos(a), r1 * math.sin(a), h - rng.uniform(0.0, jag * 0.5)))
    for k in range(n):
        a = 2.0 * math.pi * (k + 0.5) / n
        spk.append(len(verts))
        verts.append((0.62 * r1 * math.cos(a), 0.62 * r1 * math.sin(a), h + rng.uniform(-jag * 0.2, jag)))
    centre = len(verts)
    verts.append((0.0, 0.0, h - jag * 0.35))
    for k in range(n):
        k1 = (k + 1) % n
        faces.append((bot[k], bot[k1], top[k1], top[k]))
        cols.append(color)
        faces.append((top[k], top[k1], spk[k]))
        cols.append(top_color)
        faces.append((spk[k], top[k1], spk[k1]))
        cols.append(top_color)
        faces.append((centre, spk[k], spk[k1]))
        cols.append(top_color)
    faces.append(tuple(reversed(bot)))
    cols.append(color)
    return verts, faces, cols


def sheet(rows, color, back_color=None, offset=0.05, skip=None):
    """Double-sided cloth from a grid of 3D points rows[r][c]. Front normal = (row step) x (col step) handedness as
    built; back = mirrored copy pushed `offset` along -normal. skip(r, c) -> True removes a cell (tears)."""
    nr, nc = len(rows), len(rows[0])
    verts, faces, cols = [], [], []
    idx = []
    for r in range(nr):
        idx.append([])
        for c in range(nc):
            idx[r].append(len(verts))
            verts.append(rows[r][c])
    # vertex normals for the back offset
    back_idx = []
    for r in range(nr):
        back_idx.append([])
        for c in range(nc):
            p = rows[r][c]
            pr = rows[min(r + 1, nr - 1)][c] if r < nr - 1 else p
            pl = rows[max(r - 1, 0)][c]
            pc = rows[r][min(c + 1, nc - 1)]
            pd = rows[r][max(c - 1, 0)]
            n = P._norm(P._cross(P._v_sub(pc, pd), P._v_sub(pr, pl)))
            back_idx[r].append(len(verts))
            verts.append(P._v_add(p, P._v_scale(n, offset)))      # n = col x row = -front normal: behind
    for r in range(nr - 1):
        for c in range(nc - 1):
            if skip and skip(r, c):
                continue
            a, b, cc, d = idx[r][c], idx[r][c + 1], idx[r + 1][c + 1], idx[r + 1][c]
            faces.append((a, d, cc, b))
            cols.append(color)
            a, b, cc, d = back_idx[r][c], back_idx[r][c + 1], back_idx[r + 1][c + 1], back_idx[r + 1][c]
            faces.append((a, b, cc, d))
            cols.append(back_color or color)
    return verts, faces, cols


def rope(path, r, color="wk_rope"):
    """Triangular-section rope along a 3D path (catmull smoothed 2x). Tris = 6(k-1) + 2."""
    pts = P._catmull(path, 2) if len(path) >= 3 else path
    t = P._norm(P._v_sub(pts[-1], pts[0]))
    ref = P._cross(t, (0.0, 0.0, 1.0))
    if P._dot(ref, ref) < 1e-6:
        ref = (0.0, 1.0, 0.0)
    return P.sweep(pts, P._tri_section(r), color, ref=P._norm(ref))


def transform_prim(prim, fn):
    v, f, c = prim
    return [fn(p) for p in v], f, c


def place(prim, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Pre-transform a primitive (same maths as Mesh.add)."""
    tmp = P.Mesh("_tmp")
    tmp.add(prim, loc=loc, rot=rot, scale=scale)
    return tmp.verts, tmp.faces, tmp.colors


def align_rot(n):
    """Euler (deg, XYZ) rotating +Z onto unit vector n (no roll)."""
    nx, ny, nz = n
    ry = math.degrees(math.atan2(nx, math.sqrt(ny * ny + nz * nz)))
    rx = math.degrees(math.atan2(-ny, nz))
    return (rx, ry, 0.0)


# =============================================================== hull shape (ship space: X length, bow +X, Z up)

L_HALF = 31.0
BEAM = 8.0
THICK = 0.35
LIP = 0.16
S_B = [0.0, 0.11, 0.22, 0.33, 0.44, 0.55, 0.66, 0.77, 0.865, 1.0]
STRAKE_ZONE = ["wk_algae", "wk_algae", "wk_plank", "wk_plank_b", "wk_plank", "wk_plank_b", "wk_plank", "wk_teal",
               "wk_plank_b"]
S_DECK = 0.865
Z_LOW = 3.4                     # lower (hold) deck, ship space
WIN = (-14.0, 15.0)             # hold window (inner faces + bulkheads)
ROLL, PITCH = -24.0, -3.0       # roll onto the port side (starboard faces viewer at -Y), bow up
SINK = 1.2                      # hull modelled this far below the ground line
MAST_X, FORE_X = 3.0, 19.0


def stations():
    xs = [-31.0, -28.5, -26.0, -23.5, -21.0, -18.5, -16.0, -14.0]
    x = -12.0
    while x <= 13.01:
        xs.append(round(x, 3))
        x += 2.0
    xs += [15.0, 17.5, 20.0, 22.5, 25.0, 27.0, 28.6, 29.8, 30.7]
    return xs


def half_w(x):
    if x >= 1.0:
        t = min((x - 1.0) / 30.0, 0.995)
        return max(BEAM * (1.0 - t ** 2.0) ** 0.75, 0.45)
    t = min((1.0 - x) / 32.0, 1.0)
    return BEAM * (1.0 - 0.42 * t ** 2.6)


def keel_z(x):
    if x > 8.0:
        return 3.2 * ((x - 8.0) / 23.0) ** 2.2
    if x < -20.0:
        return 0.8 * ((-20.0 - x) / 11.0) ** 2
    return 0.0


def rail_z(x):
    if x >= 0:
        return 10.5 + 2.6 * (x / 31.0) ** 2
    return 10.5 + 4.0 * ((-x) / 31.0) ** 2.4


def g_shape(s):
    s = min(max(s, 0.0), 1.0)
    return (1.0 - (1.0 - s) ** 2.3) ** (1.0 / 2.3) * (1.0 - 0.05 * s ** 6)


def base_pt(x, s, side):
    kz = keel_z(x)
    return (x, side * half_w(x) * g_shape(s), kz + (rail_z(x) - kz) * s)


def base_normal(x, s, side):
    """Outward normal (0, ny, nz) of the section curve; side +1 port (+Y), -1 starboard, 0 keel (down)."""
    if side == 0:
        return (0.0, 0.0, -1.0)
    s0, s1 = max(s - 0.01, 0.0), min(s + 0.01, 1.0)
    p0, p1 = base_pt(x, s0, 1), base_pt(x, s1, 1)
    dy, dz = p1[1] - p0[1], p1[2] - p0[2]
    ln = math.hypot(dy, dz) or 1.0
    return (0.0, side * dz / ln, -dy / ln)


def deck_z(x):
    kz = keel_z(x)
    return kz + (rail_z(x) - kz) * S_DECK - 0.02


def deck_half(x):
    return max(half_w(x) * g_shape(S_DECK) - THICK, 0.05)


def profile_points():
    side_pts = [(0.0, 0.0, 0)]
    for k in range(9):
        if k > 0:
            side_pts.append((S_B[k], LIP, k))
        side_pts.append((S_B[k + 1], 0.0, k))
    prof = [(s, off, own, -1) for (s, off, own) in reversed(side_pts[1:])]
    prof.append((0.0, 0.0, 0, 0))
    prof += [(s, off, own, 1) for (s, off, own) in side_pts[1:]]
    return prof


def make_hole(rng):
    half = {2: 3.5, 3: 6.5, 4: 8.5, 5: 9.0, 6: 7.5, 7: 4.0}
    hole = {}
    for k, h in half.items():
        hole[k] = (0.5 - h + rng.uniform(-1.6, 1.6), 0.5 + h + rng.uniform(-1.6, 1.6))
    return hole


class Ship:
    """Hull geometry + ship->world transform."""

    def __init__(self, seed=11):
        self.rng = random.Random(seed)
        self.xs = stations()
        self.prof = profile_points()
        self.hole = make_hole(self.rng)
        self.R = P._rot_matrix(ROLL, PITCH, 0.0)
        self.Rt = tuple(tuple(self.R[j][i] for j in range(3)) for i in range(3))
        self.T = (0.0, 0.0, 0.0)

    # ---- transforms
    def s2w(self, p):
        return P._v_add(P._apply(self.R, p), self.T)

    def w2s(self, p):
        return P._apply(self.Rt, P._v_sub(p, self.T))

    def fit_transform(self, hull_mesh):
        pts = [P._apply(self.R, v) for v in hull_mesh.verts]
        xs, ys, zs = zip(*pts)
        self.T = (-(min(xs) + max(xs)) / 2.0, -(min(ys) + max(ys)) / 2.0, -min(zs) - SINK)

    # ---- hull
    def seg_info(self, j):
        a, b = self.prof[j], self.prof[j + 1]
        if j < len(self.prof) // 2:        # starboard half, running down
            owner, side = a[2], -1
        else:
            owner, side = b[2], 1
        lip = abs(a[0] - b[0]) < 1e-9
        return owner, side, lip

    def removed(self, i, j):
        owner, side, _ = self.seg_info(j)
        if side != -1 or owner not in self.hole:
            return False
        x0, x1 = self.hole[owner]
        return x0 <= self.xs[i] and self.xs[i + 1] <= x1

    def in_window(self, i):
        return self.xs[i] >= WIN[0] - 1e-6 and self.xs[i + 1] <= WIN[1] + 1e-6

    def build_hull(self):
        m = P.Mesh(PART_IDS[0])
        xs, prof = self.xs, self.prof
        ns, npf = len(xs), len(prof)
        verts, faces, cols = [], [], []
        Pi, Qi = [], []
        for x in xs:
            prow, qrow = [], []
            for s, off, own, side in prof:
                b = base_pt(x, s, side)
                n = base_normal(x, s, side)
                prow.append(len(verts))
                verts.append(P._v_add(b, P._v_scale(n, off)))
                qrow.append(len(verts))
                verts.append(P._v_sub(b, P._v_scale(n, THICK)) if side != 0 else (x, 0.0, b[2] + THICK))
            Pi.append(prow)
            Qi.append(qrow)

        def centre(ids):
            pts = [verts[i] for i in ids]
            return tuple(sum(p[d] for p in pts) / len(pts) for d in range(3))

        for i in range(ns - 1):
            for j in range(npf - 1):
                owner, side, lip = self.seg_info(j)
                if self.removed(i, j):
                    # broken plank edges toward present neighbours
                    hole_c = centre((Pi[i][j], Pi[i][j + 1], Pi[i + 1][j + 1], Pi[i + 1][j]))
                    for (ii, jj, edge) in ((i, j - 1, (Pi[i][j], Pi[i + 1][j], Qi[i + 1][j], Qi[i][j])),
                                           (i, j + 1, (Pi[i][j + 1], Pi[i + 1][j + 1], Qi[i + 1][j + 1], Qi[i][j + 1])),
                                           (i - 1, j, (Pi[i][j], Pi[i][j + 1], Qi[i][j + 1], Qi[i][j])),
                                           (i + 1, j, (Pi[i + 1][j], Pi[i + 1][j + 1], Qi[i + 1][j + 1], Qi[i + 1][j]))):
                        if not (0 <= ii < ns - 1 and 0 <= jj < npf - 1) or self.removed(ii, jj):
                            continue
                        f = edge
                        if P._dot(P._v_sub(verts[f[2]], verts[f[3]]), P._v_sub(verts[f[2]], verts[f[3]])) < 1e-10:
                            f = (f[0], f[1], f[2])
                        mid = centre(f)
                        faces.append(face_toward(verts, f, P._v_sub(hole_c, mid)))
                        cols.append("wk_splinter")
                    continue
                faces.append((Pi[i][j], Pi[i][j + 1], Pi[i + 1][j + 1], Pi[i + 1][j]))
                cols.append(STRAKE_ZONE[owner])
                if lip or owner == 0:
                    continue
                if owner == 8 or (self.in_window(i) and owner >= 1):
                    faces.append((Qi[i][j], Qi[i + 1][j], Qi[i + 1][j + 1], Qi[i][j + 1]))
                    cols.append("wk_plank_dark")
            # rail caps
            for jt in (0, npf - 1):
                f = (Pi[i][jt], Pi[i + 1][jt], Qi[i + 1][jt], Qi[i][jt])
                faces.append(face_toward(verts, f, (0.0, 0.0, 1.0)))
                cols.append("wk_coral")
        # bow + transom caps
        for i, d, zone in ((ns - 1, (1.0, 0.0, 0.0), "wk_plank_b"), (0, (-1.0, 0.0, 0.0), "wk_coral")):
            ring = []
            for v in Pi[i]:
                if not ring or P._dot(P._v_sub(verts[v], verts[ring[-1]]), P._v_sub(verts[v], verts[ring[-1]])) > 1e-8:
                    ring.append(v)
            faces.append(face_toward(verts, tuple(ring), d))
            cols.append(zone)
        # bulkheads closing the hold window (face the window centre)
        for xb, d in ((WIN[0], (1.0, 0.0, 0.0)), (WIN[1], (-1.0, 0.0, 0.0))):
            i = min(range(ns), key=lambda k: abs(xs[k] - xb))
            ring = []
            for j, v in enumerate(Qi[i]):
                if self.prof[j][1] > 0:           # lip points share the inner position
                    continue
                ring.append(v)
            faces.append(face_toward(verts, tuple(ring), d))
            cols.append("wk_plank_dark")
        m.add((verts, faces, cols), label="hull_shell")

        # keel, stem, stern post
        kpath = [(x, 0.0, keel_z(x) - 0.3) for x in xs[::2] if x <= 28.8] + [(28.8, 0.0, keel_z(28.8) - 0.3)]
        m.add(P.sweep(kpath, [(-0.4, -0.35), (0.4, -0.35), (0.4, 0.35), (-0.4, 0.35)], "wk_plank_dark",
                      ref=(0.0, 1.0, 0.0)), label="keel")
        stem = [(28.6, 0.0, keel_z(28.6) - 0.2), (30.2, 0.0, 4.6), (31.0, 0.0, 8.0), (31.4, 0.0, 11.4),
                (31.8, 0.0, rail_z(31.0) + 1.4)]
        m.add(P.sweep(stem, [(-0.45, -0.42), (0.45, -0.42), (0.45, 0.42), (-0.45, 0.42)], "wk_plank_b",
                      ref=(0.0, 1.0, 0.0)), label="stem")
        m.add(P.sweep([(-31.25, 0.0, keel_z(-31.0) - 0.2), (-31.25, 0.0, rail_z(-31.0) + 0.7)],
                      [(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)], "wk_plank_b", ref=(0.0, 1.0, 0.0)),
              label="sternpost")
        # stern windows on the transom (x = -31): cream frames + dark glass
        wz = rail_z(-31.0) - 3.3
        for y in (-2.5, 0.0, 2.5):
            m.add(PP.rbox(0.36, 1.7, 2.0, "wk_cream", ch=0.08), loc=(-31.1, y, wz), label="win_frame")
            m.add(P.box(0.2, 1.15, 1.45, "wk_glass"), loc=(-31.25, y, wz), label="win_glass")
        # rail cap strip along the coral gunwale (chunky)
        for side in (-1, 1):
            path = []
            for x in xs[1:-1:2] + [xs[-2]]:
                b = base_pt(x, 1.0, side)
                n = base_normal(x, 1.0, side)
                path.append(P._v_add(P._v_add(b, P._v_scale(n, -THICK * 0.5)), (0.0, 0.0, 0.12)))
            path.sort(key=lambda p: p[0])
            m.add(P.sweep(path, [(-0.3, -0.13), (0.3, -0.13), (0.3, 0.13), (-0.3, 0.13)], "wk_coral",
                          ref=(0.0, 0.0, 1.0)), label="railcap")

        # barnacles on the low strakes (mostly the visible starboard side)
        rng = self.rng
        for k in range(16):
            side = -1 if k < 11 else 1
            x = rng.uniform(-25.0, 22.0)
            s = rng.uniform(0.06, 0.21)
            b = base_pt(x, s, side)
            n = base_normal(x, s, side)
            r = rng.uniform(0.22, 0.45)
            prof = [(r, 0.0), (0.62 * r, 0.55 * r), (0.32 * r, 0.5 * r), (0.0, 0.3 * r)]
            m.add(P.lathe(prof, 5, "wk_barnacle", exact=True), loc=P._v_add(b, P._v_scale(n, LIP * 0.3)),
                  rot=align_rot(n), label="barnacle")
        # seaweed draped over the low planks
        for k in range(11):
            side = -1 if k < 8 else 1
            x0 = rng.uniform(-24.0, 21.0)
            s0 = rng.uniform(0.26, 0.40)
            path = []
            for t in range(5):
                s = s0 * (1.0 - t / 4.0) + 0.02
                x = x0 + 0.45 * math.sin(t * 1.7 + k)
                b = base_pt(x, s, side)
                n = base_normal(x, s, side)
                path.append(P._v_add(b, P._v_scale(n, LIP + 0.1)))
            nrm = base_normal(x0, s0 * 0.5, side)
            w = rng.uniform(0.35, 0.55)
            m.add(P.sweep(path, [(-0.03, -w / 2), (0.03, -w / 2), (0.03, w / 2), (-0.03, w / 2)], "wk_seaweed",
                          ref=(1.0, 0.0, 0.0)), label="seaweed")
            _ = nrm
        return m

    # ---- deck / interior
    def build_deck(self):
        m = P.Mesh(PART_IDS[1])
        rng = random.Random(23)
        cols_n = 10
        xd = [-30.4, -27.5, -24.5, -21.5, -18.5, -16.0, -14.0, -11.0, -8.0, -5.0, -2.0, 1.0, 4.0, 7.0, 10.0, 13.0,
              15.0, 18.0, 21.0, 24.0, 26.5, 28.6]
        verts, faces, colz = [], [], []
        grid = []
        for x in xd:
            row = []
            w, z = deck_half(x), deck_z(x)
            for q in range(cols_n + 1):
                row.append(len(verts))
                verts.append((x, w * (-1.0 + 2.0 * q / cols_n), z))
            grid.append(row)
        broken = set()
        for i, x in enumerate(xd[:-1]):
            for q in (1, 2, 3):
                if -5.5 <= x <= 7.5 and rng.random() < 0.55:
                    broken.add((i, q))
        under = []
        for i in range(len(xd) - 1):
            for q in range(cols_n):
                if (i, q) in broken:
                    continue
                f = (grid[i][q], grid[i + 1][q], grid[i + 1][q + 1], grid[i][q + 1])
                faces.append(face_toward(verts, f, (0.0, 0.0, 1.0)))
                colz.append("wk_bleach" if q % 2 == 0 else "wk_bleach_b")
                if WIN[0] - 1e-6 <= xd[i] and xd[i + 1] <= WIN[1] + 1e-6:
                    faces.append(face_toward(verts, f, (0.0, 0.0, -1.0)))
                    colz.append("wk_plank_dark")
        # broken plank ends hang down a little: small splinter edge strips on the hole sides
        m.add((verts, faces, colz), label="main_deck")

        # lower (hold) deck
        xl = [-14.0, -9.0, -4.0, 1.0, 6.0, 11.0, 15.0]
        lc = 8
        verts, faces, colz = [], [], []
        grid = []
        for x in xl:
            s = (Z_LOW - keel_z(x)) / (rail_z(x) - keel_z(x))
            w = half_w(x) * g_shape(s) - THICK - 0.05
            grid.append([len(verts) + q for q in range(lc + 1)])
            for q in range(lc + 1):
                verts.append((x, w * (-1.0 + 2.0 * q / lc), Z_LOW))
        for i in range(len(xl) - 1):
            for q in range(lc):
                f = (grid[i][q], grid[i + 1][q], grid[i + 1][q + 1], grid[i][q + 1])
                faces.append(face_toward(verts, f, (0.0, 0.0, 1.0)))
                colz.append("wk_plank" if q % 2 == 0 else "wk_plank_dark")
        m.add((verts, faces, colz), label="hold_floor")

        # ribs (frames) inside the hold, both sides
        for x in (-11.0, -6.0, -1.0, 4.0, 9.0):
            for side in (-1, 1):
                path = []
                for s in (0.30, 0.47, 0.64, 0.84):
                    b = base_pt(x, s, side)
                    n = base_normal(x, s, side)
                    path.append(P._v_sub(b, P._v_scale(n, THICK + 0.18)))
                m.add(P.sweep(path, [(-0.18, -0.22), (0.18, -0.22), (0.18, 0.22), (-0.18, 0.22)], "wk_plank_b",
                              ref=(1.0, 0.0, 0.0)), label="rib")
        # closed treasure chest on the hold floor (red wood, gold bands)
        cx, cy = 1.5, -2.0
        m.add(PP.rbox(2.4, 1.5, 1.15, "wk_chest", ch=0.1), loc=(cx, cy, Z_LOW + 0.575), label="chest_body")
        lid = [(0.75 * math.cos(math.radians(a)), 0.55 * math.sin(math.radians(a))) for a in range(0, 181, 30)]
        m.add(P.prism([(x_, y_) for x_, y_ in lid], [(-1.2, 1.0), (1.2, 1.0)], "wk_chest"),
              loc=(cx, cy, Z_LOW + 1.15), rot=(90.0, 0.0, 90.0), label="chest_lid")
        for dx in (-0.8, 0.8):
            m.add(P.box(0.16, 1.58, 1.2, "gold"), loc=(cx + dx, cy, Z_LOW + 0.6), label="chest_band")
            band = [(0.79 * math.cos(math.radians(a)), 0.59 * math.sin(math.radians(a))) for a in range(0, 181, 30)]
            m.add(P.prism(band, [(-0.08, 1.0), (0.08, 1.0)], "gold"), loc=(cx + dx, cy, Z_LOW + 1.15),
                  rot=(90.0, 0.0, 90.0), label="chest_lidband")
        m.add(P.box(0.4, 0.12, 0.45, "gold"), loc=(cx, cy - 0.78, Z_LOW + 1.1), label="chest_lock")
        # cargo hatch on the main deck
        hx = -9.0
        m.add(PP.rbox(3.2, 3.2, 0.55, "wk_plank_b", ch=0.12), loc=(hx, 1.2, deck_z(hx) + 0.2), label="hatch")
        m.add(P.box(2.4, 2.4, 0.1, "wk_plank_dark"), loc=(hx, 1.2, deck_z(hx) + 0.5), label="hatch_top")
        return m

    # ---- masts, sail, rigging (ship-space object; world-hanging bits converted with w2s)
    def build_mast(self):
        m = P.Mesh(PART_IDS[2])
        rng = random.Random(5)
        dz = deck_z(MAST_X)
        m.add(broken_post(0.78, 0.62, 13.0, 8, 1.1, "wk_bleach", rng), loc=(MAST_X, 0.0, dz - 0.3), label="mainmast")
        for hz in (4.0, 8.5):
            m.add(P.lathe([(0.7, -0.2), (0.74, 0.0), (0.7, 0.2)], 8, "wk_iron", closed=False, exact=True),
                  loc=(MAST_X, 0.0, dz + hz), label="mast_band")
        yard_z = dz + 10.6
        m.add(P.lathe([(0.18, -6.6), (0.32, -5.0), (0.32, 5.0), (0.18, 6.6)], 6, "wk_bleach", exact=True),
              loc=(MAST_X + 0.55, 0.0, yard_z), rot=(90.0, 0.0, 0.0), label="yard")
        fz = deck_z(FORE_X)
        m.add(broken_post(0.6, 0.5, 4.8, 8, 0.8, "wk_bleach_b", rng), loc=(FORE_X, 0.0, fz - 0.3), label="foremast")
        # bowsprit (snapped)
        bow_top = (31.6, 0.0, rail_z(31.0) + 0.9)
        m.add(broken_post(0.42, 0.34, 5.2, 6, 0.6, "wk_bleach_b", rng), loc=(bow_top[0] - 1.2, 0.0, bow_top[2] - 0.6),
              rot=(0.0, 62.0, 0.0), label="bowsprit")
        # shrouds + ratlines
        top = (MAST_X, 0.0, dz + 9.6)
        for side in (-1, 1):
            feet = []
            for dx in (-2.2, 0.0, 2.2):
                x = MAST_X + dx
                b = base_pt(x, 1.0, side)
                foot = (x, b[1] - side * 0.2, b[2] + 0.2)
                feet.append(foot)
                m.add(rope([P._v_add(top, (dx * 0.1, side * 0.5, 0.0)), foot], 0.09), label="shroud")
            for t in (0.3, 0.55):
                a = P._v_add(P._v_scale(feet[0], 1 - t), P._v_scale(top, t))
                c = P._v_add(P._v_scale(feet[2], 1 - t), P._v_scale(top, t))
                m.add(rope([a, c], 0.06), label="ratline")

        # torn patched sail hanging straight down (world gravity) from the yard
        w2s = self.w2s
        ya, yb = self.s2w((MAST_X + 0.85, -5.6, yard_z - 0.2)), self.s2w((MAST_X + 0.85, 5.6, yard_z - 0.2))
        fwd = P._apply(self.R, (1.0, 0.0, 0.0))
        nu, nv, drop = 7, 6, 7.4
        rows = []
        for r in range(nv):
            v = r / (nv - 1.0)
            row = []
            for c in range(nu):
                u = c / (nu - 1.0)
                p = P._v_add(P._v_scale(ya, 1 - u), P._v_scale(yb, u))
                bill = 1.25 * math.sin(math.pi * u) * math.sin(math.pi * min(v * 0.9, 1.0))
                sag = drop * v + (rng.uniform(-0.7, 0.5) if r == nv - 1 else 0.0)
                p = (p[0] + fwd[0] * bill, p[1] + fwd[1] * bill, p[2] - sag)
                row.append(w2s(p))
            rows.append(row)
        tears = {(nv - 2, 0), (nv - 2, 1), (nv - 3, 0), (nv - 2, 4)}
        m.add(sheet(rows, "wk_canvas", offset=0.06, skip=lambda r, c: (r, c) in tears), label="sail")
        # patches (both faces): small quads lifted off the sail
        for (r, c, zone) in ((1, 2, "wk_patch_coral"), (3, 4, "wk_patch_mint"), (2, 5, "wk_patch_coral")):
            q = [rows[r][c], rows[r][c + 1], rows[r + 1][c + 1], rows[r + 1][c]]
            ctr = tuple(sum(p[d] for p in q) / 4.0 for d in range(3))
            n = P._norm(P._cross(P._v_sub(q[1], q[0]), P._v_sub(q[3], q[0])))
            pts = [P._v_add(P._v_add(P._v_scale(p, 0.62), P._v_scale(ctr, 0.38)), P._v_scale(n, -0.03)) for p in q]
            back = [P._v_add(p, P._v_scale(n, 0.12)) for p in pts]
            m.add(([*pts, *back], [(0, 3, 2, 1), (4, 5, 6, 7)], [zone, zone]), label="patch")
        # slack ropes hanging from the yard ends and over the starboard rail
        for end, length in ((ya, 6.0), (yb, 4.5)):
            p0 = end
            path = [w2s(p0)]
            for t in range(1, 5):
                path.append(w2s((p0[0] + 0.3 * math.sin(t), p0[1] + 0.2 * t, p0[2] - length * t / 4.0)))
            m.add(rope(path, 0.08), label="slack_rope")
        rail_pt = base_pt(-2.0, 1.0, -1)
        rw = self.s2w(rail_pt)
        path = [w2s(self.s2w((MAST_X, 0.0, dz + 7.0))), rail_pt,
                w2s((rw[0] - 0.8, rw[1] - 0.6, rw[2] - 2.5)), w2s((rw[0] - 1.0, rw[1] - 1.0, rw[2] - 5.0))]
        m.add(rope(path, 0.1), label="rail_rope")
        # rope coil on the main deck
        cxs = -16.0
        m.add(PP.torus(0.75, 0.17, 10, 4, "wk_rope"), loc=(cxs, -2.5, deck_z(cxs) + 0.17), label="coil")
        m.add(PP.torus(0.5, 0.15, 8, 4, "wk_rope"), loc=(cxs, -2.5, deck_z(cxs) + 0.45), label="coil2")

        # broken top mast + crow's nest lying on the sand (world space)
        a, b = (21.0, -15.5, 0.5), (33.5, -21.0, 0.62)
        d = P._norm(P._v_sub(b, a))
        L = math.dist(a, b)
        post = broken_post(0.55, 0.45, L, 8, 0.9, "wk_bleach", rng)
        post = place(post, rot=align_rot(d))
        post = transform_prim(post, lambda p: w2s(P._v_add(p, a)))
        m.add(post, label="fallen_mast")
        nest = P.lathe([(0.95, 0.0), (1.3, 0.25), (1.38, 1.05), (1.2, 1.05), (1.12, 0.3)], 9, "wk_bleach_b",
                       closed=True, exact=True)
        nest_loc = P._v_add(a, P._v_scale(d, L * 0.72))
        nest = place(nest, rot=(0.0, 0.0, 0.0))
        nest = transform_prim(nest, lambda p: P._v_add(P._apply(P._rot_matrix(*align_rot(d)), p), nest_loc))
        nest = transform_prim(nest, lambda p: w2s((p[0], p[1], p[2] + 0.1)))
        m.add(nest, label="crows_nest")
        return m

    # ---- cargo on the sand (world space, identity object)
    def build_cargo(self, hull_world_bb):
        m = P.Mesh(PART_IDS[3])
        rng = random.Random(41)
        ymin = hull_world_bb[0][1]
        front = ymin - 1.2
        crates = [((-4.0, front - 1.5), 2.3, 18.0), ((-1.0, front - 3.6), 1.8, -25.0), ((6.5, front - 1.2), 2.0, 40.0)]
        for (x, y), s, yaw in crates:
            body = PP.rbox(s, s, s * 0.9, "crate_pine", ch=0.12)
            m.add(body, loc=(x, y, s * 0.45), rot=(0, 0, yaw), label="crate")
            for cx_, cy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                post = P.box(0.22, 0.22, s * 0.9, "crate_walnut")
                px, py = cx_ * (s / 2 - 0.06), cy_ * (s / 2 - 0.06)
                ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                m.add(post, loc=(x + px * ca - py * sa, y + px * sa + py * ca, s * 0.45), rot=(0, 0, yaw),
                      label="crate_post")
        prof = [(0.82, 0.0), (0.92, 0.18), (0.95, 0.34), (1.06, 0.9), (1.06, 1.3), (0.95, 1.86), (0.92, 2.02),
                (0.82, 2.2)]

        def bcol(b, k):
            return "wk_iron" if b in (0, 1, 5, 6) else "wk_barrel"
        barrels = [((2.0, front - 1.0, 0.0), (0, 0, 0)), ((10.0, front - 3.0, 1.0), (90.0, 0.0, 30.0)),
                   ((-7.5, front - 4.2, 0.0), (0, 0, 15.0))]
        for (x, y, lying), rot in barrels:
            z = 1.0 if lying else 0.0
            m.add(P.lathe(prof, 10, bcol, exact=True, cap_colors=("wk_barrel", "wk_barrel")),
                  loc=(x, y, z) if not lying else (x, y, 1.0), rot=rot if lying else (0, 0, rot[2]),
                  label="barrel")
        # golden crumb-coins spilled from the broken crate
        for k in range(5):
            m.add(P.disc(0.36, 0.1, 8, "gold"), loc=(2.0 + rng.uniform(-2.0, 2.5), front - 3.0 + rng.uniform(-1.5, 1.0),
                                                     0.05 + 0.02 * k), rot=(rng.uniform(-8, 8), rng.uniform(-8, 8), 0),
                  label="coin")
        # anchor half on the sand near the bow
        ax, ay = 24.0, ymin - 2.0
        an = P.Mesh("_anchor")
        an.add(P.box(0.32, 0.32, 4.2, "wk_iron"), loc=(0, 0, 2.1))
        arc = [(2.0 * math.cos(math.radians(a)), 0.0, 1.9 + 1.9 * math.sin(math.radians(a))) for a in
               range(200, 341, 28)]
        an.add(P.sweep(arc, [(-0.18, -0.16), (0.18, -0.16), (0.18, 0.16), (-0.18, 0.16)], "wk_iron",
                       ref=(0.0, 1.0, 0.0)))
        for sx in (-1, 1):
            an.add(P.prism([(0, 0), (0.7 * sx, -0.25), (0.25 * sx, 0.55)], [(-0.12, 1.0), (0.12, 1.0)], "wk_iron"),
                   loc=(sx * 1.8, 0.0, 1.15), rot=(90.0, 0.0, 0.0))
        an.add(P.box(3.0, 0.3, 0.3, "wk_bleach_b"), loc=(0, 0, 3.7), rot=(0, 0, 90))
        an.add(PP.torus(0.45, 0.1, 8, 4, "wk_iron"), loc=(0, 0, 4.55), rot=(90, 0, 0))
        m.add(an, loc=(ax, ay, 0.35), rot=(0.0, 72.0, 25.0), label="anchor")
        # loose planks
        for (x, y, yaw, ln) in ((-11.0, front - 2.0, 30.0, 4.2), (13.5, front - 1.2, -15.0, 3.4),
                                (4.0, front - 5.2, 70.0, 3.0)):
            m.add(PP.rbox(ln, 0.7, 0.18, "wk_plank", ch=0.05), loc=(x, y, 0.09), rot=(0, rng.uniform(-3, 3), yaw),
                  label="plank")
        return m


def collision_boxes(hull_world_verts, n=6, mast_world=None):
    xs = [v[0] for v in hull_world_verts]
    x0, x1 = min(xs), max(xs)
    boxes = []
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        sl = [v for v in hull_world_verts if a - 0.01 <= v[0] <= b + 0.01]
        lo = [min(v[d] for v in sl) for d in range(3)]
        hi = [max(v[d] for v in sl) for d in range(3)]
        lo[0], hi[0] = a, b
        inset = 0.25
        lo = [lo[0], lo[1] + inset, lo[2]]
        hi = [hi[0], hi[1] - inset, hi[2] - inset]
        boxes.append({"name": "%s_COL%d" % (WRECK_ID, k + 1),
                      "center": [round((lo[d] + hi[d]) / 2.0, 3) for d in range(3)],
                      "size": [round(hi[d] - lo[d], 3) for d in range(3)]})
    if mast_world:
        lo, hi = mast_world
        boxes.append({"name": "%s_COL%d" % (WRECK_ID, n + 1),
                      "center": [round((lo[d] + hi[d]) / 2.0, 3) for d in range(3)],
                      "size": [round(hi[d] - lo[d], 3) for d in range(3)]})
    return boxes


# =============================================================== sign

SIGN_W, SIGN_PANEL_H, SIGN_PANEL_Z0 = 9.4, 3.9, 2.6
SIGN_POST_X = 4.35


def build_sign():
    m = P.Mesh(SIGN_ID)
    rng = random.Random(3)
    # two chunky posts, slightly leaning, pointed tops
    for sx in (-1, 1):
        m.add(PP.rbox(0.62, 0.62, 7.4, "sign_wood", ch=0.12), loc=(sx * SIGN_POST_X, 0.25, 3.7),
              rot=(rng.uniform(-1.5, 1.5), sx * 1.2, 0.0), label="post")
        m.add(P.lathe([(0.36, 0.0), (0.0, 0.5)], 4, "sign_wood", start=45.0, exact=True),
              loc=(sx * SIGN_POST_X, 0.25, 7.38), label="post_cap")
    # board: painted front panel (single front quad gets the letter texture) + chunky frame
    zc = SIGN_PANEL_Z0 + SIGN_PANEL_H / 2.0
    m.add(P.box(SIGN_W, 0.3, SIGN_PANEL_H, ["sign_wood", "sign_wood", "sign_panel", "sign_wood", "sign_wood",
                                            "sign_wood"]), loc=(0.0, 0.0, zc), label="panel")
    fr = 0.42
    m.add(PP.rbox(SIGN_W + 2 * fr, 0.55, fr, "sign_wood", ch=0.1), loc=(0.0, 0.02, SIGN_PANEL_Z0 + SIGN_PANEL_H + fr / 2),
          label="frame_top")
    m.add(PP.rbox(SIGN_W + 2 * fr, 0.55, fr, "sign_wood", ch=0.1), loc=(0.0, 0.02, SIGN_PANEL_Z0 - fr / 2),
          label="frame_bottom")
    for sx in (-1, 1):
        m.add(PP.rbox(fr, 0.55, SIGN_PANEL_H, "sign_wood", ch=0.1), loc=(sx * (SIGN_W / 2 + fr / 2), 0.02, zc),
              label="frame_side")
    # brass nails on the frame + a coral starfish and a rope wrap on the left post
    for sx in (-1, 1):
        for sz in (SIGN_PANEL_Z0 - fr / 2, SIGN_PANEL_Z0 + SIGN_PANEL_H + fr / 2):
            m.add(P.lathe([(0.11, 0.0), (0.1, 0.05), (0.0, 0.08)], 6, "gold", exact=True),
                  loc=(sx * (SIGN_W / 2 + fr / 2), -0.26, sz), rot=(90.0, 0.0, 0.0), label="nail")
    m.add(PP.puffy_star(0.55, 0.22, "wk_patch_coral", inner=0.45), loc=(SIGN_W / 2 + 0.12, -0.3, 1.2),
          rot=(90.0, 0.0, 12.0), label="starfish")
    m.add(PP.torus(0.42, 0.08, 8, 3, "wk_rope"), loc=(-SIGN_POST_X, 0.25, 1.6), label="rope_wrap")
    m.add(PP.torus(0.42, 0.08, 8, 3, "wk_rope"), loc=(-SIGN_POST_X, 0.25, 1.85), label="rope_wrap2")
    return m


# =============================================================== validation

def measure(mesh):
    bb_min, bb_max = mesh.bbox()
    return mesh.tris, [round(bb_max[d] - bb_min[d], 3) for d in range(3)], bb_min, bb_max


def build_all():
    ship = Ship()
    hull = ship.build_hull()
    ship.fit_transform(hull)
    world_hull = [ship.s2w(v) for v in hull.verts]
    xs, ys, zs = zip(*world_hull)
    hull_bb = ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))
    deck = ship.build_deck()
    mast = ship.build_mast()
    cargo = ship.build_cargo(hull_bb)
    mast_bottom = ship.s2w((MAST_X, 0.0, deck_z(MAST_X)))
    mast_top = ship.s2w((MAST_X, 0.0, deck_z(MAST_X) + 12.5))
    mlo = [min(mast_bottom[d], mast_top[d]) - 0.7 for d in range(3)]
    mhi = [max(mast_bottom[d], mast_top[d]) + 0.7 for d in range(3)]
    boxes = collision_boxes(world_hull, 6, (mlo, mhi))
    return ship, {"shipwreck_v1_hull": hull, "shipwreck_v1_deck": deck, "shipwreck_v1_mast": mast,
                  "shipwreck_v1_cargo": cargo}, boxes


def world_mesh(ship, pid, mesh):
    if pid == "shipwreck_v1_cargo":
        return mesh
    w = P.Mesh(pid)
    w.verts = [ship.s2w(v) for v in mesh.verts]
    w.faces, w.colors = mesh.faces, mesh.colors
    return w


def report_rows(ship, parts, sign):
    rows = []
    total = 0
    for pid in PART_IDS:
        wm = world_mesh(ship, pid, parts[pid])
        tris, size, lo, hi = measure(wm)
        total += tris
        issues = ["over budget (%d > %d)" % (tris, BUDGET[pid])] if tris > BUDGET[pid] else []
        rows.append({"id": pid, "tris": tris, "budget": BUDGET[pid], "size": size,
                     "center": [round((lo[d] + hi[d]) / 2, 3) for d in range(3)],
                     "min_z": round(lo[2], 3), "ok": not issues, "issues": issues, "notes": []})
    tris, size, lo, hi = measure(sign)
    issues = []
    if tris > SIGN_BUDGET:
        issues.append("over budget (%d > %d)" % (tris, SIGN_BUDGET))
    if not 9.5 <= size[0] <= 10.6:
        issues.append("sign width %.2f outside 9.5-10.6" % size[0])
    if abs(lo[2]) > 0.01:
        issues.append("sign base not at z 0")
    rows.append({"id": SIGN_ID, "tris": tris, "budget": SIGN_BUDGET, "size": size,
                 "center": [round((lo[d] + hi[d]) / 2, 3) for d in range(3)], "min_z": round(lo[2], 3),
                 "ok": not issues, "issues": issues, "notes": []})
    return rows, total


def print_rows(rows, total, title, lod=None):
    print("")
    print("=" * 100)
    print(title)
    print("-" * 100)
    failed = []
    for r in rows:
        status = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
        print("%-22s %6d tris (budget %5d)  LOD1 %5s  size %6.2f %6.2f %6.2f  %s" % (
            r["id"], r["tris"], r["budget"], r.get("lod1_tris", "-"), r["size"][0], r["size"][1], r["size"][2],
            status))
        if not r["ok"]:
            failed.append(r["id"])
    ok_total = total <= TOTAL_BUDGET
    print("-" * 100)
    print("wreck total %d tris (budget %d) %s%s" % (total, TOTAL_BUDGET, "OK" if ok_total else "FAIL",
                                                    "" if lod is None else ", LOD1 total %d (<= %d)" % (lod, LOD1_TOTAL)))
    print("=" * 100, flush=True)
    if not ok_total:
        failed.append("total")
    return failed


# =============================================================== Blender stage (shared helpers, also used by
# build_beach_props.py)

def enable_gpu():
    import bpy as _bpy
    scene = _bpy.context.scene
    try:
        prefs = _bpy.context.preferences.addons["cycles"].preferences
    except (KeyError, AttributeError):
        return "CPU"
    for dev in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
        except (TypeError, AttributeError):
            continue
        gpus = [d for d in prefs.devices if d.type != "CPU"]
        if gpus:
            for d in prefs.devices:
                d.use = d.type != "CPU"
            scene.cycles.device = "GPU"
            return dev
    scene.cycles.device = "CPU"
    return "CPU"


def make_object_raw(mesh_data, collection):
    """pbr_bake.make_object without the island re-orientation (open shells here are wound by construction)."""
    import bpy as _bpy
    zones = []
    for c in mesh_data.colors:
        if c not in zones:
            zones.append(c)
    me = _bpy.data.meshes.new(mesh_data.name)
    me.from_pydata(mesh_data.verts, [], mesh_data.faces)
    me.polygons.foreach_set("material_index", [zones.index(c) for c in mesh_data.colors])
    me.validate(clean_customdata=False)
    me.update()
    for z in zones:
        mat = palette.ensure_pbr_material(z)
        if z in WOOD_ZONES:
            for node in mat.node_tree.nodes:
                if node.bl_idname == "ShaderNodeMapping":
                    node.inputs["Scale"].default_value = (1.0, 14.0, 14.0)   # grain runs along X (ship length)
        me.materials.append(mat)
    obj = _bpy.data.objects.new(mesh_data.name, me)
    collection.objects.link(obj)
    return obj


def triangulate_raw(obj):
    import bmesh
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    me.update()


def make_lod_raw(obj, ratio):
    import pbr_bake
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = obj.name + "_LOD1"
    lod.data.name = obj.name + "_LOD1"
    for coll in obj.users_collection:
        coll.objects.link(lod)
    if ratio < 0.999:
        mod = lod.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(ratio, 0.02)
        try:
            mod.use_collapse_triangulate = True
        except AttributeError:
            pass
        pbr_bake.apply_modifiers(lod)
    triangulate_raw(lod)
    pbr_bake.shade(lod)
    return lod


def prep_object(mesh_data, coll, budget, matrix=None, sharp=38.0):
    import pbr_bake
    obj = make_object_raw(mesh_data, coll)
    if matrix is not None:
        obj.matrix_world = matrix
    raw = pbr_bake.tri_count(obj)
    triangulate_raw(obj)
    pbr_bake.decimate_to(obj, budget)
    triangulate_raw(obj)
    pbr_bake.shade(obj, sharp_deg=sharp)
    return obj, raw


def uv_pack(objs, margin=0.005):
    import bpy as _bpy
    vl = _bpy.context.view_layer
    if _bpy.context.object and _bpy.context.object.mode != "OBJECT":
        _bpy.ops.object.mode_set(mode="OBJECT")
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    _bpy.ops.object.mode_set(mode="EDIT")
    _bpy.ops.mesh.select_all(action="SELECT")
    try:
        _bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin, area_weight=0.0,
                                  correct_aspect=True, scale_to_bounds=False)
    except TypeError:
        _bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin)
    _bpy.ops.object.mode_set(mode="OBJECT")


def bake_set(objs, set_name, size, folder, samples, ao=0.45, thick=0.3, bevel=0.035, uv_hook=None, margin=8):
    """One shared PBR image set for several objects (multi-object Smart UV pack, then bake all selected)."""
    import bpy as _bpy
    import pbr_bake
    scene = _bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=False)
    dev = enable_gpu()
    uv_pack(objs)
    if uv_hook:
        uv_hook(objs)
    mats = []
    for o in objs:
        for s in o.material_slots:
            if s.material and s.material not in mats:
                mats.append(s.material)
    for mat in mats:
        nodes = mat.node_tree.nodes
        if "CSH_AO" in nodes:
            nodes["CSH_AO"].inputs["Distance"].default_value = ao
        if "CSH_THICK" in nodes:
            nodes["CSH_THICK"].inputs["Distance"].default_value = thick
        if "CSH_BEVEL" in nodes:
            nodes["CSH_BEVEL"].inputs["Radius"].default_value = bevel
    try:
        scene.cycles.use_denoising = False
    except AttributeError:
        pass
    scene.render.bake.margin = margin
    try:
        scene.render.bake.margin_type = "EXTEND"
    except (AttributeError, TypeError):
        pass
    os.makedirs(folder, exist_ok=True)
    paths, images = {}, {}
    vl = _bpy.context.view_layer
    t0 = time.time()
    for map_name in pbr_bake.MAPS:
        non_color = map_name != "Color"
        fill = (0.5, 0.5, 1.0, 1.0) if map_name == "Normal" else (0.0, 0.0, 0.0, 1.0)
        img = pbr_bake._new_image("%s_%s" % (set_name, map_name), size, non_color, fill)
        for mat in mats:
            pbr_bake._prepare_bake_nodes(mat, img)
            pbr_bake._route_emission(mat, None if map_name == "Normal" else map_name)
        scene.cycles.samples = {"Color": samples, "Roughness": samples, "Normal": 4, "Metalness": 1}[map_name]
        for o in vl.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        vl.objects.active = objs[0]
        if map_name == "Normal":
            scene.render.bake.normal_space = "TANGENT"
            _bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=margin, use_clear=True)
        else:
            _bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True)
        path = os.path.join(folder, "%s_%s.png" % (set_name, map_name))
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        img.filepath = path
        paths[map_name] = path
        images[map_name] = img
        print("[bake] %s %s (%s, %.0fs)" % (set_name, map_name, dev, time.time() - t0), flush=True)
    for mat in mats:
        pbr_bake._route_emission(mat, None)
    return paths, images


def finish_set(objs, set_name, paths):
    import pbr_bake
    mat = pbr_bake.final_material(set_name, paths)
    for o in objs:
        pbr_bake.use_single_material(o, mat)
    return mat


def apply_transform(obj):
    from mathutils import Matrix
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    obj.data.update()


def export_objs(objs, path):
    import bpy as _bpy
    import export_fbx
    vl = _bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    vl.objects.active = objs[0]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    export_fbx._export(path, 0.01, embed=False)
    print("[export] %s (%.1f KB)" % (path, os.path.getsize(path) / 1024.0), flush=True)
    return path


def bbox_world(obj):
    co = [obj.matrix_world @ v.co for v in obj.data.vertices]
    lo = [min(c[d] for c in co) for d in range(3)]
    hi = [max(c[d] for c in co) for d in range(3)]
    return lo, hi


def mat_from_ship(ship):
    from mathutils import Matrix
    R = ship.R
    m = Matrix(((R[0][0], R[0][1], R[0][2], ship.T[0]), (R[1][0], R[1][1], R[1][2], ship.T[1]),
                (R[2][0], R[2][1], R[2][2], ship.T[2]), (0.0, 0.0, 0.0, 1.0)))
    return m


def simple_mat(name, rgb, rough=0.8, metal=0.0, noise=None):
    import bpy as _bpy
    mat = _bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if noise:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = tuple(c * 0.9 for c in rgb) + (1.0,)
        ramp.color_ramp.elements[1].color = tuple(min(c * 1.06, 1.0) for c in rgb) + (1.0,)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = tuple(rgb) + (1.0,)
    return mat


def srgb_lin(h):
    return tuple(palette.srgb_to_linear(c) for c in palette.hex_to_srgb(h))


def render_setup(res=(1600, 1000), samples=64):
    import bpy as _bpy
    import pbr_bake
    scene = _bpy.context.scene
    engine = pbr_bake.set_engine(prefer_eevee=True)
    if engine == "CYCLES":
        scene.cycles.samples = samples
    else:
        try:
            scene.eevee.taa_render_samples = samples
        except AttributeError:
            pass
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    return scene


def beach_stage(scene, size=400.0, sea_y=None):
    """Sand ground (+ optional sea strip beyond sea_y), sun + fill, pale sky. Returns the stage collection."""
    import bpy as _bpy
    stage = _bpy.data.collections.new("_preview_stage")
    scene.collection.children.link(stage)
    me = _bpy.data.meshes.new("_sand")
    s = size
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(simple_mat("_sand_mat", srgb_lin("#E9D2A4"), 0.95, noise=0.35))
    g = _bpy.data.objects.new("_sand", me)
    g.location = (0, 0, -0.002)
    stage.objects.link(g)
    if sea_y is not None:
        me = _bpy.data.meshes.new("_sea")
        me.from_pydata([(-s, sea_y, 0), (s, sea_y, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(simple_mat("_sea_mat", srgb_lin("#4FB8C8"), 0.15))
        sea = _bpy.data.objects.new("_sea", me)
        sea.location = (0, 0, 0.03)
        stage.objects.link(sea)
    sun = _bpy.data.objects.new("_sun", _bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 3.6
    try:
        sun.data.angle = math.radians(5.0)
    except AttributeError:
        pass
    sun.rotation_euler = (math.radians(42), math.radians(-10), math.radians(-38))
    stage.objects.link(sun)
    fill = _bpy.data.objects.new("_fill", _bpy.data.lights.new("_fill", "SUN"))
    fill.data.energy = 0.8
    fill.rotation_euler = (math.radians(65), math.radians(20), math.radians(150))
    stage.objects.link(fill)
    world = scene.world or _bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.62, 0.78, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    return stage


def add_camera(stage, loc, target, lens=35.0):
    import bpy as _bpy
    import pbr_bake
    cam = _bpy.data.objects.new("_cam", _bpy.data.cameras.new("_cam"))
    cam.data.lens = lens
    cam.data.clip_end = 2000.0
    cam.location = loc
    stage.objects.link(cam)
    pbr_bake._look_at(cam, target)
    _bpy.context.scene.camera = cam
    return cam


def scale_marker(stage, loc, h=3.5):
    """Critter-height reference capsule (orange)."""
    import bpy as _bpy
    _bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.75, depth=h - 1.5, location=(loc[0], loc[1], 0.75 + (h - 1.5) / 2))
    c = _bpy.context.active_object
    _bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.75, location=(loc[0], loc[1], h - 0.75))
    s = _bpy.context.active_object
    _bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.75, location=(loc[0], loc[1], 0.75))
    s2 = _bpy.context.active_object
    mat = simple_mat("_marker_mat", srgb_lin("#FF8A3D"), 0.6)
    for o in (c, s, s2):
        o.data.materials.append(mat)
        for cl in list(o.users_collection):
            cl.objects.unlink(o)
        stage.objects.link(o)


# ---------------------------------------------------------------- sign texture: letters composited onto the bake

def _font():
    for f in FONT_CANDIDATES:
        if os.path.exists(f):
            return f
    return None


def render_text_mask(text, px_w, px_h, panel_w, panel_h, fill=0.86, tmp_dir=None):
    """Render `text` white-on-transparent with the Workbench engine; the camera covers the panel (non-uniform:
    panel_w -> px_w, panel_h -> px_h). Returns a numpy (px_h, px_w) alpha mask (row 0 = bottom)."""
    import bpy as _bpy
    import numpy as np
    scene = _bpy.context.scene
    saved_hide = {o.name: o.hide_render for o in scene.objects}
    saved_cam = scene.camera
    saved = (scene.render.engine, scene.render.resolution_x, scene.render.resolution_y,
             scene.render.film_transparent)
    for o in scene.objects:
        o.hide_render = True
    cu = _bpy.data.curves.new("_sign_text", "FONT")
    cu.body = text
    font = _font()
    if font:
        cu.font = _bpy.data.fonts.load(font, check_existing=True)
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_line = 0.92
    cu.space_character = 1.06
    ob = _bpy.data.objects.new("_sign_text", cu)
    scene.collection.objects.link(ob)
    _bpy.context.view_layer.update()
    lo = [min(c[d] for c in ob.bound_box) for d in range(2)]
    hi = [max(c[d] for c in ob.bound_box) for d in range(2)]
    dx, dy = hi[0] - lo[0], hi[1] - lo[1]
    s = min(fill * panel_w / dx, fill * panel_h / dy)
    k = (panel_w * px_h / float(px_w)) / panel_h          # vertical squash so panel_h fills the render height
    ob.scale = (s, s * k, 1.0)
    ob.location = (-(lo[0] + hi[0]) / 2.0 * s, -(lo[1] + hi[1]) / 2.0 * s * k, 0.0)
    mat = _bpy.data.materials.new("_text_mat")
    cu.materials.append(mat)
    cam = _bpy.data.objects.new("_text_cam", _bpy.data.cameras.new("_text_cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = panel_w
    cam.location = (0.0, 0.0, 10.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "FLAT"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (1.0, 1.0, 1.0)
    try:
        scene.display.render_aa = "16"
    except TypeError:
        pass
    scene.render.resolution_x, scene.render.resolution_y = px_w, px_h
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    path = os.path.join(tmp_dir or os.path.dirname(os.path.abspath(__file__)), "_sign_text_mask.png")
    scene.render.filepath = path
    _bpy.ops.render.render(write_still=True)
    img = _bpy.data.images.load(path, check_existing=False)
    px = np.empty(px_w * px_h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    mask = px.reshape(px_h, px_w, 4)[..., 3].copy()
    _bpy.data.images.remove(img)
    # restore
    _bpy.data.objects.remove(ob, do_unlink=True)
    _bpy.data.objects.remove(cam, do_unlink=True)
    for o in scene.objects:
        o.hide_render = saved_hide.get(o.name, False)
    scene.camera = saved_cam
    scene.render.engine, scene.render.resolution_x, scene.render.resolution_y, scene.render.film_transparent = saved
    scene.render.image_settings.color_mode = "RGB"
    try:
        os.remove(path)
    except OSError:
        pass
    return mask


def _dilate(mask, r):
    import numpy as np
    h, w = mask.shape
    out = mask.copy()
    pad = np.pad(mask, r)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy > r * r:
                continue
            out = np.maximum(out, pad[r + dy:r + dy + h, r + dx:r + dx + w])
    return out


def _shift(mask, dx, dy):
    """out[y, x] = mask[y - dy, x - dx] (row 0 = bottom: dy < 0 moves down)."""
    import numpy as np
    out = np.zeros_like(mask)
    h, w = mask.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = mask[ys, xs]
    return out


def paint_letters(images, size, text="COMING\nSOON!", fill_hex="#F0644E", line_hex="#1A1A2E", tmp_dir=None):
    """Composite the letters into the top half (v 0.5..1 = the panel front) of the Color + Roughness bakes."""
    import numpy as np
    pw, ph = size, size // 2
    a = render_text_mask(text, pw, ph, SIGN_W, SIGN_PANEL_H, tmp_dir=tmp_dir)
    scale = size / 1024.0
    outline = _dilate(a, max(2, int(round(10 * scale))))
    shadow = _shift(outline, int(round(9 * scale)), -int(round(9 * scale)))
    top_edge = np.clip(a - _shift(a, 0, -int(round(6 * scale))), 0.0, 1.0)  # pixels whose upper neighbour is empty

    col_img = images["Color"]
    px = np.empty(size * size * 4, dtype=np.float32)
    col_img.pixels.foreach_get(px)
    px = px.reshape(size, size, 4)
    region = px[size - ph:, :, :3]
    lum = region.mean(axis=2, keepdims=True)
    grain = 0.88 + 0.24 * (lum - lum.mean()) / max(float(lum.std()), 1e-4) * 0.25
    fill = np.array(palette.hex_to_srgb(fill_hex), dtype=np.float32)[None, None, :] * np.clip(grain, 0.8, 1.1)
    fill = fill + top_edge[..., None] * 0.16
    line = np.array(palette.hex_to_srgb(line_hex), dtype=np.float32)[None, None, :]
    rng = np.random.default_rng(9)
    chips = np.zeros_like(a)
    yy, xx = np.mgrid[0:ph, 0:pw]
    ys, xs = np.nonzero(a > 0.9)
    for _ in range(70):
        if len(ys) == 0:
            break
        k = rng.integers(len(ys))
        r = rng.uniform(1.5, 4.5) * scale * 1.4
        chips = np.maximum(chips, ((yy - ys[k]) ** 2 + (xx - xs[k]) ** 2 <= r * r).astype(np.float32))
    base = region.copy()
    out = base * (1.0 - 0.42 * shadow[..., None])
    out = out * (1.0 - outline[..., None]) + line * outline[..., None]
    paint = a[..., None] * (1.0 - 0.85 * chips[..., None])
    out = out * (1.0 - paint) + fill * paint
    px[size - ph:, :, :3] = np.clip(out, 0.0, 1.0)
    col_img.pixels.foreach_set(px.ravel())
    col_img.save()

    r_img = images["Roughness"]
    rp = np.empty(size * size * 4, dtype=np.float32)
    r_img.pixels.foreach_get(rp)
    rp = rp.reshape(size, size, 4)
    reg = rp[size - ph:, :, :3]
    m = np.maximum(outline, a)[..., None]
    rp[size - ph:, :, :3] = reg * (1.0 - m) + 0.42 * m
    r_img.pixels.foreach_set(rp.ravel())
    r_img.save()


def sign_uv_hook(objs):
    """Squash the Smart-UV islands into v 0..0.49 and give the panel front its own v 0.5..1 rectangle."""
    import bmesh
    obj = objs[0]
    slot = next(i for i, s in enumerate(obj.material_slots) if s.material and s.material.name == "CSHPBR_sign_panel")
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    for f in bm.faces:
        front = f.material_index == slot and f.normal.y < -0.9
        for lp in f.loops:
            if front:
                x, z = lp.vert.co.x, lp.vert.co.z
                lp[uv].uv = ((x + SIGN_W / 2.0) / SIGN_W, 0.5 + 0.5 * (z - SIGN_PANEL_Z0) / SIGN_PANEL_H)
            else:
                u, v = lp[uv].uv
                lp[uv].uv = (u, v * 0.49)
    bm.to_mesh(obj.data)
    bm.free()


# ---------------------------------------------------------------- main Blender run

def run_blender(args):
    import bpy as _bpy
    import pbr_bake
    from mathutils import Matrix

    out = os.path.abspath(args.out)
    root = os.path.join(out, "shipwreck")
    tex = os.path.join(root, "textures")
    os.makedirs(tex, exist_ok=True)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    t0 = time.time()

    ship, parts, boxes = build_all()
    sign_data = build_sign()
    rows, total = report_rows(ship, parts, sign_data)
    by_id = {r["id"]: r for r in rows}

    coll = _bpy.data.collections.new(WRECK_ID)
    scene.collection.children.link(coll)
    ship_m = mat_from_ship(ship)
    objs = {}
    for pid in PART_IDS:
        o, raw = prep_object(parts[pid], coll, BUDGET[pid], None if pid == "shipwreck_v1_cargo" else ship_m)
        objs[pid] = o
        by_id[pid]["notes"].append("raw %d" % raw)
    scoll = _bpy.data.collections.new(SIGN_ID)
    scene.collection.children.link(scoll)
    sign, raw = prep_object(sign_data, scoll, SIGN_BUDGET)
    by_id[SIGN_ID]["notes"].append("raw %d" % raw)

    maps = {}
    for set_name, ids in TEX_SETS.items():
        olist = [objs[i] for i in ids]
        paths, _imgs = bake_set(olist, set_name, args.map_size, tex, args.bake_samples, ao=0.5, thick=0.35,
                                bevel=0.04)
        finish_set(olist, set_name, paths)
        maps[set_name] = paths
    paths, imgs = bake_set([sign], SIGN_ID, args.map_size, tex, args.bake_samples, ao=0.3, thick=0.25, bevel=0.03,
                           uv_hook=sign_uv_hook)
    paint_letters(imgs, args.map_size, tmp_dir=tex)
    finish_set([sign], SIGN_ID, paths)
    maps[SIGN_ID] = paths

    # world transforms baked into the meshes, LODs, collision boxes
    for o in objs.values():
        apply_transform(o)
    lod_ratio = LOD1_TOTAL / float(sum(pbr_bake.tri_count(o) for o in objs.values())) * 0.97
    lods = {pid: make_lod_raw(o, lod_ratio) for pid, o in objs.items()}
    sign_lod = make_lod_raw(sign, SIGN_LOD1 / float(pbr_bake.tri_count(sign)))
    col_objs = []
    for b in boxes:
        me = _bpy.data.meshes.new(b["name"])
        hx, hy, hz = (s / 2.0 for s in b["size"])
        cx, cy, cz = b["center"]
        v = [(cx + sx * hx, cy + sy * hy, cz + sz * hz) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
        f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        me.from_pydata(v, [], f)
        me.update()
        co = _bpy.data.objects.new(b["name"], me)
        coll.objects.link(co)
        triangulate_raw(co)
        col_objs.append(co)

    lod_total = 0
    for pid, o in objs.items():
        r = by_id[pid]
        lo, hi = bbox_world(o)
        r["tris"] = pbr_bake.tri_count(o)
        r["lod1_tris"] = pbr_bake.tri_count(lods[pid])
        lod_total += r["lod1_tris"]
        r["size"] = [round(hi[d] - lo[d], 3) for d in range(3)]
        r["center"] = [round((lo[d] + hi[d]) / 2.0, 3) for d in range(3)]
        r["ok"] = r["tris"] <= BUDGET[pid]
    total = sum(by_id[p]["tris"] for p in PART_IDS)
    lo, hi = bbox_world(sign)
    by_id[SIGN_ID].update({"tris": pbr_bake.tri_count(sign), "lod1_tris": pbr_bake.tri_count(sign_lod),
                           "size": [round(hi[d] - lo[d], 3) for d in range(3)]})
    failed = print_rows(rows, total, "Shipwreck kit, PBR (Blender %s)" % _bpy.app.version_string, lod_total)
    if lod_total > LOD1_TOTAL:
        failed.append("lod1")

    blend_path = os.path.join(root, WRECK_ID + ".blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path, flush=True)

    written = []
    if not args.no_export:
        written.append(export_objs([objs[p] for p in PART_IDS] + col_objs, os.path.join(root, WRECK_ID + "_kit.fbx")))
        written.append(export_objs([lods[p] for p in PART_IDS], os.path.join(root, WRECK_ID + "_kit_LOD1.fbx")))
        written.append(export_objs([sign], os.path.join(root, SIGN_ID + ".fbx")))
        written.append(export_objs([sign_lod], os.path.join(root, SIGN_ID + "_LOD1.fbx")))

    preview = None
    if not args.no_previews:
        preview = render_preview(list(objs.values()), sign, os.path.join(out, "previews", WRECK_ID + ".png"))

    rel = lambda p: os.path.relpath(p, out).replace("\\", "/")  # noqa: E731
    report = {
        "blender": _bpy.app.version_string, "style": "stylized PBR cartoon wreck (clinker planks, painted trim)",
        "budgets": {"lod0_total": TOTAL_BUDGET, "lod1_total": LOD1_TOTAL, "parts": BUDGET, "sign": SIGN_BUDGET},
        "lod0_total": total, "lod1_total": lod_total,
        "studio": {
            "ground_line": "Blender z 0 = sand surface. Hull extends %.1f studs below it (buried). Cargo and sign "
                           "stand on z 0." % SINK,
            "front": "broken-open starboard side faces Blender -Y (Roblox +Z after the importer's -Z forward axis; "
                     "check the uploaded Model)",
            "collision": "COL boxes are axis-aligned, Transparency 1, CanCollide true, CanQuery false, "
                         "CollisionFidelity Box. Visual MeshParts CanCollide false (or Hull for cargo).",
        },
        "texture_sets": {k: [rel(p) for p in v.values()] for k, v in maps.items()},
        "collision_boxes_blender": boxes,
        "blend": rel(blend_path), "preview": rel(preview) if preview else None,
        "fbx_written": [rel(p) for p in written],
        "assets": rows,
        "seconds": round(time.time() - t0, 1),
    }
    report_path = os.path.join(root, WRECK_ID + "_report.json")
    with open(report_path, "w") as fh:
        json.dump(report, fh, indent=2)
    print("saved: %s" % report_path, flush=True)
    _ = Matrix
    return failed


def render_preview(parts, sign, path):
    import bpy as _bpy
    scene = render_setup((1800, 1050), 64)
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o not in parts and o is not sign
    stage = beach_stage(scene, 600.0, sea_y=34.0)
    sign.location = (-27.0, -26.0, 0.0)
    sign.rotation_euler = (0.0, 0.0, math.radians(-28.0))
    scale_marker(stage, (-21.0, -25.0))
    add_camera(stage, (-58.0, -88.0, 30.0), (-4.0, -4.0, 5.5), lens=32.0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    _bpy.ops.render.render(write_still=True)
    sign.location = (0, 0, 0)
    sign.rotation_euler = (0, 0, 0)
    print("saved preview: %s" % path, flush=True)
    return path


def run_dry(args):
    ship, parts, boxes = build_all()
    rows, total = report_rows(ship, parts, build_sign())
    failed = print_rows(rows, total, "Shipwreck kit (dry run, raw tris)")
    print("collision boxes:")
    for b in boxes:
        print("  %-20s centre %s size %s" % (b["name"], b["center"], b["size"]))
    print("hole:", {k: (round(a, 2), round(b, 2)) for k, (a, b) in ship.hole.items()})
    return failed


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build shipwreck_v1 + shipwreck_sign_v1.")
    p.add_argument("--out", help="output directory (assets/blender/out)")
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
            print("error: --out <dir> is required (pass it after '--')")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
