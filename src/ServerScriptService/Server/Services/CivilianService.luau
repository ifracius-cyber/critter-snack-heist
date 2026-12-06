--!strict
-- CivilianService (SPEC §12.2, CONTRACTS §8g): AI townsfolk in Crumbton.
--   Tenants: daily routine between their home door (HomeDoor marker) and parks / shops / cart corners (Hangout,
--   CartSpot). While home they are "inside" (body parked in ServerStorage, no simulation) and their window light
--   (HomeLight with the same HomeId) is on.
--   Workers: bakers / cashiers / shopkeepers / truck cooks stationed at WorkSpot markers inside the heist zones,
--   looping between nearby stations with a short idle work beat at each.
--   Both see with VisionService (profiles Tenant / Worker). A seen crime ("!") starts the "calling the Rangers"
--   meter (Civilians.Call.Seconds); when it completes: +Heat on the Bandit, a radar Alarm blip for Ranger players,
--   the nearest free bot Ranger is sent to the spot (VisionService.report), "!" bubble, toast to the Bandit.
--   Held up (HoldUpService, model attr HeldUp): frozen, paws up, the call meter drains and is blocked; calling may
--   resume Civilians/HoldUp ResumeDelay s after release (model attr CallResumeAt).
-- Townsfolk are NOT players: not in Actor.all(), never attackable, never counted for the Ranger cap or auto-fill.
-- Bodies: NpcBody.build(appearanceId) (Blender bodies swap in by id). Capped by MaxTenants / MaxWorkers.
-- Client-visible model attributes (workspace.RuntimeTownsfolk.<Name>):
--   IsTownsfolk (true), NpcKind ("Tenant" | "Worker"), NpcRole (string), NpcName (string), Team ("Townsfolk"),
--   CallMeter (0..1, 0.1 steps), AlertUntil (server time, "!" bubble), HeldUp (bool), HeldBy (UserId),
--   CallResumeAt (server time), PawsUp (bool), SpeechText (string) + SpeechUntil (server time)
--   + VisionService's Suspicion / SuspectId / VisionState.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local PathfindingService = game:GetService("PathfindingService")

local Shared = ReplicatedStorage.Shared
local Civilians = require(Shared.Config.Civilians)
local Critters = require(Shared.Config.Critters)
local PlaceRole = require(Shared.PlaceRole)
local Util = require(script.Parent.Parent.Util)
local NpcBody = require(script.Parent.Parent.NpcBody)
local VisionService = require(script.Parent.VisionService)
local HeatService = require(script.Parent.HeatService)
local RangerService = require(script.Parent.RangerService)
local TelemetryService = require(script.Parent.TelemetryService)

export type CallEvent = { npc: Model, target: Player, position: Vector3, ranger: Model? }

type Npc = {
	id: number, kind: string, role: string, name: string, look: string,
	model: Model, hum: Humanoid, root: BasePart,
	-- tenant
	homeId: string?, door: BasePart?, lights: { Instance }, inside: boolean, legsLeft: number,
	-- worker
	zoneId: string?, spots: { BasePart }, spotIdx: number,
	-- movement
	phase: string, goal: Vector3?, wps: { Vector3 }?, wpIdx: number, legT: number, waitUntil: number,
	pathPending: boolean, facing: Vector3?, progressPos: Vector3?, stuckLegs: number,
	-- calling
	callMeter: number, callCooldownUntil: number, shownCall: number,
	lastThink: number, walk: AnimationTrack?, idle: AnimationTrack?, anim: any?,
}

local CivilianService = {}

local Called: Util.Signal<CallEvent> = Util.signal()
CivilianService.Called = Called

local npcs: { Npc } = {}
local byModel: { [Model]: Npc } = {}
local robin = 1
local pathTokens = Civilians.MaxPathComputesPerSec
local pathTokenT = os.clock()
local nameIdx = 0
local started = false


local function now(): number
	return Util.now()
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function randRange(r: { number }): number
	return r[1] + math.random() * (r[2] - r[1])
end

local function runtimeFolder(): Folder
	local f = workspace:FindFirstChild(Civilians.RuntimeFolder)
	if f and f:IsA("Folder") then
		return f :: Folder
	end
	local nf = Instance.new("Folder")
	nf.Name = Civilians.RuntimeFolder
	nf.Parent = workspace
	return nf
end

local function parkFolder(): Folder
	local f = ServerStorage:FindFirstChild("TownsfolkInside")
	if f and f:IsA("Folder") then
		return f :: Folder
	end
	local nf = Instance.new("Folder")
	nf.Name = "TownsfolkInside"
	nf.Parent = ServerStorage
	return nf
end

local function partsTagged(tag: string): { BasePart }
	local out: { BasePart } = {}
	for _, inst in Util.tagged(tag) do
		if inst:IsA("BasePart") then
			table.insert(out, inst)
		end
	end
	return out
end

local function realPlayerNear(pos: Vector3, range: number): boolean
	for _, plr in Players:GetPlayers() do
		local r = Util.getRoot(plr)
		if r and (r.Position - pos).Magnitude <= range then
			return true
		end
	end
	return false
end

local function nextName(): string
	nameIdx += 1
	local list = Civilians.Names
	local base = list[((nameIdx - 1) % #list) + 1]
	return if nameIdx > #list then base .. " " .. math.ceil(nameIdx / #list) else base
end

------------------------------------------------------------------ lights
local function setLights(n: Npc, on: boolean)
	for _, inst in n.lights do
		inst:SetAttribute("LightOn", on)
		for _, d in inst:GetDescendants() do
			if d:IsA("Light") then
				d.Enabled = on
			end
		end
		if inst:IsA("Light") then
			inst.Enabled = on
		end
	end
end

------------------------------------------------------------------ movement
local function stop(n: Npc)
	n.goal = nil
	n.wps = nil
	n.hum:MoveTo(n.root.Position)
end

local function face(n: Npc, at: Vector3)
	local p = n.root.Position
	local d = flat(at - p)
	if d.Magnitude > 0.1 then
		n.root.CFrame = CFrame.lookAt(p, p + d)
	end
end

local function takeToken(): boolean
	local t = os.clock()
	pathTokens = math.min(Civilians.MaxPathComputesPerSec, pathTokens + (t - pathTokenT) * Civilians.MaxPathComputesPerSec)
	pathTokenT = t
	if pathTokens >= 1 then
		pathTokens -= 1
		return true
	end
	return false
end

local function setGoal(n: Npc, goal: Vector3)
	if n.goal ~= goal then
		n.stuckLegs = 0
	end
	n.progressPos = n.root.Position
	n.goal = goal
	n.wps = nil
	n.wpIdx = 1
	n.legT = now()
	if takeToken() and not n.pathPending then
		n.pathPending = true
		local start = n.root.Position
		task.spawn(function()
			local path = PathfindingService:CreatePath({ AgentRadius = 1.5, AgentHeight = 5, AgentCanJump = false,
				WaypointSpacing = 8 })
			local ok = pcall(function()
				path:ComputeAsync(start, goal)
			end)
			n.pathPending = false
			if ok and path.Status == Enum.PathStatus.Success and n.goal == goal then
				local list: { Vector3 } = {}
				for _, wp in path:GetWaypoints() do
					table.insert(list, wp.Position)
				end
				n.wps = list
				n.wpIdx = math.min(2, #list)
			end
		end)
	end
end

-- Walk toward n.goal; true when arrived.
local function walk(n: Npc): boolean
	local goal = n.goal
	if not goal then
		return true
	end
	local pos = n.root.Position
	if flat(goal - pos).Magnitude <= Civilians.ArriveDist then
		stop(n)
		return true
	end
	-- Stuck check: less than 4 studs of progress in MoveTimeout s -> re-plan; third time in a row -> hop to the
	-- goal (rare; keeps routines alive on the unfinished map).
	if now() - n.legT > Civilians.MoveTimeout then
		local moved = flat(pos - (n.progressPos or pos)).Magnitude
		n.progressPos = pos
		if moved < 4 then
			n.stuckLegs += 1
			if n.stuckLegs >= 3 then
				n.stuckLegs = 0
				n.root.CFrame = CFrame.new(goal + Vector3.new(0, 3, 0))
				stop(n)
				return true
			end
			setGoal(n, goal)   -- re-plan (also resets legT)
			return false
		end
		n.stuckLegs = 0
		n.legT = now()
	end
	local wps = n.wps
	local step = goal
	if wps and #wps > 0 then
		while n.wpIdx < #wps and flat(wps[n.wpIdx] - pos).Magnitude < 3 do
			n.wpIdx += 1
		end
		step = wps[n.wpIdx]
	end
	n.hum:MoveTo(step)
	return false
end

------------------------------------------------------------------ animation
local function animate(n: Npc)
	local a = n.anim
	if a then
		if n.model:GetAttribute("PawsUp") then
			return
		end
		local speed = flat(n.root.AssemblyLinearVelocity).Magnitude
		if speed > 1 then
			a:setLoco("walk", speed)
		else
			local work = n.model:GetAttribute("Working") and Critters.WorkIdle[n.model:GetAttribute("Role") :: any]
			a:setLoco(if work and a:track(work) then work else "idle")
		end
		return
	end
	local walkT, idleT = n.walk, n.idle
	if not walkT or not idleT then
		return
	end
	local speed = flat(n.root.AssemblyLinearVelocity).Magnitude
	if speed > 1 then
		if not walkT.IsPlaying then
			idleT:Stop(0.2)
			walkT:Play(0.2)
		end
	elseif not idleT.IsPlaying then
		walkT:Stop(0.2)
		idleT:Play(0.2)
	end
end

------------------------------------------------------------------ spawn
local function makeBody(n: Npc, at: Vector3): boolean
	local model = NpcBody.build(n.look, n.name)
	if not model then
		return false
	end
	model:SetAttribute("IsTownsfolk", true)
	model:SetAttribute("NpcKind", n.kind)
	model:SetAttribute("NpcRole", n.role)
	model:SetAttribute("NpcName", n.name)
	model:SetAttribute("Team", "Townsfolk")
	model:SetAttribute("CallMeter", 0)
	model:SetAttribute("HeldUp", false)
	model:SetAttribute("HeldBy", 0)
	model:SetAttribute("CallResumeAt", 0)
	local hum = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.WalkSpeed = if n.kind == "Worker" then Civilians.WorkWalkSpeed else Civilians.WalkSpeed
	local root = (model.PrimaryPart or model:FindFirstChild("HumanoidRootPart")) :: BasePart
	model.PrimaryPart = root
	model:PivotTo(CFrame.new(at + Vector3.new(0, 3, 0)))
	model.Parent = runtimeFolder()
	pcall(function()
		root:SetNetworkOwner(nil)
	end)
	n.model, n.hum, n.root = model, hum, root
	n.anim = NpcBody.anim(model)   -- critter clips, or Roblox default walk/idle on placeholder rigs
	byModel[model] = n
	VisionService.register(model, n.kind, nil)
	return true
end

local function newNpc(kind: string, role: string, look: string): Npc
	local n: Npc = {
		id = #npcs + 1, kind = kind, role = role, name = nextName(), look = look,
		model = nil :: any, hum = nil :: any, root = nil :: any,
		homeId = nil, door = nil, lights = {}, inside = false, legsLeft = 0,
		zoneId = nil, spots = {}, spotIdx = 1,
		phase = "Start", goal = nil, wps = nil, wpIdx = 1, legT = now(), waitUntil = 0,
		pathPending = false, facing = nil, progressPos = nil, stuckLegs = 0,
		callMeter = 0, callCooldownUntil = 0, shownCall = -1,
		lastThink = now(), walk = nil, idle = nil,
	}
	return n
end

local function setCallMeter(n: Npc, v: number)
	n.callMeter = math.clamp(v, 0, 1)
	local shown = math.floor(n.callMeter * 10 + 0.5) / 10
	if shown ~= n.shownCall then
		n.shownCall = shown
		n.model:SetAttribute("CallMeter", shown)
	end
end

local function say(n: Npc, text: string, seconds: number)
	n.model:SetAttribute("SpeechText", text)
	n.model:SetAttribute("SpeechUntil", now() + seconds)
end
CivilianService.say = function(model: Model, text: string, seconds: number)
	local n = byModel[model]
	if n then
		say(n, text, seconds)
	end
end

------------------------------------------------------------------ calling the Rangers
local function doCall(n: Npc, target: Player, pos: Vector3)
	local t = now()
	setCallMeter(n, 0)
	n.callCooldownUntil = t + Civilians.Call.Cooldown
	n.model:SetAttribute("AlertUntil", t + Civilians.Call.AlertSeconds)
	say(n, "Rangers! Over here!", 2.5)
	HeatService.add(target, Civilians.Call.Heat)
	RangerService.addBlip(target.UserId, pos, "Alarm", t + Civilians.Call.BlipSeconds, Civilians.Call.BlipRadius)
	local ranger = VisionService.report(target, pos)
	Util.toast(target, "townsfolk_called", { name = n.name })
	VisionService.clearAlert(n.model, target)
	TelemetryService.log("TownsfolkCall", { npc = n.name, kind = n.kind, target = target.UserId,
		ranger = if ranger then ranger.Name else "" })
	Called.fire({ npc = n.model, target = target, position = pos, ranger = ranger })
end

-- Returns true when calling logic owns this tick (NPC stands still).
local function callBrain(n: Npc, dt: number): boolean
	local t = now()
	local m = n.model
	if m:GetAttribute("HeldUp") == true then
		stop(n)
		setCallMeter(n, n.callMeter - Civilians.Call.Drain * dt)
		local holder = Util.numAttr(m, "HeldBy", 0)
		for _, plr in Players:GetPlayers() do
			if plr.UserId == holder then
				local r = Util.getRoot(plr)
				if r then
					face(n, r.Position)
				end
			end
		end
		return true
	end
	local target, pos = VisionService.alertOf(m)
	local resumeAt = Util.numAttr(m, "CallResumeAt", 0)
	if target and pos and t >= n.callCooldownUntil and Util.team(target) == "Bandit" then
		stop(n)
		face(n, pos)
		if t >= resumeAt then
			setCallMeter(n, n.callMeter + dt / Civilians.Call.Seconds)
			if n.callMeter >= 1 then
				doCall(n, target, pos)
			end
		end
		return true
	end
	if n.callMeter > 0 then
		setCallMeter(n, n.callMeter - Civilians.Call.Drain * dt)
	end
	return false
end

------------------------------------------------------------------ routines
local function hangoutGoal(): Vector3?
	local list = partsTagged(Civilians.Tags.Hangout)
	for _, p in partsTagged(Civilians.Tags.CartSpot) do
		table.insert(list, p)
	end
	if #list == 0 then
		return nil
	end
	local p = list[math.random(1, #list)]
	local off = Vector3.new(math.random(-4, 4), 0, math.random(-4, 4))
	return p.Position + off
end

local function goInside(n: Npc)
	n.inside = true
	stop(n)
	VisionService.unregister(n.model)
	n.model.Parent = parkFolder()
	setLights(n, true)
	n.phase = "Home"
	n.waitUntil = now() + randRange(Civilians.HomeStay)
end

local function goOutside(n: Npc)
	local door = n.door
	if not door then
		return
	end
	n.inside = false
	setLights(n, false)
	n.model:PivotTo(door.CFrame * CFrame.new(0, 3, -3))
	n.model.Parent = runtimeFolder()
	pcall(function()
		n.root:SetNetworkOwner(nil)
	end)
	VisionService.register(n.model, n.kind, nil)
	n.legsLeft = math.random(Civilians.Legs[1], Civilians.Legs[2])
	n.phase = "Out"
	n.waitUntil = 0
end

local function tenantBrain(n: Npc)
	local t = now()
	if n.phase == "Home" then
		if t >= n.waitUntil then
			goOutside(n)
		end
		return
	end
	if n.phase == "Start" then
		n.legsLeft = math.random(Civilians.Legs[1], Civilians.Legs[2])
		n.phase = "Out"
	end
	if n.phase == "Out" then
		if t < n.waitUntil then
			return   -- hanging out
		end
		if n.legsLeft <= 0 then
			n.phase = "GoingHome"
			if n.door then
				setGoal(n, (n.door :: BasePart).Position)
			end
			return
		end
		local g = hangoutGoal()
		if g then
			n.legsLeft -= 1
			n.phase = "Walking"
			setGoal(n, g)
		else
			n.legsLeft = 0
		end
		return
	end
	if n.phase == "Walking" then
		if walk(n) then
			n.phase = "Out"
			n.waitUntil = t + randRange(Civilians.HangoutStay)
		end
		return
	end
	if n.phase == "GoingHome" then
		if not n.goal and n.door then
			setGoal(n, (n.door :: BasePart).Position)
		end
		if walk(n) then
			goInside(n)
		end
	end
end

local function workerBrain(n: Npc)
	local t = now()
	if #n.spots == 0 then
		return
	end
	if n.phase == "Start" or n.phase == "Walking" then
		if n.phase == "Start" then
			n.phase = "Walking"
			setGoal(n, n.spots[n.spotIdx].Position)
		end
		if walk(n) then
			n.phase = "Working"
			n.waitUntil = t + randRange(Civilians.WorkIdle)
			local spot = n.spots[n.spotIdx]
			face(n, spot.Position + spot.CFrame.LookVector * 4)
			n.model:SetAttribute("Working", true)
		end
		return
	end
	if n.phase == "Working" and t >= n.waitUntil then
		n.model:SetAttribute("Working", false)
		if #n.spots > 1 then
			local nextIdx = n.spotIdx
			while nextIdx == n.spotIdx do
				nextIdx = math.random(1, #n.spots)
			end
			n.spotIdx = nextIdx
		end
		n.phase = "Walking"
		setGoal(n, n.spots[n.spotIdx].Position)
	end
end

local function think(n: Npc)
	local t = now()
	local dt = math.min(t - n.lastThink, 1)
	n.lastThink = t
	if n.inside then
		tenantBrain(n)
		return
	end
	if not n.model.Parent then
		return
	end
	animate(n)
	if not realPlayerNear(n.root.Position, Civilians.SleepRange) and n.model:GetAttribute("HeldUp") ~= true then
		if n.goal then
			stop(n)
			n.goal = nil
			if n.phase == "Walking" or n.phase == "GoingHome" then
				n.phase = if n.kind == "Tenant" then (if n.phase == "GoingHome" then "GoingHome" else "Out") else "Start"
			end
		end
		return   -- asleep: nobody near enough to see
	end
	if callBrain(n, dt) then
		return
	end
	if n.kind == "Tenant" then
		tenantBrain(n)
	else
		workerBrain(n)
	end
end

local function tick()
	local count = #npcs
	if count == 0 then
		return
	end
	for _ = 1, math.min(count, Civilians.MaxBrainsPerTick) do
		if robin > #npcs then
			robin = 1
		end
		local n = npcs[robin]
		robin += 1
		local ok, err = pcall(think, n)
		if not ok then
			warn("[CivilianService] " .. n.name .. ": " .. tostring(err))
		end
	end
end

------------------------------------------------------------------ population
local function spawnAll()
	-- Workers: WorkSpot markers grouped by ZoneId.
	local byZone: { [string]: { BasePart } } = {}
	for _, spot in partsTagged(Civilians.Tags.WorkSpot) do
		local z = Util.strAttr(spot, "ZoneId", "")
		if z ~= "" then
			byZone[z] = byZone[z] or {}
			table.insert(byZone[z], spot)
		end
	end
	local workers = 0
	local zoneIds: { string } = {}
	for z in byZone do
		table.insert(zoneIds, z)
	end
	table.sort(zoneIds)
	local perZone = math.max(1, math.floor(Civilians.MaxWorkers / math.max(#zoneIds, 1)))
	for _, z in zoneIds do
		local spots = byZone[z]
		table.sort(spots, function(a: BasePart, b: BasePart): boolean
			return a.Name < b.Name
		end)
		local roles = Civilians.WorkerRoles[z] or { "Cashier" }
		for i = 1, math.min(perZone, #spots) do
			if workers >= Civilians.MaxWorkers then
				break
			end
			local primary = spots[i]
			local role = Util.strAttr(primary, "Role", roles[((i - 1) % #roles) + 1])
			local n = newNpc("Worker", role, Civilians.WorkerLooks[role] or "worker_cashier")
			n.zoneId = z
			for _, s in spots do
				if (s.Position - primary.Position).Magnitude <= Civilians.WorkWander then
					table.insert(n.spots, s)
				end
			end
			n.spotIdx = table.find(n.spots, primary) or 1
			if makeBody(n, primary.Position) then
				table.insert(npcs, n)
				workers += 1
			end
		end
	end
	-- Tenants: one per HomeDoor (capped); lights matched by HomeId.
	local lightsById: { [string]: { Instance } } = {}
	for _, l in Util.tagged(Civilians.Tags.HomeLight) do
		local id = Util.strAttr(l, "HomeId", "")
		lightsById[id] = lightsById[id] or {}
		table.insert(lightsById[id], l)
	end
	local doors = partsTagged(Civilians.Tags.HomeDoor)
	table.sort(doors, function(a: BasePart, b: BasePart): boolean
		return Util.strAttr(a, "HomeId", a.Name) < Util.strAttr(b, "HomeId", b.Name)
	end)
	for i, door in doors do
		if i > Civilians.MaxTenants then
			break
		end
		local looks = Civilians.TenantLooks
		local n = newNpc("Tenant", "Tenant", looks[((i - 1) % #looks) + 1])
		n.homeId = Util.strAttr(door, "HomeId", door.Name)
		n.door = door
		n.lights = lightsById[n.homeId :: string] or {}
		if makeBody(n, (door.CFrame * CFrame.new(0, 0, -3)).Position) then
			table.insert(npcs, n)
			setLights(n, false)
			if i % 2 == 0 then
				goInside(n)
				n.waitUntil = now() + math.random() * Civilians.HomeStay[1]
			end
		end
	end
	print(string.format("[CivilianService] %d workers, %d tenants", workers, #npcs - workers))
end

------------------------------------------------------------------ API
function CivilianService.isTownsfolk(model: Instance?): boolean
	return model ~= nil and model:IsA("Model") and byModel[model :: Model] ~= nil
end

function CivilianService.kindOf(model: Model): string?
	local n = byModel[model]
	return if n then n.kind else nil
end

-- Studio/debug summary.
function CivilianService.list(): { any }
	local out: { any } = {}
	for _, n in npcs do
		table.insert(out, { name = n.name, kind = n.kind, role = n.role, phase = n.phase, inside = n.inside,
			pos = if n.root then n.root.Position else nil, call = n.callMeter, home = n.homeId or "",
			cooldown = math.max(0, n.callCooldownUntil - now()),
			lightOn = if n.lights[1] then n.lights[1]:GetAttribute("LightOn") else nil,
			held = n.model:GetAttribute("HeldUp"), vision = n.model:GetAttribute("VisionState") })
	end
	return out
end

function CivilianService.modelByName(name: string): Model?
	for _, n in npcs do
		if n.name == name then
			return n.model
		end
	end
	return nil
end

-- Studio test: force a tenant home / out now.
function CivilianService.devToggleHome(name: string): string
	for _, n in npcs do
		if n.name == name and n.kind == "Tenant" then
			if n.inside then
				goOutside(n)
			else
				goInside(n)
			end
			return n.phase
		end
	end
	return "not found"
end

function CivilianService.init() end

function CivilianService.start()
	if started or not Civilians.Enabled or PlaceRole.kind ~= "City" then
		return
	end
	started = true
	task.defer(spawnAll)
	local acc = 0
	local interval = 1 / Civilians.TickHz
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc >= interval then
			acc = 0
			tick()
		end
	end)
end

return CivilianService
