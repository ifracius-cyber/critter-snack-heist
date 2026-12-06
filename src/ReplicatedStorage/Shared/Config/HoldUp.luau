--!strict
-- Hold-up (SPEC §12.3, CONTRACTS §8g), kid-safe: no guns, no damage. A Bandit aims their charged magic paw power
-- (or a cartoon gadget, owner may switch Trigger) at a worker or tenant: the NPC raises its paws, freezes, and its
-- "call the Rangers" meter drains and is blocked. Rangers ignore it. Copy: "Paws up!".
local HoldUp = {
	Enabled = true,
	-- "powerCharge": hold the Hold Up action (charges the Energy Bolt paw glow, never fires it).
	-- "gadget": same input, but only with an equipped gadget of GadgetType (owner may pick a cartoon gadget).
	Trigger = "powerCharge" :: "powerCharge" | "gadget",
	GadgetType = "",           -- Config/Gadgets type id used when Trigger = "gadget" (e.g. a confetti popper)
	Range = 20,                -- studs (start); KeepRange while holding
	KeepRange = 24,
	ConeDeg = 70,              -- the target must be inside the player's facing cone (full angle) and in LOS
	KeepConeDeg = 110,         -- looser while holding (turning a little doesn't drop it)
	CheckEvery = 0.2,          -- s between server hold checks
	ResumeDelay = 4,           -- s after release / walking away before the NPC may call again
	CountsAsCrime = true,      -- Rangers who see a hold-up treat it like a grab (VisionService)
	MaxHoldSeconds = 30,       -- hard cap per hold (then the NPC "shakes it off" and the resume delay starts)
	Copy = "Paws up!",
}

return HoldUp
