"""Owner feedback #2 item D18: cartoony texture pass, the cheapest way.

Takes the tiling surface Color maps (walls, plaster, stucco, trim, ground: grass / paver / asphalt / plaza / sand ...)
and repaints them flat: a Kuwahara filter (edge-preserving: grime and speckle become flat paint, mortar lines and
tile joints stay), a saturation lift and a small brightness lift. Wrap-around padding keeps the textures tileable.
Normal / Metalness maps are dropped in the game (tools/studio/CartoonPass.luau), so only Color maps are touched here.

    blender --background --factory-startup --python cartoonize_textures.py -- --list <list.json> --out <dir>
    list.json: [{"name": "island_wall_coral", "src": "<path to *_Color.png>"}, ...]
Outputs <out>/<name>_Toon.png (same size as the source) and <out>/toon_report.json.
"""

import json
import os
import sys

import bpy
import numpy as np

RADIUS_FRAC = 1 / 128   # Kuwahara window radius as a share of the texture width (1024 -> 8 px)
LOW_KEEP = 0.25         # share of large-scale blotch variation kept (dirt patches -> flat paint)
DETAIL_KEEP = 0.65      # share of small-scale detail kept (edges, joints, siding lines)
SAT = 1.18              # saturation multiplier
LIFT = 1.04             # brightness multiplier


def _args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--list", required=True)
    p.add_argument("--out", required=True)
    return p.parse_args(argv)


def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def save(arr, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new("toon", w, h, alpha=True)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def box_mean(sat, r, h, w):
    # sat: summed-area table of the wrap-padded image (padded by 2r+1 on each side); returns the means of the 4
    # Kuwahara quadrants ((r+1) x (r+1) windows touching the pixel), each as an (h, w, C) array
    p = 2 * r + 1
    out = []
    for dy, dx in ((-r, -r), (-r, 0), (0, -r), (0, 0)):
        y0, x0 = p + dy, p + dx
        y1, x1 = y0 + r + 1, x0 + r + 1
        s = sat[y1:y1 + h, x1:x1 + w] - sat[y0:y0 + h, x1:x1 + w] - sat[y1:y1 + h, x0:x0 + w] + sat[y0:y0 + h, x0:x0 + w]
        out.append(s / float((r + 1) ** 2))
    return out


def kuwahara(rgb, r):
    h, w = rgb.shape[:2]
    p = 2 * r + 1
    pad = np.pad(rgb, ((p, p), (p, p), (0, 0)), mode="wrap")
    lum = (pad * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=2, keepdims=True)

    def sat_of(a):
        s = np.zeros((a.shape[0] + 1, a.shape[1] + 1, a.shape[2]), dtype=np.float64)
        s[1:, 1:] = a.cumsum(0).cumsum(1)
        return s

    means = box_mean(sat_of(pad), r, h, w)
    lm = box_mean(sat_of(lum), r, h, w)
    l2 = box_mean(sat_of(lum * lum), r, h, w)
    var = np.stack([l2[i][..., 0] - lm[i][..., 0] ** 2 for i in range(4)], axis=0)
    best = var.argmin(axis=0)
    stack = np.stack(means, axis=0)
    out = np.take_along_axis(stack, best[None, :, :, None].repeat(3, axis=3), axis=0)[0]
    return out.astype(np.float32)


def box_blur(rgb, r):
    h, w = rgb.shape[:2]
    pad = np.pad(rgb, ((r + 1, r), (r + 1, r), (0, 0)), mode="wrap").astype(np.float64)
    c = pad.cumsum(0).cumsum(1)
    k = 2 * r + 1
    s = c[k:k + h, k:k + w] - c[0:h, k:k + w] - c[k:k + h, 0:w] + c[0:h, 0:w]
    return (s / (k * k)).astype(np.float32)


def flatten(rgb, r):
    low = box_blur(rgb, r)
    mean = rgb.reshape(-1, 3).mean(axis=0)
    return mean + LOW_KEEP * (low - mean) + DETAIL_KEEP * (rgb - low)


def saturate(rgb, k):
    g = (rgb * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=2, keepdims=True)
    return g + (rgb - g) * k


def main():
    a = _args()
    os.makedirs(a.out, exist_ok=True)
    items = json.load(open(a.list))
    report = []
    for it in items:
        src = it["src"]
        px = load(src)
        h, w = px.shape[:2]
        r = max(3, int(round(w * RADIUS_FRAC)))
        rgb = px[..., :3]
        toon = kuwahara(rgb, r)
        toon = flatten(toon, r * 3)
        toon = np.clip(saturate(toon, SAT) * LIFT, 0, 1)
        outp = os.path.join(a.out, it["name"] + "_Toon.png")
        save(np.concatenate([toon, px[..., 3:4]], axis=2), outp)
        report.append({"name": it["name"], "id": it.get("id"), "size": [w, h], "radius": r, "out": outp})
        print("[toon]", it["name"], w, h, "r", r)
    json.dump(report, open(os.path.join(a.out, "toon_report.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
