# Blender-only audit (2026-12-06)

Owner rule (PLAYBOOK, standing): everything visible is a Blender model with stylized-realism PBR. Roblox parts are only invisible collision, triggers and markers.

## Result
| Place | Visible non-mesh parts |
|---|---|
| The Hollow (90576063174246) | **0** ✅ |
| Crumbton (105269257402040) | **1,239** |
| Templates in ReplicatedStorage / ServerStorage | 0 (runtime items are made in code, see below) |

### Crumbton breakdown
1. **AllInOne den area on the city map (~900 parts):** DenPlot_01..20, DenDoor, CrumbJar, BurrowRingGeo, TheHollow static, HollowSpawn. This is redundant now that The Hollow is its own place, so park it in PendingAssets during the island rebuild and set `AllInOne` off in Crumbton.
2. **Markers left visible (~120):** SnackSpawn_*, KeySpawn_*, CrateSpawn_*, GadgetSpawn_*, IngredientSpawn_*, AlarmSlot_*, RespawnPoint_*, CartSpot_*, TutorialMarker_*, PatrolBeacon_*, PracticePad, TunnelArrival, MouthFloor, FloorPad. Fix: Transparency 1 (plus a Blender visual only where the player should see something, e.g. the patrol beacon light, alarm box).
3. **Gameplay props still graybox (~200), which need Blender models:**
   - **Heist zone interiors:**
     - Bakery: Oven1-3, BreadRack, FlourSacks, Counter.
     - Candy: CandyBin1-2, GumballTower, Lollipop, DisplayIsland, ShelfRow1-3.
     - Trucks: CondimentKiosk, Kiosk, Booth.
     - Shared: Closet + Door ×5, Walls, Ceilings, Floors, Lintels, BackPlates, Awnings.
     - Crane (CraneArm/Post).
   - **Snack Swap carts** (×3, Body/Awning/Pole), Jar/Lid/Panel ×20 (crumb jars), LoosePile ×20.
   - **Lost & Found Pen:** walls, roof, floor, sign, exit gates + signs.
   - **Travel:** Tunnel lobbies (×3, lobby signs), Burrow Tunnel mouths, trolley stops/pads (poles, signs).
   - **Ride garages** (posts, roofs), crate dock + crate stacks, yard crates/fence/garden planter.
   - **Boards and hubs:** UpgradeBoard, GadgetBurrow, SnackSwap counter, RangerStation desk, Board/Desk/Deck/Mound.
   - **Night-light posts** (NightLight, NightLightPost ×3), picnic tables ×2, bench.
4. **Runtime parts made in code** (`Instance.new("Part")`) in PickupService (snack/loot items), BuildService (build-mode furniture/safes ×2), RideService (rides), BotService and BoundaryService. These must become cloned Blender templates (ReplicatedStorage.Assets.*), with the code switched to clone them.
5. **Not yet built at all:** critter characters (4 species), animal rides, snack item set, coins/Crumbs, keys, gadgets, build-mode furniture + safes, VFX meshes. They're already on QUALITY_ROADMAP; they now follow the full PBR spec.

## Plan
| Step | Who | When |
|---|---|---|
| A. Crumbton island rebuild re-places everything from the Blender island `_Layout.json`, parks the AllInOne den area, sets markers to invisible | world-builder (Crumbton) | after the owner okays the island top-down |
| B. **Gameplay props kit** (everything in §3) with stylized-realism PBR, trim sheets, LODs | blender-3d-artist | now (Blender only) |
| C. **Item kit**: snack items (each sellable snack type), Crumbs coins, keys, crate, gadgets, loot pile, build-mode furniture set + safes | blender-3d-artist | after B (or in parallel if budget allows) |
| D. Code: PickupService/BuildService/RideService/BotService/BoundaryService clone Blender templates instead of `Instance.new("Part")` | lead-scripter | after C |
| E. Critters + rides (sculpt, rig, PBR fur/skin, animations) | blender-3d-artist + rigger-animator | QUALITY_ROADMAP weeks 1–2 |
| F. Re-audit both places (this script) → target 0 visible non-mesh parts | build lead | every weekly bug-bash |

Re-audit snippet: count `BasePart` that are not `MeshPart`/`Terrain` with `Transparency < 1` under `workspace`.
