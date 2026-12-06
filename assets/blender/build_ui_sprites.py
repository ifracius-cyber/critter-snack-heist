"""Critter Snack Heist: 2D UI sprite kit, theme "Bakery Wood" (UI_STYLE.md, Q16 = B).

    blender --background --factory-startup --python build_ui_sprites.py -- --out <repo>/assets/ui

Why Blender and not Canva: the owner's Canva account is on the Free plan (no transparent PNG
export) and the Canva connector cannot place shapes at exact pixel positions, so 9-slice sprites
with measured SliceCenters could not be made there (checked 2026-12-06).

How it works:
  1. Blender renders two procedural texture plates with an orthographic camera on a transparent
     film (Eevee, emission shaders): a WOOD GRAIN plate (Wave texture, bands + distortion, plus
     Noise) and a fine PAINT GRAIN plate (Noise). Both are posterized to 3 hard tone steps, so the
     texture reads as painted strokes, never as a smooth gradient.
  2. Text for the two plank tags is rendered from a Blender text object (Arial Black) on the same
     transparent film and used as a mask.
  3. Every sprite is then composited in numpy (Blender's bundled Python) from signed-distance
     shapes with the painted-lighting stack from UI_STYLE.md: hard cast shadow (straight down),
     thick dark-brown outline, darker bottom lip, flat face, hard-edged highlight band, inner
     shadow on the top-left inside edge, posterized grain inside the face, and specks / scuffs /
     nails ONLY inside the corner regions that 9-slice never stretches.
  4. Writes <out>/sprites/<name>.png (2x source, straight-alpha RGBA), <out>/sprites/slices.json,
     and <out>/sprites_contact.png (every sprite on mid-gray and on wood, plus a 9-slice demo).

No gradients, no blur, no soft glows. Original art only.
"""

import json
import math
import os
import sys

import bpy
import numpy as np

# ------------------------------------------------------------------ palette (Bakery Wood)

def hx(h, a=1.0):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)] + [a], dtype=np.float32)


P = {
    "outline":     "#3B2314",   # $Outline: one outline, text stroke, hard shadow
    "wood_light":  "#D9A066",   # $WoodLight: plank faces, selected tab, header
    "wood_light_hi": "#ECC08A",
    "wood_mid":    "#B47442",   # $WoodMid / $Surface: panel frame
    "wood_mid_hi": "#CF9358",
    "wood_dark":   "#7E4B29",   # $WoodDark / $Inset well: inner panels, tracks, unselected tab
    "wood_dark_hi": "#94603A",
    "wood_lip":    "#5E351C",   # $SurfaceLip: bottom bevel of all wood
    "wood_deep":   "#4A2A16",   # recess shadow
    "gold":        "#FFC83D",   # $Gold: buttons, bars, trim
    "gold_hi":     "#FFE58C",
    "gold_lip":    "#C7861A",   # $GoldLip
    "cream":       "#FFF1D6",   # $Cream: text plate, icon wells, lettering
    "cream_lip":   "#E6CB9C",
    "green":       "#45C15A", "green_hi": "#8FE38A", "green_lip": "#2A8A3B",
    "red":         "#E5484D", "red_hi": "#FF8E86", "red_lip": "#A52C33",
    "pink":        "#EC4899", "pink_hi": "#FF9CCB", "pink_lip": "#AE2C6E",
    "sky":         "#38BDF8", "sky_hi": "#A3E6FF", "sky_lip": "#1C82B5",
    "common":      "#A8ADB8", "common_hi": "#D3D7DF",
    "rare":        "#3C8CFF", "rare_hi": "#8CBDFF",
    "epic":        "#A050FF", "epic_hi": "#CC9BFF",
    "legendary":   "#FFC42E", "legendary_hi": "#FFE58C",
    "nail":        "#9C8F86", "nail_hi": "#D8CFC6",
}
C = {k: hx(v) for k, v in P.items()}

OUT = 8          # outline at 2x (4 px at 1x)
SHADOW = 8       # hard cast shadow offset at 2x, straight down
SHADOW_A = 0.45
LIP = 10         # lip height at 2x
LIP_PRESSED = 3
GRAIN_WOOD = 0.085
GRAIN_PAINT = 0.04

# ------------------------------------------------------------------ args

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out_root = os.path.abspath(argv[argv.index("--out") + 1]) if "--out" in argv else os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "ui"))
SPR = os.path.join(out_root, "sprites")
TMP = os.path.join(out_root, "_tmp_render")
os.makedirs(SPR, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

# ------------------------------------------------------------------ Blender renders

def reset_scene(w, h):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    sc = bpy.context.scene
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = name
            break
        except TypeError:
            continue
    try:
        sc.eevee.taa_render_samples = 16
    except AttributeError:
        pass
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.film_transparent = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
    except TypeError:
        pass
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    if sc.world is None:
        sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Strength"].default_value = 0.0
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (0, 0, 10)
    cam.rotation_euler = (0, 0, 0)
    return sc, cam


def emission_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    return m, nt, em


def render_to_array(sc, tag):
    path = os.path.join(TMP, tag + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def render_plate(kind, w=1024, h=1024):
    sc, cam = reset_scene(w, h)
    cam.data.ortho_scale = 2.0
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
    plane = bpy.context.active_object
    m, nt, em = emission_mat("plate_" + kind)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "wood":
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.35, 2.6, 1.0)    # long horizontal grain
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Y"
        wave.inputs["Scale"].default_value = 2.2
        wave.inputs["Distortion"].default_value = 7.0
        wave.inputs["Detail"].default_value = 3.0
        wave.inputs["Detail Scale"].default_value = 1.4
        nt.links.new(mp.outputs[0], wave.inputs["Vector"])
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 4.0
        nt.links.new(mp.outputs[0], noise.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY_ADD"
        nt.links.new(noise.outputs["Fac"], mix.inputs[0])
        mix.inputs[1].default_value = 0.35
        nt.links.new(wave.outputs["Fac"], mix.inputs[2])
        nt.links.new(mix.outputs[0], em.inputs["Color"])
    else:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 60.0
        noise.inputs["Detail"].default_value = 2.0
        noise.inputs["Roughness"].default_value = 0.6
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], em.inputs["Color"])
    plane.data.materials.append(m)
    arr = render_to_array(sc, "plate_" + kind)
    v = arr[..., 0]
    lo, hi = np.quantile(v, 0.22), np.quantile(v, 0.78)
    q = np.zeros_like(v)
    q[v < lo] = -1.0          # 3 hard tone steps: -1 / 0 / +1
    q[v > hi] = 1.0
    return q


def render_text(text, font_path, height_px, pad=4):
    """Returns an alpha mask (h, w) of text rendered by Blender, cap height ~ height_px."""
    sc, cam = reset_scene(64, 64)
    curve = bpy.data.curves.new("txt", "FONT")
    curve.body = text
    try:
        curve.font = bpy.data.fonts.load(font_path, check_existing=True)
    except Exception:
        pass
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    ob = bpy.data.objects.new("txt", curve)
    sc.collection.objects.link(ob)
    m, nt, em = emission_mat("txt")
    em.inputs["Color"].default_value = (1, 1, 1, 1)
    curve.materials.append(m)
    bpy.context.view_layer.update()
    dw, dh = ob.dimensions.x, ob.dimensions.y
    px_per_unit = height_px / max(dh, 1e-4)
    w = int(math.ceil(dw * px_per_unit)) + pad * 2
    h = int(math.ceil(dh * px_per_unit)) + pad * 2
    sc.render.resolution_x, sc.render.resolution_y = w, h
    cam.data.ortho_scale = max(w, h) / px_per_unit
    # center camera on the text's bounding box
    bb = [ob.matrix_world @ __import__("mathutils").Vector(c) for c in ob.bound_box]
    cx = (min(p.x for p in bb) + max(p.x for p in bb)) / 2
    cy = (min(p.y for p in bb) + max(p.y for p in bb)) / 2
    cam.location = (cx, cy, 10)
    arr = render_to_array(sc, "txt_" + "".join(ch for ch in text if ch.isalnum()))
    return arr[..., 3]


# ------------------------------------------------------------------ numpy painter

class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = np.zeros((h, w, 4), dtype=np.float32)
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        self.X, self.Y = xs + 0.5, ys + 0.5

    def over(self, color, cov):
        """Paint flat color with coverage (0..1) over the canvas (straight alpha)."""
        cov = np.clip(cov, 0, 1)[..., None]
        src_a = cov * color[3]
        dst_a = self.px[..., 3:4]
        out_a = src_a + dst_a * (1 - src_a)
        rgb = (color[:3] * src_a + self.px[..., :3] * dst_a * (1 - src_a)) / np.maximum(out_a, 1e-6)
        self.px[..., :3] = rgb
        self.px[..., 3:4] = out_a

    def shade(self, cov, factor):
        """Multiply RGB by (1 + factor) where cov (factor may be an array)."""
        cov = np.clip(cov, 0, 1)
        f = 1.0 + factor * cov
        self.px[..., :3] = np.clip(self.px[..., :3] * f[..., None], 0, 1)


def cov(sdf):
    return np.clip(0.5 - sdf, 0.0, 1.0)


def sd_rrect(X, Y, x0, y0, x1, y1, r):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
    r = min(r, hw, hh)
    qx = np.abs(X - cx) - (hw - r)
    qy = np.abs(Y - cy) - (hh - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def sd_circle(X, Y, cx, cy, r):
    return np.hypot(X - cx, Y - cy) - r


def sd_capsule(X, Y, ax, ay, bx, by, r):
    pax, pay = X - ax, Y - ay
    bax, bay = bx - ax, by - ay
    t = np.clip((pax * bax + pay * bay) / (bax * bax + bay * bay), 0, 1)
    return np.hypot(pax - bax * t, pay - bay * t) - r


def hcut(Y, ylim):
    """Coverage of 'above ylim' with 1-px antialiasing (hard edge)."""
    return np.clip(ylim - Y + 0.5, 0, 1)


def grain_at(plate, w, h, seed):
    rng = np.random.default_rng(seed)
    ph, pw = plate.shape
    oy = int(rng.integers(0, max(1, ph - h)))
    ox = int(rng.integers(0, max(1, pw - w)))
    g = plate[oy:oy + h, ox:ox + w]
    if g.shape != (h, w):
        g = np.resize(g, (h, w))
    return g


class Slab:
    """A painted shape with the full lighting stack. sdf(X, Y, dy) is the outer outline shape,
    dy shifts it vertically (used for the lip and the cast shadow)."""

    def __init__(self, sdf, top, bottom):
        self.sdf, self.top, self.bottom = sdf, top, bottom


def paint_slab(cv, slab, face, hi, lip, *, lip_h=LIP, shadow=SHADOW, band_frac=0.32, band_inset=6,
               grain=None, grain_amp=GRAIN_WOOD, inner_shadow=True, outline=OUT, band=True):
    X, Y = cv.X, cv.Y
    if shadow > 0:
        cv.over(np.array([*C["outline"][:3], SHADOW_A], np.float32), cov(slab.sdf(X, Y - shadow)))
    cv.over(C["outline"], cov(slab.sdf(X, Y)))
    inner = cov(slab.sdf(X, Y) + outline)
    cv.over(lip, inner)
    face_cov = inner * cov(slab.sdf(X, Y + lip_h) + outline)
    cv.over(face, face_cov)
    face_top = slab.top + outline
    face_bot = slab.bottom - outline - lip_h
    band_cov = np.zeros_like(X)
    if band:
        band_h = (face_bot - face_top) * band_frac
        band_cov = cov(slab.sdf(X, Y) + outline + band_inset) * hcut(Y, face_top + band_inset + band_h)
        cv.over(hi, band_cov)
    if inner_shadow:
        ish = face_cov * (1 - cov(slab.sdf(X - 3, Y - 3) + outline))
        cv.shade(ish, -0.22)
    if grain is not None:
        cv.shade(inner, grain * grain_amp)
    return inner, face_cov, band_cov


def specks(cv, mask, regions, seed, n=6, dark=-0.28, light=0.18):
    """Specks + short scuffs, only inside the given corner regions [(x0,y0,x1,y1), ...]."""
    rng = np.random.default_rng(seed)
    X, Y = cv.X, cv.Y
    for (x0, y0, x1, y1) in regions:
        for _ in range(n):
            cx = rng.uniform(x0 + 2, x1 - 2)
            cy = rng.uniform(y0 + 2, y1 - 2)
            if rng.random() < 0.6:
                r = rng.uniform(1.0, 2.2)
                cv.shade(cov(sd_circle(X, Y, cx, cy, r)) * mask, dark)
            else:
                ang = rng.uniform(-0.5, 0.5)
                ln = rng.uniform(4, 9)
                ex, ey = cx + math.cos(ang) * ln, cy + math.sin(ang) * ln
                ex, ey = min(max(ex, x0), x1), min(max(ey, y0), y1)
                cv.shade(cov(sd_capsule(X, Y, cx, cy, ex, ey, 0.8)) * mask, light)


def nail(cv, cx, cy, r=5.0):
    X, Y = cv.X, cv.Y
    cv.over(C["outline"], cov(sd_circle(X, Y, cx, cy, r + 2)))
    cv.over(C["nail"], cov(sd_circle(X, Y, cx, cy, r)))
    cv.over(C["nail_hi"], cov(sd_circle(X, Y, cx - 1.5, cy - 1.5, r * 0.45)))


def corner_regions(w, h, sc):
    x0, y0, x1, y1 = sc
    return [(0, 0, x0, y0), (x1, 0, w, y0), (0, y1, x0, h), (x1, y1, w, h)]


# ------------------------------------------------------------------ sprite builders

SPRITES = {}    # name -> dict(img, sliceCenter, shadowMargin, use, tool)


def save(name, cv, slice_center, use, shadow_margin=(0, SHADOW)):
    SPRITES[name] = {"img": cv.px.copy(), "sliceCenter": slice_center, "shadowMargin": list(shadow_margin),
                     "use": use}


def rrect_slab(x0, y0, x1, y1, r):
    return Slab(lambda X, Y: sd_rrect(X, Y, x0, y0, x1, y1, r), y0, y1)


def check_center(name, w, h, sc):
    x0, y0, x1, y1 = sc
    assert 0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h, (name, sc)


def button(name, w, h, r, face, hi, lip, pressed, seed, plate, use):
    cv = Canvas(w, h)
    body_bottom = h - SHADOW
    if pressed:
        drop = LIP - LIP_PRESSED
        s = rrect_slab(0, drop, w, body_bottom, r)
        lip_h, shadow = LIP_PRESSED, SHADOW - drop + 2
    else:
        s = rrect_slab(0, 0, w, body_bottom, r)
        lip_h, shadow = LIP, SHADOW
    g = grain_at(plate, w, h, seed)
    inner, facec, _ = paint_slab(cv, s, face, hi, lip, lip_h=lip_h, shadow=shadow, grain=g,
                                 grain_amp=GRAIN_PAINT)
    # slice center: flat face region shared by normal + pressed, band edge in top slice, lip in bottom
    drop = LIP - LIP_PRESSED
    band_n = OUT + 6 + (body_bottom - OUT - LIP - OUT) * 0.32
    band_p = drop + OUT + 6 + (body_bottom - OUT - LIP_PRESSED - drop - OUT) * 0.32
    top = int(math.ceil((max(band_n, band_p) + 2) / 2) * 2)
    bottom = int(body_bottom - OUT - LIP - 2)
    side = int(r + OUT + 4)
    sc = [side, top, w - side, bottom]
    check_center(name, w, h, sc)
    assert bottom - top >= 4, (name, sc)
    specks(cv, facec, corner_regions(w, h, sc), seed + 7, n=3, dark=-0.18, light=0.14)
    save(name, cv, sc, use)


def build_all(wood, paint):
    seed = 100

    # ---- panel_wood: framed wood board, nails in the corners --------------------------------
    w = h = 256
    cv = Canvas(w, h)
    s = rrect_slab(0, 0, w, h - SHADOW, 40)
    g = grain_at(wood, w, h, 1)
    inner, facec, _ = paint_slab(cv, s, C["wood_mid"], C["wood_mid_hi"], C["wood_lip"], grain=g,
                                 band_frac=0.12)
    # recessed board inside the frame
    bx0, by0, bx1, by1 = 34, 34, w - 34, h - SHADOW - LIP - 30
    cv.over(C["outline"], cov(sd_rrect(cv.X, cv.Y, bx0 - 4, by0 - 4, bx1 + 4, by1 + 4, 20)))
    board = cov(sd_rrect(cv.X, cv.Y, bx0, by0, bx1, by1, 16))
    cv.over(C["wood_light"], board)
    cv.shade(board * (1 - cov(sd_rrect(cv.X, cv.Y - 7, bx0, by0, bx1, by1 + 7, 16))), -0.30)  # top recess shadow
    cv.shade(board * (1 - cov(sd_rrect(cv.X - 5, cv.Y, bx0, by0, bx1 + 5, by1, 16))), -0.18)  # left recess shadow
    cv.shade(board * (1 - cov(sd_rrect(cv.X, cv.Y + 4, bx0, by0 - 4, bx1, by1, 16))), 0.16)  # bottom ledge catch light
    cv.shade(board, grain_at(wood, w, h, 2) * GRAIN_WOOD * 0.6)   # big stretch region: keep grain quiet
    sc = [64, 64, 192, 184]
    for (nx, ny) in ((18, 18), (w - 18, 18), (18, h - SHADOW - LIP - 16), (w - 18, h - SHADOW - LIP - 16)):
        nail(cv, nx, ny)
    specks(cv, facec, corner_regions(w, h, sc), 11, n=5)
    save("panel_wood", cv, sc, "Modal/panel frame: wood frame + recessed light board. Nails in corners.")

    # ---- panel_inner: darker inset well ----------------------------------------------------
    w = h = 192
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y
    cv.over(C["outline"], cov(sd_rrect(X, Y, 0, 0, w, h, 28)))
    well = cov(sd_rrect(X, Y, OUT, OUT, w - OUT, h - OUT, 22))
    cv.over(C["wood_dark"], well)
    cv.shade(well * (1 - cov(sd_rrect(X, Y - 10, OUT, OUT, w - OUT, h - OUT + 10, 22))), -0.35)
    cv.shade(well * (1 - cov(sd_rrect(X - 6, Y, OUT, OUT, w - OUT + 6, h - OUT, 22))), -0.22)
    cv.shade(well * (1 - cov(sd_rrect(X, Y + 5, OUT, OUT - 5, w - OUT, h - OUT, 22))), 0.22)
    cv.shade(well, grain_at(wood, w, h, 3) * GRAIN_WOOD)
    sc = [40, 40, 152, 152]
    specks(cv, well, corner_regions(w, h, sc), 12, n=4)
    save("panel_inner", cv, sc, "Darker inset well inside panels: lists, stat boxes, codes box. No drop shadow.",
         shadow_margin=(0, 0))

    # ---- header_plank: horizontal 3-slice plank with nails at the ends ----------------------
    w, h = 512, 128
    cv = Canvas(w, h)
    s = rrect_slab(0, 0, w, h - SHADOW, 26)
    inner, facec, _ = paint_slab(cv, s, C["wood_light"], C["wood_light_hi"], C["wood_lip"],
                                 grain=grain_at(wood, w, h, 4), band_frac=0.28)
    # gold trim line under the band (a painted strip, hard edges)
    X, Y = cv.X, cv.Y
    sc = [120, 0, 392, 128]
    for nx in (30, w - 30):
        nail(cv, nx, 32)
        nail(cv, nx, h - SHADOW - LIP - 26)
    specks(cv, facec, [(0, 0, 120, h), (392, 0, w, h)], 13, n=7)
    save("header_plank", cv, sc, "Panel title plank (horizontal 3-slice). Live Fredoka title or lettered title_* on top.")

    # ---- buttons --------------------------------------------------------------------------
    sizes = {"s": (160, 72, 18), "m": (192, 80, 20), "l": (256, 96, 24)}
    for sz, (bw, bh, r) in sizes.items():
        for st in ("normal", "pressed"):
            seed += 1
            button(f"button_gold_{sz}_{st}", bw, bh, r, C["gold"], C["gold_hi"], C["gold_lip"],
                   st == "pressed", seed, paint,
                   f"Gold {sz.upper()} button ({st}). Primary non-purchase action; dark-brown label.")
    for col, use in (("green", "Buy / confirm"), ("red", "Close / cancel / destructive"),
                     ("pink", "Gumdrops / premium"), ("sky", "Info / help / Codes")):
        for st in ("normal", "pressed"):
            seed += 1
            bw, bh, r = sizes["m"]
            button(f"button_{col}_{st}", bw, bh, r, C[col], C[col + "_hi"], C[col + "_lip"],
                   st == "pressed", seed, paint, f"{use} button, M size ({st}). White label + dark stroke.")

    # ---- tabs ------------------------------------------------------------------------------
    w, h = 176, 72
    for st in ("selected", "unselected"):
        cv = Canvas(w, h)
        top = 0 if st == "selected" else 8
        s = rrect_slab(0, top, w, h - SHADOW, 20)
        if st == "selected":
            inner, facec, _ = paint_slab(cv, s, C["wood_light"], C["wood_light_hi"], C["wood_lip"],
                                         grain=grain_at(wood, w, h, 20 + top), lip_h=8)
            # gold header-coloured trim just inside the outline (top)
            trim = cov(sd_rrect(cv.X, cv.Y, OUT, OUT, w - OUT, h, 12)) * hcut(cv.Y, OUT + 5)
            cv.over(C["gold"], trim)
        else:
            inner, facec, _ = paint_slab(cv, s, C["wood_dark"], C["wood_dark_hi"], C["wood_lip"],
                                         grain=grain_at(wood, w, h, 20 + top), lip_h=6, shadow=4)
        sc = [36, 36, 140, 46]
        specks(cv, facec, corner_regions(w, h, sc), 30 + top, n=3)
        save(f"tab_wood_{st}", cv, sc, f"Shop/inventory tab ({st}). Selected is raised 8 px with gold top trim.")

    # ---- price pill gold --------------------------------------------------------------------
    w, h = 160, 64
    cv = Canvas(w, h)
    s = rrect_slab(0, 0, w, h - SHADOW, 28)
    inner, facec, _ = paint_slab(cv, s, C["gold"], C["gold_hi"], C["gold_lip"], lip_h=8,
                                 grain=grain_at(paint, w, h, 40), grain_amp=GRAIN_PAINT)
    sc = [36, 26, 124, 38]
    save("price_pill_gold", cv, sc, "Price pill (Robux glyph + number, Builder Sans ExtraBold, dark-brown text).")

    # ---- tags (wood plank, lettered) --------------------------------------------------------
    font = r"C:\Windows\Fonts\ariblk.ttf"
    for key, text, trim in (("best_value", "BEST VALUE", "green"), ("most_popular", "MOST POPULAR", "pink")):
        w, h = 256, 80
        cv = Canvas(w, h)
        X, Y = cv.X, cv.Y
        notch = lambda X, Y: np.maximum(sd_rrect(X, Y, 0, 0, w, h - SHADOW, 14),
                                        -(sd_circle(X, Y, -6, (h - SHADOW) / 2, 16)))
        s = Slab(notch, 0, h - SHADOW)
        inner, facec, _ = paint_slab(cv, s, C["wood_mid"], C["wood_mid_hi"], C["wood_lip"], lip_h=8,
                                     grain=grain_at(wood, w, h, 50 + len(key)), band_frac=0.22)
        # coloured trim stripe along the bottom of the face (color meaning: green value, pink popular)
        stripe = facec * (1 - hcut(Y, h - SHADOW - OUT - 8 - 7))
        cv.over(C[trim], stripe)
        nail(cv, 24, (h - SHADOW) / 2 - 3, 4)
        m = render_text(text, font, 26)
        th, tw = m.shape
        scale = min(1.0, (w - 64) / tw)
        if scale < 1.0:
            idx_x = (np.arange(int(tw * scale)) / scale).astype(int)
            idx_y = (np.arange(int(th * scale)) / scale).astype(int)
            m = m[idx_y][:, idx_x]
            th, tw = m.shape
        full = np.zeros((h, w), np.float32)
        ox = 40 + (w - 40 - 8 - tw) // 2
        oy = int((h - SHADOW - 10) / 2 - th / 2) + 1
        full[oy:oy + th, ox:ox + tw] = m[:h - oy, :w - ox]
        # dark stroke = dilated mask (max filter), hard shadow below, cream letters
        def dil(a, rr):
            o = a.copy()
            for dy in range(-rr, rr + 1):
                for dx in range(-rr, rr + 1):
                    if dx * dx + dy * dy <= rr * rr:
                        o = np.maximum(o, np.roll(np.roll(a, dy, 0), dx, 1))
            return o
        stroke = dil(full, 3)
        cv.over(C["outline"], np.roll(stroke, 3, 0))
        cv.over(C["outline"], stroke)
        cv.over(C["cream"], full)
        save(f"tag_{key}", cv, None, f"'{text}' plank tag, Fit (not sliced). Only when true (UI_STYLE 4.2).")

    # ---- progress bar ----------------------------------------------------------------------
    w, h = 128, 40
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y
    cv.over(C["outline"], cov(sd_rrect(X, Y, 0, 0, w, h, 20)))
    trk = cov(sd_rrect(X, Y, OUT, OUT, w - OUT, h - OUT, 12))
    cv.over(C["wood_deep"], trk)
    cv.shade(trk * (1 - cov(sd_rrect(X, Y - 6, OUT, OUT, w - OUT, h - OUT + 6, 12))), -0.35)
    cv.shade(trk * (1 - cov(sd_rrect(X, Y + 3, OUT, OUT - 3, w - OUT, h - OUT, 12))), 0.25)
    cv.shade(trk, grain_at(wood, w, h, 60) * GRAIN_WOOD)
    save("progress_bar_bg", cv, [20, 0, 108, 40], "Bar track (recessed dark wood). Fill goes in a ClipsDescendants frame on top.",
         shadow_margin=(0, 0))
    for col in ("gold", "green"):
        cv = Canvas(w, h)
        X, Y = cv.X, cv.Y
        lipc = C[col + "_lip"]
        fill = cov(sd_rrect(X, Y, OUT, OUT, w - OUT, h - OUT, 12))
        cv.over(lipc, fill)
        facec = fill * cov(sd_rrect(X, Y + 5, OUT, OUT, w - OUT, h - OUT, 12))
        cv.over(C[col], facec)
        cv.over(C[col + "_hi"], cov(sd_rrect(X, Y, OUT + 6, OUT + 3, w - OUT - 6, h - OUT, 4)) * hcut(Y, OUT + 3 + 5))
        cv.shade(fill, grain_at(paint, w, h, 61) * GRAIN_PAINT)
        save(f"progress_bar_fill_{col}", cv, [20, 0, 108, 40],
             f"Bar fill ({col}); same size as the track, sits inside its outline. Animate the clip frame width.",
             shadow_margin=(0, 0))

    # ---- round wood button + close button ---------------------------------------------------
    w = h = 96
    R = 42
    for st in ("normal", "pressed"):
        for kind in ("round_button_wood", "close_button"):
            cv = Canvas(w, h)
            drop = 0 if st == "normal" else LIP - LIP_PRESSED
            cy = R + drop
            s = Slab(lambda X, Y, cy=cy: sd_circle(X, Y, w / 2, cy, R), cy - R, cy + R)
            lip_h = LIP if st == "normal" else LIP_PRESSED
            shadow = SHADOW if st == "normal" else SHADOW - drop + 2
            if kind == "round_button_wood":
                inner, facec, _ = paint_slab(cv, s, C["wood_mid"], C["wood_mid_hi"], C["wood_lip"],
                                             lip_h=lip_h, shadow=shadow, grain=grain_at(wood, w, h, 70),
                                             band_frac=0.30)
                ring = cov(sd_circle(cv.X, cv.Y + lip_h, w / 2, cy, R - OUT - 4)) * (
                    1 - cov(sd_circle(cv.X, cv.Y + lip_h, w / 2, cy, R - OUT - 9)))
                cv.over(C["gold"], ring * facec)
                use = "Round wood icon button (HUD/side menu); put a 256 icon on it at ~64% size."
            else:
                inner, facec, _ = paint_slab(cv, s, C["red"], C["red_hi"], C["red_lip"], lip_h=lip_h,
                                             shadow=shadow, grain=grain_at(paint, w, h, 71),
                                             grain_amp=GRAIN_PAINT, band_frac=0.30)
                ccy = cy - lip_h / 2 + 1
                d = 14
                xsdf = lambda X, Y: np.minimum(sd_capsule(X, Y, w / 2 - d, ccy - d, w / 2 + d, ccy + d, 5.5),
                                               sd_capsule(X, Y, w / 2 + d, ccy - d, w / 2 - d, ccy + d, 5.5))
                cv.over(C["outline"], cov(xsdf(cv.X, cv.Y - 3) - 4))
                cv.over(C["outline"], cov(xsdf(cv.X, cv.Y) - 4))
                cv.over(C["cream"], cov(xsdf(cv.X, cv.Y)))
                use = "Close button: red with cream X, top-right of every panel. Fit."
            save(f"{kind}_{st}", cv, None, use + f" ({st})")

    # ---- toggles ---------------------------------------------------------------------------
    w, h = 128, 68
    for st in ("on", "off"):
        cv = Canvas(w, h)
        X, Y = cv.X, cv.Y
        cv.over(np.array([*C["outline"][:3], SHADOW_A], np.float32), cov(sd_rrect(X, Y - SHADOW, 4, 6, w - 4, 58, 26)))
        cv.over(C["outline"], cov(sd_rrect(X, Y, 4, 6, w - 4, 58, 26)))
        trk = cov(sd_rrect(X, Y, 4 + OUT, 6 + OUT, w - 4 - OUT, 58 - OUT, 18))
        cv.over(C["green_lip"] if st == "on" else C["wood_deep"], trk)
        cv.over(C["green"] if st == "on" else C["wood_dark"],
                trk * cov(sd_rrect(X, Y, 4 + OUT, 6 + OUT + 6, w - 4 - OUT, 58 - OUT, 18)))
        cv.shade(trk, grain_at(wood if st == "off" else paint, w, h, 80) * GRAIN_PAINT)
        kx = w - 34 if st == "on" else 34
        knob = Slab(lambda X, Y, kx=kx: sd_circle(X, Y, kx, 30, 28), 2, 58)
        paint_slab(cv, knob, C["gold"], C["gold_hi"], C["gold_lip"], lip_h=7, shadow=6,
                   grain=grain_at(paint, w, h, 81), grain_amp=GRAIN_PAINT, band_frac=0.30)
        save(f"toggle_{st}", cv, None, f"Settings toggle ({st}), knob baked in. Fit; whole row is the hit target.")

    # ---- currency pill (HUD) ---------------------------------------------------------------
    w, h = 192, 64
    cv = Canvas(w, h)
    s = rrect_slab(0, 0, w, h - SHADOW, 28)
    inner, facec, _ = paint_slab(cv, s, C["wood_dark"], C["wood_dark_hi"], C["wood_lip"], lip_h=8,
                                 grain=grain_at(wood, w, h, 90), band_frac=0.26)
    save("currency_pill_bg", cv, [40, 0, 152, 64],
         "HUD currency pill; icon overlaps the left end by 25%, cream/white number text.")

    # ---- rarity frames ---------------------------------------------------------------------
    w, h = 192, 240
    for rar in ("common", "rare", "epic", "legendary"):
        cv = Canvas(w, h)
        s = rrect_slab(0, 0, w, h - SHADOW, 30)
        inner, facec, _ = paint_slab(cv, s, C["wood_mid"], C["wood_mid_hi"], C["wood_lip"],
                                     grain=grain_at(wood, w, h, 100 + len(rar)), band_frac=0.08)
        X, Y = cv.X, cv.Y
        x0, y0, x1, y1 = 26, 26, w - 26, h - SHADOW - LIP - 22
        cv.over(C["outline"], cov(sd_rrect(X, Y, x0 - 3, y0 - 3, x1 + 3, y1 + 3, 18)))
        inl = cov(sd_rrect(X, Y, x0, y0, x1, y1, 15))
        cv.over(C[rar], inl)
        cv.over(C[rar + "_hi"], inl * hcut(Y, y0 + 4) )
        cv.over(C["outline"], cov(sd_rrect(X, Y, x0 + 6, y0 + 6, x1 - 6, y1 - 6, 10)))
        plate = cov(sd_rrect(X, Y, x0 + 9, y0 + 9, x1 - 9, y1 - 9, 8))
        cv.over(C["cream"], plate)
        cv.shade(plate * (1 - cov(sd_rrect(X, Y - 5, x0 + 9, y0 + 9, x1 - 9, y1 - 9 + 5, 8))), -0.12)
        cv.shade(plate, grain_at(paint, w, h, 110) * 0.025)
        sc = [48, 48, 144, 184]
        if rar == "legendary":
            for (sx, sy) in ((13, 13), (w - 13, 13), (13, h - SHADOW - LIP - 13), (w - 13, h - SHADOW - LIP - 13)):
                star = lambda X, Y, sx=sx, sy=sy: _star_sdf(X, Y, sx, sy, 8, 3.6)
                cv.over(C["outline"], cov(star(X, Y) - 2))
                cv.over(C["gold_hi"], cov(star(X, Y)))
        else:
            specks(cv, facec, corner_regions(w, h, sc), 120 + len(rar), n=4)
        save(f"rarity_frame_{rar}", cv, sc,
             f"Item tile frame, {rar}: wood frame with {rar} inlay, cream icon plate in the middle.")


def _star_sdf(X, Y, cx, cy, ro, ri):
    """Approximate 5-point star: inside test via polygon winding, AA via distance to edges."""
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = ro if i % 2 == 0 else ri
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d = np.full(X.shape, 1e9, np.float32)
    inside = np.zeros(X.shape, bool)
    for i in range(10):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % 10]
        d = np.minimum(d, sd_capsule(X, Y, ax, ay, bx, by, 0.0))
        cond = ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay + 1e-9) + ax)
        inside ^= cond
    return np.where(inside, -d, d)


# ------------------------------------------------------------------ IO + contact sheet

def write_png(path, px):
    h, w = px.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(np.ascontiguousarray(px[::-1]).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def blit(dst, src, x, y):
    h, w = src.shape[:2]
    H, W = dst.shape[:2]
    if x >= W or y >= H:
        return
    w2, h2 = min(w, W - x), min(h, H - y)
    s = src[:h2, :w2]
    d = dst[y:y + h2, x:x + w2]
    a = s[..., 3:4]
    d[..., :3] = s[..., :3] * a + d[..., :3] * (1 - a)
    d[..., 3:4] = a + d[..., 3:4] * (1 - a)


def resize(src, w, h):
    sh, sw = src.shape[:2]
    if w <= 0 or h <= 0:
        return np.zeros((max(h, 0), max(w, 0), 4), np.float32)
    xs = np.clip(((np.arange(w) + 0.5) * sw / w - 0.5), 0, sw - 1)
    ys = np.clip(((np.arange(h) + 0.5) * sh / h - 0.5), 0, sh - 1)
    x0 = np.floor(xs).astype(int); x1 = np.minimum(x0 + 1, sw - 1); fx = (xs - x0)[None, :, None]
    y0 = np.floor(ys).astype(int); y1 = np.minimum(y0 + 1, sh - 1); fy = (ys - y0)[:, None, None]
    pm = src.copy(); pm[..., :3] *= pm[..., 3:4]
    top = pm[y0][:, x0] * (1 - fx) + pm[y0][:, x1] * fx
    bot = pm[y1][:, x0] * (1 - fx) + pm[y1][:, x1] * fx
    out = top * (1 - fy) + bot * fy
    out[..., :3] /= np.maximum(out[..., 3:4], 1e-6)
    return out


def nine_slice(src, sc, W, H, scale=1.0):
    """Emulates Roblox ScaleType.Slice with SliceScale `scale`."""
    sh, sw = src.shape[:2]
    x0, y0, x1, y1 = sc
    xs_src = [0, x0, x1, sw]; ys_src = [0, y0, y1, sh]
    l, r = round(x0 * scale), round((sw - x1) * scale)
    t, b = round(y0 * scale), round((sh - y1) * scale)
    xs_dst = [0, l, W - r, W]; ys_dst = [0, t, H - b, H]
    out = np.zeros((H, W, 4), np.float32)
    for j in range(3):
        for i in range(3):
            piece = src[ys_src[j]:ys_src[j + 1], xs_src[i]:xs_src[i + 1]]
            dw, dh = xs_dst[i + 1] - xs_dst[i], ys_dst[j + 1] - ys_dst[j]
            if piece.size == 0 or dw <= 0 or dh <= 0:
                continue
            out[ys_dst[j]:ys_dst[j + 1], xs_dst[i]:xs_dst[i + 1]] = resize(piece, dw, dh)
    return out


def label_mask(text):
    return render_text(text, r"C:\Windows\Fonts\arialbd.ttf", 13, pad=2)


def contact_sheet(order):
    cols, cell_w, cell_h = 6, 280, 300
    rows = math.ceil(len(order) / cols)
    demo_h = 520
    W, H = cols * cell_w, rows * cell_h + demo_h
    sheet = np.zeros((H, W, 4), np.float32)
    sheet[..., :3] = hx("#77726C")[:3]
    sheet[..., 3] = 1
    for k, name in enumerate(order):
        cx, cy = (k % cols) * cell_w, (k // cols) * cell_h
        # top half mid-gray, bottom strip panel wood to judge contrast on both
        sheet[cy + 255:cy + cell_h, cx:cx + cell_w, :3] = C["wood_light"][:3]
        img = SPRITES[name]["img"]
        h, w = img.shape[:2]
        sc = min(1.0, 250 / w, 225 / h)
        im = resize(img, int(w * sc), int(h * sc)) if sc < 1 else img
        blit(sheet, im, cx + (cell_w - im.shape[1]) // 2, cy + 18 + (225 - im.shape[0]) // 2)
        m = label_mask(name)
        lab = np.zeros((*m.shape, 4), np.float32)
        lab[..., :3] = 1.0
        lab[..., 3] = m
        dark = lab.copy(); dark[..., :3] = C["outline"][:3]
        blit(sheet, dark, cx + 8 + 1, cy + 262 + 1)
        blit(sheet, lab, cx + 8, cy + 262)
    # 9-slice demo: a panel built only from the sprites at SliceScale 0.5 (1x size)
    oy = rows * cell_h + 20
    sheet[oy - 20:, :, :3] = hx("#4F6B5A")[:3]
    pw, ph = 760, 470
    blit(sheet, nine_slice(SPRITES["panel_wood"]["img"], SPRITES["panel_wood"]["sliceCenter"], pw, ph, 0.5), 40, oy + 30)
    hp = SPRITES["header_plank"]
    blit(sheet, nine_slice(hp["img"], hp["sliceCenter"], 380, 64, 0.5), 40 + (pw - 380) // 2, oy + 6)
    blit(sheet, resize(SPRITES["close_button_normal"]["img"], 48, 48), 40 + pw - 40, oy + 14)
    pi = SPRITES["panel_inner"]
    blit(sheet, nine_slice(pi["img"], pi["sliceCenter"], 300, 300, 0.5), 80, oy + 110)
    rx = 410
    for i, rar in enumerate(("common", "rare", "epic", "legendary")):
        rf = SPRITES[f"rarity_frame_{rar}"]
        blit(sheet, nine_slice(rf["img"], rf["sliceCenter"], 84, 110, 0.5), rx + (i % 2) * 96, oy + 100 + (i // 2) * 124)
    for i, nm in enumerate(("button_green_normal", "button_gold_l_normal", "button_red_normal")):
        b = SPRITES[nm]
        blit(sheet, nine_slice(b["img"], b["sliceCenter"], 150, 44, 0.5), 80 + i * 170, oy + 430)
    bb = SPRITES["progress_bar_bg"]; bf = SPRITES["progress_bar_fill_gold"]
    blit(sheet, nine_slice(bb["img"], bb["sliceCenter"], 300, 20, 0.5), 410, oy + 365)
    fill = nine_slice(bf["img"], bf["sliceCenter"], 300, 20, 0.5)
    blit(sheet, fill[:, :190], 410, oy + 365)
    cp = SPRITES["currency_pill_bg"]
    blit(sheet, nine_slice(cp["img"], cp["sliceCenter"], 180, 32, 0.5), 880, oy + 40)
    blit(sheet, nine_slice(cp["img"], cp["sliceCenter"], 180, 32, 0.5), 880, oy + 84)
    for i, nm in enumerate(("tab_wood_selected", "tab_wood_unselected", "tab_wood_unselected")):
        t = SPRITES[nm]
        blit(sheet, nine_slice(t["img"], t["sliceCenter"], 110, 36, 0.5), 880 + i * 116, oy + 150)
    blit(sheet, resize(SPRITES["tag_best_value"]["img"], 128, 40), 880, oy + 210)
    blit(sheet, resize(SPRITES["tag_most_popular"]["img"], 128, 40), 1020, oy + 210)
    blit(sheet, resize(SPRITES["toggle_on"]["img"], 64, 34), 880, oy + 270)
    blit(sheet, resize(SPRITES["toggle_off"]["img"], 64, 34), 960, oy + 270)
    blit(sheet, resize(SPRITES["round_button_wood_normal"]["img"], 48, 48), 1040, oy + 262)
    pp = SPRITES["price_pill_gold"]
    blit(sheet, nine_slice(pp["img"], pp["sliceCenter"], 100, 32, 0.5), 1100, oy + 270)
    return sheet


# ------------------------------------------------------------------ flat glyphs (Q17 = C)
# Flat cream/gold glyphs with a dark-brown outline and a hard drop shadow, for small UI buttons.
# Drawn on a 128-unit design grid as signed-distance shapes, evaluated natively at 128 and 64 px
# (not downscaled), so edges stay crisp. No gradients, no texture.

GLYPH_OW = 7.0       # outline, design units (7 px at 128, 3.5 px at 64)
GLYPH_SHADOW = 5.0   # hard shadow offset straight down, design units


def sd_poly(X, Y, pts):
    d = np.full(X.shape, 1e9, np.float32)
    inside = np.zeros(X.shape, bool)
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        d = np.minimum(d, sd_capsule(X, Y, ax, ay, bx, by, 0.0))
        inside ^= ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay + 1e-9) + ax)
    return np.where(inside, -d, d)


def sd_arc(X, Y, cx, cy, r, a0, a1, th, n=28):
    d = np.full(X.shape, 1e9, np.float32)
    pts = [(cx + math.cos(a0 + (a1 - a0) * i / n) * r, cy + math.sin(a0 + (a1 - a0) * i / n) * r) for i in range(n + 1)]
    for i in range(n):
        d = np.minimum(d, sd_capsule(X, Y, *pts[i], *pts[i + 1], th))
    return d


def sd_rbox_rot(X, Y, cx, cy, hw, hh, ang, r):
    c, s = math.cos(-ang), math.sin(-ang)
    dx, dy = X - cx, Y - cy
    lx, ly = dx * c - dy * s, dx * s + dy * c
    return sd_rrect(lx, ly, -hw, -hh, hw, hh, r)


def U(*ds):
    return np.minimum.reduce(ds)


def glyph_layers(name, X, Y):
    """Returns [(sdf, color_key, inner_outline)], first layer(s) cream; sdf in design units."""
    cap = lambda ax, ay, bx, by, r: sd_capsule(X, Y, ax, ay, bx, by, r)
    if name == "glyph_close":
        return [(U(cap(38, 38, 90, 90, 12), cap(90, 38, 38, 90, 12)), "cream", False)]
    if name == "glyph_check":
        return [(U(cap(30, 66, 54, 90, 12), cap(54, 90, 98, 40, 12)), "cream", False)]
    if name == "glyph_plus":
        return [(U(cap(64, 30, 64, 98, 12), cap(30, 64, 98, 64, 12)), "cream", False)]
    if name == "glyph_minus":
        return [(cap(30, 64, 98, 64, 12), "cream", False)]
    if name == "glyph_menu":
        return [(U(cap(32, 38, 96, 38, 9), cap(32, 64, 96, 64, 9), cap(32, 90, 96, 90, 9)), "cream", False)]
    if name == "glyph_back":
        return [(U(cap(40, 64, 98, 64, 10), cap(62, 34, 32, 64, 10), cap(32, 64, 62, 94, 10)), "cream", False)]
    if name == "glyph_info":
        return [(U(sd_circle(X, Y, 64, 34, 12), cap(64, 60, 64, 96, 11)), "cream", False)]
    if name == "glyph_star":
        return [(_star_sdf(X, Y, 64, 68, 50, 22) - 3, "gold", False)]
    if name == "glyph_settings":
        gear = sd_circle(X, Y, 64, 64, 30)
        for k in range(8):
            a = k * math.pi / 4
            gear = np.minimum(gear, sd_rbox_rot(X, Y, 64 + math.cos(a) * 36, 64 + math.sin(a) * 36, 9, 8, a, 3))
        return [(np.maximum(gear, -sd_circle(X, Y, 64, 64, 12)), "cream", False)]
    if name in ("glyph_sound_on", "glyph_sound_off"):
        spk = U(sd_rrect(X, Y, 22, 50, 44, 78, 3), sd_poly(X, Y, [(40, 50), (64, 28), (64, 100), (40, 78)]) - 2)
        if name == "glyph_sound_on":
            waves = U(sd_arc(X, Y, 64, 64, 18, -0.9, 0.9, 6), sd_arc(X, Y, 64, 64, 34, -0.9, 0.9, 6))
            return [(spk, "cream", False), (waves, "cream", False)]
        x = U(cap(80, 52, 104, 76, 7), cap(104, 52, 80, 76, 7))
        return [(spk, "cream", False), (x, "red", True)]
    if name == "glyph_home":
        roof = sd_poly(X, Y, [(64, 22), (110, 62), (18, 62)]) - 2
        body = sd_rrect(X, Y, 32, 54, 96, 104, 4)
        chim = sd_rrect(X, Y, 82, 28, 96, 54, 2)
        door = sd_rrect(X, Y, 54, 74, 74, 104, 3)
        return [(U(roof, body, chim), "cream", False), (door, "gold", True)]
    if name == "glyph_shop":
        # little market stall: scalloped awning (gold stripes) over a counter with a dark window
        awning = U(sd_rrect(X, Y, 18, 26, 110, 50, 4),
                   *[sd_circle(X, Y, 29.5 + 23 * i, 50, 11.5) for i in range(4)])
        stripes = np.maximum(awning, U(sd_rrect(X, Y, 41, 10, 64, 70, 0), sd_rrect(X, Y, 87, 10, 110, 70, 0)))
        body = sd_rrect(X, Y, 28, 54, 100, 106, 4)
        window = sd_rrect(X, Y, 42, 70, 86, 90, 3)
        return [(U(awning, body), "cream", False), (stripes, "gold", False), (window, "wood_deep", True)]
    if name == "glyph_den":
        mound = U(np.maximum(sd_circle(X, Y, 64, 94, 48), Y - 98), sd_rrect(X, Y, 14, 88, 114, 104, 4))
        hole = U(sd_circle(X, Y, 64, 84, 18), sd_rrect(X, Y, 46, 84, 82, 104, 0))
        return [(mound, "cream", False), (hole, "wood_deep", True)]
    if name == "glyph_tab_passes":
        ticket = np.maximum(sd_rrect(X, Y, 18, 36, 110, 92, 8),
                            -U(sd_circle(X, Y, 18, 64, 11), sd_circle(X, Y, 110, 64, 11)))
        return [(ticket, "cream", False), (_star_sdf(X, Y, 64, 66, 20, 9) - 1, "gold", True)]
    if name == "glyph_tab_gumdrops":
        drop = sd_poly(X, Y, [(50, 34), (78, 34), (98, 96), (30, 96)]) - 10
        dots = U(sd_circle(X, Y, 50, 56, 5), sd_circle(X, Y, 76, 70, 5), sd_circle(X, Y, 56, 86, 5),
                 sd_circle(X, Y, 82, 92, 4), sd_circle(X, Y, 68, 44, 4))
        return [(drop, "cream", False), (dots, "gold", False)]
    if name == "glyph_tab_boosts":
        return [(sd_poly(X, Y, [(74, 16), (32, 72), (60, 72), (48, 112), (96, 52), (68, 52), (84, 16)]) - 2, "gold", False)]
    if name == "glyph_tab_bundles":
        box = U(sd_rrect(X, Y, 26, 60, 102, 106, 5), sd_rrect(X, Y, 20, 44, 108, 62, 5))
        ribbon = U(sd_rrect(X, Y, 57, 44, 71, 106, 0), sd_circle(X, Y, 50, 34, 11), sd_circle(X, Y, 78, 34, 11))
        return [(U(box, ribbon), "cream", False), (ribbon, "gold", True)]
    if name == "glyph_combat":
        # "In combat" HUD tag: two crossed cartoon swords, cream blades (rounded tips), gold guards + pommels
        blades = U(cap(28, 28, 84, 84, 7), cap(100, 28, 44, 84, 7))
        hilts = U(cap(74, 96, 96, 74, 6), cap(84, 84, 102, 102, 5), sd_circle(X, Y, 105, 105, 8),
                  cap(54, 96, 32, 74, 6), cap(44, 84, 26, 102, 5), sd_circle(X, Y, 23, 105, 8))
        return [(blades, "cream", False), (hilts, "gold", True)]
    if name == "glyph_tab_codes":
        ring = np.maximum(sd_circle(X, Y, 42, 48, 26), -sd_circle(X, Y, 42, 48, 11))
        shaft = cap(58, 64, 104, 106, 8)
        teeth = U(cap(84, 88, 94, 78, 6), cap(96, 99, 106, 89, 6))
        return [(U(ring, shaft, teeth), "gold", False)]
    raise KeyError(name)


GLYPHS = ["glyph_settings", "glyph_close", "glyph_menu", "glyph_info", "glyph_sound_on", "glyph_sound_off",
          "glyph_back", "glyph_check", "glyph_plus", "glyph_minus", "glyph_home", "glyph_shop", "glyph_den",
          "glyph_star", "glyph_tab_passes", "glyph_tab_gumdrops", "glyph_tab_boosts", "glyph_tab_bundles",
          "glyph_tab_codes", "glyph_combat"]


def render_glyph(name, size):
    cv = Canvas(size, size)
    k = size / 128.0
    X, Y = cv.X / k, cv.Y / k
    layers = glyph_layers(name, X, Y)
    union = np.minimum.reduce([l[0] for l in layers])
    _, Ys = cv.X / k, (cv.Y - GLYPH_SHADOW * k) / k
    sh_layers = glyph_layers(name, X, Ys)
    sh_union = np.minimum.reduce([l[0] for l in sh_layers])
    cv.over(np.array([*C["outline"][:3], SHADOW_A], np.float32), cov((sh_union - GLYPH_OW) * k))
    cv.over(C["outline"], cov((union - GLYPH_OW) * k))
    for sd, col, inner_line in layers:
        if inner_line:
            cv.over(C["outline"], cov((sd - 2.5) * k))
        cv.over(C[col], cov(sd * k))
    return cv.px


def build_glyphs():
    gdir = os.path.join(out_root, "glyphs")
    for size in (128, 64):
        os.makedirs(os.path.join(gdir, str(size)), exist_ok=True)
    imgs = {}
    for name in GLYPHS:
        for size in (128, 64):
            px = render_glyph(name, size)
            write_png(os.path.join(gdir, str(size), name + ".png"), px)
            imgs[(name, size)] = px
    # contact sheet: each glyph at 128 on mid-gray, then on the gold M button, then 64 on a round wood button
    cols, cw, ch = 5, 300, 200
    rows = math.ceil(len(GLYPHS) / cols)
    sheet = np.zeros((rows * ch, cols * cw, 4), np.float32)
    sheet[..., :3] = hx("#77726C")[:3]
    sheet[..., 3] = 1
    rb = resize(SPRITES["round_button_wood_normal"]["img"], 96, 96) if SPRITES else None
    for i, name in enumerate(GLYPHS):
        x, y = (i % cols) * cw, (i // cols) * ch
        sheet[y + 160:y + ch, x:x + cw, :3] = C["wood_light"][:3]
        blit(sheet, imgs[(name, 128)], x + 10, y + 12)
        if rb is not None:
            blit(sheet, rb, x + 150, y + 30)
            blit(sheet, imgs[(name, 64)], x + 150 + 16, y + 30 + 10)
        blit(sheet, imgs[(name, 64)], x + 250, y + 50)
        m = label_mask(name)
        lab = np.zeros((*m.shape, 4), np.float32)
        lab[..., 3] = m
        dark = lab.copy(); dark[..., :3] = C["outline"][:3]
        lab[..., :3] = 1.0
        blit(sheet, dark, x + 9, y + 169)
        blit(sheet, lab, x + 8, y + 168)
    write_png(os.path.join(out_root, "glyphs_contact.png"), sheet)
    return len(GLYPHS)


def main():
    wood = render_plate("wood", 1024, 1024)
    paint = render_plate("paint", 512, 512)
    build_all(wood, paint)
    print("UI_GLYPHS_DONE", build_glyphs())
    meta = {"_note": "Bakery Wood UI sprites, 2x source. Use ScaleType=Slice, SliceScale=0.5 (0.75 on >800 px "
                     "tall screens). sliceCenter is Rect(x0,y0,x1,y1) in source px; null = ScaleType Fit. "
                     "shadowMargin = painted hard shadow below the face (px, 2x). Made by Blender "
                     "(build_ui_sprites.py), not Canva.", "sprites": []}
    order = list(SPRITES.keys())
    for name in order:
        sp = SPRITES[name]
        write_png(os.path.join(SPR, name + ".png"), sp["img"])
        h, w = sp["img"].shape[:2]
        meta["sprites"].append({"file": name + ".png", "size": [w, h], "sliceCenter": sp["sliceCenter"],
                                "shadowMargin": sp["shadowMargin"], "sliceScale": 0.5 if sp["sliceCenter"] else None,
                                "use": sp["use"]})
    with open(os.path.join(SPR, "slices.json"), "w") as f:
        json.dump(meta, f, indent=2)
    write_png(os.path.join(out_root, "sprites_contact.png"), contact_sheet(order))
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)
    print("UI_SPRITES_DONE", len(order))


# --glyph a,b : render only those glyphs (128 + 64) into <out>/glyphs, no sprites / contact sheets
if "--glyph" in sys.argv:
    _names = sys.argv[sys.argv.index("--glyph") + 1].split(",")
    for _size in (128, 64):
        os.makedirs(os.path.join(out_root, "glyphs", str(_size)), exist_ok=True)
        for _n in _names:
            write_png(os.path.join(out_root, "glyphs", str(_size), _n + ".png"), render_glyph(_n, _size))
    print("UI_GLYPHS_ONLY_DONE", _names)
else:
    main()
