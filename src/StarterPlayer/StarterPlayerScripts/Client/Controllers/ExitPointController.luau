--!strict
-- ExitPointController (owner feedback #2 C10, CONTRACTS §8k): the small destination picker shown while standing in
-- an Exit Point. The server detects entry and sends the options (NotifyExitPoint); this file only draws them and
-- sends RequestExitTravel {exitId, dest}. Every rule (carrying, den unlocked, cooldown, team) is server-side; greyed
-- rows show the server's reason.
--
-- ScreenGui "ExitPicker" (Enabled false, DisplayOrder 35, ResetOnSpawn false)
--   Window (Frame, centre, RelativeYY, AR 0.95, max 460 x 480) -> Bounce (UIScale)
--     Panel (panel_wood)  Header (header_plank, exit name)  Close (close_button, Menu.Back)
--     Hint (TextLabel)  Well (panel_inner) -> List (ScrollingFrame) -> Row_<dest> (Frame)
--        -> Button (gold_m / disabled, destination label)  Sub (TextLabel: where it is, or the reason it's greyed)
-- Wood + gold sprites only; no UIGradient, no TextScaled. Opens on "Enter", closes on "Leave", travel or X.
-- Closing with X keeps it shut until you step out of that exit.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)
local InputController = require(Controllers.InputController)
local ToastController = require(Controllers.ToastController)
local ExitPoints = require(ReplicatedStorage.Shared.Config.ExitPoints)
local RangerShift = require(ReplicatedStorage.Shared.Config.RangerShift)

local _player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local ExitPointController = {}

local gui: ScreenGui
local bounce: UIScale
local header: UiTheme.HeaderObj
local list: ScrollingFrame
local hint: TextLabel
local isOpen = false
local busy = false
local closeMenu: (() -> ())? = nil
local currentExit: string? = nil
local dismissedExit: string? = nil
local firstButton: ImageButton? = nil
local armed: string? = nil -- a "warn" row (Ranger: leaving ends the shift) tapped once, waiting for the confirm tap

local function clearRows()
	for _, child in list:GetChildren() do
		if child:IsA("Frame") then
			child:Destroy()
		end
	end
	firstButton = nil
	armed = nil
end

local function travel(exitId: string, dest: string)
	if busy then
		return
	end
	busy = true
	hint.Text = "Off you go..."
	local ok, res = Net.invoke("RequestExitTravel", { exitId = exitId, dest = dest })
	busy = false
	if ok and type(res) == "table" and res.ok == true then
		local d = ExitPoints.Destinations[dest]
		ToastController.show(("Heading to %s!"):format(if d then d.label else dest), C.Gold)
		ExitPointController.close()
		return
	end
	hint.Text = "Pick where to go"
	if ok and type(res) == "table" and type(res.err) == "string" then
		ToastController.showCode(res.err)
	end
end

local function buildRows(exitId: string, options: { ExitPoints.ExitOption })
	clearRows()
	for i, o in options do
		local row: Frame = create("Frame", {
			Name = "Row_" .. o.id,
			BackgroundTransparency = 1,
			Size = UDim2.new(1, 0, 0, 62),
			LayoutOrder = i,
			Parent = list,
		})
		local btnRef: any
		local btn = UiTheme.Button({
			style = "gold_m",
			text = o.label,
			textSize = 14, -- 17 truncated in play-test; labels stay short (Config/ExitPoints)
			props = {
				Position = UDim2.fromScale(0.02, 0.06),
				Size = UDim2.fromScale(0.54, 0.88),
				Parent = row,
			},
			onClick = function()
				if o.enabled and o.warn and armed ~= o.id then
					armed = o.id   -- first tap: warn, second tap goes
					hint.Text = o.warn
					btnRef.setText(RangerShift.ExitConfirm)
					ToastController.show(o.warn, C.Gold)
				elseif o.enabled then
					travel(exitId, o.id)
				elseif o.reason then
					ToastController.show(o.reason, C.Gold)
				end
			end,
		})
		btnRef = btn
		btn.setEnabled(o.enabled)
		UiTheme.minTouch(btn.button)
		if o.enabled and not firstButton then
			firstButton = btn.button
		end
		UiTheme.text({
			Name = "Sub",
			Position = UDim2.fromScale(0.58, 0.02),
			Size = UDim2.fromScale(0.41, 0.96),
			TextTruncate = Enum.TextTruncate.None,
			Text = if o.enabled then o.sub else (o.reason or "Not right now"),
			TextWrapped = true,
			Parent = row,
		}, {
			size = 12,
			font = UiTheme.BodyFont,
			color = if o.enabled then C.Cream else C.CreamLip,
			stroke = 1,
			align = Enum.TextXAlignment.Left,
		})
	end
	local warnText: string? = nil
	for _, o in options do
		warnText = warnText or o.warn
	end
	hint.Text = if #options == 0 then "Nowhere to go from here" else (warnText or "Pick where to go")
end

function ExitPointController.close()
	if not isOpen then
		return
	end
	isOpen = false
	gui.Enabled = false
	if closeMenu then
		closeMenu()
		closeMenu = nil
	end
	if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(gui) then
		GuiService.SelectedObject = nil
	end
end

local function open(title: string)
	header.title.setText(string.upper(title))
	if isOpen then
		return
	end
	isOpen = true
	gui.Enabled = true
	bounce.Scale = 1
	if not UiTheme.isReducedMotion() then
		bounce.Scale = 0.9
		UiTheme.punch(bounce, 1.04)
	end
	UiTheme.Sounds.play("open")
	closeMenu = InputController.pushMenu({
		back = function()
			dismissedExit = currentExit
			ExitPointController.close()
		end,
	})
	if UserInputService.GamepadEnabled and firstButton then
		GuiService.SelectedObject = firstButton
	end
end

local function onNotify(msg: any)
	if type(msg) ~= "table" or type(msg.exitId) ~= "string" then
		return
	end
	local exitId = msg.exitId :: string
	if msg.phase == "Leave" then
		if currentExit == exitId then
			currentExit = nil
			ExitPointController.close()
		end
		if dismissedExit == exitId then
			dismissedExit = nil
		end
		return
	end
	if msg.phase ~= "Enter" or type(msg.options) ~= "table" then
		return
	end
	if currentExit ~= exitId then
		dismissedExit = nil
	end
	currentExit = exitId
	buildRows(exitId, msg.options :: { ExitPoints.ExitOption })
	if dismissedExit == exitId then
		return   -- closed with X: stay shut until the player steps out
	end
	open(if type(msg.title) == "string" then msg.title else "Exit")
end

function ExitPointController.isOpen(): boolean
	return isOpen
end

function ExitPointController.init()
	gui = UiTheme.screenGui("ExitPicker", 35)
	gui.Enabled = false

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.52),
		Size = UDim2.fromScale(0.68, 0.72),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 0.95, Parent = window })
	create("UISizeConstraint", { MaxSize = Vector2.new(460, 484), Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	header = UiTheme.Header("TRAVEL", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.02),
		Size = UDim2.fromScale(0.78, 0.14),
		ZIndex = 5,
		Parent = window,
	}, 19) -- 22 overflowed "HOLLOW CROSSROADS" in play-test
	local closeBtn = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.96, 0.05),
		Size = UDim2.fromScale(0.15, 0.15),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = window,
	}, function()
		dismissedExit = currentExit
		ExitPointController.close()
	end)
	UiTheme.minTouch(closeBtn)
	hint = UiTheme.text({
		Name = "Hint",
		Position = UDim2.fromScale(0.06, 0.11),
		Size = UDim2.fromScale(0.88, 0.07),
		Text = "Pick where to go",
		Parent = window,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.Gold, stroke = 1 })
	local well = UiTheme.Inset({
		Name = "Well",
		Position = UDim2.fromScale(0.05, 0.2),
		Size = UDim2.fromScale(0.9, 0.74),
		Parent = window,
	})
	list = create("ScrollingFrame", {
		Name = "List",
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromScale(0.03, 0.03),
		Size = UDim2.fromScale(0.94, 0.94),
		CanvasSize = UDim2.new(),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ScrollBarThickness = 6,
		ScrollBarImageColor3 = C.WoodLight,
		ZIndex = 2,
		Parent = well,
	})
	create("UIListLayout", { SortOrder = Enum.SortOrder.LayoutOrder, Padding = UDim.new(0, 4), Parent = list })

	Net.on("NotifyExitPoint", onNotify)
end

return ExitPointController
