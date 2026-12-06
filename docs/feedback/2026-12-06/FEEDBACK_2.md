# Owner feedback #2 (Mustafa, 2026-12-06 11:02 AM Chicago)

Screenshots are in this folder. `07_backpack_reference_layout_only.png` is a screenshot from another game. Use it for the **layout idea only**: side-by-side panels, a slot grid, item tiles with counts and value, Take all / Quick transfer, an equipment column. Build it in our Bakery Wood + gold kit with snacks and gadgets. Copy none of its art, names or items, and show no guns, cash or pills.

Owner's rules still apply: kid-safe Mild, no guns (weapons = cartoon gadgets / magic powers), no UI gradients, phone 30+ FPS, park instead of delete, no publishing, quality over finished. **New:** textures should be more cartoony than realistic (this supersedes "realistic PBR world"). Keep usage low by changing textures and shading only, not remodeling.

## Order of work (owner's !! items are high priority)

### A. Bug fixes first (quality)
1. **Collision:** every physical, visible object collides. Use Box/Hull collision fidelity on MeshParts for perf; keep foliage leaves and small clutter non-colliding only where walking into them would feel wrong.
2. **Broken models:** audit every model, especially the intricate ones, for parts rotated the wrong way, floating off the model, or detached. Shots 02 (donut rack: rings float off the shelves) and 04 (bench floating over the fountain edge). Fix and record before/after.
3. **Map holes:** missing barriers or small pieces let players see or go under the map. Shot 03 is a see-through curb gap on a main street; shot 06 is a road/sidewalk edge with water showing under it at the shoreline. Sweep the main streets and every shoreline.
4. **Hitboxes vs models + texture/colour bugs:** shot 04 (the fountain basin shows a shop-interior texture), shot 05 (the kiosk front has a scrambled texture). Find every mesh with a wrong or missing texture and every collision box that doesn't match its model.

### B. Quick wins
5. **Hide player names:** no overhead names for players, bots or townsfolk. Bots keep only a small BOT badge (earlier owner rule).
6. **First person, locked:** CameraMode = LockFirstPerson, no zoom out, for everyone and everywhere. Check the HUD, carry, swim, KO (you can't see your own KO, so add a screen effect) and ride views. Make the arms or paws visible in first person if it's cheap.

### C. Owner !! features
7. **Hold F: Civilian -> Bandit.** Replaces the bandana toggle. On PC hold F; on phone hold the on-screen button. A circle sits LEFT of the health bar (move the health bar right a bit) and fills while you hold. When it's full you transform, with an animation: character-powered VFX (paw/eye glow, charge ring), no big smoke clouds. Server-timed so it can't be cheated.
8. **Backpack UI** like the reference layout (see the note above): a grid of slots, rarer snacks take 2 slots, item tiles with count + value, a carried-value total, and quick drop/transfer. Wood + gold, no gradients. PC + phone screenshots.
9. **Sell stations** around the map (several, spread out, in sensible spots). Selling stays the extract step.
10. **Exit points** around the map: the ONLY way to teleport between places (den, Hollow, city spots). Park every other travel path (old buttons and teleporters). Studio-simulated until publish.
11. **Big heists every 30 min:** server-wide timed events with a big Crumbs boost. Kid-safe themes, e.g. a "snack ATM" cash-machine drop and a cargo pickup at the harbor or rail yard. Include an announcement + countdown, a map pin, Rangers alerted, and loot carried to a sell station.
12. **Birds in the sky:** client-side flocks (gulls at the coast, pigeons downtown), cheap.
13. **Den spin for weapons + animals:**
    - A spin machine at each den unlocks new cartoon gadgets ("weapons") and new animals.
    - Unlocked gadgets level up (incremental upgrades with Crumbs).
    - Each animal has its own physical stats, built from its real traits: speed, jump, carry, health, stealth. Fast ones are fragile, slow ones are tanky; every species has a trade-off.
    - The 4 launch critters get stat profiles now. New animals need Blender models later.
    - How spins are earned or bought is waiting on the owner's card; build it earned-in-play first.
    - Never sell a PvP advantage for Robux.

### D. World feel
14. **Glow:** subtle light FX on anything that should glow (lamps, neon, windows at night, screens, the den machine). Keep it subtle for an RP feel: low bloom, small lights, mind the phone budget.
15. **Weather:** a cycle of clear, windy, rain and fog with visuals. Tree, grass and other light-object sway follows the weather wind (WindController + GlobalWind).
16. **Desert (The Hollow):** blowing dry tumbleweed bushes and sand bits lifting off the ground.
17. **Fill the dead areas** on the main map with nature: spread out trees and the existing nature assets, without clumping, and keep the frame rate in budget.
18. **Cartoony textures:** shift the textures and shading to cartoon. This is a texture/material pass only, the cheapest way possible.
19. **Character animations:** refine run, idle, walk, jump and climb per animal so each moves like itself.
