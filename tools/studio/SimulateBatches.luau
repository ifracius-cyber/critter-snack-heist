-- SimulateBatches (Studio command bar / MCP, any datamodel). Checks Server/BatchLogic (settlement batches,
-- Config/Batches) against an in-memory store: nothing is written to DataStores or the place.
-- Uses ServerScriptService.Server.BatchLogic when synced; the MCP runner may instead pass the module source in
-- _G.BatchLogicSource (it is loaded into an unparented ModuleScript).
local BatchLogic
if _G.BatchLogicSource then
	local m = Instance.new("ModuleScript")
	m.Source = _G.BatchLogicSource
	BatchLogic = require(m)
else
	BatchLogic = require(game:GetService("ServerScriptService").Server.BatchLogic)
end

local cfg = {
	MapsPerBatch = 6,
	DensPerMap = 20,
	ReshuffleEverySeasons = 4,
	FriendJoin = { Enabled = true, ImmediateIfNoDenProgress = true, ElseAtNextCycle = true },
}
local out = {}
local fails = 0
local function check(name: string, ok: boolean)
	if not ok then
		fails += 1
	end
	table.insert(out, (if ok then "PASS " else "FAIL ") .. name)
end

local store = BatchLogic.memoryStore()
local N = 1000
local c1 = BatchLogic.cycleOf(cfg, 5)
check("cycleOf monthly: seasons 1-4 -> 1, 5-8 -> 2, 9 -> 3",
	BatchLogic.cycleOf(cfg, 1) == 1 and BatchLogic.cycleOf(cfg, 4) == 1 and c1 == 2 and BatchLogic.cycleOf(cfg, 9) == 3)

local seen, perBatch, perMap, dup = {}, {}, {}, false
for u = 1, N do
	local r = BatchLogic.assign(cfg, store, u, c1)
	perBatch[r.batch] = (perBatch[r.batch] or 0) + 1
	local mk = r.batch .. ":" .. r.map
	perMap[mk] = (perMap[mk] or 0) + 1
	local sk = mk .. ":" .. r.slot
	if seen[sk] then
		dup = true
	end
	seen[sk] = u
	if u % 200 == 0 then
		task.wait()
	end
end
local nb, maxB, maxM = 0, 0, 0
for _, c in perBatch do
	nb += 1
	maxB = math.max(maxB, c)
end
for _, c in perMap do
	maxM = math.max(maxM, c)
end
check(("%d players -> %d batches, max %d per batch, max %d per map, last batch %d"):format(N, nb, maxB, maxM,
	perBatch[nb] or 0), nb == 9 and maxB == 120 and maxM == 20 and perBatch[9] == 40)
check("no two players share a den slot", not dup)
check("rejoin in the same cycle keeps the same den", BatchLogic.assign(cfg, store, 77, c1).slot == store.get("u77").slot)
check("same batch can rob (1 and 2)", BatchLogic.canRob(store, 1, 2, c1))
check("other batch cannot rob (1 and 500)", not BatchLogic.canRob(store, 1, 500, c1))

-- player 950 (batch 8, full) has built nothing and joins friend 999 (batch 9, has room): moves now, frees the slot
local r1 = BatchLogic.joinFriend(cfg, store, 950, 999, c1, false)
local b8 = store.get("c" .. c1).batches["8"].count
check(("player without den progress joins a friend now: %s (batch 8 now %d)"):format(r1, b8),
	r1 == "moved" and store.get("u950").batch == store.get("u999").batch and b8 == 119)
BatchLogic.assign(cfg, store, 1001, c1) -- one more new player: fill-first puts them in the freed batch-8 den
check("freed den is reused by the next new player", store.get("u1001").batch == 8)
local r2 = BatchLogic.joinFriend(cfg, store, 990, 5, c1, true)
check("player with den progress waits for next cycle: " .. r2, r2 == "pending" and store.get("u990").pending.batch == 1)
local r3 = BatchLogic.joinFriend(cfg, store, 991, 5, c1, false)
check("friend's batch full -> waits for next cycle: " .. r3, r3 == "pending")
check("already together -> same", BatchLogic.joinFriend(cfg, store, 2, 3, c1, false) == "same")

local c2 = BatchLogic.cycleOf(cfg, 9)
local f = BatchLogic.assign(cfg, store, 5, c2)
local m = BatchLogic.assign(cfg, store, 990, c2)
check(("next cycle honours the wish: friend batch %d, mover batch %d"):format(f.batch, m.batch),
	m.batch == f.batch and m.cycle == c2)
check("an old-cycle record cannot rob in the new cycle", not BatchLogic.canRob(store, 990, 991, c2))

local total = 0
for _, b in store.get("c" .. c1).batches do
	total += b.count
end
check(("cycle %d index holds %d dens for %d players"):format(c1, total, N + 1), total == N + 1)

local off = table.clone(cfg)
off.FriendJoin = { Enabled = false, ImmediateIfNoDenProgress = true, ElseAtNextCycle = true }
check("switch FriendJoin.Enabled = false -> off", BatchLogic.joinFriend(off, store, 10, 999, c1, false) == "off")
local weekly = table.clone(cfg)
weekly.ReshuffleEverySeasons = 1
check("switch ReshuffleEverySeasons = 1 -> season 5 is cycle 5", BatchLogic.cycleOf(weekly, 5) == 5)
local never = table.clone(cfg)
never.ReshuffleEverySeasons = 0
check("switch ReshuffleEverySeasons = 0 -> always cycle 1", BatchLogic.cycleOf(never, 40) == 1)

table.insert(out, 1, ("%d checks, %d failed"):format(#out, fails))
return table.concat(out, "\n")
