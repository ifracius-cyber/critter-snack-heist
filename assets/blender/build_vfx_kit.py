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


# ----------------------------------------------------------------- image IO

def to_rgba(alpha):
    a = np.clip(alpha, 0.0, 1.0).astype(np.float32)
    grey = 0.72 + 0.28 * a                      # hot core slightly brighter; tint multiplies it
    return np.dstack([grey, grey, grey, a])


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


def flipbook(fn):
    x, y = grid(FRAME)
    fade = edge_fade(x, y)
    sheet = np.zeros((FRAME * GRID, FRAME * GRID), dtype=np.float32)
    for i in range(GRID * GRID):
        row, col = divmod(i, GRID)
        sheet[row * FRAME:(row + 1) * FRAME, col * FRAME:(col + 1) * FRAME] = fn(x, y, i) * fade
    return sheet


def single(fn):
    x, y = grid(SINGLE)
    return fn(x, y)


FLIPBOOKS = [
    ("vfx_charge_swirl", fx_charge_swirl, "energy spiral tightening and brightening (charge-up, play once)"),
    ("vfx_sparkle_motes", fx_sparkle_motes, "twinkling 4-point motes drifting up (loops)"),
    ("vfx_star_burst", fx_star_burst, "flash + 7 stars flying out and fading (play once)"),
    ("vfx_energy_ring", fx_energy_ring, "ring expanding, thinning and fading (play once)"),
    ("vfx_rune_circle_spin", fx_rune_circle_spin, "ground rune ring, outer paw band turns 30 deg per loop, inner pulses (loops)"),
    ("vfx_paw_print_fade", fx_paw_fade, "paw print fading out with a slight grow (play once)"),
    ("vfx_energy_wisp", fx_energy_wisp, "three flickering energy tendrils rising (loops)"),
    ("vfx_spark_crackle", fx_spark_crackle, "small jagged spark crackles, new shape each frame (loops)"),
]
SINGLES = [
    ("vfx_streak", single_streak, "beam/trail gradient: bright soft core across V, fades toward the tail (U=1)"),
    ("vfx_glow_soft", single_glow, "radial soft glow"),
    ("vfx_rune_circle", single_rune, "static rune ring (paw / leaf / acorn motifs)"),
    ("vfx_paw_print", single_paw, "single paw print"),
]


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

TINTS = ((1.0, 1.0, 1.0), (1.0, 0.76, 0.1), (0.18, 0.55, 1.0), (0.63, 0.29, 1.0))   # gray/gold/blue/purple


def contact(items, path, tile=256, cols=4):
    rows = int(math.ceil(len(items) / float(cols)))
    bg = np.array([0.07, 0.07, 0.09], dtype=np.float32)
    sheet = np.ones((rows * tile, cols * tile, 4), dtype=np.float32)
    sheet[..., :3] = bg
    for i, alpha in enumerate(items):
        step = max(1, alpha.shape[0] // tile)
        a = alpha[::step, ::step][:tile, :tile]
        rgb = (0.72 + 0.28 * a)[..., None] * np.array(TINTS[i % 4], dtype=np.float32)
        r, c = divmod(i, cols)
        cell = sheet[r * tile:(r + 1) * tile, c * tile:(c + 1) * tile, :3]
        sheet[r * tile:(r + 1) * tile, c * tile:(c + 1) * tile, :3] = cell * (1 - a[..., None]) + rgb * a[..., None]
        sheet[r * tile:r * tile + 1, c * tile:(c + 1) * tile, :3] = 0.2     # thin grid lines
        sheet[r * tile:(r + 1) * tile, c * tile:c * tile + 1, :3] = 0.2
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

    previews = []
    for name, fn, _ in FLIPBOOKS:
        sheet = flipbook(fn)
        save_png(to_rgba(sheet), os.path.join(out, name + ".png"))
        previews.append(sheet)
        print("[vfx] %s.png  1024x1024 Grid4x4" % name, flush=True)
    for name, fn, _ in SINGLES:
        img = single(fn)
        save_png(to_rgba(img), os.path.join(out, name + ".png"))
        previews.append(img)
        print("[vfx] %s.png  512x512" % name, flush=True)

    import export_fbx
    ring_obj = make_charge_ring()
    disc_obj = make_rune_disc()
    vl = bpy.context.view_layer
    for obj in (ring_obj, disc_obj):
        tris = triangulate(obj)
        for o in (ring_obj, disc_obj):
            o.select_set(False)
        obj.select_set(True)
        vl.objects.active = obj
        path = os.path.join(out, "meshes", obj.name + ".fbx")
        export_fbx._export(path, 0.01, embed=False)
        print("[vfx] meshes/%s.fbx  %d tris" % (obj.name, tris), flush=True)

    if a.preview:
        contact(previews, os.path.abspath(a.preview))
        print("[vfx] preview: %s" % a.preview)


if __name__ == "__main__":
    main()
