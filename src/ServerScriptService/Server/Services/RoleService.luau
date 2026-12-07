--!strict
-- RoleService (SPEC v0.4 §2.2–2.3): Ranger cap max(1, floor(0.3 x players)), FIFO queue, swap only at RangerHQ
-- (City), only as a Civilian carrying nothing, 3 s outfit delay, 60 s cooldown. Writes Team = Ranger / Civilian
-- (and Role for v1 code). Ranger-intent Trolley arrivals use requestOnArrival.
-- Ranger shifts (owner 2026-12-06, Config/RangerShift): a shift is timed (RangerShiftEndsAt), ends at the time or on
-- an exit hop (endShift, called by TravelService), then RangerReEnlistAt blocks re-enlisting for a while. Bots too.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local MovementService = require(script.Parent.MovementService)
local CritterService = require(script.Parent.CritterService)
local RangerShift = require(Shared.Config.RangerShift)
local CameraCfg = require(Shared.Config.Camera)

local RoleService = {}

local RoleChanged: Util.Signal<Player> = Util.signal()
RoleService.RoleChanged = RoleChanged

local queue: { Player } = {}
local lastSwap: { [Player]: number } = {}
local swapping: { [Player]: Types.Role } = {}
local warned: { [Player]: boolean } = {}

local function reEnlistBlocked(player: Player): boolean
	return Util.now() < Util.numAttr(player, "RangerReEnlistAt", 0)
end

local Actor = require(script.Parent.Parent.Actor)
local fail = RemoteGuard.fail
local okResult = RemoteGuard.ok

local function rangerCap(): number
	return math.max(1, math.floor(Constants.RANGER_CAP_FRACTION * #Actor.all()))   -- bots count (30 % cap)
end

local function rangerCount(): number
	local n = 0
	for _, player in Actor.all() do
		if Util.strAttr(player, "Role", "") == "Ranger" or swapping[player] == "Ranger" then
			n += 1
		end
	end
	return n
end

local function publish()
	local state = Util.serverState()
	state:SetAttribute("RangerCount", rangerCount())
	state:SetAttribute("RangerCap", rangerCap())
	for i, player in queue do
		Util.setAttr(player, "RangerQueuePos", i)
	end
	for _, station in Util.tagged("RangerHQ") do
		Util.setAttr(station, "QueueLength", #queue)
	end
end

local function removeFromQueue(player: Player)
	local i = table.find(queue, player)
	if i then
		table.remove(queue, i)
		Util.setAttr(player, "RangerQueuePos", 0)
	end
end

local function canSwapNow(player: Player): boolean
	local team = Util.team(player)
	local state = Util.strAttr(player, "CritterState", "Free")
	return team ~= "Bandit" and not CritterService.carryingAnything(player)
		and state ~= "KO" and state ~= "InPen" and state ~= "Traveling"
end

local function setRole(player: Player, role: Types.Role)
	if role == "Ranger" then
		CritterService.unhide(player)
	end
	CritterService.setTeam(player, if role == "Ranger" then "Ranger" else "Civilian")
	lastSwap[player] = Util.now()
	warned[player] = nil
	if role == "Ranger" then
		Util.setAttr(player, "RangerShiftEndsAt", Util.now() + RangerShift.ShiftSeconds)
	elseif Util.numAttr(player, "RangerShiftEndsAt", 0) > 0 then
		-- leaving the Ranger role any way (time, exit, swap at the station) starts the re-enlist cooldown
		Util.setAttr(player, "RangerShiftEndsAt", 0)
		Util.setAttr(player, "RangerReEnlistAt", Util.now() + RangerShift.ReEnlistCooldown)
	end
	CritterService.refresh(player)
	MovementService.refresh(player)
	RoleChanged.fire(player)
end

local processQueue: () -> ()

local function beginSwap(player: Player, role: Types.Role)
	swapping[player] = role
	local root = Util.getRoot(player)
	if root then
		Util.effect("role_swap", root.Position, player.UserId)
	end
	task.delay(Constants.ROLE_SWAP_ANIM, function()
		swapping[player] = nil
		if player.Parent and DataService.isLoaded(player) and canSwapNow(player) then
			setRole(player, role)
		end
		processQueue()
		publish()
	end)
	publish()
end

processQueue = function()
	local i = 1
	while i <= #queue and rangerCount() < rangerCap() do
		local player = queue[i]
		if player.Parent and Util.strAttr(player, "Role", "") == "Critter" and canSwapNow(player)
			and not reEnlistBlocked(player) then
			table.remove(queue, i)
			Util.setAttr(player, "RangerQueuePos", 0)
			beginSwap(player, "Ranger")
		else
			i += 1 -- keep their place until they are free
		end
	end
	publish()
end

local function handleSwap(player: Player, payload: Types.RoleSwapPayload): any
	local current = Util.strAttr(player, "Role", "Critter")
	local to = payload.to
	local root = Util.getRoot(player)
	if not root or not Util.isCity(root.Position) then
		return fail("WrongState")
	end
	if swapping[player] then
		return fail("WrongState")
	end
	if not Util.playerNearTagged(player, "RangerHQ", Constants.STATION_RANGE) then
		return fail("TooFar")
	end
	if to == current then
		if to == "Critter" and table.find(queue, player) then
			removeFromQueue(player) -- leaving the queue
			publish()
			local r: Types.RoleSwapResult = { role = "Critter", queuePosition = 0 }
			return okResult(r)
		end
		return fail("WrongState")
	end
	if not canSwapNow(player) then
		return fail("WrongState")
	end
	if Util.now() < (lastSwap[player] or -math.huge) + Constants.ROLE_SWAP_COOLDOWN then
		return fail("OnCooldown")
	end
	if to == "Ranger" then
		if reEnlistBlocked(player) then
			Util.toast(player, "RangerReEnlist", { seconds = math.ceil(Util.numAttr(player, "RangerReEnlistAt", 0) - Util.now()) })
			return fail("OnCooldown")
		end
		local pos = table.find(queue, player)
		if pos then
			local r: Types.RoleSwapResult = { role = "Critter", queuePosition = pos }
			return okResult(r)
		end
		if rangerCount() >= rangerCap() or #queue > 0 then
			table.insert(queue, player)
			publish()
			local r: Types.RoleSwapResult = { role = "Critter", queuePosition = #queue }
			return okResult(r)
		end
	end
	beginSwap(player, to)
	local r: Types.RoleSwapResult = { role = to, queuePosition = 0 }
	return okResult(r)
end

-- Trolley arrival with Ranger intent (TravelService): Ranger now if the cap allows, else Civilian + queue.
function RoleService.requestOnArrival(player: Player)
	if reEnlistBlocked(player) then
		Util.toast(player, "RangerReEnlist", { seconds = math.ceil(Util.numAttr(player, "RangerReEnlistAt", 0) - Util.now()) })
		return
	end
	if rangerCount() < rangerCap() and #queue == 0 then
		setRole(player, "Ranger")
	elseif not table.find(queue, player) then
		table.insert(queue, player)
	end
	publish()
end

-- Ends a Ranger's shift now (reason "Time" | "Exit"): back to Civilian, re-enlist cooldown, slot to the queue.
-- Returns false if the player is not a Ranger.
function RoleService.endShift(player: Player, reason: string): boolean
	if Util.strAttr(player, "Role", "") ~= "Ranger" then
		return false
	end
	setRole(player, "Critter")
	Util.toast(player, if reason == "Exit" then "RangerShiftEndedExit" else "RangerShiftEnded")
	task.defer(processQueue)
	publish()
	return true
end

-- Owner feedback #2 (2026-12-06) / #3 (2026-12-07):
--  #3: over-the-shoulder third person (client ShoulderCameraController), zoom 8-14, never first person.
--  B6 (parked): locked first person for everyone; Config/Camera.FirstPerson = true brings it back.
--  B5: no overhead names. CritterRig.prepare hides them on every critter body; this also covers the default
--      Roblox character used before the critter templates are imported.
local FIRST_PERSON_ZOOM = 0.5

local function applyPlayerView(player: Player)
	if CameraCfg.FirstPerson then
		player.CameraMode = Enum.CameraMode.LockFirstPerson
		player.CameraMinZoomDistance = FIRST_PERSON_ZOOM
		player.CameraMaxZoomDistance = FIRST_PERSON_ZOOM
	else
		player.CameraMode = Enum.CameraMode.Classic
		player.CameraMaxZoomDistance = CameraCfg.MaxZoom -- max first so min never exceeds it
		player.CameraMinZoomDistance = CameraCfg.MinZoom
	end
	player.NameDisplayDistance = 0
	local function hideName(char: Model)
		local hum = char:WaitForChild("Humanoid", 10)
		if hum and hum:IsA("Humanoid") then
			hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
			hum.NameDisplayDistance = 0
		end
	end
	player.CharacterAdded:Connect(hideName)
	if player.Character then
		task.spawn(hideName, player.Character)
	end
end

function RoleService.init()
	Players.PlayerAdded:Connect(function(player: Player)
		player:SetAttribute("Role", "Critter")
		player:SetAttribute("RangerQueuePos", 0)
		applyPlayerView(player)
		publish()
	end)
	for _, player in Players:GetPlayers() do
		player:SetAttribute("Role", "Critter")
		player:SetAttribute("RangerQueuePos", 0)
		applyPlayerView(player)
	end
	Players.PlayerRemoving:Connect(function(player: Player)
		removeFromQueue(player)
		lastSwap[player] = nil
		swapping[player] = nil
		warned[player] = nil
		task.defer(processQueue)
	end)

	RemoteGuard.onInvoke("RequestRoleSwap", function(v: any): Types.RoleSwapPayload?
		if type(v) ~= "table" then
			return nil
		end
		local to = RemoteGuard.V.enum(v.to, { "Critter", "Ranger" })
		if not to then
			return nil
		end
		return { to = to :: any }
	end, handleSwap)
end

function RoleService.start()
	publish()
	task.spawn(function() -- Ranger shift clock (players and bots)
		while true do
			task.wait(1)
			local now = Util.now()
			for _, player in Actor.all() do
				local ends = Util.numAttr(player, "RangerShiftEndsAt", 0)
				if ends > 0 and Util.strAttr(player, "Role", "") == "Ranger" then
					if now >= ends then
						local state = Util.strAttr(player, "CritterState", "Free")
						if state ~= "KO" and state ~= "Traveling" then
							RoleService.endShift(player, "Time")
						end
					elseif now >= ends - RangerShift.WarnSeconds and not warned[player] then
						warned[player] = true
						Util.toast(player, "RangerShiftWarn")
					end
				end
			end
		end
	end)
	task.spawn(function()
		while true do
			task.wait(0.5)
			for _, player in Players:GetPlayers() do
				if Util.strAttr(player, "Role", "") == "Ranger" then
					local root = Util.getRoot(player)
					if root and Util.inTagged("BurrowRing", root.Position) then
						local station = Util.tagged("RangerHQ")[1]
						local cf = station and Util.pivotOf(station)
						if cf then
							MovementService.teleport(player, cf * CFrame.new(0, 3, -6))
						end
					end
				end
			end
		end
	end)
end

return RoleService
