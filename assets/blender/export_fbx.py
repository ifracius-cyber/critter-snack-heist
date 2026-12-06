"""Export every asset collection of critter_snack_props.blend to Roblox-friendly FBX.

    blender --background <out>/critter_snack_props.blend --python export_fbx.py -- --out <out>
    (or: blender --background --factory-startup --python export_fbx.py -- --out <out>
     which opens <out>/critter_snack_props.blend itself)

Writes, per asset collection:
    <out>/fbx/<name>/<name>.fbx        LOD0 (textures embedded + PNGs alongside)
    <out>/fbx/<name>/<name>_LOD1.fbx   LOD1 (if a <name>_LOD1 object exists)
Stylized builds (no PBR PNGs) are written the same way.

Settings: global_scale 0.01 with apply_scale_options FBX_SCALE_ALL (1 Blender unit =
1 stud in Studio), axis_forward -Z, axis_up Y, mesh_smooth_type FACE, MESH objects only,
use_selection. Keyword/enum names that a Blender version rejects are dropped and the
export is retried, so the script runs on Blender 4.x and 5.x.
"""

import os
import re
import sys

import bpy


def _args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, help="output dir (same as build_prop_kit.py --out)")
    p.add_argument("--blend", default="", help="blend to open if none is loaded")
    p.add_argument("--scale", type=float, default=0.01, help="FBX global scale (0.01: 1 BU -> 1 stud)")
    p.add_argument("--only", default="", help="comma-separated asset ids")
    a = p.parse_args(argv)
    a.only = [s.strip() for s in a.only.split(",") if s.strip()]
    return a


def _export(filepath, scale, embed=True):
    kw = dict(
        filepath=filepath,
        use_selection=True,
        object_types={"MESH"},
        global_scale=scale,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        use_space_transform=True,
        bake_space_transform=False,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        use_triangles=True,
        use_tspace=True,
        colors_type="SRGB",
        use_custom_props=False,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY" if embed else "RELATIVE",
        embed_textures=embed,
    )
    for _ in range(len(kw)):
        try:
            return bpy.ops.export_scene.fbx(**kw)
        except TypeError as exc:
            msg = str(exc)
            m = re.search(r'keyword "(\w+)" unrecognized', msg)
            key = m.group(1) if m else None
            if key is None:          # bad enum value: drop the key whose value is quoted
                key = next((k for k, v in kw.items() if isinstance(v, str) and '"%s"' % v in msg), None)
            if key is None or key == "filepath":
                raise
            print("[export] this Blender rejects %s=%r, retrying without it" % (key, kw.pop(key)))
    raise RuntimeError("FBX export failed: %s" % filepath)


def main():
    a = _args()
    out = os.path.abspath(a.out)
    if not bpy.data.filepath:
        blend = a.blend or os.path.join(out, "critter_snack_props.blend")
        bpy.ops.wm.open_mainfile(filepath=blend)
    vl = bpy.context.view_layer
    written = []
    for coll in bpy.data.collections:
        if coll.name.startswith("_") or (a.only and coll.name not in a.only):
            continue
        meshes = [o for o in coll.all_objects if o.type == "MESH"]
        if not meshes:
            continue
        folder = os.path.join(out, "fbx", coll.name)
        os.makedirs(folder, exist_ok=True)
        groups = {coll.name: [o for o in meshes if not o.name.endswith("_LOD1")],
                  coll.name + "_LOD1": [o for o in meshes if o.name.endswith("_LOD1")]}
        for fname, objs in groups.items():
            if not objs:
                continue
            for o in vl.objects:
                o.select_set(False)
            saved = []
            for o in objs:
                o.hide_set(False)
                o.hide_viewport = False
                o.hide_select = False
                saved.append((o, o.location.copy()))
                o.location = (0.0, 0.0, 0.0)          # --layout offsets never reach the FBX
                o.select_set(True)
            vl.objects.active = objs[0]
            path = os.path.join(folder, fname + ".fbx")
            try:
                _export(path, a.scale, embed=True)
            except Exception as exc:                   # e.g. copying a texture onto itself
                print("[export] embedded export failed (%s); retrying with relative texture paths" % exc)
                _export(path, a.scale, embed=False)
            for o, loc in saved:
                o.location = loc
            written.append((path, os.path.getsize(path)))
    print("")
    print("exported %d FBX files:" % len(written))
    for path, size in written:
        print("  %-70s %8.1f KB" % (os.path.relpath(path, out), size / 1024.0))


if __name__ == "__main__":
    main()
