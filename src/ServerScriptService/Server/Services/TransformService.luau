--!strict
-- TransformService (owner feedback #2 C7, 2026-12-06): hold to transform Civilian -> Bandit (and Bandit ->
-- Civilian under the old bandana-down rules). Replaces the instant Snack Bandana toggle for real players
-- (CritterService parks RequestToggleBandana for them; bots keep it).
--
-- Server-timed, so it can't be sped up:
--   client RequestTransform { action = "start" }  -> server records its own start time (holds[player])
--   client RequestTransform { action = "cancel" } -> hold dropped (key / button released early)
--   server tick (Config/Transform.TickSeconds) cancels when the rules break (CritterService.transformCheck: KO,
--     Pen, travel, bubble, left the city, carrying / heist zone / not calm for the way back), on damage taken
--     after the start, or on moving more than MaxMoveStuds (0 = off); completes only when
--     server now - start >= HoldSeconds with no cancel in between.
--   complete -> CritterService.transformCommit (shared 5 s cooldown, setTeam -> outfit swap via the Team
--     attribute listener = CritterRig.setOutfit(model, "Bandit"), HeatService onBanditStart) + Util.effect
--     "transform_bandit" / "transform_civilian" (VfxController; the owning client also plays the clip).
-- Player attributes (read-only for clients, HUD hold circle):
--   TransformEndsAt (server time, 0 = no hold running), TransformStartedAt (server time), TransformTo ("Bandit" |
--   "Civilian").
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Transform = require(ReplicatedStorage.Shared.Config.Transform)
local Util = require(script.Parent.Parent.Util)
local Status = require(script.Parent.Parent.Status)
local RemoteGuard = require(script.Parent.RemoteGuard)
local CritterService = require(script.Parent.CritterService)

local TransformService = {}

type Hold = { startedAt: number, endsAt: number, up: boolean, origin: Vector3 }
type Payload = { action: string }

local holds: { [Player]: Hold } = {}

local function clearAttrs(player: Player)
	Util.setAttr(player, "TransformEndsAt", 0)
end

local function cancel(player: Player, toast: string?)
	if not holds[player] then
		return
	end
	holds[player] = nil
	clearAttrs(player)
	if toast then
		Util.toast(player, toast)
	end
end

local function start(player: Player)
	if holds[player] then
		return
	end
	local team = Util.team(player)
	local up = team == "Civilian"
	if not up and (team ~= "Bandit" or Transform.BackHoldSeconds <= 0) then
		return
	end
	local ok, code = CritterService.transformCheck(player, up)
	if not ok then
		if code then
			Util.toast(player, code)
		end
		clearAttrs(player)
		return
	end
	local root = Util.getRoot(player)
	if not root then
		return
	end
	local now = Util.now()
	local dur = if up then Transform.HoldSeconds else Transform.BackHoldSeconds
	holds[player] = { startedAt = now, endsAt = now + dur, up = up, origin = root.Position }
	player:SetAttribute("TransformStartedAt", now)
	player:SetAttribute("TransformTo", if up then "Bandit" else "Civilian")
	player:SetAttribute("TransformEndsAt", now + dur)
end

local function complete(player: Player, h: Hold)
	holds[player] = nil
	clearAttrs(player)
	if not CritterService.transformCommit(player, h.up) then
		return
	end
	local root = Util.getRoot(player)
	if root then
		Util.effect(if h.up then "transform_bandit" else "transform_civilian", root.Position, player.UserId)
	end
end

local function tick()
	local now = Util.now()
	for player, h in holds do
		if not player.Parent then
			holds[player] = nil
			continue
		end
		local ok, code = CritterService.transformCheck(player, h.up)
		if not ok then
			cancel(player, code)
			continue
		end
		if Transform.CancelOnDamage and Status.sinceDamaged(player) < now - h.startedAt then
			cancel(player, "transform_interrupted")
			continue
		end
		if Transform.MaxMoveStuds > 0 then
			local root = Util.getRoot(player)
			if not root or (root.Position - h.origin).Magnitude > Transform.MaxMoveStuds then
				cancel(player, nil)
				continue
			end
		end
		if now >= h.endsAt then
			complete(player, h)
		end
	end
end

-- Other services (CombatService KO, travel) may call this to drop a running hold immediately.
function TransformService.cancel(player: Player)
	cancel(player, nil)
end

function TransformService.isHolding(player: Player): boolean
	return holds[player] ~= nil
end

function TransformService.init()
	RemoteGuard.onEvent("RequestTransform", function(v: any): Payload?
		if type(v) ~= "table" then
			return nil
		end
		local action = RemoteGuard.V.enum(v.action, { "start", "cancel" })
		if not action then
			return nil
		end
		return { action = action }
	end, function(player: Player, payload: Payload)
		if payload.action == "start" then
			start(player)
		else
			cancel(player, nil)
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		holds[player] = nil
	end)
end

function TransformService.start()
	local acc = 0
	RunService.Heartbeat:Connect(function(dt: number)
		if next(holds) == nil then
			acc = 0
			return
		end
		acc += dt
		if acc < Transform.TickSeconds then
			return
		end
		acc = 0
		tick()
	end)
end

return TransformService
