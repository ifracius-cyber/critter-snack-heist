"""Critter Snack Heist: CAR "Shellby" v1 (starter ride ride_tortoise, "Shellby the Wheelbarrow Tortoise").

Owner: "Make the hollow a driving tunnel so when people spawn in they spawn in with their car. The whole
transportation point is to have a car."  This is the starter car every player spawns with.

Look: a small rounded open-top go-kart whose body is a domed tortoise shell. Puffy mint hex scutes over cream
grooves, a teal marginal band at the shell rim, cream rubber cockpit lip, tan leather seat + steering wheel, a
little sage-green tortoise head peeking out of the front of the shell as the hood ornament (cute eyes + smile),
two round warm headlights on the front bumper, a wooden cargo tray (the "saddlebag" for loot) at the back with
two coral tail reflectors, and 4 chunky charcoal tyres with cream rims and mint hubcaps. Kid-safe, original.

Pipeline (same as build_tree_grate.py): pure-Python mesh soup with palette zones -> procedural layered materials
(palette.ensure_pbr_material) -> Smart UV over the WHOLE car (one shared atlas) -> Cycles bake of
Color / Normal / Roughness / Metalness (pbr_bake.bake_maps) -> one car_shellby_v1_PBR material -> split into
5 objects (Body, Wheel_FL, Wheel_FR, Wheel_RL, Wheel_RR) by a per-face part id -> LOD1 per part -> one FBX.

    blender --background --factory-startup --python build_car_shellby.py -- --out <assets/blender/out>
    python build_car_shellby.py --dry-run          (pure-Python raw tri count / sizes / points; writes nothing)

Flags (after --): --no-previews  --no-export  --no-fail  --bake-samples N (default 32)  --map-size N (default 1024)

Outputs (<out> = assets/blender/out):
    <out>/car_shellby_v1.blend                         collection car_shellby_v1: 5 LOD0 parts + 5 *_LOD1 parts
    <out>/car_shellby_v1_report.json                   tris per part, LOD1 tris, sizes, pivots, seat/cargo points
    <out>/fbx/car_shellby_v1/car_shellby_v1.fbx        5 MeshParts (LOD0) in place, object origins = pivots
    <out>/fbx/car_shellby_v1/car_shellby_v1_LOD1.fbx   same 5 parts decimated (~50%)
    <out>/fbx/car_shellby_v1/car_shellby_v1_{Color,Normal,Roughness,Metalness}.png   shared by all 5 parts
    <out>/previews/car_shellby_v1.png                  3/4 front view with a stand-in seated critter
    <out>/previews/car_shellby_v1_rear.png             3/4 rear view (cargo tray)

Conventions: 1 Blender unit = 1 stud, Z up, identity rotation/scale, outward normals, triangulated, one material.
Front = Blender +Y = Roblox -Z (export axis_forward -Z, axis_up Y: a Blender point (x, y, z) is Roblox (x, z, -y)).
Model pivot = ground-contact centre (bottom of the tyres at z = 0, x = 0, y = 0).
Body origin = model pivot. Wheel_* origin = axle centre; each wheel spins about its local X (the axle).
Left = -X (Roblox RightVector +X when LookVector is -Z).
"""

import json
import math
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import palette  # noqa: E402
import build_prop_kit as P  # noqa: E402  (Mesh + primitives)
import build_pickup_props as PP  # noqa: E402  (rbox / torus helpers)

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

P.REALISTIC = True
P.SEG_MULT = 1.0

ASSET_ID = "car_shellby_v1"
TRI_BUDGET = 4000          # brief: <= 4k LOD0, whole car
LOD1_RATIO = 0.5
PARTS = ("Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")

# --------------------------------------------------------------- dimensions (studs, Blender frame)
WHEEL_R = 0.80             # tyre radius (axle height)
WHEEL_X = 2.15             # axle centre |x| (tyre spans ~1.84 .. 2.53)
WHEEL_Y = 2.35             # axle |y| (front +, rear -)
SH_A, SH_B, SH_Y0, SH_P = 1.85, 3.0, 0.5, 2.6    # shell outline superellipse: half width, half length, centre y
SH_ZB, SH_H = 1.05, 2.45   # shell rim height, dome rise (top ~3.5)
SH_T = 0.16                # shell thickness
CK_C = (0.0, -0.5)         # cockpit opening centre
CK_HX, CK_HY = 1.15, 1.35  # cockpit opening half sizes
SEAT_TOP = 1.30
SEAT_Y = -0.85
TRAY_Y, TRAY_FLOOR_TOP = -3.05, 1.19
HEAD_C = (0.0, 3.20, 2.02)
HEAD_R = (0.48, 0.48, 0.42)
SCUTE_R = 0.36

SEAT_POINT = (0.0, SEAT_Y, SEAT_TOP + 0.02)          # driver's hips (Blender)
CARGO_POINT = (0.0, TRAY_Y, TRAY_FLOOR_TOP)           # tray floor centre (Blender)
PIVOTS = {
    "Body": (0.0, 0.0, 0.0),
    "Wheel_FL": (-WHEEL_X, WHEEL_Y, WHEEL_R),
    "Wheel_FR": (WHEEL_X, WHEEL_Y, WHEEL_R),
    "Wheel_RL": (-WHEEL_X, -WHEEL_Y, WHEEL_R),
    "Wheel_RR": (WHEEL_X, -WHEEL_Y, WHEEL_R),
}

# --------------------------------------------------------------- palette zones (runtime only; palette.py untouched)
EXTRA_PBR = {
    "car_shell_mint":  ("#7AD6B4", "#58B896", 0.34, 0.0, "noise", 7, 0.06),    # puffy scutes (painted gloss)
    "car_shell_teal":  ("#2F9E93", "#23807A", 0.38, 0.0, "noise", 8, 0.06),    # marginal band at the rim
    "car_shell_cream": ("#F2E3BE", "#DCC89E", 0.48, 0.0, "noise", 10, 0.10),   # grooves between scutes
    "car_shell_inner": ("#3C6B62", "#2E5650", 0.62, 0.0, "noise", 10, 0.10),   # underside / cockpit inside
    "car_trim_cream":  ("#EFE0BC", "#D8C49A", 0.62, 0.0, "noise", 18, 0.18),   # rubber lip, bumpers, rims
    "car_rubber":      ("#3B3C42", "#2B2C31", 0.86, 0.0, "noise", 26, 0.40),   # tyres (charcoal, not black)
    "car_chassis":     ("#4E6461", "#3E504E", 0.50, 0.0, "noise", 12, 0.10),   # kart frame, dash
    "car_seat":        ("#C98E5A", "#A8703F", 0.52, 0.0, "noise", 14, 0.16),   # tan leather
    "car_skin":        ("#A3C46C", "#7FA352", 0.50, 0.0, "voronoi", 16, 0.30), # tortoise skin (scaly)
    "car_lens":        ("#FFE9A0", "#F7D774", 0.08, 0.0, "smooth", 4, 0.00),   # warm headlight glass
    "car_chrome":      ("#C9D2DA", "#9FAAB4", 0.22, 1.0, "noise", 20, 0.03),   # light housings, nuts
    "car_tail":        ("#F2684E", "#D24E38", 0.18, 0.0, "smooth", 6, 0.01),   # coral tail reflectors
    "car_wood":        ("#B07A44", "#875A30", 0.58, 0.0, "wave", 5, 0.22),     # cargo tray planks
}
EXTRA_FEATURES = {
    "car_shell_mint":  [("smudge", 4, "#9AE6C8", 0, -0.06, 0.35), ("specks", 40, "#4FA586", -1, 0.06, 0.12)],
    "car_shell_teal":  [("smudge", 4, "#3FB2A6", 0, -0.06, 0.35), ("specks", 50, "#1E6E66", -1, 0.08, 0.15)],
    "car_shell_cream": [("streaks", 14, "#FFF4DA", 1, 0.05, 0.30), ("specks", 50, "#BFA97E", -1, 0.10, 0.20)],
    "car_shell_inner": [("specks", 40, "#2A4A44", -1, 0.10, 0.20)],
    "car_trim_cream":  [("specks", 60, "#BFAE88", -1, 0.10, 0.25)],
    "car_rubber":      [("pores", 60, "#232428", -1, 0.05, 0.35), ("smudge", 4, "#55565C", 0, 0.08, 0.30)],
    "car_chassis":     [("smudge", 4, "#5E7673", 0, -0.08, 0.35), ("specks", 55, "#33433F", -1, 0.08, 0.15)],
    "car_seat":        [("streaks", 22, "#E0AA78", 1, 0.05, 0.35), ("pores", 70, "#8A5A30", -1, 0.05, 0.25)],
    "car_skin":        [("spots", 6, "#C3DC8A", 1, 0.0, 0.35), ("specks", 50, "#6A8C40", -1, 0.05, 0.25)],
    "car_chrome":      list(getattr(palette, "_METAL_FEATURES", [])),
    "car_wood":        [("streaks", 6, "#D8A066", 1, 0.10, 0.40), ("spots", 1.6, "#6A4422", -1, 0.05, 0.45)],
}


def register_zones():
    for name, rec in EXTRA_PBR.items():
        if name not in palette.INDEX:
            palette.COLORS.append((name, rec[0]))
            palette.INDEX[name] = len(palette.COLORS) - 1
        palette.PBR[name] = rec
    palette.FEATURES.update(EXTRA_FEATURES)


register_zones()


# =============================================================== shell math

def shell_rho(x, y):
    """Superellipse 'radius' of the shell outline: 0 at the centre, 1 on the rim."""
    return ((abs(x) / SH_A) ** SH_P + (abs(y - SH_Y0) / SH_B) ** SH_P) ** (1.0 / SH_P)


def shell_z(x, y):
    r = min(shell_rho(x, y), 1.0)
    return SH_ZB + SH_H * max(1.0 - r * r, 0.0) ** 0.6


def _hole_r(th):
    c, s = math.cos(th), math.sin(th)
    return 1.0 / math.sqrt((c / CK_HX) ** 2 + (s / CK_HY) ** 2)


def _rim_r(th):
    c, s = math.cos(th), math.sin(th)
    lo, hi = _hole_r(th), 8.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if shell_rho(CK_C[0] + mid * c, CK_C[1] + mid * s) < 1.0:
            lo = mid
        else:
            hi = mid
    return lo


def shell_point(th, t, dz):
    h, R = _hole_r(th), _rim_r(th)
    s = h + t * (R - h)
    x, y = CK_C[0] + s * math.cos(th), CK_C[1] + s * math.sin(th)
    return (x, y, shell_z(x, y) + dz)


def build_shell_surface(n=24):
    """Domed shell with a cockpit opening: an annulus swept from the cockpit lip (t=0) to the rim (t=1), with
    thickness (outer surface -> rim lip -> inner surface -> rounded cockpit lip). Closed torus topology."""
    rim_t = (0.0, 0.10, 0.24, 0.40, 0.56, 0.71, 0.83, 0.92, 0.975, 1.0)
    prof = [(t, 0.0) for t in rim_t]                                   # outer: lip -> rim
    prof += [(1.0, -SH_T * 0.6)]                                        # rim edge
    prof += [(t, -SH_T) for t in (0.97, 0.80, 0.50, 0.20, 0.0)]          # inner: rim -> lip
    prof += [(-0.035, -SH_T * 0.7), (-0.03, -0.03)]                     # rounded cockpit lip
    count = len(prof)

    def band_color(b):
        t0, dz0 = prof[b]
        t1, dz1 = prof[(b + 1) % count]
        if dz0 < -1e-6 and dz1 < -1e-6 and t0 >= 0.0 and t1 >= 0.0 and b < count - 3:
            return "car_shell_inner"
        if t0 < 0.0 or t1 < 0.0 or (b == 0):
            return "car_trim_cream"
        if b >= len(rim_t) - 4:
            return "car_shell_teal"
        return "car_shell_cream"

    verts, rings = [], []
    for t, dz in prof:
        ring = []
        for k in range(n):
            th = 2.0 * math.pi * k / n + math.pi / n
            ring.append(len(verts))
            verts.append(shell_point(th, t, dz))
        rings.append(ring)
    faces, cols = [], []
    for b in range(count):
        a_r, b_r = rings[b], rings[(b + 1) % count]
        for k in range(n):
            k1 = (k + 1) % n
            faces.append((a_r[k], a_r[k1], b_r[k1], b_r[k]))
            cols.append(band_color(b))
    return verts, faces, cols


def hex_plate(cx, cy, r, color):
    """Puffy hexagonal scute draped on the shell (flat sides toward the grid neighbours). Tris = 18."""
    rings_spec = [(1.0, -0.04), (0.88, 0.065)]
    verts, rings = [], []
    for s, dz in rings_spec:
        ring = []
        for i in range(6):
            a = math.radians(30.0 + 60.0 * i)
            x, y = cx + r * s * math.cos(a), cy + r * s * math.sin(a)
            ring.append(len(verts))
            verts.append((x, y, shell_z(x, y) + dz))
        rings.append(ring)
    centre = len(verts)
    verts.append((cx, cy, shell_z(cx, cy) + 0.115))
    faces = []
    for li in range(len(rings) - 1):
        lo, hi = rings[li], rings[li + 1]
        for i in range(6):
            i1 = (i + 1) % 6
            faces.append((lo[i], lo[i1], hi[i1], hi[i]))
    top = rings[-1]
    for i in range(6):
        faces.append((top[i], top[(i + 1) % 6], centre))
    return verts, faces, [color] * len(faces)


def scute_plate(th_c, t_c, w, h, color, shrink=0.84):
    """Puffy hexagonal scute laid out in the shell's own (angle around the cockpit, t lip->rim) space, so the
    plates wrap the dome around the cockpit like real costal scutes. Flat-top hex: corners (th_c +- w, t_c),
    (th_c +- w/2, t_c +- h), shrunk by `shrink` to leave cream grooves. Tris = 18."""
    corners = [(0.5, -1.0), (-0.5, -1.0), (-1.0, 0.0), (-0.5, 1.0), (0.5, 1.0), (1.0, 0.0)]   # outward winding
    verts, rings = [], []
    for s, dz in ((shrink, -0.04), (shrink * 0.86, 0.065)):
        ring = []
        for cu, cv in corners:
            ring.append(len(verts))
            verts.append(shell_point(th_c + cu * w * s, t_c + cv * h * s, dz))
        rings.append(ring)
    centre = len(verts)
    verts.append(shell_point(th_c, t_c, 0.115))
    faces = []
    lo, hi = rings
    for i in range(6):
        i1 = (i + 1) % 6
        faces.append((lo[i], lo[i1], hi[i1], hi[i]))
    for i in range(6):
        faces.append((hi[i], hi[(i + 1) % 6], centre))
    return verts, faces, [color] * len(faces)


def scute_layout(per_ring=8, h=0.17, t0=0.27):
    """[(th, t, w, h)]: 3 honeycomb rows around the cockpit (rows offset by 1.5 w in angle and h in t)."""
    step = 2.0 * math.pi / per_ring
    w = step / 3.0
    out = []
    for row in range(3):
        tc = t0 + row * h
        off = 0.5 * step if row % 2 else 0.0
        for k in range(per_ring):
            th = math.pi / 2.0 + off + k * step + 0.5 * step       # no plate centred on the nose (head ornament)
            out.append((th, tc, w, h))
    return out


# =============================================================== parts

def build_wheel(side):
    """Chunky tyre + cream rim + mint hubcap, lathed around the axle, axle = local X, hubcap facing outward
    (side +1 -> +X, side -1 -> -X). Origin = axle centre."""
    prof = [(0.0, -0.24), (0.50, -0.28), (0.68, -0.31), (0.79, -0.21), (0.80, 0.0), (0.79, 0.21),
            (0.68, 0.31), (0.50, 0.27), (0.40, 0.33), (0.0, 0.37)]
    band_cols = ["car_shell_inner", "car_rubber", "car_rubber", "car_rubber", "car_rubber", "car_rubber",
                 "car_rubber", "car_trim_cream", "car_shell_mint"]
    w = P.Mesh("wheel")
    w.add(P.lathe(prof, 16, band_cols, start=0.0, exact=True), rot=(0.0, 90.0 * side, 0.0), label="tyre")
    return w


def build_head(m):
    hx, hy, hz = HEAD_C
    rx, ry, rz = HEAD_R
    m.add(P.lathe(P.sphere_profile(0.26, 6), 10, "car_skin", exact=True), loc=(0.0, 2.86, 1.72),
          rot=(-55.0, 0.0, 0.0), scale=(1.0, 1.0, 2.0), label="neck")
    m.add(P.lathe(P.sphere_profile(1.0, 8), 14, "car_skin", exact=True), loc=HEAD_C, scale=HEAD_R, label="head")

    def surf_y(x, z):
        return hy + ry * math.sqrt(max(1.0 - (x / rx) ** 2 - (z / rz) ** 2, 0.0))

    def normal_yaw(x, y, z):
        """Yaw (deg) turning local +Y onto the head surface normal at a point (x, y, z relative to the centre)."""
        return -math.degrees(math.atan2(x / (rx * rx), y / (ry * ry)))

    for side in (-1.0, 1.0):
        ex, ez = 0.19 * side, 0.12
        ey = surf_y(ex, ez)
        yaw = normal_yaw(ex, ey - hy, ez)
        nx, ny = -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        m.add(P.lathe(P.sphere_profile(0.11, 5), 8, "ink", exact=True),
              loc=(hx + ex - 0.03 * nx, ey - 0.03 * ny, hz + ez), rot=(0.0, 0.0, yaw), scale=(0.85, 0.55, 1.15),
              label="eye")
        m.add(P.lathe(P.sphere_profile(0.03, 3), 6, "white", exact=True),
              loc=(hx + ex + 0.01 * nx, ey + 0.01 * ny, hz + ez + 0.05), label="eye_hi")
        cx, cz = 0.31 * side, -0.07
        cy = surf_y(cx, cz)
        m.add(P.disc(0.075, 0.02, 7, "cheek_pink"), loc=(hx + cx, cy - 0.004, hz + cz),
              rot=(90.0, 0.0, normal_yaw(cx, cy - hy, cz)), scale=(1.3, 0.8, 1.0), label="cheek")
    path = []
    for i in range(5):
        x = -0.13 + 0.065 * i
        z = -0.08 - 0.06 * (1.0 - (x / 0.13) ** 2)
        path.append((hx + x, surf_y(x, z) + 0.002, hz + z))
    m.add(P.sweep(path, P._tri_section(0.022), "ink", ref=(0.0, 1.0, 0.0)), label="smile")
    # tiny tail under the tray
    m.add(P.cone(0.12, 0.34, 7, "car_skin"), loc=(0.0, -3.38, 0.80), rot=(90.0, 0.0, 0.0), label="tail")


def build_body():
    m = P.Mesh("Body")
    m.add(build_shell_surface(), label="shell")
    for (th, t, w, h) in scute_layout():
        m.add(scute_plate(th, t, w, h, "car_shell_mint"), label="scute")

    # kart frame / tub, dash, bumpers
    m.add(PP.rbox(3.3, 6.6, 0.5, "car_chassis", ch=0.15), loc=(0.0, 0.1, 0.72), label="tub")
    m.add(PP.rbox(2.4, 0.6, 0.9, "car_chassis", ch=0.12), loc=(0.0, 1.25, 1.40), label="dash")
    m.add(PP.rbox(2.9, 0.34, 0.42, "car_trim_cream", ch=0.13), loc=(0.0, 3.55, 0.78), label="bumper_f")
    m.add(PP.rbox(3.1, 0.30, 0.36, "car_trim_cream", ch=0.12), loc=(0.0, -3.52, 0.80), label="bumper_r")
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            m.add(P.cylinder(0.12, 0.30, 8, "car_chrome"), loc=(1.55 * sx, WHEEL_Y * sy, WHEEL_R),
                  rot=(0.0, 90.0 * sx, 0.0), label="axle")

    # seat + steering wheel
    m.add(PP.rbox(1.6, 1.15, 0.32, "car_seat", ch=0.12), loc=(0.0, SEAT_Y, SEAT_TOP - 0.16), label="seat")
    m.add(PP.rbox(1.6, 0.32, 1.15, "car_seat", ch=0.12), loc=(0.0, -1.55, 1.75), rot=(14.0, 0.0, 0.0),
          label="seat_back")
    sw = (0.0, 0.25, 2.30)
    m.add(PP.torus(0.36, 0.06, 12, 5, "car_trim_cream"), loc=sw, rot=(55.0, 0.0, 0.0), label="steer")
    m.add(P.disc(0.13, 0.08, 8, "car_shell_mint"), loc=sw, rot=(55.0, 0.0, 0.0), label="steer_cap")
    m.add(P.cylinder(0.07, 1.0, 8, "car_chassis"), loc=sw, rot=(235.0, 0.0, 0.0), label="column")

    # headlights on the bumper ends, facing +Y (front)
    lens = [(0.22, 0.0), (0.20, 0.06), (0.12, 0.11), (0.0, 0.125)]
    for sx in (-1.0, 1.0):
        m.add(P.cylinder(0.28, 0.28, 12, "car_chrome"), loc=(1.2 * sx, 3.25, 1.2), rot=(-90.0, 0.0, 0.0),
              label="lamp")
        m.add(P.lathe(lens, 12, "car_lens", exact=True), loc=(1.2 * sx, 3.53, 1.2), rot=(-90.0, 0.0, 0.0),
              label="lens")

    build_head(m)

    # cargo tray ("saddlebag") at the back
    ty = TRAY_Y
    m.add(P.box(3.0, 1.25, 0.14, "car_wood"), loc=(0.0, ty, TRAY_FLOOR_TOP - 0.07), label="tray_floor")
    for sx in (-1.0, 1.0):
        m.add(P.box(0.14, 1.25, 0.42, "car_wood"), loc=(1.43 * sx, ty, TRAY_FLOOR_TOP + 0.14), label="tray_side")
    m.add(P.box(3.0, 0.14, 0.42, "car_wood"), loc=(0.0, ty - 0.555, TRAY_FLOOR_TOP + 0.14), label="tray_back")
    m.add(P.box(3.0, 0.14, 0.30, "car_wood"), loc=(0.0, ty + 0.555, TRAY_FLOOR_TOP + 0.08), label="tray_front")
    m.add(P.box(3.06, 0.06, 0.08, "car_shell_teal"), loc=(0.0, ty - 0.64, TRAY_FLOOR_TOP + 0.20),
          label="tray_stripe")
    for sx in (-1.0, 1.0):
        m.add(P.disc(0.13, 0.05, 8, "car_tail"), loc=(1.1 * sx, ty - 0.64, TRAY_FLOOR_TOP + 0.20),
              rot=(90.0, 0.0, 0.0), label="tail_light")
    return m


def build_parts():
    """{part: P.Mesh in MODEL space (Blender, pivot = origin)}."""
    parts = {"Body": build_body()}
    for name in PARTS[1:]:
        piv = PIVOTS[name]
        side = 1.0 if piv[0] > 0 else -1.0
        w = P.Mesh(name)
        w.add(build_wheel(side), loc=piv, label=name)
        parts[name] = w
    return parts


# =============================================================== validation / report

def to_roblox(p):
    """Blender (x, y, z) -> Roblox model space (x, z, -y)."""
    return [round(p[0], 3), round(p[2], 3), round(-p[1], 3) + 0.0]


def validate(per_part, bb_min, bb_max, volume):
    size = tuple(bb_max[i] - bb_min[i] for i in range(3))
    tris = sum(v["tris"] for v in per_part.values())
    issues, notes = [], []
    if tris > TRI_BUDGET:
        issues.append("over budget (%d > %d)" % (tris, TRI_BUDGET))
    if volume <= 0:
        issues.append("negative volume: normals point inward")
    if abs(bb_min[2]) > 0.01:
        issues.append("tyre bottom not at z=0 (min z %.3f)" % bb_min[2])
    if abs((bb_min[0] + bb_max[0]) / 2.0) > 0.02:
        issues.append("not centred in X (%.3f)" % ((bb_min[0] + bb_max[0]) / 2.0))
    if not 4.7 <= size[0] <= 5.3:
        issues.append("width %.2f outside 4.7-5.3" % size[0])
    if not 7.2 <= size[1] <= 7.8:
        issues.append("length %.2f outside 7.2-7.8" % size[1])
    if not 3.3 <= size[2] <= 3.7:
        issues.append("height %.2f outside 3.3-3.7" % size[2])
    return {"id": ASSET_ID, "kind": "Vehicle", "budget": TRI_BUDGET, "tris": tris,
            "size_blender_xyz": [round(s, 3) for s in size],
            "size_roblox_xyz": [round(size[0], 3), round(size[2], 3), round(size[1], 3)],
            "parts": per_part, "ok": not issues, "issues": issues, "notes": notes}


def print_row(r, title):
    print("")
    print("=" * 96)
    print(title)
    print("-" * 96)
    for name, v in r["parts"].items():
        print("  %-9s %5d tris%s  size(B) %s  pivot(B) %s" % (name, v["tris"],
              ("  LOD1 %d" % v["lod1_tris"]) if "lod1_tris" in v else "", v["size"], v["pivot_blender"]))
    status = "OK" if r["ok"] else "FAIL: " + "; ".join(r["issues"])
    if r["notes"]:
        status += "  (" + "; ".join(r["notes"]) + ")"
    print("%-16s %6d tris  size(Roblox XYZ) %.2f/%.2f/%.2f  %s" % ((r["id"], r["tris"]) + tuple(r["size_roblox_xyz"])
                                                                + (status,)))
    print("seat (Roblox) %s   cargo (Roblox) %s" % (to_roblox(SEAT_POINT), to_roblox(CARGO_POINT)))
    print("=" * 96, flush=True)
    return [] if r["ok"] else [r["id"]]


def _bbox(verts):
    xs, ys, zs = zip(*verts)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def run_dry(args):
    parts = build_parts()
    per, all_v, vol = {}, [], 0.0
    for name, m in parts.items():
        lo, hi = m.bbox()
        per[name] = {"tris": m.tris, "size": [round(hi[i] - lo[i], 3) for i in range(3)],
                     "pivot_blender": list(PIVOTS[name])}
        all_v.extend(m.verts)
        vol += sum(v for _, v in m.part_volumes)
    lo, hi = _bbox(all_v)
    print("scutes: %d" % len(scute_layout()))
    row = validate(per, lo, hi, vol)
    flipped = [lab for m in parts.values() for lab, v in m.part_volumes if v <= 0]
    if flipped:
        row["notes"].append("negative-volume sub-parts (fixed in Blender by orient_islands): %s" % sorted(set(flipped)))
    return print_row(row, "Car Shellby v1 (dry run, raw tris)")


# =============================================================== Blender stage

def _make_object(mesh_data, part_ids, collection):
    """pbr_bake.make_object + an INT face attribute 'csh_part' (index into PARTS) set before validate()."""
    import bmesh
    import pbr_bake
    name = mesh_data.name
    zones = []
    for c in mesh_data.colors:
        if c not in zones:
            zones.append(c)
    me = bpy.data.meshes.new(name)
    me.from_pydata(mesh_data.verts, [], mesh_data.faces)
    me.polygons.foreach_set("material_index", [zones.index(c) for c in mesh_data.colors])
    attr = me.attributes.new("csh_part", "INT", "FACE")
    attr.data.foreach_set("value", part_ids)
    me.validate(clean_customdata=False)
    me.update()
    for z in zones:
        me.materials.append(palette.ensure_pbr_material(z))
    bm = bmesh.new()
    bm.from_mesh(me)
    pbr_bake.orient_islands(bm)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    return obj


def _split(obj, collection):
    """One object per part (faces filtered by csh_part), origin moved to the part pivot."""
    import bmesh
    out = {}
    for idx, name in enumerate(PARTS):
        o = obj.copy()
        o.data = obj.data.copy()
        o.name = name
        o.data.name = name
        collection.objects.link(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        layer = bm.faces.layers.int.get("csh_part")
        kill = [f for f in bm.faces if f[layer] != idx]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        px, py, pz = PIVOTS[name]
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=(-px, -py, -pz))
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        o.location = (px, py, pz)
        out[name] = o
    bpy.data.objects.remove(obj, do_unlink=True)
    return out


def _measure(objs):
    import pbr_bake
    per, all_w, vol = {}, [], 0.0
    for name, o in objs.items():
        co = [v.co[:] for v in o.data.vertices]
        faces = [tuple(p.vertices) for p in o.data.polygons]
        vol += P._signed_volume(co, faces)
        lo, hi = _bbox(co)
        loc = tuple(o.location)
        all_w.extend((c[0] + loc[0], c[1] + loc[1], c[2] + loc[2]) for c in co)
        non_tri = sum(1 for f in faces if len(f) != 3)
        xform_ok = all(abs(a) < 1e-6 for a in o.rotation_euler) and all(abs(s - 1.0) < 1e-6 for s in o.scale)
        per[name] = {"tris": pbr_bake.tri_count(o), "size": [round(hi[i] - lo[i], 3) for i in range(3)],
                     "pivot_blender": [round(v, 3) for v in loc], "pivot_roblox": to_roblox(loc),
                     "bbox_centre_local_blender": [round((lo[i] + hi[i]) / 2.0, 3) for i in range(3)],
                     "non_tri": non_tri, "xform_ok": xform_ok}
    lo, hi = _bbox(all_w)
    return per, lo, hi, vol


def _export(objs, path):
    import export_fbx
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    vl.objects.active = objs[0]
    try:
        export_fbx._export(path, 0.01, embed=True)
    except Exception as exc:
        print("[export] embedded export failed (%s); retrying with relative texture paths" % exc)
        export_fbx._export(path, 0.01, embed=False)
    print("[export] %s (%.1f KB)" % (path, os.path.getsize(path) / 1024.0), flush=True)
    return path


def _simple_mat(name, rgb, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    b.inputs["Roughness"].default_value = rough
    return m


def _stand_in_critter(stage):
    """Blocky-soft stand-in driver (NOT the real critter): seated torso, big head, ears, paws on the wheel."""
    fur = _simple_mat("_critter_fur", (0.55, 0.33, 0.16), 0.7)
    belly = _simple_mat("_critter_belly", (0.93, 0.82, 0.62), 0.7)
    sx, sy, sz = SEAT_POINT

    def blob(loc, scale, mat, segs=24):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=12, radius=1.0, location=loc)
        o = bpy.context.active_object
        o.scale = scale
        o.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        for c in list(o.users_collection):
            c.objects.unlink(o)
        stage.objects.link(o)
        return o

    blob((sx, sy + 0.05, sz + 0.95), (0.66, 0.50, 1.00), fur)                 # torso
    blob((sx, sy + 0.44, sz + 0.90), (0.44, 0.14, 0.70), belly)               # belly patch
    blob((sx, sy + 0.05, sz + 2.75), (0.85, 0.78, 0.76), fur)                 # head
    blob((sx, sy + 0.78, sz + 2.58), (0.34, 0.20, 0.25), belly)               # muzzle
    for e in (-1.0, 1.0):
        blob((sx + 0.50 * e, sy, sz + 3.52), (0.22, 0.11, 0.30), fur)          # ears
        blob((sx + 0.28 * e, sy + 0.76, sz + 2.92), (0.08, 0.05, 0.10),
             _simple_mat("_critter_eye%d" % int(e), (0.03, 0.02, 0.02), 0.2), 12)
        blob((sx + 0.33 * e, 0.12, 2.34), (0.13, 0.13, 0.13), fur, 12)         # paws on the wheel
        blob((sx + 0.52 * e, sy + 0.50, sz + 1.10), (0.17, 0.50, 0.17), fur, 12)   # arms
    blob((sx, sy + 0.20, sz - 0.05), (0.5, 0.55, 0.22), fur)                  # thighs
    bpy.ops.mesh.primitive_cube_add(size=0.8, location=(CARGO_POINT[0] + 0.5, CARGO_POINT[1], CARGO_POINT[2] + 0.4))
    crate = bpy.context.active_object
    crate.data.materials.append(_simple_mat("_crate", (0.80, 0.55, 0.28), 0.7))
    for c in list(crate.users_collection):
        c.objects.unlink(crate)
    stage.objects.link(crate)


def _render_previews(objs, out_dir):
    import pbr_bake
    scene = bpy.context.scene
    engine = pbr_bake.set_engine(prefer_eevee=True)
    if engine == "CYCLES":
        scene.cycles.samples = 64
    else:
        try:
            scene.eevee.taa_render_samples = 64
        except AttributeError:
            pass
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o.name.endswith("_LOD1")
    stage = bpy.data.collections.new("_preview_stage")
    scene.collection.children.link(stage)
    _stand_in_critter(stage)

    me = bpy.data.meshes.new("_ground")
    s = 40.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(_simple_mat("_ground_mat", (0.42, 0.40, 0.38), 0.9))
    ground = bpy.data.objects.new("_ground", me)
    ground.location = (0, 0, -0.002)
    stage.objects.link(ground)

    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 3.6
    try:
        sun.data.angle = math.radians(5.0)
    except AttributeError:
        pass
    sun.rotation_euler = (math.radians(42), math.radians(-10), math.radians(-150))
    stage.objects.link(sun)
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.72, 0.80, 0.92, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    cam.data.lens = 50
    stage.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for suffix, loc, tgt in (("", (-9.6, 11.2, 6.6), (0.0, 0.2, 1.5)), ("_rear", (8.8, -11.0, 7.2), (0.0, -0.6, 1.4))):
        cam.location = loc
        pbr_bake._look_at(cam, tgt)
        path = os.path.join(out_dir, ASSET_ID + suffix + ".png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        paths.append(path)
        print("saved preview: %s" % path, flush=True)
    return paths


def run_blender(args):
    import pbr_bake

    out = os.path.abspath(args.out)
    folder = os.path.join(out, "fbx", ASSET_ID)
    os.makedirs(folder, exist_ok=True)
    pbr_bake.clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    t0 = time.time()

    parts = build_parts()
    whole = P.Mesh(ASSET_ID)
    part_ids = []
    for idx, name in enumerate(PARTS):
        whole.add(parts[name], label=name)
        part_ids.extend([idx] * len(parts[name].faces))
    coll = bpy.data.collections.new(ASSET_ID)
    scene.collection.children.link(coll)
    obj = _make_object(whole, part_ids, coll)
    raw = pbr_bake.tri_count(obj)
    pbr_bake.triangulate(obj)
    pbr_bake.shade(obj, sharp_deg=40.0)
    bpy.context.view_layer.update()
    pbr_bake.smart_uv(obj)
    paths = pbr_bake.bake_maps(obj, args.map_size, folder, samples=args.bake_samples)
    mat = pbr_bake.final_material(ASSET_ID, paths)
    pbr_bake.use_single_material(obj, mat)

    objs = _split(obj, coll)
    lods = {}
    for name, o in objs.items():
        o["csh_kind"] = "Vehicle"
        lods[name] = pbr_bake.make_lod(o, LOD1_RATIO)
    per, lo, hi, vol = _measure(objs)
    for name in PARTS:
        per[name]["lod1_tris"] = pbr_bake.tri_count(lods[name])
    row = validate(per, lo, hi, vol)
    row["texture"] = "%dx%d" % (args.map_size, args.map_size)
    row["maps"] = {k: os.path.relpath(p_, out).replace("\\", "/") for k, p_ in paths.items()}
    row["notes"].append("raw %d tris, %.0fs" % (raw, time.time() - t0))
    for name, v in per.items():
        if v["non_tri"]:
            row["issues"].append("%s: %d non-triangle faces" % (name, v["non_tri"]))
        if not v["xform_ok"]:
            row["issues"].append("%s: rotation/scale not identity" % name)
    row["ok"] = not row["issues"]
    failed = print_row(row, "Car Shellby v1, PBR (Blender %s)" % bpy.app.version_string)

    blend_path = os.path.join(out, ASSET_ID + ".blend")
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, check_existing=False)
    print("saved: %s" % blend_path, flush=True)

    exported = []
    if not args.no_export:
        exported.append(_export([objs[n] for n in PARTS], os.path.join(folder, ASSET_ID + ".fbx")))
        exported.append(_export([lods[n] for n in PARTS], os.path.join(folder, ASSET_ID + "_LOD1.fbx")))
    previews = [] if args.no_previews else _render_previews(objs, os.path.join(out, "previews"))

    report_path = os.path.join(out, ASSET_ID + "_report.json")
    with open(report_path, "w") as fh:
        json.dump({"blender": bpy.app.version_string, "style": "stylized PBR (cartoon tortoise-shell kart)",
                   "tri_budget": TRI_BUDGET,
                   "studio": {"model_pivot": "ground-contact centre (tyre bottoms y=0), front = -Z",
                              "axes": "Roblox (x, y, z) = Blender (x, z, -y)",
                              "wheels": "pivot = axle centre, spin about local X",
                              "seat_point_roblox": to_roblox(SEAT_POINT),
                              "cargo_point_roblox": to_roblox(CARGO_POINT),
                              "collision": "Body CollisionFidelity Box / Hull; wheels CanCollide off"},
                   "blend": os.path.relpath(blend_path, out).replace("\\", "/"),
                   "previews": [os.path.relpath(p_, out).replace("\\", "/") for p_ in previews],
                   "fbx_written": [os.path.relpath(p_, out).replace("\\", "/") for p_ in exported],
                   "assets": [row]}, fh, indent=2)
    print("saved: %s" % report_path, flush=True)
    return failed


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build car_shellby_v1 (starter tortoise-shell kart).")
    p.add_argument("--out", help="output directory (assets/blender/out)")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--bake-samples", type=int, default=32)
    p.add_argument("--map-size", type=int, default=1024)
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
