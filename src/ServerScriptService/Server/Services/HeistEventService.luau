--!strict
-- HeistEventService (owner feedback #2 C11, CONTRACTS §8k): Big Heists, a server-wide timed event in Crumbton.
-- Every Heists.Interval (aligned to the unix clock) one event runs:
--   Warning (Heists.WarningSeconds): banner + countdown + map pin for everyone (NotifyHeistEvent "Warning").
--   Live    (Heists.LiveSeconds):   the loot appears at a drop site; Rangers get a site blip for the whole phase.
--     SnackDrop: a Snack-o-Matic vending crate drops in. A Bandit holds "Crack open" (server-timed) and it spills
--                big-value snack bags (carried pickups).
--     Cargo:     a sealed cargo crate waits on a dock; it is carried like any crate (one per Bandit).
--   Ended:   when every loot piece is cashed / gone, or time runs out (world loot is removed, carried loot stays
--            sellable).
-- Loot only pays out at a Sell Station (C9). Grabbing / cracking alerts the Rangers exactly like a townsfolk call:
-- HeatService.add + RangerService.addBlip("Alarm") + VisionService.report (dispatches a bot Ranger).
-- State is mirrored in ReplicatedStorage.ServerState attributes for late joiners (Config/Heists Notify comment).
-- Dev: game.ServerStorage.DevHook:Invoke("HeistEventService", "devTriggerNow", kind?, siteId?, warningSeconds?)
--      game.ServerStorage.DevHook:Invoke("HeistEventService", "devEnd")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Remotes = require(Shared.Remotes)
local Heists = require(Shared.Config.Heists)
local Snacks = require(Shared.Config.Snacks)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local EconomyService = require(script.Parent.EconomyService)
local PickupService = require(script.Parent.PickupService)
local HeatService = require(script.Parent.HeatService)
local RangerService = require(script.Parent.RangerService)
local VisionService = require(script.Parent.VisionService)
local TelemetryService = require(script.Parent.TelemetryService)

type Active = {
	kind: Heists.Kind,
	def: Heists.KindDef,
	site: Heists.SiteDef,
	phase: "Warning" | "Live",
	startsAt: number,
	endsAt: number,
	machine: Model?,
	prompt: ProximityPrompt?,
	cracked: boolean,
	spawned: boolean,
	loot: { [string]: boolean },
	lootLeft: number,
	holds: { [Player]: number },
	alerted: { [number]: boolean },
	slot: number,
}

local HeistEventService = {}

local active: Active? = nil
local lastSlot = -1
local devForce: { kind: Heists.Kind?, siteId: string?, warning: number }? = nil

------------------------------------------------------------------ helpers
local function humanCount(): number
	local n = 0
	for _, player in Players:GetPlayers() do
		if not Actor.isBot(player) then
			n += 1
		end
	end
	return n
end

local function setState(a: Active?)
	local state = Util.serverState()
	if a then
		state:SetAttribute("HeistPhase", a.phase)
		state:SetAttribute("HeistKind", a.kind)
		state:SetAttribute("HeistTitle", a.def.title)
		state:SetAttribute("HeistSiteId", a.site.id)
		state:SetAttribute("HeistSiteName", a.site.name)
		state:SetAttribute("HeistPos", a.site.pos)
		state:SetAttribute("HeistStartsAt", a.startsAt)
		state:SetAttribute("HeistEndsAt", a.endsAt)
	else
		state:SetAttribute("HeistPhase", "Idle")
		state:SetAttribute("HeistKind", "")
		state:SetAttribute("HeistTitle", "")
		state:SetAttribute("HeistSiteId", "")
		state:SetAttribute("HeistSiteName", "")
		state:SetAttribute("HeistStartsAt", 0)
		state:SetAttribute("HeistEndsAt", 0)
	end
end

local function broadcast(a: Active, phase: Heists.Phase, extra: { byUserId: number?, crumbs: number? }?)
	local msg: Heists.Notify = {
		phase = phase, kind = a.kind, siteId = a.site.id, title = a.def.title, position = a.site.pos,
		startsAt = a.startsAt, endsAt = a.endsAt,
		byUserId = if extra then extra.byUserId else nil,
		crumbs = if extra then extra.crumbs else nil,
		left = a.lootLeft,
	}
	local ev = Remotes.event("NotifyHeistEvent")
	for _, player in Players:GetPlayers() do
		Util.fireClient(ev, player, msg)
	end
end

local function nextSlotStart(now: number): number
	return (math.floor(now / Heists.Interval) + 1) * Heists.Interval
end

-- Markers tagged "HeistEventSite" (SiteId, Kind, DisplayName) override the config list for that kind.
local function sitesFor(kind: Heists.Kind): { Heists.SiteDef }
	local out: { Heists.SiteDef } = {}
	for _, inst in Util.tagged("HeistEventSite") do
		local cf = inst:IsDescendantOf(workspace) and Util.pivotOf(inst)
		if cf and Util.strAttr(inst, "Kind", "") == kind and Util.isCity(cf.Position) then
			table.insert(out, {
				id = Util.strAttr(inst, "SiteId", inst.Name), kind = kind,
				name = Util.strAttr(inst, "DisplayName", "Heist Site"), pos = cf.Position,
			})
		end
	end
	if #out == 0 then
		for _, s in Heists.Sites do
			if s.kind == kind then
				table.insert(out, s)
			end
		end
	end
	return out
end

local function pickSite(kind: Heists.Kind, siteId: string?): Heists.SiteDef?
	local list = sitesFor(kind)
	if siteId then
		for _, s in list do
			if s.id == siteId then
				return s
			end
		end
		for _, s in Heists.Sites do
			if s.id == siteId and s.kind == kind then
				return s
			end
		end
	end
	if #list == 0 then
		return nil
	end
	return list[math.random(1, #list)]
end

local function groundAt(pos: Vector3): Vector3
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local ignore: { Instance } = Util.characters()
	-- Skip non-collidable art (shop signs, awnings, canopies): play-test dropped the machine on a sign roof.
	for _ = 1, 8 do
		params.FilterDescendantsInstances = ignore
		local hit = workspace:Raycast(pos + Vector3.new(0, 40, 0), Vector3.new(0, -80, 0), params)
		if not hit then
			return pos
		end
		if hit.Instance == workspace.Terrain or (hit.Instance :: BasePart).CanCollide then
			return hit.Position
		end
		table.insert(ignore, hit.Instance)
	end
	return pos
end

------------------------------------------------------------------ loot
local function alertRangers(a: Active, player: Player, pos: Vector3, withHeat: boolean)
	local now = Util.now()
	RangerService.addBlip(player.UserId, pos, "Alarm", now + Heists.GrabBlipSeconds, Heists.GrabBlipRadius)
	if withHeat and not a.alerted[player.UserId] then
		a.alerted[player.UserId] = true
		HeatService.add(player, Heists.CrackHeat)
		VisionService.report(player, pos)
	end
end

local function trackLoot(a: Active, uid: string)
	if not a.loot[uid] then
		a.loot[uid] = true
		a.lootLeft += 1
	end
end

local function lootItem(def: Heists.KindDef): Types.CarryItem
	local l = def.loot
	local ci: Types.CarryItem = {
		kind = l.pickupKind, itemId = l.itemId, tier = l.tier, value = l.value, weight = l.weight, isGolden = false,
	}
	if l.pickupKind == "Crate" then
		local contents: { string } = {}
		local epic = math.random(Heists.CargoEpicCount[1], Heists.CargoEpicCount[2])
		for _ = 1, epic do
			table.insert(contents, Heists.CargoEpic[math.random(1, #Heists.CargoEpic)])
		end
		for _ = 1, Heists.CargoLegendaryCount do
			table.insert(contents, Heists.CargoLegendary[math.random(1, #Heists.CargoLegendary)])
		end
		local sum = 0
		for _, id in contents do
			local snack = Snacks[id]
			sum += if snack then snack.value else 0
		end
		ci.crateContents = contents
		ci.value = sum
	end
	return ci
end

local function spawnLoot(a: Active, at: Vector3, count: number)
	for i = 1, count do
		local offset = Vector3.zero
		if count > 1 then
			local ang = (i / count) * math.pi * 2
			offset = Vector3.new(math.cos(ang), 0, math.sin(ang)) * Heists.SpillRadius
		end
		local ground = groundAt(at + offset)
		local uid = PickupService.spawnItem(lootItem(a.def), CFrame.new(ground + Vector3.new(0, 1.5, 0)), {
			zoneId = "", despawnAt = a.endsAt, dropped = false,
		})
		trackLoot(a, uid)
	end
	a.spawned = true
end

------------------------------------------------------------------ Snack-o-Matic (SnackDrop)
local function buildMachine(pos: Vector3): (Model, BasePart)
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("HeistEvents")
	local template = folder and folder:FindFirstChild(Heists.Templates.SnackDrop)
	local model: Model
	if template and template:IsA("Model") then
		model = (template :: Model):Clone()
	else
		-- Placeholder until the Blender "SnackOMatic" mesh lands in ReplicatedStorage.Assets.HeistEvents.
		model = Instance.new("Model")
		local body = Instance.new("Part")
		body.Name = "Placeholder"
		body.Size = Vector3.new(6, 8, 5)
		body.Color = Color3.fromRGB(235, 120, 70)
		body.Material = Enum.Material.SmoothPlastic
		body.Parent = model
		model.PrimaryPart = body
	end
	model.Name = "SnackOMatic"
	local root = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
	assert(root, "SnackOMatic template has no BasePart")
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local part = d :: BasePart
			part.Anchored = true
			part.CanCollide = part.Name ~= "Sign"   -- the sign is a thin text card on the mesh
		end
	end
	model:SetAttribute("HeistMachine", true)
	-- Pivot-agnostic: the Blender kit pivots at its bottom centre, the placeholder at its middle.
	local bbox, size = model:GetBoundingBox()
	local lift = model:GetPivot().Position.Y - (bbox.Position.Y - size.Y / 2)
	local ground = groundAt(pos)
	model:PivotTo(CFrame.new(ground + Vector3.new(0, lift + Heists.DropHeight, 0)))
	model.Parent = workspace
	-- Drop in (server tween of a value; clients see the replicated pivot, ~10 updates, cheap).
	local target = CFrame.new(ground + Vector3.new(0, lift, 0))
	local from = model:GetPivot()
	local alpha = Instance.new("NumberValue")
	alpha.Value = 0
	local conn = alpha.Changed:Connect(function(v: number)
		if model.Parent then
			model:PivotTo(from:Lerp(target, v))
		end
	end)
	local tween = TweenService:Create(alpha, TweenInfo.new(Heists.DropSeconds, Enum.EasingStyle.Bounce, Enum.EasingDirection.Out), { Value = 1 })
	tween.Completed:Connect(function()
		conn:Disconnect()
		alpha:Destroy()
	end)
	tween:Play()
	return model, root :: BasePart
end

local function crack(a: Active, player: Player)
	if a.cracked or a.phase ~= "Live" then
		return
	end
	a.cracked = true
	local prompt = a.prompt
	if prompt then
		prompt:Destroy()
		a.prompt = nil
	end
	local machine = a.machine
	local at = if machine then machine:GetPivot().Position else a.site.pos
	-- Swing the glass door open about its hinge (HingeLocal attribute from the kit build; Blender kit only).
	local door = machine and machine:FindFirstChild("Door")
	local hingeLocal = door and door:GetAttribute("HingeLocal")
	if door and door:IsA("BasePart") and typeof(hingeLocal) == "CFrame" then
		local closed = door.CFrame
		local angle = Instance.new("NumberValue")
		angle.Changed:Connect(function(v: number)
			if door.Parent then
				door.CFrame = closed * hingeLocal * CFrame.Angles(0, math.rad(v), 0) * hingeLocal:Inverse()
			end
		end)
		local swing = TweenService:Create(angle, TweenInfo.new(0.6, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Value = -100 })
		swing.Completed:Connect(function()
			angle:Destroy()
		end)
		swing:Play()
	end
	spawnLoot(a, at, a.def.loot.count)
	alertRangers(a, player, at, true)
	Util.effect("power_milestone", at, player.UserId)
	broadcast(a, "Cracked", { byUserId = player.UserId })
	TelemetryService.log("HeistCracked", { userId = player.UserId, site = a.site.id })
end

local function addCrackPrompt(a: Active, root: BasePart)
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "CrackPrompt"
	prompt.ActionText = "Crack open"
	prompt.ObjectText = "Snack-o-Matic"
	prompt.HoldDuration = Heists.CrackHold
	prompt.MaxActivationDistance = Heists.CrackRange
	prompt.RequiresLineOfSight = false
	prompt:SetAttribute("BanditOnly", true)   -- client hides it for non-Bandits (WorldSignsController)
	prompt.Parent = root
	a.prompt = prompt
	prompt.PromptButtonHoldBegan:Connect(function(player: Player)
		a.holds[player] = Util.now()
	end)
	prompt.PromptButtonHoldEnded:Connect(function(player: Player)
		a.holds[player] = nil
	end)
	prompt.Triggered:Connect(function(player: Player)
		-- Server-timed: the hold must have started on the server >= CrackHold ago (small latency slack).
		local began = a.holds[player]
		a.holds[player] = nil
		if not began or Util.now() - began < Heists.CrackHold - 0.35 then
			return
		end
		if Util.team(player) ~= "Bandit" then
			Util.toast(player, "heist_bandits_only")
			return
		end
		local state = Util.strAttr(player, "CritterState", "Free")
		if state ~= "Free" and state ~= "Immune" then
			return
		end
		local r = Util.getRoot(player)
		if not r or (r.Position - root.Position).Magnitude > Heists.CrackRange + 4 then
			return
		end
		crack(a, player)
	end)
end

------------------------------------------------------------------ phases
local function endEvent(reason: string)
	local a = active
	if not a then
		return
	end
	active = nil
	for uid in a.loot do
		local item = PickupService.itemOf(uid)
		if item and item.carrierUserId == 0 then
			PickupService.removePickup(uid, "Expired")
		end
	end
	local machine = a.machine
	if machine then
		machine:Destroy()
	end
	a.lootLeft = 0
	broadcast(a, "Ended")
	setState(nil)
	TelemetryService.log("HeistEnded", { kind = a.kind, site = a.site.id, reason = reason })
end

local function goLive(a: Active)
	a.phase = "Live"
	a.endsAt = a.startsAt + Heists.LiveSeconds
	local now = Util.now()
	if a.endsAt <= now then
		a.endsAt = now + Heists.LiveSeconds
	end
	if a.kind == "SnackDrop" then
		local model, root = buildMachine(a.site.pos)
		a.machine = model
		addCrackPrompt(a, root)
	else
		spawnLoot(a, a.site.pos, a.def.loot.count)
	end
	RangerService.addBlip(0, a.site.pos, "Alarm", a.endsAt, Heists.LiveBlipRadius)
	setState(a)
	broadcast(a, "Live")
	TelemetryService.log("HeistLive", { kind = a.kind, site = a.site.id })
end

local function beginWarning(kind: Heists.Kind, siteId: string?, startsAt: number, slot: number): boolean
	local def = Heists.Kinds[kind]
	local site = pickSite(kind, siteId)
	if not def or not site then
		warn(string.format("[HeistEventService] no site for %s", kind))
		return false
	end
	local a: Active = {
		kind = kind, def = def, site = site, phase = "Warning", startsAt = startsAt,
		endsAt = startsAt + Heists.LiveSeconds, machine = nil, prompt = nil, cracked = false, spawned = false,
		loot = {}, lootLeft = 0, holds = {}, alerted = {}, slot = slot,
	}
	active = a
	setState(a)
	broadcast(a, "Warning")
	return true
end

local function tick()
	local now = Util.now()
	local a = active
	if not a then
		local force = devForce
		devForce = nil
		if force then
			local kind: Heists.Kind = force.kind or (if math.random() < 0.5 then "SnackDrop" else "Cargo")
			beginWarning(kind, force.siteId, now + force.warning, -1)
			return
		end
		if not Heists.Enabled then
			return
		end
		local startsAt = nextSlotStart(now)
		Util.serverState():SetAttribute("HeistNextAt", startsAt)
		local slot = math.floor(startsAt / Heists.Interval)
		if slot ~= lastSlot and now >= startsAt - Heists.WarningSeconds then
			lastSlot = slot
			if humanCount() >= Heists.MinPlayers then
				local kind: Heists.Kind = if slot % 2 == 0 then "SnackDrop" else "Cargo"
				beginWarning(kind, nil, startsAt, slot)
			end
		end
		return
	end
	if a.phase == "Warning" then
		if now >= a.startsAt then
			goLive(a)
		end
		return
	end
	-- Live: forget loot that is gone (sold, banked, expired); end when none is left or time is up.
	for uid in a.loot do
		if not PickupService.itemOf(uid) then
			a.loot[uid] = nil
			a.lootLeft -= 1
		end
	end
	if a.spawned and a.lootLeft <= 0 then
		endEvent("AllGone")
	elseif now >= a.endsAt then
		endEvent("Time")
	end
end

------------------------------------------------------------------ dev hooks (DevHooks exposes these)
function HeistEventService.devTriggerNow(kind: string?, siteId: string?, warningSeconds: number?): string
	if active then
		endEvent("Dev")
	end
	local k: Heists.Kind? = if kind == "SnackDrop" or kind == "Cargo" then (kind :: any) :: Heists.Kind else nil
	devForce = { kind = k, siteId = siteId, warning = math.max(tonumber(warningSeconds) or Heists.DevWarningSeconds, 0) }
	return string.format("heist queued: %s at %s in %ds", tostring(k or "random"), tostring(siteId or "random"),
		math.floor(devForce.warning))
end

function HeistEventService.devEnd(): string
	if not active then
		return "no heist running"
	end
	endEvent("Dev")
	return "heist ended"
end

function HeistEventService.status(): { [string]: any }
	local a = active
	if not a then
		return { phase = "Idle", nextAt = nextSlotStart(Util.now()) }
	end
	return { phase = a.phase, kind = a.kind, site = a.site.id, startsAt = a.startsAt, endsAt = a.endsAt, left = a.lootLeft }
end

------------------------------------------------------------------ lifecycle
function HeistEventService.init()
	-- Cash-in: EconomyService calls this after a Crumbton sale that included heist loot.
	EconomyService.onCitySold = function(player: Player, items: { Types.PickupItem }, crumbs: number)
		local a = active
		if not a then
			return
		end
		local mine = false
		for _, item in items do
			if a.loot[item.uid] then
				a.loot[item.uid] = nil
				a.lootLeft -= 1
				mine = true
			end
		end
		if mine then
			broadcast(a, "Cashed", { byUserId = player.UserId, crumbs = crumbs })
			if a.spawned and a.lootLeft <= 0 then
				endEvent("AllCashed")
			end
		end
	end

	PickupService.Grabbed.connect(function(ev: PickupService.PickupEvent)
		local a = active
		local player = ev.player
		if not a or not player or not a.loot[ev.item.uid] then
			return
		end
		local first = not a.alerted[player.UserId]
		alertRangers(a, player, ev.position, true)
		if first and a.kind == "Cargo" then
			broadcast(a, "Grabbed", { byUserId = player.UserId })
		end
	end)

	Players.PlayerRemoving:Connect(function(player: Player)
		local a = active
		if a then
			a.holds[player] = nil
		end
	end)
	setState(nil)
end

function HeistEventService.start()
	task.spawn(function()
		while true do
			local ok, err = pcall(tick)
			if not ok then
				warn("[HeistEventService] tick error: " .. tostring(err))
			end
			task.wait(0.5)
		end
	end)
end

return HeistEventService
