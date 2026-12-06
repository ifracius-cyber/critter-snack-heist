--!strict
-- RangerService (SPEC v0.4 §2.2, §4.7): Net arrests a Bandit who is Bubbled or at <= 40 Health (else "wiggle free",
-- full cooldown), Bubble (server projectile, Bandits only), Whistle, Sprint, Return (20 % of pickup value),
-- bounty x streak (arrest 100 %, KO by a Ranger 60 %), salary tick (On Patrol, Coffee Break), patrol beacons, radar
-- (alarms, whistles, Heat blips).
-- The client never reports hits; `target` in RequestNetSwing is only a hint.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local Economy = require(Shared.Config.Economy)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local MovementService = require(script.Parent.MovementService)
local ZoneService = require(script.Parent.ZoneService)
local CritterService = require(script.Parent.CritterService)
local PickupService = require(script.Parent.PickupService)
local PenService = require(script.Parent.PenService)
local HeatService = require(script.Parent.HeatService)
local CombatService = require(script.Parent.CombatService)
local BoundaryService = require(script.Parent.BoundaryService)
local Actor = require(script.Parent.Parent.Actor)
local Status = require(script.Parent.Parent.Status)

type Sample = { t: number, pos: Vector3 }
type RangerRt = {
	netReady: number, bubbleReady: number, whistleReady: number, sprintReady: number,
	samples: { Sample }, anchor: Vector3?, anchorT: number,
	lastCatchT: number, streak: number, catchTimes: { [number]: number },
	beaconReady: { [Instance]: number }, salaryClock: number, salaryRemainder: number,
}
type Blip = { userId: number, position: Vector3, kind: "Alarm" | "Whistle" | "Squeaker" | "Heat", untilAt: number, radius: number }

local BUBBLE_RADIUS = 1.5

local RangerService = {}
local rangers: { [Player]: RangerRt } = {}
local blips: { Blip } = {}

local function rt(player: Player): RangerRt
	local r = rangers[player]
	if not r then
		local now = Util.now()
		r = {
			netReady = 0, bubbleReady = 0, whistleReady = 0, sprintReady = 0,
			samples = {}, anchor = nil, anchorT = now,
			lastCatchT = now, streak = 0, catchTimes = {},
			beaconReady = {}, salaryClock = 0, salaryRemainder = 0,
		}
		rangers[player] = r
	end
	return r :: RangerRt
end

local function isRanger(player: Player): boolean
	return Util.team(player) == "Ranger"
end

------------------------------------------------------------------ radar
function RangerService.addBlip(userId: number, position: Vector3, kind: "Alarm" | "Whistle" | "Squeaker" | "Heat", untilAt: number, radius: number?)
	for _, b in blips do
		if b.userId == userId and b.kind == kind then
			b.position = position
			b.untilAt = math.max(b.untilAt, untilAt)
			b.radius = radius or 0
			return
		end
	end
	table.insert(blips, { userId = userId, position = position, kind = kind, untilAt = untilAt, radius = radius or 0 })
end

local function broadcastRadar()
	local now = Util.now()
	local i = 1
	while i <= #blips do
		if blips[i].untilAt <= now then
			table.remove(blips, i)
		else
			i += 1
		end
	end
	if #blips == 0 then
		return
	end
	local payload: { Types.RadarBlip } = {}
	for _, b in blips do
		if #payload >= Constants.RADAR_MAX_BLIPS then
			break
		end
		local plr = Actor.byUserId(b.userId)
		local root = plr and Util.getRoot(plr)
		-- Heat blips stay fuzzy (sampled position); sensor/whistle blips track the critter.
		local live = b.kind ~= "Heat" and root ~= nil
		local blip: Types.RadarBlip = {
			userId = b.userId, position = if live and root then root.Position else b.position, kind = b.kind,
			untilAt = b.untilAt, radius = b.radius,
		}
		table.insert(payload, blip)
	end
	local ev = Remotes.unreliable("NotifyRangerRadar")
	for _, player in Players:GetPlayers() do
		if isRanger(player) then
			Util.fireClient(ev, player, payload)
		end
	end
end

------------------------------------------------------------------ catch rules
-- Rules shared by Net and Bubble. checkRange adds Net range + LOS + pen-exit rule.
local function catchError(ranger: Player, target: Player, checkRange: boolean): Types.ErrorCode?
	if target == ranger or Util.team(target) ~= "Bandit" then
		return "WrongTeam"   -- Civilians can't be netted
	end
	local now = Util.now()
	local state = Util.strAttr(target, "CritterState", "Free")
	local revealed = Util.numAttr(target, "RevealedUntil", 0) > now
	if not (state == "Free" or state == "Bubbled" or (state == "Hidden" and revealed)) then
		return "WrongState"
	end
	if Util.strAttr(ranger, "RideId", "") ~= "" and checkRange then
		return "WrongState"   -- no Net from the ostrich
	end
	if Util.numAttr(target, "ImmuneUntil", 0) > now or Util.numAttr(target, "NewbieUntil", 0) > now then
		return "NotEligible"
	end
	local crew = Util.strAttr(ranger, "CrewId", "")
	if crew ~= "" and crew == Util.strAttr(target, "CrewId", "") then
		return "NotEligible"
	end
	local rRoot, tRoot = Util.getRoot(ranger), Util.getRoot(target)
	if not rRoot or not tRoot then
		return "Unavailable"
	end
	if not Util.isCity(rRoot.Position) or not Util.isCity(tRoot.Position) then
		return "WrongState"
	end
	if Util.inNoCombat(rRoot.Position) or Util.inNoCombat(tRoot.Position) then
		return "NoCombatZone"
	end
	if not checkRange then
		return nil
	end
	for _, exit in Util.tagged("PenExit") do
		local cf = Util.pivotOf(exit)
		if cf and (cf.Position - tRoot.Position).Magnitude < Constants.PEN_EXIT_NO_NET then
			return "NotEligible"
		end
	end
	if (rRoot.Position - tRoot.Position).Magnitude > Constants.NET_RANGE + Constants.RANGE_SLACK then
		return "TooFar"
	end
	local exclude = Util.characters()
	table.insert(exclude, PickupService.runtimeFolder())
	if not Util.losClear(rRoot.Position, tRoot.Position, exclude) then
		return "NotEligible"
	end
	return nil
end

local function doCatch(ranger: Player, target: Player)
	local p = DataService.get(ranger)
	if not p then
		return
	end
	local r = rt(ranger)
	local now = Util.now()
	local _, bounty = PenService.catch(target, ranger)
	local lastSame = r.catchTimes[target.UserId]
	r.catchTimes[target.UserId] = now
	local streak = r.streak
	r.streak += 1
	r.lastCatchT = now
	r.anchor = nil
	ranger:SetAttribute("CatchStreak", r.streak)
	ranger:SetAttribute("CoffeeBreak", false)
	p.season.catches += 1
	p.permanent.pawXp += Economy.CatchPawXp
	p.permanent.rangerXp += Economy.RangerXpPerCatch   -- TODO(Q9): rank-up curve
	DataService.markChanged(ranger, { "season", "catches" })
	DataService.markChanged(ranger, { "permanent", "pawXp" })
	DataService.markChanged(ranger, { "permanent", "rangerXp" })
	-- Catch farming: no bounty for the same critter twice within 60 s.
	if not (lastSame and now - lastSame < Constants.BOUNTY_REPEAT_WINDOW) then
		local pay = Formulas.bountyPayout(bounty, streak, p.permanent.rangerBadge, 1)
		EconomyService.addBanked(ranger, pay, "CatchBounty")   -- Ranger pay is always Banked
	end
end

local function handleNet(ranger: Player, hint: Player?)
	if not isRanger(ranger) then
		return
	end
	local r = rt(ranger)
	local now = Util.now()
	if now < r.netReady then
		return
	end
	r.netReady = now + Constants.NET_COOLDOWN
	local root = Util.getRoot(ranger)
	if not root then
		return
	end
	Util.effect("net_swing", root.Position, ranger.UserId)
	local function arrestable(target: Player): boolean
		return Util.strAttr(target, "CritterState", "") == "Bubbled"
			or CombatService.health(target) <= Constants.NET_HP_THRESHOLD
	end
	local best: Player? = nil
	if hint and catchError(ranger, hint, true) == nil then
		best = hint
	else
		local bestDist = math.huge
		for _, other in Actor.all() do
			local oRoot = Util.getRoot(other)
			if oRoot then
				local d = (oRoot.Position - root.Position).Magnitude
				if d < bestDist and catchError(ranger, other, true) == nil then
					best = other
					bestDist = d
				end
			end
		end
	end
	if best then
		Status.noteCombat(best, ranger)   -- targeted by a Ranger: in combat (swim-out rule)
		if arrestable(best) then
			doCatch(ranger, best)
		else
			Util.effect("net_wiggle_free", root.Position, best.UserId)   -- full cooldown already spent
		end
	end
end

local function simulateBubble(ranger: Player, origin: Vector3, dir: Vector3)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local exclude: { Instance } = { PickupService.runtimeFolder() }
	if ranger.Character then
		table.insert(exclude, ranger.Character)
	end
	params.FilterDescendantsInstances = exclude
	params.RespectCanCollide = true
	local traveled = 0
	local pos = origin
	while traveled < Constants.BUBBLE_RANGE do
		local dt = RunService.Heartbeat:Wait()
		local step = math.min(Constants.BUBBLE_SPEED * dt, Constants.BUBBLE_RANGE - traveled)
		local hit = workspace:Spherecast(pos, BUBBLE_RADIUS, dir * step, params)
		if hit then
			local model = hit.Instance:FindFirstAncestorOfClass("Model")
			local target = model and Actor.fromCharacter(model)
			if target and catchError(ranger, target, false) == nil then
				Status.noteCombat(target, ranger)
				CritterService.setBubbled(target, Util.now() + Constants.BUBBLE_TIME)   -- also knocks a rider off (RideService)
				Util.effect("bubble_hit", hit.Position, target.UserId)
			else
				Util.effect("bubble_pop", hit.Position, ranger.UserId)
			end
			return
		end
		pos += dir * step
		traveled += step
	end
	Util.effect("bubble_pop", pos, ranger.UserId)
end

------------------------------------------------------------------ patrol / salary
local function patrolTick(ranger: Player, r: RangerRt, now: number)
	local root = Util.getRoot(ranger)
	if not root then
		return
	end
	local pos = root.Position
	table.insert(r.samples, { t = now, pos = pos })
	while #r.samples > 0 and now - r.samples[1].t > Constants.ON_PATROL_WINDOW do
		table.remove(r.samples, 1)
	end
	local moved = 0
	for i = 2, #r.samples do
		moved += (r.samples[i].pos - r.samples[i - 1].pos).Magnitude
	end
	local onPatrol = moved >= Constants.ON_PATROL_MOVE
	local anchor = r.anchor
	if not anchor or (pos - anchor).Magnitude > Constants.COFFEE_RADIUS then
		r.anchor = pos
		r.anchorT = now
	end
	local coffee = now - math.max(r.anchorT, r.lastCatchT) > Constants.COFFEE_TIME
	Util.setAttr(ranger, "OnPatrol", onPatrol)
	Util.setAttr(ranger, "CoffeeBreak", coffee)
	if r.streak > 0 and now - r.lastCatchT > Constants.STREAK_RESET then
		r.streak = 0
		ranger:SetAttribute("CatchStreak", 0)
	end
	-- Patrol beacons: +15 each, 60 s per-beacon cooldown.
	for _, beacon in Util.tagged("PatrolBeacon") do
		local cf = Util.pivotOf(beacon)
		if cf and (cf.Position - pos).Magnitude <= Constants.BEACON_RANGE and (r.beaconReady[beacon] or 0) <= now then
			r.beaconReady[beacon] = now + Constants.BEACON_COOLDOWN
			EconomyService.addCrumbs(ranger, Constants.BEACON_PAY, "PatrolBeacon")
		end
	end
	-- Salary, paid every SALARY_TICK seconds while On Patrol and not on Coffee Break.
	r.salaryClock += 1
	if r.salaryClock >= Constants.SALARY_TICK then
		r.salaryClock = 0
		local p = DataService.get(ranger)
		if p and onPatrol and not coffee then
			local perMin = Formulas.rangerSalaryPerMin(p.season.den.denLevel, EconomyService.medianCritterRate(),
				p.permanent.rangerRank, p.permanent.rangerBadge)
			local rush = if ShopService.isSnackRush() then Economy.SnackRushSalaryMult else 1
			local amount = perMin * rush * Constants.SALARY_TICK / 60 + r.salaryRemainder
			local whole = math.floor(amount)
			r.salaryRemainder = amount - whole
			if whole > 0 then
				EconomyService.addCrumbs(ranger, whole, "RangerSalary")
			end
		end
	end
end

------------------------------------------------------------------ lifecycle
------------------------------------------------------------------ NPC vision + townsfolk + hold-up (CONTRACTS §8g)
-- TEMPORARY bootstrap: Main.server.luau is being edited by another task, so the three new city services are
-- initialised from here. Move them into Main's `city` list (after RangerService, before BotService) and delete
-- this block when Main is free. DevHook reaches them via ("RangerService", "devAi", service, fn, ...).
local AI_SERVICES = { "VisionService", "CivilianService", "HoldUpService" }
local aiMods: { [string]: any } = {}

function RangerService.devAi(serviceName: string, fnName: string, ...: any): any
	local mod = aiMods[serviceName]
	assert(mod, "devAi: unknown service " .. tostring(serviceName))
	return mod[fnName](...)
end

function RangerService.init()
	for _, name in AI_SERVICES do
		local ok, err = pcall(function()
			local mod: any = require(script.Parent:FindFirstChild(name) :: ModuleScript)
			aiMods[name] = mod
			mod.init()
		end)
		if not ok then
			warn("[RangerService] " .. name .. ".init failed: " .. tostring(err))
		end
	end
	HeatService.blip = function(userId: number, pos: Vector3, radius: number, untilAt: number)
		RangerService.addBlip(userId, pos, "Heat", untilAt, radius)
	end

	-- KO by a Ranger: 60 % of the live bounty x streak (not for farmed KOs or in The Hollow).
	CombatService.KO.connect(function(ev: CombatService.KOEvent)
		local ranger = ev.attacker
		if not ranger or ev.farmed or ev.inHollow or ev.team ~= "Bandit" or not isRanger(ranger) then
			return
		end
		local p = DataService.get(ranger)
		if not p then
			return
		end
		local r = rt(ranger)
		local pay = Formulas.bountyPayout(ev.bounty, r.streak, p.permanent.rangerBadge, Constants.KO_BOUNTY_FRACTION)
		if pay > 0 then
			EconomyService.addBanked(ranger, pay, "KOBounty")
		end
	end)

	-- Swim-out mid-fight (BoundaryService, SPEC §2.10): the Ranger who was on the Bandit is credited like a KO
	-- (KO_BOUNTY_FRACTION of the live bounty x streak); once per Bandit per BOUNTY_REPEAT_WINDOW.
	local swimPaid: { [string]: number } = {}
	BoundaryService.SwamOut.connect(function(ev: BoundaryService.SwamOutEvent)
		local ranger = ev.attacker
		if not ranger or ev.team ~= "Bandit" or not isRanger(ranger) then
			return
		end
		local p = DataService.get(ranger)
		if not p then
			return
		end
		local key = ranger.UserId .. ":" .. ev.victim.UserId
		local now = Util.now()
		if swimPaid[key] and now - swimPaid[key] < Constants.BOUNTY_REPEAT_WINDOW then
			return
		end
		swimPaid[key] = now
		local r = rt(ranger)
		local pay = Formulas.bountyPayout(ev.bounty, r.streak, p.permanent.rangerBadge, Constants.KO_BOUNTY_FRACTION)
		if pay > 0 then
			EconomyService.addBanked(ranger, pay, "KOBounty")
		end
	end)

	CritterService.TeamChanged.connect(function(player: Player)
		if isRanger(player) then
			rangers[player] = nil
			rt(player)
			player:SetAttribute("CatchStreak", 0)
			player:SetAttribute("OnPatrol", false)
			player:SetAttribute("CoffeeBreak", false)
		else
			rangers[player] = nil
			player:SetAttribute("OnPatrol", false)
			player:SetAttribute("CoffeeBreak", false)
		end
	end)

	ZoneService.AlarmTripped.connect(function(ev: ZoneService.AlarmEvent)
		RangerService.addBlip(ev.player.UserId, ev.position, "Alarm", Util.now() + Constants.RADAR_ALARM_TIME)
	end)

	RemoteGuard.onEvent("RequestNetSwing", function(v: any): { target: Player? }?
		if type(v) ~= "table" then
			return nil
		end
		if v.target == nil then
			return { target = nil }
		end
		local target = RemoteGuard.V.player(v.target)
		if not target then
			return nil
		end
		return { target = target }
	end, function(player: Player, payload: { target: Player? })
		handleNet(player, payload.target)
	end)

	RemoteGuard.onEvent("RequestBubbleShot", function(v: any): Types.BubbleShotPayload?
		if type(v) ~= "table" then
			return nil
		end
		local dir = RemoteGuard.V.vec(v.direction, 1.01)
		if not dir or dir.Magnitude < 0.99 then
			return nil
		end
		return { direction = dir }
	end, function(player: Player, payload: Types.BubbleShotPayload)
		if not isRanger(player) then
			return
		end
		local r = rt(player)
		local now = Util.now()
		local root = Util.getRoot(player)
		if now < r.bubbleReady or not root or not Util.isCity(root.Position) then
			return
		end
		r.bubbleReady = now + Constants.BUBBLE_COOLDOWN
		local origin = root.Position + Vector3.new(0, 1.5, 0)
		Util.effect("bubble_shot", origin, player.UserId)
		task.spawn(simulateBubble, player, origin, payload.direction.Unit)
	end)

	RemoteGuard.onEvent("RequestWhistle", RemoteGuard.V.empty, function(player: Player, _: boolean)
		if not isRanger(player) then
			return
		end
		local r = rt(player)
		local now = Util.now()
		local root = Util.getRoot(player)
		if now < r.whistleReady or not root then
			return
		end
		r.whistleReady = now + Constants.WHISTLE_COOLDOWN
		Util.effect("whistle", root.Position, player.UserId)
		for _, other in Actor.all() do
			local oRoot = Util.getRoot(other)
			if other ~= player and oRoot and Util.strAttr(other, "Role", "") == "Critter"
				and (oRoot.Position - root.Position).Magnitude <= Constants.WHISTLE_RADIUS then
				local state = Util.strAttr(other, "CritterState", "Free")
				if Util.team(other) == "Bandit" or state == "Hidden" then
					other:SetAttribute("RevealedUntil", now + Constants.WHISTLE_REVEAL)
					if state == "Hidden" then
						CritterService.unhide(other)
					end
					RangerService.addBlip(other.UserId, oRoot.Position, "Whistle", now + Constants.WHISTLE_REVEAL)
				end
			end
		end
	end)

	RemoteGuard.onEvent("RequestSprint", RemoteGuard.V.empty, function(player: Player, _: boolean)
		if not isRanger(player) then
			return
		end
		local r = rt(player)
		local now = Util.now()
		if now < r.sprintReady then
			return
		end
		r.sprintReady = now + Constants.SPRINT_COOLDOWN
		MovementService.setBoost(player, Constants.RANGER_SPRINT, Constants.SPRINT_TIME)
	end)

	RemoteGuard.onEvent("RequestReturnSnack", function(v: any): Types.ReturnSnackPayload?
		if type(v) ~= "table" then
			return nil
		end
		local pickup = RemoteGuard.V.tagged(v.pickup, "Model", "Pickup")
		if not pickup then
			return nil
		end
		return { pickup = pickup :: Model }
	end, function(player: Player, payload: Types.ReturnSnackPayload)
		if not isRanger(player) then
			return
		end
		local info = PickupService.worldInfo(payload.pickup)
		local root = Util.getRoot(player)
		if not info or not root or not info.dropped or info.item.carrierUserId ~= 0 then
			return
		end
		if (info.position - root.Position).Magnitude > Constants.RETURN_RANGE + Constants.RANGE_SLACK then
			return
		end
		local bonus = math.floor(info.item.value * Constants.RETURN_FRACTION)
		PickupService.removePickup(info.uid, "Returned", player)
		if bonus > 0 then
			EconomyService.addBanked(player, bonus, "ReturnBonus")
		end
	end)

	Players.PlayerRemoving:Connect(function(player: Player)
		rangers[player] = nil
	end)
end

function RangerService.start()
	for _, name in AI_SERVICES do
		local mod = aiMods[name]
		if mod then
			local ok, err = pcall(mod.start)
			if not ok then
				warn("[RangerService] " .. name .. ".start failed: " .. tostring(err))
			end
		end
	end
	task.spawn(function()
		while true do
			task.wait(1)
			local now = Util.now()
			for player, r in rangers do
				if player.Parent and isRanger(player) then
					patrolTick(player, r, now)
				end
			end
		end
	end)
	task.spawn(function()
		while true do
			task.wait(1 / Constants.RADAR_HZ)
			broadcastRadar()
		end
	end)
end

return RangerService
