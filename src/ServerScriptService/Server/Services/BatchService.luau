--!strict
-- BatchService (owner feedback #3 + card picks 2026-12-07): settlement batches. Every player belongs to one batch
-- (Config/Batches: 6 Hollow maps x 20 dens, ~120 players) per cycle (4 weekly seasons = monthly reshuffle) and may
-- only rob dens of players in the same batch. Rules live in Server/BatchLogic (pure, simulated by
-- tools/studio/SimulateBatches.luau); this service runs them on DataStore "Batches_v1" through DataService.kv*.
--  * On ProfileLoaded: assign (or keep) the player's batch / map / den slot for the current cycle and mirror it on
--    the player as attributes BatchId, BatchMap, DenSlot (UI + routing read these).
--  * canRob(robber, owner): same batch and cycle. AI bots live in one server only and are never blocked.
--  * joinFriend(player, friendUserId): real Roblox friends only; den progress decides "now" vs "next cycle".
-- TODO(Map hub): routing (Config/Batches.FirstJoinRoute) reads BatchMap/DenSlot to send a player to their
-- batch's Hollow map server; a RequestJoinFriendBatch remote + UI button come with the Map hub screens.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Batches = require(Shared.Config.Batches)
local Types = require(Shared.Types)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local BatchLogic = require(script.Parent.Parent.BatchLogic)
local DataService = require(script.Parent.DataService)
local SeasonService = require(script.Parent.SeasonService)

local BatchService = {}

local records: { [Player]: BatchLogic.PlayerRec } = {}

-- BatchLogic store backed by DataService (memory mode in Studio, DataStore live). A failed read returns nil.
local store: BatchLogic.Store = {
	get = function(key: string): any
		local ok, v = DataService.kvGet(Batches.StoreName, key)
		return if ok then v else nil
	end,
	update = function(key: string, fn: (any) -> any): any
		DataService.kvUpdate(Batches.StoreName, key, fn)
		return nil
	end,
}

function BatchService.cycle(): number
	return BatchLogic.cycleOf(Batches :: any, SeasonService.currentId())
end

local function mirror(player: Player, rec: BatchLogic.PlayerRec?)
	Util.setAttr(player, "BatchId", if rec then rec.batch else nil)
	Util.setAttr(player, "BatchMap", if rec then rec.map else nil)
	Util.setAttr(player, "DenSlot", if rec then rec.slot else nil)
end

local function load(player: Player)
	if Actor.isBot(player) then
		return
	end
	local ok, rec = pcall(BatchLogic.assign, Batches :: any, store, player.UserId, BatchService.cycle())
	if not ok then
		warn("[BatchService] assign failed for " .. player.UserId .. ": " .. tostring(rec))
		return
	end
	if player.Parent then
		records[player] = rec
		mirror(player, rec)
	end
end

function BatchService.recordOf(player: Player): BatchLogic.PlayerRec?
	return records[player]
end

-- Built anything in the den this season? (decides an immediate friend move vs the next cycle)
local function hasDenProgress(p: Types.PlayerProfile?): boolean
	if not p then
		return true
	end
	local s = p.season
	return s.den.denLevel > 0 or next(s.denGear) ~= nil or next(s.den.shelves) ~= nil or #s.den.pantry > 0
end

-- true = robber may rob owner's den. Bots, and a switched-off rule, never block. A player whose batch record did not
-- load (DataStore outage) is not robbable and cannot rob, so no cross-batch robbing can slip through.
function BatchService.canRob(robber: Player, owner: Player): boolean
	if not Batches.Enabled or not Batches.EnforceRobbing or Actor.isBot(robber) or Actor.isBot(owner) then
		return true
	end
	local a, b = records[robber], records[owner]
	return a ~= nil and b ~= nil and a.cycle == b.cycle and a.batch == b.batch
end

-- Result codes from BatchLogic.joinFriend, plus "not_friends" / "error".
function BatchService.joinFriend(player: Player, friendUserId: number): string
	local okF, isFriend = pcall(function(): boolean
		return player:IsFriendsWith(friendUserId)
	end)
	if not okF or not isFriend then
		return "not_friends"
	end
	local okJ, result = pcall(BatchLogic.joinFriend, Batches :: any, store, player.UserId, friendUserId,
		BatchService.cycle(), hasDenProgress(DataService.get(player)))
	if not okJ then
		warn("[BatchService] joinFriend failed: " .. tostring(result))
		return "error"
	end
	if result == "moved" then
		load(player)
	end
	return result
end

function BatchService.init() end

function BatchService.start()
	if not Batches.Enabled then
		return
	end
	DataService.ProfileLoaded.connect(function(player: Player)
		task.spawn(load, player)
	end)
	SeasonService.RolledOver.connect(function(player: Player)
		local rec = records[player]
		if rec and rec.cycle ~= BatchService.cycle() then
			task.spawn(load, player)  -- new cycle: reshuffle (honours a pending friend move)
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		records[player] = nil
	end)
end

return BatchService
