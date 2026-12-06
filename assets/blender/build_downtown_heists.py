"""Downtown Crumbton heist sites: three NEW robbable shops for the downtown grey zone (owner 2026-12-06: "make a couple
more buildings in that gray zone robable"). Original names, kid-safe snack theme, stylized realism (cartoon proportions,
real-feeling PBR surfaces), art-deco exteriors on the shared island city maps.

    blender --background --factory-startup --python build_downtown_heists.py -- --out <dir>
    python build_downtown_heists.py --dry-run          (tris, budgets, doors, ceilings, collision counts; no Blender)

Flags (after --): --no-previews  --no-fail  --bake-samples N  --cpu  --only donuts,creamery,cereal,loot

Shops (lot ids reserved by the island agent; keep the footprints):
    Sprinkle Ring Donuts     heist_lot_donuts    60 x 50 lot, tier 1.5 (between Butterbun Bakery and Sugarplum Candy Co.)
    Frosty Paws Creamery     heist_lot_creamery  60 x 50 lot, tier 2.5 (between Candy Co. and Food Truck Alley)
    Crunchtime Cereal Depot  heist_lot_cereal    90 x 70 lot (warehouse 60 x 68 + fenced loading yard), tier 3.5 (top)

Conventions: 1 unit = 1 stud, Z up, pivot = lot centre at ground level (Roblox Y 0 = lot ground), front (street) =
Blender -Y = Roblox +Z at yaw 0; yaw = CFrame.Angles(0, rad(yaw), 0). Roblox offset = (x, z, -y) of the Blender point.
Every anchor in _Layout.json is in shop-local Roblox space (studs from the lot pivot).

Meshes per shop:
    dh_<shop>_shell(.fbx/_LOD1)   architecture: facades, walls (interior faces too), partitions, floor, ceiling, roof.
                                  Shared island/crumbton TILING maps (IslBase/IslWall tinted, IslPlaster, IslTrim, DecoGlass,
                                  crumbton Tile / Brick, PlazaPaving): no new texture memory. LOD1 = exterior only.
    dh_<shop>_fitout(.fbx/_LOD1)  everything inside + the rooftop hero sign + (cereal) the yard. Baked into ONE shop atlas
                                  (dh_<shop>_*: Color 1024, Normal 512, Roughness 256, Metalness 256).
                                  *_Glow = Neon, *_Glass = Material Glass (Transparency 0.6), no SurfaceAppearance.
    dh_cereal_pallet_mover        cute pallet mover (separate, can be parked anywhere), Cereal atlas.
    dh_loot_*                     9 snack-loot items (donuts / ice cream / cereal), one shared Loot atlas
                                  (Color 512, Normal 512, Roughness 256, Metalness 256). Pickups clone these.
Reused from gameplay_props (instances listed in _Layout.json): gp_pantry_door_<key>, gp_alarm_squeak_pad,
gp_alarm_bell_box, gp_night_light_head, gp_bakery_flour_sacks, gp_dock_crate.

Outputs (<out>/downtown_heists/): FBX + LOD1, downtown_heists_PartCentres.json, _Collision.json, _Layout.json,
downtown_heists_report.json, downtown_heists.blend, textures/dh_<family>_*.png;
previews <out>/previews/downtown_heists.png (hero exteriors + loot) and downtown_heists_interiors.png (cutaways).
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
import build_island_city as IC  # noqa: E402   (registers the island maps + restyle on K)
import build_gameplay_props as GP  # noqa: E402
from build_building_kit import MB, T, CORAL, MINT, PINK, PLASTER, BRICK, TILE  # noqa: E402
from build_gameplay_props import F, GLOW, cbox, cyl, lathe, sphere, put, rod, pillow, plate, bx  # noqa: E402

NAME = "downtown_heists"
WT = 1.5                      # exterior wall thickness
GZ = 15.0                     # ground storey (matches the island shop rows; IslBase below, IslWall above)
TOP = 25.0                    # roof deck
CREAM = IC.CREAM_W
GLASS_SHOP, BRONZE, GOLD, WOOD, IRON, RUBBER, TERRAZZO = (K.GLASS_SHOP, K.BRONZE, K.GOLD, K.WOOD, K.IRON, K.RUBBER,
                                                          K.TERRAZZO)
K.GROUP_MAT.update({"CeilingInt": IC.ISLPLASTER, "FloorTile": TILE, "FloorPave": IC.PAVE, "Yard": IC.PAVE,
                    "MezzDeck": IC.CWOOD})
MESHPART_MAX = 3900
FAMILIES = ["Donuts", "Creamery", "Cereal", "CerealExt", "LootDonuts", "LootCreamery", "LootCereal"]
_SHOP_MAPS = {"Color": 1024, "Normal": 512, "Roughness": 256, "Metalness": 256}
_LOOT_MAPS = {"Color": 512, "Normal": 512, "Roughness": 256, "Metalness": 256}
MAPS = {f: dict(_LOOT_MAPS if f.startswith("Loot") else _SHOP_MAPS) for f in FAMILIES}
TEXNAME = {"Donuts": "donuts", "Creamery": "creamery", "Cereal": "cereal", "CerealExt": "cereal_ext",
           "LootDonuts": "loot_donuts", "LootCreamery": "loot_creamery", "LootCereal": "loot_cereal"}
LOOT_FAMILY = {"donuts": "LootDonuts", "creamery": "LootCreamery", "cereal": "LootCereal"}
CEREAL_A = ("Racks", "Stock")          # groups baked into the racks + boxes atlas; every other cereal group -> CerealExt
# Depot walls: the shared island wall maps tinted butter (SurfaceAppearance.Color), brick base band
IC.WALL_TINTS["Butter"] = "#F2CF7E"
for _p, _t in (("IslWall", 20.0), ("IslBase", 16.0)):
    K.TEXSETS[_p + "Butter"] = K.TEXSETS[_p]
    K.TILING[_p + "Butter"] = _t


def PG(group, region):
    """Shell face on the shared crumbton Paint atlas (painted steel), own MeshPart group."""
    K.GROUP_MAT[group] = "Paint"
    return "%s/%s" % (group, region)


def TG(group, region):
    """Shell face on the shared island trim sheet, own MeshPart group."""
    K.GROUP_MAT[group] = IC.ISLTRIM
    return "%s/%s" % (group, region)
SPRINK = ["cherry", "lemon", "mint", "sky", "white", "lilac", "orange"]
DOUGH, GLAZE = "#D59A55", "#F3DDA8"


# =============================================================== small helpers
def regroup(mb, g):
    out = MB()
    for pts, fam, uv in mb.faces:
        _, s, t = GP.parse(fam)
        out.faces.append((pts, "%s|%s|%s" % (g, s, t), uv))
    return out


def addg(b, sub, g, yaw=0.0, at=(0, 0, 0), tilt=0.0):
    put(b, regroup(sub, g), yaw=yaw, tilt=tilt, at=at)


def torus(b, cx, cy, cz, R, r, nu, nv, famfn, sz=1.0):
    def P(u, v):
        rr = R + r * math.cos(v)
        return (cx + rr * math.cos(u), cy + rr * math.sin(u), cz + r * sz * math.sin(v))
    for i in range(nu):
        u0, u1 = 2 * math.pi * i / nu, 2 * math.pi * (i + 1) / nu
        for j in range(nv):
            v0, v1 = 2 * math.pi * j / nv, 2 * math.pi * (j + 1) / nv
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            want = (math.cos(vm) * math.cos(um), math.cos(vm) * math.sin(um), math.sin(vm))
            b.face([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], famfn(um, vm), None, want)


def sprinkles(b, R, r, cz, n, g, rng, rad=0.035, ln=0.09, sides=4):
    for k in range(n):
        u, v = rng.uniform(0, 2 * math.pi), rng.uniform(0.35, 1.45)
        rr = R + (r + 0.02) * math.cos(v)
        p = (rr * math.cos(u), rr * math.sin(u), cz + (r + 0.02) * math.sin(v))
        du = (-math.sin(u), math.cos(u), 0.0)
        dv = (-math.sin(v) * math.cos(u), -math.sin(v) * math.sin(u), math.cos(v))
        ph = rng.uniform(0, math.pi)
        t = tuple(math.cos(ph) * du[i] + math.sin(ph) * dv[i] for i in range(3))
        rod(b, tuple(p[i] - t[i] * ln for i in range(3)), tuple(p[i] + t[i] * ln for i in range(3)), rad, sides,
            F(g, "sugar", SPRINK[k % len(SPRINK)]), caps=False)


# =============================================================== snack food (loot + decor)
def drips(b, pts, g, fam, r=0.07, ln=0.16, seg=6, rings=4):
    """Glaze / ice-cream drip lobes hanging from surface points [(x, y, z, nx, ny)] (n = outward horizontal)."""
    for x, y, z, nx, ny in pts:
        sphere(b, x - nx * r * 0.35, y - ny * r * 0.35, z - ln * 0.35, r, r, ln, seg, rings, fam)


def food_donut(kind, g="Body", s=1.0, lod=0, seed=0):
    """Donut on the ground (z 0). kind: glazed | sprinkle | choc | filled. lod 0 = loot, 1 = decor (low poly)."""
    b, rng = MB(), random.Random(seed)
    R, r = 0.5 * s, 0.3 * s
    nu, nv = (28, 14) if lod == 0 else (8, 5)
    dough = F(g, "bread", DOUGH)
    if kind == "filled":
        seg, rings = (24, 14) if lod == 0 else (9, 5)
        rz = 0.4 * s

        def fam_at(z):
            return F(g, "sugar", "white") if z > 0.62 * s else (F(g, "bread", "#E8C48A") if z > 0.36 * s else dough)
        sub = MB()
        sphere(sub, 0, 0, rz, 0.72 * s, 0.72 * s, rz, seg, rings, dough)
        for pts, _, uv in sub.faces:
            b.faces.append((pts, fam_at(sum(p[2] for p in pts) / len(pts)), uv))
        jam = F(g, "frosting", "#C2304A")
        sphere(b, 0.66 * s, 0, rz * 1.02, 0.16 * s, 0.14 * s, 0.12 * s, 10 if lod == 0 else 5, 6 if lod == 0 else 4, jam)
        if lod == 0:
            drips(b, [(0.72 * s, 0.03, rz * 0.82, 1.0, 0.0)], g, jam, r=0.055 * s, ln=0.14 * s)
            for k in range(18):
                a, rr = rng.uniform(0, 6.28), rng.uniform(0.1, 0.55) * s
                H.octa(b, rr * math.cos(a), rr * math.sin(a), rz + math.sqrt(max(0.0, 1 - (rr / (0.72 * s)) ** 2)) * rz,
                       0.035 * s, 0.035 * s, 0.025 * s, F(g, "sugar", "white"))
        return b
    top = {"glazed": F(g, "frosting", GLAZE), "sprinkle": F(g, "frosting", "pink"), "choc": F(g, "chocolate")}[kind]
    ph = rng.uniform(0, 6.28)

    def edge(u):
        return -0.1 + 0.22 * math.sin(3 * u + ph) + 0.1 * math.sin(7 * u + 2 * ph)

    def famfn(u, v):
        return top if math.sin(v) > edge(u) else dough
    cz = r * 0.82
    torus(b, 0, 0, cz, R, r, nu, nv, famfn, sz=0.82)
    if lod == 0:
        pts = []
        for k in range(6 if kind == "glazed" else 4):
            u = 2 * math.pi * (k + rng.uniform(0.1, 0.6)) / (6 if kind == "glazed" else 4)
            v = math.asin(max(-0.9, min(0.9, edge(u))))
            rr = R + r * math.cos(v)
            pts.append((rr * math.cos(u), rr * math.sin(u), cz + r * 0.82 * math.sin(v), math.cos(u), math.sin(u)))
        drips(b, pts, g, top, r=0.06 * s, ln=0.13 * s, seg=6, rings=4)
    if kind in ("sprinkle", "choc"):
        sprinkles(b, R, r * 0.82, r * 0.82, 26 if lod == 0 else 3, g, rng, rad=0.03 * s, ln=0.08 * s,
                  sides=4 if lod == 0 else 3)
    return b


def food_tub(g="Body", flavour="pink", lod=0):
    b = MB()
    seg = 32 if lod == 0 else 10
    prof = [(0.0, 0.5), (0.1, 0.505), (0.42, 0.53), (0.78, 0.555), (1.02, 0.575)]
    lathe(b, 0, 0, prof, seg, None, cap=False,
          fams=[F(g, "plastic", flavour), F(g, "paper", "cream"), F(g, "paper", flavour), F(g, "paper", "cream")])
    b.face([(0.5 * math.cos(2 * math.pi * i / seg), 0.5 * math.sin(2 * math.pi * i / seg), 0.0) for i in range(seg)],
           F(g, "paper", "cream"), None, (0, 0, -1))
    lathe(b, 0, 0, [(1.0, 0.6), (1.12, 0.61), (1.18, 0.56), (1.2, 0.0)], seg, F(g, "plastic", flavour))
    if lod == 0:
        lathe(b, 0, 0, [(1.2, 0.18), (1.24, 0.14), (1.25, 0.0)], 12, F(g, "plastic", "white"))
        cream = F(g, "frosting", flavour)
        lathe(b, 0, 0, [(0.96, 0.585), (1.0, 0.6)], seg, cream, cap=False)
        drips(b, [(0.59 * math.cos(a), 0.59 * math.sin(a), 0.95, math.cos(a), math.sin(a)) for a in (0.4, 0.75, 2.6, 4.4)],
              g, cream, r=0.05, ln=0.16)
    return b


def scoop(b, x, y, z, r, flav, g, lod, drip=True, seg=None, lobes=4):
    seg, rings = (seg or 22, (seg or 22) // 2) if lod == 0 else (8, 5)
    fam = F(g, "frosting", flav)
    sphere(b, x, y, z, r, r, r * 0.9, seg, rings, fam, z_min=z - r * 0.25)
    if drip:
        lathe(b, x, y, [(z - r * 0.35, r * 1.02), (z - r * 0.22, r * 1.08), (z - r * 0.05, r * 0.96)], seg, fam, cap=False)
        if lod == 0 and lobes:
            drips(b, [(x + r * 1.02 * math.cos(a), y + r * 1.02 * math.sin(a), z - r * 0.33, math.cos(a), math.sin(a))
                      for a in [2 * math.pi * (k + 0.3) / lobes for k in range(lobes)]], g, fam, r=r * 0.16, ln=r * 0.4)


def food_cone(g="Body", lod=0):
    b = MB()
    seg = 24 if lod == 0 else 8
    waffle = F(g, "cookie", "#E2A766")
    lathe(b, 0, 0, [(0.0, 0.04), (0.5, 0.18), (1.0, 0.36), (1.13, 0.4)], seg, waffle, cap=True,
          cap_fam=F(g, "frosting", "pink"))
    if lod == 0:
        for k in range(8):
            a = 2 * math.pi * k / 8
            for sgn in (1, -1):
                path = [((0.06 + 0.32 * t) * math.cos(a + sgn * 1.2 * t), (0.06 + 0.32 * t) * math.sin(a + sgn * 1.2 * t),
                         0.12 + 0.98 * t) for t in (0.0, 0.5, 1.0)]
                H.tube(b, path, 0.018, 3, F(g, "cookie", "#C98A4E"), closed=False, st=False)
    scoop(b, 0, 0, 1.42, 0.4, "pink", g, lod, seg=22, lobes=4)
    scoop(b, 0, 0, 1.86, 0.34, "#B9E6C8", g, lod, seg=20, lobes=3)
    sphere(b, 0.05, 0, 2.2, 0.11, 0.11, 0.11, 10 if lod == 0 else 6, 6 if lod == 0 else 4, F(g, "frosting", "#C2304A"))
    return b


def food_sundae(g="Body", lod=0):
    b = MB()
    seg = 20 if lod == 0 else 8
    lathe(b, 0, 0, [(0.0, 0.42), (0.06, 0.42), (0.1, 0.12), (0.42, 0.08), (0.5, 0.22), (0.62, 0.5), (0.92, 0.66),
                    (0.98, 0.66)], seg, F(g, "plastic", "#D7EEF2"), cap=True, cap_fam=F(g, "frosting", "cream"))
    for i, fl in enumerate(("cream", "#8A5A3C", "pink")):
        a = 2 * math.pi * i / 3
        scoop(b, 0.26 * math.cos(a), 0.26 * math.sin(a), 1.12, 0.32, fl, g, lod, drip=False, seg=16)
    lathe(b, 0, 0, [(1.2, 0.36), (1.36, 0.32), (1.52, 0.2), (1.64, 0.09), (1.7, 0.0)], seg, F(g, "frosting", "white"))
    choc = F(g, "chocolate")
    n = 7 if lod == 0 else 2
    for i in range(n):
        a = 2 * math.pi * i / n + 0.4
        sphere(b, 0.4 * math.cos(a), 0.4 * math.sin(a), 1.12, 0.07, 0.07, 0.2, 6, 4, choc)
    if lod == 0:
        drips(b, [(0.66 * math.cos(a), 0.66 * math.sin(a), 0.98, math.cos(a), math.sin(a)) for a in (0.3, 1.9, 3.7, 5.0)],
              g, choc, r=0.05, ln=0.18)
    sphere(b, 0, 0, 1.82, 0.14, 0.14, 0.14, 10 if lod == 0 else 6, 6 if lod == 0 else 4, F(g, "frosting", "#C2304A"))
    rod(b, (0, 0, 1.92), (0.08, 0.03, 2.16), 0.02, 4, F(g, "plastic", "leaf"), caps=False)
    return b


def hoop(b, x, y, z, r, g, tilt=90.0, yaw=0.0, col="#E9B65A", nu=8, nv=4):
    sub = MB()
    torus(sub, 0, 0, 0, r, r * 0.38, nu, nv, lambda u, v: F(g, "cookie", col))
    put(b, sub, tilt=tilt, yaw=yaw, at=(x, y, z))


def flat_poly(b, pts2, y, fam, facing=-1):
    """Flat polygon in the XZ plane at y (printed label art)."""
    b.face([(px, y, pz) for px, pz in pts2], fam, None, (0, facing, 0))


def food_cereal_box(g="Body", tint="butter", band="coral", lod=0, s=1.0):
    """Family-size box: printed front (colour band for the CRUNCHTIME logo, cereal-hoop bowl illustration, bottom
    stripe), nutrition panel on the +X side. The logo letters are added in Blender (LABELS)."""
    b = MB()
    w, d, h = 1.3 * s, 0.5 * s, 1.9 * s
    cbox(b, -w / 2, -d / 2, 0, w / 2, d / 2, h, 0.03 * s, F(g, "sign", tint), bottom=True)
    if lod:
        return b
    fy = -d / 2 - 0.01
    plate(b, -w / 2 + 0.08, w / 2 - 0.08, 0.3, 1.42, fy, F(g, "sign", "cream"), t=0.02, c=0.01)
    plate(b, -w / 2 + 0.02, w / 2 - 0.02, 1.48, 1.82, fy - 0.005, F(g, "sign", band), t=0.025, c=0.01)
    plate(b, -w / 2 + 0.02, w / 2 - 0.02, 0.08, 0.24, fy, F(g, "sign", "mint"), t=0.02, c=0.01)
    py = fy - 0.03
    bowl = [(0.42 * math.cos(math.pi + math.pi * k / 12), 0.78 + 0.32 * math.sin(math.pi + math.pi * k / 12)) for k in range(13)]
    flat_poly(b, bowl, py, F(g, "sign", "sky"))
    flat_poly(b, [(-0.44, 0.78), (0.44, 0.78), (0.44, 0.84), (-0.44, 0.84)], py - 0.002, F(g, "sign", "white"))
    flat_poly(b, [(-0.4, 0.84), (0.4, 0.84), (0.3, 0.9), (-0.3, 0.9)], py - 0.002, F(g, "sign", "#F7F1E4"))
    for i, (ox, oz, tl) in enumerate(((-0.24, 0.93, 80), (-0.06, 0.96, 95), (0.12, 0.93, 70), (0.28, 0.95, 100),
                                      (-0.14, 1.06, 85), (0.06, 1.08, 90), (0.2, 1.2, 60), (-0.3, 1.25, 110))):
        hoop(b, ox, py - 0.045, oz, 0.07, g, tilt=tl, col="#E9B65A" if i % 3 else "#D9475B")
    rod(b, (0.3, py - 0.02, 0.6), (0.52, py - 0.02, 1.2), 0.025, 4, F(g, "steel"), caps=False)
    sphere(b, 0.27, py - 0.03, 0.55, 0.07, 0.02, 0.1, 8, 4, F(g, "steel"))
    sx = w / 2 + 0.005
    cbox(b, sx, -0.17, 0.3, sx + 0.015, 0.17, 1.32, 0.003, F(g, "sign", "white"), bottom=True)
    cbox(b, sx + 0.01, -0.15, 1.18, sx + 0.025, 0.15, 1.27, 0.003, F(g, "sign", "charcoal"), bottom=True)
    for k in range(8):
        z = 0.42 + k * 0.095
        ln = 0.28 if k % 3 else 0.2
        cbox(b, sx + 0.01, -0.15, z, sx + 0.022, -0.15 + ln, z + 0.025, 0.002, F(g, "sign", "charcoal"), bottom=True)
    cbox(b, -sx - 0.015, -0.2, 0.1, -sx, 0.2, 1.8, 0.003, F(g, "sign", band), bottom=True)
    bx(b, -w / 2 + 0.05, -0.01, h, w / 2 - 0.05, 0.01, h + 0.02, F(g, "sign", band), "+z-y+y")
    return b


def food_cereal_bag(g="Body", tint="sky", lod=0):
    """Cereal bag: crimped seal, printed colour band (logo letters added in Blender), a printed window frame showing
    the hoops inside, bottom stripe."""
    b = MB()
    pillow(b, 0, 0, 0.78, 1.15, 0.5, 1.5, F(g, "plastic", tint), seg=16 if lod == 0 else 8, rings=9 if lod == 0 else 4,
           e=0.4, seed=4, sag=0.0)
    cbox(b, -0.56, -0.07, 1.48, 0.56, 0.07, 1.62, 0.02, F(g, "plastic", tint), bottom=True)
    if lod:
        return b
    for i in range(7):
        x = -0.48 + i * 0.16
        bx(b, x, -0.08, 1.5, x + 0.06, 0.08, 1.6, F(g, "plastic", "white"), "-y+y+z")
    fy = -0.262
    plate(b, -0.44, 0.44, 1.08, 1.34, fy, F(g, "sign", "coral"), t=0.02, c=0.01)
    win = IC.rounded_rect(-0.32, 0.32, 0.36, 0.96, 0.1, 3)
    flat_poly(b, [(x, z) for x, z in win], fy - 0.005, F(g, "cookie", "#E9B65A"))
    outer = IC.rounded_rect(-0.38, 0.38, 0.3, 1.02, 0.13, 3)
    for i in range(len(outer)):
        a0, a1 = outer[i], outer[(i + 1) % len(outer)]
        c0, c1 = win[i], win[(i + 1) % len(win)]
        b.face([(a0[0], fy - 0.006, a0[1]), (a1[0], fy - 0.006, a1[1]), (c1[0], fy - 0.006, c1[1]), (c0[0], fy - 0.006, c0[1])],
               F(g, "sign", "white"), None, (0, -1, 0))
    rng = random.Random(8)
    for k in range(9):
        hoop(b, rng.uniform(-0.24, 0.24), fy - 0.03, rng.uniform(0.44, 0.88), 0.065, g, tilt=rng.uniform(60, 110),
             yaw=rng.uniform(-30, 30), col="#E9B65A" if k % 4 else "#D9475B")
    plate(b, -0.46, 0.46, 0.12, 0.22, fy + 0.01, F(g, "sign", "mint"), t=0.02, c=0.01)
    return b


def food_cereal_crate(g="Body", lod=0):
    """Slatted crate of mini cereal boxes: oak slats on slim corner posts, thin steel corner brackets, nail heads."""
    b, rng = MB(), random.Random(77)
    X, Y, Z = 1.1, 0.75, 1.2
    oak, post, steel, nail = F(g, "oak_planks"), F(g, "oak"), F(g, "steel"), F(g, "iron")
    t = 0.12
    for (px, py) in ((-X, -Y), (X - t, -Y), (-X, Y - t), (X - t, Y - t)):
        cbox(b, px, py, 0, px + t, py + t, Z, 0.02, post)
    for k, (z0, z1) in enumerate(((0.06, 0.38), (0.46, 0.78), (0.86, 1.18))):
        for y0 in (-Y - 0.04, Y - 0.02):
            cbox(b, -X + 0.02, y0, z0, X - 0.02, y0 + 0.06, z1, 0.015, oak, bottom=True)
        for x0 in (-X - 0.04, X - 0.02):
            cbox(b, x0, -Y + 0.02, z0, x0 + 0.06, Y - 0.02, z1, 0.015, oak, bottom=True)
        if lod == 0:
            zc = (z0 + z1) / 2
            for x in (-X + 0.06, X - 0.06):
                for y in (-Y - 0.05, Y + 0.05):
                    H.octa(b, x, y, zc, 0.025, 0.012 if y < 0 else 0.012, 0.025, nail)
            for y in (-Y + 0.06, Y - 0.06):
                for x in (-X - 0.05, X + 0.05):
                    H.octa(b, x, y, zc, 0.012, 0.025, 0.025, nail)
    bx(b, -X + 0.1, -Y + 0.1, 0.0, X - 0.1, Y - 0.1, 0.08, F(g, "oak_planks"), "+z-z")
    if lod == 0:
        L, wd, th = 0.28, 0.16, 0.018
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx, cy = sx * (X + 0.045), sy * (Y + 0.045)
                for z0 in (0.04, Z - 0.04 - wd):
                    xa, xb = sorted((cx, cx - sx * L))
                    ya, yb = sorted((cy, cy - sy * L))
                    bx(b, xa, cy - th / 2, z0, xb, cy + th / 2, z0 + wd, steel, "-y+y+z-z-x+x")
                    bx(b, cx - th / 2, ya, z0, cx + th / 2, yb, z0 + wd, steel, "-x+x+z-z-y+y")
                    for f in (0.35, 0.75):
                        H.octa(b, cx - sx * L * f, cy + sy * 0.012, z0 + wd / 2, 0.022, 0.012, 0.022, nail)
                        H.octa(b, cx + sx * 0.012, cy - sy * L * f, z0 + wd / 2, 0.012, 0.022, 0.022, nail)
    tints = ["butter", "coral", "sky", "mint", "lilac", "orange"]
    for i in range(6):
        x = -0.62 + (i % 3) * 0.62
        y = -0.24 if i < 3 else 0.24
        box = food_cereal_box(g, tints[i], "cream", lod=1, s=0.42)
        put(b, box, yaw=rng.uniform(-6, 6), at=(x, y, 0.1))
    return b


LOOT = [  # id, builder, shop, note
    ("dh_loot_donut_glazed", lambda: food_donut("glazed", seed=1), "donuts", "honey-glazed ring donut, glaze drips"),
    ("dh_loot_donut_sprinkle", lambda: food_donut("sprinkle", seed=2), "donuts", "pink frosting + rainbow sprinkles"),
    ("dh_loot_donut_filled", lambda: food_donut("filled", seed=3), "donuts", "powdered jam-filled donut"),
    ("dh_loot_icecream_tub", lambda: food_tub(), "creamery", "strawberry pint tub"),
    ("dh_loot_icecream_cone", lambda: food_cone(), "creamery", "two-scoop waffle cone"),
    ("dh_loot_icecream_sundae", lambda: food_sundae(), "creamery", "three-scoop sundae, whipped cream, cherry"),
    ("dh_loot_cereal_box", lambda: food_cereal_box(), "cereal", "Crunchtime cereal box (printed label art)"),
    ("dh_loot_cereal_bag", lambda: food_cereal_bag(), "cereal", "Crunchtime cereal bag with printed window"),
    ("dh_loot_cereal_crate", lambda: food_cereal_crate(), "cereal", "slatted crate of mini cereal boxes (crate-type pickup)"),
]
# logo lettering (Blender text -> flat mesh), front faces -Y: mesh, text, centre (Blender), width, tint
LABELS = [("dh_loot_cereal_box", "CRUNCHTIME", (0.0, -0.283, 1.65), 1.1, "cream"),
          ("dh_loot_cereal_bag", "CRUNCHTIME", (0.0, -0.287, 1.21), 0.8, "cream")]


# =============================================================== furniture / fit-out helpers (local: front -Y, bottom z 0)
def counter(g, L, D, h, body, accent, top_src="marble", top_tint=None, flutes=True):
    b = MB()
    cbox(b, -L / 2 + 0.2, -D / 2 + 0.2, 0, L / 2 - 0.2, D / 2 - 0.2, 0.45, 0.03, F(g, "iron"))
    cbox(b, -L / 2, -D / 2, 0.45, L / 2, D / 2, h - 0.3, 0.06, F(g, "paint_wood", body), bottom=True)
    cbox(b, -L / 2 - 0.2, -D / 2 - 0.25, h - 0.3, L / 2 + 0.2, D / 2 + 0.1, h, 0.06, F(g, top_src, top_tint), bottom=True)
    if flutes:
        n = max(2, int(L / 1.8))
        for i in range(n):
            xc = -L / 2 + (i + 0.5) * L / n
            cbox(b, xc - 0.3, -D / 2 - 0.12, 0.85, xc + 0.3, -D / 2, h - 0.85, 0.06, F(g, "paint_wood", accent), bottom=True)
    cbox(b, -L / 2, -D / 2 - 0.08, h - 0.72, L / 2, -D / 2, h - 0.6, 0.02, F(g, "brass"), bottom=True)
    return b


def glass_case(g, gg, L, D, base, items_fn, h0=2.6, h1=4.6):
    """Bakery-style display case: painted base, steel deck + glass tray, curved-front glass (group gg, unbaked)."""
    b = MB()
    y0, y1 = -D / 2, D / 2
    cbox(b, -L / 2 + 0.2, y0 + 0.2, 0, L / 2 - 0.2, y1 - 0.2, 0.4, 0.03, F(g, "iron"))
    cbox(b, -L / 2, y0, 0.4, L / 2, y1, h0, 0.06, F(g, "paint_wood", base), bottom=True)
    n = max(2, int(L / 3.2))
    for i in range(n):
        xc = -L / 2 + (i + 0.5) * L / n
        w = L / n / 2 - 0.35
        cbox(b, xc - w, y0 - 0.1, 0.8, xc + w, y0, h0 - 0.4, 0.05, F(g, "paint_wood", "cream"), bottom=True)
    cbox(b, -L / 2, y0 - 0.1, 0.4, L / 2, y1, 0.55, 0.02, F(g, "brass"), bottom=True)
    cbox(b, -L / 2, y0, h0, L / 2, y1, h0 + 0.12, 0.03, F(g, "steel"), bottom=True)
    gy0, gy1, ty = y0 + 0.25, y0 + 1.0, y1 - 0.5
    for x in (-L / 2 + 0.12, L / 2 - 0.12):
        rod(b, (x, gy0, h0 + 0.1), (x, gy1, h1), 0.08, 6, F(g, "steel"))
        rod(b, (x, ty, h0 + 0.1), (x, ty, h1), 0.08, 6, F(g, "steel"))
    rod(b, (-L / 2, gy1, h1), (L / 2, gy1, h1), 0.07, 6, F(g, "steel"))
    rod(b, (-L / 2, ty, h1), (L / 2, ty, h1), 0.07, 6, F(g, "steel"))
    cbox(b, -L / 2 + 0.25, y0 + 0.7, h0 + 0.95, L / 2 - 0.25, ty, h0 + 1.02, 0.01, F(g, "steel"), bottom=True)
    glass = GLOW("#DDEEF2", gg)
    for pts, want in (([(-L / 2, gy0, h0 + 0.12), (L / 2, gy0, h0 + 0.12), (L / 2, gy1, h1), (-L / 2, gy1, h1)], (0, -1, 0.5)),
                      ([(-L / 2, gy1, h1), (L / 2, gy1, h1), (L / 2, ty, h1), (-L / 2, ty, h1)], (0, 0, 1))):
        b.face(pts, glass, None, want)
        b.face(pts[::-1], glass, None, tuple(-w for w in want))
    for x, sg in ((-L / 2, -1), (L / 2, 1)):
        pts = [(x, gy0, h0 + 0.12), (x, ty, h0 + 0.12), (x, ty, h1), (x, gy1, h1)]
        b.face(pts, glass, None, (sg, 0, 0))
        b.face(pts[::-1], glass, None, (-sg, 0, 0))
    k = 0
    for z, yy in ((h0 + 0.12, y0 + 1.0), (h0 + 1.02, y0 + 1.5)):
        x = -L / 2 + 0.9
        while x < L / 2 - 0.6:
            items_fn(b, x, yy, z, k)
            x += 1.35
            k += 1
    return b


def shelf_unit(g, L, D, h, levels, src="oak", tint=None, post="steel", items_fn=None):
    b = MB()
    for x in (-L / 2, L / 2 - 0.2):
        for y in (-D / 2, D / 2 - 0.2):
            cbox(b, x, y, 0, x + 0.2, y + 0.2, h, 0.03, F(g, post))
    for z in levels:
        cbox(b, -L / 2, -D / 2, z - 0.12, L / 2, D / 2, z, 0.03, F(g, src, tint), bottom=True)
    cbox(b, -L / 2, D / 2 - 0.08, levels[0], L / 2, D / 2, h, 0.01, F(g, src, tint), bottom=True)
    if items_fn:
        for li, z in enumerate(levels[:-1] if len(levels) > 1 else levels):
            items_fn(b, z, li)
    return b


def cafe_table(g, top_tint="white", stool_tint="pink", stools=2):
    b = MB()
    cyl(b, 0, 0, 0, 0.12, 0.8, 12, F(g, "iron"), bevel=0.04)
    cyl(b, 0, 0, 0.12, 2.9, 0.12, 8, F(g, "steel"))
    cyl(b, 0, 0, 2.9, 3.1, 1.45, 18, F(g, "marble", top_tint), bevel=0.05)
    for i in range(stools):
        a = math.pi * (0.25 + 2.0 * i / stools)
        sx, sy = 2.3 * math.cos(a), 2.3 * math.sin(a)
        cyl(b, sx, sy, 0, 0.1, 0.5, 10, F(g, "iron"))
        cyl(b, sx, sy, 0.1, 1.9, 0.09, 6, F(g, "steel"))
        cyl(b, sx, sy, 1.9, 2.3, 0.72, 14, F(g, "plastic", stool_tint), bevel=0.12)
        lathe(b, sx, sy, [(0.8, 0.55), (0.86, 0.55)], 10, F(g, "steel"), cap=False)
    return b


def pendant(b, g, x, y, ceil, drop=3.0, tint="mint", r=0.9):
    z = ceil - drop
    rod(b, (x, y, ceil), (x, y, z + 0.6), 0.04, 4, F(g, "iron"), caps=False)
    cyl(b, x, y, ceil - 0.1, ceil, 0.3, 8, F(g, "brass"))
    lathe(b, x, y, [(z, r), (z + 0.25, r * 0.92), (z + 0.55, r * 0.45), (z + 0.7, 0.15)], 12, F(g, "enamel", tint), cap=True)
    sphere(b, x, y, z + 0.05, 0.28, 0.28, 0.22, 8, 4, GLOW("#FFE6B0"))


def menu_board(b, g, x0, x1, z0, z1, y, plates, text, facing=-1, frame="walnut"):
    """Wall board on a wall plane at y (facing -Y by default): frame + chalk face; registers a SurfaceGui plate."""
    s = -1 if facing < 0 else 1
    ya, yb = sorted((y, y + s * 0.25))
    cbox(b, x0, ya, z0, x1, yb, z1, 0.05, F(g, frame), bottom=True)
    yc0, yc1 = sorted((y + s * 0.25, y + s * 0.3))
    cbox(b, x0 + 0.3, yc0, z0 + 0.3, x1 - 0.3, yc1, z1 - 0.3, 0.01, F(g, "chalk"), bottom=True)
    plates.append(dict(centre=((x0 + x1) / 2, y + s * 0.32, (z0 + z1) / 2), size=(x1 - x0 - 0.6, z1 - z0 - 0.6),
                       normal=(0, s, 0), text=text))


def pastry_box(b, g, x, y, z, tint="pink", w=1.4, d=1.4, h=0.7, lid=True):
    cbox(b, x - w / 2, y - d / 2, z, x + w / 2, y + d / 2, z + h, 0.03, F(g, "paper", tint), bottom=True)
    if lid:
        bx(b, x - 0.08, y - d / 2 - 0.01, z, x + 0.08, y + d / 2 + 0.01, z + h + 0.02, F(g, "paper", "gold"), "-y+y+z")


def stack_boxes(b, g, x, y, z, n, rng, tints, w=2.4, d=2.0, h=1.5):
    for i in range(n):
        dx, dy = rng.uniform(-0.25, 0.25), rng.uniform(-0.2, 0.2)
        ww = w * rng.uniform(0.8, 1.0)
        cbox(b, x - ww / 2 + dx, y - d / 2 + dy, z + i * h, x + ww / 2 + dx, y + d / 2 + dy, z + (i + 1) * h - 0.02, 0.06,
             F(g, "paper", rng.choice(tints)), bottom=True)
        bx(b, x - ww / 2 + dx - 0.01, y - 0.15 + dy, z + (i + 1) * h - 0.04, x + ww / 2 + dx + 0.01, y + 0.15 + dy,
           z + (i + 1) * h, F(g, "paper", "#C9B79A"), "+z-x+x")


def pallet(b, g, x, y, z, w=3.6, d=3.4, yaw_x=True, top=True):
    for k in (-1, 0, 1):
        yy = y + k * (d / 2 - 0.3)
        bx(b, x - w / 2, yy - 0.25, z, x + w / 2, yy + 0.25, z + 0.35, F(g, "oak"), "-x+x-y+y")
    bx(b, x - w / 2, y - d / 2, z + 0.35, x + w / 2, y + d / 2, z + 0.5, F(g, "oak_planks"), "-x+x-y+y+z" if top else "-x+x-y+y")


def wrapped_stack(b, g, x, y, z, w, d, h, tint, band):
    cbox(b, x - w / 2, y - d / 2, z, x + w / 2, y + d / 2, z + h, 0.12, F(g, "plastic", tint), bottom=False)
    for zz in (z + h * 0.35, z + h * 0.7):
        bx(b, x - w / 2 - 0.02, y - d / 2 - 0.02, zz, x + w / 2 + 0.02, y + d / 2 + 0.02, zz + 0.25, F(g, "plastic", band),
           "-x+x-y+y")


def ceiling_light(b, g, x, y, ceil, L=6.0):
    cbox(b, x - L / 2, y - 0.6, ceil - 0.35, x + L / 2, y + 0.6, ceil, 0.05, F(g, "enamel", "white"), bottom=True)
    bx(b, x - L / 2 + 0.3, y - 0.4, ceil - 0.37, x + L / 2 - 0.3, y + 0.4, ceil - 0.35, GLOW("#FFF4DC"), "-z")


# =============================================================== shell (architecture on the shared tiling maps)
def free_spans(u0, u1, holes, z):
    spans, cur = [], u0
    for ha, hb, za, zb in sorted(holes):
        if za <= z <= zb and hb > cur and ha < u1:
            if ha > cur + 0.05:
                spans.append((cur, min(ha, u1)))
            cur = max(cur, hb)
    if u1 > cur + 0.05:
        spans.append((cur, u1))
    return spans


def lined(b, u0, u1, y, facing, holes, h, fam, wains, z0=0.0, wh=4.0, lod=0, base=True):
    """Interior wall face on plane y (local), u0..u1, with holes; optional tiled wainscot, chair rail and baseboard."""
    hl = [hh for hh in holes if hh[1] > u0 and hh[0] < u1]
    if wains:
        K.wall_holes(b, u0, u1, z0, z0 + wh, hl, wains, y, facing)
        K.wall_holes(b, u0, u1, z0 + wh, z0 + h, hl, fam, y, facing)
    else:
        K.wall_holes(b, u0, u1, z0, z0 + h, hl, fam, y, facing)
    if lod:
        return
    d = 0.14 * facing
    yy = sorted((y, y + d))
    tok = "+y" if facing > 0 else "-y"
    if base:
        for a, c in free_spans(u0, u1, hl, z0 + 0.3):
            b.box(a, yy[0], z0, c, yy[1], z0 + 0.6, WOOD, tok + "+z-x+x")
    if wains:
        for a, c in free_spans(u0, u1, hl, z0 + wh):
            b.box(a, yy[0], z0 + wh - 0.1, c, yy[1], z0 + wh + 0.2, WOOD, tok + "+z-z-x+x")


def casing(b, ua, ub, zb, y, facing, fam=WOOD, w=0.45, d=0.18):
    yy = sorted((y, y + d * facing))
    tok = "+y" if facing > 0 else "-y"
    b.box(ua - w, yy[0], 0, ua, yy[1], zb + w, fam, tok + "-x+x+z")
    b.box(ub, yy[0], 0, ub + w, yy[1], zb + w, fam, tok + "-x+x+z")
    b.box(ua, yy[0], zb, ub, yy[1], zb + w, fam, tok + "+z-z")


def leaf_open(b, ua, ub, y, zb, lod, left=True, right=True):
    """Two 4-wide door leaves pinned open flat against the inner face (plane y, room = +y)."""
    w = (ub - ua) / 2.0
    if left:
        sub = MB()
        K.p_door_leaf(sub, w=w, h=zb, t=0.25, lod=lod)
        b.add(sub, (ua, y + 0.31, 0.0), (-1.0, 0.0), (0.0, -1.0))
    if right:
        sub = MB()
        K.p_door_leaf(sub, w=w, h=zb, t=0.25, lod=lod)
        b.add(sub, (ub, y + 0.06, 0.0), (1.0, 0.0), (0.0, 1.0))


def window_bay(b, ua, ub, za, zb, lod, inner=True):
    gy = 0.75
    b.rect_y(gy, ua, ub, za, zb, -1, GLASS_SHOP, "fit")
    K.frame_ring(b, ua, ub, za, zb, gy - 0.2, 0.2, 0.3, BRONZE)
    if lod == 0:
        n = max(1, int((ub - ua) / 4.5))
        for k in range(1, n + 1):
            xc = ua + (ub - ua) * k / (n + 1)
            b.box(xc - 0.1, gy - 0.16, za, xc + 0.1, gy, zb, BRONZE, "-y-x+x")
        b.box(ua, gy - 0.16, zb - 2.2, ub, gy, zb - 2.0, BRONZE, "-y+z-z")
    b.box(ua - 0.4, -0.45, za - 0.35, ub + 0.4, 0.0, za, PLASTER, "-y+z-z-x+x")
    if inner and lod == 0:
        b.box(ua - 0.2, WT, za - 0.2, ub + 0.2, WT + 0.35, za, PLASTER, "+y+z-x+x")


def door_surround(b, ua, ub, zb, lod, canopy=True, big=True):
    for e, dz in (((0.6, 0.35), (1.3, 0.75)) if big else ((0.5, 0.3),)):
        b.box(ua - e, -dz, 0.0, ua - e + 0.65, 0.0, zb + e, PLASTER, "-y-x+x+z")
        b.box(ub + e - 0.65, -dz, 0.0, ub + e, 0.0, zb + e, PLASTER, "-y-x+x+z")
        b.box(ua - e, -dz, zb + e - 0.65, ub + e, 0.0, zb + e, PLASTER, "-y+z-z")
    b.rect_z(0.03, ua, ub, -1.4, WT, 1, TERRAZZO)
    if canopy:
        b.box(ua - 2.0, -3.2, zb + 1.5, ub + 2.0, 0.0, zb + 2.2, PLASTER, "-x+x-y+z-z")
        if lod == 0:
            b.box(ua - 2.05, -3.3, zb + 1.65, ub + 2.05, -3.2, zb + 2.05, GOLD, "-y-x+x")
            for x in (ua - 1.6, ub + 1.6):
                b.box(x - 0.06, -3.0, zb + 2.2, x + 0.06, -2.9, zb + 4.6, IRON, "-y-x+x")


def sign(b, plates, x0, x1, z0, z1, lod, text, depth=0.45, y0=0.0):
    IC.sign_board(b, x0, x1, z0, z1, lod, depth=depth, y0=y0)
    if lod == 0:
        plates.append(dict(u=(x0 + x1) / 2, y=y0 - depth - 0.01, z=(z0 + z1) / 2, size=(x1 - x0, z1 - z0), text=text))


def roll_detail(b, ua, ub, zb, lod):
    for x in (ua - 0.5, ub):
        b.box(x, -0.4, 0.0, x + 0.5, 0.0, zb + 0.8, IRON, "-y-x+x+z")
    b.box(ua - 0.5, -0.6, zb, ub + 0.5, 0.0, zb + 0.8, IRON, "-y+z-z-x+x")


def edge_frames(poly):
    E = IC.edges(poly)
    inner = IC.offset_poly(poly, -WT)
    n = len(poly)
    out = []
    for i, (p, q, L, a, on) in enumerate(E):
        def loc(pt):
            return (pt[0] - p[0]) * a[0] + (pt[1] - p[1]) * a[1]
        out.append(dict(p=p, L=L, a=a, on=on, inn=(-on[0], -on[1]), ua=loc(inner[i]), ub=loc(inner[(i + 1) % n])))
    return out


def to_world(e, u, y, z=0.0):
    return (e["p"][0] + u * e["a"][0] + y * e["inn"][0], e["p"][1] + u * e["a"][1] + y * e["inn"][1], z)


def build_shell(sp, lod):
    """Facades + interior of one shop. Returns (mb, plates, collision boxes) (plates / boxes only for lod 0)."""
    mb, plates, boxes = MB(), [], []
    poly, wall = sp["poly"], sp["wall"]
    frames = edge_frames(poly)
    ceil = sp["ceil"]
    for i, e in enumerate(frames):
        ops = sp["edges"].get(i, [])
        holes = [(o[1], o[2], o[3], o[4]) for o in ops]
        sub, lp = MB(), []
        L = e["L"]
        base = sp.get("base")
        if lod > 0:
            sub.rect_y(0, 0, L, 0, GZ, -1, wall)
            if base:
                sub.rect_y(-0.02, 0, L, 0, base[1], -1, base[0])
            for k, ua, ub, za, zb, *_ in ops:
                fam = GLASS_SHOP if k == "win" else (IRON if k == "roll" else WOOD)
                sub.rect_y(-0.05, ua, ub, za, zb, -1, fam, "fit")
        else:
            if base:
                K.wall_holes(sub, 0, L, 0, base[1], holes, base[0])
                K.wall_holes(sub, 0, L, base[1], GZ, holes, wall)
                for a, c in free_spans(0, L, holes, base[1] - 0.1):
                    sub.box(a, -0.3, base[1], c, 0, base[1] + 0.4, PLASTER, "-y+z-z-x+x")
            else:
                K.wall_holes(sub, 0, L, 0, GZ, holes, wall)
            if sp.get("inner", True):
                lined(sub, e["ua"], e["ub"], WT, 1, holes, ceil, sp["inner_fam"], sp.get("wains"))
            for k, ua, ub, za, zb, *opt in ops:
                o = opt[0] if opt else {}
                K.reveal(sub, ua, ub, za, zb, 0.0, WT, IRON if k == "roll" else PLASTER, sill=za > 0.05)
                if k == "win":
                    window_bay(sub, ua, ub, za, zb, lod)
                    if o.get("awning"):
                        aw = MB()
                        K.p_awning(aw, w=ub - ua + 0.8, depth=3.0, top=2.6, drop=1.8,
                                   stripe=T("awning_" + o["awning"]), lod=lod)
                        sub.add(aw, (ua - 0.4, 0.0, zb - 1.9))
                elif k in ("door", "exit"):
                    door_surround(sub, ua, ub, zb, lod, canopy=(k == "door"), big=(k == "door"))
                    casing(sub, ua, ub, zb, WT, 1)
                    if o.get("leaves"):
                        leaf_open(sub, ua, ub, WT, zb, lod)
                    if k == "door":
                        sign(sub, lp, ua - 1.0, ub + 1.0, zb + 2.2, zb + 3.6, lod, o.get("text", ""), depth=0.3, y0=-2.6)
                    else:
                        sign(sub, lp, ua + 1.0, ub - 1.0, zb + 0.9, zb + 2.0, lod, o.get("text", "EXIT"), depth=0.25)
                elif k == "roll":
                    roll_detail(sub, ua, ub, zb, lod)
            for a, c in (free_spans(0, L, holes, 0.5) if not base else []):
                a2 = a - (0.3 if a < 0.05 else 0.0)
                c2 = c + (0.3 if c > L - 0.05 else 0.0)
                sub.box(a2, -0.3, 0, c2, 0, 1.2, PLASTER, "-y+z-x+x")
        for (x0, x1, z0, z1, text) in sp.get("signs", {}).get(i, []):
            sign(sub, lp, x0, x1, z0, z1, lod, text)
        mb.add(sub, (e["p"][0], e["p"][1], 0.0), e["a"], e["inn"])
        for pl in lp:
            c = to_world(e, pl["u"], pl["y"], pl["z"])
            plates.append(dict(centre=c, size=pl["size"], normal=(e["on"][0], e["on"][1], 0.0), text=pl["text"]))
        if lod == 0:
            yaw = math.degrees(math.atan2(e["a"][1], e["a"][0]))
            for a, c in free_spans(0, L, holes, 1.0):
                boxes.append(wall_box("Wall%d_%d" % (i, len(boxes)), e, a, c, 0.0, WT, 0.0, TOP + IC.CAP, yaw))
            for k, ua, ub, za, zb, *_ in ops:
                if za < 0.05:
                    boxes.append(wall_box("Lintel%d_%d" % (i, len(boxes)), e, ua, ub, 0.0, WT, zb, TOP + IC.CAP, yaw))
    IC.belt(mb, poly, GZ + 0.8)
    del IC.TIERS[:]
    IC.tier(mb, poly, GZ, TOP, sp.get("wall_up", wall), lod, sp.get("upper", "punch"), nfl=1, collide=False)
    for f in sp.get("exterior_extra", []):
        f(mb, lod)
    if sp.get("roof_clutter"):
        IC.roof_clutter(mb, lod, sp["roof_clutter"], TOP)
    if lod == 0:
        inner = IC.offset_poly(poly, -WT)
        mb.face([(x, y, ceil) for x, y in inner], "CeilingInt", None, (0, 0, -1))
        mb.face([(x, y, 0.02) for x, y in inner], sp["floor"], None, (0, 0, 1))
        for pt in sp.get("parts", []):
            partition(mb, boxes, *pt)
        for f in sp.get("extra_shell", []):
            f(mb, boxes, plates)
        xs, ys = [p[0] for p in inner], [p[1] for p in inner]
        boxes.append(("Roof", min(xs), min(ys), TOP - 0.6, max(xs), max(ys), TOP, 0.0))
        boxes.append(("Floor", min(xs), min(ys), -1.0, max(xs), max(ys), 0.0, 0.0))
    return mb, plates, boxes


def wall_box(name, e, u0, u1, y0, y1, z0, z1, yaw):
    cu, cy = (u0 + u1) / 2, (y0 + y1) / 2
    c = to_world(e, cu, cy)
    hl, hw = (u1 - u0) / 2, (y1 - y0) / 2
    return (name, c[0] - hl, c[1] - hw, z0, c[0] + hl, c[1] + hw, z1, yaw)


def partition(mb, boxes, name, axis, c, a0, a1, holes, famA, famB, wA=None, wB=None, t=1.0, h=None, z0=0.0, top=False,
              ceil=13.0):
    """Interior wall. axis 'x': runs along X at y = c, side A = -Y face. axis 'y': runs along Y at x = c, side A = +X face.
    holes = [(kind, w0, w1, zb)] in world coordinates along the axis (kind door | key | win)."""
    h = ceil - z0 if h is None else h
    L = a1 - a0
    sub = MB()
    hl = []
    for kind, w0, w1, zb, *za in holes:
        zlo = za[0] if za else z0
        hl.append((w0 - a0, w1 - a0, zlo, zb))
    lined(sub, 0, L, 0.0, -1, hl, h, famA, wA, z0=z0)
    lined(sub, 0, L, t, 1, hl, h, famB, wB, z0=z0)
    for (kind, *_), (ua, ub, za, zb) in zip(holes, hl):
        K.reveal(sub, ua, ub, za, zb, 0.0, t, PLASTER, sill=za > z0 + 0.05)
        if kind == "win":
            sub.rect_y(t / 2, ua, ub, za, zb, -1, GLASS_SHOP, "fit")
            sub.rect_y(t / 2 + 0.01, ua, ub, za, zb, 1, GLASS_SHOP, "fit")
            K.frame_ring(sub, ua, ub, za, zb, -0.1, 0.1, 0.25, BRONZE)
        else:
            fam = GOLD if kind == "key" else WOOD
            for y, f in ((0.0, -1), (t, 1)):
                sub2 = MB()
                casing(sub2, ua, ub, zb - z0, y, f, fam=fam)
                sub.add(sub2, (0.0, 0.0, z0))
    sub.rect_x(0, 0, t, z0, z0 + h, -1, PLASTER)
    sub.rect_x(L, 0, t, z0, z0 + h, 1, PLASTER)
    if top:
        sub.rect_z(z0 + h, 0, L, 0, t, 1, PLASTER)
    if axis == "x":
        o, a, inn = (a0, c - t / 2, 0.0), (1.0, 0.0), (0.0, 1.0)
    else:
        o, a, inn = (c + t / 2, a0, 0.0), (0.0, 1.0), (-1.0, 0.0)
    mb.add(sub, o, a, inn)
    e = dict(p=(o[0], o[1]), a=a, inn=inn)
    yaw = 0.0 if axis == "x" else 90.0
    for ua, ub in free_spans(0, L, hl, z0 + 1.0):
        boxes.append(wall_box(name + "_%d" % len(boxes), e, ua, ub, 0.0, t, z0, z0 + h, yaw))
    for ua, ub, za, zb in hl:
        if za <= z0 + 0.05 and zb < z0 + h - 0.2:
            boxes.append(wall_box(name + "L_%d" % len(boxes), e, ua, ub, 0.0, t, zb, z0 + h, yaw))


# =============================================================== SHOP 1: Sprinkle Ring Donuts (60 x 50 corner shop)
DONUT_POLY = [(-19.0, -24.0), (29.0, -24.0), (29.0, 24.0), (-29.0, 24.0), (-29.0, -14.0)]
DONUT = dict(
    id="donuts", lot="heist_lot_donuts", display="Sprinkle Ring Donuts", lot_size=(60, 50), tier="1.5",
    poly=DONUT_POLY, wall=PINK, ceil=13.0, inner_fam=PLASTER, wains=TILE, floor="FloorTile",
    edges={0: [("win", 3.0, 15.0, 1.6, 10.4, dict(awning="coral")), ("win", 19.0, 31.0, 1.6, 10.4, dict(awning="coral")),
               ("win", 35.0, 45.0, 1.6, 10.4, dict(awning="mint"))],
           4: [("door", 3.07, 11.07, 0.0, 10.0, dict(leaves=False, text="SPRINKLE RING DONUTS"))],
           1: [("win", 6.0, 16.0, 1.6, 10.4, dict())],
           2: [("exit", 7.0, 15.0, 0.0, 10.0, dict(text="DELIVERIES"))],
           3: [("win", 24.0, 34.0, 1.6, 10.4, dict())]},
    signs={0: [(1.0, 47.0, 11.6, 13.8, "SPRINKLE RING DONUTS")], 3: [(20.0, 37.0, 11.6, 13.8, "FRESH HOT DONUTS")]},
    upper="punch", roof_clutter=[(16.0, 14.0), (8.0, 18.0), (21.0, 6.0)],
    parts=[("P1", "x", 3.0, -27.5, 27.5, [("door", 2.0, 10.0, 10.0), ("door", -24.0, -16.0, 10.0)], PLASTER, PLASTER,
            TILE, TILE),
           ("P2", "y", -12.0, 3.5, 22.5, [("door", 4.5, 10.5, 9.0)], PLASTER, PLASTER, TILE, None),
           ("P3", "x", 12.0, -27.5, -12.5, [("key", -22.2, -15.8, 8.4)], PLASTER, PLASTER, None, None)],
)


def donut_fitout():
    g_c, g_k, g_s, g_t, g_d, g_r = "Counter", "Kitchen", "Store", "Seating", "Decor", "RoofSign"
    b, rng, plates = MB(), random.Random(101), []

    def case_items(bb, x, y, z, k):
        kind = ["glazed", "sprinkle", "choc", "filled"][k % 4]
        bx(bb, x - 0.6, y - 0.6, z, x + 0.6, y + 0.6, z + 0.05, F(g_c, "paper", "white"), "+z-x+x-y+y")
        addg(bb, food_donut(kind, lod=1, seed=k, s=0.9), g_c, yaw=k * 37, at=(x, y, z + 0.05))
    for x0 in (-6.0, 4.0):
        put(b, glass_case(g_c, "Glass", 10.0, 4.0, "pink", case_items), at=(x0 + 5.0, -4.5, 0.0))
    reg = counter(g_c, 6.0, 4.0, 3.6, "cream", "pink")
    put(b, reg, at=(17.0, -4.5, 0.0))
    for i, (x, t) in enumerate(((15.4, "pink"), (15.6, "mint"), (15.5, "pink"))):
        pastry_box(b, g_c, x, -4.2, 3.6 + i * 0.72, t)
    cyl(b, 18.6, -5.0, 3.6, 3.7, 0.4, 10, F(g_c, "brass"))
    sphere(b, 18.6, -5.0, 3.7, 0.32, 0.32, 0.3, 10, 5, F(g_c, "brass"), z_min=3.7)
    # back shelves on the P1 wall (worker side)
    for xc, L in ((-5.0, 12.0), (18.5, 15.0)):
        def items(bb, z, li, xc=xc, L=L):
            x = -L / 2 + 1.0
            while x < L / 2 - 0.8:
                if (int((x + xc) * 3) + li) % 2 == 0:
                    pastry_box(bb, g_c, x, 0.0, z, rng.choice(["pink", "mint", "cream"]))
                else:
                    bx(bb, x - 0.7, -0.55, z, x + 0.7, 0.55, z + 0.08, F(g_c, "steel"), "+z-x+x-y+y")
                    for dx in (-0.35, 0.35):
                        addg(bb, food_donut(rng.choice(["glazed", "sprinkle", "choc"]), lod=1, seed=int(x * 10) + li,
                                            s=0.62), g_c, at=(x + dx, 0.0, z + 0.08))
                x += 1.7
        put(b, shelf_unit(g_c, L, 1.7, 8.2, [1.2, 3.2, 5.2, 8.2], "oak", None, "brass", items), at=(xc, 1.65, 0))
    menu_board(b, g_c, -10.0, 0.0, 9.0, 12.0, 2.45, plates, "MENU: GLAZED / SPRINKLE / FILLED")
    menu_board(b, g_c, 12.0, 25.0, 9.0, 12.0, 2.45, plates, "TODAY'S DOZEN")
    for x in (-1.0, 9.0, 17.0):
        pendant(b, g_d, x, -4.5, 13.0, drop=3.2, tint="mint")
    # donut tower (merchandising stand) near the entrance
    cyl(b, -6.0, -15.0, 0, 1.0, 1.8, 16, F(g_t, "paint_wood", "pink"), bevel=0.08)
    cyl(b, -6.0, -15.0, 1.0, 4.4, 0.18, 8, F(g_t, "brass"))
    for zt, rt, n in ((1.6, 1.6, 7), (2.8, 1.2, 5), (4.0, 0.8, 3)):
        cyl(b, -6.0, -15.0, zt - 0.1, zt, rt, 16, F(g_t, "marble"), bevel=0.03)
        for k in range(n):
            a = 2 * math.pi * k / n
            addg(b, food_donut(["sprinkle", "glazed", "choc"][k % 3], lod=1, seed=k + n, s=0.85), g_t,
                 at=(-6.0 + (rt - 0.5) * math.cos(a), -15.0 + (rt - 0.5) * math.sin(a), zt))
    for x, y in ((-23.5, -3.5), (-23.5, -10.0), (-17.0, -3.5)):
        put(b, cafe_table(g_t, "white", "pink" if x < -20 else "mint"), at=(x, y, 0))
    bx(b, -24.5, -18.5, 0.0, -18.5, -15.5, 0.06, F(g_d, "rubber"), "+z-x+x-y+y")
    # kitchen: fryer + glaze waterfall along the E wall
    cbox(b, 23.0, 6.0, 0, 27.3, 20.0, 3.2, 0.08, F(g_k, "steel"), bottom=False)
    for y in (7.0, 10.5, 14.0, 17.5):
        cbox(b, 22.88, y, 0.6, 23.0, y + 2.8, 2.6, 0.03, F(g_k, "steel"), bottom=True)
        rod(b, (22.85, y + 0.6, 2.3), (22.85, y + 2.2, 2.3), 0.06, 6, F(g_k, "brass"))
    bx(b, 23.6, 7.0, 3.0, 26.7, 13.0, 3.05, F(g_k, "sugar", "#C98A2E"), "+z")
    for i in range(6):
        addg(b, food_donut("glazed" if i % 2 else "filled", lod=1, seed=40 + i, s=0.8), g_k,
             at=(24.4 + (i % 2) * 1.5, 7.9 + (i // 2) * 1.8, 2.92))
    cbox(b, 23.2, 13.6, 5.1, 27.2, 14.6, 6.0, 0.08, F(g_k, "steel"), bottom=True)
    for pts in ([(23.6, 14.1, 5.15), (26.7, 14.1, 5.15), (26.7, 14.6, 3.3), (23.6, 14.6, 3.3)],):
        b.face(pts, F(g_k, "frosting", "white"), None, (0, -1, 0.3))
        b.face(pts[::-1], F(g_k, "frosting", "white"), None, (0, 1, -0.3))
    for y in (13.3, 18.9):
        rod(b, (23.4, y, 3.4), (26.9, y, 3.4), 0.12, 6, F(g_k, "steel"))
    bx(b, 23.4, 13.3, 3.38, 26.9, 18.9, 3.42, F(g_k, "grille"), "+z")
    for i in range(6):
        addg(b, food_donut("glazed", lod=1, seed=60 + i, s=0.8), g_k, at=(24.3 + (i % 2) * 1.6, 15.2 + (i // 2) * 1.3, 3.42))
    cbox(b, 22.4, 5.5, 9.0, 27.5, 20.5, 11.6, 0.15, F(g_k, "steel"), bottom=True)
    bx(b, 22.8, 6.0, 8.98, 27.0, 20.0, 9.0, GLOW("#FFE2B0"), "-z")
    for y, t in ((8.0, "cherry"), (9.0, "mint"), (10.0, "lemon")):
        cyl(b, 22.9, y, 2.9, 3.1, 0.2, 8, F(g_k, "plastic", t))
    # prep table + dough rings
    tb = MB()
    cbox(tb, -7.0, -2.0, 3.2, 7.0, 2.0, 3.45, 0.04, F(g_k, "steel"), bottom=True)
    GP.legs4(tb, -6.8, -1.8, 6.8, 1.8, 0.0, 3.2, 0.25, F(g_k, "steel"))
    bx(tb, -6.6, -1.6, 1.0, 6.6, 1.6, 1.1, F(g_k, "steel"), "+z-z-x+x-y+y")
    bx(tb, -2.0, -1.2, 3.45, 2.6, 1.4, 3.47, F(g_k, "flour"), "+z")
    for i in range(10):
        addg(tb, food_donut("glazed", lod=1, seed=80 + i, s=0.85), g_k, at=(-5.5 + (i % 5) * 1.1 - (0 if i < 5 else 0),
                                                                             -0.8 + (i // 5) * 1.5, 3.45))
    rod(tb, (3.4, -0.5, 3.75), (5.8, 0.6, 3.75), 0.25, 8, F(g_k, "oak"))
    put(b, regroup(tb, g_k), at=(7.0, 14.0, 0))
    # proofing rack (rolling) with trays
    def rack_items(bb, z, li):
        bx(bb, -1.4, -2.3, z, 1.4, 2.3, z + 0.06, F(g_k, "steel"), "+z-x+x-y+y")
        for k in range(4):
            addg(bb, food_donut("glazed" if li % 2 else "sprinkle", lod=1, seed=li * 7 + k, s=0.8), g_k,
                 at=(-0.6 + (k % 2) * 1.2, -1.4 + (k // 2) * 2.6, z + 0.06))
    rk = shelf_unit(g_k, 3.2, 5.0, 7.5, [0.8, 2.6, 4.4, 6.2, 7.5], "steel", None, "steel", rack_items)
    put(b, rk, yaw=90, at=(-8.0, 17.5, 0.3))
    for x, y in ((-9.6, 15.4), (-6.4, 15.4), (-9.6, 19.6), (-6.4, 19.6)):
        GP.caster(b, x, y, F(g_k, "rubber"), F(g_k, "steel"))
    # stand mixer
    cbox(b, -4.0, 18.6, 0, -1.0, 22.2, 1.0, 0.1, F(g_k, "enamel", "mint"))
    cbox(b, -3.2, 21.0, 1.0, -1.8, 22.2, 7.2, 0.15, F(g_k, "enamel", "mint"))
    cbox(b, -3.6, 18.8, 6.0, -1.4, 22.2, 7.6, 0.3, F(g_k, "enamel", "mint"))
    lathe(b, -2.5, 19.8, [(2.0, 0.7), (2.4, 1.2), (3.6, 1.5), (3.7, 1.55)], 14, F(g_k, "steel"), cap=False)
    cyl(b, -2.5, 19.8, 2.0, 3.4, 1.3, 14, F(g_k, "bread", "#EFD9B0"), top=True)
    rod(b, (-2.5, 19.8, 6.0), (-2.5, 19.8, 3.6), 0.12, 6, F(g_k, "steel"))
    # sink + wall shelf of flour tubs on the N wall
    cbox(b, 1.0, 19.8, 0, 11.0, 22.4, 3.4, 0.06, F(g_k, "steel"))
    bx(b, 2.0, 20.2, 3.35, 6.0, 22.0, 3.42, F(g_k, "iron"), "+z")
    rod(b, (4.0, 22.2, 3.4), (4.0, 22.2, 5.0), 0.08, 6, F(g_k, "brass"))
    rod(b, (4.0, 22.2, 5.0), (4.0, 21.2, 5.0), 0.08, 6, F(g_k, "brass"))
    cbox(b, 1.0, 21.0, 6.4, 11.0, 22.5, 6.6, 0.03, F(g_k, "oak"), bottom=True)
    for i in range(6):
        cyl(b, 1.8 + i * 1.6, 21.7, 6.6, 8.0, 0.55, 10, F(g_k, "plastic", "white"))
        cyl(b, 1.8 + i * 1.6, 21.7, 8.0, 8.2, 0.6, 10, F(g_k, "plastic", ["pink", "mint", "butter"][i % 3]))
    for x in (0.0, 14.0):
        ceiling_light(b, g_d, x, 9.0, 13.0)
    ceiling_light(b, g_d, -20.0, 7.5, 13.0, L=4.0)
    ceiling_light(b, g_d, -20.0, 17.5, 13.0, L=4.0)
    # dry storage boxes (flour sacks are the gp_bakery_flour_sacks instance) + closet shelves of specialty boxes
    stack_boxes(b, g_s, -15.0, 9.6, 0.0, 3, rng, ["#D8C3A0", "#CDB48E", "pink"])
    stack_boxes(b, g_s, -15.0, 6.0, 0.0, 2, rng, ["#D8C3A0", "#CDB48E"])

    def closet_items_for(L):
        return lambda bb, z, li: closet_items(bb, z, li, L)

    def closet_items(bb, z, li, L):
        x = -L / 2 + 0.9
        while x < L / 2 - 0.7:
            if (int(x * 2) + li) % 2:
                pastry_box(bb, g_s, x, 0.0, z, "gold" if li == 1 else "pink", w=1.5, d=1.5, h=0.8)
            else:
                bx(bb, x - 0.7, -0.7, z, x + 0.7, 0.7, z + 0.06, F(g_s, "steel"), "+z-x+x-y+y")
                addg(bb, food_donut("glazed", lod=1, seed=int(x * 5) + li, s=0.9), g_s, at=(x, 0.0, z + 0.06))
            x += 1.8
    put(b, shelf_unit(g_s, 14.0, 2.0, 7.5, [0.6, 2.6, 4.6, 6.6], "oak", None, "steel", closet_items_for(14.0)),
        at=(-20.0, 21.3, 0))
    put(b, shelf_unit(g_s, 6.0, 2.0, 5.5, [0.6, 2.6, 4.6], "oak", None, "steel", closet_items_for(6.0)), yaw=90,
        at=(-26.3, 16.5, 0))
    # rooftop hero sign: giant sprinkle donut on a steel frame, facing the corner
    sg = MB()
    for x in (-5.0, 5.0):
        cbox(sg, x - 0.4, -0.4, 0, x + 0.4, 0.4, 12.6, 0.06, F(g_r, "enamel", "navy"))
        rod(sg, (x, 0.3, 0.2), (x, 3.5, 0.2), 0.2, 6, F(g_r, "iron"))
        rod(sg, (x, 0.3, 8.0), (x, 3.5, 0.2), 0.16, 6, F(g_r, "iron"))
    cbox(sg, -7.5, -0.8, 1.4, 7.5, -0.2, 5.0, 0.08, F(g_r, "enamel", "cream"), bottom=True)
    plates.append(dict(centre=None, local=(0.0, -0.82, 3.2), size=(14.0, 3.0), normal=(0, -1, 0), text="SPRINKLE RING",
                       sub="roof"))
    for k in range(18):
        x = -7.2 + k * 14.4 / 17
        sphere(sg, x, -0.9, 5.2, 0.16, 0.16, 0.16, 6, 3, GLOW("#FFE6A0"))
        sphere(sg, x, -0.9, 1.2, 0.16, 0.16, 0.16, 6, 3, GLOW("#FFE6A0"))
    dn = MB()
    R, r = 4.4, 2.1
    ph = 0.8
    torus(dn, 0, 0, 0, R, r, 32, 14,
          lambda u, v: F(g_r, "frosting", "pink") if math.sin(v) > -0.05 + 0.25 * math.sin(3 * u + ph) else
          F(g_r, "bread", DOUGH))
    sprinkles(dn, R, r, 0.0, 46, g_r, random.Random(5), rad=0.14, ln=0.42, sides=5)
    put(sg, dn, tilt=90, at=(0, 0.0, 12.6 + R + r - 0.3))
    put(b, sg, yaw=-45, at=(-14.5, -11.5, TOP))
    return b, plates


DONUT_FITOUT_BOXES = [("Cases", -6.0, -6.5, 0, 14.0, -2.5, 4.6), ("Register", 14.0, -6.5, 0, 20.0, -2.5, 3.6),
                      ("BackShelfW", -11.0, 0.8, 0, 1.0, 2.5, 8.2), ("BackShelfE", 11.0, 0.8, 0, 26.0, 2.5, 8.2),
                      ("Fryer", 22.4, 5.5, 0, 27.5, 20.5, 3.4), ("PrepTable", 0.0, 12.0, 0, 14.0, 16.0, 3.45),
                      ("ProofRack", -10.5, 15.9, 0, -5.5, 19.1, 7.8), ("Sink", 1.0, 19.8, 0, 11.0, 22.4, 3.4),
                      ("Mixer", -4.0, 18.6, 0, -1.0, 22.2, 7.6), ("Tower", -7.8, -16.8, 0, -4.2, -13.2, 4.4),
                      ("ClosetShelf", -27.0, 20.3, 0, -13.0, 22.3, 7.5)]


# =============================================================== SHOP 2: Frosty Paws Creamery (60 x 50, rounded deco front)
CREAM_POLY = IC.rounded_rect(-29.0, 29.0, -24.0, 24.0, 6.0, 4, corners=(1, 1, 0, 0))


def _cream_edges():
    E = IC.edges(CREAM_POLY)
    idx = {}
    for i, (p, q, L, a, on) in enumerate(E):
        c = IC.edge_class(on)
        if c in "SENW" and L > 20:
            idx[c] = (i, p, L)
    return idx


CE = _cream_edges()
CREAMERY = dict(
    id="creamery", lot="heist_lot_creamery", display="Frosty Paws Creamery", lot_size=(60, 50), tier="2.5",
    poly=CREAM_POLY, wall=MINT, ceil=13.0, inner_fam=PLASTER, wains=TILE, floor="FloorTile",
    edges={CE["S"][0]: [("win", 3.0, 15.0, 1.6, 10.4, dict(awning="coral")), ("door", 19.0, 27.0, 0.0, 10.0,
                                                                                dict(leaves=True, text="FROSTY PAWS")),
                        ("win", 31.0, 43.0, 1.6, 10.4, dict(awning="coral"))],
           CE["E"][0]: [("win", 4.0, 14.0, 1.6, 10.4, dict())],
           CE["N"][0]: [("exit", 41.0, 49.0, 0.0, 10.0, dict(text="STAFF"))],
           CE["W"][0]: [("win", 28.0, 38.0, 1.6, 10.4, dict())]},
    signs={CE["S"][0]: [(1.0, 17.0, 11.6, 13.8, "ICE CREAM"), (29.0, 45.0, 11.6, 13.8, "SUNDAES & CONES")],
           CE["W"][0]: [(26.0, 40.0, 11.6, 13.8, "FROSTY PAWS")]},
    upper="punch", roof_clutter=[(14.0, 14.0), (-20.0, 16.0)],
    parts=[("P1", "x", 2.0, -27.5, 27.5, [("door", -10.0, -2.0, 10.0)], PLASTER, PLASTER, TILE, TILE),
           ("P2", "y", 11.5, 9.0, 22.5, [], TILE, PLASTER, None, TILE),
           ("P3", "x", 9.5, 11.0, 27.5, [("key", 16.8, 23.2, 8.4)], PLASTER, TILE, TILE, None)],
)


def booth(g, vinyl="pink", table="mint"):
    """Diner booth against a wall at +Y... local: wall at y 0 side is -x (booth runs along Y), seats face each other."""
    b = MB()
    for y0, sgn in ((-3.4, 1), (2.0, -1)):
        cbox(b, -2.6, y0, 0, 2.6, y0 + 1.4, 1.5, 0.1, F(g, "paint_wood", "cream"))
        pillow(b, 0.0, y0 + 0.7, 1.75, 5.0, 1.4, 0.55, F(g, "plastic", vinyl), seg=10, rings=4, e=0.3, seed=int(y0 * 10))
        yb = y0 if sgn > 0 else y0 + 1.4
        cbox(b, -2.6, yb - (0.0 if sgn > 0 else 0.6), 1.5, 2.6, yb + (0.6 if sgn > 0 else 0.0), 4.4, 0.12,
             F(g, "paint_wood", "cream"), bottom=True)
        for k in range(3):
            xc = -1.7 + k * 1.7
            pillow(b, xc, yb + (0.75 if sgn > 0 else -0.75), 3.1, 1.6, 0.4, 2.4, F(g, "plastic", vinyl), seg=8, rings=4,
                   e=0.3, seed=k)
        bx(b, -2.65, yb - 0.02 if sgn > 0 else yb - 0.62, 4.4, 2.65, yb + 0.62 if sgn > 0 else yb + 0.02, 4.55,
           F(g, "steel"), "-y+y+z-x+x")
    cyl(b, 0, 0, 0, 0.12, 0.8, 10, F(g, "iron"))
    cyl(b, 0, 0, 0.12, 2.9, 0.15, 8, F(g, "steel"))
    cbox(b, -2.4, -1.4, 2.9, 2.4, 1.4, 3.15, 0.08, F(g, "marble", table), bottom=True)
    bx(b, -2.42, -1.42, 2.92, 2.42, 1.42, 3.0, F(g, "steel"), "-x+x-y+y")
    return b


def creamery_fitout():
    g_c, g_b, g_p, g_f, g_t, g_d, g_r = "Cabinet", "SundaeBar", "Prep", "Freezer", "Seating", "Decor", "RoofSign"
    b, rng, plates = MB(), random.Random(202), []
    flav = ["pink", "#B9E6C8", "cream", "#8A5A3C", "#F7C9A0", "lilac", "#F3E9A0", "sky"]
    # dipping cabinet (tubs in a recessed well, curved glass)
    L, D, h0 = 22.0, 3.6, 3.3
    dc = MB()
    cbox(dc, -L / 2 + 0.2, -D / 2 + 0.2, 0, L / 2 - 0.2, D / 2 - 0.2, 0.4, 0.03, F(g_c, "iron"))
    cbox(dc, -L / 2, -D / 2, 0.4, L / 2, D / 2, h0, 0.12, F(g_c, "enamel", "white"), bottom=True)
    for i in range(6):
        xc = -L / 2 + (i + 0.5) * L / 6
        cbox(dc, xc - 1.4, -D / 2 - 0.1, 0.9, xc + 1.4, -D / 2, h0 - 0.5, 0.1, F(g_c, "enamel", "mint"), bottom=True)
    for z in (0.55, h0 - 0.3):
        cbox(dc, -L / 2, -D / 2 - 0.14, z, L / 2, -D / 2, z + 0.12, 0.03, F(g_c, "steel"), bottom=True)
    bx(dc, -L / 2 + 0.4, -D / 2 + 0.4, h0 - 0.6, L / 2 - 0.4, D / 2 - 0.4, h0 - 0.55, F(g_c, "steel"), "+z")
    for i in range(8):
        for j in range(2):
            x, y = -L / 2 + 1.6 + i * 2.6, -0.75 + j * 1.5
            bx(dc, x - 1.15, y - 0.65, h0 - 0.55, x + 1.15, y + 0.65, h0 - 0.05, F(g_c, "steel"), "-x+x-y+y")
            pillow(dc, x, y, h0 - 0.12, 2.0, 1.1, 0.5, F(g_c, "frosting", flav[(i + j * 3) % 8]), seg=8, rings=4, e=0.6,
                   seed=i * 2 + j, sag=-0.1)
    gl = GLOW("#DDEEF2", "Glass")
    for k in range(4):
        a0, a1 = math.pi * k / 8, math.pi * (k + 1) / 8
        p = [(-L / 2, -D / 2 + 0.3 + 1.2 * (1 - math.cos(a)), h0 + 1.4 * math.sin(a)) for a in (a0, a1)]
        q = [(L / 2, yy, zz) for _, yy, zz in p]
        pts = [p[0], q[0], q[1], p[1]]
        dc.face(pts, gl, None, (0, -1, 0.3))
        dc.face(pts[::-1], gl, None, (0, 1, -0.3))
    rod(dc, (-L / 2, -D / 2 + 1.5, h0 + 1.4), (L / 2, -D / 2 + 1.5, h0 + 1.4), 0.07, 6, F(g_c, "steel"))
    put(b, dc, at=(-1.0, -5.5, 0))
    menu_board(b, g_c, -24.0, -12.0, 8.5, 12.0, 1.45, plates, "FLAVOURS")
    menu_board(b, g_c, 0.0, 10.0, 8.5, 12.0, 1.45, plates, "CONES / CUPS / SHAKES")
    # back counter on the P1 wall (worker side)
    for xc, Lb in ((-18.5, 15.0), (4.5, 12.0)):
        bc = counter(g_c, Lb, 2.0, 3.6, "mint", "cream", flutes=False)
        put(b, bc, at=(xc, 0.4, 0))
    for i in range(3):
        x = -24.0 + i * 2.2
        cbox(b, x - 0.6, 0.0, 3.6, x + 0.6, 1.0, 5.4, 0.15, F(g_c, "enamel", ["pink", "mint", "sky"][i]))
        cyl(b, x, -0.1, 4.0, 5.0, 0.32, 10, F(g_c, "steel"))
    for i in range(6):
        x = -15.0 + i * 1.1
        cyl(b, x, 0.6, 3.6, 5.2, 0.35, 10, F(g_c, "paper", "white"))
    for i in range(5):
        x = 0.5 + i * 1.8
        cyl(b, x, 0.7, 3.6, 4.6, 0.45, 10, F(g_c, "glass"))
        cyl(b, x, 0.7, 3.65, 4.4, 0.4, 10, F(g_c, "cookie", "#E2A766"))
    for x in (-6.0, 0.5, 7.0):
        pendant(b, g_d, x, -5.5, 13.0, drop=3.2, tint="pink")
    # sundae bar along the E side, facing west
    sb = counter(g_b, 13.0, 4.0, 3.6, "pink", "cream")
    rng2 = random.Random(9)
    for i in range(7):
        x = -5.4 + i * 1.8
        cyl(sb, x, 0.8, 3.6, 4.6, 0.55, 12, F(g_b, "glass"))
        cyl(sb, x, 0.8, 3.65, 4.3, 0.5, 12, F(g_b, "sugar", SPRINK[i % len(SPRINK)]))
        cyl(sb, x, 0.8, 4.6, 4.75, 0.58, 12, F(g_b, "steel"))
    for i in range(4):
        x = -4.0 + i * 2.6
        cyl(sb, x, -1.0, 3.6, 5.4, 0.42, 10, F(g_b, "plastic", ["#8A5A3C", "pink", "lemon", "cherry"][i]))
        rod(sb, (x, -1.0, 5.4), (x, -1.0, 6.2), 0.08, 6, F(g_b, "steel"))
        rod(sb, (x, -1.0, 6.2), (x, -1.5, 6.0), 0.07, 6, F(g_b, "steel"))
    for i in range(3):
        addg(sb, food_sundae(lod=1), g_b, at=(-3.0 + i * 3.0, -1.3, 3.6))
    for z in range(4):
        cyl(sb, 5.6, -1.2, 3.6 + z * 0.22, 3.8 + z * 0.22, 0.6, 10, F(g_b, "glass"))
    for x in (-6.4, 6.4):
        rod(sb, (x, -1.8, 3.6), (x, -1.8, 6.6), 0.06, 6, F(g_b, "steel"))
    sg = GLOW("#DDEEF2", "Glass")
    pts = [(-6.4, -2.2, 5.2), (6.4, -2.2, 5.2), (6.4, -0.6, 6.6), (-6.4, -0.6, 6.6)]
    sb.face(pts, sg, None, (0, -1, 1))
    sb.face(pts[::-1], sg, None, (0, 1, -1))
    put(b, sb, yaw=-90, at=(23.0, -11.5, 0))
    # booths on the W wall + round tables
    for y in (-16.0, -8.0):
        put(b, booth(g_t, "pink" if y < -10 else "#F7BE98", "mint"), at=(-24.8, y, 0))
    for x, y in ((-12.0, -16.5), (11.0, -16.0)):
        put(b, cafe_table(g_t, "pink", "mint", stools=3), at=(x, y, 0))
    bx(b, -4.0, -22.4, 0.0, 4.0, -19.0, 0.06, F(g_d, "rubber"), "+z-x+x-y+y")
    # prep room: waffle-cone station on the N wall, cone shelves on the W wall, chest freezer, supply boxes
    ws = counter(g_p, 16.0, 2.8, 3.6, "cream", "mint", top_src="steel", flutes=False)
    for i in range(3):
        x = -5.0 + i * 5.0
        cbox(ws, x - 1.3, -0.9, 3.6, x + 1.3, 0.9, 4.3, 0.15, F(g_p, "iron"))
        cyl(ws, x, 0.0, 4.3, 4.6, 0.9, 12, F(g_p, "iron"), bevel=0.06)
        for k in range(4):
            lathe(ws, x + 2.0, -0.4, [(3.6 + k * 0.25, 0.04), (3.6 + k * 0.25 + 1.0, 0.32)], 8, F(g_p, "cookie", "#E2A766"),
                  cap=True)
    put(b, ws, at=(0.0, 21.0, 0))

    def cone_items(bb, z, li):
        for k in range(5):
            x = -5.6 + k * 2.8
            cbox(bb, x - 1.1, -0.7, z, x + 1.1, 0.7, z + 1.4, 0.05, F(g_p, "paper", ["#E2A766", "cream", "pink"][(k + li) % 3]),
                 bottom=True)
    put(b, shelf_unit(g_p, 15.0, 2.0, 8.0, [0.5, 2.8, 5.1, 7.4], "oak", None, "steel", cone_items), yaw=90, at=(-26.2, 11.0, 0))
    cbox(b, 1.0, 5.5, 0, 9.0, 9.0, 3.2, 0.25, F(g_p, "enamel", "white"))
    cbox(b, 0.9, 5.4, 3.2, 9.1, 9.1, 3.6, 0.1, F(g_p, "enamel", "sky"), bottom=True)
    for x in (2.5, 7.5):
        cbox(b, x - 0.6, 5.2, 2.6, x + 0.6, 5.4, 3.0, 0.03, F(g_p, "steel"), bottom=True)
    stack_boxes(b, g_p, 24.5, 5.5, 0.0, 3, rng, ["#D8C3A0", "pink", "cream"], w=3.0, d=2.6, h=1.6)
    stack_boxes(b, g_p, 14.5, 4.2, 0.0, 2, rng, ["#D8C3A0", "#CDB48E"], w=3.0, d=2.6, h=1.6)
    for x, y in ((-6.0, 14.0), (8.0, 14.0)):
        ceiling_light(b, g_d, x, y, 13.0)
    # walk-in freezer interior: steel cladding, frosty floor, shelving with tubs (high-value)
    bx(b, 12.2, 10.2, 0.03, 27.3, 22.3, 0.06, F(g_f, "steel"), "+z")
    for y in (22.35,):
        for x0 in (12.3, 17.3, 22.3):
            cbox(b, x0, y - 0.1, 0.0, x0 + 4.9, y, 12.9, 0.05, F(g_f, "steel"), bottom=True)
    for y0 in (10.2, 14.4, 18.4):
        cbox(b, 27.4 - 0.1, y0, 0.0, 27.4, y0 + 3.9, 12.9, 0.05, F(g_f, "steel"), bottom=True)

    def tub_for(L):
        return lambda bb, z, li: tub_items(bb, z, li, L)

    def tub_items(bb, z, li, L):
        for k in range(int((L - 1.2) / 2.1)):
            x = -L / 2 + 1.1 + k * 2.1
            addg(bb, food_tub(flavour=flav[(k + li * 2) % 8], lod=1), g_f, at=(x, -0.15, z))
            addg(bb, food_tub(flavour=flav[(k + li * 2 + 3) % 8], lod=1), g_f, at=(x + 0.4, 0.5, z), yaw=20)
    put(b, shelf_unit(g_f, 13.0, 2.2, 7.6, [0.6, 2.6, 4.6, 6.6], "steel", None, "steel", tub_for(13.0)), at=(19.8, 21.0, 0))
    put(b, shelf_unit(g_f, 8.0, 2.2, 7.6, [0.6, 2.6, 4.6, 6.6], "steel", None, "steel", tub_for(8.0)), yaw=-90, at=(26.0, 14.8, 0))
    ceiling_light(b, g_d, 19.5, 16.0, 13.0, L=4.0)
    # rooftop hero sign: giant waffle cone with two scoops + a deco board
    sg = MB()
    for x in (-8.0, 8.0):
        cbox(sg, x - 0.4, -0.4, 0, x + 0.4, 0.4, 6.0, 0.06, F(g_r, "enamel", "navy"))
        rod(sg, (x, 0.3, 0.2), (x, 3.0, 0.2), 0.18, 6, F(g_r, "iron"))
    cbox(sg, -10.0, -0.8, 1.5, 10.0, -0.2, 5.2, 0.1, F(g_r, "enamel", "cream"), bottom=True)
    plates.append(dict(centre=None, local=(0.0, -0.82, 3.35), size=(19.0, 3.2), normal=(0, -1, 0), text="FROSTY PAWS",
                       sub="roof"))
    for k in range(22):
        x = -9.7 + k * 19.4 / 21
        sphere(sg, x, -0.9, 5.4, 0.16, 0.16, 0.16, 6, 3, GLOW("#FFE6F0"))
    cn = MB()
    cyl(cn, 0, 2.5, 0, 6.0, 0.5, 10, F(g_r, "enamel", "navy"))
    lathe(cn, 0, 2.5, [(6.0, 0.2), (14.0, 3.0), (14.8, 3.3)], 20, F(g_r, "cookie", "#E2A766"), cap=True,
          cap_fam=F(g_r, "frosting", "pink"))
    for (zc, r, fl) in ((16.6, 3.6, "pink"), (21.2, 3.1, "#B9E6C8")):
        sphere(cn, 0, 2.5, zc, r, r, r * 0.92, 20, 10, F(g_r, "frosting", fl), z_min=zc - r * 0.3)
        lathe(cn, 0, 2.5, [(zc - r * 0.38, r * 1.03), (zc - r * 0.22, r * 1.08), (zc - r * 0.02, r * 0.97)], 20,
              F(g_r, "frosting", fl), cap=False)
    sphere(cn, 0.2, 2.5, 24.4, 0.9, 0.9, 0.9, 12, 6, F(g_r, "frosting", "#C2304A"))
    rod(cn, (0.2, 2.5, 25.2), (0.9, 2.8, 26.8), 0.12, 5, F(g_r, "plastic", "leaf"))
    sg.faces += cn.faces
    put(b, sg, at=(0.0, -16.0, TOP))
    return b, plates


CREAMERY_FITOUT_BOXES = [("DipCabinet", -12.0, -7.3, 0, 10.0, -3.7, 3.4), ("BackCounterW", -26.0, -0.6, 0, -11.0, 1.4, 3.6),
                         ("BackCounterE", -1.5, -0.6, 0, 10.5, 1.4, 3.6), ("SundaeBar", 21.0, -18.0, 0, 25.0, -5.0, 3.6),
                         ("BoothS", -27.4, -19.4, 0, -22.2, -12.6, 4.5), ("BoothN", -27.4, -11.4, 0, -22.2, -4.6, 4.5),
                         ("ConeStation", -8.0, 19.6, 0, 8.0, 22.4, 3.6), ("ChestFreezer", 0.9, 5.2, 0, 9.1, 9.1, 3.6),
                         ("ConeShelf", -27.3, 3.5, 0, -25.1, 18.5, 8.0), ("FreezerShelfN", 13.3, 19.9, 0, 26.3, 22.1, 7.6),
                         ("FreezerShelfE", 24.9, 10.8, 0, 27.1, 18.8, 7.6)]


# =============================================================== SHOP 3: Crunchtime Cereal Depot (warehouse + yard)
CEREAL_POLY = [(-44.0, -34.0), (16.0, -34.0), (16.0, 34.0), (-44.0, 34.0)]
MEZZ_Z = 9.0
RACKS_X = (-39.0, -28.0, -17.0)
RACK_Y = (-16.0, 14.0)
RACK_LEVELS = (0.0, 5.0, 10.0)
ROLLS = (-14.0, 12.0)


def cereal_office(mb, boxes, plates):
    """Mezzanine office (Gold key room) walls on the deck: z 9 .. 17.5, ceiling + roof slab."""
    partition(mb, boxes, "O1", "x", 24.0, -42.5, -13.5,
              [("win", -40.0, -34.0, MEZZ_Z + 6.4, MEZZ_Z + 3.0), ("win", -32.0, -26.0, MEZZ_Z + 6.4, MEZZ_Z + 3.0),
               ("key", -22.2, -15.8, MEZZ_Z + 8.0)], PLASTER, PLASTER, None, None, t=1.0, h=8.5, z0=MEZZ_Z, top=True)
    partition(mb, boxes, "O2", "y", -14.0, 24.5, 32.5, [], PLASTER, PLASTER, None, None, t=1.0, h=8.5, z0=MEZZ_Z, top=True)
    mb.face([(-42.5, 24.5, 17.5), (-14.5, 24.5, 17.5), (-14.5, 32.5, 17.5), (-42.5, 32.5, 17.5)], "CeilingInt", None, (0, 0, -1))
    mb.box(-42.5, 23.5, 17.5, -13.5, 32.5, 17.8, PLASTER, "+z-y+x")
    boxes.append(("OfficeRoof", -42.5, 23.5, 17.5, -13.5, 32.5, 17.8, 0.0))
    mb.face([(16.0, -35.0, 0.02), (45.0, -35.0, 0.02), (45.0, 35.0, 0.02), (16.0, 35.0, 0.02)], "Yard", None, (0, 0, 1))


def tube(b, p0, p1, r, sides, fam):
    H.tube(b, [p0, p1], r, sides, fam, closed=False, st=False)


def cereal_structure(mb, boxes, plates):
    """Fixed structure on the shared Paint / trim / CoastWood maps (no atlas cost): rack frames, mezzanine, stairs,
    trusses, roll-up doors, yard fence + gates, bollards, painted lines, dock plates."""
    blue, orange, butter = PG("RackFrame", "paint_sky"), PG("RackFrame", "paint_coral"), PG("Mezz", "paint_butter")
    for xc in RACKS_X:
        ys = [RACK_Y[0] + k * 7.5 for k in range(5)]
        for y in ys:
            for x in (xc - 2.0, xc + 1.7):
                mb.box(x, y - 0.15, 0.0, x + 0.3, y + 0.15, 14.5, blue, "-x+x-y+y+z")
                mb.box(x - 0.15, y - 0.3, 0.0, x + 0.45, y + 0.3, 0.1, PG("RackFrame", "chrome"), "-x+x-y+y+z")
            for z0, z1 in ((0.5, 5.0), (5.0, 9.6), (9.6, 14.0)):
                tube(mb, (xc - 1.7, y, z0), (xc + 1.7, y, z1), 0.06, 4, blue)
        for z in RACK_LEVELS[1:] + (14.0,):
            for x in (xc - 2.0, xc + 1.75):
                mb.box(x, RACK_Y[0], z - 0.5, x + 0.25, RACK_Y[1], z, orange, "-x+x+z-z-y+y")
    # mezzanine
    mb.box(-42.5, 18.0, MEZZ_Z - 0.8, -6.0, 32.5, MEZZ_Z, PG("Mezz", "paint_sky"), "-y+x-z")
    mb.rect_z(MEZZ_Z, -42.5, -6.0, 18.0, 32.5, 1, "MezzDeck")
    mb.box(-42.5, 17.85, MEZZ_Z, -11.2, 18.05, MEZZ_Z + 0.35, butter, "-y+y+z")
    for x in (-40.0, -28.0, -16.0, -6.6):
        mb.box(x - 0.35, 18.1, 0.0, x + 0.35, 18.8, MEZZ_Z - 0.8, PG("Mezz", "paint_sky"), "-x+x-y+y")
    mb.box(-6.9, 31.6, 0.0, -6.2, 32.4, MEZZ_Z - 0.8, PG("Mezz", "paint_sky"), "-x+x-y+y")
    for p0, p1 in (((-42.5, 18.2), (-11.2, 18.2)), ((-6.2, 18.2), (-6.2, 32.4))):
        for z in (MEZZ_Z + 1.8, MEZZ_Z + 3.4):
            tube(mb, (p0[0], p0[1], z), (p1[0], p1[1], z), 0.1, 6, butter)
        n = int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 3.0)
        for i in range(n + 1):
            t = i / float(n)
            x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
            tube(mb, (x, y, MEZZ_Z), (x, y, MEZZ_Z + 3.5), 0.1, 6, butter)
    nst = 18
    for i in range(nst):
        y0 = 5.0 + i * 13.0 / nst
        z = (i + 1) * MEZZ_Z / nst
        mb.box(-11.0, y0, z - 0.25, -6.0, y0 + 13.0 / nst + 0.05, z, PG("Stairs", "diamond_plate"), "+z-y-x+x")
    for x in (-11.2, -5.8):
        tube(mb, (x, 5.0, 0.2), (x, 18.0, MEZZ_Z), 0.22, 4, PG("Stairs", "paint_sky"))
        tube(mb, (x, 5.0, 3.4), (x, 18.0, MEZZ_Z + 3.4), 0.09, 6, butter)
        tube(mb, (x, 5.0, 0.0), (x, 5.0, 3.4), 0.09, 6, butter)
    # trusses
    iron = TG("Truss", "iron_black")
    for y in (-12.0, 4.0, 16.0):
        for z in (19.6, 22.6):
            tube(mb, (-42.5, y, z), (14.5, y, z), 0.18, 4, iron)
        n = 19
        for i in range(n):
            xa, xb2 = -42.5 + i * 57.0 / n, -42.5 + (i + 1) * 57.0 / n
            za, zb = (19.6, 22.6) if i % 2 == 0 else (22.6, 19.6)
            tube(mb, (xa, y, za), (xb2, y, zb), 0.1, 4, iron)
    # roll-up doors (RollDoor MeshPart: tween down to close)
    for yc in ROLLS:
        coil = MB()
        H.cyl_z(coil, 0, 0, -6.6, 6.6, 1.0, 12, PG("RollDoor", "chrome"), top=PG("RollDoor", "chrome"),
                bottom=PG("RollDoor", "chrome"), st=False)
        GP.put(mb, coil, tilt=90, at=(14.0, yc, 13.7))
        for k in range(3):
            zz = 11.6 + k * 0.42
            mb.box(14.6, yc - 6.2, zz, 14.9, yc + 6.2, zz + 0.4, PG("RollDoor", "paint_coral"), "-x+x-z+z")
        mb.box(14.55, yc - 6.2, 11.4, 14.95, yc + 6.2, 11.6, PG("RollDoor", "tire"), "-x+x-z")
        mb.rect_z(0.04, 16.0, 20.0, yc - 6.0, yc + 6.0, 1, PG("YardKit", "diamond_plate"))
        for dy in (-6.5, 6.5):
            H.cyl_z(mb, 21.0, yc + dy, 0.0, 3.6, 0.45, 10, PG("YardKit", "paint_butter"), top=PG("YardKit", "paint_butter"),
                    st=False)
        for k in range(5):
            xs = 17.0 + k * 3.0
            mb.rect_z(0.045, xs, xs + 1.4, yc - 6.0, yc + 6.0, 1, PG("YardKit", "paint_butter"))
    # yard fence + gates
    fence, cap, gate = PG("Fence", "paint_mint"), PG("Fence", "paint_butter"), PG("Fence", "paint_coral")
    runs = [((16.4, -34.6), (44.6, -34.6)), ((44.6, -34.6), (44.6, 34.6)), ((44.6, 34.6), (38.0, 34.6)),
            ((24.0, 34.6), (16.4, 34.6))]
    for p0, p1 in runs:
        Ln = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        npost = max(1, int(Ln / 6.0))
        for i in range(npost + 1):
            t = i / float(npost)
            x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
            mb.box(x - 0.3, y - 0.3, 0.0, x + 0.3, y + 0.3, 8.4, fence, "-x+x-y+y")
            H.sphere(mb, x, y, 8.5, 0.35, 0.35, 0.3, 8, 4, cap, st=False)
        for z in (0.6, 7.6):
            tube(mb, (p0[0], p0[1], z), (p1[0], p1[1], z), 0.14, 5, fence)
        npk = int(Ln / 1.1)
        for i in range(1, npk):
            t = i / float(npk)
            x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
            tube(mb, (x, y, 0.4), (x, y, 7.9), 0.07, 4, fence)
    for x0 in (24.0, 38.0):
        for i in range(7):
            yy = 34.6 - 0.8 - i * 1.0
            tube(mb, (x0, yy, 0.4), (x0, yy, 7.6), 0.07, 4, gate)
        for z in (0.8, 4.0, 7.4):
            tube(mb, (x0, 34.6, z), (x0, 27.4, z), 0.12, 5, gate)
        mb.box(x0 - 0.3, 34.3, 0.0, x0 + 0.3, 34.9, 8.4, fence, "-x+x-y+y+z")


def cereal_exterior(mb, lod):
    """Deco warehouse dress (both LODs): coral/cream brand stripes, corner pilasters, dock canopies, downpipes,
    skylights. Mural hoops, bumpers, vents and HVAC are baked (fit-out groups Mural / Dock / Roof)."""
    poly = CEREAL_POLY
    stripe = [(0, 0), (-0.14, 0), (-0.14, 0.6), (0, 0.6)]
    IC.poly_sweep(mb, poly, stripe, GZ + 0.9, PG("Facade", "paint_coral"))
    IC.poly_sweep(mb, poly, [(0, 0), (-0.1, 0), (-0.1, 0.35), (0, 0.35)], GZ + 1.65, PG("Facade", "paint_cream"))
    for (cx, cy), a, inn in (((-44.0, -34.0), (1.0, 0.0), (0.0, 1.0)), ((16.0, -34.0), (0.0, 1.0), (-1.0, 0.0)),
                             ((16.0, 34.0), (-1.0, 0.0), (0.0, -1.0)), ((-44.0, 34.0), (0.0, -1.0), (1.0, 0.0))):
        sub = MB()
        K.p_corner_pilaster(sub, h=TOP, lod=lod)
        mb.add(sub, (cx, cy, 0.0), a, inn)
    for yc in ROLLS:
        mb.box(16.0, yc - 7.6, 14.2, 20.5, yc + 7.6, 14.8, PG("Facade", "paint_coral"), "+x-y+y+z-z")
        mb.box(20.5, yc - 7.6, 13.7, 20.8, yc + 7.6, 14.9, PG("Facade", "paint_butter"), "+x-x-y+y+z-z")
        if lod == 0:
            for dy in (-7.0, 7.0):
                tube(mb, (20.4, yc + dy, 14.6), (16.0, yc + dy, 18.4), 0.08, 4, TG("FacadeIron", "iron_black"))
    if lod == 0:
        for x, y in ((-38.0, 34.35), (10.0, 34.35), (-20.0, -34.35)):
            tube(mb, (x, y, 0.2), (x, y, TOP + 1.2), 0.25, 6, PG("Facade", "paint_cream"))
            mb.box(x - 0.45, y - 0.45, 0.0, x + 0.45, y + 0.45, 0.5, PG("Facade", "paint_cream"), "-x+x-y+y+z")
        for x0, y0 in ((-34.0, -6.0), (-20.0, -6.0), (-6.0, 8.0)):
            mb.box(x0, y0, TOP, x0 + 8.0, y0 + 6.0, TOP + 1.0, PLASTER, "-x+x-y+y")
            mb.face([(x0 + 0.3, y0 + 0.3, TOP + 1.0), (x0 + 7.7, y0 + 0.3, TOP + 1.0), (x0 + 7.7, y0 + 5.7, TOP + 2.0),
                     (x0 + 0.3, y0 + 5.7, TOP + 2.0)], GLASS_SHOP, "fit", (0, -0.5, 1))
            mb.box(x0, y0, TOP + 1.0, x0 + 8.0, y0 + 0.3, TOP + 1.2, PLASTER, "-y+z+y")


CEREAL = dict(
    id="cereal", lot="heist_lot_cereal", display="Crunchtime Cereal Depot", lot_size=(90, 70), tier="3.5",
    poly=CEREAL_POLY, wall="IslBaseButter", wall_up="IslWallButter", base=(BRICK, 4.0), ceil=23.0, inner_fam=BRICK,
    wains=None, floor="FloorPave",
    edges={0: [("door", 8.0, 16.0, 0.0, 10.0, dict(leaves=True, text="CRUNCHTIME CEREAL DEPOT")),
               ("win", 22.0, 32.0, 1.6, 10.4, dict(awning="coral")), ("win", 38.0, 50.0, 1.6, 10.4, dict(awning="coral"))],
           1: [("roll", 14.0, 26.0, 0.0, 12.5), ("roll", 40.0, 52.0, 0.0, 12.5)],
           2: [("exit", 10.0, 18.0, 0.0, 10.0, dict(text="LOADING"))]},
    signs={1: [(28.0, 38.0, 11.6, 13.8, "DOCK"), (25.0, 43.0, 19.4, 22.6, "CRUNCHTIME")],
           3: [(16.0, 52.0, 11.6, 13.8, "CRUNCHTIME")]},
    upper={"E": "plain", "*": "punch"}, roof_clutter=[(2.0, 20.0), (-30.0, 10.0), (-20.0, 20.0), (6.0, -4.0)],
    parts=[("P1", "x", -22.0, -42.5, 14.5, [("door", -10.0, 0.0, 12.0)], PLASTER, BRICK, TILE, None, 1.0, 23.0)],
    extra_shell=[cereal_office, cereal_structure],
    exterior_extra=[cereal_exterior],
)


def rack_loads(g, rng, xc):
    """Pallet loads on one rack (fit-out, Racks atlas): two pallets per bay per level, shrink-wrapped stacks with a
    printed band, or a row of loose cereal boxes on the floor level. Pallet tops under a stack are not drawn."""
    b = MB()
    tints = ["butter", "coral", "sky", "mint", "lilac", "orange", "pink", "cherry"]
    ys = [RACK_Y[0] + k * 7.5 for k in range(5)]
    for li, z in enumerate(RACK_LEVELS):
        for bi in range(4):
            ya, yb = ys[bi], ys[bi + 1]
            yc = (ya + yb) / 2
            if li == 0 and rng.random() < 0.3:
                for k in range(int((yb - ya - 0.8) / 1.45)):
                    addg(b, food_cereal_box(tint=tints[(k + bi) % 8], band="cream", lod=1), g, yaw=90,
                         at=(xc - 1.4, ya + 1.1 + k * 1.45, z + 0.05))
                continue
            for sy in (yc - 1.8, yc + 1.8):
                stacked = rng.random() < 0.85
                pallet(b, g, xc, sy, z + (0.08 if li == 0 else 0.0), w=3.4, d=3.2, top=not stacked)
                if stacked:
                    wrapped_stack(b, g, xc, sy, z + 0.58, 3.2, 3.0, rng.uniform(2.6, 3.9), rng.choice(tints), "cream")
    return b


def wheel(b, x, y, z, r, w, fam, seg=12):
    sub = MB()
    cyl(sub, 0, 0, -w / 2, w / 2, r, seg, fam, top=True, bottom=True)
    put(b, sub, roll=90, at=(x, y, z))


def pallet_mover(g="Mover", lod=0):
    """Cute stand-on pallet mover (slow, cushioned, friendly 'face'): body local x -1.6..1.6, forks toward -Y."""
    b = MB()
    cbox(b, -1.6, -1.6, 0.35, 1.6, 1.4, 3.6, 0.45, F(g, "enamel", "butter"), bottom=True)
    cbox(b, -1.65, -1.7, 1.6, 1.65, 1.45, 2.1, 0.1, F(g, "enamel", "cream"), bottom=True)
    pillow(b, 0.0, -1.85, 0.9, 3.4, 0.6, 1.0, F(g, "rubber"), seg=10, rings=4, e=0.35, seed=3)
    for x in (-0.8, 0.8):
        GP.disc_y(b, x, -1.62, 2.7, 0.42, 0.08, 14, F(g, "steel"))
        GP.disc_y(b, x, -1.68, 2.7, 0.3, 0.04, 12, GLOW("#FFF2C8"))
    cbox(b, -1.6, 1.4, 0.2, 1.6, 3.2, 0.55, 0.08, F(g, "rubber"), bottom=True)
    pillow(b, 0.0, 3.1, 2.6, 2.6, 0.5, 2.0, F(g, "plastic", "coral"), seg=10, rings=4, e=0.35, seed=5)
    for x in (-1.4, 1.4):
        rod(b, (x, 1.4, 3.3), (x, 3.2, 3.6), 0.1, 6, F(g, "steel"))
    rod(b, (-1.4, 3.2, 3.6), (1.4, 3.2, 3.6), 0.1, 6, F(g, "steel"))
    rod(b, (0, 1.0, 3.6), (0, 1.6, 5.2), 0.14, 6, F(g, "steel"))
    rod(b, (-0.9, 1.6, 5.2), (0.9, 1.6, 5.2), 0.22, 8, F(g, "plastic", "coral"))
    cyl(b, 0.0, 0.0, 3.6, 3.75, 0.5, 12, F(g, "steel"))
    sphere(b, 0.0, 0.0, 3.75, 0.4, 0.4, 0.4, 10, 5, GLOW("#FFB347"), z_min=3.75)
    for x in (-1.0, 1.0):
        wheel(b, x, 2.4, 0.45, 0.45, 0.4, F(g, "rubber"))
    for x in (-0.95, 0.95):
        cbox(b, x - 0.4, -7.4, 0.1, x + 0.4, -1.6, 0.45, 0.05, F(g, "steel"), bottom=True)
        wheel(b, x, -7.0, 0.2, 0.2, 0.6, F(g, "rubber"))
    pallet(b, g, 0.0, -4.5, 0.45, w=3.4, d=3.4)
    tints = ["butter", "coral", "sky", "mint"]
    for k in range(8):
        x = -0.9 + (k % 2) * 1.8 - 0.0
        y = -5.7 + ((k // 2) % 2) * 2.4
        z = 0.95 + (k // 4) * 1.6
        addg(b, food_cereal_box(tint=tints[k % 4], band="cream", lod=1, s=0.8), g, yaw=90, at=(x, y, z))
    return b


def cereal_fitout():
    g_l, g_k, g_st, g_y, g_d, g_o, g_s = "Lobby", "Racks", "Stock", "Yard", "Decor", "Office", "RoofSign"
    g_mu, g_dk, g_rf = "Mural", "Dock", "Roof"
    b, rng, plates = MB(), random.Random(303), []
    # lobby: reception counter (worker), cereal pyramid, bench, posters
    put(b, counter(g_l, 12.0, 3.0, 3.6, "butter", "coral"), at=(-20.0, -26.5, 0))
    menu_board(b, g_l, -26.0, -14.0, 7.5, 11.0, -22.55, plates, "ORDERS & PICK-UP")
    tints = ["butter", "coral", "sky", "mint", "lilac", "orange"]
    k = 0
    for row, n in enumerate((5, 4, 3, 2, 1)):
        for i in range(n):
            x = 4.0 - (n - 1) * 0.7 + i * 1.4
            addg(b, food_cereal_box(tint=tints[k % 6], band="cream", lod=1), g_st, at=(x, -28.5, row * 1.95 + 0.6))
            k += 1
    cbox(b, -0.2, -29.6, 0, 8.2, -27.4, 0.6, 0.08, F(g_l, "paint_wood", "coral"))
    cbox(b, 8.0, -31.6, 0, 13.0, -30.2, 1.8, 0.1, F(g_l, "oak"))
    for xc in (-38.0, 8.0):
        cbox(b, xc - 2.0, -22.75, 5.0, xc + 2.0, -22.55, 10.0, 0.04, F(g_l, "walnut"), bottom=True)
        plates.append(dict(centre=(xc, -22.77, 7.5), size=(3.6, 4.6), normal=(0, -1, 0), text="POSTER"))
    pendant(b, g_d, -20.0, -26.5, 23.0, drop=10.0, tint="coral", r=1.2)
    pendant(b, g_d, 4.0, -27.5, 23.0, drop=10.0, tint="mint", r=1.2)
    # rack loads (frames are shell: RackFrame)
    for xc in RACKS_X:
        b.faces += rack_loads(g_k, rng, xc).faces
    # staging pallets near the roll-up doors + under-mezzanine storage
    for (x, y) in ((6.0, -16.0), (6.0, 12.0), (10.0, 0.0)):
        pallet(b, g_st, x, y, 0.0, top=False)
        wrapped_stack(b, g_st, x, y, 0.5, 3.2, 3.0, rng.uniform(2.6, 3.4), rng.choice(tints), "cream")
    for x in (-38.0, -33.0, -26.0, -21.0):
        pallet(b, g_st, x, 27.0, 0.0, top=False)
        wrapped_stack(b, g_st, x, 27.0, 0.5, 3.2, 3.0, rng.uniform(3.0, 5.5), rng.choice(tints), "cream")
    # office (Gold key room): desk, chair, prize-cereal shelf, filing cabinet
    cbox(b, -40.0, 27.0, MEZZ_Z, -32.0, 30.5, MEZZ_Z + 3.2, 0.08, F(g_o, "walnut"))
    cbox(b, -37.0, 26.0, MEZZ_Z, -35.0, 27.5, MEZZ_Z + 1.9, 0.3, F(g_o, "plastic", "coral"))
    cbox(b, -39.6, 28.4, MEZZ_Z + 3.2, -38.0, 29.6, MEZZ_Z + 4.4, 0.1, F(g_o, "enamel", "mint"))
    for i in range(4):
        cbox(b, -29.5, 30.0, MEZZ_Z + i * 1.6, -26.5, 32.3, MEZZ_Z + (i + 1) * 1.6 - 0.05, 0.05, F(g_o, "enamel", "sky"),
             bottom=True)

    def prize(bb, z, li):
        for kk in range(6):
            addg(bb, food_cereal_box(tint="gold_key" if (kk + li) % 2 == 0 else "butter", band="cherry", lod=1, s=0.9),
                 g_o, at=(-4.0 + kk * 1.6, 0.0, z))
    put(b, shelf_unit(g_o, 10.0, 1.8, 7.5, [0.4, 2.8, 5.2, 7.5], "walnut", None, "brass", prize), at=(-20.5, 31.3, MEZZ_Z))
    ceiling_light(b, g_o, -28.0, 28.5, 17.5, L=8.0)
    for x in (-33.5, -22.5, -4.0, 8.0):
        for y in (-12.0, 4.0):
            pendant(b, g_d, x, y, 19.6, drop=2.5, tint="white", r=1.3)
    # yard dressing: pallet stacks, recycling bins
    for (x, y, n) in ((40.0, -26.0, 3), (40.0, 22.0, 2), (40.0, 26.0, 4)):
        for i in range(n):
            pallet(b, g_y, x, y, i * 0.5, w=3.6, d=3.4, top=(i == n - 1))
    for y, t in ((4.0, "leaf"), (8.0, "sky")):
        cbox(b, 39.6, y - 1.6, 0, 43.2, y + 1.6, 4.2, 0.2, F(g_y, "enamel", t))
        cbox(b, 39.5, y - 1.7, 4.2, 43.3, y + 1.7, 4.6, 0.12, F(g_y, "plastic", "charcoal"), bottom=True)
    # E facade mural (yard side, upper storey): painted cereal hoops + a milk-splash wave, weathered paint on stucco
    rr = random.Random(21)
    cols = ["#E9B65A", "#E8806A", "#8FD3BC", "#8EC5E8", "#F4A6BE"]
    spots = [(-30.0, 19.0, 2.0), (-24.0, 22.6, 1.5), (-17.0, 18.8, 1.7), (-12.0, 23.0, 1.2), (12.0, 23.0, 1.3),
             (17.0, 18.9, 1.8), (23.5, 22.6, 1.5), (29.5, 19.2, 1.9)]
    for i, (y, z, R) in enumerate(spots):
        n = 18
        o = [(y + R * math.cos(2 * math.pi * k / n), z + R * math.sin(2 * math.pi * k / n)) for k in range(n)]
        w = 0.42 * R
        inn = [(y + (R - w) * math.cos(2 * math.pi * k / n), z + (R - w) * math.sin(2 * math.pi * k / n)) for k in range(n)]
        fam = F(g_mu, "plaster", cols[i % len(cols)])
        for k in range(n):
            k2 = (k + 1) % n
            b.face([(16.04, o[k][0], o[k][1]), (16.04, o[k2][0], o[k2][1]), (16.04, inn[k2][0], inn[k2][1]),
                    (16.04, inn[k][0], inn[k][1])], fam, None, (1, 0, 0))
    n = 32
    for k in range(n):
        ya, yb = -32.0 + 64.0 * k / n, -32.0 + 64.0 * (k + 1) / n
        za = 17.65 + 0.45 + 0.35 * math.sin(ya * 0.35)
        zb = 17.65 + 0.45 + 0.35 * math.sin(yb * 0.35)
        b.face([(16.035, ya, 17.65), (16.035, yb, 17.65), (16.035, yb, zb), (16.035, ya, za)], F(g_mu, "plaster", "white"),
               None, (1, 0, 0))
    # loading dock bumpers (rubber on steel back plates, bolt heads) + dock lamps
    for yc in ROLLS:
        for yb in (yc - 7.4, yc + 6.4):
            cbox(b, 16.0, yb - 0.1, 0.4, 16.12, yb + 1.1, 3.2, 0.02, F(g_dk, "steel"), bottom=True)
            cbox(b, 16.1, yb, 0.6, 17.2, yb + 1.0, 3.0, 0.12, F(g_dk, "rubber"), bottom=True)
            for zz in (0.8, 2.8):
                for yy in (yb + 0.05, yb + 0.95):
                    sphere(b, 16.14, yy, zz, 0.06, 0.06, 0.06, 6, 3, F(g_dk, "iron"))
        for dy in (-8.4, 8.4):
            rod(b, (16.0, yc + dy, 11.0), (17.4, yc + dy, 11.6), 0.08, 5, F(g_dk, "iron"))
            lathe(b, 17.4, yc + dy, [(11.2, 0.45), (11.5, 0.42), (11.9, 0.15)], 10, F(g_dk, "enamel", "navy"))
            sphere(b, 17.4, yc + dy, 11.2, 0.3, 0.3, 0.12, 8, 3, GLOW("#FFE2B0"))
    # rooftop: turbine vents + HVAC units
    for x, y in ((-36.0, 18.0), (-28.0, 26.0), (-12.0, 22.0), (-2.0, -14.0), (6.0, 26.0), (-40.0, -2.0)):
        cyl(b, x, y, TOP, TOP + 1.2, 0.55, 10, F(g_rf, "steel"))
        lathe(b, x, y, [(TOP + 1.2, 0.95), (TOP + 1.9, 1.0), (TOP + 2.4, 0.75), (TOP + 2.7, 0.0)], 14, F(g_rf, "steel"))
        for k in range(7):
            a = 2 * math.pi * k / 7
            rod(b, (x + 0.97 * math.cos(a), y + 0.97 * math.sin(a), TOP + 1.25),
                (x + 0.85 * math.cos(a + 0.5), y + 0.85 * math.sin(a + 0.5), TOP + 2.35), 0.05, 3, F(g_rf, "iron"), caps=False)
    for x, y in ((-8.0, 2.0), (-38.0, 14.0)):
        cbox(b, x - 2.5, y - 2.0, TOP, x + 2.5, y + 2.0, TOP + 3.0, 0.15, F(g_rf, "enamel", "cream"))
        bx(b, x - 2.2, y - 1.7, TOP + 3.0, x + 2.2, y + 1.7, TOP + 3.05, F(g_rf, "grille"), "+z")
        cyl(b, x, y, TOP + 3.05, TOP + 3.2, 1.3, 14, F(g_rf, "iron"))
        cbox(b, x - 2.55, y - 2.05, TOP, x + 2.55, y + 2.05, TOP + 0.3, 0.05, F(g_rf, "steel"), bottom=True)
    # rooftop hero sign: giant cereal bowl with a spoon + board
    sg = MB()
    for x in (-14.0, 0.0, 14.0):
        cbox(sg, x - 0.4, -0.4, 0, x + 0.4, 0.4, 6.0, 0.06, F(g_s, "enamel", "navy"))
        rod(sg, (x, 0.3, 0.2), (x, 3.0, 0.2), 0.18, 6, F(g_s, "iron"))
    cbox(sg, -16.0, -0.8, 1.4, 16.0, -0.2, 5.6, 0.1, F(g_s, "enamel", "cream"), bottom=True)
    plates.append(dict(centre=None, local=(0.0, -0.82, 3.5), size=(31.0, 3.8), normal=(0, -1, 0), text="CRUNCHTIME",
                       sub="roof"))
    for k in range(30):
        x = -15.6 + k * 31.2 / 29
        sphere(sg, x, -0.9, 5.8, 0.16, 0.16, 0.16, 6, 3, GLOW("#FFE6A0"))
    bw = MB()
    for a in (0.0, 2.1, 4.2):
        cbox(bw, 3.0 * math.cos(a) - 0.4, 3.0 * math.sin(a) - 0.4, 0, 3.0 * math.cos(a) + 0.4, 3.0 * math.sin(a) + 0.4, 5.0,
             0.05, F(g_s, "enamel", "navy"))
    lathe(bw, 0, 0, [(5.0, 2.6), (5.3, 4.6), (6.6, 6.4), (8.6, 7.6), (10.6, 8.0), (10.9, 7.7)], 24,
          F(g_s, "enamel", "sky"), cap=True, cap_fam=F(g_s, "frosting", "white"))
    rr = random.Random(12)
    for i in range(34):
        a, d = rr.uniform(0, 6.28), 6.6 * math.sqrt(rr.random())
        sub = MB()
        torus(sub, 0, 0, 0, 0.55, 0.26, 10, 5, lambda u, v: F(g_s, "cookie", "#E9B65A"))
        put(bw, sub, tilt=rr.uniform(0, 80), yaw=rr.uniform(0, 360),
            at=(d * math.cos(a), d * math.sin(a), 10.9 + 0.3 * rr.random()))
    rod(bw, (-1.0, 0.5, 10.6), (-6.0, 3.0, 16.0), 0.35, 8, F(g_s, "steel"))
    sphere(bw, -0.6, 0.3, 10.9, 1.4, 1.0, 0.35, 12, 5, F(g_s, "steel"))
    sg.faces += xform_at(bw, (0.0, 8.0, 0.0)).faces
    put(b, sg, at=(-14.0, -28.0, TOP))
    return b, plates


def xform_at(mb, at):
    return GP.xform(mb, origin=at)


CEREAL_FITOUT_BOXES = [("Reception", -26.0, -28.3, 0, -14.0, -24.7, 3.6), ("Pyramid", -0.2, -29.6, 0, 8.2, -27.4, 9.8),
                       ("RackW", -41.0, -16.0, 0, -37.0, 14.0, 14.5), ("RackM", -30.0, -16.0, 0, -26.0, 14.0, 14.5),
                       ("RackE", -19.0, -16.0, 0, -15.0, 14.0, 14.5), ("MezzDeck", -42.5, 18.0, MEZZ_Z - 0.8, -6.0, 32.5, MEZZ_Z),
                       ("MezzRail", -42.5, 18.0, MEZZ_Z, -11.2, 18.4, MEZZ_Z + 3.5),
                       ("FenceFront", 16.4, -35.0, 0, 44.6, -34.2, 8.4), ("FenceSide", 44.2, -35.0, 0, 45.0, 35.0, 8.4),
                       ("FenceBackE", 38.0, 34.2, 0, 45.0, 35.0, 8.4), ("FenceBackW", 16.0, 34.2, 0, 24.0, 35.0, 8.4),
                       ("YardPallets", 38.2, 20.3, 0, 41.8, 27.7, 2.0)]
CEREAL_WEDGES = [dict(name="Stair", size=[5.0, MEZZ_Z, 13.0], offset=[-8.5, MEZZ_Z / 2, -11.5],
                      note="WedgePart rising toward Roblox -Z (north, Blender +Y): rotate yaw 180 so the high end faces -Z")]


# =============================================================== gameplay anchors (Blender, shop-local)
# SnackSpawn: (x, y, z, room, in_closet). z = top of the surface the pickup rests on.
ANCHORS = {
    "donuts": dict(
        snack=[(-1.0, -4.5, 4.62, "Sales", False), (9.0, -4.5, 4.62, "Sales", False), (-6.0, 1.65, 3.25, "Sales", False),
               (-2.0, 1.65, 5.25, "Sales", False), (16.0, 1.65, 3.25, "Sales", False), (22.0, 1.65, 5.25, "Sales", False),
               (-6.0, -15.0, 4.4, "Sales", False), (-8.0, 17.5, 3.0, "Kitchen", False), (4.0, 14.0, 3.47, "Kitchen", False),
               (10.0, 14.0, 3.47, "Kitchen", False), (-24.0, 21.3, 2.62, "Closet", True), (-18.0, 21.3, 4.62, "Closet", True),
               (-14.5, 21.3, 2.62, "Closet", True), (-26.3, 15.0, 4.62, "Closet", True)],
        alarm=[(-17.0, -12.0), (6.0, 5.2), (-20.0, 5.2), (18.0, 19.5)],
        night=[((-10.8, 21.8, 11.0), (5.0, 9.0, 0.0)), ((26.6, -21.6, 11.0), (4.0, -8.0, 0.0))],
        bell=[((-27.5, -6.0, 8.5), "W wall inside, near the front door"), ((14.0, 22.5, 8.5), "N wall, by the back exit")],
        hide=[("Counter", (21.5, -3.5, 0.0), (3.0, 4.0, 4.0), "behind the register counter (counter end, worker side)"),
              ("Sacks", (-19.0, 9.5, 0.0), (3.0, 3.0, 4.0), "between the flour sacks and the box stack, dry storage")],
        closet=dict(room=((-27.5, 12.5), (-12.5, 22.5)), h=13.0, key="Green", door_mesh="gp_pantry_door_green",
                    door_pivot=(-19.0, 11.5, 0.0), door_yaw=0.0, opening=(6.4, 8.4)),
        worker=((8.0, -0.6, 0.0), (0.0, -1.0, 0.0)),
        entrance=((-21.5, -16.5, 0.0), "chamfered corner door, 8 wide"), exit=((18.0, 24.2, 0.0), "N wall, 8 wide, to the back lane"),
        route=[(-21.5, -16.5), (-12.0, -10.0), (-14.0, -1.0), (-20.0, 3.0), (-15.0, 8.0), (-12.0, 7.5), (6.0, 8.0),
               (16.0, 12.0), (18.0, 22.0), (18.0, 27.0)],
        key_spawn=[(-3.5, 21.2, 3.42)], crate_spawn=[(24.0, -18.0, 0.0)],
        ingredient=[(-15.0, 3.8 + 2.4, 3.0), (13.0, 19.0, 0.0), (11.5, 13.0, 3.47), (-13.8, 17.0, 0.0)],
        instances=[("gp_bakery_flour_sacks", (-24.0, 7.5, 0.0), 0.0, "dry storage (6 x 3 x 8)")],
        pads=3, nightlights=2),
    "creamery": dict(
        snack=[(-8.0, -5.5, 3.36, "Parlor", False), (5.0, -5.5, 3.36, "Parlor", False), (23.0, -15.0, 3.62, "Parlor", False),
               (23.0, -9.0, 3.62, "Parlor", False), (-18.0, 0.4, 3.62, "Parlor", False), (6.0, 0.4, 3.62, "Parlor", False),
               (-25.0, -16.0, 3.16, "Parlor", False), (5.0, 7.3, 3.62, "Prep", False), (-26.2, 8.0, 2.82, "Prep", False),
               (0.0, 21.0, 3.62, "Prep", False), (16.0, 21.0, 2.62, "Freezer", True), (22.0, 21.0, 4.62, "Freezer", True),
               (26.0, 13.0, 2.62, "Freezer", True), (26.0, 16.5, 4.62, "Freezer", True)],
        alarm=[(0.0, -19.0), (-6.0, 4.0), (-16.0, 20.0), (20.0, 7.5), (18.0, -2.0)],
        night=[((-27.0, -22.0, 11.0), (2.0, -5.0, 0.0)), ((-27.0, 22.0, 11.0), (0.0, 10.0, 0.0))],
        bell=[((8.0, -22.5, 8.5), "S wall inside, by the front door"), ((-23.0, 22.5, 8.5), "N wall, by the staff exit")],
        hide=[("Counter", (26.2, -11.5, 0.0), (2.4, 4.0, 12.0), "behind the sundae bar (E wall gap)"),
              ("Booth", (-24.8, -16.0, 0.0), (4.6, 3.0, 3.0), "under the south booth table")],
        closet=dict(room=((12.0, 10.0), (27.5, 22.5)), h=13.0, key="Purple", door_mesh="gp_pantry_door_purple",
                    door_pivot=(20.0, 9.0, 0.0), door_yaw=0.0, opening=(6.4, 8.4)),
        worker=((0.0, -1.8, 0.0), (0.0, -1.0, 0.0)),
        entrance=((0.0, -26.0, 0.0), "S wall centre, 8 wide double doors"), exit=((-16.0, 24.2, 0.0), "N wall, 8 wide"),
        route=[(0.0, -26.0), (0.0, -14.0), (-14.0, -2.5), (-6.0, 0.0), (-6.0, 5.0), (-14.0, 12.0), (-16.0, 22.0),
               (-16.0, 27.0)],
        key_spawn=[(-26.2, 14.0, 5.12)], crate_spawn=[(18.0, 3.6, 0.0)],
        ingredient=[(2.0, 7.0, 3.62), (8.0, 21.0, 3.62), (-26.2, 4.5, 0.52), (16.0, 8.0, 4.8)],
        instances=[], pads=5, nightlights=2),
    "cereal": dict(
        snack=[(-20.0, -26.5, 3.62, "Lobby", False), (4.0, -28.5, 10.4, "Lobby", False), (-36.5, -12.0, 1.1, "Floor", False),
               (-30.5, 2.0, 1.1, "Floor", False), (-25.5, -8.0, 1.1, "Floor", False), (-19.5, 10.0, 1.1, "Floor", False),
               (-14.5, -4.0, 1.1, "Floor", False), (6.0, -16.0, 4.0, "Floor", False), (10.0, 0.0, 4.0, "Floor", False),
               (-33.0, 27.0, 4.0, "UnderMezz", False), (34.0, 22.0, 1.6, "Yard", False),
               (-36.0, 28.7, MEZZ_Z + 3.22, "Office", True), (-20.5, 31.3, MEZZ_Z + 2.82, "Office", True),
               (-18.0, 31.3, MEZZ_Z + 5.22, "Office", True), (-28.0, 31.2, MEZZ_Z + 6.4, "Office", True)],
        alarm=[(-5.0, -20.0), (-32.5, 0.0), (-21.5, 0.0), (-8.5, 4.0), (12.0, -14.0), (12.0, 12.0), (-19.0, 20.5)],
        night=[((14.0, -21.0, 18.0), (-20.0, 0.0, 0.0)), ((-42.0, 17.0, 18.0), (-20.0, -5.0, 0.0)),
               ((44.0, 0.0, 8.0), (28.0, 0.0, 0.0))],
        bell=[((-22.0, -22.5 - 0.5, 9.0), "P1 lobby side, over the warehouse door"), ((14.4, 0.0, 9.0), "E wall inside between the roll doors"),
              ((16.0, 24.0, 6.0), "E wall outside, yard")],
        hide=[("Rack", (-22.5, -12.0, 0.0), (3.0, 4.0, 5.0), "between racks, behind the low pallet stacks"),
              ("Crates", (41.0, -8.0, 0.0), (4.0, 4.0, 8.0), "behind the gp_dock_crate stack in the yard"),
              ("UnderMezz", (-29.5, 30.5, 0.0), (5.0, 3.0, 6.0), "under the mezzanine behind the pallets")],
        closet=dict(room=((-42.5, 24.5), (-14.5, 32.5)), h=8.5, floor=MEZZ_Z, key="Gold", door_mesh="gp_pantry_door_gold",
                    door_pivot=(-19.0, 23.5, MEZZ_Z), door_yaw=0.0, opening=(6.4, 8.0)),
        worker=((-20.0, -23.6, 0.0), (0.0, -1.0, 0.0)),
        entrance=((-32.0, -36.0, 0.0), "S wall office door, 8 wide double doors"),
        exit=((31.0, 36.0, 0.0), "yard back gate (14 wide) to the back lane; also the N wall door (LOADING) at x 2"),
        route=[(-32.0, -36.0), (-30.0, -28.0), (-5.0, -24.0), (-5.0, -18.0), (4.0, -14.0), (14.0, -14.0), (22.0, -14.0),
               (31.0, 0.0), (31.0, 30.0), (31.0, 36.0)],
        key_spawn=[(-8.5, -28.0, 0.0), (-40.0, 30.0, 0.0)], crate_spawn=[(30.0, -20.0, 0.0), (8.0, 20.0, 0.0)],
        ingredient=[(-36.5, 8.0, 1.1), (-25.5, 12.0, 1.1), (37.0, 10.0, 0.0), (-10.0, 28.0, 0.0)],
        instances=[("gp_dock_crate", (41.0, -10.0, 0.0), 0.0, "yard crate stack"), ("gp_dock_crate", (41.0, -6.0, 0.0), 8.0, ""),
                   ("gp_dock_crate", (41.0, -8.0, 4.0), -5.0, ""), ("gp_dock_crate", (37.0, 14.0, 0.0), 15.0, "yard"),
                   ("dh_cereal_pallet_mover", (0.0, 4.0, 0.0), 0.0, "parked in the open floor, forks toward the racks"
                    " (separate mesh; can be re-parked)")],
        pads=7, nightlights=3),
}
SHOPS = [DONUT, CREAMERY, CEREAL]
FITOUT = {"donuts": (donut_fitout, DONUT_FITOUT_BOXES, "Donuts"), "creamery": (creamery_fitout, CREAMERY_FITOUT_BOXES, "Creamery"),
          "cereal": (cereal_fitout, CEREAL_FITOUT_BOXES, "Cereal")}
BUDGET = {"shell": 16000, "fitout_donuts": 25000, "fitout_creamery": 22000, "fitout_cereal": 30000, "loot": 1800,
          "mover": 4500}
DOORS_MIN, CEIL_MIN = 6.0, 7.0
COLLISION_MAX = 40


# =============================================================== build + checks (pure Python)
def rb(p):
    return [round(p[0], 3), round(p[2], 3), round(-p[1], 3)]


def shell_mb(sp, lod):
    mb, plates, boxes = build_shell(sp, lod)
    return IC.split_groups(IC.restyle(mb), MESHPART_MAX), plates, boxes


def roof_plate_world(pl, sp_id):
    """Fitout rooftop plates are given in the sign's local frame: transform with the sign placement."""
    place = {"donuts": ((-14.5, -11.5, TOP), -45.0), "creamery": ((0.0, -16.0, TOP), 0.0),
             "cereal": ((-14.0, -28.0, TOP), 0.0)}[sp_id]
    (ox, oy, oz), yaw = place
    a = math.radians(yaw)
    x, y, z = pl["local"]
    n = pl["normal"]
    c = (ox + x * math.cos(a) - y * math.sin(a), oy + x * math.sin(a) + y * math.cos(a), oz + z)
    nn = (n[0] * math.cos(a) - n[1] * math.sin(a), n[0] * math.sin(a) + n[1] * math.cos(a), 0.0)
    return dict(centre=c, size=pl["size"], normal=nn, text=pl["text"])


def build_all():
    res = {}
    for sp in SHOPS:
        m0, pl0, bx0 = shell_mb(sp, 0)
        m1, _, _ = shell_mb(sp, 1)
        fn, fboxes, fam = FITOUT[sp["id"]]
        fm, fpl = fn()
        fpl = [roof_plate_world(p, sp["id"]) if p.get("local") else p for p in fpl]
        boxes = bx0 + [(n, x0, y0, z0, x1, y1, z1, 0.0) for n, x0, y0, z0, x1, y1, z1 in fboxes]
        res[sp["id"]] = dict(shell0=m0, shell1=m1, fitout=fm, plates=pl0 + fpl, boxes=boxes, fam=fam)
    res["loot"] = {n: f() for n, f, _, _ in LOOT}
    res["mover"] = pallet_mover()
    return res


def checks(res):
    errs, warns, rows = [], [], {}
    for sp in SHOPS:
        r = res[sp["id"]]
        t0, t1, tf = r["shell0"].tris(), r["shell1"].tris(), r["fitout"].tris()
        g0 = K.groups_of(r["shell0"])
        gf = {k: sum(len(f[0]) - 2 for f in v) for k, v in GP.split_groups(r["fitout"]).items()}
        rows[sp["id"]] = dict(shell_lod0=t0, shell_lod1=t1, fitout_lod0=tf, shell_meshparts=len(g0), fitout_meshparts=len(gf),
                              collision_boxes=len(r["boxes"]), plates=len(r["plates"]))
        if t0 > BUDGET["shell"]:
            errs.append("%s shell %d > %d" % (sp["id"], t0, BUDGET["shell"]))
        if tf > BUDGET["fitout_" + sp["id"]]:
            errs.append("%s fitout %d > %d" % (sp["id"], tf, BUDGET["fitout_" + sp["id"]]))
        if max(g0.values()) > MESHPART_MAX + 300:
            errs.append("%s shell MeshPart %d tris" % (sp["id"], max(g0.values())))
        if len(r["boxes"]) > COLLISION_MAX:
            errs.append("%s collision %d > %d" % (sp["id"], len(r["boxes"]), COLLISION_MAX))
        if sp["ceil"] < CEIL_MIN:
            errs.append("%s ceiling %.1f < %.1f" % (sp["id"], sp["ceil"], CEIL_MIN))
        for i, ops in sp["edges"].items():
            for k, ua, ub, za, zb, *_ in ops:
                if k in ("door", "exit", "roll") and (ub - ua < DOORS_MIN or zb < 8.0):
                    errs.append("%s edge %d %s %.1f x %.1f too small" % (sp["id"], i, k, ub - ua, zb))
        for pt in sp.get("parts", []):
            for hole in pt[5]:
                if hole[0] in ("door", "key") and hole[2] - hole[1] < DOORS_MIN:
                    errs.append("%s %s doorway %.1f < %.1f" % (sp["id"], pt[0], hole[2] - hole[1], DOORS_MIN))
        lw, ld = sp["lot_size"]
        bb = H.bounds(r["shell0"])
        fb = GP.bounds_of(r["fitout"].faces)
        for nm, (lo, hi) in (("shell", ((bb["x"][0], bb["y"][0]), (bb["x"][1], bb["y"][1]))), ("fitout", (fb[0][:2], fb[1][:2]))):
            if lo[0] < -lw / 2 - 1.8 or hi[0] > lw / 2 + 1.8 or lo[1] < -ld / 2 - 3.6 or hi[1] > ld / 2 + 0.6:
                errs.append("%s %s leaves the %dx%d lot: x %.1f..%.1f y %.1f..%.1f" % (sp["id"], nm, lw, ld, lo[0], hi[0], lo[1], hi[1]))
        an = ANCHORS[sp["id"]]
        cl = an["closet"]["room"]
        if not any(s[4] for s in an["snack"]):
            errs.append("%s has no closet loot" % sp["id"])
        for s in an["snack"]:
            if s[4] and not (cl[0][0] < s[0] < cl[1][0] and cl[0][1] < s[1] < cl[1][1]):
                errs.append("%s closet spawn %s outside the closet" % (sp["id"], s[:2]))
    for n, mb in res["loot"].items():
        t = mb.tris()
        lo, hi = GP.bounds_of(mb.faces)
        ext = max(hi[i] - lo[i] for i in range(3))
        rows[n] = dict(tris=t, size=[round(hi[0] - lo[0], 2), round(hi[2] - lo[2], 2), round(hi[1] - lo[1], 2)])
        if t > BUDGET["loot"]:
            errs.append("%s %d > %d" % (n, t, BUDGET["loot"]))
        if not 0.8 <= ext <= 2.6:
            errs.append("%s size %.2f outside snack range" % (n, ext))
    rows["dh_cereal_pallet_mover"] = dict(tris=res["mover"].tris())
    if res["mover"].tris() > BUDGET["mover"]:
        errs.append("pallet mover %d > %d" % (res["mover"].tris(), BUDGET["mover"]))
    return errs, warns, rows


def _mb(faces):
    m = MB()
    m.faces = list(faces)
    return m


def atlas_area(mb):
    """Surface that gets its own atlas islands (glossy low-detail sources and undersides go to swatch cells)."""
    a = 0.0
    for pts, fam, _ in mb.faces:
        src = GP.parse(fam)[1]
        if src == "glow" or src in GP.LOWDETAIL_SRC:
            continue
        n = K._norm(K._newell(pts))
        if n[2] < -0.7:
            continue
        a += GP.face_area(pts)
    return a


def run_dry():
    res = build_all()
    errs, warns, rows = checks(res)
    print("Downtown heists (dry run)")
    for k, r in rows.items():
        print("  %-26s %s" % (k, r))
    for sp in SHOPS:
        f = res[sp["id"]]["fitout"]
        if sp["id"] == "cereal":
            parts = GP.split_groups(f)
            a1 = sum(atlas_area(_mb(v)) for k, v in parts.items() if k.rstrip("0123456789") in CEREAL_A)
            a2 = sum(atlas_area(_mb(v)) for k, v in parts.items() if k.rstrip("0123456789") not in CEREAL_A)
            a2 += atlas_area(res["mover"])
            print("  cereal racks atlas area %.0f, ext atlas area %.0f" % (a1, a2))
        area = atlas_area(f) + (atlas_area(res["mover"]) if sp["id"] == "cereal" else 0)
        print("  %-9s fitout groups %s" % (sp["id"], {k: sum(len(x[0]) - 2 for x in v) for k, v in GP.split_groups(f).items()}))
        print("  %-9s baked area %7.0f sq studs -> ~%.1f px/stud at 1024" % (sp["id"], area, math.sqrt(1024 * 1024 * 0.6 / area)))
    for shop in ("donuts", "creamery", "cereal"):
        la = sum(GP.baked_area(res["loot"][n]) for n, _, s, _ in LOOT if s == shop)
        print("  loot %-8s baked area %.0f -> ~%.1f px/stud at 512" % (shop, la, math.sqrt(512 * 512 * 0.6 / la)))
    for w in warns:
        print("  warn:", w)
    print("  checks:", "; ".join(errs) or "all ok")
    return bool(errs)


# =============================================================== Blender
def glass_material():
    import bpy
    m = bpy.data.materials.get("dh_glass")
    if m:
        return m
    m = bpy.data.materials.new("dh_glass")
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.85, 0.93, 0.96, 1.0)
    bs.inputs["Roughness"].default_value = 0.05
    bs.inputs["Alpha"].default_value = 0.22
    try:
        m.surface_render_method = "BLENDED"
    except (AttributeError, TypeError):
        try:
            m.blend_method = "BLEND"
        except (AttributeError, TypeError):
            pass
    return m


def unbaked(g):
    return g.startswith("Glow") or g.startswith("Glass")


def text_mesh(body, width, fam):
    """Blender text -> flat lettering mesh in the XZ plane facing -Y, centred, scaled to `width`."""
    import bpy
    cu = bpy.data.curves.new("_lbl", "FONT")
    cu.body = body
    cu.size = 1.0
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.resolution_u = 2
    ob = bpy.data.objects.new("_lbl", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    sc = width / max(1e-6, max(xs) - min(xs))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    b = MB()
    for p in me.polygons:
        b.face([((me.vertices[i].co.x - cx) * sc, 0.0, (me.vertices[i].co.y - cy) * sc) for i in p.vertices], fam, None,
               (0, -1, 0))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return b


def add_labels(res):
    for n, body, at, width, tint in LABELS:
        put(res["loot"][n], text_mesh(body, width, F("Body", "sign", tint)), at=at)


def make_fitout_objects(name, mb, coll, src_dir, offset):
    import bpy
    objs = {}
    for g, faces in GP.split_groups(mb).items():
        o = GP.make_object("%s_%s" % (name, g), faces, coll, src_dir)
        if g.startswith("Glass"):
            o.data.materials.clear()
            o.data.materials.append(glass_material())
        o.location = offset
        objs[g] = o
    bpy.context.view_layer.update()
    return objs


def texture_mb(sizes):
    return round(sum(s * s * 4 * 4 / 3.0 / 2 ** 20 for s in sizes), 2)


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    folder = os.path.join(out, NAME)
    tex_dir = os.path.join(folder, "textures")
    crumb_tex = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    isl_tex = os.path.join(out, "island_city", "textures")
    src_dir = os.path.join(out, "gameplay_props", "_src_textures")
    os.makedirs(tex_dir, exist_ok=True)
    pbr_bake.clear_scene()
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    K.generate_textures(crumb_tex, reuse=True)
    IC.generate_textures(isl_tex, regen=False)
    for fam, files in IC.TEXFILES.items():
        for key, f in files.items():
            K.TEXSETS[fam][key] = os.path.join(isl_tex, f)
    IC.tint_wall_materials(crumb_tex)
    GP.gen_sources(src_dir, False)
    print("[bake] device", GP.setup_gpu(args.cpu))
    res = build_all()
    add_labels(res)
    errs, warns, rows = checks(res)
    only = set(args.only.split(",")) if args.only else {"donuts", "creamery", "cereal", "loot"}
    OFF = {"donuts": (0.0, 0.0, 0.0), "creamery": (90.0, 0.0, 0.0), "cereal": (200.0, 0.0, 0.0)}
    shells, fitouts, fam_objs, colls = {}, {}, {f: [] for f in FAMILIES}, {}
    for sp in SHOPS:
        sid = sp["id"]
        if sid not in only:
            continue
        r = res[sid]
        coll = H.make_collection("dh_" + sid)
        colls[sid] = coll
        s0 = K.build_objects(r["shell0"], "dh_%s_shell" % sid, coll, crumb_tex)
        s1 = K.build_objects(r["shell1"], "dh_%s_shell" % sid, coll, crumb_tex, suffix="_LOD1")
        for o in list(s0.values()) + list(s1.values()):
            o.location = OFF[sid]
        H.hide(list(s1.values()))
        shells[sid] = (s0, s1)
        fo = make_fitout_objects("dh_%s_fitout" % sid, r["fitout"], coll, src_dir, OFF[sid])
        fitouts["dh_%s_fitout" % sid] = (coll, fo)
        for g, o in fo.items():
            if unbaked(g):
                continue
            fam = r["fam"]
            if sid == "cereal" and g.rstrip("0123456789") not in CEREAL_A:
                fam = "CerealExt"
            fam_objs[fam].append(o)
    if "cereal" in only:
        coll = colls["cereal"]
        mv = make_fitout_objects("dh_cereal_pallet_mover", res["mover"], coll, src_dir, (OFF["cereal"][0], 4.0, 0.0))
        fitouts["dh_cereal_pallet_mover"] = (coll, mv)
        fam_objs["CerealExt"].extend(o for g, o in mv.items() if not unbaked(g))
    if "loot" in only:
        coll = H.make_collection("dh_loot")
        for i, (n, _, shop, _) in enumerate(LOOT):
            lo = make_fitout_objects(n, res["loot"][n], coll, src_dir, (-100.0 + i * 6.0, -120.0, 0.0))
            fitouts[n] = (coll, lo)
            fam_objs[LOOT_FAMILY[shop]].extend(o for g, o in lo.items() if not unbaked(g))
    bpy.context.view_layer.update()
    fam_info = {}
    for fam in FAMILIES:
        objs = fam_objs[fam]
        if not objs:
            continue
        culled = GP.cull_buried(objs)
        keep_sw = GP.swatch_faces
        if fam.startswith("Loot"):
            GP.swatch_faces = lambda o: set()
        try:
            sw = GP.unwrap_family(objs)
        finally:
            GP.swatch_faces = keep_sw
        dens, fill = GP.texel_density(objs, MAPS[fam]["Color"], sw)
        GP.MAP_SIZE = dict(MAPS[fam])
        paths = GP.bake_family(fam, objs, tex_dir, args.bake_samples)
        newp = {}
        for k, p in paths.items():
            q = os.path.join(tex_dir, "dh_%s_%s.png" % (TEXNAME[fam], k))
            if os.path.exists(q):
                os.remove(q)
            os.replace(p, q)
            newp[k] = q
        mat = GP.family_material(fam, newp)
        mat.name = "dh_%s_PBR" % TEXNAME[fam]
        for o in objs:
            GP.finalize_uv(o, mat)
        fam_info[fam] = dict(px_per_stud=dens, uv_fill=fill, culled_faces=culled,
                             maps={k: os.path.relpath(v, folder) for k, v in newp.items()},
                             memory_mb=texture_mb([MAPS[fam][k] for k in newp]))
        print("[family] %s: %d objects, %.1f px/stud" % (fam, len(objs), dens))
    # LOD1 + export
    paths_fbx, centres = {}, []
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    for sid, (s0, s1) in shells.items():
        for o in list(s0.values()) + list(s1.values()):
            o.location = (0, 0, 0)
        bpy.context.view_layer.update()
        for o in list(s0.values()) + list(s1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        n = "dh_%s_shell" % sid
        p0, p1 = os.path.join(folder, n + ".fbx"), os.path.join(folder, n + "_LOD1.fbx")
        K.export_objects(list(s0.values()), p0, embed=False)
        K.export_objects(list(s1.values()), p1, embed=False)
        paths_fbx[n], paths_fbx[n + "_LOD1"] = p0, p1
        rows[sid].update(shell_tris_lod0=t(s0), shell_tris_lod1=t(s1))
        centres += H.part_entries(res[sid]["shell0"], n)
    lods = {}
    for n, (coll, o0) in fitouts.items():
        for o in o0.values():
            o.location = (0, 0, 0)
        bpy.context.view_layer.update()
        o1 = {g: pbr_bake.make_lod(o, 0.5 if K.tri_count(o) > 60 else 1.0) for g, o in o0.items()}
        H.hide(list(o1.values()))
        lods[n] = o1
        for o in list(o0.values()) + list(o1.values()):
            errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        p0, p1 = os.path.join(folder, n + ".fbx"), os.path.join(folder, n + "_LOD1.fbx")
        K.export_objects(list(o0.values()), p0, embed=False)
        K.export_objects(list(o1.values()), p1, embed=False)
        paths_fbx[n], paths_fbx[n + "_LOD1"] = p0, p1
        tl = dict(tris_lod0=t(o0), tris_lod1=t(o1), meshparts={o.name: K.tri_count(o) for o in o0.values()})
        rows.setdefault(n, {}).update(tl)
        if max(tl["meshparts"].values()) > 4000:
            errs.append("%s MeshPart > 4000" % n)
        for g, o in o0.items():
            centres.append(IC.obj_entry(o, o.name))
    write_json(folder, res, rows, fam_info, centres, paths_fbx, errs, warns)
    try:
        bpy.context.preferences.filepaths.save_version = 0          # no .blend1 backups
    except AttributeError:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, NAME + ".blend"))
    print("")
    print("Downtown heists")
    for k, r in rows.items():
        print("  %-28s %s" % (k, {kk: v for kk, v in r.items() if kk != "meshparts"}))
    print("  checks:", "; ".join(errs) or "all ok")
    if not args.no_previews:
        render_previews(out, folder, crumb_tex, shells, fitouts, res, OFF)
    return bool(errs)


def write_json(folder, res, rows, fam_info, centres, paths_fbx, errs, warns):
    note = "offsets from each shop's lot pivot (lot centre, ground); Roblox axes X east, Y up, Z south"
    H.part_centres_json(os.path.join(folder, NAME + "_PartCentres.json"), centres, note)
    col = {}
    for sp in SHOPS:
        col[sp["id"]] = dict(lot=sp["lot"], boxes=IC.rb_boxes(res[sp["id"]]["boxes"]))
    col["cereal"]["wedges"] = CEREAL_WEDGES
    col["dh_cereal_pallet_mover"] = dict(boxes=IC.rb_boxes([("Body", -1.7, -7.4, 0.0, 1.7, 3.3, 3.8)]),
                                        note="relative to the mover pivot (its placement in Layout)")
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note=note, shops=col,
                       rules="Box Parts: Anchored, Transparency 1, CanTouch false, CanQuery true (walls, partitions, counters "
                             "and racks block Ranger sight: tag the wall/partition/rack boxes VisionBlocker). Doorways are gaps "
                             "between boxes. Rotated boxes carry yaw_deg (about their own centre). Visual MeshParts never "
                             "collide (CanCollide/CanTouch/CanQuery false, CollisionFidelity Box). Loot items: Pickup runtime "
                             "models handle their own collision."), fh, indent=2)
    shops = {}
    for sp in SHOPS:
        sid, an = sp["id"], ANCHORS[sp["id"]]
        cl = an["closet"]
        (cx0, cy0), (cx1, cy1) = cl["room"]
        cz0 = cl.get("floor", 0.0)
        snack = [dict(name="SnackSpawn_%d" % (i + 1), position=rb((x, y, z)), room=room, in_closet=ic,
                      attributes=dict(ZoneId=sp["lot"].replace("heist_lot_", "zone_"), AllowGolden=ic))
                 for i, (x, y, z, room, ic) in enumerate(an["snack"])]
        shops[sid] = dict(
            display_name=sp["display"], lot=sp["lot"], zone_id=sp["lot"].replace("heist_lot_", "zone_"), tier=sp["tier"],
            lot_size_studs=list(sp["lot_size"]),
            meshes=dict(shell="dh_%s_shell" % sid, fitout="dh_%s_fitout" % sid,
                        lod1=["dh_%s_shell_LOD1" % sid, "dh_%s_fitout_LOD1" % sid],
                        atlas=(["textures/dh_cereal_* (racks + boxes: Racks, Stock)",
                                 "textures/dh_cereal_ext_* (all other fit-out groups + dh_cereal_pallet_mover)"]
                                if sid == "cereal" else "textures/dh_%s_*" % FITOUT[sid][2].lower()),
                        loot_atlas="textures/dh_%s_*" % TEXNAME[LOOT_FAMILY[sid]]),
            suggested_config=dict(squeak_pads_active=an["pads"], night_lights=an["nightlights"], pantry_key=cl["key"],
                                  note="tier between the existing zones; final odds/pads are the director's call"),
            SnackSpawn=snack,
            AlarmSlot=[dict(name="AlarmSlot_%d" % (i + 1), position=rb((x, y, 0.0)), mesh="gp_alarm_squeak_pad")
                       for i, (x, y) in enumerate(an["alarm"])],
            NightLight=[dict(name="NightLight_%d" % (i + 1), position=rb(p), look_at=rb(q), mesh="gp_night_light_head",
                             note="CFrame.lookAt(position, look_at); lamp head pivot = lamp centre")
                        for i, (p, q) in enumerate(an["night"])],
            AlarmBell=[dict(position=rb(p), note=nt, mesh="gp_alarm_bell_box", face="away from the wall")
                       for p, nt in an["bell"]],
            HideSpot=[dict(name="HideSpot_%d" % (i + 1), HideType=ht, position=rb(p), size=[s[0], s[2], s[1]], note=nt)
                      for i, (ht, p, s, nt) in enumerate(an["hide"])],
            Closet=dict(centre=rb(((cx0 + cx1) / 2, (cy0 + cy1) / 2, cz0)), size=[cx1 - cx0, cl["h"], cy1 - cy0],
                        key_colour=cl["key"], note="locked pantry room; its SnackSpawns have in_closet = true"),
            KeyDoor=dict(name="PantryDoor", position=rb(cl["door_pivot"]), yaw_deg=cl["door_yaw"], mesh=cl["door_mesh"],
                         opening_w_h=list(cl["opening"]),
                         attributes=dict(ZoneId=sp["lot"].replace("heist_lot_", "zone_"), PantryId=sid + "_closet",
                                         KeyColor=cl["key"], TapsNeeded={"Green": 3, "Purple": 4, "Gold": 5}[cl["key"]]),
                         note="pivot = PantryDoor frame on the outer face of the closet wall, LookVector into the closet "
                              "(gp_pantry_door: hinge local -X, swings 100 deg into the room)"),
            WorkerSpot=dict(position=rb(an["worker"][0]), faces=rb(an["worker"][1]),
                            note="shop-worker critter stands here behind the counter (VisionService 'Worker')"),
            EntranceFront=dict(position=rb(an["entrance"][0]), note=an["entrance"][1]),
            ExitBack=dict(position=rb(an["exit"][0]), note=an["exit"][1]),
            ExitRoute=[rb((x, y, 0.0)) for x, y in an["route"]],
            KeySpawn=[rb(p) for p in an["key_spawn"]], CrateSpawn=[rb(p) for p in an["crate_spawn"]],
            IngredientSpawn=[rb(p) for p in an["ingredient"]],
            SignPlates=[dict(centre=rb(p["centre"]), size=[round(p["size"][0], 2), round(p["size"][1], 2)],
                             normal=[round(p["normal"][0], 3), 0.0, round(-p["normal"][1], 3)], text=p["text"])
                        for p in res[sid]["plates"]],
            Instances=[dict(mesh=m, position=rb(p), yaw_deg=y, note=nt) for m, p, y, nt in an["instances"]]
                      + [dict(mesh="gp_alarm_squeak_pad", note="one per AlarmSlot (active ones visible)")],
        )
    layout = dict(
        conventions=__doc__.split("Conventions:")[1].split("Meshes per shop")[0].strip(),
        shops=shops,
        loot=[dict(mesh=n, shop=s, note=nt, family=LOOT_FAMILY[s], atlas="textures/dh_%s_*" % TEXNAME[LOOT_FAMILY[s]])
              for n, _, s, nt in LOOT],
        glow="*_Glow MeshParts: Material Neon, no SurfaceAppearance, Color = tint in the material name (gp_glow_<hex>). "
             "*_Glass MeshParts: Material Glass, Transparency 0.6, Color 221,238,242, no SurfaceAppearance (display-case "
             "and sneeze-guard glass; max 1 layer between camera and loot).",
        motion=["dh_cereal_fitout_RollDoor: tween -Z (down) 11 studs to close the roll-up doors (closing phase)",
                "dh_cereal_pallet_mover: static prop (Anchored); optional client idle bob of the beacon *_Glow",
                "Rooftop *_Glow bulbs: client chase-light pulse, off when the zone is Closing/Restocking"],
        lights="Interior PointLights at the *_Glow fixtures: Range 14-16, Brightness 0.8, 255,236,200, Shadows false; <= 8 per "
               "shop (PERF_BUDGET 7). NightLights keep their SpotLight.",
        import_checklist=[
            "Import each FBX with the repo importer preset (FBX scale 0.01 = 1 stud, -Z forward, Y up); upload each mesh once.",
            "Shell MeshParts use the SHARED island/crumbton maps already uploaded for the city (IslBase<Colour>/IslWall<Colour> "
            "tinted via SurfaceAppearance.Color: Pink #F4A2B4, Mint #97D3BB, Cream #F0E3C8; IslPlaster, IslTrim, DecoGlass, "
            "crumbton Tile/Brick, PlazaPaving). Reuse those SurfaceAppearances by ID; no new uploads for shells.",
            "Fit-out / mover / loot: upload textures/dh_<family>_*.png once per family (Color 1024 / Normal 512 / Roughness 256 / "
            "Metalness 256; loot atlases dh_loot_<shop>_* Color 512 / Normal 512). One SurfaceAppearance per family shared "
            "by every MeshPart in it. Cereal: Racks*/Stock* MeshParts use dh_cereal_*, every other cereal fit-out MeshPart "
            "and the pallet mover use dh_cereal_ext_*.",
            "Cereal shell extras on shared maps: RackFrame/Mezz/Stairs/Fence/YardKit/Facade/RollDoor = crumbton Paint atlas, "
            "Truss = IslTrim, MezzDeck = CoastWood tiling, walls IslBaseButter/IslWallButter = island wall maps tinted "
            "#F2CF7E, base band = crumbton Brick.",
            "Every visual MeshPart: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box, RenderFidelity "
            "Automatic, CastShadow off for Decor/Glow/Glass and items < 4 studs.",
            "Collision from _Collision.json (box Parts, Transparency 1) + the cereal stair WedgePart.",
            "Model per shop: <Shop>/Exterior (shell + RoofSign MeshPart, ModelStreamingMode Atomic, LevelOfDetail SLIM) and "
            "<Shop>/Interior (fit-out, markers; Atomic) so the interior streams only near the doors.",
            "Markers: invisible anchored Parts at every anchor (SnackSpawn 1x0.2x1, AlarmSlot 1.5x0.4x1.5 with the squeak "
            "pad mesh, KeySpawn, CrateSpawn, IngredientSpawn), tagged per SPEC 8.1 with the listed attributes; HideSpot = "
            "Model with an invisible box Part of the given size, tagged HideSpot.",
            "Text: invisible plate Parts (size w x h x 0.05) at SignPlates.centre, 0.05 out along normal, SurfaceGui on the "
            "outward face (names here are suggestions).",
        ],
        families=fam_info,
    )
    with open(os.path.join(folder, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    per_shop = {}
    for sp in SHOPS:
        fam = FITOUT[sp["id"]][2]
        own = fam_info.get(fam, {}).get("memory_mb", 0.0)
        if sp["id"] == "cereal":
            own = round(own + fam_info.get("CerealExt", {}).get("memory_mb", 0.0), 2)
        loot = fam_info.get(LOOT_FAMILY[sp["id"]], {}).get("memory_mb", 0.0)
        per_shop[sp["id"]] = dict(shop_atlas_mb=own, loot_atlas_mb=loot, new_total_mb=round(own + loot, 2),
                                  shared_city_maps="0 new (shell uses the already-loaded island/crumbton tiling maps)")
    report = dict(name=NAME, assets=rows, families=fam_info, texture_memory_mb=per_shop,
                  budget_note="<= ~12 MB per shop (zones stream in); RGBA8 + mips estimate (PERF_BUDGET 6)",
                  fbx_mb={k: H.fbx_size_mb(v) for k, v in paths_fbx.items()}, warnings=warns, errors=errs)
    with open(os.path.join(folder, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)


# =============================================================== previews
def render_previews(out, folder, crumb_tex, shells, fitouts, res, OFF):
    import bpy
    import bmesh
    import pbr_bake
    prev = os.path.join(out, "previews")
    tmp = os.path.join(folder, "_tmp_prev")
    os.makedirs(tmp, exist_ok=True)
    # 1. loot + mover studio tiles
    loot_names = [n for n, _, _, _ in LOOT if n in fitouts]
    tiles = []
    if loot_names:
        objs = {n: fitouts[n] for n in loot_names + (["dh_cereal_pallet_mover"] if "dh_cereal_pallet_mover" in fitouts else [])}
        backdrop, cam, lights = GP._studio_setup(512)
        scene = bpy.context.scene
        scene_objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
        hidden = {o.name: o.hide_render for o in scene_objs}
        for n in objs:
            GP._frame([n], objs, (0.55, -1.0, 0.55), scene_objs, backdrop, cam, lights)
            scene.render.filepath = os.path.join(tmp, n + ".png")
            bpy.ops.render.render(write_still=True)
            tiles.append(scene.render.filepath)
        for o in scene_objs:
            o.hide_render = hidden[o.name]
        for ob in list(backdrop.users_collection[0].objects):
            bpy.data.objects.remove(ob, do_unlink=True)
    # 2. street scene
    for sid, (s0, s1) in shells.items():
        for o in s0.values():
            o.location = OFF[sid]
            o.hide_render = False
    for n, (coll, o0) in fitouts.items():
        for o in o0.values():
            o.hide_render = n.startswith("dh_loot")
            sid = n.split("_")[1]
            o.location = OFF.get(sid, (0, 0, 0))
            if n == "dh_cereal_pallet_mover":
                o.location = (OFF["cereal"][0], 4.0, 0.0)
    cam, text, stage = H.setup_preview(crumb_tex, (-60, 270, -60, 60), sidewalk_fam=IC.PAVE)
    for sid, (s0, s1) in shells.items():
        for p in res[sid]["plates"]:
            c, nrm = p["centre"], p["normal"]
            if not p["text"] or p["text"] in ("POSTER",):
                continue
            yaw = math.atan2(-nrm[0], nrm[1]) if abs(nrm[2]) < 0.5 else 0.0
            sz = min(p["size"][1] * 0.55, p["size"][0] / max(4, len(p["text"])) * 1.6)
            ob = text(p["text"], (c[0] + OFF[sid][0] + nrm[0] * 0.08, c[1] + nrm[1] * 0.08, c[2]),
                      (math.pi / 2, 0, yaw + math.pi), sz)
    hero = []
    views = {"donuts": ((-62.0, -66.0, 18.0), (-2.0, -4.0, 16.0), 30),
             "creamery": ((90.0 - 38.0, -82.0, 14.0), (90.0, -6.0, 18.0), 30),
             "cereal": ((200.0 - 70.0, -105.0, 30.0), (200.0 + 2.0, 0.0, 14.0), 30)}
    for sid in shells:
        loc, tgt, lens = views[sid]
        hero.append(H.render_view(cam, loc, tgt, lens, os.path.join(tmp, "hero_%s.png" % sid), res=(1024, 1024)))
    pbr_bake.contact_sheet(hero + tiles, os.path.join(prev, NAME + ".png"), tile=512, cols=4)
    # 3. interiors: eye-level (roof on, preview fill lights) + cutaway (everything above the cut removed)
    fills = []
    for sid in shells:
        sp = next(s for s in SHOPS if s["id"] == sid)
        inner = IC.offset_poly(sp["poly"], -WT)
        xs, ys = [p[0] for p in inner], [p[1] for p in inner]
        for fx in (0.25, 0.75):
            for fy in (0.25, 0.75):
                ld = bpy.data.lights.new("_fill", "AREA")
                ld.energy = 2600.0 if sid != "cereal" else 6000.0
                ld.size = 12.0
                ld.color = (1.0, 0.92, 0.8)
                lo = bpy.data.objects.new("_fill", ld)
                lo.location = (OFF[sid][0] + min(xs) + (max(xs) - min(xs)) * fx, min(ys) + (max(ys) - min(ys)) * fy, sp["ceil"] - 0.5)
                stage.objects.link(lo)
                fills.append(lo)
    eye = {"donuts": ((-22.0, -18.0, 6.0), (10.0, 0.0, 4.0), 22), "creamery": ((-20.0, -20.0, 6.5), (14.0, -2.0, 3.5), 22),
           "cereal": ((10.0, -18.0, 7.0), (-24.0, 16.0, 7.0), 22)}
    ins = []
    for sid in shells:
        loc, tgt, lens = eye[sid]
        o = OFF[sid]
        ins.append(H.render_view(cam, (loc[0] + o[0], loc[1], loc[2]), (tgt[0] + o[0], tgt[1], tgt[2]), lens,
                                 os.path.join(tmp, "eye_%s.png" % sid), res=(768, 768)))
    cuts = {"donuts": 12.6, "creamery": 12.6, "cereal": 17.2}
    temp = []
    for sid, (s0, s1) in shells.items():
        group = list(s0.values()) + [o for n, (c, o0) in fitouts.items() if n == "dh_%s_fitout" % sid for o in o0.values()]
        for o in group:
            me = o.data.copy()
            bm = bmesh.new()
            bm.from_mesh(me)
            kill = [f for f in bm.faces if max(v.co.z for v in f.verts) > cuts[sid] + 0.05]
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new(o.name + "_cut", me)
            ob.location = o.location
            stage.objects.link(ob)
            o.hide_render = True
            temp.append(ob)
    for ob in bpy.data.objects:
        if ob.name.startswith("_txt") and ob.location.z > 12.5:
            ob.hide_render = True
    cutv = {"donuts": ((-30.0, -52.0, 58.0), (0.0, 0.0, 0.0), 30), "creamery": ((90.0 - 28.0, -52.0, 58.0), (90.0, 0.0, 0.0), 30),
            "cereal": ((200.0 - 40.0, -72.0, 80.0), (200.0, 0.0, 0.0), 28)}
    for sid in shells:
        loc, tgt, lens = cutv[sid]
        ins.append(H.render_view(cam, loc, tgt, lens, os.path.join(tmp, "cut_%s.png" % sid), res=(768, 768)))
    pbr_bake.contact_sheet(ins, os.path.join(prev, NAME + "_interiors.png"), tile=768, cols=3)
    for ob in temp + fills:
        bpy.data.objects.remove(ob, do_unlink=True)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)          # temp render tiles


def main():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description="Build the downtown heist sites.")
    p.add_argument("--out")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--only", default="")
    p.add_argument("--bake-samples", type=int, default=48)
    p.add_argument("--cpu", action="store_true")
    args = p.parse_args(argv)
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
