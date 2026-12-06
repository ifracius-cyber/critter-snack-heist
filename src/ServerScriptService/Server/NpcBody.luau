--!strict
-- NpcBody: the ONE place that builds a townsfolk body from an appearance id (Config/Civilians.Appearances).
-- Blender critter bodies are being made; when ServerStorage.NpcBodies.<appearanceId> exists (Model with Humanoid +
-- HumanoidRootPart as PrimaryPart, R15-style Motor6Ds named LeftShoulder / RightShoulder for the paws-up pose) it is
-- cloned. Otherwise the current placeholder rig is built (R15 from a HumanoidDescription + small welded bits), the
-- same look as bot players. Bodies never collide with players, never take physics impulses from them, and stream
-- atomically.
local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Civilians = require(ReplicatedStorage.Shared.Config.Civilians)
local CritterAnim = require(ReplicatedStorage.Shared.CritterAnim)
local CritterRig = require(script.Parent.CritterRig)

local NpcBody = {}

local function weldPart(parent: BasePart, size: Vector3, offset: CFrame, color: Color3, name: string,
	shape: Enum.PartType?): BasePart
	local part = Instance.new("Part")
	part.Name = name
	part.Size = size
	part.Shape = shape or Enum.PartType.Block
	part.Color = color
	part.Material = Enum.Material.SmoothPlastic
	part.CanCollide, part.CanQuery, part.CanTouch, part.Massless = false, false, false, true
	part.CFrame = parent.CFrame * offset
	local weld = Instance.new("WeldConstraint")
	weld.Part0, weld.Part1 = parent, part
	weld.Parent = part
	part.Parent = parent.Parent
	return part
end

local function placeholder(look: Civilians.Appearance): Model?
	local desc = Instance.new("HumanoidDescription")
	desc.HeadColor = look.main
	desc.TorsoColor = look.outfitColor
	desc.LeftArmColor, desc.RightArmColor = look.main, look.main
	desc.LeftLegColor, desc.RightLegColor = look.accent, look.accent
	local ok, result = pcall(function(): Model
		return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
	end)
	if not ok or not result then
		warn("[NpcBody] could not build a placeholder rig: " .. tostring(result))
		return nil
	end
	local model = result :: Model
	local head = model:FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		for _, sx in { -1, 1 } do
			weldPart(head, Vector3.new(0.45, 0.6, 0.2), CFrame.new(sx * 0.42, 0.62, 0) * CFrame.Angles(0, 0, sx * -0.3), look.accent, "Ear")
		end
		weldPart(head, Vector3.new(0.4, 0.3, 0.35), CFrame.new(0, -0.1, -0.62), look.accent, "Snout")
		if look.outfit == "ChefHat" then
			weldPart(head, Vector3.new(1.0, 0.9, 1.0), CFrame.new(0, 0.95, 0), look.outfitColor, "ChefHat")
		elseif look.outfit == "Cap" then
			weldPart(head, Vector3.new(1.25, 0.3, 1.4), CFrame.new(0, 0.62, -0.1), look.outfitColor, "Cap")
		end
	end
	local torso = model:FindFirstChild("UpperTorso")
	if torso and torso:IsA("BasePart") and (look.outfit == "Apron" or look.outfit == "Vest") then
		weldPart(torso, Vector3.new(1.6, 1.4, 0.1), CFrame.new(0, -0.2, -0.55), look.outfitColor, look.outfit)
	end
	local lower = model:FindFirstChild("LowerTorso")
	if lower and lower:IsA("BasePart") then
		weldPart(lower, Vector3.new(0.35, 0.35, 1.3), CFrame.new(0, 0, 0.8) * CFrame.Angles(0.5, 0, 0), look.accent, "Tail")
	end
	return model
end

-- Builds an NPC body for appearanceId (falls back to the first tenant look). Not parented.
function NpcBody.build(appearanceId: string, name: string): Model?
	local model: Model? = nil
	local lib = ServerStorage:FindFirstChild("NpcBodies")
	local src = lib and lib:FindFirstChild(appearanceId)
	local look = Civilians.Appearances[appearanceId] or Civilians.Appearances[Civilians.TenantLooks[1]]
	-- 1) Blender critter (fixed role: the other outfits are stripped), 2) per-id override, 3) placeholder rig.
	local critter = CritterRig.build(look.species, look.role, name, false)
	if critter then
		model = critter
	elseif src and src:IsA("Model") and src:FindFirstChildOfClass("Humanoid") then
		model = src:Clone()
	else
		model = placeholder(look)
	end
	if not model then
		return nil
	end
	local m = model :: Model
	m.Name = name
	m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	m:SetAttribute("AppearanceId", appearanceId)
	local hum = m:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	hum.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	hum.BreakJointsOnDeath = false
	hum:SetStateEnabled(Enum.HumanoidStateType.Dead, false)
	hum:SetStateEnabled(Enum.HumanoidStateType.FallingDown, false)
	hum:SetStateEnabled(Enum.HumanoidStateType.Ragdoll, false)
	hum:SetStateEnabled(Enum.HumanoidStateType.Climbing, false)
	hum:SetStateEnabled(Enum.HumanoidStateType.Swimming, false)
	-- Light physics: limbs never collide; players can't shove them around.
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanTouch = false
			if d.Name ~= "HumanoidRootPart" then
				d.CanCollide = false
				d.Massless = true
			end
		end
	end
	return m
end

------------------------------------------------------------------ paws-up pose (animation placeholder)
-- Raises both arms by rotating the shoulder joint's rest pose (replicates from the server): Motor6D.C0, or for
-- AnimationConstraint rigs (current R15 default) the torso-side Attachment0.CFrame. Blender rigs keep the same
-- joint names; swap for a real "PawsUp" AnimationTrack later.
local ARM_UP = CFrame.Angles(math.rad(170), 0, 0)

local function rest(inst: Instance, prop: string): CFrame
	local base = inst:GetAttribute("PawsBase")
	if typeof(base) ~= "CFrame" then
		base = (inst :: any)[prop]
		inst:SetAttribute("PawsBase", base)
	end
	return base :: CFrame
end

-- Shared Animator wrapper per NPC body (locomotion, work loops, paws up). Placeholder rigs get default walk/idle.
local anims: { [Model]: any } = setmetatable({}, { __mode = "k" }) :: any
function NpcBody.anim(model: Model): CritterAnim.Anim?
	local a = anims[model]
	if not a then
		a = CritterAnim.new(model)
		anims[model] = a
		model.Destroying:Once(function()
			anims[model] = nil
		end)
	end
	return a
end

function NpcBody.setPawsUp(model: Model, on: boolean)
	-- Blender critters: the authored "Paws up!" clip (species variant first) + surprised / worried face.
	if CritterAnim.isCritter(model) then
		local a = NpcBody.anim(model)
		if a and a:track("paws_up") then
			if on then
				a:play("paws_up", 0.15, true)
				a:play("face_surprised", 0.1)
				task.delay(0.8, function()
					if model:GetAttribute("PawsUp") then
						a:play("face_worried", 0.2, true)
					end
				end)
			else
				a:stop("paws_up", 0.25)
				a:stop("face_worried", 0.25)
				a:stop("face_surprised", 0.1)
			end
			model:SetAttribute("PawsUp", on)
			return
		end
	end
	for _, jointName in { "LeftShoulder", "RightShoulder" } do
		local sx = if jointName == "LeftShoulder" then 1 else -1
		local tilt = ARM_UP * CFrame.Angles(0, 0, math.rad(12 * sx))
		for _, joint in model:GetDescendants() do
			if joint.Name ~= jointName then
				continue
			end
			if joint:IsA("Motor6D") then
				local base = rest(joint, "C0")
				joint.C0 = if on then base * tilt else base
			elseif joint:IsA("AnimationConstraint") then
				local att = joint.Attachment0
				if att then
					local base = rest(att, "CFrame")
					att.CFrame = if on then base * tilt else base
				end
			end
		end
	end
	model:SetAttribute("PawsUp", on)
end

return NpcBody
