--!strict
-- Ingredients (SPEC §3.6) and Snack Crates (SPEC §4.2). Crate contents are rolled at spawn from zone odds.
export type IngredientDef = { id: string, displayName: string, tier: "Common" | "Rare" | "Epic", value: number, weight: number }
export type CrateDef = { id: string, displayName: string, zoneTier: number, weight: number, snacks: number }

local Ingredients: { [string]: IngredientDef } = {
	ing_flour = { id = "ing_flour", displayName = "Flour Sack", tier = "Common", value = 8, weight = 1 },
	ing_berry = { id = "ing_berry", displayName = "Berry Basket", tier = "Common", value = 8, weight = 1 },
	ing_butter = { id = "ing_butter", displayName = "Butter Block", tier = "Common", value = 8, weight = 1 },
	ing_cocoa = { id = "ing_cocoa", displayName = "Cocoa Tin", tier = "Rare", value = 35, weight = 2 },
	ing_honey = { id = "ing_honey", displayName = "Honey Pot", tier = "Rare", value = 35, weight = 2 },
	ing_vanilla = { id = "ing_vanilla", displayName = "Vanilla Star", tier = "Epic", value = 150, weight = 3 },
}

local Crates: { [string]: CrateDef } = {
	crate_t1 = { id = "crate_t1", displayName = "Wooden Snack Crate", zoneTier = 1, weight = 6, snacks = 5 },
	crate_t2 = { id = "crate_t2", displayName = "Blue-Band Snack Crate", zoneTier = 2, weight = 6, snacks = 5 },
	crate_t3 = { id = "crate_t3", displayName = "Gold-Band Snack Crate", zoneTier = 3, weight = 6, snacks = 5 },
}

return {
	Ingredients = Ingredients,
	Crates = Crates,
}
