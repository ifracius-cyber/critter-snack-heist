"""Sugarplum Corner Candy Co.: hero art-deco candy shop assembled from the Crumbton kit.

    blender --background --factory-startup --python build_candy_co.py -- --out <dir>
    python build_candy_co.py --dry-run          (tri counts, facade coverage, doorway check; no Blender)

Footprint = the v0.3 Candy shell (docs/world/BLUEPRINT.md, tools/studio/BuildGameplayGraybox.luau
zone_candy): 80 (X) x 64 (Roblox Z) studs, walls 2 thick, four doorways 8 w x 10 h:
N (x -20, the sign side, faces Gate St), W (centre, Middle St), E (Roblox z +10), S (x +20).
Blender +Y = Roblox -Z (north). Pivot = footprint centre at ground-floor level: place it at Roblox
(392, 0.5, 96) (top of the zone FloorPad).

Massing: ground floor 0..16 (walkable shop, ceiling 15), one upper floor 16..28 (not enterable,
baked curtain glass), cornice + parapet to 32.8, rooftop sign frame to ~40.6 (blank face for a
SurfaceGui), and a round streamline corner tower at the NW corner (3 floors to 40, stepped crown
and a peppermint-ball finial at ~51). Palette: candy-pink stucco (new shared colour map that reuses
the stucco normal/roughness), mint stucco tower, cream plaster trims, candy-cane awnings.
Round candy-jar display windows: 6.0-stud round niches with jar lids, glass back and a pile of
modelled candies (peppermint / mint / butterscotch).

Outputs (<out>/fbx/bld_sugarplum_candy_co/): exterior LOD0 (textures embedded), _LOD1, _Interior,
_Collision.fbx + _Collision.json; <out>/bld_sugarplum_candy_co_report.json; three previews.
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
from build_building_kit import MINT, PINK, PLASTER, TILE, MB, WT  # noqa: E402

NAME = "bld_sugarplum_candy_co"
HX, HY = 40.0, 32.0
CEIL = 15.0
Z_ROOF = 28.0
PARAPET = Z_ROOF + K.PARAPET_TOP           # 32.8
TC, TR = (-HX, HY), 8.0                    # NW corner tower: centre on the footprint corner, radius 8
TOWER_TOP = 40.0
SIDES = K.side_frames(HX, HY)
BUDGET_LOD0 = 12000
COLLISION_MAX = 360
MESHPART_MAX = 12
CANDY = ["awning_coral", "awning_mint", "gold", "awning_coral", "frame_mint", "terrazzo", "awning_mint", "marble"]

# Facade layouts in side-local u (from the side's start corner, see K.side_frames).
# ("jar"|"store"|"door", u) are 8-wide bays; ("wall", u, w[, banded]) plain pink panels.
LAYOUT = {
    "N": dict(ground=[("jar", 4), ("jar", 16), ("jar", 28), ("jar", 40), ("wall", 52, 4), ("door", 56), ("jar", 64)],
              upper=[("win", 4), ("win", 16), ("win", 28), ("win", 40), ("wall", 52, 4), ("win", 56), ("win", 64)],
              pil=[12, 24, 36, 48], span=(4, 72)),
    "W": dict(ground=[("store", 8), ("store", 20), ("door", 28), ("store", 36), ("store", 48), ("wall", 56, 4)],
              upper=[("win", 8), ("win", 20), ("win", 28), ("win", 36), ("win", 48), ("wall", 56, 4)],
              pil=[16, 44], span=(8, 60)),
    "E": dict(ground=[("store", 4), ("wall", 12, 6), ("door", 18), ("wall", 26, 4), ("store", 34), ("store", 46),
                      ("wall", 54, 6)],
              upper=[("win", 4), ("wall", 12, 6, True), ("win", 18), ("wall", 26, 4), ("win", 34), ("win", 46),
                     ("wall", 54, 6, True)],
              pil=[30, 42], span=(4, 60)),
    "S": dict(ground=[("store", 4), ("store", 16), ("wall", 24, 8, True), ("jar", 32), ("wall", 40, 8, True),
                      ("wall", 52, 4), ("door", 56), ("store", 64), ("wall", 72, 4)],
              upper=[("win", 4), ("win", 16), ("wall", 24, 8, True), ("win", 32), ("wall", 40, 8, True),
                     ("wall", 52, 4), ("win", 56), ("win", 64), ("wall", 72, 4)],
              pil=[12, 48], span=(4, 76)),
}
CORNER_PIL = ("S", "E", "N")               # side start corners SW, SE, NE (NW is the tower)
# (side, u, colour, high): candy-cane (coral/cream) over shop windows, mint over doors
AWNINGS = [("N", 4, "coral", True), ("N", 16, "coral", True), ("N", 28, "coral", True), ("N", 40, "coral", True),
           ("N", 56, "mint", True), ("N", 64, "coral", True),
           ("W", 8, "coral", False), ("W", 20, "coral", False), ("W", 28, "mint", True), ("W", 36, "coral", False),
           ("W", 48, "coral", False),
           ("E", 4, "coral", False), ("E", 18, "mint", True), ("E", 34, "coral", False), ("E", 46, "coral", False),
           ("S", 4, "coral", False), ("S", 16, "coral", False), ("S", 56, "mint", True), ("S", 64, "coral", False)]
COUNTER = (11.0, 33.0, -20.0, -16.0, 3.5)     # graybox Counter 22 x 3.5 x 4 at local (22, z +18)
SIGN = dict(u=23.0, w=34.0, h=6.0, depth=0.8, z=34.0, inset=2.5)


# =============================================================== new pieces
def p_jar_bay(b, w=8.0, h=16.0, wall=PINK, lod=0, seed=0):
    """8 x 16 ground bay with a round candy-jar display niche (r 3, 1.2 deep, opaque glass back),
    a pile of modelled candies, mint frame ring, gold jar lid, cast plinth and a blank label."""
    cx, cz, r, d = w / 2.0, 6.4, 3.0, 1.2
    seg = 16 if lod == 0 else 8
    sq = 3.5
    K.wall_holes(b, 0, w, 0, h, [(cx - sq, cx + sq, cz - sq, cz + sq)], wall)
    ang = [2 * math.pi * i / seg for i in range(seg)]
    circ = [(cx + r * math.cos(a), cz + r * math.sin(a)) for a in ang]

    def sqp(a):
        t = sq / max(abs(math.cos(a)), abs(math.sin(a)))
        return (cx + t * math.cos(a), cz + t * math.sin(a))
    for i in range(seg):
        j = (i + 1) % seg
        s0, s1 = sqp(ang[i]), sqp(ang[j] if j else 2 * math.pi)
        c0, c1 = circ[i], circ[j]
        b.face([(c0[0], 0, c0[1]), (c1[0], 0, c1[1]), (s1[0], 0, s1[1]), (s0[0], 0, s0[1])], wall, None, (0, -1, 0))
        am = (ang[i] + ang[i] + 2 * math.pi / seg) / 2
        b.face([(c0[0], 0, c0[1]), (c1[0], 0, c1[1]), (c1[0], d, c1[1]), (c0[0], d, c0[1])], PLASTER, None,
               (-math.cos(am), 0, -math.sin(am)))
        ro = r + 0.45
        o0 = (cx + ro * math.cos(ang[i]), cz + ro * math.sin(ang[i]))
        o1 = (cx + ro * math.cos(ang[j]), cz + ro * math.sin(ang[j]))
        b.face([(c0[0], -0.1, c0[1]), (c1[0], -0.1, c1[1]), (o1[0], -0.1, o1[1]), (o0[0], -0.1, o0[1])],
               K.FRAME_MINT, None, (0, -1, 0))
        if lod == 0:
            b.face([(o0[0], -0.1, o0[1]), (o1[0], -0.1, o1[1]), (o1[0], 0, o1[1]), (o0[0], 0, o0[1])], K.FRAME_MINT,
                   None, (math.cos(am), 0, math.sin(am)))
    b.face([(p[0], d, p[1]) for p in circ], K.GLASS_SHOP,
           ("st", [((p[0] - cx) / (2 * r) + 0.5, (p[1] - cz) / (2 * r) + 0.5) for p in circ]), (0, -1, 0))
    # candy pile in the bottom of the niche
    rows = [(cz - r + 0.55, [-1.0, 0.0, 1.0]), (cz - r + 1.3, [-1.6, -0.55, 0.5, 1.55]),
            (cz - r + 2.05, [-2.0, -1.0, 0.0, 1.0, 2.0])]
    k = seed
    for ri, (z, xs) in enumerate(rows if lod == 0 else rows[:1]):
        for xo in xs:
            fam = K.T(CANDY[k % len(CANDY)])
            y = d - 0.5 - 0.18 * ((k * 7) % 3)
            H.octa(b, cx + xo + 0.12 * ((k * 5) % 3 - 1), y, z, 0.55, 0.42, 0.42 if ri else 0.5, fam)
            k += 1
    # jar neck, lid and knob
    zl = cz + r + 0.5
    b.box(cx - 1.6, -0.2, cz + r + 0.3, cx + 1.6, 0.0, zl, K.FRAME_MINT, "-y-x+x")
    b.box(cx - 2.1, -0.45, zl, cx + 2.1, 0.0, zl + 0.75, K.GOLD, "-y+z-z-x+x")
    if lod == 0:
        b.box(cx - 0.45, -0.35, zl + 0.75, cx + 0.45, 0.0, zl + 1.2, K.GOLD, "-y+z-x+x")
    b.box(0, -0.3, 0, w, 0, 1.2, PLASTER, "-y+z")
    b.rect_y(-0.02, cx - 1.8, cx + 1.8, 1.6, 2.5, -1, K.T("sign_board"), "fit")
    return []


def radial_fin(mb, cx, cy, a, r, depth, hw, z0, z1, fam):
    """Thin box standing on a cylinder surface at angle a (local -y = outward)."""
    sub = MB()
    sub.box(-hw, -depth, z0, hw, 0.0, z1, fam, "-y-x+x")
    mb.add(sub, (cx + r * math.cos(a), cy + r * math.sin(a), 0.0), (-math.sin(a), math.cos(a)),
           (-math.cos(a), -math.sin(a)))


slanted_bar = H.slanted_bar


def p_roof_sign(b, w=34.0, h=6.0, depth=0.8, legs_down=6.0, lod=0):
    """Rooftop sign frame: blank Sign face (SurfaceGui later) on iron legs with back braces,
    stepped mint/pink crest. Local frame like the kit: face toward -y, z 0 = sign bottom."""
    K.p_sign_board(b, w, h, depth, lod=lod)
    b.rect_y(0.01, 0, w, 0, h, 1, K.T("cast_stone", "Sign"))          # back of the board
    legs = [1.5, 11.0, w - 11.5, w - 2.0] if lod == 0 else [1.5, w - 2.0]
    for x in legs:
        b.box(x, 0.05, -legs_down, x + 0.5, 0.55, h - 0.2, K.IRON, "-y+y-x+x+z")
        if lod == 0:
            slanted_bar(b, x, x + 0.4, 0.5, h * 0.7, 4.5, -legs_down, 0.35, K.IRON)
    b.box(0.5, 0.05, -2.8, w - 0.5, 0.55, -2.4, K.IRON, "-y+y+z-z")
    cx = w / 2.0
    b.box(cx - 3.0, -0.55, h, cx + 3.0, 0.2, h + 1.1, MINT, "-y+y-x+x+z")
    b.box(cx - 1.8, -0.45, h + 1.1, cx + 1.8, 0.1, h + 2.0, PINK, "-y+y-x+x+z")
    if lod == 0:
        b.box(cx - 0.6, -0.35, h + 2.0, cx + 0.6, 0.0, h + 2.6, K.GOLD, "-y+y-x+x+z")
    return []


# =============================================================== exterior
def build_exterior(lod):
    mb = MB()
    openings = {s: [] for s in SIDES}
    jar_seed = 0
    for side, lay in LAYOUT.items():
        for item in lay["ground"]:
            kind, u = item[0], item[1]
            if kind == "store":
                for o in H.place(mb, SIDES, K.p_storefront, side, u, wall=PINK, lod=lod):
                    openings[side].append((u + o[0], u + o[1], o[2], o[3]))
            elif kind == "door":
                for o in H.place(mb, SIDES, K.p_door_bay, side, u, wall=PINK, lod=lod):
                    openings[side].append((u + o[0], u + o[1], o[2], o[3]))
            elif kind == "jar":
                H.place(mb, SIDES, p_jar_bay, side, u, lod=lod, seed=jar_seed)
                jar_seed += 5
            else:
                H.place(mb, SIDES, K.p_wall, side, u, w=item[2], h=16.0, fam=PINK, plinth=True,
                        banded=len(item) > 3, lod=lod)
        for item in lay["upper"]:
            kind, u = item[0], item[1]
            if kind == "win":
                H.place(mb, SIDES, K.p_window_bay, side, u, 16.0, wall=PINK, accent=MINT, lod=lod)
            else:
                H.place(mb, SIDES, K.p_wall, side, u, 16.0, w=item[2], h=12.0, fam=PINK, banded=len(item) > 3, lod=lod)
        for u in lay["pil"]:
            H.place(mb, SIDES, K.p_pilaster, side, u, h=PARAPET, lod=lod)
    for side in CORNER_PIL:
        H.place(mb, SIDES, K.p_corner_pilaster, side, 0.0, h=PARAPET, lod=lod)
    for side, u, col, high in AWNINGS:
        top = 14.6 if high else 11.9
        H.place(mb, SIDES, K.p_awning, side, u, top - 3.2, stripe=K.T("awning_" + col), lod=lod)

    K.loop_sweep(mb, K.BELT_PROFILE, HX, HY, CEIL + 0.2, PLASTER)
    prof, fams = K.cornice_profile(lod)
    K.loop_sweep(mb, prof, HX, HY, Z_ROOF, [PINK if f == K.CORAL else f for f in fams])
    H.place(mb, SIDES, K.p_parapet_crown, "S", 32.0, PARAPET, sunburst=True, lod=lod)
    H.place(mb, SIDES, K.p_parapet_crown, "E", 24.0, PARAPET, sunburst=lod == 0, lod=lod)

    build_tower(mb, lod)

    # roof deck, stair bulkhead (pink), vents
    mb.rect_z(Z_ROOF, -HX + 0.6, HX - 0.6, -HY + 0.6, HY - 0.6, 1, PLASTER)
    bx0, by0, bx1, by1, bh = 18.0, 16.0, 26.0, 22.0, 7.0
    mb.box(bx0, by0, Z_ROOF, bx1, by1, Z_ROOF + bh, PINK, "-x+x-y+y")
    mb.box(bx0 - 0.25, by0 - 0.25, Z_ROOF + bh, bx1 + 0.25, by1 + 0.25, Z_ROOF + bh + 0.45, PLASTER)
    mb.rect_y(by0 - 0.02, bx0 + 2.5, bx0 + 5.5, Z_ROOF, Z_ROOF + 6.2, -1, K.IRON, "fit")
    if lod == 0:
        for x, y in ((-10.0, -14.0), (8.0, -22.0), (-24.0, -6.0)):
            mb.box(x, y, Z_ROOF, x + 2.4, y + 1.6, Z_ROOF + 1.6, K.RUBBER, "-x+x-y+y+z")
    # rooftop sign frame facing north (Roblox -Z): own "Sign" MeshPart for the SurfaceGui
    H.place(mb, SIDES, p_roof_sign, "N", SIGN["u"], SIGN["z"], -SIGN["inset"], w=SIGN["w"], h=SIGN["h"],
            depth=SIGN["depth"], legs_down=SIGN["z"] - Z_ROOF, lod=lod)
    return mb, openings


def build_tower(mb, lod):
    """Streamline round corner tower: 270-degree drum outside the NW footprint corner, ribbon
    windows, floor ledges, speed lines, closure faces toward the roof, stepped crown + finial."""
    cx, cy = TC
    seg = 18 if lod == 0 else 9
    full = 24 if lod == 0 else 12
    a0, a1 = 0.0, 1.5 * math.pi
    r = TR

    def arc(z0, z1, rr, fam, r1=None, inward=False, st=True):
        H.cyl_z(mb, cx, cy, z0, z1, rr, seg, fam, r1=r1, a0=a0, a1=a1, inward=inward, st=st)

    def ann(z, ra, rb, fam, up=True):
        H.annulus_z(mb, cx, cy, z, ra, rb, seg, fam, up, a0, a1)

    # ground floor: cast plinth, wrap-around shop glass (set back 0.4), mint wall above
    arc(0.0, 1.2, r + 0.3, PLASTER, st=False)
    ann(1.2, r, r + 0.3, PLASTER)
    arc(1.2, 1.5, r, MINT, st=False)
    ann(1.5, r - 0.4, r, PLASTER)
    arc(1.5, 10.8, r - 0.4, K.GLASS_SHOP)
    ann(10.8, r - 0.4, r, PLASTER, up=False)
    arc(10.8, 16.0, r, MINT, st=False)
    mull = range(0, seg + 1, 3) if lod == 0 else []
    for i in mull:
        radial_fin(mb, cx, cy, a0 + (a1 - a0) * i / seg, r - 0.4, 0.25, 0.12, 1.5, 10.8, K.BRONZE)
    # upper floors (16-28 on the main block, 28-40 tower only): ledge, wall, ribbon window, speed lines
    for zf in (16.0, 28.0):
        arc(zf - 0.45, zf, r + 0.55, PLASTER, st=False)
        ann(zf, r, r + 0.55, PLASTER)
        ann(zf - 0.45, r, r + 0.55, PLASTER, up=False)
        arc(zf, zf + 3.2, r, MINT, st=False)
        ann(zf + 3.2, r - 0.4, r, PLASTER)
        arc(zf + 3.2, zf + 9.4, r - 0.4, K.GLASS_WIN)
        ann(zf + 9.4, r - 0.4, r, PLASTER, up=False)
        arc(zf + 9.4, zf + 12.0, r, MINT, st=False)
        for i in mull:
            radial_fin(mb, cx, cy, a0 + (a1 - a0) * i / seg, r - 0.4, 0.25, 0.12, zf + 3.2, zf + 9.4, K.FRAME_MINT)
        if lod == 0:
            for zs in (zf + 10.2, zf + 10.75, zf + 11.3):
                arc(zs, zs + 0.2, r + 0.15, PLASTER, st=False)
                ann(zs + 0.2, r, r + 0.15, PLASTER)
    # roof-facing closure of the drum above the main roof (inner quadrant)
    mb.rect_y(cy, cx, cx + r, Z_ROOF, TOWER_TOP, -1, MINT)
    mb.rect_x(cx, cy - r, cy, Z_ROOF, TOWER_TOP, 1, MINT)
    # cornice cap + stepped crown + peppermint finial (full circles)
    H.cyl_z(mb, cx, cy, TOWER_TOP, TOWER_TOP + 1.0, r + 0.8, full, PLASTER, top=PLASTER, bottom=PLASTER, st=False)
    H.cyl_z(mb, cx, cy, TOWER_TOP + 1.0, TOWER_TOP + 3.0, 6.0, full, MINT, st=False)
    H.cyl_z(mb, cx, cy, TOWER_TOP + 3.0, TOWER_TOP + 3.35, 6.3, full, PLASTER, top=PLASTER, bottom=PLASTER, st=False)
    H.cyl_z(mb, cx, cy, TOWER_TOP + 3.35, TOWER_TOP + 5.0, 4.5, full, PINK, st=False)
    H.cyl_z(mb, cx, cy, TOWER_TOP + 5.0, TOWER_TOP + 5.3, 4.8, full, PLASTER, top=PLASTER, bottom=PLASTER, st=False)
    H.cyl_z(mb, cx, cy, TOWER_TOP + 5.3, TOWER_TOP + 7.2, 0.35, 6, K.GOLD, st=False)
    H.sphere(mb, cx, cy, TOWER_TOP + 9.1, 2.1, 2.1, 2.1, 12 if lod == 0 else 8, 8 if lod == 0 else 5,
             K.T("awning_coral"))


# =============================================================== interior (own model)
def build_interior(openings, lod):
    mb = MB()
    for side, (start, a, inn, length) in SIDES.items():
        sub = MB()
        K.wall_holes(sub, WT, length - WT, 0.0, CEIL, list(openings[side]), PLASTER, y=WT, facing=1)
        mb.add(sub, (start[0], start[1], 0.0), a, inn)
        if lod == 0:
            sub = MB()
            xs = [WT] + sorted(c for o in openings[side] if o[2] < 0.5 for c in (o[0], o[1])) + [length - WT]
            for xa, xb in zip(xs[0::2], xs[1::2]):
                if xb - xa > 0.1:
                    sub.box(max(xa, WT), WT, 0.0, min(xb, length - WT), WT + 0.12, 0.6, K.WOOD, "+y+z")
            mb.add(sub, (start[0], start[1], 0.0), a, inn)
    mb.rect_z(0.03, -HX + WT, HX - WT, -HY + WT, HY - WT, 1, TILE)
    mb.rect_z(CEIL, -HX + WT, HX - WT, -HY + WT, HY - WT, -1, PLASTER)
    x0, x1, y0, y1, top = COUNTER
    mb.box(x0 + 0.3, y0 + 0.3, 0.0, x1 - 0.3, y1 - 0.3, 0.4, K.RUBBER, "-x+x-y+y")
    mb.box(x0, y0, 0.4, x1, y1, top - 0.3, K.PANEL, "-x+x-y+y")
    mb.box(x0 - 0.3, y0 - 0.3, top - 0.3, x1 + 0.3, y1 + 0.3, top, K.MARBLE)
    for side, lay in LAYOUT.items():
        for item in lay["ground"]:
            if item[0] == "door":
                for du in (-4.0, 8.0):
                    H.place(mb, SIDES, K.p_door_leaf, side, item[1] + du, 0.0, -(WT + 0.03), lod=lod)
    if lod == 0:                                       # deco pendant lamps (clear of the 12-tall gumball tower)
        for x, y in ((-20.0, 0.0), (20.0, 0.0), (0.0, 18.0)):
            mb.box(x - 0.06, y - 0.06, 12.6, x + 0.06, y + 0.06, CEIL, K.IRON, "-x+x-y+y")
            H.cyl_z(mb, x, y, 11.6, 12.6, 1.3, 8, K.GOLD, r1=0.3, st=False)
            mb.face([(x + 1.1 * math.cos(2 * math.pi * i / 8), y + 1.1 * math.sin(2 * math.pi * i / 8), 11.7)
                     for i in range(8)], K.T("sign_board"), None, (0, 0, -1))
    return mb


# =============================================================== collision + checks
def doors_world():
    out = []
    for side, lay in LAYOUT.items():
        for item in lay["ground"]:
            if item[0] == "door":
                x0, y0, _, x1, y1, _ = H.side_box(SIDES, side, item[1], item[1] + 8.0, 0.0, WT, 0, 0)
                out.append((side, x0, x1, y0, y1))
    return out


def collision_boxes():
    boxes = [("Floor", -HX, -HY, -0.5, HX, HY, 0.03)]
    for side, lay in LAYOUT.items():
        doors = [it[1] for it in lay["ground"] if it[0] == "door"]
        boxes += H.wall_boxes(SIDES, side, doors, 0.0, CEIL)
    cx, cy = TC
    boxes += [
        ("UpperMass", -HX, -HY, CEIL, HX, HY, Z_ROOF),
        ("ParapetS", -HX, -HY, Z_ROOF, HX, -HY + 0.6, PARAPET), ("ParapetN", -HX, HY - 0.6, Z_ROOF, HX, HY, PARAPET),
        ("ParapetW", -HX, -HY + 0.6, Z_ROOF, -HX + 0.6, HY - 0.6, PARAPET),
        ("ParapetE", HX - 0.6, -HY + 0.6, Z_ROOF, HX, HY - 0.6, PARAPET),
        ("TowerA", cx - 7.4, cy - 2.0, 0.0, cx + 7.4, cy + 3.0, TOWER_TOP + 1.0),
        ("TowerB", cx - 3.0, cy - 7.4, 0.0, cx + 2.0, cy + 7.4, TOWER_TOP + 1.0),
        ("TowerC", cx - 5.66, cy - 5.66, 0.0, cx + 2.0, cy + 5.66, TOWER_TOP + 1.0),
        ("TowerD", cx + 2.0, cy - 2.0, 0.0, cx + 5.66, cy + 5.66, TOWER_TOP + 1.0),
        ("Counter", COUNTER[0] - 0.3, COUNTER[2] - 0.3, 0.0, COUNTER[1] + 0.3, COUNTER[3] + 0.3, COUNTER[4]),
        ("RoofBulkhead", 17.75, 15.75, Z_ROOF, 26.25, 22.25, Z_ROOF + 7.45),
        ("RoofSign", -17.5, HY - SIGN["inset"] - 0.6, Z_ROOF, 17.5, HY - SIGN["inset"] + 0.9, SIGN["z"] + SIGN["h"] + 1.1),
    ]
    return boxes


def facade_coverage():
    """Ground and upper bays + pilasters must tile each facade span exactly (no holes)."""
    errs = []
    width = {"store": 8, "door": 8, "jar": 8, "win": 8}
    for side, lay in LAYOUT.items():
        for row in ("ground", "upper"):
            iv = [(it[1], it[1] + (width[it[0]] if it[0] in width else it[2])) for it in lay[row]]
            iv += [(u, u + 4) for u in lay["pil"]]
            iv.sort()
            cur = lay["span"][0]
            for a, b in iv:
                if a > cur + 1e-6:
                    errs.append("%s %s gap %.0f..%.0f" % (side, row, cur, a))
                cur = max(cur, b)
            if abs(cur - lay["span"][1]) > 1e-6:
                errs.append("%s %s ends at %.0f, want %.0f" % (side, row, cur, lay["span"][1]))
    return errs


# =============================================================== main
def run_dry():
    ext0, op = build_exterior(0)
    ext1, _ = build_exterior(1)
    int0, int1 = build_interior(op, 0), build_interior(op, 1)
    col = sum(b.tris() for _, b in H.collision_mbs(collision_boxes()))
    print("Sugarplum Corner Candy Co. (dry run)")
    print("  exterior LOD0 %d %s" % (ext0.tris(), K.groups_of(ext0)))
    print("  exterior LOD1 %d %s" % (ext1.tris(), K.groups_of(ext1)))
    print("  interior LOD0 %d %s" % (int0.tris(), K.groups_of(int0)))
    print("  interior LOD1 %d" % int1.tris())
    t0, t1 = ext0.tris() + int0.tris(), ext1.tris() + int1.tris()
    print("  total LOD0 %d  LOD1 %d (%.0f%%)  collision %d boxes / %d tris" % (t0, t1, 100.0 * t1 / t0,
                                                                            len(collision_boxes()), col))
    print("  bounds", H.bounds(ext0))
    errs = facade_coverage() + H.check_doorways(doors_world(), collision_boxes(), ext0.faces + int0.faces)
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

    ext0, openings = build_exterior(0)
    ext1, _ = build_exterior(1)
    int0, int1 = build_interior(openings, 0), build_interior(openings, 1)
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
    if tcol > COLLISION_MAX:
        errs.append("collision %d > %d tris" % (tcol, COLLISION_MAX))
    errs += facade_coverage()
    errs += H.check_doorways(doors_world(), collision_boxes(), ext0.faces + int0.faces)

    os.makedirs(folder, exist_ok=True)
    paths = dict(exterior=os.path.join(folder, NAME + ".fbx"), lod1=os.path.join(folder, NAME + "_LOD1.fbx"),
                 interior=os.path.join(folder, NAME + "_Interior.fbx"),
                 collision=os.path.join(folder, NAME + "_Collision.fbx"))
    K.export_objects(list(e0.values()), paths["exterior"], embed=True)
    K.export_objects(list(e1.values()), paths["lod1"], embed=False)
    K.export_objects(list(i0.values()), paths["interior"], embed=False)
    K.export_objects(cols, paths["collision"], embed=False)
    H.collision_json(os.path.join(folder, NAME + "_Collision.json"), collision_boxes(),
                     "offsets are studs from the model pivot (footprint centre, ground-floor level); Roblox axes")
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    if sizes["exterior"] and sizes["exterior"] > 19.0:
        errs.append("exterior FBX %.1f MB > 19 MB" % sizes["exterior"])

    ext_mats = sorted(set(K.GROUP_MAT.get(g, g) for g in e0))
    mats = sorted(set(ext_mats + [K.GROUP_MAT.get(g, g) for g in i0]))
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
        doors=[dict(side=d[0], x=[d[1], d[2]], y=[d[3], d[4]], w=8, h=10) for d in doors_world()],
        placement=dict(pivot="footprint centre, ground-floor level", roblox_position=[392, 0.5, 96], yaw_deg=0,
                       sign_face="Front (Roblox -Z, north, Gate St)"),
        textures=texs, new_shared_textures=["crumbton_stucco_pink_Color.png"], texture_size=K.TEX_SIZE,
        texture_memory_mb=dict(rgba8_with_mips=round(mem[0], 1), compressed_est=round(mem[1], 1)),
        fbx_mb=sizes, errors=errs,
    )
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))

    print("")
    print("Sugarplum Corner Candy Co.")
    for d in (e0, i0):
        for o in d.values():
            print("  %-48s %6d" % (o.name, K.tri_count(o)))
    print("  TOTAL LOD0 %d (budget %d)  LOD1 %d (%.0f%%)  MeshParts %d  collision %d boxes / %d tris"
          % (te0 + ti0, BUDGET_LOD0, te1 + ti1, 100.0 * (te1 + ti1) / (te0 + ti0), len(e0) + len(i0), len(cols), tcol))
    print("  FBX MB", sizes)
    print("  checks:", "; ".join(errs) or "all ok")

    if not args.no_previews:
        cam, text, stage = H.setup_preview(tex_dir, (-66, 62, -52, 58))
        sy = HY - SIGN["inset"] + SIGN["depth"] + 0.07
        text("SUGARPLUM CORNER\nCANDY CO.", (0.0, sy, SIGN["z"] + SIGN["h"] / 2), (math.radians(90), 0, math.pi), 2.1)
        prev = os.path.join(out, "previews")
        os.makedirs(prev, exist_ok=True)
        H.render_view(cam, (-104, 118, 56), (-4, 6, 17), 35, os.path.join(prev, "building_sugarplum_candy_co.png"))
        H.render_view(cam, (-58, 66, 4.5), (-22, 30, 14), 20, os.path.join(prev, "building_sugarplum_candy_co_street.png"))
        H.render_view(cam, (34, -26, 5.5), (-16, 10, 4.0), 15, os.path.join(prev, "building_sugarplum_candy_co_interior.png"))
        print("  previews written to", prev)
    return bool(errs)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build Sugarplum Corner Candy Co.")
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
