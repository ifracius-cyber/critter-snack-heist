"""Auctioneer starter house props: furnishes the real starter house's bedroom and living room.
These rooms are also the sets for opening cutscene shots 5-9 (Malkiel's flowchart): Mom in the living
room, then the player lying on his bed with his phone.

Conventions match the furniture packs: 1 unit = 1 stud, pivot bottom centre, front faces -Y (-> -Z in
Roblox), every model fits inside its SIZES box (Roblox X, height, depth). Wall pieces (WALL) have their
back on +Y so they sit flush on a wall.

    blender --background --factory-startup --python build_home_props.py -- --out <dir>            renders
    blender --background --factory-startup --python build_home_props.py -- --out <dir> --export   + LOD1 + FBX
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import auc_common as A  # noqa: E402

OUT, EXPORT, _ = A.args()
A.reset()

SIZES = {
    # bedroom
    "home_bed_single": (4.6, 3.4, 8.2),
    "home_nightstand": (2.0, 2.3, 1.8),
    "home_table_lamp": (1.3, 2.0, 1.3),
    "home_dresser": (4.2, 3.6, 2.0),
    "home_backpack": (1.7, 2.1, 1.1),
    "home_red_cap": (1.2, 0.65, 1.55),
    "home_phone": (0.5, 0.07, 0.95),
    # living room
    "home_sofa": (7.6, 3.4, 3.3),
    "home_armchair": (3.4, 3.5, 3.3),
    "home_coffee_table": (4.2, 1.4, 2.4),
    "home_bookshelf": (4.0, 7.0, 1.4),
    "home_floor_lamp": (1.7, 6.6, 1.7),
    "home_side_table": (1.7, 2.1, 1.7),
    "home_tv_stand": (6.0, 5.2, 1.6),
    "home_rug": (10.0, 0.08, 7.0),
}
WALL = {"home_dresser", "home_bookshelf", "home_tv_stand"}

# ---------------------------------------------------------------- materials (warm, cartoony, basic)
OAK = A.mat("wood_oak", "#C68A52", rough=0.55)
OAK_DK = A.mat("wood_oak_dark", "#9C6638", rough=0.55)
WALNUT = A.mat("wood_walnut", "#7A4B2C", rough=0.55)
SHEET = A.mat("sheet_white", "#F4F1EA", rough=0.85)
PILLOW = A.mat("pillow", "#FFFFFF", rough=0.85)
PLAID_A = A.mat("plaid_navy", "#3E4F86", rough=0.95)
PLAID_B = A.mat("plaid_slate", "#6C7FB8", rough=0.95)
PLAID_C = A.mat("plaid_red", "#C0453F", rough=0.95)
SHADE = A.mat("lamp_shade", "#FFE6B0", rough=0.7, emit=0.6)
BULB = A.mat("lamp_bulb", "#FFD27A", emit=4.0)
LAMP_BASE = A.mat("lamp_base", "#E8A65A", rough=0.35)
BRASS = A.mat("brass", "#D9AE4E", rough=0.3, metal=0.9)
FABRIC_SOFA = A.mat("fabric_sofa", "#7FA86A", rough=0.95)
FABRIC_SOFA_DK = A.mat("fabric_sofa_dark", "#638C50", rough=0.95)
FABRIC_CHAIR = A.mat("fabric_chair", "#C9673F", rough=0.95)
FABRIC_CHAIR_DK = A.mat("fabric_chair_dark", "#A9532F", rough=0.95)
CUSHION_Y = A.mat("cushion_yellow", "#F2C14E", rough=0.9)
CUSHION_P = A.mat("cushion_pink", "#E98BA8", rough=0.9)
RUG_A = A.mat("rug_cream", "#EADBC0", rough=0.95)
RUG_B = A.mat("rug_terracotta", "#C8734F", rough=0.95)
RUG_C = A.mat("rug_teal", "#4F9C98", rough=0.95)
BLACK = A.mat("black", "#22252C", rough=0.5)
SCREEN_OFF = A.mat("screen_off", "#1B2230", rough=0.15)
PHONE_SCREEN = A.mat("phone_screen", "#8FD3FF", emit=2.5)
PHONE_UI = A.mat("phone_ui", "#B28CFF", emit=2.0)
CAP_RED = A.mat("cap_red", "#D63A33", rough=0.75)
CAP_DK = A.mat("cap_red_dark", "#A82A25", rough=0.75)
PACK = A.mat("pack_charcoal", "#3A3F4A", rough=0.85)
PACK_RED = A.mat("pack_red", "#C83A35", rough=0.85)
ZIP = A.mat("zipper", "#B8BEC6", rough=0.3, metal=0.8)
BOOKS = [A.mat("book_" + c, h, rough=0.7) for c, h in
         (("red", "#D0503F"), ("blue", "#3F6FC4"), ("green", "#4FA765"), ("yellow", "#F0C24A"),
          ("purple", "#8B5FC9"), ("cream", "#EADCC0"), ("teal", "#3BA3A0"))]
PLANT_POT = A.mat("pot_white", "#F2F0EA", rough=0.4)
LEAF = A.mat("leaf", "#5CC46A", rough=0.6)
LEAF_DK = A.mat("leaf_dark", "#3FA352", rough=0.6)
FRAME_GOLD = A.mat("frame_gold", "#E6B84A", rough=0.35, metal=0.6)
PHOTO = A.mat("photo", "#9AD7FF", rough=0.4)
MUG = A.mat("mug_white", "#F4F2EC", rough=0.35)
KNOB = A.mat("knob", "#F1E3C8", rough=0.4)


def shade(o, angle=40):
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


def tube(name, p0, p1, r, material, verts=10):
    v0, v1 = A.Vector(p0), A.Vector(p1)
    d = v1 - v0
    o = A.cyl(name, r, d.length, material=material, verts=verts)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.location = (v0 + v1) / 2
    A.apply_tf(o)
    return o


def finish(parts, name):
    o = A.join(parts, name)
    W, H, D = SIZES[name]
    mn, mx = A.bounds([o])
    size = mx - mn
    s = min(1.0, W / size.x, D / size.y, H / size.z)
    if s < 1.0:
        o.scale = (s, s, s)
        A.apply_tf(o)
    A.to_floor(o)
    size = size * s
    if name in WALL:
        o.location = (0, D / 2 - size.y / 2, 0)
        A.apply_tf(o)
    o["scale_fit"] = s
    shade(o)
    return o


def soft(name, size, loc, material, r=0.25, seg=4, rot=(0, 0, 0)):
    """Pillowy rounded box (cushions, mattress, blanket)."""
    return A.box(name, size, loc=loc, material=material, bevel=min(r, min(size) / 2 - 0.01), seg=seg, rot=rot)


def plant(x, y, z, s=1.0):
    p = [A.cyl("pot", 0.24 * s, 0.38 * s, loc=(x, y, z + 0.19 * s), material=PLANT_POT, verts=14, r2=0.18 * s)]
    for i in range(7):
        a = math.radians(i * 51)
        p.append(A.sphere("leaf", 0.17 * s, loc=(x + 0.14 * s * math.cos(a), y + 0.14 * s * math.sin(a),
                                                  z + (0.55 + 0.1 * (i % 3)) * s),
                          material=LEAF if i % 2 else LEAF_DK, seg=10, rings=6, scale=(1, 0.6, 1.6)))
    return p


def drawer_front(x, y, z, w, h, mat_front, mat_knob, knobs=1):
    p = [A.box("drawer", (w, 0.08, h), loc=(x, y, z), material=mat_front, bevel=0.04, seg=2)]
    for k in range(knobs):
        kx = x if knobs == 1 else x + (k - 0.5) * w * 0.5
        p.append(A.sphere("knob", 0.08, loc=(kx, y - 0.08, z), material=mat_knob, seg=10, rings=6))
    return p


# ================================================================ BEDROOM
def bed_single():
    W, H, D = SIZES["home_bed_single"]
    fz = 0.75  # frame rail height
    p = []
    for sx in (-1, 1):
        p.append(A.box("rail", (0.28, D - 0.6, 0.55), loc=(sx * (W / 2 - 0.14), 0, fz), material=OAK, bevel=0.06))
        for sy in (-1, 1):
            p.append(A.box("leg", (0.36, 0.36, fz + 0.3), loc=(sx * (W / 2 - 0.18), sy * (D / 2 - 0.25), (fz + 0.3) / 2),
                           material=OAK_DK, bevel=0.06))
    p.append(soft("headboard", (W, 0.35, H - 0.1), (0, D / 2 - 0.18, (H - 0.1) / 2 + 0.1), OAK, r=0.15))
    p.append(soft("head_panel", (W - 0.8, 0.1, H - 1.6), (0, D / 2 - 0.4, H / 2 + 0.25), OAK_DK, r=0.06))
    p.append(soft("footboard", (W, 0.3, 1.25), (0, -D / 2 + 0.15, 0.65), OAK, r=0.12))
    p.append(soft("mattress", (W - 0.5, D - 0.9, 0.75), (0, 0.05, fz + 0.6), SHEET, r=0.25))
    p.append(soft("pillow", (W - 1.3, 1.2, 0.45), (0, D / 2 - 1.15, fz + 1.15), PILLOW, r=0.22, seg=5, rot=(-8, 0, 0)))
    bl = D - 3.0
    by = -D / 2 + 0.45 + bl / 2
    p.append(soft("blanket", (W - 0.3, bl, 0.2), (0, by, fz + 1.05), PLAID_A, r=0.09))
    for sx in (-1, 1):
        p.append(soft("drape", (0.12, bl, 0.7), (sx * (W / 2 - 0.18), by, fz + 0.72), PLAID_A, r=0.05))
    p.append(soft("drape_foot", (W - 0.3, 0.12, 0.6), (0, by - bl / 2 - 0.02, fz + 0.78), PLAID_A, r=0.05))
    p.append(soft("fold", (W - 0.25, 0.55, 0.28), (0, by + bl / 2 - 0.1, fz + 1.15), PLAID_B, r=0.12))
    top = fz + 1.16
    for i in range(4):
        y = by - bl / 2 + 0.75 + i * (bl - 1.0) / 3
        p.append(A.box("band_x", (W - 0.32, 0.38, 0.02), loc=(0, y, top), material=PLAID_B))
        p.append(A.box("red_x", (W - 0.32, 0.06, 0.03), loc=(0, y + 0.3, top + 0.005), material=PLAID_C))
        for sx in (-1, 1):
            p.append(A.box("band_side", (0.02, 0.38, 0.62), loc=(sx * (W / 2 - 0.115), y, fz + 0.74), material=PLAID_B))
    for xs in (-1.25, 0, 1.25):
        p.append(A.box("band_y", (0.38, bl - 0.05, 0.025), loc=(xs, by, top + 0.002), material=PLAID_B))
        p.append(A.box("red_y", (0.06, bl - 0.05, 0.035), loc=(xs + 0.3, by, top + 0.006), material=PLAID_C))
    return finish(p, "home_bed_single")


def nightstand():
    W, H, D = SIZES["home_nightstand"]
    W = W - 0.12  # knob depth / bevel margin
    p = [soft("top", (W, D, 0.16), (0, 0, H - 0.08), OAK, r=0.06)]
    p.append(A.box("body", (W - 0.14, D - 0.14, H - 0.55), loc=(0, 0.02, (H - 0.55) / 2 + 0.35), material=OAK_DK, bevel=0.04))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.cyl("leg", 0.09, 0.4, loc=(sx * (W / 2 - 0.2), sy * (D / 2 - 0.2), 0.2), material=OAK, verts=10,
                           r2=0.07))
    p += drawer_front(0, -D / 2 + 0.06, H - 0.55, W - 0.35, 0.55, OAK, KNOB)
    p.append(A.box("cubby", (W - 0.35, 0.05, 0.6), loc=(0, -D / 2 + 0.3, 0.75), material=WALNUT))
    p.append(A.box("book", (0.9, 0.7, 0.18), loc=(0.1, -0.1, 0.53), material=BOOKS[1], bevel=0.02))
    return finish(p, "home_nightstand")


def table_lamp():
    p = [A.cyl("base", 0.42, 0.12, loc=(0, 0, 0.06), material=BRASS, verts=20),
         A.sphere("belly", 0.38, loc=(0, 0, 0.5), material=LAMP_BASE, seg=18, rings=10, scale=(1, 1, 1.05)),
         A.cyl("neck", 0.06, 0.45, loc=(0, 0, 1.0), material=BRASS, verts=10),
         A.sphere("bulb", 0.16, loc=(0, 0, 1.22), material=BULB, seg=12, rings=8),
         A.cyl("shade", 0.62, 0.75, loc=(0, 0, 1.55), material=SHADE, verts=24, r2=0.4),
         A.torus("shade_trim", 0.62, 0.03, loc=(0, 0, 1.18), material=LAMP_BASE, seg=24, rseg=6)]
    return finish(p, "home_table_lamp")


def dresser():
    W, H, D = SIZES["home_dresser"]
    H = H - 0.95  # decor on top fills the rest of the box
    p = [soft("top", (W, D, 0.18), (0, 0, H - 0.09), OAK, r=0.06)]
    p.append(A.box("body", (W - 0.12, D - 0.1, H - 0.5), loc=(0, 0.03, (H - 0.5) / 2 + 0.32), material=OAK_DK, bevel=0.04))
    p.append(A.box("plinth", (W - 0.2, D - 0.2, 0.32), loc=(0, 0.05, 0.16), material=WALNUT))
    dh = (H - 0.6) / 3
    for i in range(3):
        p += drawer_front(0, -D / 2 + 0.04, 0.37 + (i + 0.5) * dh, W - 0.35, dh - 0.1, OAK, KNOB, knobs=2)
    top = H
    p.append(A.box("frame", (0.85, 0.12, 0.7), loc=(-1.2, 0.3, top + 0.35), material=FRAME_GOLD, bevel=0.03, rot=(-8, 0, 0)))
    p.append(A.box("pic", (0.65, 0.02, 0.5), loc=(-1.2, 0.22, top + 0.36), material=PHOTO, rot=(-8, 0, 0)))
    p += plant(1.3, 0.2, top, 1.0)
    p.append(A.cyl("cup", 0.18, 0.35, loc=(0.2, 0.2, top + 0.175), material=BRASS, verts=14, r2=0.12))
    return finish(p, "home_dresser")


def backpack():
    p = [soft("body", (1.55, 0.85, 1.9), (0, 0.05, 0.95), PACK, r=0.38, seg=5)]
    p.append(soft("pocket", (1.15, 0.3, 0.9), (0, -0.42, 0.6), PACK_RED, r=0.14, seg=4))
    p.append(A.box("pocket_zip", (0.95, 0.04, 0.05), loc=(0, -0.58, 0.98), material=ZIP))
    p.append(A.box("top_zip", (0.8, 0.05, 0.05), loc=(0, -0.24, 1.86), material=ZIP, rot=(-40, 0, 0)))
    p.append(A.torus("handle", 0.22, 0.05, loc=(0, 0.2, 1.92), material=PACK_RED, seg=14, rseg=6, rot=(90, 0, 0)))
    for sx in (-1, 1):
        p.append(soft("strap", (0.26, 0.12, 1.5), (sx * 0.42, 0.5, 0.95), PACK_RED, r=0.05))
    return finish(p, "home_backpack")


def red_cap():
    crown = A.sphere("crown", 0.6, loc=(0, 0.08, 0.0), material=CAP_RED, seg=32, rings=16, scale=(1, 1.05, 0.95))
    cut = A.box("cut", (2, 2, 1), loc=(0, 0, -0.5))
    md = crown.modifiers.new("cut", "BOOLEAN")
    md.operation = "DIFFERENCE"
    md.object = cut
    A.apply_mods(crown)
    bpy.data.objects.remove(cut)
    p = [crown]
    brim = A.prism("brim", A.rounded_rect(1.1, 0.75, 0.35, 8), 0.06, CAP_DK, loc=(0, 0, 0))
    brim.rotation_euler = (math.radians(-10), 0, 0)
    brim.location = (0, -0.62, 0.1)
    A.apply_tf(brim)
    p.append(brim)
    p.append(A.sphere("button", 0.07, loc=(0, 0.08, 0.57), material=CAP_DK, seg=12, rings=6))
    # panel seams as raised ribs following the dome
    for i in range(6):
        a = math.radians(i * 60)
        pts = []
        for k in range(7):
            t = math.radians(8 + k * 13)
            r = 0.605 * math.sin(t)
            pts.append((r * math.cos(a), 0.08 + r * 1.05 * math.sin(a), 0.605 * 0.95 * math.cos(t)))
        for k in range(len(pts) - 1):
            p.append(tube("seam", pts[k], pts[k + 1], 0.014, CAP_DK, 5))
    # white front badge
    badge = A.cyl("badge", 0.16, 0.06, material=PILLOW, verts=20)
    badge.rotation_euler = (math.radians(65), 0, 0)
    badge.location = (0, 0.08 - 0.545, 0.3)
    A.apply_tf(badge)
    p.append(badge)
    p.append(A.torus("band", 0.6, 0.04, loc=(0, 0.08, 0.04), material=CAP_DK, seg=32, rseg=5))
    return finish(p, "home_red_cap")


def phone():
    W, H, D = SIZES["home_phone"]
    p = [A.prism("body", A.rounded_rect(W, D, 0.09, 5), 0.06, BLACK, loc=(0, 0, 0))]
    p.append(A.prism("screen", A.rounded_rect(W - 0.05, D - 0.06, 0.07, 5), 0.005, PHONE_SCREEN, loc=(0, 0, 0.06)))
    p.append(A.prism("notif", A.rounded_rect(W - 0.12, 0.16, 0.04, 4), 0.004, PHONE_UI, loc=(0, D / 2 - 0.2, 0.065)))
    p.append(A.prism("app", A.rounded_rect(0.12, 0.12, 0.03, 3), 0.004, PHONE_UI, loc=(-0.12, -0.1, 0.065)))
    p.append(A.prism("app2", A.rounded_rect(0.12, 0.12, 0.03, 3), 0.004, PHONE_UI, loc=(0.06, -0.1, 0.065)))
    return finish(p, "home_phone")


# ================================================================ LIVING ROOM
def sofa():
    W, H, D = SIZES["home_sofa"]
    p = [soft("base", (W, D - 0.2, 1.0), (0, 0.1, 0.75), FABRIC_SOFA_DK, r=0.2)]
    p.append(soft("back", (W - 0.2, 0.75, 2.2), (0, D / 2 - 0.4, 2.2), FABRIC_SOFA, r=0.35, seg=5))
    for sx in (-1, 1):
        p.append(soft("arm", (0.8, D - 0.2, 1.75), (sx * (W / 2 - 0.4), 0.1, 1.45), FABRIC_SOFA, r=0.35, seg=5))
    for i in range(2):
        cx = (i - 0.5) * (W - 1.6) / 2
        p.append(soft("seat", ((W - 1.7) / 2, D - 1.0, 0.55), (cx, -0.25, 1.5), FABRIC_SOFA, r=0.22, seg=5))
        p.append(soft("back_cush", ((W - 1.8) / 2, 0.6, 1.3), (cx, D / 2 - 1.0, 2.35), FABRIC_SOFA, r=0.25, seg=5,
                      rot=(-10, 0, 0)))
    for sx, m in ((-1, CUSHION_Y), (1, CUSHION_P)):
        p.append(soft("throw", (0.95, 0.35, 0.95), (sx * (W / 2 - 1.35), D / 2 - 1.5, 2.25), m, r=0.17, seg=4,
                      rot=(-15, 0, sx * 12)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.cyl("leg", 0.1, 0.25, loc=(sx * (W / 2 - 0.4), sy * (D / 2 - 0.45) + 0.1, 0.125), material=WALNUT,
                           verts=10, r2=0.07))
    return finish(p, "home_sofa")


def armchair():
    W, H, D = SIZES["home_armchair"]
    p = [soft("base", (W, D - 0.2, 0.95), (0, 0.1, 0.75), FABRIC_CHAIR_DK, r=0.2)]
    p.append(soft("back", (W - 0.3, 0.7, 2.3), (0, D / 2 - 0.4, 2.2), FABRIC_CHAIR, r=0.35, seg=5))
    for sx in (-1, 1):
        p.append(soft("wing", (0.45, 0.9, 1.3), (sx * (W / 2 - 0.4), D / 2 - 0.6, 2.75), FABRIC_CHAIR, r=0.2, seg=4))
        p.append(soft("arm", (0.7, D - 0.3, 1.6), (sx * (W / 2 - 0.35), 0.1, 1.4), FABRIC_CHAIR, r=0.32, seg=5))
    p.append(soft("seat", (W - 1.4, D - 1.0, 0.55), (0, -0.25, 1.45), FABRIC_CHAIR, r=0.22, seg=5))
    p.append(soft("cushion", (1.0, 0.35, 0.9), (0, D / 2 - 1.05, 2.15), CUSHION_Y, r=0.16, seg=4, rot=(-12, 0, 0)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.cyl("leg", 0.1, 0.25, loc=(sx * (W / 2 - 0.35), sy * (D / 2 - 0.4) + 0.1, 0.125), material=WALNUT,
                           verts=10, r2=0.07))
    return finish(p, "home_armchair")


def coffee_table():
    W, H, D = SIZES["home_coffee_table"]
    H = H - 0.3  # mug on top fills the rest
    p = [soft("top", (W, D, 0.2), (0, 0, H - 0.1), OAK, r=0.08)]
    p.append(A.box("shelf", (W - 0.6, D - 0.5, 0.1), loc=(0, 0, 0.35), material=OAK_DK))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.box("leg", (0.22, 0.22, H - 0.2), loc=(sx * (W / 2 - 0.3), sy * (D / 2 - 0.3), (H - 0.2) / 2),
                           material=WALNUT, bevel=0.04))
    p.append(A.box("magazine", (1.0, 0.75, 0.05), loc=(-1.0, 0.1, H + 0.025), material=BOOKS[3], rot=(0, 0, 12)))
    p.append(A.cyl("mug", 0.15, 0.3, loc=(0.9, -0.2, H + 0.15), material=MUG, verts=14))
    p.append(A.torus("mug_h", 0.08, 0.025, loc=(1.06, -0.2, H + 0.15), material=MUG, seg=12, rseg=6, rot=(90, 0, 0)))
    p.append(A.box("remote", (0.25, 0.7, 0.08), loc=(0.2, 0.4, H + 0.04), material=BLACK, bevel=0.03, rot=(0, 0, -20)))
    return finish(p, "home_coffee_table")


def bookshelf():
    W, H, D = SIZES["home_bookshelf"]
    t = 0.18
    p = [A.box("back", (W, 0.08, H), loc=(0, D / 2 - 0.04, H / 2), material=WALNUT)]
    for sx in (-1, 1):
        p.append(A.box("side", (t, D, H), loc=(sx * (W / 2 - t / 2), 0, H / 2), material=OAK, bevel=0.04))
    n = 5
    for i in range(n + 1):
        z = 0.25 + i * (H - 0.45) / n
        p.append(A.box("shelf", (W - 2 * t, D - 0.1, t), loc=(0, 0.05, z), material=OAK, bevel=0.03))
    p.append(A.box("kick", (W - 2 * t, 0.1, 0.25), loc=(0, -D / 2 + 0.1, 0.12), material=OAK_DK))
    x0 = -W / 2 + t + 0.05
    for i in range(n):
        z0 = 0.25 + i * (H - 0.45) / n + t / 2
        x = x0
        k = 0
        limit = W / 2 - t - 0.1 - (1.1 if i in (1, 3) else 0)
        while x < limit - 0.2:
            bw = 0.16 + 0.07 * ((k * 7 + i * 3) % 4)
            bh = 0.85 + 0.12 * ((k * 5 + i) % 4)
            if x + bw > limit:
                break
            p.append(A.box("book", (bw, D - 0.45, bh), loc=(x + bw / 2, 0.08, z0 + bh / 2),
                           material=BOOKS[(k * 3 + i * 2) % len(BOOKS)], bevel=0.015))
            x += bw + 0.02
            k += 1
        if i == 1:
            p += plant(W / 2 - t - 0.6, 0.05, z0, 1.0)
        if i == 3:
            p.append(A.box("frame", (0.8, 0.1, 0.65), loc=(W / 2 - t - 0.6, 0.0, z0 + 0.34), material=FRAME_GOLD,
                           bevel=0.03, rot=(-8, 0, 0)))
            p.append(A.box("pic", (0.6, 0.02, 0.45), loc=(W / 2 - t - 0.6, -0.08, z0 + 0.35), material=PHOTO,
                           rot=(-8, 0, 0)))
    return finish(p, "home_bookshelf")


def floor_lamp():
    H = SIZES["home_floor_lamp"][1]
    p = [A.cyl("base", 0.6, 0.12, loc=(0, 0, 0.06), material=BRASS, verts=20),
         A.cyl("base_top", 0.35, 0.1, loc=(0, 0, 0.16), material=BRASS, verts=20),
         A.cyl("pole", 0.06, H - 1.3, loc=(0, 0, (H - 1.3) / 2 + 0.2), material=BRASS, verts=10),
         A.sphere("bulb", 0.18, loc=(0, 0, H - 1.05), material=BULB, seg=12, rings=8),
         A.cyl("shade", 0.82, 1.05, loc=(0, 0, H - 0.55), material=SHADE, verts=24, r2=0.55),
         A.torus("trim", 0.82, 0.035, loc=(0, 0, H - 1.07), material=LAMP_BASE, seg=24, rseg=6)]
    return finish(p, "home_floor_lamp")


def side_table():
    W, H, D = SIZES["home_side_table"]
    H = H - 0.75  # plant on top fills the rest
    p = [A.cyl("top", W / 2, 0.16, loc=(0, 0, H - 0.08), material=OAK, verts=24),
         A.cyl("stem", 0.12, H - 0.3, loc=(0, 0, (H - 0.3) / 2 + 0.1), material=WALNUT, verts=12)]
    for i in range(3):
        a = math.radians(90 + i * 120)
        p.append(tube("foot", (0, 0, 0.3), (0.7 * math.cos(a), 0.7 * math.sin(a), 0.05), 0.07, WALNUT, 8))
    p += plant(0.25, 0.2, H, 0.85)
    p.append(A.box("coaster_book", (0.6, 0.45, 0.14), loc=(-0.3, -0.15, H + 0.07), material=BOOKS[0], bevel=0.02))
    return finish(p, "home_side_table")


def tv_stand():
    W, H, D = SIZES["home_tv_stand"]
    sh = 1.8
    p = [soft("top", (W, D, 0.15), (0, 0, sh - 0.075), OAK, r=0.05)]
    p.append(A.box("body", (W - 0.1, D - 0.1, sh - 0.4), loc=(0, 0.03, (sh - 0.4) / 2 + 0.25), material=OAK_DK, bevel=0.04))
    for sx in (-1, 1):
        p += drawer_front(sx * (W / 2 - 1.15), -D / 2 + 0.05, sh / 2 + 0.05, 1.9, sh - 0.65, OAK, KNOB)
    p.append(A.box("cubby", (1.6, 0.05, sh - 0.7), loc=(0, -D / 2 + 0.35, sh / 2 + 0.05), material=WALNUT))
    p.append(A.box("console", (1.1, 0.8, 0.25), loc=(0, 0.0, sh / 2 - 0.25), material=BLACK, bevel=0.05))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.box("leg", (0.18, 0.18, 0.25), loc=(sx * (W / 2 - 0.3), sy * (D / 2 - 0.3), 0.125), material=WALNUT))
    tw, th = 4.6, 2.7
    p.append(A.box("tv_foot", (1.4, 0.6, 0.08), loc=(0, 0.1, sh + 0.04), material=BLACK, bevel=0.03))
    p.append(A.box("tv_neck", (0.25, 0.12, 0.45), loc=(0, 0.2, sh + 0.3), material=BLACK))
    p.append(A.box("tv", (tw, 0.18, th), loc=(0, 0.12, sh + 0.45 + th / 2), material=BLACK, bevel=0.05, seg=2))
    p.append(A.box("tv_screen", (tw - 0.2, 0.02, th - 0.2), loc=(0, 0.02, sh + 0.45 + th / 2), material=SCREEN_OFF))
    return finish(p, "home_tv_stand")


def rug():
    W, H, D = SIZES["home_rug"]
    p = [A.prism("rug", A.rounded_rect(W, D, 0.5, 6), 0.03, RUG_B, loc=(0, 0, 0))]
    p.append(A.prism("field", A.rounded_rect(W - 0.8, D - 0.8, 0.35, 6), 0.02, RUG_A, loc=(0, 0, 0.03)))
    p.append(A.prism("diamond", [(0, 2.0), (2.8, 0), (0, -2.0), (-2.8, 0)], 0.02, RUG_C, loc=(0, 0, 0.05)))
    p.append(A.prism("dot", A.circle_pts(0.55, 20), 0.01, RUG_B, loc=(0, 0, 0.07)))
    for sx in (-1, 1):
        for i in range(14):
            p.append(A.box("fringe", (0.22, 0.06, 0.02), loc=(sx * (W / 2 - 0.12), -D / 2 + 0.5 + i * (D - 1.0) / 13, 0.01),
                           material=RUG_A))
    return finish(p, "home_rug")


builders = [bed_single, nightstand, table_lamp, dresser, backpack, red_cap, phone,
            sofa, armchair, coffee_table, bookshelf, floor_lamp, side_table, tv_stand, rug]
assets = [b() for b in builders]

cam = A.setup_render(520)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)
report = {}
for o in assets:
    mn, mx = A.bounds([o])
    W, H, D = SIZES[o.name]
    sz = mx - mn
    report[o.name] = {"tris": A.tris(o), "size_xyz_blender": [round(v, 3) for v in sz],
                      "box_roblox": [W, H, D], "scale_fit": round(o.get("scale_fit", 1.0), 3),
                      "fits": sz.x <= W + 1e-3 and sz.y <= D + 1e-3 and sz.z <= H + 1e-3,
                      "min_z": round(mn.z, 4), "max_y": round(mx.y, 4)}
    paths = A.turnaround([o], os.path.join(prev, o.name), cam)
    A.contact_sheet(paths, os.path.join(prev, o.name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)


def lineup(objs, fname, dist, tz):
    x, gap = 0.0, 0.8
    for o in objs:
        mn, mx = A.bounds([o])
        w = mx.x - mn.x
        o.location.x = x + w / 2
        x += w + gap
    for o in objs:
        o.location.x -= x / 2
        o.hide_render = False
    hidden = [o for o in assets if o not in objs]
    for o in hidden:
        o.hide_render = True
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 2000, 700
    cam.data.lens = 50
    A.look_at(cam, A.Vector((0, 0, tz)), -12, 16, dist)
    sc.render.filepath = os.path.join(prev, fname)
    bpy.ops.render.render(write_still=True)
    for o in objs:
        o.location.x = 0
    for o in hidden:
        o.hide_render = False


lineup(assets[:7], "bedroom_lineup.png", 40, 1.6)
lineup(assets[7:], "living_lineup.png", 78, 2.6)

if EXPORT:
    fbxdir = os.path.join(OUT, "fbx")
    os.makedirs(fbxdir, exist_ok=True)
    for o in assets:
        lod = A.make_lod(o, 0.35)
        report[o.name]["lod1_tris"] = A.tris(lod)
        A.export_fbx([o], os.path.join(fbxdir, o.name + ".fbx"))
        A.export_fbx([lod], os.path.join(fbxdir, o.name + "_LOD1.fbx"))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "home_props.blend"))
with open(os.path.join(OUT, "home_props_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
