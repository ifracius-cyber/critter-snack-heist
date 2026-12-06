"""The Hollow dressing kit: everything visible in The Hollow that is not a den piece, all new desert-themed
Blender meshes (owner rule: no Roblox part builds, no reused Crumbton props). Same pipeline as the den kit
(build_den_settlement.py): shared Hollow tiling maps (sand, wind-worn sandstone, adobe), the Desert atlas, the
HollowScrub alpha atlas (leaf / grass / flower cards) and one new HollowProps atlas.

    blender --background --factory-startup --python build_hollow_dressing.py -- --out <dir>
    python build_hollow_dressing.py --dry-run        (tri counts, budgets; no Blender)

Flags (after --): --no-previews  --no-fail  --regen-textures  --cliffs-v2 (v2 cliffs/mesas only, see run_cliffs_v2)

Conventions: 1 unit = 1 stud, Z up, origin bottom centre, front = Blender -Y (Roblox +Z at yaw 0); exceptions:
    hd_cliff_*      map-edge walls, front (play side) = Blender -Y, back line at local y +1 (Roblox z -1).
                    straight: x -16..16, tile every 32 studs along local X (profiles match at both ends).
                    corner: inner (concave) 90 deg turn; pivot = arc centre; joins a straight piece whose pivot is
                    (16, 19) at yaw 0 (start, along -X) and (-19, -16) at yaw 90 (end). end: x -16..0 joins a
                    straight piece's -X end at its own x 0 (pivot (-16, 0) relative to the straight pivot), tapers out.
    hd_lantern_hanging / hd_wind_chime: pivot = hook point at the top (hang from a beam / bracket).
Text plates (signposts): boards are blank; _Layout.json lists each board's plate centre/size/face so Studio puts the
text on invisible SurfaceGui plates ~0.05 proud of both faces, like the Crumbton signs.

Outputs (<out>/hollow_dressing/): <asset>.fbx + _LOD1.fbx, hollow_dressing_PartCentres.json, _Collision.json,
_Layout.json, hollow_dressing_report.json, hollow_dressing.blend, textures/hollow_props_*.png;
preview <out>/previews/hollow_dressing.png (+ hollow_dressing_scene.png).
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
from build_building_kit import MB  # noqa: E402
from build_den_settlement import (SAND, STONE, BULB, D, blob, stone, ttube, log, leaf, rib_column, lumpf, waves,  # noqa: E402
                                  _card_pair, placed, rope, stake, crate, grid_sheet, _sheet_normal)

NAME = "hollow_dressing"
PROPS = "HollowProps"
PROPS_REGIONS = ["cookie", "honey", "gingham", "sugar", "candy", "burlap", "wood_bleached", "paint_red",
                 "paint_blue", "brass", "sign_blank", "bark", "pad", "barrel", "ocotillo", "iron_dark"]
PROPS_TEX = {"Color": "hollow_props_Color.png", "Normal": "hollow_props_Normal.png",
             "Roughness": "hollow_props_Roughness.png", "Metalness": "hollow_props_Metalness.png"}
K.ATLASES[PROPS] = PROPS_REGIONS
K.TEXSETS[PROPS] = dict(PROPS_TEX)
K.GROUP_MAT.update({"SignBoard": PROPS})


def PR(region, group=PROPS):
    assert region in PROPS_REGIONS, region
    return "%s/%s" % (group, region)


SC = lambda r: "HollowScrub/" + r  # noqa: E731
WOOD_G, WOOD_W, ROPE, RUST = D("wood_weathered"), D("wood_warm"), D("rope"), D("metal_rust")
BLEACH, BARK, IRON = PR("wood_bleached"), PR("bark"), PR("iron_dark")


# =============================================================== helpers
def xform(mb, yaw=0.0, tilt=0.0, roll=0.0, origin=(0, 0, 0)):
    """Rotate a builder about X (tilt), then Y (roll), then Z (yaw), degrees; then translate."""
    out = MB()
    ct, st_ = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for pts, fam, uv in mb.faces:
        new = []
        for x, y, z in pts:
            y, z = y * ct - z * st_, y * st_ + z * ct
            x, z = x * cr + z * sr, -x * sr + z * cr
            x, y = x * cy - y * sy, x * sy + y * cy
            new.append((x + origin[0], y + origin[1], z + origin[2]))
        out.faces.append((new, fam, uv))
    return out


def lathe(b, cx, cy, prof, seg, fam, cap=True, st=True):
    """Surface of revolution from [(z, r)] bottom -> top; cap closes the top if the last r > 0."""
    n = len(prof)
    for j in range(n - 1):
        (za, ra), (zb, rb) = prof[j], prof[j + 1]
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            pts = [(cx + ra * math.cos(a0), cy + ra * math.sin(a0), za), (cx + ra * math.cos(a1), cy + ra * math.sin(a1), za),
                   (cx + rb * math.cos(a1), cy + rb * math.sin(a1), zb), (cx + rb * math.cos(a0), cy + rb * math.sin(a0), zb)]
            am = (a0 + a1) / 2
            dz = zb - za
            nz = (ra - rb) / dz if abs(dz) > 1e-6 else (1.0 if rb < ra else -1.0)
            want = (math.cos(am), math.sin(am), nz) if abs(dz) > 1e-6 else (0, 0, 1 if rb < ra else -1)
            uv = ("st", [(i / seg, j / (n - 1.0)), ((i + 1) / seg, j / (n - 1.0)), ((i + 1) / seg, (j + 1) / (n - 1.0)),
                         (i / seg, (j + 1) / (n - 1.0))]) if st else None
            if rb < 1e-6:
                b.face(pts[:3], fam, ("st", uv[1][:3]) if uv else None, want)
            elif ra < 1e-6:
                b.face([pts[0], pts[2], pts[3]], fam, ("st", [uv[1][0], uv[1][2], uv[1][3]]) if uv else None, want)
            else:
                b.face(pts, fam, uv, want)
    if cap and prof[-1][1] > 1e-6:
        z, r = prof[-1]
        b.face([(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)],
               fam, None, (0, 0, 1))


def disc(b, p0, p1, r, sides, side_fam, cap_fam):
    """Thick disc / short cylinder from p0 to p1 (any axis) with capped faces of cap_fam."""
    ttube(b, [p0, p1], [r, r], sides, side_fam)
    sub = MB()
    S.ttube_cap_start(sub, p0, p1, r, sides, cap_fam)
    S.ttube_cap_start(sub, p1, p0, r, sides, cap_fam)
    b.faces += sub.faces


def card_patch(b, rng, n, half, h, regs, lod, scale=(0.8, 1.2), z0=0.0):
    """Upright crossed alpha cards scattered over a (2 half) square, bottoms at z0."""
    for k in range(n if lod == 0 else max(3, n // 2)):
        x, y = rng.uniform(-half, half), rng.uniform(-half, half)
        sc = rng.uniform(*scale)
        a = rng.uniform(0, math.pi)
        _card_pair(b, (x, y, z0 + h * sc / 2), (math.cos(a), math.sin(a), 0.0), h * sc * 0.55, h * sc / 2,
                   SC(regs[k % len(regs)]), rng, single=(lod != 0))


# =============================================================== map edges
CL, CH = 32.0, 24.0                         # cliff tile length, height


def _cliff_depth(u, v, seed):
    """Depth (studs toward the play side) of the cliff face at along-coordinate u (period 1) and height v."""
    r = random.Random(seed)
    amps = [(k, r.uniform(0.2, 0.6) / k, r.uniform(0, 6.28), r.uniform(0.5, 2.0)) for k in range(1, 6)]
    n = sum(a * math.sin(2 * math.pi * k * u + ph + fv * v * 3.0) for k, a, ph, fv in amps)
    z = v * CH
    t = z / CH * 6.0 + 0.35 * math.sin(2 * math.pi * u + 1.0) + 0.25 * math.sin(z * 0.9)
    f = t - math.floor(t)
    bands = [0.9, 0.4, 1.0, 0.6, 0.8, 0.5, 0.9, 0.7]
    ledge = -1.3 * bands[int(math.floor(t)) % 8] * f ** 2.5
    talus = 2.6 * (1.0 - v) ** 3
    return 3.4 + talus + ledge + 1.1 * n - 0.6 * v


def _cliff_top(u, seed):
    r = random.Random(seed + 9)
    return CH + sum(r.uniform(0.3, 1.0) / k * math.sin(2 * math.pi * k * u + r.uniform(0, 6.28)) for k in range(1, 4))


def cliff_surface(b, place, u0, u1, nu, nv, seed, taper=None, caps=(True, True)):
    """Generic cliff: place(uu, depth, z) -> (x, y, z) world; uu = along-coordinate in tile units (period 1)."""
    grid = []
    for j in range(nv + 1):
        v = j / float(nv)
        row = []
        for i in range(nu + 1):
            uu = u0 + (u1 - u0) * i / nu
            tp = taper(i / float(nu)) if taper else 1.0
            zt = _cliff_top(uu, seed) * tp
            z = v * zt
            d = _cliff_depth(uu, v, seed) * (0.35 + 0.65 * tp)
            row.append(place(uu, d, z))
        grid.append(row)
    for j in range(nv):
        for i in range(nu):
            q = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            back = place(u0 + (u1 - u0) * (i + 0.5) / nu, -6.0, q[0][2])
            mid = [(q[0][k] + q[2][k]) / 2 for k in range(3)]
            b.face(q, STONE, None, (mid[0] - back[0], mid[1] - back[1], 0.2))
    # top: from the front top edge back to the back line (depth -1), slightly rounded
    for i in range(nu):
        cols = []
        for i2 in (i, i + 1):
            uu = u0 + (u1 - u0) * i2 / nu
            tp = taper(i2 / float(nu)) if taper else 1.0
            zt = _cliff_top(uu, seed) * tp
            d0 = _cliff_depth(uu, 1.0, seed) * (0.35 + 0.65 * tp)
            cols.append([place(uu, d0 + (-1.0 - d0) * t, zt + 0.8 * tp * math.sin(math.pi * t)) for t in (0.0, 0.35, 0.7, 1.0)])
        for k in range(3):
            b.face([cols[0][k], cols[1][k], cols[1][k + 1], cols[0][k + 1]], STONE, None, (0, 0, 1))
    for end, iu in ((0, 0), (1, nu)):
        if not caps[end]:
            continue
        front = [grid[j][iu] for j in range(nv + 1)]
        uu = u0 + (u1 - u0) * iu / nu
        tp = taper(iu / float(nu)) if taper else 1.0
        zt = _cliff_top(uu, seed) * tp
        poly = front + [place(uu, -1.0, zt), place(uu, -1.0, 0.0)]
        a = place(uu, 0.0, 0.0)
        bb = place(uu + 0.01 * (1 if end else -1), 0.0, 0.0)
        b.face(poly, STONE, None, (bb[0] - a[0], bb[1] - a[1], 0.0))


def hd_cliff_straight(lod):
    """Map-edge cliff wall, 32 x 24 x ~7: wind-worn uneven strata, undercut ledges, talus flare. Tiles along X."""
    b = MB()
    cliff_surface(b, lambda uu, d, z: (-CL / 2 + CL * uu, -d, z), 0.0, 1.0, 22 if lod == 0 else 10, 14 if lod == 0 else 6, 301)
    _talus(b, [(-9.0, -6.5), (4.0, -6.8), (12.5, -6.2)], 302, lod)
    return b


def hd_cliff_corner(lod):
    """Inner (concave) 90-degree corner, back radius 20 around the pivot; arc from +Y (along -X) to -X."""
    b = MB()
    Rb = 20.0

    def place(uu, d, z):
        th = math.pi / 2 + (math.pi / 2) * uu
        r = Rb - 1.0 - d
        return (r * math.cos(th), r * math.sin(th), z)
    cliff_surface(b, place, 0.0, 1.0, 20 if lod == 0 else 9, 14 if lod == 0 else 6, 301)
    _talus(b, [(-9.0, 9.5), (-5.0, 12.5)], 303, lod)
    return b


def hd_cliff_end(lod):
    """End section 16 long (x -16..0): its x 0 joins a straight piece's -X end (same profile), then it steps down to a
    rubble slope at x -16."""
    b = MB()
    cliff_surface(b, lambda uu, d, z: (-CL * (1.0 - uu), -d, z), 1.0, 0.5, 12 if lod == 0 else 6, 12 if lod == 0 else 5, 301,
                  taper=lambda t: max(0.08, 1.0 - t ** 1.6 * 0.95), caps=(False, True))
    _talus(b, [(-13.0, -3.5), (-8.0, -5.5)], 304, lod)
    return b


def _talus(b, spots, seed, lod):
    rng = random.Random(seed)
    for x, y in spots:
        r = (rng.uniform(1.2, 2.0), rng.uniform(1.0, 1.6), rng.uniform(0.9, 1.4))
        stone(b, (x, y, 0.0), r, 9 if lod == 0 else 6, 8 if lod == 0 else 4, rng.randrange(1000), bands=1.5, amp=0.1, chips=2)


def mesa(lod, r, seed, top_frac, shear):
    b = MB()
    seg, rings = (30, 28) if lod == 0 else (14, 12)
    stone(b, (0.0, 0.0, 0.0), r, seg, rings, seed, bands=r[2] / 2.2, amp=0.14, chips=5, shear=shear, top=r[2] * top_frac,
          lump=0.13)
    rng = random.Random(seed + 1)
    for k in range(4 if lod == 0 else 2):
        a = rng.uniform(0, 2 * math.pi)
        rr = (rng.uniform(1.0, 2.2) * r[0] / 10.0 + 0.6, rng.uniform(0.9, 1.8) * r[1] / 10.0 + 0.5, rng.uniform(0.7, 1.4) * r[2] / 10.0 + 0.4)
        stone(b, (r[0] * 0.98 * math.cos(a), r[1] * 0.98 * math.sin(a), 0.0), rr, 8 if lod == 0 else 5, 8 if lod == 0 else 4,
              seed + 10 + k, bands=1.5, amp=0.1, chips=2)
    return b


def hd_mesa_s(lod):
    """Small mesa ~16 x 12 x 8, flat cap, undercut strata, talus."""
    return mesa(lod, (8.0, 6.0, 10.0), 311, 0.8, (1.0, 0.4))


def hd_mesa_m(lod):
    """Medium mesa ~28 x 22 x 14."""
    return mesa(lod, (14.0, 11.0, 17.0), 321, 0.82, (-1.6, 0.8))


def hd_mesa_l(lod):
    """Large backdrop mesa ~44 x 34 x 22."""
    return mesa(lod, (22.0, 17.0, 27.0), 331, 0.8, (2.4, -1.0))


def hd_canyon_arch(lod):
    """Natural sandstone arch, ~26 wide x 18 high, opening ~9.5 wide x ~10 high (walk-through along local Y)."""
    b = MB()
    for s_, sd in ((-1, 341), (1, 342)):
        stone(b, (s_ * 8.5, 0.0, 0.0), (3.4, 3.0, 10.5), 14 if lod == 0 else 8, 18 if lod == 0 else 8, sd, bands=4.5,
              amp=0.13, chips=3, shear=(s_ * -0.8, 0.3), lump=0.15)
    n = 7 if lod == 0 else 5
    for k in range(n):
        a = math.pi * k / (n - 1)
        x, z = 8.3 * math.cos(a), 10.0 + 6.0 * math.sin(a)
        stone(b, (x, 0.0, z), (3.1, 2.7, 2.6), 12 if lod == 0 else 7, 10 if lod == 0 else 6, 343 + k, bands=1.6, amp=0.1,
              chips=2, zclip=None, lump=0.14)
    return b


def dune(lod, rx, ry, hgt, seed, skew=0.35):
    b = MB()
    w = waves(seed, 5)
    nseg, nr = (28, 7) if lod == 0 else (14, 4)

    def pt(i, k):
        th = 2 * math.pi * i / nseg
        t = k / float(nr)
        rb = 1.0 + 0.14 * lumpf(w, (math.cos(th), math.sin(th), 0.2))
        x, y = rx * rb * t * math.cos(th), ry * rb * t * math.sin(th)
        h = hgt * (1 - t * t) ** 2 * (1.0 + skew * t * math.cos(th)) if k < nr else 0.0
        return (x, y, max(0.0, h))
    for k in range(nr):
        for i in range(nseg):
            a, c = pt(i, k), pt(i + 1, k)
            d, e = pt(i + 1, k + 1), pt(i, k + 1)
            if k == 0:
                b.face([a, d, e], SAND, None, (0, 0, 1))
            else:
                b.face([a, c, d, e], SAND, None, (0, 0, 1))
    return b


def hd_dune_a(lod):
    """Soft dune mound ~30 x 20 x 4, gentle windward side, steeper lee (+X); edges flush with the ground."""
    return dune(lod, 15.0, 10.0, 4.0, 351, 0.35)


def hd_dune_b(lod):
    """Low dune mound ~20 x 14 x 2.4."""
    return dune(lod, 10.0, 7.0, 2.4, 352, 0.25)


def hd_dune_c(lod):
    """Rounded hummock ~12 x 12 x 1.8 (between paths, around plant clusters)."""
    return dune(lod, 6.0, 6.0, 1.8, 353, 0.15)


def hd_sand_drift(lod):
    """Long wind-blown sand drift ~40 x 10 x 1.2, tapering to nothing (blends into flat ground / over paths)."""
    b = MB()
    nu, nv = (16, 4) if lod == 0 else (8, 2)
    w = waves(354, 5)
    for i in range(nu):
        for j in range(nv):
            q = []
            for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                u, v = ii / float(nu), jj / float(nv)
                x = -20 + 40 * u
                half = 5.0 * math.sin(math.pi * u) ** 0.7 * (1 + 0.2 * lumpf(w, (u, 0.3, 0.1)))
                y = -half + 2 * half * v + 1.5 * math.sin(u * 3.0)
                h = 1.2 * math.sin(math.pi * u) ** 1.5 * math.sin(math.pi * v) ** 1.2
                q.append((x, y, h))
            b.face(q, SAND, None, (0, 0, 1))
    return b


# =============================================================== plants
def hd_dead_tree(lod):
    """Bleached dead tree ~9 tall: gnarled trunk, forked bare branches, root flares."""
    b = MB()
    rng = random.Random(401)
    sides = 6 if lod == 0 else 4
    trunk = [(0, 0, 0), (0.3, 0.1, 2.0), (-0.2, 0.3, 4.0), (0.4, -0.1, 5.6)]
    ttube(b, trunk, [0.6, 0.45, 0.36, 0.3], sides, BLEACH)
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.4
        ttube(b, [(0.15 * math.cos(a), 0.15 * math.sin(a), 0.6), (1.1 * math.cos(a), 1.1 * math.sin(a), 0.05)], [0.32, 0.12], 4, BLEACH)
    for k in range(5 if lod == 0 else 3):
        t = rng.uniform(0.45, 0.95)
        i = min(int(t * 3), 2)
        f = t * 3 - i
        p0 = [trunk[i][j] + (trunk[i + 1][j] - trunk[i][j]) * f for j in range(3)]
        a = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(2.2, 3.6)
        p1 = (p0[0] + L * 0.6 * math.cos(a), p0[1] + L * 0.6 * math.sin(a), p0[2] + L * 0.55)
        p2 = (p1[0] + L * 0.45 * math.cos(a + 0.4), p1[1] + L * 0.45 * math.sin(a + 0.4), p1[2] + L * 0.25)
        ttube(b, [tuple(p0), p1, p2], [0.22, 0.13, 0.04], 4 if lod == 0 else 3, BLEACH)
        if lod == 0:
            for q in (p1, p2):
                aa = a + rng.uniform(-1.3, 1.3)
                ttube(b, [q, (q[0] + 1.1 * math.cos(aa), q[1] + 1.1 * math.sin(aa), q[2] + rng.uniform(0.3, 0.9))], [0.08, 0.02], 3, BLEACH)
    ttube(b, [trunk[-1], (0.9, -0.4, 7.2), (1.3, -0.3, 8.6)], [0.26, 0.14, 0.04], 4, BLEACH)
    return b


def hd_desert_willow(lod):
    """Desert willow ~9 tall: leaning multi-stem trunk, airy crown of narrow-leaf cards with pink blossoms."""
    b = MB()
    rng = random.Random(411)
    tips = []
    for k in range(3 if lod == 0 else 2):
        a = 2 * math.pi * k / 3 + 0.5
        pts = [(0.2 * math.cos(a), 0.2 * math.sin(a), 0.0), (0.8 * math.cos(a), 0.6 * math.sin(a), 2.6),
               (1.6 * math.cos(a), 1.3 * math.sin(a), 4.8), (2.0 * math.cos(a + 0.3), 1.8 * math.sin(a + 0.3), 6.4)]
        ttube(b, pts, [0.32, 0.25, 0.17, 0.08], 5 if lod == 0 else 4, BARK)
        tips.append(pts[-1])
        if lod == 0:
            for q in pts[2:]:
                aa = a + rng.uniform(-1.2, 1.2)
                e = (q[0] + 1.8 * math.cos(aa), q[1] + 1.8 * math.sin(aa), q[2] + 1.2)
                ttube(b, [q, e], [0.08, 0.03], 3, BARK)
                tips.append(e)
    w = waves(412, 5)
    for k in range(64 if lod == 0 else 28):
        phi = rng.uniform(0, 2 * math.pi)
        ct = rng.uniform(-0.35, 1.0)
        d = (math.cos(phi) * math.sqrt(1 - ct * ct), math.sin(phi) * math.sqrt(1 - ct * ct), ct)
        rr = rng.uniform(0.5, 1.0) * (1 + 0.25 * lumpf(w, d))
        p = (0.6 + d[0] * 4.2 * rr, 0.3 + d[1] * 3.8 * rr, 6.6 + d[2] * 2.4 * rr)
        sc = rng.uniform(0.85, 1.25)
        _card_pair(b, p, d, 0.85 * sc, 0.75 * sc, SC("willow" if k % 4 else "olive_b"), rng, single=(lod != 0))
    return b


def hd_ocotillo(lod):
    """Ocotillo ~8 tall: fountain of thin spiny whip stems with tiny leaf clusters and red-orange flower tips."""
    b = MB()
    rng = random.Random(421)
    n = 13 if lod == 0 else 7
    for k in range(n):
        a = 2 * math.pi * k / n + rng.uniform(-0.2, 0.2)
        L = rng.uniform(6.0, 8.5)
        lean = rng.uniform(0.18, 0.4)
        m = 4 if lod == 0 else 3
        pts = [(0.15 * math.cos(a), 0.15 * math.sin(a), 0.0)]
        for i in range(1, m + 1):
            t = i / float(m)
            pts.append((math.cos(a) * L * lean * t ** 1.2, math.sin(a) * L * lean * t ** 1.2, L * t))
        ttube(b, pts, [0.1 - 0.07 * i / m for i in range(m + 1)], 3, PR("ocotillo"))
        tip = pts[-1]
        H.octa(b, tip[0], tip[1], tip[2] + 0.25, 0.12, 0.12, 0.42, D("flower_pink"))
        if lod == 0 and k % 2 == 0:
            q = pts[2]
            _card_pair(b, (q[0], q[1], q[2]), (math.cos(a), math.sin(a), 0.2), 0.32, 0.4, SC("olive_a"), rng)
    blob(b, (0, 0, 0), (0.6, 0.6, 0.35), 8, 4, D("dry_brush"), 422, lump=0.2, zclip=0.0)
    return b


def hd_prickly_pear(lod):
    """Prickly pear clump ~4 x 3 x 3.4: branching flat pads with areole dots and magenta fruit."""
    b = MB()
    pads = [((0.0, 0.0, 1.0), 0, 0, 1.0), ((0.9, 0.1, 1.1), 40, -10, 0.95), ((-0.9, -0.2, 0.95), -35, 8, 0.9),
            ((0.25, 0.0, 2.6), 10, 5, 0.85), ((1.6, 0.3, 2.4), 55, -20, 0.8), ((-1.5, -0.3, 2.3), -60, 15, 0.8),
            ((0.7, 0.1, 3.7), 25, -8, 0.7), ((-0.6, -0.2, 3.5), -25, 10, 0.7)]
    if lod:
        pads = pads[:5]
    for k, (c, roll, yaw, sc) in enumerate(pads):
        sub = MB()
        blob(sub, (0, 0, 0), (0.95 * sc, 0.2 * sc, 1.15 * sc), 9 if lod == 0 else 6, 6 if lod == 0 else 4, PR("pad"), 431 + k,
             lump=0.06, zclip=None)
        b.faces += xform(sub, yaw=yaw + 90 * (k % 2) * 0.3, roll=roll, origin=c).faces
    if lod == 0:
        for x, y, z in ((0.35, 0.05, 4.45), (-0.2, 0.0, 4.3), (1.85, 0.3, 3.15), (-1.85, -0.3, 3.05)):
            H.octa(b, x, y, z, 0.2, 0.2, 0.26, D("flower_pink"))
    return b


def hd_barrel_cactus(lod):
    """Barrel cactus pair (big + small) with red spine rows and a yellow flower crown. ~3 x 2 x 2.6."""
    b = MB()
    for (x, y, r, h), dome in (((0.0, 0.0, 1.0, 1.7), 3), ((1.4, -0.5, 0.6, 0.9), 2)):
        rib_column(b, x, y, 0.0, h, r, 12 if lod == 0 else 8, 3 if lod == 0 else 1, PR("barrel"), dome=dome if lod == 0 else 2)
    for k in range(6 if lod == 0 else 3):
        a = 2 * math.pi * k / 6
        H.octa(b, 0.35 * math.cos(a), 0.35 * math.sin(a), 2.55, 0.18, 0.18, 0.14, PR("honey"))
    return b


def flower_patch(lod, seed, reg):
    b = MB()
    rng = random.Random(seed)
    card_patch(b, rng, 10, 1.8, 1.3, [reg, "grass_dry", reg], lod)
    return b


def hd_wildflowers_a(lod):
    """Desert wildflower patch ~4 x 4, marigold yellow / poppy orange (alpha cards)."""
    return flower_patch(lod, 441, "flower_a")


def hd_wildflowers_b(lod):
    """Desert wildflower patch ~4 x 4, verbena purple / penstemon pink (alpha cards)."""
    return flower_patch(lod, 442, "flower_b")


def hd_grass_tuft(lod):
    """Dry grass tuft d ~2, h ~1.6 (alpha cards, radial)."""
    b = MB()
    rng = random.Random(451)
    for k in range(5 if lod == 0 else 3):
        a = math.pi * k / 5
        p = (0.25 * math.cos(a * 2), 0.25 * math.sin(a * 2), 0.75)
        _card_pair(b, p, (math.cos(a), math.sin(a), 0.0), 0.95, 0.8, SC("grass_dry"), rng, single=True)
    return b


# =============================================================== props
def hd_driftwood(lod):
    """Bleached driftwood log ~7 long lying on the sand, twisted, with snapped branch stubs and a root knot."""
    b = MB()
    path = [(-3.4, 0.0, 0.4), (-1.5, 0.3, 0.42), (0.4, -0.1, 0.38), (2.2, 0.2, 0.33), (3.5, 0.5, 0.28)]
    ttube(b, path, [0.42, 0.4, 0.36, 0.3, 0.2], 7 if lod == 0 else 5, BLEACH, cap=True)
    S.ttube_cap_start(b, path[0], path[1], 0.42, 7 if lod == 0 else 5, BLEACH)
    blob(b, (-3.6, 0.0, 0.0), (0.9, 0.8, 0.9), 8 if lod == 0 else 6, 6 if lod == 0 else 4, BLEACH, 461, lump=0.35, zclip=0.0)
    for x, a, l in ((-0.8, 1.2, 1.2), (1.2, -1.0, 0.9), (2.6, 0.9, 0.7)):
        ttube(b, [(x, 0.0, 0.5), (x + 0.4, l * math.sin(a), 0.5 + l * 0.6)], [0.14, 0.05], 4, BLEACH)
    return b


def hd_log_pile(lod):
    """Three bleached logs stacked (two below, one on top), ~6 x 3 x 2."""
    b = MB()
    for y, z, r in ((-0.6, 0.55, 0.55), (0.6, 0.5, 0.5), (0.0, 1.45, 0.48)):
        disc(b, (-3.0, y, z), (3.0, y, z), r, 8 if lod == 0 else 5, BARK, BLEACH)
    return b


def wheel(b, c, r, lod):
    m, sp = (16, 10) if lod == 0 else (10, 6)
    ring = [(c[0] + r * math.cos(2 * math.pi * i / m), c[1], c[2] + r * math.sin(2 * math.pi * i / m)) for i in range(m)]
    H.tube(b, ring, 0.12, 4 if lod == 0 else 3, PR("paint_red"))
    disc(b, (c[0], c[1] - 0.25, c[2]), (c[0], c[1] + 0.25, c[2]), 0.28, 6, IRON, IRON)
    for k in range(sp):
        a = 2 * math.pi * k / sp
        ttube(b, [(c[0] + 0.2 * math.cos(a), c[1], c[2] + 0.2 * math.sin(a)), (c[0] + r * math.cos(a), c[1], c[2] + r * math.sin(a))],
              [0.06, 0.05], 3, BLEACH)


def hd_wagon(lod):
    """Sun-faded wooden cart/wagon ~9 x 5 x 5.6: plank bed with faded paint, four spoked wheels, shafts on the
    ground, canvas hoop cover."""
    b = MB()
    zb = 2.0
    b.box(-3.6, -1.7, zb, 3.6, 1.7, zb + 0.25, PR("paint_blue"), "-x+x-y+y+z-z")
    for y0, y1 in ((-1.85, -1.7), (1.7, 1.85)):
        b.box(-3.6, y0, zb, 3.6, y1, zb + 1.1, PR("paint_red"), "-x+x-y+y+z-z")
    for x0, x1 in ((-3.75, -3.6), (3.6, 3.75)):
        b.box(x0, -1.85, zb, x1, 1.85, zb + 1.0, PR("paint_red"), "-x+x-y+y+z-z")
    b.box(2.6, -1.6, zb + 1.1, 3.4, 1.6, zb + 1.35, BLEACH, "-x+x-y+y+z-z")                 # seat
    for x in (-2.4, 2.4):
        ttube(b, [(x, -2.3, 1.45), (x, 2.3, 1.45)], [0.12, 0.12], 5, IRON)
        for y in (-2.25, 2.25):
            wheel(b, (x, y, 1.45), 1.4 if x < 0 else 1.25, lod)
    for y in (-0.7, 0.7):
        ttube(b, [(3.6, y, zb + 0.1), (6.0, y * 0.8, 1.0), (8.0, y * 0.6, 0.12)], [0.09, 0.08, 0.07], 4, BLEACH)
    nh = 3 if lod == 0 else 2
    hoops = [-3.0 + 5.0 * k / (nh - 1) for k in range(nh)]
    for x in hoops:
        pts = [(x, 1.75 * math.cos(math.pi * t / 8.0), zb + 1.1 + 1.9 * math.sin(math.pi * t / 8.0)) for t in range(9)]
        ttube(b, pts, [0.05] * 9, 3, BLEACH)

    def cover(u, v):
        x = -3.3 + 5.6 * u
        a = math.pi * v
        return (x, 1.8 * math.cos(a), zb + 1.1 + 1.95 * math.sin(a) - 0.12 * math.sin(math.pi * u * (nh - 1)) ** 2)
    grid_sheet(b, cover, 4 if lod == 0 else 2, 6 if lod == 0 else 3, D("tarp_sand"), lambda u, v: _cover_n(u, v), thick=0.05)
    return b


def _cover_n(u, v):
    a = math.pi * v
    return (0.0, math.cos(a), math.sin(a))


BW_Z = 1.0


def _planks(b, x0, x1, y0, y1, along_x, n, lod):
    for k in range(n):
        if along_x:
            ya, yb = y0 + (y1 - y0) * k / n + 0.04, y0 + (y1 - y0) * (k + 1) / n - 0.04
            b.box(x0, ya, BW_Z - 0.18, x1, yb, BW_Z, WOOD_G, "-x+x-y+y+z")
        else:
            xa, xb = x0 + (x1 - x0) * k / n + 0.04, x0 + (x1 - x0) * (k + 1) / n - 0.04
            b.box(xa, y0, BW_Z - 0.18, xb, y1, BW_Z, WOOD_G, "-x+x-y+y+z")


def _posts(b, xs, ys, lod):
    for x in xs:
        for y in ys:
            b.box(x - 0.17, y - 0.17, 0.0, x + 0.17, y + 0.17, BW_Z - 0.45, WOOD_W, "-x+x-y+y")


def hd_boardwalk_straight(lod):
    """Boardwalk 8 long (X) x 4 wide, deck top 1.0; planks across, two stringers, four posts. Tiles every 8 along X."""
    b = MB()
    _planks(b, -4.0, 4.0, -2.0, 2.0, False, 8 if lod == 0 else 4, lod)
    for y in (-1.5, 1.5):
        b.box(-4.0, y - 0.15, BW_Z - 0.45, 4.0, y + 0.15, BW_Z - 0.18, WOOD_W, "-y+y-z")
    _posts(b, (-3.5, 3.5), (-1.5, 1.5), lod)
    return b


def hd_boardwalk_corner(lod):
    """4 x 4 boardwalk junction (corner / T / cross): planks along X so straights join on any side; 4 posts."""
    b = MB()
    _planks(b, -2.0, 2.0, -2.0, 2.0, True, 4, lod)
    for x in (-1.5, 1.5):
        b.box(x - 0.15, -2.0, BW_Z - 0.45, x + 0.15, 2.0, BW_Z - 0.18, WOOD_W, "-x+x-z")
    _posts(b, (-1.5, 1.5), (-1.5, 1.5), lod)
    return b


def hd_boardwalk_steps(lod):
    """Steps from the sand up to the deck (1.0): 4 wide, 3 deep, treads rising toward +Y; the top joins a
    boardwalk end at local y +1.5."""
    b = MB()
    for k, (y0, z) in enumerate(((-1.5, 0.33), (-0.5, 0.66), (0.5, 1.0))):
        b.box(-2.0, y0, z - 0.14, 2.0, y0 + 1.0, z, WOOD_G, "-x+x-y+y+z")
        b.box(-2.0, y0, 0.0, 2.0, y0 + 0.1, z - 0.14, WOOD_W, "-y") if lod == 0 else None
    for x in (-1.9, 1.9):
        b.face([(x, -1.5, 0.0), (x, 1.5, 0.0), (x, 1.5, 1.0), (x, -1.5, 0.2)], WOOD_W, None, (x, 0, 0))
    return b


def lantern_body(b, cx, cy, ztop, lod):
    """Hanging lantern hanging from (cx, cy, ztop): hook ring, iron cap, glass core (Bulbs), frame."""
    ring = [(cx + 0.18 * math.cos(2 * math.pi * i / 6), cy, ztop - 0.18 + 0.18 * math.sin(2 * math.pi * i / 6)) for i in range(6)]
    H.tube(b, ring, 0.04, 3, IRON)
    zc = ztop - 0.4
    apex = (cx, cy, zc)
    sq = [(cx - 0.42, cy - 0.42, zc - 0.4), (cx + 0.42, cy - 0.42, zc - 0.4), (cx + 0.42, cy + 0.42, zc - 0.4), (cx - 0.42, cy + 0.42, zc - 0.4)]
    for i in range(4):
        a, c = sq[i], sq[(i + 1) % 4]
        b.face([a, c, apex], IRON, None, ((a[0] + c[0]) / 2 - cx, (a[1] + c[1]) / 2 - cy, 0.4))
    b.box(cx - 0.3, cy - 0.3, zc - 1.45, cx + 0.3, cy + 0.3, zc - 0.4, BULB, "-x+x-y+y")
    for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        b.box(cx + dx * 0.33 - 0.04, cy + dy * 0.33 - 0.04, zc - 1.5, cx + dx * 0.33 + 0.04, cy + dy * 0.33 + 0.04, zc - 0.4,
              IRON, "-x+x-y+y")
    b.box(cx - 0.4, cy - 0.4, zc - 1.65, cx + 0.4, cy + 0.4, zc - 1.45, IRON, "-x+x-y+y-z+z")


def hd_lantern_hanging(lod):
    """Hanging lantern ~1.9 tall; pivot = hook at the top (z 0, body hangs below)."""
    b = MB()
    lantern_body(b, 0.0, 0.0, 0.0, lod)
    return b


def hd_lantern_post(lod):
    """Lantern post 9.5 tall: timber post on a stone foot, cross arm with a hanging lantern (Bulbs)."""
    b = MB()
    stone(b, (0, 0, 0), (0.8, 0.8, 0.6), 8, 6, 471, bands=1.0, amp=0.05, chips=2)
    b.box(-0.22, -0.22, 0.3, 0.22, 0.22, 9.5, WOOD_W, "-x+x-y+y+z")
    b.box(-0.15, -0.15, 8.8, 2.2, 0.15, 9.1, WOOD_W, "-x+x-y+y+z-z")
    ttube(b, [(0.15, 0.0, 7.9), (1.2, 0.0, 8.85)], [0.07, 0.07], 4, WOOD_W)
    lantern_body(b, 1.9, 0.0, 8.8, lod)
    return b


def sail(lod, corners, fam, seed):
    b = MB()
    rng = random.Random(seed)
    for (x, y, h) in corners:
        ttube(b, [(x, y, 0.0), (x, y, h + 0.3)], [0.2, 0.16], 6 if lod == 0 else 4, WOOD_G, cap=True)
        out = (x * 1.25, y * 1.25)
        rope(b, (x, y, h + 0.2), (out[0], out[1], 0.2), 0.3, lod)
        stake(b, out[0], out[1], lod)
    if len(corners) == 3:
        A, B, C = corners
        n = 5 if lod == 0 else 2
        for j in range(n):
            for i in range(n - j):
                tris = [[(i, j), (i + 1, j), (i, j + 1)]]
                if i + j + 1 < n:
                    tris.append([(i + 1, j), (i + 1, j + 1), (i, j + 1)])
                for tri in tris:
                    pts = []
                    for ii, jj in tri:
                        u, v = ii / float(n), jj / float(n)
                        w_ = 1 - u - v
                        p = [A[k] * w_ + B[k] * u + C[k] * v for k in range(3)]
                        p[2] -= 4.5 * u * v * w_
                        pts.append((tuple(p), (u, v)))
                    b.face([p for p, _ in pts], fam, ("st", [s for _, s in pts]), (0, 0, 1))
                    b.face([(p[0], p[1], p[2] - 0.05) for p, _ in pts], fam, ("st", [s for _, s in pts]), (0, 0, -1))
    else:
        P = corners

        def pt(u, v):
            a = [P[0][k] * (1 - u) + P[1][k] * u for k in range(3)]
            c = [P[3][k] * (1 - u) + P[2][k] * u for k in range(3)]
            p = [a[k] * (1 - v) + c[k] * v for k in range(3)]
            p[2] -= 1.2 * math.sin(math.pi * u) * math.sin(math.pi * v)
            return tuple(p)
        nn = 5 if lod == 0 else 2
        grid_sheet(b, pt, nn, nn, fam, lambda u, v: _sheet_normal(pt, u, v, nn, nn), thick=0.05)
    return b


def hd_shade_sail_a(lod):
    """Triangular teal shade sail on 3 timber poles (8.5-10 tall), guy ropes; covers ~10 x 9."""
    return sail(lod, [(-5.0, -3.5, 9.0), (5.0, -3.0, 8.4), (0.5, 5.0, 10.0)], D("tarp_teal"), 481)


def hd_shade_sail_b(lod):
    """Square striped shade sail on 4 poles (~10 x 10), corners at alternating heights (hypar twist)."""
    return sail(lod, [(-5.0, -5.0, 9.5), (5.0, -5.0, 8.0), (5.0, 5.0, 9.5), (-5.0, 5.0, 8.0)], D("tarp_stripe"), 482)


def hd_clay_pot_a(lod):
    """Amphora ~2.6 tall with two loop handles."""
    b = MB()
    seg = 14 if lod == 0 else 8
    lathe(b, 0, 0, [(0.0, 0.35), (0.25, 0.55), (0.9, 0.95), (1.6, 0.85), (2.1, 0.45), (2.3, 0.35), (2.45, 0.45), (2.55, 0.4)],
          seg, D("clay_pot"))
    if lod == 0:
        for s_ in (-1, 1):
            ttube(b, [(s_ * 0.4, 0, 2.3), (s_ * 0.85, 0, 2.35), (s_ * 0.9, 0, 1.9), (s_ * 0.75, 0, 1.6)], [0.07] * 4, 4, D("clay_pot"))
    return b


def hd_clay_pot_b(lod):
    """Wide low bowl pot ~2.6 across, 1.2 tall, rolled rim."""
    b = MB()
    lathe(b, 0, 0, [(0.0, 0.6), (0.4, 1.15), (0.95, 1.3), (1.15, 1.25), (1.2, 1.12), (1.05, 1.05)], 16 if lod == 0 else 9, D("clay_pot"))
    return b


def hd_clay_pot_c(lod):
    """Tall urn ~3.2 tall, flared lip, banded."""
    b = MB()
    lathe(b, 0, 0, [(0.0, 0.45), (0.2, 0.5), (1.4, 0.8), (2.4, 0.7), (2.9, 0.48), (3.1, 0.62), (3.2, 0.58)], 14 if lod == 0 else 8,
          D("clay_pot"))
    if lod == 0:
        H.cyl_z(b, 0, 0, 1.3, 1.5, 0.82, 14, PR("paint_red"), r1=0.81, st=False)
    return b


def hd_wind_chime(lod):
    """Wind chime ~2.2 long; pivot = hook at the top. Wood top disc, six brass tubes on cords, striker + wind sail."""
    b = MB()
    ring = [(0.12 * math.cos(2 * math.pi * i / 6), 0.0, -0.12 + 0.12 * math.sin(2 * math.pi * i / 6)) for i in range(6)]
    H.tube(b, ring, 0.03, 3, IRON)
    disc(b, (0, 0, -0.45), (0, 0, -0.3), 0.5, 10 if lod == 0 else 6, WOOD_W, WOOD_W)
    for k in range(6):
        a = 2 * math.pi * k / 6
        x, y = 0.36 * math.cos(a), 0.36 * math.sin(a)
        L = 0.7 + 0.12 * k
        ttube(b, [(x, y, -0.45), (x, y, -0.65)], [0.015, 0.015], 3, ROPE)
        ttube(b, [(x, y, -0.65), (x, y, -0.65 - L)], [0.06, 0.06], 6 if lod == 0 else 4, PR("brass"), cap=True)
    ttube(b, [(0, 0, -0.45), (0, 0, -1.9)], [0.015, 0.015], 3, ROPE)
    disc(b, (0, 0, -1.25), (0, 0, -1.18), 0.22, 8, WOOD_W, WOOD_W)
    b.box(-0.22, -0.03, -2.25, 0.22, 0.03, -1.9, WOOD_G, "-x+x-y+y-z+z")
    return b


def arrow_board(b, x0, x1, zc, h, point_right, y=0.0, t=0.22, group="SignBoard"):
    """Arrow-shaped board in the X-Z plane, faces +/-Y, tip at the right (or left) end."""
    w = x1 - x0
    tip = 0.22 * w
    if point_right:
        prof = [(x0, zc - h / 2), (x1 - tip, zc - h / 2), (x1, zc), (x1 - tip, zc + h / 2), (x0, zc + h / 2)]
    else:
        prof = [(x0 + tip, zc - h / 2), (x1, zc - h / 2), (x1, zc + h / 2), (x0 + tip, zc + h / 2), (x0, zc)]
    fam = "%s/sign_blank" % group
    for yy, sg in ((y - t / 2, -1), (y + t / 2, 1)):
        pts = [(x, yy, z) for x, z in prof]
        uv = ("st", [((x - x0) / w, (z - zc + h / 2) / h) for x, z in prof])
        b.face(pts, fam, uv, (0, sg, 0))
    for i in range(len(prof)):
        (xa, za), (xb, zb) = prof[i], prof[(i + 1) % len(prof)]
        b.face([(xa, y - t / 2, za), (xb, y - t / 2, zb), (xb, y + t / 2, zb), (xa, y + t / 2, za)], fam, None,
               (zb - za, 0, -(xb - xa)) if True else None)
    return dict(centre=((x0 + x1) / 2 + (-tip / 2 if point_right else tip / 2), y, zc), size=(w - tip - 0.3, h - 0.25))


SIGN_PLATES = {}


def _signpost(lod, boards):
    b = MB()
    stone(b, (0, 0, 0), (0.9, 0.85, 0.5), 8, 6, 491, bands=1.0, amp=0.05, chips=2)
    b.box(-0.2, -0.2, 0.2, 0.2, 0.2, 8.0, WOOD_W, "-x+x-y+y+z")
    H.cyl_z(b, 0, 0, 8.0, 8.4, 0.3, 4, WOOD_W, r1=0.05, st=False)
    plates = []
    for x0, x1, zc, h, right in boards:
        info = arrow_board(b, x0, x1, zc, h, right, y=0.0)
        for xx in ((x0 + 0.5, x1 - 0.9) if right else (x0 + 0.9, x1 - 0.5)):
            if lod == 0:
                b.box(xx - 0.06, -0.14, zc - 0.06, xx + 0.06, 0.14, zc + 0.06, IRON, "-x+x-y+y+z-z")
        plates.append(info)
    return b, plates


SIGN_A = [(-0.3, 4.2, 6.6, 1.1, True)]
SIGN_B = [(-0.3, 5.6, 6.9, 1.4, True), (-4.0, 0.3, 5.2, 1.0, False)]


def hd_signpost_a(lod):
    """Signpost with one blank arrow board (text plate). Post 8.4 tall on a stone foot."""
    return _signpost(lod, SIGN_A)[0]


def hd_signpost_crumbton(lod):
    """'To Crumbton' signpost: big top arrow (plate text TO CRUMBTON) pointing +X, smaller board pointing -X."""
    return _signpost(lod, SIGN_B)[0]


# =============================================================== snack touches
def cookie_disc(b, c, axis, r, lod):
    p0 = (c[0] - axis[0] * 0.2, c[1] - axis[1] * 0.2, c[2] - axis[2] * 0.2)
    p1 = (c[0] + axis[0] * 0.2, c[1] + axis[1] * 0.2, c[2] + axis[2] * 0.2)
    disc(b, p0, p1, r, 12 if lod == 0 else 8, PR("cookie"), PR("cookie"))


def hd_cookie_crates(lod):
    """Giant cookie-crate stack ~7 x 4 x 7: two crates below, one on top, giant cookies stacked and leaning."""
    b = MB()
    crate(b, -1.7, 0.0, 0.0, 3.2, 4.0, lod)
    crate(b, 1.7, 0.2, 0.0, 3.2, -6.0, lod)
    crate(b, -0.2, 0.1, 3.2, 3.0, 12.0, lod)
    for k in range(4 if lod == 0 else 2):
        cookie_disc(b, (-0.2 + 0.1 * k, 0.1, 6.35 + 0.42 * k), (0.0, 0.08 * k, 1.0), 1.25, lod)
    cookie_disc(b, (3.6, -0.6, 1.3), (0.94, -0.1, 0.33), 1.3, lod)
    cookie_disc(b, (-3.65, -0.4, 1.2), (-0.95, 0.0, 0.3), 1.2, lod)
    return b


def hd_honey_jar(lod):
    """Big decorative honey jar ~4.9 tall: amber body, gingham cloth lid tied with rope, drips, wooden dipper."""
    b = MB()
    seg = 16 if lod == 0 else 9
    lathe(b, 0, 0, [(0.0, 1.35), (0.15, 1.6), (1.2, 1.95), (2.4, 1.85), (3.2, 1.35), (3.5, 1.15), (3.8, 1.2)], seg, PR("honey"))
    lathe(b, 0, 0, [(3.25, 1.55), (3.5, 1.45), (3.95, 1.35), (4.25, 1.1), (4.4, 0.6), (4.45, 0.0)], seg, PR("gingham"), cap=False)
    m = 12 if lod == 0 else 8
    H.tube(b, [(1.28 * math.cos(2 * math.pi * i / m), 1.28 * math.sin(2 * math.pi * i / m), 3.65) for i in range(m)], 0.09, 4, ROPE)
    if lod == 0:
        for a in (0.4, 2.1, 3.9, 5.2):
            blob(b, (1.62 * math.cos(a), 1.62 * math.sin(a), 2.95), (0.22, 0.22, 0.45), 6, 4, PR("honey"), int(a * 10), lump=0.2,
                 zclip=None)
    ttube(b, [(0.9, -0.6, 3.6), (1.8, -1.4, 5.0)], [0.08, 0.08], 5, WOOD_W, cap=True)
    for k in range(3):
        H.cyl_z(b, 0.75 - 0.08 * k, -0.45 + 0.07 * k, 3.15 + 0.15 * k, 3.27 + 0.15 * k, 0.28, 8, WOOD_W, st=False)
    return b


def sack(b, c, sc, seed, lod):
    blob(b, c, (0.95 * sc, 0.85 * sc, 1.15 * sc), 10 if lod == 0 else 6, 7 if lod == 0 else 4, PR("burlap"), seed, lump=0.12,
         zclip=c[2])
    top = c[2] + 1.1 * sc
    H.cyl_z(b, c[0], c[1], top - 0.15, top + 0.45 * sc, 0.35 * sc, 8, PR("burlap"), r1=0.55 * sc, st=True)
    H.cyl_z(b, c[0], c[1], top - 0.05, top + 0.08, 0.38 * sc, 8, ROPE, st=False)


def hd_sugar_sacks(lod):
    """Sugar-cube and candy sack pile ~6 x 4 x 2.8: burlap sacks, spilled sugar cubes, wrapped candies."""
    b = MB()
    for c, sc, sd in (((-1.4, 0.3, 0.0), 1.1, 501), ((0.6, 0.6, 0.0), 1.0, 502), ((-0.3, -0.9, 0.0), 0.85, 503)):
        sack(b, c, sc, sd, lod)
    rng = random.Random(504)
    for k in range(10 if lod == 0 else 5):
        x, y = rng.uniform(0.6, 2.6), rng.uniform(-1.8, 0.2)
        s_ = rng.uniform(0.45, 0.6)
        sub = MB()
        sub.box(-s_ / 2, -s_ / 2, 0.0, s_ / 2, s_ / 2, s_, PR("sugar"), "-x+x-y+y+z")
        b.faces += placed(sub, x, y, 0.0, rng.uniform(0, 90)).faces
    for k in range(6 if lod == 0 else 3):
        x, y = rng.uniform(-2.8, 2.8), rng.uniform(-2.0, -1.2)
        a = rng.uniform(0, math.pi)
        dx, dy = math.cos(a), math.sin(a)
        H.octa(b, x, y, 0.25, 0.34, 0.34, 0.24, PR("candy"))
        for s_ in (-1, 1):
            ttube(b, [(x + s_ * dx * 0.3, y + s_ * dy * 0.3, 0.25), (x + s_ * dx * 0.62, y + s_ * dy * 0.62, 0.25)], [0.05, 0.16], 4,
                  PR("candy"))
    return b



# =============================================================== hub structures (tools/studio/BuildHollowLayout.luau)
ADOBE = S.ADOBE
TARP_S, TARP_X, TARP_T = D("tarp_sand"), D("tarp_stripe"), D("tarp_teal")
HUB_PLATES = {}


def slab2(b, prof, y0, y1, fam):
    """den slab (front face at y1 + sides) plus the back face at y0."""
    S.slab(b, prof, y0, y1, fam)
    b.face([(x, y0, z) for x, z in prof], fam, None, (0, -1, 0))


def _deck(b, x0, x1, y0, y1, lod, top=1.0):
    n = max(1, int(round((x1 - x0) / (1.0 if lod == 0 else 2.0))))
    for k in range(n):
        xa, xb = x0 + (x1 - x0) * k / n + 0.04, x0 + (x1 - x0) * (k + 1) / n - 0.04
        b.box(xa, y0, top - 0.18, xb, y1, top, WOOD_G, "+z-x+x")
    b.box(x0, y0, 0.0, x1, y1, top - 0.18, WOOD_W, "-y+y-x+x")


def hd_trolley_deck(lod):
    """Platform filler 4 (X) x 12 (Y), top 1.0: tiles along X to fill the 72-long trolley platform between stations."""
    b = MB()
    _deck(b, -2.0, 2.0, -6.0, 6.0, lod)
    b.box(-2.0, 5.55, 1.0, 2.0, 5.95, 1.02, P_BUTTER, "+z")
    return b


P_BUTTER = K.P("paint_butter")


def trolley_station(lod, ranger):
    """Sun-shaded trolley stop: 24 x 12 plank deck (top 1.0, the TrolleyPad 10 x 10 at the centre stays clear),
    cantilevered corrugated roof on four posts (>= 7.8 clear under the fascia sign), adobe ticket hut at one end,
    yellow edge stripe on the rail side (Blender +Y = Roblox -Z, rails at local y +10)."""
    b = MB()
    _deck(b, -12.0, 12.0, -6.0, 6.0, lod)
    b.box(-12.0, 5.55, 1.0, 12.0, 5.95, 1.02, P_BUTTER, "+z")
    for x in (-11.4, 11.4):
        for y, h in ((5.2, 11.4), (-5.2, 10.6)):
            b.box(x - 0.25, y - 0.25, 1.0, x + 0.25, y + 0.25, h, WOOD_W, "-x+x-y+y")
        ttube(b, [(x, 5.2, 8.6), (x, 3.0, 10.9)], [0.1, 0.1], 4, WOOD_W)
        ttube(b, [(x, -5.2, 8.2), (x, -3.0, 10.5)], [0.1, 0.1], 4, WOOD_W)
    for y in (5.2, -5.2):
        z = 11.4 if y > 0 else 10.6
        b.box(-12.4, y - 0.2, z - 0.4, 12.4, y + 0.2, z, WOOD_W, "-y+y-z-x+x")

    def roof(u, v):
        return (-12.8 + 25.6 * u, 6.6 - 13.2 * v, 11.55 - 0.9 * v)
    grid_sheet(b, roof, 6 if lod == 0 else 3, 2, RUST, (0, -0.07, 1), thick=0.12)
    b.box(-7.0, -6.75, 8.8, 7.0, -6.45, 10.3, "SignBoard/sign_blank", "-x+x-y+y-z+z")      # fascia sign (text plate)
    hx0, hx1 = (-11.8, -7.4) if ranger else (7.4, 11.8)
    slab_prof = S.arched(hx0, hx1, 7.4, 8.4, 6 if lod == 0 else 3)
    sub = MB()
    slab2(sub, slab_prof, 0.0, 4.6, ADOBE)
    b.faces += [([(x, y + 0.8, z + 1.0) for x, y, z in pts], fam, uv) for pts, fam, uv in sub.faces]
    wx = (hx0 + hx1) / 2
    b.box(wx - 1.3, 5.42, 4.0, wx + 1.3, 5.6, 6.4, D("wood_weathered"), "+y")                # ticket window shutter
    b.box(wx - 1.5, 5.4, 3.7, wx + 1.5, 6.1, 3.95, WOOD_W, "+y+z-z-x+x")
    awn = TARP_T if ranger else TARP_X

    def aw(u, v):
        return (wx - 1.8 + 3.6 * u, 5.4 + 1.4 * v, 7.0 - 0.8 * v)
    grid_sheet(b, aw, 2, 1, awn, (0, 0.5, 1), thick=0.04)
    # the hut faces the pad: window on the hut's inner (-X / +X) side as well
    ix = hx1 if ranger else hx0
    sgn = 1 if ranger else -1
    b.box(ix + sgn * 0.0, 2.0, 4.0, ix + sgn * 0.18, 4.4, 6.4, D("wood_weathered"), "+x" if ranger else "-x")
    b.box(ix, 1.8, 3.7, ix + sgn * 0.7, 4.6, 3.95, WOOD_W, "-y+y+z-z" + ("+x" if ranger else "-x"))
    if ranger:
        ttube(b, [(hx0 + 0.6, 1.4, 9.4), (hx0 + 0.6, 1.4, 14.5)], [0.07, 0.05], 4, IRON)
        b.face([(hx0 + 0.6, 1.4, 14.3), (hx0 + 0.6, 3.6, 13.6), (hx0 + 0.6, 1.4, 12.9)], TARP_T, None, (1, 0, 0))
        b.face([(hx0 + 0.6, 1.4, 14.3), (hx0 + 0.6, 3.6, 13.6), (hx0 + 0.6, 1.4, 12.9)], TARP_T, None, (-1, 0, 0))
        b.box(-6.2, -6.8, 10.3, -5.0, -6.7, 10.9, PR("paint_blue"), "-y") if lod == 0 else None
    else:
        sub = MB()
        sub.faces += hd_bench(lod).faces
        b.faces += placed(sub, -8.0, 4.2, 1.0, 180.0).faces
        if lod == 0:
            sub = MB()
            sub.faces += hd_clay_pot_b(1).faces
            b.faces += [([(x * 0.6 + 10.6, y * 0.6 - 4.6, z * 0.6 + 1.0) for x, y, z in pts], fam, uv) for pts, fam, uv in sub.faces]
    return b


def hd_trolley_station_town(lod):
    """'To Crumbton' town trolley stop (pad_town at Roblox (36, -60)): striped awning, bench, pot."""
    return trolley_station(lod, False)


def hd_trolley_station_ranger(lod):
    """Ranger trolley stop (pad_ranger at Roblox (0, -60)): hut on the other end, teal awning, pennant."""
    return trolley_station(lod, True)


def _counter(b, lod, adobe=True):
    if adobe:
        b.box(-7.8, -1.8, 0.0, 7.8, 1.8, 3.7, ADOBE, "-x+x-y+y")
    else:
        for x in (-5.2, 0.0, 5.2):
            crate(b, x, 0.0, 0.0, 3.6, 0.0, 1)
    b.box(-8.2, -2.2, 3.7, 8.2, 2.0, 4.05, WOOD_W, "-x+x-y+y+z-z")


def _goods(b, rng, lod):
    for x in (-5.5, -2.0):
        for k in range(3 if lod == 0 else 1):
            disc(b, (x, -0.6, 4.05 + 0.32 * k), (x, -0.6, 4.33 + 0.32 * k), 0.85, 10 if lod == 0 else 6, PR("cookie"), PR("cookie"))
    for k in range(5 if lod == 0 else 2):
        sub = MB()
        sub.box(-0.3, -0.3, 0.0, 0.3, 0.3, 0.6, PR("sugar"), "-x+x-y+y+z")
        b.faces += placed(sub, 2.0 + 0.7 * (k % 3), -0.4 + 0.65 * (k // 3), 4.05, rng.uniform(0, 60)).faces
    lathe(b, 5.8, -0.2, [(4.05, 0.45), (4.4, 0.6), (5.1, 0.55), (5.3, 0.35), (5.5, 0.38)], 10 if lod == 0 else 6, PR("honey"))
    lathe(b, 5.8, -0.2, [(5.4, 0.45), (5.7, 0.3), (5.85, 0.0)], 10 if lod == 0 else 6, PR("gingham"), cap=False)


def hd_market_stall_a(lod):
    """Adobe + canvas snack stall (16 wide, counter top 4.05 facing -Y = the lane): adobe back wall with shelves,
    low side wings, canvas awning on two front poles (8.6 high at the front edge)."""
    b = MB()
    rng = random.Random(601)
    _counter(b, lod)
    slab2(b, S.arched(-8.0, 8.0, 9.6, 11.4, 8 if lod == 0 else 4), 9.0, 10.8, ADOBE)
    for s_ in (-1, 1):
        x0, x1 = sorted((s_ * 8.0, s_ * 7.0))
        b.box(x0, 2.4, 0.0, x1, 9.0, 6.0, ADOBE, "-x+x-y+z")
    for z in (5.2, 7.6):
        b.box(-6.5, 8.0, z, 6.5, 9.0, z + 0.2, WOOD_W, "-x+x-y+z-z")
    if lod == 0:
        for k, x in enumerate((-5.0, -2.0, 1.0, 4.0)):
            lathe(b, x, 8.5, [(5.4, 0.3), (5.7, 0.45), (6.2, 0.35), (6.4, 0.25)], 8, D("clay_pot"))
            lathe(b, x + 1.2, 8.5, [(7.8, 0.3), (8.4, 0.38), (8.8, 0.22)], 8, PR("honey"))
    for x in (-7.8, 7.8):
        b.box(x - 0.2, -3.9, 0.0, x + 0.2, -3.5, 8.7, WOOD_W, "-x+x-y+y")

    def aw(u, v):
        return (-8.6 + 17.2 * u, 9.0 - 13.0 * v, 10.2 - 1.6 * v - 0.25 * math.sin(math.pi * u * 3) ** 2 * v)
    grid_sheet(b, aw, 6 if lod == 0 else 2, 3 if lod == 0 else 1, TARP_X, lambda u, v: (0, 0.3, 1), thick=0.05)
    for k in range(8 if lod == 0 else 0):
        x0 = -8.6 + 17.2 * k / 8
        b.face([(x0, -4.0, 8.6), (x0 + 2.15, -4.0, 8.6), (x0 + 1.07, -4.0, 8.0)], TARP_X, None, (0, -1, 0))
        b.face([(x0, -3.98, 8.6), (x0 + 2.15, -3.98, 8.6), (x0 + 1.07, -3.98, 8.0)], TARP_X, None, (0, 1, 0))
    b.box(-4.5, 9.6, 11.2, 4.5, 9.8, 13.0, "SignBoard/sign_blank", "-x+x-y+y+z-z")
    _goods(b, rng, lod)
    return b


def hd_market_stall_b(lod):
    """Timber + striped-tarp stall: crate counter with plank top, four posts, gable tarp roof (ridge 11),
    sand-canvas backdrop, hanging lantern."""
    b = MB()
    rng = random.Random(602)
    _counter(b, lod, adobe=False)
    for x in (-7.8, 7.8):
        for y in (-3.6, 9.0):
            b.box(x - 0.22, y - 0.22, 0.0, x + 0.22, y + 0.22, 9.0, WOOD_W, "-x+x-y+y")
        b.box(x - 0.18, -3.6, 8.6, x + 0.18, 9.0, 9.0, WOOD_W, "-x+x-z+z")
    ttube(b, [(-8.4, 2.7, 11.2), (8.4, 2.7, 11.2)], [0.2, 0.2], 6, WOOD_W, cap=True)
    for y0, y1 in ((-4.4, 2.7), (2.7, 9.8)):
        def pt(u, v, y0=y0, y1=y1):
            y = y0 + (y1 - y0) * v
            z = 8.6 + 2.6 * (1 - abs(y - 2.7) / 7.1) - 0.2 * math.sin(math.pi * u * 2) ** 2
            return (-8.6 + 17.2 * u, y, z)
        grid_sheet(b, pt, 4 if lod == 0 else 2, 2 if lod == 0 else 1, TARP_X, lambda u, v: _sheet_normal(pt, u, v, 4, 2), thick=0.05)
    grid_sheet(b, lambda u, v: (-7.6 + 15.2 * u, 9.1, 0.6 + 8.0 * v - 0.3 * math.sin(math.pi * u * 4) * (1 - v)),
               3 if lod == 0 else 1, 2 if lod == 0 else 1, TARP_S, (0, -1, 0), thick=0.04)
    lantern_body(b, 0.0, -2.6, 10.6, lod)
    ttube(b, [(0.0, -2.6, 10.6), (0.0, -2.6, 11.0)], [0.03, 0.03], 3, ROPE)
    b.box(-4.0, -3.85, 7.4, 4.0, -3.65, 8.5, "SignBoard/sign_blank", "-x+x-y+y+z-z")
    for x in (-3.6, 3.6):
        ttube(b, [(x, -3.75, 8.5), (x, -3.6, 8.75)], [0.03, 0.03], 3, ROPE)
    _goods(b, rng, lod)
    return b


def hd_market_stall_c(lod):
    """Adobe alcove kiosk: adobe counter, half-dome alcove behind with a glowing round window, triangular shade
    sail to two front poles, candy jars."""
    b = MB()
    rng = random.Random(603)
    _counter(b, lod)
    blob(b, (0.0, 9.6, 0.0), (7.6, 3.2, 10.0), 18 if lod == 0 else 10, 12 if lod == 0 else 6, ADOBE, 604, lump=0.03, zclip=0.0)
    b.faces = [(pts, fam, uv) for pts, fam, uv in b.faces if not (fam == ADOBE and max(pp[1] for pp in pts) > 12.4)]
    sub = MB()
    S.glow_window(sub, 0.0, -7.0, 7.0, 0.9, lod, back=0.8)
    b.faces += [([(x, -y, z) for x, y, z in pts][::-1], fam, uv) for pts, fam, uv in sub.faces]
    for x in (-7.6, 7.6):
        ttube(b, [(x, -4.0, 0.0), (x, -4.0, 9.0)], [0.2, 0.16], 6 if lod == 0 else 4, WOOD_G, cap=True)
    A, Bp, C = (0.0, 7.2, 10.2), (-7.6, -4.0, 9.0), (7.6, -4.0, 9.0)
    n = 4 if lod == 0 else 2
    for j in range(n):
        for i in range(n - j):
            tris = [[(i, j), (i + 1, j), (i, j + 1)]]
            if i + j + 1 < n:
                tris.append([(i + 1, j), (i + 1, j + 1), (i, j + 1)])
            for tri in tris:
                pts = []
                for ii, jj in tri:
                    u, v = ii / float(n), jj / float(n)
                    w_ = 1 - u - v
                    q = [A[k] * w_ + Bp[k] * u + C[k] * v for k in range(3)]
                    q[2] -= 3.0 * u * v * w_
                    pts.append((tuple(q), (u, v)))
                b.face([q for q, _ in pts], TARP_T, ("st", [s_ for _, s_ in pts]), (0, 0, 1))
                b.face([(q[0], q[1], q[2] - 0.05) for q, _ in pts], TARP_T, ("st", [s_ for _, s_ in pts]), (0, 0, -1))
    for k, x in enumerate((-6.6, -4.8) if lod == 0 else (-6.0,)):
        lathe(b, x, 0.6, [(4.05, 0.55), (4.2, 0.65), (5.4, 0.62), (5.55, 0.45), (5.75, 0.5)], 10 if lod == 0 else 6, PR("candy"))
    b.box(-4.0, -2.55, 4.05, 4.0, -2.35, 5.6, "SignBoard/sign_blank", "-x+x-y+y+z")
    _goods(b, rng, lod)
    return b


def hd_notice_board(lod):
    """Notice / upgrade board: two timber posts on stone feet, framed blank board 14 x 8 centred 10 high (front -Y =
    Roblox +Z, the UPGRADES SurfaceGui face), small gable shade roof, side lanterns."""
    b = MB()
    for x, sd in ((-7.4, 611), (7.4, 612)):
        stone(b, (x, 0.0, 0.0), (0.9, 0.9, 0.6), 8, 6, sd, bands=1.0, amp=0.05, chips=2)
        b.box(x - 0.35, -0.35, 0.3, x + 0.35, 0.35, 15.0, WOOD_W, "-x+x-y+y")
    b.box(-7.0, -0.2, 6.0, 7.0, 0.2, 14.0, "SignBoard/sign_blank", "-x+x-y+y+z-z")
    for x0, z0, x1, z1 in ((-7.3, 5.7, 7.3, 6.0), (-7.3, 14.0, 7.3, 14.3), (-7.3, 6.0, -7.0, 14.0), (7.0, 6.0, 7.3, 14.0)):
        b.box(x0, -0.35, z0, x1, 0.35, z1, WOOD_W, "-x+x-y+y+z-z")
    for s_ in (-1, 1):
        def rf(u, v, s_=s_):
            return (-8.4 + 16.8 * u, s_ * 1.9 * (1 - v), 15.0 + 1.5 * v)
        grid_sheet(b, rf, 3 if lod == 0 else 1, 1, WOOD_G, (0, s_ * 0.8, 1), thick=0.12)
    ttube(b, [(-8.6, 0.0, 16.55), (8.6, 0.0, 16.55)], [0.12, 0.12], 5, WOOD_W, cap=True)
    for x in (-7.4, 7.4):
        b.box(x - 0.08, -0.4, 13.0, x + 0.08, -1.0, 13.12, IRON, "-x+x-y+z-z")
        lantern_body(b, x, -1.0, 13.0, lod)
    return b


def hd_gadget_burrow(lod):
    """Gadget Burrow: workshop dug into a wind-worn sandstone hillock (16 x ~13 x 10): round door behind a 12-wide
    timber counter (top 4, faces -Y; place with yaw 90 so it faces east), copper pipes, a big gear, a spring coil,
    a chimney with a vane, a glowing bulb lamp, sign board over the door."""
    b = MB()                                         # built facing +Y like the den shells, turned 180 at the end
    stone(b, (0.0, -9.0, 0.0), (9.6, 6.6, 9.4), 22 if lod == 0 else 12, 18 if lod == 0 else 8, 621, bands=3.5, amp=0.12,
          chips=3, shear=(0.8, -0.4), lump=0.12)
    blob(b, (0.0, -10.5, 0.0), (12.0, 5.5, 4.0), 18 if lod == 0 else 10, 8 if lod == 0 else 4, SAND, 622, lump=0.15, zclip=0.0)
    S.door_round(b, 0.0, -2.6, 3.4, 2.7, lod, back=0.8)
    b.box(-6.0, -2.0, 0.0, 6.0, 2.0, 3.7, WOOD_G, "-x+x-y+y")
    b.box(-6.3, -2.3, 3.7, 6.3, 2.3, 4.05, RUST, "-x+x-y+y+z-z")
    b.box(-3.0, -2.2, 7.4, 3.0, -2.0, 8.8, "SignBoard/sign_blank", "-x+x-y+y+z-z")
    for x in (-2.2, 2.2):
        ttube(b, [(x, -2.3, 8.8), (x, -3.6, 9.4)], [0.05, 0.05], 3, IRON)
    m = 14 if lod == 0 else 8
    gc = (-6.0, -2.9, 6.2)
    disc(b, (gc[0], gc[1] - 0.2, gc[2]), (gc[0], gc[1] + 0.2, gc[2]), 1.4, m, PR("brass"), PR("brass"))
    if lod == 0:
        for k in range(10):
            a = 2 * math.pi * k / 10
            sub = MB()
            sub.box(-0.22, -0.2, -0.25, 0.22, 0.2, 0.25, PR("brass"), "-x+x-y+y+z-z")
            b.faces += xform(sub, roll=-math.degrees(a), origin=(gc[0] + 1.55 * math.cos(a), gc[1], gc[2] + 1.55 * math.sin(a))).faces
    coil = [(5.6 + 0.45 * math.cos(t * 0.6), -2.8 + 0.45 * math.sin(t * 0.6), 4.1 + 0.11 * t) for t in range(0, 22 if lod == 0 else 12)]
    ttube(b, coil, [0.06] * len(coil), 3, RUST)
    ttube(b, [(4.2, -3.0, 0.0), (4.2, -3.0, 2.6), (4.2, -4.2, 3.4), (4.2, -6.0, 3.6)], [0.22] * 4, 6 if lod == 0 else 4, PR("brass"))
    ttube(b, [(-4.4, -3.2, 3.0), (-4.4, -3.2, 5.0), (-4.4, -5.0, 6.4)], [0.18] * 3, 6 if lod == 0 else 4, RUST)
    H.cyl_z(b, 3.0, -9.0, 8.0, 12.8, 0.55, 8 if lod == 0 else 5, RUST, st=False)
    H.cyl_z(b, 3.0, -9.0, 12.8, 13.3, 0.9, 8 if lod == 0 else 5, RUST, r1=0.1, st=False)
    ttube(b, [(3.0, -9.0, 13.2), (3.0, -9.0, 14.6)], [0.05, 0.05], 3, IRON)
    for k in range(4):
        a = math.pi / 2 * k
        b.face([(3.0, -9.0, 14.5), (3.0 + 0.9 * math.cos(a), -9.0 + 0.9 * math.sin(a), 14.6),
                (3.0 + 0.9 * math.cos(a + 0.5), -9.0 + 0.9 * math.sin(a + 0.5), 14.3)], PR("brass"), None, (0, 0, 1))
    ttube(b, [(-3.4, -3.0, 4.05), (-3.4, -3.0, 6.0), (-2.6, -3.0, 6.6)], [0.05] * 3, 3, IRON)
    H.octa(b, -2.4, -3.0, 6.3, 0.35, 0.35, 0.5, BULB)
    crate(b, 7.6, -1.0, 0.0, 2.6, 18.0, lod)
    crate(b, -7.8, -0.6, 0.0, 2.2, -10.0, lod)
    return xform(b, yaw=180.0)


def hd_workbench(lod):
    """Gadget workbench 8 x 4 (top 3.5, front -Y = Roblox +Z / south): plank top, legs + shelf, vise, pegboard with
    hanging tools, gears, a jar of bolts and a bulb lamp."""
    b = MB()
    b.box(-4.0, -2.0, 3.15, 4.0, 2.0, 3.5, WOOD_W, "-x+x-y+y+z-z")
    for x in (-3.6, 3.6):
        for y in (-1.6, 1.6):
            b.box(x - 0.2, y - 0.2, 0.0, x + 0.2, y + 0.2, 3.15, WOOD_W, "-x+x-y+y")
    b.box(-3.6, -1.6, 0.8, 3.6, 1.6, 1.0, WOOD_G, "-x+x-y+y+z-z")
    b.box(-4.0, 1.8, 3.5, 4.0, 2.0, 7.2, WOOD_G, "-x+x-y+y+z")
    b.box(2.6, -2.3, 3.5, 3.6, -1.5, 4.1, RUST, "-x+x-y+y+z")
    b.box(2.9, -2.6, 3.65, 3.3, -2.3, 3.95, RUST, "-x+x-y+z")
    if lod == 0:
        for k, x in enumerate((-3.0, -1.8, -0.6, 0.6, 1.8)):
            ln = 1.0 + 0.2 * (k % 3)
            b.box(x - 0.08, 1.72, 6.6 - ln, x + 0.08, 1.8, 6.6, IRON, "-y-x+x-z")
            ring = [(x + 0.22 * math.cos(2 * math.pi * i / 6), 1.72, 6.6 - ln - 0.2 + 0.22 * math.sin(2 * math.pi * i / 6)) for i in range(6)]
            H.tube(b, ring, 0.05, 3, IRON)
        disc(b, (-2.0, 0.0, 3.5), (-2.0, 0.0, 3.68), 0.7, 12, PR("brass"), PR("brass"))
        disc(b, (-1.0, 0.6, 3.5), (-1.0, 0.6, 3.62), 0.45, 10, PR("brass"), PR("brass"))
    lathe(b, 1.2, 0.6, [(3.5, 0.35), (3.6, 0.4), (4.3, 0.4), (4.45, 0.3)], 8, D("clay_pot"))
    b.box(-2.5, 1.8, 7.2, 2.5, 2.0, 8.2, "SignBoard/sign_blank", "-x+x-y+y+z")
    ttube(b, [(-3.4, 1.4, 3.5), (-3.4, 1.4, 5.6), (-2.6, 1.0, 6.2)], [0.05] * 3, 3, IRON)
    H.octa(b, -2.4, 0.9, 5.9, 0.3, 0.3, 0.42, BULB)
    return b


def hd_bench(lod):
    """Desert bench 8 x 2.5, seat 2.0 (sitter faces -Y): sandstone block legs, plank seat and backrest."""
    b = MB()
    for x, sd in ((-3.2, 631), (3.2, 632)):
        b.box(x - 0.55, -1.0, 0.0, x + 0.55, 1.0, 1.75, STONE, "-x+x-y+y")
    for k in range(3):
        y0 = -1.2 + k * 0.82
        b.box(-4.0, y0, 1.75, 4.0, y0 + 0.75, 2.0, WOOD_G, "-x+x-y+y+z-z")
    for x in (-3.2, 3.2):
        b.box(x - 0.15, 1.05, 2.0, x + 0.15, 1.3, 4.3, WOOD_W, "-x+x-y+y+z")
    for z in (3.0, 3.8):
        b.box(-4.0, 1.25, z, 4.0, 1.4, z + 0.5, WOOD_G, "-x+x-y+y+z-z")
    return b


def hd_arrival_arch(lod):
    """Hub spawn arrival gate: small adobe archway (opening 12 wide x 14 high, walk-through along local Y), piers
    with vigas, stepped parapet, sign plate across the top, cloth banners, two lanterns. ~19 x 4 x 17."""
    b = MB()
    W, D0, ZJ, R = 9.5, 2.0, 8.0, 6.0
    na = 12 if lod == 0 else 6
    curve = [(R * math.cos(math.pi * i / na), ZJ + R * math.sin(math.pi * i / na)) for i in range(na + 1)]
    top = 16.0

    def outer(x, z):
        dx, dz = x, z - ZJ
        ts = []
        if abs(dx) > 1e-6:
            ts.append(W / abs(dx))
        if dz > 1e-6:
            ts.append((top - ZJ) / dz)
        t = min(ts)
        return (dx * t, ZJ + dz * t)
    for y, sg in ((-D0, -1), (D0, 1)):
        for i in range(na):
            a, c = curve[i], curve[i + 1]
            oa, oc = outer(*a), outer(*c)
            poly = [a, c, oc]
            corner = None
            if abs(oa[0]) >= W - 1e-6 and abs(oc[0]) < W - 1e-6 or abs(oc[0]) >= W - 1e-6 and abs(oa[0]) < W - 1e-6:
                corner = (W if a[0] > 0 else -W, top)
            if corner:
                poly.append(corner)
            poly.append(oa)
            b.face([(x, y, z) for x, z in poly], ADOBE, None, (0, sg, 0))
        for s_ in (-1, 1):
            b.face([(s_ * R, y, 0.0), (s_ * W, y, 0.0), (s_ * W, y, ZJ), (s_ * R, y, ZJ)], ADOBE, None, (0, sg, 0))
    for i in range(na):
        (xa, za), (xc, zc) = curve[i], curve[i + 1]
        b.face([(xa, -D0, za), (xc, -D0, zc), (xc, D0, zc), (xa, D0, za)], ADOBE, None, (-(xa + xc) / 2, 0, -((za + zc) / 2 - ZJ)))
    for s_ in (-1, 1):
        b.rect_x(s_ * R, -D0, D0, 0.0, ZJ, -s_, ADOBE)
        b.rect_x(s_ * W, -D0, D0, 0.0, top, s_, ADOBE)
    b.rect_z(top, -W, W, -D0, D0, 1, ADOBE)
    for x0, x1, h in ((-W + 0.4, -3.0, 1.0), (-3.0, 3.0, 1.8), (3.0, W - 0.4, 1.0)):
        b.box(x0, -D0 + 0.3, top, x1, D0 - 0.3, top + h, ADOBE, "-x+x-y+y+z")
    for x in ((-7.5, -4.5, 4.5, 7.5) if lod == 0 else (-6.0, 6.0)):
        S.viga(b, x, top - 1.2, -D0 - 0.7, D0 + 0.7, 0.24, lod)
    b.box(-4.5, -D0 - 0.35, 13.9, 4.5, -D0 - 0.15, 15.3, "SignBoard/sign_blank", "-x+x-y+y+z-z")
    for s_ in (-1, 1):
        x = s_ * 7.8
        grid_sheet(b, lambda u, v, x=x: (x - 0.9 + 1.8 * u, -D0 - 0.08, 11.5 - 6.0 * v - 0.4 * (v ** 2) * (abs(u - 0.5) * 2)),
                   1, 3 if lod == 0 else 1, TARP_X, (0, -1, 0), thick=0.03)
        S.lantern(b, s_ * 7.8, -D0, 4.0, lod)
    return b


# =============================================================== cliffs / mesas v2 (2026-12-06, review of 29_hollow_after_den04)
# Review: faces read smooth and blobby with an obviously repeating stripe. v2 keeps file names, pivots and footprints
# (Studio swaps meshes in place) and adds: strata ledges that come and go along the face, vertical cracks, overhanging
# tops, notched/stepped silhouettes, stacked mesa tiers and fallen chunks. All rock in these assets is ONE material
# family, HollowCliff (one MeshPart per asset): a 24-stud tiling set with uneven band thickness, wavy band tilt, a
# macro colour layer (warm red <-> pale, varnish streaks) and a fine detail normal at a different scale.
# Mirrored variants (<asset>_mir) let Studio mirror neighbours (MeshParts cannot take negative scale).
CLIFF = "HollowCliff"
CLIFF_TEX = {"Color": "hollow_cliff_Color.png", "Normal": "hollow_cliff_Normal.png", "Roughness": "hollow_cliff_Roughness.png"}
K.TILING[CLIFF] = 24.0
K.TEXSETS[CLIFF] = dict(CLIFF_TEX)


def cstone(b, c, r, seg, rings, seed, bands=1.5, amp=0.1, chips=2, shear=(0.0, 0.0), lump=0.16, zclip=0.0, top=None):
    blob(b, c, r, seg, rings, CLIFF, seed, lump=lump, zclip=zclip, top=top, ledge=(amp, bands, 0.35), chips=chips, shear=shear)


def _ledges(seed):
    """Resistant strata: (z, protrusion, thickness, phase, waves along the face). They come and go along u."""
    r = random.Random(seed + 31)
    out, z = [], r.uniform(2.5, 4.5)
    while z < CH - 2.5:
        out.append((z, r.uniform(0.7, 2.0), r.uniform(0.9, 2.2), r.uniform(0, 6.28), r.randint(1, 3)))
        z += r.uniform(2.8, 5.8)
    return out


def _cracks(seed):
    """Vertical joints: (u, half width, depth, reach from the top as a fraction of the height)."""
    r = random.Random(seed + 57)
    return [(r.uniform(0, 1), r.uniform(0.012, 0.028), r.uniform(1.0, 2.6), r.uniform(0.45, 1.0)) for _ in range(r.randint(3, 5))]


def _notches(seed):
    r = random.Random(seed + 77)
    return [(r.uniform(0, 1), r.uniform(0.035, 0.09), r.uniform(2.5, 6.0)) for _ in range(2)]


def _cliff2_depth(u, v, seed, L, C):
    d = _cliff_depth(u, v, seed)
    z = v * CH
    for zl, pr, th, ph, k in L:
        if zl - th <= z <= zl + 0.45:
            a = pr * (0.5 + 0.5 * math.sin(2 * math.pi * k * u + ph))
            d += a * ((z - (zl - th)) / th) ** 0.6 if z <= zl else a * (1.0 - (z - zl) / 0.45)
    for uc, w, dep, reach in C:
        du = (u - uc + 0.5) % 1.0 - 0.5
        d -= dep * math.exp(-(du / w) ** 2) * min(1.0, max(0.0, (v - (1.0 - reach)) / 0.15))
    d += 1.8 * max(0.0, (v - 0.7) / 0.3) ** 1.5 * (0.5 + 0.5 * math.sin(2 * math.pi * 2 * u + seed * 0.37))
    return d


def _cliff2_top(u, seed, N):
    t = _cliff_top(u, seed) + 0.3 * math.sin(2 * math.pi * 5 * u + seed) + 0.12 * math.sin(2 * math.pi * 11 * u + 2 * seed)
    for uc, w, dz in N:
        du = abs((u - uc + 0.5) % 1.0 - 0.5)
        t -= dz * (1.0 if du < w else max(0.0, 1.0 - (du - w) / 0.02))
    return t


def cliff2_surface(b, place, u0, u1, nu, nv, seed, taper=None, caps=(True, True)):
    L, C, N = _ledges(seed), _cracks(seed), _notches(seed)
    grid = []
    for j in range(nv + 1):
        v = j / float(nv)
        row = []
        for i in range(nu + 1):
            uu = u0 + (u1 - u0) * i / nu
            tp = taper(i / float(nu)) if taper else 1.0
            zt0 = _cliff2_top(uu, seed, N)
            # taper by clipping the top (rows above it collapse onto the lip) instead of squashing every stratum
            # toward the tip, which fanned the ledges into converging spikes
            row.append(place(uu, _cliff2_depth(uu, v, seed, L, C) * (0.35 + 0.65 * tp), min(v * zt0, zt0 * tp)))
        grid.append(row)
    for j in range(nv):
        for i in range(nu):
            q = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            back = place(u0 + (u1 - u0) * (i + 0.5) / nu, -6.0, q[0][2])
            mid = [(q[0][k] + q[2][k]) / 2 for k in range(3)]
            b.face(q, CLIFF, None, (mid[0] - back[0], mid[1] - back[1], 0.2))
    for i in range(nu):
        cols = []
        for i2 in (i, i + 1):
            uu = u0 + (u1 - u0) * i2 / nu
            tp = taper(i2 / float(nu)) if taper else 1.0
            zt = _cliff2_top(uu, seed, N) * tp
            d0 = _cliff2_depth(uu, 1.0, seed, L, C) * (0.35 + 0.65 * tp)
            cols.append([place(uu, d0 + (-1.0 - d0) * t, zt + 0.6 * tp * math.sin(math.pi * t) - 0.5 * t) for t in (0.0, 0.35, 0.7, 1.0)])
        for k in range(3):
            b.face([cols[0][k], cols[1][k], cols[1][k + 1], cols[0][k + 1]], CLIFF, None, (0, 0, 1))
    for end, iu in ((0, 0), (1, nu)):
        if not caps[end]:
            continue
        front = [grid[j][iu] for j in range(nv + 1)]
        uu = u0 + (u1 - u0) * iu / nu
        tp = taper(iu / float(nu)) if taper else 1.0
        a = place(uu, 0.0, 0.0)
        bb = place(uu + 0.01 * (1 if end else -1), 0.0, 0.0)
        out_n = (bb[0] - a[0], bb[1] - a[1], 0.0)
        # end cap as quad strips to the back line (the v2 profile is concave: one n-gon fan-triangulates into spikes)
        for j in range(nv):
            z0, z1 = front[j][2], front[j + 1][2]
            b.face([front[j], front[j + 1], place(uu, -1.0, z1), place(uu, -1.0, z0)], CLIFF, None, out_n)


def _talus2(b, spots, seed, lod):
    rng = random.Random(seed)
    for x, y in spots:
        r = (rng.uniform(1.2, 2.2), rng.uniform(1.0, 1.7), rng.uniform(0.9, 1.6))
        cstone(b, (x, y, 0.0), r, 9 if lod == 0 else 6, 8 if lod == 0 else 4, rng.randrange(1000), bands=1.5, amp=0.12, chips=3)


def hd_cliff_straight(lod):  # noqa: F811  (v2 replaces v1)
    """Cliff wall 32 x ~24 x ~8 (v2): strata ledges, joints, overhanging lip, notched skyline, talus. Tiles along X."""
    b = MB()
    cliff2_surface(b, lambda uu, d, z: (-CL / 2 + CL * uu, -d, z), 0.0, 1.0, 34 if lod == 0 else 12, 30 if lod == 0 else 8, 301)
    _talus2(b, [(-9.0, -6.5), (4.0, -6.8), (12.5, -6.2)], 302, lod)
    return b


def hd_cliff_corner(lod):  # noqa: F811
    b = MB()
    Rb = 20.0

    def place(uu, d, z):
        th = math.pi / 2 + (math.pi / 2) * uu
        r = Rb - 1.0 - d
        return (r * math.cos(th), r * math.sin(th), z)
    cliff2_surface(b, place, 0.0, 1.0, 30 if lod == 0 else 10, 30 if lod == 0 else 8, 301)
    _talus2(b, [(-9.0, 9.5), (-5.0, 12.5)], 303, lod)
    return b


def hd_cliff_end(lod):  # noqa: F811
    b = MB()
    cliff2_surface(b, lambda uu, d, z: (-CL * (1.0 - uu), -d, z), 1.0, 0.5, 18 if lod == 0 else 7, 26 if lod == 0 else 7, 301,
                   taper=lambda t: max(0.08, 1.0 - t ** 1.6 * 0.95), caps=(False, True))
    _talus2(b, [(-13.0, -3.5), (-8.0, -5.5), (-4.0, -7.0)], 304, lod)
    return b


def mesa2(lod, r, seed, top_frac, shear, seg_rings):
    """v2 mesa: deeper uneven undercut strata, more chipped facets, a stacked upper tier set off-centre, fallen chunks."""
    b = MB()
    seg, rings = seg_rings if lod == 0 else (14, 14)
    blob(b, (0.0, 0.0, 0.0), r, seg, rings, CLIFF, seed, lump=0.12, zclip=0.0, top=r[2] * top_frac,
         ledge=(0.24, r[2] / 1.7, 0.5), chips=8, shear=shear)
    rng = random.Random(seed + 1)
    tz = r[2] * top_frac
    t_r = (r[0] * rng.uniform(0.45, 0.6), r[1] * rng.uniform(0.45, 0.6), tz * 0.7)
    ox, oy = r[0] * rng.uniform(-0.2, 0.2), r[1] * rng.uniform(-0.2, 0.2)
    blob(b, (ox, oy, tz * 0.55), t_r, 18 if lod == 0 else 9, 18 if lod == 0 else 8, CLIFF, seed + 3, lump=0.1, zclip=tz * 0.6,
         top=tz + r[2] * 0.26, ledge=(0.2, 3.0, 0.3), chips=5)
    for k in range(5 if lod == 0 else 2):
        a = rng.uniform(0, 2 * math.pi)
        rr = (rng.uniform(1.0, 2.4) * r[0] / 10.0 + 0.6, rng.uniform(0.9, 1.9) * r[1] / 10.0 + 0.5, rng.uniform(0.6, 1.4) * r[2] / 10.0 + 0.4)
        cstone(b, (r[0] * rng.uniform(0.9, 1.1) * math.cos(a), r[1] * rng.uniform(0.9, 1.1) * math.sin(a), 0.0), rr,
               8 if lod == 0 else 5, 8 if lod == 0 else 4, seed + 10 + k, bands=1.5, amp=0.12, chips=3)
    return b


def hd_mesa_s(lod):  # noqa: F811
    return mesa2(lod, (8.0, 6.0, 10.0), 311, 0.8, (1.0, 0.4), (22, 26))


def hd_mesa_m(lod):  # noqa: F811
    return mesa2(lod, (14.0, 11.0, 17.0), 321, 0.82, (-1.6, 0.8), (28, 34))


def hd_mesa_l(lod):  # noqa: F811
    return mesa2(lod, (22.0, 17.0, 27.0), 331, 0.8, (2.4, -1.0), (32, 40))


def mb_mirror(src):
    """Mirror across local X (Roblox X): reversed winding keeps normals outward."""
    b = MB()
    for pts, fam, uv in src.faces:
        np_ = [(-p[0], p[1], p[2]) for p in reversed(pts)]
        if uv and uv[0] == "st":
            uv = ("st", list(reversed(uv[1])))
        b.faces.append((np_, fam, uv))
    return b


def tex_cliff(n):
    """24-stud tiling cliff sandstone: 14 strata of uneven thickness (0.35..1.9 relative), wavy tilt, per-band hardness
    (hard bands stand proud with a bevel, soft bands recess with an undercut), macro colour layer (warm red <-> pale,
    low frequency, independent of the bands), vertical varnish streaks, and a fine grain + joint detail normal at a
    different scale from the bands."""
    np = K._np()
    X, Y = K._grid(n)
    r = random.Random(4401)
    nb = 14
    w = np.array([r.uniform(0.35, 1.9) for _ in range(nb)], dtype=np.float32)
    cum = np.concatenate([[0.0], np.cumsum(w) / w.sum()]).astype(np.float32)
    warp = K.pnoise(n, 4402, beta=1.9, kmin=1)
    u = Y + 0.035 * warp + 0.045 * np.sin(2 * np.pi * X + 0.7) + 0.02 * np.sin(2 * np.pi * 2 * X + 2.1) * (1 + 0.5 * K.pnoise(n, 4403, beta=2.2, kmin=1))
    t = u - np.floor(u)
    bid = np.clip(np.searchsorted(cum, t, side="right") - 1, 0, nb - 1)
    lo, wd = cum[bid], (cum[bid + 1] - cum[bid])
    fr = (t - lo) / np.maximum(wd, 1e-6)
    pal = np.array([K.palette.hex_to_srgb(h) for h in ("#C98B5C", "#D9A36F", "#B97650", "#E2B585", "#C4835A", "#AE6C49",
                                                        "#D49C6A", "#CF9462", "#E8C08F", "#BB7B55", "#D8A877", "#C07D56",
                                                        "#DDAE7D", "#B5714E")], dtype=np.float32)
    hard = np.array([r.uniform(0.0, 1.0) for _ in range(nb)], dtype=np.float32)
    avg = pal.mean(0)
    contrast = 0.35 + 0.45 * K._ss(-1.2, 1.2, K.pnoise(n, 4411, beta=2.0, kmin=1))   # bands fade in and out
    col = (avg + (pal[bid] - avg) * contrast[..., None]) * (1.0 + 0.05 * K.pnoise(n, 4404, beta=1.1, kmin=6))[..., None]
    macro = K.pnoise(n, 4405, beta=2.3, kmin=1)
    col = K._mix(col, col * K._hex("#C46A45") / K._hex("#D49C6A"), K._ss(0.2, 1.6, macro) * 0.35)
    col = K._mix(col, K._hex("#DDB88E"), K._ss(-0.3, -1.6, macro) * 0.2)
    streak = K._ss(0.7, 2.3, K.pnoise(n, 4406, beta=1.0, kmin=3, ax=1.0, ay=14.0))
    col = K._mix(col, K._hex("#7E4E33"), streak * 0.3)
    fine = K.pnoise(n, 4407, beta=0.4, kmin=110)
    joints = K._ss(0.05, 0.0, np.abs(K.pnoise(n, 4408, beta=1.3, kmin=4, ax=1.0, ay=5.0))) * K._ss(0.2, 1.4, K.pnoise(n, 4409, beta=1.6, kmin=2))
    pits = K._ss(1.9, 2.8, K.pnoise(n, 4410, beta=0.2, kmin=90))
    edge = K._ss(0.0, 0.14, fr) * K._ss(0.0, 0.14, 1.0 - fr)
    under = K._ss(0.25, 0.0, fr) * (1.0 - hard[bid])
    hb = hard[bid]
    lam = np.sin(2 * np.pi * (t * nb * 6.0)) * 0.5 * (1.0 - hb)
    col = K._mix(col, col * 0.72, under * 0.8)
    col = col * (1.0 + 0.035 * lam + 0.04 * fine)[..., None]
    col = K._mix(col, K._hex("#5A3826"), joints * 0.65)
    col = K._mix(col, K._hex("#6A4230"), pits * 0.5)
    h = 1.2 * hb * edge + 0.4 * edge - 0.9 * under + 0.08 * lam + 0.22 * fine - 0.8 * joints - 0.5 * pits
    rough = np.clip(0.86 + 0.05 * (1 - hb) - 0.04 * streak + 0.04 * joints, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.38), rough


V2_ASSETS = ["hd_cliff_straight", "hd_cliff_corner", "hd_cliff_end", "hd_mesa_s", "hd_mesa_m", "hd_mesa_l"]
V2_MIRRORED = ["hd_cliff_straight", "hd_cliff_end", "hd_mesa_m", "hd_mesa_l"]


def cliff_textures(tex_dir, regen=False):
    for key, f in CLIFF_TEX.items():
        K.TEXSETS[CLIFF][key] = os.path.join(tex_dir, f)
    if regen or any(not os.path.exists(os.path.join(tex_dir, f)) for f in CLIFF_TEX.values()):
        c, nm, r = tex_cliff(K.TEX_SIZE)
        for key, arr, nc in (("Color", c, False), ("Normal", nm, True), ("Roughness", r, True)):
            K.save_png(os.path.join(tex_dir, CLIFF_TEX[key]), arr, nc)


def run_cliffs_v2(args):
    """Only the v2 cliff / mesa assets (+ mirrored variants): FBX LOD0/LOD1, one merged upload FBX
    (hollow_cliffs_v2_kit.fbx), hollow_cliffs_v2_PartCentres.json, report, preview."""
    import bpy  # noqa: F401
    import pbr_bake
    out = os.path.abspath(args.out)
    crumb_tex = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    den_tex = os.path.join(out, "den", "textures")
    folder = os.path.join(out, NAME)
    tex = os.path.join(folder, "textures")
    os.makedirs(tex, exist_ok=True)
    pbr_bake.clear_scene()
    S.register_textures(den_tex, crumb_tex)
    cliff_textures(tex, regen=args.regen_textures)
    builders = {n: BUILDERS[n] for n in V2_ASSETS}
    for n in V2_MIRRORED:
        builders[n + "_mir"] = (lambda f: (lambda lod: mb_mirror(f(lod))))(BUILDERS[n])
    kit, entries, rows, inst = [], [], {}, {}
    for n, f in builders.items():
        m0, m1 = f(0), f(1)
        coll = H.make_collection(n)
        o0 = K.build_objects(m0, n, coll, crumb_tex)
        o1 = K.build_objects(m1, n, coll, crumb_tex, suffix="_LOD1")
        H.hide(list(o1.values()))
        K.export_objects(list(o0.values()), os.path.join(folder, n + ".fbx"), embed=False)
        K.export_objects(list(o1.values()), os.path.join(folder, n + "_LOD1.fbx"), embed=False)
        kit.extend(o0.values())
        inst[n] = o0
        entries.extend(H.part_entries(m0, n))
        bb = H.bounds(m0)
        rows[n] = dict(meshparts=len(o0), tris_lod0=sum(K.tri_count(o) for o in o0.values()),
                       tris_lod1=sum(K.tri_count(o) for o in o1.values()),
                       size_roblox=[round(bb["x"][1] - bb["x"][0], 2), round(bb["z"][1] - bb["z"][0], 2), round(bb["y"][1] - bb["y"][0], 2)])
    K.export_objects(kit, os.path.join(folder, "hollow_cliffs_v2_kit.fbx"), embed=False)
    H.part_centres_json(os.path.join(folder, "hollow_cliffs_v2_PartCentres.json"), entries,
                        "offsets from each asset pivot (bottom centre); Roblox axes; v2 cliffs/mesas + _mir variants")
    with open(os.path.join(folder, "hollow_cliffs_v2_report.json"), "w") as fh:
        json.dump(dict(assets=rows, texture=dict(CLIFF_TEX, tiling_studs=K.TILING[CLIFF], size=K.TEX_SIZE)), fh, indent=2)
    print(json.dumps(rows))
    if not args.no_previews:
        cam, text, stage = H.setup_preview(crumb_tex, (-120, 120, -120, 120), sidewalk_fam=SAND)
        for o in kit:
            o.hide_render = True

        def put(name, x, y, yaw=0.0):
            for o in inst[name].values():
                ob = bpy.data.objects.new(o.name + "_i", o.data)
                ob.location = (x, y, 0.0)
                ob.rotation_euler = (0, 0, math.radians(yaw))
                stage.objects.link(ob)
        for k, nm in enumerate(["hd_cliff_straight", "hd_cliff_straight_mir", "hd_cliff_straight", "hd_cliff_straight_mir"]):
            put(nm, -48 + 32 * k, 40.0)
        put("hd_cliff_end", -64, 40.0)
        put("hd_mesa_l", 10, 0, 30)
        put("hd_mesa_m_mir", -40, 5, 0)
        put("hd_mesa_s", 40, -10, 60)
        H.render_view(cam, (20, -95, 30), (0, 20, 10), 32, os.path.join(out, "previews", "hollow_cliffs_v2.png"))
    return 0


# =============================================================== registry
ASSETS = [  # name, builder, LOD0 budget, category
    ("hd_mesa_s", hd_mesa_s, 2500, "edge"), ("hd_mesa_m", hd_mesa_m, 3200, "edge"), ("hd_mesa_l", hd_mesa_l, 4000, "edge"),
    ("hd_cliff_straight", hd_cliff_straight, 3000, "edge"), ("hd_cliff_corner", hd_cliff_corner, 3000, "edge"),
    ("hd_cliff_end", hd_cliff_end, 1600, "edge"), ("hd_canyon_arch", hd_canyon_arch, 3000, "edge"),
    ("hd_dune_a", hd_dune_a, 600, "edge"), ("hd_dune_b", hd_dune_b, 600, "edge"), ("hd_dune_c", hd_dune_c, 600, "edge"),
    ("hd_sand_drift", hd_sand_drift, 400, "edge"),
    ("hd_dead_tree", hd_dead_tree, 1200, "plant"), ("hd_desert_willow", hd_desert_willow, 1500, "plant"),
    ("hd_ocotillo", hd_ocotillo, 900, "plant"), ("hd_prickly_pear", hd_prickly_pear, 1000, "plant"),
    ("hd_barrel_cactus", hd_barrel_cactus, 700, "plant"), ("hd_wildflowers_a", hd_wildflowers_a, 200, "plant"),
    ("hd_wildflowers_b", hd_wildflowers_b, 200, "plant"), ("hd_grass_tuft", hd_grass_tuft, 60, "plant"),
    ("hd_driftwood", hd_driftwood, 500, "prop"), ("hd_log_pile", hd_log_pile, 400, "prop"),
    ("hd_wagon", hd_wagon, 2500, "prop"), ("hd_boardwalk_straight", hd_boardwalk_straight, 300, "prop"),
    ("hd_boardwalk_corner", hd_boardwalk_corner, 200, "prop"), ("hd_boardwalk_steps", hd_boardwalk_steps, 200, "prop"),
    ("hd_lantern_hanging", hd_lantern_hanging, 200, "prop"), ("hd_lantern_post", hd_lantern_post, 500, "prop"),
    ("hd_shade_sail_a", hd_shade_sail_a, 500, "prop"), ("hd_shade_sail_b", hd_shade_sail_b, 600, "prop"),
    ("hd_clay_pot_a", hd_clay_pot_a, 400, "prop"), ("hd_clay_pot_b", hd_clay_pot_b, 300, "prop"),
    ("hd_clay_pot_c", hd_clay_pot_c, 400, "prop"), ("hd_wind_chime", hd_wind_chime, 400, "prop"),
    ("hd_signpost_a", hd_signpost_a, 300, "prop"), ("hd_signpost_crumbton", hd_signpost_crumbton, 400, "prop"),
    ("hd_cookie_crates", hd_cookie_crates, 1200, "snack"), ("hd_honey_jar", hd_honey_jar, 900, "snack"),
    ("hd_sugar_sacks", hd_sugar_sacks, 1200, "snack"),
    ("hd_trolley_station_town", hd_trolley_station_town, 3000, "hub"),
    ("hd_trolley_station_ranger", hd_trolley_station_ranger, 3000, "hub"),
    ("hd_trolley_deck", hd_trolley_deck, 150, "hub"),
    ("hd_market_stall_a", hd_market_stall_a, 2500, "hub"), ("hd_market_stall_b", hd_market_stall_b, 2500, "hub"),
    ("hd_market_stall_c", hd_market_stall_c, 2500, "hub"), ("hd_notice_board", hd_notice_board, 800, "hub"),
    ("hd_gadget_burrow", hd_gadget_burrow, 4000, "hub"), ("hd_workbench", hd_workbench, 800, "hub"),
    ("hd_bench", hd_bench, 300, "hub"), ("hd_arrival_arch", hd_arrival_arch, 1500, "hub"),
]
BUILDERS = {n: f for n, f, _, _ in ASSETS}
_POSTS = [("Post%d" % i, x - 0.3, y - 0.3, 0.0, x + 0.3, y + 0.3, 11.0) for i, (x, y) in
          enumerate(((-11.4, 5.2), (11.4, 5.2), (-11.4, -5.2), (11.4, -5.2)))]
HUB_COLLISION = {
    "hd_trolley_station_town": [("Deck", -12.0, -6.0, 0.0, 12.0, 6.0, 1.0), ("Hut", 7.4, 0.8, 1.0, 11.8, 5.4, 9.4)] + _POSTS,
    "hd_trolley_station_ranger": [("Deck", -12.0, -6.0, 0.0, 12.0, 6.0, 1.0), ("Hut", -11.8, 0.8, 1.0, -7.4, 5.4, 9.4)] + _POSTS,
    "hd_trolley_deck": [("Deck", -2.0, -6.0, 0.0, 2.0, 6.0, 1.0)],
    "hd_market_stall_a": [("Counter", -8.2, -2.2, 0.0, 8.2, 2.0, 4.05), ("Back", -8.0, 9.0, 0.0, 8.0, 10.8, 11.4),
                          ("WingL", -8.0, 2.4, 0.0, -7.0, 9.0, 6.0), ("WingR", 7.0, 2.4, 0.0, 8.0, 9.0, 6.0)],
    "hd_market_stall_b": [("Counter", -8.2, -2.2, 0.0, 8.2, 2.0, 4.05), ("Back", -7.8, 8.8, 0.0, 7.8, 9.4, 9.0)],
    "hd_market_stall_c": [("Counter", -8.2, -2.2, 0.0, 8.2, 2.0, 4.05), ("Alcove", -7.6, 6.4, 0.0, 7.6, 12.4, 10.0)],
    "hd_notice_board": [("PostL", -7.8, -0.4, 0.0, -7.0, 0.4, 15.0), ("PostR", 7.0, -0.4, 0.0, 7.8, 0.4, 15.0),
                        ("Board", -7.3, -0.35, 5.7, 7.3, 0.35, 14.3)],
    "hd_gadget_burrow": [("Hill", -9.6, 2.6, 0.0, 9.6, 15.6, 9.4), ("Counter", -6.3, -2.3, 0.0, 6.3, 2.3, 4.05)],
    "hd_workbench": [("Bench", -4.0, -2.0, 0.0, 4.0, 2.0, 3.5), ("Pegboard", -4.0, 1.8, 3.5, 4.0, 2.0, 8.2)],
    "hd_bench": [("Seat", -4.0, -1.2, 0.0, 4.0, 1.4, 2.0)],
    "hd_arrival_arch": [("PierL", -9.5, -2.0, 0.0, -6.0, 2.0, 16.0), ("PierR", 6.0, -2.0, 0.0, 9.5, 2.0, 16.0),
                        ("Top", -9.5, -2.0, 14.0, 9.5, 2.0, 17.8)],
}
# hub placements (Roblox world, ground pivot; yaw = CFrame.Angles(0, math.rad(yaw), 0)) from BuildHollowLayout.luau markers
HUB_LAYOUT = [
    ("hd_trolley_station_town", (36, 0, -60), 0, "TrolleyPad pad_town (10 x 10) at the deck centre; rails behind at z -70"),
    ("hd_trolley_station_ranger", (0, 0, -60), 0, "TrolleyPad pad_ranger at the deck centre"),
    ("hd_trolley_deck", (-18, 0, -60), 0, "filler"), ("hd_trolley_deck", (-14, 0, -60), 0, "filler"),
    ("hd_trolley_deck", (14, 0, -60), 0, "filler"), ("hd_trolley_deck", (18, 0, -60), 0, "filler"),
    ("hd_trolley_deck", (22, 0, -60), 0, "filler"), ("hd_trolley_deck", (50, 0, -60), 0, "filler"),
    ("hd_market_stall_a", (56, 0, -24), 0, "HollowMarket counter (16 x 4 x 4, faces +Z lane)"),
    ("hd_market_stall_b", (38, 0, -24), 0, "extra stall"), ("hd_market_stall_c", (20, 0, -24), 0, "extra stall"),
    ("hd_notice_board", (56, 0, 30), 0, "UpgradeBoard (14 x 8, centre 10 high, label on +Z)"),
    ("hd_gadget_burrow", (-56, 0, -40), 90, "GadgetBurrow counter faces east"),
    ("hd_workbench", (-30, 0, -40), 0, "GadgetBench faces south"),
    ("hd_bench", (-20, 0, 52), 180, "hub bench 1"), ("hd_bench", (-58, 0, 18), 270, "hub bench 2"),
    ("hd_bench", (30, 0, 56), 180, "hub bench 3"), ("hd_bench", (-254, 0, 24), 180, "ring bench 4"),
    ("hd_bench", (-254, 0, -24), 0, "ring bench 5"),
    ("hd_arrival_arch", (32, 0, 0), 90, "spawn arrival gate between the HollowSpawns (x 0..16) and TunnelArrival (48, 0)"),
]
# text plates: (asset, Roblox offset from pivot to the plate centre, size w x h, face, text)
HUB_PLATES = [
    ("hd_trolley_station_town", (0, 9.55, 6.8), (13.6, 1.3), "+Z (front)", "TOWN TROLLEY - TO CRUMBTON"),
    ("hd_trolley_station_ranger", (0, 9.55, 6.8), (13.6, 1.3), "+Z (front)", "RANGER TROLLEY"),
    ("hd_market_stall_a", (0, 12.1, -9.55), (8.6, 1.6), "+Z (front)", "HOLLOW MARKET"),
    ("hd_market_stall_b", (0, 7.95, 3.9), (7.6, 0.9), "+Z (front)", "SNACK SWAP (or any)"),
    ("hd_market_stall_c", (0, 4.8, 2.6), (7.6, 1.3), "+Z (front)", "SWEETS (or any)"),
    ("hd_notice_board", (0, 10.0, 0.25), (13.6, 7.6), "+Z (front)", "UPGRADES (SurfaceGui board)"),
    ("hd_gadget_burrow", (0, 8.1, -1.95), (5.6, 1.2), "+Z (front, before the yaw 90 turn)", "GADGET BURROW"),
    ("hd_workbench", (0, 7.7, -1.75), (4.6, 0.8), "+Z (front)", "GADGET BENCH"),
    ("hd_arrival_arch", (0, 14.6, 2.4), (8.6, 1.2), "+Z (front)", "THE HOLLOW"),
]
BUDGET = {n: b for n, _, b, _ in ASSETS}
MESHPART_MAX_TRIS = 4000
NO_COLLISION = {"hd_dune_a", "hd_dune_b", "hd_dune_c", "hd_sand_drift", "hd_wildflowers_a", "hd_wildflowers_b", "hd_grass_tuft",
                "hd_lantern_hanging", "hd_wind_chime", "hd_boardwalk_steps"}
HULL = {"hd_dune_a", "hd_dune_b", "hd_dune_c", "hd_sand_drift", "hd_boardwalk_steps"}


def collision_boxes(n, mb):
    if n in NO_COLLISION:
        return []
    bb = H.bounds(mb)
    (x0, x1), (y0, y1), (z0, z1) = bb["x"], bb["y"], bb["z"]
    if n == "hd_cliff_straight":
        return [("Wall", -16.0, -5.0, 0.0, 16.0, 1.0, CH)]
    if n == "hd_cliff_end":
        return [("High", -8.0, -5.0, 0.0, 0.0, 1.0, CH * 0.8), ("Low", -16.0, -4.0, 0.0, -8.0, 1.0, CH * 0.3)]
    if n == "hd_cliff_corner":
        return [("A", -14.0, 13.0, 0.0, 0.0, 21.0, CH), ("B", -21.0, 0.0, 0.0, -13.0, 14.0, CH), ("C", -16.0, 9.0, 0.0, -9.0, 16.0, CH)]
    if n == "hd_canyon_arch":
        return [("LegL", -11.5, -2.8, 0.0, -5.2, 2.8, 11.0), ("LegR", 5.2, -2.8, 0.0, 11.5, 2.8, 11.0),
                ("Span", -11.0, -2.5, 11.0, 11.0, 2.5, 18.0)]
    if n.startswith("hd_boardwalk"):
        return [("Deck", x0, y0, 0.0, x1, y1, BW_Z)]
    if n in ("hd_shade_sail_a", "hd_shade_sail_b", "hd_lantern_post", "hd_signpost_a", "hd_signpost_crumbton"):
        return [("Post", -0.35, -0.35, 0.0, 0.35, 0.35, 8.0)]
    hub = HUB_COLLISION.get(n)
    if hub:
        return hub
    if n == "hd_ocotillo":
        return [("Base", -0.7, -0.7, 0.0, 0.7, 0.7, 2.0)]
    if n in ("hd_dead_tree", "hd_desert_willow"):
        return [("Trunk", -0.7, -0.7, 0.0, 0.7, 0.7, 6.0)]
    sh = 0.85 if n.startswith(("hd_mesa", "hd_prickly", "hd_barrel")) else 1.0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2 * sh, (y1 - y0) / 2 * sh
    return [("Body", cx - hx, cy - hy, 0.0, cx + hx, cy + hy, z1 * (0.92 if sh < 1 else 1.0))]


# =============================================================== textures
def _props_region(name, s, seed):
    np = K._np()
    X, Y = K._grid(s)
    one = np.ones_like(X)
    fine = K.pnoise(s, seed, beta=0.6, kmin=24)
    mid = K.pnoise(s, seed + 1, beta=1.4, kmin=2)
    hx = K._hex
    metal, tgt, h = 0.0 * one, 0.18, 0.0 * one
    if name == "cookie":
        col = hx("#C98A4C") * (1 + 0.08 * mid + 0.06 * fine)[..., None] * one[..., None]
        edge = K._ss(0.3, 0.5, np.sqrt((X - 0.5) ** 2 + (Y - 0.5) ** 2))
        col = K._mix(col, hx("#9A5E2E") * one[..., None], edge * 0.6)
        chips = K._ss(1.6, 2.3, K.pnoise(s, seed + 2, beta=0.9, kmin=8))
        crack = K._ss(0.06, 0.0, np.abs(K.pnoise(s, seed + 3, beta=1.2, kmin=4)))
        col = K._mix(col, hx("#4A2C1E") * one[..., None], chips)
        col = K._mix(col, hx("#8E5730") * one[..., None], crack * 0.6)
        col = K._mix(col, hx("#F2E2C0") * one[..., None], K._ss(2.2, 2.8, K.pnoise(s, seed + 4, beta=0.2, kmin=80)) * 0.7)
        h, rough = 0.6 * chips - 0.6 * crack + 0.3 * mid, 0.75 - 0.2 * chips
    elif name == "honey":
        col = K._mix(hx("#C9761A") * one[..., None], hx("#F3BE45") * one[..., None], K._ss(0.0, 1.0, Y))
        col = K._mix(col, hx("#FFF1B8") * one[..., None], K._ss(0.04, 0.0, np.abs(X - 0.28)) * 0.7)
        col = col * (1 + 0.04 * mid)[..., None]
        h, rough = 0.1 * mid, 0.12 + 0.05 * fine
    elif name == "gingham":
        cx_ = (np.sin(X * 2 * np.pi * 8) > 0).astype(np.float32)
        cy_ = (np.sin(Y * 2 * np.pi * 8) > 0).astype(np.float32)
        t = (cx_ + cy_) / 2.0
        col = K._mix(hx("#F4ECDF") * one[..., None], hx("#C4433C") * one[..., None], t * 0.85)
        weave = np.sin(X * 2 * np.pi * 96) * np.sin(Y * 2 * np.pi * 96)
        col = col * (1 + 0.04 * weave)[..., None]
        h, rough = 0.4 * weave, 0.85 * one
    elif name == "sugar":
        sp = K._ss(1.8, 2.6, K.pnoise(s, seed + 2, beta=0.1, kmin=90))
        col = hx("#EFEBE2") * (1 + 0.04 * fine)[..., None] * one[..., None]
        col = K._mix(col, hx("#FFFFFF") * one[..., None], sp)
        h, rough = 0.6 * fine + sp, 0.5 - 0.25 * sp
    elif name == "candy":
        st_ = K._ss(-0.2, 0.2, np.sin((X + Y) * 2 * np.pi * 4))
        col = K._mix(hx("#F7F0EA") * one[..., None], hx("#E5527A") * one[..., None], st_)
        h, rough = 0.1 * fine, 0.2 * one
    elif name == "burlap":
        w = np.sin(X * 2 * np.pi * 48) * np.sin(Y * 2 * np.pi * 48)
        col = hx("#B49A6B") * (1 + 0.1 * w + 0.06 * mid + 0.05 * fine)[..., None] * one[..., None]
        col = K._mix(col, hx("#EEE6D6") * one[..., None], K._ss(1.2, 2.2, K.pnoise(s, seed + 2, beta=1.0, kmin=4)) * 0.25)
        h, rough, tgt = 0.8 * w, 0.95 * one, 0.3
    elif name in ("wood_bleached", "bark", "ocotillo"):
        g = K.pnoise(s, seed + 2, beta=0.9, kmin=3, ax=10.0, ay=1.0)
        fg = K.pnoise(s, seed + 3, beta=0.5, kmin=20, ax=8.0, ay=1.0)
        base = {"wood_bleached": "#BDB5A6", "bark": "#6F5F4F", "ocotillo": "#7D8762"}[name]
        dark = {"wood_bleached": "#7E766A", "bark": "#3F342A", "ocotillo": "#55603F"}[name]
        col = hx(base) * (1 + 0.1 * g + 0.06 * fg)[..., None] * one[..., None]
        col = K._mix(col, hx(dark) * one[..., None], K._ss(0.9, 2.2, g) * 0.7)
        if name == "ocotillo":
            th = K._ss(2.0, 2.7, K.pnoise(s, seed + 4, beta=0.1, kmin=60))
            col = K._mix(col, hx("#5A3A2A") * one[..., None], th)
            h = 0.3 * g + th
        else:
            h = 0.5 * g + 0.3 * fg
        rough = 0.88 * one
    elif name in ("paint_red", "paint_blue"):
        g = K.pnoise(s, seed + 2, beta=0.9, kmin=3, ax=10.0, ay=1.0)
        wood = hx("#A69C8A") * (1 + 0.1 * g)[..., None] * one[..., None]
        paint = hx("#B5675A" if name == "paint_red" else "#6E8DA0") * (1 + 0.05 * fine)[..., None] * one[..., None]
        paint = K._mix(paint, hx("#E6D8C4") * one[..., None], K._ss(-0.5, 1.5, mid) * 0.35)
        peel = K._ss(0.9, 1.3, K.pnoise(s, seed + 3, beta=1.1, kmin=4) + 0.4 * g)
        col = K._mix(paint, wood, peel)
        fy = Y * 4 - np.floor(Y * 4)
        gap = K._ss(0.05, 0.0, np.minimum(fy, 1 - fy))
        col = K._mix(col, hx("#3E352C") * one[..., None], gap * 0.8)
        h, rough = 0.3 * g + 0.3 * (1 - peel) - gap, 0.7 + 0.15 * peel
    elif name in ("brass", "iron_dark"):
        br = K.pnoise(s, seed + 2, beta=0.8, kmin=4, ax=1.0, ay=12.0)
        col = hx("#B08D57" if name == "brass" else "#3A3734") * (1 + 0.06 * br + 0.04 * fine)[..., None] * one[..., None]
        if name == "iron_dark":
            col = K._mix(col, hx("#7A4A2E") * one[..., None], K._ss(1.0, 2.2, K.pnoise(s, seed + 3, beta=1.2, kmin=3)) * 0.4)
        metal = 0.95 * one if name == "brass" else 0.75 * one
        h, rough = 0.2 * br, (0.32 if name == "brass" else 0.55) + 0.05 * fine
    elif name == "sign_blank":
        g = K.pnoise(s, seed + 2, beta=0.9, kmin=3, ax=10.0, ay=1.0)
        edge = K._ss(0.07, 0.02, np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y)))
        col = hx("#D9C8A2") * (1 + 0.05 * g + 0.04 * fine)[..., None] * one[..., None]
        col = K._mix(col, hx("#A88D62") * one[..., None], K._ss(0.8, 2.0, g) * 0.25 + edge * 0.6)
        h, rough = 0.2 * g, 0.8 * one
    elif name == "pad":
        fx, fy = (X * 6) % 1.0, (Y * 7 + 0.5 * (np.floor(X * 6) % 2)) % 1.0
        dots = K._ss(0.11, 0.07, np.sqrt((fx - 0.5) ** 2 + ((fy - 0.5) / 1.2) ** 2))
        col = hx("#6E9A4E") * (1 + 0.08 * mid + 0.05 * fine)[..., None] * one[..., None]
        col = K._mix(col, hx("#8E6A4A") * one[..., None], dots)
        col = K._mix(col, hx("#9A7A9A") * one[..., None], K._ss(0.35, 0.5, np.abs(Y - 0.5)) * 0.3)
        h, rough = 0.6 * dots + 0.2 * mid, 0.55 * one
    elif name == "barrel":
        rib = np.sin(X * 2 * np.pi * 12)
        fy = (Y * 10) % 1.0
        spines = K._ss(0.14, 0.06, np.sqrt((((X * 12 + 0.25) % 1.0) - 0.5) ** 2 + (fy - 0.5) ** 2 * 0.6))
        col = hx("#5B8A47") * (1 + 0.12 * rib)[..., None] * one[..., None]
        col = K._mix(col, hx("#B5543A") * one[..., None], spines)
        h, rough = 0.6 * rib + 0.5 * spines, 0.55 * one
    else:
        raise ValueError(name)
    return np.clip(col, 0, 1), h * one, np.clip(rough * one, 0, 1), np.clip(metal * one, 0, 1), tgt


def tex_props(n):
    np = K._np()
    s = n // K.ATLAS_GRID
    col = np.zeros((n, n, 3), np.float32)
    nrm = np.zeros((n, n, 3), np.float32)
    rough = np.zeros((n, n), np.float32)
    metal = np.zeros((n, n), np.float32)
    for i, name in enumerate(PROPS_REGIONS):
        c, h, r, m, tgt = _props_region(name, s, 2100 + i * 19)
        cx, ry = i % K.ATLAS_GRID, K.ATLAS_GRID - 1 - i // K.ATLAS_GRID
        sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 1) * s))
        col[sl], rough[sl], metal[sl] = c, r, m
        nrm[sl] = K.normal_map(h, tgt)
    return col, nrm, rough, metal


# =============================================================== run
def run_dry():
    m0 = {n: f(0) for n, f, _, _ in ASSETS}
    m1 = {n: f(1) for n, f, _, _ in ASSETS}
    errs = []
    print("Hollow dressing kit (dry run)")
    for n, _, bud, cat in ASSETS:
        g = K.groups_of(m0[n])
        print("  %-24s %-6s LOD0 %5d LOD1 %5d budget %5d %s" % (n, cat, m0[n].tris(), m1[n].tris(), bud, g))
        if m0[n].tris() > bud:
            errs.append("%s LOD0 %d > %d" % (n, m0[n].tris(), bud))
        if max(g.values()) > MESHPART_MAX_TRIS:
            errs.append("%s MeshPart > %d" % (n, MESHPART_MAX_TRIS))
        if len(collision_boxes(n, m0[n])) > 8:
            errs.append("%s collision > 8" % n)
    print("  total unique LOD0 %d" % sum(m.tris() for m in m0.values()))
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    crumb_tex = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    den_tex = os.path.join(out, "den", "textures")
    folder = os.path.join(out, NAME)
    tex = os.path.join(folder, "textures")
    os.makedirs(tex, exist_ok=True)
    pbr_bake.clear_scene()
    S.register_textures(den_tex, crumb_tex)
    S.generate_textures(den_tex, regen=args.regen_textures)
    cliff_textures(tex, regen=args.regen_textures)                 # v2 HollowCliff set (cliffs / mesas)
    c, a, nm, r = S.tex_scrub(S.SCRUB_SIZE)                      # scrub atlas now carries grass / flower / willow cards
    S.save_rgba(os.path.join(den_tex, S.NEW_TEX[S.SCRUB]["Color"]), c, a)
    K.save_png(os.path.join(den_tex, S.NEW_TEX[S.SCRUB]["Normal"]), nm, True)
    K.save_png(os.path.join(den_tex, S.NEW_TEX[S.SCRUB]["Roughness"]), r, True)
    for key, f in PROPS_TEX.items():
        K.TEXSETS[PROPS][key] = os.path.join(tex, f)
    if args.regen_textures or any(not os.path.exists(os.path.join(tex, f)) for f in PROPS_TEX.values()):
        c, nm, r, m = tex_props(K.TEX_SIZE)
        for key, arr, nc in (("Color", c, False), ("Normal", nm, True), ("Roughness", r, True), ("Metalness", m, True)):
            K.save_png(os.path.join(tex, PROPS_TEX[key]), arr, nc)
    errs, rows, paths, objs, centres = [], {}, {}, {}, {}
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    m0 = {n: f(0) for n, f, _, _ in ASSETS}
    m1 = {n: f(1) for n, f, _, _ in ASSETS}
    for n, _, bud, cat in ASSETS:
        coll = H.make_collection(n)
        o0 = K.build_objects(m0[n], n, coll, crumb_tex)
        o1 = K.build_objects(m1[n], n, coll, crumb_tex, suffix="_LOD1")
        H.hide(list(o1.values()))
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, n + ".fbx"), os.path.join(folder, n + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=False)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths[n], paths[n + "_LOD1"] = p0, p1
        bb = H.bounds(m0[n])
        rows[n] = dict(category=cat, budget=bud, meshparts=len(o0), parts={o.name: K.tri_count(o) for o in o0.values()},
                       tris_lod0=t(o0), tris_lod1=t(o1),
                       size_roblox=[round(bb["x"][1] - bb["x"][0], 2), round(bb["z"][1] - bb["z"][0], 2), round(bb["y"][1] - bb["y"][0], 2)])
        if rows[n]["tris_lod0"] > bud:
            errs.append("%s LOD0 %d > %d" % (n, rows[n]["tris_lod0"], bud))
        if max(rows[n]["parts"].values()) > MESHPART_MAX_TRIS:
            errs.append("%s MeshPart > %d tris" % (n, MESHPART_MAX_TRIS))
        objs[n] = (coll, o0)
        centres[n] = H.part_entries(m0[n], n)
    S.scrub_material_alpha()
    note = "offsets from each asset pivot (bottom centre; hanging pieces: hook at the top); Roblox axes"
    col = {n: S.rb_boxes(collision_boxes(n, m0[n])) for n in BUILDERS}
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note=note, boxes=col, hull_meshes=sorted(HULL),
                       rules="box Parts: anchored, invisible, CanTouch false. hull_meshes: walkable ground pieces, use the "
                             "MeshPart itself with CanCollide true, CollisionFidelity Hull (no box). Plants/flowers/chimes: none."),
                  fh, indent=2)
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), [e for v in centres.values() for e in v], note,
                        lod1={n: H.part_entries(m1[n], n, "_LOD1") for n in BUILDERS})

    def plates(boards):
        outp = []
        for x0, x1, zc, h, right in boards:
            info = arrow_board(MB(), x0, x1, zc, h, right)
            cx_ = info["centre"][0]
            for face, z_off in (("Front (local +Z, Blender -Y)", 0.16), ("Back (local -Z)", -0.16)):
                outp.append(dict(face=face, centre=[round(cx_, 3), round(zc, 3), z_off], size=[round(info["size"][0], 2), round(info["size"][1], 2)],
                                 points="+X" if right else "-X"))
        return outp
    layout = dict(
        conventions=__doc__.split("Conventions:")[1].split("Outputs")[0].strip(),
        cliffs=dict(tile_length=CL, height=CH, straight="x -16..16, tile at 32-stud pitch along local X, back line local Roblox z -1",
                    corner="pivot = arc centre; joins straight pivots at (16, 0, -19) yaw 0 and (-19, 0, 16) yaw 90 (Roblox studs)",
                    end="x -16..0; place at the straight pivot + (-16, 0, 0) on its -X end (mirror with yaw 180 for the +X end)"),
        signposts=dict(hd_signpost_a=plates(SIGN_A), hd_signpost_crumbton=plates(SIGN_B),
                       crumbton_text=["TO CRUMBTON (top board, points +X)", "blank / 'DENS' (lower board, points -X)"],
                       plate="invisible Part sized to 'size' x 0.05, SurfaceGui on the outward face, AlwaysOnTop false"),
        hub=dict(note="Hub gameplay spots from tools/studio/BuildHollowLayout.luau; markers stay (invisible), these are the "
                      "visuals. Keep-clear: trolley pads 10 x 10 at deck centres, stall counters at the marker, gate opening "
                      "12 w x 14 h.",
                 placements=[dict(mesh=m, position=list(pos), yaw_deg=yaw, note=nt) for m, pos, yaw, nt in HUB_LAYOUT],
                 text_plates=[dict(mesh=m, offset=list(o), size=list(sz), face=fc, text=tx) for m, o, sz, fc, tx in HUB_PLATES]),
        lights=dict(meshparts="*_Bulbs (lantern glass): Neon 255,214,150 + PointLight Range 12, Brightness 0.8, Shadows false"),
        alpha=dict(meshparts="*_HollowScrub (willow, ocotillo leaves, wildflowers, grass tufts): SurfaceAppearance AlphaMode "
                             "Transparency with hollow_scrub_Color.png (RGBA 512), MeshPart.DoubleSided true"),
        motion=["hd_wind_chime: client sway 2-4 deg, tubes are one MeshPart", "hd_shade_sail_*: static",
                "dunes / drift: CollisionFidelity Hull, walkable"],
        import_checklist=S.__doc__.split("Studio 3D Importer checklist (also in _Layout.json):")[1].strip().splitlines(),
        textures=dict(new=["hollow_dressing/textures/hollow_props_{Color,Normal,Roughness,Metalness}.png (1024)"],
                      shared=["den/textures: hollow_sand, hollow_sandstone, hollow_desert, hollow_scrub (updated: +grass, "
                              "wildflower, willow cards)", "crumbton_paint (Bulbs)"]),
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    for k, v in sizes.items():
        if v and v > 19.0:
            errs.append("%s FBX %.1f MB > 19 MB" % (k, v))
    report = dict(name=NAME, assets=rows, total_unique_lod0=sum(r["tris_lod0"] for r in rows.values()),
                  fbx_mb=sizes, errors=errs)
    with open(os.path.join(folder, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, NAME + ".blend"))
    print("")
    print("Hollow dressing kit")
    for n, r in rows.items():
        print("  %-24s LOD0 %5d LOD1 %5d MP %d" % (n, r["tris_lod0"], r["tris_lod1"], r["meshparts"]))
    print("  max FBX MB", max(v for v in sizes.values() if v))
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        prev = os.path.join(out, "previews")
        os.makedirs(prev, exist_ok=True)
        S.render_contact(objs, os.path.join(prev, NAME + ".png"), os.path.join(folder, "_tmp_contact"), res=320, cols=8,
                         names=[n for n, _, _, _ in ASSETS])
        render_scene(out, crumb_tex, objs)
    return bool(errs)


def render_scene(out, crumb_tex, objs):
    import bpy
    for c, o0 in objs.values():
        for o in o0.values():
            o.hide_render = True
    cam, text, stage = H.setup_preview(crumb_tex, (-200, 200, -200, 200), sidewalk_fam=SAND)

    def inst(name, x, y, yaw=0.0, z=0.0):
        for o in objs[name][1].values():
            ob = bpy.data.objects.new(o.name + "_i", o.data)
            ob.location = (x, y, z)
            ob.rotation_euler = (0, 0, math.radians(yaw))
            stage.objects.link(ob)
    for k in range(-2, 2):
        inst("hd_cliff_straight", 16 + 32 * k, 60.0)
    inst("hd_cliff_corner", -64 + 0.0, 41.0, 0)
    inst("hd_cliff_end", 64 + 16 + 0.0, 60.0, 180)
    for m, x, y, yaw in (("hd_mesa_l", 95, 95, 20), ("hd_mesa_m", -110, 70, 0), ("hd_mesa_s", 60, 30, 40),
                         ("hd_canyon_arch", -20, 30, 0), ("hd_dune_a", 20, 10, 15), ("hd_dune_b", -48, 4, 70),
                         ("hd_dune_c", 44, -8, 0), ("hd_sand_drift", -8, -12, -10),
                         ("hd_dead_tree", 34, 28, 0), ("hd_desert_willow", -44, 26, 30), ("hd_ocotillo", 10, 26, 0),
                         ("hd_prickly_pear", 14, 20, 0), ("hd_barrel_cactus", 4, 18, 0), ("hd_wildflowers_a", -2, 12, 0),
                         ("hd_wildflowers_b", 8, 10, 0), ("hd_grass_tuft", -6, 16, 0), ("hd_grass_tuft", 18, 14, 0),
                         ("hd_driftwood", 26, 8, 30), ("hd_log_pile", -30, 8, 0), ("hd_wagon", -18, 14, -20),
                         ("hd_shade_sail_a", 28, -16, 0), ("hd_shade_sail_b", -32, -18, 10), ("hd_clay_pot_a", 24, -14, 0),
                         ("hd_clay_pot_b", 26.5, -12, 0), ("hd_clay_pot_c", 22, -11, 0), ("hd_lantern_post", 34, -10, 180),
                         ("hd_signpost_crumbton", 0, -6, 0), ("hd_signpost_a", 12, -4, 0), ("hd_cookie_crates", -26, -14, 0),
                         ("hd_honey_jar", -36, -12, 0), ("hd_sugar_sacks", -30, -24, 0)):
        inst(m, x, y, yaw)
    for k in range(4):
        inst("hd_boardwalk_straight", -4 - 8 * k, -32.0, 0, 0.0)
    inst("hd_boardwalk_corner", 2.0, -32.0)
    inst("hd_boardwalk_steps", 2.0, -36.5, 180)
    for name, x, y, zz in (("hd_lantern_hanging", -33.0, -18.0, 8.3), ("hd_wind_chime", 30.0, -16.0, 8.0)):
        for o in objs[name][1].values():
            ob = bpy.data.objects.new(o.name + "_i", o.data)
            ob.location = (x, y, zz)
            stage.objects.link(ob)
    prev = os.path.join(out, "previews")
    H.render_view(cam, (60, -110, 55), (0, 18, 6), 30, os.path.join(prev, NAME + "_scene.png"))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    cliffs_only = "--cliffs-v2" in argv                 # only the v2 cliffs / mesas (+ _mir) and their upload kit
    argv = [x for x in argv if x != "--cliffs-v2"]
    args = H.parse_args(argv, "Build The Hollow dressing kit.")
    if cliffs_only:
        sys.exit(run_cliffs_v2(args))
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
