# Critter swap plan (2026-12-06, thread "Build Critter Snack Heist, part 2")

Goal: every character (players, bots, bot Rangers, tenants, shop workers) is the Blender critter, starting in The Hollow, with the two squirrel fixes from the owner: the tail no longer fills the camera / clips the head, and the "Paws up!" arms go higher.

Branch: `claude/project-thread-8xom60` (from `build/mvp-1` 786d6d1). Merge it into `build/mvp-1` on the PC before syncing.

## What the branch already has (code, not yet run in Studio)

### Blender (`assets/blender/build_character_anim.py`)
- **Tail split:** `split_tail()` moves the tail faces out of `LowerTorso_Geo` into their own skinned `Tail_Geo` (same bones and weights, seam verts identical, so no cracks). The game can fade it per camera and keep it out of raycasts.
- **Calmer squirrel tail:** `TAIL_TUNE["squirrel"]` scales the Tail1-4 keys by 0.5, caps the upward lift at 6° per bone and the side sway at 14°. Every body clip whose tail keys change gets an `anim_<clip>_squirrel.fbx`; the game already prefers species variants.
- **Paws up:** `PAWS_UP` holds the pose per species. The squirrel gets a wide "V" over its head (arms ~150° out, forearms straighter, paws facing forward, head ducked). Everyone else keeps the approved pose.
- **New checks in `anim_report.json`:** `checks.tail_head_clearance_studs` (closest tail-to-head distance per clip, tune off vs on, all 4 species) and `checks.paws_up` (paw height above the top of the head, + = above). Tune the numbers with `-- --preview` until the squirrel's paws sit above the head and its clearance clearly grows.

### Game code
- `Shared/Config/Critters.luau`: species (Squirrel, Raccoon, Hamster, RedPanda), HipHeights, roles, Possum/Hedgehog migration, tail-fade and camera-offset values, the clip -> AnimationId map (empty until upload; species variant ids are `<clip>_<filekey>`).
- `Shared/CritterAnim.luau`: one Animator wrapper (locomotion, actions, face track, `pickLoco`). Falls back to the Roblox default walk/idle/run/jump/fall/swim ids for clips that aren't uploaded yet.
- `Server/CritterRig.luau`: clones `ServerStorage.CritterRigs.<Species>`, strips `_Geo` suffixes, welds unjointed pieces to LowerTorso, makes tail/outfits/props CanQuery false, sets HipHeight, shows one outfit (`setOutfit`) or strips the rest (`strip`). Spawns players as critters (`spawnPlayer`, CharacterAutoLoads off, team spawns, ForceField, respawn on death). Returns nil when a template is missing, and every caller keeps its old placeholder, so nothing breaks before the import.
- Players: `CritterService` spawns them as their species after the profile loads, swaps outfit on Team change (Civilian / Bandit / Ranger), swaps body in place on species change, and migrates saved Possum/Hedgehog profiles.
- Bots + bot Rangers: `BotService` builds the critter (all outfits kept, switched by team), with locomotion, carry, swim, fall and KO -> ko_loop -> get_up clips.
- Townsfolk: `NpcBody` builds the critter with only its role outfit; `CivilianService` walks/idles with clips and plays the work loop (baker_knead / cashier_idle / cook_flip) while Working; hold-up plays `paws_up` (+ surprised then worried face) instead of the joint hack.
- Client `CritterController`: animates the local critter (replaces Roblox's Animate script for critters), jump/land, KO, idle fidget, blinks, and fades the tail for your own camera when it sits between the camera and the head, plus a small CameraOffset per species.
- Species list updated everywhere (Types, Cosmetics, EconomyService, BotService colors, Civilians looks: tenant_hamster, tenant_redpanda; baker = red panda, cashier = hamster).

## PC steps (Studio session, The Hollow first: placeId 90576063174246)
1. `git fetch origin claude/project-thread-8xom60 && git merge` into `build/mvp-1`.
2. Blender: run `build_character_anim.py -- --preview` to read `checks.paws_up` and `checks.tail_head_clearance_studs`. Adjust `PAWS_UP["squirrel"]` / `TAIL_TUNE` if needed, then a full run (exports + renders). Show Mustafa `final/anim_poses.png` (paws up row) and a squirrel strip before/after.
3. Studio, The Hollow: 3D Importer on `<species>_civilian_R15.fbx` (R15 / custom rig). Rename the `_Geo` meshes to R15 names (CritterRig does it at runtime too, but HumanoidRootPart must be named right in the template), HRP Transparency 1. Then add the other 5 roles' `Outfit_Geo` + props from `outfits/<role>/<species>_<role>_skinned.fbx` as `Outfit_<Role>` / `Prop_<Role>_<Name>`. Save as `ServerStorage.CritterRigs.<Species>` (Squirrel, Raccoon, Hamster, RedPanda). Textures: species `game_512` + `OutfitAtlas_*` SurfaceAppearances.
4. Animations: import the clips (base + `_squirrel` + style/ground variants), run `prep()` from `CritterAnimTools.luau`, publish, and fill `Critters.Clips`. Record the ids in `assets/asset_ids.json`.
5. Sync code, Play in The Hollow: own critter spawns at the right spot, walks/runs/jumps/swims, tail fades behind the head on the squirrel, Bandit outfit on. Bots spawn as critters, KO plays, team outfits switch. Screenshots PC + phone (Device Simulator), FPS with 20 bots.
6. Then Crumbton: townsfolk + workers (work loops), hold-up "Paws up!" on the squirrel shopkeeper, bot Rangers in the ranger outfit. Copy `CritterRigs` into Crumbton's ServerStorage (same templates).
7. Perf check: keepAll outfits on bots/players means 6 outfit meshes per critter in memory (5 hidden). If texture/mesh memory is over PERF_BUDGET on the phone profile, switch players/bots to strip + respawn-on-role-change.

## Open risks
- Skinned outfit pieces moved between imported models must keep binding to the bones by name. If one doesn't deform in Studio, import that role's full `<species>_<role>_R15.fbx` and take its Outfit_Geo from there.
- Avatar Setup / importer must accept the extra Tail mesh and Tail/face bones (ANIM_README phase 2 note).
