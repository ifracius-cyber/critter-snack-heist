"""Critter Snack Heist: character-power VFX kit (PLAYBOOK 5, owner decision 2026-12-06).

    blender --background --factory-startup --python build_vfx_kit.py -- --out <repo>/Assets/vfx
            [--preview <repo>/Assets/blender/out/previews/vfx_contact.png]

Everything is white/grayscale on transparent alpha so Roblox tints it per role, species
and Power Level tier (gray/blue/purple/gold). Textures are drawn procedurally with numpy
(bundled with Blender) and saved through Blender as straight-alpha RGBA PNGs.

Flipbooks: 1024x1024, Grid4x4 (16 frames of 256x256, left->right, top->bottom).
Singles: 512x512. Meshes: FBX in <out>/meshes/ (same export settings as the prop kit).
Motifs are original and cute (paw, leaf, acorn, stars). No real-world occult symbols.
"""

import math
import os
import sys

import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

FRAME = 256
GRID = 4
SINGLE = 512


# ----------------------------------------------------------------- shape helpers (numpy)

def grid(n):
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xs + 0.5) / n * 2.0 - 1.0
    y = 1.0 - (ys + 0.5) / n * 2.0          # array row 0 = top, y up
    return x, y


def smoothstep(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _rot(x, y, cx, cy, ang):
    dx, dy = x - cx, y - cy
    c, s = math.cos(-ang), math.sin(-ang)
    return dx * c - dy * s, dx * s + dy * c


def ellipse(x, y, cx, cy, rx, ry, soft=0.015):
    d = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
    s = soft / min(rx, ry)
    return 1.0 - smoothstep(1.0 - s, 1.0 + s, d)


def paw(x, y, cx, cy, size, ang=0.0):
    """Paw print pointing +y (toes up) before rotation by `ang`."""
    u, v = _rot(x, y, cx, cy, ang)
    s = size
    m = ellipse(u, v, 0.0, -0.22 * s, 0.42 * s, 0.34 * s)
    for tx, ty in ((-0.43, 0.2), (-0.15, 0.44), (0.15, 0.44), (0.43, 0.2)):
        m = np.maximum(m, ellipse(u, v, tx * s, ty * s, 0.15 * s, 0.19 * s))
    return m


def leaf(x, y, cx, cy, size, ang=0.0):
    u, v = _rot(x, y, cx, cy, ang)
    s = size
    big, off = 0.6 * s, 0.36 * s
    a = ellipse(u, v, -off, 0.0, big, big)
    b = ellipse(u, v, off, 0.0, big, big)
    m = np.minimum(a, b)
    rib = np.exp(-(u / (0.025 * s + 1e-6)) ** 2) * (np.abs(v) < 0.4 * s)
    return np.clip(m - 0.45 * rib * m, 0.0, 1.0)


def acorn(x, y, cx, cy, size, ang=0.0):
    u, v = _rot(x, y, cx, cy, ang)
    s = size
    nut = ellipse(u, v, 0.0, -0.12 * s, 0.3 * s, 0.38 * s)
    cap = ellipse(u, v, 0.0, 0.2 * s, 0.4 * s, 0.18 * s)
    stem = ellipse(u, v, 0.0, 0.42 * s, 0.05 * s, 0.1 * s)
    m = np.maximum(np.maximum(nut, cap), stem)
    seam = np.exp(-((v - 0.08 * s) / (0.025 * s)) ** 2) * (np.abs(u) < 0.33 * s)
    return np.clip(m - 0.5 * seam * m, 0.0, 1.0)


def star5(x, y, cx, cy, size, ang=0.0, soft=0.02):
    u, v = _rot(x, y, cx, cy, ang)
    r = np.sqrt(u * u + v * v)
    th = np.arctan2(v, u) - math.pi / 2.0
    edge = size * (0.42 + 0.58 * ((np.cos(5.0 * th) + 1.0) / 2.0) ** 2.2)
    return 1.0 - smoothstep(edge - soft, edge + soft, r)


def sparkle4(x, y, cx, cy, size):
    dx, dy = np.abs(x - cx), np.abs(y - cy)
    r = np.sqrt(dx * dx + dy * dy)
    core = np.exp(-(r / (0.22 * size)) ** 2)
    arm_a = np.exp(-dx / (0.045 * size)) * np.clip(1.0 - dy / size, 0.0, 1.0) ** 2
    arm_b = np.exp(-dy / (0.045 * size)) * np.clip(1.0 - dx / size, 0.0, 1.0) ** 2
    return np.clip(np.maximum(core, np.maximum(arm_a, arm_b)), 0.0, 1.0)


def ring(r, radius, width):
    return np.exp(-((r - radius) / width) ** 2)


def seg_dist(x, y, a, b):
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    t = np.clip(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy + 1e-9), 0.0, 1.0)
    return np.sqrt((x - ax - t * vx) ** 2 + (y - ay - t * vy) ** 2)


def ease_out(t):
    return 1.0 - (1.0 - t) ** 3


def edge_fade(x, y):
    """Force alpha to zero at the frame border so neighbouring frames never bleed."""
    r = np.maximum(np.abs(x), np.abs(y))
    return 1.0 - smoothstep(0.9, 0.99, r)


# ----------------------------------------------------------------- effects (one frame)

def fx_charge_swirl(x, y, i):
    t = i / 15.0
    r = np.sqrt(x * x + y * y)
    th = np.arctan2(y, x)
    arms = np.cos(3.0 * (th + 5.5 * r) - t * math.pi * 3.0)
    spiral = smoothstep(0.55, 1.0, arms)
    rmax = 0.95 - 0.45 * t
    env = smoothstep(0.04, 0.2, r) * (1.0 - smoothstep(rmax - 0.2, rmax, r))
    core = np.exp(-(r / (0.06 + 0.14 * t)) ** 2) * (0.2 + 0.8 * t)
    return np.clip(spiral * env * (0.35 + 0.65 * t) + core, 0.0, 1.0)


def fx_sparkle_motes(x, y, i):
    rng = np.random.RandomState(7)
    t = i / 16.0
    out = np.zeros_like(x)
    for _ in range(7):
        x0, y0 = rng.uniform(-0.65, 0.65), rng.uniform(-0.7, 0.3)
        ph, size = rng.uniform(0, 1), rng.uniform(0.2, 0.34)
        life = (t + ph) % 1.0
        bright = math.sin(math.pi * life) ** 2
        out = np.maximum(out, sparkle4(x, y, x0, y0 + 0.4 * life, size * (0.6 + 0.4 * bright)) * bright)
    return out


def fx_star_burst(x, y, i):
    t = i / 15.0
    r = np.sqrt(x * x + y * y)
    out = np.exp(-(r / 0.28) ** 2) * max(0.0, 1.0 - 3.0 * t)
    dist = 0.08 + 0.72 * ease_out(t)
    size = 0.15 * (1.0 - 0.5 * t)
    fade = (1.0 - t) ** 1.2
    for k in range(7):
        a = 2.0 * math.pi * k / 7.0 + 0.3
        out = np.maximum(out, star5(x, y, dist * math.cos(a), dist * math.sin(a), size, ang=t * math.pi) * fade)
    return out


def fx_energy_ring(x, y, i):
    t = i / 15.0
    r = np.sqrt(x * x + y * y)
    radius = 0.12 + 0.78 * ease_out(t)
    width = 0.06 * (1.0 - 0.6 * t) + 0.012
    fade = (1.0 - t) ** 1.5
    return np.clip((ring(r, radius, width) + 0.3 * ring(r, radius * 0.85, width * 2.5)) * fade, 0.0, 1.0)


def rune_circle(x, y, rot_outer=0.0, pulse=1.0):
    r = np.sqrt(x * x + y * y)
    out = np.zeros_like(x)
    for rad in (0.95, 0.73, 0.38):
        out = np.maximum(out, ring(r, rad, 0.012))
    for k in range(12):                                  # outer band: 12 paws (period 30 deg)
        a = rot_outer + 2.0 * math.pi * k / 12.0
        out = np.maximum(out, paw(x, y, 0.84 * math.cos(a), 0.84 * math.sin(a), 0.075, a - math.pi / 2.0))
    for k in range(24):                                  # dot ring (period 15 deg)
        a = rot_outer + 2.0 * math.pi * (k + 0.5) / 24.0
        out = np.maximum(out, ellipse(x, y, 0.665 * math.cos(a), 0.665 * math.sin(a), 0.014, 0.014))
    inner = np.zeros_like(x)
    for k in range(6):                                   # leaf / acorn band
        a = 2.0 * math.pi * k / 6.0 + math.pi / 2.0
        fn = leaf if k % 2 == 0 else acorn
        inner = np.maximum(inner, fn(x, y, 0.555 * math.cos(a), 0.555 * math.sin(a), 0.15, a - math.pi / 2.0))
    for k in range(3):                                   # centre: three-leaf sprout
        a = 2.0 * math.pi * k / 3.0 + math.pi / 2.0
        inner = np.maximum(inner, leaf(x, y, 0.15 * math.cos(a), 0.15 * math.sin(a), 0.2, a - math.pi / 2.0))
    out = np.maximum(out, inner * pulse)
    return np.clip(out, 0.0, 1.0)


def fx_rune_circle_spin(x, y, i):
    return rune_circle(x, y, rot_outer=-(i / 16.0) * (2.0 * math.pi / 12.0),
                       pulse=0.8 + 0.2 * math.cos(2.0 * math.pi * i / 16.0))


def fx_paw_fade(x, y, i):
    t = i / 15.0
    s = 0.75 * (1.0 + 0.12 * t)
    r = np.sqrt(x * x + y * y)
    halo = np.exp(-(r / 0.6) ** 2) * 0.25
    return np.clip((np.maximum(paw(x, y, 0.0, 0.02, s), halo)) * (1.0 - t) ** 1.3, 0.0, 1.0)


def fx_energy_wisp(x, y, i):
    t = i / 16.0
    out = np.zeros_like(x)
    for x0, base, height, amp, ph, gain in ((0.0, -0.8, 1.55, 0.13, 0.0, 1.0), (0.18, -0.7, 1.0, 0.09, 0.4, 0.6),
                                            (-0.2, -0.72, 1.1, 0.1, 0.7, 0.55)):
        v = (y - base) / height
        inside = (v >= 0.0) & (v <= 1.0)
        vc = np.clip(v, 0.0, 1.0)
        xc = x0 + amp * np.sin(2.0 * math.pi * (1.3 * vc - t - ph)) * vc
        w = 0.15 * (1.0 - vc) ** 0.7 * smoothstep(0.0, 0.18, vc) + 0.004
        flick = 0.85 + 0.15 * math.sin(2.0 * math.pi * (t + ph))
        out = np.maximum(out, np.exp(-((x - xc) / w) ** 2) * (1.0 - vc) ** 0.5 * inside * gain * flick)
    r_base = np.sqrt(x * x + (y + 0.78) ** 2)
    return np.clip(np.maximum(out, np.exp(-(r_base / 0.22) ** 2) * 0.5), 0.0, 1.0)


def fx_spark_crackle(x, y, i):
    rng = np.random.RandomState(100 + i)
    out = np.zeros_like(x)
    for _ in range(3):
        a = rng.uniform(0, 2 * math.pi)
        length = rng.uniform(0.5, 0.85)
        start = (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1))
        pts = [start]
        for k in range(1, 8):
            d = length * k / 7.0
            jit = rng.uniform(-0.09, 0.09)
            pts.append((start[0] + d * math.cos(a) - jit * math.sin(a), start[1] + d * math.sin(a) + jit * math.cos(a)))
        segs = list(zip(pts[:-1], pts[1:]))
        mid = pts[4]
        b = a + rng.choice((-1.0, 1.0)) * rng.uniform(0.5, 0.9)
        segs.append((mid, (mid[0] + 0.22 * math.cos(b), mid[1] + 0.22 * math.sin(b))))
        d = np.min(np.stack([seg_dist(x, y, p, q) for p, q in segs]), axis=0)
        out = np.maximum(out, np.exp(-(d / 0.012) ** 2) + 0.35 * np.exp(-(d / 0.05) ** 2))
    r = np.sqrt(x * x + y * y)
    return np.clip(np.maximum(out, np.exp(-(r / 0.15) ** 2) * 0.6) * rng.uniform(0.7, 1.0), 0.0, 1.0)


# ----------------------------------------------------------------- singles

def single_glow(x, y):
    r = np.sqrt(x * x + y * y)
    return np.exp(-(r * r) / (2.0 * 0.3 ** 2)) * (1.0 - smoothstep(0.85, 1.0, r))


def single_streak(x, y):
    u = (x + 1.0) / 2.0                     # 0 at the head (left) .. 1 at the tail (right)
    across = 0.6 * np.exp(-(y / 0.32) ** 2) + 0.4 * np.exp(-(y / 0.07) ** 2)
    along = smoothstep(0.0, 0.06, u) * (1.0 - u) ** 0.6
    return np.clip(across * along, 0.0, 1.0)


def single_rune(x, y):
    return rune_circle(x, y)


def single_paw(x, y):
    return paw(x, y, 0.0, 0.02, 0.8)


# ----------------------------------------------------------------- shading (luminance + alpha)
# Every texture carries two channels: LUMINANCE (RGB, grayscale, full tonal range: hot
# white core -> grey falloff) and ALPHA (coverage incl. soft glow halo). Roblox `Color`
# multiplies the RGB, so the tint stays strongest in the core and dims in the halo.

def blur(a, sigma):
    """Gaussian blur via FFT (frames are edge-faded, so wrap-around is harmless)."""
    if sigma <= 0.0:
        return a
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    g = np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=a.shape).astype(np.float32)


def vnoise(x, y, freq, seed):
    rng = np.random.RandomState(seed)
    lat = rng.rand(freq, freq).astype(np.float32)
    u = (x + 1.0) * 0.5 * freq
    v = (y + 1.0) * 0.5 * freq
    i0 = np.floor(u).astype(np.int64)
    j0 = np.floor(v).astype(np.int64)
    fu = u - i0
    fv = v - j0
    fu = fu * fu * (3 - 2 * fu)
    fv = fv * fv * (3 - 2 * fv)
    i0 %= freq
    j0 %= freq
    i1 = (i0 + 1) % freq
    j1 = (j0 + 1) % freq
    a = lat[j0, i0] * (1 - fu) + lat[j0, i1] * fu
    b = lat[j1, i0] * (1 - fu) + lat[j1, i1] * fu
    return a * (1 - fv) + b * fv


def fbm(x, y, seed, base=4, octaves=4):
    out = np.zeros_like(x)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * vnoise(x, y, base * (2 ** o), seed + o * 31)
        tot += amp
        amp *= 0.5
    return out / tot


def looped_noise(x, y, i, seed, base=4, frames=16):
    """Noise that animates and loops over 16 frames (cross-fade of two fields)."""
    w = 0.5 - 0.5 * math.cos(2.0 * math.pi * i / frames)
    return fbm(x, y, seed, base) * (1.0 - w) + fbm(x, y, seed + 500, base) * w


def shade(m, n, noise=None):
    """Mask -> (luminance, alpha). n = pixel size of the image (256 frame / 512 single)."""
    k = n / 256.0
    glow = blur(m, 5.0 * k)
    halo = blur(m, 15.0 * k)
    inner = blur(m, 3.0 * k) * m                         # thick centres -> hot core
    rim = np.clip(m - blur(m, 2.0 * k), 0.0, 1.0)        # inner rim highlight along edges
    lum = 0.2 + 0.8 * np.clip(inner, 0.0, 1.0) ** 0.8 + 0.35 * rim
    alpha = m + 0.9 * glow + 0.55 * halo
    if noise is not None:
        lum = lum * (0.82 + 0.18 * noise)
        alpha = alpha * (0.8 + 0.2 * noise)              # varied opacity, wispy breakup
    return np.clip(lum, 0.0, 1.0).astype(np.float32), np.clip(alpha, 0.0, 1.0).astype(np.float32)


# magical gradient for the *_color variants: deep violet -> blue -> cyan -> white core
GRADIENT = ((0.0, (0.28, 0.06, 0.55)), (0.35, (0.45, 0.25, 1.0)), (0.62, (0.3, 0.75, 1.0)),
            (0.85, (0.8, 0.97, 1.0)), (1.0, (1.0, 1.0, 1.0)))


def gradient_map(lum):
    out = np.zeros(lum.shape + (3,), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(lum, [p for p, _ in GRADIENT], [col[c] for _, col in GRADIENT])
    return out


# ----------------------------------------------------------------- image IO

def to_rgba(lum, alpha):
    return np.dstack([lum, lum, lum, alpha]).astype(np.float32)


def to_rgba_color(lum, alpha):
    return np.dstack([gradient_map(lum), alpha]).astype(np.float32)


def save_png(rgba_top_down, path):
    h, w = rgba_top_down.shape[:2]
    name = os.path.splitext(os.path.basename(path))[0]
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    try:
        img.alpha_mode = "STRAIGHT"
    except (AttributeError, TypeError):
        pass
    img.pixels.foreach_set(np.ascontiguousarray(rgba_top_down[::-1]).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def flipbook(fn, motion=False, turb=0.0, seed=1):
    """Render 16 frames -> (lum sheet, alpha sheet). `motion` smears the previous
    sub-frames behind the shape (motion streaks); `turb` warps coords with looping noise."""
    x, y = grid(FRAME)
    fade = edge_fade(x, y)
    lum_s = np.zeros((FRAME * GRID, FRAME * GRID), dtype=np.float32)
    alp_s = np.zeros_like(lum_s)
    for i in range(GRID * GRID):
        nz = looped_noise(x, y, i, seed)
        if turb > 0.0:
            xd = x + turb * (looped_noise(x, y, i, seed + 7, 3) - 0.5) * 2.0
            yd = y + turb * (looped_noise(x, y, i, seed + 13, 3) - 0.5) * 2.0
        else:
            xd, yd = x, y
        m = fn(xd, yd, i)
        if motion:
            for back, wgt in ((0.3, 0.55), (0.6, 0.32), (0.9, 0.16)):
                if i - back >= 0.0:
                    m = np.maximum(m, wgt * fn(xd, yd, i - back))
        lum, alpha = shade(m, FRAME, nz)
        row, col = divmod(i, GRID)
        sl = (slice(row * FRAME, (row + 1) * FRAME), slice(col * FRAME, (col + 1) * FRAME))
        lum_s[sl] = lum
        alp_s[sl] = alpha * fade
    return lum_s, alp_s


def single(fn, seed=3):
    x, y = grid(SINGLE)
    return shade(fn(x, y), SINGLE, fbm(x, y, seed))


def single_streak_shaded(seed=5):
    """Beam/trail: hot thin core line, soft body, wispy stretched noise, fades to the tail."""
    x, y = grid(SINGLE)
    u = (x + 1.0) / 2.0
    along = smoothstep(0.0, 0.06, u) * (1.0 - u) ** 0.6
    wisps = fbm(x * 0.25, y * 3.0, seed, base=4)                 # stretched along U
    body = np.exp(-(y / 0.32) ** 2) * (0.55 + 0.45 * wisps)
    core = np.exp(-(y / 0.06) ** 2)
    alpha = np.clip((0.65 * body + 0.6 * core) * along, 0.0, 1.0)
    lum = np.clip(0.25 + 0.55 * np.exp(-(y / 0.2) ** 2) * wisps + 0.75 * core, 0.0, 1.0) * (0.6 + 0.4 * along)
    return lum.astype(np.float32), alpha.astype(np.float32)


def single_glow_shaded():
    x, y = grid(SINGLE)
    r = np.sqrt(x * x + y * y)
    alpha = np.exp(-(r * r) / (2.0 * 0.3 ** 2)) * (1.0 - smoothstep(0.85, 1.0, r))
    lum = 0.3 + 0.7 * np.exp(-(r / 0.22) ** 2)                    # white-hot centre, grey falloff
    return lum.astype(np.float32), alpha.astype(np.float32)


FLIPBOOKS = [
    # name, fn, motion streaks, turbulence, description
    ("vfx_charge_swirl", fx_charge_swirl, True, 0.05, "energy spiral tightening and brightening, motion-streaked arms (play once)"),
    ("vfx_sparkle_motes", fx_sparkle_motes, True, 0.0, "twinkling 4-point motes drifting up with short trails (loops)"),
    ("vfx_star_burst", fx_star_burst, True, 0.0, "flash + 7 stars flying out with streaks, fading (play once)"),
    ("vfx_energy_ring", fx_energy_ring, True, 0.03, "ring expanding, thinning and fading, wispy edge (play once)"),
    ("vfx_rune_circle_spin", fx_rune_circle_spin, False, 0.0, "ground rune ring, outer paw band turns 30 deg per loop, inner pulses (loops)"),
    ("vfx_paw_print_fade", fx_paw_fade, False, 0.015, "glowing paw print fading out with a slight grow (play once)"),
    ("vfx_energy_wisp", fx_energy_wisp, False, 0.08, "three flickering, turbulent energy tendrils rising (loops)"),
    ("vfx_spark_crackle", fx_spark_crackle, False, 0.0, "small jagged spark crackles, new shape each frame (loops)"),
]
SINGLES = [
    ("vfx_streak", "beam/trail: hot core line, wispy body, fades toward the tail (U=1)"),
    ("vfx_glow_soft", "radial glow, white-hot centre with grey falloff"),
    ("vfx_rune_circle", "static rune ring (paw / leaf / acorn motifs) with glow halo"),
    ("vfx_paw_print", "single paw print, hot centre, rim highlight, halo"),
]


# ----------------------------------------------------------------- mesh textures

def ring_texture(n=512, seed=11):
    """vfx_charge_ring_Color: U around the ring, V inner(0)->outer(1). Emissive body
    gradient + fresnel-like bright inner/outer edges + streaks running around."""
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    u = (xs + 0.5) / n
    v = 1.0 - (ys + 0.5) / n
    edge = np.exp(-(v / 0.09) ** 2) + np.exp(-((1.0 - v) / 0.09) ** 2)
    body = 0.3 + 0.35 * np.sin(math.pi * v)
    xx, yy = u * 2.0 - 1.0, v * 2.0 - 1.0
    streak = fbm(xx * 0.3, yy * 4.0, seed, base=4)          # tileable along U (lattice wraps)
    lum = np.clip(body * (0.7 + 0.3 * streak) + 0.85 * edge, 0.0, 1.0)
    alpha = np.clip(0.3 + 0.25 * np.sin(math.pi * v) * streak + 0.7 * edge, 0.0, 1.0)
    return lum.astype(np.float32), alpha.astype(np.float32)


def disc_texture(n=512):
    """vfx_rune_disc_Color: planar UVs, radial emissive gradient + bright fresnel-like rim."""
    x, y = grid(n)
    r = np.sqrt(x * x + y * y)
    inside = 1.0 - smoothstep(0.98, 1.0, r)
    rim = np.exp(-((r - 0.93) / 0.05) ** 2)
    centre = np.exp(-(r / 0.4) ** 2)
    lum = np.clip(0.25 + 0.55 * centre + 0.8 * rim, 0.0, 1.0) * inside
    alpha = np.clip(0.15 + 0.35 * centre + 0.85 * rim, 0.0, 1.0) * inside
    return lum.astype(np.float32), alpha.astype(np.float32)


# ----------------------------------------------------------------- meshes

def _mesh_object(name, verts, faces, uvs):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    uv = me.uv_layers.new(name="UVMap")
    flat = []
    for poly in me.polygons:
        for li in poly.loop_indices:
            flat.extend(uvs[me.loops[li].vertex_index])
    uv.data.foreach_set("uv", flat)
    try:
        me.shade_flat()
    except AttributeError:
        pass
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_charge_ring(segments=48, inner=0.8, outer=1.0):
    """Flat ring in XY facing +Z (Roblox +Y after export). U around, V inner(0)->outer(1).
    3 radial loops x 48 segments = 192 tris. Seam column duplicated for clean UVs."""
    radii = (inner, (inner + outer) / 2.0, outer)
    verts, uvs = [], []
    for k in range(segments + 1):
        a = 2.0 * math.pi * k / segments
        for j, rr in enumerate(radii):
            verts.append((rr * math.cos(a), rr * math.sin(a), 0.0))
            uvs.append((k / float(segments), j / 2.0))
    faces = []
    for k in range(segments):
        for j in range(2):
            a0, a1 = k * 3 + j, (k + 1) * 3 + j
            faces.append((a0, a1, a1 + 1, a0 + 1))
    return _mesh_object("vfx_charge_ring", verts, faces, uvs)


def make_rune_disc(segments=32, radius=1.0):
    """Flat disc facing +Z, planar UVs (0..1 across the diameter) for vfx_rune_circle."""
    verts, uvs = [(0.0, 0.0, 0.0)], [(0.5, 0.5)]
    for k in range(segments):
        a = 2.0 * math.pi * k / segments
        verts.append((radius * math.cos(a), radius * math.sin(a), 0.0))
        uvs.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
    faces = [(0, 1 + k, 1 + (k + 1) % segments) for k in range(segments)]
    return _mesh_object("vfx_rune_disc", verts, faces, uvs)


def triangulate(obj):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    return len(obj.data.polygons)


# ----------------------------------------------------------------- preview

TINTS = ((0.85, 0.87, 0.9), (1.0, 0.76, 0.1), (0.18, 0.55, 1.0), (0.63, 0.29, 1.0))   # gray/gold/blue/purple


def contact(tiles, path, tile=256, cols=6):
    """tiles: list of (rgb HxWx3 or None, lum, alpha, tint). Composited on near-black."""
    rows = int(math.ceil(len(tiles) / float(cols)))
    sheet = np.ones((rows * tile, cols * tile, 4), dtype=np.float32)
    sheet[..., :3] = (0.025, 0.025, 0.035)
    for i, (rgb, lum, alpha, tint) in enumerate(tiles):
        step = max(1, alpha.shape[0] // tile)
        a = alpha[::step, ::step][:tile, :tile][..., None]
        if rgb is None:
            col = lum[::step, ::step][:tile, :tile][..., None] * np.array(tint, dtype=np.float32)
        else:
            col = rgb[::step, ::step][:tile, :tile]
        r, c = divmod(i, cols)
        sl = (slice(r * tile, (r + 1) * tile), slice(c * tile, (c + 1) * tile))
        cell = sheet[sl[0], sl[1], :3]
        sheet[sl[0], sl[1], :3] = np.clip(cell * (1.0 - a) + col * a * 1.15, 0.0, 1.0)
        sheet[r * tile:r * tile + 1, c * tile:(c + 1) * tile, :3] = 0.12
        sheet[r * tile:(r + 1) * tile, c * tile:c * tile + 1, :3] = 0.12
    sheet[..., 3] = 1.0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    save_png(sheet, path)


# ----------------------------------------------------------------- main

def main():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, help="Assets/vfx folder")
    p.add_argument("--preview", default="", help="contact sheet PNG path")
    a = p.parse_args(argv)
    out = os.path.abspath(a.out)
    os.makedirs(os.path.join(out, "meshes"), exist_ok=True)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)

    gray_tiles, color_tiles, single_tiles = [], [], []
    for idx, (name, fn, motion, turb, _) in enumerate(FLIPBOOKS):
        lum, alpha = flipbook(fn, motion=motion, turb=turb, seed=10 + idx)
        save_png(to_rgba(lum, alpha), os.path.join(out, name + ".png"))
        save_png(to_rgba_color(lum, alpha), os.path.join(out, name + "_color.png"))
        gray_tiles.append((None, lum, alpha, TINTS[idx % 4]))
        color_tiles.append((gradient_map(lum), lum, alpha, None))
        print("[vfx] %s.png + %s_color.png  1024x1024 Grid4x4" % (name, name), flush=True)

    singles = {
        "vfx_streak": single_streak_shaded(),
        "vfx_glow_soft": single_glow_shaded(),
        "vfx_rune_circle": single(single_rune),
        "vfx_paw_print": single(single_paw),
    }
    for idx, (name, _) in enumerate(SINGLES):
        lum, alpha = singles[name]
        save_png(to_rgba(lum, alpha), os.path.join(out, name + ".png"))
        single_tiles.append((None, lum, alpha, TINTS[(idx + 1) % 4]))
        print("[vfx] %s.png  512x512" % name, flush=True)

    import export_fbx
    ring_obj = make_charge_ring()
    disc_obj = make_rune_disc()
    vl = bpy.context.view_layer
    for obj, tex_fn in ((ring_obj, ring_texture), (disc_obj, disc_texture)):
        tris = triangulate(obj)
        for o in (ring_obj, disc_obj):
            o.select_set(False)
        obj.select_set(True)
        vl.objects.active = obj
        path = os.path.join(out, "meshes", obj.name + ".fbx")
        export_fbx._export(path, 0.01, embed=False)
        lum, alpha = tex_fn()
        save_png(to_rgba(lum, alpha), os.path.join(out, "meshes", obj.name + "_Color.png"))
        single_tiles.append((None, lum, alpha, TINTS[2]))
        print("[vfx] meshes/%s.fbx  %d tris + %s_Color.png 512x512" % (obj.name, tris, obj.name), flush=True)

    if a.preview:
        contact(gray_tiles + color_tiles + single_tiles, os.path.abspath(a.preview))
        print("[vfx] preview: %s" % a.preview)


if __name__ == "__main__":
    main()
