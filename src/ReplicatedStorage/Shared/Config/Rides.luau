--!strict
-- Animal rides (SPEC §3.8, §6.4). Crumb tiers reset weekly; Starter + Robux rides are permanent.
-- Robux rides drive at min(matchesTier, highest Crumb tier the owner's Den Lv unlocks): money never buys stats.
export type RideDef = {
	id: string, displayName: string, tier: number, speed: number, saddle: number,
	price: number, denLevel: number, kind: "Starter" | "Crumb" | "Robux" | "Ranger",
	passKey: string?,      -- Robux rides: key in Monetization.Passes
}

local Rides: { [string]: RideDef } = {
	ride_tortoise = { id = "ride_tortoise", displayName = "Shellby the Wheelbarrow Tortoise", tier = 0, speed = 26, saddle = 4, price = 0, denLevel = 0, kind = "Starter" },
	ride_duck = { id = "ride_duck", displayName = "Puddle Duck Scooter", tier = 1, speed = 30, saddle = 6, price = 1200, denLevel = 2, kind = "Crumb" },
	ride_corgi = { id = "ride_corgi", displayName = "Corgi Cart", tier = 2, speed = 32, saddle = 10, price = 5000, denLevel = 4, kind = "Crumb" },
	ride_hare = { id = "ride_hare", displayName = "Hopscotch Hare Buggy", tier = 3, speed = 35, saddle = 12, price = 15000, denLevel = 6, kind = "Crumb" },
	ride_goat = { id = "ride_goat", displayName = "Billy Goat Go-Kart", tier = 4, speed = 36, saddle = 18, price = 45000, denLevel = 8, kind = "Crumb" },
	ride_llama = { id = "ride_llama", displayName = "Llama Limo", tier = 5, speed = 38, saddle = 24, price = 120000, denLevel = 10, kind = "Crumb" },
	ride_ostrich = { id = "ride_ostrich", displayName = "Sprinty the Patrol Ostrich", tier = 0, speed = 34, saddle = 0, price = 0, denLevel = 0, kind = "Ranger" },
	-- Robux rides: tier = matchesTier, speed/saddle copied from that tier below.
	ride_koi = { id = "ride_koi", displayName = "Comet Koi Cruiser", tier = 1, speed = 0, saddle = 0, price = 0, denLevel = 0, kind = "Robux", passKey = "Ride_CometKoiCruiser" },
	ride_dachshund = { id = "ride_dachshund", displayName = "Disco Dachshund Limo", tier = 2, speed = 0, saddle = 0, price = 0, denLevel = 0, kind = "Robux", passKey = "Ride_DiscoDachshundLimo" },
	ride_pony = { id = "ride_pony", displayName = "Thunder Pony Chariot", tier = 3, speed = 0, saddle = 0, price = 0, denLevel = 0, kind = "Robux", passKey = "Ride_ThunderPonyChariot" },
	ride_narwhal = { id = "ride_narwhal", displayName = "Aurora Narwhal Sled", tier = 4, speed = 0, saddle = 0, price = 0, denLevel = 0, kind = "Robux", passKey = "Ride_AuroraNarwhalSled" },
	ride_alpaca = { id = "ride_alpaca", displayName = "Stardust Alpaca Coach", tier = 5, speed = 0, saddle = 0, price = 0, denLevel = 0, kind = "Robux", passKey = "Ride_StardustAlpacaCoach" },
}

-- Crumb/Starter ride per tier (0..5): the stat source for Robux rides.
local ByTier: { [number]: RideDef } = {}
for _, def in Rides do
	if def.kind == "Starter" or def.kind == "Crumb" then
		ByTier[def.tier] = def
	end
end

-- Owner 2026-12-08: "when people spawn in they spawn in with their car. The whole transportation point is to have
-- a car." Switches (park, never delete):
local Behaviour = table.freeze({
	SpawnInRide = true,        -- every spawn / arrival (both places) puts the player in their ride, no garage needed
	SpawnDelay = 1.2,          -- s after the character appears (lets arrival teleports settle first)
	RetryOnCooldown = true,    -- ride on its 60 s respawn timer: mount it when the timer ends
	AutoParkInPlaza = false,   -- true = the old rule (rides auto-park in the Gate Plaza safe zone)
	ModelFolder = "Rides",     -- ReplicatedStorage.Assets.<ModelFolder>.<rideId> or .Default = car model; else box
})

return {
	Rides = Rides,
	ByTier = ByTier,
	MaxTier = 5,
	Behaviour = Behaviour,
}
