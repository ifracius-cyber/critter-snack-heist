--!strict
-- CritterService (SPEC v0.4 §2.1 + owner rule "teams by place"): Team (Civilian / Bandit; Ranger is set by RoleService)
-- + CritterState machine. Civilian exists only in Crumbton; everyone in The Hollow is always Team=Bandit (set on
-- arrival / on entering the Hollow volumes, no bandana there).
-- Snack Bandana toggle (server-timed 0.75 s up / 1.5 s down, cd 5 s), Newbie Glow by cityVisits, Hide,
-- hot/calm disconnect test, species pick, cosmetic equip. Scurry is gone (Charge Dash lives in CombatService).
-- State priority: InPen > KO > Traveling > Bubbled > Hidden > Immune > Safe (no-combat zone) > Free.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local PlaceRole = require(Shared.PlaceRole)
local Cosmetics = require(Shared.Config.Cosmetics)
local Util = require(script.Parent.Parent.Util)
local Status = require(script.Parent.Parent.Status)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local MovementService = require(script.Parent.MovementService)
local ZoneService = require(script.Parent.ZoneService)
local CritterRig = require(script.Parent.Parent.CritterRig)
local Critters = require(Shared.Config.Critters)
local TransformCfg = require(Shared.Config.Transform)

type Override = {
	inPen: boolean,
	koUntil: number,
	traveling: boolean,
	bubbledUntil: number,
	hideSpot: Instance?,
	hiddenUntil: number,
	immuneUntil: number,
	hideReadyAt: number,
	bandanaReadyAt: number,
	bandanaPending: number,      -- os.clock() token of a running toggle animation, 0 = none
	lastRevealOrBubble: number,
}

local CritterService = {}
local overrides: { [Player]: Override } = {}

local TeamChanged: Util.Signal<Player> = Util.signal()
CritterService.TeamChanged = TeamChanged
-- Set by HeatService: Heat start + trip reset on bandana-up.
CritterService.onBanditStart = function(_player: Player) end

local function ov(player: Player): Override
	local o = overrides[player]
	if not o then
		o = {
			inPen = false, koUntil = 0, traveling = false, bubbledUntil = 0, hideSpot = nil, hiddenUntil = 0,
			immuneUntil = 0, hideReadyAt = 0, bandanaReadyAt = 0, bandanaPending = 0, lastRevealOrBubble = -math.huge,
		}
		overrides[player] = o
	end
	return o :: Override
end

function CritterService.computeState(player: Player): Types.CritterState
	local o = overrides[player]
	local now = Util.now()
	if o then
		if o.inPen then
			return "InPen"
		end
		if now < o.koUntil then
			return "KO"
		end
		if o.traveling then
			return "Traveling"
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
	local root = Util.getRoot(player)
	if root and (Util.inNoCombat(root.Position) or (Util.isHollow(root.Position) and Util.inTagged("BurrowRing", root.Position) == nil)) then
		return "Safe"
	end
	return "Free"
end

function CritterService.refresh(player: Player)
	Util.setAttr(player, "CritterState", CritterService.computeState(player))
end

------------------------------------------------------------------ team
function CritterService.setTeam(player: Player, team: Types.Team)
	if Util.team(player) == team then
		return
	end
	player:SetAttribute("Team", team)
	player:SetAttribute("Role", if team == "Ranger" then "Ranger" else "Critter")
	-- Feedback #3 Bandit lock: every way into Bandit locks it; any server-made switch away (KO respawn, Pen,
	-- travel, Ranger shift) is a "left / knocked out" case and clears it.
	player:SetAttribute("BanditLocked", team == "Bandit" and TransformCfg.BanditLock)
	ov(player).bandanaPending = 0
	CritterService.refresh(player)
	MovementService.refresh(player)
	TeamChanged.fire(player)
end

-- Pending-carry resume / den raids by script: straight to Bandit (no animation, no Heat start change).
function CritterService.forceBandit(player: Player)
	CritterService.setTeam(player, "Bandit")
end

local function carryingAnything(player: Player): boolean
	return Util.numAttr(player, "CarryCount", 0) > 0 or Util.numAttr(player, "PocketCrumbs", 0) > 0
		or Util.strAttr(player, "Keys", "") ~= "" or Util.numAttr(player, "SaddleCount", 0) > 0
end
CritterService.carryingAnything = carryingAnything

local function bandanaPlaceOk(pos: Vector3): boolean
	return Util.isCity(pos)   -- no bandana in The Hollow: everyone there is always a Bandit
end

local function handleBandana(player: Player, up: boolean)
	local o = ov(player)
	local now = Util.now()
	local team = Util.team(player)
	local state = CritterService.computeState(player)
	local root = Util.getRoot(player)
	if not root or team == "Ranger" or o.bandanaPending ~= 0 or now < o.bandanaReadyAt then
		return
	end
	if state == "KO" or state == "InPen" or state == "Traveling" or state == "Bubbled" then
		return
	end
	if up then
		if team ~= "Civilian" or not bandanaPlaceOk(root.Position) then
			return
		end
	else
		if team ~= "Bandit" or not bandanaPlaceOk(root.Position) then
			return
		end
		if player:GetAttribute("BanditLocked") == true then
			Util.toast(player, "bandit_locked") -- feedback #3: bots follow the same lock
			return
		end
		if carryingAnything(player) then
			Util.toast(player, "bandana_locked_carrying")
			return
		end
		if ZoneService.zoneAt(root.Position) ~= nil then
			Util.toast(player, "bandana_locked_zone")
			return
		end
		if Status.sinceCombat(player) < Constants.BANDANA_CALM or now - o.lastRevealOrBubble < Constants.BANDANA_CALM then
			Util.toast(player, "bandana_locked_calm")
			return
		end
	end
	o.bandanaReadyAt = now + Constants.BANDANA_CD
	local token = os.clock()
	o.bandanaPending = token
	Util.effect(if up then "bandana_up" else "bandana_down", root.Position, player.UserId)
	task.delay(if up then Constants.BANDANA_UP else Constants.BANDANA_DOWN, function()
		local cur = overrides[player]
		if not cur or cur.bandanaPending ~= token or not player.Parent then
			return
		end
		cur.bandanaPending = 0
		local st = CritterService.computeState(player)
		if st == "KO" or st == "InPen" or st == "Traveling" then
			return
		end
		if up then
			if Util.team(player) == "Civilian" then
				CritterService.setTeam(player, "Bandit")
				CritterService.onBanditStart(player)
			end
		elseif Util.team(player) == "Bandit" and not carryingAnything(player) then
			CritterService.setTeam(player, "Civilian")
		end
	end)
end

------------------------------------------------------------------ hold-to-transform (C7, TransformService)
-- Same rules as the bandana toggle above (which stays for bots; players' RequestToggleBandana is parked by
-- Config/Transform.LegacyBandanaForPlayers). up = Civilian -> Bandit. Returns ok + an optional toast code.
-- Read-only: safe to call every tick while a hold runs.
function CritterService.transformCheck(player: Player, up: boolean): (boolean, string?)
	local o = ov(player)
	local team = Util.team(player)
	local state = CritterService.computeState(player)
	local root = Util.getRoot(player)
	if not root or team == "Ranger" or o.bandanaPending ~= 0 then
		return false, nil
	end
	if Util.now() < o.bandanaReadyAt then
		return false, "OnCooldown"
	end
	if state == "KO" or state == "InPen" or state == "Traveling" or state == "Bubbled" then
		return false, nil
	end
	if not bandanaPlaceOk(root.Position) then
		return false, nil
	end
	if up then
		return team == "Civilian", nil
	end
	if team ~= "Bandit" then
		return false, nil
	end
	if player:GetAttribute("BanditLocked") == true then
		return false, "bandit_locked" -- feedback #3: Bandit until you leave the place or get KO'd
	end
	if carryingAnything(player) then
		return false, "bandana_locked_carrying"
	end
	if ZoneService.zoneAt(root.Position) ~= nil then
		return false, "bandana_locked_zone"
	end
	if Status.sinceCombat(player) < Constants.BANDANA_CALM or Util.now() - o.lastRevealOrBubble < Constants.BANDANA_CALM then
		return false, "bandana_locked_calm"
	end
	return true, nil
end

-- Completes a server-timed hold: re-checks, starts the shared cooldown, switches team (outfit follows the Team
-- attribute listener in init). Returns true when the team changed.
function CritterService.transformCommit(player: Player, up: boolean): boolean
	if not CritterService.transformCheck(player, up) then
		return false
	end
	ov(player).bandanaReadyAt = Util.now() + Constants.BANDANA_CD
	if up then
		CritterService.setTeam(player, "Bandit")
		CritterService.onBanditStart(player)
	else
		CritterService.setTeam(player, "Civilian")
	end
	return true
end

------------------------------------------------------------------ hot / calm (disconnect rule)
-- Hot = Bandit and any of: took damage, a Ranger or hostile Bandit within 60 studs, revealed/bubbled in the last 20 s.
function CritterService.isHot(player: Player): boolean
	if Util.team(player) ~= "Bandit" then
		return false
	end
	if Status.sinceDamaged(player) < Constants.HOT_WINDOW then
		return true
	end
	local o = overrides[player]
	if o and Util.now() - o.lastRevealOrBubble < Constants.HOT_WINDOW then
		return true
	end
	local root = Util.getRoot(player)
	if not root then
		return false
	end
	for _, other in Actor.all() do
		local t = Util.team(other)
		if other ~= player and (t == "Ranger" or (t == "Bandit" and not Util.sameCrew(player, other))) then
			local r = Util.getRoot(other)
			if r and (r.Position - root.Position).Magnitude <= Constants.HOT_RADIUS then
				return true
			end
		end
	end
	return false
end

function CritterService.noteRevealed(player: Player)
	ov(player).lastRevealOrBubble = Util.now()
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
	if Util.team(player) == "Ranger" then
		return
	end
	local o = ov(player)
	if spot == nil then
		CritterService.unhide(player)
		return
	end
	local now = Util.now()
	local state = CritterService.computeState(player)
	if state ~= "Free" and state ~= "Safe" and state ~= "Immune" then
		return
	end
	if now < o.hideReadyAt or Util.boolAttr(player, "CarryingCrate", false) or Util.strAttr(player, "RideId", "") ~= "" then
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
	o.lastRevealOrBubble = Util.now()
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

function CritterService.setKO(player: Player, untilT: number)
	CritterService.unhide(player)
	local o = ov(player)
	o.koUntil = untilT
	o.bubbledUntil = 0
	o.bandanaPending = 0
	player:SetAttribute("KOUntil", untilT)
	player:SetAttribute("BanditLocked", false) -- feedback #3: a KO lifts the Bandit lock
	MovementService.setFrozen(player, math.max(untilT - Util.now(), 0))
	CritterService.refresh(player)
end

function CritterService.setTraveling(player: Player, traveling: boolean)
	local o = ov(player)
	o.traveling = traveling
	if traveling then
		CritterService.unhide(player)
		o.bandanaPending = 0
	end
	MovementService.setFrozen(player, if traveling then 3600 else 0)
	CritterService.refresh(player)
end

function CritterService.isHidden(player: Player): boolean
	local o = overrides[player]
	return o ~= nil and o.hideSpot ~= nil and Util.now() < o.hiddenUntil
end

function CritterService.isNewbie(player: Player): boolean
	return Util.numAttr(player, "NewbieUntil", 0) > Util.now()
end

------------------------------------------------------------------ lifecycle
function CritterService.init()
	-- Feedback #3 Bandit lock: dying (void, under-map, any Humanoid death) lifts it like a KO does.
	local function watchDeath(player: Player)
		player.CharacterAdded:Connect(function(char: Model)
			local hum = char:WaitForChild("Humanoid", 10)
			if hum and hum:IsA("Humanoid") then
				hum.Died:Connect(function()
					player:SetAttribute("BanditLocked", false)
				end)
			end
		end)
	end
	Players.PlayerAdded:Connect(watchDeath)
	for _, p in Players:GetPlayers() do
		watchDeath(p)
	end
	-- Newbie Glow: first 120 s of each of the first 3 city visits.
	DataService.addLoadStep(50, "CityVisits", function(_player: Player, p: Types.PlayerProfile)
		if PlaceRole.kind == "City" then
			p.permanent.cityVisits += 1
		end
	end)

	-- Launch line-up (2026-12-06): Possum -> Hamster, Hedgehog -> RedPanda (species + its Critter Power level).
	DataService.addLoadStep(5, "SpeciesMigrate", function(_player: Player, p: Types.PlayerProfile)
		local perm: any = p.permanent
		for old, new in Critters.Migrate do
			if perm.power[old] ~= nil then
				perm.power[new] = math.max(perm.power[new] or 1, perm.power[old])
				perm.power[old] = nil
			end
		end
		for _, sp in Critters.Species do
			perm.power[sp] = perm.power[sp] or 1
		end
		perm.species = (Critters.Migrate :: any)[perm.species] or perm.species
		if not Critters.isSpecies(perm.species) then
			perm.species = "Raccoon"
		end
	end)

	-- Blender critters: once a species template is imported, players spawn as their critter (CritterRig).
	local critterSpawning = CritterRig.takeOverSpawning()

	DataService.ProfileLoaded.connect(function(player: Player)
		local p = DataService.get(player)
		if not p then
			return
		end
		player:SetAttribute("Species", p.permanent.species)
		-- Crumbton: Civilian on join / arrival. The Hollow: always Bandit.
		player:SetAttribute("Team", if PlaceRole.kind == "Hollow" then "Bandit" else "Civilian")
		player:SetAttribute("Role", "Critter")
		player:SetAttribute("CritterState", "Free")
		player:SetAttribute("PenUntil", 0)
		player:SetAttribute("ImmuneUntil", 0)
		player:SetAttribute("RevealedUntil", 0)
		player:SetAttribute("KOUntil", 0)
		local newbie = PlaceRole.kind == "City" and p.permanent.cityVisits <= Constants.NEWBIE_VISITS
		player:SetAttribute("NewbieUntil", if newbie then Util.now() + Constants.NEWBIE_GLOW else 0)
		CritterService.refresh(player)
		if critterSpawning and not Actor.isBot(player) then
			-- Race: a player who joined before CharacterAutoLoads went false still gets Roblox's default avatar,
			-- which can land after (and replace) the critter. Any non-critter character is swapped back once.
			player.CharacterAdded:Connect(function(char)
				if not char:GetAttribute("CritterRig") and CritterRig.ready() then
					task.defer(function()
						if player.Character == char then
							CritterRig.spawnPlayer(player, char:GetPivot())
						end
					end)
				end
			end)
			CritterRig.spawnPlayer(player)
			player:GetAttributeChangedSignal("Team"):Connect(function()
				local char = player.Character
				local team = player:GetAttribute("Team")
				if char and char:GetAttribute("CritterRig") then
					CritterRig.setOutfit(char, (Critters.RoleForTeam :: any)[team] or "Civilian")
				end
			end)
		end
	end)

	RemoteGuard.onEvent("RequestToggleBandana", function(v: any): Types.ToggleBandanaPayload?
		if type(v) ~= "table" then
			return nil
		end
		local up = RemoteGuard.V.bool(v.up)
		if up == nil then
			return nil
		end
		return { up = up }
	end, function(player: Player, payload: Types.ToggleBandanaPayload)
		-- PARKED for real players (C7 2026-12-06): hold-to-transform (TransformService) replaces the instant toggle.
		-- Bots still call this through RemoteGuard.actAs. Flip Config/Transform.LegacyBandanaForPlayers to restore.
		if not TransformCfg.LegacyBandanaForPlayers and not Actor.isBot(player) then
			return
		end
		handleBandana(player, payload.up)
	end)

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
		-- C13: any species with a stat profile may be named; ownership is checked in the handler.
		local species = RemoteGuard.V.enum(v.species, Critters.AllSpecies :: { any })
		if not species then
			return nil
		end
		return { species = species :: any }
	end, function(player: Player, payload: Types.SetSpeciesPayload)
		local p = DataService.get(player)
		local root = Util.getRoot(player)
		if not p or not root or (Util.team(player) ~= "Civilian" and not Util.isHollow(root.Position)) then
			return
		end
		-- C13 species unlock: starters always; others only once won at the Spin Machine and modelled.
		local st = Critters.statsOf(payload.species)
		if st.needsModel then
			return
		end
		if not st.starter then
			local spin = (p.permanent :: any).spin
			if not (spin and spin.species and spin.species[payload.species] == true) then
				return
			end
		end
		p.permanent.species = payload.species
		DataService.markChanged(player, { "permanent", "species" })
		player:SetAttribute("Species", payload.species)
		if critterSpawning then
			CritterRig.spawnPlayer(player, root.CFrame)   -- swap body in place
		end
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
			for _, player in Actor.all() do
				local o = overrides[player]
				if o and o.hideSpot and now >= o.hiddenUntil then
					CritterService.unhide(player)
				end
				local root = Util.getRoot(player)
				if root and Util.team(player) == "Civilian" and Util.isHollow(root.Position)
					and Util.strAttr(player, "CritterState", "Free") ~= "Traveling" then
					CritterService.setTeam(player, "Bandit")   -- AllInOne graybox: walking into the Hollow volumes
				end
				if Util.numAttr(player, "RevealedUntil", 0) > now then
					ov(player).lastRevealOrBubble = now
				end
				CritterService.refresh(player)
			end
		end
	end)
end

return CritterService
