--!strict
-- Snack Scanner tiers (SPEC §3.6). Index = scannerTier (0 = none). Season-reset.
export type ScannerDef = { tier: number, displayName: string, tradeUpCost: number, charges: number, radius: number, showsCrates: boolean, showsGolden: boolean }
local Scanner: { ScannerDef } = {
	{ tier = 1, displayName = "Pocket Scanner", tradeUpCost = 800, charges = 3, radius = 60, showsCrates = false, showsGolden = false },
	{ tier = 2, displayName = "Super Scanner", tradeUpCost = 4000, charges = 5, radius = 90, showsCrates = true, showsGolden = false },
	{ tier = 3, displayName = "Mega Scanner", tradeUpCost = 15000, charges = 8, radius = 120, showsCrates = true, showsGolden = true },
}
return Scanner
