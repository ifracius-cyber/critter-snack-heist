--!strict
-- PickupService (replaces SnackService; SPEC v0.4 §2.1, §3.6, §8.1 `Pickup`): runtime pickups of every kind
-- (Snack, Ingredient, Crate, Key, CrumbPouch, Gadget), zone restocks, server-timed grab holds (Bandit only;
-- crate 1.5 s, others 0.3 s), carry stack + attributes, drops (KO spill, 20 s lifetime), Ranger returns,
-- and the saved carry block (Pending carry after a calm disconnect).
-- A uid lives in exactly one place: the world registry (carrier 0), one carrier's list, or a profile.
-- Tunnel banking lives in TravelService (takeAll); arrests in PenService (takeAll, returned = removed).
local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local SeasonClock = require(Shared.SeasonClock)
local PlaceRole = require(Shared.PlaceRole)
local Snacks = require(Shared.Config.Snacks)
local Zones = require(Shared.Config.Zones)
local Economy = require(Shared.Config.Economy)
local Ingredients = require(Shared.Config.Ingredients)
local Gadgets = require(Shared.Config.Gadgets)
local Backpack = require(Shared.Config.Backpack)   -- C8 slot model
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local MovementService = require(script.Parent.MovementService)
local ZoneService = require(script.Parent.ZoneService)
local CritterService = require(script.Parent.CritterService)
local SeasonService = require(script.Parent.SeasonService)

type Entry = {
	item: Types.PickupItem,
	model: Model,
	root: BasePart,
	prompt: ProximityPrompt?,
	zoneId: string,
	spawnPart: BasePart?,
	reservedFor: number,
	isDropped: boolean,
	despawnAt: number,
}
export type PickupEvent = { player: Player?, item: Types.PickupItem, zoneId: string, position: Vector3, reason: string }
export type SpawnOpts = {
	zoneId: string?, isGolden: boolean?, reservedFor: number?, spawnPart: BasePart?,
	despawnAt: number?, fromPlotIndex: number?, crumbs: number?, keyColor: string?, rarity: string?,
	contents: { string }?, dropped: boolean?,
}
type Hold = { uid: string, t: number }

local TIER_ORDER: { Types.Tier } = { "Common", "Rare", "Epic", "Legendary" }
local TIER_COLOR: { [string]: Color3 } = {
	Common = Color3.fromRGB(190, 190, 190),
	Rare = Color3.fromRGB(70, 140, 255),
	Epic = Color3.fromRGB(170, 80, 255),
	Legendary = Color3.fromRGB(255, 200, 40),
}
local KEY_COLOR: { [string]: Color3 } = {
	Green = Color3.fromRGB(80, 200, 90), Purple = Color3.fromRGB(160, 80, 220), Gold = Color3.fromRGB(255, 200, 40),
}
local STACK_VISIBLE = Constants.HEAD_STACK_SACK_AT

local PickupService = {}

local registry: { [string]: Entry } = {}
local byModel: { [Model]: string } = {}
local carried: { [Player]: { string } } = {}
local holds: { [Player]: Hold } = {}
local tripValue: { [Player]: number } = {}
local spawnOccupant: { [BasePart]: string } = {}
local runtimeFolder: Folder? = nil

local Grabbed: Util.Signal<PickupEvent> = Util.signal()
local Removed: Util.Signal<PickupEvent> = Util.signal()
local CarryChanged: Util.Signal<Player> = Util.signal()
PickupService.Grabbed = Grabbed           -- any pickup picked up (HeatService, GoldenService)
PickupService.Removed = Removed           -- destroyed without banking: "Expired" | "Returned" | "Restock" | "Season" | "Arrest"
PickupService.CarryChanged = CarryChanged
-- Delivered fires per item at tunnel banking (TravelService fires it; GoldenService listens).
local Delivered: Util.Signal<PickupEvent> = Util.signal()
PickupService.Delivered = Delivered

------------------------------------------------------------------ models
local function folder(): Folder
	local f = runtimeFolder
	if f and f.Parent then
		return f
	end
	local made = Instance.new("Folder")
	made.Name = "RuntimePickups"
	made.Parent = workspace
	runtimeFolder = made
	return made
end

function PickupService.runtimeFolder(): Folder
	return folder()
end

local function finishModel(model: Model, root: BasePart): (Model, BasePart)
	model.PrimaryPart = root
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local bp = d :: BasePart
			bp.Anchored = true
			bp.CanCollide = false
			bp.CanTouch = false
			bp.Massless = true
			if bp ~= root then
				local weld = Instance.new("WeldConstraint")
				weld.Part0 = root
				weld.Part1 = bp
				weld.Parent = bp
			end
		end
	end
	return model, root
end

-- Asset from ReplicatedStorage.Assets.<folder>[name], else a colored placeholder part.
local function buildGeneric(assetFolder: string, name: string, size: number, color: Color3, neon: boolean): (Model, BasePart)
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local sub = assets and assets:FindFirstChild(assetFolder)
	local template = sub and sub:FindFirstChild(name)
	local model: Model
	if template and template:IsA("Model") then
		model = (template :: Model):Clone()
	else
		model = Instance.new("Model")
	end
	model.Name = name
	local root: BasePart? = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
	if not root then
		local part = Instance.new("Part")
		part.Name = "Placeholder"
		part.Size = Vector3.new(size, size, size)
		part.Color = color
		part.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
		part.Parent = model
		root = part
	end
	return finishModel(model, root :: BasePart)
end

function PickupService.buildModel(def: Types.SnackDef, isGolden: boolean): (Model, BasePart)
	return buildGeneric("Snacks", def.modelName, 0.8 + def.weight * 0.3, TIER_COLOR[def.tier] or TIER_COLOR.Common, isGolden)
end

local function buildFor(item: Types.PickupItem): (Model, BasePart)
	if item.kind == "Snack" then
		local def = Snacks[item.itemId]
		if def then
			return PickupService.buildModel(def, item.isGolden)
		end
	elseif item.kind == "Key" then
		return buildGeneric("Keys", item.itemId, 0.8, KEY_COLOR[item.keyColor or "Green"] or KEY_COLOR.Green, true)
	elseif item.kind == "Crate" then
		return buildGeneric("Crates", item.itemId, 2.5, Color3.fromRGB(150, 110, 70), false)
	elseif item.kind == "CrumbPouch" then
		return buildGeneric("Pickups", "CrumbPouch", 1, Color3.fromRGB(230, 190, 120), false)
	elseif item.kind == "Gadget" then
		return buildGeneric("Gadgets", item.itemId, 1, TIER_COLOR[item.rarity or "Common"] or TIER_COLOR.Common, true)
	elseif item.kind == "Ingredient" then
		return buildGeneric("Ingredients", item.itemId, 0.9, Color3.fromRGB(120, 200, 110), false)
	end
	return buildGeneric("Pickups", item.itemId, 1, TIER_COLOR.Common, false)
end

local function setAttrs(e: Entry)
	local m = e.model
	local it = e.item
	m:SetAttribute("Uid", it.uid)
	m:SetAttribute("Kind", it.kind)
	m:SetAttribute("ItemId", it.itemId)
	m:SetAttribute("SnackId", if it.kind == "Snack" then it.itemId else "")   -- v1 client compatibility
	m:SetAttribute("Tier", it.tier)
	m:SetAttribute("Value", it.value)
	m:SetAttribute("Weight", it.weight)
	m:SetAttribute("IsGolden", it.isGolden)
	m:SetAttribute("CarrierUserId", it.carrierUserId)
	m:SetAttribute("DespawnAt", e.despawnAt)
	m:SetAttribute("ReservedForUserId", e.reservedFor)
	m:SetAttribute("IsDropped", e.isDropped)
	m:SetAttribute("FromPlotIndex", it.fromPlotIndex)
	m:SetAttribute("KeyColor", it.keyColor or "")
	m:SetAttribute("Crumbs", it.crumbs)
	m:SetAttribute("Rarity", it.rarity or "")
	m:SetAttribute("Slots", Backpack.slotCost(it.kind, it.tier))   -- C8: grid cells (0 = pocket item)
	if it.carrierUserId == 0 then
		m:SetAttribute("CarryIndex", 0)                            -- C8: index in the carrier's list (updateCarry)
	end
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

function PickupService.capacityOf(player: Player): number
	local p = DataService.get(player)
	local bagLevel = if p then p.season.den.bagLevel else 0
	-- C13: the species carry stat scales capacity (Hamster x1.20 ... Squirrel x0.86), so it reaches slots too
	return Formulas.carryMaxFor(bagLevel, ShopService.ladderTier(player, "Backpack"), player:GetAttribute("Species") :: string?)
end

-- C8 slot model (Config/Backpack): grid slots mapped from capacityOf, and the cells the carry uses.
function PickupService.slotsOf(player: Player): number
	return Backpack.slotCount(PickupService.capacityOf(player))
end

function PickupService.slotsUsed(player: Player): number
	local used = 0
	for _, uid in carried[player] or {} do
		local e = registry[uid]
		if e then
			used += Backpack.slotCost(e.item.kind, e.item.tier)
		end
	end
	return used
end

local function setCapacityAttrs(player: Player)
	Util.setAttr(player, "CarryCapacity", PickupService.capacityOf(player))
	Util.setAttr(player, "CarrySlots", PickupService.slotsOf(player))
end

local function toCarryItem(it: Types.PickupItem): Types.CarryItem
	return {
		kind = it.kind, itemId = it.itemId, tier = it.tier, value = it.value, weight = it.weight,
		isGolden = it.isGolden, rarity = it.rarity, crateContents = it.crateContents,
	}
end

-- Mirrors the carry into the saved carry block (city only) and attributes.
local function updateCarry(player: Player)
	local weight, value, count = 0, 0, 0
	local keys: { Types.KeyColor } = {}
	local items: { Types.CarryItem } = {}
	local hasCrate = false
	local slotsUsed = 0
	for i, uid in carried[player] or {} do
		local e = registry[uid]
		if e then
			count += 1
			weight += e.item.weight
			value += e.item.value
			slotsUsed += Backpack.slotCost(e.item.kind, e.item.tier)
			-- C8: carried-list index (= RequestSellSnacks `indices` for carts / Dock) for the Backpack UI.
			e.model:SetAttribute("CarryIndex", i)
			if e.item.kind == "Key" and e.item.keyColor then
				table.insert(keys, e.item.keyColor :: any)
			else
				table.insert(items, toCarryItem(e.item))
			end
			if e.item.kind == "Crate" then
				hasCrate = true
			end
		end
	end
	Util.setAttr(player, "CarryWeight", weight)
	Util.setAttr(player, "CarryValue", value)
	Util.setAttr(player, "CarryCount", count)
	Util.setAttr(player, "CarryingCrate", hasCrate)
	Util.setAttr(player, "CarrySlotsUsed", slotsUsed)
	setCapacityAttrs(player)
	Util.setAttr(player, "Keys", table.concat(keys :: { string }, ","))
	local p = DataService.get(player)
	if p and PlaceRole.kind == "City" then
		p.carry.items = items
		p.carry.keys = keys
		local anything = count > 0 or p.carry.pocketCrumbs > 0 or #p.carry.saddle > 0
		if p.carry.status ~= "Pending" then
			p.carry.status = if anything then "InCity" else "None"
		end
		DataService.markChanged(player, { "carry" })
	end
	CritterService.refresh(player)
	MovementService.refresh(player)
	CarryChanged.fire(player)
end
PickupService.updateCarry = updateCarry

local function headOf(player: Player): BasePart?
	local char = player.Character
	local head = char and char:FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		return head :: BasePart
	end
	return Util.getRoot(player)
end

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

-- Feedback #2 A2: snacks used to hang ~1 stud over shelves/floors (pivot placed 1 stud above the surface).
-- Drops the model straight down onto the first VISIBLE surface just under it (within 2.5 studs), so it rests on
-- the shelf mesh rather than on an invisible collision box or in mid-air. Never lifts it.
local function settle(model: Model)
	local cf, size = model:GetBoundingBox()
	local bottom = cf.Position - Vector3.new(0, size.Y / 2, 0)
	local exclude = Util.characters()
	table.insert(exclude, folder())
	table.insert(exclude, model)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	for _ = 1, 6 do
		params.FilterDescendantsInstances = exclude
		local hit = workspace:Raycast(bottom + Vector3.new(0, 0.6, 0), Vector3.new(0, -3.1, 0), params)
		if not hit then
			return
		end
		if hit.Instance.Transparency >= 0.99 then
			table.insert(exclude, hit.Instance)
		else
			local drop = bottom.Y - hit.Position.Y - 0.03
			if drop > 0 then
				model:PivotTo(model:GetPivot() - Vector3.new(0, drop, 0))
			end
			return
		end
	end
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
	settle(e.model)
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

local function holdTime(kind: Types.PickupKind): number
	return if kind == "Crate" then Constants.CRATE_HOLD else Constants.GRAB_HOLD
end

local function register(item: Types.PickupItem, cf: CFrame, opts: SpawnOpts): string
	local model, root = buildFor(item)
	model:PivotTo(cf)
	settle(model)
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "GrabPrompt"
	prompt.ActionText = "Grab"
	prompt.ObjectText = item.itemId
	prompt.HoldDuration = holdTime(item.kind)
	prompt.MaxActivationDistance = Constants.GRAB_RANGE
	prompt.RequiresLineOfSight = false
	prompt.Parent = root
	local dropped = opts.dropped == true
	local e: Entry = {
		item = item, model = model, root = root, prompt = prompt,
		zoneId = opts.zoneId or "", spawnPart = opts.spawnPart,
		reservedFor = opts.reservedFor or 0, isDropped = dropped,
		despawnAt = opts.despawnAt or (if dropped then Util.now() + Constants.DROPPED_LIFETIME else 0),
	}
	registry[item.uid] = e
	byModel[model] = item.uid
	if opts.spawnPart then
		spawnOccupant[opts.spawnPart] = item.uid
	end
	setAttrs(e)
	CollectionService:AddTag(model, "Pickup")
	model.Parent = folder()
	prompt.PromptButtonHoldBegan:Connect(function(player: Player)
		handleGrab(player, model, "Begin")
	end)
	prompt.Triggered:Connect(function(player: Player)
		handleGrab(player, model, "Complete")
	end)
	return item.uid
end

-- Generic spawn from a CarryItem-like description.
function PickupService.spawnItem(ci: Types.CarryItem, cf: CFrame, opts: SpawnOpts): string
	local item: Types.PickupItem = {
		uid = HttpService:GenerateGUID(false),
		kind = ci.kind, itemId = ci.itemId, tier = ci.tier, value = ci.value, weight = ci.weight,
		isGolden = ci.isGolden, rarity = ci.rarity or opts.rarity, crateContents = ci.crateContents or opts.contents,
		keyColor = opts.keyColor, crumbs = opts.crumbs or 0,
		carrierUserId = 0, fromPlotIndex = opts.fromPlotIndex or 0, crewBonus = 0,
	}
	return register(item, cf, opts)
end

function PickupService.spawnSnack(def: Types.SnackDef, cf: CFrame, opts: SpawnOpts): string
	return PickupService.spawnItem({
		kind = "Snack", itemId = def.id, tier = def.tier, value = def.value, weight = def.weight,
		isGolden = opts.isGolden == true,
	}, cf, opts)
end

function PickupService.spawnPouch(crumbs: number, cf: CFrame, opts: SpawnOpts): string
	local o = table.clone(opts)
	o.crumbs = crumbs
	return PickupService.spawnItem({
		kind = "CrumbPouch", itemId = "pouch", tier = "Common", value = crumbs, weight = 0, isGolden = false,
	}, cf, o)
end

function PickupService.removePickup(uid: string, reason: string, byPlayer: Player?)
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
		local carrier = Actor.byUserId(e.item.carrierUserId)
		local list = carrier and carried[carrier]
		local i = list and table.find(list, uid)
		if carrier and list and i then
			table.remove(list, i)
			restack(carrier)
			updateCarry(carrier)
		end
	end
	e.model:Destroy()
	Removed.fire({ player = byPlayer, item = e.item, zoneId = e.zoneId, position = position, reason = reason })
end
PickupService.removeSnack = PickupService.removePickup   -- v1 name

------------------------------------------------------------------ queries
function PickupService.getCarried(player: Player): { string }
	return table.clone(carried[player] or {})
end

function PickupService.carriedEntries(player: Player): { EconomyService.CarriedEntry }
	local out: { EconomyService.CarriedEntry } = {}
	for _, uid in carried[player] or {} do
		local e = registry[uid]
		if e then
			table.insert(out, { uid = uid, item = e.item })
		end
	end
	return out
end

function PickupService.itemOf(uid: string): Types.PickupItem?
	local e = registry[uid]
	return if e then e.item else nil
end

function PickupService.carriedValue(player: Player): number
	local v = 0
	for _, uid in carried[player] or {} do
		local e = registry[uid]
		if e and e.item.kind ~= "Key" then
			v += e.item.value
		end
	end
	return v
end

function PickupService.isCarrying(player: Player): boolean
	return #(carried[player] or {}) > 0
end

function PickupService.tripValue(player: Player): number
	return tripValue[player] or 0
end

function PickupService.resetTrip(player: Player)
	tripValue[player] = 0
end

function PickupService.worldInfo(model: Model): { uid: string, item: Types.PickupItem, dropped: boolean, position: Vector3 }?
	local uid = byModel[model]
	local e = uid and registry[uid]
	if not uid or not e then
		return nil
	end
	return { uid = uid, item = e.item, dropped = e.isDropped, position = e.root.Position }
end

------------------------------------------------------------------ grab / drop
local function grabError(player: Player, e: Entry): Types.ErrorCode?
	if Util.team(player) ~= "Bandit" then
		return "WrongTeam"
	end
	local state = Util.strAttr(player, "CritterState", "Free")
	if state ~= "Free" and state ~= "Immune" then
		return "WrongState"
	end
	if Util.strAttr(player, "RideId", "") ~= "" then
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
	if e.item.kind == "Key" then
		for _, uid in carried[player] or {} do
			local other = registry[uid]
			if other and other.item.kind == "Key" and other.item.keyColor == e.item.keyColor then
				return "NotEligible"   -- 1 key per color
			end
		end
	end
	if e.item.kind == "Crate" and Util.boolAttr(player, "CarryingCrate", false) then
		return "BagFull"   -- max 1 crate
	end
	if Backpack.Mode == "Slots" then
		-- C8: the bag is full when the item's cells don't fit in the free slots (weight only slows you down).
		local cost = Backpack.slotCost(e.item.kind, e.item.tier)
		if cost > 0 and PickupService.slotsUsed(player) + cost > PickupService.slotsOf(player) then
			return "BagFull"
		end
	elseif e.item.weight > 0 and Util.numAttr(player, "CarryWeight", 0) + e.item.weight > PickupService.capacityOf(player) then
		return "BagFull"   -- parked pre-C8 weight gate (Backpack.Mode = "Weight")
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
	restack(player)
	updateCarry(player)
end

local function collectPouch(player: Player, e: Entry)
	local crumbs = e.item.crumbs
	registry[e.item.uid] = nil
	byModel[e.model] = nil
	local pos = e.root.Position
	e.model:Destroy()
	-- Pocket crumbs picked up from a KO spill are not "earned" again.
	EconomyService.addPocket(player, crumbs, "Pickup", 0)
	updateCarry(player)
	Grabbed.fire({ player = player, item = e.item, zoneId = e.zoneId, position = pos, reason = "Grab" })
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
		if phase == "Complete" and (err == "BagFull" or err == "Locked" or err == "ZoneClosed" or err == "WrongTeam") then
			local code = if err == "BagFull" then "bag_full" elseif err == "Locked" then "zone_locked"
				elseif err == "WrongTeam" then "bandana_needed" else "zone_closed"
			Util.toast(player, code)
		end
		return
	end
	if phase == "Begin" then
		holds[player] = { uid = uid, t = os.clock() }
		return
	end
	local hold = holds[player]
	holds[player] = nil
	if not hold or hold.uid ~= uid or os.clock() - hold.t < holdTime(e.item.kind) - Constants.HOLD_SLACK then
		return
	end
	if e.item.kind == "CrumbPouch" then
		collectPouch(player, e)
		return
	end
	local pos = e.root.Position
	attach(player, e)
	if e.item.kind ~= "Key" then
		tripValue[player] = (tripValue[player] or 0) + e.item.value
	end
	Util.effect("snack_grab", pos, player.UserId)
	Grabbed.fire({ player = player, item = e.item, zoneId = e.zoneId, position = pos, reason = "Grab" })
end

-- Drops the given carried uids as world pickups (IsDropped, 20 s) around `at`.
function PickupService.dropItems(player: Player, uids: { string }, at: Vector3?)
	local list = carried[player]
	if not list then
		return
	end
	local root = Util.getRoot(player)
	local origin = at or (if root then root.Position else nil)
	if not origin then
		return
	end
	for _, uid in uids do
		local i = table.find(list, uid)
		local e = registry[uid]
		if i and e then
			table.remove(list, i)
			local angle = math.random() * math.pi * 2
			local offset = Vector3.new(math.cos(angle), 0, math.sin(angle)) * (1.5 + math.random() * 2)
			placeInWorld(e, (origin :: Vector3) + offset, true)
		end
	end
	restack(player)
	updateCarry(player)
end
PickupService.dropSnacks = PickupService.dropItems   -- v1 name

-- Bandit KO / hot disconnect: everything carried + Pocket Crumbs (as a CrumbPouch) spills at `at` for 20 s.
-- Returns the number of pickups dropped.
function PickupService.dropAll(player: Player, at: Vector3?): number
	local list = carried[player]
	local n = if list then #list else 0
	if list and n > 0 then
		PickupService.dropItems(player, table.clone(list), at)
	end
	local root = Util.getRoot(player)
	local pos = at or (if root then root.Position else nil)
	local pocket = EconomyService.takePocket(player)
	if pocket > 0 and pos then
		PickupService.spawnPouch(pocket, CFrame.new(groundAt(pos :: Vector3)), { dropped = true })
		n += 1
	end
	updateCarry(player)
	return n
end

-- Removes and returns everything carried (tunnel banking, arrest). Models are destroyed.
function PickupService.takeAll(player: Player, reason: string): { Types.PickupItem }
	local out: { Types.PickupItem } = {}
	for _, uid in table.clone(carried[player] or {}) do
		local e = registry[uid]
		if e then
			registry[uid] = nil
			byModel[e.model] = nil
			e.model:Destroy()
			table.insert(out, e.item)
			if reason ~= "Banked" then
				Removed.fire({ player = player, item = e.item, zoneId = e.zoneId, position = e.root.Position, reason = reason })
			end
		end
	end
	carried[player] = {}
	updateCarry(player)
	return out
end

-- Removes specific carried uids (sold at a cart / loaded into a saddlebag). Returns their items.
function PickupService.removeCarried(player: Player, uids: { string }): { Types.PickupItem }
	local out: { Types.PickupItem } = {}
	local list = carried[player]
	if not list then
		return out
	end
	for _, uid in uids do
		local i = table.find(list, uid)
		local e = registry[uid]
		if i and e then
			table.remove(list, i)
			registry[uid] = nil
			byModel[e.model] = nil
			e.model:Destroy()
			table.insert(out, e.item)
		end
	end
	restack(player)
	updateCarry(player)
	return out
end

-- Gives a carried item directly (raid hauls, pending-carry resume). Returns uid.
function PickupService.giveCarried(player: Player, ci: Types.CarryItem, opts: SpawnOpts): string
	local root = Util.getRoot(player)
	local cf = if root then root.CFrame else CFrame.new()
	local uid = PickupService.spawnItem(ci, cf, opts)
	local e = registry[uid]
	if e then
		attach(player, e)
	end
	return uid
end

-- Hand-off (crew, 0.5 s hold is enforced by the caller).
function PickupService.transfer(from: Player, to: Player, uid: string): boolean
	local list = carried[from]
	local e = registry[uid]
	local i = list and table.find(list, uid)
	if not list or not e or not i then
		return false
	end
	table.remove(list, i)
	attach(to, e)
	restack(from)
	updateCarry(from)
	return true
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

function PickupService.rollTier(odds: { [string]: number }): Types.Tier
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

function PickupService.pickSnack(zoneId: string, tier: Types.Tier): Types.SnackDef?
	local idx = table.find(TIER_ORDER, tier) or 1
	for t = idx, 1, -1 do
		local candidates: { Types.SnackDef } = {}
		for _, def in Snacks do
			if not def.isGoldenOnly and def.tier == TIER_ORDER[t] and (zoneId == "" or table.find(def.zoneIds, zoneId)) then
				table.insert(candidates, def)
			end
		end
		if #candidates > 0 then
			return candidates[math.random(1, #candidates)]
		end
	end
	return nil
end

local function zoneOdds(zone: Types.ZoneDef): { [string]: number }
	return { C = zone.odds.C, R = zone.odds.R, E = zone.odds.E, L = zone.odds.L }
end

local function spawnTop(part: BasePart, offset: Vector3): CFrame
	return part.CFrame * CFrame.new(0, part.Size.Y / 2 + 1, 0) + offset
end

local function free(part: BasePart): boolean
	local occ = spawnOccupant[part]
	return not occ or not registry[occ]
end

local function taggedIn(tag: string, zoneId: string): { BasePart }
	local list: { BasePart } = {}
	for _, inst in Util.tagged(tag) do
		if inst:IsA("BasePart") and Util.strAttr(inst, "ZoneId", "") == zoneId then
			table.insert(list, inst :: BasePart)
		end
	end
	return list
end

-- Snack Crate: 5 snacks rolled at spawn from the next-tier-free zone odds (earned, never sold).
local function rollCrate(zone: Types.ZoneDef): { string }
	local contents: { string } = {}
	local def = Ingredients.Crates["crate_t" .. zone.tier]
	for _ = 1, (if def then def.snacks else 5) do
		local snack = PickupService.pickSnack(zone.id, PickupService.rollTier(zoneOdds(zone)))
		if snack then
			table.insert(contents, snack.id)
		end
	end
	return contents
end

local function restockZone(zoneId: string)
	local zone = Zones[zoneId]
	if not zone then
		return
	end
	local odds = zoneOdds(zone)
	local rush = ShopService.isSnackRush()
	for _, part in ZoneService.spawnsFor(zoneId) do
		local partOdds = parseOdds(Util.strAttr(part, "Odds", "")) or odds
		if free(part) then
			local def = PickupService.pickSnack(zoneId, PickupService.rollTier(partOdds))
			if def then
				PickupService.spawnSnack(def, spawnTop(part, Vector3.zero), { zoneId = zoneId, spawnPart = part })
			end
		end
		if rush and math.random() < Economy.SnackRushSpawnMult - 1 then
			local def = PickupService.pickSnack(zoneId, PickupService.rollTier(partOdds))
			if def then
				PickupService.spawnSnack(def, spawnTop(part, Vector3.new(math.random(-3, 3), 0, math.random(-3, 3))), { zoneId = zoneId })
			end
		end
	end
	-- Keys (Green T1+, Purple T2+, Gold T3), one per KeySpawn whose color the zone tier allows.
	local keyTier: { [string]: number } = { Green = 1, Purple = 2, Gold = 3 }
	for _, part in taggedIn("KeySpawn", zoneId) do
		local color = Util.strAttr(part, "KeyColor", "Green")
		if free(part) and zone.tier >= (keyTier[color] or 1) then
			PickupService.spawnItem({ kind = "Key", itemId = "key_" .. string.lower(color), tier = "Common", value = 0, weight = 0, isGolden = false },
				spawnTop(part, Vector3.zero), { zoneId = zoneId, spawnPart = part, keyColor = color })
		end
	end
	for _, part in taggedIn("CrateSpawn", zoneId) do
		if free(part) then
			local id = "crate_t" .. zone.tier
			local contents = rollCrate(zone)
			local value = EconomyService.itemValue("Crate", id, contents, nil)
			PickupService.spawnItem({ kind = "Crate", itemId = id, tier = "Common", value = value, weight = Constants.CRATE_WEIGHT,
				isGolden = false, crateContents = contents }, spawnTop(part, Vector3.zero), { zoneId = zoneId, spawnPart = part })
		end
	end
	for _, part in taggedIn("IngredientSpawn", zoneId) do
		if free(part) then
			local pool: { Ingredients.IngredientDef } = {}
			local tier = PickupService.rollTier(parseOdds(Util.strAttr(part, "Odds", "")) or odds)
			for _, def in Ingredients.Ingredients do
				if def.tier == tier or (tier == "Legendary" and def.tier == "Epic") then
					table.insert(pool, def)
				end
			end
			if #pool == 0 then
				for _, def in Ingredients.Ingredients do
					if def.tier == "Common" then
						table.insert(pool, def)
					end
				end
			end
			local def = pool[math.random(1, #pool)]
			PickupService.spawnItem({ kind = "Ingredient", itemId = def.id, tier = def.tier, value = def.value, weight = def.weight, isGolden = false },
				spawnTop(part, Vector3.zero), { zoneId = zoneId, spawnPart = part })
		end
	end
	-- Gadget find: 1 per GadgetSpawn, rarity by zone odds (SPEC §2.7).
	for _, part in taggedIn("GadgetSpawn", zoneId) do
		if free(part) then
			local types: { string } = {}
			for t in Gadgets.Types do
				table.insert(types, t)
			end
			table.sort(types)
			local gType = types[math.random(1, #types)]
			local rarity = PickupService.rollTier(parseOdds(Util.strAttr(part, "RarityOdds", "")) or { C = zone.gadgetOdds.C, R = zone.gadgetOdds.R, E = zone.gadgetOdds.E, L = zone.gadgetOdds.L })
			PickupService.spawnItem({ kind = "Gadget", itemId = gType, tier = rarity, value = Gadgets.BuyBack[rarity] or 0, weight = 0,
				isGolden = false, rarity = rarity }, spawnTop(part, Vector3.zero), { zoneId = zoneId, spawnPart = part, rarity = rarity })
		end
	end
end

local function clearZone(zoneId: string)
	for uid, e in registry do
		if e.zoneId == zoneId and e.item.carrierUserId == 0 then
			PickupService.removePickup(uid, "Restock")
		end
	end
	-- Keys from this zone vanish from carriers on restock (SPEC §3.6).
	for player, list in carried do
		for _, uid in table.clone(list) do
			local e = registry[uid]
			if e and e.item.kind == "Key" and e.zoneId == zoneId then
				PickupService.removePickup(uid, "Restock")
			end
		end
		updateCarry(player)
	end
end

------------------------------------------------------------------ pending carry (SPEC §1.1 disconnect rules)
-- Set by TravelService: banks everything at 100 % on server shutdown.
PickupService.shutdownBank = function(_player: Player) end

local function releaseCity(player: Player)
	local p = DataService.get(player)
	local list = carried[player] or {}
	if not p then
		return
	end
	local anything = #list > 0 or p.carry.pocketCrumbs > 0 or #p.carry.saddle > 0
	if not anything then
		p.carry.status = "None"
		return
	end
	if DataService.isShuttingDown() then
		PickupService.shutdownBank(player)
		return
	end
	if CritterService.isHot(player) then
		PickupService.dropAll(player, nil)   -- counts as a KO: loot spills at the last position
		p.carry.items = {}
		p.carry.keys = {}
		p.carry.status = "None"
		return
	end
	-- Calm: saved as Pending for 5 min; the world copies vanish.
	local root = Util.getRoot(player)
	if root then
		p.carry.lastPos = { x = math.floor(root.Position.X), z = math.floor(root.Position.Z) }
	end
	for _, uid in table.clone(list) do
		local e = registry[uid]
		if e then
			registry[uid] = nil
			byModel[e.model] = nil
			e.model:Destroy()
		end
	end
	carried[player] = {}
	p.carry.status = "Pending"
	p.carry.pendingUntil = SeasonClock.unixNow() + Constants.PENDING_CARRY
end

-- Set by CombatService/TravelService: where to put a resumed carrier (nearest RespawnPoint to lastPos).
PickupService.onResume = function(_player: Player, _pos: Vector3) end

local function handlePending(player: Player, payload: Types.PendingCarryPayload): any
	local p = DataService.get(player)
	if not p then
		return RemoteGuard.fail("DataNotLoaded")
	end
	if PlaceRole.kind ~= "City" or p.carry.status ~= "Pending" then
		return RemoteGuard.fail("WrongState")
	end
	if SeasonClock.unixNow() > p.carry.pendingUntil then
		p.carry = DataService.defaultCarry()
		DataService.markChanged(player, { "carry" })
		return RemoteGuard.fail("Unavailable")
	end
	local items = p.carry.items
	local keys = p.carry.keys
	p.carry.items = {}
	p.carry.keys = {}
	p.carry.status = "None"
	Util.setAttr(player, "PendingCarryUntil", 0)
	if payload.choice == "Abandon" then
		p.carry.pocketCrumbs = 0
		p.carry.saddle = {}
		Util.setAttr(player, "PocketCrumbs", 0)
		DataService.markChanged(player, { "carry" })
		return RemoteGuard.ok({})
	end
	local spot = Util.nearestTagged("RespawnPoint", Vector3.new(p.carry.lastPos.x, 0, p.carry.lastPos.z), math.huge)
	local cf = spot and Util.pivotOf(spot)
	CritterService.forceBandit(player)
	if cf then
		MovementService.teleport(player, cf + Vector3.new(0, 3, 0))
		PickupService.onResume(player, cf.Position)
	end
	for _, ci in items do
		PickupService.giveCarried(player, ci, {})
	end
	-- The ride went home on disconnect: saddlebag contents come back as carried items.
	for _, ci in p.carry.saddle do
		PickupService.giveCarried(player, ci, {})
	end
	p.carry.saddle = {}
	for _, color in keys do
		PickupService.giveCarried(player, { kind = "Key", itemId = "key_" .. string.lower(color), tier = "Common", value = 0, weight = 0, isGolden = false },
			{ keyColor = color })
	end
	updateCarry(player)
	return RemoteGuard.ok({})
end

------------------------------------------------------------------ lifecycle
function PickupService.init()
	folder()
	EconomyService.carryHooks.list = PickupService.carriedEntries
	EconomyService.carryHooks.remove = function(player: Player, uids: { string })
		PickupService.removeCarried(player, uids)
	end

	RemoteGuard.onEvent("RequestGrabPickup", function(v: any): Types.GrabPickupPayload?
		if type(v) ~= "table" then
			return nil
		end
		local phase = RemoteGuard.V.enum(v.phase, { "Begin", "Complete", "Cancel" })
		local pickup = RemoteGuard.V.tagged(v.pickup, "Model", "Pickup")
		if not phase or not pickup then
			return nil
		end
		return { phase = phase :: any, pickup = pickup :: Model }
	end, function(player: Player, payload: Types.GrabPickupPayload)
		handleGrab(player, payload.pickup, payload.phase)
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
			PickupService.dropItems(player, { uid })
		end
	end)

	RemoteGuard.onInvoke("RequestPendingCarry", function(v: any): Types.PendingCarryPayload?
		if type(v) ~= "table" then
			return nil
		end
		local choice = RemoteGuard.V.enum(v.choice, { "Resume", "Abandon" })
		if not choice then
			return nil
		end
		return { choice = choice :: any }
	end, handlePending)

	SeasonService.RolledOver.connect(function(player: Player)
		if DataService.isLoaded(player) then
			PickupService.clearCarried(player)   -- live rollover: carried items vanish
		end
	end)

	ZoneService.StateChanged.connect(function(ev: ZoneService.ZoneEvent)
		if ev.state == "Restocking" then
			clearZone(ev.zoneId)
		elseif ev.state == "Open" then
			restockZone(ev.zoneId)
		end
	end)

	-- Load: a Pending carry (or an InCity carry left by a crashed server) waits for RequestPendingCarry in the
	-- city. It is never applied or banked in The Hollow.
	DataService.addLoadStep(40, "PendingCarry", function(player: Player, p: Types.PlayerProfile)
		local nowU = SeasonClock.unixNow()
		if p.carry.status == "InCity" then
			p.carry.status = "Pending"
			p.carry.pendingUntil = p.meta.lastSaveAt + Constants.PENDING_CARRY
		end
		if p.carry.status == "Pending" and nowU > p.carry.pendingUntil then
			local heat = p.carry.heatPts
			p.carry = DataService.defaultCarry()
			p.carry.heatPts = heat
		end
	end)

	DataService.ProfileLoaded.connect(function(player: Player)
		local p = DataService.get(player)
		Util.setAttr(player, "CarryWeight", 0)
		Util.setAttr(player, "CarryValue", 0)
		Util.setAttr(player, "CarryCount", 0)
		Util.setAttr(player, "Keys", "")
		Util.setAttr(player, "CarrySlotsUsed", 0)
		setCapacityAttrs(player)
		Util.setAttr(player, "PendingCarryUntil",
			if p and p.carry.status == "Pending" and PlaceRole.kind == "City" then p.carry.pendingUntil else 0)
	end)

	DataService.ProfileReleasing.connect(function(player: Player)
		if PlaceRole.kind == "City" then
			releaseCity(player)
		else
			PickupService.dropAll(player, nil)   -- Hollow: a raid haul in hand spills (RaidService returns it)
		end
		carried[player] = nil
		holds[player] = nil
		tripValue[player] = nil
	end)

	Players.PlayerAdded:Connect(function(player: Player)
		player.CharacterRemoving:Connect(function()
			if DataService.isLoaded(player) and not DataService.isShuttingDown()
				and Util.strAttr(player, "CritterState", "Free") ~= "Traveling" then
				-- Character reset mid-carry: same as a KO spill (the KO flow itself never removes the character).
				PickupService.dropAll(player, nil)
			end
		end)
	end)
end

-- Season rollover (live): carried items vanish.
function PickupService.clearCarried(player: Player)
	for _, uid in table.clone(carried[player] or {}) do
		PickupService.removePickup(uid, "Season")
	end
	carried[player] = {}
	updateCarry(player)
end

function PickupService.start()
	task.spawn(function()
		while true do
			task.wait(1)
			local now = Util.now()
			for uid, e in registry do
				if e.item.carrierUserId == 0 and e.despawnAt > 0 and now >= e.despawnAt then
					PickupService.removePickup(uid, "Expired")
				end
			end
			for _, player in DataService.loadedPlayers() do
				setCapacityAttrs(player)
				local p = DataService.get(player)
				local root = Util.getRoot(player)
				if p and root and PlaceRole.kind == "City" and p.carry.status == "InCity" then
					p.carry.lastPos = { x = math.floor(root.Position.X), z = math.floor(root.Position.Z) }
				end
			end
		end
	end)
end

return PickupService
