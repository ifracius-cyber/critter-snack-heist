--!strict
-- CritterService: CritterState machine (SPEC §2.1), Scurry, Hide, Newbie Glow, species pick, cosmetic equip.
-- Priority: InPen > Bubbled > Hidden > Immune (Fresh Start) > Safe/Sneaking (Hollow, HeistZone, carrying).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Cosmetics = require(Shared.Config.Cosmetics)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local MovementService = require(script.Parent.MovementService)
local ZoneService = require(script.Parent.ZoneService)

type Override = {
	inPen: boolean,
	bubbledUntil: number,
	hideSpot: Instance?,
	hiddenUntil: number,
	immuneUntil: number,
	scurryReadyAt: number,
	hideReadyAt: number,
}

local CritterService = {}
local overrides: { [Player]: Override } = {}

local function ov(player: Player): Override
	local o = overrides[player]
	if not o then
		o = {
			inPen = false, bubbledUntil = 0, hideSpot = nil, hiddenUntil = 0,
			immuneUntil = 0, scurryReadyAt = 0, hideReadyAt = 0,
		}
		overrides[player] = o
	end
	return o :: Override
end

local function baseState(player: Player): Types.CritterState
	local root = Util.getRoot(player)
	if not root then
		return "Safe"
	end
	local pos = root.Position
	if Util.inHollow(pos) then
		return "Safe"
	end
	if Util.numAttr(player, "CarryWeight", 0) > 0 or ZoneService.zoneAt(pos) ~= nil then
		return "Sneaking"
	end
	return "Safe"
end

function CritterService.computeState(player: Player): Types.CritterState
	local o = overrides[player]
	local now = Util.now()
	if o then
		if o.inPen then
			return "InPen"
		end
		if now < o.bubbledUntil then
			return "Bubbled"
		end
		if o.hideSpot and now < o.hiddenUntil then
			return "Hidden"
		end
		if now < o.immuneUntil then
			return "Immune"
		end
	end
	return baseState(player)
end

function CritterService.refresh(player: Player)
	local state: Types.CritterState = "Safe"
	if Util.strAttr(player, "Role", "Critter") == "Critter" then
		state = CritterService.computeState(player)
	end
	Util.setAttr(player, "CritterState", state)
end

------------------------------------------------------------------ hide
function CritterService.unhide(player: Player)
	local o = overrides[player]
	if not o or not o.hideSpot then
		return
	end
	local spot = o.hideSpot :: Instance
	o.hideSpot = nil
	o.hiddenUntil = 0
	o.hideReadyAt = Util.now() + Constants.HIDE_COOLDOWN
	spot:SetAttribute("Occupied", false)
	MovementService.setFrozen(player, 0)
	local pivot = Util.pivotOf(spot)
	if pivot then
		MovementService.teleport(player, pivot * CFrame.new(0, 3, -4))
	end
	CritterService.refresh(player)
end

local function handleHide(player: Player, spot: Instance?)
	if Util.strAttr(player, "Role", "") ~= "Critter" then
		return
	end
	local o = ov(player)
	if spot == nil then
		CritterService.unhide(player)
		return
	end
	local now = Util.now()
	local state = CritterService.computeState(player)
	if state == "Bubbled" or state == "InPen" or state == "Hidden" or now < o.hideReadyAt then
		return
	end
	if Util.boolAttr(spot, "Occupied", false) then
		return
	end
	local root = Util.getRoot(player)
	local pivot = Util.pivotOf(spot)
	if not root or not pivot or (pivot.Position - root.Position).Magnitude > Constants.HIDE_RANGE + Constants.RANGE_SLACK then
		return
	end
	o.hideSpot = spot
	o.hiddenUntil = now + Constants.HIDE_MAX
	spot:SetAttribute("Occupied", true)
	MovementService.teleport(player, pivot + Vector3.new(0, 2, 0))
	MovementService.setFrozen(player, Constants.HIDE_MAX)
	CritterService.refresh(player)
end

------------------------------------------------------------------ overrides used by other services
function CritterService.setInPen(player: Player, inPen: boolean)
	local o = ov(player)
	if inPen then
		CritterService.unhide(player)
		o.bubbledUntil = 0
	end
	o.inPen = inPen
	CritterService.refresh(player)
end

function CritterService.setBubbled(player: Player, untilT: number)
	CritterService.unhide(player)
	local o = ov(player)
	o.bubbledUntil = untilT
	MovementService.setFrozen(player, math.max(untilT - Util.now(), 0))
	CritterService.refresh(player)
end

function CritterService.clearBubble(player: Player)
	local o = ov(player)
	o.bubbledUntil = 0
	MovementService.setFrozen(player, 0)
	CritterService.refresh(player)
end

function CritterService.setImmune(player: Player, untilT: number)
	ov(player).immuneUntil = untilT
	player:SetAttribute("ImmuneUntil", untilT)
	CritterService.refresh(player)
end

function CritterService.isHidden(player: Player): boolean
	local o = overrides[player]
	return o ~= nil and o.hideSpot ~= nil and Util.now() < o.hiddenUntil
end

------------------------------------------------------------------ lifecycle
function CritterService.init()
	DataService.ProfileLoaded.connect(function(player: Player)
		local p = DataService.get(player)
		if not p then
			return
		end
		player:SetAttribute("Species", p.permanent.species)
		player:SetAttribute("CritterState", "Safe")
		player:SetAttribute("PenUntil", 0)
		player:SetAttribute("ImmuneUntil", 0)
		player:SetAttribute("RevealedUntil", 0)
		player:SetAttribute("NewbieUntil", if DataService.isNewProfile(player) then Util.now() + Constants.NEWBIE_GLOW else 0)
	end)

	RemoteGuard.onEvent("RequestScurry", RemoteGuard.V.empty, function(player: Player, _: boolean)
		if Util.strAttr(player, "Role", "") ~= "Critter" then
			return
		end
		local o = ov(player)
		local now = Util.now()
		local state = CritterService.computeState(player)
		if state == "Bubbled" or state == "InPen" or state == "Hidden" or now < o.scurryReadyAt then
			return
		end
		o.scurryReadyAt = now + Constants.SCURRY_COOLDOWN
		MovementService.setBoost(player, Constants.SCURRY_SPEED, Constants.SCURRY_TIME)
		local root = Util.getRoot(player)
		if root then
			Util.effect("scurry", root.Position, player.UserId)
		end
	end)

	-- spot = nil leaves the hide spot; a non-nil spot must be a tagged HideSpot model.
	RemoteGuard.onEvent("RequestHide", function(v: any): { spot: Instance? }?
		if type(v) ~= "table" then
			return nil
		end
		if v.spot == nil then
			return { spot = nil }
		end
		local spot = RemoteGuard.V.tagged(v.spot, "Model", "HideSpot")
		if not spot then
			return nil
		end
		return { spot = spot }
	end, function(player: Player, payload: { spot: Instance? })
		handleHide(player, payload.spot)
	end)

	RemoteGuard.onEvent("RequestSetSpecies", function(v: any): Types.SetSpeciesPayload?
		if type(v) ~= "table" then
			return nil
		end
		local species = RemoteGuard.V.enum(v.species, Cosmetics.Species :: { any })
		if not species then
			return nil
		end
		return { species = species :: any }
	end, function(player: Player, payload: Types.SetSpeciesPayload)
		local p = DataService.get(player)
		if not p or Util.strAttr(player, "CritterState", "Safe") ~= "Safe" then
			return
		end
		p.permanent.species = payload.species
		DataService.markChanged(player, { "permanent", "species" })
		player:SetAttribute("Species", payload.species)
		-- TODO: rebuild the character from ReplicatedStorage.Assets.Critters[species] once rigs exist.
	end)

	RemoteGuard.onEvent("RequestEquipCosmetic", function(v: any): Types.EquipPayload?
		if type(v) ~= "table" then
			return nil
		end
		local slot = RemoteGuard.V.enum(v.slot, { "Outfit", "Trail", "Emote", "NetColor", "BubbleColor", "RideSkin", "Decor", "NameTag" })
		local itemId = RemoteGuard.V.str(v.itemId)
		if not slot or not itemId then
			return nil
		end
		return { slot = slot :: any, itemId = itemId }
	end, function(player: Player, payload: Types.EquipPayload)
		local p = DataService.get(player)
		if not p then
			return
		end
		local perm = p.permanent
		if payload.itemId == "" then
			perm.equipped[payload.slot] = nil
		else
			local def = Cosmetics.Items[payload.itemId]
			if not def or def.slot ~= payload.slot then
				return
			end
			if not def.free and not perm.cosmetics[payload.itemId] then
				return
			end
			if def.species and def.species ~= perm.species then
				return
			end
			perm.equipped[payload.slot] = payload.itemId
		end
		DataService.markChanged(player, { "permanent", "equipped" })
		-- TODO: apply appearance server-side once cosmetic assets exist.
	end)

	Players.PlayerRemoving:Connect(function(player: Player)
		local o = overrides[player]
		if o and o.hideSpot then
			(o.hideSpot :: Instance):SetAttribute("Occupied", false)
		end
		overrides[player] = nil
	end)
end

function CritterService.start()
	task.spawn(function()
		while true do
			task.wait(0.2)
			local now = Util.now()
			for _, player in Players:GetPlayers() do
				local o = overrides[player]
				if o and o.hideSpot and now >= o.hiddenUntil then
					CritterService.unhide(player)
				end
				CritterService.refresh(player)
			end
		end
	end)
end

return CritterService
