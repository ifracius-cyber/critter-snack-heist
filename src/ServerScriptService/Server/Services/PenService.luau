--!strict
-- PenService (SPEC §2.1): catch resolution. Drop ceil(DROP_FRACTION x carried) at random + every Golden,
-- 15 s in the LostFoundPen (position enforced), release at a random PenExit with 5 s Fresh Start.
-- NOTE: owner direction for SPEC v0.4 is "caught = lose ALL carried snacks"; set Constants.DROP_FRACTION = 1
-- when CONTRACTS is updated. Nothing else here changes.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Remotes = require(Shared.Remotes)
local Util = require(script.Parent.Parent.Util)
local MovementService = require(script.Parent.MovementService)
local CritterService = require(script.Parent.CritterService)
local SnackService = require(script.Parent.SnackService)

local PEN_MARGIN = 4

local PenService = {}
local penned: { [Player]: number } = {}   -- player -> penUntil (server time)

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
	CritterService.setImmune(player, Util.now() + Constants.FRESH_START)
	local exits = Util.tagged("PenExit")
	if #exits > 0 then
		local exitCf = Util.pivotOf(exits[math.random(1, #exits)])
		if exitCf then
			MovementService.teleport(player, exitCf + Vector3.new(0, 3, 0))
		end
	end
end

-- Returns (droppedCount, carriedValueBeforeDrop). Caller (RangerService) has already validated the catch.
function PenService.catch(target: Player, catcher: Player?): (number, number)
	local uids = SnackService.getCarried(target)
	local carriedValue = SnackService.carriedValue(target)
	local shuffled = table.clone(uids)
	Util.shuffle(shuffled)
	local drop: { string } = {}
	for i = 1, math.min(math.ceil(#uids * Constants.DROP_FRACTION), #shuffled) do
		table.insert(drop, shuffled[i])
	end
	for _, uid in uids do
		local item = SnackService.itemOf(uid)
		if item and item.isGolden and not table.find(drop, uid) then
			table.insert(drop, uid)
		end
	end
	if #drop > 0 then
		SnackService.dropSnacks(target, drop, nil)
	end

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
		droppedCount = #drop,
		penUntil = untilT,
	}
	Remotes.event("NotifyCaught"):FireClient(target, payload)
	task.delay(Constants.PEN_TIME, release, target, untilT)
	return #drop, carriedValue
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
