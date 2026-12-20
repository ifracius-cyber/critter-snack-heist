--!strict
-- PlotTiers (ModuleScript, ReplicatedStorage): the plot upgrade ladder (Mustafa OK 2026-12-20).
-- Players never move away: each tier is a template in ServerStorage.AssetLibrary.Plots that replaces the
-- plot's Contents on the same spot. Placed furniture lives in plot.Placed (outside Contents), so it stays.
-- spaces = build space name -> item cap for that tier. A space other than "garage" also needs an entry in
-- BuildConfig.SPACES and a part in the tier template's TierZones folder (template-local position/size).
-- Spaces only ever grow from one tier to the next (never removed or renamed), so no placed item is orphaned.
-- At tier 5 the "garage" space is the big glass studio; it keeps the name so layouts carry over.
-- HOOK (Gunnu): prices and follower gates are placeholders until the economy is tuned.

export type Tier = {
	tier: number,
	name: string,
	template: string,
	cash: number,
	followers: number,
	spaces: { [string]: number },
	blurb: string,
}

local PlotTiers = {}

PlotTiers.list = {
	{ tier = 1, name = "Starter Garage", template = "StarterHouse", cash = 0, followers = 0,
		spaces = { garage = 60 }, blurb = "Mom's empty garage." },
	{ tier = 2, name = "Fixed-Up Garage", template = "Tier2", cash = 25000, followers = 500,
		spaces = { garage = 90 }, blurb = "Painted walls, shiny floor, LED panels, glass door. +30 item space." },
	{ tier = 3, name = "Loft Studio", template = "Tier3", cash = 120000, followers = 5000,
		spaces = { garage = 90, loft = 60 }, blurb = "A whole new loft room above the garage." },
	{ tier = 4, name = "Creator House", template = "Tier4", cash = 600000, followers = 50000,
		spaces = { garage = 120, loft = 60, office = 40 }, blurb = "A bigger modern house and a pro studio." },
	{ tier = 5, name = "Pro Studio Estate", template = "Tier5", cash = 3000000, followers = 250000,
		spaces = { garage = 140, loft = 60, office = 50, rooftop = 60, collector = 50 }, blurb = "The full creator estate." },
} :: { Tier }

PlotTiers.MAX = #PlotTiers.list
PlotTiers.UPGRADE_SECONDS = 4 -- length of the scaffolding / confetti build moment

function PlotTiers.get(tier: number): Tier?
	return PlotTiers.list[tier]
end

function PlotTiers.formatCost(t: Tier): string
	local function short(n: number): string
		if n >= 1e6 then
			return string.format("%gM", math.floor(n / 1e5) / 10)
		elseif n >= 1e3 then
			return string.format("%gk", math.floor(n / 100) / 10)
		end
		return tostring(n)
	end
	return "$" .. short(t.cash) .. " + " .. short(t.followers) .. " followers"
end

return PlotTiers
