--!strict
-- AI players ("bots") tuning (SPEC v0.4 §12 NPC AI, CONTRACTS v2 §8d). Server-authoritative; bots use the same
-- services and rules as players. Tune only here.
export type Skill = {
	reaction: number,        -- s a target must be seen before a Ranger bot commits / before a bot answers a hit
	aimErrorDeg: number,     -- random aim cone for Energy Bolt / Bubble / gadget shots
	decision: number,        -- 0..1 chance to make the "smart" choice (sell vs bank, flee vs fight, hide)
	aggression: number,      -- 0..1 chance to start a fight (rob a carrier, fight back a Ranger)
	whistleChance: number,   -- Ranger bot: chance to Whistle at a lost target's last spot (reveals hiders)
	carryFill: number,       -- fraction of carry capacity before heading out
	raidChance: number,      -- chance per Hollow visit to try a den raid
	attackGap: number,       -- extra s between bot attacks (on top of power cooldowns)
}

local Npc = {
	Enabled = true,
	-- Auto-fill: live servers top up to AutoFillTarget actors (real players + bots) when few players are online.
	AutoFill = true,
	AutoFillTarget = 6,
	MaxBots = 10,                 -- hard cap (auto-fill + dev bots); keep 8..12
	AutoFillEvery = 5,            -- s between auto-fill adjustments (one bot added/removed per step)

	-- Brain + navigation budget
	TickHz = 5,                   -- central brain tick
	MaxBrainsPerTick = 12,        -- round-robin budget per tick
	MaxPathComputesPerSec = 4,    -- server-wide PathfindingService:ComputeAsync budget
	PathCacheTTL = 20,            -- s a cached path (start cell -> goal cell) is reused
	PathCacheCell = 8,            -- studs, cache key grid
	RepathInterval = 2.5,         -- s before a moving goal path is recomputed
	WaypointReach = 3.5,
	StuckTime = 1.5,

	-- Perception (Ranger bots + townsfolk bots)
	SightRange = 70,
	SightConeDeg = 140,
	HearRange = 14,               -- seen regardless of facing (still needs LOS)
	LoseSightAfter = 3,           -- s without LOS -> search last known spot
	SearchTime = 8,
	RadarHeat = 4,                -- Heat >= this: Ranger bots know the fuzzy position without LOS (like the radar)
	WitnessRange = 40,            -- Civilian bot sees a grab -> "!" + Heat + nearest Ranger bot dispatched
	WitnessHeat = 4,
	WitnessCooldown = 20,

	-- Role mix (Rangers also respect the 30 % Ranger cap in RoleService)
	RangerShare = 0.3,
	CivilianShare = 0.15,         -- ambient townsfolk; they later pull up the bandana
	CivilianMinTime = 30,
	CivilianMaxTime = 90,

	-- Starting kit (bots are in-memory only, never saved)
	StartNibblePicks = 4,
	StartLooseCrumbsPerDenLevel = 400,
	GadgetChance = { Easy = 0, Normal = 0.5, Hard = 0.9 },

	-- Difficulty: tier mix follows the real players' average Den level + Power level (progression feels earned)
	TierThresholds = { Normal = 2, Hard = 5 },
	TierDenOffset = { Easy = -1, Normal = 0, Hard = 1 },
	Skills = {
		Easy = { reaction = 0.9, aimErrorDeg = 16, decision = 0.5, aggression = 0.25, whistleChance = 0,
			carryFill = 0.5, raidChance = 0, attackGap = 0.6 },
		Normal = { reaction = 0.5, aimErrorDeg = 8, decision = 0.75, aggression = 0.5, whistleChance = 0.35,
			carryFill = 0.75, raidChance = 0.3, attackGap = 0.3 },
		Hard = { reaction = 0.25, aimErrorDeg = 3, decision = 0.92, aggression = 0.75, whistleChance = 0.65,
			carryFill = 1.0, raidChance = 0.5, attackGap = 0.1 },
	} :: { [string]: Skill },

	-- Rewards for players (PvE progression; unboosted values are what leaderboards record)
	Rewards = {
		OutrunSeconds = 6,        -- carrying, a chasing Ranger bot lost sight of you for this long
		OutrunPawXp = 5, OutrunCrumbs = 40,
		KOBotPawXp = 3, KOBotCrumbs = 25,  -- KO a bot Bandit (its loot drops as usual)
		FullPerMinute = 3,        -- rewards per rolling minute at full value; after that each halves (anti-farm)
		MinFactor = 0.1,
	},

	-- Names: cute generated critter names + a "BOT" tag in the UI
	NameFirst = { "Pip", "Bun", "Mochi", "Tater", "Waffles", "Biscuit", "Nugget", "Pudding", "Sprinkle", "Doodle",
		"Pickle", "Muffin", "Toffee", "Bean", "Crumpet", "Noodle", "Peanut", "Jellybean", "Sesame", "Clover" },
	NameSecond = { "Whiskers", "Paws", "Snout", "Tail", "Nibbles", "Fluff", "Scoot", "Bop", "Sniff", "Wiggle" },

	-- Studio-only dev toggles (never on live servers): workspace attribute DevBots = number of extra bots,
	-- workspace attribute BotAutoFill = false disables auto-fill in Studio. DevHook: BotService.devSpawn(kind, player).
	DevBotsAttribute = "DevBots",
	AutoFillAttribute = "BotAutoFill",
	RuntimeFolder = "RuntimeNpcs",
	AwayTime = 12,                -- s a bot spends on an off-map den trip (split-place servers)
}

return Npc
