--!strict
-- RideService (SPEC v0.4 §3.8, §6.4; D1 = A): animal rides. Starter tortoise is free and permanent; Crumb tiers are
-- bought in The Hollow and reset weekly; Robux rides are permanent and drive at min(matchesTier, Den-unlocked tier);
-- Rangers get the Patrol Ostrich. Rides are NEVER lost: arrest, KO, knock-off-then-loss or tunnel send the ride home
-- (respawnable after 60 s on loss). Saddlebag follows the loss rule (returned on arrest, drops on KO, banked at a
-- tunnel). Ownership + timers are server-side.
-- Chassis: a server-built placeholder model (no seat physics yet): mounted = welded under the HRP inside the
-- character (massless, no collision) with the WalkSpeed set server-side to the ride speed; parked = anchored model
-- tagged `Ride`. TODO(v2): real vehicle rigs from ReplicatedStorage.Assets.Rides, Ostrich Gallop.
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Rides = require(Shared.Config.Rides)
local Util = require(script.Parent.Parent.Util)
local Status = require(script.Parent.Parent.Status)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local MovementService = require(script.Parent.MovementService)
local PickupService = require(script.Parent.PickupService)
local HeatService = require(script.Parent.HeatService)
local CombatService = require(script.Parent.CombatService)
local PenService = require(script.Parent.PenService)
local TravelService = require(script.Parent.TravelService)
local SeasonService = require(script.Parent.SeasonService)

type Active = {
	rideId: string,
	model: Model,
	mounted: boolean,
	saddle: { Types.CarryItem },
	loading: number,   -- os.clock() token of a running Load, 0 = none
}

local RideService = {}
local active: { [Player]: Active } = {}
local folder: Folder? = nil

local function rideFolder(): Folder
	local f = folder
	if f and f.Parent then
		return f
	end
	local made = Instance.new("Folder")
	made.Name = "RuntimeRides"
	made.Parent = workspace
	folder = made
	return made
end

------------------------------------------------------------------ ownership / stats
function RideService.owns(player: Player, rideId: string): boolean
	local def = Rides.Rides[rideId]
	local p = DataService.get(player)
	if not def or not p then
		return false
	end
	if def.kind == "Starter" then
		return true
	elseif def.kind == "Ranger" then
		return Util.team(player) == "Ranger"
	elseif def.kind == "Crumb" then
		return p.season.rides.owned[rideId] == true
	elseif def.kind == "Robux" and def.passKey then
		return p.permanent.robuxRides[def.passKey] == true or ShopService.ownsPass(player, def.passKey)
	end
	return false
end

local function stats(player: Player, rideId: string): (number, number)
	local p = DataService.get(player)
	return Formulas.rideStats(rideId, if p then p.season.den.denLevel else 0)
end

local function saddleWeight(a: Active): number
	local w = 0
	for _, ci in a.saddle do
		w += ci.weight
	end
	return w
end

local function saddleValue(player: Player): number
	local a = active[player]
	local v = 0
	if a then
		for _, ci in a.saddle do
			v += ci.value
		end
	end
	return v
end

local function syncSaddle(player: Player)
	local a = active[player]
	local p = DataService.get(player)
	local saddle = if a then a.saddle else {}
	Util.setAttr(player, "SaddleCount", #saddle)
	Util.setAttr(player, "SaddleWeight", if a then saddleWeight(a) else 0)
	if a then
		Util.setAttr(a.model, "SaddleWeight", saddleWeight(a))
	end
	if p then
		p.carry.saddle = table.clone(saddle)
		DataService.markChanged(player, { "carry", "saddle" })
	end
end

local function applySpeed(player: Player)
	local a = active[player]
	if a and a.mounted then
		local top, cap = stats(player, a.rideId)
		MovementService.setRideSpeed(player, Formulas.rideSpeed(top, saddleWeight(a), cap))
	else
		MovementService.setRideSpeed(player, 0)
	end
end

------------------------------------------------------------------ chassis
-- Owner 2026-12-08 cars: a Blender car template (ReplicatedStorage.Assets.Rides.<rideId> or .Default) replaces the
-- box when present. Template: PrimaryPart "Body", wheels named "Wheel_*" (pivot = axle), model pivot = ground under
-- the car, attribute SeatOffset (Vector3, model space) = where the driver's root sits. Wheels get Motor6Ds so the
-- client (RideWheelController) can spin them with Motor6D.Transform; everything else is welded to Body.
local function carTemplate(rideId: string): Model?
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild(Rides.Behaviour.ModelFolder)
	if not folder then
		return nil
	end
	local t = folder:FindFirstChild(rideId) or folder:FindFirstChild("Default")
	return if t and t:IsA("Model") and t.PrimaryPart then t else nil
end

local function buildCar(template: Model, rideId: string): Model
	local model = template:Clone()
	model.Name = rideId
	local body = model.PrimaryPart :: BasePart
	for _, d in model:GetDescendants() do
		if d:IsA("JointInstance") or d:IsA("WeldConstraint") then
			d:Destroy()   -- template joints are rebuilt below
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = false
			d.CanCollide = false
			d.CanTouch = false
			d.CanQuery = false
			d.Massless = true
			if d ~= body then
				if string.sub(d.Name, 1, 6) == "Wheel_" then
					local m = Instance.new("Motor6D")
					m.Name = "WheelMotor"
					m.Part0 = body
					m.Part1 = d
					m.C0 = body.CFrame:ToObjectSpace(d.CFrame)
					m.Parent = d
				else
					local w = Instance.new("WeldConstraint")
					w.Part0 = body
					w.Part1 = d
					w.Parent = d
				end
			end
		end
	end
	model:SetAttribute("IsCar", true)
	return model
end

local function buildChassis(rideId: string, owner: Player): Model
	local template = carTemplate(rideId)
	if template then
		local car = buildCar(template, rideId)
		local _, cap = stats(owner, rideId)
		car:SetAttribute("RideId", rideId)
		car:SetAttribute("OwnerUserId", owner.UserId)
		car:SetAttribute("SaddleWeight", 0)
		car:SetAttribute("SaddleCap", cap)
		car:SetAttribute("IsRobux", (Rides.Rides[rideId] and Rides.Rides[rideId].kind == "Robux") == true)
		CollectionService:AddTag(car, "Ride")
		return car
	end
	local model = Instance.new("Model")
	model.Name = rideId
	local body = Instance.new("Part")
	body.Name = "Chassis"
	body.Size = Vector3.new(3, 1.5, 5)
	body.Color = Color3.fromRGB(150, 200, 120)
	body.Material = Enum.Material.SmoothPlastic
	body.CanCollide = false
	body.CanTouch = false
	body.CanQuery = false
	body.Massless = true
	body.Parent = model
	model.PrimaryPart = body
	local _, cap = stats(owner, rideId)
	model:SetAttribute("RideId", rideId)
	model:SetAttribute("OwnerUserId", owner.UserId)
	model:SetAttribute("SaddleWeight", 0)
	model:SetAttribute("SaddleCap", cap)
	model:SetAttribute("IsRobux", (Rides.Rides[rideId] and Rides.Rides[rideId].kind == "Robux") == true)
	CollectionService:AddTag(model, "Ride")
	return model
end

local function mount(player: Player, a: Active)
	local root = Util.getRoot(player)
	local char = player.Character
	if not root or not char then
		return
	end
	local body = a.model.PrimaryPart :: BasePart
	body.Anchored = false
	if a.model:GetAttribute("IsCar") == true then
		-- wheels on the ground under the critter, driver's root over the seat
		local hum = char:FindFirstChildOfClass("Humanoid")
		local drop = (if hum then hum.HipHeight else 2) + root.Size.Y / 2
		local seat = a.model:GetAttribute("SeatOffset")
		local s = if typeof(seat) == "Vector3" then seat else Vector3.zero
		local flat = CFrame.lookAt(root.Position, root.Position + Vector3.new(root.CFrame.LookVector.X, 0, root.CFrame.LookVector.Z))
		a.model:PivotTo(flat * CFrame.new(-s.X, -drop, -s.Z))
	else
		a.model:PivotTo(root.CFrame * CFrame.new(0, -2.5, 0))
	end
	local weld = Instance.new("WeldConstraint")
	weld.Name = "RideWeld"
	weld.Part0 = root
	weld.Part1 = body
	weld.Parent = body
	a.model.Parent = char
	a.mounted = true
	Util.setAttr(player, "RideId", a.rideId)
	if a.rideId ~= "ride_ostrich" then
		Util.setAttr(player, "LastRideId", a.rideId)
	end
	applySpeed(player)
end

local function park(player: Player)
	local a = active[player]
	if not a or not a.mounted then
		return
	end
	local body = a.model.PrimaryPart :: BasePart
	local weld = body:FindFirstChild("RideWeld")
	if weld then
		weld:Destroy()
	end
	local cf = body.CFrame
	body.Anchored = true
	a.model.Parent = rideFolder()
	a.model:PivotTo(cf)
	a.mounted = false
	Util.setAttr(player, "RideId", "")
	applySpeed(player)
end
RideService.park = park

-- Ride despawns and goes home. penalty = respawnable only after RIDE_RESPAWN (60 s). Ownership never changes.
local function sendHome(player: Player, penalty: boolean)
	local a = active[player]
	if not a then
		return
	end
	active[player] = nil
	a.model:Destroy()
	Util.setAttr(player, "RideId", "")
	MovementService.setRideSpeed(player, 0)
	if penalty then
		local p = DataService.get(player)
		if p then
			local readyAt = Util.now() + Constants.RIDE_RESPAWN
			p.season.rides.readyAt[a.rideId] = readyAt
			DataService.markChanged(player, { "season", "rides" })
			Util.setAttr(player, "RideReadyAt", readyAt)
		end
	end
	syncSaddle(player)
end
RideService.sendHome = sendHome

------------------------------------------------------------------ handlers
local function spawnSpotOk(player: Player, rideId: string): boolean
	local root = Util.getRoot(player)
	if not root then
		return false
	end
	local pos = root.Position
	local range = Constants.RIDE_SPAWN_RANGE + Constants.RANGE_SLACK
	if Util.isHollow(pos) then
		local plot = Util.numAttr(player, "DenPlotIndex", 0)
		for _, dock in Util.tagged("RideDock") do
			local cf = Util.pivotOf(dock)
			if cf and Util.numAttr(dock, "PlotIndex", -1) == plot and (cf.Position - pos).Magnitude <= range then
				return true
			end
		end
		return false
	end
	if Util.inTagged("HeistZone", pos) or (Rides.Behaviour.AutoParkInPlaza and Util.inTagged("PlazaSafeZone", pos)) then
		return false   -- auto-park areas
	end
	if Util.nearestTagged("RideGarage", pos, range) then
		return true
	end
	return rideId == "ride_ostrich" and Util.nearestTagged("RangerHQ", pos, range) ~= nil
end

local function handleRide(player: Player, payload: Types.RidePayload)
	local state = Util.strAttr(player, "CritterState", "Free")
	if state ~= "Free" and state ~= "Safe" and state ~= "Immune" then
		return
	end
	local a = active[player]
	if payload.action == "Dismount" then
		park(player)
		return
	end
	local rideId = payload.rideId
	if not RideService.owns(player, rideId) then
		return
	end
	if Util.boolAttr(player, "CarryingCrate", false) then
		return
	end
	-- Remount your own parked ride.
	if a and not a.mounted and a.rideId == rideId then
		local root = Util.getRoot(player)
		local body = a.model.PrimaryPart
		if root and body and (body.Position - root.Position).Magnitude <= Constants.LOAD_RANGE + Constants.RANGE_SLACK then
			mount(player, a)
		end
		return
	end
	if a and a.mounted then
		return
	end
	local p = DataService.get(player)
	if not p then
		return
	end
	local now = Util.now()
	if now < (p.season.rides.readyAt[rideId] or 0) then
		Util.toast(player, "ride_cooldown", { seconds = math.ceil((p.season.rides.readyAt[rideId] or 0) - now) })
		return
	end
	if not spawnSpotOk(player, rideId) then
		return
	end
	if a then
		if #a.saddle > 0 then
			return   -- a loaded parked ride must be driven or unloaded first
		end
		sendHome(player, false)
	end
	local newActive: Active = { rideId = rideId, model = buildChassis(rideId, player), mounted = false, saddle = {}, loading = 0 }
	active[player] = newActive
	mount(player, newActive)
	syncSaddle(player)
end

------------------------------------------------------------------ spawn in your car (owner 2026-12-08)
-- The ride a player gets on spawn: Rangers on shift ride the Patrol Ostrich; otherwise the last ride used this
-- session if still owned, else the best owned ride (highest effective tier; Robux beats Crumb at the same tier).
function RideService.bestRide(player: Player): string
	if Util.team(player) == "Ranger" then
		return "ride_ostrich"
	end
	local last = Util.strAttr(player, "LastRideId", "")
	if last ~= "" and last ~= "ride_ostrich" and RideService.owns(player, last) then
		return last
	end
	local best, bestScore = "ride_tortoise", -1
	for id, def in Rides.Rides do
		if def.kind ~= "Ranger" and RideService.owns(player, id) then
			local score = def.tier * 2 + (if def.kind == "Robux" then 1 else 0)
			if score > bestScore then
				best, bestScore = id, score
			end
		end
	end
	return best
end

local mountPending: { [Player]: boolean } = {}

-- Puts the player in their ride wherever they are (no garage / dock needed). Quietly does nothing when they can't
-- ride right now (KO, pen, hiding, carrying a crate, in a heist zone, already riding).
function RideService.autoMount(player: Player): boolean
	if not Rides.Behaviour.SpawnInRide or mountPending[player] then
		return false
	end
	local root = Util.getRoot(player)
	local state = Util.strAttr(player, "CritterState", "Free")
	if not root or (state ~= "Free" and state ~= "Safe" and state ~= "Immune") then
		return false
	end
	if Util.boolAttr(player, "CarryingCrate", false) or Util.inTagged("HeistZone", root.Position) then
		return false
	end
	local a = active[player]
	if a and a.mounted then
		return true
	end
	if a then
		mount(player, a)   -- your parked ride comes to you
		return true
	end
	local p = DataService.get(player)
	if not p then
		return false
	end
	local rideId = RideService.bestRide(player)
	local readyAt = p.season.rides.readyAt[rideId] or 0
	local now = Util.now()
	if now < readyAt then
		if Rides.Behaviour.RetryOnCooldown then
			mountPending[player] = true
			task.delay(readyAt - now + 0.5, function()
				mountPending[player] = nil
				if player.Parent then
					RideService.autoMount(player)
				end
			end)
		end
		return false
	end
	local newActive: Active = { rideId = rideId, model = buildChassis(rideId, player), mounted = false, saddle = {}, loading = 0 }
	active[player] = newActive
	mount(player, newActive)
	syncSaddle(player)
	return true
end

local function handleLoad(player: Player)
	local a = active[player]
	local root = Util.getRoot(player)
	if not a or a.mounted or not root or Util.team(player) ~= "Bandit" or a.loading ~= 0 then
		return
	end
	local body = a.model.PrimaryPart
	if not body or (body.Position - root.Position).Magnitude > Constants.LOAD_RANGE + Constants.RANGE_SLACK then
		return
	end
	local token = os.clock()
	a.loading = token
	task.delay(Constants.LOAD_HOLD, function()
		local cur = active[player]
		local r = Util.getRoot(player)
		if cur ~= a or a.loading ~= token or a.mounted or not r or not body.Parent then
			return
		end
		a.loading = 0
		if (body.Position - r.Position).Magnitude > Constants.LOAD_RANGE + Constants.RANGE_SLACK then
			return
		end
		local _, cap = stats(player, a.rideId)
		local room = cap - saddleWeight(a)
		local uids: { string } = {}
		for _, e in PickupService.carriedEntries(player) do
			if (e.item.kind == "Snack" or e.item.kind == "Crate" or e.item.kind == "Ingredient") and e.item.weight <= room then
				room -= e.item.weight
				table.insert(uids, e.uid)
			end
		end
		for _, item in PickupService.removeCarried(player, uids) do
			table.insert(a.saddle, {
				kind = item.kind, itemId = item.itemId, tier = item.tier, value = item.value, weight = item.weight,
				isGolden = item.isGolden, rarity = item.rarity, crateContents = item.crateContents,
			})
		end
		syncSaddle(player)
	end)
end

local function handleBuy(player: Player, payload: Types.BuyRidePayload): any
	local p = DataService.get(player)
	local def = Rides.Rides[payload.rideId]
	local root = Util.getRoot(player)
	if not p or not def or not root then
		return RemoteGuard.fail("Unavailable")
	end
	if def.kind ~= "Crumb" then
		return RemoteGuard.fail("NotEligible")   -- Robux rides are passes; Starter/Ostrich are free
	end
	if not Util.isHollow(root.Position) then
		return RemoteGuard.fail("WrongState")
	end
	if not (Util.playerNearTagged(player, "RideDock", Constants.STATION_RANGE) or Util.playerNearTagged(player, "UpgradeBoard", Constants.STATION_RANGE)) then
		return RemoteGuard.fail("TooFar")
	end
	if p.season.rides.owned[def.id] then
		return RemoteGuard.fail("AlreadyClaimed")
	end
	if p.season.den.denLevel < def.denLevel then
		return RemoteGuard.fail("Locked")
	end
	if not EconomyService.spendBanked(player, def.price) then
		return RemoteGuard.fail("NotEnoughCrumbs")
	end
	p.season.rides.owned[def.id] = true
	DataService.markChanged(player, { "season", "rides" })
	return RemoteGuard.ok({ rideId = def.id })
end

------------------------------------------------------------------ loss rules
local function dropSaddle(player: Player, at: Vector3)
	local a = active[player]
	if not a then
		return
	end
	for _, ci in a.saddle do
		local angle = math.random() * math.pi * 2
		local off = Vector3.new(math.cos(angle), 0, math.sin(angle)) * (2 + math.random() * 2)
		PickupService.spawnItem(ci, CFrame.new(at + off), { dropped = true })
	end
	a.saddle = {}
end

------------------------------------------------------------------ lifecycle
function RideService.init()
	HeatService.saddleValue = saddleValue
	TravelService.takeSaddle = function(player: Player): { Types.CarryItem }
		local a = active[player]
		if not a then
			return {}
		end
		local out = a.saddle
		a.saddle = {}
		syncSaddle(player)
		return out
	end
	TravelService.sendRideHome = sendHome

	CombatService.KO.connect(function(ev: CombatService.KOEvent)
		local a = active[ev.victim]
		if not a then
			return
		end
		if ev.team == "Bandit" and not ev.inHollow then
			local body = a.model.PrimaryPart
			dropSaddle(ev.victim, if a.mounted or not body then ev.position else body.Position)
		end
		sendHome(ev.victim, true)
	end)
	SeasonService.RolledOver.connect(function(player: Player)
		if active[player] then
			sendHome(player, false)   -- Crumb ride ownership was reset; Starter/Robux rides stay
		end
	end)
	PenService.Arrested.connect(function(player: Player)
		local a = active[player]
		if a then
			a.saddle = {}   -- returned
			sendHome(player, true)
		end
	end)
	-- Knock-off: >= 25 damage within 2 s (Bubble Wand is handled in the tick).
	CombatService.Damaged.connect(function(ev: CombatService.DamageEvent)
		local a = active[ev.victim]
		if a and a.mounted and Status.damageWithin(ev.victim, Constants.RIDE_KNOCKOFF_WINDOW) >= Constants.RIDE_KNOCKOFF_DMG then
			park(ev.victim)
		end
	end)

	RemoteGuard.onEvent("RequestRide", function(v: any): Types.RidePayload?
		if type(v) ~= "table" then
			return nil
		end
		local action = RemoteGuard.V.enum(v.action, { "Spawn", "Dismount" })
		local rideId = if v.rideId == nil and action == "Dismount" then "" else RemoteGuard.V.str(v.rideId)
		if not action or not rideId then
			return nil
		end
		return { action = action :: any, rideId = rideId }
	end, handleRide)

	RemoteGuard.onEvent("RequestLoadSaddle", RemoteGuard.V.empty, function(player: Player, _: boolean)
		handleLoad(player)
	end)

	RemoteGuard.onInvoke("RequestBuyRide", function(v: any): Types.BuyRidePayload?
		if type(v) ~= "table" then
			return nil
		end
		local id = RemoteGuard.V.str(v.rideId)
		if not id then
			return nil
		end
		return { rideId = id }
	end, handleBuy)

	DataService.ProfileLoaded.connect(function(player: Player)
		Util.setAttr(player, "RideId", "")
		Util.setAttr(player, "SaddleCount", 0)
		Util.setAttr(player, "SaddleWeight", 0)
		local p = DataService.get(player)
		local latest = 0
		if p then
			for _, t in p.season.rides.readyAt do
				latest = math.max(latest, t)
			end
		end
		Util.setAttr(player, "RideReadyAt", latest)
	end)
	DataService.ProfileReleasing.connect(function(player: Player)
		local a = active[player]
		if a then
			active[player] = nil
			a.model:Destroy()   -- saddle stays in carry.saddle (Pending / shutdown bank / hot drop decide)
		end
	end)
	Players.PlayerAdded:Connect(function(player: Player)
		player.CharacterRemoving:Connect(function()
			local a = active[player]
			if a and a.mounted then
				sendHome(player, false)
			end
		end)
		-- Owner 2026-12-08: spawn / arrive already sitting in your car.
		player.CharacterAdded:Connect(function(char: Model)
			task.delay(Rides.Behaviour.SpawnDelay, function()
				local t0 = os.clock()
				while player.Parent and player.Character == char and not DataService.get(player) and os.clock() - t0 < 20 do
					task.wait(0.5)
				end
				if player.Parent and player.Character == char then
					RideService.autoMount(player)
				end
			end)
		end)
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		mountPending[player] = nil
	end)
end

function RideService.start()
	-- Auto-park on entering a HeistZone or the Plaza; Bubble hit / KO / pen knock the rider off.
	task.spawn(function()
		while true do
			task.wait(0.25)
			for player, a in active do
				if a.mounted then
					local root = Util.getRoot(player)
					local state = Util.strAttr(player, "CritterState", "Free")
					if not root or state == "Bubbled" or state == "KO" or state == "InPen" or state == "Hidden"
						or Util.inTagged("HeistZone", root.Position)
						or (Rides.Behaviour.AutoParkInPlaza and Util.inTagged("PlazaSafeZone", root.Position)) then
						park(player)
					else
						applySpeed(player)
					end
				end
			end
		end
	end)
end

return RideService
