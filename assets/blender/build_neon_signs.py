"""Neon title signs for the 6 heist sites (Butterbun Bakery, Sugarplum Corner Candy Co., Food Truck Alley,
Sprinkle Ring Donuts, Frosty Paws Creamery, Crunchtime Cereal Depot).

    blender --background --factory-startup --python build_neon_signs.py

Every sign = a painted-metal backing cabinet (rounded corners, chamfered edge, raised deco trim frame, stepped
art-deco crest), real 3D extruded channel letters (chamfered, rounded strokes) in the shop's own display style, a
glass neon-tube layer that traces every letter and a small shop icon (on a medallion), marquee bulbs round the
frame (Bakery: a neon border tube instead), mounting brackets, a transformer box with conduit and visible wiring.

Instancing (coordinator rule): one shared alphabet per font style. Each glyph is exported ONCE as two meshes:
ns_glyph_<style>_<char> (solid channel letter, atlas) and ns_glyph_<style>_<char>_Tube (neon tube, colour-neutral).
Signs place clones of them (positions in _Layout.json); the tube colour is the MeshPart Color per instance.
LOD1 = one merged low-poly copy per sign (Body + TubeA + TubeB + Bulbs) so a far sign costs 4 MeshParts.

Frames: Blender sign-local X right, Z up, sign face toward -Y; pivot = centre of the cabinet BACK plane.
Roblox: X right, Y up, Z = -Blender Y, so the sign face points Roblox +Z (sign-local). Mount with
CFrame.lookAt(pivotPos, pivotPos - n) where n = plate outward normal (see _Layout.json mount).

Outputs: out/neon_signs/ (ns_<sign>.fbx + _LOD1.fbx, ns_glyphs_<style>.fbx, textures/ns_atlas_*.png,
neon_signs_PartCentres.json, neon_signs_Layout.json, neon_signs_report.json, neon_signs.blend),
out/previews/neon_signs.png (night + bloom), neon_signs_day.png, neon_signs_detail.png.
"""

import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import export_fbx  # noqa: E402
import pbr_bake  # noqa: E402

OUT = os.path.join(_HERE, "out", "neon_signs")
TEX = os.path.join(OUT, "textures")
PREV = os.path.join(_HERE, "out", "previews")
BUDGET = 3000

# ============================================================== palette / shops
def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


SIGNS = [
    dict(id="bakery", title="Butterbun Bakery", zone="zone_bakery",
         neon=("FFD36B", "FF7A66"), names=("butter", "coral"),
         cab="1F4E5A", trim="F3E2B3", wall="F2E6CC",
         W=28.0, H=3.4, lines=[("BUTTERBUN BAKERY", 2.05, "A")], icon=("left", "croissant", 2.7),
         border="tube", crest=False,
         style=dict(name="butterbun", weight=0.17, slant=0.2, width=0.92, depth=0.26, n90=4, track=0.16),
         plate=dict(source="assets/blender/build_hero_building.py main sign (p_sign_board on S facade, u 18, z 12.3)",
                    file="out/fbx/bld_butterbun_bakery (no Layout.json; computed from the build script)",
                    centre=[-4.0, 13.7, 29.1], normal=[0, 0, 1], size=[28.0, 2.8], text="BUTTERBUN BAKERY",
                    building_pivot=[184.0, 0.5, -64.0]), dz=0.0),
    dict(id="candy", title="Sugarplum Corner Candy Co.", zone="zone_candy",
         neon=("FF3FA4", "5CFFC8"), names=("hotpink", "mint"),
         cab="4B2350", trim="9FE3C8", wall="F4A2B4",
         W=33.0, H=6.4, lines=[("SUGARPLUM CORNER", 2.3, "A"), ("CANDY CO.", 1.9, "B")], icon=("left", "lollipop", 4.6),
         border="bulbs", crest=True,
         style=dict(name="sugarplum", weight=0.24, slant=0.0, width=1.02, depth=0.3, n90=4, track=0.13),
         plate=dict(source="assets/blender/build_candy_co.py rooftop sign frame (p_roof_sign, N side)",
                    file="out/fbx/bld_sugarplum_candy_co (no Layout.json; computed from the build script)",
                    centre=[0.0, 37.0, -30.3], normal=[0, 0, -1], size=[34.0, 6.0], text="SUGARPLUM CORNER CANDY CO.",
                    building_pivot=[392.0, 0.5, 96.0]), dz=0.2),
    dict(id="trucks", title="Food Truck Alley", zone="zone_trucks",
         neon=("FF8A1F", "22E0D0"), names=("orange", "teal"),
         cab="1E2F4F", trim="F29A3A", wall="EADBC2",
         W=15.5, H=5.6, lines=[("FOOD TRUCK", 1.9, "A"), ("ALLEY", 1.6, "B")], icon=("inline", "truck", 2.2, 1),
         border="bulbs", crest=True,
         style=dict(name="alleydiner", weight=0.21, slant=0.12, width=0.8, depth=0.28, n90=3, track=0.13),
         plate=dict(source="assets/blender/build_food_truck_alley.py p_arch_sign over the S gateway",
                    file="out/fbx/bld_food_truck_alley/bld_food_truck_alley_Layout.json (alley pivot)",
                    centre=[30.0, 14.9, 80.5], normal=[0, 0, 1], size=[14.0, 2.8], text="FOOD TRUCK ALLEY",
                    building_pivot=[600.0, 0.5, -104.0]), dz=1.4),
    dict(id="donuts", title="Sprinkle Ring Donuts", zone="zone_donuts",
         neon=("FF2BD6", "FFE53B"), names=("magenta", "yellow"),
         cab="4A2C22", trim="F7A8C8", wall="F4A2B4",
         W=34.0, H=3.4, lines=[("SPRINKLE RING DONUTS", 2.0, "A")], icon=("left", "donut", 2.8),
         border="bulbs", crest=False,
         style=dict(name="sprinkle", weight=0.2, slant=0.22, width=0.95, depth=0.28, n90=4, track=0.14),
         plate=dict(source="out/downtown_heists/downtown_heists_Layout.json shops.donuts.SignPlates[0]",
                    file="out/downtown_heists/downtown_heists_Layout.json", plate_index=0,
                    centre=[5.0, 12.7, 24.46], normal=[0, 0, 1], size=[46.0, 2.2], text="SPRINKLE RING DONUTS",
                    building_pivot="shop lot pivot (downtown_heists Layout: shop-local)"), dz=0.0),
    dict(id="creamery", title="Frosty Paws Creamery", zone="zone_creamery",
         neon=("7DFFCF", "B79CFF"), names=("mint", "lavender"),
         cab="26305E", trim="F4EEDC", wall="97D3BB",
         W=23.5, H=5.6, lines=[("FROSTY PAWS", 2.2, "A"), ("CREAMERY", 1.35, "B")], icon=("left", "cone", 4.3),
         border="bulbs", crest=True,
         style=dict(name="frosty", weight=0.15, slant=0.0, width=1.0, depth=0.26, n90=4, track=0.15),
         plate=dict(source="out/downtown_heists/downtown_heists_Layout.json shops.creamery.SignPlates[7] (rooftop)",
                    file="out/downtown_heists/downtown_heists_Layout.json", plate_index=7,
                    centre=[0.0, 28.35, 16.82], normal=[0, 0, 1], size=[19.0, 3.2], text="FROSTY PAWS",
                    building_pivot="shop lot pivot (downtown_heists Layout: shop-local)"), dz=1.2),
    dict(id="cereal", title="Crunchtime Cereal Depot", zone="zone_cereal",
         neon=("FFD21F", "FF3B3B"), names=("sunny", "red"),
         cab="1D3F7A", trim="F5C842", wall="F2CF7E",
         W=31.0, H=6.2, lines=[("CRUNCHTIME", 2.85, "A"), ("CEREAL DEPOT", 1.45, "B")], icon=("left", "bowl", 4.7),
         border="bulbs", crest=True,
         style=dict(name="crunch", weight=0.26, slant=0.0, width=1.0, depth=0.32, n90=2, track=0.12),
         plate=dict(source="out/downtown_heists/downtown_heists_Layout.json shops.cereal.SignPlates[8] (rooftop)",
                    file="out/downtown_heists/downtown_heists_Layout.json", plate_index=8,
                    centre=[-14.0, 28.5, 28.82], normal=[0, 0, 1], size=[31.0, 3.8], text="CRUNCHTIME",
                    building_pivot="shop lot pivot (downtown_heists Layout: shop-local)"), dz=1.2),
]
GAP = 0.35            # cabinet back -> plate face (bracket standoff)
CAB_D = 0.45
FRAME_IN, FRAME_W, FRAME_T = 0.1, 0.34, 0.1
BULB_R, BULB_STEP = 0.16, 1.1
MED_T = 0.12
WARM = "FFE7A6"       # bulb cap colour


# ============================================================== atlas layout (1024 Colour)
ATLAS = 1024
TILES = {}
for _i, _s in enumerate(SIGNS):
    TILES["cab_" + _s["id"]] = ((_i % 2) * 512, ATLAS - 256 * (_i // 2 + 1), 512, 256)
_small = ["trim_" + s["id"] for s in SIGNS] + ["cream", "steel", "chrome", "rubber", "xfmr", "glass", "bulb"]
for _k, _n in enumerate(_small):
    TILES[_n] = ((_k % 8) * 128, 128 - (_k // 8) * 128, 128, 128)


# ============================================================== geometry builder
class B:
    def __init__(self):
        self.v, self.f, self.t = [], [], []
        self.off = (0.0, 0.0, 0.0)

    def vert(self, p):
        self.v.append((p[0] + self.off[0], p[1] + self.off[1], p[2] + self.off[2]))
        return len(self.v) - 1

    def face(self, idx, tile, hint):
        """Add a polygon; flip it when its normal disagrees with the outward hint direction."""
        pts = [self.v[i] for i in idx]
        nx = ny = nz = 0.0
        for k in range(len(pts)):
            a, b = pts[k], pts[(k + 1) % len(pts)]
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        if nx * hint[0] + ny * hint[1] + nz * hint[2] < 0:
            idx = list(reversed(idx))
        self.f.append(tuple(idx))
        self.t.append(tile)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def centre(pts):
    n = float(len(pts))
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


def sweep(b, pts, closed, profile, y0, core_dy, tile, caps=True):
    """Sweep a cross-section along a planar path in the XZ plane. profile = [(across, dy)], world point =
    (x + nx*a*m, y0 + dy, z + nz*a*m). Faces are oriented away from the core line (x, y0 + core_dy, z)."""
    n = len(pts)
    if n < 2:
        return
    rings = []
    for i in range(n):
        p = pts[i]
        if closed:
            pa, pb = pts[(i - 1) % n], pts[(i + 1) % n]
        else:
            pa, pb = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        d1 = (p[0] - pa[0], p[1] - pa[1])
        d2 = (pb[0] - p[0], pb[1] - p[1])
        l1, l2 = math.hypot(*d1), math.hypot(*d2)
        d1 = (d1[0] / l1, d1[1] / l1) if l1 > 1e-9 else None
        d2 = (d2[0] / l2, d2[1] / l2) if l2 > 1e-9 else None
        if d1 is None:
            d1 = d2
        if d2 is None:
            d2 = d1
        tx, tz = d1[0] + d2[0], d1[1] + d2[1]
        tl = math.hypot(tx, tz) or 1.0
        tx, tz = tx / tl, tz / tl
        nx, nz = -tz, tx
        cosh = max(nx * -d1[1] + nz * d1[0], 0.4)
        m = 1.0 / cosh
        ring = [b.vert((p[0] + nx * a * m, y0 + dy, p[1] + nz * a * m)) for a, dy in profile]
        rings.append((ring, (p[0] + b.off[0], y0 + core_dy + b.off[1], p[1] + b.off[2]), (tx, tz)))
    segs = n if closed else n - 1
    for i in range(segs):
        ra, ca, _ = rings[i]
        rb, cb, _ = rings[(i + 1) % n]
        core = centre([ca, cb])
        for j in range(len(profile) - 1):
            q = [ra[j], ra[j + 1], rb[j + 1], rb[j]]
            fc = centre([b.v[k] for k in q])
            b.face(q, tile, sub(fc, core))
    if caps and not closed:
        for k, sgn in ((0, -1.0), (n - 1, 1.0)):
            ring, _, (tx, tz) = rings[k]
            b.face(list(ring), tile, (sgn * tx, 0.0, sgn * tz))


def box(b, x0, y0, z0, x1, y1, z1, tile, skip=""):
    c = ((x0 + x1) / 2 + b.off[0], (y0 + y1) / 2 + b.off[1], (z0 + z1) / 2 + b.off[2])
    v = [b.vert(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    faces = {"-z": [0, 1, 2, 3], "+z": [4, 5, 6, 7], "-y": [0, 1, 5, 4], "+y": [3, 2, 6, 7],
             "-x": [0, 3, 7, 4], "+x": [1, 2, 6, 5]}
    for key, q in faces.items():
        if key in skip:
            continue
        idx = [v[i] for i in q]
        b.face(idx, tile, sub(centre([b.v[i] for i in idx]), c))


def rrect(w, h, r, seg, cx=0.0, cz=0.0):
    """Rounded rectangle outline (counter-clockwise in XZ)."""
    r = max(min(r, w / 2 - 1e-3, h / 2 - 1e-3), 0.0)
    pts = []
    for (ccx, ccz, a0) in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                           (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            pts.append((cx + ccx + r * math.cos(a), cz + ccz + r * math.sin(a)))
    return pts


def disc(b, cx, cz, y_back, y_front, r, seg, tile, chamfer=0.04):
    ring_b = [b.vert((cx + r * math.cos(2 * math.pi * k / seg), y_back, cz + r * math.sin(2 * math.pi * k / seg)))
              for k in range(seg)]
    ring_e = [b.vert((cx + r * math.cos(2 * math.pi * k / seg), y_front + chamfer, cz + r * math.sin(2 * math.pi * k / seg)))
              for k in range(seg)]
    rf = r - chamfer
    ring_f = [b.vert((cx + rf * math.cos(2 * math.pi * k / seg), y_front, cz + rf * math.sin(2 * math.pi * k / seg)))
              for k in range(seg)]
    cc = (cx + b.off[0], (y_back + y_front) / 2 + b.off[1], cz + b.off[2])
    for k in range(seg):
        k2 = (k + 1) % seg
        for ra, rb in ((ring_b, ring_e), (ring_e, ring_f)):
            q = [ra[k], ra[k2], rb[k2], rb[k]]
            b.face(q, tile, sub(centre([b.v[i] for i in q]), cc))
    b.face(ring_f, tile, (0, -1 if y_front < y_back else 1, 0))


# ============================================================== font
def arc(cx, cy, rx, ry, a0, a1, n90):
    seg = max(2, int(math.ceil(abs(a1 - a0) / 90.0 * n90)))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / seg)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / seg))) for k in range(seg + 1)]


def dedupe(pts, closed=False):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-4:
            out.append(p)
    if closed and len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-4:
        out.pop()
    return out


def glyph(ch, n):
    """Single-line stroke skeleton of a capital, cap height 1. Returns (width, [(pts, closed)])."""
    L = lambda *p: list(p)  # noqa: E731
    if ch == "A":
        return 0.72, [(L((0, 0), (0.36, 1), (0.72, 0)), False), (L((0.17, 0.34), (0.55, 0.34)), False)]
    if ch == "B":
        up = L((0, 0.5), (0, 1), (0.34, 1)) + arc(0.34, 0.75, 0.25, 0.25, 90, -90, n) + L((0, 0.5))
        lo = L((0, 0.5), (0.36, 0.5)) + arc(0.36, 0.25, 0.28, 0.25, 90, -90, n) + L((0, 0), (0, 0.5))
        return 0.64, [(up, False), (lo, False)]
    if ch == "C":
        return 0.64, [(arc(0.37, 0.5, 0.37, 0.5, 45, 315, n), False)]
    if ch == "D":
        return 0.66, [(L((0, 0), (0, 1), (0.28, 1)) + arc(0.28, 0.5, 0.38, 0.5, 90, -90, n), True)]
    if ch == "E":
        return 0.56, [(L((0.56, 1), (0, 1), (0, 0), (0.56, 0)), False), (L((0, 0.52), (0.44, 0.52)), False)]
    if ch == "F":
        return 0.56, [(L((0.56, 1), (0, 1), (0, 0)), False), (L((0, 0.52), (0.44, 0.52)), False)]
    if ch == "G":
        return 0.74, [(arc(0.37, 0.5, 0.37, 0.5, 45, 360, n), False), (L((0.42, 0.47), (0.74, 0.47)), False)]
    if ch == "H":
        return 0.62, [(L((0, 0), (0, 1)), False), (L((0.62, 0), (0.62, 1)), False), (L((0, 0.52), (0.62, 0.52)), False)]
    if ch == "I":
        return 0.0, [(L((0, 0), (0, 1)), False)]
    if ch == "K":
        return 0.6, [(L((0, 0), (0, 1)), False), (L((0.58, 1), (0, 0.38)), False), (L((0.2, 0.58), (0.62, 0)), False)]
    if ch == "L":
        return 0.52, [(L((0, 1), (0, 0), (0.52, 0)), False)]
    if ch == "M":
        return 0.78, [(L((0, 0), (0, 1), (0.39, 0.32), (0.78, 1), (0.78, 0)), False)]
    if ch == "N":
        return 0.62, [(L((0, 0), (0, 1), (0.62, 0), (0.62, 1)), False)]
    if ch == "O":
        return 0.76, [(arc(0.38, 0.5, 0.38, 0.5, 0, 360, n), True)]
    if ch == "P":
        return 0.6, [(L((0, 0), (0, 1), (0.32, 1)) + arc(0.32, 0.74, 0.28, 0.26, 90, -90, n) + L((0, 0.48)), False)]
    if ch == "R":
        return 0.62, [(L((0, 0), (0, 1), (0.32, 1)) + arc(0.32, 0.74, 0.28, 0.26, 90, -90, n) + L((0, 0.48)), False),
                      (L((0.3, 0.48), (0.62, 0)), False)]
    if ch == "S":
        return 0.6, [(arc(0.3, 0.75, 0.3, 0.25, 20, 270, n) + arc(0.3, 0.25, 0.3, 0.25, 90, -160, n), False)]
    if ch == "T":
        return 0.64, [(L((0, 1), (0.64, 1)), False), (L((0.32, 1), (0.32, 0)), False)]
    if ch == "U":
        return 0.62, [(L((0, 1), (0, 0.32)) + arc(0.31, 0.32, 0.31, 0.32, 180, 360, n) + L((0.62, 1)), False)]
    if ch == "W":
        return 0.88, [(L((0, 1), (0.2, 0), (0.44, 0.68), (0.68, 0), (0.88, 1)), False)]
    if ch == "Y":
        return 0.64, [(L((0, 1), (0.32, 0.5)), False), (L((0.64, 1), (0.32, 0.5)), False), (L((0.32, 0.5), (0.32, 0)), False)]
    if ch == ".":
        return 0.0, [(L((0, 0.03), (0, 0.11)), False)]
    raise KeyError(ch)


def style_paths(st, ch, H, lod):
    n = st["n90"] if lod == 0 else max(2, st["n90"] // 2)
    w, strokes = glyph(ch, n)
    t = st["weight"] * H
    out = []
    for pts, closed in strokes:
        p2 = [(x * st["width"] * H + t / 2 + y * H * st["slant"], y * H) for x, y in pts]
        out.append((dedupe(p2, closed), closed))
    adv = w * st["width"] * H + t
    return out, adv, t


def letter_profile(t, d, lod):
    h = t / 2
    if lod:
        return [(-h, 0.0), (-h, -d), (h, -d), (h, 0.0)], 2, -d / 2
    c = min(0.32 * t, 0.35 * d)
    return [(-h, 0.0), (-h, -d + c), (-h + c, -d), (h - c, -d), (h, -d + c), (h, 0.0)], 3, -d / 2


def tube_profile(r, lod):
    steps = 2 if lod else 4
    return [(r * math.cos(math.pi * k / steps), -r * math.sin(math.pi * k / steps)) for k in range(steps + 1)]


def build_glyph(bs, bt, st, ch, H, lod, ret_tile, y0=0.0):
    """Channel letter into bs (back at y0, face at y0 - d) and its neon tube into bt (on the face)."""
    paths, adv, t = style_paths(st, ch, H, lod)
    d = st["depth"] * H
    prof, _, core = letter_profile(t, d, lod)
    rt = 0.26 * t
    for pts, closed in paths:
        if bs is not None:
            nf0 = len(bs.f)
            sweep(bs, pts, closed, prof, y0, core, ret_tile)
            # face + chamfers in cream, returns in the shop trim colour
            per = len(prof) - 1
            segs = (len(pts) if closed else len(pts) - 1)
            for s in range(segs):
                for j in range(per):
                    if 0 < j < per - 1:
                        bs.t[nf0 + s * per + j] = "cream"
        if bt is not None:
            sweep(bt, pts, closed, tube_profile(rt, lod), y0 - d, 0.0, "glass")
    return adv, t


def text_width(st, text, H):
    w = 0.0
    for i, ch in enumerate(text):
        if ch == " ":
            w += 0.36 * H
        else:
            _, adv, _ = style_paths(st, ch, H, 1)
            w += adv
        if i < len(text) - 1:
            w += st["track"] * H
    return w


# ============================================================== icons (unit box, y up)
def circle(cx, cy, r, n=14):
    return dedupe(arc(cx, cy, r, r, 0, 360, n / 4.0), True)


def icon_paths(kind):
    """[(pts, closed, role)] role A/B. Unit box 0..1."""
    P = []
    if kind == "croissant":
        outer = arc(0.5, 0.3, 0.48, 0.5, 15, 165, 5)
        inner = arc(0.5, 0.18, 0.3, 0.3, 160, 20, 4)
        P.append((dedupe(outer + inner, True), True, "B"))
        for a in (55, 90, 125):
            r0, r1 = 0.34, 0.74
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            P.append(([(0.5 + 0.48 * r0 * ca * 1.6, 0.3 + 0.5 * r0 * sa * 1.3), (0.5 + 0.48 * r1 * ca * 1.25, 0.3 + 0.5 * r1 * sa * 1.25)],
                      False, "A"))
    elif kind == "lollipop":
        cx, cy, R = 0.5, 0.64, 0.34
        P.append((circle(cx, cy, R, 18), True, "B"))
        sp = []
        for k in range(30):
            u = k / 29.0
            a = u * 2.6 * 2 * math.pi
            r = R * 0.86 * (1 - 0.88 * u)
            sp.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        P.append((sp, False, "A"))
        P.append(([(cx, cy - R), (cx, 0.0)], False, "B"))
    elif kind == "truck":
        P.append(([(0.04, 0.24), (0.04, 0.86), (0.64, 0.86), (0.64, 0.64), (0.82, 0.64), (0.97, 0.44), (0.97, 0.24)],
                  True, "B"))
        P.append(([(0.13, 0.5), (0.13, 0.74), (0.52, 0.74), (0.52, 0.5)], True, "A"))
        P.append((circle(0.26, 0.2, 0.1, 10), True, "A"))
        P.append((circle(0.76, 0.2, 0.1, 10), True, "A"))
    elif kind == "donut":
        P.append((circle(0.5, 0.5, 0.46, 20), True, "B"))
        P.append((circle(0.5, 0.5, 0.16, 12), True, "B"))
        for a, rr, rot in ((20, 0.31, 40), (80, 0.33, -30), (140, 0.3, 70), (200, 0.32, 10), (260, 0.31, -60), (320, 0.32, 20)):
            cx, cy = 0.5 + rr * math.cos(math.radians(a)), 0.5 + rr * math.sin(math.radians(a))
            dx, dy = 0.06 * math.cos(math.radians(rot)), 0.06 * math.sin(math.radians(rot))
            P.append(([(cx - dx, cy - dy), (cx + dx, cy + dy)], False, "A"))
    elif kind == "cone":
        scoop = arc(0.5, 0.6, 0.3, 0.3, 0, 180, 5)
        drip = [(0.2, 0.6), (0.28, 0.54), (0.36, 0.6), (0.44, 0.52), (0.52, 0.6), (0.62, 0.53), (0.7, 0.6), (0.8, 0.6)]
        P.append((dedupe(scoop + drip, True), True, "A"))
        P.append(([(0.26, 0.56), (0.5, 0.0), (0.74, 0.56)], False, "B"))
        P.append(([(0.36, 0.36), (0.58, 0.18)], False, "B"))
        P.append(([(0.64, 0.36), (0.42, 0.18)], False, "B"))
        P.append((circle(0.5, 0.95, 0.055, 8), True, "B"))
    elif kind == "bowl":
        P.append((dedupe(arc(0.5, 0.46, 0.46, 0.42, 180, 360, 4) + [(0.04, 0.46)], True), True, "B"))
        P.append(([(0.38, 0.03), (0.62, 0.03)], False, "B"))
        for cx, cy in ((0.28, 0.58), (0.47, 0.62), (0.64, 0.56)):
            P.append((circle(cx, cy, 0.075, 8), True, "A"))
        P.append(([(0.7, 0.5), (0.88, 0.86)], False, "A"))
        P.append((circle(0.91, 0.92, 0.06, 8), True, "A"))
    return P


# ============================================================== sign assembly
def sign_layout(s):
    """Place lines/icon in the cabinet. Returns (lines [(text,H,role,x0,zbase)], icon (cx,cz,S) )."""
    W, H = s["W"], s["H"]
    st = s["style"]
    inset = FRAME_IN + FRAME_W + (0.3 if s["border"] == "bulbs" else 0.22)
    cw, ch = W - 2 * inset, H - 2 * inset
    lines = [list(l) for l in s["lines"]]
    wt = st["weight"]
    gap = 0.32
    # vertical fit: a line's ink spans cap height H plus half a stroke above and below
    tot = sum(l[1] * (1 + wt) for l in lines) + gap * (len(lines) - 1)
    if tot > ch:
        k = ch / tot
        for l in lines:
            l[1] *= k
        gap *= k
    icon = s["icon"]
    mode, kind, S = icon[0], icon[1], icon[2]
    S = min(S, ch + 0.2) if mode == "left" else S
    avail = cw - (S + 0.5 if mode == "left" else 0.0)
    out, ic = [], None
    for li, l in enumerate(lines):
        extra = (S + 0.4) if (mode == "inline" and icon[3] == li) else 0.0
        w = text_width(st, l[0], l[1])
        if w + extra > avail:
            l[1] *= (avail - extra) / w
            w = text_width(st, l[0], l[1])
        l.append(w + extra)
    tot = sum(l[1] * (1 + wt) for l in lines) + gap * (len(lines) - 1)
    z = tot / 2
    x_left_area = -W / 2 + inset + (S + 0.5 if mode == "left" else 0.0)
    if mode == "left":          # centre the icon + text block together
        maxw = max(l[3] for l in lines)
        start = -W / 2 + inset + (cw - (S + 0.5 + maxw)) / 2
        x_left_area, avail = start + S + 0.5, maxw
    for li, l in enumerate(lines):
        z -= l[1] * (1 + wt)
        zb = z + l[1] * wt / 2
        x0 = x_left_area + (avail - l[3]) / 2
        if mode == "inline" and icon[3] == li:
            ic = (x0 + S / 2, zb + l[1] / 2, S)
            x0 += S + 0.4
        out.append((l[0], l[1], l[2], x0, zb))
        z -= gap
    if mode == "left":
        ic = (x_left_area - 0.5 - S / 2, 0.0, S)
    return out, (kind, ic)


def build_cabinet(b, s, lod):
    W, H = s["W"], s["H"]
    cab, trim = "cab_" + s["id"], "trim_" + s["id"]
    rc = min(0.7, H * 0.18)
    seg = 3 if lod == 0 else 1
    c = 0.08 if lod == 0 else 0.0
    outer = rrect(W, H, rc, seg)
    back = [b.vert((x, 0.0, z)) for x, z in outer]
    edge = [b.vert((x, -CAB_D + c, z)) for x, z in outer]
    front_pts = rrect(W - 2 * c, H - 2 * c, rc - c, seg) if c else outer
    front = [b.vert((x, -CAB_D, z)) for x, z in front_pts] if c else edge
    core = (0.0, -CAB_D / 2, 0.0)
    m = len(outer)
    loops = [(back, edge)] + ([(edge, front)] if c else [])
    for la, lb in loops:
        for k in range(m):
            k2 = (k + 1) % m
            q = [la[k], la[k2], lb[k2], lb[k]]
            fc = centre([b.v[i] for i in q])
            b.face(q, cab, (fc[0] - core[0], 0.0 if la is back else -0.6, fc[2] - core[2]))
    b.face(front, cab, (0, -1, 0))
    b.face(back, cab, (0, 1, 0))
    # raised deco frame ring
    o = rrect(W - 2 * FRAME_IN, H - 2 * FRAME_IN, rc - FRAME_IN, seg)
    i_ = rrect(W - 2 * (FRAME_IN + FRAME_W), H - 2 * (FRAME_IN + FRAME_W), max(rc - FRAME_IN - FRAME_W, 0.05), seg)
    yb, yt = -CAB_D, -CAB_D - FRAME_T
    ob = [b.vert((x, yb, z)) for x, z in o]
    ot = [b.vert((x, yt, z)) for x, z in o]
    ib = [b.vert((x, yb, z)) for x, z in i_]
    it = [b.vert((x, yt, z)) for x, z in i_]
    for k in range(m):
        k2 = (k + 1) % m
        q = [ot[k], ot[k2], it[k2], it[k]]
        b.face(q, trim, (0, -1, 0))
        q = [ob[k], ob[k2], ot[k2], ot[k]]
        fc = centre([b.v[i] for i in q])
        b.face(q, trim, (fc[0], 0, fc[2]))
        q = [ib[k], ib[k2], it[k2], it[k]]
        fc = centre([b.v[i] for i in q])
        b.face(q, trim, (-fc[0], 0, -fc[2]))
    # stepped art-deco crest
    if s["crest"]:
        cw = min(9.0, 0.34 * W)
        z = H / 2
        for k, (fw, fh) in enumerate(((1.0, 0.42), (0.62, 0.36), (0.3, 0.32))):
            if lod and k == 2:
                break
            box(b, -cw * fw / 2, -CAB_D + 0.05 * k, z - 0.02, cw * fw / 2, -0.02, z + fh, trim if k != 1 else cab, skip="-z")
            z += fh
    mid = (FRAME_IN + FRAME_W / 2)
    return rrect(W - 2 * mid, H - 2 * mid, max(rc - mid, 0.05), 6)


def build_hardware(b, s, lod):
    W, H = s["W"], s["H"]
    xs = (-W / 2 + 1.4, W / 2 - 1.4) if W < 20 else (-W / 2 + 1.6, -W / 6, W / 6, W / 2 - 1.6)
    for x in xs:
        for zz in (H / 2 - 0.5, -H / 2 + 0.5):
            box(b, x - 0.16, 0.0, zz - 0.13, x + 0.16, GAP, zz + 0.13, "steel", skip="+y")
        if lod == 0:   # L-clip over the top edge
            box(b, x - 0.16, -0.18, H / 2, x + 0.16, GAP, H / 2 + 0.07, "steel")
    # transformer box on top, right end (behind the crest line)
    xt = W / 2 - 2.3
    box(b, xt - 0.55, -0.32, H / 2 + 0.005, xt + 0.55, 0.28, H / 2 + 0.62, "xfmr", skip="-z")
    if lod == 0:
        box(b, xt - 0.6, -0.36, H / 2 + 0.62, xt + 0.6, 0.32, H / 2 + 0.68, "steel", skip="-z")       # lid lip
        # conduit: transformer back -> wall -> up into the facade
        conduit = [(0.28, H / 2 + 0.32), (GAP - 0.08, H / 2 + 0.32), (GAP - 0.08, H / 2 + 1.2)]
        ring = 6
        prof = [(0.07 * math.cos(2 * math.pi * k / ring), 0.07 * math.sin(2 * math.pi * k / ring)) for k in range(ring + 1)]
        # sweep in the YZ plane at x = xt + 0.3: build manually
        pts = conduit
        rings = []
        for i, (yy, zz) in enumerate(pts):
            pa, pb = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            ty, tz = pb[0] - pa[0], pb[1] - pa[1]
            tl = math.hypot(ty, tz)
            ty, tz = ty / tl, tz / tl
            ny, nz = -tz, ty
            rings.append([b.vert((xt + 0.3 + px, yy + ny * pz, zz + nz * pz)) for px, pz in prof])
        for i in range(len(rings) - 1):
            cc = centre([(xt + 0.3, pts[i][0], pts[i][1]), (xt + 0.3, pts[i + 1][0], pts[i + 1][1])])
            cc = (cc[0] + b.off[0], cc[1] + b.off[1], cc[2] + b.off[2])
            for k in range(ring):
                q = [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
                b.face(q, "steel", sub(centre([b.v[j] for j in q]), cc))
        # two sagging cables from the transformer into a grommet on the cabinet top
        for dyc in (-0.12, 0.06):
            p0, p1 = (xt - 0.55, H / 2 + 0.18), (xt - 2.0, H / 2 + 0.02)
            cpts = []
            for k in range(7):
                u = k / 6.0
                cpts.append((p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u + 0.22 * 4 * u * (1 - u) * 0.6))
            sweep(b, cpts, False, [(0.035 * math.cos(math.pi * k / 2), 0.035 * math.sin(math.pi * k / 2)) for k in range(5)],
                  dyc, 0.0, "rubber", caps=False)
        box(b, xt - 2.15, -0.2, H / 2 - 0.01, xt - 1.85, 0.12, H / 2 + 0.06, "chrome", skip="-z")       # grommet


def build_bulbs(groups, loop, lod, phases=3):
    """Bulb caps along the frame centreline, split round-robin into chase phases."""
    per = []
    for k in range(len(loop)):
        a, b2 = loop[k], loop[(k + 1) % len(loop)]
        per.append(math.hypot(b2[0] - a[0], b2[1] - a[1]))
    total = sum(per)
    count = max(8, int(total / BULB_STEP))
    step = total / count
    pos = []
    acc, seg_i, seg_acc = 0.0, 0, 0.0
    for i in range(count):
        target = i * step
        while seg_acc + per[seg_i] < target:
            seg_acc += per[seg_i]
            seg_i += 1
        u = (target - seg_acc) / per[seg_i] if per[seg_i] else 0
        a, b2 = loop[seg_i], loop[(seg_i + 1) % len(loop)]
        pos.append((a[0] + (b2[0] - a[0]) * u, a[1] + (b2[1] - a[1]) * u))
    sides = 6 if lod == 0 else 4
    y0 = -CAB_D - FRAME_T
    for i, (x, z) in enumerate(pos):
        b = groups[i % phases] if lod == 0 else groups[0]
        r0 = [b.vert((x + BULB_R * math.cos(2 * math.pi * k / sides), y0 + 0.01, z + BULB_R * math.sin(2 * math.pi * k / sides)))
              for k in range(sides)]
        ap = b.vert((x, y0 - BULB_R * 1.35, z))
        cc = (x + b.off[0], y0 + b.off[1], z + b.off[2])
        if lod == 0:
            r1 = [b.vert((x + BULB_R * 0.8 * math.cos(2 * math.pi * k / sides), y0 - BULB_R * 0.85,
                          z + BULB_R * 0.8 * math.sin(2 * math.pi * k / sides))) for k in range(sides)]
            for k in range(sides):
                q = [r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k]]
                b.face(q, "bulb", sub(centre([b.v[j] for j in q]), cc))
            top = r1
        else:
            top = r0
        for k in range(sides):
            q = [top[k], top[(k + 1) % sides], ap]
            b.face(q, "bulb", sub(centre([b.v[j] for j in q]), cc))
    return count


def build_icon(bc, tubes, s, ic, lod):
    kind, (cx, cz, S) = ic
    disc(bc, cx, cz, -CAB_D, -CAB_D - MED_T, S * 0.56, 20 if lod == 0 else 10, "trim_" + s["id"])
    rt = max(0.07, S * 0.04)
    for pts, closed, role in icon_paths(kind):
        p2 = [(cx + (x - 0.5) * S * 0.86, cz + (y - 0.5) * S * 0.86) for x, y in pts]
        sweep(tubes[role], dedupe(p2, closed), closed, tube_profile(rt, lod), -CAB_D - MED_T, 0.0, "glass")


# ============================================================== Blender objects / materials
def to_object(b, name, coll, mat, smooth_deg=35.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(b.v, [], b.f)
    me.update()
    obj = bpy.data.objects.new(name, me)
    coll.objects.link(obj)
    me.materials.append(mat)
    # UVs: per (tile, dominant axis) group, fit the group's projected bbox into the tile (4 px inset)
    uv = me.uv_layers.new(name="UVMap")
    groups = {}
    for p in me.polygons:
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        groups.setdefault((b.t[p.index], ax), []).append(p)
    for (tile, ax), polys in groups.items():
        a1, a2 = [(1, 2), (0, 2), (0, 1)][ax]
        co = [me.vertices[me.loops[li].vertex_index].co for p in polys for li in p.loop_indices]
        lo1, hi1 = min(c[a1] for c in co), max(c[a1] for c in co)
        lo2, hi2 = min(c[a2] for c in co), max(c[a2] for c in co)
        x0, y0, w, h = TILES[tile]
        ins = 4.0
        for p in polys:
            for li in p.loop_indices:
                c = me.vertices[me.loops[li].vertex_index].co
                u = (c[a1] - lo1) / (hi1 - lo1) if hi1 - lo1 > 1e-6 else 0.5
                v = (c[a2] - lo2) / (hi2 - lo2) if hi2 - lo2 > 1e-6 else 0.5
                uv.data[li].uv = ((x0 + ins + u * (w - 2 * ins)) / ATLAS, (y0 + ins + v * (h - 2 * ins)) / ATLAS)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    pbr_bake.shade(obj, smooth_deg)
    return obj


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def neon_mat(name, rgb, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.12
    key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
    bsdf.inputs[key].default_value = (*rgb, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return m


def set_neon(m, rgb, base, strength):
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
    bsdf.inputs[key].default_value = (*rgb, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength


def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ============================================================== textures
def vnoise(h, w, cy, cx, rng):
    gh, gw = int(h / cy) + 3, int(w / cx) + 3
    g = rng.random((gh, gw))
    y = np.arange(h) / cy
    x = np.arange(w) / cx
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = y - y0, x - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b_ = g[y0][:, x0], g[y0][:, x0 + 1]
    c, d = g[y0 + 1][:, x0], g[y0 + 1][:, x0 + 1]
    top = a + (b_ - a) * fx[None, :]
    bot = c + (d - c) * fx[None, :]
    return top + (bot - top) * fy[:, None]


def fbm(h, w, cell, octv, rng, aniso=1.0):
    out, amp, tot = np.zeros((h, w)), 1.0, 0.0
    for o in range(octv):
        cy = max(cell / 2 ** o, 1.0)
        out += amp * vnoise(h, w, cy, cy * aniso, rng)
        tot += amp
        amp *= 0.5
    return out / tot


def scratches(h, w, n, rng, maxlen):
    m = np.zeros((h, w))
    for _ in range(n):
        x0, y0 = rng.random() * w, rng.random() * h
        a = rng.random() * math.pi
        ln = maxlen * (0.3 + 0.7 * rng.random())
        for k in range(int(ln)):
            x = int(x0 + math.cos(a) * k)
            y = int(y0 + math.sin(a) * k * 0.6)
            if 0 <= x < w and 0 <= y < h:
                m[y, x] = max(m[y, x], 0.6 + 0.4 * rng.random())
    return m


def edge_dist(h, w):
    yy, xx = np.mgrid[0:h, 0:w]
    return np.minimum(np.minimum(xx, w - 1 - xx) / 1.0, np.minimum(yy, h - 1 - yy) * 2.0)


def tile_paint(h, w, col, rng, wear=1.0, gloss=0.4, grime=0.18):
    col = np.array(lin(col))
    var = fbm(h, w, 48, 4, rng)
    rgb = col[None, None, :] * (0.93 + 0.14 * var)[..., None]
    v = np.linspace(0, 1, h)[:, None]                     # 0 = bottom row
    dirt = grime * (1 - v) ** 2.5 * (0.6 + 0.8 * fbm(h, w, 24, 3, rng))
    streak = vnoise(h, w, 60, 3, rng)
    dirt = dirt + 0.06 * grime / 0.18 * np.clip(streak - 0.6, 0, 1) * 2.5
    rgb *= (1 - dirt)[..., None]
    height = 0.12 * fbm(h, w, 3, 2, rng)                   # orange peel
    # chips near the panel edges (the tile border = the panel border on fitted faces)
    ed = edge_dist(h, w)
    near = np.clip(1 - ed / (14.0 * wear + 1e-3), 0, 1)
    cn = fbm(h, w, 7, 3, rng)
    chip = (cn * 0.75 + near * 0.6) > 0.98 if wear > 0 else np.zeros((h, w), bool)
    primer = ((cn * 0.75 + near * 0.6) > 0.9) & ~chip
    rgb[primer] = rgb[primer] * 0.55 + np.array(lin((0.78, 0.76, 0.72))) * 0.45
    steel = np.array(lin((0.56, 0.57, 0.58)))
    rgb[chip] = steel * (0.85 + 0.2 * var[chip])[..., None]
    height[primer] -= 0.25
    height[chip] -= 0.6
    sc = scratches(h, w, int(18 * wear) + 2, rng, w * 0.12)
    rgb = rgb * (1 - 0.35 * sc[..., None]) + (0.35 * sc)[..., None] * np.clip(col * 1.6 + 0.15, 0, 1)
    height -= 0.35 * sc
    rough = gloss + 0.08 * fbm(h, w, 16, 3, rng) + 0.25 * dirt + 0.1 * sc
    rough[chip] = 0.42
    metal = np.zeros((h, w))
    metal[chip] = 1.0
    return rgb, height, rough, metal


def tile_steel(h, w, rng, base=0.6, rough0=0.36, brushed=True):
    n = fbm(h, w, 2, 3, rng, aniso=24.0 if brushed else 1.0)
    rgb = np.ones((h, w, 3)) * np.array(lin((base, base * 1.01, base * 1.03)))[None, None, :] * (0.9 + 0.2 * n)[..., None]
    rough = rough0 + 0.12 * n
    smudge = fbm(h, w, 32, 3, rng)
    rough += 0.15 * np.clip(smudge - 0.55, 0, 1)
    return rgb, 0.25 * n, rough, np.ones((h, w))


def tile_flat(h, w, col, rough0, rng, metal=0.0, noise=0.05):
    n = fbm(h, w, 6, 3, rng)
    rgb = np.array(lin(col))[None, None, :] * (1 - noise + 2 * noise * n)[..., None]
    return rgb, 0.1 * n, rough0 + 0.06 * n, np.ones((h, w)) * metal


def tile_xfmr(h, w, rng):
    rgb, ht, ro, me = tile_paint(h, w, hexc("6E7B74"), rng, wear=1.4, gloss=0.5, grime=0.3)
    yy = np.arange(h)[:, None] * np.ones((1, w))
    xx = np.ones((h, 1)) * np.arange(w)[None, :]
    vent = ((yy % 12) < 4) & (yy > h * 0.35) & (yy < h * 0.8) & (xx > w * 0.15) & (xx < w * 0.85)
    rgb[vent] *= 0.35
    ht[vent] -= 0.8
    lab = (xx > w * 0.12) & (xx < w * 0.45) & (yy > h * 0.1) & (yy < h * 0.26)
    rgb[lab] = np.array(lin((0.93, 0.88, 0.7)))
    ht[lab] += 0.2
    for rx, ry in ((0.08, 0.08), (0.92, 0.08), (0.08, 0.92), (0.92, 0.92)):
        m = (xx - rx * w) ** 2 + (yy - ry * h) ** 2 < 9
        rgb[m] = np.array(lin((0.7, 0.7, 0.7)))
        ht[m] += 0.5
        me[m] = 1.0
    return rgb, ht, ro, me


def tile_glass(h, w, rng, col=(0.93, 0.95, 0.97), spot=False):
    xx = np.linspace(-1, 1, w)[None, :] * np.ones((h, 1))
    yy = np.linspace(-1, 1, h)[:, None] * np.ones((1, w))
    hl = np.exp(-((xx - 0.25) ** 2) / 0.02) * 0.6 if not spot else np.exp(-((xx + 0.3) ** 2 + (yy - 0.35) ** 2) / 0.04)
    rgb = np.array(lin(col))[None, None, :] * (0.85 + 0.15 * fbm(h, w, 20, 2, rng))[..., None] + hl[..., None] * 0.4
    return np.clip(rgb, 0, 1), 0.02 * hl, 0.08 + 0.1 * (1 - hl), np.zeros((h, w))


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def down(a, f):
    h, w = a.shape[:2]
    return a.reshape(h // f, f, w // f, f, *a.shape[2:]).mean(axis=(1, 3))


def save_png(arr, path, non_color=False):
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        arr = np.repeat(arr[..., None], 3, axis=2)
    rgba = np.concatenate([arr, np.ones((h, w, 1))], axis=2).astype(np.float32)
    name = os.path.basename(path)
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, w, h, alpha=False)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    return img


def build_atlas():
    os.makedirs(TEX, exist_ok=True)
    rng = np.random.default_rng(7)
    col = np.zeros((ATLAS, ATLAS, 3))
    hgt = np.zeros((ATLAS, ATLAS))
    rou = np.ones((ATLAS, ATLAS)) * 0.5
    met = np.zeros((ATLAS, ATLAS))
    def put(name, data):
        x0, y0, w, h = TILES[name]
        r, ht, ro, me = data
        col[y0:y0 + h, x0:x0 + w] = r
        hgt[y0:y0 + h, x0:x0 + w] = ht
        rou[y0:y0 + h, x0:x0 + w] = np.clip(ro, 0.04, 1)
        met[y0:y0 + h, x0:x0 + w] = me
    for s in SIGNS:
        put("cab_" + s["id"], tile_paint(256, 512, hexc(s["cab"]), rng, wear=1.0, gloss=0.38))
        put("trim_" + s["id"], tile_paint(128, 128, hexc(s["trim"]), rng, wear=0.5, gloss=0.3, grime=0.12))
    put("cream", tile_paint(128, 128, hexc("F6EEDC"), rng, wear=0.25, gloss=0.3, grime=0.08))
    put("steel", tile_steel(128, 128, rng))
    put("chrome", tile_steel(128, 128, rng, base=0.85, rough0=0.12, brushed=False))
    put("rubber", tile_flat(128, 128, (0.07, 0.07, 0.075), 0.78, rng))
    put("xfmr", tile_xfmr(128, 128, rng))
    put("glass", tile_glass(128, 128, rng))
    put("bulb", tile_glass(128, 128, rng, col=(0.98, 0.94, 0.84), spot=True))
    # normal from height (tangent space, OpenGL +Y like Roblox)
    gy, gx = np.gradient(hgt)
    k = 2.2
    n = np.stack([-gx * k, -gy * k, np.ones_like(hgt)], axis=2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    paths = dict(Color=os.path.join(TEX, "ns_atlas_Color.png"), Normal=os.path.join(TEX, "ns_atlas_Normal.png"),
                 Roughness=os.path.join(TEX, "ns_atlas_Roughness.png"), Metalness=os.path.join(TEX, "ns_atlas_Metalness.png"))
    imgs = {}
    imgs["Color"] = save_png(to_srgb(col), paths["Color"])
    imgs["Normal"] = save_png(down(n * 0.5 + 0.5, 2), paths["Normal"], True)
    imgs["Roughness"] = save_png(down(rou, 4), paths["Roughness"], True)
    imgs["Metalness"] = save_png(down(met, 4), paths["Metalness"], True)
    return paths, imgs


def atlas_material(imgs):
    m = bpy.data.materials.new("ns_atlas_PBR")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    def tex(img, nc):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        if nc:
            img.colorspace_settings.name = "Non-Color"
        return n
    c = tex(imgs["Color"], False)
    nt.links.new(c.outputs["Color"], bsdf.inputs["Base Color"])
    r = tex(imgs["Roughness"], True)
    nt.links.new(r.outputs["Color"], bsdf.inputs["Roughness"])
    mt = tex(imgs["Metalness"], True)
    nt.links.new(mt.outputs["Color"], bsdf.inputs["Metallic"])
    nn = tex(imgs["Normal"], True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# ============================================================== json helpers
def rb(p):
    return [round(p[0], 3), round(p[2], 3), round(-p[1], 3)]


def bbox_rb(obj, offset=(0, 0, 0)):
    co = [v.co for v in obj.data.vertices]
    lo = [min(c[i] for c in co) + offset[i] for i in range(3)]
    hi = [max(c[i] for c in co) + offset[i] for i in range(3)]
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    return rb(c), [round(hi[0] - lo[0], 3), round(hi[2] - lo[2], 3), round(hi[1] - lo[1], 3)]


def export(objs, path):
    export_objs = [o for o in objs if o is not None]
    vl = bpy.context.view_layer
    for o in [x for x in bpy.context.scene.objects if x is not None]:
        o.select_set(False)
    for o in export_objs:
        o.hide_set(False)
        o.hide_render = False
        o.select_set(True)
    vl.objects.active = export_objs[0]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    export_fbx._export(path, 0.01, embed=False)
    return path


# ============================================================== main
def main():
    pbr_bake.clear_scene()
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PREV, exist_ok=True)
    tex_paths, imgs = build_atlas()
    atlas = atlas_material(imgs)
    white = neon_mat("ns_neon_white", (1, 1, 1), 1.0)
    kit_coll = bpy.data.collections.new("GlyphKit")
    bpy.context.scene.collection.children.link(kit_coll)
    sign_coll = bpy.data.collections.new("Signs")
    bpy.context.scene.collection.children.link(sign_coll)
    lod_coll = bpy.data.collections.new("LOD1")
    bpy.context.scene.collection.children.link(lod_coll)

    report = dict(signs={}, glyph_kits={}, errors=[], warnings=[])
    layout = dict(conventions=__doc__.split("Frames:")[1].split("Outputs:")[0].strip(), signs={})
    centres = []
    neon_mats = {}
    sign_objs = {}
    kits = {}

    for s in SIGNS:
        st = s["style"]
        sid = s["id"]
        lines, icon = sign_layout(s)
        cols = {"A": s["neon"][0], "B": s["neon"][1]}
        for role, hx in cols.items():
            if hx not in neon_mats:
                neon_mats[hx] = neon_mat("ns_neon_" + hx, lin(hexc(hx)), 1.0)
        if WARM not in neon_mats:
            neon_mats[WARM] = neon_mat("ns_neon_" + WARM, lin(hexc(WARM)), 1.0)

        # ---------------- glyph kit for this style
        chars = sorted(set(c for l in lines for c in l[0] if c != " "))
        kit = {}
        for ch in chars:
            bs, bt = B(), B()
            build_glyph(bs, bt, st, ch, 1.0, 0, "trim_" + sid)
            code = "dot" if ch == "." else ch
            o_s = to_object(bs, "ns_glyph_%s_%s" % (st["name"], code), kit_coll, atlas, 40.0)
            o_t = to_object(bt, "ns_glyph_%s_%s_Tube" % (st["name"], code), kit_coll, white, 80.0)
            kit[ch] = (o_s, o_t)
        kits[st["name"]] = kit

        # ---------------- unique sign parts (LOD0)
        bc, bh = B(), B()
        loop = build_cabinet(bc, s, 0)
        build_hardware(bh, s, 0)
        tubes = {"A": B(), "B": B()}
        build_icon(bc, tubes, s, icon, 0)
        bulbs = [B(), B(), B()]
        nb = 0
        if s["border"] == "bulbs":
            nb = build_bulbs(bulbs, loop, 0)
        else:
            sweep(tubes["B"], loop, True, tube_profile(0.09, 0), -CAB_D - FRAME_T, 0.0, "glass")
        parts = {}
        parts["Cabinet"] = to_object(bc, "ns_%s_Cabinet" % sid, sign_coll, atlas, 40.0)
        parts["Hardware"] = to_object(bh, "ns_%s_Hardware" % sid, sign_coll, atlas, 45.0)
        for role in ("A", "B"):
            if tubes[role].f:
                parts["Tube" + role] = to_object(tubes[role], "ns_%s_Tube%s_%s" % (sid, role, s["names"]["AB".index(role)]),
                                                 sign_coll, neon_mats[cols[role]], 80.0)
        if nb:
            for k in range(3):
                parts["BulbsP%d" % k] = to_object(bulbs[k], "ns_%s_BulbsP%d" % (sid, k), sign_coll, neon_mats[WARM], 60.0)

        # ---------------- letter instances (scaled kit = per-H kit? kit is unit H: scale per line)
        # Glyph kit is cap-height 1; each line has its own cap height, so instances carry a uniform scale.
        letters = []
        lod_s, lod_tA, lod_tB = B(), B(), B()
        for li, (text, Hl, role, x0, zb) in enumerate(lines):
            x = x0
            for ci, ch in enumerate(text):
                if ch != " ":
                    o_s, o_t = kit[ch]
                    pos = (x, -CAB_D, zb)
                    letters.append(dict(char=ch, line=li + 1, role=role, colour=cols[role], scale=round(Hl, 4),
                                        pos=pos, solid=o_s, tube=o_t))
                    lod_s.off = pos
                    tb = lod_tA if role == "A" else lod_tB
                    tb.off = pos
                    adv, _ = build_glyph(lod_s, tb, st, ch, Hl, 1, "trim_" + sid)
                    x += adv
                else:
                    x += 0.36 * Hl
                x += st["track"] * Hl
        # ---------------- LOD1 merged
        lb = lod_s
        lb.off = (0, 0, 0)
        build_cabinet(lb, s, 1)
        build_hardware(lb, s, 1)
        lt = {"A": lod_tA, "B": lod_tB}
        for t_ in lt.values():
            t_.off = (0, 0, 0)
        build_icon(lb, lt, s, icon, 1)
        lbul = [B()]
        if s["border"] == "bulbs":
            build_bulbs(lbul, loop, 1)
        else:
            sweep(lt["B"], loop[::2], True, tube_profile(0.09, 1), -CAB_D - FRAME_T, 0.0, "glass")
        lod = {"Body": to_object(lb, "ns_%s_LOD1_Body" % sid, lod_coll, atlas, 40.0)}
        for role in ("A", "B"):
            lod["Tube" + role] = to_object(lt[role], "ns_%s_LOD1_Tube%s_%s" % (sid, role, s["names"]["AB".index(role)]),
                                           lod_coll, neon_mats[cols[role]], 80.0)
        if lbul[0].f:
            lod["Bulbs"] = to_object(lbul[0], "ns_%s_LOD1_Bulbs" % sid, lod_coll, neon_mats[WARM], 60.0)

        sign_objs[sid] = dict(parts=parts, letters=letters, lod=lod, lines=lines, icon=icon, nb=nb)

        # ---------------- tris
        letter_tris = sum(round(tri_count(l["solid"])) + tri_count(l["tube"]) for l in letters)
        unique = sum(tri_count(o) for o in parts.values())
        tl0 = unique + letter_tris
        tl1 = sum(tri_count(o) for o in lod.values())
        report["signs"][sid] = dict(title=s["title"], tris_lod0=tl0, tris_unique_parts=unique, tris_letter_instances=letter_tris,
                                    tris_lod1=tl1, letters=len(letters), bulbs=nb,
                                    meshparts_lod0=len(parts) + 2 * len(letters), meshparts_lod1=len(lod),
                                    parts={o.name: tri_count(o) for o in parts.values()},
                                    lod1_parts={o.name: tri_count(o) for o in lod.values()})
        if tl1 > BUDGET:
            report["warnings"].append("%s LOD1 %d tris > %d" % (sid, tl1, BUDGET))

    # ---------------- exports (all objects still at identity)
    files = {}
    for name, kit in kits.items():
        objs = [o for pair in kit.values() for o in pair]
        p = export(objs, os.path.join(OUT, "ns_glyphs_%s.fbx" % name))
        files["ns_glyphs_" + name] = os.path.basename(p)
        report["glyph_kits"][name] = dict(glyphs=sorted(kit.keys()), tris={o.name: tri_count(o) for o in objs})
        for o in objs:
            c, sz = bbox_rb(o)
            centres.append(dict(meshpart=o.name, centre=c, size=sz, frame="glyph pivot (baseline, left of ink, back plane), cap height 1"))
    for s in SIGNS:
        so = sign_objs[s["id"]]
        export(list(so["parts"].values()), os.path.join(OUT, "ns_%s.fbx" % s["id"]))
        export(list(so["lod"].values()), os.path.join(OUT, "ns_%s_LOD1.fbx" % s["id"]))
        for o in list(so["parts"].values()) + list(so["lod"].values()):
            c, sz = bbox_rb(o)
            centres.append(dict(meshpart=o.name, centre=c, size=sz, frame="sign pivot (cabinet back-plane centre)"))
            if any(len(p.vertices) != 3 for p in o.data.polygons):
                report["errors"].append("%s non-triangle" % o.name)

    # ---------------- layout json
    for s in SIGNS:
        so = sign_objs[s["id"]]
        pl = s["plate"]
        n = pl["normal"]
        piv = [pl["centre"][0] + n[0] * GAP, pl["centre"][1] + s["dz"], pl["centre"][2] + n[2] * GAP]
        right = [n[2], 0, -n[0]]     # up x n  (Roblox)
        let = []
        for l in so["letters"]:
            o = l["solid"]
            k = l["scale"]
            c, sz = bbox_rb(o)
            cpos = rb(l["pos"])
            let.append(dict(char=l["char"], line=l["line"], solid=o.name, tube=l["tube"].name,
                            tube_colour="#" + l["colour"], role=l["role"], scale=k,
                            pivot=cpos, centre=[round(cpos[i] + c[i] * k, 3) for i in range(3)],
                            size=[round(x * k, 3) for x in sz]))
        layout["signs"][s["id"]] = dict(
            title=s["title"], zone=s["zone"], building_pivot=pl["building_pivot"],
            sign_plate=dict(source=pl["source"], file=pl["file"], centre=pl["centre"], normal=pl["normal"], size=pl["size"],
                            text=pl["text"], plate_index=pl.get("plate_index")),
            mount=dict(relative_to_plate=dict(right=0.0, up=s["dz"], out=GAP,
                                              note="sign pivot = plate centre + up*%.2f + normal*%.2f; sign +Z (face) = plate normal" % (s["dz"], GAP)),
                       pivot_building_local=[round(x, 3) for x in piv],
                       cframe_building_local=dict(position=[round(x, 3) for x in piv], rightVector=right, upVector=[0, 1, 0],
                                                  lookVector=[-x for x in n],
                                                  luau="CFrame.lookAt(Vector3.new(%.3f, %.3f, %.3f), Vector3.new(%.3f, %.3f, %.3f))" % (
                                                      piv[0], piv[1], piv[2], piv[0] - n[0], piv[1], piv[2] - n[2])),
                       hide="Delete the flat plate's SurfaceGui text for this plate (the 3D sign replaces it)."),
            cabinet_size=[s["W"], s["H"]], neon=dict(A="#" + s["neon"][0], B="#" + s["neon"][1], bulbs="#" + WARM),
            colour_names=dict(A=s["names"][0], B=s["names"][1]),
            font_style=s["style"]["name"], glyph_kit="ns_glyphs_%s.fbx" % s["style"]["name"],
            parts=[dict(meshpart=o.name, role=k, centre=bbox_rb(o)[0]) for k, o in so["parts"].items()],
            letters=let,
            icon=dict(kind=so["icon"][0], centre=rb((so["icon"][1][0], -CAB_D - MED_T, so["icon"][1][1])),
                      size=so["icon"][1][2], sparkle_attachment=rb((so["icon"][1][0], -CAB_D - MED_T - 0.3, so["icon"][1][1]))),
            light=dict(type="SurfaceLight" if s["W"] > 20 else "PointLight",
                       attach_to="ns_%s_Cabinet" % s["id"], face="Front (sign +Z)",
                       note="one light per sign: Range 12-16, Brightness 1.2, Angle 120, Color = neon A, Shadows false"),
            chase=dict(parts=["ns_%s_BulbsP%d" % (s["id"], k) for k in range(3)] if so["nb"] else [],
                       bulbs=so["nb"], note="3 interleaved phases; bulb i is in phase i % 3"),
            lod1=[o.name for o in so["lod"].values()],
        )
    layout["materials"] = dict(
        atlas="ns_atlas_PBR: one SurfaceAppearance (textures/ns_atlas_Color 1024, Normal 512, Roughness 256, Metalness 256) "
              "shared by every *_Cabinet, *_Hardware, *_LOD1_Body and ns_glyph_<style>_<char> solid MeshPart.",
        neon="*_Tube*, *_Bulbs* and ns_glyph_*_Tube MeshParts: NO SurfaceAppearance, Material Neon (night) / Glass or "
             "SmoothPlastic (day), Color = the hex in the part name or the letter's tube_colour. Glyph tube meshes are "
             "colour-neutral (ns_neon_white) so one upload serves both colours.",
    )
    layout["letter_instancing"] = ("Upload each ns_glyphs_<style>.fbx once. For every letter: clone solid + tube, set "
                                   "Size = size (uniform scale 'scale' of the cap-height-1 kit mesh), CFrame = signCFrame * "
                                   "CFrame.new(centre) (no rotation), tube Color = tube_colour. All positions are sign-local "
                                   "Roblox studs from the sign pivot.")
    with open(os.path.join(OUT, "neon_signs_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=2)
    with open(os.path.join(OUT, "neon_signs_PartCentres.json"), "w") as fh:
        json.dump(dict(pivot_note="Sign parts: sign pivot = cabinet back-plane centre. Glyph kit: glyph pivot.",
                       axes="Roblox (X right, Y up, Z out of the sign face), studs", parts=centres), fh, indent=2)
    tex_bytes = {k: os.path.getsize(v) for k, v in tex_paths.items()}
    report["textures"] = dict(files={os.path.basename(v): round(tex_bytes[k] / 1024.0, 1) for k, v in tex_paths.items()},
                              total_mb=round(sum(tex_bytes.values()) / 2 ** 20, 2),
                              runtime_mb_est=round((1024 * 1024 + 512 * 512 + 2 * 256 * 256) * 4 * 4 / 3 / 2 ** 20, 1))
    report["fbx_kb"] = {f: round(os.path.getsize(os.path.join(OUT, f)) / 1024.0, 1) for f in os.listdir(OUT) if f.endswith(".fbx")}

    # ---------------- preview scene
    previews(sign_objs, kits, neon_mats, report)
    with open(os.path.join(OUT, "neon_signs_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "neon_signs.blend"))
    print(json.dumps({k: (v["tris_lod0"], v["tris_unique_parts"], v["tris_lod1"]) for k, v in report["signs"].items()}))
    print("textures", report["textures"])
    print("errors", report["errors"], "warnings", report["warnings"])


# ============================================================== previews
GRID = {"bakery": (0, 0), "candy": (1, 0), "trucks": (0, 1), "donuts": (1, 1), "creamery": (0, 2), "cereal": (1, 2)}
CELL_W, CELL_H = 46.0, 13.0


def previews(sign_objs, kits, neon_mats, report):
    scene = bpy.context.scene
    for o in bpy.data.collections["GlyphKit"].objects:
        o.hide_render = True
        o.hide_set(True)
    for o in bpy.data.collections["LOD1"].objects:
        o.hide_render = True
        o.hide_set(True)
    stage = bpy.data.collections.new("Preview")
    scene.collection.children.link(stage)
    wall_mats, lights = {}, []
    tube_inst = []     # (obj, hex)
    for s in SIGNS:
        sid = s["id"]
        so = sign_objs[sid]
        gx, gy = GRID[sid]
        loc = ((gx - 0.5) * CELL_W, 0.0, (1 - gy) * CELL_H)
        root = bpy.data.objects.new("Sign_" + sid, None)
        stage.objects.link(root)
        root.location = loc
        for o in so["parts"].values():
            o.parent = root
        for l in so["letters"]:
            for src, kind in ((l["solid"], "s"), (l["tube"], "t")):
                inst = bpy.data.objects.new("%s_%s_%s" % (src.name, sid, kind), src.data)
                stage.objects.link(inst)
                inst.parent = root
                inst.location = l["pos"]
                inst.scale = (l["scale"],) * 3
                if kind == "t":
                    inst.material_slots[0].link = "OBJECT"
                    inst.material_slots[0].material = neon_mats[l["colour"]]
        # wall slab (preview only)
        wm = bpy.data.materials.new("wall_" + sid)
        wm.use_nodes = True
        wb = wm.node_tree.nodes.get("Principled BSDF")
        wb.inputs["Base Color"].default_value = (*lin(hexc(s["wall"])), 1)
        wb.inputs["Roughness"].default_value = 0.85
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        w = bpy.context.active_object
        w.name = "wall_" + sid
        for c in w.users_collection:
            c.objects.unlink(w)
        stage.objects.link(w)
        w.parent = root
        w.scale = (s["W"] + 7.0, 1.0, s["H"] + 4.5)
        w.location = (0.0, GAP + 0.5, 0.3)
        w.data.materials.append(wm)
        ld = bpy.data.lights.new("spill_" + sid, "POINT")
        ld.color = lin(hexc(s["neon"][0]))
        ld.energy = 0.0
        ld.shadow_soft_size = 2.0
        lo = bpy.data.objects.new("spill_" + sid, ld)
        stage.objects.link(lo)
        lo.parent = root
        lo.location = (0.0, -2.5, 0.0)
        lights.append((lo, s))
    # world + camera
    world = bpy.data.worlds.new("ns_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    cam_d = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    sun_d = bpy.data.lights.new("sun", "SUN")
    sun = bpy.data.objects.new("sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(55), math.radians(-15), math.radians(-35))
    scene.render.engine = "BLENDER_EEVEE"
    try:
        scene.eevee.taa_render_samples = 48
    except AttributeError:
        pass
    for attr, val in (("use_raytracing", True), ("use_shadows", True)):
        try:
            setattr(scene.eevee, attr, val)
        except AttributeError:
            pass
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except TypeError:
        pass
    scene.render.resolution_x, scene.render.resolution_y = 2000, 1150
    scene.render.image_settings.file_format = "PNG"
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 98.0
    cam.location = (-22.0, -110.0, 14.0)
    pbr_bake._look_at(cam, (0.0, 0.0, 0.5))

    def set_mode(night):
        for hx, m in neon_mats.items():
            c = lin(hexc(hx))
            if night:
                set_neon(m, c, (0.02, 0.02, 0.02), 4.5 if hx != WARM else 3.0)
            else:
                set_neon(m, c, tuple(0.55 + 0.45 * x for x in c), 0.8 if hx != WARM else 0.3)
        # chase still-frame: dim phases 1 and 2 at night
        for s in SIGNS:
            for k in range(3):
                o = sign_objs[s["id"]]["parts"].get("BulbsP%d" % k)
                if o is None:
                    continue
                if night:
                    mm = bpy.data.materials.get("bulb_p%d" % k) or bpy.data.materials.new("bulb_p%d" % k)
                    mm.use_nodes = True
                    set_neon(mm, lin(hexc(WARM)), (0.05, 0.04, 0.02), (4.0, 1.4, 0.35)[k])
                    o.data.materials[0] = mm
                else:
                    o.data.materials[0] = neon_mats[WARM]
        for lo, s in lights:
            lo.data.energy = 900.0 if night else 0.0
        bg.inputs["Color"].default_value = (0.012, 0.016, 0.04, 1) if night else (0.55, 0.7, 0.9, 1)
        bg.inputs["Strength"].default_value = 1.0
        sun_d.energy = 0.25 if night else 4.0
        sun_d.color = (0.6, 0.7, 1.0) if night else (1.0, 0.96, 0.9)

    set_mode(False)
    day = os.path.join(PREV, "neon_signs_day.png")
    scene.render.filepath = day
    bpy.ops.render.render(write_still=True)
    set_mode(True)
    night = os.path.join(PREV, "neon_signs.png")
    scene.render.filepath = night
    bpy.ops.render.render(write_still=True)
    bloom(night)
    # 3/4 close-up of the Cereal + Creamery signs at night (depth, bulbs, transformer, brackets)
    cam_d.type = "PERSP"
    cam_d.lens = 50
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    tgt = ((1 - 0.5) * CELL_W, 0.0, (1 - 2) * CELL_H + 0.5)
    cam.location = (tgt[0] + 26.0, -30.0, tgt[2] + 9.0)
    pbr_bake._look_at(cam, tgt)
    det = os.path.join(PREV, "neon_signs_detail.png")
    scene.render.filepath = det
    bpy.ops.render.render(write_still=True)
    bloom(det)
    report["previews"] = [os.path.relpath(p, _HERE) for p in (night, day, det)]


def box_blur(a, r):
    for ax in (0, 1):
        c = np.cumsum(a, axis=ax)
        pad = np.zeros_like(np.take(c, [0], axis=ax))
        c = np.concatenate([pad, c], axis=ax)
        n = a.shape[ax]
        lo = np.clip(np.arange(n) - r, 0, n)
        hi = np.clip(np.arange(n) + r + 1, 0, n)
        a = (np.take(c, hi, axis=ax) - np.take(c, lo, axis=ax)) / (hi - lo).reshape([-1 if i == ax else 1 for i in range(a.ndim)])
    return a


def bloom(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    rgb = px[..., :3].astype(np.float64)
    lum = rgb.max(axis=2)
    bright = rgb * np.clip((lum - 0.7) / 0.3, 0, 1)[..., None]
    glow = np.zeros_like(rgb)
    for r, k in ((4, 0.55), (14, 0.45), (40, 0.35)):
        b_ = bright
        for _ in range(3):
            b_ = box_blur(b_, r)
        glow += b_ * k
    out = 1 - (1 - np.clip(rgb, 0, 1)) * (1 - np.clip(glow, 0, 1))
    px[..., :3] = out
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


if __name__ == "__main__":
    main()
