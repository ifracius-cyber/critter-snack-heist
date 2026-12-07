--!strict
-- TransformController (owner feedback #2 C7, 2026-12-06): client side of hold-to-transform.
--   Input: InputController's Critter action "Transform" (F / ButtonL1 / on-screen "Bandit" button) calls
--   TransformController.began() / ended(). We only send intents: RequestTransform { action = "start" | "cancel" }.
--   The server (TransformService) owns the timer and decides; this module never changes Team itself.
--   Progress for the HUD circle: server attributes TransformStartedAt / TransformEndsAt once the server has
--   accepted the hold, a local estimate for the first round trip. Capped below 1 until the Team actually flips.
--   Feel: local charge VFX on the critter while held (VfxController charge "Transform", paw glow + rising motes);
--   on NotifyEffect "transform_bandit" / "transform_civilian" for this player the owning client plays the transform
--   clip (Config/Transform.Clip, replicates through the client-owned Animator). Everyone sees the burst VFX
--   (VfxController effect defs).
-- Runtime instances: none (the HUD circle lives in HudController).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Controllers = script.Parent
local Net = require(Controllers.Net)
local VfxController = require(Controllers.VfxController)
local CritterController = require(Controllers.CritterController)
local ToastController = require(Controllers.ToastController)
local Transform = require(ReplicatedStorage.Shared.Config.Transform)
local PlaceRole = require(ReplicatedStorage.Shared.PlaceRole)

local player = Players.LocalPlayer

local TransformController = {}

local holding = false
local localStart = 0         -- os.clock() of the local press
local localDur = 0
local serverDropped = false  -- the server cancelled this hold: stay empty until the key is released
local chargeHandle = 0
local doneAt = 0             -- os.clock() of the last completion (HUD pop)
local ACK_TIMEOUT = 0.75     -- s of local-only fill before the server's TransformEndsAt must have arrived

local function stopCharge()
	if chargeHandle ~= 0 then
		VfxController.endCharge(chargeHandle)
		chargeHandle = 0
	end
end

-- Whether the hold can mean anything right now (HUD shows the circle, touch shows the button).
function TransformController.available(): boolean
	if PlaceRole.kind ~= "City" or player:GetAttribute("Role") == "Ranger" then
		return false
	end
	local team = player:GetAttribute("Team")
	if team == "Civilian" then
		return true
	end
	return team == "Bandit" and Transform.BackHoldSeconds > 0
end

-- Feedback #3 Bandit lock: a Bandit can't go back until they leave the place or get KO'd (server attribute
-- BanditLocked, set and enforced by CritterService). The HUD circle and the touch button show "Locked".
function TransformController.locked(): boolean
	return player:GetAttribute("Team") == "Bandit" and player:GetAttribute("BanditLocked") == true
end

-- "Bandit" or "Civilian": what a hold started now turns you into.
function TransformController.target(): string
	return if player:GetAttribute("Team") == "Bandit" then "Civilian" else "Bandit"
end

function TransformController.began()
	if holding or not TransformController.available() then
		return
	end
	if TransformController.locked() then
		ToastController.showCode("bandit_locked") -- the server would refuse too; say why right away
		return
	end
	local st = player:GetAttribute("CritterState")
	if st == "KO" or st == "InPen" or st == "Traveling" or st == "Bubbled" then
		return
	end
	holding = true
	serverDropped = false
	localStart = os.clock()
	localDur = if player:GetAttribute("Team") == "Bandit" then Transform.BackHoldSeconds else Transform.HoldSeconds
	Net.fire("RequestTransform", { action = "start" })
	stopCharge()
	chargeHandle = VfxController.beginCharge(player.UserId, "Transform")
end

function TransformController.ended()
	if not holding then
		return
	end
	holding = false
	stopCharge()
	Net.fire("RequestTransform", { action = "cancel" })
end

function TransformController.isHolding(): boolean
	return holding and not serverDropped
end

-- 0..1 fill for the HUD circle. Purely cosmetic.
function TransformController.progress(): number
	if not holding or serverDropped then
		return 0
	end
	local endsAt = tonumber(player:GetAttribute("TransformEndsAt")) or 0
	local startedAt = tonumber(player:GetAttribute("TransformStartedAt")) or 0
	if endsAt > 0 and endsAt > startedAt then
		local f = (workspace:GetServerTimeNow() - startedAt) / (endsAt - startedAt)
		return math.clamp(f, 0, 0.98)
	end
	local held = os.clock() - localStart
	if localDur <= 0 or held > ACK_TIMEOUT then
		return 0 -- no server ack yet: it refused (rules / cooldown, toast explains) or the ack is very late
	end
	return math.clamp(held / localDur, 0, 0.98)
end

-- Seconds since the last completed transform (HUD pop), or math.huge.
function TransformController.sinceDone(): number
	return if doneAt > 0 then os.clock() - doneAt else math.huge
end

function TransformController.init()
	Net.preload({ "RequestTransform" })
	local wasRunning = false
	player:GetAttributeChangedSignal("TransformEndsAt"):Connect(function()
		local running = (tonumber(player:GetAttribute("TransformEndsAt")) or 0) > 0
		if wasRunning and not running and holding then
			-- server cancelled (rules / damage / KO) or completed; either way the fill restarts only on a new press
			serverDropped = true
			stopCharge()
		end
		wasRunning = running
	end)
	player:GetAttributeChangedSignal("Team"):Connect(function()
		if holding then
			holding = false
			stopCharge()
		end
	end)
	Net.on("NotifyEffect", function(payload: any)
		if type(payload) ~= "table" or payload.userId ~= player.UserId then
			return
		end
		if payload.effect == "transform_bandit" or payload.effect == "transform_civilian" then
			doneAt = os.clock()
			-- TODO(rigger-animator): dedicated transform clip; Config/Transform.Clip reuses "cheer" for now.
			CritterController.play(Transform.Clip, false)
		end
	end)
end

return TransformController
