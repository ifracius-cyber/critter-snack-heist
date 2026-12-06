# Critter Snack Heist handoff (2026-12-06 12:30 UTC)

Supersedes the 06:00 UTC handoff. Also in project files: rob-run-reimagined/HANDOFF_2026-12-06.md.

Read first: memory `/channel_private/rob-run-project.md` (all decisions + rules), repo CLAUDE.md, docs/PLAYBOOK.md.

## How we work
- Mustafa = director. Every choice goes to him as an MCQ decision card in his voice (casual, short, "we want…", light punctuation). Visual questions need images.
- Show visuals inline: the running preview page is https://claude.ai/artifact/7gq7ybnaNbpdESbnNGKbXS (slug 36267e81-680c-43ef-b813-617a31f297cd). Source html + jpgs were in /home/user/vis (container, may be gone); originals in /mnt/project-files/rob-run-reimagined/previews/.
- Fetch repo images: `gh api -H "Accept: application/vnd.github.raw" "repos/ifracius-cyber/critter-snack-heist/contents/<path>?ref=build/mvp-1"` (try `assets/` and `Assets/`).
- Work happens on his PC via a Remote Control session (Studio MCP + Blender bpy). Repo ifracius-cyber/critter-snack-heist, branch build/mvp-1.
- The PC session hit his plan usage limit at 12:25 UTC; it resumes on its own at 15:40 UTC (9:40 AM Chicago). The new thread will need its own Remote Control session once that one is done; don't double up.
- Standing rules: everything visible is Blender-modeled with full PBR; parts only for invisible collision/triggers. No gradients in UI. Kid-safe Mild rating (no guns: hold-up uses magic paw power). Mid-range phone 30+ FPS. Park, never delete. No publishing for 2-3 weeks. Deletes/irreversible steps need his typed words.

## Places (experience "Assets-RobRun", universe 10781592315)
- Crumbton / gameplay (start place): placeId 105269257402040. Island city (option 3) modeled in Blender, import into Studio is the next step.
- The Hollow "12062026_2": placeId 90576063174246. 20 dens, hub, bots live.
- Assets library "12062026_1": placeId 109324765792238 (KitLibrary + Showroom).
- Teleports are simulated in Studio until publish (no publish for 2-3 weeks).

## Open cards / waiting on Mustafa
- No open decision cards. Hold-up aim tool card was never answered (default magic paw power).
- Later on him: create passes/dev products (product IDs are 0), maturity questionnaire, rename experience; confirm CatchingAnimalsPack paste into asset place.

## Decided today
- Island: option 3 (curved downtown streets, forested NW hill + Hollow Gate tunnel, wavy cliff coast). Fully modeled in Blender.
- Critters: Squirrel, Raccoon, Hamster (honey-cream), Red Panda. Hedgehog/possum shelved. All 6 role outfits approved.
- New downtown heists: Sprinkle Ring Donuts (den Lv1), Frosty Paws Creamery (Lv3), Crunchtime Cereal Depot (Lv5, top). Modeled + polished.
- Shop signs: physical neon signs for all 6 shops (modeled; render neon_signs.png).
- HUD: no ring row on screen. Each shop's progress ring floats over the building and fades by distance (fades out at the door); same rings on a new Map (button / M) with pins. "Bag 0/6" replaced by a Backpack button with count badge + panel (rarer snacks take 2 slots). Health bar bottom centre, green→yellow→orange→red, hit flash, damage trail.
- Storage: project stays in OneDrive, pinned "Always keep on this device". Big .blend files backed up to Google Drive "My Drive\Critter Snack Heist backups" (23 files, 330 MB); new .blend files gitignored; code + exports on GitHub.
- Hold-up aim tool card (magic power vs toy blaster) was never answered; default = magic paw power.

## Done (verified with renders/tests)
- Bots: passive, retaliate ~14 s only; Ranger vision cone + ?→! meter, chase + net to Pen; shop workers call Rangers; hold-ups block calls; tenants with routines. Full loop tested in Crumbton.
- The Hollow: 20 dens spread out (340+ studs apart), trails, den compass, art pass (mesa ranges, cliff ring, canyon pockets, oases, 120→20 lights), pass 2 cliff fixes.
- Water: shallows→deep, swell, ripples, shoreline foam (+15 draw calls).
- City texture pass, downtown 27 buildings + ~550 street props, skyline colour fix, no blank street walls, prop scale fix.
- 61 gameplay props modeled, textures squeezed 120→44 MB.
- Critters: skinned, 42 shared animations, per-species walk styles.

## In progress / next (in order)
1. Import the new Blender island into Crumbton Studio; re-place shops, carts, hide spots, spawns, Pen, tunnel; foam to new coast; make swim-out current always win.
2. Place 3 new heist shops with workers, alarms, Ranger patrols, loot; put up neon signs.
3. Critters in game: fix squirrel tail vs camera + clipping, squirrel "Paws up" arms higher; then players/bots/Rangers/townsfolk switch (Hollow first). Code + Blender changes ready on branch `claude/project-thread-8xom60`; PC steps in `docs/progress/CRITTER_SWAP_PLAN.md`.
4. Build HUD v2 as decided above (world rings, map, backpack, health bar). Screenshots PC + phone.
5. Lighting/shading pass on both places (Future vs ShadowMap test, atmosphere, bloom for neon, dusk preset). Before/after + FPS.
6. QA scan: gaps, floating/sunk props, chairs facing tables, clipping, scale, duplicates. Auto-fix + list + before/after.
7. Hollow Gate tunnel rebuild: deep dark realistic tunnel (curved, damp, lamps fading to black, no back wall).
8. Hollow open floors: more rock/shrub clumps; aerial looks square/hazy (weekly polish).
9. Leftover: ~1,328 small .git loose objects still online-only in OneDrive; re-check, ask him to make sure OneDrive isn't paused if stuck.
Later roadmap: animal rides, tutorial, leaderboards, VFX/SFX/music, camera feel, perf sign-off, weekly bug-bash. On Mustafa later: passes/products, maturity questionnaire, rename experience.

## PC session state when it stopped (usage limit, ~12:25 UTC)
Six background agents were cut off mid-task. Their files are on disk and committed as one WIP commit right after this handoff ("WIP: agents stopped by usage limit"). Nothing was reported or reviewed, so **verify each before trusting it**:
| Task | Evidence on disk | Where it stopped / what to check |
|---|---|---|
| Island import into Crumbton (+ 3 heist shops + neon signs) | `docs/progress/32_before_*`, `32_after_*` (aerial, downtown, harbor, street, spawn, beauty), `32_neon_*` day/dusk; `Config/Zones.luau`, `Snacks.luau`, `Island.luau`, `Civilians.luau`, `BoundaryService.luau` modified; `tools/studio/ImportCrumbtonIsland*.luau` | Was writing the CONTRACTS log / NOTES / HANDOFF, so the import looks done. Check in Studio: zones donuts/creamery/cereal wired + playable, swim-out current now beats swimmers, AllInOne off, CHANGED_v2 meshes swapped, Blender-only audit = 0, perf numbers (never reported). |
| HUD v2 (world rings, Map, Backpack, health bar) | New `BackpackController`, `MapController`, `ZoneInfo`, `NeonSignController` (from the import agent), `Config/MapView.luau`; Assets/ui sprites + `Assets/ui/map/`; `HudController.luau` modified | **Stopped while rewriting HudController**, so it may be half-written. Diff it against 58e9f91 before syncing. Not Play-tested; no 36_* screenshots yet. |
| Lighting pass (both places) | `34_light_before/after_*` incl. shop interior, dusk Crumbton + Hollow | Was writing the NOTES row; Crumbton after-FPS not measured; the day/evening-cycle opinion for a card never came. Check `tools/studio/LightingPreset.luau` exists. |
| QA placement scan | `35_qa_hollow_*` (before/after for sign, lantern, pot), `QA_MESH_CHECK.json` | The Hollow was scanned + partly fixed; it was on the asset place; **Crumbton not scanned yet** (it was waiting for the import). Check `tools/studio/QAScanPlacement.luau` / `QAFixPlacement.luau`, and that fixes parked rather than deleted. |
| Hollow Gate dark tunnel | `Assets/blender/build_hollow_tunnel.py` | Was fixing its sightline test (lines slipping past the front wall). Renders and Studio placement are not done. |
| Critters into the game | Commit 2005466 (squirrel tail split, calmer tail, higher Paws up, CritterRig/CritterAnim, players/bots/townsfolk load critters with placeholder fallback) | The Studio import/upload of the rigs + 42 clips and the Hollow test status are unknown; check `Assets/asset_ids.json` "characters"/"animations" and `CRITTER_SWAP_PLAN.md`. |
Other loose ends: `Assets/_sync/` (sync output, can be gitignored), `Assets/blender/merge_upload_fbx.py` and `render_island_map.py` (agent helpers). The git `fsck --full` OneDrive issue (1,328 loose objects online-only) is not re-checked yet.

## Workflow that works
- Code sync (no Rojo yet): `node tools/sync/sync_to_studio.js <outDir>` then run each `sync_N.luau` through Studio MCP `execute_luau` (Edit).
- Studio-only test bridge: `ServerStorage.DevHook:Invoke(service, fn, ...)` and `("__profile","set",player,path,value)`. Never `require()` services from the command bar (separate module copies).
- Blender: build scripts in `assets/blender/` (kit, heroes, props, icons); 21 shared textures; FBX ≤ 19 MB; placement from `_PartCentres.json` (importer adds random yaw + 180° flip), collision from `_Collision.json`, sign text on invisible plates ~1.2 studs proud of sign meshes.
- Uploads: Studio MCP `open_cloud_invoke` (owner approved; folder `...\Rob Run Recreation\Assets` approved). Ids in `assets/asset_ids.json` (on disk the folder is `Assets/`; git tracks `assets/`; stage with `git add -A assets` or update-index).


## Docs
SPEC v0.4 (owner decisions log at top), CONTRACTS v2, PLAYBOOK (owner rules: realistic world + cartoon critters, Blender buildings, character-powered VFX, no UI gradients / textured hand-shaded sprites, Canva for 2D UI), `docs/art/UI_STYLE.md`, `docs/art/PERF_BUDGET.md` (mid-range phone 30 FPS), `docs/progress/` (NOTES, PLAYTEST log, CHECKLIST, screenshots).

