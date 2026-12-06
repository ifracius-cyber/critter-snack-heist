--!strict
-- SettingsController: Settings modal with the Reduced Motion toggle -> RequestSaveSettings.
-- Reduced motion is mirrored to the client-local player attribute "LocalReducedMotion" (CONTRACTS §4:
-- client attributes are prefixed Local and never read by the server); UiTheme.isReducedMotion() reads it.
--
-- ScreenGui "Settings" (Enabled false, DisplayOrder 31, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   ThemeLink (StyleLink)
--   Dim (TextButton, full screen, black 0.45; tap = close)
--   Window (Frame, AnchorPoint .5,.5, Size {0.5,0},{0.5,0}, UIAspectRatioConstraint 1.8, $PanelDark)
--     UIPadding  UICorner  UIStroke
--     Title (TextLabel "Settings", header style)
--     Close (TextButton "X", 44 pt min)                     -- also bound to Menu.Back
--     ReducedMotionRow (Frame) -> Label (TextLabel "Reduced motion"), Toggle (TextButton "On"/"Off")

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)
local DataController = require(Controllers.DataController)
local InputController = require(Controllers.InputController)
local Types = require(ReplicatedStorage.Shared.Types)

type Settings = Types.Settings

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local SettingsController = {}

local DEFAULTS: Settings = { reducedMotion = false, musicVolume = 0.6, sfxVolume = 0.8, showKeyHints = true }

local gui: ScreenGui
local toggle: TextButton
local isOpen = false
local closeMenu: (() -> ())? = nil

local function currentSettings(): Settings
	local raw = DataController.get({ "permanent", "settings" })
	local s: Settings = table.clone(DEFAULTS)
	if type(raw) == "table" then
		if type(raw.reducedMotion) == "boolean" then
			s.reducedMotion = raw.reducedMotion
		end
		if type(raw.musicVolume) == "number" then
			s.musicVolume = math.clamp(raw.musicVolume, 0, 1)
		end
		if type(raw.sfxVolume) == "number" then
			s.sfxVolume = math.clamp(raw.sfxVolume, 0, 1)
		end
		if type(raw.showKeyHints) == "boolean" then
			s.showKeyHints = raw.showKeyHints
		end
	end
	return s
end

local function applyLocal(s: Settings)
	player:SetAttribute("LocalReducedMotion", s.reducedMotion)
	if toggle then
		toggle.Text = if s.reducedMotion then "On" else "Off"
	end
end

function SettingsController.isReducedMotion(): boolean
	return currentSettings().reducedMotion
end

function SettingsController.setReducedMotion(on: boolean)
	local s = currentSettings()
	if s.reducedMotion == on then
		return
	end
	s.reducedMotion = on
	-- Preference only: update the mirror so UI reacts now; the server saves it.
	DataController.setLocal({ "permanent", "settings" }, s)
	applyLocal(s)
	Net.fire("RequestSaveSettings", { settings = s })
end

function SettingsController.close()
	if not isOpen then
		return
	end
	isOpen = false
	gui.Enabled = false
	if closeMenu then
		closeMenu()
		closeMenu = nil
	end
end

-- Player-initiated only (HUD button).
function SettingsController.open()
	if isOpen then
		return
	end
	isOpen = true
	applyLocal(currentSettings())
	gui.Enabled = true
	closeMenu = InputController.pushMenu({
		back = SettingsController.close,
		confirm = function()
			if GuiService.SelectedObject == toggle then
				SettingsController.setReducedMotion(not SettingsController.isReducedMotion())
			end
		end,
	})
	if UserInputService.GamepadEnabled then
		GuiService.SelectedObject = toggle
	end
end

function SettingsController.init()
	gui = UiTheme.screenGui("Settings", 31)
	gui.Enabled = false

	local dim: TextButton = create("TextButton", {
		Name = "Dim",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.45,
		Text = "",
		AutoButtonColor = false,
		Parent = gui,
	})
	dim.Activated:Connect(SettingsController.close)

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.5, 0.5),
		BackgroundColor3 = C.PanelDark,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1.8, Parent = window })
	UiTheme.corner(window, UDim.new(0.06, 0))
	UiTheme.stroke(window, 4)
	create("UIPadding", {
		PaddingTop = UDim.new(0.05, 0),
		PaddingBottom = UDim.new(0.05, 0),
		PaddingLeft = UDim.new(0.05, 0),
		PaddingRight = UDim.new(0.05, 0),
		Parent = window,
	})

	local title: TextLabel = create("TextLabel", {
		Name = "Title",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(0.6, 0.2),
		Text = "Settings",
		TextScaled = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		Parent = window,
	})
	UiTheme.styleHeader(title)

	local close: TextButton = create("TextButton", {
		Name = "Close",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.2, 0.2),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		Text = "X",
		TextScaled = true,
		Parent = window,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = close })
	UiTheme.minTouch(close)
	UiTheme.styleButton(close, "Panel")
	close.Activated:Connect(SettingsController.close)
	InputController.bindMenuButton("Back", close)

	local row: Frame = create("Frame", {
		Name = "ReducedMotionRow",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0, 0.35),
		Size = UDim2.fromScale(1, 0.22),
		Parent = window,
	})
	create("TextLabel", {
		Name = "Label",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(0.65, 1),
		Text = "Reduced motion (less shake, flashes and pops)",
		TextScaled = true,
		TextWrapped = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		FontFace = UiTheme.BodyFont,
		TextColor3 = C.Text,
		Parent = row,
	})
	toggle = create("TextButton", {
		Name = "Toggle",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.28, 1),
		Text = "Off",
		TextScaled = true,
		Parent = row,
	})
	create("UIPadding", { PaddingTop = UDim.new(0.2, 0), PaddingBottom = UDim.new(0.2, 0), Parent = toggle })
	UiTheme.minTouch(toggle)
	UiTheme.styleButton(toggle, "Blue")
	toggle.Activated:Connect(function()
		SettingsController.setReducedMotion(not SettingsController.isReducedMotion())
	end)

	-- Sync the local attribute whenever saved settings arrive (snapshot or delta).
	DataController.onChanged(function(path, _value)
		if DataController.touches(path, { "permanent", "settings" }) then
			applyLocal(currentSettings())
		end
	end)
	applyLocal(currentSettings())
end

return SettingsController
