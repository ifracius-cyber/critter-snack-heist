"""QA mesh check (READ-ONLY): open seams, see-through holes, non-manifold edges and flipped normals per kit.

    blender --background --factory-startup --python tools/blender/qa_mesh_check.py -- \
        [--root assets/blender/out] [--out docs/progress/QA_MESH_CHECK.json] [--with-characters] [--with-lod1]

Imports every FBX under --root (the files Studio actually gets) into an empty scene, one at a time, and measures each
mesh object with bmesh. Nothing under --root is ever written: no save, no export; the only file written is the JSON
report (--out).

Per object:
  open_edges      boundary edges (1 face) that are NOT on the object's bottom plane. Our kit builders omit hidden
                  faces (box faces lists like "-x+x-y+y" drop the underside), so boundary loops at z = min are by
                  design; open edges higher up are where a camera can look into / through the mesh (Roblox renders
                  single-sided).
  bottom_open     boundary edges on the bottom plane (informational).
  nonmanifold     edges shared by > 2 faces.
  flipped         faces whose normal disagrees with bmesh recalc_face_normals on a copy (outward-consistent
                  winding), i.e. faces you see through from outside. Only trusted on closed shells, so it is
                  reported per connected shell and only for shells with no open edges.
  degenerate      zero-area faces.
  loose           vertices/edges without faces.
Kits = the folder holding the FBX (assets/blender/out/<kit>/...).
"""
import json
import os
import sys
import time

import bmesh
import bpy


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.normpath(os.path.join(here, "..", ".."))
    a = {"root": os.path.join(repo, "assets", "blender", "out"),
         "out": os.path.join(repo, "docs", "progress", "QA_MESH_CHECK.json"),
         "characters": False, "lod1": False, "limit": 0}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--root":
            a["root"] = argv[i + 1]; i += 2
        elif k == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif k == "--with-characters":
            a["characters"] = True; i += 1
        elif k == "--with-lod1":
            a["lod1"] = True; i += 1
        elif k == "--limit":
            a["limit"] = int(argv[i + 1]); i += 2
        else:
            i += 1
    return a


def fbx_files(root, characters, lod1):
    out = []
    for d, _, files in os.walk(root):
        rel = os.path.relpath(d, root).replace("\\", "/")
        if not characters and rel.startswith("characters"):
            continue
        if rel.startswith("_upload"):
            continue  # merged upload bundles duplicate the per-asset FBXs
        for f in files:
            if f.lower().endswith(".fbx") and (lod1 or "_LOD1" not in f):
                out.append(os.path.join(d, f))
    return sorted(out)


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)


def shells(bm):
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        out.append(comp)
    return out


def measure(obj):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(obj.matrix_world)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)  # FBX splits verts on UV seams
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.index_update()
    if not bm.verts:
        bm.free()
        return None
    zmin = min(v.co.z for v in bm.verts)
    zmax = max(v.co.z for v in bm.verts)
    tol = max(0.02, (zmax - zmin) * 0.01)
    open_e, bottom_e, nonman = 0, 0, 0
    open_samples = []
    for e in bm.edges:
        n = len(e.link_faces)
        if n == 1:
            if all(v.co.z <= zmin + tol for v in e.verts):
                bottom_e += 1
            else:
                open_e += 1
                if len(open_samples) < 3:
                    c = (e.verts[0].co + e.verts[1].co) / 2
                    open_samples.append([round(c.x, 2), round(c.y, 2), round(c.z, 2)])
        elif n > 2:
            nonman += 1
    degenerate = sum(1 for f in bm.faces if f.calc_area() < 1e-8)
    loose_v = sum(1 for v in bm.verts if not v.link_faces)
    loose_e = sum(1 for e in bm.edges if not e.link_faces)
    # flipped normals: per closed shell, compare with recalculated outward normals
    flipped, closed_shells = 0, 0
    before = {f.index: f.normal.copy() for f in bm.faces}
    for comp in shells(bm):
        if any(len(e.link_faces) != 2 for f in comp for e in f.edges):
            continue
        closed_shells += 1
        bmesh.ops.recalc_face_normals(bm, faces=comp)
        for f in comp:
            f.normal_update()
            if f.normal.dot(before[f.index]) < -0.5:
                flipped += 1
    res = {"faces": len(bm.faces), "open_edges": open_e, "bottom_open": bottom_e, "nonmanifold": nonman,
           "flipped": flipped, "closed_shells": closed_shells, "degenerate": degenerate,
           "loose": loose_v + loose_e, "open_samples": open_samples}
    bm.free()
    return res


def main():
    a = args()
    files = fbx_files(a["root"], a["characters"], a["lod1"])
    if a["limit"]:
        files = files[:a["limit"]]
    report = {"root": a["root"], "generated": time.strftime("%Y-%m-%d %H:%M"), "files": len(files), "kits": {}}
    t0 = time.time()
    for n, f in enumerate(files):
        kit = os.path.relpath(os.path.dirname(f), a["root"]).replace("\\", "/")
        clear()
        try:
            bpy.ops.import_scene.fbx(filepath=f)
        except Exception as ex:  # noqa: BLE001
            report["kits"].setdefault(kit, {"objects": [], "errors": []})["errors"].append(
                {"file": os.path.basename(f), "error": str(ex)[:200]})
            continue
        k = report["kits"].setdefault(kit, {"objects": [], "errors": []})
        for o in bpy.data.objects:
            if o.type != "MESH":
                continue
            m = measure(o)
            if m is None:
                continue
            m["file"] = os.path.basename(f)
            m["object"] = o.name
            k["objects"].append(m)
        if n % 25 == 0:
            print("[qa_mesh] %d/%d %s (%.0fs)" % (n, len(files), kit, time.time() - t0))
    # kit summaries
    for kit, k in report["kits"].items():
        objs = k["objects"]
        k["summary"] = {
            "objects": len(objs),
            "with_open_edges": sum(1 for o in objs if o["open_edges"] > 0),
            "open_edges": sum(o["open_edges"] for o in objs),
            "with_nonmanifold": sum(1 for o in objs if o["nonmanifold"] > 0),
            "with_flipped": sum(1 for o in objs if o["flipped"] > 0),
            "flipped_faces": sum(o["flipped"] for o in objs),
            "degenerate_faces": sum(o["degenerate"] for o in objs),
            "worst_open": sorted(((o["open_edges"], o["file"], o["object"]) for o in objs if o["open_edges"]),
                                 reverse=True)[:5],
            "worst_flipped": sorted(((o["flipped"], o["file"], o["object"]) for o in objs if o["flipped"]),
                                    reverse=True)[:5],
        }
    os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
    with open(a["out"], "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    print("[qa_mesh] done %d files in %.0fs -> %s" % (len(files), time.time() - t0, a["out"]))
    for kit, k in sorted(report["kits"].items()):
        s = k["summary"]
        print("[qa_mesh] %-40s obj %4d | open %3d (%5d edges) | nonman %3d | flipped %3d (%5d faces) | degen %d | err %d"
              % (kit, s["objects"], s["with_open_edges"], s["open_edges"], s["with_nonmanifold"], s["with_flipped"],
                 s["flipped_faces"], s["degenerate_faces"], len(k["errors"])))


if __name__ == "__main__":
    main()
