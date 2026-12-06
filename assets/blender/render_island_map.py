"""Clean top-down island map for the in-game Map panel (no labels, no text).

    blender -b assets/blender/out/crumbton_island/crumbton_island.blend -P assets/blender/render_island_map.py -- \
        --out Assets/ui/map/island_map.png [--res 2048]

Camera = the one build_crumbton_island.py uses for crumbton_island_topdown.png: orthographic, looking straight
down, centred on the walkable-edge bounds, ortho_scale = 1.06 x the larger extent:
    centre X 395.435, Z -46.875 (Roblox studs; Blender Y = -Z), span 1038.535 studs.
Map UV <-> world (the client uses the same numbers, Config/MapView.luau):
    u = (X - (395.435 - span/2)) / span,   v = (Z - (-46.875 - span/2)) / span      (u right, v down = south)
Labels (_labels) and collision hulls stay hidden. After the render the image gets a light painterly finish in
numpy: 6-level posterize per channel blended 35% (flat cartoon colour fields, no smooth gradients added).
"""
import os
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = os.path.abspath(argv[argv.index("--out") + 1]) if "--out" in argv else os.path.abspath("island_map.png")
res = int(argv[argv.index("--res") + 1]) if "--res" in argv else 2048
os.makedirs(os.path.dirname(out), exist_ok=True)

CX, CZ, SPAN = 395.435, -46.875, 1038.535

sc = bpy.context.scene
for c in bpy.data.collections:
    if c.name in ("_labels", "collision_hulls", "_lib"):
        c.hide_render = True
for o in bpy.data.objects:
    if o.type == "FONT":
        o.hide_render = True
cam = sc.camera
cam.data.type = "ORTHO"
cam.data.ortho_scale = SPAN
cam.data.shift_x = cam.data.shift_y = 0.0
cam.data.clip_start, cam.data.clip_end = 1.0, 6000.0
cam.location = (CX, -CZ, 1500.0)
cam.rotation_euler = (0.0, 0.0, 0.0)
r = sc.render
r.resolution_x = r.resolution_y = res
r.resolution_percentage = 100
r.film_transparent = False
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
raw = out[:-4] + "_raw.png"
r.filepath = raw
bpy.ops.render.render(write_still=True)

img = bpy.data.images.load(raw, check_existing=False)
w, h = img.size
a = np.empty(w * h * 4, np.float32)
img.pixels.foreach_get(a)
a = a.reshape(h, w, 4)
rgb = a[..., :3]
post = np.round(rgb * 6.0) / 6.0
a[..., :3] = np.clip(rgb * 0.65 + post * 0.35, 0, 1)
a[..., 3] = 1.0
o = bpy.data.images.new("map", w, h, alpha=False)
o.pixels.foreach_set(a.ravel())
o.filepath_raw = out
o.file_format = "PNG"
o.save()
os.remove(raw)
print("ISLAND_MAP", out, w, h)
