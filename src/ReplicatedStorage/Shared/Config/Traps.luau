--!strict
-- TrapDef table keyed by TrapType (SPEC §5). unlockCost = one-time crumb blueprint unlock (CONTRACTS §8 #16).
local Types = require(script.Parent.Parent.Types)

local Traps: { [string]: Types.TrapDef } = {
	AlarmSqueaker = { type = "AlarmSqueaker", unlockCost = 150, rearmSeconds = 15 },
	BananaPeel = { type = "BananaPeel", unlockCost = 300, rearmSeconds = 20 },
	StickyHoney = { type = "StickyHoney", unlockCost = 800, rearmSeconds = 20 },
	Sprinkler = { type = "Sprinkler", unlockCost = 2000, rearmSeconds = 30 },
}

return table.freeze(Traps)
