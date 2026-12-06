--!strict
-- PenService (SPEC v0.4 §2.1): Ranger Net arrest. Everything carried is returned (no partial drop), 15 s in the
-- LostFoundPen (position enforced), release at a random PenExit as Civilian with 5 s Fresh Start.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Remotes = require(Shared.Remotes)
local Util = require(script.Parent.Parent.Util)
local MovementService = require(script.Parent.MovementService)
local CritterService = require(script.Parent.CritterService)
local PickupService = require(script.Parent.PickupService)
local EconomyService = require(script.Parent.EconomyService)
local HeatService = require(script.Parent.HeatService)

local PEN_MARGIN = 4

local PenService = {}
local penned: { [Player]: number } = {}   -- player -> penUntil (server time)
local Arrested: Util.Signal<Player> = Util.signal()
PenService.Arrested = Arrested

local function penInstance(): Instance?
	return Util.tagged("LostFoundPen")[1]
end

function PenService.isPenned(player: Player): boolean
	return penned[player] ~= nil
end

local function release(player: Player, untilT: number)
	if penned[player] ~= untilT then
		return -- re-penned or already released
	end
	penned[player] = nil
	player:SetAttribute("PenUntil", 0)
	if not player.Parent then
		return
	end
	CritterService.setInPen(player, false)
	CritterService.setTeam(player, "Civilian")
	CritterService.setImmune(player, Util.now() + Constants.FRESH_START)
	local exits = Util.tagged("PenExit")
	if #exits > 0 then
		local exitCf = Util.pivotOf(exits[math.random(1, #exits)])
		if exitCf then
			MovementService.teleport(player, exitCf + Vector3.new(0, 3, 0))
		end
	end
end

-- v2 arrest (SPEC §2.1): ALL carried loot (snacks, crates, ingredients, keys, found gadgets, saddlebag) and Pocket
-- Crumbs are returned = removed from play. Heat resets. Released as Civilian with Fresh Start.
-- Returns (returnedCount, bountyBeforeArrest). Caller (RangerService) has already validated the arrest.
function PenService.catch(target: Player, catcher: Player?): (number, number)
	local bounty = HeatService.bountyOf(target)
	local items = PickupService.takeAll(target, "Arrest")
	local pocket = EconomyService.takePocket(target)
	local returned = #items + (if pocket > 0 then 1 else 0)
	Arrested.fire(target)   -- RideService: saddlebag returned, ride goes home (60 s)
	HeatService.reset(target)

	local untilT = Util.now() + Constants.PEN_TIME
	penned[target] = untilT
	target:SetAttribute("PenUntil", untilT)
	CritterService.setInPen(target, true)
	local pen = penInstance()
	local penCf = pen and Util.pivotOf(pen)
	if penCf then
		MovementService.teleport(target, penCf + Vector3.new(0, 3, 0))
	end
	local payload: Types.CaughtPayload = {
		catcherUserId = if catcher then catcher.UserId else 0,
		returnedCount = returned,
		penUntil = untilT,
	}
	Util.fireClient(Remotes.event("NotifyCaught"), target, payload)
	task.delay(Constants.PEN_TIME, release, target, untilT)
	return returned, bounty
end

function PenService.init()
	Players.PlayerRemoving:Connect(function(player: Player)
		penned[player] = nil
	end)
end

function PenService.start()
	-- Pen position is server-enforced: leaving the Pen volume early returns you.
	task.spawn(function()
		while true do
			task.wait(0.5)
			local pen = penInstance()
			if not pen then
				continue
			end
			local penCf = Util.pivotOf(pen)
			for player in penned do
				local root = Util.getRoot(player)
				if root and penCf and not Util.contains(pen, root.Position, PEN_MARGIN) then
					MovementService.teleport(player, penCf + Vector3.new(0, 3, 0))
				end
			end
		end
	end)
end

return PenService
