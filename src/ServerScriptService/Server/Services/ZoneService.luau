--!strict
-- ZoneService (SPEC §3.3): deterministic Open 3:30 / Closing 0:30 / Restocking 1:00 cycle per zone
-- (offsets from Config/Zones), drives HeistZone attributes + ZoneStateChanged, rotates Squeak Alarms each restock,
-- and reports Squeak Pad trips (v2: Bandits moving faster than TIPTOE_SPEED; Tiptoe passes). Zones run from config
-- even if the HeistZone model hasn't been built yet.
-- TODO(v2): Night-Light sweep (NIGHTLIGHT_TRIP), zone Alert state (AlertUntil), pantry doors + NibbleService.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Remotes = require(Shared.Remotes)
local Zones = require(Shared.Config.Zones)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)

type ZoneRt = { id: string, def: Types.ZoneDef, state: Types.ZoneState?, nextAt: number }
export type ZoneEvent = { zoneId: string, state: Types.ZoneState }
export type AlarmEvent = { player: Player, position: Vector3, zoneId: string }

local OPEN = Constants.ZONE_OPEN
local CLOSING = Constants.ZONE_CLOSING
local PERIOD = Constants.ZONE_OPEN + Constants.ZONE_CLOSING + Constants.ZONE_RESTOCK
local ALARM_TRIP_COOLDOWN = 10

local ZoneService = {}

local zones: { [string]: ZoneRt } = {}
local activeAlarms: { [string]: { BasePart } } = {}
local alarmCooldown: { [Player]: { [BasePart]: number } } = {}

local StateChanged: Util.Signal<ZoneEvent> = Util.signal()
local AlarmTripped: Util.Signal<AlarmEvent> = Util.signal()
ZoneService.StateChanged = StateChanged
ZoneService.AlarmTripped = AlarmTripped

-- Pure: state of a zone at server time t and when it ends.
function ZoneService.stateAt(zoneId: string, t: number): (Types.ZoneState, number)
	local def = Zones[zoneId]
	local offset = if def then def.cycleOffset else 0
	local tt = (t - offset) % PERIOD
	local cycleStart = t - tt
	if tt < OPEN then
		return "Open", cycleStart + OPEN
	elseif tt < OPEN + CLOSING then
		return "Closing", cycleStart + OPEN + CLOSING
	end
	return "Restocking", cycleStart + PERIOD
end

function ZoneService.getState(zoneId: string): Types.ZoneState
	local z = zones[zoneId]
	if z and z.state then
		return z.state
	end
	local state = ZoneService.stateAt(zoneId, Util.now())
	return state
end

function ZoneService.modelFor(zoneId: string): Instance?
	for _, inst in Util.tagged("HeistZone") do
		if Util.strAttr(inst, "ZoneId", "") == zoneId then
			return inst
		end
	end
	return nil
end

-- ZoneId of the HeistZone volume containing pos, or nil.
function ZoneService.zoneAt(pos: Vector3): string?
	for _, inst in Util.tagged("HeistZone") do
		local id = Util.strAttr(inst, "ZoneId", "")
		if id ~= "" and Util.contains(inst, pos) then
			return id
		end
	end
	return nil
end

function ZoneService.spawnsFor(zoneId: string): { BasePart }
	local list: { BasePart } = {}
	for _, inst in Util.tagged("SnackSpawn") do
		if inst:IsA("BasePart") and Util.strAttr(inst, "ZoneId", "") == zoneId then
			table.insert(list, inst :: BasePart)
		end
	end
	return list
end

local function payloadFor(z: ZoneRt): Types.ZoneStatePayload
	return { zoneId = z.id, state = z.state or "Open", nextStateAt = z.nextAt }
end

local function writeModel(z: ZoneRt)
	local model = ZoneService.modelFor(z.id)
	if not model then
		return
	end
	Util.setAttr(model, "State", z.state)
	Util.setAttr(model, "NextStateAt", z.nextAt)
	Util.setAttr(model, "Tier", z.def.tier)
	Util.setAttr(model, "UnlockDenLevel", z.def.unlockDenLevel)
	Util.setAttr(model, "DisplayName", z.def.displayName)
end

local function rotateAlarms(zoneId: string)
	local def = Zones[zoneId]
	local slots: { BasePart } = {}
	for _, inst in Util.tagged("AlarmSlot") do
		if inst:IsA("BasePart") and Util.strAttr(inst, "ZoneId", "") == zoneId then
			table.insert(slots, inst :: BasePart)
		end
	end
	Util.shuffle(slots)
	local active: { BasePart } = {}
	for i, slot in slots do
		local on = def ~= nil and i <= def.alarmCount
		slot:SetAttribute("Active", on)
		if on then
			table.insert(active, slot)
		end
	end
	activeAlarms[zoneId] = active
end

local function tick()
	local now = Util.now()
	for _, z in zones do
		local state, nextAt = ZoneService.stateAt(z.id, now)
		if state ~= z.state then
			z.state = state
			z.nextAt = nextAt
			writeModel(z)
			if state == "Restocking" then
				rotateAlarms(z.id)
			end
			Remotes.event("ZoneStateChanged"):FireAllClients(payloadFor(z))
			StateChanged.fire({ zoneId = z.id, state = state })
		end
	end
end

local function checkAlarms()
	local now = Util.now()
	for _, player in Actor.all() do
		if Util.strAttr(player, "Team", "Civilian") ~= "Bandit" or Util.strAttr(player, "CritterState", "") ~= "Free" then
			continue
		end
		local root = Util.getRoot(player)
		if not root then
			continue
		end
		local v = root.AssemblyLinearVelocity
		if Vector3.new(v.X, 0, v.Z).Magnitude <= Constants.TIPTOE_SPEED + 0.5 then
			continue   -- Tiptoe passes
		end
		for zoneId, slots in activeAlarms do
			for _, slot in slots do
				if (slot.Position - root.Position).Magnitude <= Constants.ALARM_TRIP_RANGE then
					local cds = alarmCooldown[player]
					if not cds then
						cds = {}
						alarmCooldown[player] = cds
					end
					local c = cds :: { [BasePart]: number }
					if (c[slot] or 0) <= now then
						c[slot] = now + ALARM_TRIP_COOLDOWN
						Util.effect("alarm_squeak", slot.Position, player.UserId)
						AlarmTripped.fire({ player = player, position = root.Position, zoneId = zoneId })
					end
				end
			end
		end
	end
end

function ZoneService.init()
	for id, def in Zones do
		zones[id] = { id = id, def = def, state = nil, nextAt = 0 }
	end
	-- Late joiners: zones stream Atomic and may not be loaded, so send every zone's state.
	DataService.ProfileLoaded.connect(function(player: Player)
		local ev = Remotes.event("ZoneStateChanged")
		for _, z in zones do
			if z.state then
				Util.fireClient(ev, player, payloadFor(z))
			end
		end
	end)
	-- Newly streamed/added zone models get their attributes immediately.
	game:GetService("CollectionService"):GetInstanceAddedSignal("HeistZone"):Connect(function()
		for _, z in zones do
			if z.state then
				writeModel(z)
			end
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		alarmCooldown[player] = nil
	end)
end

function ZoneService.start()
	for id in zones do
		rotateAlarms(id)
	end
	tick()
	task.spawn(function()
		while true do
			task.wait(1)
			tick()
		end
	end)
	task.spawn(function()
		while true do
			task.wait(0.25)
			checkAlarms()
		end
	end)
end

return ZoneService
