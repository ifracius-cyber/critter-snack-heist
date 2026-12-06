"""Food Truck Alley (zone_trucks, Tier 3): 4 original food trucks + alley kit (SPEC 8.4).

    blender --background --factory-startup --python build_food_truck_alley.py -- --out <dir>
    python build_food_truck_alley.py --dry-run      (tri counts, gateway check; no Blender)

Lot = v0.3 graybox zone_trucks: 160 x 160 studs centred on Roblox (600, -104), brick walls 12 tall
and 2 thick, four gateways 8 w x 10 h: W (centre), E (centre), N (Roblox x -30), S (Roblox x +30,
the Gate St side, arch sign). Trucks are 24 x 11 x 10 in a pinwheel round the condiment kiosk,
serving hatches toward the lot centre. Blender -Y = Roblox +Z. Lot pivot = lot centre at the FloorPad
top: Roblox (600, 0.5, -104).

Instancing (PERF_BUDGET 3): the truck chassis (wheels, cab, bumpers) is ONE mesh used by all four
trucks; each truck adds only its own body + sign. Crates and bins are single meshes placed several
times. Upload each once and Clone() it in Studio (layout in _Layout.json).

Outputs (<out>/fbx/bld_food_truck_alley/):
    bld_food_truck_alley.fbx (+_LOD1)          walls, gateways, mural, string lights, arch sign (textures embedded)
    ftruck_chassis.fbx (+_LOD1)                shared chassis, truck-local frame
    ftruck_{taco,pretzel,icecream,burger}.fbx (+_LOD1)   body + sign, truck-local frame
    prop_alley_crate.fbx, prop_alley_bin.fbx (+_LOD1)
    bld_food_truck_alley_Collision.fbx/.json, bld_food_truck_alley_Layout.json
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
from build_building_kit import BRICK, PLASTER, MB, WT, P, T  # noqa: E402

NAME = "bld_food_truck_alley"
L = 80.0                                   # lot half size
WALL_H = 12.0
SIDES = K.side_frames(L, L)
GATES = {"S": 106.0, "N": 106.0, "W": 76.0, "E": 76.0}    # side-local u of each 8-wide gateway
PIVOT = (600.0, 0.5, -104.0)
TRUCK_MAX = 2500
ALLEY_MAX = 4000
MURAL = ("N", 54.0, 78.0)                  # inner face of the N wall, u 54..78 (Blender x 2..26)
POSTS = [(-78.6, 78.6), (0.0, 79.0), (78.6, 78.6), (79.0, 0.0), (78.6, -78.6), (0.0, -79.0), (-78.6, -78.6), (-79.0, 0.0)]
MAST = (0.0, 0.0, 7.0, 18.5)               # on the graybox condiment kiosk roof (12 x 7 x 12)

TRUCKS = [
    dict(id="ftruck_taco", title="TACO TUMBLE", body="paint_butter", accent="paint_coral", icon="taco",
         pos=(-36.0, 40.0), yaw=0.0, graybox="Truck1"),
    dict(id="ftruck_pretzel", title="TWISTY KNOT PRETZELS", body="paint_sky", accent="paint_cream", icon="pretzel",
         pos=(40.0, 36.0), yaw=-90.0, graybox="Truck2"),
    dict(id="ftruck_icecream", title="SPRINKLE SCOOPS", body="paint_pink", accent="paint_mint", icon="icecream",
         pos=(-40.0, -36.0), yaw=90.0, graybox="Truck3"),
    dict(id="ftruck_burger", title="BUN BUGGY BURGERS", body="paint_cherry", accent="paint_cream", icon="burger",
         pos=(36.0, -40.0), yaw=180.0, graybox="Truck4"),
]
CRATES = [(-62.0, 72.0, 0.0, 0.0), (-58.0, 72.0, 0.0, 10.0), (-60.0, 72.0, 4.0, -8.0),
          (54.0, -72.0, 0.0, 0.0), (58.2, -71.6, 0.0, -12.0), (56.0, -72.0, 4.0, 6.0),
          (-72.0, -24.0, 0.0, 0.0), (-72.0, -19.4, 0.0, 7.0), (72.0, 26.0, 0.0, 0.0), (72.0, 26.0, 4.0, 12.0)]
BINS = [(-70.0, 70.0, 0.0, 0.0), (70.0, -70.0, 0.0, 30.0), (70.0, 70.0, 0.0, -20.0)]   # graybox HideSpot bins

# truck local frame: x -12..12 (cab at +x), y -5..5 (serving hatch at -y), z 0 = ground
BX0, BX1, BW, BZB, BZT, BCH = -11.6, 6.6, 4.6, 3.6, 9.8, 0.5
WIN = (-7.5, 2.5, 5.0, 8.4)
SIGN_BOX = (-10.8, 0.0, 10.8, 12.6)        # x0, x1, z0, z1 of the roof header sign (face at y -4.36)
ICON_AT = (3.4, 0.4, 10.1)
WHEELS = [(-7.0, 1.7), (8.6, 1.7)]          # (x, radius)


# =============================================================== alley kit
def build_walls(mb, lod):
    for side, (start, a, inn, length) in SIDES.items():
        g = GATES[side]
        sub = MB()
        K.wall_holes(sub, 0.0, length, 0.0, WALL_H, [(g, g + 8.0, 0.0, 10.0)], BRICK)
        K.wall_holes(sub, WT, length - WT, 0.0, WALL_H, [(g, g + 8.0, 0.0, 10.0)], BRICK, y=WT, facing=1)
        K.reveal(sub, g, g + 8.0, 0.0, 10.0, 0.0, WT, PLASTER, sill=False)
        sub.box(-0.3, -0.3, WALL_H, length + 0.3, WT + 0.3, WALL_H + 0.5, PLASTER, "-y+y+z-z")
        for xa, xb in ((0.0, g), (g + 8.0, length)):           # cast plinth both faces
            sub.box(xa, -0.25, 0.0, xb, 0.0, 1.0, PLASTER, "-y+z")
            sub.box(max(xa, WT), WT, 0.0, min(xb, length - WT), WT + 0.25, 1.0, PLASTER, "+y+z")
        for y0, y1, s in ((-0.6, 0.0, "-y"), (WT, WT + 0.6, "+y")):  # gateway surrounds
            sub.box(g - 0.8, y0, 0.0, g, y1, 10.8, PLASTER, s + "-x+x+z")
            sub.box(g + 8.0, y0, 0.0, g + 8.8, y1, 10.8, PLASTER, s + "-x+x+z")
            sub.box(g - 0.8, y0, 10.0, g + 8.8, y1, 10.8, PLASTER, s + "+z-z")
        step = 20.0 if lod == 0 else 40.0
        u = 10.0
        while u < length - 6.0:
            clear_gate = u + 2.0 < g - 1.5 or u > g + 9.5
            in_mural = side == MURAL[0] and MURAL[1] - 3.0 < u < MURAL[2] + 1.0
            if clear_gate:
                sub.box(u, -0.6, 0.0, u + 2.0, 0.0, WALL_H, BRICK, "-y-x+x")
                sub.box(u - 0.2, -0.8, WALL_H - 0.6, u + 2.2, 0.0, WALL_H + 0.7, PLASTER, "-y-x+x+z-z")
                if not in_mural:
                    sub.box(u, WT, 0.0, u + 2.0, WT + 0.6, WALL_H, BRICK, "+y-x+x")
                    sub.box(u - 0.2, WT, WALL_H - 0.6, u + 2.2, WT + 0.8, WALL_H + 0.7, PLASTER, "+y-x+x+z-z")
            u += step
        if side == MURAL[0]:
            m0, m1 = MURAL[1], MURAL[2]
            sub.box(m0 - 0.5, WT, 0.4, m1 + 0.5, WT + 0.3, 11.6, PLASTER, "+y-x+x+z-z")
            sub.rect_y(WT + 0.32, m0, m1, 0.9, 11.1, 1, P("mural"), "fit")
        mb.add(sub, (start[0], start[1], 0.0), a, inn)


def p_arch_sign(b, w=14.0, h=2.8, lod=0):
    """Gateway arch sign standing on the wall coping: blank Sign face (SurfaceGui), cast-stone back,
    plaster pylons with gold balls, coral crest. Local: face toward -y, z 0 = coping top."""
    face, edge = T("sign_board", "Sign"), T("cast_stone", "Sign")
    z0, z1, d = 1.0, 1.0 + h, 0.5
    b.rect_y(-d, 0, w, z0, z1, -1, face, "fit")
    b.box(0, -d, z0, w, 0.0, z1, edge, "+z-z")
    b.rect_y(0.0, 0, w, z0, z1, 1, edge)
    b.rect_y(-d - 0.01, 0, w, z1 - 0.14, z1, -1, T("gold", "Sign"))
    b.rect_y(-d - 0.01, 0, w, z0, z0 + 0.14, -1, T("gold", "Sign"))
    for x0, x1 in ((-1.2, 0.0), (w, w + 1.2)):
        b.box(x0, -0.7, 0.0, x1, WT + 0.2, z1 + 0.8, PLASTER, "-y+y-x+x+z")
        if lod == 0:
            H.sphere(b, (x0 + x1) / 2, WT / 2 - 0.25, z1 + 1.35, 0.55, 0.55, 0.55, 8, 5, K.GOLD, st=False)
    cx = w / 2.0
    b.box(cx - 3.0, -0.45, z1, cx + 3.0, 0.1, z1 + 0.9, P("paint_coral"), "-y+y-x+x+z")
    b.box(cx - 1.6, -0.35, z1 + 0.9, cx + 1.6, 0.0, z1 + 1.6, PLASTER, "-y+y-x+x+z")
    return []


def strand_points(p0, p1, sag, n):
    return [(p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t,
             p0[2] + (p1[2] - p0[2]) * t - 4 * sag * t * (1 - t)) for t in [i / float(n) for i in range(n + 1)]]


def bulb(b, x, y, z, r, fam):
    """6-tri bipyramid bulb (Neon in Studio)."""
    eq = [(x + r * math.cos(a), y + r * math.sin(a), z) for a in (0.0, 2.1, 4.2)]
    for top, sgn in (((x, y, z + r * 1.2), 1), ((x, y, z - r * 1.5), -1)):
        for i in range(3):
            a, c = eq[i], eq[(i + 1) % 3]
            m = ((a[0] + c[0]) / 2 - x, (a[1] + c[1]) / 2 - y, 0.6 * sgn)
            b.face([a, c, top], fam, None, m)


def build_lights(mb, lod):
    mx, my, mz0, mz1 = MAST
    H.cyl_z(mb, mx, my, mz0, mz1, 0.3, 8 if lod == 0 else 5, K.IRON, top=K.IRON, st=False)
    if lod == 0:
        H.sphere(mb, mx, my, mz1 + 0.5, 0.5, 0.5, 0.5, 8, 5, K.GOLD, st=False)
    top = (mx, my, mz1 - 0.4)
    nseg = 12 if lod == 0 else 5
    spacing = 5.5 if lod == 0 else 11.0
    bulbs = "Bulbs/paint_cream"
    for px, py in POSTS:
        mb.box(px - 0.2, py - 0.2, WALL_H + 0.5, px + 0.2, py + 0.2, 16.0, K.IRON, "-x+x-y+y+z")
        pts = strand_points(top, (px, py, 15.8), 2.2, nseg)
        for a, c in zip(pts, pts[1:]):
            dx, dy = c[0] - a[0], c[1] - a[1]
            ln = math.hypot(dx, dy)
            nx, ny = -dy / ln * 0.06, dx / ln * 0.06
            mb.face([(a[0], a[1], a[2] - 0.06), (c[0], c[1], c[2] - 0.06), (c[0], c[1], c[2] + 0.06),
                     (a[0], a[1], a[2] + 0.06)], K.IRON, None, (nx, ny, 0))
            mb.face([(a[0] - nx, a[1] - ny, a[2]), (c[0] - nx, c[1] - ny, c[2]), (c[0] + nx, c[1] + ny, c[2]),
                     (a[0] + nx, a[1] + ny, a[2])], K.IRON, None, (0, 0, -1))
        length = math.hypot(px - top[0], py - top[1])
        k = int(length // spacing)
        for i in range(1, k):
            t = i / float(k)
            x = top[0] + (px - top[0]) * t
            y = top[1] + (py - top[1]) * t
            z = top[2] + (15.8 - top[2]) * t - 4 * 2.2 * t * (1 - t)
            bulb(mb, x, y, z - 0.45, 0.24, bulbs)


def build_alley(lod):
    mb = MB()
    build_walls(mb, lod)
    H.place(mb, SIDES, p_arch_sign, "S", GATES["S"] - 3.0, WALL_H + 0.5, 0.0, lod=lod)
    build_lights(mb, lod)
    return mb


def p_crate(lod=0):
    b = MB()
    st = ("st", [(0, 0), (1, 0), (1, 1), (0, 1)])
    b.box(-2.0, -2.0, 0.0, 2.0, 2.0, 4.0, T("tank_wood"), "-x+x-y+y+z", uv=st)
    if lod == 0:
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0 = 1.55 if sx > 0 else -2.05
                y0 = 1.55 if sy > 0 else -2.05
                b.box(x0, y0, 0.0, x0 + 0.5, y0 + 0.5, 4.05, K.WOOD, "-x+x-y+y+z")
    return b


def p_bin(lod=0):
    b = MB()
    seg = 12 if lod == 0 else 8
    H.cyl_z(b, 0, 0, 0.3, 4.2, 2.0, seg, P("paint_mint"), r1=2.05)
    H.cyl_z(b, 0, 0, 0.0, 0.3, 1.95, seg, P("chrome"), st=False)
    H.cyl_z(b, 0, 0, 4.2, 4.5, 2.15, seg, P("chrome"), st=False)
    H.annulus_z(b, 0, 0, 4.5, 0.7, 2.15, seg, P("paint_mint"))
    H.cyl_z(b, 0, 0, 4.5, 4.95, 0.7, seg, P("paint_mint"), r1=0.45, top=P("paint_mint"), st=False)
    if lod == 0:
        b.box(-0.6, -0.12, 4.95, 0.6, 0.12, 5.2, P("chrome"), "-x+x-y+y+z")
        for z in (1.6, 2.9):
            H.cyl_z(b, 0, 0, z, z + 0.18, 2.06, seg, P("paint_cream"), st=False)
    return b


# =============================================================== trucks
def wheel(b, x, z, r, y_out, y_in, seg):
    s = 1 if y_out > 0 else -1
    pts = [(x + r * math.cos(2 * math.pi * i / seg), z + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    for i in range(seg):
        p, q = pts[i], pts[(i + 1) % seg]
        am = 2 * math.pi * (i + 0.5) / seg
        b.face([(p[0], y_in, p[1]), (q[0], y_in, q[1]), (q[0], y_out, q[1]), (p[0], y_out, p[1])], P("tire"),
               ("st", [(i / seg, 0), ((i + 1) / seg, 0), ((i + 1) / seg, 1), (i / seg, 1)]), (math.cos(am), 0, math.sin(am)))
    b.face([(p[0], y_out, p[1]) for p in pts], P("tire"), None, (0, s, 0))
    hub = [(x + r * 0.55 * math.cos(2 * math.pi * i / (seg // 2)), z + r * 0.55 * math.sin(2 * math.pi * i / (seg // 2)))
           for i in range(seg // 2)]
    b.face([(p[0], y_out + s * 0.04, p[1]) for p in hub], P("chrome"), None, (0, s, 0))


def disc_x(b, x, y, z, r, seg, fam, s=1):
    b.face([(x, y + r * math.cos(2 * math.pi * i / seg), z + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)],
           fam, None, (s, 0, 0))


def build_chassis(lod):
    """Shared by all four trucks: wheels + wells, frame, bumpers, taillights, cream cab."""
    b = MB()
    seg = 16 if lod == 0 else 8
    for x, r in WHEELS:
        for s in (-1, 1):
            wheel(b, x, r, r, s * 4.5, s * 3.4, seg)
            b.rect_y(s * 3.9, x - r - 0.3, x + r + 0.3, 0.9, BZB, -s, P("tire"))            # wheel well back
            b.rect_z(BZB - 0.01, x - r - 0.3, x + r + 0.3, min(s * 3.9, s * BW), max(s * 3.9, s * BW), -1, P("tire"))
            fs = 8 if lod == 0 else 4                                                      # rubber arch flare
            for i in range(fs):
                a0, a1 = math.pi * i / fs, math.pi * (i + 1) / fs
                q = [(x + rr * math.cos(aa), s * (BW + 0.03), r + rr * math.sin(aa))
                     for rr, aa in ((r + 0.3, a0), (r + 0.3, a1), (r + 0.65, a1), (r + 0.65, a0))]
                b.face(q, P("tire"), None, (0, s, 0))
                if lod == 0:
                    o0 = (x + (r + 0.65) * math.cos(a0), r + (r + 0.65) * math.sin(a0))
                    o1 = (x + (r + 0.65) * math.cos(a1), r + (r + 0.65) * math.sin(a1))
                    b.face([(o0[0], s * 4.45, o0[1]), (o1[0], s * 4.45, o1[1]), (o1[0], s * (BW + 0.03), o1[1]),
                            (o0[0], s * (BW + 0.03), o0[1])], P("tire"), None, (math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)))
    b.box(BX0, -3.9, 1.0, 11.2, 3.9, 2.0, P("tire"), "-y+y-z")
    b.box(11.2, -4.6, 1.2, 11.95, 4.6, 2.2, P("chrome"), "+x-y+y+z-z")
    b.box(-12.0, -4.6, 1.2, BX0, 4.6, 2.2, P("chrome"), "-x-y+y+z-z")
    for s in (-1, 1):
        y0, y1 = sorted((s * 3.5, s * 4.3))
        b.box(BX0 - 0.1, y0, 2.6, BX0, y1, 3.8, P("paint_cherry"), "-x-y+y+z-z")
    # cab: side profile extruded across y -4.5..4.5
    prof = [(6.6, BZB), (10.4, BZB), (10.4, 1.9), (11.2, 1.9), (11.2, 5.0), (10.2, 5.6), (9.2, 8.6), (6.6, 8.6)]
    cab, cw = P("paint_cream"), 4.5
    for s in (-1, 1):
        b.face([(x, s * cw, z) for x, z in prof], cab, None, (0, s, 0))
        b.face([(7.2, s * (cw + 0.02), 5.8), (10.13, s * (cw + 0.02), 5.8), (9.33 - 0.25, s * (cw + 0.02), 8.2),
                (7.2, s * (cw + 0.02), 8.2)], P("lens_clear"), "fit", (0, s, 0))
        if lod == 0:
            y0, y1 = sorted((s * cw, s * (cw + 0.12)))
            b.box(8.4, y0, 4.9, 9.1, y1, 5.1, P("chrome"), "+z-z-x+x" + ("+y" if s > 0 else "-y"))
            y0, y1 = sorted((s * cw, s * (cw + 0.45)))
            b.box(10.1, y0, 6.2, 10.3, y1, 6.4, P("chrome"), "-y+y+z-z")
            y0, y1 = sorted((s * (cw + 0.35), s * (cw + 0.5)))
            b.box(9.9, y0, 5.9, 10.5, y1, 7.3, P("tire"), "-y+y-x+x+z-z")
    for (xa, za), (xb, zb) in zip(prof[3:7], prof[4:8]):
        fam = P("lens_clear") if (xa, za) == (10.2, 5.6) else cab
        nx, nz = (zb - za), -(xb - xa)
        b.face([(xa, -cw, za), (xa, cw, za), (xb, cw, zb), (xb, -cw, zb)], fam, "fit" if fam != cab else None, (nx, 0, nz))
    b.face([(10.4, -cw, BZB), (10.4, cw, BZB), (10.4, cw, 1.9), (10.4, -cw, 1.9)], cab, None, (-1, 0, 0))
    b.rect_z(BZB, 6.6, 10.4, -cw, cw, -1, P("tire"))
    # front: grille, headlights, bumper lamps
    b.rect_x(11.21, -2.0, 2.0, 2.4, 4.7, 1, P("tire"))
    if lod == 0:
        for z in (2.7, 3.35, 4.0):
            b.box(11.21, -2.0, z, 11.36, 2.0, z + 0.3, P("chrome"), "+x+z-z")
        b.box(11.21, -2.2, 2.25, 11.3, 2.2, 2.4, P("chrome"), "+x+z")
    for s in (-1, 1):
        disc_x(b, 11.22, s * 3.3, 3.6, 0.75, 10 if lod == 0 else 6, P("chrome"))
        disc_x(b, 11.24, s * 3.3, 3.6, 0.55, 10 if lod == 0 else 6, P("lens_clear"))
    return b


def build_body(spec, lod):
    b = MB()
    col, acc, cream = P(spec["body"]), P(spec["accent"]), P("paint_cream")
    x0, x1, w, zb, zt, c = BX0, BX1, BW, BZB, BZT, BCH
    zs = zt - c
    xa, xb, za, zw = WIN
    b.rect_y(w, x0, x1, zb, zs, 1, col)
    K.wall_holes(b, x0, x1, zb, zs, [WIN], col, y=-w, facing=-1)
    for s in (-1, 1):
        b.face([(x0, s * w, zs), (x1, s * w, zs), (x1, s * (w - c), zt), (x0, s * (w - c), zt)], col, None, (0, s, 1))
        for ra, rb in ((x0, -9.0), (-5.0, x1)):
            b.rect_y(s * w, ra, rb, 2.0, zb, s, col)
        b.rect_y(s * (w + 0.02), x0, x1, 4.0, 4.6, s, acc)                       # side stripe
    b.rect_z(zt, x0, x1, -w + c, w - c, 1, col)
    prof = [(-w, 2.0), (w, 2.0), (w, zs), (w - c, zt), (-w + c, zt), (-w, zs)]
    b.face([(x0, y, z) for y, z in prof], col, None, (-1, 0, 0))
    b.face([(x1, y, max(z, zb)) for y, z in prof], col, None, (1, 0, 0))
    b.rect_x(x0 - 0.02, -w, w, 4.0, 4.6, -1, acc)
    # serving hatch: cream recess, diamond-plate sill + outside ledge, chrome frame, menu board
    K.reveal(b, xa, xb, za, zw, -w, -1.6, cream, sill=False)
    b.rect_z(za, xa, xb, -w, -1.6, 1, P("diamond_plate"))
    b.rect_y(-1.6, xa, xb, za, zw, -1, cream)
    b.box(xa - 0.3, -w - 0.7, za - 0.25, xb + 0.3, -w, za, P("diamond_plate"), "-y+z-z-x+x")
    K.frame_ring(b, xa, xb, za, zw, -w - 0.08, 0.08, 0.2, P("chrome"), bottom=False)
    b.rect_y(-w - 0.04, 3.2, 6.0, 5.0, 8.4, -1, P("menu_board"), "fit")
    # hinged hatch flap propped open (body colour on top, cream underneath, accent edge)
    fy0, fz0, fy1, fz1 = -w - 0.03, 8.7, -w - 2.7, 9.45
    b.face([(xa - 0.3, fy0, fz0), (xb + 0.3, fy0, fz0), (xb + 0.3, fy1, fz1), (xa - 0.3, fy1, fz1)], col, None, (0, 0.3, 1))
    b.face([(xa - 0.3, fy0, fz0 - 0.08), (xb + 0.3, fy0, fz0 - 0.08), (xb + 0.3, fy1, fz1 - 0.08), (xa - 0.3, fy1, fz1 - 0.08)],
           cream, None, (0, -0.3, -1))
    b.face([(xa - 0.3, fy1, fz1 - 0.08), (xb + 0.3, fy1, fz1 - 0.08), (xb + 0.3, fy1, fz1), (xa - 0.3, fy1, fz1)], acc, None, (0, -1, 0))
    if lod == 0:
        for x in (xa + 0.2, xb - 0.6):
            H.slanted_bar(b, x, x + 0.25, -w - 0.05, 6.9, fy1 + 0.25, fz1 - 0.1, 0.18, P("chrome"))
        b.box(xa + 0.5, -2.3, 7.0, xb - 0.5, -1.6, 7.15, P("chrome"), "-y+z-z")
        for i in range(5):
            x = xa + 1.2 + i * 1.8
            b.box(x, -2.1, 7.15, x + 0.7, -1.7, 7.95, P("lens_clear"), "-y+z-x+x")
        b.box(-4.5, 1.0, zt, -2.5, 3.0, zt + 0.8, P("chrome"), "-x+x-y+y+z")
    # rear: windows, door split, handle
    for s in (-1, 1):
        y0, y1 = sorted((s * 0.6, s * 3.2))
        b.rect_x(x0 - 0.03, y0, y1, 6.6, 8.6, -1, P("lens_clear"), "fit")
    if lod == 0:
        b.box(x0 - 0.08, -0.08, 2.2, x0, 0.08, 9.0, P("chrome"), "-x-y+y+z")
        b.box(x0 - 0.15, 0.25, 5.2, x0, 0.95, 5.4, P("chrome"), "-x-y+y+z-z")
    # roof header sign (own "Sign" MeshPart) on chrome posts
    sx0, sx1, sz0, sz1 = SIGN_BOX
    b.rect_y(-4.36, sx0, sx1, sz0, sz1, -1, T("sign_board", "Sign"), "fit")
    b.box(sx0, -4.36, sz0, sx1, -4.0, sz1, T("cast_stone", "Sign"), "+z-z-x+x")
    b.rect_y(-4.0, sx0, sx1, sz0, sz1, 1, T("cast_stone", "Sign"))
    b.rect_y(-4.37, sx0, sx1, sz1 - 0.14, sz1, -1, T("gold", "Sign"))
    b.rect_y(-4.37, sx0, sx1, sz0, sz0 + 0.14, -1, T("gold", "Sign"))
    for x in (sx0 + 0.8, sx1 - 1.2):
        b.box(x, -4.3, zt, x + 0.4, -4.05, sz0, P("chrome"), "-x+x-y+y")
    # roof icon on two posts
    ix, iy, iz = ICON_AT
    for dx in (-1.0, 1.0):
        b.box(ix + dx - 0.15, iy - 0.15, zt, ix + dx + 0.15, iy + 0.15, iz + 0.4, P("chrome"), "-x+x-y+y")
    {"taco": icon_taco, "pretzel": icon_pretzel, "icecream": icon_icecream, "burger": icon_burger}[spec["icon"]](b, ix, iy, iz, lod)
    return b


def icon_taco(b, cx, cy, z0, lod):
    seg = 10 if lod == 0 else 6
    R, t, half = 2.3, 0.25, 1.1
    cz = z0 + R + 0.2
    shell, meat = P("paint_butter"), P("paint_cocoa")
    ang = [math.pi + math.pi * i / seg for i in range(seg + 1)]
    for i in range(seg):
        a0, a1, am = ang[i], ang[i + 1], (ang[i] + ang[i + 1]) / 2
        for rr, sgn in ((R, 1), (R - t, -1)):
            p0 = (cx + rr * math.cos(a0), cz + rr * math.sin(a0))
            p1 = (cx + rr * math.cos(a1), cz + rr * math.sin(a1))
            b.face([(p0[0], cy - half, p0[1]), (p1[0], cy - half, p1[1]), (p1[0], cy + half, p1[1]), (p0[0], cy + half, p0[1])],
                   shell, None, (sgn * math.cos(am), 0, sgn * math.sin(am)))
        for yy, s in ((cy - half, -1), (cy + half, 1)):
            q = [(cx + rr * math.cos(a), yy, cz + rr * math.sin(a)) for rr, a in ((R, a0), (R, a1), (R - t, a1), (R - t, a0))]
            b.face(q, shell, None, (0, s, 0))
    for yy, s in ((cy - half + 0.05, -1), (cy + half - 0.05, 1)):
        b.face([(cx + (R - t) * math.cos(a), yy, cz + (R - t) * math.sin(a)) for a in ang], meat, None, (0, s, 0))
    b.rect_z(cz, cx - R + t, cx + R - t, cy - half + 0.05, cy + half - 0.05, 1, meat)
    n = 7 if lod == 0 else 3
    for i in range(n):
        x = cx - R + 0.6 + (2 * R - 1.2) * i / (n - 1)
        H.octa(b, x, cy + (0.3 if i % 2 else -0.3), cz + 0.2, 0.55, 0.75, 0.45, P("paint_mint"))
    if lod == 0:
        for x in (-1.0, 0.1, 1.2):
            b.box(cx + x - 0.3, cy - 0.3, cz + 0.3, cx + x + 0.3, cy + 0.3, cz + 0.85, P("paint_cherry"), "-x+x-y+y+z")


def icon_pretzel(b, cx, cy, z0, lod):
    n = 32 if lod == 0 else 16
    sc = 0.78
    path = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = (math.sin(t) + 2 * math.sin(2 * t)) * sc
        z = -(math.cos(t) - 2 * math.cos(2 * t)) * sc
        path.append((cx + x, cy + 0.45 * math.sin(3 * t), z0 + 2.6 + z * 0.92))
    H.tube(b, path, 0.42 if lod == 0 else 0.45, 6 if lod == 0 else 4, P("paint_toast"))
    if lod == 0:
        for i in range(0, n, 4):
            p = path[i]
            H.octa(b, p[0], p[1] - 0.42, p[2] + 0.12, 0.12, 0.1, 0.12, P("paint_cream"))


def icon_icecream(b, cx, cy, z0, lod):
    seg = 10 if lod == 0 else 6
    H.cyl_z(b, cx, cy, z0 + 0.1, z0 + 2.2, 0.08, seg, P("paint_toast"), r1=1.15)
    H.annulus_z(b, cx, cy, z0 + 2.2, 0.0, 1.15, seg, P("paint_toast"))
    rings = 6 if lod == 0 else 4
    H.sphere(b, cx, cy, z0 + 2.75, 1.25, 1.25, 1.0, seg, rings, P("paint_pink"))
    H.sphere(b, cx, cy, z0 + 3.75, 1.05, 1.05, 0.85, seg, rings, P("paint_mint"))
    H.sphere(b, cx, cy, z0 + 4.75, 0.32, 0.32, 0.32, 6, 4, P("paint_cherry"))
    if lod == 0:
        for k, (dx, dz) in enumerate(((-0.6, 3.1), (0.5, 3.3), (0.0, 4.2), (-0.4, 4.0), (0.7, 2.6))):
            H.octa(b, cx + dx, cy - 1.0, z0 + dz, 0.18, 0.1, 0.07, P(("paint_sky", "paint_butter", "paint_cream")[k % 3]))


def icon_burger(b, cx, cy, z0, lod):
    seg = 12 if lod == 0 else 8
    bun, z = P("paint_toast"), z0 + 0.1
    H.cyl_z(b, cx, cy, z, z + 0.6, 1.75, seg, bun, bottom=bun, st=False)
    H.cyl_z(b, cx, cy, z + 0.6, z + 1.15, 1.9, seg, P("paint_cocoa"), bottom=P("paint_cocoa"), st=False)
    sq = 1.95
    b.face([(cx + sq * math.cos(a), cy + sq * math.sin(a), z + 1.25) for a in (0.785, 2.356, 3.927, 5.498)],
           P("paint_butter"), None, (0, 0, 1))
    if lod == 0:
        for a in (0.785, 2.356, 3.927, 5.498):
            p0 = (cx + sq * math.cos(a - 0.35), cy + sq * math.sin(a - 0.35))
            p1 = (cx + sq * math.cos(a + 0.35), cy + sq * math.sin(a + 0.35))
            tip = (cx + (sq + 0.3) * math.cos(a), cy + (sq + 0.3) * math.sin(a), z + 0.8)
            b.face([(p0[0], p0[1], z + 1.25), (p1[0], p1[1], z + 1.25), tip], P("paint_butter"), None,
                   (math.cos(a), math.sin(a), 0.3))
    H.cyl_z(b, cx, cy, z + 1.25, z + 1.55, 2.0, seg, P("paint_mint"), st=False)
    H.cyl_z(b, cx, cy, z + 1.55, z + 1.8, 1.7, seg, P("paint_cherry"), st=False)
    H.sphere(b, cx, cy, z + 1.8, 1.85, 1.85, 1.35, seg, 8 if lod == 0 else 4, bun, z_min=z + 1.8, st=False)
    b.face([(cx + 1.85 * math.cos(2 * math.pi * i / seg), cy + 1.85 * math.sin(2 * math.pi * i / seg), z + 1.8)
            for i in range(seg)], bun, None, (0, 0, -1))
    if lod == 0:
        for k in range(7):
            a = 2 * math.pi * k / 7
            rr = 0.9 if k % 2 else 1.25
            zz = z + 1.8 + 1.35 * math.sqrt(max(0.0, 1 - (rr / 1.85) ** 2))
            H.octa(b, cx + rr * math.cos(a), cy + rr * math.sin(a), zz, 0.16, 0.09, 0.07, P("paint_cream"))


# =============================================================== placement helpers
def placed(mb, x, y, z, yaw):
    out = MB()
    a = math.radians(yaw)
    out.add(mb, (x, y, z), (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))
    return out


def world_composite(lod):
    """Whole lot in lot-local coords (for checks, bounds and the dry run)."""
    w = build_alley(lod)
    ch = build_chassis(lod)
    for t in TRUCKS:
        w.faces += placed(ch, t["pos"][0], t["pos"][1], 0.0, t["yaw"]).faces
        w.faces += placed(build_body(t, lod), t["pos"][0], t["pos"][1], 0.0, t["yaw"]).faces
    cr, bn = p_crate(lod), p_bin(lod)
    for x, y, z, yaw in CRATES:
        w.faces += placed(cr, x, y, z, yaw).faces
    for x, y, z, yaw in BINS:
        w.faces += placed(bn, x, y, z, yaw).faces
    return w


def gates_world():
    out = []
    for side, u in GATES.items():
        x0, y0, _, x1, y1, _ = H.side_box(SIDES, side, u, u + 8.0, 0.0, WT, 0, 0)
        out.append((side, x0, x1, y0, y1))
    return out


def collision_boxes():
    boxes = []
    for side, u in GATES.items():
        boxes += H.wall_boxes(SIDES, side, [u], 0.0, WALL_H)
    for t in TRUCKS:
        x, y = t["pos"]
        hx, hy = (12.0, 5.0) if t["yaw"] in (0.0, 180.0) else (5.0, 12.0)
        boxes.append((t["graybox"], x - hx, y - hy, 0.0, x + hx, y + hy, 11.0))
    for i, (x, y, z, yaw) in enumerate(CRATES):
        if z > 0:
            continue
        e = 2.0 * (abs(math.cos(math.radians(yaw))) + abs(math.sin(math.radians(yaw))))
        top = 8.0 if any(abs(c[0] - x) < 3 and abs(c[1] - y) < 3 and c[2] > 0 for c in CRATES) else 4.0
        boxes.append(("Crate_%d" % (i + 1), x - e, y - e, 0.0, x + e, y + e, top))
    return boxes


def to_roblox(x, y, z, yaw):
    return dict(position=[round(PIVOT[0] + x, 3), round(PIVOT[1] + z, 3), round(PIVOT[2] - y, 3)], yaw_deg=yaw)


# =============================================================== main
def run_dry():
    a0, a1 = build_alley(0), build_alley(1)
    ch0, ch1 = build_chassis(0), build_chassis(1)
    print("Food Truck Alley (dry run)")
    print("  alley kit LOD0 %d LOD1 %d %s" % (a0.tris(), a1.tris(), K.groups_of(a0)))
    print("  chassis LOD0 %d LOD1 %d" % (ch0.tris(), ch1.tris()))
    for t in TRUCKS:
        b0, b1 = build_body(t, 0), build_body(t, 1)
        print("  %-16s body LOD0 %4d LOD1 %4d  truck total LOD0 %d LOD1 %d %s" % (
            t["id"], b0.tris(), b1.tris(), b0.tris() + ch0.tris(), b1.tris() + ch1.tris(), K.groups_of(b0)))
    print("  crate %d/%d  bin %d/%d" % (p_crate(0).tris(), p_crate(1).tris(), p_bin(0).tris(), p_bin(1).tris()))
    w0, w1 = world_composite(0), world_composite(1)
    print("  placed scene LOD0 %d LOD1 %d (%.0f%%)  collision %d boxes" % (w0.tris(), w1.tris(), 100.0 * w1.tris() / w0.tris(),
                                                                       len(collision_boxes())))
    print("  bounds", H.bounds(w0))
    errs = H.check_doorways(gates_world(), collision_boxes(), w0.faces)
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    tex_dir = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    folder = os.path.join(out, "fbx", NAME)
    os.makedirs(folder, exist_ok=True)
    pbr_bake.clear_scene()
    K.generate_textures(tex_dir, reuse=not args.regen_textures)
    errs, rows, paths = [], {}, {}
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731

    def make(base, mb0, mb1, embed=False):
        c = H.make_collection(base)
        o0 = K.build_objects(mb0, base, c, tex_dir)
        o1 = K.build_objects(mb1, base, c, tex_dir, suffix="_LOD1")
        H.hide(list(o1.values()))
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, base + ".fbx"), os.path.join(folder, base + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=embed)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths[base], paths[base + "_LOD1"] = p0, p1
        rows[base] = dict(meshparts=len(o0), parts={o.name: K.tri_count(o) for o in o0.values()},
                          tris_lod0=t(o0), tris_lod1=t(o1))
        return c, o0

    c_alley, alley = make(NAME, build_alley(0), build_alley(1), embed=True)
    c_ch, chassis = make("ftruck_chassis", build_chassis(0), build_chassis(1))
    bodies = {}
    for tr in TRUCKS:
        bodies[tr["id"]] = make(tr["id"], build_body(tr, 0), build_body(tr, 1))
        tot = rows[tr["id"]]["tris_lod0"] + rows["ftruck_chassis"]["tris_lod0"]
        rows[tr["id"]]["truck_total_lod0"] = tot
        rows[tr["id"]]["truck_total_lod1"] = rows[tr["id"]]["tris_lod1"] + rows["ftruck_chassis"]["tris_lod1"]
        if tot > TRUCK_MAX:
            errs.append("%s %d > %d tris" % (tr["id"], tot, TRUCK_MAX))
    c_cr, crate = make("prop_alley_crate", p_crate(0), p_crate(1))
    c_bn, bin_ = make("prop_alley_bin", p_bin(0), p_bin(1))
    kit_tris = rows[NAME]["tris_lod0"] + rows["prop_alley_crate"]["tris_lod0"] + rows["prop_alley_bin"]["tris_lod0"]
    if kit_tris > ALLEY_MAX:
        errs.append("alley kit %d > %d tris" % (kit_tris, ALLEY_MAX))

    c_col = H.make_collection(NAME + "_Collision")
    cols = H.build_collision(collision_boxes(), NAME, c_col, tex_dir)
    pcol = os.path.join(folder, NAME + "_Collision.fbx")
    K.export_objects(cols, pcol, embed=False)
    paths["collision"] = pcol
    H.collision_json(os.path.join(folder, NAME + "_Collision.json"), collision_boxes(),
                     "offsets are studs from the lot pivot (lot centre, FloorPad top); Roblox axes. "
                     "Truck1-4 = the graybox truck boxes (keep those Parts as the truck collision, Transparency 1).")
    errs += H.check_doorways(gates_world(), collision_boxes(), world_composite(0).faces)

    layout = dict(
        pivot=dict(roblox_position=list(PIVOT), note="lot centre at FloorPad top; yaw = CFrame.Angles(0, math.rad(yaw), 0)"),
        alley=dict(model=NAME, **to_roblox(0, 0, 0, 0.0)),
        trucks=[dict(id=tr["id"], graybox=tr["graybox"], title=tr["title"], meshes=["ftruck_chassis", tr["id"]],
                     sign_face="Back (truck-local Roblox +Z, the serving side)", **to_roblox(tr["pos"][0], tr["pos"][1], 0, tr["yaw"]))
                for tr in TRUCKS],
        crates=[dict(mesh="prop_alley_crate", **to_roblox(x, y, z, yaw)) for x, y, z, yaw in CRATES],
        bins=[dict(mesh="prop_alley_bin", hide_spot=True, **to_roblox(x, y, z, yaw)) for x, y, z, yaw in BINS],
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)

    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    for k, v in sizes.items():
        if v and v > 19.0:
            errs.append("%s FBX %.1f MB > 19 MB" % (k, v))
    w0, w1 = world_composite(0), world_composite(1)
    used = set()
    for d in rows.values():
        for n in d["parts"]:
            used.add(n.rsplit("_", 1)[-1])
    mats = sorted(set(K.GROUP_MAT.get(g, g) for g in used))
    texs = sorted(set(f for m in mats for f in K.TEXSETS[m].values()))
    report = dict(
        name=NAME, assets=rows,
        alley_kit_tris_lod0=kit_tris,
        placed_scene=dict(tris_lod0=w0.tris(), tris_lod1=w1.tris(), lod1_ratio=round(w1.tris() / float(w0.tris()), 2),
                          meshpart_instances=len(alley) + 4 * (len(chassis) + 2) + len(CRATES) + len(BINS),
                          unique_meshes=len(alley) + len(chassis) + 2 * len(TRUCKS) + 2),
        collision=dict(boxes=len(cols), tris=sum(K.tri_count(o) for o in cols)),
        bounds=H.bounds(w0), gates=[dict(side=g[0], x=[g[1], g[2]], y=[g[3], g[4]], w=8, h=10) for g in gates_world()],
        textures=texs, new_shared_textures=["crumbton_paint_Color.png", "crumbton_paint_Roughness.png",
                                            "crumbton_paint_Metalness.png"],
        fbx_mb=sizes, errors=errs,
    )
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))

    print("")
    print("Food Truck Alley")
    for k, r in rows.items():
        print("  %-22s LOD0 %5d LOD1 %5d MP %d %s" % (k, r["tris_lod0"], r["tris_lod1"], r["meshparts"],
                                                   ("truck %d/%d" % (r["truck_total_lod0"], r["truck_total_lod1"]))
                                                   if "truck_total_lod0" in r else ""))
    print("  alley kit %d  placed LOD0 %d LOD1 %d" % (kit_tris, w0.tris(), w1.tris()))
    print("  FBX MB", sizes)
    print("  checks:", "; ".join(errs) or "all ok")

    if not args.no_previews:
        render_previews(out, tex_dir, alley, chassis, bodies, crate, bin_, [c_ch, c_cr, c_bn] + [v[0] for v in bodies.values()])
    return bool(errs)


def render_previews(out, tex_dir, alley, chassis, bodies, crate, bin_, src_colls):
    import bpy
    import pbr_bake
    for c in src_colls:
        for o in c.objects:
            o.hide_render = True
    cam, text, stage = H.setup_preview(tex_dir, (-L - 20, L + 20, -L - 20, L + 20), lot=(-L + 0.5, L - 0.5, -L + 0.5, L - 0.5))
    H.emissive([o for k, o in alley.items() if k == "Bulbs"])
    H.preview_box(stage, "_kiosk", -6, -6, 0, 6, 6, 7, (0.35, 0.72, 0.7, 1))
    for x, y in ((-16.0, -14.0), (16.0, 14.0)):
        H.preview_box(stage, "_picnic", x - 5, y - 3, 0, x + 5, y + 3, 3, (0.55, 0.38, 0.24, 1))

    def inst(obj, x, y, z, yaw):
        o = bpy.data.objects.new(obj.name + "_inst", obj.data)
        o.location = (x, y, z)
        o.rotation_euler = (0, 0, math.radians(yaw))
        stage.objects.link(o)
    for tr in TRUCKS:
        x, y = tr["pos"]
        for o in list(chassis.values()) + list(bodies[tr["id"]][1].values()):
            inst(o, x, y, 0.0, tr["yaw"])
        a = math.radians(tr["yaw"])
        lx, ly, lz = (SIGN_BOX[0] + SIGN_BOX[1]) / 2, -4.43, (SIGN_BOX[2] + SIGN_BOX[3]) / 2
        title = tr["title"].replace("TWISTY KNOT PRETZELS", "TWISTY KNOT\nPRETZELS").replace("BUN BUGGY BURGERS", "BUN BUGGY\nBURGERS")
        text(title, (x + lx * math.cos(a) - ly * math.sin(a), y + lx * math.sin(a) + ly * math.cos(a), lz),
             (math.radians(90), 0, a), 0.62 if "\n" in title else 0.85)
    for x, y, z, yaw in CRATES:
        for o in crate.values():
            inst(o, x, y, z, yaw)
    for x, y, z, yaw in BINS:
        for o in bin_.values():
            inst(o, x, y, z, yaw)
    sx = -L + GATES["S"] - 3.0 + 7.0
    text("FOOD TRUCK ALLEY", (sx, -L - 0.57, WALL_H + 0.5 + 2.4), (math.radians(90), 0, 0), 1.25)
    prev = os.path.join(out, "previews")
    os.makedirs(prev, exist_ok=True)
    H.render_view(cam, (150, -175, 105), (0, 0, 3), 35, os.path.join(prev, "building_food_truck_alley.png"))
    H.render_view(cam, (36, -118, 5.0), (29, -70, 8.5), 22, os.path.join(prev, "building_food_truck_alley_street.png"))
    H.render_view(cam, (-24, 4, 5.5), (-6, 70, 7.0), 18, os.path.join(prev, "building_food_truck_alley_interior.png"))
    tiles = []
    for tr in TRUCKS:
        x, y = tr["pos"]
        a = math.radians(tr["yaw"])
        dx, dy = 6.0, -20.0
        loc = (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a), 6.0)
        p = os.path.join(prev, "_truck_%s.png" % tr["id"])
        H.render_view(cam, loc, (x, y, 6.2), 24, p, res=(640, 640))
        tiles.append(p)
    pbr_bake.contact_sheet(tiles, os.path.join(prev, "building_food_truck_alley_trucks.png"), tile=640, cols=2)
    for p in tiles:
        try:
            os.remove(p)
        except OSError:
            pass
    print("  previews written to", prev)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build Food Truck Alley (4 trucks + alley kit).")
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
