--!strict
-- Ranger shifts (owner, 2026-12-06): being a Ranger is a timed privilege, the same for players and bots.
--  * A shift lasts ShiftSeconds; the HUD shows the time left and warns WarnSeconds before the end.
--  * At the end the Ranger is swapped back to Civilian (as soon as they are free: not KO'd, netting or travelling).
--  * Taking an Exit Point hop while a Ranger ends the shift: the picker warns first ("Leaving ends your Ranger
--    shift"), a second tap confirms and you hop as a Civilian.
--  * After a shift ends (time or exit), you can't re-enlist for ReEnlistCooldown seconds, so the slot goes to the
--    next critter in the Ranger queue.
-- Server: RoleService (timer, end, cooldown) + TravelService (exit hop). Client: HudController (timer pill + warning),
-- ExitPointController (confirm tap). Attributes on the player: RangerShiftEndsAt (server time, 0 = not on shift),
-- RangerReEnlistAt (server time, 0 = free to enlist). Toast texts: ToastController codes RangerShift*, RangerReEnlist.
local RangerShift = {
	ShiftSeconds = 15 * 60,
	WarnSeconds = 60,
	ReEnlistCooldown = 3 * 60,
	ExitWarning = "Leaving ends your Ranger shift",
	ExitConfirm = "Tap again to go",
}

return RangerShift
