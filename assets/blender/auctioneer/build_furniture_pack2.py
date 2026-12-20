"""Auctioneer furniture pack 2: the 5-piece "Collector Corner" matching set + plot furniture basics
(couch, bookshelf, bed). The decor half of the Trello card (posters, plant, neon, lamps, slab wall) already
shipped in pack 1. The city apartment was dropped, so everything here is placeable plot furniture.

Same rules as pack 1 (build_furniture_pack1.py): each model fits EXACTLY inside its catalog hitbox
(catalog X, Y(height), Z(depth) -> Blender X, Z, Y), pivot bottom centre, front faces -Y (-> -Z in Roblox).
Wall pieces have their back on the hitbox back (+Y).

New in pack 2: glass and neon are built as SEPARATE meshes (<name>__glass, <name>__neon) so Studio can
make them real Glass (transparent) and Neon MeshParts; pack 1's acrylic went opaque in the palette atlas.

Technique (research 2026-12-20): chunky cartoon proportions; soft furniture from subdivided cubes with a
Catmull-Clark pass and a centre "puff" (the low-poly couch / bevel-and-puff cushion approach), tufting
buttons; hard parts get chamfer bevels + smooth shading + sharp-by-angle + Weighted Normal (gear tiers);
collector displays copy real graded-card setups: tiered risers, LED strip in the cabinet header, a single
lit "grail" slab, gold trim on dark navy.

    blender --background --factory-startup --python build_furniture_pack2.py -- --out <dir>            renders only
    blender --background --factory-startup --python build_furniture_pack2.py -- --out <dir> --export   + LOD1
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

OUT, EXPORT, ARGS = A.args()
A.reset()
random.seed(22)

# catalog hitbox sizes (Roblox X, Y(height), Z(depth)) + anchor
CATALOG = {
    # Collector Corner set
    "furn_cc_display_cabinet": (4, 6.5, 1.75, "floor"),
    "furn_cc_trophy_pedestal": (1.75, 4.5, 1.75, "floor"),
    "furn_cc_grail_frame": (4, 2.5, 0.35, "wall"),
    "furn_cc_lounge_chair": (3, 3.75, 3, "floor"),
    "furn_cc_neon_sign": (4, 1.5, 0.25, "wall"),
    # plot basics
    "furn_seat_couch": (7, 3.5, 3.25, "floor"),
    "furn_store_bookshelf": (4, 6.5, 1.5, "floor"),
    "furn_bed_double": (5.5, 3.5, 7.5, "floor"),
}
SURFACES = {}
LIGHTS = {}  # model -> list of {kind, pos (Blender xyz in final model space), dir, color, ...}

# ---------------------------------------------------------------- materials
NAVY = A.mat("cc_navy", "#22305A", rough=0.5)
NAVY_DK = A.mat("cc_navy_dark", "#161F3B", rough=0.6)
VELVET = A.mat("cc_velvet", "#2D4590", rough=0.85)
VELVET_DK = A.mat("cc_velvet_dark", "#22357A", rough=0.9)
WALNUT = A.mat("walnut", "#7A4A2E", rough=0.55)
WALNUT_LT = A.mat("walnut_light", "#9C6440", rough=0.55)
GOLD = A.mat("gold", "#F2C14E", rough=0.3, metal=0.7)
CREAM = A.mat("cream", "#FFF3D6", rough=0.8)
WHITE = A.mat("white_plastic", "#F4F2EC", rough=0.4)
SLAB_LBL = A.mat("slab_label", "#E53950", rough=0.5)
LABEL = A.mat("label", "#FFFFFF", rough=0.6)
CYAN_LED = A.mat("cyan_led", "#3FE0FF", emit=3.0)
WARM_LED = A.mat("warm_led", "#FFE7A8", emit=3.5)
GLASS = A.mat("glass", "#DDF1FF", rough=0.05, transmission=0.9, alpha=0.22)
NEON_GOLD = A.mat("neon_gold", "#FFC94A", emit=6.0)
NEON_CYAN = A.mat("neon_cyan", "#3FE0FF", emit=6.0)
NEON_PINK = A.mat("neon_pink", "#FF4FA8", emit=6.0)
CARD_ART = [A.mat("card_a", "#FF6B6B", rough=0.5), A.mat("card_b", "#4D96FF", rough=0.5),
            A.mat("card_c", "#6BCB77", rough=0.5), A.mat("card_d", "#FFD93D", rough=0.5),
            A.mat("card_e", "#B983FF", rough=0.5)]
HOLO = A.mat("card_holo", "#9EE8FF", rough=0.2, metal=0.4)
# couch / bed / bookshelf
COUCH = A.mat("couch_teal", "#2BA89A", rough=0.85)
COUCH_DK = A.mat("couch_teal_dark", "#1F8579", rough=0.9)
PILLOW_Y = A.mat("pillow_mustard", "#FFC23D", rough=0.85)
PILLOW_C = A.mat("pillow_coral", "#FF7A6B", rough=0.85)
OAK = A.mat("oak", "#D9A66B", rough=0.6)
OAK_DK = A.mat("oak_dark", "#B98249", rough=0.6)
DUVET = A.mat("duvet_lilac", "#9C8CFF", rough=0.85)
DUVET_DK = A.mat("duvet_lilac_dark", "#7F6CF0", rough=0.9)
SHEET = A.mat("sheet_white", "#F7F4EE", rough=0.85)
PLUSH = A.mat("plush_tan", "#E0A96D", rough=0.9)
INK = A.mat("ink", "#2B2B2B", rough=0.6)
POT = A.mat("terracotta", "#D9714A", rough=0.8)
LEAF = A.mat("leaf", "#3BB273", rough=0.6)
BOOKS = [A.mat("book_a", "#E63946", rough=0.6), A.mat("book_b", "#457B9D", rough=0.6),
         A.mat("book_c", "#F4A261", rough=0.6), A.mat("book_d", "#2A9D8F", rough=0.6),
         A.mat("book_e", "#8E5BD9", rough=0.6), A.mat("book_f", "#F1FAEE", rough=0.6)]

GLASS_MATS = {GLASS}
NEON_MATS = {NEON_GOLD, NEON_CYAN, NEON_PINK}
SOFT_MATS = {COUCH, COUCH_DK, PILLOW_Y, PILLOW_C, DUVET, DUVET_DK, SHEET, PLUSH, VELVET, VELVET_DK, LEAF}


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


def grp(parts, name, rot=(0, 0, 0), loc=(0, 0, 0)):
    o = A.join(parts, name)
    o.rotation_euler = [math.radians(v) for v in rot]
    o.location = loc
    A.apply_tf(o)
    return o


def text_mesh(name, body, size, depth, material, loc, rot=(90, 0, 0)):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 3
    tmp = A.link(bpy.data.objects.new(name + "_tmp", cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    o = A.link(bpy.data.objects.new(name, me))
    o.data.materials.clear()
    o.data.materials.append(material)
    A.place(o, loc, rot)
    return o


def pillow(name, size, material, loc=(0, 0, 0), rot=(0, 0, 0), puff=0.14, cuts=2, axis="z"):
    """Soft cushion: subdivided cube -> one Catmull-Clark pass -> centre puff on the faces along `axis`
    -> scaled back to exactly `size`."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    o = A.link(bpy.data.objects.new(name, me))
    md = o.modifiers.new("ss", "SUBSURF")
    md.levels = md.render_levels = 1
    A.apply_mods(o)
    ai = "xyz".index(axis)
    oth = [i for i in range(3) if i != ai]
    for v in o.data.vertices:
        c = list(v.co)
        f = max(0.0, 1 - (2 * c[oth[0]]) ** 2) * max(0.0, 1 - (2 * c[oth[1]]) ** 2)
        c[ai] *= 1 + puff * f
        v.co = c
    mn, mx = A.bounds([o])
    sz = mx - mn
    o.scale = (size[0] / sz.x, size[1] / sz.y, size[2] / sz.z)
    A.apply_tf(o)
    o.location = (-(mn.x + mx.x) / 2 * o.scale.x, 0, 0)  # no-op guard (centred cube)
    o.location = (0, 0, 0)
    o.data.materials.append(material)
    A.place(o, loc, rot)
    return o


def button(loc, material, r=0.06):
    return A.sphere("btn", r, loc=loc, material=material, seg=8, rings=4, scale=(1, 0.6, 1))


def shade(o, angle=40):
    if not o.data.polygons:
        return
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    soft_idx = {i for i, s in enumerate(o.material_slots) if s.material in SOFT_MATS}
    if soft_idx:  # soft goods stay fully smooth
        me = o.data
        sharp = me.attributes.get("sharp_edge")
        if sharp is not None:
            soft_edges = set()
            for p in me.polygons:
                if p.material_index in soft_idx:
                    soft_edges.update(p.edge_keys)
            for e in me.edges:
                if e.key in soft_edges:
                    sharp.data[e.index].value = False
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = True
    md.mode = "FACE_AREA"
    A.apply_mods(o)


def kind_of(part):
    ms = {s.material for s in part.material_slots}
    if ms & GLASS_MATS:
        return "glass"
    if ms & NEON_MATS:
        return "neon"
    return "main"


ASSETS = {}


def finish(parts, name, lights=None):
    """Split parts into main / glass / neon meshes, fit the whole group inside the catalog hitbox."""
    W, H, D, anchor = CATALOG[name]
    groups = {"main": [], "glass": [], "neon": []}
    for p in parts:
        pmn, pmx = A.bounds([p])
        if pmn.x < -W / 2 - 1e-3 or pmx.x > W / 2 + 1e-3 or pmn.y < -D / 2 - 1e-3 or pmx.y > D / 2 + 1e-3 \
                or pmn.z < -1e-3 or pmx.z > H + 1e-3:
            print("OUTSIDE", name, p.name, [round(v, 2) for v in pmn], [round(v, 2) for v in pmx])
        groups[kind_of(p)].append(p)
    objs = []
    for k, ps in groups.items():
        if ps:
            objs.append(A.join(ps, name if k == "main" else name + "__" + k))
    mn, mx = A.bounds(objs)
    size = mx - mn
    s = min(1.0, W / size.x, D / size.y, H / size.z)
    off = Vector((-(mn.x + mx.x) / 2 * s, -(mn.y + mx.y) / 2 * s, -mn.z * s))
    if anchor == "wall":
        off.y += D / 2 - size.y * s / 2
    for o in objs:
        o.scale = (s, s, s)
        A.apply_tf(o)
        o.location = off
        A.apply_tf(o)
        shade(o)
    objs[0]["scale_fit"] = s
    if lights:
        LIGHTS[name] = [dict(L, pos=[round(L["pos"][i] * s + off[i], 3) for i in range(3)]) for L in lights]
    ASSETS[name] = objs
    return objs


def slab(loc, tilt=0, art=None, scale=1.0, holo=False):
    """Graded slab: clear case, red label with white grade box, card inside. Stands upright facing -Y."""
    w, h = 0.62 * scale, 0.95 * scale
    p = [A.box("case", (w, 0.1 * scale, h), loc=(0, 0, h / 2), material=GLASS, bevel=0.025, seg=1)]
    p.append(A.box("lbl", (w - 0.06, 0.11 * scale, 0.16 * scale), loc=(0, 0, h - 0.12 * scale), material=SLAB_LBL))
    p.append(A.box("grade", (0.12 * scale, 0.115 * scale, 0.1 * scale), loc=(w * 0.28, 0, h - 0.12 * scale),
                   material=LABEL))
    p.append(A.box("card", (w - 0.14 * scale, 0.04 * scale, h - 0.34 * scale), loc=(0, 0, (h - 0.2 * scale) / 2),
                   material=HOLO if holo else (art or random.choice(CARD_ART))))
    p.append(A.box("cardIn", (w - 0.26 * scale, 0.045 * scale, (h - 0.34 * scale) * 0.5),
                   loc=(0, 0, (h - 0.2 * scale) / 2 + 0.06 * scale), material=CREAM))
    for q in p:
        q.rotation_euler = (math.radians(-tilt), 0, 0)
        q.location = loc
        A.apply_tf(q)
    return p


def star_prism(name, r_out, r_in, depth, material, loc, rot=(90, 0, 0)):
    return A.prism(name, A.star_pts(r_out, r_in, n=5), depth, material, loc=loc, rot=rot)


# ================================================================ COLLECTOR CORNER SET
def display_cabinet():
    W, H, D = 4.0, 6.5, 1.75
    p = []
    t = 0.18
    p.append(A.box("plinth", (W, D, 0.4), loc=(0, 0, 0.2), material=WALNUT, bevel=0.05, seg=2))
    p.append(A.box("plinthTrim", (W - 0.3, 0.04, 0.06), loc=(0, -D / 2 + 0.02, 0.3), material=GOLD))
    top_z = 5.65
    for sx in (-1, 1):
        p.append(A.box("side", (t, D - 0.05, top_z - 0.4), loc=(sx * (W / 2 - t / 2), 0, (top_z + 0.4) / 2),
                       material=WALNUT, bevel=0.03))
        p.append(A.box("pilaster", (0.12, 0.06, top_z - 0.6), loc=(sx * (W / 2 - t / 2), -D / 2 + 0.035,
                                                                   (top_z + 0.4) / 2), material=WALNUT_LT, bevel=0.02))
    p.append(A.box("back", (W - 2 * t, 0.1, top_z - 0.4), loc=(0, D / 2 - 0.08, (top_z + 0.4) / 2), material=NAVY))
    p.append(A.box("deck", (W - 2 * t, D - 0.2, 0.1), loc=(0, 0.02, 0.45), material=NAVY_DK))
    p.append(A.box("cornice", (W, D, 0.35), loc=(0, 0, top_z + 0.175), material=WALNUT, bevel=0.06, seg=2))
    p.append(A.box("crownTrim", (W - 0.1, D - 0.1, 0.06), loc=(0, 0, top_z + 0.38), material=GOLD, bevel=0.02))
    p.append(A.box("led", (W - 2 * t - 0.1, 0.05, 0.05), loc=(0, -D / 2 + 0.35, top_z - 0.06), material=WARM_LED))
    for sx in (-1, 1):
        p.append(A.box("ledSide", (0.04, 0.04, top_z - 1.0), loc=(sx * (W / 2 - t - 0.03), -D / 2 + 0.3,
                                                                   (top_z + 0.6) / 2), material=CYAN_LED))
    # crest: gold star on a walnut arch
    p.append(A.panel("crestBack", 1.2, 0.44, 0.1, 0.2, WALNUT_LT, (0, 0.1, top_z + 0.6)))
    p.append(star_prism("crest", 0.2, 0.085, 0.08, GOLD, (0, -0.02, top_z + 0.62)))
    # glass shelves with tiered navy risers (back row raised so it stays visible)
    shelves = [0.5, 1.85, 3.2, 4.55]
    for z in shelves[1:]:
        p.append(A.box("shelf", (W - 2 * t - 0.02, D - 0.35, 0.06), loc=(0, 0.05, z), material=GLASS))
        p.append(A.box("shelfEdge", (W - 2 * t - 0.02, 0.03, 0.07), loc=(0, -D / 2 + 0.38, z), material=GOLD))
    for i, z in enumerate(shelves):
        base = z + 0.04
        p.append(A.box("riser", (W - 2 * t - 0.2, 0.45, 0.28), loc=(0, D / 2 - 0.4, base + 0.14), material=NAVY,
                       bevel=0.02))
        p.append(A.box("riserEdge", (W - 2 * t - 0.2, 0.02, 0.04), loc=(0, D / 2 - 0.63, base + 0.26), material=GOLD))
        if i == 0:
            # bottom: two sealed booster boxes + a gold trophy cup
            for bx, art in ((-1.05, CARD_ART[1]), (1.05, CARD_ART[4])):
                p.append(A.box("booster", (0.95, 0.65, 0.7), loc=(bx, -0.05, base + 0.35), material=art, bevel=0.03))
                p.append(A.box("boosterBand", (0.97, 0.67, 0.14), loc=(bx, -0.05, base + 0.5), material=GOLD))
                p.append(star_prism("boosterStar", 0.14, 0.06, 0.02, LABEL, (bx, -0.385, base + 0.28)))
            p.append(A.cyl("cupBase", 0.22, 0.1, loc=(0, -0.1, base + 0.05), material=WALNUT, verts=14))
            p.append(A.cyl("cupStem", 0.05, 0.3, loc=(0, -0.1, base + 0.25), material=GOLD, verts=10))
            p.append(A.cyl("cup", 0.12, 0.4, loc=(0, -0.1, base + 0.6), material=GOLD, verts=16, r2=0.26))
            for sx in (-1, 1):
                p.append(A.torus("handle", 0.1, 0.025, loc=(sx * 0.24, -0.1, base + 0.65), material=GOLD, seg=10,
                                 rseg=5, rot=(90, 0, 0)))
            continue
        n_back = 5
        for k in range(n_back):
            x = -W / 2 + t + 0.45 + k * (W - 2 * t - 0.9) / (n_back - 1)
            p += slab((x, D / 2 - 0.42, base + 0.28), tilt=10, holo=(i == 2 and k == 2))
        for k in range(4):
            x = -W / 2 + t + 0.6 + k * (W - 2 * t - 1.2) / 3
            p += slab((x, -0.12, base), tilt=8, scale=0.85)
    # double glass doors with walnut frames and gold knobs
    dw = (W - 2 * t) / 2
    for sx in (-1, 1):
        cx = sx * dw / 2
        zc, dh = (top_z + 0.45) / 2, top_z - 0.5
        p.append(A.box("pane", (dw - 0.16, 0.03, dh - 0.16), loc=(cx, -D / 2 + 0.12, zc), material=GLASS))
        for zz in (zc - dh / 2 + 0.04, zc + dh / 2 - 0.04):
            p.append(A.box("railH", (dw - 0.02, 0.07, 0.08), loc=(cx, -D / 2 + 0.12, zz), material=WALNUT_LT))
        for xx in (cx - dw / 2 + 0.05, cx + dw / 2 - 0.05):
            p.append(A.box("stile", (0.08, 0.07, dh), loc=(xx, -D / 2 + 0.12, zc), material=WALNUT_LT))
        p.append(A.sphere("knob", 0.065, loc=(sx * 0.14, -D / 2 + 0.07, zc), material=GOLD, seg=10, rings=6))
        p.append(A.box("lock", (0.05, 0.03, 0.12), loc=(sx * 0.14, -D / 2 + 0.07, zc - 0.25), material=GOLD))
    lights = [{"kind": "spot", "pos": (0, -D / 2 + 0.4, top_z - 0.15), "dir": (0, 0.25, -1), "color": "#FFE7A8",
               "range": 8, "brightness": 2.2, "angle": 70}]
    return finish(p, "furn_cc_display_cabinet", lights)


def trophy_pedestal():
    R = 0.62
    p = [A.box("foot", (1.75, 1.75, 0.3), loc=(0, 0, 0.15), material=WALNUT, bevel=0.06, seg=2)]
    p.append(A.box("footTrim", (1.55, 1.55, 0.06), loc=(0, 0, 0.33), material=GOLD, bevel=0.02))
    p.append(A.cyl("column", R, 2.6, loc=(0, 0, 0.36 + 1.3), material=NAVY, verts=20))
    for i in range(10):  # flutes
        a = 2 * math.pi * i / 10
        p.append(A.box("flute", (0.07, 0.07, 2.3), loc=(math.cos(a) * (R + 0.005), math.sin(a) * (R + 0.005), 1.66),
                       material=NAVY_DK, rot=(0, 0, math.degrees(a))))
    p.append(A.cyl("collarLo", R + 0.08, 0.12, loc=(0, 0, 0.42), material=GOLD, verts=20))
    p.append(A.cyl("collarHi", R + 0.08, 0.12, loc=(0, 0, 2.9), material=GOLD, verts=20))
    top = 3.0
    p.append(A.box("cap", (1.6, 1.6, 0.22), loc=(0, 0, top + 0.11), material=WALNUT, bevel=0.06, seg=2))
    p.append(A.box("plaque", (0.7, 0.03, 0.22), loc=(0, -R - 0.01, 2.5), material=GOLD, bevel=0.01))
    p.append(A.box("plaqueText", (0.5, 0.01, 0.05), loc=(0, -R - 0.03, 2.52), material=NAVY_DK))
    # velvet cushion + gold easel holding the grail slab
    p.append(pillow("cushion", (1.0, 1.0, 0.18), VELVET, loc=(0, 0, top + 0.31), puff=0.25, cuts=1))
    p.append(tube("easelL", (-0.18, 0.12, top + 0.38), (-0.08, 0.2, top + 0.95), 0.025, GOLD, 6))
    p.append(tube("easelR", (0.18, 0.12, top + 0.38), (0.08, 0.2, top + 0.95), 0.025, GOLD, 6))
    p += slab((0, 0.02, top + 0.4), tilt=12, holo=True, scale=0.78)
    # glass dome
    dome = A.sphere("dome", 0.6, loc=(0, 0, 0), material=GLASS, seg=20, rings=10)
    bm = bmesh.new()
    bm.from_mesh(dome.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.01], context="VERTS")
    bm.to_mesh(dome.data)
    bm.free()
    dome.location = (0, 0, top + 0.86)
    A.apply_tf(dome)
    p.append(dome)
    p.append(A.cyl("domeWall", 0.6, 0.64, loc=(0, 0, top + 0.54), material=GLASS, verts=20))
    p.append(A.cyl("domeRing", 0.66, 0.08, loc=(0, 0, top + 0.26), material=GOLD, verts=20))
    lights = [{"kind": "spot", "pos": (0, -0.2, 4.45), "dir": (0, 0.15, -1), "color": "#FFF4D6", "range": 6,
               "brightness": 1.8, "angle": 45}]
    return finish(p, "furn_cc_trophy_pedestal", lights)


def grail_frame():
    W, H, D = 4.0, 2.5, 0.35
    y0 = D / 2
    p = [A.box("frame", (W, 0.16, H), loc=(0, y0 - 0.08, H / 2), material=WALNUT, bevel=0.05, seg=2)]
    p.append(A.box("velvet", (W - 0.35, 0.04, H - 0.35), loc=(0, y0 - 0.17, H / 2 - 0.05), material=NAVY_DK))
    p.append(A.box("innerTrim", (W - 0.3, 0.05, 0.05), loc=(0, y0 - 0.17, H - 0.2), material=GOLD))
    p.append(A.box("innerTrimB", (W - 0.3, 0.05, 0.05), loc=(0, y0 - 0.17, 0.15), material=GOLD))
    p.append(A.box("lightBar", (W - 0.6, 0.12, 0.1), loc=(0, y0 - 0.27, H - 0.12), material=GOLD, bevel=0.02))
    p.append(A.box("lightStrip", (W - 0.7, 0.08, 0.03), loc=(0, y0 - 0.27, H - 0.18), material=WARM_LED))
    for x, sc, holo in ((-1.25, 0.95, False), (0, 1.15, True), (1.25, 0.95, False)):
        hh = 0.95 * sc
        z = 0.25 + (H - 0.55 - hh) / 2
        p += slab((x, y0 - 0.25, z), tilt=0, scale=sc, holo=holo)
        p.append(A.box("ledge", (0.62 * sc + 0.14, 0.16, 0.05), loc=(x, y0 - 0.25, z - 0.03), material=GOLD))
    p.append(A.box("plaque", (0.9, 0.03, 0.16), loc=(0, y0 - 0.2, 0.2), material=GOLD, bevel=0.01))
    p.append(A.box("plaqueText", (0.6, 0.01, 0.04), loc=(0, y0 - 0.22, 0.2), material=NAVY_DK))
    lights = [{"kind": "spot", "pos": (0, y0 - 0.45, H - 0.22), "dir": (0, 0.2, -1), "color": "#FFE7A8", "range": 5,
               "brightness": 1.5, "angle": 80}]
    return finish(p, "furn_cc_grail_frame", lights)


def lounge_chair():
    seat_z = 1.25
    p = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 1.15, sy * 1.1
            p.append(A.cyl("foot", 0.11, 0.45, loc=(x, y, 0.225), material=WALNUT, verts=10, r2=0.07))
            p.append(A.cyl("footCap", 0.075, 0.05, loc=(x, y, 0.025), material=GOLD, verts=10))
    p.append(pillow("base", (2.9, 2.7, 0.8), VELVET_DK, loc=(0, 0, 0.45 + 0.4), puff=0.05, cuts=2))
    p.append(A.box("piping", (2.75, 0.06, 0.06), loc=(0, -1.33, 0.88), material=GOLD))
    p.append(pillow("seat", (2.0, 2.1, 0.5), VELVET, loc=(0, -0.2, seat_z + 0.05), puff=0.3, cuts=2))
    for sx in (-1, 1):
        p.append(pillow("arm", (0.48, 2.6, 1.15), VELVET_DK, loc=(sx * 1.22, 0.0, 1.2), puff=0.12, cuts=2, axis="x"))
        p.append(pillow("armRoll", (0.6, 2.5, 0.34), VELVET, loc=(sx * 1.19, -0.02, 1.85), puff=0.3, cuts=2))
    back = [pillow("back", (2.5, 0.6, 2.3), VELVET_DK, puff=0.08, cuts=2, axis="y"),
            pillow("backPad", (1.95, 0.3, 1.85), VELVET, loc=(0, -0.33, -0.05), puff=0.35, cuts=3, axis="y")]
    for r_, row in enumerate((3, 2, 3)):
        for k in range(row):
            x = (k - (row - 1) / 2) * 0.55
            back.append(button((x, -0.52, 0.55 - r_ * 0.55), GOLD))
    back.append(star_prism("backStar", 0.16, 0.07, 0.03, GOLD, (0, -0.5, 0.86)))
    p.append(grp(back, "back", rot=(-9, 0, 0), loc=(0, 1.08, 2.25)))
    sp = [pillow("starPillow", (0.85, 0.28, 0.75), CARD_ART[3], puff=0.4, cuts=1, axis="y"),
          star_prism("pillowStar", 0.2, 0.09, 0.03, LABEL, (0, -0.19, 0))]
    p.append(grp(sp, "starPillow", rot=(-20, 0, -12), loc=(0.35, 0.35, 1.85)))
    return finish(p, "furn_cc_lounge_chair")


def neon_sign():
    W, H, D = 4.0, 1.5, 0.25
    y0 = D / 2
    p = [A.panel("backer", W, H, 0.08, 0.3, NAVY_DK, (0, y0 - 0.04, H / 2))]
    p.append(A.panel("acrylic", W - 0.12, H - 0.12, 0.03, 0.26, GLASS, (0, y0 - 0.1, H / 2)))
    p.append(text_mesh("word", "COLLECTOR", 0.5, 0.05, NEON_GOLD, (0.35, y0 - 0.15, H / 2 - 0.04)))
    cx, cz = -1.55, H / 2
    for (x0, z0, x1, z1) in ((-0.22, -0.32, 0.22, -0.32), (0.22, -0.32, 0.22, 0.32), (0.22, 0.32, -0.22, 0.32),
                             (-0.22, 0.32, -0.22, -0.32)):
        p.append(tube("cardTube", (cx + x0, y0 - 0.15, cz + z0), (cx + x1, y0 - 0.15, cz + z1), 0.035, NEON_CYAN, 6))
    for (x, z) in ((-0.22, -0.32), (0.22, -0.32), (0.22, 0.32), (-0.22, 0.32)):
        p.append(A.sphere("corner", 0.035, loc=(cx + x, y0 - 0.15, cz + z), material=NEON_CYAN, seg=6, rings=3))
    p.append(star_prism("star", 0.17, 0.075, 0.05, NEON_PINK, (cx, y0 - 0.13, cz)))
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.append(A.cyl("standoff", 0.05, 0.12, loc=(sx * (W / 2 - 0.25), y0 - 0.14, H / 2 + sz * (H / 2 - 0.22)),
                           material=GOLD, verts=8, rot=(90, 0, 0)))
    lights = [{"kind": "point", "pos": (0, y0 - 0.5, H / 2), "color": "#FFC94A", "range": 7, "brightness": 1.2}]
    return finish(p, "furn_cc_neon_sign", lights)


# ================================================================ PLOT BASICS
def couch():
    L, D = 7.0, 3.25
    p = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.cyl("foot", 0.12, 0.35, loc=(sx * (L / 2 - 0.45), sy * (D / 2 - 0.4), 0.175), material=OAK,
                           verts=10, r2=0.09))
    p.append(pillow("base", (L - 0.2, D - 0.1, 0.75), COUCH_DK, loc=(0, 0, 0.35 + 0.375), puff=0.04, cuts=1))
    for k in range(3):
        x = (k - 1) * 1.9
        p.append(pillow("seat", (1.86, 2.25, 0.5), COUCH, loc=(x, -0.35, 1.3), puff=0.3, cuts=2))
    for sx in (-1, 1):
        p.append(pillow("arm", (0.75, D, 1.45), COUCH_DK, loc=(sx * (L / 2 - 0.375), 0, 0.35 + 0.72), puff=0.1,
                        cuts=1, axis="x"))
        p.append(pillow("armTop", (0.78, D - 0.08, 0.4), COUCH, loc=(sx * (L / 2 - 0.4), 0, 1.85), puff=0.35, cuts=2))
    p.append(pillow("backFrame", (L - 0.3, 0.7, 2.2), COUCH_DK, loc=(0, D / 2 - 0.4, 0.35 + 1.1), puff=0.06,
                    cuts=1, axis="y"))
    for k in range(3):
        x = (k - 1) * 1.9
        c = pillow("backCush", (1.82, 0.55, 1.45), COUCH, puff=0.35, cuts=2, axis="y")
        c.rotation_euler = (math.radians(-10), 0, 0)
        c.location = (x, D / 2 - 0.95, 2.15)
        A.apply_tf(c)
        p.append(c)
    for x, m, rz in ((-2.55, PILLOW_Y, 12), (2.55, PILLOW_C, -10)):
        q = pillow("throw", (0.9, 0.3, 0.9), m, puff=0.45, cuts=1, axis="y")
        q.rotation_euler = (math.radians(-18), 0, math.radians(rz))
        q.location = (x, 0.35, 2.0)
        A.apply_tf(q)
        p.append(q)
    return finish(p, "furn_seat_couch")


def bookshelf():
    W, H, D = 4.0, 6.5, 1.5
    t = 0.16
    p = []
    for sx in (-1, 1):
        p.append(A.box("side", (t, D, H), loc=(sx * (W / 2 - t / 2), 0, H / 2), material=OAK, bevel=0.03))
    p.append(A.box("top", (W, D, t), loc=(0, 0, H - t / 2), material=OAK, bevel=0.03))
    p.append(A.box("kick", (W - 2 * t, D - 0.1, 0.3), loc=(0, 0.03, 0.15), material=OAK_DK))
    p.append(A.box("back", (W - 2 * t, 0.06, H - t), loc=(0, D / 2 - 0.03, (H - t) / 2), material=OAK_DK))
    shelves = [0.3, 1.85, 3.4, 4.95]
    for z in shelves[1:]:
        p.append(A.box("shelf", (W - 2 * t, D - 0.08, 0.12), loc=(0, -0.02, z), material=OAK, bevel=0.015))
    for i, z in enumerate(shelves):
        base = z + 0.06
        x = -W / 2 + t + 0.08
        xmax = W / 2 - t - 0.08
        if i == 1:
            p.append(A.cyl("pot", 0.25, 0.4, loc=(x + 0.3, -0.1, base + 0.2), material=POT, verts=14, r2=0.3))
            for k in range(5):
                lf = pillow("leaf", (0.12, 0.38, 0.05), LEAF, puff=0.2, cuts=1)
                lf.rotation_euler = (math.radians(55), 0, math.radians(k * 72))
                lf.location = (x + 0.3 - math.sin(math.radians(k * 72)) * 0.12,
                               -0.1 + math.cos(math.radians(k * 72)) * 0.12, base + 0.55)
                A.apply_tf(lf)
                p.append(lf)
            x += 0.8
            for k in range(3):
                p.append(A.box("binderFlat", (0.95, 0.75, 0.2), loc=(x + 0.48, 0, base + 0.1 + k * 0.2),
                               material=CARD_ART[k], bevel=0.02))
            x += 1.15
            p += slab((x + 0.35, 0.05, base), tilt=10, scale=0.9)
            x += 0.8
        while x < xmax - 0.2:
            r = random.random()
            if r < 0.75:  # book
                bw = random.uniform(0.14, 0.24)
                bh = random.uniform(0.95, 1.3)
                lean = 0 if random.random() < 0.85 else 12
                b = A.box("book", (bw, 0.95, bh), material=random.choice(BOOKS), bevel=0.015, seg=1)
                band = A.box("band", (bw + 0.004, 0.02, 0.08), loc=(0, -0.475, bh * 0.25), material=GOLD)
                bk = A.join([b, band], "book")
                bk.rotation_euler = (0, math.radians(lean), 0)
                bk.location = (x + bw / 2, -0.05, base + bh / 2)
                A.apply_tf(bk)
                lowz = min(v.co.z for v in bk.data.vertices)
                bk.data.transform(Matrix.Translation((0, 0, base - lowz)))
                p.append(bk)
                x += bw + 0.02 + (0.12 if lean else 0)
            elif r < 0.9:  # card storage box
                p.append(A.box("cardBox", (0.55, 0.9, 0.45), loc=(x + 0.3, -0.05, base + 0.225),
                               material=random.choice(CARD_ART), bevel=0.03))
                p.append(A.box("lid", (0.58, 0.93, 0.08), loc=(x + 0.3, -0.05, base + 0.45), material=WHITE,
                               bevel=0.02))
                x += 0.65
            else:  # bookend
                p.append(A.box("bookend", (0.08, 0.5, 0.7), loc=(x + 0.04, -0.1, base + 0.35), material=GOLD))
                x += 0.15
    SURFACES["furn_store_bookshelf"] = [H]
    return finish(p, "furn_store_bookshelf")


def bed():
    """Double bed v2 (owner feedback 2026-12-20, picked "A": fix the bedding only, keep the frame). Frame,
    headboard and footboard are unchanged from v1. The mattress now sits ON the frame between headboard and
    footboard (v1 floated 0.15 above it), and the duvet is one neat block that drapes over the mattress top,
    sides and foot (no gap, no lumps), with a folded sheet band, a foot runner and pillows on the headboard."""
    W, H, L = 5.5, 3.5, 7.5
    p = []
    frame_h = 1.0
    frame_top = 0.25 + 0.55
    p.append(A.box("frame", (W, L - 0.4, 0.55), loc=(0, -0.2, 0.25 + 0.275), material=OAK, bevel=0.06, seg=2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(A.cyl("leg", 0.16, 0.26, loc=(sx * (W / 2 - 0.35), -0.2 + sy * (L / 2 - 0.6), 0.13),
                           material=OAK_DK, verts=10))
    p.append(A.box("hbFrame", (W, 0.35, H), loc=(0, L / 2 - 0.175, H / 2), material=OAK, bevel=0.08, seg=3))
    p.append(pillow("hbPad", (W - 0.5, 0.25, H - 1.35), DUVET_DK, loc=(0, L / 2 - 0.4, frame_h + (H - 1.35) / 2 + 0.2),
                    puff=0.35, cuts=3, axis="y"))
    for r_, row in enumerate((4, 3)):
        for k in range(row):
            x = (k - (row - 1) / 2) * 1.05
            p.append(button((x, L / 2 - 0.55, 2.8 - r_ * 0.65), GOLD, r=0.07))
    p.append(A.box("footboard", (W, 0.3, 1.25), loc=(0, -L / 2 + 0.15, 0.62), material=OAK, bevel=0.06, seg=2))
    # mattress rests on the frame, filling the space between footboard and headboard pad
    foot_y, head_y = -L / 2 + 0.31, L / 2 - 0.53
    m_w, m_bot, m_top = W - 0.4, frame_top - 0.04, frame_top + 0.6
    p.append(pillow("mattress", (m_w, head_y - foot_y, m_top - m_bot), SHEET, loc=(0, (foot_y + head_y) / 2,
                    (m_top + m_bot) / 2), puff=0.03, cuts=1))
    # duvet: one smooth block over the mattress top, draping down the sides and foot to the frame
    duv_head = L / 2 - 2.2
    d_bot, d_top = frame_top + 0.02, m_top + 0.2
    d_mid = (d_top + d_bot) / 2
    p.append(pillow("duvet", (m_w + 0.16, duv_head - foot_y - 0.02, d_top - d_bot), DUVET,
                    loc=(0, (foot_y + 0.01 + duv_head) / 2, d_mid), puff=0.05, cuts=3))
    p.append(pillow("fold", (m_w + 0.2, 0.55, d_top - d_bot + 0.08), SHEET, loc=(0, duv_head - 0.2, d_mid + 0.03),
                    puff=0.12, cuts=2))
    p.append(pillow("runner", (m_w + 0.2, 1.0, d_top - d_bot + 0.04), DUVET_DK, loc=(0, foot_y + 0.95, d_mid + 0.01),
                    puff=0.05, cuts=2))
    # pillows lean on the headboard pad, resting on the mattress
    for sx in (-1, 1):
        q = pillow("pillow", (2.0, 0.42, 0.95), SHEET, puff=0.45, cuts=2, axis="y")
        q.rotation_euler = (math.radians(-22), 0, 0)
        q.location = (sx * 1.12, head_y - 0.3, m_top + 0.4)
        A.apply_tf(q)
        p.append(q)
    q = pillow("accent", (1.1, 0.35, 0.8), PILLOW_Y, puff=0.45, cuts=1, axis="y")
    q.rotation_euler = (math.radians(-15), 0, math.radians(6))
    q.location = (0, head_y - 0.75, m_top + 0.36)
    A.apply_tf(q)
    p.append(q)
    # plush bear sitting on the duvet
    bx, by, bz = 1.5, -1.5, d_top - 0.02
    p.append(A.sphere("bearBody", 0.32, loc=(bx, by, bz + 0.3), material=PLUSH, seg=12, rings=8, scale=(1, 0.9, 1.1)))
    p.append(A.sphere("bearHead", 0.25, loc=(bx, by - 0.03, bz + 0.78), material=PLUSH, seg=12, rings=8))
    for sx in (-1, 1):
        p.append(A.sphere("ear", 0.09, loc=(bx + sx * 0.17, by, bz + 0.98), material=PLUSH, seg=8, rings=5))
        p.append(A.sphere("eye", 0.03, loc=(bx + sx * 0.08, by - 0.26, bz + 0.82), material=INK, seg=6, rings=4))
        p.append(A.sphere("paw", 0.11, loc=(bx + sx * 0.2, by - 0.22, bz + 0.12), material=PLUSH, seg=8, rings=5))
    p.append(A.sphere("snout", 0.09, loc=(bx, by - 0.24, bz + 0.72), material=CREAM, seg=8, rings=5))
    return finish(p, "furn_bed_double")


BUILDERS = [display_cabinet, trophy_pedestal, grail_frame, lounge_chair, neon_sign, couch, bookshelf, bed]
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
for b in BUILDERS:
    if ONLY is None or b.__name__ in ONLY:
        b()

# ---------------------------------------------------------------- report + renders
cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)
report = {}
for name, objs in ASSETS.items():
    mn, mx = A.bounds(objs)
    W, H, D, anchor = CATALOG[name]
    sz = mx - mn
    report[name] = {"parts": [o.name for o in objs], "tris": {o.name: A.tris(o) for o in objs},
                    "tris_total": sum(A.tris(o) for o in objs), "size_xyz_blender": [round(v, 3) for v in sz],
                    "hitbox_roblox": [W, H, D], "anchor": anchor, "scale_fit": round(objs[0].get("scale_fit", 1), 3),
                    "fits": sz.x <= W + 1e-3 and sz.y <= D + 1e-3 and sz.z <= H + 1e-3,
                    "min_z": round(mn.z, 4), "max_z": round(mx.z, 4), "max_y": round(mx.y, 4),
                    "surfaces": SURFACES.get(name, []), "lights": LIGHTS.get(name, [])}
    if "--no-turn" in ARGS:
        continue
    paths = A.turnaround(objs, os.path.join(prev, name), cam)
    A.contact_sheet(paths, os.path.join(prev, name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)

sc = bpy.context.scene


def lineup(names, fname, el=14, az=-18):
    names = [n for n in names if n in ASSETS]
    if not names:
        return
    objs_all = []
    x, gap = 0.0, 0.8
    for n in names:
        objs = ASSETS[n]
        mn, mx = A.bounds(objs)
        for o in objs:
            o.location.x = x + (mx.x - mn.x) / 2
        bpy.context.view_layer.update()
        x += (mx.x - mn.x) + gap
        objs_all += objs
    for o in objs_all:
        o.location.x -= (x - gap) / 2
    bpy.context.view_layer.update()
    for o2 in sc.objects:
        if o2.type == "MESH":
            o2.hide_render = o2 not in objs_all
    mn, mx = A.bounds(objs_all)
    c = (mn + mx) / 2
    sc.render.resolution_x, sc.render.resolution_y = 1800, 760
    cam.data.lens = 50
    dist = max((mx - mn).x / 2 / 0.35, (mx - mn).z / 2 / 0.15) * 1.25
    A.look_at(cam, c, az, el, dist)
    sc.render.filepath = os.path.join(prev, fname)
    bpy.ops.render.render(write_still=True)
    for o in objs_all:
        o.location.x = 0
    bpy.context.view_layer.update()


if "--no-lineup" not in ARGS:
    lineup(["furn_cc_display_cabinet", "furn_cc_trophy_pedestal", "furn_cc_lounge_chair", "furn_cc_grail_frame",
            "furn_cc_neon_sign"], "collector_corner_lineup.png")
    lineup(["furn_seat_couch", "furn_store_bookshelf", "furn_bed_double"], "plot_basics_lineup.png", az=-28, el=18)
    sc.render.resolution_x = sc.render.resolution_y = 560

if EXPORT:
    for name, objs in ASSETS.items():
        lod = A.make_lod(objs[0], 0.35)
        report[name]["lod1_tris"] = A.tris(lod)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "furniture_pack2.blend"))
with open(os.path.join(OUT, "furniture_pack2_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps({k: (v["tris_total"], v["fits"], v["scale_fit"]) for k, v in report.items()}))
