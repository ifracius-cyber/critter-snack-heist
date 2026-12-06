--!strict
-- MovementService (CONTRACTS §7): WalkSpeed is computed only on the server from carry (SPEC §3.4),
-- team, ride (RideService sets the mounted top speed), Charge Dash / Sprint / Gallop boosts, gadget + trap slows,
-- knockback and freezes; plus a simple speed/teleport audit (v2: SPEC v0.4 §2.6, §3.8).
-- C13: species stats (Config/Critters.Stats via Formulas): walk speed x speed stat (critters and Rangers), carry load
-- measured against the species carry stat, Humanoid JumpPower/JumpHeight from the jump stat. Server-set only.
-- TODO(Q6): enable Server Authority for character movement once the exact property is pinned.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local TelemetryService = require(script.Parent.TelemetryService)

type MoveState = {
	boostSpeed: number, boostUntil: number,
	slowMult: number, slowUntil: number,
	frozenUntil: number,
	rideSpeed: number,
	recentMax: number, recentMaxUntil: number,
	lastPos: Vector3?, lastT: number, lastValid: CFrame?,
	exemptUntil: number, violations: { number },
}

local VIOLATIONS_TO_PULLBACK = 3
local VIOLATION_WINDOW = 5
local RECENT_MAX_HOLD = 1.5

local MovementService = {}
local states: { [Player]: MoveState } = {}

local function stateFor(player: Player): MoveState
	local st = states[player]
	if not st then
		st = {
			boostSpeed = 0, boostUntil = 0,
			slowMult = 1, slowUntil = 0,
			frozenUntil = 0,
			rideSpeed = 0,
			recentMax = Constants.DASH_DISTANCE / Constants.DASH_TIME, recentMaxUntil = os.clock() + 3,
			lastPos = nil, lastT = os.clock(), lastValid = nil,
			exemptUntil = os.clock() + 3, violations = {},
		}
		states[player] = st
	end
	return st :: MoveState
end

local function speciesOf(player: Player): string?
	local sp = player:GetAttribute("Species")
	return if type(sp) == "string" then sp else nil
end

local function computeSpeed(player: Player, st: MoveState, now: number): number
	local speed: number
	if st.rideSpeed > 0 then
		speed = st.rideSpeed
	elseif Util.strAttr(player, "Team", "Civilian") == "Ranger" then
		speed = Formulas.rangerWalkSpeed(speciesOf(player))
	else
		local p = DataService.get(player)
		local bagLevel = if p then p.season.den.bagLevel else 0
		speed = Formulas.walkSpeed(Util.numAttr(player, "CarryWeight", 0), bagLevel, speciesOf(player))
	end
	if now < st.boostUntil then
		speed = math.max(speed, st.boostSpeed)
	end
	if now < st.slowUntil then
		speed *= st.slowMult
	end
	if now < st.frozenUntil then
		speed = 0
	end
	return speed
end

function MovementService.refresh(player: Player)
	local hum = Util.getHumanoid(player)
	if not hum then
		return
	end
	local st = stateFor(player)
	local now = os.clock()
	local speed = computeSpeed(player, st, now)
	if speed >= st.recentMax or now > st.recentMaxUntil then
		st.recentMax = math.max(speed, Constants.MIN_WALK_SPEED)
		st.recentMaxUntil = now + RECENT_MAX_HOLD
	end
	if math.abs(hum.WalkSpeed - speed) > 0.01 then
		hum.WalkSpeed = speed
	end
	-- Species jump (C13). Both properties are set so it works whichever UseJumpPower the rig has.
	local power, height = Formulas.speciesJump(speciesOf(player))
	if math.abs(hum.JumpPower - power) > 0.01 then
		hum.JumpPower = power
	end
	if math.abs(hum.JumpHeight - height) > 0.01 then
		hum.JumpHeight = height
	end
end

-- Charge Dash (40 for 0.35 s) / Sprint (22 for 3 s) / Gallop. Absolute speed while active.
function MovementService.setBoost(player: Player, speed: number, duration: number)
	local st = stateFor(player)
	st.boostSpeed = speed
	st.boostUntil = os.clock() + duration
	MovementService.refresh(player)
end

-- Mounted ride top speed (0 = on foot). RideService owns the value (saddle fill + Robux clamp applied).
function MovementService.setRideSpeed(player: Player, speed: number)
	local st = stateFor(player)
	st.rideSpeed = math.max(speed, 0)
	st.exemptUntil = math.max(st.exemptUntil, os.clock() + 1)
	MovementService.refresh(player)
end

-- Trap / gadget slows (Sticky Honey 0.4 for 3 s, Sprinkler 0.7 for 4 s, Soggy 0.8 for 2 s, Jelly 0.6 for 2 s).
function MovementService.setSlow(player: Player, mult: number, duration: number)
	local st = stateFor(player)
	st.slowMult = mult
	st.slowUntil = os.clock() + duration
	MovementService.refresh(player)
end

-- Bubbled / hidden: speed 0 for `duration` seconds (0 clears).
function MovementService.setFrozen(player: Player, duration: number)
	local st = stateFor(player)
	st.frozenUntil = if duration > 0 then os.clock() + duration else 0
	MovementService.refresh(player)
end

-- Server-initiated move (Pen, exits, hide spots, Ranger push-out). Exempt from the audit briefly.
function MovementService.teleport(player: Player, cf: CFrame)
	local char = player.Character
	if not char then
		return
	end
	local st = stateFor(player)
	st.exemptUntil = os.clock() + 1.5
	st.lastValid = cf
	st.lastPos = cf.Position
	st.violations = {}
	char:PivotTo(cf)
end

-- Physics pushes (Sprinkler) that legitimately exceed walk speed.
function MovementService.exempt(player: Player, seconds: number)
	local st = stateFor(player)
	st.exemptUntil = math.max(st.exemptUntil, os.clock() + seconds)
end

local function audit(player: Player)
	local root = Util.getRoot(player)
	local st = stateFor(player)
	local now = os.clock()
	if not root then
		st.lastPos = nil
		return
	end
	local pos = root.Position
	local last = st.lastPos
	if last and now >= st.exemptUntil then
		local dt = now - st.lastT
		local flat = Vector3.new(pos.X - last.X, 0, pos.Z - last.Z).Magnitude
		local allowed = st.recentMax * dt * Constants.SPEED_AUDIT_TOLERANCE + Constants.SPEED_AUDIT_EXTRA
		if flat > allowed then
			table.insert(st.violations, now)
			while #st.violations > 0 and now - st.violations[1] > VIOLATION_WINDOW do
				table.remove(st.violations, 1)
			end
			if #st.violations >= VIOLATIONS_TO_PULLBACK then
				local valid = st.lastValid
				st.violations = {}
				RemoteGuard.strike(player, "SpeedAudit")
				TelemetryService.log("RubberBand", { userId = player.UserId, moved = flat, allowed = allowed })
				if valid and player.Character then
					MovementService.teleport(player, valid)
				end
				return
			end
		else
			st.lastValid = root.CFrame
		end
	elseif not last then
		st.lastValid = root.CFrame
	end
	st.lastPos = pos
	st.lastT = now
end

function MovementService.init()
	local function onCharacter(player: Player)
		local st = stateFor(player)
		st.exemptUntil = os.clock() + 3
		st.lastPos = nil
		st.violations = {}
		st.frozenUntil = 0
		task.defer(MovementService.refresh, player)
	end
	Players.PlayerAdded:Connect(function(player: Player)
		player.CharacterAdded:Connect(function()
			onCharacter(player)
		end)
	end)
	for _, player in Players:GetPlayers() do
		player.CharacterAdded:Connect(function()
			onCharacter(player)
		end)
	end
	Players.PlayerRemoving:Connect(function(player: Player)
		states[player] = nil
	end)
end

function MovementService.start()
	task.spawn(function()
		while true do
			task.wait(0.1)
			for _, player in Actor.all() do   -- bots too (slows / boosts expire); the audit below is players only
				MovementService.refresh(player)
			end
		end
	end)
	task.spawn(function()
		local interval = 1 / Constants.SPEED_AUDIT_HZ
		while true do
			task.wait(interval)
			for _, player in Players:GetPlayers() do
				audit(player)
			end
		end
	end)
end

return MovementService
