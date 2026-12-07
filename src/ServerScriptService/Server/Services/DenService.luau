--!strict
-- DenService (SPEC v0.4 §5, Hollow): DenPlot assignment (DenState Home), districts + district bonus, den door
-- (Lock Charms -> PicksNeeded), shelf display on runtime ShelfSlots of placed shelves ("pid:slot"), Safe Shelves
-- (2 best displayed snacks never raidable), Crumb Jar tick + collect (never raidable), Door Lock, den-door respawn.
-- Layout rendering lives in BuildService. Every den action requires Team = Bandit (everyone in The Hollow is one).
-- TODO(v2): DenLeaseService (Away / Snoozing dens loaded into free plots, DenLease_v1, RaidableDens_v1, ledger).
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Snacks = require(Shared.Config.Snacks)
local Charms = require(Shared.Config.Charms)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local SeasonService = require(script.Parent.SeasonService)
local PickupService = require(script.Parent.PickupService)
local CombatService = require(script.Parent.CombatService)
local BuildService = require(script.Parent.BuildService)
local BatchService = require(script.Parent.BatchService)   -- feedback #3: your den = your batch DenSlot

local AUTOPILOT_PAY_EVERY = 10
local JAR_SYNC_EVERY = 5

local DenService = {}

local owners: { [number]: Player } = {}           -- PlotIndex -> owner
local plotOf: { [Player]: number } = {}
local lockReadyAt: { [Player]: number } = {}
local remainder: { [Player]: { boosted: number, base: number, pending: number, pendingBase: number } } = {}
local displays: { [Instance]: Model } = {}
-- Den discovery (owner 2026-12-06): a player only gets HUD markers for dens they have been near this session.
local DISCOVER_RANGE = 60
local discovered: { [Player]: { [number]: boolean } } = {}

-- Den door positions for the client HUD compass (plots far away are streamed out on the client):
-- ServerState attribute DenPos_<PlotIndex> = Vector3 (DenDoor pivot, or the plot pivot).
local function publishDenPositions()
	local state = Util.serverState()
	for _, inst in Util.tagged("DenPlot") do
		local index = Util.numAttr(inst, "PlotIndex", 0)
		local door = DenService.doorOf(index)
		local cf = Util.pivotOf(door or inst)
		if index > 0 and cf then
			state:SetAttribute("DenPos_" .. index, cf.Position)
		end
	end
end

-- Player attribute DiscoveredDens = comma list of PlotIndex the player has been within DISCOVER_RANGE of
-- (server-side, per session; own den always counts). Raid bounties would also reveal a den: none exist yet.
local function discoveryTick()
	for _, player in game:GetService("Players"):GetPlayers() do
		local root = Util.getRoot(player)
		if not root then
			continue
		end
		local set = discovered[player]
		if not set then
			set = {}
			discovered[player] = set
		end
		local changed = false
		for _, inst in Util.tagged("DenPlot") do
			local index = Util.numAttr(inst, "PlotIndex", 0)
			local cf = Util.pivotOf(inst)
			if index > 0 and not set[index] and cf and (cf.Position - root.Position).Magnitude <= DISCOVER_RANGE + 20 then
				set[index] = true
				changed = true
			end
		end
		local own = plotOf[player]
		if own and not set[own] then
			set[own] = true
			changed = true
		end
		if changed then
			local list: { number } = {}
			for index in set do
				table.insert(list, index)
			end
			table.sort(list)
			local parts: { string } = {}
			for _, index in list do
				table.insert(parts, tostring(index))
			end
			player:SetAttribute("DiscoveredDens", table.concat(parts, ","))
		end
	end
end

function DenService.plotModel(index: number): Instance?
	for _, inst in Util.tagged("DenPlot") do
		if Util.numAttr(inst, "PlotIndex", 0) == index then
			return inst
		end
	end
	return nil
end

local function tagged(index: number, tag: string): { Instance }
	local list: { Instance } = {}
	for _, inst in Util.tagged(tag) do
		if Util.numAttr(inst, "PlotIndex", 0) == index then
			table.insert(list, inst)
		end
	end
	return list
end

function DenService.ownerOf(index: number): Player?
	return owners[index]
end

function DenService.plotIndexOf(player: Player): number
	return plotOf[player] or 0
end

function DenService.doorOf(index: number): Instance?
	return tagged(index, "DenDoor")[1]
end

local function districtOf(index: number): number
	local plot = DenService.plotModel(index)
	local d = if plot then Util.numAttr(plot, "District", 0) else 0
	return if d > 0 then d else math.ceil(index / Constants.DISTRICT_SIZE)
end

-- The SAFE_SHELVES highest-value displayed snacks can never be raided. Returns the set of "pid:slot" keys.
function DenService.safeShelfKeys(shelves: { [string]: string }): { [string]: boolean }
	local keys: { string } = {}
	for key in shelves do
		table.insert(keys, key)
	end
	table.sort(keys, function(a: string, b: string): boolean
		local va = (Snacks[shelves[a]] and Snacks[shelves[a]].value) or 0
		local vb = (Snacks[shelves[b]] and Snacks[shelves[b]].value) or 0
		if va == vb then
			return a < b
		end
		return va > vb
	end)
	local set: { [string]: boolean } = {}
	for i = 1, math.min(Constants.SAFE_SHELVES, #keys) do
		set[keys[i]] = true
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
	local model, root = PickupService.buildModel(def, false)
	model:PivotTo(part.CFrame * CFrame.new(0, part.Size.Y / 2 + root.Size.Y / 2, 0))
	model.Parent = part
	displays[slot] = model
end

local function writeDoor(player: Player)
	local p = DataService.get(player)
	local index = plotOf[player]
	local door = index and DenService.doorOf(index)
	if not p or not door then
		return
	end
	Util.setAttr(door, "PicksNeeded", Formulas.doorPicks(p.season.charms))
	Util.setAttr(door, "CharmGreen", p.season.charms.Green)
	Util.setAttr(door, "CharmPurple", p.season.charms.Purple)
	Util.setAttr(door, "CharmGold", p.season.charms.Gold)
end

-- Re-decorates shelves, jar, plot attributes. Called after BuildService renders and on any den change.
local function decorate(player: Player)
	local p = DataService.get(player)
	local index = plotOf[player]
	if not p or not index then
		return
	end
	local den = p.season.den
	local plot = DenService.plotModel(index)
	if plot then
		Util.setAttr(plot, "DenLevel", den.denLevel)
		Util.setAttr(plot, "RaidCooldownUntil", p.season.raids.cooldownUntil)
		local hourAgo = Util.unix() - 3600
		local n = 0
		for _, t in p.season.raids.recent do
			if t > hourAgo then
				n += 1
			end
		end
		Util.setAttr(plot, "RaidsThisHour", n)
	end
	local safe = DenService.safeShelfKeys(den.shelves)
	for _, slot in tagged(index, "ShelfSlot") do
		local key = Util.numAttr(slot, "Pid", 0) .. ":" .. Util.numAttr(slot, "SlotIndex", 0)
		local id = den.shelves[key] or ""
		Util.setAttr(slot, "SnackId", id)
		Util.setAttr(slot, "IsSafeShelf", safe[key] == true)
		setDisplay(slot, id)
	end
	local jar = tagged(index, "CrumbJar")[1]
	if jar then
		Util.setAttr(jar, "StoredCrumbs", math.floor(den.jarCrumbs))
	end
	for _, pile in tagged(index, "LoosePile") do
		local loose = p.season.looseCrumbs
		Util.setAttr(pile, "SizeTier", if loose >= 10000 then 3 elseif loose >= 1000 then 2 elseif loose > 0 then 1 else 0)
	end
	writeDoor(player)
end
DenService.rebuild = function(player: Player)
	BuildService.render(player)   -- fires BuildService.Changed -> decorate
end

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
	-- Batch map servers keep each player's den slot (Config/Batches): try DenSlot first, then the first free plot.
	local rec = BatchService.ensure(player)
	if rec and table.find(indices, rec.slot) then
		table.insert(indices, 1, rec.slot)
	end
	for _, index in indices do
		if index > 0 and not owners[index] then
			owners[index] = player
			plotOf[player] = index
			local plot = DenService.plotModel(index)
			if plot then
				plot:SetAttribute("OwnerUserId", player.UserId)
				plot:SetAttribute("DenState", "Home")
				plot:SetAttribute("District", districtOf(index))
				plot:SetAttribute("RaidInProgress", false)
			end
			player:SetAttribute("DenPlotIndex", index)
			BuildService.render(player)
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
	local plot = DenService.plotModel(index)
	if plot then
		plot:SetAttribute("OwnerUserId", 0)
		plot:SetAttribute("DenLevel", 0)
		plot:SetAttribute("DenState", "Empty")
		plot:SetAttribute("ShieldUntil", 0)
		plot:SetAttribute("RaidInProgress", false)
	end
	for _, slot in tagged(index, "ShelfSlot") do
		setDisplay(slot, "")
	end
	BuildService.clear(index)
	local jar = tagged(index, "CrumbJar")[1]
	if jar then
		jar:SetAttribute("StoredCrumbs", 0)
	end
end

local function slotOf(index: number, pid: number, slot: number): BasePart?
	for _, inst in tagged(index, "ShelfSlot") do
		if inst:IsA("BasePart") and Util.numAttr(inst, "Pid", 0) == pid and Util.numAttr(inst, "SlotIndex", 0) == slot then
			return inst :: BasePart
		end
	end
	return nil
end

local function nearOwnSlot(player: Player, pid: number, slot: number): boolean
	local index = plotOf[player]
	local root = Util.getRoot(player)
	local part = index and slotOf(index, pid, slot)
	return root ~= nil and part ~= nil and Util.team(player) == "Bandit"
		and (part.Position - root.Position).Magnitude <= Constants.SHELF_RANGE + Constants.RANGE_SLACK
end

------------------------------------------------------------------ district bonus (§3.7)
function DenService.districtBonus(player: Player): number
	local index = plotOf[player]
	if not index then
		return 0
	end
	local d = districtOf(index)
	local n = 0
	for other, i in plotOf do
		if other ~= player and districtOf(i) == d then
			n += 1
		end
	end
	return Formulas.districtBonus(n)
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
			EconomyService.addBanked(player, rem.pending, "DenIncomeAuto", rem.pendingBase)
			rem.pending, rem.pendingBase = 0, 0
		end
	elseif whole > 0 then
		p.season.den.jarCrumbs += whole
		p.season.crumbsEarned += wholeBase
		if tickNo % JAR_SYNC_EVERY == 0 then
			DataService.markChanged(player, { "season", "den", "jarCrumbs" })
			DataService.markChanged(player, { "season", "crumbsEarned" })
			local index = plotOf[player]
			local jar = index and tagged(index, "CrumbJar")[1]
			if jar then
				Util.setAttr(jar, "StoredCrumbs", math.floor(p.season.den.jarCrumbs))
			end
		end
	end
end

------------------------------------------------------------------ lifecycle
function DenService.init()
	EconomyService.districtBonusOf = DenService.districtBonus
	CombatService.denDoorCFrame = function(player: Player): CFrame?
		local index = plotOf[player]
		if not index then
			return nil
		end
		local door = DenService.doorOf(index) or DenService.plotModel(index)
		local cf = door and Util.pivotOf(door)
		return if cf then cf * CFrame.new(0, 3, -5) else nil
	end

	DataService.ProfileLoaded.connect(assign)
	DataService.ProfileReleasing.connect(function(player: Player)
		local r = remainder[player]
		if r and r.pending > 0 then
			EconomyService.addBanked(player, r.pending, "DenIncomeAuto", r.pendingBase)
		end
		remainder[player] = nil
		lockReadyAt[player] = nil
		unassign(player)
	end)
	EconomyService.DenChanged.connect(DenService.rebuild)
	SeasonService.RolledOver.connect(function(player: Player)
		if plotOf[player] then
			DenService.rebuild(player)
		end
	end)
	BuildService.Changed.connect(decorate)

	RemoteGuard.onEvent("RequestDisplaySnack", function(v: any): Types.DisplaySnackPayload?
		if type(v) ~= "table" then
			return nil
		end
		local pi = RemoteGuard.V.int(v.pantryIndex, 1, Constants.PANTRY_MAX)
		local pid = RemoteGuard.V.int(v.pid, 1, 1e6)
		local slot = RemoteGuard.V.int(v.slot, 1, Constants.SHELF_SLOTS)
		if not pi or not pid or not slot then
			return nil
		end
		return { pantryIndex = pi, pid = pid, slot = slot }
	end, function(player: Player, payload: Types.DisplaySnackPayload)
		local p = DataService.get(player)
		if not p or not nearOwnSlot(player, payload.pid, payload.slot) then
			return
		end
		local den = p.season.den
		local key = payload.pid .. ":" .. payload.slot
		local item = den.pantry[payload.pantryIndex]
		if not item or item.kind ~= "Snack" or den.shelves[key] then
			return
		end
		local count = 0
		for _ in den.shelves do
			count += 1
		end
		if count >= Formulas.shelfCount(den.denLevel, ShopService.ownsPass(player, "BurrowBasement")) then
			Util.toast(player, "shelves_full")
			return
		end
		den.shelves[key] = item.itemId
		table.remove(den.pantry, payload.pantryIndex)
		DataService.markChanged(player, { "season", "den" })
		decorate(player)
	end)

	RemoteGuard.onEvent("RequestRemoveDisplay", function(v: any): Types.RemoveDisplayPayload?
		if type(v) ~= "table" then
			return nil
		end
		local pid = RemoteGuard.V.int(v.pid, 1, 1e6)
		local slot = RemoteGuard.V.int(v.slot, 1, Constants.SHELF_SLOTS)
		if not pid or not slot then
			return nil
		end
		return { pid = pid, slot = slot }
	end, function(player: Player, payload: Types.RemoveDisplayPayload)
		local p = DataService.get(player)
		if not p or not nearOwnSlot(player, payload.pid, payload.slot) then
			return
		end
		local den = p.season.den
		local key = payload.pid .. ":" .. payload.slot
		local id = den.shelves[key]
		if not id then
			return
		end
		if #den.pantry >= Constants.PANTRY_MAX then
			Util.toast(player, "pantry_full")
			return
		end
		den.shelves[key] = nil
		table.insert(den.pantry, { kind = "Snack", itemId = id, crewBonus = 0 })
		DataService.markChanged(player, { "season", "den" })
		decorate(player)
	end)

	RemoteGuard.onEvent("RequestCollectJar", RemoteGuard.V.empty, function(player: Player, _: boolean)
		local p = DataService.get(player)
		local index = plotOf[player]
		local jar = index and tagged(index, "CrumbJar")[1]
		local root = Util.getRoot(player)
		local cf = jar and Util.pivotOf(jar)
		if not p or not jar or not root or not cf or Util.team(player) ~= "Bandit"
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
		EconomyService.addBanked(player, amount, "DenJar", 0)   -- already counted in crumbsEarned at accrual
	end)

	RemoteGuard.onEvent("RequestDenLock", RemoteGuard.V.empty, function(player: Player, _: boolean)
		local index = plotOf[player]
		local plot = index and DenService.plotModel(index)
		local now = Util.now()
		if not plot or now < (lockReadyAt[player] or 0) then
			return
		end
		lockReadyAt[player] = now + Constants.DOOR_LOCK_COOLDOWN
		plot:SetAttribute("ShieldUntil", now + Constants.DOOR_LOCK)
		plot:SetAttribute("ShieldReason", "Lock")
	end)

	RemoteGuard.onInvoke("RequestInstallCharm", function(v: any): Types.InstallCharmPayload?
		local color = if type(v) == "table" then RemoteGuard.V.enum(v.color, { "Green", "Purple", "Gold" }) else nil
		return if color then { color = color :: any } else nil
	end, function(player: Player, payload: Types.InstallCharmPayload): any
		local p = DataService.get(player)
		local def = Charms[payload.color]
		local index = plotOf[player]
		local door = index and DenService.doorOf(index)
		if not p or not def or not door then
			return RemoteGuard.fail("Unavailable")
		end
		if not Util.playerNearTagged(player, "DenDoor", Constants.STATION_RANGE) or Util.team(player) ~= "Bandit" then
			return RemoteGuard.fail("TooFar")
		end
		if (p.season.charms :: any)[payload.color] then
			return RemoteGuard.fail("AlreadyClaimed")
		end
		if p.season.den.denLevel < def.denLevel then
			return RemoteGuard.fail("Locked")
		end
		if not EconomyService.spendBanked(player, def.price) then
			return RemoteGuard.fail("NotEnoughCrumbs")
		end
		(p.season.charms :: any)[payload.color] = true
		DataService.markChanged(player, { "season", "charms" })
		writeDoor(player)
		return RemoteGuard.ok({ color = payload.color })
	end)

end

function DenService.start()
	for _, inst in Util.tagged("DenPlot") do
		Util.setAttr(inst, "OwnerUserId", 0)
		Util.setAttr(inst, "DenState", "Empty")
		Util.setAttr(inst, "ShieldReason", "None")
	end
	publishDenPositions()
	game:GetService("Players").PlayerRemoving:Connect(function(player: Player)
		discovered[player] = nil
	end)
	task.spawn(function()
		local tickNo = 0
		while true do
			task.wait(1)
			tickNo += 1
			for _, player in DataService.loadedPlayers() do
				incomeTick(player, tickNo)
			end
			discoveryTick()
			local now = Util.now()
			for index in owners do
				local plot = DenService.plotModel(index)
				if plot and Util.numAttr(plot, "ShieldUntil", 0) < now and Util.strAttr(plot, "ShieldReason", "None") ~= "None" then
					plot:SetAttribute("ShieldReason", "None")
				end
			end
		end
	end)
end

return DenService
