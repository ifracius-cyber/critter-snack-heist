# Build progress log

| # | Screenshot | When (UTC) | Note |
|---|---|---|---|
| 00 | `00_baseline_empty_place.png` | 2026-12-06 01:05 | Start place of the Assets-RobRun experience (placeId 105269257402040) before work: Baseplate + default Lighting only. Owner chose option A: this place becomes the Critter Snack Heist gameplay place; an "Assets" sub-place will hold the kit library. |
| 01 | `01_graybox_overview.png` | 2026-12-06 01:22 | `tools/studio/BuildGameplayGraybox.luau` run live: 1,198 parts, 70 models. Left: The Hollow hub + Burrow Ring with 20 dens. Middle: Hollow Gate. Right: Crumbton town grid with Butterbun Bakery, Sugarplum Corner Candy Co., Food Truck Alley, Lost & Found Pen. Tag check OK (HeistZone 3, SnackSpawn 42, AlarmSlot 18, DenPlot 20, ShelfSlot 400, TrapSlot 160, HideSpot 20, PatrolBeacon 8, PenExit 3, TutorialMarker 9...). The colorful voxel models along the bottom are the owner's `CatchingAnimalsPack` (not part of the graybox). |
| 02 | `02_hollow_and_dens.png` | 2026-12-06 01:22 | The Hollow and Burrow Ring dens. |
| 03 | `03_town_and_zones.png` | 2026-12-06 01:22 | Town streets and the three heist zones. |

Known issues from this run:
- `Workspace.ModelStreamingBehavior` can't be set from a script ("not a valid member" in this Studio build); set it in Workspace properties by hand or via Rojo project.
- Template `Workspace.Baseplate` still present (owner's call whether to delete).
- `CatchingAnimalsPack` (35.6k instances, 7 scripts, no risky API use found) overlaps the town's south house row; planned to move into the Assets sub-place.
| 04 | `04_graybox_clean.jpg` | 2026-12-06 01:24 | Gameplay place after moving `CatchingAnimalsPack` and the template Baseplate to `ServerStorage.PendingAssets` (owner chose to keep the Baseplate parked). |
| 05 | `05_assets_kit_library.jpg` | 2026-12-06 01:45 | Asset place `12062026_1` (placeId 109324765792238): graybox kit library from `tools/studio/BuildAssetsKitLibrary.luau` (Kit_Hollow, Kit_Crumbton, Kit_Zones, Kit_Den, Kit_Traps, Kit_Props, Characters). |
| 06 | `06_showroom_props.jpg` | 2026-12-06 02:15 | Showroom: 21 detail-pass PBR props uploaded once (ids in `assets/asset_ids.json`), all textured, anchored, upright, true scale, on labeled pedestals. |
| 07 | `07_showroom_vfx_gallery.jpg` | 2026-12-06 02:19 | VFX gallery: 8 flipbooks (tier-tinted + color variants) as live ParticleEmitters plus sheet previews, 4 single textures, charge ring + rune disc meshes. Asset place saved (version 6). |
| 08 | `08_playtest_hud_v2.jpg` | 2026-12-06 02:25 | Play Solo with CONTRACTS v2 code: server ready (32 services, AllInOne), HUD zone timers, currency pills, bag meter, left buttons. Player uses own avatar until critter rigs exist. |
| 09 | `09_plaza_spawn_civilian.jpg` | 2026-12-06 02:50 | After playtest fixes: new players spawn as Civilian in the Hollow Gate Plaza next to the tunnel. See PLAYTEST_2026-12-06.md. |
| 10 | `10_ko_overlay_health_heat.jpg` | 2026-12-06 03:00 | Client feedback wired: KO overlay (dizzy stars, countdown), HealthBar + Heat meter, VfxController for all server effect ids. No client errors. Copy nit: says "Heading home" even without a den (respawns in town). |
| 11 | `11_butterbun_bakery_in_roblox.jpg` | 2026-12-06 04:50 | Butterbun Bakery (Blender hero building) uploaded once (assets 135974195349939 exterior, 123222696490817 interior; moderation Approved) and placed in the asset place showroom: 7 exterior MeshParts all textured (Color+Normal), interior given the shared SurfaceAppearances, ~97x60x86 studs, anchored. 8,624 tris LOD0. |
| 12 | `12_butterbun_bakery_in_map.jpg` | 2026-12-06 04:55 | Butterbun Bakery swapped into the gameplay map (StaticGeometry): exterior + interior aligned (importer yaw corrected), footprint centre (184, 0.5, -64), sign faces south; 20 invisible collision boxes from the Blender JSON, MeshParts CanCollide/CanQuery/CanTouch off + Box fidelity, ModelStreamingMode Atomic; gray shell (walls/lintels/sign) parked in ServerStorage.PendingAssets.GrayboxBakeryShell; zone volume, spawns, alarms, furniture kept; all 3 doorways raycast CLEAR. Script: tools/studio/PlaceButterbunBakery_Collision.luau. |
