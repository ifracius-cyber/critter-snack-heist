"""Crumbton PARK SHOPS (owner: "Add robbable stores out on the park as well").

Three small robbable shops for the big grassy north/east park, each = an exterior mesh (floor, walls, roof, awning,
big shop sign with the name baked into the Color map, back-room door frame) + a separate interior kit mesh
(shelves / counters / display stands with modelled snack goods). No logos, no real brands.

    park_shop_picnic   Picnic Pantry          cottage, 28 x 24 footprint, mint shingle gable roof, gingham awning
    park_shop_popcorn  Pinecone Popcorn Hut   round striped hut, 18 wall diameter (21.6 with the pinecone roof)
    park_shop_juice    Berry Bramble Juice Bar kiosk 22 x 18, serving counter + walk-in gap, orange-slice sign
    <id>_interior      interior kit for each (same pivot as the shop, drop it in at the same CFrame)

Same pipeline as build_tree_grate.py / build_pickup_props.py: pure-Python mesh soup with palette zones ->
procedural layered materials (palette.ensure_pbr_material) -> Smart UV -> Cycles bake of Color / Normal / Roughness /
Metalness (pbr_bake.bake_maps) -> one <id>_PBR image material -> LOD1 -> FBX (export_fbx._export via
build_pickup_props._export_assets). Sign lettering: rendered in Blender from a Windows font to a transparent PNG,
mapped on the sign face through a temporary SignUV layer and mixed over the board colour before the bake, so the shop
name ends up in <id>_Color.png (the sign's UV island is scaled up x4 before packing so the letters stay crisp).

    blender --background --factory-startup --python build_park_shops.py -- --out <assets/blender/out>
    python build_park_shops.py --dry-run          (pure-Python raw tri counts / sizes / collision list; writes nothing)

Flags (after --): --only id,id  --no-previews  --no-export  --no-fail  --bake-samples N (32)  --map-size N (1024)

Outputs (<out> = assets/blender/out):
    <out>/park_shops.blend, <out>/park_shops_report.json (tris, sizes, door / floor / sign / collision in Roblox space)
    <out>/fbx/<id>/<id>.fbx, <id>_LOD1.fbx, <id>_{Color,Normal,Roughness,Metalness}.png
    <out>/previews/park_shop_<name>.png (exterior), park_shop_<name>_interior.png
    <out>/park_shops_signs/<id>_sign.png (the lettering art)

Conventions: 1 Blender unit = 1 stud, Z up, identity transforms. Pivot = footprint centre, ground (z = 0).
Front door faces Blender +Y = Roblox -Z (export_fbx: axis_forward -Z, axis_up Y => Roblox (x, y, z) = Blender
(x, z, -y)). Floor top (walkable) at 0.6. Doors 6 wide x 8 tall (a player fits, a small car does not).
Geometry winding is explicit (no island re-orientation): open sheets (sign face, floor planks, awning) keep the side
they were built for, the awning has a reversed under-sheet so it reads from below.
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
import build_pickup_props as PP  # noqa: E402  (torus / rbox helpers, FBX export loop)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

P.REALISTIC = True
P.SEG_MULT = 1.0

F = 0.6                     # walkable floor top
DOOR_W, DOOR_H = 6.0, 8.0   # front doorway clear opening
EXT_BUDGET, INT_BUDGET = 6000, 4000
SIGN_UV_SCALE = 4.0
FONT_PATHS = ["C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]

# --------------------------------------------------------------- palette zones (runtime only; palette.py untouched)
# name: (base hex, variation hex, roughness, metallic, pattern, pattern scale, bump)  -- see palette.PBR
EXTRA_PBR = {
    "ps_plaster":     ("#F4E7CF", "#E3D1B0", 0.85, 0.0, "noise", 2.5, 0.30),
    "ps_timber":      ("#6E4426", "#52311A", 0.60, 0.0, "wave", 2, 0.25),
    "ps_stone":       ("#BDB3A4", "#968C7F", 0.80, 0.0, "voronoi", 1.2, 0.60),
    "ps_roof_mint":   ("#6FB7A6", "#4F9585", 0.70, 0.0, "voronoi", 2.5, 0.40),
    "ps_roof_mint2":  ("#5EA693", "#468474", 0.70, 0.0, "voronoi", 2.5, 0.40),
    "ps_floor_a":     ("#C99862", "#A87B4A", 0.60, 0.0, "wave", 2, 0.15),
    "ps_floor_b":     ("#B4834E", "#93683A", 0.60, 0.0, "wave", 2, 0.15),
    "ps_glass":       ("#A6D3E2", "#7FB3C8", 0.10, 0.0, "smooth", 2, 0.00),
    "ps_trim_white":  ("#F7F3EA", "#E4DDCF", 0.50, 0.0, "noise", 4, 0.10),
    "ps_door_mint":   ("#7CC8B4", "#5EAA96", 0.50, 0.0, "wave", 3, 0.15),
    "ps_brass":       ("#E0AE4A", "#B8862E", 0.30, 1.0, "noise", 8, 0.03),
    "ps_flower_pink": ("#F27DA8", "#D85C8A", 0.50, 0.0, "noise", 10, 0.10),
    "ps_flower_yel":  ("#FFD54A", "#F0B830", 0.50, 0.0, "noise", 10, 0.10),
    "ps_leaf":        ("#5DAE4B", "#3F8A34", 0.55, 0.0, "noise", 8, 0.20),
    "ging_red":       ("#D8423C", "#B8312C", 0.85, 0.0, "wave", 30, 0.15),
    "ging_pink":      ("#EE9A90", "#D88078", 0.85, 0.0, "wave", 30, 0.15),
    "ging_white":     ("#FBF4EA", "#E8DFD2", 0.85, 0.0, "wave", 30, 0.15),
    "ps_wicker":      ("#C8955A", "#9C6E3C", 0.80, 0.0, "wave", 14, 0.50),
    "jam_red":        ("#B51F35", "#861426", 0.20, 0.0, "smooth", 6, 0.02),
    "honey_jar":      ("#E8A21E", "#C07C10", 0.20, 0.0, "smooth", 6, 0.02),
    "pie_crust":      ("#D9A05A", "#B07838", 0.65, 0.0, "noise", 14, 0.35),
    "paper_kraft":    ("#C9A274", "#A88052", 0.85, 0.0, "wave", 18, 0.20),
    "pop_red":        ("#D8403A", "#B82E2A", 0.45, 0.0, "noise", 3, 0.12),
    "pop_cream":      ("#FFF1D6", "#EFDDB8", 0.50, 0.0, "noise", 3, 0.12),
    "pop_butter":     ("#FFD860", "#E8B83A", 0.40, 0.0, "noise", 4, 0.10),
    "pine_a":         ("#8C5A30", "#6A4022", 0.70, 0.0, "wave", 6, 0.35),
    "pine_b":         ("#A56D3B", "#7E5028", 0.70, 0.0, "wave", 6, 0.35),
    "pine_tip":       ("#C99558", "#A87840", 0.70, 0.0, "wave", 6, 0.30),
    "popcorn":        ("#FFF4CC", "#F0D890", 0.75, 0.0, "voronoi", 12, 0.50),
    "juice_wall":     ("#B89BD8", "#9A7EC0", 0.70, 0.0, "wave", 2, 0.20),
    "juice_mint":     ("#8FD8BE", "#6DBEA2", 0.50, 0.0, "noise", 3, 0.12),
    "orange_rind":    ("#F58A1E", "#D86F10", 0.45, 0.0, "noise", 10, 0.20),
    "orange_flesh":   ("#FFB13B", "#FF9A20", 0.35, 0.0, "voronoi", 14, 0.30),
    "orange_pith":    ("#FFF0D2", "#F2DDB4", 0.60, 0.0, "noise", 8, 0.10),
    "berry_purple":   ("#5E2F7A", "#40205A", 0.25, 0.0, "smooth", 6, 0.05),
    "berry_red":      ("#D3264C", "#A81838", 0.25, 0.0, "smooth", 6, 0.05),
    "lime_green":     ("#8CCB3C", "#6AA82A", 0.40, 0.0, "noise", 10, 0.15),
    "juice_pink":     ("#FF6F91", "#E8507A", 0.15, 0.0, "smooth", 4, 0.02),
    "juice_green":    ("#A8DC4E", "#88BE34", 0.15, 0.0, "smooth", 4, 0.02),
    "juice_orange":   ("#FFA733", "#F08A18", 0.15, 0.0, "smooth", 4, 0.02),
    "juice_purple":   ("#9A4FC0", "#7A36A0", 0.15, 0.0, "smooth", 4, 0.02),
    "sign_picnic":    ("#FBF1DC", "#EFE0C2", 0.60, 0.0, "noise", 3, 0.05),
    "sign_popcorn":   ("#D8403A", "#C0302C", 0.50, 0.0, "noise", 3, 0.05),
    "sign_juice":     ("#EAF8EF", "#D3EEDD", 0.55, 0.0, "noise", 3, 0.05),
}
EXTRA_FEATURES = {
    "ps_plaster":    [("smudge", 0.8, "#E8D7B8", 0, 0.05, 0.45), ("pores", 6, "#C8B490", -1, 0.05, 0.25)],
    "ps_timber":     [("streaks", 3, "#8A5A34", 1, 0.10, 0.45), ("spots", 1.2, "#3E2412", -1, 0.05, 0.35)],
    "ps_stone":      [("pores", 8, "#6E665C", -1, 0.10, 0.45), ("smudge", 1.5, "#8A9A6A", 0, 0.10, 0.25)],
    "ps_roof_mint":  [("specks", 18, "#A8DCCE", 1, 0.05, 0.30), ("smudge", 1, "#3E7A6A", 0, 0.05, 0.30)],
    "ps_roof_mint2": [("specks", 18, "#A8DCCE", 1, 0.05, 0.30), ("smudge", 1, "#3E7A6A", 0, 0.05, 0.30)],
    "ps_floor_a":    [("spots", 1.4, "#6A4422", -1, 0.05, 0.40), ("streaks", 3, "#E0B880", 1, 0.10, 0.30)],
    "ps_floor_b":    [("spots", 1.4, "#5A3618", -1, 0.05, 0.40), ("streaks", 3, "#D0A06A", 1, 0.10, 0.30)],
    "ps_glass":      [("smudge", 2, "#E8F6FA", 0, 0.25, 0.55)],
    "ps_trim_white": [("smudge", 2, "#E2D8C6", 0, 0.08, 0.35)],
    "ps_door_mint":  [("streaks", 4, "#A8E2D2", 1, 0.08, 0.30)],
    "ps_brass":      list(getattr(palette, "_METAL_FEATURES", [])),
    "ps_leaf":       [("streaks", 10, "#8AD070", 1, -0.05, 0.40)],
    "ging_red":      [("streaks", 40, "#F06058", 1, 0.0, 0.25)],
    "ging_pink":     [("streaks", 40, "#F8B8B0", 1, 0.0, 0.25)],
    "ging_white":    [("streaks", 40, "#FFFFFF", 1, 0.0, 0.25)],
    "ps_wicker":     [("streaks", 10, "#E8B878", 1, 0.05, 0.50), ("pores", 30, "#6A4422", -1, 0.05, 0.30)],
    "jam_red":       [("smudge", 3, "#E04060", 0, 0.10, 0.40)],
    "honey_jar":     [("smudge", 3, "#FFC850", 0, 0.10, 0.40)],
    "pie_crust":     [("pores", 40, "#8A5A28", -1, 0.10, 0.40), ("specks", 50, "#F2D090", 1, -0.05, 0.30)],
    "paper_kraft":   [("streaks", 20, "#E0C090", 1, 0.05, 0.35)],
    "pop_red":       [("smudge", 2, "#E86058", 0, 0.08, 0.35)],
    "pop_cream":     [("smudge", 2, "#FFF8EA", 0, 0.08, 0.35)],
    "pine_a":        [("spots", 3, "#4A2C14", -1, 0.05, 0.40), ("streaks", 5, "#B07A48", 1, 0.08, 0.30)],
    "pine_b":        [("spots", 3, "#5A3618", -1, 0.05, 0.40), ("streaks", 5, "#C08A58", 1, 0.08, 0.30)],
    "pine_tip":      [("streaks", 5, "#E0B078", 1, 0.08, 0.30)],
    "popcorn":       [("pores", 20, "#E0C070", -1, 0.05, 0.40), ("specks", 30, "#FFFFFF", 1, -0.05, 0.30)],
    "juice_wall":    [("streaks", 2, "#CDB6E6", 1, 0.08, 0.35), ("spots", 1.2, "#7E62A6", -1, 0.05, 0.25)],
    "juice_mint":    [("smudge", 2, "#B6EAD6", 0, 0.08, 0.35)],
    "orange_rind":   [("pores", 30, "#C85A08", -1, 0.05, 0.40)],
    "orange_flesh":  [("specks", 30, "#FFE0A0", 1, -0.10, 0.40)],
    "lime_green":    [("pores", 30, "#5A8A1E", -1, 0.05, 0.40)],
    "berry_purple":  [("smudge", 4, "#8A50A8", 0, 0.10, 0.40)],
    "berry_red":     [("smudge", 4, "#F05070", 0, 0.10, 0.40)],
}
EXTRA_SSS = {"orange_flesh": ("#FFC860", 0.45), "juice_pink": ("#FF90B0", 0.5), "juice_orange": ("#FFC060", 0.5),
             "juice_green": ("#C8F070", 0.5), "juice_purple": ("#C080F0", 0.4), "jam_red": ("#FF4060", 0.5),
             "honey_jar": ("#FFB020", 0.6), "berry_red": ("#FF4060", 0.4), "popcorn": ("#FFF4D0", 0.35)}

SIGN_ZONES = {
    # zone: (lines [(text, rel size)], text hex, outline hex, face size (w, h) studs)
    "sign_picnic":  ([("PICNIC PANTRY", 1.0)], "#C8302C", "#4A2416", (15.0, 2.9)),
    "sign_popcorn": ([("PINECONE", 1.0), ("POPCORN", 1.0)], "#FFD84A", "#5A1410", (12.0, 3.6)),
    "sign_juice":   ([("BERRY BRAMBLE", 1.0), ("JUICE BAR", 0.78)], "#7A2E9E", "#2E1240", (15.6, 3.0)),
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


# =============================================================== geometry helpers (pure Python)

def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _nrm(a):
    ln = math.sqrt(sum(c * c for c in a)) or 1.0
    return tuple(c / ln for c in a)


def add_b(m, prim, o, ex, ey, ez, label=""):
    """Place a primitive with an explicit right-handed basis: v' = o + x*ex + y*ey + z*ez."""
    if isinstance(prim, P.Mesh):
        verts, faces, cols = prim.verts, prim.faces, prim.colors
    else:
        verts, faces, cols = prim
    nv = [(o[0] + v[0] * ex[0] + v[1] * ey[0] + v[2] * ez[0],
           o[1] + v[0] * ex[1] + v[1] * ey[1] + v[2] * ez[1],
           o[2] + v[0] * ex[2] + v[1] * ey[2] + v[2] * ez[2]) for v in verts]
    m.add((nv, faces, cols), label=label)


def B(m, x0, y0, z0, x1, y1, z1, col, label=""):
    """Axis-aligned box from bounds. col: name or [bottom, top, -Y, +Y, -X, +X]."""
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    m.add(P.box(x1 - x0, y1 - y0, z1 - z0, col), loc=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), label=label)


def hexa(m, c, col, label=""):
    """Deformed box from 8 corners in P.box order (bottom quad CCW from above, then top quad)."""
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
    cols = [P._col(col, i, 0) for i in range(6)]
    m.add((list(c), faces, cols), label=label)


def quad(m, p0, p1, p2, p3, col, label=""):
    """One face; normal = (p1 - p0) x (p2 - p0)."""
    m.add(([p0, p1, p2, p3], [(0, 1, 2, 3)], [col]), label=label)


class Frame:
    """Wall-local frame: u along the wall (ex), v outward (n), z up. ex x n = +Z (right-handed)."""

    def __init__(self, o, ex, n):
        self.o, self.ex, self.n = o, ex, n

    def p(self, u, v, z):
        return (self.o[0] + u * self.ex[0] + v * self.n[0], self.o[1] + u * self.ex[1] + v * self.n[1], z)

    def box(self, m, u0, v0, z0, u1, v1, z1, col, label=""):
        u0, u1 = min(u0, u1), max(u0, u1)
        v0, v1 = min(v0, v1), max(v0, v1)
        c = [self.p(u0, v0, z0), self.p(u1, v0, z0), self.p(u1, v1, z0), self.p(u0, v1, z0),
             self.p(u0, v0, z1), self.p(u1, v0, z1), self.p(u1, v1, z1), self.p(u0, v1, z1)]
        hexa(m, c, col, label)

    def place(self, m, prim, u, v, z, label=""):
        """Primitive local X -> along wall, local Y -> outward, local Z -> up."""
        add_b(m, prim, self.p(u, v, z), self.ex, self.n, (0.0, 0.0, 1.0), label)

    def disc_out(self, m, prim, u, v, z, label=""):
        """Lathe-style primitive (axis Z) with its axis pointing outward (n)."""
        ex = (-self.ex[0], -self.ex[1], 0.0)
        add_b(m, prim, self.p(u, v, z), ex, (0.0, 0.0, 1.0), (self.n[0], self.n[1], 0.0), label)


def front_frame(y, x0=0.0):
    return Frame((x0, y, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))


def back_frame(y, x0=0.0):
    return Frame((x0, y, 0.0), (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0))


def left_frame(x, y0=0.0):
    return Frame((x, y0, 0.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0))


def right_frame(x, y0=0.0):
    return Frame((x, y0, 0.0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0))


def radial_frame(phi_deg, r, inward=False):
    a = math.radians(phi_deg)
    c, s = math.cos(a), math.sin(a)
    if inward:
        return Frame((r * c, r * s, 0.0), (-s, c, 0.0), (-c, -s, 0.0))
    return Frame((r * c, r * s, 0.0), (s, -c, 0.0), (c, s, 0.0))


def arc_wall(m, r0, r1, z0, z1, a0, a1, seg, colfn, label="arc"):
    """Ring sector a0 -> a1 (degrees, CCW) as `seg` deformed boxes; colfn(k) -> zone."""
    for k in range(seg):
        t0 = math.radians(a0 + (a1 - a0) * k / seg)
        t1 = math.radians(a0 + (a1 - a0) * (k + 1) / seg)
        pts = [(r0 * math.cos(t0), r0 * math.sin(t0)), (r1 * math.cos(t0), r1 * math.sin(t0)),
               (r1 * math.cos(t1), r1 * math.sin(t1)), (r0 * math.cos(t1), r0 * math.sin(t1))]
        hexa(m, [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts], colfn(k), "%s%d" % (label, k))


def ball(r, col, n=6, rings=4):
    return P.lathe(P.sphere_profile(r, rings), n, col, exact=True)


def cyl(r, h, col, n=8, r_top=None):
    return P.lathe([(r, 0.0), (r if r_top is None else r_top, h)], n, col, exact=True)


def leaf(size, col):
    pts = [(0.0, -size), (size * 0.42, 0.0), (0.0, size), (-size * 0.42, 0.0)]
    return P.prism(pts, [(-0.04, 1.0), (0.04, 1.0)], col)


def scallop(w, h, t, col):
    """Hanging scallop in the XZ plane (local XY, extruded along Y)."""
    pts = [(-w / 2, 0.0)]
    for i in range(1, 6):
        a = math.pi * i / 6.0
        pts.append((-w / 2 * math.cos(a), -h * math.sin(a)))
    pts.append((w / 2, 0.0))
    return P.prism(pts, [(-t / 2, 1.0), (t / 2, 1.0)], col)


def strip_hidden(m, z_max):
    """Drop downward faces lying on the ground / floor (never visible)."""
    keep_f, keep_c = [], []
    for f, c in zip(m.faces, m.colors):
        vs = [m.verts[i] for i in f]
        if all(v[2] <= z_max + 0.005 for v in vs):
            a, b, d = vs[0], vs[1], vs[2]
            n = _cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]), (d[0] - a[0], d[1] - a[1], d[2] - a[2]))
            ln = math.sqrt(sum(x * x for x in n)) or 1.0
            if n[2] / ln < -0.9:
                continue
        keep_f.append(f)
        keep_c.append(c)
    m.faces, m.colors = keep_f, keep_c


def sign_face(m, x0, x1, z0, z1, y, zone):
    """Flat sign face (single quad) facing +Y at world y. The lettering is mapped on it in Blender."""
    quad(m, (x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0), zone, label="sign_face")


# =============================================================== goods (small props, pure Python)

def g_jar(m, x, y, z, col, r=0.32, h=0.7, lid="ps_brass"):
    m.add(cyl(r, h, col, 8), loc=(x, y, z))
    m.add(cyl(r * 1.05, 0.14, lid, 8), loc=(x, y, z + h))


def g_loaf(m, x, y, z, yaw=0.0):
    m.add(P.lathe([(0.0, 0.0), (0.42, 0.0), (0.46, 0.25), (0.32, 0.48), (0.0, 0.55)], 6, "bread", exact=True),
          loc=(x, y, z), rot=(0, 0, yaw), scale=(1.0, 1.9, 1.0))


def g_pie(m, x, y, z, r=0.55, filling="jam_red"):
    m.add(P.lathe([(r * 0.8, 0.0), (r, 0.22), (r * 0.86, 0.26), (0.0, 0.28)], 10,
                  ["pie_crust", "pie_crust", filling], exact=True), loc=(x, y, z))


def g_sandwich(m, x, y, z, yaw=0.0, s=0.55):
    tri = [(-s, -s * 0.6), (s, -s * 0.6), (0.0, s * 0.8)]
    m.add(P.prism(tri, [(0.0, 1.0), (0.12, 1.0), (0.2, 1.02), (0.32, 1.0)], ["bread", "lettuce", "bread"]),
          loc=(x, y, z), rot=(0, 0, yaw))


def g_basket(m, x, y, z, s=1.0, yaw=0.0):
    sub = P.Mesh("basket")
    sub.add(P.prism([(-0.5, -0.32), (0.5, -0.32), (0.5, 0.32), (-0.5, 0.32)], [(0.0, 0.85), (0.45, 1.0)],
                    "ps_wicker"))
    sub.add(P.box(0.92, 0.56, 0.06, "ging_red"), loc=(0, 0, 0.47))
    path = [(-0.42, 0.0, 0.45), (-0.36, 0.0, 0.72), (-0.15, 0.0, 0.88), (0.15, 0.0, 0.88), (0.36, 0.0, 0.72),
            (0.42, 0.0, 0.45)]
    sub.add(P.sweep(path, [(-0.04, -0.04), (0.04, -0.04), (0.04, 0.04), (-0.04, 0.04)], "ps_wicker"))
    m.add(sub, loc=(x, y, z), rot=(0, 0, yaw), scale=s)


def g_puff(m, x, y, z, r=0.17):
    m.add(ball(r, "popcorn", 5, 3), loc=(x, y, z))


def g_tub(m, x, y, z, r=0.36, h=0.8, puffs=3):
    m.add(P.lathe([(r * 0.78, 0.0), (r, h)], 10, lambda b, k: "pop_red" if k % 2 == 0 else "pop_cream",
                  cap_colors=(None, "popcorn"), exact=True), loc=(x, y, z))
    for i in range(puffs):
        a = 2 * math.pi * i / max(puffs, 1) + 0.4
        g_puff(m, x + 0.15 * math.cos(a), y + 0.15 * math.sin(a), z + h + 0.05, 0.16)


def g_bag(m, x, y, z, yaw=0.0):
    m.add(PP.rbox(0.55, 0.32, 0.8, "paper_kraft", 0.05), loc=(x, y, z + 0.4), rot=(0, 0, yaw))
    m.add(P.box(0.56, 0.33, 0.16, "pop_red"), loc=(x, y, z + 0.5), rot=(0, 0, yaw))


def g_bottle(m, x, y, z, col):
    m.add(P.lathe([(0.0, 0.0), (0.2, 0.0), (0.2, 0.55), (0.09, 0.75), (0.09, 0.88), (0.0, 0.88)], 8,
                  [col, col, col, "ps_glass", "ps_glass"], exact=True), loc=(x, y, z))
    m.add(cyl(0.1, 0.08, "ps_trim_white", 6), loc=(x, y, z + 0.88))


def g_pitcher(m, x, y, z, col):
    m.add(P.lathe([(0.0, 0.0), (0.3, 0.0), (0.34, 0.5), (0.3, 0.85), (0.0, 0.85)], 10,
                  [col, col, "ps_glass", "ps_glass"], exact=True), loc=(x, y, z))
    m.add(P.box(0.06, 0.12, 0.5, "ps_glass"), loc=(x + 0.36, y, z + 0.5))


def g_cup(m, x, y, z, col):
    m.add(P.lathe([(0.0, 0.0), (0.17, 0.0), (0.22, 0.55), (0.0, 0.55)], 8, [col, col, "ps_trim_white"],
                  exact=True), loc=(x, y, z))
    m.add(P.box(0.05, 0.05, 0.55, "pop_red"), loc=(x + 0.05, y, z + 0.75), rot=(0, 12, 0))


def g_fruit_pile(m, x0, y0, x1, y1, z, col, r, nx, ny, layers=2):
    for L in range(layers):
        inset = L * r * 0.9
        cnx, cny = max(nx - L, 1), max(ny - L, 1)
        for i in range(cnx):
            for j in range(cny):
                fx = x0 + inset + r + (x1 - x0 - 2 * inset - 2 * r) * (i / max(cnx - 1, 1) if cnx > 1 else 0.5)
                fy = y0 + inset + r + (y1 - y0 - 2 * inset - 2 * r) * (j / max(cny - 1, 1) if cny > 1 else 0.5)
                m.add(ball(r, col, *((5, 3) if r < 0.25 else (6, 4))), loc=(fx, fy, z + r + L * r * 1.4))


def shelf_unit(m, x0, y0, x1, y1, z_levels, top, col="wood", back="ps_timber", against="-Y"):
    """Open shelf: 2 end panels, back panel, boards whose top surfaces are at z_levels. against = wall side."""
    t = 0.18
    if against in ("-Y", "+Y"):
        B(m, x0, y0, F, x0 + t, y1, top, col)
        B(m, x1 - t, y0, F, x1, y1, top, col)
        by = (y0, y0 + 0.12) if against == "-Y" else (y1 - 0.12, y1)
        B(m, x0 + t, by[0], F, x1 - t, by[1], top, back)
        for z in z_levels:
            B(m, x0 + t, y0, z - 0.14, x1 - t, y1, z, col)
    else:
        B(m, x0, y0, F, x1, y0 + t, top, col)
        B(m, x0, y1 - t, F, x1, y1, top, col)
        bx = (x0, x0 + 0.12) if against == "-X" else (x1 - 0.12, x1)
        B(m, bx[0], y0 + t, F, bx[1], y1 - t, top, back)
        for z in z_levels:
            B(m, x0, y0 + t, z - 0.14, x1, y1 - t, z, col)


# =============================================================== collision bookkeeping

class Shop:
    def __init__(self, sid, title):
        self.id, self.title = sid, title
        self.ext = P.Mesh(sid)
        self.int = P.Mesh(sid + "_interior")
        self.coll = []        # (name, center bl xyz, size bl (sx, sy, sz), yaw deg)  -- exterior
        self.coll_int = []
        self.meta = {}

    def cbox(self, name, x0, y0, z0, x1, y1, z1, interior=False):
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        z0, z1 = min(z0, z1), max(z0, z1)
        (self.coll_int if interior else self.coll).append(
            (name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), 0.0, "Box"))

    def cbox_rot(self, name, c, size, yaw, shape="Box", interior=False):
        (self.coll_int if interior else self.coll).append((name, c, size, yaw, shape))


def rb(p):
    """Blender point -> Roblox model-local (x, y, z)."""
    return [round(p[0], 3), round(p[2], 3), round(-p[1], 3)]


def rb_size(s):
    return [round(s[0], 3), round(s[2], 3), round(s[1], 3)]


def coll_json(lst):
    out = []
    for name, c, s, yaw, shape in lst:
        e = {"name": name, "shape": shape, "center": rb(c), "size": rb_size(s)}
        if abs(yaw) > 1e-6:
            e["yawDeg"] = round(yaw, 3)
        out.append(e)
    return out


# =============================================================== 1. Picnic Pantry (cottage)

def build_picnic():
    s = Shop("park_shop_picnic", "Picnic Pantry")
    m = s.ext
    HX, HY, T, TOP, RIDGE = 14.0, 12.0, 0.8, 12.6, 21.0
    ix, iy = HX - T, HY - T
    dx = DOOR_W / 2

    # plinth + front step + floor planks (along Y)
    B(m, -HX - 0.2, -HY - 0.2, 0.0, HX + 0.2, HY + 0.2, F, ["ps_stone", "ps_floor_a", "ps_stone", "ps_stone",
                                                            "ps_stone", "ps_stone"], "plinth")
    B(m, -dx - 1.0, HY + 0.2, 0.0, dx + 1.0, HY + 1.6, 0.3, "ps_stone", "step")
    n = 22
    for i in range(n):
        x0 = -ix + 2 * ix * i / n
        x1 = -ix + 2 * ix * (i + 1) / n
        zf = F + 0.003
        quad(m, (x0, -iy, zf), (x1, -iy, zf), (x1, iy, zf), (x0, iy, zf), "ps_floor_a" if i % 2 else "ps_floor_b")

    # walls (cream plaster), door gap 6 x 8 centred on the front
    wall = "ps_plaster"
    B(m, -HX, -HY, F, -ix, HY, TOP, wall, "wall_L")
    B(m, ix, -HY, F, HX, HY, TOP, wall, "wall_R")
    B(m, -ix, -HY, F, ix, -iy, TOP, wall, "wall_B")
    B(m, -ix, iy, F, -dx, HY, TOP, wall, "wall_F1")
    B(m, dx, iy, F, ix, HY, TOP, wall, "wall_F2")
    B(m, -dx, iy, F + DOOR_H, dx, HY, TOP, wall, "lintel")
    for name, a, b_ in (("WallLeft", (-HX, -HY), (-ix, HY)), ("WallRight", (ix, -HY), (HX, HY)),
                        ("WallBack", (-ix, -HY), (ix, -iy)), ("WallFrontL", (-ix, iy), (-dx, HY)),
                        ("WallFrontR", (dx, iy), (ix, HY))):
        s.cbox(name, a[0], a[1], F, b_[0], b_[1], TOP)
    s.cbox("Lintel", -dx, iy, F + DOOR_H, dx, HY, TOP)
    s.cbox("Floor", -HX - 0.2, -HY - 0.2, 0.0, HX + 0.2, HY + 0.2, F)
    s.cbox("Step", -dx - 1.0, HY + 0.2, 0.0, dx + 1.0, HY + 1.6, 0.3)
    # ceiling (thin box, underside visible)
    B(m, -ix, -iy, TOP - 0.08, ix, iy, TOP, "ps_trim_white", "ceiling")

    # timber framing (front + sides), proud 0.12
    fr = front_frame(HY)
    tim = "ps_timber"
    for u in (-HX + 0.4, HX - 0.4, -dx - 0.9, dx + 0.9):
        fr.box(m, u - 0.35, 0.0, F, u + 0.35, 0.12, TOP, tim)
    fr.box(m, -HX, 0.0, F, HX, 0.14, F + 0.6, tim)
    fr.box(m, -HX, 0.0, TOP - 0.6, HX, 0.14, TOP, tim)
    for frm, L in ((left_frame(-HX), HY), (right_frame(HX), HY)):
        for u in (-L + 0.4, -6.5, 6.5, L - 0.4):
            frm.box(m, u - 0.35, 0.0, F, u + 0.35, 0.12, TOP, tim)
        frm.box(m, -L, 0.0, F, L, 0.14, F + 0.6, tim)
        frm.box(m, -L, 0.0, TOP - 0.6, L, 0.14, TOP, tim)

    # door frame (open doorway)
    fr.box(m, -dx - 0.5, -T - 0.05, F, -dx, 0.3, F + DOOR_H + 0.5, tim)
    fr.box(m, dx, -T - 0.05, F, dx + 0.5, 0.3, F + DOOR_H + 0.5, tim)
    fr.box(m, -dx - 0.5, -T - 0.05, F + DOOR_H, dx + 0.5, 0.3, F + DOOR_H + 0.5, tim)

    def window(frm, u, w=4.4, z0=4.0, z1=8.2, flowers=True):
        h = w / 2
        frm.box(m, u - h, -0.02, z0, u + h, 0.05, z1, "ps_glass")               # outside glass
        frm.box(m, u - h, -T - 0.05, z0, u + h, -T + 0.02, z1, "ps_glass")       # inside glass
        for a, b_ in ((u - h - 0.3, u - h), (u + h, u + h + 0.3)):
            frm.box(m, a, 0.0, z0 - 0.3, b_, 0.25, z1 + 0.3, "ps_trim_white")
        frm.box(m, u - h, 0.0, z1, u + h, 0.25, z1 + 0.3, "ps_trim_white")
        frm.box(m, u - 0.08, 0.05, z0, u + 0.08, 0.18, z1, "ps_trim_white")
        frm.box(m, u - h, 0.05, (z0 + z1) / 2 - 0.08, u + h, 0.18, (z0 + z1) / 2 + 0.08, "ps_trim_white")
        frm.box(m, u - h - 0.5, 0.0, z0 - 0.3, u + h + 0.5, 0.6, z0, "ps_trim_white")         # sill
        frm.box(m, u - h - 0.5, -T - 0.4, z0 - 0.3, u + h + 0.5, -T, z0, "ps_trim_white")     # inside sill
        for a, b_ in ((u - h - 2.1, u - h - 0.4), (u + h + 0.4, u + h + 2.1)):               # shutters
            frm.box(m, a, 0.0, z0 - 0.1, b_, 0.16, z1 + 0.1, "ps_door_mint")
        if flowers:
            frm.box(m, u - h, 0.25, z0 - 1.1, u + h, 1.0, z0 - 0.3, "ps_timber")
            for k in range(6):
                uu = u - h + 0.4 + (w - 0.8) * k / 5.0
                frm.place(m, ball(0.32, "ps_leaf", 6, 4), uu, 0.62, z0 - 0.25)
                frm.place(m, ball(0.2, "ps_flower_pink" if k % 2 else "ps_flower_yel", 5, 3), uu + 0.1, 0.7,
                          z0 + 0.05)

    window(fr, -8.6)
    window(fr, 8.6)
    window(left_frame(-HX), 0.0)
    window(right_frame(HX), 0.0)

    # back-room door (closed, decorative) on the inside of the back wall, world x = +7
    bf = back_frame(-HY)
    bu = -7.0
    bf.box(m, bu - 2.4, -T - 0.12, F, bu + 2.4, -T + 0.02, F + 7.6, "ps_door_mint")
    bf.box(m, bu - 2.9, -T - 0.3, F, bu - 2.4, -T + 0.02, F + 8.1, tim)
    bf.box(m, bu + 2.4, -T - 0.3, F, bu + 2.9, -T + 0.02, F + 8.1, tim)
    bf.box(m, bu - 2.9, -T - 0.3, F + 7.6, bu + 2.9, -T + 0.02, F + 8.1, tim)
    bf.box(m, bu - 1.9, -T - 0.2, F + 3.6, bu - 1.5, -T - 0.12, F + 4.0, "ps_brass")
    s.meta["back_door"] = {"center": rb((7.0, -iy - 0.1, F + 3.8)), "size": rb_size((5.8, 0.3, 8.1)),
                           "note": "closed decorative back-room door on the inside of the back wall"}

    # gables (front / back) and roof
    tri = [(-HX, TOP), (HX, TOP), (0.0, RIDGE)]
    add_b(m, P.prism(tri, [(0.0, 1.0), (T, 1.0)], wall), (0, HY, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0), "gable_F")
    add_b(m, P.prism(tri, [(0.0, 1.0), (T, 1.0)], wall), (0, -HY, 0), (-1, 0, 0), (0, 0, 1), (0, 1, 0), "gable_B")
    slope = (RIDGE - TOP) / HX
    EX, EY, TH = HX + 1.2, HY + 1.2, 0.5
    ze = RIDGE - slope * EX

    def roof_side(sign):
        if sign > 0:
            bot = [(0, -EY, RIDGE), (EX, -EY, ze), (EX, EY, ze), (0, EY, RIDGE)]
        else:
            bot = [(-EX, -EY, ze), (0, -EY, RIDGE), (0, EY, RIDGE), (-EX, EY, ze)]
        hexa(m, bot + [(x, y, z + TH) for x, y, z in bot],
             ["ps_timber", "ps_roof_mint", "ps_roof_mint2", "ps_roof_mint2", "ps_roof_mint2", "ps_roof_mint2"])
        rows = 7
        for r in range(rows):
            a = EX * r / rows
            b_ = EX * (r + 1) / rows + 0.25
            za, zb = RIDGE - slope * a + TH, RIDGE - slope * b_ + TH
            xa, xb = sign * a, sign * b_
            y0, y1 = -EY - 0.05, EY + 0.05
            if sign > 0:
                bq = [(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)]
            else:
                bq = [(xb, y0, zb), (xa, y0, za), (xa, y1, za), (xb, y1, zb)]
            hexa(m, bq + [(x, y, z + 0.22) for x, y, z in bq], "ps_roof_mint" if r % 2 else "ps_roof_mint2")

    roof_side(1)
    roof_side(-1)
    B(m, -0.6, -EY - 0.15, RIDGE + TH, 0.6, EY + 0.15, RIDGE + TH + 0.6, "ps_timber", "ridge")
    B(m, -8.5, -6.5, 14.0, -6.3, -4.3, 23.8, "ps_stone", "chimney")
    B(m, -8.8, -6.8, 23.8, -6.0, -4.0, 24.3, "ps_stone", "chimney_cap")
    # timber on the front gable
    fr.box(m, -0.3, 0.0, TOP, 0.3, 0.12, 12.9, tim)
    for sgn in (-1, 1):
        for k in range(3):
            u0 = sgn * (2.0 + 4.0 * k)
            fr.box(m, u0 - 0.3, 0.0, TOP, u0 + 0.3, 0.12, TOP + 0.35, tim)

    # big sign on the front gable + a basket on top
    SX, SZ0, SZ1 = 7.9, 12.9, 16.7
    B(m, -SX, HY, SZ0, SX, HY + 0.36, SZ1, "ps_timber", "sign_board")
    w, h = SIGN_ZONES["sign_picnic"][3]
    zc = (SZ0 + SZ1) / 2
    sign_face(m, -w / 2, w / 2, zc - h / 2, zc + h / 2, HY + 0.37, "sign_picnic")
    s.meta["sign"] = {"center": rb((0.0, HY + 0.37, zc)), "size": rb_size((w, 0.02, h)), "text": "PICNIC PANTRY"}
    g_basket(m, 0.0, HY + 0.2, SZ1, s=2.2)

    # gingham awning over door + windows (top sheet, reversed under-sheet, scalloped valance)
    AX, Y0, Z0, Y1, Z1 = 12.6, HY + 0.05, 11.2, HY + 3.2, 9.9
    cols_n, rows_n = 14, 4

    def gcol(i, j):
        return "ging_red" if (i % 2 == 0 and j % 2 == 0) else ("ging_white" if (i % 2 and j % 2) else "ging_pink")

    for i in range(cols_n):
        xa = -AX + 2 * AX * i / cols_n
        xb = -AX + 2 * AX * (i + 1) / cols_n
        for j in range(rows_n):
            t0, t1 = j / rows_n, (j + 1) / rows_n
            ya, yb = Y0 + (Y1 - Y0) * t0, Y0 + (Y1 - Y0) * t1
            za, zb = Z0 + (Z1 - Z0) * t0, Z0 + (Z1 - Z0) * t1
            quad(m, (xa, ya, za), (xb, ya, za), (xb, yb, zb), (xa, yb, zb), gcol(i, j))
            quad(m, (xa, ya, za - 0.06), (xa, yb, zb - 0.06), (xb, yb, zb - 0.06), (xb, ya, za - 0.06), gcol(i, j))
        m.add(scallop(2 * AX / cols_n, 0.55, 0.06, "ging_red" if i % 2 == 0 else "ging_white"),
              loc=((xa + xb) / 2, Y1, Z1 - 0.03), rot=(90, 0, 0))
    for sgn in (-1, 0, 1):                                                      # iron brackets
        x = sgn * (AX - 0.5)
        hexa(m, [(x - 0.06, Y0, Z0 - 1.6), (x + 0.06, Y0, Z0 - 1.6), (x + 0.06, Y1 - 0.2, Z1 - 0.12),
                 (x - 0.06, Y1 - 0.2, Z1 - 0.12), (x - 0.06, Y0, Z0 - 1.45), (x + 0.06, Y0, Z0 - 1.45),
                 (x + 0.06, Y1 - 0.2, Z1 - 0.04), (x - 0.06, Y1 - 0.2, Z1 - 0.04)], "ps_timber")
    # lanterns beside the door
    for sgn in (-1, 1):
        x = sgn * (dx + 1.4)
        B(m, x - 0.25, HY, 7.0, x + 0.25, HY + 0.5, 7.2, "ps_timber")
        m.add(cyl(0.3, 0.8, "pop_butter", 6), loc=(x, HY + 0.6, 6.2))
        m.add(cyl(0.38, 0.3, "ps_timber", 6, r_top=0.05), loc=(x, HY + 0.6, 7.0))

    s.meta["door"] = {"center": rb((0.0, HY - T / 2, F + DOOR_H / 2)), "size": rb_size((DOOR_W, T, DOOR_H)),
                      "facing": "-Z"}
    s.meta["footprint"] = [28.0, 24.0]
    build_picnic_interior(s, ix, iy)
    return s


def build_picnic_interior(s, ix, iy):
    m = s.int
    # 1. back wall shelf (left half): baskets / jam / loaves / honey
    x0, x1, y0, y1 = -ix + 0.6, -1.8, -iy, -iy + 1.5
    lv = [F + 0.45, F + 2.35, F + 4.25, F + 6.15]
    shelf_unit(m, x0, y0, x1, y1, lv, F + 6.9, against="-Y")
    s.cbox("BackShelf", x0, y0, F, x1, y1, F + 6.9, True)
    for k in range(3):
        g_basket(m, x0 + 1.9 + 3.6 * k, y0 + 0.8, lv[0], s=1.4)
    for k in range(9):
        g_jar(m, x0 + 0.7 + (x1 - x0 - 1.4) * k / 8, y0 + 0.8, lv[1], "jam_red" if k % 3 else "berry_purple")
    for k in range(5):
        g_loaf(m, x0 + 1.2 + (x1 - x0 - 2.4) * k / 4, y0 + 0.8, lv[2], yaw=90)
    for k in range(8):
        g_jar(m, x0 + 0.7 + (x1 - x0 - 1.4) * k / 7, y0 + 0.8, lv[3], "honey_jar", r=0.3, h=0.6)

    # 2. right wall shelf: pies / jars / cheese wedges
    x0, x1, y0, y1 = ix - 1.4, ix, -10.4, -3.0
    lv = [F + 0.45, F + 2.35, F + 4.25]
    shelf_unit(m, x0, y0, x1, y1, lv, F + 5.2, against="+X")
    s.cbox("SideShelf", x0, y0, F, x1, y1, F + 5.2, True)
    for k in range(4):
        g_pie(m, x0 + 0.7, y0 + 1.1 + (y1 - y0 - 2.2) * k / 3, lv[0], filling="jam_red" if k % 2 else "berry_purple")
    for k in range(6):
        g_jar(m, x0 + 0.7, y0 + 0.9 + (y1 - y0 - 1.8) * k / 5, lv[1], "honey_jar" if k % 2 else "jam_red")
    for k in range(4):
        yy = y0 + 1.2 + (y1 - y0 - 2.4) * k / 3
        m.add(P.prism([(-0.5, -0.35), (0.5, -0.35), (0.0, 0.45)], [(0.0, 1.0), (0.5, 1.0)], "cheese"),
              loc=(x0 + 0.7, yy, lv[2]), rot=(0, 0, 90))

    # 3. gingham display table (left middle): pies, sandwiches, basket
    tx0, tx1, ty0, ty1, th = -10.2, -5.0, -1.2, 2.8, F + 2.6
    for lx, ly in ((tx0 + 0.3, ty0 + 0.3), (tx1 - 0.3, ty0 + 0.3), (tx0 + 0.3, ty1 - 0.3), (tx1 - 0.3, ty1 - 0.3)):
        B(m, lx - 0.15, ly - 0.15, F, lx + 0.15, ly + 0.15, th - 0.15, "wood")
    B(m, tx0 - 0.15, ty0 - 0.15, th - 0.6, tx1 + 0.15, ty1 + 0.15, th, "ging_red", "cloth")
    nx_, ny_ = 6, 5
    for i in range(nx_):
        for j in range(ny_):
            xa, xb = tx0 - 0.15 + (tx1 - tx0 + 0.3) * i / nx_, tx0 - 0.15 + (tx1 - tx0 + 0.3) * (i + 1) / nx_
            ya, yb = ty0 - 0.15 + (ty1 - ty0 + 0.3) * j / ny_, ty0 - 0.15 + (ty1 - ty0 + 0.3) * (j + 1) / ny_
            c = "ging_red" if (i % 2 == 0 and j % 2 == 0) else ("ging_white" if (i % 2 and j % 2) else "ging_pink")
            quad(m, (xa, ya, th + 0.004), (xb, ya, th + 0.004), (xb, yb, th + 0.004), (xa, yb, th + 0.004), c)
    s.cbox("DisplayTable", tx0 - 0.15, ty0 - 0.15, F, tx1 + 0.15, ty1 + 0.15, th, True)
    g_pie(m, tx0 + 1.0, ty0 + 1.0, th, 0.7)
    g_pie(m, tx0 + 1.0, ty1 - 1.0, th, 0.7, filling="berry_purple")
    for k in range(4):
        g_sandwich(m, tx0 + 2.6 + 0.0 * k, ty0 + 0.7 + 0.9 * k, th, yaw=20 * k)
    g_basket(m, tx1 - 1.0, (ty0 + ty1) / 2, th, s=1.3, yaw=90)

    # 4. counter (right front) with a cake stand and a cookie jar
    cx0, cx1, cy0, cy1, ch = 5.6, ix - 1.6, 4.0, 6.2, F + 3.2
    B(m, cx0, cy0, F, cx1, cy1, ch - 0.2, ["wood", "wood", "ps_door_mint", "ps_door_mint", "ps_door_mint",
                                            "ps_door_mint"], "counter")
    B(m, cx0 - 0.2, cy0 - 0.2, ch - 0.2, cx1 + 0.2, cy1 + 0.2, ch, "wood", "counter_top")
    for k in range(4):
        u = cx0 + 0.6 + (cx1 - cx0 - 1.2) * k / 3
        B(m, u - 0.1, cy1, F + 0.4, u + 0.1, cy1 + 0.06, ch - 0.6, "ps_trim_white")
    s.cbox("Counter", cx0 - 0.2, cy0 - 0.2, F, cx1 + 0.2, cy1 + 0.2, ch, True)
    m.add(P.lathe([(0.12, 0.0), (0.12, 0.5), (0.9, 0.55), (0.9, 0.62), (0.0, 0.62)], 10, "ps_trim_white",
                  exact=True), loc=(cx0 + 1.3, (cy0 + cy1) / 2, ch))
    m.add(P.lathe([(0.75, 0.0), (0.75, 0.7), (0.0, 0.78)], 10, ["sponge", "frosting_pink"], exact=True),
          loc=(cx0 + 1.3, (cy0 + cy1) / 2, ch + 0.62))
    m.add(P.lathe([(0.0, 0.0), (0.45, 0.0), (0.5, 0.8), (0.42, 0.95), (0.0, 0.95)], 10,
                  ["ps_glass", "ps_glass", "ps_glass", "ps_brass"], exact=True), loc=(cx1 - 1.2, cy0 + 1.1, ch))
    for k in range(5):
        m.add(P.disc(0.28, 0.08, 8, "bread"), loc=(cx1 - 2.4 + 0.18 * k, cy0 + 0.6 + 0.12 * k, ch + 0.05),
              rot=(0, 0, 0))


# =============================================================== 2. Pinecone Popcorn Hut

POP_PROFILE = [(10.8, 10.3), (10.6, 11.5), (9.8, 13.4), (8.4, 15.4), (6.5, 17.4), (4.4, 19.2), (2.4, 20.6),
               (0.9, 21.5), (0.0, 21.8)]


def _profile_point(prof, s_):
    """Point + unit tangent (up the slope) at arc length s_ along the (r, z) profile."""
    acc = 0.0
    for i in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[i], prof[i + 1]
        seg = math.hypot(r1 - r0, z1 - z0)
        if acc + seg >= s_ or i == len(prof) - 2:
            t = min(max((s_ - acc) / seg, 0.0), 1.0)
            return (r0 + (r1 - r0) * t, z0 + (z1 - z0) * t), ((r1 - r0) / seg, (z1 - z0) / seg)
        acc += seg
    return prof[-1], (0.0, 1.0)


def _profile_length(prof):
    return sum(math.hypot(prof[i + 1][0] - prof[i][0], prof[i + 1][1] - prof[i][1]) for i in range(len(prof) - 1))


def build_popcorn():
    s = Shop("park_shop_popcorn", "Pinecone Popcorn Hut")
    m = s.ext
    RO, RI, TOP = 9.0, 8.2, 10.6
    half = math.degrees(math.asin((DOOR_W / 2) / RI)) + 0.6      # ~22.6 deg: >= 6 clear at the inner face
    # plinth + floor wedges
    m.add(P.lathe([(9.7, 0.0), (9.7, F)], 32, "ps_stone", exact=True), label="plinth")
    m.add(P.lathe([(RI + 0.05, F + 0.003), (0.0, F + 0.003)], 24,
                  lambda b, k: "ps_floor_a" if k % 2 else "ps_floor_b", exact=True), label="floor")
    m.add(P.box(DOOR_W + 2.0, 1.6, 0.3, "ps_stone"), loc=(0.0, 9.7 + 0.7, 0.15), label="step")
    s.cbox("Step", -DOOR_W / 2 - 1.0, 9.4, 0.0, DOOR_W / 2 + 1.0, 11.0, 0.3)
    s.cbox_rot("Floor", (0.0, 0.0, F / 2), (19.4, 19.4, F), 0.0, shape="Cylinder")

    # striped popcorn-box wall with the door gap at +Y (90 deg)
    a0, a1 = 90.0 + half, 450.0 - half
    seg = 28
    arc_wall(m, RI, RO, F, TOP, a0, a1, seg, lambda k: "pop_red" if k % 2 == 0 else "pop_cream", "wall")
    arc_wall(m, RI, RO, F + DOOR_H, TOP, 90.0 - half, 90.0 + half, 4, lambda k: "pop_cream", "lintel")
    # wall collision: 14 tangent boxes
    nb = 14
    rm = (RI + RO) / 2
    for k in range(nb):
        phi = a0 + (a1 - a0) * (k + 0.5) / nb
        d = (a1 - a0) / nb
        L = 2 * rm * math.sin(math.radians(d / 2)) + 0.5
        c = (rm * math.cos(math.radians(phi)), rm * math.sin(math.radians(phi)), (F + TOP) / 2)
        s.cbox_rot("Wall%02d" % k, c, (L, RO - RI, TOP - F), phi - 90.0)
    s.cbox("Lintel", -DOOR_W / 2 - 0.4, RI, F + DOOR_H, DOOR_W / 2 + 0.4, RO, TOP)
    # butter trim band at the top and the base
    m.add(P.lathe([(RO, TOP - 0.7), (RO + 0.25, TOP - 0.7), (RO + 0.25, TOP), (RO, TOP)], 32, "pop_butter",
                  closed=True, exact=True), label="band")

    # door frame
    fr = radial_frame(90.0, RO)
    gap = RO * math.sin(math.radians(half))
    fr.box(m, -gap - 0.7, -1.0, F, -gap + 0.1, 0.25, F + DOOR_H + 0.6, "ps_timber")
    fr.box(m, gap - 0.1, -1.0, F, gap + 0.7, 0.25, F + DOOR_H + 0.6, "ps_timber")
    fr.box(m, -gap - 0.7, -1.0, F + DOOR_H, gap + 0.7, 0.25, F + DOOR_H + 0.6, "ps_timber")

    # round porthole windows (outside + inside glass, butter frame)
    for phi in (25.0, 155.0, 210.0, 330.0):
        fo = radial_frame(phi, RO)
        fo.disc_out(m, P.disc(1.4, 0.12, 12, "ps_glass"), 0.0, 0.02, 6.0)
        fo.disc_out(m, PP.torus(1.5, 0.2, 12, 4, "pop_butter"), 0.0, 0.08, 6.0)
        fi = radial_frame(phi, RI, inward=True)
        fi.disc_out(m, P.disc(1.3, 0.1, 12, "ps_glass"), 0.0, 0.02, 6.0)

    # back-room door inside at -Y
    bf = radial_frame(270.0, RI, inward=True)
    bf.box(m, -2.4, -0.2, F, 2.4, 0.5, F + 7.4, "ps_door_mint")
    bf.box(m, -2.9, -0.2, F, -2.4, 0.7, F + 7.9, "ps_timber")
    bf.box(m, 2.4, -0.2, F, 2.9, 0.7, F + 7.9, "ps_timber")
    bf.box(m, -2.9, -0.2, F + 7.4, 2.9, 0.7, F + 7.9, "ps_timber")
    bf.box(m, 1.6, 0.5, F + 3.5, 2.0, 0.6, F + 3.9, "ps_brass")
    s.meta["back_door"] = {"center": rb((0.0, -RI + 0.35, F + 3.95)), "size": rb_size((5.8, 0.9, 7.9)),
                           "note": "closed decorative back-room door on the inside of the back wall (-Y)"}

    # pinecone roof: under-shell + overlapping scales + stem + popcorn crown
    m.add(P.lathe(POP_PROFILE, 24, "pine_a", exact=True), label="roof_shell")
    L = _profile_length(POP_PROFILE) - 0.5
    rows = 8
    for r in range(rows):
        s_top = L * (r + 1) / rows
        (rr, zz), (tr, tz) = _profile_point(POP_PROFILE, s_top)
        row_len = L / rows * 1.55
        if r == 0:                                  # bottom row ends at the eave, not below it
            row_len = min(row_len, (zz - 10.3) / max(tz, 0.3))
        count = max(6, int(round(2 * math.pi * rr / 2.3)))
        width = 2 * math.pi * rr / count * 1.22
        col = ("pine_a", "pine_b", "pine_tip")[r % 3]
        shape = [(-width / 2, 0.0), (-width * 0.47, row_len * 0.55), (-width * 0.25, row_len * 0.88),
                 (0.0, row_len), (width * 0.25, row_len * 0.88), (width * 0.47, row_len * 0.55), (width / 2, 0.0)]
        prim = P.prism(shape, [(0.0, 1.0), (0.32, 0.9)], col)
        for k in range(count):
            phi = 2 * math.pi * (k + 0.5 * (r % 2)) / count
            c_, s_ = math.cos(phi), math.sin(phi)
            nrm = _nrm((tz * c_, tz * s_, -tr))                 # outward normal of the profile surface
            down = _nrm((-tr * c_ + 0.12 * nrm[0], -tr * s_ + 0.12 * nrm[1], -tz + 0.12 * nrm[2]))
            ex = (s_, -c_, 0.0)
            ez = _cross(ex, down)
            o = (rr * c_ + nrm[0] * 0.05, rr * s_ + nrm[1] * 0.05, zz + nrm[2] * 0.05)
            add_b(m, prim, o, ex, down, ez, "scale")
    m.add(cyl(0.55, 1.4, "pine_a", 8, r_top=0.4), loc=(0, 0, 21.4), label="stem")
    for k, (px, py, pz, pr) in enumerate(((0, 0, 23.0, 0.7), (0.6, 0.2, 22.6, 0.5), (-0.5, 0.4, 22.7, 0.5),
                                          (0.1, -0.6, 22.6, 0.5), (0.0, 0.1, 23.6, 0.45))):
        m.add(ball(pr, "popcorn", 6, 4), loc=(px, py, pz))
    m.add(leaf(1.1, "ps_leaf"), loc=(0.7, 0.0, 22.5), rot=(0, -60, 10))
    m.add(leaf(1.0, "ps_leaf"), loc=(-0.7, -0.2, 22.4), rot=(0, 60, -20))

    # sign board above the door, on two brackets, with popcorn puffs on top
    SY = 11.3
    B(m, -6.5, SY, 11.2, 6.5, SY + 0.32, 15.6, "ps_timber", "sign_board")
    w, h = SIGN_ZONES["sign_popcorn"][3]
    zc = 13.4
    sign_face(m, -w / 2, w / 2, zc - h / 2, zc + h / 2, SY + 0.33, "sign_popcorn")
    s.meta["sign"] = {"center": rb((0.0, SY + 0.33, zc)), "size": rb_size((w, 0.02, h)),
                      "text": "PINECONE POPCORN"}
    for sgn in (-1, 1):
        B(m, sgn * 4.6 - 0.3, 9.2, 10.4, sgn * 4.6 + 0.3, SY, 11.4, "ps_timber")
    for k in range(9):
        x = -6.0 + 12.0 * k / 8
        g_puff(m, x, SY + 0.16, 15.75 + 0.1 * (k % 2), 0.3)
    s.meta["door"] = {"center": rb((0.0, (RI + RO) / 2, F + DOOR_H / 2)), "size": rb_size((DOOR_W, RO - RI, DOOR_H)),
                      "facing": "-Z"}
    s.meta["footprint"] = [21.6, 21.6]
    build_popcorn_interior(s, RI)
    return s


def build_popcorn_interior(s, RI):
    m = s.int
    # 1. popcorn machine counter (left) with an open case piled with popcorn and a kettle
    x0, x1, y0, y1, h = -7.2, -3.6, -1.5, 1.5, F + 3.4
    B(m, x0, y0, F, x1, y1, h - 0.2, ["pop_red", "pop_red", "pop_red", "pop_red", "pop_red", "pop_cream"])
    for k in range(3):
        yy = y0 + 0.5 + (y1 - y0 - 1.0) * k / 2
        B(m, x1, yy - 0.2, F + 0.5, x1 + 0.06, yy + 0.2, h - 0.6, "pop_cream")
    B(m, x0 - 0.15, y0 - 0.15, h - 0.2, x1 + 0.15, y1 + 0.15, h, "pop_butter")
    s.cbox("MachineCounter", x0 - 0.15, y0 - 0.15, F, x1 + 0.15, y1 + 0.15, h, True)
    cz = h + 3.0
    for px, py in ((x0 + 0.3, y0 + 0.3), (x1 - 0.3, y0 + 0.3), (x0 + 0.3, y1 - 0.3), (x1 - 0.3, y1 - 0.3)):
        B(m, px - 0.1, py - 0.1, h, px + 0.1, py + 0.1, cz, "steel")
    B(m, x0 + 0.1, y0 + 0.1, cz, x1 - 0.1, y1 - 0.1, cz + 0.3, "pop_red")
    m.add(P.lathe([(1.4, 0.0), (0.0, 0.7)], 8, "pop_red", exact=True), loc=((x0 + x1) / 2, 0.0, cz + 0.3))
    m.add(P.lathe([(0.0, 0.0), (0.5, 0.05), (0.6, 0.45), (0.5, 0.6), (0.0, 0.62)], 10, "steel", exact=True),
          loc=((x0 + x1) / 2, 0.0, cz - 1.3))
    B(m, (x0 + x1) / 2 - 0.05, -0.05, cz - 0.7, (x0 + x1) / 2 + 0.05, 0.05, cz, "steel")
    import random
    rnd = random.Random(7)
    for i in range(26):
        px = rnd.uniform(x0 + 0.5, x1 - 0.5)
        py = rnd.uniform(y0 + 0.5, y1 - 0.5)
        pz = h + 0.15 + rnd.uniform(0.0, 0.5) * (1.0 - abs(py) / 1.5)
        g_puff(m, px, py, pz, rnd.uniform(0.16, 0.24))

    # 2. tub shelf (right wall)
    sx0, sx1, sy0, sy1 = 5.9, 7.3, -2.7, 2.7
    lv = [F + 0.45, F + 2.3, F + 4.15]
    shelf_unit(m, sx0, sy0, sx1, sy1, lv, F + 5.4, col="pop_cream", back="pop_red", against="+X")
    s.cbox("TubShelf", sx0, sy0, F, sx1, sy1, F + 5.4, True)
    for z in lv:
        for k in range(4):
            g_tub(m, sx0 + 0.7, sy0 + 0.9 + (sy1 - sy0 - 1.8) * k / 3, z, puffs=3 if z != lv[0] else 2)

    # 3. round tiered stand (back left) with caramel corn bags and popcorn balls
    cx, cy = -3.9, -4.9
    m.add(P.lathe([(1.4, F), (1.4, F + 0.9), (1.0, F + 0.9), (1.0, F + 1.9), (0.62, F + 1.9), (0.62, F + 2.9),
                   (0.0, F + 2.9)], 12, ["wood", "pop_cream", "wood", "pop_cream", "wood", "pop_cream"],
                  exact=True), loc=(cx, cy, 0.0))
    s.cbox_rot("RoundStand", (cx, cy, F + 1.45), (2.8, 2.8, 2.9), 0.0, shape="Cylinder", interior=True)
    for k in range(6):
        a = 2 * math.pi * k / 6
        g_bag(m, cx + 1.15 * math.cos(a), cy + 1.15 * math.sin(a), F + 0.9, yaw=math.degrees(a))
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3
        m.add(ball(0.3, "caramel", 6, 4), loc=(cx + 0.78 * math.cos(a), cy + 0.78 * math.sin(a), F + 2.2))
    g_tub(m, cx, cy, F + 2.9, r=0.42, h=0.9, puffs=4)


# =============================================================== 3. Berry Bramble Juice Bar (kiosk)

def build_juice():
    s = Shop("park_shop_juice", "Berry Bramble Juice Bar")
    m = s.ext
    HX, HY, T, TOP = 11.0, 9.0, 0.8, 10.6
    ix, iy = HX - T, HY - T
    gx0, gx1 = 3.6, 3.6 + DOOR_W          # walk-in gap behind the counter
    CT = F + 3.5                           # counter height (top 4.4 with the slab)

    # deck + plank floor (along X)
    B(m, -HX - 0.2, -HY - 0.2, 0.0, HX + 0.2, HY + 0.2, F, ["wood_dark", "ps_floor_a", "wood_dark", "wood_dark",
                                                            "wood_dark", "wood_dark"], "deck")
    s.cbox("Floor", -HX - 0.2, -HY - 0.2, 0.0, HX + 0.2, HY + 0.2, F)
    n = 16
    for i in range(n):
        y0 = -iy + 2 * iy * i / n
        y1 = -iy + 2 * iy * (i + 1) / n
        zf = F + 0.003
        quad(m, (-ix, y0, zf), (ix, y0, zf), (ix, y1, zf), (-ix, y1, zf), "ps_floor_a" if i % 2 else "ps_floor_b")
    B(m, gx0 - 0.5, HY + 0.2, 0.0, gx1 + 0.5, HY + 1.6, 0.3, "wood_dark", "step")
    s.cbox("Step", gx0 - 0.5, HY + 0.2, 0.0, gx1 + 0.5, HY + 1.6, 0.3)

    wall = "juice_wall"
    B(m, -HX, -HY, F, HX, -iy, TOP, wall, "wall_B")
    B(m, -HX, -iy, F, -ix, HY, TOP, wall, "wall_L")
    B(m, ix, -iy, F, HX, HY, TOP, wall, "wall_R")
    B(m, -ix, iy, F, gx0, HY, CT, ["juice_mint", "juice_mint", wall, wall, wall, wall], "counter_wall")
    B(m, -ix - 0.2, iy - 0.5, CT, gx0, HY + 0.5, CT + 0.3, "ps_trim_white", "counter_top")
    B(m, gx1, iy, F, ix, HY, TOP, wall, "pillar_R")
    B(m, -ix, iy, TOP - 1.0, gx0, HY, TOP, wall, "fascia")
    B(m, gx0, iy, F + DOOR_H, gx1, HY, TOP, wall, "door_header")
    B(m, -3.6, iy + 0.1, CT + 0.3, -3.0, HY - 0.1, TOP - 1.0, "juice_mint", "post")
    s.cbox("WallBack", -HX, -HY, F, HX, -iy, TOP)
    s.cbox("WallLeft", -HX, -iy, F, -ix, HY, TOP)
    s.cbox("WallRight", ix, -iy, F, HX, HY, TOP)
    s.cbox("CounterWall", -ix, iy, F, gx0, HY, CT)
    s.cbox("CounterTop", -ix - 0.2, iy - 0.5, CT, gx0, HY + 0.5, CT + 0.3)
    s.cbox("PillarRight", gx1, iy, F, ix, HY, TOP)
    s.cbox("Fascia", -ix, iy, TOP - 1.0, gx0, HY, TOP)
    s.cbox("DoorHeader", gx0, iy, F + DOOR_H, gx1, HY, TOP)
    s.cbox("Post", -3.6, iy + 0.1, CT + 0.3, -3.0, HY - 0.1, TOP - 1.0)
    # mint corner / base trims
    for x in (-HX - 0.1, HX - 0.5):
        for y in (-HY - 0.1, HY - 0.5):
            B(m, x, y, F, x + 0.6, y + 0.6, TOP, "juice_mint")
    B(m, -HX - 0.05, -HY - 0.05, F, HX + 0.05, -HY + 0.2, F + 0.6, "juice_mint")
    # ceiling + canopy roof with a mint/cream scalloped valance
    B(m, -ix, -iy, TOP - 0.08, ix, iy, TOP, "ps_trim_white", "ceiling")
    B(m, -HX - 1.0, -HY - 1.0, TOP, HX + 1.0, HY + 2.2, TOP + 0.7,
      ["ps_trim_white", "juice_mint", "juice_mint", "juice_mint", "juice_mint", "juice_mint"], "canopy")
    nsc = 12
    for i in range(nsc):
        x = -HX - 1.0 + (2 * HX + 2.0) * (i + 0.5) / nsc
        m.add(scallop((2 * HX + 2.0) / nsc, 0.7, 0.08, "juice_mint" if i % 2 else "ps_trim_white"),
              loc=(x, HY + 2.25, TOP + 0.02), rot=(90, 0, 0))
    for sx in (-HX - 0.9, HX + 0.9):                                   # canopy posts at the front corners
        B(m, sx - 0.2, HY + 1.6, F, sx + 0.2, HY + 2.0, TOP, "juice_mint")
        s.cbox("CanopyPost%s" % ("L" if sx < 0 else "R"), sx - 0.2, HY + 1.6, F, sx + 0.2, HY + 2.0, TOP)

    # back-room door inside the back wall at world x = -6
    bf = back_frame(-HY)
    bu = 6.0
    bf.box(m, bu - 2.4, -T - 0.12, F, bu + 2.4, -T + 0.02, F + 7.6, "ps_door_mint")
    bf.box(m, bu - 2.9, -T - 0.3, F, bu - 2.4, -T + 0.02, F + 8.1, "ps_timber")
    bf.box(m, bu + 2.4, -T - 0.3, F, bu + 2.9, -T + 0.02, F + 8.1, "ps_timber")
    bf.box(m, bu - 2.9, -T - 0.3, F + 7.6, bu + 2.9, -T + 0.02, F + 8.1, "ps_timber")
    bf.box(m, bu - 1.9, -T - 0.2, F + 3.6, bu - 1.5, -T - 0.12, F + 4.0, "ps_brass")
    s.meta["back_door"] = {"center": rb((-6.0, -iy - 0.1, F + 4.05)), "size": rb_size((5.8, 0.3, 8.1)),
                           "note": "closed decorative back-room door on the inside of the back wall"}
    # side windows (glass both faces + mint frame)
    for frm in (left_frame(-HX), right_frame(HX)):
        frm.box(m, -2.5, -0.02, 4.4, 2.5, 0.05, 8.0, "ps_glass")
        frm.box(m, -2.5, -T - 0.05, 4.4, 2.5, -T + 0.02, 8.0, "ps_glass")
        for a, b_ in ((-2.8, -2.5), (2.5, 2.8)):
            frm.box(m, a, 0.0, 4.1, b_, 0.22, 8.3, "juice_mint")
        frm.box(m, -2.8, 0.0, 8.0, 2.8, 0.22, 8.3, "juice_mint")
        frm.box(m, -3.0, 0.0, 3.8, 3.0, 0.5, 4.4, "juice_mint")

    # fruit sign: giant orange slice + banner with the name
    sz = TOP + 0.7 + 5.0 - 0.3
    prof = [(5.0, -0.35), (5.0, 0.3), (4.5, 0.32), (4.2, 0.36), (0.6, 0.4), (0.0, 0.4)]

    def slice_col(b, k):
        return ["orange_rind", "orange_rind", "orange_pith", "orange_flesh" if k % 2 else "juice_orange",
                "orange_pith"][b]

    add_b(m, P.lathe(prof, 20, slice_col, exact=True), (0.0, HY - 0.6, sz), (1, 0, 0), (0, 0, -1), (0, 1, 0),
          "orange_slice")
    for k, (lx, rz) in enumerate(((-1.4, 25), (1.2, -30))):
        m.add(leaf(1.6, "ps_leaf"), loc=(lx, HY - 0.6, sz + 5.4), rot=(90, rz, 0))
    by0, by1 = HY + 0.1, HY + 0.45
    B(m, -8.3, by0, 11.8, 8.3, by1, 15.4, "juice_mint", "banner")
    w, h = SIGN_ZONES["sign_juice"][3]
    zc = 13.6
    sign_face(m, -w / 2, w / 2, zc - h / 2, zc + h / 2, by1 + 0.01, "sign_juice")
    s.meta["sign"] = {"center": rb((0.0, by1 + 0.01, zc)), "size": rb_size((w, 0.02, h)),
                      "text": "BERRY BRAMBLE / JUICE BAR"}
    for sx in (-6.5, 6.5):
        B(m, sx - 0.2, by0, TOP + 0.7, sx + 0.2, by1, 11.8, "juice_mint")
    # bramble clusters: berries + leaves at the banner ends and along the canopy edge / left wall
    import random
    rnd = random.Random(3)

    def bramble(cx, cy, cz, nber, nleaf, spread=0.9):
        for _ in range(nleaf):
            m.add(leaf(rnd.uniform(0.45, 0.7), "ps_leaf"),
                  loc=(cx + rnd.uniform(-spread, spread), cy + rnd.uniform(0.0, 0.3), cz + rnd.uniform(-spread, spread)),
                  rot=(90 + rnd.uniform(-30, 30), rnd.uniform(0, 180), 0))
        for _ in range(nber):
            m.add(ball(rnd.uniform(0.16, 0.24), "berry_purple" if rnd.random() < 0.55 else "berry_red", 6, 4),
                  loc=(cx + rnd.uniform(-spread, spread), cy + 0.35, cz + rnd.uniform(-spread, spread)))

    bramble(-8.4, by1, 11.9, 7, 4)
    bramble(8.4, by1, 15.2, 7, 4)
    for k in range(4):
        bramble(-HX + 2.0 + 5.6 * k, HY + 2.2, TOP + 0.2, 4, 3, 0.7)
    s.meta["door"] = {"center": rb(((gx0 + gx1) / 2, HY - T / 2, F + DOOR_H / 2)),
                      "size": rb_size((DOOR_W, T, DOOR_H)), "facing": "-Z",
                      "note": "walk-in gap at the right end of the serving counter; serving window above the "
                              "counter (top %.1f) is open from %.1f to %.1f" % (CT + 0.3, CT + 0.3, TOP - 1.0)}
    s.meta["footprint"] = [22.0, 18.0]
    build_juice_interior(s, ix, iy, CT + 0.3)
    return s


def build_juice_interior(s, ix, iy, ctop):
    m = s.int
    # 1. back counter with bottles + pitchers, fruit shelf above
    x0, x1, y0, y1, h = -2.6, ix - 0.2, -iy, -iy + 1.8, F + 3.4
    B(m, x0, y0, F, x1, y1, h - 0.2, ["juice_mint", "juice_mint", "juice_mint", "juice_mint", "juice_mint",
                                      "juice_mint"], "back_counter")
    B(m, x0 - 0.15, y0, h - 0.2, x1 + 0.15, y1 + 0.2, h, "ps_trim_white")
    for k in range(5):
        u = x0 + 0.8 + (x1 - x0 - 1.6) * k / 4
        B(m, u - 0.9, y1, F + 0.5, u + 0.9, y1 + 0.05, h - 0.7, "juice_wall")
    s.cbox("BackCounter", x0 - 0.15, y0, F, x1 + 0.15, y1 + 0.2, h, True)
    jcols = ["juice_orange", "juice_pink", "juice_green", "juice_purple"]
    for k in range(3):
        g_pitcher(m, x0 + 1.0 + 1.3 * k, y0 + 0.9, h, jcols[k])
    for k in range(6):
        g_bottle(m, x0 + 5.2 + 0.8 * k, y0 + 0.9, h, jcols[k % 4])
    B(m, x0, y0, F + 6.4, x1, y0 + 1.0, F + 6.6, "wood", "fruit_shelf")
    for bx in (x0 + 0.4, x1 - 0.4):
        B(m, bx - 0.1, y0, F + 5.8, bx + 0.1, y0 + 0.9, F + 6.4, "wood")
    g_fruit_pile(m, x0 + 0.3, y0 + 0.1, x0 + 4.0, y0 + 0.9, F + 6.6, "orange_rind", 0.32, 5, 1, 1)
    g_fruit_pile(m, x0 + 4.4, y0 + 0.1, x0 + 8.0, y0 + 0.9, F + 6.6, "lime_green", 0.28, 6, 1, 1)
    g_fruit_pile(m, x0 + 8.4, y0 + 0.1, x1 - 0.3, y0 + 0.9, F + 6.6, "berry_red", 0.2, 8, 2, 1)

    # 2. stepped fruit crate stand (left wall)
    cx0, cx1 = -ix, -ix + 2.6
    crates = [(-4.2, -1.8, F, F + 1.2, "orange_rind", 0.34, 4, 3), (-1.6, 0.8, F, F + 1.8, "berry_purple", 0.24, 4, 4),
              (1.0, 3.4, F, F + 1.2, "lime_green", 0.3, 4, 3)]
    for ya, yb, za, zb, fruit, r, nx_, ny_ in crates:
        B(m, cx0, ya, za, cx1, yb, za + 0.15, "wood")
        for (a0, b0, a1, b1) in ((cx0, ya, cx1, ya + 0.15), (cx0, yb - 0.15, cx1, yb), (cx0, ya, cx0 + 0.15, yb),
                                 (cx1 - 0.15, ya, cx1, yb)):
            B(m, a0, b0, za, a1, b1, zb, "wood")
        g_fruit_pile(m, cx0 + 0.15, ya + 0.15, cx1 - 0.15, yb - 0.15, zb - 0.55, fruit, r, nx_, ny_, 2)
    B(m, cx0, -1.6, F, cx1, 0.8, F + 1.8 - 0.6, "wood_dark")
    s.cbox("CrateStand", cx0, -4.2, F, cx1, 3.4, F + 1.8, True)

    # 3. goods on the front serving counter: cups, a fruit bowl, a juicer
    zc = ctop
    for k in range(5):
        g_cup(m, -9.0 + 1.1 * k, iy + 0.1, zc, jcols[k % 4])
    m.add(P.lathe([(0.0, 0.0), (0.5, 0.05), (0.85, 0.45), (0.0, 0.25)], 10, "ps_trim_white", exact=True),
          loc=(-1.6, iy + 0.1, zc))
    for k, (fx, fy, fc) in enumerate(((-1.85, iy, "orange_rind"), (-1.35, iy + 0.25, "lime_green"),
                                      (-1.55, iy - 0.2, "berry_red"), (-1.6, iy + 0.1, "orange_rind"))):
        m.add(ball(0.3 if fc != "berry_red" else 0.22, fc, 6, 4), loc=(fx, fy, zc + 0.5 + 0.12 * (k == 3)))
    m.add(P.lathe([(0.0, 0.0), (0.45, 0.0), (0.45, 0.4), (0.25, 0.55), (0.3, 1.3), (0.0, 1.35)], 10,
                  ["steel", "steel", "steel", "ps_glass", "ps_glass"], exact=True), loc=(1.6, iy + 0.1, zc))


SHOPS = [("park_shop_picnic", build_picnic), ("park_shop_popcorn", build_popcorn), ("park_shop_juice", build_juice)]


# =============================================================== validation / report

def mesh_rows(shop):
    rows = []
    for mesh, budget, kind in ((shop.ext, EXT_BUDGET, "ShopExterior"), (shop.int, INT_BUDGET, "ShopInterior")):
        strip_hidden(mesh, F)
        bmin, bmax = mesh.bbox()
        rows.append(validate(mesh.name, kind, budget, mesh.tris, bmin, bmax))
    return rows


def validate(name, kind, budget, tris, bmin, bmax):
    size = tuple(bmax[i] - bmin[i] for i in range(3))
    issues = []
    if tris > budget:
        issues.append("over budget (%d > %d)" % (tris, budget))
    if kind == "ShopExterior" and abs(bmin[2]) > 0.005:
        issues.append("base not at z=0 (min z %.3f)" % bmin[2])
    if kind == "ShopInterior" and bmin[2] < F - 0.01:
        issues.append("interior below the floor (min z %.3f)" % bmin[2])
    centre = tuple((bmin[i] + bmax[i]) / 2.0 for i in range(3))
    return {"id": name, "kind": kind, "budget": budget, "tris": tris, "size_blender": [round(v, 3) for v in size],
            "size_roblox": rb_size(size), "bbox_centre_roblox": rb(centre), "ok": not issues, "issues": issues,
            "notes": []}


def shop_record(shop):
    return {"title": shop.title, "door": shop.meta.get("door"), "back_door": shop.meta.get("back_door"),
            "sign": shop.meta.get("sign"), "interior_floor_height": F, "footprint_studs": shop.meta.get("footprint"),
            "collision": coll_json(shop.coll), "collision_interior": coll_json(shop.coll_int)}


def print_rows(rows, title):
    print("")
    print("=" * 100)
    print(title)
    print("-" * 100)
    failed = []
    for r in rows:
        st = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
        print("%-28s %6d tris  LOD1 %-5s  size %6.2f/%6.2f/%6.2f (Roblox XYZ)  %s" % (
            r["id"], r["tris"], r.get("lod1_tris", "-"), r["size_roblox"][0], r["size_roblox"][1],
            r["size_roblox"][2], st))
        if not r["ok"]:
            failed.append(r["id"])
    print("=" * 100, flush=True)
    return failed


# =============================================================== Blender stage

def render_sign_image(zone, path):
    """Shop name lettering -> transparent PNG with the sign face's aspect (rendered in the current scene)."""
    import bpy as _bpy
    lines, txt_hex, out_hex, (w, h) = SIGN_ZONES[zone]
    scene = _bpy.context.scene
    font = None
    for fp in FONT_PATHS:
        if os.path.exists(fp):
            font = _bpy.data.fonts.load(fp, check_existing=True)
            break
    objs = []

    def emit(hexs, name):
        mat = _bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        for nd in list(nt.nodes):
            nt.nodes.remove(nd)
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = palette._lin(hexs)
        e.inputs["Strength"].default_value = 1.0
        nt.links.new(e.outputs["Emission"], o.inputs["Surface"])
        return mat

    m_txt, m_out = emit(txt_hex, "_sign_txt"), emit(out_hex, "_sign_out")
    total = sum(sz for _, sz in lines) + 0.25 * (len(lines) - 1)
    unit = min(h * 0.86 / total, 99.0)
    zc = total * unit / 2.0
    for text, rel in lines:
        size = unit * rel
        zc -= size / 2.0
        for layer, (mat, off, z) in enumerate(((m_out, 0.075 * size, -0.02), (m_txt, 0.0, 0.0))):
            cu = _bpy.data.curves.new("_sign_cu", "FONT")
            cu.body = text
            if font:
                cu.font = font
            cu.size = size
            cu.align_x = "CENTER"
            cu.align_y = "CENTER"
            cu.offset = off
            cu.space_character = 1.04
            ob = _bpy.data.objects.new("_sign_txt", cu)
            ob.location = (0.0, zc, z)
            ob.data.materials.append(mat)
            scene.collection.objects.link(ob)
            objs.append(ob)
        zc -= size / 2.0 + 0.25 * unit
    # shrink-to-fit width
    _bpy.context.view_layer.update()
    max_w = max(o.dimensions.x for o in objs)
    if max_w > w * 0.92:
        k = w * 0.92 / max_w
        for o in objs:
            o.scale = (k, k, 1.0)
            o.location = (0.0, o.location.y * k, o.location.z)
    cam = _bpy.data.objects.new("_sign_cam", _bpy.data.cameras.new("_sign_cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = w
    cam.location = (0.0, 0.0, 10.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    from pbr_bake import set_engine
    set_engine(prefer_eevee=True)
    scene.render.resolution_x = 1024
    scene.render.resolution_y = max(16, int(round(1024 * h / w)))
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.view_settings.view_transform = "Standard"
    except TypeError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene.render.filepath = path
    _bpy.ops.render.render(write_still=True)
    for o in objs + [cam]:
        _bpy.data.objects.remove(o, do_unlink=True)
    scene.render.film_transparent = False
    return path


def add_sign_overlay(mat, img):
    nt = mat.node_tree
    if "CSH_SIGN" in nt.nodes:
        return
    old = nt.nodes["CSH_COLOR"]
    old.name = "CSH_COLOR_BASE"
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "SignUV"
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.name = "CSH_SIGN"
    tex.image = img
    tex.extension = "CLIP"
    tex.interpolation = "Cubic"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    g = palette._G(nt)
    mix = g.mix("MIX", tex.outputs["Alpha"], old, tex.outputs["Color"], name="CSH_COLOR")
    nt.links.new(palette.node_out(mix), nt.nodes["CSH_BSDF"].inputs["Base Color"])


def make_object(mesh_data, collection):
    """Like pbr_bake.make_object but keeps the explicit winding (no island re-orientation)."""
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
        me.materials.append(palette.ensure_pbr_material(z))
    obj = _bpy.data.objects.new(mesh_data.name, me)
    collection.objects.link(obj)
    return obj, zones


def triangulate(obj):
    import bmesh
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    me.update()


def setup_uvs(obj, zones):
    """UVMap (bake target, channel 0) + SignUV (planar on the sign face: u right-to-left in X seen from +Y)."""
    me = obj.data
    bake_uv = me.uv_layers.new(name="UVMap")
    sign_idx = [i for i, z in enumerate(zones) if z in SIGN_ZONES]
    if sign_idx:
        suv = me.uv_layers.new(name="SignUV")
        for si in sign_idx:
            polys = [p for p in me.polygons if p.material_index == si]
            xs = [me.vertices[v].co.x for p in polys for v in p.vertices]
            zs = [me.vertices[v].co.z for p in polys for v in p.vertices]
            x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
            for p in polys:
                for li in p.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    # face looks to +Y: viewer's right = +X  (camera at +Y looking -Y sees +X on the LEFT)
                    suv.data[li].uv = ((x1 - co.x) / (x1 - x0), (co.z - z0) / (z1 - z0))
    me.uv_layers.active = bake_uv
    try:
        bake_uv.active_render = True
    except AttributeError:
        pass
    return sign_idx


def enlarge_sign_islands(obj, sign_idx):
    import bmesh
    import bpy as _bpy
    if not sign_idx:
        return
    _bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(obj.data)
    uvl = bm.loops.layers.uv["UVMap"]
    faces = [f for f in bm.faces if f.material_index in sign_idx]
    us = [l[uvl].uv.copy() for f in faces for l in f.loops]
    cu = sum(u.x for u in us) / len(us)
    cv = sum(u.y for u in us) / len(us)
    for f in faces:
        for l in f.loops:
            uv = l[uvl].uv
            uv.x = cu + (uv.x - cu) * SIGN_UV_SCALE
            uv.y = cv + (uv.y - cv) * SIGN_UV_SCALE
    bmesh.update_edit_mesh(obj.data)
    for f in bm.faces:
        f.select = True
    try:
        _bpy.ops.uv.select_all(action="SELECT")
    except RuntimeError:
        pass
    _bpy.ops.uv.pack_islands(margin=0.004, rotate=False)
    _bpy.ops.object.mode_set(mode="OBJECT")


def make_lod(obj, ratio):
    import pbr_bake
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = obj.name + "_LOD1"
    lod.data.name = obj.name + "_LOD1"
    for coll in obj.users_collection:
        coll.objects.link(lod)
    mod = lod.modifiers.new("Decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    try:
        mod.use_collapse_triangulate = True
    except AttributeError:
        pass
    pbr_bake.apply_modifiers(lod)
    triangulate(lod)
    pbr_bake.shade(lod)
    return lod


def build_asset(mesh_data, kind, budget, args, out, sign_imgs):
    import bpy as _bpy
    import pbr_bake
    scene = _bpy.context.scene
    name = mesh_data.name
    folder = os.path.join(out, "fbx", name)
    os.makedirs(folder, exist_ok=True)
    coll = _bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    obj, zones = make_object(mesh_data, coll)
    for z, img in sign_imgs.items():
        if z in zones:
            add_sign_overlay(palette.ensure_pbr_material(z), img)
    triangulate(obj)
    sign_idx = setup_uvs(obj, zones)
    pbr_bake.shade(obj, sharp_deg=35.0)
    _bpy.context.view_layer.update()
    pbr_bake.smart_uv(obj, margin=0.004)
    enlarge_sign_islands(obj, sign_idx)
    paths = pbr_bake.bake_maps(obj, args.map_size, folder, samples=args.bake_samples)
    mat = pbr_bake.final_material(name, paths)
    pbr_bake.use_single_material(obj, mat)
    if "SignUV" in obj.data.uv_layers:
        obj.data.uv_layers.remove(obj.data.uv_layers["SignUV"])
    tris0 = pbr_bake.tri_count(obj)
    lod = make_lod(obj, 0.5)
    obj["csh_kind"] = kind
    obj["csh_tri_budget"] = budget
    tris, non_tri, vol, bb_min, bb_max, xform_ok = P._measure_blender(obj)
    row = validate(name, kind, budget, tris, bb_min, bb_max)
    row["lod1_tris"] = pbr_bake.tri_count(lod)
    row["texture"] = "%dx%d" % (args.map_size, args.map_size)
    row["maps"] = [os.path.relpath(p_, out).replace("\\", "/") for p_ in paths.values()]
    row["fbx"] = ["fbx/%s/%s.fbx" % (name, name), "fbx/%s/%s_LOD1.fbx" % (name, name)]
    if non_tri:
        row["issues"].append("%d non-triangle faces" % non_tri)
        row["ok"] = False
    if not xform_ok:
        row["issues"].append("rotation/scale not identity")
        row["ok"] = False
    if tris0 != tris:
        row["notes"].append("tri mismatch %d/%d" % (tris0, tris))
    return obj, lod, row


def _ground_mat(name, rgb, rough=0.9):
    import bpy as _bpy
    mat = _bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = rgb + (1.0,)
    b.inputs["Roughness"].default_value = rough
    return mat


def render_previews(pairs, out):
    """pairs: [(shop id, ext obj, int obj)]. Exterior 3/4 + interior shot per shop, on park grass."""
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
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    stage = _bpy.data.collections.new("_preview_stage")
    scene.collection.children.link(stage)
    me = _bpy.data.meshes.new("_grass")
    S = 120.0
    me.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(_ground_mat("_grass_mat", (0.20, 0.42, 0.12)))
    g = _bpy.data.objects.new("_grass", me)
    g.location = (0, 0, -0.005)
    stage.objects.link(g)
    pm = _bpy.data.meshes.new("_path")
    pm.from_pydata([(-3.5, 9, 0), (3.5, 9, 0), (3.5, 60, 0), (-3.5, 60, 0)], [], [(0, 1, 2, 3)])
    pm.materials.append(_ground_mat("_dirt_mat", (0.42, 0.28, 0.16)))
    path_obj = _bpy.data.objects.new("_path", pm)
    stage.objects.link(path_obj)
    sun = _bpy.data.objects.new("_sun", _bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 3.6
    sun.rotation_euler = (math.radians(42), math.radians(-14), math.radians(150))
    stage.objects.link(sun)
    lamp = _bpy.data.objects.new("_lamp", _bpy.data.lights.new("_lamp", "AREA"))
    lamp.data.energy = 900.0
    lamp.data.size = 8.0
    stage.objects.link(lamp)
    world = scene.world or _bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.62, 0.76, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    cam = _bpy.data.objects.new("_cam", _bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    shots = {
        "park_shop_picnic": (((24.0, 40.0, 15.0), (0.0, 0.0, 9.0), 32), ((2.5, 9.5, 5.2), (-3.0, -8.0, 3.6), 18)),
        "park_shop_popcorn": (((18.0, 34.0, 13.0), (0.0, 0.0, 10.5), 32), ((1.5, 7.2, 4.8), (-1.5, -6.0, 3.4), 16)),
        "park_shop_juice": (((20.0, 34.0, 12.0), (0.0, 0.0, 8.0), 30), ((7.5, 6.8, 5.4), (-4.0, -4.5, 3.2), 16)),
    }
    allm = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
    written = []
    for sid, ext, inn in pairs:
        path_obj.hide_render = sid == "park_shop_juice"
        for o in allm:
            o.hide_render = o not in (ext, inn)
        (cl, tg, lens), (cl2, tg2, lens2) = shots[sid]
        for tag, (loc, tgt, ln), interior in (("", (cl, tg, lens), False), ("_interior", (cl2, tg2, lens2), True)):
            cam.location = loc
            cam.data.lens = ln
            cam.data.clip_start = 0.1
            pbr_bake._look_at(cam, tgt)
            lamp.hide_render = not interior
            lamp.location = (0.0, 0.0, 9.5)
            lamp.rotation_euler = (0.0, 0.0, 0.0)
            p = os.path.join(out, "previews", sid + tag + ".png")
            scene.render.filepath = p
            _bpy.ops.render.render(write_still=True)
            written.append(p)
            print("saved preview: %s" % p, flush=True)
    for o in allm:
        o.hide_render = False
    return written


def run_blender(args):
    import bpy as _bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    t0 = time.time()
    shops = [(sid, fn()) for sid, fn in SHOPS if not args.only or sid in args.only]

    sign_imgs = {}
    for zone in SIGN_ZONES:
        p = render_sign_image(zone, os.path.join(out, "park_shops_signs", zone.replace("sign_", "park_shop_") +
                                                 "_sign.png"))
        img = _bpy.data.images.load(p, check_existing=False)
        img.alpha_mode = "STRAIGHT"
        sign_imgs[zone] = img
        print("sign art: %s" % p, flush=True)

    rows, pairs, records = [], [], {}
    for sid, shop in shops:
        strip_hidden(shop.ext, F)
        strip_hidden(shop.int, F)
        e, e_lod, r_e = build_asset(shop.ext, "ShopExterior", EXT_BUDGET, args, out, sign_imgs)
        i, i_lod, r_i = build_asset(shop.int, "ShopInterior", INT_BUDGET, args, out, sign_imgs)
        rows += [r_e, r_i]
        pairs.append((sid, e, i))
        records[sid] = shop_record(shop)
        print("[%s] built in %.0fs" % (sid, time.time() - t0), flush=True)
    failed = print_rows(rows, "Park shops, PBR (Blender %s)" % _bpy.app.version_string)

    blend_path = os.path.join(out, "park_shops.blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path, flush=True)
    ids = [r["id"] for r in rows]
    exported = [] if args.no_export else PP._export_assets(ids, out)
    previews = [] if args.no_previews else render_previews(pairs, out)

    report_path = os.path.join(out, "park_shops_report.json")
    with open(report_path, "w") as fh:
        json.dump({"blender": _bpy.app.version_string, "style": "stylized PBR, Crumbton palette",
                   "conventions": {"units": "1 stud", "pivot": "footprint centre, ground y=0",
                                   "front": "front door faces Roblox -Z", "axes": "Roblox (x,y,z) = Blender (x,z,-y)",
                                   "floor_top": F, "door_clear": [DOOR_W, DOOR_H],
                                   "mesh_offset": "MeshParts are centred on their bounding box: place each at "
                                                  "pivot * CFrame.new(bbox_centre_roblox)",
                                   "collision": "Box/Cylinder list in model-local Roblox space; yawDeg = "
                                                "CFrame.Angles(0, rad(yaw), 0); Cylinder = round plinth/stand "
                                                "(size = diameter x height x diameter)"},
                   "blend": os.path.relpath(blend_path, out).replace("\\", "/"),
                   "previews": [os.path.relpath(p_, out).replace("\\", "/") for p_ in previews],
                   "fbx_written": [os.path.relpath(p_, out).replace("\\", "/") for p_ in exported],
                   "assets": rows, "shops": records}, fh, indent=2)
    print("saved: %s" % report_path, flush=True)
    return failed


def run_dry(args):
    rows, records = [], {}
    for sid, fn in SHOPS:
        if args.only and sid not in args.only:
            continue
        shop = fn()
        rows += mesh_rows(shop)
        records[sid] = shop_record(shop)
        print("%s: %d collision boxes, %d interior" % (sid, len(shop.coll), len(shop.coll_int)))
    if args.dump:
        with open(args.dump, "w") as fh:
            json.dump({"assets": rows, "shops": records}, fh, indent=2)
    return print_rows(rows, "Park shops (dry run, raw tris after hidden-face strip)")


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the three Crumbton park shops.")
    p.add_argument("--out", help="output directory (assets/blender/out)")
    p.add_argument("--only", type=lambda s_: [x for x in s_.split(",") if x], default=[])
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--dump", help="dry run: write the layout json here")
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
