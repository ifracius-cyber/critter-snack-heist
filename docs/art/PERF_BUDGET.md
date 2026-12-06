---
name: Performance Budget — Critter Snack Heist (map, assets, UI)
owner: world-builder / blender-3d-artist / ui-gameplay-scripter
status: v1, researched 2026-12-05
target: OWNER-CONFIRMED device floor = mid-range phone ~3–4 years old, 30+ FPS
reads-with: docs/PLAYBOOK.md §5 (Engine/world, Art direction), docs/world/BLUEPRINT.md, docs/art/UI_STYLE.md
---

# Performance Budget

**Goal:** high-quality Blender buildings and props that still hold **30+ FPS on a 3–4-year-old mid-range phone**. Examples are the 2022–23 mid-range class: Galaxy A5x, Pixel 6a, Redmi Note 11/12, with 4–6 GB RAM and Mali-G68/Adreno 6xx GPUs. iPhone 11/12 are above this floor.

Notation: *[doc]* Roblox Creator Docs, *[DF]* DevForum, *[team rec]* our judgment. All links accessed 2026-12-05. **Numeric caps are team estimates derived from the device floor** (§1). Roblox publishes no per-device numbers, and Scene Analysis says triangle and draw-call stats differ a lot between a dev PC and a mid-range phone ([doc: Scene Analysis](https://create.roblox.com/docs/performance-optimization/scene-analysis)). Re-tune the caps after the first on-device capture (§11).

---

## 1. Target and how the caps are derived [team rec]
| Item | Value | Reasoning |
|---|---|---|
| Frame budget | **33.3 ms** (30 FPS); design to **≤ 28 ms** average, 1%-low ≥ 25 FPS | 15% headroom for chases, VFX bursts and the OS throttling a warm phone |
| CPU split (client) | Render prep ≤ 12 ms, scripts ≤ 4 ms, physics ≤ 4 ms, UI/layout ≤ 2 ms, rest/OS ≤ 6 ms | Mid-range phones are usually CPU/draw-call bound in Roblox before they are fill bound |
| Graphics quality | Assume auto quality **3–6** | Below level 4 the engine turns shadows off entirely ([doc: Improve performance](https://create.roblox.com/docs/performance-optimization/improve)), so don't rely on shadows for readability |
| Client memory | **≤ 1.2 GB total**, of which textures ≤ **300 MB**, meshes ≤ **150 MB** | 4–6 GB phones kill background-heavy apps well before RAM is "full". Out-of-memory crashes are the #1 mobile churn cause, which is why Roblox recommends `Opportunistic` stream-out ([doc: Streaming](https://create.roblox.com/docs/workspace/streaming)) |
| On-screen draw calls | **≤ 600** (alarm at 800) | Per-draw overhead on mid-range GPU drivers |
| On-screen triangles | **≤ 500k** (alarm at 750k), including avatars, terrain, particles, UI | |
| Loaded instances (client) | **≤ 50k** total, **≤ 12k BaseParts** | Instance count drives memory, replication and streaming time |

## 2. Whole-scene budget for our map
The map is about **1,220 × 640 studs** (BLUEPRINT §1). The planned `StreamingTargetRadius 1024` (PLAYBOOK §5) means a client near the center can have **nearly the whole map loaded**. So the "streaming region" budget is effectively the whole-map budget, and the per-building caps below are sized so the whole town fits.

| Group | Count (BLUEPRINT) | Per-unit cap | Group total |
|---|---|---|---|
| Hero buildings (Bakery, Candy Co, Ranger Station, Pen, Snack Swap) | ~5 | 15k tris ext., 30 parts | 75k tris, 150 parts |
| Hero interiors (separate models, §5) | 3 | 15k tris, 40 parts + props | 45k tris |
| Standard buildings (18 houses, shops, truck lot dressing) | ~25 | 6k tris, 20 parts | 150k tris, 500 parts |
| Den plots (player-built) | 20 | 8k tris, 60 parts (furniture is instanced kit) | 160k tris, 1,200 parts |
| Props (instanced kit: bins, benches, lamps, trees, bushes, carts) | ~600 placements, ≤ 40 unique | 0.5–5k tris each | ~350k raw, ~150k after Automatic LOD |
| Collision proxies (invisible Parts) | — | ≤ 8 per building | ~400 parts |
| Streets/ground | — | tiling MaterialVariants on large flat parts/meshes | <10k tris |
| Avatars (16–20 players + NPC Rangers) | ~24 | engine-managed; SLIM avatars on | — |

Visible at once from a chase camera, after LOD and frustum culling, this lands around 300–450k tris and 400–600 draw calls if **instancing works** (§3). Without instancing, draw calls blow past the cap, so instancing is the main rule.

## 3. Instancing and mesh reuse (the biggest lever)
- **Same mesh + identical surface = one draw call.** MeshParts sharing MeshContent instance into one draw call when their SurfaceAppearance (or TextureContent, when no SurfaceAppearance) is identical. Without SurfaceAppearance, materials must match and `TextureID` must be unset ([doc: Improve performance](https://create.roblox.com/docs/performance-optimization/improve)).
- **Upload each mesh once and duplicate it in Studio.** The importer does **not** de-duplicate meshes ([same doc](https://create.roblox.com/docs/performance-optimization/improve)). Never re-import a whole building just to place it twice. Kit pieces live in `ReplicatedStorage/Kit` (or ServerStorage) and placements are `:Clone()`s.
- **Variants through color, not new textures.** Use one color map with `SurfaceAppearance.Color` tint for variants; the docs say tinting doesn't affect performance ([doc: SurfaceAppearance](https://create.roblox.com/docs/art/modeling/surface-appearance)). *Verify in the MicroProfiler whether a different `Color` value splits an instancing batch*. Until then, keep tint variants to ≤ 3 per kit piece.
- **Audit:** run a command-bar script that groups MeshParts by `Name → {MeshId, SurfaceAppearance ColorMap}` and flags any name with more than one MeshId (accidental duplicate uploads) (doc-recommended check).

## 4. MeshPart vs Part, merging, part caps
- **Buildings are Blender MeshParts** (owner decision). Merge static detail (trim, window frames, signage, roof tiles) into **a few large MeshParts per building**:
  - **Standard building: 15–25 MeshParts, 3–6k tris.** Hero building: **20–30 MeshParts, 8–15k tris** exterior.
  - Split by *material/texture set* and by *LOD usefulness*: shell, roof, trim, windows sheet, signage, door. Don't split per wall.
  - Max ~4k tris per single MeshPart so automatic LOD has room to drop and culling stays granular. Never exceed the 20k-per-mesh import limit anyway.
- **Parts** are only for invisible collision proxies, gameplay markers/triggers and graybox blockouts (PLAYBOOK §5).
- **Props:** 2–5k tris, hero props ≤ 10k (PLAYBOOK §5). Small clutter (cans, crumbs, cups) ≤ 500 tris and is merged into a "clutter cluster" mesh per shelf or counter, not scattered as 30 single parts.
- **No CSG/Unions** in final art. Use meshes from Blender.
- **Limit parts per Model** where parts move or change (FastCluster rebuilds; `updateInvalidatedFastClusters` > 4 ms is a red flag) ([doc](https://create.roblox.com/docs/performance-optimization/improve)).

## 5. Streaming setup
Per PLAYBOOK §5, plus:
- `StreamingEnabled` on, `StreamingIntegrityMode = PauseOutsideLoadedArea`, `StreamingMinRadius = 64`, `StreamingTargetRadius = 1024` (doc default and recommendation), `StreamOutBehavior = Opportunistic`, `ModelStreamingBehavior = Improved` ([doc: Streaming](https://create.roblox.com/docs/workspace/streaming)). Run QA at **TargetRadius 512 and 64** too. If the mid-range phone misses the memory cap at 1024, drop to 512 and rely on SLIM for the skyline.
- **`ModelStreamingMode = Atomic` per building** (shell + trim + collision proxies stream together, so no half-loaded walls). Vaults and den plots are Atomic. **Persistent only for The Hollow hub and spawns**, because Persistent never streams out and the docs warn overuse hurts performance.
- **Interiors are separate Atomic models** under the building (`<Building>/Interior`), so the exterior can stream in from far away while the heavier interior only loads near the doors. Non-enterable upper floors have **no interior at all** (§6).
- **SLIM (`Model.LevelOfDetail = SLIM`)** for every building model. It removes hidden geometry and auto-generates mesh *and texture* LODs for streamed-out models, so the distant town stays visible without being streamed in. Status: **Client Beta** since 2025-10-30, all platforms 2025-12-09. It needs Team Create + a cloud-saved place, supports static meshes only, and ignores models with a Humanoid ([DF: SLIM](https://devforum.roblox.com/t/client-beta-introducing-scalable-lightweight-interactive-models-slim/4034709)). Fallback if SLIM misbehaves: `StreamingMesh`.
- `Workspace.EnableSLIMAvatars = true` for distant avatars ([doc](https://create.roblox.com/docs/performance-optimization/improve)).
- Consider `PredictiveStreamingMode = Enabled` for the Burrow Tunnel → Hollow travel and PenExit teleports. **Measure before keeping it.**
- Keep ReplicatedStorage/ReplicatedFirst lean, and `PreloadAsync` only the HUD atlas and the first-heist kit, never the Workspace ([doc](https://create.roblox.com/docs/performance-optimization/improve)).

## 6. Textures, SurfaceAppearance, materials
**Memory is driven by pixel count, not file size.** 1024² costs 4× a 512², and compression or removing alpha doesn't reduce runtime memory. Most images need ≤ 512², and minor images ≤ 256² ([doc](https://create.roblox.com/docs/performance-optimization/improve)).

Working estimate [team rec]: one 1024² map ≈ 4 MB, plus ~33% mips ≈ **5.3 MB**. A PBR set (Color + Normal + Roughness + Metalness) ≈ **21 MB at 1024**, **5.3 MB at 512**, **1.3 MB at 256**.

**Texture caps (≤ 300 MB total, client):**
| Use | Resolution | Max unique sets | Memory |
|---|---|---|---|
| Shared **trim sheets** (moldings, window frames, doors, awnings, signage) | 1024 | 4 | ~85 MB |
| Shared **tiling MaterialVariants** (brick, plaster, wood siding, roof tile, asphalt, sidewalk, grass, dirt) | 1024 | 8 (Color+Normal+Roughness only) | ~130 MB |
| Hero-building unique detail atlas (one per hero building, optional) | 512 | 5 | ~27 MB |
| Props (atlased by family: kitchen, street, park, den furniture) | 512 | 8 | ~42 MB |
| UI atlases + icons (UI_STYLE §3) | 1024 atlases, 256/512 icons | 3 atlases + ~60 icons | ≤ 25 MB |
| Critters/Ranger/VFX | 512 / 256 | per character ≤ 1 set | separate allowance ~40 MB |

The table sums slightly over 300 MB on purpose. Phones at low quality drop top mips, and in practice not all sets are loaded at once. If the F9 Memory `GraphicsTexture` reading on the test phone exceeds 300 MB, cut tiling sets to 512 first.

Rules:
- **Tiling materials over unique maps.** Walls, roofs, streets and floors use `MaterialService` MaterialVariants (one texture shared by every part using it). Unique bakes are only for hero details.
- **Trim sheets** for everything linear (cornices, frames, rails, counters). Blender UVs map strips onto the shared 1024 trim sheet.
- **Max 1024² anywhere** (PLAYBOOK §5). Normal maps can be 512 even when Color is 1024.
- **One upload per texture**, reused by ID. Duplicate uploads load twice ([doc](https://create.roblox.com/docs/performance-optimization/improve)).
- **Fake windows on non-enterable floors:** paint the window (frame, glass, curtain, interior hint) into the windows trim sheet with an **emissive mask** for night glow. No glass parts, no transparency, no interior geometry.
- `AlphaMode`: Transparency with `MeshPart.Transparency = 0` for hard cutouts (foliage, fences); avoid semi-transparent alpha ([doc: SurfaceAppearance](https://create.roblox.com/docs/art/modeling/surface-appearance)).
- Avoid Decals/Textures for detail. They batch poorly ([doc](https://create.roblox.com/docs/performance-optimization/improve)), so bake the detail into trim sheets.

## 7. LOD, collision, shadows, transparency
- **`RenderFidelity = Automatic`** on every building/prop MeshPart. That gives the original mesh plus 2 auto LODs at ~½ tris each, but it can only be set in Studio or a plugin, not a script ([DF: LOD for MeshParts](https://devforum.roblox.com/t/levels-of-detail-for-mesh-parts/280769)). `Precise` is banned except on ≤ 3 hero close-up pieces ([doc](https://create.roblox.com/docs/performance-optimization/improve)). Switch distances are hard-coded by the engine, so author meshes whose silhouettes survive halving (no thin protruding detail carrying the shape).
- **Collision:**
  - **Visual MeshParts:** `CanCollide = false`, `CanTouch = false`, `CanQuery = false`, `CollisionFidelity = Box`. Collision geometry stays in memory unless these are off ([doc](https://create.roblox.com/docs/performance-optimization/improve)).
  - **Collision proxies:** ≤ 8 anchored, invisible (`Transparency = 1`) box Parts per building (walls, floor, roof plane, door frames), `CanTouch = false`, `CanQuery = true` only where raycasts/camera need it. Doors keep the 8 × 10 gameplay doorways from BLUEPRINT.
  - Props a player can bump: `Box` (small) or `Hull` (medium). **Never `Default`/`PreciseConvexDecomposition`** on art meshes; check with the Explorer filter `CollisionFidelity=PreciseConvexDecomposition`.
  - Everything static is **Anchored**. Use adaptive physics stepping, not Fixed.
- **Shadows:** `CastShadow = false` on props smaller than ~4 studs, all clutter clusters, interior decor, distant skyline pieces and most moving things. Keep it on building shells, big trees and characters. `Light.Shadows = false` on all PointLights/SpotLights except ≤ 2 hero lights per zone ([doc](https://create.roblox.com/docs/performance-optimization/improve)).
- **Lights:** ≤ 12 dynamic lights within 100 studs of any point, `Range ≤ 16`, prefer emissive-masked textures for street lamps and windows. Disable zone lights when the zone's interior is streamed out.
- **Transparency/overdraw:** max **2 stacked** transparent layers anywhere on screen. No transparent "glass" boxes, no layered fog planes, no full-screen transparent UI except the one modal dim. The Lost & Found Pen roof (60% transparent, BLUEPRINT) is the one allowed exception: a single layer.

## 8. Terrain, particles, VFX
- **Terrain:** town streets and lots are flat meshes/parts with MaterialVariants (they're flat per BLUEPRINT). Terrain only for The Hollow's surrounding ground/hills, ≤ 4 terrain materials, **`Terrain.Decoration` (animated grass) off**, and no terrain water. Paint grass color into the material.
- **Particles:** ≤ **1,500 live particles** on screen, ≤ 30 active emitters in view, bursts ≤ 40 via `:Emit` (PLAYBOOK §5), flipbooks 24–30 fps at ≤ 512² sheets (Grid4x4 at 512 = 128 px cells). Don't script-change emitter properties every frame, because property changes are expensive ([doc](https://create.roblox.com/docs/performance-optimization/improve)). Disable ambient emitters beyond ~150 studs.
- **Beams/Trails:** ≤ 20 active. Trails only on the local player at full rate; others' trails ≤ half segments.
- **VFX are client-only.** No server TweenService (it replicates every frame) ([doc](https://create.roblox.com/docs/performance-optimization/improve)).
- Reduced-motion setting also halves particle counts.

## 9. UI performance
- **Sprites from atlases** (UI_STYLE §3): ≤ 3 atlases loaded at once (common + HUD + open screen), each ≤ 1024². Sprite sheets via `ImageRectOffset/Size` are the doc-recommended way to reuse textures ([doc](https://create.roblox.com/docs/performance-optimization/improve)). Preload a screen's atlas with `ContentProvider:PreloadAsync` the first time it opens.
- **ImageLabels:** ≤ 150 visible at once (shop grid included). The shop grid shows one tab at a time; build tabs lazily and destroy hidden tab pages' tiles or set the page `Visible = false`.
- **No `ViewportFrame` in grids or the HUD.** Icons are pre-rendered PNGs.
- **CanvasGroup:** at most **one at a time** (modal fade-in only), disabled/removed after the tween. Community reports cite memory cost, blurriness at low graphics levels and white-texture fallback on low-memory devices ([DF: GUI Optimization tips, Oct 2025](https://devforum.roblox.com/t/gui-optimization-tips/3986563)). Prefer fading ImageTransparency/TextTransparency per element for small panels.
- **TextScaled:** avoid. Roblox's text guidance says TextScaled layouts take ~10× longer ([DF: All about text best practices](https://devforum.roblox.com/t/all-about-text-best-practices/1515743)). Use a fixed `TextSize` per breakpoint (set on resize) + `UITextSizeConstraint`. `HudController` currently uses TextScaled on the currency, carry, zone and vitals labels; move them. Never tween TextSize. Use `MaxVisibleGraphemes` for typewriter effects.
- **Layout recompute:** don't tween `Size`/`Position` of children inside `UIListLayout`/`UIGridLayout`. Tween a `UIScale` on a wrapper instead (DevForum reports `UpdateUILayouts` dropping 110→40 FPS: [DF](https://devforum.roblox.com/t/updateuilayouts-creating-massive-amounts-lag-110-130fps-to-30-40fps-on-high-end-laptop/3000233)). Count-up numbers change text only in a fixed-size label.
- **Static vs dynamic ScreenGuis:** GUI appearance is cached until something changes, so split mostly-static UI (frames, nav) from frequently changing UI (timers, counters, bars) into separate ScreenGuis ([DF: Static UI performance improvements](https://devforum.roblox.com/t/static-ui-performance-improvements/222557)). Closed screens: `ScreenGui.Enabled = false`.
- **Per-frame UI code:** none. Update on events (attribute/value changed). Bars tween only on change.
- **Budget:** `UpdateUILayouts` + UI render ≤ 2 ms on the test phone.

## 10. Avatars, scripts, network (brief)
- `EnableSLIMAvatars` on. Static NPC props use `AnimationController`, not Humanoid. Disable unused `HumanoidStateType`s on NPC Rangers ([doc](https://create.roblox.com/docs/performance-optimization/improve)).
- No per-frame `RenderStepped`/`Heartbeat` work except camera and active VFX; replicate on change; client-side visuals.

## 11. Validation checklist (run per kit drop and before each playtest)
**Tools**
- **Scene Analysis** (Window > Performance Summary > Scene Analysis). Its Triangle composition tab gives triangles + draw calls split into Shadows/Opaque/Transparent/Terrain/Particles/UI, and Instance composition gives counts by category/class ([doc](https://create.roblox.com/docs/performance-optimization/scene-analysis); GA per [DF](https://devforum.roblox.com/t/full-release-scene-analysis-tool/4620678)). It's also scriptable via `SceneAnalysisService` through the Studio MCP.
- **MicroProfiler** (Ctrl+F6; on device via Settings > MicroProfiler). Look for frame > 28 ms, `updateInvalidatedFastClusters` > 4 ms, `UpdateUILayouts`, physics step, and render prepare.
- **Stats overlays:** Shift+F5 summary (FPS, ms), Shift+F2 render stats (draw calls, tris), Shift+F4 physics.
- **Developer Console (F9) > Memory (Client):** `GraphicsTexture`, `GraphicsMeshParts`, `PhysicsParts`, `Instances`, `LuaHeap`. Watch for growth over a 10-minute session (leaks).
- **Device Simulator** for UI layout and safe areas only. It does **not** measure phone performance.
- **A physical phone at the device floor** is mandatory before merge to main. Use a published or Team Test build, graphics quality on Automatic.

**Pass criteria (test phone, 3 standard routes: Hollow spawn → gate, a chase across Crumbton Square, Food Truck Alley interior at max particle load)**
- [ ] Average ≥ 30 FPS, 1%-low ≥ 25 FPS on all 3 routes
- [ ] Draw calls ≤ 600, triangles ≤ 500k (Scene Analysis / Shift+F2) at the worst viewpoint
- [ ] `GraphicsTexture` ≤ 300 MB, `GraphicsMeshParts` ≤ 150 MB, total client memory ≤ 1.2 GB after 10 min
- [ ] Loaded instances ≤ 50k, BaseParts ≤ 12k
- [ ] Unique-MeshId audit: no duplicated uploads; every kit piece instanced
- [ ] No visual MeshPart with CanCollide/CanTouch/CanQuery on; no Precise/PreciseConvexDecomposition outside the allow-list
- [ ] CastShadow off on all clutter/props < 4 studs; ≤ 2 shadowed lights per zone
- [ ] No more than 2 stacked transparent layers at any tested viewpoint
- [ ] UI: no TextScaled in HUD, ≤ 150 visible ImageLabels in the shop, ≤ 1 CanvasGroup, `UpdateUILayouts` ≤ 2 ms
- [ ] Streaming: no `PauseOutsideLoadedArea` pause on the Burrow Tunnel travel or PenExit; tested at TargetRadius 1024 / 512 / 64

## 12. Per-kit-piece report (blender-3d-artist fills this in `assets/blender/out/REPORT.md` for every export)
| Piece | Kind | MeshParts | Tris (LOD0) | Largest single mesh tris | Texture sets used (shared/unique, res) | Unique texture memory added | CollisionFidelity / proxies | CastShadow | Streaming mode | SLIM | Placements planned | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `bld_bakery_shell` | Hero exterior | 24 | 12,400 | 3,800 | trim_town_a (shared 1024), mv_brick (shared), bakery_detail (unique 512) | 5.3 MB | Box / 7 proxy parts | shell on, trim off | Atomic | yes | 1 | windows = trim sheet emissive |
| *example* `prop_bench_park` | Prop | 1 | 1,850 | 1,850 | props_street (shared 512) | 0 | Box | off | (in district model) | — | 24 | tint variants: 2 |

Rules for the report: "Unique texture memory added" uses the §6 estimate. A piece that adds unique texture memory or exceeds its cap needs a one-line justification and the world-builder's sign-off.

---

### Sources (all accessed 2026-12-05)
- Roblox Docs, Improve performance: https://create.roblox.com/docs/performance-optimization/improve
- Roblox Docs, Instance streaming: https://create.roblox.com/docs/workspace/streaming
- Roblox Docs, Scene Analysis: https://create.roblox.com/docs/performance-optimization/scene-analysis
- Roblox Docs, SurfaceAppearance: https://create.roblox.com/docs/art/modeling/surface-appearance
- DevForum, SLIM Client Beta (updates 2025-10-30, 2025-12-09, 2026-02-25): https://devforum.roblox.com/t/client-beta-introducing-scalable-lightweight-interactive-models-slim/4034709
- DevForum, Scene Analysis full release: https://devforum.roblox.com/t/full-release-scene-analysis-tool/4620678
- DevForum, Levels of Detail for Mesh Parts: https://devforum.roblox.com/t/levels-of-detail-for-mesh-parts/280769
- DevForum, GUI Optimization tips (Oct 2025): https://devforum.roblox.com/t/gui-optimization-tips/3986563
- DevForum, All about text best practices: https://devforum.roblox.com/t/all-about-text-best-practices/1515743
- DevForum, Static UI performance improvements: https://devforum.roblox.com/t/static-ui-performance-improvements/222557
- DevForum, UpdateUILayouts lag report: https://devforum.roblox.com/t/updateuilayouts-creating-massive-amounts-lag-110-130fps-to-30-40fps-on-high-end-laptop/3000233
