"""Butterbun Bakery: hero art-deco corner building assembled from the Crumbton kit.

    blender --background --factory-startup --python build_hero_building.py -- --out <dir>
    python build_hero_building.py --dry-run          (tri counts only, no Blender)

Footprint = the v0.3 Bakery shell (docs/world/BLUEPRINT.md, tools/studio/BuildGameplayGraybox.luau):
72 (X) x 56 (Roblox Z) studs, walls 2 thick, doorways 8 w x 10 h at W (back, centre),
S (front, x +20) and E (yard, Roblox z -8). Blender -Y = Roblox +Z (south, the sign side).
Origin = footprint centre at ground-floor level: place the pivot at Roblox (184, 0.5, -64)
(top of the zone FloorPad). Ground floor 0..16 (interior ceiling 15), upper floors 16-28 and
28-40 (not enterable: window glass carries a baked curtain / warm interior hint), roof 40,
parapet top 44.8, corner tower to ~59.

Outputs (<out>/fbx/bld_butterbun_bakery/):
    bld_butterbun_bakery.fbx            exterior LOD0 (one MeshPart per material family, textures embedded)
    bld_butterbun_bakery_LOD1.fbx       exterior LOD1
    bld_butterbun_bakery_Interior.fbx   walkable ground-floor interior (own model, streams separately)
    bld_butterbun_bakery_Collision.fbx  invisible box proxies (one box per object) + _Collision.json
"""

import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import build_building_kit as K  # noqa: E402
from build_building_kit import CORAL, MINT, PLASTER, BRICK, TILE, MB, WT  # noqa: E402

NAME = "bld_butterbun_bakery"
HX, HY = 36.0, 28.0
CEIL = 15.0
Z_ROOF = 40.0
PARAPET = Z_ROOF + K.PARAPET_TOP          # 44.8
TOWER = (28.0, 36.6, -28.6, -20.0)        # x0, x1, y0, y1 (protrudes 0.6 on S and E)
TOWER_TOP = 50.0
SIDES = K.side_frames(HX, HY)
BUDGET_LOD0 = 12000
COLLISION_MAX = 300

# Facade layouts in side-local u (from the side's start corner; see side_frames).
LAYOUT = {
    "S": dict(ground=[("store", 4), ("store", 16), ("store", 28), ("store", 40), ("door", 52)],
              upper=[("win", 4), ("win", 16), ("bal", 28), ("bal", 40), ("win", 52)],
              pil=[12, 24, 36, 48, 60]),
    "E": dict(ground=[("store", 8), ("store", 20), ("door", 32), ("brick", 44, 8)],
              upper=[("win", 8), ("win", 20), ("win", 32), ("win", 44)],
              pil=[16, 28, 40]),
    "N": dict(ground=[("brick", 4, 4), ("brick", 12, 8), ("brick", 24, 8), ("brick", 36, 8), ("brick", 48, 8),
                      ("brick", 60, 8)],
              upper=[("wall", 4, 4), ("win", 12), ("band", 24, 8), ("win", 36), ("band", 48, 8), ("win", 60)],
              pil=[8, 20, 32, 44, 56]),
    "W": dict(ground=[("brick", 4, 8), ("brick", 16, 8), ("door", 24), ("brick", 32, 8), ("brick", 44, 8)],
              upper=[("win", 4), ("band", 16, 8), ("win", 24), ("band", 32, 8), ("win", 44)],
              pil=[12, 40]),
}
AWNINGS = [("S", 4, 0.0, "coral", False), ("S", 16, 0.0, "coral", False), ("S", 28, 0.0, "coral", False),
           ("S", 40, 0.0, "coral", False), ("S", 52, 0.0, "mint", True), ("S", 64, 0.6, "mint", False),
           ("E", 8, 0.0, "coral", False), ("E", 20, 0.0, "coral", False), ("E", 32, 0.0, "mint", True),
           ("W", 24, 0.0, "coral", True)]
COUNTER = (-21.0, 9.0, -20.0, -16.0, 3.5)      # graybox Counter: 30 x 3.5 x 4 at local (-6, z +18)


def place(mb, fn, side, u, z=0.0, out=0.0, **kw):
    sub = MB()
    res = fn(sub, **kw)
    (sx, sy), a, inn, _ = SIDES[side]
    mb.add(sub, (sx + u * a[0] - out * inn[0], sy + u * a[1] - out * inn[1], z), a, inn)
    return res


def to_world(side, u, v=0.0):
    (sx, sy), a, inn, _ = SIDES[side]
    return (sx + u * a[0] + v * inn[0], sy + u * a[1] + v * inn[1])


def doors_world():
    """Door openings as world boxes (x0, x1, y0, y1) through the wall thickness."""
    out = []
    for side, lay in LAYOUT.items():
        for item in lay["ground"]:
            if item[0] == "door":
                p0, p1 = to_world(side, item[1], 0.0), to_world(side, item[1] + 8.0, WT)
                out.append((side, min(p0[0], p1[0]), max(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[1], p1[1])))
    return out


# =============================================================== exterior
def build_exterior(lod):
    mb = MB()
    openings = {s: [] for s in SIDES}
    for side, lay in LAYOUT.items():
        for item in lay["ground"]:
            kind, u = item[0], item[1]
            if kind == "store":
                for o in place(mb, K.p_storefront, side, u, lod=lod):
                    openings[side].append((u + o[0], u + o[1], o[2], o[3]))
            elif kind == "door":
                for o in place(mb, K.p_door_bay, side, u, lod=lod):
                    openings[side].append((u + o[0], u + o[1], o[2], o[3]))
            else:
                place(mb, K.p_wall, side, u, w=item[2], h=16.0, fam=BRICK, plinth=True, lod=lod)
        for z in (16.0, 28.0):
            for item in lay["upper"]:
                kind, u = item[0], item[1]
                if kind == "win":
                    place(mb, K.p_window_bay, side, u, z, lod=lod)
                elif kind == "bal":
                    place(mb, K.p_window_bay, side, u, z, door=True, lod=lod)
                    place(mb, K.p_balcony, side, u, z, lod=lod)
                elif kind == "band":
                    place(mb, K.p_wall, side, u, z, w=item[2], h=12.0, fam=CORAL, banded=True, lod=lod)
                else:
                    place(mb, K.p_wall, side, u, z, w=item[2], h=12.0, fam=CORAL, lod=lod)
        for u in lay["pil"]:
            place(mb, K.p_pilaster, side, u, h=PARAPET, lod=lod)
    for side in ("S", "W", "N"):                               # SE corner is the tower
        place(mb, K.p_corner_pilaster, side, 0.0, h=PARAPET, lod=lod)

    for side, u, out, col, high in AWNINGS:
        top = 14.6 if high else 11.9
        place(mb, K.p_awning, side, u, top - 3.2, out, stripe=K.T("awning_" + col), lod=lod)

    K.loop_sweep(mb, K.BELT_PROFILE, HX, HY, CEIL + 0.2, PLASTER)
    prof, fams = K.cornice_profile(lod)
    K.loop_sweep(mb, prof, HX, HY, Z_ROOF, fams)
    place(mb, K.p_parapet_crown, "S", 24.0, PARAPET, sunburst=True, lod=lod)
    place(mb, K.p_parapet_crown, "W", 20.0, PARAPET, sunburst=lod == 0, lod=lod)

    build_tower(mb, openings, lod)

    # roof deck + roof items
    mb.rect_z(Z_ROOF, -HX + 0.6, HX - 0.6, -HY + 0.6, HY - 0.6, 1, PLASTER)
    sub = MB()
    K.p_roof_cap(sub, lod=lod)
    mb.add(sub, (6.0, 12.0, Z_ROOF))
    sub = MB()
    K.p_water_tank(sub, lod=lod)
    mb.add(sub, (-18.0, 10.0, Z_ROOF))
    if lod == 0:
        for x, y in ((-4.0, -12.0), (18.0, -6.0)):
            mb.box(x, y, Z_ROOF, x + 2.4, y + 1.6, Z_ROOF + 1.6, K.RUBBER, "-x+x-y+y+z")

    # main sign (own MeshPart: SurfaceGui Face = Back, i.e. Roblox +Z) over the shopfronts
    place(mb, K.p_sign_board, "S", 18.0, 12.3, w=28.0, h=2.8, depth=1.1, lod=lod)
    # blade sign on the E facade pilaster (own MeshPart, SurfaceGuis on Front and Back)
    blade = (36.9, 39.9, -10.3, -9.7, 17.5, 31.5)
    x0, x1, y0, y1, z0, z1 = blade
    mb.rect_y(y0, x0, x1, z0, z1, -1, K.T("sign_board", "SignBlade"), "fit")
    mb.rect_y(y1, x0, x1, z0, z1, 1, K.T("sign_board", "SignBlade"), "fit")
    mb.box(x0, y0, z0, x1, y1, z1, K.T("gold", "SignBlade"), "-x+x-z+z")
    for z in (19.0, 29.5):
        mb.box(36.4, -10.1, z, x0, -9.9, z + 0.4, K.IRON, "-y+y+z-z")
    return mb, openings


def build_tower(mb, openings, lod):
    tx0, tx1, ty0, ty1 = TOWER
    # ground: wrap-around corner shop glass, 3-stud corner pier
    for o in place(mb, K.p_storefront, "S", 64.0, 0.0, 0.6, wall=MINT, o=(0.4, 5.6), wt=WT + 0.6, lod=lod):
        openings["S"].append((64.0 + o[0], 64.0 + o[1], o[2], o[3]))
    for o in place(mb, K.p_storefront, "E", 0.0, 0.0, 0.6, wall=MINT, o=(2.4, 7.6), wt=WT + 0.6, lod=lod):
        openings["E"].append((o[0], o[1], o[2], o[3]))
    for z in (16.0, 28.0):
        place(mb, K.p_window_bay, "S", 64.0, z, 0.6, wall=MINT, accent=CORAL, lod=lod)
        place(mb, K.p_window_bay, "E", 0.0, z, 0.6, wall=MINT, accent=CORAL, lod=lod)
    band_z = Z_ROOF + 1.4
    place(mb, K.p_tower_band, "S", 64.0, band_z, 0.6, w=8.6, h=TOWER_TOP - band_z, lod=lod)
    place(mb, K.p_tower_band, "E", -0.6, band_z, 0.6, w=8.6, h=TOWER_TOP - band_z, lod=lod)
    # corner strips + returns where the tower stands proud of the facades
    mb.rect_y(ty0, 36.0, tx1, 0.0, band_z, -1, MINT)
    mb.rect_x(tx1, ty0, -28.0, 0.0, band_z, 1, MINT)
    mb.rect_x(tx0, ty0, -28.0, 0.0, Z_ROOF, -1, MINT)
    mb.rect_y(ty1, 36.0, tx1, 0.0, Z_ROOF, 1, MINT)
    mb.rect_x(tx0, ty0, ty1, Z_ROOF, TOWER_TOP, -1, MINT)          # roof-facing sides
    mb.rect_y(ty1, tx0, tx1, Z_ROOF, TOWER_TOP, 1, MINT)
    # stepped crown + gold finial
    mb.box(tx0 - 0.3, ty0 - 0.3, TOWER_TOP, tx1 + 0.3, ty1 + 0.3, TOWER_TOP + 0.5, PLASTER)
    mb.box(tx0 + 0.9, ty0 + 0.9, TOWER_TOP + 0.5, tx1 - 0.9, ty1 - 0.9, TOWER_TOP + 2.6, MINT, "-x+x-y+y")
    mb.box(tx0 + 0.7, ty0 + 0.7, TOWER_TOP + 2.6, tx1 - 0.7, ty1 - 0.7, TOWER_TOP + 2.95, PLASTER)
    mb.box(tx0 + 2.1, ty0 + 2.1, TOWER_TOP + 2.95, tx1 - 2.1, ty1 - 2.1, TOWER_TOP + 4.8, MINT, "-x+x-y+y")
    mb.box(tx0 + 1.9, ty0 + 1.9, TOWER_TOP + 4.8, tx1 - 1.9, ty1 - 1.9, TOWER_TOP + 5.15, PLASTER)
    cx, cy = (tx0 + tx1) / 2.0, (ty0 + ty1) / 2.0
    mb.box(cx - 0.3, cy - 0.3, TOWER_TOP + 5.15, cx + 0.3, cy + 0.3, TOWER_TOP + 8.6, K.GOLD, "-x+x-y+y")
    if lod == 0:
        zc, r = TOWER_TOP + 9.1, 0.6
        tip, bot = (cx, cy, zc + r), (cx, cy, zc - r)
        ring = [(cx + r, cy, zc), (cx, cy + r, zc), (cx - r, cy, zc), (cx, cy - r, zc)]
        for i in range(4):
            a, b2 = ring[i], ring[(i + 1) % 4]
            mid = ((a[0] + b2[0]) / 2 - cx, (a[1] + b2[1]) / 2 - cy)
            mb.face([a, b2, tip], K.GOLD, None, (mid[0], mid[1], 1))
            mb.face([b2, a, bot], K.GOLD, None, (mid[0], mid[1], -1))


# =============================================================== interior (own model)
def build_interior(openings, lod):
    mb = MB()
    for side, (start, a, inn, length) in SIDES.items():
        sub = MB()
        K.wall_holes(sub, WT, length - WT, 0.0, CEIL, [o for o in openings[side]], PLASTER, y=WT, facing=1)
        mb.add(sub, (start[0], start[1], 0.0), a, inn)
        if lod == 0:                                           # skirting
            sub = MB()
            xs = [WT] + sorted(c for o in openings[side] if o[2] < 0.5 for c in (o[0], o[1])) + [length - WT]
            for xa, xb in zip(xs[0::2], xs[1::2]):
                if xb - xa > 0.1:
                    sub.box(max(xa, WT), WT, 0.0, min(xb, length - WT), WT + 0.12, 0.6, K.WOOD, "+y+z")
            mb.add(sub, (start[0], start[1], 0.0), a, inn)
    mb.rect_z(0.03, -HX + WT, HX - WT, -HY + WT, HY - WT, 1, TILE)
    mb.rect_z(CEIL, -HX + WT, HX - WT, -HY + WT, HY - WT, -1, PLASTER)
    # counter (top = graybox spawn surface, Roblox y 4)
    x0, x1, y0, y1, top = COUNTER
    mb.box(x0 + 0.3, y0 + 0.3, 0.0, x1 - 0.3, y1 - 0.3, 0.4, K.RUBBER, "-x+x-y+y")
    mb.box(x0, y0, 0.4, x1, y1, top - 0.3, K.PANEL, "-x+x-y+y")
    mb.box(x0 - 0.3, y0 - 0.3, top - 0.3, x1 + 0.3, y1 + 0.3, top, K.MARBLE)
    # door leaves parked fully open against the inner wall (decor, no collision)
    for side, lay in LAYOUT.items():
        for item in lay["ground"]:
            if item[0] == "door":
                for du in (-4.0, 8.0):
                    place(mb, K.p_door_leaf, side, item[1] + du, 0.0, -(WT + 0.03), lod=lod)
    if lod == 0:                                               # deco pendant lamps
        for x in (-16.0, -2.0, 12.0):
            mb.box(x - 0.06, -6.06, 12.6, x + 0.06, -5.94, CEIL, K.IRON, "-x+x-y+y")
            seg, r0, r1 = 8, 0.3, 1.3
            for i in range(seg):
                a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
                pts = [(x + r1 * math.cos(a0), -6 + r1 * math.sin(a0), 11.6),
                       (x + r1 * math.cos(a1), -6 + r1 * math.sin(a1), 11.6),
                       (x + r0 * math.cos(a1), -6 + r0 * math.sin(a1), 12.6),
                       (x + r0 * math.cos(a0), -6 + r0 * math.sin(a0), 12.6)]
                am = (a0 + a1) / 2
                mb.face(pts, K.GOLD, None, (math.cos(am), math.sin(am), 0.6))
            mb.face([(x + 1.1 * math.cos(2 * math.pi * i / 8), -6 + 1.1 * math.sin(2 * math.pi * i / 8), 11.7)
                     for i in range(8)], K.T("sign_board"), None, (0, 0, -1))
    return mb


# =============================================================== collision proxy
def collision_boxes():
    """(name, x0, y0, z0, x1, y1, z1) world boxes. Doorways 8 x 10 stay open."""
    tx0, tx1, ty0, ty1 = TOWER
    return [
        ("Floor", -HX, -HY, -0.5, HX, HY, 0.03),
        ("WallS_W", -HX, -HY, 0, 16, -HY + WT, CEIL), ("WallS_E", 24, ty0, 0, tx1, -HY + WT, CEIL),
        ("LintelS", 16, -HY, 10, 24, -HY + WT, CEIL),
        ("WallE_S", HX - WT, -HY + WT, 0, tx1, 4, CEIL), ("WallE_N", HX - WT, 12, 0, HX, HY, CEIL),
        ("LintelE", HX - WT, 4, 10, HX, 12, CEIL),
        ("WallN", -HX, HY - WT, 0, HX, HY, CEIL),
        ("WallW_S", -HX, -HY + WT, 0, -HX + WT, -4, CEIL), ("WallW_N", -HX, 4, 0, -HX + WT, HY - WT, CEIL),
        ("LintelW", -HX, -4, 10, -HX + WT, 4, CEIL),
        ("UpperMass", -HX, -HY, CEIL, HX, HY, Z_ROOF),
        ("Tower", tx0, ty0, CEIL, tx1, ty1, TOWER_TOP + 0.5),
        ("ParapetS", -HX, -HY, Z_ROOF, HX, -HY + 0.6, PARAPET), ("ParapetN", -HX, HY - 0.6, Z_ROOF, HX, HY, PARAPET),
        ("ParapetW", -HX, -HY + 0.6, Z_ROOF, -HX + 0.6, HY - 0.6, PARAPET),
        ("ParapetE", HX - 0.6, -HY + 0.6, Z_ROOF, HX, HY - 0.6, PARAPET),
        ("Counter", COUNTER[0] - 0.3, COUNTER[2] - 0.3, 0, COUNTER[1] + 0.3, COUNTER[3] + 0.3, COUNTER[4]),
        ("RoofBulkhead", 5.75, 11.75, Z_ROOF, 14.25, 18.25, Z_ROOF + 7.45),
        ("WaterTank", -21.4, 6.6, Z_ROOF, -14.6, 13.4, Z_ROOF + 11.4),
    ]


def check_doorways(boxes, render_faces):
    """Every doorway volume (8 w x 10 h through the wall) must be free of collision boxes
    and of render geometry."""
    errs = []
    for side, x0, x1, y0, y1 in doors_world():
        if abs((x1 - x0) - 8.0) > 1e-6 and abs((y1 - y0) - 8.0) > 1e-6:
            errs.append("door %s not 8 wide" % side)
        e = 0.05
        for name, bx0, by0, bz0, bx1, by1, bz1 in boxes:
            if bx0 < x1 - e and bx1 > x0 + e and by0 < y1 - e and by1 > y0 + e and bz0 < 10 - e and bz1 > 0.03 + e:
                errs.append("door %s blocked by collision %s" % (side, name))
        for pts, fam, uv in render_faces:
            for p in pts:
                if x0 + e < p[0] < x1 - e and y0 + e < p[1] < y1 - e and 0.1 < p[2] < 10 - e:
                    errs.append("door %s has render geometry (%s)" % (side, fam))
                    break
            if len(errs) > 6:
                return errs
    return errs


# =============================================================== previews
def setup_preview_scene(tex_dir):
    import bpy
    import pbr_bake
    scene = bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=True)
    for attr, val in (("taa_render_samples", 64), ("use_raytracing", True), ("use_shadows", True),
                      ("use_gtao", True), ("gtao_distance", 2.0)):
        try:
            setattr(scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Strength"].default_value = 1.0
    try:
        sky = nt.nodes.new("ShaderNodeTexSky")
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        try:
            sky.sun_elevation = math.radians(48)
            sky.sun_rotation = math.radians(150)
            sky.sun_disc = False
        except AttributeError:
            pass
        bg.inputs["Strength"].default_value = 0.35
    except Exception:                                      # noqa: BLE001
        bg.inputs["Color"].default_value = (0.45, 0.62, 0.9, 1.0)
    stage = bpy.data.collections.new("_preview")
    scene.collection.children.link(stage)
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 4.2
    sun.data.color = (1.0, 0.93, 0.8)
    sun.data.angle = math.radians(1.5)
    stage.objects.link(sun)
    sun.location = (60, -90, 80)
    pbr_bake._look_at(sun, (0, 0, 0))
    # preview-only street: red brick sidewalk, curb, asphalt
    g = MB()
    g.box(-62, -46, -0.35, 62, 46, -0.01, BRICK, "+z-y+y-x+x")
    g.box(-62, -47, -0.35, 62, -46, -0.01, K.STONE, "+z-y")
    road = K.build_objects(g, "_preview_ground", stage, tex_dir)
    asphalt = bpy.data.materials.new("_asphalt")
    asphalt.use_nodes = True
    b = asphalt.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
    b.inputs["Roughness"].default_value = 0.9
    me = bpy.data.meshes.new("_asphalt")
    me.from_pydata([(-400, -400, -0.36), (400, -400, -0.36), (400, 400, -0.36), (-400, 400, -0.36)], [], [(0, 1, 2, 3)])
    me.materials.append(asphalt)
    stage.objects.link(bpy.data.objects.new("_asphalt", me))
    # preview-only sign lettering (real text is a SurfaceGui in Studio)
    txt_mat = bpy.data.materials.new("_sign_text")
    txt_mat.use_nodes = True
    tb = txt_mat.node_tree.nodes.get("Principled BSDF")
    tb.inputs["Base Color"].default_value = (0.45, 0.09, 0.05, 1)
    tb.inputs["Roughness"].default_value = 0.4

    def text(body, loc, rot, size):
        cu = bpy.data.curves.new("_txt", "FONT")
        cu.body = body
        cu.size = size
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.extrude = 0.03
        cu.space_line = 0.85
        ob = bpy.data.objects.new("_txt", cu)
        ob.location = loc
        ob.rotation_euler = rot
        ob.data.materials.append(txt_mat)
        stage.objects.link(ob)

    text("BUTTERBUN BAKERY", (-4.0, -HY - 1.16, 13.7), (math.radians(90), 0, 0), 2.1)
    for y, rz in ((-10.34, 0.0), (-9.66, math.pi)):
        text("B\nA\nK\nE\nR\nY", (38.4, y, 24.5), (math.radians(90), 0, rz), 1.9)
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    return cam, [o for o in road.values()]


def render_view(cam, loc, target, lens, path, res=(1280, 720)):
    import bpy
    import pbr_bake
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    cam.location = loc
    cam.data.lens = lens
    cam.data.clip_end = 2000
    pbr_bake._look_at(cam, target)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


# =============================================================== main
def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the Butterbun Bakery hero building.")
    p.add_argument("--out")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--regen-textures", action="store_true", help="rebuild the shared maps even if present")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def collision_mb():
    mbs = []
    for name, *bx in collision_boxes():
        b = MB()
        b.box(*bx, fam="Collision")
        mbs.append((name, b))
    return mbs


def summarize(ext0, ext1, int0, int1):
    def per_group(mb):
        return K.groups_of(mb)
    return per_group(ext0), per_group(ext1), per_group(int0), per_group(int1)


def run_dry():
    ext0, op = build_exterior(0)
    ext1, _ = build_exterior(1)
    int0, int1 = build_interior(op, 0), build_interior(op, 1)
    g = summarize(ext0, ext1, int0, int1)
    col = sum(b.tris() for _, b in collision_mb())
    print("Butterbun Bakery (dry run)")
    print("  exterior LOD0 %d %s" % (ext0.tris(), g[0]))
    print("  exterior LOD1 %d %s" % (ext1.tris(), g[1]))
    print("  interior LOD0 %d %s" % (int0.tris(), g[2]))
    print("  interior LOD1 %d %s" % (int1.tris(), g[3]))
    print("  total LOD0 %d  LOD1 %d (%.0f%%)  collision %d" % (ext0.tris() + int0.tris(), ext1.tris() + int1.tris(),
          100.0 * (ext1.tris() + int1.tris()) / (ext0.tris() + int0.tris()), col))
    errs = check_doorways([(n, *b) for n, *b in collision_boxes()], ext0.faces + int0.faces)
    print("  doorways:", "; ".join(errs) or "clear")
    return bool(errs)


def run_blender(args):
    import bpy
    import pbr_bake
    out = os.path.abspath(args.out)
    tex_dir = os.path.join(out, "fbx", K.TEX_DIR_NAME)
    folder = os.path.join(out, "fbx", NAME)
    pbr_bake.clear_scene()
    K.generate_textures(tex_dir, reuse=not args.regen_textures)

    ext0, openings = build_exterior(0)
    ext1, _ = build_exterior(1)
    int0, int1 = build_interior(openings, 0), build_interior(openings, 1)
    scene = bpy.context.scene

    def coll(name):
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        return c

    c_ext, c_int, c_col = coll(NAME), coll(NAME + "_Interior"), coll(NAME + "_Collision")
    e0 = K.build_objects(ext0, NAME, c_ext, tex_dir)
    e1 = K.build_objects(ext1, NAME, c_ext, tex_dir, suffix="_LOD1")
    i0 = K.build_objects(int0, NAME + "_Int", c_int, tex_dir)
    i1 = K.build_objects(int1, NAME + "_Int", c_int, tex_dir, suffix="_LOD1")
    for o in i1.values():
        o.hide_render = True
        o.hide_set(True)
    for o in e1.values():
        o.hide_render = True
        o.hide_set(True)
    cols = []
    for name, b in collision_mb():
        objs = K.build_objects(b, NAME + "_Col_" + name, c_col, tex_dir)
        for o in objs.values():
            o.name = o.data.name = NAME + "_Col_" + name
            o.hide_render = True
            cols.append(o)

    errs = []
    for o in list(e0.values()) + list(e1.values()) + list(i0.values()) + list(i1.values()):
        errs += ["%s: %s" % (o.name, e) for e in K.check_obj(o)]
    t = lambda d: sum(K.tri_count(o) for o in d.values())  # noqa: E731
    te0, te1, ti0, ti1 = t(e0), t(e1), t(i0), t(i1)
    tcol = sum(K.tri_count(o) for o in cols)
    if te0 + ti0 > BUDGET_LOD0:
        errs.append("LOD0 %d > %d" % (te0 + ti0, BUDGET_LOD0))
    if tcol > COLLISION_MAX:
        errs.append("collision %d > %d tris" % (tcol, COLLISION_MAX))
    errs += check_doorways([(n, *b) for n, *b in collision_boxes()], ext0.faces + int0.faces)

    os.makedirs(folder, exist_ok=True)
    K.export_objects(list(e0.values()), os.path.join(folder, NAME + ".fbx"), embed=True)
    K.export_objects(list(e1.values()), os.path.join(folder, NAME + "_LOD1.fbx"), embed=False)
    K.export_objects(list(i0.values()), os.path.join(folder, NAME + "_Interior.fbx"), embed=False)
    K.export_objects(cols, os.path.join(folder, NAME + "_Collision.fbx"), embed=False)
    boxes = []
    for name, x0, y0, z0, x1, y1, z1 in collision_boxes():   # Roblox frame: X = x, Y = z, Z = -y
        boxes.append(dict(name=name, size=[round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3)],
                          offset=[round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round(-(y0 + y1) / 2, 3)]))
    with open(os.path.join(folder, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(pivot_note="offsets are studs from the model pivot (footprint centre, ground-floor level); "
                       "Roblox axes", boxes=boxes), fh, indent=2)

    mats = sorted(set(K.GROUP_MAT.get(g, g) for g in list(e0) + list(i0)))
    texs = sorted(set(f for m in mats for f in K.TEXSETS[m].values()))
    mem = K.tex_memory_mb(len(texs))
    xs = [p[0] for f in ext0.faces for p in f[0]]
    ys = [p[1] for f in ext0.faces for p in f[0]]
    zs = [p[2] for f in ext0.faces for p in f[0]]
    report = dict(
        name=NAME,
        exterior=dict(meshparts=len(e0), parts={o.name: K.tri_count(o) for o in e0.values()},
                      tris_lod0=te0, tris_lod1=te1),
        interior=dict(meshparts=len(i0), parts={o.name: K.tri_count(o) for o in i0.values()},
                      tris_lod0=ti0, tris_lod1=ti1),
        total=dict(meshparts=len(e0) + len(i0), tris_lod0=te0 + ti0, tris_lod1=te1 + ti1,
                   lod1_ratio=round((te1 + ti1) / float(te0 + ti0), 2)),
        collision=dict(boxes=len(cols), tris=tcol),
        bounds=dict(x=[min(xs), max(xs)], y=[min(ys), max(ys)], z=[min(zs), max(zs)]),
        doors=[dict(side=d[0], x=[d[1], d[2]], y=[d[3], d[4]], w=8, h=10) for d in doors_world()],
        textures=texs, texture_size=K.TEX_SIZE,
        texture_memory_mb=dict(rgba8_with_mips=round(mem[0], 1), compressed_est=round(mem[1], 1)),
        errors=errs,
    )
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, NAME + ".blend"))

    print("")
    print("Butterbun Bakery")
    for label, d in (("exterior", e0), ("interior", i0)):
        for o in d.values():
            print("  %-48s %6d" % (o.name, K.tri_count(o)))
    print("  exterior LOD0 %d / LOD1 %d   interior LOD0 %d / LOD1 %d" % (te0, te1, ti0, ti1))
    print("  TOTAL LOD0 %d (budget %d)  LOD1 %d (%.0f%%)  MeshParts %d  collision %d boxes / %d tris"
          % (te0 + ti0, BUDGET_LOD0, te1 + ti1, 100.0 * (te1 + ti1) / (te0 + ti0), len(e0) + len(i0), len(cols), tcol))
    print("  bounds x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f" % (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
    print("  textures %d x %d px, est %.1f MB RGBA8 / %.1f MB compressed" % (len(texs), K.TEX_SIZE, mem[0], mem[1]))
    print("  checks:", "; ".join(errs) or "all ok")

    if not args.no_previews:
        for o in cols:
            o.hide_render = True
        cam, _ = setup_preview_scene(tex_dir)
        prev = os.path.join(out, "previews")
        os.makedirs(prev, exist_ok=True)
        render_view(cam, (92, -112, 52), (2, -6, 19), 35, os.path.join(prev, "building_butterbun_bakery.png"))
        render_view(cam, (44, -58, 4.5), (6, -27, 15), 20, os.path.join(prev, "building_butterbun_bakery_street.png"))
        render_view(cam, (-30, -23, 5.5), (16, 6, 4.0), 15, os.path.join(prev, "building_butterbun_bakery_interior.png"))
        print("  previews written to", prev)
    return bool(errs)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = _parse(argv)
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
