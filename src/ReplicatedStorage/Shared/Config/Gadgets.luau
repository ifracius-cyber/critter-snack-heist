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
	needsUnlock: boolean?,   -- spin gadget: buyable only once the den Spin Machine unlocked its type (C13)
}
-- Spin gadget (owner feedback #2 C13): kid-safe cartoon gadgets and magic powers unlocked at the den Spin Machine.
-- Same shapes as the launch gadgets (CombatService runs them unchanged). Sidegrades, not upgrades: a spin gadget's
-- Common stats sit inside the launch range, so spin luck never buys power. spinRarity = how rare it is to UNLOCK.
export type SpinGadgetDef = {
	displayName: string, shape: "Melee" | "Projectile" | "Thrown" | "Shield",
	damage: number, range: number, cooldown: number,
	speed: number?, splash: number?, ammo: number?, refill: number?,
	knockback: number?, slowMult: number?, slowTime: number?,
	blockFraction: number?, blockTime: number?,
	spinRarity: string, magic: boolean,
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

-- Spin-unlock gadgets (C13). Never spawn as heist finds (PickupService rolls Types only) and are not in bot kits.
local SpinTypes: { [string]: SpinGadgetDef } = {
	PillowPounder = { displayName = "Pillow Pounder", shape = "Melee", damage = 20, range = 8, cooldown = 1.3, knockback = 6,
		spinRarity = "Common", magic = false },
	FrostyPuffWand = { displayName = "Frosty Puff Wand", shape = "Projectile", damage = 11, range = 60, cooldown = 1.6,
		speed = 100, slowMult = 0.85, slowTime = 1.5, spinRarity = "Common", magic = true },
	RainbowBoomerang = { displayName = "Rainbow Boomerang", shape = "Projectile", damage = 14, range = 65, cooldown = 2,
		speed = 90, spinRarity = "Rare", magic = false },
	LeafShieldCharm = { displayName = "Leaf Shield Charm", shape = "Shield", damage = 0, range = 0, cooldown = 9,
		blockFraction = 0.5, blockTime = 4, spinRarity = "Rare", magic = true },
	BubblegumBomb = { displayName = "Bubblegum Bomb", shape = "Thrown", damage = 18, range = 45, cooldown = 5,
		speed = 55, splash = 8, ammo = 2, refill = 9, slowMult = 0.7, slowTime = 2, spinRarity = "Epic", magic = false },
	GlitterComet = { displayName = "Glitter Comet", shape = "Projectile", damage = 16, range = 80, cooldown = 2.5,
		speed = 140, spinRarity = "Legendary", magic = true },
}

-- Gadget levels (C13): per gadget TYPE, kept in the Season block (resets Monday with every other Crumb purchase,
-- SPEC §4.8). Level 1 = base. Each level-up costs Banked Crumbs (incremental) or Gizmo Parts (spin duplicates).
-- Effect: damage/block x (1 + DamagePerLevel x (lv - 1)), cooldown x (1 - CooldownPerLevel x (lv - 1)).
-- Hard caps with rarity combined, so a maxed Legendary stays a fair fight: damage <= MaxDamageMult,
-- cooldown >= MinCooldownMult, shield block fraction <= MaxBlockFraction. Never sold for Robux/Gumdrops.
local Levels = {
	MaxLevel = 6,
	Crumbs = { [2] = 400, [3] = 900, [4] = 1800, [5] = 3500, [6] = 6500 } :: { [number]: number },
	Parts = { [2] = 1, [3] = 2, [4] = 3, [5] = 5, [6] = 8 } :: { [number]: number },
	DamagePerLevel = 0.04,      -- L6 = x1.20
	CooldownPerLevel = 0.02,    -- L6 = x0.90
	MaxDamageMult = 1.45,       -- Legendary x1.30 * L6 x1.20 = 1.56 -> capped 1.45
	MinCooldownMult = 0.78,     -- Legendary x0.85 * L6 x0.90 = 0.765 -> capped 0.78
	MaxBlockFraction = 0.8,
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
-- Spin gadgets: same prices, only after the Spin Machine unlocked the type (GadgetService checks).
for gadgetType in SpinTypes do
	Shop["gadget_" .. gadgetType .. "_Common"] = { kind = "Gadget", price = 500, denLevel = 0, gadgetType = gadgetType,
		rarity = "Common", needsUnlock = true }
	Shop["gadget_" .. gadgetType .. "_Rare"] = { kind = "Gadget", price = 2000, denLevel = 4, gadgetType = gadgetType,
		rarity = "Rare", needsUnlock = true }
end

-- Any gadget def by type (launch or spin). CombatService / GadgetService use this instead of Types[...].
local function def(gadgetType: string): GadgetDef?
	local d = Types[gadgetType]
	if d then
		return d
	end
	return SpinTypes[gadgetType] :: any
end

-- Launch gadgets are unlocked for everyone; spin gadgets need profile.permanent.spin.gadgets[type] = true.
local function isLaunch(gadgetType: string): boolean
	return Types[gadgetType] ~= nil
end
Shop.nibble_pick = { kind = "Picks", price = 120, denLevel = 0, qty = 1 }
Shop.wiggle_whisk = { kind = "Whisk", price = 1500, denLevel = 0 }
Shop.scanner_pocket = { kind = "Scanner", price = 800, denLevel = 0 }

return {
	Types = Types,              -- launch gadgets: heist finds, Gadget Burrow, bots
	SpinTypes = SpinTypes,      -- C13: unlocked at the den Spin Machine
	Levels = Levels,
	def = def,
	isLaunch = isLaunch,
	Rarity = Rarity,
	RarityOrder = RarityOrder,
	BuyBack = BuyBack,
	CraftCost = CraftCost,
	Shop = Shop,
}
