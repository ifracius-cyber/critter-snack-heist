--!strict
-- DesertController (client, cosmetic; owner feedback #2 D16, Config/Desert, CONTRACTS §8q). The Hollow only.
-- * Tumbleweeds: Desert.Tumbleweed.Count clones of ReplicatedStorage.Assets.Desert.Tumbleweed (Blender) roll downwind
--   near the camera: speed from workspace.GlobalWind (the weather, §8p), bounce hops, real rolling spin (angle =
--   distance / radius), ground-following by a down ray, a forward ray steers them off walls and props. Spawned
--   upwind on open sand (terrain) with a fade-in, recycled beyond Despawn. One BulkMoveTo per frame.
-- * Sand: grains that skitter and lift off the ground + soft dust wisps, from two emitters on the ground ahead of the
--   camera, rates scaled by the wind. Off under a roof.
-- * Reduced motion (player attr LocalReducedMotion): all off.
-- Runtime instances: workspace.ClientDesert (client-local folder).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Desert = require(ReplicatedStorage.Shared.Config.Desert)
local PlaceRole = require(ReplicatedStorage.Shared.PlaceRole)

local DesertController = {}

type Weed = {
	part: MeshPart,
	r: number,
	pos: Vector3,
	rot: CFrame,
	dev: number,     -- base wander (radians)
	steer: number,   -- extra steer after a bump (radians, relaxes to 0)
	slow: number,    -- speed multiplier after a bump (relaxes to 1)
	phase: number,
	born: number,
	alive: boolean,
}

local player = Players.LocalPlayer
local rng = Random.new()
local folder: Folder
local weeds: { Weed } = {}
local grainFx: ParticleEmitter? = nil
local wispFx: ParticleEmitter? = nil
local fxPart: BasePart? = nil
local lastDir = Vector3.new(0.83, 0, 0.55)
local covered = false
local groundY: number? = nil
local lastSlow = 0

local function rayParams(): RaycastParams
	local p = RaycastParams.new()
	p.FilterType = Enum.RaycastFilterType.Exclude
	local ignore: { Instance } = { folder }
	for _, pl in Players:GetPlayers() do
		if pl.Character then
			table.insert(ignore, pl.Character)
		end
	end
	local cw = Workspace:FindFirstChild("ClientWeather")
	if cw then
		table.insert(ignore, cw)
	end
	p.FilterDescendantsInstances = ignore
	p.IgnoreWater = true
	return p
end
local params: RaycastParams

local function reduced(): boolean
	return player:GetAttribute("LocalReducedMotion") == true
end

local function flatWind(): (Vector3, number)
	local w = Workspace.GlobalWind
	local f = Vector3.new(w.X, 0, w.Z)
	local m = f.Magnitude
	if m > 0.1 then
		lastDir = f.Unit
	end
	return lastDir, m
end

local function hide(w: Weed)
	w.alive = false
	w.part.Transparency = 1
end

-- place a tumbleweed upwind of the camera (or anywhere around it on the first fill)
local function spawn(w: Weed, camPos: Vector3, first: boolean)
	local cfg = Desert.Tumbleweed
	local dir = flatWind()
	local perp = Vector3.yAxis:Cross(dir)
	local along = if first then rng:NextNumber(-cfg.SpawnMax, cfg.SpawnMax) else -rng:NextNumber(cfg.SpawnMin, cfg.SpawnMax)
	local at = camPos + dir * along + perp * rng:NextNumber(-cfg.SpawnSpread, cfg.SpawnSpread)
	local hit = Workspace:Raycast(Vector3.new(at.X, camPos.Y + 60, at.Z), Vector3.new(0, -200, 0), params)
	if not hit or hit.Normal.Y < 0.7 or not hit.Instance:IsA("Terrain") then
		return -- only on open ground (terrain sand); tried again on a later frame
	end
	local scale = rng:NextNumber(cfg.ScaleMin, cfg.ScaleMax)
	local base = w.part:GetAttribute("BaseSize") :: Vector3
	w.part.Size = base * scale
	w.r = (tonumber(w.part:GetAttribute("RollRadius")) or 1.4) * scale
	w.pos = Vector3.new(at.X, hit.Position.Y + w.r, at.Z)
	w.rot = CFrame.Angles(rng:NextNumber(0, 6.28), rng:NextNumber(0, 6.28), 0)
	w.dev = math.rad(rng:NextNumber(-cfg.Wander, cfg.Wander))
	w.steer, w.slow = 0, 1
	w.phase = rng:NextNumber(0, 6.28)
	w.born = os.clock()
	w.alive = true
end

local function stepWeeds(dt: number, camPos: Vector3)
	local cfg = Desert.Tumbleweed
	local dir, mag = flatWind()
	local speed = math.max(cfg.MinSpeed, mag * cfg.SpeedPerWind)
	local k = math.clamp(mag / 9.4, 0.3, 1)
	local now = os.clock()
	local parts: { BasePart } = {}
	local cfs: { CFrame } = {}
	local respawned = false
	for _, w in weeds do
		if not w.alive or (w.pos - camPos).Magnitude > cfg.Despawn then
			if not respawned then
				respawned = true -- at most one spawn ray per frame
				hide(w)
				spawn(w, camPos, false)
			end
			continue
		end
		local a = w.dev + w.steer
		local d = Vector3.new(dir.X * math.cos(a) - dir.Z * math.sin(a), 0, dir.X * math.sin(a) + dir.Z * math.cos(a))
		local move = speed * w.slow * dt
		-- bump: steer away from walls / props ahead
		local ahead = Workspace:Raycast(w.pos, d * (w.r + move + 0.6), params)
		if ahead and ahead.Normal.Y < 0.6 then
			w.steer += math.rad(rng:NextNumber(55, 85)) * (if rng:NextNumber() < 0.5 then -1 else 1)
			w.steer = math.clamp(w.steer, -math.rad(110), math.rad(110))
			w.slow = 0.35
			continue
		end
		w.steer *= math.max(0, 1 - dt * 0.6)
		w.slow += (1 - w.slow) * math.min(1, dt * 1.5)
		local nx = w.pos + d * move
		local hit = Workspace:Raycast(Vector3.new(nx.X, w.pos.Y + w.r + 4, nx.Z), Vector3.new(0, -(w.r * 2 + 30), 0), params)
		if not hit then
			hide(w)
			continue
		end
		local hop = math.abs(math.sin(w.phase + now * cfg.HopFreq * k * math.pi)) * cfg.HopHeight * k * (w.r / 1.4)
		w.pos = Vector3.new(nx.X, hit.Position.Y + w.r + hop, nx.Z)
		local axis = Vector3.yAxis:Cross(d)
		w.rot = CFrame.fromAxisAngle(axis, move / w.r) * w.rot
		local fade = math.clamp((now - w.born) / cfg.FadeIn, 0, 1)
		if math.abs(w.part.Transparency - (1 - fade)) > 0.01 then
			w.part.Transparency = 1 - fade
		end
		table.insert(parts, w.part)
		table.insert(cfs, CFrame.new(w.pos) * w.rot)
	end
	if #parts > 0 then
		Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

local function buildSand()
	local cfg = Desert.Sand
	local p = Instance.new("Part")
	p.Name = "Sand"
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
	p.Transparency = 1
	p.Size = Vector3.new(cfg.Box, 0.5, cfg.Box)
	p.Parent = folder
	local function emitter(name: string): ParticleEmitter
		local e = Instance.new("ParticleEmitter")
		e.Name = name
		e.Texture = cfg.Texture
		e.Rate = 0
		e.Shape = Enum.ParticleEmitterShape.Box
		e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		e.EmissionDirection = Enum.NormalId.Front
		e.LightInfluence = 1
		e.Parent = p
		return e
	end
	local g = emitter("Grains")
	g.Lifetime = NumberRange.new(0.8, 1.6)
	g.SpreadAngle = Vector2.new(20, 8)
	g.Acceleration = Vector3.new(0, -7, 0)
	g.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.22), NumberSequenceKeypoint.new(1, 0.14) })
	g.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.8, 0.1),
		NumberSequenceKeypoint.new(1, 1) })
	g.Color = ColorSequence.new(cfg.GrainColor)
	local wsp = emitter("Wisps")
	wsp.Texture = cfg.WispTexture
	wsp.Lifetime = NumberRange.new(2, 3.2)
	wsp.SpreadAngle = Vector2.new(25, 6)
	wsp.Acceleration = Vector3.new(0, 0.5, 0)
	wsp.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 2), NumberSequenceKeypoint.new(1, 6) })
	wsp.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.3, 0.6),
		NumberSequenceKeypoint.new(1, 1) })
	wsp.Rotation = NumberRange.new(0, 360)
	wsp.RotSpeed = NumberRange.new(-30, 30)
	wsp.Color = ColorSequence.new(cfg.WispColor)
	fxPart, grainFx, wispFx = p, g, wsp
end

local function slowTick(cam: Camera)
	local camPos = cam.CFrame.Position
	params = rayParams()
	covered = Workspace:Raycast(camPos, Vector3.new(0, 40, 0), params) ~= nil
	local down = Workspace:Raycast(camPos + Vector3.new(0, 2, 0), Vector3.new(0, -60, 0), params)
	groundY = if down then down.Position.Y else nil
end

local function stepSand(cam: Camera)
	if not fxPart or not grainFx or not wispFx then
		return
	end
	local cfg = Desert.Sand
	local dir, mag = flatWind()
	local off = covered or groundY == nil or reduced()
	local gRate = if off then 0 else cfg.GrainsPerWind * mag
	local wRate = if off then 0 else cfg.WispsPerWind * mag
	if math.abs(grainFx.Rate - gRate) > 0.5 then grainFx.Rate = gRate end
	if math.abs(wispFx.Rate - wRate) > 0.1 then wispFx.Rate = wRate end
	if off or not groundY then
		return
	end
	grainFx.Speed = NumberRange.new(mag * 0.9, mag * 1.6)
	wispFx.Speed = NumberRange.new(mag * 0.6, mag * 1.0)
	local look = Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z)
	look = if look.Magnitude > 0.01 then look.Unit else Vector3.zero
	local camPos = cam.CFrame.Position
	local at = Vector3.new(camPos.X, groundY + 0.4, camPos.Z) + look * cfg.Ahead - dir * cfg.Box * 0.25
	local up = math.rad(cfg.Lift)
	fxPart.CFrame = CFrame.lookAt(at, at + dir * math.cos(up) + Vector3.new(0, math.sin(up), 0))
end

function DesertController.init()
	if not Desert.Enabled or not Desert.Places[PlaceRole.kind] then
		return
	end
	local assets = ReplicatedStorage:WaitForChild("Assets", 10)
	local kit = assets and assets:FindFirstChild("Desert")
	local template = kit and kit:FindFirstChild("Tumbleweed")
	folder = Instance.new("Folder")
	folder.Name = "ClientDesert"
	folder.Parent = Workspace
	params = rayParams()
	if template and template:IsA("MeshPart") then
		for _ = 1, Desert.Tumbleweed.Count do
			local p = template:Clone()
			p:SetAttribute("BaseSize", template.Size)
			p.Transparency = 1
			p.Parent = folder
			table.insert(weeds, { part = p, r = 1.4, pos = Vector3.zero, rot = CFrame.new(), dev = 0, steer = 0, slow = 1,
				phase = 0, born = 0, alive = false })
		end
	else
		warn("[DesertController] ReplicatedStorage.Assets.Desert.Tumbleweed missing (run tools/studio/BuildDesertKit.luau)")
	end
	buildSand()
	local firstFill = true
	RunService.Heartbeat:Connect(function(dt)
		local cam = Workspace.CurrentCamera
		if not cam then
			return
		end
		if os.clock() - lastSlow > 0.25 then
			lastSlow = os.clock()
			slowTick(cam)
		end
		stepSand(cam)
		if reduced() then
			for _, w in weeds do
				if w.alive then hide(w) end
			end
			return
		end
		if firstFill then
			firstFill = false
			for _, w in weeds do
				spawn(w, cam.CFrame.Position, true)
			end
		end
		stepWeeds(math.min(dt, 0.1), cam.CFrame.Position)
	end)
end

return DesertController
