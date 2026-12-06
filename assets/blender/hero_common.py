"""Shared helpers for Crumbton hero builds (Sugarplum Corner Candy Co., Food Truck Alley).

Pure-Python parts (placement, primitives, doorway checks, collision JSON) work in a dry run;
the Blender parts (object build, export, preview scene) import bpy lazily.
Conventions match build_building_kit / build_hero_building: 1 unit = 1 stud, Z up, Blender -Y =
Roblox +Z (south), pivot = footprint centre at ground-floor level (zone FloorPad top, y 0.5).
"""

import json
import math
import os

import build_building_kit as K
from build_building_kit import MB, WT


# =============================================================== placement
def place(mb, sides, fn, side, u, z=0.0, out=0.0, **kw):
    """Run kit piece fn into a sub-builder and drop it on facade `side` at u (studs from the
    side's start corner). out > 0 pushes it outward (proud of the facade)."""
    sub = MB()
    res = fn(sub, **kw)
    (sx, sy), a, inn, _ = sides[side]
    mb.add(sub, (sx + u * a[0] - out * inn[0], sy + u * a[1] - out * inn[1], z), a, inn)
    return res


def to_world(sides, side, u, v=0.0):
    (sx, sy), a, inn, _ = sides[side]
    return (sx + u * a[0] + v * inn[0], sy + u * a[1] + v * inn[1])


def side_box(sides, side, u0, u1, v0, v1, z0, z1):
    p0, p1 = to_world(sides, side, u0, v0), to_world(sides, side, u1, v1)
    return (min(p0[0], p1[0]), min(p0[1], p1[1]), z0, max(p0[0], p1[0]), max(p0[1], p1[1]), z1)


def wall_boxes(sides, side, doors_u, z0, z1, door_w=8.0, door_h=10.0, prefix="Wall"):
    """Collision boxes for one wall run (WT thick, inward from the facade), split at doorways
    (8 w x door_h), with a lintel above each doorway."""
    length = sides[side][3]
    out, cur = [], 0.0
    for i, u in enumerate(sorted(doors_u)):
        if u - cur > 0.05:
            out.append(("%s%s_%d" % (prefix, side, i), *side_box(sides, side, cur, u, 0.0, WT, z0, z1)))
        if z1 - door_h > 0.05:
            out.append(("Lintel%s_%d" % (side, i), *side_box(sides, side, u, u + door_w, 0.0, WT, door_h, z1)))
        cur = u + door_w
    if length - cur > 0.05:
        out.append(("%s%s_end" % (prefix, side), *side_box(sides, side, cur, length, 0.0, WT, z0, z1)))
    return out


# =============================================================== primitives (pure Python)
def ring_pts(cx, cy, r, seg, a0=0.0, a1=2 * math.pi, closed=True):
    n = seg if closed else seg + 1
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / seg), cy + r * math.sin(a0 + (a1 - a0) * i / seg))
            for i in range(n)]


def cyl_z(b, cx, cy, z0, z1, r, seg, fam, top=None, bottom=None, r1=None, a0=0.0, a1=2 * math.pi,
          st=True, inward=False):
    """Vertical (optionally tapered, r -> r1) cylinder or arc wall; top/bottom = cap family."""
    r1 = r if r1 is None else r1
    closed = abs(a1 - a0 - 2 * math.pi) < 1e-6
    lo, hi = ring_pts(cx, cy, r, seg, a0, a1, closed), ring_pts(cx, cy, r1, seg, a0, a1, closed)
    for i in range(seg):
        j = (i + 1) % len(lo)
        pts = [(lo[i][0], lo[i][1], z0), (lo[j][0], lo[j][1], z0), (hi[j][0], hi[j][1], z1), (hi[i][0], hi[i][1], z1)]
        am = a0 + (a1 - a0) * (i + 0.5) / seg
        want = (math.cos(am), math.sin(am), (r - r1) / max(z1 - z0, 1e-6))
        if inward:
            want = (-want[0], -want[1], -want[2])
        uv = ("st", [(i / seg, 0), ((i + 1) / seg, 0), ((i + 1) / seg, 1), (i / seg, 1)]) if st else None
        b.face(pts, fam, uv, want)
    if top and closed:
        b.face([(p[0], p[1], z1) for p in hi], top, None, (0, 0, 1))
    if bottom and closed:
        b.face([(p[0], p[1], z0) for p in lo], bottom, None, (0, 0, -1))


def annulus_z(b, cx, cy, z, r0, r1, seg, fam, up=True, a0=0.0, a1=2 * math.pi):
    closed = abs(a1 - a0 - 2 * math.pi) < 1e-6
    p0, p1 = ring_pts(cx, cy, r0, seg, a0, a1, closed), ring_pts(cx, cy, r1, seg, a0, a1, closed)
    for i in range(seg):
        j = (i + 1) % len(p0)
        b.face([(p0[i][0], p0[i][1], z), (p0[j][0], p0[j][1], z), (p1[j][0], p1[j][1], z), (p1[i][0], p1[i][1], z)],
               fam, None, (0, 0, 1 if up else -1))


def sphere(b, cx, cy, cz, rx, ry, rz, seg, rings, fam, st=True, z_min=None):
    """UV sphere (ellipsoid). z_min clips the bottom rings away (dome)."""
    def pt(i, k):
        th = math.pi * k / rings - math.pi / 2
        ph = 2 * math.pi * i / seg
        return (cx + rx * math.cos(th) * math.cos(ph), cy + ry * math.cos(th) * math.sin(ph), cz + rz * math.sin(th))
    for k in range(rings):
        for i in range(seg):
            a, b2, c, d = pt(i, k), pt(i + 1, k), pt(i + 1, k + 1), pt(i, k + 1)
            if z_min is not None and max(a[2], d[2]) < z_min + 1e-6:
                continue
            mid = ((a[0] + c[0]) / 2 - cx, (a[1] + c[1]) / 2 - cy, (a[2] + c[2]) / 2 - cz)
            uv = ("st", [(i / seg, k / rings), ((i + 1) / seg, k / rings), ((i + 1) / seg, (k + 1) / rings),
                         (i / seg, (k + 1) / rings)]) if st else None
            if k == 0:
                b.face([a, c, d], fam, ("st", [uv[1][0], uv[1][2], uv[1][3]]) if uv else None, mid)
            elif k == rings - 1:
                b.face([a, b2, c], fam, ("st", uv[1][:3]) if uv else None, mid)
            else:
                b.face([a, b2, c, d], fam, uv, mid)


def octa(b, cx, cy, cz, rx, ry, rz, fam):
    """Squashed octahedron (8 tris): candies, bulbs, sprinkles."""
    px, nx = (cx + rx, cy, cz), (cx - rx, cy, cz)
    py, ny = (cx, cy + ry, cz), (cx, cy - ry, cz)
    pz, nz = (cx, cy, cz + rz), (cx, cy, cz - rz)
    for a, c in ((px, py), (py, nx), (nx, ny), (ny, px)):
        for t in (pz, nz):
            m = ((a[0] + c[0] + t[0]) / 3 - cx, (a[1] + c[1] + t[1]) / 3 - cy, (a[2] + c[2] + t[2]) / 3 - cz)
            b.face([a, c, t], fam, None, m)


def tube(b, path, r, sides, fam, closed=True, st=True):
    """Sweep a `sides`-gon tube along a 3D polyline (parallel-transport-free: uses a fixed up hint)."""
    n = len(path)
    rings = []
    for i in range(n):
        p = path[i]
        q, o = path[(i + 1) % n] if (closed or i < n - 1) else path[i], path[i - 1] if (closed or i > 0) else path[i]
        t = (q[0] - o[0], q[1] - o[1], q[2] - o[2])
        t = K._norm(t)
        up = (0.0, 1.0, 0.0) if abs(t[1]) < 0.9 else (1.0, 0.0, 0.0)
        u = K._norm(K._cross(t, up))
        v = K._cross(t, u)
        rings.append([(p[0] + r * (math.cos(2 * math.pi * k / sides) * u[0] + math.sin(2 * math.pi * k / sides) * v[0]),
                       p[1] + r * (math.cos(2 * math.pi * k / sides) * u[1] + math.sin(2 * math.pi * k / sides) * v[1]),
                       p[2] + r * (math.cos(2 * math.pi * k / sides) * u[2] + math.sin(2 * math.pi * k / sides) * v[2]))
                      for k in range(sides)])
    segs = n if closed else n - 1
    for i in range(segs):
        A, B = rings[i], rings[(i + 1) % n]
        for k in range(sides):
            k2 = (k + 1) % sides
            pts = [A[k], A[k2], B[k2], B[k]]
            c = ((path[i][0] + path[(i + 1) % n][0]) / 2, (path[i][1] + path[(i + 1) % n][1]) / 2,
                 (path[i][2] + path[(i + 1) % n][2]) / 2)
            m = ((pts[0][0] + pts[2][0]) / 2 - c[0], (pts[0][1] + pts[2][1]) / 2 - c[1], (pts[0][2] + pts[2][2]) / 2 - c[2])
            uv = ("st", [(i / segs, k / sides), (i / segs, (k + 1) / sides), ((i + 1) / segs, (k + 1) / sides),
                         ((i + 1) / segs, k / sides)]) if st else None
            b.face(pts, fam, uv, m)


def slanted_bar(b, x0, x1, ya, za, yb, zb, t, fam):
    """Square-ish bar from (ya, za) to (yb, zb), x0..x1 wide, t thick (perpendicular in y/z)."""
    dy, dz = yb - ya, zb - za
    ln = math.hypot(dy, dz)
    ny, nz = -dz / ln * t / 2, dy / ln * t / 2
    A = [(ya + ny, za + nz), (yb + ny, zb + nz), (yb - ny, zb - nz), (ya - ny, za - nz)]
    for p, q, want in ((A[0], A[1], (0, ny, nz)), (A[2], A[3], (0, -ny, -nz))):
        b.face([(x0, p[0], p[1]), (x1, p[0], p[1]), (x1, q[0], q[1]), (x0, q[0], q[1])], fam, None, want)
    b.face([(x0, A[0][0], A[0][1]), (x0, A[1][0], A[1][1]), (x0, A[2][0], A[2][1]), (x0, A[3][0], A[3][1])], fam, None, (-1, 0, 0))
    b.face([(x1, A[0][0], A[0][1]), (x1, A[1][0], A[1][1]), (x1, A[2][0], A[2][1]), (x1, A[3][0], A[3][1])], fam, None, (1, 0, 0))


def rotate_mb(mb, deg, origin=(0.0, 0.0, 0.0)):
    out = MB()
    a = math.radians(deg)
    out.add(mb, origin, (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))
    return out


# =============================================================== checks
def check_doorways(doors, boxes, faces, floor=0.03, h=10.0):
    """doors = [(label, x0, x1, y0, y1)] through-wall volumes; each must be free of collision
    boxes and render geometry from floor to h."""
    errs = []
    e = 0.05
    for side, x0, x1, y0, y1 in doors:
        if abs((x1 - x0) - 8.0) > 1e-6 and abs((y1 - y0) - 8.0) > 1e-6:
            errs.append("door %s not 8 wide" % side)
        for name, bx0, by0, bz0, bx1, by1, bz1 in boxes:
            if bx0 < x1 - e and bx1 > x0 + e and by0 < y1 - e and by1 > y0 + e and bz0 < h - e and bz1 > floor + e:
                errs.append("door %s blocked by collision %s" % (side, name))
        for pts, fam, uv in faces:
            for p in pts:
                if x0 + e < p[0] < x1 - e and y0 + e < p[1] < y1 - e and 0.1 < p[2] < h - e:
                    errs.append("door %s has render geometry (%s)" % (side, fam))
                    break
            if len(errs) > 8:
                return errs
    return errs


def collision_json(path, boxes, note):
    """Roblox frame: X = x, Y = z, Z = -y (offsets from the pivot)."""
    out = []
    for name, x0, y0, z0, x1, y1, z1 in boxes:
        out.append(dict(name=name, size=[round(x1 - x0, 3), round(z1 - z0, 3), round(y1 - y0, 3)],
                        offset=[round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round(-(y0 + y1) / 2, 3)]))
    with open(path, "w") as fh:
        json.dump(dict(pivot_note=note, boxes=out), fh, indent=2)


def collision_mbs(boxes):
    out = []
    for name, *bx in boxes:
        b = MB()
        b.box(*bx, fam="Collision")
        out.append((name, b))
    return out


def bounds(mb):
    xs = [p[0] for f in mb.faces for p in f[0]]
    ys = [p[1] for f in mb.faces for p in f[0]]
    zs = [p[2] for f in mb.faces for p in f[0]]
    return dict(x=[round(min(xs), 2), round(max(xs), 2)], y=[round(min(ys), 2), round(max(ys), 2)],
                z=[round(min(zs), 2), round(max(zs), 2)])


# =============================================================== Blender side
def make_collection(name):
    import bpy
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def build_collision(boxes, base, coll, tex_dir):
    out = []
    for name, b in collision_mbs(boxes):
        objs = K.build_objects(b, base + "_Col_" + name, coll, tex_dir)
        for o in objs.values():
            o.name = o.data.name = base + "_Col_" + name
            o.hide_render = True
            out.append(o)
    return out


def hide(objs):
    for o in objs:
        o.hide_render = True
        o.hide_set(True)


def fbx_size_mb(path):
    return round(os.path.getsize(path) / 2 ** 20, 2) if os.path.exists(path) else None


def setup_preview(tex_dir, ground, sidewalk_fam=K.BRICK, lot=None):
    """Sky + sun + preview-only ground. ground = (x0, x1, y0, y1) brick sidewalk; lot = optional
    (x0, x1, y0, y1) concrete pad. Returns (camera, text(), stage collection)."""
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
    g = MB()
    x0, x1, y0, y1 = ground
    g.box(x0, y0, -0.35, x1, y1, -0.01, sidewalk_fam, "+z-y+y-x+x")
    K.build_objects(g, "_preview_ground", stage, tex_dir)

    def flat(name, rgba, rough, pts):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = rgba
        bs.inputs["Roughness"].default_value = rough
        me = bpy.data.meshes.new(name)
        me.from_pydata(pts, [], [tuple(range(len(pts)))])
        me.materials.append(m)
        stage.objects.link(bpy.data.objects.new(name, me))
    flat("_asphalt", (0.05, 0.05, 0.055, 1), 0.9, [(-600, -600, -0.36), (600, -600, -0.36), (600, 600, -0.36), (-600, 600, -0.36)])
    if lot:
        lx0, lx1, ly0, ly1 = lot
        flat("_lot", (0.2, 0.2, 0.21, 1), 0.85, [(lx0, ly0, 0.0), (lx1, ly0, 0.0), (lx1, ly1, 0.0), (lx0, ly1, 0.0)])

    def text(body, loc, rot, size, color=(0.45, 0.09, 0.05, 1)):
        mat = bpy.data.materials.new("_sign_text")
        mat.use_nodes = True
        tb = mat.node_tree.nodes.get("Principled BSDF")
        tb.inputs["Base Color"].default_value = color
        tb.inputs["Roughness"].default_value = 0.4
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
        ob.data.materials.append(mat)
        stage.objects.link(ob)
        return ob

    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    return cam, text, stage


def preview_box(stage, name, x0, y0, z0, x1, y1, z1, rgba):
    """Preview-only stand-in for graybox gameplay props (not exported)."""
    import bpy
    m = bpy.data.materials.get("_gb_" + name) or bpy.data.materials.new("_gb_" + name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = rgba
    bs.inputs["Roughness"].default_value = 0.7
    b = MB()
    b.box(x0, y0, z0, x1, y1, z1, "Collision")
    vs, fs = [], []
    for pts, _, _ in b.faces:
        fs.append(tuple(range(len(vs), len(vs) + len(pts))))
        vs.extend(pts)
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    stage.objects.link(ob)
    return ob


def emissive(objs, rgb=(1.0, 0.82, 0.5), strength=6.0):
    import bpy
    m = bpy.data.materials.new("_bulb_glow")
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    for key in ("Emission Color", "Emission"):
        if key in bs.inputs:
            bs.inputs[key].default_value = (*rgb, 1)
            break
    if "Emission Strength" in bs.inputs:
        bs.inputs["Emission Strength"].default_value = strength
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(m)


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


def parse_args(argv, desc):
    import argparse
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--out")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--regen-textures", action="store_true", help="rebuild all shared maps")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


# =============================================================== part centres (Studio placer)
def group_bounds(mb):
    """{group: (lo xyz, hi xyz)} in Blender axes; one group = one MeshPart."""
    out = {}
    for pts, fam, _ in mb.faces:
        g = fam.split("/")[0]
        lo, hi = out.setdefault(g, ([1e9] * 3, [-1e9] * 3))
        for p in pts:
            for i in range(3):
                lo[i] = min(lo[i], p[i])
                hi[i] = max(hi[i], p[i])
    return out


def roblox_box(lo, hi):
    """Blender AABB -> Roblox (centre, size): X = x, Y = z, Z = -y."""
    c = [round((lo[0] + hi[0]) / 2, 3), round((lo[2] + hi[2]) / 2, 3), round(-(lo[1] + hi[1]) / 2, 3)]
    s = [round(hi[0] - lo[0], 3), round(hi[2] - lo[2], 3), round(hi[1] - lo[1], 3)]
    return c, s


def placed_bounds(lo, hi, x, y, z, yaw):
    """AABB of a local box after yaw (deg, about +Z) and translation."""
    a = math.radians(yaw)
    ca, sa = math.cos(a), math.sin(a)
    xs, ys = [], []
    for px in (lo[0], hi[0]):
        for py in (lo[1], hi[1]):
            xs.append(x + px * ca - py * sa)
            ys.append(y + px * sa + py * ca)
    return [min(xs), min(ys), lo[2] + z], [max(xs), max(ys), hi[2] + z]


def part_entries(mb, base, suffix="", offset=(0.0, 0.0, 0.0), yaw=0.0, label=None):
    out = []
    for g, (lo, hi) in sorted(group_bounds(mb).items()):
        lo2, hi2 = placed_bounds(lo, hi, offset[0], offset[1], offset[2], yaw)
        c, s = roblox_box(lo2, hi2)
        e = dict(meshpart="%s_%s%s" % (base, g, suffix), centre=c, size=s)
        if yaw:
            e["yaw_deg"] = yaw
        if label:
            e["instance"] = label
        out.append(e)
    return out


def part_centres_json(path, entries, note, **extra):
    with open(path, "w") as fh:
        json.dump(dict(pivot_note=note, axes="Roblox (X east, Y up, Z south), studs from the pivot", parts=entries,
                       **extra), fh, indent=2)


def clear_volume(label, box, boxes, faces, e=0.05):
    """box = (x0, y0, z0, x1, y1, z1) that must stay free of collision boxes and render vertices."""
    x0, y0, z0, x1, y1, z1 = box
    errs = []
    for name, bx0, by0, bz0, bx1, by1, bz1 in boxes:
        if bx0 < x1 - e and bx1 > x0 + e and by0 < y1 - e and by1 > y0 + e and bz0 < z1 - e and bz1 > z0 + e:
            errs.append("%s blocked by collision %s" % (label, name))
    for pts, fam, _ in faces:
        for p in pts:
            if x0 + e < p[0] < x1 - e and y0 + e < p[1] < y1 - e and z0 + e < p[2] < z1 - e:
                errs.append("%s has render geometry (%s)" % (label, fam))
                break
        if len(errs) > 8:
            break
    return errs


# =============================================================== street furniture (Trim only = 1 MeshPart)
def p_bench(lod=0, length=5.0):
    """Park bench, sitter faces local -y. Cast-iron deco ends, wood slats. Origin bottom centre."""
    b = MB()
    hl = length / 2.0
    for x in (-hl + 0.15, hl - 0.4):
        b.box(x, -0.9, 0.0, x + 0.25, -0.6, 1.75, K.IRON, "-x+x-y+y+z")          # front leg
        b.box(x, 0.45, 0.0, x + 0.25, 0.75, 1.75, K.IRON, "-x+x-y+y+z")          # back leg
        b.box(x, -0.9, 1.45, x + 0.25, 0.75, 1.65, K.IRON, "-x+x-y+y-z")         # seat rail
        slanted_bar(b, x, x + 0.25, 0.55, 1.7, 0.95, 3.7, 0.25, K.IRON)          # back post
        b.box(x - 0.05, -0.95, 2.45, x + 0.3, 0.55, 2.65, K.IRON, "-x+x-y+y+z-z")  # arm
        if lod == 0:
            b.box(x - 0.05, -1.0, 2.35, x + 0.3, -0.8, 2.75, K.GOLD, "-x+x-y+z")     # arm knob
            b.box(x, -0.9, 0.5, x + 0.25, 0.75, 0.65, K.IRON, "-x+x-y+y+z-z")        # stretcher
    n = 3 if lod == 0 else 1
    for i in range(n):
        y0 = -0.95 + i * 0.55 if lod == 0 else -0.95
        y1 = y0 + 0.45 if lod == 0 else 0.6
        b.box(-hl, y0, 1.65, hl, y1, 1.85, K.WOOD, "-x+x-y+y+z-z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    for z0 in ((2.35, 3.15) if lod == 0 else (2.5,)):
        za, zb = z0, z0 + (0.55 if lod == 0 else 1.1)
        ya, yb = 0.5 + 0.2 * (za - 1.7), 0.5 + 0.2 * (zb - 1.7)
        slanted_bar(b, -hl, hl, ya, za, yb, zb, 0.18, K.WOOD)
    return b


def p_lamp(lod=0):
    """Art-deco plaza lamp post (~10.6 tall): cast plinth, fluted iron shaft, gold rings, white
    globe (the placer adds a PointLight at the globe), gold finial. Origin bottom centre."""
    b = MB()
    seg = 8 if lod == 0 else 6
    cyl_z(b, 0, 0, 0.0, 0.9, 0.7, seg, K.STONE, r1=0.6, top=K.STONE, st=True)
    cyl_z(b, 0, 0, 0.9, 1.3, 0.38, seg, K.GOLD, r1=0.3, st=False)
    cyl_z(b, 0, 0, 1.3, 8.6, 0.24, seg, K.IRON, r1=0.18, st=True)
    if lod == 0:
        for z in (4.4, 7.4):
            cyl_z(b, 0, 0, z, z + 0.25, 0.3, seg, K.GOLD, st=False)
            annulus_z(b, 0, 0, z + 0.25, 0.2, 0.3, seg, K.GOLD)
            annulus_z(b, 0, 0, z, 0.2, 0.3, seg, K.GOLD, up=False)
    cyl_z(b, 0, 0, 8.6, 9.0, 0.22, seg, K.GOLD, r1=0.5, st=False)
    annulus_z(b, 0, 0, 9.0, 0.3, 0.5, seg, K.GOLD)
    sphere(b, 0, 0, 9.75, 0.8, 0.8, 0.85, 10 if lod == 0 else 6, 6 if lod == 0 else 4, K.T("sign_board"))
    cyl_z(b, 0, 0, 10.5, 10.75, 0.35, seg, K.GOLD, r1=0.08, st=False)
    return b


def p_planter(lod=0, w=4.0, h=2.2):
    """Cast-stone planter with a mint gumdrop topiary and a ring of candy-coloured flowers."""
    b = MB()
    hw = w / 2.0
    st = ("st", [(0, 0), (1, 0), (1, 1), (0, 1)])
    b.box(-hw, -hw, 0.0, hw, hw, h, K.STONE, "-x+x-y+y", uv=st)
    b.box(-hw - 0.2, -hw - 0.2, h, hw + 0.2, hw + 0.2, h + 0.3, K.MARBLE, "-x+x-y+y-z")
    for x0, x1, y0, y1 in ((-hw - 0.2, hw + 0.2, -hw - 0.2, -hw + 0.3), (-hw - 0.2, hw + 0.2, hw - 0.3, hw + 0.2),
                           (-hw - 0.2, -hw + 0.3, -hw + 0.3, hw - 0.3), (hw - 0.3, hw + 0.2, -hw + 0.3, hw - 0.3)):
        b.rect_z(h + 0.3, x0, x1, y0, y1, 1, K.MARBLE)
    b.rect_z(h + 0.15, -hw + 0.3, hw - 0.3, -hw + 0.3, hw - 0.3, 1, K.RUBBER)
    if lod == 0:
        b.box(-hw - 0.05, -hw - 0.05, 0.0, hw + 0.05, hw + 0.05, 0.35, K.T("terrazzo"), "-x+x-y+y+z")
    seg, rings = (10, 6) if lod == 0 else (6, 4)
    sphere(b, 0, 0, h + 1.65, 1.45, 1.45, 1.4, seg, rings, K.FRAME_MINT, z_min=h + 0.2)
    sphere(b, 0, 0, h + 3.35, 0.75, 0.75, 0.7, seg - 2, rings - 1, K.FRAME_MINT)
    if lod == 0:
        cols = [K.T("awning_coral"), K.GOLD, K.T("awning_coral"), K.T("marble")]
        for i in range(8):
            a = 2 * math.pi * (i + 0.5) / 8
            octa(b, 1.55 * math.cos(a), 1.55 * math.sin(a), h + 0.45, 0.28, 0.28, 0.22, cols[i % 4])
    return b
