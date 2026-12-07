--!strict
-- BirdController (owner feedback #2 C12): client-only ambient birds, gulls along the coast and pigeons downtown
-- (Config/Birds). Cosmetic only: no remotes, no server state; every player sees their own flock.
--
-- * Art: ReplicatedStorage.Assets.Birds.<Gull|Pigeon> (Blender meshes; tools/studio/BuildBirdKits.luau). Each bird is
--   a clone (Body + WingL + WingR, anchored, no collision / query / touch / shadow) in workspace.AmbientBirds
--   (client-local). Wings flap by rotating about their shoulder hinge (attribute HingeLocal), folded on the ground.
-- * A zone runs only while the camera is within Birds.ActiveRange + radius; leaving drops its birds (Destroy).
--   One workspace:BulkMoveTo per frame for every moved part; birds past Birds.FarRange update every Nth frame.
-- * States: ground (pigeons walk + peck, gulls stand and look around) -> air (scared: burst away + up with fast wing
--   beats, then a loose circle over the zone; gulls glide between flap bursts) -> land (new spot in the zone).
-- * Scare: any player / bot / townsfolk root within ScareClose, or within ScareRadius moving faster than ScareSpeed.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Birds = require(ReplicatedStorage.Shared.Config.Birds)

local BirdController = {}

type Wing = { name: string, side: number, rest: CFrame, hinge: CFrame }
type Tpl = { model: Model, bodyRel: CFrame, wings: { Wing } }

type Bird = {
	model: Model,
	body: BasePart,
	wings: { BasePart },
	state: string,
	pos: Vector3,
	vel: Vector3,
	yaw: number,
	roll: number,
	timer: number,
	target: Vector3?,
	pause: number,
	peck: number,
	hop: number,
	theta: number,
	cRadius: number,
	cHeight: number,
	cDir: number,
	flap: number,
	burst: number,
	nextBurst: number,
	fold: number,
	acc: number,
	slot: number,
}

type ZoneState = {
	cfg: Birds.Zone,
	kind: Birds.Kind,
	tpl: Tpl,
	active: boolean,
	birds: { Bird },
}

local rng = Random.new()
local folder: Folder
local zones: { ZoneState } = {}
local scarers: { { pos: Vector3, speed: number } } = {}
local lastPos: { [BasePart]: Vector3 } = {}
local frame = 0
-- fold pose from Assets/blender/out/birds_report.json wing_motion: tilt 10, swing 88 back, roll 60 so the wing hugs the side
local FOLD_TILT, FOLD_YAW, FOLD_ROLL = math.rad(10), math.rad(88), math.rad(60)

local function range(t: { number }): number
	return rng:NextNumber(t[1], t[2])
end

------------------------------------------------------------------ templates
local function prepTemplate(src: Instance?, scale: number): Tpl?
	if not (src and src:IsA("Model")) then
		return nil
	end
	local m = (src :: Model):Clone()
	if scale ~= 1 then
		m:ScaleTo(scale)
	end
	local body = m:FindFirstChild("Body")
	if not (body and body:IsA("BasePart")) then
		return nil
	end
	local wings: { Wing } = {}
	for _, def in { { "WingL", -1 }, { "WingR", 1 } } do
		local name = def[1] :: string
		local w = m:FindFirstChild(name)
		local hl = w and w:GetAttribute("HingeLocal")
		if w and w:IsA("BasePart") and typeof(hl) == "CFrame" then
			local rest = body.CFrame:ToObjectSpace(w.CFrame)
			-- HingeLocal is authored at scale 1; scale its offset with the model
			local hinge = rest * (CFrame.new((hl :: CFrame).Position * scale) * (hl :: CFrame).Rotation)
			table.insert(wings, { name = name, side = def[2] :: number, rest = rest, hinge = hinge })
		end
	end
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			p.CastShadow = false
		end
	end
	return { model = m, bodyRel = m:GetPivot():ToObjectSpace(body.CFrame), wings = wings }
end

------------------------------------------------------------------ ground spots
local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Exclude
rayParams.IgnoreWater = false

local function isCharacterPart(inst: Instance): boolean
	local m = inst:FindFirstAncestorWhichIsA("Model")
	return m ~= nil and m:FindFirstChildOfClass("Humanoid") ~= nil
end

local function groundPoint(z: ZoneState, near: Vector3?, r: number): Vector3?
	local c = z.cfg.center
	local base = near or c
	for _ = 1, 10 do
		local a = rng:NextNumber(0, math.pi * 2)
		local d = math.sqrt(rng:NextNumber()) * r
		local x, zz = base.X + math.cos(a) * d, base.Z + math.sin(a) * d
		if Vector3.new(x - c.X, 0, zz - c.Z).Magnitude > z.cfg.radius then
			continue
		end
		local hit = Workspace:Raycast(Vector3.new(x, c.Y + 14, zz), Vector3.new(0, -40, 0), rayParams)
		if hit and hit.Normal.Y > 0.7 and math.abs(hit.Position.Y - c.Y) < 7
			and not (hit.Instance == Workspace.Terrain and hit.Material == Enum.Material.Water)
			and not isCharacterPart(hit.Instance) then
			return hit.Position
		end
	end
	return nil
end

------------------------------------------------------------------ birds
local function newCircle(b: Bird, z: ZoneState)
	b.cRadius = range(z.kind.circleRadius)
	b.cHeight = range(z.kind.circleHeight)
	b.cDir = if rng:NextNumber() < 0.5 then -1 else 1
	local off = b.pos - z.cfg.center
	b.theta = math.atan2(off.Z, off.X)
end

local function takeOff(b: Bird, z: ZoneState, away: Vector3?)
	local dir = away or Vector3.new(rng:NextNumber(-1, 1), 0, rng:NextNumber(-1, 1))
	dir = Vector3.new(dir.X, 0, dir.Z)
	dir = if dir.Magnitude < 0.05 then Vector3.new(1, 0, 0) else dir.Unit
	b.state = "air"
	b.vel = (dir * 0.8 + Vector3.new(0, 1, 0)).Unit * z.kind.flySpeed
	b.burst = rng:NextNumber(1.0, 1.6)
	b.timer = range(z.kind.airTime)
	b.target = nil
	b.peck = 0
	newCircle(b, z)
end

local function spawnBird(z: ZoneState, i: number): Bird?
	local inAir = rng:NextNumber() < z.cfg.airShare
	local spot = groundPoint(z, nil, z.cfg.radius)
	if not spot and not inAir then
		return nil
	end
	local m = z.tpl.model:Clone()
	local body = m:FindFirstChild("Body") :: BasePart
	local wings = {}
	for _, w in z.tpl.wings do
		table.insert(wings, m:FindFirstChild(w.name) :: BasePart)
	end
	m.Parent = folder
	local k = z.kind
	local b: Bird = {
		model = m, body = body, wings = wings, state = "ground",
		pos = spot or z.cfg.center, vel = Vector3.zero, yaw = rng:NextNumber(0, math.pi * 2), roll = 0,
		timer = if k.groundTime[2] > 0 then range(k.groundTime) else math.huge,
		target = nil, pause = rng:NextNumber(0, 2), peck = 0, hop = 0,
		theta = 0, cRadius = 30, cHeight = 20, cDir = 1, flap = rng:NextNumber(0, 6), burst = 0,
		nextBurst = rng:NextNumber(2, 6), fold = 1, acc = 0, slot = i,
	}
	if inAir then
		newCircle(b, z)
		b.theta = rng:NextNumber(0, math.pi * 2)
		b.pos = z.cfg.center + Vector3.new(math.cos(b.theta) * b.cRadius, b.cHeight, math.sin(b.theta) * b.cRadius)
		b.state = "air"
		b.timer = range(k.airTime)
		b.fold = 0
		b.vel = Vector3.new(-math.sin(b.theta), 0, math.cos(b.theta)) * b.cDir * k.flySpeed
	end
	return b
end

local function scaredBy(b: Bird): Vector3?
	for _, s in scarers do
		local d = b.pos - s.pos
		local dist = d.Magnitude
		if dist < Birds.ScareClose or (dist < Birds.ScareRadius and s.speed > Birds.ScareSpeed) then
			return d
		end
	end
	return nil
end

local function stepGround(b: Bird, z: ZoneState, dt: number)
	local k = z.kind
	local away = scaredBy(b)
	if away then
		takeOff(b, z, away)
		return
	end
	b.timer -= dt
	if b.timer <= 0 then
		takeOff(b, z, nil)
		return
	end
	b.fold = math.min(1, b.fold + dt * 4)
	if k.walkSpeed > 0 then
		local t = b.target
		if t then
			local d = Vector3.new(t.X - b.pos.X, 0, t.Z - b.pos.Z)
			if d.Magnitude < 0.2 then
				b.target = nil
				b.pause = rng:NextNumber(0.6, 2.8)
				b.peck = if rng:NextNumber() < 0.6 then rng:NextNumber(0.6, 1.4) else 0
			else
				local step = math.min(d.Magnitude, k.walkSpeed * dt)
				b.pos += d.Unit * step + Vector3.new(0, (t.Y - b.pos.Y) * math.min(1, dt * 6), 0)
				b.yaw = math.atan2(-d.X, -d.Z)
				b.hop += dt * 9
			end
		else
			b.pause -= dt
			b.peck = math.max(0, b.peck - dt)
			if b.pause <= 0 then
				b.target = groundPoint(z, b.pos, 5)
				b.pause = 1
			end
		end
	else
		b.pause -= dt
		if b.pause <= 0 then
			b.yaw += rng:NextNumber(-1.2, 1.2)
			b.pause = rng:NextNumber(1.5, 5)
		end
	end
end

local function stepAir(b: Bird, z: ZoneState, dt: number)
	local k = z.kind
	local c = z.cfg.center
	b.fold = math.max(0, b.fold - dt * 5)
	b.flap += dt * k.flapHz * math.pi * 2 * (if b.burst > 0 then 1.4 else 1)
	b.burst = math.max(0, b.burst - dt)
	if b.state == "air" then
		b.timer -= dt
		b.theta += b.cDir * k.flySpeed / b.cRadius * dt
		local ahead = b.theta + b.cDir * 0.45
		local aim = c + Vector3.new(math.cos(ahead) * b.cRadius, b.cHeight, math.sin(ahead) * b.cRadius)
		local toAim = aim - b.pos
		local desired = if toAim.Magnitude > 0.01 then toAim.Unit * k.flySpeed else b.vel
		b.vel = b.vel:Lerp(desired, math.min(1, (if b.burst > 0 then 0.6 else 1.6) * dt))
		b.pos += b.vel * dt
		if k.glide and b.burst <= 0 then
			b.nextBurst -= dt
			if b.nextBurst <= 0 then
				b.burst = rng:NextNumber(0.8, 1.4)
				b.nextBurst = rng:NextNumber(3, 8)
			end
		end
		if b.timer <= 0 then
			local spot = groundPoint(z, nil, z.cfg.radius)
			if spot then
				b.state = "land"
				b.target = spot
			else
				b.timer = 3
			end
		end
	else -- land
		local t = b.target :: Vector3
		local d = t - b.pos
		local dist = d.Magnitude
		if dist < 0.35 then
			b.state = "ground"
			b.pos = t
			b.vel = Vector3.zero
			b.target = nil
			b.pause = rng:NextNumber(0.5, 2)
			b.timer = if k.groundTime[2] > 0 then range(k.groundTime) else math.huge
			return
		end
		local speed = math.min(k.flySpeed, dist * 1.4 + 1.5)
		b.vel = b.vel:Lerp(d.Unit * speed, math.min(1, 2.5 * dt))
		if dist < 4 then
			b.pos += d * math.min(1, dt * 3)
			b.fold = math.max(b.fold, 1 - dist / 4)
		else
			b.pos += b.vel * dt
		end
		local away = scaredBy(b)
		if away and dist < 10 then
			takeOff(b, z, away)
			return
		end
	end
	local flat = Vector3.new(b.vel.X, 0, b.vel.Z)
	if flat.Magnitude > 0.3 then
		local yaw = math.atan2(-flat.X, -flat.Z)
		local dy = (yaw - b.yaw + math.pi) % (2 * math.pi) - math.pi
		local want = math.clamp(dy / math.max(dt, 1e-3) * 0.35, -0.6, 0.6)
		b.roll += (want - b.roll) * math.min(1, dt * 3)
		b.yaw = yaw
	end
end

local function birdCFrames(b: Bird, z: ZoneState, parts: { BasePart }, cfs: { CFrame })
	local k = z.kind
	local pivot: CFrame
	if b.state == "ground" then
		local peck = if b.peck > 0 then math.abs(math.sin(b.peck * 9)) * 0.55 else 0
		local hop = if b.target then math.abs(math.sin(b.hop)) * 0.12 else 0
		pivot = CFrame.new(b.pos + Vector3.new(0, hop, 0)) * CFrame.Angles(0, b.yaw, 0) * CFrame.Angles(-peck, 0, 0)
	else
		local speed = b.vel.Magnitude
		local pitch = if speed > 0.1 then math.clamp(math.asin(math.clamp(b.vel.Y / speed, -1, 1)), -0.5, 0.5) else 0
		pivot = CFrame.new(b.pos) * CFrame.Angles(0, b.yaw, 0) * CFrame.Angles(pitch, 0, 0) * CFrame.Angles(0, 0, -b.roll)
	end
	local bodyCF = pivot * z.tpl.bodyRel
	table.insert(parts, b.body)
	table.insert(cfs, bodyCF)
	local flapping = b.state ~= "ground" and (not k.glide or b.burst > 0 or b.state == "land" or b.vel.Y > 3)
	local flapDeg = if flapping then math.sin(b.flap) * k.flapDeg + 8 elseif b.state == "ground" then 0 else 9
	for i, w in z.tpl.wings do
		local f = b.fold
		local rot = CFrame.Angles(FOLD_TILT * f, 0, 0) * CFrame.Angles(0, -w.side * FOLD_YAW * f, 0) * CFrame.Angles(w.side * FOLD_ROLL * f, 0, 0)
			* CFrame.Angles(0, 0, w.side * math.rad(flapDeg) * (1 - b.fold))
		table.insert(parts, b.wings[i])
		table.insert(cfs, bodyCF * w.hinge * rot * w.hinge:Inverse() * w.rest)
	end
end

------------------------------------------------------------------ zones
local function setActive(z: ZoneState, on: boolean)
	if z.active == on then
		return
	end
	z.active = on
	if on then
		for i = 1, z.cfg.count do
			local b = spawnBird(z, i)
			if b then
				table.insert(z.birds, b)
			end
		end
	else
		for _, b in z.birds do
			b.model:Destroy()
		end
		table.clear(z.birds)
	end
end

local function refreshScarers(dt: number)
	table.clear(scarers)
	local seen: { [BasePart]: boolean } = {}
	local function add(root: Instance?)
		if root and root:IsA("BasePart") then
			local p = root.Position
			local last = lastPos[root]
			lastPos[root] = p
			seen[root] = true
			local speed = if last then Vector3.new(p.X - last.X, 0, p.Z - last.Z).Magnitude / math.max(dt, 1e-3) else 0
			table.insert(scarers, { pos = p, speed = speed })
		end
	end
	for _, plr in Players:GetPlayers() do
		local ch = plr.Character
		add(ch and ch:FindFirstChild("HumanoidRootPart"))
	end
	for _, name in { "RuntimeNpcs", "RuntimeTownsfolk" } do
		local f = Workspace:FindFirstChild(name)
		if f then
			for _, m in f:GetChildren() do
				if m:IsA("Model") then
					add(m:FindFirstChild("HumanoidRootPart") or m.PrimaryPart)
				end
			end
		end
	end
	for p in lastPos do
		if not seen[p] then
			lastPos[p] = nil
		end
	end
end

function BirdController.init()
	if not Birds.Enabled then
		return
	end
	local placeRole = Workspace:GetAttribute("PlaceRole")
	local place = if type(placeRole) == "string" then placeRole else "Crumbton"
	local assets = ReplicatedStorage:WaitForChild("Assets", 30)
	local art = assets and assets:WaitForChild("Birds", 20)
	if not art then
		return -- no Blender birds in this place yet
	end
	local tpls: { [string]: Tpl } = {}
	for name, kind in Birds.Kinds do
		local t = prepTemplate(art:FindFirstChild(kind.template), kind.scale)
		if t then
			tpls[name] = t
		end
	end
	for _, cfg in Birds.Zones do
		local tpl = tpls[cfg.kind]
		if cfg.place == place and tpl then
			table.insert(zones, { cfg = cfg, kind = Birds.Kinds[cfg.kind], tpl = tpl, active = false, birds = {} })
		end
	end
	if #zones == 0 then
		return
	end
	folder = Instance.new("Folder")
	folder.Name = "AmbientBirds"
	folder.Parent = Workspace
	rayParams.FilterDescendantsInstances = { folder }

	local scareClock, zoneClock = 0, 0
	local parts: { BasePart } = {}
	local cfs: { CFrame } = {}
	RunService.Heartbeat:Connect(function(dt: number)
		frame += 1
		local cam = Workspace.CurrentCamera
		if not cam then
			return
		end
		local camPos = cam.CFrame.Position
		zoneClock += dt
		if zoneClock > 0.5 then
			zoneClock = 0
			for _, z in zones do
				local d = Vector3.new(z.cfg.center.X - camPos.X, 0, z.cfg.center.Z - camPos.Z).Magnitude
				setActive(z, d < Birds.ActiveRange + z.cfg.radius)
			end
		end
		scareClock += dt
		if scareClock > 0.2 then
			refreshScarers(scareClock)
			scareClock = 0
		end
		table.clear(parts)
		table.clear(cfs)
		for _, z in zones do
			if not z.active then
				continue
			end
			for _, b in z.birds do
				b.acc += dt
				if (b.pos - camPos).Magnitude > Birds.FarRange and (frame + b.slot) % Birds.FarUpdateEvery ~= 0 then
					continue
				end
				local step = math.min(b.acc, 0.2)
				b.acc = 0
				if b.state == "ground" then
					stepGround(b, z, step)
				else
					stepAir(b, z, step)
				end
				birdCFrames(b, z, parts, cfs)
			end
		end
		if #parts > 0 then
			Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end)
end

return BirdController
