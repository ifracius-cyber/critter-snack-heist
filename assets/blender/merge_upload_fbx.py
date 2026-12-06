"""Merge many per-asset FBXs into one upload FBX (one Roblox Model asset, one MeshPart per object), keeping object names.

    blender --background --factory-startup --python merge_upload_fbx.py -- --out <merged.fbx> --ref <obj>=<size_x> <fbx> [<fbx> ...]

Round-trip: import each FBX (Blender importer, Z up), rescale everything so the reference object's X size (studs) matches
its _PartCentres size (1 BU = 1 stud), apply transforms, export with the repo preset (export_fbx._export: scale 0.01,
FBX_SCALE_ALL, -Z forward, Y up), so Studio sees exactly what the per-asset FBXs give. Textures are not embedded
(SurfaceAppearances are built in Studio from the uploaded maps). Used by tools/studio/ImportCrumbtonIsland*.luau.
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export_fbx import _export  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out, ref, files = None, None, []
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            out = argv[i + 1]; i += 2
        elif argv[i] == "--ref":
            n, s = argv[i + 1].split("="); ref = (n, float(s)); i += 2
        else:
            files.append(argv[i]); i += 1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for f in files:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=f)
        new = [o for o in bpy.data.objects if o not in before]
        print("[merge] %s -> %d objects" % (os.path.basename(f), len(new)))
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in [o for o in bpy.data.objects if o.type != "MESH"]:
        for c in o.children:
            m = c.matrix_world.copy(); c.parent = None; c.matrix_world = m
        bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    r = bpy.data.objects.get(ref[0])
    assert r, "ref object missing: " + ref[0]
    xs = [(r.matrix_world @ v.co).x for v in r.data.vertices]
    f = ref[1] / (max(xs) - min(xs))
    print("[merge] scale factor %.6f" % f)
    for o in objs:
        o.matrix_world = __import__("mathutils").Matrix.Scale(f, 4) @ o.matrix_world
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    names = sorted(o.name for o in objs)
    dup = [n for n in names if "." in n]
    print("[merge] %d mesh objects, renamed dups: %s" % (len(objs), dup[:10]))
    _export(out, 0.01, embed=False)
    print("[merge] wrote %s %.2f MB" % (out, os.path.getsize(out) / 1e6))


main()
