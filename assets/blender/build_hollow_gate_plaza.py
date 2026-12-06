"""Hollow Gate Plaza dressing: art-deco gateway round the Hollow Gate Tunnel mouth, plaza paving,
the Sticky Bun Fountain, and instanced street furniture (lamps, benches, planters), from the Crumbton kit.

    blender --background --factory-startup --python build_hollow_gate_plaza.py -- --out <dir>
    python build_hollow_gate_plaza.py --dry-run        (tri counts, mouth / keep-clear checks; no Blender)

Graybox (tools/studio/GrayboxV2Markers.luau, docs/world/BLUEPRINT.md): PlazaSafeZone 64 x 84 centred on
Roblox (114, 30) -> x 82..146, z -12..72. BurrowTunnel tunnel_west mouth trigger 24 w x 10 h x 6 at
(87, 5, 0), x 84..90, walk-in westward; back plate x 83..84. TunnelLobby is underground (y -40), untouched.
Pivot = plaza centre at ground, Roblox (114, 0, 30), yaw 0. Blender +X = Roblox +X (east), Blender +Y =
Roblox -Z (north). Tunnel mouth centre = Blender (-27, 30).

Kept clear (checked): the tunnel mouth 24 w x 10.5 h from the back plate to 10 studs east of the trigger,
the 4 SpawnLocations (Roblox x 102..126, z 22..38), TrolleyStop stop_plaza pad + pole, RespawnPoint rp_09,
CartSpot spot_plaza + cart, the Ranger Station footprint and its eject point, Gate St / Hedge Row walk lines.

Instancing (PERF_BUDGET 3): prop_plaza_lamp / _bench / _planter are single meshes (Trim only, one MeshPart
each). Upload each once and Clone() per _Layout.json.

Outputs (<out>/fbx/bld_hollow_gate_plaza/):
    bld_hollow_gate_plaza.fbx (+_LOD1)          gateway, signs, wings, paving, fountain (textures embedded)
    prop_plaza_lamp / prop_plaza_bench / prop_plaza_planter .fbx (+_LOD1)
    bld_hollow_gate_plaza_Collision.fbx/.json, _Layout.json, _PartCentres.json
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
from build_building_kit import BRICK, MINT, PLASTER, MB, P, T  # noqa: E402

NAME = "bld_hollow_gate_plaza"
PIVOT = (114.0, 0.0, 30.0)
BUDGET_PLACED = 10000
MESHPART_MAX = 10
COLLISION_MAX = 8
PAVE = 0.12
TY = 30.0                                   # tunnel mouth centre (Blender y)
FX, BX = -24.0, -30.0                       # mouth front plane (Roblox x 90), back (x 84)
MOUTH = 12.0                                # half width
PYL = (12.0, 19.5)                          # pylon |ay| span
PX0, PX1 = -30.5, -22.5                     # pylon x span
PYL_H = 21.0
# 2026-12-06: the Hollow Gate tunnel interior (build_hollow_tunnel.py) continues behind the throat, so the old
# rubber back plate is gone; the tunnel lines the throat and runs ~85 studs into the NW hill.
OPEN_BACK = True
FRIEZE = (11.0, 19.5)
WING = (19.5, 26.0, 32.0)                   # |ay|: pylon edge, step, end
WING_X = (-30.0, -26.0)
FC = (0.0, -28.0)                           # fountain centre = Roblox (114, 58)
SIGN_MAIN = dict(ay=-10.5, w=21.0, h=4.2, z=14.3, depth=0.6, standoff=0.35, group="Sign")
SIGN_SUB = dict(ay=-9.0, w=18.0, h=1.8, z=11.95, depth=0.45, standoff=0.35, group="SignBlade")

SKY, CREAM_P, TOAST, COCOA = P("paint_sky"), P("paint_cream"), P("paint_toast"), P("paint_cocoa")
MINT_P = P("paint_mint")
GOLD, IRON = K.GOLD, K.IRON


def L(X, Z):
    """Roblox (X, Z) -> Blender local (x, y)."""
    return (X - PIVOT[0], PIVOT[2] - Z)


# Instanced props: (mesh, Roblox X, Roblox Z, yaw deg). Bench sitter faces local -y (yaw 180 = north, 90 = east).
PROPS = [
    ("prop_plaza_lamp", 93.0, -16.5, 0.0), ("prop_plaza_lamp", 93.0, 16.5, 0.0),
    ("prop_plaza_lamp", 100.0, 52.0, 0.0), ("prop_plaza_lamp", 144.0, 44.0, 0.0),
    ("prop_plaza_bench", 110.0, 68.2, 180.0), ("prop_plaza_bench", 118.0, 68.2, 180.0),
    ("prop_plaza_bench", 90.2, 23.0, 90.0), ("prop_plaza_bench", 90.2, 29.5, 90.0),
    ("prop_plaza_planter", 90.5, 35.5, 0.0), ("prop_plaza_planter", 91.0, -22.0, 0.0),
    ("prop_plaza_planter", 143.5, 37.0, 0.0), ("prop_plaza_planter", 125.0, 70.0, 0.0),
    ("prop_plaza_planter", 92.0, 66.0, 0.0), ("prop_plaza_planter", 143.5, 19.5, 0.0),
]
PROP_PROXY = {"prop_plaza_lamp": [1.2, 10.8, 1.2], "prop_plaza_bench": [5.2, 3.8, 2.0],
              "prop_plaza_planter": [4.4, 2.5, 4.4]}

# Gameplay areas that must stay clear (Roblox x0, x1, z0, z1), from GrayboxV2Markers.luau.
KEEP = [
    ("tunnel mouth + approach", 84.0, 100.0, -12.0, 12.0),
    ("SpawnLocations x4", 101.0, 127.0, 21.0, 39.0),
    ("TrolleyStop stop_plaza + pole", 105.0, 120.0, 39.0, 49.0),
    ("RespawnPoint rp_09", 96.0, 104.0, 60.0, 68.0),
    ("CartSpot spot_plaza + cart", 133.0, 143.0, 22.0, 34.0),
    ("Ranger Station", 128.0, 146.0, 48.0, 68.0),
    ("Ranger eject point", 122.0, 129.0, 55.0, 61.0),
]


# =============================================================== gateway (arch-local: ay = y - TY)
def sign_board(b, w, h, depth, standoff, group, lod=0):
    """Blank sign on its own MeshPart (group), iron standoffs (Trim). Local: facade plane y 0, face -y."""
    yb, yf = -standoff, -(standoff + depth)
    b.rect_y(yf, 0, w, 0, h, -1, T("sign_board", group), "fit")
    b.box(0, yf, 0, w, yb, h, T("cast_stone", group), "+y+z-z-x+x")
    for z0, z1 in ((h - 0.16, h), (0.0, 0.16)):
        b.rect_y(yf - 0.01, 0, w, z0, z1, -1, T("gold", group))
    for x0, x1 in ((-0.5, 0.0), (w, w + 0.5)):
        b.box(x0, yf - 0.05, -0.15, x1, yb, h + 0.15, T("frame_mint", group), "-y+y-x+x+z-z")
    n = 4 if lod == 0 else 2
    for i in range(n):
        x = 1.0 + (w - 2.3) * i / (n - 1)
        b.box(x, yb, h * 0.35, x + 0.3, 0.0, h * 0.65, IRON, "-x+x+z-z")
    return []


def place_front(mb, fn, ay0, z0, **kw):
    """Build fn in a facade frame and stand it on the gateway front (x = FX), facing +x."""
    sub = MB()
    fn(sub, **kw)
    mb.add(sub, (FX, TY + ay0, z0), (0.0, 1.0), (-1.0, 0.0))


def build_gateway(lod):
    a = MB()                                                      # arch-local, added at y + TY
    for s in (1, -1):
        lo, hi = (PYL[0], PYL[1]) if s > 0 else (-PYL[1], -PYL[0])
        outer = "+y" if s > 0 else "-y"
        a.box(PX0, lo, 1.6, PX1, hi, PYL_H, PLASTER, "+x-x" + outer)
        a.rect_y(s * PYL[0], FX, PX1, 0.0, PYL_H, -s, PLASTER)        # front return of the opening
        a.rect_y(s * PYL[0], BX, FX, 0.0, FRIEZE[0], -s, BRICK)       # brick throat wall
        a.box(PX0, lo - (0.35 if s < 0 else 0.0), 0.0, PX1 + 0.35, hi + (0.35 if s > 0 else 0.0), 1.6, PLASTER,
              "+x+z-x" + outer)
        a.box(PX1, lo + 1.2, 3.0, PX1 + 0.12, hi - 1.2, 17.5, MINT, "+x-y+y+z-z")
        if lod == 0:
            for k in (0.3, 0.5, 0.7):
                yc = lo + (hi - lo) * k
                a.box(PX1 + 0.12, yc - 0.16, 3.6, PX1 + 0.36, yc + 0.16, 16.9, PLASTER, "+x-y+y+z-z")
            for k, zc in enumerate((18.6, 19.4, 20.2)):                       # gold chevrons
                hw = 1.6 - 0.35 * k
                ym = (lo + hi) / 2
                a.face([(PX1 + 0.14, ym - hw, zc), (PX1 + 0.14, ym, zc + 0.55), (PX1 + 0.14, ym + hw, zc),
                        (PX1 + 0.14, ym + hw - 0.3, zc - 0.25), (PX1 + 0.14, ym, zc + 0.25), (PX1 + 0.14, ym - hw + 0.3, zc - 0.25)],
                       GOLD, None, (1, 0, 0))
        a.box(PX0 - 0.3, lo - 0.3, PYL_H, PX1 + 0.3, hi + 0.3, PYL_H + 0.6, PLASTER)
        a.box(PX0 + 0.8, lo + 0.8, PYL_H + 0.6, PX1 - 0.8, hi - 0.8, PYL_H + 2.6, MINT, "-x+x-y+y")
        a.box(PX0 + 0.6, lo + 0.6, PYL_H + 2.6, PX1 - 0.6, hi - 0.6, PYL_H + 3.0, PLASTER)
        a.box(PX0 + 2.0, lo + 2.0, PYL_H + 3.0, PX1 - 2.0, hi - 2.0, PYL_H + 4.6, MINT, "-x+x-y+y")
        a.box(PX0 + 1.8, lo + 1.8, PYL_H + 4.6, PX1 - 1.8, hi - 1.8, PYL_H + 4.9, PLASTER)
        cx, cy = (PX0 + PX1) / 2, (lo + hi) / 2
        H.cyl_z(a, cx, cy, PYL_H + 4.9, PYL_H + 5.6, 0.3, 6, GOLD, st=False)
        H.sphere(a, cx, cy, PYL_H + 6.4, 0.85, 0.85, 0.85, 10 if lod == 0 else 6, 6 if lod == 0 else 4, GOLD, st=False)
    # frieze over the opening, throat ceiling, back of the burrow
    a.box(BX, -MOUTH, FRIEZE[0], FX, MOUTH, FRIEZE[1], PLASTER, "+x+z")
    a.rect_z(FRIEZE[0], BX, FX, -MOUTH, MOUTH, -1, BRICK)
    if not OPEN_BACK:
        a.rect_x(BX + 0.1, -MOUTH, MOUTH, 0.0, FRIEZE[0], 1, K.RUBBER)
    a.box(FX, -MOUTH, FRIEZE[0], FX + 0.4, MOUTH, FRIEZE[0] + 0.6, PLASTER, "+x-z+z")
    if lod == 0:
        a.rect_x(FX + 0.42, -MOUTH, MOUTH, FRIEZE[0] + 0.66, FRIEZE[0] + 0.8, 1, GOLD)
        for zc in (FRIEZE[0] + 3.0, ):
            a.box(FX, -MOUTH, zc - 0.12, FX + 0.12, MOUTH, zc + 0.12, PLASTER, "+x+z-z")
    a.box(BX, -MOUTH, FRIEZE[1], FX + 0.5, MOUTH, FRIEZE[1] + 0.5, PLASTER, "+x+z-z")
    # stepped crown with sunburst, facing the plaza
    crown = MB()
    K.p_parapet_crown(crown, w=22.0, sunburst=True, lod=lod)
    a.add(crown, (FX + 0.3, -11.0, FRIEZE[1] + 0.5), (0.0, 1.0), (-1.0, 0.0))
    a.box(BX + 0.5, -11.0, FRIEZE[1] + 0.5, FX - 0.6, 11.0, FRIEZE[1] + 2.3, MINT, "-x-y+y+z")
    # wings (retaining walls) to the hedge line
    for s in (1, -1):
        for (u0, u1, h) in ((WING[0], WING[1], 8.0), (WING[1], WING[2], 6.0)):
            lo, hi = (u0, u1) if s > 0 else (-u1, -u0)
            a.rect_x(WING_X[1], lo, hi, 0.0, 1.4, 1, BRICK)
            a.rect_x(WING_X[1], lo, hi, 1.4, h, 1, PLASTER)
            a.box(WING_X[1], lo, 1.4, WING_X[1] + 0.25, hi, 1.7, PLASTER, "+x+z-z")
            a.box(WING_X[0] - 0.2, lo, h, WING_X[1] + 0.3, hi, h + 0.45, PLASTER, "+x-x+z-z")
            if lod == 0:
                a.box(WING_X[1], lo, h - 1.3, WING_X[1] + 0.1, hi, h - 0.9, MINT, "+x+z-z")
        a.rect_y(s * WING[1], WING_X[0], WING_X[1], 6.0, 8.0, s, PLASTER)
        a.rect_y(s * WING[2], WING_X[0], WING_X[1], 0.0, 6.0, s, PLASTER)
        a.box(WING_X[0] - 0.2, s * WING[2] - 0.2, 6.0, WING_X[1] + 0.3, s * WING[2] + 0.2, 6.45, PLASTER, "+y-y")
        if lod == 0:
            ye = s * (WING[2] - 1.2)
            a.box(-28.6, ye - 0.6, 6.45, -27.4, ye + 0.6, 7.4, PLASTER, "-x+x-y+y+z")
            H.sphere(a, -28.0, ye, 7.95, 0.55, 0.55, 0.55, 8, 5, GOLD, st=False)
    mb = MB()
    mb.add(a, (0.0, TY, 0.0))
    place_front(mb, sign_board, SIGN_MAIN["ay"], SIGN_MAIN["z"], w=SIGN_MAIN["w"], h=SIGN_MAIN["h"],
                depth=SIGN_MAIN["depth"], standoff=SIGN_MAIN["standoff"], group=SIGN_MAIN["group"], lod=lod)
    place_front(mb, sign_board, SIGN_SUB["ay"], SIGN_SUB["z"], w=SIGN_SUB["w"], h=SIGN_SUB["h"],
                depth=SIGN_SUB["depth"], standoff=SIGN_SUB["standoff"], group=SIGN_SUB["group"], lod=lod)
    return mb


# =============================================================== paving
OUTLINE = [(-24.0, -42.0), (32.0, -42.0), (32.0, 42.0), (-14.0, 42.0), (-14.0, 50.0), (-30.0, 50.0), (-30.0, -10.0),
           (-24.0, -10.0)]


def build_paving(mb, lod):
    mb.face([(x, y, PAVE) for x, y in OUTLINE], BRICK, None, (0, 0, 1))
    n = len(OUTLINE)
    for i in range(n):
        (xa, ya), (xb, yb) = OUTLINE[i], OUTLINE[(i + 1) % n]
        mb.face([(xa, ya, 0.0), (xb, yb, 0.0), (xb, yb, PAVE), (xa, ya, PAVE)], BRICK, None, (yb - ya, -(xb - xa), 0))
    z = PAVE + 0.03
    mb.rect_z(z, -29.9, 32.0, TY - 3.0, TY + 3.0, 1, PLASTER)                    # welcome runner (Gate St line)
    for x0, x1, y0, y1 in ((30.8, 32.0, -42.0, 42.0), (-24.0, 30.8, -42.0, -40.8), (-14.0, 30.8, 40.8, 42.0)):
        mb.rect_z(z, x0, x1, y0, y1, 1, PLASTER)                                   # border bands
    seg = 24 if lod == 0 else 12
    H.annulus_z(mb, FC[0], FC[1], z, 6.6, 8.4, seg, PLASTER)                      # fountain ring
    if lod == 0:
        for y in (TY - 3.0, TY + 2.75):
            mb.rect_z(z + 0.01, -29.9, 32.0, y, y + 0.25, 1, GOLD)
    # eight-point compass star on the runner, Roblox (104, 0)
    sx, sy = L(104.0, 0.0)
    pts = [(sx + (4.2 if i % 2 == 0 else 1.6) * math.cos(math.pi * i / 8), sy + (4.2 if i % 2 == 0 else 1.6) * math.sin(math.pi * i / 8))
           for i in range(16)]
    for i in range(16):
        a, c = pts[i], pts[(i + 1) % 16]
        mb.face([(sx, sy, z + 0.02), (a[0], a[1], z + 0.02), (c[0], c[1], z + 0.02)], K.TERRAZZO if i % 2 else K.MARBLE, None, (0, 0, 1))
    mb.face([(sx + 0.9 * math.cos(2 * math.pi * i / 8), sy + 0.9 * math.sin(2 * math.pi * i / 8), z + 0.03) for i in range(8)],
            GOLD, None, (0, 0, 1))


# =============================================================== Sticky Bun Fountain
BUN_ZC, BUN_R0, BUN_R1, BUN_TURNS, BUN_TUBE = 8.35, 0.45, 2.45, 2.2, 0.68


def spiral(t, r_add=0.0, dy=0.0):
    """Upright cinnamon-bun spiral in the x-z plane (faces north to the spawns and south to the benches)."""
    a = 2 * math.pi * BUN_TURNS * t + math.pi / 2
    r = BUN_R0 + (BUN_R1 - BUN_R0) * t + r_add
    return (FC[0] + r * math.cos(a), FC[1] + dy, BUN_ZC + r * math.sin(a))


def build_fountain(mb, lod):
    cx, cy = FC
    seg = 24 if lod == 0 else 12
    H.cyl_z(mb, cx, cy, 0.0, 1.75, 6.0, seg, PLASTER, st=False)
    H.cyl_z(mb, cx, cy, 1.75, 1.9, 6.35, seg, PLASTER, st=False)
    H.annulus_z(mb, cx, cy, 1.75, 6.0, 6.35, seg, PLASTER, up=False)
    H.annulus_z(mb, cx, cy, 1.9, 5.1, 6.35, seg, PLASTER)
    H.cyl_z(mb, cx, cy, 1.35, 1.9, 5.1, seg, PLASTER, st=False, inward=True)
    mb.face([(cx + 5.1 * math.cos(2 * math.pi * i / seg), cy + 5.1 * math.sin(2 * math.pi * i / seg), 1.35) for i in range(seg)],
            SKY, None, (0, 0, 1))
    H.cyl_z(mb, cx, cy, 0.95, 1.3, 6.08, seg, MINT, st=False)
    if lod == 0:
        H.cyl_z(mb, cx, cy, 0.0, 0.4, 6.3, seg, PLASTER, st=False)
        H.annulus_z(mb, cx, cy, 0.4, 6.0, 6.3, seg, PLASTER)
    ps = 12 if lod == 0 else 8
    H.cyl_z(mb, cx, cy, 1.35, 4.6, 1.5, ps, MINT, r1=1.2, st=False)
    H.cyl_z(mb, cx, cy, 1.35, 1.75, 1.75, ps, GOLD, top=GOLD, st=False)
    H.cyl_z(mb, cx, cy, 4.3, 4.6, 1.38, ps, GOLD, st=False)
    H.cyl_z(mb, cx, cy, 4.6, 5.5, 1.2, ps * 2 if lod == 0 else ps, PLASTER, r1=3.3, st=False)
    H.annulus_z(mb, cx, cy, 4.6, 1.2, 1.38, ps, GOLD, up=False)
    H.annulus_z(mb, cx, cy, 5.5, 3.0, 3.3, ps * 2 if lod == 0 else ps, PLASTER)
    H.cyl_z(mb, cx, cy, 5.35, 5.5, 3.0, ps * 2 if lod == 0 else ps, PLASTER, st=False, inward=True)
    n = ps * 2 if lod == 0 else ps
    mb.face([(cx + 3.0 * math.cos(2 * math.pi * i / n), cy + 3.0 * math.sin(2 * math.pi * i / n), 5.35) for i in range(n)],
            SKY, None, (0, 0, 1))
    # the bun: gold cradle, cinnamon core disc, toasted upright spiral roll, cream icing both faces
    H.cyl_z(mb, cx, cy, 5.35, 5.75, 0.7, 8, GOLD, st=False)
    mb.box(cx - 1.6, cy - 0.9, 5.75, cx + 1.6, cy + 0.9, 6.05, GOLD, "-x+x-y+y+z")
    nd = 16 if lod == 0 else 8
    for yy, s_ in ((-0.3, -1), (0.3, 1)):
        mb.face([(cx + 2.55 * math.cos(2 * math.pi * i / nd), cy + yy, BUN_ZC + 2.55 * math.sin(2 * math.pi * i / nd))
                 for i in range(nd)], COCOA, None, (0, s_, 0))
    npts, sides = (50, 8) if lod == 0 else (18, 5)
    path = [spiral(i / (npts - 1.0)) for i in range(npts)]
    H.tube(mb, path, BUN_TUBE, sides, TOAST, closed=False)
    for p_ in (path[0], path[-1]):
        H.sphere(mb, p_[0], p_[1], p_[2], BUN_TUBE, BUN_TUBE, BUN_TUBE, sides, 4, TOAST, st=False)
    if lod == 0:
        for dy in (-0.55, 0.55):
            icing = [spiral(0.08 + 0.8 * i / 27.0, r_add=0.05, dy=dy) for i in range(28)]
            H.tube(mb, icing, 0.17, 4, CREAM_P, closed=False)
    for k in range(4):                                                  # four arcing streams
        a = math.pi / 4 + k * math.pi / 2
        m = 8 if lod == 0 else 4
        pts = []
        for i in range(m + 1):
            t = i / float(m)
            r = 3.25 + 1.5 * t
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), 5.5 + 0.9 * t - 5.0 * t * t))
        H.tube(mb, pts, 0.14, 4 if lod == 0 else 3, SKY, closed=False)


# =============================================================== assembly
def build_main(lod):
    mb = build_gateway(lod)
    build_paving(mb, lod)
    build_fountain(mb, lod)
    # mint accents use the Paint atlas mint (already embedded for the fountain) instead of the mint stucco
    # maps: 3 fewer embedded textures keeps the FBX under 19 MB and saves a MeshPart.
    mb.faces = [(pts, MINT_P if fam == MINT else fam, uv) for pts, fam, uv in mb.faces]
    return mb


PROP_BUILDERS = {"prop_plaza_lamp": H.p_lamp, "prop_plaza_bench": H.p_bench, "prop_plaza_planter": H.p_planter}


def prop_mb(name, lod):
    return PROP_BUILDERS[name](lod)


def placed_props(lod):
    out = MB()
    cache = {n: prop_mb(n, lod) for n in PROP_BUILDERS}
    for name, X, Z, yaw in PROPS:
        x, y = L(X, Z)
        out.faces += _placed(cache[name], x, y, yaw).faces
    return out


def _placed(mb, x, y, yaw):
    out = MB()
    a = math.radians(yaw)
    out.add(mb, (x, y, PAVE), (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))
    return out


def collision_boxes():
    fx0, fy0 = FC
    return [
        ("PylonN", PX0, TY + PYL[0], 0.0, PX1 + 0.4, TY + PYL[1], PYL_H + 5.0),
        ("PylonS", PX0, TY - PYL[1], 0.0, PX1 + 0.4, TY - PYL[0], PYL_H + 5.0),
        ("FriezeAndSigns", BX, TY - MOUTH, FRIEZE[0], FX + 1.0, TY + MOUTH, FRIEZE[1] + 5.3),
        ("WingN", WING_X[0], TY + WING[0], 0.0, WING_X[1], TY + WING[2], 8.0),
        ("WingS", WING_X[0], TY - WING[2], 0.0, WING_X[1], TY - WING[0], 8.0),
        ("FountainA", fx0 - 6.35, fy0 - 4.4, 0.0, fx0 + 6.35, fy0 + 4.4, 1.9),
        ("FountainB", fx0 - 4.4, fy0 - 6.35, 0.0, fx0 + 4.4, fy0 + 6.35, 1.9),
        ("FountainCore", fx0 - 3.3, fy0 - 3.3, 0.0, fx0 + 3.3, fy0 + 3.3, 12.0),
    ]


def footprints():
    """2D footprints (Roblox x0, x1, z0, z1) of everything that stands up (for the keep-clear check)."""
    out = []
    for name, X, Z, yaw in PROPS:
        sx, _, sz = PROP_PROXY[name]
        if yaw % 180 == 90:
            sx, sz = sz, sx
        out.append(("%s@(%g,%g)" % (name, X, Z), X - sx / 2, X + sx / 2, Z - sz / 2, Z + sz / 2))
    fx, fz = PIVOT[0] + FC[0], PIVOT[2] - FC[1]
    out.append(("fountain", fx - 6.35, fx + 6.35, fz - 6.35, fz + 6.35))
    return out


def checks(main0):
    errs = []
    errs += H.clear_volume("tunnel mouth 24x10.5", (BX + 0.5, TY - MOUTH, 0.25, FX + 10.0, TY + MOUTH, 10.5),
                           collision_boxes(), main0.faces)
    for fname, a0, a1, b0, b1 in footprints():
        for kname, k0, k1, l0, l1 in KEEP:
            if a0 < k1 and a1 > k0 and b0 < l1 and b1 > l0:
                errs.append("%s overlaps %s" % (fname, kname))
    for g, (lo, hi) in H.group_bounds(main0).items():
        if g.startswith("Sign") and hi[0] > 0 or g.startswith("Sign") and lo[0] < FX + SIGN_MAIN["standoff"] - 1e-6:
            errs.append("%s not >= 0.3 proud of the frieze" % g)
    return errs


def to_roblox(x, y, z=0.0, yaw=0.0):
    return dict(position=[round(PIVOT[0] + x, 3), round(PIVOT[1] + z, 3), round(PIVOT[2] - y, 3)], yaw_deg=yaw)


# =============================================================== main
def run_dry():
    m0, m1 = build_main(0), build_main(1)
    print("Hollow Gate Plaza (dry run)")
    print("  main LOD0 %d %s" % (m0.tris(), K.groups_of(m0)))
    print("  main LOD1 %d" % m1.tris())
    print("    gateway %d  fountain %d" % (build_gateway(0).tris(), (lambda b: (build_fountain(b, 0), b.tris())[1])(MB())))
    for n in PROP_BUILDERS:
        print("  %-20s LOD0 %4d LOD1 %4d %s" % (n, prop_mb(n, 0).tris(), prop_mb(n, 1).tris(), K.groups_of(prop_mb(n, 0))))
    p0, p1 = placed_props(0), placed_props(1)
    tot0, tot1 = m0.tris() + p0.tris(), m1.tris() + p1.tris()
    uniq = len(K.groups_of(m0)) + len(PROP_BUILDERS)
    print("  placed scene LOD0 %d LOD1 %d (%.0f%%)  unique MeshParts %d  instances %d  collision %d boxes"
          % (tot0, tot1, 100.0 * tot1 / tot0, uniq, len(K.groups_of(m0)) + len(PROPS), len(collision_boxes())))
    print("  bounds", H.bounds(m0))
    errs = checks(m0)
    if tot0 > BUDGET_PLACED:
        errs.append("placed LOD0 %d > %d" % (tot0, BUDGET_PLACED))
    if uniq > MESHPART_MAX:
        errs.append("unique MeshParts %d > %d" % (uniq, MESHPART_MAX))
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
    errs, rows, paths, objs = [], {}, {}, {}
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
        objs[base] = (c, o0)

    m0, m1 = build_main(0), build_main(1)
    make(NAME, m0, m1, embed=True)
    for n in PROP_BUILDERS:
        make(n, prop_mb(n, 0), prop_mb(n, 1))
    c_col = H.make_collection(NAME + "_Collision")
    cols = H.build_collision(collision_boxes(), NAME, c_col, tex_dir)
    paths["collision"] = os.path.join(folder, NAME + "_Collision.fbx")
    K.export_objects(cols, paths["collision"], embed=False)
    note = "offsets are studs from the plaza pivot (PlazaSafeZone centre at ground, Roblox (114, 0, 30)); Roblox axes"
    H.collision_json(os.path.join(folder, NAME + "_Collision.json"), collision_boxes(), note)

    counts = {n: sum(1 for p in PROPS if p[0] == n) for n in PROP_BUILDERS}
    placed0 = rows[NAME]["tris_lod0"] + sum(rows[n]["tris_lod0"] * counts[n] for n in PROP_BUILDERS)
    placed1 = rows[NAME]["tris_lod1"] + sum(rows[n]["tris_lod1"] * counts[n] for n in PROP_BUILDERS)
    uniq = rows[NAME]["meshparts"] + sum(rows[n]["meshparts"] for n in PROP_BUILDERS)
    if placed0 > BUDGET_PLACED:
        errs.append("placed LOD0 %d > %d" % (placed0, BUDGET_PLACED))
    if uniq > MESHPART_MAX:
        errs.append("unique MeshParts %d > %d" % (uniq, MESHPART_MAX))
    if len(cols) > COLLISION_MAX:
        errs.append("collision %d boxes > %d" % (len(cols), COLLISION_MAX))
    errs += checks(m0)

    entries = H.part_entries(m0, NAME)
    for i, (n, X, Z, yaw) in enumerate(PROPS):
        x, y = L(X, Z)
        entries += H.part_entries(prop_mb(n, 0), n, offset=(x, y, PAVE), yaw=yaw, label="%s_%d" % (n, i + 1))
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), entries, note,
                        model_pivot_roblox=list(PIVOT), yaw_deg=0, lod1=H.part_entries(m1, NAME, "_LOD1"))
    layout = dict(
        pivot=dict(roblox_position=list(PIVOT), note="PlazaSafeZone centre at ground; yaw = CFrame.Angles(0, math.rad(yaw), 0)"),
        main=dict(model=NAME, streaming="Atomic", **to_roblox(0, 0)),
        props=[dict(id="%s_%d" % (n, i + 1), mesh=n, collision_proxy_size=PROP_PROXY[n], **to_roblox(*L(X, Z), PAVE, yaw))
               for i, (n, X, Z, yaw) in enumerate(PROPS)],
        lamp_light=dict(offset_from_prop_pivot=[0, 9.75, 0], light="PointLight Range 16, Brightness 1.2, Color 255,226,170, Shadows false"),
        keep_clear=[dict(what=k[0], roblox_x=[k[1], k[2]], roblox_z=[k[3], k[4]]) for k in KEEP],
        graybox=dict(hide=["BurrowTunnel_tunnel_west Post x2 and Lintel (inside the new pylons/frieze)", "PlazaPaving pad"]
                     + (["BackPlate (the hollow_tunnel interior replaces it)"] if OPEN_BACK else []),
                     keep=["MouthTrigger"] + ([] if OPEN_BACK else ["BackPlate"]) + ["MouthFloor", "TunnelLobby", "SpawnLocations", "TrolleyStop",
                           "RespawnPoint rp_09", "CartSpot / cart", "RangerHQ"]),
        signs=dict(main=dict(meshpart=NAME + "_Sign", text="THE HOLLOW", face="Front (Roblox +X, east, into the plaza)"),
                   sub=dict(meshpart=NAME + "_SignBlade", text="HOLLOW GATE TUNNEL", face="Front (Roblox +X)")),
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)

    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    for k, v in sizes.items():
        if v and v > 19.0:
            errs.append("%s FBX %.1f MB > 19 MB" % (k, v))
    mats = sorted(set(K.GROUP_MAT.get(g, g) for d in rows.values() for g in (n.rsplit("_", 1)[-1] for n in d["parts"])))
    texs = sorted(set(f for m in mats for f in K.TEXSETS[m].values()))
    report = dict(
        name=NAME, assets=rows,
        placed_scene=dict(tris_lod0=placed0, tris_lod1=placed1, lod1_ratio=round(placed1 / float(placed0), 2),
                          unique_meshparts=uniq, meshpart_instances=rows[NAME]["meshparts"] + len(PROPS),
                          prop_counts=counts),
        collision=dict(boxes=len(cols), tris=sum(K.tri_count(o) for o in cols)),
        bounds=H.bounds(m0), keep_clear=[k[0] for k in KEEP],
        placement=dict(pivot="PlazaSafeZone centre at ground", roblox_position=list(PIVOT), yaw_deg=0),
        textures=texs, new_shared_textures=[], fbx_mb=sizes, errors=errs,
    )
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))

    print("")
    print("Hollow Gate Plaza")
    for k, r in rows.items():
        print("  %-24s LOD0 %5d LOD1 %5d MP %d" % (k, r["tris_lod0"], r["tris_lod1"], r["meshparts"]))
    print("  placed LOD0 %d LOD1 %d  unique MeshParts %d  instances %d" % (placed0, placed1, uniq,
                                                                        rows[NAME]["meshparts"] + len(PROPS)))
    print("  FBX MB", sizes)
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        render_previews(out, tex_dir, objs)
    return bool(errs)


def render_previews(out, tex_dir, objs):
    import bpy
    import build_ranger_hq as R
    for n in PROP_BUILDERS:
        for o in objs[n][0].objects:
            o.hide_render = True
    cam, text, stage = H.setup_preview(tex_dir, (-34, 70, -70, 80))
    gb = [("_hedge", -80, -30, 0, -30.6, 90, 16, (0.24, 0.42, 0.22, 1))]
    if not OPEN_BACK:
        gb.append(("_backplate", -31.0, TY - 13, 0, -30.0, TY + 13, 14, (0.08, 0.06, 0.05, 1)))
    for X, Z in ((106, 26), (114, 26), (122, 26), (106, 34)):
        x, y = L(X, Z)
        gb.append(("_spawn", x - 4, y - 4, 0.12, x + 4, y + 4, 0.5, (0.42, 0.78, 0.52, 1)))
    x, y = L(112, 44)
    gb.append(("_trolley", x - 6, y - 4, 0.12, x + 6, y + 4, 0.4, (0.98, 0.8, 0.25, 1)))
    gb.append(("_trolleypole", x + 6.7, y - 0.3, 0, x + 7.3, y + 0.3, 9, (0.15, 0.15, 0.17, 1)))
    x, y = L(100, 64)
    gb.append(("_rp09", x - 3, y - 3, 0.12, x + 3, y + 3, 0.35, (0.47, 0.9, 0.63, 1)))
    x, y = L(138, 28)
    gb.append(("_cart", x - 2, y - 4, 0.4, x + 2, y + 4, 4.4, (0.95, 0.62, 0.3, 1)))
    for name, x0, y0, z0, x1, y1, z1, col in gb:
        H.preview_box(stage, name, x0, y0, z0, x1, y1, z1, col)

    def inst(obj, x, y, yaw):
        o = bpy.data.objects.new(obj.name + "_inst", obj.data)
        o.location = (x, y, PAVE)
        o.rotation_euler = (0, 0, math.radians(yaw))
        stage.objects.link(o)
    for n, X, Z, yaw in PROPS:
        x, y = L(X, Z)
        for o in objs[n][1].values():
            inst(o, x, y, yaw)
    rx, ry = L(R.PIVOT[0], R.PIVOT[2])
    for mbr in (R.build_exterior(0), R.build_interior(0)):
        for o in K.build_objects(mbr, "_prev_ranger", stage, tex_dir).values():
            o.location = (rx, ry, PAVE)
    text("RANGER STATION", (rx - R.HX - R.SIGN["standoff"] - R.SIGN["depth"] - 0.07, ry, PAVE + R.SIGN["z"] + R.SIGN["h"] / 2),
         (math.radians(90), 0, -math.pi / 2), 1.05, color=(0.06, 0.2, 0.42, 1))
    fx = FX + SIGN_MAIN["standoff"] + SIGN_MAIN["depth"] + 0.07
    text("THE HOLLOW", (fx, TY, SIGN_MAIN["z"] + SIGN_MAIN["h"] / 2), (math.radians(90), 0, math.pi / 2), 2.7)
    fx = FX + SIGN_SUB["standoff"] + SIGN_SUB["depth"] + 0.07
    text("HOLLOW GATE TUNNEL", (fx, TY, SIGN_SUB["z"] + SIGN_SUB["h"] / 2), (math.radians(90), 0, math.pi / 2), 1.15)
    prev = os.path.join(out, "previews")
    os.makedirs(prev, exist_ok=True)
    H.render_view(cam, (86, -96, 78), (-4, 4, 2), 28, os.path.join(prev, "building_hollow_gate_plaza.png"))
    H.render_view(cam, (22, 22, 5.5), (-24, TY, 12.5), 22, os.path.join(prev, "building_hollow_gate_plaza_street.png"))
    H.render_view(cam, (-28.6, TY + 4.0, 5.0), (12, 8, 4.0), 16, os.path.join(prev, "building_hollow_gate_plaza_interior.png"))
    H.render_view(cam, (12, -10, 7.0), (0, -28, 7.0), 28, os.path.join(prev, "building_hollow_gate_plaza_fountain.png"))
    print("  previews written to", prev)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build the Hollow Gate Plaza dressing.")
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
