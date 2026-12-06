--!strict
-- ZoneDef table keyed by ZoneId (SPEC §3.3). Odds are percentages; cycleOffset in seconds (0, 1:40, 3:20).
local Types = require(script.Parent.Parent.Types)

local Zones: { [string]: Types.ZoneDef } = {
	zone_bakery = {
		id = "zone_bakery", displayName = "Butterbun Bakery", tier = 1, unlockDenLevel = 0,
		odds = { C = 80, R = 18, E = 2, L = 0 }, alarmCount = 3, cycleOffset = 0,
		gadgetOdds = { C = 80, R = 20, E = 0, L = 0 },
	},
	zone_candy = {
		id = "zone_candy", displayName = "Sugarplum Corner Candy Co.", tier = 2, unlockDenLevel = 2,
		odds = { C = 60, R = 30, E = 9, L = 1 }, alarmCount = 4, cycleOffset = 100,
		gadgetOdds = { C = 55, R = 35, E = 10, L = 0 },
	},
	zone_trucks = {
		id = "zone_trucks", displayName = "Food Truck Alley", tier = 3, unlockDenLevel = 4,
		odds = { C = 45, R = 35, E = 17, L = 3 }, alarmCount = 5, cycleOffset = 200,
		gadgetOdds = { C = 35, R = 40, E = 20, L = 5 },
	},
}

return table.freeze(Zones)
