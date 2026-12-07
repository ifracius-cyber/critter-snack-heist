--!strict
-- Transform (owner feedback #2 C7, 2026-12-06): hold F (PC), hold L1 (gamepad) or hold the on-screen "Bandit"
-- button (phone) to turn a Civilian into a Bandit. Replaces the old Snack Bandana toggle for real players.
-- Server-timed (TransformService): the client only sends start / cancel; the server records the start time and
-- completes only if the hold stayed unbroken for the full duration. Read by TransformService (server) and the HUD
-- hold circle (client, cosmetic fill only).
local Transform = {}

-- Seconds of unbroken hold, Civilian -> Bandit.
Transform.HoldSeconds = 1.5
-- Seconds of unbroken hold, Bandit -> Civilian (same rules as the old bandana-down: nothing carried, outside heist
-- zones, 15 s calm). Set to 0 to disallow switching back by hold.
Transform.BackHoldSeconds = 1.5
-- Bandit lock (owner feedback #3, 2026-12-07): once a Civilian becomes a Bandit (hold, or bots' bandana toggle),
-- there is no way back to Civilian until they leave the place (teleport / exit point / leave the server: the
-- lock is per server) or get KO'd / die (CritterService clears the player attribute BanditLocked). Server-enforced
-- in CritterService.transformCheck + the bots' bandana path; the HUD circle / touch button show "Locked".
-- false = the old way back (BackHoldSeconds hold under the bandana-down rules).
Transform.BanditLock = true
-- Server check interval while a hold runs (s).
Transform.TickSeconds = 0.1
-- Cancel if the critter moves more than this many studs from where the hold started. 0 = walking is allowed
-- (the default: kids can keep moving while they transform).
Transform.MaxMoveStuds = 0
-- Any damage taken after the hold started cancels it.
Transform.CancelOnDamage = true

-- Parked old path: false = RequestToggleBandana from a real client is ignored (bots still use it through
-- RemoteGuard.actAs). Set true to bring the old instant toggle back for players.
Transform.LegacyBandanaForPlayers = false

-- Transform animation: reuses the uploaded "cheer" clip (Config/Critters Clips) until a dedicated one exists.
-- TODO(rigger-animator): dedicated "transform" clip (paws to chest -> pose), then set Clip = "transform".
Transform.Clip = "cheer"

return Transform
