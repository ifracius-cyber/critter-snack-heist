--!strict
-- Exit Points (owner feedback #2 C10, CONTRACTS §8k): the ONLY way players travel between places and spots.
-- Markers: invisible parts tagged "ExitPoint" (tools/studio/PlaceExitPoints.luau) with attributes
--   ExitId: string        unique id (matches Destinations[*].exitId for arrivals)
--   DisplayName: string   picker title
--   Destinations: string  CSV of destination ids offered at this exit (Destinations below)
--   Radius: number?       XZ trigger radius in studs (default DefaultRadius)
-- The marker's LookVector points OUT of the exit: arrivals land Radius + ArrivalClear studs in front of it.
-- Walking in (server-detected, 5 Hz) opens the destination picker; TravelService validates every request.
local ExitPoints = {}

------------------------------------------------------------------ flags (park, never delete)
ExitPoints.Enabled = true
ExitPoints.LegacyBurrowTunnels = false   -- C10: true = humans walking into a BurrowTunnel volume travel again
ExitPoints.LegacyTrolley = false         -- C10: true = humans may use RequestTravel Trolley / RangerTrolley again
ExitPoints.BotsUseLegacy = true          -- AI bots keep tunnels + trolley (they never open a picker)
ExitPoints.BankOnLeaveCity = true        -- City -> Hollow banks the haul first (same as the old tunnels)
ExitPoints.BlockHeistLootExit = true     -- heist loot (C11) must be sold at a Sell Station, not carried home

------------------------------------------------------------------ tuning
ExitPoints.DefaultRadius = 7
ExitPoints.MaxHeight = 8          -- |dy| between player root and marker
ExitPoints.ArrivalClear = 4       -- extra studs past the radius so arrivals never land inside the exit
ExitPoints.HopCooldown = 8        -- seconds between travels per player
ExitPoints.SignMaxDistance = 140  -- client billboard ("TRAVEL") draw distance

export type Place = "City" | "Hollow"
export type Destination = {
	id: string,
	label: string,
	sub: string,
	place: Place,
	exitId: string?,          -- arrival exit marker (nil = special: Den uses the player's den door)
	intent: "Critter" | "Ranger",
}

ExitPoints.Destinations = {
	Den = { id = "Den", label = "My Den", sub = "The Hollow - bank your haul", place = "Hollow", exitId = nil, intent = "Critter" },
	HollowHub = { id = "HollowHub", label = "Crossroads", sub = "The Hollow - market & trolley", place = "Hollow", exitId = "hollow_hub", intent = "Critter" },
	Plaza = { id = "Plaza", label = "Gate Plaza", sub = "Crumbton - spawn plaza", place = "City", exitId = "city_plaza", intent = "Critter" },
	Downtown = { id = "Downtown", label = "Clock Square", sub = "Crumbton - downtown", place = "City", exitId = "city_downtown", intent = "Critter" },
	Harbor = { id = "Harbor", label = "Harbor Front", sub = "Crumbton - docks & pier", place = "City", exitId = "city_harbor", intent = "Critter" },
	Park = { id = "Park", label = "Park Gate", sub = "Crumbton - the park", place = "City", exitId = "city_park", intent = "Critter" },
	SouthLane = { id = "SouthLane", label = "South Lane", sub = "Crumbton - trucks & homes", place = "City", exitId = "city_southln", intent = "Critter" },
	NorthCulvert = { id = "NorthCulvert", label = "North Culvert", sub = "Crumbton - north shore", place = "City", exitId = "city_north", intent = "Critter" },
	SouthDrain = { id = "SouthDrain", label = "South Drainpipe", sub = "Crumbton - east bay", place = "City", exitId = "city_south", intent = "Critter" },
	RangerHQ = { id = "RangerHQ", label = "Ranger Station", sub = "Crumbton - go on patrol", place = "City", exitId = "city_rangerhq", intent = "Ranger" },
} :: { [string]: Destination }

-- Picker order (ids not listed sort last, alphabetically).
ExitPoints.Order = { "Den", "HollowHub", "Plaza", "Downtown", "Harbor", "Park", "SouthLane", "NorthCulvert", "SouthDrain", "RangerHQ" }

------------------------------------------------------------------ remote payloads (CONTRACTS §8k)
-- RequestExitTravel (RF, client -> server): ExitTravelRequest -> RemoteGuard result { ok, data = { dest } }
export type ExitTravelRequest = { exitId: string, dest: string }
-- One picker row. enabled = false rows are shown greyed with `reason` (a short player-facing line). `warn` (Rangers:
-- "Leaving ends your Ranger shift") makes the first tap show the warning and a second tap confirm.
export type ExitOption = { id: string, label: string, sub: string, enabled: boolean, reason: string?, warn: string? }
-- NotifyExitPoint (RE, server -> client). "Enter" is re-sent while inside when the options change.
export type ExitNotify = { phase: "Enter" | "Leave", exitId: string, title: string?, options: { ExitOption }? }

function ExitPoints.parseList(csv: string): { string }
	local out: { string } = {}
	for id in string.gmatch(csv, "[^,%s]+") do
		if ExitPoints.Destinations[id] and not table.find(out, id) then
			table.insert(out, id)
		end
	end
	table.sort(out, function(a: string, b: string): boolean
		local ia, ib = table.find(ExitPoints.Order, a) or 99, table.find(ExitPoints.Order, b) or 99
		if ia ~= ib then
			return ia < ib
		end
		return a < b
	end)
	return out
end

return table.freeze(ExitPoints)
