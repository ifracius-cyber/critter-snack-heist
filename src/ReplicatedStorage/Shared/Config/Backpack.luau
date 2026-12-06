--!strict
-- Backpack slot model (owner feedback #2 C8, 2026-12-06; SPEC §3.4b, CONTRACTS §8j).
-- Server-authoritative: PickupService gates grabs on free slots and writes the player attributes CarrySlots /
-- CarrySlotsUsed plus the carried-model attributes Slots / CarryIndex. The client (BackpackController) only lays
-- the grid out from those and requests moves (drop / sell); it never decides what fits.
--
-- Slot count is MAPPED from the existing capacity rule (SPEC §3.4: C_max = (6 + 2 x BagLv) x BackpackTier, plus any
-- species / pass modifiers that PickupService.capacityOf applies), so Bag upgrades and passes keep working:
--   slots = floor(capacity x SlotsPerCapacity)
-- Weight is unchanged and still drives walk speed (heavier = slower). Mode "Weight" parks the pre-C8 grab gate
-- (CarryWeight + item weight <= capacity) behind one switch.
local Types = require(script.Parent.Parent.Types)

export type Mode = "Slots" | "Weight"
export type SellSpot = { tag: string, venue: Types.SellVenue, kinds: { [string]: boolean }, label: string }

-- Second panel of the Backpack UI (client display only; every request is re-validated by the server).
-- The venue must be a Types.SellVenue accepted by EconomyService RequestSellSnacks; `indices` = carried-list
-- indices (model attribute CarryIndex). C9 Sell Stations (Config/SellStations) come first; the old carts / Crate
-- Dock only while SellStations.LegacyCartsForPlayers (or when C9 is off / missing).
local SellSpots: { SellSpot } = {}
local ssModule = script.Parent:FindFirstChild("SellStations")
local ss: any = if ssModule and ssModule:IsA("ModuleScript") then require(ssModule :: ModuleScript) else nil
local stationsOn = ss ~= nil and ss.Enabled == true
if stationsOn then
	local kinds: { [string]: boolean } = if type(ss.Kinds) == "table" then ss.Kinds else { Snack = true, Crate = true }
	table.insert(SellSpots, { tag = "SellStation", venue = "SellStation", kinds = kinds, label = "Sell Station" })
end
if not stationsOn or ss.LegacyCartsForPlayers == true then
	table.insert(SellSpots, { tag = "SnackSwapCart", venue = "SnackSwapCart", kinds = { Snack = true }, label = "Snack Swap Cart" })
	table.insert(SellSpots, { tag = "CrateDock", venue = "CrateDock", kinds = { Crate = true }, label = "Crate Dock" })
end

local Backpack = {
	Mode = "Slots" :: Mode,
	SlotsPerCapacity = 1,
	MinSlots = 6,
	-- Footprint in grid cells (an N-cost item is an Nx1 tile). Owner pick 2026-12-06: slots scale by rarity, no extra
	-- weight cap on grabs (weight still slows the walk).
	TierSlots = { Common = 1, Rare = 2, Epic = 3, Legendary = 4 } :: { [string]: number },
	-- Per-kind overrides. 0 = pocket item (no grid slot; shown in the equipment column's Pocket strip).
	KindSlots = { Crate = 2, Key = 0, CrumbPouch = 0, Gadget = 0 } :: { [string]: number },
	SellSpots = SellSpots,
	MarketTag = "HollowMarket",        -- The Hollow: sell from the Den stash (pantry)
	DenStashRange = 40,                -- studs from ServerState.DenPos_<DenPlotIndex> to show the Den stash
	-- Fallback tile colours for snacks without a 3D icon (flat colour, no gradient), by Snacks bookPage.
	PageColor = {
		[1] = Color3.fromRGB(226, 170, 98),   -- Bakery
		[2] = Color3.fromRGB(236, 120, 170),  -- Candy Co.
		[3] = Color3.fromRGB(240, 140, 70),   -- Food Trucks
		[4] = Color3.fromRGB(245, 160, 190),  -- Sprinkle Ring Donuts
		[5] = Color3.fromRGB(150, 200, 235),  -- Frosty Paws Creamery
		[6] = Color3.fromRGB(240, 200, 80),   -- Crunchtime Cereal Depot
	} :: { [number]: Color3 },
	OtherColor = Color3.fromRGB(170, 150, 130),
}

-- Grid cells one carried item uses.
function Backpack.slotCost(kind: string, tier: string): number
	local k = Backpack.KindSlots[kind]
	if k ~= nil then
		return k
	end
	return Backpack.TierSlots[tier] or 1
end

-- Slot count for a capacity from PickupService.capacityOf.
function Backpack.slotCount(capacity: number): number
	return math.max(Backpack.MinSlots, math.floor(math.max(capacity, 0) * Backpack.SlotsPerCapacity + 1e-6))
end

return table.freeze(Backpack)
