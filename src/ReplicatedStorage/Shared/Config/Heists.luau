--!strict
-- Big Heists (owner feedback #2 C11, CONTRACTS §8k): a server-wide timed event every 30 minutes in Crumbton.
-- Kid-safe themes only (snacks / cargo, no money imagery): a "Snack-o-Matic" vending crate drops and is cracked
-- open with a long hold, or a sealed cargo crate waits on a dock and must be carried. The loot is ordinary carried
-- pickups that only pay out at a Sell Station (C9), with a big Crumbs value. Rangers are alerted like a townsfolk
-- call (HeatService + RangerService blip + VisionService.report).
-- Timeline per slot: Warning (WarningSeconds, banner + countdown + map pin) -> Live (LiveSeconds) -> Ended.
-- Server: HeistEventService. Client: HeistBannerController (banner, countdown, world marker) + MapController pin.
local Heists = {}

Heists.Enabled = true
Heists.Interval = 30 * 60          -- seconds between event starts (aligned to the unix clock: :00 and :30)
Heists.WarningSeconds = 120        -- announcement + countdown before the event goes live
Heists.LiveSeconds = 8 * 60        -- the event ends early once all loot is cashed / gone
Heists.MinPlayers = 1              -- humans in the server; fewer = the slot is skipped
Heists.DevWarningSeconds = 10      -- DevHook devTriggerNow default warning
Heists.SellBonus = 1.0             -- extra multiplier on heist loot at a Sell Station (on top of Heat/boosts)
Heists.LootPrefix = "heist_"       -- itemId prefix of every heist pickup (Heists.isLoot)

-- Ranger alert (same tools as a townsfolk call, CivilianService.doCall).
Heists.LiveBlipRadius = 40         -- RangerService site blip (userId 0) for the whole Live phase
Heists.CrackHeat = 20              -- Heat added to whoever cracks / grabs the loot
Heists.GrabBlipSeconds = 20        -- personal Alarm blip on the cracker / cargo carrier
Heists.GrabBlipRadius = 18

export type Kind = "SnackDrop" | "Cargo"
export type KindDef = {
	kind: Kind,
	title: string,           -- banner title
	blurb: string,           -- banner sub line while Live
	loot: { itemId: string, pickupKind: "Snack" | "Crate", tier: string, value: number, weight: number, count: number },
}

Heists.Kinds = {
	SnackDrop = {
		kind = "SnackDrop",
		title = "Snack-o-Matic Drop",
		blurb = "Crack it open and carry the snack bags to a Sell Station!",
		-- 8 bags x 300 = 2400 Crumbs base (an Epic snack is 200)
		loot = { itemId = "heist_snack_bag", pickupKind = "Snack", tier = "Epic", value = 300, weight = 3, count = 8 },
	},
	Cargo = {
		kind = "Cargo",
		title = "Harbor Cargo Run",
		blurb = "Carry the sealed cargo crate to a Sell Station!",
		-- one crate; value = sum of its rolled contents (CargoContents), about 2000-2600 Crumbs
		loot = { itemId = "heist_cargo_crate", pickupKind = "Crate", tier = "Legendary", value = 0, weight = 6, count = 1 },
	},
} :: { [string]: KindDef }

-- Snack-o-Matic crack (server-timed ProximityPrompt hold; Bandits only).
Heists.CrackHold = 5
Heists.CrackRange = 10
Heists.SpillRadius = 7             -- bags spill in a ring around the machine
Heists.DropHeight = 60             -- the machine "parachutes" in from this height at Live start
Heists.DropSeconds = 3

-- Cargo crate contents: Epic count + Legendary count rolled from these lists (Config/Snacks ids).
Heists.CargoEpic = { "snack_icecream_sundae", "snack_cereal_crate" }
Heists.CargoLegendary = { "snack_golden_pie", "snack_golden_cheese", "snack_golden_burger" }
Heists.CargoEpicCount = { 5, 8 }   -- inclusive range
Heists.CargoLegendaryCount = 1

-- Optional art: ReplicatedStorage.Assets.HeistEvents.<name> (Blender meshes). Placeholders are used until then.
Heists.Templates = { SnackDrop = "SnackOMatic", Cargo = "CargoCrate" }

export type SiteDef = { id: string, kind: Kind, name: string, pos: Vector3 }

-- Fallback sites (used when no "HeistEventSite" markers exist; tools/studio/PlaceHeistEventSites.luau writes the
-- same list as markers). Open ground, >= 120 studs from every Sell Station so the cash-in is a real run.
Heists.Sites = {
	{ id = "drop_meadow", kind = "SnackDrop", name = "Park Meadow", pos = Vector3.new(700, 0.5, -380) },
	{ id = "drop_cinnamon", kind = "SnackDrop", name = "Cinnamon Square", pos = Vector3.new(270, 0.5, -180) },
	{ id = "drop_lawn", kind = "SnackDrop", name = "South Lane Lawn", pos = Vector3.new(420, 0.5, 235) },
	{ id = "cargo_pier", kind = "Cargo", name = "Pier End", pos = Vector3.new(600, 0.5, 358) },
	{ id = "cargo_dock", kind = "Cargo", name = "Crate Dock", pos = Vector3.new(470, 0.5, 318) },
	{ id = "cargo_quay", kind = "Cargo", name = "East Quay", pos = Vector3.new(700, 0.5, 30) },
} :: { SiteDef }

------------------------------------------------------------------ remote payloads (CONTRACTS §8k)
export type Phase = "Idle" | "Warning" | "Live" | "Cracked" | "Grabbed" | "Cashed" | "Ended"
-- NotifyHeistEvent (RE, server -> all clients). Also mirrored for late joiners in ServerState attributes:
--   HeistPhase ("Idle"|"Warning"|"Live"), HeistKind, HeistTitle, HeistSiteId, HeistPos (Vector3),
--   HeistStartsAt, HeistEndsAt, HeistNextAt (unix seconds, workspace:GetServerTimeNow() clock).
export type Notify = {
	phase: Phase,
	kind: string,
	siteId: string,
	title: string,
	position: Vector3,
	startsAt: number,
	endsAt: number,
	byUserId: number?,   -- Cracked / Grabbed / Cashed: who did it
	crumbs: number?,     -- Cashed: Crumbs paid for heist loot in that sale
	left: number?,       -- loot pieces still in play
}

function Heists.isLoot(itemId: string): boolean
	return string.sub(itemId, 1, #Heists.LootPrefix) == Heists.LootPrefix
end

return table.freeze(Heists)
