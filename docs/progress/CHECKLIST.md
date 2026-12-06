# Integration checklist: MVP build 1 (branch `build/mvp-1`, 2026-12-06)

## Where things are
| Thing | Location |
|---|---|
| Experience | "Assets-RobRun" (universe 10781592315). Rename to "Critter Snack Heist" in Creator Hub when ready. Age rating currently shows 13+; fill out the Maturity & Compliance Questionnaire (target: Mild). |
| Crumbton (city, START place) | placeId 105269257402040. Graybox world (1,198 parts, all CollectionService tags) + synced code. `workspace` attribute `AllInOne=true` runs city + Hollow logic on this one map for testing. |
| Assets library place | `12062026_1`, placeId 109324765792238. `Workspace.KitLibrary` (graybox kit) + `Workspace.Showroom` (real props, VFX gallery). |
| The Hollow (dens) | **Not created yet.** Owner: Asset Manager → Places → Add New Place → rename "The Hollow", then put its placeId in `src/ReplicatedStorage/Shared/Config/Places.luau` (currently 0 → travel is logged, not teleported). |
| Design | `docs/SPEC.md` v0.4 (owner decisions log at top), `docs/CONTRACTS.md` v2, `docs/PLAYBOOK.md` |
| Code | `src/` (72 Luau files, `--!strict`), Rojo layout in `default.project.json` |
| 3D | `assets/blender/*.py` (build/bake/export), previews in `assets/blender/out/previews/`, FBX + baked maps in `assets/blender/out/fbx/` (gitignored, regenerate with the scripts) |
| VFX | `assets/vfx/` flipbooks/singles/meshes + README with emitter settings |
| Uploaded asset ids | `assets/asset_ids.json` (23 models, 22 images, all moderation-approved) |

## FBX / asset import (already done once; for future assets)
1. Build: `blender --background --factory-startup --python assets/blender/build_prop_kit.py -- --out assets/blender/out`, then `export_fbx.py`.
2. Upload: Studio MCP `open_cloud_invoke` POST `/assets/v1/assets` (assetType Model) from the approved folder `...\Rob Run Recreation\Assets`; poll the operation; or Studio → Import 3D by hand.
3. Insert, then verify: textures (SurfaceAppearance Color/Normal/Roughness/Metalness), scale (1 Blender unit = 1 stud has held so far), Anchored = true, yaw reset (fronts face −Z → rotate 180° for showroom), CollisionFidelity Box for decor.
4. Record the id in `assets/asset_ids.json`. Inserted models are packages; repairs live on the copy only.
5. For gameplay use: copy snack models into `ReplicatedStorage.Assets.Snacks` in Crumbton (name = SnackId). ZoneService falls back to placeholder parts until then.

## Script sync
- Stopgap (works now): `node tools/sync/sync_to_studio.js <outDir>` then run each `sync_N.luau` with Studio MCP `execute_luau` (Edit). Replaces `ReplicatedStorage.Shared/Packages`, `ServerScriptService.Server`, `StarterPlayerScripts.Client`.
- Proper: install Rojo 7.7 (rokit/aftman or GitHub release) + Rojo Studio plugin, `rojo serve`, connect. Not installed yet.

## Play Solo test (Crumbton place)
1. Studio → Play. Output should show `[Main] City server ready (contract v2, 32 services, AllInOne)` and DataService falling back to in-memory profiles (Studio API access off is fine).
2. HUD: zone list with live timers top-left, Crumbs + Gumdrops pills top-center, bag meter, Shop/Den/Settings buttons left. Verified 2026-12-06.
3. Walk to an open zone (Bakery tan, Candy pink, Food Trucks orange). Pull up the bandana (Snack Bandit) and hold the prompt on a snack to grab it; bag meter and WalkSpeed should change.
4. Exit through a Burrow Tunnel / Hollow Gate: carried snacks bank (AllInOne: you arrive at your den as Bandit).
5. Combat: as Bandit, Paw Swipe / Charge Dash / Energy Bolt; Civilian attacks must be rejected (check Output).
6. Ranger: enlist at the Ranger Station (cap 30%); Net only arrests Bubbled or ≤ 40 HP Bandits → Pen 15 s.
7. Den: Build Mode placement rejects overlaps/door path; safes refuse cracking when owner offline; oven skip price.
8. Turn on Studio API access (Game Settings → Security) to test real DataStore session locking; test v1 → v2 profile migration.

## What works (verified in Studio)
- Gameplay place boots the v2 server (32 services) and client (HUD, toasts, shop shell, settings, touch controls, Input Action contexts with Critter active).
- 3 zones cycle Open/Closing/Restocking; 42 snack pickups spawn; ServerState (season 48, Ranger cap, golden tick) populated.
- Graybox world with full tag manifest; asset showroom with real textured props and live VFX.

## Written but not yet playtested
Grab/carry/extract, Heat, combat hit validation + KO respawns, Ranger kit + Pen, rides (placeholder chassis), safes/raids, build mode, kitchen, travel/teleport, presence + cross-server raid alerts, shop ProcessReceipt (needs real product ids), session lock across 2 servers.

## Stubbed / TODO
Tutorial, Crew/Hand-Off, Social (ping/emote wheel), Rewards/daily, Rewarded ads, Leaderboards, Telemetry, Traps, Nibble Lock minigame (fixed 3 s), Night-Lights, matchmaking, raids on dens whose owner is in another server, stash hauls, real ride rigs, critter character rigs (players currently use their own avatar), VfxController wiring of the new VFX assets, game-feel effects (shake/hit-stop/slow-mo), real monetization ids (all 0), Server Authority, Rojo install.

## Owner to-dos
1. Create "The Hollow" place (see above).
2. Paste `CatchingAnimalsPack` (main place → ServerStorage → PendingAssets) into the asset place; I'll lay it out.
3. When ready: create passes/dev products and share the ids (or have me create them via Open Cloud).
4. Maturity questionnaire + experience rename.
