--!strict
-- HoldUpController (CONTRACTS §8g): context action "Hold Up" (kid-safe, no damage).
-- Shown only while the local player is a Bandit facing a townsfolk body (workspace.RuntimeTownsfolk, IsTownsfolk)
-- within Config/HoldUp.Range and cone. Hold it: RequestHoldUp {phase="Begin", target=<Model>} and the Energy Bolt
-- charge glow plays on the paw (Trigger "powerCharge"); release: {phase="End"}. With Trigger "gadget" the server
-- also requires an equipped gadget of HoldUp.GadgetType.
-- Bindings (ContextActionService, touch button auto-created): H, gamepad ButtonR1, touch "Hold Up".
-- The server validates everything (range, cone, LOS, team, state, one holder per NPC).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ContextActionService = game:GetService("ContextActionService")

local Controllers = script.Parent
local Net = require(Controllers.Net)
local VfxController = require(Controllers.VfxController)
local HoldUp = require(ReplicatedStorage.Shared.Config.HoldUp)

local player = Players.LocalPlayer
local ACTION = "CSH_HoldUp"

local HoldUpController = {}

local bound = false
local candidate: Model? = nil
local holding: Model? = nil
local chargeHandle = 0
local chargeRefreshAt = 0

local function rootPart(): BasePart?
	local char = player.Character
	local r = char and char:FindFirstChild("HumanoidRootPart")
	return if r and r:IsA("BasePart") then r else nil
end

local function eligibleSelf(): boolean
	if not HoldUp.Enabled or player:GetAttribute("Team") ~= "Bandit" then
		return false
	end
	local st = player:GetAttribute("CritterState")
	if st ~= nil and st ~= "Free" then
		return false
	end
	-- Trigger "gadget": the equipped gadget lives in the profile snapshot, not an attribute; the server checks it
	-- (HoldUpService.gadgetOk) and the action simply does nothing without the right gadget.
	return true
end

local function findTarget(): Model?
	local root = rootPart()
	local folder = workspace:FindFirstChild("RuntimeTownsfolk")
	if not root or not folder then
		return nil
	end
	local look = Vector3.new(root.CFrame.LookVector.X, 0, root.CFrame.LookVector.Z)
	if look.Magnitude < 0.1 then
		return nil
	end
	look = look.Unit
	local cosMax = math.cos(math.rad(HoldUp.ConeDeg / 2))
	local best: Model? = nil
	local bestD = HoldUp.Range
	for _, m in folder:GetChildren() do
		if not m:IsA("Model") or m:GetAttribute("IsTownsfolk") ~= true then
			continue
		end
		local held = m:GetAttribute("HeldUp") == true and m:GetAttribute("HeldBy") ~= player.UserId
		local pp = m.PrimaryPart
		if held or not pp then
			continue
		end
		local d = pp.Position - root.Position
		local fd = Vector3.new(d.X, 0, d.Z)
		local dist = fd.Magnitude
		if dist <= bestD and dist > 0.5 and fd.Unit:Dot(look) >= cosMax then
			best, bestD = m, dist
		end
	end
	return best
end

local function stopCharge()
	if chargeHandle ~= 0 then
		VfxController.endCharge(chargeHandle)
		chargeHandle = 0
	end
end

local function release()
	if holding then
		holding = nil
		Net.fire("RequestHoldUp", { phase = "End" })
	end
	stopCharge()
end

local function onAction(_name: string, state: Enum.UserInputState, _input: InputObject): Enum.ContextActionResult?
	if state == Enum.UserInputState.Begin then
		local target = candidate
		if target and eligibleSelf() then
			holding = target
			Net.fire("RequestHoldUp", { phase = "Begin", target = target })
			stopCharge()
			chargeHandle = VfxController.beginCharge(player.UserId, "EnergyBolt")
			chargeRefreshAt = os.clock() + 3.5
		end
	elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
		release()
	end
	return Enum.ContextActionResult.Sink
end

local function setBound(on: boolean)
	if on == bound then
		return
	end
	bound = on
	if on then
		ContextActionService:BindActionAtPriority(ACTION, onAction, true, 1100, Enum.KeyCode.H, Enum.KeyCode.ButtonR1)
		ContextActionService:SetTitle(ACTION, "Hold Up")
		ContextActionService:SetPosition(ACTION, UDim2.new(1, -230, 1, -150))
	else
		ContextActionService:UnbindAction(ACTION)
		release()
	end
end

function HoldUpController.init()
	Net.preload({ "RequestHoldUp" })
	local acc = 0
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc < 0.15 then
			return
		end
		acc = 0
		if holding then
			-- keep the paw glow alive while held (VfxController auto-stops charges after 4 s)
			local h = holding :: Model
			local serverEnded = h:GetAttribute("HeldBy") ~= player.UserId and os.clock() > chargeRefreshAt - 3
			if not h.Parent or serverEnded then
				release()   -- refused / walked away / NPC went inside: drop the glow
			elseif os.clock() >= chargeRefreshAt then
				stopCharge()
				chargeHandle = VfxController.beginCharge(player.UserId, "EnergyBolt")
				chargeRefreshAt = os.clock() + 3.5
			end
			return
		end
		candidate = if eligibleSelf() then findTarget() else nil
		setBound(candidate ~= nil)
	end)
	player.CharacterAdded:Connect(function()
		release()
	end)
end

return HoldUpController
