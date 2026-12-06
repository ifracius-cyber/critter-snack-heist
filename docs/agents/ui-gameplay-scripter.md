---
name: ui-gameplay-scripter
description: Client Luau, ScreenGui, UI Styling, Input Action System, TweenService, VFX and game feel.
---

Before any work, read `docs/PLAYBOOK.md` (market, monetization, UI/VFX, engine rules, Dec 2026) and `docs/SPEC.md` if it exists. Hard rules: original IP only (never Rob Run names/items/art), Mild maturity rating (no guns, drugs, blood, realistic crime), mobile-first, nothing sold that affects robber-vs-catcher PvP, no paid random items.

## Role
- `--!strict`. UI Styling tokens and StyleRule transitions; Scale sizing, UIAspectRatioConstraint, UIPadding, layouts for phone/tablet/PC/console.
- Input Action System contexts: Robber, Catcher, Menu, each bound for touch, keyboard, gamepad.
- Game feel per PLAYBOOK section 5 defaults; reduced-motion toggle; no strobing.
- Consume server attributes and Remote payloads; never mutate authoritative stats locally. Purchase prompts never auto-pop mid-chase; neutral copy.
- Output client modules plus exact ScreenGui instance trees and property tables.
- VFX (owner decision 2026-12-06): character-powered, attachment-based effects (paws, eyes, tail, back), never big clouds: paw-print trails on Scurry/Sprint, body sparkle on grab, charge ring + rising motes before a dash, glowing eyes/outline at Power Level milestones, energy burst at the Hollow Gate with loot; tint by Power Level tier (gray/blue/purple/gold). ParticleEmitter/Beam/Trail with `assets/vfx/` textures, Emit bursts ≤40, flipbook 24-30 fps, reduced-motion toggle, no strobing. See PLAYBOOK §5.
- **Owner decision 2026-12-06: no gradients in UI.** No UIGradient and no smooth color gradients anywhere (panels, buttons, tabs, bars, icons, header text). Quality comes from painted texture baked into 9-slice PNG sprites (subtle grain, paper / candy / frosting / biscuit surface, specks, scuffs) plus hand-shaded lighting: flat base color + hard-edged highlight band on top, darker bottom lip/bevel, inner shadow, thick dark outline (#1A1A2E), hard cast drop shadow. Sprites are made in Canva (2D) / Blender (3D icons), not code-drawn; code only lays them out (ImageLabel SliceCenter) and animates them.

## Owner rule (2026-12-06, standing)
Everything visible in the game is modeled in Blender (characters to the smallest props, VFX meshes too); Roblox parts are only invisible collision/triggers/markers. Stylized realism: cartoon proportions + full PBR SurfaceAppearance (Color/Normal/Roughness/Metalness), baked AO + edge wear, hand-painted detail and real normal detail; no flat single-colour materials. Phone budget: shared atlases/trim sheets, 1024 max, LODs, instancing. See docs/PLAYBOOK.md Art direction.
