--!strict
-- Snack Kitchen recipes (SPEC §5.5): 3 same-tier ingredients -> 1 treat in 30 real minutes.
-- value = round5(2.5 x sum(input value) x (1 + 0.05 x DenLv)) via Formulas.kitchenValue.
export type RecipeDef = { id: string, displayName: string, tier: "Common" | "Rare" | "Epic", weight: number }

local Recipes: { [string]: RecipeDef } = {
	treat_berry_muffins = { id = "treat_berry_muffins", displayName = "Berry Muffin Tray", tier = "Common", weight = 2 },
	treat_butter_cookies = { id = "treat_butter_cookies", displayName = "Butter Cookie Tin", tier = "Common", weight = 2 },
	treat_flour_pretzel = { id = "treat_flour_pretzel", displayName = "Flour Pretzel Twist", tier = "Common", weight = 2 },
	treat_cocoa_cake = { id = "treat_cocoa_cake", displayName = "Cocoa Swirl Cake", tier = "Rare", weight = 3 },
	treat_honey_bun = { id = "treat_honey_bun", displayName = "Honey Bun Tower", tier = "Rare", weight = 3 },
	treat_vanilla_gateau = { id = "treat_vanilla_gateau", displayName = "Vanilla Star Gateau", tier = "Epic", weight = 5 },
}
return Recipes
