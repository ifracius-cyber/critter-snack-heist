--!strict
-- Settlement batches (owner card picks, 2026-12-07). A batch is a fixed group of players who share 6 linked Hollow
-- maps of 20 dens each (~120 players). Players hop between their batch's maps from the Map hub and can only rob
-- dens inside their own batch. Batches are rebuilt each "cycle"; a cycle is ReshuffleEverySeasons weekly wipes
-- (SeasonClock seasons), so 4 = monthly. Used by Server/BatchLogic + Services/BatchService.
local Batches = {
	Enabled = true,            -- false = no batch records at all (everyone can rob everyone, as before)
	EnforceRobbing = true,     -- false = batches are assigned but robbing is not limited to your batch
	MapsPerBatch = 6,
	DensPerMap = 20,           -- capacity of a batch = MapsPerBatch * DensPerMap
	ReshuffleEverySeasons = 4, -- 1 = every weekly wipe, 4 = monthly (owner pick), 0 = never reshuffle
	FriendJoin = {
		Enabled = true,                  -- a player may ask to join a friend's batch (if it has room)
		ImmediateIfNoDenProgress = true, -- move right away when the player has built nothing yet
		ElseAtNextCycle = true,          -- otherwise the move waits for the next reshuffle (if there is room then)
	},
	-- First join (owner, 2026-12-07): land in your own den on your batch's Hollow map, then the Map hub, then Crumbton.
	FirstJoinRoute = { "Den", "MapHub", "City" },
	RouteNewPlayersToDen = true, -- a brand-new player who joins Crumbton is sent to their den first (den unlocked)
	BatchMapServers = true,      -- each batch map is its own reserved Hollow server (else any Hollow server)
	StoreName = "Batches_v1",
}
return table.freeze(Batches)
