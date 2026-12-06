--!strict
-- HudController: currency pills, carry meter, zone list, left button stack.
-- Reads server state only (snapshot mirror + player attributes); never writes game state.
--
-- ScreenGui "Hud" (ResetOnSpawn false, ScreenInsets CoreUISafeInsets, ZIndexBehavior Sibling)
--   ThemeLink (StyleLink)
--   TopBar (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.01,0}, Size {0.36,0},{0.07,0})
--     UIAspectRatioConstraint (6.5)  UIListLayout (Horizontal, centered, Padding 0.04)
--     CrumbsPill / GumdropsPill (Frame {0.48,0},{1,0}, $Panel, UICorner 0.5, UIStroke #1A1A2E)
--       UIScale "Punch"          -- 1 -> 1.15 -> 1 on gain
--       Icon (Frame, circle, $Crumb / $Gumdrop, UIAspectRatioConstraint 1)
--       Amount (TextLabel, header font, header stroke)
--       Pop (TextLabel "+N", hidden until a gain)
--   CarryMeter (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.095,0}, Size {0.26,0},{0.04,0})
--     UIAspectRatioConstraint (9)  UICorner  UIStroke
--     Fill (Frame, Size {ratio,0},{1,0}, $Gold -> $RobberOrange -> Danger near full)
--     Label (TextLabel "Bag 4 / 6 · 120 crumbs")
--   Zones (Frame, Position {0.01,0},{0.01,0}, Size {0.2,0},{0.17,0}, UIAspectRatioConstraint 2.6)
--     UIListLayout (Vertical, Padding 0.04)
--     Zone_<zoneId> (Frame {1,0},{0.3,0}, $PanelDark 0.2) -> Dot (state color), Label ("Bakery  Open 2:31")
--   LeftStack (Frame, Position {0.01,0},{0.28,0}, Size {0.07,0},{0.34,0}, UIAspectRatioConstraint 0.3)
--     UIListLayout (Vertical, Padding 0.05)
--     Shop / Den / Settings (TextButton {1,0},{0.3,0}, UIAspectRatioConstraint 1, UISizeConstraint 44 pt)
-- Bottom-left (thumbstick) and bottom-right (jump + action cluster) are left empty.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local CollectionService = game:GetService("CollectionService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local DataController = require(Controllers.DataController)
local Net = require(Controllers.Net)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local HudController = {}

local COUNT_TIME = 0.5
local CRUMB_PAYOUT_SOURCES: { [string]: boolean } = {
	Sell = true, FirstHaul = true, DenJar = true, DenIncomeAuto = true, RangerSalary = true,
	CatchBounty = true, ReturnBonus = true, PatrolBeacon = true, GoldenAssist = true,
	AdDouble = true, Leftovers = true,
}

type Pill = {
	frame: Frame,
	amount: TextLabel,
	pop: TextLabel,
	punch: UIScale,
	shown: number,
	target: number,
	token: number,
	popToken: number,
	initialized: boolean,
}

type ZoneRow = { frame: Frame, dot: Frame, label: TextLabel, name: string, state: string, nextStateAt: number }

local gui: ScreenGui
local crumbsPill: Pill
local gumdropsPill: Pill
local carryFrame: Frame
local carryFill: Frame
local carryLabel: TextLabel
local zonesFrame: Frame
local zones: { [string]: ZoneRow } = {}
local zoneOrder = 0
local buttons: { [string]: TextButton } = {}
local buttonCallbacks: { [string]: () -> () } = {}

------------------------------------------------------------------ helpers
local function formatNumber(n: number): string
	n = math.max(0, math.floor(n + 0.5))
	if n >= 1e6 then
		return string.format("%.1fM", n / 1e6)
	end
	local rev = string.reverse(tostring(n))
	local withCommas = string.gsub(rev, "(%d%d%d)", "%1,")
	local out = string.reverse(withCommas)
	if string.sub(out, 1, 1) == "," then
		out = string.sub(out, 2)
	end
	return out
end

local function formatClock(seconds: number): string
	seconds = math.max(0, math.ceil(seconds))
	return string.format("%d:%02d", seconds // 60, seconds % 60)
end

local function humanizeZone(zoneId: string): string
	local s = string.gsub(zoneId, "^zone_", "")
	s = string.gsub(s, "_", " ")
	return (string.gsub(s, "(%a)([%w]*)", function(a: string, b: string): string
		return string.upper(a) .. b
	end))
end

------------------------------------------------------------------ pills
local function makePill(name: string, iconColor: Color3, layoutOrder: number): Pill
	local frame: Frame = create("Frame", {
		Name = name,
		LayoutOrder = layoutOrder,
		Size = UDim2.fromScale(0.48, 1),
		BackgroundColor3 = C.Panel,
	})
	UiTheme.corner(frame, UDim.new(0.5, 0))
	UiTheme.stroke(frame, 3)
	local punch: UIScale = create("UIScale", { Name = "Punch", Scale = 1, Parent = frame })
	local icon: Frame = create("Frame", {
		Name = "Icon",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0.04, 0.5),
		Size = UDim2.fromScale(0.8, 0.8),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundColor3 = iconColor,
		Parent = frame,
	})
	UiTheme.corner(icon, UDim.new(0.5, 0))
	UiTheme.stroke(icon, 2)
	local amount: TextLabel = create("TextLabel", {
		Name = "Amount",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.3, 0.1),
		Size = UDim2.fromScale(0.64, 0.8),
		Text = "0",
		TextScaled = true,
		TextXAlignment = Enum.TextXAlignment.Center,
		Parent = frame,
	})
	UiTheme.styleHeader(amount)
	local pop: TextLabel = create("TextLabel", {
		Name = "Pop",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.62, 1.05),
		Size = UDim2.fromScale(0.6, 0.6),
		Text = "",
		TextScaled = true,
		TextTransparency = 1,
		Visible = false,
		Parent = frame,
	})
	UiTheme.styleHeader(pop)
	return {
		frame = frame,
		amount = amount,
		pop = pop,
		punch = punch,
		shown = 0,
		target = 0,
		token = 0,
		popToken = 0,
		initialized = false,
	}
end

local function showPop(pill: Pill, delta: number)
	pill.popToken += 1
	local token = pill.popToken
	local pop = pill.pop
	pop.Text = "+" .. formatNumber(delta)
	pop.Visible = true
	pop.TextTransparency = 0
	pop.Position = UDim2.fromScale(0.62, 1.05)
	if UiTheme.isReducedMotion() then
		task.delay(1, function()
			if pill.popToken == token then
				pop.Visible = false
			end
		end)
		return
	end
	TweenService:Create(pop, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		Position = UDim2.fromScale(0.62, 1.5),
		TextTransparency = 1,
	}):Play()
	local up = TweenService:Create(pill.punch, TweenInfo.new(0.08, Enum.EasingStyle.Quad), { Scale = 1.15 })
	up.Completed:Connect(function()
		TweenService:Create(pill.punch, TweenInfo.new(0.15, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end)
	up:Play()
end

local function setPill(pill: Pill, value: number)
	if not pill.initialized then
		pill.initialized = true
		pill.shown, pill.target = value, value
		pill.amount.Text = formatNumber(value)
		return
	end
	if value == pill.target then
		return
	end
	local from = pill.shown
	local delta = value - pill.target
	pill.target = value
	pill.token += 1
	local token = pill.token
	if delta > 0 then
		showPop(pill, delta)
	end
	if UiTheme.isReducedMotion() then
		pill.shown = value
		pill.amount.Text = formatNumber(value)
		return
	end
	task.spawn(function()
		local t0 = os.clock()
		while pill.token == token do
			local a = math.min(1, (os.clock() - t0) / COUNT_TIME)
			local eased = 1 - (1 - a) ^ 3
			pill.shown = from + (value - from) * eased
			pill.amount.Text = formatNumber(pill.shown)
			if a >= 1 then
				break
			end
			RunService.Heartbeat:Wait()
		end
	end)
end

local function refreshCrumbs()
	local crumbs = DataController.get({ "season", "crumbs" })
	if type(crumbs) == "number" then
		setPill(crumbsPill, crumbs)
	end
end

local function refreshGumdrops()
	local attr = player:GetAttribute("Gumdrops")
	if type(attr) == "number" then
		setPill(gumdropsPill, attr)
		return
	end
	local fromData = DataController.get({ "permanent", "gumdrops" })
	if type(fromData) == "number" then
		setPill(gumdropsPill, fromData)
	end
end

------------------------------------------------------------------ carry meter
local function refreshCarry()
	local role = player:GetAttribute("Role")
	local weight = tonumber(player:GetAttribute("CarryWeight")) or 0
	local cap = tonumber(player:GetAttribute("CarryCapacity")) or 0
	local value = tonumber(player:GetAttribute("CarryValue")) or 0
	carryFrame.Visible = role ~= "Ranger" and cap > 0
	local ratio = if cap > 0 then math.clamp(weight / cap, 0, 1) else 0
	local color = if ratio >= 0.95 then C.Danger elseif ratio >= 0.7 then C.RobberOrange else C.Gold
	local goal = { Size = UDim2.fromScale(ratio, 1), BackgroundColor3 = color }
	if UiTheme.isReducedMotion() then
		carryFill.Size = goal.Size
		carryFill.BackgroundColor3 = goal.BackgroundColor3
	else
		TweenService:Create(carryFill, TweenInfo.new(0.2, Enum.EasingStyle.Quad), goal):Play()
	end
	local function w(n: number): string
		return if n == math.floor(n) then tostring(n) else string.format("%.1f", n)
	end
	carryLabel.Text = string.format("Bag %s / %s  ·  %s crumbs", w(weight), w(cap), formatNumber(value))
end

------------------------------------------------------------------ zones
local STATE_COLOR: { [string]: Color3 } = {
	Open = Color3.fromRGB(88, 204, 98),
	Closing = UiTheme.Colors.RobberOrange,
	Restocking = UiTheme.Colors.Disabled,
}

local function zoneDisplayName(zoneId: string): string
	for _, model in CollectionService:GetTagged("HeistZone") do
		if model:GetAttribute("ZoneId") == zoneId then
			local dn = model:GetAttribute("DisplayName")
			if type(dn) == "string" and dn ~= "" then
				return dn
			end
		end
	end
	return humanizeZone(zoneId)
end

local function upsertZone(zoneId: string, state: string, nextStateAt: number)
	local row = zones[zoneId]
	if not row then
		zoneOrder += 1
		local frame: Frame = create("Frame", {
			Name = "Zone_" .. zoneId,
			LayoutOrder = zoneOrder,
			Size = UDim2.fromScale(1, 0.3),
			BackgroundColor3 = C.PanelDark,
			BackgroundTransparency = 0.2,
			Parent = zonesFrame,
		})
		UiTheme.corner(frame)
		local dot: Frame = create("Frame", {
			Name = "Dot",
			AnchorPoint = Vector2.new(0, 0.5),
			Position = UDim2.fromScale(0.03, 0.5),
			Size = UDim2.fromScale(0.5, 0.5),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			Parent = frame,
		})
		UiTheme.corner(dot, UDim.new(0.5, 0))
		local label: TextLabel = create("TextLabel", {
			Name = "Label",
			BackgroundTransparency = 1,
			Position = UDim2.fromScale(0.13, 0.1),
			Size = UDim2.fromScale(0.84, 0.8),
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Left,
			FontFace = UiTheme.BodyFont,
			TextColor3 = C.Text,
			Parent = frame,
		})
		row = { frame = frame, dot = dot, label = label, name = zoneDisplayName(zoneId), state = state, nextStateAt = nextStateAt }
		zones[zoneId] = row
	end
	row.state = state
	row.nextStateAt = nextStateAt
	row.dot.BackgroundColor3 = STATE_COLOR[state] or C.Disabled
end

local function renderZones()
	local now = workspace:GetServerTimeNow()
	for _, row in zones do
		local left = formatClock(row.nextStateAt - now)
		local text = if row.state == "Open"
			then ("%s  Open %s"):format(row.name, left)
			elseif row.state == "Closing" then ("%s  Closing %s"):format(row.name, left)
			else ("%s  Restock %s"):format(row.name, left)
		row.label.Text = text
	end
end

local function seedZonesFromTags()
	local function fromModel(model: Instance)
		local id = model:GetAttribute("ZoneId")
		local st = model:GetAttribute("State")
		local at = model:GetAttribute("NextStateAt")
		if type(id) == "string" and type(st) == "string" and type(at) == "number" then
			upsertZone(id, st, at)
		end
	end
	for _, m in CollectionService:GetTagged("HeistZone") do
		fromModel(m)
	end
	CollectionService:GetInstanceAddedSignal("HeistZone"):Connect(fromModel)
end

------------------------------------------------------------------ left stack
local function makeStackButton(name: string, label: string, order: number, parent: Instance): TextButton
	local btn: TextButton = create("TextButton", {
		Name = name,
		LayoutOrder = order,
		Size = UDim2.fromScale(1, 0.3),
		Text = label,
		TextScaled = true,
		Parent = parent,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = btn })
	UiTheme.minTouch(btn)
	create("UIPadding", {
		PaddingTop = UDim.new(0.28, 0),
		PaddingBottom = UDim.new(0.28, 0),
		PaddingLeft = UDim.new(0.08, 0),
		PaddingRight = UDim.new(0.08, 0),
		Parent = btn,
	})
	UiTheme.styleButton(btn, if name == "Shop" then "Gumdrop" else "Panel")
	btn.Activated:Connect(function()
		local cb = buttonCallbacks[name]
		if cb then
			cb()
		end
	end)
	buttons[name] = btn
	return btn
end

-- Wire a left-stack button ("Shop", "Den", "Settings") to a callback.
function HudController.bindButton(name: string, callback: () -> ())
	buttonCallbacks[name] = callback
end

function HudController.getGui(): ScreenGui
	return gui
end

------------------------------------------------------------------ init
function HudController.init()
	gui = UiTheme.screenGui("Hud", 5)

	local topBar: Frame = create("Frame", {
		Name = "TopBar",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.01),
		Size = UDim2.fromScale(0.36, 0.07),
		BackgroundTransparency = 1,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 6.5, Parent = topBar })
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.04, 0),
		Parent = topBar,
	})
	crumbsPill = makePill("CrumbsPill", C.Crumb, 1)
	crumbsPill.frame.Parent = topBar
	gumdropsPill = makePill("GumdropsPill", C.Gumdrop, 2)
	gumdropsPill.frame.Parent = topBar

	carryFrame = create("Frame", {
		Name = "CarryMeter",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.095),
		Size = UDim2.fromScale(0.26, 0.04),
		BackgroundColor3 = C.PanelDark,
		Visible = false,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 9, Parent = carryFrame })
	UiTheme.corner(carryFrame, UDim.new(0.5, 0))
	UiTheme.stroke(carryFrame, 2)
	carryFill = create("Frame", {
		Name = "Fill",
		Size = UDim2.fromScale(0, 1),
		BackgroundColor3 = C.Gold,
		BorderSizePixel = 0,
		Parent = carryFrame,
	})
	UiTheme.corner(carryFill, UDim.new(0.5, 0))
	carryLabel = create("TextLabel", {
		Name = "Label",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.04, 0.1),
		Size = UDim2.fromScale(0.92, 0.8),
		TextScaled = true,
		ZIndex = 2,
		Parent = carryFrame,
	})
	UiTheme.styleHeader(carryLabel)

	zonesFrame = create("Frame", {
		Name = "Zones",
		Position = UDim2.fromScale(0.01, 0.01),
		Size = UDim2.fromScale(0.2, 0.17),
		BackgroundTransparency = 1,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 2.6, Parent = zonesFrame })
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.04, 0),
		Parent = zonesFrame,
	})

	local leftStack: Frame = create("Frame", {
		Name = "LeftStack",
		Position = UDim2.fromScale(0.01, 0.28),
		Size = UDim2.fromScale(0.07, 0.34),
		BackgroundTransparency = 1,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 0.3, Parent = leftStack })
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.05, 0),
		Parent = leftStack,
	})
	makeStackButton("Shop", "Shop", 1, leftStack)
	makeStackButton("Den", "Den", 2, leftStack)
	makeStackButton("Settings", "Settings", 3, leftStack)

	-- Currency
	DataController.onChanged(function(path, _value)
		if DataController.touches(path, { "season", "crumbs" }) then
			refreshCrumbs()
		end
		if player:GetAttribute("Gumdrops") == nil and DataController.touches(path, { "permanent", "gumdrops" }) then
			refreshGumdrops()
		end
	end)
	player:GetAttributeChangedSignal("Gumdrops"):Connect(refreshGumdrops)
	Net.on("NotifyPayout", function(payload: any)
		if type(payload) == "table" and type(payload.newBalance) == "number" and CRUMB_PAYOUT_SOURCES[tostring(payload.source)] then
			setPill(crumbsPill, payload.newBalance)
		end
	end)
	refreshCrumbs()
	refreshGumdrops()

	-- Carry
	for _, attr in { "CarryWeight", "CarryCapacity", "CarryValue", "Role" } do
		player:GetAttributeChangedSignal(attr):Connect(refreshCarry)
	end
	refreshCarry()

	-- Zones
	seedZonesFromTags()
	Net.on("ZoneStateChanged", function(payload: any)
		if type(payload) == "table" and type(payload.zoneId) == "string" and type(payload.state) == "string" then
			upsertZone(payload.zoneId, payload.state, tonumber(payload.nextStateAt) or 0)
			renderZones()
		end
	end)
	task.spawn(function()
		while gui.Parent do
			renderZones()
			task.wait(0.25)
		end
	end)
end

return HudController
