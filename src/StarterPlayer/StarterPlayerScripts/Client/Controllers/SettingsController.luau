--!strict
-- SettingsController: Settings modal with the Reduced Motion toggle -> RequestSaveSettings.
-- Reduced motion is mirrored to the client-local player attribute "LocalReducedMotion" (CONTRACTS §4:
-- client attributes are prefixed Local and never read by the server); UiTheme.isReducedMotion() reads it.
--
-- ScreenGui "Settings" (Enabled false, DisplayOrder 31, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   Dim (TextButton, full screen, black 1 -> 0.45; tap = close)
--   Window (Frame, AnchorPoint .5,.5, Size {1.1,0},{0.6,0} RelativeYY, UIAspectRatioConstraint 1.8) -> Bounce (UIScale)
--     Panel (panel_wood, Slice)  Header (header_plank + "SETTINGS")  Close (close_button, 44 pt min, Menu.Back)
--     ReducedMotionRow (TextButton, whole row = hit target) -> Well (panel_inner), Label, Toggle (toggle_on/off)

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
local toggle: UiTheme.ToggleObj
local toggleRow: TextButton
local dim: TextButton
local bounce: UIScale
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
	player:SetAttribute("LocalSfxVolume", s.sfxVolume) -- UiSounds group volume
	if toggle then
		toggle.set(s.reducedMotion)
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
	UiTheme.modalClose(gui, dim, bounce, function()
		return not isOpen
	end)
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
	UiTheme.modalOpen(gui, dim, bounce)
	closeMenu = InputController.pushMenu({
		back = SettingsController.close,
		confirm = function()
			if GuiService.SelectedObject == toggleRow then
				SettingsController.setReducedMotion(not SettingsController.isReducedMotion())
			end
		end,
	})
	if UserInputService.GamepadEnabled then
		GuiService.SelectedObject = toggleRow
	end
end

function SettingsController.init()
	gui = UiTheme.screenGui("Settings", 31)
	gui.Enabled = false

	dim = create("TextButton", {
		Name = "Dim",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 1,
		Text = "",
		AutoButtonColor = false,
		Selectable = false,
		Parent = gui,
	})
	dim.Activated:Connect(SettingsController.close)

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.53),
		Size = UDim2.fromScale(1.1, 0.6),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1.8, Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	UiTheme.Header("SETTINGS", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.01),
		Size = UDim2.fromScale(0.56, 0.2),
		ZIndex = 5,
		Parent = window,
	}, 24)
	local close = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.97, 0.05),
		Size = UDim2.fromScale(0.22, 0.22),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = window,
	}, SettingsController.close)
	UiTheme.minTouch(close)
	InputController.bindMenuButton("Back", close :: any)

	-- The whole row is the hit target (>= 44 pt); the toggle sprite shows the state.
	local row: TextButton = create("TextButton", {
		Name = "ReducedMotionRow",
		BackgroundTransparency = 1,
		Text = "",
		AutoButtonColor = false,
		Position = UDim2.fromScale(0.08, 0.3),
		Size = UDim2.fromScale(0.84, 0.26),
		Parent = window,
	})
	UiTheme.Inset({ Name = "Well", Size = UDim2.fromScale(1, 1), Parent = row })
	UiTheme.text({
		Name = "Label",
		Position = UDim2.fromScale(0.06, 0.1),
		Size = UDim2.fromScale(0.6, 0.8),
		Text = "Reduced motion\nLess shake, flashes and pops",
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 2,
		Parent = row,
	}, { size = 14, font = UiTheme.BodyFont, color = C.Cream })
	toggle = UiTheme.Toggle(false, {
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.fromScale(0.95, 0.5),
		Size = UDim2.fromScale(0.26, 0.62),
		ZIndex = 2,
		Parent = row,
	}, function(on: boolean)
		SettingsController.setReducedMotion(on)
	end)
	UiTheme.attachPress(row, nil, nil, {})
	row.Activated:Connect(function()
		SettingsController.setReducedMotion(not SettingsController.isReducedMotion())
	end)
	toggleRow = row

	-- PC shift lock (owner 2026-12-07): same switch as tapping Alt. Client-only, not saved.
	if UserInputService.KeyboardEnabled then
		local ShoulderCameraController = require(Controllers.ShoulderCameraController)
		local slRow: TextButton = create("TextButton", {
			Name = "ShiftLockRow",
			BackgroundTransparency = 1,
			Text = "",
			AutoButtonColor = false,
			Position = UDim2.fromScale(0.08, 0.6),
			Size = UDim2.fromScale(0.84, 0.26),
			Parent = window,
		})
		UiTheme.Inset({ Name = "Well", Size = UDim2.fromScale(1, 1), Parent = slRow })
		UiTheme.text({
			Name = "Label",
			Position = UDim2.fromScale(0.06, 0.1),
			Size = UDim2.fromScale(0.6, 0.8),
			Text = "Shift lock (Alt)\nMouse steers the camera",
			TextXAlignment = Enum.TextXAlignment.Left,
			ZIndex = 2,
			Parent = slRow,
		}, { size = 14, font = UiTheme.BodyFont, color = C.Cream })
		local slToggle = UiTheme.Toggle(ShoulderCameraController.isShiftLock(), {
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.fromScale(0.95, 0.5),
			Size = UDim2.fromScale(0.26, 0.62),
			ZIndex = 2,
			Parent = slRow,
		}, function(on: boolean)
			ShoulderCameraController.setShiftLock(on)
		end)
		UiTheme.attachPress(slRow, nil, nil, {})
		slRow.Activated:Connect(function()
			ShoulderCameraController.setShiftLock(not ShoulderCameraController.isShiftLock())
		end)
		player:GetAttributeChangedSignal("LocalShiftLock"):Connect(function()
			slToggle.set(ShoulderCameraController.isShiftLock())
		end)
	end

	-- Sync the local attribute whenever saved settings arrive (snapshot or delta).
	DataController.onChanged(function(path, _value)
		if DataController.touches(path, { "permanent", "settings" }) then
			applyLocal(currentSettings())
		end
	end)
	applyLocal(currentSettings())
end

return SettingsController
