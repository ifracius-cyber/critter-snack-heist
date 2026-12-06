--!strict
-- Den Spin Machine (owner feedback #2 C13, SPEC §2.11, CONTRACTS §8l). Tune only here.
-- A spin unlocks a new cartoon gadget / magic power (Config/Gadgets SpinTypes) or a new animal (Config/Critters
-- Stats, non-starter, needsModel = false). Server-side weighted roll (SpinService): pick a rarity by Weights (pity can
-- force one), then one pool entry of that rarity uniformly. Already-owned results convert (Duplicate).
--
-- EARNED IN PLAY, OR BOUGHT WITH GUMDROPS (owner decision 2026-12-06: "earned AND sold for Gumdrops"). Never sold for
-- Robux directly: no dev product or pass rolls a spin. Gumdrop spins are rolled at once (never banked as tickets),
-- show the same odds + pity as every spin, are capped per day (Spins.Gumdrops) and logged to Telemetry ("Spin" with
-- paid = "Gumdrops"). Ticket grants still go only through SpinService.grantTickets with a source in Sources below.
local Critters = require(script.Parent.Critters)
local Gadgets = require(script.Parent.Gadgets)

export type Rarity = "Common" | "Rare" | "Epic" | "Legendary"
export type EntryKind = "Gadget" | "Species"
export type Entry = { id: string, kind: EntryKind, ref: string, rarity: Rarity }

local Spins = {}

Spins.RarityOrder = { "Common", "Rare", "Epic", "Legendary" } :: { Rarity }

-- Rarity weights (sum 100 -> they read as % odds in the UI). Rarities with no eligible entry are skipped and the rest
-- renormalized, so the shown odds always come from Spins.odds().
Spins.Weights = { Common = 60, Rare = 28, Epic = 10, Legendary = 2 } :: { [string]: number }

-- Pity (per player, permanent): the Nth spin without an Epic-or-better is forced Epic+ (rolled between Epic and
-- Legendary by their weights); the Nth without a Legendary is forced Legendary. Counters reset when hit.
Spins.Pity = { EpicPlus = 12, Legendary = 50 }

-- Duplicate conversion. Gadget dupes -> Gizmo Parts (pay gadget level-ups, Gadgets.Levels.Parts).
-- Animal dupes -> Banked Crumbs (PayoutSource "Reward").
Spins.Duplicate = {
	GadgetParts = { Common = 1, Rare = 2, Epic = 4, Legendary = 8 } :: { [string]: number },
	SpeciesCrumbs = { Common = 300, Rare = 800, Epic = 2000, Legendary = 5000 } :: { [string]: number },
}

-- Earning (earned-in-play first build).
Spins.Earn = {
	DailyFree = true,                -- one free spin per UTC day (used before tickets)
	HeistTrip = 0.25,                -- ticket progress per tunnel banking / sell trip with >= 1 delivered item
	ValuePerTicket = 1000,           -- ticket progress per delivered snack value (1 / 1000 per Crumb of value)
	DailyEarnCap = 6,                -- max tickets earned from play per UTC day (daily free spin not counted)
	MaxTickets = 20,                 -- held tickets cap (extra progress is kept at 0.99)
	TripWindow = 3,                  -- s: Delivered events within this window count as one trip
}
-- Every allowed grant source. A new source must be added here (and to CONTRACTS §8l); "Purchase" never.
Spins.Sources = { "Daily", "HeistTrip", "Delivery", "Code", "Dev" } :: { string }

-- Gumdrop spin: price per spin and a daily cap per player (UTC day). Same roll, odds and pity as a free spin.
Spins.Gumdrops = { Enabled = true, Price = 150, DailyCap = 10 }

Spins.SpinTime = 2.6                -- s the client reel runs; the server refuses a new spin until it ends
Spins.MachineRange = 12             -- studs from a SpinMachine marker
Spins.HistoryMax = 10

------------------------------------------------------------------ pool
-- Built from config so new gadgets / animals join automatically. Species with needsModel = true never enter.
local function buildPool(): { Entry }
	local pool: { Entry } = {}
	for gadgetType, def in Gadgets.SpinTypes do
		table.insert(pool, { id = "gadget:" .. gadgetType, kind = "Gadget", ref = gadgetType, rarity = def.spinRarity :: Rarity })
	end
	for species, st in Critters.Stats do
		if not st.starter and not st.needsModel and st.spinRarity then
			table.insert(pool, { id = "species:" .. species, kind = "Species", ref = species, rarity = st.spinRarity :: Rarity })
		end
	end
	table.sort(pool, function(a: Entry, b: Entry): boolean
		return a.id < b.id
	end)
	return pool
end
Spins.Pool = buildPool()

-- Entries of one rarity.
function Spins.entriesOf(rarity: string): { Entry }
	local out: { Entry } = {}
	for _, e in Spins.Pool do
		if e.rarity == rarity then
			table.insert(out, e)
		end
	end
	return out
end

-- Shown odds per rarity (0..1), skipping empty rarities. Same numbers the server rolls with (before pity).
function Spins.odds(): { [string]: number }
	local total = 0
	for _, r in Spins.RarityOrder do
		if #Spins.entriesOf(r) > 0 then
			total += Spins.Weights[r] or 0
		end
	end
	local out: { [string]: number } = {}
	for _, r in Spins.RarityOrder do
		local w = if #Spins.entriesOf(r) > 0 then Spins.Weights[r] or 0 else 0
		out[r] = if total > 0 then w / total else 0
	end
	return out
end

function Spins.entry(id: string): Entry?
	for _, e in Spins.Pool do
		if e.id == id then
			return e
		end
	end
	return nil
end

-- Display name for an entry (UI).
function Spins.displayName(e: Entry): string
	if e.kind == "Gadget" then
		local d = Gadgets.SpinTypes[e.ref]
		return if d then d.displayName else e.ref
	end
	return Critters.statsOf(e.ref).displayName
end

return Spins
