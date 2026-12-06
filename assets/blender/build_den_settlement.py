"""The Hollow den settlement kit (warm, dusty desert-outskirts look; realistic materials, cartoon proportions,
all-ages). Den plot base + modular border + gate, 3 starter den shells (adobe + timber + tarp burrow-cottages
with a round door into a hillock), settlement dressing and the Burrow Ring arena centrepiece.

    blender --background --factory-startup --python build_den_settlement.py -- --out <dir>
    python build_den_settlement.py --dry-run        (tri counts, budgets, keep-clear checks; no Blender)

Flags (after --): --no-previews  --no-fail  --regen-textures  --before <old den_kit.png> (writes den_kit_polish.png)

Dimensions (docs/world/BLUEPRINT.md section 2 + 8, CONTRACTS BuildVolume/DoorPath/DenDoor):
    DenPlot 40 x 1 x 40, top at Y 1, plot-local -Z faces the ring road (LookVector).
    BuildVolume 36 x 16 x 30 at local z -3 (z -18..12), floor = plot top. DoorPath 6 x 8 x 30, same span.
    DenDoor at local z -19.5 (the front gate). Burrow entrance at the back (local z 12..20).
Plot pieces are authored in the DenPlot frame: pivot = plot TOP centre, Blender +Y = Roblox local -Z (road),
Blender +X = Roblox +X. Place them with `plotTopCFrame * CFrame.new(offset) * CFrame.Angles(0, rad(yaw), 0)`
(no extra yaw for base / shells / gate). Free-standing dressing: origin bottom centre, front = Blender -Y.
Keep-clear rules (checked): shells stay behind local z 12 (Blender y <= -12) except <= 0.7 studs of
wall-mounted trim, and the door canopy, which sits only above the DoorPath (|x| <= 3, y >= 8); the gate
opening x -3..3, 0..8 high is clear except the non-colliding GateLeaf door panels (= DenDoor visual).

Materials (one MeshPart per material group, so every piece instances; see PERF_BUDGET 3):
    shared  Paint atlas (Bulbs group only: Neon in Studio, no SurfaceAppearance), crumbton_stucco Normal/Roughness
    new     HollowSand (tiling 12), HollowSandstone (tiling 8), HollowAdobe (Color only, stucco Normal/Roughness),
            Desert atlas 4x4 (tarps, timber, rope, rusty metal, dry brush, tumbleweed, agave, cactus, flower,
            clay, carved sandstone, adobe brick). All 1024; maps in <out>/den/textures/.

Outputs (<out>/den/):
    <asset>.fbx + <asset>_LOD1.fbx for every asset (textures referenced, not embedded: upload the maps once)
    den_settlement_PartCentres.json   MeshPart AABB centres per asset (asset pivot frame, Roblox axes)
    den_settlement_Collision.json     collision boxes per asset (Roblox axes, offsets from the asset pivot)
    den_settlement_Layout.json        plot assembly (base, 19 border segments, gate, shell), arena assembly,
                                      dressing proxies, Studio import checklist
    den_settlement.blend, den_settlement_report.json, textures/
    previews: <out>/previews/den_kit.png (contact sheet), den_kit_plots.png, den_kit_arena.png

Studio 3D Importer checklist (also in _Layout.json):
    1. Import each FBX with the importer defaults for this repo (scale 0.01 FBX = 1 stud, -Z forward, Y up).
    2. Upload the maps in textures/ once; one SurfaceAppearance per material family, reused by ID.
    3. Every visual MeshPart: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box,
       RenderFidelity Automatic, CastShadow off for pieces < 4 studs (crates, barrels, shrubs, succulents, tiles).
    4. Collision = invisible box Parts from _Collision.json (<= 8 per asset).
    5. *_Bulbs MeshParts: Material Neon, Color 255,214,150, no SurfaceAppearance.
       *_GateLeaf: CanCollide false (DenDoor panel). hol_windmill_Rotor spins about its local Z (hub centre).
    6. Upload each mesh once, Clone() per placement (_Layout.json), ModelStreamingMode Atomic per den plot.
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
from build_building_kit import MB, P  # noqa: E402

NAME = "den_settlement"
SAND, STONE, ADOBE, DES = "HollowSand", "HollowSandstone", "HollowAdobe", "Desert"
DESERT_REGIONS = ["tarp_sand", "tarp_rust", "tarp_teal", "tarp_stripe",
                  "wood_weathered", "wood_warm", "rope", "metal_rust",
                  "dry_brush", "tumbleweed", "agave", "cactus",
                  "flower_pink", "clay_pot", "sandstone_carved", "adobe_brick"]
NEW_TEX = {
    SAND: {"Color": "hollow_sand_Color.png", "Normal": "hollow_sand_Normal.png", "Roughness": "hollow_sand_Roughness.png"},
    STONE: {"Color": "hollow_sandstone_Color.png", "Normal": "hollow_sandstone_Normal.png",
            "Roughness": "hollow_sandstone_Roughness.png"},
    ADOBE: {"Color": "hollow_adobe_Color.png"},
    DES: {"Color": "hollow_desert_Color.png", "Normal": "hollow_desert_Normal.png",
          "Roughness": "hollow_desert_Roughness.png", "Metalness": "hollow_desert_Metalness.png"},
    "HollowScrub": {"Color": "hollow_scrub_Color.png", "Normal": "hollow_scrub_Normal.png",
                    "Roughness": "hollow_scrub_Roughness.png"},
}
K.ATLASES[DES] = DESERT_REGIONS
SCRUB = "HollowScrub"
SCRUB_REGIONS = ["sage_a", "sage_b", "olive_a", "olive_b", "twig", "grass_dry", "flower_a", "flower_b", "willow"] + ["_s%d" % i for i in range(7)]
SCRUB_SIZE = 512
K.ATLASES[SCRUB] = SCRUB_REGIONS
K.TILING.update({SAND: 12.0, STONE: 8.0, ADOBE: 8.0})
K.GROUP_MAT.update({"Rotor": DES, "GateLeaf": DES})
K.TEXSETS[SAND] = dict(NEW_TEX[SAND])
K.TEXSETS[STONE] = dict(NEW_TEX[STONE])
K.TEXSETS[ADOBE] = dict(NEW_TEX[ADOBE], Normal=K.TEXSETS[K.CORAL]["Normal"], Roughness=K.TEXSETS[K.CORAL]["Roughness"])
K.TEXSETS[DES] = dict(NEW_TEX[DES])
K.TEXSETS[SCRUB] = dict(NEW_TEX[SCRUB])


def D(region, group=DES):
    assert region in DESERT_REGIONS, region
    return "%s/%s" % (group, region)


BULB = P("paint_butter", "Bulbs")
TARP_S, TARP_R, TARP_T, TARP_X = D("tarp_sand"), D("tarp_rust"), D("tarp_teal"), D("tarp_stripe")
WOOD_G, WOOD_W, ROPE, RUST = D("wood_weathered"), D("wood_warm"), D("rope"), D("metal_rust")
BRUSH, TUMBLE, AGAVE, CACTUS = D("dry_brush"), D("tumbleweed"), D("agave"), D("cactus")
FLOWER, CLAY, CARVED, ABRICK = D("flower_pink"), D("clay_pot"), D("sandstone_carved"), D("adobe_brick")

# plot frame (Blender): road = +Y
PLOT = 40.0
EDGE = 19.5                 # border centre line
SEG = 7.8                   # border segment length (5 per side)
BV = (-18.0, 18.0, -12.0, 18.0, 16.0)   # BuildVolume x0, x1, y0, y1, height (Blender y = -Roblox z)
DOOR_HALF, DOOR_H = 3.0, 8.0            # DoorPath half width, height
TRIM_TOL = 0.7              # wall-mounted trim may protrude this far past the burrow line (y -12)
PAD = 0.06                  # sand pad top above the plot top


# =============================================================== geometry helpers (pure Python)
def waves(seed, n=7):
    r = random.Random(seed)
    out = []
    for j in range(n):
        v = K._norm((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1)))
        out.append((v, r.uniform(1.2, 2.6) * (1.0 + 0.55 * j), r.uniform(0, 2 * math.pi), 1.0 / (1.0 + 0.7 * j)))
    return out


def lumpf(w, d):
    s = sum(a * math.sin(f * (d[0] * v[0] + d[1] * v[1] + d[2] * v[2]) + ph) for v, f, ph, a in w)
    return s / sum(x[3] for x in w)


def blob(b, c, r, seg, rings, fam, seed, lump=0.2, zclip=0.0, top=None, st=True, ledge=None, chips=0, shear=(0.0, 0.0)):
    """Lumpy ellipsoid (rocks, hillocks, domes, bush cores). zclip flattens and drops the underside.
    ledge = (amp, bands, tilt): uneven, tilted strata with wind-cut undercuts below each resistant layer.
    chips = number of flat chipped facets; shear = (dx, dy) lean at the top (wind-worn, asymmetric)."""
    w = waves(seed)
    cx, cy, cz = c
    rng = random.Random(seed * 7 + 3)
    planes = []
    for _ in range(chips):
        nv = K._norm((rng.gauss(0, 1), rng.gauss(0, 1), rng.uniform(-0.25, 1.0)))
        planes.append((nv, rng.uniform(0.74, 0.9)))
    bamp = [rng.uniform(0.25, 1.0) for _ in range(64)]
    ph = rng.uniform(0, 6.28)

    def pt(i, k):
        th = math.pi * k / rings - math.pi / 2
        phi = 2 * math.pi * (i % seg) / seg
        d = (math.cos(th) * math.cos(phi), math.cos(th) * math.sin(phi), math.sin(th))
        s_ = 1.0 + lump * lumpf(w, d)
        if ledge:
            amp, nb, tilt = ledge
            v = nb * (d[2] * 0.5 + 0.5) + tilt * d[0] + 0.3 * math.sin(2.1 * nb * d[2] + ph)
            f = v - math.floor(v)
            s_ *= 1.0 - amp * bamp[int(math.floor(v)) % 64] * f ** 2.5 * (0.3 + 0.7 * math.cos(th))
        q = [d[0] * s_, d[1] * s_, d[2] * s_]
        for nv, d0 in planes:
            e = q[0] * nv[0] + q[1] * nv[1] + q[2] * nv[2]
            if e > d0:
                q = [q[0] - (e - d0) * nv[0], q[1] - (e - d0) * nv[1], q[2] - (e - d0) * nv[2]]
        x, y, z = cx + r[0] * q[0], cy + r[1] * q[1], cz + r[2] * q[2]
        lift = max(0.0, z - cz) / r[2]
        x, y = x + shear[0] * lift * lift, y + shear[1] * lift * lift
        if top is not None and z > top:
            z = top + (z - top) * 0.2
        if zclip is not None and z < zclip:
            z = zclip
        return (x, y, z)
    grid = [[pt(i, k) for i in range(seg + 1)] for k in range(rings + 1)]
    for k in range(rings):
        for i in range(seg):
            a, b2, cc, d = grid[k][i], grid[k][i + 1], grid[k + 1][i + 1], grid[k + 1][i]
            if zclip is not None and max(a[2], b2[2], cc[2], d[2]) <= zclip + 1e-6:
                continue
            mid = ((a[0] + cc[0]) / 2 - cx, (a[1] + cc[1]) / 2 - cy, (a[2] + cc[2]) / 2 - cz)
            uv = ("st", [(i / seg, k / rings), ((i + 1) / seg, k / rings), ((i + 1) / seg, (k + 1) / rings),
                         (i / seg, (k + 1) / rings)]) if st else None
            if k == 0:
                b.face([a, cc, d], fam, ("st", [uv[1][0], uv[1][2], uv[1][3]]) if uv else None, mid)
            elif k == rings - 1:
                b.face([a, b2, cc], fam, ("st", uv[1][:3]) if uv else None, mid)
            else:
                b.face([a, b2, cc, d], fam, uv, mid)


def stone(b, c, r, seg, rings, seed, bands=4.0, amp=0.12, chips=3, shear=(0.0, 0.0), lump=0.16, zclip=0.0, top=None):
    """Wind-worn sandstone: lumpy, leaning, uneven undercut strata, chipped facets."""
    blob(b, c, r, seg, rings, STONE, seed, lump=lump, zclip=zclip, top=top, ledge=(amp, bands, 0.35), chips=chips,
         shear=shear)


def ell_z(r, x, y, cx=0.0, cy=0.0):
    """Height of an ellipsoid (rx, ry, rz) above its centre at (x, y), 0 outside."""
    q = 1.0 - ((x - cx) / r[0]) ** 2 - ((y - cy) / r[1]) ** 2
    return r[2] * math.sqrt(q) if q > 0 else 0.0


def ttube(b, path, radii, sides, fam, st=True, cap=False):
    """Tapered tube along a polyline (parallel-transport frames). cap closes the last ring."""
    n = len(path)
    tans = []
    for i in range(n):
        q, o = path[min(i + 1, n - 1)], path[max(i - 1, 0)]
        tans.append(K._norm((q[0] - o[0], q[1] - o[1], q[2] - o[2])))
    t0 = tans[0]
    up = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = K._norm(K._cross(t0, up))
    rings = []
    for i in range(n):
        t = tans[i]
        d = K._dot(u, t)
        u2 = (u[0] - t[0] * d, u[1] - t[1] * d, u[2] - t[2] * d)
        if math.sqrt(K._dot(u2, u2)) > 1e-6:
            u = K._norm(u2)
        v = K._cross(t, u)
        p, r = path[i], radii[i]
        rings.append([(p[0] + r * (math.cos(2 * math.pi * k / sides) * u[0] + math.sin(2 * math.pi * k / sides) * v[0]),
                       p[1] + r * (math.cos(2 * math.pi * k / sides) * u[1] + math.sin(2 * math.pi * k / sides) * v[1]),
                       p[2] + r * (math.cos(2 * math.pi * k / sides) * u[2] + math.sin(2 * math.pi * k / sides) * v[2]))
                      for k in range(sides)])
    for i in range(n - 1):
        A, B = rings[i], rings[i + 1]
        c = ((path[i][0] + path[i + 1][0]) / 2, (path[i][1] + path[i + 1][1]) / 2, (path[i][2] + path[i + 1][2]) / 2)
        for k in range(sides):
            k2 = (k + 1) % sides
            pts = [A[k], A[k2], B[k2], B[k]]
            m = ((pts[0][0] + pts[2][0]) / 2 - c[0], (pts[0][1] + pts[2][1]) / 2 - c[1], (pts[0][2] + pts[2][2]) / 2 - c[2])
            uv = ("st", [(i / (n - 1.0), k / float(sides)), (i / (n - 1.0), (k + 1) / float(sides)),
                         ((i + 1) / (n - 1.0), (k + 1) / float(sides)), ((i + 1) / (n - 1.0), k / float(sides))]) if st else None
            b.face(pts, fam, uv, m)
    if cap and radii[-1] > 1e-4:
        b.face(rings[-1], fam, None, tans[-1])


def log(b, p0, p1, r, sides, fam, caps=True):
    ttube(b, [p0, p1], [r, r], sides, fam, cap=caps)
    if caps:
        ttube_cap_start(b, p0, p1, r, sides, fam)


def ttube_cap_start(b, p0, p1, r, sides, fam):
    t = K._norm((p0[0] - p1[0], p0[1] - p1[1], p0[2] - p1[2]))
    up = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = K._norm(K._cross(t, up))
    v = K._cross(t, u)
    b.face([(p0[0] + r * (math.cos(2 * math.pi * k / sides) * u[0] + math.sin(2 * math.pi * k / sides) * v[0]),
             p0[1] + r * (math.cos(2 * math.pi * k / sides) * u[1] + math.sin(2 * math.pi * k / sides) * v[1]),
             p0[2] + r * (math.cos(2 * math.pi * k / sides) * u[2] + math.sin(2 * math.pi * k / sides) * v[2]))
            for k in range(sides)], fam, None, t)


def circ_xz(cx, cz, r, n, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cz + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def disc_y(b, cx, y, cz, r, n, fam, facing=1.0):
    pts = circ_xz(cx, cz, r, n)
    b.face([(x, y, z) for x, z in pts], fam,
           ("st", [((x - cx) / (2 * r) + 0.5, (z - cz) / (2 * r) + 0.5) for x, z in pts]), (0, facing, 0))


def ring_y(b, cx, cz, r, n, y0, y1, fam, inward=False):
    """Cylinder wall along y between y0 and y1 (outward or inward normals)."""
    pts = circ_xz(cx, cz, r, n)
    for i in range(n):
        (xa, za), (xb, zb) = pts[i], pts[(i + 1) % n]
        mx, mz = (xa + xb) / 2 - cx, (za + zb) / 2 - cz
        if inward:
            mx, mz = -mx, -mz
        b.face([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], fam,
               ("st", [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)]), (mx, 0, mz))


def annulus_y(b, cx, y, cz, r0, r1, n, fam):
    p0, p1 = circ_xz(cx, cz, r0, n), circ_xz(cx, cz, r1, n)
    for i in range(n):
        j = (i + 1) % n
        b.face([(p0[i][0], y, p0[i][1]), (p0[j][0], y, p0[j][1]), (p1[j][0], y, p1[j][1]), (p1[i][0], y, p1[i][1])],
               fam, ("st", [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)]), (0, 1, 0))


def slab(b, prof, y0, y1, fam, skip_bottom=True):
    """Extrude an (x, z) profile from y0 (back, open) to y1 (front face, +Y)."""
    b.face([(x, y1, z) for x, z in prof], fam, None, (0, 1, 0))
    cxp = sum(p[0] for p in prof) / len(prof)
    czp = sum(p[1] for p in prof) / len(prof)
    for i in range(len(prof)):
        (xa, za), (xb, zb) = prof[i], prof[(i + 1) % len(prof)]
        if skip_bottom and za < 1e-6 and zb < 1e-6:
            continue
        nx, nz = zb - za, -(xb - xa)
        if nx * ((xa + xb) / 2 - cxp) + nz * ((za + zb) / 2 - czp) < 0:
            nx, nz = -nx, -nz
        b.face([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], fam, None, (nx, 0, nz))


def arched(w0, w1, hs, ht, na):
    """Profile: rectangle x w0..w1 up to hs, elliptical arch to ht (CCW, bottom edge first)."""
    cx, rx = (w0 + w1) / 2, (w1 - w0) / 2
    return [(w0, 0.0), (w1, 0.0)] + [(cx + rx * math.cos(math.pi * i / na), hs + (ht - hs) * math.sin(math.pi * i / na))
                                     for i in range(na + 1)]


def prism(b, pts, z0, z1, fam, top_fam=None):
    """Vertical prism over a 2D polygon (top + sides, no bottom)."""
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    b.face([(x, y, z1) for x, y in pts], top_fam or fam, None, (0, 0, 1))
    for i in range(len(pts)):
        (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % len(pts)]
        b.face([(xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1)], fam, None,
               ((xa + xb) / 2 - cx, (ya + yb) / 2 - cy, 0))


def stone_poly(rng, cx, cy, r, n, rot=None):
    rot = rng.uniform(0, 2 * math.pi) if rot is None else rot
    return [(cx + r * rng.uniform(0.78, 1.08) * math.cos(rot + 2 * math.pi * i / n),
             cy + r * rng.uniform(0.78, 1.08) * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def placed(mb, x, y, z=0.0, yaw=0.0):
    out = MB()
    a = math.radians(yaw)
    out.add(mb, (x, y, z), (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))
    return out


def grid_sheet(b, pt, nu, nv, fam, want, thick=0.0, st=True):
    """Sheet from pt(u, v) (u, v in 0..1). thick > 0 adds an underside offset along -want (thin tarp)."""
    for j in range(nv):
        for i in range(nu):
            u0, u1, v0, v1 = i / float(nu), (i + 1) / float(nu), j / float(nv), (j + 1) / float(nv)
            q = [pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)]
            uv = ("st", [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]) if st else None
            wv = want(u0, v0) if callable(want) else want
            b.face(q, fam, uv, wv)
            if thick:
                n = K._norm(wv)
                b.face([(p[0] - n[0] * thick, p[1] - n[1] * thick, p[2] - n[2] * thick) for p in q], fam, uv,
                       (-n[0], -n[1], -n[2]))


# =============================================================== shared den details
def door_round(b, cx, y, cz, r, lod, back=0.3):
    """Round plank door + timber ring frame proud of the wall at y (faces +Y), iron knocker and hinges."""
    n = 18 if lod == 0 else 10
    disc_y(b, cx, y + 0.15, cz, r, n, WOOD_G)
    ring_y(b, cx, cz, r + 0.65, n, y - back, y + 0.45, WOOD_W)
    ring_y(b, cx, cz, r, n, y + 0.15, y + 0.45, WOOD_W, inward=True)
    annulus_y(b, cx, y + 0.45, cz, r, r + 0.65, n, WOOD_W)
    if lod == 0:
        ring = [(cx + 0.55 * r + 0.3 * math.cos(2 * math.pi * i / 7), y + 0.28, cz - 0.15 + 0.3 * math.sin(2 * math.pi * i / 7))
                for i in range(7)]
        H.tube(b, ring, 0.06, 3, RUST)
        for dz in (0.45 * r, -0.45 * r):
            b.box(cx - 0.92 * r, y + 0.15, cz + dz - 0.13, cx - 0.05 * r, y + 0.24, cz + dz + 0.13, RUST, "+y-z+z+x")
    hw = min(r + 0.5, DOOR_HALF - 0.05)
    b.box(cx - hw, y - 0.6, 0.0, cx + hw, y + 1.0, max(0.25, cz - r - 0.05), STONE, "-x+x+y+z")


def glow_window(b, cx, y, cz, r, lod, back=0.4):
    n = 12 if lod == 0 else 8
    disc_y(b, cx, y + 0.08, cz, r, n, BULB)
    ring_y(b, cx, cz, r + 0.32, n, y - back, y + 0.28, WOOD_W)
    ring_y(b, cx, cz, r, n, y + 0.08, y + 0.28, WOOD_W, inward=True)
    annulus_y(b, cx, y + 0.28, cz, r, r + 0.32, n, WOOD_W)
    if lod == 0:
        b.box(cx - r, y + 0.08, cz - 0.06, cx + r, y + 0.2, cz + 0.06, WOOD_W, "+y+z-z")
        b.box(cx - 0.06, y + 0.08, cz - r, cx + 0.06, y + 0.2, cz + r, WOOD_W, "+y-x+x")


def lantern(b, x, y, z, lod, arm=0.4):
    """Wall lantern: iron arm out along +Y from the wall at y, warm bulb hanging below."""
    b.box(x - 0.06, y - 0.1, z + 0.55, x + 0.06, y + arm, z + 0.67, RUST, "-x+x+y+z-z")
    H.octa(b, x, y + arm - 0.05, z, 0.24, 0.24, 0.4, BULB)
    if lod == 0:
        b.face([(x - 0.3, y + arm - 0.35, z + 0.3), (x + 0.3, y + arm - 0.35, z + 0.3), (x + 0.3, y + arm + 0.25, z + 0.3),
                (x - 0.3, y + arm + 0.25, z + 0.3)], RUST, None, (0, 0, -1))
        cx, cy = x, y + arm - 0.05
        apex = (cx, cy, z + 0.58)
        sq = [(cx - 0.3, cy - 0.3, z + 0.3), (cx + 0.3, cy - 0.3, z + 0.3), (cx + 0.3, cy + 0.3, z + 0.3), (cx - 0.3, cy + 0.3, z + 0.3)]
        for i in range(4):
            a, c = sq[i], sq[(i + 1) % 4]
            b.face([a, c, apex], RUST, None, ((a[0] + c[0]) / 2 - cx, (a[1] + c[1]) / 2 - cy, 0.3))


def tuft(b, x, y, z, s, seed, lod):
    blob(b, (x, y, z - 0.15 * s), (0.9 * s, 0.8 * s, 0.7 * s), 8 if lod == 0 else 6, 6 if lod == 0 else 4, BRUSH, seed,
         lump=0.35, zclip=z - 0.1)


def rock_on(b, x, y, z, r, seed, lod):
    stone(b, (x, y, z), r, 10 if lod == 0 else 6, 8 if lod == 0 else 4, seed, bands=2.0, amp=0.12, chips=2,
          lump=0.2, zclip=z - r[2] * 0.4)


def viga(b, x, z, y0, y1, r, lod):
    log(b, (x, y0, z), (x, y1, z), r, 7 if lod == 0 else 5, WOOD_W)


def tarp_patch(b, pt, nu, nv, fam):
    grid_sheet(b, pt, nu, nv, fam, lambda u, v: _sheet_normal(pt, u, v, nu, nv), thick=0.05)


def _sheet_normal(pt, u, v, nu, nv):
    du, dv = 0.5 / nu, 0.5 / nv
    a, b2, c = pt(u, v), pt(u + du, v), pt(u, v + dv)
    n = K._cross((b2[0] - a[0], b2[1] - a[1], b2[2] - a[2]), (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
    if n[2] < 0:
        n = (-n[0], -n[1], -n[2])
    return n


def rope(b, p0, p1, sag, lod, r=0.05):
    n = 5 if lod == 0 else 3
    pts = [(p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t - sag * math.sin(math.pi * t))
           for t in (i / float(n - 1) for i in range(n))]
    ttube(b, pts, [r] * n, 3, ROPE)


def stake(b, x, y, lod):
    b.box(x - 0.09, y - 0.09, 0.0, x + 0.09, y + 0.09, 0.55, WOOD_W, "-x+x-y+y+z")


# =============================================================== den plot base / border / gate
def den_plot_base(lod):
    """40 x 40 sand pad on the plot top with a sandstone curb (gap at the gate) and a flagstone walk."""
    b = MB()
    half, inner = PLOT / 2, PLOT / 2 - 1.0
    n = 8 if lod == 0 else 4
    w = waves(41, 5)

    def hz(x, y):
        e = min(inner - abs(x), inner - abs(y), 4.0) / 4.0
        return PAD + 0.07 * e * (0.5 + 0.5 * lumpf(w, (x / 19.0, y / 19.0, 0.3)))
    for j in range(n):
        for i in range(n):
            x0, x1 = -inner + 2 * inner * i / n, -inner + 2 * inner * (i + 1) / n
            y0, y1 = -inner + 2 * inner * j / n, -inner + 2 * inner * (j + 1) / n
            b.face([(x0, y0, hz(x0, y0)), (x1, y0, hz(x1, y0)), (x1, y1, hz(x1, y1)), (x0, y1, hz(x0, y1))], SAND, None, (0, 0, 1))
    g0, g1 = -DOOR_HALF, DOOR_HALF
    b.rect_z(PAD, g0, g1, inner, half, 1, SAND)                       # gate gap
    b.rect_y(half, g0, g1, -1.0, PAD, 1, SAND)
    ch = 0.32
    curbs = [(-half, -half, half, -inner, "-y+z+y"), (-half, inner, g0, half, "+y+z-y+x"), (g1, inner, half, half, "+y+z-y-x"),
             (-half, -inner, -inner, inner, "-x+z+x"), (inner, -inner, half, inner, "+x+z-x")]
    for x0, y0, x1, y1, faces in curbs:
        b.box(x0, y0, 0.0, x1, y1, ch, STONE, faces)
    for x0, y0, x1, y1, s, axis in ((-half, -half, half, -half, -1, "y"), (-half, half, g0, half, 1, "y"), (g1, half, half, half, 1, "y"),
                                    (-half, -half, -half, half, -1, "x"), (half, -half, half, half, 1, "x")):
        if axis == "y":
            b.rect_y(y0, x0, x1, -1.0, 0.0, s, STONE)
        else:
            b.rect_x(x0, y0, y1, -1.0, 0.0, s, STONE)
    rng = random.Random(7)
    ys = [18.4, 15.9, 13.3, 10.6, 7.9, 5.3, 2.6, 0.0, -2.7, -5.4, -8.0, -10.4] if lod == 0 else [17.0, 11.5, 6.0, 0.5, -5.0, -10.0]
    for k, y in enumerate(ys):
        x = rng.uniform(-0.7, 0.7) + (0.45 if k % 2 else -0.45)
        prism(b, stone_poly(rng, x, y, rng.uniform(0.95, 1.2), 7 if lod == 0 else 5), 0.0, 0.17, STONE)
    return b


def border_pillar(b, x, lod):
    """Dry-stacked sandstone pillar centred at (x, 0), ~1 x 1, 3.15 tall: courses of uneven height, each slightly
    turned and offset (hand-laid look), irregular cap slab."""
    rng = random.Random(int(x * 10) + 77)
    z = 0.0
    for k, hgt in enumerate((1.1, 0.85, 0.9)):
        yaw = math.radians(rng.uniform(-6, 6))
        hw, hd = 0.5 + rng.uniform(-0.04, 0.04), 0.5 + rng.uniform(-0.04, 0.04)
        ox, oy = rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04)
        pts = [(x + ox + (cx * math.cos(yaw) - cy * math.sin(yaw)), oy + (cx * math.sin(yaw) + cy * math.cos(yaw)))
               for cx, cy in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]
        prism(b, pts, z, z + hgt - 0.02, STONE)
        z += hgt
    yaw = math.radians(rng.uniform(-8, 8))
    cap = [(x + r_ * math.cos(yaw + a_), r_ * math.sin(yaw + a_)) for a_, r_ in
           ((math.radians(45), 0.9), (math.radians(130), 0.84), (math.radians(222), 0.9), (math.radians(318), 0.86))]
    prism(b, cap, z - 0.02, z + 0.3, STONE)
    if lod == 0:
        b.box(x - 0.22, -0.2, z + 0.3, x + 0.24, 0.22, z + 0.55, STONE, "-x+x-y+y+z")


def den_border_segment(lod):
    """One 7.8-stud run: pillar centred at local x 0, sandstone plinth + two timber rails to x 7.8 (next pillar)."""
    b = MB()
    border_pillar(b, 0.0, lod)
    b.box(0.5, -0.28, 0.0, SEG - 0.5, 0.28, 0.45, STONE, "-y+y+z")
    sides = 6 if lod == 0 else 4
    for z, sag in ((1.45, 0.05), (2.45, 0.08)):
        ttube(b, [(0.45, 0.0, z), (SEG / 2, 0.0, z - sag), (SEG - 0.45, 0.0, z)], [0.15] * 3, sides, WOOD_G)
    b.box(SEG / 2 - 0.1, -0.12, 0.45, SEG / 2 + 0.1, 0.12, 2.75, WOOD_W, "-x+x-y+y+z")
    if lod == 0:
        for x in (0.62, SEG - 0.62):
            for z in (1.45, 2.45):
                H.cyl_z(b, x, 0.0, z - 0.2, z + 0.2, 0.2, 5, ROPE, st=False)
    return b


def den_border_pillar(lod):
    b = MB()
    border_pillar(b, 0.0, lod)
    return b


def den_gate(lod):
    """Front gate = DenDoor visual. Opening x -3..3, clear 0..8 (beam bottom 9.2); GateLeaf = two low swing
    leaves (non-colliding door panel, hinges at x +-2.98). Own left pillar at x -3.9; the right pillar is the
    next border segment's. Sign board on the beam faces the road (+Y) for a SurfaceGui den name."""
    b = MB()
    border_pillar(b, -SEG / 2, lod)
    for s in (-1, 1):
        x0, x1 = sorted((s * 3.0, s * 3.4))
        b.box(x0, -0.3, 0.0, x1, 0.3, 10.0, WOOD_W, "-x+x-y+y+z")
    log(b, (-4.7, 0.0, 9.55), (4.7, 0.0, 9.55), 0.33, 8 if lod == 0 else 5, WOOD_W)
    b.box(-2.7, -0.12, 10.0, 2.7, 0.12, 11.4, WOOD_G, "-x+x-y+y+z")
    for x in (-2.2, 2.2):
        b.box(x - 0.1, -0.1, 9.8, x + 0.1, 0.1, 10.05, WOOD_W, "-x+x-y+y")
    for x in (-4.35, 4.35):
        rope(b, (x, 0.0, 9.3), (x, 0.0, 8.95), 0.0, lod)
        H.octa(b, x, 0.0, 8.65, 0.22, 0.22, 0.36, BULB)
    if lod == 0:
        for x in (-3.2, 3.2):
            b.box(x - 0.24, -0.34, 4.0, x + 0.24, 0.34, 4.25, RUST, "-y+y+z-z")
    for s in (-1, 1):                                                       # GateLeaf (door panel)
        xa, xb = sorted((s * 0.04, s * 2.98))
        nplank = 3 if lod == 0 else 2
        for k in range(nplank):
            px0 = xa + (xb - xa) * k / nplank + 0.03
            px1 = xa + (xb - xa) * (k + 1) / nplank - 0.03
            b.box(px0, -0.06, 0.45, px1, 0.06, 3.3 + (0.15 if k == 1 else 0.0), "GateLeaf/wood_weathered", "-x+x-y+y+z")
        for z in (0.9, 2.7):
            b.box(xa, -0.14, z, xb, -0.06, z + 0.3, "GateLeaf/wood_warm", "-y+z-z-x+x")
        if lod == 0:
            b.box(xa + 0.15, -0.16, 1.2, xb - 0.15, -0.14, 2.7, "GateLeaf/wood_warm", "-y")
    return b


# =============================================================== den shells (plot frame, front y -12)
HILL_A = ((0.0, -16.6, 0.0), (14.5, 3.6, 11.5))


def den_shell_a(lod):
    """'Burrow Cottage': adobe gable-arch facade set into a sand hillock, round door, striped tarp canopy over
    the door (above the DoorPath only), vigas, glowing round window, wall lantern, adobe chimney."""
    b = MB()
    seg, rings = (28, 12) if lod == 0 else (14, 6)
    (hc, hr) = HILL_A
    blob(b, hc, hr, seg, rings, SAND, 11, lump=0.1, zclip=0.0)
    for s in (-1, 1):
        blob(b, (s * 9.6, -13.6, 0.0), (3.8, 1.3, 4.4), 10 if lod == 0 else 6, 6 if lod == 0 else 4, SAND, 12 + s, lump=0.08, zclip=0.0)
    W, HS, TOP = 7.0, 7.6, 10.6
    slab(b, arched(-W, W, HS, TOP, 10 if lod == 0 else 5), -12.9, -12.0, ADOBE)
    for s in (-1, 1):
        prof = [(W, 0.0), (W + 1.2, 0.0), (W + 1.2, 3.8), (W, 5.6)] if s > 0 else [(-W - 1.2, 0.0), (-W, 0.0), (-W, 5.6), (-W - 1.2, 3.8)]
        slab(b, prof, -13.4, -12.0, ADOBE)
    door_round(b, 0.0, -12.0, 3.55, 3.0, lod, back=0.2)
    glow_window(b, 4.7, -12.0, 5.5, 0.85, lod)
    lantern(b, -4.6, -12.0, 5.6, lod)
    for x in ((-6.0, -4.5, 4.5, 6.0) if lod == 0 else (-5.2, 5.2)):
        viga(b, x, 8.3, -13.0, -11.45, 0.22, lod)
    # tarp canopy over the door (x -3..3, above 8 so the DoorPath stays clear)
    nu = 4 if lod == 0 else 2

    def can(u, v):
        x = -2.95 + 5.9 * u
        y = -12.0 + 2.0 * v
        return (x, y, 9.7 - 1.0 * v - 0.18 * math.sin(math.pi * u) * v)
    tarp_patch(b, can, nu, 2, TARP_X)
    b.face([can(0, 1), can(1, 1), (2.95, -10.0, 8.35), (-2.95, -10.0, 8.35)], TARP_X, None, (0, 1, 0))
    for x in (-2.8, 2.8):
        ttube(b, [(x, -12.0, 8.2), (x, -10.1, 8.62)], [0.09, 0.09], 4, WOOD_W)
    # chimney on the hill, rocks, dry tufts, exposed brick patches
    cz = ell_z(hr, 6.6, -16.8, hc[0], hc[1])
    H.cyl_z(b, 6.6, -16.8, cz - 1.0, cz + 2.0, 0.8, 8 if lod == 0 else 6, ADOBE, r1=0.62, top=ADOBE, st=False)
    H.cyl_z(b, 6.6, -16.8, cz + 2.0, cz + 2.9, 0.28, 6, RUST, st=False)
    H.cyl_z(b, 6.6, -16.8, cz + 2.9, cz + 3.25, 0.5, 6, RUST, r1=0.08, st=False)
    for x, y, r, sd in ((-8.6, -17.2, (1.5, 1.1, 1.0), 21), (11.0, -15.6, (1.2, 0.9, 0.8), 22)):
        rock_on(b, x, y, ell_z(hr, x, y, hc[0], hc[1]) - 0.25, r, sd, lod)
    for x, y, s, sd in ((-3.5, -17.6, 0.9, 31), (9.0, -18.0, 1.0, 32), (-12.2, -15.4, 0.8, 33)):
        tuft(b, x, y, ell_z(hr, x, y, hc[0], hc[1]), s, sd, lod)
    if lod == 0:
        for x0, z0, x1, z1 in ((-6.2, 1.2, -4.6, 2.3), (3.6, 7.6, 5.4, 8.5), (5.2, 1.0, 6.4, 1.9)):
            b.rect_y(-11.98, x0, x1, z0, z1, 1, ABRICK)
    return b


def den_shell_b(lod):
    """'Canvas Burrow': curved adobe retaining wall with a round door into a low hillock, the hillock roofed by a
    patched canvas tarp on a timber ridge and A-frame trestles, tied down with ropes; glowing windows, lanterns."""
    b = MB()
    seg, rings = (26, 10) if lod == 0 else (14, 6)
    hc, hr = (0.0, -16.2, 0.0), (14.0, 3.6, 8.4)
    blob(b, hc, hr, seg, rings, SAND, 51, lump=0.1, zclip=0.0)
    R, cy = 16.0, -28.0
    a0, a1 = math.asin(math.sqrt(1 - (9.0 / R) ** 2)), math.pi - math.asin(math.sqrt(1 - (9.0 / R) ** 2))
    ws = 14 if lod == 0 else 8
    H.cyl_z(b, 0.0, cy, 0.0, 6.4, R, ws, ADOBE, a0=a0, a1=a1, st=False)
    H.annulus_z(b, 0.0, cy, 6.4, R - 0.9, R, ws, ADOBE, a0=a0, a1=a1)
    for a, sg in ((a0, 1.0), (a1, -1.0)):                    # wall ends face away along the arc
        p0 = (R * math.cos(a), cy + R * math.sin(a))
        p1 = ((R - 0.9) * math.cos(a), cy + (R - 0.9) * math.sin(a))
        b.face([(p0[0], p0[1], 0), (p1[0], p1[1], 0), (p1[0], p1[1], 6.4), (p0[0], p0[1], 6.4)], ADOBE, None,
               (sg * math.sin(a), -sg * math.cos(a), 0))
    door_round(b, 0.0, -12.0, 3.3, 2.8, lod, back=0.6)
    for s in (-1, 1):
        x = s * 6.6
        yw = cy + math.sqrt(R * R - x * x)
        glow_window(b, x, yw, 3.8, 0.75, lod, back=0.8)
        x = s * 4.3
        lantern(b, x, cy + math.sqrt(R * R - x * x), 4.9, lod, arm=0.4)
    # ridge + A-frame trestles
    sides = 7 if lod == 0 else 5
    log(b, (-12.4, -16.0, 11.85), (12.4, -16.0, 11.85), 0.24, sides, WOOD_W)
    for x in (-11.8, 11.8):
        for y0 in (-12.4, -19.6):
            ttube(b, [(x, y0, 0.0), (x, -16.0, 12.15)], [0.2, 0.17], 5 if lod == 0 else 4, WOOD_W)
        ttube(b, [(x, -13.5, 4.2), (x, -18.5, 4.2)], [0.12, 0.12], 4, WOOD_W)
    prof = [(-12.0, 7.3), (-13.9, 9.8), (-16.0, 11.75), (-18.1, 9.6), (-19.9, 7.0)]
    bays = [(-11.6, -3.9), (-3.9, 3.9), (3.9, 11.6)]
    fams = [[TARP_S, TARP_R], [TARP_T, TARP_S], [TARP_S, TARP_X]]
    nu = 3 if lod == 0 else 1
    for bi, (x0, x1) in enumerate(bays):
        for side in (0, 1):
            pa, pb = (prof[0], prof[2]) if side == 0 else (prof[2], prof[4])
            pm = prof[1] if side == 0 else prof[3]

            def pt(u, v, x0=x0, x1=x1, pa=pa, pb=pb, pm=pm):
                x = x0 + (x1 - x0) * u
                if v <= 0.5:
                    t = v / 0.5
                    y, z = pa[0] + (pm[0] - pa[0]) * t, pa[1] + (pm[1] - pa[1]) * t
                else:
                    t = (v - 0.5) / 0.5
                    y, z = pm[0] + (pb[0] - pm[0]) * t, pm[1] + (pb[1] - pm[1]) * t
                edge = min(v, 1 - v) * 2
                return (x, y, z - 0.38 * math.sin(math.pi * u) * (0.4 + 0.6 * edge))
            tarp_patch(b, pt, nu, 2, fams[bi][side])
    for x, ys in ((-11.6, (-12.0, -19.9)), (11.6, (-12.0, -19.9))):
        for y, zz in zip(ys, (7.3, 7.0)):
            sx, sy = x + (1.4 if x > 0 else -1.4), y + (-0.4 if y > -16 else 0.3)
            rope(b, (x, y, zz), (sx, sy, 0.3), 0.25, lod)
            stake(b, sx, sy, lod)
    b.box(-2.3, -11.95, 7.5, 2.3, -11.75, 8.6, WOOD_G, "-x+x-y+y+z-z")                # hanging sign
    for x in (-1.9, 1.9):
        rope(b, (x, -11.85, 8.6), (x, -12.0, 9.3), 0.0, lod, r=0.04)
    for x, y, r, sd in ((-13.4, -14.2, (1.4, 1.1, 1.1), 61), (13.2, -17.8, (1.6, 1.2, 1.2), 62)):
        rock_on(b, x, y, 0.4, r, sd, lod)
    for x, y, s, sd in ((-13.0, -18.6, 1.1, 71), (13.6, -14.0, 0.9, 72)):
        tuft(b, x, y, 0.0, s, sd, lod)
    if lod == 0:
        for xc, z0, z1 in ((-5.6, 1.0, 2.2), (6.8, 5.2, 6.0)):
            a = math.acos(xc / R)
            yw = cy + R * math.sin(a) + 0.02
            b.face([(xc - 0.8, yw, z0), (xc + 0.8, yw, z0), (xc + 0.8, yw, z1), (xc - 0.8, yw, z1)], ABRICK, None,
                   (math.cos(a), math.sin(a), 0))
    return b


def den_shell_c(lod):
    """'Twin Domes': two beehive adobe domes in front of a low hillock; the big dome's vestibule carries the round
    door on the DoorPath centre; vigas, glowing window, stove pipe, a striped shade sail to a timber pole, a ladder
    and a potted agave."""
    b = MB()
    seg, rings = (24, 10) if lod == 0 else (12, 6)
    hr = (15.2, 2.2, 6.2)
    blob(b, (0.0, -18.0, 0.0), hr, seg, rings, SAND, 81, lump=0.12, zclip=0.0)
    big_c, big_r = (0.0, -16.5, 0.0), (5.8, 4.3, 9.2)
    sm_c, sm_r = (10.2, -16.9, 0.0), (4.0, 3.5, 6.4)
    blob(b, big_c, big_r, 22 if lod == 0 else 12, 12 if lod == 0 else 8, ADOBE, 82, lump=0.03, zclip=0.0)
    blob(b, sm_c, sm_r, 18 if lod == 0 else 10, 10 if lod == 0 else 6, ADOBE, 83, lump=0.03, zclip=0.0)
    slab(b, arched(-4.0, 4.0, 4.6, 7.0, 8 if lod == 0 else 4), -14.8, -12.0, ADOBE)
    door_round(b, 0.0, -12.0, 3.2, 2.7, lod, back=0.2)
    for x in ((-2.8, 0.0, 2.8) if lod == 0 else (-1.6, 1.6)):
        zv = 7.9
        yv = big_c[1] + big_r[1] * math.sqrt(max(0.0, 1 - (zv / big_r[2]) ** 2 - ((x - big_c[0]) / big_r[0]) ** 2))
        viga(b, x, zv, yv - 1.0, yv + 0.75, 0.2, lod)
    yw = sm_c[1] + sm_r[1] * math.sqrt(1 - (3.2 / sm_r[2]) ** 2)
    glow_window(b, sm_c[0], yw, 3.2, 0.8, lod, back=0.9)
    lantern(b, 4.25, -12.0, 5.0, lod)
    H.cyl_z(b, 10.6, -17.0, 5.6, 8.3, 0.3, 6, RUST, st=False)
    H.cyl_z(b, 10.6, -17.0, 8.3, 8.75, 0.52, 6, RUST, r1=0.08, st=False)
    for x, y, z0, z1 in ((0.0, -16.5, 8.9, 10.4), (9.4, -16.9, 6.1, 7.6)):
        ttube(b, [(x, y, z0), (x, y, z1)], [0.13, 0.1], 5, WOOD_W, cap=True)
    PX, PY = 16.2, -12.7
    ttube(b, [(PX, PY, 0.0), (PX, PY, 9.2)], [0.22, 0.17], 6 if lod == 0 else 4, WOOD_G, cap=True)
    A, B, C = (0.0, -16.5, 10.25), (9.4, -16.9, 7.45), (PX, PY, 8.9)
    nseg = 4 if lod == 0 else 2

    def bary(i, j):
        u, v = i / float(nseg), j / float(nseg)
        w = 1 - u - v
        p = (A[0] * w + B[0] * u + C[0] * v, A[1] * w + B[1] * u + C[1] * v, A[2] * w + B[2] * u + C[2] * v)
        return (p[0], p[1], p[2] - 3.6 * u * v * w), (u, v)
    for j in range(nseg):
        for i in range(nseg - j):
            tris = [[(i, j), (i + 1, j), (i, j + 1)]]
            if i + j + 1 < nseg:
                tris.append([(i + 1, j), (i + 1, j + 1), (i, j + 1)])
            for tri in tris:
                pts = [bary(*q) for q in tri]
                b.face([p for p, _ in pts], TARP_X, ("st", [s for _, s in pts]), (0, 0, 1))
                b.face([(p[0], p[1], p[2] - 0.05) for p, _ in pts], TARP_X, ("st", [s for _, s in pts]), (0, 0, -1))
    rope(b, C, (17.4, -13.4, 0.2), 0.4, lod)
    stake(b, 17.4, -13.4, lod)
    if lod == 0:
        for s in (-1, 1):                                                           # ladder on the small dome
            x0 = 13.6 + s * 0.55
            ttube(b, [(x0, -13.3, 0.0), (x0 - 0.9, -15.0, 5.6)], [0.09, 0.09], 4, WOOD_W)
        for k in range(1, 6):
            t = k / 6.0
            x, y, z = 13.6 - 0.9 * t, -13.3 - 1.7 * t, 5.6 * t
            ttube(b, [(x - 0.55, y, z), (x + 0.55, y, z)], [0.06, 0.06], 3, WOOD_G)
        H.cyl_z(b, 5.2, -12.8, 0.0, 1.0, 0.55, 8, CLAY, r1=0.68, st=True)                # potted agave
        H.annulus_z(b, 5.2, -12.8, 1.0, 0.5, 0.68, 8, CLAY)
        for k in range(5):
            a = 2 * math.pi * k / 5 + 0.3
            leaf(b, (5.2, -12.8, 0.95), a, 52.0, 1.0, 0.22, AGAVE, segs=2, seed=k)
        for x0, z0, x1, z1 in ((-3.6, 1.0, -2.6, 1.9), (2.7, 5.3, 3.7, 6.0)):
            b.rect_y(-11.98, x0, x1, z0, z1, 1, ABRICK)
    for x, y, r, sd in ((-12.0, -15.4, (1.5, 1.2, 1.1), 91), (-6.8, -14.2, (1.0, 0.8, 0.7), 96)):
        rock_on(b, x, y, 0.35, r, sd, lod)
    for x, y, s, sd in ((-9.6, -18.4, 1.0, 93), (5.6, -19.2, 0.9, 94), (-14.0, -17.8, 0.8, 95), (15.6, -18.6, 0.8, 97)):
        tuft(b, x, y, ell_z(hr, x, y, 0.0, -18.0), s, sd, lod)
    return b


# =============================================================== plants
def leaf(b, base, yaw, pitch_deg, length, width, fam, segs=4, seed=0, curl=0.55, thick=0.05):
    """Succulent blade from base, heading yaw (rad) rising at pitch, tip drooping by curl; V-channel."""
    dh = (math.cos(yaw), math.sin(yaw), 0.0)
    side = (-math.sin(yaw), math.cos(yaw), 0.0)
    p0 = math.radians(pitch_deg)
    rings = []
    pos = list(base)
    for k in range(segs + 1):
        t = k / float(segs)
        if k > 0:
            p = p0 - curl * t * t * 1.4
            step = length / segs
            pos = [pos[0] + dh[0] * step * math.cos(p), pos[1] + dh[1] * step * math.cos(p), pos[2] + step * math.sin(p)]
        w = width * min(1.0, 0.45 + 2.2 * t) * (1.0 - t) ** 0.85
        up = (0.0, 0.0, 1.0)
        rings.append(([pos[0] - side[0] * w, pos[1] - side[1] * w, pos[2] + 0.12 * w],
                      [pos[0], pos[1], pos[2] - 0.12 * w],
                      [pos[0] + side[0] * w, pos[1] + side[1] * w, pos[2] + 0.12 * w], t))
    for k in range(segs):
        (l0, m0, r0, t0), (l1, m1, r1, t1) = rings[k], rings[k + 1]
        for a0, a1, b0, b1, u0, u1 in ((l0, l1, m0, m1, 0.0, 0.5), (m0, m1, r0, r1, 0.5, 1.0)):
            top = [a0, b0, b1, a1]
            uv = ("st", [(u0, t0), (u1, t0), (u1, t1), (u0, t1)])
            b.face(top, fam, uv, (0, 0, 1))
            bot = [(p[0], p[1], p[2] - thick) for p in top]
            b.face(bot, fam, uv, (0, 0, -1))
    return b


def rib_column(b, cx, cy, z0, z1, r, ribs, rings, fam, dome=3):
    """Ribbed cactus column with a rounded top (st UVs: u around, v up)."""
    n = ribs * 2
    prof = []
    for k in range(rings + 1):
        prof.append((z0 + (z1 - z0) * k / rings, r))
    for k in range(1, dome + 1):
        a = (math.pi / 2) * k / (dome + 0.0)
        prof.append((z1 + r * 0.9 * math.sin(a), r * math.cos(a) if k < dome else 0.0))
    tot = len(prof) - 1
    for j in range(tot):
        (za, ra), (zb, rb) = prof[j], prof[j + 1]
        for i in range(n):
            i2 = (i + 1) % n
            fa, fb = (1.0 if i % 2 == 0 else 0.8), (1.0 if i2 % 2 == 0 else 0.8)
            angs = (2 * math.pi * i / n, 2 * math.pi * (i + 1) / n)
            P0 = (cx + ra * fa * math.cos(angs[0]), cy + ra * fa * math.sin(angs[0]), za)
            P1 = (cx + ra * fb * math.cos(angs[1]), cy + ra * fb * math.sin(angs[1]), za)
            P2 = (cx + rb * fb * math.cos(angs[1]), cy + rb * fb * math.sin(angs[1]), zb)
            P3 = (cx + rb * fa * math.cos(angs[0]), cy + rb * fa * math.sin(angs[0]), zb)
            am = (angs[0] + angs[1]) / 2
            uv = ("st", [(i / float(n), j / float(tot)), ((i + 1) / float(n), j / float(tot)),
                         ((i + 1) / float(n), (j + 1) / float(tot)), (i / float(n), (j + 1) / float(tot))])
            if rb < 1e-6:
                b.face([P0, P1, P2], fam, ("st", uv[1][:3]), (math.cos(am), math.sin(am), 0.6))
            else:
                b.face([P0, P1, P2, P3], fam, uv, (math.cos(am), math.sin(am), (ra - rb) / max(zb - za, 1e-3)))


def _card_pair(b, p, nrm, w, h, reg, rng, single=False):
    """Two crossed alpha leaf cards (one if single) centred at p, facing roughly along nrm."""
    nrm = K._norm(nrm)
    up = K._norm((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 1.0))
    a = K._cross(up, nrm)
    if math.sqrt(K._dot(a, a)) < 1e-4:
        a = (1.0, 0.0, 0.0)
    a = K._norm(a)
    bb = K._norm(K._cross(nrm, a))
    for ax, fac in ((a, nrm),) if single else ((a, nrm), (nrm, a)):
        pts = [(p[0] - ax[0] * w - bb[0] * h, p[1] - ax[1] * w - bb[1] * h, p[2] - ax[2] * w - bb[2] * h),
               (p[0] + ax[0] * w - bb[0] * h, p[1] + ax[1] * w - bb[1] * h, p[2] + ax[2] * w - bb[2] * h),
               (p[0] + ax[0] * w + bb[0] * h, p[1] + ax[1] * w + bb[1] * h, p[2] + ax[2] * w + bb[2] * h),
               (p[0] - ax[0] * w + bb[0] * h, p[1] - ax[1] * w + bb[1] * h, p[2] - ax[2] * w + bb[2] * h)]
        b.face(pts, reg, ("st", [(0, 0), (1, 0), (1, 1), (0, 1)]), K._cross(ax, bb) if K._dot(K._cross(ax, bb), fac) >= 0
               else tuple(-v for v in K._cross(ax, bb)))


def scrub_bush(lod, seed, R, trunks, cards, card_wh, regs, wand=False):
    """Scrubby desert bush: twiggy woody core (forked trunks) + clustered alpha leaf cards over an irregular dome."""
    b = MB()
    rng = random.Random(seed)
    w = waves(seed + 1, 5)
    tips = []
    for t in range(trunks):
        a = 2 * math.pi * t / trunks + rng.uniform(-0.4, 0.4)
        lean = rng.uniform(0.35, 0.75) if not wand else rng.uniform(0.15, 0.4)
        base = (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 0.0)
        hgt = R[2] * rng.uniform(0.55, 0.8) if not wand else R[2] * rng.uniform(0.75, 1.0)
        n = 3 if lod == 0 else 2
        pts = [base]
        for k in range(1, n + 1):
            f = k / float(n)
            bend = math.sin(f * 2.0 + t) * 0.25
            pts.append((base[0] + math.cos(a) * R[0] * lean * f + bend * 0.3, base[1] + math.sin(a) * R[1] * lean * f,
                        hgt * (f ** 0.85)))
        ttube(b, pts, [0.11, 0.08, 0.05, 0.03][:len(pts)], 3, "HollowScrub/twig")
        tips.append(pts[-1])
        if lod == 0:
            for _ in range(2):                                              # forks
                p0 = pts[1 + rng.randrange(len(pts) - 1)]
                aa = a + rng.uniform(-1.1, 1.1)
                p1 = (p0[0] + math.cos(aa) * R[0] * 0.38, p0[1] + math.sin(aa) * R[1] * 0.38, p0[2] + R[2] * rng.uniform(0.18, 0.38))
                ttube(b, [p0, p1], [0.05, 0.02], 3, "HollowScrub/twig")
                tips.append(p1)
    nc = cards if lod == 0 else max(6, cards // 2)
    for k in range(nc):
        if wand and tips and k % 2 == 0:
            tp = tips[k % len(tips)]
            p = (tp[0] + rng.uniform(-0.35, 0.35), tp[1] + rng.uniform(-0.35, 0.35), tp[2] - rng.uniform(0.0, 1.0))
            nrm = (p[0], p[1], 0.6)
        else:
            phi = rng.uniform(0, 2 * math.pi)
            ct = rng.uniform(0.05, 1.0) ** 0.7
            d = (math.cos(phi) * math.sqrt(1 - ct * ct), math.sin(phi) * math.sqrt(1 - ct * ct), ct)
            rr = rng.uniform(0.55, 0.98) * (1.0 + 0.25 * lumpf(w, d))
            p = (d[0] * R[0] * rr, d[1] * R[1] * rr, max(0.45, d[2] * R[2] * rr))
            nrm = d
        sc = rng.uniform(0.8, 1.2)
        _card_pair(b, p, nrm, card_wh[0] * sc, card_wh[1] * sc, "HollowScrub/" + regs[k % len(regs)], rng, single=(lod != 0))
    return b


def hol_shrub_a(lod):
    """Sagebrush: low irregular dome ~4.4 x 4 x 2.4, dusty grey-green leaf clusters on a forked woody core."""
    return scrub_bush(lod, 101, (2.2, 2.0, 2.3), 6 if lod == 0 else 4, 60, (0.62, 0.55), ["sage_a", "sage_b", "olive_a"])


def hol_shrub_b(lod):
    """Creosote bush: taller, airy, olive; leaf clusters crowd the tips of springy wands. ~5 x 5 x 3.5."""
    return scrub_bush(lod, 111, (2.6, 2.5, 3.4), 8 if lod == 0 else 5, 52, (0.62, 0.6), ["olive_a", "olive_b", "sage_b"],
                      wand=True)


def hol_tumbleweed(lod):
    """Tumbleweed d ~3.2: one airy, see-through tangle of thin curved straw twigs (no core). Rests on the ground."""
    b = MB()
    R, cz = 1.55, 1.55
    rng = random.Random(122)
    ncurve, m = (24, 4) if lod == 0 else (14, 3)
    for k in range(ncurve):
        p = [rng.gauss(0, 1) for _ in range(3)]
        p = K._norm(p)
        rr = R * rng.uniform(0.45, 1.0)
        pos = [p[0] * rr, p[1] * rr, p[2] * rr]
        dirn = K._norm(K._cross(p, K._norm((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))))
        pts = []
        step = rng.uniform(0.55, 0.85)
        for i in range(m + 1):
            pts.append((pos[0], pos[1], cz + pos[2] * 0.92))
            turn = K._norm((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
            dirn = K._norm((dirn[0] + 0.55 * turn[0], dirn[1] + 0.55 * turn[1], dirn[2] + 0.55 * turn[2]))
            pos = [pos[0] + dirn[0] * step, pos[1] + dirn[1] * step, pos[2] + dirn[2] * step]
            ln = math.sqrt(K._dot(pos, pos))
            if ln > R:                                          # curl back inside the ball
                pos = [v * R / ln * 0.97 for v in pos]
                dirn = K._norm((-pos[0] + dirn[0], -pos[1] + dirn[1], -pos[2] + dirn[2]))
        ttube(b, pts, [rng.uniform(0.03, 0.045)] * len(pts), 3, TUMBLE)
    return b


def hol_succulent_agave(lod):
    """Agave rosette, d ~5, h ~2.2: outer and inner whorls of waxy blue-green V-channel leaves."""
    b = MB()
    segs = 4 if lod == 0 else 2
    whorls = [(9, 22.0, 2.5, 0.42, 0.0), (7, 48.0, 2.0, 0.36, 0.35), (4, 72.0, 1.3, 0.28, 0.9)] if lod == 0 else \
        [(7, 24.0, 2.5, 0.45, 0.0), (5, 55.0, 1.9, 0.36, 0.4)]
    for n, pitch, ln, w, off in whorls:
        for k in range(n):
            a = 2 * math.pi * k / n + off
            leaf(b, (0.15 * math.cos(a), 0.15 * math.sin(a), 0.12), a, pitch, ln, w, AGAVE, segs=segs, seed=k)
    H.cyl_z(b, 0.0, 0.0, 0.0, 0.9, 0.35, 6, AGAVE, r1=0.05, st=True)
    return b


def hol_succulent_column(lod):
    """Columnar cactus cluster (cartoon saguaro-ish main column with two arms, two short columns, pink flowers)."""
    b = MB()
    ribs = 8 if lod == 0 else 6
    rings = 4 if lod == 0 else 2
    rib_column(b, 0.0, 0.0, 0.0, 4.4, 0.6, ribs, rings, CACTUS, dome=3 if lod == 0 else 2)
    rib_column(b, 1.15, 0.55, 0.0, 1.9, 0.42, ribs - 2, 2, CACTUS, dome=2)
    rib_column(b, -0.9, 0.85, 0.0, 1.2, 0.36, ribs - 2, 1, CACTUS, dome=2)
    sides = 8 if lod == 0 else 5
    for s, z0, h in ((1, 1.9, 1.7), (-1, 2.6, 1.2)):
        pts = [(0.4 * s, 0.0, z0), (1.0 * s, 0.0, z0 + 0.05), (1.25 * s, 0.0, z0 + 0.45), (1.3 * s, 0.0, z0 + 0.45 + h)]
        ttube(b, pts, [0.32, 0.3, 0.3, 0.27], sides, CACTUS, cap=True)
    for x, y, z in ((0.0, 0.0, 4.95), (0.25, 0.2, 4.85), (1.3, 0.0, 4.1), (-1.3, 0.0, 4.25), (1.15, 0.55, 2.3)):
        H.octa(b, x, y, z, 0.24, 0.24, 0.16, FLOWER)
    if lod == 0:
        for x, y, sd in ((0.7, -0.7, 131), (-0.8, -0.4, 132)):
            blob(b, (x, y, 0.0), (0.35, 0.3, 0.25), 6, 4, STONE, sd, lump=0.2, zclip=0.0)
    return b


# =============================================================== rocks
def hol_rock_a(lod):
    """Wind-worn sandstone slab (low mesa) ~6.8 x 4.6 x 2.2 with undercut ledges and a broken-off chunk."""
    b = MB()
    stone(b, (0.0, 0.0, 0.0), (3.3, 2.3, 2.6), 22 if lod == 0 else 11, 22 if lod == 0 else 10, 141, bands=3.2, amp=0.16,
          chips=4, shear=(0.5, -0.2), top=1.9)
    stone(b, (3.0, -1.6, 0.0), (1.1, 0.9, 0.9), 8 if lod == 0 else 6, 8 if lod == 0 else 4, 142, bands=2.0, chips=2)
    return b


def hol_rock_b(lod):
    """Leaning hoodoo spire ~5.2 high: soft wind-worn silhouette, stacked uneven ledges, rubble at the foot."""
    b = MB()
    stone(b, (0.0, 0.0, 0.0), (1.7, 1.45, 5.2), 14 if lod == 0 else 8, 26 if lod == 0 else 12, 151, bands=5.5, amp=0.2,
          chips=3, shear=(0.55, 0.3))
    for x, y, r, sd in ((1.6, -0.9, (0.7, 0.6, 0.55), 152), (-1.4, -1.1, (0.5, 0.45, 0.4), 153), (0.4, 1.6, (0.6, 0.5, 0.45), 154)):
        stone(b, (x, y, 0.0), r, 7 if lod == 0 else 5, 6 if lod == 0 else 4, sd, bands=1.5, amp=0.08, chips=2)
    return b


def hol_rock_c(lod):
    """Cluster of three wind-rounded sandstone boulders, 6 x 4.5 x 3."""
    b = MB()
    for c, r, sd, sh in (((-0.9, 0.2, 0.0), (2.0, 1.7, 2.9), 161, (0.3, 0.1)), ((1.5, -0.4, 0.0), (1.5, 1.3, 2.0), 162, (-0.2, 0.2)),
                         ((0.5, 1.5, 0.0), (1.1, 0.9, 1.3), 163, (0.1, -0.1))):
        stone(b, c, r, 13 if lod == 0 else 8, 14 if lod == 0 else 6, sd, bands=3.0, amp=0.12, chips=3, shear=sh)
    return b


# =============================================================== props
def crate(b, cx, cy, z0, s, yaw, lod):
    sub = MB()
    h = s / 2.0
    sub.box(-h + 0.06, -h + 0.06, 0.0, h - 0.06, h - 0.06, s - 0.06, WOOD_G, "-x+x-y+y+z")
    t = 0.2
    for x0, y0 in ((-h, -h), (h - t, -h), (-h, h - t), (h - t, h - t)):
        sub.box(x0, y0, 0.0, x0 + t, y0 + t, s, WOOD_W, "-x+x-y+y+z")
    if lod == 0:
        for z in (0.0, s - t):
            sub.box(-h + t, -h - 0.01, z, h - t, -h + 0.1, z + t, WOOD_W, "-y+z-z")
            sub.box(-h + t, h - 0.1, z, h - t, h + 0.01, z + t, WOOD_W, "+y+z-z")
            sub.box(-h - 0.01, -h + t, z, -h + 0.1, h - t, z + t, WOOD_W, "-x+z-z")
            sub.box(h - 0.1, -h + t, z, h + 0.01, h - t, z + t, WOOD_W, "+x+z-z")
        for sgn in (-1, 1):
            y = sgn * (h + 0.04)
            sub.face([(-h + t, y, t), (-h + t + 0.25, y, t), (h - t, y, s - t - 0.0), (h - t - 0.25, y, s - t)], WOOD_W, None,
                     (0, sgn, 0))
    b.faces += placed(sub, cx, cy, z0, yaw).faces


def barrel(b, cx, cy, z0, lod, sc=1.0):
    n = 12 if lod == 0 else 8
    prof = [(0.0, 1.0), (0.55, 1.12), (1.4, 1.2), (2.25, 1.12), (2.8, 1.0)] if lod == 0 else [(0.0, 1.0), (1.4, 1.2), (2.8, 1.0)]
    for (za, ra), (zb, rb) in zip(prof[:-1], prof[1:]):
        H.cyl_z(b, cx, cy, z0 + za * sc, z0 + zb * sc, ra * sc, n, WOOD_W, r1=rb * sc, st=True)
    for zc in ((0.35, 2.45) if lod == 0 else (0.4, 2.4)):
        rr = (1.11 if lod == 0 else 1.08) * sc
        H.cyl_z(b, cx, cy, z0 + (zc - 0.1) * sc, z0 + (zc + 0.1) * sc, rr + 0.03 * sc, n, RUST, st=True)
    H.annulus_z(b, cx, cy, z0 + 2.8 * sc, 0.9 * sc, 1.0 * sc, n, WOOD_W)
    H.cyl_z(b, cx, cy, z0 + 2.7 * sc, z0 + 2.8 * sc, 0.9 * sc, n, WOOD_W, st=False, inward=True)
    b.face([(cx + 0.9 * sc * math.cos(2 * math.pi * i / n), cy + 0.9 * sc * math.sin(2 * math.pi * i / n), z0 + 2.7 * sc)
            for i in range(n)], WOOD_G, None, (0, 0, 1))


def hol_crate(lod):
    b = MB()
    crate(b, 0.0, 0.0, 0.0, 3.0, 0.0, lod)
    return b


def hol_barrel(lod):
    b = MB()
    barrel(b, 0.0, 0.0, 0.0, lod)
    return b


def hol_supply_pile(lod):
    """Clutter cluster: two stacked crates, a barrel, a burlap sack, a rope coil, a tarp bundle. ~7 x 5 x 5.5."""
    b = MB()
    crate(b, -1.4, 0.2, 0.0, 3.0, 8.0, lod)
    crate(b, -1.25, 0.1, 3.0, 2.4, -14.0, lod)
    barrel(b, 1.9, -0.4, 0.0, lod, sc=0.95)
    blob(b, (0.6, -1.9, 0.0), (0.8, 0.65, 1.0), 8 if lod == 0 else 6, 6 if lod == 0 else 4, TARP_S, 171, lump=0.15, zclip=0.0)
    m = 10 if lod == 0 else 6
    for k, rr in enumerate((0.55, 0.42)):
        coil = [(1.85 + rr * math.cos(2 * math.pi * i / m), -0.4 + rr * math.sin(2 * math.pi * i / m), 2.74 + 0.1 * k)
                for i in range(m)]
        H.tube(b, coil, 0.08, 3, ROPE)
    ttube(b, [(-3.6, 1.9, 0.45), (-0.4, 2.2, 0.45)], [0.45, 0.45], 7 if lod == 0 else 5, TARP_T, cap=True)
    ttube_cap_start(b, (-3.6, 1.9, 0.45), (-0.4, 2.2, 0.45), 0.45, 7 if lod == 0 else 5, TARP_T)
    return b


def hol_water_tower(lod):
    """Timber water tower: 4 splayed legs with girts/braces, plank deck, stave tank with iron hoops, rusty cone
    roof, ladder on the front (-Y), spout. h ~18.6, footprint 8 x 8."""
    b = MB()
    seg = 16 if lod == 0 else 8
    base, topw, zt = 3.6, 2.7, 10.0
    legs = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
    for sx, sy in legs:
        ttube(b, [(sx * base, sy * base, 0.0), (sx * topw, sy * topw, zt)], [0.3, 0.26], 4, WOOD_W)

    def legpt(sx, sy, z):
        f = z / zt
        w = base + (topw - base) * f
        return (sx * w, sy * w, z)
    order = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    levels = (3.2, 6.6, 9.6) if lod == 0 else (5.0, 9.6)
    for z in levels:
        for i in range(4):
            a, c = legpt(*order[i], z), legpt(*order[(i + 1) % 4], z)
            ttube(b, [a, c], [0.13, 0.13], 4, WOOD_G)
    if lod == 0:
        for i in range(4):
            for zlo, zhi in ((0.3, 3.2), (3.2, 6.6), (6.6, 9.6)):
                a = legpt(*order[i], zlo)
                c = legpt(*order[(i + 1) % 4], zhi)
                ttube(b, [a, c], [0.09, 0.09], 3, WOOD_G)
    b.box(-3.6, -3.6, zt, 3.6, 3.6, zt + 0.4, WOOD_G, "-x+x-y+y+z-z")
    tr = 3.1
    H.cyl_z(b, 0, 0, zt + 0.4, zt + 3.4, tr, seg, WOOD_W, r1=tr + 0.15, st=True)
    H.cyl_z(b, 0, 0, zt + 3.4, zt + 6.4, tr + 0.15, seg, WOOD_W, r1=tr, st=True)
    for z in ((zt + 0.9, zt + 3.4, zt + 5.9) if lod == 0 else (zt + 1.2, zt + 5.6)):
        rr = tr + 0.15 * (1 - abs(z - (zt + 3.4)) / 3.0) + 0.05
        H.cyl_z(b, 0, 0, z - 0.14, z + 0.14, rr, seg, RUST, st=True)
    H.cyl_z(b, 0, 0, zt + 6.4, zt + 6.7, tr + 0.5, seg, RUST, r1=tr + 0.5, st=False)
    H.annulus_z(b, 0, 0, zt + 6.4, tr - 0.2, tr + 0.5, seg, RUST, up=False)
    H.cyl_z(b, 0, 0, zt + 6.7, zt + 8.6, tr + 0.5, seg, RUST, r1=0.25, st=False)
    H.cyl_z(b, 0, 0, zt + 8.6, zt + 9.0, 0.25, 6, RUST, r1=0.05, st=False)
    for sx in (-0.55, 0.55):                                                     # ladder (front, -Y)
        ttube(b, [(sx, -4.0, 0.0), (sx, -3.65, zt + 0.4)], [0.08, 0.08], 4, WOOD_G)
    for k in range(1, (13 if lod == 0 else 6)):
        z = (zt + 0.2) * k / (13.0 if lod == 0 else 6.0)
        y = -4.0 + 0.35 * z / (zt + 0.4)
        ttube(b, [(-0.55, y, z), (0.55, y, z)], [0.05, 0.05], 3, WOOD_G)
    ttube(b, [(tr * 0.7, -tr * 0.7, zt + 1.0), (3.6, -3.6, zt + 0.9), (4.4, -4.4, zt + 0.2), (4.7, -4.7, zt - 0.6)],
          [0.2, 0.2, 0.18, 0.18], 6 if lod == 0 else 4, RUST, cap=True)
    if lod == 0:
        for x, y in ((-3.5, -3.5), (3.5, -3.5), (3.5, 3.5), (-3.5, 3.5)):
            b.box(x - 0.12, y - 0.12, zt + 0.4, x + 0.12, y + 0.12, zt + 1.6, WOOD_G, "-x+x-y+y+z")
        for (xa, ya), (xc, yc) in zip(((-3.5, -3.5), (3.5, -3.5), (3.5, 3.5), (-3.5, 3.5)),
                                      ((3.5, -3.5), (3.5, 3.5), (-3.5, 3.5), (-3.5, -3.5))):
            if ya == yc == -3.5:
                continue
            ttube(b, [(xa, ya, zt + 1.5), (xc, yc, zt + 1.5)], [0.07, 0.07], 3, WOOD_G)
    return b


HUB = (0.0, -1.7, 19.6)


def hol_windmill(lod):
    """Farm windpump: tapered timber lattice tower, top platform, gearbox head, 12-blade rotor with rims
    (group Rotor: spin about its local Z = Roblox axis through HUB), tail vane, pump rod and a plank trough."""
    b = MB()
    zt, base, topw = 18.0, 3.1, 0.85

    def legpt(sx, sy, z):
        w = base + (topw - base) * z / zt
        return (sx * w, sy * w, z)
    order = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for sx, sy in order:
        ttube(b, [legpt(sx, sy, 0.0), legpt(sx, sy, zt)], [0.22, 0.17], 4, WOOD_G)
    levels = [0.4, 4.6, 8.8, 12.6, 15.8, zt] if lod == 0 else [0.4, 8.8, zt]
    for z in levels[1:]:
        for i in range(4):
            ttube(b, [legpt(*order[i], z), legpt(*order[(i + 1) % 4], z)], [0.09, 0.09], 4 if lod == 0 else 3, WOOD_G)
    for li in range(len(levels) - 1):
        for i in range(4):
            a, c = (legpt(*order[i], levels[li]), legpt(*order[(i + 1) % 4], levels[li + 1])) if (li + i) % 2 == 0 else \
                (legpt(*order[(i + 1) % 4], levels[li]), legpt(*order[i], levels[li + 1]))
            ttube(b, [a, c], [0.07, 0.07], 3, WOOD_G)
    b.box(-1.4, -1.4, zt, 1.4, 1.4, zt + 0.25, WOOD_G, "-x+x-y+y+z-z")
    H.cyl_z(b, 0, 0, zt + 0.25, zt + 0.9, 0.35, 6, RUST, st=False)
    b.box(-0.5, -1.2, zt + 0.9, 0.5, 0.9, zt + 1.9, RUST, "-x+x-y+y+z-z")
    ttube(b, [(0.0, -1.2, HUB[2]), (0.0, HUB[1], HUB[2])], [0.22, 0.22], 6, RUST)
    ttube(b, [(0.0, 0.9, zt + 1.4), (0.0, 5.4, zt + 1.7)], [0.08, 0.06], 4, RUST)             # tail boom
    vane = [(0.0, 3.4, zt + 0.6), (0.0, 6.2, zt + 0.9), (0.0, 6.2, zt + 3.1), (0.0, 3.6, zt + 2.3)]
    b.face(vane, RUST, None, (1, 0, 0))
    b.face([(0.05, p[1], p[2]) for p in vane], RUST, None, (1, 0, 0))
    b.face([(-0.05, p[1], p[2]) for p in vane], RUST, None, (-1, 0, 0))
    ttube(b, [(0.0, 0.0, zt), (0.0, 0.0, 1.2)], [0.06, 0.06], 3, RUST)                         # pump rod
    H.cyl_z(b, 0.0, 0.0, 0.0, 1.2, 0.22, 6, RUST, top=RUST, st=False)
    tro = MB()
    tro.box(-2.2, -0.7, 0.0, 2.2, 0.7, 1.1, WOOD_G, "-x+x-y+y+z")
    if lod == 0:
        tro.box(-2.05, -0.55, 0.85, 2.05, 0.55, 0.86, WOOD_W, "+z")
    b.faces += placed(tro, 4.6, 1.2, 0.0, 90.0).faces
    # rotor (front, -Y)
    R0, R1 = 0.8, 4.0
    nbl = 12 if lod == 0 else 8
    hx, hy, hz = HUB
    rot = "Rotor/metal_rust"
    ttube(b, [(hx, hy + 0.3, hz), (hx, hy - 0.4, hz)], [0.36, 0.3], 8 if lod == 0 else 5, rot, cap=True)
    for k in range(nbl):
        a = 2 * math.pi * k / nbl
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for rr, w, tw in ((R0, 0.32, 0.45), (R1, 0.62, 0.25)):
            cxr, czr = hx + rr * ca, hz + rr * sa
            tx, tz = -sa, ca
            pts.append(((cxr - tx * w, hy - tw * 0.5, czr - tz * w), (cxr + tx * w, hy + tw * 0.5, czr + tz * w)))
        (a0, a1), (b0, b1) = pts
        q = [a0, a1, b1, b0]
        b.face(q, rot, None, (0, -1, 0))
        b.face([(p[0], p[1] + 0.06, p[2]) for p in q], rot, None, (0, 1, 0))
    m = 16 if lod == 0 else 8
    for rr in ((2.3, 3.95) if lod == 0 else (3.95,)):
        ring = [(hx + rr * math.cos(2 * math.pi * i / m), hy, hz + rr * math.sin(2 * math.pi * i / m)) for i in range(m)]
        H.tube(b, ring, 0.07, 3, rot)
    for k in range(6 if lod == 0 else 4):
        a = 2 * math.pi * (k + 0.5) / (6 if lod == 0 else 4)
        ttube(b, [(hx + 0.3 * math.cos(a), hy, hz + 0.3 * math.sin(a)), (hx + 3.95 * math.cos(a), hy, hz + 3.95 * math.sin(a))],
              [0.05, 0.05], 3, rot)
    return b


def hol_light_pole(lod):
    """Festival light pole: weathered pole (12 tall) with four light strings swagging down to ground stakes
    (radius 6), warm bulbs (group Bulbs = Neon in Studio)."""
    b = MB()
    ttube(b, [(0, 0, 0), (0, 0, 12.0)], [0.3, 0.22], 8 if lod == 0 else 5, WOOD_G, cap=True)
    H.cyl_z(b, 0, 0, 12.0, 12.5, 0.32, 8 if lod == 0 else 5, RUST, r1=0.05, st=False)
    b.box(-0.5, -0.5, 0.0, 0.5, 0.5, 0.4, WOOD_W, "-x+x-y+y+z")
    H.cyl_z(b, 0, 0, 11.2, 11.45, 0.36, 8 if lod == 0 else 5, RUST, st=False)
    nb = 8 if lod == 0 else 5
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        top = (0.38 * math.cos(a), 0.38 * math.sin(a), 11.3)
        end = (6.0 * math.cos(a), 6.0 * math.sin(a), 0.5)
        m = 9 if lod == 0 else 5

        def cat(t):
            return (top[0] + (end[0] - top[0]) * t, top[1] + (end[1] - top[1]) * t,
                    top[2] + (end[2] - top[2]) * t - 1.6 * math.sin(math.pi * t))
        ttube(b, [cat(i / (m - 1.0)) for i in range(m)], [0.04] * m, 3, RUST)
        stake(b, end[0], end[1], lod)
        for i in range(nb):
            t = 0.12 + 0.72 * i / (nb - 1.0)
            p = cat(t)
            H.octa(b, p[0], p[1], p[2] - 0.22, 0.14, 0.14, 0.24, BULB)
    return b


def hol_path_tile(lod):
    """Dusty path tile 8 x 8 (pivot centre, top ~0.12): packed sand with sunk flagstones. Tiles edge to edge."""
    b = MB()
    n = 2 if lod == 0 else 1
    for j in range(n):
        for i in range(n):
            x0, x1 = -4 + 8.0 * i / n, -4 + 8.0 * (i + 1) / n
            y0, y1 = -4 + 8.0 * j / n, -4 + 8.0 * (j + 1) / n
            zf = lambda x, y: 0.04 - 0.02 * (1 - abs(x) / 4.0) * (1 - abs(y) / 4.0)  # noqa: E731
            b.face([(x0, y0, zf(x0, y0)), (x1, y0, zf(x1, y0)), (x1, y1, zf(x1, y1)), (x0, y1, zf(x0, y1))], SAND, None, (0, 0, 1))
    rng = random.Random(181)
    spots = [(-2.1, -2.3, 1.15), (1.4, -1.9, 1.3), (-1.2, 0.6, 1.05), (2.2, 1.2, 1.1), (-0.3, 2.9, 0.9), (-2.9, 2.4, 0.7)]
    for x, y, r in (spots if lod == 0 else spots[:4]):
        prism(b, stone_poly(rng, x, y, r, 7 if lod == 0 else 5), 0.0, 0.12, STONE)
    return b


# =============================================================== Burrow Ring arena
ARENA_R, RING_R = 30.0, 34.5


def ring_arena_floor(lod):
    """Sand floor r 30 with a low sandstone curb (r 30..31.6, gaps at the four arches) and a paw-print inlay."""
    b = MB()
    n = 48 if lod == 0 else 24
    z = 0.06
    rr = (0.0, 9.0, 20.0, ARENA_R) if lod == 0 else (0.0, ARENA_R)
    for k in range(len(rr) - 1):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            r0, r1 = rr[k], rr[k + 1]
            if r0 < 1e-6:
                b.face([(0, 0, z), (r1 * math.cos(a0), r1 * math.sin(a0), z), (r1 * math.cos(a1), r1 * math.sin(a1), z)], SAND, None, (0, 0, 1))
            else:
                b.face([(r0 * math.cos(a0), r0 * math.sin(a0), z), (r1 * math.cos(a0), r1 * math.sin(a0), z),
                        (r1 * math.cos(a1), r1 * math.sin(a1), z), (r0 * math.cos(a1), r0 * math.sin(a1), z)], SAND, None, (0, 0, 1))
    nb = 36 if lod == 0 else 20
    r0, r1, hc = ARENA_R, ARENA_R + 1.6, 0.65
    gap = math.radians(7.5)
    for i in range(nb):
        a0, a1 = 2 * math.pi * i / nb + 0.012, 2 * math.pi * (i + 1) / nb - 0.012
        am = (a0 + a1) / 2
        if any(abs(math.atan2(math.sin(am - c), math.cos(am - c))) < gap for c in (0, math.pi / 2, math.pi, 1.5 * math.pi)):
            continue
        pts = [(r0 * math.cos(a0), r0 * math.sin(a0)), (r1 * math.cos(a0), r1 * math.sin(a0)),
               (r1 * math.cos(a1), r1 * math.sin(a1)), (r0 * math.cos(a1), r0 * math.sin(a1))]
        prism(b, pts, 0.0, hc, STONE)
    sides = 16 if lod == 0 else 10
    pad = [(3.3 * math.cos(2 * math.pi * i / sides), -1.4 + 2.6 * math.sin(2 * math.pi * i / sides)
            - (0.6 if math.sin(2 * math.pi * i / sides) > 0.5 else 0.0) * 0.0) for i in range(sides)]
    prism(b, pad, 0.0, 0.14, STONE)
    for tx, ty, tr in ((-2.75, 2.2, 1.05), (-1.0, 3.6, 1.1), (1.0, 3.6, 1.1), (2.75, 2.2, 1.05)):
        prism(b, [(tx + tr * 0.85 * math.cos(2 * math.pi * i / 10), ty + tr * math.sin(2 * math.pi * i / 10)) for i in range(10)],
              0.0, 0.14, STONE)
    return b


def carved_tablet(b, x0, x1, y, z0, z1, depth, lod):
    """Dressed sandstone face with an incised paw petroglyph on the front (faces -Y), buried back by depth."""
    b.rect_y(y, x0, x1, z0, z1, -1, CARVED, "fit")
    b.box(x0, y, z0, x1, y + depth, z1, STONE, "-x+x+z-z")


def ring_arena_boulder_a(lod):
    """Tall carved standing stone (~5.6 x 4 x 8.6), leaning, wind-cut ledges; carved tablet on the local -Y face."""
    b = MB()
    stone(b, (0.0, 0.0, 0.0), (2.8, 2.0, 8.4), 16 if lod == 0 else 8, 24 if lod == 0 else 10, 191, bands=6.0, amp=0.13,
          chips=3, shear=(0.45, 0.25), lump=0.14)
    carved_tablet(b, -1.4, 1.4, -2.15, 1.8, 5.6, 1.1, lod)
    stone(b, (1.9, -1.3, 0.0), (1.0, 0.8, 0.8), 7 if lod == 0 else 5, 6 if lod == 0 else 4, 192, bands=1.5, chips=2)
    return b


def ring_arena_boulder_b(lod):
    """Leaning twin boulders (~6.6 x 4.2 x 7) with a carved tablet on the taller one (local -Y)."""
    b = MB()
    stone(b, (-1.2, 0.0, 0.0), (2.3, 2.0, 7.0), 14 if lod == 0 else 8, 20 if lod == 0 else 8, 201, bands=5.0, amp=0.14,
          chips=3, shear=(-0.5, 0.2), lump=0.15)
    stone(b, (1.7, 0.3, 0.0), (1.9, 1.8, 4.6), 14 if lod == 0 else 8, 14 if lod == 0 else 6, 202, bands=3.5, amp=0.15,
          chips=3, shear=(0.4, 0.0), lump=0.18)
    carved_tablet(b, -2.4, 0.0, -2.1, 1.6, 4.8, 1.1, lod)
    return b


def ring_arena_arch(lod):
    """Stone arch for the four arena entrances: two wind-worn pillars + a lintel with a carved tablet.
    Clear opening ~6.4 wide x 6 high along local Y (the passage)."""
    b = MB()
    for s_, sd in ((-1, 211), (1, 212)):
        stone(b, (s_ * 5.0, 0.0, 0.0), (1.6, 1.6, 7.2), 14 if lod == 0 else 8, 20 if lod == 0 else 8, sd, bands=5.0,
              amp=0.14, chips=3, shear=(-s_ * 0.25, 0.15), lump=0.12)
    stone(b, (0.0, 0.0, 7.6), (6.9, 1.6, 1.25), 16 if lod == 0 else 10, 8 if lod == 0 else 6, 213, bands=2.0, amp=0.1,
          chips=4, zclip=None, lump=0.12)
    carved_tablet(b, -1.6, 1.6, -1.75, 6.9, 8.3, 0.8, lod)
    return b


# =============================================================== registry
ASSETS = [  # name, builder, LOD0 budget, kind
    ("den_plot_base", den_plot_base, 1500, "plot"),
    ("den_border_segment", den_border_segment, 200, "plot"),
    ("den_border_pillar", den_border_pillar, 80, "plot"),
    ("den_gate", den_gate, 900, "plot"),
    ("den_shell_a", den_shell_a, 3000, "shell"),
    ("den_shell_b", den_shell_b, 3000, "shell"),
    ("den_shell_c", den_shell_c, 3000, "shell"),
    ("hol_rock_a", hol_rock_a, 600, "dressing"),
    ("hol_rock_b", hol_rock_b, 600, "dressing"),
    ("hol_rock_c", hol_rock_c, 600, "dressing"),
    ("hol_shrub_a", hol_shrub_a, 600, "dressing"),
    ("hol_shrub_b", hol_shrub_b, 600, "dressing"),
    ("hol_tumbleweed", hol_tumbleweed, 600, "dressing"),
    ("hol_water_tower", hol_water_tower, 3000, "dressing"),
    ("hol_windmill", hol_windmill, 3500, "dressing"),
    ("hol_crate", hol_crate, 300, "dressing"),
    ("hol_barrel", hol_barrel, 400, "dressing"),
    ("hol_supply_pile", hol_supply_pile, 1500, "dressing"),
    ("hol_light_pole", hol_light_pole, 800, "dressing"),
    ("hol_succulent_agave", hol_succulent_agave, 700, "dressing"),
    ("hol_succulent_column", hol_succulent_column, 800, "dressing"),
    ("hol_path_tile", hol_path_tile, 300, "dressing"),
    ("ring_arena_floor", ring_arena_floor, 1500, "arena"),
    ("ring_arena_boulder_a", ring_arena_boulder_a, 500, "arena"),
    ("ring_arena_boulder_b", ring_arena_boulder_b, 550, "arena"),
    ("ring_arena_arch", ring_arena_arch, 900, "arena"),
]
BUILDERS = {n: f for n, f, _, _ in ASSETS}
BUDGET = {n: bud for n, _, bud, _ in ASSETS}
PLOT_BUDGET, ARENA_BUDGET = 8000, 10000
SHELLS = ["den_shell_a", "den_shell_b", "den_shell_c"]


# =============================================================== layouts
def plot_layout():
    """[(mesh, x, y, yaw)] in the plot frame (Blender). Border runs clockwise seen from above, 5 x 7.8 per side;
    the gate takes the middle front slot."""
    out = [("den_plot_base", 0.0, 0.0, 0.0)]
    sides = [((-EDGE, EDGE), (1, 0), 0.0), ((EDGE, EDGE), (0, -1), -90.0), ((EDGE, -EDGE), (-1, 0), 180.0),
             ((-EDGE, -EDGE), (0, 1), 90.0)]
    for si, ((sx, sy), (dx, dy), yaw) in enumerate(sides):
        for i in range(5):
            x, y = sx + dx * SEG * i, sy + dy * SEG * i
            if si == 0 and i == 2:
                out.append(("den_gate", x + SEG / 2, y, 0.0))
            else:
                out.append(("den_border_segment", x, y, yaw))
    return out


def arena_layout():
    out = [("ring_arena_floor", 0.0, 0.0, 0.0)]
    for q in range(4):
        a = q * math.pi / 2
        out.append(("ring_arena_arch", RING_R * math.cos(a), RING_R * math.sin(a), math.degrees(a) + 90.0))
        for k, off in enumerate((22.5, 45.0, 67.5)):
            ab = a + math.radians(off)
            mesh = "ring_arena_boulder_a" if k != 1 else "ring_arena_boulder_b"
            out.append((mesh, RING_R * math.cos(ab), RING_R * math.sin(ab), math.degrees(ab) - 90.0))
    return out


def to_rb(x, y, z=0.0):
    return [round(x, 3), round(z, 3), round(-y, 3)]


# =============================================================== collision (Blender boxes in each asset frame)
def collision_boxes(name, mb):
    bb = H.bounds(mb)
    (x0, x1), (y0, y1), (z0, z1) = bb["x"], bb["y"], bb["z"]
    if name == "den_plot_base":
        return []
    if name == "den_border_segment":
        return [("Run", -0.5, -0.5, 0.0, SEG - 0.5, 0.5, 3.15)]
    if name == "den_border_pillar":
        return [("Pillar", -0.6, -0.6, 0.0, 0.6, 0.6, 3.15)]
    if name == "den_gate":
        return [("PillarL", -SEG / 2 - 0.6, -0.6, 0.0, -SEG / 2 + 0.6, 0.6, 3.15), ("PostL", -3.4, -0.3, 0.0, -3.0, 0.3, 10.0),
                ("PostR", 3.0, -0.3, 0.0, 3.4, 0.3, 10.0), ("Beam", -4.7, -0.35, 9.2, 4.7, 0.35, 11.4)]
    if name == "den_shell_a":
        return [("Facade", -8.2, -13.4, 0.0, 8.2, -12.0, 10.6), ("Hill", -14.5, -20.2, 0.0, 14.5, -13.4, 9.0),
                ("HillTop", -9.0, -19.6, 9.0, 9.0, -14.0, 11.8), ("Step", -2.95, -12.6, 0.0, 2.95, -11.0, 0.5)]
    if name == "den_shell_b":
        return [("Wall", -9.0, -14.8, 0.0, 9.0, -12.0, 6.4), ("Hill", -14.0, -19.8, 0.0, 14.0, -14.8, 8.0),
                ("Roof", -12.0, -19.9, 6.4, 12.0, -12.0, 11.9), ("Step", -2.95, -12.6, 0.0, 2.95, -11.0, 0.5)]
    if name == "den_shell_c":
        return [("BigDome", -5.8, -20.8, 0.0, 5.8, -12.2, 9.2), ("Vestibule", -4.0, -14.8, 0.0, 4.0, -12.0, 7.0),
                ("SmallDome", 6.2, -20.4, 0.0, 14.2, -13.4, 6.4), ("Hill", -15.2, -20.2, 0.0, 15.2, -15.8, 6.0),
                ("Pole", 15.9, -13.0, 0.0, 16.5, -12.4, 9.2), ("Step", -2.95, -12.6, 0.0, 2.95, -11.0, 0.5)]
    if name == "ring_arena_floor":
        return []
    if name == "ring_arena_arch":
        return [("PillarL", -6.6, -1.6, 0.0, -3.4, 1.6, 7.6), ("PillarR", 3.4, -1.6, 0.0, 6.6, 1.6, 7.6),
                ("Lintel", -6.6, -1.6, 6.4, 6.6, 1.6, 8.9)]
    if name == "hol_windmill":
        return [("Tower", -3.1, -3.1, 0.0, 3.1, 3.1, 18.0)]
    if name == "hol_water_tower":
        return [("Legs", -3.6, -3.6, 0.0, 3.6, 3.6, 10.4), ("Tank", -3.3, -3.3, 10.4, 3.3, 3.3, 18.7)]
    if name in ("hol_path_tile", "hol_tumbleweed", "hol_shrub_b", "hol_light_pole"):
        if name == "hol_light_pole":
            return [("Pole", -0.35, -0.35, 0.0, 0.35, 0.35, 12.0)]
        if name == "hol_shrub_b":
            return [("Clump", -0.9, -0.9, 0.0, 0.9, 0.9, 1.0)]
        return []
    sh = 0.85 if name.startswith(("hol_rock", "ring_arena_boulder", "hol_shrub")) else 1.0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2 * sh, (y1 - y0) / 2 * sh
    return [("Body", cx - hx, cy - hy, 0.0, cx + hx, cy + hy, z1 * (0.95 if sh < 1 else 1.0))]


def rb_boxes(boxes):
    return [dict(name=n, size=[round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3)],
                 offset=[round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round(-(y0 + y1) / 2, 3)])
            for n, x0, y0, z0, x1, y1, z1 in boxes]


# =============================================================== checks
def checks(mbs):
    errs = []
    for n, mb in mbs.items():
        t = mb.tris()
        if t > BUDGET[n]:
            errs.append("%s LOD0 %d > budget %d" % (n, t, BUDGET[n]))
        if len(collision_boxes(n, mb)) > 8:
            errs.append("%s collision > 8 boxes" % n)
    bb = H.bounds(mbs["den_plot_base"])
    if bb["x"] != [-20.0, 20.0] or bb["y"] != [-20.0, 20.0]:
        errs.append("den_plot_base footprint %s not 40 x 40" % bb)
    # shells: behind the burrow line except trim / canopy over the DoorPath
    for n in SHELLS:
        bad = 0
        for pts, fam, _ in mbs[n].faces:
            for x, y, z in pts:
                if abs(x) > 20.6 or y < -21.3 or y > 20 or z > BV[4]:
                    bad += 1
                    continue
                if y > -12.0 + TRIM_TOL and z > 0.2 and abs(x) < BV[1]:
                    if not (abs(x) <= DOOR_HALF and (z >= DOOR_H or z <= 0.6)):
                        bad += 1
        if bad:
            errs.append("%s: %d vertices break the burrow line / BuildVolume / plot bounds" % (n, bad))
    # gate opening (DoorPath into the plot) clear of everything but the GateLeaf door panel
    gate = MB()
    gate.faces = [f for f in mbs["den_gate"].faces if not f[1].startswith("GateLeaf")]
    errs += H.clear_volume("gate opening 6 x 8", (-DOOR_HALF, -1.0, 0.05, DOOR_HALF, 1.0, DOOR_H),
                           [b for b in collision_boxes("den_gate", mbs["den_gate"]) if b[0] not in ("Beam",)], gate.faces)
    # border closes: 19 segments + gate = perimeter 4 x 39
    lay = plot_layout()
    if sum(1 for m in lay if m[0] == "den_border_segment") != 19 or sum(1 for m in lay if m[0] == "den_gate") != 1:
        errs.append("plot layout should be 19 segments + 1 gate")
    if abs(SEG * 5 - 2 * EDGE) > 1e-6:
        errs.append("5 segments do not span a side")
    # border / gate stay out of the BuildVolume
    for m, x, y, yaw in lay[1:]:
        lo, hi = [1e9] * 3, [-1e9] * 3
        for pts, _, _ in placed(mbs[m], x, y, 0.0, yaw).faces:
            for p in pts:
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
        if lo[0] < BV[1] and hi[0] > BV[0] and lo[1] < BV[3] and hi[1] > BV[2]:
            errs.append("%s at (%g, %g) enters the BuildVolume" % (m, x, y))
    return errs


def plot_tris(rows, shell):
    t = {k: v for k, v in rows.items()}
    lay = plot_layout()
    return sum(t[m] for m, _, _, _ in lay) + t[shell]


def arena_tris(rows):
    return sum(rows[m] for m, _, _, _ in arena_layout())


# =============================================================== textures (numpy, Blender side)
def tex_sand(n):
    np = K._np()
    X, Y = K._grid(n)
    macro = K.pnoise(n, 1101, beta=1.9, kmin=1)
    mid = K.pnoise(n, 1102, beta=1.2, kmin=4)
    fine = K.pnoise(n, 1103, beta=0.4, kmin=90)
    warp = K.pnoise(n, 1104, beta=1.6, kmin=1)
    rip = 0.5 + 0.5 * np.sin(2 * np.pi * (X * 9 + Y * 2) + 1.3 * warp)
    ripm = K._ss(-0.6, 1.2, mid)
    peb = K._ss(1.8, 2.7, K.pnoise(n, 1105, beta=0.2, kmin=70))
    peb2 = K._ss(2.0, 2.9, K.pnoise(n, 1106, beta=0.3, kmin=45))
    crack = K._ss(0.12, 0.0, np.abs(K.pnoise(n, 1107, beta=1.1, kmin=6))) * K._ss(0.2, 1.4, macro)
    h = 0.45 * rip ** 1.6 * ripm + 0.25 * fine + 0.9 * peb + 0.7 * peb2 - 0.6 * crack + 0.2 * mid
    base = K._hex("#CBA676") * (1.0 + 0.06 * macro + 0.035 * mid + 0.05 * fine)[..., None]
    col = K._mix(base, K._hex("#B4895B"), np.clip(0.45 * K._ss(0.2, 2.0, -macro) + 0.18 * (1 - rip) * ripm, 0, 1))
    col = K._mix(col, K._hex("#E8D3A8"), 0.25 * rip * ripm)
    col = K._mix(col, K._hex("#8C7055"), peb * 0.85)
    col = K._mix(col, K._hex("#EEDFC0"), peb2 * 0.7)
    col = K._mix(col, K._hex("#9C7A56"), crack * 0.5)
    rough = np.clip(0.93 - 0.08 * peb2 + 0.03 * fine, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.2), rough


def tex_sandstone(n):
    """Tilted, uneven strata that fade in and out (low-frequency contrast), patchy erosion grooves,
    vertical cracks, pits, cross-bedding and desert-varnish streaks. Seamless (8-stud tile)."""
    np = K._np()
    X, Y = K._grid(n)
    warp = K.pnoise(n, 1201, beta=1.8, kmin=1)
    macro = K.pnoise(n, 1208, beta=2.0, kmin=1)
    mid = K.pnoise(n, 1202, beta=1.2, kmin=4)
    fine = K.pnoise(n, 1203, beta=0.5, kmin=60)
    nb = 9
    u = Y * nb + X * 1.0 + 0.45 * warp + 0.42 * np.sin(2 * np.pi * 3 * Y + 1.1) + 0.25 * np.sin(2 * np.pi * 5 * Y + 2.3)
    bid = np.floor(u).astype(np.int32) % nb
    fr = u - np.floor(u)
    pal = np.array([K.palette.hex_to_srgb(h) for h in ("#C78A5C", "#D6A06E", "#BE8058", "#DDAD7C", "#C9895B",
                                                        "#B97A52", "#D29A69", "#C48659", "#E0B484")], dtype=np.float32)
    avg = pal.mean(0)
    contrast = 0.4 + 0.75 * K._ss(-1.1, 1.1, macro)
    col = avg + (pal[bid] - avg) * contrast[..., None]
    col = col * (1.0 + 0.06 * mid + 0.05 * fine)[..., None]
    erode = K._ss(-0.2, 1.1, K.pnoise(n, 1209, beta=1.4, kmin=2))
    groove = K._ss(0.09, 0.0, 1 - fr) * erode * K._ss(0.5, 1.0, contrast)
    lam = np.sin(2 * np.pi * (Y * nb * 4 + X * 3) + 2.0 * K.pnoise(n, 1204, beta=1.5, kmin=2)) * contrast
    crack = K._ss(0.05, 0.0, np.abs(K.pnoise(n, 1210, beta=1.2, kmin=3, ax=1.0, ay=4.0))) * \
        K._ss(0.6, 1.6, K.pnoise(n, 1211, beta=1.6, kmin=2))
    pits = K._ss(1.8, 2.7, K.pnoise(n, 1205, beta=0.2, kmin=70))
    streak = K._ss(0.8, 2.4, K.pnoise(n, 1206, beta=1.0, kmin=3, ax=1.0, ay=12.0))
    col = K._mix(col, col * 0.66, groove)
    col = col * (1.0 + 0.03 * lam)[..., None]
    col = K._mix(col, K._hex("#5E3A28"), crack * 0.7)
    col = K._mix(col, K._hex("#6E4430"), pits * 0.55)
    col = K._mix(col, K._hex("#8A5838"), streak * 0.28)
    col = K._mix(col, K._hex("#E6C79F"), K._ss(1.3, 2.6, K.pnoise(n, 1207, beta=1.2, kmin=3)) * 0.18)
    h = -1.0 * groove + 0.25 * fine + 0.12 * lam + 0.35 * mid - 0.6 * pits - 0.9 * crack
    rough = np.clip(0.88 + 0.04 * mid - 0.05 * groove + 0.04 * crack, 0, 1)
    return np.clip(col, 0, 1), K.normal_map(h, 0.32), rough


def tex_scrub(n):
    """512 RGBA leaf-cluster atlas (alpha cards) + opaque twig bark. Returns col, alpha, height-normal, rough."""
    np = K._np()
    s = n // K.ATLAS_GRID
    col = np.zeros((n, n, 3), np.float32)
    alpha = np.zeros((n, n), np.float32)
    hgt = np.zeros((n, n), np.float32)
    rough = np.full((n, n), 0.85, np.float32)
    X, Y = K._grid(s)
    pals = {"sage_a": ("#8F9B7C", "#A6B092", "#76846A", "#B9BFA4"), "sage_b": ("#879479", "#9DA98A", "#6F7D62", "#AEB79A"),
            "olive_a": ("#6E7B3F", "#84914A", "#5C6935", "#97A15A"), "olive_b": ("#737F45", "#8A9550", "#62703A", "#A0A866")}
    for i, name in enumerate(SCRUB_REGIONS):
        cx, ry = i % K.ATLAS_GRID, K.ATLAS_GRID - 1 - i // K.ATLAS_GRID
        sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 1) * s))
        rng = random.Random(1700 + i)
        if name in pals:
            c = np.zeros((s, s, 3), np.float32)
            a = np.zeros((s, s), np.float32)
            hh = np.zeros((s, s), np.float32)
            for k in range(6):                                         # little twigs behind the leaves
                x0 = 0.5 + rng.uniform(-0.08, 0.08)
                x1 = rng.uniform(0.15, 0.85)
                y1 = rng.uniform(0.5, 0.92)
                t = np.clip(((X - x0) * (x1 - x0) + (Y - 0.02) * (y1 - 0.02)) / ((x1 - x0) ** 2 + (y1 - 0.02) ** 2), 0, 1)
                dd = np.sqrt((X - (x0 + t * (x1 - x0))) ** 2 + (Y - (0.02 + t * (y1 - 0.02))) ** 2)
                m = K._ss(0.012, 0.005, dd)
                c = np.where(m[..., None] > a[..., None], K._hex("#5A4A38"), c)
                a = np.maximum(a, m)
            for k in range(70):
                ang = rng.uniform(0, 2 * math.pi)
                rr = 0.42 * math.sqrt(rng.random())
                lx, ly = 0.5 + rr * math.cos(ang), 0.55 + rr * 0.95 * math.sin(ang)
                th = rng.uniform(0, math.pi)
                L, W = rng.uniform(0.045, 0.085), rng.uniform(0.016, 0.03)
                dx, dy = X - lx, Y - ly
                u_, v_ = dx * math.cos(th) + dy * math.sin(th), -dx * math.sin(th) + dy * math.cos(th)
                e = (u_ / L) ** 2 + (v_ / W) ** 2
                m = K._ss(1.0, 0.75, e)
                tone = K._hex(pals[name][rng.randrange(4)]) * rng.uniform(0.9, 1.08)
                shade = (0.82 + 0.18 * np.clip(1 - e, 0, 1))[..., None]
                c = np.where(m[..., None] > 0.5, tone * shade, c)
                a = np.maximum(a, m)
                hh = np.maximum(hh, m * np.clip(1 - e, 0, 1))
            dust = K._ss(1.4, 2.4, K.pnoise(s, 1750 + i, beta=0.5, kmin=20))
            c = K._mix(c, K._hex("#C9B994"), dust * 0.25 * a)
            col[sl], alpha[sl], hgt[sl] = c, a, hh
            rough[sl] = 0.72 + 0.1 * dust
        elif name in ("grass_dry", "flower_a", "flower_b", "willow"):
            c = np.zeros((s, s, 3), np.float32)
            a = np.zeros((s, s), np.float32)
            hh = np.zeros((s, s), np.float32)
            if name == "willow":                                     # narrow willow leaves + pink trumpet blossoms
                leaves, Lr, Wr = 80, (0.07, 0.12), (0.012, 0.02)
                tones = ("#7C8A4C", "#93A05A", "#66753F", "#A0A86A")
            else:                                                    # grass blades
                leaves, Lr, Wr = 0, (0, 0), (0, 0)
                tones = ("#C7AE78", "#B39A64", "#D8C394", "#9E9A6A") if name == "grass_dry" else                     ("#9BA06A", "#B5A774", "#8A9160", "#C2B385")
                for k in range(46 if name == "grass_dry" else 26):
                    x0 = 0.5 + rng.uniform(-0.3, 0.3)
                    x1 = x0 + rng.uniform(-0.28, 0.28)
                    y1 = rng.uniform(0.45, 0.97)
                    t = np.clip(Y / y1, 0, 1)
                    xc = x0 + (x1 - x0) * t ** 1.6
                    wdt = 0.012 * (1 - t) + 0.002
                    m = K._ss(wdt, wdt * 0.4, np.abs(X - xc)) * (Y <= y1)
                    tone = K._hex(tones[rng.randrange(4)]) * rng.uniform(0.85, 1.1)
                    c = np.where(m[..., None] > 0.5, tone * (0.8 + 0.2 * t[..., None]), c)
                    a = np.maximum(a, m)
                    hh = np.maximum(hh, m * 0.5)
            for k in range(leaves):
                ang = rng.uniform(0, 2 * math.pi)
                rr = 0.42 * math.sqrt(rng.random())
                lx, ly = 0.5 + rr * math.cos(ang), 0.55 + rr * 0.95 * math.sin(ang)
                th = rng.uniform(0, math.pi)
                L, W = rng.uniform(*Lr), rng.uniform(*Wr)
                dx, dy = X - lx, Y - ly
                u_, v_ = dx * math.cos(th) + dy * math.sin(th), -dx * math.sin(th) + dy * math.cos(th)
                e = (u_ / L) ** 2 + (v_ / W) ** 2
                m = K._ss(1.0, 0.75, e)
                c = np.where(m[..., None] > 0.5, K._hex(tones[rng.randrange(4)]) * (0.82 + 0.18 * np.clip(1 - e, 0, 1))[..., None], c)
                a = np.maximum(a, m)
                hh = np.maximum(hh, m * np.clip(1 - e, 0, 1))
            if name != "grass_dry":
                fl = {"flower_a": ("#F2C230", "#EE8A2A", "#F6E27A"), "flower_b": ("#A35FC0", "#E27AA8", "#7E6AD0"),
                      "willow": ("#E9A3C4", "#F3C6DC", "#D987B4")}[name]
                for k in range(18 if name != "willow" else 12):
                    fx, fy = rng.uniform(0.18, 0.82), rng.uniform(0.45, 0.92)
                    rr_ = rng.uniform(0.035, 0.06)
                    dx, dy = X - fx, Y - fy
                    th = np.arctan2(dy, dx)
                    d = np.sqrt(dx * dx + dy * dy) / (rr_ * (0.75 + 0.25 * np.cos(th * 5)))
                    m = K._ss(1.0, 0.8, d)
                    tone = K._hex(fl[rng.randrange(3)])
                    cc = np.where((d < 0.3)[..., None], K._hex("#7A4A20" if name == "flower_a" else "#F4E07A"), tone)
                    c = np.where(m[..., None] > 0.5, cc, c)
                    a = np.maximum(a, m)
                    hh = np.maximum(hh, m)
            col[sl], alpha[sl], hgt[sl] = c, a, hh
            rough[sl] = 0.78
        elif name == "twig":
            g = K.pnoise(s, 1760, beta=0.9, kmin=3, ax=10.0, ay=1.0)
            col[sl] = K._mix(np.broadcast_to(K._hex("#6A5642"), (s, s, 3)).copy(), K._hex("#9C8A70"), K._ss(-0.5, 1.5, g))
            alpha[sl], hgt[sl] = 1.0, 0.4 * g
            rough[sl] = 0.9
        else:
            col[sl], alpha[sl] = K._hex("#6A5642"), 1.0
    return col, alpha, K.normal_map(hgt, 0.25), rough


def tex_adobe(n):
    np = K._np()
    shade, dirt, _, _ = K.tex_stucco(n)                   # same seeds as the shared stucco Normal/Roughness
    base = K._hex("#C99467") * shade[..., None]
    straw = np.maximum(K._ss(2.1, 2.9, K.pnoise(n, 1301, beta=0.3, kmin=30, ax=7.0, ay=1.0)),
                       K._ss(2.1, 2.9, K.pnoise(n, 1302, beta=0.3, kmin=30, ax=1.0, ay=7.0)))
    mott = K._ss(0.6, 2.2, K.pnoise(n, 1303, beta=1.5, kmin=2))
    col = K._mix(base, K._hex("#A8724C"), mott * 0.35)
    col = K._mix(col, K._hex("#E6C891"), straw * 0.55)
    col = K._mix(col, col * 0.62, dirt * 1.3)
    col = K._mix(col, K._hex("#DDB98E"), K._ss(1.5, 2.6, K.pnoise(n, 1304, beta=1.1, kmin=4)) * 0.3)
    return np.clip(col, 0, 1)


def _desert_region(name, s, seed):
    np = K._np()
    X, Y = K._grid(s)
    one = np.ones_like(X)
    fine = K.pnoise(s, seed, beta=0.6, kmin=24)
    mid = K.pnoise(s, seed + 1, beta=1.4, kmin=2)
    hx = K._hex
    metal = 0.0 * one
    tgt = 0.16
    if name.startswith("tarp_"):
        weave = np.sin(X * 2 * np.pi * 64) * np.sin(Y * 2 * np.pi * 64)
        seam = K._ss(0.012, 0.0, np.abs(Y - 0.5)) + K._ss(0.012, 0.0, np.abs(X - 0.5))
        stitch = (K._ss(0.006, 0.0, np.abs(Y - 0.47)) * (np.sin(X * 2 * np.pi * 36) > 0.2) +
                  K._ss(0.006, 0.0, np.abs(X - 0.47)) * (np.sin(Y * 2 * np.pi * 36) > 0.2))
        if name == "tarp_stripe":
            st = K._ss(-0.15, 0.15, np.sin(X * 2 * np.pi * 4))
            col = K._mix(hx("#E9D9BC") * one[..., None], hx("#C25F3E") * one[..., None], st)
            seam = 0.0 * one
            stitch = 0.0 * one
        else:
            col = hx({"tarp_sand": "#C8AC80", "tarp_rust": "#B5593A", "tarp_teal": "#3C8785"}[name]) * one[..., None]
        fade = K._ss(-0.4, 1.8, mid)
        stains = K._ss(1.1, 2.3, K.pnoise(s, seed + 2, beta=1.2, kmin=3))
        col = col * (1.0 + 0.04 * fine + 0.035 * weave)[..., None]
        col = K._mix(col, np.clip(col * 1.18 + 0.05, 0, 1), fade * 0.3)
        col = K._mix(col, col * 0.72, stains * 0.3 + seam * 0.35)
        col = K._mix(col, hx("#EFE3C8") * one[..., None], stitch * 0.7)
        col = K._mix(col, hx("#B89A70") * one[..., None], ((1 - Y) ** 4) * 0.35)
        h = 0.35 * weave + 0.9 * seam + 0.5 * stitch - 0.15 * stains + 0.2 * mid
        rough, tgt = 0.84 + 0.05 * stains, 0.22
    elif name in ("wood_weathered", "wood_warm"):
        grain = K.pnoise(s, seed + 2, beta=0.9, kmin=3, ax=14.0, ay=1.0)
        fgrain = K.pnoise(s, seed + 3, beta=0.5, kmin=20, ax=10.0, ay=1.0)
        if name == "wood_weathered":
            np_ = 4
            fy = Y * np_ - np.floor(Y * np_)
            pid = np.floor(Y * np_)
            tone = 1.0 + 0.08 * np.sin(pid * 12.9898)
            gap = K._ss(0.05, 0.0, np.minimum(fy, 1 - fy))
            col = hx("#A39580") * (tone * (1.0 + 0.09 * grain + 0.05 * fgrain))[..., None]
            col = K._mix(col, hx("#6D6150") * one[..., None], K._ss(1.2, 2.4, grain) * 0.6)
            col = K._mix(col, hx("#3B332A") * one[..., None], gap * 0.9)
            nail = sum(K._ss(0.025, 0.012, np.sqrt((X - nx) ** 2 + ((fy - 0.5) / np_) ** 2)) for nx in (0.06, 0.94))
            col = K._mix(col, hx("#4A3A30") * one[..., None], np.clip(nail, 0, 1) * 0.9)
            h = 0.35 * grain + 0.2 * fgrain - 1.0 * gap
            rough = 0.86 - 0.04 * fgrain
        else:
            knot_d = np.sqrt(((X - 0.3) * 1.0) ** 2 + ((Y - 0.62) * 3.0) ** 2)
            knot = K._ss(0.12, 0.03, knot_d)
            col = hx("#8C5D38") * (1.0 + 0.12 * grain + 0.06 * fgrain)[..., None]
            col = K._mix(col, hx("#5A3A22") * one[..., None], K._ss(1.0, 2.4, grain) * 0.5 + knot * 0.7)
            h = 0.35 * grain + 0.2 * fgrain - 0.4 * knot
            rough = 0.72 - 0.05 * fgrain
        tgt = 0.2
    elif name == "rope":
        tw = np.sin(2 * np.pi * (X * 6 + Y * 14))
        col = hx("#C4A574") * (1.0 + 0.12 * tw + 0.05 * fine)[..., None] * one[..., None]
        col = K._mix(col, hx("#7D6544") * one[..., None], K._ss(0.6, 1.0, -tw) * 0.5)
        h, rough, tgt = 0.8 * tw + 0.2 * fine, 0.9 * one, 0.3
    elif name == "metal_rust":
        corr = np.sin(X * 2 * np.pi * 10)
        rust = np.clip(K._ss(0.3, 1.6, K.pnoise(s, seed + 3, beta=1.3, kmin=3) + 0.45 * fine), 0, 1)
        col = K._mix(hx("#8C939B") * (1.0 + 0.05 * fine)[..., None] * one[..., None],
                     K._mix(hx("#7E4126") * one[..., None], hx("#B8693A") * one[..., None], K._ss(-1, 1, mid)), rust)
        col = col * (1.0 + 0.06 * corr)[..., None]
        metal = (1.0 - rust) * 0.85
        rough = 0.38 + 0.5 * rust + 0.04 * fine
        h, tgt = 0.7 * corr - 0.3 * rust * fine, 0.22
    elif name in ("dry_brush", "tumbleweed"):
        lines = 0.0 * one
        for k, (ax, ay) in enumerate(((8.0, 1.0), (1.0, 8.0), (3.0, 3.0))):
            nz = K.pnoise(s, seed + 10 + k, beta=1.0, kmin=6, ax=ax, ay=ay)
            lines = np.maximum(lines, K._ss(0.14, 0.0, np.abs(nz)))
        if name == "dry_brush":
            col = K._mix(hx("#5A4C38") * one[..., None], hx("#A8936E") * one[..., None], lines)
            leafm = K._ss(1.2, 2.0, K.pnoise(s, seed + 4, beta=0.4, kmin=40))
            col = K._mix(col, hx("#8E9872") * one[..., None], leafm * 0.75)
            h = lines + 0.6 * leafm
        else:
            fib = np.sin(X * 2 * np.pi * 40 + 3.0 * K.pnoise(s, seed + 20, beta=1.2, kmin=2))
            col = K._mix(hx("#B8955C") * one[..., None], hx("#E3CA94") * one[..., None], K._ss(-0.6, 0.9, fib))
            col = K._mix(col, hx("#7E6340") * one[..., None], K._ss(1.2, 2.4, K.pnoise(s, seed + 21, beta=1.0, kmin=4)) * 0.4)
            h = 0.5 * fib
        col = col * (1.0 + 0.06 * fine)[..., None]
        rough, tgt = 0.86 * one, 0.3
    elif name == "agave":
        d = np.abs(X - 0.5)
        col = K._mix(hx("#5E8E80") * one[..., None], hx("#9FC4B4") * one[..., None], K._ss(0.18, 0.0, d) * 0.6)
        col = K._mix(col, hx("#3F6C60") * one[..., None], K._ss(0.36, 0.48, d))
        col = K._mix(col, hx("#B9D2C4") * one[..., None], K._ss(0.6, 2.0, K.pnoise(s, seed + 5, beta=1.0, kmin=4, ax=1, ay=6)) * 0.25)
        teeth = K._ss(0.47, 0.5, d) * (np.sin(Y * 2 * np.pi * 14) > 0.6)
        col = K._mix(col, hx("#5B3E2C") * one[..., None], teeth * 0.9)
        col = K._mix(col, hx("#6E4B35") * one[..., None], K._ss(0.86, 0.97, Y))
        col = col * (1.0 + 0.04 * fine)[..., None]
        h = -0.5 * K._ss(0.25, 0.0, d) + 0.1 * fine
        rough = 0.5 + 0.06 * fine
    elif name == "cactus":
        rib = np.sin(X * 2 * np.pi * 8)
        fx = (X * 8 + 0.25) % 1.0
        fy = (Y * 14) % 1.0
        dots = K._ss(0.09, 0.05, np.sqrt(((fx - 0.5) / 1.0) ** 2 + ((fy - 0.5) / 1.6) ** 2))
        col = hx("#5B8B47") * (1.0 + 0.12 * rib + 0.05 * fine)[..., None] * one[..., None]
        col = K._mix(col, hx("#3E6A33") * one[..., None], K._ss(0.4, 1.0, -rib) * 0.5)
        col = K._mix(col, hx("#EFE6C6") * one[..., None], dots * 0.9)
        h = 0.6 * rib + 0.5 * dots
        rough = 0.58 - 0.1 * dots
    elif name == "flower_pink":
        dx, dy = X - 0.5, Y - 0.5
        r = np.sqrt(dx * dx + dy * dy)
        th = np.arctan2(dy, dx)
        pet = 0.32 + 0.1 * np.cos(th * 8)
        col = K._mix(hx("#F7B6C4") * one[..., None], hx("#E25C82") * one[..., None], K._ss(0.08, pet, r))
        col = K._mix(col, hx("#F3C94C") * one[..., None], K._ss(0.1, 0.06, r))
        col = K._mix(col, hx("#6E9461") * one[..., None], K._ss(pet, pet + 0.04, r))
        h = -0.5 * K._ss(0.1, 0.06, r) + 0.3 * np.cos(th * 8) * K._ss(0.1, 0.3, r)
        rough = 0.5 * one
    elif name == "clay_pot":
        rings = np.sin(Y * 2 * np.pi * 24)
        col = hx("#B5643F") * (1.0 + 0.06 * mid + 0.04 * fine + 0.03 * rings)[..., None] * one[..., None]
        col = K._mix(col, hx("#E3D2BF") * one[..., None], K._ss(0.8, 2.2, K.pnoise(s, seed + 6, beta=1.2, kmin=3)) * (1 - Y) * 0.6)
        h, rough = 0.3 * rings + 0.2 * fine, 0.85 * one
    elif name == "sandstone_carved":
        bands = np.floor(Y * 5 + 0.2 * mid)
        col = hx("#D49C6C") * (1.0 + 0.06 * np.sin(bands * 7.1) + 0.05 * mid + 0.05 * fine)[..., None] * one[..., None]
        mask = K._ss(0.02, -0.01, np.sqrt(((X - 0.5) / 0.19) ** 2 + ((Y - 0.38) / 0.15) ** 2) - 1.0)
        for tx, ty in ((0.32, 0.6), (0.44, 0.69), (0.56, 0.69), (0.68, 0.6)):
            mask = np.maximum(mask, K._ss(0.02, -0.01, np.sqrt(((X - tx) / 0.07) ** 2 + ((Y - ty) / 0.085) ** 2) - 1.0))
        rr = np.sqrt((X - 0.5) ** 2 + (Y - 0.5) ** 2)
        ring = K._ss(0.018, 0.0, np.abs(rr - 0.43))
        carve = np.clip(np.maximum(mask, ring), 0, 1)
        col = K._mix(col, hx("#7D4A2E") * one[..., None], carve * 0.75)
        col = K._mix(col, hx("#6B4030") * one[..., None], K._ss(1.8, 2.7, K.pnoise(s, seed + 7, beta=0.2, kmin=60)) * 0.5)
        h = -1.0 * carve + 0.2 * fine + 0.15 * mid
        rough, tgt = 0.9 - 0.05 * carve, 0.35
    elif name == "adobe_brick":
        rows, cols = 5, 3
        Yr = Y * rows
        r = np.floor(Yr)
        xs = X * cols + (r % 2) * 0.5
        fx, fy = xs - np.floor(xs), Yr - np.floor(Yr)
        dd = np.minimum(np.minimum(fx, 1 - fx) / rows * cols, np.minimum(fy, 1 - fy))
        face = K._ss(0.03, 0.09, dd + 0.02 * mid)
        tone = 1.0 + 0.1 * np.sin((np.floor(xs) * 3.1 + r * 7.7))
        col = K._mix(hx("#C9A47C") * one[..., None], hx("#A86F4A") * (tone * (1.0 + 0.06 * fine))[..., None], face)
        col = K._mix(col, hx("#E6C891") * one[..., None], K._ss(2.0, 2.8, K.pnoise(s, seed + 8, beta=0.3, kmin=30, ax=6, ay=1)) * 0.5)
        h, rough, tgt = face + 0.15 * fine, 0.92 * one, 0.3
    else:
        raise ValueError(name)
    return np.clip(col, 0, 1), h * one, np.clip(rough * one, 0, 1), np.clip(metal * one, 0, 1), tgt


def tex_desert(n):
    np = K._np()
    s = n // K.ATLAS_GRID
    col = np.zeros((n, n, 3), np.float32)
    nrm = np.zeros((n, n, 3), np.float32)
    rough = np.zeros((n, n), np.float32)
    metal = np.zeros((n, n), np.float32)
    for i, name in enumerate(DESERT_REGIONS):
        c, h, r, m, tgt = _desert_region(name, s, 1500 + i * 17)
        cx, ry = i % K.ATLAS_GRID, K.ATLAS_GRID - 1 - i // K.ATLAS_GRID
        sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 1) * s))
        col[sl], rough[sl], metal[sl] = c, r, m
        nrm[sl] = K.normal_map(h, tgt)
    return col, nrm, rough, metal


def save_rgba(path, rgb, alpha):
    import bpy
    np = K._np()
    h, w = alpha.shape
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(rgb, 0, 1)
    rgba[..., 3] = np.clip(alpha, 0, 1)
    img = bpy.data.images.new("_tmp_rgba", width=w, height=h, alpha=True)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def scrub_material_alpha():
    """Preview: wire the scrub atlas alpha into the BSDF (Studio: SurfaceAppearance AlphaMode Transparency,
    MeshPart.DoubleSided true, like the foliage kit)."""
    import bpy
    m = bpy.data.materials.get("crumbton_" + SCRUB)
    if m is None:
        return
    nt = m.node_tree
    bs = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    for nd in nt.nodes:
        if nd.type == "TEX_IMAGE" and nd.image and "scrub_Color" in nd.image.name:
            nt.links.new(nd.outputs["Alpha"], bs.inputs["Alpha"])
    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED"), ("use_backface_culling", False)):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass


def register_textures(den_tex, crumb_tex):
    for fam, files in NEW_TEX.items():
        for key, f in files.items():
            K.TEXSETS[fam][key] = os.path.join(den_tex, f)
    K.TEXSETS[ADOBE]["Normal"] = os.path.join(crumb_tex, "crumbton_stucco_Normal.png")
    K.TEXSETS[ADOBE]["Roughness"] = os.path.join(crumb_tex, "crumbton_stucco_Roughness.png")


def generate_textures(den_tex, regen=False):
    os.makedirs(den_tex, exist_ok=True)
    n = K.TEX_SIZE
    p = lambda f: os.path.join(den_tex, f)  # noqa: E731
    need = lambda fam: regen or any(not os.path.exists(p(f)) for f in NEW_TEX[fam].values())  # noqa: E731
    wrote = []
    if need(SAND):
        c, nm, r = tex_sand(n)
        for f, a, nc in ((NEW_TEX[SAND]["Color"], c, False), (NEW_TEX[SAND]["Normal"], nm, True), (NEW_TEX[SAND]["Roughness"], r, True)):
            K.save_png(p(f), a, nc)
            wrote.append(f)
    if need(STONE):
        c, nm, r = tex_sandstone(n)
        for f, a, nc in ((NEW_TEX[STONE]["Color"], c, False), (NEW_TEX[STONE]["Normal"], nm, True), (NEW_TEX[STONE]["Roughness"], r, True)):
            K.save_png(p(f), a, nc)
            wrote.append(f)
    if need(ADOBE):
        K.save_png(p(NEW_TEX[ADOBE]["Color"]), tex_adobe(n))
        wrote.append(NEW_TEX[ADOBE]["Color"])
    if need(SCRUB):
        c, a, nm, r = tex_scrub(SCRUB_SIZE)
        save_rgba(p(NEW_TEX[SCRUB]["Color"]), c, a)
        K.save_png(p(NEW_TEX[SCRUB]["Normal"]), nm, True)
        K.save_png(p(NEW_TEX[SCRUB]["Roughness"]), r, True)
        wrote += list(NEW_TEX[SCRUB].values())
    if need(DES):
        c, nm, r, m = tex_desert(n)
        for key, a, nc in (("Color", c, False), ("Normal", nm, True), ("Roughness", r, True), ("Metalness", m, True)):
            K.save_png(p(NEW_TEX[DES][key]), a, nc)
            wrote.append(NEW_TEX[DES][key])
    print("[tex] den textures: wrote %s" % (", ".join(wrote) or "none (reused)"))


# =============================================================== run
def build_all(lod):
    return {n: f(lod) for n, f, _, _ in ASSETS}


def run_dry():
    m0, m1 = build_all(0), build_all(1)
    print("Den settlement kit (dry run)")
    for n, _, bud, kind in ASSETS:
        print("  %-22s %-8s LOD0 %5d LOD1 %5d (%3.0f%%) budget %5d  groups %s" % (
            n, kind, m0[n].tris(), m1[n].tris(), 100.0 * m1[n].tris() / max(1, m0[n].tris()), bud, K.groups_of(m0[n])))
    rows = {n: m0[n].tris() for n in m0}
    for s in SHELLS:
        print("  plot with %s: %d tris (budget %d)" % (s, plot_tris(rows, s), PLOT_BUDGET))
    print("  arena assembled: %d tris (budget %d)" % (arena_tris(rows), ARENA_BUDGET))
    errs = checks(m0)
    for s in SHELLS:
        if plot_tris(rows, s) > PLOT_BUDGET:
            errs.append("plot with %s over %d" % (s, PLOT_BUDGET))
    if arena_tris(rows) > ARENA_BUDGET:
        errs.append("arena over %d" % ARENA_BUDGET)
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    crumb_tex = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    folder = os.path.join(out, "den")
    den_tex = os.path.join(folder, "textures")
    os.makedirs(folder, exist_ok=True)
    pbr_bake.clear_scene()
    register_textures(den_tex, crumb_tex)
    generate_textures(den_tex, regen=args.regen_textures)
    errs, rows, paths, objs, centres = [], {}, {}, {}, {}
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    m0, m1 = build_all(0), build_all(1)
    for n, _, bud, kind in ASSETS:
        c = H.make_collection(n)
        o0 = K.build_objects(m0[n], n, c, crumb_tex)
        o1 = K.build_objects(m1[n], n, c, crumb_tex, suffix="_LOD1")
        H.hide(list(o1.values()))
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, n + ".fbx"), os.path.join(folder, n + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=False)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths[n], paths[n + "_LOD1"] = p0, p1
        bb = H.bounds(m0[n])
        rows[n] = dict(kind=kind, budget=bud, meshparts=len(o0), parts={o.name: K.tri_count(o) for o in o0.values()},
                       tris_lod0=t(o0), tris_lod1=t(o1),
                       size_roblox=[round(bb["x"][1] - bb["x"][0], 2), round(bb["z"][1] - bb["z"][0], 2), round(bb["y"][1] - bb["y"][0], 2)])
        if rows[n]["tris_lod0"] > bud:
            errs.append("%s LOD0 %d > %d" % (n, rows[n]["tris_lod0"], bud))
        objs[n] = (c, o0)
        scrub_material_alpha()
        centres[n] = H.part_entries(m0[n], n)
    errs += checks(m0)
    tr = {n: r["tris_lod0"] for n, r in rows.items()}
    plots = {s: plot_tris(tr, s) for s in SHELLS}
    arena = arena_tris(tr)
    for s, v in plots.items():
        if v > PLOT_BUDGET:
            errs.append("plot with %s %d > %d" % (s, v, PLOT_BUDGET))
    if arena > ARENA_BUDGET:
        errs.append("arena %d > %d" % (arena, ARENA_BUDGET))

    note_plot = ("plot pieces: offsets from the DenPlot TOP centre (plot.CFrame * (0, size.Y/2, 0)); plot-local -Z = road; "
                 "dressing / arena: offsets from the asset pivot (bottom centre)")
    col = {n: rb_boxes(collision_boxes(n, m0[n])) for n in BUILDERS}
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note=note_plot, axes="Roblox (X, Y up, Z), studs", boxes=col,
                       rules="invisible anchored box Parts, CanTouch false, CanQuery true only for camera/raycast blockers; "
                             "none for den_plot_base / ring_arena_floor / hol_path_tile / hol_tumbleweed (walkable or loose)"), fh, indent=2)
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), [e for v in centres.values() for e in v], note_plot,
                        lod1={n: H.part_entries(m1[n], n, "_LOD1") for n in BUILDERS},
                        windmill_rotor_hub_roblox=to_rb(*HUB))
    layout = dict(
        plot=dict(note="Every DenPlot (20 per Hollow server). Offsets are plot-local Roblox studs from the plot TOP centre; "
                       "CFrame = plotTop * CFrame.new(offset) * CFrame.Angles(0, math.rad(yaw), 0). Pick one den_shell_* by "
                       "DenLevel/variant; ModelStreamingMode Atomic.",
                  dims=dict(plot=[40, 1, 40], build_volume=dict(size=[36, 16, 30], centre_local_z=-3),
                            door_path=dict(size=[6, 8, 30]), den_door_local_z=-19.5, burrow_line_local_z=12),
                  pieces=[dict(mesh=m, offset=to_rb(x, y), yaw_deg=yaw) for m, x, y, yaw in plot_layout()],
                  shell=dict(choices=SHELLS, offset=[0, 0, 0], yaw_deg=0),
                  den_door=dict(mesh="den_gate", meshpart="den_gate_GateLeaf", hinges_local_x=[-2.98, 2.98],
                                note="GateLeaf is the DenDoor panel (CanCollide false); sign board top face is den_gate_Desert "
                                     "at local (0, 10.7, 0), front +Z->road side = local -Z"),
                  lights=dict(meshparts=["*_Bulbs"], light="PointLight Range 12, Brightness 0.8, Color 255,214,150, Shadows false; "
                                                            "<= 2 per plot (door lantern + window)"),
                  replaces="graybox low hedges 2.5 tall on back/sides (the border is 3.15 tall, jumpable); front segments optional "
                           "(BLUEPRINT: front 10 studs open)"),
        arena=dict(note="Burrow Ring centrepiece; suggested centre = Burrow Ring volume centre Roblox (-280, 0, 0) or the new "
                        "Hollow place's ring centre. Offsets in Roblox studs from the arena centre at ground.",
                   pieces=[dict(mesh=m, offset=to_rb(x, y), yaw_deg=round(yaw, 2)) for m, x, y, yaw in arena_layout()],
                   floor_radius=ARENA_R, ring_radius=RING_R,
                   entrances="4 arches at +X, -Z, -X, +Z (curb gaps), opening ~6.4 w x 6 h"),
        dressing=dict(note="Free placement around the settlement (outside den plots). Origin bottom centre, front local -Z... "
                           "(Blender -Y = Roblox +Z).",
                      assets={n: dict(size=rows[n]["size_roblox"], collision=col[n]) for n, _, _, k in ASSETS if k == "dressing"},
                      suggestions=["hol_path_tile: lay edge-to-edge on 8-stud grid along walks", "hol_tumbleweed: optional "
                                   "client-side roll (unanchored visual only, no collision)",
                                   "hol_windmill_Rotor: client spin about the hub, 0.3 rev/s, off with reduced motion"]),
        import_checklist=[
            "Import each FBX (scale 0.01 FBX -> 1 stud, -Z forward, Y up, Face smoothing); LOD1 files are for custom LOD only",
            "Upload textures/ once: HollowSand (C/N/R), HollowSandstone (C/N/R), HollowAdobe Color (+ shared crumbton_stucco "
            "Normal/Roughness), Desert atlas (C/N/R/M); one SurfaceAppearance per family, reused by ID",
            "Visual MeshParts: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box, RenderFidelity Automatic",
            "CastShadow false on pieces < 4 studs (crates, barrels, shrubs, succulents, tumbleweed, path tiles, border runs)",
            "*_Bulbs: Material Neon, Color 255,214,150, no SurfaceAppearance",
            "hol_shrub_a/b *_HollowScrub: SurfaceAppearance AlphaMode Transparency (hollow_scrub_Color.png RGBA 512), "
            "MeshPart.DoubleSided true, Transparency 0",
            "Collision: invisible box Parts from den_settlement_Collision.json",
            "Clone kit pieces per placement (never re-import); Atomic per den plot / arena",
        ],
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    for k, v in sizes.items():
        if v and v > 19.0:
            errs.append("%s FBX %.1f MB > 19 MB" % (k, v))
    report = dict(name=NAME, assets=rows, plot_assembled_tris=plots, arena_assembled_tris=arena,
                  budgets=dict(plot=PLOT_BUDGET, arena=ARENA_BUDGET),
                  textures=dict(shared=["crumbton_paint (Bulbs)", "crumbton_stucco Normal/Roughness (HollowAdobe)"],
                                new=sorted(os.path.join("den", "textures", f) for fs in NEW_TEX.values() for f in fs.values()),
                                memory_note="11 new 1024 maps ~ 58 MB GPU at full res (Hollow place only; Crumbton brick/tile/"
                                            "stucco sets are not needed there)"),
                  fbx_mb=sizes, errors=errs)
    with open(os.path.join(folder, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, NAME + ".blend"))
    print("")
    print("Den settlement kit")
    for n, r in rows.items():
        print("  %-22s LOD0 %5d LOD1 %5d MP %d" % (n, r["tris_lod0"], r["tris_lod1"], r["meshparts"]))
    print("  plots", plots, " arena", arena)
    print("  max FBX MB", max(v for v in sizes.values() if v))
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        render_previews(out, crumb_tex, objs)
    return bool(errs)


# =============================================================== previews
def render_contact(objs, out_png, tmp_dir, res=384, cols=6, names=None):
    import bpy
    import pbr_bake
    from mathutils import Vector
    scene = bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=True)
    try:
        scene.eevee.taa_render_samples = 48
    except AttributeError:
        pass
    scene.render.resolution_x = scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    backdrop, cam, lights = pbr_bake._studio(scene)
    all_objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
    was_hidden = {o.name: o.hide_render for o in all_objs}
    os.makedirs(tmp_dir, exist_ok=True)
    paths = []
    for n in (names or [a[0] for a in ASSETS]):
        show = list(objs[n][1].values())
        for o in all_objs:
            o.hide_render = o not in show
        cs = [o.matrix_world @ Vector(c) for o in show for c in o.bound_box]
        lo = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
        hi = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
        center = (lo + hi) / 2.0
        radius = max((hi - lo).length / 2.0, 0.5)
        span = radius * 4.0
        backdrop.scale = (span, span, span)
        backdrop.location = (center.x, center.y - span * 0.2, lo.z)
        fov = 2.0 * math.atan(cam.data.sensor_width / (2.0 * cam.data.lens))
        view = Vector((0.55, 1.0, 0.5)) if n.startswith("den_") else Vector((0.45, -1.0, 0.45))
        if n.startswith("den_"):
            backdrop.rotation_euler = (0, 0, math.pi)
            backdrop.location = (center.x, center.y + span * 0.2, lo.z)
        else:
            backdrop.rotation_euler = (0, 0, 0)
        cam.location = center + view.normalized() * (radius / math.sin(fov / 2.0) * 1.0)
        pbr_bake._look_at(cam, center)
        offs = ((2.2, -2.6, 3.0), (-3.0, -1.6, 1.4), (0.5, 3.0, 2.6))
        if n.startswith("den_"):
            offs = tuple((x, -y, z) for x, y, z in offs)
        for (lo_obj, energy), off in zip(lights, offs):
            lo_obj.location = center + Vector(off) * radius
            lo_obj.data.size = 2.0 * radius
            lo_obj.data.energy = 260.0 * energy * radius * radius
            pbr_bake._look_at(lo_obj, center)
        scene.render.filepath = os.path.join(tmp_dir, n + ".png")
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)
    for o in all_objs:
        o.hide_render = was_hidden[o.name]
    for ob in list(backdrop.users_collection[0].objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    pbr_bake.contact_sheet(paths, out_png, tile=res, cols=cols)
    for pth in paths:
        try:
            os.remove(pth)
        except OSError:
            pass
    return out_png


def render_previews(out, crumb_tex, objs):
    import bpy
    prev = os.path.join(out, "previews")
    os.makedirs(prev, exist_ok=True)
    render_contact(objs, os.path.join(prev, "den_kit.png"), os.path.join(out, "den", "_tmp_contact"))
    for c, o0 in objs.values():
        for o in o0.values():
            o.hide_render = True
    cam, text, stage = H.setup_preview(crumb_tex, (-200, 200, -140, 140), sidewalk_fam=SAND)

    def inst(name, x, y, yaw=0.0, z=0.0):
        for o in objs[name][1].values():
            ob = bpy.data.objects.new(o.name + "_i", o.data)
            ob.location = (x, y, z)
            ob.rotation_euler = (0, 0, math.radians(yaw))
            stage.objects.link(ob)
    # three den plots side by side (pitch 48), road in front (+Y)
    for i, shell in enumerate(SHELLS):
        ox = (i - 1) * 48.0
        H.preview_box(stage, "_plot%d" % i, ox - 20, -20, -1.0, ox + 20, 20, 0.0, (0.55, 0.45, 0.33, 1))
        for m, x, y, yaw in plot_layout():
            inst(m, ox + x, y, yaw)
        inst(shell, ox, 0.0)
    road = H.preview_box(stage, "_road", -120, 24, -0.3, 120, 44, 0.02, (0.36, 0.3, 0.24, 1))
    del road
    for k in range(-14, 15):
        inst("hol_path_tile", k * 8.0, 34.0)
    deco = [("hol_light_pole", -24.0, 30.0, 0), ("hol_light_pole", 24.0, 30.0, 0), ("hol_water_tower", -88.0, 4.0, 20),
            ("hol_windmill", 86.0, -2.0, -30), ("hol_supply_pile", -24.0, 18.0, 10), ("hol_barrel", 27.5, 21.5, 0),
            ("hol_crate", 21.0, 22.5, 15), ("hol_rock_a", -60.0, 30.0, 30), ("hol_rock_b", 64.0, 50.0, 0),
            ("hol_rock_c", -70.0, 52.0, 70), ("hol_shrub_a", -40.0, 48.0, 0), ("hol_shrub_b", 44.0, 48.0, 0),
            ("hol_tumbleweed", 8.0, 40.5, 0), ("hol_succulent_agave", -6.0, 49.0, 0), ("hol_succulent_column", 10.0, 50.0, 0),
            ("hol_shrub_a", 72.0, 22.0, 40), ("hol_succulent_agave", -74.0, 20.0, 0), ("hol_rock_c", 96.0, 34.0, 10)]
    for m, x, y, yaw in deco:
        inst(m, x, y, yaw)
    H.render_view(cam, (30, 128, 62), (0, -2, 3), 30, os.path.join(prev, "den_kit_plots.png"))
    H.render_view(cam, (-6, 44, 9), (-2, -12, 5), 26, os.path.join(prev, "den_kit_plot_closeup.png"))
    # arena, off to the side
    ax, ay = 0.0, -120.0
    for m, x, y, yaw in arena_layout():
        inst(m, ax + x, ay + y, yaw)
    for m, x, y, yaw in (("hol_light_pole", 44.0, 12.0, 0), ("hol_rock_b", -46.0, -16.0, 0), ("hol_shrub_b", 42.0, -22.0, 0),
                         ("hol_tumbleweed", 12.0, -8.0, 0)):
        inst(m, ax + x, ay + y, yaw)
    H.render_view(cam, (ax + 58, ay + 70, 46), (ax, ay, 2), 30, os.path.join(prev, "den_kit_arena.png"))
    print("  previews written to", prev)


POLISH_SET = ["hol_rock_a", "hol_rock_b", "hol_rock_c", "ring_arena_boulder_a", "ring_arena_boulder_b", "ring_arena_arch",
              "den_border_pillar", "hol_shrub_a", "hol_shrub_b", "hol_tumbleweed"]


def polish_strip(before_png, after_png, out_png, names=POLISH_SET, tile=384, cols=6, out_tile=288):
    """Before (top row) / after (bottom row) strip cut from two contact sheets with the same ASSETS order."""
    import bpy
    np = K._np()
    order = [n for n, _, _, _ in ASSETS]
    rows = int(math.ceil(len(order) / float(cols)))

    def load(pth):
        img = bpy.data.images.load(pth, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        return px.reshape(h, w, 4)
    sheets = [load(before_png), load(after_png)]
    step = tile / float(out_tile)
    idx = (np.arange(out_tile) * step).astype(np.int32)
    out = np.zeros((2 * out_tile, len(names) * out_tile, 4), np.float32)
    out[..., 3] = 1.0
    for k, n in enumerate(names):
        i = order.index(n)
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * tile
        for row, sh in enumerate(sheets):
            t = sh[y0:y0 + tile, c * tile:(c + 1) * tile][idx][:, idx]
            oy = (1 - row) * out_tile                      # bottom-origin: before on top
            out[oy:oy + out_tile, k * out_tile:(k + 1) * out_tile] = t
    out[out_tile - 2:out_tile + 2, :, :3] = 0.9
    img = bpy.data.images.new("_strip", width=out.shape[1], height=out.shape[0], alpha=False)
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = out_png
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out_png


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    before = None
    if "--before" in argv:
        j = argv.index("--before")
        before = argv[j + 1]
        argv = argv[:j] + argv[j + 2:]
    args = H.parse_args(argv, "Build The Hollow den settlement kit.")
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
        if before and not args.no_previews:
            prev = os.path.join(os.path.abspath(args.out), "previews")
            print("  polish strip:", polish_strip(before, os.path.join(prev, "den_kit.png"), os.path.join(prev, "den_kit_polish.png")))
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
