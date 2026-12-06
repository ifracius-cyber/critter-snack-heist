--!strict
-- CombatService (SPEC v0.4 §2.6–§2.7): cartoon combat with Health 100. Three identical powers (Paw Swipe,
-- Charge Dash, Energy Bolt) + one gadget slot. The client only sends intents (RequestAttack); every hit is found and
-- validated here: team matrix (Civilians cannot attack; Rangers hit Bandits only), crew, Newbie Glow, i-frames,
-- spawn protection, no-combat zones, The Hollow (everyone is a Bandit: fights only inside the Burrow Ring, never in
-- the hub), per-power cooldowns, range + slack, 120° cone, LOS,
-- server-simulated projectiles and dash, attack rate (RemoteGuard bucket 6/s). KO -> dizzy stars -> team respawn.
-- Health is an attribute (Health / MaxHealth); the Humanoid never dies from combat.
-- C13: MaxHealth comes from the species health stat (Formulas.speciesMaxHealth); gadget def + rarity x level
-- multipliers come from GadgetService.statsFor (caps in Config/Gadgets.Levels).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local Powers = require(Shared.Config.Powers)
local Gadgets = require(Shared.Config.Gadgets)
local Util = require(script.Parent.Parent.Util)
local Status = require(script.Parent.Parent.Status)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local TelemetryService = require(script.Parent.TelemetryService)
local MovementService = require(script.Parent.MovementService)
local CritterService = require(script.Parent.CritterService)
local PickupService = require(script.Parent.PickupService)
local HeatService = require(script.Parent.HeatService)
local GadgetService = require(script.Parent.GadgetService)

export type DamageEvent = { victim: Player, attacker: Player?, amount: number, power: Types.PowerId }
export type KOEvent = {
	victim: Player, attacker: Player?, team: string, position: Vector3, dropped: number,
	farmed: boolean, inHollow: boolean, bounty: number,   -- bounty = live Bandit bounty measured before the drop
}
type Rt = {
	ready: { [string]: number },
	boltChargeAt: number,
	balloons: number, balloonRefillAt: number,
	shieldUntil: number,
	koBy: { [number]: { number } },   -- attackerUserId -> KO times of this victim (farming rule)
}

local PROJECTILE_RADIUS = 1.2

local CombatService = {}

local runtime: { [Player]: Rt } = {}
local Damaged: Util.Signal<DamageEvent> = Util.signal()
local KOd: Util.Signal<KOEvent> = Util.signal()
CombatService.Damaged = Damaged   -- RaidService/SafeService/RideService interrupt + knock-off
CombatService.KO = KOd            -- RangerService (KO bounty), RideService (ride home), RaidService (raid item)

------------------------------------------------------------------ hooks (set by higher layers)
-- Bandit KO in the city (TravelService): teleport to The Hollow as KORespawn. Default: town respawn as Civilian.
CombatService.banditRespawn = function(player: Player, pos: Vector3)
	CritterService.setTeam(player, "Civilian")
	CombatService.respawnAt(player, "RespawnPoint", pos)
end
-- Den door respawn in The Hollow (DenService). nil = TunnelArrival.
CombatService.denDoorCFrame = function(_player: Player): CFrame?
	return nil
end

local function rt(player: Player): Rt
	local r = runtime[player]
	if not r then
		r = { ready = {}, boltChargeAt = 0, balloons = 3, balloonRefillAt = 0, shieldUntil = 0, koBy = {} }
		runtime[player] = r
	end
	return r :: Rt
end

------------------------------------------------------------------ health
-- Species max health (C13): Squirrel 85 ... Red Panda 115. Never sold, never levelled.
function CombatService.maxHealth(player: Player): number
	return Formulas.speciesMaxHealth(player:GetAttribute("Species") :: any)
end

function CombatService.health(player: Player): number
	return Util.numAttr(player, "Health", CombatService.maxHealth(player))
end

local function setHealth(player: Player, hp: number)
	Util.setAttr(player, "Health", math.clamp(math.floor(hp + 0.5), 0, CombatService.maxHealth(player)))
end

function CombatService.restore(player: Player)
	local maxHp = CombatService.maxHealth(player)
	Util.setAttr(player, "MaxHealth", maxHp)
	setHealth(player, maxHp)
end

------------------------------------------------------------------ rules
local BLOCKED_ATTACKER = { KO = true, InPen = true, Traveling = true, Bubbled = true, Hidden = true }
local BLOCKED_TARGET = { KO = true, InPen = true, Traveling = true, Hidden = true, Immune = true }

-- nil = attacker may damage target right now (positions from the server).
function CombatService.hitError(attacker: Player, target: Player): Types.ErrorCode?
	if attacker == target then
		return "NotEligible"
	end
	local aRoot, tRoot = Util.getRoot(attacker), Util.getRoot(target)
	if not aRoot or not tRoot then
		return "Unavailable"
	end
	if BLOCKED_ATTACKER[Util.strAttr(attacker, "CritterState", "Free")] then
		return "WrongState"
	end
	if BLOCKED_TARGET[Util.strAttr(target, "CritterState", "Free")] then
		return "WrongState"
	end
	if CritterService.isNewbie(attacker) or CritterService.isNewbie(target) then
		return "NotEligible"
	end
	if Util.sameCrew(attacker, target) then
		return "WrongTeam"
	end
	if Status.isProtected(target, tRoot.Position, Constants.SPAWN_PROTECT_RADIUS) then
		return "NotEligible"
	end
	if Util.isHollow(aRoot.Position) or Util.isHollow(tRoot.Position) then
		-- The Hollow: owners, crews and raiders are all Bandits; anyone in the Burrow Ring can be KO'd.
		local inRing = Util.inTagged("BurrowRing", aRoot.Position) ~= nil and Util.inTagged("BurrowRing", tRoot.Position) ~= nil
		local inHub = Util.inTagged("HollowSafeZone", aRoot.Position) ~= nil or Util.inTagged("HollowSafeZone", tRoot.Position) ~= nil
		return if inRing and not inHub then nil else "NoCombatZone"
	end
	local ta, tt = Util.team(attacker), Util.team(target)
	if ta == "Civilian" then
		return "WrongTeam"
	elseif ta == "Ranger" and tt ~= "Bandit" then
		return "WrongTeam"
	end
	if Util.inNoCombat(aRoot.Position) or Util.inNoCombat(tRoot.Position) then
		return "NoCombatZone"
	end
	return nil
end

local function exclusion(attacker: Player): { Instance }
	local list: { Instance } = { PickupService.runtimeFolder() }
	if attacker.Character then
		table.insert(list, attacker.Character)
	end
	return list
end

local function losClear(_attacker: Player, from: Vector3, to: Vector3): boolean
	local exclude = Util.characters()
	table.insert(exclude, PickupService.runtimeFolder())
	return Util.losClear(from, to, exclude)
end

------------------------------------------------------------------ damage / KO
local function notifyHit(attacker: Player?, target: Player, power: Types.PowerId, amount: number, pos: Vector3)
	local payload: Types.HitPayload = {
		attackerUserId = if attacker then attacker.UserId else 0, targetUserId = target.UserId,
		power = power, amount = amount, position = pos,
	}
	local ev = Remotes.unreliable("NotifyHit")
	for _, plr in Players:GetPlayers() do
		local r = Util.getRoot(plr)
		if r and (r.Position - pos).Magnitude <= Constants.EFFECT_RANGE then
			Util.fireClient(ev, plr, payload)
		end
	end
end

function CombatService.respawnAt(player: Player, tag: string, near: Vector3)
	local spot = Util.nearestTagged(tag, near, math.huge)
	local cf = spot and Util.pivotOf(spot)
	if cf then
		MovementService.teleport(player, cf + Vector3.new(0, 3, 0))
		Status.protect(player, cf.Position, Constants.IFRAMES, Constants.SPAWN_PROTECT_TIME)
	else
		Status.protect(player, near, Constants.IFRAMES, Constants.SPAWN_PROTECT_TIME)
	end
end

local function koFarmed(victim: Player, attacker: Player?): boolean
	if not attacker then
		return false
	end
	local r = rt(victim)
	local now = Util.now()
	local list = r.koBy[attacker.UserId] or {}
	local kept: { number } = {}
	for _, t in list do
		if now - t <= Constants.KO_FARM_WINDOW then
			table.insert(kept, t)
		end
	end
	table.insert(kept, now)
	r.koBy[attacker.UserId] = kept
	return #kept > Constants.KO_FARM_MAX
end

local function knockOut(victim: Player, attacker: Player?)
	local root = Util.getRoot(victim)
	local pos = if root then root.Position else Vector3.zero
	local team = Util.team(victim)
	local inHollow = Util.isHollow(pos)
	local now = Util.now()
	setHealth(victim, 0)
	CritterService.setKO(victim, now + Constants.KO_DIZZY)
	local bounty = HeatService.bountyOf(victim)
	local dropped = 0
	if team == "Bandit" and not inHollow then
		dropped = PickupService.dropAll(victim, pos)   -- grabbable by any Bandit for 20 s
		HeatService.reset(victim)
	end
	local farmed = koFarmed(victim, attacker)
	if attacker and not farmed and Util.team(attacker) == "Bandit" then
		local gain = Constants.HEAT_GAIN
		HeatService.add(attacker, if team == "Ranger" then gain.KORanger elseif team == "Civilian" then gain.KOCivilian else gain.KOBandit)
	end
	Util.effect("ko_dizzy", pos, victim.UserId)
	TelemetryService.log("KO", { victim = victim.UserId, by = if attacker then attacker.UserId else 0, team = team })
	KOd.fire({ victim = victim, attacker = attacker, team = team, position = pos, dropped = dropped, farmed = farmed, inHollow = inHollow, bounty = bounty })

	-- A Bandit without an unlocked den respawns in town (TravelService.koRespawn), so tell the client "Town".
	local profile = DataService.get(victim)
	local hasDen = profile ~= nil and profile.permanent.denUnlocked == true
	local respawnKind: Types.RespawnKind = if inHollow then "Den" elseif team == "Ranger" then "RangerHQ"
		elseif team == "Bandit" and hasDen then "Den" else "Town"
	local wait = if team == "Ranger" and not inHollow then Constants.RANGER_RESPAWN else Constants.KO_DIZZY
	local payload: Types.KOPayload = {
		byUserId = if attacker then attacker.UserId else 0, dropped = dropped, respawnAt = now + wait, respawnKind = respawnKind,
	}
	Util.fireClient(Remotes.event("NotifyKO"), victim, payload)

	task.delay(wait, function()
		if not victim.Parent then
			return
		end
		CritterService.setKO(victim, 0)
		CombatService.restore(victim)
		if inHollow then
			local cf = CombatService.denDoorCFrame(victim)
			if cf then
				MovementService.teleport(victim, cf)
				-- Den-door protection: no damage within 12 studs of the door for 10 s.
				Status.protect(victim, cf.Position, Constants.IFRAMES, Constants.SPAWN_PROTECT_TIME)
			else
				CombatService.respawnAt(victim, "TunnelArrival", pos)
			end
		elseif team == "Bandit" then
			CombatService.banditRespawn(victim, pos)
		elseif team == "Ranger" then
			CombatService.respawnAt(victim, "RangerHQ", pos)
		else
			CombatService.respawnAt(victim, "RespawnPoint", pos)
		end
	end)
end

-- Server-only damage entry point. Returns the damage applied.
function CombatService.damage(attacker: Player?, target: Player, amount: number, power: Types.PowerId, at: Vector3?): number
	local tRoot = Util.getRoot(target)
	if not tRoot or amount <= 0 or CombatService.health(target) <= 0 then
		return 0
	end
	local r = rt(target)
	local dmg = amount
	if attacker and Util.now() < r.shieldUntil then
		local aRoot = Util.getRoot(attacker)
		if aRoot then
			local toAttacker = (aRoot.Position - tRoot.Position) * Vector3.new(1, 0, 1)
			if toAttacker.Magnitude > 0.01 and tRoot.CFrame.LookVector:Dot(toAttacker.Unit) >= math.cos(math.rad(Constants.MELEE_CONE_DEG / 2)) then
				-- ShieldBlock = the active shield's block fraction x rarity/level, capped (GadgetService.statsFor)
				local def = Gadgets.Types.BubbleWrapShield
				local block = Util.numAttr(target, "ShieldBlock", (def.blockFraction or 0.6) * Util.numAttr(target, "ShieldMult", 1))
				dmg *= 1 - math.min(block, Gadgets.Levels.MaxBlockFraction)
			end
		end
	end
	dmg = math.max(math.floor(dmg + 0.5), 1)
	local hp = CombatService.health(target) - dmg
	Status.noteDamaged(target, dmg)
	Status.noteCombat(target, attacker)   -- "in combat" window (BoundaryService swim-out rule, HUD tag)
	if attacker then
		Status.noteDealt(attacker)
		Status.noteCombat(attacker, target)
	end
	notifyHit(attacker, target, power, dmg, at or tRoot.Position)
	Damaged.fire({ victim = target, attacker = attacker, amount = dmg, power = power })
	if hp <= 0 then
		knockOut(target, attacker)
	else
		setHealth(target, hp)
	end
	return dmg
end

------------------------------------------------------------------ targeting
-- Best valid target within range + slack, inside the cone of the attacker's facing, with LOS.
local function meleeTarget(attacker: Player, range: number, hint: Player?): Player?
	local aRoot = Util.getRoot(attacker)
	if not aRoot then
		return nil
	end
	local look = aRoot.CFrame.LookVector * Vector3.new(1, 0, 1)
	local minDot = math.cos(math.rad(Constants.MELEE_CONE_DEG / 2))
	local function ok(target: Player): number?
		local tRoot = Util.getRoot(target)
		if not tRoot or CombatService.hitError(attacker, target) ~= nil then
			return nil
		end
		local d = tRoot.Position - aRoot.Position
		local dist = d.Magnitude
		if dist > range + Constants.RANGE_SLACK then
			return nil
		end
		local flat = d * Vector3.new(1, 0, 1)
		if flat.Magnitude > 1 and look.Magnitude > 0.01 and look.Unit:Dot(flat.Unit) < minDot then
			return nil
		end
		if not losClear(attacker, aRoot.Position, tRoot.Position) then
			return nil
		end
		return dist
	end
	if hint and ok(hint) then
		return hint
	end
	local best: Player? = nil
	local bestDist = math.huge
	for _, other in Actor.all() do
		local d = ok(other)
		if d and d < bestDist then
			best, bestDist = other, d
		end
	end
	return best
end

local function knockback(attacker: Player, target: Player, studs: number)
	local aRoot, tRoot = Util.getRoot(attacker), Util.getRoot(target)
	if not aRoot or not tRoot or studs <= 0 or CombatService.health(target) <= 0 then
		return
	end
	local dir = (tRoot.Position - aRoot.Position) * Vector3.new(1, 0, 1)
	if dir.Magnitude < 0.01 then
		return
	end
	MovementService.teleport(target, tRoot.CFrame + dir.Unit * studs)
end

-- Server-simulated projectile. onHit(target, position) runs for the first valid character hit.
local function projectile(attacker: Player, origin: Vector3, dir: Vector3, range: number, speed: number,
	onHit: (Player?, Vector3) -> ())
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = exclusion(attacker)
	params.RespectCanCollide = true
	local traveled = 0
	local pos = origin
	while traveled < range do
		local dt = RunService.Heartbeat:Wait()
		local step = math.min(speed * dt, range - traveled)
		local hit = workspace:Spherecast(pos, PROJECTILE_RADIUS, dir * step, params)
		if hit then
			local model = hit.Instance:FindFirstAncestorOfClass("Model")
			local target = model and Actor.fromCharacter(model)
			if target and CombatService.hitError(attacker, target) == nil then
				onHit(target, hit.Position)
			else
				onHit(nil, hit.Position)
			end
			return
		end
		pos += dir * step
		traveled += step
	end
	onHit(nil, pos)
end

------------------------------------------------------------------ powers
local function onCooldown(player: Player, key: string, cd: number): boolean
	local r = rt(player)
	local now = Util.now()
	if now < (r.ready[key] or 0) then
		return true
	end
	r.ready[key] = now + cd
	return false
end

local function equippedGadget(player: Player): Types.GadgetItem?
	local p = DataService.get(player)
	if not p then
		return nil
	end
	for _, g in p.season.gadgets.items do
		if g.gid == p.season.gadgets.equipped then
			return g
		end
	end
	return nil
end

local function doSwipe(player: Player, hint: Player?)
	local def = Powers.PawSwipe
	if onCooldown(player, "PawSwipe", def.cooldown) then
		return
	end
	local root = Util.getRoot(player)
	if root then
		Util.effect("paw_swipe", root.Position, player.UserId)
	end
	local target = meleeTarget(player, def.range, hint)
	if target then
		CombatService.damage(player, target, def.damage, "PawSwipe")
		knockback(player, target, def.knockback or 0)
	end
end

local function doDash(player: Player)
	local def = Powers.ChargeDash
	if Util.boolAttr(player, "CarryingCrate", false) then
		return   -- no dash while holding a crate
	end
	if onCooldown(player, "ChargeDash", def.cooldown) then
		return
	end
	local root = Util.getRoot(player)
	if not root then
		return
	end
	Util.effect("dash_windup", root.Position, player.UserId)
	task.delay(Constants.DASH_WINDUP, function()
		if not player.Parent or Util.strAttr(player, "CritterState", "Free") == "KO" then
			return
		end
		MovementService.setBoost(player, Constants.DASH_DISTANCE / Constants.DASH_TIME, Constants.DASH_TIME)
		local t0 = os.clock()
		local hitDone = false
		while os.clock() - t0 < Constants.DASH_TIME + 0.1 and not hitDone do
			RunService.Heartbeat:Wait()
			local aRoot = Util.getRoot(player)
			if not aRoot then
				return
			end
			for _, other in Actor.all() do
				local oRoot = Util.getRoot(other)
				if oRoot and other ~= player and (oRoot.Position - aRoot.Position).Magnitude <= Constants.DASH_HIT_RADIUS
					and CombatService.hitError(player, other) == nil then
					CombatService.damage(player, other, def.damage, "ChargeDash")   -- first contact only
					hitDone = true
					break
				end
			end
		end
	end)
end

local function doBolt(player: Player, dir: Vector3, phase: Types.AttackPhase?)
	local def = Powers.EnergyBolt
	local r = rt(player)
	local now = Util.now()
	if phase == "Tap" then
		r.boltChargeAt = now
		return
	end
	local held = now - r.boltChargeAt
	r.boltChargeAt = 0
	if held < (def.hold or 0.4) - Constants.HOLD_SLACK or held > 10 then
		return
	end
	if onCooldown(player, "EnergyBolt", def.cooldown) then
		return
	end
	local root = Util.getRoot(player)
	if not root then
		return
	end
	local origin = root.Position + Vector3.new(0, 1.5, 0)
	Util.effect("energy_bolt", origin, player.UserId)
	task.spawn(projectile, player, origin, dir, def.range, def.speed or 80, function(target: Player?, at: Vector3)
		if target then
			CombatService.damage(player, target, def.damage, "EnergyBolt", at)
		else
			Util.effect("bolt_fizzle", at, player.UserId)
		end
	end)
end

local function doGadget(player: Player, dir: Vector3, hint: Player?)
	local g = equippedGadget(player)
	if not g then
		return
	end
	local def, dmgMult, cdMult, blockFraction = GadgetService.statsFor(player, g)
	if not def then
		return
	end
	local r = rt(player)
	local now = Util.now()
	if def.shape == "Thrown" then
		if r.balloons <= 0 then
			if now < r.balloonRefillAt then
				return
			end
			r.balloons = def.ammo or 3
		end
	end
	if onCooldown(player, "Gadget", def.cooldown * cdMult) then
		return
	end
	local root = Util.getRoot(player)
	if not root then
		return
	end
	local damage = def.damage * dmgMult
	Util.effect("gadget_" .. g.type, root.Position, player.UserId)
	if def.shape == "Shield" then
		r.shieldUntil = now + (def.blockTime or 3)
		player:SetAttribute("ShieldMult", dmgMult)
		player:SetAttribute("ShieldBlock", blockFraction)
		player:SetAttribute("ShieldUntil", r.shieldUntil)
		return
	elseif def.shape == "Melee" then
		local target = meleeTarget(player, def.range, hint)
		if target then
			CombatService.damage(player, target, damage, "Gadget")
			knockback(player, target, def.knockback or 0)
		end
		return
	end
	if def.shape == "Thrown" then
		r.balloons -= 1
		if r.balloons <= 0 then
			r.balloonRefillAt = now + (def.refill or 8)
		end
	end
	local origin = root.Position + Vector3.new(0, 1.5, 0)
	task.spawn(projectile, player, origin, dir, def.range, def.speed or 80, function(target: Player?, at: Vector3)
		local victims: { Player } = {}
		if def.splash then
			for _, other in Actor.all() do
				local oRoot = Util.getRoot(other)
				if oRoot and (oRoot.Position - at).Magnitude <= def.splash and CombatService.hitError(player, other) == nil then
					table.insert(victims, other)
				end
			end
		elseif target then
			table.insert(victims, target)
		end
		for _, v in victims do
			CombatService.damage(player, v, damage, "Gadget", at)
			if def.slowMult and def.slowTime then
				MovementService.setSlow(v, def.slowMult, def.slowTime)
			end
		end
	end)
end

local function handleAttack(player: Player, payload: Types.AttackPayload)
	local state = Util.strAttr(player, "CritterState", "Free")
	if BLOCKED_ATTACKER[state] or CombatService.health(player) <= 0 then
		return
	end
	local root = Util.getRoot(player)
	if not root then
		return
	end
	-- Civilians never attack, anywhere (there are no Civilians in The Hollow).
	if Util.team(player) == "Civilian" then
		RemoteGuard.strike(player, "CivilianAttack")
		return
	end
	if CritterService.isNewbie(player) then
		return
	end
	local mounted = Util.strAttr(player, "RideId", "") ~= ""
	if mounted and payload.power ~= "EnergyBolt" then
		return   -- only Energy Bolt from a ride
	end
	Status.endProtection(player)   -- i-frames / spawn protection end early when you attack
	if payload.power == "PawSwipe" then
		doSwipe(player, payload.target)
	elseif payload.power == "ChargeDash" then
		doDash(player)
	elseif payload.power == "EnergyBolt" then
		doBolt(player, payload.direction, payload.phase)
	elseif payload.power == "Gadget" then
		doGadget(player, payload.direction, payload.target)
	end
end

------------------------------------------------------------------ lifecycle
function CombatService.init()
	PickupService.onResume = function(player: Player, pos: Vector3)
		Status.protect(player, pos, 0, 5)   -- resumed carry: 5 s spawn protection
	end

	RemoteGuard.onEvent("RequestAttack", function(v: any): Types.AttackPayload?
		if type(v) ~= "table" then
			return nil
		end
		local power = RemoteGuard.V.enum(v.power, { "PawSwipe", "ChargeDash", "EnergyBolt", "Gadget" })
		local dir = RemoteGuard.V.dir(v.direction)
		if not power or not dir then
			return nil
		end
		local target: Player? = nil
		if v.target ~= nil then
			target = RemoteGuard.V.player(v.target)
			if not target then
				return nil
			end
		end
		local phase: Types.AttackPhase? = nil
		if v.phase ~= nil then
			local ph = RemoteGuard.V.enum(v.phase, { "Tap", "Release" })
			if not ph then
				return nil
			end
			phase = ph :: any
		end
		return { power = power :: any, direction = dir, target = target, phase = phase }
	end, handleAttack)

	DataService.ProfileLoaded.connect(function(player: Player)
		CombatService.restore(player)
		local root = Util.getRoot(player)
		if root then
			Status.protect(player, root.Position, Constants.IFRAMES, Constants.SPAWN_PROTECT_TIME)
		end
	end)
	local function hookCharacter(player: Player)
		player.CharacterAdded:Connect(function()
			if DataService.isLoaded(player) and Util.strAttr(player, "CritterState", "Free") ~= "KO" then
				CombatService.restore(player)
			end
		end)
	end
	Players.PlayerAdded:Connect(hookCharacter)
	for _, player in Players:GetPlayers() do
		hookCharacter(player)
	end
	Players.PlayerRemoving:Connect(function(player: Player)
		runtime[player] = nil
		for _, r in runtime do
			r.koBy[player.UserId] = nil
		end
	end)
end

function CombatService.start()
	-- Regen: 5/s after 6 s without taking damage.
	task.spawn(function()
		while true do
			local dt = task.wait(0.5)
			for _, player in DataService.loadedPlayers() do
				-- Species swap (C13): keep MaxHealth in step with the species, health scaled to the same fraction.
				local maxHp = CombatService.maxHealth(player)
				local shown = Util.numAttr(player, "MaxHealth", 0)
				if shown > 0 and shown ~= maxHp then
					local frac = CombatService.health(player) / shown
					Util.setAttr(player, "MaxHealth", maxHp)
					Util.setAttr(player, "Health", math.clamp(math.floor(frac * maxHp + 0.5), 0, maxHp))
				end
				local hp = CombatService.health(player)
				if hp > 0 and hp < maxHp and Status.sinceDamaged(player) >= Constants.REGEN_DELAY then
					setHealth(player, hp + Constants.REGEN_PER_S * dt)
				end
			end
		end
	end)
end

return CombatService
