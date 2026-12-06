--!strict
-- Sell Stations (owner feedback #2 C9, CONTRACTS §8k). Selling stays the extract step in Crumbton: Bandits walk
-- carried snacks / crates / heist loot to a Sell Station and get Pocket Crumbs (banked later at an Exit Point).
-- Stations are invisible markers tagged "SellStation" (tools/studio/PlaceSellStations.luau); the visible stand is a
-- Blender mesh dressed on top (owner rule). EconomyService adds a server-side "Sell" ProximityPrompt to each one.
local SellStations = {}

-- Venue flags. Park, never delete: the old Snack Swap carts / Crate Dock venues still exist in code.
SellStations.Enabled = true
SellStations.LegacyCartsForPlayers = false   -- C9: true = humans may also sell at SnackSwapCart / CrateDock again
SellStations.LegacyCartsForBots = true       -- bots keep their old cart route until BotService learns SellStation

-- What a Sell Station buys (carried items only) and how.
SellStations.Kinds = { Snack = true, Crate = true } :: { [string]: boolean }
SellStations.CrateMult = 1.3          -- same as the old Crate Dock (Constants.CRATE_DOCK_MULT)
SellStations.CrewBonusOnSnacks = true -- same as the old carts
SellStations.PromptHold = 0.4         -- seconds; the server re-checks everything on Triggered
SellStations.PromptCooldown = 0.75    -- per player, server side
SellStations.SignMaxDistance = 140    -- client billboard ("SELL SNACKS") draw distance

export type StationDef = { id: string, name: string, pos: Vector3, why: string }

-- Placement plan (y is snapped to the ground by the placement script). North = -Z. Heist zone anchors for
-- reference: bakery (98,38) candy (394,119) trucks (125,215) donuts (208,-92) creamery (372,-178) cereal (578,-88).
-- Every station is >= 90 studs from a heist zone anchor, so a sale is always a run, never a step.
SellStations.Stations = {
	{ id = "ss_plaza", name = "Gate Plaza Stand", pos = Vector3.new(168, 0.5, -262),
		why = "Spawn plaza shops (old plaza cart spot); first sale for new players, next to the west exit." },
	{ id = "ss_westside", name = "Westside Corner", pos = Vector3.new(80, 0.5, -85),
		why = "West house row between Bakery and Donut Den, ~125 studs from each." },
	{ id = "ss_crumbcake", name = "Crumbcake Row", pos = Vector3.new(244, 0.5, 92),
		why = "Central-south shop street between Bakery, Candy and the truck yard." },
	{ id = "ss_downtown", name = "Clock Square", pos = Vector3.new(470, 0.5, -100),
		why = "Downtown clock square between Creamery and Cereal Co." },
	{ id = "ss_harbor", name = "Harbor Front", pos = Vector3.new(532, 0.5, 44),
		why = "Harbor shops, the natural drop for the dock / pier cargo heists." },
	{ id = "ss_park", name = "Park Gate", pos = Vector3.new(600, 0.5, -240),
		why = "West edge of the park, for the meadow snack drops." },
	{ id = "ss_seaview", name = "Seaview Kiosk", pos = Vector3.new(780, 0.5, -110),
		why = "East seafront by the lookout; covers the far east side." },
} :: { StationDef }

return table.freeze(SellStations)
