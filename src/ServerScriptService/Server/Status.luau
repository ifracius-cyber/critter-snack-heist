--!strict
-- Per-player combat/protection status shared by several services without require cycles.
-- Mirrors the HUD-relevant parts to player attributes (IFramesUntil, SpawnProtectedUntil).
local Players = game:GetService("Players")

type St = {
	iframesUntil: number,
	spawnProtectedUntil: number,
	spawnPos: Vector3?,
	lastDamagedAt: number,
	lastDealtAt: number,
	recentDamage: { { t: number, amount: number } },
	combatUntil: number,
	lastFoe: Player?,
}

-- "In combat" window (BoundaryService swim-out rule): set on damage dealt/taken and Ranger chase/target.
local IN_COMBAT_WINDOW = 10

local Status = {}
local states: { [Player]: St } = {}

local function now(): number
	return workspace:GetServerTimeNow()
end

function Status.get(player: Player): St
	local s = states[player]
	if not s then
		s = {
			iframesUntil = 0, spawnProtectedUntil = 0, spawnPos = nil,
			lastDamagedAt = -math.huge, lastDealtAt = -math.huge, recentDamage = {},
			combatUntil = 0, lastFoe = nil,
		}
		states[player] = s
	end
	return s :: St
end

-- Respawn protection: i-frames for `iframes` s, plus spawn protection for `protect` s while within the radius of pos.
function Status.protect(player: Player, pos: Vector3, iframes: number, protect: number)
	local s = Status.get(player)
	local t = now()
	s.iframesUntil = t + iframes
	s.spawnProtectedUntil = t + protect
	s.spawnPos = pos
	player:SetAttribute("IFramesUntil", s.iframesUntil)
	player:SetAttribute("SpawnProtectedUntil", s.spawnProtectedUntil)
end

-- I-frames and spawn protection end early when the protected player attacks.
function Status.endProtection(player: Player)
	local s = Status.get(player)
	if s.iframesUntil > 0 or s.spawnProtectedUntil > 0 then
		s.iframesUntil = 0
		s.spawnProtectedUntil = 0
		player:SetAttribute("IFramesUntil", 0)
		player:SetAttribute("SpawnProtectedUntil", 0)
	end
end

function Status.isProtected(player: Player, pos: Vector3?, radius: number): boolean
	local s = Status.get(player)
	local t = now()
	if t < s.iframesUntil then
		return true
	end
	if t < s.spawnProtectedUntil then
		local sp = s.spawnPos
		if not sp or not pos then
			return true
		end
		return (pos - sp).Magnitude <= radius
	end
	return false
end

function Status.noteDamaged(player: Player, amount: number)
	local s = Status.get(player)
	local t = now()
	s.lastDamagedAt = t
	table.insert(s.recentDamage, { t = t, amount = amount })
	while #s.recentDamage > 0 and t - s.recentDamage[1].t > 5 do
		table.remove(s.recentDamage, 1)
	end
end

function Status.noteDealt(player: Player)
	Status.get(player).lastDealtAt = now()
end

-- Damage taken within the last `window` seconds.
function Status.damageWithin(player: Player, window: number): number
	local s = Status.get(player)
	local t = now()
	local sum = 0
	for _, d in s.recentDamage do
		if t - d.t <= window then
			sum += d.amount
		end
	end
	return sum
end

function Status.sinceCombat(player: Player): number
	local s = Status.get(player)
	return now() - math.max(s.lastDamagedAt, s.lastDealtAt)
end

-- Marks `player` in combat for IN_COMBAT_WINDOW s (foe = attacker / victim / chasing Ranger; credited on a swim-out).
-- Mirrors InCombatUntil (server time) for the HUD tag; the attribute is only rewritten when it moves by > 0.5 s.
function Status.noteCombat(player: Player, foe: Player?)
	local s = Status.get(player)
	local untilAt = now() + IN_COMBAT_WINDOW
	if foe and foe ~= player then
		s.lastFoe = foe
	end
	if untilAt - s.combatUntil > 0.5 then
		s.combatUntil = untilAt
		player:SetAttribute("InCombatUntil", untilAt)
	end
end

function Status.inCombat(player: Player): boolean
	return now() < Status.get(player).combatUntil
end

-- The foe of the current combat window (nil once it has expired or the foe left).
function Status.lastFoe(player: Player): Player?
	local s = Status.get(player)
	local foe = s.lastFoe
	if now() >= s.combatUntil or not foe or not foe.Parent then
		return nil
	end
	return foe
end

function Status.clearCombat(player: Player)
	local s = Status.get(player)
	s.combatUntil = 0
	s.lastFoe = nil
	player:SetAttribute("InCombatUntil", 0)
end

function Status.sinceDamaged(player: Player): number
	return now() - Status.get(player).lastDamagedAt
end

Players.PlayerRemoving:Connect(function(player: Player)
	states[player] = nil
end)

return Status
