--!strict
-- SnackDef table keyed by SnackId (SPEC §4.2 tiers, §8.4 models). modelName = id.
-- bookPage: 1 = Bakery, 2 = Candy Co., 3 = Food Trucks.
local Types = require(script.Parent.Parent.Types)
local Economy = require(script.Parent.Economy)

local Snacks: { [string]: Types.SnackDef } = {}

local function add(id: string, displayName: string, tier: Types.Tier, zoneIds: { string }, bookPage: number, goldenOnly: boolean?)
	Snacks[id] = {
		id = id,
		displayName = displayName,
		tier = tier,
		value = Economy.TierValue[tier],
		weight = Economy.TierWeight[tier],
		isGoldenOnly = goldenOnly == true,
		zoneIds = zoneIds,
		modelName = id,
		bookPage = bookPage,
	}
end

-- Common (6)
add("snack_roll", "Dinner Roll", "Common", { "zone_bakery", "zone_trucks" }, 1)
add("snack_donut", "Sprinkle Donut", "Common", { "zone_bakery", "zone_candy" }, 1)
add("snack_cookie_choc", "Choc Chip Cookie", "Common", { "zone_bakery", "zone_candy" }, 1)
add("snack_pretzel", "Twisty Pretzel", "Common", { "zone_trucks", "zone_bakery" }, 3)
add("snack_gummy", "Gummy Bear", "Common", { "zone_candy" }, 2)
add("snack_corndog", "Corn Dog", "Common", { "zone_trucks" }, 3)
-- Rare (4)
add("snack_cake_slice", "Layer Cake Slice", "Rare", { "zone_bakery" }, 1)
add("snack_candy_apple", "Candy Apple", "Rare", { "zone_candy" }, 2)
add("snack_taco", "Crunchy Taco", "Rare", { "zone_trucks" }, 3)
add("snack_cupcake_tower", "Cupcake Tower", "Rare", { "zone_bakery", "zone_candy" }, 1)
-- Epic (3)
add("snack_lollipop_giant", "Giant Lollipop", "Epic", { "zone_candy" }, 2)
add("snack_cheese_wheel", "Cheese Wheel", "Epic", { "zone_trucks" }, 3)
add("snack_sundae_triple", "Triple Sundae", "Epic", { "zone_candy", "zone_bakery" }, 2)
-- Legendary / Golden (3): only spawned by GoldenService
add("snack_golden_pie", "Golden Pie", "Legendary", { "zone_bakery", "zone_candy" }, 1, true)
add("snack_golden_cheese", "Golden Cheese", "Legendary", { "zone_trucks" }, 3, true)
add("snack_golden_burger", "Golden Mega-Burger", "Legendary", { "zone_trucks", "zone_candy" }, 3, true)

return table.freeze(Snacks)
