"""Auctioneer opening cutscene, shots 1-2 (Malkiel's flowchart): the fast-food kitchen where the player gets
fired, and the rainy back alley behind it. One small hidden set: walls, floor tiles, back door frame and brick
alley walls are Studio parts; these are the detailed props. The bike ride home reuses the starter bicycle
(vehicles/build_bike.py).

Same conventions as the other packs: 1 unit = 1 stud, pivot bottom centre, front faces -Y (-> -Z in Roblox),
every model fits inside its SIZES box (Roblox X, height, depth). WALL pieces have their back on +Y; CEILING
pieces have their top at the box top (hang from the ceiling). Light pieces get a SpotLight in Studio.

    blender --background --factory-startup --python build_cutscene_restaurant.py -- --out <abs dir>
    blender --background --factory-startup --python build_cutscene_restaurant.py -- --out <abs dir> --export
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
    "rest_pizza_oven": (6.0, 6.0, 4.6),
    "rest_prep_counter": (7.0, 3.6, 2.8),
    "rest_wall_shelf": (5.0, 3.2, 1.4),
    "rest_pendant_lamp": (1.8, 3.0, 1.8),
    "rest_back_door": (4.6, 8.4, 0.5),
    "alley_dumpster": (6.6, 4.8, 3.8),
    "alley_trash_bags": (3.4, 2.0, 2.6),
    "alley_wall_lamp": (1.2, 1.5, 1.4),
}
WALL = {"rest_wall_shelf", "rest_back_door", "alley_wall_lamp"}
CEILING = {"rest_pendant_lamp"}

# ---------------------------------------------------------------- materials
STEEL = A.mat("steel", "#B8C0C8", rough=0.3, metal=0.85)
STEEL_DK = A.mat("steel_dark", "#7F8892", rough=0.35, metal=0.8)
CHROME = A.mat("chrome", "#DDE3EA", rough=0.15, metal=0.95)
BLACK = A.mat("black", "#22252C", rough=0.5)
BRICK = A.mat("oven_brick", "#B5533C", rough=0.85)
BRICK_DK = A.mat("oven_brick_dark", "#8E3E2C", rough=0.85)
MORTAR = A.mat("mortar", "#E3D3BE", rough=0.9)
FIRE = A.mat("fire", "#FF8A2A", emit=6.0)
EMBER = A.mat("ember", "#FFC94A", emit=4.0)
SOOT = A.mat("soot", "#2A2220", rough=0.9)
WOOD = A.mat("wood_peel", "#C68A52", rough=0.6)
PIZZA_BOX = A.mat("pizza_box", "#F2E2C4", rough=0.8)
BOX_RED = A.mat("box_red", "#D63A33", rough=0.6)
DOUGH = A.mat("dough", "#F6E1B5", rough=0.7)
SAUCE = A.mat("sauce", "#D2412C", rough=0.4)
CHEESE = A.mat("cheese", "#FFD36B", rough=0.5)
PEPPERONI = A.mat("pepperoni", "#A8322A", rough=0.5)
CAN_A = A.mat("can_red", "#E0503F", rough=0.35, metal=0.4)
CAN_B = A.mat("can_green", "#4FA765", rough=0.35, metal=0.4)
CAN_C = A.mat("can_yellow", "#F0C24A", rough=0.35, metal=0.4)
SHADE_RED = A.mat("shade_red", "#C8352F", rough=0.4)
BULB = A.mat("bulb", "#FFD27A", emit=4.0)
DOOR_RED = A.mat("door_maroon", "#7E2E2A", rough=0.5)
DOOR_FR = A.mat("door_frame", "#5A2320", rough=0.5)
GLASS = A.mat("door_glass", "#FFE3A8", emit=0.8, rough=0.1)
SIGN = A.mat("sign_white", "#F4F2EC", rough=0.6)
SIGN_TXT = A.mat("sign_red", "#C8352F", rough=0.6)
DUMP = A.mat("dumpster_green", "#3F7F5A", rough=0.55, metal=0.2)
DUMP_DK = A.mat("dumpster_dark", "#2F6146", rough=0.55, metal=0.2)
LID = A.mat("lid_black", "#2B2F36", rough=0.7)
RUBBER = A.mat("rubber", "#15171C", rough=0.9)
BAG = A.mat("trash_bag", "#2C3038", rough=0.25)
BAG_HI = A.mat("trash_bag_hi", "#3B414C", rough=0.25)
TIE = A.mat("bag_tie", "#F0C24A", rough=0.5)
CAGE = A.mat("cage", "#2E3440", rough=0.5, metal=0.4)
WARM_GLASS = A.mat("warm_glass", "#FFE6B0", emit=3.0)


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


def text_mesh(name, body, size, depth, material, loc, rot=(90, 0, 0)):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    tmp = A.link(bpy.data.objects.new(name + "_tmp", cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    o = A.link(bpy.data.objects.new(name, me))
    o.data.materials.clear()
    o.data.materials.append(material)
    A.place(o, loc, rot)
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
    elif name in CEILING:
        o.location = (0, 0, H - size.z)
        A.apply_tf(o)
    o["scale_fit"] = s
    shade(o)
    return o


def turned(o, deg, loc):
    o.rotation_euler = (0, 0, math.radians(deg))
    o.location = loc
    A.apply_tf(o)
    return o


def pizza(x, y, z, r=0.75):
    p = [A.cyl("crust", r, 0.1, loc=(x, y, z + 0.05), material=DOUGH, verts=24),
         A.cyl("sauce", r - 0.08, 0.02, loc=(x, y, z + 0.11), material=SAUCE, verts=24),
         A.cyl("cheese", r - 0.14, 0.02, loc=(x, y, z + 0.13), material=CHEESE, verts=24)]
    for i in range(5):
        a = math.radians(i * 72 + 10)
        p.append(A.cyl("pep", 0.11, 0.02, loc=(x + 0.42 * r * math.cos(a), y + 0.42 * r * math.sin(a), z + 0.15),
                       material=PEPPERONI, verts=12))
    return p


def pizza_boxes(x, y, z, n, w=1.6):
    p = []
    for i in range(n):
        deg = (i % 3 - 1) * 5
        p.append(turned(A.box("pbox", (w, w, 0.22), material=PIZZA_BOX, bevel=0.02), deg, (x, y, z + 0.11 + i * 0.23)))
        p.append(turned(A.box("pbox_logo", (w * 0.5, w * 0.5, 0.01), material=BOX_RED), deg,
                        (x, y, z + 0.225 + i * 0.23)))
    return p


# ---------------------------------------------------------------- 1. pizza oven (the warm glow in shot 1)
def pizza_oven():
    W, H, D = SIZES["rest_pizza_oven"]
    sh = 2.6  # stand height
    p = [A.box("stand_top", (W, D, 0.25), loc=(0, 0, sh - 0.125), material=STEEL, bevel=0.05)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.box("stand_leg", (0.25, 0.25, sh - 0.25), loc=(sx * (W / 2 - 0.25), sy * (D / 2 - 0.25),
                                                                    (sh - 0.25) / 2), material=STEEL_DK))
    p.append(A.box("stand_shelf", (W - 0.4, D - 0.4, 0.12), loc=(0, 0, 0.6), material=STEEL))
    for i in range(4):  # firewood stacked under the oven
        p.append(A.cyl("log", 0.22, D - 1.0, loc=(-1.5 + i * 0.5, 0, 0.88), material=WOOD, verts=10, rot=(90, 0, 0)))
    for i in range(3):
        p.append(A.cyl("log", 0.22, D - 1.0, loc=(-1.25 + i * 0.5, 0, 1.28), material=WOOD, verts=10, rot=(90, 0, 0)))
    dome = A.sphere("dome", 2.7, loc=(0, 0.2, sh), material=BRICK, seg=28, rings=14, scale=(1, 0.8, 0.85))
    cut = A.box("cut", (8, 8, 4), loc=(0, 0, sh - 2))
    md = dome.modifiers.new("cut", "BOOLEAN")
    md.operation = "DIFFERENCE"
    md.object = cut
    A.apply_mods(dome)
    bpy.data.objects.remove(cut)
    p.append(dome)
    for k in range(1, 4):  # mortar courses
        t = k * 0.25 * math.pi / 2
        ring = A.torus("course", 2.71 * math.cos(t), 0.035, material=MORTAR, seg=28, rseg=4)
        ring.scale = (1, 0.8, 1)  # follow the squashed dome
        ring.location = (0, 0.2, sh + 2.3 * math.sin(t))
        A.apply_tf(ring)
        p.append(ring)
    mouth_w, mouth_h = 1.8, 1.2
    # entrance vault: a short brick tunnel sticking out of the dome, cream mortar arch on its face
    p.append(A.prism("vault", A.rounded_rect(mouth_w + 0.6, mouth_h + 0.6, 0.7, 10), 0.75, BRICK_DK,
                     loc=(0, -1.6, sh + (mouth_h + 0.6) / 2), rot=(90, 0, 0)))
    p.append(A.prism("arch_trim", A.rounded_rect(mouth_w + 0.8, mouth_h + 0.75, 0.75, 10), 0.08, MORTAR,
                     loc=(0, -2.33, sh + (mouth_h + 0.75) / 2 - 0.02), rot=(90, 0, 0)))
    p.append(A.prism("mouth", A.rounded_rect(mouth_w, mouth_h, 0.5, 10), 0.04, SOOT,
                     loc=(0, -2.40, sh + mouth_h / 2 + 0.12), rot=(90, 0, 0)))
    p.append(A.box("hearth_lip", (mouth_w + 0.7, 0.5, 0.12), loc=(0, -2.45, sh + 0.06), material=MORTAR, bevel=0.03))
    for i, (fx, fh) in enumerate(((-0.45, 0.55), (0, 0.75), (0.45, 0.5))):
        p.append(A.cyl("flame", 0.24, fh, loc=(fx, -2.5, sh + 0.14 + fh / 2), material=EMBER if i == 1 else FIRE,
                       verts=10, r2=0.02))
    p.append(A.cyl("flue", 0.35, 1.6, loc=(0, 0.6, sh + 2.6), material=STEEL_DK, verts=16))
    p.append(A.cyl("flue_cap", 0.45, 0.12, loc=(0, 0.6, sh + 3.45), material=STEEL_DK, verts=16))
    p.append(tube("peel_handle", (W / 2 - 0.3, -1.6, 0.1), (W / 2 - 0.3, -1.9, 3.6), 0.06, WOOD, 8))
    p.append(A.prism("peel", A.rounded_rect(0.9, 1.0, 0.3, 6), 0.04, WOOD, loc=(W / 2 - 0.3, -1.95, 4.05),
                     rot=(90, 0, 90)))
    return finish(p, "rest_pizza_oven")


# ---------------------------------------------------------------- 2. stainless prep counter
def prep_counter():
    W, H, D = SIZES["rest_prep_counter"]
    ch = 2.9
    p = [A.box("top", (W, D, 0.14), loc=(0, 0, ch - 0.07), material=STEEL, bevel=0.03)]
    p.append(A.box("backsplash", (W, 0.1, 0.4), loc=(0, D / 2 - 0.05, ch + 0.2), material=STEEL))
    p.append(A.box("undershelf", (W - 0.3, D - 0.3, 0.1), loc=(0, 0, 0.55), material=STEEL))
    for sx in (-1, 0, 1):
        for sy in (-1, 1):
            p.append(A.cyl("leg", 0.08, ch - 0.14, loc=(sx * (W / 2 - 0.2), sy * (D / 2 - 0.2), (ch - 0.14) / 2),
                           material=STEEL_DK, verts=10))
            p.append(A.cyl("foot", 0.12, 0.08, loc=(sx * (W / 2 - 0.2), sy * (D / 2 - 0.2), 0.04), material=BLACK,
                           verts=10))
    p.append(A.box("board", (1.8, 1.8, 0.08), loc=(-1.6, -0.2, ch + 0.04), material=WOOD, bevel=0.02))
    p += pizza(-1.6, -0.2, ch + 0.08, 0.75)
    for i in range(3):
        p.append(A.sphere("dough", 0.28, loc=(0.4 + i * 0.6, -0.4, ch + 0.2), material=DOUGH, seg=14, rings=8,
                          scale=(1, 1, 0.7)))
    for i, m in enumerate((SAUCE, CHEESE, PEPPERONI, CAN_B)):
        p.append(A.box("tub", (0.55, 0.5, 0.35), loc=(0.6 + i * 0.62, 0.65, ch + 0.175), material=STEEL, bevel=0.03))
        p.append(A.box("tub_fill", (0.47, 0.42, 0.04), loc=(0.6 + i * 0.62, 0.65, ch + 0.33), material=m))
    p += pizza_boxes(-2.2, 0, 0.6, 5)
    p += pizza_boxes(-0.4, 0, 0.6, 3)
    return finish(p, "rest_prep_counter")


# ---------------------------------------------------------------- 3. wall shelf with boxes + cans
def wall_shelf():
    W, H, D = SIZES["rest_wall_shelf"]
    p = []
    for z in (0.15, 1.7):
        p.append(A.box("shelf", (W, D, 0.1), loc=(0, 0, z), material=STEEL, bevel=0.02))
    for sx in (-1, 1):
        p.append(A.box("bracket", (0.08, D, 1.75), loc=(sx * (W / 2 - 0.3), 0, 0.95), material=STEEL_DK))
    p += pizza_boxes(-1.4, 0, 0.2, 5, w=1.25)
    for i, m in enumerate((CAN_A, CAN_A, CAN_C, CAN_B, CAN_C)):
        p.append(A.cyl("can", 0.24, 0.6, loc=(0.2 + i * 0.52, -0.05, 0.5), material=m, verts=16))
        p.append(A.cyl("can_lid", 0.24, 0.03, loc=(0.2 + i * 0.52, -0.05, 0.815), material=CHROME, verts=16))
    for i, m in enumerate((CAN_C, PIZZA_BOX, CAN_B)):
        h = 0.8 + 0.2 * i
        p.append(A.box("box", (0.9, 0.9, h), loc=(-1.6 + i * 1.1, 0, 1.75 + h / 2), material=m, bevel=0.03))
    return finish(p, "rest_wall_shelf")


# ---------------------------------------------------------------- 4. pendant lamp (hangs from ceiling)
def pendant_lamp():
    W, H, D = SIZES["rest_pendant_lamp"]
    p = [A.cyl("canopy", 0.3, 0.1, loc=(0, 0, H - 0.05), material=BLACK, verts=16),
         A.cyl("cord", 0.03, H - 1.0, loc=(0, 0, (H - 1.0) / 2 + 0.95), material=BLACK, verts=6),
         A.cyl("shade", 0.85, 0.75, loc=(0, 0, 0.55), material=SHADE_RED, verts=24, r2=0.18),
         A.cyl("cap", 0.2, 0.12, loc=(0, 0, 0.98), material=SHADE_RED, verts=16),
         A.sphere("bulb", 0.22, loc=(0, 0, 0.3), material=BULB, seg=14, rings=8),
         A.torus("rim", 0.85, 0.03, loc=(0, 0, 0.18), material=SHADE_RED, seg=24, rseg=5)]
    return finish(p, "rest_pendant_lamp")


# ---------------------------------------------------------------- 5. back door (kitchen side faces -Y)
def back_door():
    W, H, D = SIZES["rest_back_door"]
    dw, dh = 3.8, 7.8
    p = []
    for sx in (-1, 1):
        p.append(A.box("jamb", (0.4, D, H), loc=(sx * (W / 2 - 0.2), 0, H / 2), material=DOOR_FR, bevel=0.03))
    p.append(A.box("head", (W, D, 0.6), loc=(0, 0, H - 0.3), material=DOOR_FR, bevel=0.03))
    p.append(A.box("door", (dw, 0.25, dh), loc=(0, 0.05, dh / 2), material=DOOR_RED, bevel=0.04))
    p.append(A.box("window_fr", (1.3, 0.3, 1.6), loc=(0, 0.02, dh - 1.7), material=DOOR_FR, bevel=0.03))
    p.append(A.box("window", (1.05, 0.32, 1.35), loc=(0, 0.02, dh - 1.7), material=GLASS))
    p.append(A.box("kick", (dw - 0.3, 0.27, 0.9), loc=(0, 0.04, 0.6), material=STEEL))
    p.append(A.box("bar", (2.6, 0.18, 0.22), loc=(0, -0.2, 3.6), material=CHROME, bevel=0.06))
    for sx in (-1, 1):
        p.append(A.box("bar_mount", (0.2, 0.22, 0.4), loc=(sx * 1.35, -0.12, 3.6), material=STEEL_DK))
    p.append(A.box("sign", (1.7, 0.03, 0.55), loc=(0, -0.1, dh - 3.0), material=SIGN))
    p.append(text_mesh("sign_txt", "STAFF", 0.32, 0.02, SIGN_TXT, (0, -0.125, dh - 3.0)))
    p.append(A.box("closer", (1.0, 0.25, 0.25), loc=(dw / 2 - 0.8, -0.15, dh - 0.2), material=STEEL_DK, bevel=0.04))
    return finish(p, "rest_back_door")


# ---------------------------------------------------------------- 6. dumpster
def dumpster():
    W, H, D = SIZES["alley_dumpster"]
    bz, bh = 0.55, 3.4
    verts = []
    for (x, y, z) in [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]:
        w = W / 2 - 0.15 - (0.15 if z == 0 else 0)
        d = (D / 2 - 0.15) if (y > 0 or z == 1) else D / 2 - 0.55
        verts.append((x * w, y * d, bz + z * bh))
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    body = A.mesh_obj("body", verts, faces, DUMP)
    A.fix_normals(body)
    p = [body]
    slope = math.degrees(math.atan2(0.4, bh))
    for x in (-1.6, 0, 1.6):
        p.append(A.box("rib", (0.25, 0.14, bh - 0.4), loc=(x, -(D / 2 - 0.35) - 0.06, bz + bh / 2), material=DUMP_DK,
                       rot=(slope, 0, 0)))
    p.append(A.box("rim", (W - 0.1, D - 0.1, 0.22), loc=(0, 0, bz + bh + 0.05), material=DUMP_DK, bevel=0.04))
    lw = (W - 0.3) / 2
    p.append(A.box("lid", (lw, D - 0.2, 0.18), loc=(-lw / 2 - 0.05, 0, bz + bh + 0.25), material=LID, bevel=0.06))
    lid2 = A.box("lid", (lw, D - 0.2, 0.18), loc=(0, -(D - 0.2) / 2, 0), material=LID, bevel=0.06)
    lid2.rotation_euler = (math.radians(-28), 0, 0)  # hinged at the back, front edge lifted
    lid2.location = (lw / 2 + 0.05, D / 2 - 0.1, bz + bh + 0.25)
    A.apply_tf(lid2)
    p.append(lid2)
    p.append(A.box("hinge_bar", (W - 0.2, 0.15, 0.15), loc=(0, D / 2 - 0.1, bz + bh + 0.2), material=DUMP_DK))
    for sx in (-1, 1):
        p.append(A.box("pocket", (0.3, D - 0.8, 0.5), loc=(sx * (W / 2 - 0.1), 0.15, bz + bh * 0.55), material=DUMP_DK,
                       bevel=0.04))
        for sy in (-1, 1):
            p.append(A.box("caster_plate", (0.5, 0.5, 0.1), loc=(sx * (W / 2 - 0.7), sy * (D / 2 - 0.8), bz - 0.05),
                           material=STEEL_DK))
            p.append(A.cyl("wheel", 0.22, 0.2, loc=(sx * (W / 2 - 0.7), sy * (D / 2 - 0.8), 0.22), material=RUBBER,
                           verts=14, rot=(0, 90, 0)))
    p.append(A.sphere("bag_peek", 0.6, loc=(1.3, -0.1, bz + bh + 0.15), material=BAG, seg=14, rings=8, scale=(1, 0.9, 0.7)))
    return finish(p, "alley_dumpster")


# ---------------------------------------------------------------- 7. trash bag pile
def trash_bags():
    p = []
    for (x, y, r, sz, m, base) in ((-0.8, 0.2, 0.85, 1.0, BAG, 0), (0.7, 0.35, 0.8, 0.95, BAG_HI, 0),
                                   (0.0, -0.55, 0.7, 0.85, BAG, 0), (-0.1, 0.3, 0.55, 0.8, BAG_HI, 1.1)):
        z = base + r * sz * 0.92
        p.append(A.sphere("bag", r, loc=(x, y, z), material=m, seg=16, rings=10, scale=(1, 0.9, sz)))
        p.append(A.cyl("knot", 0.12, 0.25, loc=(x, y, z + r * sz * 0.95), material=m, verts=10, r2=0.05))
        p.append(A.torus("tie", 0.1, 0.03, loc=(x, y, z + r * sz * 0.92), material=TIE, seg=10, rseg=5))
    return finish(p, "alley_trash_bags")


# ---------------------------------------------------------------- 8. caged wall lamp (alley)
def wall_lamp():
    W, H, D = SIZES["alley_wall_lamp"]
    p = [A.box("plate", (0.8, 0.12, 1.1), loc=(0, D / 2 - 0.06, 0.75), material=CAGE, bevel=0.04),
         A.box("arm", (0.2, 0.5, 0.2), loc=(0, D / 2 - 0.35, 1.0), material=CAGE)]
    cx, cy, cz = 0, D / 2 - 0.7, 0.7
    p.append(A.cyl("hood", 0.5, 0.25, loc=(cx, cy, cz + 0.45), material=CAGE, verts=18, r2=0.3))
    p.append(A.sphere("globe", 0.36, loc=(cx, cy, cz), material=WARM_GLASS, seg=16, rings=10, scale=(1, 1, 1.15)))
    for i in range(6):
        a = math.radians(i * 60)
        p.append(tube("wire", (cx + 0.42 * math.cos(a), cy + 0.42 * math.sin(a), cz + 0.35),
                      (cx + 0.42 * math.cos(a), cy + 0.42 * math.sin(a), cz - 0.35), 0.025, CAGE, 5))
    for z in (cz - 0.35, cz, cz + 0.3):
        p.append(A.torus("ring", 0.42, 0.025, loc=(cx, cy, z), material=CAGE, seg=18, rseg=4))
    return finish(p, "alley_wall_lamp")


builders = [pizza_oven, prep_counter, wall_shelf, pendant_lamp, back_door, dumpster, trash_bags, wall_lamp]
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

x, gap = 0.0, 1.0
for o in assets:
    mn, mx = A.bounds([o])
    w = mx.x - mn.x
    o.location.x = x + w / 2
    x += w + gap
for o in assets:
    o.location.x -= x / 2
    o.hide_render = False
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 2000, 700
cam.data.lens = 50
A.look_at(cam, A.Vector((0, 0, 3.0)), -12, 14, 88)
sc.render.filepath = os.path.join(prev, "restaurant_alley_lineup.png")
bpy.ops.render.render(write_still=True)
for o in assets:
    o.location.x = 0

if EXPORT:
    fbxdir = os.path.join(OUT, "fbx")
    os.makedirs(fbxdir, exist_ok=True)
    for o in assets:
        lod = A.make_lod(o, 0.35)
        report[o.name]["lod1_tris"] = A.tris(lod)
        A.export_fbx([o], os.path.join(fbxdir, o.name + ".fbx"))
        A.export_fbx([lod], os.path.join(fbxdir, o.name + "_LOD1.fbx"))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cutscene_restaurant.blend"))
with open(os.path.join(OUT, "cutscene_restaurant_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
