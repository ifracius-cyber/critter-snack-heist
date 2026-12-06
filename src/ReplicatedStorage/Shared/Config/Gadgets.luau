--!strict
-- Gadgets: one slot (SPEC §2.7). Never sold for Robux/Gumdrops; skins only (same stats).
export type GadgetDef = {
	displayName: string, shape: "Melee" | "Projectile" | "Thrown" | "Shield",
	damage: number, range: number, cooldown: number,
	speed: number?, splash: number?, ammo: number?, refill: number?,
	knockback: number?, slowMult: number?, slowTime: number?,
	blockFraction: number?, blockTime: number?,
}
export type ShopSku = {
	kind: "Gadget" | "Picks" | "Whisk" | "Scanner",
	price: number, denLevel: number,
	gadgetType: string?, rarity: string?, qty: number?,
}

local Types: { [string]: GadgetDef } = {
	GumballSlingshot = { displayName = "Gumball Slingshot", shape = "Projectile", damage = 10, range = 70, cooldown = 1.2, speed = 120 },
	WaterBalloonBag = { displayName = "Water Balloon Bag", shape = "Thrown", damage = 20, range = 40, cooldown = 4,
		speed = 60, splash = 6, ammo = 3, refill = 8, slowMult = 0.8, slowTime = 2 },
	FoamBonkBat = { displayName = "Foam Bonk Bat", shape = "Melee", damage = 22, range = 7, cooldown = 1.4, knockback = 4 },
	JellyBlobLauncher = { displayName = "Jelly Blob Launcher", shape = "Projectile", damage = 8, range = 45, cooldown = 5,
		speed = 70, slowMult = 0.6, slowTime = 2 },
	BubbleWrapShield = { displayName = "Bubble-Wrap Shield", shape = "Shield", damage = 0, range = 0, cooldown = 10,
		blockFraction = 0.6, blockTime = 3 },
}

-- Damage/block multiplier and cooldown multiplier per rarity (cap +30%).
local Rarity: { [string]: { dmg: number, cd: number, order: number } } = {
	Common = { dmg = 1.00, cd = 1.00, order = 1 },
	Rare = { dmg = 1.10, cd = 0.95, order = 2 },
	Epic = { dmg = 1.20, cd = 0.90, order = 3 },
	Legendary = { dmg = 1.30, cd = 0.85, order = 4 },
}
local RarityOrder = { "Common", "Rare", "Epic", "Legendary" }

local BuyBack: { [string]: number } = { Common = 150, Rare = 700, Epic = 2500, Legendary = 8000 }
-- Crumbs to craft 3 of `from` into 1 of the next rarity.
local CraftCost: { [string]: number } = { Common = 1000, Rare = 4000, Epic = 12000 }

-- Gadget Burrow shop (Banked crumbs). Keys are the RequestGadgetBuy sku.
local Shop: { [string]: ShopSku } = {}
for gadgetType in Types do
	Shop["gadget_" .. gadgetType .. "_Common"] = { kind = "Gadget", price = 500, denLevel = 0, gadgetType = gadgetType, rarity = "Common" }
	Shop["gadget_" .. gadgetType .. "_Rare"] = { kind = "Gadget", price = 2000, denLevel = 4, gadgetType = gadgetType, rarity = "Rare" }
end
Shop.nibble_pick = { kind = "Picks", price = 120, denLevel = 0, qty = 1 }
Shop.wiggle_whisk = { kind = "Whisk", price = 1500, denLevel = 0 }
Shop.scanner_pocket = { kind = "Scanner", price = 800, denLevel = 0 }

return {
	Types = Types,
	Rarity = Rarity,
	RarityOrder = RarityOrder,
	BuyBack = BuyBack,
	CraftCost = CraftCost,
	Shop = Shop,
}
