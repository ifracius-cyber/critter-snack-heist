---
name: Team Playbook (Roblox market, monetization, UI/VFX, tech) — Dec 2026
description: Required reading for every role before working on the all-ages Rob Run reimagining.
---

# Team Playbook: all-ages heist game for Roblox
Researched 2026-12-05. Every role reads this before producing work. Facts below are cited; lines marked **[team rec]** are our own judgment.

## 0. Non-negotiables
1. **Original game.** We take the *genre* (grab loot, carry it home, sell, catchers vs robbers, base building, weekly reset). We never use Rob Run's name, items, map names (e.g. Looty Bay), art or UI. No meme IP from other Roblox games either.
2. **Mild maturity rating target.** Roblox Kids (5–8) only sees Minimal/Mild games; Select (9–15) sees up to Moderate. Realistic crime techniques are banned outright, realistic violence raises the rating. So: no guns, drugs, masks-as-crime, blood, laundering, real robbery methods. Catchers *tag/net/bubble* robbers; "jail" is a short, funny time-out.
3. **Mobile-first.** Most players are on phones. Touch controls designed first, then PC/console.
4. **Fair monetization.** Nothing that changes robber-vs-catcher PvP outcomes is ever sold. No paid random items (no paid crates/spins/luck). No fake timers or pressure copy.
5. **Owner account prerequisites** for the under-16 catalog and ads: ID verification, 2-step verification, active Roblox Plus subscription, completed Maturity & Compliance Questionnaire.

## 1. Market facts that shape the design
- Roblox Q3 2026: 138M DAU, down 9% YoY (first ever decline); hours −15%. Roblox says it now favors **evergreen** games over "cash-grabby" viral ones. 42 of the top 99 games were made in 2026, so new games can still break out. [ggrecon Q3](https://www.ggrecon.com/articles/roblox-daily-players-fall-q3-2026/), [GamesRadar](https://www.gamesradar.com/games/roblox-value-tanks-72-percent-as-viral-hits-dry-up-and-execs-try-to-ditch-clickbait-y-or-kind-of-cash-grabby-type-games-for-babies-and-pursue-an-older-crowd/)
- **Top games, Oct–Nov 2026** (avg CCU): Steal an Egg 1.28M, Murder Mystery 2 423K, Brookhaven 362K, Adopt Me 228K, 99 Nights in the Forest 194K, Blox Fruits 174K, RIVALS 162K, Steal a Brainrot ~159K (down 99% from its 25.8M peak), Throw Food For Animals ~185K (new), plus a physics/ragdoll comedy wave. Grow a Garden has left the top 20. [bloxodes Oct 2026](https://bloxodes.com/stats/reports/roblox-october-2026), [ggrecon](https://www.ggrecon.com/articles/roblox-top-games-didnt-exist-before-october/)
- **Closest genre comps**
  - *Steal an Egg / Steal a Brainrot*: steal, carry it by hand, it only counts once you're home; base earns offline; traps and lock timers. Weakness: meme spikes then cliffs; weekly admin-abuse events train players to only show up for events.
  - *Jailbreak*: cops vs robbers open world. Player complaints: cops earn less, camping robbery sites, arrest more punishing than death, long grind, gamepasses with mechanical advantage. Now ~5–7K CCU.
  - *ROB IT* (2026): 6–7 min PvE heist runs, loot weight slows you, unextracted loot lost. 191M visits in 5 months but fell from 35K to ~4K CCU: no open world, no seasons.
  - *Wanted*: hard on touchscreens, stressful for young kids, no offline progress.
- **Dominant 2026 retention patterns:** offline base income, fast world restocks (~5 min) with server-wide rare spawns, rebirth/prestige, collect-and-trade, short runs, regular updates (Blox Fruits doubled DAU after one update). Weekend traffic is ~50% higher than weekdays.

## 2. How Roblox ranks games now (June 2026 discovery changes)
- Key signals: play-through rate, **play days per user over D1, D2–7 and D8–28**, playtime per user (capped at 60 min/day), **intentional co-play days** (friend invites, private servers), qualified sessions, spend days. Sessions under 60 s and 61–180 s count against you. Signals are per-user averages, so small games can rank. [Discovery docs](https://create.roblox.com/docs/en-us/discovery), [June 2026 update](https://about.roblox.com/newsroom/2026/06/optimizing-discovery-great-games-reach-millions-players-roblox)
- Custom, honest thumbnail required for Home impressions. Upload 3–5 at 1920×1080 so personalization runs (+8.5% avg qualified play-through). Nothing key on the bottom edge. Icon 512×512, must read at ~150 px.
- Sponsored ad players don't count toward ranking: use ads only for early tests.
- Chat requires an age check worldwide since Jan 2026, and users only chat within adjacent age bands. **Crew play must work with zero chat** (pings, quick-chat wheel, emotes).

## 3. Design pillars (derived) [team rec]
1. **"It only counts if you get it home."** Sneak in, grab, carry (heavier = slower), extract to your base.
2. **Offline-earning base** where delivered loot is displayed and earns; creative trap-based defenses with a shield timer so offline players aren't wiped.
3. **Short cycles:** ~5 min target restocks with server-wide rare-spawn announcements; runs of 5–7 min.
4. **Catchers earn as well as robbers** (bounties, catch streaks). Being caught = short silly time-out + partial loot drop, not a long jail. Rotating alarms/targets stop camping.
5. **Weekly "Season" reset** of the city economy and leaderboards only. Cosmetics, collectibles and unlocks are permanent (a full wipe hurts the 28-day signal and is harsh on kids).
6. **Co-play built in:** crew heists, friend-invite bonuses, free private crew servers (Roblox Plus perk).
7. **First 90 seconds:** guided first heist with a big payout before the 60–180 s bounce window.
8. **Update cadence:** new heist location every 2–3 weeks; at most one live event per update.

## 4. Monetization rules and starter set
**Platform facts (late 2026)**
- Roblox Plus ($4.99/mo) replaced Premium in Apr 2026. Plus members get 10–20% off in-game items (Roblox covers it) and free private servers. Creator earns up to 750 R$ per Plus sign-up prompted in-game (`PromptRobloxSubscriptionPurchase`). [Roblox Plus](https://about.roblox.com/newsroom/2026/04/introducing-roblox-plus-subscription)
- Creator Rewards replaced engagement payouts: 5 R$ per Active Spender daily engagement + 35% of a new user's first $100 spend (needs 100+ avg DAU). [Creator Rewards](https://create.roblox.com/docs/en-us/creator-rewards)
- Subscriptions: single tier only; local-currency tiers $2.99–$14.99 or Robux from 49; season passes may be sold as subscriptions.
- Managed Pricing (price optimization + regional pricing) is on by default. **Never hard-code prices in UI**; read them from `MarketplaceService`.
- Rewarded video ads: need >2,000 monthly visitors; reward must be a dev product; under-13s never see them. Check `GetAdAvailabilityNowAsync` first.
- DevEx: $0.0038/R$ standard (18+ verified US spend in R15 games: $0.0054). Use R15.
- Paid random items need full odds disclosure and `PolicyService` gating. **We sell none.**
- Store every purchase in DataStore; `ProcessReceipt` must be idempotent.

**What comps sell:** 2x cash 299–450, VIP 375–1,000, storage/slots 375–625, automation 175–350, vehicles 250–450; starter pack ~189; cash ladder 59→2,499; server-wide boosts 249–2,999; [GIFT] copies of every pass; season pass premium ~499–749.

**Our starter set (all kid-fair, none affect PvP)**
| # | Item | Type | R$ |
|---|---|---|---|
| 1 | Starter Pack (cash + outfit + vehicle paint), once per account, offered after first heist | Dev product | 149 |
| 2 | VIP: name tag, VIP lounge, +10% heist cash, daily free cosmetic | Pass | 349 |
| 3 | 2x Heist Cash (PvE payouts only) | Pass | 299 |
| 4 | Big Loot Bag: +50% capacity, with matching slow-down when full | Pass | 249 |
| 5 | Base Expansion: +1 floor, +6 vehicle slots | Pass | 199 |
| 6 | Auto-Collect: base income goes straight to wallet | Pass | 249 |
| 7 | Getaway Vehicle Pack (stats equal to earnable vehicles) | Pass | 399 |
| 8 | Season Pass premium track (40 levels, finishable free; 1-level skip 25, no full skip) | Pass/sub | 499 |
| 9 | Cash packs | Dev products | 49 / 149 / 399 / 899 / 1,999 |
| 10 | Server-wide "Rush Hour" +50% loot for 10 min, buyer thanked in banner | Dev product | 199 (30 min: 499) |
| 11 | Gift copies of 2–8 | Dev products | same |
| 12 | Crew Club subscription: daily stipend, monthly outfit | Subscription | $4.99 or 449 R$/mo |
| 13 | Direct-buy cosmetics (outfits, trails, emotes, siren colors) | Dev products | 49–199 |
| 14 | "Double this payout" rewarded ad + Plus prompt at private-server menu | Ads / Plus | free |

Prompts: neutral copy ("View Item", "Open Shop"), real non-resetting timers only, never pop a purchase prompt mid-chase.

## 5. UI, VFX and engine rules
**UI**
- Use **UI Styling** (StyleSheet/StyleRule/StyleLink; tokens like `$Gold`, `$CatcherBlue`, `$RobberOrange`, `$Stroke`, `$Radius`). Hover/press via `StyleRule:SetPropertyTransitions({["*"]=TweenInfo.new(0.08, Enum.EasingStyle.Quad)})`, not hand tweens. [Styling](https://create.roblox.com/docs/ui/styling.md)
- Fonts: headers Builder Extended Bold or Fredoka One; body Builder Sans. **Gotham is gone.** Header text: UIStroke #1A1A2E, thickness ~3, scale with font size, Round joins (no gradient; see the no-gradients decision below).
- Buttons: UICorner 0.25 scale, UIStroke 3–4 px darker than fill, UIShadow BlurRadius ~4 Offset (0,4); press = scale 0.92 + darken. Gray = disabled, red price = can't afford.
- Mobile: Scale sizing + UIAspectRatioConstraint everywhere; touch targets ≥44 pt; keep bottom-left (stick) and bottom-right (jump) clear; action buttons (Grab, Drop, Sprint, Catch) around jump at 80% of its size; use ProximityPrompts for contextual actions. Test on a notched phone and a tablet. [Cross-platform](https://create.roblox.com/docs/ui/cross-platform-design)
- HUD: currency pill top-center, count-up 0.4–0.6 s with +N pop and 1.15 punch; left side stack ≤5 buttons; toasts top-right, max 3 queued, ~2.5 s.
- Input: **Input Action System** with one InputContext each for Robber, Catcher, Menu; every action bound for keyboard, gamepad and touch; key hints via InputActionLabel.
- **Owner decision 2026-12-06: no gradients in UI.** No UIGradient and no smooth color gradients anywhere (panels, buttons, tabs, bars, icons, header text). Quality comes from painted texture baked into 9-slice PNG sprites (subtle grain, paper / candy / frosting / biscuit surface, specks, scuffs) plus hand-shaded lighting: flat base color + hard-edged highlight band on top, darker bottom lip/bevel, inner shadow, thick dark outline (#1A1A2E), hard cast drop shadow. Sprites are made in Canva (2D) / Blender (3D icons), not code-drawn; code only lays them out (ImageLabel SliceCenter) and animates them.

**Game feel / VFX defaults [team rec]**
- Hit-stop 0.05–0.08 s; camera shake ≤0.3 studs, ≤0.25 s, reduced on mobile; FOV +6–8 for 0.15 s on grab/boost; sprint trail + FOV 70→78; big-score moment 0.3 s at 0.5× slow-mo (client only).
- Settings toggle for reduced motion/flashes; never strobe.
- Particles: FlipbookLayout Grid4x4 at 24–30 fps, burst with `:Emit(20–40)`; reward glow LightInfluence 0, Brightness 2–3. Rarity colors: Common gray, Rare blue, Epic purple, Legendary gold; Beam pillar for Epic+.
- Avoid EditableMesh for core VFX (low client limits).
- **Owner decision 2026-12-06: character-powered VFX, not big clouds.** No large smoke/dust clouds around characters. Abilities (Scurry, Hide, Pop, Sprint, Net, Bubble, Whistle, grab, extraction, Power Level-ups) read as the critter/Ranger *itself* channeling cute magical power: short charge-up glow building on the body (rim light / Highlight pulse), energy swirls and sparkle motes orbiting hands/feet/tail, ground rune ring under the character on charge, Beam/Trail streaks on release, tiny burst of stars on completion. Attachment-based on the character (Attachments on paws, eyes, tail, back). Examples: glowing paw-print trail while Scurry/Sprint; sparkle crackles along the body on grab; charge-up ring + rising motes at the feet before a dash; glowing eyes/outline on Power Level milestones; short energy burst when crossing the Hollow Gate with loot. Color keyed to Power Level tier (gray/blue/purple/gold). Keep bursts small (≤40 particles), flipbooks 24-30 fps, no strobing, reduced-motion setting scales them down. Custom meshes and flipbook textures (ring, rune, spark, paw-print, energy wisp, swirl, streak) are made by blender-3d-artist into `assets/vfx/`; ui-gameplay-scripter wires them in `VfxController` with ParticleEmitter/Beam/Trail.

**Engine / world**
- Lighting: set it explicitly in the Rojo project (Rojo places now default to Future). `LightingStyle = Soft` for the cartoon city, `PrioritizeLightingQuality = false` to keep view distance for chases.
- Streaming: StreamingIntegrityMode PauseOutsideLoadedArea, MinRadius 64, TargetRadius 1024, ModelStreamingBehavior Improved, StreamOutBehavior Opportunistic, SLIM avatars on. Vaults/bases Atomic; Persistent only for lobby/spawns. QA at TargetRadius 64. [Streaming](https://create.roblox.com/docs/en-us/workspace/streaming/techniques)
- **Server Authority** (released Jul 2026) for chase and carry movement to beat speed/fling hacks. All currency, loot, catch checks on the server regardless.
- Luau: `--!strict`; enable `UseNewLuauTypeSolver` deliberately and pin it.
- Rojo 7.7 (`rojo syncback` can convert an existing place into a project).
- **Official Roblox Studio MCP server** is built into Studio (Assistant > Manage MCP Servers > Enable) and connects to Claude Code: run Luau, playtest, screenshots, simulated input, save. [Studio MCP](https://create.roblox.com/docs/studio/mcp)

**Owner questions (rule 2026-12-06):** every decision for the owner is a multiple-choice question (2-4 options + a recommended one, with example images for visual questions), sent to the build lead, who passes it to the coordinator as a tap card. Never ask him in free text ("reply A, B or both"). Start on the recommended option while he decides.

**Art direction**
- **Owner decision 2026-12-06: buildings are high-quality Blender models** (modular bpy kits, PBR, LODs); Roblox parts only for collision proxies, graybox blockouts and gameplay markers. Mood: sunny coastal art-deco snack town (Crumbton) + warm dusty outskirts for den settlements (The Hollow); reference images are vibe only, nothing copied.
- **OWNER RULE 2026-12-06 (whole project, standing): everything visible is made in Blender.** Characters, rides, buildings, terrain/roads/cliffs, props down to cups, coins, signs, snack crumbs and VFX meshes are all Blender models. Roblox parts only for invisible collision, triggers and markers (Transparency 1). Look = **stylized realism**: cartoon-friendly proportions with real-feeling surfaces. Every model gets full PBR via SurfaceAppearance (Color/Normal/Roughness/Metalness), baked AO + curvature edge wear, hand-painted detail (grime, scuffs, colour variation; subtle albedo gradients are fine on 3D textures, the no-gradient rule is UI-only), and real normal detail (wood grain, brick, stitching, chips). No flat single-colour materials; bake from high-poly where useful. Phone budget still rules: shared trim sheets/atlases, 1024 max maps, LODs, instancing. Critters: Blender-sculpted, rigged, PBR fur/skin, cartoony faces with realistic shading.
- **Owner rule 2026-12-06 (The Hollow):** everything visible in The Hollow is new Blender-modeled, desert-themed set dressing (mesas, cliffs, dunes, cacti, boardwalks, lanterns, snack touches like cookie-crate stacks and honey jars). No visible Roblox part builds and no reused Crumbton props unless re-themed; gameplay volumes stay invisible.
- **Owner decision 2026-12-06: realistic world, cartoon critters.** Town, buildings, props and snacks/food use realistic PBR (SurfaceAppearance Color/Normal/Roughness/Metalness, max 1024x1024 maps, LODs, StreamingEnabled to keep phones OK; props 2k-5k tris, hero props up to ~10k). Critters and the Ranger stay cute, stylized, bright and readable: original goofy mascots with silhouettes that read on small phone screens.

## 6. Open caveats
- Player counts vary by source; Steal an Egg is trending down sharply.
- UIShadow/upgraded gradients: docs still said beta on 2026-11-27 while DevForum says full release. Test on published clients.
- Wally/Argon status unconfirmed.
