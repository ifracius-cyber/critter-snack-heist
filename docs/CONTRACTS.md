---
name: CONTRACTS — Critter Snack Heist remote & data contracts
owner: lead-scripter
status: v2, 2026-12-06 (SPEC v0.4 + owner decisions Q6–Q12, D1–D5, "teams by place")
reads-with: docs/PLAYBOOK.md (wins on conflict), docs/SPEC.md v0.4
---

# Remote & Data Contracts v2

Single source of truth for names shared by server, client and assets. If code or assets disagree with this file, this file wins. Change it via lead-scripter only. Every change goes in §8. (`CONTRACTS_v0.4_delta.md` is folded in here and deleted.)

**Global rules**
- `--!strict` in every file. `UseNewLuauTypeSolver` pinned ON in each place's Studio beta settings and recorded here when it changes.
- Server owns all state. The client sends **intents** (`Request*`) only; it never sends amounts, prices, positions to teleport to, hits, or results.
- Times: replicated/runtime timers use `workspace:GetServerTimeNow()`; saved timestamps (`meta.*`, `carry.pendingUntil`, `season.raids`, `season.kitchen[].readyAt`, travel tickets) use unix seconds (`DateTime.now().UnixTimestamp`).
- Ids: lower_snake strings (`snack_cookie_choc`, `ride_corgi`, `gadget_FoamBonkBat_Rare` skus, `safe_pantry`, `furn_rug_round`). Tags, Attributes, Remotes, config keys: PascalCase.
- Instances in payloads (pickups, doors, safes, shelves, players) are Instance refs. The server re-checks the tag and every attribute; it never trusts a ref's attributes as the client sees them.
- **TeleportData is never trusted** (loading-art hint only). Cross-place state moves only through the profile (`meta.travel`, `carry`).
- **Teams by place (owner rule):** Civilian exists only in Crumbton (and the Plaza before a den is unlocked). Everyone in The Hollow is always `Team = Bandit` (set on arrival, no bandana there). Hollow → Crumbton arrival = Civilian.

---

## 1. Places, Rojo layout, bootstrap

| Place | PlaceKind | Place id (`Shared/Config/Places.luau`) | Runs |
|---|---|---|---|
| **Crumbton** (START place) | `City` | 105269257402040 | core + city services |
| **The Hollow** | `Hollow` | 0 until created (TravelService logs instead of teleporting) | core + hollow services |
| **Assets** | `Assets` | 109324765792238 | nothing (Main returns after building Remotes); never a teleport destination |

`Shared/PlaceRole.luau` resolves `{ kind, allInOne, placeIds }`: in Studio the workspace attribute `PlaceRole` (`City`/`Hollow`/`Assets`) wins; live, `game.PlaceId` is matched against `Config/Places`; unknown → attribute or `City`. `workspace.AllInOne = true` on a City server also runs the hollow services on the same map (single-map graybox); place-aware helpers `Util.isCity(pos)` / `Util.isHollow(pos)` then decide by the Hollow volumes (`HollowSafeZone`, `BurrowRing`).

**Rojo:** one `default.project.json` (unchanged, §1 of v1) is synced into every gameplay place; `PlaceRole` picks the services. The delta's split into `city.project.json` / `hollow.project.json` + `src/Places/*` is deferred until place-only world scripts exist (see §8 v2 #2).

```
src/ReplicatedStorage/Shared/
  Types.luau  Constants.luau  Remotes.luau  Formulas.luau  SeasonClock.luau  PlaceRole.luau
  Config/ Economy Snacks Zones Traps Cosmetics Monetization GumdropShop Power          (v1)
          Places Powers Gadgets Rides Ingredients(+Crates) Recipes Safes Charms Scanner BuildItems   (v2)
src/ServerScriptService/Server/
  Main.server.luau  Util.luau  Status.luau(per-player i-frames / spawn protection / recent damage)
  Services/ (table below)
src/StarterPlayer/StarterPlayerScripts/Client/   (ui-gameplay-scripter)
```

**Services per place** (`Main.server.luau`, init in this order; DataService starts last):

| Layer | Service | City | Hollow | Notes |
|---|---|---|---|---|
| core | TelemetryService, RemoteGuard, DataService, ShopService, EconomyService, SeasonService | ✓ | ✓ | |
| core | PresenceService | ✓ | ✓ | `Presence_v1` heartbeats, cross-server safe/raid alerts |
| core | MovementService, CritterService, RoleService | ✓ | ✓ | RoleSwap only acts in the City |
| core | PickupService (replaces SnackService), HeatService, CombatService | ✓ | ✓ | |
| core | TravelService, RideService, GadgetService | ✓ | ✓ | tunnels only scanned in the City |
| core | CrewService, SocialService, RewardService, RewardedAdService, LeaderboardService | ✓ | ✓ | stubs (v1) |
| city | ZoneService, GoldenService, PenService, RangerService, TutorialService | ✓ | | Tutorial = stub |
| hollow | DenService, BuildService, RaidService, SafeService, KitchenService, TrapService | (AllInOne) | ✓ | TrapService = stub |

Higher layers fill hooks of lower ones during init (e.g. `CombatService.banditRespawn ← TravelService.koRespawn`, `HeatService.blip ← RangerService`, `BuildService.raidLocked ← RaidService`, `TravelService.takeSaddle ← RideService`) so there are no require cycles. Not built yet (planned): MatchmakingService, DenLeaseService, NibbleService (`RequestNibble` is bound to a no-op stub).

---

## 2. Shared types and constants

### 2.1 `Shared/Types.luau` (contract version 2; verbatim copy of the repo file)

```lua
--!strict
-- Critter Snack Heist: shared types. Contract version 2 (SPEC v0.4). See docs/CONTRACTS.md §2.1.

------------------------------------------------------------------ enums
export type Role = "Critter" | "Ranger"                          -- kept for v1 code paths; Team is the source of truth
export type Team = "Civilian" | "Bandit" | "Ranger"
export type CritterState = "Free" | "Safe" | "Hidden" | "Bubbled" | "InPen" | "Immune" | "KO" | "Traveling"
export type Species = "Raccoon" | "Possum" | "Squirrel" | "Hedgehog"
export type Tier = "Common" | "Rare" | "Epic" | "Legendary"
export type Rarity = "Common" | "Rare" | "Epic" | "Legendary"
export type ZoneState = "Open" | "Closing" | "Restocking"
export type TrapType = "AlarmSqueaker" | "BananaPeel" | "StickyHoney" | "Sprinkler"
export type HideType = "Bin" | "Bush"
export type HoldPhase = "Begin" | "Complete" | "Cancel"
export type UpgradeKind = "Bag" | "Den"
export type PickupKind = "Snack" | "Ingredient" | "Crate" | "Key" | "CrumbPouch" | "Gadget"
export type KeyColor = "Green" | "Purple" | "Gold"
export type PowerId = "PawSwipe" | "ChargeDash" | "EnergyBolt" | "Gadget"
export type AttackPhase = "Tap" | "Release"
export type GadgetType = "GumballSlingshot" | "WaterBalloonBag" | "FoamBonkBat" | "JellyBlobLauncher" | "BubbleWrapShield"
export type SellVenue = "SnackSwapCart" | "CrateDock" | "HollowMarket"
export type DenState = "Empty" | "Home" | "Away" | "Snoozing"
export type SafeTier = "CookieTin" | "PantrySafe" | "VaultBox"
export type TravelIntent = "Critter" | "Ranger" | "KORespawn"
export type TravelRoute = "Trolley" | "RangerTrolley" | "TunnelRetry" | "BackToTown"
export type PlaceKind = "City" | "Hollow" | "Assets"
export type RaidHaulKind = "Shelf" | "LoosePile" | "Stash" | "Safe"
export type RespawnKind = "Town" | "Den" | "RangerHQ"
export type Wallet = "Pocket" | "Banked"
export type CarryStatus = "None" | "InCity" | "Pending"
export type PingType = "GoHere" | "Snacks" | "Ranger" | "Help" | "Golden" | "FollowMe" | "Wait" | "Nice"
export type CosmeticSlot = "Outfit" | "Trail" | "Emote" | "NetColor" | "BubbleColor" | "RideSkin" | "Decor" | "NameTag"
export type PayoutSource = "Sell" | "FirstHaul" | "DenJar" | "DenIncomeAuto" | "RangerSalary" | "CatchBounty"
	| "KOBounty" | "ReturnBonus" | "PatrolBeacon" | "GoldenAssist" | "Purchase" | "Gift" | "Reward" | "AdDouble"
	| "Leftovers" | "Banked" | "Pickup" | "Raid" | "GadgetSale" | "BuildSale" | "Safe"
export type ClaimKind = "Daily" | "VipDaily" | "DenClubStipend" | "SeasonMilestone" | "InviteReward" | "SnackPass"
export type ErrorCode = "RateLimited" | "BadPayload" | "WrongRole" | "WrongState" | "TooFar" | "OnCooldown"
	| "NotOwner" | "NotEnoughCrumbs" | "NotEnoughCaps" | "BagFull" | "PantryFull" | "MaxLevel" | "Locked"
	| "ZoneClosed" | "RangerCapFull" | "NotEligible" | "AlreadyClaimed" | "Unavailable" | "DataNotLoaded"
	-- v2
	| "NoCombatZone" | "WrongTeam" | "OutOfRange" | "NoLineOfSight" | "Carrying" | "NoKey" | "NoPicks"
	| "RaidCooldown" | "RaidCap" | "OwnerNotHome" | "BuildInvalid" | "BuildCap" | "TravelFailed" | "RideCooldown"
	| "NotEnoughGumdrops" | "InventoryFull"

export type SnackId = string      -- "snack_cookie_choc"
export type ZoneId = string       -- "zone_bakery"
export type CosmeticId = string   -- "outfit_picnic"
export type ProductKey = string   -- key in Config/Monetization.Products
export type PassKey = "GoldenWhiskerClub"
	| "CrumbMult2x" | "CrumbMult4x" | "CrumbMult8x" | "CrumbMult16x"
	| "DenMult2x" | "DenMult4x" | "DenMult8x"
	| "Backpack150" | "Backpack200" | "Backpack300"
	| "BurrowBasement" | "CrumbJarAutopilot" | "ZoomiesRidePack" | "SnackPassPremium"
	| "Ride_CometKoiCruiser" | "Ride_DiscoDachshundLimo" | "Ride_ThunderPonyChariot"
	| "Ride_AuroraNarwhalSled" | "Ride_StardustAlpacaCoach"
export type LadderKey = "CrumbMult" | "DenMult" | "Backpack"

export type Result<T> = { ok: true, data: T } | { ok: false, err: ErrorCode }

------------------------------------------------------------------ config shapes
export type SnackDef = {
	id: SnackId, displayName: string, tier: Tier,
	value: number, weight: number,
	isGoldenOnly: boolean,
	zoneIds: { ZoneId }, modelName: string,   -- ReplicatedStorage.Assets.Snacks[modelName]
	bookPage: number,
}
export type ZoneDef = {
	id: ZoneId, displayName: string, tier: number, unlockDenLevel: number,
	odds: { C: number, R: number, E: number, L: number }, alarmCount: number, cycleOffset: number,
	gadgetOdds: { C: number, R: number, E: number, L: number },
}
export type TrapDef = { type: TrapType, unlockCost: number, rearmSeconds: number }

------------------------------------------------------------------ runtime
-- What a player carries (saved in the carry block). itemId: SnackId, ingredient id, crate id,
-- "key_<color>", "pouch", or GadgetType for a found gadget.
export type CarryItem = {
	kind: PickupKind, itemId: string, tier: string, value: number, weight: number, isGolden: boolean,
	rarity: string?, crateContents: { string }?,
}

-- A pickup in the world or on a carrier (mirrors `Pickup` tag attributes). Server registry entry.
export type PickupItem = {
	uid: string,
	kind: PickupKind, itemId: string, tier: string, value: number, weight: number, isGolden: boolean,
	rarity: string?, crateContents: { string }?,
	keyColor: string?,        -- Key only
	crumbs: number,           -- CrumbPouch only (Pocket Crumbs inside)
	carrierUserId: number,    -- 0 = in world
	fromPlotIndex: number,    -- 0 = not raided
	crewBonus: number,        -- 0..0.30, captured at tunnel banking
}

------------------------------------------------------------------ save data (PlayerData_v1, schemaVersion 2)
export type PantryItem = {
	kind: PickupKind,         -- Snack | Ingredient | Crate (gadgets go to season.gadgets, keys never banked)
	itemId: string,
	crewBonus: number,        -- captured at tunnel banking
	contents: { string }?,    -- Crate only: rolled SnackIds
	value: number?,           -- Kitchen treats only (baked value); others read value from config
}

export type DenBlock = {
	denLevel: number,                 -- 0..12
	bagLevel: number,                 -- 0..25
	shelves: { [string]: string },    -- "<pid>:<slot>" -> SnackId (runtime ShelfSlot of a placed shelf)
	pantry: { PantryItem },           -- max Constants.PANTRY_MAX
	jarCrumbs: number,                -- uncollected Crumb Jar (never raidable)
}

export type SafeData = { tier: SafeTier, crumbs: number, items: { PantryItem } }
export type GadgetItem = { type: GadgetType, rarity: Rarity, gid: string }
export type KitchenBatch = { recipeId: string, readyAt: number, outValue: number }

export type SeasonBlock = {           -- everything here resets weekly (SPEC §4.8)
	seasonId: number,
	crumbs: number,                   -- DERIVED cache: Banked total = looseCrumbs + Σ safes[].crumbs
	looseCrumbs: number,              -- Banked, raidable pile
	crumbsEarned: number,             -- gross UNBOOSTED earned this season (Leftovers, LB, milestones)
	hibernates: number,
	den: DenBlock,
	catches: number, goldenFinds: number,
	milestonesClaimed: { [string]: boolean },
	safes: { [string]: SafeData },    -- pid -> safe contents
	rides: { owned: { [string]: boolean }, readyAt: { [string]: number } },  -- Crumb tiers; Starter implicit
	gadgets: { items: { GadgetItem }, equipped: string },                   -- max 6; equipped = gid or ""
	tools: { scannerTier: number, scannerCharge: number, nibblePicks: number, whisk: boolean },
	denGear: { [string]: number },    -- owned functional build items (shelf, oven, safe_*, trap_*, stash_*)
	charms: { Green: boolean, Purple: boolean, Gold: boolean },
	kitchen: { [string]: KitchenBatch },  -- oven pid -> batch
	raids: { cooldownUntil: number, recent: { number } },  -- den-side successful raid timestamps (unix)
}

export type Settings = {
	reducedMotion: boolean, musicVolume: number, sfxVolume: number,
	showKeyHints: boolean, easyNibble: boolean,
}

export type SnackPassState = {
	chapterId: number, xp: number, level: number, premium: boolean,
	claimedFree: { [string]: boolean }, claimedPremium: { [string]: boolean },
}

export type DenLayout = { v: number, nextPid: number, items: { string } }   -- item = "pid,itemId,x,y,z,r,layer"
export type FurnitureOwned = { count: number, boughtSeason: { number } }

export type PermanentBlock = {        -- never reset by Season or Hibernate
	snoozeStars: number,
	shinyCaps: number,
	snackBook: { [SnackId]: number },
	cosmetics: { [CosmeticId]: boolean },
	equipped: { [string]: CosmeticId },
	species: Species,
	trapsUnlocked: { [string]: boolean },
	rangerRank: number, rangerXp: number,
	snackPass: SnackPassState,
	giftedPasses: { [string]: boolean },
	giftTokens: { [string]: number },
	seasonBadges: { [string]: boolean },
	tutorialStep: number, tutorialDone: boolean, firstHaulPaid: boolean,
	starterSackBought: boolean,
	invitedByUserId: number, inviteRewardClaimed: boolean,
	lastDailyDay: number, lastVipDailyDay: number, lastDenClubDay: number,
	settings: Settings,
	gumdrops: number,
	pawXp: number,
	power: { [string]: number },
	rangerBadge: number,
	-- v2
	denLayout: DenLayout,
	furniture: { [string]: FurnitureOwned },
	robuxRides: { [string]: boolean },   -- rideKey -> true (mirror of pass ownership + gifts)
	skins: { [string]: boolean },
	cityVisits: number,
	denUnlocked: boolean,                 -- first den unlock at the end of the tutorial heist; needed to enter The Hollow
}

export type CarryBlock = {            -- autosaved in Crumbton; never applied in The Hollow
	status: CarryStatus,
	items: { CarryItem },
	pocketCrumbs: number,
	keys: { KeyColor },
	heatPts: number,
	lastPos: { x: number, z: number },
	pendingUntil: number,             -- unix; Pending carry expires
	saddle: { CarryItem },
}

export type TravelTicket = { ticket: string, toPlace: PlaceKind, intent: TravelIntent, crewId: string, at: number }

export type ProfileMeta = {
	schemaVersion: number,            -- 2
	createdAt: number, lastOnlineAt: number, lastSaveAt: number,
	purchaseIds: { string },
	giftIds: { string },
	travel: TravelTicket?,
	appliedRaidIds: { string },       -- ring buffer (100) for DenRaidLedger_v1 idempotency
}

export type PlayerProfile = { meta: ProfileMeta, season: SeasonBlock, permanent: PermanentBlock, carry: CarryBlock }

------------------------------------------------------------------ client views
export type PlayerSnapshot = {
	serverTime: number,
	placeKind: PlaceKind,
	season: SeasonBlock,
	permanent: PermanentBlock,
	carry: CarryBlock,
	ownedPasses: { [string]: boolean },
	denClubActive: boolean,
	plotIndex: number,
}
export type DataDelta = { path: { string }, value: unknown }

export type CatalogEntry = {
	key: ProductKey, kind: "Pass" | "Product" | "Subscription",
	assetId: number | string,
	owned: boolean, eligible: boolean,
	giftKey: ProductKey?,
}
export type ShopCatalog = { entries: { CatalogEntry }, promptsAllowed: boolean }

export type SellResult = { crumbs: number, sold: number, newBalance: number, wallet: Wallet }
export type UpgradeResult = { kind: UpgradeKind, newLevel: number, newBalance: number }
export type RoleSwapResult = { role: Role, queuePosition: number }
export type HibernateResult = { snoozeStars: number, shinyCaps: number }

------------------------------------------------------------------ remote payloads (client -> server)
export type GrabPickupPayload = { phase: HoldPhase, pickup: Model }
export type DropSnackPayload = { uid: string? }
export type SellSnacksPayload = { venue: SellVenue, indices: { number }? }   -- carried indices (city) or pantry indices (Market)
export type DisplaySnackPayload = { pantryIndex: number, pid: number, slot: number }
export type RemoveDisplayPayload = { pid: number, slot: number }
export type UpgradePayload = { kind: UpgradeKind }
export type PlaceTrapPayload = { pid: number, trapType: string }
export type RaidGrabPayload = { phase: HoldPhase, target: Instance, kind: RaidHaulKind }
export type TargetPayload = { target: Player }
export type HoldTargetPayload = { phase: HoldPhase, target: Player }
export type HandOffPayload = { phase: HoldPhase, target: Player, uid: string? }
export type BubbleShotPayload = { direction: Vector3 }
export type HidePayload = { spot: Model? }
export type ReturnSnackPayload = { pickup: Model }
export type PingPayload = { pingType: PingType, position: Vector3 }
export type EmotePayload = { emoteId: CosmeticId }
export type CrewRespondPayload = { inviteId: string, accept: boolean }
export type RidePayload = { action: "Spawn" | "Dismount", rideId: string }
export type TutorialStepPayload = { step: number }
export type ClaimPayload = { kind: ClaimKind, id: string }
export type PurchasePayload = { key: ProductKey, giftTo: Player? }
export type SendGiftPayload = { passKey: PassKey, target: Player }
export type EquipPayload = { slot: CosmeticSlot, itemId: CosmeticId }
export type CapShopPayload = { itemId: CosmeticId }
export type RoleSwapPayload = { to: Role }
export type SetSpeciesPayload = { species: Species }
export type SaveSettingsPayload = { settings: Settings }
export type RewardedAdPayload = { placement: "DoubleHaul" }
export type SpendGumdropsPayload = { sku: string }
export type SpendGumdropsResult = { ok: boolean, newGumdrops: number, reason: string? }
export type PowerTarget = Species | "Ranger"
export type UpgradePowerPayload = { target: PowerTarget }
export type UpgradePowerResult = { ok: boolean, newLevel: number, pawXp: number, gumdrops: number, reason: string? }
-- v2
export type ToggleBandanaPayload = { up: boolean }
export type AttackPayload = { power: PowerId, direction: Vector3, target: Player?, phase: AttackPhase? }
export type TravelPayload = { route: TravelRoute }
export type TravelRespondPayload = { inviteId: string, accept: boolean }
export type NibblePayload = { phase: "Begin" | "Tap" | "Cancel", door: Model }
export type DoorPickPayload = { door: Model }
export type GadgetBuyPayload = { sku: string }
export type GadgetSellPayload = { gid: string }
export type GadgetCraftPayload = { gids: { string } }
export type EquipGadgetPayload = { gid: string }
export type BuyRidePayload = { rideId: string }
export type OpenCratePayload = { pantryIndex: number }
export type KitchenStartPayload = { pid: number, recipeId: string, pantryIndices: { number } }
export type KitchenCollectPayload = { pid: number }
export type SkipOvenPayload = { pid: number }                              -- D5 = B: Gumdrop skip (PvE only)
export type SkipOvenResult = { gumdrops: number, newGumdrops: number }
export type BuildModePayload = { on: boolean }
export type BuildPlacePayload = { itemId: string, x: number, y: number, z: number, r: number }
export type BuildMovePayload = { pid: number, x: number, y: number, z: number, r: number }
export type BuildRemovePayload = { pid: number, sell: boolean }
export type BuyBuildItemPayload = { itemId: string, qty: number }
export type SafeMovePayload = { pid: number, crumbs: number?, pantryIndex: number?, slot: number? }
export type SafeCrackPayload = { phase: HoldPhase, safe: Instance }   -- runtime Safe part (tag Safe)
export type InstallCharmPayload = { color: KeyColor }
export type PendingCarryPayload = { choice: "Resume" | "Abandon" }

------------------------------------------------------------------ remote payloads (server -> client)
export type ZoneStatePayload = { zoneId: ZoneId, state: ZoneState, nextStateAt: number }
export type GoldenPayload = {
	phase: "Warning" | "Spawned" | "Grabbed" | "Delivered" | "Returned" | "Expired",
	zoneId: ZoneId, position: Vector3, at: number, byUserId: number,
}
export type CaughtPayload = { catcherUserId: number, returnedCount: number, penUntil: number }
export type PayoutPayload = { source: PayoutSource, amount: number, newBalance: number, wallet: Wallet }
export type ToastPayload = { code: string, args: { [string]: string | number }? }
export type PingBroadcastPayload = { fromUserId: number, pingType: PingType, position: Vector3 }
export type EmoteBroadcastPayload = { fromUserId: number, emoteId: CosmeticId }
export type CrewInvitePayload = { inviteId: string, fromUserId: number, expiresAt: number }
export type SnackRushPayload = { activeUntil: number, buyerUserId: number }
export type SeasonPayload = { seasonId: number, endsAt: number, rolledOver: boolean }
export type RadarBlip = { userId: number, position: Vector3, kind: "Alarm" | "Whistle" | "Squeaker" | "Heat", untilAt: number, radius: number }
export type EffectPayload = { effect: string, position: Vector3, userId: number }
-- v2
export type TravelPhase = "Boarding" | "Teleporting" | "Failed" | "Retry" | "Lobby" | "Banked"
export type NotifyTravelPayload = { phase: TravelPhase, reason: string?, boardingEndsAt: number?, banked: { [string]: number }? }
export type TravelInvitePayload = { inviteId: string, fromUserId: number, expiresAt: number }
export type NibbleNotifyPayload = {
	door: Model, startAt: number, period: number, windowDeg: number, tapsNeeded: number, progress: number,
	result: ("Open" | "Miss" | "Cancel")?,
}
export type ScanMark = { kind: string, position: Vector3, tier: string? }
export type ScanPayload = { untilAt: number, marks: { ScanMark } }   -- `until` is a Luau keyword
export type RaidAlertPhase = "DoorJiggle" | "DoorOpen" | "SafeCrack" | "Taken" | "Booped"
export type RaidAlertPayload = { plotIndex: number, raiderUserId: number, phase: RaidAlertPhase, endsAt: number?, rushHome: boolean? }
export type KOPayload = { byUserId: number, dropped: number, respawnAt: number, respawnKind: RespawnKind }
export type HitPayload = { attackerUserId: number, targetUserId: number, power: PowerId, amount: number, position: Vector3 }

return {}
```

### 2.2 `Shared/Constants.luau` (verbatim)

```lua
--!strict
-- Tuning numbers from SPEC v0.4 (CONTRACTS v2 §2.2). Tune only here.
-- Removed in v2: DROP_FRACTION, SCURRY_*, POST_RAID_LOCK (replaced by RAID_COOLDOWN).
local Constants = {
	CONTRACT_VERSION = 2,
	SCHEMA_VERSION = 2,

	-- movement (SPEC §2, §3.4)
	CRITTER_BASE_SPEED = 18, LOAD_SLOW_TO_FULL = 0.30, LOAD_SLOW_OVER = 0.30,
	RANGER_WALK = 17, RANGER_SPRINT = 22, SPRINT_TIME = 3, SPRINT_COOLDOWN = 6,
	BAG_BASE = 6, BAG_PER_LEVEL = 2, BACKPACK_MULT = 1.5, HEAD_STACK_SACK_AT = 10,
	TIPTOE_SPEED = 8,

	-- critter actions
	GRAB_HOLD = 0.3, CRATE_HOLD = 1.5, HIDE_MAX = 6, HIDE_COOLDOWN = 10, POP_HOLD = 1, HANDOFF_HOLD = 0.5,
	RAID_HOLD = 2, STASH_HOLD = 3, BOOP_RANGE = 6, NEWBIE_GLOW = 120, NEWBIE_VISITS = 3,

	-- teams / bandana (SPEC §2.1)
	BANDANA_UP = 0.75, BANDANA_DOWN = 1.5, BANDANA_CD = 5, BANDANA_CALM = 15,

	-- heat (SPEC §2.5)
	HEAT_MAX = 100, HEAT_START_SOLO = 40, HEAT_DECAY_PER_S = 0.5, HEAT_SELL = { 1.0, 1.1, 1.25, 1.45, 1.7 },
	HEAT_BOUNTY_STEP = 0.15,
	HEAT_GAIN = {
		Common = 2, Rare = 4, Epic = 8, Legendary = 16, Ingredient = 1, Key = 2, Crate = 6, Gadget = 4,
		SqueakPad = 10, NightLight = 6, NibbleMiss = 2, NibbleOpen = 3,
		KOBandit = 6, KOCivilian = 10, KORanger = 12, Raid = 10,
	},
	-- radar cadence per Heat level: { interval s, fuzz radius studs } (0 = sensor pings only)
	HEAT_RADAR = { { 0, 0 }, { 0, 0 }, { 20, 40 }, { 10, 25 }, { 3, 12 } },

	-- combat (SPEC §2.6)
	MAX_HEALTH = 100, REGEN_PER_S = 5, REGEN_DELAY = 6, KO_DIZZY = 3, RANGER_RESPAWN = 5, IFRAMES = 4,
	SPAWN_PROTECT_TIME = 10, SPAWN_PROTECT_RADIUS = 20, NO_COMBAT_RADIUS = 15, DEN_DOOR_PROTECT = 12,
	ATTACK_RATE_MAX = 6, MELEE_CONE_DEG = 120, NET_HP_THRESHOLD = 40, KO_BOUNTY_FRACTION = 0.6, BOUNTY_CAP = 2000,
	KO_FARM_WINDOW = 180, KO_FARM_MAX = 2, BOLT_HOLD = 0.4, DASH_WINDUP = 0.25, DASH_HIT_RADIUS = 3.5,
	HOT_DAMAGE_WINDOW = 20,

	-- heist depth (SPEC §3.6)
	NIGHTLIGHT_TRIP = 0.4, NIBBLE_PERIOD = 1.6, NIBBLE_WINDOW = 60, NIBBLE_WINDOW_EASY = 90,
	NIBBLE_PING_CLAMP = 0.15, DOOR_OPEN = 20, ALERT_TIME = 30, SCAN_TIME = 8, CRATE_WEIGHT = 6, CRATE_DOCK_MULT = 1.3,

	-- travel (SPEC §1.1)
	TRAVEL_TICKET_TTL = 120, TELEPORT_RETRIES = 3, PARTY_WINDOW = 10, BOARDING = 3, PENDING_CARRY = 300,
	HOT_RADIUS = 60, HOT_WINDOW = 20, TUNNEL_SLIDE = 1, TRAVEL_INVITE_TIME = 5, TRAVEL_INVITE_RANGE = 20,
	TROLLEY_PAD_RANGE = 8,
	CITY_MAX_PLAYERS = 30, HOLLOW_PLOTS = 20, DISTRICT_SIZE = 5, DISTRICT_BONUS_EACH = 0.05, DISTRICT_BONUS_MAX = 0.20,

	-- rides (SPEC §3.8)
	RIDE_RESPAWN = 60, SADDLE_SLOW = 0.15, RIDE_KNOCKOFF_DMG = 25, RIDE_KNOCKOFF_WINDOW = 2,
	OSTRICH_SPEED = 34, OSTRICH_GALLOP = 40, GALLOP_TIME = 3, GALLOP_CD = 10,
	RIDE_SPAWN_RANGE = 15, LOAD_RANGE = 6, LOAD_HOLD = 1,

	-- ranger kit
	NET_RANGE = 8, NET_COOLDOWN = 1.2,
	BUBBLE_RANGE = 40, BUBBLE_SPEED = 60, BUBBLE_TIME = 2.5, BUBBLE_COOLDOWN = 6,
	WHISTLE_RADIUS = 30, WHISTLE_REVEAL = 3, WHISTLE_COOLDOWN = 20,
	PEN_EXIT_NO_NET = 15, RANGER_CAP_FRACTION = 0.30, ROLE_SWAP_COOLDOWN = 60, ROLE_SWAP_ANIM = 3,
	COFFEE_RADIUS = 25, COFFEE_TIME = 20, BEACON_PAY = 15, BEACON_COOLDOWN = 60,
	ON_PATROL_MOVE = 60, ON_PATROL_WINDOW = 30, STREAK_RESET = 180,

	-- arrest / pen
	PEN_TIME = 15, FRESH_START = 5, DROPPED_LIFETIME = 20, RETURN_FRACTION = 0.20,

	-- zones / golden
	ZONE_OPEN = 210, ZONE_CLOSING = 30, ZONE_RESTOCK = 60,
	GOLDEN_TICK = 300, GOLDEN_CHANCE = 0.25, GOLDEN_PITY = 900, GOLDEN_WARNING = 10,

	-- den / economy
	PANTRY_MAX = 40, SHELF_CAP = 20, BASEMENT_SHELVES = 6, TRAP_SLOT_CAP = 8, SAFE_SHELVES = 2, SHELF_SLOTS = 3,
	INCOME_RATE = 0.0004, OFFLINE_FRACTION = 0.25, OFFLINE_CAP = 8 * 3600,
	RAIDABLE_DEN_LEVEL = 3, DOOR_LOCK = 60, DOOR_LOCK_COOLDOWN = 180,
	HIBERNATE_DEN_LEVEL = 8, HIBERNATE_BASE = 40000, HIBERNATE_GROWTH = 2.5, HIBERNATE_CRUMBS_AFTER = 150,
	LEFTOVERS_FRACTION = 0.05, LEFTOVERS_CAP = 10000,
	CREW_MAX = 4, CREW_BONUS_EACH = 0.10, CREW_BONUS_MAX = 0.30, CREW_RANGE = 60,
	FRIEND_BONUS_EACH = 0.10, FRIEND_BONUS_MAX = 0.20, GOLDEN_ASSIST_RANGE = 30, GOLDEN_ASSIST = 0.10,
	GADGET_INVENTORY = 6, NIBBLE_PICKS_MAX = 10,

	-- raids / safes / build / kitchen (SPEC §5)
	RAID_COOLDOWN = 600, RAID_MAX_PER_HOUR = 3, RAID_DOOR_OPEN = 25, RAID_LOCKOUT = 30, LOOSE_GRAB_FRACTION = 0.10,
	LOOSE_GRAB_MIN = 50, LOOSE_GRAB_MAX = 3000, WHISK_RANGE = 4, CHARM_PICKS = { 1, 2, 3 }, CHARM_CRACK = { 10, 20, 30 },
	DOOR_PICK_TIME = 3, DOOR_RANGE = 6, SAFE_RANGE = 8, RAID_ALERT_LOCK = 30,
	BUILD_GRID = 1, BUILD_ROT_STEPS = 8, BUILD_OPS_PER_S = 5, LAYOUT_MAX_BYTES = 12288, BUILD_ITEM_MAX = 200,
	BUILD_BASEMENT_ITEMS = 40, COZY_BUDGET = 3000, SAFE_FRONT_CLEAR = 3, BUILD_SELL_BACK = 0.5,
	KITCHEN_TIME = 1800, KITCHEN_MULT = 2.5,

	-- season (SPEC §4.8): Season 1 epoch = Mon 2026-01-05 17:00:00 UTC
	SEASON_EPOCH = 1767632400, SEASON_LENGTH = 7 * 86400,

	-- persistence
	AUTOSAVE_INTERVAL = 60, LEADERBOARD_WRITE_INTERVAL = 120, RING_BUFFER = 100,

	-- server-side validation slack
	RANGE_SLACK = 2.0,
	HOLD_SLACK = 0.05,

	-- implementation numbers (lead-scripter)
	GRAB_RANGE = 6, SELL_RANGE = 12, STATION_RANGE = 12, SHELF_RANGE = 20, JAR_RANGE = 10,
	HIDE_RANGE = 6, RETURN_RANGE = 8,
	MIN_WALK_SPEED = 6,
	DASH_DISTANCE = 14, DASH_TIME = 0.35,
	BOUNTY_REPEAT_WINDOW = 60,
	ALARM_TRIP_RANGE = 6, RADAR_ALARM_TIME = 10, RADAR_MAX_BLIPS = 12, RADAR_HZ = 4,
	BEACON_RANGE = 10, SALARY_TICK = 10, MEDIAN_WINDOW = 600,
	EFFECT_RANGE = 150, NOTIFY_RANGE = 80,
	GLOBAL_RATE = 30, STRIKE_KICK = 200, MAX_STRING = 64, MAX_ARRAY = 40,
	SPEED_AUDIT_HZ = 4, SPEED_AUDIT_TOLERANCE = 1.25, SPEED_AUDIT_EXTRA = 3,
	BUILD_COORD_MAX = 256,
}
return table.freeze(Constants)
```

### 2.3 Config modules (v2)
| Module | Shape | Source |
|---|---|---|
| `Places` | `{ City, Hollow, Assets }` place ids | §1 |
| `Powers` | `PawSwipe {12 dmg, 6 studs, 0.6 s, knockback 2}`, `ChargeDash {18, 14 studs in 0.35 s, 8 s}`, `EnergyBolt {15, 50 studs @ 80/s, 3 s, hold 0.4}` | SPEC §2.6 |
| `Gadgets` | `Types[GadgetType]` stats, `Rarity` ×dmg/×cd (1.0/1.1/1.2/1.3, 1/0.95/0.9/0.85), `BuyBack`, `CraftCost`, `Shop` skus (`gadget_<Type>_Common/Rare`, `nibble_pick`, `wiggle_whisk`, `scanner_pocket`) | SPEC §2.7, §3.6 |
| `Rides` | `Rides[rideId] = {tier, speed, saddle, price, denLevel, kind = Starter/Crumb/Robux/Ranger, passKey?}`, `ByTier`, `MaxTier = 5` | SPEC §3.8, §6.4 |
| `Ingredients` | `Ingredients[id] = {tier, value, weight}`, `Crates[crate_t1..3] = {zoneTier, weight 6, snacks 5}` | SPEC §3.6, §4.2 (crate defs live here, not in `Snacks`, so Snacks stays a pure SnackDef map) |
| `Recipes` | 6 treats `{tier, weight}` | SPEC §5.5 |
| `Safes` | `CookieTin/PantrySafe/VaultBox {itemId, capacity, slots, protectedShare, protectedItems, raidCap, crackTime}` | SPEC §5.3 |
| `Charms` | `Green/Purple/Gold {price, denLevel, picks, crack}` | SPEC §5.3 |
| `Scanner` | tiers 1..3 `{tradeUpCost, charges, radius, showsCrates, showsGolden}` | SPEC §3.6 |
| `BuildItems` | `Items[id] = {category, layer, size{x,y,z}, cozyPoints, currency Crumbs/Gumdrops, price, functional, safeTier?, trapType?}`, `OvenCap/SafeCap/StashCap/SafeUnlock` | SPEC §4.3, §5.4 |
| `Zones` | adds `gadgetOdds` (T1 C80/R20, T2 C55/R35/E10, T3 C35/R40/E20/L5) | SPEC §2.7 |
| `Transform` (2026-12-06, C7) | `HoldSeconds` 1.5, `BackHoldSeconds` 1.5 (0 = no hold back to Civilian), `TickSeconds` 0.1, `MaxMoveStuds` 0 (off), `CancelOnDamage` true, `LegacyBandanaForPlayers` false (parked toggle), `Clip` "cheer" (TODO dedicated transform clip) | owner feedback #2 C7 |
| `Monetization` | adds Robux ride passes `Ride_* {id = 0, giftProduct, matchesTier, rideId}`, their `Gift_Ride_*` products, `Skin_*` products (grant `{kind = "Skin", skinId}`) | SPEC §6.3–6.4 |

`Formulas` adds: `heatLevel`, `heatSellMult`, `heatBountyMult`, `bounty`, `bountyPayout`, `denRideTier`, `rideStats`, `rideSpeed`, `rarityMult`, `nextRarity`, `districtBonus`, `round5`, `kitchenValue`, `crackTime`, `doorPicks`, `looseGrab`, `buildItemCap`, `functionalCap`.

---

## 3. Remotes

Defined in `Shared/Remotes.luau`; instances in `ReplicatedStorage.Remotes` (created at runtime by `Main`). RE = RemoteEvent, RF = RemoteFunction, URE = UnreliableRemoteEvent.

### 3.1 Server pipeline (`RemoteGuard.onEvent` / `onInvoke`) — unchanged from v1
1. Profile loaded, else drop (RF `{ok=false, err="DataNotLoaded"}`).
2. Payload validated field by field (`V.num/int/bool/str/enum/vec/dir/tagged/taggedAny/player/intList`); fail → drop + strike (RF `BadPayload`).
3. Per-remote token bucket (rate below, burst 2×) + 30 req/s global; over → drop + strike (RF `RateLimited`). > 200 strikes/min → friendly kick, never a ban.
4. Handler re-validates game rules; failure = no state change (+ `NotifyToast` code where useful). RF errors → `Unavailable`.

RF results are `Result<T>` = `{ok = true, data}` or `{ok = false, err: ErrorCode, reason = err}` unless a row says otherwise. Hold actions (`phase`): server records `Begin`, `Complete` succeeds only on the same target after the server-timed hold (− `HOLD_SLACK`), `Cancel`/state change clears. Ranges: server HRP vs target pivot, `+ RANGE_SLACK` (2).

Feature not built yet → `RemoteGuard.stubEvent/stubInvoke` (RF answers `Unavailable`). In Crumbton the Hollow-only RFs are stubbed so clients never hang.

### 3.2 Client → server

| Remote | Kind | Payload | Rate | Where | Server validation | Response |
|---|---|---|---|---|---|---|
| `RequestGrabPickup` | RE | `{phase: HoldPhase, pickup: Model}` (tag `Pickup`) | 4 | City (+Hollow raid hauls are given, not grabbed) | Team Bandit; state Free/Immune; not mounted; pickup free, not reserved for another; zone not Restocking + unlocked; ≤ 6+2 studs; hold 0.3 s (Crate 1.5 s); weight ≤ capacity; 1 key per color; 1 crate | Carried (CrumbPouch → Pocket Crumbs); Heat gain; `Pickup` attrs |
| `RequestDropSnack` | RE | `{uid: string?}` (nil = top) | 2 | both | carrying that uid | spills as dropped pickup (20 s) |
| `RequestHandOff` | RE | `{phase, target: Player, uid?}` | 2 | City | TODO (CrewService) | |
| `RequestReturnSnack` | RE | `{pickup: Model}` | 4 | City | Ranger; pickup `IsDropped`, in world; ≤ 8+2 | removed; 20 % value Banked (`ReturnBonus`) |
| `RequestPendingCarry` | RF | `{choice: "Resume"\|"Abandon"}` | 0.2 | City | `carry.status == "Pending"`, not expired | Resume: items + keys + saddle back as carried, Bandit, at nearest `RespawnPoint` to `lastPos`, 5 s spawn protection |
| `RequestSellSnacks` | RF | `{venue: SellVenue, indices: {int}?}` | 1 | per venue | `SnackSwapCart`/`CrateDock`: City, Bandit, not mounted, ≤ 12 studs of the tag, indices = carried-list indices of Snacks (cart) / Crates (Dock), nil = all. `HollowMarket`: Hollow, ≤ 12 studs, pantry indices. Blocked while KO/InPen/Traveling/Bubbled/Hidden | `Result<SellResult>` (`wallet` Pocket or Banked) + `NotifyPayout`; first ever sale adds FirstHaul +55 (Pocket) and unlocks the den (stopgap until TutorialService) |
| `RequestUpgrade` | RF | `{kind: "Bag"\|"Den"}` | 2 | Hollow | not max; Banked ≥ cost (Loose then Safes) | `Result<UpgradeResult>` |
| `RequestHibernate` | RF | `{}` | 0.2 | Hollow | Den ≥ 8; Banked ≥ H(n) | `Result<HibernateResult>`; Loose = 150, Safe crumbs 0, shelves → Pantry; rides/gadgets/safes/charms/furniture kept |
| `RequestSpendGumdrops` | RF | `{sku}` | 2 | both | §8b (unchanged) | `SpendGumdropsResult` |
| `RequestUpgradePower` | RF | `{target: Species\|"Ranger"}` | 2 | both | §8c (unchanged) | `UpgradePowerResult` |
| `RequestToggleBandana` | RE | `{up: boolean}` | 1 | **City only** | not Ranger, not KO/InPen/Traveling/Bubbled; cd 5 s; up: Civilian; down: Bandit, carrying nothing (`CarryCount`, Pocket, Keys, `SaddleCount` all 0), outside HeistZones, no damage dealt/taken and not revealed/bubbled for 15 s | server-timed 0.75 s up / 1.5 s down → `Team`; bandana-up sets Heat start (solo 40, crewmate in server / Newbie / Den Lv < 3 → 0) |
| `RequestTransform` | RE | `{action: "start"\|"cancel"}` | 4 | **City only** | **2026-12-06 (C7), replaces `RequestToggleBandana` for real players.** Same rules as the bandana row above (`CritterService.transformCheck`): start up = Civilian, start down = Bandit + the pull-down locks. Server records its own start time; the hold is cancelled by `cancel`, by any rule failing on the 0.1 s tick (KO / Pen / travel / bubble / left the city / carrying / zone / not calm), by damage taken after the start (`Status.sinceDamaged`), or by moving > `MaxMoveStuds` (0 = off). Completes only after `Config/Transform.HoldSeconds` (1.5) / `BackHoldSeconds` (1.5) unbroken | player attrs `TransformStartedAt`, `TransformEndsAt` (server time; 0 = no hold), `TransformTo`; on completion `CritterService.transformCommit` (cd 5 s shared with the bandana, `Team` → outfit via `CritterRig.setOutfit`, Heat start) + effect `transform_bandit` / `transform_civilian`. `RequestToggleBandana` from a real client is ignored while `Config/Transform.LegacyBandanaForPlayers = false` (bots keep it via `RemoteGuard.actAs`) |
| `RequestAttack` | RE | `{power: PowerId, direction: Vector3 (unit), target: Player?, phase: "Tap"\|"Release"?}` | 6 (= global attack cap) | both | §3.4 combat rules; `target` is only a hint; EnergyBolt: `Tap` starts the charge, `Release` fires if held ≥ 0.4 s | server damage → `NotifyHit` (URE), KO → `NotifyKO` |
| `RequestHide` | RE | `{spot: Model?}` (`HideSpot`; nil = leave) | 1 | City | not Ranger; Free/Safe/Immune; not holding a crate or mounted; cd 10 s; ≤ 6+2 | `CritterState = Hidden` ≤ 6 s |
| `RequestPopBubble` | RE | `{phase, target}` | 2 | City | TODO (CrewService) | |
| `RequestRoleSwap` | RF | `{to: Role}` | 0.5 | City | ≤ 12 of `RangerHQ`; not Bandit, carrying nothing; 60 s cd; cap `max(1, floor(0.3 × players))` else queue | `Result<RoleSwapResult>`; `Team`/`Role` after 3 s |
| `RequestNetSwing` | RE | `{target: Player?}` | 2 | City | Ranger, not mounted; cd 1.2 s; target `Team = Bandit`, Free/Bubbled (Hidden only while revealed), not Immune/Newbie/crew, > 15 studs from a `PenExit`, outside no-combat zones, ≤ 8+2, LOS. **Arrest only if Bubbled or Health ≤ 40**, else "wiggle free" (cd spent) | arrest → `PenService` (everything carried returned, Pocket removed, Heat reset, ride home) + bounty × streak Banked |
| `RequestBubbleShot` | RE | `{direction: unit Vector3}` | 1 | City | Ranger; cd 6 s | server projectile 40 studs @ 60; Bandit hit → Bubbled 2.5 s (knocks a rider off) |
| `RequestWhistle` | RE | `{}` | 0.5 | City | Ranger; cd 20 s | Bandits/hidden ≤ 30 studs revealed 3 s |
| `RequestSprint` | RE | `{}` | 1 | City | Ranger; cd 6 s | 22 for 3 s |
| `RequestNibble` | RE | `{phase: "Begin"\|"Tap"\|"Cancel", door: Model}` | 8 | City | **stub (NibbleService TODO)**: Bandit, ≤ 6 of `PantryDoor`, key for colored pantries, server angle at `receiveTime − ping/2` (clamped 0–150 ms) inside the window; damage cancels | `NotifyNibble` |
| `RequestScan` | RE | `{}` | 0.5 | both | Scanner owned, charge ≥ 1, cd 8 s | charge −1; `NotifyScan` to self + crew (City: pickups by tier rules, Squeak Pads, Night-Lights within radius; Hollow: Stashes ≤ 20) |
| `RequestOpenCrate` | RF | `{pantryIndex}` | 1 | Hollow | Bandit; pantry item is a Crate; room for its contents | crate → its rolled snacks (keep crewBonus) |
| `RequestTravel` | RF | `{route: "Trolley"\|"RangerTrolley"\|"TunnelRetry"\|"BackToTown"}` | 0.2 | Trolley: Hollow ≤ 8 of a `TrolleyPad` with matching `Mode`, not raiding/carrying. TunnelRetry/BackToTown: inside `TunnelLobby` | `Result<{boardingEndsAt}>`; 3 s boarding, invites crew ≤ 20 studs, then save + teleport |
| `RequestTravelRespond` | RE | `{inviteId, accept}` | 1 | Hollow | invite exists, addressed to caller, not expired, same crew, ≤ 20 of the pad | joins the party |
| `RequestGadgetBuy` | RF | `{sku}` | 1 | Hollow ≤ 12 `GadgetBurrow` | sku in `Gadgets.Shop`; Den Lv; inventory < 6 / picks ≤ 10 / whisk & scanner not owned; Banked | `Result<{sku}>` |
| `RequestGadgetSell` | RF | `{gid}` | 1 | Hollow ≤ 12 `GadgetBurrow` | owns gid (unequips) | `Result<{crumbs}>` (buy-back, Banked) |
| `RequestGadgetCraft` | RF | `{gids: {string}}` (3) | 0.5 | Hollow ≤ 12 `GadgetBench`/`GadgetBurrow` | 3 owned, unique, same type + rarity, < Legendary; Banked ≥ CraftCost | `Result<GadgetItem>` |
| `RequestEquipGadget` | RE | `{gid}` ("" = none) | 1 | Hollow or Plaza | owned | `GadgetId`/`GadgetRarity` attrs |
| `RequestScannerTradeUp` | RF | `{}` | 0.5 | Hollow ≤ 12 `GadgetBurrow` | full charge, tier < 3, Banked | `Result<{scannerTier}>` |
| `RequestRide` | RE | `{action: "Spawn"\|"Dismount", rideId}` | 0.5 | both | Spawn: owned (Starter; Crumb `season.rides.owned`; Robux `permanent.robuxRides`/pass; Ostrich = Ranger), `now ≥ readyAt`, at own `RideDock` (Hollow) or any `RideGarage` (Ostrich also `RangerHQ`) ≤ 15+2, not in a HeistZone/Plaza, not holding a crate; remount own parked ride ≤ 6 | mounted; `RideId` attr; server WalkSpeed = `rideSpeed` (Robux clamped to Den-unlocked tier) |
| `RequestBuyRide` | RF | `{rideId}` | 0.5 | Hollow ≤ 12 `RideDock`/`UpgradeBoard` | Crumb tier only; Den Lv; not owned; Banked | `Result<{rideId}>` |
| `RequestLoadSaddle` | RE | `{}` | 1 | City | Bandit; own parked ride ≤ 6, not mounted; server-timed 1 s | carried Snacks/Crates/Ingredients → saddlebag up to cap (`SaddleCount/SaddleWeight`) |
| `RequestDisplaySnack` | RE | `{pantryIndex, pid, slot}` | 4 | Hollow | own den, Bandit, ≤ 20 of that `ShelfSlot`; slot empty; pantry item kind Snack; displayed < `shelfCount(DenLv)` | `season.den.shelves["pid:slot"]` |
| `RequestRemoveDisplay` | RE | `{pid, slot}` | 4 | Hollow | own slot ≤ 20; pantry < 40 | back to pantry |
| `RequestCollectJar` | RE | `{}` | 1 | Hollow | ≤ 10 of own `CrumbJar` | Banked (`DenJar`) |
| `RequestPlaceTrap` | RF | `{pid, trapType}` | 2 | Hollow | **stub** (traps are placed as Build items; triggers TODO) | `Unavailable` |
| `RequestDenLock` | RE | `{}` | 0.5 | Hollow | own den; cd 180 s | `ShieldUntil = now + 60` (raids refused) |
| `RequestDoorPick` | RE | `{door: Model}` (`DenDoor`) | 1 | Hollow | raid eligibility (§3.5); `nibblePicks ≥ 1`; ≤ 6+2; server-timed 3 s round (stand-in for the Nibble round); damage or leaving range cancels | −1 pick, progress +1; first round alerts `DoorJiggle`; progress ≥ `PicksNeeded` → door open 25 s for the raider's crew (`DoorOpen`) |
| `RequestRaidGrab` | RE | `{phase, target: Instance, kind: RaidHaulKind}` | 2 | Hollow | eligibility, door open for caller's crew, ≤ 6+2; Shelf (tag `ShelfSlot`, 2 s, never a Safe Shelf) / LoosePile (2 s, `looseGrab`) / Stash (3 s, **TODO**) / Safe → `RequestSafeCrack` | one haul carried (`FromPlotIndex`); owner alert `Taken` |
| `RequestBoop` | RE | `{target: Player}` | 2 | Hollow | caller = owner or owner's crew of the raided plot; ≤ 6+2 | haul returns; crack interrupted; raider 30 s lockout; `Booped` alert |
| `RequestSafeDeposit` / `RequestSafeWithdraw` | RF | `{pid, crumbs: int?, pantryIndex: int?, slot: int?}` | 2 | Hollow | own safe (owned `denGear`), Bandit, ≤ 8+2, capacity / slots, not being cracked | `Result<{crumbs, items}>` |
| `RequestSafeCrack` | RE | `{phase: HoldPhase, safe: Instance}` (tag `Safe`) | 1 | Hollow | raid eligibility, door open for caller's crew, Wiggle Whisk, ≤ 4+2, **owner online anywhere** (D4 = B; Presence), safe not being cracked. `Begin` starts the server timer `crackTime(tier, charms)`; `Cancel` stops; `Complete` ignored | owner + crew alerted at once (`SafeCrack`, cross-server with Rush home); Boop/damage/distance > 4 interrupt; success = Crumb Sack `min(unprotected, raidCap)` + 1 random unprotected item as the haul |
| `RequestInstallCharm` | RF | `{color: KeyColor}` | 0.5 | Hollow ≤ 12 own `DenDoor` | Bandit; one per color; Den Lv; Banked | door `PicksNeeded`/`Charm*` attrs |
| `RequestBuildMode` | RE | `{on: boolean}` | 0.5 | Hollow | on: own plot, Bandit, carrying nothing, no raid in progress/alert in 30 s | `BuildMode` attr |
| `RequestBuildPlace` | RF | `{itemId, x, y, z, r}` ints (|x|,|z| ≤ 256, 0 ≤ y ≤ 256, r 0–7) | 5 | Hollow | Build Mode on, Bandit, own plot, not raid-locked; owned count > placed; inside `BuildVolume`; rotated AABB no overlap on the same layer; `DoorPath` clear (non-Wall); Safes keep 3 studs clear around them; item cap `60 + 10 × DenLv` (≤ 200, +40 Basement), cozy ≤ 3,000, functional category caps; layout ≤ 12 KB | `Result<{pid}>`; safes create `season.safes[pid]` |
| `RequestBuildMove` | RF | `{pid, x, y, z, r}` | 5 | Hollow | same checks excluding itself | `Result<{pid}>` |
| `RequestBuildRemove` | RF | `{pid, sell: boolean}` | 5 | Hollow | safe empty, oven collected, shelf empty; sell: functional → 50 %; furniture → 50 % only if a `boughtSeason` entry is the current Season; Gumdrop items never sold (stored) | `Result<{refund}>` |
| `RequestBuyBuildItem` | RF | `{itemId, qty 1–10}` | 2 | Hollow, Bandit | safe tier unlock; functional category cap on owned count; Crumbs (Banked) or Gumdrops per item | `Result<{itemId, qty}>` |
| `RequestKitchenStart` | RF | `{pid, recipeId, pantryIndices: {int} (3)}` | 1 | Hollow | own placed oven ≤ 8, Bandit, idle; 3 Ingredients of the recipe's tier | `Result<KitchenBatch>`; ready in 30 real min |
| `RequestKitchenCollect` | RF | `{pid}` | 1 | Hollow | `readyAt ≤ now`, pantry space | treat → pantry `{kind = "Snack", itemId = treat_*, value}` |
| `RequestSkipOven` | RF | `{pid}` | 1 | Hollow | own running oven; Gumdrops ≥ `max(2, ceil(minutesLeft / 2))` (D5 = B, PvE only) | `Result<SkipOvenResult>`; `readyAt = now` |
| `RequestPing`, `RequestEmote`, `RequestCrewInvite`, `RequestCrewRespond`, `RequestCrewLeave`, `RequestTutorialStep`, `RequestClaimReward`, `RequestRewardedAd`, `RequestPlayerSnapshot`, `RequestShopCatalog`, `RequestSendGift`, `RequestSetSpecies`, `RequestEquipCosmetic`, `RequestSaveSettings`, `RequestCapShopBuy` | | v1 payloads | v1 | | v1 rules; `RequestPurchase` blocked states = Bubbled/InPen/Hidden/KO/Traveling **+ Bandit in Crumbton**; `RequestSetSpecies` as Civilian or in The Hollow; `RequestSaveSettings.settings` adds `easyNibble: boolean` (optional, default false) | v1; snapshot adds `placeKind`, `carry` |

Removed: `RequestGrabSnack` (→ `RequestGrabPickup`), `RequestScurry` (→ `RequestAttack{power = "ChargeDash"}`).

### 3.3 Server → client

| Remote | Kind | Payload | To |
|---|---|---|---|
| `PlayerDataChanged` | RE | `{DataDelta}` (paths now include `carry.*`) | owner |
| `ZoneStateChanged`, `NotifyGoldenSnack`, `NotifyToast`, `NotifyPing`, `NotifyEmote`, `NotifyCrewInvite`, `SnackRushChanged`, `SeasonChanged` | RE | v1 | v1 |
| `NotifyCaught` | RE | `{catcherUserId, returnedCount, penUntil}` (v1 `droppedCount` renamed: arrest returns everything) | arrested Bandit |
| `NotifyPayout` | RE | `{source: PayoutSource, amount, newBalance, wallet: "Pocket"\|"Banked"}` | owner |
| `NotifyTravel` | RE | `{phase: "Boarding"\|"Teleporting"\|"Failed"\|"Retry"\|"Lobby"\|"Banked", reason?, boardingEndsAt?, banked: {items, value, crumbs}?}` | traveler |
| `NotifyTravelInvite` | RE | `{inviteId, fromUserId, expiresAt}` | crewmates near the pad |
| `NotifyNibble` | RE | `{door, startAt, period, windowDeg, tapsNeeded, progress, result: "Open"\|"Miss"\|"Cancel"?}` | nibbler (NibbleService TODO) |
| `NotifyScan` | RE | `{untilAt, marks: {{kind, position, tier?}}}` (≤ 60; v2 renamed `until` → `untilAt`, a Luau keyword) | scanner + crew |
| `NotifyRaidAlert` | RE | `{plotIndex, raiderUserId, phase: "DoorJiggle"\|"DoorOpen"\|"SafeCrack"\|"Taken"\|"Booped", endsAt?, rushHome?}` | owner + crew (cross-server via MessagingService `SafeAlert_<ownerUserId>`, delivered with `rushHome = true` → client shows a "Rush home" travel button) |
| `NotifyKO` | RE | `{byUserId, dropped, respawnAt, respawnKind: "Town"\|"Den"\|"RangerHQ"}` | KO'd player |
| `NotifyRangerRadar` | **URE** | `{RadarBlip}` ≤ 12, `RadarBlip.kind` adds `"Heat"`, adds `radius` (fuzzy circle; 0 = exact) | Rangers, 4 Hz while any blip is active |
| `NotifyEffect` | **URE** | v1 (effects add `paw_swipe`, `dash_windup`, `energy_bolt`, `gadget_<Type>`, `ko_dizzy`, `bandana_up/down`, `tunnel_banked`, `net_wiggle_free`, `boop`) | ≤ 150 studs |
| `NotifyHit` | **URE** | `{attackerUserId, targetUserId, power, amount, position}` | ≤ 150 studs; cosmetic only |

### 3.4 Combat rules (CombatService)
| Rule | Value |
|---|---|
| Health | attribute `Health`/`MaxHealth` = 100; regen 5/s after 6 s without damage; the Humanoid never dies from combat |
| Who hits whom (City) | Civilian → nobody; Bandit → Civilian/Bandit/Ranger; Ranger → Bandit only. Never crewmates, Newbie Glow, i-frames/spawn protection (≤ 20 studs of the spawn, 10 s), targets KO/InPen/Traveling/Hidden/Immune; attacker not KO/InPen/Traveling/Bubbled/Hidden; both outside no-combat zones (`PlazaSafeZone`, `NoCombatZone`, `TunnelLobby`, `HollowSafeZone`, 15 studs around `PenExit`/`RespawnPoint`/`TrolleyStop`) |
| The Hollow | everyone is a Bandit; any two non-crew players **both inside the `BurrowRing`** (not the hub) may fight; den-door respawn protection |
| Validation | per-power cooldowns (gadget cd × rarity), melee range + 2 slack from server HRP, 120° cone on the server HRP facing, LOS raycast; projectiles + dash simulated on the server; rate 6/s; attacking ends your own i-frames; mounted: Energy Bolt only |
| KO | dizzy 3 s (`KOUntil`, state KO). Civilian: nearest `RespawnPoint`. Bandit (City): all carried loot + Pocket (as a `CrumbPouch`) drop for 20 s, ride goes home (60 s), Heat reset, then KORespawn travel to The Hollow (no den yet → town). Ranger: `RangerHQ` after 5 s. Hollow: own den door as Bandit. All: 4 s i-frames + 10 s spawn protection |
| KO farming | > 2 KOs of the same victim by the same attacker in 3 min → no Heat, no bounty |
| Heat on KO (Bandit attacker, City) | KO Bandit +6, Civilian +10, Ranger +12 |
| Ranger pay | arrest = bounty × streak mult × badge; KO by Ranger = 0.6 × that; Return 20 % |

### 3.5 Raid eligibility
Den Lv ≥ 3; not own/crew den; owner's `season.raids.cooldownUntil` passed and < 3 successful raids in the last hour; Door Lock (`ShieldUntil`) not active; raider inside the `BurrowRing`; raider not Newbie, not in a 30 s lockout, not already carrying a haul; owner past their first 3 city visits. Raids today only target dens whose owner is in the same Hollow server (Away/Snoozing dens need DenLeaseService, TODO). Safes additionally need the owner online anywhere (Presence).

---

## 4. Attributes the client may read

All written by the server only. Client-local attributes are prefixed `Local`.

### 4.1 Player attributes
| Name | Type | Writer |
|---|---|---|
| `Team` | `Civilian`/`Bandit`/`Ranger` | CritterService / RoleService |
| `Role` | `Critter`/`Ranger` (v1 compatibility) | CritterService |
| `CritterState` | `Free/Safe/Hidden/Bubbled/InPen/Immune/KO/Traveling` (`Safe` = in a no-combat zone or the Hollow hub) | CritterService |
| `Health`, `MaxHealth`, `KOUntil`, `IFramesUntil`, `SpawnProtectedUntil`, `ShieldUntil`, `ShieldMult` | number | CombatService / Status |
| `Heat` (1–5), `HeatPts`, `Bounty` | number | HeatService |
| `InCombatUntil` | number (server time; 0 = not in combat) | Status.noteCombat (CombatService damage dealt/taken, RangerService net target / bubble hit, BoundaryService Ranger-chase scan); window `Constants.IN_COMBAT_WINDOW` = 10 s. HUD "In combat N" tag |
| `Crumbs` (Banked), `PocketCrumbs` | number | DataService / EconomyService |
| `CarryWeight`, `CarryCapacity`, `CarryValue`, `CarryCount` | number | PickupService |
| `CarrySlots`, `CarrySlotsUsed` | number (C8 slot model, §8j) | PickupService |
| `CarryingCrate` | bool | PickupService |
| `Keys` | string, comma list of KeyColor | PickupService |
| `PendingCarryUntil` | number (unix; 0 = none) | PickupService |
| `RideId` (mounted ride, "" = on foot), `RideReadyAt`, `SaddleCount`, `SaddleWeight` | | RideService |
| `GadgetId`, `GadgetRarity`, `ScannerTier`, `ScannerCharge`, `NibblePicks` | | DataService (refreshDerived) |
| `BuildMode` | bool | BuildService |
| `RaidingPlot` | number (plot being safe-cracked, 0 = none) | SafeService |
| `Species`, `CrewId`, `DenPlotIndex`, `SnoozeStars`, `RangerRank`, `CatchStreak`, `OnPatrol`, `NewbieUntil`, `PenUntil`, `ImmuneUntil`, `RevealedUntil`, `CoffeeBreak`, `RangerQueuePos`, `Gumdrops`, `PawXp`, `PowerLevel`, `RangerBadge` | | v1 writers (`NewbieUntil`: first 120 s of each of the first 3 city visits) |

`leaderstats`: `Crumbs` (Banked), `Stars`.

### 4.2 Tags & instance attributes (SPEC §8.1 applies; implementation notes)
| Tag | Attributes | Notes |
|---|---|---|
| `Pickup` (runtime, replaces `Snack`) | `Uid, Kind, ItemId, SnackId (Snack only, v1 compat), Tier, Value, Weight, IsGolden, CarrierUserId, ReservedForUserId, IsDropped, FromPlotIndex, DespawnAt, KeyColor, Crumbs, Rarity` | folder `workspace.RuntimePickups` |
| `KeySpawn` / `CrateSpawn` / `IngredientSpawn` / `GadgetSpawn` | `ZoneId` + `KeyColor` / – / `Odds` / `RarityOdds` | one pickup per spawn per restock |
| `BurrowTunnel`, `TunnelLobby`, `TunnelArrival`, `TrolleyPad{Mode}`, `TrolleyStop`, `RespawnPoint`, `PlazaSafeZone`, `NoCombatZone`, `RangerHQ`, `RideGarage`, `RideDock{PlotIndex}`, `SnackSwapCart`, `CrateDock`, `HollowMarket`, `GadgetBurrow`, `GadgetBench`, `UpgradeBoard` | SPEC §8.1 | volumes are BaseParts or Models (PrimaryPart / child `Volume` / bounding box) |
| `DenPlot` | `PlotIndex, District, OwnerUserId, DenLevel, DenState, RaidCooldownUntil, RaidsThisHour, RaidInProgress, ShieldUntil, ShieldReason` | `District` defaults to `ceil(PlotIndex / 5)` |
| `BuildVolume`, `DoorPath` | `PlotIndex` | BaseParts; layout coords are BuildVolume-local, y from the volume floor |
| `DenDoor` | `PlotIndex, PicksNeeded, CharmGreen, CharmPurple, CharmGold, OpenUntil, OpenForCrewId` | Model |
| `PlacedItem` (runtime part) | `PlotIndex, Pid, ItemId, Category, Ghost` | folder `workspace.RuntimeDens.Den_<plot>` |
| `ShelfSlot` (runtime, child of a shelf) | `PlotIndex, Pid, SlotIndex (1–3), SnackId, IsSafeShelf` | |
| `Safe` / `Oven` / `TrapSlot` / `Stash` (runtime parts) | `SafeTier, CrackingByUserId, CrackEndsAt` / `RecipeId, ReadyAt` (unix) / `TrapType, Armed` / – | |
| `CrumbJar`, `LoosePile` | `PlotIndex`, `StoredCrumbs` / `SizeTier` 0–3 | |
| `Ride` (runtime) | `RideId, OwnerUserId, SaddleWeight, SaddleCap, IsRobux` | parked in `workspace.RuntimeRides`, mounted inside the character |

### 4.3 `ReplicatedStorage.ServerState`
v1 attributes plus `PlaceKind` (`City`/`Hollow`/`Assets`), `AllInOne` (bool), `ContractVersion = 2` (`PlaceRole` kept as an alias of `PlaceKind`).

---

## 5. Data

### 5.1 Stores
| Store | Kind | Key | Value | Status |
|---|---|---|---|---|
| `PlayerData_v1` | DataStore (own session lock on UpdateAsync, §5.3) | `u_<UserId>` | `{v = 1, data = PlayerProfile (schemaVersion 2), lock}` | live |
| `Receipts_v1`, `Gifts_v1`, `SeasonMeta_v1`, `LB_*` | | | v1 | live / LB stub |
| `PrivateCodes_v1` | DataStore | `p_<PrivateServerId>` | `{City: code, Hollow: code}` (`ReserveServer` once per place, race-safe UpdateAsync) | live (TravelService) |
| `Presence_v1` | MemoryStore HashMap | `tostring(UserId)` | `{placeRole, jobId, at, offline?}`, heartbeat 30 s, TTL 90 s; on leave only the writing job marks `offline` (TTL 10 s) | live (PresenceService) |
| `DenRaidLedger_v1` | DataStore | `d_<OwnerId>` | `{entries: {{raidId, kind, pid?, slotIndex?, snackId?, crumbs, layoutV, at}}}`, applied once via `meta.appliedRaidIds` | planned (DenLeaseService) |
| `CityServers_v1` / `HollowServers_v1` | MemoryStore SortedMap | JobId | `{players, rangers, freePlots, placeVersion, privateKey}` heartbeat 10 s, TTL 30 s | planned (MatchmakingService) |
| `DenLease_v1` | MemoryStore HashMap | OwnerId | `{jobId, state, at}` TTL 120 s | planned |
| `RaidableDens_v1` | MemoryStore SortedMap | OwnerId | `{denLv, value}` | planned |

MessagingService topics: `SafeAlert_<ownerUserId>` (live: raid/safe alerts to an owner in another server; each server subscribes for its own players), `DenRelease`, `DenLedger` (planned).

### 5.2 Profile v2 (`meta.schemaVersion = 2`) — defaults
Everything in Types §2.1. New fields and defaults:

| Path | Default | Notes |
|---|---|---|
| `meta.travel` | nil | written + `saveAndWait` before every teleport; applied only if `toPlace` = this place and `at` < 120 s; always cleared on load |
| `meta.appliedRaidIds` | `{}` | ring 100 |
| `carry` | `{status = "None", items = {}, pocketCrumbs = 0, keys = {}, heatPts = 0, lastPos = {x = 0, z = 0}, pendingUntil = 0, saddle = {}}` | mirrored live in the City; never applied or banked in The Hollow |
| `season.crumbs` | derived | Banked cache = `looseCrumbs + Σ safes[].crumbs` (`DataService.recomputeBanked`) |
| `season.looseCrumbs` | 0 | |
| `season.den.shelves` | `{}` | map `"pid:slot" → SnackId` (was an array) |
| `season.den.pantry[]` | | `{kind, itemId, crewBonus, contents?, value?}` (was `{snackId, crewBonus}`) |
| `season.den.traps` | removed | traps are Build items |
| `season.safes` | `{}` | `[pid] = {tier, crumbs, items}` |
| `season.rides` | `{owned = {}, readyAt = {}}` | Crumb tiers; `readyAt` server time |
| `season.gadgets` | `{items = {}, equipped = ""}` | max 6 |
| `season.tools` | `{scannerTier = 0, scannerCharge = 0, nibblePicks = 0, whisk = false}` | |
| `season.denGear` | `{}` | owned functional build items |
| `season.charms` | `{Green = false, Purple = false, Gold = false}` | |
| `season.kitchen` | `{}` | `[pid] = {recipeId, readyAt (unix), outValue}` |
| `season.raids` | `{cooldownUntil = 0, recent = {}}` | unix |
| `permanent.denLayout` | `{v = 1, nextPid = 1, items = {}}` | `"pid,itemId,x,y,z,r,layer"` ints, layer 0 Floor / 1 Wall / 2 Surface; ≤ 200 (+40) items, ≤ 12 KB JSON; a failing save keeps the last good layout |
| `permanent.furniture` | `{}` | `[itemId] = {count, boughtSeason = {seasonId...}}` |
| `permanent.robuxRides` | `{}` | `[passKey] = true` |
| `permanent.skins` | `{}` | |
| `permanent.cityVisits` | 0 | +1 per City load |
| `permanent.denUnlocked` | false | required to enter The Hollow (tunnel refuses, Hollow arrival bounces to Crumbton); set by the tutorial end (TODO) — stopgap: first cart sale |
| `permanent.settings.easyNibble` | false | |
| `permanent.codesRedeemed` | `{}` | `[CODE] = times redeemed` (§8e) |

### 5.3 Session lock, load order, saves
Own UpdateAsync session lock (ProfileStore not vendored): `{lock = {jobId, at}}`, foreign lock respected until 120 s stale; load retries 15 × 2 s, then steals. Schema guard: a server never overwrites data with a higher `schemaVersion` (kick "Update available").
Load steps (priority): 5 PassPrefetch → 10 OfflineIncome → 20 SeasonRollover → 30 GiftMailbox + Robux-ride sync → 40 PendingCarry (an `InCity` carry left by a crash becomes `Pending` until `lastSaveAt + 300`; expired pending is cleared) → 50 CityVisits → 60 TravelTicket. Then `ProfileLoaded`: Team (Hollow → Bandit, City → Civilian), Health, plot assignment (Hollow), arrival placement.
Saves: autosave 60 s, `saveAndWait` before every teleport, on leave, on `BindToClose` (shutdown banks everything carried at 100 % first).
On leave (City): shutdown → bank; **hot** (Bandit and damaged/revealed/bubbled in 20 s or a Ranger/hostile Bandit ≤ 60 studs) → KO-style spill; **calm** → `carry.status = "Pending"` for 300 s.

### 5.4 Weekly Season
Clock and steps as v1. Reset list v2: the whole `season` block (Pocket, Loose, Safe crumbs; Bag/Den; shelves; pantry; jar; safes; Crumb rides (D1 = A); gadgets; tools; denGear; charms; kitchen; raids) and the `carry` block (Pending discarded, Heat reset). Kept: everything in `permanent` (Starter + Robux rides, furniture (D3 = A), `denLayout` — functional placements render as free ghost blueprints until re-bought — skins, Stars, Caps, Gumdrops, Paw XP, Power). Leftovers go to Loose Crumbs. Live rollover: carried pickups vanish, rides go home, dens re-render.

### 5.5 Migration v1 → v2 (`DataService` `Migrations[1]`)
`looseCrumbs = crumbs`; every 3 old shelf slots → one `shelf_basic` placement (grid near the BuildVolume centre: `x = -6 + 5·col`, `z = -8 + 3·row`, 4 per row) with its snacks moved to `"pid:slot"`; each old trap → its `trap_*` placement; `denGear` counts those items (so they are owned, not ghosts); pantry → `{kind = "Snack", itemId}`; `denLayout` set; `denUnlocked = true`; then Reconcile fills all new blocks. Legacy placements outside a smaller BuildVolume stay in the layout and render; they can be moved.

---

## 6. Monetization
v1 §6.1–6.2 unchanged (registry ids 0 until created, no prices in config, idempotent `ProcessReceipt`, gifts mailbox). Additions:
- Robux ride passes `Ride_CometKoiCruiser` (matchesTier 1), `Ride_DiscoDachshundLimo` (2), `Ride_ThunderPonyChariot` (3), `Ride_AuroraNarwhalSled` (4), `Ride_StardustAlpacaCoach` (5), each with a `Gift_Ride_*` product. Ownership is mirrored into `permanent.robuxRides` (load + purchase + gift). Stats never exceed the Crumb tier the owner's Den Lv unlocks this Season.
- `Skin_*` products grant `permanent.skins[skinId]` (same stats).
- Gumdrops additionally buy oven skips (`RequestSkipOven`, D5 = B, PvE only).
- Never sold: Health, damage, cooldowns, gadgets/rarity, powers, Heat, keys, picks, whisk, Scanner charges, charms, safes, functional build items, raid/crack time, ride stats above Crumb tiers.
- Prompts blocked while Bubbled, InPen, Hidden, KO, Traveling, or a Bandit in Crumbton.

---

## 7. Anti-exploit checklist (v1 rows still apply; v2 rows)
| Area | Check | Owner |
|---|---|---|
| Tunnel banking | Bank only on server-detected entry with an outside → inside 5 Hz path (step ≤ dash speed × 0.3 + 4); teleport-into-tunnel → loot spills at the last valid position, strike, pushed back | TravelService |
| TeleportData | Ignored; `meta.travel` ticket + age + place check | TravelService |
| Combat | Server-only damage, range/cone/LOS/cooldown/rate, server projectiles + dash, client never reports hits; Civilian attack attempts are struck | CombatService |
| KO farming | > 2× same victim in 3 min: no bounty/Heat; crew/Newbie immune; Civilian KO gives no loot | CombatService, RangerService |
| Arrest | Net needs Bubbled or ≤ 40 HP; everything carried returned server-side | RangerService, PenService |
| Raids | Eligibility + door picks + server-timed hauls; one haul at a time; delivery only into your own DenPlot volume; Boop/KO/drop/leave returns the haul; 30 s lockout | RaidService |
| Safes | Owner online (Presence) required; server crack timer; interrupts on Boop/damage/distance; protected share never taken | SafeService |
| Build | Every placement server-validated; layout size cap; decode failure keeps the last good layout | BuildService |
| Rides | Ownership + `readyAt` server-side; Robux clamp; ride speed only via server WalkSpeed; audit exempt 1 s on mount changes | RideService, MovementService |
| Disconnect | Hot/calm from server-observed flags only | PickupService, CritterService |
| Kitchen skip | Gumdrop price from the server's remaining time; PvE only | KitchenService |

---

## 8. Change log

### v1 (SPEC v0.1), v0.2 (§8b), v0.3 (§8c)
#### 8. Changes vs SPEC v0.1

| # | SPEC | Change | Why |
|---|---|---|---|
| 1 | `GetPlayerSnapshot`, `GetShopCatalog` | Renamed `RequestPlayerSnapshot`, `RequestShopCatalog` | §8 convention: client→server starts with `Request` |
| 2 | `PingBroadcast`, `EmoteBroadcast` | Renamed `NotifyPing`, `NotifyEmote` | Convention: server→client starts with `Notify` or ends `Changed` |
| 3 | — | New remotes: `RequestPurchase`, `RequestSendGift`, `RequestSetSpecies`, `RequestEquipCosmetic`, `RequestSaveSettings`, `RequestCapShopBuy`, `NotifyCrewInvite` | Needed by spec features (server-gated prompts, gifts, species pick, cosmetics, settings, Cap Shop, crew invites) |
| 4 | — | New URE `NotifyRangerRadar`, `NotifyEffect` | Alarm/Whistle map pings and VFX are high-rate and loss-tolerant |
| 5 | Hold actions unspecified | `phase: Begin/Complete/Cancel` on grab, raid, pop, hand-off; server times the hold | Prevents instant-hold exploits |
| 6 | `Snack` attrs | Added `Uid`, `ReservedForUserId`, `IsDropped`, `FromPlotIndex`; `Tier` values fixed | Payload key, tutorial snacks, Return only for dropped snacks, raid tracking |
| 7 | `ShieldReason` | Added `None` | Attribute must always have a value |
| 8 | Player attrs | Added `PenUntil`, `ImmuneUntil`, `RevealedUntil`, `CoffeeBreak`, `RangerQueuePos` | HUD timers, Whistle/Squeaker outline, Coffee Break nudge, Ranger queue |
| 9 | — | `ReplicatedStorage.ServerState` Configuration | Server-wide state (season, Rush, Ranger cap) readable without a remote |
| 10 | §3.5 sell includes crew bonus; §7 measures it at extraction | Pantry items store `crewBonus` captured at the Hollow Gate; friend bonus is measured at sell | Resolves the contradiction |
| 11 | `Receipts_v1` = idempotent record | Idempotency authority is `meta.purchaseIds` inside the profile (atomic with grant); `Receipts_v1` = audit + second check | Separate store can't be atomic with the grant |
| 12 | — | New store `Gifts_v1` mailbox | Gifted items reach targets who leave or are in other servers |
| 13 | `SeasonMeta_v1` holds season | Season computed deterministically from `SEASON_EPOCH`; store is an override only | No DataStore dependency, all servers agree |
| 14 | Shop prices from MarketplaceService | Read **client-side** per viewer; catalog has no prices | Regional and Plus pricing differ per player |
| 15 | Start levels unstated | Bag Lv 0 and Den Lv 0 at start and after reset/Hibernate | Matches "Bag Lv1 costs 100" in the tutorial |
| 16 | Trap cost unclear | Cost = one-time crumb unlock of the trap type (permanent blueprint); placing is free | Matches "blueprints kept, free re-place" |
| 17 | Remotes folder | Created at runtime from `Shared/Remotes.luau` | One registry, no drift with the place file |
| 18 | Leftovers when weeks are skipped | Based on the profile's last played season | Simple and generous; see Q3 |

#### 8b. Changes in v0.2 (owner direction 2026-12-05)
- Paid currency is now **Gumdrops**, stored in `profile.permanent.gumdrops: number` (default 0), never reset by Season. Crumb Bags removed; Q1/Q2 below are resolved.
- New Remote `RequestSpendGumdrops` (RF, client -> server): `{ sku: string }` where sku is a key in `Config/GumdropShop` (cosmetics, Snack Rush, Pass skips, Crumb Boost). Server validates price from config, balance, and rate limit 2/s; returns `{ ok: boolean, newGumdrops: number, reason: string? }`.
- Player Attribute `Gumdrops: number` (server-written) for the HUD.
- Multiplier passes form ladders; server computes `effectiveTier(ladder) = max(tierValue of owned passes in ladder)`, default 1. Ranger median and leaderboards keep using unboosted crumbs.

#### 8c. Changes in v0.3: Critter Power Levels (SPEC §4.9)
- Profile (permanent): `pawXp: number` (default 0), `power: { [Species]: number }` (default 1 each), `rangerBadge: number` (default 1). Never Season-reset.
- Shared config `Config/Power.luau`: arrays `XpCost[1..10]`, `GumdropCost[1..10]` from SPEC table; `SellBonusPerLv = 0.04`, `DenBonusPerLv = 0.03`, `RangerPayPerLv = 0.03`.
- New Remote `RequestUpgradePower` (RF, client -> server): `{ target: Species | "Ranger" }`. Server checks level < 11, `pawXp >= XpCost[lv]`, `gumdrops >= GumdropCost[lv]`, rate limit 2/s; deducts both atomically in the profile; returns `{ ok: boolean, newLevel: number, pawXp: number, gumdrops: number, reason: string? }`.
- Player Attributes (server-written): `PawXp: number`, `PowerLevel: number` (active species), `RangerBadge: number`.
- Power bonuses apply in SellService/DenService only; Ranger median and leaderboard writes use unboosted crumbs. Power must never feed drop or spawn odds.
- Gumdrop grants from play go through one `EconomyService:GrantGumdrops(player, amount, source)` with a per-source daily cap and analytics event, so free earn rates can be tuned live.


#### v1 open questions (kept for reference)
| # | Question | Default until answered |
|---|---|---|
| Q1 | **Crumb Bags sell a currency that resets every Monday.** That's a fairness risk for kids (a purchase vanishing). Options: sell Crumb Bags only as "this week" with clear copy, scale amounts to the current den level, or drop them | Block Crumb Bags from MVP purchase UI until decided; amounts left 0 |
| Q2 | Crumb Bag S–XXL amounts and Starter Sack timing if bought late in a season | 0 / as spec |
| Q3 | Season milestones "10/25/50": units? (thousand crumbs earned? heists?) | Thousand crumbs earned |
| Q4 | Season-start balance for new or low earners: 0 or a 150 floor like Hibernate? | `leftovers` only (can be 0) |
| Q5 | Ride speed, and can a critter ride while carrying snacks? | Ride speed = 24, rides only when carrying 0 snacks |
| Q6 | Server Authority: exact property/API to enable must be pinned from current docs during setup | MovementService audit runs regardless |
| Q7 | "Double this haul": cap and cooldown | Doubles last sell ≤ 120 s old, max 2,000 crumbs, once per 10 min |
| Q8 | Gift when the target leaves before the receipt is processed | Mailbox still delivers (target known); if memo lost, buyer gets a gift token |
| Q9 | Ranger Rank XP curve, and do Rangers trigger Squeak Alarms? | XP curve TBD by game-director; Rangers don't trigger alarms |
| Q10 | Top-100 badge: which boards? | Crumbs and Catches |
| Q11 | Snack Pass 28-day chapter vs 7-day seasons | Chapter = 4 seasons (`chapterId = ceil(seasonId/4)`) |

### v2 (SPEC v0.4)
| # | Change | Why |
|---|---|---|
| 1 | Three places; `PlaceRole` returns `{kind, allInOne, placeIds}`; services per place (§1); `ServerState.PlaceKind` | SPEC §1.1 Q6 = A |
| 2 | Kept one Rojo project shared by both places instead of `city/hollow.project.json` + `src/Places/*` | No place-only scripts exist yet; the sync tool mirrors one project. Split when world scripts arrive |
| 3 | `Team` (Civilian/Bandit/Ranger) is the source of truth; `CritterState` drops `Sneaking`, adds `Free`, `KO`, `Traveling` (`Safe` = no-combat zone) | SPEC §2 |
| 4 | Owner rule "teams by place": Hollow = always Bandit, no bandana there; Civilian only in Crumbton; Hollow combat = any non-crew pair inside the Burrow Ring (replaces the delta's Home Defense matrix); den actions/build/kitchen validate Bandit; no den → no Hollow | Owner decision log, last rows |
| 5 | New combat: Health attribute, powers, gadget slot, KO/respawn per team, `RequestAttack` (+ `phase` Tap/Release for Energy Bolt), `NotifyHit`, `NotifyKO` | SPEC §2.6–2.7 |
| 6 | `Snack` tag → `Pickup` (all kinds); `RequestGrabSnack` → `RequestGrabPickup {pickup}`; `RequestReturnSnack {pickup}`; SnackService → PickupService | SPEC §8 |
| 7 | Arrest returns everything; `NotifyCaught.droppedCount` → `returnedCount`; `DROP_FRACTION` removed | SPEC §2.1 |
| 8 | Pocket vs Banked crumbs; Banked = Loose + Safes; `season.crumbs` kept as a derived cache so v1 HUD paths keep working; `NotifyPayout.wallet` | SPEC §3.7 |
| 9 | Heat 1–5 in `carry.heatPts` (city-only gains; decays as Civilian or in The Hollow), bounty, Heat radar blips (`RadarBlip.kind = "Heat"`, `radius`) | SPEC §2.5, D2 = A |
| 10 | Travel: tunnel banking before teleport, Trolley + invites, KORespawn, Tunnel Lobby; `RequestTravel.route` adds `TunnelRetry`/`BackToTown` (lobby buttons); `NotifyTravel.phase` adds `Banked`; tunnel party = crewmates entering within the 1 s slide (not the full 10 s window, to keep the slide snappy) | SPEC §1.1 |
| 11 | Rides with saddlebags, never lost, 60 s respawn; `RequestRide.rideId`; placeholder chassis | SPEC §3.8, D1 = A |
| 12 | Dens: runtime `ShelfSlot`s of placed shelves keyed `pid:slot`; `RequestDisplaySnack {pantryIndex, pid, slot}`, `RequestRemoveDisplay {pid, slot}`; `RequestPlaceTrap {pid, trapType}` (stub) | SPEC §5.4 |
| 13 | Safes crackable whenever the owner is online anywhere (D4 = B, overrides the delta's "Home only"); `Presence_v1` + `SafeAlert_<id>`; `NotifyRaidAlert.rushHome` | Owner decision D4 = B |
| 14 | Kitchen + `RequestSkipOven` (Gumdrops, `max(2, ceil(min/2))`) | Owner decision D5 = B |
| 15 | Furniture permanent, functional items ghost after reset | D3 = A |
| 16 | `NotifyScan.until` → `untilAt` | `until` is a Luau keyword |
| 17 | `permanent.denUnlocked` (not in the delta) | "no den → no Hollow" rule |
| 18 | Crate defs in `Config/Ingredients.Crates` (delta said `Snacks`) | Keeps `Snacks` a pure SnackDef map iterated by spawners |
| 19 | Remote stubs: unbuilt RFs answer `Unavailable`; Hollow-only RFs stubbed in Crumbton | Clients never hang |

#### 8d. AI players / bots (2026-12-06, SPEC §12)
No new RemoteEvents/RemoteFunctions. Bots send the existing client intents server-side through `RemoteGuard.actAs`.
| # | Change | Notes |
|---|---|---|
| 1 | **Actor abstraction** `Server/Actor.luau`: a bot is a proxy table typed `Player` (fields `Name`, `DisplayName`, `UserId` < 0, `Character`, `Parent`, `CharacterAdded`; methods `Get/SetAttribute`, `GetAttributes`, `GetAttributeChangedSignal`, `FindFirstChild`, `IsA("Player")`, no-op `Kick`). API: `Actor.newBot/setCharacter/removeBot/isBot/all/bots/byUserId/fromCharacter/instanceOf` | Services keep their `Player` signatures; the same rule code runs for players and bots |
| 2 | Rule loops use `Actor.all()` (players + bots): Combat targeting (melee, dash, splash), projectile/bubble hit lookup (`Actor.fromCharacter`), Ranger net + whistle, Ranger cap/count (bots count toward the 30 % cap), Squeak Pad checks, CritterState refresh, `isHot`, MovementService speed refresh, median sell rate, `Util.crewmates`, `Util.characters` (LOS exclusions). Network loops stay `Players:GetPlayers()`. `GetPlayerByUserId` -> `Actor.byUserId` in Pickup/Presence/Raid/Ranger | |
| 3 | `Util.fireClient(remote, player, ...)` replaces every server `FireClient` (skips bots); `Util.isBot` | |
| 4 | `RemoteGuard.actAs(bot, remoteName, payload)` runs the same validator, rate bucket and handler (events in a new thread; invokes return the result). `RemoteGuard.forget`. `V.player` also accepts a live bot proxy (unreachable from clients: remote payloads can't carry the table). Bots never get strikes/kicks | |
| 5 | `DataService.newProfile / addBot / removeBot / isBot`: in-memory bot sessions, **never saved**, no deltas sent, load steps skipped; `ProfileLoaded` / `ProfileReleasing` fire as for players (team, health, heat, carry, den plot) | |
| 6 | `TravelService.botTravel(bot, toPlace, intent)` hook (+ `TravelService.simulateArrival`): bots never `TeleportAsync`. AllInOne: same-map arrival (den door / TrolleyStop, Civilian in the city). Split places: off-map den trip (`BotAway` attribute, upgrades, back at a TrolleyStop) | `EconomyService` upgrade accepts `BotAway` bots |
| 7 | Shop: bots never own passes / Den Club. Presence: bots are online only in their server (no MemoryStore/MessagingService). Economy friend checks false for bots | |
| 8 | New: `Services/BotService.luau` (City + AllInOne), `Shared/Config/Npc.luau`, client `Controllers/BotController.luau` | |
| 9 | Instances: `ReplicatedStorage.Bots.<Name>` (Configuration, all player attributes + `IsBot`, `UserId`, `DisplayName`, `BotTier`, `BotAway`); `workspace.RuntimeNpcs.<Name>` (bot model, ModelStreamingMode Atomic, NetworkOwner server; attributes `IsBot`, `BotUserId`, `BotName`, `Team`, `CritterState`, `AlertUntil` (server time, townsfolk "!")) | Client reads both; VfxController maps negative userIds to bot models |
| 10 | `ServerState` attributes `BotCount`, `BotBrainMs` (EMA per brain tick), `BotPathPerSec`. Workspace attributes (Studio only): `DevBots` (number of extra mixed bots), `BotAutoFill = false` disables auto-fill | |
| 11 | Toast codes `bot_outrun`, `bot_ko` (args crumbs, xp); payouts use source `Reward` with earned = the unboosted amount; diminishing per rolling minute (`Npc.Rewards`) | |
| 12 | Studio DevHook functions: `BotService.devSpawn(kind, player)` (Bandit/Ranger/Civilian/Fighter/Chaser/Raider), `devProfile(name, path, value)`, `devTeleport(name, pos)`, `list()`, `clear()` | Never active on live servers (`RunService:IsStudio()`) |
| 13 | Fix: RaidService delivery tested the 1-stud `PlotBase` slab in 3D, so a haul could never be delivered (players too). Now tests the plot footprint at slab height | Found by bot raids |
| 14 | Graybox: `LoosePile` marker part per den (`PlotIndex`, `SizeTier`), `tools/studio/GrayboxV2Markers.luau` §5 + applied in the gameplay place | Raid "Crumb Sack" target was missing on the map |
| 15 | BotService also runs in **The Hollow place in Studio only** (Main adds it to the Hollow list under `RunService:IsStudio()`; DevBots / `devSpawn` raid tests); auto-fill stays City-only; `devSpawn("Raider")` teleports to its den door in AllInOne or the Hollow place; bots spawn at `TunnelArrival` when the map has no `RespawnPoint` (2026-12-06) | Rotated-den raid play-test in the Hollow place |
| 16 | **Rotated den plots** (The Hollow relayout 2026-12-06): every DenPlot model moves as one rigid CFrame; BuildVolume/DoorPath/DenDoor/LoosePile keep their plot-local offsets. Verified rotation-safe, no code change: BuildService placements are BuildVolume-local (render = `volume.CFrame * offset`, DoorPath transformed into volume space), raid delivery / Util.contains use the part's CFrame (OBB), den-door respawn = DenDoor pivot `* (0, 3, -5)`, bots path to pivots | Owner: spaced-out, varied headings |
| 17 | **Passive toward real players** (owner 2026-12-06, SPEC §12; `Npc.PassiveToPlayers`). BotService only, no rule/service change: bots never pick a real player (`Actor.isBot == false`) as a fight, rob, chase, Bubble, Net or raid target (`chooseFoe`, Ranger perception + target guard, `pickRaidPlot`, witness dispatch: a real grabber only gets a Ranger bot walking over). Retaliation: `CombatService.Damaged` from a real attacker sets `fightBack = true`; the bot hits back at that attacker only for `Npc.RetaliateSeconds` = 15 after the last hit within `Npc.RetaliateRange` = 50 (City Bandit, Ranger bot, Hollow), soft: Paw Swipe + Energy Bolt only, `RetaliateAimErrorDeg` = 22, no lead, `RetaliateAttackGap` = 1.4; Ranger bots never Bubble/Net while hitting back. Drop grace: a Pickup with `IsDropped` whose last grabber (`PickupService.Grabbed`, Uid -> bot?) was not a bot is skipped until `DespawnAt - DROPPED_LIFETIME + Npc.DropGraceSeconds` (8). Flee: City Bandit/Civilian bots walk `FleeDistance` = 45 away from a real player with `HeatService.level >= FleeHeat` (4) within `FleeRange` (35); carrying -> sell/bank. Bot-vs-bot unchanged. Exception (test hooks, Studio only): `devSpawn` Fighter / Chaser / Raider still target their `player`. Hook: `BotService.canTargetRealPlayer(bot, player) -> boolean` (default false), overridable by a Ranger vision module (e.g. net a real player a bot Ranger SAW stealing) | Owner: "bots only attack if you attack them" |
| 18 | **Trail navigation** (The Hollow rebuild). World contract: invisible anchored Parts tagged **`TrailNode`** under `workspace.Interactables.Trails`, attributes **`NodeId`** (number, unique) and **`Links`** (string, comma-separated neighbour NodeIds; both directions listed, BotService also symmetrizes). Nodes every ~30 studs along trails, at the hub (~(24, y, 0)) and at each den gate front (dead ends = den gates). `navTo`: flat distance > `Npc.TrailNavMin` (160) and nodes exist -> A* nearest-node(bot) -> nearest-node(goal) (route cache per node pair, graph rebuilt when the tagged count changes) -> MoveTo node by node (`TrailNodeReach` 6) -> PathfindingService last stretch. Stuck: hop; `TrailStuckLimit` (2) hops in a row -> PathfindingService for `TrailFallbackTime` (4 s), then re-route. Hollow plan `Wander` (`HollowWanderChance` 0.6 when not raiding, or when the map has no Critter TrolleyPad): `HollowWanderLegs` (3) legs to random den gates / the hub node nearest `HollowHubPos`, 2-6 s idle pauses. `Npc.HollowMaxStay` = 240 s (was a hard 150) | 2000 x 1900 stud Hollow, dens 340+ studs apart |
| 19 | Studio DevHooks (timing tests): `BotService.devTravel(name, pos?)` (bot drops its brain and walks to `pos`; nil hands it back), `devTravelTime(name)` -> `{started, arrived, seconds (-1 = walking), trail = "idx/total", left}`, `trailInfo()` -> `{nodes, links, ends}`. `list()` rows gain `trail` ("idx/total") and `travel` (s or -1), keep `pos` and `plan` (`Raid` / `Wander` / `Leave`) | Never active on live servers |
| 20 | **Den discovery + positions (The Hollow, 2026-12-06)**: DenService writes `ReplicatedStorage.ServerState` attributes `DenPos_<PlotIndex>` (Vector3, DenDoor pivot) at start, and player attribute `DiscoveredDens` (comma list of PlotIndex; own den + every den the player came within ~60 studs of this session, server-side). Client `Controllers/DenCompassController.luau` (PlayerGui.DenCompass, Hollow only) shows edge-of-screen pips (round wood sprite + flat `home`/`den` glyph, distance) for the own den and discovered dens only. Raid bounties do not exist yet, so nothing else reveals a den. Rides spawn only at the own den RideDock and KO respawn is the own den door (already true). Ride speed on trails: not done (RideService has no surface hook) | Owner: dens spread over the whole desert |

#### 8e. Redeem codes + UI sounds (2026-12-06)
| # | Change | Why |
|---|---|---|
| 1 | New RF `RequestRedeemCode` `{code: string}` (1-20 chars, else BadPayload strike), rate 0.5/s burst 3 (RemoteGuard). Server upper-cases and strips spaces. Result `{ok=true, data={code, kind, amount, itemId?, text}}` or `{ok=false, err}` with err `InvalidCode` / `CodeExpired` / `AlreadyClaimed` / `RateLimited` / `DataNotLoaded` | Codes tab in the Shop |
| 2 | Server-only table `ServerScriptService/Server/Config/Codes.luau`: `{CODE = {reward = {kind = "Crumbs"/"Gumdrops"/"Cosmetic", amount?, itemId?}, expiresAt?, maxPerAccount = 1}}` (never replicated). Starter code **CRUMBTON** = +250 Crumbs (Banked, seasonal; not counted in crumbsEarned) | Launch code |
| 3 | Profile (additive, DataService defaults/Reconcile): `permanent.codesRedeemed: {[CODE]: count}` default `{}`. Marked before the grant in the same thread; `saveNow` after | Once per account |
| 4 | Feedback: Crumbs via `NotifyPayout` source **`Code`** (new PayoutSource; HUD crumbs pill + toast "Code redeemed!"); Gumdrops/Cosmetic via `NotifyToast` code `code_redeemed` {code, reward}. New ErrorCodes `InvalidCode`, `CodeExpired` | |
| 5 | Client-only: `Controllers/UiSounds.luau` (SoundService.UiSfx SoundGroup, volume = `settings.sfxVolume` via client attribute `LocalSfxVolume`); ids in `Assets/asset_ids.json` "ui_sounds". Shop ScreenGui attribute `DevOpen` (Studio only) opens a tab for device-simulator tests | |

#### 8f. Island edge + swim-out rule (2026-12-06, SPEC §2.10)
| # | Change | Why |
|---|---|---|
| 1 | New core service `BoundaryService` (Main core list after CombatService; active only when PlaceKind = City). Server-only, no new remotes. Coast = `Shared/Config/Island.luau` `outlines` (polygons of {x, z}); a `workspace.IslandOutline` Folder (child per land mass, BaseParts/Attachments ordered by attribute `Order` or numeric Name) overrides it at server start without code changes | Owner: Crumbton is an island; Blender island coast will be dropped in later |
| 2 | Distances outside the outline: current line `swimLimit` 96 (LinearVelocity "ShoreCurrent" on the HRP, Plane mode, 24 studs/s toward the nearest coast point; released < 84; MovementService.exempt while pushed), `hardLimit` 150 (teleport to the beach point, `beachDist` 24). Toast code `current_too_strong` (4 s cooldown) | Kid-safe: no drowning/death |
| 3 | `Status.noteCombat(player, foe?)`, `Status.inCombat`, `Status.lastFoe`, `Status.clearCombat`; player attribute `InCombatUntil` (§4.1). Constants `IN_COMBAT_WINDOW = 10`, `CHASE_RANGE = 30`, `CHASE_CLOSING_SPEED = 6` | "In combat" definition |
| 4 | Swim-out: crossing the current line while `inCombat` and carrying -> `PickupService.dropAll(victim, beachPoint)` (bag + Pocket Crumbs pouch, KO spill, 20 s, anyone), Bandit victim Heat reset, Bandit foe gets KO Heat, signal `BoundaryService.SwamOut {victim, attacker, team, position, dropped, bounty}` -> RangerService pays a Ranger foe `bountyPayout(bounty, streak, badge, KO_BOUNTY_FRACTION)` as `KOBounty` (once per Ranger+victim per `BOUNTY_REPEAT_WINDOW`). Toast `swim_out_loot`; effects `swim_splash` (at the swimmer), `loot_washed_ashore` (at the pile). Telemetry `SwimOut` | Owner rule |
| 5 | Bots: workspace.BotBarrier (runtime, invisible, CanQuery false) walls `Island.botWall` = 34 studs off the coast in collision group `BotBarrier`, collidable only with group `Bots`; BoundaryService puts every BasePart under `workspace.RuntimeNpcs` in `Bots`. PathfindingService treats the walls as obstacles (verified: land -> sea = NoPath). BotService untouched | Bots never path into water |
| 6 | Client: HudController `CombatTag` (currency_pill_bg + flat glyph `combat` 106759744671678 + "In combat N"); ToastController texts; VfxController effects | |


#### 8g. NPC sight, AI townsfolk, hold-up (2026-12-06, SPEC §12.1-12.3)
| # | Contract |
|---|---|
| 1 | New server modules: `Services/VisionService.luau`, `Services/CivilianService.luau`, `Services/HoldUpService.luau`, `Server/NpcBody.luau`. Config: `Shared/Config/Vision.luau`, `Civilians.luau`, `HoldUp.luau`. Registered in Main: VisionService in `core` (runs in both places; idle without viewers), CivilianService + HoldUpService in `city` after RangerService. DevHook: `("<Service>", "<fn>", ...)`. |
| 2 | `VisionService`: `register(model, "Ranger"|"Worker"|"Tenant", actor?)`, `unregister(model)`, `canSee(model, target)`, `seesNow(model, target)`, `isAlerted(model, target)`, `alertState(model, target)` -> "Alerted"/"Searching"/nil, `alertOf(model)` -> (target?, lastPos?, lastSeenT), `clearAlert`, `report(target, pos)` -> nearest free bot Ranger model (townsfolk call), `noteCrime(player)`, `isCrime(player)`. Signals `Spotted` / `Lost` {viewer, actor?, target, position, profile}. Bot Rangers auto-register each tick from `Actor.bots()`. Crimes: Grabbed (city), CombatService.Damaged attacker, hold-ups, or CarryValue > 0 with HeatPts >= 1 (Bandits in the city only). LOS: Exclude-raycast with RespectCanCollide + Include-raycast vs tags `HideSpot` / `VisionBlocker`. |
| 3 | Viewer model attributes (client-read): `Suspicion` (0..1, 0.1 steps), `SuspectId` (UserId), `VisionState` ("Idle" / "Suspicious" / "Alerted" / "Searching"). |
| 4 | BotService hooks: VisionService.start sets `BotService.canTargetRealPlayer(bot, player) = VisionService.isAlerted(bot.Character, player)` (only seen or townsfolk-reported crimes; all other passive rules unchanged) and calls `BotService.dispatchRanger(ranger, target, pos)` on Ranger `Spotted`. BotService Ranger perception uses `VisionService.isAlerted + seesNow` for bot and real Bandits, refreshes the alert with `VisionService.touch` while chasing in sight, and uses `Vision.LoseSightAfter` (6 s) / `Vision.SearchTime`. |
| 5 | Markers (CollectionService, invisible parts, `tools/studio/PlaceTownsfolkMarkers.luau` -> workspace.Interactables.V2Markers.City.Townsfolk): `HomeDoor` (attr HomeId), `HomeLight` (attrs HomeId, LightOn; child PointLight toggled), `WorkSpot` (attrs ZoneId, Role), `Hangout` (attr Kind). `VisionBlocker` (optional, any part). The rebuilt city keeps these tags. |
| 6 | Townsfolk bodies: `workspace.RuntimeTownsfolk.<Name>` (Model, Atomic streaming, server network owner); inside-home bodies parked in `ServerStorage.TownsfolkInside`. Attributes: `IsTownsfolk`, `NpcKind` ("Tenant"/"Worker"), `NpcRole`, `NpcName`, `Team` ("Townsfolk"), `AppearanceId`, `CallMeter` (0..1), `AlertUntil` (server time), `HeldUp`, `HeldBy` (UserId), `CallResumeAt` (server time), `PawsUp`, `SpeechText` + `SpeechUntil`, `Working`, plus §8g #3. Not in `Actor.all()`. `NpcBody.build(appearanceId, name)` is the single body builder (ServerStorage.NpcBodies.<appearanceId> override); `NpcBody.setPawsUp(model, on)` (Motor6D C0 or AnimationConstraint Attachment0). |
| 7 | Remote `RequestHoldUp` (RE, rate 4) client -> server: `{ phase: "Begin" | "End", target: Model? }` (target required for Begin; a townsfolk body). Server checks: HoldUp.Enabled, target is townsfolk in workspace, Team Bandit, CritterState Free, in Crumbton, distance <= Range (+RANGE_SLACK), inside ConeDeg of the player's facing, LOS, Trigger "gadget" -> equipped gadget type. Keep checks every 0.2 s with KeepRange / KeepConeDeg / MaxHoldSeconds. Errors toast the standard codes; Rangers / non-townsfolk are ignored silently. |
| 8 | Toasts: `townsfolk_called` {name}, `holdup_taken`, `ranger_spotted`. Effect id `holdup` (VfxController). Telemetry: `TownsfolkCall`, `HoldUp`, `HoldUpEnd`. |
| 9 | Client: `NpcAwarenessController` (BillboardGui `Awareness` on RuntimeNpcs + RuntimeTownsfolk models: Badge/Fill/Mark, Call bar, Speech, Name; flat colors, no TextScaled); `HoldUpController` (ContextActionService `CSH_HoldUp`, H / ButtonR1 / touch "Hold Up", Energy Bolt charge glow while held). |

#### 8h. Ocean look + water level parameter (2026-12-06, NOTES row 30)
| # | Contract |
|---|---|
| 1 | `Shared/Config/Island.luau`: `waterLevel` is now **-12** and the terrain profile is relative to it (`beachFoot`, `shallowEnd`/`shallowDepth`, `slopeEnd`, `seaFloor` -48, `deepFrom`). New tables `Island.water` (WaterColor/Reflectance/Transparency/WaveSize/WaveSpeed, sand + deep-seabed (terrain Basalt) colours) and `Island.surface` (`height` 1.1 = carrier top face above the water, `foamHeight` 1.3, `size` 2048, `centre`). BoundaryService is unchanged (distances from the outline, not heights). |
| 2 | Instances (Edit-time, tools/studio): `workspace.StaticGeometry.Ocean` (Model, ModelStreamingMode Persistent) -> `WaterSurface` (Part, invisible, 2048 x 0.2 x 2048, CanCollide/CanQuery/CanTouch/CastShadow off, tag `WaterSurface`) -> Textures `Ripple`, `Sparkle` (Top face; attributes `DriftU`, `DriftV` studs/s, `BaseTransparency`). `workspace.StaticGeometry.ShoreFoam` (Model) -> `Line<n>` (Folder) -> `Foam` (MeshPart fx_foam_strip, SurfaceAppearance AlphaMode Transparency, tag `ShoreFoam`, attributes `Along` (studs along the line), `Rest` (CFrame)). Template: `ServerStorage.WaterFx.FoamStrip`. |
| 3 | Client: `Controllers/WaterController.luau` (started in Main after WindController). Cosmetic only, creates nothing, writes client-local Texture offsets/transparency and foam CFrames/Transparency. Layers drift at 30 Hz, fade out from 220 to 520 studs camera height above the water and beyond 1500 studs from the island centre; foam within 280 studs of the camera (max 80) pulses Transparency +0..0.22 and laps 0.9 studs along local Z at 15 Hz (one BulkMoveTo). Player attribute `LocalReducedMotion` = everything at rest. |
| 4 | Engine note: terrain water draws over any object within ~1 stud of its surface, so surface FX must sit >= ~1.1 studs above `waterLevel`; a foam SurfaceAppearance with part Transparency 0 renders its alpha as solid white (use 0.05). |

#### 8i. Blender island import, downtown heist shops, neon signs (2026-12-06, NOTES row 32)
| # | Contract |
|---|---|
| 1 | `Shared/Config/Island.luau`: `outlines` = the Blender island's walkable edge (crumbton_island_Shoreline.json, 433 pts). New `landInset` 10 (washed-up loot + hard-limit resets land on the plateau, inside the edge), `dryHeight` 7 (root more than this above `waterLevel` = on the pier / a deck: no shore current), `currentSpeedMax` 30, `currentForce` 4000. |
| 2 | BoundaryService shore current: LinearVelocity **Line** mode along the shoreward direction (sideways swimming free), `LineVelocity` ramps `currentSpeed` 18 -> `currentSpeedMax` 30 from `swimRelease` to `hardLimit`, `MaxForce = mass * currentForce` (was Plane mode, mass * 400: a swimmer still gained ~4 studs/s outward). `beachPoint` = `Island.shorePoint(pos, -landInset)`. |
| 3 | New heist zones `zone_donuts` (tier 1, unlock 1, C70/R25/E5/L0, 3 alarms, cycleOffset 50), `zone_creamery` (2, 3, C52/R33/E13/L2, 4, 150), `zone_cereal` (3, 5, C40/R35/E20/L5, 6, 250) in Config/Zones; markers tagged exactly like zone_bakery (HeistZone model + ZoneVolume, SnackSpawn (+attr InCloset), AlarmSlot, KeySpawn, CrateSpawn, IngredientSpawn, GadgetSpawn, PantryDoor, NightLight, HideSpot, WorkSpot, CartSpot; wall boxes tagged VisionBlocker; counter collision capped at 3.2 studs so eye-level LOS passes). 9 new snacks (`snack_donut_glazed/_rainbow/_jam`, `snack_icecream_tub/_cone/_sundae`, `snack_cereal_box/_bag/_crate`, bookPage 4-6); golden pie/cheese also list the new zones. Civilians.WorkerRoles gains the 3 zones (MaxWorkers 6 => 1 worker per zone). |
| 4 | `ReplicatedStorage.Assets.Snacks.<snackId>` (Model, PrimaryPart) now exists for the 9 new snacks (Blender loot meshes); PickupService.buildGeneric picks them up. Older snacks still use the placeholder part. |
| 5 | Neon title signs: `<building>/NeonSign` Models (tag `NeonSign`, attrs `ZoneId`, `NeonA`, `NeonB`, `NeonBulbs`; parts attr `Role` = Cabinet / Hardware / TubeA* / TubeB* / BulbsP0-2), one SurfaceLight on the cabinet, Attachment `Sparkle` + ParticleEmitter. Client `Controllers/NeonSignController.luau` (started after WaterController): day (ClockTime 7-17.5) unlit glass, night Neon; zone `State` Open = pulse + 0.18 s chase + light 1.2 + sparkle 1.5, Closing = line B 1 Hz blink + 0.35 s chase, Restocking = dim 0.55 / light 0.3 / no sparkle; only within 200 studs; LocalReducedMotion = static. Reads Lighting, never writes it. |
| 6 | Workspace: `AllInOne` = false (The Hollow is its own place; the den area is parked in ServerStorage.PendingAssets.IslandV1.DenArea). City SpawnLocations `PlazaSpawn_1-4` (invisible, Neutral) at the plaza. |

#### 8j. Backpack slot model (owner feedback #2 C8, 2026-12-06, SPEC §3.4b)
| # | Contract |
|---|---|
| 1 | New shared config `Shared/Config/Backpack.luau`: `Mode` ("Slots" = grab gate on free slots; "Weight" = parked pre-C8 gate `CarryWeight + weight <= capacity`), `slotCount(capacity) = max(MinSlots 6, floor(capacity x SlotsPerCapacity 1))`, `slotCost(kind, tier)`: `TierSlots` Common 1 / Rare 2 / Epic 3 / Legendary 4, `KindSlots` Crate 2, Key / CrumbPouch / Gadget 0 (pocket items). `SellSpots` {tag, venue, kinds, label}, built from `Config/SellStations` (C9): `SellStation` (kinds = `SellStations.Kinds`) when `Enabled`; SnackSwapCart {Snack} / CrateDock {Crate} only when C9 is off or `LegacyCartsForPlayers` (client display only; EconomyService re-checks venue, range, team and kinds), `MarketTag` HollowMarket, `DenStashRange` 40, fallback tile colours `PageColor[bookPage]`. |
| 2 | PickupService (server-authoritative): capacity stays `capacityOf(player)` (SPEC §3.4, incl. any species / pass modifiers); `slotsOf(player)`, `slotsUsed(player)`. Grab error `BagFull` when `slotsUsed + slotCost > slotsOf` (Mode Slots). Weight still drives walk speed only. Player attributes `CarrySlots`, `CarrySlotsUsed` (written with `CarryCapacity`); carried Pickup model attributes `Slots` (cells) and `CarryIndex` (1-based index in the carrier's list = `RequestSellSnacks.indices` for carts / Dock; 0 in the world). |
| 3 | No new remotes. Client `BackpackController` only requests moves: drop = `RequestDropSnack {uid}`; quick move at a sell spot = `RequestSellSnacks {venue, indices}` (batched 0.35 s), Sell all = `{venue}`; Den stash at the Hollow Market = `RequestSellSnacks {venue = "HollowMarket", indices = pantry indices}`. Selling stays the extract step; nothing moves into the pantry from the UI (banking stays at the Hollow Gate / raid delivery). |
| 4 | UI: ScreenGui `Backpack` (DisplayOrder 33): Bag grid (1x1 / 2x1 tiles, icon or flat swatch + name, count, value), Target panel only at a sell spot / den / Market, Equipment column (GadgetId/GadgetRarity, highest `season.charms`, Pocket: PocketCrumbs, keys, found gadgets). Ctrl+click / hold 0.45 s / gamepad X = quick move (no target: drop); right-click / Y / Drop = quick drop. No UIGradient. |

#### 8k. Sell Stations, Exit Points, Big Heists (owner feedback #2 C9 / C10 / C11, 2026-12-06, SPEC §13)
| # | Contract |
|---|---|
| 1 | **C9 Sell Stations.** Tag `SellStation` (invisible marker part in `workspace.Interactables.V2Markers.City.SellStations`, placed by `tools/studio/PlaceSellStations.luau`; attrs `StationId`, `DisplayName`, `Why`). Config `Shared/Config/SellStations.luau`: `Enabled`, `LegacyCartsForPlayers` (false), `LegacyCartsForBots` (true), `Kinds` {Snack, Crate}, `CrateMult` 1.3, `CrewBonusOnSnacks`, `PromptHold` 0.4, `PromptCooldown` 0.75, `SignMaxDistance`, `Stations` {id, name, pos, why}. `Types.SellVenue` adds `"SellStation"`. Selling reuses `RequestSellSnacks {venue = "SellStation", indices?}` (same range / team / kinds checks as the carts) and the server ProximityPrompt `SellPrompt` (attr `BanditOnly` = true, ActionText "Sell snacks") which calls the same handler; toasts `station_*`. Old venues `SnackSwapCart` / `CrateDock` answer `Locked` for humans unless `LegacyCartsForPlayers` (bots: `LegacyCartsForBots`). Parked markers keep attrs `ParkedTags`, `ParkedBy` = "C9", `ParkedFrom`, `ParkedCFrame`, `ParkedParent`?, `DressingFor`? (unpark with MODE "unpark"). |
| 2 | **C10 Exit Points (only human travel path).** Tag `ExitPoint` (City: `V2Markers.City.ExitPoints`; Hollow: `Interactables.Hollow.ExitPoints`; `tools/studio/PlaceExitPoints.luau`), attrs `ExitId`, `DisplayName`, `Destinations` (CSV of `Config/ExitPoints.Destinations` ids), `Radius` (default 7). Marker LookVector points out; arrivals land `Radius + ArrivalClear` in front. Config `Shared/Config/ExitPoints.luau`: `Enabled`, parked paths `LegacyBurrowTunnels` / `LegacyTrolley` (false; tunnels and `RequestTravel` Trolley routes answer `Locked` for humans), `BotsUseLegacy` (true), `BankOnLeaveCity`, `BlockHeistLootExit`, `HopCooldown` 8, `Destinations` {id, label, sub, place, exitId?, intent}: Den, HollowHub, Plaza, Downtown, Harbor, Park, SouthLane, NorthCulvert, SouthDrain, RangerHQ. `Types.TravelTicket` adds `dest: string?` (arrival exit / den). |
| 3 | Remotes: `NotifyExitPoint` RE server -> client `ExitNotify = { phase: "Enter"\|"Leave", exitId, title?, options?: { {id, label, sub, enabled, reason?, warn?} } }` (sent on entering a marker radius, again when an option's state changes, Leave on exit). `RequestExitTravel` RF rate 0.5 burst 2, payload `{ exitId: string (<= 40), dest: string (<= 40, must be a Destinations id) }` -> `{ ok, data = { dest } }`; errors Locked (C10 off, or den not unlocked), TooFar (not inside that exit), BadPayload (dest not listed on it), WrongState (KO / InPen / Traveling / in combat / already boarding), NotEligible ("you are here"), OnCooldown (`HopCooldown`), WrongTeam (Rangers to the Hollow, Bandits to RangerHQ), Carrying (City -> Hollow with heist loot while `BlockHeistLootExit`, a Bandit city hop with full paws / Pocket, or leaving the Hollow while raiding / carrying), Unavailable (no arrival point). City -> Hollow banks exactly like the old tunnel (with `BlockHeistLootExit` off, heist loot pays straight to Banked with reason "Sell"); same-place hops teleport in-server. Server-side only for humans; bots keep tunnels / trolley. |
| 4 | **C11 Big Heists.** `HeistEventService` (Crumbton). Config `Shared/Config/Heists.luau`: `Interval` 1800 (slots aligned to server time), `WarningSeconds` 120, `LiveSeconds` 480, `MinPlayers`, kinds `SnackDrop` ("Snack-o-Matic Drop": a dropped dispenser crate, cracked by a server-timed 5 s hold `CrackPrompt` (attr `BanditOnly`) within 10 studs, spills 8 `heist_snack_bag` Epic, value 300 each) and `Cargo` ("Harbor Cargo Run": one `heist_cargo_crate` Legendary, value = rolled contents), alternating per slot. Loot item ids start with `LootPrefix` "heist_" (`Heists.isLoot`); it is only paid at a `SellStation` (x `SellBonus`) or when banked through a City exit; it despawns at `endsAt` if never grabbed. |
| 5 | Remote `NotifyHeistEvent` RE server -> all `Heists.Notify = { phase: "Warning"\|"Live"\|"Cracked"\|"Grabbed"\|"Cashed"\|"Ended", kind, siteId, title, position: Vector3, startsAt, endsAt, byUserId?, crumbs?, left? }`. ServerState attrs (late joiners): `HeistPhase` ("Idle"\|"Warning"\|"Live"), `HeistKind`, `HeistTitle`, `HeistSiteId`, `HeistSiteName`, `HeistPos` (Vector3), `HeistStartsAt`, `HeistEndsAt`, `HeistNextAt` (server time). |
| 6 | Tag `HeistEventSite` (`V2Markers.City.HeistEventSites`, `tools/studio/PlaceHeistEventSites.luau`; attrs `SiteId`, `Kind`, `DisplayName`); markers override `Heists.Sites` per kind. Templates (optional, placeholder part otherwise): `ReplicatedStorage.Assets.HeistEvents.SnackOMatic` / `.CargoCrate`. Runtime machine model is a workspace child with attribute `HeistMachine` = true. Ranger alerts: `RangerService.addBlip(0, pos, "Alarm", endsAt, LiveBlipRadius 40)` when Live; crack / first grab per player = `HeatService` +`CrackHeat` 20 and a `GrabBlipSeconds` blip. |
| 7 | Hooks: `EconomyService.onCitySold(player, heistItems, heistCrumbs)` (set by HeistEventService; fires after a city sale that included heist loot). Dev: `ServerStorage.DevHook:Invoke("HeistEventService", "devTriggerNow", kind?, siteId?, warningSeconds?)`, `"devEnd"`, `"status"`. |
| 8 | Client (no HudController edits): `ExitPointController` (ScreenGui `ExitPicker`, DisplayOrder 35, wood + gold rows, disabled rows show the reason), `HeistBannerController` (ScreenGui `HeistBanner`, DisplayOrder 6, countdown; BillboardGui `HeistMarkerGui` on `workspace.Terrain.HeistMarker`), `WorldSignsController` (BillboardGui signs over SellStation / ExitPoint markers within `SignMaxDistance`; enables `BanditOnly` prompts only while Team = Bandit). MapController adds SellStation / ExitPoint pins and a heist star pin; BurrowTunnel / SnackSwapCart pins are `parked` in `Config/MapView`. No UIGradient. |

#### 8m. Ranger shifts (owner 2026-12-06, SPEC §2.2)
| # | Contract |
|---|---|
| 1 | Config `Shared/Config/RangerShift.luau`: `ShiftSeconds` 900, `WarnSeconds` 60, `ReEnlistCooldown` 180, `ExitWarning`, `ExitConfirm`. |
| 2 | Player attrs (server-written, players and bots): `RangerShiftEndsAt` (server time; set on becoming Ranger, 0 when not on shift), `RangerReEnlistAt` (server time; set whenever a Ranger becomes Civilian). |
| 3 | `RoleService.endShift(player, reason: "Time"|"Exit"): boolean` -> Civilian, cooldown, toast, queue processed. 1 Hz clock in `RoleService.start` over `Actor.all()` ends shifts at `RangerShiftEndsAt` (waits while KO / Traveling) and toasts `RangerShiftWarn` once at `WarnSeconds`. `RequestRoleSwap {to="Ranger"}`, the queue and `requestOnArrival` refuse while `RangerReEnlistAt` is in the future (`OnCooldown` + toast `RangerReEnlist {seconds}`). |
| 4 | Exit hop: `ExitOption.warn: string?` (set for Rangers on enabled rows; part of the options signature). `RequestExitTravel` by a Ranger calls `RoleService.endShift(player, "Exit")` before travelling. The old "Rangers stay on patrol" block on Hollow rows is gone. Client `ExitPointController`: first tap on a `warn` row shows the warning + "Tap again to go", the second tap sends the request. |
| 5 | HUD: `HudController` pill `RangerShift` above the health bar ("Shift m:ss", red flash in the last `WarnSeconds`). Toast codes `RangerShiftWarn`, `RangerShiftEnded`, `RangerShiftEndedExit`, `RangerReEnlist`. |

#### 8l. Den Spin Machine, gadget levels, species stats (owner feedback #2 C13, 2026-12-06, SPEC §2.11)
(8k: C9 Sell Stations, C10 Exit Points, C11 Big Heists, above.)
| # | Contract |
|---|---|
| 1 | Remotes (client -> server, RemoteGuard-validated + rate-limited): `RequestSpin` RF rate 0.4 burst 2, payload `{ machine: Instance, gumdrops: boolean? }` (must carry tag `SpinMachine`; `gumdrops = true` pays `Spins.Gumdrops.Price` Gumdrops for one spin, same odds + pity, `Spins.Gumdrops.DailyCap` per UTC day, NotEnoughGumdrops / NotEligible at cap; owner decision 2026-12-06) -> `{ ok = true, data = SpinResult }` or `{ ok = false, err }` (TooFar > 12 studs, NotOwner = another den's machine, WrongState = KO/Traveling/InPen, OnCooldown = reel still running (2.6 s), NotEligible = no free spin and no ticket, or a bot). `SpinResult = { id, kind: "Gadget"|"Species", ref, rarity, name, duplicate, parts, crumbs, gaveItem, free, pity, tickets }`. `RequestGadgetLevelUp` RF rate 1, payload `{ gadgetType: string (<= 40, Gadgets.def exists), pay: "Crumbs"|"Parts" }` -> `{ ok, data = { gadgetType, level } }`; errors Locked (not unlocked), TooFar (not at GadgetBurrow / GadgetBench / own SpinMachine), MaxLevel, NotEligible (Parts short), NotEnoughCrumbs (Banked). |
| 2 | Profile (no schema bump; Reconcile fills defaults, SpinService load step 6 "SpinSanitize" clamps): `permanent.spin = { tickets, progress (0..1), earnDay, earnedToday, lastFreeDay, gumDay, gumToday, total, sinceEpic, sinceLegendary, gadgets: {[GadgetType]: true}, species: {[Species]: true}, parts, history: {entryId} (<= 10) }` (permanent). `season.gadgetLevels = {[GadgetType]: 1..6}` (weekly reset). |
| 3 | Config: `Shared/Config/Spins.luau` (Weights, Pity, Duplicate, Earn, Sources, SpinTime, MachineRange, Pool, odds()). `Config/Gadgets`: `SpinTypes` (6 new types, added to `Types.GadgetType`), `Levels`, `def(type)`, `isLaunch(type)`; ShopSku `needsUnlock` (spin types sell only after the unlock). `Config/Critters`: `Stats`, `AllSpecies`, `statsOf`, `BaseJumpPower` 50 / `BaseJumpHeight` 7.2; `Species` stays the 4 launch species. |
| 4 | Grants: `SpinService.grantTickets(player, n, source)`, source in `Spins.Sources` = Daily / HeistTrip / Delivery / Code / Dev. **There is no "Purchase" source**: no product, pass or Gumdrop sink may grant tickets, Parts, unlocks, levels or species. `SpinService.noteDelivery(player, value)` is fed by `PickupService.Delivered`; a sell venue that should count must fire that signal or call noteDelivery. |
| 5 | Species stats (server only): MovementService WalkSpeed = `Formulas.walkSpeed(weight, bagLevel, species)` (critters) / `Formulas.rangerWalkSpeed(species)` (Rangers); Humanoid JumpPower / JumpHeight = `Formulas.speciesJump(species)`. CombatService `maxHealth(player)` = `Formulas.speciesMaxHealth(Species)`; the regen tick rescales Health when Species changes. VisionService sight fill x `Formulas.speciesDetectionMult(Species)` (= 1 / stealth). Carry hand-off for the Backpack owner: `Formulas.carryMaxFor(bagLevel, backpackTier, species)` (= carryMax x carry stat) and `Formulas.speciesCarrySlots(baseSlots, species)` (extra slots, may be negative). |
| 6 | Gadget combat: `GadgetService.statsFor(player, item)` -> (def, damageMult, cooldownMult, blockFraction) = item rarity x level (caps x1.45 / x0.78 / block 0.8). New player attribute `ShieldBlock` (number, active shield block fraction) next to ShieldMult/ShieldUntil. |
| 7 | Species select: `RequestSetSpecies` validates against `Critters.AllSpecies`; the handler accepts starters always, other species only when `permanent.spin.species[sp] == true`, never `needsModel`. |
| 8 | World: `SpinMachine` tag (BasePart / Attachment / Model, attr `PlotIndex`; 0 = shared). SpinService adds ProximityPrompt `SpinPrompt` (attr `SpinMachine` = true, HoldDuration 0, range 10). Client `SpinController` (ScreenGui `Spin`, DisplayOrder 34) opens on that prompt and hides prompts on other players' dens locally. |

#### 8n. Ambient birds (owner feedback #2 C12, 2026-12-06, NOTES row 44)
| # | Contract |
|---|---|
| 1 | Config `Shared/Config/Birds.luau`: `Enabled`, `ActiveRange` 240, scare rule (`ScareClose` 5 studs always; within `ScareRadius` 14 when moving faster than `ScareSpeed` 7), far LOD (`FarRange` 120 -> every `FarUpdateEvery` 3rd frame), `Kinds` (Gull / Pigeon: speeds, flap, glide, circle height/radius, air/ground times), `Zones` ({id, place = PlaceRole, kind, center, radius, count, airShare}; 5 gull coast stretches, 3 pigeon squares, Crumbton only). |
| 2 | Art: `ReplicatedStorage.Assets.Birds.<Gull|Pigeon>` = Model {Body, WingL, WingR} built by `tools/studio/BuildBirdKits.luau` from the Blender birds (`Assets/blender/build_birds.py`, ids in `out/birds_report.json`). Pivot = feet, front -Z; wings carry attr `HingeLocal` (CFrame, shoulder hinge in wing space). No template = that kind skipped (no placeholder art). |
| 3 | Client only: `Controllers/BirdController.luau` (started in Main after WaterController) builds client-local models in `workspace.AmbientBirds` for zones within range of the camera, drops them when out of range. Scarers = players + `RuntimeNpcs` + `RuntimeTownsfolk` roots (speed from position delta, 5 Hz). States ground / air / land; one BulkMoveTo per frame. No remotes, no server state, nothing collides or is queryable. |

#### 8o. Night glow (owner feedback #2 D14, 2026-12-06, NOTES row 45)
| # | Contract |
|---|---|
| 1 | Config `Shared/Config/Glow.luau`: `MaxLights` 32, `Range` 200 (+ `FadeBand` 40), `CheckEvery` 0.5, ClockTime ramps (`DuskStart` 17.3 -> `NightFull` 18.8, `DawnStart` 5.4 -> `DayFull` 6.9), `EnvDimWeight` 0.6, `LampLight` (1.5 / range 13, warm) and `MachineLight` (1.2 / 10, `Min` 0.5) used by the tag tool. |
| 2 | Tags: `GlowLight` (a Light; attrs `GlowBase` = night brightness, optional `GlowMin` 0..1 = darkness floor) and `GlowSurface` (BasePart; Neon at night, attr `DayMaterial` by day). Set in Edit by `tools/studio/TagGlowSources.luau` (Crumbton: 46 street lanterns + 3 lobby lamps + 6 island lamp heads get new lights; 72 plaza LampLights + 2 ranger HQ lanterns tagged; Snack-o-Matic template light. Hollow: 20 den spin machines + kit). Tagged lights are saved `Enabled = false`. |
| 3 | Client only: `Controllers/GlowController.luau` (after BirdController). Darkness from `Lighting.ClockTime`, raised by workspace attr `EnvDim` (0..1, written by the weather owner, D15). Every 0.5 s: nearest `MaxLights` tagged lights in the world (templates outside workspace skipped) within `Range` are on at `GlowBase * max(dark, GlowMin) * edge fade`; the rest off. Never writes Lighting. Interior LightRigs, neon signs, HomeLight and gadget lights are not tagged. |

#### 8p. Weather + day/night (owner feedback #2 D15, 2026-12-06, NOTES row 46)
| # | Contract |
|---|---|
| 1 | Config `Shared/Config/Weather.luau`: `Day` (CycleSeconds 1200, DayShare 0.7, Night look), `Pools` per place (City: Clear 50 / Windy 20 / Rain 15 / Fog 15; Hollow: Clear 60 / Windy 40), `Presets` (absolute `Wind`, `Dim`; Atmosphere / Clouds values RELATIVE to the place's authored look), BlendSeconds 25, StayMin/Max 240-420, overcast/fog colours, rain + leaf emitter settings, `LeavesIn`. |
| 2 | Server `Services/WeatherService.luau` (core list, both places): workspace attrs `Weather` (string) + `WeatherSince` (server time). Studio hook: workspace attr `WeatherLock` (preset name) applies at once and holds. No remotes, no gameplay effect. |
| 3 | Client `Controllers/EnvironmentController.luau` (after GlowController) owns, client-locally: `Lighting.ClockTime` (from `workspace:GetServerTimeNow()`, so every player shares the sky; Studio hook workspace attr `ClockOverride`), Lighting Brightness / Ambient / OutdoorAmbient / Exposure / Env scales (day = the place's authored values, night = Config), Atmosphere Density/Haze/Offset/Color/Decay, Terrain Clouds, the place ColorCorrection Saturation (not KoDesaturate), `workspace.GlobalWind`, workspace attr `EnvDim` (0..1, read by GlowController §8o) and folder `workspace.ClientWeather` (Rain + Leaves emitters; rain off under a roof within 40 studs; leaves off with reduced motion and in the Hollow). WindController sway follows GlobalWind unchanged. Nothing else may write these Lighting values at runtime (LightingPreset.luau is an Edit-time tool only). |

#### 8q. Desert wind: tumbleweeds + blowing sand (owner feedback #2 D16, 2026-12-06, NOTES row 47)
- **Where:** the Hollow only (`Config/Desert.Places`). Client-only and cosmetic: `DesertController` (StarterPlayerScripts), nothing on the server, no remotes.
- **Tumbleweed model:** `ReplicatedStorage.Assets.Desert.Tumbleweed`, one MeshPart from Blender (`assets/blender/build_tumbleweed.py`, 1056 tris, Model asset 136694312465693), built by `tools/studio/BuildDesertKit.luau` (Edit, idempotent, old kit parked in PendingAssets.Desert_Old). Attribute `RollRadius`. No collision, query, touch or shadow.
- **Tumbleweeds:** `Desert.Tumbleweed.Count` (6) clones in `workspace.ClientDesert`. They spawn on open terrain 45-85 studs upwind of the camera, roll downwind at `max(MinSpeed, flatWind * SpeedPerWind)`, hop and spin about their own axis, steer round walls (forward ray) and follow the ground (down ray). Recycled past `Despawn` studs. One BulkMoveTo per frame.
- **Sand:** one part with two emitters (`Grains`: small dark specks; `Wisps`: soft smoke dust), tilted `Lift` degrees up from the wind line, kept `Box` studs around and ahead of the camera. Rates scale with the flat wind magnitude (`GrainsPerWind`, `WispsPerWind`), so Windy (about 190 grains/s) blows hard and Clear (about 70) is a light drift.
- **Off:** under a roof, with no ground below, or with reduced motion (player attr `LocalReducedMotion`).
- **Wind source:** `workspace.GlobalWind` from EnvironmentController (§8p).

#### 8r. Nature fill on the main map (owner feedback #2 D17, 2026-12-06, NOTES row 48)
- **Tool:** `tools/studio/FillNature.luau` (Edit, Crumbton). Seeded and idempotent; a rerun parks the old `workspace.StaticGeometry.NatureFill` in ServerStorage.PendingAssets.NatureFill_Old.
- **Assets:** clones of the Blender foliage already in the place (fol_tree_shade / blossom / sapling, fol_bush_round / flowering, fol_grass_tall, fol_flowers_sunny / berry). WindSway tags come with the clone; WindController stays capped (150 parts within 120 studs).
- **Placement:** Poisson-disk dart throwing over the island with minimum spacing (trees 34 studs, bushes 16, grass/flowers 9) that also counts the foliage already there, so nothing clumps. A spot must be open lawn: a ray down plus a ring of rays all hit `*_IslandGrass`, flat ground, trunk and canopy volumes free of other parts, and at least 10 studs from every Interactables / SpawnLocations part.
- **Budget:** 70 trees, 60 bushes, 80 grass/flowers, about 83k extra tris. Bushes, grass and flowers cast no shadow. StreamingEnabled is on. Checked in the bot FPS pass.

#### 8s. Cartoon texture pass (owner feedback #2 D18, 2026-12-06, NOTES row 49)
- **Tool:** `tools/studio/CartoonPass.luau` (Edit, both places; `REVERT = true` undoes it). Every change keeps the original in an attribute (CartoonOrigNormal / CartoonOrigMetal / CartoonOrigColor / CartoonOrigMaterial, Lighting.CartoonOrig).
- **Changes:** SurfaceAppearance NormalMap + MetalnessMap cleared (flat shading, fewer textures). 31 tiling surface Color maps (walls, bases, plaster, stucco, brick, trim, grass, paver, asphalt, plaza, sand, dirt, rock, wood) swapped for repainted toon versions. Plastic -> SmoothPlastic. Lighting.EnvironmentSpecularScale 0.55 -> 0.12.
- **Toon textures:** `assets/blender/cartoonize_textures.py` (Blender + numpy): Kuwahara filter (grime to flat paint, edges kept), large-scale blotches flattened to 25%, saturation x1.18, wrap-padded so tiling holds. Id map: `assets/blender/out/toon_textures/toon_ids.json`.
- **Not touched:** signs, vehicles, foliage, loot, window/neon atlases (they carry detail the look needs). New art should ship without Normal/Metalness maps to match.


#### 8t. Per-animal locomotion (owner feedback #2 D19, 2026-12-06, NOTES row 50)
- **Source:** `assets/blender/build_character_anim.py` `refine_layer` (idle / walk / run) and `air_layer` (jump / climb) on top of each species style: squirrel jitter (bounding run with a tail wave, hop walk, nibbling idle with paws at the chest), hamster waddle (arms-out run, head bob, belly breathing, stubby flapping hop, butt-wiggle climb), raccoon sneaky (low head-forward lope, paw-rubbing idle, compact reaching jump, strong pull climb), red panda showy (high-knee prance, big tail swish, tail-curl idle, arms-wide twist jump, balancing-tail climb). Jump and climb are now species variants too (`style=True`).
- **Pipeline:** `dump_anim_poses.py` (108 clips) -> `tools/studio/gen/write_anim_rbxmx.js` with `rig_frames_<Species>.json` -> Open Cloud Animation upload (20/20 approved) -> `Assets/_anim_rbx/anim_ids.json` -> `fill_critter_ids.js` -> Config/Critters.luau Clips + assets/asset_ids.json. `CritterAnim` already plays `<clip>_<species>` first, so no code change. Quick look sheet: `--no-export --d19-sheet`.
- **Ids:** idle/walk/run/jump/climb x squirrel/raccoon/hamster/redpanda in Critters.Clips (old ids replaced; the old assets stay on Roblox).

#### 8u. Lighter Crumbton for phones (owner pick, 2026-12-07, NOTES row 52)
- **Phone detail radius:** `Config/DetailLod.luau` + client `Controllers/DetailLodController.luau` (City place only, touch screen without keyboard). Small decorative props under the listed `Roots` hide past a per-kind distance (grass/flowers 90, hydrants/bins 110, benches/cafe sets 120, rooftop clutter/planters/heist fit-out/shop interiors 140, bushes and other props 160, lamps/paving inlays 220 studs) with `LocalTransparencyModifier = 1`; 12-stud hysteresis; 120 checks every 0.1 s; rescan every 6 s for streamed-in units. Nothing is deleted, moved or replicated. `DetailLod.Keep` names (heist RoofSign, Roof, Mural, Glow, LightRig) never hide, so landmarks stay visible from far away. Trees, building shells and `workspace.Interactables` are never matched.
- **Off switch / test:** `DetailLod.Enabled = false`, or workspace attribute `ForceDetailLod` (true forces it on in Studio, false forces it off on a phone).
- **Streaming:** Crumbton `workspace.StreamingTargetRadius` 1024 -> 512 in the place file (original kept in workspace attribute `PhoneLiteOrigTargetRadius`; `default.project.json` still says 1024, the City place overrides it). It is server-wide (engine), so all devices get 512 with the SLIM skyline past it (PERF_BUDGET section 5).
- **Shared materials:** checked, no change needed: buildings are already one mesh per material and repeated infill buildings share meshes (engine instancing).
- **HUD left rail:** `HudController` `fitRailCaptions()` sizes every rail caption together (11 x UI scale, shrinking to a minimum of 8) until the longest ("Backpack") fits its box; re-runs on UI scale and box size changes.

#### 8v. HUD rail clear of the phone thumbstick (2026-12-07, NOTES row 53)
- **Problem:** on phones the five-button left rail ran into the resting thumbstick ring (iPhone 17 Pro: ring y 230-304 of a 323 px HUD, Settings at 237-281; Den caption to ~245). Five buttons with captions need ~290 px; ~225 px are free above the ring.
- **Fix:** `Config/HudLayout.luau` + `HudController` `relayout()`: on touch screens (touch, no keyboard) the buttons in `TouchSecondColumn` (Den, Settings) move to `LeftStack2`, a second column one button + `ColumnGapScale` (0.6) to the right of `LeftStack`, same top. Rail now: Backpack / Map / Shop in column 1, Den / Settings in column 2. PC / keyboard keeps one column (re-checked). Off switch: `TouchSecondColumnEnabled = false`. Button names, callbacks (`HudController.bind`) and captions are unchanged.
- **Checked (Device Simulator, both places):** iPhone 17 Pro rail bottom 187 vs ring top 230; Galaxy A06 rail bottom 180 vs ring top 187; all captions TextFits.

## 9. Implementation status (2026-12-06)
| Built | Stubbed / TODO |
|---|---|
| AI players (BotService, Actor, Config/Npc; §8d); Types/Constants/Config/Formulas v2; Remotes registry; schema v2 + migration; PlaceRole; Teams + bandana + Newbie; Health/CombatService (powers, 5 gadgets, rarity, KO/respawn, i-frames, spawn protection, no-combat zones, Hollow ring combat); Heat + bounty + radar; Pocket/Banked + venues + district bonus; PickupService (all kinds, zone spawns, KO spill, pending carry); PenService arrest; RangerService (Net HP/Bubble rule, KO bounty); TravelService (tunnels, Trolley + invites, KORespawn, retries, lobby, private codes, Studio log); RideService; GadgetService (+Scanner); BuildService; DenService; RaidService (door picks, shelf + loose hauls, Boop, deliver, caps/cooldown); SafeService; KitchenService (+skip); PresenceService | NibbleService (`RequestNibble`), pantry doors / Night-Lights / zone Alert, MatchmakingService, DenLeaseService + raid ledger (Away/Snoozing dens), Stash hauls, trap triggers (TrapService), Hand-Off / Pop Bubble / Crew / Social / Tutorial (den unlock), Ostrich Gallop, real ride rigs, cross-server crew alerts |

## 10. Open questions
| # | Question | Default |
|---|---|---|
| Q3, Q5–Q11 (v1) | see v1 log above; Q5 superseded by SPEC §3.8 rides | as before |
| Q13 | Den unlock moment before TutorialService exists | First cart sale sets `denUnlocked` |
| Q14 | Den-door protection radius: SPEC says 12 studs; Status uses the generic 20-stud spawn radius | 20 until tuned |
