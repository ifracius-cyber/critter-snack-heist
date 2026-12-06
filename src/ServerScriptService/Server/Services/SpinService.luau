--!strict
-- SpinService (owner feedback #2 C13, SPEC §2.11, CONTRACTS §8l): the den Spin Machine.
--   * Server-side weighted roll (Config/Spins: rarity weights, pity, pool built from Gadgets.SpinTypes +
--     Critters.Stats non-starter species with a model). The client only asks; it never picks or sees the RNG.
--   * New result -> unlock (spin gadget type + one Common copy into the Season gadget inventory if there is room,
--     or a new animal). Duplicate -> Gizmo Parts (gadgets) or Banked Crumbs (animals).
--   * Spins are EARNED IN PLAY: one daily free spin + tickets from heist trips and delivered value (tunnel banking
--     fires PickupService.Delivered; sell stations may call SpinService.noteDelivery), OR bought one at a time with
--     Gumdrops (payload pay = "Gumdrops", Spins.Gumdrops price + daily cap; owner decision 2026-12-06). Never Robux.
--   * RequestSpin is rate-limited by RemoteGuard and by a server reel lock (Spins.SpinTime).
--   * Machines are tagged "SpinMachine" markers (tools/studio/PlaceSpinMachines.luau). PlotIndex > 0 = only that den's
--     owner may spin there; 0 = shared machine. This service adds the ProximityPrompt; SpinController opens the UI.
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Spins = require(Shared.Config.Spins)
local Critters = require(Shared.Config.Critters)
local Gadgets = require(Shared.Config.Gadgets)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local EconomyService = require(script.Parent.EconomyService)
local PickupService = require(script.Parent.PickupService)
local TelemetryService = require(script.Parent.TelemetryService)

export type SpinResult = {
	id: string, kind: Spins.EntryKind, ref: string, rarity: Spins.Rarity, name: string,
	duplicate: boolean, parts: number, crumbs: number,   -- duplicate payout (0 when new)
	gaveItem: boolean,                                    -- new gadget: a Common copy went into the inventory
	free: boolean, pity: boolean,                         -- daily free spin used / pity forced the rarity
	tickets: number,                                      -- tickets left
}
type SpinPayload = { machine: Instance, gumdrops: boolean }

local TAG = "SpinMachine"
local PROMPT_NAME = "SpinPrompt"

local SpinService = {}
local busyUntil: { [Player]: number } = {}
local tripAt: { [Player]: number } = {}
local rng = Random.new()

local fail = RemoteGuard.fail
local ok = RemoteGuard.ok

local function utcDay(): number
	return math.floor(Util.unix() / 86400)
end

local function changed(player: Player)
	DataService.markChanged(player, { "permanent", "spin" })
end

local function rollDay(s: Types.SpinState)
	local day = utcDay()
	if s.earnDay ~= day then
		s.earnDay = day
		s.earnedToday = 0
	end
end

-- Turns whole progress into tickets, respecting the daily play cap and the held cap. Returns tickets added.
local function settle(s: Types.SpinState): number
	local added = 0
	while s.progress >= 1 and s.earnedToday < Spins.Earn.DailyEarnCap and s.tickets < Spins.Earn.MaxTickets do
		s.progress -= 1
		s.tickets += 1
		s.earnedToday += 1
		added += 1
	end
	if s.progress >= 1 then
		s.progress = 0.99   -- capped today: keep the bar almost full instead of banking more
	end
	return added
end

------------------------------------------------------------------ earning (public hooks)
-- The ONE grant hook (owner card pending on how spins are earned/bought). source must be in Spins.Sources.
-- "Code" / "Dev" grants skip the daily play cap but not MaxTickets. Bots never get spins. Never call this from a
-- purchase handler: spins are not sold (PLAYBOOK §0.4).
function SpinService.grantTickets(player: Player, n: number, source: string): number
	if Actor.isBot(player) or n <= 0 or table.find(Spins.Sources, source) == nil then
		return 0
	end
	local p = DataService.get(player)
	if not p then
		return 0
	end
	local s = p.permanent.spin
	rollDay(s)
	local add = math.min(math.floor(n), Spins.Earn.MaxTickets - s.tickets)
	if add <= 0 then
		return 0
	end
	s.tickets += add
	if source ~= "Code" and source ~= "Dev" then
		s.earnedToday += add
	end
	changed(player)
	TelemetryService.log("SpinTickets", { userId = player.UserId, n = add, source = source })
	return add
end

-- Delivered snack value (tunnel banking, or a sell station when the Travel/Heist work lands). Adds ticket progress:
-- value / ValuePerTicket, plus HeistTrip once per trip (events within TripWindow s = one trip).
function SpinService.noteDelivery(player: Player, value: number)
	if Actor.isBot(player) then
		return
	end
	local p = DataService.get(player)
	if not p then
		return
	end
	local s = p.permanent.spin
	rollDay(s)
	local add = math.max(value, 0) / Spins.Earn.ValuePerTicket
	local now = os.clock()
	if now - (tripAt[player] or -math.huge) > Spins.Earn.TripWindow then
		add += Spins.Earn.HeistTrip
	end
	tripAt[player] = now
	if s.earnedToday >= Spins.Earn.DailyEarnCap or s.tickets >= Spins.Earn.MaxTickets then
		return
	end
	s.progress = math.min(s.progress + add, 50)
	local got = settle(s)
	changed(player)
	if got > 0 then
		TelemetryService.log("SpinTickets", { userId = player.UserId, n = got, source = "Delivery" })
	end
end

function SpinService.hasFreeSpin(player: Player): boolean
	local p = DataService.get(player)
	return p ~= nil and Spins.Earn.DailyFree and p.permanent.spin.lastFreeDay ~= utcDay()
end

------------------------------------------------------------------ ownership (CritterService / GadgetService use these)
function SpinService.ownsSpecies(p: Types.PlayerProfile, species: string): boolean
	local st = Critters.Stats[species]
	if not st or st.needsModel then
		return false
	end
	return st.starter or p.permanent.spin.species[species] == true
end

function SpinService.ownsGadgetType(p: Types.PlayerProfile, gadgetType: string): boolean
	if Gadgets.isLaunch(gadgetType) then
		return true
	end
	return Gadgets.SpinTypes[gadgetType] ~= nil and p.permanent.spin.gadgets[gadgetType] == true
end

------------------------------------------------------------------ roll
local function eligibleRarities(): { string }
	local out: { string } = {}
	for _, r in Spins.RarityOrder do
		if #Spins.entriesOf(r) > 0 and (Spins.Weights[r] or 0) > 0 then
			table.insert(out, r)
		end
	end
	return out
end

local function weighted(rarities: { string }): string?
	local total = 0
	for _, r in rarities do
		total += Spins.Weights[r] or 0
	end
	if total <= 0 then
		return nil
	end
	local x = rng:NextNumber() * total
	for _, r in rarities do
		x -= Spins.Weights[r] or 0
		if x < 0 then
			return r
		end
	end
	return rarities[#rarities]
end

-- (entry, pityUsed). Pity counters are updated by the caller.
local function roll(s: Types.SpinState): (Spins.Entry?, boolean)
	local rarities = eligibleRarities()
	if #rarities == 0 then
		return nil, false
	end
	local rarity: string? = nil
	local pity = false
	local hasLegendary = table.find(rarities, "Legendary") ~= nil
	if hasLegendary and s.sinceLegendary + 1 >= Spins.Pity.Legendary then
		rarity, pity = "Legendary", true
	elseif s.sinceEpic + 1 >= Spins.Pity.EpicPlus then
		local high: { string } = {}
		for _, r in rarities do
			if r == "Epic" or r == "Legendary" then
				table.insert(high, r)
			end
		end
		if #high > 0 then
			rarity, pity = weighted(high), true
		end
	end
	if not rarity then
		rarity = weighted(rarities)
	end
	local entries = Spins.entriesOf(rarity or "Common")
	if #entries == 0 then
		return nil, false
	end
	return entries[rng:NextInteger(1, #entries)], pity
end

local function notePity(s: Types.SpinState, rarity: string)
	s.total += 1
	if rarity == "Legendary" then
		s.sinceLegendary = 0
		s.sinceEpic = 0
	elseif rarity == "Epic" then
		s.sinceEpic = 0
		s.sinceLegendary += 1
	else
		s.sinceEpic += 1
		s.sinceLegendary += 1
	end
end

------------------------------------------------------------------ RequestSpin
local function machineError(player: Player, machine: Instance): Types.ErrorCode?
	local root = Util.getRoot(player)
	local cf = Util.pivotOf(machine)
	if not root or not cf then
		return "Unavailable"
	end
	if (cf.Position - root.Position).Magnitude > Spins.MachineRange then
		return "TooFar"
	end
	local plot = Util.numAttr(machine, "PlotIndex", 0)
	if plot > 0 and plot ~= Util.numAttr(player, "DenPlotIndex", 0) then
		return "NotOwner"   -- a den's machine is its owner's (shared machines have PlotIndex 0)
	end
	local state = Util.strAttr(player, "CritterState", "Free")
	if state == "KO" or state == "Traveling" or state == "InPen" then
		return "WrongState"
	end
	return nil
end

local function handleSpin(player: Player, payload: SpinPayload): any
	if Actor.isBot(player) then
		return fail("NotEligible")   -- bots never spin
	end
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	local now = os.clock()
	if now < (busyUntil[player] or 0) then
		return fail("OnCooldown")
	end
	local err = machineError(player, payload.machine)
	if err then
		return fail(err)
	end
	local s = p.permanent.spin
	local today = utcDay()
	local gum = payload.gumdrops and Spins.Gumdrops.Enabled
	if gum and (s.gumDay or 0) ~= today then
		s.gumDay, s.gumToday = today, 0
	end
	local free = not gum and Spins.Earn.DailyFree and s.lastFreeDay ~= today
	if gum then
		if (s.gumToday or 0) >= Spins.Gumdrops.DailyCap then
			return fail("NotEligible")
		elseif p.permanent.gumdrops < Spins.Gumdrops.Price then
			return fail("NotEnoughGumdrops")
		end
	elseif not free and s.tickets < 1 then
		return fail("NotEligible")
	end
	local entry, pity = roll(s)
	if not entry then
		return fail("Unavailable")
	end
	-- pay (only after a valid roll)
	if gum then
		if not EconomyService.spendGumdrops(player, Spins.Gumdrops.Price) then
			return fail("NotEnoughGumdrops")
		end
		s.gumToday = (s.gumToday or 0) + 1
	elseif free then
		s.lastFreeDay = today
	else
		s.tickets -= 1
	end
	notePity(s, entry.rarity)
	busyUntil[player] = now + Spins.SpinTime

	local result: SpinResult = {
		id = entry.id, kind = entry.kind, ref = entry.ref, rarity = entry.rarity, name = Spins.displayName(entry),
		duplicate = false, parts = 0, crumbs = 0, gaveItem = false, free = free, pity = pity, tickets = 0,
	}
	if entry.kind == "Gadget" then
		if s.gadgets[entry.ref] then
			result.duplicate = true
			result.parts = Spins.Duplicate.GadgetParts[entry.rarity] or 1
			s.parts += result.parts
		else
			s.gadgets[entry.ref] = true
			local inv = p.season.gadgets.items
			if #inv < Constants.GADGET_INVENTORY then
				table.insert(inv, { type = entry.ref :: any, rarity = "Common", gid = HttpService:GenerateGUID(false) })
				result.gaveItem = true
				DataService.markChanged(player, { "season", "gadgets" })
			end
		end
	else
		if SpinService.ownsSpecies(p, entry.ref) then
			result.duplicate = true
			result.crumbs = Spins.Duplicate.SpeciesCrumbs[entry.rarity] or 0
		else
			s.species[entry.ref] = true
		end
	end
	table.insert(s.history, entry.id)
	while #s.history > Spins.HistoryMax do
		table.remove(s.history, 1)
	end
	result.tickets = s.tickets
	changed(player)
	if result.crumbs > 0 then
		EconomyService.addBanked(player, result.crumbs, "Reward")
	end
	DataService.refresh(player)
	TelemetryService.log("Spin", { userId = player.UserId, id = entry.id, rarity = entry.rarity, dup = result.duplicate,
		free = free, pity = pity, total = s.total, paid = if gum then "Gumdrops" else nil,
		gumdrops = if gum then Spins.Gumdrops.Price else 0 })
	return ok(result)
end

------------------------------------------------------------------ machines (prompt only; visuals are the Blender kit)
local function promptParent(machine: Instance): Instance?
	if machine:IsA("BasePart") or machine:IsA("Attachment") then
		return machine
	end
	if machine:IsA("Model") then
		return (machine :: Model).PrimaryPart or machine:FindFirstChildWhichIsA("BasePart", true)
	end
	return nil
end

local function setupMachine(machine: Instance)
	local parent = promptParent(machine)
	if not parent or parent:FindFirstChild(PROMPT_NAME) then
		return
	end
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = PROMPT_NAME
	prompt.ActionText = "Spin"
	prompt.ObjectText = "Spin Machine"
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.GamepadKeyCode = Enum.KeyCode.ButtonX
	prompt.HoldDuration = 0
	prompt.MaxActivationDistance = Spins.MachineRange - 2
	prompt.RequiresLineOfSight = false
	prompt:SetAttribute("SpinMachine", true)   -- SpinController: open the spin UI on trigger
	prompt.Parent = parent
end

------------------------------------------------------------------ lifecycle
function SpinService.init()
	-- Migration / sanitize (CONTRACTS §8l): Reconcile already added the spin block + season.gadgetLevels to older
	-- saves. Clamp everything a corrupted or hand-edited save could carry; keep unknown unlock ids (parked, ignored).
	DataService.addLoadStep(6, "SpinSanitize", function(_player: Player, p: Types.PlayerProfile)
		local s: any = p.permanent.spin
		local function int(v: any, lo: number, hi: number): number
			local n = if type(v) == "number" and v == v then math.floor(v) else lo
			return math.clamp(n, lo, hi)
		end
		s.tickets = int(s.tickets, 0, Spins.Earn.MaxTickets)
		s.progress = if type(s.progress) == "number" and s.progress == s.progress then math.clamp(s.progress, 0, 0.99) else 0
		s.earnDay = int(s.earnDay, 0, 1e7)
		s.earnedToday = int(s.earnedToday, 0, 1e4)
		s.lastFreeDay = int(s.lastFreeDay, 0, 1e7)
		s.gumDay = int(s.gumDay, 0, 1e7)
		s.gumToday = int(s.gumToday, 0, 1e4)
		s.total = int(s.total, 0, 1e9)
		s.sinceEpic = int(s.sinceEpic, 0, 1e6)
		s.sinceLegendary = int(s.sinceLegendary, 0, 1e6)
		s.parts = int(s.parts, 0, 1e6)
		for _, key in { "gadgets", "species" } do
			for k, v in s[key] do
				if type(k) ~= "string" or v ~= true then
					s[key][k] = nil
				end
			end
		end
		while #s.history > Spins.HistoryMax do
			table.remove(s.history, 1)
		end
		local levels: any = p.season.gadgetLevels
		for k, v in levels do
			if type(k) ~= "string" or type(v) ~= "number" or v ~= v then
				levels[k] = nil
			else
				levels[k] = math.clamp(math.floor(v), 1, Gadgets.Levels.MaxLevel)
			end
		end
	end)

	RemoteGuard.onInvoke("RequestSpin", function(v: any): SpinPayload?
		if type(v) ~= "table" then
			return nil
		end
		local machine = RemoteGuard.V.taggedAny(v.machine, TAG)
		if not machine or (v.gumdrops ~= nil and type(v.gumdrops) ~= "boolean") then
			return nil
		end
		return { machine = machine, gumdrops = v.gumdrops == true }
	end, handleSpin)

	-- Sell Station sales (C9) count like tunnel banking.
	EconomyService.onStationSold = function(player: Player, value: number)
		if not Actor.isBot(player) then
			SpinService.noteDelivery(player, value)
		end
	end
	PickupService.Delivered.connect(function(ev: PickupService.PickupEvent)
		local player = ev.player
		if player and ev.item then
			SpinService.noteDelivery(player, tonumber(ev.item.value) or 0)
		end
	end)

	Players.PlayerRemoving:Connect(function(player: Player)
		busyUntil[player] = nil
		tripAt[player] = nil
	end)
end

function SpinService.start()
	for _, machine in CollectionService:GetTagged(TAG) do
		setupMachine(machine)
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(setupMachine)
end

return SpinService
