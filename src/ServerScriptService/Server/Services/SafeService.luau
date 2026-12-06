--!strict
-- SafeService (SPEC v0.4 §5.3, owner decision D4 = B): Cookie Tin / Pantry Safe / Vault Box placed in Build Mode.
--  * Deposit / withdraw (owner, <= 8 studs, capacity / item slots, not while being cracked). Crumbs move between
--    Loose and the safe; items between the Pantry and the safe.
--  * Crack (RequestSafeCrack): a raider with the den door open for their crew and a Wiggle Whisk, within 4 studs,
--    while the OWNER IS ONLINE ANYWHERE (PresenceService; offline = untouchable). Server timer = tier time + charms.
--    Owner + crew are alerted at once (cross-server, "Rush home"). Boop, damage, a trap or moving > 4 studs away
--    resets it. Success = one haul: min(unprotected crumbs, raid cap) as a Crumb Sack + 1 random unprotected item.
-- Protected share (50/70/85 % crumbs, first 1/3/6 items) is never taken.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Safes = require(Shared.Config.Safes)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local EconomyService = require(script.Parent.EconomyService)
local BuildService = require(script.Parent.BuildService)
local DenService = require(script.Parent.DenService)
local RaidService = require(script.Parent.RaidService)
local PresenceService = require(script.Parent.PresenceService)

type Crack = { safe: Instance, plot: number, pid: number, endsAt: number, token: number }

local SafeService = {}
local cracks: { [Player]: Crack } = {}

local fail = RemoteGuard.fail
local ok = RemoteGuard.ok

local function setCracking(safe: Instance, userId: number, endsAt: number)
	Util.setAttr(safe, "CrackingByUserId", userId)
	Util.setAttr(safe, "CrackEndsAt", endsAt)
end

local function beingCracked(plot: number, pid: number): boolean
	for _, c in cracks do
		if c.plot == plot and c.pid == pid then
			return true
		end
	end
	return false
end

function SafeService.interrupt(raider: Player)
	local c = cracks[raider]
	if not c then
		return
	end
	cracks[raider] = nil
	setCracking(c.safe, 0, 0)
	Util.setAttr(raider, "RaidingPlot", 0)
end

------------------------------------------------------------------ owner deposit / withdraw
-- Returns the profile, safe and def, or an ErrorCode as the 4th value so the client can show why (playtest fix:
-- standing too far away used to come back as a bare NotEligible).
local function ownSafe(player: Player, pid: number): (Types.PlayerProfile?, Types.SafeData?, Safes.SafeDef?, Types.ErrorCode?)
	local p = DataService.get(player)
	local plot = DenService.plotIndexOf(player)
	local part = if plot > 0 then BuildService.partOf(plot, pid) else nil
	local root = Util.getRoot(player)
	if not p or not part or not root then
		return nil, nil, nil, "NotOwner"
	end
	if Util.team(player) ~= "Bandit" then
		return nil, nil, nil, "WrongState"
	end
	if (part.Position - root.Position).Magnitude > Constants.SAFE_RANGE + Constants.RANGE_SLACK then
		return nil, nil, nil, "TooFar"
	end
	local safe = p.season.safes[tostring(pid)]
	local def = safe and Safes[safe.tier]
	if not safe or not def or (p.season.denGear[def.itemId] or 0) <= 0 then
		return nil, nil, nil, "NotOwner"
	end
	if beingCracked(plot, pid) then
		return nil, nil, nil, "Locked"
	end
	return p, safe, def, nil
end

local function handleDeposit(player: Player, payload: Types.SafeMovePayload): any
	local p, safe, def, err = ownSafe(player, payload.pid)
	if not p or not safe or not def then
		return fail(err or "NotEligible")
	end
	if payload.crumbs then
		local n = math.min(payload.crumbs, math.floor(p.season.looseCrumbs), def.capacity - safe.crumbs)
		if n <= 0 then
			return fail("NotEnoughCrumbs")
		end
		p.season.looseCrumbs -= n
		safe.crumbs += n
		DataService.recomputeBanked(player, p)
	end
	if payload.pantryIndex then
		local item = p.season.den.pantry[payload.pantryIndex]
		if not item or #safe.items >= def.slots then
			return fail("PantryFull")
		end
		table.remove(p.season.den.pantry, payload.pantryIndex)
		table.insert(safe.items, item)
		DataService.markChanged(player, { "season", "den", "pantry" })
		DataService.markChanged(player, { "season", "safes" })
	end
	return ok({ crumbs = safe.crumbs, items = #safe.items })
end

local function handleWithdraw(player: Player, payload: Types.SafeMovePayload): any
	local p, safe, _def, err = ownSafe(player, payload.pid)
	if not p or not safe then
		return fail(err or "NotEligible")
	end
	if payload.crumbs then
		local n = math.min(payload.crumbs, safe.crumbs)
		if n <= 0 then
			return fail("NotEnoughCrumbs")
		end
		safe.crumbs -= n
		p.season.looseCrumbs += n
		DataService.recomputeBanked(player, p)
	end
	if payload.slot then
		local item = safe.items[payload.slot]
		if not item or #p.season.den.pantry >= Constants.PANTRY_MAX then
			return fail("PantryFull")
		end
		table.remove(safe.items, payload.slot)
		table.insert(p.season.den.pantry, item)
		DataService.markChanged(player, { "season", "den", "pantry" })
		DataService.markChanged(player, { "season", "safes" })
	end
	return ok({ crumbs = safe.crumbs, items = #safe.items })
end

------------------------------------------------------------------ crack
local function finishCrack(raider: Player, c: Crack)
	cracks[raider] = nil
	setCracking(c.safe, 0, 0)
	Util.setAttr(raider, "RaidingPlot", 0)
	local owner = DenService.ownerOf(c.plot)
	local p = owner and DataService.get(owner)
	local safe = p and p.season.safes[tostring(c.pid)]
	local def = safe and Safes[safe.tier]
	if not owner or not p or not safe or not def or not PresenceService.isOnline(owner.UserId) then
		return
	end
	local unprotected = math.floor(safe.crumbs * (1 - def.protectedShare))
	local crumbs = math.min(unprotected, def.raidCap)
	local parts: { RaidService.HaulPart } = {}
	if crumbs > 0 then
		safe.crumbs -= crumbs
		table.insert(parts, { uid = "", kind = "Crumbs", crumbs = crumbs })
	end
	if #safe.items > def.protectedItems then
		local i = math.random(def.protectedItems + 1, #safe.items)
		local item = table.remove(safe.items, i)
		if item then
			table.insert(parts, { uid = "", kind = "Item", crumbs = 0, item = item })
		end
	end
	DataService.recomputeBanked(owner, p)
	if #parts > 0 then
		RaidService.giveHaul(raider, c.plot, parts)
	end
	RaidService.alert(c.plot, raider, "Taken", nil)
end

local function handleCrack(raider: Player, payload: Types.SafeCrackPayload)
	if payload.phase == "Cancel" then
		SafeService.interrupt(raider)
		return
	end
	if payload.phase ~= "Begin" or cracks[raider] then
		return   -- the server timer completes the crack; "Complete" is ignored
	end
	local safePart = payload.safe
	local plot = Util.numAttr(safePart, "PlotIndex", 0)
	local pid = Util.numAttr(safePart, "Pid", 0)
	local owner = DenService.ownerOf(plot)
	local rp = DataService.get(raider)
	local root = Util.getRoot(raider)
	local cf = Util.pivotOf(safePart)
	if not owner or not rp or not root or not cf then
		return
	end
	if RaidService.raidError(raider, plot) or not RaidService.doorOpenFor(plot, raider) then
		return
	end
	if not rp.season.tools.whisk then
		Util.toast(raider, "need_whisk")
		return
	end
	if (cf.Position - root.Position).Magnitude > Constants.WHISK_RANGE + Constants.RANGE_SLACK or beingCracked(plot, pid) then
		return
	end
	if not PresenceService.isOnline(owner.UserId) then
		Util.toast(raider, "safe_owner_offline")   -- offline = untouchable
		return
	end
	local op = DataService.get(owner)
	local safe = op and op.season.safes[tostring(pid)]
	if not op or not safe then
		return
	end
	local endsAt = Util.now() + Formulas.crackTime(safe.tier, op.season.charms)
	local c: Crack = { safe = safePart, plot = plot, pid = pid, endsAt = endsAt, token = os.clock() }
	cracks[raider] = c
	setCracking(safePart, raider.UserId, endsAt)
	Util.setAttr(raider, "RaidingPlot", plot)
	RaidService.alert(plot, raider, "SafeCrack", endsAt)
end

------------------------------------------------------------------ lifecycle
local function movePayload(v: any): Types.SafeMovePayload?
	if type(v) ~= "table" then
		return nil
	end
	local pid = RemoteGuard.V.int(v.pid, 1, 1e6)
	if not pid then
		return nil
	end
	local out: Types.SafeMovePayload = { pid = pid }
	if v.crumbs ~= nil then
		out.crumbs = RemoteGuard.V.int(v.crumbs, 1, 1e9)
		if not out.crumbs then
			return nil
		end
	end
	if v.pantryIndex ~= nil then
		out.pantryIndex = RemoteGuard.V.int(v.pantryIndex, 1, Constants.PANTRY_MAX)
		if not out.pantryIndex then
			return nil
		end
	end
	if v.slot ~= nil then
		out.slot = RemoteGuard.V.int(v.slot, 1, 8)
		if not out.slot then
			return nil
		end
	end
	return out
end

function SafeService.init()
	RaidService.interruptCrack = SafeService.interrupt
	RemoteGuard.onInvoke("RequestSafeDeposit", movePayload, handleDeposit)
	RemoteGuard.onInvoke("RequestSafeWithdraw", movePayload, handleWithdraw)
	RemoteGuard.onEvent("RequestSafeCrack", function(v: any): Types.SafeCrackPayload?
		if type(v) ~= "table" then
			return nil
		end
		local phase = RemoteGuard.V.enum(v.phase, { "Begin", "Complete", "Cancel" })
		local safe = RemoteGuard.V.taggedAny(v.safe, "Safe")
		if not phase or not safe then
			return nil
		end
		return { phase = phase :: any, safe = safe :: any }
	end, handleCrack)
	Players.PlayerRemoving:Connect(function(player: Player)
		SafeService.interrupt(player)
		for raider, c in cracks do
			if not DenService.ownerOf(c.plot) or DenService.ownerOf(c.plot) == player then
				SafeService.interrupt(raider)
			end
		end
	end)
end

function SafeService.start()
	task.spawn(function()
		while true do
			task.wait(0.2)
			local now = Util.now()
			for raider, c in cracks do
				local root = Util.getRoot(raider)
				local cf = Util.pivotOf(c.safe)
				if not root or not cf or not c.safe.Parent
					or (cf.Position - root.Position).Magnitude > Constants.WHISK_RANGE + Constants.RANGE_SLACK then
					SafeService.interrupt(raider)
				elseif now >= c.endsAt then
					finishCrack(raider, c)
				end
			end
		end
	end)
end

return SafeService
