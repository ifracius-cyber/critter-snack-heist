--!strict
-- Critter Snack Heist: shared types. Contract version 1. See docs/CONTRACTS.md.
-- Copied from CONTRACTS §2.1, then §8b (Gumdrops, pass ladders) and §8c (Power Levels) deltas applied.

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
-- v0.2 (§8b / §6.1): tiered multiplier ladders replace DoubleCrumbs / BottomlessBackpack.
export type PassKey = "GoldenWhiskerClub"
	| "CrumbMult2x" | "CrumbMult4x" | "CrumbMult8x" | "CrumbMult16x"
	| "DenMult2x" | "DenMult4x" | "DenMult8x"
	| "Backpack150" | "Backpack200" | "Backpack300"
	| "BurrowBasement" | "CrumbJarAutopilot" | "ZoomiesRidePack" | "SnackPassPremium"
export type LadderKey = "CrumbMult" | "DenMult" | "Backpack"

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
	crumbsEarned: number,             -- gross earned this season (unboosted, §8b); drives Leftovers + LB_Crumbs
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
	-- v0.2 (§8b)
	gumdrops: number,                              -- premium currency, never Season-reset
	-- v0.3 (§8c)
	pawXp: number,                                 -- raw XP (UI shows x10)
	power: { [string]: number },                   -- Species -> Power Level 1..11
	rangerBadge: number,                           -- Ranger Badge level 1..11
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
-- inline payloads from the §3.2 table, named here for convenience
export type RoleSwapPayload = { to: Role }
export type SetSpeciesPayload = { species: Species }
export type SaveSettingsPayload = { settings: Settings }
export type RewardedAdPayload = { placement: "DoubleHaul" }
-- v0.2 (§8b)
export type SpendGumdropsPayload = { sku: string }                        -- key in Config/GumdropShop.Skus
export type SpendGumdropsResult = { ok: boolean, newGumdrops: number, reason: string? }
-- v0.3 (§8c)
export type PowerTarget = Species | "Ranger"
export type UpgradePowerPayload = { target: PowerTarget }
export type UpgradePowerResult = { ok: boolean, newLevel: number, pawXp: number, gumdrops: number, reason: string? }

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
