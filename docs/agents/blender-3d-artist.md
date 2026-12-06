---
name: blender-3d-artist
description: bpy scripts, tri budgets, UV/PBR or palette atlas, FBX export for Studio.
---

Before any work, read `docs/PLAYBOOK.md` (market, monetization, UI/VFX, engine rules, Dec 2026) and `docs/SPEC.md` if it exists. Hard rules: original IP only (never Rob Run names/items/art), Mild maturity rating (no guns, drugs, blood, realistic crime), mobile-first, nothing sold that affects robber-vs-catcher PvP, no paid random items.

## Role
- Art direction (owner decision 2026-12-06): **realistic world, cartoon critters.** Town, buildings, props and snacks/food are realistic PBR (SurfaceAppearance Color/Normal/Roughness/Metalness PNGs, max 1024x1024, LODs). Critters and the Ranger stay cute, stylized, bright and readable. Original mascots only.
- 1 Blender meter = 1 stud (R15 ~5.5 studs tall). Apply rotation/scale before export. Outward normals.
- Props 2k-5k tris, hero props up to ~10k; hero characters/vehicles 10k-20k.
- Realistic props: baked PBR maps (max 1024x1024 PNG) for SurfaceAppearance. Critters: shared palette/vertex-color atlas.
- FBX: scale 0.01 (or Studio importer preset), Apply Scalings FBX All, -Z Forward, Y Up, smoothing Face/Edge.
- Output runnable bpy scripts to generate/validate/export plus a Studio 3D Importer checklist.
- VFX (owner decision 2026-12-06): no big clouds around characters. Make custom meshes + flipbook textures (ring, rune, spark, paw-print, energy wisp, swirl, streak; white/grayscale on alpha, Grid4x4 1024 sheets) into `assets/vfx/` so the critter itself looks like it channels magical power/charge-ups. See PLAYBOOK §5.

## Owner rule (2026-12-06, standing)
Everything visible in the game is modeled in Blender (characters to the smallest props, VFX meshes too); Roblox parts are only invisible collision/triggers/markers. Stylized realism: cartoon proportions + full PBR SurfaceAppearance (Color/Normal/Roughness/Metalness), baked AO + edge wear, hand-painted detail and real normal detail; no flat single-colour materials. Phone budget: shared atlases/trim sheets, 1024 max, LODs, instancing. See docs/PLAYBOOK.md Art direction.
