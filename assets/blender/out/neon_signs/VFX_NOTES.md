# Neon title signs: Studio integration and VFX (phone-friendly)

Source: `assets/blender/build_neon_signs.py`. Data: `neon_signs_Layout.json` (mounts, letters, parts, lights),
`neon_signs_PartCentres.json`, `neon_signs_report.json`.

## 1. Import (once)
1. Upload `textures/ns_atlas_Color.png` (1024), `_Normal` (512), `_Roughness` (256), `_Metalness` (256) once.
   Make ONE SurfaceAppearance `ns_atlas_PBR` and reuse it by reference on every atlas MeshPart:
   `ns_<sign>_Cabinet`, `ns_<sign>_Hardware`, `ns_<sign>_LOD1_Body`, every solid `ns_glyph_<style>_<char>`.
2. Import `ns_glyphs_<style>.fbx` (6 files) once each into `ReplicatedStorage/Kit/NeonGlyphs/<style>`.
   Import `ns_<sign>.fbx` + `ns_<sign>_LOD1.fbx` per sign. FBX scale 0.01 preset (1 Blender m = 1 stud).
3. Neon parts (`*_Tube*`, `*_BulbsP*`, `*_LOD1_Bulbs`, `ns_glyph_*_Tube`): **no SurfaceAppearance**,
   Material `Neon`, Color = hex in the part name (glyph tubes: the letter's `tube_colour`). Glyph tube meshes are
   colour-neutral, so one upload serves both colours of a sign.
4. Every MeshPart: Anchored, CanCollide/CanTouch/CanQuery false, CastShadow false (except the Cabinet),
   RenderFidelity Automatic. Model `<Shop>/Exterior/NeonSign` (inside the building's Atomic model).
5. Mount: `sign:PivotTo(buildingPivot * CFrame.lookAt(pivot, pivot - n))` using
   `mount.cframe_building_local` (already written as a Luau `CFrame.lookAt(...)`). Remove the old flat plate's
   SurfaceGui text for that plate.
6. Letters: for each entry in `letters`, clone `solid` and `tube`, set `Size = size`, `CFrame = signCF *
   CFrame.new(centre)`, tube `Color = tube_colour`. 6 signs share 6 small alphabets (instanced draw calls).
7. LOD: keep LOD0 parts in a folder that the client hides beyond ~180 studs and shows `*_LOD1_*` instead
   (4 MeshParts per sign), or rely on SLIM for the building model and drop LOD1.

## 2. Day / dusk / night (client only, one LocalScript for all signs)
- Day (ClockTime 7-17.5): tubes Material `SmoothPlastic`, Color = neon colour lerped 45 % to white (reads as
  unlit coloured glass), bulbs SmoothPlastic warm white. No light.
- Dusk flicker-on (17.5-18.5, staggered 0-4 s per sign): switch tubes to `Neon` and run a 0.6-1.2 s flicker:
  3-5 random Transparency toggles 0 <-> 0.6 at 40-120 ms, then settle at 0. Line B starts 0.3 s after line A,
  the icon last. Bulbs come on after the tubes, then start the chase.
- Night buzz/pulse: tween tube Transparency 0 -> 0.12 -> 0 (sine, 2.4-3.2 s period, random phase per sign).
  Rare "buzz" (1 in ~20 s): one letter's tube blinks once (Transparency 0.5 for 60 ms). Never strobe faster than
  3 Hz (photosensitivity) and keep it off when the player has Reduced Motion on.
- All tweens run only for signs within 200 studs of the camera (check every 1 s), max 3 active TweenInfos per sign.
  Distant signs keep static Neon.

## 3. One light per sign (glow spill)
- `light` in Layout: SurfaceLight on the Cabinet's front face for wide signs (W > 20), PointLight 2 studs in front
  of the cabinet for small ones. Range 12-16, Brightness 1.2 (night) / 0 (day), Angle 120, Color = neon A,
  Shadows false. Neon material does the glow itself; no extra lights on letters or bulbs.

## 4. Icon sparkle (low rate)
- One Attachment at `icon.sparkle_attachment` with a ParticleEmitter: Texture = `assets/vfx` spark or star
  flipbook (Grid4x4), Rate 1.5, Lifetime 0.6-0.9, Size 0.25 -> 0, Speed 0.5, SpreadAngle 180, LightEmission 1,
  Color = neon B, ZOffset 0.5. Rate 0 by day and while Restocking. Optional: `Emit(6)` burst when the zone opens.

## 5. Bulb chase (marquee)
- Signs with bulbs (Candy, Trucks, Donuts, Creamery, Cereal) have 3 interleaved bulb MeshParts
  `ns_<sign>_BulbsP0/P1/P2` (bulb i is in phase i % 3). Chase: every 0.18 s rotate which phase is bright:
  bright = Transparency 0, the other two = Transparency 0.55 (or Color dimmed 60 %). 3 property sets per tick,
  no per-bulb parts. Bakery uses a neon border tube instead (pulse with the letters).

## 6. Zone state tie-in (HeistZone `State` attribute)
| State | Tubes | Bulbs | Light | Sparkle |
|---|---|---|---|---|
| Open | full + pulse, colour A/B | chase 0.18 s | Brightness 1.2 | Rate 1.5 |
| Open + Golden event | brief 3 x flash of line A, then pulse 1.5 s period | chase 0.1 s | 1.6 | Emit(10) |
| Closing (last 30 s) | slow blink of line B only (1 Hz) | chase 0.35 s | 1.0 | Rate 0.5 |
| Restocking | dim: Transparency 0.55, no pulse | all steady dim | 0.3 | 0 |
Listen to `HeistZone:GetAttributeChangedSignal("State")` on the client; tween over 0.4 s between states.
By day the same states change only the bulbs (chase on Open, off on Restocking).

## 7. Budget check
- Per sign: 1 light, 1 emitter, 3-4 tweens, 7 unique MeshParts + 2 per letter (instanced) at LOD0;
  4 MeshParts at LOD1. Triangles and texture memory: see `neon_signs_report.json`
  (shared atlas ~0.8 MB on disk, ~7 MB runtime incl. mips).
