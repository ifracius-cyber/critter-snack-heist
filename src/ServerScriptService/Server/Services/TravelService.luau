--!strict
-- TravelService (SPEC v0.4 §1.1): Crumbton <-> The Hollow.
--  * Burrow Tunnels (City): server-detected entry (5 Hz, outside -> inside path, no teleport-in). Banking happens
--    HERE, before any teleport: carried snacks/crates/ingredients -> Pantry, found gadgets -> inventory, saddlebag,
--    Pocket Crumbs -> Banked. Keys are lost. Then meta.travel ticket + saveAndWait, then TeleportAsync.
--  * Town Trolley (Hollow): RequestTravel at a TrolleyPad, 3 s boarding, crewmates within 20 studs get an invite.
--  * Bandit KO respawn: KORespawn ticket to The Hollow (nothing carried, nothing banked).
--  * TeleportData is NEVER read for state; the destination applies meta.travel only if toPlace matches and the
--    ticket is < 120 s old, then clears it. Crew parties travel in one TeleportAsync call (TeleportOptions).
--  * Retries: 3 attempts, then the Tunnel Lobby (haul already banked).
--  * Studio, or a place id of 0: logs the teleport instead and simulates arrival (AllInOne) / the lobby.
-- TODO(v2): MatchmakingService (CityServers_v1 / HollowServers_v1 heartbeats, server pick); today the engine picks.
-- C10 (owner feedback #2, CONTRACTS §8k): Exit Points are now the ONLY player travel path, in both places.
--  * Markers tagged "ExitPoint" (Config/ExitPoints). Server-detected entry (5 Hz, walked in, not teleported in) ->
--    NotifyExitPoint "Enter" with the destination options -> RequestExitTravel {exitId, dest} -> validated here.
--  * City -> Hollow banks exactly like the old tunnels; Hollow -> City and same-place hops just move you.
--  * Parked behind flags (never deleted): human Burrow Tunnel entry (ExitPoints.LegacyBurrowTunnels) and human
--    Trolley / RangerTrolley requests (ExitPoints.LegacyTrolley). AI bots keep both (ExitPoints.BotsUseLegacy).
--  * The ticket carries `dest` so the arrival lands at that destination's exit (or the den door for "Den").
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")
local TeleportService = game:GetService("TeleportService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local SeasonClock = require(Shared.SeasonClock)
local PlaceRole = require(Shared.PlaceRole)
local Gadgets = require(Shared.Config.Gadgets)
local Scanner = require(Shared.Config.Scanner)
local ExitPoints = require(Shared.Config.ExitPoints)   -- C10
local Heists = require(Shared.Config.Heists)           -- C11 loot rules
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local Status = require(script.Parent.Parent.Status)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local EconomyService = require(script.Parent.EconomyService)
local MovementService = require(script.Parent.MovementService)
local CritterService = require(script.Parent.CritterService)
local RoleService = require(script.Parent.RoleService)
local RangerShift = require(ReplicatedStorage.Shared.Config.RangerShift)
local PickupService = require(script.Parent.PickupService)
local HeatService = require(script.Parent.HeatService)
local CombatService = require(script.Parent.CombatService)
local TelemetryService = require(script.Parent.TelemetryService)
local BatchService = require(script.Parent.BatchService)   -- feedback #3: batch map servers + first-join route
local Batches = require(Shared.Config.Batches)

type Invite = { id: string, from: Player, to: Player, pad: Instance, expiresAt: number }
type Boarding = { leader: Player, party: { Player }, pad: Instance, intent: Types.TravelIntent, endsAt: number }
type Batch = { players: { Player }, crewId: string }

local PRIVATE_STORE = "PrivateCodes_v1"
local MAX_TUNNEL_STEP = (Constants.DASH_DISTANCE / Constants.DASH_TIME) * 0.2 * 1.5 + 4   -- studs per 5 Hz sample

local TravelService = {}

-- Set by RideService: removes the player's ride (it goes home) and returns saddlebag items for banking.
TravelService.takeSaddle = function(_player: Player): { Types.CarryItem }
	return {}
end
TravelService.sendRideHome = function(_player: Player, _penalty: boolean) end

local track: { [Player]: Vector3 } = {}
local inFlight: { [Player]: boolean } = {}
local lastTunnelAt: { [Player]: number } = {}
local batches: { [string]: Batch } = {}
local boardings: { [Player]: Boarding } = {}
local invites: { [string]: Invite } = {}
local arrivals: { [Player]: Types.TravelTicket } = {}
local privateCodes: { [string]: string } = {}
-- C10 exit points
type ExitInside = { inst: Instance, id: string, sig: string }
local insideExit: { [Player]: ExitInside } = {}
local exitSuppressed: { [Player]: Instance } = {}   -- teleported / spawned into this exit: step out first
local exitTrack: { [Player]: Vector3 } = {}
local lastHop: { [Player]: number } = {}

local function notify(player: Player, phase: Types.TravelPhase, reason: string?, extra: { [string]: any }?)
	local payload: Types.NotifyTravelPayload = {
		phase = phase, reason = reason,
		boardingEndsAt = if extra then extra.boardingEndsAt else nil,
		banked = if extra then extra.banked else nil,
	}
	Util.fireClient(Remotes.event("NotifyTravel"), player, payload)
end

------------------------------------------------------------------ banking (tunnel entry, shutdown)
local function crewBonusAtTunnel(player: Player): number
	local n = 0
	local now = Util.now()
	for _, mate in Util.crewmates(player) do
		local t = lastTunnelAt[mate]
		local r, mr = Util.getRoot(player), Util.getRoot(mate)
		if (t and now - t <= Constants.PARTY_WINDOW)
			or (r and mr and (r.Position - mr.Position).Magnitude <= Constants.CREW_RANGE) then
			n += 1
		end
	end
	return Formulas.crewBonus(n)
end

-- Banks everything the player carries (and the saddlebag, and Pocket Crumbs). Saves are left to the caller.
function TravelService.bank(player: Player): { [string]: number }
	local p = DataService.get(player)
	if not p then
		return {}
	end
	local items = PickupService.takeAll(player, "Banked")
	local saddle = TravelService.takeSaddle(player)
	if #saddle == 0 then
		saddle = p.carry.saddle   -- ride already despawned (leave / shutdown): the saved copy
	end
	for _, ci in saddle do
		table.insert(items, {
			uid = "", kind = ci.kind, itemId = ci.itemId, tier = ci.tier, value = ci.value, weight = ci.weight,
			isGolden = ci.isGolden, rarity = ci.rarity, crateContents = ci.crateContents, crumbs = 0,
			carrierUserId = 0, fromPlotIndex = 0, crewBonus = 0,
		})
	end
	local pocket = EconomyService.takePocket(player)
	local crew = crewBonusAtTunnel(player)
	local root = Util.getRoot(player)
	local pos = if root then root.Position else Vector3.zero
	local pantry: { Types.PantryItem } = {}
	local haul, count = 0, 0
	local gadgetSales = 0
	local heistCrumbs = 0
	for _, item in items do
		if item.kind == "Key" or item.kind == "CrumbPouch" then
			continue   -- keys are lost when leaving the city; pouches are already Pocket Crumbs
		end
		count += 1
		haul += item.value
		if Heists.isLoot(item.itemId) then
			-- C11 heist loot has no Snacks def: it banks straight to Crumbs at its value (players are normally
			-- blocked from carrying it home, ExitPoints.BlockHeistLootExit; this covers bots, KO and shutdown).
			heistCrumbs += math.max(math.floor(item.value), 0)
		elseif item.kind == "Gadget" then
			local inv = p.season.gadgets.items
			if #inv < Constants.GADGET_INVENTORY then
				table.insert(inv, { type = item.itemId :: any, rarity = (item.rarity or "Common") :: any, gid = HttpService:GenerateGUID(false) })
			else
				gadgetSales += Gadgets.BuyBack[item.rarity or "Common"] or 0
			end
		else
			table.insert(pantry, { kind = item.kind, itemId = item.itemId, crewBonus = crew, contents = item.crateContents })
			if item.kind == "Snack" then
				p.permanent.snackBook[item.itemId] = (p.permanent.snackBook[item.itemId] or 0) + 1
				if item.isGolden then
					p.season.goldenFinds += 1
				end
			end
		end
		PickupService.Delivered.fire({ player = player, item = item, zoneId = "", position = pos, reason = "Banked" })
	end
	if #pantry > 0 then
		EconomyService.addToPantry(player, p, pantry)
	end
	if pocket > 0 then
		EconomyService.addBanked(player, pocket, "Banked", 0)   -- already counted as earned when sold
	end
	if heistCrumbs > 0 then
		EconomyService.addBanked(player, heistCrumbs, "Sell", heistCrumbs)
	end
	if gadgetSales > 0 then
		EconomyService.addBanked(player, gadgetSales, "GadgetSale")
		Util.toast(player, "gadget_inventory_full_sold", { crumbs = gadgetSales })
	end
	-- Snack Scanner: +1 charge per banking with >= 1 item, +1 more if the haul is >= 300.
	local tools = p.season.tools
	if count > 0 and tools.scannerTier > 0 then
		local def = Scanner[tools.scannerTier]
		local add = 1 + (if haul >= 300 then 1 else 0)
		tools.scannerCharge = math.min(tools.scannerCharge + add, if def then def.charges else tools.scannerCharge + add)
	end
	if count > 0 then
		p.permanent.pawXp += Formulas.heistPawXp(haul)
		EconomyService.noteExtraction(player)
	end
	p.carry.items = {}
	p.carry.keys = {}
	p.carry.saddle = {}
	p.carry.status = "None"
	DataService.markChanged(player, { "carry" })
	DataService.markChanged(player, { "season", "gadgets" })
	DataService.markChanged(player, { "season", "tools" })
	DataService.markChanged(player, { "season", "goldenFinds" })
	DataService.markChanged(player, { "permanent", "snackBook" })
	DataService.markChanged(player, { "permanent", "pawXp" })
	local summary = { items = count, value = haul, crumbs = pocket }
	TelemetryService.log("Banked", { userId = player.UserId, items = count, value = haul, pocket = pocket })
	return summary
end

------------------------------------------------------------------ teleport
local function placeIdFor(kind: Types.PlaceKind): number
	return (PlaceRole.placeIds :: any)[kind] or 0
end

local function reservedCode(kind: Types.PlaceKind): string?
	if game.PrivateServerId == "" or BatchService.isBatchServer() then
		return nil   -- public server, or a batch map server (its players go to the shared Crumbton)
	end
	local cached = privateCodes[kind]
	if cached then
		return cached
	end
	local key = "p_" .. game.PrivateServerId
	local ok, rec = DataService.kvGet(PRIVATE_STORE, key)
	if ok and type(rec) == "table" and type(rec[kind]) == "string" then
		privateCodes[kind] = rec[kind]
		return rec[kind]
	end
	local made, code = pcall(function(): string
		local c = TeleportService:ReserveServer(placeIdFor(kind))
		return c
	end)
	if not made or type(code) ~= "string" then
		return nil
	end
	local final = code
	DataService.kvUpdate(PRIVATE_STORE, key, function(old: any): any
		local t = if type(old) == "table" then old else {}
		if type(t[kind]) == "string" then
			final = t[kind]   -- another server won the race; use its code
			return nil
		end
		t[kind] = code
		return t
	end)
	privateCodes[kind] = final
	return final
end

local function writeTicket(player: Player, toPlace: Types.PlaceKind, intent: Types.TravelIntent, dest: string?): boolean
	local p = DataService.get(player)
	if not p then
		return false
	end
	p.meta.travel = {
		ticket = HttpService:GenerateGUID(false), toPlace = toPlace, intent = intent,
		crewId = Util.strAttr(player, "CrewId", ""), at = SeasonClock.unixNow(), dest = dest,
	}
	return DataService.saveAndWait(player)
end

------------------------------------------------------------------ C10 exit point arrivals
local function exitRadius(inst: Instance): number
	return math.clamp(Util.numAttr(inst, "Radius", ExitPoints.DefaultRadius), 2, 30)
end

local function exitMarker(exitId: string): Instance?
	for _, inst in Util.tagged("ExitPoint") do
		if inst:IsDescendantOf(workspace) and Util.strAttr(inst, "ExitId", "") == exitId then
			return inst
		end
	end
	return nil
end

-- Standing spot just outside an exit, facing away from it (marker LookVector = out).
local function exitArrival(exitId: string): CFrame?
	local inst = exitMarker(exitId)
	local cf = inst and Util.pivotOf(inst)
	if not inst or not cf then
		return nil
	end
	local look = Vector3.new(cf.LookVector.X, 0, cf.LookVector.Z)
	look = if look.Magnitude < 0.1 then Vector3.new(0, 0, -1) else look.Unit
	local pos = cf.Position + look * (exitRadius(inst) + ExitPoints.ArrivalClear) + Vector3.new(0, 3, 0)
	return CFrame.lookAt(pos, pos + look)
end

-- Where a destination puts this player on the current map (nil = no marker; callers fall back).
local function destArrival(player: Player, destId: string?): CFrame?
	if not destId then
		return nil
	end
	local d = ExitPoints.Destinations[destId]
	if not d then
		return nil
	end
	if d.id == "Den" then
		return CombatService.denDoorCFrame(player)
	end
	local exitId = d.exitId
	return if exitId then exitArrival(exitId) else nil
end

local function toLobby(player: Player, reason: string)
	inFlight[player] = nil
	CritterService.setTraveling(player, false)
	local lobby = Util.tagged("TunnelLobby")[1]
	local cf = lobby and Util.pivotOf(lobby)
	if cf and PlaceRole.kind == "City" then
		MovementService.teleport(player, cf + Vector3.new(0, 3, 0))
	end
	local p = DataService.get(player)
	if p then
		p.meta.travel = nil
	end
	notify(player, "Lobby", reason)
end

-- Studio / unset place: log, then simulate the arrival on this map when possible.
local function simulateArrival(player: Player, toPlace: Types.PlaceKind, intent: Types.TravelIntent, dest: string?)
	local p = DataService.get(player)
	if p then
		p.meta.travel = nil
	end
	inFlight[player] = nil
	CritterService.setTraveling(player, false)
	if toPlace == "Hollow" and PlaceRole.allInOne then
		local cf = CombatService.denDoorCFrame(player)
		local arrival = Util.tagged("TunnelArrival")[1]
		local at = cf or (arrival and Util.pivotOf(arrival))
		local exitAt = if dest and dest ~= "Den" then destArrival(player, dest) else nil   -- C10
		if exitAt then
			MovementService.teleport(player, exitAt)
		elseif at then
			MovementService.teleport(player, at + Vector3.new(0, 3, 0))
		end
		CritterService.setTeam(player, "Bandit")   -- everyone in The Hollow is a Bandit
		if intent == "KORespawn" and at then
			Status.protect(player, at.Position, Constants.IFRAMES, Constants.SPAWN_PROTECT_TIME)
		end
		return
	end
	if toPlace == "City" then
		local exitAt = destArrival(player, dest)   -- C10: land at the chosen exit
		local stop = Util.tagged("TrolleyStop")[1]
		local at = stop and Util.pivotOf(stop)
		if exitAt then
			MovementService.teleport(player, exitAt)
		elseif at then
			MovementService.teleport(player, at + Vector3.new(0, 3, 0))
		end
		if dest and Util.team(player) == "Bandit" then
			CritterService.setTeam(player, "Civilian")   -- C10 (AllInOne): Hollow Bandits arrive as townsfolk
		end
		if intent == "Ranger" then
			RoleService.requestOnArrival(player)
		end
		return
	end
	if intent == "KORespawn" then
		CombatService.respawnAt(player, "RespawnPoint", Vector3.zero)
		return
	end
	toLobby(player, "StudioNoTeleport")
end

-- AI bots never TeleportAsync: they travel on this map (AllInOne) or BotService fakes the trip (hook below).
TravelService.simulateArrival = simulateArrival
TravelService.botTravel = function(bot: Player, toPlace: Types.PlaceKind, intent: Types.TravelIntent)
	simulateArrival(bot, toPlace, intent)
end

local function teleportParty(party: { Player }, toPlace: Types.PlaceKind, intent: Types.TravelIntent, dest: string?)
	local humans: { Player } = {}
	for _, member in party do
		if Actor.isBot(member) then
			inFlight[member] = nil
			task.spawn(TravelService.botTravel, member, toPlace, intent)
		else
			table.insert(humans, member)
		end
	end
	party = humans
	if #party == 0 then
		return
	end
	local ready: { Player } = {}
	for _, player in party do
		if player.Parent and writeTicket(player, toPlace, intent, dest) then
			inFlight[player] = true
			table.insert(ready, player)
			notify(player, "Teleporting", nil, nil)
		elseif player.Parent then
			toLobby(player, "SaveFailed")
		end
	end
	if #ready == 0 then
		return
	end
	local placeId = placeIdFor(toPlace)
	if placeId == 0 or RunService:IsStudio() then
		for _, player in ready do
			local rec = if toPlace == "Hollow" then BatchService.ensure(player) else nil
			print(string.format("[TravelService] (Studio/unset place) would TeleportAsync(%s=%d, %s, intent=%s%s)",
				toPlace, placeId, player.Name, intent,
				if rec then (", batch %d map %d den %d"):format(rec.batch, rec.map, rec.slot) else ""))
			simulateArrival(player, toPlace, intent, dest)
		end
		return
	end
	-- Groups by access code: a VIP chain code for everyone, else (to The Hollow) each player's batch map server.
	local groups: { [string]: { Player } } = {}
	local vip = reservedCode(toPlace)
	for _, player in ready do
		local code = vip or (if toPlace == "Hollow" then BatchService.hollowCode(player) else nil) or ""
		groups[code] = groups[code] or {}
		table.insert(groups[code], player)
	end
	for code, group in groups do
		local options = Instance.new("TeleportOptions")
		if code ~= "" then
			options.ReservedServerAccessCode = code
		end
		options:SetTeleportData({ hint = intent })   -- loading-art hint only; never trusted
		local sent = false
		for attempt = 1, Constants.TELEPORT_RETRIES do
			local ok, err = pcall(function()
				TeleportService:TeleportAsync(placeId, group, options)
			end)
			if ok then
				sent = true
				break
			end
			warn(string.format("[TravelService] TeleportAsync attempt %d failed: %s", attempt, tostring(err)))
			for _, player in group do
				notify(player, "Retry", tostring(attempt))
			end
			task.wait(2)
		end
		if not sent then
			for _, player in group do
				toLobby(player, "TeleportFailed")
			end
		end
	end
end
TravelService.teleportParty = teleportParty

------------------------------------------------------------------ tunnel entry (City)
local function hasDen(player: Player): boolean
	local p = DataService.get(player)
	return p ~= nil and p.permanent.denUnlocked
end

local function enterTunnel(player: Player)
	local root = Util.getRoot(player)
	if not root then
		return
	end
	if not hasDen(player) then
		-- No den yet (tutorial not finished): the tunnel is closed; step back out, nothing is banked.
		Util.toast(player, "den_not_unlocked")
		MovementService.teleport(player, root.CFrame - root.CFrame.LookVector * 6)
		track[player] = nil
		return
	end
	lastTunnelAt[player] = Util.now()
	CritterService.setTraveling(player, true)   -- can't be hit, netted or KO'd from here
	inFlight[player] = true
	local summary = TravelService.bank(player)
	TravelService.sendRideHome(player, false)
	CritterService.setTeam(player, "Civilian")
	Util.effect("tunnel_banked", root.Position, player.UserId)
	notify(player, "Banked", nil, { banked = summary })
	-- Party = crewmates who tunnel within the slide window share one TeleportAsync.
	local crewId = Util.strAttr(player, "CrewId", "")
	local key = if crewId ~= "" then crewId else ("u" .. player.UserId)
	local batch = batches[key]
	if batch then
		table.insert(batch.players, player)
		return
	end
	local newBatch: Batch = { players = { player }, crewId = crewId }
	batches[key] = newBatch
	task.delay(Constants.TUNNEL_SLIDE, function()
		batches[key] = nil
		teleportParty(newBatch.players, "Hollow", "Critter")
	end)
end

local function tunnelTick()
	for _, player in DataService.loadedPlayers() do
		if inFlight[player] then
			continue
		end
		-- C10: walking into a Burrow Tunnel is parked for humans (Exit Points replace it); bots keep it.
		local legacy = if Actor.isBot(player) then ExitPoints.BotsUseLegacy else ExitPoints.LegacyBurrowTunnels
		if not legacy then
			track[player] = nil
			continue
		end
		local root = Util.getRoot(player)
		if not root then
			track[player] = nil
			continue
		end
		local pos = root.Position
		local prev = track[player]
		track[player] = pos
		if not prev or not Util.isCity(pos) then
			continue
		end
		local inside = Util.inTagged("BurrowTunnel", pos, 0.5) ~= nil
		if not inside or Util.inTagged("BurrowTunnel", prev, 0.5) ~= nil then
			continue
		end
		local state = Util.strAttr(player, "CritterState", "Free")
		if state == "Bubbled" or state == "KO" or state == "InPen" or state == "Traveling" then
			continue
		end
		if (pos - prev).Magnitude > MAX_TUNNEL_STEP then
			-- Teleported into the tunnel: loot spills at the last valid position, no banking.
			RemoteGuard.strike(player, "TunnelWithoutPath")
			if CritterService.carryingAnything(player) then
				PickupService.dropAll(player, prev)
			end
			MovementService.teleport(player, CFrame.new(prev + Vector3.new(0, 3, 0)))
			continue
		end
		enterTunnel(player)
	end
end

------------------------------------------------------------------ Trolley (Hollow)
local function padFor(player: Player, mode: string): Instance?
	local root = Util.getRoot(player)
	if not root then
		return nil
	end
	for _, pad in Util.tagged("TrolleyPad") do
		local cf = Util.pivotOf(pad)
		if cf and Util.strAttr(pad, "Mode", "Critter") == mode
			and (cf.Position - root.Position).Magnitude <= Constants.TROLLEY_PAD_RANGE + Constants.RANGE_SLACK then
			return pad
		end
	end
	return nil
end

local function nearPad(player: Player, pad: Instance, range: number): boolean
	local root = Util.getRoot(player)
	local cf = Util.pivotOf(pad)
	return root ~= nil and cf ~= nil and (cf.Position - root.Position).Magnitude <= range + Constants.RANGE_SLACK
end

local function handleTravel(player: Player, payload: Types.TravelPayload): any
	local root = Util.getRoot(player)
	if not root or inFlight[player] or boardings[player] then
		return RemoteGuard.fail("WrongState")
	end
	local route = payload.route
	if route == "TunnelRetry" or route == "BackToTown" then
		if PlaceRole.kind ~= "City" or not Util.inTagged("TunnelLobby", root.Position, 2) then
			return RemoteGuard.fail("TooFar")
		end
		if route == "BackToTown" then
			CombatService.respawnAt(player, "RespawnPoint", root.Position)   -- empty-handed; the haul is banked
			return RemoteGuard.ok({ boardingEndsAt = 0 })
		end
		CritterService.setTraveling(player, true)
		task.spawn(teleportParty, { player }, "Hollow", "Critter")
		return RemoteGuard.ok({ boardingEndsAt = 0 })
	end
	if not Util.isHollow(root.Position) then
		return RemoteGuard.fail("WrongState")
	end
	-- C10: the Trolley is parked for humans (Exit Points replace it); bots keep it.
	local legacy = if Actor.isBot(player) then ExitPoints.BotsUseLegacy else ExitPoints.LegacyTrolley
	if not legacy then
		return RemoteGuard.fail("Locked")
	end
	if Util.numAttr(player, "RaidingPlot", 0) ~= 0 or CritterService.carryingAnything(player) then
		return RemoteGuard.fail("WrongState")   -- not while raiding
	end
	local mode = if route == "RangerTrolley" then "Ranger" else "Critter"
	local pad = padFor(player, mode)
	if not pad then
		return RemoteGuard.fail("TooFar")
	end
	local endsAt = Util.now() + Constants.BOARDING
	local boarding: Boarding = {
		leader = player, party = { player }, pad = pad,
		intent = if mode == "Ranger" then "Ranger" else "Critter", endsAt = endsAt,
	}
	boardings[player] = boarding
	notify(player, "Boarding", nil, { boardingEndsAt = endsAt })
	for _, mate in Util.crewmates(player) do
		if nearPad(mate, pad, Constants.TRAVEL_INVITE_RANGE) and not inFlight[mate] then
			local id = HttpService:GenerateGUID(false)
			local inv: Invite = { id = id, from = player, to = mate, pad = pad, expiresAt = Util.now() + Constants.TRAVEL_INVITE_TIME }
			invites[id] = inv
			local msg: Types.TravelInvitePayload = { inviteId = id, fromUserId = player.UserId, expiresAt = inv.expiresAt }
			Util.fireClient(Remotes.event("NotifyTravelInvite"), mate, msg)
		end
	end
	task.delay(Constants.BOARDING, function()
		boardings[player] = nil
		local party: { Player } = {}
		for _, member in boarding.party do
			if member.Parent and nearPad(member, pad, Constants.TRAVEL_INVITE_RANGE) and not inFlight[member] then
				CritterService.setTraveling(member, true)
				table.insert(party, member)
			end
		end
		if #party > 0 then
			teleportParty(party, "City", boarding.intent)
		end
	end)
	return RemoteGuard.ok({ boardingEndsAt = endsAt })
end

------------------------------------------------------------------ C10 exit points (both places)
local BLOCKED_STATES = { KO = true, InPen = true, Bubbled = true, Traveling = true, Hidden = true }

local function exitAt(pos: Vector3): Instance?
	for _, inst in Util.tagged("ExitPoint") do
		if inst:IsDescendantOf(workspace) then
			local cf = Util.pivotOf(inst)
			if cf then
				local d = pos - cf.Position
				local r = exitRadius(inst)
				if math.abs(d.Y) <= ExitPoints.MaxHeight and d.X * d.X + d.Z * d.Z <= r * r then
					return inst
				end
			end
		end
	end
	return nil
end

local function carryingHeistLoot(player: Player): boolean
	for _, e in PickupService.carriedEntries(player) do
		if Heists.isLoot(e.item.itemId) then
			return true
		end
	end
	return false
end

-- (enabled, player-facing reason, error code). Shared by the picker options and the request check.
local function destState(player: Player, exitInst: Instance, d: ExitPoints.Destination): (boolean, string?, Types.ErrorCode?)
	local p = DataService.get(player)
	local root = Util.getRoot(player)
	if not p or not root then
		return false, "Not right now", "WrongState"
	end
	if d.exitId and d.exitId == Util.strAttr(exitInst, "ExitId", "") then
		return false, "You are here", "NotEligible"
	end
	if BLOCKED_STATES[Util.strAttr(player, "CritterState", "Free")] then
		return false, "Not right now", "WrongState"
	end
	if Status.inCombat(player) then
		return false, "Not during a scuffle!", "WrongState"
	end
	local team = Util.team(player)
	local fromCity = Util.isCity(root.Position)
	if d.place == "Hollow" then
		-- Rangers may leave: the hop ends their shift (Config/RangerShift; the picker warns, handleExitTravel ends it).
		if d.id == "Den" and not p.permanent.denUnlocked then
			return false, "Sell one haul to unlock", "Locked"
		end
	end
	if fromCity then
		if d.place == "Hollow" then
			if ExitPoints.BlockHeistLootExit and carryingHeistLoot(player) then
				return false, "Sell heist loot at a Sell Station first", "Carrying"
			end
		elseif team == "Bandit" and CritterService.carryingAnything(player) then
			return false, "Empty paws only: sell or bank first", "Carrying"
		elseif team == "Bandit" and p.carry.pocketCrumbs > 0 then
			return false, "Bank your Crumbs at home first", "Carrying"
		end
		if d.intent == "Ranger" and team == "Bandit" then
			return false, "Bandits can't go to the Ranger Station", "WrongTeam"
		end
	else
		if Util.numAttr(player, "RaidingPlot", 0) ~= 0 or CritterService.carryingAnything(player) then
			return false, "Put your loot down first", "Carrying"
		end
	end
	return true, nil, nil
end

local function exitOptions(player: Player, inst: Instance): { ExitPoints.ExitOption }
	local out: { ExitPoints.ExitOption } = {}
	for _, id in ExitPoints.parseList(Util.strAttr(inst, "Destinations", "")) do
		local d = ExitPoints.Destinations[id]
		local enabled, reason = destState(player, inst, d)
		if reason ~= "You are here" then
			table.insert(out, { id = d.id, label = d.label, sub = d.sub, enabled = enabled, reason = reason,
				warn = if enabled and Util.team(player) == "Ranger" then RangerShift.ExitWarning else nil })
		end
	end
	return out
end

local function optionsSig(options: { ExitPoints.ExitOption }): string
	local parts: { string } = {}
	for _, o in options do
		table.insert(parts, o.id .. (if o.enabled then "+" else "-" .. (o.reason or "")) .. (if o.warn then "!" else ""))
	end
	return table.concat(parts, "|")
end

local function leaveExit(player: Player)
	local cur = insideExit[player]
	insideExit[player] = nil
	if cur then
		local msg: ExitPoints.ExitNotify = { phase = "Leave", exitId = cur.id }
		Util.fireClient(Remotes.event("NotifyExitPoint"), player, msg)
	end
end

local function exitTick()
	for _, player in DataService.loadedPlayers() do
		if Actor.isBot(player) then
			continue   -- bots never open a picker (they use the legacy routes, ExitPoints.BotsUseLegacy)
		end
		local root = Util.getRoot(player)
		if not ExitPoints.Enabled or not root or inFlight[player] then
			if insideExit[player] then
				leaveExit(player)
			end
			exitTrack[player] = nil
			continue
		end
		local pos = root.Position
		local prev = exitTrack[player]
		exitTrack[player] = pos
		local inst = exitAt(pos)
		local cur = insideExit[player]
		if cur and cur.inst ~= inst then
			leaveExit(player)
			cur = nil
		end
		if not inst then
			exitSuppressed[player] = nil
			continue
		end
		if exitSuppressed[player] == inst then
			continue
		end
		if not cur and (prev == nil or (pos - prev).Magnitude > MAX_TUNNEL_STEP) then
			exitSuppressed[player] = inst   -- arrived by teleport / respawn: walk out and back in to travel
			continue
		end
		local options = exitOptions(player, inst)
		local sig = optionsSig(options)
		if not cur or cur.sig ~= sig then
			local id = Util.strAttr(inst, "ExitId", inst.Name)
			insideExit[player] = { inst = inst, id = id, sig = sig }
			local msg: ExitPoints.ExitNotify = {
				phase = "Enter", exitId = id, title = Util.strAttr(inst, "DisplayName", "Exit"), options = options,
			}
			Util.fireClient(Remotes.event("NotifyExitPoint"), player, msg)
		end
	end
end

local function exitTravel(player: Player, root: BasePart, d: ExitPoints.Destination): any
	lastHop[player] = Util.now()
	local fromCity = Util.isCity(root.Position)
	local samePlace = (d.place == "City") == fromCity
	if samePlace then
		local cf = destArrival(player, d.id)
		if not cf then
			return RemoteGuard.fail("Unavailable")
		end
		leaveExit(player)
		Util.effect("role_swap", root.Position, player.UserId)   -- poof (VfxController id)
		MovementService.teleport(player, cf)
		exitSuppressed[player] = nil
		exitTrack[player] = nil
		TelemetryService.log("ExitHop", { userId = player.UserId, dest = d.id })
		return RemoteGuard.ok({ dest = d.id })
	end
	leaveExit(player)
	CritterService.setTraveling(player, true)   -- can't be hit, netted or KO'd from here
	inFlight[player] = true
	if not fromCity then
		-- The Hollow -> Crumbton (Ranger Station = Ranger intent, like the old Ranger trolley).
		task.spawn(teleportParty, { player }, "City", d.intent, d.id)
		return RemoteGuard.ok({ dest = d.id })
	end
	-- Crumbton -> The Hollow: bank exactly like the old Burrow Tunnels, then one TeleportAsync per crew batch.
	lastTunnelAt[player] = Util.now()
	local summary = if ExitPoints.BankOnLeaveCity then TravelService.bank(player) else nil
	TravelService.sendRideHome(player, false)
	CritterService.setTeam(player, "Civilian")
	Util.effect("tunnel_banked", root.Position, player.UserId)
	notify(player, "Banked", nil, if summary then { banked = summary } else nil)
	local crewId = Util.strAttr(player, "CrewId", "")
	local key = (if crewId ~= "" then crewId else ("u" .. player.UserId)) .. "|" .. d.id
	local batch = batches[key]
	if batch then
		table.insert(batch.players, player)
		return RemoteGuard.ok({ dest = d.id })
	end
	local newBatch: Batch = { players = { player }, crewId = crewId }
	batches[key] = newBatch
	task.delay(Constants.TUNNEL_SLIDE, function()
		batches[key] = nil
		teleportParty(newBatch.players, "Hollow", "Critter", d.id)
	end)
	return RemoteGuard.ok({ dest = d.id })
end

local function handleExitTravel(player: Player, req: ExitPoints.ExitTravelRequest): any
	if not ExitPoints.Enabled then
		return RemoteGuard.fail("Locked")
	end
	local root = Util.getRoot(player)
	local cur = insideExit[player]
	if not root or not cur or cur.id ~= req.exitId or not cur.inst:IsDescendantOf(workspace) then
		return RemoteGuard.fail("TooFar")
	end
	if exitAt(root.Position) ~= cur.inst then
		return RemoteGuard.fail("TooFar")
	end
	if inFlight[player] or boardings[player] then
		return RemoteGuard.fail("WrongState")
	end
	if Util.now() - (lastHop[player] or -math.huge) < ExitPoints.HopCooldown then
		return RemoteGuard.fail("OnCooldown")
	end
	if not table.find(ExitPoints.parseList(Util.strAttr(cur.inst, "Destinations", "")), req.dest) then
		return RemoteGuard.fail("BadPayload")
	end
	local d = ExitPoints.Destinations[req.dest]
	local enabled, _, code = destState(player, cur.inst, d)
	if not enabled then
		return RemoteGuard.fail(code or "WrongState")
	end
	if Util.team(player) == "Ranger" then
		RoleService.endShift(player, "Exit")   -- owner rule: an exit hop gives up the Ranger shift (picker warned first)
	end
	return exitTravel(player, root, d)
end

------------------------------------------------------------------ Bandit KO respawn
function TravelService.koRespawn(player: Player, pos: Vector3)
	CritterService.setTeam(player, "Civilian")
	TravelService.sendRideHome(player, true)
	if PlaceRole.kind ~= "City" or not hasDen(player) then
		CombatService.respawnAt(player, "RespawnPoint", pos)
		return
	end
	CritterService.setTraveling(player, true)
	task.spawn(teleportParty, { player }, "Hollow", "KORespawn")
end

------------------------------------------------------------------ arrival
local function applyArrival(player: Player, ticket: Types.TravelTicket)
	task.spawn(function()
		local t0 = os.clock()
		while player.Parent and not Util.getRoot(player) and os.clock() - t0 < 15 do
			task.wait(0.2)
		end
		task.wait(0.2)   -- DenService assigns the plot on ProfileLoaded
		if not player.Parent then
			return
		end
		if PlaceRole.kind == "City" then
			local exitAt = destArrival(player, ticket.dest)   -- C10: land at the chosen exit
			local stops = Util.tagged("TrolleyStop")
			local stop = if #stops > 0 then stops[math.random(1, #stops)] else nil
			local cf = stop and Util.pivotOf(stop)
			if exitAt then
				MovementService.teleport(player, exitAt)
			elseif cf then
				MovementService.teleport(player, cf + Vector3.new(0, 3, 0))
			end
			if ticket.intent == "Ranger" then
				RoleService.requestOnArrival(player)
			end
		elseif PlaceRole.kind == "Hollow" then
			if not hasDen(player) then
				teleportParty({ player }, "City", "Critter")   -- no den yet: back to Crumbton
				return
			end
			CritterService.setTeam(player, "Bandit")
			local cf = CombatService.denDoorCFrame(player)
			local exitAt = if ticket.dest and ticket.dest ~= "Den" then destArrival(player, ticket.dest) else nil   -- C10
			if exitAt then
				MovementService.teleport(player, exitAt)
			elseif cf then
				MovementService.teleport(player, cf)
			end
			if ticket.intent == "KORespawn" and cf then
				Status.protect(player, cf.Position, Constants.IFRAMES, 0)
			end
		end
	end)
end

------------------------------------------------------------------ lifecycle
function TravelService.init()
	CombatService.banditRespawn = TravelService.koRespawn
	PickupService.shutdownBank = function(player: Player)
		TravelService.bank(player)   -- shutdown banks 100 %; DataService's release save follows
	end

	-- Apply meta.travel (never TeleportData): matching place, < 120 s old; always cleared.
	DataService.addLoadStep(60, "TravelTicket", function(player: Player, p: Types.PlayerProfile)
		local t = p.meta.travel
		p.meta.travel = nil
		if t and t.toPlace == PlaceRole.kind and SeasonClock.unixNow() - t.at < Constants.TRAVEL_TICKET_TTL then
			arrivals[player] = t
		end
	end)
	-- Feedback #3 first-join route (Config/Batches.FirstJoinRoute Den -> MapHub -> City): a brand-new player who
	-- joins Crumbton (the start place) gets their den unlocked and goes to it, on their batch's Hollow map server.
	local firstJoin: { [Player]: boolean } = {}
	DataService.addLoadStep(55, "FirstJoinDen", function(player: Player, p: Types.PlayerProfile)
		if PlaceRole.kind ~= "City" or not Batches.Enabled or not Batches.RouteNewPlayersToDen or Actor.isBot(player) then
			return
		end
		local perm = p.permanent
		if arrivals[player] or perm.denUnlocked or perm.firstHaulPaid or perm.cityVisits > 1 then
			return
		end
		perm.denUnlocked = true
		perm.cityVisits = math.max(0, perm.cityVisits - 1)   -- this bounce is not one of the 3 Newbie Glow visits
		firstJoin[player] = true
	end)
	DataService.ProfileLoaded.connect(function(player: Player)
		local t = arrivals[player]
		arrivals[player] = nil
		if t then
			applyArrival(player, t)
		end
		if firstJoin[player] then
			firstJoin[player] = nil
			TelemetryService.log("FirstJoinToDen", { userId = player.UserId })
			task.delay(1, function()
				if player.Parent then
					teleportParty({ player }, "Hollow", "Critter", "Den")
				end
			end)
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		firstJoin[player] = nil
	end)

	RemoteGuard.onInvoke("RequestTravel", function(v: any): Types.TravelPayload?
		if type(v) ~= "table" then
			return nil
		end
		local route = RemoteGuard.V.enum(v.route, { "Trolley", "RangerTrolley", "TunnelRetry", "BackToTown" })
		if not route then
			return nil
		end
		return { route = route :: any }
	end, handleTravel)

	RemoteGuard.onEvent("RequestTravelRespond", function(v: any): Types.TravelRespondPayload?
		if type(v) ~= "table" then
			return nil
		end
		local id = RemoteGuard.V.str(v.inviteId)
		local accept = RemoteGuard.V.bool(v.accept)
		if not id or accept == nil then
			return nil
		end
		return { inviteId = id, accept = accept }
	end, function(player: Player, payload: Types.TravelRespondPayload)
		local inv = invites[payload.inviteId]
		invites[payload.inviteId] = nil
		if not inv or inv.to ~= player or Util.now() > inv.expiresAt or not payload.accept then
			return
		end
		local boarding = boardings[inv.from]
		if boarding and Util.sameCrew(player, inv.from) and nearPad(player, inv.pad, Constants.TRAVEL_INVITE_RANGE) then
			table.insert(boarding.party, player)
			notify(player, "Boarding", nil, { boardingEndsAt = boarding.endsAt })
		end
	end)

	-- C10: {exitId, dest}. The server already knows which exit the player stands in; both are re-checked.
	RemoteGuard.onInvoke("RequestExitTravel", function(v: any): ExitPoints.ExitTravelRequest?
		if type(v) ~= "table" then
			return nil
		end
		local exitId = RemoteGuard.V.str(v.exitId, 40)
		local dest = RemoteGuard.V.str(v.dest, 40)
		if not exitId or not dest or not ExitPoints.Destinations[dest] then
			return nil
		end
		return { exitId = exitId, dest = dest }
	end, handleExitTravel)

	TeleportService.TeleportInitFailed:Connect(function(player: Player, result: Enum.TeleportResult, message: string)
		if inFlight[player] then
			warn(string.format("[TravelService] TeleportInitFailed for %d: %s %s", player.UserId, tostring(result), message))
			toLobby(player, "TeleportFailed")
		end
	end)

	Players.PlayerRemoving:Connect(function(player: Player)
		track[player] = nil
		inFlight[player] = nil
		lastTunnelAt[player] = nil
		boardings[player] = nil
		arrivals[player] = nil
		insideExit[player] = nil
		exitSuppressed[player] = nil
		exitTrack[player] = nil
		lastHop[player] = nil
	end)
end

function TravelService.start()
	if PlaceRole.kind ~= "City" and PlaceRole.kind ~= "Hollow" then
		return
	end
	local city = PlaceRole.kind == "City"
	task.spawn(function()
		while true do
			task.wait(0.2)
			if city then
				tunnelTick()   -- legacy Burrow Tunnels (bots only unless ExitPoints.LegacyBurrowTunnels)
			end
			exitTick()         -- C10 exit points, both places
		end
	end)
end

return TravelService
