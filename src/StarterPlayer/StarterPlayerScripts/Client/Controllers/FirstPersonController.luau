--!strict
-- FirstPersonController (owner feedback #2 B6, 2026-12-06): locked first person for everyone.
-- PARKED 2026-12-07 (feedback #3: third person, ShoulderCameraController). The own-paws part only runs when
-- Config/Camera.FirstPerson = true; the KO screen below still runs in third person.
-- The server sets Player.CameraMode = LockFirstPerson and Min/MaxZoom 0.5 (RoleService); this module only does
-- the local look:
--  * Own paws: Roblox's camera hides the whole character in first person (LocalTransparencyModifier = 1). Right
--    after the camera update we set the forearms + hands back to 0 so the critter's own paws show when an
--    animation brings them forward (grab, paw swipe, carry). Head, tail, upper arms and every outfit / prop piece
--    stay hidden so nothing blocks the view. Cheap: 4 property writes per frame, no new instances.
--  * KO screen (you can't see your own KO in first person): Lighting.KoDesaturate (ColorCorrectionEffect,
--    client-local) fades to a soft desaturated, slightly darker look, a flat dark frame border (4 solid Frames,
--    no gradient) and a ring of dizzy stars (flat glyph "star") circling slowly at the top of the screen.
--    Reduced motion: no fade or orbit (static stars). Nothing flashes or strobes.
--
-- ScreenGui "KoScreen" (DisplayOrder 24, just under FeedbackController's KoOverlay card, IgnoreGuiInset true,
--   Enabled only while CritterState = KO)
--   Border (Frame, full screen) -> Top / Bottom / Left / Right (Frame, Outline color, 0.55 transparency)
--   Stars (Frame, AnchorPoint (0.5,0.5), Position {0.5,0},{0.2,0}, Size {0.36,0},{0.12,0} RelativeYY)
--     Star1..5 (ImageLabel, flat glyph star, 0.05 H, back stars fainter)
-- Lighting.KoDesaturate (ColorCorrectionEffect, Enabled only while KO)
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local CameraCfg = require(game:GetService("ReplicatedStorage").Shared.Config.Camera)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local FirstPersonController = {}

-- Parts kept visible in first person (R15 names; critter templates use the same names, CritterRig contract).
local PAW_PARTS = { "LeftLowerArm", "LeftHand", "RightLowerArm", "RightHand" }
local FIRST_PERSON_AT = 0.5 -- head LocalTransparencyModifier above this = the camera is in first person

------------------------------------------------------------------ paws
local paws: { BasePart } = {}
local head: BasePart? = nil

local function bindCharacter(char: Model)
	table.clear(paws)
	head = nil
	task.spawn(function()
		local h = char:WaitForChild("Head", 10)
		if h and h:IsA("BasePart") and player.Character == char then
			head = h
		end
		for _, name in PAW_PARTS do
			local p = char:FindFirstChild(name)
			if p and p:IsA("BasePart") then
				table.insert(paws, p)
			end
		end
	end)
end

local function showPaws()
	local h = head
	if not h or not h.Parent then
		return
	end
	if h.LocalTransparencyModifier < FIRST_PERSON_AT then
		return
	end
	for _, p in paws do
		if p.LocalTransparencyModifier ~= 0 then
			p.LocalTransparencyModifier = 0
		end
	end
end

------------------------------------------------------------------ KO screen
local koGui: ScreenGui
local koStars: { ImageLabel } = {}
local cc: ColorCorrectionEffect
local koOn = false
local orbit = 0
local KO_LOOK: { [string]: any } = { Saturation = -0.55, Brightness = -0.04, Contrast = 0.05, TintColor = Color3.fromRGB(255, 246, 232) }
local CLEAR_LOOK: { [string]: any } = { Saturation = 0, Brightness = 0, Contrast = 0, TintColor = Color3.new(1, 1, 1) }

local function buildKoScreen()
	koGui = UiTheme.screenGui("KoScreen", 24)
	koGui.IgnoreGuiInset = true
	koGui.ScreenInsets = Enum.ScreenInsets.None
	koGui.Enabled = false
	local border: Frame = create("Frame", {
		Name = "Border",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		Parent = koGui,
	})
	local function edge(name: string, pos: UDim2, size: UDim2)
		create("Frame", {
			Name = name,
			Position = pos,
			Size = size,
			BackgroundColor3 = C.Outline,
			BackgroundTransparency = 0.55,
			BorderSizePixel = 0,
			Parent = border,
		})
	end
	edge("Top", UDim2.fromScale(0, 0), UDim2.fromScale(1, 0.07))
	edge("Bottom", UDim2.fromScale(0, 0.93), UDim2.fromScale(1, 0.07))
	edge("Left", UDim2.fromScale(0, 0.07), UDim2.fromScale(0.045, 0.86))
	edge("Right", UDim2.fromScale(0.955, 0.07), UDim2.fromScale(0.045, 0.86))
	local ring: Frame = create("Frame", {
		Name = "Stars",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.2),
		Size = UDim2.fromScale(0.36, 0.12),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = koGui,
	})
	for i = 1, 5 do
		local s = UiTheme.glyphImage("star", {
			Name = "Star" .. i,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Size = UDim2.fromScale(0.05 / 0.12, 0.05 / 0.12),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			Parent = ring,
		})
		table.insert(koStars, s)
	end
	cc = create("ColorCorrectionEffect", { Name = "KoDesaturate", Enabled = false, Parent = Lighting })
end

local function placeStars()
	local n = #koStars
	for i, s in koStars do
		local a = orbit + (i - 1) * (math.pi * 2 / n)
		-- ellipse: wide and flat, like stars circling above your head
		s.Position = UDim2.fromScale(0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a))
		s.ImageTransparency = 0.15 + 0.35 * (0.5 - 0.5 * math.sin(a)) -- stars "behind" are fainter (steady, no blink)
	end
end

local function setKo(on: boolean)
	if on == koOn then
		return
	end
	koOn = on
	local reduced = UiTheme.isReducedMotion()
	if on then
		koGui.Enabled = true
		cc.Enabled = true
		orbit = 0
		placeStars()
		if reduced then
			for k, v in KO_LOOK do
				(cc :: any)[k] = v
			end
		else
			TweenService:Create(cc, TweenInfo.new(0.4, Enum.EasingStyle.Quad), KO_LOOK):Play()
		end
	else
		koGui.Enabled = false
		if reduced then
			for k, v in CLEAR_LOOK do
				(cc :: any)[k] = v
			end
			cc.Enabled = false
		else
			local t = TweenService:Create(cc, TweenInfo.new(0.35, Enum.EasingStyle.Quad), CLEAR_LOOK)
			t.Completed:Once(function()
				if not koOn then
					cc.Enabled = false
				end
			end)
			t:Play()
		end
	end
end

------------------------------------------------------------------ init
function FirstPersonController.init()
	buildKoScreen()
	if CameraCfg.FirstPerson then
		player.CharacterAdded:Connect(bindCharacter)
		if player.Character then
			bindCharacter(player.Character)
		end
	end
	-- After the camera (Enum.RenderPriority.Camera) so its first-person hide runs first.
	RunService:BindToRenderStep("CshFirstPersonPaws", Enum.RenderPriority.Camera.Value + 1, function(dt: number)
		if CameraCfg.FirstPerson then
			showPaws()
		end
		if koOn and not UiTheme.isReducedMotion() then
			orbit += dt * 1.6
			placeStars()
		end
	end)
	local function refreshKo()
		setKo(player:GetAttribute("CritterState") == "KO")
	end
	player:GetAttributeChangedSignal("CritterState"):Connect(refreshKo)
	refreshKo()
end

return FirstPersonController
