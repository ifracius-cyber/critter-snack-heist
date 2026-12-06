--!strict
-- Critter Snack Heist: shared types. Contract version 2 (SPEC v0.4). See docs/CONTRACTS.md §2.1.

------------------------------------------------------------------ enums
export type Role = "Critter" | "Ranger"                          -- kept for v1 code paths; Team is the source of truth
export type Team = "Civilian" | "Bandit" | "Ranger"
export type CritterState = "Free" | "Safe" | "Hidden" | "Bubbled" | "InPen" | "Immune" | "KO" | "Traveling"
export type Species = "Squirrel" | "Raccoon" | "Hamster" | "RedPanda"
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
	-- C13 spin-unlock gadgets (Config/Gadgets.SpinTypes)
	| "PillowPounder" | "FrostyPuffWand" | "RainbowBoomerang" | "LeafShieldCharm" | "BubblegumBomb" | "GlitterComet"
export type SellVenue = "SnackSwapCart" | "CrateDock" | "HollowMarket" | "SellStation" -- C9 SellStation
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
	| "Leftovers" | "Banked" | "Pickup" | "Raid" | "GadgetSale" | "BuildSale" | "Safe" | "Code"
export type ClaimKind = "Daily" | "VipDaily" | "DenClubStipend" | "SeasonMilestone" | "InviteReward" | "SnackPass"
export type ErrorCode = "RateLimited" | "BadPayload" | "WrongRole" | "WrongState" | "TooFar" | "OnCooldown"
	| "NotOwner" | "NotEnoughCrumbs" | "NotEnoughCaps" | "BagFull" | "PantryFull" | "MaxLevel" | "Locked"
	| "ZoneClosed" | "RangerCapFull" | "NotEligible" | "AlreadyClaimed" | "Unavailable" | "DataNotLoaded"
	-- v2
	| "NoCombatZone" | "WrongTeam" | "OutOfRange" | "NoLineOfSight" | "Carrying" | "NoKey" | "NoPicks"
	| "RaidCooldown" | "RaidCap" | "OwnerNotHome" | "BuildInvalid" | "BuildCap" | "TravelFailed" | "RideCooldown"
	| "NotEnoughGumdrops" | "InventoryFull"
	| "InvalidCode" | "CodeExpired"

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
	gadgetLevels: { [string]: number },  -- C13: gadget type -> level 2..6 (absent = 1); resets weekly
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

-- C13 den Spin Machine state (permanent). Earned in play only; never sold (Config/Spins, CONTRACTS §8l).
export type SpinState = {
	tickets: number,                      -- held spins (cap Spins.Earn.MaxTickets)
	progress: number,                     -- 0..1 toward the next ticket
	earnDay: number, earnedToday: number, -- UTC day index + tickets earned from play that day (DailyEarnCap)
	lastFreeDay: number,                  -- UTC day index of the last daily free spin
	gumDay: number, gumToday: number,     -- UTC day index + Gumdrop spins bought that day (Spins.Gumdrops.DailyCap)
	total: number,                        -- spins done
	sinceEpic: number, sinceLegendary: number,  -- pity counters
	gadgets: { [string]: boolean },       -- unlocked spin gadget types
	species: { [string]: boolean },       -- unlocked non-starter species (starters are implicit)
	parts: number,                        -- Gizmo Parts (gadget duplicates) for gadget level-ups
	history: { string },                  -- last Spins.HistoryMax result ids ("gadget:X" / "species:Y")
}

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
	codesRedeemed: { [string]: number }, -- CODE -> times redeemed (CONTRACTS §8e)
	denUnlocked: boolean,                 -- first den unlock at the end of the tutorial heist; needed to enter The Hollow
	spin: SpinState,                      -- C13 den Spin Machine (permanent unlocks, tickets, pity)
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

export type TravelTicket = { ticket: string, toPlace: PlaceKind, intent: TravelIntent, crewId: string, at: number, dest: string? } -- C10 dest = Config/ExitPoints destination id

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
