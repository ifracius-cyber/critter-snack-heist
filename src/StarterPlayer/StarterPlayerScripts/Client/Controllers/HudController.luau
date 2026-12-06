--!strict
-- HudController (Bakery Wood): currency pills, bag bar, health + Heat bars, zone board, left button stack.
-- Reads server state only (snapshot mirror + player attributes); never writes game state.
-- All sizes are Scale with SizeConstraint RelativeYY (sized from screen height, so physical size holds from
-- phone to tablet); labels use fixed TextSize per breakpoint (UiTheme registry), no TextScaled.
--
-- ScreenGui "Hud" (DisplayOrder 5, ResetOnSpawn false, ScreenInsets CoreUISafeInsets, ZIndexBehavior Sibling)
--   TopBar (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.015,0}, Size {0.62,0},{0.075,0} RelativeYY)
--     UIListLayout (Horizontal, centered, Padding 0.08)
--     CrumbsPill / GumdropsPill (Frame {0.44,0},{1,0})                      -- UiTheme.CurrencyPill
--       Punch (UIScale)  Bg (ImageLabel currency_pill_bg, Slice)  Icon (currency_crumbs / currency_gumdrops)
--       Amount (TextLabel, Fredoka 18, cream, stroke)  Pop (TextLabel "+N", gold, under the pill)
--       Hit (TextButton, transparent; Gumdrops only -> opens the Gumdrops tab, never a prompt)
--   BagBar (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.1,0}, Size {0.46,0},{0.05,0} RelativeYY)
--     Bar (progress_bar_bg) -> Clip -> Fill (progress_bar_fill_gold)   Icon (pass_backpack 3D)   Label "Bag 4 / 6 · 120"
--   Vitals (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.162,0}, Size {0.62,0},{0.045,0} RelativeYY)
--     UIListLayout (Horizontal, centered, Padding 0.03)
--     HealthBar (Frame {0.62,0},{1,0}) -> Bar (bg) -> LagClip (gold fill), Clip (green fill), Label "85 / 100"
--     HeatMeter (Frame {0.34,0},{1,0}, Bandits only) -> Punch (UIScale), Bar (gold fill = Heat/5), Label "Heat 3"
--   CombatTag (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.215,0}, Size {0.3,0},{0.046,0} RelativeYY, hidden)
--     Bg (currency_pill_bg, Slice)  Glyph (flat "combat" crossed swords, left end)  Label "In combat 7" (fixed size)
--     shown while server time < player attribute InCombatUntil (BoundaryService swim-out rule, SPEC §2.10)
--   Zones (ImageLabel panel_wood, Slice, Position {0.012,0},{0.02,0}, width 0.33-0.62 H (fits left of TopBar), height per row)
--     UIPadding (40 px x SliceScale)  UIListLayout (Vertical)
--     Zone_<zoneId> (TextLabel, RichText: dark-brown name + green/red/brown state + clock)
--   LeftStack (Frame, Position {0.012,0},{0.27,0}, Size {0.12,0},{0.4,0} RelativeYY; clear of the thumbstick zone)
--     UIListLayout (Vertical, Padding 0.03)
--     Shop / Den / Settings (ImageButton round_button_wood, AR 1, >= 44 pt) -> Glyph (flat), Caption (TextLabel)
-- Bottom-left (thumbstick) and bottom-right (jump + action cluster) stay empty.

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
	AdDouble = true, Leftovers = true, Code = true,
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

type ZoneRow = { label: TextLabel, name: string, state: string, nextStateAt: number }

local gui: ScreenGui
local crumbsPill: Pill
local gumdropsPill: Pill
local bagFrame: Frame
local bagBar: UiTheme.BarObj
local bagLabel: TextLabel
local zonesPanel: ImageLabel
local zones: { [string]: ZoneRow } = {}
local zoneCount = 0
local buttons: { [string]: GuiButton } = {}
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

local function fire(name: string)
	local cb = buttonCallbacks[name]
	if cb then
		cb()
	end
end

------------------------------------------------------------------ pills
local function makePill(name: string, icon: string, layoutOrder: number, parent: Instance): Pill
	local p = UiTheme.CurrencyPill(icon, {
		Name = name,
		LayoutOrder = layoutOrder,
		Size = UDim2.fromScale(0.44, 1),
		Parent = parent,
	})
	local pop = UiTheme.text({
		Name = "Pop",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.6, 1.05),
		Size = UDim2.fromScale(0.7, 0.6),
		Text = "",
		TextWrapped = false,
		TextTransparency = 1,
		Visible = false,
		ZIndex = 4,
		Parent = p.frame,
	}, { size = 16, font = UiTheme.HeaderFont, color = C.Gold, stroke = 1 })
	return {
		frame = p.frame,
		amount = p.amount,
		pop = pop,
		punch = p.punch,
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
	pop.Position = UDim2.fromScale(0.6, 1.05)
	if UiTheme.isReducedMotion() then
		task.delay(1, function()
			if pill.popToken == token then
				pop.Visible = false
			end
		end)
		return
	end
	TweenService:Create(pop, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		Position = UDim2.fromScale(0.6, 1.5),
		TextTransparency = 1,
	}):Play()
	UiTheme.punch(pill.punch, 1.15)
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
	-- Count-up 0.5 s Quad-ish ease; text only changes inside a fixed-size label (no layout recompute).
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

------------------------------------------------------------------ health + heat
local healthFrame: Frame
local healthBar: UiTheme.BarObj
local healthLag: Frame
local healthLabel: TextLabel
local healthShown = -1
local healthLow = false
local heatFrame: Frame
local heatPunch: UIScale
local heatBar: UiTheme.BarObj
local heatLabel: TextLabel
local heatShown = -1

local function refreshHealth()
	local maxHp = tonumber(player:GetAttribute("MaxHealth")) or 0
	local hp = tonumber(player:GetAttribute("Health")) or maxHp
	healthFrame.Visible = maxHp > 0
	if maxHp <= 0 then
		return
	end
	local ratio = math.clamp(hp / maxHp, 0, 1)
	local dropped = healthShown >= 0 and ratio < healthShown
	healthShown = ratio
	local low = ratio <= 0.3
	if low ~= healthLow then
		healthLow = low
		-- Painted fills only (no tint): green while healthy, gold when low.
		healthBar.setFill(if low then "gold" else "green")
	end
	healthBar.set(ratio)
	local goal = UDim2.fromScale(ratio, 1)
	if UiTheme.isReducedMotion() then
		healthLag.Size = goal
	else
		-- The gold lag fill holds briefly after damage, then drains; on heal it snaps with the fill.
		local lagInfo = if dropped
			then TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, 0.3)
			else TweenInfo.new(0.12)
		TweenService:Create(healthLag, lagInfo, { Size = goal }):Play()
	end
	healthLabel.Text = string.format("%d / %d", math.max(0, math.ceil(hp)), math.ceil(maxHp))
end

local function refreshHeat()
	local isBandit = player:GetAttribute("Team") == "Bandit"
	local heat = math.clamp(math.floor(tonumber(player:GetAttribute("Heat")) or 0), 0, 5)
	heatFrame.Visible = isBandit
	heatBar.set(heat / 5)
	heatLabel.Text = "Heat " .. heat
	if heatShown >= 0 and heat > heatShown and isBandit then
		UiTheme.punch(heatPunch, 1.15)
	end
	heatShown = heat
end

local function barLabel(parent: Instance, text: string, size: number?): TextLabel
	return UiTheme.text({
		Name = "Label",
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextWrapped = false,
		ZIndex = 5,
		Parent = parent,
	}, { size = size or 12, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
end

local function buildVitals(parent: Instance)
	local vitals: Frame = create("Frame", {
		Name = "Vitals",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.162),
		Size = UDim2.fromScale(0.62, 0.045),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = parent,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.03, 0),
		Parent = vitals,
	})

	healthFrame = create("Frame", {
		Name = "HealthBar",
		LayoutOrder = 1,
		Size = UDim2.fromScale(0.62, 1),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = vitals,
	})
	healthBar = UiTheme.ProgressBar("green", { Size = UDim2.fromScale(1, 1), Parent = healthFrame })
	healthBar.clip.ZIndex = 3
	healthBar.fill.ZIndex = 3
	healthLag = create("Frame", {
		Name = "LagClip",
		BackgroundTransparency = 1,
		ClipsDescendants = true,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 2,
		Parent = healthBar.frame,
	})
	local lagFill: ImageLabel = UiTheme.image("progress_bar_fill_gold", { Name = "Fill", ZIndex = 2, Parent = healthLag })
	local function syncLag()
		lagFill.Size = UDim2.fromOffset(healthBar.frame.AbsoluteSize.X, healthBar.frame.AbsoluteSize.Y)
	end
	healthBar.frame:GetPropertyChangedSignal("AbsoluteSize"):Connect(syncLag)
	syncLag()
	healthLabel = barLabel(healthBar.frame, "")

	heatFrame = create("Frame", {
		Name = "HeatMeter",
		LayoutOrder = 2,
		Size = UDim2.fromScale(0.34, 1),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = vitals,
	})
	heatPunch = create("UIScale", { Name = "Punch", Scale = 1, Parent = heatFrame })
	heatBar = UiTheme.ProgressBar("gold", { Size = UDim2.fromScale(1, 1), Parent = heatFrame })
	heatLabel = barLabel(heatBar.frame, "Heat 0")
end

------------------------------------------------------------------ in-combat tag
local combatTag: Frame
local combatLabel: TextLabel

local function buildCombatTag(parent: Instance)
	combatTag = create("Frame", {
		Name = "CombatTag",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.215),
		Size = UDim2.fromScale(0.3, 0.046),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Visible = false,
		Parent = parent,
	})
	UiTheme.image("currency_pill_bg", { Name = "Bg", Size = UDim2.fromScale(1, 1), Parent = combatTag })
	UiTheme.glyphImage("combat", {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0.02, 0.45),
		Size = UDim2.fromScale(1.35, 1.35),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = combatTag,
	})
	combatLabel = UiTheme.text({
		Name = "Label",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.fromScale(0.94, 0.5),
		Size = UDim2.fromScale(0.68, 1),
		Text = "In combat",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		ZIndex = 5,
		Parent = combatTag,
	}, { size = 13, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
end

local function refreshCombat()
	local untilAt = tonumber(player:GetAttribute("InCombatUntil")) or 0
	local left = untilAt - workspace:GetServerTimeNow()
	if left > 0 then
		combatLabel.Text = ("In combat %d"):format(math.ceil(left))
		combatTag.Visible = true
	else
		combatTag.Visible = false
	end
end

------------------------------------------------------------------ bag bar
local function refreshCarry()
	local role = player:GetAttribute("Role")
	local weight = tonumber(player:GetAttribute("CarryWeight")) or 0
	local cap = tonumber(player:GetAttribute("CarryCapacity")) or 0
	local value = tonumber(player:GetAttribute("CarryValue")) or 0
	bagFrame.Visible = role ~= "Ranger" and cap > 0
	bagBar.set(if cap > 0 then weight / cap else 0)
	local function w(n: number): string
		return if n == math.floor(n) then tostring(n) else string.format("%.1f", n)
	end
	bagLabel.Text = string.format("Bag %s / %s  ·  %s", w(weight), w(cap), formatNumber(value))
end

------------------------------------------------------------------ zones
local STATE_HEX: { [string]: string } = { Open = "#2A8A3B", Closing = "#A52C33", Restocking = "#5E351C" }
local ROW_H = 0.05 -- of screen height
local PANEL_PAD_H = 0.045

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

local function layoutZones()
	local h = PANEL_PAD_H + ROW_H * math.max(1, zoneCount)
	-- Fit between the left edge and the centered TopBar (0.62 H wide) on narrow screens (tablet 4:3).
	local abs = gui.AbsoluteSize
	local aspect = if abs.Y > 0 then abs.X / abs.Y else 2
	local width = math.clamp(aspect / 2 - 0.31 - 0.035, 0.33, 0.62)
	zonesPanel.Size = UDim2.fromScale(width, h)
	for _, row in zones do
		UiTheme.registerText(row.label, 12 * math.max(0.75, width / 0.62))
	end
	zonesPanel.Visible = zoneCount > 0
	for _, row in zones do
		row.label.Size = UDim2.fromScale(1, ROW_H / h * 0.98)
	end
end

local function upsertZone(zoneId: string, state: string, nextStateAt: number)
	local row = zones[zoneId]
	if not row then
		zoneCount += 1
		local label = UiTheme.text({
			Name = "Zone_" .. zoneId,
			LayoutOrder = zoneCount,
			Text = "",
			RichText = true,
			TextWrapped = false,
			TextTruncate = Enum.TextTruncate.AtEnd,
			TextXAlignment = Enum.TextXAlignment.Left,
			Parent = zonesPanel,
		}, { size = 12, font = UiTheme.BodyFont, color = C.Outline })
		row = { label = label, name = zoneDisplayName(zoneId), state = state, nextStateAt = nextStateAt }
		zones[zoneId] = row
		layoutZones()
	end
	row.state = state
	row.nextStateAt = nextStateAt
end

local function renderZones()
	local now = workspace:GetServerTimeNow()
	for _, row in zones do
		local left = formatClock(row.nextStateAt - now)
		local word = if row.state == "Open" then "Open" elseif row.state == "Closing" then "Closing" else "Restock"
		local text = ('%s  <font color="%s">%s %s</font>'):format(row.name, STATE_HEX[row.state] or "#5E351C", word, left)
		if row.label.Text ~= text then
			row.label.Text = text
		end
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
local function makeStackButton(name: string, glyph: string, caption: string, order: number, parent: Instance): GuiButton
	local btn = UiTheme.RoundIconButton(glyph, {
		Name = name,
		LayoutOrder = order,
		Size = UDim2.fromScale(1, 0.3),
		Parent = parent,
	}, function()
		fire(name)
	end)
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = btn })
	UiTheme.minTouch(btn)
	UiTheme.text({
		Name = "Caption",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.9),
		Size = UDim2.fromScale(1.2, 0.3),
		Text = caption,
		TextWrapped = false,
		ZIndex = btn.ZIndex + 2,
		Parent = btn,
	}, { size = 11, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	buttons[name] = btn
	return btn
end

-- Wire a HUD button ("Shop", "Den", "Settings", "Gumdrops") to a callback.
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
		Position = UDim2.fromScale(0.5, 0.015),
		Size = UDim2.fromScale(0.62, 0.075),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = gui,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.08, 0),
		Parent = topBar,
	})
	crumbsPill = makePill("CrumbsPill", "currency_crumbs", 1, topBar)
	gumdropsPill = makePill("GumdropsPill", "currency_gumdrops", 2, topBar)
	-- Tapping the Gumdrops pill opens the Gumdrops tab (player-initiated, never a purchase prompt).
	local hit: TextButton = create("TextButton", {
		Name = "Hit",
		BackgroundTransparency = 1,
		Text = "",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		ZIndex = 6,
		Parent = gumdropsPill.frame,
	})
	UiTheme.minTouch(hit) -- invisible hit box grows to 44 pt around the thin pill on phones
	UiTheme.attachPress(hit, nil, nil, {})
	hit.Activated:Connect(function()
		fire("Gumdrops")
	end)

	bagFrame = create("Frame", {
		Name = "BagBar",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.1),
		Size = UDim2.fromScale(0.46, 0.05),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Visible = false,
		Parent = gui,
	})
	bagBar = UiTheme.ProgressBar("gold", {
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.9, 1),
		Parent = bagFrame,
	})
	UiTheme.iconImage("pass_backpack", {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0, 0.45),
		Size = UDim2.fromScale(1.5, 1.5),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = bagFrame,
	})
	bagLabel = barLabel(bagBar.frame, "", 12)

	zonesPanel = UiTheme.Panel({
		Name = "Zones",
		Position = UDim2.fromScale(0.012, 0.02),
		Size = UDim2.fromScale(0.62, 0.1),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		Visible = false,
		Parent = gui,
	})
	local zPad: UIPadding = create("UIPadding", { Parent = zonesPanel })
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(layoutZones)
	UiTheme.onScale(zonesPanel, function(_kk: number)
		local p = math.floor(40 * UiTheme.sliceScale() + 0.5)
		zPad.PaddingLeft = UDim.new(0, p)
		zPad.PaddingRight = UDim.new(0, p)
		zPad.PaddingTop = UDim.new(0, math.floor(p * 0.6))
		zPad.PaddingBottom = UDim.new(0, math.floor(p * 0.8))
	end)
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = zonesPanel,
	})

	local leftStack: Frame = create("Frame", {
		Name = "LeftStack",
		Position = UDim2.fromScale(0.012, 0.27),
		Size = UDim2.fromScale(0.12, 0.4),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = gui,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.03, 0),
		Parent = leftStack,
	})
	makeStackButton("Shop", "shop", "Shop", 1, leftStack)
	makeStackButton("Den", "den", "Den", 2, leftStack)
	makeStackButton("Settings", "settings", "Settings", 3, leftStack)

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

	-- Health (CombatService) + Heat (HeatService); read-only mirrors of server attributes.
	buildVitals(gui)
	for _, attr in { "Health", "MaxHealth" } do
		player:GetAttributeChangedSignal(attr):Connect(refreshHealth)
	end
	for _, attr in { "Heat", "Team" } do
		player:GetAttributeChangedSignal(attr):Connect(refreshHeat)
	end
	refreshHealth()
	refreshHeat()

	-- In-combat tag + countdown (server attribute InCombatUntil; 10 Hz text refresh while shown)
	buildCombatTag(gui)
	player:GetAttributeChangedSignal("InCombatUntil"):Connect(refreshCombat)
	refreshCombat()
	task.spawn(function()
		while gui.Parent do
			if combatTag.Visible or (tonumber(player:GetAttribute("InCombatUntil")) or 0) > workspace:GetServerTimeNow() then
				refreshCombat()
			end
			task.wait(0.1)
		end
	end)

	-- Zones (clock text refresh 4x/s; text only, fixed-size labels)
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
