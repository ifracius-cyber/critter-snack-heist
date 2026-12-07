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
local RunService = game:GetService("RunService")
local TeleportService = game:GetService("TeleportService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Batches = require(Shared.Config.Batches)
local PlaceRole = require(Shared.PlaceRole)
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

local loading: { [Player]: boolean } = {}

local function load(player: Player)
	if Actor.isBot(player) then
		return
	end
	if loading[player] then -- another caller is assigning right now: wait for it (never assign twice)
		local t0 = os.clock()
		while loading[player] and os.clock() - t0 < 15 do
			task.wait(0.1)
		end
		return
	end
	loading[player] = true
	local ok, rec = pcall(BatchLogic.assign, Batches :: any, store, player.UserId, BatchService.cycle())
	loading[player] = nil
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

-- The record, loading it now (yields) when ProfileLoaded's load has not finished yet. nil for bots / switched off.
function BatchService.ensure(player: Player): BatchLogic.PlayerRec?
	if not Batches.Enabled or Actor.isBot(player) then
		return nil
	end
	if not records[player] then
		load(player)
	end
	return records[player]
end

------------------------------------------------------------------ batch map servers
-- Each (cycle, batch, map) is one reserved Hollow server. Its access code is kept in the store under
-- "s<cycle>_<batch>_<map>", and the reverse "h<PrivateServerId>" tells a server which batch map it hosts.
local codes: { [string]: string } = {}
local hostChecked, hostKey = false, nil :: string?

local function mapKey(rec: BatchLogic.PlayerRec): string
	return ("%d_%d_%d"):format(rec.cycle, rec.batch, rec.map)
end

-- Access code of the player's batch map server (reserved once, race-safe). nil in Studio / when switched off.
function BatchService.hollowCode(player: Player): string?
	local rec = BatchService.ensure(player)
	if not rec or not Batches.BatchMapServers or RunService:IsStudio() then
		return nil
	end
	local key = mapKey(rec)
	if codes[key] then
		return codes[key]
	end
	local existing = store.get("s" .. key)
	if type(existing) == "string" then
		codes[key] = existing
		return existing
	end
	local placeId = (PlaceRole.placeIds :: any).Hollow or 0
	local ok, made, serverId = pcall(function(): (string, string)
		return TeleportService:ReserveServer(placeId)
	end)
	if not ok or type(made) ~= "string" then
		warn("[BatchService] ReserveServer failed: " .. tostring(made))
		return nil
	end
	local final = made
	store.update("s" .. key, function(old: any): any
		if type(old) == "string" then
			final = old -- another server won the race
			return nil
		end
		return made
	end)
	if final == made and type(serverId) == "string" then
		store.update("h" .. serverId, function(): any
			return key
		end)
	end
	codes[key] = final
	return final
end

-- "cycle_batch_map" when this server is a batch map server (reverse key written at reservation), else nil.
function BatchService.hostedMap(): string?
	if hostChecked then
		return hostKey
	end
	hostChecked = true
	if game.PrivateServerId == "" or game.PrivateServerOwnerId ~= 0 then
		return nil -- public server or a VIP server
	end
	local v = store.get("h" .. game.PrivateServerId)
	hostKey = if type(v) == "string" then v else nil
	return hostKey
end

function BatchService.isBatchServer(): boolean
	return BatchService.hostedMap() ~= nil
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
		if not records[player] then
			task.spawn(load, player)
		end
	end)
	SeasonService.RolledOver.connect(function(player: Player)
		local rec = records[player]
		if rec and rec.cycle ~= BatchService.cycle() then
			task.spawn(load, player)  -- new cycle: reshuffle (honours a pending friend move)
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		records[player] = nil
		loading[player] = nil
	end)
end

return BatchService
