--!strict
-- BotService (SPEC v0.4 §12 "NPC AI", CONTRACTS v2 §8d): AI players that play Crumbton like real players.
-- Every action a bot takes is an intent sent through RemoteGuard.actAs -> the SAME validators, rate buckets and
-- handlers as a real client (grab, sell, bandana, attack, net, bubble, whistle, hide, role swap, upgrade, travel,
-- door pick, raid grab). Bots have an in-memory profile (DataService.addBot, never saved), a den plot (DenService),
-- Heat, Health, KO/respawn, carry, Pen, raids: all from the existing services via the Actor proxy.
--
-- Brain: one central tick at Npc.TickHz with a per-tick budget (Npc.MaxBrainsPerTick), small state machine per
-- role: Bandit (heist -> sell -> tunnel bank -> den upgrades / raid -> trolley back), Ranger (enlist -> patrol ->
-- perceive by cone + LOS (Hidden bandits unseen unless revealed) -> chase -> bubble/bonk -> net -> search -> patrol),
-- Civilian (ambient townsfolk: wander, witness grabs -> "!" + Heat + Ranger dispatch, later turn Bandit).
-- Navigation: PathfindingService with a server-wide compute budget, path cache (cell -> cell), periodic recompute,
-- straight MoveTo fallback, stuck jump; long trips (> Npc.TrailNavMin) route A* over the TrailNode graph first
-- (The Hollow's desert trails). NetworkOwner = server. Models under workspace.RuntimeNpcs (Atomic).
-- Passive toward real players (owner 2026-12-06, Npc.PassiveToPlayers): bots never start fights with, chase, net,
-- bubble, rob or raid real players, wait Npc.DropGraceSeconds before taking their drops, walk away from hot (high
-- Heat) players, and only hit back (softly, Npc.Retaliate*) at the real player who hit them. Bot vs bot unchanged.
-- Auto-fill tops the server up to Npc.AutoFillTarget actors; Studio-only dev bots via workspace attribute DevBots
-- and DevHook BotService.devSpawn(kind, player) (kinds: Bandit, Ranger, Civilian, Fighter, Chaser, Raider; the last
-- three are Studio test hooks that DO target the given player).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local PathfindingService = game:GetService("PathfindingService")
local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local PlaceRole = require(Shared.PlaceRole)
local Npc = require(Shared.Config.Npc)
local Zones = require(Shared.Config.Zones)
local Gadgets = require(Shared.Config.Gadgets)
local Cosmetics = require(Shared.Config.Cosmetics)
local Critters = require(Shared.Config.Critters)
local CritterAnim = require(Shared.CritterAnim)
local CritterRig = require(script.Parent.Parent.CritterRig)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local CombatService = require(script.Parent.CombatService)
local PickupService = require(script.Parent.PickupService)
local HeatService = require(script.Parent.HeatService)
local CritterService = require(script.Parent.CritterService)
local ZoneService = require(script.Parent.ZoneService)
local TravelService = require(script.Parent.TravelService)
local EconomyService = require(script.Parent.EconomyService)
local MovementService = require(script.Parent.MovementService)
local RoleService = require(script.Parent.RoleService)
local DenService = require(script.Parent.DenService)
local RaidService = require(script.Parent.RaidService)
local TelemetryService = require(script.Parent.TelemetryService)
local VisionService = require(script.Parent.VisionService)
local Vision = require(Shared.Config.Vision)

type Nav = {
	goal: Vector3?, wps: { PathWaypoint }?, idx: number, pathAt: number, pending: boolean,
	lastPos: Vector3, lastMoveT: number,
	-- trail route (A* over TrailNodes) toward trailGoal; trailOffUntil = PathfindingService fallback after getting stuck
	trail: { Vector3 }?, trailIdx: number, trailGoal: Vector3?, trailStuck: number, trailOffUntil: number,
}
type Bot = {
	actor: Player, name: string, tier: string, skill: Npc.Skill, wantRole: string, dev: string?, devTarget: Player?,
	model: Model, hum: Humanoid, root: BasePart, path: Path, nav: Nav,
	mode: string, modeT: number, waitUntil: number,
	zoneId: string?, pickup: Instance?, grabPhase: number, grabAt: number,
	target: Player?, seenSince: number, lastSeenPos: Vector3?, lastSeenT: number, searchUntil: number,
	whistled: boolean, chaseCarrying: boolean, losT: number, radarT: number,
	attackReadyAt: number, boltChargeAt: number, boltReadyAt: number, dashReadyAt: number, gadgetReadyAt: number,
	hitBy: Player?, hitAt: number, fightBack: boolean, robChecked: { [Player]: number },
	civUntil: number, enlistAt: number,
	hollowPlan: string?, upgrades: number, raidPlot: number, raidStep: number, travelAsked: boolean,
	fleeGoal: Vector3?, wanderGoal: Vector3?, wanderLegs: number,
	devGoal: Vector3?, devGoalT: number, devArrivedT: number,
	spawnedAt: number, walk: AnimationTrack?, idle: AnimationTrack?, lastState: string, anim: any?,
}

local BotService = {}

-- Hook (CONTRACTS §8d #17): may this bot start on a real player? Default false (owner: passive bots). A Ranger
-- vision module can override it, e.g. to let a bot Ranger net a real player it SAW stealing.
BotService.canTargetRealPlayer = function(_bot: Player, _player: Player): boolean
	return false
end

local bots: { Bot } = {}
local byActor: { [Player]: Bot } = {}
local claimed: { [Instance]: Bot } = {}
local pathCache: { [string]: { wps: { PathWaypoint }, t: number } } = {}
local pathTokens = Npc.MaxPathComputesPerSec
local pathTokenT = os.clock()
local pathCount, pathWindowT = 0, os.clock()
local nextUserId = -1001
local usedNames: { [string]: boolean } = {}
local rewardLog: { [Player]: { number } } = {}
local grabbedBy: { [string]: { bot: boolean, t: number } } = {}   -- pickup Uid -> last grabber was a bot (drop grace)
local robinIndex = 1
local brainMs = 0
local isStudio = RunService:IsStudio()

local SPECIES_COLORS: { [string]: { Color3 } } = {
	Raccoon = { Color3.fromRGB(128, 128, 140), Color3.fromRGB(55, 55, 66) },
	Hamster = { Color3.fromRGB(240, 205, 150), Color3.fromRGB(250, 240, 225) },
	Squirrel = { Color3.fromRGB(205, 120, 60), Color3.fromRGB(245, 220, 180) },
	RedPanda = { Color3.fromRGB(190, 85, 45), Color3.fromRGB(60, 40, 35) },
}

------------------------------------------------------------------ small helpers
local function now(): number
	return Util.now()
end

local function act(b: Bot, name: string, payload: any): any
	return RemoteGuard.actAs(b.actor, name, payload)
end

local function stateOf(p: Player): string
	return Util.strAttr(p, "CritterState", "Free")
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function pivotPos(inst: Instance): Vector3?
	local cf = Util.pivotOf(inst)
	return if cf then cf.Position else nil
end

local function nearestTaggedPos(tag: string, from: Vector3, filter: ((Instance) -> boolean)?): (Instance?, Vector3?)
	local best: Instance?, bestPos: Vector3? = nil, nil
	local bestD = math.huge
	for _, inst in Util.tagged(tag) do
		if filter and not filter(inst) then
			continue
		end
		local p = pivotPos(inst)
		if p then
			local d = (p - from).Magnitude
			if d < bestD then
				best, bestPos, bestD = inst, p, d
			end
		end
	end
	return best, bestPos
end

local function randomTaggedPos(tag: string): Vector3?
	local list = Util.tagged(tag)
	if #list == 0 then
		return nil
	end
	return pivotPos(list[math.random(1, #list)])
end

local function chance(p: number): boolean
	return math.random() < p
end

------------------------------------------------------------------ passive toward real players (Npc.PassiveToPlayers)
-- Studio test hooks (devSpawn Fighter / Chaser / Raider) may still go after the dev who spawned them.
local function devAimed(b: Bot, other: Player): boolean
	return isStudio and b.devTarget == other and (b.dev == "Fighter" or b.dev == "Chaser" or b.dev == "Raider")
end

-- May this bot START something (fight, chase, net, bubble, rob, raid) against `other`?
local function mayEngage(b: Bot, other: Player): boolean
	return Actor.isBot(other) or not Npc.PassiveToPlayers or devAimed(b, other)
		or BotService.canTargetRealPlayer(b.actor, other)
end

-- Is `other` the actor this bot is currently hitting back at? Real players: Npc.RetaliateSeconds after their
-- last hit; bots: the old 6 s window, and only when the bot chose to fight back.
local function retaliating(b: Bot, other: Player): boolean
	if b.hitBy ~= other or not b.fightBack or not other.Parent then
		return false
	end
	local window = if Actor.isBot(other) then 6 else Npc.RetaliateSeconds
	return now() - b.hitAt < window
end

-- Soft mode: fighting a real player we did not pick (retaliation) uses gentler aim, gaps and powers.
local function softVs(b: Bot, foe: Player): boolean
	return Npc.PassiveToPlayers and not Actor.isBot(foe) and not devAimed(b, foe)
end

local function face(b: Bot, at: Vector3)
	local p = b.root.Position
	local d = flat(at - p)
	if d.Magnitude > 0.1 then
		b.root.CFrame = CFrame.lookAt(p, p + d)
	end
end

-- Unit direction to `at` with the bot's aim error (skill, or errDeg when given).
local function aim(b: Bot, at: Vector3, errDeg: number?): Vector3
	local origin = b.root.Position + Vector3.new(0, 1.5, 0)
	local dir = (at - origin)
	if dir.Magnitude < 0.01 then
		return b.root.CFrame.LookVector
	end
	local err = math.rad(errDeg or b.skill.aimErrorDeg)
	local cf = CFrame.lookAt(origin, origin + dir) * CFrame.Angles((math.random() * 2 - 1) * err * 0.5, (math.random() * 2 - 1) * err, 0)
	return cf.LookVector.Unit
end

local function losClear(from: Vector3, to: Vector3): boolean
	local exclude = Util.characters()
	table.insert(exclude, PickupService.runtimeFolder())
	return Util.losClear(from, to, exclude)
end

local function runtimeFolder(): Folder
	local f = workspace:FindFirstChild(Npc.RuntimeFolder)
	if f and f:IsA("Folder") then
		return f :: Folder
	end
	local nf = Instance.new("Folder")
	nf.Name = Npc.RuntimeFolder
	nf.Parent = workspace
	return nf
end

------------------------------------------------------------------ navigation
local function cellKey(v: Vector3): string
	local c = Npc.PathCacheCell
	return math.floor(v.X / c) .. "," .. math.floor(v.Z / c)
end

local function takePathToken(): boolean
	local t = os.clock()
	pathTokens = math.min(Npc.MaxPathComputesPerSec, pathTokens + (t - pathTokenT) * Npc.MaxPathComputesPerSec)
	pathTokenT = t
	if pathTokens >= 1 then
		pathTokens -= 1
		return true
	end
	return false
end

local function nearestIndex(wps: { PathWaypoint }, from: Vector3): number
	local best, bestD = 1, math.huge
	for i, wp in wps do
		local d = (wp.Position - from).Magnitude
		if d < bestD then
			best, bestD = i, d
		end
	end
	return math.min(best + 1, #wps)
end

local function requestPath(b: Bot, goal: Vector3)
	local nav = b.nav
	nav.pathAt = os.clock()
	local key = cellKey(b.root.Position) .. ">" .. cellKey(goal)
	local cached = pathCache[key]
	if cached and os.clock() - cached.t < Npc.PathCacheTTL then
		nav.wps = cached.wps
		nav.idx = nearestIndex(cached.wps, b.root.Position)
		return
	end
	if nav.pending or not takePathToken() then
		return   -- budget spent: keep walking straight / on the old path
	end
	nav.pending = true
	pathCount += 1
	local start = b.root.Position
	task.spawn(function()
		local ok = pcall(function()
			b.path:ComputeAsync(start, goal)
		end)
		nav.pending = false
		if nav.goal ~= goal then
			return
		end
		if ok and b.path.Status == Enum.PathStatus.Success then
			local wps = b.path:GetWaypoints()
			pathCache[key] = { wps = wps, t = os.clock() }
			nav.wps = wps
			nav.idx = math.min(2, #wps)
		else
			nav.wps = nil   -- straight-line fallback
		end
	end)
end

local function stop(b: Bot)
	b.nav.goal = nil
	b.nav.wps = nil
	b.nav.trail = nil
	b.hum:MoveTo(b.root.Position)
end

------------------------------------------------------------------ trail graph (long trips, The Hollow)
-- Parts tagged Npc.TrailTag with NodeId + Links ("3,7,12"). Built lazily, rebuilt when the tagged count changes.
-- Links are made symmetric. Routes (A*) are cached per startNode>goalNode until the next rebuild.
type TrailNode = { id: number, pos: Vector3, links: { number } }
local trailNodes: { [number]: TrailNode } = {}
local trailList: { TrailNode } = {}
local trailCount = -1
local trailRoutes: { [string]: { Vector3 } | false } = {}

local function trailGraph(): { TrailNode }
	local tagged = Util.tagged(Npc.TrailTag)
	if #tagged == trailCount then
		return trailList
	end
	trailCount = #tagged
	trailNodes, trailList, trailRoutes = {}, {}, {}
	for _, inst in tagged do
		local id = inst:GetAttribute("NodeId")
		local pos = pivotPos(inst)
		if type(id) == "number" and pos and not trailNodes[id] then
			local node: TrailNode = { id = id, pos = pos, links = {} }
			trailNodes[id] = node
			table.insert(trailList, node)
		end
	end
	for _, inst in tagged do
		local id = inst:GetAttribute("NodeId")
		local node = if type(id) == "number" then trailNodes[id] else nil
		local links = inst:GetAttribute("Links")
		if node and type(links) == "string" then
			for _, s in string.split(links, ",") do
				local oid = tonumber(string.match(s, "%-?[%d%.]+"))
				local other = if oid then trailNodes[oid] else nil
				if other and other ~= node then
					if not table.find(node.links, other.id) then
						table.insert(node.links, other.id)
					end
					if not table.find(other.links, node.id) then
						table.insert(other.links, node.id)
					end
				end
			end
		end
	end
	return trailList
end

local function nearestTrailNode(from: Vector3): TrailNode?
	local best: TrailNode? = nil
	local bestD = math.huge
	for _, node in trailGraph() do
		local d = flat(node.pos - from).Magnitude
		if d < bestD then
			best, bestD = node, d
		end
	end
	return best
end

-- A* over the trail graph (~200-400 nodes: a linear open-list scan is plenty). Node positions start -> goal, or nil.
local function trailRoute(startId: number, goalId: number): { Vector3 }?
	local key = startId .. ">" .. goalId
	local cached = trailRoutes[key]
	if cached ~= nil then
		return if cached then cached else nil
	end
	local goalPos = trailNodes[goalId].pos
	local open: { number } = { startId }
	local inOpen: { [number]: boolean } = { [startId] = true }
	local closed: { [number]: boolean } = {}
	local came: { [number]: number } = {}
	local g: { [number]: number } = { [startId] = 0 }
	local f: { [number]: number } = { [startId] = (trailNodes[startId].pos - goalPos).Magnitude }
	local route: { Vector3 }? = nil
	while #open > 0 do
		local bi, cur = 1, open[1]
		for i = 2, #open do
			if f[open[i]] < f[cur] then
				bi, cur = i, open[i]
			end
		end
		if cur == goalId then
			local rev: { Vector3 } = {}
			local id: number? = cur
			while id do
				table.insert(rev, trailNodes[id].pos)
				id = came[id]
			end
			local out: { Vector3 } = {}
			for i = #rev, 1, -1 do
				table.insert(out, rev[i])
			end
			route = out
			break
		end
		open[bi] = open[#open]
		open[#open] = nil
		inOpen[cur] = nil
		closed[cur] = true
		local node = trailNodes[cur]
		for _, nid in node.links do
			local nb = trailNodes[nid]
			if nb and not closed[nid] then
				local ng = g[cur] + (nb.pos - node.pos).Magnitude
				if ng < (g[nid] or math.huge) then
					came[nid], g[nid] = cur, ng
					f[nid] = ng + (nb.pos - goalPos).Magnitude
					if not inOpen[nid] then
						inOpen[nid] = true
						table.insert(open, nid)
					end
				end
			end
		end
	end
	trailRoutes[key] = route or false
	return route
end

-- Shared stuck check. Returns (moved, stuck): stuck = no progress for Npc.StuckTime (the bot hops).
local function stuckHop(b: Bot, p: Vector3): (boolean, boolean)
	local nav = b.nav
	if (p - nav.lastPos).Magnitude > 1 then
		nav.lastPos = p
		nav.lastMoveT = os.clock()
		return true, false
	end
	if os.clock() - nav.lastMoveT > Npc.StuckTime and b.hum.WalkSpeed > 1 then
		b.hum.Jump = true
		nav.lastMoveT = os.clock()
		return false, true
	end
	return false, false
end

-- Next trail node to walk to for a long trip to `goal`, or nil (no graph / no useful route / route done / fallback).
local function trailTarget(b: Bot, goal: Vector3, dist: number): Vector3?
	local nav = b.nav
	if nav.trail and (not nav.trailGoal or ((nav.trailGoal :: Vector3) - goal).Magnitude > 6) then
		nav.trail = nil   -- new goal: plan again
	end
	if not nav.trail then
		if dist <= Npc.TrailNavMin or os.clock() < nav.trailOffUntil then
			return nil
		end
		local p = b.root.Position
		local s, e = nearestTrailNode(p), nearestTrailNode(goal)
		local route = if s and e and s ~= e and flat(e.pos - goal).Magnitude < dist * 0.5 then trailRoute(s.id, e.id) else nil
		if not route then
			nav.trailOffUntil = os.clock() + Npc.TrailFallbackTime   -- don't re-plan every tick
			return nil
		end
		nav.trail, nav.trailIdx, nav.trailGoal, nav.trailStuck = route, 1, goal, 0
		nav.goal, nav.wps = goal, nil
	end
	local route = nav.trail :: { Vector3 }
	local p = b.root.Position
	-- Advance on reach, or when the next node is already closer (joined mid-trail / overshoot near the node;
	-- not from far away, so hairpins around cliffs are not cut).
	while nav.trailIdx <= #route do
		local dCur = flat(route[nav.trailIdx] - p).Magnitude
		local skip = dCur < Npc.TrailNodeReach
			or (nav.trailIdx < #route and (nav.trailIdx == 1 or dCur < Npc.TrailNodeReach * 3)
				and flat(route[nav.trailIdx + 1] - p).Magnitude < dCur)
		if not skip then
			break
		end
		nav.trailIdx += 1
	end
	if nav.trailIdx > #route then
		nav.trail = nil   -- end of the trail: PathfindingService does the last stretch (fresh path, from here)
		nav.trailOffUntil = os.clock() + Npc.TrailFallbackTime
		nav.wps, nav.pathAt = nil, 0
		return nil
	end
	return route[nav.trailIdx]
end

-- Walk toward goal (call every tick). Returns the remaining flat distance.
local function navTo(b: Bot, goal: Vector3): number
	local nav = b.nav
	local p = b.root.Position
	local dist = flat(goal - p).Magnitude
	if dist < 2 then
		b.hum:MoveTo(p)
		return dist
	end
	-- Close and in plain view: walk straight (no path detours around a block during a chase).
	if dist < 20 and math.abs(goal.Y - p.Y) < 6 and losClear(p + Vector3.new(0, 1, 0), goal + Vector3.new(0, 1, 0)) then
		b.hum:MoveTo(goal)
		return dist
	end
	-- Long trip: follow the trail graph node by node (stuck: hop; repeated: PathfindingService for a while).
	local node = trailTarget(b, goal, dist)
	if node then
		b.hum:MoveTo(node)
		local moved, stuck = stuckHop(b, p)
		if moved then
			nav.trailStuck = 0
		elseif stuck then
			nav.trailStuck += 1
			if nav.trailStuck >= Npc.TrailStuckLimit then
				nav.trail = nil   -- blocked between nodes: PathfindingService for a while, then re-route from here
				nav.trailOffUntil = os.clock() + Npc.TrailFallbackTime
				nav.wps = nil
				requestPath(b, goal)
			end
		end
		return dist
	end
	if not nav.goal or (nav.goal - goal).Magnitude > 6 then
		nav.goal = goal
		nav.wps = nil
		requestPath(b, goal)
	elseif os.clock() - nav.pathAt > Npc.RepathInterval and (nav.wps == nil or (nav.goal - goal).Magnitude > 2) then
		nav.goal = goal
		requestPath(b, goal)
	end
	local target = goal
	local wps = nav.wps
	if wps and nav.idx <= #wps then
		local wp = wps[nav.idx]
		if flat(wp.Position - p).Magnitude < Npc.WaypointReach then
			nav.idx += 1
			if nav.idx <= #wps then
				wp = wps[nav.idx]
			end
		end
		if nav.idx <= #wps then
			target = wp.Position
			if wp.Action == Enum.PathWaypointAction.Jump then
				b.hum.Jump = true
			end
		end
	end
	b.hum:MoveTo(target)
	-- Stuck: hop and recompute.
	local _, stuck = stuckHop(b, p)
	if stuck then
		nav.wps = nil
		pathCache[cellKey(p) .. ">" .. cellKey(goal)] = nil
		requestPath(b, goal)
	end
	return dist
end

------------------------------------------------------------------ rewards (players beating bots)
local function reward(player: Player, crumbs: number, pawXp: number, code: string)
	if Actor.isBot(player) then
		return
	end
	local p = DataService.get(player)
	if not p then
		return
	end
	local t = now()
	local log = rewardLog[player] or {}
	local kept: { number } = {}
	for _, x in log do
		if t - x < 60 then
			table.insert(kept, x)
		end
	end
	table.insert(kept, t)
	rewardLog[player] = kept
	local over = #kept - Npc.Rewards.FullPerMinute
	local factor = if over <= 0 then 1 else math.max(Npc.Rewards.MinFactor, 0.5 ^ over)
	local c = math.floor(crumbs * factor)
	local xp = math.floor(pawXp * factor)
	if c > 0 then
		EconomyService.addBanked(player, c, "Reward", c)   -- unboosted value is what leaderboards record
	end
	if xp > 0 then
		p.permanent.pawXp += xp
		DataService.markChanged(player, { "permanent", "pawXp" })
	end
	Util.toast(player, code, { crumbs = c, xp = xp })
	TelemetryService.log("BotReward", { userId = player.UserId, code = code, crumbs = c, xp = xp })
end

------------------------------------------------------------------ difficulty
local function realLevels(): (number, number, number)
	local den, pow, n = 0, 0, 0
	for _, plr in Players:GetPlayers() do
		local p = DataService.get(plr)
		if p then
			den += p.season.den.denLevel
			pow += Util.numAttr(plr, "PowerLevel", 1)
			n += 1
		end
	end
	if n == 0 then
		return 0, 1, 0
	end
	return den / n, pow / n, n
end

local TIERS = { "Easy", "Normal", "Hard" }
local function pickTier(): string
	local den, pow = realLevels()
	local score = den + (pow - 1) * 0.5
	local main = if score >= Npc.TierThresholds.Hard then 3 elseif score >= Npc.TierThresholds.Normal then 2 else 1
	local r = math.random()
	local i = if r < 0.6 then main elseif r < 0.8 then main - 1 else main + 1
	return TIERS[math.clamp(i, 1, 3)]
end

local function newName(): string
	for _ = 1, 30 do
		local n = Npc.NameFirst[math.random(1, #Npc.NameFirst)] .. " " .. Npc.NameSecond[math.random(1, #Npc.NameSecond)]
		if not usedNames[n] then
			usedNames[n] = true
			return n
		end
	end
	local n = "Critter " .. (-nextUserId)
	usedNames[n] = true
	return n
end

------------------------------------------------------------------ model
local function weldPart(parent: BasePart, size: Vector3, offset: CFrame, color: Color3, name: string, shape: Enum.PartType?): BasePart
	local part = Instance.new("Part")
	part.Name = name
	part.Size = size
	part.Shape = shape or Enum.PartType.Block
	part.Color = color
	part.Material = Enum.Material.SmoothPlastic
	part.CanCollide, part.CanQuery, part.CanTouch, part.Massless = false, false, false, true
	part.CFrame = parent.CFrame * offset
	local weld = Instance.new("WeldConstraint")
	weld.Part0, weld.Part1 = parent, part
	weld.Parent = part
	part.Parent = parent.Parent
	return part
end

local function buildPlaceholder(name: string, species: string, userId: number): Model?
	local colors = SPECIES_COLORS[species] or SPECIES_COLORS.Raccoon
	local desc = Instance.new("HumanoidDescription")
	desc.HeadColor = colors[1]
	desc.TorsoColor = colors[1]
	desc.LeftArmColor, desc.RightArmColor = colors[1], colors[1]
	desc.LeftLegColor, desc.RightLegColor = colors[2], colors[2]
	local ok, result = pcall(function(): Model
		return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
	end)
	if not ok or not result then
		warn("[BotService] could not build a bot rig: " .. tostring(result))
		return nil
	end
	local model = result :: Model
	model.Name = name
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model:SetAttribute("IsBot", true)
	model:SetAttribute("BotUserId", userId)
	model:SetAttribute("BotName", name)
	local hum = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	hum.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	hum.BreakJointsOnDeath = false
	hum:SetStateEnabled(Enum.HumanoidStateType.Dead, false)
	local head = model:FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		-- Placeholder "cute critter" bits (owner replaces with real critter rigs later): ears, snout, bandana, hat.
		for _, sx in { -1, 1 } do
			weldPart(head, Vector3.new(0.45, 0.6, 0.2), CFrame.new(sx * 0.42, 0.62, 0) * CFrame.Angles(0, 0, sx * -0.3), colors[2], "Ear")
		end
		weldPart(head, Vector3.new(0.4, 0.3, 0.35), CFrame.new(0, -0.1, -0.62), colors[2], "Snout")
		local bandana = weldPart(head, Vector3.new(1.3, 0.35, 1.25), CFrame.new(0, -0.3, -0.02), Color3.fromRGB(255, 140, 40), "Bandana")
		bandana.Transparency = 1
		local hat = weldPart(head, Vector3.new(1.6, 0.25, 1.6), CFrame.new(0, 0.62, 0), Color3.fromRGB(70, 130, 70), "RangerHat", Enum.PartType.Cylinder)
		hat.CFrame = head.CFrame * CFrame.new(0, 0.62, 0) * CFrame.Angles(0, 0, math.rad(90))
		hat.Transparency = 1
	end
	local lower = model:FindFirstChild("LowerTorso")
	if lower and lower:IsA("BasePart") then
		weldPart(lower, Vector3.new(0.35, 0.35, 1.3), CFrame.new(0, 0, 0.8) * CFrame.Angles(0.5, 0, 0), colors[2], "Tail")
	end
	return model
end

-- Bots use the same Blender critters as players (all outfits kept, so a team switch is instant); placeholder rig
-- until the species template is imported.
local function buildModel(name: string, species: string, userId: number): Model?
	local model = CritterRig.build(species, "Civilian", name, true)
	if not model then
		return buildPlaceholder(name, species, userId)
	end
	local m = model :: Model
	m:SetAttribute("IsBot", true)
	m:SetAttribute("BotUserId", userId)
	m:SetAttribute("BotName", name)
	local hum = m:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	hum.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	hum.BreakJointsOnDeath = false
	hum:SetStateEnabled(Enum.HumanoidStateType.Dead, false)
	return m
end

local function updateLook(b: Bot)
	local team = Util.team(b.actor)
	b.model:SetAttribute("Team", team)
	if CritterAnim.isCritter(b.model) then
		CritterRig.setOutfit(b.model, (Critters.RoleForTeam :: any)[team] or "Civilian")
		return
	end
	local bandana = b.model:FindFirstChild("Bandana", true)
	local hat = b.model:FindFirstChild("RangerHat", true)
	if bandana and bandana:IsA("BasePart") then
		bandana.Transparency = if team == "Bandit" then 0 else 1
	end
	if hat and hat:IsA("BasePart") then
		hat.Transparency = if team == "Ranger" then 0 else 1
	end
end

local function animate(b: Bot)
	local state = stateOf(b.actor)
	if state ~= b.lastState then
		b.lastState = state
		b.hum.Sit = state == "KO"   -- dizzy stars: sit down
		b.model:SetAttribute("CritterState", state)
	end
	local speed = flat(b.root.AssemblyLinearVelocity).Magnitude
	local a = b.anim
	if not a then
		return
	end
	if CritterAnim.isCritter(b.model) then
		-- KO: fall + dizzy loop (sit stays off for critters), get up when it ends.
		if state == "KO" then
			if not a:isPlaying("ko_loop") and not a:isPlaying("ko") then
				local t = a:play("ko", 0.1, false)
				a:play("face_dizzy", 0.1, true)
				if t then
					t.Stopped:Once(function()
						if b.lastState == "KO" then
							a:play("ko_loop", 0.1, true)
						end
					end)
				end
			end
			return
		elseif a:isPlaying("ko") or a:isPlaying("ko_loop") then
			a:stop("ko", 0.1)
			a:stop("ko_loop", 0.1)
			a:stop("face_dizzy", 0.2)
			a:play("get_up", 0.1, false)
		end
		b.hum.Sit = false
	end
	local fill = Util.numAttr(b.actor, "CarryWeight", 0) / math.max(PickupService.capacityOf(b.actor), 1)
	local st = b.hum:GetState()
	local clip = CritterAnim.pickLoco(speed, fill, st == Enum.HumanoidStateType.Swimming,
		st == Enum.HumanoidStateType.Freefall)
	a:setLoco(clip, speed)
end

------------------------------------------------------------------ spawn / despawn
local function botCount(dev: boolean?): number
	local n = 0
	for _, b in bots do
		if dev == nil or (b.dev ~= nil) == dev then
			n += 1
		end
	end
	return n
end

local function teamCount(team: string): number
	local n = 0
	for _, a in Actor.all() do
		if Util.team(a) == team then
			n += 1
		end
	end
	return n
end

local function chooseRole(): string
	local total = #Actor.all() + 1
	local rangerCap = math.max(1, math.floor(Constants.RANGER_CAP_FRACTION * total))
	local rangers = teamCount("Ranger")
	for _, b in bots do
		if b.wantRole == "Ranger" and Util.team(b.actor) ~= "Ranger" then
			rangers += 1
		end
	end
	if rangers < rangerCap and chance(Npc.RangerShare * 2) then
		return "Ranger"
	end
	if chance(Npc.CivilianShare) then
		return "Civilian"
	end
	return "Bandit"
end

local function spawnBot(role: string?, dev: string?, devTarget: Player?): Bot?
	if not Npc.Enabled or #bots >= Npc.MaxBots then
		return nil
	end
	local name = newName()
	local userId = nextUserId
	nextUserId -= 1
	local tier = pickTier()
	local species = Cosmetics.Species[math.random(1, #Cosmetics.Species)]
	local model = buildModel(name, species, userId)
	if not model then
		usedNames[name] = nil
		return nil
	end
	local hum = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
	local spawnAt = randomTaggedPos("RespawnPoint") or randomTaggedPos("TunnelArrival") or Vector3.new(112, 0, -180)
	model:PivotTo(CFrame.new(spawnAt + Vector3.new(math.random(-4, 4), 4, math.random(-4, 4))))
	model.Parent = runtimeFolder()
	pcall(function()
		root:SetNetworkOwner(nil)
	end)

	local actor = Actor.newBot(name, userId)
	Actor.setCharacter(actor, model)
	actor:SetAttribute("BotTier", tier)

	-- Profile: experienced critter scaled to the real players' level (in-memory only).
	local avgDen = realLevels()
	local denLevel = math.clamp(math.floor(avgDen + 0.5) + (Npc.TierDenOffset :: any)[tier], 0, 6)
	local p = DataService.newProfile()
	p.permanent.species = species
	p.permanent.denUnlocked = true
	p.permanent.firstHaulPaid = true
	p.permanent.tutorialDone = true
	p.permanent.cityVisits = Constants.NEWBIE_VISITS + 5
	p.season.den.denLevel = denLevel
	p.season.den.bagLevel = math.clamp(denLevel - 1 + math.random(0, 1), 0, 6)
	p.season.looseCrumbs = 100 + Npc.StartLooseCrumbsPerDenLevel * denLevel
	p.season.tools.nibblePicks = Npc.StartNibblePicks
	if chance((Npc.GadgetChance :: any)[tier] or 0) then
		local kinds = { "GumballSlingshot", "FoamBonkBat", "WaterBalloonBag", "JellyBlobLauncher" }
		local g: any = { type = kinds[math.random(1, #kinds)], rarity = if tier == "Hard" then "Rare" else "Common", gid = "bot_g1" }
		p.season.gadgets.items = { g }
		p.season.gadgets.equipped = "bot_g1"
	end
	DataService.recomputeBanked(nil, p)

	local path = PathfindingService:CreatePath({ AgentRadius = 2, AgentHeight = 5, AgentCanJump = true, WaypointSpacing = 6 })
	local b: Bot = {
		actor = actor, name = name, tier = tier, skill = Npc.Skills[tier], wantRole = role or chooseRole(),
		dev = dev, devTarget = devTarget,
		model = model, hum = hum, root = root, path = path,
		nav = { goal = nil, wps = nil, idx = 1, pathAt = 0, pending = false, lastPos = root.Position, lastMoveT = os.clock(),
			trail = nil, trailIdx = 1, trailGoal = nil, trailStuck = 0, trailOffUntil = 0 },
		mode = "Start", modeT = now(), waitUntil = 0,
		zoneId = nil, pickup = nil, grabPhase = 0, grabAt = 0,
		target = nil, seenSince = 0, lastSeenPos = nil, lastSeenT = 0, searchUntil = 0, whistled = false, chaseCarrying = false,
		losT = 0, radarT = 0,
		attackReadyAt = 0, boltChargeAt = 0, boltReadyAt = 0, dashReadyAt = 0, gadgetReadyAt = 0,
		hitBy = nil, hitAt = 0, fightBack = false, robChecked = {},
		civUntil = 0, enlistAt = 0,
		hollowPlan = nil, upgrades = 0, raidPlot = 0, raidStep = 0, travelAsked = false,
		fleeGoal = nil, wanderGoal = nil, wanderLegs = 0,
		devGoal = nil, devGoalT = 0, devArrivedT = 0,
		spawnedAt = now(), walk = nil, idle = nil, lastState = "",
	}
	if b.wantRole == "Civilian" then
		b.civUntil = now() + Npc.CivilianMinTime + math.random() * (Npc.CivilianMaxTime - Npc.CivilianMinTime)
	end
	b.anim = CritterAnim.new(model)   -- critter clips, or Roblox default walk/idle on placeholder rigs
	table.insert(bots, b)
	byActor[actor] = b
	DataService.addBot(actor, p)   -- ProfileLoaded: team, health, heat, carry, den plot ...
	actor:GetAttributeChangedSignal("Team"):Connect(function()
		updateLook(b)
	end)
	updateLook(b)
	if dev == "Chaser" then
		RoleService.requestOnArrival(actor)   -- Studio dev bot: skip the walk to HQ (cap + queue still apply)
	end
	TelemetryService.log("BotSpawn", { userId = userId, tier = tier, role = b.wantRole, dev = dev or "" })
	return b
end

local function despawn(b: Bot)
	local i = table.find(bots, b)
	if i then
		table.remove(bots, i)
	end
	byActor[b.actor] = nil
	for inst, owner in claimed do
		if owner == b then
			claimed[inst] = nil
		end
	end
	if PickupService.isCarrying(b.actor) then
		PickupService.dropAll(b.actor, b.root.Position)
	end
	DataService.removeBot(b.actor)
	RemoteGuard.forget(b.actor)
	usedNames[b.name] = nil
	Actor.removeBot(b.actor)
	b.model:Destroy()
end

------------------------------------------------------------------ perception
local function visible(b: Bot, other: Player, useCone: boolean): boolean
	local r = Util.getRoot(other)
	if not r then
		return false
	end
	local st = stateOf(other)
	if st == "KO" or st == "InPen" or st == "Traveling" then
		return false
	end
	if st == "Hidden" and Util.numAttr(other, "RevealedUntil", 0) <= now() then
		return false   -- hiding in a bin / bush: unseen unless a Whistle revealed them
	end
	local d = r.Position - b.root.Position
	local dist = d.Magnitude
	if dist > Npc.SightRange then
		return false
	end
	if useCone and dist > Npc.HearRange then
		local look = flat(b.root.CFrame.LookVector)
		local fd = flat(d)
		if fd.Magnitude > 0.1 and look.Magnitude > 0.1
			and look.Unit:Dot(fd.Unit) < math.cos(math.rad(Npc.SightConeDeg / 2)) then
			return false
		end
	end
	return losClear(b.root.Position + Vector3.new(0, 1.5, 0), r.Position + Vector3.new(0, 1, 0))
end

local function dist(b: Bot, other: Player): number
	local r = Util.getRoot(other)
	return if r then (r.Position - b.root.Position).Magnitude else math.huge
end

------------------------------------------------------------------ combat (powers + gadget, via RequestAttack)
local function equippedGadget(b: Bot): Gadgets.GadgetDef?
	local p = DataService.get(b.actor)
	if not p then
		return nil
	end
	for _, g in p.season.gadgets.items do
		if g.gid == p.season.gadgets.equipped then
			return Gadgets.Types[g.type]
		end
	end
	return nil
end

-- Moves toward and attacks foe with the 3 powers / gadget. False when the foe can't be hit (zone, team, state).
local function fight(b: Bot, foe: Player): boolean
	local fr = Util.getRoot(foe)
	if not fr then
		return false
	end
	local t = now()
	local d = (fr.Position - b.root.Position).Magnitude
	local err = CombatService.hitError(b.actor, foe)
	if err ~= nil and err ~= "Unavailable" then
		return false
	end
	if d > 5 then
		navTo(b, fr.Position)
	else
		b.hum:MoveTo(b.root.Position)
	end
	if t < b.attackReadyAt then
		return true
	end
	-- Hitting back at a real player: Paw Swipe + wide-aim Energy Bolt only, slower (Npc.Retaliate*).
	local soft = softVs(b, foe)
	local gap = if soft then Npc.RetaliateAttackGap else b.skill.attackGap
	local errDeg: number? = if soft then Npc.RetaliateAimErrorDeg else nil
	local gadget = if soft then nil else equippedGadget(b)
	if d <= Constants.GRAB_RANGE + 1.5 then
		face(b, fr.Position)
		if gadget and gadget.shape == "Melee" and t >= b.gadgetReadyAt then
			act(b, "RequestAttack", { power = "Gadget", direction = aim(b, fr.Position), target = foe })
			b.gadgetReadyAt = t + gadget.cooldown
		else
			act(b, "RequestAttack", { power = "PawSwipe", direction = b.root.CFrame.LookVector, target = foe })
		end
		b.attackReadyAt = t + 0.6 + gap
	elseif not soft and d <= 14 and t >= b.dashReadyAt and chance(b.skill.decision) then
		face(b, fr.Position)
		act(b, "RequestAttack", { power = "ChargeDash", direction = b.root.CFrame.LookVector })
		b.dashReadyAt = t + 8.2
		b.attackReadyAt = t + 0.5
	elseif gadget and gadget.shape ~= "Melee" and gadget.shape ~= "Shield" and d <= gadget.range * 0.9 and t >= b.gadgetReadyAt then
		face(b, fr.Position)
		act(b, "RequestAttack", { power = "Gadget", direction = aim(b, fr.Position + fr.AssemblyLinearVelocity * 0.25) })
		b.gadgetReadyAt = t + gadget.cooldown + 0.1
		b.attackReadyAt = t + 0.4 + b.skill.attackGap
	elseif d <= 45 and t >= b.boltReadyAt then
		if b.boltChargeAt == 0 then
			act(b, "RequestAttack", { power = "EnergyBolt", direction = aim(b, fr.Position, errDeg), phase = "Tap" })
			b.boltChargeAt = t
		elseif t - b.boltChargeAt >= 0.45 then
			face(b, fr.Position)
			local lead = if soft then Vector3.zero else fr.AssemblyLinearVelocity * 0.3   -- soft: no leading the shot
			act(b, "RequestAttack", { power = "EnergyBolt", direction = aim(b, fr.Position + lead, errDeg), phase = "Release" })
			b.boltChargeAt = 0
			b.boltReadyAt = t + 3.05
			b.attackReadyAt = t + 0.3 + gap
		end
	end
	return true
end

------------------------------------------------------------------ Bandit brain
local function capacity(b: Bot): number
	return PickupService.capacityOf(b.actor)
end

local function carrying(b: Bot): boolean
	return CritterService.carryingAnything(b.actor)
end

local function zoneOpenFor(b: Bot, zoneId: string): boolean
	local def = Zones[zoneId]
	local p = DataService.get(b.actor)
	return def ~= nil and p ~= nil and ZoneService.getState(zoneId) == "Open" and p.season.den.denLevel >= def.unlockDenLevel
end

local function pickZone(b: Bot): string?
	local options: { string } = {}
	local best: string? = nil
	local bestTier = -1
	for id, def in Zones do
		if zoneOpenFor(b, id) then
			table.insert(options, id)
			if def.tier > bestTier then
				best, bestTier = id, def.tier
			end
		end
	end
	if #options == 0 then
		return nil
	end
	if best and chance(b.skill.decision) then
		return best
	end
	return options[math.random(1, #options)]
end

local GRAB_KINDS = { Snack = true, CrumbPouch = true }   -- ingredients/keys/crates: left for players (MVP bots)

local function choosePickup(b: Bot): Instance?
	local myId = b.actor.UserId
	local cap = capacity(b)
	local weight = Util.numAttr(b.actor, "CarryWeight", 0)
	local p = DataService.get(b.actor)
	local denLevel = if p then p.season.den.denLevel else 0
	local best: Instance? = nil
	local bestD = 160
	for _, m in Util.tagged("Pickup") do
		if not GRAB_KINDS[Util.strAttr(m, "Kind", "")] or Util.numAttr(m, "CarrierUserId", 0) ~= 0 then
			continue
		end
		local reserved = Util.numAttr(m, "ReservedForUserId", 0)
		if reserved ~= 0 and reserved ~= myId then
			continue
		end
		local owner = claimed[m]
		if owner and owner ~= b and table.find(bots, owner) then
			continue
		end
		if weight + Util.numAttr(m, "Weight", 1) > cap then
			continue
		end
		local pos = pivotPos(m)
		if not pos or not Util.isCity(pos) or Util.inNoCombat(pos) then
			continue
		end
		if Util.boolAttr(m, "IsDropped", false) then
			-- Real players' drops (or unknown droppers) are left alone for Npc.DropGraceSeconds.
			-- Drop time = DespawnAt - DROPPED_LIFETIME (PickupService); dropper = the pickup's last grabber.
			local who = grabbedBy[Util.strAttr(m, "Uid", "")]
			local droppedAt = Util.numAttr(m, "DespawnAt", 0) - Constants.DROPPED_LIFETIME
			if Npc.PassiveToPlayers and not (who and who.bot) and now() - droppedAt < Npc.DropGraceSeconds then
				continue
			end
		else
			local zid = ZoneService.zoneAt(pos)
			local def = zid and Zones[zid]
			if not zid or not def or ZoneService.getState(zid) ~= "Open" or denLevel < def.unlockDenLevel then
				continue
			end
		end
		local d = (pos - b.root.Position).Magnitude
		if d < bestD then
			best, bestD = m, d
		end
	end
	return best
end

-- Someone worth fighting right now: retaliation (the real player who hit us, or a bot), dev Fighter target, or
-- (bots only) rob a bot carrier / a bot Ranger in our face. Never starts a fight with a real player.
local function chooseFoe(b: Bot): Player?
	local t = now()
	if b.dev == "Fighter" and b.devTarget and b.devTarget.Parent then
		local tt = Util.team(b.devTarget)
		if tt == "Bandit" or tt == "Ranger" then
			return b.devTarget
		end
	end
	local hitBy = b.hitBy
	if hitBy and retaliating(b, hitBy) and dist(b, hitBy) < Npc.RetaliateRange then
		return hitBy
	end
	local hp = CombatService.health(b.actor)
	for _, other in Actor.all() do
		if other == b.actor or not mayEngage(b, other) or dist(b, other) > 28 then
			continue
		end
		local team = Util.team(other)
		local worth = (team == "Bandit" and Util.numAttr(other, "CarryValue", 0) + Util.numAttr(other, "PocketCrumbs", 0) > 0)
			or (team == "Ranger" and dist(b, other) < 10 and hp > 50)
		if not worth then
			continue
		end
		local checked = b.robChecked[other]
		if checked and t < checked then
			continue
		end
		b.robChecked[other] = t + 10
		if chance(b.skill.aggression) and CombatService.hitError(b.actor, other) == nil and visible(b, other, false) then
			return other
		end
	end
	return nil
end

local function nearestRanger(b: Bot, range: number): Player?
	for _, other in Actor.all() do
		if other ~= b.actor and Util.team(other) == "Ranger" and dist(b, other) <= range and visible(b, other, false) then
			return other
		end
	end
	return nil
end

-- A hot (Heat >= Npc.FleeHeat) real player within Npc.FleeRange: the bot steps out of their way.
local function hotPlayerNear(b: Bot): Player?
	if not Npc.PassiveToPlayers then
		return nil
	end
	for _, plr in Players:GetPlayers() do
		if dist(b, plr) <= Npc.FleeRange and HeatService.level(plr) >= Npc.FleeHeat and not devAimed(b, plr) then
			return plr
		end
	end
	return nil
end

local function goSellAndBank(b: Bot)
	b.mode = "Out"
	local pos = b.root.Position
	local snacks = 0
	for _, e in PickupService.carriedEntries(b.actor) do
		if e.item.kind == "Snack" then
			snacks += 1
		end
	end
	if snacks > 0 then
		-- C9: Sell Stations first (they replace the carts for players); old carts if any are still placed.
		local cart, cartPos = nearestTaggedPos("SellStation", pos)
		local venue = "SellStation"
		if not cart then
			cart, cartPos = nearestTaggedPos("SnackSwapCart", pos)
			venue = "SnackSwapCart"
		end
		if cart and cartPos then
			if flat(cartPos - pos).Magnitude <= Constants.SELL_RANGE - 3 then
				b.hum:MoveTo(pos)   -- don't climb the cart
				if now() >= b.waitUntil then
					b.waitUntil = now() + 1
					act(b, "RequestSellSnacks", { venue = venue })
				end
			else
				navTo(b, cartPos)
			end
			return
		end
	end
	local _, tunnelPos = nearestTaggedPos("BurrowTunnel", pos)
	if tunnelPos then
		navTo(b, tunnelPos)   -- TravelService banks on entry, then the bot "slides home"
	end
end

-- Steps away from a hot real player (hotPlayerNear). Carrying: goes to sell / bank instead. True while fleeing.
local function fleeHot(b: Bot): boolean
	local hot = hotPlayerNear(b)
	local hr = hot and Util.getRoot(hot)
	if not hr then
		b.fleeGoal = nil
		return false
	end
	if carrying(b) then
		b.mode = "Fled"
		goSellAndBank(b)
		return true
	end
	local pos = b.root.Position
	local fg = b.fleeGoal
	if not fg or flat(fg - pos).Magnitude < 5 or flat(fg - hr.Position).Magnitude < Npc.FleeRange then
		local away = flat(pos - hr.Position)
		away = if away.Magnitude > 0.1 then away.Unit else Vector3.new(1, 0, 0)
		fg = pos + away * Npc.FleeDistance
		b.fleeGoal = fg
	end
	navTo(b, fg :: Vector3)
	return true
end

local function banditCity(b: Bot)
	local t = now()
	local team = Util.team(b.actor)
	local pos = b.root.Position

	-- 1. Fights (only once the bandana is up: Civilians never attack)
	if team == "Bandit" then
		local foe = chooseFoe(b)
		if foe and fight(b, foe) then
			return
		end
	end

	-- 1b. A hot real player close by: walk away (carrying: head off to sell / bank instead).
	local isCarrying = carrying(b)
	if fleeHot(b) then
		return
	end

	-- 2. A Ranger is on us while carrying: hide (smart) or run for a tunnel.
	if team == "Bandit" and isCarrying then
		local ranger = nearestRanger(b, 30)
		if ranger then
			if b.mode ~= "Fled" and chance(b.skill.decision * 0.6) and not Util.boolAttr(b.actor, "CarryingCrate", false) then
				local spot = nearestTaggedPos("HideSpot", pos, function(inst: Instance): boolean
					return not Util.boolAttr(inst, "Occupied", false)
				end)
				if spot then
					local sp = pivotPos(spot)
					if sp and (sp - pos).Magnitude <= Constants.HIDE_RANGE + 1 then
						act(b, "RequestHide", { spot = spot })
						b.mode = "Fled"
						return
					elseif sp and (sp - pos).Magnitude < 25 then
						navTo(b, sp)
						return
					end
				end
			end
			b.mode = "Fled"
			goSellAndBank(b)
			return
		end
	end

	-- 3. Full / zone closing / fled: sell then bank.
	local fill = Util.numAttr(b.actor, "CarryWeight", 0) / math.max(capacity(b), 1)
	local zoneDone = b.zoneId ~= nil and not zoneOpenFor(b, b.zoneId :: string)
	if isCarrying and (fill >= b.skill.carryFill - 0.01 or zoneDone or b.mode == "Out" or b.mode == "Fled") then
		goSellAndBank(b)
		return
	end

	-- 4. Grab the nearest snack (open, unlocked zone; or a dropped pickup anywhere).
	if b.pickup and (not b.pickup.Parent or Util.numAttr(b.pickup, "CarrierUserId", 0) ~= 0) then
		claimed[b.pickup] = nil
		b.pickup = nil
		b.grabPhase = 0
	end
	if not b.pickup then
		b.pickup = choosePickup(b)
		if b.pickup then
			claimed[b.pickup] = b
		end
	end
	local pk = b.pickup
	if pk then
		local pp = pivotPos(pk)
		if not pp then
			b.pickup = nil
			return
		end
		local d = navTo(b, pp)
		-- Bandana up on the way in (outside no-combat zones), like a player would.
		if team == "Civilian" and (d < 60 or b.dev == "Fighter") and not Util.inNoCombat(pos) and t >= b.waitUntil then
			b.waitUntil = t + 1
			act(b, "RequestToggleBandana", { up = true })
			return
		end
		if team == "Bandit" and (pp - pos).Magnitude <= Constants.GRAB_RANGE + 1 then
			b.hum:MoveTo(pos)
			local hold = if Util.strAttr(pk, "Kind", "") == "Crate" then Constants.CRATE_HOLD else Constants.GRAB_HOLD
			if b.grabPhase == 0 then
				act(b, "RequestGrabPickup", { phase = "Begin", pickup = pk })
				b.grabPhase, b.grabAt = 1, t
			elseif t - b.grabAt >= hold + 0.1 then
				act(b, "RequestGrabPickup", { phase = "Complete", pickup = pk })
				b.grabPhase = 0
				claimed[pk] = nil
				b.pickup = nil
				b.zoneId = ZoneService.zoneAt(pp) or b.zoneId
			end
		end
		return
	end

	-- 5. Nothing to grab: head to an open zone (or wait around a cart spot).
	if isCarrying then
		goSellAndBank(b)
		return
	end
	if not b.zoneId or not zoneOpenFor(b, b.zoneId :: string) then
		b.zoneId = pickZone(b)
	end
	local zid = b.zoneId
	local zm = zid and ZoneService.modelFor(zid)
	local zp = zm and pivotPos(zm)
	if zp then
		navTo(b, zp)
	else
		local spot = randomTaggedPos("CartSpot")
		if spot and (not b.nav.goal or flat((b.nav.goal :: Vector3) - pos).Magnitude < 4) then
			navTo(b, spot)
		elseif b.nav.goal then
			navTo(b, b.nav.goal :: Vector3)
		end
	end
end

------------------------------------------------------------------ Hollow brain (den upgrades, raids, trolley back)
local function tryUpgrade(b: Bot): boolean
	local p = DataService.get(b.actor)
	if not p or b.upgrades >= 2 then
		return false
	end
	local den = p.season.den
	local kind = if den.bagLevel < den.denLevel then "Bag" else "Den"
	local level = if kind == "Bag" then den.bagLevel else den.denLevel
	if level >= Formulas.maxLevel(kind) then
		return false
	end
	if p.season.crumbs < Formulas.upgradeCost(kind, level + 1) then
		return false
	end
	local res = act(b, "RequestUpgrade", { kind = kind })
	b.upgrades += 1
	return type(res) == "table" and res.ok == true
end

local function pickRaidPlot(b: Bot): number
	local best, bestScore = 0, -1
	for _, plot in Util.tagged("DenPlot") do
		local idx = Util.numAttr(plot, "PlotIndex", 0)
		local owner = DenService.ownerOf(idx)
		-- Bots raid only other bots' dens; a real player's den only for the Studio dev Raider aimed at that player.
		if idx == 0 or not owner or owner == b.actor or not mayEngage(b, owner) or RaidService.raidError(b.actor, idx) ~= nil then
			continue
		end
		local score = math.random() + (if owner == b.devTarget then 10 else 0)
		if score > bestScore then
			best, bestScore = idx, score
		end
	end
	return best
end

local function raidTargetOf(idx: number): (Instance?, string)
	for _, slot in Util.tagged("ShelfSlot") do
		if Util.numAttr(slot, "PlotIndex", 0) == idx and Util.strAttr(slot, "SnackId", "") ~= ""
			and not Util.boolAttr(slot, "IsSafeShelf", false) then
			return slot, "Shelf"
		end
	end
	for _, pile in Util.tagged("LoosePile") do
		if Util.numAttr(pile, "PlotIndex", 0) == idx then
			return pile, "LoosePile"
		end
	end
	return nil, ""
end

local function leaveHollow(b: Bot): boolean   -- false: no Critter TrolleyPad on this map
	local pad, padPos = nearestTaggedPos("TrolleyPad", b.root.Position, function(inst: Instance): boolean
		return Util.strAttr(inst, "Mode", "Critter") == "Critter"
	end)
	if not pad or not padPos then
		return false
	end
	if navTo(b, padPos) <= Constants.TROLLEY_PAD_RANGE - 3 then
		b.hum:MoveTo(b.root.Position)
		if not b.travelAsked then
			b.travelAsked = true
			act(b, "RequestTravel", { route = "Trolley" })
			b.waitUntil = now() + Constants.BOARDING + 3
		elseif now() > b.waitUntil then
			b.travelAsked = false   -- boarding failed: ask again
		end
	end
	return true
end

-- Next stroll stop in the Hollow: a den gate (trail dead end) or, sometimes, the hub node. No trails: a den plot.
local function wanderGoal(b: Bot): Vector3?
	local nodes = trailGraph()
	if #nodes == 0 then
		local plots = Util.tagged("DenPlot")
		return if #plots > 0 then pivotPos(plots[math.random(1, #plots)]) else nil
	end
	if chance(0.3) then
		local hub = nearestTrailNode(Npc.HollowHubPos)
		if hub and flat(hub.pos - b.root.Position).Magnitude > 40 then
			return hub.pos
		end
	end
	local ends: { TrailNode } = {}
	for _, n in nodes do
		if #n.links == 1 then
			table.insert(ends, n)
		end
	end
	local pool = if #ends > 0 then ends else nodes
	for _ = 1, 4 do
		local pick = pool[math.random(1, #pool)].pos
		if flat(pick - b.root.Position).Magnitude > 40 then
			return pick
		end
	end
	return nil
end

-- Stroll den <-> hub along the trails (long trips use the trail graph via navTo), idle pause at each stop.
local function hollowWander(b: Bot)
	local t = now()
	if t < b.waitUntil then
		b.hum:MoveTo(b.root.Position)   -- idle anim plays while standing
		return
	end
	if b.wanderLegs <= 0 then
		b.hollowPlan = "Leave"
		return
	end
	local g = b.wanderGoal or wanderGoal(b)
	if not g then
		b.wanderLegs = 0
		return
	end
	b.wanderGoal = g
	if navTo(b, g) < 6 then
		b.wanderGoal = nil
		b.wanderLegs -= 1
		b.waitUntil = t + 2 + math.random() * 4
	end
end

local function hollowBrain(b: Bot)
	local t = now()
	if not b.hollowPlan then
		tryUpgrade(b)
		local raid = b.dev == "Raider" or chance(b.skill.raidChance)
		local wander = not raid and #trailGraph() > 0 and chance(Npc.HollowWanderChance)
		b.hollowPlan = if raid then "Raid" elseif wander then "Wander" else "Leave"
		b.raidPlot, b.raidStep = 0, 0
		b.wanderGoal, b.wanderLegs = nil, Npc.HollowWanderLegs
		b.travelAsked = false
		b.modeT = t
	end
	if t - b.modeT > Npc.HollowMaxStay then
		b.hollowPlan = "Leave"   -- never get stuck in the Hollow
	end
	-- Hit back at whoever just hit us (Burrow Ring rules decide if it lands); never starts a fight here.
	local hitBy = b.hitBy
	if hitBy and retaliating(b, hitBy) and dist(b, hitBy) < Npc.RetaliateRange and fight(b, hitBy) then
		return
	end
	if b.hollowPlan == "Wander" then
		hollowWander(b)
		return
	end
	if b.hollowPlan == "Raid" then
		if b.raidPlot == 0 then
			b.raidPlot = pickRaidPlot(b)
			b.raidStep = 1
			if b.raidPlot == 0 then
				b.hollowPlan = if b.dev == "Raider" and t - b.modeT < 60 then "Raid" else "Leave"
				if b.dev == "Raider" then
					local _, plotPos = nearestTaggedPos("BurrowRing", b.root.Position)
					if plotPos then
						navTo(b, plotPos)
					end
				end
				return
			end
		end
		local idx = b.raidPlot
		if b.raidStep == 1 then
			local door = DenService.doorOf(idx)
			local dp = door and pivotPos(door)
			if not door or not dp then
				b.hollowPlan = "Leave"
				return
			end
			if RaidService.doorOpenFor(idx, b.actor) then
				b.raidStep = 2
				return
			end
			if navTo(b, dp) <= Constants.DOOR_RANGE and t >= b.waitUntil then
				local p = DataService.get(b.actor)
				if not p or p.season.tools.nibblePicks < 1 or RaidService.raidError(b.actor, idx) ~= nil then
					b.hollowPlan = "Leave"
					return
				end
				b.hum:MoveTo(b.root.Position)
				act(b, "RequestDoorPick", { door = door })
				b.waitUntil = t + Constants.DOOR_PICK_TIME + 0.4
			end
		elseif b.raidStep == 2 then
			local target, kind = raidTargetOf(idx)
			local tp = target and pivotPos(target)
			if not target or not tp or not RaidService.doorOpenFor(idx, b.actor) then
				b.hollowPlan = "Leave"
				return
			end
			if navTo(b, tp) <= Constants.GRAB_RANGE then
				b.hum:MoveTo(b.root.Position)
				if b.grabPhase == 0 then
					act(b, "RequestRaidGrab", { phase = "Begin", kind = kind, target = target })
					b.grabPhase, b.grabAt = 1, t
				elseif t - b.grabAt >= Constants.RAID_HOLD + 0.15 then
					act(b, "RequestRaidGrab", { phase = "Complete", kind = kind, target = target })
					b.grabPhase = 0
					b.raidStep = 3
					b.waitUntil = t + 0.5
				end
			end
		elseif b.raidStep == 3 then
			if t < b.waitUntil then
				return
			end
			if not carrying(b) then
				b.hollowPlan = "Leave"   -- delivered (or nothing to take)
				return
			end
			local own = DenService.plotModel(DenService.plotIndexOf(b.actor))
			local op = own and pivotPos(own)
			if op then
				navTo(b, op)   -- RaidService delivers when we step into our own plot
			else
				b.hollowPlan = "Leave"
			end
		end
		return
	end
	tryUpgrade(b)
	if not leaveHollow(b) and #trailGraph() > 0 then
		-- No trolley here (e.g. the Hollow place in Studio): keep strolling the trails instead of standing still.
		b.hollowPlan, b.wanderGoal, b.wanderLegs, b.modeT = "Wander", nil, Npc.HollowWanderLegs, t
	end
end

------------------------------------------------------------------ Ranger brain
local function rangerScore(b: Bot, other: Player): number
	local s = Util.numAttr(other, "HeatPts", 0) + Util.numAttr(other, "CarryValue", 0) * 0.2
	if other == b.devTarget then
		s += 1000
	end
	return s
end

local function rangerBrain(b: Bot)
	local t = now()
	local pos = b.root.Position
	-- Enlist at Ranger HQ (same RequestRoleSwap as players; the 30 % cap and queue apply).
	if Util.team(b.actor) ~= "Ranger" then
		if carrying(b) or Util.team(b.actor) == "Bandit" then
			b.wantRole = "Bandit"
			return
		end
		local _, hq = nearestTaggedPos("RangerHQ", pos)
		if not hq then
			b.wantRole = "Bandit"
			return
		end
		if navTo(b, hq) <= Constants.STATION_RANGE - 2 then
			b.hum:MoveTo(pos)
			if t >= b.waitUntil and Util.numAttr(b.actor, "RangerQueuePos", 0) == 0 then
				b.waitUntil = t + 4
				local res = act(b, "RequestRoleSwap", { to = "Ranger" })
				if type(res) == "table" and res.ok == false and res.err ~= "RateLimited" then
					b.enlistAt += 1
					if b.enlistAt >= 3 then
						b.wantRole = "Bandit"   -- cap full / cooldown: play as a Bandit instead
					end
				end
			end
		end
		return
	end

	-- Hit by a real player: bonk back (soft) for a while; never Bubble / Net / chase them for it.
	local hitBy = b.hitBy
	if hitBy and not Actor.isBot(hitBy) and retaliating(b, hitBy) and dist(b, hitBy) < Npc.RetaliateRange
		and fight(b, hitBy) then
		return
	end

	-- Perception: best visible Bandit (cone + LOS); high-Heat Bandits are known through the radar.
	-- Only bot Bandits (and the Studio Chaser's dev target): real players are never chased unprovoked.
	local best: Player? = nil
	local bestScore = -1
	for _, other in Actor.all() do
		if other == b.actor or Util.team(other) ~= "Bandit" or not mayEngage(b, other) then
			continue
		end
		local r = Util.getRoot(other)
		if not r or not Util.isCity(r.Position) or Util.inNoCombat(r.Position) then
			continue
		end
		-- Sight goes through VisionService (CONTRACTS §8g) for bot AND real Bandits: 105° cone, LOS, "?" -> "!".
		-- Only an alerted target (a crime this Ranger SAW, or a townsfolk report) counts as seen; for real players
		-- mayEngage above already requires that alert (canTargetRealPlayer).
		local seen = VisionService.isAlerted(b.model, other) and VisionService.seesNow(b.model, other)
		local radar = HeatService.level(other) >= Npc.RadarHeat and (r.Position - pos).Magnitude < 160
			and stateOf(other) ~= "Hidden"
		if b.dev == "Chaser" and other == b.devTarget and stateOf(other) ~= "Hidden" then
			radar = true
		end
		if seen or radar then
			local s = rangerScore(b, other) + (if seen then 50 else 0)
			if s > bestScore then
				best, bestScore = other, s
			end
		end
	end
	if best and best ~= b.target then
		if b.seenSince == 0 then
			b.seenSince = t
		end
		if t - b.seenSince >= b.skill.reaction or b.target == nil then
			b.target = best
			b.whistled = false
			b.seenSince = 0
		end
	end
	local target = b.target
	if target and (not target.Parent or Util.team(target) ~= "Bandit" or not mayEngage(b, target)
		or stateOf(target) == "InPen" or stateOf(target) == "KO") then
		b.target = nil
		b.chaseCarrying = false
		target = nil
	end

	if target then
		local tr = Util.getRoot(target)
		local seenNow = tr ~= nil and visible(b, target, false) and not (tr and Util.inNoCombat(tr.Position))
		if seenNow and tr then
			b.lastSeenPos = tr.Position
			b.lastSeenT = t
			b.losT = t
			VisionService.touch(b.model, target, tr.Position)   -- chasing in plain sight keeps the "!" alert alive
			if carrying(b) == false and CritterService.carryingAnything(target) then
				b.chaseCarrying = true
			end
		elseif tr and stateOf(target) ~= "Hidden" and not Util.inNoCombat(tr.Position) then
			-- Radar knowledge (SPEC §2.5 Heat blips): a fuzzy refresh every few seconds, never through hiding.
			local heat = HeatService.level(target)
			local every = if b.dev == "Chaser" and target == b.devTarget then 1
				elseif heat >= 5 then 3 elseif heat >= Npc.RadarHeat then 10 else 0
			if every > 0 and t - b.radarT >= every then
				b.radarT = t
				b.lastSeenPos = tr.Position
				b.lastSeenT = t
			end
		end
		local lostFor = t - b.lastSeenT
		-- Outrun: the Bandit broke LOS long enough while carrying -> reward the player.
		if b.chaseCarrying and t - b.losT >= Npc.Rewards.OutrunSeconds and CritterService.carryingAnything(target) then
			b.chaseCarrying = false
			reward(target, Npc.Rewards.OutrunCrumbs, Npc.Rewards.OutrunPawXp, "bot_outrun")
		end
		if lostFor > Vision.LoseSightAfter then
			-- Search the last known spot, maybe Whistle (reveals hiders), then give up.
			local last = b.lastSeenPos
			if last and navTo(b, last) < 8 then
				if not b.whistled then
					b.whistled = true
					if chance(b.skill.whistleChance) then
						act(b, "RequestWhistle", {})
					end
					b.searchUntil = t + Vision.SearchTime
				elseif t > b.searchUntil then
					b.target = nil
				end
			elseif not last or lostFor > Vision.LoseSightAfter + Vision.SearchTime + 10 then
				b.target = nil
			end
			return
		end
		if not tr then
			return
		end
		local d = (tr.Position - pos).Magnitude
		local arrestable = stateOf(target) == "Bubbled" or CombatService.health(target) <= Constants.NET_HP_THRESHOLD
		if d > 6 then
			navTo(b, tr.Position)
		else
			b.hum:MoveTo(tr.Position)
		end
		if d > 15 and d < 45 and t >= b.waitUntil then
			b.waitUntil = t + 3
			act(b, "RequestSprint", {})
		end
		if d <= Constants.NET_RANGE and arrestable then
			face(b, tr.Position)
			act(b, "RequestNetSwing", { target = target })
			return
		end
		if d <= Constants.BUBBLE_RANGE - 5 and d > 6 and t >= b.dashReadyAt then
			b.dashReadyAt = t + 6.1   -- bubble cooldown
			face(b, tr.Position)
			act(b, "RequestBubbleShot", { direction = aim(b, tr.Position + tr.AssemblyLinearVelocity * 0.3) })
			return
		end
		if seenNow and not arrestable then
			fight(b, target)   -- bonk down to <= 40 HP (Paw Swipe / Bolt / gadget), then net
		end
		return
	end

	-- Patrol: beacons and open zones.
	b.chaseCarrying = false
	local goal = b.nav.goal
	if not goal or flat((goal :: Vector3) - pos).Magnitude < 6 then
		local nextGoal: Vector3? = nil
		if chance(0.5) then
			for id in Zones do
				if ZoneService.getState(id) == "Open" and chance(0.5) then
					local zm = ZoneService.modelFor(id)
					nextGoal = zm and pivotPos(zm)
				end
			end
		end
		goal = nextGoal or randomTaggedPos("PatrolBeacon")
	end
	if goal then
		navTo(b, goal)
	end
end

------------------------------------------------------------------ Civilian brain (ambient townsfolk)
local function civilianBrain(b: Bot)
	local pos = b.root.Position
	if now() > b.civUntil and b.dev == nil then
		b.wantRole = "Bandit"
		return
	end
	if fleeHot(b) then
		return
	end
	local goal = b.nav.goal
	if not goal or flat((goal :: Vector3) - pos).Magnitude < 5 then
		goal = if chance(0.5) then randomTaggedPos("CartSpot") else randomTaggedPos("PatrolBeacon")
	end
	if goal then
		navTo(b, goal)
	end
end

------------------------------------------------------------------ think
local function think(b: Bot)
	animate(b)
	local state = stateOf(b.actor)
	if state == "KO" or state == "InPen" or state == "Traveling" or state == "Bubbled" then
		b.hum:MoveTo(b.root.Position)
		b.pickup = nil
		b.grabPhase = 0
		b.mode = state
		return
	end
	if state == "Hidden" then
		return   -- CritterService pops us out after HIDE_MAX
	end
	if b.mode == "InPen" or b.mode == "KO" or b.mode == "Traveling" or b.mode == "Bubbled" then
		b.mode = "Start"   -- released / respawned: a fresh run
		b.zoneId = nil
	end
	local pos = b.root.Position
	local devGoal = b.devGoal
	if devGoal then
		-- Studio travel-time test (BotService.devTravel): walk there (trails for long trips), log the arrival.
		if b.devArrivedT == 0 and navTo(b, devGoal) < 6 then
			b.devArrivedT = now()
			stop(b)
		end
		return
	end
	if Util.isHollow(pos) then
		if Util.team(b.actor) == "Ranger" then
			return
		end
		hollowBrain(b)
		return
	end
	b.hollowPlan = nil
	b.upgrades = 0
	if b.mode == "Fled" and not carrying(b) then
		b.mode = "Start"
	end
	if b.mode == "Out" and not carrying(b) then
		b.mode = "Start"
	end
	if b.wantRole == "Ranger" or Util.team(b.actor) == "Ranger" then
		rangerBrain(b)
	elseif b.wantRole == "Civilian" and Util.team(b.actor) == "Civilian" then
		civilianBrain(b)
	else
		banditCity(b)
	end
end

local function tick()
	local t0 = os.clock()
	local n = #bots
	if n > 0 then
		local budget = math.min(n, Npc.MaxBrainsPerTick)
		for _ = 1, budget do
			if robinIndex > #bots then
				robinIndex = 1
			end
			local b = bots[robinIndex]
			robinIndex += 1
			if b and b.model.Parent and b.actor.Parent then
				local ok, err = pcall(think, b)
				if not ok then
					warn("[BotService] " .. b.name .. ": " .. tostring(err))
				end
			end
		end
	end
	local ms = (os.clock() - t0) * 1000
	brainMs = brainMs * 0.9 + ms * 0.1
end

------------------------------------------------------------------ auto-fill / dev bots
local function devWanted(): number
	if not isStudio then
		return 0
	end
	local v = workspace:GetAttribute(Npc.DevBotsAttribute)
	return if type(v) == "number" then math.clamp(math.floor(v), 0, Npc.MaxBots) else 0
end

local function autoFillWanted(): number
	if not Npc.AutoFill or PlaceRole.kind ~= "City" then
		return 0
	end
	if isStudio and workspace:GetAttribute(Npc.AutoFillAttribute) == false then
		return 0
	end
	local real = #Players:GetPlayers()
	if real == 0 then
		return 0
	end
	return math.max(Npc.AutoFillTarget - real, 0)
end

local function removable(b: Bot): boolean
	return not carrying(b) and Util.numAttr(b.actor, "RangerQueuePos", 0) == 0
		and stateOf(b.actor) ~= "Traveling" and CombatService.health(b.actor) > 0
end

local DEV_ROLES = { "Bandit", "Ranger", "Bandit", "Civilian" }
local function adjust()
	-- Dev bots (Studio only, attribute DevBots)
	local wantDev = devWanted()
	local haveDev = 0
	for _, b in bots do
		if b.dev == "Mixed" then
			haveDev += 1
		end
	end
	if haveDev < wantDev then
		task.spawn(spawnBot, DEV_ROLES[(haveDev % #DEV_ROLES) + 1], "Mixed", nil)
	elseif haveDev > wantDev then
		for _, b in bots do
			if b.dev == "Mixed" and removable(b) then
				despawn(b)
				break
			end
		end
	end
	-- Auto-fill
	local want = math.min(autoFillWanted(), Npc.MaxBots - botCount(true))
	local have = botCount(false)
	if have < want then
		task.spawn(spawnBot, nil, nil, nil)
	elseif have > want then
		for _, b in bots do
			if b.dev == nil and removable(b) then
				despawn(b)
				break
			end
		end
	end
	-- Drop-grace bookkeeping: forget grabs older than 10 min (unknown grabber = treated as a real player's drop).
	local t = now()
	for uid, g in grabbedBy do
		if t - g.t > 600 then
			grabbedBy[uid] = nil
		end
	end
	local state = Util.serverState()
	state:SetAttribute("BotCount", #bots)
	state:SetAttribute("BotBrainMs", math.floor(brainMs * 100) / 100)
	local window = os.clock() - pathWindowT
	if window >= 5 then
		state:SetAttribute("BotPathPerSec", math.floor(pathCount / window * 10) / 10)
		pathCount, pathWindowT = 0, os.clock()
	end
end

-- Studio DevHook: spawn a bot of `kind` aimed at `player`.
--   Bandit / Ranger / Civilian: normal bot of that role. Fighter: Bandit that hunts and fights `player`.
--   Chaser: Ranger that always knows where `player` is while they are a Bandit. Raider: Bandit that goes to its den
--   in the Hollow (AllInOne) and raids `player`'s den (RaidService rules + caps apply).
function BotService.devSpawn(kind: string, player: Player?): string
	if not isStudio then
		return "Studio only"
	end
	local role = if kind == "Chaser" or kind == "Ranger" then "Ranger" elseif kind == "Civilian" then "Civilian" else "Bandit"
	local dev = if kind == "Fighter" or kind == "Chaser" or kind == "Raider" then kind else "Manual"   -- "Mixed" = DevBots attribute
	local b = spawnBot(role, dev, player)
	if not b then
		return "spawn failed (cap " .. Npc.MaxBots .. ")"
	end
	if kind == "Raider" and (PlaceRole.allInOne or PlaceRole.kind == "Hollow") then
		task.delay(0.5, function()
			local cf = CombatService.denDoorCFrame(b.actor)
			if cf then
				MovementService.teleport(b.actor, cf + Vector3.new(0, 3, 0))
				CritterService.setTeam(b.actor, "Bandit")
			end
		end)
	end
	return b.name
end

function BotService.clear()
	for _, b in table.clone(bots) do
		despawn(b)
	end
end

function BotService.list(): { any }
	local out: { any } = {}
	for _, b in bots do
		table.insert(out, {
			name = b.name, team = Util.team(b.actor), tier = b.tier, state = stateOf(b.actor), mode = b.mode,
			crumbs = Util.numAttr(b.actor, "Crumbs", 0), heat = Util.numAttr(b.actor, "Heat", 1),
			pos = b.root.Position, want = b.wantRole, plan = b.hollowPlan or "", target = if b.target then b.target.Name else "",
			goal = b.nav.goal, pickup = if b.pickup then b.pickup.Name else "", dev = b.dev or "",
			raid = b.raidPlot .. ":" .. b.raidStep,
			trail = if b.nav.trail then b.nav.trailIdx .. "/" .. #(b.nav.trail :: { Vector3 }) else "",
			travel = if b.devGoal and b.devArrivedT > 0 then b.devArrivedT - b.devGoalT else -1,
		})
	end
	return out
end

-- Studio travel-time test: the named bot drops its brain and walks to `pos` (trail graph for long trips, then
-- PathfindingService). Pass nil to hand the bot back to its brain. Read the result with devTravelTime(name).
function BotService.devTravel(name: string, pos: Vector3?): boolean
	local b = if isStudio then BotService.get(name) else nil
	if not b then
		return false
	end
	stop(b)
	b.devGoal, b.devGoalT, b.devArrivedT = pos, now(), 0
	return true
end

-- { started, arrived (0 = still walking), seconds (-1 = not arrived), trail = "node/total" } or nil.
function BotService.devTravelTime(name: string): { [string]: any }?
	local b = if isStudio then BotService.get(name) else nil
	if not b or not b.devGoal then
		return nil
	end
	return {
		started = b.devGoalT, arrived = b.devArrivedT,
		seconds = if b.devArrivedT > 0 then b.devArrivedT - b.devGoalT else -1,
		trail = if b.nav.trail then b.nav.trailIdx .. "/" .. #(b.nav.trail :: { Vector3 }) else "",
		left = flat((b.devGoal :: Vector3) - b.root.Position).Magnitude,
	}
end

-- Trail graph stats for tests: node count, link count, dead ends (den gates).
function BotService.trailInfo(): { [string]: number }
	local nodes, links, ends = trailGraph(), 0, 0
	for _, n in nodes do
		links += #n.links
		if #n.links == 1 then
			ends += 1
		end
	end
	return { nodes = #nodes, links = links // 2, ends = ends }
end

function BotService.get(name: string): any
	for _, b in bots do
		if b.name == name then
			return b
		end
	end
	return nil
end

-- VisionService (CONTRACTS §8g): a vision alert or townsfolk report sends this free Ranger bot after `target`
-- (last known spot `pos`). Real players only reach here when the bot is alerted on them (canTargetRealPlayer).
function BotService.dispatchRanger(ranger: Player, target: Player, pos: Vector3)
	local b = byActor[ranger]
	if not b or b.target ~= nil or Util.team(ranger) ~= "Ranger" or not mayEngage(b, target) then
		return
	end
	b.target = target
	b.lastSeenPos = pos
	b.lastSeenT = now()
	b.whistled = false
	b.seenSince = 0
end

-- Studio-only test helpers addressed by bot name (DevHook copies tables, so the proxy itself can't be passed).
function BotService.devProfile(name: string, path: { string }, value: any): boolean
	local b = if isStudio then BotService.get(name) else nil
	local p = b and DataService.get(b.actor)
	if not p then
		return false
	end
	local node: any = p
	for i = 1, #path - 1 do
		node = node[path[i]]
	end
	node[path[#path]] = value
	DataService.recomputeBanked(b.actor, p)
	DataService.refresh(b.actor)
	return true
end

function BotService.devTeleport(name: string, pos: Vector3): boolean
	local b = if isStudio then BotService.get(name) else nil
	if not b then
		return false
	end
	MovementService.teleport(b.actor, CFrame.new(pos))
	return true
end

function BotService.isBot(player: Player): boolean
	return Actor.isBot(player)
end

------------------------------------------------------------------ lifecycle
function BotService.init()
	-- Off-map den trips on split-place servers (no Hollow on this map): the bot "goes home", upgrades, comes back.
	TravelService.botTravel = function(bot: Player, toPlace: any, intent: any)
		local b = byActor[bot]
		if PlaceRole.allInOne or not b then
			TravelService.simulateArrival(bot, toPlace, intent)
			if toPlace == "City" then
				CritterService.setTeam(bot, "Civilian")   -- Hollow -> Crumbton arrives as Civilian
			end
			return
		end
		CritterService.setTraveling(bot, true)
		bot:SetAttribute("BotAway", true)
		b.model.Parent = ServerStorage
		task.wait(Npc.AwayTime * (0.5 + math.random()))
		b.upgrades = 0
		tryUpgrade(b)
		tryUpgrade(b)
		bot:SetAttribute("BotAway", false)
		if not bot.Parent then
			return
		end
		b.model.Parent = runtimeFolder()
		local stop = randomTaggedPos("TrolleyStop") or randomTaggedPos("RespawnPoint")
		if stop then
			MovementService.teleport(bot, CFrame.new(stop + Vector3.new(0, 3, 0)))
		end
		CritterService.setTraveling(bot, false)
		CritterService.setTeam(bot, "Civilian")
		CombatService.restore(bot)
	end

	CombatService.Damaged.connect(function(ev: CombatService.DamageEvent)
		local b = byActor[ev.victim]
		if b and ev.attacker then
			b.hitBy = ev.attacker
			b.hitAt = now()
			-- A real player who hits a bot always gets hit back (that player only, Npc.RetaliateSeconds, soft);
			-- bot attackers keep the skill-based chance.
			b.fightBack = if Actor.isBot(ev.attacker) then chance(math.min(b.skill.aggression + 0.35, 1)) else true
		end
	end)
	CombatService.KO.connect(function(ev: CombatService.KOEvent)
		local victimBot = byActor[ev.victim]
		if victimBot and ev.attacker and not Actor.isBot(ev.attacker) and ev.team == "Bandit" and not ev.farmed then
			reward(ev.attacker, Npc.Rewards.KOBotCrumbs, Npc.Rewards.KOBotPawXp, "bot_ko")
		end
		if victimBot then
			victimBot.pickup = nil
			victimBot.target = nil
		end
	end)
	-- Townsfolk witnesses: a Civilian bot that sees a grab shows "!" and "calls the Rangers".
	PickupService.Grabbed.connect(function(ev: PickupService.PickupEvent)
		local grabber = ev.player
		if grabber then
			grabbedBy[ev.item.uid] = { bot = Actor.isBot(grabber), t = now() }   -- who would drop it (drop grace)
		end
		if not grabber or not Util.isCity(ev.position) then
			return
		end
		local t = now()
		for _, b in bots do
			if Util.team(b.actor) ~= "Civilian" or b.actor == grabber
				or Util.numAttr(b.model, "AlertUntil", 0) + Npc.WitnessCooldown > t + 2.5 then
				continue
			end
			if (b.root.Position - ev.position).Magnitude <= Npc.WitnessRange and visible(b, grabber, false) then
				b.model:SetAttribute("AlertUntil", t + 2.5)
				face(b, ev.position)
				HeatService.add(grabber, Npc.WitnessHeat)
				local bestR: Bot? = nil
				local bestD = math.huge
				for _, r in bots do
					if Util.team(r.actor) == "Ranger" and not r.target then
						local d = (r.root.Position - ev.position).Magnitude
						if d < bestD then
							bestR, bestD = r, d
						end
					end
				end
				if bestR and mayEngage(bestR, grabber) then
					bestR.target = grabber
					bestR.lastSeenPos = ev.position
					bestR.lastSeenT = t
					bestR.whistled = false
				elseif bestR then
					bestR.nav.goal = ev.position   -- real grabber: the Ranger bot only walks over to look (patrol goal)
					bestR.nav.wps = nil
				end
				TelemetryService.log("BotWitness", { bot = b.actor.UserId, grabber = grabber.UserId })
				break
			end
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		rewardLog[player] = nil
		for _, b in bots do
			if b.target == player then
				b.target = nil
			end
			if b.devTarget == player then
				b.devTarget = nil
			end
			if b.hitBy == player then
				b.hitBy = nil
			end
			b.robChecked[player] = nil
		end
	end)
end

function BotService.start()
	-- City always; the Hollow place only in Studio, for DevBots / devSpawn raid tests (no auto-fill there).
	if not Npc.Enabled or not (PlaceRole.kind == "City" or (isStudio and PlaceRole.kind == "Hollow")) then
		return
	end
	runtimeFolder()
	local acc = 0
	local interval = 1 / Npc.TickHz
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc >= interval then
			acc = 0
			tick()
		end
	end)
	task.spawn(function()
		while true do
			task.wait(Npc.AutoFillEvery)
			local ok, err = pcall(adjust)
			if not ok then
				warn("[BotService] adjust: " .. tostring(err))
			end
		end
	end)
	if isStudio then
		workspace:GetAttributeChangedSignal(Npc.DevBotsAttribute):Connect(function()
			task.spawn(adjust)
		end)
	end
end

return BotService
