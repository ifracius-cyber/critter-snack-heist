---
name: World Blueprint (graybox v1) — Critter Snack Heist
owner: world-builder
status: graybox v1, 2026-12-05, not yet run in Studio
reads-with: docs/SPEC.md (§3.3, §5, §8.1, §8.4), docs/CONTRACTS.md §4.2, tools/studio/BuildGameplayGraybox.luau, tools/studio/BuildAssetsKitLibrary.luau
---

# World Blueprint v1

Builders: `tools/studio/BuildGameplayGraybox.luau` (gameplay place) and `tools/studio/BuildAssetsKitLibrary.luau` (assets place). Both are idempotent and print a summary. The gameplay script also checks the expected tag counts.

Axes: +X = east (town), −X = west (Burrow Ring), −Z = north, +Z = south. Ground top is Y = 0, zone floor pads have their top at Y = 0.5 and den plots at Y = 1. 1 unit = 1 stud.

## 1. Top-down map (not to scale)

```
 z=-320 ┌───────────── hedge 16 ───────────────────────────────────────────────┐
        │ houses ×9 (north strip, z -302..-262)                               │
        │══════════════ North Ln (z -208) ═══════════════════════════════════│
 ┌──────┤ B1 Bakery T1  ║ B2 Crumbton Sq + PEN ║ B3 Food Truck Alley T3       │
 │BURROW│ (184,-64)     ║ (400,-104)           ║ lot (600,-104)               │
 │ RING │═[GATE x=80]═══╬═══════ Gate St (z 0) ╬══════════════════════════════│
 │ 20   │ HUB 160×160   ║ B5 Candy Co T2       ║ B6 Picnic Park               │
 │ dens │ B4 houses     ║ (392,96)             ║ fountain (600,104)           │
 └──────┤══════════════ South Ln (z 208) ═══════════════════════════════════│
        │ houses ×9 (south strip)                                             │
 z=+320 └─────────────────────────────────────────────────────────────────────┘
        x: Burrow -480..-80 | Hub -80..80 | HedgeRow 112 | Middle 304 | Market 496 | EastEnd 704 | wall 736
```

## 2. Layout table

| Piece | Center (X, Z) | Size X × Y × Z | Tag / attributes | Notes |
|---|---|---|---|---|
| The Hollow hub | (0, 0) | 160 × 60 × 160 | `HollowSafeZone` volume | `TheHollow` model is **Persistent**. Hedges 16 tall. |
| Hollow Gate | (80, 0) | opening 24 w × 18 h; pillars 6×20×6 at z ±15 | `HollowGate` trigger 4 × 18 × 24, GateId `gate_main` | Only way in or out of the Hollow (whole Hollow is hedged). |
| Snack Swap stall | (56, −28) | 16 × 13 × 12 | `SnackSwap` model | Faces the gate lane. Tutorial step 8. |
| Upgrade board | (56, 30) | 14 × 14 × 1 | none (no SPEC tag) | Tutorial step 9. |
| Ranger Station | (0, −60) | 24 × 15 × 14 | `RangerStation`, QueueLength 0 | |
| Spawns ×4 | (0/16, ±10) | 8 × 1 × 8 | SpawnLocation, Neutral, Duration 0 | `SpawnLocations/HollowSpawn` model, **Persistent** |
| Burrow Ring | (−280, 0) | 400 × 60 × 400 | `BurrowRing` volume | Ring road 24 wide (z ±136, x −404 / −104), link to hub 28 × 60 at x −90 |
| DenPlot 1–8 | x −112 → −448 (pitch 48), z 176 | 40 × 1 × 40 | `DenPlot` (PlotIndex, OwnerUserId 0, DenLevel 0, ShieldUntil 0, ShieldReason "None") | Faces −Z (road). **Atomic** |
| DenPlot 9–12 | x −448, z 96 / 32 / −32 / −96 | 40 × 1 × 40 | same | Faces +X |
| DenPlot 13–20 | x −448 → −112, z −176 | 40 × 1 × 40 | same | Faces +Z |
| Butterbun Bakery (T1) | building (184, −64) | 72 × 16 × 56; volume 144 × 40 × 72 at (212, −64) | `HeistZone` zone_bakery, Tier 1, Unlock 0, "C80,R18,E2,L0" | Doors W (back, tutorial) / S (front, x +20) / E (yard, z −8). 12 spawns, 5 AlarmSlots. Center is 122 studs from the gate. **Atomic** |
| Sugarplum Corner Candy Co. (T2) | building (392, 96) | 80 × 16 × 64; volume 132 × 40 × 80 at (410, 96) | zone_candy, Tier 2, Unlock 2, "C60,R30,E9,L1" | Doors N (x −20), W, E (z +10), S (x +20). 14 spawns, 6 AlarmSlots. About 330 from the gate. |
| Food Truck Alley (T3) | lot (600, −104) | 160 × 12 × 160 (walls 12) | zone_trucks, Tier 3, Unlock 4, "C45,R35,E17,L3" | Gateways W, E, N (x −30), S (x +30). 4 trucks 24 × 11 × 10. 16 spawns, 7 AlarmSlots. About 530 from the gate. |
| Lost & Found Pen | (400, −104) | 28 × 15 × 28, roof at 60% transparency | `LostFoundPen`; `PenInterior` box 24 × 12 × 24 is the teleport target | In the town square on purpose: released critters must still carry 70% home. |
| PenExit 1–3 | (336, −40), (464, −40), (400, −180) | 6 × 0.4 × 6 | `PenExit` ExitIndex 1–3 | 72–82 studs from the Pen. Keep the no-Net 15-stud radius clear of cover. |
| PatrolBeacon ×8 | sidewalk corners: (126,−222) (318,−18) (510,−18) (718,−222) (318,222) (510,222) (718,18) (126,222) | post 1.5 × 10 | BeaconId beacon_01..08 | No collision, so they don't snag chases. |
| TutorialMarker 1–9 | 1 hub (40,0) → 2 gate (92,−2) → 3–5 Hedge Row → 6 inside back door (152,−64) → 7 grab area (170,−58) → 8 Snack Swap → 9 Upgrade board | 3 × 0.2 × 3 | Step 1..9 | Gate to back door is about 100 studs, spawn to back door about 160 (≈9 s at 18). |
| HideSpot ×20 | Bakery 3 (incl. Bumble's trip bin at (125,−44)), Candy 3, Trucks 4, town bushes 6, alley bins 4 | Bin d4 × 5; Bush ball 7 | HideType Bin/Bush, Occupied false; `HidePoint` attachment | |
| Streets | Gate St z 0; North/South Ln z ±208; Hedge Row x 112; Middle St x 304; Market St x 496; East End x 704 | 32 wide (20 road + 2 × 6 sidewalk), flat, no curbs | | Flat so intersections never create steps. |

Zone contents: each `HeistZone` model holds `ZoneVolume` (PrimaryPart), `Geometry` (floor pad, walls with 8 × 10 doorways, props, invisible `Shutter_N` parts with a `DoorSide` attribute), `SnackSpawns` (2 × 0.2 × 2, AllowGolden on every 3rd = 4/4/5) and `AlarmSlots` (1.5 × 0.4 × 1.5, Active false; count = alarms + 2 spares). A design-only `AlarmCount` attribute is added (not in SPEC §8.1).

Den plot interior (local frame, −Z faces the road): BurrowEntrance 12 × 7 × 8 at the back; SafeShelf pedestal 8 × 4 × 4 holding ShelfSlots 1–2 (IsSafeShelf true); two racks 2 × 8 × 18 at x ±17 holding ShelfSlots 3–11 (left) and 12–20 (right) in 3 columns × 3 tiers; TrapSlots 1–8 (4 × 0.2 × 4) on the entry walk; CrumbJar d3.5 h4 at back-left; RideDock 6 × 0.4 × 8 at front-right by the road; low hedges 2.5 tall on the back and sides; front 10 studs open.

## 3. Chase design

| Rule | Value used | Why |
|---|---|---|
| Doorways | 8 w × 10 h, lintel above | Two critters wide; a Ranger can't wall it alone. |
| Low cover (vaultable) | 2.5–4 tall: counters 3.5, flour sacks 3, picnic tables 3, planters 4, fountain 3.5 | Jump is about 7.2, so critters hop it while loaded Rangers path around. |
| LOS blockers | ≥ 8 tall: ovens 10, bread rack 9, candy shelves 8, trucks 11, kiosk 7 (mid), houses, hedges 16 | Breaks Bubble Wand (40) line of sight. |
| Loop obstacles | ≥ 12 wide: display island 14 × 10, gumball tower d12, planters 12 × 12, trucks 24 × 10, kiosk 12 × 12, Pen 28 | Wider than Net reach (8), so you can't net across the obstacle. |
| Speed math | Empty critter 18 > Ranger 17, loaded 12.6 < 17; Ranger sprint 22 for 3 s | Loops and hide spots are what save a loaded critter. Scurry 26 for 0.6 s is about 16 studs, enough to round one loop corner. |

**Chase routes**
1. **Bakery run (T1):** in via the W back door → around the display island ↔ bread rack loop → out the E door into the yard crates (3 crates make a figure-8) → north round the planters (176/256, −150) → Hedge Row → gate. Short and forgiving: about 100 studs to the gate.
2. **Candy run (T2):** four doors mean four escape lines. Gumball tower loop in the middle; shelf rows block LOS. Exit W to Middle St, then Gate St west (about 330). Alt route: exit S → South Ln → Hedge Row, with bushes at (208,40) and (160,160) and the B4 house alleys (16–44 wide) as hide/loop cover.
3. **Truck run (T3):** the lot is a pinwheel of 4 trucks around a kiosk (loops everywhere inside). Exit N gateway → North Ln (long straight, Rangers win on sprint) or W gateway → Crumbton Square planter loops → Gate St. About 530 studs home, so carrying Epics here is a real risk.
4. **Pen release:** the exits ring the square. Planters at (352/448, −136) and (356/444, −68) give immediate cover after the 5 s immunity.
5. **Gate choke:** all critter traffic funnels into the 24-wide gate. Hub-side Rangers can't act (safe zone), but a Ranger can stand just outside. The Coffee Break rule should count the gate as a "door" (see open items).

## 4. Lighting and Workspace (set by the gameplay script; mirror these in default.project.json)

| Lighting | Value | | Atmosphere | Value |
|---|---|---|---|---|
| LightingStyle | Soft | | Density | 0.26 |
| PrioritizeLightingQuality | false | | Offset | 0.12 |
| ClockTime | 17.4 (bright dusk) | | Color | 255,200,168 |
| GeographicLatitude | 30 | | Decay | 150,118,178 |
| Brightness | 2.4 | | Glare / Haze | 0.3 / 1.1 |
| ExposureCompensation | 0.15 | | **ColorCorrection** | Brightness 0.03, Contrast 0.08, Saturation 0.2, Tint 255,243,230 |
| Ambient / OutdoorAmbient | 88,78,104 / 156,138,170 | | **Bloom** | Intensity 0.55, Size 28, Threshold 1.5 |
| ColorShift_Top / _Bottom | 255,214,170 / 120,100,150 | | **SunRays** | Intensity 0.06, Spread 0.55 |
| EnvDiffuse / EnvSpecular | 0.7 / 0.35 | | Street lamps | 18 × PointLight, Range 18, Brightness 1, no shadows |
| GlobalShadows / ShadowSoftness | true / 0.35 | | | |

The script deletes any existing Atmosphere, Bloom, ColorCorrection and SunRays directly under Lighting (template ones stack), then adds `CSH_*` versions. Sky and DepthOfField are left alone.

Workspace: StreamingEnabled true, PauseOutsideLoadedArea, Min 64 / Target 1024, ModelStreamingBehavior Improved, StreamOutBehavior Opportunistic (same as default.project.json). Models: zones and DenPlots **Atomic**; `TheHollow` and `HollowSpawn` **Persistent**.

Collision profiles: **solid** (walls, floors, cover: collide + query), **decor** (benches, lamp posts, low den hedges: collide, CanQuery false), **visual** (canopies, signs, roofs, beacons: no collide or query), **marker** (slots and spawns: 50% transparent, no collide or query), **volume/trigger** (invisible; CanQuery false so LOS raycasts ignore them; HollowGate keeps CanTouch true). Gameplay code should test volumes with `GetPartBoundsInBox(vol.CFrame, vol.Size)` or point-in-box math. CollisionFidelity doesn't apply to these graybox Parts; when kit meshes replace them use Box for decor, Hull for simple solids, and Default only for concave walkables.

## 5. Budget (graybox)
About 1,200 parts and about 72 models in the gameplay place (dens ≈ 820, zones ≈ 140, town ≈ 145, hub/ring/pen ≈ 70, hide spots/beacons/markers ≈ 45). The assets place has about 72 asset models and about 430 parts including grid plates. Final art must stay within SPEC's ≤ 350k visible tris at TargetRadius 1024. Rough worst view (hub + 6 dens + gate street + Bakery) ≈ 120k with §8.4 budgets.

## 6. Kit request list for blender-3d-artist
Proportion references for every item are in the assets place under `Workspace.KitLibrary` (one Model per asset, `TriBudget` attribute, labeled grid). One texture atlas per kit, stylized low-poly, pivot at bottom-center, front = −Z, and every collision-relevant piece exported as a separate mesh.

| Kit | Assets (TriBudget) | Must match graybox dims |
|---|---|---|
| Characters | Critter_Raccoon / Possum / Squirrel / Hedgehog (4,000 each), NPC_Bumble_Badger (4,000) | R15, about 5.5 studs to top of head; tails and spines must not widen the hitbox past about 2.6 |
| Kit_Hollow | HollowGate_Arch 6,000; SnackSwap_Stall 5,000; RangerStation 6,000; TreetopLounge 8,000; UpgradeBoard 3,000 | Gate opening exactly 24 w × 18 h; stall counter height 4 |
| Kit_Crumbton | Road_Tile, Road_CornerTile, Sidewalk_Tile (150); Lamp_Post 400; Fence_Segment 300; Tree 1,500; HouseFacade_A/B/C 2,500; Bench 300; HideSpot_TrashBin 400; HideSpot_Bush 600; PatrolBeacon 300; PenExit_Sign 200; Tutorial_PawPrint 100 | Tiles 20 × 20 (road) and 6 × 20 (walk); house shells 36 × 22–28 × 30–40; bin d4 h5; bush about 7 |
| Kit_Zones | Bakery_Shell 8,000 + Bakery_InteriorKit 4,000; CandyCo_Shell 8,000 + CandyCo_InteriorKit 4,000; FoodTruck_Tacos/Corndogs/Pretzels/Burgers 2,500 each; FoodTruckAlley_Kit 4,000; SqueakAlarm 300; ShutterDoor 400 | Doorways 8 × 10 exactly; walls 16 (shops) / 12 (alley); counters 3.5; ovens 10; trucks 24 × 11 × 10; shutters 8 × 10 × 0.5. Roofs as separate meshes so the client can fade them for the camera. |
| Kit_Den | DenPlot_Base 1,500; Burrow_Entrance 3,000; Den_FloorTier 2,000; Den_Shelf 800; Den_SafeShelf 1,000; Den_CrumbJar 600; Den_Decor ×4 (300) | Plot 40 × 40; rack 2 × 8 × 18 with shelf tiers at 2 / 4.5 / 7 above the plot; safe pedestal top at 4 |
| Kit_Traps | Trap_BananaPeel 200; Trap_StickyHoney 300; Trap_Sprinkler 600; Trap_AlarmSqueaker 300 | Fit inside a 4 × 4 TrapSlot |
| Kit_Props | 16 snacks by id (Common 200, Rare 400, Epic 800, Golden 1,200); HeadStack_Sack 600; Ranger_Hat 400, Vest 600, ButterflyNet 500, BubbleWand 300, Whistle 100; Bubble 300; Pen_BouncyCell 3,000; Ride_BottleCapBoard 800, LidRacer 1,500, TeacupKart 1,500, PineconeScooter 1,200 | Snacks ≤ 3 studs on the longest side (they stack on heads); Pen cell 28 × 15 × 28 |

The bakery and candy shop are split into shell + interior kit (8,000 + 4,000 = SPEC's 12,000 each).

## 7. Open items (for game-director / lead-scripter)
1. **Upgrade board has no tag** in SPEC §8.1. Proposal: tag `UpgradeBoard` (Model), or the UI uses a ProximityPrompt found by name.
2. **Single gate choke.** Consider a second `HollowGate` (GateId `gate_south`) if gate camping shows up in playtests. Also, Coffee Break should treat a `HollowGate` as a "door".
3. Shutter placeholders (`Shutter_N`, attribute `DoorSide`) are invisible and non-colliding. ZoneService decides how "exits only" works while Closing.
4. `AlarmCount` attribute on HeistZone models is design data only. Constants.luau stays the source of truth.
5. The tutorial path is about 100 studs from the gate, not the 120 in SPEC §3.1 (the bakery center is 122). It fits the 8–25 s beat either way.
