"""Auctioneer streaming gear tiers: 3 upgrade tiers for each Streaming Quality slot (camera, light, mic, monitor).

Built like furniture pack 1: every model fits inside its catalog hitbox (Roblox X, Y(height), Z(depth) ->
Blender X, Z, Y), pivot bottom centre, front faces -Y (-> -Z in Roblox). Hard-surface technique (researched
2026-12-20): chamfered bevels on every box, smooth shading + sharp-by-angle edges + Weighted Normal so
bevels shade crisp and cylinders round, cartoon colours, emissive screens/LEDs.

    blender --background --factory-startup --python build_gear_tiers.py -- --out <dir>            renders only
    blender --background --factory-startup --python build_gear_tiers.py -- --out <dir> --export   + LOD1 + FBX
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import auc_common as A  # noqa: E402
from mathutils import Vector  # noqa: E402

OUT, EXPORT, _ = A.args()
A.reset()

# slot -> tier list. (model, Roblox hitbox X, Y height, Z depth)
TIERS = {
    "camera": [("furn_gear_phone_tripod", 1.5, 4.5, 1.5), ("furn_gear_webcam", 0.9, 0.8, 0.6),
               ("furn_gear_dslr_tripod", 2, 5, 2)],
    "light": [("furn_gear_ring_light", 1.5, 5, 1.5), ("furn_gear_softbox", 2.5, 6, 2),
              ("furn_gear_rgb_tubes", 2.5, 5.5, 1.5)],
    "mic": [("furn_gear_headset", 0.9, 1.1, 0.7), ("furn_gear_usb_mic", 0.6, 1.2, 0.6),
            ("furn_gear_boom_mic", 1.2, 2.4, 2.0)],
    "monitor": [("furn_gear_single_monitor", 2.4, 1.8, 0.8), ("furn_gear_dual_monitor", 4, 2, 1),
                ("furn_gear_triple_monitor", 6, 2.2, 1.6)],
}
CATALOG = {m: (w, h, d) for tl in TIERS.values() for (m, w, h, d) in tl}

# ---------------------------------------------------------------- materials
BODY = A.mat("gear_body", "#23262E", rough=0.45, metal=0.15)
BODY2 = A.mat("gear_body2", "#3A3F4B", rough=0.5, metal=0.2)
STEEL = A.mat("steel", "#9AA3AD", rough=0.35, metal=0.8)
CHROME = A.mat("chrome", "#D5DBE2", rough=0.2, metal=0.95)
RUBBER = A.mat("rubber", "#15171C", rough=0.9)
WHITE = A.mat("white_plastic", "#F4F2EC", rough=0.4)
LENS = A.mat("lens_glass", "#1B2A4A", rough=0.05, metal=0.3)
LENS_SHINE = A.mat("lens_shine", "#7FB6FF", emit=0.8)
SCREEN = A.mat("screen_bg", "#141A2E", emit=1.0)
VIDEO = A.mat("screen_video", "#5B8CFF", emit=1.6)
VIDEO2 = A.mat("screen_video2", "#FF9F45", emit=1.6)
VIDEO3 = A.mat("screen_video3", "#47D18C", emit=1.6)
TEXTL = A.mat("screen_text", "#E9ECF5", emit=1.2)
CHAT_A = A.mat("chat_name_a", "#FF6FB5", emit=1.5)
CHAT_B = A.mat("chat_name_b", "#FFD166", emit=1.5)
LIVE = A.mat("live_red", "#FF3B4E", emit=3.0)
GREEN = A.mat("green_led", "#39FF88", emit=3.0)
CYAN = A.mat("cyan_led", "#3FE0FF", emit=3.0)
PINK = A.mat("pink_led", "#FF4FD8", emit=4.0)
PURPLE = A.mat("purple_led", "#8A5CFF", emit=4.0)
RING = A.mat("ring_light", "#FFF8EC", emit=4.0)
DIFF = A.mat("softbox_diffuser", "#FFFBEF", emit=3.0)
PHONE_CASE = A.mat("phone_case", "#FF6FAE", rough=0.5)
GRILLE = A.mat("mic_grille", "#B9C0CA", rough=0.35, metal=0.7)
FOAM = A.mat("foam", "#2B2F38", rough=1.0)
ORANGE = A.mat("lock_orange", "#FF8A3D", rough=0.45)
MINT = A.mat("accent_mint", "#5ED6B2", rough=0.45)
CUSHION = A.mat("cushion", "#3B3350", rough=0.9)
SAND = A.mat("sandbag", "#7A5C3A", rough=0.95)
GOLD = A.mat("gold", "#F2C14E", rough=0.3, metal=0.7)
POPMESH = A.mat("pop_mesh", "#3A3F4B", rough=0.8, alpha=0.6)


# ---------------------------------------------------------------- helpers
def tube(name, p0, p1, r, material, verts=12, r2=None):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    o = A.cyl(name, r, d.length, material=material, verts=verts, r2=r2)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.location = (v0 + v1) / 2
    A.apply_tf(o)
    return o


def open_cyl(name, r, depth, loc, material, r2=None, verts=28):
    """Cylinder/cone shell with no end caps (a lens hood), thickened inward."""
    o = A.cyl(name, r, depth, loc=(0, 0, 0), material=material, verts=verts, r2=r2)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.z) > 0.9], context="FACES_ONLY")
    bm.to_mesh(o.data)
    bm.free()
    md = o.modifiers.new("solid", "SOLIDIFY")
    md.thickness = 0.025
    A.apply_mods(o)
    o.location = loc
    A.apply_tf(o)
    return o


def grp(parts, name, rot=(0, 0, 0), loc=(0, 0, 0)):
    """Join a sub-assembly built around the origin, then rotate (deg, XYZ) and move it."""
    o = A.join(parts, name)
    o.rotation_euler = [math.radians(v) for v in rot]
    o.location = loc
    A.apply_tf(o)
    return o


def cut_below(o, z):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < z], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()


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
    W, H, D = CATALOG[name]
    mn, mx = A.bounds([o])
    size = mx - mn
    s = min(1.0, W / size.x, D / size.y, H / size.z)
    if s < 1.0:
        o.scale = (s, s, s)
        A.apply_tf(o)
    A.to_floor(o)
    o["scale_fit"] = s
    shade(o)
    return o


def tripod(hub_z, spread, r_up, r_lo, legs_mat=BODY, lock_mat=ORANGE):
    """Three-leg tripod: thick upper sections, thin lower sections, flip locks, rubber feet, spreader."""
    p = [A.cyl("hub", 0.13, 0.16, loc=(0, 0, hub_z), material=BODY2, verts=16)]
    for i in range(3):
        a = math.radians(90 + i * 120)
        top = Vector((0.1 * math.cos(a), 0.1 * math.sin(a), hub_z - 0.04))
        foot = Vector((spread * math.cos(a), spread * math.sin(a), 0.07))
        mid = top.lerp(foot, 0.55)
        p.append(tube("legU", top, mid, r_up, legs_mat, 10))
        p.append(tube("legL", mid, foot, r_lo, STEEL, 10))
        p.append(tube("lock", top.lerp(foot, 0.53), top.lerp(foot, 0.6), r_up * 1.45, lock_mat, 10))
        p.append(A.sphere("foot", r_lo * 1.6, loc=(foot.x, foot.y, r_lo * 1.6), material=RUBBER, seg=10, rings=6))
        sp = top.lerp(foot, 0.35)
        p.append(tube("spreader", (0, 0, hub_z * 0.45), (sp.x, sp.y, hub_z * 0.45 + 0.02), 0.02, STEEL, 6))
    p.append(A.cyl("spreadHub", 0.06, 0.06, loc=(0, 0, hub_z * 0.45), material=BODY2, verts=10))
    return p


def flat_screen(w, h, loc, content):
    """Screen face in the X/Z plane facing -Y at y=loc.y; content blocks are (x, z, bw, bh, mat) fractions."""
    x0, y0, z0 = loc
    p = [A.box("screen", (w, 0.01, h), loc=(x0, y0, z0), material=SCREEN)]
    for (cx, cz, bw, bh, m) in content:
        p.append(A.box("ui", (bw * w, 0.006, bh * h), loc=(x0 + cx * w, y0 - 0.007, z0 + cz * h), material=m))
    return p


def ui_stream():
    """Streaming dashboard: video, LIVE badge, viewer pill, chat column."""
    c = [(-0.14, 0.08, 0.64, 0.7, VIDEO), (-0.38, 0.36, 0.12, 0.08, LIVE), (-0.22, 0.36, 0.14, 0.07, TEXTL),
         (-0.14, -0.38, 0.64, 0.08, BODY2)]
    for k in range(6):
        z = 0.36 - k * 0.14
        c.append((0.27, z, 0.06, 0.05, CHAT_A if k % 2 else CHAT_B))
        c.append((0.37, z, 0.13, 0.04, TEXTL))
    return c


def ui_game():
    return [(0, 0.05, 0.92, 0.78, VIDEO3), (-0.3, -0.38, 0.2, 0.06, TEXTL), (0.35, 0.38, 0.18, 0.08, VIDEO2),
            (0, 0.05, 0.08, 0.08, TEXTL)]


def ui_auction():
    return [(-0.2, 0.1, 0.5, 0.6, VIDEO2), (0.28, 0.3, 0.36, 0.1, LIVE), (0.28, 0.12, 0.36, 0.08, GOLD),
            (0.28, -0.05, 0.36, 0.06, TEXTL), (0.28, -0.18, 0.36, 0.06, TEXTL), (-0.2, -0.36, 0.5, 0.08, GREEN)]


def phone(w, h, d, case=PHONE_CASE, content=None):
    """Landscape phone centred at origin, screen facing -Y."""
    p = [A.panel("case", w, h, d, 0.07, case, (0, 0, 0), seg=4)]
    p += flat_screen(w - 0.08, h - 0.08, (0, -d / 2 - 0.004, 0), content or ui_stream())
    p.append(A.cyl("selfie", 0.018, 0.01, loc=(-w / 2 + 0.05, -d / 2 - 0.012, 0), material=LENS, verts=10,
                   rot=(90, 0, 0)))
    p.append(A.panel("bump", 0.2, 0.2, 0.025, 0.05, BODY, (w / 2 - 0.16, d / 2 + 0.012, 0.06), seg=3))
    for (bx, bz) in [(-0.04, 0.04), (0.04, 0.04), (-0.04, -0.04)]:
        p.append(A.cyl("bcam", 0.03, 0.015, loc=(w / 2 - 0.16 + bx, d / 2 + 0.03, 0.06 + bz), material=LENS,
                       verts=12, rot=(90, 0, 0)))
    return p


def curved_panel(name, w, h, d, R, material, n=16):
    """Slab curved around a vertical axis; centre at y=0, edges wrap toward the viewer (-Y), thickness to +Y."""
    t = w / R
    verts, faces = [], []
    for i in range(n + 1):
        th = -t / 2 + t * i / n
        for rr in (R, R + d):
            x, y = rr * math.sin(th), rr * math.cos(th) - R
            verts.append((x, y, -h / 2))
            verts.append((x, y, h / 2))
    for i in range(n):
        a, b = i * 4, (i + 1) * 4
        faces.append((a + 0, b + 0, b + 1, a + 1))
        faces.append((a + 2, a + 3, b + 3, b + 2))
        faces.append((a + 1, b + 1, b + 3, a + 3))
        faces.append((a + 0, a + 2, b + 2, b + 0))
    faces.append((0, 1, 3, 2))
    e = n * 4
    faces.append((e + 0, e + 2, e + 3, e + 1))
    o = A.mesh_obj(name, verts, faces, material)
    A.fix_normals(o)
    return o


def arc_place(x, R):
    th = x / R
    return R * math.sin(th), R * math.cos(th) - R, -math.degrees(th)


def curved_screen(w, h, R, content, inset=0.06):
    p = [curved_panel("bezel", w, h, 0.09, R, BODY)]
    sc = curved_panel("screen", w - 2 * inset, h - 2 * inset, 0.01, R, SCREEN)
    sc.location = (0, -0.006, 0)
    A.apply_tf(sc)
    p.append(sc)
    sw, shh = w - 2 * inset, h - 2 * inset
    for (cx, cz, bw, bh, m) in content:
        segs = max(1, int(bw * sw / 0.2))
        for k in range(segs):
            xx = (cx - bw / 2 + bw * (k + 0.5) / segs) * sw
            px, py, yaw = arc_place(xx, R)
            b = A.box("ui", (bw * sw / segs + 0.006, 0.006, bh * shh), material=m)
            b.rotation_euler = (0, 0, math.radians(yaw))
            b.location = (px, py - 0.013, cz * shh)
            A.apply_tf(b)
            p.append(b)
    return p


def monitor_flat(w, h, content):
    """Flat monitor centred at origin, screen facing -Y, back housing and vents."""
    p = [A.panel("bezel", w, h, 0.08, 0.05, BODY, (0, 0, 0), seg=3)]
    p += flat_screen(w - 0.1, h - 0.12, (0, -0.045, 0.01), content)
    p.append(A.panel("back", w * 0.55, h * 0.55, 0.12, 0.12, BODY2, (0, 0.09, -0.03), seg=4))
    for k in range(5):
        p.append(A.box("vent", (w * 0.32, 0.01, 0.025), loc=(0, 0.155, h * 0.12 - k * 0.06), material=RUBBER))
    p.append(A.box("chin", (w * 0.94, 0.02, 0.05), loc=(0, -0.045, -h / 2 + 0.03), material=BODY2))
    p.append(A.cyl("power", 0.02, 0.01, loc=(w / 2 - 0.1, -0.06, -h / 2 + 0.03), material=CYAN, verts=8,
                   rot=(90, 0, 0)))
    return p


# ================================================================ CAMERA TIERS
def phone_tripod():  # T1 starter
    hub = 2.3
    p = tripod(hub, 0.66, 0.05, 0.035)
    p.append(A.cyl("column", 0.045, 1.5, loc=(0, 0, hub + 0.6), material=STEEL, verts=12))
    p.append(A.cyl("colLock", 0.075, 0.14, loc=(0, 0, hub + 0.12), material=ORANGE, verts=12))
    p.append(A.cyl("crankHub", 0.05, 0.08, loc=(0.12, 0, hub + 0.12), material=BODY2, verts=10, rot=(0, 90, 0)))
    p.append(A.box("crank", (0.04, 0.03, 0.18), loc=(0.17, 0, hub + 0.06), material=BODY2, bevel=0.01))
    top = hub + 1.35
    p.append(A.sphere("ball", 0.08, loc=(0, 0, top + 0.05), material=BODY2, seg=14, rings=8))
    p.append(A.cyl("ballCup", 0.08, 0.06, loc=(0, 0, top), material=BODY, verts=14))
    p.append(A.box("clampBar", (0.5, 0.1, 0.08), loc=(0, 0, top + 0.17), material=BODY, bevel=0.025, seg=2))
    W, H, D = 0.9, 0.44, 0.05
    pz = top + 0.21 + H / 2
    p.append(grp(phone(W, H, D), "phone", loc=(0, 0, pz)))
    for sx in (-1, 1):
        p.append(A.box("grip", (0.07, 0.13, 0.12), loc=(sx * 0.22, 0, top + 0.24), material=BODY, bevel=0.02))
        p.append(A.box("gripPad", (0.05, 0.08, 0.06), loc=(sx * 0.22, -0.065, top + 0.27), material=RUBBER))
    p.append(A.box("gripTop", (0.36, 0.1, 0.07), loc=(0, 0, pz + H / 2 + 0.035), material=BODY, bevel=0.02))
    a = math.radians(210)
    rx, ry = 0.36 * math.cos(a), 0.36 * math.sin(a)
    p.append(A.box("remote", (0.1, 0.04, 0.16), loc=(rx, ry - 0.06, 1.15), material=WHITE, bevel=0.02))
    p.append(A.cyl("remoteBtn", 0.025, 0.01, loc=(rx, ry - 0.085, 1.17), material=LIVE, verts=10, rot=(90, 0, 0)))
    return finish(p, "furn_gear_phone_tripod")


def webcam():  # T2 (sits on a desk)
    p = []
    for i in range(3):
        a = math.radians(90 + i * 120)
        p.append(tube("miniLeg", (0, 0, 0.32), (0.3 * math.cos(a), 0.2 * math.sin(a), 0.02), 0.022, BODY, 8))
        p.append(A.sphere("miniFoot", 0.03, loc=(0.3 * math.cos(a), 0.2 * math.sin(a), 0.03), material=RUBBER,
                          seg=8, rings=4))
    p.append(A.cyl("miniHub", 0.05, 0.08, loc=(0, 0, 0.34), material=BODY2, verts=12))
    p.append(A.sphere("miniBall", 0.045, loc=(0, 0, 0.41), material=BODY2, seg=10, rings=6))
    body = [A.box("camBody", (0.78, 0.26, 0.24), loc=(0, 0, 0), material=BODY, bevel=0.1, seg=4)]
    body.append(A.box("faceplate", (0.66, 0.02, 0.18), loc=(0, -0.13, 0), material=BODY2, bevel=0.006, seg=2))
    body.append(A.cyl("lensRing", 0.085, 0.05, loc=(0, -0.145, 0), material=CHROME, verts=24, rot=(90, 0, 0)))
    body.append(A.cyl("lens", 0.065, 0.03, loc=(0, -0.165, 0), material=LENS, verts=24, rot=(90, 0, 0)))
    body.append(A.cyl("lensGlint", 0.018, 0.01, loc=(-0.025, -0.18, 0.025), material=LENS_SHINE, verts=8,
                      rot=(90, 0, 0)))
    body.append(A.box("shutter", (0.12, 0.015, 0.035), loc=(0, -0.15, 0.085), material=WHITE, bevel=0.006))
    body.append(A.cyl("led", 0.014, 0.01, loc=(0.16, -0.145, 0.03), material=GREEN, verts=8, rot=(90, 0, 0)))
    for sx in (-1, 1):
        for k in range(4):
            body.append(A.box("micSlit", (0.012, 0.012, 0.07), loc=(sx * (0.24 + k * 0.025), -0.143, 0),
                              material=RUBBER))
    body.append(A.box("brand", (0.14, 0.012, 0.025), loc=(-0.2, -0.143, -0.06), material=CYAN))
    body.append(A.box("mount", (0.14, 0.12, 0.06), loc=(0, 0, -0.14), material=BODY2, bevel=0.02))
    p.append(grp(body, "camHead", rot=(-6, 0, 0), loc=(0, 0, 0.6)))
    return finish(p, "furn_gear_webcam")


def dslr_tripod():  # T3 legendary
    hub = 2.9
    p = tripod(hub, 0.9, 0.065, 0.045)
    p.append(A.cyl("column", 0.06, 0.6, loc=(0, 0, hub + 0.3), material=STEEL, verts=14))
    p.append(A.cyl("colLock", 0.09, 0.14, loc=(0, 0, hub + 0.12), material=ORANGE, verts=14))
    hz = hub + 0.62
    p.append(A.cyl("panBase", 0.16, 0.1, loc=(0, 0, hz), material=BODY, verts=20))
    p.append(A.cyl("panScale", 0.162, 0.03, loc=(0, 0, hz + 0.035), material=CHROME, verts=20))
    p.append(A.box("tiltBlock", (0.22, 0.22, 0.18), loc=(0, 0, hz + 0.14), material=BODY, bevel=0.04, seg=3))
    p.append(A.cyl("tiltKnob", 0.06, 0.08, loc=(0.15, 0, hz + 0.14), material=ORANGE, verts=12, rot=(0, 90, 0)))
    p.append(tube("panHandle", (0.05, 0.1, hz + 0.16), (0.28, 0.75, hz - 0.05), 0.035, BODY2, 10))
    p.append(tube("handleGrip", (0.22, 0.58, hz + 0.003), (0.3, 0.8, hz - 0.07), 0.05, RUBBER, 10))
    p.append(A.box("qrPlate", (0.42, 0.3, 0.05), loc=(0, 0, hz + 0.255), material=BODY2, bevel=0.015))
    cz = hz + 0.28
    cam = [A.box("camBody", (1.0, 0.45, 0.62), loc=(0, 0, 0.31), material=BODY, bevel=0.07, seg=3)]
    cam.append(A.box("grip", (0.26, 0.6, 0.6), loc=(0.42, -0.08, 0.3), material=RUBBER, bevel=0.1, seg=3))
    cam.append(A.box("prism", (0.42, 0.36, 0.22), loc=(0, 0.02, 0.7), material=BODY, bevel=0.08, seg=3))
    cam.append(A.box("prismTop", (0.24, 0.3, 0.06), loc=(0, 0.02, 0.83), material=BODY2, bevel=0.02))
    cam.append(A.box("hotshoe", (0.16, 0.18, 0.03), loc=(0, 0.02, 0.875), material=CHROME))
    cam.append(A.cyl("modeDial", 0.11, 0.07, loc=(-0.33, 0.05, 0.655), material=BODY2, verts=18))
    for k in range(10):
        a = 2 * math.pi * k / 10
        cam.append(A.box("ridge", (0.02, 0.02, 0.06),
                         loc=(-0.33 + 0.112 * math.cos(a), 0.05 + 0.112 * math.sin(a), 0.655), material=CHROME))
    cam.append(A.cyl("shutterBtn", 0.05, 0.05, loc=(0.42, -0.12, 0.63), material=CHROME, verts=12))
    cam.append(A.cyl("frontDial", 0.07, 0.04, loc=(0.42, -0.39, 0.52), material=BODY2, verts=12, rot=(90, 0, 0)))
    cam.append(A.cyl("tally", 0.03, 0.02, loc=(0.25, -0.235, 0.55), material=LIVE, verts=10, rot=(90, 0, 0)))
    for sx in (-1, 1):
        cam.append(A.torus("lug", 0.05, 0.015, loc=(sx * 0.51, 0, 0.55), material=CHROME, seg=10, rseg=6,
                           rot=(0, 90, 0)))
    lens = [A.cyl("mount", 0.27, 0.06, loc=(0, 0, 0), material=CHROME, verts=28)]
    lens.append(A.cyl("barrel", 0.25, 0.55, loc=(0, 0, 0.3), material=BODY, verts=28))
    lens.append(A.cyl("zoomRing", 0.265, 0.16, loc=(0, 0, 0.2), material=RUBBER, verts=28))
    lens.append(A.cyl("focusRing", 0.27, 0.12, loc=(0, 0, 0.44), material=RUBBER, verts=28))
    for k in range(20):
        a = 2 * math.pi * k / 20
        for zr in (0.2, 0.44):
            lens.append(A.box("groove", (0.03, 0.02, 0.1), loc=(0.272 * math.cos(a), 0.272 * math.sin(a), zr),
                              material=BODY2))
    lens.append(A.cyl("redRing", 0.256, 0.02, loc=(0, 0, 0.555), material=LIVE, verts=28))
    lens.append(open_cyl("hood", 0.29, 0.22, (0, 0, 0.67), BODY, r2=0.33))
    lens.append(A.cyl("glass", 0.22, 0.02, loc=(0, 0, 0.58), material=LENS, verts=28))
    lens.append(A.cyl("glint", 0.06, 0.005, loc=(-0.07, 0.07, 0.592), material=LENS_SHINE, verts=10))
    cam.append(grp(lens, "lens", rot=(90, 0, 0), loc=(-0.05, -0.225, 0.32)))
    scr = [A.box("flip", (0.5, 0.05, 0.34), loc=(0, 0, 0), material=BODY, bevel=0.02)]
    scr += flat_screen(0.44, 0.28, (0, -0.03, 0), ui_stream())
    cam.append(grp(scr, "flipScreen", loc=(-0.78, -0.17, 0.36)))
    cam.append(A.box("hinge", (0.06, 0.06, 0.12), loc=(-0.52, -0.17, 0.36), material=BODY2, bevel=0.015))
    mic = [A.cyl("shotgun", 0.07, 0.62, loc=(0, 0, 0), material=BODY2, verts=16)]
    mic.append(A.cyl("shotgunGrille", 0.072, 0.4, loc=(0, 0, 0.1), material=GRILLE, verts=16))
    mic.append(A.cyl("deadcat", 0.1, 0.14, loc=(0, 0, 0.32), material=FOAM, verts=16))
    cam.append(grp(mic, "mic", rot=(90, 0, 0), loc=(0, -0.05, 1.0)))
    rear = [A.box("rearBezel", (0.56, 0.03, 0.4), loc=(0, 0, 0), material=BODY2, bevel=0.01)]
    rear += flat_screen(0.5, 0.34, (0, -0.02, 0), ui_stream())
    cam.append(grp(rear, "rearLcd", rot=(0, 0, 180), loc=(-0.12, 0.235, 0.3)))
    cam.append(A.box("eyecup", (0.2, 0.08, 0.14), loc=(0, 0.23, 0.72), material=RUBBER, bevel=0.03))
    for k in range(3):
        cam.append(A.cyl("rearBtn", 0.03, 0.02, loc=(0.3, 0.235, 0.45 - k * 0.1), material=BODY2, verts=10,
                         rot=(90, 0, 0)))
    cam.append(A.box("shockMount", (0.14, 0.14, 0.1), loc=(0, 0.02, 0.92), material=RUBBER, bevel=0.02))
    p.append(grp(cam, "camera", loc=(0, 0.05, cz)))
    return finish(p, "furn_gear_dslr_tripod")


# ================================================================ LIGHT TIERS
def light_stand(top_z, spread, sections=3):
    p = []
    for i in range(3):
        a = math.radians(90 + i * 120)
        foot = (spread * math.cos(a), spread * math.sin(a), 0.05)
        p.append(tube("leg", (0, 0, 0.75), foot, 0.035, BODY, 8))
        p.append(A.box("footPad", (0.1, 0.1, 0.05), loc=(foot[0], foot[1], 0.025), material=RUBBER))
        p.append(tube("brace", (0.5 * foot[0], 0.5 * foot[1], 0.4), (0, 0, 0.55), 0.02, BODY2, 6))
    p.append(A.cyl("collar", 0.07, 0.18, loc=(0, 0, 0.75), material=BODY2, verts=12))
    p.append(A.cyl("braceCollar", 0.06, 0.08, loc=(0, 0, 0.55), material=BODY2, verts=12))
    seg_len = (top_z - 0.75) / sections
    for k in range(sections):
        r = 0.05 - k * 0.01
        z0 = 0.75 + k * seg_len
        p.append(A.cyl("pole", r, seg_len + 0.05, loc=(0, 0, z0 + seg_len / 2), material=BODY if k == 0 else STEEL,
                       verts=12))
        if k < sections - 1:
            p.append(A.cyl("knob", r + 0.025, 0.08, loc=(0, 0, z0 + seg_len), material=ORANGE, verts=12))
    return p


def ring_light():  # T1
    top = 3.75
    p = light_stand(top, 0.6)
    R = 0.62
    rz = top + R + 0.12
    ring = [A.torus("ringHousing", R, 0.085, material=BODY, seg=48, rseg=10, rot=(90, 0, 0))]
    ring.append(A.torus("ringGlow", R, 0.065, loc=(0, -0.04, 0), material=RING, seg=48, rseg=10, rot=(90, 0, 0)))
    ring.append(A.box("ctrlBox", (0.22, 0.08, 0.12), loc=(R - 0.05, 0.1, -R + 0.05), material=BODY, bevel=0.02))
    ring.append(A.cyl("dimmer", 0.035, 0.03, loc=(R - 0.05, 0.155, -R + 0.05), material=ORANGE, verts=10,
                      rot=(90, 0, 0)))
    ring.append(tube("spoke", (0, 0.04, -R + 0.05), (0, 0.04, -0.12), 0.025, BODY2, 8))
    ring.append(grp(phone(0.42, 0.24, 0.035, case=MINT, content=ui_game()), "ringPhone", rot=(0, 90, 0),
                    loc=(0, 0.0, 0.08)))
    ring.append(A.box("phoneClamp", (0.08, 0.07, 0.5), loc=(0, 0.055, 0.08), material=BODY, bevel=0.02))
    p.append(grp(ring, "ring", loc=(0, 0, rz)))
    p.append(A.box("yoke", (0.1, 0.1, 0.2), loc=(0, 0.04, top + 0.06), material=BODY2, bevel=0.02))
    p.append(tube("cable", (0.03, 0.08, rz - R), (0.03, 0.08, 0.9), 0.012, RUBBER, 6))
    return finish(p, "furn_gear_ring_light")


def softbox():  # T2
    top = 4.2
    p = light_stand(top, 0.85)
    p.append(A.box("sandbag", (0.36, 0.22, 0.14), loc=(0, 0.5, 0.33), material=SAND, bevel=0.06, seg=3))
    W, Hh, L = 1.9, 1.45, 1.0
    head = []
    bw, bh = 0.42, 0.36
    v = [(-bw / 2, L, -bh / 2), (bw / 2, L, -bh / 2), (bw / 2, L, bh / 2), (-bw / 2, L, bh / 2),
         (-W / 2, 0, -Hh / 2), (W / 2, 0, -Hh / 2), (W / 2, 0, Hh / 2), (-W / 2, 0, Hh / 2)]
    f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0)]
    shell = A.mesh_obj("shell", v, f, BODY)
    A.fix_normals(shell)
    sm = shell.modifiers.new("solid", "SOLIDIFY")
    sm.thickness = 0.03
    A.apply_mods(shell)
    head.append(shell)
    head.append(A.box("diffuser", (W - 0.06, 0.03, Hh - 0.06), loc=(0, 0.02, 0), material=DIFF))
    for k in range(1, 6):
        head.append(A.box("gridV", (0.025, 0.08, Hh - 0.08), loc=(-W / 2 + k * W / 6, -0.03, 0), material=BODY2))
    for k in range(1, 4):
        head.append(A.box("gridH", (W - 0.08, 0.08, 0.025), loc=(0, -0.03, -Hh / 2 + k * Hh / 4), material=BODY2))
    for (sx, sz, ww, hh) in [(0, 1, W, 0.05), (0, -1, W, 0.05), (1, 0, 0.05, Hh), (-1, 0, 0.05, Hh)]:
        head.append(A.box("rim", (ww, 0.06, hh), loc=(sx * (W / 2 - 0.02), -0.02, sz * (Hh / 2 - 0.02)),
                          material=BODY2))
    head.append(A.cyl("speedring", 0.26, 0.1, loc=(0, L + 0.05, 0), material=STEEL, verts=20, rot=(90, 0, 0)))
    head.append(A.box("lampHead", (0.5, 0.42, 0.42), loc=(0, L + 0.3, 0), material=BODY, bevel=0.06, seg=3))
    for k in range(4):
        head.append(A.box("fin", (0.52, 0.03, 0.06), loc=(0, L + 0.38, -0.12 + k * 0.08), material=BODY2))
    head.append(A.cyl("power", 0.035, 0.02, loc=(0.2, L + 0.52, 0.12), material=GREEN, verts=10, rot=(90, 0, 0)))
    # lamp head sits right over the pole: lamp centre (local y L+0.3) lands at y 0 after the -14 deg tilt
    ly = (L + 0.3) * math.cos(math.radians(14))
    lz = top + 0.12 + 0.21
    p.append(grp(head, "softHead", rot=(-14, 0, 0), loc=(0, -ly, lz + (L + 0.3) * math.sin(math.radians(14)))))
    p.append(A.cyl("spigot", 0.035, 0.16, loc=(0, 0, top + 0.06), material=STEEL, verts=10))
    for sx in (-1, 1):
        p.append(A.box("yoke", (0.05, 0.12, 0.42), loc=(sx * 0.28, 0, lz - 0.03), material=BODY2, bevel=0.015))
        p.append(A.cyl("tiltKnob", 0.06, 0.06, loc=(sx * 0.33, 0, lz), material=ORANGE, verts=12, rot=(0, 90, 0)))
    p.append(A.box("yokeBase", (0.61, 0.12, 0.05), loc=(0, 0, top + 0.12), material=BODY2, bevel=0.015))
    return finish(p, "furn_gear_softbox")


def rgb_tubes():  # T3
    cols = [PINK, PURPLE, CYAN, PURPLE, PINK]
    p = []
    for sx, tilt, off in ((-1, 6, 0), (1, -6, 2)):
        x = sx * 0.85
        tb = [A.cyl("base", 0.32, 0.08, loc=(0, 0, 0.04), material=BODY, verts=24)]
        tb.append(A.cyl("baseTrim", 0.33, 0.02, loc=(0, 0, 0.085), material=CHROME, verts=24))
        tb.append(A.cyl("pole", 0.035, 0.9, loc=(0, 0, 0.5), material=STEEL, verts=10))
        tb.append(A.box("clamp", (0.14, 0.16, 0.12), loc=(0, 0, 0.98), material=BODY2, bevel=0.03))
        L = 3.9
        z0 = 1.04
        tb.append(A.cyl("capBot", 0.1, 0.12, loc=(0, 0, z0 + 0.06), material=BODY, verts=16))
        n = 10
        for k in range(n):
            m = cols[(k + off) % len(cols)]
            tb.append(A.cyl("seg", 0.085, L / n - 0.01, loc=(0, 0, z0 + 0.12 + (k + 0.5) * L / n), material=m,
                            verts=16))
        tb.append(A.cyl("spine", 0.03, L, loc=(0, 0.085, z0 + 0.12 + L / 2), material=BODY, verts=8))
        tb.append(A.cyl("capTop", 0.1, 0.12, loc=(0, 0, z0 + 0.18 + L), material=BODY, verts=16))
        tb.append(A.box("ctrl", (0.1, 0.06, 0.2), loc=(0, -0.11, z0 + 0.4), material=BODY2, bevel=0.02))
        tb.append(A.cyl("ctrlBtn", 0.025, 0.02, loc=(0, -0.145, z0 + 0.45), material=GREEN, verts=8, rot=(90, 0, 0)))
        p.append(grp(tb, "tube", rot=(0, tilt, 0), loc=(x, 0, 0)))
    p.append(tube("link", (-0.85, 0.2, 0.03), (0.85, 0.2, 0.03), 0.015, RUBBER, 6))
    p.append(A.box("hub", (0.3, 0.2, 0.1), loc=(0, 0.2, 0.05), material=BODY, bevel=0.03))
    p.append(A.cyl("hubLed", 0.03, 0.02, loc=(0, 0.095, 0.06), material=CYAN, verts=8, rot=(90, 0, 0)))
    return finish(p, "furn_gear_rgb_tubes")


# ================================================================ MIC TIERS
def headset():  # T1: headset with boom mic on a stand
    p = [A.cyl("standBase", 0.3, 0.06, loc=(0, 0, 0.03), material=BODY, verts=24)]
    p.append(A.torus("standRing", 0.285, 0.014, loc=(0, 0, 0.06), material=CYAN, seg=32, rseg=6))
    p.append(A.cyl("standPole", 0.04, 0.62, loc=(0, 0, 0.37), material=BODY2, verts=12))
    p.append(A.box("hook", (0.12, 0.3, 0.06), loc=(0, 0, 0.7), material=BODY, bevel=0.025))
    hb = A.torus("band", 0.3, 0.035, material=BODY, seg=32, rseg=8, rot=(90, 0, 0))
    cut_below(hb, -0.02)
    hb.location = (0, 0, 0.72)
    A.apply_tf(hb)
    p.append(hb)
    p.append(A.box("pad", (0.3, 0.1, 0.04), loc=(0, 0, 1.03), material=CUSHION, bevel=0.018))
    for sx in (-1, 1):
        cup = [A.cyl("cup", 0.16, 0.1, material=BODY, verts=24, rot=(0, 90, 0))]
        cup.append(A.cyl("cushion", 0.15, 0.06, loc=(-sx * 0.07, 0, 0), material=CUSHION, verts=24, rot=(0, 90, 0)))
        cup.append(A.torus("glowRing", 0.11, 0.015, loc=(sx * 0.052, 0, 0), material=CYAN, seg=24, rseg=6,
                           rot=(0, 90, 0)))
        cup.append(A.box("yokeC", (0.03, 0.05, 0.12), loc=(0, 0, 0.17), material=BODY2))
        p.append(grp(cup, "cupAsm", loc=(sx * 0.33, 0, 0.66)))
    pts = [(-0.38, 0, 0.62), (-0.36, -0.12, 0.55), (-0.28, -0.24, 0.5), (-0.16, -0.3, 0.48)]
    for a, b in zip(pts, pts[1:]):
        p.append(tube("boom", a, b, 0.016, BODY2, 8))
    p.append(A.sphere("micTip", 0.04, loc=pts[-1], material=FOAM, seg=10, rings=6))
    p.append(A.cyl("muteLed", 0.012, 0.01, loc=(-0.39, -0.08, 0.6), material=LIVE, verts=8, rot=(90, 0, 0)))
    p.append(tube("cord", (0.38, 0.02, 0.55), (0.25, 0.1, 0.02), 0.012, RUBBER, 6))
    return finish(p, "furn_gear_headset")


def mic_capsule(r, h, grille_h):
    """Capsule mic standing on z=0: body, grille cage with rings, top dome."""
    p = [A.cyl("micBody", r, h, loc=(0, 0, h / 2), material=BODY, verts=24)]
    p.append(A.cyl("grille", r * 1.02, grille_h, loc=(0, 0, h + grille_h / 2), material=GRILLE, verts=24))
    dome = A.sphere("dome", r * 1.02, loc=(0, 0, h + grille_h), material=GRILLE, seg=24, rings=12)
    cut_below(dome, h + grille_h - 1e-4)
    p.append(dome)
    for k in range(4):
        p.append(A.torus("gRing", r * 1.03, 0.008, loc=(0, 0, h + grille_h * (0.15 + 0.25 * k)), material=CHROME,
                         seg=24, rseg=4))
    p.append(A.torus("bodyRing", r * 1.01, 0.01, loc=(0, 0, h), material=CHROME, seg=24, rseg=4))
    return p


def usb_mic():  # T2
    p = [A.cyl("base", 0.27, 0.07, loc=(0, 0, 0.035), material=BODY, verts=28)]
    p.append(A.cyl("baseTop", 0.2, 0.02, loc=(0, 0, 0.08), material=BODY2, verts=28))
    p.append(A.cyl("stem", 0.04, 0.12, loc=(0, 0, 0.15), material=BODY2, verts=12))
    p.append(A.box("yokeBot", (0.36, 0.06, 0.04), loc=(0, 0, 0.21), material=BODY2, bevel=0.015))
    for sx in (-1, 1):
        p.append(A.box("yokeArm", (0.03, 0.06, 0.32), loc=(sx * 0.17, 0, 0.36), material=BODY2, bevel=0.01))
        p.append(A.cyl("yokeKnob", 0.04, 0.04, loc=(sx * 0.2, 0, 0.44), material=CHROME, verts=12, rot=(0, 90, 0)))
    m = mic_capsule(0.14, 0.42, 0.36)
    m.append(A.cyl("mute", 0.04, 0.02, loc=(0, -0.142, 0.36), material=LIVE, verts=12, rot=(90, 0, 0)))
    m.append(A.cyl("gain", 0.035, 0.03, loc=(0, -0.145, 0.2), material=CHROME, verts=12, rot=(90, 0, 0)))
    m.append(A.box("gainMark", (0.01, 0.01, 0.025), loc=(0, -0.162, 0.215), material=CYAN))
    m.append(A.box("logo", (0.07, 0.01, 0.015), loc=(0, -0.142, 0.1), material=CYAN))
    p.append(grp(m, "mic", loc=(0, 0, 0.26)))
    return finish(p, "furn_gear_usb_mic")


def boom_mic():  # T3: weighted desk base, spring boom arm, shock mount, broadcast mic, pop filter
    p = [A.cyl("weight", 0.34, 0.1, loc=(0, 0.7, 0.05), material=BODY, verts=28)]
    p.append(A.cyl("weightTrim", 0.345, 0.02, loc=(0, 0.7, 0.1), material=CHROME, verts=28))
    p.append(A.cyl("post", 0.05, 0.4, loc=(0, 0.7, 0.3), material=BODY2, verts=12))
    p.append(A.cyl("swivel", 0.07, 0.08, loc=(0, 0.7, 0.52), material=ORANGE, verts=12))
    j1 = Vector((0, 0.65, 0.56))
    j2 = Vector((0, 0.15, 1.75))
    j3 = Vector((0, -0.45, 1.55))
    for dx in (-0.045, 0.045):
        p.append(tube("arm1", j1 + Vector((dx, 0, 0)), j2 + Vector((dx, 0, 0)), 0.022, BODY, 8))
        p.append(tube("arm2", j2 + Vector((dx, 0, 0)), j3 + Vector((dx, 0, 0)), 0.02, BODY, 8))
    p.append(tube("spring1", j1.lerp(j2, 0.15) + Vector((0, 0.06, 0.02)), j1.lerp(j2, 0.6) + Vector((0, 0.06, 0.02)),
                  0.018, STEEL, 8))
    p.append(tube("spring2", j2.lerp(j3, 0.12) + Vector((0, 0, 0.06)), j2.lerp(j3, 0.55) + Vector((0, 0, 0.06)),
                  0.016, STEEL, 8))
    p.append(A.cyl("joint", 0.06, 0.14, loc=j2, material=BODY2, verts=12, rot=(0, 90, 0)))
    p.append(A.cyl("tip", 0.05, 0.12, loc=j3, material=BODY2, verts=12, rot=(0, 90, 0)))
    mz = 1.08
    p.append(tube("drop", j3, (0, -0.45, mz + 0.22), 0.025, BODY2, 8))
    p.append(A.torus("shockRing", 0.2, 0.025, loc=(0, -0.45, mz + 0.05), material=BODY2, seg=24, rseg=6))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p.append(tube("elastic", (0.19 * math.cos(a), -0.45 + 0.19 * math.sin(a), mz + 0.05),
                      (0.12 * math.cos(a), -0.45 + 0.12 * math.sin(a), mz + 0.05), 0.008, LIVE, 4))
    mic = [A.box("micBody", (0.24, 0.24, 0.56), loc=(0, 0, 0), material=BODY, bevel=0.07, seg=4)]
    mic.append(A.box("micFront", (0.22, 0.04, 0.3), loc=(0, -0.12, 0.08), material=GRILLE, bevel=0.012, seg=2))
    for k in range(6):
        mic.append(A.box("slot", (0.18, 0.012, 0.012), loc=(0, -0.142, -0.04 + k * 0.045), material=BODY2))
    mic.append(A.box("windscreen", (0.26, 0.12, 0.28), loc=(0, -0.2, 0.1), material=FOAM, bevel=0.05, seg=3))
    mic.append(A.box("band", (0.25, 0.25, 0.04), loc=(0, 0, -0.12), material=GOLD, bevel=0.01))
    mic.append(A.cyl("xlr", 0.06, 0.1, loc=(0, 0, -0.33), material=CHROME, verts=12))
    p.append(grp(mic, "broadcastMic", rot=(-8, 0, 0), loc=(0, -0.45, mz)))
    p.append(tube("xlrCable", (0, -0.45, mz - 0.38), (0, 0.38, 0.11), 0.014, RUBBER, 6))
    pf = [A.torus("popRim", 0.17, 0.018, material=BODY2, seg=28, rseg=6, rot=(90, 0, 0))]
    pf.append(A.cyl("popMesh", 0.165, 0.008, material=POPMESH, verts=28, rot=(90, 0, 0)))
    p.append(grp(pf, "popFilter", loc=(0, -0.8, mz + 0.12)))
    p.append(tube("goose1", (0.17, -0.8, mz + 0.12), (0.22, -0.6, mz + 0.4), 0.012, CHROME, 6))
    p.append(tube("goose2", (0.22, -0.6, mz + 0.4), j3 + Vector((0.06, 0, -0.02)), 0.012, CHROME, 6))
    return finish(p, "furn_gear_boom_mic")


# ================================================================ MONITOR TIERS
def single_monitor():  # T1
    w, h = 2.3, 1.3
    p = [A.prism("base", A.rounded_rect(0.9, 0.55, 0.24, 6), 0.05, BODY2)]
    p.append(A.box("baseLine", (0.54, 0.015, 0.008), loc=(0, -0.215, 0.054), material=CYAN))
    p.append(A.box("neck", (0.12, 0.08, 0.52), loc=(0, 0.12, 0.3), material=BODY2, bevel=0.03))
    p.append(A.box("neckHole", (0.07, 0.085, 0.12), loc=(0, 0.12, 0.25), material=RUBBER))
    p.append(grp(monitor_flat(w, h, ui_stream()), "mon", rot=(-4, 0, 0), loc=(0, -0.05, 0.5 + h / 2 - 0.05)))
    return finish(p, "furn_gear_single_monitor")


def dual_monitor():  # T2
    w, h = 1.85, 1.1
    p = [A.cyl("base", 0.26, 0.06, loc=(0, 0.25, 0.03), material=BODY2, verts=24)]
    p.append(A.cyl("pole", 0.05, 1.05, loc=(0, 0.25, 0.58), material=STEEL, verts=14))
    p.append(A.box("cross", (2.6, 0.1, 0.1), loc=(0, 0.25, 1.05), material=BODY, bevel=0.03))
    for sx in (-1, 1):
        p.append(A.cyl("elbow", 0.07, 0.12, loc=(sx * 1.0, 0.25, 1.05), material=BODY2, verts=12))
        p.append(A.box("vesa", (0.2, 0.18, 0.2), loc=(sx * 1.0, 0.16, 1.05), material=BODY2, bevel=0.03))
        ui = ui_stream() if sx < 0 else ui_auction()
        p.append(grp(monitor_flat(w, h, ui), "mon", rot=(0, 0, -sx * 9), loc=(sx * 0.98, -0.07, 1.06)))
    p.append(A.box("cableTidy", (0.2, 0.06, 0.08), loc=(0, 0.42, 0.04), material=ORANGE, bevel=0.02))
    return finish(p, "furn_gear_dual_monitor")


def triple_monitor():  # T3: three curved screens, RGB underglow, tall stand, light bar
    w, h, R = 1.95, 1.15, 3.2
    p = [A.prism("base", A.rounded_rect(1.4, 0.7, 0.3, 6), 0.06, BODY2)]
    p.append(A.box("baseGlow", (1.3, 0.6, 0.01), loc=(0, 0, 0.065), material=PURPLE))
    p.append(A.cyl("pole", 0.06, 1.15, loc=(0, 0.18, 0.63), material=STEEL, verts=14))
    p.append(A.box("crossbar", (4.4, 0.12, 0.12), loc=(0, 0.3, 1.2), material=BODY, bevel=0.04))
    contents = [ui_auction(), ui_stream(), ui_game()]
    for i, (yaw, x, y) in enumerate([(26, -1.95, -0.32), (0, 0, 0), (-26, 1.95, -0.32)]):
        mon = curved_screen(w, h, R, contents[i])
        mon.append(A.box("back", (0.6, 0.12, 0.45), loc=(0, 0.14, 0), material=BODY2, bevel=0.04))
        mon.append(A.box("underglow", (w * 0.9, 0.04, 0.03), loc=(0, 0.06, -h / 2 - 0.015),
                         material=[PINK, CYAN, PINK][i]))
        p.append(grp(mon, "mon%d" % i, rot=(0, 0, yaw), loc=(x, y - 0.28, 1.25)))
        p.append(A.box("arm", (0.14, 0.5, 0.1), loc=(x * 0.9, 0.08 + y * 0.5, 1.2), material=BODY2, bevel=0.03))
    p.append(A.box("lightBar", (1.4, 0.18, 0.08), loc=(0, -0.2, 1.87), material=BODY, bevel=0.03))
    p.append(A.box("lightBarGlow", (1.3, 0.02, 0.04), loc=(0, -0.3, 1.86), material=RING))
    return finish(p, "furn_gear_triple_monitor")


BUILDERS = {"furn_gear_phone_tripod": phone_tripod, "furn_gear_webcam": webcam,
            "furn_gear_dslr_tripod": dslr_tripod, "furn_gear_ring_light": ring_light,
            "furn_gear_softbox": softbox, "furn_gear_rgb_tubes": rgb_tubes, "furn_gear_headset": headset,
            "furn_gear_usb_mic": usb_mic, "furn_gear_boom_mic": boom_mic,
            "furn_gear_single_monitor": single_monitor, "furn_gear_dual_monitor": dual_monitor,
            "furn_gear_triple_monitor": triple_monitor}

assets = {}
for slot, tl in TIERS.items():
    for (m, *_r) in tl:
        assets[m] = BUILDERS[m]()

cam = A.setup_render(560)
prev = os.path.join(OUT, "previews")
os.makedirs(prev, exist_ok=True)
only = [a for a in sys.argv if a.startswith("--only=")]
only = only[0].split("=", 1)[1].split(",") if only else None
report = {}
for name, o in assets.items():
    mn, mx = A.bounds([o])
    W, H, D = CATALOG[name]
    sz = mx - mn
    report[name] = {"tris": A.tris(o), "size_xyz_blender": [round(v, 3) for v in sz], "hitbox_roblox": [W, H, D],
                    "scale_fit": round(o.get("scale_fit", 1.0), 3),
                    "fits": sz.x <= W + 1e-3 and sz.y <= D + 1e-3 and sz.z <= H + 1e-3,
                    "min_z": round(mn.z, 4), "max_z": round(mx.z, 4)}
    if only is not None and name not in only:
        continue
    paths = A.turnaround([o], os.path.join(prev, name), cam)
    A.contact_sheet(paths, os.path.join(prev, name + "_turnaround.png"))
    for pth in paths:
        os.remove(pth)

# one lineup per slot: tier 1 -> tier 3, left to right, true relative size
sc = bpy.context.scene
if "--no-lineup" not in sys.argv:
    for slot, tl in TIERS.items():
        objs = [assets[m] for (m, *_r) in tl]
        x, gap = 0.0, 0.7
        for o in objs:
            mn, mx = A.bounds([o])
            o.location.x = x + (mx.x - mn.x) / 2
            x += (mx.x - mn.x) + gap
            bpy.context.view_layer.update()
        for o in objs:
            o.location.x -= (x - gap) / 2
        bpy.context.view_layer.update()
        for o2 in sc.objects:
            if o2.type == "MESH":
                o2.hide_render = o2 not in objs
        mn, mx = A.bounds(objs)
        c = (mn + mx) / 2
        sc.render.resolution_x, sc.render.resolution_y = 1500, 800
        cam.data.lens = 60
        dist = max((mx - mn).x / 2 / 0.3, (mx - mn).z / 2 / 0.16) * 1.35
        A.look_at(cam, c, -20, 14, dist)
        sc.render.filepath = os.path.join(prev, "tiers_%s.png" % slot)
        bpy.ops.render.render(write_still=True)
        for o in objs:
            o.location.x = 0
    sc.render.resolution_x = sc.render.resolution_y = 560

if EXPORT:
    for name, o in assets.items():
        lod = A.make_lod(o, 0.35)
        report[name]["lod1_tris"] = A.tris(lod)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "gear_tiers.blend"))
with open(os.path.join(OUT, "gear_tiers_report.json"), "w") as fh:
    json.dump(report, fh, indent=1)
print("REPORT", json.dumps(report))
