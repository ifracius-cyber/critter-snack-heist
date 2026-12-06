--!strict
-- SnackService: spawning per zone odds, server-timed grab holds, carry stack + attributes, drop, despawn,
-- extraction through a HollowGate (5 Hz, path-sampled), pantry (max 40, overflow auto-sold).
-- A uid lives in exactly one place: world (registry, carrier 0), a carrier's stack, or a profile (pantry/shelf).
local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Snacks = require(Shared.Config.Snacks)
local Zones = require(Shared.Config.Zones)
local Economy = require(Shared.Config.Economy)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local MovementService = require(script.Parent.MovementService)
local ZoneService = require(script.Parent.ZoneService)
local CritterService = require(script.Parent.CritterService)

type Entry = {
	item: Types.SnackItem,
	model: Model,
	root: BasePart,
	prompt: ProximityPrompt?,
	zoneId: string,
	spawnPart: BasePart?,
	reservedFor: number,
	isDropped: boolean,
	despawnAt: number,
}
export type SnackEvent = { player: Player?, item: Types.SnackItem, zoneId: string, position: Vector3, reason: string }
export type SpawnOpts = {
	zoneId: string?, isGolden: boolean?, reservedFor: number?, spawnPart: BasePart?,
	despawnAt: number?, fromPlotIndex: number?,
}
type Hold = { uid: string, t: number }

local TIER_ORDER: { Types.Tier } = { "Common", "Rare", "Epic", "Legendary" }
local TIER_COLOR: { [string]: Color3 } = {
	Common = Color3.fromRGB(190, 190, 190),
	Rare = Color3.fromRGB(70, 140, 255),
	Epic = Color3.fromRGB(170, 80, 255),
	Legendary = Color3.fromRGB(255, 200, 40),
}
local MAX_EXTRACT_STEP = Constants.SCURRY_SPEED * 0.2 * 1.5 + 4   -- studs per 5 Hz sample
local STACK_VISIBLE = Constants.HEAD_STACK_SACK_AT

local SnackService = {}

local registry: { [string]: Entry } = {}
local byModel: { [Model]: string } = {}
local carried: { [Player]: { string } } = {}
local holds: { [Player]: Hold } = {}
local gateTrack: { [Player]: Vector3 } = {}
local spawnOccupant: { [BasePart]: string } = {}
local runtimeFolder: Folder? = nil

local Grabbed: Util.Signal<SnackEvent> = Util.signal()
local Delivered: Util.Signal<SnackEvent> = Util.signal()
local Removed: Util.Signal<SnackEvent> = Util.signal()
local Extracted: Util.Signal<{ player: Player, count: number, value: number }> = Util.signal()
SnackService.Grabbed = Grabbed       -- any snack picked up (GoldenService filters isGolden)
SnackService.Delivered = Delivered   -- per snack, at extraction
SnackService.Removed = Removed       -- destroyed without delivery: "Expired" | "Returned" | "Restock" | "Season"
SnackService.Extracted = Extracted   -- once per extraction (tutorial / quests later)

------------------------------------------------------------------ models
local function folder(): Folder
	local f = runtimeFolder
	if f and f.Parent then
		return f
	end
	local made = Instance.new("Folder")
	made.Name = "RuntimeSnacks"
	made.Parent = workspace
	runtimeFolder = made
	return made
end

function SnackService.runtimeFolder(): Folder
	return folder()
end

-- Asset from ReplicatedStorage.Assets.Snacks[modelName], else a colored placeholder part.
function SnackService.buildModel(def: Types.SnackDef, isGolden: boolean): (Model, BasePart)
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local snackAssets = assets and assets:FindFirstChild("Snacks")
	local template = snackAssets and snackAssets:FindFirstChild(def.modelName)
	local model: Model
	if template and template:IsA("Model") then
		model = (template :: Model):Clone()
	else
		model = Instance.new("Model")
	end
	model.Name = def.id
	local root: BasePart? = model.PrimaryPart
	if not root then
		local found = model:FindFirstChildWhichIsA("BasePart", true)
		if found then
			root = found
		end
	end
	if not root then
		local part = Instance.new("Part")
		part.Name = "Placeholder"
		local s = 0.8 + def.weight * 0.3
		part.Size = Vector3.new(s, s, s)
		part.Color = TIER_COLOR[def.tier] or TIER_COLOR.Common
		part.Material = if isGolden then Enum.Material.Neon else Enum.Material.SmoothPlastic
		part.TopSurface = Enum.SurfaceType.Smooth
		part.BottomSurface = Enum.SurfaceType.Smooth
		part.Parent = model
		root = part
	end
	local r = root :: BasePart
	model.PrimaryPart = r
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local bp = d :: BasePart
			bp.Anchored = true
			bp.CanCollide = false
			bp.CanTouch = false
			bp.Massless = true
			if bp ~= r then
				local weld = Instance.new("WeldConstraint")
				weld.Part0 = r
				weld.Part1 = bp
				weld.Parent = bp
			end
		end
	end
	return model, r
end

local function setAttrs(e: Entry)
	local m = e.model
	local it = e.item
	m:SetAttribute("Uid", it.uid)
	m:SetAttribute("SnackId", it.snackId)
	m:SetAttribute("Tier", it.tier)
	m:SetAttribute("Value", it.value)
	m:SetAttribute("Weight", it.weight)
	m:SetAttribute("IsGolden", it.isGolden)
	m:SetAttribute("CarrierUserId", it.carrierUserId)
	m:SetAttribute("DespawnAt", e.despawnAt)
	m:SetAttribute("ReservedForUserId", e.reservedFor)
	m:SetAttribute("IsDropped", e.isDropped)
	m:SetAttribute("FromPlotIndex", it.fromPlotIndex)
end

------------------------------------------------------------------ carry bookkeeping
local function carryList(player: Player): { string }
	local list = carried[player]
	if not list then
		list = {}
		carried[player] = list
	end
	return list :: { string }
end

function SnackService.capacityOf(player: Player): number
	local p = DataService.get(player)
	local bagLevel = if p then p.season.den.bagLevel else 0
	return Formulas.carryMax(bagLevel, ShopService.ladderTier(player, "Backpack"))
end

local function updateCarry(player: Player)
	local weight, value = 0, 0
	for _, uid in carried[player] or {} do
		local e = registry[uid]
		if e then
			weight += e.item.weight
			value += e.item.value
		end
	end
	Util.setAttr(player, "CarryWeight", weight)
	Util.setAttr(player, "CarryValue", value)
	Util.setAttr(player, "CarryCapacity", SnackService.capacityOf(player))
	CritterService.refresh(player)
	MovementService.refresh(player)
end

local function headOf(player: Player): BasePart?
	local char = player.Character
	if not char then
		return nil
	end
	local head = char:FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		return head :: BasePart
	end
	return Util.getRoot(player)
end

-- Welds the stack above the head. Over STACK_VISIBLE items the rest share the top slot (client shows a sack).
local function restack(player: Player)
	local head = headOf(player)
	local list = carried[player]
	if not head or not list then
		return
	end
	local h = head :: BasePart
	local height = h.Size.Y / 2 + 0.5
	for i, uid in list do
		local e = registry[uid]
		if e then
			local old = e.root:FindFirstChild("CarryWeld")
			if old then
				old:Destroy()
			end
			local size = e.root.Size.Y
			if i <= STACK_VISIBLE then
				height += size / 2
			end
			e.model:PivotTo(h.CFrame * CFrame.new(0, height, 0))
			if i <= STACK_VISIBLE then
				height += size / 2 + 0.1
			end
			for _, d in e.model:GetDescendants() do
				if d:IsA("BasePart") then
					(d :: BasePart).Anchored = false
				end
			end
			local weld = Instance.new("WeldConstraint")
			weld.Name = "CarryWeld"
			weld.Part0 = h
			weld.Part1 = e.root
			weld.Parent = e.root
		end
	end
end

local function groundAt(pos: Vector3): Vector3
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local exclude = Util.characters()
	table.insert(exclude, folder())
	params.FilterDescendantsInstances = exclude
	local hit = workspace:Raycast(pos + Vector3.new(0, 3, 0), Vector3.new(0, -30, 0), params)
	if hit then
		return hit.Position + Vector3.new(0, 1, 0)
	end
	return pos
end

local function placeInWorld(e: Entry, pos: Vector3, dropped: boolean)
	local weld = e.root:FindFirstChild("CarryWeld")
	if weld then
		weld:Destroy()
	end
	for _, d in e.model:GetDescendants() do
		if d:IsA("BasePart") then
			(d :: BasePart).Anchored = true
		end
	end
	local ground = groundAt(pos)
	e.model:PivotTo(CFrame.new(ground))
	e.item.carrierUserId = 0
	e.isDropped = dropped
	e.despawnAt = if dropped then Util.now() + Constants.DROPPED_LIFETIME else 0
	e.zoneId = ZoneService.zoneAt(ground) or ""
	if e.prompt then
		(e.prompt :: ProximityPrompt).Enabled = true
	end
	setAttrs(e)
end

------------------------------------------------------------------ spawn / remove
local handleGrab: (Player, Model, Types.HoldPhase) -> ()

function SnackService.spawnSnack(def: Types.SnackDef, cf: CFrame, opts: SpawnOpts): string
	local uid = HttpService:GenerateGUID(false)
	local isGolden = opts.isGolden == true
	local item: Types.SnackItem = {
		uid = uid, snackId = def.id, tier = def.tier, value = def.value, weight = def.weight,
		isGolden = isGolden, carrierUserId = 0, fromPlotIndex = opts.fromPlotIndex or 0, crewBonus = 0,
	}
	local model, root = SnackService.buildModel(def, isGolden)
	model:PivotTo(cf)
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "GrabPrompt"
	prompt.ActionText = "Grab"
	prompt.ObjectText = def.displayName
	prompt.HoldDuration = Constants.GRAB_HOLD
	prompt.MaxActivationDistance = Constants.GRAB_RANGE
	prompt.RequiresLineOfSight = false
	prompt.Parent = root
	local e: Entry = {
		item = item, model = model, root = root, prompt = prompt,
		zoneId = opts.zoneId or "", spawnPart = opts.spawnPart,
		reservedFor = opts.reservedFor or 0, isDropped = false, despawnAt = opts.despawnAt or 0,
	}
	registry[uid] = e
	byModel[model] = uid
	if opts.spawnPart then
		spawnOccupant[opts.spawnPart] = uid
	end
	setAttrs(e)
	CollectionService:AddTag(model, "Snack")
	model.Parent = folder()
	-- Server-side prompt events run the same validated path as RequestGrabSnack.
	prompt.PromptButtonHoldBegan:Connect(function(player: Player)
		handleGrab(player, model, "Begin")
	end)
	prompt.Triggered:Connect(function(player: Player)
		handleGrab(player, model, "Complete")
	end)
	return uid
end

function SnackService.removeSnack(uid: string, reason: string, byPlayer: Player?)
	local e = registry[uid]
	if not e then
		return
	end
	local position = e.root.Position
	registry[uid] = nil
	byModel[e.model] = nil
	if e.spawnPart and spawnOccupant[e.spawnPart] == uid then
		spawnOccupant[e.spawnPart] = nil
	end
	if e.item.carrierUserId ~= 0 then
		local carrier = Players:GetPlayerByUserId(e.item.carrierUserId)
		if carrier then
			local list = carried[carrier]
			local i = list and table.find(list, uid)
			if list and i then
				table.remove(list, i)
				updateCarry(carrier)
			end
		end
	end
	e.model:Destroy()
	Removed.fire({ player = byPlayer, item = e.item, zoneId = e.zoneId, position = position, reason = reason })
end

------------------------------------------------------------------ queries
function SnackService.getCarried(player: Player): { string }
	return table.clone(carried[player] or {})
end

function SnackService.itemOf(uid: string): Types.SnackItem?
	local e = registry[uid]
	return if e then e.item else nil
end

function SnackService.carriedValue(player: Player): number
	local v = 0
	for _, uid in carried[player] or {} do
		local e = registry[uid]
		if e then
			v += e.item.value
		end
	end
	return v
end

-- World-snack info for server checks (Ranger Return). Nil if not a live registry snack.
function SnackService.worldInfo(model: Model): { uid: string, item: Types.SnackItem, dropped: boolean, position: Vector3 }?
	local uid = byModel[model]
	local e = uid and registry[uid]
	if not uid or not e then
		return nil
	end
	return { uid = uid, item = e.item, dropped = e.isDropped, position = e.root.Position }
end

------------------------------------------------------------------ grab / drop
local function grabError(player: Player, e: Entry): Types.ErrorCode?
	if Util.strAttr(player, "Role", "Critter") ~= "Critter" then
		return "WrongRole"
	end
	local state = Util.strAttr(player, "CritterState", "Safe")
	if state == "InPen" or state == "Bubbled" or state == "Hidden" then
		return "WrongState"
	end
	if e.item.carrierUserId ~= 0 then
		return "Unavailable"
	end
	if e.reservedFor ~= 0 and e.reservedFor ~= player.UserId then
		return "NotEligible"
	end
	if e.zoneId ~= "" then
		if ZoneService.getState(e.zoneId) == "Restocking" then
			return "ZoneClosed"
		end
		local zone = Zones[e.zoneId]
		local p = DataService.get(player)
		if zone and p and p.season.den.denLevel < zone.unlockDenLevel then
			return "Locked"
		end
	end
	local root = Util.getRoot(player)
	if not root or (root.Position - e.root.Position).Magnitude > Constants.GRAB_RANGE + Constants.RANGE_SLACK then
		return "TooFar"
	end
	if Util.numAttr(player, "CarryWeight", 0) + e.item.weight > SnackService.capacityOf(player) then
		return "BagFull"
	end
	return nil
end

local function attach(player: Player, e: Entry)
	e.item.carrierUserId = player.UserId
	e.isDropped = false
	e.despawnAt = 0
	if e.spawnPart and spawnOccupant[e.spawnPart] == e.item.uid then
		spawnOccupant[e.spawnPart] = nil
	end
	if e.prompt then
		(e.prompt :: ProximityPrompt).Enabled = false
	end
	setAttrs(e)
	table.insert(carryList(player), e.item.uid)
	gateTrack[player] = gateTrack[player] or (Util.getRoot(player) or e.root).Position
	restack(player)
	updateCarry(player)
	Util.effect("snack_grab", e.root.Position, player.UserId)
	Grabbed.fire({ player = player, item = e.item, zoneId = e.zoneId, position = e.root.Position, reason = "Grab" })
end

handleGrab = function(player: Player, model: Model, phase: Types.HoldPhase)
	if not DataService.isLoaded(player) then
		return
	end
	if phase == "Cancel" then
		holds[player] = nil
		return
	end
	local uid = byModel[model]
	local e = uid and registry[uid]
	if not uid or not e then
		return
	end
	local err = grabError(player, e)
	if err then
		holds[player] = nil
		if phase == "Complete" and (err == "BagFull" or err == "Locked" or err == "ZoneClosed") then
			Util.toast(player, if err == "BagFull" then "bag_full" elseif err == "Locked" then "zone_locked" else "zone_closed")
		end
		return
	end
	if phase == "Begin" then
		holds[player] = { uid = uid, t = os.clock() }
		return
	end
	local hold = holds[player]
	holds[player] = nil
	if not hold or hold.uid ~= uid or os.clock() - hold.t < Constants.GRAB_HOLD - Constants.HOLD_SLACK then
		return
	end
	attach(player, e)
end

-- Drops the given carried uids as world pickups (IsDropped, 20 s lifetime) around `at`.
function SnackService.dropSnacks(player: Player, uids: { string }, at: Vector3?)
	local list = carried[player]
	if not list then
		return
	end
	local root = Util.getRoot(player)
	local base = at or (if root then root.Position else gateTrack[player])
	if not base then
		return
	end
	local origin = base :: Vector3
	for _, uid in uids do
		local i = table.find(list, uid)
		local e = registry[uid]
		if i and e then
			table.remove(list, i)
			local angle = math.random() * math.pi * 2
			local offset = Vector3.new(math.cos(angle), 0, math.sin(angle)) * (1.5 + math.random() * 2)
			placeInWorld(e, origin + offset, true)
		end
	end
	if #list == 0 then
		gateTrack[player] = nil
	end
	restack(player)
	updateCarry(player)
end

local function dropAll(player: Player, at: Vector3?)
	local list = carried[player]
	if list and #list > 0 then
		SnackService.dropSnacks(player, table.clone(list), at)
	end
end

------------------------------------------------------------------ extraction
-- TODO("v0.4 multi-place"): City and Hollow become separate places. Extraction will become "reach a City exit,
-- bank carried snacks, TeleportService to the Hollow". The same-server HollowGate path below is kept only so a
-- single-place Studio graybox stays playable; do not extend it.
local function crossedGate(a: Vector3, b: Vector3): boolean
	local gates = Util.tagged("HollowGate")
	if #gates == 0 then
		return false
	end
	local steps = math.clamp(math.ceil((b - a).Magnitude), 1, 60)
	for i = 0, steps do
		local pt = a:Lerp(b, i / steps)
		for _, gate in gates do
			if Util.contains(gate, pt, 0.5) then
				return true
			end
		end
	end
	return false
end

local function crewBonusFor(player: Player, pos: Vector3): number
	local crewId = Util.strAttr(player, "CrewId", "")
	if crewId == "" then
		return 0
	end
	local n = 0
	for _, other in Players:GetPlayers() do
		if other ~= player and Util.strAttr(other, "CrewId", "") == crewId then
			local r = Util.getRoot(other)
			if r and (r.Position - pos).Magnitude <= Constants.CREW_RANGE then
				n += 1
			end
		end
	end
	return Formulas.crewBonus(n)
end

local function extract(player: Player, pos: Vector3)
	local p = DataService.get(player)
	local list = carried[player]
	if not p or not list or #list == 0 then
		return
	end
	carried[player] = {}
	gateTrack[player] = nil
	local den = p.season.den
	local crew = crewBonusFor(player, pos)
	local overflow: { string } = {}
	local haul, count = 0, 0
	for _, uid in list do
		local e = registry[uid]
		if e then
			local item = e.item
			item.crewBonus = crew
			haul += item.value
			count += 1
			if #den.pantry < Constants.PANTRY_MAX then
				local pi: Types.PantryItem = { snackId = item.snackId, crewBonus = crew }
				table.insert(den.pantry, pi)
			else
				table.insert(overflow, item.snackId)
			end
			p.permanent.snackBook[item.snackId] = (p.permanent.snackBook[item.snackId] or 0) + 1
			if item.isGolden then
				p.season.goldenFinds += 1
			end
			registry[uid] = nil
			byModel[e.model] = nil
			e.model:Destroy()
			Delivered.fire({ player = player, item = item, zoneId = e.zoneId, position = pos, reason = "Delivered" })
		end
	end
	if count == 0 then
		updateCarry(player)
		return
	end
	p.permanent.pawXp += Formulas.heistPawXp(haul)
	EconomyService.noteExtraction(player)
	DataService.markChanged(player, { "season", "den", "pantry" })
	DataService.markChanged(player, { "season", "goldenFinds" })
	DataService.markChanged(player, { "permanent", "snackBook" })
	DataService.markChanged(player, { "permanent", "pawXp" })
	if #overflow > 0 then
		EconomyService.sellOverflow(player, overflow)
	end
	updateCarry(player)
	Util.toast(player, "snacks_home", { count = count, value = haul })
	Util.effect("safe_extract", pos, player.UserId)
	Extracted.fire({ player = player, count = count, value = haul })
end

local function extractionTick()
	for player, list in carried do
		if #list == 0 then
			continue
		end
		local root = Util.getRoot(player)
		if not root then
			continue
		end
		local pos = root.Position
		local prev = gateTrack[player]
		if prev then
			local step = (pos - prev).Magnitude
			if step <= MAX_EXTRACT_STEP and crossedGate(prev, pos) then
				extract(player, pos)
				continue
			end
			if Util.inHollow(pos) and not Util.inHollow(prev) then
				-- Entered the Hollow without crossing a gate (teleport / wall hop): spill at last valid spot.
				RemoteGuard.strike(player, "HollowWithoutGate")
				dropAll(player, prev)
				continue
			end
		end
		gateTrack[player] = pos
	end
end

------------------------------------------------------------------ zone restock
local function parseOdds(s: string): { [string]: number }?
	local odds: { [string]: number } = {}
	local any = false
	for letter, num in string.gmatch(s, "(%a)(%d+%.?%d*)") do
		odds[letter] = tonumber(num) or 0
		any = true
	end
	return if any then odds else nil
end

local function rollTier(odds: { [string]: number }): Types.Tier
	local c, r, ep, l = odds.C or 0, odds.R or 0, odds.E or 0, odds.L or 0
	local total = c + r + ep + l
	if total <= 0 then
		return "Common"
	end
	local x = math.random() * total
	if x < c then
		return "Common"
	elseif x < c + r then
		return "Rare"
	elseif x < c + r + ep then
		return "Epic"
	end
	return "Legendary"
end

-- Regular spawns never use Golden-only snacks: a tier with no regular snack in the zone falls back downward.
local function pickSnack(zoneId: string, tier: Types.Tier): Types.SnackDef?
	local idx = table.find(TIER_ORDER, tier) or 1
	for t = idx, 1, -1 do
		local candidates: { Types.SnackDef } = {}
		for _, def in Snacks do
			if not def.isGoldenOnly and def.tier == TIER_ORDER[t] and table.find(def.zoneIds, zoneId) then
				table.insert(candidates, def)
			end
		end
		if #candidates > 0 then
			return candidates[math.random(1, #candidates)]
		end
	end
	return nil
end

local function spawnAt(zoneId: string, part: BasePart, zoneOdds: { [string]: number }, offset: Vector3)
	local odds = parseOdds(Util.strAttr(part, "Odds", "")) or zoneOdds
	local def = pickSnack(zoneId, rollTier(odds))
	if def then
		local cf = part.CFrame * CFrame.new(0, part.Size.Y / 2 + 1, 0) + offset
		SnackService.spawnSnack(def, cf, { zoneId = zoneId, spawnPart = if offset == Vector3.zero then part else nil })
	end
end

local function restockZone(zoneId: string)
	local zone = Zones[zoneId]
	if not zone then
		return
	end
	local zoneOdds: { [string]: number } = { C = zone.odds.C, R = zone.odds.R, E = zone.odds.E, L = zone.odds.L }
	local rush = ShopService.isSnackRush()
	for _, part in ZoneService.spawnsFor(zoneId) do
		local occupant = spawnOccupant[part]
		if not occupant or not registry[occupant] then
			spawnAt(zoneId, part, zoneOdds, Vector3.zero)
		end
		-- Snack Rush: +50% spawns
		if rush and math.random() < Economy.SnackRushSpawnMult - 1 then
			spawnAt(zoneId, part, zoneOdds, Vector3.new(math.random(-3, 3), 0, math.random(-3, 3)))
		end
	end
end

local function clearZone(zoneId: string)
	for uid, e in registry do
		if e.zoneId == zoneId and e.item.carrierUserId == 0 then
			SnackService.removeSnack(uid, "Restock")
		end
	end
end

------------------------------------------------------------------ lifecycle
function SnackService.init()
	folder()

	RemoteGuard.onEvent("RequestGrabSnack", function(v: any): Types.GrabSnackPayload?
		if type(v) ~= "table" then
			return nil
		end
		local phase = RemoteGuard.V.enum(v.phase, { "Begin", "Complete", "Cancel" })
		local snack = RemoteGuard.V.tagged(v.snack, "Model", "Snack")
		if not phase or not snack then
			return nil
		end
		return { phase = phase :: any, snack = snack :: Model }
	end, function(player: Player, payload: Types.GrabSnackPayload)
		handleGrab(player, payload.snack, payload.phase)
	end)

	RemoteGuard.onEvent("RequestDropSnack", function(v: any): Types.DropSnackPayload?
		if type(v) ~= "table" then
			return nil
		end
		if v.uid == nil then
			return { uid = nil }
		end
		local uid = RemoteGuard.V.str(v.uid)
		if not uid then
			return nil
		end
		return { uid = uid }
	end, function(player: Player, payload: Types.DropSnackPayload)
		local list = carried[player]
		if not list or #list == 0 then
			return
		end
		local uid = payload.uid or list[#list]
		if table.find(list, uid) then
			SnackService.dropSnacks(player, { uid })
		end
	end)

	ZoneService.StateChanged.connect(function(ev: ZoneService.ZoneEvent)
		if ev.state == "Restocking" then
			clearZone(ev.zoneId)
		elseif ev.state == "Open" then
			restockZone(ev.zoneId)
		end
	end)

	DataService.ProfileLoaded.connect(function(player: Player)
		Util.setAttr(player, "CarryWeight", 0)
		Util.setAttr(player, "CarryValue", 0)
		Util.setAttr(player, "CarryCapacity", SnackService.capacityOf(player))
	end)

	-- §5.3 on leave: carried snacks spill where the player was.
	DataService.ProfileReleasing.connect(function(player: Player)
		dropAll(player, nil)
		carried[player] = nil
		holds[player] = nil
		gateTrack[player] = nil
	end)

	Players.PlayerAdded:Connect(function(player: Player)
		player.CharacterRemoving:Connect(function()
			dropAll(player, nil)
		end)
	end)
end

-- Season rollover (live): carried snacks of that player vanish.
function SnackService.clearCarried(player: Player)
	for _, uid in table.clone(carried[player] or {}) do
		SnackService.removeSnack(uid, "Season")
	end
	carried[player] = {}
	gateTrack[player] = nil
	updateCarry(player)
end

function SnackService.start()
	task.spawn(function()
		while true do
			task.wait(0.2)
			extractionTick()
		end
	end)
	task.spawn(function()
		while true do
			task.wait(1)
			local now = Util.now()
			for uid, e in registry do
				if e.item.carrierUserId == 0 and e.despawnAt > 0 and now >= e.despawnAt then
					SnackService.removeSnack(uid, "Expired")
				end
			end
			for _, player in DataService.loadedPlayers() do
				Util.setAttr(player, "CarryCapacity", SnackService.capacityOf(player))
			end
		end
	end)
end

return SnackService
