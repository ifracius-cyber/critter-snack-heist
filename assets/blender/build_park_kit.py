"""Crumbton park kit (2026-12-06 park polish): lawn MaterialVariant textures, soft ground "decal" meshes (dirt paths,
worn patches, tree shade, meadow patches) + water on one small atlas, the park fountain and the park planter box.
Realistic-stylized PBR, kid-safe, original designs. 1 Blender unit = 1 stud, Z up, origin = bottom centre.

    blender --background --factory-startup --python build_park_kit.py -- --out <dir>
    python build_park_kit.py --dry-run              (tri counts only, no Blender)

Textures (<out>/fbx/park_kit/), uploaded once each as Images:
    ground_lawn_{Color 1024, Normal 512, Roughness 512}     MaterialVariant CrumbtonLawn / CrumbtonLawnLush (Grass)
    ground_meadow_{Color 1024, Normal 512, Roughness 512}   MaterialVariant CrumbtonLawnMeadow (Grass): park lawns
    park_ground_atlas_Color.png (RGBA 1024) + _Roughness (256): soft-alpha decal regions + opaque water
        shade (0,512,512,512)  worn (512,512,512,512)  path (0,0,256,512, tiles along v)  meadow (256,0,512,512)
        water (768,0,256,256)  [768,256,256,256 spare]
Meshes (one FBX, park_kit.fbx, uploaded once as a Model; LOD1 in park_kit_LOD1.fbx):
    prop_park_fountain   d 18 art-deco tiered fountain: terrazzo plinth, cream plaster basin with mint band + gold
                         line, marble rim, stepped deco pedestal with mint fins, flared marble bowl, top cup + gold
                         finial, water surfaces + 12 arcing streams + jet (Water = park ground atlas water region)
                         MeshParts: _PlasterCream, _Trim (shared Crumbton maps), _Water (park atlas)
    prop_park_planter    12 x 12 deco planter box (same footprint as the LoopPlanter 12 x 4 x 12 cover collider):
                         cream plaster, terrazzo foot, mint pilaster strips, gold corner studs, marble cap, soil,
                         four leafy shrubs + a flowering centre shrub + flower border (foliage atlas)
                         MeshParts: _PlasterCream, _Trim, _Leaves (foliage atlas, wind sway)
    gnd_shade / gnd_worn / gnd_path / gnd_meadow   flat 3x3 grids (8 tris, centre +0.03 so the MeshPart has depth),
                         sizes 12x12, 8x8, 6x12 (path runs along Roblox local Z), 16x16; MeshPart <name>_Decal
Collision (park_kit_Collision.json): fountain BasinA/BasinB/Core boxes; planter keeps the LoopPlanter 12x4x12 box.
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
import build_foliage as F  # noqa: E402
import hero_common as H  # noqa: E402
from build_building_kit import MB, PLASTER  # noqa: E402

NAME = "park_kit"
GA = 1024           # park ground atlas
GREG = {"shade": (0, 512, 512, 512), "worn": (512, 512, 512, 512), "path": (0, 0, 256, 512),
        "meadow": (256, 0, 512, 512), "water": (768, 0, 256, 256)}
MARBLE, TERRAZZO, GOLD, FMINT, STONE, RUBBER = K.MARBLE, K.TERRAZZO, K.GOLD, K.FRAME_MINT, K.STONE, K.RUBBER
DECALS = {"gnd_shade": ("shade", 12.0, 12.0), "gnd_worn": ("worn", 8.0, 8.0), "gnd_path": ("path", 6.0, 12.0),
          "gnd_meadow": ("meadow", 16.0, 16.0)}
BUDGET = {"prop_park_fountain": 3000, "prop_park_planter": 900}
COLLISION = {
    "prop_park_fountain": [dict(name="BasinA", size=[17.0, 2.6, 12.0], offset=[0, 1.3, 0]),
                           dict(name="BasinB", size=[12.0, 2.6, 17.0], offset=[0, 1.3, 0]),
                           dict(name="Core", size=[3.4, 9.0, 3.4], offset=[0, 4.5, 0])],
    "prop_park_planter": [dict(name="Collision", size=[12.0, 4.0, 12.0], offset=[0, 2.0, 0])],
}


def guv(reg, s, t):
    x, y, w, h = GREG[reg]
    pad = 3
    return ((x + pad + s * (w - 2 * pad)) / GA, (y + pad + t * (h - 2 * pad)) / GA)


# =============================================================== geometry
def water_disc(g, cx, cy, z, r, seg, s0=0.0, s1=1.0):
    pts = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    uvs = [guv("water", s0 + (s1 - s0) * (0.5 + 0.5 * math.cos(2 * math.pi * i / seg)),
               s0 + (s1 - s0) * (0.5 + 0.5 * math.sin(2 * math.pi * i / seg))) for i in range(seg)]
    g.poly("Water", pts, uvs)


def water_tube(g, path, r0, r1, sides):
    n = len(path)
    rings = []
    for i, p in enumerate(path):
        q, o = path[min(i + 1, n - 1)], path[max(i - 1, 0)]
        t = F.v_norm((q[0] - o[0], q[1] - o[1], q[2] - o[2]))
        up = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)
        u = F.v_norm(F.v_cross(t, up))
        v = F.v_cross(u, t)
        r = r0 + (r1 - r0) * i / (n - 1)
        rings.append([F.v_add(p, F.v_add(F.v_mul(u, r * math.cos(2 * math.pi * k / sides)), F.v_mul(v, r * math.sin(2 * math.pi * k / sides))))
                      for k in range(sides)])
    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            g.poly("Water", [rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]],
                   [guv("water", k / sides, i / (n - 1) * 0.5), guv("water", (k + 1) / sides, i / (n - 1) * 0.5),
                    guv("water", (k + 1) / sides, (i + 1) / (n - 1) * 0.5), guv("water", k / sides, (i + 1) / (n - 1) * 0.5)])


def fountain(lod):
    mb, g = MB(), F.G()
    seg = 24 if lod == 0 else 12
    # plinth + basin
    H.cyl_z(mb, 0, 0, 0.0, 0.35, 9.0, seg, TERRAZZO, st=False)
    H.annulus_z(mb, 0, 0, 0.35, 8.6, 9.0, seg, TERRAZZO)
    H.cyl_z(mb, 0, 0, 0.35, 2.2, 8.6, seg, PLASTER, st=False)
    if lod == 0:
        H.cyl_z(mb, 0, 0, 1.0, 1.45, 8.66, seg, FMINT, st=False)            # mint band
        H.annulus_z(mb, 0, 0, 1.45, 8.6, 8.66, seg, FMINT)
        H.annulus_z(mb, 0, 0, 1.0, 8.6, 8.66, seg, FMINT, up=False)
        H.cyl_z(mb, 0, 0, 2.02, 2.2, 8.64, seg, GOLD, st=False)             # gold line under the rim
        for k in range(8):                                                  # deco keystones on the band
            a = 2 * math.pi * (k + 0.5) / 8
            c, s = math.cos(a), math.sin(a)
            qa = [(8.62 * c + 0.45 * s, 8.62 * s - 0.45 * c, 0.55), (8.62 * c - 0.45 * s, 8.62 * s + 0.45 * c, 0.55),
                  (8.62 * c - 0.3 * s, 8.62 * s + 0.3 * c, 1.9), (8.62 * c + 0.3 * s, 8.62 * s - 0.3 * c, 1.9)]
            mb.face([(p[0] + 0.12 * c, p[1] + 0.12 * s, p[2]) for p in qa], GOLD, None, (c, s, 0))
    H.cyl_z(mb, 0, 0, 2.2, 2.6, 8.9, seg, MARBLE, st=False)                # rim cap
    H.annulus_z(mb, 0, 0, 2.2, 8.6, 8.9, seg, MARBLE, up=False)
    H.annulus_z(mb, 0, 0, 2.6, 7.7, 8.9, seg, MARBLE)
    H.cyl_z(mb, 0, 0, 1.7, 2.6, 7.7, seg, MARBLE, st=False, inward=True)
    water_disc(g, 0, 0, 1.9, 7.72, seg)
    # stepped deco pedestal with four mint fins
    ps = 12 if lod == 0 else 8
    H.cyl_z(mb, 0, 0, 1.7, 2.3, 2.1, ps, TERRAZZO, top=TERRAZZO, st=False)
    H.cyl_z(mb, 0, 0, 2.3, 4.6, 1.5, ps, PLASTER, r1=1.15, st=False)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        w = 0.18
        for (r0, r1, z1) in ((1.2, 2.5, 3.2), (1.2, 1.9, 4.2)) if lod == 0 else ((1.2, 2.3, 3.6),):
            p = lambda r, z, d: (r * c - d * s, r * s + d * c, z)  # noqa: E731
            mb.face([p(r0, 2.3, -w), p(r1, 2.3, -w), p(r1, z1, -w), p(r0, z1, -w)], FMINT, None, (s, -c, 0))
            mb.face([p(r0, 2.3, w), p(r1, 2.3, w), p(r1, z1, w), p(r0, z1, w)], FMINT, None, (-s, c, 0))
            mb.face([p(r1, 2.3, -w), p(r1, 2.3, w), p(r1, z1, w), p(r1, z1, -w)], FMINT, None, (c, s, 0))
            mb.face([p(r0, z1, -w), p(r1, z1, -w), p(r1, z1, w), p(r0, z1, w)], GOLD, None, (0, 0, 1))
    # flared middle bowl
    H.cyl_z(mb, 0, 0, 4.6, 5.4, 1.15, seg, MARBLE, r1=3.4, st=False)
    H.cyl_z(mb, 0, 0, 5.4, 5.75, 3.45, seg, TERRAZZO, st=False)
    H.annulus_z(mb, 0, 0, 5.75, 3.05, 3.45, seg, GOLD if lod == 0 else TERRAZZO)
    H.cyl_z(mb, 0, 0, 5.4, 5.75, 3.05, seg, TERRAZZO, st=False, inward=True)
    water_disc(g, 0, 0, 5.58, 3.07, seg, 0.25, 0.75)
    # stem, top cup, gold finial
    H.cyl_z(mb, 0, 0, 5.58, 7.2, 0.55, ps, PLASTER, st=False)
    H.cyl_z(mb, 0, 0, 7.2, 7.75, 0.55, ps, MARBLE, r1=1.45, st=False)
    H.annulus_z(mb, 0, 0, 7.75, 1.25, 1.45, ps, GOLD)
    water_disc(g, 0, 0, 7.66, 1.27, ps, 0.4, 0.6)
    H.sphere(mb, 0, 0, 8.25, 0.42, 0.42, 0.5, 8 if lod == 0 else 6, 4, GOLD, st=False)
    # water: jet, streams from the top cup to the bowl and from the bowl to the basin
    water_tube(g, [(0, 0, 8.6), (0, 0, 9.3), (0, 0, 9.7)], 0.22, 0.05, 6 if lod == 0 else 4)
    m = 6 if lod == 0 else 3
    sides = 4 if lod == 0 else 3
    for k in range(4):
        a = k * math.pi / 2
        water_tube(g, [(math.cos(a) * (1.3 + 1.1 * t), math.sin(a) * (1.3 + 1.1 * t), 7.7 + 0.35 * t - 2.4 * t * t)
                       for t in [i / float(m) for i in range(m + 1)]], 0.11, 0.08, sides)
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        water_tube(g, [(math.cos(a) * (3.35 + 2.6 * t), math.sin(a) * (3.35 + 2.6 * t), 5.65 + 0.5 * t - 4.25 * t * t)
                       for t in [i / float(m) for i in range(m + 1)]], 0.14, 0.1, sides)
    return mb, g


def planter(lod):
    mb, g = MB(), F.G()
    hw, h = 6.0, 2.9
    st = ("st", [(0, 0), (1, 0), (1, 1), (0, 1)])
    mb.box(-hw, -hw, 0.4, hw, hw, h, PLASTER, "-x+x-y+y")
    mb.box(-hw - 0.12, -hw - 0.12, 0.0, hw + 0.12, hw + 0.12, 0.4, TERRAZZO, "-x+x-y+y+z", uv=st)
    if lod == 0:
        for sx in (-1, 1):                                    # mint pilaster strips + gold studs
            for k in (-3.6, -1.2, 1.2, 3.6):
                d = 0.1
                mb.box(k - 0.22, sx * hw - (d if sx < 0 else 0.0), 0.4, k + 0.22, sx * hw + (d if sx > 0 else 0.0), 2.5,
                       FMINT, "-x+x" + ("-y" if sx < 0 else "+y") + "+z")
                mb.box(sx * hw - (d if sx < 0 else 0.0), k - 0.22, 0.4, sx * hw + (d if sx > 0 else 0.0), k + 0.22, 2.5,
                       FMINT, "-y+y" + ("-x" if sx < 0 else "+x") + "+z")
        for sx in (-1, 1):
            for sy in (-1, 1):
                H.octa(mb, sx * (hw + 0.05), sy * (hw + 0.05), 1.6, 0.32, 0.32, 0.32, GOLD)
    mb.box(-hw - 0.28, -hw - 0.28, h, hw + 0.28, hw + 0.28, h + 0.4, MARBLE, "-x+x-y+y-z")
    for x0, x1, y0, y1 in ((-hw - 0.28, hw + 0.28, -hw - 0.28, -hw + 0.55), (-hw - 0.28, hw + 0.28, hw - 0.55, hw + 0.28),
                           (-hw - 0.28, -hw + 0.55, -hw + 0.55, hw - 0.55), (hw - 0.55, hw + 0.28, -hw + 0.55, hw - 0.55)):
        mb.rect_z(h + 0.4, x0, x1, y0, y1, 1, MARBLE)
    mb.rect_z(h + 0.22, -hw + 0.55, hw - 0.55, -hw + 0.55, hw - 0.55, 1, RUBBER)        # soil
    for x0, x1, y0, y1, s in ((-hw + 0.55, hw - 0.55, -hw + 0.55, -hw + 0.55, 1), (-hw + 0.55, hw - 0.55, hw - 0.55, hw - 0.55, -1)):
        mb.rect_y(y0, x0, x1, h + 0.22, h + 0.4, s, MARBLE)
    for x in (-hw + 0.55, hw - 0.55):
        mb.rect_x(x, -hw + 0.55, hw - 0.55, h + 0.22, h + 0.4, 1 if x < 0 else -1, MARBLE)
    # shrubs: four leafy quadrant shrubs + a flowering centre shrub (foliage atlas), flower border cards
    rng = random.Random(81)
    zs = h + 0.22
    shrubs = [((-2.9, -2.9), 1.55, False), ((2.9, -2.9), 1.45, False), ((-2.9, 2.9), 1.45, False), ((2.9, 2.9), 1.55, False),
              ((0.0, 0.0), 1.9, True)]
    for (x, y), r, flower in shrubs:
        blobs = [((x, y, zs + r * 0.8), r * 1.05, r, r * 0.95), ((x + r * 0.45, y - r * 0.3, zs + r * 1.35), r * 0.62, r * 0.6, r * 0.55)]
        for i, (c, rx, ry, rz) in enumerate(blobs):
            g.ellipsoid("Leaves", "bush_core", c, rx * 0.72, ry * 0.72, rz * 0.72, (7 if i == 0 else 5) if lod == 0 else 5,
                        (4 if i == 0 else 3) if lod == 0 else 3, srep=1.0)
        regs = ["blossom", "blossom", "leaf_bush"] if flower else ["leaf_bush"]
        F.scatter_cards(g, "Leaves", rng, blobs, (26 if flower else 20) if lod == 0 else 9, regs, (1.0, 1.6), out=0.25, zmin=-0.2)
    if lod == 0:
        for k in range(16):                                   # flower border along the soil edge
            q = (k + 0.5) / 4.0
            side = int(q)
            f = q - side
            d = hw - 1.15
            p = [(-d + 2 * d * f, -d), (d, -d + 2 * d * f), (d - 2 * d * f, d), (-d, d - 2 * d * f)][side]
            a = rng.uniform(0, math.pi)
            g.card("Leaves", "flower_sun" if k % 2 else "flower_berry", (p[0], p[1], zs - 0.05), (math.cos(a), math.sin(a), 0),
                   (0, 0, 1), 1.3, rng.uniform(1.0, 1.4), segs=1)
    return mb, g


def decal(name, lod=0):
    reg, w, l = DECALS[name]
    g = F.G()
    xs = [-w / 2, 0.0, w / 2]
    ys = [-l / 2, 0.0, l / 2]
    zc = 0.03
    for i in range(2):
        for j in range(2):
            pts, uvs = [], []
            for (a, b) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                pts.append((xs[a], ys[b], zc if (a == 1 and b == 1) else 0.0))
                uvs.append(guv(reg, a / 2.0, b / 2.0))
            g.poly("Decal", pts, uvs)
    return g


# =============================================================== textures
def _blades(cv, n, L, W, cols, rng, bright=(0.8, 1.1), wrap=True, area=None):
    w, h = cv.w, cv.h
    for _ in range(n):
        if area is None:
            x, y = rng.uniform(0, w), rng.uniform(0, h)
        else:
            x, y = area(rng)
        ll = rng.uniform(*L)
        c0, c1 = cols[int(rng.integers(len(cols)))]
        cv.leaf(x, y, ll, rng.uniform(*W), rng.uniform(0, 2 * math.pi), F._jit(rng, F._hx(c0), 0.1), F._jit(rng, F._hx(c1), 0.1),
                bright=rng.uniform(*bright), wrap=wrap, rough=0.9, vein=False)


def paint_lawn(n, seed, meadow=False):
    np = __import__("numpy")
    cv = F.Canvas(n, n, seed)
    rng = cv.rng
    m1 = K.pnoise(n, seed + 1, beta=1.6, kmin=2)
    m2 = K.pnoise(n, seed + 2, beta=0.8, kmin=24)
    base = F._hx("#6FA846" if meadow else "#5C9B3B")
    alt = F._hx("#8DB653" if meadow else "#4E8A33")
    t = np.clip(0.5 + 0.28 * m1, 0, 1)[..., None]
    cv.col[:] = (np.asarray(base) * (1 - t) + np.asarray(alt) * t) * (0.94 + 0.05 * m2)[..., None]
    cv.a[:] = 1.0
    cv.rgh[:] = 0.92
    cols = ([("#4F8A30", "#9CC85A"), ("#5E9637", "#B3CF67"), ("#6E9B3A", "#C9CF72"), ("#3F7628", "#7FB548")] if meadow else
            [("#3C7426", "#7DB24A"), ("#477F2D", "#8FC155"), ("#356B22", "#6EA641"), ("#55892F", "#A3C95E")])
    _blades(cv, int(11000 * (n / 1024) ** 2), (14, 30) if not meadow else (18, 38), (2.6, 4.2), cols, rng)
    if meadow:   # tiny daisies and violets, sparse
        for _ in range(int(140 * (n / 1024) ** 2)):
            x, y = rng.uniform(0, n), rng.uniform(0, n)
            if rng.random() < 0.7:
                cv.flower(x, y, rng.uniform(5, 7.5), F._hx("#FFFFFF"), F._hx("#FFD54A"), n=7, rot=rng.uniform(0, 6.3))
            else:
                cv.flower(x, y, rng.uniform(4, 5.5), F._hx("#B48CFF"), F._hx("#FFF3B0"), n=5, rot=rng.uniform(0, 6.3))
    else:        # clover clusters, few
        for _ in range(int(60 * (n / 1024) ** 2)):
            x, y = rng.uniform(0, n), rng.uniform(0, n)
            for k in range(3):
                a = 2 * math.pi * k / 3 + rng.uniform(-0.2, 0.2)
                cv.disc((x + 6 * math.cos(a)) % n, (y + 6 * math.sin(a)) % n, 6.5, F._hx("#3F7B2B"), rough=0.8)
    return cv


def paint_dirt_col(n_w, n_h, seed):
    np = __import__("numpy")
    s = max(n_w, n_h)
    m1 = K.pnoise(s, seed, beta=1.4, kmin=2)[:n_h, :n_w]
    m2 = K.pnoise(s, seed + 1, beta=0.6, kmin=30)[:n_h, :n_w]
    col = np.asarray(F._hx("#B08A5C")) * (0.9 + 0.08 * m1 + 0.06 * m2)[..., None]
    col = np.where((m2 > 1.9)[..., None], np.asarray(F._hx("#8A6A48")), col)
    col = np.where((m2 < -2.1)[..., None], np.asarray(F._hx("#D3B887")), col)
    return col.astype(np.float32), m1


def paint_ground_atlas():
    """RGBA 1024 decal atlas + 256 roughness. Alpha is soft (AlphaMode Transparency); water is opaque."""
    np = __import__("numpy")
    A = np.zeros((GA, GA, 4), np.float32)
    R = np.full((GA, GA), 0.9, np.float32)

    def radial(w, h, seed, power=1.6, edge=0.42, amp=0.22, peak=1.0):
        Y, X = np.mgrid[0:h, 0:w]
        dx, dy = (X + 0.5) / w * 2 - 1, (Y + 0.5) / h * 2 - 1
        nz = K.pnoise(max(w, h), seed, beta=1.5, kmin=2)[:h, :w]
        d = np.sqrt(dx * dx + dy * dy) + amp * nz
        return np.clip((1 - d) / edge, 0, 1) ** power * peak

    # shade: lush dark grass, soft radial alpha (max 0.78)
    cv = F.Canvas(512, 512, 401)
    cv.col[:] = np.asarray(F._hx("#3E7129"))
    _blades(cv, 4200, (12, 26), (2.4, 3.8), [("#2C5A1F", "#4F8A33"), ("#35661F", "#5E9A3A")], cv.rng, bright=(0.75, 1.0))
    a = radial(512, 512, 402, power=1.4, edge=0.6, amp=0.16, peak=0.78)
    A[512:1024, 0:512, :3] = cv.col
    A[512:1024, 0:512, 3] = a
    # worn patch: dirt with grass flecks, irregular soft blob
    col, m1 = paint_dirt_col(512, 512, 411)
    cv = F.Canvas(512, 512, 412)
    cv.col[:] = col
    _blades(cv, 900, (10, 22), (2.2, 3.4), [("#4F7F2E", "#8DB252"), ("#6A8C3A", "#A8B866")], cv.rng)
    a = radial(512, 512, 413, power=1.0, edge=0.5, amp=0.3, peak=0.95)
    A[512:1024, 512:1024, :3] = cv.col
    A[512:1024, 512:1024, 3] = a
    R[512:1024, 512:1024] = 0.96
    # path strip: dirt, tiles along v; ragged grass-blade edges, soft alpha across u
    col, _ = paint_dirt_col(256, 512, 421)
    cv = F.Canvas(256, 512, 422)
    cv.col[:] = col
    rng = cv.rng
    for _ in range(260):                           # pebbles
        cv.disc(rng.uniform(40, 216), rng.uniform(0, 512), rng.uniform(1.5, 3.4), F._jit(rng, F._hx("#C9B28A"), 0.12), rough=0.8)
    Y, X = np.mgrid[0:512, 0:256]
    u = (X + 0.5) / 256.0
    edge_n = K.pnoise(512, 423, beta=1.3, kmin=3)[:, :1]           # periodic along v
    dist = np.minimum(u, 1 - u) + 0.035 * edge_n
    a_path = np.clip((dist - 0.05) / 0.16, 0, 1) ** 1.2 * 0.97
    cv.a[:] = 0.0
    _blades(cv, 700, (12, 24), (2.2, 3.4), [("#3C7426", "#7DB24A"), ("#477F2D", "#8FC155")], rng,
            area=lambda r: (r.choice([r.uniform(0, 60), r.uniform(196, 256)]), r.uniform(0, 512)))
    a = np.maximum(a_path, cv.a * 0.9)
    A[0:512, 0:256, :3] = cv.col
    A[0:512, 0:256, 3] = a
    R[0:512, 0:256] = 0.95
    # meadow patch: lighter grass with daisies, soft radial alpha
    cv = paint_lawn(512, 431, meadow=True)
    a = radial(512, 512, 432, power=1.3, edge=0.55, amp=0.2, peak=0.85)
    A[0:512, 256:768, :3] = cv.col
    A[0:512, 256:768, 3] = a
    # water: teal with soft ripple bands + caustic glints, opaque, glossy
    Y, X = np.mgrid[0:256, 0:256]
    dx, dy = (X + 0.5) / 128 - 1, (Y + 0.5) / 128 - 1
    warp = K.pnoise(256, 441, beta=1.6, kmin=2)
    d = np.sqrt(dx * dx + dy * dy) + 0.05 * warp
    ripple = 0.5 + 0.5 * np.sin(d * 34.0)
    caust = np.clip(K.pnoise(256, 442, beta=0.9, kmin=8) - 1.2, 0, 1)
    deep, light = np.asarray(F._hx("#2FA8D4")), np.asarray(F._hx("#8FE3F2"))
    t = np.clip(0.25 + 0.3 * ripple ** 3 + 0.5 * caust + 0.12 * warp, 0, 1)[..., None]
    A[0:256, 768:1024, :3] = deep * (1 - t) + light * t
    A[0:256, 768:1024, 3] = 1.0
    R[0:256, 768:1024] = 0.06
    # spare cell: soil (unused) so mips stay calm
    A[256:512, 768:1024, :3] = np.asarray(F._hx("#5A4130"))
    return np.clip(A, 0, 1), R


def save_rgba(path, rgba, non_color=False):
    import bpy
    h, w = rgba.shape[:2]
    img = bpy.data.images.new("_park_" + os.path.basename(path), width=w, height=h, alpha=True)
    if non_color:
        try:
            img.colorspace_settings.name = "Non-Color"
        except TypeError:
            pass
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def build_textures(folder):
    np = __import__("numpy")
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for nm, meadow, seed in (("lawn", False, 301), ("meadow", True, 311)):
        cv = paint_lawn(1024, seed, meadow)
        rgba = np.concatenate([np.clip(cv.col, 0, 1), np.ones((1024, 1024, 1), np.float32)], -1)
        paths[nm + "_Color"] = save_rgba(os.path.join(folder, "ground_%s_Color.png" % nm), rgba)
        h2 = cv.ht.reshape(512, 2, 512, 2).mean((1, 3))
        nrm = K.normal_map(h2 * 4.0, 0.45)
        paths[nm + "_Normal"] = save_rgba(os.path.join(folder, "ground_%s_Normal.png" % nm),
                                          np.concatenate([nrm, np.ones((512, 512, 1), np.float32)], -1), True)
        r2 = cv.rgh.reshape(512, 2, 512, 2).mean((1, 3))
        paths[nm + "_Roughness"] = save_rgba(os.path.join(folder, "ground_%s_Roughness.png" % nm),
                                             np.stack([r2, r2, r2, np.ones_like(r2)], -1), True)
    A, R = paint_ground_atlas()
    paths["atlas_Color"] = save_rgba(os.path.join(folder, "park_ground_atlas_Color.png"), A)
    r4 = R.reshape(256, 4, 256, 4).mean((1, 3))
    paths["atlas_Roughness"] = save_rgba(os.path.join(folder, "park_ground_atlas_Roughness.png"),
                                         np.stack([r4, r4, r4, np.ones_like(r4)], -1), True)
    return paths


# =============================================================== Blender
def atlas_material(paths):
    import bpy
    mat = bpy.data.materials.new("park_ground_atlas")
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = bpy.data.images.load(paths["atlas_Color"], check_existing=True)
    nt.links.new(tc.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tc.outputs["Alpha"], bs.inputs["Alpha"])
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = bpy.data.images.load(paths["atlas_Roughness"], check_existing=True)
    tr.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tr.outputs["Color"], bs.inputs["Roughness"])
    for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED"), ("use_backface_culling", False)):
        try:
            setattr(mat, attr, val)
        except (AttributeError, TypeError):
            pass
    return mat


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    folder = os.path.join(out, "fbx", NAME)
    tex_dir = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    fol = os.path.join(out, "fbx", "foliage_kit")
    pbr_bake.clear_scene()
    K.generate_textures(tex_dir, reuse=True)
    paths = build_textures(folder)
    fmat = F.foliage_material({k: os.path.join(fol, "foliage_atlas_%s.png" % k) for k in ("Color", "Normal", "Roughness")})
    amat = atlas_material(paths)
    errs, rows, lod0, lod1, centres, cols = [], {}, [], [], [], {}
    builders = {"prop_park_fountain": fountain, "prop_park_planter": planter}
    for base in list(builders) + list(DECALS):
        c = H.make_collection(base)
        objs = {0: {}, 1: {}}
        for lod in (0, 1):
            sfx = "" if lod == 0 else "_LOD1"
            if base in builders:
                mb, g = builders[base](lod)
                o = K.build_objects(mb, base, c, tex_dir, suffix=sfx)
                o.update(F.make_objects(g, base, c, fmat if base == "prop_park_planter" else amat, suffix=sfx))
                if lod == 0:
                    ents = H.part_entries(mb, base)
                    for gname in g.groups:
                        lo, hi = g.bounds(gname)
                        cc, ss = F.roblox_centre(lo, hi)
                        ents.append(dict(meshpart="%s_%s" % (base, gname), centre=cc, size=ss))
                    centres += ents
            else:
                g = decal(base)
                o = F.make_objects(g, base, c, amat, suffix=sfx)
                if lod == 0:
                    lo, hi = g.bounds()
                    cc, ss = F.roblox_centre(lo, hi)
                    centres.append(dict(meshpart=base + "_Decal", centre=cc, size=ss))
            objs[lod] = o
            for ob in o.values():
                errs.extend("%s: %s" % (ob.name, e) for e in K.check_obj(ob))
        H.hide(list(objs[1].values()))
        lod0 += list(objs[0].values())
        lod1 += list(objs[1].values())
        t0 = sum(K.tri_count(ob) for ob in objs[0].values())
        t1 = sum(K.tri_count(ob) for ob in objs[1].values())
        rows[base] = dict(meshparts=len(objs[0]), parts={ob.name: K.tri_count(ob) for ob in objs[0].values()}, tris_lod0=t0, tris_lod1=t1)
        cols[base] = (c, objs[0])
        if base in BUDGET and t0 > BUDGET[base]:
            errs.append("%s LOD0 %d > %d" % (base, t0, BUDGET[base]))
    p0, p1 = os.path.join(folder, NAME + ".fbx"), os.path.join(folder, NAME + "_LOD1.fbx")
    K.export_objects(lod0, p0, embed=False)
    for ob in lod1:
        ob.hide_set(False)
    K.export_objects(lod1, p1, embed=False)
    H.hide(lod1)
    note = "pivot = bottom centre of each asset (ground); Roblox axes; part.CFrame = pivot * CFrame.new(centre) * Rpi"
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), centres, note)
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(note="invisible Box Parts, offset = centre from the asset pivot (Roblox axes); decals have none",
                       boxes=COLLISION), fh, indent=2)
    report = dict(name=NAME, assets=rows, textures={k: os.path.basename(v) for k, v in paths.items()},
                  gpu_mb_estimate=dict(lawn_set=8.0, meadow_set=8.0, ground_atlas=round((1024 * 1024 * 4 + 256 * 256 * 4) * 4 / 3 / 2 ** 20, 1)),
                  fbx_mb={"lod0": H.fbx_size_mb(p0), "lod1": H.fbx_size_mb(p1)}, errors=errs)
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))
    print("\nPark kit")
    for k, r in rows.items():
        print("  %-20s LOD0 %5d LOD1 %5d MP %d %s" % (k, r["tris_lod0"], r["tris_lod1"], r["meshparts"], r["parts"]))
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        previews(out, cols, paths)
    return bool(errs)


def previews(out, cols, paths):
    import bpy
    import pbr_bake
    scene = bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=True)
    for attr, val in (("taa_render_samples", 48), ("use_shadows", True), ("use_gtao", True)):
        try:
            setattr(scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.45, 0.65, 0.95, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    stage = bpy.data.collections.new("_preview")
    scene.collection.children.link(stage)
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.color = (1.0, 0.95, 0.85)
    stage.objects.link(sun)
    sun.location = (40, -60, 70)
    pbr_bake._look_at(sun, (0, 0, 0))
    gm = bpy.data.materials.new("_lawn")
    gm.use_nodes = True
    nt = gm.node_tree
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = bpy.data.images.load(paths["lawn_Color"])
    nt.links.new(tc.outputs["Color"], nt.nodes.get("Principled BSDF").inputs["Base Color"])
    me = bpy.data.meshes.new("_ground")
    R = 60
    me.from_pydata([(-R, -R, 0), (R, -R, 0), (R, R, 0), (-R, R, 0)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name="UVMap")
    rep = 2 * R / 12.0
    uvl.data.foreach_set("uv", [0, 0, rep, 0, rep, rep, 0, rep])
    me.materials.append(gm)
    stage.objects.link(bpy.data.objects.new("_ground", me))
    lay = {"prop_park_fountain": (0, 0, 0), "prop_park_planter": (-18, -4, 0), "gnd_shade": (16, -6, 0.01),
           "gnd_worn": (-6, -14, 0.02), "gnd_path": (6, -16, 0.03), "gnd_meadow": (-20, 14, 0.01)}
    for base, (c, o0) in cols.items():
        for ob in o0.values():
            ob.hide_render = True
            x, y, z = lay[base]
            ob2 = bpy.data.objects.new(ob.name + "_p", ob.data)
            ob2.location = (x, y, z)
            stage.objects.link(ob2)
            if base == "gnd_path":
                for k in (1, 2):
                    ob3 = bpy.data.objects.new(ob.name + "_p%d" % k, ob.data)
                    ob3.location = (x, y + 11 * k, z + 0.005 * k)
                    stage.objects.link(ob3)
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    prev = os.path.join(out, "previews")
    os.makedirs(prev, exist_ok=True)
    H.render_view(cam, (22, -36, 18), (-2, 0, 3), 32, os.path.join(prev, "park_kit_contact.png"), res=(1600, 900))
    H.render_view(cam, (9, -13, 7.5), (0, 0, 3.5), 40, os.path.join(prev, "park_fountain.png"), res=(900, 700))
    H.render_view(cam, (-10, -15, 8), (-18, -4, 2.5), 45, os.path.join(prev, "park_planter.png"), res=(900, 700))
    print("  previews written to", prev)


def run_dry():
    for base, fn in (("prop_park_fountain", fountain), ("prop_park_planter", planter)):
        for lod in (0, 1):
            mb, g = fn(lod)
            print("  %-20s LOD%d tris %d (stone %d, cards/water %d)" % (base, lod, mb.tris() + g.tris(), mb.tris(), g.tris()))
    for d in DECALS:
        print("  %-20s tris %d" % (d, decal(d).tris()))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = H.parse_args(argv, "Build the Crumbton park kit.")
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False
    if args.dry_run or not in_blender:
        run_dry()
        return
    if not args.out:
        print("error: --out <dir> is required")
        sys.exit(2)
    if run_blender(args) and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
