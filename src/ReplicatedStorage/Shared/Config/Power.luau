--!strict
-- Critter Power Levels and Ranger Badge (SPEC §4.9, CONTRACTS §8c).
-- XpCost[lv] / GumdropCost[lv] = cost to go from lv to lv + 1. XP is stored raw; UI shows x10.
local Power = {
	MaxLevel = 11,
	XpCost = { 20, 30, 50, 80, 130, 210, 340, 550, 890, 1440 },
	GumdropCost = { 20, 35, 75, 140, 290, 480, 800, 1250, 1875, 2800 },
	SellBonusPerLv = 0.04,
	DenBonusPerLv = 0.03,
	RangerPayPerLv = 0.03,
	StarPerkLevel = 11,
	StarPerkBonus = 0.25,      -- first snack sold each heist
	XpDisplayScale = 10,
}
return table.freeze(Power)
