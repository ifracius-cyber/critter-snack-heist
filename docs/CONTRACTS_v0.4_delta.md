---
name: CONTRACTS v0.4 delta — Critter Snack Heist
owner: game-director (handoff to lead-scripter, who merges this into CONTRACTS.md and owns final payload shapes)
status: 2026-12-06, matches docs/SPEC.md v0.4
---

# CONTRACTS v0.4 delta
Apply on top of `docs/CONTRACTS.md` v1 + §8b/§8c. Global rules unchanged (server owns state, client sends intents, `--!strict`, never trust TeleportData).

## 1. Places & Rojo
| Item | Change |
|---|---|
| Places | `Crumbton` (START, PlaceKind `City`), `TheHollow` (`Hollow`), `Assets` (`Assets`, no gameplay scripts). Ids in `Shared/Config/Places.luau` `{ City = id, Hollow = id, Assets = id }`. |
| Rojo | Split into `city.project.json` and `hollow.project.json` that share `src/ReplicatedStorage/Shared` and `src/ServerScriptService/Server`, plus place-only folders `src/Places/City/...` and `src/Places/Hollow/...` (world scripts, place-specific controllers). Assets place keeps no Rojo code. |
| Bootstrap | `Main.server.luau` sets `ServerState.PlaceKind` from `game.PlaceId` and starts only that place's services (table in §6). Unknown PlaceId in Studio → `City`. |

## 2. Types (`Shared/Types.luau`, contract version 2)
```lua
export type Team = "Civilian" | "Bandit" | "Ranger"
export type CritterState = "Free" | "Hidden" | "Bubbled" | "InPen" | "Immune" | "KO" | "Traveling" | "Safe"   -- "Sneaking" removed
export type PickupKind = "Snack" | "Ingredient" | "Crate" | "Key" | "CrumbPouch" | "Gadget"
export type KeyColor = "Green" | "Purple" | "Gold"
export type Rarity = "Common" | "Rare" | "Epic" | "Legendary"
export type PowerId = "PawSwipe" | "ChargeDash" | "EnergyBolt" | "Gadget"
export type GadgetType = "GumballSlingshot" | "WaterBalloonBag" | "FoamBonkBat" | "JellyBlobLauncher" | "BubbleWrapShield"
export type SellVenue = "SnackSwapCart" | "CrateDock" | "HollowMarket"
export type DenState = "Empty" | "Home" | "Away" | "Snoozing"
export type SafeTier = "CookieTin" | "PantrySafe" | "VaultBox"
export type TravelIntent = "Critter" | "Ranger" | "KORespawn"
export type PlaceKind = "City" | "Hollow" | "Assets"
export type RaidHaulKind = "Shelf" | "LoosePile" | "Stash" | "Safe"
-- ErrorCode adds: "NoCombatZone" | "WrongTeam" | "OutOfRange" | "NoLineOfSight" | "Carrying" | "NoKey"
--   | "NoPicks" | "RaidCooldown" | "RaidCap" | "OwnerNotHome" | "BuildInvalid" | "BuildCap" | "TravelFailed" | "RideCooldown"
```
`Role` stays (`Critter`/`Ranger`) for v1 code paths; `Team` is the source of truth for combat and arrests.

## 3. Profile schema v2 (`PlayerData_v1`, `meta.schemaVersion = 2`)
Additive; migration 1→2 fills defaults, renames `season.crumbs` semantics to "banked total" (no data change), converts fixed `den.shelves`/`den.traps` into `permanent.denLayout` placements of default shelf/trap items at the old slot positions.

| Path | Type | Default | Notes |
|---|---|---|---|
| `meta.travel` | `{ticket: string, toPlace: PlaceKind, intent: TravelIntent, crewId: string, at: number}?` | nil | Written + saved before every teleport; applied only if `toPlace` matches and `at` < 120 s |
| `carry` | `{status: "None"\|"InCity"\|"Pending", items: {CarryItem}, pocketCrumbs: number, keys: {KeyColor}, heatPts: number, lastPos: {x: number, z: number}, pendingUntil: number, saddle: {CarryItem}}` | status "None" | `CarryItem = {kind: PickupKind, itemId: string, tier: string, value: number, weight: number, isGolden: boolean, rarity: string?, crateContents: {string}?}`; autosaved in the city; never applied in The Hollow |
| `season.looseCrumbs` | number | 0 | `crumbs = looseCrumbs + Σ safes[].crumbs` (keep `season.crumbs` as derived cache or drop; lead-scripter's call) |
| `season.safes` | `{[pid]: {tier: SafeTier, crumbs: number, items: {PantryItem}}}` | {} | |
| `season.rides` | `{owned: {[rideId]: true}, readyAt: {[rideId]: number}}` | `{}` | Crumb tiers only. Starter implicit |
| `season.gadgets` | `{items: {{type: GadgetType, rarity: Rarity, gid: string}}, equipped: string}` | `{items = {}, equipped = ""}` | Max 6 |
| `season.tools` | `{scannerTier: 0..3, scannerCharge: number, nibblePicks: number, whisk: boolean}` | zeros | |
| `season.denGear` | `{[itemId]: number}` | {} | Owned functional items (shelf, oven, safe_*, trap_*, stash_*, charm_*) |
| `season.charms` | `{Green: boolean, Purple: boolean, Gold: boolean}` | false | |
| `season.kitchen` | `{[pid]: {recipeId: string, readyAt: number, outValue: number}}` | {} | |
| `season.raids` | `{cooldownUntil: number, recent: {number}}` | | Den-side raid timestamps for the 3/hour cap |
| `season.heatPts` | n/a | | Heat lives in `carry.heatPts` |
| `permanent.denLayout` | `{v: number, nextPid: number, items: {string}}` | `{v = 1, nextPid = 1, items = {}}` | Each item `"pid,itemId,x,y,z,r,layer"` (ints; r 0–7). ≤ 200 items, ≤ 12 KB JSON. Reject saves over limit |
| `permanent.furniture` | `{[itemId]: {count: number, boughtSeason: {number}}}` | {} | `boughtSeason` drives sell-back eligibility |
| `permanent.robuxRides` | `{[rideKey]: true}` | {} | Mirror of pass ownership + gifts |
| `permanent.skins` | `{[skinId]: true}` | {} | Gadget/power/ride paint skins (or reuse `cosmetics`) |
| `permanent.cityVisits` | number | 0 | Newbie Glow (first 3) and Heat start |

Season rollover adds: clear `looseCrumbs`, `safes`, `rides`, `gadgets`, `tools`, `denGear`, `charms`, `kitchen`, `raids`, `carry` (if Pending: discard). Keep `denLayout` (functional placements become ghosts), `furniture`, `robuxRides`, `skins`.

## 4. Data/Memory stores (new)
| Store | Kind | Key | Value | Rules |
|---|---|---|---|---|
| `DenRaidLedger_v1` | DataStore | `d_<OwnerId>` | `{entries: {{raidId, kind: RaidHaulKind, pid: number?, slotIndex: number?, snackId: string?, crumbs: number, layoutV: number, at: number}}}` | `UpdateAsync` append by the raiding server; owner's server applies on Hollow load and on `DenLedger` MessagingService ping, removes matching items (skip if gone), subtracts Loose Crumbs (clamp ≥ 0), records `raidId` in `meta.appliedRaidIds` ring (100) for idempotency, then trims |
| `PrivateCodes_v1` | DataStore | `p_<PrivateServerId>` | `{City: code, Hollow: code}` | `ReserveServer` once per place |
| `CityServers_v1` / `HollowServers_v1` | MemoryStore SortedMap | JobId | `{players, rangers, freePlots, placeVersion, privateKey}` | Heartbeat 10 s, TTL 30 s |
| `DenLease_v1` | MemoryStore HashMap | OwnerId | `{jobId, state: DenState, at}` | TTL 120 s, refresh 30 s; owner's arriving server sends `DenRelease` (MessagingService) and waits ≤ 5 s, then steals |
| `RaidableDens_v1` | MemoryStore SortedMap | OwnerId | `{denLv, value}` score = value | Written when owner leaves a Hollow; Hollow servers pull to fill empty plots |

MessagingService topics: `DenRelease`, `DenLedger`, `RaidAlert` (cross-server toast to an Away owner + crew).

## 5. Remotes
Rates are sustained/s (burst 2×). All go through `RemoteGuard.wrap`.

### 5.1 New client → server
| Remote | Kind | Payload | Rate | Server validation (summary) |
|---|---|---|---|---|
| `RequestToggleBandana` | RE | `{up: boolean}` | 1 | City only; up: not KO/InPen/Traveling, not Ranger, Newbie allowed; down: carrying nothing (incl. Pocket, keys), outside zones, no damage dealt/taken/reveal in 15 s; cd 5 s; server-timed anim 0.75 / 1.5 s |
| `RequestAttack` | RE | `{power: PowerId, direction: Vector3, target: Player?, phase: "Tap"\|"Release"?}` | 6 (global attack cap 6/s) | Team matrix (SPEC §2.6), both outside `NoCombatZone`/`PlazaSafeZone`, not crew, not Newbie/i-frames/spawn-protected/Traveling/InPen/KO/Hidden target; per-power cooldown; melee range + 2 slack from server HRP, 120° cone, LOS raycast; projectiles + dash simulated server-side; Bolt hold ≥ 0.4 s; Gadget uses equipped gadget stats |
| `RequestTravel` | RF | `{route: "Trolley"\|"RangerTrolley"}` | 0.2 | Hollow; on `TrolleyPad` (≤ 8 studs) matching Mode; not in a raid; returns `Result<{boardingEndsAt}>` |
| `RequestTravelRespond` | RE | `{inviteId: string, accept: boolean}` | 1 | Invite exists, same crew, ≤ 20 studs from pad |
| `RequestNibble` | RE | `{phase: "Begin"\|"Tap"\|"Cancel", door: Model}` | 8 | Bandit; ≤ 6 studs of `PantryDoor`/`DenDoor`; key in hand for colored pantries; Begin → server sends `NotifyNibble{startAt, period, windowDeg, tapsNeeded}`; Tap accepted if server angle at `receiveTime − ping/2` (clamped 0–150 ms) is inside the window; damage cancels |
| `RequestDoorPick` | RE | `{door: Model}` | 1 | Raid eligibility (SPEC §5.2), `nibblePicks ≥ 1`; starts one Nibble round bound to the den door; success decrements picks |
| `RequestScan` | RE | `{}` | 0.5 | Scanner owned, charge ≥ 1, 8 s cd → `NotifyScan` to self + crew |
| `RequestGadgetBuy` | RF | `{sku: string}` | 1 | Hollow, ≤ 12 studs `GadgetBurrow`; sku in `Config/Gadgets.Shop` (gadgets C/R, scanner, picks, whisk, charms); Den Lv; Banked crumbs |
| `RequestGadgetSell` | RF | `{gid: string}` | 1 | Owns gid, not equipped while in city |
| `RequestGadgetCraft` | RF | `{gids: {string}}` | 0.5 | Exactly 3, same type + rarity, < Legendary, crumbs |
| `RequestEquipGadget` | RE | `{gid: string}` ("" = none) | 1 | In Hollow or Plaza |
| `RequestScannerTradeUp` | RF | `{}` | 0.5 | Full charge, tier < 3, crumbs |
| `RequestLoadSaddle` | RE | `{}` | 1 | Own parked ride ≤ 6 studs, not mounted, 1 s server-timed |
| `RequestBuyRide` | RF | `{rideId: string}` | 0.5 | Hollow, ≤ 12 studs `RideDock`/Upgrade board; Den Lv; crumbs; not owned |
| `RequestOpenCrate` | RF | `{pantryIndex: number}` | 1 | Own den, crate in pantry, pantry space ≥ 5 |
| `RequestKitchenStart` | RF | `{pid: number, recipeId: string, pantryIndices: {number}}` | 1 | Own oven idle; 3 ingredients matching recipe tier |
| `RequestKitchenCollect` | RF | `{pid: number}` | 1 | `readyAt ≤ now`, pantry space |
| `RequestBuildMode` | RE | `{on: boolean}` | 0.5 | Own plot, Civilian, no raid in progress/alert 30 s |
| `RequestBuildPlace` | RF | `{itemId: string, x: number, y: number, z: number, r: number}` | 5 | Ints; r 0–7; owned count > placed count; inside `BuildVolume`; rotated AABB no overlap per layer; `DoorPath` clear; safe front clearance 3; caps (item, cozy points, functional by Den Lv); returns `Result<{pid}>` |
| `RequestBuildMove` | RF | `{pid, x, y, z, r}` | 5 | Same checks, excluding self |
| `RequestBuildRemove` | RF | `{pid: number, sell: boolean}` | 5 | Safe must be empty; sell only if `boughtSeason` contains current season, else store |
| `RequestBuyBuildItem` | RF | `{itemId: string, qty: number}` | 2 | qty 1–10; crumbs or Gumdrops per `Config/BuildItems` currency; caps |
| `RequestSafeDeposit` / `RequestSafeWithdraw` | RF | `{pid: number, crumbs: number?, pantryIndex: number?, slot: number?}` | 2 | Owner, ≤ 8 studs, capacity, no crack in progress |
| `RequestSafeCrack` | RE | `{phase: HoldPhase, safe: Model}` | 1 | Bandit raider with open door, `DenState == "Home"`, whisk owned, ≤ 4 studs; server timer `crackTime(tier) + charms`; interrupted by Boop, damage, trap, distance > 4 |
| `RequestInstallCharm` | RF | `{color: KeyColor}` | 0.5 | Owner; Den Lv; crumbs; one per color |
| `RequestPendingCarry` | RF | `{choice: "Resume"\|"Abandon"}` | 0.2 | City; `carry.status == "Pending"` and not expired |

### 5.2 Renamed / changed
| Old | New / change |
|---|---|
| `RequestGrabSnack` | → `RequestGrabPickup` `{phase: HoldPhase, pickup: Model}`; tag `Pickup`; Bandit only; crate 1.5 s hold, others 0.3 s; Heat gains per kind |
| `RequestScurry` | Removed → `RequestAttack{power="ChargeDash"}` |
| `RequestSellSnacks` | `{venue: SellVenue, indices: {number}?}`; carts/Dock: Bandit, carried items, pays Pocket × HeatMult; Market: Hollow, pantry, pays Banked × district bonus |
| `RequestRide` | `{action: "Spawn"\|"Dismount", rideId: string}`; Spawn at own `RideDock` or any `RideGarage` ≤ 15 studs; owned (Starter / `season.rides` / `robuxRides`); `now ≥ readyAt`; Robux ride stats clamped to Den-unlocked tier |
| `RequestNetSwing` | Target must be `Team=Bandit` and (`Bubbled` or `Health ≤ 40`); else "wiggle free" (cd still applies) |
| `RequestRaidGrab` | `{phase: HoldPhase, target: Instance, kind: RaidHaulKind}` (Shelf 2 s / LoosePile 2 s / Stash 3 s); door open for caller's crew; den cooldown/cap; one haul per raid |
| `RequestRoleSwap` | At `RangerHQ` (City); Civilian + not carrying |
| `RequestDisplaySnack`/`RequestRemoveDisplay`/`RequestPlaceTrap` | Target runtime `ShelfSlot`/`TrapSlot` by `pid` + slot instead of fixed slot index |
| `RequestHandOff` | Also hands off keys |
| `RequestPurchase` | Blocked states add `KO`, `Traveling`, and `Team=Bandit` |

### 5.3 New server → client
| Remote | Kind | Payload | To |
|---|---|---|---|
| `NotifyTravel` | RE | `{phase: "Boarding"\|"Teleporting"\|"Failed"\|"Retry"\|"Lobby", reason: string?, boardingEndsAt: number?}` | traveler |
| `NotifyTravelInvite` | RE | `{inviteId, fromUserId, expiresAt}` | crewmates near pad |
| `NotifyNibble` | RE | `{door: Model, startAt: number, period: number, windowDeg: number, tapsNeeded: number, progress: number, result: "Open"\|"Miss"\|"Cancel"?}` | nibbler |
| `NotifyScan` | RE | `{until: number, marks: {{kind: string, position: Vector3, tier: string?}}}` (≤ 60) | scanner + crew |
| `NotifyRaidAlert` | RE | `{plotIndex, raiderUserId, phase: "DoorJiggle"\|"DoorOpen"\|"SafeCrack"\|"Taken"\|"Booped", endsAt: number?}` | owner + crew (cross-server via MessagingService → `NotifyToast`) |
| `NotifyKO` | RE | `{byUserId: number, dropped: number, respawnAt: number, respawnKind: "Town"\|"Den"\|"RangerHQ"}` | KO'd player |
| `NotifyHit` | **URE** | `{attackerUserId, targetUserId, power: PowerId, amount: number, position: Vector3}` | ≤ 150 studs, cosmetic only |
Remove: nothing else. `NotifyCaught` keeps meaning "arrested".

## 6. Services (code migration list)
| File | Place | Action |
|---|---|---|
| `Shared/Types.luau`, `Constants.luau`, `Remotes.luau`, `Formulas.luau` | both | Apply §2, §5, §7. Formulas add `heatLevel`, `heatSellMult`, `bounty`, `rideSpeed`, `rarityMult`, `kitchenValue`, `districtBonus`, `crackTime` |
| `Shared/Config/` new | both | `Places`, `Rides` (tiers + Robux keys with `matchesTier`), `Gadgets` (types, rarity table, shop, craft, buy-back), `Powers` (damage/range/cd), `Ingredients`, `Recipes`, `BuildItems` (footprint, layer, category, cozyPoints, currency, price), `Safes`, `Charms`, `Scanner`; `Monetization` adds Robux ride passes `{id = 0, matchesTier = n, giftProduct}` and gadget skin products; `Snacks` adds crate defs |
| `DataService.luau` | both | Schema v2 + migration; save-before-teleport API `saveAndWait(player)`; ledger apply; carry block |
| `SeasonService.luau` | both | Extended reset list (§3) |
| `CritterService.luau` | City | Rewrite state machine: Team + CritterState; bandana toggle; Newbie by `cityVisits`; remove Scurry |
| `ZoneService.luau` | City | Sneaking check → `Team == "Bandit"`; add Night-Light sweep, Squeak Pad speed check, pantry doors, key/crate/ingredient/gadget spawns, Alert state |
| `EconomyService.luau` | both | `Safe` checks → place/zone rules; Pocket vs Banked; venues; district bonus; Loose/Safe spend order; auto-stash |
| `ShopService.luau` | both | Blocked states; Robux rides; gadget skins |
| `MovementService.luau` | City | Ride speeds, dash, Tiptoe speed, knockback/push budgets in the speed audit |
| `RemoteGuard.luau` | both | New validators (Vector3 grid ints, enum sets), global attack cap |
| New `TravelService` | both | Trolley/tunnel/KO respawn, party grouping, retries, Tunnel Lobby, `meta.travel` |
| New `MatchmakingService` | both | Heartbeats, server pick, private codes |
| New `HeatService` | City (+Hollow decay) | Points, decay, radar blips, bounty |
| New `CombatService` | both | Health, regen, powers, gadgets, hit validation, KO, i-frames, spawn protection, no-combat zones, Home Defense in Hollow |
| New `PickupService` (from SnackService) | both | `Pickup` registry by uid, spills, returns, pouches |
| New `NibbleService` | both | Server-timed rounds for pantry and den doors |
| New `GadgetService` | Hollow (+City use) | Inventory, shop, craft, sell, equip, Scanner |
| New `RideService` | both | Tiers, ownership, saddlebag, 60 s respawn, Robux clamp, ostrich |
| New `DenLeaseService` | Hollow | Leases, Snoozing den loading, release, ledger write |
| `RaidService` | Hollow | Door picks, hauls, safes/whisk, cooldown/cap, alerts |
| New `BuildService` | Hollow | Layout decode/encode, validation, placement instancing, ghosts |
| New `KitchenService` | Hollow | Ovens, recipes, offline completion |
| `PenService` | City | Arrest = return all; no 30% drop |
| `RangerService` | City | Net HP/Bubble rule, bounty split (arrest 100% / KO 60%), Coffee Break at tunnel mouths, ostrich |
| Client: `InputController` | both | Contexts: Civilian (no attack actions), Bandit, Ranger, Build, Menu; new actions Bandana, Attack (tap/hold), Dash, Gadget, Tiptoe, Scan, Load, NibbleTap, Build rotate/place/cancel |
| Client: `HudController`, `TouchButtons`, `ShopController` | both | Health bar, Heat meter 1–5, Pocket vs Banked, bounty tag, KO screen, travel screens, Nibble ring, Build UI, gadget slot |
| `tools/studio/BuildGameplayGraybox.luau` | | Split into `BuildCityGraybox` (Plaza replaces hub; 3 tunnels; carts, Crate Dock, garages, Ranger HQ, respawn points, Night-Lights, pantry doors, spawns) and `BuildHollowGraybox` (hub, pads, Market, Gadget Burrow, 20 plots with fixed den house, `BuildVolume`, `DoorPath`, `DenDoor`, districts) |

## 7. Constants (new)
```lua
-- teams / bandana
BANDANA_UP = 0.75, BANDANA_DOWN = 1.5, BANDANA_CD = 5, BANDANA_CALM = 15, NEWBIE_VISITS = 3,
-- heat
HEAT_START_SOLO = 40, HEAT_DECAY_PER_S = 0.5, HEAT_SELL = {1.0, 1.1, 1.25, 1.45, 1.7}, HEAT_BOUNTY_STEP = 0.15,
-- combat
MAX_HEALTH = 100, REGEN_PER_S = 5, REGEN_DELAY = 6, KO_DIZZY = 3, RANGER_RESPAWN = 5, IFRAMES = 4,
SPAWN_PROTECT_TIME = 10, SPAWN_PROTECT_RADIUS = 20, NO_COMBAT_RADIUS = 15, DEN_DOOR_PROTECT = 12,
ATTACK_RATE_MAX = 6, MELEE_CONE_DEG = 120, NET_HP_THRESHOLD = 40, KO_BOUNTY_FRACTION = 0.6, BOUNTY_CAP = 2000,
-- powers: PawSwipe {12, 6, 0.6}, ChargeDash {18, 14, 8, 0.35}, EnergyBolt {15, 50, 80, 3, hold 0.4} (Config/Powers)
-- heist depth
TIPTOE_SPEED = 8, NIGHTLIGHT_TRIP = 0.4, NIBBLE_PERIOD = 1.6, NIBBLE_WINDOW = 60, NIBBLE_WINDOW_EASY = 90,
NIBBLE_PING_CLAMP = 0.15, DOOR_OPEN = 20, ALERT_TIME = 30, SCAN_TIME = 8, CRATE_WEIGHT = 6, CRATE_DOCK_MULT = 1.3,
-- travel
TRAVEL_TICKET_TTL = 120, TELEPORT_RETRIES = 3, PARTY_WINDOW = 10, BOARDING = 3, PENDING_CARRY = 300, HOT_RADIUS = 60, HOT_WINDOW = 20,
CITY_MAX_PLAYERS = 30, HOLLOW_PLOTS = 20, DISTRICT_SIZE = 5, DISTRICT_BONUS_EACH = 0.05, DISTRICT_BONUS_MAX = 0.20,
-- rides
RIDE_RESPAWN = 60, SADDLE_SLOW = 0.15, RIDE_KNOCKOFF_DMG = 25, OSTRICH_SPEED = 34, OSTRICH_GALLOP = 40,
-- den
RAID_COOLDOWN = 600, RAID_MAX_PER_HOUR = 3, RAID_DOOR_OPEN = 25, RAID_LOCKOUT = 30, LOOSE_GRAB_FRACTION = 0.10,
LOOSE_GRAB_MIN = 50, LOOSE_GRAB_MAX = 3000, WHISK_RANGE = 4, CHARM_PICKS = {1, 2, 3}, CHARM_CRACK = {10, 20, 30},
BUILD_GRID = 1, BUILD_ROT_STEPS = 8, BUILD_OPS_PER_S = 5, LAYOUT_MAX_BYTES = 12288, BUILD_ITEM_MAX = 200, COZY_BUDGET = 3000,
KITCHEN_TIME = 1800, KITCHEN_MULT = 2.5,
-- removed: DROP_FRACTION, SCURRY_*, POST_RAID_LOCK (replaced by RAID_COOLDOWN)
```

## 8. Anti-exploit additions
| Area | Check | Owner |
|---|---|---|
| Teleport banking | Bank only on server-detected tunnel entry with valid outside→inside path; teleport-into-tunnel = drop at last valid position | TravelService |
| TeleportData | Ignored for state; `meta.travel` ticket + age + place check | TravelService |
| Combat | Server-only damage; range/LOS/cone/cooldown/rate; projectiles server-simulated; client never reports hits | CombatService |
| KO farming | No bounty or Heat reward for KO'ing the same player > 2× in 3 min; crew/Newbie immune; Civilian KO gives nothing | CombatService |
| Nibble | Server clock windows, ping clamp, minimum round time `taps × period × 0.5` | NibbleService |
| Raids | Lease ownership required to mutate a Snoozing den; ledger idempotent by `raidId`; safes refuse unless `DenState == Home` | DenLeaseService, RaidService |
| Build | All placements server-validated; layout size cap; decode failure → keep last good layout | BuildService |
| Rides | Ownership check on spawn; Robux ride stat clamp; respawn timer server-side | RideService |
| Disconnect | Hot/calm decided by server-observed flags only | TravelService |
