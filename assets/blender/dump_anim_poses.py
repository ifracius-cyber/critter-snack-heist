"""Dump every critter clip as joint rotations in the parent-aligned rest frame (Blender armature axes) for the
Roblox KeyframeSequence writer (tools/studio/gen/write_anim_rbxmx.js). Same clips/variants/frames as
build_character_anim.py make_action (base = raccoon rig, no style; variants = species rig + its style).

  blender --background --factory-startup out/characters/character_final.blend --python dump_anim_poses.py
Output: out/characters/anim/anim_poses.json  {fps, clips: {<name or name_species>: {loop, priority, T, face,
        markers, frames: [{f, bones: {bone: [r00..r22 (9), tx, ty, tz]}}]}}}
"""
import json
import os
import sys

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import build_character_anim as A  # noqa: E402


def main():
    for k in A.SPECIES:
        arm = bpy.data.objects[A.ARM_NAME[k]]
        b = arm.data.bones.get("HumanoidRootPart")
        if b:
            b.name = "HumanoidRootNode"
    rigs = {k: A.Rig(bpy.data.objects[A.ARM_NAME[k]]) for k in A.SPECIES}
    A.solve_carry(rigs["raccoon"])
    out = {"fps": A.FPS, "clips": {}}

    def dump(rig, cl, c):
        frs = A.frames_of(cl)
        if cl["T"] <= 2:
            frs = [0, 1]
        keyset = A.FACE if cl["face"] else A.BODY_KEYED
        frames = []
        for fr in frs:
            src = fr % cl["T"] if (cl["loop"] and fr == cl["T"]) else fr
            if cl["T"] <= 2:
                src = 0
            b = rig.basis(A.eval_clip(cl, src, c))
            bones = {}
            for bn in keyset:
                q, loc = b.get(bn, (A.Quaternion(), A.Vector()))
                R = rig.r3[bn] @ q.to_matrix() @ rig.i3[bn]
                t = rig.r3[bn] @ loc
                bones[bn] = [round(R[i][j], 6) for i in range(3) for j in range(3)] + [round(x, 5) for x in t]
            frames.append({"f": fr, "bones": bones})
        return dict(loop=cl["loop"], priority=cl["priority"], T=cl["T"], face=cl["face"], mask=cl["mask"],
                    markers=[dict(name=m[0], frame=m[1], value=m[2]) for m in cl["markers"]], frames=frames)

    for name, cl in A.CLIPS.items():
        out["clips"][name] = dump(rigs["raccoon"], cl, A.ctx_for("raccoon", rigs["raccoon"], style=False))
        for key in A.SPECIES:
            if cl["style"] or cl["ground"] or key in cl["tuned"] or A.tail_tune_changes(cl, rigs[key], key):
                out["clips"][f"{name}_{key}"] = dump(rigs[key], cl, A.ctx_for(key, rigs[key], style=cl["style"]))
    p = os.path.join(A.ANIMD, "anim_poses.json")
    with open(p, "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("[dump] wrote", p, len(out["clips"]), "clips")


main()
