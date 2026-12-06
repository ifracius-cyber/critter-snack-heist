--!strict
-- Gumdrop sinks for RequestSpendGumdrops (CONTRACTS §8b). Prices here are Gumdrops (in-game), not Robux.
export type SkuKind = "CrumbBoost" | "SnackRush" | "Cosmetic"
export type SkuDef = { kind: SkuKind, gumdrops: number, seconds: number?, itemId: string? }

local Skus: { [string]: SkuDef } = {
	-- crumbs = gumdrops * 6 * (1 + 0.5 * DenLv); copy must say "Crumbs reset Monday" (SPEC §6.1)
	CrumbBoost = { kind = "CrumbBoost", gumdrops = 100 },
	SnackRush_10 = { kind = "SnackRush", gumdrops = 600, seconds = 600 },
	SnackRush_30 = { kind = "SnackRush", gumdrops = 1400, seconds = 1800 },
}

return {
	Skus = Skus,
}
