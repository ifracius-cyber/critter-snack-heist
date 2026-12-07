--!strict
-- RaidService (SPEC v0.4 §5.2): den raids in The Hollow.
--  Eligibility: den Lv >= 3, not own/crew den, den cooldown clear (10 min after each successful raid) and < 3
--  successful raids in the last hour, Door Lock not active, raider in the Burrow Ring (everyone there is a Bandit),
--  raider not under Newbie Glow and owner past their first 3 city visits, raider not locked out (30 s after a Boop/KO)
--  and not already carrying a haul.
--  1. Door: RequestDoorPick, one server-timed round (3 s) per Nibble Pick; PicksNeeded = 1 + Lock Charms; first jiggle
--     alerts the owner + crew; door opens 25 s for the raider's crew.
--  2. One haul per raid: Shelf snack (2 s, never a Safe Shelf), Crumb Sack from Loose Crumbs (2 s, 10 %, 50..3,000),
--     Stash (TODO), Safe (SafeService).
--  3. Deliver = enter your own DenPlot volume. Boop (owner/crew, 6 studs), raider KO, drop or leaving returns it.
-- TODO(v2): raids on Away/Snoozing dens + DenRaidLedger_v1 (needs DenLeaseService); Stash hauls; trap triggers.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Snacks = require(Shared.Config.Snacks)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local EconomyService = require(script.Parent.EconomyService)
local CritterService = require(script.Parent.CritterService)
local PickupService = require(script.Parent.PickupService)
local CombatService = require(script.Parent.CombatService)
local BuildService = require(script.Parent.BuildService)
local DenService = require(script.Parent.DenService)
local PresenceService = require(script.Parent.PresenceService)
local BatchService = require(script.Parent.BatchService)  -- feedback #3: rob only inside your settlement batch

export type HaulPart = { uid: string, kind: "Snack" | "Crumbs" | "Item", key: string?, crumbs: number, item: Types.PantryItem? }
type Haul = { plot: number, ownerId: number, parts: { HaulPart } }
type DoorState = { progress: number, raiderId: number, openUntil: number, openFor: string }
type Pick = { door: Instance, plot: number, token: number }
type Hold = { target: Instance, kind: string, t: number }

local RaidService = {}

local hauls: { [Player]: Haul } = {}
local doors: { [number]: DoorState } = {}
local picking: { [Player]: Pick } = {}
local holds: { [Player]: Hold } = {}
local lockout: { [Player]: number } = {}
local lastAlertAt: { [number]: number } = {}

-- Set by SafeService: a Boop / KO interrupts a running crack by this raider.
RaidService.interruptCrack = function(_raider: Player) end

local function crewKey(player: Player): string
	local crew = Util.strAttr(player, "CrewId", "")
	return if crew ~= "" then crew else ("u" .. player.UserId)
end

local function alert(plot: number, raider: Player, phase: Types.RaidAlertPhase, endsAt: number?)
	local owner = DenService.ownerOf(plot)
	if not owner then
		return
	end
	lastAlertAt[plot] = Util.now()
	PresenceService.alertOwner(owner.UserId, { plotIndex = plot, raiderUserId = raider.UserId, phase = phase, endsAt = endsAt })
end
RaidService.alert = alert

local function setInProgress(plot: number)
	local model = DenService.plotModel(plot)
	if not model then
		return
	end
	local busy = false
	local d = doors[plot]
	if d and (d.progress > 0 or d.openUntil > Util.now()) then
		busy = true
	end
	for _, h in hauls do
		if h.plot == plot then
			busy = true
		end
	end
	Util.setAttr(model, "RaidInProgress", busy)
end

------------------------------------------------------------------ eligibility
-- nil = raider may raid this plot now.
function RaidService.raidError(raider: Player, plot: number): Types.ErrorCode?
	local owner = DenService.ownerOf(plot)
	local root = Util.getRoot(raider)
	if not owner or not root then
		return "Unavailable"
	end
	if owner == raider or Util.sameCrew(owner, raider) or not BatchService.canRob(raider, owner) then
		return "NotEligible"
	end
	if Util.team(raider) ~= "Bandit" or not Util.isHollow(root.Position) or not Util.inTagged("BurrowRing", root.Position) then
		return "WrongState"
	end
	if CritterService.isNewbie(raider) or Util.now() < (lockout[raider] or 0) or hauls[raider] then
		return "NotEligible"
	end
	local p = DataService.get(owner)
	if not p then
		return "Unavailable"
	end
	if p.permanent.cityVisits <= Constants.NEWBIE_VISITS or p.season.den.denLevel < Constants.RAIDABLE_DEN_LEVEL then
		return "NotEligible"
	end
	local nowU = Util.unix()
	if nowU < p.season.raids.cooldownUntil then
		return "RaidCooldown"
	end
	local recent = 0
	for _, t in p.season.raids.recent do
		if nowU - t < 3600 then
			recent += 1
		end
	end
	if recent >= Constants.RAID_MAX_PER_HOUR then
		return "RaidCap"
	end
	local model = DenService.plotModel(plot)
	if model and Util.numAttr(model, "ShieldUntil", 0) > Util.now() then
		return "Locked"
	end
	return nil
end

function RaidService.doorOpenFor(plot: number, player: Player): boolean
	local d = doors[plot]
	return d ~= nil and d.openUntil > Util.now() and d.openFor == crewKey(player)
end

------------------------------------------------------------------ hauls
-- Gives carried haul parts to the raider and records them. parts[i].uid is filled here.
function RaidService.giveHaul(raider: Player, plot: number, parts: { HaulPart })
	local owner = DenService.ownerOf(plot)
	for _, part in parts do
		if part.kind == "Crumbs" then
			part.uid = PickupService.giveCarried(raider, {
				kind = "CrumbPouch", itemId = "crumb_sack", tier = "Common", value = part.crumbs, weight = 0, isGolden = false,
			}, { crumbs = part.crumbs, fromPlotIndex = plot })
		else
			local item = part.item
			local itemId = if item then item.itemId else ""
			local def = Snacks[itemId]
			part.uid = PickupService.giveCarried(raider, {
				kind = if item then item.kind else "Snack", itemId = itemId, tier = if def then def.tier else "Common",
				value = EconomyService.pantryValue(item or { kind = "Snack", itemId = itemId, crewBonus = 0 }),
				weight = if def then def.weight else 1, isGolden = false, crateContents = if item then item.contents else nil,
			}, { fromPlotIndex = plot })
		end
	end
	hauls[raider] = { plot = plot, ownerId = if owner then owner.UserId else 0, parts = parts }
	setInProgress(plot)
end

-- Haul goes back to the owner (Boop, KO, drop, raider left).
local function returnHaul(raider: Player, reason: Types.RaidAlertPhase?)
	local h = hauls[raider]
	if not h then
		return
	end
	hauls[raider] = nil
	local owner = Actor.byUserId(h.ownerId)
	local p = owner and DataService.get(owner)
	for _, part in h.parts do
		PickupService.removePickup(part.uid, "Returned")
		if owner and p then
			if part.kind == "Crumbs" then
				p.season.looseCrumbs += part.crumbs
				DataService.recomputeBanked(owner, p)
			elseif part.kind == "Snack" and part.key and part.item and not p.season.den.shelves[part.key] then
				p.season.den.shelves[part.key] = part.item.itemId
				DataService.markChanged(owner, { "season", "den" })
			elseif part.item then
				EconomyService.addToPantry(owner, p, { part.item })
			end
		end
		-- TODO(v2): owner offline -> DenRaidLedger_v1 compensation entry.
	end
	if owner then
		DenService.rebuild(owner)
		if reason then
			alert(h.plot, raider, reason, nil)
		end
	end
	setInProgress(h.plot)
end
RaidService.returnHaul = returnHaul

local function deliver(raider: Player, h: Haul)
	hauls[raider] = nil
	local rp = DataService.get(raider)
	local uids: { string } = {}
	for _, part in h.parts do
		table.insert(uids, part.uid)
	end
	PickupService.removeCarried(raider, uids)
	if rp then
		for _, part in h.parts do
			if part.kind == "Crumbs" then
				EconomyService.addBanked(raider, part.crumbs, "Raid")
			elseif part.item then
				EconomyService.addToPantry(raider, rp, { part.item })
			end
		end
	end
	local owner = Actor.byUserId(h.ownerId)
	local op = owner and DataService.get(owner)
	if owner and op then
		local nowU = Util.unix()
		table.insert(op.season.raids.recent, nowU)
		while #op.season.raids.recent > 10 do
			table.remove(op.season.raids.recent, 1)
		end
		op.season.raids.cooldownUntil = nowU + Constants.RAID_COOLDOWN
		DataService.markChanged(owner, { "season", "raids" })
		DenService.rebuild(owner)
	end
	doors[h.plot] = nil
	local door = DenService.doorOf(h.plot)
	if door then
		Util.setAttr(door, "OpenUntil", 0)
		Util.setAttr(door, "OpenForCrewId", "")
	end
	alert(h.plot, raider, "Taken", nil)
	setInProgress(h.plot)
	Util.toast(raider, "raid_success")
end

------------------------------------------------------------------ door picks
local function handleDoorPick(raider: Player, door: Instance)
	local plot = Util.numAttr(door, "PlotIndex", 0)
	local p = DataService.get(raider)
	local root = Util.getRoot(raider)
	local cf = Util.pivotOf(door)
	if not p or not root or not cf or picking[raider] then
		return
	end
	if RaidService.raidError(raider, plot) then
		return
	end
	if p.season.tools.nibblePicks < 1 then
		Util.toast(raider, "no_picks")
		return
	end
	if (cf.Position - root.Position).Magnitude > Constants.DOOR_RANGE + Constants.RANGE_SLACK then
		return
	end
	local d = doors[plot]
	if d and d.raiderId ~= raider.UserId and d.openUntil <= Util.now() and d.progress > 0 then
		return   -- someone else is picking this door
	end
	if not d then
		d = { progress = 0, raiderId = raider.UserId, openUntil = 0, openFor = "" }
		doors[plot] = d
		alert(plot, raider, "DoorJiggle", nil)
	end
	local token = os.clock()
	picking[raider] = { door = door, plot = plot, token = token }
	setInProgress(plot)
	-- TODO(v2): NibbleService minigame (server-timed pointer window) replaces this fixed 3 s round.
	task.delay(Constants.DOOR_PICK_TIME, function()
		local pk = picking[raider]
		if not pk or pk.token ~= token then
			return
		end
		picking[raider] = nil
		local r = Util.getRoot(raider)
		local ds = doors[plot]
		if not r or not ds or (cf.Position - r.Position).Magnitude > Constants.DOOR_RANGE + Constants.RANGE_SLACK then
			return
		end
		local prof = DataService.get(raider)
		if not prof or prof.season.tools.nibblePicks < 1 then
			return
		end
		prof.season.tools.nibblePicks -= 1
		DataService.markChanged(raider, { "season", "tools" })
		DataService.refresh(raider)
		ds.progress += 1
		ds.raiderId = raider.UserId
		local needed = Util.numAttr(door, "PicksNeeded", 1)
		if ds.progress >= needed then
			ds.openUntil = Util.now() + Constants.RAID_DOOR_OPEN
			ds.openFor = crewKey(raider)
			Util.setAttr(door, "OpenUntil", ds.openUntil)
			Util.setAttr(door, "OpenForCrewId", ds.openFor)
			alert(plot, raider, "DoorOpen", ds.openUntil)
		end
	end)
end

------------------------------------------------------------------ raid grab
local function holdTime(kind: string): number
	return if kind == "Stash" then Constants.STASH_HOLD else Constants.RAID_HOLD
end

local function handleGrab(raider: Player, payload: Types.RaidGrabPayload)
	if payload.phase == "Cancel" then
		holds[raider] = nil
		return
	end
	if payload.kind == "Safe" then
		return   -- RequestSafeCrack
	end
	local target = payload.target
	local plot = Util.numAttr(target, "PlotIndex", 0)
	local root = Util.getRoot(raider)
	local cf = Util.pivotOf(target)
	if not root or not cf or RaidService.raidError(raider, plot) or not RaidService.doorOpenFor(plot, raider) then
		holds[raider] = nil
		return
	end
	if (cf.Position - root.Position).Magnitude > Constants.GRAB_RANGE + Constants.RANGE_SLACK then
		holds[raider] = nil
		return
	end
	if payload.phase == "Begin" then
		holds[raider] = { target = target, kind = payload.kind, t = os.clock() }
		return
	end
	local hold = holds[raider]
	holds[raider] = nil
	if not hold or hold.target ~= target or hold.kind ~= payload.kind
		or os.clock() - hold.t < holdTime(payload.kind) - Constants.HOLD_SLACK then
		return
	end
	local owner = DenService.ownerOf(plot)
	local p = owner and DataService.get(owner)
	if not owner or not p then
		return
	end
	if payload.kind == "Shelf" then
		local key = Util.numAttr(target, "Pid", 0) .. ":" .. Util.numAttr(target, "SlotIndex", 0)
		local id = p.season.den.shelves[key]
		if not id or DenService.safeShelfKeys(p.season.den.shelves)[key] then
			return
		end
		p.season.den.shelves[key] = nil
		DataService.markChanged(owner, { "season", "den" })
		RaidService.giveHaul(raider, plot, { { uid = "", kind = "Snack", key = key, crumbs = 0, item = { kind = "Snack", itemId = id, crewBonus = 0 } } })
		DenService.rebuild(owner)
	elseif payload.kind == "LoosePile" then
		local amount = EconomyService.takeLoose(owner, p, Formulas.looseGrab(p.season.looseCrumbs))
		if amount <= 0 then
			return
		end
		RaidService.giveHaul(raider, plot, { { uid = "", kind = "Crumbs", crumbs = amount } })
	else
		return   -- TODO(v2): Stash contents (season data + Build Mode stash items)
	end
	alert(plot, raider, "Taken", nil)
end

------------------------------------------------------------------ lifecycle
function RaidService.init()
	BuildService.raidLocked = function(plot: number): boolean
		local model = DenService.plotModel(plot)
		return (model ~= nil and Util.boolAttr(model, "RaidInProgress", false))
			or Util.now() - (lastAlertAt[plot] or -math.huge) < Constants.RAID_ALERT_LOCK
	end

	RemoteGuard.onEvent("RequestDoorPick", function(v: any): Types.DoorPickPayload?
		local door = if type(v) == "table" then RemoteGuard.V.tagged(v.door, "Model", "DenDoor") else nil
		return if door then { door = door :: Model } else nil
	end, function(player: Player, payload: Types.DoorPickPayload)
		handleDoorPick(player, payload.door)
	end)

	RemoteGuard.onEvent("RequestRaidGrab", function(v: any): Types.RaidGrabPayload?
		if type(v) ~= "table" then
			return nil
		end
		local phase = RemoteGuard.V.enum(v.phase, { "Begin", "Complete", "Cancel" })
		local kind = RemoteGuard.V.enum(v.kind, { "Shelf", "LoosePile", "Stash", "Safe" })
		local tag = if kind == "Shelf" then "ShelfSlot" elseif kind == "LoosePile" then "LoosePile" elseif kind == "Stash" then "Stash" else "Safe"
		local target = RemoteGuard.V.taggedAny(v.target, tag)
		if not phase or not kind or not target then
			return nil
		end
		return { phase = phase :: any, target = target, kind = kind :: any }
	end, handleGrab)

	RemoteGuard.onEvent("RequestBoop", function(v: any): Types.TargetPayload?
		local target = if type(v) == "table" then RemoteGuard.V.player(v.target) else nil
		return if target then { target = target } else nil
	end, function(player: Player, payload: Types.TargetPayload)
		local raider = payload.target
		local h = hauls[raider]
		local cracking = Util.numAttr(raider, "RaidingPlot", 0)
		local plot = if h then h.plot else cracking
		local owner = DenService.ownerOf(plot)
		if plot == 0 or not owner or not (player == owner or Util.sameCrew(player, owner)) then
			return
		end
		local a, b = Util.getRoot(player), Util.getRoot(raider)
		if not a or not b or (a.Position - b.Position).Magnitude > Constants.BOOP_RANGE + Constants.RANGE_SLACK then
			return
		end
		Util.effect("boop", b.Position, player.UserId)
		RaidService.interruptCrack(raider)
		lockout[raider] = Util.now() + Constants.RAID_LOCKOUT
		returnHaul(raider, "Booped")
	end)

	-- KO'd raider: the haul returns to the owner, 30 s lockout (respawn at their own den door is CombatService's).
	CombatService.KO.connect(function(ev: CombatService.KOEvent)
		if hauls[ev.victim] or Util.numAttr(ev.victim, "RaidingPlot", 0) ~= 0 then
			RaidService.interruptCrack(ev.victim)
			lockout[ev.victim] = Util.now() + Constants.RAID_LOCKOUT
			returnHaul(ev.victim, nil)
		end
	end)
	CombatService.Damaged.connect(function(ev: CombatService.DamageEvent)
		local pk = picking[ev.victim]
		if pk then
			picking[ev.victim] = nil   -- damage cancels the pick round
		end
		RaidService.interruptCrack(ev.victim)
	end)
	-- Haul item left the raider's hands some other way (drop / reset): it goes home.
	PickupService.CarryChanged.connect(function(player: Player)
		local h = hauls[player]
		if not h then
			return
		end
		local carried = PickupService.getCarried(player)
		for _, part in h.parts do
			if not table.find(carried, part.uid) then
				returnHaul(player, nil)
				return
			end
		end
	end)

	DataService.ProfileReleasing.connect(function(player: Player)
		returnHaul(player, nil)
		picking[player] = nil
		holds[player] = nil
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		lockout[player] = nil
		-- Owner left: drop door state for their plot (the den leaves with them).
		for plot, d in doors do
			if not DenService.ownerOf(plot) or d.raiderId == player.UserId then
				doors[plot] = nil
			end
		end
	end)
end

function RaidService.start()
	task.spawn(function()
		while true do
			task.wait(0.2)
			for raider, h in hauls do
				local root = Util.getRoot(raider)
				local ownPlot = DenService.plotIndexOf(raider)
				local model = if ownPlot > 0 then DenService.plotModel(ownPlot) else nil
				local base = model and Util.pivotOf(model)
				-- Plot volume is the thin PlotBase slab: test the footprint at slab height (2026-12-06 fix).
				if root and model and base
					and Util.contains(model, Vector3.new(root.Position.X, base.Position.Y, root.Position.Z)) then
					deliver(raider, h)
				end
			end
			local now = Util.now()
			for plot, d in doors do
				if d.openUntil > 0 and d.openUntil <= now then
					local hauling = false
					for _, h in hauls do
						if h.plot == plot then
							hauling = true
						end
					end
					if not hauling then
						doors[plot] = nil
						local door = DenService.doorOf(plot)
						if door then
							Util.setAttr(door, "OpenUntil", 0)
							Util.setAttr(door, "OpenForCrewId", "")
						end
						setInProgress(plot)
					end
				end
			end
		end
	end)
end

return RaidService
