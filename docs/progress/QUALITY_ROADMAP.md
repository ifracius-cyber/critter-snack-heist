# Quality roadmap (2026-12-06 → ~2026-12-27)

Owner direction (2026-12-06): **no public publish for 2–3 weeks**. The focus is refining the game to the highest quality possible. Cross-place teleports stay simulated in Studio (TravelService logs `would TeleportAsync(...)`; AllInOne for single-map tests). Publishing comes up again only when the owner raises it.

Standing rules: PLAYBOOK (original IP, Mild rating, Blender-only visuals in The Hollow, no UI gradients, mid-range phone at 30 FPS, PERF_BUDGET), park parts instead of deleting them, and MCQs to the owner in his voice with visual examples.

## Weekly rhythm
- **Every week:** a QA bug-bash with bots. Run DevBots at full count in Crumbton and The Hollow for 20+ minutes and log the bugs in `docs/progress/PLAYTEST_<date>.md`. Fix the P0/P1 bugs the same week.
- **Every week:** a phone perf check in the Device Simulator (iPhone + mid-range Android profile). Use the MicroProfiler and scene analysis to stay within PERF_BUDGET (frame time, parts, tris, texture memory).
- **Every milestone:** before/after screenshots in `docs/progress/`, a NOTES row, a small commit on `build/mvp-1`, and a short update to the owner.

## Week 1 (Dec 7–13): finish the worlds, start the critters
| Target | Done when |
|---|---|
| Hollow desert dressing kit (mesas, cliff walls, canyon arch, dunes, cacti/flowers/dry grass, boardwalks, wagon, lanterns, shade sails, pots, chimes, signposts, cookie-crate stacks, honey jars) | Placed. The aerial view reads as a full desert settlement with no visible Roblox parts and the invisible wall lines covered |
| Hollow hub buildings (trolley station, market stalls, notice board, Gadget Burrow, bench, arrival arch) | Every hub gameplay spot has a Blender structure, interactions still work and the bot loop runs in The Hollow |
| Critter character pipeline | 4 species concept sheets (original goofy mascots) approved by the owner by MCQ, plus the first species modeled and rigged to R15 in Blender, imported, and walking with the default animations |
| Bug-bash #1 | Crumbton + Hollow log, P0/P1 fixed |

## Week 2 (Dec 14–20): characters, rides, bots
| Target | Done when |
|---|---|
| All 4 critter species | Modeled and rigged, with a custom animation set (idle, walk, run, jump, grab/carry, KO, emotes ×3), and players spawn as their chosen species |
| Animal rides | Starter ride + one ride per tier as Blender models with ride animations. RideService drives them, and they respawn at the den as decided in Q7 |
| Bot polish | Bots defend their den, crack safes while the owner is online (D4), use rides, keys and crates, and don't get stuck (watchdog plus unstuck) |
| Bug-bash #2 + perf | 20 bots on the phone profile hold 30 FPS |

## Week 3 (Dec 21–27): onboarding, meta, feel
| Target | Done when |
|---|---|
| Tutorial / onboarding | A first-time player goes from spawn to grab, carry, sell and den unlock with guided steps, skippable, in under 5 minutes |
| Leaderboards | Season Crumbs + Top Rangers boards (in-world + UI), with OrderedDataStore writes throttled |
| VFX / SFX / music | Character-powered ability VFX polished, the full SFX pass (footsteps per surface, grab/drop, KO, cash), plus music for Crumbton, The Hollow and the Burrow Ring (original/licensed free), with mixing and volume settings |
| Camera / feel | Camera tuning (follow, carry-weight sway, sprint FOV, KO), hit feedback, UI tweens, haptics on mobile |
| Bug-bash #3 + perf sign-off | No open P0/P1, the PERF_BUDGET checklist is green, and CHECKLIST.md is updated for the owner's go/no-go on publishing |

## Later / when the owner says
Monetization ids (owner creates passes/products), real publish + live teleport test, crews, traps, the Nibble minigame, Rojo install.
