---
name: CONTRACTS — Critter Snack Heist remote & data contracts
owner: lead-scripter
status: v1 draft, 2026-12-05
reads-with: docs/PLAYBOOK.md (wins on conflict), docs/SPEC.md v0.1 (names come from §8; deviations listed in §8 below)
---

# Remote & Data Contracts v1

Single source of truth for names shared by server, client and assets. If code or assets disagree with this file, this file wins. Change it via lead-scripter only. Every change goes in §8.

**Global rules**
- `--!strict` in every file. `UseNewLuauTypeSolver` pinned ON in the place's Studio beta settings and recorded here when it changes.
- Server owns all state. The client sends **intents** (`Request*`) only; it never sends amounts, prices, positions to teleport to, or results.
- Times: unix seconds. Replicated timers use `workspace:GetServerTimeNow()`. Saved timestamps use `DateTime.now().UnixTimestamp` (both are unix-based).
- Ids: lower_snake strings (`snack_cookie_choc`, `zone_bakery`, `trap_banana_peel`). Tags, Attributes, Remotes, config keys: PascalCase.
- Instances referenced in payloads (snack models, shelves, hide spots, players) are sent as Instance refs. The server re-checks the tag and every attribute; it never trusts a ref's attributes as the client sees them.

---

## 1. Rojo layout

Repo paths follow the existing `src/<Service>/...` folders.

```
default.project.json
src/
  ReplicatedStorage/
    Shared/                              -> ReplicatedStorage.Shared
      Types.luau                         -- §2, the type contract
      Constants.luau                     -- §2.2, tuning numbers from SPEC
      Remotes.luau                       -- registry: name -> kind; Remotes.get(name) (client WaitForChild, server create)
      Formulas.luau                      -- pure math (walk speed, costs, income, Ranger pay); UI preview + server
      SeasonClock.luau                   -- seasonId / seasonEndsAt from unix time (§5.4)
      Config/
        Economy.luau                     -- cost curves, sell multipliers, offline caps
        Snacks.luau                      -- SnackDef table keyed by SnackId
        Zones.luau                       -- ZoneDef table keyed by ZoneId
        Traps.luau                       -- TrapDef table keyed by TrapType
        Cosmetics.luau                   -- CosmeticDef table (species, outfits, trails, emotes, net/bubble colors, ride skins, decor)
        Monetization.luau                -- §6 registry (ids only, never prices)
        Rewards.luau                     -- daily, season milestones, Snack Pass tracks (later)
    Packages/                            -- vendored (Wally status unconfirmed): Janitor, Signal
  ServerScriptService/
    Server/                              -> ServerScriptService.Server
      Main.server.luau                   -- bootstrap: build Remotes folder from registry, init services in order, start loops
      Packages/                          -- vendored ProfileStore
      Services/
        DataService.luau                 -- ProfileStore wrapper, migrations, autosave 60 s, PlayerDataChanged batching
        SeasonService.luau               -- rollover on load + live rollover at SeasonEndsAt
        RemoteGuard.luau                 -- payload type checks, token-bucket rate limits, strike log
        MovementService.luau             -- WalkSpeed from carry (Server Authority), teleport/speed audit
        ZoneService.luau                 -- Open/Closing/Restocking cycle, AlarmSlot rotation
        SnackService.luau                -- spawn, grab, drop, carry stack, hand-off, extraction at HollowGate
        GoldenService.luau               -- 5-min tick, 25 % roll, 15-min pity, warnings
        RoleService.luau                 -- Ranger cap, queue, swap, auto-Critter on join
        CritterService.luau              -- Scurry, Hide, Pop, Newbie Glow, CritterState machine
        RangerService.luau               -- Net, Bubble projectile, Whistle, Sprint, Coffee Break, beacons, salary
        PenService.luau                  -- catch resolution, drop 30 %, Pen timer, exits, Fresh Start
        EconomyService.luau              -- sell, upgrades, Hibernate, MedianCritterRate
        DenService.luau                  -- plot assignment, shelves, Crumb Jar, income, shield, Door Lock
        RaidService.luau                 -- raid grab, Boop, 3/hour cap, delivery
        TrapService.luau                 -- unlock, place, trigger, re-arm
        CrewService.luau                 -- invites, crews, crew/friend bonus
        SocialService.luau               -- pings, emotes relay
        RideService.luau
        TutorialService.luau
        RewardService.luau               -- daily, VIP daily, Den Club stipend, season milestones, invites, Cap Shop
        ShopService.luau                 -- catalog, server-side prompts, ProcessReceipt, gifts, pass cache
        RewardedAdService.luau           -- "Double this haul" (named to avoid clashing with Roblox AdService)
        LeaderboardService.luau
        TelemetryService.luau
  StarterPlayer/
    StarterPlayerScripts/
      Client/                            -> StarterPlayer.StarterPlayerScripts.Client
        Main.client.luau                 -- bootstrap: RequestPlayerSnapshot, start controllers
        Controllers/
          DataController.luau            -- local mirror of snapshot + PlayerDataChanged deltas
          InputController.luau           -- Input Action System: InputContexts "Critter", "Ranger", "Menu"
          HudController.luau  ZoneHudController.luau  ToastController.luau
          CarryController.luau           -- head stack / sack visuals only
          CritterController.luau  RangerController.luau  DenController.luau
          ShopController.luau            -- reads prices via MarketplaceService, never from config
          CrewController.luau  PingWheelController.luau  EmoteWheelController.luau
          TutorialController.luau  VfxController.luau  CameraFeelController.luau  SettingsController.luau
```

`default.project.json` (core; UI/StyleSheets are owned by ui-gameplay-scripter and added under `StarterGui`/`Shared/UI` later):

```json
{
  "name": "CritterSnackHeist",
  "tree": {
    "$className": "DataModel",
    "ReplicatedStorage": {
      "Shared":   { "$path": "src/ReplicatedStorage/Shared" },
      "Packages": { "$path": "src/ReplicatedStorage/Packages" }
    },
    "ServerScriptService": {
      "Server": { "$path": "src/ServerScriptService/Server" }
    },
    "StarterPlayer": {
      "StarterPlayerScripts": {
        "Client": { "$path": "src/StarterPlayer/StarterPlayerScripts/Client" }
      }
    },
    "Workspace": {
      "$properties": {
        "StreamingEnabled": true,
        "StreamingIntegrityMode": "PauseOutsideLoadedArea",
        "StreamingMinRadius": 64,
        "StreamingTargetRadius": 1024,
        "ModelStreamingBehavior": "Improved",
        "StreamOutBehavior": "Opportunistic"
      }
    },
    "Lighting": {
      "$properties": { "LightingStyle": "Soft", "PrioritizeLightingQuality": false }
    }
  }
}
```
`ReplicatedStorage.Remotes` (Folder) and `ReplicatedStorage.ServerState` (Configuration) are **created at runtime by `Main.server.luau`** from `Shared/Remotes.luau`, so the registry is the only list. Clients `WaitForChild("Remotes")`.

---

## 2. Shared types and constants

### 2.1 `Shared/Types.luau` (contract; copy verbatim into the repo)

```lua
--!strict
-- Critter Snack Heist: shared types. Contract version 1. See docs/CONTRACTS.md.

------------------------------------------------------------------ enums
export type Role = "Critter" | "Ranger"
export type CritterState = "Safe" | "Sneaking" | "Hidden" | "Bubbled" | "InPen" | "Immune"
export type Species = "Raccoon" | "Possum" | "Squirrel" | "Hedgehog"
export type Tier = "Common" | "Rare" | "Epic" | "Legendary"
export type ZoneState = "Open" | "Closing" | "Restocking"
export type ShieldReason = "None" | "Offline" | "Grace" | "Lock" | "PostRaid"
export type TrapType = "AlarmSqueaker" | "BananaPeel" | "StickyHoney" | "Sprinkler"
export type HideType = "Bin" | "Bush"
export type HoldPhase = "Begin" | "Complete" | "Cancel"
export type UpgradeKind = "Bag" | "Den"
export type PingType = "GoHere" | "Snacks" | "Ranger" | "Help" | "Golden" | "FollowMe" | "Wait" | "Nice"
export type CosmeticSlot = "Outfit" | "Trail" | "Emote" | "NetColor" | "BubbleColor" | "RideSkin" | "Decor" | "NameTag"
export type PayoutSource = "Sell" | "FirstHaul" | "DenJar" | "DenIncomeAuto" | "RangerSalary" | "CatchBounty"
	| "ReturnBonus" | "PatrolBeacon" | "GoldenAssist" | "Purchase" | "Gift" | "Reward" | "AdDouble" | "Leftovers"
export type ClaimKind = "Daily" | "VipDaily" | "DenClubStipend" | "SeasonMilestone" | "InviteReward" | "SnackPass"
export type ErrorCode = "RateLimited" | "BadPayload" | "WrongRole" | "WrongState" | "TooFar" | "OnCooldown"
	| "NotOwner" | "NotEnoughCrumbs" | "NotEnoughCaps" | "BagFull" | "PantryFull" | "MaxLevel" | "Locked"
	| "ZoneClosed" | "RangerCapFull" | "NotEligible" | "AlreadyClaimed" | "Unavailable" | "DataNotLoaded"

export type SnackId = string      -- "snack_cookie_choc"
export type ZoneId = string       -- "zone_bakery"
export type CosmeticId = string   -- "outfit_picnic"
export type ProductKey = string   -- key in Config/Monetization.Products
export type PassKey = "GoldenWhiskerClub" | "DoubleCrumbs" | "BottomlessBackpack" | "BurrowBasement"
	| "CrumbJarAutopilot" | "ZoomiesRidePack" | "SnackPassPremium"

export type Result<T> = { ok: true, data: T } | { ok: false, err: ErrorCode }

------------------------------------------------------------------ config shapes
export type SnackDef = {
	id: SnackId, displayName: string, tier: Tier,
	value: number, weight: number,          -- from SPEC §4.2 via tier
	isGoldenOnly: boolean,                  -- Golden variants only spawn through GoldenService
	zoneIds: { ZoneId }, modelName: string, -- ReplicatedStorage.Assets.Snacks[modelName]
	bookPage: number,
}
export type ZoneDef = {
	id: ZoneId, displayName: string, tier: number, unlockDenLevel: number,
	odds: { C: number, R: number, E: number, L: number }, alarmCount: number, cycleOffset: number,
}
export type TrapDef = { type: TrapType, unlockCost: number, rearmSeconds: number }

------------------------------------------------------------------ runtime
-- A snack that exists in the world or on a critter's head (mirrors `Snack` tag attributes).
export type SnackItem = {
	uid: string,              -- HttpService:GenerateGUID(false); stable while the snack exists
	snackId: SnackId, tier: Tier, value: number, weight: number,
	isGolden: boolean,
	carrierUserId: number,    -- 0 = in world
	fromPlotIndex: number,    -- 0 = not raided; else den it was raided from
	crewBonus: number,        -- 0..0.30, captured at extraction
}

------------------------------------------------------------------ save data (PlayerData_v1)
export type PantryItem = { snackId: SnackId, crewBonus: number }   -- crewBonus captured at HollowGate

export type DenState = {
	denLevel: number,                 -- 0..12 (MVP)
	bagLevel: number,                 -- 0..25
	shelves: { SnackId },             -- index = ShelfSlot.SlotIndex, "" = empty; length = shelf count
	traps: { string },                -- index = TrapSlot.SlotIndex, TrapType or "" (string for DataStore safety)
	pantry: { PantryItem },           -- max Constants.PANTRY_MAX
	jarCrumbs: number,                -- uncollected Crumb Jar
}

export type SeasonBlock = {           -- everything here resets weekly (SPEC §4.8)
	seasonId: number,
	crumbs: number,
	crumbsEarned: number,             -- gross earned this season; drives Leftovers + LB_Crumbs
	hibernates: number,               -- n in H(n)
	den: DenState,
	catches: number, goldenFinds: number,
	milestonesClaimed: { [string]: boolean },  -- "10" | "25" | "50"
}

export type Settings = {
	reducedMotion: boolean, musicVolume: number, sfxVolume: number,   -- volumes 0..1
	showKeyHints: boolean,
}

export type SnackPassState = {       -- later (update 1); present in v1 so no migration is needed
	chapterId: number, xp: number, level: number, premium: boolean,
	claimedFree: { [string]: boolean }, claimedPremium: { [string]: boolean },
}

export type PermanentBlock = {        -- never reset by Season or Hibernate
	snoozeStars: number,
	shinyCaps: number,
	snackBook: { [SnackId]: number },             -- times delivered home
	cosmetics: { [CosmeticId]: boolean },          -- owned
	equipped: { [string]: CosmeticId },           -- CosmeticSlot -> id
	species: Species,
	trapsUnlocked: { [string]: boolean },          -- TrapType -> true (blueprints)
	rangerRank: number, rangerXp: number,
	snackPass: SnackPassState,
	giftedPasses: { [string]: boolean },           -- PassKey -> true (gift grants; real passes come from MarketplaceService)
	giftTokens: { [string]: number },              -- PassKey -> unsent gift copies (§6.3)
	seasonBadges: { [string]: boolean },           -- "S<id>_<board>" top-100 badges
	tutorialStep: number, tutorialDone: boolean, firstHaulPaid: boolean,
	starterSackBought: boolean,
	invitedByUserId: number, inviteRewardClaimed: boolean,
	lastDailyDay: number, lastVipDailyDay: number, lastDenClubDay: number,   -- floor(unix/86400)
	settings: Settings,
}

export type ProfileMeta = {
	schemaVersion: number,            -- 1
	createdAt: number, lastOnlineAt: number, lastSaveAt: number,
	purchaseIds: { string },          -- ring buffer, last 100 PurchaseIds granted (idempotency authority)
	giftIds: { string },              -- ring buffer, last 100 gift PurchaseIds received
}

export type PlayerProfile = { meta: ProfileMeta, season: SeasonBlock, permanent: PermanentBlock }

------------------------------------------------------------------ client views
export type PlayerSnapshot = {
	serverTime: number,
	season: SeasonBlock,
	permanent: PermanentBlock,
	ownedPasses: { [string]: boolean },   -- PassKey -> owned (purchase or gift)
	denClubActive: boolean,
	plotIndex: number,
}
export type DataDelta = { path: { string }, value: unknown }   -- e.g. {"season","crumbs"} = 1650

export type CatalogEntry = {
	key: ProductKey, kind: "Pass" | "Product" | "Subscription",
	assetId: number | string,             -- pass id, product id, or subscription id "EXP-..."
	owned: boolean, eligible: boolean,    -- eligibility only; price is read client-side
	giftKey: ProductKey?,
}
export type ShopCatalog = { entries: { CatalogEntry }, promptsAllowed: boolean }

export type SellResult = { crumbs: number, sold: number, newBalance: number }
export type UpgradeResult = { kind: UpgradeKind, newLevel: number, newBalance: number }
export type RoleSwapResult = { role: Role, queuePosition: number }   -- 0 = not queued
export type HibernateResult = { snoozeStars: number, shinyCaps: number }

------------------------------------------------------------------ remote payloads (client -> server)
export type GrabSnackPayload = { phase: HoldPhase, snack: Model }
export type DropSnackPayload = { uid: string? }                          -- nil = top of stack
export type SellSnacksPayload = { pantryIndices: { number }? }           -- nil = sell all
export type DisplaySnackPayload = { pantryIndex: number, slotIndex: number }
export type RemoveDisplayPayload = { slotIndex: number }
export type UpgradePayload = { kind: UpgradeKind }
export type PlaceTrapPayload = { slotIndex: number, trapType: string }    -- "" = remove
export type RaidGrabPayload = { phase: HoldPhase, shelf: BasePart }
export type TargetPayload = { target: Player }                            -- Boop, CrewInvite, NetSwing hint
export type HoldTargetPayload = { phase: HoldPhase, target: Player }      -- PopBubble
export type HandOffPayload = { phase: HoldPhase, target: Player, uid: string? }
export type BubbleShotPayload = { direction: Vector3 }                    -- unit vector; origin is server-side
export type HidePayload = { spot: Model? }                                -- nil = leave hide spot
export type ReturnSnackPayload = { snack: Model }
export type PingPayload = { pingType: PingType, position: Vector3 }
export type EmotePayload = { emoteId: CosmeticId }
export type CrewRespondPayload = { inviteId: string, accept: boolean }
export type RidePayload = { action: "Spawn" | "Dismount", skin: CosmeticId? }
export type TutorialStepPayload = { step: number }
export type ClaimPayload = { kind: ClaimKind, id: string }
export type PurchasePayload = { key: ProductKey, giftTo: Player? }
export type SendGiftPayload = { passKey: PassKey, target: Player }
export type EquipPayload = { slot: CosmeticSlot, itemId: CosmeticId }     -- "" = unequip
export type CapShopPayload = { itemId: CosmeticId }

------------------------------------------------------------------ remote payloads (server -> client)
export type ZoneStatePayload = { zoneId: ZoneId, state: ZoneState, nextStateAt: number }
export type GoldenPayload = {
	phase: "Warning" | "Spawned" | "Grabbed" | "Delivered" | "Returned" | "Expired",
	zoneId: ZoneId, position: Vector3, at: number, byUserId: number,   -- byUserId 0 if none
}
export type CaughtPayload = { catcherUserId: number, droppedCount: number, penUntil: number }
export type PayoutPayload = { source: PayoutSource, amount: number, newBalance: number }
export type ToastPayload = { code: string, args: { [string]: string | number }? }   -- code = localization key
export type PingBroadcastPayload = { fromUserId: number, pingType: PingType, position: Vector3 }
export type EmoteBroadcastPayload = { fromUserId: number, emoteId: CosmeticId }
export type CrewInvitePayload = { inviteId: string, fromUserId: number, expiresAt: number }
export type SnackRushPayload = { activeUntil: number, buyerUserId: number }
export type SeasonPayload = { seasonId: number, endsAt: number, rolledOver: boolean }
export type RadarBlip = { userId: number, position: Vector3, kind: "Alarm" | "Whistle" | "Squeaker", untilAt: number }
export type EffectPayload = { effect: string, position: Vector3, userId: number }   -- effect = VFX id

return {}
```

### 2.2 `Shared/Constants.luau` (example; numbers are SPEC values, tuned only here)

```lua
--!strict
local Constants = {
	CONTRACT_VERSION = 1,
	SCHEMA_VERSION = 1,

	-- movement (SPEC §2, §3.4)
	CRITTER_BASE_SPEED = 18, LOAD_SLOW_TO_FULL = 0.30, LOAD_SLOW_OVER = 0.30,
	SCURRY_SPEED = 26, SCURRY_TIME = 0.6, SCURRY_COOLDOWN = 8,
	RANGER_WALK = 17, RANGER_SPRINT = 22, SPRINT_TIME = 3, SPRINT_COOLDOWN = 6,
	BAG_BASE = 6, BAG_PER_LEVEL = 2, BACKPACK_MULT = 1.5, HEAD_STACK_SACK_AT = 10,

	-- critter actions
	GRAB_HOLD = 0.3, HIDE_MAX = 6, HIDE_COOLDOWN = 10, POP_HOLD = 1, HANDOFF_HOLD = 0.5,
	RAID_HOLD = 2, BOOP_RANGE = 6, NEWBIE_GLOW = 120,

	-- ranger kit
	NET_RANGE = 8, NET_COOLDOWN = 1.2,
	BUBBLE_RANGE = 40, BUBBLE_SPEED = 60, BUBBLE_TIME = 2.5, BUBBLE_COOLDOWN = 6,
	WHISTLE_RADIUS = 30, WHISTLE_REVEAL = 3, WHISTLE_COOLDOWN = 20,
	PEN_EXIT_NO_NET = 15, RANGER_CAP_FRACTION = 0.30, ROLE_SWAP_COOLDOWN = 60, ROLE_SWAP_ANIM = 3,
	COFFEE_RADIUS = 25, COFFEE_TIME = 20, BEACON_PAY = 15, BEACON_COOLDOWN = 60,
	ON_PATROL_MOVE = 60, ON_PATROL_WINDOW = 30, STREAK_RESET = 180,

	-- catch / pen
	PEN_TIME = 15, DROP_FRACTION = 0.30, FRESH_START = 5, DROPPED_LIFETIME = 20, RETURN_FRACTION = 0.20,

	-- zones / golden
	ZONE_OPEN = 210, ZONE_CLOSING = 30, ZONE_RESTOCK = 60,
	GOLDEN_TICK = 300, GOLDEN_CHANCE = 0.25, GOLDEN_PITY = 900, GOLDEN_WARNING = 10,

	-- den / economy
	PANTRY_MAX = 40, SHELF_CAP = 20, BASEMENT_SHELVES = 6, TRAP_SLOT_CAP = 8, SAFE_SHELVES = 2,
	INCOME_RATE = 0.0004, OFFLINE_FRACTION = 0.25, OFFLINE_CAP = 8 * 3600,
	RAIDABLE_DEN_LEVEL = 3, RAID_MAX_PER_HOUR = 3, LOGIN_GRACE = 60,
	DOOR_LOCK = 60, DOOR_LOCK_COOLDOWN = 180, POST_RAID_LOCK = 180,
	HIBERNATE_DEN_LEVEL = 8, HIBERNATE_BASE = 40000, HIBERNATE_GROWTH = 2.5, HIBERNATE_CRUMBS_AFTER = 150,
	LEFTOVERS_FRACTION = 0.05, LEFTOVERS_CAP = 10000,
	CREW_MAX = 4, CREW_BONUS_EACH = 0.10, CREW_BONUS_MAX = 0.30, CREW_RANGE = 60,
	FRIEND_BONUS_EACH = 0.10, FRIEND_BONUS_MAX = 0.20, GOLDEN_ASSIST_RANGE = 30, GOLDEN_ASSIST = 0.10,

	-- season (SPEC §4.8): Season 1 epoch = Mon 2026-01-05 17:00:00 UTC
	SEASON_EPOCH = 1767632400, SEASON_LENGTH = 7 * 86400,

	-- persistence
	AUTOSAVE_INTERVAL = 60, LEADERBOARD_WRITE_INTERVAL = 120, RING_BUFFER = 100,

	-- server-side validation slack
	RANGE_SLACK = 2.0,        -- studs added to every proximity check
	HOLD_SLACK = 0.05,        -- seconds a hold may complete early
}
return table.freeze(Constants)
```

---

## 3. Remotes

Defined in `Shared/Remotes.luau`; instances in `ReplicatedStorage.Remotes`. RE = RemoteEvent, RF = RemoteFunction, URE = UnreliableRemoteEvent.

### 3.1 Server pipeline for every client→server remote (`RemoteGuard.wrap`)
1. Profile loaded, else drop (RF returns `{ok=false, err="DataNotLoaded"}`).
2. Payload is a table; every field passes a runtime type check (`typeof`, finite numbers, `Vector3` magnitude bounds, Instance `IsA` + `CollectionService:HasTag`, strings ≤ 64 chars). Fail → drop + strike.
3. Per-player, per-remote token bucket (table below: sustained/s, burst = 2×). Over limit → drop silently (RF: `RateLimited`) + strike.
4. Global per-player cap: 30 requests/s across all remotes. Strikes are logged to TelemetryService; > 200 strikes/min → kick with a friendly reconnect message (never ban automatically).
5. Handler validates game rules. Failure → no state change, `NotifyToast` with an error code where the player would be confused otherwise.

**Hold actions** (`phase`): `Begin` records `{t = now, target}` server-side; `Complete` succeeds only if the same target, `now − t ≥ hold − HOLD_SLACK`, and range/state still valid; `Cancel` or any state change clears it.

**Range checks** use server positions of `HumanoidRootPart` vs. the target's pivot, `range + RANGE_SLACK`.

### 3.2 Client → server intents

| Remote | Kind | Payload | Rate /s | Server validation | Response / broadcast |
|---|---|---|---|---|---|
| `RequestGrabSnack` | RE | `GrabSnackPayload` | 4 | Critter; not InPen/Bubbled/Hidden; snack tagged `Snack`, `CarrierUserId==0`, `ReservedForUserId` 0 or self; zone not `Restocking`; ≤ 6 + slack studs; hold 0.3 s; `CarryWeight + Weight ≤ C_max` | Sets `CarrierUserId`, player `Carry*` attrs, `CritterState=Sneaking`; Golden → `NotifyGoldenSnack{Grabbed}`. Fail: `BagFull` toast |
| `RequestDropSnack` | RE | `DropSnackPayload` | 2 | Carrying that uid (or any) | Snack spills as world pickup, `IsDropped=true`, `DespawnAt=now+20` |
| `RequestSellSnacks` | RF | `SellSnacksPayload` | 1 | Critter; Safe; ≤ 12 studs of a `SnackSwap`; indices valid & unique | `Result<SellResult>` + `NotifyPayout{Sell}`; first ever sale also `FirstHaul` +55 |
| `RequestDisplaySnack` | RE | `DisplaySnackPayload` | 4 | Owns plot; inside `BurrowRing` ≤ 20 studs of the slot; slot ≤ shelf count & empty; pantry index valid | `ShelfSlot.SnackId` set; `PlayerDataChanged` |
| `RequestRemoveDisplay` | RE | `RemoveDisplayPayload` | 4 | Owns plot; ≤ 20 studs; pantry < 40 | Snack back to pantry |
| `RequestCollectJar` | RE | `{}` | 1 | ≤ 10 studs of own `CrumbJar` | `NotifyPayout{DenJar}`; `StoredCrumbs=0` |
| `RequestUpgrade` | RF | `UpgradePayload` | 2 | In `HollowSafeZone`/`BurrowRing`; not max level; crumbs ≥ `Formulas.cost(kind, lv+1)` | `Result<UpgradeResult>`; den rebuild if Den |
| `RequestPlaceTrap` | RF | `PlaceTrapPayload` | 2 | Owns plot; slot ≤ trap slots; trap type valid; unlocked or crumbs ≥ `unlockCost` (first time unlocks blueprint) | `Result<{}>`; `TrapSlot.TrapType/Armed` |
| `RequestDenLock` | RE | `{}` | 0.5 | Owner online; cooldown 180 s | `DenPlot.ShieldUntil=now+60`, `ShieldReason=Lock` |
| `RequestRaidGrab` | RE | `RaidGrabPayload` | 2 | Critter; in `BurrowRing`; shelf's den: owner online, `DenLevel≥3`, `ShieldUntil<now`, not own/crew den, slot not `IsSafeShelf`, den raid count < 3 in last hour; raider holds no other raided snack; ≤ 6 studs; hold 2 s | Snack moves to raider (`FromPlotIndex` set), raider Sneaking; owner + crew `NotifyToast{den_raided}`; traps evaluated server-side |
| `RequestBoop` | RE | `TargetPayload` | 2 | Caller is owner or owner's crew of the target's `FromPlotIndex` snack; ≤ 6 studs | Snack returns to its shelf; `NotifyEffect{boop}` |
| `RequestRoleSwap` | RF | `{ to: Role }` | 0.5 | ≤ 12 studs of `RangerStation`; not carrying; not Sneaking; 60 s cooldown; to Ranger: cap `max(1, floor(0.3×players))` else queue | `Result<RoleSwapResult>`; `Role` attr after 3 s anim |
| `RequestNetSwing` | RE | `TargetPayload` (target is a hint, may be nil) | 2 | Ranger; cooldown 1.2 s; Ranger & target outside `HollowSafeZone`/`BurrowRing`; target `Sneaking` or `Bubbled` (Hidden only while `RevealedUntil>now`); not Immune/Newbie; not same crew; target > 15 studs from every `PenExit`; ≤ 8 + slack studs; LOS raycast | Catch → `PenService` → `NotifyCaught` (critter), `NotifyPayout{CatchBounty}` (ranger); always `NotifyEffect{net_swing}` |
| `RequestBubbleShot` | RE | `BubbleShotPayload` | 1 | Ranger; cooldown 6 s; `direction` unit (±0.01); same zone restrictions | Server simulates projectile from Ranger head (40 studs, 60 studs/s); hit → `Bubbled` 2.5 s |
| `RequestWhistle` | RE | `{}` | 0.5 | Ranger; cooldown 20 s | Critters ≤ 30 studs get `RevealedUntil=now+3`; Hidden ones popped out; `NotifyRangerRadar` |
| `RequestSprint` | RE | `{}` | 1 | Ranger; cooldown 6 s | Server sets speed 22 for 3 s |
| `RequestScurry` | RE | `{}` | 1 | Critter; not Bubbled/InPen/Hidden; cooldown 8 s | Server sets speed 26 for 0.6 s |
| `RequestHide` | RE | `HidePayload` | 1 | Critter; spot tagged `HideSpot`, `Occupied=false`; ≤ 6 studs; cooldown 10 s; not Bubbled/InPen | `CritterState=Hidden`, `Occupied=true`; auto-exit at 6 s |
| `RequestPopBubble` | RE | `HoldTargetPayload` | 2 | Critter; target crewmate & `Bubbled`; ≤ 6 studs; hold 1 s | Target back to Sneaking |
| `RequestHandOff` | RE | `HandOffPayload` | 2 | Both crew Critters; ≤ 8 studs; hold 0.5 s; receiver capacity ok; Golden allowed | Snack carrier changes |
| `RequestReturnSnack` | RE | `ReturnSnackPayload` | 4 | Ranger; snack `IsDropped=true`, `CarrierUserId==0`; ≤ 8 studs | Snack removed; `NotifyPayout{ReturnBonus}` 20 % value |
| `RequestPing` | RE | `PingPayload` | 0.67 (burst 3) | `position` ≤ 500 studs from caller | `NotifyPing` to crew, or players ≤ 80 studs if no crew |
| `RequestEmote` | RE | `EmotePayload` | 0.5 | Emote owned or free | Server plays animation; `NotifyEmote` to ≤ 80 studs |
| `RequestCrewInvite` | RE | `TargetPayload` | 0.33 | Target not self, not in full crew; caller crew < 4; ≤ 3 pending invites; 30 s expiry | `NotifyCrewInvite` to target |
| `RequestCrewRespond` | RE | `CrewRespondPayload` | 1 | Invite exists, not expired, addressed to caller | `CrewId` attr on members; toast |
| `RequestCrewLeave` | RE | `{}` | 0.2 | In a crew | `CrewId=""` |
| `RequestHibernate` | RF | `{}` | 0.2 | Den ≥ 8; crumbs ≥ `H(n)`; Safe | `Result<HibernateResult>`; full snapshot push |
| `RequestRide` | RE | `RidePayload` | 0.5 | Critter; Den ≥ 3; skin owned/free; Spawn only ≤ 15 studs of own `RideDock` or in Hollow; 5 s cooldown | Server spawns ride (server-owned physics) |
| `RequestTutorialStep` | RE | `TutorialStepPayload` | 1 | `step == tutorialStep + 1` AND server-observed condition for that step (e.g. grabbed 6, crossed gate) | `PlayerDataChanged`; rewards granted by the gameplay event, never by this remote |
| `RequestClaimReward` | RF | `ClaimPayload` | 1 | Per kind: day index advanced, VIP/Den Club ownership, milestone reached & unclaimed, invite pending | `Result<{}>` + `NotifyPayout{Reward}` |
| `RequestRewardedAd` | RF | `{ placement: "DoubleHaul" }` | 0.2 | Ad availability (`GetAdAvailabilityNowAsync`), age-eligible per PolicyService, last sell ≤ 120 s ago, ≤ 1 per 10 min | `Result<{}>`; reward granted via ProcessReceipt of `Ad_DoubleHaul` |
| `RequestPlayerSnapshot` | RF | `{}` | 0.2 | — | `PlayerSnapshot` |
| `RequestShopCatalog` | RF | `{}` | 0.2 | — | `ShopCatalog` (ids + owned/eligible; **no prices**) |
| `RequestPurchase` | RE | `PurchasePayload` | 0.5 | `CritterState` not Sneaking/Bubbled/InPen/Hidden; key exists; eligibility (once-per-account, not owned); gift: target in server, not self, doesn't own | Server calls `PromptProductPurchase` / `PromptGamePassPurchase` / `PromptSubscriptionPurchase`; remembers `giftTo` for 5 min |
| `RequestSendGift` | RE | `SendGiftPayload` | 0.2 | `giftTokens[passKey] ≥ 1`; target in server, doesn't own | Writes `Gifts_v1` mailbox; token −1 |
| `RequestSetSpecies` | RE | `{ species: Species }` | 0.5 | Safe | `Species` attr + rebuild character |
| `RequestEquipCosmetic` | RE | `EquipPayload` | 2 | Owned (or `""`) and slot matches item | `PlayerDataChanged`; appearance applied server-side |
| `RequestSaveSettings` | RE | `{ settings: Settings }` | 1 | Booleans/numbers clamped 0..1 | Saved; no broadcast |
| `RequestCapShopBuy` | RF | `CapShopPayload` | 1 | Item in this week's rotation; caps ≥ cost; not owned | `Result<{}>` |

### 3.3 Server → client

| Remote | Kind | Payload | To | When |
|---|---|---|---|---|
| `PlayerDataChanged` | RE | `{ DataDelta }` | owner | Batched once per Heartbeat when profile fields change |
| `ZoneStateChanged` | RE | `ZoneStatePayload` | all | Each zone transition (needed because zones stream Atomic and may not be loaded) |
| `NotifyGoldenSnack` | RE | `GoldenPayload` | all | Warning (−10 s), Spawned, Grabbed, Delivered, Returned, Expired |
| `NotifyCaught` | RE | `CaughtPayload` | caught critter | On catch |
| `NotifyPayout` | RE | `PayoutPayload` | owner | Any crumbs/caps gain |
| `NotifyToast` | RE | `ToastPayload` | one or all | Info and error codes (localization keys) |
| `NotifyPing` | RE | `PingBroadcastPayload` | crew / nearby | Relay of `RequestPing` |
| `NotifyEmote` | RE | `EmoteBroadcastPayload` | ≤ 80 studs | Emote icon bubble |
| `NotifyCrewInvite` | RE | `CrewInvitePayload` | invitee | Crew invite card |
| `SnackRushChanged` | RE | `SnackRushPayload` | all | Rush start/extend/end |
| `SeasonChanged` | RE | `SeasonPayload` | all | Server start (sync) and live rollover |
| `NotifyRangerRadar` | **URE** | `{ RadarBlip }` (≤ 12) | Rangers; den owner + crew for Squeaker | 4 Hz while any blip is active |
| `NotifyEffect` | **URE** | `EffectPayload` | players ≤ 150 studs | Cosmetic VFX/SFX only (net whoosh, bubble pop, trap trigger). Never game state |

Unreliable payloads stay under ~900 bytes; losing one must never matter.

---

## 4. Attributes the client may read

All are **written by the server only**. Clients may set local-only attributes (they don't replicate); the server never reads client attributes. Prefix any client-local attribute with `Local`.

### 4.1 Player attributes
| Name | Type | Writer | Notes |
|---|---|---|---|
| `Role` | string | RoleService | `Critter` / `Ranger` |
| `CritterState` | string | CritterService | Safe/Sneaking/Hidden/Bubbled/InPen/Immune |
| `Species` | string | CritterService | |
| `CarryWeight` / `CarryCapacity` / `CarryValue` | number | SnackService | `CarryCapacity` = `C_max` |
| `CrewId` | string | CrewService | `""` = no crew |
| `DenPlotIndex` | number | DenService | |
| `SnoozeStars` | number | EconomyService | |
| `RangerRank` | number | RangerService | |
| `CatchStreak` | number | RangerService | |
| `OnPatrol` | bool | RangerService | |
| `NewbieUntil` | number | CritterService | server time |
| `PenUntil` | number | PenService | new; Pen countdown |
| `ImmuneUntil` | number | PenService | new; Fresh Start countdown |
| `RevealedUntil` | number | RangerService / TrapService | new; Whistle or Alarm Squeaker outline |
| `CoffeeBreak` | bool | RangerService | new; "Go patrol!" nudge |
| `RangerQueuePos` | number | RoleService | new; 0 = not queued |

`leaderstats` (IntValues, player list only): `Crumbs`, `Stars`.

### 4.2 Instance attributes
SPEC §8.1 table applies unchanged, plus:

| Tag | Added / changed attribute | Type | Purpose |
|---|---|---|---|
| `Snack` | `Uid` | string | Payload key for drop/hand-off; stable id |
| `Snack` | `ReservedForUserId` | number | Tutorial personal snacks; 0 = anyone |
| `Snack` | `IsDropped` | bool | Only dropped snacks can be Returned |
| `Snack` | `FromPlotIndex` | number | Raided snack origin; 0 = not raided |
| `Snack` | `Tier` | string | Values fixed to `Common`/`Rare`/`Epic`/`Legendary` |
| `DenPlot` | `ShieldReason` | string | Adds `None` |
| `TrapSlot` | `TrapType` | string | Values are `TrapType` enum or `""` |

### 4.3 `ReplicatedStorage.ServerState` (Configuration, new)
| Attribute | Type | Writer |
|---|---|---|
| `SeasonId` / `SeasonEndsAt` | number | SeasonService |
| `SnackRushUntil` / `SnackRushBuyerUserId` | number | ShopService |
| `NextGoldenTickAt` | number | GoldenService |
| `RangerCount` / `RangerCap` | number | RoleService |
| `ContractVersion` | number | Main |

---

## 5. DataStores

### 5.1 Stores
| Store | Type | Key | Holds | Writes |
|---|---|---|---|---|
| `PlayerData_v1` | DataStore via ProfileStore | `u_<UserId>` | `PlayerProfile` (§2.1) | Session-locked; autosave 60 s, on leave, on `BindToClose` |
| `Receipts_v1` | DataStore | `r_<PurchaseId>` | `{userId, productKey, grantedAt, giftTo}` audit + secondary dedupe | After grant, best effort |
| `Gifts_v1` | DataStore | `g_<TargetUserId>` | Mailbox `{ {purchaseId, passKey, fromUserId, at} }` | `UpdateAsync` append; target's server drains |
| `SeasonMeta_v1` | DataStore | `current` | Optional override `{seasonId, endsAt}` for emergencies | Manual only |
| `LB_Crumbs_S<n>` / `LB_Catches_S<n>` / `LB_Golden_S<n>` | OrderedDataStore | `u_<UserId>` | Integers: `crumbsEarned`, `catches`, `goldenFinds` | Every 120 s if changed, and on leave |
| `LB_Stars_All` | OrderedDataStore | `u_<UserId>` | `snoozeStars` | Same |

### 5.2 Profile v1 defaults
| Field | Default |
|---|---|
| `meta` | `schemaVersion=1, createdAt=now, lastOnlineAt=now, lastSaveAt=0, purchaseIds={}, giftIds={}` |
| `season` | `seasonId=current, crumbs=0, crumbsEarned=0, hibernates=0, catches=0, goldenFinds=0, milestonesClaimed={}` |
| `season.den` | `denLevel=0, bagLevel=0, shelves={"","","",""}, traps={"",""}, pantry={}, jarCrumbs=0` |
| `permanent` | `snoozeStars=0, shinyCaps=0, snackBook={}, cosmetics={}, equipped={}, species=<random>, trapsUnlocked={}, rangerRank=1, rangerXp=0, giftedPasses={}, giftTokens={}, seasonBadges={}, tutorialStep=0, tutorialDone=false, firstHaulPaid=false, starterSackBought=false, invitedByUserId=0, inviteRewardClaimed=false, lastDailyDay=0, lastVipDailyDay=0, lastDenClubDay=0` |
| `permanent.settings` | `reducedMotion=false, musicVolume=0.6, sfxVolume=0.8, showKeyHints=true` |
| `permanent.snackPass` | `chapterId=0, xp=0, level=0, premium=false, claimedFree={}, claimedPremium={}` |

DataStore safety: no `Vector3`/Instances, no sparse arrays (empty shelves are `""`), string keys in all dictionaries, numbers finite.

### 5.3 Session locking and load order
ProfileStore (loleris) handles the lock (session metadata + MessagingService steal request). On `PlayerAdded`:
1. `StartSessionAsync("u_"..UserId, {Cancel = player left})`. Failure → kick with "Couldn't load your den, please rejoin".
2. `Migrations.run(data)` (§5.6), then `profile:Reconcile()` to fill defaults.
3. **Offline income:** `dt = min(now − lastOnlineAt, 8 h)`, clipped to end at the stored season's end. `jarCrumbs += rate(shelves, denLevel, stars) × 0.25 × dt` (to `crumbs` with Autopilot). Counts toward `crumbsEarned`.
4. **Season rollover** if `season.seasonId ≠ SeasonClock.current()` (§5.4).
5. Drain `Gifts_v1` mailbox; dedupe by `meta.giftIds`.
6. Set `lastOnlineAt=now`; assign `DenPlot`; set shield `Grace` 60 s; set attributes; client may now call `RequestPlayerSnapshot`.

On leave: drop carried snacks if Sneaking (SPEC §10), `lastOnlineAt=now`, write leaderboards, `profile:EndSession()`. `BindToClose` ends all sessions (≤ 25 s budget).

### 5.4 Weekly Season
- `SeasonClock.current(t) = floor((t − SEASON_EPOCH) / SEASON_LENGTH) + 1` (Season 1 = Mon 2026-01-05 17:00 UTC). `endsAt = SEASON_EPOCH + current × SEASON_LENGTH`. Deterministic on every server, no DataStore read. `SeasonMeta_v1.current` is only read at server start as an override.
- **Rollover function** (same code on load and live at `SeasonEndsAt` for everyone in the server):

| Step | Action |
|---|---|
| 1 | Season milestone Shiny Caps for unclaimed milestones reached in the old season (auto-granted) |
| 2 | `leftovers = min(floor(0.05 × crumbsEarned), 10000)` |
| 3 | Snack Book entries are already permanent (written at delivery) |
| 4 | Replace `season` with defaults: `seasonId=current`, `crumbs=leftovers`; den/bag 0, shelves, pantry, traps, jar, hibernates, catches, goldenFinds, milestones cleared. `trapsUnlocked` kept (free re-place) |
| 5 | `NotifyPayout{Leftovers}` and `SeasonChanged{rolledOver=true}`; live: world/carried snacks of this player removed, den rebuilt |
| 6 | Top-100 badge: LeaderboardService caches `GetSortedAsync` top 100 of the previous season's boards once per server; grants `seasonBadges["S<n>_<Board>"]` on load |

Never reset: everything in `permanent` and `meta`.

### 5.5 Purchase idempotency
Authority = `meta.purchaseIds` in the profile, saved atomically with the grant (ProfileStore pattern). `Receipts_v1` is the audit trail and a second check for ids older than the 100-entry ring. Flow in §6.2.

### 5.6 Migrations
| Rule | Detail |
|---|---|
| Version field | `meta.schemaVersion` |
| Code | `Server/Services/DataService/Migrations.luau`: ordered `{[from]: (data) -> data}`; run `while v < SCHEMA_VERSION` then Reconcile |
| Additive changes | Add field + default; bump version only when a transform is needed |
| Renames/semantic changes | Migration function; old field removed in the same step |
| Breaking change | New store `PlayerData_v2`; on first load read `v1`, migrate, write `v2`; keep `v1` read-only 90 days |
| Guard | A server whose `SCHEMA_VERSION` is lower than the loaded data's refuses to save (kick "Update available, rejoin") so old servers never downgrade data |
| Test | Migrations unit-tested with saved v1 fixtures in Studio MCP playtests |

---

## 6. Monetization

### 6.1 Registry shape (`Shared/Config/Monetization.luau`)
IDs are `0` placeholders until the owner creates the items. **No price fields exist by design**: UI reads prices with `MarketplaceService:GetProductInfoAsync(id, infoType)` on the client (shows that viewer's regional/Plus price).

```lua
--!strict
export type PassDef = { id: number, giftProduct: string?, ladder: ("CrumbMult" | "DenMult" | "Backpack")?, tierValue: number? }
export type Grant =
	{ kind: "Crumbs", amount: number }
	| { kind: "Bundle", gumdrops: number, cosmetics: { string } }
	| { kind: "Cosmetic", itemId: string }
	| { kind: "GiftPass", passKey: string }
	| { kind: "SnackRush", seconds: number }
	| { kind: "AdDoubleHaul" }
	| { kind: "PassLevelSkip", levels: number }
export type ProductDef = { id: number, grant: Grant, oncePerAccount: boolean?, phase: "MVP" | "Update1" }

local M = {}
M.Passes = {
	GoldenWhiskerClub  = { id = 0, giftProduct = "Gift_GoldenWhiskerClub" },
	-- Tiered ladders (SPEC §6.2): highest owned tier in a ladder applies; tiers never stack.
	CrumbMult2x  = { id = 0, giftProduct = "Gift_CrumbMult2x",  ladder = "CrumbMult", tierValue = 2 },
	CrumbMult4x  = { id = 0, giftProduct = "Gift_CrumbMult4x",  ladder = "CrumbMult", tierValue = 4 },
	CrumbMult8x  = { id = 0, giftProduct = "Gift_CrumbMult8x",  ladder = "CrumbMult", tierValue = 8 },
	CrumbMult16x = { id = 0, giftProduct = "Gift_CrumbMult16x", ladder = "CrumbMult", tierValue = 16 },
	DenMult2x    = { id = 0, giftProduct = "Gift_DenMult2x", ladder = "DenMult", tierValue = 2 },
	DenMult4x    = { id = 0, giftProduct = "Gift_DenMult4x", ladder = "DenMult", tierValue = 4 },
	DenMult8x    = { id = 0, giftProduct = "Gift_DenMult8x", ladder = "DenMult", tierValue = 8 },
	Backpack150  = { id = 0, giftProduct = "Gift_Backpack150", ladder = "Backpack", tierValue = 1.5 },
	Backpack200  = { id = 0, giftProduct = "Gift_Backpack200", ladder = "Backpack", tierValue = 2 },
	Backpack300  = { id = 0, giftProduct = "Gift_Backpack300", ladder = "Backpack", tierValue = 3 },
	BurrowBasement     = { id = 0, giftProduct = "Gift_BurrowBasement" },
	CrumbJarAutopilot  = { id = 0, giftProduct = "Gift_CrumbJarAutopilot" },
	ZoomiesRidePack    = { id = 0, giftProduct = "Gift_ZoomiesRidePack" },
	SnackPassPremium   = { id = 0, giftProduct = "Gift_SnackPassPremium" },   -- Update1
} :: { [string]: PassDef }
M.Products = {
	StarterSnackSack = { id = 0, oncePerAccount = true, phase = "MVP",
		grant = { kind = "Bundle", gumdrops = 1000, cosmetics = { "outfit_picnic", "ridepaint_picnic" } } },
	-- Gumdrops value ladder (SPEC §6.1). Gumdrops are permanent (profile.permanent.gumdrops), never Season-reset.
	Gumdrops_Handful = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 250 } },
	Gumdrops_Pouch   = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 550 } },
	Gumdrops_Basket  = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 1600 } },
	Gumdrops_Crate   = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 3500 } },
	Gumdrops_Wagon   = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 8000 } },
	Gumdrops_Trove   = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 23000 } },
	SnackRush_10 = { id = 0, phase = "MVP", grant = { kind = "SnackRush", seconds = 600 } },
	SnackRush_30 = { id = 0, phase = "MVP", grant = { kind = "SnackRush", seconds = 1800 } },
	Ad_DoubleHaul = { id = 0, phase = "MVP", grant = { kind = "AdDoubleHaul" } },   -- rewarded-ad reward product
	Gift_GoldenWhiskerClub = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "GoldenWhiskerClub" } },
	-- ...one Gift_<PassKey> per pass above
	SnackPassSkip = { id = 0, phase = "Update1", grant = { kind = "PassLevelSkip", levels = 1 } },
	-- Cosmetic_<itemId> entries are generated from Config/Cosmetics (each CosmeticDef has productId)
} :: { [string]: ProductDef }
M.Subscriptions = { DenClub = { id = "EXP-0000000000", phase = "Update1" } }
M.PlusPrompt = { placement = "CrewServerMenu" }   -- PromptRobloxSubscriptionPurchase only there
return M
```

Pass ownership = cached `UserOwnsGamePassAsync` (refreshed on `PromptGamePassPurchaseFinished`) **or** `permanent.giftedPasses[key]`. Den Club = `GetUserSubscriptionStatusAsync`. A startup check asserts every MVP id ≠ 0 in live places (warn in Studio).

### 6.2 `ProcessReceipt` flow (ShopService)
| # | Step |
|---|---|
| 1 | Find loaded profile for `receipt.PlayerId`. Not loaded → `NotProcessedYet` |
| 2 | `PurchaseId ∈ meta.purchaseIds` → `PurchaseGranted` |
| 3 | Not in ring → read `Receipts_v1 r_<PurchaseId>`; exists → add to ring, `PurchaseGranted`. Read error → `NotProcessedYet` |
| 4 | Resolve `ProductId` → `ProductDef`. Unknown → log, `NotProcessedYet` |
| 5 | Apply grant to profile (Gift: `UpdateAsync Gifts_v1 g_<target>` appending `{purchaseId,…}`, skipping if already present; target from the 5-min `giftTo` memo, else +1 `giftTokens` for the buyer). Push `purchaseId` to ring (drop oldest past 100) |
| 6 | `profile:Save()` and wait for success. Failure → roll back in-memory grant, `NotProcessedYet` |
| 7 | Best-effort `SetAsync Receipts_v1 r_<PurchaseId>`; `NotifyPayout{Purchase/Gift}`; Snack Rush → `SnackRushChanged` + banner thanking buyer |
| 8 | Return `PurchaseGranted` |

Prompts are only ever issued by the server in response to `RequestPurchase`, so state gates (no prompt while Sneaking/Bubbled/InPen) can't be bypassed by UI bugs.

---

## 7. Anti-exploit checklist

| Area | Check | Owner service |
|---|---|---|
| Carry speed | WalkSpeed computed only on the server from `CarryWeight`/`C_base` (SPEC §3.4); Server Authority enabled for character movement; client WalkSpeed changes have no effect | MovementService |
| Speed/teleport audit | Every 0.25 s compare HRP displacement to `maxSpeed × dt × 1.25 + 3` (maxSpeed includes Scurry/Sprint/ride/trap push). 3 violations in 5 s → pull back to last valid position; persistent → strike log | MovementService |
| Fling / noclip | Ride and projectile physics server-owned; raycast between samples through `CanCollide` walls → rubber-band | MovementService |
| Extraction | `HollowGate` crossing detected server-side (spatial query at 5 Hz) and requires a valid path sample outside → inside; teleport into the Hollow while carrying = snacks dropped at last valid position | SnackService |
| Catch range | Net ≤ 8 + 2 studs from server positions, LOS raycast, cooldown, target state, exit-zone and safe-zone rules (§3.2); bubble is a server projectile; client never reports a hit | RangerService |
| Catch farming | No catch if same crew; no bounty within 60 s of catching the same critter twice; Newbie Glow and tutorial immune | RangerService |
| Den raid | Raider must be in `BurrowRing`, ≤ 6 studs, 2 s server-timed hold, den raidable checks, 3/hour cap, one raided snack at a time; delivery only by entering own `DenPlot` volume | RaidService |
| Den teleport | Entering a plot's interior from outside the Burrow Ring without passing the ring boundary → raid grabs refused for 10 s | RaidService |
| Pen | Pen position server-enforced; leaving the Pen volume early → returned; exit chosen by server | PenService |
| Remote spam | Token buckets per remote (§3.2), 30/s global, payload type checks, strings ≤ 64, numbers finite, arrays ≤ 40 | RemoteGuard |
| Currency | All crumb/caps math on server; client never sends amounts; integer-rounded; negative or NaN guards on every mutation | EconomyService |
| Duping | Single session lock; hand-off/drop/sell all operate on server uids; a uid can be in exactly one place (world, carrier, pantry, shelf) enforced by SnackService registry | SnackService |
| Role swap laundering | Blocked while carrying or Sneaking; 60 s cooldown; Rangers forced out of `BurrowRing` | RoleService |
| Purchases | Idempotent receipts (§6.2); server-issued prompts only; gifts via mailbox with purchaseId dedupe | ShopService |
| Tutorial/reward farming | Steps advance only on server-observed events; rewards from events, not from `RequestTutorialStep`/claims without server condition | TutorialService |
| Ads | Availability + age policy checked server-side; reward only through receipt | RewardedAdService |
| Telemetry | Strikes, rubber-bands, rejected catches logged per player for tuning (no auto-bans for kids) | TelemetryService |

---

## 8. Changes vs SPEC v0.1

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

## 8b. Changes in v0.2 (owner direction 2026-12-05)
- Paid currency is now **Gumdrops**, stored in `profile.permanent.gumdrops: number` (default 0), never reset by Season. Crumb Bags removed; Q1/Q2 below are resolved.
- New Remote `RequestSpendGumdrops` (RF, client -> server): `{ sku: string }` where sku is a key in `Config/GumdropShop` (cosmetics, Snack Rush, Pass skips, Crumb Boost). Server validates price from config, balance, and rate limit 2/s; returns `{ ok: boolean, newGumdrops: number, reason: string? }`.
- Player Attribute `Gumdrops: number` (server-written) for the HUD.
- Multiplier passes form ladders; server computes `effectiveTier(ladder) = max(tierValue of owned passes in ladder)`, default 1. Ranger median and leaderboards keep using unboosted crumbs.

## 8c. Changes in v0.3: Critter Power Levels (SPEC §4.9)
- Profile (permanent): `pawXp: number` (default 0), `power: { [Species]: number }` (default 1 each), `rangerBadge: number` (default 1). Never Season-reset.
- Shared config `Config/Power.luau`: arrays `XpCost[1..10]`, `GumdropCost[1..10]` from SPEC table; `SellBonusPerLv = 0.04`, `DenBonusPerLv = 0.03`, `RangerPayPerLv = 0.03`.
- New Remote `RequestUpgradePower` (RF, client -> server): `{ target: Species | "Ranger" }`. Server checks level < 11, `pawXp >= XpCost[lv]`, `gumdrops >= GumdropCost[lv]`, rate limit 2/s; deducts both atomically in the profile; returns `{ ok: boolean, newLevel: number, pawXp: number, gumdrops: number, reason: string? }`.
- Player Attributes (server-written): `PawXp: number`, `PowerLevel: number` (active species), `RangerBadge: number`.
- Power bonuses apply in SellService/DenService only; Ranger median and leaderboard writes use unboosted crumbs. Power must never feed drop or spawn odds.
- Gumdrop grants from play go through one `EconomyService:GrantGumdrops(player, amount, source)` with a per-source daily cap and analytics event, so free earn rates can be tuned live.

## 9. Open questions (owner / game-director)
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
