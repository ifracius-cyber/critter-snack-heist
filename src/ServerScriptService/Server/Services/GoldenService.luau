--!strict
-- GoldenService (SPEC §3.3): 5-min server tick, 25% chance, 15-min pity, 10 s warning, lifecycle broadcasts.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Remotes = require(Shared.Remotes)
local Snacks = require(Shared.Config.Snacks)
local Util = require(script.Parent.Parent.Util)
local ZoneService = require(script.Parent.ZoneService)
local PickupService = require(script.Parent.PickupService)

type Pending = { zoneId: string, part: BasePart, def: Types.SnackDef }

local GoldenService = {}

local nextTick = 0
local lastGoldenAt = 0
local decided = false
local pending: Pending? = nil
local goldenZone: { [string]: string } = {}   -- uid -> zoneId for live Golden snacks

local function broadcast(phase: string, zoneId: string, position: Vector3, at: number, byUserId: number)
	local payload: Types.GoldenPayload = {
		phase = phase :: any, zoneId = zoneId, position = position, at = at, byUserId = byUserId,
	}
	Remotes.event("NotifyGoldenSnack"):FireAllClients(payload)
end

local function goldenDefFor(zoneId: string): Types.SnackDef?
	local inZone: { Types.SnackDef } = {}
	local any: { Types.SnackDef } = {}
	for _, def in Snacks do
		if def.isGoldenOnly then
			table.insert(any, def)
			if table.find(def.zoneIds, zoneId) then
				table.insert(inZone, def)
			end
		end
	end
	local pool = if #inZone > 0 then inZone else any
	if #pool == 0 then
		return nil
	end
	return pool[math.random(1, #pool)]
end

-- A SnackSpawn with AllowGolden=true in a zone that will be Open at time t.
local function chooseSpawn(t: number): Pending?
	local options: { BasePart } = {}
	for _, inst in Util.tagged("SnackSpawn") do
		if inst:IsA("BasePart") and Util.boolAttr(inst, "AllowGolden", false) then
			local zoneId = Util.strAttr(inst, "ZoneId", "")
			local state = ZoneService.stateAt(zoneId, t)
			if zoneId ~= "" and state == "Open" then
				table.insert(options, inst :: BasePart)
			end
		end
	end
	if #options == 0 then
		return nil
	end
	local part = options[math.random(1, #options)]
	local zoneId = Util.strAttr(part, "ZoneId", "")
	local def = goldenDefFor(zoneId)
	if not def then
		return nil
	end
	return { zoneId = zoneId, part = part, def = def }
end

local function tick()
	local now = Util.now()
	if not decided and now >= nextTick - Constants.GOLDEN_WARNING then
		decided = true
		local pity = nextTick - lastGoldenAt >= Constants.GOLDEN_PITY
		if pity or math.random() < Constants.GOLDEN_CHANCE then
			pending = chooseSpawn(nextTick)
			local pend = pending
			if pend then
				broadcast("Warning", pend.zoneId, pend.part.Position, nextTick, 0)
			end
		end
	end
	if now >= nextTick then
		local pend = pending
		if pend then
			local cf = pend.part.CFrame * CFrame.new(0, pend.part.Size.Y / 2 + 1, 0)
			local uid = PickupService.spawnSnack(pend.def, cf, { zoneId = pend.zoneId, isGolden = true })
			goldenZone[uid] = pend.zoneId
			lastGoldenAt = now
			broadcast("Spawned", pend.zoneId, cf.Position, now, 0)
		end
		pending = nil
		decided = false
		nextTick += Constants.GOLDEN_TICK
		Util.serverState():SetAttribute("NextGoldenTickAt", nextTick)
	end
end

function GoldenService.init()
	PickupService.Grabbed.connect(function(ev: PickupService.PickupEvent)
		if ev.item.isGolden then
			broadcast("Grabbed", ev.zoneId, ev.position, Util.now(), if ev.player then ev.player.UserId else 0)
		end
	end)
	PickupService.Delivered.connect(function(ev: PickupService.PickupEvent)
		if ev.item.isGolden then
			goldenZone[ev.item.uid] = nil
			broadcast("Delivered", ev.zoneId, ev.position, Util.now(), if ev.player then ev.player.UserId else 0)
		end
	end)
	PickupService.Removed.connect(function(ev: PickupService.PickupEvent)
		if ev.item.isGolden then
			local zoneId = goldenZone[ev.item.uid] or ev.zoneId
			goldenZone[ev.item.uid] = nil
			local phase = if ev.reason == "Returned" or ev.reason == "Arrest" then "Returned" else "Expired"
			broadcast(phase, zoneId, ev.position, Util.now(), if ev.player then ev.player.UserId else 0)
		end
	end)
end

function GoldenService.start()
	local now = Util.now()
	lastGoldenAt = now
	nextTick = now + Constants.GOLDEN_TICK
	Util.serverState():SetAttribute("NextGoldenTickAt", nextTick)
	task.spawn(function()
		while true do
			task.wait(0.5)
			tick()
		end
	end)
end

return GoldenService
