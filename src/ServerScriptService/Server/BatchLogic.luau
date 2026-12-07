--!strict
-- BatchLogic: pure settlement-batch rules (Config/Batches), no Roblox services, so Studio can simulate thousands of
-- players against an in-memory store (tools/studio/SimulateBatches.luau) and BatchService runs the same code on
-- DataStores. A store is { get(key) -> any, update(key, fn(old) -> new?) -> any } (fn returning nil = no change).
--
-- Keys (store Config.StoreName):
--   "u<userId>" -> PlayerRec { cycle, batch, map, slot, pending? = { batch, from } }
--   "c<cycle>"  -> CycleIndex { batches = { ["<batch>"] = { count, maps = { ["<map>"] = { ["<slot>"] = userId } } } } }
-- Every player gets a batch, a map (1..MapsPerBatch) and a den slot (1..DensPerMap) per cycle. The slot is theirs
-- for the whole cycle (the den keeps its place while they are offline). Fill-first: new players go into the
-- lowest-numbered batch with room, on its emptiest map, so batches fill up and stay lively.
local BatchLogic = {}

export type Config = {
	MapsPerBatch: number,
	DensPerMap: number,
	ReshuffleEverySeasons: number,
	FriendJoin: { Enabled: boolean, ImmediateIfNoDenProgress: boolean, ElseAtNextCycle: boolean },
}
export type Pending = { batch: number, from: number }
export type PlayerRec = { cycle: number, batch: number, map: number, slot: number, pending: Pending? }
export type Store = {
	get: (key: string) -> any,
	update: (key: string, fn: (any) -> any) -> any,
}

function BatchLogic.capacity(cfg: Config): number
	return cfg.MapsPerBatch * cfg.DensPerMap
end

-- Cycle id from a weekly season id (1-based). ReshuffleEverySeasons 0 = one cycle forever.
function BatchLogic.cycleOf(cfg: Config, seasonId: number): number
	if cfg.ReshuffleEverySeasons <= 0 then
		return 1
	end
	return math.floor((math.max(seasonId, 1) - 1) / cfg.ReshuffleEverySeasons) + 1
end

local function batchEntry(index: any, batch: number): any
	index.batches = index.batches or {}
	local k = tostring(batch)
	local b = index.batches[k]
	if not b then
		b = { count = 0, maps = {} }
		index.batches[k] = b
	end
	return b
end

-- Take a den slot in `batch` (emptiest map, first free slot). Returns map, slot, or nil when the batch is full.
local function takeSlot(cfg: Config, index: any, batch: number, userId: number): (number?, number?)
	local b = batchEntry(index, batch)
	if b.count >= BatchLogic.capacity(cfg) then
		return nil, nil
	end
	local bestMap, bestUsed = nil, math.huge
	for m = 1, cfg.MapsPerBatch do
		local slots = b.maps[tostring(m)]
		local used = 0
		if slots then
			for _ in slots do
				used += 1
			end
		end
		if used < cfg.DensPerMap and used < bestUsed then
			bestMap, bestUsed = m, used
		end
	end
	if not bestMap then
		return nil, nil
	end
	local mk = tostring(bestMap)
	b.maps[mk] = b.maps[mk] or {}
	for s = 1, cfg.DensPerMap do
		if b.maps[mk][tostring(s)] == nil then
			b.maps[mk][tostring(s)] = userId
			b.count += 1
			return bestMap, s
		end
	end
	return nil, nil
end

local function freeSlot(index: any, rec: PlayerRec)
	local b = index.batches and index.batches[tostring(rec.batch)]
	local slots = b and b.maps[tostring(rec.map)]
	if slots and slots[tostring(rec.slot)] ~= nil then
		slots[tostring(rec.slot)] = nil
		b.count = math.max(0, b.count - 1)
	end
end

local function firstOpenBatch(cfg: Config, index: any): number
	local cap = BatchLogic.capacity(cfg)
	local n = 1
	while true do
		local b = index.batches and index.batches[tostring(n)]
		if not b or b.count < cap then
			return n
		end
		n += 1
	end
end

-- The player's record for `cycle`, assigning one if needed (new player or a new cycle). A pending friend move is
-- honoured at a new cycle when the friend's batch has room; otherwise fill-first.
function BatchLogic.assign(cfg: Config, store: Store, userId: number, cycle: number): PlayerRec
	local rec: PlayerRec? = store.get("u" .. userId)
	if rec and rec.cycle == cycle then
		return rec
	end
	local wantBatch = rec and rec.pending and rec.pending.batch or nil
	local placed: PlayerRec? = nil
	store.update("c" .. cycle, function(old: any): any
		local index = if type(old) == "table" then old else { batches = {} }
		local batch, map, slot = nil, nil, nil
		if wantBatch then
			map, slot = takeSlot(cfg, index, wantBatch, userId)
			if map then
				batch = wantBatch
			end
		end
		if not batch then
			batch = firstOpenBatch(cfg, index)
			map, slot = takeSlot(cfg, index, batch, userId)
		end
		placed = { cycle = cycle, batch = batch :: number, map = map :: number, slot = slot :: number }
		return index
	end)
	local final = placed :: PlayerRec
	store.update("u" .. userId, function(): any
		return final
	end)
	return final
end

-- Ask to join `friendId`'s batch (the caller checks they really are friends). Result codes:
-- "moved" (now), "pending" (at the next cycle), "same" (already together), "full", "off", "friend_unknown".
function BatchLogic.joinFriend(cfg: Config, store: Store, userId: number, friendId: number, cycle: number,
	hasDenProgress: boolean): string
	if not cfg.FriendJoin.Enabled then
		return "off"
	end
	local mine = BatchLogic.assign(cfg, store, userId, cycle)
	local theirs: PlayerRec? = store.get("u" .. friendId)
	if not theirs or theirs.cycle ~= cycle then
		return "friend_unknown"
	end
	local target = theirs.batch
	if target == mine.batch then
		return "same"
	end
	if cfg.FriendJoin.ImmediateIfNoDenProgress and not hasDenProgress then
		local moved: PlayerRec? = nil
		store.update("c" .. cycle, function(old: any): any
			local index = if type(old) == "table" then old else { batches = {} }
			local map, slot = takeSlot(cfg, index, target, userId)
			if not map then
				return nil -- full: index unchanged
			end
			freeSlot(index, mine)
			moved = { cycle = cycle, batch = target, map = map :: number, slot = slot :: number }
			return index
		end)
		if moved then
			local m = moved :: PlayerRec
			store.update("u" .. userId, function(): any
				return m
			end)
			return "moved"
		end
		if not cfg.FriendJoin.ElseAtNextCycle then
			return "full"
		end
	elseif not cfg.FriendJoin.ElseAtNextCycle then
		return "off"
	end
	-- next cycle: remember the wish; assign() honours it then if that batch has room
	store.update("u" .. userId, function(old: any): any
		local r = if type(old) == "table" then old else mine
		r.pending = { batch = target, from = friendId }
		return r
	end)
	return "pending"
end

-- Robbing is only allowed between players of the same batch in the same cycle.
function BatchLogic.canRob(store: Store, robberId: number, ownerId: number, cycle: number): boolean
	local a: PlayerRec? = store.get("u" .. robberId)
	local b: PlayerRec? = store.get("u" .. ownerId)
	return a ~= nil and b ~= nil and a.cycle == cycle and b.cycle == cycle and a.batch == b.batch
end

-- In-memory store (Studio simulation, tests). Values are copied in and out like a real DataStore.
function BatchLogic.memoryStore(): Store
	local data: { [string]: any } = {}
	local function copy(v: any): any
		if type(v) ~= "table" then
			return v
		end
		local t = {}
		for k, x in v do
			t[k] = copy(x)
		end
		return t
	end
	return {
		get = function(key: string): any
			return copy(data[key])
		end,
		update = function(key: string, fn: (any) -> any): any
			local new = fn(copy(data[key]))
			if new ~= nil then
				data[key] = copy(new)
			end
			return copy(data[key])
		end,
	}
end

return BatchLogic
