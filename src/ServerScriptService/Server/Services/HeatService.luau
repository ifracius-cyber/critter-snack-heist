--!strict
-- HeatService (SPEC v0.4 §2.5): HeatPts 0..100 in the saved carry block, Heat level 1..5, gains, decay
-- (Civilian or in The Hollow: -0.5/s), bandana-up start (solo 40, crew/newbie 0), live Bounty (§4.7), Ranger radar
-- Heat blips by level. Attributes: HeatPts, Heat, Bounty.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local EconomyService = require(script.Parent.EconomyService)
local ZoneService = require(script.Parent.ZoneService)
local CritterService = require(script.Parent.CritterService)
local PickupService = require(script.Parent.PickupService)

local HeatService = {}

-- Set by RangerService: (userId, position, radius, untilAt) -> radar blip for Rangers.
HeatService.blip = function(_userId: number, _pos: Vector3, _radius: number, _untilAt: number) end
-- Set by RideService: value of the player's loaded saddlebag (counts toward the bounty).
HeatService.saddleValue = function(_player: Player): number
	return 0
end

local nextBlipAt: { [Player]: number } = {}

local function write(player: Player, pts: number)
	local p = DataService.get(player)
	if not p then
		return
	end
	p.carry.heatPts = math.clamp(pts, 0, Constants.HEAT_MAX)
	Util.setAttr(player, "HeatPts", math.floor(p.carry.heatPts))
	Util.setAttr(player, "Heat", Formulas.heatLevel(p.carry.heatPts))
end

function HeatService.get(player: Player): number
	local p = DataService.get(player)
	return if p then p.carry.heatPts else 0
end

function HeatService.add(player: Player, pts: number)
	local root = Util.getRoot(player)
	if Util.team(player) ~= "Bandit" or pts <= 0 or not root or not Util.isCity(root.Position) then
		return   -- Heat is a city mechanic (everyone in The Hollow is a Bandit)
	end
	write(player, HeatService.get(player) + pts)
end

-- Arrest or Bandit KO.
function HeatService.reset(player: Player)
	write(player, 0)
end

function HeatService.level(player: Player): number
	return Formulas.heatLevel(HeatService.get(player))
end

function HeatService.bountyOf(player: Player): number
	local root = Util.getRoot(player)
	if Util.team(player) ~= "Bandit" or (root and Util.isHollow(root.Position)) then
		return 0
	end
	local p = DataService.get(player)
	local pocket = if p then p.carry.pocketCrumbs else 0
	return Formulas.bounty(PickupService.carriedValue(player) + HeatService.saddleValue(player), pocket,
		PickupService.tripValue(player), HeatService.get(player))
end

local function crewNearby(player: Player): number
	local root = Util.getRoot(player)
	if not root then
		return 0
	end
	local n = 0
	for _, other in Util.crewmates(player) do
		local r = Util.getRoot(other)
		if r and (r.Position - root.Position).Magnitude <= Constants.CREW_RANGE then
			n += 1
		end
	end
	return n
end

function HeatService.crewBonus(player: Player): number
	return Formulas.crewBonus(crewNearby(player))
end

local function onBanditStart(player: Player)
	local p = DataService.get(player)
	if not p then
		return
	end
	local start = Constants.HEAT_START_SOLO
	if #Util.crewmates(player) > 0 or CritterService.isNewbie(player)
		or p.permanent.cityVisits <= Constants.NEWBIE_VISITS or p.season.den.denLevel < Constants.RAIDABLE_DEN_LEVEL then
		start = 0
	end
	write(player, math.max(p.carry.heatPts, start))
	PickupService.resetTrip(player)
end

local function tick(dt: number)
	local now = Util.now()
	for _, player in DataService.loadedPlayers() do
		local team = Util.team(player)
		local root = Util.getRoot(player)
		local pts = HeatService.get(player)
		if team == "Ranger" then
			if pts > 0 then
				write(player, 0)
			end
		elseif team == "Civilian" or (root ~= nil and Util.isHollow(root.Position)) then
			if pts > 0 then
				write(player, pts - Constants.HEAT_DECAY_PER_S * dt)
			end
		end
		Util.setAttr(player, "Bounty", HeatService.bountyOf(player))
		-- Radar: H3 fuzzy blip every 20 s (40-stud circle), H4 every 10 s (25), H5 every 3 s (12).
		if team == "Bandit" and root and Util.isCity(root.Position) then
			local cadence = Constants.HEAT_RADAR[HeatService.level(player)]
			local interval, radius = cadence[1], cadence[2]
			if interval > 0 and now >= (nextBlipAt[player] or 0) then
				nextBlipAt[player] = now + interval
				local angle = math.random() * math.pi * 2
				local off = Vector3.new(math.cos(angle), 0, math.sin(angle)) * math.random() * radius * 0.5
				HeatService.blip(player.UserId, root.Position + off, radius, now + math.min(interval, 6))
			end
		end
	end
end

function HeatService.init()
	CritterService.onBanditStart = onBanditStart
	EconomyService.carryHooks.heatPts = HeatService.get
	EconomyService.carryHooks.crewBonus = HeatService.crewBonus

	DataService.ProfileLoaded.connect(function(player: Player)
		write(player, HeatService.get(player))
		Util.setAttr(player, "Bounty", 0)
	end)

	PickupService.Grabbed.connect(function(ev: PickupService.PickupEvent)
		local player = ev.player
		if not player then
			return
		end
		local gain = Constants.HEAT_GAIN
		local item = ev.item
		local pts = 0
		if item.kind == "Snack" then
			pts = if item.isGolden then gain.Legendary else (gain :: any)[item.tier] or gain.Common
		elseif item.kind == "Ingredient" then
			pts = gain.Ingredient
		elseif item.kind == "Key" then
			pts = gain.Key
		elseif item.kind == "Crate" then
			pts = gain.Crate
		elseif item.kind == "Gadget" then
			pts = gain.Gadget
		end
		HeatService.add(player, pts)
	end)

	ZoneService.AlarmTripped.connect(function(ev: ZoneService.AlarmEvent)
		HeatService.add(ev.player, Constants.HEAT_GAIN.SqueakPad)
	end)

	Players.PlayerRemoving:Connect(function(player: Player)
		nextBlipAt[player] = nil
	end)
end

function HeatService.start()
	task.spawn(function()
		while true do
			local dt = task.wait(1)
			tick(dt)
		end
	end)
end

return HeatService
