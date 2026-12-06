"""Critter Snack Heist: procedural prop kit (snacks, den pieces, trap).

Run inside Blender (builds, validates, saves the .blend):
    blender --background --factory-startup --python build_prop_kit.py -- --out <dir>

Geometry-only dry run (no Blender needed, uses any Python 3.8+; writes nothing):
    python build_prop_kit.py --dry-run

Options (after the "--" when run through Blender):
    --out DIR        output folder (created if missing). Required unless --dry-run.
    --only a,b,c     build only these asset ids.
    --layout         spread objects on a grid for review (object LOCATION only;
                     rotation/scale stay identity and export_fbx.py zeroes location).
    --no-fail        exit 0 even if a budget check fails.
    --dry-run        build geometry in pure Python, print the report, write nothing.

Conventions (SPEC 8.4, role doc):
    * 1 Blender unit = 1 stud. Z up in Blender; the FBX export converts to Y up.
    * Every asset is ONE mesh object, origin at bottom-centre (z = 0 is the base),
      identity rotation/scale (transforms are baked into vertices), outward normals,
      flat shading, fully triangulated, one material using the shared palette atlas.
    * Cute faces point Blender -Y (the "Front" view).
    * Object, mesh and collection names equal the SPEC ids (e.g. snack_cookie_choc).
    * Original IP only: generic foods, a paw print, a shield. No logos or mascots
      from any other game.
"""

import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import palette  # noqa: E402  (shared colours, pure Python)

try:
    import bpy      # noqa: F401
    import bmesh    # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# =============================================================== style switches
# REALISTIC (default since owner decision 2026-12-06): no cartoon faces/sparkles on food,
# more segments + smoothed profiles, PBR bake in Blender. STYLIZED: flat palette atlas.
REALISTIC = True
SEG_MULT = 1.0        # set by configure(); multiplies lathe segments / profile rings


def configure(style):
    global REALISTIC, SEG_MULT
    REALISTIC = style == "realistic"
    SEG_MULT = 2.5 if REALISTIC else 1.0


def _seg(n):
    return max(3, int(round(n * SEG_MULT)))


def _catmull(points, sub, closed=False):
    """Catmull-Rom resample: `sub` sub-segments per original segment. Works on 2D/3D."""
    if sub <= 1 or len(points) < 3:
        return list(points)
    pts = list(points)
    cnt = len(pts)
    segs = cnt if closed else cnt - 1
    out = []
    for i in range(segs):
        p0 = pts[(i - 1) % cnt] if closed else pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[(i + 1) % cnt]
        p3 = pts[(i + 2) % cnt] if closed else pts[min(i + 2, cnt - 1)]
        for j in range(sub):
            t = j / float(sub)
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[d] + (-p0[d] + p2[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2
                                    + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3) for d in range(len(p1))))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


# =============================================================== small vector math

def _v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    length = math.sqrt(_dot(a, a))
    if length < 1e-12:
        return (0.0, 0.0, 0.0)
    return (a[0] / length, a[1] / length, a[2] / length)


def _rot_matrix(rx, ry, rz):
    """Blender XYZ Euler (degrees): R = Rz @ Ry @ Rx."""
    ax, ay, az = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    rx_m = ((1, 0, 0), (0, cx, -sx), (0, sx, cx))
    ry_m = ((cy, 0, sy), (0, 1, 0), (-sy, 0, cy))
    rz_m = ((cz, -sz, 0), (sz, cz, 0), (0, 0, 1))

    def mul(a, b):
        return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))

    return mul(rz_m, mul(ry_m, rx_m))


def _apply(m, p):
    return (
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2],
    )


def _linspace(a, b, count):
    if count == 1:
        return [a]
    return [a + (b - a) * i / (count - 1) for i in range(count)]


def _signed_volume(verts, faces):
    vol = 0.0
    for f in faces:
        v0 = verts[f[0]]
        for i in range(1, len(f) - 1):
            vol += _dot(v0, _cross(verts[f[i]], verts[f[i + 1]])) / 6.0
    return vol


def _ccw(poly):
    area = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        area += x0 * y1 - x1 * y0
    return list(poly) if area >= 0 else list(reversed(poly))


# =============================================================== mesh builder

class Mesh:
    """Polygon soup with one palette colour per face. Pure Python."""

    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.colors = []
        self.part_volumes = []   # (label, signed volume) for winding checks

    def add(self, prim, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0), label=""):
        if isinstance(prim, Mesh):
            verts, faces, cols = prim.verts, prim.faces, prim.colors
        else:
            verts, faces, cols = prim
        if isinstance(scale, (int, float)):
            scale = (scale, scale, scale)
        r = _rot_matrix(*rot)
        flip = scale[0] * scale[1] * scale[2] < 0
        base = len(self.verts)
        new_verts = [_v_add(_apply(r, (v[0] * scale[0], v[1] * scale[1], v[2] * scale[2])), loc) for v in verts]
        new_faces = [tuple(base + i for i in (reversed(f) if flip else f)) for f in faces]
        for c in cols:
            palette.color_index(c)   # fail fast on a typo
        self.verts.extend(new_verts)
        self.faces.extend(new_faces)
        self.colors.extend(cols)
        local_faces = [tuple(i - base for i in f) for f in new_faces]
        self.part_volumes.append((label or "part%d" % len(self.part_volumes),
                                  _signed_volume(new_verts, local_faces)))
        return self

    @property
    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def bbox(self):
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _col(spec, i, j):
    if callable(spec):
        return spec(i, j)
    if isinstance(spec, (list, tuple)):
        return spec[i]
    return spec


# =============================================================== primitives
# Each returns (verts, faces, colors) in local space with outward winding.

def lathe(profile, n, color, start=None, closed=False, cap_colors=(None, None), exact=False):
    """Revolve a (radius, z) profile around +Z.

    The profile must run counter-clockwise in the (radius right, z up) half plane:
    bottom -> outside -> top. Points with radius 0 become a single apex vertex.
    `color` is a name, a list (one per band) or f(band, segment) -> name.
    Default start angle puts a face centre exactly at -Y (the front).
    """
    if not exact and SEG_MULT > 1.0:
        n = _seg(n)
        sub = int(round(SEG_MULT)) if len(profile) >= 3 else 1
        if sub > 1:
            first_apex = profile[0][0] <= 1e-9 and not closed
            last_apex = profile[-1][0] <= 1e-9 and not closed
            fine = _catmull(profile, sub, closed)
            fixed = []
            for i, (r, z) in enumerate(fine):
                is_end = (i == 0 and first_apex) or (i == len(fine) - 1 and last_apex)
                fixed.append((0.0 if is_end else max(r, 0.003), z))
            profile = fixed
            base_color = color
            if callable(base_color):
                color = lambda b, k, _c=base_color, _s=sub: _c(b // _s, k)          # noqa: E731
            elif isinstance(base_color, (list, tuple)):
                color = [base_color[min(b // sub, len(base_color) - 1)] for b in range(len(profile))]
    if start is None:
        start = -90.0 - 180.0 / n
    verts, rings = [], []
    for r, z in profile:
        if r <= 1e-9 and not closed:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            ring = []
            for k in range(n):
                a = math.radians(start + 360.0 * k / n)
                ring.append(len(verts))
                verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(ring)
    faces, cols = [], []
    count = len(profile)
    bands = count if closed else count - 1
    for b in range(bands):
        a_ring, b_ring = rings[b], rings[(b + 1) % count]
        if len(a_ring) == 1 and len(b_ring) == 1:
            continue
        for k in range(n):
            k1 = (k + 1) % n
            if len(a_ring) == 1:
                f = (a_ring[0], b_ring[k1], b_ring[k])
            elif len(b_ring) == 1:
                f = (a_ring[k], a_ring[k1], b_ring[0])
            else:
                f = (a_ring[k], a_ring[k1], b_ring[k1], b_ring[k])
            faces.append(f)
            cols.append(_col(color, b, k))
    if not closed:
        if len(rings[0]) > 1:
            faces.append(tuple(reversed(rings[0])))
            cols.append(cap_colors[0] or _col(color, 0, 0))
        if len(rings[-1]) > 1:
            faces.append(tuple(rings[-1]))
            cols.append(cap_colors[1] or _col(color, bands - 1, 0))
    return verts, faces, cols


def lathe_radius(profile, z, closed=False):
    """Largest profile radius at height z (outer surface)."""
    best = 0.0
    count = len(profile)
    segs = count if closed else count - 1
    for i in range(segs):
        r0, z0 = profile[i]
        r1, z1 = profile[(i + 1) % count]
        lo, hi = min(z0, z1), max(z0, z1)
        if lo - 1e-9 <= z <= hi + 1e-9:
            t = 0.0 if abs(z1 - z0) < 1e-9 else (z - z0) / (z1 - z0)
            best = max(best, r0 + (r1 - r0) * t, r0 if abs(z1 - z0) < 1e-9 else 0.0)
    return best


def front_y(profile, n, z, x=0.0, loc=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0), closed=False):
    """World Y of the front (-Y) surface of an unrotated lathe at (x, z)."""
    zl = (z - loc[2]) / scale[2]
    r = lathe_radius(profile, zl, closed) * math.cos(math.pi / n)
    xl = (x - loc[0]) / scale[0]
    return loc[1] - scale[1] * math.sqrt(max(r * r - xl * xl, 0.0))


def sphere_profile(r, rings):
    pts = [(0.0, -r)]
    for i in range(1, rings):
        th = math.radians(-90.0 + 180.0 * i / rings)
        pts.append((r * math.cos(th), r * math.sin(th)))
    pts.append((0.0, r))
    return pts


def sphere(r, n, rings, color):
    """UV sphere centred on the origin. Tris = 2 * n * (rings - 1)."""
    if SEG_MULT > 1.0:
        n, rings = _seg(n), max(rings, int(round(rings * SEG_MULT)))
    return lathe(sphere_profile(r, rings), n, color, exact=True)


def cylinder(r, h, n, color, r_top=None, cap_colors=(None, None)):
    """Base at z = 0. Tris = 4n - 4."""
    return lathe([(r, 0.0), (r if r_top is None else r_top, h)], n, color, cap_colors=cap_colors)


def cone(r, h, n, color):
    """Base at z = 0, apex at z = h. Tris = 2n - 2."""
    return lathe([(r, 0.0), (0.0, h)], n, color)


def disc(r, depth, n, color):
    """Thin coin centred on the origin, axis Z. Tris = 4n - 4."""
    return lathe([(r, -depth / 2.0), (r, depth / 2.0)], n, color)


def box(sx, sy, sz, color):
    """Centred box. `color` is a name or a list [bottom, top, front, back, left, right]."""
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    verts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
    cols = [_col(color, i, 0) for i in range(6)]
    return verts, faces, cols


def prism(poly, levels, color, cap_colors=(None, None)):
    """Extrude a 2D polygon (XY) through z levels. levels = [(z, scale), ...] ascending.
    `color` is a name, a list per layer, or f(layer, edge) -> name. Concave polygons
    are fine: Blender triangulates the caps with ear clipping."""
    poly = _ccw(poly)
    m = len(poly)
    verts, rings = [], []
    for z, s in levels:
        ring = []
        for x, y in poly:
            ring.append(len(verts))
            verts.append((x * s, y * s, z))
        rings.append(ring)
    faces, cols = [], []
    layers = len(levels) - 1
    for layer in range(layers):
        lo, hi = rings[layer], rings[layer + 1]
        for i in range(m):
            i1 = (i + 1) % m
            faces.append((lo[i], lo[i1], hi[i1], hi[i]))
            cols.append(_col(color, layer, i))
    faces.append(tuple(reversed(rings[0])))
    cols.append(cap_colors[0] or _col(color, 0, 0))
    faces.append(tuple(rings[-1]))
    cols.append(cap_colors[1] or _col(color, layers - 1, 0))
    return verts, faces, cols


def sweep(path, section, color, ref=(0.0, 1.0, 0.0)):
    """Closed 2D section (u along N, v along B) swept along a 3D path, capped.
    `ref` should be roughly perpendicular to the path's plane.
    Tris = 2*m*(k-1) + 2*(m-2) for m section points and k path points."""
    section = _ccw(section)
    sub = int(round(SEG_MULT))
    if sub > 1 and len(path) >= 3:
        path = _catmull(path, sub)
        base_color = color
        if callable(base_color):
            color = lambda i, j, _c=base_color, _s=sub: _c(i // _s, j)              # noqa: E731
    k, m = len(path), len(section)
    verts, rings = [], []
    for i in range(k):
        t = _norm(_v_sub(path[min(i + 1, k - 1)], path[max(i - 1, 0)]))
        nrm = _cross(t, ref)
        if _dot(nrm, nrm) < 1e-10:
            nrm = _cross(t, (1.0, 0.0, 0.0))
        nrm = _norm(nrm)
        bin_ = _cross(t, nrm)
        ring = []
        for u, v in section:
            ring.append(len(verts))
            verts.append(_v_add(path[i], _v_add(_v_scale(nrm, u), _v_scale(bin_, v))))
        rings.append(ring)
    faces, cols = [], []
    for i in range(k - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(m):
            j1 = (j + 1) % m
            faces.append((a[j], a[j1], b[j1], b[j]))
            cols.append(_col(color, i, j))
    faces.append(tuple(reversed(rings[0])))
    cols.append(_col(color, 0, 0))
    faces.append(tuple(rings[-1]))
    cols.append(_col(color, k - 2, 0))
    return verts, faces, cols


def star(size, thick, color, inner=0.45):
    """5-point star in XY, extruded along Z. Tris = 36."""
    pts = []
    for i in range(10):
        r = size if i % 2 == 0 else size * inner
        a = math.radians(90.0 + 36.0 * i)
        pts.append((r * math.cos(a), r * math.sin(a)))
    return prism(pts, [(-thick / 2.0, 1.0), (thick / 2.0, 1.0)], color)


def _tri_section(r):
    return [(r * math.cos(math.radians(90 + 120 * i)), r * math.sin(math.radians(90 + 120 * i))) for i in range(3)]


# =============================================================== decoration helpers

def face(m, loc, yaw=0.0, tilt=0.0, sep=0.12, eye_r=0.05, eye_z=0.04, smile=True,
         smile_w=0.08, smile_z=-0.05, cheeks=True, curve=None):
    """Cute face. Built in a local frame where the surface is the plane y = 0 and the
    face looks toward -Y, then rotated by Rx(tilt) and Rz(yaw) and moved to `loc`.
    `curve` = horizontal surface radius, so side features follow a round body.
    Tris: eyes 32, cheeks 40, smile 26. Skipped in REALISTIC mode (realistic food)."""
    if REALISTIC:
        return
    f = Mesh("face")

    def back(x):
        if not curve:
            return 0.0
        return curve - math.sqrt(max(curve * curve - x * x, 0.0))

    for side in (-1.0, 1.0):
        x = side * sep
        f.add(disc(eye_r, 0.06, 5, "ink"), loc=(x, back(x), eye_z), rot=(90, 0, 0), scale=(1.0, 1.35, 1.0))
    if cheeks:
        for side in (-1.0, 1.0):
            x = side * sep * 1.75
            f.add(disc(eye_r * 0.9, 0.05, 6, "cheek_pink"), loc=(x, back(x), smile_z + 0.01),
                  rot=(90, 0, 0), scale=(1.4, 0.8, 1.0))
    if smile:
        path = []
        for a in _linspace(200.0, 340.0, 5):
            ar = math.radians(a)
            x = smile_w * math.cos(ar)
            z = smile_z + 0.6 * smile_w * (math.sin(ar) + 0.6)
            path.append((x, back(x) - 0.005, z))
        f.add(sweep(path, _tri_section(0.022), "ink", ref=(0.0, 1.0, 0.0)))
    m.add(f, loc=loc, rot=(tilt, 0.0, yaw), label="face")


def paw(m, loc, color, size=1.0, yaw=0.0, tilt=0.0):
    """Paw-print emblem facing -Y. Tris = 88."""
    p = Mesh("paw")
    p.add(disc(0.16 * size, 0.05, 8, color), loc=(0.0, 0.0, -0.06 * size), rot=(90, 0, 0), scale=(1.25, 1.0, 1.0))
    for x, z in ((-0.15, 0.11), (0.0, 0.17), (0.15, 0.11)):
        p.add(disc(0.07 * size, 0.05, 6, color), loc=(x * size, 0.0, z * size), rot=(90, 0, 0))
    m.add(p, loc=loc, rot=(tilt, 0.0, yaw), label="paw")


def sparkle(m, loc, size=0.14, yaw=0.0):
    if REALISTIC:      # rarity is shown by in-game glow/beam VFX now
        return
    m.add(star(size, 0.05, "sparkle"), loc=loc, rot=(90, 0, yaw), label="sparkle")


def acorn_finial(m, loc):
    """Acorn knob for shelf tops. Tris = 64."""
    m.add(sphere(0.18, 6, 3, "wood"), loc=loc, label="acorn")
    m.add(lathe([(0.2, 0.0), (0.2, 0.06), (0.1, 0.14), (0.0, 0.16)], 6, "wood_dark"),
          loc=(loc[0], loc[1], loc[2] + 0.04), label="acorn_cap")
    m.add(cone(0.03, 0.08, 4, "wood_dark"), loc=(loc[0], loc[1], loc[2] + 0.19), label="acorn_stem")


# =============================================================== snacks: Common (~200)

def build_snack_roll():
    m = Mesh("snack_roll")
    n = _seg(10)
    prof = [(0, -0.65), (0.26, -0.55), (0.40, -0.35), (0.45, 0.0), (0.40, 0.35), (0.26, 0.55), (0, 0.65)]
    if SEG_MULT > 1.0:
        prof = _catmull(prof, int(round(SEG_MULT)))
        prof = [(0.0, z) if i in (0, len(prof) - 1) else (max(r, 0.003), z) for i, (r, z) in enumerate(prof)]
    start = -90.0 - 180.0 / n

    def col(b, k):
        a = math.radians(start + 360.0 * (k + 0.5) / n)
        return "bread" if -math.cos(a) > -0.25 else "dough"   # local -X becomes world up

    # lathe along local Z, laid along world X; local X squashed (becomes height)
    m.add(lathe(prof, n, col, exact=True), loc=(0, 0, 0.36), rot=(0, 90, 0), scale=(0.8, 1, 1), label="bun")
    for x in (-0.35, 0.0, 0.35):
        ztop = 0.36 + 0.8 * lathe_radius(prof, x)
        sink = 0.05 if REALISTIC else 0.015           # realistic: shallow slashes showing pale crumb
        m.add(box(0.07, 0.42, 0.07, "dough" if REALISTIC else "bread_dark"), loc=(x, 0, ztop - sink),
              rot=(0, 0, 25), label="score")
    rf = lathe_radius(prof, 0.0) * math.cos(math.pi / n)
    y = -math.sqrt(rf * rf - ((0.40 - 0.36) / 0.8) ** 2)
    face(m, (0, y, 0.40), sep=0.13, eye_r=0.045, eye_z=0.03, smile=False, cheeks=False)
    return m


def build_snack_donut():
    m = Mesh("snack_donut")
    n, big_r, r = 10, 0.4, 0.17
    prof = [(big_r + r * math.cos(math.radians(-90 + 60 * i)), r + r * math.sin(math.radians(-90 + 60 * i)))
            for i in range(6)]

    def col(b, k):
        if b in (2, 3):
            return "frosting_pink"
        if b == 1:
            if REALISTIC:
                return "frosting_pink" if k % 7 in (0, 3) else "bread"   # occasional drips
            return "frosting_pink" if k % 2 == 0 else "bread"      # drips
        if b == 4:
            return "bread" if REALISTIC else ("frosting_pink" if k % 3 == 0 else "bread")
        return "bread"

    m.add(lathe(prof, n, col, closed=True), label="ring")
    for i, ang in enumerate((40, 160, 280)):
        a = math.radians(ang)
        c = ("sprinkle_yellow", "sprinkle_blue", "sprinkle_green")[i]
        m.add(box(0.12, 0.035, 0.035, c), loc=(big_r * math.cos(a), big_r * math.sin(a), 0.335),
              rot=(0, 0, ang + 70), label="sprinkle")
    if REALISTIC:                   # a proper scatter of sprinkles on the icing
        cols3 = ("sprinkle_yellow", "sprinkle_blue", "sprinkle_green", "white", "sprinkle_yellow")
        for i in range(18):
            ang = i * 137.5
            a = math.radians(ang)
            rr = big_r + (0.07 if i % 2 else -0.06) * ((i % 3) / 2.0 + 0.4)
            m.add(box(0.1, 0.03, 0.03, cols3[i % 5]), loc=(rr * math.cos(a), rr * math.sin(a), 0.33 - abs(rr - big_r) * 0.4),
                  rot=(0, 0, ang * 1.7), label="sprinkle")
    y = front_y(prof, n, 0.18, closed=True)
    face(m, (0, y, 0.18), sep=0.1, eye_r=0.04, eye_z=0.0, smile=False, cheeks=False, curve=-y)
    return m


def build_snack_cookie_choc():
    m = Mesh("snack_cookie_choc")
    m.add(lathe([(0.55, 0.0), (0.62, 0.1), (0.55, 0.2)], 14, "bread_dark",
                cap_colors=("bread_dark", "bread")), label="cookie")
    for x, y in ((0.3, 0.15), (-0.3, 0.18), (0.0, 0.36), (0.38, -0.22), (-0.38, -0.22), (0.08, 0.1)):
        m.add(cone(0.07, 0.07, 4, "choc_dark"), loc=(x, y, 0.185), rot=(0, 0, 30), label="chip")
    # face lies on the top surface, looking up; its "up" points to +Y (away from viewer)
    face(m, (0, -0.2, 0.2), tilt=-90, sep=0.13, eye_r=0.05, eye_z=0.06, smile_z=-0.06,
         smile_w=0.08, cheeks=False)
    return m


def build_snack_pretzel():
    m = Mesh("snack_pretzel")
    pts = [(-0.2, 0.12), (0.2, 0.45), (0.5, 0.85), (0.45, 1.15), (0.2, 1.22), (0.0, 1.0),
           (-0.2, 1.22), (-0.45, 1.15), (-0.5, 0.85), (-0.2, 0.45), (0.2, 0.12)]
    path = [(x, 0.0, z - 0.03) for x, z in pts]
    ns = _seg(5)
    section = [(0.09 * math.cos(math.radians(90 + 360.0 / ns * i)), 0.09 * math.sin(math.radians(90 + 360.0 / ns * i)))
               for i in range(ns)]
    m.add(sweep(path, section, "bread_dark", ref=(0.0, 1.0, 0.0)), label="knot")
    for i, idx in enumerate((2, 4, 6, 8)):
        x, _, z = path[idx]
        m.add(box(0.055, 0.055, 0.055, "salt"), loc=(x, -0.085, z), rot=(20 * i, 30, 45), label="salt")
    face(m, (0, -0.1, 0.26), sep=0.07, eye_r=0.035, eye_z=0.0, smile=False, cheeks=False)
    return m


def build_snack_gummy():
    m = Mesh("snack_gummy")
    c = "gummy_red"
    m.add(sphere(0.3, 8, 4, c), loc=(0, 0, 0.38), scale=(1, 0.85, 1.2), label="body")
    head_loc, head_scale = (0, 0, 0.86), (1.05, 0.9, 0.95)
    m.add(sphere(0.25, 8, 4, c), loc=head_loc, scale=head_scale, label="head")
    for s in (-1, 1):
        m.add(sphere(0.09, 5, 2, c), loc=(0.17 * s, 0, 1.06), label="ear")
        m.add(sphere(0.11, 5, 2, c), loc=(0.29 * s, -0.02, 0.48), scale=(1, 1, 1.3), label="arm")
        m.add(sphere(0.12, 5, 2, c), loc=(0.14 * s, -0.04, 0.1), scale=(1.1, 1.3, 0.8), label="leg")
    y = front_y(sphere_profile(0.25, 4), 8, 0.88, loc=head_loc, scale=head_scale)
    face(m, (0, y, 0.88), sep=0.08, eye_r=0.035, eye_z=0.02, smile=False, cheeks=False, curve=-y)
    return m


def build_snack_corndog():
    m = Mesh("snack_corndog")
    n = 8
    prof = [(0, -0.55), (0.15, -0.5), (0.22, -0.35), (0.22, 0.35), (0.15, 0.5), (0, 0.55)]
    m.add(lathe(prof, n, "batter"), loc=(-0.15, 0, 0.22), rot=(0, 90, 0), label="body")
    m.add(cylinder(0.04, 0.5, 5, "stick"), loc=(0.38, 0, 0.22), rot=(0, 90, 0), label="stick")
    path = [(x, 0.08 * (1 if i % 2 == 0 else -1), 0.43) for i, x in enumerate(_linspace(-0.47, 0.17, 6))]
    m.add(sweep(path, _tri_section(0.035), "mustard", ref=(0.0, 0.0, 1.0)), label="mustard")
    face(m, (-0.15, -0.22 * math.cos(math.pi / n), 0.24), sep=0.11, eye_r=0.04, eye_z=0.0,
         smile=False, cheeks=False)
    return m


# =============================================================== snacks: Rare (~400)

def build_snack_cake_slice():
    m = Mesh("snack_cake_slice")
    tip = (0.75 - 0.15, 0.0)
    arc = [(0.75 - 0.15 + 1.2 * math.cos(math.radians(a)), 1.2 * math.sin(math.radians(a)))
           for a in _linspace(158, 202, _seg(8))]
    poly = [tip] + arc
    levels = [(0.0, 1), (0.22, 1), (0.3, 1), (0.52, 1), (0.6, 1), (0.7, 1)]
    m.add(prism(poly, levels, ["sponge", "strawberry", "sponge", "cream", "frosting_pink"],
                cap_colors=("sponge", "frosting_pink")), label="wedge")
    for loc in ((-0.42, 0.28, 0.72), (-0.42, -0.28, 0.72), (-0.48, 0.0, 0.73)):
        m.add(sphere(0.09, 8, 3, "cream"), loc=loc, label="dollop")
    m.add(lathe([(0, 0), (0.1, 0.04), (0.12, 0.12), (0.06, 0.2), (0, 0.22)], 8, "strawberry"),
          loc=(0.05, 0, 0.69), label="berry")
    for yaw in (0, 120, 240):
        m.add(cone(0.05, 0.12, 4, "lettuce"), loc=(0.05, 0, 0.89), rot=(70, 0, yaw), label="leaf")
    b = arc[-1]                     # side edge from the last arc point to the tip faces -Y
    d = (tip[0] - b[0], tip[1] - b[1])
    nx, ny = d[1], -d[0]
    yaw = math.degrees(math.atan2(ny, nx)) + 90.0
    px, py = b[0] + 0.45 * d[0], b[1] + 0.45 * d[1]
    face(m, (px, py, 0.41), yaw=yaw, sep=0.1, eye_r=0.04, eye_z=0.04, smile_z=-0.05, smile_w=0.06)
    return m


def build_snack_candy_apple():
    m = Mesh("snack_candy_apple")
    n = 14
    prof = [(0, 0.06), (0.28, 0.0), (0.48, 0.16), (0.55, 0.42), (0.47, 0.68), (0.26, 0.8), (0, 0.72)]
    m.add(lathe(prof, n, "candy_red"), loc=(0, 0, 0.02), label="apple")
    m.add(lathe([(0, 0.0), (0.6, 0.0), (0.62, 0.05), (0, 0.07)], n, "cherry"), label="puddle")
    m.add(cylinder(0.04, 0.55, 6, "wood"), loc=(0, 0, 0.66), label="stick")
    m.add(cone(0.06, 0.12, 4, "sprinkle_blue"), loc=(0, 0, 0.86), rot=(0, 90, 0), label="bow")
    m.add(cone(0.06, 0.12, 4, "sprinkle_blue"), loc=(0, 0, 0.86), rot=(0, -90, 0), label="bow")
    y = front_y(prof, n, 0.44, loc=(0, 0, 0.02))
    face(m, (0, y, 0.44), sep=0.12, eye_r=0.05, eye_z=0.05, smile_z=-0.06, smile_w=0.08, curve=-y)
    return m


def build_snack_taco():
    m = Mesh("snack_taco")
    half = [(0.6 * math.cos(math.radians(a)), 0.6 * math.sin(math.radians(a))) for a in _linspace(180, 360, _seg(11))]
    shell = prism(half, [(-0.04, 1), (0.04, 1)], "taco_shell")
    m.add(shell, loc=(0, -0.16, 0.6), rot=(102, 0, 0), label="shell_front")   # top splays to -Y
    m.add(shell, loc=(0, 0.16, 0.6), rot=(78, 0, 0), label="shell_back")
    for x in (-0.44, -0.22, 0.0, 0.22, 0.44):
        m.add(sphere(0.12, 6, 2, "lettuce"), loc=(x, 0, 0.6), scale=(1, 1.2, 0.7), label="lettuce")
    for x in (-0.33, -0.11, 0.11, 0.33):
        m.add(sphere(0.12, 6, 2, "meat"), loc=(x, 0, 0.52), scale=(1, 1, 0.8), label="meat")
    for i, x in enumerate((-0.3, -0.05, 0.18, 0.4)):
        m.add(box(0.1, 0.1, 0.1, "tomato"), loc=(x, 0.04 * (-1) ** i, 0.68), rot=(0, 0, 20), label="tomato")
    for i, (x, y) in enumerate(((-0.2, 0.05), (0.08, -0.05), (0.3, 0.0))):
        m.add(box(0.2, 0.03, 0.03, "cheese"), loc=(x, y, 0.71), rot=(0, 0, 30 * i), label="cheese")
    face(m, (0, -0.135, 0.3), tilt=12, sep=0.12, eye_r=0.045, eye_z=0.05, smile_z=-0.05, smile_w=0.07)
    return m


def build_snack_cupcake_tower():
    m = Mesh("snack_cupcake_tower")
    n = 8
    wrap = [(0.3, 0.0), (0.4, 0.35)]
    frost = [(0.42, 0.33), (0.46, 0.45), (0.36, 0.56), (0.2, 0.66), (0, 0.74)]

    def stripes(b, k):
        return "wrapper_blue" if k % 2 == 0 else "white"

    tiers = ((1.0, 0.0, "frosting_pink"), (0.78, 0.62, "frosting_white"), (0.6, 0.62 + 0.62 * 0.78, "ice_mint"))
    for s, z, fc in tiers:
        m.add(lathe(wrap, n, stripes, cap_colors=("wrapper_blue", "wrapper_blue")), loc=(0, 0, z), scale=s,
              label="wrapper")
        m.add(lathe(frost, n, fc), loc=(0, 0, z), scale=s, label="frosting")
    top_s, top_z = tiers[2][0], tiers[2][1]
    m.add(sphere(0.09, 8, 4, "cherry"), loc=(0, 0, top_z + 0.66 * top_s + 0.06), label="cherry")
    m.add(cylinder(0.015, 0.14, 4, "choc"), loc=(0.02, 0, top_z + 0.66 * top_s + 0.12), rot=(0, 15, 0),
          label="stem")
    y = front_y(wrap, n, 0.17)
    face(m, (0, y, 0.17), tilt=-16, sep=0.1, eye_r=0.04, eye_z=0.04, smile_z=-0.05, smile_w=0.06,
         cheeks=False, curve=-y)
    return m


# =============================================================== snacks: Epic (~800)

def build_snack_lollipop_giant():
    m = Mesh("snack_lollipop_giant")
    n = 16
    prof = [(0, -0.1), (0.55, -0.08), (0.62, 0.0), (0.55, 0.08), (0.42, 0.1), (0.28, 0.11), (0.14, 0.12), (0, 0.12)]
    swirl = ("swirl_pink", "white", "swirl_cyan")

    def col(b, k):
        if b <= 1:
            return "swirl_pink"
        if b == 2:
            return "white"
        return swirl[(k // _seg(2) + b) % 3]

    # local +Z (the swirl face) turns to -Y
    m.add(lathe(prof, n, col), loc=(0, 0, 1.25), rot=(90, 0, 0), label="candy")
    m.add(cylinder(0.05, 0.72, 8, "stick"), label="stick")
    m.add(cone(0.07, 0.16, 4, "sprinkle_blue"), loc=(0, -0.02, 0.6), rot=(0, 90, 0), label="bow")
    m.add(cone(0.07, 0.16, 4, "sprinkle_blue"), loc=(0, -0.02, 0.6), rot=(0, -90, 0), label="bow")
    m.add(sphere(0.05, 6, 2, "sprinkle_blue"), loc=(0, -0.02, 0.6), label="knot")
    face(m, (0, -0.12, 1.25), sep=0.14, eye_r=0.05, eye_z=0.06, smile_z=-0.08, smile_w=0.1)
    sparkle(m, (0.78, -0.02, 1.65), 0.14)
    sparkle(m, (-0.8, -0.02, 0.95), 0.12)
    return m


def build_snack_cheese_wheel():
    m = Mesh("snack_cheese_wheel")
    big_r = 0.7
    levels = [(0.0, 0.92), (0.08, 1.0), (0.5, 1.0), (0.58, 0.92)]

    def sector(a0, a1, count):
        return [(0.0, 0.0)] + [(big_r * math.cos(math.radians(a)), big_r * math.sin(math.radians(a)))
                               for a in _linspace(a0, a1, count)]

    def rind(edges):
        def col(layer, i):
            return "cheese" if i in (0, edges - 1) else "cheese_rind"   # cut faces are bright
        return col

    wheel = sector(-35, 275, _seg(22))
    m.add(prism(wheel, levels, rind(len(wheel)), cap_colors=("cheese_rind", "cheese")), label="wheel")
    wedge = sector(275, 325, _seg(4))
    gap = math.radians(-60)
    m.add(prism(wedge, levels, rind(len(wedge)), cap_colors=("cheese_rind", "cheese")),
          loc=(0.3 * math.cos(gap), 0.3 * math.sin(gap), 0), scale=(0.97, 0.97, 0.97), label="wedge")
    for x, y in ((0.2, 0.25), (-0.3, 0.1), (-0.1, -0.35), (0.35, 0.35), (-0.15, 0.45), (-0.42, -0.22)):
        m.add(disc(0.07, 0.03, 6, "cheese_rind"), loc=(x, y, 0.58), label="hole_top")
    cut = math.radians(-35)
    for d, z in ((0.3, 0.32), (0.5, 0.2)):
        m.add(disc(0.07, 0.03, 6, "cheese_rind"), loc=(d * math.cos(cut), d * math.sin(cut), z),
              rot=(90, 0, -35), label="hole_cut")
    a = math.radians(-140)
    rf = big_r * math.cos(math.radians(310.0 / 21 / 2))
    face(m, (rf * math.cos(a), rf * math.sin(a), 0.29), yaw=-50, sep=0.11, eye_r=0.045, eye_z=0.05,
         smile_z=-0.06, smile_w=0.08, curve=rf)
    sparkle(m, (0.85, 0.3, 0.75), 0.13)
    sparkle(m, (-0.8, 0.2, 0.85), 0.12)
    return m


def build_snack_sundae_triple():
    m = Mesh("snack_sundae_triple")
    n = 12
    glass = [(0.32, 0.0), (0.32, 0.06), (0.08, 0.12), (0.07, 0.32), (0.3, 0.45), (0.5, 0.72)]
    m.add(lathe(glass, n, "glass", cap_colors=("glass", "ice_vanilla")), label="glass")
    for loc, c in (((-0.2, 0.02, 0.86), "ice_vanilla"), ((0.2, 0.02, 0.86), "ice_strawberry"),
                   ((0.0, 0.0, 1.2), "ice_mint")):
        m.add(sphere(0.26, 10, 4, c), loc=loc, label="scoop")
    m.add(lathe([(0.24, 0.0), (0.2, 0.1), (0, 0.15)], 10, "choc"), loc=(0, 0, 1.32), label="sauce")
    m.add(lathe([(0.2, 0.0), (0.22, 0.06), (0.17, 0.12), (0.1, 0.17), (0, 0.21)], 8, "cream"),
          loc=(0, 0, 1.44), label="cream")
    m.add(sphere(0.08, 8, 4, "cherry"), loc=(0, 0, 1.7), label="cherry")
    m.add(cylinder(0.012, 0.12, 4, "choc"), loc=(0.02, 0, 1.76), rot=(0, 20, 0), label="stem")
    m.add(box(0.09, 0.09, 0.5, "batter"), loc=(0.32, 0.12, 1.2), rot=(0, 25, 0), label="wafer")
    sprinkles = (((-0.25, -0.18, 1.0), "sprinkle_yellow", 20), ((0.22, -0.2, 1.02), "sprinkle_blue", -30),
                 ((-0.1, -0.2, 1.35), "sprinkle_green", 60), ((0.12, -0.21, 1.3), "sprinkle_yellow", -70))
    for loc, c, ang in sprinkles:
        m.add(box(0.08, 0.025, 0.025, c), loc=loc, rot=(0, ang, 0), label="sprinkle")
    y = front_y(glass, n, 0.6)
    face(m, (0, y, 0.6), tilt=-36, sep=0.1, eye_r=0.04, eye_z=0.04, smile_z=-0.05, smile_w=0.06, curve=-y)
    return m


# =============================================================== snacks: Legendary (~1200)

def build_snack_golden_pie():
    m = Mesh("snack_golden_pie")
    n = 24
    tin = [(0.55, 0.0), (0.75, 0.26), (0.8, 0.28)]
    m.add(lathe(tin, n, "gold_dark", cap_colors=("gold_dark", "gold")), label="tin")
    big_r, r, z0 = 0.74, 0.07, 0.3
    crust = [(big_r + r * math.cos(math.radians(t)), z0 + r * math.sin(math.radians(t))) for t in (-90, 0, 90, 180)]
    m.add(lathe(crust, n, lambda b, k: "gold_light" if k % 2 == 0 else "sparkle", closed=True), label="crust")
    for c in (-0.3, 0.0, 0.3):
        length = 2.0 * math.sqrt(0.7 * 0.7 - c * c) - 0.05
        m.add(box(length, 0.12, 0.05, "gold_light"), loc=(0, c, 0.3), label="lattice")
        m.add(box(0.12, length, 0.05, "gold_light"), loc=(c, 0, 0.31), label="lattice")
    m.add(lathe([(0.2, 0.0), (0.22, 0.06), (0.17, 0.12), (0.1, 0.17), (0, 0.21)], 8, "sparkle"),
          loc=(0, 0, 0.33), label="cream")
    m.add(sphere(0.08, 8, 4, "gold_orange"), loc=(0, 0, 0.6), label="cherry")
    m.add(cylinder(0.012, 0.12, 4, "gold_dark"), loc=(0.02, 0, 0.66), rot=(0, 20, 0), label="stem")
    y = front_y(tin, n, 0.14)
    face(m, (0, y, 0.14), tilt=-35, sep=0.12, eye_r=0.04, eye_z=0.03, smile_z=-0.045, smile_w=0.06, curve=-y)
    for loc, s in (((0.95, -0.1, 0.55), 0.15), ((-0.95, -0.1, 0.5), 0.14),
                   ((0.45, -0.3, 0.9), 0.12), ((-0.5, -0.25, 0.95), 0.13)):
        sparkle(m, loc, s)
    return m


def build_snack_golden_cheese():
    m = Mesh("snack_golden_cheese")
    tip = (-0.6, 0.0)
    arc = [(-0.6 + 1.3 * math.cos(math.radians(a)), 1.3 * math.sin(math.radians(a))) for a in _linspace(-24, 24, _seg(10))]
    poly = [tip] + arc
    edges = len(poly)

    def col(layer, i):
        return "gold_dark" if 0 < i < edges - 1 else "gold"

    m.add(prism(poly, [(0.0, 0.96), (0.05, 1.0), (0.7, 1.0), (0.75, 0.96)], col,
                cap_colors=("gold_dark", "gold_light")), label="wedge")
    d = (arc[0][0] - tip[0], arc[0][1] - tip[1])        # front side: tip -> first arc point
    nx, ny = d[1], -d[0]
    yaw = math.degrees(math.atan2(ny, nx)) + 90.0

    def side(t):
        return tip[0] + t * d[0], tip[1] + t * d[1]

    for t, z in ((0.2, 0.2), (0.82, 0.55), (0.85, 0.18), (0.25, 0.58)):
        x, y = side(t)
        m.add(disc(0.08, 0.04, 8, "gold_dark"), loc=(x, y, z), rot=(90, 0, yaw), label="hole_side")
    for x, y in ((-0.2, 0.0), (0.5, -0.3), (0.55, 0.32)):
        m.add(disc(0.08, 0.04, 8, "gold_dark"), loc=(x, y, 0.75), label="hole_top")
    for a, z in ((-9.0, 0.35), (9.0, 0.5)):
        ar = math.radians(a)
        m.add(disc(0.08, 0.04, 8, "gold_dark"), loc=(-0.6 + 1.3 * math.cos(ar), 1.3 * math.sin(ar), z),
              rot=(90, 0, 90 + a), label="hole_back")
    cx, cy, cz = 0.22, 0.05, 0.74            # little crown
    m.add(cylinder(0.22, 0.14, 10, "gold_light"), loc=(cx, cy, cz), label="crown")
    gems = ("candy_red", "sprinkle_blue", "ice_mint", "candy_red", "sprinkle_blue")
    for i in range(5):
        a = math.radians(-90 + 72 * i)
        m.add(cone(0.06, 0.14, 4, "gold_light"), loc=(cx + 0.19 * math.cos(a), cy + 0.19 * math.sin(a), cz + 0.13),
              label="crown_point")
        m.add(box(0.06, 0.06, 0.06, gems[i]), loc=(cx + 0.22 * math.cos(a), cy + 0.22 * math.sin(a), cz + 0.07),
              rot=(0, 0, -90 + 72 * i), label="gem")
    fx, fy = side(0.55)
    face(m, (fx, fy, 0.4), yaw=yaw, sep=0.12, eye_r=0.05, eye_z=0.05, smile_z=-0.06, smile_w=0.08)
    for loc, s in (((0.9, -0.5, 0.6), 0.14), ((-0.85, -0.3, 0.7), 0.13),
                   ((0.6, 0.55, 1.0), 0.12), ((-0.35, 0.45, 1.05), 0.12)):
        sparkle(m, loc, s)
    return m


def build_snack_golden_burger():
    m = Mesh("snack_golden_burger")
    n = 16
    m.add(lathe([(0.58, 0.0), (0.65, 0.08), (0.62, 0.18)], n, "gold_light"), label="bun_bottom")
    m.add(lathe([(0.66, 0.0), (0.7, 0.08), (0.66, 0.16)], n, "gold_dark"), loc=(0, 0, 0.17), label="patty")
    m.add(prism([(0.85, 0), (0, 0.85), (-0.85, 0), (0, -0.85)], [(0.0, 1), (0.05, 1)], "gold"),
          loc=(0, 0, 0.33), label="cheese")
    for i in range(4):
        a = math.radians(90 * i)
        m.add(box(0.1, 0.1, 0.14, "gold"), loc=(0.78 * math.cos(a), 0.78 * math.sin(a), 0.29),
              rot=(0, 0, 90 * i), label="drip")
    big_r, r, z0 = 0.62, 0.07, 0.4
    leaf = [(big_r + r * math.cos(math.radians(t)), z0 + r * math.sin(math.radians(t))) for t in (-90, 30, 150)]
    m.add(lathe(leaf, n, "gold_lime", closed=True), label="lettuce")
    m.add(cylinder(0.22, 0.06, 10, "gold_orange"), loc=(-0.3, -0.36, 0.4), label="tomato")
    m.add(cylinder(0.22, 0.06, 10, "gold_orange"), loc=(0.32, -0.34, 0.41), label="tomato")
    top = [(0.6, 0.0), (0.66, 0.12), (0.56, 0.32), (0.33, 0.45), (0, 0.5)]
    m.add(lathe(top, n, "gold_light"), loc=(0, 0, 0.45), label="bun_top")
    seeds = [(0.4, ang, 0.86) for ang in (20, 95, 165, 235, 305)] + [(0.18, ang, 0.925) for ang in (0, 120, 240)]
    for rad, ang, z in seeds:
        a = math.radians(ang)
        m.add(sphere(0.04, 4, 2, "white"), loc=(rad * math.cos(a), rad * math.sin(a), z), rot=(0, 0, ang),
              scale=(1.6, 1, 0.6), label="seed")
    y = front_y(top, n, 0.65, loc=(0, 0, 0.45))
    face(m, (0, y, 0.65), tilt=-25, sep=0.13, eye_r=0.05, eye_z=0.04, smile_z=-0.05, smile_w=0.07, curve=-y)
    for loc, s in (((0.95, -0.1, 0.8), 0.15), ((-0.95, -0.1, 0.7), 0.14),
                   ((0.55, -0.3, 1.15), 0.12), ((-0.5, -0.25, 1.2), 0.13)):
        sparkle(m, loc, s)
    return m


# =============================================================== den props, trap

def _shelf_panel(depth_half, arc_z, thick_half):
    poly = [(-depth_half, 0.0), (depth_half, 0.0)] + [
        (depth_half * math.cos(math.radians(a)), arc_z + depth_half * math.sin(math.radians(a)))
        for a in _linspace(0, 180, _seg(7))]
    return prism(poly, [(-thick_half, 1), (thick_half, 1)], "wood")


def build_shelf():
    """Den display shelf: 4 wide, 1.4 deep, ~5.4 tall. Two display tiers with
    2.2 studs of headroom each (board tops at z 0.33 and 2.53)."""
    m = Mesh("shelf")
    panel = _shelf_panel(0.7, 4.4, 0.1)
    for s in (-1, 1):
        # local X -> world Y, local Y -> world Z, local Z -> world X
        m.add(panel, loc=(1.9 * s, 0, 0), rot=(90, 0, 90), label="panel")
    for z in (0.25, 2.45, 4.3):
        m.add(box(3.6, 1.3, 0.16, "wood"), loc=(0, 0, z), label="board")
    for z in (0.37, 2.57, 4.42):
        m.add(box(3.6, 0.08, 0.12, "wood_dark"), loc=(0, -0.66, z), label="lip")
    m.add(box(3.6, 0.08, 4.3, "wood_dark"), loc=(0, 0.66, 2.3), label="back")
    for s in (-1, 1):
        acorn_finial(m, (1.9 * s, 0, 5.25))
    paw(m, (0, 0.6, 3.5), "wood" if REALISTIC else "cheek_pink", size=1.2)
    return m


def build_safe_shelf():
    """Sturdier Safe Shelf: thick panels on steel feet, steel lips/brackets/rivets,
    arched crest with a blue shield + paw emblem. Same tier heights as `shelf` + 0.2."""
    m = Mesh("safe_shelf")
    base = 0.2
    panel = _shelf_panel(0.7, 4.4, 0.18)
    for s in (-1, 1):
        m.add(panel, loc=(1.92 * s, 0, base), rot=(90, 0, 90), label="panel")
        for z in (0.8, 1.8, 3.2, 4.0):
            m.add(cone(0.05, 0.05, 4, "steel"), loc=(1.92 * s, -0.7, base + z), rot=(90, 0, 0), label="rivet")
        acorn_finial(m, (1.92 * s, 0, base + 5.25))
        for y in (-0.55, 0.55):
            m.add(cylinder(0.16, 0.2, 8, "steel"), loc=(1.9 * s, y, 0), label="foot")
    for z in (0.3, 2.5, 4.3):
        m.add(box(3.48, 1.32, 0.24, "wood"), loc=(0, 0, base + z), label="board")
        m.add(box(3.48, 0.1, 0.14, "steel"), loc=(0, -0.68, base + z + 0.18), label="lip")
        for s in (-1, 1):
            m.add(box(0.3, 0.08, 0.3, "steel"), loc=(1.6 * s, -0.72, base + z + 0.22), label="bracket")
    m.add(box(3.48, 0.1, 4.3, "wood_dark"), loc=(0, 0.66, base + 2.3), label="back")
    crest = [(1.2 * math.cos(math.radians(a)), 0.9 * math.sin(math.radians(a))) for a in _linspace(0, 180, _seg(9))]
    m.add(prism(crest, [(-0.1, 1), (0.1, 1)], "wood"), loc=(0, -0.2, base + 4.42), rot=(90, 0, 0), label="crest")
    shield = [(-0.4, 0.45), (0.4, 0.45), (0.42, 0.1), (0.35, -0.15), (0.2, -0.35), (0, -0.48),
              (-0.2, -0.35), (-0.35, -0.15), (-0.42, 0.1)]
    m.add(prism(shield, [(-0.06, 1), (0.06, 1)], "gold"), loc=(0, -0.36, base + 4.9), rot=(90, 0, 0),
          label="shield_trim")
    m.add(prism(shield, [(-0.06, 0.78), (0.06, 0.78)], "tier_rare"), loc=(0, -0.4, base + 4.92), rot=(90, 0, 0),
          label="shield_face")
    paw(m, (0, -0.47, base + 4.9), "gold", size=0.9)
    return m


def build_crumb_jar():
    """Crumb Jar: ~2.5 wide, ~3.1 tall. Crumbs show through the lower 'glass'."""
    m = Mesh("crumb_jar")
    n = 16
    body = [(1.0, 0.0), (1.2, 0.2), (1.22, 1.3), (1.24, 2.0), (1.0, 2.3), (0.84, 2.4)]
    m.add(lathe(body, n, ["crumb", "crumb", "glass", "glass", "glass"], cap_colors=("crumb", "glass")), label="jar")
    lid = [(0.9, 2.36), (1.02, 2.4), (1.02, 2.66), (0.8, 2.76)]
    m.add(lathe(lid, n, lambda b, k: "jar_lid" if (k + b) % 2 == 0 else "white"), label="lid")
    m.add(sphere(0.22, 8, 4, "white"), loc=(0, 0, 2.9), label="knob")
    y = front_y(body, n, 1.65)
    m.add(box(0.8, 0.2, 0.75, "cream"), loc=(0, y + 0.03, 1.65), label="label")
    face(m, (0, y - 0.07, 1.65), sep=0.16, eye_r=0.06, eye_z=0.08, smile_z=-0.1, smile_w=0.1)
    for ang in (200, 235, 300, 330, 20, 160):
        a = math.radians(ang)
        m.add(sphere(0.12, 5, 2, "crumb"), loc=(1.45 * math.cos(a), 1.45 * math.sin(a), 0.06),
              scale=(1.2, 1, 0.7), label="crumb")
    for ang in (30, 150, 270):
        a = math.radians(ang)
        m.add(sphere(0.12, 5, 2, "crumb"), loc=(0.5 * math.cos(a), 0.5 * math.sin(a), 2.78),
              scale=(1.2, 1, 0.7), label="crumb")
    return m


def build_burrow_entrance():
    """Burrow doorway: ~8.8 wide, ~7.4 tall. Hole is 4 wide x 5.6 tall (fits R15).
    Decorative shell; the den door interaction is a ProximityPrompt, not walk-through."""
    m = Mesh("burrow_entrance")
    facade = [(-3.6, 0.0), (3.6, 0.0)] + [(3.6 * math.cos(math.radians(a)), 3.2 + 3.6 * math.sin(math.radians(a)))
                                          for a in _linspace(0, 180, _seg(11))]
    # local XY stands up in world XZ; local -Z..+Z maps to world +Y..-Y
    m.add(prism(facade, [(-1.5, 1), (0.7, 1)], "dirt"), rot=(90, 0, 0), label="facade")
    dome = [(1.0, 0.0), (0.924, 0.383), (0.707, 0.707), (0.383, 0.924), (0.0, 1.0)]
    m.add(lathe(dome, 16, lambda b, k: "dirt" if b <= 1 else "grass", cap_colors=("dirt", None)),
          loc=(0, 2.8, 0), scale=(4.4, 3.4, 7.4), label="mound")
    hole = [(-2.0, 0.0), (2.0, 0.0)] + [(2.0 * math.cos(math.radians(a)), 3.6 + 2.0 * math.sin(math.radians(a)))
                                        for a in _linspace(0, 180, _seg(11))]
    m.add(prism(hole, [(-0.05, 1), (0.05, 1)], "burrow_dark"), loc=(0, -0.74, 0), rot=(90, 0, 0), label="hole")
    i = 0
    for a in _linspace(0, 180, 11):
        ar = math.radians(a)
        m.add(box(0.6, 0.32, 0.5, "stone" if i % 2 == 0 else "stone_dark"),
              loc=(2.25 * math.cos(ar), -0.8, 3.6 + 2.25 * math.sin(ar)), rot=(0, -a, 0), label="stone")
        i += 1
    for s in (-1, 1):
        for z in (0.45, 1.3, 2.15, 3.0):
            m.add(box(0.6, 0.32, 0.8, "stone" if i % 2 == 0 else "stone_dark"), loc=(2.25 * s, -0.8, z),
                  label="stone")
            i += 1
    for x, y in ((-3.0, -1.0), (-3.6, -0.4), (3.0, -1.0), (3.7, -0.3), (-4.3, 1.0), (4.3, 1.2),
                 (-2.6, -1.6), (2.6, -1.7)):
        for dx, tilt in ((0.0, 0.0), (0.1, 25.0), (-0.1, -25.0)):
            m.add(cone(0.12, 0.5, 4, "grass"), loc=(x + dx, y, 0), rot=(0, tilt, 0), label="tuft")
    for (x, y), s in (((-3.3, -1.5), 1.0), ((-2.7, -2.1), 0.7)):
        mush = Mesh("mushroom")
        mush.add(cylinder(0.15, 0.5, 6, "white"))
        mush.add(lathe([(0.45, 0.0), (0.4, 0.2), (0.22, 0.35), (0, 0.4)], 8, "mushroom_red"), loc=(0, 0, 0.45))
        for ang in (270, 30, 150):
            a = math.radians(ang)
            mush.add(box(0.1, 0.1, 0.06, "white"), loc=(0.3 * math.cos(a), 0.3 * math.sin(a), 0.68),
                     rot=(0, 0, ang))
        m.add(mush, loc=(x, y, 0), scale=s, label="mushroom")
    m.add(box(0.2, 0.2, 2.2, "wood_dark"), loc=(3.6, -1.6, 1.1), label="post")
    m.add(box(1.6, 0.12, 0.7, "wood"), loc=(3.6, -1.72, 1.9), label="sign")
    paw(m, (3.6, -1.8, 1.9), "wood_dark" if REALISTIC else "cheek_pink", size=1.2)
    petal_cols = ("white", "frosting_pink", "swirl_cyan", "sprinkle_yellow")
    for fi, (x, y) in enumerate(((4.0, -0.9), (2.9, -2.3), (-4.0, -0.9), (-1.9, -2.4))):
        m.add(box(0.06, 0.06, 0.6, "grass"), loc=(x, y, 0.3), label="stem")
        m.add(sphere(0.1, 6, 2, "sprinkle_yellow" if fi != 3 else "white"), loc=(x, y, 0.65), label="flower")
        for p in range(5):
            a = math.radians(90 + 72 * p)
            m.add(sphere(0.09, 4, 2, petal_cols[fi]), loc=(x + 0.15 * math.cos(a), y + 0.02, 0.65 + 0.15 * math.sin(a)),
                  label="petal")
    m.add(cylinder(1.0, 0.04, 12, "frosting_pink"), loc=(0, -1.6, 0), scale=(1.3, 0.8, 1.0), label="mat")
    for i in range(4):
        m.add(sphere(0.3, 6, 2, "stone"), loc=(0.4 * (-1) ** i, -2.8 - 0.65 * i, 0.03),
              scale=(1.0, 0.8, 0.35), label="pebble")
    return m


def build_trap_banana_peel():
    m = Mesh("trap_banana_peel")
    dome = [(0.22, 0.0), (0.18, 0.18), (0.1, 0.3), (0, 0.34)]
    m.add(lathe(dome, 6, "banana"), label="dome")
    m.add(box(0.07, 0.07, 0.12, "banana_tip"), loc=(0, 0, 0.38), label="tip")
    path = [(0.12, 0, 0.1), (0.4, 0, 0.035), (0.7, 0, 0.04), (0.86, 0, 0.15)]
    section = [(-0.03, -0.13), (0.03, -0.13), (0.03, 0.13), (-0.03, 0.13)]

    def col(seg, side):
        if seg == 2:
            return "banana_tip"
        return {1: "banana_inner", 3: "banana"}.get(side, "banana")   # open peel: inside faces up

    flap = sweep(path, section, col, ref=(0.0, 1.0, 0.0))
    for i in range(4):
        m.add(flap, rot=(0, 0, 45 + 90 * i), label="flap")
    y = front_y(dome, 6, 0.13)
    face(m, (0, y, 0.13), tilt=-12, sep=0.06, eye_r=0.03, eye_z=0.02, smile=False, cheeks=False, curve=-y)
    return m


# =============================================================== registry

# (id, kind, tier, tri budget, builder). Snack budgets: SPEC 8.4. Den/trap budgets:
# SPEC 8.4 ranges (den pieces 300-3,000; Banana Peel 200).
ASSETS = [
    ("snack_roll", "Snack", "Common", 200, build_snack_roll),
    ("snack_donut", "Snack", "Common", 200, build_snack_donut),
    ("snack_cookie_choc", "Snack", "Common", 200, build_snack_cookie_choc),
    ("snack_pretzel", "Snack", "Common", 200, build_snack_pretzel),
    ("snack_gummy", "Snack", "Common", 200, build_snack_gummy),
    ("snack_corndog", "Snack", "Common", 200, build_snack_corndog),
    ("snack_cake_slice", "Snack", "Rare", 400, build_snack_cake_slice),
    ("snack_candy_apple", "Snack", "Rare", 400, build_snack_candy_apple),
    ("snack_taco", "Snack", "Rare", 400, build_snack_taco),
    ("snack_cupcake_tower", "Snack", "Rare", 400, build_snack_cupcake_tower),
    ("snack_lollipop_giant", "Snack", "Epic", 800, build_snack_lollipop_giant),
    ("snack_cheese_wheel", "Snack", "Epic", 800, build_snack_cheese_wheel),
    ("snack_sundae_triple", "Snack", "Epic", 800, build_snack_sundae_triple),
    ("snack_golden_pie", "Snack", "Legendary", 1200, build_snack_golden_pie),
    ("snack_golden_cheese", "Snack", "Legendary", 1200, build_snack_golden_cheese),
    ("snack_golden_burger", "Snack", "Legendary", 1200, build_snack_golden_burger),
    ("shelf", "Den", None, 600, build_shelf),
    ("safe_shelf", "Den", None, 1200, build_safe_shelf),
    ("crumb_jar", "Den", None, 800, build_crumb_jar),
    ("burrow_entrance", "Den", None, 3000, build_burrow_entrance),
    ("trap_banana_peel", "Trap", None, 200, build_trap_banana_peel),
]
ASSET_IDS = [a[0] for a in ASSETS]

# Realistic PBR budgets (role doc 2026-12-06: props 2k-5k, hero props up to ~10k).
# Assets over budget are decimated to fit; LOD1 is ~50% of LOD0.
REALISTIC_BUDGET = {"Common": 2000, "Rare": 3000, "Epic": 4000, "Legendary": 8000}
REALISTIC_PROP_BUDGET = {"shelf": 4000, "safe_shelf": 5000, "crumb_jar": 4000,
                         "burrow_entrance": 10000, "trap_banana_peel": 2000}
# Baked map size per asset (max 1024 per the role doc; 512 only for tiny Commons + the peel).
TEXTURE_SIZE = {"Common": 512, "Rare": 1024, "Epic": 1024, "Legendary": 1024}


def budget_for(asset_id, kind, tier, stylized_budget):
    if not REALISTIC:
        return stylized_budget
    if kind == "Snack":
        return REALISTIC_BUDGET[tier]
    return REALISTIC_PROP_BUDGET[asset_id]


def texture_size_for(asset_id, kind, tier):
    if kind == "Snack":
        return TEXTURE_SIZE[tier]
    return 512 if asset_id == "trap_banana_peel" else 1024
SNACK_SIZE_RANGE = (0.8, 2.4)    # studs, largest dimension (snacks stack on a critter's head)


# =============================================================== validation / report

def validate(asset_id, kind, tier, budget, tris, bb_min, bb_max, volume, flipped_parts):
    size = tuple(bb_max[i] - bb_min[i] for i in range(3))
    issues, notes = [], []
    if tris > budget:
        issues.append("over budget (%d > %d)" % (tris, budget))
    elif tris < 0.3 * budget:
        notes.append("light (%d%% of budget)" % round(100.0 * tris / budget))
    if volume <= 0:
        issues.append("negative volume: normals point inward")
    if flipped_parts:
        notes.append("source winding flipped on %s (Blender recalc fixes it)" % ", ".join(flipped_parts[:4]))
    if abs(bb_min[2]) > 0.06:
        notes.append("base not at z=0 (min z %.2f)" % bb_min[2])
    if kind == "Snack":
        biggest = max(size)
        if not SNACK_SIZE_RANGE[0] <= biggest <= SNACK_SIZE_RANGE[1]:
            issues.append("snack size %.2f studs outside %.1f-%.1f" % ((biggest,) + SNACK_SIZE_RANGE))
    return {
        "id": asset_id, "kind": kind, "tier": tier or "-", "budget": budget, "tris": tris,
        "size": [round(s, 2) for s in size], "ok": not issues, "issues": issues, "notes": notes,
    }


def print_report(rows, title):
    print("")
    print("=" * 96)
    print(title)
    print("=" * 96)
    print("%-22s %-6s %-10s %6s %6s %5s  %-18s %s" % ("asset", "kind", "tier", "tris", "budget", "use%",
                                                      "size x/y/z studs", "status"))
    print("-" * 96)
    for r in rows:
        status = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
        if r["notes"]:
            status += "  (" + "; ".join(r["notes"]) + ")"
        print("%-22s %-6s %-10s %6d %6d %4d%%  %-18s %s" % (
            r["id"], r["kind"], r["tier"], r["tris"], r["budget"], round(100.0 * r["tris"] / r["budget"]),
            "%.2f/%.2f/%.2f" % tuple(r["size"]), status))
    print("-" * 96)
    total = sum(r["tris"] for r in rows)
    failed = [r["id"] for r in rows if not r["ok"]]
    print("total tris: %d   assets: %d   failed: %d %s" % (total, len(rows), len(failed),
                                                          ("(" + ", ".join(failed) + ")") if failed else ""))
    print("=" * 96)
    return failed


# =============================================================== Blender stage

def _blender_object(mesh_data, material, collection):
    import bmesh as _bmesh
    import bpy as _bpy

    name = mesh_data.name
    old = _bpy.data.objects.get(name)
    if old is not None:
        _bpy.data.objects.remove(old, do_unlink=True)
    old_me = _bpy.data.meshes.get(name)
    if old_me is not None:
        _bpy.data.meshes.remove(old_me)

    me = _bpy.data.meshes.new(name)
    me.from_pydata(mesh_data.verts, [], mesh_data.faces)
    pal_attr = me.attributes.new("pal", "INT", "FACE")
    pal_attr.data.foreach_set("value", [palette.color_index(c) for c in mesh_data.colors])
    me.validate(clean_customdata=False)
    me.update()

    bm = _bmesh.new()
    bm.from_mesh(me)
    import pbr_bake  # noqa: F401  (orient_islands is pure bmesh)
    pbr_bake.orient_islands(bm)
    _bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()

    # flat shading (Mesh.shade_flat exists in 4.1+; older builds use the polygon flag)
    try:
        me.shade_flat()
    except AttributeError:
        me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))

    count = len(me.polygons)
    pal = [0] * count
    me.attributes["pal"].data.foreach_get("value", pal)

    # UVs -> swatch centres of the palette atlas
    uv_layer = me.uv_layers.new(name="UVMap")
    uvs = [0.0] * (len(me.loops) * 2)
    for poly in me.polygons:
        u, v = palette.swatch_uv(pal[poly.index])
        for li in poly.loop_indices:
            uvs[li * 2] = u
            uvs[li * 2 + 1] = v
    uv_layer.data.foreach_set("uv", uvs)

    # vertex colours (fallback for pipelines that ignore the texture)
    lin = [palette.linear(palette.COLORS[i][0]) for i in range(len(palette.COLORS))]
    rgba = [0.0] * (len(me.loops) * 4)
    for poly in me.polygons:
        r, g, b = lin[pal[poly.index]]
        for li in poly.loop_indices:
            rgba[li * 4:li * 4 + 4] = (r, g, b, 1.0)
    try:
        col_attr = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        col_attr.data.foreach_set("color", rgba)
        try:
            me.color_attributes.active_color = col_attr
            me.color_attributes.render_color_index = me.color_attributes.active_color_index
        except (AttributeError, TypeError):
            pass
    except AttributeError:                      # pre-3.2 API
        vc = me.vertex_colors.new(name="Col")
        vc.data.foreach_set("color", rgba)

    me.attributes.remove(me.attributes["pal"])
    me.materials.append(material)
    me.update()

    obj = _bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    return obj, pal


def _measure_blender(obj):
    me = obj.data
    co = [v.co[:] for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    non_tri = sum(1 for f in faces if len(f) != 3)
    vol = _signed_volume(co, faces)
    xs, ys, zs = zip(*co)
    rot_ok = all(abs(a) < 1e-6 for a in obj.rotation_euler)
    scale_ok = all(abs(s - 1.0) < 1e-6 for s in obj.scale)
    return len(faces), non_tri, vol, (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)), rot_ok and scale_ok


def run_blender(args):
    import bpy as _bpy

    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    # --factory-startup scene has a cube, camera and light: clear everything
    for ob in list(_bpy.data.objects):
        _bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(_bpy.data.collections):
        _bpy.data.collections.remove(coll)
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0      # 1 BU = 1 stud; FBX export applies 0.01

    image = palette.ensure_atlas_image(out)
    material = palette.ensure_material(image)

    rows = []
    selected = [a for a in ASSETS if not args.only or a[0] in args.only]
    cols = 6
    for idx, (asset_id, kind, tier, budget, builder) in enumerate(selected):
        data = builder()
        coll = _bpy.data.collections.new(asset_id)
        scene.collection.children.link(coll)
        obj, _ = _blender_object(data, material, coll)
        obj["csh_kind"] = kind
        obj["csh_tier"] = tier or ""
        obj["csh_tri_budget"] = budget
        tris, non_tri, vol, bb_min, bb_max, xform_ok = _measure_blender(obj)
        row = validate(asset_id, kind, tier, budget, tris, bb_min, bb_max, vol, [])
        if non_tri:
            row["issues"].append("%d non-triangle faces" % non_tri)
            row["ok"] = False
        if not xform_ok:
            row["issues"].append("rotation/scale not identity")
            row["ok"] = False
        rows.append(row)
        if args.layout:
            spacing = 6.0 if kind != "Den" else 10.0
            obj.location = ((idx % cols) * spacing, (idx // cols) * spacing, 0.0)

    failed = print_report(rows, "Critter Snack Heist prop kit (Blender %s)" % _bpy.app.version_string)

    report_path = os.path.join(out, "prop_kit_report.json")
    with open(report_path, "w") as fh:
        json.dump({"blender": _bpy.app.version_string, "assets": rows}, fh, indent=2)
    blend_path = os.path.join(out, "critter_snack_props.blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0     # no .blend1 backups
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path)
    print("saved: %s" % os.path.join(out, palette.ATLAS_FILENAME))
    print("saved: %s" % report_path)
    return failed


def run_blender_realistic(args):
    import time
    import bpy as _bpy
    import pbr_bake

    out = os.path.abspath(args.out)
    fbx_root = os.path.join(out, "fbx")
    os.makedirs(fbx_root, exist_ok=True)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0      # 1 BU = 1 stud; FBX export applies 0.01

    rows, lod0 = [], []
    for asset_id, kind, tier, stylized_budget, builder in ASSETS:
        if args.only and asset_id not in args.only:
            continue
        t0 = time.time()
        budget = budget_for(asset_id, kind, tier, stylized_budget)
        tex = texture_size_for(asset_id, kind, tier)
        data = builder()
        coll = _bpy.data.collections.new(asset_id)
        scene.collection.children.link(coll)
        obj = pbr_bake.make_object(data, coll)
        raw = pbr_bake.tri_count(obj)
        pbr_bake.bevel(obj, 0.012 if kind in ("Snack", "Trap") else 0.025)
        pbr_bake.triangulate(obj)
        beveled = pbr_bake.tri_count(obj)
        pbr_bake.decimate_to(obj, int(budget * 0.95))
        pbr_bake.triangulate(obj)
        pbr_bake.shade(obj)
        pbr_bake.smart_uv(obj)
        folder = os.path.join(fbx_root, asset_id)
        paths = pbr_bake.bake_maps(obj, tex, folder, samples=args.bake_samples)
        mat = pbr_bake.final_material(asset_id, paths)
        pbr_bake.use_single_material(obj, mat)
        lod = pbr_bake.make_lod(obj, 0.5)
        obj["csh_kind"] = kind
        obj["csh_tier"] = tier or ""
        obj["csh_tri_budget"] = budget
        tris, non_tri, vol, bb_min, bb_max, xform_ok = _measure_blender(obj)
        row = validate(asset_id, kind, tier, budget, tris, bb_min, bb_max, vol, [])
        row["lod1_tris"] = pbr_bake.tri_count(lod)
        row["texture"] = "%dx%d" % (tex, tex)
        row["maps"] = [os.path.relpath(p_, out) for p_ in paths.values()]
        row["notes"].append("raw %d, bevel %d, LOD1 %d, %s maps, %.0fs" % (
            raw, beveled, row["lod1_tris"], row["texture"], time.time() - t0))
        if non_tri:
            row["issues"].append("%d non-triangle faces" % non_tri)
            row["ok"] = False
        if not xform_ok:
            row["issues"].append("rotation/scale not identity")
            row["ok"] = False
        rows.append(row)
        lod0.append(obj)
        print("[prop] %s done: %d tris (LOD1 %d)" % (asset_id, tris, row["lod1_tris"]), flush=True)

    failed = print_report(rows, "Critter Snack Heist prop kit, realistic PBR (Blender %s)"
                          % _bpy.app.version_string)
    report_path = os.path.join(out, "prop_kit_report.json")
    with open(report_path, "w") as fh:
        json.dump({"blender": _bpy.app.version_string, "style": "realistic", "assets": rows}, fh, indent=2)
    blend_path = os.path.join(out, "critter_snack_props.blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0     # no .blend1 backups
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path)
    if not args.no_previews:
        prev = os.path.join(out, "previews")
        pbr_bake.render_previews(lod0, prev)
        print("saved previews: %s" % prev)
    return failed


def run_dry(args):
    rows = []
    for asset_id, kind, tier, budget, builder in ASSETS:
        if args.only and asset_id not in args.only:
            continue
        data = builder()
        bb_min, bb_max = data.bbox()
        vol = _signed_volume(data.verts, data.faces)
        flipped = [label for label, v in data.part_volumes if v < 0]
        rows.append(validate(asset_id, kind, tier, budget_for(asset_id, kind, tier, budget), data.tris,
                             bb_min, bb_max, vol, flipped))
    return print_report(rows, "Critter Snack Heist prop kit (dry run, %s, pre-bevel/decimate)"
                        % ("realistic" if REALISTIC else "stylized"))


# =============================================================== entry point

def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the Critter Snack Heist prop kit.")
    p.add_argument("--out", help="output directory")
    p.add_argument("--only", default="", help="comma-separated asset ids")
    p.add_argument("--layout", action="store_true", help="spread objects on a grid (location only)")
    p.add_argument("--no-fail", action="store_true", help="exit 0 even when checks fail")
    p.add_argument("--dry-run", action="store_true", help="pure-Python geometry check, writes nothing")
    p.add_argument("--style", choices=("realistic", "stylized"), default="realistic",
                   help="realistic PBR bake (default) or flat stylized palette atlas")
    p.add_argument("--no-previews", action="store_true", help="skip the Eevee preview renders")
    p.add_argument("--bake-samples", type=int, default=24, help="Cycles samples for Color/Roughness bakes")
    args = p.parse_args(argv)
    args.only = [s.strip() for s in args.only.split(",") if s.strip()]
    unknown = [s for s in args.only if s not in ASSET_IDS]
    if unknown:
        p.error("unknown asset id(s): %s" % ", ".join(unknown))
    return args


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else (sys.argv[1:] if not IN_BLENDER else [])
    args = _parse(argv)
    configure(args.style)
    if args.dry_run or not IN_BLENDER:
        if not args.dry_run:
            print("bpy not available: running a dry run instead.")
        failed = run_dry(args)
    else:
        if not args.out:
            print("error: --out <dir> is required (pass it after '--')")
            sys.exit(2)
        failed = run_blender_realistic(args) if REALISTIC else run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
