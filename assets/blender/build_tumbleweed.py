"""Owner feedback #2 item D16: dry tumbleweed bush for The Hollow (desert), rolled by the wind in code.

One mesh: a loose ball of curved dry twigs (24 wobbly arcs on two shells, each a thin 3-sided tube), so you can see
through it like a real tumbleweed. No texture: the game sets MeshPart.Color (dry straw) and the shading does the rest.
Pivot = ball centre (the game rolls it about the centre and keeps its bottom on the ground: radius in the report).

    blender --background --factory-startup --python build_tumbleweed.py -- --out <assets/blender/out>
    flags (after --): --no-previews  --no-fail

Conventions (same as build_birds.py): 1 Blender unit = 1 stud, Z up; FBX export turns Blender (x, y, z) into
Roblox (x, z, -y). The ball is round so orientation does not matter.

Outputs (<out> = assets/blender/out): tumbleweed.blend, tumbleweed_report.json,
    previews/tumbleweed/tumbleweed.png, fbx/tumbleweed/tumbleweed.fbx
"""

import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import pbr_bake as PB  # noqa: E402
import export_fbx as EX  # noqa: E402
import build_birds as BB  # noqa: E402  (preview studio + bbox helpers only)

NAME = "tumbleweed"
RADIUS = 1.3          # outer shell, studs
TWIG = 0.055          # twig tube radius
SEGS = 8              # segments per arc (outer)
BUDGET = 1100
SEED = 7


def arc_points(rng, shell, sweep_lo, sweep_hi, segs=SEGS):
    n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
    if n.length < 0.1:
        n = Vector((0, 0, 1))
    n.normalize()
    u = n.orthogonal().normalized()
    v = n.cross(u).normalized()
    a0 = rng.uniform(0, 2 * math.pi)
    sweep = math.radians(rng.uniform(sweep_lo, sweep_hi))
    wob_f, wob_a, ph = rng.uniform(2, 4), rng.uniform(0.06, 0.14), rng.uniform(0, 6.28)
    pts = []
    for i in range(segs + 1):
        t = a0 + sweep * i / segs
        r = shell * (1 + wob_a * math.sin(wob_f * t + ph))
        lift = n * shell * 0.12 * math.sin(3 * t + ph)          # wander off the great circle a little
        pts.append((u * math.cos(t) + v * math.sin(t)) * r + lift)
    return pts


def tube(verts, faces, pts, radius):
    rings = []
    for i, p in enumerate(pts):
        a = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        a.normalize()
        side = a.orthogonal().normalized()
        up = a.cross(side).normalized()
        taper = 0.55 if i in (0, len(pts) - 1) else 1.0       # thin twig ends
        ring = []
        for k in range(3):
            ang = 2 * math.pi * k / 3
            off = (side * math.cos(ang) + up * math.sin(ang)) * radius * taper
            verts.append(tuple(p + off))
            ring.append(len(verts) - 1)
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(3):
            k2 = (k + 1) % 3
            faces.append((r0[k], r0[k2], r1[k2], r1[k]))


def build():
    rng = random.Random(SEED)
    verts, faces = [], []
    for _ in range(16):
        tube(verts, faces, arc_points(rng, RADIUS, 160, 250), TWIG)
    for _ in range(8):
        tube(verts, faces, arc_points(rng, RADIUS * 0.6, 180, 280, 6), TWIG * 0.85)
    me = bpy.data.meshes.new(NAME)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    mat = bpy.data.materials.new(NAME + "_Straw")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.62, 0.45, 0.24, 1)
        bsdf.inputs["Roughness"].default_value = 0.85
    me.materials.append(mat)
    obj = bpy.data.objects.new(NAME, me)
    bpy.context.scene.collection.objects.link(obj)
    PB.triangulate(obj)
    PB.shade(obj, 50.0)
    return obj


def _args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(_HERE, "out"))
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    return p.parse_args(argv)


def main():
    a = _args()
    out = os.path.abspath(a.out)
    prev_dir = os.path.join(out, "previews", NAME)
    fbx_dir = os.path.join(out, "fbx", NAME)
    os.makedirs(prev_dir, exist_ok=True)
    os.makedirs(fbx_dir, exist_ok=True)
    PB.clear_scene()
    obj = build()
    bpy.context.view_layer.update()
    tris = PB.tri_count(obj)
    lo, hi = BB.bbox([obj])
    size = hi - lo
    failures = []
    if tris > BUDGET:
        failures.append("%d tris > %d" % (tris, BUDGET))
    report = {
        "style": "loose ball of dry twigs (24 arcs, 3-sided tubes); untextured, game sets MeshPart.Color",
        "tris": tris, "budget": BUDGET,
        "size_studs": BB.rb_size(size),
        "roll_radius": round(max(size) / 2, 3),
        "pivot": "ball centre",
        "suggested_color_rgb": [196, 152, 96],
    }
    if not a.no_previews:
        studio = BB._setup_studio()
        obj.location.z = RADIUS * 1.08          # sit on the backdrop for the render only
        bpy.context.view_layer.update()
        report["preview"] = BB.render_view([obj], os.path.join(prev_dir, NAME + ".png"), studio)
        obj.location.z = 0.0
        bpy.context.view_layer.update()
    for x in bpy.context.scene.objects:
        x.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(fbx_dir, NAME + ".fbx")
    try:
        EX._export(path, 0.01, embed=True)
    except Exception as exc:
        print("[export] embedded export failed (%s); retrying relative" % exc)
        EX._export(path, 0.01, embed=False)
    report["fbx"] = path
    blend = os.path.join(out, NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, check_existing=False)
    report["blend"] = blend
    report["failures"] = failures
    with open(os.path.join(out, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    print("\n==== tumbleweed ====", json.dumps(report, indent=1))
    if failures and not a.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
