--!strict
-- Sight-based awareness for NPCs (SPEC §12.1, CONTRACTS §8g). Used by VisionService for bot Rangers (and the bot
-- Bandits they watch) and for townsfolk (Tenants + Workers). Server-authoritative; clients only read the viewer
-- model's Suspicion / SuspectId / VisionState attributes to draw the "?" -> "!" meter. Tune only here.
export type Profile = {
	range: number,          -- studs
	coneDeg: number,        -- full field-of-view cone
	centreDeg: number,      -- full "centre" cone: inside it notice runs at full speed
	peripheralRate: number, -- notice speed multiplier at the cone edge (lerps from 1 at the centre edge)
	hearRange: number,      -- studs: noticed regardless of facing (still needs line of sight)
	fillTime: number,       -- s of a crime seen at the centre, close up, to fill "?" -> "!"
	farFactor: number,      -- notice speed multiplier at max range (lerps from 1 at 0 studs)
	decay: number,          -- meter drained per s while nothing is seen
	crimesOnly: boolean,    -- true: the meter only fills while the target is doing a crime
}

local Vision = {
	TickHz = 5,
	-- A viewer with no real player within (range + this) is skipped (phones: nobody to show it to).
	SleepMargin = 40,

	-- What counts as "seen stealing" (owner 2026-12-06): a grab in the city, attacking someone, a hold-up,
	-- or carrying stolen snacks with Heat. Only Bandits in Crumbton can commit crimes.
	CrimeWindow = 3,        -- s after a grab / attack / hold-up that the act itself is "seen"
	CarryHeatPtsMin = 1,    -- carrying (CarryValue > 0) with HeatPts >= this is a crime in plain sight

	-- After "!": chase / call. Out of sight this long -> search the last known spot, then give up.
	LoseSightAfter = 6,
	SearchTime = 8,
	-- Townsfolk call -> nearest bot Ranger gets the target + last spot as a "reported" alert.
	ReportRange = 260,

	-- Line of sight: walls (CanCollide) block; these tags block even when non-collidable (bushes, hide spots).
	BlockerTags = { "HideSpot", "VisionBlocker" },

	Profiles = {
		Ranger = { range = 70, coneDeg = 105, centreDeg = 40, peripheralRate = 0.35, hearRange = 10,
			fillTime = 1.1, farFactor = 0.5, decay = 0.35, crimesOnly = true },
		Worker = { range = 40, coneDeg = 90, centreDeg = 34, peripheralRate = 0.3, hearRange = 6,
			fillTime = 1.4, farFactor = 0.45, decay = 0.4, crimesOnly = true },
		Tenant = { range = 32, coneDeg = 90, centreDeg = 34, peripheralRate = 0.3, hearRange = 5,
			fillTime = 1.6, farFactor = 0.45, decay = 0.4, crimesOnly = true },
	} :: { [string]: Profile },
}

return Vision
