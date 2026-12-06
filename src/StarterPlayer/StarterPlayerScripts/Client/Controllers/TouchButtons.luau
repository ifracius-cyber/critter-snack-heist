--!strict
-- TouchButtons: on-screen action buttons clustered around Roblox's touch jump button, each at 80 %
-- of the jump button's size (min 44 pt). One set per InputContext ("Critter", "Ranger"); only the
-- active role's set is visible, and only while the last input was touch.
-- Offset sizing is intentional here: the cluster is measured from the jump button's pixel size.
--
-- ScreenGui "TouchControls" (DisplayOrder 4, ResetOnSpawn false; ScreenInsets/IgnoreGuiInset copied
-- from PlayerGui.TouchGui so AbsolutePositions line up with the jump button)
--   ThemeLink (StyleLink)
--   Critter (Frame, full screen, transparent)  -> Grab, Drop, Scurry, Hide, Ping, Emote, Transform (TextButton;
--     Transform = hold, label "Bandit"/"Civilian", only visible while a transform is possible)
--   Ranger  (Frame, full screen, transparent)  -> Net, Bubble, Whistle, Sprint, Ping (TextButton)
--     each button: UICorner 0.5, UIStroke, Cooldown (Frame, dark, height = remaining fraction)

local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local TweenService = game:GetService("TweenService")

local UiTheme = require(script.Parent.UiTheme)

local player = Players.LocalPlayer
local create = UiTheme.create

local TouchButtons = {}

-- Slot offsets in units of jump-button size, from the jump button's centre (up/left of it).
local SLOTS: { Vector2 } = {
	Vector2.new(-1.3, 0.05),
	Vector2.new(-1.0, -1.0),
	Vector2.new(0.0, -1.35),
	Vector2.new(-2.35, 0.1),
	Vector2.new(-2.15, -1.05),
	Vector2.new(-1.15, -2.05),
	Vector2.new(-3.3, -0.55), -- 7: Transform (hold), left of the cluster, clear of the thumbstick
}

type Entry = { button: TextButton, cooldown: Frame, slot: number }

local gui: ScreenGui
local groups: { [string]: Frame } = {}
local entries: { [string]: { [string]: Entry } } = {}
local activeGroup: string? = nil
local menuHidden = false
local touchActive = UserInputService.TouchEnabled
local jumpButton: GuiObject? = nil

local function getGroup(ctxName: string): Frame
	local g = groups[ctxName]
	if not g then
		g = create("Frame", {
			Name = ctxName,
			Size = UDim2.fromScale(1, 1),
			BackgroundTransparency = 1,
			Visible = false,
			Parent = gui,
		})
		groups[ctxName] = g
	end
	return g
end

local function layout()
	if not gui then
		return
	end
	local screen = gui.AbsoluteSize
	local jumpSize: number
	local center: Vector2
	local jb = jumpButton
	if jb and jb.Parent then
		jumpSize = math.max(jb.AbsoluteSize.X, 50)
		center = jb.AbsolutePosition + jb.AbsoluteSize / 2
	else
		-- Approximation of Roblox's default jump button when TouchGui isn't available yet.
		local small = math.min(screen.X, screen.Y) <= 500
		jumpSize = if small then 70 else 120
		center = if small
			then Vector2.new(screen.X - 60, screen.Y - 55)
			else Vector2.new(screen.X - 110, screen.Y - 150)
	end
	local size = math.max(44, math.floor(jumpSize * 0.8))
	for _, group in entries do
		for _, e in group do
			local slot = SLOTS[e.slot] or SLOTS[1]
			local p = center + slot * jumpSize
			e.button.AnchorPoint = Vector2.new(0.5, 0.5)
			e.button.Size = UDim2.fromOffset(size, size)
			e.button.Position = UDim2.fromOffset(p.X, p.Y)
		end
	end
end

local function refreshVisibility()
	for name, g in groups do
		g.Visible = touchActive and not menuHidden and name == activeGroup
	end
end

local function findJumpButton()
	task.spawn(function()
		local playerGui = player:WaitForChild("PlayerGui")
		local touchGui = playerGui:WaitForChild("TouchGui", 30)
		if not touchGui then
			return
		end
		pcall(function()
			local tg = touchGui :: ScreenGui
			gui.ScreenInsets = tg.ScreenInsets
			gui.IgnoreGuiInset = tg.IgnoreGuiInset
		end)
		local frame = touchGui:WaitForChild("TouchControlFrame", 10)
		local jb = frame and frame:WaitForChild("JumpButton", 10)
		if jb and jb:IsA("GuiObject") then
			jumpButton = jb
			jb:GetPropertyChangedSignal("AbsolutePosition"):Connect(layout)
			jb:GetPropertyChangedSignal("AbsoluteSize"):Connect(layout)
		end
		layout()
	end)
end

function TouchButtons.init()
	gui = UiTheme.screenGui("TouchControls", 4)
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.IgnoreGuiInset = true
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(layout)
	UserInputService.LastInputTypeChanged:Connect(function(t: Enum.UserInputType)
		if t == Enum.UserInputType.Touch then
			touchActive = true
		elseif t == Enum.UserInputType.Keyboard or t == Enum.UserInputType.MouseButton1
			or t == Enum.UserInputType.Gamepad1 then
			touchActive = false
		end
		refreshVisibility()
	end)
	findJumpButton()
end

-- Creates (once) and returns the on-screen button for an action. `slot` indexes SLOTS.
function TouchButtons.create(ctxName: string, actionName: string, label: string, slot: number): TextButton
	entries[ctxName] = entries[ctxName] or {}
	local existing = entries[ctxName][actionName]
	if existing then
		return existing.button
	end
	local btn: TextButton = create("TextButton", {
		Name = actionName,
		Text = label,
		Size = UDim2.fromOffset(56, 56),
		Parent = getGroup(ctxName),
	})
	create("UIPadding", {
		PaddingTop = UDim.new(0.3, 0),
		PaddingBottom = UDim.new(0.3, 0),
		PaddingLeft = UDim.new(0.1, 0),
		PaddingRight = UDim.new(0.1, 0),
		Parent = btn,
	})
	UiTheme.styleButton(btn, if ctxName == "Ranger" then "Blue" else "Orange", UDim.new(0.5, 0))
	local cd: Frame = create("Frame", {
		Name = "Cooldown",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0, 1),
		Size = UDim2.fromScale(1, 0),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.45,
		ZIndex = 3,
		Parent = btn,
	})
	UiTheme.corner(cd, UDim.new(0.5, 0))
	entries[ctxName][actionName] = { button = btn, cooldown = cd, slot = slot }
	layout()
	return btn
end

function TouchButtons.get(ctxName: string, actionName: string): TextButton?
	local group = entries[ctxName]
	local e = group and group[actionName]
	return if e then e.button else nil
end

-- Show the set for a role ("Critter" / "Ranger"), or nil for none.
function TouchButtons.setActive(ctxName: string?)
	activeGroup = ctxName
	refreshVisibility()
end

-- Menus hide the cluster so it never sits over modal buttons.
function TouchButtons.setMenuHidden(hidden: boolean)
	menuHidden = hidden
	refreshVisibility()
end

-- Shows / hides one action's button inside its set (e.g. Transform only while a transform is possible).
function TouchButtons.setActionVisible(ctxName: string, actionName: string, visible: boolean)
	local group = entries[ctxName]
	local e = group and group[actionName]
	if e then
		e.button.Visible = visible
	end
end

-- Visual cooldown sweep (purely cosmetic; the server enforces real cooldowns).
function TouchButtons.setCooldown(ctxName: string, actionName: string, seconds: number)
	local group = entries[ctxName]
	local e = group and group[actionName]
	if not e or seconds <= 0 then
		return
	end
	e.cooldown.Size = UDim2.fromScale(1, 1)
	TweenService:Create(e.cooldown, TweenInfo.new(seconds, Enum.EasingStyle.Linear), { Size = UDim2.fromScale(1, 0) }):Play()
end

return TouchButtons
