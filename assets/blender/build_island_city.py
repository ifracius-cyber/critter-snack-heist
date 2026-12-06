"""Crumbton island city kit: downtown mid-rises, apartment towers, storefront rows, the clock-tower plaza, the curving
seawall boardwalk, the wooden pier, beach dressing, the candy-striped lighthouse, harbor boats (incl. the snack ferry),
buoys and far horizon silhouettes. Sunny pastel art-deco, realistic PBR on the shared Crumbton maps (owner decision
2026-12-06: realistic world, cartoon critters). Original designs only. The island landmass itself (ground, roads,
cliffs, beaches, offshore rocks) is a separate kit (Assets/blender/out/crumbton_island/).

    blender --background --factory-startup --python build_island_city.py -- --out <dir>
    python build_island_city.py --dry-run          (tri counts, budgets, footprint checks; no Blender)

Flags (after --): --no-previews  --no-fail  --regen-textures

Conventions: 1 unit = 1 stud, Z up, front = Blender -Y (Roblox +Z at yaw 0), yaw = CFrame.Angles(0, rad(yaw), 0).
    Buildings: pivot = lot centre at ground (Roblox Y 0). Single-lot pieces fill the freed 36 x 40 house lots
        (body x -18..18, Blender y -16..18, front overhangs <= 2 more toward the street = Roblox local z <= +20).
        Double-lot = 84 wide (two lots + the 12-stud gap), triple-lot = 132 wide (a whole 3-lot strip block).
    Boardwalk: pivot = deck top on the centre line at the piece start, deck z 0, 12 wide (local y -6..6), posts to
        z -16. Straight runs local x 0..32. Curves turn left (toward +y) about (0, R); chain the next piece at the end
        pose given in _Layout.json. A right turn = the same curve placed from its end pose with yaw + 180.
    Pier, boats, buoys, lighthouse: pivot at the WATERLINE (Roblox Y = water level). Pier deck at +4.
    Beach props: pivot at sand level. Horizon: pivot at sea level, front -Y faces the island.
Windows are texture + a shallow 0.6 inset (DecoGlass tiling map, one window per 8 x 10 cell, raw UVs per bay).
Signs are blank boards (`*_Sign` / `*_SignBlade`, Trim sign_board); _Layout.json lists every plate centre/size/face.

Outputs (<out>/island_city/): <asset>.fbx + <asset>_LOD1.fbx, island_city_PartCentres.json, _Collision.json,
_Layout.json, island_city_report.json, island_city.blend, textures/*.png; preview <out>/previews/island_city.png
(contact sheet) + island_city_scene.png.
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
import build_den_settlement as S  # noqa: E402
import build_hollow_dressing as HD  # noqa: E402
import build_houses_streets as HS  # noqa: E402
from build_building_kit import MB, T, P, CORAL, MINT, PINK, PLASTER  # noqa: E402

NAME = "island_city"
G, FH, GZ = 14.0, 10.0, 15.0          # ground storey (mid-rise / tower), upper floor, shop-row ground storey
DEP = 0.6                              # window inset
GLASSF, CWOOD, PAVE, COAST, HORIZ = "DecoGlass", "CoastWood", "PlazaPaving", "Coast", "Horizon"
COAST_REGIONS = ["piling", "rope", "deck_teak", "hull_white", "hull_navy", "antifoul_red", "canvas", "life_ring",
                 "lens", "wet_stone", "verdigris", "clock_face", "buoy_stripe", "hedge", "fabric_coral", "stripe_teal"]
HORIZON_REGIONS = ["hill_green", "hill_rock", "hill_sand", "sky_back", "sky_front", "sky_pink", "sky_mint", "sky_cream",
                   "spire_gold"] + ["_h%d" % i for i in range(7)]
K.ATLASES[COAST] = COAST_REGIONS
K.ATLASES[HORIZ] = HORIZON_REGIONS
K.TILING.update({CWOOD: 8.0, PAVE: 16.0})
K.GROUP_MAT.update({"Lamp": COAST, "Sign": "Trim", "SignBlade": "Trim"})
TEXFILES = {
    GLASSF: {"Color": "island_glass_Color.png", "Normal": "island_glass_Normal.png",
             "Roughness": "island_glass_Roughness.png", "Metalness": "island_glass_Metalness.png"},
    CWOOD: {"Color": "island_wood_Color.png", "Normal": "island_wood_Normal.png", "Roughness": "island_wood_Roughness.png"},
    PAVE: {"Color": "island_paving_Color.png", "Normal": "island_paving_Normal.png", "Roughness": "island_paving_Roughness.png"},
    COAST: {"Color": "island_coast_Color.png", "Normal": "island_coast_Normal.png",
            "Roughness": "island_coast_Roughness.png", "Metalness": "island_coast_Metalness.png"},
    HORIZ: {"Color": "island_horizon_Color.png"},
}
# Stylized-realism pass (owner rule 2026-12-06): island-only weathered maps. Walls are ONE neutral stucco set tinted per
# colour family (SurfaceAppearance.Color in Studio), floor-aligned (20-stud tile: rain streaks hang from the sill lines);
# ground storeys use the IslBase set (z 0..16 once: street grime, splash, scuffs). Trim = island trim sheet with edge wear.
ISLTRIM, ISLPLASTER, CREAM_W = "IslTrim", "IslPlaster", "IslWallCream"
BUTTER_W, LILAC_W, SKY_W = "IslWallButter", "IslWallLilac", "IslWallSky"
# v2 (review): colour is BAKED into one Color map per pastel family (FBX imports carry no tint), shared Normal/Roughness.
WALL_TINTS = {"Coral": "#EE8569", "Mint": "#86D3B2", "Pink": "#F59DB6", "Cream": "#EFE0C0", "Butter": "#F5D36E",
              "Lilac": "#C6A2E2", "Sky": "#86C3EC"}
TEXFILES.update({
    "IslWall": {"Normal": "island_wall_Normal.png", "Roughness": "island_wall_Roughness.png"},
    "IslBase": {"Normal": "island_base_Normal.png", "Roughness": "island_base_Roughness.png"},
    ISLPLASTER: {"Color": "island_plaster_Color.png", "Normal": "island_plaster_Normal.png",
                 "Roughness": "island_plaster_Roughness.png"},
    ISLTRIM: {"Color": "island_trim_Color.png", "Normal": "island_trim_Normal.png", "Roughness": "island_trim_Roughness.png",
              "Metalness": "island_trim_Metalness.png"},
})
for _f, _d in TEXFILES.items():
    K.TEXSETS[_f] = dict(_d)
for _c in WALL_TINTS:
    TEXFILES["IslWall" + _c] = dict(TEXFILES["IslWall"], Color="island_wall_%s_Color.png" % _c.lower())
    TEXFILES["IslBase" + _c] = dict(TEXFILES["IslBase"], Color="island_base_%s_Color.png" % _c.lower())
    K.TEXSETS["IslWall" + _c] = dict(TEXFILES["IslWall" + _c])
    K.TEXSETS["IslBase" + _c] = dict(TEXFILES["IslBase" + _c])
    K.TILING["IslWall" + _c] = 20.0
    K.TILING["IslBase" + _c] = 16.0
K.TILING[ISLPLASTER] = 8.0
K.ATLASES[ISLTRIM] = K.REGIONS
K.GROUP_MAT.update({"Sign": ISLTRIM, "SignBlade": ISLTRIM})
K.TEXSETS[HORIZ].update(Normal="crumbton_plaster_Normal.png", Roughness="crumbton_plaster_Roughness.png")


def CW(r, group=COAST):
    assert r in COAST_REGIONS, r
    return "%s/%s" % (group, r)


def HZ(r):
    assert r in HORIZON_REGIONS, r
    return "%s/%s" % (HORIZ, r)


GLASS_SHOP, BRONZE, FMINT, IRON, GOLD = K.GLASS_SHOP, K.BRONZE, K.FRAME_MINT, K.IRON, K.GOLD
WOOD, STONE, MARBLE, RUBBER, TERRAZZO = K.WOOD, K.STONE, K.MARBLE, K.RUBBER, K.TERRAZZO
LAMP = CW("lens", "Lamp")
PASTELS = [P("paint_pink"), P("paint_butter"), P("paint_mint"), P("paint_sky"), P("paint_cream")]
STRIPES = [T("awning_coral"), T("awning_mint")]


# =============================================================== raw-UV faces + polygons
def _patch_uvs():
    orig = K.face_uvs

    def face_uvs(pts, fam, uv):
        if uv and uv[0] == "raw":
            return list(uv[1])
        return orig(pts, fam, uv)
    K.face_uvs = face_uvs


_patch_uvs()


def rawface(b, pts, fam, uvs, want):
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
    n = K._newell(pts)
    if K._dot(n, n) < 1e-18:
        return
    uvs = list(uvs)
    if want is not None and K._dot(n, want) < 0:
        pts, uvs = pts[::-1], uvs[::-1]
    b.faces.append((pts, fam, ("raw", uvs)))


def quad_y(y, xa, xb, za, zb):
    return [(xa, y, za), (xb, y, za), (xb, y, zb), (xa, y, zb)]


def guv(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def edges(poly):
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        a = (dx / L, dy / L)
        out.append((p, q, L, a, (a[1], -a[0])))
    return out


def offset_poly(poly, d):
    E = edges(poly)
    res = []
    for i in range(len(poly)):
        n1, n2 = E[i - 1][4], E[i][4]
        k = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
        res.append((poly[i][0] + d * (n1[0] + n2[0]) / k, poly[i][1] + d * (n1[1] + n2[1]) / k))
    return res


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rounded_rect(x0, x1, y0, y1, r, seg, corners=(1, 1, 1, 1)):
    pts = []
    for (cx, cy, a0, px, py), f in zip(((x0 + r, y0 + r, 180, x0, y0), (x1 - r, y0 + r, 270, x1, y0),
                                        (x1 - r, y1 - r, 0, x1, y1), (x0 + r, y1 - r, 90, x0, y1)), corners):
        if f and r > 0:
            for k in range(seg + 1):
                a = math.radians(a0 + 90.0 * k / seg)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        else:
            pts.append((px, py))
    return pts


def chamfer_rect(x0, x1, y0, y1, c, corners=(1, 1, 1, 1)):
    spec = (((x0, y0 + c), (x0 + c, y0)), ((x1 - c, y0), (x1, y0 + c)), ((x1, y1 - c), (x1 - c, y1)),
            ((x0 + c, y1), (x0, y1 - c)))
    sq = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    pts = []
    for (p, q), s, f in zip(spec, sq, corners):
        pts += [p, q] if f else [s]
    return pts


def circle(cx, cy, r, n, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cy + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def edge_class(on):
    if on[1] < -0.999:
        return "S"
    if on[0] > 0.999:
        return "E"
    if on[1] > 0.999:
        return "N"
    if on[0] < -0.999:
        return "W"
    return "D"


def poly_sweep(mb, poly, prof, z0, fams):
    """Sweep an (y, z) profile around a convex CCW footprint with mitred corners; y < 0 is outward."""
    E = edges(poly)
    n = len(poly)
    for j in range(len(prof) - 1):
        (ya, za), (yb, zb) = prof[j], prof[j + 1]
        ra, rb = offset_poly(poly, -ya), offset_poly(poly, -yb)
        f = fams[j] if isinstance(fams, (list, tuple)) else fams
        nd, nz = zb - za, -((-yb) - (-ya))
        for i, (p, q, L, a, on) in enumerate(E):
            i2 = (i + 1) % n
            mb.face([(ra[i][0], ra[i][1], z0 + za), (ra[i2][0], ra[i2][1], z0 + za), (rb[i2][0], rb[i2][1], z0 + zb),
                     (rb[i][0], rb[i][1], z0 + zb)], f, None, (on[0] * nd, on[1] * nd, nz))


COPING = [(0, 0), (-0.45, 0), (-0.45, 0.35), (-0.25, 0.55), (-0.25, 1.35), (-0.6, 1.35), (-0.6, 1.8), (0.5, 1.8), (0.5, 0.0)]
COPING1 = [(0, 0), (-0.45, 0), (-0.45, 1.8), (0.5, 1.8), (0.5, 0.0)]
CAP = 1.8


def bays_for(L, bw=6.0, pw=2.0, cp=None):
    cp = (2.5 if L > 12 else 1.2) if cp is None else cp
    n = int((L - 2 * cp + pw) // (bw + pw))
    if n <= 0:
        return []
    w = (L - 2 * cp - (n - 1) * pw) / n
    return [(cp + i * (w + pw), cp + i * (w + pw) + w) for i in range(n)]


# =============================================================== facade pieces (local: plane y 0, outward -y, u = x)
def sign_board(b, x0, x1, z0, z1, lod, depth=0.45, y0=0.0, group="Sign"):
    b.rect_y(y0 - depth, x0, x1, z0, z1, -1, T("sign_board", group), "fit")
    b.box(x0, y0 - depth, z0, x1, y0, z1, T("cast_stone", group), "+z-z-x+x")
    if lod == 0:
        b.rect_y(y0 - depth - 0.01, x0, x1, z1 - 0.14, z1, -1, T("gold", group))
        b.rect_y(y0 - depth - 0.01, x0, x1, z0, z0 + 0.14, -1, T("gold", group))


def shop_glass(b, xa, xb, oz, lod):
    gy = 1.2
    K.reveal(b, xa, xb, 0.0, oz, 0.0, gy, PLASTER, sill=False)
    b.rect_z(0.01, xa, xb, 0.0, 0.6, 1, TERRAZZO)
    b.rect_y(0.6, xa, xb, 0.0, 1.4, -1, TERRAZZO)
    b.rect_z(1.4, xa, xb, 0.6, gy, 1, TERRAZZO)
    b.rect_y(gy, xa, xb, 1.4, oz, -1, GLASS_SHOP, "fit")
    K.frame_ring(b, xa, xb, 1.4, oz, gy - 0.2, 0.2, 0.3, BRONZE)
    if lod == 0:
        for k in (1, 2):
            xc = xa + (xb - xa) * k / 3.0
            b.box(xc - 0.1, gy - 0.16, 1.4, xc + 0.1, gy, oz, BRONZE, "-y-x+x")
        b.box(xa, gy - 0.16, oz - 1.7, xb, gy, oz - 1.5, BRONZE, "-y+z-z")


def shop_unit(b, w, gz, wall, lod, stripe, aw_depth=3.6):
    """One snack shop, w wide: display window, recessed door, striped awning, blank sign board above."""
    oz = gz - 4.6
    ga, gb, da, db = 1.0, w - 6.5, w - 5.5, w - 1.5
    if lod > 0:
        b.rect_y(0, 0, w, 0, gz, -1, wall)
        b.rect_y(-0.05, ga, gb, 0.0, oz, -1, GLASS_SHOP, "fit")
        b.rect_y(-0.05, da, db, 0.0, 9.2, -1, WOOD, "fit")
    else:
        K.wall_holes(b, 0, w, 0, gz, [(ga, gb, 0.0, oz), (da, db, 0.0, 9.2)], wall)
        shop_glass(b, ga, gb, oz, lod)
        HS.door(b, da, db, 9.2, lod)
    aw = MB()
    K.p_awning(aw, w=db - ga + 0.4, depth=aw_depth, top=2.6, drop=1.8, stripe=stripe, lod=lod)
    b.add(aw, (ga - 0.2, 0.0, oz - 2.3))
    sign_board(b, 0.5, w - 0.5, oz + 0.9, oz + 3.1, lod)


def storefront(b, L, gz, wall, lod):
    oz = gz - 4.6
    if lod > 0:
        b.rect_y(0, 0, L, 0, gz, -1, wall)
        b.rect_y(-0.05, 0.8, L - 0.8, 0.0, oz, -1, GLASS_SHOP, "fit")
        return
    K.wall_holes(b, 0, L, 0, gz, [(0.8, L - 0.8, 0.0, oz)], wall)
    shop_glass(b, 0.8, L - 0.8, oz, lod)


def shop_run(b, L, gz, wall, lod, x0=0.0, walls=None, unit=16.0, aw_depth=3.6):
    n = int(L // unit) if L >= 14 else 0
    sub = MB()
    if n == 0:
        if L >= 8:
            storefront(sub, L, gz, wall, lod)
        else:
            sub.rect_y(0, 0, L, 0, gz, -1, wall)
    else:
        uw = L / n
        for i in range(n):
            u = MB()
            shop_unit(u, uw, gz, (walls or [wall])[i % len(walls or [wall])], lod, STRIPES[i % 2], aw_depth)
            sub.add(u, (i * uw, 0.0, 0.0))
    b.add(sub, (x0, 0.0, 0.0))


def lobby_entrance(b, gz, wall, lod):
    """14-wide deco entrance: 8 x 11.6 recessed doorway, double doors + transom, stepped surround, canopy, name plate."""
    da, db, top = 3.0, 11.0, 11.6
    if lod > 0:
        b.rect_y(0, 0, 14, 0, gz, -1, wall)
        b.rect_y(-0.05, da, db, 0.0, top, -1, GLASS_SHOP, "fit")
    else:
        K.wall_holes(b, 0, 14, 0, gz, [(da, db, 0.0, top)], wall)
        K.reveal(b, da, db, 0.0, top, 0.0, 1.6, PLASTER, sill=False)
        b.rect_z(0.01, da, db, 0.0, 1.6, 1, TERRAZZO)
        for x in (da, 7.0):
            leaf = MB()
            K.p_door_leaf(leaf, w=4.0, h=9.6, lod=lod)
            b.add(leaf, (x, 1.35, 0.0))
        b.rect_y(1.6, da, db, 9.6, top, -1, GLASS_SHOP, "fit")
        for k in (1, 2, 3):
            xc = da + 2.0 * k
            b.box(xc - 0.08, 1.45, 9.6, xc + 0.08, 1.6, top, BRONZE, "-y-x+x")
        for e, dz in ((0.6, 0.35), (1.3, 0.75)):
            b.box(da - e, -dz, 0.0, da - e + 0.65, 0.0, top + e, PLASTER, "-y-x+x+z")
            b.box(db + e - 0.65, -dz, 0.0, db + e, 0.0, top + e, PLASTER, "-y-x+x+z")
            b.box(da - e, -dz, top + e - 0.65, db + e, 0.0, top + e, PLASTER, "-y+z-z")
    b.box(0.5, -3.0, 11.9, 13.5, 0.0, 12.6, PLASTER, "-x+x-y+z-z")
    if lod == 0:
        b.box(0.45, -3.1, 12.05, 13.55, -3.0, 12.45, GOLD, "-y-x+x")
    sign_board(b, 2.5, 11.5, 12.6, 13.5, lod, depth=0.3, y0=-2.5)


def side(b, L, z0, z1, mode, wall, lod, nfl=0, arc0=0.0, opts=None):
    opts = opts or {}
    if mode == "none":
        return
    if mode in ("plain", "gplain"):
        b.rect_y(0, 0, L, z0, z1, -1, wall)
        if mode == "gplain" and lod == 0 and z0 < 0.5 and L > 2:
            b.box(0, -0.25, 0, L, 0, 1.2, PLASTER, "-y+z")
        return
    if mode == "shop":
        shop_run(b, L, z1, wall, lod, aw_depth=opts.get("aw", 1.8))
        return
    if mode == "lobby":
        c = L / 2.0
        if L < 15:
            shop_run(b, L, z1, wall, lod)
            return
        sub = MB()
        lobby_entrance(sub, z1, wall, lod)
        b.add(sub, (c - 7.0, 0.0, 0.0))
        for xa, xb in ((0.0, c - 7.0), (c + 7.0, L)):
            if xb - xa > 0.05:
                shop_run(b, xb - xa, z1, wall, lod, x0=xa)
        return
    wz0 = z0
    if mode == "bays":
        bays = opts.get("bays") or bays_for(L)
        if not bays:
            side(b, L, z0, z1, "plain", wall, lod)
            return
        wz1 = wz0 + nfl * FH
        if lod > 0:
            b.rect_y(0, 0, L, z0, z1, -1, wall)
            for i, (ua, ub) in enumerate(bays):
                u0 = 0.5 * (i % 2)
                rawface(b, quad_y(-0.08, ua, ub, wz0, wz1), GLASSF, guv(u0, u0 + 0.5, 0, nfl * 0.5), (0, -1, 0))
            return
        K.wall_holes(b, 0, L, z0, z1, [(ua, ub, wz0, wz1) for ua, ub in bays], wall)
        for i, (ua, ub) in enumerate(bays):
            K.reveal(b, ua, ub, wz0, wz1, 0.0, DEP, wall)
            u0 = 0.5 * (i % 2)
            rawface(b, quad_y(DEP, ua, ub, wz0, wz1), GLASSF, guv(u0, u0 + 0.5, 0, nfl * 0.5), (0, -1, 0))
            for k in range(nfl):
                zs = wz0 + k * FH + 2.75
                b.box(ua, DEP - 0.32, zs, ub, DEP, zs + 0.22, PLASTER, "-y+z")
        if opts.get("ribs", True):
            for i in range(len(bays) - 1):
                xm = (bays[i][1] + bays[i + 1][0]) / 2.0
                b.box(xm - 0.22, -0.3, wz0 - 0.6, xm + 0.22, 0.0, min(z1, wz1 + 0.8), PLASTER, "-y-x+x+z-z")
        return
    if mode == "punch":
        wins = bays_for(L, bw=opts.get("w", 4.2), pw=3.8, cp=2.6)
        if not wins:
            side(b, L, z0, z1, "plain", wall, lod)
            return
        holes = []
        for k in range(nfl):
            fz = wz0 + k * FH
            vb = 0.5 * (k % 2)
            for i, (ua, ub) in enumerate(wins):
                za, zb = fz + 2.9, fz + 9.2
                u0 = 0.5 * (i % 2)
                uvs = guv(u0 + 0.04, u0 + 0.46, vb + 0.145, vb + 0.47)
                if lod > 0:
                    rawface(b, quad_y(-0.08, ua, ub, za, zb), GLASSF, uvs, (0, -1, 0))
                    continue
                holes.append((ua, ub, za, zb))
                K.reveal(b, ua, ub, za, zb, 0.0, 0.5, PLASTER)
                rawface(b, quad_y(0.5, ua, ub, za, zb), GLASSF, uvs, (0, -1, 0))
                b.box(ua - 0.3, -0.35, za - 0.3, ub + 0.3, 0.0, za, PLASTER, "-y+z-z-x+x")
        if lod > 0:
            b.rect_y(0, 0, L, z0, z1, -1, wall)
        else:
            K.wall_holes(b, 0, L, z0, z1, holes, wall)
        return
    if mode == "ribbon":
        holes = []
        for k in range(nfl):
            fz = wz0 + k * FH
            vb = 0.5 * (k % 2)
            za, zb = fz + 2.9, fz + 9.2
            uvs = guv(arc0 / 16.0, (arc0 + L) / 16.0, vb + 0.145, vb + 0.47)
            if lod > 0:
                rawface(b, quad_y(-0.08, 0, L, za, zb), GLASSF, uvs, (0, -1, 0))
                continue
            holes.append((0.0, L, za, zb))
            b.rect_z(zb, 0, L, 0, 0.45, -1, wall)
            b.rect_z(za, 0, L, 0, 0.45, 1, PLASTER)
            rawface(b, quad_y(0.45, 0, L, za, zb), GLASSF, uvs, (0, -1, 0))
            b.box(0, -0.2, za - 0.3, L, 0, za, PLASTER, "-y+z-z")
        if lod > 0:
            b.rect_y(0, 0, L, z0, z1, -1, wall)
        else:
            K.wall_holes(b, 0, L, z0, z1, holes, wall)
        return
    raise ValueError(mode)


TIERS = []          # (bbox, z0, z1) of LOD0 tiers, for collision


BAND = [(0, 0), (-0.32, 0), (-0.32, 1.4), (0, 1.4)]
SHOP_TRIM = {CORAL: MINT, MINT: CORAL, PINK: SKY_W, BUTTER_W: SKY_W, LILAC_W: BUTTER_W, SKY_W: CORAL, CREAM_W: MINT}


def tier(mb, poly, z0, z1, wall, lod, modes, nfl=0, opts=None, coping=True, roof=True, collide=True, band=None):
    E = edges(poly)
    arc = 0.0
    for (p, q, L, a, on) in E:
        c = edge_class(on)
        m = modes if isinstance(modes, str) else modes.get(c, modes.get("*", "plain"))
        sub = MB()
        side(sub, L, z0, z1, m, wall, lod, nfl, arc, (opts or {}).get(c))
        mb.add(sub, (p[0], p[1], 0.0), a, (-on[0], -on[1]))
        arc += L
    top = z1
    if band:                                      # contrasting deco trim bands (read from 300 studs)
        poly_sweep(mb, poly, BAND, z1 - 2.1, band)
        for k in range(4, nfl, 4):
            poly_sweep(mb, poly, BAND, z0 + k * FH + 0.6, band)
    if coping:
        poly_sweep(mb, poly, COPING if lod == 0 else COPING1, z1, PLASTER)
        top = z1 + CAP
    if roof:
        mb.face([(x, y, z1 + 0.03) for x, y in offset_poly(poly, -0.5)], RUBBER, None, (0, 0, 1))
    if collide and lod == 0:
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        TIERS.append(((min(xs), min(ys), max(xs), max(ys)), z0, top))


def belt(mb, poly, z):
    poly_sweep(mb, poly, K.BELT_PROFILE, z - 0.8, PLASTER)


def ziggurat(mb, cx, cy, hw, hd, z, steps, sh, inset, fam, lod):
    for s in range(steps):
        x0, x1, y0, y1 = cx - hw + s * inset, cx + hw - s * inset, cy - hd + s * inset, cy + hd - s * inset
        mb.box(x0, y0, z + s * sh, x1, y1, z + (s + 1) * sh, fam, "-x+x-y+y+z")
        if lod == 0:
            mb.box(x0 - 0.15, y0 - 0.15, z + (s + 1) * sh - 0.3, x1 + 0.15, y1 + 0.15, z + (s + 1) * sh, GOLD, "-x+x-y+y-z")
    return z + steps * sh


def spire(mb, cx, cy, z, h, r, lod):
    seg = 8 if lod == 0 else 5
    H.cyl_z(mb, cx, cy, z, z + h * 0.12, r * 1.7, seg, GOLD, r1=r, st=False)
    H.cyl_z(mb, cx, cy, z + h * 0.12, z + h, r, seg, GOLD, r1=0.04, st=False)
    H.sphere(mb, cx, cy, z + h * 0.32, r * 1.9, r * 1.9, r * 1.9, seg, 4 if lod == 0 else 3, GOLD, st=False)
    if lod == 0:
        for zz in (0.5, 0.66):
            zr = z + h * zz
            rr = r * (1.0 - zz) + 0.3
            H.cyl_z(mb, cx, cy, zr, zr + 0.35, rr + 0.5, seg, GOLD, st=False, top=GOLD, bottom=GOLD)


def sunburst(b, cx, y, cz, r0, r1, n, fam, span=180.0, a0=0.0):
    for k in range(n):
        ang = math.radians(a0 + span * (k + 0.5) / n)
        da = math.radians(span / n * 0.28)
        b.face([(cx + r0 * math.cos(ang - da), y, cz + r0 * math.sin(ang - da)), (cx + r1 * math.cos(ang), y, cz + r1 * math.sin(ang)),
                (cx + r0 * math.cos(ang + da), y, cz + r0 * math.sin(ang + da))], fam, None, (0, -1, 0))


def roof_clutter(mb, lod, spots, z):
    for i, (x, y) in enumerate(spots):
        if i == 0:
            cap = MB()
            K.p_roof_cap(cap, w=6.0, d=5.0, h=5.0, lod=lod)
            mb.add(cap, (x, y, z))
        elif lod == 0:
            mb.box(x, y, z, x + 3.0, y + 2.0, z + 1.6, RUBBER, "-x+x-y+y+z")


def mini_tank(mb, x, y, z, lod, r=1.7, h=3.6):
    """Compact rooftop water tank on an iron stand (fits setback terraces)."""
    seg = 10 if lod == 0 else 6
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box(x + sx * r * 0.7 - 0.15, y + sy * r * 0.7 - 0.15, z, x + sx * r * 0.7 + 0.15, y + sy * r * 0.7 + 0.15, z + 2.2,
                   IRON, "-x+x-y+y")
    mb.box(x - r - 0.2, y - r - 0.2, z + 2.2, x + r + 0.2, y + r + 0.2, z + 2.5, IRON, "-x+x-y+y+z-z")
    H.cyl_z(mb, x, y, z + 2.5, z + 2.5 + h, r, seg, K.TANK)
    H.cyl_z(mb, x, y, z + 2.5 + h, z + 3.7 + h, r + 0.15, seg, RUBBER, r1=0.1, st=False)


def terrace(mb, poly, z, lod, planters=4, seed=0):
    """Setback roof terrace: iron rail on the coping, planter boxes with clipped shrubs inside."""
    ring = offset_poly(poly, -0.2)
    n = len(ring)
    if lod == 0:
        for x, y in ring:
            mb.box(x - 0.1, y - 0.1, z + CAP, x + 0.1, y + 0.1, z + CAP + 2.4, IRON, "-x+x-y+y")
        S.ttube(mb, [(x, y, z + CAP + 2.4) for x, y in ring + ring[:1]], [0.12] * (n + 1), 4, FMINT)
        S.ttube(mb, [(x, y, z + CAP + 1.2) for x, y in ring + ring[:1]], [0.06] * (n + 1), 4, IRON)
    inner = offset_poly(poly, -1.6)
    E = edges(inner)
    rng = random.Random(seed)
    for k in range(planters):
        p, q, L, a, on = E[k % len(E)]
        t = 0.25 + 0.5 * rng.random()
        cx, cy = p[0] + a[0] * L * t, p[1] + a[1] * L * t
        mb.box(cx - 1.4, cy - 0.7, z, cx + 1.4, cy + 0.7, z + 1.2, STONE, "-x+x-y+y+z")
        if lod == 0:
            S.blob(mb, (cx, cy, z + 1.15), (1.35, 0.7, 0.9), 8, 4, CW("hedge"), 900 + seed * 10 + k, lump=0.15, zclip=z + 1.1)


def light_fins(mb, cx, cy, hw, z0, z1, lod, n_side=2):
    """Deco crown lighting fins: plaster blades on the crown faces with a glowing Lamp strip on each outer edge."""
    for k in range(4):
        fin = MB()
        for j in range(n_side):
            x = -hw * 0.55 + hw * 1.1 * j / max(1, n_side - 1)
            fin.box(x - 0.25, -hw - 1.4, z0, x + 0.25, -hw + 0.2, z1, PLASTER, "-y-x+x+z")
            fin.box(x - 0.12, -hw - 1.55, z0 + 0.6, x + 0.12, -hw - 1.4, z1 - 0.3, LAMP, "-y-x+x+z")
        mb.faces += S.placed(H.rotate_mb(fin, 90 * k), cx, cy).faces


# =============================================================== mid-rise blocks (G + 4..7 floors)
def isl_midrise_a(lod):
    """Streamline corner block, 6 storeys: rounded front corners with ribbon windows, central deco pylon."""
    mb = MB()
    nfl, top = 5, G + 5 * FH
    poly = rounded_rect(-18, 18, -16, 18, 6, 4 if lod == 0 else 2, (1, 1, 0, 0))
    tier(mb, poly, 0, G, CORAL, lod, dict(S="lobby", E="shop", N="gplain", W="gplain", D="gplain"), coping=False, roof=False)
    belt(mb, poly, G)
    tier(mb, poly, G, top, CORAL, lod, dict(S="bays", E="bays", N="punch", W="bays", D="ribbon"), nfl=nfl,
         opts=dict(S=dict(bays=[(1.0, 8.0), (16.0, 23.0)])), band=MINT)
    mb.box(-3, -16.9, G - 0.8, 3, -16, top + 7, PLASTER, "-y-x+x+z")
    if lod == 0:
        mb.box(-1.6, -17.05, G + 2, 1.6, -16.9, top + 4, FMINT, "-y-x+x+z-z")
        for x in (-2.4, 2.1):
            mb.box(x, -17.1, G + 1, x + 0.3, -16.9, top + 6, PLASTER, "-y-x+x+z-z")
        sunburst(mb, 0.0, -17.2, top + 7.6, 0.8, 2.6, 7, GOLD)
    mb.box(-3.3, -17.2, top + 7, 3.3, -15.7, top + 7.6, GOLD, "-x+x-y+y+z")
    roof_clutter(mb, lod, [(4.0, 6.0), (-12.0, 8.0), (-8.0, 2.0)], top + 0.03)
    return mb


def isl_midrise_b(lod):
    """Setback block, 8 storeys: 6-storey base, 2-storey setback crowned by a stepped sunburst parapet, water tank."""
    mb = MB()
    poly = rect(-18, 18, -16, 18)
    tier(mb, poly, 0, G, MINT, lod, dict(S="lobby", E="shop", N="gplain", W="gplain"), coping=False, roof=False)
    belt(mb, poly, G)
    tier(mb, poly, G, G + 50, MINT, lod, dict(S="bays", E="bays", W="bays", N="punch"), nfl=5, band=CORAL)
    p2 = rect(-13, 13, -11, 15)
    tier(mb, p2, 64, 84, MINT, lod, "bays", nfl=2, band=CORAL)
    cr = MB()
    K.p_parapet_crown(cr, w=16.0, sunburst=True, lod=lod)
    mb.add(cr, (-8.0, -10.55, 84 + CAP))
    tank = MB()
    K.p_water_tank(tank, lod=lod)
    mb.add(tank, (6.0, 9.0, 84.03))
    for x, y in ((-18, -16), (18, -16)):
        sx = 1 if x > 0 else -1
        mb.box(x - sx * 1.2, y - 0.6, 64, x + sx * 0.6, y + 1.2, 68.5, PLASTER, "-x+x-y+y+z")
        if lod == 0:
            H.sphere(mb, x - sx * 0.3, y + 0.3, 69.3, 0.8, 0.8, 0.8, 8, 4, GOLD, st=False)
    roof_clutter(mb, lod, [(-14.0, 10.0), (12.0, -8.0)], 64.03)
    return mb


def isl_midrise_c(lod):
    """Deco apartment slab (double lot, 84 wide), 6 storeys: central entrance frontispiece, Juliet balconies."""
    mb = MB()
    nfl, top = 5, G + 50
    poly = rect(-42, 42, -16, 18)
    tier(mb, poly, 0, G, LILAC_W, lod, dict(S="lobby", E="shop", W="shop", N="gplain"), coping=False, roof=False)
    belt(mb, poly, G)
    left = bays_for(35.0)
    front = left + [(49.0 + a, 49.0 + b) for a, b in left]
    tier(mb, poly, G, top, LILAC_W, lod, dict(S="bays", E="bays", W="bays", N="punch"), nfl=nfl, opts=dict(S=dict(bays=front)),
         band=BUTTER_W)
    fp = rect(-7, 7, -18, -16)
    tier(mb, fp, G, top + 8, CREAM_W, lod, dict(S="bays", E="plain", W="plain", N="none"), nfl=nfl,
         opts=dict(S=dict(bays=[(2.5, 11.5)], ribs=False)), collide=False)
    zt = ziggurat(mb, 0.0, -16.0, 5.0, 2.2, top + 8 + CAP, 3, 1.6, 1.2, BUTTER_W, lod)
    H.cyl_z(mb, 0.0, -16.0, zt, zt + 9.0, 0.15, 6, IRON, st=False)
    if lod == 0:
        mb.box(0.15, -16.05, zt + 5.6, 3.2, -15.95, zt + 8.6, P("paint_coral"), "-y+y")
        for i, (ua, ub) in enumerate(front):
            if i % 2:
                continue
            for k in (1, 3):
                bal = MB()
                K.p_balcony(bal, w=ub - ua, depth=2.0, lod=lod)
                mb.add(bal, (-42.0 + ua, -16.0, G + k * FH + 2.75))
    roof_clutter(mb, lod, [(-30.0, 6.0), (24.0, 6.0), (-10.0, 10.0), (12.0, 10.0)], top + 0.03)
    return mb


def isl_midrise_d(lod):
    """Chamfered seaside hotel, 7 storeys: chamfered front corners, vertical blade sign, sunburst parapet."""
    mb = MB()
    nfl, top = 6, G + 60
    poly = chamfer_rect(-18, 18, -16, 18, 6, (1, 1, 0, 0))
    tier(mb, poly, 0, G, BUTTER_W, lod, dict(S="lobby", D="shop", E="shop", N="gplain", W="gplain"), coping=False, roof=False)
    belt(mb, poly, G)
    tier(mb, poly, G, top, BUTTER_W, lod, dict(S="bays", D="bays", E="punch", W="punch", N="bays"), nfl=nfl, band=SKY_W)
    blade = MB()
    z0, z1, ln = G + 5.0, G + 45.0, 4.4
    blade.rect_y(-0.4, 0.3, ln, z0, z1, -1, T("sign_board", "SignBlade"), "fit")
    blade.rect_y(0.4, 0.3, ln, z0, z1, 1, T("sign_board", "SignBlade"), "fit")
    blade.box(0.3, -0.4, z0, ln, 0.4, z1, T("cast_stone", "SignBlade"), "+x+z-z")
    blade.box(0.0, -0.25, z0 - 1.0, 0.6, 0.25, z1 + 1.0, T("iron_black", "SignBlade"), "-y+y+x+z-z")
    if lod == 0:
        for y, s in ((-0.41, -1), (0.41, 1)):
            blade.rect_y(y, 0.3, ln, z1 - 0.2, z1, s, T("gold", "SignBlade"))
            blade.rect_y(y, 0.3, ln, z0, z0 + 0.2, s, T("gold", "SignBlade"))
        H.sphere(blade, ln - 0.6, 0.0, z1 + 0.9, 0.7, 0.7, 0.7, 8, 4, T("gold", "SignBlade"), st=False)
    n = (-0.7071, -0.7071)
    mb.add(blade, (-15.0, -13.0, 0.0), n, (-n[1], n[0]))
    cr = MB()
    K.p_parapet_crown(cr, w=20.0, sunburst=True, lod=lod)
    mb.add(cr, (-10.0, -15.55, top + CAP))
    roof_clutter(mb, lod, [(-3.0, 8.0), (10.0, 10.0)], top + 0.03)
    return mb


# =============================================================== apartment towers (downtown skyline cluster)
def isl_tower_a(lod):
    """14 storeys: 3-storey podium, 10-storey shaft with corner pylons, 2-storey setback, stepped crown + needle spire."""
    mb = MB()
    pod = rect(-18, 18, -16, 18)
    tier(mb, pod, 0, G, SKY_W, lod, dict(S="lobby", E="shop", W="shop", N="gplain"), coping=False, roof=False)
    belt(mb, pod, G)
    tier(mb, pod, G, 34, SKY_W, lod, dict(S="bays", E="bays", W="bays", N="punch"), nfl=2, band=CORAL)
    sh = rect(-14, 14, -12, 16)
    tier(mb, sh, 34, 134, SKY_W, lod, "bays", nfl=10, band=CORAL)
    for x, y in ((-14, -12), (14, -12), (14, 16), (-14, 16)):
        mb.box(x - 1.3, y - 1.3, 34, x + 1.3, y + 1.3, 138.5, CORAL, "-x+x-y+y+z")
        if lod == 0:
            mb.box(x - 1.45, y - 1.45, 137.9, x + 1.45, y + 1.45, 138.5, GOLD, "-x+x-y+y-z")
    st = rect(-10, 10, -8, 12)
    tier(mb, st, 134, 154, SKY_W, lod, "bays", nfl=2, band=CORAL)
    zt = ziggurat(mb, 0.0, 2.0, 8.0, 8.0, 154 + CAP, 3, 4.0, 2.2, CORAL, lod)
    light_fins(mb, 0.0, 2.0, 8.0, 154 + CAP, zt - 1.0, lod)
    spire(mb, 0.0, 2.0, zt, 30.0, 0.8, lod)
    terrace(mb, sh, 134, lod, planters=4, seed=1)
    terrace(mb, pod, 34, lod, planters=6, seed=2)
    mini_tank(mb, 11.6, 13.4, 134.03, lod, r=1.4)
    if lod == 0:
        for k in range(4):
            sb = MB()
            sunburst(sb, 0.0, -10.65, 154 + CAP + 0.3, 1.0, 5.0, 9, GOLD)
            mb.faces += S.placed(H.rotate_mb(sb, 90 * k), 0.0, 2.0).faces
    roof_clutter(mb, lod, [(-16.0, 8.0)], 34.03)
    return mb


def isl_tower_b(lod):
    """12 storeys: rounded shaft with ribbon-window corners, fluted drum crown, verdigris dome and mast."""
    mb = MB()
    seg = 4 if lod == 0 else 2
    pod = rounded_rect(-18, 18, -16, 18, 4, seg)
    tier(mb, pod, 0, G, MINT, lod, dict(S="lobby", E="shop", W="shop", N="gplain", D="gplain"), coping=True, roof=True)
    terrace(mb, pod, G, lod, planters=5, seed=3)
    shp = rounded_rect(-15, 15, -13, 17, 5, seg)
    tier(mb, shp, G + CAP, G + CAP + 110, MINT, lod, dict(S="bays", E="bays", W="bays", N="bays", D="ribbon"), nfl=11, band=LILAC_W)
    z = G + CAP + 110
    dn = 16 if lod == 0 else 8
    tier(mb, circle(0.0, 2.0, 9.5, dn, math.pi / dn), z + CAP, z + CAP + 10, LILAC_W, lod, "ribbon", nfl=1)
    mini_tank(mb, 10.8, 12.8, z + 0.03, lod, r=1.3)
    z2 = z + 2 * CAP + 10
    tier(mb, circle(0.0, 2.0, 7.0, dn, math.pi / dn), z2, z2 + 5, CREAM_W, lod, "plain", roof=False)
    H.sphere(mb, 0.0, 2.0, z2 + 6.8, 7.2, 7.2, 6.5, dn, 6 if lod == 0 else 3, CW("verdigris"), z_min=z2 + 6.6)
    spire(mb, 0.0, 2.0, z2 + 12.8, 26.0, 0.6, lod)
    nf = 8 if lod == 0 else 4
    for k in range(nf):
        fin = MB()
        fin.box(9.3, -0.3, z - 6, 11.4, 0.3, z + 2 * CAP + 14, PLASTER, "-x+x-y+y+z")
        if lod == 0:
            fin.box(11.4, -0.15, z - 4, 11.7, 0.15, z + 2 * CAP + 13, LAMP, "+x-y+y+z")
        mb.faces += HD.xform(fin, yaw=360.0 * k / nf + 22.5, origin=(0.0, 2.0, 0.0)).faces
    return mb


def isl_tower_c(lod):
    """16 storeys: chamfered setback tower, stepped crown with four gold sunbursts, tall spire."""
    mb = MB()
    pod = chamfer_rect(-18, 18, -16, 18, 6)
    tier(mb, pod, 0, G, CORAL, lod, dict(S="lobby", D="shop", E="shop", W="shop", N="gplain"), coping=False, roof=False)
    belt(mb, pod, G)
    tier(mb, pod, G, 24, CORAL, lod, dict(S="bays", D="bays", E="bays", W="bays", N="punch"), nfl=1, band=MINT)
    shaft = chamfer_rect(-14, 14, -12, 16, 5)
    tier(mb, shaft, 24, 124, CORAL, lod, "bays", nfl=10, band=MINT)
    tier(mb, chamfer_rect(-11, 11, -9, 13, 4), 124, 154, CORAL, lod, "bays", nfl=3, band=MINT)
    terrace(mb, pod, 24, lod, planters=6, seed=4)
    terrace(mb, shaft, 124, lod, planters=4, seed=5)
    mini_tank(mb, 9.6, 12.6, 124.03, lod, r=1.2)
    tier(mb, chamfer_rect(-8, 8, -6, 10, 3), 154, 164, CREAM_W, lod, "bays", nfl=1)
    z = 164 + CAP
    for (h, c, dz) in ((6.0, 2.5, 4.2), (4.0, 1.5, 3.6), (2.5, 1.0, 3.0)):
        S.prism(mb, chamfer_rect(-h, h, 2 - h, 2 + h, c), z, z + dz, PLASTER if h > 3 else MINT)
        if lod == 0:
            poly_sweep(mb, chamfer_rect(-h, h, 2 - h, 2 + h, c), [(0, 0), (-0.2, 0), (-0.2, 0.3), (0, 0.3)], z + dz - 0.3, GOLD)
        z += dz
    for k in range(4):
        sb = MB()
        sunburst(sb, 0.0, -8.7, 164 + CAP + 0.2, 1.2, 6.2, 11 if lod == 0 else 5, GOLD)
        mb.faces += S.placed(H.rotate_mb(sb, 90 * k), 0.0, 2.0).faces
    light_fins(mb, 0.0, 2.0, 6.0, 164 + CAP, z - 1.0, lod)
    spire(mb, 0.0, 2.0, z, 30.0, 0.7, lod)
    return mb


# =============================================================== storefront rows (ground-floor snack shops)
def shoprow(lod, W, nunits, nfl, cols, uw=16.0, turret=False, billboard=False, east_shops=False):
    mb = MB()
    x0, y0 = -W / 2.0, -14.0
    top = GZ + nfl * FH
    margin = (W - nunits * uw) / 2.0
    for i in range(nunits):
        col = cols[i % len(cols)]
        u = MB()
        shop_unit(u, uw, GZ, col, lod, STRIPES[i % 2])
        side(u, uw, GZ, top, "punch", col, lod, nfl, opts=dict(w=4.6))
        u.box(0, -0.32, top - 2.1, uw, 0, top - 0.7, SHOP_TRIM.get(col, MINT), "-y+z-z")
        ux = x0 + margin + i * uw
        mb.add(u, (ux, y0, 0.0))
        cr = MB()
        if i % 2 == 0:
            K.p_parapet_crown(cr, w=uw - 4.0, sunburst=(i % 4 == 0), lod=lod)
            mb.add(cr, (ux + 2.0, y0 + 0.45, top + CAP))
        else:
            mb.box(ux + 3.0, y0 - 0.45, top + CAP, ux + uw - 3.0, y0 + 0.6, top + CAP + 2.2, col, "-x+x-y+y+z")
            if lod == 0:
                mb.box(ux + 2.8, y0 - 0.6, top + CAP + 2.2, ux + uw - 2.8, y0 + 0.75, top + CAP + 2.6, PLASTER)
    for xa in (x0, -x0 - margin):
        if margin > 0.05:
            mb.rect_y(y0, xa, xa + margin, 0, top, -1, cols[0])
    if margin >= 9 and lod == 0:
        sub = MB()
        HS.door(sub, 3.0, 7.0, 9.2, lod)
        mb.add(sub, (-x0 - margin, y0 - 0.01, 0.0))
    poly = rect(x0, -x0, y0, 18)
    tier(mb, poly, 0, GZ, cols[0], lod, dict(S="none", E="shop" if east_shops else "gplain", W="gplain", N="gplain"),
         coping=False, roof=False)
    belt(mb, poly, GZ)
    tier(mb, poly, GZ, top, cols[0], lod, dict(S="none", E="punch", W="punch", N="punch"), nfl=nfl)
    if turret:
        cx, cy = x0 + 4.5, y0 + 3.0
        cp = circle(cx, cy, 5.0, 12 if lod == 0 else 6, math.pi / 12)
        tier(mb, cp, 0, GZ, PINK, lod, "gplain", coping=False, roof=False, collide=False)
        tier(mb, cp, GZ, top + 6, PINK, lod, "ribbon", nfl=nfl, collide=False)
        H.sphere(mb, cx, cy, top + 6 + CAP, 4.6, 4.6, 4.2, 12 if lod == 0 else 6, 5 if lod == 0 else 3, FMINT,
                 z_min=top + 6 + CAP - 0.1)
        H.cyl_z(mb, cx, cy, top + 10.0 + CAP, top + 13.5 + CAP, 0.35, 6, GOLD, r1=0.05, st=False)
        H.sphere(mb, cx, cy, top + 10.3 + CAP, 0.6, 0.6, 0.6, 6, 3, GOLD, st=False)
    if billboard:
        zb = top + CAP
        for x in (-11.0, 11.0):
            for y in (-4.6, 0.0):
                mb.box(x - 0.25, y - 0.25, top + 0.03, x + 0.25, y + 0.25, zb + 12.0, IRON, "-x+x-y+y+z")
            if lod == 0:
                H.slanted_bar(mb, x - 0.12, x + 0.12, -4.6, zb + 1.0, 0.0, zb + 9.0, 0.2, IRON)
        sign_board(mb, -13.0, 13.0, zb + 4.0, zb + 12.5, lod, depth=0.5, y0=-5.0)
    roof_clutter(mb, lod, [(x0 + W * 0.7, 8.0), (x0 + W * 0.3, 10.0)], top + 0.03)
    return mb


def isl_shoprow_a(lod):
    """Triple-lot row (132 wide): 8 snack shops, 2 storeys, alternating pastel fronts and parapets."""
    return shoprow(lod, 132.0, 8, 1, [CORAL, MINT, BUTTER_W, LILAC_W, SKY_W, PINK])


def isl_shoprow_b(lod):
    """Double-lot row (84 wide): 4 shops, 3 storeys, round corner turret with mint cupola, apartment door."""
    return shoprow(lod, 84.0, 4, 2, [LILAC_W, CORAL, SKY_W, BUTTER_W], turret=True)


def isl_shoprow_c(lod):
    """Single-lot corner shop (36 wide): shops on two faces, 2 storeys, rooftop billboard frame (blank board)."""
    return shoprow(lod, 36.0, 2, 1, [SKY_W, CORAL], billboard=True, east_shops=True)


# =============================================================== plaza
def clock_face(b, cx, y, cz, r, lod, hour=10.2, minute=2.0):
    n = 20 if lod == 0 else 10
    pts = [(cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    b.face([(x, y, z) for x, z in pts], CW("clock_face"), ("st", [((x - cx) / (2 * r) + 0.5, (z - cz) / (2 * r) + 0.5)
                                                                for x, z in pts]), (0, -1, 0))
    r2 = r + 0.45
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        b.face([(cx + r * math.cos(a0), y - 0.15, cz + r * math.sin(a0)), (cx + r2 * math.cos(a0), y - 0.15, cz + r2 * math.sin(a0)),
                (cx + r2 * math.cos(a1), y - 0.15, cz + r2 * math.sin(a1)), (cx + r * math.cos(a1), y - 0.15, cz + r * math.sin(a1))],
               GOLD, None, (0, -1, 0))
    for hrs, ln, w in ((hour / 12.0, r * 0.55, 0.22), (minute / 12.0, r * 0.82, 0.14)):
        a = math.pi / 2 - 2 * math.pi * hrs
        d, e = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        b.face([(cx - e[0] * w, y - 0.08, cz - e[1] * w), (cx + e[0] * w, y - 0.08, cz + e[1] * w),
                (cx + d[0] * ln, y - 0.08, cz + d[1] * ln)], IRON, None, (0, -1, 0))


def isl_clock_tower(lod):
    """Downtown plaza clock tower, ~52 tall: stepped plinth, mint fluted shaft, four dials, stepped crown, spire."""
    b = MB()
    b.box(-5.5, -5.5, 0, 5.5, 5.5, 0.8, PLASTER, "-x+x-y+y+z")
    b.box(-4.6, -4.6, 0.8, 4.6, 4.6, 2.0, PLASTER, "-x+x-y+y+z")
    b.box(-3.5, -3.5, 2.0, 3.5, 3.5, 30.0, MINT, "-x+x-y+y")
    for x, y in ((-3.5, -3.5), (3.5, -3.5), (3.5, 3.5), (-3.5, 3.5)):
        b.box(x - 0.7, y - 0.7, 2.0, x + 0.7, y + 0.7, 31.0, PLASTER, "-x+x-y+y+z")
    for z in (10.0, 20.0):
        b.box(-3.8, -3.8, z, 3.8, 3.8, z + 0.6, PLASTER, "-x+x-y+y+z-z")
    b.box(-4.3, -4.3, 30.0, 4.3, 4.3, 38.0, PLASTER, "-x+x-y+y-z")
    for k in range(4):
        f = MB()
        clock_face(f, 0.0, -4.32, 34.0, 2.9, lod)
        if lod == 0:
            for xr in (-1.4, 0.0, 1.4):
                f.box(xr - 0.18, -3.75, 3.0, xr + 0.18, -3.5, 29.0, PLASTER, "-y-x+x+z-z")
            f.rect_y(-3.51, -1.0, 1.0, 3.0, 8.5, -1, WOOD, "fit")
            f.box(-1.4, -3.9, 8.5, 1.4, -3.5, 9.1, GOLD, "-y-x+x+z-z")
        b.faces += H.rotate_mb(f, 90 * k).faces
    zt = ziggurat(b, 0.0, 0.0, 4.6, 4.6, 38.0, 3, 1.6, 1.0, MINT, lod)
    b.box(-1.9, -1.9, zt, 1.9, 1.9, zt + 3.0, PLASTER, "-x+x-y+y+z")
    spire(b, 0.0, 0.0, zt + 3.0, 9.0, 0.45, lod)
    return b


def isl_planter_long(lod):
    """16 x 4 deco planter bench: cast body, wood seat ledges both sides, clipped hedge, flowers."""
    b = MB()
    b.box(-8, -2, 0, 8, 2, 2.0, PLASTER, "-x+x-y+y")
    b.box(-8.25, -2.25, 2.0, 8.25, 2.25, 2.35, MARBLE, "-x+x-y+y-z")
    b.rect_z(2.2, -7.7, 7.7, -1.7, 1.7, 1, RUBBER)
    for s in (-1, 1):
        b.box(-7.5, s * 2.25, 1.55, 7.5, s * 3.25, 1.8, WOOD, "-x+x-y+y+z-z")
        for x in (-6.0, 0.0, 6.0):
            b.box(x - 0.15, s * 2.0, 0.0, x + 0.15, s * 3.0, 1.55, IRON, "-x+x-y+y" if lod == 0 else "-y+y")
    if lod == 0:
        b.box(-8.02, -2.02, 0.0, 8.02, 2.02, 0.35, TERRAZZO, "-x+x-y+y+z")
    S.blob(b, (0.0, 0.0, 2.2), (7.4, 1.6, 1.5), 16 if lod == 0 else 8, 6 if lod == 0 else 3, CW("hedge"), 811, lump=0.12, zclip=2.15)
    if lod == 0:
        for i in range(14):
            x = -7.0 + i * 14.0 / 13.0
            H.octa(b, x, (-1.6 if i % 2 else 1.6), 2.6, 0.3, 0.3, 0.25, HS.FLOWERS[i % len(HS.FLOWERS)])
    return b


def isl_planter_round(lod):
    """Round planter d 7: cast drum with mint band and gold ring, clipped hedge dome, flower ring."""
    b = MB()
    seg = 16 if lod == 0 else 8
    H.cyl_z(b, 0, 0, 0, 2.3, 3.5, seg, PLASTER)
    H.cyl_z(b, 0, 0, 0.6, 1.1, 3.55, seg, FMINT, st=False)
    H.cyl_z(b, 0, 0, 2.3, 2.6, 3.75, seg, MARBLE, st=False, bottom=None)
    H.annulus_z(b, 0, 0, 2.6, 3.1, 3.75, seg, MARBLE)
    H.annulus_z(b, 0, 0, 2.3, 3.5, 3.75, seg, MARBLE, up=False)
    H.cyl_z(b, 0, 0, 2.2, 2.6, 3.1, seg, MARBLE, inward=True, st=False)
    S.blob(b, (0.0, 0.0, 2.3), (2.9, 2.9, 2.6), 12 if lod == 0 else 6, 6 if lod == 0 else 3, CW("hedge"), 812, lump=0.08, zclip=2.25)
    if lod == 0:
        H.cyl_z(b, 0, 0, 1.6, 1.8, 3.58, seg, GOLD, st=False)
        for i in range(10):
            a = 2 * math.pi * i / 10
            H.octa(b, 2.9 * math.cos(a), 2.9 * math.sin(a), 2.75, 0.32, 0.32, 0.26, HS.FLOWERS[i % len(HS.FLOWERS)])
    return b


def isl_paving_tile(lod):
    """16 x 16 plaza paving slab, top at the pivot (flush with the ground), 0.6 deep."""
    b = MB()
    b.box(-8, -8, -0.6, 8, 8, 0.0, PAVE, "+z")
    b.box(-8, -8, -0.6, 8, 8, 0.0, PLASTER, "-x+x-y+y")
    return b


def isl_paving_inlay(lod):
    """16 x 16 plaza centre slab with a gold / coral / mint compass-star inlay (sits under the clock tower or alone)."""
    b = isl_paving_tile(lod)
    n = 16 if lod == 0 else 8
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for r0, r1, f, z in ((6.6, 7.2, GOLD, 0.02), (6.0, 6.6, TERRAZZO, 0.02)):
            b.face([(r0 * math.cos(a0), r0 * math.sin(a0), z), (r1 * math.cos(a0), r1 * math.sin(a0), z),
                    (r1 * math.cos(a1), r1 * math.sin(a1), z), (r0 * math.cos(a1), r0 * math.sin(a1), z)], f, None, (0, 0, 1))
    pts = 8
    for k in range(pts):
        a = 2 * math.pi * k / pts
        ln = 5.8 if k % 2 == 0 else 3.6
        da = math.pi / pts
        for side_, f in ((-1, GOLD), (1, T("awning_coral") if k % 2 == 0 else FMINT)):
            b.face([(0, 0, 0.03), (ln * math.cos(a), ln * math.sin(a), 0.03),
                    (1.2 * math.cos(a + side_ * da), 1.2 * math.sin(a + side_ * da), 0.03)], f, None, (0, 0, 1))
    return b


# =============================================================== seawall boardwalk (curving) + pier
BW_W, BW_DEPTH = 12.0, 16.0


def boardwalk(lod, path, stairs=False, lamp_at=0.5):
    """path(t) -> (x, y, heading rad) for t 0..1, along the centre line at deck level (z 0). Deck 12 wide on pilings,
    deco railing both sides (mint top rail, iron tubes, gold porthole rings), lamp on the right (-y) side."""
    b = MB()
    nseg = max(2, int(round(path.length / (4.0 if lod == 0 else 8.0))))
    samples = [path(i / float(nseg)) for i in range(nseg + 1)]

    def at(s, w, z=0.0):
        x, y, h = s
        return (x - math.sin(h) * w, y + math.cos(h) * w, z)
    hw = BW_W / 2.0
    gap = (path.length * 0.25 + 0.5, path.length * 0.25 + 6.5) if stairs else None
    for i in range(nseg):
        s0, s1 = samples[i], samples[i + 1]
        u0, u1 = path.length * i / nseg / 8.0, path.length * (i + 1) / nseg / 8.0
        rawface(b, [at(s0, -hw), at(s1, -hw), at(s1, hw), at(s0, hw)], CWOOD, [(u0, 0), (u1, 0), (u1, 1.5), (u0, 1.5)], (0, 0, 1))
        for w, sg in ((-hw, -1), (hw, 1)):
            b.face([at(s0, w, -0.9), at(s1, w, -0.9), at(s1, w, 0.0), at(s0, w, 0.0)], CWOOD, None,
                   (-math.sin(s0[2]) * sg, math.cos(s0[2]) * sg, 0))
    # pilings + cap beams every ~8
    npost = max(1, int(round(path.length / 8.0)))
    for k in range(npost + 1):
        s = path(k / float(npost))
        for w in (-hw + 1.0, hw - 1.0):
            x, y, _ = at(s, w)
            H.cyl_z(b, x, y, -BW_DEPTH, -0.9, 0.55, 6 if lod == 0 else 4, CW("piling"))
        S.ttube(b, [at(s, -hw - 0.2, -1.4), at(s, hw + 0.2, -1.4)], [0.45, 0.45], 4, CWOOD)
        if lod == 0 and k < npost:
            s2 = path((k + 1) / float(npost))
            for w in (-hw + 1.0, hw - 1.0):
                S.ttube(b, [at(s, w, -9.0), at(s2, w, -2.0)], [0.22, 0.22], 4, CWOOD)
    # railings
    for w, gp in ((-hw + 0.4, gap), (hw - 0.4, None)):
        runs = [(0.0, path.length)] if gp is None else [(0.0, gp[0]), (gp[1], path.length)]
        for a, c in runs:
            n = max(1, int(round((c - a) / (4.0 if lod == 0 else 8.0))))
            pts = [path((a + (c - a) * j / n) / path.length) for j in range(n + 1)]
            S.ttube(b, [at(p, w, 3.4) for p in pts], [0.2] * len(pts), 4, FMINT)
            for zr in ((2.3, 1.2) if lod == 0 else (1.8,)):
                S.ttube(b, [at(p, w, zr) for p in pts], [0.08] * len(pts), 4, IRON)
            for j, p in enumerate(pts):
                x, y, _ = at(p, w)
                b.box(x - 0.18, y - 0.18, 0.0, x + 0.18, y + 0.18, 3.5, IRON, "-x+x-y+y")
                if lod == 0 and j < n:
                    q = path((a + (c - a) * (j + 0.5) / n) / path.length)
                    cx, cy, _ = at(q, w)
                    hx, hy = math.cos(q[2]), math.sin(q[2])
                    ring = []
                    for m in range(8):
                        ang = 2 * math.pi * m / 8
                        ring.append((cx + hx * 0.7 * math.cos(ang), cy + hy * 0.7 * math.cos(ang), 1.75 + 0.7 * math.sin(ang)))
                    S.ttube(b, ring + [ring[0]], [0.07] * 9, 3, GOLD)
    if lamp_at is not None:
        s = path(lamp_at)
        x, y, h = at(s, -hw + 1.0)
        lamp = H.p_lamp(lod)
        b.faces += S.placed(lamp, x, y, 0.0, math.degrees(s[2])).faces
    if stairs:
        stair_flight(b, lod, gap)
    return b


class Straight:
    def __init__(self, length):
        self.length = length

    def __call__(self, t):
        return (self.length * t, 0.0, 0.0)


class Arc:
    """Left-turning arc of radius R about (0, R), starting at the origin heading +x."""

    def __init__(self, R, deg):
        self.R, self.th = R, math.radians(deg)
        self.length = R * self.th

    def __call__(self, t):
        a = self.th * t
        return (self.R * math.sin(a), self.R - self.R * math.cos(a), a)


STAIR_N, STAIR_RISE, STAIR_RUN = 15, 0.8, 1.4


def stair_flight(b, lod, gap):
    """Landing outside the right rail gap, then 15 steps down along -x to the beach (12 below the deck)."""
    y0, y1 = -BW_W / 2.0 - 6.0, -BW_W / 2.0
    xa, xb = gap
    b.box(xa, y0, -0.9, xb, y1, 0.0, CWOOD, "-y+z-z+x")
    for i in range(STAIR_N):
        z = -STAIR_RISE * (i + 1)
        x1 = xa - STAIR_RUN * i
        b.box(x1 - STAIR_RUN, y0, z - 0.25, x1, y1, z, CWOOD, "+z-x-z")
    xe = xa - STAIR_RUN * STAIR_N
    for y in (y0 + 0.2, y1 - 0.2):
        S.ttube(b, [(xa, y, -0.6), (xe, y, -STAIR_RISE * STAIR_N - 0.6)], [0.3, 0.3], 4, CWOOD)
    for x, z in ((xb - 0.3, -0.9), (xa, -0.9), (xa - 6.0, -5.2), (xe + 0.6, -STAIR_RISE * STAIR_N)):
        H.cyl_z(b, x, y0 + 0.5, -BW_DEPTH, z, 0.4, 6 if lod == 0 else 4, CW("piling"))
    rail = [(xb, y0 + 0.2, 3.4), (xa, y0 + 0.2, 3.4), (xe, y0 + 0.2, 3.4 - STAIR_RISE * STAIR_N)]
    S.ttube(b, rail, [0.2] * 3, 4, FMINT)
    for t in (0.0, 0.33, 0.66, 1.0):
        x = xa + (xe - xa) * t
        zb = -STAIR_RISE * STAIR_N * t
        b.box(x - 0.15, y0 + 0.05, zb, x + 0.15, y0 + 0.35, zb + 3.5, IRON, "-x+x-y+y")
    b.box(xb - 0.15, y0 + 0.05, 0.0, xb + 0.15, y0 + 0.35, 3.5, IRON, "-x+x-y+y")


def isl_boardwalk_straight(lod):
    """32-long seawall boardwalk run (x 0..32), 12-wide deck on pilings, deco railing both sides, plaza lamp."""
    return boardwalk(lod, Straight(32.0))


def isl_boardwalk_curve_22(lod):
    """Gentle curve: 22.5 deg left turn, centre-line radius 48 (arc ~18.8)."""
    return boardwalk(lod, Arc(48.0, 22.5))


def isl_boardwalk_curve_45(lod):
    """Tight curve: 45 deg left turn, centre-line radius 32 (arc ~25.1)."""
    return boardwalk(lod, Arc(32.0, 45.0))


def isl_boardwalk_stairs(lod):
    """32-long run with a landing off the right rail (x 8.5..14.5) and stairs down 12 to the beach along -x."""
    return boardwalk(lod, Straight(32.0), stairs=True, lamp_at=0.8)


PIER_Z = 4.0


def pier_deck(b, x0, x1, y0, y1, lod, posts_x, posts_y):
    rawface(b, [(x0, y0, PIER_Z), (x1, y0, PIER_Z), (x1, y1, PIER_Z), (x0, y1, PIER_Z)], CWOOD,
            guv(x0 / 8.0, x1 / 8.0, y0 / 8.0, y1 / 8.0), (0, 0, 1))
    b.box(x0, y0, PIER_Z - 0.8, x1, y1, PIER_Z, CWOOD, "-x+x-y+y")
    for x in posts_x:
        S.ttube(b, [(x, y0 - 0.3, PIER_Z - 1.2), (x, y1 + 0.3, PIER_Z - 1.2)], [0.4, 0.4], 4, CWOOD)
        for y in posts_y:
            H.cyl_z(b, x, y, -6.0, PIER_Z + (0.5 if y in (posts_y[0], posts_y[-1]) else -0.8), 0.5, 6 if lod == 0 else 4,
                    CW("piling"), top=CW("piling"))
    for y in (y0 + 0.3, y1 - 0.3):
        b.box(x0, y - 0.3, PIER_Z, x1, y + 0.3, PIER_Z + 0.35, CWOOD, "-y+y+z-x+x")


def cleat(b, x, y, lod):
    b.box(x - 0.6, y - 0.12, PIER_Z + 0.35, x + 0.6, y + 0.12, PIER_Z + 0.6, IRON, "-x+x-y+y+z")
    b.box(x - 0.15, y - 0.15, PIER_Z + 0.35, x + 0.15, y + 0.15, PIER_Z + 0.5, IRON, "-x+x-y+y")


def isl_pier_straight(lod):
    """Low wooden pier run 24 long (x -12..12) x 10 wide, deck +4 above the waterline, pilings, kerbs, cleats."""
    b = MB()
    pier_deck(b, -12, 12, -5, 5, lod, (-8.0, 0.0, 8.0), (-4.6, 4.6))
    if lod == 0:
        for x in (-8.0, 0.0):
            H.slanted_bar(b, x + 0.2, x + 0.4, -4.6, -4.0, 4.6, 2.6, 0.25, CWOOD)
        cleat(b, -4.0, -4.6, lod)
        cleat(b, 4.0, 4.6, lod)
    return b


def ring_buoy(b, c, axis_out, r, rr, lod, fam=CW("life_ring")):
    n = 12 if lod == 0 else 8
    ux = (-axis_out[1], axis_out[0], 0.0)
    path = [(c[0] + r * math.cos(2 * math.pi * k / n) * ux[0], c[1] + r * math.cos(2 * math.pi * k / n) * ux[1],
             c[2] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    S.ttube(b, path + [path[0]], [rr] * (n + 1), 6 if lod == 0 else 4, fam)


def lantern_post(b, x, y, z, lod, h=7.0):
    b.box(x - 0.2, y - 0.2, z, x + 0.2, y + 0.2, z + h, IRON, "-x+x-y+y")
    b.box(x - 0.45, y - 0.45, z, x + 0.45, y + 0.45, z + 0.6, IRON, "-x+x-y+y+z")
    H.cyl_z(b, x, y, z + h, z + h + 1.2, 0.45, 6, LAMP, top=IRON, st=False)
    H.cyl_z(b, x, y, z + h + 1.2, z + h + 1.6, 0.6, 6, IRON, r1=0.1, st=False)


def isl_pier_t_end(lod):
    """Pier T-head: stem x -12..0 joins a straight run's +X end; head x 0..14, y -16..16, lanterns, bench, life ring."""
    b = MB()
    pier_deck(b, -12, 0, -5, 5, lod, (-8.0,), (-4.6, 4.6))
    pier_deck(b, 0, 14, -16, 16, lod, (0.8, 7.0, 13.2), (-15.4, -8.0, 0.0, 8.0, 15.4))
    for y in (-15.2, 15.2):
        lantern_post(b, 13.2, y, PIER_Z + 0.35, lod)
    bench = H.p_bench(lod, 6.0)
    b.faces += S.placed(bench, 7.0, 13.0, PIER_Z, 180.0).faces
    b.box(12.6, -0.2, PIER_Z, 13.0, 0.2, PIER_Z + 4.0, WOOD, "-x+x-y+y+z")
    ring_buoy(b, (12.4, 0.0, PIER_Z + 3.0), (-1.0, 0.0), 0.9, 0.22, lod)
    if lod == 0:
        for x in (4.0, 10.0):
            cleat(b, x, -15.4, lod)
            cleat(b, x, 15.4, lod)
    return b


def isl_pier_ladder(lod):
    """Swim / boat ladder: hangs off a pier edge. Pivot = waterline under the deck edge; rails at local y -0.4."""
    b = MB()
    y = -0.45
    for x in (-0.9, 0.9):
        path = [(x, y, -3.0), (x, y, PIER_Z), (x, y - 0.25, PIER_Z + 1.6), (x, y + 0.7, PIER_Z + 2.4), (x, y + 1.4, PIER_Z + 1.8),
                (x, y + 1.4, PIER_Z)]
        S.ttube(b, path if lod == 0 else [path[0], path[1], path[3], path[5]], [0.12] * (6 if lod == 0 else 4), 6 if lod == 0 else 4,
                P("chrome"))
    for k in range(7):
        z = -2.5 + k * 1.0
        b.box(-0.9, y - 0.12, z - 0.08, 0.9, y + 0.12, z + 0.08, P("chrome"), "-y+y+z-z")
    return b


# =============================================================== beach
def isl_beach_umbrella(lod):
    """Beach umbrella: 8 alternating coral / cream fabric gores (both faces), scalloped valance, cream pole in the sand."""
    b = MB()
    n = 8
    H.cyl_z(b, 0, 0, -1.5, 8.8, 0.13, 6, P("paint_cream"), st=False)
    H.cyl_z(b, 0, 0, 8.8, 9.3, 0.25, 6, GOLD, r1=0.05, st=False)
    R, zt, ze = 4.6, 8.7, 7.1
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        f = CW("fabric_coral") if i % 2 == 0 else CW("canvas")
        pm = (math.cos((a0 + a1) / 2) * R * 0.55, math.sin((a0 + a1) / 2) * R * 0.55, zt + (ze - zt) * 0.55 + 0.25)
        tri = [(0, 0, zt), (R * math.cos(a0), R * math.sin(a0), ze), (R * math.cos(a1), R * math.sin(a1), ze)]
        if lod == 0:
            for t in (tri, [(p[0], p[1], p[2] - 0.05) for p in tri]):
                pass
            b.face([tri[0], tri[1], pm], f, ("st", [(0.5, 1), (0, 0), (0.5, 0.4)]), (0, 0, 1))
            b.face([tri[0], pm, tri[2]], f, ("st", [(0.5, 1), (0.5, 0.4), (1, 0)]), (0, 0, 1))
            b.face([(p[0], p[1], p[2] - 0.05) for p in (tri[0], tri[1], pm)], f, None, (0, 0, -1))
            b.face([(p[0], p[1], p[2] - 0.05) for p in (tri[0], pm, tri[2])], f, None, (0, 0, -1))
            am = (a0 + a1) / 2
            b.face([(R * math.cos(a0), R * math.sin(a0), ze), (R * math.cos(a1), R * math.sin(a1), ze),
                    (R * 1.01 * math.cos(am), R * 1.01 * math.sin(am), ze - 0.6)], f, None, (math.cos(am), math.sin(am), 0))
            b.face([(R * math.cos(a0), R * math.sin(a0), ze - 0.01), (R * math.cos(a1), R * math.sin(a1), ze - 0.01),
                    (R * 1.0 * math.cos(am), R * 1.0 * math.sin(am), ze - 0.61)], f, None, (-math.cos(am), -math.sin(am), 0))
        else:
            b.face(tri, f, ("st", [(0.5, 1), (0, 0), (1, 0)]), (0, 0, 1))
            b.face([(p[0], p[1], p[2] - 0.05) for p in tri], f, None, (0, 0, -1))
    return b


def isl_lounger(lod):
    """Wooden sun lounger (6.4 long), raised back rest, teal-striped cushions. Head end = +y."""
    b = MB()
    for x in (-1.05, 0.85):
        for y in (-2.9, 2.2):
            b.box(x, y, 0.0, x + 0.2, y + 0.2, 1.4, WOOD, "-x+x-y+y")
        b.box(x, -3.1, 1.2, x + 0.2, 1.6, 1.45, WOOD, "-x+x-y+y+z-z")
    for k in range(5 if lod == 0 else 1):
        y = -3.0 + k * 0.95 if lod == 0 else -3.0
        b.box(-1.05, y, 1.45, 1.05, y + (0.8 if lod == 0 else 4.6), 1.6, WOOD, "+z-y+y-x+x")
    b.box(-0.95, -2.95, 1.6, 0.95, 1.5, 1.95, CW("stripe_teal"), "-x+x-y+y+z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    back = MB()
    back.box(-1.05, 0.0, 0.0, 1.05, 3.0, 0.2, WOOD, "-x+x-y+y+z-z")
    back.box(-0.95, 0.1, 0.2, 0.95, 2.9, 0.5, CW("stripe_teal"), "-x+x-y+y+z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    b.faces += HD.xform(back, tilt=50.0, origin=(0.0, 1.5, 1.6)).faces
    for x in (-1.15, 0.95):
        H.slanted_bar(b, x, x + 0.2, 1.6, 1.4, 2.7, 0.2, 0.18, WOOD)
    return b


def isl_lifeguard_tower(lod):
    """Lifeguard stand: stilts with cross braces, 7-high deck, painted cabin with shed roof, ramp, flag, life ring,
    blank sign board. Front (sea) = -y. Pivot = sand level."""
    b = MB()
    zd = 7.0
    for x in (-3.4, 3.4):
        for y in (-2.9, 2.9):
            b.box(x - 0.3, y - 0.3, -1.0, x + 0.3, y + 0.3, zd, CWOOD, "-x+x-y+y")
    for y in (-2.9, 2.9):
        H.slanted_bar(b, -3.2, -2.9, -2.9 if y < 0 else 2.9, 0.5, -2.9 if y < 0 else 2.9, zd - 0.5, 0.25, CWOOD) if False else None
        S.ttube(b, [(-3.4, y, 0.6), (3.4, y, zd - 0.8)], [0.15, 0.15], 4, CWOOD)
        S.ttube(b, [(3.4, y, 0.6), (-3.4, y, zd - 0.8)], [0.15, 0.15], 4, CWOOD)
    b.box(-4.2, -3.8, zd, 4.2, 3.6, zd + 0.4, CWOOD, "-x+x-y+y+z-z")
    walls = P("paint_sky")
    b.box(-2.8, -1.6, zd + 0.4, 2.8, 3.2, zd + 1.8, walls, "-x+x-y+y")
    b.box(-2.8, 3.0, zd + 1.8, 2.8, 3.2, zd + 5.0, walls, "-x+x-y+y")
    for x in (-2.8, 2.6):
        b.box(x, -1.6, zd + 1.8, x + 0.2, 3.0, zd + 5.0, walls, "-x+x-y+y")
    b.box(-2.8, -1.6, zd + 1.8, -1.4, -1.4, zd + 5.0, walls, "-x+x-y+y")
    b.box(1.4, -1.6, zd + 1.8, 2.8, -1.4, zd + 5.0, walls, "-x+x-y+y")
    b.rect_z(zd + 0.41, -2.6, 2.6, -1.4, 3.0, 1, CWOOD)
    roof = [(-3.6, -2.8, zd + 5.4), (3.6, -2.8, zd + 5.4), (3.6, 4.0, zd + 5.0), (-3.6, 4.0, zd + 5.0)]
    b.face(roof, P("paint_coral"), None, (0, 0, 1))
    b.face([(p[0], p[1], p[2] - 0.25) for p in roof], P("paint_coral"), None, (0, 0, -1))
    b.face([roof[0], roof[1], (3.6, -2.8, zd + 5.15), (-3.6, -2.8, zd + 5.15)], P("paint_coral"), None, (0, -1, 0))
    b.box(-2.8, -1.6, zd + 5.0, 2.8, 3.2, zd + 5.1, walls, "-x+x-y")
    sign_board(b, -2.4, 2.4, zd + 5.15, zd + 6.25, lod, depth=0.2, y0=-2.85)
    for y in (-3.6,):
        b.box(-4.0, y, zd + 0.4, 4.0, y + 0.2, zd + 3.2, CWOOD, "-x+x-y+y+z") if lod > 0 else None
    if lod == 0:
        for x in (-4.0, -2.0, 0.0, 2.0, 3.8):
            b.box(x, -3.7, zd + 0.4, x + 0.2, -3.5, zd + 3.2, CWOOD, "-x+x-y+y")
        b.box(-4.0, -3.75, zd + 3.0, 4.0, -3.45, zd + 3.3, CWOOD, "-x+x-y+y+z-z")
        b.box(-4.0, -3.75, zd + 1.6, 4.0, -3.45, zd + 1.85, CWOOD, "-y+y+z-z")
        ring_buoy(b, (2.9, -3.0, zd + 3.4), (0.0, -1.0), 0.75, 0.18, lod)
    ramp = [(4.2, -1.2, zd + 0.4), (13.0, -1.2, 0.0), (13.0, 1.2, 0.0), (4.2, 1.2, zd + 0.4)]
    b.face(ramp, CWOOD, None, (0.6, 0, 1))
    b.face([ramp[0], ramp[1], (13.0, -1.2, -0.3), (4.2, -1.2, zd + 0.1)], CWOOD, None, (0, -1, 0))
    b.face([ramp[3], ramp[2], (13.0, 1.2, -0.3), (4.2, 1.2, zd + 0.1)], CWOOD, None, (0, 1, 0))
    for y in (-1.3, 1.3):
        S.ttube(b, [(4.2, y, zd + 3.2), (13.0, y, 3.0)], [0.12, 0.12], 4, CWOOD)
    H.cyl_z(b, -3.4, 3.4, zd + 0.4, zd + 11.0, 0.1, 5, P("chrome"), st=False)
    b.face([(-3.4, 3.4, zd + 10.8), (-3.4, 6.4, zd + 10.1), (-3.4, 3.4, zd + 9.3)], P("paint_cherry"), None, (-1, 0, 0))
    b.face([(-3.39, 3.4, zd + 10.8), (-3.39, 6.4, zd + 10.1), (-3.39, 3.4, zd + 9.3)], P("paint_cherry"), None, (1, 0, 0))
    return b


# =============================================================== lighthouse (hero)
def isl_lighthouse(lod):
    """Candy-striped art-deco lighthouse, ~62 tall: wet-stone drum footing at the waterline, pastel spiral-striped
    tapering tower (helical facets), portholes, deco door, corbelled gallery + railing, glowing lens (Lamp group),
    stepped verdigris crown, gold spire."""
    b = MB()
    seg = 20 if lod == 0 else 10
    H.cyl_z(b, 0, 0, -3.0, 1.8, 10.0, 24 if lod == 0 else 12, CW("wet_stone"))
    H.cyl_z(b, 0, 0, 1.8, 4.0, 10.0, 24 if lod == 0 else 12, PLASTER, top=PAVE)
    H.cyl_z(b, 0, 0, 3.2, 3.5, 10.05, 24 if lod == 0 else 12, GOLD, st=False)
    z0, z1, r0, r1 = 4.0, 44.0, 5.4, 3.9
    nr = 24 if lod == 0 else 10
    twist = 2 * math.pi / 22.0                     # one full turn every 22 studs

    def pt(i, j):
        z = z0 + (z1 - z0) * j / nr
        r = r0 + (r1 - r0) * j / nr
        a = 2 * math.pi * i / seg + twist * (z - z0)
        return (r * math.cos(a), r * math.sin(a), z)
    for j in range(nr):
        for i in range(seg):
            q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]
            m = ((q[0][0] + q[2][0]) / 2, (q[0][1] + q[2][1]) / 2, 0.0)
            b.face(q, PASTELS[(i * 5 // seg) % 5], None, m)
    for k in range(seg):                           # deco ribs that follow the spiral seams
        if k % (seg // 5):
            continue
        path = [pt(k, j) for j in range(0, nr + 1, 2 if lod == 0 else 5)]
        path = [(p[0] * 1.025, p[1] * 1.025, p[2]) for p in path]
        S.ttube(b, path, [0.16] * len(path), 4, GOLD)
    for z in (12.0, 22.0, 32.0):                    # portholes on the front (-y)
        r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        y = -r - 0.12
        S.disc_y(b, 0.0, y, z, 0.75, 10 if lod == 0 else 6, P("lens_clear"), -1.0)
        if lod == 0:
            pts = [(0.75 * math.cos(2 * math.pi * k / 10), 0.75 * math.sin(2 * math.pi * k / 10)) for k in range(11)]
            S.ttube(b, [(x, y, z + zz) for x, zz in pts], [0.14] * 11, 4, GOLD)
    b.box(-1.6, -5.8, 4.0, 1.6, -5.2, 9.6, WOOD, "-y-x+x+z")
    b.box(-2.3, -6.1, 4.0, -1.6, -4.8, 10.4, PLASTER, "-y-x+x+z")
    b.box(1.6, -6.1, 4.0, 2.3, -4.8, 10.4, PLASTER, "-y-x+x+z")
    b.box(-2.3, -6.1, 9.6, 2.3, -4.8, 10.4, PLASTER, "-y+z-z")
    if lod == 0:
        sunburst(b, 0.0, -6.15, 10.4, 0.6, 1.9, 7, GOLD)
        b.box(-1.0, -6.2, 4.0, 1.0, -5.6, 4.4, PLASTER, "-y+z-x+x")
    HD.lathe(b, 0, 0, [(42.6, 3.9), (43.6, 4.6), (44.4, 5.6), (45.0, 6.1)], seg, PLASTER, cap=False, st=False)
    H.cyl_z(b, 0, 0, 45.0, 45.7, 6.3, seg, PLASTER, top=PAVE, st=False)
    if lod == 0:
        for k in range(8):
            fin = MB()
            fin.box(3.9, -0.15, 38.0, 4.9, 0.15, 42.8, GOLD, "+x-y+y+z")
            b.faces += HD.xform(fin, yaw=45.0 * k + 22.5).faces
    npo = 16 if lod == 0 else 8
    ring = [(5.9 * math.cos(2 * math.pi * k / npo), 5.9 * math.sin(2 * math.pi * k / npo)) for k in range(npo)]
    for x, y in ring:
        b.box(x - 0.1, y - 0.1, 45.7, x + 0.1, y + 0.1, 48.6, IRON, "-x+x-y+y")
    S.ttube(b, [(x, y, 48.6) for x, y in ring + ring[:1]], [0.14] * (npo + 1), 4, GOLD)
    S.ttube(b, [(x, y, 47.1) for x, y in ring + ring[:1]], [0.07] * (npo + 1), 4, IRON)
    H.cyl_z(b, 0, 0, 45.7, 47.2, 3.5, seg, FMINT, top=FMINT, st=False)
    H.cyl_z(b, 0, 0, 47.2, 51.8, 1.7, 12 if lod == 0 else 6, LAMP, st=True)
    H.cyl_z(b, 0, 0, 51.8, 52.4, 2.0, 12 if lod == 0 else 6, LAMP, r1=0.6, st=False)
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        x, y = 3.3 * math.cos(a), 3.3 * math.sin(a)
        b.box(x - 0.13, y - 0.13, 47.2, x + 0.13, y + 0.13, 52.8, IRON, "-x+x-y+y")
    H.cyl_z(b, 0, 0, 52.8, 53.4, 3.9, seg, GOLD, top=None, bottom=GOLD, st=False)
    HD.lathe(b, 0, 0, [(53.4, 3.7), (54.4, 3.7), (54.4, 3.0), (55.6, 3.0), (55.6, 2.2), (57.0, 1.4), (57.8, 0.5)], seg,
             CW("verdigris"), cap=True, st=False)
    H.sphere(b, 0, 0, 58.5, 0.85, 0.85, 0.85, 8, 4, GOLD, st=False)
    H.cyl_z(b, 0, 0, 59.2, 63.0, 0.2, 6, GOLD, r1=0.03, st=False)
    return b


# =============================================================== boats (pivot = waterline, bow = -y)
def hull(b, L, W, D, fb, lod, top, bot, inner=None, deck_z=None, tw=0.55, bow_rise=0.7, strake=None):
    """Lofted round-bilge hull, stern at y +L/2, bow at -L/2. Faces under z 0.2 get the antifouling family.
    inner: open boat interior family; deck_z: decked boat (flat plank deck + bulwark inside)."""
    ns, nt = (14, 6) if lod == 0 else (7, 3)

    def hw(s):
        if s < 0.45:
            return W / 2.0 * (tw + (1 - tw) * math.sin(s / 0.45 * math.pi / 2))
        return W / 2.0 * max(0.0, math.cos((s - 0.45) / 0.55 * math.pi / 2)) ** 0.75

    def kd(s):
        return D * (1.0 - 0.75 * max(0.0, (s - 0.55) / 0.45) ** 1.6)

    def zt(s):
        return fb + bow_rise * s * s

    def P_(s, t, side_, inset=0.0):
        w = max(0.0, hw(s) - inset)
        x = w * math.sin(t * math.pi / 2) ** 0.8 * side_
        z = -kd(s) + inset + (zt(s) + kd(s) - inset) * (1 - math.cos(t * math.pi / 2))
        return (x, L / 2.0 - L * s, z)
    for side_ in (-1, 1):
        for i in range(ns):
            for j in range(nt):
                s0, s1, t0, t1 = i / ns, (i + 1) / ns, j / nt, (j + 1) / nt
                q = [P_(s0, t0, side_), P_(s1, t0, side_), P_(s1, t1, side_), P_(s0, t1, side_)]
                cz = sum(p[2] for p in q) / 4
                f = bot if cz < 0.2 else top
                b.face(q, f, None, (side_ * 1.0, 0.0, (cz - fb * 0.3) * 0.3))
        if inner:
            for i in range(ns):
                for j in range(nt):
                    s0, s1, t0, t1 = i / ns, (i + 1) / ns, j / nt, (j + 1) / nt
                    q = [P_(s0, t0, side_, 0.18), P_(s1, t0, side_, 0.18), P_(s1, t1, side_, 0.18), P_(s0, t1, side_, 0.18)]
                    b.face(q, inner, None, (-side_ * 1.0, 0.0, 0.6))
        for i in range(ns):
            s0, s1 = i / ns, (i + 1) / ns
            a, c = P_(s0, 1.0, side_), P_(s1, 1.0, side_)
            if inner or deck_z is not None:
                ai, ci = P_(s0, 1.0, side_, 0.25), P_(s1, 1.0, side_, 0.25)
                b.face([a, c, (ci[0], ci[1], c[2]), (ai[0], ai[1], a[2])], CW("deck_teak"), None, (0, 0, 1))
            if deck_z is not None:
                ai, ci = P_(s0, 1.0, side_, 0.25), P_(s1, 1.0, side_, 0.25)
                b.face([(ai[0], ai[1], a[2]), (ci[0], ci[1], c[2]), (ci[0], ci[1], deck_z), (ai[0], ai[1], deck_z)], top, None,
                       (-side_, 0, 0))
        if strake:
            path = [P_(i / ns, 0.93, side_) for i in range(ns + 1)]
            path = [(p[0] * 1.02, p[1], p[2]) for p in path]
            S.ttube(b, path, [0.2] * len(path), 4, strake)
    tr = [P_(0.0, j / nt, 1) for j in range(nt + 1)]
    tl = [P_(0.0, j / nt, -1) for j in range(nt, -1, -1)]
    b.face(tr + tl, top, None, (0, 1, 0))
    if deck_z is not None:
        outline = [(P_(i / ns, 1.0, 1, 0.25)[0], P_(i / ns, 1.0, 1, 0.25)[1]) for i in range(ns + 1)]
        outline += [(-x, y) for x, y in outline[::-1]]
        pts = [(x, y, deck_z) for x, y in outline]
        rawface(b, pts, CWOOD, [(y / 8.0, x / 8.0) for x, y in outline], (0, 0, 1))
    if inner:
        tri = [P_(0.0, j / nt, 1, 0.18) for j in range(nt + 1)] + [P_(0.0, j / nt, -1, 0.18) for j in range(nt, -1, -1)]
        b.face([(p[0], p[1] - 0.18, p[2]) for p in tri], inner, None, (0, -1, 0))
    return hw


def cabin(b, poly, z0, h_wall, h_glass, wall, roof, lod, ov=0.5, roof_t=0.4):
    S.prism(b, poly, z0, z0 + h_wall, wall)
    S.prism(b, offset_poly(poly, -0.1), z0 + h_wall, z0 + h_wall + h_glass, P("lens_clear"))
    S.prism(b, poly, z0 + h_wall + h_glass, z0 + h_wall + h_glass + 0.7, wall)
    zr = z0 + h_wall + h_glass + 0.7
    ro = offset_poly(poly, ov)
    S.prism(b, ro, zr, zr + roof_t, roof)
    b.face([(x, y, zr) for x, y in ro], roof, None, (0, 0, -1))
    return zr + roof_t


def isl_rowboat(lod):
    """Rowboat 10 long: mint painted hull, red bottom, plank interior, teak gunwale, 2 thwarts, oars."""
    b = MB()
    hull(b, 10.0, 3.8, 1.0, 0.9, lod, P("paint_mint"), CW("antifoul_red"), inner=CWOOD, tw=0.6, bow_rise=0.5)
    for y, w in ((-1.6, 1.45), (1.3, 1.75)):
        b.box(-w, y - 0.45, 0.3, w, y + 0.45, 0.5, CW("deck_teak"), "-x+x-y+y+z-z")
    for s in (-1, 1):
        S.ttube(b, [(s * 0.5, 3.4, 0.6), (s * 1.0, -3.4, 0.7)], [0.08, 0.08], 4, WOOD)
        b.box(s * 0.75 - 0.25, -4.6, 0.68, s * 0.75 + 0.25, -3.3, 0.74, WOOD, "-x+x-y+y+z-z")
        b.box(s * 1.7 - 0.1, -0.1, 0.95, s * 1.7 + 0.1, 0.1, 1.25, GOLD, "-x+x-y+y+z")
    return b


def isl_fishing_boat(lod):
    """Harbor fishing boat 26 long: white hull, navy strake, wheelhouse, mast with lamp, net drum, crates, fenders."""
    b = MB()
    hull(b, 26.0, 8.0, 2.2, 2.4, lod, CW("hull_white"), CW("antifoul_red"), deck_z=1.7, tw=0.65, bow_rise=1.1,
         strake=CW("hull_navy"))
    zr = cabin(b, rounded_rect(-2.6, 2.6, 1.5, 7.0, 0.6, 2 if lod == 0 else 1), 1.7, 1.6, 1.9, P("paint_cream"), P("paint_sky"), lod)
    H.cyl_z(b, 0, -3.0, 1.7, 15.0, 0.22, 6, P("chrome"), st=False)
    b.box(-2.2, -3.12, 11.5, 2.2, -2.88, 11.75, P("chrome"), "-x+x-y+y+z-z")
    H.sphere(b, 0, -3.0, 15.4, 0.4, 0.4, 0.4, 6, 3, LAMP, st=False)
    S.ttube(b, [(0, -3.0, 4.0), (0.4, 4.0, 6.5)], [0.14, 0.14], 4, P("chrome"))
    HD.disc(b, (-1.6, 9.3, 2.9), (1.6, 9.3, 2.9), 1.0, 10 if lod == 0 else 6, CW("rope"), P("paint_coral"))
    for x, y in ((-2.2, -6.0), (1.4, -6.6), (-0.4, -7.2)):
        b.box(x, y, 1.7, x + 1.4, y + 1.0, 2.5, WOOD, "-x+x-y+y+z")
    ring_buoy(b, (0.0, 7.12, zr - 1.6), (0.0, 1.0), 0.7, 0.17, lod)
    if lod == 0:
        for y in (-4.0, 1.0, 6.0):
            for s in (-1, 1):
                H.cyl_z(b, s * 3.95, y, 0.4, 1.6, 0.3, 6, P("tire"), top=P("tire"), bottom=P("tire"), st=False)
    return b


def isl_motor_launch(lod):
    """Harbor motor launch 18 long: navy hull, cream forward cabin with windscreen, teal cockpit seats, chrome rail."""
    b = MB()
    hull(b, 18.0, 6.4, 1.4, 1.6, lod, CW("hull_navy"), CW("antifoul_red"), deck_z=1.1, tw=0.75, bow_rise=0.6,
         strake=P("chrome"))
    cabin(b, rounded_rect(-2.3, 2.3, -4.5, 0.5, 1.2, 2 if lod == 0 else 1), 1.1, 1.0, 1.2, P("paint_cream"), P("paint_cream"), lod,
          ov=0.2, roof_t=0.3)
    ws = [(-2.4, 0.6, 2.0), (2.4, 0.6, 2.0), (2.2, 1.4, 3.4), (-2.2, 1.4, 3.4)]
    b.face(ws, P("lens_clear"), None, (0, 1, 0.3))
    b.face(ws, P("lens_clear"), None, (0, -1, -0.3))
    for x in (-1.3, 1.3):
        b.box(x - 0.8, 3.0, 1.1, x + 0.8, 4.4, 1.9, CW("stripe_teal"), "-x+x-y+y+z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    b.box(-2.4, 6.6, 1.1, 2.4, 7.8, 1.9, CW("stripe_teal"), "-x+x-y+y+z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    if lod == 0:
        for s in (-1, 1):
            S.ttube(b, [(s * 1.6, -4.6, 2.3), (s * 1.0, -6.6, 2.4), (s * 0.3, -8.2, 2.5)], [0.07] * 3, 4, P("chrome"))
        H.cyl_z(b, 0.0, 8.6, 1.4, 4.0, 0.06, 4, P("chrome"), st=False)
        b.face([(0, 8.6, 3.9), (0, 10.0, 3.5), (0, 8.6, 3.1)], P("paint_coral"), None, (1, 0, 0))
        b.face([(0.01, 8.6, 3.9), (0.01, 10.0, 3.5), (0.01, 8.6, 3.1)], P("paint_coral"), None, (-1, 0, 0))
    return b


def isl_snack_ferry(lod):
    """The cute snack ferry, 40 long: butter-yellow hull, coral strake, portholes, panoramic cabin, upper deck with rail,
    bridge, giant cupcake funnel (cherry on top), blank SNACK FERRY boards on both sides, life rings."""
    b = MB()
    hull(b, 40.0, 14.0, 2.6, 3.0, lod, P("paint_butter"), CW("antifoul_red"), deck_z=2.4, tw=0.8, bow_rise=1.0,
         strake=P("paint_coral"))
    cp = rounded_rect(-5.6, 5.6, -11.0, 11.0, 4.0, 3 if lod == 0 else 1)
    zr = cabin(b, cp, 2.4, 1.2, 2.6, P("paint_cream"), P("paint_coral"), lod, ov=0.6)
    ro = offset_poly(cp, 0.3)
    npo = len(ro)
    for x, y in ro:
        b.box(x - 0.1, y - 0.1, zr, x + 0.1, y + 0.1, zr + 2.4, IRON, "-x+x-y+y")
    S.ttube(b, [(x, y, zr + 2.4) for x, y in ro + ro[:1]], [0.13] * (npo + 1), 4, P("chrome"))
    S.ttube(b, [(x, y, zr + 1.2) for x, y in ro + ro[:1]], [0.06] * (npo + 1), 4, IRON)
    for a, inn, xo in (((0.0, 1.0), (-1.0, 0.0), 6.0), ((0.0, -1.0), (1.0, 0.0), -6.0)):
        sb = MB()
        sign_board(sb, -6.5, 6.5, zr + 0.4, zr + 2.2, lod, depth=0.25, y0=-0.15)
        b.add(sb, (xo, 0.0, 0.0), a, inn)
    cabin(b, rounded_rect(-3.2, 3.2, -10.0, -5.0, 1.5, 2 if lod == 0 else 1), zr, 0.9, 1.6, P("paint_cream"), P("paint_sky"), lod,
          ov=0.4, roof_t=0.35)
    seg = 12 if lod == 0 else 6
    fx, fy = 0.0, 4.0
    for k in range(seg):
        a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
        q = [(fx + 2.2 * math.cos(a0), fy + 2.2 * math.sin(a0), zr), (fx + 2.2 * math.cos(a1), fy + 2.2 * math.sin(a1), zr),
             (fx + 2.9 * math.cos(a1), fy + 2.9 * math.sin(a1), zr + 3.4), (fx + 2.9 * math.cos(a0), fy + 2.9 * math.sin(a0), zr + 3.4)]
        b.face(q, P("paint_pink") if k % 2 else P("paint_cream"), None, (math.cos(a0), math.sin(a0), 0))
    prof = [(zr + 3.4, 3.3), (zr + 4.2, 3.4), (zr + 4.7, 2.6), (zr + 5.4, 2.7), (zr + 5.9, 1.9), (zr + 6.5, 1.9), (zr + 7.0, 1.1),
            (zr + 7.8, 0.3)]
    HD.lathe(b, fx, fy, prof if lod == 0 else prof[::2] + [prof[-1]], seg, P("paint_pink"), cap=True, st=False)
    b.face([(fx + 3.3 * math.cos(2 * math.pi * k / seg), fy + 3.3 * math.sin(2 * math.pi * k / seg), zr + 3.4) for k in range(seg)],
           P("paint_pink"), None, (0, 0, -1))
    H.sphere(b, fx, fy, zr + 8.5, 0.9, 0.9, 0.9, 8, 4, P("paint_cherry"), st=False)
    S.ttube(b, [(fx, fy, zr + 9.3), (fx + 0.3, fy + 0.2, zr + 10.4)], [0.08, 0.05], 4, P("paint_toast"))
    if lod == 0:
        rng = random.Random(5)
        cols = [P("paint_butter"), P("paint_mint"), P("paint_sky"), P("paint_cream")]
        for k in range(22):
            a = rng.uniform(0, 2 * math.pi)
            j = rng.randrange(len(prof) - 2)
            z, r = prof[j]
            H.octa(b, fx + (r + 0.05) * math.cos(a), fy + (r + 0.05) * math.sin(a), z + 0.2, 0.22, 0.22, 0.1, cols[k % 4])
        for k in range(5):
            y = -14.0 + k * 6.5
            for s in (-1, 1):
                x = s * 6.95 if abs(y) < 13 else s * 6.3
                pts = [(x, y + 0.65 * math.cos(2 * math.pi * m / 8), 1.7 + 0.65 * math.sin(2 * math.pi * m / 8)) for m in range(9)]
                S.ttube(b, pts, [0.12] * 9, 4, GOLD)
                b.face([(x - s * 0.02, p[1], p[2]) for p in pts[:8]], P("lens_clear"), None, (s, 0, 0))
        for y in (-6.0, 6.0):
            ring_buoy(b, (6.2 * (1 if y > 0 else -1), y, zr + 1.2), (1 if y > 0 else -1, 0.0), 0.75, 0.18, lod)
    return b


def isl_buoy_marker(lod):
    """Navigation buoy: red / white striped float, iron cage, glowing lamp, cone top. Pivot at the waterline."""
    b = MB()
    seg = 10 if lod == 0 else 6
    HD.lathe(b, 0, 0, [(-1.2, 0.6), (-0.6, 1.6), (0.9, 1.8), (1.2, 1.2)], seg, CW("buoy_stripe"), cap=True)
    for k in range(3):
        a = 2 * math.pi * k / 3
        S.ttube(b, [(1.1 * math.cos(a), 1.1 * math.sin(a), 1.1), (0.4 * math.cos(a), 0.4 * math.sin(a), 5.2)], [0.1, 0.08], 4, IRON)
    b.box(-0.9, -0.9, 3.0, 0.9, 0.9, 3.2, IRON, "-x+x-y+y+z-z")
    H.cyl_z(b, 0, 0, 5.2, 6.0, 0.45, seg, LAMP, top=None, st=False)
    H.cyl_z(b, 0, 0, 6.0, 7.0, 0.6, seg, P("paint_cherry"), r1=0.05, st=False)
    return b


def isl_buoy_mooring(lod):
    """Mooring ball: half-submerged butter-yellow float with a chrome eye on top."""
    b = MB()
    H.sphere(b, 0, 0, 0.2, 1.3, 1.3, 1.2, 10 if lod == 0 else 6, 6 if lod == 0 else 3, P("paint_butter"), z_min=-0.6)
    ring_buoy(b, (0.0, 0.0, 1.75), (0.0, -1.0), 0.35, 0.08, lod, fam=P("chrome"))
    return b


# =============================================================== horizon (1000+ studs away, flat hazy colour)
def far_island(lod, lumps, seed, reg):
    b = MB()
    for k, (x, y, rx, ry, rz) in enumerate(lumps):
        S.blob(b, (x, y, -2.0), (rx, ry, rz), 14 if lod == 0 else 8, 6 if lod == 0 else 4, HZ(reg), seed + k, lump=0.22, zclip=-1.0)
    return b


def isl_far_island_a(lod):
    """Far island, ~420 x 75 tall, two green humps."""
    return far_island(lod, [(0, 0, 190, 110, 75), (150, 40, 120, 80, 48)], 901, "hill_green")


def isl_far_island_b(lod):
    """Long low far island, ~620 x 40 with a sandy spit."""
    return far_island(lod, [(0, 0, 280, 90, 40), (-230, -10, 110, 50, 14)], 911, "hill_sand")


def isl_far_island_c(lod):
    """Rocky pinnacle islets, ~300 wide, up to 95 tall."""
    return far_island(lod, [(0, 0, 70, 60, 95), (90, 20, 55, 45, 60), (-80, 30, 45, 40, 42)], 921, "hill_rock")


def skyline_card(lod, seed, domes):
    b = MB()
    rng = random.Random(seed)
    regs = ["sky_front", "sky_pink", "sky_mint", "sky_cream"]
    for row, (y, hmin, hmax, rr) in enumerate(((0.0, 20, 75, regs), (10.0, 40, 130, ["sky_back"]))):
        x = -240.0
        while x < 240.0:
            w = rng.uniform(14, 32)
            h = rng.uniform(hmin, hmax)
            b.rect_y(y, x, x + w, 0.0, h, -1, HZ(rr[rng.randrange(len(rr))]), "fit")
            if row == 1 and rng.random() < 0.35:
                b.face([(x + w * 0.3, y, h), (x + w * 0.7, y, h), (x + w * 0.5, y, h + rng.uniform(15, 35))], HZ("spire_gold"), None,
                       (0, -1, 0))
            elif row == 0 and rng.random() < domes:
                n = 6
                b.face([(x + w / 2 + w * 0.4 * math.cos(math.pi * k / n), y - 0.1, h + w * 0.4 * math.sin(math.pi * k / n))
                        for k in range(n + 1)], HZ("sky_mint"), None, (0, -1, 0))
            x += w + rng.uniform(-4, 3)
    b.rect_y(-1.0, -250, 250, 0.0, 8.0, -1, HZ("hill_sand"), "fit")
    return b


def isl_skyline_card_a(lod):
    """Distant pastel skyline card, 500 wide x up to ~165 tall, two depth rows (single-sided, faces -Y)."""
    return skyline_card(lod, 31, 0.15)


def isl_skyline_card_b(lod):
    """Second skyline card with domes, different rhythm."""
    return skyline_card(lod, 47, 0.35)


# =============================================================== registry
ASSETS = [  # name, builder, LOD0 budget, category
    ("isl_midrise_a", isl_midrise_a, 10000, "building"), ("isl_midrise_b", isl_midrise_b, 10000, "building"),
    ("isl_midrise_c", isl_midrise_c, 10000, "building"), ("isl_midrise_d", isl_midrise_d, 10000, "building"),
    ("isl_tower_a", isl_tower_a, 12000, "tower"), ("isl_tower_b", isl_tower_b, 12000, "tower"),
    ("isl_tower_c", isl_tower_c, 12000, "tower"),
    ("isl_shoprow_a", isl_shoprow_a, 10000, "building"), ("isl_shoprow_b", isl_shoprow_b, 10000, "building"),
    ("isl_shoprow_c", isl_shoprow_c, 10000, "building"),
    ("isl_clock_tower", isl_clock_tower, 5000, "plaza"), ("isl_planter_long", isl_planter_long, 2500, "plaza"),
    ("isl_planter_round", isl_planter_round, 2000, "plaza"), ("isl_paving_tile", isl_paving_tile, 100, "plaza"),
    ("isl_paving_inlay", isl_paving_inlay, 500, "plaza"),
    ("isl_boardwalk_straight", isl_boardwalk_straight, 5000, "coast"), ("isl_boardwalk_curve_22", isl_boardwalk_curve_22, 5000, "coast"),
    ("isl_boardwalk_curve_45", isl_boardwalk_curve_45, 5000, "coast"), ("isl_boardwalk_stairs", isl_boardwalk_stairs, 5000, "coast"),
    ("isl_pier_straight", isl_pier_straight, 2500, "coast"), ("isl_pier_t_end", isl_pier_t_end, 5000, "coast"),
    ("isl_pier_ladder", isl_pier_ladder, 600, "coast"),
    ("isl_beach_umbrella", isl_beach_umbrella, 800, "beach"), ("isl_lounger", isl_lounger, 800, "beach"),
    ("isl_lifeguard_tower", isl_lifeguard_tower, 3000, "beach"),
    ("isl_lighthouse", isl_lighthouse, 10000, "hero"),
    ("isl_rowboat", isl_rowboat, 2500, "boat"), ("isl_fishing_boat", isl_fishing_boat, 5000, "boat"),
    ("isl_motor_launch", isl_motor_launch, 4000, "boat"), ("isl_snack_ferry", isl_snack_ferry, 10000, "boat"),
    ("isl_buoy_marker", isl_buoy_marker, 800, "coast"), ("isl_buoy_mooring", isl_buoy_mooring, 400, "coast"),
    ("isl_far_island_a", isl_far_island_a, 600, "horizon"), ("isl_far_island_b", isl_far_island_b, 600, "horizon"),
    ("isl_far_island_c", isl_far_island_c, 600, "horizon"),
    ("isl_skyline_card_a", isl_skyline_card_a, 300, "horizon"), ("isl_skyline_card_b", isl_skyline_card_b, 300, "horizon"),
]
BUILDERS = {n: f for n, f, _, _ in ASSETS}
BUDGET = {n: b for n, _, b, _ in ASSETS}
CATEGORY = {n: c for n, _, _, c in ASSETS}
MESHPART_MAX_TRIS = 3900
LOD1_MAX = 0.40                                     # buildings / towers: LOD1 <= 40 % of LOD0
WALL_RENAME = {"isl_midrise_a": CORAL, "isl_midrise_b": MINT, "isl_midrise_c": LILAC_W, "isl_midrise_d": BUTTER_W,
               "isl_tower_a": SKY_W, "isl_tower_b": MINT, "isl_tower_c": CORAL}
FOOTPRINT = {"isl_midrise_c": 84.0, "isl_shoprow_a": 132.0, "isl_shoprow_b": 84.0}


def split_groups(mb, limit=MESHPART_MAX_TRIS):
    """Split any material group over `limit` tris into stacked chunks (<group>, <group>Up, <group>Up2...) by height."""
    groups = {}
    for f in mb.faces:
        groups.setdefault(f[1].split("/")[0], []).append(f)
    out = MB()
    for g, fs in groups.items():
        tris = sum(len(f[0]) - 2 for f in fs)
        if tris <= limit:
            out.faces += fs
            continue
        n = int(math.ceil(tris / float(limit)))
        fs = sorted(fs, key=lambda f: sum(p[2] for p in f[0]) / len(f[0]))
        per, cur, k = tris / float(n), 0, 0
        for f in fs:
            name = g if k == 0 else "%sUp%s" % (g, "" if k == 1 else k)
            if k:
                K.GROUP_MAT[name] = K.GROUP_MAT.get(g, g)
            fam = name + f[1][len(g):]
            out.faces.append((f[0], fam, f[2]))
            cur += len(f[0]) - 2
            if cur >= per * (k + 1) and k < n - 1:
                k += 1
    return out


WALL_COLOUR = {CORAL: "Coral", MINT: "Mint", PINK: "Pink", CREAM_W: "Cream", BUTTER_W: "Butter", LILAC_W: "Lilac",
               SKY_W: "Sky"}


def restyle(mb):
    """Stylized-realism material remap: Crumbton stucco -> tinted island wall (upper) / base (ground storey, street grime),
    PlasterCream -> island plaster, Trim atlas -> island trim sheet (same regions, edge wear)."""
    out = MB()
    for pts, fam, uv in mb.faces:
        g = fam.split("/")[0]
        rest = fam[len(g):]
        if g in WALL_COLOUR:
            low = max(p[2] for p in pts) <= GZ + 0.05 and min(p[2] for p in pts) >= -0.05
            fam = ("IslBase" if low else "IslWall") + WALL_COLOUR[g]
        elif g == PLASTER:
            fam = ISLPLASTER
        elif g == "Trim":
            fam = ISLTRIM + rest
        out.faces.append((pts, fam, uv))
    return out


def build(name, lod):
    del TIERS[:]
    return split_groups(restyle(BUILDERS[name](lod)))


def rename_for(name, groups):
    """'*_Walls' / '*_WallsBase' for the single-colour buildings (tint-swappable like the old houses)."""
    w = WALL_RENAME.get(name)
    if not w:
        return None
    out = {}
    for g in groups:
        for pre, new in (("IslWall" + WALL_COLOUR[w], "Walls"), ("IslBase" + WALL_COLOUR[w], "WallsBase")):
            if g == pre or g.startswith(pre + "Up"):
                out[g] = new + g[len(pre):]
    return out


# =============================================================== collision (Blender boxes; optional yaw)
def collision_boxes(n, mb, tiers):
    bb = H.bounds(mb)
    (x0, x1), (y0, y1), (z0, z1) = bb["x"], bb["y"], bb["z"]
    cat = CATEGORY[n]
    if cat in ("building", "tower"):
        out, last = [], None
        for (bx0, by0, bx1, by1), za, zb in tiers:
            if last and last[0] == (bx0, by0, bx1, by1) and abs(last[2] - za) < 2.0:
                last[2] = zb
                continue
            last = [(bx0, by0, bx1, by1), za, zb]
            out.append(last)
        return [("Mass%d" % i, a[0], a[1], za, a[2], a[3], zb) for i, (a, za, zb) in enumerate(out)][:8]
    if cat == "horizon" or n in ("isl_paving_tile", "isl_paving_inlay"):
        return []
    if n.startswith("isl_boardwalk"):
        path = Straight(32.0) if n in ("isl_boardwalk_straight", "isl_boardwalk_stairs") else \
            Arc(48.0, 22.5) if n.endswith("22") else Arc(32.0, 45.0)
        out = []
        chunks = 1 if isinstance(path, Straight) else 2
        for c in range(chunks):
            pa, pb = path(c / float(chunks)), path((c + 1) / float(chunks))
            cx, cy = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
            ln = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) + (0.6 if chunks > 1 else 0.0)
            yaw = math.degrees(math.atan2(pb[1] - pa[1], pb[0] - pa[0]))
            out.append(("Deck%d" % c, cx - ln / 2, cy - 6.0, -0.9, cx + ln / 2, cy + 6.0, 0.0, yaw))
            out.append(("RailL%d" % c, cx - ln / 2, cy + 5.6, 0.0, cx + ln / 2, cy + 6.0, 3.6, yaw))
            if n != "isl_boardwalk_stairs":
                out.append(("RailR%d" % c, cx - ln / 2, cy - 6.0, 0.0, cx + ln / 2, cy - 5.6, 3.6, yaw))
        if n == "isl_boardwalk_stairs":
            ga, gb = 32.0 * 0.25 + 0.5, 32.0 * 0.25 + 6.5
            out += [("RailRa", 0.0, -6.0, 0.0, ga, -5.6, 3.6, 0.0), ("RailRb", gb, -6.0, 0.0, 32.0, -5.6, 3.6, 0.0),
                    ("Landing", ga, -12.0, -0.9, gb, -6.0, 0.0, 0.0), ("StairRail", ga - STAIR_RUN * STAIR_N, -12.0, -12.0, gb, -11.6, 3.6, 0.0)]
        return out
    if n == "isl_pier_straight":
        return [("Deck", -12, -5, PIER_Z - 0.8, 12, 5, PIER_Z)]
    if n == "isl_pier_t_end":
        return [("Stem", -12, -5, PIER_Z - 0.8, 0, 5, PIER_Z), ("Head", 0, -16, PIER_Z - 0.8, 14, 16, PIER_Z)]
    if n == "isl_lighthouse":
        return [("Base", -9.5, -9.5, -3.0, 9.5, 9.5, 4.0), ("Tower", -5.2, -5.2, 4.0, 5.2, 5.2, 45.7), ("Gallery", -6.2, -6.2, 42.0, 6.2, 6.2, 45.7),
                ("Lantern", -3.6, -3.6, 45.7, 3.6, 3.6, 58.0)]
    if n == "isl_lifeguard_tower":
        return [("Deck", -4.2, -3.8, 6.6, 4.2, 3.6, 7.4), ("Cabin", -2.8, -1.6, 7.4, 2.8, 3.2, 12.1), ("Legs", -3.7, -3.2, 0.0, 3.7, 3.2, 6.6)]
    if CATEGORY[n] == "boat":
        return [("Hull", x0 * 0.92, y0 * 0.95, z0, x1 * 0.92, y1 * 0.95, min(z1, 3.0))]
    if n == "isl_clock_tower":
        return [("Base", -5.5, -5.5, 0.0, 5.5, 5.5, 2.0), ("Shaft", -4.3, -4.3, 2.0, 4.3, 4.3, 44.0)]
    if n == "isl_beach_umbrella":
        return [("Pole", -0.3, -0.3, 0.0, 0.3, 0.3, 7.0)]
    if n == "isl_pier_ladder":
        return []
    return [("Body", x0, y0, max(z0, 0.0), x1, y1, z1)]


def rb_boxes(boxes):
    out = []
    for bx in boxes:
        n_, x0, y0, z0, x1, y1, z1 = bx[:7]
        d = dict(name=n_, size=[round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3)],
                 offset=[round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round(-(y0 + y1) / 2, 3)])
        if len(bx) > 7 and abs(bx[7]) > 1e-6:
            d["yaw_deg"] = round(bx[7], 3)
            d["note"] = "rotate the box about its own centre by yaw_deg (Roblox Y axis)"
        out.append(d)
    return out


def sign_plates(mb):
    """Every Trim sign_board face = one text plate: Roblox centre (from the pivot), size and facing."""
    out = []
    for pts, fam, _ in mb.faces:
        if not fam.endswith("/sign_board"):
            continue
        nrm = K._norm(K._newell(pts))
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        c, s = H.roblox_box(lo, hi)
        rb_n = [round(nrm[0], 3), round(nrm[2], 3), round(-nrm[1], 3)]
        w = max(s[0], s[2])
        out.append(dict(centre=c, size=[round(w, 2), round(s[1], 2)], normal=rb_n, group=fam.split("/")[0]))
    return out


# =============================================================== checks
def checks(m0, m1):
    errs = []
    for n, _, bud, cat in ASSETS:
        t0, t1 = m0[n].tris(), m1[n].tris()
        g = K.groups_of(m0[n])
        if t0 > bud:
            errs.append("%s LOD0 %d > %d" % (n, t0, bud))
        if max(g.values()) > MESHPART_MAX_TRIS + 300:
            errs.append("%s MeshPart %d tris" % (n, max(g.values())))
        if cat in ("building", "tower") and t1 > LOD1_MAX * t0:
            errs.append("%s LOD1 %.0f%% > %.0f%%" % (n, 100.0 * t1 / t0, LOD1_MAX * 100))
        if cat in ("building", "tower"):
            bb = H.bounds(m0[n])
            hw = FOOTPRINT.get(n, 36.0) / 2.0
            if bb["x"][0] < -hw - 2.0 or bb["x"][1] > hw + 2.0 or bb["y"][0] < -20.0 or bb["y"][1] > 19.0:
                errs.append("%s leaves its lot footprint %s" % (n, bb))
    return errs


# =============================================================== layout (lots freed by the removed houses)
LOTS = [  # id, mesh, Roblox position, yaw, note  (house lots from tools/studio/PlaceHousesStreets.luau)
    ("Downtown_TowerA", "isl_tower_a", (352, 0, -282), 0, "House_04 lot"),
    ("Downtown_TowerC", "isl_tower_c", (400, 0, -282), 0, "House_05 lot (tallest, centre of the cluster)"),
    ("Downtown_TowerB", "isl_tower_b", (448, 0, -282), 0, "House_06 lot"),
    ("Row_South_1", "isl_shoprow_a", (208, 0, -282), 0, "House_01..03 strip (one 132-wide row)"),
    ("Midrise_South_1", "isl_midrise_a", (552, 0, -282), 0, "House_07 lot"),
    ("Row_South_2", "isl_shoprow_b", (624, 0, -282), 0, "House_08 + 09 lots (84 wide)"),
    ("Midrise_North_1", "isl_midrise_b", (160, 0, 282), 180, "House_10 lot"),
    ("Midrise_North_2", "isl_midrise_c", (232, 0, 282), 180, "House_11 + 12 lots (84 wide)"),
    ("Midrise_North_3", "isl_midrise_d", (352, 0, 282), 180, "House_13 lot"),
    ("Corner_Shop_N", "isl_shoprow_c", (400, 0, 282), 180, "House_14 lot"),
    ("Midrise_North_4", "isl_midrise_a", (448, 0, 282), 180, "House_15 lot (colour swap Walls -> StuccoMint)"),
    ("Row_North_1", "isl_shoprow_a", (600, 0, 282), 180, "House_16..18 strip"),
    ("B4_1", "isl_shoprow_c", (168, 0, 57), 180, "House_19 lot (B4)"),
    ("B4_2", "isl_midrise_d", (248, 0, 57), 180, "House_20 lot (B4)"),
    ("B4_3", "isl_midrise_b", (208, 0, 153), 0, "House_21 lot (B4)"),
]


def end_pose(path):
    x, y, h = path(1.0)
    return dict(blender_xy_heading=[round(x, 3), round(y, 3), round(math.degrees(h), 3)],
                roblox_offset=[round(x, 3), 0.0, round(-y, 3)], yaw_add_deg=round(math.degrees(h), 3))


# =============================================================== textures
def _coast_region(name, s, seed):
    np = K._np()
    X, Y = K._grid(s)
    one = np.ones_like(X)
    hx, mix, ss = K._hex, K._mix, K._ss
    fine = K.pnoise(s, seed, beta=0.6, kmin=20)
    mid = K.pnoise(s, seed + 1, beta=1.4, kmin=2)
    metal, tgt, h = 0.0 * one, 0.15, 0.1 * fine
    if name == "piling":
        g = K.pnoise(s, seed + 2, beta=1.0, kmin=2, ax=1.0, ay=10.0)
        wood = mix(hx("#8C7E6C") * one[..., None], hx("#5E5244") * one[..., None], ss(-1, 1.5, g))
        wet = ss(0.5, 0.42, Y + 0.04 * mid)
        algae = mix(hx("#2E2A24") * one[..., None], hx("#3D5A2E") * one[..., None], ss(-0.5, 1.5, mid))
        barn = ss(2.0, 2.5, K.pnoise(s, seed + 3, beta=0.2, kmin=60)) * ss(0.3, 0.2, Y)
        col = mix(wood, algae, wet)
        col = mix(col, hx("#D8D0C0") * one[..., None], barn)
        h, rough = 0.4 * g + barn, 0.85 - 0.45 * wet
    elif name == "rope":
        tw = np.sin((X * 6 + Y * 18) * 2 * math.pi)
        col = hx("#C8B48A") * (0.85 + 0.12 * tw + 0.04 * fine)[..., None] * one[..., None]
        h, rough, tgt = 0.8 * tw, 0.9 * one, 0.3
    elif name == "deck_teak":
        fy = (Y * 6) % 1.0
        g = K.pnoise(s, seed + 2, beta=1.0, kmin=2, ax=10.0, ay=1.0)
        caulk = ss(0.06, 0.03, np.minimum(fy, 1 - fy))
        col = mix(hx("#A8693A") * (1 + 0.1 * g)[..., None], hx("#2B2420") * one[..., None], caulk)
        h, rough = 0.3 * g - caulk, 0.35 + 0.2 * caulk
    elif name in ("hull_white", "hull_navy", "antifoul_red", "fabric_coral"):
        c = {"hull_white": "#F2EFE8", "hull_navy": "#24395A", "antifoul_red": "#9E3B32", "fabric_coral": "#E8735A"}[name]
        streak = K.pnoise(s, seed + 2, beta=1.0, kmin=3, ax=1.0, ay=10.0)
        col = hx(c) * (0.97 + 0.03 * fine - 0.04 * ss(0.8, 2.4, streak))[..., None] * one[..., None]
        rough = {"hull_white": 0.3, "hull_navy": 0.28, "antifoul_red": 0.75, "fabric_coral": 0.9}[name] + 0.05 * fine
        if name == "fabric_coral":
            w = np.sin(X * s * math.pi * 0.5) * np.sin(Y * s * math.pi * 0.5)
            col = col * (0.96 + 0.04 * w)[..., None]
            h = 0.3 * w
    elif name == "canvas":
        w = np.sin(X * s * math.pi * 0.5) * np.sin(Y * s * math.pi * 0.5)
        col = hx("#F1E8D4") * (0.95 + 0.03 * w + 0.03 * mid)[..., None] * one[..., None]
        h, rough = 0.3 * w, 0.9 * one
    elif name == "life_ring":
        q = (np.floor(Y * 4) % 2).astype(np.float32)
        col = mix(np.broadcast_to(hx("#F4F1EA"), X.shape + (3,)), np.broadcast_to(hx("#D23A3F"), X.shape + (3,)), q)
        col = col * (0.96 + 0.04 * fine)[..., None]
        rough = 0.45 * one
    elif name == "lens":
        ridge = 0.5 + 0.5 * np.sin(Y * 2 * math.pi * 10)
        col = mix(hx("#FFE9A8") * one[..., None], hx("#FFFBEA") * one[..., None], ridge)
        h, rough, tgt = ridge, 0.08 * one, 0.3
    elif name == "wet_stone":
        blk = ss(0.03, 0.06, np.minimum(np.abs(((X * 4 + np.floor(Y * 3) * 0.5) % 1.0) - 0.5), 0.5) * 0 +
                 np.minimum(np.minimum((X * 4 + np.floor(Y * 3) * 0.5) % 1.0, 1 - (X * 4 + np.floor(Y * 3) * 0.5) % 1.0),
                            np.minimum((Y * 3) % 1.0, 1 - (Y * 3) % 1.0)))
        col = mix(hx("#4A4740") * (1 + 0.1 * mid)[..., None], hx("#3E5530") * one[..., None], ss(0.6, 0.1, Y) * ss(-0.5, 1.2, mid))
        col = mix(hx("#26241F") * one[..., None], col, blk)
        barn = ss(2.0, 2.5, K.pnoise(s, seed + 3, beta=0.2, kmin=60))
        col = mix(col, hx("#D4CCBC") * one[..., None], barn * 0.8)
        h, rough = blk + 0.3 * fine + barn, 0.3 + 0.15 * fine
    elif name == "verdigris":
        st = K.pnoise(s, seed + 2, beta=1.0, kmin=3, ax=1.0, ay=8.0)
        col = mix(hx("#5FA391") * one[..., None], hx("#3E7A6C") * one[..., None], ss(0.0, 2.0, st))
        col = mix(col, hx("#A0623B") * one[..., None], ss(1.8, 2.6, K.pnoise(s, seed + 3, beta=0.6, kmin=10)) * 0.6)
        rough, metal = 0.55 + 0.1 * fine, 0.2 * one
    elif name == "clock_face":
        d = np.sqrt((X - 0.5) ** 2 + (Y - 0.5) ** 2) * 2
        ang = np.arctan2(Y - 0.5, X - 0.5)
        tick = ss(0.06, 0.02, np.abs(((ang / (2 * math.pi) * 12) % 1.0) - 0.5) * 0 + np.minimum(((ang / (2 * math.pi) * 12) % 1.0),
                                                                                               1 - ((ang / (2 * math.pi) * 12) % 1.0)) * 3.0)
        col = hx("#F4ECD9") * (0.98 + 0.02 * fine)[..., None] * one[..., None]
        col = mix(col, hx("#2D2A26") * one[..., None], tick * ss(0.7, 0.72, d) * ss(0.9, 0.88, d))
        col = mix(col, hx("#C99A45") * one[..., None], ss(0.93, 0.95, d) + ss(0.12, 0.1, d))
        col = mix(col, hx("#2D2A26") * one[..., None], ss(0.62, 0.6, d) * ss(0.58, 0.6, d) * 0.6)
        rough = 0.4 * one
    elif name == "buoy_stripe":
        q = (np.floor(Y * 4) % 2).astype(np.float32)
        col = mix(np.broadcast_to(hx("#F2EEE6"), X.shape + (3,)), np.broadcast_to(hx("#D23A3F"), X.shape + (3,)), q)
        col = col * (0.96 + 0.04 * fine - 0.05 * ss(1.0, 2.5, mid))[..., None]
        rough = 0.4 + 0.1 * ss(1.0, 2.5, mid)
    elif name == "hedge":
        leaf = K.pnoise(s, seed + 2, beta=0.3, kmin=30)
        col = mix(hx("#2F5A26") * one[..., None], hx("#6E9C45") * one[..., None], ss(-1.2, 1.6, leaf + 0.4 * mid))
        col = mix(col, hx("#9DBF6A") * one[..., None], ss(1.6, 2.4, leaf) * 0.6)
        h, rough, tgt = leaf, 0.8 * one, 0.4
    elif name == "stripe_teal":
        q = (np.floor(X * 8) % 2).astype(np.float32)
        w = np.sin(X * s * math.pi * 0.5) * np.sin(Y * s * math.pi * 0.5)
        col = mix(np.broadcast_to(hx("#F4EEDF"), X.shape + (3,)), np.broadcast_to(hx("#3FA7A0"), X.shape + (3,)), q)
        col = col * (0.96 + 0.03 * w)[..., None]
        h, rough = 0.3 * w, 0.88 * one
    else:
        raise ValueError(name)
    return np.clip(col, 0, 1), h * one, np.clip(rough * one, 0, 1), np.clip(metal * one, 0, 1), tgt


def tex_atlas(n, regions, fn, seed0):
    np = K._np()
    s = n // K.ATLAS_GRID
    col = np.zeros((n, n, 3), np.float32)
    nrm = np.zeros((n, n, 3), np.float32)
    rough = np.zeros((n, n), np.float32)
    metal = np.zeros((n, n), np.float32)
    for i, name in enumerate(regions):
        c, h, r, m, tgt = fn(name, s, seed0 + i * 17)
        cx, ry = i % K.ATLAS_GRID, K.ATLAS_GRID - 1 - i // K.ATLAS_GRID
        sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 1) * s))
        col[sl], rough[sl], metal[sl] = c, r, m
        nrm[sl] = K.normal_map(h, tgt)
    return col, nrm, rough, metal


def _horizon_region(name, s, seed):
    np = K._np()
    X, Y = K._grid(s)
    one = np.ones_like(X)
    hx, mix, ss = K._hex, K._mix, K._ss
    fine = K.pnoise(s, seed, beta=0.8, kmin=8)
    haze = hx("#BFD2DE")
    if name.startswith("hill"):
        top = {"hill_green": "#86A693", "hill_rock": "#8D979E", "hill_sand": "#9DB29F"}[name]
        col = mix(hx("#C9C4AE") * one[..., None], hx("#8E9897") * one[..., None], ss(0.48, 0.56, Y))
        col = mix(col, hx(top) * one[..., None], ss(0.58, 0.68, Y))
        col = col * (1 + 0.04 * fine)[..., None]
    elif name == "spire_gold":
        col = hx("#D8C79C") * one[..., None]
    else:
        base = {"sky_back": "#C6D1DA", "sky_front": "#B8C3CC", "sky_pink": "#D5C0C4", "sky_mint": "#BDD3CB",
                "sky_cream": "#D7CFBF"}.get(name, "#C6D1DA")
        gx, gy = (X * 8) % 1.0, (Y * 12) % 1.0
        win = ss(0.3, 0.25, np.abs(gx - 0.5)) * ss(0.3, 0.25, np.abs(gy - 0.5))
        col = mix(hx(base) * one[..., None], hx(base) * 0.88 * one[..., None], win * 0.6)
    col = mix(col, haze * one[..., None], 0.25 * one)
    return np.clip(col, 0, 1), 0.0 * one, 0.8 * one, 0.0 * one, 0.02


def _grime_fields(n, seed):
    """Shared noise stack: macro / mid / fine / speck, all seamless (periodic)."""
    return (K.pnoise(n, seed, beta=1.8, kmin=1), K.pnoise(n, seed + 1, beta=1.1, kmin=5),
            K.pnoise(n, seed + 2, beta=0.55, kmin=60), K.pnoise(n, seed + 3, beta=0.2, kmin=90))


def _streaks(n, seed, starts, length=0.2, density=0.9):
    """Rain streaks hanging below horizontal lines at v in `starts` (texture v, row 0 = bottom = low z)."""
    np = K._np()
    X, Y = K._grid(n)
    col = K.pnoise(n, seed, beta=1.0, kmin=6, ax=1.0, ay=40.0)          # smooth along v, varies across u
    wob = K.pnoise(n, seed + 1, beta=1.2, kmin=3, ax=1.0, ay=8.0)
    out = np.zeros_like(X)
    for s0 in starts:
        dy = (s0 - Y) % 1.0
        ln = length * (0.6 + 0.5 * K._ss(-1.0, 1.5, wob))
        out = np.maximum(out, np.exp(-dy / np.maximum(ln, 1e-3)) * (dy < 0.55) * K._ss(1.4 - density, 2.2 - density, col))
    return np.clip(out, 0, 1)


def tex_isl_wall(n):
    """Neutral warm-white troweled stucco, tinted per colour family. Tile = 20 x 20 studs aligned to floors (v = z / 20):
    repainted panel patches, rain streaks under the sill lines (z 16.75 / 26.75 ...) and the coping, hairline cracks,
    chipped spots showing grey render, strong trowel / grain normal."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    X, Y = K._grid(n)
    one = np.ones_like(X)
    macro, mid, fine, speck = _grime_fields(n, 5001)
    trowel = np.clip(K.pnoise(n, 5005, beta=1.3, kmin=4, ax=1.0, ay=2.5) - 0.3, 0, None)
    warp = 0.03 * K.pnoise(n, 5006, beta=1.6, kmin=2)
    bx, by = np.floor((X + warp) * 4) % 4, np.floor((Y + warp) * 2) % 2
    rng = np.random.default_rng(5007)
    tone = (0.955 + 0.075 * rng.random(8))[(by * 4 + bx).astype(np.int32)]
    streak = _streaks(n, 5010, (0.3375, 0.8375, 0.39, 0.89), length=0.16) * 0.9
    streak = np.maximum(streak, _streaks(n, 5013, (0.999,), length=0.35, density=0.6) * 0.6)
    # v2 macro weathering (reads at 50-300 studs): broad soft rain bands hanging a whole floor, ledge shadows (painted AO)
    broad = K.pnoise(n, 5014, beta=1.6, kmin=2, ax=1.0, ay=60.0)
    broad = ss(-0.2, 1.6, broad) * (0.55 + 0.45 * ss(0.0, 0.5, (0.34 - Y) % 0.5))
    streak = np.clip(np.maximum(streak, broad * 0.75), 0, 1)
    ledge = np.zeros_like(X)
    for s0, w in ((0.3375, 0.045), (0.8375, 0.045), (0.17, 0.03), (0.67, 0.03)):
        dy = (s0 - Y) % 1.0
        ledge = np.maximum(ledge, np.exp(-dy / w) * (dy < 0.2))
    crack = ss(0.012, 0.0, np.abs(K.pnoise(n, 5020, beta=1.25, kmin=3))) * ss(1.0, 2.0, K.pnoise(n, 5021, beta=1.5, kmin=2))
    chip = ss(2.25, 2.7, K.pnoise(n, 5030, beta=0.55, kmin=18))
    shade = (1.0 + 0.04 * macro + 0.03 * mid + 0.035 * fine + 0.03 * trowel) * tone
    col = hx("#F7F2EA") * shade[..., None]
    col = mix(col, col * hx("#B5AA98"), streak * 0.55)
    col = mix(col, hx("#857C70") * one[..., None], crack * 0.55)
    col = mix(col, hx("#BEB6AA") * (1 + 0.05 * fine)[..., None], chip)
    col = mix(col, hx("#8C8276") * one[..., None], ss(1.9, 2.7, speck) * 0.25)
    col = col * (1.0 - 0.42 * ledge)[..., None]
    col = col * (1.0 - 0.06 * ss(-1.5, 1.5, macro))[..., None]
    h = 0.35 * mid + 0.35 * fine + 0.6 * trowel - 0.9 * chip - 0.8 * crack
    rough = np.clip(0.86 + 0.04 * mid - 0.07 * trowel + 0.05 * streak + 0.05 * chip, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.24), rough


def tex_isl_base(n):
    """Ground storey (v = z / 16, used once from the pavement up): same stucco + street grime at the foot, rain splash
    specks, knee-height scuffs, a drip line under the belt course; tinted like the walls."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    X, Y = K._grid(n)
    one = np.ones_like(X)
    macro, mid, fine, speck = _grime_fields(n, 5101)
    trowel = np.clip(K.pnoise(n, 5105, beta=1.3, kmin=4, ax=1.0, ay=2.5) - 0.3, 0, None)
    edge = 0.03 * K.pnoise(n, 5106, beta=1.2, kmin=3)
    foot = np.clip(ss(0.2, 0.0, Y + edge) * (0.75 + 0.25 * ss(-1, 1.5, mid)) + ss(0.5, 0.0, Y) * 0.35, 0, 1)
    splash = ss(1.5, 2.3, speck) * ss(0.3, 0.04, Y)
    scuff = ss(0.9, 2.1, K.pnoise(n, 5107, beta=1.1, kmin=3, ax=9.0, ay=1.0)) * ss(0.03, 0.1, Y) * ss(0.4, 0.22, Y)
    drip = _streaks(n, 5110, (0.84,), length=0.12) * ss(0.5, 0.75, Y)
    chip = ss(2.2, 2.7, K.pnoise(n, 5130, beta=0.55, kmin=18)) * ss(0.45, 0.1, Y)
    shade = 1.0 + 0.04 * macro + 0.03 * mid + 0.035 * fine + 0.03 * trowel
    col = hx("#F5EFE5") * shade[..., None]
    col = mix(col, hx("#6F665A") * one[..., None], foot * 0.7)
    col = mix(col, hx("#7F766A") * one[..., None], splash * 0.55)
    col = mix(col, col * 0.78, scuff * 0.6)
    col = mix(col, col * hx("#B5AA98"), drip * 0.5)
    col = mix(col, hx("#BEB6AA") * one[..., None], chip)
    h = 0.35 * mid + 0.35 * fine + 0.6 * trowel - 0.9 * chip + 0.3 * splash
    rough = np.clip(0.87 + 0.04 * mid + 0.06 * foot - 0.08 * trowel, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.24), rough


def tex_isl_plaster(n):
    """Cream cast plaster for copings, belts, sills, ribs, reveals (8-stud tile): pitted grain, chipped spots, grime
    blotches and short drips (vertical faces)."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    X, Y = K._grid(n)
    one = np.ones_like(X)
    macro, mid, fine, speck = _grime_fields(n, 5201)
    pores = ss(1.7, 2.6, speck)
    chip = ss(2.3, 2.75, K.pnoise(n, 5230, beta=0.6, kmin=14))
    blot = ss(0.6, 2.2, K.pnoise(n, 5231, beta=1.6, kmin=2))
    drip = _streaks(n, 5210, (0.999, 0.5), length=0.25, density=0.7) * 0.6
    col = hx("#F0E3C8") * (1 + 0.035 * macro + 0.02 * mid + 0.03 * fine - 0.12 * pores)[..., None]
    col = mix(col, col * hx("#B3A58C"), np.clip(blot * 0.35 + drip * 0.5, 0, 1))
    col = mix(col, hx("#B8AD9A") * one[..., None], chip)
    h = 0.25 * mid + 0.4 * fine - 0.5 * pores - 1.0 * chip
    rough = np.clip(0.66 + 0.05 * mid + 0.12 * blot + 0.12 * chip, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.18), rough


def _border(s, seed, width=0.075):
    """Broken edge-wear mask along a trim-sheet cell border (thin trim faces map edge-to-border)."""
    np = K._np()
    X, Y = K._grid(s)
    d = np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y))
    nz = K.pnoise(s, seed, beta=0.9, kmin=5)
    return K._ss(width, width * 0.25, d + 0.025 * nz) * K._ss(-0.4, 0.7, nz), d


def _isl_trim_region(name, s, seed):
    """Crumbton trim cell + stylized-realism wear: chipped paint at the cell borders (= trim edges), tarnished metal,
    grime in pores, smudged glass with a dirty bottom edge, gravel on the roofing."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    col, h, rough, metal, tgt = K._region(name, s, seed)
    X, Y = K._grid(s)
    one = np.ones_like(X)
    wear, d = _border(s, seed + 50)
    grime = ss(0.5, 2.2, K.pnoise(s, seed + 51, beta=1.3, kmin=2))
    speck = ss(2.0, 2.6, K.pnoise(s, seed + 52, beta=0.2, kmin=50))
    scratch = ss(0.02, 0.0, np.abs(K.pnoise(s, seed + 53, beta=1.0, kmin=4, ax=6.0, ay=1.0))) * ss(0.6, 1.8,
                                                                                                    K.pnoise(s, seed + 54, beta=1.4, kmin=2))
    under = {"frame_mint": "#8C9094", "counter_panel": "#8C9094", "awning_coral": "#D9CDB8", "awning_mint": "#D9CDB8",
             "wood_door": "#C2955F", "sign_board": "#C9BB9C", "tank_wood": "#A48A6C"}
    if name in under:
        col = mix(col, hx(under[name]) * one[..., None], wear * 0.9)
        h = h - 0.6 * wear - 0.3 * scratch
        rough = rough + 0.18 * wear
        if name in ("frame_mint", "counter_panel"):
            metal = np.maximum(metal, wear * 0.7)
        col = mix(col, col * 0.82, grime * 0.25 + scratch * 0.4)
    elif name in ("gold", "frame_bronze", "iron_black"):
        tarn = ss(0.16, 0.0, d) * (0.6 + 0.4 * grime)
        col = col * (1 - 0.35 * tarn)[..., None]
        rough = rough + 0.15 * tarn + 0.1 * scratch
        col = mix(col, col * 1.15, scratch * 0.4)
        if name == "iron_black":
            rust = ss(1.6, 2.5, K.pnoise(s, seed + 55, beta=0.9, kmin=6)) * (0.4 + 0.6 * ss(0.12, 0.0, d))
            col = mix(col, hx("#7A4A2E") * one[..., None], rust * 0.7)
            rough, metal = rough + 0.3 * rust, metal * (1 - rust)
        if name == "gold":
            pat = ss(0.85, 0.35, grime) * ss(0.12, 0.0, d)
            col = mix(col, hx("#6E9F84") * one[..., None], pat * 0.35)
    elif name in ("glass_shop", "glass_window"):
        smudge = ss(0.3, 1.9, K.pnoise(s, seed + 56, beta=1.5, kmin=2))
        spots = ss(1.9, 2.5, K.pnoise(s, seed + 57, beta=0.3, kmin=40))
        dirt = ss(0.14, 0.0, Y + 0.02 * grime)
        rough = rough + 0.18 * smudge + 0.3 * spots + 0.35 * dirt
        col = mix(col, hx("#8E887B") * one[..., None], dirt * 0.55)
        col = col * (1 - 0.05 * spots)[..., None]
    elif name in ("cast_stone", "marble", "terrazzo"):
        col = mix(col, hx("#7D7466") * one[..., None], speck * 0.5 + grime * 0.12)
        col = mix(col, col * 1.06, wear * 0.6)
        h = h - 0.5 * speck - 0.4 * wear
        rough = rough + 0.1 * grime
    elif name == "rubber_dark":
        grav = ss(1.3, 2.2, K.pnoise(s, seed + 58, beta=0.15, kmin=70))
        patch = ss(0.8, 1.6, K.pnoise(s, seed + 59, beta=1.6, kmin=2))
        col = mix(col, hx("#8A867E") * one[..., None], grav * 0.6)
        col = mix(col, hx("#1E1E20") * one[..., None], patch * 0.4)
        h = h + grav
        tgt = 0.3
    return np.clip(col, 0, 1), h, np.clip(rough, 0, 1), np.clip(metal, 0, 1), max(tgt, 0.16)


def tex_glass(n):
    """DecoGlass v2 (2 x 2 window cells, one per 8 x 10 floor bay): sky + cloud + neighbour-skyline reflection,
    interiors (curtains, blinds, lamp + furniture, plant), smudges / water spots / rain trails in roughness, chipped
    mint frames, painted reveal AO, grimy sill and streaks down the bronze-chevron spandrel."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    X, Y = K._grid(n)
    one = np.ones_like(X)
    cx, cy = (X * 2) % 1.0, (Y * 2) % 1.0
    cell = (np.floor(X * 2) + 2 * np.floor(Y * 2)).astype(np.int32)
    fine = K.pnoise(n, 3001, beta=0.6, kmin=40)
    mid = K.pnoise(n, 3002, beta=1.4, kmin=3)
    grime = ss(0.4, 2.2, K.pnoise(n, 3003, beta=1.3, kmin=2))
    col = hx("#E9DDC4") * (1 + 0.04 * fine + 0.03 * mid)[..., None] * one[..., None]
    h, rough, metal = 0.2 * fine, 0.8 + 0.05 * fine, 0.0 * one
    ao_x = ss(0.0, 0.06, np.minimum(np.abs(cx - 0.08), np.abs(cx - 0.92)))
    col = col * (0.62 + 0.38 * ao_x)[..., None]
    spand = (cy < 0.27) & (cx > 0.06) & (cx < 0.94)
    sc = hx("#D9C8A6") * (1 + 0.04 * mid + 0.03 * fine)[..., None]
    chev = ss(0.035, 0.0, np.abs(((cy * 3.0 + np.abs(cx - 0.5) * 1.6) % 0.33) - 0.165)) * ss(0.25, 0.2, cy) * ss(0.02, 0.06, cy)
    tarn = ss(0.6, 2.0, mid) * 0.4
    sc = mix(sc, hx("#8A6A45") * (1 - tarn)[..., None], chev * 0.85)
    streak = _streaks(n, 3010, (0.135, 0.635), length=0.07) * ((cx > 0.1) & (cx < 0.9))
    sc = mix(sc, sc * hx("#9A8C76"), streak * 0.6)
    col = np.where(spand[..., None], sc, col)
    h = np.where(spand, 0.4 + 0.7 * chev, h)
    rough = np.where(spand, 0.55 - 0.25 * chev + 0.1 * streak, rough)
    metal = np.where(spand, chev * (1 - tarn), metal)
    sill = (cy >= 0.27) & (cy < 0.3) & (cx > 0.04) & (cx < 0.96)
    col = np.where(sill[..., None], mix(hx("#F4ECDA") * one[..., None], hx("#8D8170") * one[..., None], grime * 0.5), col)
    h = np.where(sill, 1.0, h)
    win = (cy >= 0.3) & (cy < 0.935) & (cx > 0.08) & (cx < 0.92)
    wy = np.clip((cy - 0.3) / 0.635, 0, 1)
    wx = np.clip((cx - 0.08) / 0.84, 0, 1)
    sky = mix(np.broadcast_to(hx("#3A5D6E"), X.shape + (3,)), np.broadcast_to(hx("#B9D6E3"), X.shape + (3,)), wy ** 1.2)
    cloud = ss(0.2, 1.6, K.pnoise(n, 3020, beta=1.6, kmin=2, ax=0.4, ay=1.6)) * ss(0.35, 0.8, wy)
    sky = mix(sky, hx("#F3F6F7") * one[..., None], cloud * 0.55)
    skyline = 0.22 + 0.12 * ss(-1.0, 1.5, K.pnoise(n, 3021, beta=0.3, kmin=8, ax=0.1, ay=3.0))
    sky = mix(sky, hx("#4B5960") * one[..., None], ss(skyline + 0.01, skyline - 0.01, wy) * 0.75)
    sheen = ss(0.05, 0.0, np.abs(((wx * 0.8 + wy * 0.6) * 1.7) % 1.0 - 0.4)) * 0.14
    refl = sky + sheen[..., None]
    room = mix(hx("#4B3A2E") * one[..., None], hx("#B99B78") * one[..., None], ss(0.0, 0.9, wy))
    ceil = ss(0.88, 0.94, wy) * ss(1.0, 0.96, wy)
    room = mix(room, hx("#FFE2B0") * one[..., None], ceil * 0.7)
    furn = ((np.abs(wx - 0.35 - 0.2 * (cell % 2)) < 0.14) & (wy < 0.32)) | ((np.abs(wx - 0.75) < 0.06) & (wy < 0.5) & (cell == 2))
    room = np.where(furn[..., None], hx("#2E2620") * one[..., None], room)
    plant = ss(0.12, 0.08, np.sqrt((wx - 0.82) ** 2 + ((wy - 0.3) * 1.4) ** 2) + 0.03 * fine) * (cell == 3)
    room = mix(room, hx("#3F6A38") * one[..., None], plant)
    lamp = ss(0.1, 0.0, np.sqrt((wx - 0.28) ** 2 + (wy - 0.5) ** 2)) * (cell == 2)
    room = mix(room, hx("#FFD9A0") * one[..., None], lamp * 0.8)
    see = 0.35 + 0.3 * ss(0.8, 0.0, wy)
    g = mix(refl, room, see)
    cur_side = (ss(0.2, 0.15, wx) + ss(0.8, 0.85, wx)) * (cell == 0)
    g = mix(g, hx("#EADBBD") * (0.84 + 0.16 * np.sin(wx * 2 * math.pi * 14))[..., None], np.clip(cur_side, 0, 1) * 0.95)
    blinds = ss(0.6, 0.62, wy) * (cell == 1)
    g = mix(g, hx("#EFE7D6") * (0.82 + 0.18 * np.sin(wy * 2 * math.pi * 40))[..., None], blinds)
    roller = ss(0.42, 0.44, wy) * (cell == 3)
    g = mix(g, hx("#E9B79F") * (0.95 + 0.05 * mid)[..., None], roller)
    dirt = ss(0.12, 0.0, wy + 0.03 * mid)
    g = mix(g, hx("#7E7769") * one[..., None], dirt * 0.45)
    col = np.where(win[..., None], g, col)
    smudge = ss(0.3, 1.9, K.pnoise(n, 3030, beta=1.5, kmin=2))
    spots = ss(1.9, 2.5, K.pnoise(n, 3031, beta=0.3, kmin=50))
    trail = _streaks(n, 3032, (0.97, 0.47), length=0.3, density=0.5)
    gr = 0.04 + 0.16 * smudge + 0.3 * spots + 0.12 * trail + 0.35 * dirt + 0.7 * np.clip(cur_side + blinds + roller, 0, 1)
    rough = np.where(win, gr, rough)
    h = np.where(win, -0.4 + 0.15 * spots, h)
    fw = 0.022
    frame = win & ((np.abs(cx - 0.08) < fw) | (np.abs(cx - 0.92) < fw) | (np.abs(cy - 0.3) < fw) | (np.abs(cy - 0.935) < fw * 0.9)
                   | (np.abs(cx - 0.5) < fw * 0.6) | (np.abs(wy - 0.78) < 0.02))
    fchip = ss(1.4, 2.2, K.pnoise(n, 3040, beta=0.5, kmin=30))
    fc = mix(hx("#5FB69C") * (0.95 + 0.05 * fine)[..., None], hx("#8C9094") * one[..., None], fchip)
    col = np.where(frame[..., None], fc, col)
    h = np.where(frame, 0.6 - 0.4 * fchip, h)
    rough = np.where(frame, 0.42 + 0.2 * fchip, rough)
    metal = np.where(frame, fchip * 0.7, metal)
    head = (cy >= 0.935) & (cx > 0.04) & (cx < 0.96)
    col = np.where(head[..., None], hx("#EFE4CF") * (1 - 0.35 * ss(0.96, 0.935, cy))[..., None], col)
    return np.clip(col, 0, 1), K.normal_map(h, 0.22), np.clip(rough, 0, 1), np.clip(metal, 0, 1)


def tex_wood(n):
    """CoastWood v2: 8 weathered boards per 8-stud tile (along u), staggered butt joints, nail-head pairs over the joists
    every 2 studs (rust halos), knots, grain checks, worn lighter centre lines, dark gaps."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    X, Y = K._grid(n)
    one = np.ones_like(X)
    rows = 8
    r = np.floor(Y * rows).astype(np.int32)
    fy = Y * rows - r
    rng = np.random.default_rng(3101)
    off = rng.random(rows)
    xs = (X + off[r % rows]) % 1.0
    seamd = np.minimum(np.abs(xs - 0.5), np.minimum(xs, 1 - xs))
    seam = ss(0.006, 0.0, seamd)
    tone = (0.8 + 0.32 * rng.random(rows * 2))[(r % rows) * 2 + (xs > 0.5)]
    grain = K.pnoise(n, 3102, beta=1.0, kmin=2, ax=12.0, ay=1.0)
    fineg = K.pnoise(n, 3103, beta=0.6, kmin=30, ax=6.0, ay=1.0)
    check = ss(0.018, 0.0, np.abs(K.pnoise(n, 3104, beta=1.0, kmin=3, ax=14.0, ay=1.0))) * ss(0.8, 1.8, K.pnoise(n, 3105, beta=1.5, kmin=2))
    knot_n = K.pnoise(n, 3106, beta=0.4, kmin=24, ax=2.0, ay=1.0)
    knot = ss(2.3, 2.7, knot_n)
    ring = ss(2.0, 2.3, knot_n) * (1 - knot) * (0.5 + 0.5 * np.sin(knot_n * 30))
    gap = ss(0.07, 0.03, np.minimum(fy, 1 - fy))
    jx = (X * 4) % 1.0
    nd = np.minimum(np.sqrt((np.minimum(jx, 1 - jx) * 2.0) ** 2 + ((fy - 0.3) * 1.0) ** 2),
                    np.sqrt((np.minimum(jx, 1 - jx) * 2.0) ** 2 + ((fy - 0.7) * 1.0) ** 2))
    nail = ss(0.045, 0.03, nd)
    halo = ss(0.13, 0.04, nd) * (1 - nail)
    wearc = ss(0.25, 0.0, np.abs(fy - 0.5)) * 0.08
    col = mix(hx("#A3998A") * one[..., None], hx("#77614D") * one[..., None], ss(-1.0, 1.5, grain)) * \
        (tone * (1 + 0.07 * fineg + wearc))[..., None]
    col = mix(col, hx("#4A3A2C") * one[..., None], knot * 0.8 + ring * 0.35)
    col = mix(col, hx("#3A3029") * one[..., None], check * 0.7)
    col = mix(col, hx("#7A4A2E") * one[..., None], halo * 0.35)
    col = mix(col, hx("#3B3936") * one[..., None], nail)
    col = mix(col, hx("#2A231D") * one[..., None], np.clip(gap + seam * 0.85, 0, 1))
    h = 0.15 * grain + 0.25 * fineg - 1.2 * gap - 0.8 * seam - 0.5 * check + 0.5 * nail - 0.3 * knot
    rough = np.clip(0.84 + 0.05 * fineg + 0.08 * gap - 0.35 * nail, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.3), rough


def tex_paving(n):
    """PlazaPaving v2: 4 x 4 limestone slabs per 16 studs, chipped corners, grimy joints, foot-polished patches,
    stains, pores."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    X, Y = K._grid(n)
    k = 4
    ix, iy = np.floor(X * k).astype(np.int32), np.floor(Y * k).astype(np.int32)
    fx, fy = X * k - ix, Y * k - iy
    d = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) * 4.0
    cd = np.sqrt(np.minimum(fx, 1 - fx) ** 2 + np.minimum(fy, 1 - fy) ** 2) * 4.0
    nz = K.pnoise(n, 3206, beta=0.8, kmin=10)
    chip = ss(0.34, 0.22, cd + 0.08 * nz) * ss(-0.3, 0.6, K.pnoise(n, 3207, beta=1.5, kmin=3))
    face = ss(0.04, 0.1, d) * (1 - chip)
    rng = np.random.default_rng(3201)
    pick = ((ix + iy) % 2).astype(np.float32)
    tone = (0.94 + 0.09 * rng.random(k * k))[(iy % k) * k + (ix % k)]
    mid = K.pnoise(n, 3202, beta=1.3, kmin=3)
    fine = K.pnoise(n, 3203, beta=0.4, kmin=70)
    pores = ss(1.8, 2.6, K.pnoise(n, 3204, beta=0.2, kmin=90))
    stain = ss(1.2, 2.4, K.pnoise(n, 3205, beta=1.6, kmin=1)) * 0.15
    polish = ss(0.0, 1.5, K.pnoise(n, 3208, beta=1.8, kmin=1))
    base = mix(np.broadcast_to(hx("#E9DFCB"), X.shape + (3,)), np.broadcast_to(hx("#D8C7A9"), X.shape + (3,)), pick)
    col = base * (tone * (1 + 0.03 * mid + 0.03 * fine - 0.1 * pores) * (1 - stain))[..., None]
    joint = hx("#6F675A") * (1 + 0.1 * fine)[..., None] * np.ones_like(col)
    col = mix(joint, col, face)
    h = face * (1 + 0.05 * mid + 0.05 * fine - 0.25 * pores)
    rough = np.clip(face * (0.74 + 0.05 * mid - 0.18 * polish) + (1 - face) * 0.93, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.28), rough


def _coast_region_v2(name, s, seed):
    """Coast atlas cell + wear: chipped / scuffed painted cells, stronger normal detail on rope and pilings."""
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    col, h, rough, metal, tgt = _coast_region(name, s, seed)
    wear, d = _border(s, seed + 60)
    scuff = ss(1.0, 2.2, K.pnoise(s, seed + 61, beta=1.0, kmin=4, ax=5.0, ay=1.0))
    one = np.ones_like(rough)
    if name in ("hull_white", "hull_navy", "life_ring", "buoy_stripe", "fabric_coral", "stripe_teal", "canvas"):
        col = mix(col, col * 0.8, scuff * 0.35)
        col = mix(col, hx("#CFC7B6") * one[..., None], wear * 0.6)
        rough = rough + 0.15 * scuff
        h = h - 0.3 * wear
    if name in ("rope", "piling", "wet_stone", "hedge"):
        tgt = tgt * 1.6
    return col, h, rough, metal, max(tgt, 0.16)


def generate_textures(tex, regen=False):
    np = K._np()
    p = lambda f: os.path.join(tex, f)  # noqa: E731
    need = lambda fam: regen or any(not os.path.exists(p(f)) for f in TEXFILES[fam].values())  # noqa: E731
    half = lambda a: a[::2, ::2]  # noqa: E731
    wrote = []
    n = K.TEX_SIZE
    for fam, fn, sz, dark in (("IslWall", tex_isl_wall, n, 1.0), ("IslBase", tex_isl_base, n // 2, 0.8)):
        fams = [fam] + [fam + c for c in WALL_TINTS]
        if any(need(f) for f in fams):
            c, nm, r = fn(n)
            K.save_png(p(TEXFILES[fam]["Normal"]), nm if fam == "IslWall" else half(nm), True)
            K.save_png(p(TEXFILES[fam]["Roughness"]), half(r), True)
            for cname, hexc in WALL_TINTS.items():
                tint = K._hex(hexc) * dark
                cc = np.clip(c * tint, 0, 1)
                K.save_png(p(TEXFILES[fam + cname]["Color"]), cc if sz == n else half(cc))
            wrote.append(fam + " x%d colours" % len(WALL_TINTS))
    for fam, fn, nfull in ((ISLPLASTER, tex_isl_plaster, True), (CWOOD, tex_wood, True), (PAVE, tex_paving, False)):
        if need(fam):
            c, nm, r = fn(n)
            K.save_png(p(TEXFILES[fam]["Color"]), c)
            K.save_png(p(TEXFILES[fam]["Normal"]), nm if nfull else half(nm), True)
            K.save_png(p(TEXFILES[fam]["Roughness"]), half(r), True)
            wrote.append(fam)
    if need(GLASSF):
        c, nm, r, m = tex_glass(n)
        for key, a, nc in (("Color", c, False), ("Normal", nm, True), ("Roughness", half(r), True), ("Metalness", half(m), True)):
            K.save_png(p(TEXFILES[GLASSF][key]), a, nc)
        wrote.append(GLASSF)
    for fam, regions, fn, s0 in ((ISLTRIM, K.REGIONS, _isl_trim_region, 500), (COAST, COAST_REGIONS, _coast_region_v2, 4100)):
        if need(fam):
            c, nm, r, m = tex_atlas(n, regions, fn, s0)
            for key, a, nc in (("Color", c, False), ("Normal", nm, True), ("Roughness", half(r), True), ("Metalness", half(m), True)):
                K.save_png(p(TEXFILES[fam][key]), a, nc)
            wrote.append(fam)
    if need(HORIZ):
        c, _, _, _ = tex_atlas(512, HORIZON_REGIONS, _horizon_region, 4300)
        K.save_png(p(TEXFILES[HORIZ]["Color"]), c)
        wrote.append(HORIZ)
    print("[tex] island textures written: %s" % (", ".join(wrote) or "none (reused)"))


TEX_MEMORY_NOTE = ("Shared island maps (stylized-realism pass): 1024 Color for IslWall (tinted x4 colours), IslBase, IslPlaster, "
                   "IslTrim, DecoGlass, CoastWood, PlazaPaving, Coast; 1024 Normal for IslWall, IslPlaster, IslTrim, DecoGlass, "
                   "CoastWood, Coast; 512 for every other Normal / Roughness / Metalness; Horizon 512. Baked prop atlases: "
                   "5 x (Color 1024 + Normal 1024 for lighthouse/ferry, else 512 + Roughness/Metalness 512). See report "
                   "texture_memory for the totals.")


# =============================================================== run
def run_dry():
    m0 = {n: build(n, 0) for n in BUILDERS}
    m1 = {n: build(n, 1) for n in BUILDERS}
    print("Island city kit (dry run)")
    for n, _, bud, cat in ASSETS:
        g = K.groups_of(m0[n])
        bb = H.bounds(m0[n])
        print("  %-24s %-8s LOD0 %6d LOD1 %6d (%3.0f%%) budget %6d MP %2d max %5d size %s" % (
            n, cat, m0[n].tris(), m1[n].tris(), 100.0 * m1[n].tris() / max(1, m0[n].tris()), bud, len(g), max(g.values()),
            [round(bb["x"][1] - bb["x"][0], 1), round(bb["z"][1] - bb["z"][0], 1), round(bb["y"][1] - bb["y"][0], 1)]))
    errs = checks(m0, m1)
    print("  total unique LOD0 %d" % sum(m.tris() for m in m0.values()))
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


# =============================================================== baked props (AO + curvature wear + painted weathering)
# Props and boats are small enough for a unique bake: each asset is joined into ONE mesh with its own UVs packed into a
# shared 1024 atlas per family (instancing still works: one SurfaceAppearance per atlas). Cycles bakes base colour,
# roughness, metalness, height, convex-edge mask (Bevel-node curvature), AO, and the tangent normal (from a beveled
# high-poly copy where useful); numpy then paints AO, chipped edges, cavity grime, scuffs and per-family weathering
# (waterline algae + salt line + drips on boats, rust streaks and salt on the lighthouse, sand dust on beach props,
# street grime on plaza pieces). Lamp parts stay separate (Neon in Studio).
BAKE_SETS = [("island_lighthouse", ["isl_lighthouse"]), ("island_ferry", ["isl_snack_ferry"]),
             ("island_boats", ["isl_fishing_boat", "isl_motor_launch", "isl_rowboat", "isl_buoy_marker", "isl_buoy_mooring"]),
             ("island_beach", ["isl_lifeguard_tower", "isl_beach_umbrella", "isl_lounger", "isl_pier_ladder"]),
             ("island_plaza", ["isl_clock_tower", "isl_planter_long", "isl_planter_round"])]
BAKED = {n: s for s, ns in BAKE_SETS for n in ns}
BAKE_NORMAL_1024 = {"island_lighthouse", "island_ferry"}
HIGH_POLY = {"isl_lighthouse", "isl_snack_ferry", "isl_fishing_boat", "isl_motor_launch", "isl_rowboat", "isl_clock_tower",
             "isl_lifeguard_tower"}
WEAR_KIND = {"isl_lighthouse": "lighthouse", "isl_snack_ferry": "boat", "isl_fishing_boat": "boat", "isl_motor_launch": "boat",
             "isl_rowboat": "boat", "isl_buoy_marker": "boat", "isl_buoy_mooring": "boat", "isl_lifeguard_tower": "beach",
             "isl_beach_umbrella": "beach", "isl_lounger": "beach", "isl_pier_ladder": "metal", "isl_clock_tower": "plaza",
             "isl_planter_long": "plaza", "isl_planter_round": "plaza"}
KEEP_GROUPS = {"Lamp"}
BAKE_N = 1024
Z_ENC = (20.0, 100.0)            # baked height = (z + 20) / 100


def bake_mesh(mb, name, coll, tex_dir):
    """All non-Lamp faces of an asset as ONE object: per-face material slots (source maps on 'UVMap')."""
    import bpy
    import bmesh
    import pbr_bake
    verts, polys, uvs, midx, mats = [], [], [], [], []
    for pts, fam, uv in mb.faces:
        g = fam.split("/")[0]
        if g in KEEP_GROUPS:
            continue
        mf = K.GROUP_MAT.get(g, g)
        if mf not in mats:
            mats.append(mf)
        i0 = len(verts)
        verts.extend(pts)
        polys.append(list(range(i0, i0 + len(pts))))
        uvs.extend(K.face_uvs(pts, fam, uv))
        midx.append(mats.index(mf))
    me = bpy.data.meshes.new(name + "_Body")
    me.from_pydata(verts, [], polys)
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", [c for p in uvs for c in p])
    me.polygons.foreach_set("material_index", midx)
    for mf in mats:
        me.materials.append(K.ensure_material(mf, tex_dir))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new(name + "_Body", me)
    coll.objects.link(obj)
    pbr_bake.shade(obj, 35.0)
    return obj


def pack_rects(items):
    """items [(name, area)] -> {name: (x, y, w, h)} in the unit square (area-proportional guillotine split)."""
    def rec(its, x, y, w, h):
        if len(its) == 1:
            return {its[0][0]: (x, y, w, h)}
        its = sorted(its, key=lambda t: -t[1])
        g1, g2, s1, s2 = [], [], 0.0, 0.0
        for it in its:
            if s1 <= s2:
                g1.append(it)
                s1 += it[1]
            else:
                g2.append(it)
                s2 += it[1]
        f = s1 / (s1 + s2)
        out = {}
        if w >= h:
            out.update(rec(g1, x, y, w * f, h))
            out.update(rec(g2, x + w * f, y, w * (1 - f), h))
        else:
            out.update(rec(g1, x, y, w, h * f))
            out.update(rec(g2, x, y + h * f, w, h * (1 - f)))
        return out
    return rec(list(items), 0.0, 0.0, 1.0, 1.0)


def mesh_area(obj):
    return sum(p.area for p in obj.data.polygons)


def unwrap_into(obj, rect):
    import pbr_bake
    np = K._np()
    me = obj.data
    bk = me.uv_layers.new(name="BakeUV")
    me.uv_layers.active = bk
    me.uv_layers["UVMap"].active_render = True
    pbr_bake.smart_uv(obj, margin=0.012)
    me = obj.data                                   # edit-mode toggle invalidates layer pointers: re-fetch
    bk = me.uv_layers["BakeUV"]
    a = np.empty(len(bk.data) * 2, np.float32)
    bk.data.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    lo, hi = a.min(0), a.max(0)
    x, y, w, h = rect
    pad = 4.0 / BAKE_N
    s = min((w - 2 * pad) / max(hi[0] - lo[0], 1e-6), (h - 2 * pad) / max(hi[1] - lo[1], 1e-6))
    a = (a - lo) * s + [x + pad, y + pad]
    bk.data.foreach_set("uv", a.ravel())
    me.update()


def _mat_prep(mat, target):
    nt = mat.node_tree
    nodes = nt.nodes
    uvn = nodes.get("ISL_UV") or nodes.new("ShaderNodeUVMap")
    uvn.name = "ISL_UV"
    uvn.uv_map = "UVMap"
    for nd in list(nodes):
        if nd.type == "TEX_IMAGE" and nd.name != "ISL_TGT" and not nd.inputs["Vector"].is_linked:
            nt.links.new(uvn.outputs["UV"], nd.inputs["Vector"])
    tgt = nodes.get("ISL_TGT") or nodes.new("ShaderNodeTexImage")
    tgt.name = "ISL_TGT"
    tgt.image = target
    for nd in nodes:
        nd.select = False
    tgt.select = True
    nodes.active = tgt
    if nodes.get("ISL_EMIT") is None:
        em = nodes.new("ShaderNodeEmission")
        em.name = "ISL_EMIT"
        bev = nodes.new("ShaderNodeBevel")
        bev.name = "ISL_BEVEL"
        bev.samples = 8
        bev.inputs["Radius"].default_value = 0.12
        geo = nodes.new("ShaderNodeNewGeometry")
        geo.name = "ISL_GEO"
        dot = nodes.new("ShaderNodeVectorMath")
        dot.name = "ISL_DOT"
        dot.operation = "DOT_PRODUCT"
        nt.links.new(bev.outputs["Normal"], dot.inputs[0])
        nt.links.new(geo.outputs["Normal"], dot.inputs[1])
        inv = nodes.new("ShaderNodeMath")
        inv.name = "ISL_EDGE"
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        nt.links.new(dot.outputs["Value"], inv.inputs[1])
        mul = nodes.new("ShaderNodeMath")
        mul.name = "ISL_EDGEM"
        mul.operation = "MULTIPLY"
        mul.use_clamp = True
        mul.inputs[1].default_value = 6.0
        nt.links.new(inv.outputs["Value"], mul.inputs[0])
        sep = nodes.new("ShaderNodeSeparateXYZ")
        sep.name = "ISL_SEP"
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        enc = nodes.new("ShaderNodeMath")
        enc.name = "ISL_ZENC"
        enc.operation = "MULTIPLY_ADD"
        enc.inputs[1].default_value = 1.0 / Z_ENC[1]
        enc.inputs[2].default_value = Z_ENC[0] / Z_ENC[1]
        nt.links.new(sep.outputs["Z"], enc.inputs[0])


def _route(mat, ch):
    nt = mat.node_tree
    nodes = nt.nodes
    out = next(nd for nd in nodes if nd.type == "OUTPUT_MATERIAL")
    bsdf = next((nd for nd in nodes if nd.type == "BSDF_PRINCIPLED"), None)
    em = nodes["ISL_EMIT"]
    for ln in list(em.inputs["Color"].links):
        nt.links.remove(ln)
    if ch is None:
        if bsdf is not None:
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return
    em.inputs["Strength"].default_value = 1.0
    if ch in ("Base Color", "Roughness", "Metallic"):
        sock = bsdf.inputs[ch]
        if sock.is_linked:
            nt.links.new(sock.links[0].from_socket, em.inputs["Color"])
        else:
            v = sock.default_value
            em.inputs["Color"].default_value = tuple(v) if ch == "Base Color" else (v, v, v, 1.0)
    elif ch == "Edge":
        nt.links.new(nodes["ISL_EDGEM"].outputs["Value"], em.inputs["Color"])
    elif ch == "Height":
        nt.links.new(nodes["ISL_ZENC"].outputs["Value"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


def enable_gpu():
    import bpy
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt
                break
            except TypeError:
                continue
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = "GPU"
        print("[bake] Cycles device:", prefs.compute_device_type)
    except Exception as exc:                       # noqa: BLE001
        print("[bake] GPU unavailable (%s); baking on CPU" % exc)


def _fimg(name):
    import bpy
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, BAKE_N, BAKE_N, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def _read(img):
    np = K._np()
    a = np.empty(BAKE_N * BAKE_N * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(BAKE_N, BAKE_N, 4)


def _bake(obj, kind, samples, high=None):
    import bpy
    import pbr_bake
    scene = bpy.context.scene
    scene.cycles.samples = samples
    kw = dict(margin=6, use_clear=True, uv_layer="BakeUV")
    if kind == "NORMAL":
        kw.update(type="NORMAL", normal_space="TANGENT")
    elif kind == "AO":
        kw.update(type="AO")
    else:
        kw.update(type="EMIT")
    if high is not None:
        pbr_bake._activate(obj)
        high.select_set(True)
        kw.update(use_selected_to_active=True, cage_extrusion=0.06, max_ray_distance=0.3)
    else:
        pbr_bake._activate(obj)
    bpy.ops.object.bake(**kw)


def bake_set(set_name, objs_by_name, tex):
    """Bake one atlas family. Returns ({map: path}, {asset: rect}, detail notes)."""
    import bpy
    import pbr_bake
    np = K._np()
    hx, mix, ss = K._hex, K._mix, K._ss
    names = [n for n in objs_by_name]
    rects = pack_rects([(n, mesh_area(objs_by_name[n])) for n in names])
    N = BAKE_N
    acc = {k: np.zeros((N, N, 3 if k in ("col", "nrm") else 1), np.float32) for k in ("col", "nrm", "rough", "metal", "ao", "edge", "z")}
    acc["nrm"][...] = (0.5, 0.5, 1.0)
    acc["ao"][...] = 1.0
    kind_px = np.full((N, N), "", dtype=object)
    tmp = _fimg("_isl_bake_tmp")
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.light_settings.distance = 1.6
    for n in names:
        obj = objs_by_name[n]
        print("[bake] unwrap", n)
        unwrap_into(obj, rects[n])
        print("[bake] unwrapped", n)
        mats = [s.material for s in obj.material_slots if s.material]
        for m in mats:
            _mat_prep(m, tmp)
        x, y, w, h = rects[n]
        sl = (slice(int(y * N), int(math.ceil((y + h) * N))), slice(int(x * N), int(math.ceil((x + w) * N))))
        high = None
        if n in HIGH_POLY:
            high = obj.copy()
            high.data = obj.data.copy()
            high.name = obj.name + "_HIGH"
            obj.users_collection[0].objects.link(high)
            try:
                pbr_bake.bevel(high, 0.07)
            except Exception as exc:               # noqa: BLE001
                print("[bake] high-poly bevel failed for %s (%s)" % (n, exc))
                bpy.data.objects.remove(high, do_unlink=True)
                high = None
        for key, ch, kind, smp in (("col", "Base Color", "EMIT", 4), ("rough", "Roughness", "EMIT", 2),
                                   ("metal", "Metallic", "EMIT", 1), ("z", "Height", "EMIT", 1), ("edge", "Edge", "EMIT", 24),
                                   ("ao", None, "AO", 48), ("nrm", None, "NORMAL", 8)):
            for m in mats:
                _route(m, ch)
            print("[bake]  pass", n, key)
            _bake(obj, kind, smp, high if kind == "NORMAL" else None)
            px = _read(tmp)[sl]
            acc[key][sl] = px[..., :3] if acc[key].shape[-1] == 3 else px[..., :1]
        for m in mats:
            _route(m, None)
        kind_px[sl] = WEAR_KIND[n]
        if high is not None:
            bpy.data.objects.remove(high, do_unlink=True)
        print("[bake] %s baked into %s rect %s" % (n, set_name, [round(v, 3) for v in rects[n]]))
    bpy.data.images.remove(tmp)
    lin = np.clip(acc["col"], 0, 1)
    col = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    rough, metal = acc["rough"][..., 0], acc["metal"][..., 0]
    ao, edge = np.clip(acc["ao"][..., 0], 0, 1), np.clip(acc["edge"][..., 0], 0, 1)
    z = acc["z"][..., 0] * Z_ENC[1] - Z_ENC[0]
    one = np.ones_like(rough)
    seed = 7000 + sum(ord(c) for c in set_name)
    mid = K.pnoise(N, seed, beta=1.3, kmin=3)
    chipn = K.pnoise(N, seed + 1, beta=0.7, kmin=12)
    scr = ss(0.02, 0.0, np.abs(K.pnoise(N, seed + 2, beta=1.0, kmin=6, ax=5.0, ay=1.0))) * ss(0.4, 1.8, K.pnoise(N, seed + 3, beta=1.4, kmin=2))
    drip = ss(0.5, 1.9, K.pnoise(N, seed + 4, beta=1.0, kmin=6, ax=1.0, ay=30.0))
    speck = ss(1.8, 2.6, K.pnoise(N, seed + 5, beta=0.2, kmin=80))
    kinds = {k: (kind_px == k) for k in ("boat", "lighthouse", "beach", "plaza", "metal")}
    # 1. baked AO (contact shadow) + cavity grime
    col = col * (0.42 + 0.58 * ao)[..., None]
    cav = ss(0.85, 0.35, ao) * ss(-0.4, 1.2, mid)
    col = mix(col, hx("#4A4238") * one[..., None], cav * 0.3)
    rough = rough + 0.12 * cav
    # 2. curvature edge wear: chipped paint on convex edges (unoccluded), lighter primer / bare metal
    wear = np.clip(edge * 1.4, 0, 1) * ss(0.55, 0.9, ao) * ss(-0.2, 0.9, chipn)
    wear = wear * np.where(kinds["lighthouse"], 1.3, 1.0)
    painted = metal < 0.5
    col = np.where(painted[..., None], mix(col, hx("#DCD5C6") * one[..., None], np.clip(wear, 0, 1) * 0.75),
                   mix(col, col * 1.25, np.clip(wear, 0, 1) * 0.6))
    rough = rough + np.where(painted, 0.2, -0.1) * wear
    # 3. scuffs / scratches
    col = col * (1 - 0.12 * scr)[..., None]
    rough = rough + 0.1 * scr
    # 4. family weathering from the baked height (studs above the pivot)
    b = kinds["boat"]
    band = ss(-0.7, -0.15, z) * ss(0.9, 0.25, z) * b
    col = mix(col, hx("#4C5A36") * (0.85 + 0.3 * ss(-1, 1.5, mid))[..., None], band * 0.6)
    salt = ss(0.09, 0.0, np.abs(z - 1.05 - 0.15 * mid)) * b
    col = mix(col, hx("#ECE8DE") * one[..., None], salt * 0.45)
    hulld = drip * ss(0.4, 1.2, z) * ss(4.5, 2.0, z) * b
    col = mix(col, hx("#6E5A48") * one[..., None], hulld * 0.3)
    rough = rough - 0.3 * band
    lh = kinds["lighthouse"]
    rust = drip * ss(28.0, 38.0, z) * ss(46.5, 44.0, z) * lh
    col = mix(col, hx("#8A5A3C") * one[..., None], rust * 0.55)
    lband = ss(-1.0, -0.3, z) * ss(2.2, 0.8, z) * lh
    col = mix(col, hx("#3F5530") * one[..., None], lband * 0.55)
    col = mix(col, hx("#F2EFE8") * one[..., None], ss(14.0, 4.0, z) * ss(1.5, 4.0, z) * lh * speck * 0.6)
    rough = rough + 0.15 * rust - 0.25 * lband
    be = kinds["beach"]
    sand = ss(1.6, 0.0, z) * ss(-0.5, 1.2, mid) * be + speck * 0.35 * be
    col = mix(col, hx("#D8C59C") * one[..., None], np.clip(sand, 0, 1) * 0.55)
    rough = rough + 0.15 * sand
    pl = kinds["plaza"]
    gr = ss(1.6, 0.0, z) * pl
    col = mix(col, hx("#6E665A") * one[..., None], gr * 0.45)
    col = mix(col, hx("#7E7466") * one[..., None], drip * ss(2.0, 12.0, z) * pl * 0.18)
    me_ = kinds["metal"]
    rustm = ss(1.0, -0.5, z) * me_ + speck * me_ * 0.4
    col = mix(col, hx("#7A4A2E") * one[..., None], np.clip(rustm, 0, 1) * 0.6)
    rough = rough + 0.3 * rustm
    metal = metal * (1 - np.clip(rustm, 0, 1))
    # 5. normal: baked (high-poly bevels + source maps) + chip dents and scratches
    det = -0.9 * wear - 0.4 * scr + 0.2 * speck * (be + pl)
    dn = K.normal_map(det, 0.12) * 2.0 - 1.0
    bn = acc["nrm"] * 2.0 - 1.0
    nn = np.stack([bn[..., 0] + dn[..., 0], bn[..., 1] + dn[..., 1], bn[..., 2]], -1)
    nn = nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6)
    nrm = nn * 0.5 + 0.5
    half = lambda a: a[::2, ::2]  # noqa: E731
    paths = {k: os.path.join(tex, "%s_%s.png" % (set_name, k)) for k in ("Color", "Normal", "Roughness", "Metalness")}
    K.save_png(paths["Color"], np.clip(col, 0, 1))
    K.save_png(paths["Normal"], nrm if set_name in BAKE_NORMAL_1024 else half(nrm), True)
    K.save_png(paths["Roughness"], half(np.clip(rough, 0.03, 1)), True)
    K.save_png(paths["Metalness"], half(np.clip(metal, 0, 1)), True)
    return paths, rects


def finish_baked(obj, set_mat, lod1_target, coll):
    """Drop the source UVs (Roblox reads UV channel 0), single atlas material, LOD1 = decimated copy (same UVs)."""
    import pbr_bake
    me = obj.data
    me.uv_layers.remove(me.uv_layers["UVMap"])
    me.uv_layers.active = me.uv_layers["BakeUV"]
    me.uv_layers["BakeUV"].active_render = True
    me.uv_layers["BakeUV"].name = "UVMap"
    pbr_bake.use_single_material(obj, set_mat)
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = lod.data.name = obj.name + "_LOD1"
    coll.objects.link(lod)
    pbr_bake.decimate_to(lod, max(lod1_target, 12))
    pbr_bake.triangulate(lod)
    return lod


def tint_wall_materials(tex_dir):
    """Preview: IslWall* / IslBase* share one neutral map set; multiply by the family tint (Studio: SurfaceAppearance.Color)."""
    for c, hexc in WALL_TINTS.items():
        rgb = [((v / 255.0 + 0.055) / 1.055) ** 2.4 for v in (int(hexc[1:3], 16), int(hexc[3:5], 16), int(hexc[5:7], 16))]
        for fam in ("IslWall" + c, "IslBase" + c):
            mat = K.ensure_material(fam, tex_dir)
            nt = mat.node_tree
            if nt.nodes.get("ISL_TINT"):
                continue
            bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
            src = bsdf.inputs["Base Color"].links[0].from_socket
            mixn = nt.nodes.new("ShaderNodeMix")
            mixn.name = "ISL_TINT"
            mixn.data_type = "RGBA"
            mixn.blend_type = "MULTIPLY"
            mixn.inputs["Factor"].default_value = 1.0
            nt.links.new(src, mixn.inputs[6])
            mixn.inputs[7].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            nt.links.new(mixn.outputs[2], bsdf.inputs["Base Color"])


def obj_entry(obj, label):
    np = K._np()
    a = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", a)
    a = a.reshape(-1, 3)
    c, s = H.roblox_box([float(v) for v in a.min(0)], [float(v) for v in a.max(0)])
    return dict(meshpart=label, centre=c, size=s)


CLOSEUPS = [  # (label, camera, target, lens)
    ("midrise_street", (12, -44, 6), (0, -16, 8), 32), ("midrise_windows", (-8, -36, 36), (0, -16, 34), 55),
    ("shoprow_front", (68, -40, 9), (58, -14, 9), 30), ("tower_crown", (152, -52, 186), (120, 2, 170), 40),
    ("boardwalk_deck", (-30, -84, 5), (-44, -60, 0), 30), ("lighthouse_base", (40, -186, -6), (40, -150, -6), 32),
    ("lighthouse_gallery", (58, -172, 40), (40, -150, 34), 45), ("ferry_hull", (-48, -176, -8), (-20, -150, -9), 30),
    ("fishing_boat", (112, -162, -2), (90, -140, -10), 32), ("lifeguard_tower", (-86, 14, 8), (-100, 40, 8), 32),
    ("clock_dial", (-162, -14, 34), (-160, 20, 33), 45), ("plaza_planters", (-136, -22, 9), (-150, 4, 1), 30),
]


def render_closeups(out, crumb_tex, objs):
    """Close-up sheet (4 x 3, 512 px tiles): materials at street / deck distance."""
    import bpy
    import pbr_bake
    for c, o0 in objs.values():
        for o in o0.values():
            o.hide_render = True
    cam, text, stage = H.setup_preview(crumb_tex, (-200, 200, -40, 100), sidewalk_fam=PAVE)
    for ob in list(stage.objects):
        if ob.name.startswith("_asphalt"):
            bpy.data.objects.remove(ob, do_unlink=True)
    wm = bpy.data.materials.new("_water_c")
    wm.use_nodes = True
    bs = wm.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.05, 0.3, 0.38, 1)
    bs.inputs["Roughness"].default_value = 0.1
    me = bpy.data.meshes.new("_water_c")
    me.from_pydata([(-3000, -3000, -12.0), (3000, -3000, -12.0), (3000, 3000, -12.0), (-3000, 3000, -12.0)], [], [(0, 1, 2, 3)])
    me.materials.append(wm)
    stage.objects.link(bpy.data.objects.new("_water_c", me))

    def inst(name, x, y, z=0.0, yaw=0.0):
        for o in objs[name][1].values():
            ob = bpy.data.objects.new(o.name + "_c", o.data)
            ob.location = (x, y, z)
            ob.rotation_euler = (0, 0, math.radians(yaw))
            stage.objects.link(ob)
    for m, x, y, z, yaw in (("isl_midrise_a", 0, 0, 0, 0), ("isl_shoprow_c", 58, 0, 0, 0), ("isl_tower_c", 120, 0, 0, 0),
                            ("isl_boardwalk_straight", -60, -60, 0, 0), ("isl_boardwalk_straight", -28, -60, 0, 0),
                            ("isl_lighthouse", 40, -150, -12, 0), ("isl_snack_ferry", -20, -150, -12, 90),
                            ("isl_fishing_boat", 90, -140, -12, -70), ("isl_lifeguard_tower", -100, 40, 0, 0),
                            ("isl_beach_umbrella", -110, 30, 0, 0), ("isl_lounger", -108, 27, 0, 90),
                            ("isl_clock_tower", -160, 20, 0, 0), ("isl_paving_inlay", -160, 20, 0.01, 0),
                            ("isl_planter_long", -150, 2, 0, 0), ("isl_planter_round", -138, 8, 0, 0)):
        inst(m, x, y, z, yaw)
    bpy.context.scene.view_settings.exposure = -0.9      # the preview sky is bright: keep the weathering readable
    prev = os.path.join(out, "previews")
    tmp = os.path.join(prev, "_closeup_tmp")
    os.makedirs(tmp, exist_ok=True)
    paths = []
    for label, loc, tgt, lens in CLOSEUPS:
        paths.append(H.render_view(cam, loc, tgt, lens, os.path.join(tmp, label + ".png"), res=(512, 512)))
    pbr_bake.contact_sheet(paths, os.path.join(prev, NAME + "_closeups.png"), tile=512, cols=4)
    for pth in paths:
        try:
            os.remove(pth)
        except OSError:
            pass
    try:
        os.rmdir(tmp)
    except OSError:
        pass



def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    crumb_tex = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    folder = os.path.join(out, NAME)
    tex = os.path.join(folder, "textures")
    os.makedirs(tex, exist_ok=True)
    pbr_bake.clear_scene()
    K.generate_textures(crumb_tex, reuse=True)
    generate_textures(tex, regen=args.regen_textures)
    for fam, files in TEXFILES.items():
        for key, f in files.items():
            K.TEXSETS[fam][key] = os.path.join(tex, f)
    errs, rows, paths, objs, centres, cols, plates = [], {}, {}, {}, {}, {}, {}
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    m0, m1, tiers = {}, {}, {}
    for n in BUILDERS:
        m0[n] = build(n, 0)
        tiers[n] = list(TIERS)
        m1[n] = build(n, 1)
    errs += checks(m0, m1)
    pending, lod1c, centres1 = {}, {}, {}
    for n, _, bud, cat in ASSETS:
        coll = H.make_collection(n)
        if n in BAKED:
            body = bake_mesh(m0[n], n, coll, crumb_tex)
            lamp0 = K.build_objects(m0[n], n, coll, crumb_tex, only_groups=KEEP_GROUPS)
            lamp1 = K.build_objects(m1[n], n, coll, crumb_tex, suffix="_LOD1", only_groups=KEEP_GROUPS)
            H.hide(list(lamp1.values()))
            pending[n] = (coll, body, lamp0, lamp1)
            lod1c[n] = sum(len(f[0]) - 2 for f in m1[n].faces if f[1].split("/")[0] not in KEEP_GROUPS)
            continue
        rn = rename_for(n, K.groups_of(m0[n]))
        o0 = K.build_objects(m0[n], n, coll, crumb_tex, rename=rn)
        o1 = K.build_objects(m1[n], n, coll, crumb_tex, suffix="_LOD1", rename=rename_for(n, K.groups_of(m1[n])))
        H.hide(list(o1.values()))
        objs[n] = (coll, o0, o1)
        ents = H.part_entries(m0[n], n)
        for e in ents:
            g = e["meshpart"][len(n) + 1:]
            e["meshpart"] = "%s_%s" % (n, (rn or {}).get(g, g))
        centres[n] = ents
    enable_gpu()
    baked_maps = {}
    for set_name, names in BAKE_SETS:
        pths, rects = bake_set(set_name, {n: pending[n][1] for n in names}, tex)
        mat = pbr_bake.final_material(set_name, pths)
        baked_maps[set_name] = dict(maps={k: os.path.relpath(v, folder) for k, v in pths.items()},
                                    assets={n: [round(v, 4) for v in rects[n]] for n in names})
        for n in names:
            coll, body, lamp0, lamp1 = pending[n]
            lod = finish_baked(body, mat, lod1c[n], coll)
            H.hide([lod])
            o0 = dict(Body=body, **lamp0)
            o1 = dict(Body=lod, **lamp1)
            objs[n] = (coll, o0, o1)
            centres[n] = [obj_entry(o, o.name) for o in o0.values()]
            centres1[n] = [obj_entry(o, o.name) for o in o1.values()]
    for n, _, bud, cat in ASSETS:
        coll, o0, o1 = objs[n]
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, n + ".fbx"), os.path.join(folder, n + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=False)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths[n], paths[n + "_LOD1"] = p0, p1
        bb = H.bounds(m0[n])
        rows[n] = dict(category=cat, budget=bud, meshparts=len(o0), parts={o.name: K.tri_count(o) for o in o0.values()},
                       tris_lod0=t(o0), tris_lod1=t(o1), lod1_ratio=round(t(o1) / float(max(1, t(o0))), 2),
                       baked_atlas=BAKED.get(n),
                       size_roblox=[round(bb["x"][1] - bb["x"][0], 2), round(bb["z"][1] - bb["z"][0], 2),
                                    round(bb["y"][1] - bb["y"][0], 2)])
        if t(o0) > bud:
            errs.append("%s LOD0 %d > %d" % (n, t(o0), bud))
        objs[n] = (coll, o0)
        boxes = collision_boxes(n, m0[n], tiers[n])
        if len(boxes) > 8:
            errs.append("%s collision %d > 8" % (n, len(boxes)))
        cols[n] = rb_boxes(boxes)
        pl = sign_plates(m0[n])
        if pl:
            plates[n] = pl
    note = "offsets from each asset pivot (see conventions); Roblox axes (X east, Y up, Z south)"
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note=note, boxes=cols,
                       wedges=dict(isl_boardwalk_stairs=dict(
                           size=[STAIR_RUN * STAIR_N, STAIR_RISE * STAIR_N, 6.0],
                           offset=[8.5 - STAIR_RUN * STAIR_N / 2.0, -STAIR_RISE * STAIR_N / 2.0, 9.0],
                           note="WedgePart, slope rising toward local +X (rotate yaw -90 so the wedge's high end faces +X)")),
                       rules="Box Parts: anchored, Transparency 1, CanTouch false. Visual MeshParts never collide. Horizon, "
                             "paving (the ground collides), ladder: no boxes."), fh, indent=2)
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), [e for v in centres.values() for e in v], note,
                        lod1={n: centres1.get(n) or H.part_entries(m1[n], n, "_LOD1") for n in BUILDERS})
    layout = dict(
        conventions=__doc__.split("Conventions:")[1].split("Outputs")[0].strip(),
        lots=dict(note="Freed house lots (PlaceHousesStreets.luau): strip lots 36 x 40 at z +-282 (centres x 160/208/256, "
                       "352/400/448, 552/600/648, 48 pitch), B4 lots at (168, 57), (248, 57), (208, 153). Double-lot "
                       "pieces sit on the midpoint of two lots, triple-lot pieces on the middle lot. Downtown tower "
                       "cluster = the south-centre block. Suggested assignment:",
                  placements=[dict(id=i, mesh=m, position=list(p_), yaw_deg=y, note=nt) for i, m, p_, y, nt in LOTS],
                  wall_swap="Walls: weathered stucco with the pastel colour BAKED in, one Color map per family "
                            "(island_wall_<colour>_Color upper floors, island_base_<colour>_Color darker ground storey with "
                            "street grime) sharing island_wall/base Normal + Roughness. Families: "
                            + ", ".join("%s %s" % (k, v) for k, v in WALL_TINTS.items()) + ". Recolour a single-colour "
                            "building by swapping the '*_Walls' and '*_WallsBase' SurfaceAppearances to another family; "
                            "no SurfaceAppearance.Color tint needed (leave it white)."),
        boardwalk=dict(width=BW_W, deck_z=0.0, post_depth=BW_DEPTH,
                       end_pose={"isl_boardwalk_straight": end_pose(Straight(32.0)), "isl_boardwalk_stairs": end_pose(Straight(32.0)),
                                 "isl_boardwalk_curve_22": end_pose(Arc(48.0, 22.5)), "isl_boardwalk_curve_45": end_pose(Arc(32.0, 45.0))},
                       chaining="next.CFrame = this.CFrame * CFrame.new(roblox_offset) * CFrame.Angles(0, rad(yaw_add_deg), 0). "
                                "Right turns: place a curve at the END pose of the previous piece with yaw + 180 (it runs back "
                                "to its start). Stairs land 12 below the deck at local x ~-12.5, y -6..-12 (Roblox z 6..12).",
                       lamp="plaza lamp globe: PointLight Range 16, Brightness 1, 255,226,170, Shadows false"),
        pier=dict(deck_above_waterline=PIER_Z, straight="x -12..12 (24 long), chain at +24 along local X",
                  t_end="stem x -12..0: place at a straight pivot + (24, 0, 0)", ladder="pivot under the deck edge; local -Y faces "
                  "the water; deck edge of the straight is at local y +-5"),
        lighthouse=dict(note="pivot at the waterline; footing drum r 10 (-3..4); stand it at the end of the pier / boardwalk.",
                        lamp="*_Lamp MeshPart: Neon 255,236,180 + SpotLight/PointLight Range 16, Shadows false; optional slow "
                             "client spin of a Beam attached at the lens centre (Roblox +4.9 above +45.7)"),
        boats=dict(note="pivot at the waterline, bow = local +Z (Blender -Y). Anchored, static; optional client bob +-0.3 / "
                        "roll +-2 deg. *_Lamp parts Neon.", moored=["isl_rowboat", "isl_fishing_boat", "isl_motor_launch",
                                                                   "isl_snack_ferry"]),
        horizon=dict(note="Place 1000-2000 studs out, base at sea level, -Y (Roblox +Z) toward the island. CastShadow false, "
                          "SurfaceAppearance ColorMap only (haze is baked in: reads unlit), never streamed out "
                          "(ModelStreamingMode Persistent) or use SLIM."),
        text_plates=dict(note="One invisible Part per plate (size w x h x 0.05) placed 0.05 out along 'normal' from "
                              "'centre' (Roblox, from the asset pivot), SurfaceGui on its outward face. Text is up to "
                              "game-director (shop / snack names, SNACK FERRY, LIFEGUARD, HOTEL).", plates=plates),
        import_checklist=[
            "Import each FBX with the repo importer preset (FBX scale 0.01 = 1 stud, -Z forward, Y up); upload each mesh once, "
            "Clone() per placement.",
            "Upload textures/ once; one SurfaceAppearance per material family reused by ID. DecoGlass, CoastWood, PlazaPaving are "
            "TILING maps (UVs > 1): keep them as SurfaceAppearance on the MeshPart, do not convert to Decals.",
            "Buildings / boardwalk / pier use the island maps: IslWall*, IslBase* (one upload, tinted), IslPlaster, IslTrim "
            "(island trim sheet with edge wear), DecoGlass, CoastWood, PlazaPaving, Coast. Paint (boat-free leftovers) uses "
            "the shared crumbton_paint upload.",
            "Baked props: one SurfaceAppearance per atlas (island_lighthouse / island_ferry / island_boats / island_beach / "
            "island_plaza _Color/_Normal/_Roughness/_Metalness), shared by every MeshPart '<asset>_Body' of that atlas.",
            "Every visual MeshPart: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box, RenderFidelity "
            "Automatic. Collision = invisible boxes from _Collision.json (<= 8 per asset).",
            "CastShadow off: props < 4 studs, planters, paving, ladder, buoys, horizon pieces.",
            "*_Lamp MeshParts: Material Neon, no SurfaceAppearance.",
            "Buildings: Model.LevelOfDetail = SLIM, ModelStreamingMode Atomic per building; LOD1 FBX for far placements / "
            "SLIM fallback.",
        ],
        textures=TEX_MEMORY_NOTE,
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    for k, v in sizes.items():
        if v and v > 19.0:
            errs.append("%s FBX %.1f MB > 19 MB" % (k, v))
    report = dict(name=NAME, assets=rows, total_unique_lod0=sum(r["tris_lod0"] for r in rows.values()),
                  textures=TEX_MEMORY_NOTE, texture_memory=texture_memory(tex), baked_atlases=baked_maps,
                  fbx_mb=sizes, errors=errs)
    with open(os.path.join(folder, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, NAME + ".blend"))
    print("")
    print("Island city kit")
    for n, r in rows.items():
        print("  %-24s LOD0 %6d LOD1 %6d (%2.0f%%) MP %d" % (n, r["tris_lod0"], r["tris_lod1"], 100 * r["lod1_ratio"], r["meshparts"]))
    print("  max FBX MB", max(v for v in sizes.values() if v))
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        prev = os.path.join(out, "previews")
        os.makedirs(prev, exist_ok=True)
        lamp_glow()
        S.render_contact(objs, os.path.join(prev, NAME + ".png"), os.path.join(folder, "_tmp_contact"), res=320, cols=8,
                         names=[n for n, _, _, _ in ASSETS])
        render_scene(out, crumb_tex, objs)
        render_closeups(out, crumb_tex, objs)
        render_towers_far(out, crumb_tex, objs)
    return bool(errs)


def render_towers_far(out, crumb_tex, objs):
    """Far shot (~300 studs) of the downtown tower cluster on its lots, mid-rise neighbours, sea behind."""
    import bpy
    for c, o0 in objs.values():
        for o in o0.values():
            o.hide_render = True
    for ob in bpy.data.objects:                  # instances / lights / ground from the earlier preview scenes
        if ob.name.startswith("_") or ob.name.endswith(("_i", "_c")):
            ob.hide_render = True
    cam, text, stage = H.setup_preview(crumb_tex, (-300, 300, -120, 160), sidewalk_fam=PAVE)
    bpy.context.scene.view_settings.exposure = -0.6

    def inst(name, x, y, yaw=0.0):
        for o in objs[name][1].values():
            ob = bpy.data.objects.new(o.name + "_f", o.data)
            ob.location = (x, y, 0.0)
            ob.rotation_euler = (0, 0, math.radians(yaw))
            stage.objects.link(ob)
    # Blender y = -Roblox z: the south strip (z -282) faces +Z = Blender -y toward the camera
    for m, x in (("isl_tower_a", -48), ("isl_tower_c", 0), ("isl_tower_b", 48), ("isl_midrise_a", 152), ("isl_shoprow_b", 224),
                 ("isl_shoprow_a", -192)):
        inst(m, x, 0.0)
    for m, x in (("isl_midrise_b", -192), ("isl_midrise_c", -120), ("isl_midrise_d", 0), ("isl_shoprow_c", 48), ("isl_midrise_a", 96)):
        inst(m, x, 100.0)
    H.render_view(cam, (-60, -330, 70), (0, 40, 90), 32, os.path.join(out, "previews", NAME + "_towers_far.png"))


def texture_memory(tex):
    """GPU estimate per map (RGBA8 + mips = w*h*4*4/3) and block-compressed estimate (~1 B/px incl. mips)."""
    import struct
    rows, tot, comp = {}, 0.0, 0.0
    for f in sorted(os.listdir(tex)):
        if not f.endswith(".png"):
            continue
        with open(os.path.join(tex, f), "rb") as fh:
            w, h = struct.unpack(">II", fh.read(24)[16:24])
        mb = w * h * 4 * 4 / 3.0 / 2 ** 20
        rows[f] = [w, h, round(mb, 2)]
        tot += mb
        comp += w * h * 4 / 3.0 / 2 ** 20
    return dict(maps=rows, rgba8_mips_mb=round(tot, 1), compressed_est_mb=round(comp, 1), count=len(rows))


def lamp_glow():
    import bpy
    m = bpy.data.materials.get("crumbton_" + COAST)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.split("_LOD1")[0].endswith("_Lamp"):
            H.emissive([o], (1.0, 0.9, 0.6), 4.0)
    del m


def render_scene(out, crumb_tex, objs):
    import bpy
    for c, o0 in objs.values():
        for o in o0.values():
            o.hide_render = True
    cam, text, stage = H.setup_preview(crumb_tex, (-260, 260, -30, 200), sidewalk_fam=PAVE)
    for ob in list(stage.objects):
        if ob.name.startswith("_asphalt"):
            bpy.data.objects.remove(ob, do_unlink=True)

    def inst(name, x, y, z=0.0, yaw=0.0):
        for o in objs[name][1].values():
            ob = bpy.data.objects.new(o.name + "_i", o.data)
            ob.location = (x, y, z)
            ob.rotation_euler = (0, 0, math.radians(yaw))
            stage.objects.link(ob)
    wm = bpy.data.materials.new("_water")
    wm.use_nodes = True
    bs = wm.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.05, 0.32, 0.42, 1)
    bs.inputs["Roughness"].default_value = 0.12
    me = bpy.data.meshes.new("_water")
    me.from_pydata([(-3000, -3000, -12), (3000, -3000, -12), (3000, 3000, -12), (-3000, 3000, -12)], [], [(0, 1, 2, 3)])
    me.materials.append(wm)
    stage.objects.link(bpy.data.objects.new("_water", me))
    wl = -12.0
    for m, x, y, yaw in (("isl_shoprow_a", -150, 40, 0), ("isl_tower_a", -36, 60, 0), ("isl_tower_c", 12, 64, 0),
                         ("isl_tower_b", 60, 60, 0), ("isl_midrise_a", 110, 40, 0), ("isl_midrise_d", 160, 40, 0),
                         ("isl_midrise_b", 210, 44, 0), ("isl_clock_tower", -60, 4, 0), ("isl_planter_round", -74, 2, 0),
                         ("isl_planter_long", -44, 2, 0), ("isl_paving_inlay", -60, 4, 0)):
        inst(m, x, y, 0.0, yaw)
    x = -200.0
    for k in range(5):
        inst("isl_boardwalk_stairs" if k == 2 else "isl_boardwalk_straight", x + 32 * k, -36.0)
    inst("isl_boardwalk_curve_45", x + 160, -36.0)
    inst("isl_pier_straight", 40, -100, wl, 90)
    inst("isl_pier_straight", 40, -124, wl, 90)
    inst("isl_pier_t_end", 40, -148, wl, -90 + 180 - 180 + 90 + 90)
    inst("isl_lighthouse", 120, -150, wl)
    inst("isl_snack_ferry", -20, -120, wl, 90)
    inst("isl_fishing_boat", 70, -112, wl, -80)
    inst("isl_motor_launch", -70, -95, wl, 100)
    inst("isl_rowboat", 15, -80, wl, 20)
    inst("isl_buoy_marker", 160, -110, wl)
    inst("isl_buoy_mooring", -40, -80, wl)
    inst("isl_far_island_a", -700, 1300, wl, 180)
    inst("isl_far_island_b", 500, 1700, wl, 180)
    inst("isl_far_island_c", 900, 1200, wl, 180)
    inst("isl_skyline_card_a", -200, 1900, wl, 180)
    prev = os.path.join(out, "previews")
    H.render_view(cam, (-40, -330, 70), (10, 0, 40), 30, os.path.join(prev, NAME + "_scene.png"))


def main():
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except AttributeError:
        pass
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build the Crumbton island city kit.")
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
