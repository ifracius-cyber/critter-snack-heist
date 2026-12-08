"""HOLLOW GATE driving tunnel insert + approach road (owner 2026-12-07: "Make the hollow a driving tunnel so when
people spawn in they spawn in with their car").

Replaces the flat black wall in the Hollow Gate opening (Crumbton, StaticGeometry.bld_hollow_gate_plaza) with a lit,
drivable art-deco road tunnel, plus an asphalt approach strip laid on the brick plaza in front of the arch.
(Not build_hollow_tunnel.py: that older script builds the dark ~85-stud walking tunnel and is kept as is.)

    blender --background --factory-startup --python build_hollow_tunnel_insert.py -- --out <assets/blender/out>
    python build_hollow_tunnel_insert.py --dry-run      (pure Python: tri counts, sizes, collision/layout JSON)

Flags (after --): --no-previews  --no-export  --no-fail  --bake-samples N (24)  --map-size N (1024)  --approach-map N (512)

Assets (1 Blender unit = 1 stud, Z up; FBX -Z forward / Y up -> Roblox local (x, y, z) = Blender (x, z, -y)):
  hollow_tunnel_insert_v1      pivot = centre of the opening's FRONT plane at road level. Tunnel runs along Roblox
                               local -Z (Blender +Y), front face at z = 0. Two lanes (17 wide kerb to kerb), dashed
                               cream centre line + edge lines, 0.5-high walkways with kerbs, mint dado tiles + cream
                               subway-tile arch (segmental, crown 10.7), mint ribs, 6 deco ceiling lamps. Straight
                               and level for 8 studs (the gate throat is 6 deep), then a 34-radius right bend and a
                               smooth 2.4-stud descent to s = 40; end cap + last ~18 studs fade to a warm glow
                               (baked into the albedo, no black hole). One 1024 PBR set.
  hollow_tunnel_insert_v1_Lens the 6 lamp lenses (no texture: set Material Neon, warm colour, in Studio)
  hollow_tunnel_approach_v1    24 x 40 x 0.1 asphalt strip, pivot = bottom centre of the edge touching the tunnel
                               mouth, extending along Roblox local +Z (Blender -Y). 2 lanes, cream kerbs, walkway
                               bands, edge + dashed centre lines, "ENTER" + arrow on the inbound (right) lane, exit
                               arrow on the outbound lane, chamfered corners and a tapered lip at the far end.
                               One 512 PBR set.

Outputs (<out>):
  hollow_tunnel_insert_v1.blend, hollow_tunnel_insert_v1_report.json (tris, sizes, collision boxes, lamp + spawn
  CFrames, placement)
  fbx/hollow_tunnel_insert_v1/{hollow_tunnel_insert_v1.fbx, _LOD1.fbx, _{Color,Normal,Roughness,Metalness}.png}
  fbx/hollow_tunnel_approach_v1/{hollow_tunnel_approach_v1.fbx, _LOD1.fbx, _{Color,...}.png}
  previews/hollow_tunnel_insert_v1.png (plaza view | inside view)
"""

import json
import math
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

INSERT = "hollow_tunnel_insert_v1"
APPROACH = "hollow_tunnel_approach_v1"
LENS = INSERT + "_Lens"
BUDGET_INSERT = 6000
BUDGET_APPROACH = 1000

# ------------------------------------------------------------------ measured gate opening (Crumbton, read-only)
# mouth_cframe (crumbton_island_Layout tunnels[tunnel_west]) = throat centre at ground, yaw 45; throat 24 wide
# (brick walls |lateral| 12), d -3..+3 deep, frieze/brick ceiling underside world y 11.5, gate paving top 0.62,
# welcome runner 0.65, gold runner lines 0.66, compass star 0.68. Front plane = mouth centre + 3 * facing.
OPENING = {
    "throat_centre_ground_world": [136.1213, 0.5, -339.3051],
    "front_plane_centre_world": [138.2426, 0.5, -337.1838],
    "facing_world": [0.7071, 0.0, 0.7071],
    "walk_in_world": [-0.7071, 0.0, -0.7071],
    "width": 24.0,
    "height_above_paving": 10.88,
    "top_world_y": 11.5,
    "paving_top_world_y": 0.62,
    "throat_depth": 6.0,
}
ROAD_WORLD_Y = 0.72          # approach top = tunnel road level

# ------------------------------------------------------------------ section (studs, section x right, y up)
W = 11.95                    # wall half width (0.05 inside the gate's brick throat)
RD = 8.5                     # road half width (kerb face)
KH = 0.5                     # walkway / kerb height (Crumbton curb height)
KC = 9.0                     # kerb cap edge
DADO = 2.6
RAIL_P, RAIL_H = 0.15, 0.25  # dado cap rail: proud, tall
SPR = 6.0                    # springline
CRN = 10.7                   # crown (throat ceiling is 10.78 above road level)
TOP = 10.78
ARCH_N = 10
R_A = (W ** 2 + (CRN - SPR) ** 2) / (2.0 * (CRN - SPR))
ZC_A = CRN - R_A

# ------------------------------------------------------------------ path
L_TUN = 40.0
S_BEND = 8.0
R_BEND = 34.0
S_DESC = 7.0
DROP = 2.4
RINGS = [0.0, 2.0, 4.0, 6.0, 8.0] + [8.0 + i * (L_TUN - 8.0) / 20.0 for i in range(1, 21)]
RIBS = [0.0, 7.0, 14.0, 21.0, 28.0, 35.0]
RIB_LEN, RIB_IN = 0.7, 0.28
LAMPS = [3.5, 10.5, 17.5, 24.5, 31.5, 38.0]
GLOW_S0 = 20.0
SPAWN_S = [18.0, 26.0, 34.0]


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def theta(s):
    return 0.0 if s <= S_BEND else (s - S_BEND) / R_BEND


def zpath(s):
    return 0.0 if s <= S_DESC else -DROP * smooth((s - S_DESC) / (L_TUN - S_DESC))


def frame(s):
    """Centre point at road level, right vector (horizontal), tangent (unit, includes slope)."""
    th = theta(s)
    if s <= S_BEND:
        px, py = 0.0, s
    else:
        px, py = R_BEND * (1.0 - math.cos(th)), S_BEND + R_BEND * math.sin(th)
    z = zpath(s)
    e = 0.01
    dz = (zpath(s + e) - zpath(max(s - e, 0.0))) / (s + e - max(s - e, 0.0))
    t = (math.sin(th), math.cos(th), dz)
    n = math.sqrt(sum(c * c for c in t))
    return (px, py, z), (math.cos(th), -math.sin(th), 0.0), tuple(c / n for c in t)


def at(s, x, y):
    p, r, _ = frame(s)
    return (p[0] + r[0] * x, p[1] + r[1] * x, p[2] + y)


def glow_of(s):
    return 0.8 * smooth((s - GLOW_S0) / (L_TUN - GLOW_S0))


# ------------------------------------------------------------------ mesh soup with zones + attributes
class Soup:
    def __init__(self, name):
        self.name = name
        self.verts, self.faces, self.zones = [], [], []
        self.attr = {"csh_s": [], "csh_u": [], "csh_glow": []}

    def v(self, p, s=0.0, u=0.0, g=0.0):
        self.verts.append(tuple(p))
        self.attr["csh_s"].append(s)
        self.attr["csh_u"].append(u)
        self.attr["csh_glow"].append(g)
        return len(self.verts) - 1

    def face(self, idx, zone, want=None):
        """want: desired normal; the face is flipped to agree with it."""
        if want is not None:
            n = _normal([self.verts[i] for i in idx])
            if n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0.0:
                idx = list(reversed(idx))
        self.faces.append(tuple(idx))
        self.zones.append(zone)

    @property
    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def bbox(self):
        xs, ys, zs = zip(*self.verts)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _normal(pts):
    nx = ny = nz = 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


def sec_dir(s, d2):
    """2D section direction (x, y) -> 3D at s."""
    _, r, _ = frame(s)
    return (r[0] * d2[0], r[1] * d2[0], d2[1])


# ------------------------------------------------------------------ cross-section polylines
def arch_pts(w=W, spr=SPR, n=ARCH_N, inset=0.0):
    """Right half of the segmental arch from the springline (w, spr) to the crown (0, CRN), optional inward inset."""
    a0 = math.atan2(spr - ZC_A, w)
    out = []
    for i in range(1, n + 1):
        a = a0 + (math.pi / 2 - a0) * i / n
        r = R_A - inset
        out.append((r * math.cos(a), ZC_A + r * math.sin(a)))
    return out


def right_side():
    """Points from the kerb foot (RD, 0) to the crown, with the zone of the segment ending at each point."""
    pts = [((RD, KH), "kerb"), ((KC, KH), "kerb"), ((W, KH), "paver"), ((W, DADO), "tile_mint"),
           ((W - RAIL_P, DADO), "trim_mint"), ((W - RAIL_P, DADO + RAIL_H), "trim_mint"), ((W, DADO + RAIL_H), "trim_mint"),
           ((W, SPR), "tile_cream")]
    pts += [(p, "tile_cream") for p in arch_pts()]
    return pts


def interior_polyline():
    """Closed interior section: road, right side up to the crown, left side down. Walking it, the interior is on the
    left, so each segment's inward normal is the left perpendicular (-dy, dx). Returns [(a, b, zone, u_a, u_b)]."""
    rs = right_side()
    segs = [((-RD, 0.0), (RD, 0.0), "road", -RD, RD)]
    prev, u = (RD, 0.0), 0.0
    right = []
    for p, z in rs:
        l = math.hypot(p[0] - prev[0], p[1] - prev[1])
        flat = abs(p[1] - prev[1]) < 1e-6 and z in ("kerb", "paver")
        ua, ub = (prev[0], p[0]) if flat else (u, u + l)
        right.append((prev, p, z, ua, ub))
        u += l
        prev = p
    segs += right
    for a, b, z, ua, ub in reversed(right):
        segs.append(((-b[0], b[1]), (-a[0], a[1]), z, -ub if z in ("kerb", "paver") and abs(a[1] - b[1]) < 1e-6 else ub,
                     -ua if z in ("kerb", "paver") and abs(a[1] - b[1]) < 1e-6 else ua))
    return segs


# ------------------------------------------------------------------ the insert
def sweep_segments(m, segs, rings, inward=True, glow=True):
    for a, b, zone, ua, ub in segs:
        d = (b[0] - a[0], b[1] - a[1])
        n2 = (-d[1], d[0]) if inward else (d[1], -d[0])
        prev = None
        for s in rings:
            th = theta(s)
            g = glow_of(s) if glow else 0.0
            ia = m.v(at(s, a[0], a[1]), s - a[0] * th, ua, g)
            ib = m.v(at(s, b[0], b[1]), s - b[0] * th, ub, g)
            if prev is not None:
                sm = 0.5 * (s + prev[2])
                m.face([prev[0], prev[1], ib, ia], zone, sec_dir(sm, n2))
            prev = (ia, ib, s)


def build_shell(m):
    segs = interior_polyline()
    sweep_segments(m, segs, RINGS)
    # exterior skin behind the gate throat (hides the shell if the hill does not cover it)
    ext = [(W + 0.4, -0.6), (W + 0.4, SPR)] + [(p[0] * (R_A + 0.4) / R_A, ZC_A + (p[1] - ZC_A) * (R_A + 0.4) / R_A)
                                               for p in arch_pts(n=6)]
    rpts = ext
    lpts = [(-x, y) for x, y in reversed(ext)]
    chain = rpts + lpts[1:]
    esegs = []
    for i in range(len(chain) - 1):
        esegs.append((chain[i], chain[i + 1], "shell_outer", 0.0, 0.0))
    # walking the chain bottom-right -> crown -> bottom-left, the outside is on the right: inward=False
    sweep_segments(m, esegs, [s for s in RINGS if s >= 6.0], inward=False, glow=False)
    return segs


def build_headwall(m):
    """Plaster fill between the arch and the throat's rectangle at the front plane (s = 0), facing the plaza."""
    want = tuple(-c for c in frame(0.0)[2])
    for sgn in (1, -1):
        pts = [(W, SPR)] + arch_pts()
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            a, b = (sgn * a[0], a[1]), (sgn * b[0], b[1])
            q = [m.v(at(0, a[0], a[1])), m.v(at(0, b[0], b[1])), m.v(at(0, b[0], TOP)), m.v(at(0, a[0], TOP))]
            m.face(q, "plaster", want)
        x0, x1 = sgn * W, sgn * 12.0
        m.face([m.v(at(0, x0, -0.12)), m.v(at(0, x1, -0.12)), m.v(at(0, x1, TOP)), m.v(at(0, x0, TOP))], "plaster", want)
        k0, k1 = sgn * RD, sgn * W
        m.face([m.v(at(0, k0, -0.12)), m.v(at(0, k1, -0.12)), m.v(at(0, k1, KH)), m.v(at(0, k0, KH))], "kerb", want)
    m.face([m.v(at(0, -RD, -0.12)), m.v(at(0, RD, -0.12)), m.v(at(0, RD, 0.0)), m.v(at(0, -RD, 0.0))], "kerb", want)


def build_endcap(m, segs):
    s = L_TUN
    want = tuple(-c for c in frame(s)[2])
    c = m.v(at(s, 0.0, 5.0), s, 0.0, 1.0)
    for a, b, zone, _, _ in segs:
        ia = m.v(at(s, a[0], a[1]), s, 0.0, 0.86)
        ib = m.v(at(s, b[0], b[1]), s, 0.0, 0.86)
        m.face([c, ia, ib], "endcap", want)


def offset_poly(pts, d):
    """Offset an open polyline to its left (interior) by d (miter at joints)."""
    out = []
    n = len(pts)
    for i in range(n):
        nrm = [0.0, 0.0]
        for j in (i - 1, i):
            if 0 <= j < n - 1:
                a, b = pts[j], pts[j + 1]
                dx, dy = b[0] - a[0], b[1] - a[1]
                ln = math.hypot(dx, dy)
                nrm[0] += -dy / ln
                nrm[1] += dx / ln
        ln = math.hypot(*nrm)
        nrm = (nrm[0] / ln, nrm[1] / ln)
        out.append((pts[i][0] + nrm[0] * d, pts[i][1] + nrm[1] * d))
    return out


def build_ribs(m):
    rp = [(W, KH), (W, SPR)] + arch_pts()
    lp = [(-x, y) for x, y in reversed(rp)]
    chain = rp + lp[1:]                         # walking: right foot -> crown -> left foot, interior on the left
    inner = offset_poly(chain, RIB_IN)
    inner[0] = (inner[0][0], KH)
    inner[-1] = (inner[-1][0], KH)
    for s0 in RIBS:
        s1 = s0 + RIB_LEN
        tf, tb = frame(s0)[2], frame(s1)[2]
        for i in range(len(chain) - 1):
            a, b, ai, bi = chain[i], chain[i + 1], inner[i], inner[i + 1]
            d = (b[0] - a[0], b[1] - a[1])
            n2 = (-d[1], d[0])
            g0, g1 = glow_of(s0), glow_of(s1)
            m.face([m.v(at(s0, *ai), s0, 0, g0), m.v(at(s0, *bi), s0, 0, g0), m.v(at(s1, *bi), s1, 0, g1),
                    m.v(at(s1, *ai), s1, 0, g1)], "trim_mint", sec_dir(s0, n2))
            m.face([m.v(at(s0, *a), s0, 0, g0), m.v(at(s0, *b), s0, 0, g0), m.v(at(s0, *bi), s0, 0, g0),
                    m.v(at(s0, *ai), s0, 0, g0)], "trim_mint", tuple(-c for c in tf))
            m.face([m.v(at(s1, *a), s1, 0, g1), m.v(at(s1, *b), s1, 0, g1), m.v(at(s1, *bi), s1, 0, g1),
                    m.v(at(s1, *ai), s1, 0, g1)], "trim_mint", tb)
        # gold keystone at the crown
        kc = CRN - RIB_IN
        ks = [(-0.45, kc), (0.45, kc), (0.32, kc - 0.55), (-0.32, kc - 0.55)]
        sm0, sm1 = s0 - 0.06, s1 + 0.06
        g = glow_of(s0)
        _prism_section(m, ks, sm0, sm1, "gold", g)


def _prism_section(m, poly, s0, s1, zone, g):
    """Closed 2D section polygon (CCW in x right / y up) extruded along the path s0..s1, capped."""
    n = len(poly)
    cx = sum(p[0] for p in poly) / n
    cy = sum(p[1] for p in poly) / n
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        mid = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy)
        m.face([m.v(at(s0, *a), s0, 0, g), m.v(at(s0, *b), s0, 0, g), m.v(at(s1, *b), s1, 0, g),
                m.v(at(s1, *a), s1, 0, g)], zone, sec_dir(s0, mid))
    m.face([m.v(at(s0, *p), s0, 0, g) for p in poly], zone, tuple(-c for c in frame(s0)[2]))
    m.face([m.v(at(s1, *p), s1, 0, g) for p in poly], zone, frame(s1)[2])


def strip(m, s0, s1, x0, x1, y, zone, step=1.6):
    n = max(1, int(math.ceil((s1 - s0) / step)))
    prev = None
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        th = theta(s)
        g = glow_of(s)
        ia = m.v(at(s, x0, y), s - x0 * th, x0, g)
        ib = m.v(at(s, x1, y), s - x1 * th, x1, g)
        if prev:
            m.face([prev[0], prev[1], ib, ia], zone, (0, 0, 1))
        prev = (ia, ib)


def build_lines(m):
    y = 0.015
    for sgn in (1, -1):
        x0, x1 = sorted((sgn * (RD - 0.6), sgn * (RD - 0.35)))
        strip(m, 0.0, L_TUN - 0.3, x0, x1, y, "paint")
    s = 1.0
    while s < L_TUN - 2.0:
        strip(m, s, min(s + 3.0, L_TUN - 1.5), -0.15, 0.15, y, "paint", step=1.0)
        s += 6.0


def lamp_frame(s):
    p, r, t = frame(s)
    th = (t[0], t[1], 0.0)
    ln = math.hypot(th[0], th[1])
    th = (th[0] / ln, th[1] / ln, 0.0)
    return p, r, th


def build_lamps(m, lens):
    """Art-deco pendant at the crown: gold ceiling plate, octagonal mint housing, gold band; lens -> Lens object."""
    positions = []
    for s in LAMPS:
        p, r, f = lamp_frame(s)
        g = glow_of(s)
        top = CRN - 0.02

        def P(x, y, z):
            return (p[0] + r[0] * x + f[0] * y, p[1] + r[1] * x + f[1] * y, p[2] + z)

        def ring(rad, z, k=8, rot=math.pi / 8):
            return [P(rad * math.cos(rot + 2 * math.pi * i / k), rad * math.sin(rot + 2 * math.pi * i / k), z)
                    for i in range(k)]

        def band(r0, z0, r1, z1, zone, want_z=None):
            a, b = ring(r0, z0), ring(r1, z1)
            for i in range(8):
                j = (i + 1) % 8
                mid = ((a[i][0] + a[j][0]) / 2 - p[0], (a[i][1] + a[j][1]) / 2 - p[1], 0.0)
                want = mid if want_z is None else (0.0, 0.0, want_z)
                m.face([m.v(a[i], s, 0, g), m.v(a[j], s, 0, g), m.v(b[j], s, 0, g), m.v(b[i], s, 0, g)], zone, want)

        def cap(rad, z, zone, up):
            pts = ring(rad, z)
            m.face([m.v(q, s, 0, g) for q in pts], zone, (0, 0, 1 if up else -1))

        band(0.75, top - 0.08, 0.75, top + 0.06, "gold")              # ceiling plate (sinks into the crown)
        cap(0.75, top - 0.08, "gold", False)
        band(0.58, top - 0.08, 0.5, top - 0.5, "trim_mint")           # housing
        band(0.5, top - 0.5, 0.56, top - 0.5, "gold", want_z=-1.0)  # flat lip, faces down
        band(0.56, top - 0.5, 0.52, top - 0.6, "gold")                # band
        # lens (separate Neon object): shallow octagonal dome under the band
        rim = ring(0.5, top - 0.6)
        tip = P(0.0, 0.0, top - 0.78)
        ti = lens.v(tip)
        idx = [lens.v(q) for q in rim]
        for i in range(8):
            lens.face([idx[i], idx[(i + 1) % 8], ti], "lens", (0, 0, -1))
        positions.append((s, P(0.0, 0.0, top - 0.75)))
    return positions


def build_insert():
    m = Soup(INSERT)
    lens = Soup(LENS)
    segs = build_shell(m)
    build_headwall(m)
    build_endcap(m, segs)
    build_ribs(m)
    build_lines(m)
    lamps = build_lamps(m, lens)
    return m, lens, lamps


# ------------------------------------------------------------------ approach road (Blender -Y = toward the plaza)
AP_LEN, AP_W, AP_T, AP_LIP, AP_CH = 40.0, 12.0, 0.1, 0.06, 4.0


def build_approach():
    m = Soup(APPROACH)
    up = (0, 0, 1)
    yb = -(AP_LEN - AP_CH)
    t = AP_T
    # top: main rectangle + tapered chamfered end
    m.face([m.v((-AP_W, 0, t)), m.v((AP_W, 0, t)), m.v((AP_W, yb, t)), m.v((-AP_W, yb, t))], "asphalt", up)
    m.face([m.v((-AP_W, yb, t)), m.v((AP_W, yb, t)), m.v((AP_W - AP_CH, -AP_LEN, AP_LIP)),
            m.v((-AP_W + AP_CH, -AP_LEN, AP_LIP))], "asphalt", up)
    # sides (no bottom: it lies on the plaza; the mouth edge is hidden by the tunnel)
    outline = [((AP_W, 0, t), (AP_W, yb, t)), ((AP_W, yb, t), (AP_W - AP_CH, -AP_LEN, AP_LIP)),
               ((AP_W - AP_CH, -AP_LEN, AP_LIP), (-AP_W + AP_CH, -AP_LEN, AP_LIP)),
               ((-AP_W + AP_CH, -AP_LEN, AP_LIP), (-AP_W, yb, t)), ((-AP_W, yb, t), (-AP_W, 0, t))]
    for a, b in outline:
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + AP_LEN / 2, 0)
        m.face([m.v(a), m.v(b), m.v((b[0], b[1], 0.0)), m.v((a[0], a[1], 0.0))], "kerb", mid)

    def top_z(y):
        return t if y >= yb else t + (AP_LIP - t) * (yb - y) / AP_CH

    def quad(x0, x1, y0, y1, zone, dz=0.012):
        m.face([m.v((x0, y0, top_z(y0) + dz)), m.v((x1, y0, top_z(y0) + dz)), m.v((x1, y1, top_z(y1) + dz)),
                m.v((x0, y1, top_z(y1) + dz))], zone, up)

    # walkway bands (continue the tunnel walkways) and cream kerbs (bevelled, 0.12 high, mountable)
    for sgn in (1, -1):
        xa, xb = sorted((sgn * (RD + 0.7), sgn * (AP_W - 0.05)))
        quad(xa, xb, 0.0, yb + 0.6, "paver", dz=0.004)
        k = [(RD, 0.0), (RD + 0.12, 0.12), (RD + 0.58, 0.12), (RD + 0.7, 0.0)]
        k = [(sgn * x, z) for x, z in k]
        if sgn < 0:
            k = list(reversed(k))
        y0, y1 = 0.0, yb + 0.6
        for i in range(len(k) - 1):
            (xa_, za), (xb_, zb) = k[i], k[i + 1]
            nx, nz = -(zb - za), (xb_ - xa_)
            m.face([m.v((xa_, y0, t + za)), m.v((xb_, y0, t + zb)), m.v((xb_, y1, t + zb)), m.v((xa_, y1, t + za))],
                   "kerb", (nx * (1 if sgn > 0 else 1), 0, nz))
        m.face([m.v((x, y1, t + z)) for x, z in k], "kerb", (0, -1, 0))
    # lines
    ye = -(AP_LEN - 1.0)
    for sgn in (1, -1):
        x0, x1 = sorted((sgn * (RD - 0.6), sgn * (RD - 0.35)))
        quad(x0, x1, 0.0, yb + 0.4, "paint")
    y = -1.0
    while y - 3.0 > ye:
        quad(-0.15, 0.15, y - 3.0, y, "paint")
        y -= 6.0
    # inbound lane (right, x > 0, driving +Y): "ENTER" then an arrow toward the tunnel
    word_y0, lh, lw, st, gap = -27.5, 3.0, 1.2, 0.3, 0.3
    x = 4.25 - (5 * lw + 4 * gap) / 2.0
    for ch in "ENTER":
        for (u0, v0, u1, v1) in LETTERS[ch]:
            quad(x + u0 * lw, x + u1 * lw, word_y0 + v0 * lh, word_y0 + v1 * lh, "paint")
        for poly in DIAG.get(ch, []):
            pts = [(x + u * lw, word_y0 + v * lh) for u, v in poly]
            m.face([m.v((px, py, top_z(py) + 0.013)) for px, py in pts], "paint", up)
        x += lw + gap
    arrow(m, 4.25, -20.0, 1, top_z)
    arrow(m, -4.25, -14.0, -1, top_z)
    arrow(m, -4.25, -30.0, -1, top_z)
    return m


S_ = 0.25          # letter stroke as a fraction of the letter width (1.2 -> 0.3) / height
LETTERS = {        # (u0, v0, u1, v1) in a 1 x 1 box, v up = toward the tunnel
    "E": [(0, 0, 0.25, 1), (0, 0, 1, 0.1), (0, 0.45, 0.85, 0.55), (0, 0.9, 1, 1)],
    "N": [(0, 0, 0.25, 1), (0.75, 0, 1, 1)],
    "T": [(0, 0.9, 1, 1), (0.375, 0, 0.625, 0.9)],
    "R": [(0, 0, 0.25, 1), (0, 0.9, 0.85, 1), (0, 0.45, 0.85, 0.55), (0.75, 0.55, 1, 0.92)],
}
DIAG = {           # parallelogram strokes, CCW
    "N": [[(0.25, 1.0), (0.0, 1.0), (0.75, 0.0), (1.0, 0.0)][::-1]],
    "R": [[(0.3, 0.45), (0.62, 0.45), (1.0, 0.0), (0.68, 0.0)][::-1]],
}


def arrow(m, cx, y0, direction, top_z):
    """Painted straight-ahead arrow: shaft 0.5 x 4, head 2.2 wide x 1.8, pointing +Y (direction 1) or -Y."""
    d = direction
    sh = [(cx - 0.25, y0), (cx + 0.25, y0), (cx + 0.25, y0 + d * 4.0), (cx - 0.25, y0 + d * 4.0)]
    hd = [(cx - 1.1, y0 + d * 4.0), (cx + 1.1, y0 + d * 4.0), (cx, y0 + d * 5.8)]
    for poly in (sh, hd):
        m.face([m.v((px, py, top_z(py) + 0.012)) for px, py in poly], "paint", (0, 0, 1))


# ------------------------------------------------------------------ collision boxes, lamps, spawns (Roblox local)
def to_rbx(v):
    return (v[0], v[2], -v[1])


def rbx_cframe(pos_b, right_b, up_b, fwd_b):
    p, X, Y, F = to_rbx(pos_b), to_rbx(right_b), to_rbx(up_b), to_rbx(fwd_b)
    Z = tuple(-c for c in F)
    return [round(c, 4) for c in (p[0], p[1], p[2], X[0], Y[0], Z[0], X[1], Y[1], Z[1], X[2], Y[2], Z[2])]


def _norm3(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def collision_boxes():
    """Boxes (Roblox local to the insert pivot) that keep cars and players on the road/walkways inside: walls,
    haunches + ceiling (no climbing over the arch), floor slabs, walkway slabs, end wall. All Anchored, Transparency 1,
    CanCollide true, CanQuery false for the walls."""
    cuts = [0.0, 6.0, 9.0, 13.0, 17.0, 21.0, 25.0, 29.0, 33.0, 37.0, L_TUN]
    boxes = []
    for i in range(len(cuts) - 1):
        s0, s1 = cuts[i], cuts[i + 1]
        p0, p1 = frame(s0)[0], frame(s1)[0]
        mid = tuple((a + b) / 2 for a, b in zip(p0, p1))
        fwd = _norm3(tuple(b - a for a, b in zip(p0, p1)))
        right = _norm3((fwd[1], -fwd[0], 0.0))
        up = _cross(right, fwd)
        ln = math.sqrt(sum((b - a) ** 2 for a, b in zip(p0, p1))) + (1.5 if s1 > S_BEND else 0.5)

        def box(name, ox, oy, sx, sy):
            c = tuple(mid[k] + right[k] * ox + up[k] * oy for k in range(3))
            boxes.append({"name": "%s_%02d" % (name, i), "cframe": rbx_cframe(c, right, up, fwd),
                          "size": [round(sx, 3), round(sy, 3), round(ln, 3)]})

        for sg, side in ((1, "R"), (-1, "L")):
            box("Wall" + side, sg * (W + 1.0), 6.5, 2.0, 15.0)
            box("Walkway" + side, sg * (RD + (W + 2.0 - RD) / 2.0), KH - 1.0, W + 2.0 - RD, 2.0)
            x7 = 7.0
            y7 = ZC_A + math.sqrt(R_A ** 2 - x7 ** 2)
            box("HaunchHi" + side, sg * (x7 + 3.5), y7 + 1.0, 7.0, 2.0)
            x10 = 10.0
            y10 = ZC_A + math.sqrt(R_A ** 2 - x10 ** 2)
            box("HaunchLo" + side, sg * (x10 + 2.0), y10 + 1.0, 4.0, 2.0)
        box("Ceiling", 0.0, CRN + 1.0, 2.0 * W + 4.0, 2.0)
        box("Floor", 0.0, -1.0, 2.0 * W + 4.0, 2.0)
    p, r, t = frame(L_TUN)
    fwd = _norm3((t[0], t[1], 0.0))
    c = tuple(p[k] + fwd[k] * 1.0 + (0, 0, 6.0)[k] for k in range(3))
    boxes.append({"name": "EndWall", "cframe": rbx_cframe(c, r, (0, 0, 1), fwd), "size": [2.0 * W + 4.0, 16.0, 2.0]})
    return boxes


def spawn_slots():
    """Car spawn CFrames (Roblox local, at road level, facing OUT toward the plaza), both lanes."""
    out = []
    for s in SPAWN_S:
        p, r, t = frame(s)
        out_dir = _norm3((-t[0], -t[1], 0.0))
        right = _norm3((out_dir[1], -out_dir[0], 0.0))
        for lane, x in (("out", -4.25), ("in", 4.25)):
            c = at(s, x, 0.0)
            out.append({"s": s, "lane": lane, "cframe": rbx_cframe(c, right, (0, 0, 1), out_dir)})
    return out


# ------------------------------------------------------------------ validation
def report_rows(m, lens, ap):
    rows = []
    for soup, budget in ((m, BUDGET_INSERT), (lens, 200), (ap, BUDGET_APPROACH)):
        lo, hi = soup.bbox()
        size_b = [hi[k] - lo[k] for k in range(3)]
        rows.append({"id": soup.name, "tris": soup.tris, "budget": budget, "ok": soup.tris <= budget,
                     "size_studs_rbx_xyz": [round(size_b[0], 3), round(size_b[2], 3), round(size_b[1], 3)],
                     "bbox_rbx_min": [round(c, 3) for c in to_rbx((lo[0], hi[1], lo[2]))],
                     "bbox_rbx_max": [round(c, 3) for c in to_rbx((hi[0], lo[1], hi[2]))]})
    combined = m.tris + lens.tris
    rows[0]["insert_plus_lens_tris"] = combined
    rows[0]["ok"] = combined <= BUDGET_INSERT
    return rows


def layout(lamps):
    return {
        "opening_measured": OPENING,
        "placement": {
            "insert_pivot_world_cframe": "CFrame.new(138.2426, %.2f, -337.1838) * CFrame.Angles(0, math.rad(45), 0)"
                                         % ROAD_WORLD_Y,
            "approach_pivot_world_cframe": "CFrame.new(138.2426, 0.62, -337.1838) * CFrame.Angles(0, math.rad(45), 0)",
            "note": "Insert pivot = front-plane centre at road level (local -Z = into the hill). Approach pivot = "
                    "bottom of its mouth edge on the gate paving (0.62), top 0.72 = tunnel road level, extends local +Z.",
        },
        "lamps_local": [{"s": s, "position": [round(c, 3) for c in to_rbx(p)],
                         "pointlight": {"Color": [255, 214, 150], "Brightness": 1.6, "Range": 16, "Shadows": False}}
                        for s, p in lamps],
        "end_glow_light_local": [round(c, 3) for c in to_rbx(at(L_TUN - 2.0, 0.0, 5.0))],
        "car_spawns_local": spawn_slots(),
        "collision_boxes_local": collision_boxes(),
        "path": {"length": L_TUN, "straight_level_until": S_BEND, "bend_radius": R_BEND,
                 "bend_deg": round(math.degrees(theta(L_TUN)), 1), "drop": DROP,
                 "max_grade_pct": round(100 * DROP * 1.5 / (L_TUN - S_DESC), 1),
                 "end_centre_local": [round(c, 3) for c in to_rbx(frame(L_TUN)[0])]},
        "section": {"wall_half_width": W, "road_half_width": RD, "walkway_height": KH, "springline": SPR, "crown": CRN,
                    "lanes": 2, "lane_width": RD},
    }


def print_rows(rows, title):
    print("")
    print("=" * 90)
    print(title)
    print("-" * 90)
    failed = []
    for r in rows:
        print("%-30s %6d tris (budget %d)  size %s  %s" % (r["id"], r["tris"], r["budget"], r["size_studs_rbx_xyz"],
                                                          "OK" if r["ok"] else "FAIL"))
        if not r["ok"]:
            failed.append(r["id"])
    print("=" * 90, flush=True)
    return failed


# ------------------------------------------------------------------ Blender: materials
MATS = {
    # zone: kind, base, var, accent (grout / specks), roughness, metal, coords
    "tile_cream":  ("tile", "#F1E6CC", "#E2D2B0", "#B7AB94", 0.42, 0.0),
    "tile_mint":   ("tile", "#55C7B6", "#45B3A2", "#E6DECA", 0.38, 0.0),
    "trim_mint":   ("enamel", "#3FBFAE", "#36A897", None, 0.36, 0.0),
    "gold":        ("enamel", "#E8B64A", "#C9962E", None, 0.30, 1.0),
    "plaster":     ("noise", "#F4EBD6", "#E6DAC0", None, 0.80, 0.0),
    "endcap":      ("noise", "#F4EBD6", "#E6DAC0", None, 0.80, 0.0),
    "kerb":        ("noise", "#D8D0BE", "#BFB6A2", None, 0.82, 0.0),
    "paver":       ("paver", "#CFC5B3", "#BDB29E", "#9E9482", 0.84, 0.0),
    "asphalt":     ("asphalt", "#3E434D", "#4A505B", "#7E848E", 0.88, 0.0),
    "road":        ("asphalt", "#3E434D", "#4A505B", "#7E848E", 0.88, 0.0),
    "paint":       ("paint", "#EFE6CC", "#E2D8BC", "#4E5460", 0.60, 0.0),
    "shell_outer": ("noise", "#9A958C", "#85807A", None, 0.90, 0.0),
}
GLOW_AMBER, GLOW_HOT = "#FFD58C", "#FFF3DA"


def make_material(zone, obj_coords):
    import bpy as _bpy
    import palette
    G, lin, node_out = palette._G, palette._lin, palette.node_out
    kind, base, var, acc, rough, metal = MATS[zone]
    name = "HT_%s%s" % (zone, "_obj" if obj_coords else "")
    mat = _bpy.data.materials.get(name)
    if mat:
        return mat
    mat = _bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    g = G(nt)
    out = g.new("ShaderNodeOutputMaterial")
    out.name = "CSH_OUT"
    bsdf = g.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "CSH_BSDF"
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def attr(nm):
        a = g.new("ShaderNodeAttribute")
        a.attribute_name = nm
        try:
            a.attribute_type = "GEOMETRY"
        except (AttributeError, TypeError):
            pass
        return a.outputs["Fac"]

    obj_vec = g.new("ShaderNodeTexCoord").outputs["Object"]
    if obj_coords:
        sv = obj_vec
    else:
        comb = g.new("ShaderNodeCombineXYZ")
        nt.links.new(attr("csh_s"), comb.inputs["X"])
        nt.links.new(attr("csh_u"), comb.inputs["Y"])
        sv = comb.outputs["Vector"]

    fine = g.tex("noise", obj_vec, 9.0, detail=8.0)
    macro = g.tex("noise", obj_vec, 0.35, detail=3.0)
    height = g.math("MULTIPLY", fine, 0.25)
    rgh = g.math("MULTIPLY_ADD", fine, 0.12, rough - 0.06)
    rgh = g.math("MULTIPLY_ADD", macro, 0.1, rgh)
    rgh = g.math("SUBTRACT", rgh, 0.05)

    if kind in ("tile", "paver"):
        br = g.new("ShaderNodeTexBrick")
        try:
            br.offset = 0.5
            br.offset_frequency = 2
        except AttributeError:
            pass
        nt.links.new(sv, br.inputs["Vector"])
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Color1"].default_value = lin(base)
        br.inputs["Color2"].default_value = lin(var)
        br.inputs["Mortar"].default_value = lin(acc)
        br.inputs["Mortar Size"].default_value = 0.07 if kind == "tile" else 0.06
        if "Mortar Smooth" in br.inputs:
            br.inputs["Mortar Smooth"].default_value = 0.3
        br.inputs["Brick Width"].default_value = 2.0
        br.inputs["Row Height"].default_value = 1.0 if kind == "tile" else 2.0
        if "Bias" in br.inputs:
            br.inputs["Bias"].default_value = 0.0
        color = br.outputs["Color"]
        height = g.math("MULTIPLY_ADD", br.outputs["Fac"], -1.0, height)
        rgh = g.math("MULTIPLY_ADD", br.outputs["Fac"], 0.35, rgh)       # matte grout, glossy glaze
        mott = g.maprange(macro, 0.3, 0.7, 0.92, 1.05)
        color = g.mix("MULTIPLY", 1.0, color, mott)
    else:
        main = g.tex("noise", obj_vec, 2.5 if kind != "asphalt" else 14.0, detail=6.0)
        ramp = g.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.3
        ramp.color_ramp.elements[0].color = lin(var)
        ramp.color_ramp.elements[1].position = 0.7
        ramp.color_ramp.elements[1].color = lin(base)
        nt.links.new(main, ramp.inputs["Fac"])
        color = ramp
        mott = g.maprange(macro, 0.3, 0.7, 0.9, 1.06)
        color = g.mix("MULTIPLY", 1.0, color, mott)
        height = g.math("MULTIPLY_ADD", main, 0.3, height)
        if kind == "asphalt":          # aggregate specks + dark tar patches
            vor = g.tex("voronoi", obj_vec, 22.0)
            spk = g.maprange(vor, 0.0, 0.1, 1.0, 0.0)
            color = g.mix("MIX", g.math("MULTIPLY", spk, 0.45), color, lin(acc))
            height = g.math("MULTIPLY_ADD", spk, 0.5, height)
            tar = g.maprange(g.tex("noise", obj_vec, 0.6, detail=2.0), 0.55, 0.7, 0.0, 1.0)
            color = g.mix("MIX", g.math("MULTIPLY", tar, 0.5), color, lin("#30343B"))
            rgh = g.math("MULTIPLY_ADD", tar, -0.15, rgh)
        elif kind == "paint":          # worn paint: asphalt shows through in specks
            wear = g.maprange(g.tex("noise", obj_vec, 5.0, detail=6.0), 0.6, 0.72, 0.0, 1.0)
            color = g.mix("MIX", g.math("MULTIPLY", wear, 0.55), color, lin(acc))
            height = g.math("MULTIPLY_ADD", wear, -0.4, height)
        elif kind == "enamel":         # chipped enamel / brushed gold
            chips = g.maprange(g.tex("voronoi", obj_vec, 7.0), 0.0, 0.07, 0.35, 0.0)
            color = g.mix("MIX", chips, color, lin("#F7F1E2" if metal < 0.5 else "#FFE6A0"))
    # edge wear from curvature (Bevel normal vs geometric normal)
    bev = g.new("ShaderNodeBevel", samples=8)
    bev.name = "CSH_BEVEL"
    geo = g.new("ShaderNodeNewGeometry")
    dot = g.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    nt.links.new(bev.outputs["Normal"], dot.inputs[0])
    nt.links.new(geo.outputs["Normal"], dot.inputs[1])
    edge = g.maprange(node_out(dot), 0.995, 0.93, 0.0, 1.0)
    color = g.mix("SCREEN", g.math("MULTIPLY", edge, 0.25), color, (0.42, 0.38, 0.32, 1.0))
    # baked contact AO (this object only)
    ao = g.new("ShaderNodeAmbientOcclusion", only_local=True, samples=16)
    ao.name = "CSH_AO"
    cav = g.maprange(ao.outputs["AO"], 0.0, 1.0, 0.55, 1.0)
    color = g.mix("MULTIPLY", 1.0, color, cav)
    # warm end-of-tunnel glow (vertex attribute 0..1), applied after AO so the end never goes dark
    gl = attr("csh_glow")
    color = g.mix("MIX", g.maprange(gl, 0.0, 0.8, 0.0, 0.92), color, lin(GLOW_AMBER))
    color = g.mix("MIX", g.maprange(gl, 0.8, 1.0, 0.0, 1.0), color, lin(GLOW_HOT), name="CSH_COLOR")
    nt.links.new(node_out(color), bsdf.inputs["Base Color"])
    rgh = g.math("MAXIMUM", rgh, 0.2 if metal > 0.5 else 0.05, clamp=True, name="CSH_ROUGH")
    nt.links.new(node_out(rgh), bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = metal
    bump = g.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    if "Distance" in bump.inputs:
        bump.inputs["Distance"].default_value = 0.02
    nt.links.new(node_out(height), bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = lin(base)
    return mat


def make_object(soup, coll, obj_coords=False, lens=False):
    import bpy as _bpy
    me = _bpy.data.meshes.new(soup.name)
    me.from_pydata(soup.verts, [], soup.faces)
    zones = []
    for z in soup.zones:
        if z not in zones:
            zones.append(z)
    me.polygons.foreach_set("material_index", [zones.index(z) for z in soup.zones])
    for nm, vals in soup.attr.items():
        a = me.attributes.new(nm, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)
    me.validate(clean_customdata=False)
    me.update()
    for z in zones:
        if lens:
            mat = _bpy.data.materials.new(LENS + "_mat")
            mat.use_nodes = True
            b = mat.node_tree.nodes.get("Principled BSDF")
            b.inputs["Base Color"].default_value = (1.0, 0.78, 0.45, 1.0)
            for k in ("Emission Color", "Emission"):
                if k in b.inputs:
                    b.inputs[k].default_value = (1.0, 0.78, 0.45, 1.0)
            if "Emission Strength" in b.inputs:
                b.inputs["Emission Strength"].default_value = 6.0
            me.materials.append(mat)
        else:
            me.materials.append(make_material(z, obj_coords))
    obj = _bpy.data.objects.new(soup.name, me)
    coll.objects.link(obj)
    return obj


def triangulate_keep(obj):
    """Triangulate without the volume-based re-orientation (the tunnel is an open, inward-facing surface)."""
    import bmesh
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    me.update()


def make_lod(obj, ratio):
    import pbr_bake
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = obj.name + "_LOD1"
    lod.data.name = obj.name + "_LOD1"
    for coll in obj.users_collection:
        coll.objects.link(lod)
    mod = lod.modifiers.new("Decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    try:
        mod.use_collapse_triangulate = True
    except AttributeError:
        pass
    pbr_bake.apply_modifiers(lod)
    triangulate_keep(lod)
    pbr_bake.shade(lod, sharp_deg=30.0)
    return lod


def bake_asset(obj, size, folder, samples):
    import pbr_bake
    triangulate_keep(obj)
    pbr_bake.shade(obj, sharp_deg=30.0)
    import bpy as _bpy
    _bpy.context.view_layer.update()
    pbr_bake.smart_uv(obj, margin=0.004)
    paths = pbr_bake.bake_maps(obj, size, folder, samples=samples)
    mat = pbr_bake.final_material(obj.name, paths)
    pbr_bake.use_single_material(obj, mat)
    return paths


# ------------------------------------------------------------------ preview
def _flat_mat(name, rgb, rough=0.8, emit=0.0):
    import bpy as _bpy
    mat = _bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = rgb + (1.0,)
    b.inputs["Roughness"].default_value = rough
    if emit:
        for k in ("Emission Color", "Emission"):
            if k in b.inputs:
                b.inputs[k].default_value = rgb + (1.0,)
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = emit
    return mat


def _box_obj(name, lo, hi, mat, coll):
    import bpy as _bpy
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]
    me = _bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    o = _bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def render_preview(path, lamps):
    """Two views side by side: from the plaza (approach end) into the tunnel, and inside looking deeper. A mock gate
    (cream pylons + frieze), brick plaza and a green hill frame the opening; point lights at the 6 lamps."""
    import bpy as _bpy
    import numpy as np
    import pbr_bake
    scene = _bpy.context.scene
    engine = pbr_bake.set_engine(prefer_eevee=True)
    if engine == "CYCLES":
        scene.cycles.samples = 64
    else:
        try:
            scene.eevee.taa_render_samples = 48
        except AttributeError:
            pass
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o.name.endswith("_LOD1")
    stage = _bpy.data.collections.new("_preview_stage")
    scene.collection.children.link(stage)
    cream, mint = _flat_mat("_cream", (0.86, 0.8, 0.68)), _flat_mat("_mint", (0.1, 0.6, 0.5))
    brick = _flat_mat("_brick", (0.42, 0.1, 0.07))
    hill = _flat_mat("_hill", (0.08, 0.25, 0.06), 0.95)
    off = -0.1                                           # plaza paving top relative to road level (0.62 vs 0.72)
    _box_obj("_plaza", (-60, -80, off - 1.0), (60, 0.0, off), brick, stage)
    for sg in (1, -1):
        _box_obj("_pylon%d" % sg, (min(sg * 12, sg * 20), -0.6, off), (max(sg * 12, sg * 20), 6.0, 21.0), cream, stage)
        _box_obj("_mintst%d" % sg, (min(sg * 13, sg * 19), -0.7, 2.5), (max(sg * 13, sg * 19), -0.6, 17.0), mint, stage)
    _box_obj("_frieze", (-12, -0.5, TOP), (12, 6.0, 19.0), cream, stage)
    _box_obj("_hill", (-80, 6.0, -8.0), (80, 90.0, 30.0), hill, stage)
    # cut-out: the hill block must not cover the tunnel interior -> boolean difference with a tunnel-ish box path
    _bpy.data.objects["_hill"].hide_render = True       # the roof slab below is enough to shade the bore
    _bpy.data.objects[APPROACH].location.z = off        # approach lies on the paving (top = road level)
    world = scene.world or _bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.55, 0.7, 0.9, 1.0)
    bg.inputs["Strength"].default_value = 0.6
    sun = _bpy.data.objects.new("_sun", _bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(200))
    stage.objects.link(sun)
    for i, (s, p) in enumerate(lamps):
        ld = _bpy.data.lights.new("_lamp%d" % i, "POINT")
        ld.energy = 450.0
        ld.color = (1.0, 0.82, 0.58)
        ld.shadow_soft_size = 0.4
        lo = _bpy.data.objects.new("_lamp%d" % i, ld)
        lo.location = (p[0], p[1], p[2] - 0.4)
        stage.objects.link(lo)
    ld = _bpy.data.lights.new("_endglow", "POINT")
    ld.energy = 1200.0
    ld.color = (1.0, 0.8, 0.5)
    lo = _bpy.data.objects.new("_endglow", ld)
    lo.location = at(L_TUN - 3.0, 0.0, 5.0)
    stage.objects.link(lo)
    # outer hill cover: a big inverted shell is overkill; a roof slab + side blocks hide the sky above the tunnel
    _box_obj("_roof", (-40, 6.0, CRN + 0.6), (60, 70, 30), hill, stage)
    cam = _bpy.data.objects.new("_cam", _bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 960, 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    shots = []
    views = [((3.0, -34.0, 4.5), (0.5, 8.0, 4.0), 30.0), ((-3.5, 5.0, 3.2), at(30.0, 0.0, 3.5), 22.0)]
    for k, (loc, tgt, lens_mm) in enumerate(views):
        cam.location = loc
        cam.data.lens = lens_mm
        pbr_bake._look_at(cam, tgt)
        p = path.replace(".png", "_%d.png" % k)
        scene.render.filepath = p
        _bpy.ops.render.render(write_still=True)
        shots.append(p)
    imgs = []
    for p in shots:
        img = _bpy.data.images.load(p, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        imgs.append(px.reshape(h, w, 4))
        _bpy.data.images.remove(img)
    sheet = np.concatenate(imgs, axis=1)
    out = _bpy.data.images.new("_sheet", width=sheet.shape[1], height=sheet.shape[0], alpha=False)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    for p in shots:
        os.remove(p)
    return path


# ------------------------------------------------------------------ run
def run_blender(args):
    import bpy as _bpy
    import pbr_bake
    import build_pickup_props as PP
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    pbr_bake.clear_scene()
    scene = _bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    t0 = time.time()
    m, lens, lamps = build_insert()
    ap = build_approach()
    rows = report_rows(m, lens, ap)

    c_in = _bpy.data.collections.new(INSERT)
    c_ap = _bpy.data.collections.new(APPROACH)
    scene.collection.children.link(c_in)
    scene.collection.children.link(c_ap)
    o_in = make_object(m, c_in)
    o_lens = make_object(lens, c_in, lens=True)
    o_ap = make_object(ap, c_ap, obj_coords=True)
    triangulate_keep(o_lens)
    pbr_bake.shade(o_lens, sharp_deg=60.0)

    p_in = bake_asset(o_in, args.map_size, os.path.join(out, "fbx", INSERT), args.bake_samples)
    p_ap = bake_asset(o_ap, args.approach_map, os.path.join(out, "fbx", APPROACH), args.bake_samples)
    rows[0]["lod1_tris"] = pbr_bake.tri_count(make_lod(o_in, 0.55))
    rows[2]["lod1_tris"] = pbr_bake.tri_count(make_lod(o_ap, 0.7))
    rows[0]["blender_tris"] = pbr_bake.tri_count(o_in)
    rows[1]["blender_tris"] = pbr_bake.tri_count(o_lens)
    rows[2]["blender_tris"] = pbr_bake.tri_count(o_ap)
    failed = print_rows(rows, "Hollow tunnel insert + approach (Blender %s, %.0fs)" % (_bpy.app.version_string,
                                                                                         time.time() - t0))
    blend = os.path.join(out, INSERT + ".blend")
    try:
        _bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    _bpy.ops.wm.save_as_mainfile(filepath=blend, check_existing=False)
    exported = [] if args.no_export else PP._export_assets([INSERT, APPROACH], out)
    preview = None
    if not args.no_previews:
        preview = render_preview(os.path.join(out, "previews", INSERT + ".png"), lamps)
        print("saved preview: %s" % preview, flush=True)
    rep = {"blender": _bpy.app.version_string, "assets": rows,
           "maps": {INSERT: {k: os.path.relpath(v, out).replace("\\", "/") for k, v in p_in.items()},
                    APPROACH: {k: os.path.relpath(v, out).replace("\\", "/") for k, v in p_ap.items()}},
           "fbx": [os.path.relpath(p, out).replace("\\", "/") for p in exported],
           "preview": os.path.relpath(preview, out).replace("\\", "/") if preview else None,
           "layout": layout(lamps)}
    with open(os.path.join(out, INSERT + "_report.json"), "w") as fh:
        json.dump(rep, fh, indent=1)
    print("saved: %s" % os.path.join(out, INSERT + "_report.json"), flush=True)
    return failed


def run_dry(args):
    m, lens, lamps = build_insert()
    ap = build_approach()
    rows = report_rows(m, lens, ap)
    failed = print_rows(rows, "Hollow tunnel insert + approach (dry run)")
    lay = layout(lamps)
    print("bend %.1f deg, end centre local %s, %d collision boxes, %d spawns" % (
        lay["path"]["bend_deg"], lay["path"]["end_centre_local"], len(lay["collision_boxes_local"]),
        len(lay["car_spawns_local"])))
    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, INSERT + "_dry_layout.json"), "w") as fh:
            json.dump({"assets": rows, "layout": lay}, fh, indent=1)
    return failed


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the Hollow Gate driving tunnel insert + approach road.")
    p.add_argument("--out")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--bake-samples", type=int, default=24)
    p.add_argument("--map-size", type=int, default=1024)
    p.add_argument("--approach-map", type=int, default=512)
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else (sys.argv[1:] if not IN_BLENDER else [])
    args = _parse(argv)
    if args.dry_run or not IN_BLENDER:
        failed = run_dry(args)
    else:
        if not args.out:
            print("error: --out <dir> is required (pass it after '--')")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
