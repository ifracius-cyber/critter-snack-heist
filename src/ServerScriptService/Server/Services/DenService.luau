--!strict
-- DenService (SPEC §5, Hollow place): DenPlot assignment by PlotIndex, ShelfSlot/TrapSlot/CrumbJar attributes,
-- display/remove, Crumb Jar tick + collect (Autopilot pays the wallet), shields Offline/Grace/Lock.
-- TODO("v0.4 multi-place"): den income while the owner is in the City place is paid on return via the
-- offline step in DataService for now; season-rollover den rebuild and raids/traps wait for SPEC v0.4.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Snacks = require(Shared.Config.Snacks)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local SnackService = require(script.Parent.SnackService)

type Profile = Types.PlayerProfile

local AUTOPILOT_PAY_EVERY = 10
local JAR_SYNC_EVERY = 5

local DenService = {}

local owners: { [number]: Player } = {}           -- PlotIndex -> owner
local plotOf: { [Player]: number } = {}
local lockReadyAt: { [Player]: number } = {}
local remainder: { [Player]: { boosted: number, base: number, pending: number, pendingBase: number } } = {}
local displays: { [Instance]: Model } = {}

local function plotModel(index: number): Instance?
	for _, inst in Util.tagged("DenPlot") do
		if Util.numAttr(inst, "PlotIndex", 0) == index then
			return inst
		end
	end
	return nil
end

local function slotsOf(index: number, tag: string): { Instance }
	local list: { Instance } = {}
	for _, inst in Util.tagged(tag) do
		if Util.numAttr(inst, "PlotIndex", 0) == index then
			table.insert(list, inst)
		end
	end
	return list
end

local function slotPart(index: number, slotIndex: number): BasePart?
	for _, inst in slotsOf(index, "ShelfSlot") do
		if inst:IsA("BasePart") and Util.numAttr(inst, "SlotIndex", 0) == slotIndex then
			return inst :: BasePart
		end
	end
	return nil
end

local function jarOf(index: number): Instance?
	return slotsOf(index, "CrumbJar")[1]
end

-- The SAFE_SHELVES highest-value shelves can never be raided.
local function safeSet(shelves: { string }): { [number]: boolean }
	local order: { number } = {}
	for i, id in shelves do
		if id ~= "" then
			table.insert(order, i)
		end
	end
	table.sort(order, function(a: number, b: number): boolean
		local va = (Snacks[shelves[a]] and Snacks[shelves[a]].value) or 0
		local vb = (Snacks[shelves[b]] and Snacks[shelves[b]].value) or 0
		if va == vb then
			return a < b
		end
		return va > vb
	end)
	local set: { [number]: boolean } = {}
	for i = 1, math.min(Constants.SAFE_SHELVES, #order) do
		set[order[i]] = true
	end
	return set
end

local function setDisplay(slot: Instance, snackId: string)
	local old = displays[slot]
	if old then
		old:Destroy()
		displays[slot] = nil
	end
	local def = Snacks[snackId]
	if not def or not slot:IsA("BasePart") then
		return
	end
	local part = slot :: BasePart
	local model, root = SnackService.buildModel(def, false)
	model:PivotTo(part.CFrame * CFrame.new(0, part.Size.Y / 2 + root.Size.Y / 2, 0))
	model.Parent = part
	displays[slot] = model
end

local function rebuild(player: Player)
	local p = DataService.get(player)
	local index = plotOf[player]
	if not p or not index then
		return
	end
	local den = p.season.den
	local plot = plotModel(index)
	if plot then
		Util.setAttr(plot, "DenLevel", den.denLevel)
	end
	local safe = safeSet(den.shelves)
	for _, slot in slotsOf(index, "ShelfSlot") do
		local si = Util.numAttr(slot, "SlotIndex", 0)
		local id = den.shelves[si] or ""
		Util.setAttr(slot, "SnackId", id)
		Util.setAttr(slot, "IsSafeShelf", safe[si] == true)
		setDisplay(slot, id)
	end
	for _, slot in slotsOf(index, "TrapSlot") do
		local t = den.traps[Util.numAttr(slot, "SlotIndex", 0)] or ""
		Util.setAttr(slot, "TrapType", t)
		Util.setAttr(slot, "Armed", t ~= "")
	end
	local jar = jarOf(index)
	if jar then
		Util.setAttr(jar, "StoredCrumbs", math.floor(den.jarCrumbs))
	end
end
DenService.rebuild = rebuild

local function assign(player: Player)
	local p = DataService.get(player)
	if not p then
		return
	end
	EconomyService.normalizeDen(player, p)
	local indices: { number } = {}
	for _, inst in Util.tagged("DenPlot") do
		table.insert(indices, Util.numAttr(inst, "PlotIndex", 0))
	end
	table.sort(indices)
	for _, index in indices do
		if index > 0 and not owners[index] then
			owners[index] = player
			plotOf[player] = index
			local plot = plotModel(index)
			if plot then
				plot:SetAttribute("OwnerUserId", player.UserId)
				plot:SetAttribute("ShieldUntil", Util.now() + Constants.LOGIN_GRACE)
				plot:SetAttribute("ShieldReason", "Grace")
			end
			player:SetAttribute("DenPlotIndex", index)
			rebuild(player)
			return
		end
	end
	player:SetAttribute("DenPlotIndex", 0)
end

local function unassign(player: Player)
	local index = plotOf[player]
	if not index then
		return
	end
	plotOf[player] = nil
	owners[index] = nil
	local plot = plotModel(index)
	if plot then
		plot:SetAttribute("OwnerUserId", 0)
		plot:SetAttribute("DenLevel", 0)
		plot:SetAttribute("ShieldUntil", 0)
		plot:SetAttribute("ShieldReason", "Offline")
	end
	for _, slot in slotsOf(index, "ShelfSlot") do
		slot:SetAttribute("SnackId", "")
		slot:SetAttribute("IsSafeShelf", false)
		setDisplay(slot, "")
	end
	for _, slot in slotsOf(index, "TrapSlot") do
		slot:SetAttribute("TrapType", "")
		slot:SetAttribute("Armed", false)
	end
	local jar = jarOf(index)
	if jar then
		jar:SetAttribute("StoredCrumbs", 0)
	end
end

local function nearOwnSlot(player: Player, slotIndex: number): boolean
	local index = plotOf[player]
	local root = Util.getRoot(player)
	local part = index and slotPart(index, slotIndex)
	return root ~= nil and part ~= nil and Util.inTagged("BurrowRing", root.Position) ~= nil
		and (part.Position - root.Position).Magnitude <= Constants.SHELF_RANGE + Constants.RANGE_SLACK
end

------------------------------------------------------------------ income
local function incomeTick(player: Player, tickNo: number)
	local p = DataService.get(player)
	if not p then
		return
	end
	local boosted, base = DataService.denRates(player, p)
	local r = remainder[player]
	if not r then
		r = { boosted = 0, base = 0, pending = 0, pendingBase = 0 }
		remainder[player] = r
	end
	local rem = r :: { boosted: number, base: number, pending: number, pendingBase: number }
	rem.boosted += boosted
	rem.base += base
	local whole, wholeBase = math.floor(rem.boosted), math.floor(rem.base)
	rem.boosted -= whole
	rem.base -= wholeBase
	if ShopService.ownsPass(player, "CrumbJarAutopilot") then
		rem.pending += whole
		rem.pendingBase += wholeBase
		if tickNo % AUTOPILOT_PAY_EVERY == 0 and rem.pending > 0 then
			EconomyService.addCrumbs(player, rem.pending, "DenIncomeAuto", rem.pendingBase)
			rem.pending, rem.pendingBase = 0, 0
		end
	elseif whole > 0 then
		p.season.den.jarCrumbs += whole
		p.season.crumbsEarned += wholeBase
		if tickNo % JAR_SYNC_EVERY == 0 then
			DataService.markChanged(player, { "season", "den", "jarCrumbs" })
			DataService.markChanged(player, { "season", "crumbsEarned" })
			local index = plotOf[player]
			local jar = index and jarOf(index)
			if jar then
				Util.setAttr(jar, "StoredCrumbs", math.floor(p.season.den.jarCrumbs))
			end
		end
	end
end

------------------------------------------------------------------ lifecycle
function DenService.init()
	DataService.ProfileLoaded.connect(assign)
	DataService.ProfileReleasing.connect(function(player: Player)
		local r = remainder[player]
		if r and r.pending > 0 then
			EconomyService.addCrumbs(player, r.pending, "DenIncomeAuto", r.pendingBase)
		end
		remainder[player] = nil
		lockReadyAt[player] = nil
		unassign(player)
	end)
	EconomyService.DenChanged.connect(rebuild)

	RemoteGuard.onEvent("RequestDisplaySnack", function(v: any): Types.DisplaySnackPayload?
		if type(v) ~= "table" then
			return nil
		end
		local pi = RemoteGuard.V.int(v.pantryIndex, 1, Constants.PANTRY_MAX)
		local si = RemoteGuard.V.int(v.slotIndex, 1, Constants.SHELF_CAP + Constants.BASEMENT_SHELVES)
		if not pi or not si then
			return nil
		end
		return { pantryIndex = pi, slotIndex = si }
	end, function(player: Player, payload: Types.DisplaySnackPayload)
		local p = DataService.get(player)
		if not p or not nearOwnSlot(player, payload.slotIndex) then
			return
		end
		local den = p.season.den
		local item = den.pantry[payload.pantryIndex]
		if not item or den.shelves[payload.slotIndex] ~= "" then
			return
		end
		den.shelves[payload.slotIndex] = item.snackId
		table.remove(den.pantry, payload.pantryIndex)
		DataService.markChanged(player, { "season", "den" })
		rebuild(player)
	end)

	RemoteGuard.onEvent("RequestRemoveDisplay", function(v: any): Types.RemoveDisplayPayload?
		if type(v) ~= "table" then
			return nil
		end
		local si = RemoteGuard.V.int(v.slotIndex, 1, Constants.SHELF_CAP + Constants.BASEMENT_SHELVES)
		if not si then
			return nil
		end
		return { slotIndex = si }
	end, function(player: Player, payload: Types.RemoveDisplayPayload)
		local p = DataService.get(player)
		if not p or not nearOwnSlot(player, payload.slotIndex) then
			return
		end
		local den = p.season.den
		local id = den.shelves[payload.slotIndex]
		if not id or id == "" then
			return
		end
		if #den.pantry >= Constants.PANTRY_MAX then
			Util.toast(player, "pantry_full")
			return
		end
		den.shelves[payload.slotIndex] = ""
		local item: Types.PantryItem = { snackId = id, crewBonus = 0 }
		table.insert(den.pantry, item)
		DataService.markChanged(player, { "season", "den" })
		rebuild(player)
	end)

	RemoteGuard.onEvent("RequestCollectJar", RemoteGuard.V.empty, function(player: Player, _: boolean)
		local p = DataService.get(player)
		local index = plotOf[player]
		local jar = index and jarOf(index)
		local root = Util.getRoot(player)
		local cf = jar and Util.pivotOf(jar)
		if not p or not jar or not root or not cf
			or (cf.Position - root.Position).Magnitude > Constants.JAR_RANGE + Constants.RANGE_SLACK then
			return
		end
		local amount = math.floor(p.season.den.jarCrumbs)
		if amount <= 0 then
			return
		end
		p.season.den.jarCrumbs -= amount
		DataService.markChanged(player, { "season", "den", "jarCrumbs" })
		jar:SetAttribute("StoredCrumbs", 0)
		EconomyService.addCrumbs(player, amount, "DenJar", 0)   -- already counted in crumbsEarned at accrual
	end)

	RemoteGuard.onEvent("RequestDenLock", RemoteGuard.V.empty, function(player: Player, _: boolean)
		local index = plotOf[player]
		local plot = index and plotModel(index)
		local now = Util.now()
		if not plot or now < (lockReadyAt[player] or 0) then
			return
		end
		lockReadyAt[player] = now + Constants.DOOR_LOCK_COOLDOWN
		plot:SetAttribute("ShieldUntil", now + Constants.DOOR_LOCK)
		plot:SetAttribute("ShieldReason", "Lock")
	end)
end

function DenService.start()
	for _, inst in Util.tagged("DenPlot") do
		Util.setAttr(inst, "OwnerUserId", 0)
		Util.setAttr(inst, "ShieldReason", "Offline")
	end
	task.spawn(function()
		local tickNo = 0
		while true do
			task.wait(1)
			tickNo += 1
			for _, player in DataService.loadedPlayers() do
				incomeTick(player, tickNo)
			end
			local now = Util.now()
			for index in owners do
				local plot = plotModel(index)
				if plot and Util.numAttr(plot, "ShieldUntil", 0) < now and Util.strAttr(plot, "ShieldReason", "None") ~= "None" then
					plot:SetAttribute("ShieldReason", "None")
				end
			end
		end
	end)
end

return DenService
