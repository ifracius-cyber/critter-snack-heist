--!strict
-- BoundaryService (SPEC §2.10): the kid-safe island edge. Crumbton is an island (Shared/Config/Island.luau outline).
-- Everyone (players and AI bots) may swim a little; past Island.swimLimit a gentle shore current (server-made
-- LinearVelocity, horizontal only) carries them back and a toast explains it. Past Island.hardLimit they are set
-- down on the beach. Nobody drowns or dies; there is no damage.
-- Swim-out rule (owner 2026-12-06): a critter that is IN COMBAT (Status.inCombat: dealt/took damage, or chased /
-- netted / bubbled by a Ranger, within Constants.IN_COMBAT_WINDOW s) when it crosses the swim limit loses its
-- CARRIED loot only (bag pickups + Pocket Crumbs; never Banked Crumbs, den items, rides or gadgets). The loot washes
-- up as a pile on the nearest beach point via PickupService.dropAll (the KO spill: grabbable for 20 s). The last foe
-- is credited like a KO (Bandit foe: Heat; Ranger foe: KO bounty via the SwamOut signal -> RangerService).
-- Ranger chase detection (also feeds Status): a Ranger within CHASE_RANGE closing in at >= CHASE_CLOSING_SPEED.
-- No client remotes: everything here is server-driven (NotifyToast + NotifyEffect only).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Island = require(Shared.Config.Island)
local PlaceRole = require(Shared.PlaceRole)
local Util = require(script.Parent.Parent.Util)
local Status = require(script.Parent.Parent.Status)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local TelemetryService = require(script.Parent.TelemetryService)
local MovementService = require(script.Parent.MovementService)
local PickupService = require(script.Parent.PickupService)
local HeatService = require(script.Parent.HeatService)

export type SwamOutEvent = {
	victim: Player, attacker: Player?, team: string, position: Vector3, dropped: number,
	bounty: number,   -- live Bandit bounty measured before the drop (same as CombatService.KOEvent)
}

type Rt = { pushing: boolean, toastAt: number, lv: LinearVelocity?, att: Attachment? }

local TICK = 0.2
local TOAST_COOLDOWN = 4

local BoundaryService = {}
local SwamOut: Util.Signal<SwamOutEvent> = Util.signal()
BoundaryService.SwamOut = SwamOut   -- RangerService (KO-style bounty for the chasing Ranger)

local runtime: { [Player]: Rt } = {}
local enabled = false

local function rt(p: Player): Rt
	local r = runtime[p]
	if not r then
		r = { pushing = false, toastAt = 0, lv = nil, att = nil }
		runtime[p] = r
	end
	return r :: Rt
end

------------------------------------------------------------------ geometry
-- Distance outside the island outline (0 on land).
function BoundaryService.outside(pos: Vector3): number
	return (Island.outside(pos.X, pos.Z))
end

-- Dry-sand point `Island.beachDist` out from the nearest coast point, at ground height.
function BoundaryService.beachPoint(pos: Vector3): Vector3
	-- Blender island: the outline is the plateau edge and the beaches/cliffs below it are meshes, so washed-up loot and
	-- resets land Island.landInset studs INSIDE the edge (on the plateau), not out on the old terrain beach.
	local x, z = Island.shorePoint(pos.X, pos.Z, -Island.landInset)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = Util.characters()
	params.IgnoreWater = true
	local hit = workspace:Raycast(Vector3.new(x, 120, z), Vector3.new(0, -240, 0), params)
	local y = if hit then hit.Position.Y else 0
	return Vector3.new(x, y, z)
end

-- Nearest land-side point for a position (bots: never walk to a goal in the sea).
function BoundaryService.clampToLand(pos: Vector3): Vector3
	if BoundaryService.outside(pos) <= Island.beachDist then
		return pos
	end
	return BoundaryService.beachPoint(pos) + Vector3.new(0, 3, 0)
end

------------------------------------------------------------------ shore current
local function stopPush(r: Rt)
	r.pushing = false
	if r.lv then
		r.lv:Destroy()
		r.lv = nil
	end
	if r.att then
		r.att:Destroy()
		r.att = nil
	end
end

local function push(p: Player, root: BasePart, r: Rt)
	local x, z = Island.shorePoint(root.Position.X, root.Position.Z, 0)
	local dir = Vector3.new(x - root.Position.X, 0, z - root.Position.Z)
	dir = if dir.Magnitude > 0.01 then dir.Unit else Vector3.zero
	if not r.lv or not r.lv.Parent or r.att == nil or r.att.Parent ~= root then
		stopPush(r)
		local att = Instance.new("Attachment")
		att.Name = "ShoreCurrentAtt"
		att.Parent = root
		local lv = Instance.new("LinearVelocity")
		lv.Name = "ShoreCurrent"
		lv.Attachment0 = att
		lv.RelativeTo = Enum.ActuatorRelativeTo.World
		-- Line mode: only the shoreward component is driven (sideways swimming stays free). The force limit is far above
		-- what a swimming Humanoid can push (2026-12-06: Plane mode at mass * 400 let a swimmer still gain ~4 studs/s
		-- straight out), so the current always wins, ramping with distance (Island.currentSpeed .. currentSpeedMax).
		lv.VelocityConstraintMode = Enum.VelocityConstraintMode.Line
		lv.ForceLimitMode = Enum.ForceLimitMode.Magnitude
		lv.MaxForce = root.AssemblyMass * Island.currentForce
		lv.Parent = root
		r.att, r.lv = att, lv
	end
	local lv = r.lv :: LinearVelocity
	local d = BoundaryService.outside(root.Position)
	local t = math.clamp((d - Island.swimRelease) / math.max(Island.hardLimit - Island.swimRelease, 1), 0, 1)
	if dir.Magnitude > 0 then
		lv.LineDirection = dir
	end
	lv.LineVelocity = Island.currentSpeed + (Island.currentSpeedMax - Island.currentSpeed) * t
	lv.MaxForce = root.AssemblyMass * Island.currentForce
	r.pushing = true
	if not Actor.isBot(p) then
		MovementService.exempt(p, 1)   -- the current legitimately beats walk speed
	end
end

------------------------------------------------------------------ swim-out rule
local function carriesLoot(p: Player): boolean
	local profile = DataService.get(p)
	local pocket = if profile then profile.carry.pocketCrumbs else 0
	return pocket > 0 or PickupService.isCarrying(p)
end

local function washAshore(p: Player, root: BasePart)
	local foe = Status.lastFoe(p)
	local team = Util.team(p)
	local bounty = HeatService.bountyOf(p)
	local beach = BoundaryService.beachPoint(root.Position)
	local dropped = PickupService.dropAll(p, beach)   -- KO spill path: bag + Pocket Crumbs pouch, 20 s for anyone
	if dropped <= 0 then
		return
	end
	if team == "Bandit" then
		HeatService.reset(p)   -- same as a Bandit KO
	end
	if foe and Util.team(foe) == "Bandit" then
		local gain = Constants.HEAT_GAIN
		HeatService.add(foe, if team == "Ranger" then gain.KORanger elseif team == "Civilian" then gain.KOCivilian else gain.KOBandit)
	end
	Status.clearCombat(p)
	Util.toast(p, "swim_out_loot")
	Util.effect("swim_splash", root.Position, p.UserId)
	Util.effect("loot_washed_ashore", beach, p.UserId)
	TelemetryService.log("SwimOut", { victim = p.UserId, by = if foe then foe.UserId else 0, team = team, dropped = dropped })
	SwamOut.fire({ victim = p, attacker = foe, team = team, position = beach, dropped = dropped, bounty = bounty })
end

------------------------------------------------------------------ Ranger chase detection
local function chaseScan(actors: { Player })
	local rangers: { { p: Player, root: BasePart } } = {}
	for _, p in actors do
		local root = Util.getRoot(p)
		if root and Util.team(p) == "Ranger" then
			table.insert(rangers, { p = p, root = root })
		end
	end
	if #rangers == 0 then
		return
	end
	for _, p in actors do
		if Util.team(p) ~= "Ranger" then
			local root = Util.getRoot(p)
			if root then
				for _, rg in rangers do
					local to = (root.Position - rg.root.Position) * Vector3.new(1, 0, 1)
					local dist = to.Magnitude
					if dist > 0.5 and dist <= Constants.CHASE_RANGE then
						local closing = (rg.root.AssemblyLinearVelocity * Vector3.new(1, 0, 1)):Dot(to.Unit)
						if closing >= Constants.CHASE_CLOSING_SPEED then
							Status.noteCombat(p, rg.p)
							break
						end
					end
				end
			end
		end
	end
end

------------------------------------------------------------------ tick
local function tick()
	local actors = Actor.all()
	chaseScan(actors)
	local now = Util.now()
	for p, r in runtime do
		if not p.Parent then   -- bots leave without PlayerRemoving
			stopPush(r)
			runtime[p] = nil
		end
	end
	for _, p in actors do
		local root = Util.getRoot(p)
		local r = runtime[p]
		if not root then
			if r and r.pushing then
				stopPush(r)
			end
			continue
		end
		local d = BoundaryService.outside(root.Position)
		-- only swimmers: someone standing on the pier / a boardwalk out over the sea is well above the water
		if root.Position.Y > Island.waterLevel + Island.dryHeight then
			d = math.min(d, Island.swimRelease - 1)
		end
		if d > Island.swimLimit then
			r = rt(p)
			if not r.pushing then
				-- crossing the line: in-combat critters lose their carried loot (once; it's gone after)
				if Status.inCombat(p) and carriesLoot(p) then
					washAshore(p, root)
				elseif now - r.toastAt > TOAST_COOLDOWN then
					r.toastAt = now
					Util.toast(p, "current_too_strong")
				end
			end
			if d > Island.hardLimit then
				stopPush(r)
				local cf = CFrame.new(BoundaryService.beachPoint(root.Position) + Vector3.new(0, 3, 0))
				if Actor.isBot(p) then
					local char = p.Character
					if char then
						char:PivotTo(cf)
					end
				else
					MovementService.teleport(p, cf)
				end
			else
				push(p, root, r)
			end
		elseif r and r.pushing and d < Island.swimRelease then
			stopPush(r)
		elseif r and r.pushing then
			push(p, root, r)
		end
	end
end

------------------------------------------------------------------ bot barrier
-- AI bots stay out of the sea without touching BotService: invisible walls Island.botWall studs off the coast in
-- collision group "BotBarrier", which collides ONLY with group "Bots" (every part of a bot character under
-- workspace.RuntimeNpcs). Players never touch them. Built from the outline at start, so a new coast follows.
local function buildBotBarrier()
	local PhysicsService = game:GetService("PhysicsService")
	pcall(function()
		PhysicsService:RegisterCollisionGroup("Bots")
	end)
	pcall(function()
		PhysicsService:RegisterCollisionGroup("BotBarrier")
	end)
	for _, g in PhysicsService:GetRegisteredCollisionGroups() do
		PhysicsService:CollisionGroupSetCollidable("BotBarrier", g.name, g.name == "Bots")
	end
	local old = workspace:FindFirstChild("BotBarrier")
	if old then
		old:Destroy()
	end
	local folder = Instance.new("Folder")
	folder.Name = "BotBarrier"
	local off, step, ext = Island.botWall, 4, Island.botWall
	local count = 0
	local function wall(a: Vector3, b: Vector3)
		local len = (b - a).Magnitude
		if len < 1 then
			return
		end
		local part = Instance.new("Part")
		part.Name = "Wall"
		part.Anchored = true
		part.Transparency = 1
		part.CanCollide = true
		part.CanQuery = false
		part.CanTouch = false
		part.CastShadow = false
		part.CollisionGroup = "BotBarrier"
		part.Size = Vector3.new(2, 44, len + 2)
		part.CFrame = CFrame.lookAt((a + b) / 2, b) * CFrame.new(0, 0, 0)
		part.Parent = folder
		count += 1
	end
	for _, poly in Island.outlines do
		local n = #poly
		for i = 1, n do
			local a, b = poly[i], poly[(i % n) + 1]
			local ax, az, bx, bz = a[1], a[2], b[1], b[2]
			local len = math.sqrt((bx - ax) ^ 2 + (bz - az) ^ 2)
			if len > 0 then
				local ux, uz = (bx - ax) / len, (bz - az) / len
				-- outward normal: the side that is not land
				local nx, nz = -uz, ux
				local mx, mz = (ax + bx) / 2, (az + bz) / 2
				if Island.isLand(mx + nx * 2, mz + nz * 2) then
					nx, nz = -nx, -nz
				end
				-- sample the offset line (extended past both ends to close corners); keep runs that sit a full
				-- offset from the whole coast (clips the extensions where they would cut into land / a cove)
				local runStart: Vector3? = nil
				local last: Vector3? = nil
				local t = -ext
				while t <= len + ext do
					local px, pz = ax + ux * t + nx * off, az + uz * t + nz * off
					local ok = Island.outside(px, pz) >= off - 1
					local pt = Vector3.new(px, 8, pz)
					if ok then
						runStart = runStart or pt
						last = pt
					elseif runStart and last then
						wall(runStart, last)
						runStart, last = nil, nil
					end
					t += step
				end
				if runStart and last then
					wall(runStart, last)
				end
			end
		end
	end
	folder.Parent = workspace
	-- bot characters -> group "Bots"
	local function tagBot(inst: Instance)
		if inst:IsA("BasePart") then
			inst.CollisionGroup = "Bots"
		end
	end
	local function watch(npcs: Instance)
		for _, d in npcs:GetDescendants() do
			tagBot(d)
		end
		npcs.DescendantAdded:Connect(tagBot)
	end
	local npcs = workspace:FindFirstChild("RuntimeNpcs")
	if npcs then
		watch(npcs)
	end
	workspace.ChildAdded:Connect(function(c: Instance)
		if c.Name == "RuntimeNpcs" then
			watch(c)
		end
	end)
	return count
end

function BoundaryService.init()
	Players.PlayerRemoving:Connect(function(p: Player)
		local r = runtime[p]
		if r then
			stopPush(r)
		end
		runtime[p] = nil
	end)
end

function BoundaryService.start()
	-- Crumbton only (The Hollow has its own map; Config/Island is the Crumbton coast).
	if Island.loadFromWorkspace() then
		print(("[BoundaryService] coast from workspace.IslandOutline (%d polygons)"):format(#Island.outlines))
	end
	enabled = PlaceRole.kind == "City" and #Island.outlines > 0
	if not enabled then
		return
	end
	local ok, n = pcall(buildBotBarrier)
	if not ok then
		warn("[BoundaryService] bot barrier: " .. tostring(n))
	end
	task.spawn(function()
		while true do
			local ok, err = pcall(tick)
			if not ok then
				warn("[BoundaryService] tick: " .. tostring(err))
			end
			task.wait(TICK)
		end
	end)
end

return BoundaryService
