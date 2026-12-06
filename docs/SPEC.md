---
name: SPEC — Critter Snack Heist (working title)
owner: game-director
status: v0.1 draft for owner review, 2026-12-05
reads-with: docs/PLAYBOOK.md (rules there win on conflict)
---

# Critter Snack Heist — Game Spec v0.3

**Alternative titles:** *Sneaky Snackers*, *Midnight Munch*, *Crumb Dash Critters*. (Owner to search Roblox/stores for conflicts before locking.)

**Owner decisions (2026-12-05):** players are fixed, customizable critter characters (not their own avatars); the Mega Mart Vault finale ships 6 weeks after launch; paid currency is Gumdrops (permanent) with value-ladder packs and tiered multiplier passes (§6).

## 1. Pitch & Pillars
Cartoon critters sneak into the cozy town of **Crumbton** after closing time, stack snacks on their heads, and waddle them back to **The Hollow**, where their den shows off every treat and earns crumbs while they're away. Other players volunteer as **Park Rangers** who chase with butterfly nets and bubble wands. Get caught and you sit in the Lost & Found Pen for 15 silly seconds. Short runs, a restock every 5 minutes, Golden Snacks the whole server races for, and a fresh season every week.

| Playbook pillar | How it shows up here |
|---|---|
| It only counts if you get it home | Snacks are only safe once you cross the **Hollow Gate**. Heavier stack = slower waddle. |
| Offline-earning base | Den shelves earn crumbs per displayed snack; offline den is fully shielded (Snooze Shield). |
| Short cycles | Each heist zone cycles every 5 min; a Golden Snack chance every 5 min, guaranteed every 15. Runs are 2–6 min. |
| Catchers earn as well | Ranger salary is topped up to the server's median critter rate, plus bounties. The Pen is 15 s, and you only drop 30% of your stack. |
| Weekly Season reset | Crumbs, den level, bag level and shelves reset weekly. Snooze Stars, Snack Book, cosmetics and passes are permanent. |
| Co-play built in | Crews of 4, crew sell bonus, bubble rescue, hand-offs, ping wheel, free crew servers for Plus. |
| First 90 seconds | A guided Bakery heist pays 150 crumbs at about 85 s. The first upgrade can be bought at about 100 s. |
| Update cadence | A new heist location every 2–3 weeks (section 9). |

Tone rules: no weapons, no masks, no "stealing from people". Snacks are "rescued leftovers" from closed shops. Rangers "return" snacks. Nobody gets hurt.

## 2. Roles

### 2.1 Critter (default)
| Item | Rule |
|---|---|
| Species | Raccoon, Possum, Squirrel, Hedgehog in MVP. Identical chase stats; each has its own Power Level (§4.9) and cosmetics. |
| Safe | Inside The Hollow (hub + Burrow Ring of dens). Rangers cannot act there. |
| Sneaking (catchable) | Inside any `HeistZone`, OR anywhere in town while carrying ≥1 snack. Shown by an orange outline and a footprint trail. |
| Abilities | **Scurry** dash (speed 26 for 0.6 s, cooldown 8 s); **Hide** in `HideSpot` (trash can or bush, max 6 s, cooldown 10 s, revealed by Whistle); **Pop** a bubbled crewmate (hold 1 s). |
| Caught | 15 s in the **Lost & Found Pen** (bouncy-castle cell with a goofy "lost" sign over your head). Drop ceil(30%) of carried snacks, picked at random, plus any Golden Snack always. Released through 1 of 3 random `PenExit`s with 5 s **Fresh Start** immunity. You keep the other 70% and still have to get them home. |
| Dropped snacks | Spill as pickups for 20 s. Any critter can grab them. A Ranger can tap **Return** for 20% of their value. |

### 2.2 Ranger
| Item | Rule |
|---|---|
| Sign-up | `RangerStation` in The Hollow. Free kit, no grind gate. |
| Cap | Rangers ≤ 30% of server (min 1). 20-player server = max 6. A queue shows your place. |
| Kit | **Butterfly Net** (8-stud melee, catches a Sneaking critter instantly, cooldown 1.2 s). **Bubble Wand** (40-stud projectile, bubbles a critter for 2.5 s; must then Net them; cooldown 6 s). **Whistle** (reveals Sneaking/hidden critters within 30 studs for 3 s, cooldown 20 s). **Sprint** (17 → 22 speed for 3 s, cooldown 6 s). |
| Keeps | Same wallet, same den (den keeps earning and stays shielded while you patrol), cosmetics, Snack Book. Ranger gear never takes up inventory. |
| Cannot | Grab snacks, raid dens, enter the Burrow Ring in uniform. |
| Pay | See §4.7. The goal is to earn ≥ the median critter. |
| Ranger Rank | XP from catches and patrols. Ranks 1–20 give badges, net/bubble colors and +5% pay per rank (pay only, never PvP stats). |

### 2.3 Swapping
- Swap at the Ranger Station (Ranger → Critter at the same desk). Takes a 3 s outfit animation. 60 s cooldown.
- You can't swap while carrying snacks or while Sneaking. This stops anyone using a swap to "launder" a chase.
- Auto-swap back to Critter on rejoin.

### 2.4 Anti-camping
| Problem | Counter |
|---|---|
| Rangers parked at a zone door | Each zone has ≥3 entrances. A Ranger within 25 studs of the same `SnackSpawn`/door for >20 s without a catch goes on **Coffee Break**: salary pauses and the HUD nudges "Go patrol!". Visiting different `PatrolBeacon`s pays +15 crumbs each (60 s per-beacon cooldown). |
| Same site all day | Zones run Open → Closing → Restocking (see §3.3). They're staggered so only 2 of 3 are open at once in MVP. |
| Predictable alarms | 3–5 **Squeak Alarms** move between `AlarmSlot`s every restock. Tripping one pings the critter on the Ranger map for 10 s. |
| Pen-exit camping | 3 random exits plus 5 s immunity. Rangers can't Net within 15 studs of a `PenExit`. |
| Newbie farming | **Newbie Glow** for a player's first 120 s and the tutorial heist: they can't be caught. |

## 3. Core Loop

### 3.1 First 90 seconds (tutorial heist, solo-instanced snacks in a live server)
| Time | Beat |
|---|---|
| 0–8 s | Spawn in The Hollow. One-tap species pick (random one preselected). Den plot auto-assigned. |
| 8–25 s | Follow glowing paw prints 120 studs to the back door of **Butterbun Bakery** (next to the Hollow Gate). |
| 25–45 s | Grab 6 personal glowing snacks (ProximityPrompt, 0.3 s hold): 5 Common + 1 Rare. Weight bar fills and the waddle slows. |
| 45–65 s | NPC Ranger "Bumble" (a badger) gives a slapstick chase and trips over a bin. The player can't be caught. |
| 65 s | Cross the Hollow Gate: "SAFE!" big-score moment (0.3 s slow-mo, confetti). |
| 70–85 s | **Snack Swap** stall is beside the gate. Sell 5 snacks = 95 + First Haul bonus 55 = **150 crumbs** (first payout). |
| 85–110 s | Arrow to the Upgrade board. Bag Lv1 costs 100. **First upgrade at about 100 s.** |
| 110–150 s | Put the Rare on a den shelf. Crumb Jar starts ticking. Non-blocking "Starter Pack: View Item" card. |

### 3.2 Repeating loop
| Step | Typical time |
|---|---|
| 1. Check HUD zone list (Open / Closing timers, Golden alert) | 5 s |
| 2. Travel to an open `HeistZone` (on foot or by Ride) | 20–45 s |
| 3. Grab snacks, dodge alarms and Rangers, Hide/Scurry | 45–120 s |
| 4. Extract: reach the Hollow Gate | 20–60 s |
| 5. Decide: **Sell** at Snack Swap (instant crumbs) or **Display** on a shelf (passive income) | 10 s |
| 6. Collect the Crumb Jar, buy upgrades and traps, Hibernate when ready | 15–30 s |
| **One run** | **2–6 min** |

### 3.3 Heist zones (MVP)
| Zone | Tier | Unlock | Snack odds (C/R/E/L) | Alarms |
|---|---|---|---|---|
| Butterbun Bakery | 1 | start | 80/18/2/0 | 3 |
| Sugarplum Corner Candy Co. | 2 | Den Lv 2 | 60/30/9/1 | 4 |
| Food Truck Alley | 3 | Den Lv 4 | 45/35/17/3 | 5 |

**Cycle per zone (5:00):** Open 3:30 → Closing 0:30 (lights flash, shutters drop, exits only) → Restocking 1:00 (closed, snacks respawn). Offsets: 0, 1:40, 3:20.

**Golden Snacks:** at every 5-minute server tick, 25% chance of one Golden (Legendary) at a random `SnackSpawn` with `AllowGolden=true` in an Open zone. Guaranteed if none in the last 15 min (server pity, never sold). A banner plus a beam pillar warns 10 s before it appears.

### 3.4 Carry weight & speed
| Term | Formula |
|---|---|
| Base capacity | `C_base = 6 + 2 × BagLv` (weight units) |
| Max capacity | `C_max = C_base × (1.5 if Bottomless Backpack else 1)` |
| Load | `f = CarryWeight / C_base` (0 to 1.5) |
| WalkSpeed | `18 × (1 − 0.30 × min(f,1) − 0.30 × max(f−1,0))` → empty 18, full 12.6, pass-full 9.9 |
| Ranger | 17 walk, 22 sprint. A loaded critter is catchable and an empty one can outrun. |

Snacks visibly stack on the critter's head. Over 10 items they merge into a sack mesh.

### 3.5 Extraction, den, selling
- **Extraction:** crossing a `HollowGate` trigger with snacks makes them Safe (they move to your Pantry, max 40 items).
- **Display:** move Pantry snacks to `ShelfSlot`s (see §4.4 for income).
- **Sell:** at `SnackSwap`, sell value = `Value × M_stars × (1 + crew bonus) × passes`. Sell all is one button.

## 4. Progression & Economy Math

### 4.1 Currencies
| Name | Type | Earned by | Spent on |
|---|---|---|---|
| **Crumbs** | Soft, resets weekly | Selling, den income, Ranger pay | Upgrades, traps, rides |
| **Shiny Caps** | Seasonal token, permanent, **not sold** | Weekly milestones, Snack Pass, Snack Book pages | Rotating cosmetic Cap Shop |
| **Gumdrops** | Premium, permanent. Sold in packs **and** earnable slowly (≈450–550/mo free) | Daily login, weekly quests, milestones, Snack Pass, Snack Book, Ranger milestones, purchases | Critter Power upgrades, cosmetics, species, Snack Rush, pass skips |
| **Paw XP** | Progress, permanent, **not sold**, plentiful | Every heist, catch, quest, Snack Pass | Critter Power and Ranger Badge upgrades (with Gumdrops) |

### 4.2 Snack tiers
| Tier | Color | Base value | Weight | Value per weight | MVP models |
|---|---|---|---|---|---|
| Common | Gray | 10 | 1 | 10 | 6 |
| Rare | Blue | 45 | 2 | 22.5 | 4 |
| Epic | Purple + beam | 200 | 4 | 50 | 3 |
| Legendary / Golden | Gold + beam | 1,000 | 8 | 125 | 3 |

### 4.3 Upgrade cost curves (rounded to 10)
`BagCost(n) = 100 × 1.6^(n−1)` (max Lv 25). `DenCost(n) = 250 × 1.75^(n−1)` (max Lv 12 in MVP).

| Level | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Bag | 100 | 160 | 260 | 410 | 660 | 1,050 | 1,680 | 2,680 | 4,290 | 6,870 |
| Den | 250 | 440 | 770 | 1,340 | 2,340 | 4,100 | 7,180 | 12,570 | 21,990 | 38,480 |

| Den Level gives | Formula |
|---|---|
| Shelves | `4 + 2 × DenLv` (cap 20, +6 with Burrow Basement) |
| Income multiplier | `1 + 0.1 × DenLv` |
| Trap slots | `2 + floor(DenLv / 2)` (cap 8) |
| Unlocks | Lv2 Candy Co., Lv3 raidable/Ride, Lv4 Food Trucks, Lv8 Hibernate |

### 4.4 Den income
- Online: `Income/s = Σ(shelf snack Value) × 0.0004 × (1 + 0.1 × DenLv) × M_stars`. Break-even against selling is about 42 min.
- Offline: 25% of the online rate, capped at 8 h. Paid into the Crumb Jar on next login.
- The Crumb Jar must be tapped to collect (Auto-Collect pass skips this).

### 4.5 Hibernate (prestige)
| Item | Rule |
|---|---|
| Requirement | Den Lv ≥ 8 and Crumbs ≥ `H(n) = 40,000 × 2.5^n`, where n = Hibernates this Season (40k, 100k, 250k, 625k…) |
| Resets | Crumbs (back to 150), Bag Lv, Den Lv, shelves (snacks go to Pantry, overflow auto-sold) |
| Reward | +1 **Snooze Star** (permanent) and 25 Shiny Caps |
| Multiplier | `M_stars = 1 + 0.2 × min(S,10) + 0.1 × max(S−10,0)`. Applies to sells and den income, never to Ranger catch power. |

### 4.6 Pacing targets (from spreadsheet sim: 35/30/30/25/30/45/45 min a day, 15% catch loss)
| Target | Value |
|---|---|
| First payout | ≤ 90 s (tutorial: about 85 s) |
| First upgrade | ≤ 5 min (tutorial: about 100 s) |
| **Day 1 goal** | Den Lv 3, Bag Lv 5, Candy Co. unlocked, first Rare/Epic on a shelf, Ranger tried once |
| **Day 7 goal** | First Hibernate (sim: day 6–7 for a new player, day 5 with 2 Stars) |
| **Day 28 goal** | 4–6 Snooze Stars, one full Snack Book page (all snacks from one zone), Snack Pass level 40, a crew clear of the newest location |
| Session | 18–25 min, ≥2 sessions/day; <10% of new users leave before 180 s |
| Retention goals | D1 ≥ 25%, D7 ≥ 8%, D28 ≥ 3% |

### 4.7 Ranger pay
| Part | Formula |
|---|---|
| Salary (per min, only while "On Patrol": moved ≥60 studs in last 30 s, not on Coffee Break) | `max(40 × (1 + 0.1 × DenLv), MedianCritterRate) × (1 + 0.05 × RangerRank)` |
| MedianCritterRate | Server median of critters' rolling 10-min heist sell income per minute, **unboosted** (passes, Rush and Stars excluded) |
| Catch bounty | `(25 + 0.5 × CarriedValue) × min(1 + 0.1 × Streak, 1.5)`. Streak resets after 3 min without a catch. |
| Return bonus | 20% of each dropped snack's value |
| Patrol beacon | +15 each |
| Check | Telemetry alarm if Ranger crumbs/hour < 1.0× critter median for 2 days. Tune the salary base. |

Crumbs from bounties are minted, not taken from the critter beyond the 30% drop.

### 4.8 Weekly Season (Mon 17:00 UTC → Mon 17:00 UTC, after US Sunday night)
| Resets weekly | Permanent |
|---|---|
| Crumbs (start balance = `min(5% of last Season's crumbs earned, 10,000)`, called "Leftovers") | Snooze Stars |
| Bag Lv, Den Lv, shelf snacks, Pantry | Snack Book (collection log), Shiny Caps |
| Hibernate count n (cost ladder restarts) | Cosmetics, emotes, species, ride skins |
| Weekly leaderboards (Crumbs, Catches, Golden finds) | Trap types unlocked, Ranger Rank |
| Placed traps (blueprints kept, free re-place) | Game passes, Snack Pass progress (28-day chapter) |

Season end: everyone gets Shiny Caps from personal milestones (10/25/50), not rank only. The top 100 get a cosmetic badge.

### 4.9 Critter Power Levels (owner direction 2026-12-05: plentiful XP, scarce Gumdrops, like Brawl Stars / Clash Royale)
Every currency is earnable in play; Gumdrops are just slow to earn, so buying them is the fast lane. Each species (Raccoon, Possum, Squirrel, Hedgehog; more later) has its own **Power Level 1–11**, permanent across Seasons. Upgrading needs **Paw XP** (one shared pool, earned generously) **and Gumdrops** (scarce). XP is designed to pile up ahead of Gumdrops, so players regularly see "Ready to upgrade: just need Gumdrops".

| Upgrade | Paw XP | Gumdrops | Cumulative Gumdrops | Unlock at new level |
|---|---|---|---|---|
| 1→2 | 20 | 20 | 20 | |
| 2→3 | 30 | 35 | 55 | |
| 3→4 | 50 | 75 | 130 | |
| 4→5 | 80 | 140 | 270 | Trick emote |
| 5→6 | 130 | 290 | 560 | |
| 6→7 | 210 | 480 | 1,040 | Species trail |
| 7→8 | 340 | 800 | 1,840 | |
| 8→9 | 550 | 1,250 | 3,090 | Signature outfit |
| 9→10 | 890 | 1,875 | 4,965 | |
| 10→11 | 1,440 | 2,800 | 7,765 | Gold name plate + Star Perk |
| **Total** | **3,740** | **7,765** | | |
(XP shown ×10 in-game for bigger numbers: 200 … 14,400.)

**What Power gives (PvE only):** +4% heist sell value and +3% den income per level above 1 while playing that species (max +40% / +30%). **Star Perk** at 11: first snack sold each heist pays +25%. Power never changes speed, carry, catch range, Pen time or drop %, and Ranger pay and leaderboards use unboosted crumbs, so Power is progress, not chase power. No Power effect touches drop odds (that would make Gumdrops paid luck).

**Paw XP sources (generous):** 20–60 per delivered heist (by haul value), 15 per catch as Ranger, 3 daily quests × 100, weekly quests 500, Snack Pass free track 2,000 per chapter, premium track +4,000. Active player ≈ 8,000–12,000 displayed XP a week, enough for several upgrades.

**Gumdrop sources (scarce), target ≈ 450–550 a month for an active free player:**
| Source | Amount |
|---|---|
| Daily login | 5 (150/mo) |
| Weekly quest set complete | 25 (100/mo) |
| Season milestones (Crumbs earned 10k/25k/50k) | 5/10/15 per week (≈120/mo) |
| Snack Pass free track | 150 per 28-day chapter |
| Snack Pass premium track | +600 per chapter (makes the 499 R$ pass worth it) |
| Snack Book page complete | 50 each, one time |
| Ranger Rank milestones | 25 each |
Free pace: level 7 on one critter in ~2 months, max (11) in ~14 months. A Wagon pack (1,700 R$, 8,000 Gumdrops) maxes one critter, which is the main spend driver alongside cosmetics.

**Ranger Badge levels 1–11:** same XP + Gumdrop cost table; each level adds +3% Ranger salary and bounty, cosmetic badge tiers at 5/9/11. Never affects catching.

**Paid-perk Gumdrop rates (rebalanced for scarcity):** VIP 15/day, Den Club 25/day.

## 5. Den Building & Defense
| Item | Rule |
|---|---|
| Plots | 20 `DenPlot`s around the Burrow Ring (one per player slot), assigned on join, rebuilt from save |
| Pieces | Burrow entrance, floor tiers (one per 4 Den Levels), shelves, Crumb Jar, Safe Shelf ×2, decor slots |
| Safe Shelves | The 2 highest-value shelves can never be raided. Kids never lose their best snack. |
| Raidable | Only dens of online owners with Den Lv ≥ 3 and no active shield |
| Raid rules | Raider (Critter only) takes 1 displayed snack at a time (2 s hold) and is "Sneaking" inside the Burrow Ring. Owner or crew **Boop** (tap within 6 studs) returns it. Delivering it to your own den keeps it. Max 3 snacks lost per den per hour. |
| Snooze Shield | Den is fully shielded whenever the owner is offline, plus 60 s grace on login |
| Door Lock | Owner can lock for 60 s (cooldown 3 min). Auto 3-min lock after any successful raid. |
| Rangers | Have no role in den raids. It's critter vs critter. |

| Trap (in `TrapSlot`) | Effect on raider | Cost | Re-arm |
|---|---|---|---|
| Alarm Squeaker | Loud squeak, owner/crew ping, raider outlined 8 s | 150 | 15 s |
| Banana Peel | Slapstick slide 1.5 s, drops the carried snack | 300 | 20 s |
| Sticky Honey | −60% speed for 3 s, honey-drip VFX | 800 | 20 s |
| Sprinkler | 10-stud push-back, −30% speed 4 s ("soggy") | 2,000 | 30 s |

## 6. Monetization Mapping (v0.2, owner direction 2026-12-05: sell currency with value packs, tiered multiplier passes, maximize revenue)
Prices come from `MarketplaceService` at runtime (Managed Pricing auto-tests and tunes them). The R$ values below are list targets.

### 6.1 Premium currency: Gumdrops (permanent, never reset)
Crumbs stay the weekly soft currency. **Gumdrops** are the paid currency and survive every Season reset, so a purchase never vanishes. Every Gumdrop source is also earnable in play, but slowly (≈450–550 a month for an active free player, see §4.9), so buying is the fast lane. Main Gumdrop sink: Critter Power upgrades (§4.9).

**Value ladder** (bonus grows with size so bigger packs are always the best per Robux; base rate 3.33 Gumdrops per R$):
| Pack | R$ | Gumdrops | Bonus vs base | Label |
|---|---|---|---|---|
| Handful | 75 | 250 | 0% | |
| Pouch | 150 | 550 | +10% | |
| Basket | 400 | 1,600 | +20% | MOST POPULAR |
| Crate | 800 | 3,500 | +31% | |
| Wagon | 1,700 | 8,000 | +41% | BEST VALUE |
| Treasure Trove | 4,500 | 23,000 | +53% | |
| First purchase only: **Starter Snack Sack** | 149 | 1,000 + Picnic outfit + skateboard paint | ~2x value | once per account, offered after first heist |

**What Gumdrops buy:** cosmetics (outfits, trails, emotes, net/bubble colors, den decor), critter species, trap skins, Snack Rush server boosts, Snack Pass level skips, Crumb Boosts (below), and gift wrapping. Crumb Boost = Gumdrops to Crumbs at a rate scaled to the buyer's Den Level (`crumbs = gumdrops × 6 × (1 + 0.5 × DenLv)`), with copy stating "Crumbs reset Monday".

### 6.2 Tiered multiplier passes (highest owned tier applies; tiers do not stack)
Each tier doubles the benefit for roughly 2.2x the price, so the top tier is the best value per multiplier step and owners of a lower tier have a clear next buy.
| Ladder | Tier 1 | Tier 2 | Tier 3 | Tier 4 |
|---|---|---|---|---|
| **Crumb Multiplier** (heist sells) | 2x: 149 | 4x: 349 | 8x: 799 | 16x: 1,699 |
| **Den Income Multiplier** (Crumb Jar) | 2x: 129 | 4x: 299 | 8x: 699 | |
| **Bottomless Backpack** (carry, slower when full) | +50%: 199 | +100%: 449 | +200%: 999 | |
| **Snack Book Luck** (rarer cosmetic *variants* only, odds shown) | not sold: paid luck counts as a paid random item; skip | | | |

Rules that keep it compliant and fair: Ranger salary and weekly leaderboards use **unboosted** crumbs (already the case in §4.7), so multipliers buy PvE speed, not rank or chase power. Multipliers never touch speed, net/bubble range, cooldowns, Pen time or drop %.

### 6.3 Other passes and products (unchanged from v0.1 unless noted)
| Item | Type | R$ |
|---|---|---|
| **Golden Whisker Club** VIP: name tag, Treetop Lounge, +10% sell crumbs, 15 Gumdrops daily | Pass | 349 |
| **Burrow Basement**: +1 den floor, +6 shelves, +6 ride/decor slots | Pass | 199 |
| **Crumb Jar Autopilot**: den income goes straight to wallet | Pass | 249 |
| **Zoomies Ride Pack** (cosmetic-equal rides) | Pass | 399 |
| **Snack Pass** premium (40 levels per 28-day chapter, finishable free; level skip 100 Gumdrops) | Pass/sub | 499 |
| **Snack Rush** server boost (+50% spawns, +50% Ranger salary, buyer thanked) | Dev product or 600 / 1,400 Gumdrops | 199 (10 min) / 499 (30 min) |
| **[GIFT]** copies of every pass and Gumdrop pack | Dev products | same |
| **Den Club** subscription: 25 Gumdrops daily + monthly outfit | Subscription | $4.99 or 449/mo |
| "Double this haul" rewarded ad; Plus prompt at Crew Server menu | Ads/Plus | free |

Shop presentation: pack tiles show bonus % and "MOST POPULAR"/"BEST VALUE" ribbons (allowed); no fake countdowns, no auto-popped prompts while Sneaking or bubbled, neutral button copy ("View", "Get").

## 7. Co-play & Social Without Chat
| Feature | Rule |
|---|---|
| Crews | Up to 4. Invite by tapping a player → "Invite to Crew". Crew is shown by a shared color ring and a name list. |
| Crew sell bonus | +10% per crewmate within 60 studs when you extract (max +30%) |
| Crew tools | Pop a bubbled crewmate; **Hand-Off** snacks (tap crewmate, 0.5 s); shared waypoint; crew Golden assist (everyone within 30 studs at extraction gets 10% of the Golden's value, minted) |
| Ping wheel (8) | Go here · Snacks! · Ranger! · Help! · Golden! · Follow me · Wait · Nice! (icons plus sound, no free text) |
| Emote wheel | 8 free emotes (wave, dance, cheer, sneak-tiptoe, belly flop, munch, bow, shrug). Paid emotes are cosmetic only. |
| Friend bonus | +10% sell value per Roblox friend in the server (max +20%). Invite reward: inviter and new friend each get 500 crumbs + Buddy Bandana on the friend's first session. |
| Crew servers | Free private servers (Plus perk). Prompt only on the private-server menu. |
| Mixed roles | A crew can contain Rangers and Critters. Ranger-crewmates can't catch their own crew (prevents farming). |

## 8. Naming Conventions & Asset/Tag Manifest

**Conventions:** Tags and Attributes in PascalCase. Remotes live in `ReplicatedStorage/Remotes/`. Client→server names start with `Request`, server→client names end in `Changed` or start with `Notify`. Time values are server `workspace:GetServerTimeNow()` seconds. Ids are lower_snake strings (`snack_cookie_choc`, `zone_bakery`). Unless noted, Attributes are server-written.

### 8.1 CollectionService tags & Attributes
| Tag | On | Attributes (type) |
|---|---|---|
| `HeistZone` | Model with volume part | ZoneId (string), Tier (number), State (string: Open/Closing/Restocking), NextStateAt (number), UnlockDenLevel (number), DisplayName (string) |
| `SnackSpawn` | Part | ZoneId (string), Odds (string "C80,R18,E2,L0"), AllowGolden (bool) |
| `Snack` | Runtime Model | SnackId (string), Tier (string), Value (number), Weight (number), IsGolden (bool), CarrierUserId (number, 0 = world), DespawnAt (number) |
| `AlarmSlot` | Part | ZoneId (string), Active (bool) |
| `HideSpot` | Model | HideType (string: Bin/Bush), Occupied (bool) |
| `HollowGate` | Trigger part | GateId (string) |
| `HollowSafeZone` | Volume part | none |
| `BurrowRing` | Volume part | none |
| `DenPlot` | Model | PlotIndex (number), OwnerUserId (number), DenLevel (number), ShieldUntil (number), ShieldReason (string: Offline/Grace/Lock/PostRaid) |
| `ShelfSlot` | Part | PlotIndex (number), SlotIndex (number), IsSafeShelf (bool), SnackId (string, "" = empty) |
| `TrapSlot` | Part | PlotIndex (number), SlotIndex (number), TrapType (string, "" = none), Armed (bool) |
| `CrumbJar` | Model | PlotIndex (number), StoredCrumbs (number) |
| `RangerStation` | Model | QueueLength (number) |
| `SnackSwap` | Model | none |
| `LostFoundPen` | Model | none |
| `PenExit` | Part | ExitIndex (number) |
| `PatrolBeacon` | Part | BeaconId (string) |
| `RideDock` | Part | PlotIndex (number) |
| `TutorialMarker` | Part | Step (number) |

**Player Attributes:** Role (string: Critter/Ranger), CritterState (string: Safe/Sneaking/Hidden/Bubbled/InPen/Immune), Species (string), CarryWeight (number), CarryCapacity (number), CarryValue (number), CrewId (string), DenPlotIndex (number), SnoozeStars (number), RangerRank (number), CatchStreak (number), OnPatrol (bool), NewbieUntil (number).

### 8.2 Remotes (payloads defined by lead-scripter)
| Name | Kind | Purpose |
|---|---|---|
| `RequestGrabSnack` | RE | Pick up a snack the player is next to |
| `RequestDropSnack` | RE | Drop a carried snack |
| `RequestSellSnacks` | RF | Sell Pantry snacks at Snack Swap |
| `RequestDisplaySnack` / `RequestRemoveDisplay` | RE | Put a snack on, or take it off, a shelf |
| `RequestCollectJar` | RE | Collect the Crumb Jar |
| `RequestUpgrade` | RF | Buy Bag or Den level |
| `RequestPlaceTrap` | RF | Buy or place a trap in a slot |
| `RequestDenLock` | RE | Owner Door Lock |
| `RequestRaidGrab` / `RequestBoop` | RE | Take a displayed snack / return a raided one |
| `RequestRoleSwap` | RF | Join or leave Rangers |
| `RequestNetSwing` / `RequestBubbleShot` / `RequestWhistle` / `RequestSprint` | RE | Ranger actions (server validates hits) |
| `RequestScurry` / `RequestHide` / `RequestPopBubble` / `RequestHandOff` | RE | Critter actions |
| `RequestReturnSnack` | RE | Ranger returns a dropped snack |
| `RequestPing` / `RequestEmote` | RE | Social wheels |
| `RequestCrewInvite` / `RequestCrewRespond` / `RequestCrewLeave` | RE | Crew management |
| `RequestHibernate` | RF | Prestige |
| `RequestRide` | RE | Spawn or dismount a ride |
| `RequestTutorialStep` | RE | Report tutorial progress |
| `RequestClaimReward` | RF | Snack Pass, season or daily claims |
| `RequestRewardedAd` | RF | Start the "Double this haul" ad flow |
| `GetPlayerSnapshot` | RF | Full state on join or reconnect |
| `GetShopCatalog` | RF | Product ids + MarketplaceService prices |
| `PlayerDataChanged` | RE | Server→client data deltas |
| `ZoneStateChanged` | RE | Zone state and timers |
| `NotifyGoldenSnack` | RE | Server-wide Golden warning and spawn |
| `NotifyCaught` / `NotifyPayout` / `NotifyToast` | RE | Feedback events |
| `PingBroadcast` / `EmoteBroadcast` | RE | Relay pings and emotes to crew or nearby players |
| `SnackRushChanged` / `SeasonChanged` | RE | Server boost and weekly season state |

### 8.3 DataStores
| Store | Key | Holds |
|---|---|---|
| `PlayerData_v1` | `u_<UserId>` | Session-locked profile: season block (crumbs, levels, shelves, pantry, traps, hibernates, seasonId) + permanent block (stars, caps, book, cosmetics, rank, pass progress, tutorialDone, settings) |
| `Receipts_v1` | `r_<PurchaseId>` | Idempotent ProcessReceipt record |
| `SeasonMeta_v1` | `current` | Season number, start/end times |
| OrderedDataStore `LB_Crumbs_S<n>` / `LB_Catches_S<n>` / `LB_Golden_S<n>` | `u_<UserId>` | Weekly boards |
| OrderedDataStore `LB_Stars_All` | `u_<UserId>` | All-time Snooze Stars |

### 8.4 MVP 3D asset list (stylized low-poly, 1 texture atlas per set, R15)
| Asset | Count | Tri budget each |
|---|---|---|
| Critter rigs (Raccoon, Possum, Squirrel, Hedgehog), R15-compatible | 4 | 4,000 |
| NPC Ranger "Bumble" badger (tutorial) | 1 | 4,000 |
| Ranger kit: hat, vest + badge, butterfly net, bubble wand, whistle | 5 | 400 / 600 / 500 / 300 / 100 |
| Bubble (sphere + rim), Pen bouncy cell | 2 | 300 / 3,000 |
| Common snacks (roll, donut, cookie, pretzel, gummy, corn dog) | 6 | 200 |
| Rare snacks (layer cake slice, candy apple, taco, cupcake tower) | 4 | 400 |
| Epic snacks (giant lollipop, cheese wheel, triple sundae) | 3 | 800 |
| Golden snacks (golden pie, golden cheese, golden mega-burger) | 3 | 1,200 |
| Head-stack sack (over 10 items) | 1 | 600 |
| Butterbun Bakery (shell + interior kit) | 1 | 12,000 |
| Sugarplum Corner Candy Co. | 1 | 12,000 |
| Food Truck Alley (4 trucks + alley kit) | 1 | 4 × 2,500 + 4,000 |
| Squeak Alarm, shutter door | 2 | 300 / 400 |
| Town kit: road/sidewalk tiles, lamp, fence, tree, house façade ×3, bench | 10 | 150–2,500 |
| Hide spots: trash bin, bush | 2 | 400 / 600 |
| Hollow hub: Hollow Gate arch, Snack Swap stall, Ranger Station, Treetop Lounge, Upgrade board | 5 | 3,000–8,000 |
| Den pieces: plot base, burrow entrance, floor tier, shelf, Safe Shelf, Crumb Jar, decor ×4 | 10 | 300–3,000 |
| Traps: Banana Peel, Sticky Honey, Sprinkler, Alarm Squeaker | 4 | 200 / 300 / 600 / 300 |
| Rides: Bottle-Cap Board (free) + Lid Racer, Teacup Kart, Pinecone Scooter (paid skins) | 4 | 800–1,500 |
| Patrol Beacon, Pen Exit sign, Tutorial paw print | 3 | 100–300 |

Scene budget: ≤ 350k tris visible on mobile at TargetRadius 1024. Zones and dens stream **Atomic**; the Hollow spawn is **Persistent**.

## 9. MVP Scope vs Later

| MVP (first public test, 6–8 weeks) | Later |
|---|---|
| 3 zones, The Hollow, Burrow Ring of 20 dens, town streets | Cheese factory, Mega Mart Vault finale, more locations |
| 4 species, Critter and Ranger roles, full kit | Ranger vehicles, Ranger gadgets (cosmetic variants only) |
| Tutorial, restocks, Golden Snacks, Pen | Live events (max 1 per update) |
| Bag/Den upgrades, Hibernate, weekly Season, leaderboards | Snack trading between players (needs safety review) |
| 4 traps, raids, shields | Den decorating editor |
| Crews, ping/emote wheels, friend bonus | Crew dens, crew leaderboards |
| Monetization items 1–7, 9–11, 13, 14 | Snack Pass (#8) and Den Club (#12) at update 1 |
| Snack Book (3 pages) | Achievements, titles |

**Roadmap (after launch L):**
| Week | Update |
|---|---|
| L+2 | **Big Wheel Cheese Works** (conveyor-belt heist) + Snack Pass chapter 1 + Den Club |
| L+4 | **Pizza Pier** (boardwalk, seagull-alarm hazard) |
| L+6 | **Mega Mart Vault** crew finale (4-player doors and switches, timed vault opens every 20 min) |
| L+8/9 | **Frosty Freeze Ice-Cream Plant** (slippery floors) + first live event "Midnight Picnic" |
| L+11 | **Farmers' Market Night** (moving stalls) + Snack Book expansion |

## 10. MVP Acceptance Criteria
**Onboarding**
- [ ] A new player sells their first snacks within 90 s of spawn (median of 20 test runs, mobile).
- [ ] Bag Lv1 can be bought within 5 min with no outside help. The tutorial can't be failed or caught.
- [ ] Starter Snack Sack offer appears only after the first heist, as a non-blocking card.

**Core loop**
- [ ] Each zone cycles Open 3:30 / Closing 0:30 / Restocking 1:00, with ≥2 zones open at all times.
- [ ] A Golden Snack spawns at most every 5 min and at least every 15 min, with a 10 s warning banner and beam to all players.
- [ ] WalkSpeed matches §3.4 within ±0.1 at f = 0, 0.5, 1, 1.5 (server-authoritative).
- [ ] Snacks become Safe only on crossing a `HollowGate`. Disconnecting while Sneaking drops carried snacks.

**Roles & fairness**
- [ ] Rangers can't act inside `HollowSafeZone`/`BurrowRing`. Critters there can't be caught.
- [ ] Catch → 15 s Pen, ceil(30%) drop + Golden, random exit, 5 s immunity. No Net within 15 studs of exits.
- [ ] Ranger cap of 30% is enforced. Role swap is blocked while carrying or Sneaking. 60 s cooldown.
- [ ] Coffee Break triggers after 20 s within 25 studs of one spot without a catch.
- [ ] In a 2-hour 12-player playtest, Ranger median crumbs/hour ≥ critter median.
- [ ] All grabs, sells, catches, upgrades and purchases are validated on the server. Exploit tests (speed, teleport, remote spam) fail safely.

**Economy & persistence**
- [ ] Bag/Den costs match the §4.3 table exactly. Den income matches the §4.4 formula. Offline income is capped at 8 h at 25%.
- [ ] Hibernate is available only at Den ≥ 8 and ≥ H(n). It resets and keeps exactly what §4.5 lists.
- [ ] Weekly reset at Mon 17:00 UTC clears only the §4.8 reset column. Leftovers formula is applied. Rejoining across a reset works.
- [ ] Data saves on leave, every 60 s and on shutdown. No dupes under a two-server session-lock test.

**Den**
- [ ] Offline dens and Den Lv < 3 dens can't be raided. Safe Shelves can't be raided. A den loses at most 3 snacks per hour.
- [ ] Each trap's effect and re-arm time match §5.

**Monetization**
- [ ] All prices read from MarketplaceService. No hard-coded R$ in UI.
- [ ] ProcessReceipt is idempotent (duplicate receipt test). Gift products grant to the target.
- [ ] No purchase prompt while Sneaking, Bubbled or InPen. Rewarded ads are hidden for under-13s and when unavailable.
- [ ] No sold item changes speed, range, cooldown, Pen time or drop % (checked against the code list).

**Social, UX, tech**
- [ ] Ping and emote wheels work with chat disabled. Crew of 4 can form, hand off and pop bubbles.
- [ ] Every action is bound for touch, keyboard and gamepad (Input Action System, 3 contexts). Touch targets ≥ 44 pt. Thumb zones are clear.
- [ ] Holds ≥ 30 FPS on a mid-range phone with 20 players. Passes QA at TargetRadius 64.
- [ ] Reduced-motion setting disables shake, slow-mo and flashes.
- [ ] Maturity questionnaire answers come out Mild. No Rob Run names, items or art anywhere.
