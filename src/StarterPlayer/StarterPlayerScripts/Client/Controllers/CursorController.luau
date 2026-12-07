--!strict
-- CursorController (owner feedback #3, 2026-12-07): a tiny centred ring cursor, both places, every device.
-- The screen centre is the aim point of the over-the-shoulder camera (ShoulderCameraController) and of
-- InputController's aim ray on touch / gamepad, so the ring always marks what you are pointing at.
--  * Ring: hollow, ~7 px inside, flat white (slightly see-through) with a dark outline. Built from two flat
--    UIStrokes on a round Frame (no gradient, no sprite needed at this size). Same size on phones.
--  * PC: while the mouse is locked to the centre the OS cursor is hidden (UserInputService.MouseIconEnabled);
--    holding LeftAlt or opening a menu frees the mouse and shows the OS cursor again.
--  * Hidden while a menu is open or the critter is down (dead), so it never sits on top of a panel.
-- ScreenGui "Cursor" (DisplayOrder 5, IgnoreGuiInset true, ScreenInsets None: the true viewport centre)
--   Ring (Frame 7x7 px, centred) -> UICorner (1,0), Outline (UIStroke dark, 3 px), Inner (Frame) -> Fill (UIStroke white, 1.5 px)
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local InputController = require(Controllers.InputController)
local ShoulderCameraController = require(Controllers.ShoulderCameraController)
local CameraCfg = require(ReplicatedStorage.Shared.Config.Camera)

local player = Players.LocalPlayer
local create = UiTheme.create

local CursorController = {}

local RING_PX = 7
local WHITE = Color3.fromRGB(255, 255, 255)
local DARK = Color3.fromRGB(26, 26, 46) -- #1A1A2E, the outline colour of the playbook

local gui: ScreenGui
local ring: Frame

local function build()
	gui = UiTheme.screenGui("Cursor", 5)
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	ring = create("Frame", {
		Name = "Ring",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(RING_PX, RING_PX),
		BackgroundTransparency = 1,
		Active = false,
		Parent = gui,
	})
	create("UICorner", { CornerRadius = UDim.new(1, 0), Parent = ring })
	create("UIStroke", { Name = "Outline", Color = DARK, Thickness = 3, Transparency = 0.35, Parent = ring })
	local inner: Frame = create("Frame", {
		Name = "Inner",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = ring,
	})
	create("UICorner", { CornerRadius = UDim.new(1, 0), Parent = inner })
	create("UIStroke", { Name = "Fill", Color = WHITE, Thickness = 1.5, Transparency = 0.1, Parent = inner })
end

local function alive(): boolean
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	return hum ~= nil and hum.Health > 0
end

function CursorController.init()
	build()
	RunService:BindToRenderStep("CshCursor", Enum.RenderPriority.Camera.Value + 2, function()
		local show = not InputController.isMenuOpen() and alive()
			and (CameraCfg.FirstPerson or ShoulderCameraController.wantsRing())   -- shift lock off on PC: OS cursor only
		if ring.Visible ~= show then
			ring.Visible = show
		end
		-- OS cursor: hidden only while the shoulder camera has the mouse locked (parked first person: engine decides)
		if not CameraCfg.FirstPerson then
			local wantIcon = not ShoulderCameraController.isMouseLocked()
			if UserInputService.MouseIconEnabled ~= wantIcon then
				UserInputService.MouseIconEnabled = wantIcon
			end
		end
	end)
end

return CursorController
