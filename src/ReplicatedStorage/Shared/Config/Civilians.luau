--!strict
-- AI townsfolk (SPEC §12.2, CONTRACTS §8g): Tenants walk daily routines (home -> parks / shops / cart corners ->
-- home, window light on while home); Workers are stationed in the heist buildings with idle work loops. Both have
-- sight (Config/Vision profiles Tenant / Worker): a seen grab runs a "calling the Rangers" meter. Hold-ups
-- (Config/HoldUp) freeze them and block the call. Server-only behaviour; capped for the phone budget.
export type Appearance = {
	species: string,        -- placeholder rig colors (Blender critter bodies replace these, same id)
	outfit: string,         -- "Tenant" | "Apron" | "ChefHat" | "Cap" | "Vest" (placeholder accessory)
	main: Color3, accent: Color3, outfitColor: Color3,
}

local Civilians = {
	Enabled = true,
	-- Phone perf budget: hard caps (bot players are separate, Config/Npc MaxBots).
	MaxTenants = 8,
	MaxWorkers = 6,
	TickHz = 5,
	MaxBrainsPerTick = 8,
	MaxPathComputesPerSec = 2,
	-- No real player within this many studs: the NPC stands still (no paths, no vision).
	SleepRange = 260,
	WalkSpeed = 9,
	WorkWalkSpeed = 6,
	ArriveDist = 3.5,
	MoveTimeout = 9,        -- s before a stuck leg is re-planned

	-- Markers (CollectionService tags, invisible parts; the rebuilt city keeps the same tags):
	--   HomeDoor  Part  attrs HomeId (string)               a tenant's front door (apartments / mid-rises)
	--   HomeLight Part  attrs HomeId (string)               window light near the door (child PointLight/SurfaceLight)
	--   WorkSpot  Part  attrs ZoneId (string), Role (string) station inside zone_bakery / zone_candy / zone_trucks
	--   Hangout   Part  attrs Kind ("Park" | "Shop" | "Cart") routine stop; CartSpot parts are also used
	Tags = { HomeDoor = "HomeDoor", HomeLight = "HomeLight", WorkSpot = "WorkSpot", Hangout = "Hangout",
		CartSpot = "CartSpot" },
	RuntimeFolder = "RuntimeTownsfolk",   -- workspace folder for bodies
	StateFolder = "Townsfolk",            -- ReplicatedStorage folder (reserved for client-readable state)

	-- Tenant day: home (inside, light on) -> Legs stops -> home.
	HomeStay = { 18, 40 },
	HangoutStay = { 8, 20 },
	Legs = { 2, 4 },
	-- Worker loop: idle at a station, then walk to another station of the same zone.
	WorkIdle = { 5, 11 },
	WorkWander = 36,        -- studs: stations of the same zone within this are part of one worker's loop

	-- "Call the Rangers" (after the worker / tenant sees a crime, VisionService "!")
	Call = {
		Seconds = 4,        -- meter fill time (phone call), only while not held up
		Drain = 0.6,        -- meter drained per s while held up or the suspect is gone
		Heat = 4,           -- HeatPts added to the reported Bandit (same as the old townsfolk witness)
		BlipSeconds = 15,   -- radar Alarm blip for Ranger players
		BlipRadius = 18,
		Cooldown = 20,      -- s before the same NPC can call again
		AlertSeconds = 2.5, -- "!" bubble (model AlertUntil, BotController/NpcAwarenessController)
	},

	Names = { "Mrs. Puddle", "Mr. Crumble", "Auntie Fig", "Gus", "Hazel", "Old Pip", "Juniper", "Basil", "Marzi",
		"Pickles", "Rosie", "Bram", "Tilly", "Oswin", "Dot", "Wren" },

	WorkerRoles = {
		zone_bakery = { "Baker", "Cashier" },
		zone_candy = { "Shopkeeper", "Cashier" },
		zone_trucks = { "TruckCook", "Cashier" },
	} :: { [string]: { string } },

	-- Appearance ids -> placeholder look. NpcBody.build(appearanceId) prefers a Blender body
	-- ServerStorage.NpcBodies.<appearanceId> (Model with Humanoid + HumanoidRootPart) when it exists.
	Appearances = {
		tenant_raccoon = { species = "Raccoon", outfit = "Tenant", main = Color3.fromRGB(128, 128, 140),
			accent = Color3.fromRGB(55, 55, 66), outfitColor = Color3.fromRGB(110, 160, 210) },
		tenant_possum = { species = "Possum", outfit = "Tenant", main = Color3.fromRGB(225, 220, 215),
			accent = Color3.fromRGB(240, 170, 180), outfitColor = Color3.fromRGB(200, 120, 160) },
		tenant_squirrel = { species = "Squirrel", outfit = "Cap", main = Color3.fromRGB(205, 120, 60),
			accent = Color3.fromRGB(245, 220, 180), outfitColor = Color3.fromRGB(90, 150, 90) },
		tenant_hedgehog = { species = "Hedgehog", outfit = "Tenant", main = Color3.fromRGB(150, 105, 70),
			accent = Color3.fromRGB(240, 215, 175), outfitColor = Color3.fromRGB(230, 190, 80) },
		worker_baker = { species = "Hedgehog", outfit = "ChefHat", main = Color3.fromRGB(150, 105, 70),
			accent = Color3.fromRGB(240, 215, 175), outfitColor = Color3.fromRGB(250, 248, 240) },
		worker_cashier = { species = "Possum", outfit = "Apron", main = Color3.fromRGB(225, 220, 215),
			accent = Color3.fromRGB(240, 170, 180), outfitColor = Color3.fromRGB(220, 90, 90) },
		worker_shopkeeper = { species = "Squirrel", outfit = "Vest", main = Color3.fromRGB(205, 120, 60),
			accent = Color3.fromRGB(245, 220, 180), outfitColor = Color3.fromRGB(236, 72, 153) },
		worker_cook = { species = "Raccoon", outfit = "ChefHat", main = Color3.fromRGB(128, 128, 140),
			accent = Color3.fromRGB(55, 55, 66), outfitColor = Color3.fromRGB(250, 248, 240) },
	} :: { [string]: Appearance },
	TenantLooks = { "tenant_raccoon", "tenant_possum", "tenant_squirrel", "tenant_hedgehog" },
	WorkerLooks = { Baker = "worker_baker", Cashier = "worker_cashier", Shopkeeper = "worker_shopkeeper",
		TruckCook = "worker_cook" } :: { [string]: string },
}

return Civilians
