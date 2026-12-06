"""Crumbton houses (3 modular townhouse variants) + street kit (lamp, traffic light, palm, hydrant, bin,
loop planter), from the Crumbton kit and the shared Crumbton maps.

    blender --background --factory-startup --python build_houses_streets.py -- --out <dir>
    python build_houses_streets.py --dry-run        (tri counts, footprint / keep-clear checks; no Blender)

Houses (bld_house_a / _b / _c) replace the graybox House_01..21 (tools/studio/BuildGameplayGraybox.luau):
strip lots 36 x 40 at z +-282 and the B4 lots 36 x 30 at (168, 60), (248, 60), (208, 150). Every house is
36 wide; body 36 x 30 (two storeys, ground 0..12, upper 12..22) + a 6-deep porch/stoop at the front.
House frame (Blender): pivot = centre of the 36 x 36 footprint at ground, front faces Blender -Y (Roblox +Z,
yaw 0). Body y -12..18 (Roblox local z -18..12), porch y -18..-12 (Roblox local z 12..18).
Not enterable: windows are one opaque glass layer with the baked curtain/interior hint, no interiors.

    bld_house_a  "Deco townhouse": stucco walls, belt course, stepped cornice + parapet, mint sunburst crown,
                 central porch (2 fluted columns, flat roof with iron balcony rail), window boxes, roof bulkhead.
    bld_house_b  "Coastal cottage": stucco walls, painted standing-seam hipped roof, full-width wood porch with
                 a shed roof, railings and steps, cream shutters, window boxes, chimney.
    bld_house_c  "Corner-bay house": stucco walls, round corner bay with art-deco ribbon windows and a mint
                 cupola, speed-line bands, stepped cornice + parapet, door stoop with a striped awning,
                 rooftop water tank.

Colour variants: every house's wall MeshPart is `<name>_Walls` (UVs world-tiled for the stucco maps), so the
placer swaps the SurfaceAppearance between StuccoCoral / StuccoMint / StuccoPink (same Normal/Roughness maps)
without new uploads. Accent mint uses the Trim atlas frame_mint, so each house is 3-4 MeshParts.

Street props (one MeshPart each, upload once, Clone() per _Layout.json):
    prop_street_lamp    art-deco swan-neck lamp, 13.6 tall, lantern 2.8 out over the curb (Trim)
    prop_traffic_light  mint mast-arm signal, arm 8 long at 14.2, 3-lens head (Paint)
    prop_palm           curved bark trunk + 10 alpha-card fronds + coconuts (own 512 atlas crumbton_palm_Color.png,
                        embedded: the only FBX here that embeds a texture)
    prop_hydrant        cherry hydrant with chrome caps (Paint)
    prop_street_bin     d4 x 5 mint enamel bin with gold bands and dome lid = the HideSpot Bin visual (Paint)
    prop_loop_planter   12 x 12 cast-stone raised bed + clipped hedge + flowers = the LoopPlanter cover visual (Trim)
The park bench reuses the uploaded prop_plaza_bench (Hollow Gate Plaza).

Outputs (<out>/fbx/crumbton_houses_streets/): one FBX + _LOD1 per asset, _Collision.json (houses: boxes per
variant; props: proxy sizes), _PartCentres.json (MeshPart AABB centres in each asset's own pivot frame),
_Layout.json (town placements). <out>/crumbton_houses_streets_report.json, previews in <out>/previews/.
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
from build_building_kit import CORAL, MINT, PINK, PLASTER, MB, P, T  # noqa: E402

NAME = "crumbton_houses_streets"
HOUSE_MAX_TRIS, HOUSE_MAX_MP = 3000, 4
PROP_MAX_TRIS = 600
HX, HY = 18.0, 15.0          # body half sizes (body frame centred on the body)
SHIFT = 3.0                  # body frame -> house pivot: +y (body y -12..18 in the pivot frame)
EAVE, PLINTH = 22.0, 1.2
PAR_TOP = EAVE + K.PARAPET_TOP
GLASS, WOOD, IRON, GOLD, STONE, MARBLE = K.GLASS_WIN, K.WOOD, K.IRON, K.GOLD, K.STONE, K.MARBLE
FMINT, RUBBER = K.FRAME_MINT, K.RUBBER
WALL_DEFAULT = {"bld_house_a": CORAL, "bld_house_b": MINT, "bld_house_c": PINK}
HOUSES = list(WALL_DEFAULT)
FLOWERS = [T("awning_coral"), GOLD, T("marble"), T("awning_coral"), T("frame_bronze")]


# =============================================================== facade helpers (local: plane y 0, outward -y)
def band_segments(length, holes, z):
    xs, cur = [], 0.0
    for ua, ub, za, zb in sorted(holes):
        if za <= z <= zb:
            if ua > cur:
                xs.append((cur, ua))
            cur = max(cur, ub)
    if length > cur:
        xs.append((cur, length))
    return xs


def facade(b, length, holes, wall, lod, skip=None):
    """Wall with holes + projecting plaster plinth. skip = (u0, u1) part of the wall hidden by another mass."""
    hs = list(holes) + ([(skip[0], skip[1], 0.0, PAR_TOP)] if skip else [])
    # clip holes to each band (K.wall_holes does not clamp a hole's bottom to the band top)
    clip = lambda z0, z1: [(ua, ub, max(za, z0), min(zb, z1)) for ua, ub, za, zb in hs if za < z1 and zb > z0]  # noqa: E731
    K.wall_holes(b, 0, length, 0, PLINTH, clip(0.0, PLINTH), PLASTER)
    K.wall_holes(b, 0, length, PLINTH, EAVE, clip(PLINTH, EAVE), wall)
    for ua, ub in band_segments(length, hs, 0.3):
        b.box(ua, -0.22, 0.0, ub, 0.0, PLINTH, PLASTER, "-y+z")


def window(b, ua, ub, za, zb, lod, frame=FMINT, flowers=False, shutters=None, mullion=True):
    K.reveal(b, ua, ub, za, zb, 0.0, 0.5, PLASTER)
    b.rect_y(0.5, ua, ub, za, zb, -1, GLASS, "fit")
    if lod == 0:
        K.frame_ring(b, ua, ub, za, zb, 0.32, 0.18, 0.22, frame)
        if mullion:
            xm = (ua + ub) / 2.0
            b.box(xm - 0.08, 0.36, za, xm + 0.08, 0.5, zb, frame, "-y-x+x")
            zt = za + (zb - za) * 0.66
            b.box(ua, 0.36, zt - 0.08, ub, 0.5, zt + 0.08, frame, "-y+z-z")
    b.box(ua - 0.35, -0.4, za - 0.3, ub + 0.35, 0.0, za, PLASTER, "-y+z-z-x+x")         # sill
    b.box(ua - 0.4, -0.3, zb, ub + 0.4, 0.0, zb + 0.45, PLASTER, "-y+z-z-x+x")           # head
    if shutters:
        for x0 in (ua - 1.5, ub + 0.3):
            b.box(x0, -0.18, za, x0 + 1.2, 0.0, zb, shutters, "-y-x+x+z-z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
            if lod == 0:
                for zc in (za + (zb - za) * 0.3, za + (zb - za) * 0.7):
                    b.box(x0 + 0.15, -0.24, zc - 0.07, x0 + 1.05, -0.18, zc + 0.07, P("paint_cocoa"), "-y+z-z")
    if flowers:
        b.box(ua - 0.15, -1.05, za - 1.35, ub + 0.15, -0.4, za - 0.3, WOOD, "-y-x+x-z")
        b.rect_z(za - 0.45, ua - 0.05, ub + 0.05, -0.98, -0.45, 1, RUBBER)
        if lod == 0:
            n = max(3, int((ub - ua) / 1.1))
            for i in range(n):
                x = ua + 0.35 + i * (ub - ua - 0.7) / (n - 1.0)
                H.octa(b, x, -0.72, za - 0.2, 0.34, 0.26, 0.3, FLOWERS[i % len(FLOWERS)])


def door(b, ua, ub, zb, lod, depth=0.55):
    K.reveal(b, ua, ub, 0.0, zb, 0.0, depth, PLASTER, sill=False)
    sub = MB()
    K.p_door_leaf(sub, w=ub - ua, h=zb, t=0.25, lod=lod)
    b.add(sub, (ua, depth, 0.0))
    b.box(ua - 0.6, -0.35, 0.0, ua, 0.0, zb + 0.6, PLASTER, "-y-x+x+z")
    b.box(ub, -0.35, 0.0, ub + 0.6, 0.0, zb + 0.6, PLASTER, "-y-x+x+z")
    b.box(ua, -0.35, zb, ub, 0.0, zb + 0.6, PLASTER, "-y-z+z")
    if lod == 0:
        b.box((ua + ub) / 2 - 1.0, -0.4, zb + 0.6, (ua + ub) / 2 + 1.0, 0.0, zb + 1.1, FMINT, "-y-x+x+z")
        b.box(ub - 0.9, -0.45, 3.0, ub + 0.5, -0.35, 4.1, GOLD, "-y+z-z-x+x")           # house number plate


def body_shell(mb, wall, spec, lod, skip_front=None):
    """spec = {side: [("w"|"d"|"wf"|"ws", ua, ub, za, zb)]}; builds the 4 facades around the body frame."""
    for side, ((sx, sy), a, inn, length) in K.side_frames(HX, HY).items():
        items = spec.get(side, [])
        holes = [(it[1], it[2], it[3], it[4]) for it in items]
        sub = MB()
        facade(sub, length, holes, wall, lod, skip=skip_front if side == "S" else None)
        for kind, ua, ub, za, zb, *opt in items:
            o = opt[0] if opt else {}
            if kind == "d":
                door(sub, ua, ub, zb, lod)
            else:
                window(sub, ua, ub, za, zb, lod, flowers=o.get("flowers", False),
                       shutters=o.get("shutters"), frame=o.get("frame", FMINT),
                       mullion=side == "S" or o.get("mullion", False))
        mb.add(sub, (sx, sy, 0.0), a, inn)
    for cx in (-HX, HX):                                                 # corner quoins (plaster strips)
        for cy in (-HY, HY):
            sx = 1 if cx > 0 else -1
            sy = 1 if cy > 0 else -1
            mb.box(cx - sx * 0.6, cy - sy * 0.6, PLINTH, cx + sx * 0.15, cy + sy * 0.15, EAVE, PLASTER,
                   ("+x" if sx > 0 else "-x") + ("+y" if sy > 0 else "-y"))


def cornice_roof(mb, lod):
    prof, fams = K.cornice_profile(lod)
    K.loop_sweep(mb, prof, HX, HY, EAVE, fams)
    mb.rect_z(EAVE + 0.02, -HX + 0.6, HX - 0.6, -HY + 0.6, HY - 0.6, 1, RUBBER)


def wall_fam_fix(mb, wall):
    """Houses are built with CORAL as the wall placeholder and MINT for kit accents: map to this house's wall
    family and the Trim frame_mint (keeps one stucco MeshPart per house)."""
    out = MB()
    for pts, fam, uv in mb.faces:
        if fam == CORAL:
            fam = wall
        elif fam == MINT:
            fam = FMINT
        out.faces.append((pts, fam, uv))
    return out


# =============================================================== house A: deco townhouse
A_PORCH = (-7.0, 7.0)


def house_a(lod):
    wall = CORAL
    mb = MB()
    fl = lod == 0
    spec = {
        "S": [("w", 4.5, 10.5, 3.0, 9.5), ("d", 15.5, 20.5, 0.0, 9.0), ("w", 25.5, 31.5, 3.0, 9.5),
              ("w", 4.5, 10.5, 14.0, 20.0, {"flowers": fl}), ("w", 15.0, 21.0, 14.0, 20.0),
              ("w", 25.5, 31.5, 14.0, 20.0, {"flowers": fl})],
        "E": [("w", 12.5, 17.5, 3.0, 9.5), ("w", 6.0, 11.0, 14.0, 20.0), ("w", 19.0, 24.0, 14.0, 20.0)],
        "W": [("w", 12.5, 17.5, 3.0, 9.5), ("w", 6.0, 11.0, 14.0, 20.0), ("w", 19.0, 24.0, 14.0, 20.0)],
        "N": [("w", 6.0, 11.0, 3.0, 9.5), ("d", 16.0, 20.0, 0.0, 9.0), ("w", 25.0, 30.0, 3.0, 9.5),
              ("w", 6.0, 11.0, 14.0, 20.0), ("w", 25.0, 30.0, 14.0, 20.0)],
    }
    body_shell(mb, wall, spec, lod)
    K.loop_sweep(mb, K.BELT_PROFILE, HX, HY, G_BELT, PLASTER)
    cornice_roof(mb, lod)
    crown = MB()
    K.p_parapet_crown(crown, w=12.0, sunburst=True, lod=lod)
    mb.add(crown, (-6.0, -HY, PAR_TOP))
    cap = MB()
    K.p_roof_cap(cap, w=6.0, d=5.0, h=5.0, lod=lod)
    mb.add(cap, (5.0, 6.0, EAVE))
    # porch: floor, step, two fluted columns, flat roof with a mint fascia and an iron balcony rail
    x0, x1 = A_PORCH
    y0, y1 = -HY - 6.0, -HY
    mb.box(x0 - 0.4, y0, 0.0, x1 + 0.4, y1, 0.6, PLASTER, "-x+x-y")
    mb.rect_z(0.6, x0 - 0.4, x1 + 0.4, y0, y1, 1, K.TERRAZZO)
    mb.box(x0 + 2.5, y0 - 1.1, 0.0, x1 - 2.5, y0, 0.3, PLASTER, "-x+x-y+z")
    for cx in (x0 + 0.8, x1 - 0.8):
        cy = y0 + 0.8
        H.cyl_z(mb, cx, cy, 0.6, 1.4, 0.85, 8 if lod == 0 else 6, PLASTER, top=PLASTER, st=False)
        H.cyl_z(mb, cx, cy, 1.4, 10.0, 0.55, 8 if lod == 0 else 6, PLASTER, st=True)
        mb.box(cx - 0.8, cy - 0.8, 10.0, cx + 0.8, cy + 0.8, 10.45, GOLD if lod == 0 else PLASTER, "-x+x-y+y-z")
    mb.box(x0 - 0.6, y0 - 0.4, 10.45, x1 + 0.6, y1, 11.3, PLASTER, "-x+x-y-z+z")
    mb.box(x0 - 0.65, y0 - 0.45, 10.75, x1 + 0.65, y0 - 0.38, 11.05, FMINT, "-y-x+x")
    if lod == 0:
        for zc in (10.55, 10.65):
            mb.box(x0 - 0.62, y0 - 0.42, zc, x1 + 0.62, y0 - 0.4, zc + 0.04, GOLD, "-y")
    yr = y0 - 0.2
    for xa in (x0 - 0.4, x1 + 0.1):
        mb.box(xa, yr, 11.3, xa + 0.3, yr + 0.3, 14.3, IRON, "-x+x-y+y+z")
    mb.box(x0 - 0.4, yr, 14.0, x1 + 0.4, yr + 0.3, 14.3, IRON, "-y+y+z-z")
    mb.box(x0 - 0.4, yr, 11.6, x1 + 0.4, yr + 0.3, 11.8, IRON, "-y+y+z-z")
    for xa in (x0 - 0.4, x1 + 0.1):
        mb.box(xa, yr + 0.3, 14.0, xa + 0.3, y1, 14.3, IRON, "-x+x+z-z")
    if lod == 0:
        for k in range(1, 12):
            xc = x0 + (x1 - x0) * k / 12.0
            mb.box(xc - 0.06, yr + 0.08, 11.8, xc + 0.06, yr + 0.22, 14.0, IRON, "-y+y-x+x")
    return wall_fam_fix(mb, CORAL)


G_BELT = 12.0


# =============================================================== house B: coastal cottage
B_RIDGE, B_OV = 29.0, 1.2
B_POSTS = (-17.4, -6.0, 6.0, 17.4)


def house_b(lod):
    wall = CORAL                                                       # placeholder -> MINT
    mb = MB()
    fl = lod == 0
    sh = P("paint_cream")
    spec = {
        "S": [("w", 4.0, 9.5, 3.0, 9.5, {"shutters": sh}), ("d", 15.5, 20.5, 0.0, 9.0),
              ("w", 26.5, 32.0, 3.0, 9.5, {"shutters": sh}),
              ("w", 4.5, 9.5, 14.0, 20.0, {"shutters": sh, "flowers": fl}), ("w", 15.5, 20.5, 14.0, 20.0, {"shutters": sh}),
              ("w", 26.5, 31.5, 14.0, 20.0, {"shutters": sh, "flowers": fl})],
        "E": [("w", 12.5, 17.5, 3.0, 9.5, {"frame": WOOD}), ("w", 6.0, 11.0, 14.0, 20.0, {"frame": WOOD}),
              ("w", 19.0, 24.0, 14.0, 20.0, {"frame": WOOD})],
        "W": [("w", 12.5, 17.5, 3.0, 9.5, {"frame": WOOD}), ("w", 6.0, 11.0, 14.0, 20.0, {"frame": WOOD}),
              ("w", 19.0, 24.0, 14.0, 20.0, {"frame": WOOD})],
        "N": [("w", 6.0, 11.0, 3.0, 9.5, {"frame": WOOD}), ("d", 16.0, 20.0, 0.0, 9.0),
              ("w", 25.0, 30.0, 3.0, 9.5, {"frame": WOOD}), ("w", 6.0, 11.0, 14.0, 20.0, {"frame": WOOD}),
              ("w", 25.0, 30.0, 14.0, 20.0, {"frame": WOOD})],
    }
    body_shell(mb, wall, spec, lod)
    K.loop_sweep(mb, K.BELT_PROFILE, HX, HY, G_BELT, PLASTER)
    # hipped, painted standing-seam roof with plaster soffit + fascia
    ex, ey = HX + B_OV, HY + B_OV
    r = ex - ey
    roof = P("paint_coral")
    zt = EAVE + 0.35
    e = [(-ex, -ey, zt), (ex, -ey, zt), (ex, ey, zt), (-ex, ey, zt)]
    rA, rB = (-r, 0.0, B_RIDGE), (r, 0.0, B_RIDGE)
    mb.face([e[0], e[1], rB, rA], roof, None, (0, -1, 1))
    mb.face([e[2], e[3], rA, rB], roof, None, (0, 1, 1))
    mb.face([e[1], e[2], rB], roof, None, (1, 0, 1))
    mb.face([e[3], e[0], rA], roof, None, (-1, 0, 1))
    mb.rect_z(EAVE, -ex, ex, -ey, ey, -1, PLASTER)
    for (xa, ya, xb, yb, s) in ((-ex, -ey, ex, -ey, (0, -1, 0)), (ex, -ey, ex, ey, (1, 0, 0)),
                                (ex, ey, -ex, ey, (0, 1, 0)), (-ex, ey, -ex, -ey, (-1, 0, 0))):
        mb.face([(xa, ya, EAVE), (xb, yb, EAVE), (xb, yb, zt), (xa, ya, zt)], PLASTER, None, s)
    if lod == 0:                                                     # standing seams on the long slopes
        for k in range(1, 12):
            x = -ex + 2 * ex * k / 12.0
            if abs(x) <= r:
                yt, ztop = 0.0, B_RIDGE
            else:
                sp = (ex - abs(x)) / (ex - r)
                yt, ztop = -ey + sp * ey, zt + sp * (B_RIDGE - zt)
            for sgn in (-1, 1):
                mb.face([(x - 0.07, sgn * ey, zt + 0.06), (x + 0.07, sgn * ey, zt + 0.06),
                         (x + 0.07, sgn * yt, ztop + 0.06), (x - 0.07, sgn * yt, ztop + 0.06)],
                        P("paint_cream"), None, (0, sgn, 1))
    # chimney (plaster, coral cap) through the back slope
    mb.box(9.0, 6.0, 25.0, 11.5, 8.5, 31.5, PLASTER, "-x+x-y+y")
    mb.box(8.7, 5.7, 31.5, 11.8, 8.8, 32.0, roof)
    # full-width wood porch with shed roof, posts, rails, steps
    y0, y1 = -HY - 6.0, -HY
    mb.box(-HX, y0, 0.0, HX, y1, 0.8, WOOD, "-x+x-y")
    mb.rect_z(0.8, -HX, HX, y0, y1, 1, K.TANK)
    mb.box(-4.0, y0 - 1.0, 0.0, 4.0, y0, 0.55, WOOD, "-x+x-y+z")
    mb.box(-4.0, y0 - 2.0, 0.0, 4.0, y0 - 1.0, 0.28, WOOD, "-x+x-y+z")
    for px in B_POSTS:
        mb.box(px - 0.3, y0 + 0.2, 0.8, px + 0.3, y0 + 0.8, 10.4, WOOD, "-x+x-y+y")
    for xa, xb in ((-HX + 0.6, -6.3), (6.3, HX - 0.6)):
        mb.box(xa, y0 + 0.35, 3.4, xb, y0 + 0.65, 3.7, WOOD, "-y+y+z-z")
        mb.box(xa, y0 + 0.35, 1.2, xb, y0 + 0.65, 1.4, WOOD, "-y+y+z")
        if lod == 0:
            n = int((xb - xa) / 1.0)
            for k in range(1, n):
                xc = xa + (xb - xa) * k / n
                mb.box(xc - 0.08, y0 + 0.42, 1.4, xc + 0.08, y0 + 0.58, 3.4, WOOD, "-y+y")
    for xs in (-HX + 0.3, HX - 0.3):
        mb.box(xs - 0.15, y0 + 0.8, 3.4, xs + 0.15, y1, 3.7, WOOD, "-x+x+z")
    zw, zf = 11.6, 10.2
    mb.face([(-HX - 0.5, y1, zw), (HX + 0.5, y1, zw), (HX + 0.5, y0 - 0.6, zf), (-HX - 0.5, y0 - 0.6, zf)], roof, None, (0, -0.3, 1))
    mb.face([(-HX - 0.5, y1, zw - 0.25), (HX + 0.5, y1, zw - 0.25), (HX + 0.5, y0 - 0.6, zf - 0.25),
             (-HX - 0.5, y0 - 0.6, zf - 0.25)], PLASTER, None, (0, 0.3, -1))
    mb.box(-HX - 0.5, y0 - 0.7, zf - 0.6, HX + 0.5, y0 - 0.5, zf, WOOD, "-y+y-x+x-z")
    for xs, s in ((-HX - 0.5, (-1, 0, 0)), (HX + 0.5, (1, 0, 0))):
        mb.face([(xs, y1, zw - 0.25), (xs, y1, zw), (xs, y0 - 0.6, zf), (xs, y0 - 0.6, zf - 0.25)], WOOD, None, s)
    mb.box(-HX - 0.5, y0 - 0.6, zf - 1.0, -HX - 0.1, y0 + 0.6, zf, WOOD, "-x-y+y-z")
    return wall_fam_fix(mb, MINT_W)


# =============================================================== house C: corner-bay house
C_BAY = (-13.0, -HY, 5.0)          # centre x, y (front wall plane), radius (body frame)
C_DOOR = (24.0, 29.0)              # front u
C_STOOP = (20.5, 32.5)


def bay(mb, wall, lod):
    cx, cy, r = C_BAY
    seg = 10 if lod == 0 else 6
    a0, a1 = math.pi, 2 * math.pi
    rings = [(0.0, PLINTH, r + 0.2, PLASTER), (PLINTH, 3.0, r, wall), (9.5, 14.0, r, wall), (20.0, EAVE, r, wall),
             (EAVE + 1.4, PAR_TOP - 0.4, r, wall)]
    for z0, z1, rr, fam in rings:
        H.cyl_z(mb, cx, cy, z0, z1, rr, seg, fam, a0=a0, a1=a1, st=False)
    H.annulus_z(mb, cx, cy, PLINTH, r, r + 0.2, seg, PLASTER, a0=a0, a1=a1)
    for za, zb in ((3.0, 9.5), (14.0, 20.0)):
        H.cyl_z(mb, cx, cy, za, zb, r - 0.35, seg, GLASS, a0=a0, a1=a1, st=True)
        H.annulus_z(mb, cx, cy, zb, r - 0.35, r, seg, PLASTER, up=False, a0=a0, a1=a1)
        H.annulus_z(mb, cx, cy, za, r - 0.35, r + 0.35, seg, PLASTER, a0=a0, a1=a1)
        H.cyl_z(mb, cx, cy, za - 0.3, za, r + 0.35, seg, PLASTER, a0=a0, a1=a1, st=False)
        if lod == 0:
            for k in range(1, seg):
                ang = a0 + (a1 - a0) * k / seg
                px, py = cx + (r - 0.3) * math.cos(ang), cy + (r - 0.3) * math.sin(ang)
                H.tube(mb, [(px, py, za), (px, py, zb)], 0.11, 4, FMINT, closed=False, st=False)
    # cornice band + parapet coping on the bay
    H.cyl_z(mb, cx, cy, EAVE, EAVE + 0.7, r + 0.6, seg, PLASTER, a0=a0, a1=a1, st=False)
    H.annulus_z(mb, cx, cy, EAVE, r, r + 0.6, seg, PLASTER, up=False, a0=a0, a1=a1)
    H.cyl_z(mb, cx, cy, EAVE + 0.7, EAVE + 1.4, r + 0.3, seg, FMINT, a0=a0, a1=a1, st=False)
    H.annulus_z(mb, cx, cy, EAVE + 0.7, r + 0.3, r + 0.6, seg, PLASTER, a0=a0, a1=a1)
    H.cyl_z(mb, cx, cy, PAR_TOP - 0.4, PAR_TOP, r + 0.3, seg, PLASTER, a0=a0, a1=a1, st=False)
    H.annulus_z(mb, cx, cy, PAR_TOP, r - 0.6, r + 0.3, seg, PLASTER, a0=a0, a1=a1)
    H.annulus_z(mb, cx, cy, PAR_TOP - 0.4, r, r + 0.3, seg, PLASTER, up=False, a0=a0, a1=a1)
    # cupola: mint drum, plaster ring, mint dome, gold finial (full round, sits on the corner)
    cs = 10 if lod == 0 else 6
    H.cyl_z(mb, cx, cy + 1.0, PAR_TOP, PAR_TOP + 1.6, 3.2, cs, FMINT, st=False)
    H.cyl_z(mb, cx, cy + 1.0, PAR_TOP + 1.6, PAR_TOP + 2.0, 3.6, cs, PLASTER, st=False)
    H.annulus_z(mb, cx, cy + 1.0, PAR_TOP + 1.6, 3.2, 3.6, cs, PLASTER, up=False)
    H.sphere(mb, cx, cy + 1.0, PAR_TOP + 2.0, 3.4, 3.4, 2.6, cs, 5 if lod == 0 else 3, FMINT, st=False, z_min=PAR_TOP + 2.0)
    H.cyl_z(mb, cx, cy + 1.0, PAR_TOP + 4.4, PAR_TOP + 5.6, 0.25, 6, GOLD, r1=0.08, st=False)
    if lod == 0:
        H.sphere(mb, cx, cy + 1.0, PAR_TOP + 4.6, 0.45, 0.45, 0.45, 6, 4, GOLD, st=False)


def house_c(lod):
    wall = CORAL                                                       # placeholder -> PINK
    mb = MB()
    fl = lod == 0
    du0, du1 = C_DOOR
    spec = {
        "S": [("w", 13.0, 18.0, 3.0, 9.5, {"flowers": fl}), ("d", du0, du1, 0.0, 9.0),
              ("w", 13.0, 18.0, 14.0, 20.0, {"flowers": fl}), ("w", 24.0, 29.0, 14.0, 20.0, {"flowers": fl}),
              ("w", 31.5, 34.5, 14.0, 20.0)],
        "E": [("w", 12.5, 17.5, 3.0, 9.5), ("w", 6.0, 11.0, 14.0, 20.0), ("w", 19.0, 24.0, 14.0, 20.0)],
        "W": [("w", 4.0, 9.0, 3.0, 9.5), ("w", 4.0, 9.0, 14.0, 20.0), ("w", 15.0, 20.0, 14.0, 20.0)],
        "N": [("w", 6.0, 11.0, 3.0, 9.5), ("d", 16.0, 20.0, 0.0, 9.0), ("w", 25.0, 30.0, 3.0, 9.5),
              ("w", 6.0, 11.0, 14.0, 20.0), ("w", 25.0, 30.0, 14.0, 20.0)],
    }
    body_shell(mb, wall, spec, lod, skip_front=(0.0, 10.0))
    K.loop_sweep(mb, K.BELT_PROFILE, HX, HY, G_BELT, PLASTER)
    cornice_roof(mb, lod)
    bay(mb, wall, lod)
    if lod == 0:                                                       # deco speed lines under the cornice
        for zc in (20.85, 21.25, 21.65):
            sub = MB()
            sub.box(10.0, -0.16, zc - 0.1, 2 * HX, 0.0, zc + 0.1, PLASTER, "-y+z-z-x+x")
            mb.add(sub, (-HX, -HY, 0.0))
    tank = MB()
    K.p_water_tank(tank, lod=lod)
    mb.add(tank, (9.0, 8.0, EAVE))
    # stoop + striped awning over the door
    sx0, sx1 = (-HX + C_STOOP[0], -HX + C_STOOP[1])
    y0, y1 = -HY - 6.0, -HY
    mb.box(sx0, y0, 0.0, sx1, y1, 0.6, PLASTER, "-x+x-y")
    mb.rect_z(0.6, sx0, sx1, y0, y1, 1, K.TERRAZZO)
    mb.box(sx0 + 2.0, y0 - 1.1, 0.0, sx1 - 2.0, y0, 0.3, PLASTER, "-x+x-y+z")
    aw = MB()
    K.p_awning(aw, w=C_STOOP[1] - C_STOOP[0] - 1.0, depth=5.0, top=3.2, drop=2.4, stripe=T("awning_mint"), lod=lod)
    mb.add(aw, (sx0 + 0.5, y1, 10.4))
    if lod == 0:                                                       # brass railings either side of the stoop
        for xr in (sx0 + 0.3, sx1 - 0.5):
            mb.box(xr, y0 + 0.3, 0.6, xr + 0.2, y0 + 0.5, 3.4, GOLD, "-x+x-y+y")
            mb.box(xr - 0.02, y0 + 0.3, 3.2, xr + 0.22, y1, 3.42, GOLD, "-x+x-y+z-z")
    return wall_fam_fix(mb, PINK)


MINT_W = MINT
HOUSE_BUILDERS = {"bld_house_a": house_a, "bld_house_b": house_b, "bld_house_c": house_c}


def house_mb(name, lod):
    """House in the pivot frame (body shifted +SHIFT in y)."""
    out = MB()
    out.add(HOUSE_BUILDERS[name](lod), (0.0, SHIFT, 0.0))
    return out


def house_collision(name):
    """Boxes in the pivot frame (Blender axes): (name, x0, y0, z0, x1, y1, z1)."""
    by0, by1 = -HY + SHIFT, HY + SHIFT
    py0 = by0 - 6.0
    if name == "bld_house_a":
        x0, x1 = A_PORCH
        out = [("Body", -HX, by0, 0.0, HX, by1, PAR_TOP), ("Porch", x0 - 0.4, py0, 0.0, x1 + 0.4, by0, 0.6)]
        for cx in (x0 + 0.8, x1 - 0.8):
            out.append(("Column", cx - 0.6, py0 + 0.2, 0.6, cx + 0.6, py0 + 1.4, 10.45))
        return out
    if name == "bld_house_b":
        out = [("Body", -HX, by0, 0.0, HX, by1, B_RIDGE), ("Porch", -HX, py0, 0.0, HX, by0, 0.8)]
        out += [("RailW", -HX, py0, 0.8, -6.3, py0 + 0.8, 3.7), ("RailE", 6.3, py0, 0.8, HX, py0 + 0.8, 3.7)]
        for k, px in enumerate(B_POSTS):
            out.append(("Post%d" % (k + 1), px - 0.3, py0 + 0.2, 0.8, px + 0.3, py0 + 0.8, 10.4))
        return out
    cx, cy, r = C_BAY
    return [("Body", -HX, by0, 0.0, HX, by1, PAR_TOP),
            ("Bay", cx - r, by0 - r, 0.0, cx + r, by0, PAR_TOP),
            ("Stoop", -HX + C_STOOP[0], py0, 0.0, -HX + C_STOOP[1], by0, 0.6)]


# =============================================================== street props (origin = bottom centre)
def prop_street_lamp(lod=0):
    """Art-deco swan-neck lamp; arm and lantern reach Blender -y (Roblox +Z) 2.8 over the curb."""
    b = MB()
    seg = 8 if lod == 0 else 6
    H.cyl_z(b, 0, 0, 0.0, 1.1, 0.75, seg, STONE, r1=0.6, top=STONE, st=True)
    H.cyl_z(b, 0, 0, 1.1, 1.5, 0.42, seg, GOLD, r1=0.32, st=False)
    H.cyl_z(b, 0, 0, 1.5, 12.0, 0.26, seg, IRON, r1=0.19, st=True)
    if lod == 0:
        for z in (4.2, 8.6):
            H.cyl_z(b, 0, 0, z, z + 0.3, 0.3, seg, GOLD, st=False)
            H.annulus_z(b, 0, 0, z + 0.3, 0.22, 0.3, seg, GOLD)
            H.annulus_z(b, 0, 0, z, 0.24, 0.3, seg, GOLD, up=False)
    H.cyl_z(b, 0, 0, 12.0, 12.4, 0.22, seg, GOLD, r1=0.34, st=False)
    H.cyl_z(b, 0, 0, 12.4, 13.0, 0.34, seg, IRON, r1=0.12, st=False)
    H.sphere(b, 0, 0, 13.25, 0.28, 0.28, 0.28, 6, 4, GOLD, st=False)
    # swan neck: from the shaft at 11.6 up and out to the lantern hook at (y -2.8, z 12.9)
    n = 7 if lod == 0 else 4
    path = []
    for i in range(n + 1):
        t = i / float(n)
        path.append((0.0, -2.8 * t, 11.4 + 1.9 * math.sin(math.pi * 0.5 * t) - 0.4 * t * t))
    H.tube(b, path, 0.11, 4 if lod == 0 else 3, IRON, closed=False, st=False)
    if lod == 0:
        scroll = [(0.0, -0.3 - 0.9 * math.sin(a), 11.0 + 0.9 * (1 - math.cos(a))) for a in [k * math.pi / 5 for k in range(5)]]
        H.tube(b, scroll, 0.07, 3, IRON, closed=False, st=False)
    # lantern: gold crown, iron cap, glowing hexagonal glass, iron base, drop finial
    ly = -2.8
    H.cyl_z(b, 0, ly, 12.35, 12.85, 0.15, 4, IRON, st=False)
    H.cyl_z(b, 0, ly, 11.95, 12.35, 0.95, 6, IRON, r1=0.2, st=False)
    H.annulus_z(b, 0, ly, 11.95, 0.0, 0.95, 6, IRON, up=False)
    H.cyl_z(b, 0, ly, 10.4, 11.95, 0.62, 6, T("sign_board"), r1=0.78, st=True)
    H.cyl_z(b, 0, ly, 10.15, 10.4, 0.7, 6, GOLD, st=False)
    H.annulus_z(b, 0, ly, 10.15, 0.0, 0.7, 6, GOLD, up=False)
    if lod == 0:
        H.cyl_z(b, 0, ly, 9.6, 10.15, 0.08, 4, GOLD, r1=0.3, st=False)
        for k in range(6):
            a = 2 * math.pi * (k + 0.5) / 6
            px, py = 0.68 * math.cos(a), ly + 0.68 * math.sin(a)
            H.tube(b, [(px, py, 10.4), (px * 1.16, ly + (py - ly) * 1.16, 11.95)], 0.04, 3, IRON, closed=False, st=False)
    return b


LAMP_LIGHT = (0.0, 11.2, 2.8)          # Roblox offset from the prop pivot (X, Y, Z)


def prop_traffic_light(lod=0):
    """Mint mast-arm signal. Arm along Blender -x (Roblox -X), signal faces Blender +y (Roblox -Z)."""
    b = MB()
    seg = 8 if lod == 0 else 6
    pole, chrome, dark = P("paint_mint"), P("chrome"), P("tire")
    H.cyl_z(b, 0, 0, 0.0, 0.5, 0.65, seg, chrome, r1=0.55, top=chrome, st=False)
    H.cyl_z(b, 0, 0, 0.5, 15.0, 0.34, seg, pole, r1=0.26, st=True)
    H.cyl_z(b, 0, 0, 15.0, 15.5, 0.3, seg, chrome, r1=0.08, st=False)
    if lod == 0:
        H.cyl_z(b, 0, 0, 2.2, 2.5, 0.4, seg, chrome, st=False)
        b.box(-0.25, 0.3, 3.4, 0.25, 0.65, 4.4, P("paint_butter"), "-x+x+y+z-z")        # crossing button box
        H.octa(b, 0.0, 0.7, 4.0, 0.14, 0.08, 0.14, P("paint_cherry"))
    H.tube(b, [(0.0, 0.0, 14.2), (-8.0, 0.0, 14.2)], 0.18, 6 if lod == 0 else 4, pole, closed=False, st=True)
    H.tube(b, [(0.0, 0.0, 12.4), (-3.2, 0.0, 14.15)], 0.09, 4, pole, closed=False, st=False)
    H.sphere(b, -8.0, 0.0, 14.2, 0.2, 0.2, 0.2, 6, 3, chrome, st=False)
    # signal head hanging at x -6.6
    hx, hz0, hz1 = -6.6, 10.6, 13.9
    b.box(hx - 0.1, -0.1, hz1, hx + 0.1, 0.1, 14.05, chrome, "-x+x-y+y")
    b.box(hx - 0.65, -0.5, hz0, hx + 0.65, 0.5, hz1, P("paint_butter"))
    b.box(hx - 0.95, 0.5, hz0 - 0.25, hx + 0.95, 0.6, hz1 + 0.25, dark, "-x+x+y-y+z-z")   # backplate (faces +y)
    for k, lens in enumerate((P("paint_cherry"), P("paint_butter"), P("paint_mint"))):
        zc = hz1 - 0.55 - k * 1.1
        pts = [(hx + 0.42 * math.cos(2 * math.pi * i / 8), 0.62, zc + 0.42 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
        b.face(pts, lens, None, (0, 1, 0))
        b.face([(p[0], 0.52, p[2]) for p in pts], dark, None, (0, -1, 0))
        if lod == 0:                                                       # visor
            b.box(hx - 0.5, 0.6, zc + 0.42, hx + 0.5, 1.15, zc + 0.5, dark, "-x+x+y+z-z")
    return b


def prop_hydrant(lod=0):
    b = MB()
    seg = 8 if lod == 0 else 6
    red, chrome = P("paint_cherry"), P("chrome")
    H.cyl_z(b, 0, 0, 0.0, 0.25, 0.62, seg, red, top=red, st=False)
    H.cyl_z(b, 0, 0, 0.25, 1.85, 0.42, seg, red, r1=0.38, st=True)
    H.cyl_z(b, 0, 0, 1.85, 2.05, 0.5, seg, red, st=False)
    H.annulus_z(b, 0, 0, 1.85, 0.38, 0.5, seg, red, up=False)
    H.sphere(b, 0, 0, 2.05, 0.44, 0.44, 0.38, seg, 4, red, st=False, z_min=2.05)
    H.cyl_z(b, 0, 0, 2.36, 2.62, 0.13, 5, chrome, top=chrome, st=False)
    for ang in (0.0, math.pi):
        cx, cy = 0.38 * math.cos(ang), 0.38 * math.sin(ang)
        tip = (0.72 * math.cos(ang), 0.72 * math.sin(ang), 1.35)
        H.tube(b, [(cx, cy, 1.35), tip], 0.18, 6 if lod == 0 else 4, chrome, closed=False, st=False)
        b.box(tip[0] - 0.06, -0.14, 1.21, tip[0] + 0.06, 0.14, 1.49, chrome, "-x+x")
    H.tube(b, [(0, -0.38, 1.1), (0, -0.7, 1.1)], 0.25, 6 if lod == 0 else 4, chrome, closed=False, st=False)
    b.box(-0.2, -0.76, 0.9, 0.2, -0.7, 1.3, chrome, "-y")
    if lod == 0:
        for k in range(5):
            a = 2 * math.pi * k / 5
            H.octa(b, 0.55 * math.cos(a), 0.55 * math.sin(a), 0.27, 0.07, 0.07, 0.05, chrome)
    return b


def prop_street_bin(lod=0):
    """HideSpot bin visual: d 4, h 5 (the graybox Body is a 4 x 5 cylinder)."""
    b = MB()
    seg = 14 if lod == 0 else 8
    body, band, lid, chrome = P("paint_mint"), P("paint_butter"), P("paint_cocoa"), P("chrome")
    H.cyl_z(b, 0, 0, 0.0, 0.35, 1.75, seg, chrome, r1=1.85, st=False)
    H.annulus_z(b, 0, 0, 0.0, 0.0, 1.75, seg, chrome, up=False)
    H.cyl_z(b, 0, 0, 0.35, 4.2, 1.85, seg, body, r1=1.95, st=True)
    for z in ((1.1, 3.3) if lod == 0 else (3.3,)):
        H.cyl_z(b, 0, 0, z, z + 0.3, 1.99 if z > 2 else 1.93, seg, band, st=False)
        H.annulus_z(b, 0, 0, z + 0.3, 1.88, 1.99, seg, band)
        H.annulus_z(b, 0, 0, z, 1.88, 1.99, seg, band, up=False)
    H.cyl_z(b, 0, 0, 4.2, 4.45, 2.02, seg, lid, st=False)
    H.annulus_z(b, 0, 0, 4.2, 1.95, 2.02, seg, lid, up=False)
    H.sphere(b, 0, 0, 4.45, 2.0, 2.0, 0.55, seg, 3 if lod == 0 else 2, lid, st=False, z_min=4.45)
    H.cyl_z(b, 0, 0, 4.95, 5.05, 0.3, 6, band, top=band, st=False)
    if lod == 0:                                             # dark swing flap facing Roblox +Z (Blender -y)
        b.box(-0.8, -2.05, 3.55, 0.8, -1.92, 4.15, RUBBER_P, "-y-x+x+z-z")
        H.octa(b, 0.0, -1.95, 2.25, 0.4, 0.06, 0.4, band)   # paw-print badge stand-in
    return b


RUBBER_P = P("tire")


def prop_loop_planter(lod=0):
    """12 x 12 x 4 raised bed (the LoopPlanter cover is 12 x 4 x 12, solid, vaultable)."""
    b = MB()
    hw, h = 6.0, 3.0
    st = ("st", [(0, 0), (1, 0), (1, 1), (0, 1)])
    b.box(-hw, -hw, 0.0, hw, hw, h, STONE, "-x+x-y+y", uv=st)
    if lod == 0:
        b.box(-hw - 0.08, -hw - 0.08, 0.0, hw + 0.08, hw + 0.08, 0.45, K.TERRAZZO, "-x+x-y+y+z")
        for sx in (-1, 1):                                   # fluted panels
            for k in (-3, -1, 1, 3):
                b.box(k - 0.12, sx * hw - (0.1 if sx < 0 else 0.0), 0.8, k + 0.12, sx * hw + (0.1 if sx > 0 else 0.0), 2.4,
                      MARBLE, "-x+x" + ("-y" if sx < 0 else "+y") + "+z-z")
                b.box(sx * hw - (0.1 if sx < 0 else 0.0), k - 0.12, 0.8, sx * hw + (0.1 if sx > 0 else 0.0), k + 0.12, 2.4,
                      MARBLE, "-y+y" + ("-x" if sx < 0 else "+x") + "+z-z")
    b.box(-hw - 0.25, -hw - 0.25, h, hw + 0.25, hw + 0.25, h + 0.4, MARBLE, "-x+x-y+y-z")
    for x0, x1, y0, y1 in ((-hw - 0.25, hw + 0.25, -hw - 0.25, -hw + 0.5), (-hw - 0.25, hw + 0.25, hw - 0.5, hw + 0.25),
                           (-hw - 0.25, -hw + 0.5, -hw + 0.5, hw - 0.5), (hw - 0.5, hw + 0.25, -hw + 0.5, hw - 0.5)):
        b.rect_z(h + 0.4, x0, x1, y0, y1, 1, MARBLE)
    b.rect_z(h + 0.25, -hw + 0.5, hw - 0.5, -hw + 0.5, hw - 0.5, 1, RUBBER)
    # clipped hedge (low, stays below the 4-stud collider top + 0.6) and corner topiary balls
    hh = 4.6
    b.box(-hw + 0.9, -hw + 0.9, h + 0.25, hw - 0.9, hw - 0.9, hh - 0.35, FMINT, "-x+x-y+y")
    b.box(-hw + 1.2, -hw + 1.2, hh - 0.35, hw - 1.2, hw - 1.2, hh, FMINT, "-x+x-y+y+z")
    for sx in (-1, 1):
        b.face([(sx * (hw - 0.9), -hw + 0.9, hh - 0.35), (sx * (hw - 0.9), hw - 0.9, hh - 0.35),
                (sx * (hw - 1.2), hw - 1.2, hh), (sx * (hw - 1.2), -hw + 1.2, hh)], FMINT, None, (sx, 0, 1))
        b.face([(-hw + 0.9, sx * (hw - 0.9), hh - 0.35), (hw - 0.9, sx * (hw - 0.9), hh - 0.35),
                (hw - 1.2, sx * (hw - 1.2), hh), (-hw + 1.2, sx * (hw - 1.2), hh)], FMINT, None, (0, sx, 1))
    if lod == 0:
        for k in range(16):                                  # flower border
            q = (k + 0.5) / 4.0
            side = int(q)
            f = q - side
            d = hw - 0.55
            p = [(-d + 2 * d * f, -d), (d, -d + 2 * d * f), (d - 2 * d * f, d), (-d, d - 2 * d * f)][side]
            H.octa(b, p[0], p[1], h + 0.55, 0.3, 0.3, 0.25, FLOWERS[k % len(FLOWERS)])
        for sx in (-1, 1):
            for sy in (-1, 1):
                H.octa(b, sx * (hw - 0.05), sy * (hw - 0.05), h + 0.65, 0.3, 0.3, 0.3, GOLD)
    return b


# ---------------------------------------------------------------- palm (own atlas, raw UVs)
PALM = "Palm"
BARK_UV = (0.01, 0.01, 0.73, 0.24)      # u0 v0 u1 v1
NUT_UV = (0.87, 0.12)
FROND_V = (0.275, 0.995)


def _pf(pts, uvs, want, b):
    b.face(pts, PALM + "/atlas", ("st", uvs), want)


def prop_palm(lod=0, height=17.0):
    b = MB()
    seg = 6 if lod == 0 else 5
    rings = 8 if lod == 0 else 4
    lean = 1.8
    path = [(lean * (i / rings) ** 1.6, 0.0, height * i / rings) for i in range(rings + 1)]
    rad = [0.78 - 0.26 * (i / rings) + (0.06 if i % 2 == 0 and 0 < i < rings else 0.0) for i in range(rings + 1)]
    u0, v0, u1, v1 = BARK_UV
    for i in range(rings):
        for k in range(seg):
            a, c = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            p = [(path[i][0] + rad[i] * math.cos(a), rad[i] * math.sin(a), path[i][2]),
                 (path[i][0] + rad[i] * math.cos(c), rad[i] * math.sin(c), path[i][2]),
                 (path[i + 1][0] + rad[i + 1] * math.cos(c), rad[i + 1] * math.sin(c), path[i + 1][2]),
                 (path[i + 1][0] + rad[i + 1] * math.cos(a), rad[i + 1] * math.sin(a), path[i + 1][2])]
            uu0, uu1 = u0 + (u1 - u0) * k / seg, u0 + (u1 - u0) * (k + 1) / seg
            _pf(p, [(uu0, v0), (uu1, v0), (uu1, v1), (uu0, v1)], (math.cos((a + c) / 2), math.sin((a + c) / 2), 0), b)
    top = path[-1]
    # crown boot (frond bases)
    for k in range(seg):
        a, c = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
        r0 = rad[-1]
        p = [(top[0] + r0 * math.cos(a), r0 * math.sin(a), top[2]), (top[0] + r0 * math.cos(c), r0 * math.sin(c), top[2]),
             (top[0], 0.0, top[2] + 1.0)]
        _pf(p, [(u0, v0), (u1 * 0.5, v0), (u1 * 0.25, v1)], (math.cos((a + c) / 2), math.sin((a + c) / 2), 0.6), b)
    # coconuts
    nu, nv = NUT_UV
    for k in range(3 if lod == 0 else 2):
        a = 2 * math.pi * k / 3 + 0.4
        cx, cy, cz = top[0] + 0.62 * math.cos(a), 0.62 * math.sin(a), top[2] - 0.35
        sub = MB()
        H.octa(sub, cx, cy, cz, 0.42, 0.42, 0.48, "x")
        for pts, _, _ in sub.faces:
            b.faces.append((pts, PALM + "/atlas", ("raw", [(nu - 0.05, nv - 0.05), (nu + 0.05, nv), (nu, nv + 0.05)])))
    # fronds: V-folded alpha cards, both sides (back faces offset 0.02)
    nf = 10 if lod == 0 else 7
    S = 4 if lod == 0 else 3
    fv0, fv1 = FROND_V
    for f in range(nf):
        phi = 2 * math.pi * f / nf + 0.35 * math.sin(f * 2.3)
        L = 7.4 + 1.1 * math.sin(f * 1.7)
        rise = 0.32 + 0.28 * (0.5 + 0.5 * math.sin(f * 3.1))
        droop = 0.62 + 0.3 * (0.5 + 0.5 * math.cos(f * 2.1))
        W = 1.45
        d = (math.cos(phi), math.sin(phi))
        s = (-d[1], d[0])
        sts = []
        for i in range(S + 1):
            t = i / float(S)
            r = 0.25 + L * t
            z = top[2] + 0.8 + L * (rise * t - droop * t * t)
            w = W * math.sin(math.pi * (0.12 + 0.86 * t)) ** 0.55
            fold = 0.38 * w
            c = (top[0] + d[0] * r, d[1] * r, z)
            sts.append((c, w, fold, fv0 + (fv1 - fv0) * t))
        for i in range(S):
            (ca, wa, fa, va), (cb, wb, fb, vb) = sts[i], sts[i + 1]
            for side, ue in ((-1, 0.0), (1, 1.0)):
                ea = (ca[0] + side * s[0] * wa, ca[1] + side * s[1] * wa, ca[2] - fa)
                eb = (cb[0] + side * s[0] * wb, cb[1] + side * s[1] * wb, cb[2] - fb)
                pts = [ca, cb, eb, ea]
                uvs = [(0.5, va), (0.5, vb), (ue, vb), (ue, va)]
                n = K._newell(pts)
                if n[2] < 0:
                    pts, uvs = pts[::-1], uvs[::-1]
                    n = K._newell(pts)
                nn = K._norm(n)
                b.faces.append((pts, PALM + "/atlas", ("raw", uvs)))
                back = [(p[0] - nn[0] * 0.02, p[1] - nn[1] * 0.02, p[2] - nn[2] * 0.02) for p in pts[::-1]]
                b.faces.append((back, PALM + "/atlas", ("raw", uvs[::-1])))
    return b


PROP_BUILDERS = {
    "prop_street_lamp": prop_street_lamp, "prop_traffic_light": prop_traffic_light, "prop_palm": prop_palm,
    "prop_hydrant": prop_hydrant, "prop_street_bin": prop_street_bin, "prop_loop_planter": prop_loop_planter,
}
PROP_PROXY = {  # Roblox size (X, Y, Z) of the invisible collision proxy, centred above the pivot
    "prop_street_lamp": [1.4, 12.0, 1.4], "prop_traffic_light": [1.2, 15.0, 1.2], "prop_palm": [1.6, 12.0, 1.6],
    "prop_hydrant": [1.3, 2.6, 1.3], "prop_street_bin": None, "prop_loop_planter": [12.0, 4.0, 12.0],
}


# =============================================================== town layout (Roblox world coords)
def _house_layout():
    out = []
    pat = [("bld_house_a", "StuccoCoral"), ("bld_house_b", "StuccoMint"), ("bld_house_c", "StuccoPink"),
           ("bld_house_b", "StuccoCoral"), ("bld_house_c", "StuccoMint"), ("bld_house_a", "StuccoPink"),
           ("bld_house_c", "StuccoCoral"), ("bld_house_a", "StuccoMint"), ("bld_house_b", "StuccoPink")]
    n = 0
    for zc, yaw in ((-282.0, 0.0), (282.0, 180.0)):
        for x0 in (160.0, 352.0, 552.0):
            for i in range(3):
                v, col = pat[(n + (n // 9) * 4) % 9]
                n += 1
                out.append(dict(id="House_%02d" % n, variant=v, wall=col, position=[x0 + 48 * i, 0.0, zc], yaw_deg=yaw))
    out.append(dict(id="House_19", variant="bld_house_b", wall="StuccoPink", position=[168.0, 0.0, 57.0], yaw_deg=180.0))
    out.append(dict(id="House_20", variant="bld_house_c", wall="StuccoMint", position=[248.0, 0.0, 57.0], yaw_deg=180.0))
    out.append(dict(id="House_21", variant="bld_house_a", wall="StuccoCoral", position=[208.0, 0.0, 153.0], yaw_deg=0.0))
    return out


GRAY_TREES = [(140, 186), (276, 108), (532, 32), (668, 32), (532, 176), (668, 176), (332, -182), (468, -182),
              (140, -180), (280, -180), (152, -240), (400, -240), (640, 240), (260, 240)]
GRAY_PLANTERS = [(352, -136), (448, -136), (356, -68), (444, -68), (548, 52), (652, 52), (548, 156), (652, 156),
                 (208, 104), (176, -150), (256, -150)]
GRAY_BENCHES = [(400, -40, 0), (370, -160, 0), (430, -160, 0), (600, 72, 0), (600, 136, 0)]
TOWN_BINS = [(125, -44), (270, -40), (446, 60), (184, -240), (376, 240), (576, -240), (624, 240)]


def _prop_layout():
    out = []
    for x in range(144, 657, 64):                                            # graybox lamp line, Gate St
        out.append(("prop_street_lamp", x, -13.0, 0.0))
        out.append(("prop_street_lamp", x, 13.0, 180.0))
    for x, z in GRAY_TREES:
        out.append(("prop_palm", x, z, (x * 7 + z * 3) % 360))
    for x in (176, 240, 368, 432, 560, 624):                                 # Gate St curb palms
        for z in (-11.5, 11.5):
            if x == 624 and z < 0:
                continue                                                     # Food Truck Alley S gateway approach
            out.append(("prop_palm", x, z, (x * 5 + int(z) * 11) % 360))
    for sx in (304, 496):                                                    # Middle St / Market St curb palms
        for z in (-144, -80, 48, 144):
            for dx in (-11.5, 11.5):
                out.append(("prop_palm", sx + dx, z, (sx + z * 7 + int(dx) * 13) % 360))
    for cx in (304, 496):                                                    # traffic lights, 4 corners
        out += [("prop_traffic_light", cx + 13, -13.0, 0.0), ("prop_traffic_light", cx - 13, -13.0, 90.0),
                ("prop_traffic_light", cx - 13, 13.0, 180.0), ("prop_traffic_light", cx + 13, 13.0, 270.0)]
    for x, z in ((160, -11.0), (220, 11.0), (284, -11.0), (348, 11.0), (476, -11.0), (528, 11.0), (672, -11.0)):
        out.append(("prop_hydrant", x, z, 90.0 if z > 0 else 270.0))
    for x, z in TOWN_BINS:
        out.append(("prop_street_bin", x, z, 0.0))
    for x, z in GRAY_PLANTERS:
        out.append(("prop_loop_planter", x, z, 0.0))
    for x, z, yaw in GRAY_BENCHES:
        out.append(("prop_plaza_bench", x, z, 180.0))
    return [dict(id="%s_%02d" % (m, i + 1), mesh=m, position=[float(x), 0.0, float(z)], yaw_deg=float(y))
            for i, (m, x, z, y) in enumerate(out)]


# =============================================================== checks
def roblox_box_world(pos, yaw, lo, hi):
    """Pivot-frame Blender AABB -> world Roblox XZ AABB."""
    lo2, hi2 = H.placed_bounds(lo, hi, 0.0, 0.0, 0.0, yaw)
    # Blender (x, y) -> Roblox (X, Z = -y)
    return (pos[0] + lo2[0], pos[0] + hi2[0], pos[2] - hi2[1], pos[2] - lo2[1])


def footprint_checks(houses):
    errs = []
    lots = {"House_%02d" % (i + 1): None for i in range(21)}
    for h in houses:
        b = roblox_box_world(h["position"], h["yaw_deg"], (-HX, -HY + SHIFT - 6.0 - 1.2, 0), (HX, HY + SHIFT, 0))
        lots[h["id"]] = b
        x0, x1, z0, z1 = b
        if h["id"] <= "House_18":
            zc = h["position"][2]
            if z0 < (zc - 20.0) - 1e-6 or z1 > (zc + 20.0) + 1e-6:
                errs.append("%s leaves its 40-deep lot (%g..%g)" % (h["id"], z0, z1))
        for tx, tz in GRAY_TREES + [(x, z) for x, z in TOWN_BINS]:
            if x0 - 3 < tx < x1 + 3 and z0 - 3 < tz < z1 + 3:
                errs.append("%s overlaps tree/bin at (%g,%g)" % (h["id"], tx, tz))
    return errs


# =============================================================== Blender
def _patch_uvs():
    orig = K.face_uvs

    def face_uvs(pts, fam, uv):
        if fam.split("/")[0] == PALM:
            return list(uv[1])
        return orig(pts, fam, uv)
    K.face_uvs = face_uvs


def palm_texture(path, n=512):
    import bpy
    np = K._np()
    X, Y = K._grid(n)                         # X = u, Y = v (row 0 = v 0)
    rgba = np.zeros((n, n, 4), np.float32)
    noise = K.pnoise(n, 901, beta=1.2, kmin=3)
    fine = K.pnoise(n, 902, beta=0.6, kmin=40)
    # fronds (v 0.27..1)
    t = np.clip((Y - FROND_V[0] + 0.005) / (FROND_V[1] - FROND_V[0]), 0, 1)
    ax = np.abs(X - 0.5) * 2.0
    s = t * 22.0 - ax * 2.6
    f = s - np.floor(s)
    leaflet = f < 0.62 * np.clip(1.0 - ax, 0, 1) ** 0.3
    rach = ax < 0.045
    inside = (Y > FROND_V[0] - 0.003) & (ax < 0.985) & (t < 0.985)
    a = (inside & (leaflet | rach) & ~((t > 0.93) & ~rach)) | (inside & rach & (t < 0.97))
    g0, g1 = K._hex("#3E7A2F"), K._hex("#8CC152")
    tt = np.clip(0.25 + 0.45 * ax + 0.12 * noise + 0.25 * t, 0, 1)
    col = g0 * (1 - tt[..., None]) + g1 * tt[..., None]
    mid = np.abs(f - 0.31) < 0.035
    col = np.where(mid[..., None], col * 0.82, col)
    col = col * (0.93 + 0.07 * fine)[..., None]
    col = np.where(rach[..., None], K._hex("#B9B86A") * (0.95 + 0.05 * fine)[..., None], col)
    rgba[..., :3] = np.where(a[..., None], col, K._hex("#4F7F35"))
    rgba[..., 3] = np.where(a, 1.0, 0.0)
    # bark (u 0..0.74, v 0..0.25): ring scars + diamond weave
    bark = (Y < 0.255) & (X < 0.745)
    lv = np.clip((Y - BARK_UV[1]) / (BARK_UV[3] - BARK_UV[1]), 0, 1)
    weave = np.abs(np.sin((X * 18.0 + lv * 1.0) * math.pi)) * np.abs(np.sin((X * 18.0 - lv * 1.0) * math.pi))
    bc = K._hex("#8D6B48") * (0.86 + 0.1 * weave + 0.06 * noise)[..., None]
    scar = K._ss(0.25, 0.0, lv) * 0.35 + K._ss(0.85, 1.0, lv) * 0.15
    bc = bc * (1.0 - scar)[..., None]
    rgba[..., :3] = np.where(bark[..., None], bc, rgba[..., :3])
    rgba[..., 3] = np.where(bark, 1.0, rgba[..., 3])
    nut = (Y < 0.255) & (X > 0.755)
    rgba[..., :3] = np.where(nut[..., None], K._hex("#6E5A2C") * (0.9 + 0.1 * fine)[..., None], rgba[..., :3])
    rgba[..., 3] = np.where(nut, 1.0, rgba[..., 3])
    rgba[..., :3] = np.clip(rgba[..., :3], 0, 1)
    img = bpy.data.images.new("_palm_tex", width=n, height=n, alpha=True)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def palm_material(tex_path):
    import bpy
    mat = bpy.data.materials.new("crumbton_" + PALM)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    img = bpy.data.images.load(tex_path, check_existing=True)
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    nt.links.new(tn.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tn.outputs["Alpha"], bs.inputs["Alpha"])
    bs.inputs["Roughness"].default_value = 0.7
    for attr, val in (("blend_method", "CLIP"), ("surface_render_method", "DITHERED")):
        try:
            setattr(mat, attr, val)
        except (AttributeError, TypeError):
            pass
    return mat


def run_blender(args):
    import bpy
    import pbr_bake
    _patch_uvs()
    out = os.path.abspath(args.out)
    tex_dir = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    folder = os.path.join(out, "fbx", NAME)
    os.makedirs(folder, exist_ok=True)
    pbr_bake.clear_scene()
    K.generate_textures(tex_dir, reuse=not args.regen_textures)
    palm_tex = palm_texture(os.path.join(tex_dir, "crumbton_palm_Color.png"))
    palm_material(palm_tex)
    errs, rows, paths, objs = [], {}, {}, {}
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    centres = {}

    def make(base, mb0, mb1, embed=False, rename=None):
        c = H.make_collection(base)
        o0 = K.build_objects(mb0, base, c, tex_dir, rename=rename)
        o1 = K.build_objects(mb1, base, c, tex_dir, suffix="_LOD1", rename=rename)
        H.hide(list(o1.values()))
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, base + ".fbx"), os.path.join(folder, base + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=embed)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths[base], paths[base + "_LOD1"] = p0, p1
        rows[base] = dict(meshparts=len(o0), parts={o.name: K.tri_count(o) for o in o0.values()},
                          tris_lod0=t(o0), tris_lod1=t(o1))
        objs[base] = (c, o0)
        ents = H.part_entries(mb0, base)
        for e in ents:
            g = e["meshpart"][len(base) + 1:]
            e["meshpart"] = "%s_%s" % (base, (rename or {}).get(g, g))
        centres[base] = ents

    for n in HOUSES:
        make(n, house_mb(n, 0), house_mb(n, 1), rename={WALL_DEFAULT[n]: "Walls"})
        r = rows[n]
        if r["tris_lod0"] > HOUSE_MAX_TRIS:
            errs.append("%s LOD0 %d > %d" % (n, r["tris_lod0"], HOUSE_MAX_TRIS))
        if r["meshparts"] > HOUSE_MAX_MP:
            errs.append("%s MeshParts %d > %d" % (n, r["meshparts"], HOUSE_MAX_MP))
    for n, fn in PROP_BUILDERS.items():
        make(n, fn(0), fn(1), embed=(n == "prop_palm"))
        if rows[n]["tris_lod0"] > PROP_MAX_TRIS:
            errs.append("%s LOD0 %d > %d" % (n, rows[n]["tris_lod0"], PROP_MAX_TRIS))

    houses = _house_layout()
    props = _prop_layout()
    errs += footprint_checks(houses)
    col = {n: [] for n in HOUSES}
    for n in HOUSES:
        for name, x0, y0, z0, x1, y1, z1 in house_collision(n):
            col[n].append(dict(name=name, size=[round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3)],
                               offset=[round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round(-(y0 + y1) / 2, 3)]))
        if len(col[n]) > 8:
            errs.append("%s collision %d boxes > 8" % (n, len(col[n])))
    note = "offsets are studs from each asset's pivot (ground centre); Roblox axes; houses: front faces +Z at yaw 0"
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note=note, houses=col, prop_proxy_size=PROP_PROXY,
                       prop_proxy_note="one invisible box per placement, centred (0, Y/2, 0) above the pivot; "
                                       "prop_street_bin has none (the HideSpot Body part is the collider)"), fh, indent=2)
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"),
                        [e for v in centres.values() for e in v], note,
                        anchors={n: n + "_PlasterCream" for n in HOUSES} | {n: n + "_" + ("Palm" if n == "prop_palm" else
                                 "Paint" if n in ("prop_traffic_light", "prop_hydrant", "prop_street_bin") else "Trim")
                                 for n in PROP_BUILDERS})
    counts = {}
    for p in props:
        counts[p["mesh"]] = counts.get(p["mesh"], 0) + 1
    hcounts = {}
    for h in houses:
        hcounts[h["variant"]] = hcounts.get(h["variant"], 0) + 1
    bench_tris = 344
    placed0 = sum(rows[v]["tris_lod0"] * c for v, c in hcounts.items()) + \
        sum((rows[m]["tris_lod0"] if m in rows else bench_tris) * c for m, c in counts.items())
    placed1 = sum(rows[v]["tris_lod1"] * c for v, c in hcounts.items()) + \
        sum((rows[m]["tris_lod1"] if m in rows else bench_tris) * c for m, c in counts.items())
    mp_inst = sum(rows[v]["meshparts"] * c for v, c in hcounts.items()) + sum(counts.values())
    layout = dict(
        note="Roblox world positions; yaw = CFrame.Angles(0, math.rad(yaw), 0). Houses: pivot = 36 x 36 footprint "
             "centre at ground, porch on local +Z. Strip houses stay inside the graybox 36 x 40 lots; B4 houses keep "
             "the graybox 36 x 30 body and add a 6-deep porch toward their street.",
        houses=houses, props=props,
        lamp_light=dict(offset_from_prop_pivot=list(LAMP_LIGHT), light="PointLight Range 16, Brightness 1, Color 255,226,170, Shadows false"),
        graybox=dict(park=["Crumbton.Houses House_* + HouseRoof_*", "Crumbton.Lamps LampPost/LampHead",
                           "Crumbton.Cover TreeTrunk_*/TreeCanopy_*", "Crumbton.Cover LoopPlanter_* (proxy replaces)",
                           "Crumbton.Cover Bench_*"],
                     hide=["HideSpot_Bin Body visuals in town (Transparency 1, stays the collider + HidePoint)"]),
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    for k, v in sizes.items():
        if v and v > 19.0:
            errs.append("%s FBX %.1f MB > 19 MB" % (k, v))
    report = dict(
        name=NAME, assets=rows, house_counts=hcounts, prop_counts=counts,
        placed_town=dict(tris_lod0=placed0, tris_lod1=placed1, meshpart_instances=mp_inst,
                         unique_meshes=sum(r["meshparts"] for r in rows.values()) + 1,
                         note="prop_plaza_bench reused (already uploaded); bench tris %d" % bench_tris),
        collision=dict(houses={n: len(col[n]) for n in HOUSES}),
        textures=dict(shared=["StuccoCoral/Mint/Pink (Walls)", "PlasterCream", "Trim", "Paint"],
                      new=["crumbton_palm_Color.png 512 RGBA (embedded in prop_palm.fbx only), ~1.3 MB GPU"]),
        fbx_mb=sizes, errors=errs,
    )
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))
    print("")
    print("Crumbton houses + street kit")
    for k, r in rows.items():
        print("  %-20s LOD0 %5d LOD1 %5d MP %d %s" % (k, r["tris_lod0"], r["tris_lod1"], r["meshparts"], r["parts"]))
    print("  town placed LOD0 %d LOD1 %d  MeshPart instances %d  props %s houses %s" % (placed0, placed1, mp_inst, counts, hcounts))
    print("  FBX MB", sizes)
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        render_previews(out, tex_dir, objs)
    return bool(errs)


def render_previews(out, tex_dir, objs):
    import bpy
    for c, o0 in objs.values():
        for o in o0.values():
            o.hide_render = True
    cam, text, stage = H.setup_preview(tex_dir, (-70, 70, -40, 14))

    def inst(base, x, y, yaw=0.0, mat_override=None):
        for o in objs[base][1].values():
            ob = bpy.data.objects.new(o.name + "_i", o.data)
            ob.location = (x, y, 0.0)
            ob.rotation_euler = (0, 0, math.radians(yaw))
            stage.objects.link(ob)
            if mat_override and o.name.endswith("_Walls"):
                ob.material_slots[0].link = "OBJECT"
                ob.material_slots[0].material = K.ensure_material(mat_override, tex_dir)
    # street of the 3 variants (front faces -y), props on the sidewalk in front
    for i, n in enumerate(HOUSES):
        inst(n, -46 + 46 * i, 0.0)
    flat = bpy.data.materials.new("_road")
    flat.use_nodes = True
    flat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.08, 0.08, 0.09, 1)
    me = bpy.data.meshes.new("_road")
    me.from_pydata([(-90, -60, -0.02), (90, -60, -0.02), (90, -40, -0.02), (-90, -40, -0.02)], [], [(0, 1, 2, 3)])
    me.materials.append(flat)
    stage.objects.link(bpy.data.objects.new("_road", me))
    for x in (-64, -32, 0, 32, 64):
        inst("prop_street_lamp", x, -37.0, 0.0)
    for x in (-48, -16, 16, 48):
        inst("prop_palm", x, -38.5, x * 3.0)
    inst("prop_traffic_light", 78.0, -37.0, 0.0)
    inst("prop_hydrant", -24.0, -38.5, 0.0)
    inst("prop_street_bin", 24.0, -34.0, 0.0)
    inst("prop_loop_planter", -80.0, -28.0, 0.0)
    prev = os.path.join(out, "previews")
    os.makedirs(prev, exist_ok=True)
    H.render_view(cam, (30, -118, 34), (0, -6, 12), 30, os.path.join(prev, "building_houses_street.png"))
    H.render_view(cam, (-75, -70, 26), (-46, 0, 12), 30, os.path.join(prev, "building_house_a.png"))
    H.render_view(cam, (-20, -70, 26), (0, 0, 12), 30, os.path.join(prev, "building_house_b.png"))
    H.render_view(cam, (75, -62, 22), (46, 0, 12), 30, os.path.join(prev, "building_house_c.png"))
    H.render_view(cam, (8, -60, 9), (24, -36, 6), 30, os.path.join(prev, "building_street_props.png"))
    H.render_view(cam, (70, -110, 70), (-10, 0, 8), 30, os.path.join(prev, "building_houses_aerial.png"))
    print("  previews written to", prev)


def run_dry():
    print("Crumbton houses + street kit (dry run)")
    errs = []
    for n in HOUSES:
        m0, m1 = house_mb(n, 0), house_mb(n, 1)
        g = K.groups_of(m0)
        print("  %-20s LOD0 %5d LOD1 %5d groups %s" % (n, m0.tris(), m1.tris(), g))
        if m0.tris() > HOUSE_MAX_TRIS:
            errs.append("%s LOD0 %d" % (n, m0.tris()))
        if len(g) > HOUSE_MAX_MP:
            errs.append("%s groups %d" % (n, len(g)))
        print("     bounds", H.bounds(m0))
    for n, fn in PROP_BUILDERS.items():
        m0, m1 = fn(0), fn(1)
        print("  %-20s LOD0 %5d LOD1 %5d groups %s bounds %s" % (n, m0.tris(), m1.tris(), K.groups_of(m0), H.bounds(m0)))
        if m0.tris() > PROP_MAX_TRIS:
            errs.append("%s LOD0 %d" % (n, m0.tris()))
    errs += footprint_checks(_house_layout())
    props = _prop_layout()
    c = {}
    for p in props:
        c[p["mesh"]] = c.get(p["mesh"], 0) + 1
    print("  props", c, "total", len(props))
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build the Crumbton houses + street kit.")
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
