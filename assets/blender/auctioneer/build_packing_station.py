"""Auctioneer packing station, 4 upgrade levels (Mustafa picked it 2026-12-21; every plot unit has 1-8 of them).

The station is where the player packs orders (Gunnu's OrderService: Box -> Insert -> Pad -> Tape -> Label -> Deliver).
Each level keeps the same footprint (about 7 x 3.2 studs, worktop at 3.2 studs) so an upgrade swaps it in place.

  pack_station_l1  Folding table: plywood top on steel A-frame trestles, tape roll, flat boxes leaning underneath.
  pack_station_l2  Workbench: steel frame, laminate top, lower shelf with boxes, pegboard back, side kraft roll.
  pack_station_l3  Pro station: butcher-block top, uprights with louvered panel + bins, overhead shelf + LED bar,
                   kraft paper dispenser with cutter bar, digital scale, label printer, drawer unit.
  pack_station_l4  Fulfillment station: teal frame on height-adjust columns, gravity roller extension,
                   monitor on arm + scanner, twin overhead shelves with LED strip, tape machine, anti-fatigue mat.

Research notes (2026-12-21): real e-commerce packing benches are built around a sturdy (often height-adjustable)
worktop, uprights that carry accessories (shelves, louvered bin panels, light bars, monitor arms), supplies kept within
reach (boxes on a lower shelf, kraft paper on a roll dispenser at the end of the bench) and a one-direction flow, often
with a roller conveyor on one side. Hard-surface pieces use small bevels + Weighted Normal shading.

    blender --background --factory-startup --python build_packing_station.py -- --out <ABS dir>
    extra flags: --only=pack_station_l1,...   --no-turn   --no-lineup
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Vector  # noqa: E402

OUT, EXPORT, ARGS = A.args()
A.reset()

# ---------------------------------------------------------------- materials
PLY = A.mat("plywood", "#E2B979", rough=0.8)
PLY_EDGE = A.mat("plywood_edge", "#C99A5B", rough=0.85)
LAMINATE = A.mat("laminate_grey", "#D9DCE0", rough=0.45)
BUTCHER = A.mat("butcher_block", "#D79A5C", rough=0.6)
BUTCHER_DK = A.mat("butcher_strip", "#B97A40", rough=0.6)
STEEL_DK = A.mat("steel_dark", "#3A3F4A", rough=0.45, metal=0.6)
STEEL = A.mat("steel", "#A7AFB8", rough=0.3, metal=0.85)
TEAL = A.mat("brand_teal", "#22BFB0", rough=0.4, metal=0.3)
TEAL_DK = A.mat("brand_teal_dark", "#14897F", rough=0.45)
RUBBER = A.mat("rubber", "#23262D", rough=0.9)
PEG = A.mat("pegboard", "#F1E7D2", rough=0.8)
PEG_HOLE = A.mat("pegboard_hole", "#8A7A5E", rough=0.9)
BIN_BLUE = A.mat("bin_blue", "#3D7BFF", rough=0.45)
BIN_YEL = A.mat("bin_yellow", "#FFC23D", rough=0.45)
BIN_RED = A.mat("bin_red", "#FF5446", rough=0.45)
CARD = A.mat("cardboard", "#C8935A", rough=0.85)
CARD_DK = A.mat("cardboard_dark", "#A9743F", rough=0.9)
KRAFT = A.mat("kraft_paper", "#D7AB6E", rough=0.8)
TAPE = A.mat("packing_tape", "#E2AE5C", rough=0.2, coat=0.6)
WHITE = A.mat("white_plastic", "#F2F3F6", rough=0.4)
PAPER = A.mat("label_paper", "#FFFFFF", rough=0.6)
DARK = A.mat("dark_plastic", "#30343E", rough=0.5)
LED = A.mat("led_white", "#FFF6E0", emit=4.0)
SCREEN = A.mat("screen", "#2E8BFF", emit=1.6)
SCREEN_UI = A.mat("screen_ui", "#E9FFF7", emit=2.0)
GREEN = A.mat("led_green", "#39FF88", emit=3.0)
MAT_MAT = A.mat("antifatigue_mat", "#2B2F38", rough=0.95)
YEL = A.mat("safety_yellow", "#FFC23D", rough=0.45)
REDGUN = A.mat("tapegun_red", "#FF5446", rough=0.4)

CATALOG = {}
W, D, TOP = 7.0, 3.2, 3.2   # bench width (X), depth (Y), worktop surface height (Z); front faces -Y


# ---------------------------------------------------------------- helpers
def tube(name, p0, p1, r, material, verts=10):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    o = A.cyl(name, r, d.length, material=material, verts=verts)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.location = (v0 + v1) / 2
    A.apply_tf(o)
    return o


def b(name, size, loc, material, bevel=0.02, seg=1):
    return A.box(name, size, loc=loc, material=material, bevel=bevel, seg=seg)


def shade(o, angle=40):
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


def finish(parts, name):
    o = A.join(parts, name)
    A.to_floor(o)
    shade(o)
    mn, mx = A.bounds([o])
    CATALOG[name] = (round(mx.x - mn.x, 2), round(mx.z - mn.z, 2), round(mx.y - mn.y, 2))
    return o


def tape_roll(x, y, z, rot=(90, 0, 0)):
    return [A.torus("tape", 0.2, 0.07, loc=(x, y, z), material=TAPE, seg=16, rseg=6, rot=rot),
            A.cyl("core", 0.14, 0.16, loc=(x, y, z), material=CARD, verts=12, rot=rot)]


def flat_box(x, y, z, w, h, lean=0.0, t=0.06):
    p = [b("flatbox", (w, t, h), (0, 0, h / 2), CARD, bevel=0.01),
         b("flatbox_line", (w * 0.96, t + 0.01, 0.04), (0, 0, h * 0.5), CARD_DK, bevel=0)]
    o = A.join(p, "flatbox")
    o.rotation_euler[0] = math.radians(lean)
    o.location = (x, y, z)
    A.apply_tf(o)
    return [o]


def closed_box(x, y, z, w, d, h):
    return [b("box", (w, d, h), (x, y, z + h / 2), CARD, bevel=0.015),
            b("box_tape", (0.18, d + 0.01, 0.012), (x, y, z + h + 0.004), TAPE, bevel=0)]


def roll_along_y(x, y, z, length, r):
    """Kraft paper roll whose axis runs along Y."""
    return [A.cyl("kraft", r, length, loc=(x, y, z), material=KRAFT, verts=18, rot=(90, 0, 0)),
            A.cyl("kraft_core", r * 0.35, length + 0.06, loc=(x, y, z), material=CARD_DK, verts=10, rot=(90, 0, 0))]


def roll_along_x(x, y, z, length, r):
    return [A.cyl("kraft", r, length, loc=(x, y, z), material=KRAFT, verts=18, rot=(0, 90, 0)),
            A.cyl("kraft_core", r * 0.35, length + 0.06, loc=(x, y, z), material=CARD_DK, verts=10, rot=(0, 90, 0))]


def scale_unit(x, y, z):
    return [b("scale_base", (0.9, 0.8, 0.14), (x, y, z + 0.07), WHITE, bevel=0.04, seg=2),
            b("scale_plate", (0.8, 0.7, 0.04), (x, y + 0.03, z + 0.16), STEEL, bevel=0.01),
            b("scale_screen", (0.36, 0.06, 0.12), (x, y - 0.42, z + 0.1), DARK, bevel=0.01),
            b("scale_digits", (0.26, 0.01, 0.06), (x, y - 0.455, z + 0.1), GREEN, bevel=0)]


def label_printer(x, y, z):
    return [b("lp_body", (0.7, 0.8, 0.55), (x, y, z + 0.275), WHITE, bevel=0.06, seg=2),
            b("lp_lid", (0.62, 0.7, 0.08), (x, y + 0.02, z + 0.58), DARK, bevel=0.03),
            b("lp_slot", (0.5, 0.02, 0.04), (x, y - 0.41, z + 0.38), DARK, bevel=0),
            b("lp_label", (0.42, 0.01, 0.34), (x, y - 0.42, z + 0.2), PAPER, bevel=0),
            A.cyl("lp_led", 0.035, 0.03, loc=(x + 0.22, y - 0.41, z + 0.48), material=GREEN, verts=8, rot=(90, 0, 0))]


def tape_gun(x, y, z):
    return [b("tg_frame", (0.08, 0.7, 0.45), (x, y, z + 0.4), REDGUN, bevel=0.02),
            b("tg_grip", (0.1, 0.16, 0.42), (x, y + 0.22, z + 0.21), RUBBER, bevel=0.03),
            A.torus("tg_tape", 0.2, 0.07, loc=(x + 0.12, y - 0.05, z + 0.48), material=TAPE, seg=16, rseg=6,
                    rot=(0, 90, 0)),
            b("tg_blade", (0.24, 0.06, 0.05), (x + 0.06, y - 0.38, z + 0.2), STEEL, bevel=0)]


def bins_on_panel(x0, x1, y, z0, rows, cols, colors):
    p = []
    bw = (x1 - x0) / cols
    for r in range(rows):
        for c in range(cols):
            m = colors[(r + c) % len(colors)]
            cx = x0 + bw * (c + 0.5)
            cz = z0 + r * 0.62
            p.append(b("bin", (bw * 0.86, 0.5, 0.42), (cx, y - 0.27, cz + 0.21), m, bevel=0.03))
            p.append(b("bin_lip", (bw * 0.86, 0.12, 0.14), (cx, y - 0.56, cz + 0.36), m, bevel=0.02))
    return p


def louvered_panel(x0, x1, y, z0, z1):
    p = [b("louver_panel", (x1 - x0, 0.06, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), STEEL_DK, bevel=0.01)]
    z = z0 + 0.3
    while z < z1 - 0.1:
        p.append(b("louver", (x1 - x0 - 0.1, 0.06, 0.04), ((x0 + x1) / 2, y - 0.05, z), STEEL, bevel=0))
        z += 0.31
    return p


def frame_legs(mat_leg, z_shelf, leg=0.16):
    p = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (W / 2 - 0.2), sy * (D / 2 - 0.2)
            p.append(b("leg", (leg, leg, TOP - 0.1), (x, y, (TOP - 0.1) / 2), mat_leg, bevel=0.02))
            p.append(b("foot", (0.3, 0.3, 0.06), (x, y, 0.03), RUBBER, bevel=0.02))
    for sy in (-1, 1):
        p.append(b("apron", (W - 0.3, 0.1, 0.22), (0, sy * (D / 2 - 0.2), TOP - 0.25), mat_leg, bevel=0.01))
    for sx in (-1, 1):
        p.append(b("apron_s", (0.1, D - 0.4, 0.22), (sx * (W / 2 - 0.2), 0, TOP - 0.25), mat_leg, bevel=0.01))
    p.append(b("shelf", (W - 0.5, D - 0.5, 0.08), (0, 0, z_shelf), mat_leg, bevel=0.01))
    return p


def butcher_top(width, depth, th, z):
    n = 14
    sw = depth / n
    return [b("strip", (width, sw, th), (0, -depth / 2 + sw * (i + 0.5), z - th / 2), BUTCHER if i % 2 else BUTCHER_DK,
              bevel=0.006) for i in range(n)]


def uprights(mat_post, height, y):
    return [b("upright_l", (0.18, 0.18, height), (-W / 2 + 0.25, y, TOP + height / 2), mat_post, bevel=0.02),
            b("upright_r", (0.18, 0.18, height), (W / 2 - 0.25, y, TOP + height / 2), mat_post, bevel=0.02)]


def light_bar(y, z, mat_house):
    return [b("lightbar_house", (W - 0.6, 0.4, 0.16), (0, y, z), mat_house, bevel=0.03),
            b("lightbar_led", (W - 0.8, 0.3, 0.02), (0, y - 0.02, z - 0.085), LED, bevel=0)]


# ================================================================ level 1: folding table
def level1():
    p = []
    th = 0.12
    p.append(b("top", (W - 0.6, D - 0.4, th), (0, 0, TOP - th / 2), PLY, bevel=0.03))
    p.append(b("top_edge", (W - 0.56, D - 0.36, 0.04), (0, 0, TOP - th - 0.02), PLY_EDGE, bevel=0.01))
    for sx in (-1, 1):
        x = sx * (W / 2 - 1.0)
        for sy in (-1, 1):
            p.append(tube("leg", (x, sy * 1.15, 0.04), (x, sy * 0.35, TOP - th - 0.1), 0.06, STEEL))
            p.append(A.cyl("foot", 0.09, 0.08, loc=(x, sy * 1.15, 0.04), material=RUBBER, verts=8))
        p.append(tube("brace", (x, -0.85, 1.0), (x, 0.85, 1.0), 0.04, STEEL))
        p.append(b("rail", (0.12, D - 0.7, 0.1), (x, 0, TOP - th - 0.07), STEEL, bevel=0.01))
    p += tape_roll(-2.4, -0.6, TOP + 0.07, rot=(0, 0, 0))
    p += closed_box(0.6, 0.1, TOP, 1.3, 1.0, 0.8)
    p += flat_box(-0.8, 0.9, 0.0, 2.0, 1.5, lean=-12)
    p += flat_box(-0.5, 1.05, 0.0, 1.6, 1.2, lean=-14)
    p.append(b("scissors_a", (0.6, 0.06, 0.03), (2.2, -0.7, TOP + 0.015), STEEL, bevel=0))
    p.append(b("scissors_h", (0.22, 0.14, 0.05), (1.86, -0.7, TOP + 0.025), BIN_RED, bevel=0.02))
    return finish(p, "pack_station_l1")


# ================================================================ level 2: steel workbench
def level2():
    p = frame_legs(STEEL_DK, 0.7)
    p.append(b("top", (W, D, 0.14), (0, 0, TOP - 0.07), LAMINATE, bevel=0.03))
    p.append(b("top_trim", (W + 0.02, D + 0.02, 0.05), (0, 0, TOP - 0.15), STEEL_DK, bevel=0.01))
    py = D / 2 - 0.1
    p.append(b("peg_post_l", (0.14, 0.14, 2.0), (-W / 2 + 0.2, py, TOP + 1.0), STEEL_DK, bevel=0.01))
    p.append(b("peg_post_r", (0.14, 0.14, 2.0), (W / 2 - 0.2, py, TOP + 1.0), STEEL_DK, bevel=0.01))
    p.append(b("pegboard", (W - 0.5, 0.06, 1.7), (0, py, TOP + 1.0), PEG, bevel=0.01))
    for i in range(10):
        for j in range(5):
            p.append(b("hole", (0.05, 0.02, 0.05), (-2.7 + i * 0.6, py - 0.04, TOP + 0.35 + j * 0.32), PEG_HOLE,
                       bevel=0))
    p += tape_roll(-2.2, py - 0.25, TOP + 1.3)
    p += tape_roll(-1.6, py - 0.25, TOP + 1.3)
    p.append(b("hook_shelf", (1.6, 0.4, 0.06), (1.6, py - 0.22, TOP + 1.2), STEEL_DK, bevel=0.01))
    p += closed_box(1.2, py - 0.22, TOP + 1.23, 0.5, 0.3, 0.3)
    p += closed_box(1.9, py - 0.22, TOP + 1.23, 0.6, 0.32, 0.4)
    # kraft paper roll on arms at the right end
    rx, rz = W / 2 + 0.38, TOP - 0.85
    p += roll_along_y(rx, 0, rz, 1.6, 0.3)
    p.append(tube("roll_axle", (rx, -0.95, rz), (rx, 0.95, rz), 0.05, STEEL))
    for sy in (-1, 1):
        p.append(b("roll_arm", (0.42, 0.08, 0.08), (W / 2 + 0.17, sy * 0.95, rz), STEEL_DK, bevel=0))
        p.append(b("roll_hanger", (0.08, 0.08, 0.7), (W / 2 - 0.02, sy * 0.95, rz + 0.35), STEEL_DK, bevel=0))
    p += closed_box(-2.1, 0.1, 0.74, 1.4, 1.2, 0.9)
    p += closed_box(-0.4, 0.1, 0.74, 1.2, 1.1, 0.7)
    for i in range(5):
        p += flat_box(1.6, -0.3 + i * 0.1, 0.74, 2.2, 1.6)
    p += tape_gun(-2.4, -0.6, TOP)
    p += closed_box(0.7, -0.2, TOP, 1.4, 1.1, 0.9)
    return finish(p, "pack_station_l2")


# ================================================================ level 3: pro station
def level3():
    p = frame_legs(STEEL_DK, 0.6)
    p += butcher_top(W, D, 0.2, TOP)
    py = D / 2 - 0.15
    p += uprights(STEEL_DK, 3.6, py)
    p += louvered_panel(-W / 2 + 0.4, W / 2 - 0.4, py, TOP + 0.2, TOP + 1.9)
    p += bins_on_panel(-3.0, -0.4, py - 0.03, TOP + 0.3, 2, 4, (BIN_BLUE, BIN_YEL, BIN_RED))
    p.append(b("overhead_shelf", (W - 0.3, 1.1, 0.08), (0, py - 0.5, TOP + 2.7), STEEL_DK, bevel=0.01))
    p.append(b("shelf_lip", (W - 0.3, 0.06, 0.18), (0, py - 1.03, TOP + 2.78), STEEL_DK, bevel=0))
    p += closed_box(-2.3, py - 0.5, TOP + 2.74, 1.0, 0.8, 0.6)
    p += closed_box(-1.1, py - 0.5, TOP + 2.74, 0.8, 0.7, 0.45)
    p += closed_box(0.0, py - 0.5, TOP + 2.74, 0.6, 0.5, 0.35)
    p += light_bar(py - 0.5, TOP + 2.58, STEEL_DK)
    p.append(b("hook_rail", (2.4, 0.08, 0.08), (1.7, py - 0.1, TOP + 1.5), STEEL, bevel=0))
    for i in range(3):
        p += tape_roll(0.9 + i * 0.6, py - 0.3, TOP + 1.3)
    p.append(b("clipboard", (0.7, 0.04, 0.9), (2.6, py - 0.08, TOP + 0.75), BUTCHER_DK, bevel=0.02))
    p.append(b("clip_paper", (0.6, 0.01, 0.75), (2.6, py - 0.11, TOP + 0.72), PAPER, bevel=0))
    # kraft paper dispenser under the right end, with a yellow cutter bar
    rx, rz = W / 2 - 0.5, TOP - 0.62
    for sy in (-1, 1):
        p.append(b("disp_arm", (0.1, 0.1, 0.5), (rx, sy * 1.25, TOP - 0.45), STEEL_DK, bevel=0))
    p += roll_along_y(rx, 0, rz, 2.2, 0.36)
    p.append(b("cutter_bar", (0.08, 2.4, 0.1), (W / 2 + 0.05, 0, TOP - 0.18), YEL, bevel=0.01))
    p.append(b("paper_sheet", (0.02, 2.1, 0.5), (W / 2 + 0.01, 0, TOP - 0.45), KRAFT, bevel=0))
    # drawer unit under the left side, boxes on the lower shelf
    p.append(b("drawers", (1.8, D - 0.6, 1.8), (-W / 2 + 1.3, 0, 0.64 + 0.9), STEEL_DK, bevel=0.02))
    for k in range(3):
        p.append(b("drawer_front", (1.7, 0.04, 0.52), (-W / 2 + 1.3, -D / 2 + 0.28, 0.98 + k * 0.58), BIN_BLUE,
                   bevel=0.015))
        p.append(b("drawer_handle", (0.6, 0.06, 0.06), (-W / 2 + 1.3, -D / 2 + 0.24, 1.12 + k * 0.58), STEEL, bevel=0))
    p += closed_box(0.6, 0.1, 0.64, 1.4, 1.2, 0.95)
    p += closed_box(2.0, 0.1, 0.64, 1.1, 1.0, 0.75)
    p += scale_unit(-2.2, -0.6, TOP)
    p += label_printer(2.3, 0.2, TOP)
    p += tape_gun(1.2, -0.7, TOP)
    return finish(p, "pack_station_l3")


# ================================================================ level 4: fulfillment station
def level4():
    p = []
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.5)
        p.append(b("foot", (0.35, D - 0.2, 0.18), (x, 0, 0.2), TEAL_DK, bevel=0.04, seg=2))
        p.append(b("column_lo", (0.5, 0.5, 1.6), (x, 0, 0.29 + 0.8), TEAL, bevel=0.04, seg=2))
        p.append(b("column_hi", (0.42, 0.42, TOP - 2.0), (x, 0, 1.89 + (TOP - 2.0) / 2 - 0.1), STEEL, bevel=0.02))
        for sy in (-1, 1):
            p.append(A.cyl("caster", 0.12, 0.1, loc=(x, sy * (D / 2 - 0.25), 0.12), material=RUBBER, verts=10,
                           rot=(0, 90, 0)))
    p.append(b("crossbeam", (W - 1.2, 0.3, 0.3), (0, 0, 1.0), TEAL, bevel=0.03))
    p.append(b("motor_box", (0.8, 0.5, 0.25), (W / 2 - 1.5, 0, TOP - 0.45), DARK, bevel=0.03))
    p.append(b("height_panel", (0.6, 0.08, 0.14), (-W / 2 + 1.0, -D / 2 - 0.02, TOP - 0.22), DARK, bevel=0.02))
    p.append(b("height_led", (0.3, 0.02, 0.07), (-W / 2 + 0.95, -D / 2 - 0.07, TOP - 0.22), GREEN, bevel=0))
    p.append(b("top_frame", (W - 0.2, D - 0.2, 0.16), (0, 0, TOP - 0.26), TEAL, bevel=0.02))
    p += butcher_top(W, D, 0.18, TOP)
    p.append(b("top_edge", (W + 0.04, 0.08, 0.2), (0, -D / 2 - 0.02, TOP - 0.1), TEAL_DK, bevel=0.02))
    # gravity roller extension on the left
    rx0, rx1 = -W / 2 - 2.4, -W / 2 - 0.05
    for sy in (-1, 1):
        p.append(b("roller_rail", (rx1 - rx0, 0.1, 0.24), ((rx0 + rx1) / 2, sy * 1.05, TOP - 0.16), TEAL, bevel=0.01))
    x = rx0 + 0.2
    while x < rx1:
        p.append(A.cyl("roller", 0.09, 2.0, loc=(x, 0, TOP - 0.1), material=STEEL, verts=10, rot=(90, 0, 0)))
        x += 0.3
    for sy in (-1, 1):
        p.append(b("roller_leg", (0.14, 0.14, TOP - 0.28), (rx0 + 0.2, sy * 1.0, (TOP - 0.28) / 2), TEAL_DK, bevel=0.02))
    p += closed_box(rx0 + 1.1, 0, TOP, 1.3, 1.1, 0.8)
    # uprights, louvered bins, twin shelves, LED bar
    py = D / 2 - 0.15
    p += uprights(TEAL, 4.4, py)
    p += louvered_panel(-W / 2 + 0.4, W / 2 - 0.4, py, TOP + 0.25, TOP + 1.7)
    p += bins_on_panel(-3.0, 0.4, py - 0.03, TOP + 0.35, 2, 5, (BIN_BLUE, TEAL_DK, BIN_YEL))
    for z in (TOP + 2.6, TOP + 3.6):
        p.append(b("overhead_shelf", (W - 0.3, 1.1, 0.08), (0, py - 0.5, z), TEAL_DK, bevel=0.01))
        p.append(b("shelf_lip", (W - 0.3, 0.06, 0.16), (0, py - 1.03, z + 0.08), TEAL, bevel=0))
    p += closed_box(-2.4, py - 0.5, TOP + 2.64, 1.0, 0.8, 0.7)
    p += closed_box(-1.2, py - 0.5, TOP + 2.64, 0.9, 0.8, 0.55)
    p += closed_box(1.6, py - 0.5, TOP + 3.64, 1.1, 0.8, 0.6)
    p += roll_along_x(-0.4, py - 0.5, TOP + 3.9, 1.8, 0.26)
    p += light_bar(py - 0.5, TOP + 2.48, TEAL_DK)
    # monitor on an arm + barcode scanner
    mx, my = 1.9, py - 0.35
    p.append(b("arm_clamp", (0.2, 0.2, 0.4), (mx, py - 0.15, TOP + 1.95), DARK, bevel=0.02))
    p.append(tube("arm_a", (mx, py - 0.15, TOP + 2.1), (mx - 0.2, my - 0.6, TOP + 2.1), 0.05, DARK))
    p.append(b("monitor", (1.6, 0.1, 1.0), (mx - 0.2, my - 0.7, TOP + 2.0), DARK, bevel=0.04, seg=2))
    p.append(b("monitor_screen", (1.48, 0.02, 0.88), (mx - 0.2, my - 0.76, TOP + 2.0), SCREEN, bevel=0))
    for i in range(3):
        p.append(b("ui_row", (1.0 - i * 0.2, 0.01, 0.08), (mx - 0.35 + i * 0.1, my - 0.775, TOP + 2.25 - i * 0.2),
                   SCREEN_UI, bevel=0))
    p.append(b("ui_check", (0.2, 0.01, 0.2), (mx + 0.35, my - 0.775, TOP + 1.75), GREEN, bevel=0))
    p.append(b("scanner_cradle", (0.4, 0.4, 0.12), (2.9, -0.9, TOP + 0.06), DARK, bevel=0.03))
    p.append(b("scanner_body", (0.18, 0.3, 0.5), (2.9, -0.92, TOP + 0.37), DARK, bevel=0.04, seg=2))
    p.append(b("scanner_head", (0.26, 0.36, 0.2), (2.9, -1.0, TOP + 0.68), BIN_YEL, bevel=0.04, seg=2))
    # worktop tools
    p.append(b("tape_machine", (0.9, 0.7, 0.55), (-2.4, 0.25, TOP + 0.275), STEEL_DK, bevel=0.05, seg=2))
    p += tape_roll(-2.4, 0.25, TOP + 0.75)
    p.append(b("tape_machine_btn", (0.16, 0.04, 0.16), (-2.2, -0.12, TOP + 0.35), GREEN, bevel=0))
    p += scale_unit(-0.8, -0.5, TOP)
    p += label_printer(0.6, 0.35, TOP)
    p += closed_box(0.2, -0.95, TOP, 1.0, 0.7, 0.55)
    # anti-fatigue mat in front
    p.append(b("mat", (W - 1.0, 1.8, 0.06), (0, -D / 2 - 1.0, 0.03), MAT_MAT, bevel=0.03, seg=2))
    p.append(b("mat_edge", (W - 0.9, 0.1, 0.04), (0, -D / 2 - 1.92, 0.02), YEL, bevel=0.01))
    return finish(p, "pack_station_l4")


# ================================================================ build all
BUILDERS = {"pack_station_l1": level1, "pack_station_l2": level2, "pack_station_l3": level3,
            "pack_station_l4": level4}
only = [a for a in ARGS if a.startswith("--only=")]
only = only[0].split("=", 1)[1].split(",") if only else None
assets = {}
for name, fn in BUILDERS.items():
    if only is None or name in only:
        assets[name] = fn()
        print("BUILT", name, A.tris(assets[name]))

cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)
report = {}
for name, o in assets.items():
    report[name] = {"tris": A.tris(o), "hitbox_roblox": list(CATALOG.get(name, ()))}
    if "--no-turn" in ARGS:
        continue
    paths = A.turnaround([o], os.path.join(prev, name), cam)
    A.contact_sheet(paths, os.path.join(prev, name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)

sc = bpy.context.scene
if "--no-lineup" not in ARGS and len(assets) > 1:
    objs = list(assets.values())
    x = 0.0
    for o in objs:
        mn, mx = A.bounds([o])
        o.location.x = x - mn.x
        x += (mx.x - mn.x) + 1.0
    bpy.context.view_layer.update()
    for o in objs:
        o.location.x -= (x - 1.0) / 2
    bpy.context.view_layer.update()
    for o2 in sc.objects:
        if o2.type == "MESH":
            o2.hide_render = o2 not in objs
    mn, mx = A.bounds(objs)
    c = (mn + mx) / 2
    sc.render.resolution_x, sc.render.resolution_y = 1800, 700
    cam.data.lens = 60
    A.look_at(cam, c, -20, 16, max((mx - mn).x / 2 / 0.3, (mx - mn).z / 2 / 0.12) * 1.25)
    sc.render.filepath = os.path.join(prev, "pack_station_lineup.png")
    bpy.ops.render.render(write_still=True)
    for o in objs:
        o.location.x = 0
    bpy.context.view_layer.update()

with open(os.path.join(OUT, "pack_station_report.json"), "w") as f:
    json.dump(report, f, indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "pack_station.blend"))
print("REPORT", report)
