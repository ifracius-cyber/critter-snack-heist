--!strict
-- Monetization registry (CONTRACTS §6.1). IDs are 0 until the owner creates the items.
-- No price fields by design: clients read prices with MarketplaceService:GetProductInfoAsync.
-- ShopService skips every id of 0.

export type LadderKey = "CrumbMult" | "DenMult" | "Backpack"
export type PassDef = { id: number, giftProduct: string?, ladder: LadderKey?, tierValue: number?, matchesTier: number?, rideId: string? }
export type Grant =
	{ kind: "Crumbs", amount: number }
	| { kind: "Gumdrops", amount: number }
	| { kind: "Bundle", gumdrops: number, cosmetics: { string } }
	| { kind: "Cosmetic", itemId: string }
	| { kind: "GiftPass", passKey: string }
	| { kind: "SnackRush", seconds: number }
	| { kind: "AdDoubleHaul" }
	| { kind: "PassLevelSkip", levels: number }
	| { kind: "Skin", skinId: string }
export type Phase = "MVP" | "Update1"
export type ProductDef = { id: number, grant: Grant, oncePerAccount: boolean?, phase: Phase }
export type SubscriptionDef = { id: string, phase: Phase }

local Passes: { [string]: PassDef } = {
	GoldenWhiskerClub = { id = 0, giftProduct = "Gift_GoldenWhiskerClub" },
	-- Tiered ladders (SPEC §6.2): highest owned tier in a ladder applies; tiers never stack.
	CrumbMult2x = { id = 0, giftProduct = "Gift_CrumbMult2x", ladder = "CrumbMult", tierValue = 2 },
	CrumbMult4x = { id = 0, giftProduct = "Gift_CrumbMult4x", ladder = "CrumbMult", tierValue = 4 },
	CrumbMult8x = { id = 0, giftProduct = "Gift_CrumbMult8x", ladder = "CrumbMult", tierValue = 8 },
	CrumbMult16x = { id = 0, giftProduct = "Gift_CrumbMult16x", ladder = "CrumbMult", tierValue = 16 },
	DenMult2x = { id = 0, giftProduct = "Gift_DenMult2x", ladder = "DenMult", tierValue = 2 },
	DenMult4x = { id = 0, giftProduct = "Gift_DenMult4x", ladder = "DenMult", tierValue = 4 },
	DenMult8x = { id = 0, giftProduct = "Gift_DenMult8x", ladder = "DenMult", tierValue = 8 },
	Backpack150 = { id = 0, giftProduct = "Gift_Backpack150", ladder = "Backpack", tierValue = 1.5 },
	Backpack200 = { id = 0, giftProduct = "Gift_Backpack200", ladder = "Backpack", tierValue = 2 },
	Backpack300 = { id = 0, giftProduct = "Gift_Backpack300", ladder = "Backpack", tierValue = 3 },
	BurrowBasement = { id = 0, giftProduct = "Gift_BurrowBasement" },
	CrumbJarAutopilot = { id = 0, giftProduct = "Gift_CrumbJarAutopilot" },
	ZoomiesRidePack = { id = 0, giftProduct = "Gift_ZoomiesRidePack" },
	SnackPassPremium = { id = 0, giftProduct = "Gift_SnackPassPremium" },   -- Update1
	-- Robux rides (SPEC §6.4): premium look, stats = Crumb tier matchesTier, clamped by the Den-unlocked tier.
	Ride_CometKoiCruiser = { id = 0, giftProduct = "Gift_Ride_CometKoiCruiser", matchesTier = 1, rideId = "ride_koi" },
	Ride_DiscoDachshundLimo = { id = 0, giftProduct = "Gift_Ride_DiscoDachshundLimo", matchesTier = 2, rideId = "ride_dachshund" },
	Ride_ThunderPonyChariot = { id = 0, giftProduct = "Gift_Ride_ThunderPonyChariot", matchesTier = 3, rideId = "ride_pony" },
	Ride_AuroraNarwhalSled = { id = 0, giftProduct = "Gift_Ride_AuroraNarwhalSled", matchesTier = 4, rideId = "ride_narwhal" },
	Ride_StardustAlpacaCoach = { id = 0, giftProduct = "Gift_Ride_StardustAlpacaCoach", matchesTier = 5, rideId = "ride_alpaca" },
}

local Products: { [string]: ProductDef } = {
	StarterSnackSack = { id = 0, oncePerAccount = true, phase = "MVP",
		grant = { kind = "Bundle", gumdrops = 1000, cosmetics = { "outfit_picnic", "ridepaint_picnic" } } },
	-- Gumdrops value ladder (SPEC §6.1). Gumdrops are permanent (profile.permanent.gumdrops).
	Gumdrops_Handful = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 250 } },
	Gumdrops_Pouch = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 550 } },
	Gumdrops_Basket = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 1600 } },
	Gumdrops_Crate = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 3500 } },
	Gumdrops_Wagon = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 8000 } },
	Gumdrops_Trove = { id = 0, phase = "MVP", grant = { kind = "Gumdrops", amount = 23000 } },
	SnackRush_10 = { id = 0, phase = "MVP", grant = { kind = "SnackRush", seconds = 600 } },
	SnackRush_30 = { id = 0, phase = "MVP", grant = { kind = "SnackRush", seconds = 1800 } },
	Ad_DoubleHaul = { id = 0, phase = "MVP", grant = { kind = "AdDoubleHaul" } },   -- rewarded-ad reward product
	-- One Gift_<PassKey> per pass
	Gift_GoldenWhiskerClub = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "GoldenWhiskerClub" } },
	Gift_CrumbMult2x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "CrumbMult2x" } },
	Gift_CrumbMult4x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "CrumbMult4x" } },
	Gift_CrumbMult8x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "CrumbMult8x" } },
	Gift_CrumbMult16x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "CrumbMult16x" } },
	Gift_DenMult2x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "DenMult2x" } },
	Gift_DenMult4x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "DenMult4x" } },
	Gift_DenMult8x = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "DenMult8x" } },
	Gift_Backpack150 = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Backpack150" } },
	Gift_Backpack200 = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Backpack200" } },
	Gift_Backpack300 = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Backpack300" } },
	Gift_BurrowBasement = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "BurrowBasement" } },
	Gift_CrumbJarAutopilot = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "CrumbJarAutopilot" } },
	Gift_ZoomiesRidePack = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "ZoomiesRidePack" } },
	Gift_SnackPassPremium = { id = 0, phase = "Update1", grant = { kind = "GiftPass", passKey = "SnackPassPremium" } },
	SnackPassSkip = { id = 0, phase = "Update1", grant = { kind = "PassLevelSkip", levels = 1 } },
	Gift_Ride_CometKoiCruiser = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Ride_CometKoiCruiser" } },
	Gift_Ride_DiscoDachshundLimo = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Ride_DiscoDachshundLimo" } },
	Gift_Ride_ThunderPonyChariot = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Ride_ThunderPonyChariot" } },
	Gift_Ride_AuroraNarwhalSled = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Ride_AuroraNarwhalSled" } },
	Gift_Ride_StardustAlpacaCoach = { id = 0, phase = "MVP", grant = { kind = "GiftPass", passKey = "Ride_StardustAlpacaCoach" } },
	-- Gadget / power-VFX skin bundles: same stats, looks only (SPEC §6.3).
	Skin_RainbowSlingshot = { id = 0, phase = "MVP", grant = { kind = "Skin", skinId = "skin_rainbow_slingshot" } },
	Skin_CloudBat = { id = 0, phase = "MVP", grant = { kind = "Skin", skinId = "skin_cloud_bat" } },
}

local Subscriptions: { [string]: SubscriptionDef } = {
	DenClub = { id = "EXP-0000000000", phase = "Update1" },
}

local M = {
	Passes = Passes,
	Products = Products,
	Subscriptions = Subscriptions,
	PlusPrompt = { placement = "CrewServerMenu" },   -- PromptRobloxSubscriptionPurchase only there
}
return M
