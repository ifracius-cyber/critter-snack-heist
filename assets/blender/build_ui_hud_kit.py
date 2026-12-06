"""Critter Snack Heist: HUD v2 sprite kit (zone rings, health bar, backpack badge) + mockup composer.

    blender --background --factory-startup --python build_ui_hud_kit.py -- --out <repo>/assets/ui [--mockup]

Reuses the Bakery Wood painter from build_ui_sprites.py (palette, posterized grain plates, painted-light
slab stack, PNG writer) by executing that file's helper section, so outline weight, lip, highlight band
and grain match the v1 kit exactly. No UIGradient, no smooth gradients, no blur: every sprite is flat
fills + hard highlight band + darker lip + inner shadow + dark outline + hard cast shadow + grain.

Sprites (2x source, straight-alpha PNG) written to <out>/sprites/:
  ring_bezel.png        128x136  round wood bezel: rim, recessed groove for the arc, cream icon plate
  ring_fill_sheet.png   1024x1024 8x8 grid of 128x128 cells, frames 0..60 = 0..100% clockwise from 12
                        o'clock. White with baked hard shading (base 0.84, highlight band 1.0 on the outer
                        half, lip 0.64 on the inner edge, posterized grain); tint per zone via ImageColor3.
                        Arc centre = cell (64, 62), which is also the groove centre of ring_bezel.
  ring_pulse.png        128x128  flat white hard-edged halo ring (OPEN pulse: tint, scale 1->1.12, fade)
  lock_badge.png        56x60    gold padlock badge (locked zones)
  tooltip_wood.png      192x80   dark-wood tooltip plank, 9-slice
  tooltip_pointer.png   36x22    pointer nub for the tooltip (points up)
  hp_frame.png          256x80   chunky gold-trim wood frame for the health bar, 9-slice
  hp_fill.png           128x40   white textured fill with hard shading, 9-slice (tinted green/yellow/orange/red)
  glyph_heart.png       96x96    heart glyph (glyph style: flat fill, outline, hard shadow)
  badge_{cream,orange,red}.png 72x48  count badge pills (backpack "4/6")

--mockup also composes docs/progress/33_hud_rings_mockup.png (+ _alt.png) over playtest screenshots.
Original art only.
"""

import glob
import json
import math
import os
import sys

import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(_HERE, "build_ui_sprites.py"), encoding="utf-8").read()
_src = _src.split("# --glyph a,b")[0]            # helpers only, skip the v1 kit's run block
_ns = {"__file__": os.path.join(_HERE, "build_ui_sprites.py"), "__name__": "ui_sprites_lib"}
exec(compile(_src, "build_ui_sprites.py", "exec"), _ns)
globals().update({k: v for k, v in _ns.items() if not k.startswith("__")})

REPO = os.path.abspath(os.path.join(_HERE, "..", ".."))
MOCK = "--mockup" in sys.argv

# ------------------------------------------------------------------ zone ring geometry (2x px)
RC = (64.0, 62.0)          # groove / arc centre inside a 128-wide cell
ARC_RM, ARC_HW = 38.0, 6.5  # arc mid radius, half thickness
GROOVE_OUT, GROOVE_IN = 46.0, 30.0
FRAMES = 60


def ring_bezel(wood, paint):
    w, h = 128, 136
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y
    s = Slab(lambda X, Y: sd_circle(X, Y, 64, 64, 60), 4, 124)
    g = grain_at(wood, w, h, 21)
    inner, facec, _ = paint_slab(cv, s, C["wood_mid"], C["wood_mid_hi"], C["wood_lip"], lip_h=6,
                                 grain=g, band_frac=0.30, band_inset=4)
    cx, cy = RC
    # recessed groove: outline wall, deep floor, hard inner shadow along the top inside edge
    cv.over(C["outline"], cov(sd_circle(X, Y, cx, cy, GROOVE_OUT + 3)))
    cv.over(C["wood_deep"], cov(sd_circle(X, Y, cx, cy, GROOVE_OUT)))
    groove = cov(sd_circle(X, Y, cx, cy, GROOVE_OUT))
    cv.shade(groove * (1 - cov(sd_circle(X, Y, cx, cy + 4, GROOVE_OUT))), -0.35)
    # inner wall + cream icon plate with lip and hard highlight band
    cv.over(C["outline"], cov(sd_circle(X, Y, cx, cy, GROOVE_IN)))
    plate_r = GROOVE_IN - 3
    cv.over(C["cream_lip"], cov(sd_circle(X, Y, cx, cy, plate_r)))
    pf = cov(sd_circle(X, Y, cx, cy, plate_r)) * cov(sd_circle(X, Y, cx, cy - 3, plate_r))
    cv.over(C["cream"], pf)
    cv.over(hx("#FFFBF2"), pf * hcut(Y, cy - plate_r * 0.35) * cov(sd_circle(X, Y, cx, cy - 3, plate_r - 4)))
    cv.shade(cov(sd_circle(X, Y, cx, cy, plate_r)), grain_at(paint, w, h, 5) * GRAIN_PAINT)
    specks(cv, facec * (1 - cov(sd_circle(X, Y, cx, cy, GROOVE_OUT + 4))),
           [(0, 0, 40, 40), (88, 0, 128, 40), (0, 84, 40, 128), (88, 84, 128, 128)], 31, n=3)
    return cv.px


def arc_sdf(X, Y, frac):
    cx, cy = RC
    dx, dy = X - cx, Y - cy
    r = np.hypot(dx, dy)
    d_band = np.abs(r - ARC_RM) - ARC_HW
    if frac >= 0.999:
        return d_band
    F = frac * 2 * math.pi
    th = np.mod(np.arctan2(dx, -dy), 2 * math.pi)      # 0 at 12 o'clock, clockwise (y down)
    c0 = (cx, cy - ARC_RM)
    c1 = (cx + ARC_RM * math.sin(F), cy - ARC_RM * math.cos(F))
    caps = np.minimum(np.hypot(X - c0[0], Y - c0[1]), np.hypot(X - c1[0], Y - c1[1])) - ARC_HW
    return np.where(th <= F, np.minimum(d_band, caps), caps)


def ring_frame(frac, paint, seed):
    cv = Canvas(128, 128)
    if frac <= 0.0:
        return cv.px
    X, Y = cv.X, cv.Y
    d = arc_sdf(X, Y, frac)
    cv.over(C["outline"], cov(d))
    body = cov(d + 2.5)
    r = np.hypot(X - RC[0], Y - RC[1])
    cv.over(hx("#D6D6D6"), body)                                     # base 0.84
    cv.over(hx("#FFFFFF"), body * np.clip(r - (ARC_RM + 0.5), 0, 1))  # hard highlight band, outer half
    cv.over(hx("#A3A3A3"), body * np.clip((ARC_RM - 3.0) - r + 0.5, 0, 1))  # lip, inner edge
    cv.shade(body, grain_at(paint, 128, 128, seed) * 0.05)
    return cv.px


def ring_pulse():
    cv = Canvas(128, 128)
    X, Y = cv.X, cv.Y
    r = np.hypot(X - RC[0], Y - RC[1])
    cv.over(hx("#FFFFFF"), cov(np.abs(r - 55.0) - 4.0))
    return cv.px


def lock_badge():
    w, h = 56, 60
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y

    def shape(dy):
        Yd = Y - dy
        r = np.hypot(X - 28, Yd - 24)
        shackle = np.where(Yd < 24, np.abs(r - 12) - 4.5, 1e3)
        legs = np.minimum(sd_capsule(X, Yd, 16, 24, 16, 30, 4.5), sd_capsule(X, Yd, 40, 24, 40, 30, 4.5))
        body = sd_rrect(X, Yd, 8, 28, 48, 52, 7)
        return np.minimum(np.minimum(shackle, legs), body), body

    u_sh, _ = shape(5)
    cv.over(np.array([*C["outline"][:3], SHADOW_A], np.float32), cov(u_sh - 4))
    u, body = shape(0)
    cv.over(C["outline"], cov(u - 4))
    Yd = Y
    r = np.hypot(X - 28, Yd - 24)
    cv.over(hx("#C9CED6"), cov(np.where(Yd < 24, np.abs(r - 12) - 4.5, 1e3)))
    cv.over(hx("#C9CED6"), cov(np.minimum(sd_capsule(X, Y, 16, 24, 16, 30, 4.5), sd_capsule(X, Y, 40, 24, 40, 30, 4.5))))
    cv.over(C["gold_lip"], cov(body))
    cv.over(C["gold"], cov(body) * cov(sd_rrect(X, Y, 8, 28, 48, 48, 7)))
    cv.over(C["gold_hi"], cov(body) * hcut(Y, 34) * cov(sd_rrect(X, Y, 11, 31, 45, 48, 5)))
    cv.over(C["outline"], cov(np.minimum(sd_circle(X, Y, 28, 38, 4), sd_capsule(X, Y, 28, 38, 28, 45, 2))))
    return cv.px


def tooltip_wood(wood):
    w, h = 192, 80
    cv = Canvas(w, h)
    s = rrect_slab(0, 0, w, h - SHADOW, 20)
    paint_slab(cv, s, C["wood_dark"], C["wood_dark_hi"], C["wood_lip"], lip_h=6, grain=grain_at(wood, w, h, 41),
               band_frac=0.22)
    return cv.px, [32, 30, 160, 48]


def tooltip_pointer():
    w, h = 36, 22
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y
    tri = sd_poly(X, Y, [(18, 2), (34, 22), (2, 22)])
    cv.over(C["outline"], cov(tri))
    cv.over(C["wood_dark_hi"], cov(sd_poly(X, Y, [(18, 9), (28, 22), (8, 22)])))
    return cv.px


def hp_frame(wood):
    w, h = 256, 80
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y
    s = rrect_slab(0, 0, w, h - SHADOW, 30)
    paint_slab(cv, s, C["gold"], C["gold_hi"], C["gold_lip"], lip_h=6, grain=grain_at(wood, w, h, 51),
               grain_amp=GRAIN_PAINT, band_frac=0.28)
    # wood inlay ring, then the recessed track (wood deep) where the fill sits
    cv.over(C["outline"], cov(sd_rrect(X, Y, 12, 10, w - 12, h - SHADOW - 14, 20)))
    cv.over(C["wood_mid"], cov(sd_rrect(X, Y, 15, 13, w - 15, h - SHADOW - 17, 17)))
    cv.shade(cov(sd_rrect(X, Y, 15, 13, w - 15, h - SHADOW - 17, 17)), grain_at(wood, w, h, 52) * GRAIN_WOOD)
    cv.over(C["outline"], cov(sd_rrect(X, Y, 20, 18, w - 20, h - SHADOW - 22, 13)))
    cv.over(C["wood_deep"], cov(sd_rrect(X, Y, 23, 21, w - 23, h - SHADOW - 25, 10)))
    cv.shade(cov(sd_rrect(X, Y, 23, 21, w - 23, h - SHADOW - 25, 10)) * hcut(Y, 26), -0.3)
    return cv.px, [40, 24, 216, 46]


HP_TRACK_INSET = (23, 21, 23, 33)   # l, t, r, b of the track inside hp_frame (2x px, b incl. shadow)


def hp_fill(paint):
    w, h = 128, 40
    cv = Canvas(w, h)
    X, Y = cv.X, cv.Y
    shape = sd_rrect(X, Y, 0, 0, w, h, 12)
    cv.over(C["outline"], cov(shape))
    body = cov(shape + 3)
    cv.over(hx("#A6A6A6"), body)                                   # lip 0.65
    cv.over(hx("#DADADA"), body * hcut(Y, h - 10))                 # base 0.85
    cv.over(hx("#FFFFFF"), body * hcut(Y, 15) * cov(sd_rrect(X, Y, 8, 6, w - 8, 16, 4)))   # hard band
    cv.shade(body, grain_at(paint, w, h, 61) * 0.06)
    return cv.px, [20, 0, 108, 40]


def glyph_heart(size=96):
    cv = Canvas(size, size)
    k = size / 96.0
    X, Y = cv.X / k, cv.Y / k

    def heart(dx, dy):
        Xh, Yh = X - dx, Y - dy
        a = sd_circle(Xh, Yh, 34, 36, 18)
        b = sd_circle(Xh, Yh, 62, 36, 18)
        c = sd_poly(Xh, Yh, [(17.5, 42), (78.5, 42), (48, 80)])
        return np.minimum(np.minimum(a, b), c)

    cv.over(np.array([*C["outline"][:3], SHADOW_A], np.float32), cov((heart(0, 5) - 6) * k))
    cv.over(C["outline"], cov((heart(0, 0) - 6) * k))
    cv.over(C["red_lip"], cov(heart(0, 0) * k))
    cv.over(C["red"], cov(heart(0, 0) * k) * cov(heart(0, -5) * k))
    cv.over(C["red_hi"], cov(np.minimum(sd_circle(X, Y, 32, 32, 7), sd_capsule(X, Y, 28, 40, 26, 46, 3)) * k))
    return cv.px


def badge(face, hi, lip):
    w, h = 72, 48
    cv = Canvas(w, h)
    s = rrect_slab(0, 0, w, h - 6, 20)
    paint_slab(cv, s, face, hi, lip, lip_h=5, shadow=6, outline=6, band_frac=0.3, band_inset=4)
    return cv.px


# ------------------------------------------------------------------ map glyphs (glyph style, 96 design units)
OW96, SH96 = 6.0, 4.0


def glyph96(size, layers_fn):
    """layers_fn(X, Y) -> [(sdf, rgba)] in 96-unit space. Union gets the outline + hard drop shadow."""
    cv = Canvas(size, size)
    k = size / 96.0
    X, Y = cv.X / k, cv.Y / k
    sh = layers_fn(X, Y - SH96)
    cv.over(np.array([*C["outline"][:3], SHADOW_A], np.float32), cov((np.minimum.reduce([l[0] for l in sh]) - OW96) * k))
    layers = layers_fn(X, Y)
    cv.over(C["outline"], cov((np.minimum.reduce([l[0] for l in layers]) - OW96) * k))
    for sd, col in layers:
        cv.over(col, cov(sd * k))
    return cv.px


def _g_map(X, Y):
    p1 = sd_poly(X, Y, [(14, 24), (36, 16), (36, 76), (14, 84)])
    p2 = sd_poly(X, Y, [(36, 16), (60, 24), (60, 84), (36, 76)])
    p3 = sd_poly(X, Y, [(60, 24), (82, 16), (82, 76), (60, 84)])
    route = U(sd_capsule(X, Y, 22, 66, 34, 52, 2.5), sd_capsule(X, Y, 40, 50, 52, 40, 2.5))
    pin = U(sd_circle(X, Y, 68, 36, 9), sd_poly(X, Y, [(60, 40), (76, 40), (68, 54)]))
    return [(p1, C["cream"]), (p2, C["cream_lip"]), (p3, C["cream"]), (route, C["wood_mid"]),
            (pin, C["red"]), (sd_circle(X, Y, 68, 36, 3.5), C["cream"])]


def _g_player(X, Y):
    arrow = sd_poly(X, Y, [(48, 10), (80, 82), (48, 64), (16, 82)])
    hi = sd_poly(X, Y, [(48, 22), (56, 46), (48, 42), (40, 46)])
    return [(arrow, C["gold"]), (hi, C["gold_hi"])]


def _g_pen(X, Y):
    base = sd_rrect(X, Y, 14, 30, 82, 80, 8)
    bars = U(*[sd_capsule(X, Y, x, 34, x, 76, 3.2) for x in (30, 42, 54, 66)])
    roof = sd_poly(X, Y, [(10, 34), (48, 12), (86, 34)])
    return [(roof, C["red"]), (base, C["cream"]), (bars, C["wood_mid"])]


def _g_ranger(X, Y):
    shield = U(sd_rrect(X, Y, 18, 14, 78, 50, 10), sd_poly(X, Y, [(18, 44), (78, 44), (48, 86)]))
    return [(shield, hx("#38BDF8")), (_star_sdf(X, Y, 48, 46, 20, 9), C["cream"])]


def _g_tunnel(X, Y):
    arch = U(sd_circle(X, Y, 48, 46, 34), sd_rrect(X, Y, 14, 46, 82, 82, 4))
    hole = U(sd_circle(X, Y, 48, 52, 20), sd_rrect(X, Y, 28, 52, 68, 84, 2))
    return [(arch, C["wood_light"]), (hole, C["wood_deep"]),
            (sd_capsule(X, Y, 24, 30, 30, 22, 3), C["wood_light"])]


def _g_cart(X, Y):
    body = sd_rrect(X, Y, 16, 42, 80, 70, 6)
    awn = sd_poly(X, Y, [(12, 40), (20, 18), (76, 18), (84, 40)])
    stripes = U(*[sd_poly(X, Y, [(x, 40), (x + 4, 18), (x + 12, 18), (x + 8, 40)]) for x in (22, 42, 62)])
    wheels = U(sd_circle(X, Y, 30, 76, 8), sd_circle(X, Y, 66, 76, 8))
    return [(awn, hx("#FF4FA3")), (stripes, C["cream"]), (body, C["wood_light"]), (wheels, C["wood_deep"])]


PIN_GLYPHS = [("glyph_map", _g_map), ("pin_player", _g_player), ("pin_pen", _g_pen), ("pin_ranger", _g_ranger),
              ("pin_tunnel", _g_tunnel), ("pin_cart", _g_cart)]


def pack_atlas(items, W, H, pad=4):
    """Shelf-pack [(name, px)] into one W x H RGBA atlas; returns (atlas, {name: [x, y, w, h]})."""
    atlas = np.zeros((H, W, 4), np.float32)
    rects, x, y, row_h = {}, pad, pad, 0
    for name, px in sorted(items, key=lambda t: -t[1].shape[0]):
        h, w = px.shape[:2]
        if x + w + pad > W:
            x, y, row_h = pad, y + row_h + pad, 0
        assert y + h + pad <= H, ("atlas overflow", name)
        atlas[y:y + h, x:x + w] = px
        rects[name] = [x, y, w, h]
        x += w + pad
        row_h = max(row_h, h)
    return atlas, rects


def build_sprites():
    wood = render_plate("wood", 1024, 1024)
    paint = render_plate("paint", 512, 512)
    out = {}
    out["ring_bezel"] = (ring_bezel(wood, paint), None, "Zone ring bezel (Fit).")
    sheet = np.zeros((1024, 1024, 4), np.float32)
    for k in range(FRAMES + 1):
        r, c = divmod(k, 8)
        sheet[r * 128:(r + 1) * 128, c * 128:(c + 1) * 128] = ring_frame(k / FRAMES, paint, 100 + k)
    out["ring_fill_sheet"] = (sheet, None, "61 arc frames, 8x8 grid of 128x128, frame k = k/60 filled.")
    out["ring_pulse"] = (ring_pulse(), None, "OPEN pulse halo (white, tint).")
    out["lock_badge"] = (lock_badge(), None, "Locked zone padlock (Fit).")
    tw, tsc = tooltip_wood(wood)
    out["tooltip_wood"] = (tw, tsc, "Tooltip plank (9-slice).")
    out["tooltip_pointer"] = (tooltip_pointer(), None, "Tooltip pointer nub (Fit).")
    hf, hsc = hp_frame(wood)
    out["hp_frame"] = (hf, hsc, "Health bar frame, gold trim + wood inlay + track (9-slice).")
    fl, fsc = hp_fill(paint)
    out["hp_fill"] = (fl, fsc, "Health fill, white textured hard-shaded, tint per range (9-slice).")
    out["glyph_heart"] = (glyph_heart(96), None, "Heart glyph (Fit).")
    out["badge_cream"] = (badge(C["cream"], hx("#FFFBF2"), C["cream_lip"]), None, "Count badge, normal.")
    out["badge_orange"] = (badge(hx("#FF9A1F"), hx("#FFC47A"), hx("#B8650E")), None, "Count badge, nearly full.")
    out["badge_red"] = (badge(C["red"], C["red_hi"], C["red_lip"]), None, "Count badge, full.")
    for gname, fn in PIN_GLYPHS:
        out[gname] = (glyph96(96, fn), None, "Map glyph / pin (Fit).")
    for name, (px, sc, use) in out.items():
        write_png(os.path.join(SPR, name + ".png"), px)
    meta = {name: {"size": [px.shape[1], px.shape[0]], "sliceCenter": sc, "use": use}
            for name, (px, sc, use) in out.items()}
    # one upload for every small Fit sprite (ImageRectOffset/ImageRectSize); 9-slices + the arc sheet stay separate
    atlas_names = ["ring_bezel", "ring_pulse", "lock_badge", "tooltip_pointer", "glyph_heart", "badge_cream",
                   "badge_orange", "badge_red"] + [g for g, _ in PIN_GLYPHS]
    atlas, rects = pack_atlas([(n, out[n][0]) for n in atlas_names], 512, 512)
    write_png(os.path.join(SPR, "hud_v2_atlas.png"), atlas)
    meta["_atlas"] = {"file": "hud_v2_atlas.png", "size": [512, 512], "rects_xywh": rects}
    # zone icon sheet: 3 x 2 cells of 256 (Assets/ui/icons/256/zone_*.png), order below
    zorder = ["zone_bakery", "zone_candy", "zone_trucks", "zone_donuts", "zone_creamery", "zone_cereal"]
    zs = np.zeros((512, 768, 4), np.float32)
    for i, zn in enumerate(zorder):
        p = os.path.join(out_root, "icons", "256", zn + ".png")
        if os.path.exists(p):
            im = bpy.data.images.load(p, check_existing=False)
            a = np.empty(256 * 256 * 4, np.float32)
            im.pixels.foreach_get(a)
            bpy.data.images.remove(im)
            r, c = divmod(i, 3)
            zs[r * 256:(r + 1) * 256, c * 256:(c + 1) * 256] = a.reshape(256, 256, 4)[::-1]
    write_png(os.path.join(SPR, "zone_icons_sheet.png"), zs)
    meta["_zoneIcons"] = {"file": "zone_icons_sheet.png", "cell": 256, "cols": 3, "order": zorder}
    meta["_ring"] = {"cell": 128, "cols": 8, "frames": FRAMES + 1, "arcCentre": list(RC),
                     "bezelSize": [128, 136], "hpTrackInset_ltrb": list(HP_TRACK_INSET)}
    with open(os.path.join(SPR, "hud_v2_slices.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("HUD_KIT_SPRITES", len(out))
    return {k: v[0] for k, v in out.items()}, {k: v[1] for k, v in out.items()}


# ================================================================== mockup composer

def load_img(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def half(src):
    h, w = src.shape[:2]
    src = src[:h // 2 * 2, :w // 2 * 2]
    pm = src.copy()
    pm[..., :3] *= pm[..., 3:4]
    pm = (pm[0::2, 0::2] + pm[1::2, 0::2] + pm[0::2, 1::2] + pm[1::2, 1::2]) / 4
    pm[..., :3] /= np.maximum(pm[..., 3:4], 1e-6)
    return pm


def fitsz(src, w, h):
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    while src.shape[1] >= w * 2 and src.shape[0] >= h * 2:
        src = half(src)
    return resize(src, w, h)


def put(dst, src, x, y, alpha=1.0):
    x, y = int(round(x)), int(round(y))
    if alpha < 1.0:
        src = src.copy()
        src[..., 3] *= alpha
    if x < 0:
        src, x = src[:, -x:], 0
    if y < 0:
        src, y = src[-y:], 0
    blit(dst, src, x, y)


def tint(src, col, k=1.0):
    out = src.copy()
    c = hx(col)[:3] if isinstance(col, str) else col
    out[..., :3] *= (c * k)
    return out


def desat(src, amount, dark=1.0):
    out = src.copy()
    lum = (out[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32))[..., None]
    out[..., :3] = (out[..., :3] * (1 - amount) + lum * amount) * dark
    return out


def dilate(m, r):
    H, W = m.shape
    p = np.pad(m, r)
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r + r:
                out = np.maximum(out, p[r + dy:r + dy + H, r + dx:r + dx + W])
    return out


FONT_DIR = sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Roblox\Versions\*\content\fonts")))
FONT_DIR = [d for d in FONT_DIR if os.path.exists(os.path.join(d, "FredokaOne-Regular.ttf"))]
FRED = os.path.join(FONT_DIR[-1], "FredokaOne-Regular.ttf") if FONT_DIR else r"C:\Windows\Fonts\arialbd.ttf"
BSB = os.path.join(FONT_DIR[-1], "BuilderSans-Bold.otf") if FONT_DIR else r"C:\Windows\Fonts\arialbd.ttf"
_TXT = {}


def text(s, size, col="#FFF1D6", font=None, stroke=None, shadow=True):
    font = font or FRED
    key = (s, size, col, font, stroke, shadow)
    if key in _TXT:
        return _TXT[key]
    st = stroke if stroke is not None else max(2, int(round(size * 0.13)))
    m = render_text(s, font, size * 4, pad=st * 4 + 8)
    m = fitsz(np.dstack([np.ones(m.shape + (3,), np.float32), m]), m.shape[1] / 4, m.shape[0] / 4)[..., 3]
    sd = int(max(1, round(size * 0.1))) if shadow else 0
    H, W = m.shape[0] + sd, m.shape[1]
    out = np.zeros((H, W, 4), np.float32)
    o = C["outline"][:3]
    if st:
        dm = dilate(m, st)
        if sd:
            sh = np.zeros((H, W), np.float32)
            sh[sd:sd + m.shape[0]] = dm
            put(out, np.dstack([np.broadcast_to(o, (H, W, 3)), sh * 0.6]), 0, 0)
        layer = np.zeros((H, W, 4), np.float32)
        layer[:m.shape[0], ..., :3] = o
        layer[:m.shape[0], ..., 3] = dm
        put(out, layer, 0, 0)
    layer = np.zeros((H, W, 4), np.float32)
    layer[:m.shape[0], ..., :3] = hx(col)[:3]
    layer[:m.shape[0], ..., 3] = m
    put(out, layer, 0, 0)
    _TXT[key] = out
    return out


def put_text(dst, s, size, cx, y, col="#FFF1D6", font=None, anchor="c", stroke=None):
    t = text(s, size, col, font, stroke)
    x = cx - t.shape[1] / 2 if anchor == "c" else (cx if anchor == "l" else cx - t.shape[1])
    put(dst, t, x, y)
    return t.shape[1], t.shape[0]


def slice9(name, W, H, scale):
    return nine_slice(SP[name], SC[name], int(round(W)), int(round(H)), scale)


# zone table for the mockup (display names from Config/Zones + the new downtown heists)
ZONES = [
    ("zone_bakery", "Butterbun Bakery", "#FF7A6B"),
    ("zone_candy", "Sugarplum Corner Candy Co.", "#FF4FA3"),
    ("zone_trucks", "Food Truck Alley", "#FF9A1F"),
    ("zone_donuts", "Sprinkle Ring Donuts", "#D946EF"),
    ("zone_creamery", "Frosty Paws Creamery", "#4EE0B5"),
    ("zone_cereal", "Crunchtime Cereal Depot", "#FFD23F"),
]
GREY = hx("#B9B2A8")[:3]


def zone_col(i, state):
    c = hx(ZONES[i][2])[:3]
    if state == "restock":
        lum = float(c @ np.array([0.3, 0.59, 0.11]))
        return (c * 0.25 + GREY * 0.75 * (0.8 + 0.2 * lum))
    return c


def draw_ring(dst, i, cx, cy, S, state, frac, label, label_size):
    """cx, cy = groove centre on screen; S = ring width in px."""
    k = S / 128.0
    x0, y0 = cx - RC[0] * k, cy - RC[1] * k
    col = zone_col(i, state)
    if state == "open":
        pulse = fitsz(tint(SP["ring_pulse"], col), 128 * k * 1.1, 128 * k * 1.1)
        put(dst, pulse, cx - RC[0] * k * 1.1, cy - RC[1] * k * 1.1, 0.45)
    bez = fitsz(SP["ring_bezel"], 128 * k, 136 * k)
    if state == "locked":
        bez = desat(bez, 0.35, 0.72)
    put(dst, bez, x0, y0)
    if state != "locked" and frac > 0:
        f = int(round(frac * FRAMES))
        r, c = divmod(f, 8)
        cell = SP["ring_fill_sheet"][r * 128:(r + 1) * 128, c * 128:(c + 1) * 128]
        put(dst, fitsz(tint(cell, col), 128 * k, 128 * k), x0, y0)
    icon = ICONS[ZONES[i][0]]
    isz = S * 0.6
    if state == "locked":
        icon = desat(icon, 0.85, 0.55)
    put(dst, fitsz(icon, isz, isz), cx - isz / 2, cy - isz / 2 - S * 0.01)
    if state == "locked":
        lb = fitsz(SP["lock_badge"], S * 0.36, S * 0.36 * 60 / 56)
        put(dst, lb, cx + S * 0.16, cy + S * 0.12)
    if label:
        lc = {"open": "#FFF1D6", "restock": "#D9CDBC", "locked": "#BFB3A3"}[state]
        put_text(dst, label, label_size, cx, cy + S * 0.47, lc)


def draw_tooltip(dst, cx, y, lines, scale):
    """lines: [(text, size, colour, font)]; y = pointer tip."""
    ts = [text(s, sz, col, f) for s, sz, col, f in lines]
    pad = 14 * scale
    W = max(t.shape[1] for t in ts) + pad * 2
    H = sum(t.shape[0] for t in ts) + pad * 1.4 + 6 * scale
    ptr = fitsz(SP["tooltip_pointer"], 36 * scale * 0.5, 22 * scale * 0.5)
    px0 = min(max(cx - W / 2, 12 * scale), dst.shape[1] - W - 12 * scale)   # clamp inside the screen
    put(dst, slice9("tooltip_wood", W, H, 0.5 * scale), px0, y + ptr.shape[0] - 3 * scale)
    put(dst, ptr, cx - ptr.shape[1] / 2, y)
    yy = y + ptr.shape[0] + pad * 0.5
    for t in ts:
        put(dst, t, px0 + W / 2 - t.shape[1] / 2, yy)
        yy += t.shape[0]


HP_COL = [(0.6, "#45C15A"), (0.3, "#FFD23F"), (0.15, "#FF9A1F"), (0.0, "#E5484D")]


def hp_colour(frac):
    for lim, c in HP_COL:
        if frac > lim:
            return c
    return HP_COL[-1][1]


def draw_hp(dst, cx, y, W, H, hp, trail=None, scale=1.0):
    frac = hp / 100.0
    sc = H / 80.0     # frame source is 80 px tall incl. shadow
    x0 = cx - W / 2
    put(dst, slice9("hp_frame", W, H, sc), x0, y)
    l, t, r, b = [v * sc for v in HP_TRACK_INSET]
    tw, th = W - l - r, H - t - b
    fill = slice9("hp_fill", tw, th, sc)
    if trail and trail > hp:
        tr = tint(fill, "#FFE6CC")
        put(dst, tr[:, :max(1, int(tw * trail / 100.0))], x0 + l, y + t, 0.85)
    put(dst, tint(fill, hp_colour(frac))[:, :max(1, int(tw * frac))], x0 + l, y + t)
    hs = H * 1.25
    put(dst, fitsz(SP["glyph_heart"], hs, hs), x0 - hs * 0.45, y + H * 0.5 - hs * 0.55)
    put_text(dst, "%d / 100" % hp, int(th * 0.82), cx, y + t + th * 0.02, "#FFF1D6")


def draw_backpack_button(dst, x, y, B, count, cap, key_hint):
    put(dst, fitsz(SP["round_button_wood_normal"], B, B), x, y)
    isz = B * 0.66
    put(dst, fitsz(ICONS["pass_backpack"], isz, isz), x + (B - isz) / 2, y + (B - isz) / 2 - B * 0.04)
    f = count / cap
    bn = "badge_red" if f >= 1 else ("badge_orange" if f >= 0.8 else "badge_cream")
    bw, bh = B * 0.56, B * 0.56 * 48 / 72
    put(dst, fitsz(SP[bn], bw, bh), x + B * 0.6, y - B * 0.06)
    put_text(dst, "%d/%d" % (count, cap), int(bh * 0.5), x + B * 0.6 + bw / 2, y - B * 0.06 + bh * 0.1,
             "#3B2314" if bn == "badge_cream" else "#FFF1D6", stroke=0 if bn == "badge_cream" else None)
    put_text(dst, "Backpack", int(B * 0.2), x + B / 2, y + B * 0.86, "#FFFFFF")
    if key_hint:
        kw = B * 0.42
        put(dst, fitsz(SP["badge_cream"], kw, kw * 48 / 72), x - B * 0.04, y + B * 0.58)
        put_text(dst, "B", int(kw * 0.42), x - B * 0.04 + kw / 2, y + B * 0.58 + kw * 0.06, "#3B2314", stroke=0)


ITEMS = [("snack_cookie_choc_icon", "Choc Chip Cookie", "common", 1, 10),
         ("snack_cake_slice_icon", "Layer Cake Slice", "rare", 2, 45),
         ("snack_donut_icon", "Sprinkle Donut", "common", 1, 10)]


def draw_backpack_panel(dst, cx, cy, u, cols, cap=6, confirm_idx=0):
    """u = screen px per 1x design pt. cols = slots per row (6 PC, 3 phone)."""
    slot, gap = 92 * u, 10 * u
    rows = math.ceil(cap / cols)
    gw = cols * slot + (cols - 1) * gap
    W = gw + 56 * u
    SHF = 1.62
    H = 126 * u + rows * (slot * SHF + gap) + 52 * u
    x0, y0 = cx - W / 2, cy - H / 2
    put(dst, slice9("panel_wood", W, H, 0.5 * u), x0, y0)
    hw = min(W * 0.55, 300 * u)
    put(dst, slice9("header_plank", hw, 60 * u, 0.5 * u), cx - hw / 2, y0 - 36 * u)
    put_text(dst, "BACKPACK", int(24 * u), cx, y0 - 30 * u, "#FFF1D6")
    put(dst, fitsz(SP["close_button_normal"], 48 * u, 48 * u), x0 + W - 36 * u, y0 - 14 * u)
    # weight / speed row
    wx = x0 + 28 * u
    wy = y0 + 54 * u
    tw, _ = put_text(dst, "Weight 4 / 6", int(17 * u), wx, wy, "#FFF1D6", anchor="l")
    bx, bw, bh = wx + tw + 12 * u, gw - tw - 150 * u, 20 * u
    put(dst, slice9("progress_bar_bg", bw, bh, 0.5 * u), bx, wy + 3 * u)
    put(dst, slice9("progress_bar_fill_gold", bw, bh, 0.5 * u)[:, :int(bw * 4 / 6)], bx, wy + 3 * u)
    put_text(dst, "Speed 80%", int(15 * u), x0 + W - 28 * u, wy + 1 * u, "#FFE58C", font=BSB, anchor="r")
    # slot grid: each item spans `weight` slots (capacity is weight-based, SPEC 3.4)
    gx, gy = x0 + 28 * u, y0 + 92 * u
    sh = slot * SHF
    pos = 0
    for n, (ic, name, rar, wgt, val) in enumerate(ITEMS):
        r, c = divmod(pos, cols)
        span = min(wgt, cols - c)
        tx, ty = gx + c * (slot + gap), gy + r * (sh + gap)
        tw_ = span * slot + (span - 1) * gap
        put(dst, slice9("rarity_frame_" + rar, tw_, sh, 0.5 * u * 0.8), tx, ty)
        isz = slot * 0.56
        put(dst, fitsz(ICONS[ic], isz, isz), tx + tw_ / 2 - isz / 2, ty + 9 * u)
        # name: wrap to two lines inside the tile
        fs = int(11.5 * u)
        words, lines, cur = name.split(" "), [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if cur and text(t, fs, "#3B2314", BSB, 0).shape[1] > tw_ - 14 * u:
                lines.append(cur)
                cur = wd
            else:
                cur = t
        lines.append(cur)
        ly = ty + slot * 0.66
        for ln in lines[:2]:
            _, lh = put_text(dst, ln, fs, tx + tw_ / 2, ly, "#3B2314", font=BSB, stroke=0)
            ly += lh * 0.82
        ci = 15 * u
        vt = text(str(val), int(14 * u), "#FFE58C")
        vy = ty + slot * 1.02
        vx = tx + tw_ / 2 - (ci + 3 * u + vt.shape[1]) / 2
        put(dst, fitsz(ICONS["currency_crumbs"], ci, ci), vx, vy + 1 * u)
        put(dst, vt, vx + ci + 3 * u, vy - 2 * u)
        dbw, dbh = min(tw_ - 16 * u, 76 * u), 30 * u
        btn = "button_red_pressed" if n == confirm_idx else "button_red_normal"
        put(dst, slice9(btn, dbw, dbh, 0.5 * u * 0.7), tx + tw_ / 2 - dbw / 2, ty + sh - dbh - 10 * u)
        put_text(dst, "Sure?" if n == confirm_idx else "Drop", int(13 * u), tx + tw_ / 2,
                 ty + sh - dbh - 7 * u + (2 * u if n == confirm_idx else 0), "#FFFFFF")
        pos += wgt
    while pos < cap:
        r, c = divmod(pos, cols)
        tx, ty = gx + c * (slot + gap), gy + r * (sh + gap)
        put(dst, slice9("panel_inner", slot, sh, 0.5 * u * 0.7), tx, ty)
        put_text(dst, "empty", int(12 * u), tx + slot / 2, ty + sh / 2 - 8 * u, "#B47442", font=BSB, stroke=0)
        pos += 1
    fy = gy + rows * (sh + gap) + 4 * u
    ci = 20 * u
    put(dst, fitsz(ICONS["currency_crumbs"], ci, ci), x0 + 28 * u, fy)
    put_text(dst, "Total 65", int(18 * u), x0 + 28 * u + ci + 6 * u, fy - 1 * u, "#FFE58C", anchor="l")
    put_text(dst, "Drop asks twice  ·  B / X / tap outside to close", int(12 * u), x0 + W - 28 * u, fy + 3 * u,
             "#FFF1D6", font=BSB, anchor="r", stroke=0)


def dim(dst, a=0.45):
    dst[..., :3] *= (1 - a)


def clone_rows(img, x0, x1, ys, yd, h):
    img[yd:yd + h, x0:x1] = img[ys:ys + h, x0:x1].copy()


# --- scene builders ------------------------------------------------------------------------

RING_STATES = [("open", 0.86, "1:04"), ("open", 0.93, "2:31"), ("restock", 0.40, "0:54"),
               ("restock", 0.72, "0:21"), ("locked", 0.0, "Lv 5"), ("locked", 0.0, "Lv 6")]


def pc_base():
    img = load_img(os.path.join(REPO, "docs", "progress", "20_ui_hud.jpg"))       # 1446 x 841
    # old zone board: right part <- facade below it; left strip (above the Shop button) tiled upward
    clone_rows(img, 108, 480, 222, 64, 158)
    for yd in range(64, 222, 46):
        clone_rows(img, 8, 108, 222, yd, min(46, 222 - yd))
    # Bag pill + top health bar: sky per column above the hedge line, hedge copied from just below
    img[128:208, 540:915] = img[130:131, 540:915]
    clone_rows(img, 540, 915, 226, 208, 20)
    return img


def phone_base(up=2):
    img = load_img(os.path.join(REPO, "docs", "progress", "23_ui_phone_hud.jpg"))  # 627 x 288
    clone_rows(img, 46, 200, 6, 56, 52)          # old zone board
    clone_rows(img, 258, 380, 104, 76, 28)       # Bag pill + health bar -> street
    return resize(img, img.shape[1] * up, img.shape[0] * up)


def pc_hud(img, hp=12, trail=24, tooltip=True, layout="row"):
    S, pitch = 58, 74
    if layout == "row":
        x, y = 26 + S / 2, 82 + RC[1] * S / 128
        for i, (st, fr, lab) in enumerate(RING_STATES):
            draw_ring(img, i, x + i * pitch, y, S, st, fr, lab, 15)
        if tooltip:
            draw_tooltip(img, x + pitch, y + S * 0.47 + 22,
                         [("Sugarplum Corner Candy Co.", 16, "#FFF1D6", FRED), ("Open  2:31", 15, "#8FE38A", BSB)], 2.0)
    else:   # alt: 3x2 tray
        tw, th = 3 * pitch + 22, 2 * (S + 30) + 18
        put(img, slice9("panel_wood", tw, th, 0.35), 18, 74)
        for i, (st, fr, lab) in enumerate(RING_STATES):
            r, c = divmod(i, 3)
            draw_ring(img, i, 18 + 11 + S / 2 + 8 + c * pitch, 74 + 12 + RC[1] * S / 128 + r * (S + 30), S, st, fr,
                      lab, 14)
    draw_backpack_button(img, 24, 588, 82, 4, 6, True)
    draw_hp(img, img.shape[1] / 2, img.shape[0] - 74, 380, 54, hp, trail)


def phone_hud(img, up=2, hp=78, tooltip=True, layout="row", count=6):
    S, pitch = 27 * up, 31 * up
    if layout == "row":
        x, y = 52 * up + S / 2, 54 * up + RC[1] * S / 128
        for i, (st, fr, lab) in enumerate(RING_STATES):
            draw_ring(img, i, x + i * pitch, y, S, st, fr, lab, int(9 * up))
        if tooltip:
            draw_tooltip(img, x + 4 * pitch, y + S * 0.47 + 10 * up,
                         [("Frosty Paws Creamery", int(9.5 * up), "#FFF1D6", FRED),
                          ("Unlocks at Den lvl 5", int(9 * up), "#FFE58C", BSB)], up * 0.9)
    draw_backpack_button(img, 584 * up, 96 * up, 36 * up, count, 6, False)
    draw_hp(img, img.shape[1] / 2 - 10 * up, img.shape[0] - 25 * up, 150 * up, 21 * up, hp, None)


def label_bar(canvas, y, s, x=24):
    put_text(canvas, s, 22, x, y, "#FFF1D6", anchor="l")


def closeups(canvas, x, y, w):
    """State legend: rings at 2x + health colour ranges."""
    put_text(canvas, "Ring states (close-up)", 20, x, y, "#FFF1D6", anchor="l")
    S = 96
    rows = [(0, "open", 0.86, "OPEN: counts down, pulses"),
            (2, "restock", 0.40, "RESTOCK: grey, fills up"),
            (4, "locked", 0.0, "LOCKED: dim + lock")]
    yy = y + 40
    for i, st, fr, cap in rows:
        draw_ring(canvas, i, x + S / 2 + 6, yy + RC[1] * S / 128, S, st, fr, None, 0)
        put_text(canvas, cap, 15, x + S + 22, yy + 36, "#FFF1D6", font=BSB, anchor="l", stroke=2)
        yy += S + 22
    put_text(canvas, "Health fill: solid colour per range", 18, x, yy + 4, "#FFF1D6", anchor="l")
    yy += 40
    for hp in (88, 47, 22, 9):
        draw_hp(canvas, x + 40 + 130, yy, 260, 38, hp, hp + 12 if hp < 30 else None)
        yy += 50
    put_text(canvas, "Trailing cream segment = recent damage", 14, x, yy + 2, "#D9CDBC", font=BSB, anchor="l",
             stroke=2)


def zone_strip(canvas, x, y):
    S = 84
    for i in range(6):
        cx = x + i * 150 + 75
        draw_ring(canvas, i, cx, y + RC[1] * S / 128, S, "open", 1.0, None, 0)
        nm = ["Butterbun", "Sugarplum", "Food Trucks", "Sprinkle Ring", "Frosty Paws", "Crunchtime"][i]
        put_text(canvas, nm, 14, cx, y + S + 4, "#FFF1D6", font=BSB, stroke=2)


def compose(alt=False):
    W = 1446
    pc = pc_base()
    pc_hud(pc, layout="alt" if alt else "row")
    ph = phone_base()
    phone_hud(ph, layout="row")
    pcb = pc_base()
    pc_hud(pcb, hp=64, trail=None, tooltip=False, layout="alt" if alt else "row")
    dim(pcb)
    draw_backpack_panel(pcb, pcb.shape[1] / 2, pcb.shape[0] / 2 + 10, 1.25, 6)
    phb = phone_base()
    phone_hud(phb, tooltip=False, count=4)
    dim(phb)
    draw_backpack_panel(phb, phb.shape[1] / 2, phb.shape[0] / 2 + 22, 1.42, 6)

    php = fitsz(ph, 1004, 461)
    pcb_s = fitsz(pcb, 700, 407)
    phb_s = fitsz(phb, 700, 321)
    H = 64 + 841 + 50 + 461 + 50 + 140 + 50 + 407 + 40
    canvas = np.zeros((H, W, 4), np.float32)
    canvas[..., :3] = hx("#2B1A10")[:3]
    canvas[..., 3] = 1
    title = "HUD v2 mockup%s: zone rings, Backpack button, bottom health bar" % (" (ALT: 3x2 ring tray)" if alt else "")
    put_text(canvas, title, 26, 24, 16, "#FFE58C", anchor="l")
    y = 64
    put(canvas, pc, 0, y)
    y += 841 + 10
    label_bar(canvas, y, "Phone landscape (844 x 390 pt class)  ·  tooltip on a locked ring  ·  backpack FULL 6/6")
    y += 40
    put(canvas, php, 16, y)
    closeups(canvas, 1040, y, 400)
    y += 461 + 10
    label_bar(canvas, y, "Zone colours (OPEN, full)")
    y += 40
    zone_strip(canvas, 16, y)
    y += 140 + 10
    label_bar(canvas, y, "Backpack panel open: PC (left), phone (right)  ·  capacity is weight, a Rare fills 2 slots")
    y += 40
    put(canvas, pcb_s, 16, y)
    put(canvas, phb_s, 16 + 700 + 14, y + 40)
    return canvas


def main():
    global SP, SC, ICONS
    sp, sc = build_sprites()
    if not MOCK:
        return
    SP, SC = dict(sp), dict(sc)
    meta = json.load(open(os.path.join(SPR, "slices.json")))
    for e in meta["sprites"]:
        n = e["file"][:-4]
        SP[n] = load_img(os.path.join(SPR, e["file"]))
        SC[n] = e["sliceCenter"]
    ICONS = {}
    for n in ["zone_bakery", "zone_candy", "zone_trucks", "zone_donuts", "zone_creamery", "zone_cereal",
              "pass_backpack", "currency_crumbs", "snack_cookie_choc_icon", "snack_cake_slice_icon",
              "snack_donut_icon"]:
        ICONS[n] = load_img(os.path.join(out_root, "icons", "256", n + ".png"))
    for alt in (False, True):
        cv = compose(alt)
        suf = "_alt" if alt else ""
        p1 = os.path.join(REPO, "docs", "progress", "33_hud_rings_mockup%s.png" % suf)
        os.makedirs(os.path.join(out_root, "mockups"), exist_ok=True)
        p2 = os.path.join(out_root, "mockups", "hud_rings_mockup%s.png" % suf)
        write_png(p1, cv)
        write_png(p2, cv)
        print("HUD_MOCKUP", p1)
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)


SP, SC, ICONS = {}, {}, {}
main()
