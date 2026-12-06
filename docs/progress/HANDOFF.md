# Build-lead handoff (2026-12-06 ~06:00 UTC)

Snapshot of where the Critter Snack Heist build stands, for whoever picks up next (a fresh session of the build lead, or a teammate).

## Places (experience "Assets-RobRun", universe 10781592315)
- **Crumbton / gameplay (start place)** placeId 105269257402040. Graybox city + v2 markers (`tools/studio/GrayboxV2Markers.luau`), `workspace.AllInOne=true` runs city + Hollow logic on one map for testing. Real Blender buildings placed: Butterbun Bakery, Sugarplum Candy Co., Food Truck Alley, Ranger Station, Hollow Gate Plaza, 21 houses (3 variants) + 97 street props (lamps, traffic lights, palms, hydrants, bins, planters, benches) — `tools/studio/PlaceHousesStreets.luau`, NOTES row 18. Town is all Blender models now except small graybox street furniture/cover pieces. Replaced graybox parts are parked in `ServerStorage.PendingAssets.*` (never deleted).
- **Assets library** "12062026_1" placeId 109324765792238: `Workspace.KitLibrary` (graybox kit) + `Workspace.Showroom` (props, VFX gallery, Kit_Buildings).
- **The Hollow** place: not created yet (owner action). Put its id in `src/ReplicatedStorage/Shared/Config/Places.luau`.

## Workflow that works
- Code sync (no Rojo yet): `node tools/sync/sync_to_studio.js <outDir>` then run each `sync_N.luau` through Studio MCP `execute_luau` (Edit).
- Studio-only test bridge: `ServerStorage.DevHook:Invoke(service, fn, ...)` and `("__profile","set",player,path,value)`. Never `require()` services from the command bar (separate module copies).
- Blender: build scripts in `assets/blender/` (kit, heroes, props, icons); 21 shared textures; FBX ≤ 19 MB; placement from `_PartCentres.json` (importer adds random yaw + 180° flip), collision from `_Collision.json`, sign text on invisible plates ~1.2 studs proud of sign meshes.
- Uploads: Studio MCP `open_cloud_invoke` (owner approved; folder `...\Rob Run Recreation\Assets` approved). Ids in `assets/asset_ids.json` (on disk the folder is `Assets/`; git tracks `assets/`; stage with `git add -A assets` or update-index).

## Docs
SPEC v0.4 (owner decisions log at top), CONTRACTS v2, PLAYBOOK (owner rules: realistic world + cartoon critters, Blender buildings, character-powered VFX, no UI gradients / textured hand-shaded sprites, Canva for 2D UI), `docs/art/UI_STYLE.md`, `docs/art/PERF_BUDGET.md` (mid-range phone 30 FPS), `docs/progress/` (NOTES, PLAYTEST log, CHECKLIST, screenshots).

## Open with the owner
- Q16 UI theme (4 mockups from the coordinator) → then Canva UI sprites + UI rebuild (also remove TextScaled per PERF_BUDGET).
- Q17 icon style (board: https://claude.ai/artifact/JoXo9DLhrj3GamfVfQamFK; 43 Blender icons in `assets/ui/icons`).
- 2-player test (owner starts Test → Clients and Servers, 2 players) for PvP, Ranger net → Pen, raids/safes.
- Next build after houses/streets: den settlement in The Hollow.

## Roadmap to completion (owner order, 2026-12-06)
1. Foliage kit + wind + cartoon sky (in progress: build_foliage.py / PlaceFoliage.luau / WindController).
2. Shop + HUD rebuild in Bakery Wood (in progress; sprites/glyphs/icons uploaded, ids in asset_ids.json).
3. The Hollow split: owner made place "12062026_2"; needs it OPEN in Studio to read its placeId → Config/Places.luau, move dens + Burrow Ring there (desert-outskirts settlement), real TeleportService (works only in a published game).
4. Den settlement build (Blender).
5. Bots: defend dens, crack safes, use rides/keys/crates (BotService, Actor proxies; Studio toggle workspace attribute DevBots).
6. Critter characters (4 species, R15-compatible rigs + animations) + animal rides.
7. Tutorial / onboarding. 8. Leaderboards. 9. Monetization: owner creates passes/products → ids into Config/Monetization.luau. 10. Integration checklist + publish test.
Also pending from owner: paste CatchingAnimalsPack into the asset place (lay out in Showroom.Characters).

## Known gaps
Tutorial, crews, ping/emote wheels, leaderboards, traps, Nibble minigame, critter character rigs, real ride models, monetization ids (0), Server Authority, Rojo install, kitchen untested.
