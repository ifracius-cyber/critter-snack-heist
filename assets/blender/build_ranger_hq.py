"""Crumbton Park Ranger Station (town RangerHQ in the Hollow Gate Plaza), from the Crumbton kit.

    blender --background --factory-startup --python build_ranger_hq.py -- --out <dir>
    python build_ranger_hq.py --dry-run          (tri counts, opening check; no Blender)

Footprint = the graybox RangerHQ_Plaza (tools/studio/GrayboxV2Markers.luau): desk (131, 58) facing W,
kiosk 16 x 14 x 12 behind it, roof 18 x 16 -> Roblox x 129..145, z 49..67. Pivot = footprint centre at
ground (Roblox (137, 0, 58)), yaw 0. Blender -X = Roblox -X (west, the plaza / Hedge Row side, front);
Blender +Y = Roblox -Z (north).

Massing: a park-ranger cabin, 16 x 18 shell, walls 1 thick, eaves 12, gable roof to 17.35 (ridge runs
west-east, so the front is a gable end and no eave/awning crosses the sign). Front (west) third is a
covered enlist porch 7 x 16 inside with ONE open front: 8 w x 10 h (Roblox z 54..62). The enlist desk
(8 x 3.5 x 2) stands inside the porch; the cabin behind is not enterable. Ranger-blue accents
(Paint atlas paint_sky #6DB4E0, the $TeamCatcher blue family): standing-seam roof, shutters, desk, flag.
Sign "RANGER STATION" (SurfaceGui later) on its own MeshPart, 0.35 proud of the lintel on iron standoffs.
Flag pole on the ridge, brick chimney, gable badge (gold acorn), wall lanterns, flower boxes, a bench in
the porch, notice board and trail map.

Outputs (<out>/fbx/bld_ranger_hq/): exterior LOD0 (textures embedded), _LOD1, _Interior (+_LOD1),
_Collision.fbx + _Collision.json, _PartCentres.json; <out>/bld_ranger_hq_report.json; three previews.
"""

import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import build_building_kit as K  # noqa: E402
import hero_common as H  # noqa: E402
from build_building_kit import BRICK, PLASTER, TILE, MB, P, T  # noqa: E402

NAME = "bld_ranger_hq"
PIVOT = (137.0, 0.0, 58.0)
HX, HY = 8.0, 8.4                           # shell 16 x 16.8; + overhangs = the graybox roof 16 x 18
WT = 1.0
EAVE, RIDGE, RT = 12.0, 17.0, 0.35
SLOPE = (RIDGE - EAVE) / HY
OV_EAVE, OV_RAKE = 0.5, 0.55
BASE = 2.2                                  # brick base course top
CEIL = 11.0                                 # porch ceiling
FLOOR = 0.2                                 # porch deck / step
OPEN_U, OPEN_H = (HY - 4.0, HY + 4.0), 10.0  # front (W side) opening, u from the north corner -> y 4..-4
LANTERN_U = (HY - 6.0, HY + 6.0)
DESK = (-3.6, -1.6, -4.0, 4.0, 3.5)         # x0, x1, y0, y1, top
SIGN = dict(u=HY - 6.5, w=13.0, h=1.8, z=10.15, depth=0.5, standoff=0.35)
FLAG_X = -7.0
SIDES = K.side_frames(HX, HY)
WINDOWS = {"N": [2.0, 10.0], "S": [2.0, 10.0], "E": [HY - 2.0]}       # 4 w x 4.5 h, z 4..8.5
WIN_W, WIN_Z = 4.0, (4.0, 8.5)
PORCH_WINDOWS = {"N": 10.0, "S": 2.0}
BUDGET_LOD0 = 6000
MESHPART_MAX = 8
COLLISION_MAX = 8

SKY, CREAM_P = P("paint_sky"), P("paint_cream")
WOOD, IRON, GOLD, GLASS = K.WOOD, K.IRON, K.GOLD, K.GLASS_WIN


def zroof_top(y):
    return RIDGE + RT - SLOPE * abs(y)


def zgable(y):
    return EAVE + (RIDGE - EAVE) * (1.0 - abs(y) / HY)


# =============================================================== pieces (facade local: plane y 0, outward -y)
def band_segments(length, holes, z):
    xs, cur = [], 0.0
    for ua, ub, za, zb in sorted(holes):
        if za <= z <= zb:
            if ua > cur:
                xs.append((cur, ua))
            cur = ub
    if length > cur:
        xs.append((cur, length))
    return xs


def facade(b, length, holes, lod):
    K.wall_holes(b, 0, length, 0, BASE, holes, BRICK)
    K.wall_holes(b, 0, length, BASE, EAVE, holes, PLASTER)
    for ua, ub in band_segments(length, holes, BASE + 0.15):
        b.box(ua, -0.18, BASE, ub, 0, BASE + 0.3, WOOD, "-y+z-z-x+x")
    if lod == 0:
        for ua, ub in band_segments(length, holes, EAVE - 0.4):
            b.box(ua, -0.12, EAVE - 0.55, ub, 0, EAVE - 0.25, WOOD, "-y-z-x+x")


def window(b, ua, lod, flowers=False):
    ub = ua + WIN_W
    za, zb = WIN_Z
    K.reveal(b, ua, ub, za, zb, 0.0, WT, PLASTER)
    b.rect_y(0.5, ua, ub, za, zb, -1, GLASS, "fit")
    K.frame_ring(b, ua, ub, za, zb, 0.3, 0.2, 0.25, WOOD)
    if lod == 0:
        b.box((ua + ub) / 2 - 0.08, 0.38, za, (ua + ub) / 2 + 0.08, 0.5, zb, WOOD, "-y-x+x")
        b.box(ua, 0.38, (za + zb) / 2 - 0.08, ub, 0.5, (za + zb) / 2 + 0.08, WOOD, "-y+z-z")
    b.box(ua - 0.4, -0.2, zb, ub + 0.4, 0.0, zb + 0.45, WOOD, "-y+z-z-x+x")            # head casing
    b.box(ua - 0.35, -0.4, za - 0.3, ub + 0.35, 0.0, za, WOOD, "-y+z-z-x+x")           # sill
    for x0 in (ua - 1.35, ub + 0.35):                                                  # ranger-blue shutters
        b.box(x0, -0.16, za, x0 + 1.0, 0.0, zb, SKY, "-y-x+x+z-z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
        if lod == 0:
            for zc in (za + 0.9, zb - 0.9):
                b.box(x0 + 0.1, -0.22, zc - 0.08, x0 + 0.9, -0.16, zc + 0.08, CREAM_P, "-y+z-z")
    if flowers:
        b.box(ua - 0.1, -0.62, za - 1.15, ub + 0.1, -0.1, za - 0.4, WOOD, "-y-x+x-z")
        b.rect_z(za - 0.5, ua, ub, -0.57, -0.15, 1, K.RUBBER)
        if lod == 0:
            cols = [T("awning_coral"), GOLD, K.FRAME_MINT, T("awning_coral"), T("marble"), K.FRAME_MINT]
            for i in range(6):
                x = ua + 0.4 + i * (WIN_W - 0.8) / 5.0
                H.octa(b, x, -0.36, za - 0.25, 0.32, 0.22, 0.28, cols[i % len(cols)])


def lantern(b, u, z0=7.0):
    b.box(u - 0.1, -0.8, z0 + 1.55, u + 0.1, 0.0, z0 + 1.75, IRON, "-y-x+x+z-z")
    b.box(u - 0.4, -1.0, z0, u + 0.4, -0.3, z0 + 1.3, T("sign_board"), "-x+x-y+y")
    b.box(u - 0.5, -1.1, z0 + 1.3, u + 0.5, -0.2, z0 + 1.55, IRON, "-x+x-y+y+z-z")
    b.box(u - 0.45, -1.05, z0 - 0.15, u + 0.45, -0.25, z0, IRON, "-x+x-y+y-z+z")
    b.box(u - 0.12, -0.77, z0 + 1.55, u + 0.12, -0.53, z0 + 1.85, GOLD, "-x+x-y+y+z")


def sign_board(b, w, h, depth, standoff, lod=0):
    """Blank sign (own 'Sign' MeshPart, SurfaceGui on its Front face) on iron standoffs.
    Local: facade plane y 0, board back at y -standoff, face at y -(standoff + depth), z 0 = bottom."""
    yb, yf = -standoff, -(standoff + depth)
    face, edge = T("sign_board", "Sign"), T("cast_stone", "Sign")
    b.rect_y(yf, 0, w, 0, h, -1, face, "fit")
    b.box(0, yf, 0, w, yb, h, edge, "+y+z-z-x+x")
    for z0, z1 in ((h - 0.14, h), (0.0, 0.14)):
        b.rect_y(yf - 0.01, 0, w, z0, z1, -1, T("gold", "Sign"))
    for x0, x1 in ((-0.45, 0.0), (w, w + 0.45)):
        b.box(x0, yf - 0.05, -0.15, x1, yb, h + 0.15, T("frame_mint", "Sign"), "-y+y-x+x+z-z")
    for x in ((0.8, w / 2.0 - 0.15, w - 1.1) if lod == 0 else (0.8, w - 1.1)):
        b.box(x, yb, h * 0.3, x + 0.3, 0.0, h * 0.7, IRON, "-x+x+z-z")
    return []


# =============================================================== exterior
def build_exterior(lod):
    mb = MB()
    holes = {s: [] for s in SIDES}
    holes["W"].append((OPEN_U[0], OPEN_U[1], 0.0, OPEN_H))
    for side, us in WINDOWS.items():
        for u in us:
            holes[side].append((u, u + WIN_W, WIN_Z[0], WIN_Z[1]))
    for side, (start, a, inn, length) in SIDES.items():
        sub = MB()
        facade(sub, length, holes[side], lod)
        for u in WINDOWS.get(side, []):
            window(sub, u, lod, flowers=lod == 0 and u not in (PORCH_WINDOWS.get(side, -1),))
        if side == "W":
            ua, ub = OPEN_U
            K.reveal(sub, ua, ub, 0.0, OPEN_H, 0.0, WT, PLASTER, sill=False)
            for x0 in (ua - 0.65, ub):
                sub.box(x0, -0.3, 0.0, x0 + 0.65, 0.0, OPEN_H, WOOD, "-y-x+x+z")
            sub.box(ua, -0.6, 0.0, ub, WT, FLOOR, K.TERRAZZO, "-y+z")
            for u in LANTERN_U:
                lantern(sub, u)
        mb.add(sub, (start[0], start[1], 0.0), a, inn)
    H.place(mb, SIDES, sign_board, "W", SIGN["u"], SIGN["z"], w=SIGN["w"], h=SIGN["h"], depth=SIGN["depth"],
            standoff=SIGN["standoff"], lod=lod)
    for cx in (-HX, HX):                                               # corner boards
        for cy in (-HY, HY):
            mb.box(cx - 0.25, cy - 0.25, 0.0, cx + 0.25, cy + 0.25, EAVE, WOOD, "-x+x-y+y")
    build_gables(mb, lod)
    build_roof(mb, lod)
    build_desk(mb, lod)
    build_flag(mb, lod)
    # brick chimney through the north roof slope
    mb.box(3.6, 4.2, 13.5, 5.4, 5.8, 19.0, BRICK, "-x+x-y+y")
    mb.box(3.4, 4.0, 19.0, 5.6, 6.0, 19.4, PLASTER)
    mb.rect_z(19.41, 3.9, 5.1, 4.5, 5.5, 1, K.RUBBER)
    return mb


def build_gables(mb, lod):
    n = 6 if lod == 0 else 2
    for x, s in ((-HX, -1), (HX, 1)):
        for i in range(n):
            ya, yb = -HY + 2 * HY * i / n, -HY + 2 * HY * (i + 1) / n
            pts = [(x, ya, EAVE), (x, yb, EAVE), (x, yb, zgable(yb))]
            if ya < 0.0 < yb:
                pts.append((x, 0.0, RIDGE))
            pts.append((x, ya, zgable(ya)))
            st = [((p[1] - ya) / (yb - ya), (p[2] - EAVE) / (RIDGE - EAVE)) for p in pts]
            mb.face(pts, WOOD, ("st", st), (s, 0, 0))
        if lod == 0:                                                   # battens
            for i in range(1, n):
                y = -HY + 2 * HY * i / n
                mb.box(x + s * 0.0, y - 0.1, EAVE, x + s * 0.12, y + 0.1, zgable(y), WOOD, ("+x" if s > 0 else "-x") + "-y+y")
    # front gable badge: ranger-blue disc, gold ring, gold acorn
    cz, r = 14.55, 1.45
    seg = 16 if lod == 0 else 8
    ring = [(-HX - 0.1, r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    mb.face(ring, SKY, None, (-1, 0, 0))
    ro = r + 0.35
    for i in range(seg):
        j = (i + 1) % seg
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * j / seg
        mb.face([(-HX - 0.11, r * math.cos(a0), cz + r * math.sin(a0)), (-HX - 0.11, r * math.cos(a1), cz + r * math.sin(a1)),
                 (-HX - 0.11, ro * math.cos(a1), cz + ro * math.sin(a1)), (-HX - 0.11, ro * math.cos(a0), cz + ro * math.sin(a0))],
                GOLD, None, (-1, 0, 0))
    sg, rg = (8, 5) if lod == 0 else (6, 3)
    H.sphere(mb, -HX - 0.3, 0.0, cz - 0.25, 0.22, 0.62, 0.72, sg, rg, T("tank_wood"), st=False)       # acorn nut
    H.sphere(mb, -HX - 0.3, 0.0, cz + 0.3, 0.26, 0.78, 0.5, sg, rg, GOLD, st=False, z_min=cz + 0.3)   # cap
    mb.box(-HX - 0.4, -0.08, cz + 0.75, -HX - 0.2, 0.08, cz + 1.15, GOLD, "-x-y+y+z")


def build_roof(mb, lod):
    ye = HY + OV_EAVE
    xr = HX + OV_RAKE
    zte, zbe = zroof_top(ye), zroof_top(ye) - RT
    for s in (1, -1):
        mb.face([(-xr, 0, RIDGE + RT), (xr, 0, RIDGE + RT), (xr, s * ye, zte), (-xr, s * ye, zte)], SKY, None, (0, s * SLOPE, 1))
        mb.face([(-xr, 0, RIDGE), (xr, 0, RIDGE), (xr, s * ye, zbe), (-xr, s * ye, zbe)], PLASTER, None, (0, 0, -1))
        mb.face([(-xr, s * ye, zbe), (xr, s * ye, zbe), (xr, s * ye, zte), (-xr, s * ye, zte)], WOOD, None, (0, s, 0))
        for x, sx in ((-xr, -1), (xr, 1)):                              # slab end caps
            mb.face([(x, 0, RIDGE), (x, s * ye, zbe), (x, s * ye, zte), (x, 0, RIDGE + RT)], WOOD, None, (sx, 0, 0))
        mb.box(-xr, s * (ye - 0.3), zbe - 0.45, xr, s * (ye + 0.05), zte + 0.05, WOOD, "-y+y-z-x+x")   # fascia
        for x0, x1 in ((-xr - 0.2, -xr + 0.05), (xr - 0.05, xr + 0.2)):                                 # rake boards
            H.slanted_bar(mb, x0, x1, s * ye, zbe - 0.2, 0.0, RIDGE + RT + 0.1, 0.45, WOOD)
        if lod == 0:                                                    # standing seams
            for k in range(8):
                xk = -xr + 1.1 + 2.2 * k
                H.slanted_bar(mb, xk - 0.07, xk + 0.07, 0.0, RIDGE + RT + 0.07, s * ye, zte + 0.07, 0.14, SKY)
    mb.box(-xr - 0.1, -0.4, RIDGE + RT - 0.05, xr + 0.1, 0.4, RIDGE + RT + 0.3, IRON, "-y+y+z-x+x")


def build_desk(mb, lod):
    x0, x1, y0, y1, top = DESK
    mb.box(x0 + 0.15, y0 + 0.15, FLOOR, x1 - 0.1, y1 - 0.15, FLOOR + 0.4, K.RUBBER, "-x+x-y+y")
    mb.box(x0 + 0.1, y0 + 0.1, FLOOR + 0.4, x1, y1 - 0.1, top - 0.3, SKY, "-x-y+y", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    mb.rect_x(x1, y0 + 0.1, y1 - 0.1, FLOOR + 0.4, top - 0.3, 1, K.PANEL)
    mb.box(x0 - 0.15, y0 - 0.1, top - 0.3, x1 + 0.15, y1 + 0.1, top, WOOD)
    if lod == 0:
        for zc in (FLOOR + 0.8, top - 0.75):
            mb.box(x0 + 0.04, y0 + 0.3, zc - 0.09, x0 + 0.1, y1 - 0.3, zc + 0.09, CREAM_P, "-x+z-z")
        H.octa(mb, x0 + 0.02, 0.0, (FLOOR + top) / 2 + 0.1, 0.12, 0.55, 0.55, GOLD)           # ranger star
        H.octa(mb, x0 + 0.6, 2.6, top + 0.22, 0.28, 0.28, 0.24, GOLD)                         # desk bell
        mb.box(x0 + 0.4, -1.8, top, x0 + 1.4, -0.6, top + 0.06, T("sign_board"), "+z-x+x-y+y")  # sign-up sheet
        mb.box(x0 + 0.5, -2.6, top, x0 + 0.62, -2.0, top + 0.08, GOLD, "+z-x+x")              # pencil


def build_flag(mb, lod):
    z0 = RIDGE + RT + 0.3
    H.cyl_z(mb, FLAG_X, 0.0, z0 - 0.2, 25.6, 0.14, 6, IRON, top=IRON, st=False)
    mb.box(FLAG_X - 0.35, -0.35, z0 - 0.35, FLAG_X + 0.35, 0.35, z0 + 0.2, IRON, "-x+x-y+y+z")
    H.sphere(mb, FLAG_X, 0.0, 25.85, 0.3, 0.3, 0.3, 8 if lod == 0 else 5, 5 if lod == 0 else 3, GOLD, st=False)
    ys, dx = ([0.15, 1.2, 2.25, 3.3], [0.0, 0.22, -0.12, 0.18]) if lod == 0 else ([0.15, 3.3], [0.0, 0.0])
    fz0, fz1 = 23.2, 25.2
    for i in range(len(ys) - 1):
        a, c = (FLAG_X + dx[i], ys[i]), (FLAG_X + dx[i + 1], ys[i + 1])
        for sx, off in ((-1, -0.0), (1, 0.0)):
            mb.face([(a[0], a[1], fz0), (c[0], c[1], fz0), (c[0], c[1], fz1), (a[0], a[1], fz1)], SKY, None, (sx, 0, 0))
            mb.face([(a[0] + sx * 0.02, a[1], 23.95), (c[0] + sx * 0.02, c[1], 23.95), (c[0] + sx * 0.02, c[1], 24.45),
                     (a[0] + sx * 0.02, a[1], 24.45)], CREAM_P, None, (sx, 0, 0))


# =============================================================== interior (porch, own model)
def wall_in(mb, origin, a, inn, length, holes, lod):
    sub = MB()
    K.wall_holes(sub, 0, length, FLOOR, CEIL, holes, PLASTER)
    if lod == 0:                                                       # wood wainscot panels + rail
        xs = [0.0] + sorted(c for h in holes if h[2] < 3.0 for c in (h[0], h[1])) + [length]
        for xa, xb in zip(xs[0::2], xs[1::2]):
            n = max(1, int(round((xb - xa) / 3.0)))
            for i in range(n):
                pa, pb = xa + (xb - xa) * i / n, xa + (xb - xa) * (i + 1) / n
                sub.box(pa + 0.15, -0.06, FLOOR + 0.25, pb - 0.15, 0.0, 2.9, WOOD, "-y-x+x+z-z",
                        uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
            sub.box(xa, -0.15, 2.9, xb, 0.0, 3.15, WOOD, "-y+z-z-x+x")
    mb.add(sub, origin, a, inn)


def build_interior(lod):
    mb = MB()
    px0, px1 = -HX + WT, 0.0                                            # porch x -7..0
    py = HY - WT                                                        # inner side faces y +-8
    mb.rect_z(FLOOR, px0, px1, -py, py, 1, TILE)
    mb.rect_z(FLOOR, -HX - 0.6, px0, -4.0, 4.0, 1, TILE)
    mb.rect_x(-HX - 0.6, -4.0, 4.0, 0.0, FLOOR, -1, TILE)
    mb.rect_z(CEIL, px0, px1, -py, py, -1, PLASTER)
    # walls: front inner face (x -7, faces +x), sides (y +-8), back (x 0, faces -x)
    wall_in(mb, (px0, -py, 0.0), (0.0, 1.0), (-1.0, 0.0), 2 * py, [(py - 4.0, py + 4.0, 0.0, OPEN_H)], lod)
    wall_in(mb, (px0, py, 0.0), (1.0, 0.0), (0.0, 1.0), -px0, [(1.0, 5.0, WIN_Z[0], WIN_Z[1])], lod)
    wall_in(mb, (px1, -py, 0.0), (-1.0, 0.0), (0.0, -1.0), -px0, [(2.0, 6.0, WIN_Z[0], WIN_Z[1])], lod)
    wall_in(mb, (px1, py, 0.0), (0.0, -1.0), (1.0, 0.0), 2 * py, [], lod)
    for y, s in ((py + 0.48, -1), (-py - 0.48, 1)):                    # inside of the porch window glass
        mb.rect_y(y, -6.0, -2.0, WIN_Z[0], WIN_Z[1], s, GLASS, "fit")
        if lod == 0:
            mb.box(-6.3, y + s * 0.5, WIN_Z[0] - 0.3, -1.7, y + s * 0.5 + s * 0.35, WIN_Z[0], WOOD, "-x+x+z-z" + ("+y" if s > 0 else "-y"))
    # staff door on the back wall (cabin not enterable)
    mb.box(-0.22, -1.8, FLOOR, 0.0, 1.8, 8.6, WOOD, "-x-y+y+z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    mb.box(-0.3, -2.1, 8.6, 0.0, 2.1, 9.0, WOOD, "-x-y+y+z-z")
    if lod == 0:
        for z0, z1 in ((1.0, 4.2), (4.8, 8.0)):
            mb.box(-0.28, -1.3, z0, -0.22, 1.3, z1, K.PANEL, "-x+z-z-y+y")
        mb.box(-0.5, -1.5, 4.2, -0.22, -1.2, 4.5, GOLD, "-x-y+y+z-z")
    # notice board (back wall) and trail map (front wall inner face)
    mb.box(-0.15, 4.2, 4.0, 0.0, 7.0, 7.4, WOOD, "-x-y+y+z-z")
    mb.rect_x(-0.16, 4.4, 6.8, 4.2, 7.2, -1, T("tank_wood"), "fit")
    if lod == 0:
        for i, (y, z) in enumerate(((4.9, 6.3), (6.1, 6.5), (5.5, 4.9), (6.3, 5.3))):
            mb.rect_x(-0.18, y - 0.4, y + 0.4, z - 0.5, z + 0.5, -1, T("sign_board"), "fit")
            mb.box(-0.24, y - 0.06, z + 0.35, -0.18, y + 0.06, z + 0.45, GOLD if i % 2 else T("awning_coral"), "-x")
    mb.box(px0, 4.3, 4.0, px0 + 0.15, 7.0, 7.2, WOOD, "+x-y+y+z-z")
    mb.rect_x(px0 + 0.16, 4.5, 6.8, 4.2, 7.0, 1, T("sign_board"), "fit")
    if lod == 0:
        mb.rect_x(px0 + 0.17, 4.9, 6.4, 4.6, 6.6, 1, T("terrazzo"), "fit")
    # bench along the south wall, sitter faces north (+y)
    bench = H.rotate_mb(H.p_bench(lod, length=4.0), 180.0)
    mb.add(bench, (-4.6, -py + 1.15, FLOOR))
    # pendant lamp (bottom at 10.2, clear of the 10-high walk zone)
    mb.box(-4.7, -0.05, 10.6, -4.6, 0.05, CEIL, IRON, "-x+x-y+y")
    H.cyl_z(mb, -4.65, 0.0, 10.2, 10.6, 1.0, 8 if lod == 0 else 6, GOLD, r1=0.25, st=False)
    mb.face([(-4.65 + 0.85 * math.cos(2 * math.pi * i / 8), 0.85 * math.sin(2 * math.pi * i / 8), 10.25) for i in range(8)],
            T("sign_board"), None, (0, 0, -1))
    return mb


# =============================================================== collision + checks
def collision_boxes():
    ye, xr = HY + OV_EAVE, HX + OV_RAKE
    x0, x1, y0, y1, top = DESK
    return [
        ("Cabin", 0.0, -HY, 0.0, HX, HY, EAVE),
        ("FrontN", -HX, 4.0, 0.0, -HX + WT, HY, EAVE),
        ("FrontS", -HX, -HY, 0.0, -HX + WT, -4.0, EAVE),
        ("Lintel", -HX, -4.0, OPEN_H, -HX + WT, 4.0, EAVE),
        ("SideN", -HX + WT, HY - WT, 0.0, 0.0, HY, EAVE),
        ("SideS", -HX + WT, -HY, 0.0, 0.0, -HY + WT, EAVE),
        ("Roof", -xr, -ye, EAVE, xr, ye, RIDGE + RT),
        ("Desk", x0, y0, 0.0, x1, y1, top),
    ]


CLEAR = [("front opening 8x10", (-HX - 0.5, -4.0, 0.25, -HX + WT, 4.0, OPEN_H)),
         ("porch walk-up to desk", (-HX + WT, -4.0, 0.25, DESK[0] - 0.2, 4.0, OPEN_H))]


def checks(ext0, int0):
    errs = []
    faces = ext0.faces + int0.faces
    for label, box in CLEAR:
        errs += H.clear_volume(label, box, collision_boxes(), faces)
    bx, by = H.bounds(ext0)["x"], H.bounds(ext0)["y"]
    if bx[0] < -HX - 1.2 or bx[1] > HX + 0.8 or by[0] < -9.05 or by[1] > 9.05:     # graybox roof x -8..8, y -9..9
        errs.append("bounds outside the graybox footprint x %s y %s" % (bx, by))
    sg = H.group_bounds(ext0).get("Sign")
    if sg and sg[1][0] > -HX - 0.3 + 1e-6:
        errs.append("sign back is not >= 0.3 proud of the facade (x max %.2f)" % sg[1][0])
    return errs


def to_roblox(x, y, z):
    return [round(PIVOT[0] + x, 3), round(PIVOT[1] + z, 3), round(PIVOT[2] - y, 3)]


def gameplay_notes():
    x0, x1, y0, y1, top = DESK
    return dict(
        desk_part=dict(note="move the graybox RangerHQ Desk (PrimaryPart, keep facing W) here; the Ring eject "
                            "(pivot * (0, 3, -6)) then lands just outside the open front",
                       roblox_centre=to_roblox((x0 + x1) / 2, (y0 + y1) / 2, (FLOOR + top) / 2),
                       size=[round(x1 - x0, 2), round(top - FLOOR, 2), round(y1 - y0, 2)],
                       eject_point=to_roblox((x0 + x1) / 2 - 6.0, 0.0, 3.0)),
        replaces_graybox=["Kiosk", "Roof", "Sign"],
        enlist_prompt=dict(note="ProximityPrompt on the Desk, players stand in the porch",
                           roblox_position=to_roblox(x0 - 1.5, 0.0, 2.5)),
        lanterns=[dict(roblox_position=to_roblox(-HX - 0.8, y, 7.65), light="PointLight Range 10, Brightness 1, Shadows false")
                  for y in (HY - LANTERN_U[0], HY - LANTERN_U[1])],
        sign=dict(meshpart=NAME + "_Sign", text="RANGER STATION", face="Front (Roblox -X, west)",
                  text_color="#1E4F8C on cream", font="FredokaOne / Bold"),
    )


# =============================================================== main
def run_dry():
    ext0, ext1 = build_exterior(0), build_exterior(1)
    int0, int1 = build_interior(0), build_interior(1)
    col = sum(b.tris() for _, b in H.collision_mbs(collision_boxes()))
    print("Crumbton Park Ranger Station (dry run)")
    print("  exterior LOD0 %d %s" % (ext0.tris(), K.groups_of(ext0)))
    print("  exterior LOD1 %d %s" % (ext1.tris(), K.groups_of(ext1)))
    print("  interior LOD0 %d %s" % (int0.tris(), K.groups_of(int0)))
    print("  interior LOD1 %d" % int1.tris())
    t0, t1 = ext0.tris() + int0.tris(), ext1.tris() + int1.tris()
    mp = len(K.groups_of(ext0)) + len(K.groups_of(int0))
    print("  total LOD0 %d LOD1 %d (%.0f%%)  MeshParts %d  collision %d boxes / %d tris"
          % (t0, t1, 100.0 * t1 / t0, mp, len(collision_boxes()), col))
    print("  bounds", H.bounds(ext0))
    errs = checks(ext0, int0)
    if t0 > BUDGET_LOD0:
        errs.append("LOD0 %d > %d" % (t0, BUDGET_LOD0))
    if mp > MESHPART_MAX:
        errs.append("MeshParts %d > %d" % (mp, MESHPART_MAX))
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    tex_dir = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    folder = os.path.join(out, "fbx", NAME)
    pbr_bake.clear_scene()
    K.generate_textures(tex_dir, reuse=not args.regen_textures)

    ext0, ext1 = build_exterior(0), build_exterior(1)
    int0, int1 = build_interior(0), build_interior(1)
    c_ext, c_int, c_col = H.make_collection(NAME), H.make_collection(NAME + "_Interior"), H.make_collection(NAME + "_Collision")
    e0 = K.build_objects(ext0, NAME, c_ext, tex_dir)
    e1 = K.build_objects(ext1, NAME, c_ext, tex_dir, suffix="_LOD1")
    i0 = K.build_objects(int0, NAME + "_Int", c_int, tex_dir)
    i1 = K.build_objects(int1, NAME + "_Int", c_int, tex_dir, suffix="_LOD1")
    H.hide(list(e1.values()) + list(i1.values()))
    cols = H.build_collision(collision_boxes(), NAME, c_col, tex_dir)

    errs = []
    for o in list(e0.values()) + list(e1.values()) + list(i0.values()) + list(i1.values()):
        errs += ["%s: %s" % (o.name, e) for e in K.check_obj(o)]
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    te0, te1, ti0, ti1 = t(e0), t(e1), t(i0), t(i1)
    tcol = sum(K.tri_count(o) for o in cols)
    if te0 + ti0 > BUDGET_LOD0:
        errs.append("LOD0 %d > %d" % (te0 + ti0, BUDGET_LOD0))
    if len(e0) + len(i0) > MESHPART_MAX:
        errs.append("MeshParts %d > %d" % (len(e0) + len(i0), MESHPART_MAX))
    if len(cols) > COLLISION_MAX:
        errs.append("collision %d boxes > %d" % (len(cols), COLLISION_MAX))
    errs += checks(ext0, int0)

    os.makedirs(folder, exist_ok=True)
    paths = dict(exterior=os.path.join(folder, NAME + ".fbx"), lod1=os.path.join(folder, NAME + "_LOD1.fbx"),
                 interior=os.path.join(folder, NAME + "_Interior.fbx"),
                 interior_lod1=os.path.join(folder, NAME + "_Interior_LOD1.fbx"),
                 collision=os.path.join(folder, NAME + "_Collision.fbx"))
    K.export_objects(list(e0.values()), paths["exterior"], embed=True)
    K.export_objects(list(e1.values()), paths["lod1"], embed=False)
    K.export_objects(list(i0.values()), paths["interior"], embed=False)
    K.export_objects(list(i1.values()), paths["interior_lod1"], embed=False)
    K.export_objects(cols, paths["collision"], embed=False)
    note = "offsets are studs from the model pivot (footprint centre at ground, Roblox (137, 0, 58)); Roblox axes"
    H.collision_json(os.path.join(folder, NAME + "_Collision.json"), collision_boxes(), note)
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"),
                        H.part_entries(ext0, NAME) + H.part_entries(int0, NAME + "_Int"), note,
                        model_pivot_roblox=list(PIVOT), yaw_deg=0,
                        lod1=H.part_entries(ext1, NAME, "_LOD1") + H.part_entries(int1, NAME + "_Int", "_LOD1"))
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    if sizes["exterior"] and sizes["exterior"] > 19.0:
        errs.append("exterior FBX %.1f MB > 19 MB" % sizes["exterior"])

    mats = sorted(set(K.GROUP_MAT.get(g, g) for g in list(e0) + list(i0)))
    texs = sorted(set(f for m in mats for f in K.TEXSETS[m].values()))
    mem = K.tex_memory_mb(len(texs))
    report = dict(
        name=NAME,
        exterior=dict(meshparts=len(e0), parts={o.name: K.tri_count(o) for o in e0.values()}, tris_lod0=te0, tris_lod1=te1),
        interior=dict(meshparts=len(i0), parts={o.name: K.tri_count(o) for o in i0.values()}, tris_lod0=ti0, tris_lod1=ti1),
        total=dict(meshparts=len(e0) + len(i0), tris_lod0=te0 + ti0, tris_lod1=te1 + ti1,
                   lod1_ratio=round((te1 + ti1) / float(te0 + ti0), 2)),
        collision=dict(boxes=len(cols), tris=tcol),
        bounds=H.bounds(ext0),
        opening=dict(side="W (Roblox -X)", roblox_z=[54, 62], w=8, h=10, porch_inside=[7, 16]),
        placement=dict(pivot="footprint centre at ground", roblox_position=list(PIVOT), yaw_deg=0,
                       front="Roblox -X (west, plaza)", streaming="Atomic", interior="separate Atomic model"),
        gameplay=gameplay_notes(),
        textures=texs, new_shared_textures=[], texture_size=K.TEX_SIZE,
        texture_memory_mb=dict(rgba8_with_mips=round(mem[0], 1), compressed_est=round(mem[1], 1)),
        fbx_mb=sizes, errors=errs,
    )
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))

    print("")
    print("Crumbton Park Ranger Station")
    for d in (e0, i0):
        for o in d.values():
            print("  %-40s %6d" % (o.name, K.tri_count(o)))
    print("  TOTAL LOD0 %d (budget %d)  LOD1 %d  MeshParts %d  collision %d boxes"
          % (te0 + ti0, BUDGET_LOD0, te1 + ti1, len(e0) + len(i0), len(cols)))
    print("  FBX MB", sizes)
    print("  checks:", "; ".join(errs) or "all ok")

    if not args.no_previews:
        cam, text, stage = H.setup_preview(tex_dir, (-30, 22, -24, 24))
        sx = -HX - SIGN["standoff"] - SIGN["depth"] - 0.07
        text("RANGER STATION", (sx, 0.0, SIGN["z"] + SIGN["h"] / 2), (math.radians(90), 0, -math.pi / 2), 1.05,
             color=(0.06, 0.2, 0.42, 1))
        prev = os.path.join(out, "previews")
        os.makedirs(prev, exist_ok=True)
        H.render_view(cam, (-46, 34, 25), (0, 0, 11), 32, os.path.join(prev, "building_ranger_hq.png"))
        H.render_view(cam, (-30, -9, 4.5), (-6, 0, 9), 26, os.path.join(prev, "building_ranger_hq_street.png"))
        H.render_view(cam, (-6.7, 7.4, 6.0), (-1.5, -3.0, 2.8), 14, os.path.join(prev, "building_ranger_hq_interior.png"))
        print("  previews written to", prev)
    return bool(errs)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build the Crumbton Park Ranger Station.")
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
