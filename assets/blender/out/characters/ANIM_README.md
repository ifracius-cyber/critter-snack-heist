# Critter animation set: rigger-animator handoff (phase 1, Blender only)

Built by `assets/blender/build_character_anim.py` from `character_final.blend`. It writes `character_anim.blend`, the FBX files below, `anim/anim_clips.json` (lengths, loop, priority, markers, channel lists), and `anim_report.json` (skin stats and the clipping and FBX round-trip checks).

```powershell
cd assets/blender
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup out/characters/character_final.blend --python build_character_anim.py
#   -- --preview      quick check (raccoon renders only, no export)
#   -- --no-renders   exports only
```

## 1. Rig type: custom skinned R15 MeshParts with Bones (recommended)
- **One armature, same bone names on all 4 species**: `Root > HumanoidRootNode > LowerTorso > UpperTorso > Head ...`, the 15 R15 bones, `Tail1-4` under LowerTorso, and the face bones (`Eye_L/R`, `Lid_L/R`, `Brow_L/R`, `Mouth_L/R`) under Head.
- **Bone rename:** the HRP bone was called `HumanoidRootPart`. Roblox's character body spec calls the bone under `Root` **`HumanoidRootNode`** (the part is still HumanoidRootPart), so all 4 rigs and every FBX now use that name.
- **Meshes:** 15 `<Part>_Geo` MeshParts plus `HumanoidRootPart_Geo` (a 2x1x1 proxy; make it invisible). The weights are smooth across part seams: a skinned MeshPart is deformed by the bones of its neighbours, so this is a skinned rig, not a rigid one.
- **Why not a rigid Motor6D-only rig:** the critters are one continuous fur body. Rigid parts crack at the shoulders, hips and neck as soon as a joint bends, and the tail and face bones need Bones anyway.
- **Why not layered clothing:** outfits are fixed per role and pre-skinned to the same armature, so they need no cages. That is cheaper on phones.

### R15 naming check
| Bone (FBX) | Roblox part (Pose name) | Roblox Motor6D | Note |
|---|---|---|---|
| Root | (model root) | | non-deform, origin, unscaled |
| HumanoidRootNode | HumanoidRootPart | | renamed (was HumanoidRootPart) |
| LowerTorso | LowerTorso | Root | only bone with translation keys (in place) |
| UpperTorso | UpperTorso | Waist | |
| Head | Head | Neck | |
| Left/RightUpperArm | same | Left/RightShoulder | |
| Left/RightLowerArm | same | Left/RightElbow | |
| Left/RightHand | same | Left/RightWrist | |
| Left/RightUpperLeg | same | Left/RightHip | |
| Left/RightLowerLeg | same | Left/RightKnee | |
| Left/RightFoot | same | Left/RightAnkle | |
| Tail1-4 | Bone under LowerTorso | (Bone) | extra, animated in the clips |
| Eye/Lid/Brow/Mouth _L/_R | Bone under Head | (Bone) | extra, animated only by `face_*` clips |

Still to verify in Studio (phase 2): the HRP proxy mesh name the importer wants (`HumanoidRootPart_Geo` vs `HumanoidRootPart`), and that Avatar Setup accepts the extra Tail and face Bones. Roblox allows optional extra bones as long as the hierarchy is kept.

## 2. Skinning (done)
- **Seam-distance skinning.** Each R15 part blends into its hierarchy neighbours across the shared seam loop: 50/50 on the seam, with a smoothstep falloff. Falloff width in studs: torso 0.17-0.19, upper limbs 0.15-0.17, elbow/knee 0.10-0.11, wrist/ankle 0.06-0.07, neck 0.10. Coincident seam verts get identical weights, so there are no cracks. Max 4 influences, normalized.
- **Tail base:** LowerTorso fades into Tail1 over 16% of the tail (was 8%).
- **Face shells** keep their final weights.
- **Fused contacts:** the QuadriFlow body had fused non-adjacent parts, mostly paws or forearms resting on the hips, plus the squirrel's tail against the head, the red panda's cheek against its shoulder, and the hamster's foot against its thigh. These are now cut apart (rigid) and the openings capped, so lifting an arm no longer drags hip skin with it. The list per species is in `anim_report.json` (`nonhier_seams_cut_and_capped`).
- **Outfits:** pieces copy the body weights (4 nearest body verts, inverse-distance weighted), using only the piece's own segment and its R15 neighbours. That stops shorts from following a paw that rests on the hip. Each role is then **merged into one `Outfit_Geo`** to save draw calls. Hand props (net, rolling pin, spatula, lollipop, snack bag) stay rigid on the hand as `Prop_<Name>_Geo`.
- **Lid texture fix:** every lid UV loop now sits inside a tiny box in the UV of the head-skin polygon right above that eye, so a closed lid shows the surrounding fur (including the raccoon mask colour). **Worried brows:** the inner-brow roll went from 24 to 12 degrees (`face_worried`).
- **Checks:** `final/skin_test.png` shows extreme poses (arms up, arms forward, deep squat, high kick, twist with tail curl) and a face row (closed lids, worried, surprised on all 4). `anim_report.json > checks.outfit_penetration` gives, for each species and role, the share of outfit verts that end up inside the body (newly, compared with rest) across 24 clips x 4 frames.

**Results (build 2026-12-06):**
- **Blended verts:** squirrel 3,098 / 6,692, raccoon 2,030 / 7,009, hamster 1,546 / 7,048, red panda 2,056 / 7,096. Max 4 influences. Fused contacts closed with 8-12 cap faces per species.
- **Outfit penetration:** 2.2% of outfit verts end up newly inside the body on average across all 4 species x 6 roles x 24 clips.
- **Worst case:** 15.6% (squirrel cook, `cheer` with arms up: the tee hem). Under 4% in locomotion.
- **FBX round-trip** (walk, paw_swipe, ko re-imported into Blender): 0.0000 stud error on bone heads.

**Known issues / next:**
- With arms fully overhead (`paws_up`, `cheer`), the short arms meet the giant heads, so those poses keep the paws beside the cheeks.
- Small sleeve and forearm creases remain where paws were fused to the hips.
- The squirrel's tall tail sweeps wide in the shared tail keys. **Fix (2026-12-06):** `TAIL_TUNE` halves the squirrel's Tail1-4 keys and caps lift/sway, exported as `anim_<clip>_squirrel.fbx` for every clip it changes; the tail is its own `Tail_Geo` mesh so the game can fade it for the local camera. Check `anim_report.json > checks.tail_head_clearance_studs`.
- **Paws up (2026-12-06):** per-species pose in `PAWS_UP`; the squirrel gets a wide V over the head (`paws_up_squirrel`). Check `checks.paws_up` (paw height above the head top).
- Ear rims were not touched (no ear bones).

## 3. Files
```
fbx/<species>/<species>_R15.fbx                      body only (smooth weights)
fbx/<species>/<species>_<role>_R15.fbx               body + Outfit_Geo + Prop_*_Geo, roles: civilian (default), bandit, ranger, baker, cashier, cook
fbx/<species>/<species>_LootSack_skinned.fbx         armature + Prop_LootSack_Geo (100% RightHand; placed for the carry pose)
fbx/<species>/outfits/<role>/<species>_<role>_skinned.fbx   armature + that role's Outfit_Geo + props (re-exported with the new weights)
anim/anim_<clip>.fbx                                 one clip per file, armature only, baked 30 fps, frame 0..N
anim/anim_<clip>_<species>.fbx                       species style variant (or a species ground-height version of the KO clips)
anim/anim_clips.json                                 metadata for every clip (use it with CommandBarPrep)
anim/CritterAnimTools.luau                           reference: import prep (channel strip + markers) and a runtime Animator wrapper
final/anim_poses.png  final/anim_strips_<species>.png  final/skin_test.png
```
Textures are unchanged: the species `game_512` maps and `OutfitAtlas_*` maps, applied as SurfaceAppearance. FBX settings: scale 0.01 + FBX_SCALE_ALL, -Z forward, Y up, no leaf bones, baked animation, all bones, simplify 0.

## 4. Studio import (phase 2)
1. **Rig:** use the 3D Importer on `<species>_civilian_R15.fbx` with rig type R15 / custom. Check that the 15 `_Geo` MeshParts appear, along with `Outfit_Geo`, the props and the Bones (`HumanoidRootNode`, `Tail1-4`, face bones). Run Avatar Setup or the rig builder so the RigAttachments and Motor6D joints exist. Set HipHeight from `character_final_report.json` (squirrel 0.75, raccoon 0.70, hamster 0.46, red panda 0.70). HRP Transparency 1, and CanCollide false on the visual parts.
2. **Roles:** import each `<species>_<role>_R15.fbx` once and keep it as a template model in ServerStorage (24 templates). Alternatively, import the body once and swap the outfit by parenting `Outfit_Geo` from `outfits/<role>/...` (it is skinned to the same bone names).
3. **Animations:** in the Animation Editor on the Raccoon template, use Import > From FBX Animation with `anim/anim_<clip>.fbx`. Then run `prep(seq, meta)` from `CritterAnimTools.luau` in the command bar, which:
   - gives **Weight 0** to every Pose the clip must not own (FBX bakes every bone). A face clip then never freezes the body, and a body clip never fights the face track. Pass `upperOnly = true` to make an upper-body copy of clips with `mask: "upper"`, so you can swipe, cast, wave or swing the net while running.
   - sets `Loop` and `Priority`.
   - inserts the **KeyframeMarkers** (FBX cannot carry them): `HitFrame`, `Footstep` (Value L/R), `VFXTrigger` (Value = effect name), `GrabFrame`.

   Publish (Save to Roblox, or Open Cloud asset upload) and fill an action -> AnimationId map.
4. **Playback:** always `Animator:LoadAnimation` (Humanoid > Animator for players, bots and Rangers; AnimationController > Animator for stationary townsfolk workers). Never `Humanoid:LoadAnimation`. Use one locomotion track at a time, actions on top, and a face track on top of everything. Listen with `track:GetMarkerReachedSignal("HitFrame")`. Gameplay stays server-authoritative; markers only time VFX, SFX and client feedback.
5. **Retargeting:** the rotations are joint-relative, so the Raccoon-authored base clips play on all 4 species. LowerTorso translation is in studs. For that reason the KO clips (lying on the ground) come in a per-species version keyed to each HipHeight. If a base clip shows an offset on the hamster in Studio, import that clip's `_hamster` file instead.

## 5. Action -> clip map (for scripters)
30 fps. "Var" means a species version exists: `anim_<clip>_<species>.fbx`, loaded as `<clip>_<species>`, with a fallback to the base clip.

| Game action / state | Clip | Frames (s) | Loop | Priority | Markers / notes | Var |
|---|---|---|---|---|---|---|
| Standing | `idle` | 120 (4.0) | yes | Idle | breathing, weight shift, tail sway | style |
| Idle fidget (every ~12 s) | `idle2` | 180 (6.0) | yes | Idle | looks left and right, tail flick | |
| Walking (Humanoid Running, slow) | `walk` | 32 (1.07) | yes | Movement | Footstep L f8, R f24; AdjustSpeed = speed / 11 | style |
| Running / Sprint | `run` | 20 (0.67) | yes | Movement | Footstep L f5, R f15; AdjustSpeed = speed / 22 | style |
| Snack Bandit tiptoe | `sneak` | 48 (1.6) | yes | Movement | Footstep L f12, R f36 | style |
| Jumping | `jump` | 12 (0.4) | no | Movement | take-off into tuck | |
| Freefall | `fall` | 24 (0.8) | yes | Movement | paws flail | |
| Landed | `land` | 14 (0.47) | no | Movement | squash; Footstep f1, f2 | |
| Swimming (surface) | `swim` | 36 (1.2) | yes | Movement | dog-paddle | |
| Ledge climb (short) | `climb` | 30 (1.0) | no | Action | script moves the HRP up/forward from 0.1 to 0.7 s; GrabFrame f4 | |
| Carrying, standing | `carry_idle` | 90 (3.0) | yes | Idle | sack over the right shoulder (`Prop_LootSack_Geo` visible) | |
| Carrying, walking | `carry_walk` | 36 (1.2) | yes | Movement | Footstep L f9, R f27 | style |
| Carrying, running | `carry_run` | 24 (0.8) | yes | Movement | | |
| Carrying a heavy bag (> 2/3 full) | `carry_walk_heavy` | 44 (1.47) | yes | Movement | slower stride, deeper bob, waddle | |
| Grab loot | `grab` | 18 (0.6) | no | Action | GrabFrame f7 (attach the loot, show the sack); ends in the carry_idle pose | |
| Drop loot | `drop` | 14 (0.47) | no | Action | HitFrame f7: detach the sack, spawn the pickup | |
| Throw loot | `throw` | 22 (0.73) | no | Action | HitFrame f10: release | |
| Paw Swipe | `paw_swipe` | 16 (0.53) | no | Action | VFXTrigger PawGlow f2, HitFrame f6; mask upper | |
| Charge Dash | `charge_dash` | 24 (0.8) | no | Action | VFXTrigger RuneRing f1, DashStreak f8, HitFrame f9 (0.25 s wind-up per SPEC) | |
| Energy Bolt (hold, release) | `energy_bolt` | 24 (0.8) | no | Action | VFXTrigger BoltCharge f2, HitFrame f13 (projectile); mask upper | |
| Took damage | `hit_react` | 14 (0.47) | no | Action | cartoon flinch | |
| KO | `ko` then `ko_loop` | 40 (1.33) / 60 (2.0) | no / yes | Action4 | VFXTrigger Stars f26 / f0; play `face_dizzy` too | ground |
| Respawn / recover | `get_up` | 30 (1.0) | no | Action4 | | ground |
| Held up ("Paws up!") | `paws_up` | 40 (1.33) | yes | Action | + `face_surprised`, then `face_worried` | |
| Emote: wave | `wave` | 36 (1.2) | yes | Action | mask upper | |
| Emote: dance | `dance` | 64 (2.13) | yes | Action | | |
| Emote: cheer | `cheer` | 40 (1.33) | yes | Action | + `face_happy` | |
| Emote: laugh | `laugh` | 30 (1.0) | yes | Action | + `face_happy` | |
| Seated (Seat / bench) | `sit` | 90 (3.0) | yes | Idle | | |
| Riding an animal | `ride_sit` | 40 (1.33) | yes | Movement | AdjustSpeed to the ride gait | |
| Ranger net | `ranger_net_throw` | 26 (0.87) | no | Action | HitFrame f13 (net check); mask upper | |
| Ranger whistle | `ranger_whistle_point` | 44 (1.47) | no | Action | VFXTrigger Whistle f8, then point | |
| Townsfolk baker | `baker_knead` | 40 (1.33) | yes | Action | VFXTrigger Flour f10, f30 | |
| Townsfolk cashier | `cashier_idle` | 120 (4.0) | yes | Idle | Footstep "tap" f64, 70, 76 (counter taps) | |
| Townsfolk cook | `cook_flip` | 40 (1.33) | yes | Action | HitFrame f15 (flip), VFXTrigger Sizzle f30 | |
| Face: blink | `face_blink` | 120 (4.0) | yes | Action4 | always on (face bones only) | |
| Face: neutral / happy / worried / surprised | `face_<expr>` | 2 | yes | Action4 | surprised on grab and alarm, worried while carrying or chased | |
| Face: KO | `face_dizzy` | 30 (1.0) | yes | Action4 | eyes circle, half lids | |

**Species style layers** (variants of idle, walk, run, sneak and carry_walk) are additive layers on the shared clip:
- **Hamster** waddles: rocks side to side over the stance foot, stubby arms out, stride x0.85.
- **Squirrel** is jittery: snappy head glances and tail flicks on stepped noise, bouncier.
- **Red panda** is showy: chest out, chin up, arm swing x1.3, swishy raised tail, flourish wrists.
- **Raccoon** is sneaky: hunched, paws held up in front, side glances, low tail.

**Loot sack:** `Prop_LootSack_Geo` is skinned 100% to RightHand and placed so it hangs over the shoulder in every carry pose. Show it on GrabFrame and hide it on the drop or throw HitFrame. Carry speed: playback speed follows WalkSpeed, and the heavy clip takes over above about 2/3 bag capacity (see `carryLoco` in `CritterAnimTools.luau`).

## 6. Recommendation for player characters, bots, Rangers and townsfolk
Make one skinned template per species x role (from `<species>_<role>_R15.fbx`), all driven by one shared AnimationId map:
- **Players, bots and Rangers:** Humanoid (R15, HipHeight per species) > Animator, with locomotion from Humanoid state.
- **Stationary townsfolk workers:** AnimationController > Animator. They have no Humanoid, are cheaper, and run their work loop plus `face_blink`.
- **Walking tenants:** Humanoid, for pathfinding.

Roblox already throttles animation updates for distant characters. On phones, keep townsfolk at 1 outfit mesh + 16 body parts (the merged `Outfit_Geo` exists for this).
