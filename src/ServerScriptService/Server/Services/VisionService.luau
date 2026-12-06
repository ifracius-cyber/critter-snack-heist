--!strict
-- VisionService (SPEC §12.1, CONTRACTS §8g): sight-based awareness for NPC viewers.
--   Viewers: bot Rangers (auto-registered from Actor.bots(), profile "Ranger") and townsfolk (CivilianService
--   registers each body with profile "Worker" / "Tenant").
--   Sight: field-of-view cone + range + line of sight. Walls (CanCollide) block, and so do parts under the
--   Vision.BlockerTags (HideSpot bushes/bins, VisionBlocker) even when non-collidable. Hidden critters are unseen
--   unless revealed (RevealedUntil, Whistle), exactly like the HideSpot rules. Peripheral notice is slower than
--   centre notice; far is slower than near. C13: the target's species stealth stat scales the fill speed
--   (Formulas.speciesDetectionMult = 1 / stealth: Hamster 0.93x, Red Panda 1.10x).
--   Crimes (Bandits in Crumbton only): a grab, an attack or a hold-up in the last Vision.CrimeWindow s, or carrying
--   stolen snacks with Heat. A seen crime fills the per-target meter "?" -> "!" (alert). Alerted viewers keep
--   tracking the target while it is in sight (crime or not); out of sight for Vision.LoseSightAfter s -> "Searching"
--   the last known spot for Vision.SearchTime s -> lost (meter reset).
-- Client-visible attributes on the viewer model (only written on change, 0.1 steps):
--   Suspicion (number 0..1, highest meter), SuspectId (number, UserId of that target, 0 = none),
--   VisionState ("Idle" | "Suspicious" | "Alerted" | "Searching").
-- Signals: Spotted {viewer, actor?, target, position, profile} when a meter reaches "!";
--          Lost {viewer, actor?, target, profile} when an alert is given up.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")

local Shared = ReplicatedStorage.Shared
local Vision = require(Shared.Config.Vision)
local Formulas = require(Shared.Formulas)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local PickupService = require(script.Parent.PickupService)
local CombatService = require(script.Parent.CombatService)

export type VisionEvent = { viewer: Model, actor: Player?, target: Player, position: Vector3, profile: string }

type Alert = { lastPos: Vector3, lastSeenT: number, firstT: number, reported: boolean }
type Viewer = {
	model: Model,
	actor: Player?,          -- bot proxy for bot Rangers, nil for townsfolk
	profileName: string,
	profile: Vision.Profile,
	meters: { [Player]: number },
	alerts: { [Player]: Alert },
	seen: { [Player]: boolean },   -- sight result of the last tick (cheap "sees now" for brains)
	shownSusp: number, shownId: number, shownState: string,
}

local VisionService = {}

local Spotted: Util.Signal<VisionEvent> = Util.signal()
local Lost: Util.Signal<VisionEvent> = Util.signal()
VisionService.Spotted = Spotted
VisionService.Lost = Lost

local viewers: { [Model]: Viewer } = {}
local lastCrimeT: { [Player]: number } = {}
local started = false

local function now(): number
	return Util.now()
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

------------------------------------------------------------------ crimes
function VisionService.noteCrime(player: Player)
	lastCrimeT[player] = now()
end

-- Is `player` doing something a witness would call stealing, right now?
function VisionService.isCrime(player: Player): boolean
	if Util.team(player) ~= "Bandit" then
		return false
	end
	local root = Util.getRoot(player)
	if not root or not Util.isCity(root.Position) then
		return false
	end
	if now() - (lastCrimeT[player] or -math.huge) <= Vision.CrimeWindow then
		return true
	end
	return Util.numAttr(player, "CarryValue", 0) > 0 and Util.numAttr(player, "HeatPts", 0) >= Vision.CarryHeatPtsMin
end

------------------------------------------------------------------ sight
local blockerCache: { Instance } = {}
local blockerDirty = true

local function blockers(): { Instance }
	if blockerDirty then
		blockerDirty = false
		table.clear(blockerCache)
		for _, tag in Vision.BlockerTags do
			for _, inst in CollectionService:GetTagged(tag) do
				table.insert(blockerCache, inst)
			end
		end
	end
	return blockerCache
end

local function eyeOf(model: Model): (Vector3?, Vector3?)
	local head = model:FindFirstChild("Head")
	local root = model.PrimaryPart or model:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return nil, nil
	end
	local eye = if head and head:IsA("BasePart") then head.Position else root.Position + Vector3.new(0, 1.5, 0)
	return eye, root.CFrame.LookVector
end

local function rayExclude(viewerModel: Model): { Instance }
	local exclude = Util.characters()
	table.insert(exclude, viewerModel)
	table.insert(exclude, PickupService.runtimeFolder())
	for _, name in { "RuntimeTownsfolk", "RuntimeNpcs" } do
		local f = workspace:FindFirstChild(name)
		if f then
			table.insert(exclude, f)
		end
	end
	return exclude
end

local function losClear(viewerModel: Model, from: Vector3, to: Vector3): boolean
	local dir = to - from
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = rayExclude(viewerModel)
	params.RespectCanCollide = true
	if workspace:Raycast(from, dir, params) then
		return false
	end
	local list = blockers()
	if #list > 0 then
		local inc = RaycastParams.new()
		inc.FilterType = Enum.RaycastFilterType.Include
		inc.FilterDescendantsInstances = list
		inc.RespectCanCollide = false
		if workspace:Raycast(from, dir, inc) then
			return false
		end
	end
	return true
end

-- (seen, weight): weight 0..1 is the notice speed multiplier (centre/periphery x near/far).
local function sight(v: Viewer, target: Player): (boolean, number)
	local st = Util.strAttr(target, "CritterState", "Free")
	if st == "KO" or st == "InPen" or st == "Traveling" then
		return false, 0
	end
	if st == "Hidden" and Util.numAttr(target, "RevealedUntil", 0) <= now() then
		return false, 0   -- in a bush / bin: unseen unless a Whistle revealed them (HideSpot rules)
	end
	local tr = Util.getRoot(target)
	local eye, look = eyeOf(v.model)
	if not tr or not eye or not look then
		return false, 0
	end
	local p = v.profile
	local to = tr.Position + Vector3.new(0, 1.2, 0)
	local d = to - eye
	local dist = d.Magnitude
	if dist > p.range then
		return false, 0
	end
	local weight = 1
	local fd, fl = flat(d), flat(look)
	if fd.Magnitude > 0.1 and fl.Magnitude > 0.1 then
		local angle = math.deg(math.acos(math.clamp(fl.Unit:Dot(fd.Unit), -1, 1)))
		if angle > p.coneDeg / 2 then
			if dist > p.hearRange then
				return false, 0
			end
			weight = p.peripheralRate
		elseif angle > p.centreDeg / 2 then
			local k = (angle - p.centreDeg / 2) / math.max(p.coneDeg / 2 - p.centreDeg / 2, 1)
			weight = 1 + (p.peripheralRate - 1) * k
		end
	end
	if not losClear(v.model, eye, to) then
		return false, 0
	end
	weight *= 1 + (p.farFactor - 1) * (dist / p.range)
	return true, weight
end

-- Fresh sight check (brains / hold-up rules). Ignores crimes.
function VisionService.canSee(viewerModel: Model, target: Player): boolean
	local v = viewers[viewerModel]
	if not v then
		return false
	end
	local seen = sight(v, target)
	return seen
end

------------------------------------------------------------------ registry
function VisionService.register(model: Model, profileName: string, actor: Player?)
	local profile = Vision.Profiles[profileName]
	assert(profile, "VisionService: unknown profile " .. profileName)
	local v = viewers[model]
	if v then
		v.profileName, v.profile, v.actor = profileName, profile, actor
		return
	end
	viewers[model] = {
		model = model, actor = actor, profileName = profileName, profile = profile,
		meters = {}, alerts = {}, seen = {}, shownSusp = -1, shownId = -1, shownState = "",
	}
end

function VisionService.unregister(model: Model)
	local v = viewers[model]
	if not v then
		return
	end
	viewers[model] = nil
	if model.Parent then
		model:SetAttribute("Suspicion", 0)
		model:SetAttribute("SuspectId", 0)
		model:SetAttribute("VisionState", "Idle")
	end
end

-- Alert state of a viewer on target: "Alerted" (in sight within LoseSightAfter), "Searching", or nil.
function VisionService.alertState(viewerModel: Model, target: Player): string?
	local v = viewers[viewerModel]
	local a = v and v.alerts[target]
	if not a then
		return nil
	end
	return if now() - a.lastSeenT <= Vision.LoseSightAfter then "Alerted" else "Searching"
end

function VisionService.isAlerted(viewerModel: Model, target: Player): boolean
	return VisionService.alertState(viewerModel, target) ~= nil
end

-- Target the viewer is most alerted on (latest seen), its last known spot and when it was last seen.
function VisionService.alertOf(viewerModel: Model): (Player?, Vector3?, number)
	local v = viewers[viewerModel]
	if not v then
		return nil, nil, 0
	end
	local best: Player?, bestA: Alert? = nil, nil
	for target, a in v.alerts do
		if target.Parent and (not bestA or a.lastSeenT > bestA.lastSeenT) then
			best, bestA = target, a
		end
	end
	if best and bestA then
		return best, bestA.lastPos, bestA.lastSeenT
	end
	return nil, nil, 0
end

-- Did the viewer see the target on its last vision tick?
function VisionService.seesNow(viewerModel: Model, target: Player): boolean
	local v = viewers[viewerModel]
	return v ~= nil and v.seen[target] == true
end

-- A brain that still sees its alerted target (e.g. a chasing bot Ranger with the target behind it) refreshes it.
function VisionService.touch(viewerModel: Model, target: Player, pos: Vector3)
	local v = viewers[viewerModel]
	local a = v and v.alerts[target]
	if a then
		a.lastSeenT = now()
		a.lastPos = pos
	end
end

function VisionService.clearAlert(viewerModel: Model, target: Player)
	local v = viewers[viewerModel]
	if v then
		v.alerts[target] = nil
		v.meters[target] = nil
	end
end

-- A townsfolk call: the nearest bot Ranger (within Vision.ReportRange) gets the target as a reported alert
-- (it heads to `pos` and searches; normal sight then takes over). Returns the bot Ranger's model, if any.
function VisionService.report(target: Player, pos: Vector3): Model?
	local best: Viewer? = nil
	local bestD = Vision.ReportRange
	for model, v in viewers do
		if v.profileName ~= "Ranger" or not v.actor or Util.team(v.actor) ~= "Ranger" then
			continue
		end
		if next(v.alerts) ~= nil then
			continue   -- busy
		end
		local root = model.PrimaryPart
		if root then
			local d = (root.Position - pos).Magnitude
			if d < bestD then
				best, bestD = v, d
			end
		end
	end
	if not best then
		return nil
	end
	local t = now()
	-- lastSeenT is set so the alert is already "Searching" (go to the spot) but not yet given up.
	best.alerts[target] = { lastPos = pos, lastSeenT = t - Vision.LoseSightAfter - 0.01, firstT = t, reported = true }
	best.meters[target] = 1
	Spotted.fire({ viewer = best.model, actor = best.actor, target = target, position = pos, profile = "Ranger" })
	return best.model
end

------------------------------------------------------------------ tick
local function realPlayerNear(pos: Vector3, range: number): boolean
	for _, plr in Players:GetPlayers() do
		local r = Util.getRoot(plr)
		if r and (r.Position - pos).Magnitude <= range then
			return true
		end
	end
	return false
end

local function syncBotRangers()
	local live: { [Model]: boolean } = {}
	for _, bot in Actor.bots() do
		local char = bot.Character
		if char and char:IsA("Model") and char.Parent and Util.team(bot) == "Ranger" then
			live[char] = true
			if not viewers[char] then
				VisionService.register(char, "Ranger", bot)
			end
		end
	end
	for model, v in viewers do
		if v.profileName == "Ranger" and v.actor and not live[model] then
			VisionService.unregister(model)
		end
	end
end

local function publish(v: Viewer)
	local best, bestId = 0, 0
	local state = "Idle"
	local t = now()
	for target, a in v.alerts do
		bestId = target.UserId
		best = 1
		state = if t - a.lastSeenT <= Vision.LoseSightAfter then "Alerted" else "Searching"
		if state == "Alerted" then
			break
		end
	end
	if best < 1 then
		for target, m in v.meters do
			if m > best then
				best, bestId = m, target.UserId
			end
		end
		if best > 0 then
			state = "Suspicious"
		end
	end
	local shown = math.floor(best * 10 + 0.5) / 10
	local m = v.model
	if shown ~= v.shownSusp then
		v.shownSusp = shown
		m:SetAttribute("Suspicion", shown)
	end
	if bestId ~= v.shownId then
		v.shownId = bestId
		m:SetAttribute("SuspectId", bestId)
	end
	if state ~= v.shownState then
		v.shownState = state
		m:SetAttribute("VisionState", state)
	end
end

local function stepViewer(v: Viewer, dt: number, candidates: { Player })
	local t = now()
	local p = v.profile
	local root = v.model.PrimaryPart
	if not root then
		return
	end
	local vst = if v.actor then Util.strAttr(v.actor, "CritterState", "Free") else "Free"
	if vst ~= "Free" and vst ~= "Safe" and vst ~= "Immune" then
		table.clear(v.seen)   -- a KO'd / bubbled bot Ranger sees nothing
		return
	end
	local heldUp = v.model:GetAttribute("HeldUp") == true
	table.clear(v.seen)
	for _, target in candidates do
		if target == v.actor then
			continue
		end
		local tr = Util.getRoot(target)
		if not tr or (tr.Position - root.Position).Magnitude > p.range + 5 then
			-- far away: alerts age out, meters drain
			local m = v.meters[target]
			if m and not v.alerts[target] then
				m -= p.decay * dt
				v.meters[target] = if m > 0 then m else nil
			end
		else
			local crime = VisionService.isCrime(target)
			local m = v.meters[target] or 0
			local a = v.alerts[target]
			if not crime and m <= 0 and not a then
				continue
			end
			local seen, weight = sight(v, target)
			v.seen[target] = seen or nil
			if a then
				if seen then
					a.lastSeenT = t
					a.lastPos = tr.Position
					a.reported = false
				end
			elseif seen and crime and not heldUp then
				m += dt / p.fillTime * weight * Formulas.speciesDetectionMult(target:GetAttribute("Species") :: any)
				if m >= 1 then
					v.meters[target] = 1
					v.alerts[target] = { lastPos = tr.Position, lastSeenT = t, firstT = t, reported = false }
					if v.profileName == "Ranger" then
						Util.toast(target, "ranger_spotted")   -- bots are skipped by Util.fireClient
					end
					Spotted.fire({ viewer = v.model, actor = v.actor, target = target, position = tr.Position,
						profile = v.profileName })
				else
					v.meters[target] = m
				end
			else
				m -= p.decay * dt
				v.meters[target] = if m > 0 then m else nil
			end
		end
	end
	-- give up alerts
	for target, a in v.alerts do
		local gone = not target.Parent or Util.strAttr(target, "CritterState", "Free") == "InPen"
			or Util.team(target) ~= "Bandit"
		if gone or t - a.lastSeenT > Vision.LoseSightAfter + Vision.SearchTime then
			v.alerts[target] = nil
			v.meters[target] = nil
			Lost.fire({ viewer = v.model, actor = v.actor, target = target, position = a.lastPos, profile = v.profileName })
		end
	end
	publish(v)
end

local function tick(dt: number)
	syncBotRangers()
	local candidates: { Player } = {}
	for _, plr in Actor.all() do
		if Util.team(plr) == "Bandit" then
			table.insert(candidates, plr)
		end
	end
	for model, v in viewers do
		if not model.Parent then
			viewers[model] = nil
			continue
		end
		local root = model.PrimaryPart
		if not root then
			continue
		end
		-- Townsfolk sleep when no real player is near (nobody to witness for them); bot Rangers always look
		-- (they also police bot Bandits), unless busy with an alert.
		if v.actor == nil and next(v.alerts) == nil and not realPlayerNear(root.Position, v.profile.range + Vision.SleepMargin) then
			if v.shownSusp ~= 0 then
				table.clear(v.meters)
				publish(v)
			end
			continue
		end
		local ok, err = pcall(stepViewer, v, dt, candidates)
		if not ok then
			warn("[VisionService] " .. model.Name .. ": " .. tostring(err))
		end
	end
end

------------------------------------------------------------------ lifecycle
function VisionService.init()
	for _, tag in Vision.BlockerTags do
		CollectionService:GetInstanceAddedSignal(tag):Connect(function()
			blockerDirty = true
		end)
		CollectionService:GetInstanceRemovedSignal(tag):Connect(function()
			blockerDirty = true
		end)
	end
	PickupService.Grabbed.connect(function(ev: PickupService.PickupEvent)
		if ev.player and ev.reason == "Grab" and Util.isCity(ev.position) then
			VisionService.noteCrime(ev.player)
		end
	end)
	CombatService.Damaged.connect(function(ev: CombatService.DamageEvent)
		if ev.attacker then
			VisionService.noteCrime(ev.attacker)
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		lastCrimeT[player] = nil
		for _, v in viewers do
			v.meters[player] = nil
			v.alerts[player] = nil
			v.seen[player] = nil
		end
	end)
end

-- BotService hook (CONTRACTS §8d #17 / §8g): a bot Ranger may start on a REAL player only while it is alerted on
-- that player (it SAW a crime, or a townsfolk call reported them). Everything else stays passive.
-- Townsfolk reports send the reporting-range bot Ranger to the last known spot.
local function hookBots()
	local mod = script.Parent:FindFirstChild("BotService")
	if not mod then
		return
	end
	local ok, BotService: any = pcall(require, mod)
	if not ok or type(BotService) ~= "table" then
		return
	end
	BotService.canTargetRealPlayer = function(bot: Player, player: Player): boolean
		local char = bot.Character
		return char ~= nil and VisionService.isAlerted(char, player)
	end
	Spotted.connect(function(ev: VisionEvent)
		local actor = ev.actor
		if ev.profile ~= "Ranger" or not actor then
			return
		end
		if type(BotService.dispatchRanger) == "function" then
			BotService.dispatchRanger(actor, ev.target, ev.position)
		end
	end)
end

function VisionService.start()
	if started then
		return
	end
	started = true
	task.defer(hookBots)
	local acc = 0
	local interval = 1 / Vision.TickHz
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc >= interval then
			local step = acc
			acc = 0
			tick(step)
		end
	end)
end

-- Studio/debug: viewer summary.
function VisionService.debugList(): { any }
	local out: { any } = {}
	for model, v in viewers do
		local target, pos = VisionService.alertOf(model)
		table.insert(out, { name = model.Name, profile = v.profileName, state = v.shownState, susp = v.shownSusp,
			target = if target then target.Name else "", pos = pos })
	end
	return out
end

return VisionService
