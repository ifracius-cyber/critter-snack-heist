---
name: SPEC — Critter Snack Heist (working title)
owner: game-director
status: v0.4, 2026-12-06. Owner questions Q6–Q12 all final. Director defaults D1–D5 open to owner veto (§11).
reads-with: docs/PLAYBOOK.md (rules there win on conflict), docs/CONTRACTS.md + docs/CONTRACTS.md (v2)
---

# Critter Snack Heist — Game Spec v0.4

**Alternative titles:** *Sneaky Snackers*, *Midnight Munch*, *Crumb Dash Critters*. (Owner to search Roblox/stores for conflicts before locking.)

## 0. Changes in v0.4 (vs v0.3)
Goal: follow the extraction-heist genre's *mechanics* much more closely. Names, places, items and art stay 100% original. Tone stays Mild: cartoon "KO / dizzy stars" only, never kill/death, no blood, no realistic weapons, no gunpoint, laundering, drugs/labs, bribes or gambling.

| # | Area | v0.3 | v0.4 | Section |
|---|---|---|---|---|
| 1 | Places | One place | 3 places in one experience: **Crumbton** (city, START place), **The Hollow** (den place, 20 dens/server), **Assets** (library, not playable) | §1.1 |
| 2 | Tutorial | In the Hollow | Starts in Crumbton's safe **Hollow Gate Plaza**, sends the player home through the Hollow Gate tunnel once | §3.1 |
| 3 | Extraction | Cross the Hollow Gate | Enter one of 3 **Burrow Tunnels** at the city edge: everything carried is banked, then you teleport to The Hollow | §1.1, §3.5 |
| 4 | Teams | Critter / Ranger | **Civilian** (default, fully passive, can't be arrested), **Snack Bandit** (pull up the Snack Bandana; needed to grab, raid, fight), **Ranger** | §2 |
| 5 | Combat | none | Cartoon combat with **Health 100**: 3 critter magic powers (Paw Swipe, Charge Dash, Energy Bolt), identical for everyone, plus **one gadget slot** (Gumball Slingshot, Water Balloons, Foam Bonk Bat, Jelly Blob Launcher, Bubble-Wrap Shield) tiered by rarity. KO = dizzy stars + team-specific respawn. | §2.6, §2.7 |
| 6 | Loss rules | Drop 30% when caught | **Arrest** (Ranger Net) = Pen 15 s, all carried loot is **returned** (Ranger bounty). **KO as Bandit** = all carried loot **drops where you fell** (anyone can grab), respawn at your den. Civilians and Rangers lose nothing on KO. | §2.1, §2.6 |
| 7 | Crumbs | One wallet | **Pocket Crumbs** (earned selling in the city, carried, at risk) vs **Banked Crumbs** (in your den; Loose Crumbs raidable, Safe Crumbs partly protected) | §3.7 |
| 8 | Notoriety | none | **Heat 1–5**: rises on grabs/alarms/raids/KOs, multiplies city sell value, shows you on the Ranger radar, decays as Civilian | §2.5 |
| 9 | Heist depth | Alarms | Squeak Pads (tiptoe), Night-Lights, **Nibble Lock** minigame, Green/Purple/Gold **cookie-cutter keys**, **Snack Scanner**, **Snack Crates**, ingredients, gadget finds | §3.6 |
| 10 | Vendors | Snack Swap at gate | City **Snack Swap carts** (Heat-scaled, Pocket Crumbs), **Crate Dock** bulk buyer, **Hollow Market** (safe sell, den-district bonus), **Gadget Burrow** (buys, sells, crafts gadgets) | §3.7, §2.7 |
| 11 | Rides | Boards | **Animal rides**: free Starter + 5 Crumb tiers (speed + saddlebag). Robux rides exactly match one Crumb tier (Q8 = C). **Never lost**: respawn at your den after 60 s. Ranger Patrol Ostrich. | §3.8, §6.4 |
| 12 | Dens | Shelves, offline shield | **Raiding is a core PvP pillar.** Raidable any time, also offline (Q9); **Safes untouchable while the owner is offline** and cracked only with a timed **Wiggle Whisk** while online; **Lock Charms**, **Stashes**, 10-min per-den cooldown, ≤ 3 raids/hour | §5 |
| 13 | Build Mode | none | Grid furniture/decor/safes inside a fixed den house at launch (Q11); full walls/floors/rooms in the first big update | §5.4, §9 |
| 14 | Snack Kitchen | none | Den ovens bake 3 ingredients into a treat over 30 real minutes (offline too) | §5.5 |
| 15 | Power Levels | PvE bonus | Unchanged PvE bonuses; in combat Power Level is **looks only** (glow tier gray → blue → purple → gold) (Q12) | §4.9 |
| 16 | Season | 7 days | Still 7 days; reset list grows (rides, gadgets, safes, charms, kitchen). Snooze Stars stay the soft prestige. | §4.8 |
| 17 | Names | `Sneaking`, `HollowGate`, `SnackSwap`, `RangerStation`, fixed `ShelfSlot`/`TrapSlot`, `Snack` | `Team` + `CritterState`, `BurrowTunnel`, `SnackSwapCart`/`HollowMarket`, `RangerHQ`, runtime build items, `Pickup` | §8 |

## Owner decisions log
| Date | Decision |
|---|---|
| 2026-12-05 | Players are fixed, customizable critter characters (not their own avatars). |
| 2026-12-05 | Mega Mart Vault finale ships 6 weeks after launch. |
| 2026-12-05 | Paid currency is **Gumdrops** (permanent) with value-ladder packs and tiered multiplier passes (§6). |
| 2026-12-05 | Critter Power Levels: plentiful XP, scarce Gumdrops (§4.9). |
| 2026-12-06 | Character-powered VFX, not big clouds; realistic world, cartoon critters (PLAYBOOK §5). |
| 2026-12-06 | Core loop follows the extraction-heist genre's mechanics closely; IP and tone stay original and Mild. |
| 2026-12-06 | **Q6 = A:** 3 places (Crumbton city = START place, The Hollow dens, Assets library). Leaving the city through a Burrow Tunnel with loot teleports you home and banks it. |
| 2026-12-06 | **Q7 (reversed):** rides are **never lost**. Any owned ride (Starter, Crumb, Robux) respawns at the owner's den RideDock after a short cooldown (60 s). Crumb rides reset with the weekly Season (director default D1). |
| 2026-12-06 | **Q8 = C:** Crumb ride tiers (faster / carry more per tier) plus Robux-only rides that exactly match one Crumb tier's stats with a premium look. Gumdrops/Robux never buy stats above the Crumb tiers. |
| 2026-12-06 | "Bases are raidable, but in exchange people keep their rides": den raiding is a core PvP pillar. Safes, stashes and Build Mode added. Sneak state is called **Snack Bandit** mode. |
| 2026-12-06 | **Q9:** dens are raidable **any time, including while the owner is offline**; **safes are untouchable while the owner is offline** (only shelves/storage outside safes can be taken). Anti-grief tuning: max 3 successful raids/hour/den, 10-min cooldown after each. Safes are cracked only while the owner is online, with a timed crack tool; owner + crew alerted; higher tiers take much longer. |
| 2026-12-06 | **Q10 (replaces Snack Swipe):** cartoon combat with Health. Teams **Civilian** (default, **cannot attack at all**, KO = respawn in town keeping everything), **Bandit** (KO = respawn at den, carried loot drops where they fell), **Ranger** (KO = respawn at Ranger HQ keeping kit). Stealing between players = KO a loot carrier and grab the drop. Rangers can KO Bandits (loot drops) or Net them (Pen, loot returned for bounty). |
| 2026-12-06 | **Combat = both:** every critter has 3 magic powers (Paw Swipe, Charge Dash, Energy Bolt) **plus one gadget slot**; gadgets are tiered by rarity, found in heists, crafted, bought with Crumbs and sellable. Robux/Gumdrops only buy same-stat skins. |
| 2026-12-06 | **Q11:** launch Build Mode = furniture/decor/safes on a grid inside a fixed den house (move/rotate/sell back); full walls/floors/rooms in the first big update. |
| 2026-12-06 | **Q12 = A:** everyone has all 3 powers from the start with equal damage; Power Level is cosmetic in combat (glow gray → blue → purple → gold) and keeps only its PvE bonuses. Fight upgrades come only from Crumb-earned gadgets. |
| 2026-12-06 | **Teams by place (overrides any Civilian-in-Hollow rule below; answers Q15):** everyone in **The Hollow is always a Snack Bandit** (Team=Bandit on arrival, no bandana toggle there), so den owners and crews can always fight raiders and anyone in the Burrow Ring can be KO'd. **Civilian status exists only in Crumbton** (the city) and at the main spawn (Hollow Gate Plaza) before a player unlocks a den. A KO'd Bandit respawns at their den as a Bandit; travelling Hollow → Crumbton arrives as Civilian. Build Mode, den visits and Snack Kitchen in The Hollow are done as Bandit. A player who has not unlocked a den yet cannot travel to The Hollow (first den unlock at the end of the tutorial heist). |
| 2026-12-06 | **D1 = A:** Crumb rides reset Monday with other Crumb purchases; Starter + Robux rides stay. **D2 = A:** solo players start at Heat 3; crews and brand-new players at Heat 1. **D3 = A:** den furniture is permanent across the weekly reset; safes, ovens and traps return as free ghost blueprints to re-place. **D4 = B (overrides "only when home"):** safes can be cracked whenever the owner is online, even while they are in Crumbton; the owner (+crew) gets an immediate alert with a "Rush home" travel button; offline = untouchable. **D5 = B:** Snack Kitchen oven timers can be skipped with Gumdrops; price scales with time remaining (suggest `ceil(minutesLeft / 2)` Gumdrops, min 2); PvE only, never affects combat, raids or safes. |
| 2026-12-06 | **AI players (owner: "implement ai players specifically", so solo testing works and there is progression):** bots play the game like real players through the same services and rules (Civilian / Bandit / Ranger, 30 % Ranger cap, grab, sell, tunnel bank, den upgrades, powers + gadget fights, Ranger net -> Pen, den raids with the normal caps, Heat, KO). Shown with cute generated names + a BOT tag. Servers auto-fill to 6 actors when few players are online; a Studio-only toggle spawns test bots. Bots never buy anything, never save, and give players only small diminishing PvE rewards. Guard NPCs/townsfolk stay minimal (Civilian bots act as townsfolk witnesses). See §12. |
| 2026-12-06 | **Crumbton is a city on an island surrounded by the ocean** (houses removed). Kid-safe edge: swim a little, then a gentle shore current carries you back with a toast; nobody drowns or dies (§2.10). The whole island (ground, roads, cliffs, beaches) will be Blender mesh tiles from the owner's concept map (`docs/art/crumbton_map_concept.png`); the current terrain beach is temporary. |
| 2026-12-06 | **Swim-out mid-fight:** "if people are in combat and they swim out then they lose their items". In combat = dealt/took damage or chased/targeted by a Ranger in the last 10 s; crossing the current line then drops your CARRIED loot (bag + Pocket Crumbs) on the nearest beach for anyone to grab (20 s), and the last attacker/Ranger is credited like a KO. Banked Crumbs, den items, rides and gadgets are never lost (§2.10). |
| 2026-12-06 | **Sight-based AI (owner):** bot Rangers have a ~105° field of view, ~70 studs, line of sight blocked by walls, bushes and hide spots (HideSpot rules), slower peripheral notice; a "?" meter fills to "!" over their head. A bot Ranger that SEES a crime (grab, attack, hold-up, carrying stolen snacks with Heat) chases and nets that player to the Pen. Out of sight 6 s -> searches the last spot, then gives up. This supersedes "bots never net real players" **only for seen crimes**; bot Rangers stay passive otherwise. Bot Bandits are subject to the same vision. **AI townsfolk:** tenants (daily routines home <-> parks / shops / cart corners, window light on while home) and workers (stationed in the heist buildings) with smaller sight; seeing a grab runs a "calling the Rangers" meter. **Hold-up (kid-safe, no guns, no damage):** aim the charged magic paw power at a worker/tenant ("Paws up!"): they raise their paws, freeze and can't call; ~4 s after release they may call again; Rangers ignore it. Trigger tool configurable (power charge or a cartoon gadget). §12.1-12.3. |
| 2026-12-06 | **Passive bots:** "Tone down aggression from bots, make it so that bots only attack if you attack them, they should be more passive than anything." Bots never start a fight with, chase, net, bubble, rob or raid a real player; they hit back (softly, 15 s) only at the real player who hit them; they leave real players' drops alone for 8 s and step away from high-Heat players. Bot-vs-bot play is unchanged. Bots in The Hollow follow trail nodes for long trips and stroll between dens (§12). |
| 2026-12-06 | **Island picks:** layout option 3 (curved downtown streets, green forested NW spawn corner with the tunnel in a cliff face, wavy cliff coastline); downtown "gray zone" fully filled with Blender buildings + plazas + street furniture; textured animated ocean with shoreline foam. **Critters to start: Squirrel, Raccoon, Hamster (recoloured golden-cream/white), Red Panda** (Hedgehog/Possum shelved); all role outfits approved. |
| 2026-12-06 | **3 new downtown heist sites** ("make a couple more buildings in that gray zone robable"): **Sprinkle Ring Donuts** (between Bakery and Candy: unlock den lvl 1, odds C70/R25/E5/L0, 3 alarms), **Frosty Paws Creamery** (between Candy and Trucks: den lvl 3, C52/R33/E13/L2, 4 alarms), **Crunchtime Cereal Depot** (top tier just above Trucks: den lvl 5, C40/R35/E20/L5, 6 alarms, loading-yard exit). Each: Blender + PBR, walkable interior, worker critter (calls Rangers, hold-up works), back exit route, Ranger patrol loop, cart corner nearby. Heat per grab scales with tier like existing zones. Config goes into Config/Zones.luau when the buildings are placed in Studio. |
| 2026-12-06 | **C13 Spin Machine + gadget levels + species stats:** a spin machine in each den unlocks cartoon gadgets / magic and new animals ("weapons" = kid-safe gadgets and magic powers, never guns); duplicates convert to Gizmo Parts or Crumbs; spins are **earned in play** (daily free spin, heist trips, deliveries) **and sold for Gumdrops** (owner pick: 150 Gumdrops a spin, 10 a day max, same shown odds + pity, every spin logged); never sold for Robux directly. Unlocked gadgets level up with Crumbs or Parts. Each species gets stats from its real traits with a trade-off (fast = fragile, slow = tanky). See §2.11. |

## 1. Pitch & Pillars
Cartoon critters roam the cozy town of **Crumbton** after closing time. Pull up your Snack Bandana and you're a **Snack Bandit**: tiptoe past night-lights, nibble pantry locks open, stack snacks on your head, then race to a **Burrow Tunnel** at the edge of town. Slide down it and everything you carried is banked in **The Hollow**, where your den shows off your treats, bakes new ones and earns crumbs while you're away. Other Bandits may bonk you with glowing paw swipes and grab what you drop, or sneak into your den, so build it cozy and lock it tight. Park Rangers chase Bandits with butterfly nets and bubble wands. Get netted and you sit in the Lost & Found Pen for 15 silly seconds. Get KO'd and you see dizzy stars and wake up at home. Your ride always comes back.

| Playbook pillar | How it shows up here |
|---|---|
| It only counts if you get it home | Snacks and Pocket Crumbs are only safe once you enter a **Burrow Tunnel**. Heavier stack = slower waddle. |
| Offline-earning base | Shelves earn crumbs, ovens bake for 30 real minutes, Crumb Jar fills offline. Safes protect a share of your crumbs and are untouchable while you're offline. |
| Short cycles | Zones cycle every 5 min; Golden chance every 5 min, guaranteed every 15. Runs 3–7 min. Ovens 30 min. |
| Catchers earn as well | Ranger salary topped up to the server median, bounties scale with Heat and carried value. Pen is 15 s. |
| Weekly Season reset | Crumbs, levels, rides, gadgets, safes, charms, kitchen reset weekly. Stars, Snack Book, furniture, cosmetics, Robux rides, passes are permanent. |
| Co-play built in | Crews of 4 travel together, sell bonus, bubble rescue, hand-offs, crew raids and den defense, ping wheel, free crew servers for Plus. |
| First 90 seconds | Guided Bakery heist in the safe tutorial pays 150 Pocket Crumbs at about 70 s; first trip home at about 85 s; first upgrade at about 115 s. |
| Update cadence | New heist location every 2–3 weeks (§9). |

Tone rules: no weapons that look real; attacks are the critter's own sparkly magic and toy-like gadgets (foam, water, gumballs, jelly, bubble-wrap). "KO", "bonk", "dizzy" — never kill, death, blood or hurt. The Snack Bandana is a goofy snack napkin, not a crime mask. City snacks are "rescued leftovers" from closed shops. Rangers "return" snacks.

### 1.1 Places & travel (owner Q6 = A)
| Place | Role | MaxPlayers | Contents |
|---|---|---|---|
| **Crumbton** (START place) | City server | 30 | Hollow Gate Plaza (safe spawn, tutorial, Ranger HQ, West tunnel), streets, heist zones, Snack Swap carts, Crate Dock, Ride Garages, Lost & Found Pen, Trolley Stops, Respawn Points, 3 Burrow Tunnels |
| **The Hollow** | Den server | 20 | Hub (Tunnel Arrival, Town Trolley pad, Ranger Trolley pad, Hollow Market, Gadget Burrow, Upgrade board, Treetop Lounge), Burrow Ring of 20 den plots in 4 districts of 5 |
| **Assets** | Library | n/a | Kit library; never a teleport destination; refuses joins |

**Hollow → Crumbton (Town Trolley).**
1. Step on a `TrolleyPad` (Mode `Critter` or `Ranger`), tap **Ride**. 3 s boarding countdown.
2. Crewmates within 20 studs get a "Join the Trolley?" card (5 s). Accepted members travel as one party.
3. Server picks a city server (matchmaking below) and calls `TeleportService:TeleportAsync(CrumbtonId, party, TeleportOptions{ServerInstanceId = jobId})` with a branded "Trolley ride" teleport GUI.
4. Arrival: random `TrolleyStop` (one is in the Plaza), team Civilian, Heat restored from the carry block after Hollow decay.

**Crumbton → Hollow (Burrow Tunnels).** 3 `BurrowTunnel` mouths at the city edge: **West / Hollow Gate** (inside the Plaza), **North Culvert** (NE corner), **South Drainpipe** (SE). These are the chokepoints.
1. Touch the tunnel mouth trigger on foot or on a ride. Server checks a valid path (outside → inside sample, no teleport) and that the player isn't Bubbled, KO'd or InPen.
2. **Banking happens right here, server-side:** carried snacks, crates, ingredients, gadgets found → Pantry/inventory; Pocket Crumbs → Banked Crumbs; saddlebag too. Crew bonus captured (crewmates entering any tunnel within 10 s). Profile saved. Player is now `Traveling`: can't be hit, netted or KO'd.
3. 1 s slide animation, then `TeleportAsync` to a Hollow server with a free plot (party = crewmates who tunnel within 10 s).
4. Arrival at their den's burrow door (or `TunnelArrival`). "BANKED!" moment lists the haul.
5. Teleport fails 3× → `TunnelLobby` (safe room under the tunnel) with **Retry** / **Back to town** (empty-handed; the haul is already banked).

**Bandit KO respawn** also teleports to The Hollow (§2.6) using the same pipeline; nothing is carried, so nothing is banked.

**Matchmaking.** Each server writes a heartbeat every 10 s to MemoryStore sorted maps `CityServers_v1` / `HollowServers_v1` (key JobId, TTL 30 s, value `{players, rangers, freePlots, placeVersion, privateKey}`). Pick: same `placeVersion`; free slots ≥ party + 2 (Hollow: free plots ≥ party); prefer servers with Roblox friends or crewmates; then fullness 40–85%; Ranger intent prefers servers under the Ranger cap. Fallback: `TeleportAsync` without an instance id. Private crew servers (`PrivateServerId ≠ ""`): one `ReserveServer` code per place per private server, cached in `PrivateCodes_v1`.

**Teleport data rules.**
- `TeleportData` is **never trusted**; UI hints only (which loading art).
- Before any teleport the origin server writes `meta.travel = {ticket, toPlace, intent ("Critter"|"Ranger"|"KORespawn"), crewId, at}` and the `carry` block, saves and waits, then teleports. The session ends on `PlayerRemoving`; the destination's `StartSessionAsync` waits for/steals the lock (ProfileStore). The destination applies `meta.travel` only if `toPlace` matches and `at` < 120 s old, then clears it.
- Ranger intent becomes `Team=Ranger` on arrival only if the city cap allows; otherwise Civilian + queue.

**Disconnect mid-carry (Crumbton).**
| Case | Result |
|---|---|
| "Hot" (Bandit and any of: took damage, Ranger or hostile Bandit within 60 studs, revealed/alarm-pinged/bubbled in the last 20 s) | Counts as a KO: all carried loot drops at the last position. |
| "Calm" | Carry saved as `carry.status = "Pending"` for 5 min with Heat and last position. Next join (Crumbton) respawns the player at the nearest `RespawnPoint` to that spot, Bandit, carrying it, with 5 s spawn protection. After 5 min it's gone. |
| Server shutdown (`BindToClose`) | Everything carried is banked at 100%. |
| Teleport failure | Tunnel Lobby (already banked). |
A pending carry is never banked by joining The Hollow.

## 2. Teams, Roles & Combat

### 2.1 Critter teams: Civilian and Snack Bandit
| Item | Rule |
|---|---|
| Species | Raccoon, Possum, Squirrel, Hedgehog in MVP. Identical stats and powers; each has its own Power Level (looks + PvE, §4.9) and cosmetics. **Superseded by C13 (§2.11):** launch critters are Squirrel, Raccoon, Hamster, Red Panda, each with a species stat profile (speed, jump, carry, health, stealth); powers stay identical. |
| **Civilian** (default) | Not criminal. **Cannot attack at all** and can't be netted. Can walk anywhere in Crumbton incl. inside zones to scout. Can't grab, nibble, pick up keys, sell at carts or raid. Doesn't trigger sensors. Can be KO'd by Bandits (respawns in town, loses nothing; the Bandit gains only Heat). No collision with Rangers. |
| **Snack Bandit** | Toggle with the **Snack Bandana**: key **E**, gamepad **ButtonY**, touch button left of Jump (≥ 44 pt). Pull-up 0.75 s. Needed to grab, nibble, pick keys, sell at carts, attack and raid. Bandits can be attacked by Bandits and Rangers and netted by Rangers anywhere outside no-combat zones. Orange outline + footprint trail. |
| **Hold to transform** (owner 2026-12-06, C7; supersedes the toggle keys above for players) | **Hold F** (PC), **hold L1** (gamepad) or **hold the on-screen "Bandit" button** (phone) for 1.5 s to become a Snack Bandit; a circle left of the health bar fills while held. Server-timed (start/cancel only; damage, KO or breaking a rule cancels). Completion: transform clip (reuses "cheer" for now) + paw/eye glow, a charge ring at the feet and a short sparkle, outfit swaps to Bandit. Holding again as a Bandit goes back to Civilian under the pull-down rules below. Values: `Config/Transform`. |
| Pull-down (back to Civilian) | Only if carrying nothing (snacks, crates, keys, Pocket Crumbs), outside zones, no damage dealt or taken and not revealed/bubbled in the last 15 s; 1.5 s animation (still Bandit). Toggle cd 5 s. **Carrying anything locks the bandana up.** |
| No-combat zones | Hollow Gate Plaza, all of The Hollow except den plots during raids (§5.2), 15 studs around `PenExit`s, `RespawnPoint`s and `TrolleyStop`s, Tunnel Lobby. |
| Mobility | **Charge Dash** replaces Scurry (§2.6). **Hide** in `HideSpot` (max 6 s, cd 10 s; revealed by Whistle; can't attack while hidden). **Tiptoe** (hold C, or stick under half: speed ≤ 8). **Pop** a bubbled crewmate (hold 1 s). |
| Arrested (Ranger Net) | 15 s in the **Lost & Found Pen**. **All** carried snacks, crates, ingredients, keys and Pocket Crumbs are **returned** (removed; Ranger gets bounty). Released through 1 of 3 random `PenExit`s as Civilian with 5 s Fresh Start. Heat resets. A ridden ride goes home (60 s). |
| KO'd as Bandit | See §2.6: loot drops where you fell, respawn at your den in The Hollow. |
| Dropped pickups | Any Bandit can grab them (20 s). A Ranger can tap **Return** for 20% of their value (banked). |
| Newbie Glow | First 120 s of a player's first 3 city visits and the whole tutorial: can't be damaged, KO'd or netted, and can't attack. |

### 2.2 Ranger
| Item | Rule |
|---|---|
| Sign-up | **Ranger HQ** in the Plaza, or the **Ranger Trolley** pad in The Hollow. Free kit, no grind gate. |
| Cap | ≤ 30% of the city server (min 1; 30 players = 9). Queue shows your place. |
| Shift (owner 2026-12-06) | Being a Ranger is a **timed shift: 15 min** (Config/RangerShift, tunable). A HUD pill above the health bar counts down and flashes red in the last minute (+ toast). At the end you are swapped back to Civilian (once you're not KO'd or travelling); taking any **Exit Point hop** also ends the shift (the picker warns "Leaving ends your Ranger shift", a second tap confirms, you hop as a Civilian). Then a **3 min re-enlist cooldown**, so the slot goes to the next critter in the queue. Bot Rangers follow the same rules. |
| Kit (arrest tools) | **Butterfly Net** (8 studs, cd 1.2 s): arrests a Bandit who is **Bubbled or at ≤ 40 Health**; otherwise the Bandit "wiggles free" (full cd). **Bubble Wand** (40-stud projectile, bubbles 2.5 s, knocks a Bandit off a ride; cd 6 s). **Whistle** (reveals Bandits/hidden within 30 studs 3 s, cd 20 s). **Sprint** (17 → 22 for 3 s, cd 6 s). |
| Combat | Same 3 powers and 1 gadget slot as critters (§2.6–2.7). Can damage/KO **Bandits only** (never Civilians, Rangers or crewmates). |
| KO'd | Dizzy stars 3 s, respawn at Ranger HQ after 5 s with full kit, 10 s spawn protection. Loses nothing. |
| Ranger ride | **Sprinty the Patrol Ostrich**: free, 34, **Gallop** 40 for 3 s (cd 10 s). Bubble Wand and Energy Bolt usable from the ostrich; Net and Paw Swipe aren't (dismount 0.5 s). Spawns at Ranger HQ or any Ride Garage. |
| Radar | Sensor pings and Heat blips (§2.5). |
| Keeps | Same wallet (all Ranger pay is **banked directly**), same den, cosmetics, Snack Book. |
| Cannot | Grab, raid, attack non-Bandits, enter The Hollow as Ranger (leaving through an exit ends the shift; see Shift). |
| Pay | §4.7. Ranger Rank 1–20: badges, colors, +5% pay per rank (pay only). |

### 2.3 Swapping
At Ranger HQ, both ways. 3 s animation, 60 s cd. Only as Civilian carrying nothing. Auto-Civilian on rejoin and on entering The Hollow.

### 2.4 Anti-camping
| Problem | Counter |
|---|---|
| Rangers parked at a zone door or tunnel mouth | > 20 s within 25 studs of the same `SnackSpawn`, zone door or `BurrowTunnel` mouth without a catch → **Coffee Break** (salary pauses). `PatrolBeacon`s pay +15 (60 s cd each). |
| One exit | 3 tunnels on 3 edges; one Snack Swap cart moves between `CartSpot`s each restock. |
| Same site | Zones Open → Closing → Restocking, staggered: 2 of 3 open. |
| Predictable alarms | Squeak Pads and Night-Lights re-slot every restock. |
| Pen-exit / spawn camping | No-combat 15 studs around exits/spawns; respawn i-frames 4 s; 10 s spawn protection (§2.6). |
| Den-door camping (Hollow) | Defenders respawn at their den door with 10 s protection; no damage within 12 studs of a `DenDoor` for 10 s after any respawn there. |
| Newbie farming | Newbie Glow. KO of a Civilian gives no loot and +10 Heat. |

### 2.5 Heat
| Item | Rule |
|---|---|
| Points | `HeatPts` 0–100; `Heat = 1 + floor(min(HeatPts, 99) / 20)` → 1..5 |
| Gains | Grab Common +2, Rare +4, Epic +8, Legendary/Golden +16; ingredient +1; key +2; crate +6; gadget find +4; Squeak Pad +10; Night-Light +6; Nibble miss +2; Nibble opened +3; KO a Bandit +6, a Civilian +10, a Ranger +12; den raid grab or safe crack +10 |
| Start on bandana-up | `HeatPts = max(current, start)`: solo 40 (Heat 3); with ≥ 1 crewmate in the server 0 (Heat 1); Newbie (first 3 visits or Den Lv < 3) 0. (D2) |
| Decay | As Civilian or in The Hollow: −1 pt per 2 s (one level per 40 s). None as Bandit. Arrest or Bandit KO: reset to start. |
| Sell multiplier (Snack Swap carts, Crate Dock) | Heat 1/2/3/4/5 → **×1.0 / 1.1 / 1.25 / 1.45 / 1.7** |
| Ranger radar | H1 sensor pings only (10 s); H2 pings 15 s; H3 fuzzy blip every 20 s (40-stud circle); H4 every 10 s (25); H5 every 3 s (12) + bandana glows through walls to Rangers within 60 studs |
| Ranger bounty multiplier | `1 + 0.15 × (Heat − 1)` → ×1.0..1.6 |
| Bounty tag | Bandits at Heat ≥ 3 show their current bounty (§4.7) over their head |

### 2.6 Combat (cartoon, Health-based)
**Who can hit whom** (outside no-combat zones, never crewmates, never Newbie Glow, never during i-frames/spawn protection, never Traveling/InPen/Hidden targets):
| Attacker ↓ / Target → | Civilian | Bandit | Ranger |
|---|---|---|---|
| Civilian | no | no | no |
| Bandit | yes (no loot, +10 Heat) | yes | yes |
| Ranger | no | yes | no |
In The Hollow: only inside a den plot during a raid: the raider (Bandit) and the owner + crew ("Home Defense", any team) can hit each other (§5.2).

**Health.** `MaxHealth = 100` for everyone (never sold, never levelled). **C13:** MaxHealth = 100 x the species health stat (Squirrel 85 ... Red Panda 115, §2.11); still never sold or levelled. Regen 5/s after 6 s without taking damage. Health bars over heads (crew + current enemies), own bar on HUD.

**Powers (identical for everyone, Q12 = A).** Each power is the critter's own magic: charge glow on paws, energy swirls, rune ring at feet, streak on release, star burst on hit (PLAYBOOK §5 attachment VFX). Glow color = Power Level tier (1–3 gray, 4–6 blue, 7–9 purple, 10–11 gold); **looks only**.
| Power | Input | Damage | Range / shape | Cooldown | Notes |
|---|---|---|---|---|---|
| **Paw Swipe** | Tap Attack | 12 | 6-stud melee, 120° front cone | 0.6 s | Small knockback (2 studs) |
| **Charge Dash** | Dash button | 18 on first contact | 14-stud dash in 0.35 s (speed burst, replaces Scurry) | 8 s | 0.25 s rune-ring wind-up; no dash while holding a crate |
| **Energy Bolt** | Hold Attack 0.4 s, release | 15 | Projectile 50 studs, 80 studs/s, server-simulated | 3 s | Usable from rides |

**Gadget slot:** see §2.7.

**KO.** Health 0 → **dizzy stars** 3 s lying on the ground (can't be hit, no loot interaction), then:
| Team | Loot | Respawn | Protection |
|---|---|---|---|
| Civilian | Keeps everything (carries nothing at risk anyway) | Nearest `RespawnPoint` after 3 s | 4 s i-frames + 10 s spawn protection |
| **Bandit** | **All carried loot drops where they fell** (snacks, crates, ingredients, keys, Pocket Crumbs as `CrumbPouch`), grabbable by any Bandit for 20 s; Rangers can Return for 20%. Gadget and ride are kept (ride goes home, 60 s). | **Teleport to The Hollow, at their den** (KORespawn travel). Becomes Civilian. Heat resets. | 4 s i-frames on arrival |
| Ranger | Keeps kit | Ranger HQ after 5 s | 4 s i-frames + 10 s spawn protection |
I-frames end early if you attack. Spawn protection: no damage dealt or taken while within 20 studs of where you spawned, for up to 10 s.

**Rangers: KO vs arrest.**
| | Net arrest (Bubbled or ≤ 40 HP) | KO by a Ranger |
|---|---|---|
| Bandit goes to | Lost & Found Pen 15 s (city) | Their den (teleport) |
| Carried loot | **Returned** (removed from play) | **Drops** at the spot (other Bandits can grab it; Rangers can Return) |
| Ranger pay | Full bounty (§4.7) | 60% of bounty; plus 20% Return bonus on any pickups they return |
So netting pays best; KO is the fallback when a Bandit fights back.

**Stealing between players** = KO a Bandit who's carrying and grab the drop. Golden snacks drop like anything else and keep their server-wide beam.

**Server validation (CombatService).** Client sends intents only (`RequestAttack`). Server checks: team matrix, both outside no-combat zones, cooldown per power/gadget, attacker not KO/Bubbled/Hidden/InPen/Traveling, melee range from server HRP positions + 2 studs slack, facing cone, LOS raycast; projectiles and dash simulated server-side; per-player attack rate ≤ 6/s; damage applied by server only. Hit/KO VFX broadcast via `NotifyEffect`.

### 2.10 Island edge and the swim-out rule (owner 2026-12-06)
Crumbton is an island. The coast is a polygon outline (`Shared/Config/Island.luau`, or a `workspace.IslandOutline` folder of points that overrides it without code changes); every distance below is measured outside that outline.
- **Swim a little:** water starts ~46 studs out. Past **96 studs** (the "current line") a gentle shore current (24 studs/s, horizontal) carries the critter back; it lets go inside 84. Toast: "The current's too strong, head back to shore!". Past 150 studs: set down on the beach. No drowning, no damage, no death, ever.
- **In combat** (server-tracked, player attribute `InCombatUntil`): dealt or took damage, or chased/targeted by a Ranger (netted, bubbled, or a Ranger within 30 studs closing in at >= 6 studs/s) within the last **10 s**. HUD: small crossed-swords "In combat N" tag with a countdown.
- **Swim-out mid-fight:** an in-combat critter (any team, players and bots alike) that crosses the current line while carrying loses its **carried** loot only: bag pickups + Pocket Crumbs. Never Banked Crumbs, den items, rides or gadgets. The loot washes up as a pile on the nearest dry beach point and is grabbable by anyone for 20 s (the KO spill). The last foe is credited like a KO: a Ranger gets 60 % of the live bounty x streak (once per Bandit per 60 s), a Bandit gets KO Heat. Toast "You swam out mid-fight, your loot washed ashore!" + splash VFX, then the normal push-back.
- Out of combat: push-back only, loot kept.
- **AI bots** obey the same rule (it runs on every character) and never reach the water: an invisible bot-only wall 34 studs off the coast (collision group `BotBarrier` vs `Bots`) that pathfinding routes around.

### 2.7 Gadgets (one slot; our analog of the genre's weapon trade)
| Gadget | Type | Damage (Common) | Range | Cooldown | Special |
|---|---|---|---|---|---|
| **Gumball Slingshot** | Projectile | 10 | 70 studs | 1.2 s | Fast, small |
| **Water Balloon Bag** | Thrown, 6-stud splash | 20 | 40 studs | 4 s, 3 balloons then 8 s refill | "Soggy" −20% speed 2 s |
| **Foam Bonk Bat** | Melee | 22 | 7 studs | 1.4 s | 4-stud knockback |
| **Jelly Blob Launcher** | Projectile | 8 | 45 studs | 5 s | Sticky: −40% speed 2 s |
| **Bubble-Wrap Shield** | Defense | – | front 120° | 10 s | Blocks 60% of damage from the front for 3 s |

| Rarity | Damage / block | Cooldown | Color |
|---|---|---|---|
| Common | ×1.00 | ×1.00 | Gray |
| Rare | ×1.10 | ×0.95 | Blue |
| Epic | ×1.20 | ×0.90 | Purple |
| Legendary | ×1.30 | ×0.85 | Gold |
Cap: the best gadget is at most +30% over Common; powers (everyone's main kit) never scale.

| Source | Rule |
|---|---|
| **Found in heists** | `GadgetSpawn` (1 per zone per restock) and inside locked pantries. Rarity odds by zone: T1 C80/R20, T2 C55/R35/E10, T3 C35/R40/E20/L5. Found gadgets are carried loot (drop on KO, returned on arrest) until banked at a tunnel. |
| **Bought** (Gadget Burrow, Crumbs) | Common 500, Rare 2,000 (Den Lv 4). Epic/Legendary can't be bought. |
| **Crafted** (Gadget Bench in the Gadget Burrow) | 3 of the same gadget + rarity + Crumbs (Rare 1,000 / Epic 4,000 / Legendary 12,000) → 1 of the next rarity |
| **Sold** (Gadget Burrow buys back, Banked Crumbs) | Common 150, Rare 700, Epic 2,500, Legendary 8,000 |
| Inventory | 6 stored gadgets (Season), 1 equipped. Equip/unequip in The Hollow or the Plaza only. |
| Skins | Robux/Gumdrop gadget and power-VFX skins: identical stats, looks only. |
| Season | Gadgets reset weekly with the economy. |
Never sold for Robux/Gumdrops: any gadget, rarity, damage, cooldown or Health.
**C13:** six more gadgets are unlocked at the den Spin Machine and every unlocked gadget levels up (§2.11). Bots and heist finds keep using the five launch gadgets.

### 2.11 Den Spin Machine, gadget levels, species stats (owner feedback #2 C13, 2026-12-06)
Config: `Shared/Config/Spins.luau`, `Config/Gadgets.luau` (SpinTypes, Levels), `Config/Critters.luau` (Stats). Server: SpinService, GadgetService, MovementService, CombatService, VisionService. Contract: CONTRACTS §8l.

**Spin Machine.** One per den plot (tag `SpinMachine`, attr `PlotIndex`; tools/studio/PlaceSpinMachines.luau puts it at plot-local (17.2, 0, 15.5), mirroring the Crumb Jar). Only the den owner can spin it (shared machines use PlotIndex 0). The server rolls: rarity weights Common 60 / Rare 28 / Epic 10 / Legendary 2 (empty rarities are skipped and the odds shown on the machine are renormalized), pity = Epic or better at least every 12 spins, Legendary at least every 50. The pool = the spin gadgets plus non-starter species that have a model.
| Result | Rule |
|---|---|
| New gadget | Unlocked permanently (it can now be bought in the Gadget Burrow at Common 500 / Rare 2,000, and levelled); a Common copy goes into the season inventory if there is room. |
| Duplicate gadget | Gizmo Parts: Common 1, Rare 2, Epic 4, Legendary 8. |
| New species | Unlocked permanently (pick it in the Wardrobe). |
| Duplicate species | Banked Crumbs: 300 / 800 / 2,000 / 5,000 by rarity. |

**Earning spins (play only, no Robux path).** 1 free spin per UTC day. Ticket progress: +1 per 1,000 Crumbs of value banked through a tunnel delivery, +0.25 per heist trip that banked something; max 6 tickets earned per day, max 20 held. Codes and dev grants may add tickets. A purchase source does not exist; adding one needs an owner decision (§6) and must never sell power.

**Spin gadgets (kid-safe, cartoon).** Sidegrades of the launch five; "rarity" here is how rare the unlock is, not more power.
| Gadget | Spin rarity | Type | Damage | Range | Cooldown | Special |
|---|---|---|---|---|---|---|
| Pillow Pounder | Common | Melee | 20 | 8 | 1.3 s | 6-stud knockback |
| Frosty Puff Wand (magic) | Common | Projectile | 11 | 60 | 1.6 s | chill: -15% speed 1.5 s |
| Rainbow Boomerang | Rare | Projectile | 14 | 65 | 2 s | |
| Leaf Shield Charm (magic) | Rare | Shield | - | - | 9 s | blocks 50% for 4 s |
| Bubblegum Bomb | Epic | Thrown, 8-stud splash | 18 | 45 | 5 s, 2 then 9 s refill | sticky: -30% speed 2 s |
| Glitter Comet (magic) | Legendary | Projectile | 16 | 80 | 2.5 s | fast streak |

**Gadget levels (Lv 1-6).** At the Gadget Burrow / Bench or your den's Spin Machine. Cost to reach a level: Lv2 400 Crumbs or 1 Part, Lv3 900 / 2, Lv4 1,800 / 3, Lv5 3,500 / 5, Lv6 6,500 / 8. Each level above 1: +4% damage/block, -2% cooldown, stacked with item rarity and capped at x1.45 damage and x0.78 cooldown; shield block capped at 80%. Levels are per gadget type and reset with the weekly Season (like other Crumb upgrades); unlocks are permanent.

**Species stats** (multipliers; every row's five (stat - 1) values sum to 0, and health falls as speed rises).
| Species | Speed | Jump | Carry | Health | Stealth | Status | Why |
|---|---|---|---|---|---|---|---|
| Squirrel | 1.10 | 1.22 | 0.86 | 0.85 | 0.97 | starter | Tree-top sprinter: fastest and best jumper, small cheeks, fragile, the bushy tail gives it away. |
| Hamster | 1.02 | 0.80 | 1.20 | 0.90 | 1.08 | starter | Wheel-runner with cheek pouches: most carry and tiny to spot, stubby legs barely jump, bruises easily. |
| Raccoon | 0.96 | 0.88 | 1.10 | 1.00 | 1.06 | starter | Masked night prowler with clever hands: sneaky and carries a lot, plodding walker and heavy jumper. |
| Red Panda | 0.92 | 1.06 | 0.96 | 1.15 | 0.91 | starter | Sure-footed climber in a thick coat: toughest and a good jumper, slow on the ground, bright red fur stands out. |
| Bunny | 1.05 | 1.35 | 0.85 | 0.85 | 0.90 | needs model (Rare) | Big jumper, light load. |
| Otter | 0.98 | 0.96 | 1.06 | 0.98 | 1.02 | needs model (Rare) | All-rounder. |
| Turtle | 0.80 | 0.70 | 1.15 | 1.40 | 0.95 | needs model (Epic) | Slow tank. |
| Cheetah Cub | 1.22 | 1.10 | 0.85 | 0.75 | 1.08 | needs model (Legendary) | Fastest, glass cannon. |
Applied server-side: WalkSpeed (critters and Rangers) x speed, JumpPower x jump (JumpHeight x jump²), carry capacity x carry (`Formulas.carryMaxFor` / `speciesCarrySlots`), MaxHealth = 100 x health, NPC sight fill speed / stealth. `needsModel` species are never rolled or selectable until their Blender model ships. Launch species stay free for everyone.

**Never sold:** species, species stats, gadget unlocks, gadget levels, Parts and spin tickets have no Robux or Gumdrop path (Monetization.luau checked 2026-12-06). §6's "Gumdrops buy ... species" means species **skins/cosmetics** only.

## 3. Core Loop

### 3.1 First 90 seconds (start = Crumbton Plaza, then home once)
| Time | Beat |
|---|---|
| 0–8 s | Spawn in the **Hollow Gate Plaza** (safe, no-combat). One-tap species pick. Civilian. |
| 8–20 s | Glowing paw prints 100 studs to the back door of **Butterbun Bakery** (tutorial wing, instanced snacks). |
| 20–25 s | "Pull up your Snack Bandana!" → Snack Bandit, bandana pop VFX. |
| 25–45 s | Grab 6 personal glowing snacks (0.3 s hold): 5 Common + 1 Rare. A practice Squeak Pad teaches Tiptoe (can't fail). |
| 45–60 s | NPC Ranger "Bumble" (badger) slapstick chase; prompt "Paw Swipe!" knocks his hat off (teaches attack, no real damage); he trips over a bin. Can't be caught or hurt. |
| 60–72 s | Plaza **Snack Swap cart** buys 5 snacks: 95 × Heat 1 + First Haul 55 = **150 Pocket Crumbs** (first payout; coin pile pops on your head). |
| 72–85 s | Arrow to the **Hollow Gate** tunnel: "Pocket Crumbs are only safe at home!" Slide in: **BANKED!** big-score moment before the teleport GUI. |
| 85–100 s | Teleport (tunnel-slide loading art). Arrive at your den door in The Hollow. |
| 100–120 s | Upgrade board 8 studs away. Bag Lv1 = 100. **First upgrade ≈ 115 s.** |
| 120–160 s | Build Mode intro: place one shelf, put the Rare on it. Crumb Jar starts. Non-blocking "Starter Snack Sack: View" card. Quest: "Ride the Town Trolley for your next heist." |
Teleport risk: the home trip lands in the 60–180 s window. Mitigation: custom teleport GUI that keeps the BANKED moment on screen, den pre-built on arrival, AC in §10.

### 3.2 Repeating loop
| Step | Typical time |
|---|---|
| 1. Hollow: collect Jar and oven treats, equip a gadget, ride the Trolley (crew joins) | 15–30 s + load |
| 2. Civilian: scout an open zone (Scanner optional), take a ride from a garage | 20–45 s |
| 3. Bandana up: tiptoe, dodge Night-Lights, Nibble doors, grab snacks/keys/crates/gadgets, load the saddlebag, fight off rivals | 45–120 s |
| 4. Sell at a cart / Crate Dock (Heat bonus, Pocket Crumbs) or carry raw | 10 s |
| 5. Extract through a Burrow Tunnel | 20–60 s |
| 6. Den: display, bake, Hollow Market, Safes, buy rides/gadgets/upgrades, defend or raid, Hibernate | 30–120 s |
| **One run** | **3–7 min** |

### 3.3 Heist zones (all in Crumbton)
| Zone | Tier | Unlock | Snack odds (C/R/E/L) | Squeak Pads | Night-Lights | Locked pantries | Crates | Gadgets |
|---|---|---|---|---|---|---|---|---|
| Butterbun Bakery | 1 | start | 80/18/2/0 | 3 | 1 | 1 (Green) | 1 (T1) | 1 |
| Sugarplum Corner Candy Co. | 2 | Den Lv 2 | 60/30/9/1 | 4 | 2 | 2 (Green, Purple) | 1 (T2) | 1 |
| Food Truck Alley | 3 | Den Lv 4 | 45/35/17/3 | 5 | 3 | 2 (Purple, Gold) | 2 (T3) | 1 |
Cycle (5:00): Open 3:30 → Closing 0:30 → Restocking 1:00; offsets 0, 1:40, 3:20. Golden: every 5-min tick 25% in an Open zone (or an open Gold pantry); pity 15 min; 10 s banner + beam; never sold.

### 3.4 Carry weight & speed (unchanged formulas)
`C_base = 6 + 2 × BagLv`; `C_max = C_base × BackpackTier` (1/1.5/2/3); `f = CarryWeight / C_base`; WalkSpeed `18 × (1 − 0.30 × min(f,1) − 0.30 × max(f−1,0))`, floor 8 (empty 18, full 12.6, 1.5× 9.9). Crate weight 6, max 1, no Dash/Hide while holding. Keys, gadgets and Pocket Crumbs weigh 0. Ranger 17 / sprint 22. Over 10 items the stack becomes a sack mesh.

### 3.4b Backpack slots (owner feedback #2 C8, 2026-12-06; `Config/Backpack`, CONTRACTS §8j)
The bag is a slot grid. Slots = `floor(C_max)` (min 6), so Bag upgrades and the Backpack ladder still raise it. Common snacks/ingredients take 1 slot, Rare 2, Epic 3, Legendary 4 (an Nx1 tile; owner pick 2026-12-06), a Crate 2; keys, found gadgets and Pocket Crumbs take none (Pocket). A grab is refused (`BagFull`) when the item's slots don't fit; weight no longer blocks a grab but still sets the walk speed above. The old weight gate is parked behind `Backpack.Mode = "Weight"`. Selling at a Sell Station (C9; the old cart / Crate Dock only while `SellStations.LegacyCartsForPlayers`) or from the Den stash at the Hollow Market stays the extract step; the Backpack UI only requests drops and sells.

### 3.5 Extraction, display, selling
Tunnel entry banks everything (§1.1). Pantry max 40 items (overflow auto-sold at Hollow Market rate). Display on placed shelves (§5.4). Sell: §3.7.

### 3.6 Heist depth (kid-friendly analogs)
| Feature | Rule | Numbers |
|---|---|---|
| **Squeak Pads** | A Bandit crossing faster than 8 studs/s trips it (Tiptoe passes). Trip: squeak, Heat +10, Ranger radar ping 10 s, zone "Alert" 30 s (Nibble Locks +50% time). | 3/4/5 per zone, re-slotted each restock |
| **Night-Lights** | Lamp sweeping a 30° cone, 25 studs, 90° arc every 4 s. A Bandit in cone > 0.4 s with LOS trips it: Heat +6, ping 6 s. Civilians ignored. | 1/2/3 per zone |
| **Nibble Lock** | Opens a `PantryDoor` (and den doors). Pointer circles every 1.6 s; tap in the 60° crumb window. Taps: plain 3, Green 3, Purple 4, Gold 5. Miss = squeak, Heat +2, −1 tap. Typical 4–8 s. Door stays open 20 s. Taking damage cancels the round. | Server-timed; "Easy Nibble" setting widens to 90° (PvE, open to all) |
| **Cookie-cutter keys** | Green (T1+), Purple (T2+), Gold (T3) at `KeySpawn`s each restock. Bandit-only, weight 0, 1 per color. Locked pantry = matching key (used up) + Nibble. Lost on arrest, KO (drops), leaving the city or restock. Hand-Off to crew. | Locked pantries: 4–6 snacks at the next tier's odds; Gold pantry can hold the Golden; pantries can hold a gadget |
| **Snack Scanner** (Crumbs) | **Scan** (charge −1): 8 s reveal for you + crew of snacks, pads, Night-Light cones, keys. In The Hollow: Stashes within 20 studs. +1 charge per tunnel banking with ≥ 1 item, +1 more if haul ≥ 300. Trade up at the Gadget Burrow. | Pocket 800 crumbs, 3 charges, 60 studs. Super: full Pocket + 4,000, 5, 90, shows crates/gadgets. Mega: full Super + 15,000, 8, 120, shows Golden spot. Season. |
| **Snack Crates** | Sealed crate at a `CrateSpawn` (1.5 s hold). 5 snacks rolled at spawn from zone odds (earned, never sold). Sell sealed at the Crate Dock or bank and open at your den. | Weight 6 |
| **Ingredients** | Flour Sack, Berry Basket, Butter Block (Common 8, w1), Cocoa Tin, Honey Pot (Rare 35, w2), Vanilla Star (Epic 150, w3) at `IngredientSpawn`s (4 per zone) | Heat +1 |

### 3.7 Vendors and Pocket vs Banked Crumbs
| Vendor | Where | Pays | Value |
|---|---|---|---|
| **Snack Swap carts** (×2) | Crumbton: one in the Plaza, one moving between 4 `CartSpot`s | **Pocket** | `Σ Value × HeatMult × M_stars × Power × CrumbMult × (1 + crew + friend)` (Bandit, carried snacks only) |
| **Crate Dock** | Crumbton east edge, far from tunnels | **Pocket** | `1.3 × CrateValue × HeatMult × M_stars × Power × CrumbMult` |
| **Hollow Market** | Hollow hub | **Banked** | `Σ Value × (1 + DistrictBonus) × M_stars × Power × CrumbMult × (1 + capturedCrew + friend)`; no Heat |
| **Gadget Burrow** | Hollow hub | **Banked** | Gadget buy-back table §2.7 |
| Den-district bonus | 4 districts of 5 plots | | `0.05 × other occupied Home dens in your district`, max +0.20 |
- **Pocket Crumbs**: earned in the city, shown over your head, lock the bandana up, removed on arrest, drop as `CrumbPouch` on Bandit KO, banked only by a tunnel.
- **Banked Crumbs**: the spendable wallet, split into **Loose Crumbs** (pile in your den, raidable) and **Safe Crumbs** (in Safes, §5.3). Spending takes Loose first. "Auto-stash" (default on) fills Safes up to capacity.
- Ranger pay, den income, Hollow Market and Gadget Burrow sales go straight to Banked.
- Trade-off: city sell up to ×1.7 but carried home at risk; Hollow Market safe at ×1.0–1.2.
- "Double this haul" rewarded ad: Hollow Market sales only.

### 3.8 Animal rides (Q7 reversed, Q8 = C)
| Tier | Ride | Top speed | Saddlebag (weight) | Price | Unlock |
|---|---|---|---|---|---|
| 0 | **Shellby the Wheelbarrow Tortoise** (Starter) | 26 | 4 | free, permanent | start |
| 1 | **Puddle Duck Scooter** | 30 | 6 | 1,200 crumbs | Den Lv 2 |
| 2 | **Corgi Cart** | 32 | 10 | 5,000 | Den Lv 4 |
| 3 | **Hopscotch Hare Buggy** | 35 | 12 | 15,000 | Den Lv 6 |
| 4 | **Billy Goat Go-Kart** | 36 | 18 | 45,000 | Den Lv 8 |
| 5 | **Llama Limo** | 38 | 24 | 120,000 | Den Lv 10 |
| Ranger | **Sprinty the Patrol Ostrich** | 34 (Gallop 40, 3 s, cd 10 s) | – | free | Ranger |

| Rule | Value |
|---|---|
| Ride speed | `Top × (1 − 0.15 × saddleFill)`; personal carry doesn't slow a ride |
| Saddlebag | Tap **Load** next to your parked ride (1 s): moves snacks/crates to it up to its cap; owner only. Banked at a tunnel. Counts as carrying (bandana locked). |
| Where | Spawn at your den `RideDock` or any city `RideGarage`. Auto-park on entering a `HeistZone`, pantry or the Plaza. Can drive into a Burrow Tunnel. No grabbing, selling, Nibbling, Paw Swipe or gadgets while mounted; Energy Bolt OK. |
| Knock-off | A Bubble Wand hit or ≥ 25 damage in 2 s dismounts the rider; the ride parks. |
| Arrest or KO while riding / with a loaded parked ride | Saddlebag follows the loss rule (returned on arrest, drops on KO). The ride **despawns and goes home**: respawnable after **60 s**. **Rides are never lost.** |
| Ownership | Starter: permanent. Crumb tiers: bought with Crumbs, **reset with the weekly Season** (D1). Robux rides: permanent, same 60 s respawn. |
| Robux rides (§6.4) | Each matches exactly one Crumb tier's stats (`matchesTier`) with a premium look; drives at `min(matchesTier, highest tier your Den Lv unlocks this Season)` so money never buys stats beyond your progress. Gumdrops buy ride **paints** only. |

**Balance (studs/s)**
| | Empty | Full saddlebag | vs Ostrich 34 (Gallop 40) |
|---|---|---|---|
| On foot | 18 | 12.6 (head-full) | caught |
| T0 Tortoise | 26 | 22.1 | Ranger catches up |
| T1 Duck | 30 | 25.5 | Ranger catches up |
| T2 Corgi | 32 | 27.2 | Ranger catches up |
| T3 Hare | 35 | 29.8 | empty escapes, full doesn't |
| T4 Goat | 36 | 30.6 | empty escapes, full doesn't |
| T5 Llama | 38 | 32.3 | empty escapes except Gallop |
A loaded ride never outruns the ostrich, so Rangers (and rival Bandits on fast rides) can always close in.

## 4. Progression & Economy Math

### 4.1 Currencies
| Name | Type | Earned by | Spent on |
|---|---|---|---|
| **Crumbs** | Soft, resets weekly. Pocket (carried) vs Banked (Loose + Safe) | City sells (Pocket); Hollow Market, Gadget Burrow, den income, kitchen, Ranger pay, raids (Banked) | Upgrades, rides, gadgets, crafting, Scanner, safes, charms, picks, traps, furniture |
| **Shiny Caps** | Seasonal token, permanent, **not sold** | Milestones, Snack Pass, Snack Book | Cap Shop cosmetics |
| **Gumdrops** | Premium, permanent; sold + earnable (≈450–550/mo free) | Daily, quests, milestones, Snack Pass, Snack Book, Ranger milestones, purchases | Power Levels (looks + PvE), cosmetics, species, ride paints, gadget/power skins, cosmetic furniture, Snack Rush, pass skips |
| **Paw XP** | Permanent, **not sold** | Every heist, catch, quest, Snack Pass | Power and Ranger Badge upgrades |

### 4.2 Snack tiers + new items
| Tier | Color | Base value | Weight |
|---|---|---|---|
| Common | Gray | 10 | 1 |
| Rare | Blue | 45 | 2 |
| Epic | Purple + beam | 200 | 4 |
| Legendary / Golden | Gold + beam | 1,000 | 8 |
| Ingredient C/R/E | Leaf badge | 8 / 35 / 150 | 1 / 2 / 3 |
| Kitchen treat | Pink rim | §5.5 | 2 / 3 / 5 |
| Snack Crate T1/T2/T3 | Wood/blue/gold bands | Σ contents (≈ 130/320/700) | 6 |
| Gadget (carried before banking) | Rarity color | §2.7 buy-back | 0 |

### 4.3 Upgrade cost curves (unchanged)
`BagCost(n) = 100 × 1.6^(n−1)` (max 25). `DenCost(n) = 250 × 1.75^(n−1)` (max 12).

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Bag | 100 | 160 | 260 | 410 | 660 | 1,050 | 1,680 | 2,680 | 4,290 | 6,870 |
| Den | 250 | 440 | 770 | 1,340 | 2,340 | 4,100 | 7,180 | 12,570 | 21,990 | 38,480 |

| Den Level gives | Formula |
|---|---|
| Shelf slots (placed shelves × 3 slots) | `4 + 2 × DenLv` (cap 20, +6 Basement) |
| Income multiplier | `1 + 0.1 × DenLv` |
| Trap cap | `2 + floor(DenLv / 2)` (cap 8) |
| Oven cap | Lv2: 1, Lv5: 2, Lv9: 3 (+1 Basement) |
| Safe cap | Lv3: 1, Lv6: 2, Lv9: 3 |
| Stash cap | Lv4: 2, Lv8: 3 |
| Build item cap | `60 + 10 × DenLv` (cap 200; Basement +40) |
| Unlocks | Lv2 Candy Co., Duck; Lv3 raidable, Green Charm, Cookie Tin; Lv4 Food Trucks, Corgi, Rare gadgets; Lv5 Purple Charm; Lv6 Hare, Pantry Safe; Lv8 Hibernate, Goat, Gold Charm; Lv9 Vault Box; Lv10 Llama |

### 4.4 Den income (unchanged)
Online `Income/s = Σ(displayed Value) × 0.0004 × (1 + 0.1 × DenLv) × M_stars × Power × DenMult`. Offline 25%, cap 8 h, into the Crumb Jar (Autopilot pass skips the tap). **Crumb Jar contents are never raidable.**

### 4.5 Hibernate (unchanged)
Den Lv ≥ 8 and Banked ≥ `H(n) = 40,000 × 2.5^n`. Resets Crumbs (to 150), Bag, Den, displayed snacks (→ Pantry). **Rides, gadgets, safes, charms and furniture survive Hibernate** (they reset weekly). +1 Snooze Star, 25 Shiny Caps. `M_stars = 1 + 0.2 × min(S,10) + 0.1 × max(S−10,0)` (sells, den income, kitchen; never combat or chase).

### 4.6 Pacing targets
Re-run the sim before lock: v0.4 losses = arrests + Bandit KOs + raids. Targets: an average loaded run ends in arrest or KO 12–18% of the time; median loss ≤ 20% of grabbed value per hour; Heat ×1.25 average offsets it.
| Target | Value |
|---|---|
| First payout | ≤ 90 s (≈ 70 s) |
| First upgrade | ≤ 5 min (≈ 115 s) |
| Day 1 | Den Lv 3, Bag Lv 5, Candy Co., Duck Scooter, first gadget, first oven batch, Ranger tried once |
| Day 7 | First Hibernate |
| Day 28 | 4–6 Snooze Stars, one Snack Book page, Snack Pass 40, decorated den, a Rare+ gadget crafted, crew clear of the newest location |
| Session | 18–25 min, ≥ 2/day; < 10% leave before 180 s |
| Retention | D1 ≥ 25%, D7 ≥ 8%, D28 ≥ 3% |

### 4.7 Ranger pay
| Part | Formula |
|---|---|
| Salary/min (On Patrol, not Coffee Break) | `max(40 × (1 + 0.1 × DenLv), MedianCritterRate) × (1 + 0.05 × RangerRank)` |
| MedianCritterRate | Server median of critters' rolling 10-min unboosted sell income/min |
| **Bounty** (per Bandit, live) | `B = min((25 + 0.5 × (CarriedValue + 0.5 × PocketCrumbs) + 0.1 × GrabbedThisTrip) × HeatBountyMult, 2,000)`; `GrabbedThisTrip` = value grabbed since bandana-up |
| Net arrest | `B × min(1 + 0.1 × Streak, 1.5)` |
| KO by Ranger | `0.6 × B × min(1 + 0.1 × Streak, 1.5)` + 20% Return bonus on returned pickups |
| Patrol beacon | +15 |
All Ranger pay is banked and minted (not taken from the Bandit beyond the loss rule). Telemetry alarm if Ranger crumbs/hour < critter median for 2 days.

### 4.8 Weekly Season (Mon 17:00 UTC, 7 days)
| Resets weekly | Permanent |
|---|---|
| Crumbs (Pocket, Loose, Safe); start = Leftovers `min(5% of last Season's earned, 10,000)` | Snooze Stars, Shiny Caps, Gumdrops, Paw XP, Power Levels |
| Bag Lv, Den Lv, displayed snacks, Pantry, Jar, kitchen batches | Snack Book, cosmetics, species, ride paints, gadget/power skins |
| **Crumb ride tiers** (D1) | Starter ride, **Robux rides** |
| **Gadgets**, Scanner, Nibble Picks, Wiggle Whisk | Trap blueprints, Ranger Rank |
| **Safes, Lock Charms, ovens, traps, shelves** (positions kept as one-tap ghost blueprints) | **Furniture & decor** layout and ownership (D3) |
| Hibernate count, weekly boards, Heat, carry block | Passes, Snack Pass progress |
Season end: milestone Shiny Caps (10k/25k/50k earned), top-100 badge. Snooze Stars stay the soft prestige (no "sentence" mechanic).

### 4.9 Critter Power Levels (PvE + looks; Q12 = A)
| Upgrade | Paw XP | Gumdrops | Cumulative Gumdrops | Unlock at new level |
|---|---|---|---|---|
| 1→2 | 20 | 20 | 20 | |
| 2→3 | 30 | 35 | 55 | |
| 3→4 | 50 | 75 | 130 | Blue power glow |
| 4→5 | 80 | 140 | 270 | Trick emote |
| 5→6 | 130 | 290 | 560 | |
| 6→7 | 210 | 480 | 1,040 | Purple power glow, species trail |
| 7→8 | 340 | 800 | 1,840 | |
| 8→9 | 550 | 1,250 | 3,090 | Signature outfit |
| 9→10 | 890 | 1,875 | 4,965 | Gold power glow |
| 10→11 | 1,440 | 2,800 | 7,765 | Gold name plate + Star Perk |
| **Total** | **3,740** | **7,765** | | |
(XP shown ×10 in-game.) Effects: +4% sell value and +3% den/kitchen income per level above 1 for the active species (max +40% / +30%); Star Perk: first snack sold per run +25%. In combat Power Level changes **only** the glow color of Paw Swipe, Charge Dash and Energy Bolt. Never Health, damage, cooldowns, speed, carry, Net/Bubble, raid timers, Pen or loss rules. Paw XP and Gumdrop sources unchanged from v0.3 (dailies, weeklies, milestones, Snack Pass, Snack Book, Ranger milestones; VIP 15/day, Den Club 25/day). Ranger Badge 1–11: same costs, +3% Ranger pay per level.

## 5. Dens, Raids & Defense (core PvP pillar of The Hollow)

### 5.1 Den states (Q9 final)
| State | Meaning | What raiders can take |
|---|---|---|
| **Home** | Owner in this Hollow server | Shelf snacks (not Safe Shelves), Loose Crumbs, Stashes, **and Safes** (timed crack, owner + crew alerted) |
| **Away** | Owner online elsewhere (Crumbton or another Hollow) | Shelf snacks, Loose Crumbs, Stashes. **Safes can't be cracked** (D4: owner is online but not present; treated like offline for safes) |
| **Snoozing** | Owner offline | Shelf snacks, Loose Crumbs, Stashes. **Safes untouchable.** |
Never raidable: Safe Shelves (2 best displayed snacks), Crumb Jar, oven contents, each Safe's protected share. Away/Snoozing dens are loaded into free plots of Hollow servers as "Snoozing" dens (Zzz sign) through a den lease; when the owner arrives at any Hollow server the lease is released within 5 s and the den moves with them. Outcomes on Away/Snoozing dens go to a raid ledger the owner's profile applies exactly once.

### 5.2 Raid flow
| Step | Rule |
|---|---|
| Eligibility | Den Lv ≥ 3; not own or crew den; den raid cooldown clear (**10 min after each successful raid**) and < **3 successful raids in the last hour**; raider in Snack Bandit mode inside `BurrowRing`; raider not under Newbie Glow and target owner past their first 3 sessions. Rangers have no role in The Hollow. |
| 1. Door | The den house's `DenDoor` needs **Nibble Picks**: `1 + Green(1) + Purple(2) + Gold(3)` for installed Lock Charms (max 7). Each pick = one Nibble Lock round (≈ 3 s), uses 1 pick. Owner + crew alerted at the first jiggle (cross-server toast if Away/Snoozing-online-elsewhere). Door opens 25 s for the raider and their crew. |
| 2. One haul per raid | **Shelf snack** (2 s hold) · **Crumb Sack** from Loose Crumbs (2 s; 10% of Loose, min 50, max 3,000) · **Stash** (3 s) · **crack a Safe** (Home only, §5.3) |
| 3. Deliver | Carry it to your own plot volume. Heat +10. Owner/crew **Boop** (tap within 6 studs) returns it instantly; **Home Defense**: inside the plot, owner + crew and the raider can hit each other with powers/gadgets. A KO'd raider drops the item (it returns to the owner's den) and respawns at their own den door. A KO'd defender respawns at their den door with 10 s protection (no damage within 12 studs of the door). Traps fire on raiders. Delivered = successful raid (cooldown starts, ledger written). |
| Anti-abuse | One raided item carried at a time; 30 s raid lockout after being Booped or KO'd; den teleport-in refused (path check); Build Mode locked during a raid on that den. |

### 5.3 Safes, Lock Charms, Stashes
| Safe (Crumbs, Season) | Price | Den Lv | Crumb capacity | Item slots | Protected share | Raid cap per crack | Crack time |
|---|---|---|---|---|---|---|---|
| **Cookie Tin** | 600 | 3 | 5,000 | 2 | 50% crumbs, 1 item | 1,500 | 20 s |
| **Pantry Safe** | 6,000 | 6 | 30,000 | 4 | 70%, 3 items | 5,000 | 45 s |
| **Vault Box** | 40,000 | 9 | 150,000 | 8 | 85%, 6 items | 12,000 | 90 s |
- **Wiggle Whisk** (Gadget Burrow, 1,500 crumbs, reusable, Season): a whirring whisk that "un-sticks" a safe. Only on Home dens. Raider stays within 4 studs; owner + crew get an immediate alert with a big timer; a Boop, any damage taken, a trap hit or moving away interrupts and resets it.
- Cracked safe gives `min(unprotected crumbs, raid cap)` as a Crumb Sack + 1 random unprotected item.
- **Lock Charms** (one each on the den door, Season): **Green** 500 (Den 3), **Purple** 2,500 (Den 5), **Gold** 10,000 (Den 8). Each adds door picks (+1/+2/+3) and safe crack time (+10/+20/+30 s).
- **Stashes** (Build Mode items disguised as Flowerpot, Loose Floorboard, Teapot, Cushion): 1 snack or up to 1,000 crumbs each. Seen only with a Snack Scanner (20 studs) or by guessing (3 s search per tap).
- **Nibble Picks**: 120 crumbs each, carry max 10, Season.

### 5.4 Build Mode (Q11 final)
| Item | Rule |
|---|---|
| Launch scope | Furniture, decor and functional items (shelves, ovens, safes, traps, stashes) on a grid inside a **fixed den house** (2 rooms + front door `DenDoor`) and its yard. Full walls/floors/doors/windows/rooms come in the **first big update** (§9); the save format already supports them. |
| Grid | 1-stud grid, 45° rotation steps (`r` 0–7), heights snap to floor or "Surface" items. |
| Items | **Functional** (Crumbs, Den Lv caps); **Furniture/Decor** (Crumbs, or Gumdrops for cosmetic-only premium sets). Nothing sold for Robux/Gumdrops changes raid/defense numbers. |
| Actions | Place, move, rotate, store, sell back: 50% Crumbs only in the Season the item was bought, 0 after; Gumdrop items can be stored, never sold. |
| Limits | Item cap `60 + 10 × DenLv` (max 200, +40 Basement); 3,000 "cozy points" performance budget; layout ≤ 12 KB serialized. |
| Validation (server) | Owner only, own plot, Civilian, no raid on this den in progress or alerted in the last 30 s; item owned; inside `BuildVolume`; rotated footprint doesn't overlap same-layer items; `DoorPath` clear; Safes need 3 studs of clear front; functional caps; ≤ 5 build ops/s. |
| Save | `permanent.denLayout` (all placements) + `permanent.furniture` (owned furniture) + `season.denGear` (owned functional items). After a reset, unowned functional placements show as ghosts for one-tap re-buy. |

### 5.5 Snack Kitchen (kid-safe baking)
| Rule | Value |
|---|---|
| Station | Oven (functional, 1,000 crumbs, cap §4.3) |
| Recipe | 3 same-tier ingredients → 1 treat. Common → Berry Muffin Tray / Butter Cookie Tin / Flour Pretzel Twist; Rare → Cocoa Swirl Cake / Honey Bun Tower; Epic → Vanilla Star Gateau |
| Time | **30 real minutes**, offline too |
| Value | `round5(2.5 × Σ input value × (1 + 0.05 × DenLv))` → Common ≥ 60, Rare ≥ 262, Epic ≥ 1,125 |
| Safety | Baking/finished treats in an oven are **never raidable**; collect → Pantry |
| Notification | Opt-in experience notification "Your muffins are ready!" |
| Skips | None sold (D5) |

### 5.6 Traps (numbers unchanged; placed in Build Mode)
| Trap | Effect on raider | Unlock | Re-arm |
|---|---|---|---|
| Alarm Squeaker | Squeak, owner/crew ping, raider outlined 8 s | 150 | 15 s |
| Banana Peel | Slide 1.5 s, drops the raid item, interrupts whisking | 300 | 20 s |
| Sticky Honey | −60% speed 3 s | 800 | 20 s |
| Sprinkler | 10-stud push-back, −30% speed 4 s | 2,000 | 30 s |
Door Lock (owner tap, 60 s, cd 3 min) stays; the old post-raid auto-lock is replaced by the 10-min den cooldown. Traps deal no damage.

## 6. Monetization Mapping
Prices from `MarketplaceService` at runtime; R$ values are list targets. **Never sold (Robux or Gumdrops):** Health, damage, cooldowns, gadgets or rarity, powers, Heat changes, keys, Nibble Picks, Wiggle Whisk, Scanner charges, Lock Charms, Safes, functional build items, raid/crack time, ride stats beyond Crumb tiers, kitchen skips.

### 6.1 Gumdrops (unchanged)
| Pack | R$ | Gumdrops | Label |
|---|---|---|---|
| Handful | 75 | 250 | |
| Pouch | 150 | 550 | |
| Basket | 400 | 1,600 | MOST POPULAR |
| Crate | 800 | 3,500 | |
| Wagon | 1,700 | 8,000 | BEST VALUE |
| Treasure Trove | 4,500 | 23,000 | |
| **Starter Snack Sack** (once, after first heist) | 149 | 1,000 + Picnic outfit + Picnic ride paint | |
Gumdrops buy: cosmetics, species, ride paints, **gadget skins and power-VFX skins (same stats)**, cosmetic furniture, trap/safe skins, Snack Rush, pass skips, Power Levels (looks + PvE), Crumb Boost (`gumdrops × 6 × (1 + 0.5 × DenLv)` → Loose Crumbs, "Crumbs reset Monday").

### 6.2 Tiered multiplier passes (unchanged)
| Ladder | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| Crumb Multiplier | 2x: 149 | 4x: 349 | 8x: 799 | 16x: 1,699 |
| Den Income Multiplier | 2x: 129 | 4x: 299 | 8x: 699 | |
| Bottomless Backpack (slower when full) | +50%: 199 | +100%: 449 | +200%: 999 | |
Ranger salary, median and leaderboards use unboosted crumbs. Multipliers never touch Health, damage, speed, ranges, cooldowns, Pen, loss rules, Heat or raid numbers. (Review flag: with full loss on arrest/KO, Backpack only raises per-run stakes; watch in playtests.)

### 6.3 Other passes and products
| Item | Type | R$ |
|---|---|---|
| Golden Whisker Club VIP (+10% sell, lounge, tag, 15 Gumdrops/day) | Pass | 349 |
| Burrow Basement (+6 shelf slots, +1 oven, +40 build items) | Pass | 199 |
| Crumb Jar Autopilot | Pass | 249 |
| Zoomies Paint Pack (6 ride paints for every tier, no stats) | Pass | 399 |
| Gadget Skin Bundles (e.g. Rainbow Slingshot, Cloud Bat; same stats) | Dev products | 99–199 |
| Snack Pass premium | Pass/sub | 499 |
| Snack Rush (+50% spawns, +50% Ranger salary) | Dev product / Gumdrops | 199 / 499 |
| [GIFT] copies of every pass, ride and pack | Dev products | same |
| Den Club | Subscription | $4.99 / 449 |
| "Double this haul" (Hollow Market only); Plus prompt at Crew Server menu | Ads/Plus | free |

### 6.4 Robux rides (Q8 = C): premium look, stats exactly equal to one Crumb tier
| Key | Ride | `matchesTier` | Pass id | R$ target |
|---|---|---|---|---|
| `Ride_CometKoiCruiser` | Comet Koi Cruiser | 1 | 0 | 149 |
| `Ride_DiscoDachshundLimo` | Disco Dachshund Limo | 2 | 0 | 249 |
| `Ride_ThunderPonyChariot` | Thunder Pony Chariot | 3 | 0 | 349 |
| `Ride_AuroraNarwhalSled` | Aurora Narwhal Sled (wheeled) | 4 | 0 | 449 |
| `Ride_StardustAlpacaCoach` | Stardust Alpaca Coach | 5 | 0 | 599 |
Permanent, never lost, 60 s respawn; stats capped per §3.8; `Gift_` product each; no prompts while Bandit, Bubbled, KO'd, InPen, Hidden or Traveling.

Shop presentation unchanged: bonus % and ribbons OK, no fake timers, neutral copy.

## 7. Co-play & Social Without Chat
| Feature | Rule |
|---|---|
| Crews | Up to 4, shared ring color, travel together on Trolley and tunnels |
| Crew sell bonus | +10% per crewmate within 60 studs at the tunnel/cart (max +30%) |
| Crew tools | Pop bubbles, Hand-Off snacks/keys (0.5 s), shared waypoint, shared Scanner reveal, Golden assist (10% minted); crewmates can't damage each other |
| Crew raids & defense | Enter a door your crewmate picked; Home Defense in each other's dens; shared den alerts |
| Ping wheel (8) | Go here · Snacks! · Ranger! · Help! · Golden! · Follow me · Wait · Nice! |
| Emote wheel | 8 free; paid emotes cosmetic |
| Friend bonus | +10% sell per friend in the server (max +20%); invite reward 500 crumbs + Buddy Bandana |
| Crew servers | Free private servers (Plus) cover both places via reserved codes |
| Mixed roles | Ranger crewmates can't net or hit their own crew |
| Den visits | Civilians can stroll the Burrow Ring and "Like" a den (Cozy Heart, cosmetic) |

## 8. Naming Conventions & Asset/Tag Manifest
**Conventions (unchanged):** Tags/Attributes PascalCase; Remotes in `ReplicatedStorage/Remotes/`; client→server `Request*`, server→client `Notify*`/`*Changed`; server times; lower_snake ids (`ride_corgi_cart`, `gadget_foam_bat`, `safe_pantry`, `furn_rug_round`). Place kind in `ReplicatedStorage.ServerState.PlaceKind` (`City`/`Hollow`/`Assets`).

### 8.1 Tags & Attributes
| Tag | Place | On | Attributes |
|---|---|---|---|
| `HeistZone` | City | Model | ZoneId, Tier, State, NextStateAt, UnlockDenLevel, DisplayName, AlertUntil |
| `SnackSpawn` | City | Part | ZoneId, Odds, AllowGolden |
| `Pickup` (replaces `Snack`) | Both | Runtime model | Kind (Snack/Ingredient/Crate/Key/CrumbPouch/Gadget), ItemId, Tier, Value, Weight, IsGolden, Uid, CarrierUserId, ReservedForUserId, IsDropped, FromPlotIndex, DespawnAt, KeyColor, Crumbs, Rarity |
| `AlarmSlot` | City | Part (Squeak Pad) | ZoneId, Active |
| `NightLight` | City | Part | ZoneId, Active, SweepDeg, Period, Range |
| `PantryDoor` | City | Model | ZoneId, PantryId, KeyColor, OpenUntil, TapsNeeded |
| `KeySpawn` / `CrateSpawn` / `IngredientSpawn` / `GadgetSpawn` | City | Part | ZoneId + KeyColor / CrateTier / Odds / RarityOdds |
| `HideSpot` | City | Model | HideType, Occupied |
| `BurrowTunnel` / `TunnelLobby` | City | Trigger / Volume | TunnelId |
| `PlazaSafeZone` / `NoCombatZone` | City | Volume | none |
| `TrolleyStop` / `RespawnPoint` | City | Part | StopId / PointId |
| `SnackSwapCart` / `CartSpot` / `CrateDock` | City | Model / Part / Model | CartId, SpotId |
| `RideGarage` | City | Part | GarageId |
| `RangerHQ` | City | Model | QueueLength |
| `LostFoundPen` / `PenExit` / `PatrolBeacon` / `TutorialMarker` / `PracticePad` | City | as v0.3 | |
| `HollowSafeZone` / `BurrowRing` | Hollow | Volume | none |
| `TunnelArrival` | Hollow | Part | none |
| `TrolleyPad` | Hollow | Part | PadId, Mode |
| `HollowMarket` / `GadgetBurrow` / `GadgetBench` / `UpgradeBoard` | Hollow | Model | none |
| `DenPlot` | Hollow | Model | PlotIndex, District, OwnerUserId, DenLevel, DenState (Empty/Home/Away/Snoozing), RaidCooldownUntil, RaidsThisHour, RaidInProgress |
| `BuildVolume` / `DoorPath` | Hollow | Part | PlotIndex |
| `DenDoor` | Hollow | Model | PlotIndex, PicksNeeded, CharmGreen, CharmPurple, CharmGold, OpenUntil, OpenForCrewId |
| `PlacedItem` | Hollow | Runtime | PlotIndex, Pid, ItemId, Category |
| `ShelfSlot` | Hollow | Runtime part | PlotIndex, SlotIndex, IsSafeShelf, SnackId |
| `TrapSlot` | Hollow | Runtime | PlotIndex, Pid, TrapType, Armed |
| `Safe` | Hollow | Runtime | PlotIndex, Pid, SafeTier, CrackingByUserId, CrackEndsAt |
| `Stash` | Hollow | Runtime | PlotIndex, Pid (contents server-only) |
| `Oven` | Hollow | Runtime | PlotIndex, Pid, RecipeId, ReadyAt |
| `LoosePile` / `CrumbJar` | Hollow | Model | PlotIndex, SizeTier / StoredCrumbs |
| `RideDock` | Hollow | Part | PlotIndex |
| `Ride` | Both | Runtime model | RideId, OwnerUserId, SaddleWeight, SaddleCap, IsRobux |
| `Projectile` | Both | Runtime | Kind, OwnerUserId (visual only; server simulates) |
Removed: `HollowGate`, `SnackSwap`, `RangerStation`, fixed `ShelfSlot`/`TrapSlot`, `Snack`.

**Player Attributes:** Team (Civilian/Bandit/Ranger), Role (Critter/Ranger, kept for compatibility), CritterState (Free/Hidden/Bubbled/InPen/Immune/KO/Traveling/Safe), Health, MaxHealth, KOUntil, IFramesUntil, SpawnProtectedUntil, Heat, HeatPts, Bounty, PocketCrumbs, Crumbs (banked), Keys, Species, CarryWeight, CarryCapacity, CarryValue, GadgetId, GadgetRarity, RideId, RideReadyAt, ScannerTier, ScannerCharge, NibblePicks, CrewId, DenPlotIndex, SnoozeStars, RangerRank, CatchStreak, OnPatrol, NewbieUntil, PenUntil, ImmuneUntil, RevealedUntil, CoffeeBreak, RangerQueuePos, BuildMode, Gumdrops, PawXp, PowerLevel, RangerBadge.

### 8.2 Remotes
Full list and payloads in `docs/CONTRACTS.md (v2)`. New: `RequestToggleBandana`, `RequestAttack`, `RequestTravel`, `RequestTravelRespond`, `RequestNibble`, `RequestScan`, `RequestGadgetBuy`, `RequestGadgetSell`, `RequestGadgetCraft`, `RequestEquipGadget`, `RequestScannerTradeUp`, `RequestLoadSaddle`, `RequestBuyRide`, `RequestKitchenStart`, `RequestKitchenCollect`, `RequestOpenCrate`, `RequestBuildMode`, `RequestBuildPlace`, `RequestBuildMove`, `RequestBuildRemove`, `RequestBuyBuildItem`, `RequestSafeDeposit`, `RequestSafeWithdraw`, `RequestSafeCrack`, `RequestDoorPick`, `RequestInstallCharm`, `RequestPendingCarry`; `NotifyTravel`, `NotifyTravelInvite`, `NotifyNibble`, `NotifyScan`, `NotifyRaidAlert`, `NotifyKO`, `NotifyHit` (URE). Renamed: `RequestGrabSnack` → `RequestGrabPickup`, `RequestScurry` → dash via `RequestAttack{power="ChargeDash"}`. Changed: `RequestSellSnacks` (+venue), `RequestRide` (+rideId), `RequestRaidGrab` (shelf/pile/stash), `RequestNetSwing` (HP/Bubble rule).

### 8.3 DataStores / MemoryStores
| Store | Key | Holds |
|---|---|---|
| `PlayerData_v1` (schema 2) | `u_<UserId>` | + `carry`, `meta.travel`, `season.rides`, `season.gadgets`, `season.tools`, `season.denGear`, `season.kitchen`, `season.looseCrumbs`, `season.safes`, `permanent.denLayout`, `permanent.furniture`, `permanent.robuxRides`, `permanent.skins` |
| `DenRaidLedger_v1` | `d_<OwnerId>` | Raid outcomes on Away/Snoozing dens |
| `PrivateCodes_v1` | `p_<PrivateServerId>` | Reserved server codes per place |
| MemoryStore `CityServers_v1`, `HollowServers_v1` | JobId | Matchmaking heartbeat |
| MemoryStore `DenLease_v1` | OwnerId | Which Hollow server shows a den |
| MemoryStore `RaidableDens_v1` | OwnerId | Away/Snoozing dens eligible to load (score = den value) |
| Others | | v0.3 (`Receipts_v1`, `Gifts_v1`, `SeasonMeta_v1`, leaderboards) |

### 8.4 3D / VFX asset list (v0.3 list plus)
| Asset | Count | Tris each |
|---|---|---|
| Snack Bandana (4 species fits) | 5 | 300 |
| Rides: Tortoise, Duck Scooter, Corgi Cart, Hare Buggy, Goat Go-Kart, Llama Limo | 6 | 1,500–3,500 |
| Robux rides: Koi Cruiser, Dachshund Limo, Pony Chariot, Narwhal Sled, Alpaca Coach | 5 | 2,500–4,000 |
| Patrol Ostrich | 1 | 3,000 |
| Gadgets: Gumball Slingshot, Water Balloon Bag, Foam Bonk Bat, Jelly Blob Launcher, Bubble-Wrap Shield (+ rarity trims) | 5 | 300–800 |
| Projectiles: gumball, water balloon, jelly blob, energy bolt core | 4 | 50–200 |
| Power VFX (flipbooks/meshes per PLAYBOOK §5): paw-swipe arc, dash rune ring + streak, bolt wisp, hit star burst, KO dizzy-stars ring, spawn i-frame shimmer; 4 tier colors | 6 sets | n/a |
| Health bar billboard + KO dizzy stars | 2 | UI |
| Burrow Tunnel mouths ×3 + Tunnel Lobby | 4 | 3,000–6,000 |
| Town Trolley, Trolley pad, stop sign | 3 | 4,000 / 300 / 200 |
| Ride Garage, Crate Dock, Snack Swap cart, Ranger HQ, Hollow Market, Gadget Burrow + Bench | 7 | 2,000–8,000 |
| Night-Light lamp, Squeak Pad | 2 | 400 / 200 |
| Pantry doors (plain/green/purple/gold), Nibble Lock ring | 5 | 600 |
| Keys ×3, Crates ×3, Crumb Pouch, Pocket coin pile | 8 | 150–600 |
| Ingredients ×6, treats ×6, Oven | 13 | 200–1,500 |
| Snack Scanner ×3, Nibble Pick, Wiggle Whisk | 5 | 300–600 |
| Den house shell (2 rooms), DenDoor + 3 Lock Charms, Loose Crumbs pile ×3 | 7 | 6,000 / 800 / 300 |
| Safes: Cookie Tin, Pantry Safe, Vault Box | 3 | 500 / 1,200 / 2,500 |
| Stash disguises ×4 | 4 | 300 |
| Starter furniture set | 40 | 100–1,500 |
Budgets unchanged: ≤ 350k visible tris on mobile; dens, zones, tunnels Atomic; Plaza spawn Persistent; ≤ 40 particles per burst.

## 9. MVP Scope vs Later
| MVP | Later |
|---|---|
| 3 places, Trolley + 3 tunnels, matchmaking, crew parties | Cross-server crew finder |
| 3 zones, Squeak Pads, Night-Lights, Nibble Locks, keys, crates, ingredients | New locations (roadmap) |
| Civilian/Bandit/Ranger, Heat, combat (3 powers + 5 gadgets × 4 rarities), Pen, KO respawns | More gadgets (1 per location update) |
| Snack Swap carts, Crate Dock, Hollow Market, Gadget Burrow, Pocket/Banked Crumbs | Player-to-player trading (safety review) |
| 6 Crumb rides + Starter, 5 Robux rides, ostrich | More paints/rides |
| Raids, Lock Charms, Safes, Stashes, traps, Home Defense | Crew dens, den Likes leaderboard |
| Build Mode (furniture/decor/safes in a fixed house), 40 items | **Full walls/floors/doors/windows/rooms (first big update, L+2)** |
| Snack Kitchen (6 recipes) | Seasonal recipes |
| Monetization §6 MVP items | Snack Pass + Den Club at update 1 |

**Roadmap (after launch L):**
| Week | Update |
|---|---|
| L+2 | **Big Build Update:** full Bloxburg-style walls/floors/doors/windows/rooms; Big Wheel Cheese Works; Snack Pass ch.1; Den Club |
| L+4 | Pizza Pier (seagull-alarm hazard) |
| L+6 | Mega Mart Vault crew finale |
| L+8/9 | Frosty Freeze Ice-Cream Plant + "Midnight Picnic" event |
| L+11 | Farmers' Market Night + Snack Book expansion |

## 10. Acceptance Criteria (v0.4)
**Places & travel**
- [ ] Crumbton is the start place; Assets refuses joins; each place starts only its services from `PlaceKind`.
- [ ] Trolley teleports a 4-crew party to one city server ≥ 95% of 20 trials; failures retry 3× then return to the pad.
- [ ] Tunnel entry banks carried items, saddlebag, found gadgets and Pocket Crumbs **before** teleport (save confirmed); forced teleport failure → Tunnel Lobby with haul banked; no dupes in 50 kill-the-server trials.
- [ ] Forged `TeleportData` changes nothing.
- [ ] Hot disconnect = Bandit KO drop; calm disconnect restores carry at the nearest `RespawnPoint` within 5 min, never in The Hollow; shutdown banks 100%.
- [ ] No profile loaded by two servers at once over 100 rapid round trips. Private crew servers stay private in both places.

**Onboarding**
- [ ] First payout ≤ 90 s and home arrival ≤ 120 s (median of 20 mobile runs); tutorial can't be lost, caught or KO'd.
- [ ] Bag Lv1 bought ≤ 5 min. < 180 s bounce not worse than the v0.3 baseline test.

**Teams, Heat, combat**
- [ ] Civilians can't attack (no attack input bound, server rejects), can't be netted; KO'd Civilians respawn at a `RespawnPoint` with nothing lost.
- [ ] Carrying anything blocks pull-down; pull-up 0.75 s, pull-down 1.5 s, cd 5 s.
- [ ] Team matrix §2.6 enforced server-side (test every pair incl. crewmates, Newbie, i-frames, no-combat zones).
- [ ] Damage, ranges, cooldowns of powers and gadgets match §2.6–2.7 within ±0.05 s / ±0.5 stud; rarity scaling ≤ ×1.30; Power Level changes only glow color (same-input test at Power 1 vs 11).
- [ ] Hit validation: out-of-range, no-LOS, wrong-facing, on-cooldown and > 6/s attacks are rejected and logged.
- [ ] Bandit KO: all carried loot drops at the KO spot for 20 s, player teleports to their den as Civilian; Ranger KO: respawn at Ranger HQ with kit; 4 s i-frames, 10 s spawn protection.
- [ ] Net arrests only Bubbled or ≤ 40 HP Bandits; arrest = 15 s Pen, carried loot returned, full bounty; KO by Ranger pays 60% bounty.
- [ ] Heat gains/decay/multipliers per §2.5; radar cadence per level.
- [ ] Ranger cap 30%; Coffee Break at doors and tunnel mouths; Ranger crumbs/hour ≥ critter median in a 2-hour 20-player test.

**Heist depth, vendors, gadgets**
- [ ] Squeak Pads trip above 8 studs/s only; Night-Lights after 0.4 s in cone with LOS; both re-slot each restock.
- [ ] Nibble Lock server-timed (scripted out-of-window taps fail); taps 3/3/4/5; damage cancels.
- [ ] Locked pantries need matching key + Nibble; keys vanish on arrest/KO/leaving/restock.
- [ ] Scanner, carts, Crate Dock, Hollow Market, district bonus match §3.6–3.7.
- [ ] Gadget find odds, buy/sell/craft prices match §2.7; no Robux/Gumdrop path grants a gadget or rarity.

**Rides**
- [ ] Ride speeds, saddle caps, prices per §3.8; loaded rides never exceed 34.
- [ ] Arrest or KO while riding: saddlebag follows the loss rule, ride despawns, **ownership unchanged** (Crumb and Robux), respawn after exactly 60 s at RideDock/garage.
- [ ] Robux ride stats equal Crumb tier `matchesTier`, capped by the owner's Den-unlocked tier.
- [ ] Crumb ride ownership clears at Season rollover; Starter and Robux rides remain.

**Dens, raids, build, kitchen**
- [ ] Raids: Den Lv ≥ 3, Bandit, picks `1 + charms`, one haul per raid, 10-min cooldown, ≤ 3/hour; Safe Shelves, Jar, ovens never raidable.
- [ ] Offline/away dens are raidable for shelves, Loose Crumbs and Stashes only; **safes can't be cracked unless the owner is Home** (server test with owner offline, away, home).
- [ ] Crack times 20/45/90 s + charms; alert at start; Boop/damage/trap/moving away resets; protected share never taken; cap respected.
- [ ] Raid ledger applied exactly once; owner arrival releases the den lease within 5 s.
- [ ] Home Defense: only raider vs owner/crew inside the plot can hit; den-door respawn protection holds.
- [ ] Build Mode rejects out-of-bounds, overlap, unowned, over-cap, door-blocking and mid-raid edits; layout ≤ 12 KB round-trips identically.
- [ ] Ovens finish at 30 real minutes incl. offline; treat values per §5.5.

**Economy, persistence, monetization, tech**
- [ ] Costs, den income, Hibernate, weekly reset list (§4.8) exact; furniture survives reset; sell-back only in purchase Season.
- [ ] Save on leave, every 60 s, before every teleport, on shutdown; no dupes in two-server tests.
- [ ] Prices from MarketplaceService; idempotent receipts; no prompt while Bandit/Bubbled/KO/InPen/Hidden/Traveling; ads hidden for under-13s.
- [ ] Code list check: no sold item changes Health, damage, cooldown, speed beyond Crumb tiers, range, Pen, loss rules, Heat or raid numbers.
- [ ] Every action bound for touch, keyboard, gamepad (Bandana, Attack/hold Bolt, Dash, Gadget, Tiptoe, Scan, Load, Nibble tap, Build); touch ≥ 44 pt; attack/dash/gadget buttons clustered around Jump at 80% size.
- [ ] ≥ 30 FPS on a mid-range phone with 30 players fighting in Crumbton and 20 furnished dens in The Hollow; QA at TargetRadius 64; reduced-motion scales hit VFX.
- [ ] Maturity questionnaire comes out Mild (cartoon/fantasy violence, no blood, no realistic weapons; "KO" wording); no Rob Run names, items or art.

## 11. Director defaults (owner can veto; casual MCQs)
All owner questions Q6–Q12 are answered (log above). These smaller calls use the ⭐ option unless the owner says otherwise.

**D1. Crumb rides reset on Monday?** 🦙
- A ⭐ yes, like all Crumb stuff; Starter + Robux rides stay. Keeps seasons fresh and fair for new kids.
- B no, Crumb rides are forever
- C keep your best tier, lose the rest

**D2. Solo Heat start?** 🔥
- A ⭐ solo starts Heat 3, crews + newbies start 1. Nudges crews (co-play signal) without hurting new players.
- B everyone starts at 1
- C solo 2, crew 1

**D3. Furniture after the weekly reset?** 🛋️
- A ⭐ furniture + decor stay forever; safes/charms/ovens/traps reset as ghost blueprints. Kids keep what they built.
- B whole den resets
- C nothing resets

**D4. Owner online but in town: can their safes be cracked?** 🔐
- A ⭐ no, safes only crack when the owner is home in that Hollow. They can actually defend, so it feels fair.
- B yes, alert them in town so they can rush home
- C yes, but crack time ×2

**D5. Paid oven speed-ups?** 🧁
- A ⭐ none. Real timers bring kids back for more play days and keep it fair.
- B Gumdrop skip
- C one free skip a day from a rewarded ad

## 12. NPC AI: AI players ("bots") (owner decision 2026-12-06)
Goal: solo testing and a lively, progression-friendly city when few players are online. Bots are **not** a separate rule set: they send the same intents as a client (CONTRACTS §8d `RemoteGuard.actAs`), so every rule (team matrix, cooldowns, ranges, Heat, Pen, raid caps, safes only while the owner is online) applies to them unchanged.

| Item | Rule |
|---|---|
| Who | Up to `Npc.MaxBots` = 10 bots. Auto-fill tops the city up to `AutoFillTarget` = 6 actors (real players + bots) and removes a bot (never while carrying, queued or traveling) as players join. Studio-only: workspace attribute `DevBots` adds extra mixed bots; DevHook spawns Fighter / Chaser / Raider test bots aimed at you. Never on live servers. |
| Identity | Cute generated critter names ("Mochi Nibbles"), random species colors, a **BOT** pill on the overhead tag and on the Players/Bots board. Bots never chat, never buy, never save (in-memory profile only). |
| Roles | Bandit (most), Ranger (respecting the 30 % cap and the HQ queue, counted like players), Civilian townsfolk (wander, then pull up the bandana after 30-90 s). |
| Passive toward players (owner 2026-12-06) | **Bots never start anything against a real player**: no unprovoked attacks, robbing carriers, chases, Bubbles, Nets or den raids on real players. A real player who hits a bot gets hit back by that bot only, for 15 s after their last hit (`Npc.RetaliateSeconds`), softly: Paw Swipe + Energy Bolt only (no gadget, no Charge Dash), 22° aim cone, no leading, +1.4 s between attacks (`Npc.Retaliate*`); a Ranger bot hitting back never Bubbles or Nets. A dropped pickup whose last carrier was a real player (or unknown) is left alone for 8 s (`Npc.DropGraceSeconds`). City bots (Bandit / Civilian) walk 45 studs away from a real player with Heat >= 4 within 35 studs (carrying: go sell / bank instead). Bot-vs-bot fights, robs, chases, nets and raids are unchanged. Studio test hooks `devSpawn` Fighter / Chaser / Raider still target the dev who spawned them. Master switch `Npc.PassiveToPlayers`. |
| Bandit loop | Walk to an open zone it has unlocked -> bandana up outside no-combat zones -> grab snacks to its skill's bag fill -> sell at the nearest Snack Swap cart -> Burrow Tunnel banks Pocket Crumbs -> in The Hollow (AllInOne: same map) upgrade Bag/Den with banked Crumbs, maybe raid **another bot's** den (door picks, Crumb Sack / shelf snack, deliver to own plot) or stroll den <-> hub along the trails -> Trolley back as Civilian. Flees or hides from a Ranger while carrying; robs **bot** carriers; fights back when hit (see the row above). |
| Ranger loop | Enlist at Ranger HQ, patrol beacons + open zones; sees **bot** Bandits in a 140° cone up to 70 studs with LOS (14-stud "hearing"); **Hidden Bandits are unseen** unless revealed (Whistle); Heat 4-5 Bandits are known through fuzzy radar refreshes (10 s / 3 s). Chase -> Bubble -> bonk with powers to <= 40 HP -> Net -> Pen. Lost sight -> search the last spot, maybe Whistle, give up. Never acts in safe zones (the rules enforce it). Real players are never chased (passive rule). |
| Townsfolk | A Civilian bot that sees a grab within 40 studs shows a "!" bubble, adds +4 Heat to the grabber and sends the nearest free Ranger bot there: it chases a bot grabber; for a real grabber it only walks over to look. |
| Long trips (The Hollow) | The Hollow is ~2000 x 1900 studs with dens 340+ studs apart, joined to the hub by winding trails. The world builder places invisible anchored parts tagged `TrailNode` (`workspace.Interactables.Trails`, attributes `NodeId`, `Links`) every ~30 studs, at the hub and at each den gate. A bot whose goal is > 160 flat studs away (`Npc.TrailNavMin`) routes A* over the node graph (nearest node to the bot -> nearest node to the goal), walks node to node (reach 6 studs; stuck: hop, twice -> PathfindingService for 4 s, then re-route), then PathfindingService does the last stretch. Graph built lazily, rebuilt when the tag count changes; routes cached per node pair. Idle Hollow bots (no raid; 60 %, or when the map has no trolley) stroll 3 legs between den gates (trail dead ends) and the hub with short pauses. Hollow stay cap 240 s (`Npc.HollowMaxStay`). |
| Difficulty | Tier Easy / Normal / Hard (reaction, aim error, decision quality, aggression, Whistle chance, bag fill, raid chance) picked from the real players' average Den level + Power level; bot Den level = players' average -1/0/+1. Early servers (Bakery, Den 0-1) get Easy bots; Candy/Trucks players meet Normal/Hard. |
| Rewards (PvE) | KO a bot Bandit: its loot drops as usual + 25 Crumbs / 3 Paw XP. Outrun a chasing Ranger bot (it loses sight of you for 6 s while you carry): 40 Crumbs / 5 Paw XP. Full value for 3 rewards per rolling minute, then each halves (min 10 %). Paid to Banked; leaderboards record the unboosted value. |
| Cost | One central brain tick at 5 Hz with a per-tick budget, PathfindingService budget 4 computes/s server-wide + 20 s path cache + straight-line fallback; placeholder R15 rigs (owner swaps in real critter rigs later). Measured 2026-12-06: 7-9 bots, brain ~0.7 ms per tick, ~2.5 path computes/s, server heartbeat 60 Hz. |

### 12.1 Sight (VisionService, Config/Vision.luau; owner 2026-12-06)
| Item | Rule |
|---|---|
| Who sees | Bot Rangers (profile Ranger: 105° cone, 70 studs, 40° centre, 10-stud hearing) and townsfolk (Worker 90°/40 studs, Tenant 90°/32 studs). |
| Line of sight | Raycast from the eyes; collidable walls block, and so do HideSpot bushes/bins and parts tagged `VisionBlocker` even if non-collidable. Hidden critters are unseen unless revealed (Whistle), as before. |
| Notice | Only crimes fill the meter: a grab in Crumbton, attacking someone or a hold-up (last 3 s), or carrying stolen snacks with Heat. Centre fills in ~1.1 s (Ranger) close up; the cone edge is ~3x slower, far is ~2x slower; the meter drains when nothing is seen. Full = "!" (alert). Shown over the NPC: round cream badge with "?" filling gold, red "!" when alerted, blue when searching. |
| Chase | An alerted bot Ranger may chase, Bubble, bonk and Net that player to the Pen through the normal Ranger/Pen rules (BotService.canTargetRealPlayer = alerted). Everyone else stays passive (§12 passive rule). Bot Bandits are policed by the same sight. |
| Losing you | Out of sight 6 s -> "Searching" the last known spot for 8 s -> gives up (meter reset). The existing outrun reward still applies. |

### 12.2 AI townsfolk (CivilianService, Config/Civilians.luau)
| Item | Rule |
|---|---|
| Tenants | One per `HomeDoor` marker (max 8). Routine: home (inside, body parked, window `HomeLight` on) 18-40 s -> 2-4 stops (`Hangout` park / shop / corner markers, `CartSpot`s) 8-20 s each -> home. |
| Workers | Bakers, cashiers, shopkeepers, truck cooks at `WorkSpot` markers in zone_bakery / zone_candy / zone_trucks (max 6, 2 per zone); idle work beat 5-11 s at a station, then the next station of the same zone. |
| Calling the Rangers | After "!" the NPC stops, faces the spot and fills a 4 s call meter ("Calling the Rangers" bar). Done: +4 Heat, radar Alarm blip for Ranger players, the nearest free bot Ranger is sent to the last spot, "!" bubble, toast "<name> called the Rangers on you!". 20 s cooldown per NPC. |
| Not players | Townsfolk are not in the actor list: never attackable, never counted for the Ranger cap or auto-fill. |
| Budget | Caps above; 5 Hz round-robin (8 brains per tick); 2 path computes/s; NPCs with no real player within 260 studs stand still and don't look; bodies stream atomically; tenants at home are not simulated. Bodies come from `NpcBody.build(appearanceId)`: Blender bodies in `ServerStorage.NpcBodies.<appearanceId>` replace the placeholder rigs with no code change. |

### 12.3 Hold-up (HoldUpService, Config/HoldUp.luau; kid-safe)
| Item | Rule |
|---|---|
| Trigger | A Free Bandit in Crumbton holds the "Hold Up" action (H / gamepad R1 / touch button, shown only while facing a townsfolk within 20 studs) and aims the charged paw glow (no projectile, no damage). `HoldUp.Trigger = "gadget"` switches to a cartoon gadget (equipped gadget of `HoldUp.GadgetType`). |
| Effect | "Paws up!": the NPC raises its paws, freezes and faces you; its call meter drains and is blocked. Kept while within 24 studs and roughly facing it (max 30 s). On release / walking away, ~4 s later it may resume calling. |
| Limits | Workers and tenants only; Rangers (bot or player) ignore it. One holder per NPC. A hold-up counts as a crime for Rangers who see it. |

## 13. Sell Stations, Exit Points, Big Heists (owner feedback #2 C9 / C10 / C11, 2026-12-06; CONTRACTS §8k)

### 13.1 Sell Stations (C9)
| Item | Rule |
|---|---|
| Where | 7 stands in shop streets, the harbor and the park edge, each >= 90 studs from a heist zone so selling is a real run: Gate Plaza Stand, Westside Corner, Crumbcake Row, Clock Square, Harbor Front, Park Gate, Seaview Kiosk (`Config/SellStations.Stations`, placed by `tools/studio/PlaceSellStations.luau`). |
| Use | Bandits only. Walk up and hold "Sell snacks" (0.4 s) to sell everything sellable, or quick-move items from the Backpack panel. Buys snacks and crates (crates x1.3, crew bonus on snacks). Map pin + "SELL SNACKS" sign. |
| Old carts | SnackSwapCart / Crate Dock are parked for players (flag `LegacyCartsForPlayers`), kept for AI bots; carts next to a new stand stay as dressing. Never deleted. |

### 13.2 Exit Points (C10)
| Item | Rule |
|---|---|
| Only way to travel | For players, Exit Points replace Burrow Tunnels and the Hollow trolleys (both parked by flags in `Config/ExitPoints`; AI bots still use them). |
| Picker | Step into an exit ring: a small wood + gold panel lists destinations (den, Hollow Crossroads, Plaza, Downtown, Harbor, Park, South Lane, Ranger Station). Greyed rows say why ("Empty paws only", "Sell heist loot at a Sell Station first"...). For a Ranger every row first warns "Leaving ends your Ranger shift"; a second tap confirms. X closes it until you step out. |
| Rules | Leaving Crumbton for the Hollow banks your haul like the old tunnel (party = crewmates within the slide). Bandit city hops need empty paws and an empty Pocket. Any hop by a Ranger ends the Ranger shift (§2.2); Bandits can't pick the Ranger Station. 8 s cooldown between hops. |
| Exits | Crumbton: Hollow Gate (west), North Culvert, South Drainpipe, South Lane Stop, Harbor Front, Clock Square, Park Gate, Ranger Station. The Hollow: Hollow Crossroads (town trolley pad), Ranger Trolley, one "Den Lane" exit in front of each den plot. |

### 13.3 Big Heists (C11)
| Item | Rule |
|---|---|
| Schedule | Every 30 min (server-time slots), alternating themes. 2 min warning banner + countdown, then 8 min live. Map star pin, world star marker with distance; tap the banner to open the map. |
| Snack-o-Matic Drop | A big snack dispenser crate drops in the park meadow, Cinnamon Square or the South Lane lawn. A Bandit holds "Crack open" for 5 s next to it; it spills 8 big snack bags (300 Crumbs each, Epic). |
| Harbor Cargo Run | A sealed cargo crate appears on the pier, dock or east quay; one Bandit carries it (heavy, Legendary). Its value is the sum of the rolled sweets inside. |
| Cash in | Heist loot only pays at a Sell Station (or when banked by leaving town, if `BlockHeistLootExit` is turned off). Uncarried loot vanishes when the event ends. |
| Rangers | Live = alarm blip on the site for Rangers; cracking / grabbing adds Heat and a short blip on the Bandit. Banner text tells Rangers to guard the site. |
| Kid-safe | Snacks and Crumbs only; no cash, ATMs, vaults or weapons. |
| Dev | `game.ServerStorage.DevHook:Invoke("HeistEventService","devTriggerNow","SnackDrop",nil,10)` (or "Cargo"); `"devEnd"`; `"status"`. |
