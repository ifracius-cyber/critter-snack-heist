"""Hollow Gate tunnel interior: a real, deep, dark tunnel behind the art-deco Hollow Gate portal (Crumbton,
Spawn Plaza, NW wooded hill) plus a desert sandstone mouth for The Hollow arrival point (shared interior mesh,
desert atlas). Owner ask 2026-12-06: "black shading inside the tunnel ... make it realistic".

    blender --background --factory-startup --python build_hollow_tunnel.py -- --out out/hollow_tunnel
    options: --no-previews  --no-fail  --no-ao (skip the Cycles AO bake)

Frame (both places): pivot = the BurrowTunnel mouth anchor (trigger centre at ground top). Blender +Y = walk-in
(Roblox LookVector), +X = right, Z up, 1 unit = 1 stud. Portal front plane y = -3 (s = 0), plaza back plane y = +3.
    Crumbton: pivot = crumbton_island_Layout tunnels[tunnel_west].mouth_cframe (136.12, 0.5, -339.31), yaw 45.
    The Hollow: no tunnel existed; the mouth sits behind TunnelArrival (48, 0): pivot (68, -0.12, 0), yaw -90
    (walk-in = east), portal front at x 65, so arrivals look like they just walked out of it.

Tunnel: 6-stud rectangular throat (lines the plaza's brick throat), stone-ring headwall at s 6, segmental-arch
bore 23.9 wide x 10.9 high, straight to s 16, then a 40 deg right bend (R 70) and a tighter 38 deg bend (R 30) that
seals the view; end cap at s ~84.8. Walkable ~85 studs. Road 18 wide with two old trolley rails, gutters with
paired drain grates, raised footways + kerbs both sides, pipes + cable trays on both walls, 4 crown lamps.

Darkness that reads as deep (no Studio lighting needed):
  * one UNIQUE atlas (512, ~5 MB for the 4 maps): u = depth (non-uniform, the lit mouth gets most texels),
    v = cross-section (mirrored halves). Albedo falls off to near-black with depth (D(s)), Cycles-baked AO,
    damp streaks, efflorescence, cracks, moss at the mouth fading in, soot at the crown, wet floor + puddles.
  * every prop maps its u to its own depth, so pipes/rails/lamps darken with the walls (no bright props in the dark).
  * 5 stacked black fog cards (one MeshPart, alpha 0.25..0.62, 64x8 texture) multiply the far bore to black,
    whatever the Studio lighting. The second bend hides the end cap from every plaza viewpoint (checked).
  * Neon lens MeshPart (4 lamp lenses) + a faint warm Neon glow card on the outer wall of the last bend.

Outputs (<out>):
    fbx/hollow_tunnel.fbx (+_LOD1)        shared interior: Shell_A, Shell_B, Props, Lamps, Foliage, Lens, Glow, Fog
    fbx/hollow_tunnel_desert_portal.fbx (+_LOD1)   Hollow-only sandstone portal + mesa cap (den textures)
    textures/tunnel_crumbton_{Color,Normal,Roughness,Metalness}.png   (512, Crumbton SurfaceAppearance)
    textures/tunnel_hollow_{Color,Normal,Roughness,Metalness}.png     (512, Hollow SurfaceAppearance)
    textures/tunnel_fog_Color.png (64x8 RGBA, AlphaMode Transparency)
    hollow_tunnel_Collision.json, hollow_tunnel_PartCentres.json, hollow_tunnel_Layout.json, hollow_tunnel_report.json
    tunnel_from_plaza.png, tunnel_inside.png, hollow_tunnel_mouth.png, hollow_tunnel.blend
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
from build_building_kit import MB  # noqa: E402

NAME = "hollow_tunnel"
REPO_OUT = os.path.join(_HERE, "out")
ISLAND_LAYOUT = os.path.join(REPO_OUT, "crumbton_island", "crumbton_island_Layout.json")
ISLAND_COLLISION = os.path.join(REPO_OUT, "crumbton_island", "crumbton_island_Collision.json")
CRUMBTON_TEX = os.path.join(REPO_OUT, "fbx", K.TEX_DIR_NAME)
DEN_TEX = os.path.join(REPO_OUT, "den", "textures")

# ------------------------------------------------------------------ section + path (studs)
F = 0.17                    # floor top (plaza paving top is 0.12; welcome runner 0.15)
KH = 0.55                   # kerb / footway height
HW = 11.97                  # bore half width (0.03 inside the plaza's brick throat at 12)
RD = 9.0                    # road half width (kerb face)
SPR = 6.0                   # arch springline
CRN = 10.9                  # arch crown (just under the throat ceiling)
CEIL_T = 10.97              # throat ceiling (plaza frieze underside is 11)
R_ARCH = (HW ** 2 + (CRN - SPR) ** 2) / (2.0 * (CRN - SPR))
ZC_ARCH = CRN - R_ARCH
TH0 = math.atan2(SPR - ZC_ARCH, HW)
Y0 = -3.0                   # s = 0: portal front plane
THROAT = 6.0                # s 0..6 rectangular throat, then the arched bore
# centreline: (length, signed radius; 0 = straight, + = right turn). A gentle right bend into the deeper hill, then a
# tighter one. A 24-wide bore can be seen round any bend under ~115 deg, so the end is sealed by darkness instead: the
# last fog card is a 0.94 black curtain 5 studs before the cap and every line of sight to the cap crosses all 5 cards.
SEGS = [(16.0, 0.0), (70.0 * math.radians(40.0), 70.0), (30.0 * math.radians(38.0), 30.0)]
END = sum(L for L, _ in SEGS)
SPLIT = 30.0                # Shell_A | Shell_B
TRIGGER = (-12.0, -3.0, 0.0, 12.0, 3.0, 10.0)      # BurrowTunnel 24 w x 10 h x 6, local box (contract)

LAMPS = [16.0, 30.0, 44.0, 58.0]
GRATES = [9.0, 23.0, 37.0, 51.0, 65.0, 79.0]
CURTAIN = 5.0               # black curtain card this far before the end cap; the walkway seal sits just in front
FOG = [(24.0, 0.25), (37.0, 0.35), (50.0, 0.45), (63.0, 0.55), (END - CURTAIN, 0.94)]
RAIL_X, RAIL_W, RAIL_H = 2.5, 0.26, 0.09
PIPES = {+1: [(2.6, 0.2), (3.25, 0.14)], -1: [(2.6, 0.2)]}       # side -> (z, r)
TRAY_Z = (5.0, 5.35)
TRAY_X = (HW - 0.95, HW - 0.05)
PIPE_S0 = 7.6

TEX = 512
SS = 2
PAD = 3.0 / TEX
BAND = 96.0 / TEX           # trim cells live in v 0..BAND, the shell above
U0, U1 = PAD, 1.0 - PAD
V0, V1 = BAND + PAD, 1.0 - PAD
CELLS = ["pipe", "galv", "cable", "iron", "lamp", "fern", "rail", "stone"]


def cell_rect(name):
    i = CELLS.index(name)
    cx, cy = i % 4, i // 4
    w, h = 0.25, BAND / 2.0
    return (cx * w + PAD, cy * h + PAD, (cx + 1) * w - PAD, (cy + 1) * h - PAD)


# ------------------------------------------------------------------ path
def path(s):
    """Centreline point (x, y) and heading a (rad, 0 = +Y, right turn positive) at depth s."""
    x, y, a = 0.0, Y0, 0.0
    if s <= 0.0:
        return 0.0, Y0 + s, 0.0
    for L, R in SEGS:
        t = min(s, L) if L > 0 else 0.0
        if R == 0.0:
            x, y = x + t * math.sin(a), y + t * math.cos(a)
        else:
            k = 1.0 / R
            x, y = x + (math.cos(a) - math.cos(a + k * t)) / k, y + (math.sin(a + k * t) - math.sin(a)) / k
            a += k * t
        s -= t
        if s <= 1e-9:
            break
    if s > 1e-9:                                     # past the end: continue straight
        x, y = x + s * math.sin(a), y + s * math.cos(a)
    return x, y, a


def seg_bounds():
    out, s0 = [], 0.0
    for L, R in SEGS:
        out.append((s0, s0 + L, R))
        s0 += L
    return out


def P(s, xo, z):
    x, y, a = path(s)
    return (x + xo * math.cos(a), y - xo * math.sin(a), z)


def frame(s):
    x, y, a = path(s)
    return (x, y), (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))


def stations(s0, s1, lod):
    out, s = [], s0
    while s < s1 - 0.05:
        out.append(s)
        step = 1.0 if s < 20 else 2.0 if s < 40 else 3.0
        s += step * (2.0 if lod else 1.0)
    out.append(s1)
    return out


# ------------------------------------------------------------------ cross-section profiles (half, x >= 0)
def profile(kind, lod=0):
    xs = [0.0, 1.2, 2.2, 2.8, 4.5, 6.5, 8.4, RD] if lod == 0 else [0.0, 2.2, 2.8, 6.0, 8.4, RD]
    pts = [(x, F) for x in xs] + [(RD, F + KH)] + ([(10.5, F + KH)] if lod == 0 else []) + [(HW, F + KH)]
    if kind == "arch":
        pts += [(HW, z) for z in ((2.0, 3.5, 5.0, SPR) if lod == 0 else (3.2, SPR))]
        n = 9 if lod == 0 else 5
        for i in range(1, n + 1):
            th = TH0 + (math.pi / 2 - TH0) * i / n
            pts.append((R_ARCH * math.cos(th) if i < n else 0.0, ZC_ARCH + R_ARCH * math.sin(th)))
    else:
        pts += [(HW, z) for z in ((2.0, 4.0, SPR, 8.5, CEIL_T) if lod == 0 else (SPR, CEIL_T))]
        pts += [(x, CEIL_T) for x in ((9.0, 6.0, 3.0, 0.0) if lod == 0 else (6.0, 0.0))]
    out, c = [], 0.0
    for i, p in enumerate(pts):
        if i:
            c += math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
        out.append((p[0], p[1], c))
    return out


C_WALK = RD + KH + (HW - RD)                       # end of the footway (c), both profiles
C_ARCH = profile("arch")[-1][2]
W_FLOOR, W_WALK, W_UP = 0.6, 0.85, 1.0
_WT = W_FLOOR * RD + W_WALK * (C_WALK - RD) + W_UP * (C_ARCH - C_WALK)


def v_of(c, total):
    """Cross-section length c -> v. Floor, kerb and footway are identical in both profiles; the wall/arch (or the
    throat's wall/ceiling) is stretched onto the same v span."""
    if c <= RD:
        t = W_FLOOR * c
    elif c <= C_WALK:
        t = W_FLOOR * RD + W_WALK * (c - RD)
    else:
        t = W_FLOOR * RD + W_WALK * (C_WALK - RD) + W_UP * (C_ARCH - C_WALK) * (c - C_WALK) / (total - C_WALK)
    return V0 + (V1 - V0) * t / _WT


def dens(s):
    if s <= 14.0:
        return 1.0
    if s <= 36.0:
        return 1.0 + (0.16 - 1.0) * (s - 14.0) / 22.0
    return 0.16 if s <= 60.0 else 0.11


_GT = None


def _gtab():
    global _GT
    if _GT is None:
        n = 4000
        ss = [-1.0 + (END + 2.0) * i / (n - 1) for i in range(n)]
        g, acc = [0.0], 0.0
        for i in range(1, n):
            acc += 0.5 * (dens(ss[i - 1]) + dens(ss[i])) * (ss[i] - ss[i - 1])
            g.append(acc)
        g0 = g[ss.index(min(ss, key=lambda v: abs(v)))]
        ge = None
        for i in range(n):
            if ss[i] >= END:
                ge = g[i]
                break
        _GT = (ss, [(v - g0) / (ge - g0) for v in g])
    return _GT


def g01(s):
    ss, gg = _gtab()
    if s <= ss[0]:
        return gg[0]
    lo, hi = 0, len(ss) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if ss[m] <= s:
            lo = m
        else:
            hi = m
    t = (s - ss[lo]) / (ss[hi] - ss[lo])
    return min(max(gg[lo] + t * (gg[hi] - gg[lo]), 0.0), 1.0)


def u_of(s):
    return U0 + (U1 - U0) * g01(s)


def cell_uv(cell, s, t):
    u0, v0, u1, v1 = cell_rect(cell)
    return (u0 + (u1 - u0) * g01(s), v0 + (v1 - v0) * min(max(t, 0.0), 1.0))


# ------------------------------------------------------------------ face soup with explicit UVs
class UB:
    def __init__(self):
        self.g = {}

    def face(self, group, pts, uvs):
        self.g.setdefault(group, []).append(([tuple(float(c) for c in p) for p in pts], [tuple(map(float, u)) for u in uvs]))

    def tris(self, group=None):
        gs = [group] if group else list(self.g)
        return sum(len(p) - 2 for g in gs for p, _ in self.g.get(g, []))

    def merge(self, other):
        for g, fs in other.g.items():
            self.g.setdefault(g, []).extend(fs)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    l = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def _add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


# ------------------------------------------------------------------ the bore (shell)
def shell_band(ub, group, kind, s_list, lod):
    prof = profile(kind, lod)
    total = prof[-1][2]
    for i in range(len(s_list) - 1):
        s0, s1 = s_list[i], s_list[i + 1]
        u0, u1 = u_of(s0), u_of(s1)
        for j in range(len(prof) - 1):
            (xa, za, ca), (xb, zb, cb) = prof[j], prof[j + 1]
            va, vb = v_of(ca, total), v_of(cb, total)
            for sd in (1, -1):
                A, B = P(s0, sd * xa, za), P(s0, sd * xb, zb)
                C, D = P(s1, sd * xb, zb), P(s1, sd * xa, za)
                if sd > 0:
                    ub.face(group, [A, B, C, D], [(u0, va), (u0, vb), (u1, vb), (u1, va)])
                else:
                    ub.face(group, [A, D, C, B], [(u0, va), (u1, va), (u1, vb), (u0, vb)])


def headwall(ub, group, lod):
    """Spandrels between the square throat and the arch at s = THROAT (face the plaza), plus a projecting
    dressed-stone ring round the arch and down the walls."""
    s = THROAT
    arch = [(x, z) for x, z, _ in profile("arch", lod) if z >= SPR - 1e-6 and x >= 0]
    for sd in (1, -1):
        corner = (sd * HW, CEIL_T)
        pts = [(sd * x, z) for x, z in arch] + [(0.0, CEIL_T)]
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
            tri = [P(s, corner[0], corner[1]), P(s, a[0], a[1]), P(s, b[0], b[1])]
            uv = [cell_uv("stone", s, (q[1] - SPR) / (CEIL_T - SPR)) for q in (corner, a, b)]
            n = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
            if n[1] > 0:                               # must face -Y (the plaza)
                tri, uv = tri[::-1], uv[::-1]
            ub.face(group, tri, uv)
    # ring: 0.9 wide band projecting 0.22 into the bore, s 6.0..6.7, follows wall + arch
    ring = [(HW, F + KH), (HW, SPR)] + arch[1:]
    t, d0, d1 = 0.22, s, s + 0.7
    for sd in (1, -1):
        for k in range(len(ring) - 1):
            (xa, za), (xb, zb) = ring[k], ring[k + 1]
            na = _ring_in(xa, za)
            nb = _ring_in(xb, zb)
            ia, ib = (xa - na[0] * t, za - na[1] * t), (xb - nb[0] * t, zb - nb[1] * t)
            ta, tb = (za - F) / (CRN - F), (zb - F) / (CRN - F)
            # front face at d0 (toward -Y)
            f = [P(d0, sd * xa, za), P(d0, sd * xb, zb), P(d0, sd * ib[0], ib[1]), P(d0, sd * ia[0], ia[1])]
            uv = [cell_uv("stone", d0, ta), cell_uv("stone", d0, tb), cell_uv("stone", d0 + 0.3, tb), cell_uv("stone", d0 + 0.3, ta)]
            n = _cross(_sub(f[1], f[0]), _sub(f[2], f[0]))
            if _dotv(n, frame(d0)[1]) > 0:
                f, uv = f[::-1], uv[::-1]
            ub.face(group, f, uv)
            # soffit (faces the bore centre)
            f = [P(d0, sd * ia[0], ia[1]), P(d0, sd * ib[0], ib[1]), P(d1, sd * ib[0], ib[1]), P(d1, sd * ia[0], ia[1])]
            uv = [cell_uv("stone", d0, ta), cell_uv("stone", d0, tb), cell_uv("stone", d1, tb), cell_uv("stone", d1, ta)]
            mid = ((ia[0] + ib[0]) / 2, (ia[1] + ib[1]) / 2)
            want = (-sd * _ring_in(*mid)[0], 0.0, -_ring_in(*mid)[1])
            n = _cross(_sub(f[1], f[0]), _sub(f[2], f[0]))
            if n[0] * want[0] + n[2] * want[2] < 0:
                f, uv = f[::-1], uv[::-1]
            ub.face(group, f, uv)
            # back face at d1 (faces deeper)
            f = [P(d1, sd * xa, za), P(d1, sd * xb, zb), P(d1, sd * ib[0], ib[1]), P(d1, sd * ia[0], ia[1])]
            uv = [cell_uv("stone", d1, ta), cell_uv("stone", d1, tb), cell_uv("stone", d1, tb), cell_uv("stone", d1, ta)]
            n = _cross(_sub(f[1], f[0]), _sub(f[2], f[0]))
            if _dotv(n, frame(d1)[1]) < 0:
                f, uv = f[::-1], uv[::-1]
            ub.face(group, f, uv)


def _dotv(n, t2):
    return n[0] * t2[0] + n[1] * t2[1]


def _ring_in(x, z):
    """Outward normal (x, z) of the bore surface at a wall/arch point (pointing into the rock)."""
    if z <= SPR + 1e-6:
        return (1.0, 0.0)
    return _norm2((x, z - ZC_ARCH))


def _norm2(v):
    l = math.hypot(v[0], v[1]) or 1.0
    return (v[0] / l, v[1] / l)


def end_cap(ub, group, lod):
    prof = [(x, z) for x, z, _ in profile("arch", lod)]
    loop = [(-x, z) for x, z in prof[::-1]][:-1] + prof
    loop = [p for i, p in enumerate(loop) if i == 0 or abs(p[0] - loop[i - 1][0]) + abs(p[1] - loop[i - 1][1]) > 1e-6]
    c = (0.0, 5.0)
    uv = (U1 - PAD, V0 + 0.5 * (V1 - V0))
    for k in range(len(loop)):
        a, b = loop[k], loop[(k + 1) % len(loop)]
        if a[1] <= F + 1e-6 and b[1] <= F + 1e-6 and abs(a[0]) < 1e-6 and abs(b[0]) < 1e-6:
            continue
        tri = [P(END, c[0], c[1]), P(END, a[0], a[1]), P(END, b[0], b[1])]
        n = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
        if math.sqrt(sum(v * v for v in n)) < 1e-9:
            continue
        if _dotv(n, frame(END)[1]) > 0:
            tri = tri[::-1]
        ub.face(group, tri, [uv, uv, uv])


def build_shell(lod):
    ub = UB()
    shell_band(ub, "Shell_A", "rect", stations(0.0, THROAT, lod), lod)
    shell_band(ub, "Shell_A", "arch", stations(THROAT, SPLIT, lod), lod)
    headwall(ub, "Shell_A", lod)
    shell_band(ub, "Shell_B", "arch", [SPLIT] + [s for s in stations(THROAT, END, lod) if s > SPLIT + 0.05], lod)
    end_cap(ub, "Shell_B", lod)
    return ub


# ------------------------------------------------------------------ props
def tube(ub, group, pts, r, sides, cell, cap0=False, cap1=False):
    """pts = [(point xyz, s)], ring frames from the path tangent; v around (0..1), u from s."""
    n = len(pts)
    rings = []
    for i in range(n):
        p, s = pts[i]
        q0 = pts[max(i - 1, 0)][0]
        q1 = pts[min(i + 1, n - 1)][0]
        t = _norm(_sub(q1, q0))
        up = (0.0, 0.0, 1.0) if abs(t[2]) < 0.95 else (1.0, 0.0, 0.0)
        side = _norm(_cross(t, up))
        up2 = _cross(side, t)
        ring = []
        for k in range(sides + 1):
            a = 2 * math.pi * k / sides
            ring.append(_add(_add(p, side, r * math.cos(a)), up2, r * math.sin(a)))
        rings.append((ring, s))
    for i in range(n - 1):
        (ra, sa), (rb, sb) = rings[i], rings[i + 1]
        for k in range(sides):
            ub.face(group, [ra[k], rb[k], rb[k + 1], ra[k + 1]],
                    [cell_uv(cell, sa, k / sides), cell_uv(cell, sb, k / sides), cell_uv(cell, sb, (k + 1) / sides),
                     cell_uv(cell, sa, (k + 1) / sides)])
    for flag, (ring, s), rev in ((cap0, rings[0], False), (cap1, rings[-1], True)):
        if flag:
            pts_ = ring[:-1]
            ub.face(group, pts_[::-1] if rev else pts_, [cell_uv(cell, s, 0.5)] * len(pts_))


def pbox(ub, group, s, x0, x1, z0, z1, d0, d1, cell, faces="-x+x-y+y-z+z", tv=(0.0, 1.0)):
    """Box in the path frame at depth s: x across (right +), d along the bore (relative), z up."""
    (cx, cy), T, R = frame(s)

    def W(x, d, z):
        return (cx + R[0] * x + T[0] * d, cy + R[1] * x + T[1] * d, z)
    c = {}
    for xi, x in enumerate((x0, x1)):
        for di, d in enumerate((d0, d1)):
            for zi, z in enumerate((z0, z1)):
                c[(xi, di, zi)] = W(x, d, z)
    quads = {"-x": [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], "+x": [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
             "-y": [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], "+y": [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)],
             "-z": [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], "+z": [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]}
    for i in range(0, len(faces), 2):
        f = faces[i:i + 2]
        q = [c[k] for k in quads[f]]
        uv = [cell_uv(cell, s + (d0 if k[1] == 0 else d1), tv[0] + (tv[1] - tv[0]) * (k[2] if f[1] in "xy" else k[0]))
              for k in quads[f]]
        ub.face(group, q, uv)


def rails(ub, lod):
    ss = [s for s in stations(0.3, END - 0.3, lod)]
    for sx in (-1, 1):
        x0, x1 = sx * RAIL_X - RAIL_W / 2, sx * RAIL_X + RAIL_W / 2
        zt, zb = F + RAIL_H, F - 0.02
        for i in range(len(ss) - 1):
            a, b = ss[i], ss[i + 1]
            ub.face("Props_Floor", [P(a, x0, zt), P(a, x1, zt), P(b, x1, zt), P(b, x0, zt)],
                    [cell_uv("rail", a, 0.0), cell_uv("rail", a, 0.3), cell_uv("rail", b, 0.3), cell_uv("rail", b, 0.0)])
            for x, sg in ((x0, -1), (x1, 1)):
                q = [P(a, x, zb), P(b, x, zb), P(b, x, zt), P(a, x, zt)]
                uv = [cell_uv("rail", a, 1.0), cell_uv("rail", b, 1.0), cell_uv("rail", b, 0.35), cell_uv("rail", a, 0.35)]
                if sg > 0:
                    q, uv = q[::-1], uv[::-1]
                ub.face("Props_Floor", q, uv)
        a = ss[0]
        ub.face("Props_Floor", [P(a, x0, zb), P(a, x1, zb), P(a, x1, zt), P(a, x0, zt)],
                [cell_uv("rail", a, 1.0), cell_uv("rail", a, 0.9), cell_uv("rail", a, 0.3), cell_uv("rail", a, 0.35)])


def grates(ub, lod):
    for s in GRATES:
        for sx in (-1, 1):
            xa, xb = sx * 8.45, sx * 8.95
            x0, x1 = min(xa, xb), max(xa, xb)
            z0, z1 = F - 0.01, F + 0.035
            pbox(ub, "Props_Floor", s, x0, x1, z0, z1, -0.75, -0.68, "iron", "+z-y+y")
            pbox(ub, "Props_Floor", s, x0, x1, z0, z1, 0.68, 0.75, "iron", "+z-y+y")
            pbox(ub, "Props_Floor", s, x0, x0 + 0.06, z0, z1, -0.75, 0.75, "iron", "+z+x-x")
            pbox(ub, "Props_Floor", s, x1 - 0.06, x1, z0, z1, -0.75, 0.75, "iron", "+z+x-x")
            nb = 6 if lod == 0 else 3
            for k in range(nb):
                d = -0.62 + 1.24 * (k + 0.5) / nb
                pbox(ub, "Props_Floor", s, x0 + 0.06, x1 - 0.06, z0, z1 - 0.005, d - 0.035, d + 0.035, "iron", "+z" if lod else "+z-y+y")


def service_stations(lod):
    out, s = [], PIPE_S0
    while s < END - 0.3:
        out.append(s)
        s += (2.0 if s < 20 else 3.0 if s < 44 else 4.0) * (2.0 if lod else 1.0)
    return out + [END - 0.05]


def wall_services(ub, lod):
    s_list = service_stations(lod)
    sides = 6 if lod == 0 else 4
    for sd, plist in PIPES.items():
        for z, r in plist:
            xo = sd * (HW - 0.18 - r)
            pts = [(P(PIPE_S0 - 0.45, sd * (HW + 0.2), z), PIPE_S0 - 0.45), (P(PIPE_S0 - 0.45, xo, z), PIPE_S0 - 0.4)]
            pts += [(P(s, xo, z), s) for s in s_list]
            tube(ub, "Props_Wall", pts[1:], r, sides, "pipe", cap0=True)
            tube(ub, "Props_Wall", pts[:2], r * 0.98, sides, "pipe")            # stub into the wall
            if lod == 0:                                                     # flange + clamps
                tube(ub, "Props_Wall", [(P(PIPE_S0 - 0.38, xo, z), PIPE_S0 - 0.38), (P(PIPE_S0 - 0.26, xo, z), PIPE_S0 - 0.26)],
                     r + 0.07, sides, "galv", cap0=True, cap1=True)
                s = PIPE_S0 + 2.0
                while s < END - 2.0:
                    tube(ub, "Props_Wall", [(P(s - 0.07, xo, z), s - 0.07), (P(s + 0.07, xo, z), s + 0.07)], r + 0.045, sides, "galv")
                    pbox(ub, "Props_Wall", s, min(xo, sd * HW), max(xo, sd * HW), z - 0.03, z + 0.03, -0.05, 0.05, "galv",
                         "+z-z-y+y")
                    s += 4.0
        # cable tray: U-channel, both walls
        xa, xb = sd * TRAY_X[0], sd * TRAY_X[1]
        z0, z1 = TRAY_Z
        for i in range(len(s_list) - 1):
            a, b = s_list[i], s_list[i + 1]
            for (p0, p1, t0, t1, want) in (
                    ((xa, z0), (xb, z0), 0.0, 0.35, (0, 0, -1)),             # underside
                    ((xb, z0 + 0.04), (xa, z0 + 0.04), 0.35, 0.6, (0, 0, 1)),  # tray floor
                    ((xa, z0), (xa, z1), 0.6, 0.85, (-sd, 0, 0)),             # front lip (faces the bore)
                    ((xa + sd * 0.04, z1), (xa + sd * 0.04, z0 + 0.04), 0.85, 1.0, (sd, 0, 0)),  # lip inside
                    ((xa, z1), (xa + sd * 0.04, z1), 0.85, 0.9, (0, 0, 1))):
                q = [P(a, p0[0], p0[1]), P(a, p1[0], p1[1]), P(b, p1[0], p1[1]), P(b, p0[0], p0[1])]
                uv = [cell_uv("galv", a, t0), cell_uv("galv", a, t1), cell_uv("galv", b, t1), cell_uv("galv", b, t0)]
                n = _cross(_sub(q[1], q[0]), _sub(q[2], q[0]))
                (_, _), T, R = frame((a + b) / 2)
                wv = (R[0] * want[0], R[1] * want[0], want[2])
                if n[0] * wv[0] + n[1] * wv[1] + n[2] * wv[2] < 0:
                    q, uv = q[::-1], uv[::-1]
                ub.face("Props_Wall", q, uv)
        if lod == 0:
            s = PIPE_S0 + 0.5
            while s < END - 1.0:                                              # brackets
                pbox(ub, "Props_Wall", s, min(xa, xb), max(xa, xb), z0 - 0.16, z0, -0.06, 0.06, "galv", "-z-y+y" + ("-x" if sd > 0 else "+x"))
                pbox(ub, "Props_Wall", s, min(sd * (HW - 0.12), sd * HW), max(sd * (HW - 0.12), sd * HW), z0 - 0.7, z0, -0.06, 0.06,
                     "galv", "-z-y+y" + ("-x" if sd > 0 else "+x"))
                s += 3.0
        # cables (left) / conduit (right)
        cab = [(TRAY_X[0] + 0.25, 0.09), (TRAY_X[0] + 0.5, 0.08)] if sd < 0 else [(TRAY_X[0] + 0.35, 0.12)]
        for xc, r in cab:
            pts = [(P(s, sd * xc, z0 + 0.04 + r), s) for s in s_list]
            tube(ub, "Props_Wall", pts, r, 4 if lod == 0 else 3, "cable" if sd < 0 else "galv", cap0=True)


def lamps(ub, lod):
    seg = 8 if lod == 0 else 6
    for s in LAMPS:
        zc = CRN
        pbox(ub, "Lamps", s, -0.45, 0.45, zc - 0.12, zc + 0.05, -0.6, 0.6, "lamp", "-z-x+x-y+y")       # crown plate
        pbox(ub, "Lamps", s, -0.07, 0.07, zc - 0.6, zc - 0.12, -0.07, 0.07, "iron", "-x+x-y+y")       # stem
        (cx, cy), T, R = frame(s)
        pts = [((cx, cy, zc - 0.6), s), ((cx, cy, zc - 1.15), s)]
        tube(ub, "Lamps", [(pts[0][0], s - 0.01), (pts[1][0], s + 0.01)], 0.55, seg, "lamp", cap0=True, cap1=True)
        z_l = zc - 1.15
        for k in range(4 if lod == 0 else 0):                                   # wire cage
            a = math.pi / 4 + k * math.pi / 2
            ox, od = 0.42 * math.cos(a), 0.42 * math.sin(a)
            pbox(ub, "Lamps", s, ox - 0.03, ox + 0.03, z_l - 0.55, z_l, od - 0.03, od + 0.03, "iron", "-x+x-y+y")
        if lod == 0:
            pbox(ub, "Lamps", s, -0.45, 0.45, z_l - 0.58, z_l - 0.52, -0.03, 0.03, "iron", "-z+z-y+y")
            pbox(ub, "Lamps", s, -0.03, 0.03, z_l - 0.58, z_l - 0.52, -0.45, 0.45, "iron", "-z+z-x+x")
        # lens: low dome under the housing (Neon)
        rings, rr = (3, [0.46, 0.4, 0.25, 0.0]) if lod == 0 else (2, [0.46, 0.3, 0.0])
        zz = [z_l - 0.01, z_l - 0.2, z_l - 0.36, z_l - 0.42] if lod == 0 else [z_l - 0.01, z_l - 0.3, z_l - 0.42]
        for i in range(rings):
            for k in range(seg):
                a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
                q = [(cx + rr[i] * math.cos(a0), cy + rr[i] * math.sin(a0), zz[i]),
                     (cx + rr[i] * math.cos(a1), cy + rr[i] * math.sin(a1), zz[i]),
                     (cx + rr[i + 1] * math.cos(a1), cy + rr[i + 1] * math.sin(a1), zz[i + 1]),
                     (cx + rr[i + 1] * math.cos(a0), cy + rr[i + 1] * math.sin(a0), zz[i + 1])]
                if rr[i + 1] == 0.0:
                    q = q[:3]
                n = _cross(_sub(q[1], q[0]), _sub(q[2], q[0]))
                if n[2] > 0:
                    q = q[::-1]
                ub.face("Lens", q, [(0.5, 0.5)] * len(q))


def _rng(seed):
    import random
    return random.Random(seed)


def frond(ub, base, d, length, width, droop, s_uv, segs, rnd):
    """Pinnate fern frond: zig-zag leaflets either side of a drooping spine. DoubleSided in Studio."""
    d = _norm(d)
    side = _norm(_cross(d, (0.0, 0.0, 1.0))) if abs(d[2]) < 0.97 else (1.0, 0.0, 0.0)
    tw = rnd.uniform(-0.25, 0.25)
    side = _norm(_add(side, (0, 0, tw)))
    spine = []
    for k in range(segs + 1):
        t = k / segs
        p = _add(base, d, length * t)
        p = (p[0], p[1], p[2] - droop * length * t * t)
        spine.append(p)
    for k in range(segs):
        t0, t1 = k / segs, (k + 1) / segs
        w0 = width * math.sin(math.pi * min(t0 * 1.1, 1.0)) ** 0.7 * (1.0 if k % 2 == 0 else 0.45)
        w1 = width * math.sin(math.pi * min(t1 * 1.1, 1.0)) ** 0.7 * (0.45 if k % 2 == 0 else 1.0)
        a, b = spine[k], spine[k + 1]
        for sg, v_edge in ((1, 1.0), (-1, 0.0)):
            ea = _add(a, side, sg * w0)
            eb = _add(b, side, sg * w1)
            ea = (ea[0], ea[1], ea[2] - 0.12 * w0)
            eb = (eb[0], eb[1], eb[2] - 0.12 * w1)
            q = [a, b, eb, ea]
            uv = [cell_uv("fern", s_uv, 0.5), cell_uv("fern", s_uv, 0.5), cell_uv("fern", s_uv, v_edge),
                  cell_uv("fern", s_uv, v_edge)]
            if (w0 + w1) < 1e-4:
                continue
            ub.face("Foliage", q, uv)


def mound(ub, s, xo, z, rx, rz, seg, rnd):
    c = P(s, xo, z)
    rings = 3
    prev = None
    for i in range(rings + 1):
        th = (math.pi / 2) * i / rings
        r, h = rx * math.cos(th), rz * math.sin(th)
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            j = 1.0 + 0.18 * math.sin(3 * a + s * 2.1) if i < rings else 1.0
            ring.append((c[0] + r * j * math.cos(a), c[1] + r * j * math.sin(a) * 0.8, c[2] + h))
        if prev is not None:
            for k in range(seg):
                k2 = (k + 1) % seg
                q = [prev[k], prev[k2], ring[k2], ring[k]] if i < rings else [prev[k], prev[k2], ring[0]]
                ub.face("Foliage", q, [cell_uv("fern", s, 0.08)] * len(q))
        prev = ring


def foliage(ub, lod):
    rnd = _rng(77)
    nf, segs = (7, 8) if lod == 0 else (4, 4)
    clusters = [(0.7, 1, "floor"), (2.9, 1, "floor"), (5.3, 1, "floor"), (1.6, -1, "floor"), (4.1, -1, "floor"),
                (6.9, -1, "floor"), (1.2, 1, "ceil"), (3.6, -1, "ceil"), (0.4, -1, "ceil"), (2.2, 1, "gutter"),
                (3.4, -1, "gutter")]
    for s, sd, kind in clusters:
        if kind == "floor":
            base = P(s, sd * (HW - 0.45), F + KH)
            ups, L, W, dr = 0.55, rnd.uniform(1.6, 2.2), 0.42, 0.42
        elif kind == "ceil":
            base = P(s, sd * (HW - 0.4), CEIL_T - 0.02)
            ups, L, W, dr = -0.6, rnd.uniform(1.3, 1.8), 0.36, 0.15
        else:
            base = P(s, sd * 8.75, F)
            ups, L, W, dr = 0.7, rnd.uniform(0.8, 1.1), 0.22, 0.3
        (_, _), T, R = frame(s)
        for k in range(nf):
            a = 2 * math.pi * (k + rnd.uniform(-0.2, 0.2)) / nf
            hx, hy = math.cos(a), math.sin(a)
            inward = -sd                                       # bias fronds away from the wall
            dx = (R[0] * (hx * 0.8 + 0.5 * inward) + T[0] * hy)
            dy = (R[1] * (hx * 0.8 + 0.5 * inward) + T[1] * hy)
            d = (dx, dy, ups + rnd.uniform(-0.15, 0.15))
            frond(ub, base, d, L * rnd.uniform(0.8, 1.15), W, dr if ups > 0 else -0.05, s, segs, rnd)
    if lod == 0:
        for i in range(12):
            sd = 1 if i % 2 else -1
            s = 0.3 + 8.5 * i / 11.0 + rnd.uniform(-0.3, 0.3)
            mound(ub, s, sd * (HW - 0.35), F + KH - 0.05, rnd.uniform(0.5, 0.9), rnd.uniform(0.12, 0.25), 7, rnd)
        for i in range(5):
            sd = 1 if i % 2 else -1
            s = 0.6 + 1.7 * i
            mound(ub, s, sd * (RD + 0.25), F + KH - 0.04, rnd.uniform(0.3, 0.5), 0.1, 6, rnd)


def section_loop(s, inset=0.05):
    """Convex cross-section outline at s (kerb ignored), for the fog / glow cards."""
    pts = [(-(HW - inset), F + 0.01), ((HW - inset), F + 0.01), ((HW - inset), SPR)]
    n = 9
    for i in range(1, n):
        th = TH0 + (math.pi / 2 - TH0) * i / n
        pts.append(((R_ARCH - inset) * math.cos(th), ZC_ARCH + (R_ARCH - inset) * math.sin(th)))
    pts.append((0.0, CRN - inset))
    for i in range(n - 1, 0, -1):
        th = TH0 + (math.pi / 2 - TH0) * i / n
        pts.append((-(R_ARCH - inset) * math.cos(th), ZC_ARCH + (R_ARCH - inset) * math.sin(th)))
    pts.append((-(HW - inset), SPR))
    return pts


def fog_cards(ub):
    for i, (s, _) in enumerate(FOG):
        uv = ((i + 0.5) / 8.0, 0.5)
        loop = [P(s, x, z) for x, z in section_loop(s)]
        if _dotv(_cross(_sub(loop[1], loop[0]), _sub(loop[2], loop[0])), frame(s)[1]) > 0:
            loop = loop[::-1]
        ub.face("Fog", loop, [uv] * len(loop))


def glow_card(ub):
    """Faint warm Neon wash on the outer wall of the last bend: light from the way to The Hollow."""
    sd = 1 if SEGS[-1][1] < 0 else -1
    s_list = [END - 14.0 + k * 2.0 for k in range(7)]
    for i in range(len(s_list) - 1):
        a, b = s_list[i], s_list[i + 1]
        xw = sd * (HW - 0.12)
        q = [P(a, xw, F + KH + 0.2), P(b, xw, F + KH + 0.2), P(b, xw, SPR - 0.4), P(a, xw, SPR - 0.4)]
        n = _cross(_sub(q[1], q[0]), _sub(q[2], q[0]))
        R = frame((a + b) / 2)[2]
        if -sd * (n[0] * R[0] + n[1] * R[1]) < 0:
            q = q[::-1]
        ub.face("Glow", q, [(0.5, 0.5)] * 4)
    q = [P(END - 0.08, -6.0, F + 0.2), P(END - 0.08, 6.0, F + 0.2), P(END - 0.08, 6.0, 7.5), P(END - 0.08, -6.0, 7.5)]
    if _dotv(_cross(_sub(q[1], q[0]), _sub(q[2], q[0])), frame(END)[1]) > 0:
        q = q[::-1]
    ub.face("Glow", q, [(0.5, 0.5)] * 4)


def build_tunnel(lod):
    ub = build_shell(lod)
    p = UB()
    rails(p, lod)
    grates(p, lod)
    wall_services(p, lod)
    lamps(p, lod)
    foliage(p, lod)
    fog_cards(p)
    glow_card(p)
    ub.merge(p)
    return ub


# ------------------------------------------------------------------ Hollow sandstone portal + mesa cap (den textures)
def desert_portal(lod):
    import build_den_settlement as S
    stone, adobe = S.STONE, S.ADOBE
    carved, wood = S.CARVED, S.WOOD_G
    b = MB()
    yf, yb = Y0 - 0.6, Y0 + 6.0
    for sd in (1, -1):
        x0, x1 = sorted((sd * 12.0, sd * 18.0))
        b.box(x0, yf, 0.0, x1, yb, 15.0, stone, "-y-z" + ("+x" if sd > 0 else "-x") + ("-x" if sd > 0 else "+x"))
        b.box(x0 - 0.4, yf - 0.4, 0.0, x1 + 0.4, yb, 1.4, stone, "-y+z" + ("+x" if sd > 0 else "-x"))
        steps = ((0.4, 15.0, 16.2), (1.0, 16.2, 17.2), (1.8, 17.2, 18.0))
        for ins, za, zb in steps:
            b.box(x0 + ins, yf + ins, za, x1 - ins, yb - 0.5, zb, stone, "-x+x-y+z")
        cx = (x0 + x1) / 2
        b.rect_y(yf - 0.02, cx - 2.2, cx + 2.2, 3.0, 12.5, -1, carved, "fit")
        if lod == 0:
            for zz in (2.2, 13.2):
                b.box(x0 - 0.15, yf - 0.15, zz, x1 + 0.15, yb, zz + 0.35, stone, "-y+z-z" + ("+x" if sd > 0 else "-x"))
    b.box(-12.0, yf, 11.0, 12.0, yb - 2.0, 14.6, stone, "-y-z+z")
    b.rect_y(yf - 0.02, -10.0, 10.0, 11.5, 14.1, -1, carved, "fit")
    b.box(-12.4, yf - 0.3, 14.6, 12.4, yb - 2.0, 15.6, stone, "-y+z-x+x")
    b.box(-4.0, yf - 0.1, 15.6, 4.0, yb - 2.5, 17.2, stone, "-y+z-x+x")
    nv, seg = (7, 8) if lod == 0 else (4, 5)
    for k in range(nv):
        x = -9.0 + 18.0 * k / (nv - 1)
        H.tube(b, [(x, yf - 1.2, 15.15), (x, yf + 0.5, 15.15)], 0.32, seg, wood, closed=False)
        b.face([(x + 0.32 * math.cos(2 * math.pi * i / seg), yf - 1.2, 15.15 + 0.32 * math.sin(2 * math.pi * i / seg))
                for i in range(seg)], wood, None, (0, -1, 0))
    # mesa cap: the bore runs inside it; front face at the portal, stepped strata sides, flat top
    rnd = _rng(5)
    s_list = [0.0] + [s for s in stations(2.0, END + 5.0, 1)]
    half, top = [], []
    for s in s_list:
        w = 8.0 + 3.0 * math.sin(s * 0.11 + 1.3) + 1.5 * math.sin(s * 0.37)
        half.append((13.0 + w, 13.0 + w - 1.8, 13.0 + w - 3.0))
        top.append(19.5 + 2.0 * math.sin(s * 0.07) + rnd.uniform(-0.6, 0.6))
    zl = (8.5, 14.5)
    for i in range(len(s_list) - 1):
        a, c = s_list[i], s_list[i + 1]
        for sd in (1, -1):
            for (wa, wc, za, zc) in ((half[i][0], half[i + 1][0], 0.0, zl[0]), (half[i][1], half[i + 1][1], zl[0], zl[1]),
                                     (half[i][2], half[i + 1][2], zl[1], None)):
                ztop_a = top[i] if zc is None else zc
                ztop_c = top[i + 1] if zc is None else zc
                q = [P(a, sd * wa, za), P(c, sd * wc, za), P(c, sd * wc, ztop_c), P(a, sd * wa, ztop_a)]
                b.face(q, stone, None, _outward(a, c, sd))
            for (wa, wc, wa2, wc2, z) in ((half[i][0], half[i + 1][0], half[i][1], half[i + 1][1], zl[0]),
                                          (half[i][1], half[i + 1][1], half[i][2], half[i + 1][2], zl[1])):
                b.face([P(a, sd * wa, z), P(c, sd * wc, z), P(c, sd * wc2, z), P(a, sd * wa2, z)], stone, None, (0, 0, 1))
        b.face([P(a, -half[i][2], top[i]), P(c, -half[i + 1][2], top[i + 1]), P(c, half[i + 1][2], top[i + 1]),
                P(a, half[i][2], top[i])], stone, None, (0, 0, 1))
    # front face around the portal (y = Y0 plane)
    w0 = half[0]
    for sd in (1, -1):
        for (wa, za, zb) in ((w0[0], 0.0, zl[0]), (w0[1], zl[0], zl[1]), (w0[2], zl[1], top[0])):
            x0, x1 = sorted((sd * 18.0, sd * wa))
            b.rect_y(Y0, x0, x1, za, zb, -1, stone)
    b.rect_y(Y0, -18.0, 18.0, 14.6, top[0], -1, stone)
    # back face
    e = len(s_list) - 1
    se = s_list[e]
    for (wa, za, zb) in ((half[e][0], 0.0, zl[0]), (half[e][1], zl[0], zl[1]), (half[e][2], zl[1], top[e])):
        q = [P(se, -wa, za), P(se, wa, za), P(se, wa, zb), P(se, -wa, zb)]
        b.face(q, stone, None, (frame(se)[1][0], frame(se)[1][1], 0.0))
    return b, s_list, half, top, zl


def _outward(a, c, sd):
    R = frame((a + c) / 2)[2]
    return (R[0] * sd, R[1] * sd, 0.0)


# ------------------------------------------------------------------ collision (local Blender frame)
def chunks():
    """Collision chunks: one per straight, arcs split so each box chord turns <= ~10 deg and is <= 13 long."""
    out = []
    for s0, s1, R in seg_bounds():
        n = 1 if R == 0 else max(int(math.ceil(math.degrees((s1 - s0) / abs(R)) / 10.0)), int(math.ceil((s1 - s0) / 13.0)))
        for k in range(n):
            out.append((s0 + (s1 - s0) * k / n, s0 + (s1 - s0) * (k + 1) / n))
    return out


def tunnel_boxes():
    """(name, centre xyz, size (across x, along y, up z), heading deg) oriented boxes, Blender local."""
    out = []
    for i, (s0, s1) in enumerate(chunks()):
        sm = (s0 + s1) / 2
        (cx, cy), T, R = frame(sm)
        a = math.degrees(path(sm)[2])
        L = (s1 - s0) + 1.0

        def add(nm, x0, x1, z0, z1, extra=0.0):
            xm = (x0 + x1) / 2
            out.append(("%s_%d" % (nm, i + 1), (cx + R[0] * xm, cy + R[1] * xm, (z0 + z1) / 2),
                        (x1 - x0, L + extra, z1 - z0), a))
        add("Floor", -HW - 0.6, HW + 0.6, F - 1.0, F)
        for sd, tag in ((1, "R"), (-1, "L")):
            x0, x1 = sorted((sd * RD, sd * (HW + 0.03)))
            add("Footway" + tag, x0, x1, F, F + KH)
            x0, x1 = sorted((sd * HW, sd * (HW + 1.5)))
            add("Wall" + tag, x0, x1, F - 1.0, 12.6)
            x0, x1 = sorted((sd * 7.0, sd * HW))
            add("Haunch" + tag, x0, x1, 8.1, 12.6)
        add("Crown", -7.0, 7.0, 9.6, 12.6)
    (cx, cy), T, R = frame(END - CURTAIN - 0.6)
    a = math.degrees(path(END - CURTAIN - 0.6)[2])
    T = (0.0, 0.0)
    out.append(("EndSeal", (cx - T[0] * (CURTAIN + 0.6), cy - T[1] * (CURTAIN + 0.6), 6.2), (2 * HW + 3.0, 1.0, 13.0), a))
    return out


def portal_boxes(half, top, s_list, zl):
    out = []
    for sd, tag in ((1, "R"), (-1, "L")):
        out.append(("Pylon" + tag, (sd * 15.0, Y0 + 2.7, 9.0), (6.0, 6.6, 18.0), 0.0))
    out.append(("Lintel", (0.0, Y0 + 2.0, 14.2), (24.0, 4.6, 6.2), 0.0))
    for i, (s0, s1) in enumerate(chunks()):
        sm = (s0 + s1) / 2
        (cx, cy), T, R = frame(sm)
        a = math.degrees(path(sm)[2])
        k = min(range(len(s_list)), key=lambda j: abs(s_list[j] - sm))
        w, ht = half[k][0], top[k]
        for sd, tag in ((1, "R"), (-1, "L")):
            xm = sd * (HW + 1.5 + w) / 2
            out.append(("Mesa%s_%d" % (tag, i + 1), (cx + R[0] * xm, cy + R[1] * xm, ht / 2), (w - HW - 1.5, s1 - s0 + 1.0, ht), a))
        out.append(("MesaRoof_%d" % (i + 1), (cx, cy, (12.6 + ht) / 2), (2 * HW + 3.0, s1 - s0 + 1.0, ht - 12.6), a))
    return out


# ------------------------------------------------------------------ Roblox conversions
def yaw_cf(x, y, z, yaw_deg):
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    return [round(v, 4) for v in (x, y, z, c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c)]


def to_rb_local(p):
    """Blender local (x, y, z) -> Roblox pivot-local (X, Y, Z)."""
    return (p[0], p[2], -p[1])


class Pivot:
    def __init__(self, pos, yaw):
        self.pos, self.yaw = pos, yaw
        a = math.radians(yaw)
        self.c, self.s = math.cos(a), math.sin(a)

    def world(self, p):
        X, Y, Z = to_rb_local(p)
        # CFrame.Angles(0, yaw, 0) * (X, Y, Z)
        return (self.pos[0] + self.c * X + self.s * Z, self.pos[1] + Y, self.pos[2] - self.s * X + self.c * Z)

    def box_json(self, name, centre, size, heading_deg, kind="tunnel"):
        lyaw = -heading_deg
        lc = to_rb_local(centre)
        wc = self.world(centre)
        return dict(name=name, kind=kind, size=[round(size[0], 3), round(size[2], 3), round(size[1], 3)],
                    local_cframe=yaw_cf(lc[0], lc[1], lc[2], lyaw), world_cframe=yaw_cf(wc[0], wc[1], wc[2], self.yaw + lyaw))


def crumbton_pivot():
    with open(ISLAND_LAYOUT) as fh:
        L = json.load(fh)
    t = next(t for t in L["tunnels"] if t["id"] == "tunnel_west")
    cf = t["mouth_cframe"]
    return Pivot((cf[0], cf[1], cf[2]), t["yaw_deg"]), t


HOLLOW_PIVOT = ((68.0, -0.12, 0.0), -90.0)


# ------------------------------------------------------------------ checks (pure Python)
def seg_cross(p1, p2, q1, q2):
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = o(q1, q2, p1), o(q1, q2, p2), o(p1, p2, q1), o(p1, p2, q2)
    return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0)


def sightlines():
    """Plan-view visibility from the plaza through the portal opening: the farthest bore wall point and whether the
    end cap can be seen from any viewpoint (x -40..40, y -70..-3.5)."""
    walls = []
    for sd in (1, -1):
        ss = [s for s in stations(0.0, END, 0)]
        walls.append([P(s, sd * HW, 0)[:2] for s in ss])
    segs = [(w[i], w[i + 1]) for w in walls for i in range(len(w) - 1)]
    segs += [((-400.0, Y0), (-HW, Y0)), ((HW, Y0), (400.0, Y0))]        # portal front / hill face either side
    targets = [(s, P(s, sd * (HW - 0.05), 0)[:2]) for s in stations(THROAT, END, 0) for sd in (1, -1)]
    cap = [P(END - 0.05, x, 0)[:2] for x in (-11.0, -6.0, 0.0, 6.0, 11.0)]
    vps = [(x, y) for x in range(-40, 41, 4) for y in range(-70, -3, 4)]
    far, cap_seen = 0.0, 0

    def clear(a, b):
        for q1, q2 in segs:
            if seg_cross(a, b, q1, q2):
                return False
        return True
    for vp in vps:
        for s, t in targets:
            if s > far and clear(vp, t):
                far = s
        for t in cap:
            if clear(vp, t):
                cap_seen += 1
    return far, cap_seen, len(vps)


def _fog_transmission():
    out = 1.0
    for _, a in FOG:
        out *= 1.0 - a
    return out


def trigger_check():
    x0, y0, z0, x1, y1, z1 = TRIGGER
    errs = []
    if x0 < -HW - 0.05 or x1 > HW + 0.05:
        errs.append("trigger wider than the bore")
    if z1 > CEIL_T:
        errs.append("trigger taller than the throat ceiling")
    if y0 < Y0 - 1e-6 or y1 > Y0 + THROAT + 1e-6:
        errs.append("trigger outside the throat")
    return errs


# ================================================================== texture painting (numpy)
def _np():
    import numpy as np
    return np


def _hash(ix, iy, seed):
    np = _np()
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + int(seed) * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float32) / float(0xFFFFFF)


def vnoise(x, y, seed):
    np = _np()
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    ix, iy = ix.astype(np.int64), iy.astype(np.int64)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    ux, uy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    return ((a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy) * 2.0 - 1.0


def fbm(x, y, seed, octaves=4):
    out, amp, f, norm = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * vnoise(x * f, y * f, seed + 17 * o)
        norm += amp
        amp *= 0.5
        f *= 2.03
    return out / norm


def ss_(e0, e1, x):
    np = _np()
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def depth_dark(s):
    np = _np()
    return 0.03 + 0.97 * np.exp(-np.maximum(s - 5.0, 0.0) / 11.0)


def lamp_pool(s):
    np = _np()
    out = np.zeros_like(s)
    for sl in LAMPS:
        out = out + np.exp(-((s - sl) / 4.5) ** 2)
    return out


PALETTES = {
    "crumbton": dict(
        stone=(0.43, 0.41, 0.37), stone2=(0.33, 0.32, 0.30), mortar=(0.27, 0.26, 0.245), floor=(0.15, 0.15, 0.155),
        agg=(0.30, 0.29, 0.28), patch=(0.10, 0.10, 0.105), gutter=(0.30, 0.30, 0.29), walk=(0.44, 0.43, 0.40),
        kerb=(0.50, 0.49, 0.47), moss=(0.15, 0.25, 0.07), moss2=(0.08, 0.14, 0.045), streak=(0.55, 0.58, 0.52),
        efflor=(0.80, 0.80, 0.76), soot=(0.07, 0.065, 0.06), litter=(0.24, 0.17, 0.09), wet=0.62, puddles=True,
        warm=(1.0, 0.78, 0.52), drift=None,
        pipe=(0.22, 0.29, 0.26), galv=(0.52, 0.53, 0.54), cable=(0.035, 0.035, 0.04), iron=(0.085, 0.08, 0.075),
        lamp=(0.32, 0.22, 0.12), fern_a=(0.08, 0.16, 0.04), fern_b=(0.22, 0.40, 0.10), rail_top=(0.62, 0.62, 0.63),
        rust=(0.30, 0.15, 0.07)),
    "hollow": dict(
        stone=(0.66, 0.48, 0.32), stone2=(0.56, 0.39, 0.25), mortar=(0.55, 0.44, 0.32), floor=(0.50, 0.39, 0.28),
        agg=(0.62, 0.50, 0.37), patch=(0.42, 0.32, 0.23), gutter=(0.66, 0.54, 0.39), walk=(0.60, 0.48, 0.36),
        kerb=(0.58, 0.44, 0.31), moss=(0.52, 0.45, 0.20), moss2=(0.40, 0.33, 0.16), streak=(0.42, 0.28, 0.18),
        efflor=(0.86, 0.82, 0.74), soot=(0.22, 0.16, 0.11), litter=(0.74, 0.60, 0.42), wet=0.9, puddles=False,
        warm=(1.0, 0.72, 0.45), drift=(0.80, 0.66, 0.47),
        pipe=(0.33, 0.19, 0.11), galv=(0.48, 0.45, 0.40), cable=(0.06, 0.05, 0.045), iron=(0.11, 0.09, 0.07),
        lamp=(0.62, 0.46, 0.20), fern_a=(0.42, 0.36, 0.17), fern_b=(0.74, 0.63, 0.36), rail_top=(0.58, 0.55, 0.52),
        rust=(0.42, 0.21, 0.09)),
}


def _col(rgb):
    np = _np()
    return np.array(rgb, dtype=np.float32)


def _mix(a, b, t):
    return a * (1.0 - t[..., None]) + b * t[..., None]


def arch_semantics(c):
    """c (studs along the arch profile) -> (part id, z height, lateral x). part: 0 floor 1 kerb 2 footway 3 wall 4 arch."""
    np = _np()
    part = np.zeros_like(c, dtype=np.int32)
    z = np.full_like(c, F)
    x = np.array(c)
    part[c >= RD] = 1
    m = (c >= RD) & (c < RD + KH)
    z[m] = F + (c[m] - RD)
    x[m] = RD
    m = (c >= RD + KH) & (c < C_WALK)
    part[m] = 2
    z[m] = F + KH
    x[m] = RD + (c[m] - RD - KH)
    c_spr = C_WALK + (SPR - F - KH)
    m = (c >= C_WALK) & (c < c_spr)
    part[m] = 3
    z[m] = F + KH + (c[m] - C_WALK)
    x[m] = HW
    m = c >= c_spr
    part[m] = 4
    th = TH0 + (c[m] - c_spr) / R_ARCH
    z[m] = ZC_ARCH + R_ARCH * np.sin(th)
    x[m] = R_ARCH * np.cos(th)
    return part, z, x


def paint_shell(pal, s, c):
    """Albedo, roughness, height (studs) for the bore at depth s and cross length c (arrays)."""
    np = _np()
    part, z, x = arch_semantics(c)
    q = c - C_WALK                                         # up the wall/arch
    col = np.zeros(s.shape + (3,), np.float32)
    rough = np.full(s.shape, 0.8, np.float32)
    hgt = np.zeros(s.shape, np.float32)
    wet = ss_(3.0, 16.0, s)
    near = np.exp(-np.maximum(s, 0.0) / 4.5)

    # ---------------- stone lining (wall + arch)
    CH = 1.05
    k = np.floor(q / CH)
    hk = _hash(k.astype(np.int64), np.zeros_like(k, dtype=np.int64), 11)
    Lb = 1.9 + 0.9 * hk
    off = _hash(k.astype(np.int64), np.zeros_like(k, dtype=np.int64), 12) * Lb
    t = (s + off) / Lb
    j = np.floor(t)
    fu, fv = t - j, q / CH - k
    du, dv = np.minimum(fu, 1 - fu) * Lb, np.minimum(fv, 1 - fv) * CH
    edge = np.minimum(du, dv)
    rblk = _hash(j.astype(np.int64), k.astype(np.int64), 13)
    mortar = 1.0 - ss_(0.035, 0.075, edge)
    bevel = ss_(0.03, 0.17, edge)
    nz = fbm(s * 1.7, q * 1.7, 21, 4)
    stone = _mix(_col(pal["stone"]), _col(pal["stone2"]), np.clip(rblk * 0.9 + 0.25 * nz, 0, 1))
    stone = stone * (0.92 + 0.16 * fbm(s * 4.0, q * 4.0, 23, 3))[..., None]
    chip = ss_(0.55, 0.8, fbm(s * 2.6, q * 2.6, 25, 3)) * (1.0 - bevel)
    stone_h = 0.05 * bevel + 0.012 * nz + 0.015 * (rblk - 0.5) - 0.03 * chip
    stone_col = _mix(stone, _col(pal["mortar"]), mortar)
    stone_h = stone_h * (1 - mortar) - 0.02 * mortar
    stone_r = 0.82 + 0.06 * nz

    # ---------------- floor (road), gutters, rails grooves
    ax = np.abs(x)
    fl_n = fbm(s * 0.9, x * 0.9, 31, 4)
    grain = vnoise(s * 9.0, x * 9.0, 33)
    floor = _mix(_col(pal["floor"]), _col(pal["agg"]), ss_(0.55, 0.95, grain) * 0.6)
    floor = floor * (0.9 + 0.12 * fl_n)[..., None]
    patch = ss_(0.35, 0.45, fbm(s * 0.22 + 3.1, x * 0.3, 35, 3))
    floor = _mix(floor, _col(pal["patch"]), patch * 0.7)
    floor_h = 0.008 * grain + 0.01 * patch
    if pal["drift"] is None:                                         # asphalt: slab seams
        seam = 1.0 - ss_(0.0, 0.05, np.abs(((s + 2.0) % 9.0) - 4.5) - 4.42)
    else:                                                            # sandstone flags
        fl = np.floor(s / 2.4) + 0.5 * np.floor(x / 1.8)
        fj = np.minimum(np.abs((s / 2.4) % 1.0 - 0.5), 0.5)
        seam = np.maximum(1.0 - ss_(0.42, 0.47, np.abs((s / 2.4 + 0.5 * (np.floor(x / 1.8) % 2)) % 1.0 - 0.5) + 0.0),
                          1.0 - ss_(0.42, 0.47, np.abs((x / 1.8) % 1.0 - 0.5)))
        floor = floor * (0.9 + 0.2 * _hash(np.floor(s / 2.4).astype(np.int64), np.floor(x / 1.8).astype(np.int64), 37))[..., None]
        del fl, fj
    floor = _mix(floor, _col(pal["patch"]) * 0.8, seam * 0.6)
    floor_h = floor_h - 0.02 * seam
    groove = 1.0 - ss_(0.0, 0.08, np.abs(ax - RAIL_X) - RAIL_W / 2 - 0.04)
    floor = _mix(floor, _col(pal["patch"]) * 0.45, groove * 0.85)
    floor_h = floor_h - 0.04 * groove
    gut = ss_(8.3, 8.45, ax)
    gutter = _col(pal["gutter"]) * (0.85 + 0.15 * fl_n)[..., None]
    floor = _mix(floor, gutter, gut)
    floor_h = floor_h - 0.05 * gut * ss_(8.5, 8.7, ax) * (1 - ss_(8.8, 8.98, ax))
    gr = np.zeros_like(s)
    for sg in GRATES:
        gr = np.maximum(gr, (1.0 - ss_(0.66, 0.74, np.abs(s - sg))) * (1.0 - ss_(0.2, 0.26, np.abs(ax - 8.7))))
    floor = _mix(floor, _col((0.02, 0.02, 0.02)), gr)
    floor_h = floor_h - 0.1 * gr
    floor_r = 0.62 - 0.22 * wet
    if pal["puddles"]:
        pud = ss_(0.1, 0.32, fbm(s * 0.33 + 7.0, x * 0.42, 39, 4) + 0.35 * gut + 0.22 * wet - 0.3 + 0.2 * groove)
        pud = pud * ss_(1.5, 5.0, s)
        floor = floor * (1.0 - 0.38 * pud)[..., None]
        floor_r = floor_r * (1 - pud) + 0.06 * pud
        floor_h = floor_h * (1 - pud) - 0.01 * pud
    else:
        drift = ss_(0.0, 0.5, fbm(s * 0.25, x * 0.5, 41, 3) * 0.6 + ss_(6.0, 9.0, ax) * 0.8 - 0.25 + 0.6 * near)
        floor = _mix(floor, _col(pal["drift"]) * (0.95 + 0.1 * grain)[..., None], drift * 0.85)
        floor_r = np.full_like(s, 0.88)
        floor_h = floor_h * (1 - drift) + 0.03 * drift * fl_n
    litter = ss_(0.2, 0.6, fbm(s * 1.3, x * 1.3, 43, 3)) * np.exp(-np.maximum(s, 0) / 3.0)
    floor = _mix(floor, _col(pal["litter"]), litter * 0.7)

    # ---------------- kerb face + footway
    kerb_n = fbm(s * 2.0, z * 4.0, 45, 3)
    kj = 1.0 - ss_(0.0, 0.05, np.abs((s % 2.5) - 1.25) - 1.2)
    kerb = _col(pal["kerb"]) * (0.9 + 0.12 * kerb_n)[..., None]
    kerb = _mix(kerb, _col(pal["mortar"]) * 0.7, kj)
    walk_n = fbm(s * 1.2, x * 1.2, 47, 4)
    wj = np.maximum(1.0 - ss_(0.0, 0.05, np.abs((s % 3.0) - 1.5) - 1.45), 1.0 - ss_(0.0, 0.05, np.abs(x - 10.5) - 0.0) * 0.0)
    walk = _col(pal["walk"]) * (0.88 + 0.14 * walk_n)[..., None]
    walk = _mix(walk, _col(pal["mortar"]) * 0.65, wj)

    # ---------------- assemble by part
    col[:] = floor
    rough[:] = floor_r
    hgt[:] = floor_h
    for pid, cc, rr, hh in ((1, kerb, 0.6, -0.02 * kj), (2, walk, 0.74 - 0.15 * wet, -0.02 * wj + 0.006 * walk_n),
                            (3, stone_col, stone_r, stone_h), (4, stone_col, stone_r, stone_h)):
        m = part == pid
        col[m] = cc[m]
        rough[m] = (rr[m] if hasattr(rr, "shape") else rr)
        hgt[m] = hh[m]
    up = (part >= 3)

    # ---------------- weathering on the lining
    streak = ss_(0.15, 0.6, fbm(s * 1.4, q * 0.09, 51, 4)) * up * (0.35 + 0.65 * ss_(-2.0, 10.0, q))
    drip = ss_(0.55, 0.85, vnoise(s * 3.2, q * 0.25, 53) * 0.5 + 0.5) * up * ss_(4.0, 12.0, q)
    streak = np.clip(streak + drip * 0.6, 0, 1)
    col = col * (1.0 - 0.32 * streak)[..., None]
    col = _mix(col, col * _col(pal["streak"]) * 1.6, streak * 0.5)
    rough = rough - 0.3 * streak * (1 if pal["puddles"] else 0.3)
    base_band = up * (1.0 - ss_(0.0, 2.2, q))
    efl = ss_(0.35, 0.75, fbm(s * 0.9, q * 0.7, 55, 4)) * (np.exp(-((z - SPR) / 1.3) ** 2) + base_band) * up
    efl = np.clip(efl + mortar * up * ss_(0.6, 0.9, fbm(s * 0.6, q * 0.6, 57, 3)) * 0.8, 0, 1) * (0.5 + 0.5 * ss_(2.0, 10.0, s))
    col = _mix(col, _col(pal["efflor"]), efl * 0.7)
    rough = rough + 0.12 * efl
    hgt = hgt + 0.01 * efl
    cr = np.abs(fbm(s * 0.55 + 11.0, q * 0.55, 59, 5))
    crack = (1.0 - ss_(0.006, 0.03, cr)) * ss_(0.1, 0.4, fbm(s * 0.2, q * 0.2, 61, 2)) * up
    col = col * (1.0 - 0.6 * crack)[..., None]
    hgt = hgt - 0.03 * crack
    soot = ss_(C_ARCH - C_WALK - 9.0, C_ARCH - C_WALK, q) * up * (0.4 + 0.3 * fbm(s * 0.3, q * 0.3, 63, 2))
    col = _mix(col, _col(pal["soot"]), np.clip(soot, 0, 1) * (0.75 if pal["puddles"] else 0.4))

    # ---------------- moss / lichen at the mouth, fading in
    mz = np.where(part == 0, ss_(7.0, 9.0, ax), np.where(part <= 2, 1.0, 1.0 - ss_(0.5, 5.0, q) * 0.85))
    mn = fbm(s * 1.1, c * 1.1, 65, 4)
    moss = ss_(0.05, 0.45, mn * 0.6 + 0.45 * mz - 0.15 + 0.25 * streak) * near * mz
    moss = np.clip(moss + up * mortar * near * 0.6 * ss_(0.0, 0.4, mn), 0, 1)
    mcol = _mix(_col(pal["moss2"]), _col(pal["moss"]), ss_(-0.3, 0.5, fbm(s * 5.0, c * 5.0, 67, 2)))
    col = _mix(col, mcol, moss * (0.95 if pal["puddles"] else 0.6))
    rough = rough * (1 - moss) + 0.9 * moss
    hgt = hgt + 0.03 * moss * (0.5 + 0.5 * fbm(s * 6.0, c * 6.0, 69, 2))

    # ---------------- wet darkening, depth darkness, lamp pools, far warm wash
    wetd = wet * (0.5 + 0.5 * streak) * (1.0 if pal["puddles"] else 0.3)
    col = col * (1.0 - (1.0 - pal["wet"]) * wetd)[..., None]
    D = depth_dark(s)
    pool = lamp_pool(s)
    wcross = np.where(part == 4, np.exp(-(((C_ARCH - c)) / 6.0) ** 2), np.where(part == 0, np.exp(-(ax / 6.5) ** 2), 0.35))
    light = D[..., None] + (0.28 * pool * wcross)[..., None] * _col(pal["warm"])
    far = ss_(END - 14.0, END - 2.0, s) * 0.035 * (part >= 2)
    col = col * light + far[..., None] * _col(pal["warm"])
    rough = np.where(s > 40.0, np.minimum(rough, 0.55 if pal["puddles"] else 0.85), rough)
    return np.clip(col, 0, 1), np.clip(rough, 0.03, 1), hgt


def paint_cell(pal, name, s, t):
    """Trim cells: u = depth (same falloff as the walls), t = across (0..1)."""
    np = _np()
    D = depth_dark(s)
    n = fbm(s * 2.0, t * 6.0, 101 + CELLS.index(name), 3)
    col = np.zeros(s.shape + (3,), np.float32)
    rough = np.full(s.shape, 0.6, np.float32)
    metal = np.zeros(s.shape, np.float32)
    hgt = np.zeros(s.shape, np.float32)
    rust = ss_(0.2, 0.7, fbm(s * 1.3, t * 3.0, 111, 4))
    if name == "pipe":
        base = _col(pal["pipe"]) * (0.9 + 0.12 * n)[..., None]
        top = np.exp(-((t - 0.25) / 0.12) ** 2)                      # dusty top
        col = _mix(base, _col(pal["rust"]), rust * 0.55)
        col = col * (1 + 0.25 * top)[..., None]
        rough = 0.55 + 0.25 * rust
        metal = 0.15 + 0.25 * (1 - rust) * (pal["drift"] is not None)
        hgt = 0.01 * rust
    elif name == "galv":
        sp = vnoise(s * 30.0, t * 30.0, 113)
        col = _col(pal["galv"]) * (0.85 + 0.15 * sp + 0.08 * n)[..., None]
        col = _mix(col, _col(pal["rust"]), rust * 0.25)
        rough = 0.42 + 0.15 * n + 0.3 * rust * 0.25
        metal = 0.85 - 0.5 * rust * 0.25
    elif name == "cable":
        col = _col(pal["cable"]) * (0.9 + 0.2 * n)[..., None] + 0.05 * np.exp(-((t - 0.25) / 0.1) ** 2)[..., None]
        rough = np.full(s.shape, 0.55)
    elif name == "iron":
        col = _mix(_col(pal["iron"]), _col(pal["rust"]), rust * 0.6)
        rough = 0.5 + 0.3 * rust
        metal = 0.6 - 0.4 * rust
        hgt = 0.01 * n
    elif name == "lamp":
        col = _col(pal["lamp"]) * (0.85 + 0.2 * n)[..., None]
        col = _mix(col, _col(pal["soot"]), ss_(0.3, 0.8, n) * 0.4)
        rough = 0.35 + 0.2 * ss_(0.0, 0.8, n)
        metal = np.full(s.shape, 0.8)
    elif name == "fern":
        ac = np.abs(t - 0.5) * 2.0
        col = _mix(_col(pal["fern_a"]), _col(pal["fern_b"]), np.clip(ac * 0.9 + 0.2 * n, 0, 1))
        col = _mix(col, _col(pal["moss2"]), (t < 0.16).astype(np.float32))       # moss mounds sample t ~ 0.08
        midrib = np.exp(-(((t - 0.5)) / 0.04) ** 2)
        col = col * (1 - 0.35 * midrib)[..., None]
        rough = np.full(s.shape, 0.72)
        D = np.maximum(D, 0.0)
    elif name == "rail":
        topb = (t < 0.32).astype(np.float32)
        side = _mix(_col(pal["rust"]) * 0.8, _col(pal["iron"]), ss_(0.2, 0.8, n))
        col = _mix(side, _col(pal["rail_top"]) * (0.9 + 0.1 * n)[..., None], topb)
        rough = 0.25 * topb + 0.75 * (1 - topb)
        metal = 0.95 * topb + 0.45 * (1 - topb)
    elif name == "stone":
        q = t * 6.0
        k = np.floor(q / 1.05)
        L = 1.7 + 0.6 * _hash(k.astype(np.int64), np.zeros_like(k, dtype=np.int64), 121)
        tt = (s * 1.0 + 0.5 * k) / L
        e = np.minimum(np.minimum(tt % 1.0, 1 - tt % 1.0) * L, np.minimum((q / 1.05) % 1.0, 1 - (q / 1.05) % 1.0) * 1.05)
        mort = 1.0 - ss_(0.03, 0.07, e)
        col = _mix(_col(pal["stone"]) * (0.95 + 0.1 * n)[..., None], _col(pal["mortar"]), mort)
        col = _mix(col, _col(pal["moss"]), ss_(0.1, 0.6, n) * np.exp(-np.maximum(s, 0) / 5.0) * 0.6)
        rough = 0.82 - 0.1 * mort
        hgt = 0.04 * ss_(0.03, 0.15, e)
    col = col * (D + 0.28 * lamp_pool(s) * 0.3)[..., None]
    return np.clip(col, 0, 1), np.clip(rough, 0.03, 1), np.clip(metal, 0, 1), hgt


def normals_from_height(h, ds, dc, strength=1.0):
    """h[row v, col u] in studs; ds / dc = studs per pixel along u / v (1D arrays)."""
    np = _np()
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 / np.maximum(ds[None, :], 1e-3)
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 / np.maximum(dc[:, None], 1e-3)
    gx[:, 0] = gx[:, -1] = 0.0
    gy[0, :] = gy[-1, :] = 0.0
    nx, ny = -gx * strength, -gy * strength
    l = np.sqrt(nx * nx + ny * ny + 1.0)
    return np.stack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, 1.0 / l * 0.5 + 0.5], -1).astype(np.float32)


def paint_atlas(variant):
    """Full-resolution (TEX*SS) maps: Color, Roughness, Metalness, Normal. Row 0 = v 0 (bottom)."""
    np = _np()
    pal = PALETTES[variant]
    N = TEX * SS
    cs = (np.arange(N, dtype=np.float64) + 0.5) / N
    ss_tab, gg_tab = [np.array(a) for a in _gtab()]
    col = np.zeros((N, N, 3), np.float32)
    rough = np.ones((N, N), np.float32)
    metal = np.zeros((N, N), np.float32)
    nrm = np.zeros((N, N, 3), np.float32)
    nrm[..., 2] = 1.0
    # shell rows
    r0 = int(math.floor(BAND * N))
    vs = cs[r0:]
    g_u = np.clip((cs - U0) / (U1 - U0), 0, 1)
    s_cols = np.interp(g_u, gg_tab, ss_tab)
    c_tab = np.linspace(0.0, C_ARCH, 2000)
    v_tab = np.array([v_of(c, C_ARCH) for c in c_tab])
    c_rows = np.interp(np.clip(vs, V0, V1), v_tab, c_tab)
    S, C = np.meshgrid(s_cols, c_rows)
    sc, sr, sh = paint_shell(pal, S.astype(np.float32), C.astype(np.float32))
    col[r0:], rough[r0:] = sc, sr
    ds = np.gradient(s_cols)
    dc = np.gradient(c_rows)
    nrm[r0:] = normals_from_height(sh, np.maximum(ds, 0.02), np.maximum(dc, 0.02), 1.6)
    # cells
    for name in CELLS:
        u0, v0, u1, v1 = cell_rect(name)
        cu0, cu1 = int(math.floor((u0 - PAD) * N)), int(math.ceil((u1 + PAD) * N))
        cv0, cv1 = int(math.floor((v0 - PAD) * N)), int(math.ceil((v1 + PAD) * N))
        uu = cs[cu0:cu1]
        vv = cs[cv0:cv1]
        sc_ = np.interp(np.clip((uu - u0) / (u1 - u0), 0, 1), gg_tab, ss_tab)
        tt = np.clip((vv - v0) / (v1 - v0), 0, 1)
        S2_, T2_ = np.meshgrid(sc_, tt)
        cc, rr, mm, hh = paint_cell(pal, name, S2_.astype(np.float32), T2_.astype(np.float32))
        col[cv0:cv1, cu0:cu1], rough[cv0:cv1, cu0:cu1], metal[cv0:cv1, cu0:cu1] = cc, rr, mm
        dts = np.full(tt.shape, 0.6 / max(len(tt), 1))
        nrm[cv0:cv1, cu0:cu1] = normals_from_height(hh, np.maximum(np.gradient(sc_), 0.02), dts * 20, 1.0)
    return col, rough, metal, nrm


def downsample(a):
    np = _np()
    n = a.shape[0] // SS
    if a.ndim == 2:
        return a.reshape(n, SS, n, SS).mean(axis=(1, 3))
    return a.reshape(n, SS, n, SS, a.shape[2]).mean(axis=(1, 3))


# ================================================================== Blender side
def save_rgba(path, arr, non_color=False):
    import bpy
    np = _np()
    a = np.asarray(arr, np.float32)
    h, w = a.shape[:2]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :a.shape[2]] = np.clip(a, 0, 1)
    img = bpy.data.images.new("_tmp_rgba", width=w, height=h, alpha=a.shape[2] == 4)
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


def write_textures(folder, variant, ao=None):
    np = _np()
    col, rough, metal, nrm = paint_atlas(variant)
    col, rough, metal, nrm = downsample(col), downsample(rough), downsample(metal), downsample(nrm)
    nrm = (nrm - 0.5) * 2.0
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6)
    nrm = nrm * 0.5 + 0.5
    if ao is not None:
        r0 = int(math.floor(BAND * TEX))
        aa = np.clip(ao[r0:], 0.0, 1.0) ** 0.9
        col[r0:] = col[r0:] * (0.2 + 0.8 * aa)[..., None]
        rough[r0:] = np.clip(rough[r0:] + 0.05 * (1 - aa), 0, 1)
    pre = "tunnel_" + variant
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for key, arr, nc in (("Color", col, False), ("Normal", nrm, True), ("Roughness", rough, True), ("Metalness", metal, True)):
        p = os.path.join(folder, "%s_%s.png" % (pre, key))
        save_rgba(p, arr if arr.ndim == 3 else np.repeat(arr[..., None], 3, -1), nc)
        paths[key] = p
    return paths


def write_fog(folder):
    np = _np()
    a = np.zeros((8, 64, 4), np.float32)
    for i, (_, op) in enumerate(FOG):
        a[:, i * 8:(i + 1) * 8, 3] = op
    a[:, len(FOG) * 8:, 3] = 0.5
    p = os.path.join(folder, "tunnel_fog_Color.png")
    save_rgba(p, a)
    return p


def tunnel_material(name, paths):
    import bpy
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(p, nc):
        img = bpy.data.images.load(p, check_existing=True)
        img.reload()
        if nc:
            img.colorspace_settings.name = "Non-Color"
        nd = nt.nodes.new("ShaderNodeTexImage")
        nd.image = img
        nd.interpolation = "Linear"
        return nd
    nt.links.new(tex(paths["Color"], False).outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex(paths["Roughness"], True).outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tex(paths["Metalness"], True).outputs["Color"], bsdf.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(paths["Normal"], True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def flat_material(name, rgb, emit=0.0, alpha=1.0, alpha_tex=None):
    import bpy
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except (AttributeError, TypeError):
        pass
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*rgb, 1.0)
    bs.inputs["Roughness"].default_value = 0.6
    if emit:
        bs.inputs["Emission Color"].default_value = (*rgb, 1.0)
        bs.inputs["Emission Strength"].default_value = emit
    if alpha_tex:
        img = bpy.data.images.load(alpha_tex, check_existing=True)
        nd = m.node_tree.nodes.new("ShaderNodeTexImage")
        nd.image = img
        nd.interpolation = "Closest"
        m.node_tree.links.new(nd.outputs["Alpha"], bs.inputs["Alpha"])
        m.node_tree.links.new(nd.outputs["Color"], bs.inputs["Base Color"])
    elif alpha < 1.0:
        bs.inputs["Alpha"].default_value = alpha
    if alpha_tex or alpha < 1.0:
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except (AttributeError, TypeError):
                pass
        try:
            m.use_transparency_overlap = True
        except AttributeError:
            pass
    return m


def make_objects(ub, coll, mats, suffix="", prefix=NAME, groups=None):
    import bpy
    import bmesh
    import pbr_bake
    objs = {}
    for g in sorted(ub.g):
        if groups and g not in groups:
            continue
        verts, polys, uvs = [], [], []
        for pts, uv in ub.g[g]:
            i0 = len(verts)
            verts.extend(pts)
            polys.append(list(range(i0, i0 + len(pts))))
            uvs.extend(uv)
        name = "%s_%s%s" % (prefix, g, suffix)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", [c for p in uvs for c in p])
        me.materials.append(mats[g] if g in mats else mats["*"])
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(me)
        bm.free()
        me.update()
        obj = bpy.data.objects.new(name, me)
        coll.objects.link(obj)
        pbr_bake.shade(obj, 40.0 if g.startswith("Shell") else 50.0)
        objs[g] = obj
    return objs


def bake_ao(ub, size=TEX, samples=48):
    """Cycles AO of the right half of the bore (left half + props as occluders) into the shell UVs."""
    import bpy
    np = _np()
    coll = H.make_collection("_ao_bake")
    occ = UB()
    target = UB()
    for g, fs in ub.g.items():
        if g in ("Fog", "Glow", "Lens", "Foliage"):
            continue
        for pts, uv in fs:
            if g.startswith("Shell") and all(v[1] >= BAND for v in uv) and not all(abs(v[0] - uv[0][0]) < 1e-9 for v in uv):
                cx = sum(p[0] for p in pts) / len(pts)
                cy = sum(p[1] for p in pts) / len(pts)
                s_ = _s_at(cx, cy)
                xo = _lateral(cx, cy, s_)
                (target if xo >= -1e-4 else occ).face("T" if xo >= -1e-4 else g, pts, uv)
            else:
                occ.face(g, pts, uv)
    m = bpy.data.materials.new("_ao_target")
    m.use_nodes = True
    img = bpy.data.images.new("_ao_img", width=size, height=size, alpha=False, float_buffer=True)
    img.generated_color = (1.0, 1.0, 1.0, 1.0)
    try:
        img.colorspace_settings.name = "Non-Color"
    except TypeError:
        pass
    nd = m.node_tree.nodes.new("ShaderNodeTexImage")
    nd.image = img
    m.node_tree.nodes.active = nd
    mo = bpy.data.materials.new("_ao_occ")
    tobj = make_objects(target, coll, {"*": m}, prefix="_ao")["T"]
    make_objects(occ, coll, {"*": mo}, prefix="_aoocc")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    try:
        scene.cycles.use_denoising = False
    except AttributeError:
        pass
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    try:
        world.light_settings.distance = 3.5
    except AttributeError:
        print("[ao] world AO distance not available; using the default")
    scene.render.bake.margin = 6
    vl = bpy.context.view_layer
    vl.update()
    for o in bpy.data.objects:
        if o is not None and o.name in vl.objects:
            o.select_set(False)
    tobj.select_set(True)
    bpy.context.view_layer.objects.active = tobj
    bpy.ops.object.bake(type="AO", margin=6, use_clear=False)
    a = np.zeros(size * size * 4, np.float32)
    img.pixels.foreach_get(a)
    ao = a.reshape(size, size, 4)[..., 0].copy()
    for o in list(coll.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(coll)
    return ao


def _s_at(x, y):
    best, bs = 1e9, 0.0
    s = -1.0
    while s <= END + 1.0:
        p = path(s)
        d = (p[0] - x) ** 2 + (p[1] - y) ** 2
        if d < best:
            best, bs = d, s
        s += 0.25
    return bs


def _lateral(x, y, s):
    (cx, cy), T, R = frame(s)
    return (x - cx) * R[0] + (y - cy) * R[1]


# ------------------------------------------------------------------ ridge (Crumbton) helpers
def ridge_height_fn():
    import build_crumbton_island as I
    I.apply_variant(3)
    edge, _ = I.coast_samples()
    U, V, Lr, h = I.ridge_fn(edge)

    def hw(X, Z):
        u = (X - I.RIDGE_A[0]) * U[0] + (Z - I.RIDGE_A[1]) * U[1]
        v = (X - I.RIDGE_A[0]) * V[0] + (Z - I.RIDGE_A[1]) * V[1]
        return h(X, Z, u, v)
    return hw


def hill_checks(piv, hw):
    """Min hill cover over the bore + ridge hulls that would fill the corridor + replacement patch boxes."""
    worst, worst_at = 1e9, None
    for s in stations(THROAT, END, 0):
        for x, z, _ in profile("arch", 0):
            for sd in (1, -1):
                p = P(s, sd * (x + 0.6), z)
                X, Y, Z = piv.world(p)
                d = hw(X, Z) - (Y + 0.6)
                if d < worst:
                    worst, worst_at = d, round(s, 1)
    with open(ISLAND_COLLISION) as fh:
        col = json.load(fh)
    corridor = []
    for s in stations(THROAT - 0.5, END + 1.5, 1):
        for xo in (-HW - 1.5, 0.0, HW + 1.5):
            X, _, Z = piv.world(P(s, xo, 0.0))
            corridor.append((X, Z))
    hits = []
    for tile, lst in col["hulls"].items():
        for hb in lst:
            if hb.get("kind") != "ridge":
                continue
            (cx, cy, cz), (sx, sy, sz) = hb["centre"], hb["size"]
            if cy - sy / 2 > 12.6 + piv.pos[1]:
                continue
            if any(abs(X - cx) <= sx / 2 and abs(Z - cz) <= sz / 2 for X, Z in corridor):
                hits.append(dict(tile=tile, meshpart=hb["meshpart"], centre=hb["centre"], size=hb["size"]))
    # replacement: 8-stud world grid over the removed hulls' footprints, minus the corridor; tops follow the hill
    cell = 8.0
    xs0 = min(h["centre"][0] - h["size"][0] / 2 for h in hits) if hits else 0
    xs1 = max(h["centre"][0] + h["size"][0] / 2 for h in hits) if hits else 0
    zs0 = min(h["centre"][2] - h["size"][2] / 2 for h in hits) if hits else 0
    zs1 = max(h["centre"][2] + h["size"][2] / 2 for h in hits) if hits else 0
    patch = []

    def in_hits(X, Z):
        return any(abs(X - h["centre"][0]) <= h["size"][0] / 2 and abs(Z - h["centre"][2]) <= h["size"][2] / 2 for h in hits)

    inv = piv
    X = xs0
    while X < xs1 - 1e-6:
        Z = zs0
        while Z < zs1 - 1e-6:
            cxw, czw = X + cell / 2, Z + cell / 2
            if in_hits(cxw, czw):
                hmin = min(hw(cxw + dx, czw + dz) for dx in (-cell / 2, 0, cell / 2) for dz in (-cell / 2, 0, cell / 2))
                top = hmin - 0.25
                lx, lz = _world_to_local(inv, cxw, czw)
                s_ = _s_at(lx, lz)
                lat = abs(_lateral(lx, lz, s_))
                inside = (-1.0 <= s_ <= END + 1.5) and lat <= HW + 1.5 + cell * 0.71
                plaza_side = s_ < -0.5 and _s_front(lx, lz)
                if plaza_side:
                    pass
                elif inside:
                    bot = 12.6 + piv.pos[1]
                    if top - bot > 0.6:
                        patch.append(dict(name="HillRoof_%d_%d" % (int(cxw), int(czw)), kind="hill_roof",
                                          world_cframe=yaw_cf(cxw, (top + bot) / 2, czw, 0.0),
                                          size=[cell, round(top - bot, 2), cell]))
                elif top > piv.pos[1] + 0.3:
                    bot = -1.0
                    patch.append(dict(name="HillFill_%d_%d" % (int(cxw), int(czw)), kind="hill_fill",
                                      world_cframe=yaw_cf(cxw, (top + bot) / 2, czw, 0.0), size=[cell, round(top - bot, 2), cell]))
            Z += cell
        X += cell
    return round(worst, 2), worst_at, hits, patch


def _world_to_local(piv, X, Z):
    dx, dz = X - piv.pos[0], Z - piv.pos[2]
    lx = piv.c * dx - piv.s * dz
    lz = piv.s * dx + piv.c * dz
    return lx, -lz


def _s_front(lx, ly):
    return ly < Y0


# ------------------------------------------------------------------ preview scenes
def plaza_preview(stage):
    """Hollow Gate Plaza gateway + paving, moved into the tunnel frame (preview only)."""
    import bpy
    import build_hollow_gate_plaza as PZ
    objs = K.build_objects(PZ.build_main(0), "_prev_plaza", stage, CRUMBTON_TEX)
    for o in objs.values():
        o.rotation_euler = (0.0, 0.0, -math.pi / 2)
        o.location = (-PZ.TY, -27.0, 0.0)
    lamp = K.build_objects(H.p_lamp(0), "_prev_lamp", stage, CRUMBTON_TEX)
    for n, X, Z, yaw in PZ.PROPS:
        x, y = PZ.L(X, Z)
        for o in lamp.values() if n == "prop_plaza_lamp" else []:
            ob = bpy.data.objects.new(o.name + "_i", o.data)
            ob.location = (y - PZ.TY, -x - 27.0, PZ.PAVE)
            stage.objects.link(ob)
    for o in lamp.values():
        o.hide_render = True
    return PZ


def hill_preview(stage, piv, hw):
    import bpy
    m = bpy.data.materials.new("_hill")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.05, 0.11, 0.03, 1)
    ramp.color_ramp.elements[1].color = (0.16, 0.25, 0.07, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.95
    verts, faces = [], []
    xs = [x * 2.0 for x in range(-45, 46)]
    ys = [y * 2.0 for y in range(-2, 60)]
    for y in ys:
        for x in xs:
            X, Y, Z = piv.world((x, y, 0.0))
            hz = hw(X, Z) - piv.pos[1]
            if y < Y0 + 0.5 and abs(x) < 34:
                hz = min(hz, -0.2)
            verts.append((x, y, hz))
    nx = len(xs)
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    me = bpy.data.meshes.new("_hill")
    me.from_pydata(verts, [], faces)
    me.materials.append(m)
    ob = bpy.data.objects.new("_hill", me)
    stage.objects.link(ob)
    try:
        me.shade_smooth()
    except AttributeError:
        pass
    return ob


def add_point(stage, loc, energy, rgb, radius=0.3):
    import bpy
    li = bpy.data.lights.new("_lamp", "POINT")
    li.energy = energy
    li.color = rgb
    li.shadow_soft_size = radius
    ob = bpy.data.objects.new("_lamp", li)
    ob.location = loc
    stage.objects.link(ob)
    return ob


# ------------------------------------------------------------------ main build
def run_blender(args):
    import bpy
    import pbr_bake
    np = _np()
    out = os.path.abspath(args.out)
    fbx_dir, tex_dir = os.path.join(out, "fbx"), os.path.join(out, "textures")
    os.makedirs(fbx_dir, exist_ok=True)
    os.makedirs(tex_dir, exist_ok=True)
    pbr_bake.clear_scene()
    errs = []
    t0 = build_tunnel(0)
    t1 = build_tunnel(1)

    # ---- AO bake (Cycles), then both atlases
    ao = None if args.no_ao else bake_ao(t0)
    if ao is not None:
        save_rgba(os.path.join(tex_dir, "_tunnel_ao_bake.png"), np.repeat(ao[..., None], 3, -1), True)
    tex_paths = {v: write_textures(tex_dir, v, ao) for v in ("crumbton", "hollow")}
    fog_png = write_fog(tex_dir)

    # ---- objects + FBX
    mats = {"*": tunnel_material("tunnel_crumbton", tex_paths["crumbton"]),
            "Lens": flat_material("_tunnel_lens", (1.0, 0.72, 0.4), emit=8.0),
            "Glow": flat_material("_tunnel_glow", (1.0, 0.55, 0.25), emit=1.2, alpha=0.22),
            "Fog": flat_material("_tunnel_fog", (0.0, 0.0, 0.0), alpha_tex=fog_png)}
    c0 = H.make_collection(NAME)
    o0 = make_objects(t0, c0, mats)
    o1 = make_objects(t1, c0, mats, suffix="_LOD1")
    H.hide(list(o1.values()))
    for o in list(o0.values()) + list(o1.values()):
        errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
        if K.tri_count(o) > 4000 and not o.name.endswith("_LOD1"):
            errs.append("%s %d tris > 4000 per MeshPart" % (o.name, K.tri_count(o)))
    paths = {}
    paths[NAME] = os.path.join(fbx_dir, NAME + ".fbx")
    paths[NAME + "_LOD1"] = os.path.join(fbx_dir, NAME + "_LOD1.fbx")
    K.export_objects(list(o0.values()), paths[NAME], embed=True)
    K.export_objects(list(o1.values()), paths[NAME + "_LOD1"], embed=False)

    # ---- Hollow desert portal (den textures)
    pb0, s_list, half, top, zl = desert_portal(0)
    pb1 = desert_portal(1)[0]
    cp = H.make_collection(NAME + "_desert_portal")
    dp0 = K.build_objects(pb0, NAME + "_desert_portal", cp, DEN_TEX)
    dp1 = K.build_objects(pb1, NAME + "_desert_portal", cp, DEN_TEX, suffix="_LOD1")
    H.hide(list(dp1.values()))
    for o in list(dp0.values()) + list(dp1.values()):
        errs.extend("%s: %s" % (o.name, e) for e in K.check_obj(o))
    paths["desert_portal"] = os.path.join(fbx_dir, NAME + "_desert_portal.fbx")
    paths["desert_portal_LOD1"] = os.path.join(fbx_dir, NAME + "_desert_portal_LOD1.fbx")
    K.export_objects(list(dp0.values()), paths["desert_portal"], embed=False)
    K.export_objects(list(dp1.values()), paths["desert_portal_LOD1"], embed=False)
    for o in dp0.values():
        o.hide_render = True
        o.hide_set(True)

    # ---- checks
    far, cap_seen, nvp = sightlines()
    if FOG[-1][0] > END - 1.0 or FOG[-1][1] < 0.9:
        errs.append("no black curtain in front of the end cap")
    errs += trigger_check()
    piv_c, tun = crumbton_pivot()
    try:
        hw = ridge_height_fn()
        cover, cover_at, hull_hits, patch = hill_checks(piv_c, hw)
    except Exception as exc:                                  # noqa: BLE001
        hw, cover, cover_at, hull_hits, patch = None, None, None, [], []
        errs.append("ridge check failed: %s" % exc)
    if cover is not None and cover < 0.0:
        errs.append("hill surface dips %.2f below the bore shell at s %.1f" % (-cover, cover_at))

    # ---- JSON outputs
    piv_h = Pivot(*HOLLOW_PIVOT)
    tb = tunnel_boxes()
    pbx = portal_boxes(half, top, s_list, zl)
    note = ("pivot = BurrowTunnel mouth anchor (trigger centre at ground top); Roblox local axes (X right, Y up, "
            "Z = -walk-in). part.CFrame = pivot * local_cframe; world_cframe precomputed per place.")
    coll_json = dict(
        pivot_note=note,
        crumbton=dict(pivot_cframe=tun["mouth_cframe"], boxes=[piv_c.box_json(*b) for b in tb],
                      ridge_hull_conflicts=dict(
                          note=("these NW-hill collision hulls (crumbton_island tiles/*_Hulls.fbx, CollisionFidelity Hull) "
                                "fill the tunnel corridor: set CanCollide/CanQuery false on them, then add hill_patch boxes "
                                "(invisible, anchored) so the hill top stays walkable. Better long-term: exclude the "
                                "corridor when build_crumbton_island.py generates the ridge hulls."),
                          hulls=hull_hits, hill_patch=patch)),
        hollow=dict(pivot_cframe=yaw_cf(*HOLLOW_PIVOT[0], HOLLOW_PIVOT[1]),
                    boxes=[piv_h.box_json(*b) for b in tb] + [piv_h.box_json(*b, kind="desert_portal") for b in pbx]),
        box_defaults="Anchored, Transparency 1, CanCollide true, CanQuery true, CanTouch false, CastShadow false",
    )
    with open(os.path.join(out, NAME + "_Collision.json"), "w") as fh:
        json.dump(coll_json, fh, indent=1)

    def entries(objs, suffix=""):
        out_ = []
        for g, o in sorted(objs.items()):
            vs = [v.co for v in o.data.vertices]
            lo = [min(v[i] for v in vs) for i in range(3)]
            hi = [max(v[i] for v in vs) for i in range(3)]
            c, sz = H.roblox_box(lo, hi)
            out_.append(dict(meshpart=o.name, centre=c, size=sz, tris=K.tri_count(o)))
        return out_
    pc = dict(pivot_note=note, axes="Roblox (X right, Y up, Z = -walk-in), studs from the pivot",
              tunnel=entries(o0), tunnel_lod1=entries(o1), desert_portal=entries(dp0), desert_portal_lod1=entries(dp1))
    with open(os.path.join(out, NAME + "_PartCentres.json"), "w") as fh:
        json.dump(pc, fh, indent=1)

    def pt(p, piv):
        lc = to_rb_local(p)
        w = piv.world(p)
        return dict(local=[round(v, 2) for v in lc], world=[round(v, 2) for v in w])
    lamp_pts = [(s, (frame(s)[0][0], frame(s)[0][1], CRN - 1.5)) for s in LAMPS]
    shaft = dict(size=[22, 10, 9], centre_local=pt((0.0, 1.5, 5.5), piv_c)["local"])
    meshparts = {
        "Shell_A / Shell_B / Props / Lamps": "SurfaceAppearance tunnel_<place>_{Color,Normal,Roughness,Metalness}; "
                                              "RenderFidelity Automatic; CollisionFidelity Box, CanCollide false (use the boxes); "
                                              "CastShadow true on Shell_*, false on Props/Lamps",
        "Foliage": "same SurfaceAppearance, DoubleSided true, CanCollide false, CastShadow false",
        "Lens": "no SurfaceAppearance; Material Neon, Color 255,196,128 (Crumbton) / 255,180,96 (Hollow), CanCollide false, CastShadow false",
        "Glow": "no SurfaceAppearance; Material Neon, Color 255,150,70, Transparency 0.82, CanCollide false, CastShadow false",
        "Fog": "SurfaceAppearance ColorMap tunnel_fog_Color.png only, AlphaMode Transparency; Color 0,0,0; "
               "CanCollide false, CanQuery false, CastShadow false (5 stacked cards, alpha .25-.62)",
    }

    def place_block(piv, variant, pivot_cf):
        return dict(
            pivot_cframe=pivot_cf, surface_appearance="textures/tunnel_%s_*.png" % variant,
            meshparts=meshparts,
            lights=[dict(at=pt(lamp_pts[i][1], piv), light="PointLight Range 14, Brightness 0.7, Color 255,196,140, "
                                                             "Shadows false (parent to an invisible 0.2 part)")
                    for i in range(2)],
            particle_hooks=dict(
                drips=[pt(P(s, sd * (HW - 0.6), CEIL_T - 0.1), piv) for s, sd in ((1.5, 1), (3.8, -1), (5.4, 1))]
                if variant == "crumbton" else [],
                dust_motes=dict(volume_centre=pt((0.0, 1.5, 5.5), piv), size_xyz=shaft["size"]),
                sand_trickle=[pt(P(s, sd * (HW - 0.5), CEIL_T - 0.1), piv) for s, sd in ((2.0, 1), (4.6, -1))]
                if variant == "hollow" else []),
            interior_zone=dict(note="client controller: inside = ColorCorrection + echo (TUNNEL_NOTES.md)",
                               boxes=[piv.box_json("TunnelInterior_%d" % (i + 1), (b[1][0], b[1][1], 5.5),
                                                   (2 * HW, b[2][1], 11.0), b[3], kind="zone")
                                      for i, b in enumerate([x for x in tb if x[0].startswith("Floor")])]),
            sounds=dict(drip_loop=pt(P(20.0, 0.0, 6.0), piv), wind_low=pt(P(45.0, 0.0, 5.0), piv)),
        )
    layout = dict(
        model=NAME, frame=("Blender +Y = walk-in (Roblox LookVector), pivot = BurrowTunnel mouth anchor; portal front "
                           "plane local Z +3, throat back plane local Z -3"),
        crumbton=dict(place_block(piv_c, "crumbton", tun["mouth_cframe"]), meshes=["fbx/hollow_tunnel.fbx (+_LOD1)"],
                      pairs_with="out/fbx/bld_hollow_gate_plaza (OPEN_BACK: back plate removed)",
                      burrow_tunnel_trigger=dict(size=tun["mouth_size"], cframe=tun["mouth_cframe"],
                                                 note="unchanged; it sits in the throat (local Z -3..3), inside the walkway"),
                      graybox=dict(remove=["BackPlate (blocks the bore)"])),
        hollow=dict(place_block(piv_h, "hollow", yaw_cf(*HOLLOW_PIVOT[0], HOLLOW_PIVOT[1])),
                    meshes=["fbx/hollow_tunnel.fbx (+_LOD1), same MeshIds as Crumbton, SurfaceAppearance tunnel_hollow_*",
                            "fbx/hollow_tunnel_desert_portal.fbx (+_LOD1), den/textures materials (already in the place)"],
                    arrival=dict(TunnelArrival=[48, 0, 0], portal_front_world_x=round(piv_h.world((0, Y0, 0))[0], 2),
                                 note="arrivals appear 13 studs in front of the portal, facing the hub"),
                    terrain="carve Air over the corridor + mesa boxes before placing (TUNNEL_NOTES.md)",
                    graybox=dict(cut=["HubWall_E z -14..14 (crosses the bore 10-14 studs in)"])),
        sightline=dict(farthest_wall_depth_seen_from_plaza=round(far, 1), end_cap_lines_of_sight=cap_seen,
                       viewpoints=nvp, transmission_to_cap=round(_fog_transmission(), 4),
                       note="every line to the cap crosses all 5 cards (each card is a full cross-section cut)"),
        fog_cards=[dict(depth=s, alpha=a) for s, a in FOG], lamps_depth=LAMPS, grates_depth=GRATES,
        walkable_length=round(END - CURTAIN - 1.1, 1), end_cap_depth=round(END, 1),
        end_seal="invisible EndSeal box %.1f studs before the cap, just in front of the 0.94 black curtain" % (CURTAIN + 0.6),
    )
    with open(os.path.join(out, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout, fh, indent=1)

    # ---- report
    sizes = {k: H.fbx_size_mb(v) for k, v in paths.items()}
    texmb = {os.path.basename(p): round(os.path.getsize(p) / 2 ** 20, 3) for v in tex_paths.values() for p in v.values()}
    rows = {o.name: K.tri_count(o) for o in list(o0.values()) + list(o1.values()) + list(dp0.values()) + list(dp1.values())}
    tri0 = sum(K.tri_count(o) for o in o0.values())
    tri1 = sum(K.tri_count(o) for o in o1.values())
    report = dict(
        name=NAME, tris_lod0=tri0, tris_lod1=tri1, desert_portal_lod0=sum(K.tri_count(o) for o in dp0.values()),
        desert_portal_lod1=sum(K.tri_count(o) for o in dp1.values()), meshparts=rows,
        texture_memory_estimate_mb=dict(per_place=round(4 * 512 * 512 * 4 * 1.33 / 2 ** 20 + 0.01, 2),
                                        note="4 maps x 512^2 RGBA + mips (PERF_BUDGET 6 estimate), one set per place; fog 64x8"),
        png_mb=texmb, fbx_mb=sizes, walkable_length=round(END, 1), bend_deg=[round(math.degrees(L / R), 1) if R else 0 for L, R in SEGS],
        hill_cover_min=cover, hill_cover_min_at_s=cover_at, ridge_hull_conflicts=[h["meshpart"] for h in hull_hits],
        hill_patch_boxes=len(patch), collision_boxes=dict(tunnel=len(tb), desert_portal=len(pbx)),
        sightline=layout["sightline"], errors=errs)
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=1)
    print("")
    print("Hollow tunnel")
    for k, v in rows.items():
        print("  %-44s %6d" % (k, v))
    print("  tunnel LOD0 %d  LOD1 %d   walkable %.1f studs" % (tri0, tri1, END))
    print("  sightline: farthest wall depth seen %.1f, end cap lines %d / %d viewpoints" % (far, cap_seen, nvp))
    print("  hill cover min %s at s %s; hull conflicts %s; patch boxes %d" % (cover, cover_at, [h["meshpart"] for h in hull_hits], len(patch)))
    print("  FBX MB", sizes)
    print("  PNG MB", texmb)
    print("  checks:", "; ".join(errs) or "all ok")

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))
    if not args.no_previews:
        render_previews(out, o0, dp0, tex_paths, piv_c, hw)
    return bool(errs)


def render_previews(out, o0, dp0, tex_paths, piv_c, hw):
    import bpy
    cam, text, stage = H.setup_preview(CRUMBTON_TEX, (-60, 60, -90, -3.05))
    scene = bpy.context.scene
    try:
        scene.eevee.use_raytracing = True
        scene.eevee.ray_tracing_options.resolution_scale = "1"
    except (AttributeError, TypeError):
        pass
    PZ = plaza_preview(stage)
    if hw is not None:
        hill_preview(stage, piv_c, hw)
    fx = PZ.FX + PZ.SIGN_MAIN["standoff"] + PZ.SIGN_MAIN["depth"] + 0.07
    text("THE HOLLOW", (0.0, -(fx + 27.0), PZ.SIGN_MAIN["z"] + PZ.SIGN_MAIN["h"] / 2), (math.radians(90), 0, 0), 2.7)
    fx = PZ.FX + PZ.SIGN_SUB["standoff"] + PZ.SIGN_SUB["depth"] + 0.07
    text("HOLLOW GATE TUNNEL", (0.0, -(fx + 27.0), PZ.SIGN_SUB["z"] + PZ.SIGN_SUB["h"] / 2), (math.radians(90), 0, 0), 1.15)
    for s in LAMPS[:2]:
        (cx, cy), _, _ = frame(s)
        add_point(stage, (cx, cy, CRN - 1.9), 60.0, (1.0, 0.78, 0.55))
    sun = bpy.data.objects.get("_sun")
    if sun is not None:
        sun.location = (40, -80, 70)
        import pbr_bake
        pbr_bake._look_at(sun, (0, 0, 0))
    H.render_view(cam, (7.0, -46.0, 6.5), (-1.0, 20.0, 4.6), 30, os.path.join(out, "tunnel_from_plaza.png"))
    H.render_view(cam, (-4.5, 9.0, 4.4), (5.0, 45.0, 3.6), 20, os.path.join(out, "tunnel_inside.png"))

    # ---- The Hollow: swap the atlas, hide Crumbton context, show the desert portal on sand
    hollow_mat = tunnel_material("tunnel_hollow", tex_paths["hollow"])
    for g, o in o0.items():
        if o.data.materials and o.data.materials[0].name == "tunnel_crumbton":
            o.data.materials[0] = hollow_mat
    for o in list(stage.objects):
        if o.name.startswith(("_prev_plaza", "_prev_lamp", "_hill", "_txt", "_preview_ground", "_asphalt")):
            o.hide_render = True
    for o in dp0.values():
        o.hide_render = False
    import build_den_settlement as S
    g = MB()
    g.box(-90, -70, -0.4, 90, 120, -0.02, S.SAND, "+z")
    for o in K.build_objects(g, "_prev_sand", stage, DEN_TEX).values():
        o.location.z = 0.12
    world = scene.world
    try:
        sky = next(n for n in world.node_tree.nodes if n.bl_idname == "ShaderNodeTexSky")
        sky.sun_elevation = math.radians(38)
    except StopIteration:
        pass
    if sun is not None:
        sun.data.color = (1.0, 0.88, 0.7)
    H.render_view(cam, (-9.0, -40.0, 7.5), (1.5, 12.0, 6.2), 26, os.path.join(out, "hollow_tunnel_mouth.png"))
    print("  renders written to", out)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    import argparse
    p = argparse.ArgumentParser(description="Build the Hollow Gate tunnel interior + Hollow desert mouth.")
    p.add_argument("--out", default=os.path.join(REPO_OUT, NAME))
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--no-ao", action="store_true")
    args = p.parse_args(argv)
    try:
        import bpy  # noqa: F401
    except ImportError:
        t0 = build_tunnel(0)
        print("dry run (no Blender): tunnel LOD0 %d tris, groups %s" % (t0.tris(), {g: t0.tris(g) for g in t0.g}))
        print("sightline", sightlines(), "trigger", trigger_check() or "ok", "END %.1f" % END)
        return
    failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
