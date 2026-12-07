# Critter Snack Heist handoff (2026-12-07 04:20 UTC)

Supersedes the 2026-12-06 12:30 UTC handoff (kept in git history at bfe1522). Also in project files: rob-run-reimagined/HANDOFF_2026-12-07.md.

Read first: memory `/channel_private/rob-run-project.md`, `/channel_private/feedback-2026-12-06.md`, `/channel_private/critter-swap.md`; repo CLAUDE.md, docs/PLAYBOOK.md, docs/feedback/2026-12-06/FEEDBACK_2.md, docs/progress/NOTES.md (rows 37-53 = this thread's work, with numbers and screenshots).

## Branches (important)
- All of this thread's work is on **`claude/project-thread-8xom60`** (the PC session committed on `claude/project-thread-8piw40` and it was merged in up to e4217da; only this handoff commit is extra).
- **Not merged into `build/mvp-1`** (still at bfe1522). Merging needs Mustafa's ok; ask him on a card before you build on build/mvp-1, or base the next branch on claude/project-thread-8xom60.

## How we work
- Mustafa = director. Choices go to him as MCQ decision cards in his voice; visual questions need images. Examples he gives are illustrative, not literal values.
- Work runs on his PC via a Remote Control session (Studio MCP execute_luau + Blender bpy, Open Cloud uploads). Don't run two sessions at once. A session started from a thread only takes his messages + that thread's start_remote_control instructions.
- Deletes and stopping playtests need his own typed words. Park, never delete. No publishing for 2-3 weeks (since 2026-12-06), so phones can't test yet.
- Code sync: `tools/sync/code_to_rbxmx.js` packs src/ into private Model asset 128970115496600; Studio LoadAssets it (old folders parked in PendingAssets.SyncBackup).
- Previews: /mnt/project-files/rob-run-reimagined/previews/ (37_* to 53_*).

## Places
- Crumbton (start place) 105269257402040: saved v96.
- The Hollow 90576063174246: saved v54.
- Assets library 109324765792238.

## Done this thread (all verified in Studio, see NOTES rows)
- Critters in game in both places (37-39): Blender rigs + 102 clips, CritterRig/CritterAnim/CritterController, squirrel tail fade, Paws up locked by Mustafa, Possum->Hamster / Hedgehog->RedPanda profile migration, avatar-fallback race fixed.
- Feedback #2, all items (40-51): A bugs (collision, floating/rotated parts, map holes, hitbox/texture), B names hidden + bots blend in (no BOT tag), locked first person, C hold F Civilian->Bandit with fill ring, backpack grid by rarity (1/2/3/4), 7 sell stations, exit points as only teleport, big heists every 30 min (loot sells at stations only), den spins (earned + 150 Gumdrops, cap 10/day, odds + pity), gadget unlocks + upgrades (levels reset weekly), animal stats, Ranger 15 min shifts (exit hop gives up Ranger), Blender props, birds, subtle night glow, weather cycle + foliage sway, desert tumbleweeds + blowing sand, nature fill (70 trees/60 bushes/80 clumps), cartoon texture pass (reversible, tools/studio/CartoonPass.luau), 20 per-animal clips, FPS check.
- Phones (52-53): DetailLod (phones hide small far props 90-220 studs, landmarks never hide, Config/DetailLod), StreamingTargetRadius 1024 -> 512 (old value in an attribute), phone street 707k -> ~445k tris (draw calls ~unchanged, ~430 floor from NPCs/pickups/sky); HUD rail labels shrink to fit; Den/Settings in a second column on touch (Config/HudLayout) so the thumbstick doesn't cover them.

## Open / next
- **Feedback #3 (Mustafa 2026-12-07 03:45 UTC) is the next thread's job:** new "Map" experience/place to travel to settlements, other people's settlements and the city; settlement batches with a fixed player count (example 150) so you only rob people in your batch; once Bandit you stay Bandit until you leave or die; **third person instead of first person** (reverses feedback #2 B6) with a tiny circle cursor; load assets as players get closer; find any more UI cutoffs; black parts hanging over meshes (investigate).
- Real-phone FPS in Crumbton still unknown (needs a private publish when Mustafa allows). If under 30: lower-detail buildings or smaller streaming radius.
- Galaxy A06 HUD rail clears the thumbstick by only ~7 px.
- Older leftovers: Hollow Gate dark tunnel (assets/blender/build_hollow_tunnel.py sightline test, never placed; may be moot with exit points), Hollow open floors polish, `Assets/_sync/` gitignore, OneDrive git loose objects check.
- On Mustafa later: passes/dev products (ids 0), maturity questionnaire (declare paid random items: Gumdrop spins), rename experience, merge to build/mvp-1.
