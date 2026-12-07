--!strict
-- HudController (Bakery Wood, HUD v2 2026-12-06): currency pills, Heat meter, in-combat tag, left button stack
-- (Backpack + Map + Shop + Den + Settings) and the bottom-centre health bar. Zone status moved off the HUD
-- (owner: rings on the buildings, ZoneRingController, and on the island map, MapController); the "Bag 0/6" pill
-- became the Backpack button + panel (BackpackController).
-- Reads server state only (snapshot mirror + player attributes); never writes game state.
-- Sizes are Scale with SizeConstraint RelativeYY (from screen height, so physical size holds phone -> tablet);
-- labels use fixed TextSize per breakpoint (UiTheme registry), no TextScaled, no UIGradient.
--
-- ScreenGui "Hud" (DisplayOrder 5, ResetOnSpawn false, ScreenInsets CoreUISafeInsets, ZIndexBehavior Sibling)
--   TopBar (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.022,0}, Size {0.62,0},{0.075,0} RelativeYY)
--     UIListLayout (Horizontal, centered, Padding 0.08)
--     CrumbsPill / GumdropsPill (Frame {0.44,0},{1,0})                      -- UiTheme.CurrencyPill
--       Punch (UIScale)  Bg (currency_pill_bg, Slice)  Icon (3D)  Amount (Fredoka 18)  Pop ("+N")  Hit (Gumdrops)
--   HeatMeter (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.118,0}, Size {0.21,0},{0.042,0} RelativeYY, Bandits only)
--     Punch (UIScale), Bar (progress_bar gold = Heat/5), Label "Heat 3"
--   CombatTag (Frame, AnchorPoint (0.5,0), Position {0.5,0},{0.172,0}, Size {0.3,0},{0.046,0} RelativeYY, hidden)
--     Bg (currency_pill_bg)  Glyph (combat)  Label "In combat 7"   (server attribute InCombatUntil)
--   LeftStack (Frame, Position {0,margin},{0.14,0}, margin = 0.25 x button px + 10 px (captions never clip at the
--       left edge; the gui itself is inside CoreUISafeInsets), Size {0.12,0},{0.72,0} RelativeYY; touch: 0.11 H)
--     UIListLayout (Vertical, Padding 0.012 H)
--     Backpack (ImageButton round_button_wood) -> Icon (3D pass_backpack), Badge (atlas badge_cream/orange/red,
--       "4/6"; orange >= 80 %, red when full), Key ("B", keyboard only), Caption "Backpack"
--     Map (round_button_wood) -> Glyph (atlas glyph_map), Key ("M"), Caption "Map"
--     Shop / Den / Settings (round_button_wood + flat glyph + caption)
--   LeftStack2 (Frame, same size, one button + 0.6 gap right of LeftStack): on touch screens Den and Settings move
--       here (Config/HudLayout) so the rail ends above the resting thumbstick ring; empty on PC.
--   TransformHold (Frame, AnchorPoint (1,1), left of the HealthBar, Size {0.105,0},{0.105,0} RelativeYY, max 86 px;
--       shown while a transform is possible)  C7 hold-F circle
--     Punch (UIScale)  Bezel (round_button_wood_normal)  Well (WoodDeep disc) -> Fill (Gold disc, Grow UIScale
--       0 -> 1 = hold progress), Key ("F" / "L1" / none on touch)   Caption ("Bandit" / "Civilian")
--   HealthBar (Frame, AnchorPoint (0.5,1), Position {0.5,+half circle px},{0.975,0}, Size {0.56,0},{0.085,0} RelativeYY,
--       UISizeConstraint max 460 x 70; bottom centre, clear of the thumbstick (bottom-left) and jump cluster)
--     Pulse (UIScale) 1 -> 1.035 sine while red (not in reduced motion)
--     Shake (Frame, offset-only shake on hit) -> Frame (hp_frame ImageLabel, Slice, SliceScale = height / 80)
--       Track (Frame, inset 23/21/23/33 x scale)
--         TrailClip (Frame, ClipsDescendants) -> Trail (hp_fill, cream tint)   recent damage, catches up after 0.35 s
--         FillClip  (Frame, ClipsDescendants) -> Fill (hp_fill, tint by range) green > 60 %, yellow 30-60,
--                                                orange 15-30, red < 15 (ImageColor3 tween 0.3 s between ranges)
--         Flash (Frame, ClipsDescendants) -> FlashFill (hp_fill, white, 0.18 s fade on a hit)
--       Heart (atlas glyph_heart, overlaps the left end)  Label "85 / 100" (Fredoka, cream + stroke)
-- Health hidden while MaxHealth = 0 (no combat state); every team can be KO'd (SPEC §2.6) so it shows for all.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local UiAssets = require(Controllers.UiAssets)
local DataController = require(Controllers.DataController)
local Net = require(Controllers.Net)
local TransformController = require(Controllers.TransformController)
local RangerShift = require(game:GetService("ReplicatedStorage").Shared.Config.RangerShift)
local HudLayout = require(game:GetService("ReplicatedStorage").Shared.Config.HudLayout)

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

local gui: ScreenGui
local crumbsPill: Pill
local gumdropsPill: Pill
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

------------------------------------------------------------------ heat
local heatFrame: Frame
local heatPunch: UIScale
local heatBar: UiTheme.BarObj
local heatLabel: TextLabel
local heatShown = -1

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

local function buildHeat(parent: Instance)
	heatFrame = create("Frame", {
		Name = "HeatMeter",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.118), -- feedback #3: clear gap under the currency pills (was 0.1, touching)
		Size = UDim2.fromScale(0.21, 0.042),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Visible = false,
		Parent = parent,
	})
	heatPunch = create("UIScale", { Name = "Punch", Scale = 1, Parent = heatFrame })
	heatBar = UiTheme.ProgressBar("gold", { Size = UDim2.fromScale(1, 1), Parent = heatFrame })
	heatLabel = UiTheme.text({
		Name = "Label",
		Size = UDim2.fromScale(1, 1),
		Text = "Heat 0",
		TextWrapped = false,
		ZIndex = 5,
		Parent = heatBar.frame,
	}, { size = 12, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
end

------------------------------------------------------------------ health bar (bottom centre)
local HP_COLORS = {
	{ above = 0.6, color = Color3.fromHex("45C15A") },
	{ above = 0.3, color = Color3.fromHex("FFD23F") },
	{ above = 0.15, color = Color3.fromHex("FF9A1F") },
	{ above = -1, color = Color3.fromHex("E5484D") },
}
local TRAIL_TINT = Color3.fromHex("FFE6CC")

local hpRoot: Frame
local hpShake: Frame
local hpPulse: UIScale
local hpFrame: ImageLabel
local hpTrack: Frame
local hpFillClip: Frame
local hpTrailClip: Frame
local hpFlash: Frame
local hpFill: ImageLabel
local hpLabel: TextLabel
local hpRatio = -1
local hpColorKey = 0
local hpLow = false

local function colorFor(ratio: number): (Color3, number)
	for i, c in HP_COLORS do
		if ratio > c.above then
			return c.color, i
		end
	end
	return HP_COLORS[#HP_COLORS].color, #HP_COLORS
end

local function layoutHp()
	local h = hpFrame.AbsoluteSize.Y
	if h < 2 then
		return
	end
	local k = h / 80
	hpFrame.SliceScale = k
	hpTrack.Position = UDim2.fromOffset(math.floor(23 * k + 0.5), math.floor(21 * k + 0.5))
	hpTrack.Size = UDim2.new(1, -math.floor(46 * k + 0.5), 1, -math.floor(54 * k + 0.5))
	local th = math.max(2, hpTrack.AbsoluteSize.Y)
	local tw = hpTrack.AbsoluteSize.X
	for _, clip in { hpFillClip, hpTrailClip, hpFlash } do
		local img = clip:FindFirstChildOfClass("ImageLabel")
		if img then
			img.Size = UDim2.fromOffset(tw, th)
			img.SliceScale = th / 40
		end
	end
end

local function fillImage(name: string, parent: Frame, tint: Color3): ImageLabel
	return create("ImageLabel", {
		Name = name,
		BackgroundTransparency = 1,
		Image = UiAssets.sprite("hp_fill"),
		ScaleType = Enum.ScaleType.Slice,
		SliceCenter = Rect.new(20, 0, 108, 40),
		ImageColor3 = tint,
		Size = UDim2.fromScale(1, 1),
		ZIndex = parent.ZIndex,
		Parent = parent,
	})
end

local function clipFrame(name: string, z: number): Frame
	return create("Frame", {
		Name = name,
		BackgroundTransparency = 1,
		ClipsDescendants = true,
		Size = UDim2.fromScale(0, 1),
		ZIndex = z,
		Parent = hpTrack,
	})
end

local function hitFeedback()
	-- one white flash on the fill (never strobing)
	hpFlash.Size = hpFillClip.Size
	local flashImg = hpFlash:FindFirstChildOfClass("ImageLabel")
	if flashImg then
		flashImg.ImageTransparency = 0.1
		TweenService:Create(flashImg, TweenInfo.new(0.18, Enum.EasingStyle.Quad), { ImageTransparency = 1 }):Play()
	end
	if UiTheme.isReducedMotion() then
		return
	end
	-- brief shake: offsets on the Shake frame only (no layout recompute), ~0.24 s
	task.spawn(function()
		local amp = math.max(2, math.floor(hpRoot.AbsoluteSize.Y * 0.07))
		for _, dx in { 1, -1, 0.6, -0.6, 0.3, 0 } do
			hpShake.Position = UDim2.fromOffset(math.floor(dx * amp + 0.5), 0)
			task.wait(0.04)
		end
		hpShake.Position = UDim2.fromOffset(0, 0)
	end)
end

local function refreshHealth()
	local maxHp = tonumber(player:GetAttribute("MaxHealth")) or 0
	local hp = tonumber(player:GetAttribute("Health")) or maxHp
	hpRoot.Visible = maxHp > 0
	if maxHp <= 0 then
		return
	end
	local ratio = math.clamp(hp / maxHp, 0, 1)
	local dropped = hpRatio >= 0 and ratio < hpRatio - 0.001
	local first = hpRatio < 0
	hpRatio = ratio
	local goal = UDim2.fromScale(ratio, 1)
	local color, key = colorFor(ratio)
	if key ~= hpColorKey then
		hpColorKey = key
		if first or UiTheme.isReducedMotion() then
			hpFill.ImageColor3 = color
		else
			TweenService:Create(hpFill, TweenInfo.new(0.3, Enum.EasingStyle.Quad), { ImageColor3 = color }):Play()
		end
	end
	hpLow = key == #HP_COLORS
	if first or UiTheme.isReducedMotion() then
		hpFillClip.Size = goal
		hpTrailClip.Size = goal
		if dropped then
			hitFeedback()
		end
	elseif dropped then
		hpFillClip.Size = goal
		-- the cream "recent damage" segment holds, then catches up
		TweenService:Create(hpTrailClip, TweenInfo.new(0.4, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, 0.35), { Size = goal }):Play()
		hitFeedback()
	else
		-- heal: quick fill
		TweenService:Create(hpFillClip, TweenInfo.new(0.15, Enum.EasingStyle.Quad), { Size = goal }):Play()
		TweenService:Create(hpTrailClip, TweenInfo.new(0.15, Enum.EasingStyle.Quad), { Size = goal }):Play()
	end
	hpLabel.Text = string.format("%d / %d", math.max(0, math.ceil(hp)), math.ceil(maxHp))
end

local function buildHealth(parent: Instance)
	hpRoot = create("Frame", {
		Name = "HealthBar",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.fromScale(0.5, 0.975),
		Size = UDim2.fromScale(0.56, 0.085),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Visible = false,
		Parent = parent,
	})
	create("UISizeConstraint", { MaxSize = Vector2.new(460, 70), Parent = hpRoot })
	hpPulse = create("UIScale", { Name = "Pulse", Scale = 1, Parent = hpRoot })
	hpShake = create("Frame", {
		Name = "Shake",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		Parent = hpRoot,
	})
	hpFrame = create("ImageLabel", {
		Name = "Frame",
		BackgroundTransparency = 1,
		Image = UiAssets.sprite("hp_frame"),
		ScaleType = Enum.ScaleType.Slice,
		SliceCenter = Rect.new(40, 24, 216, 46),
		Size = UDim2.fromScale(1, 1),
		ZIndex = 2,
		Parent = hpShake,
	})
	hpTrack = create("Frame", {
		Name = "Track",
		BackgroundTransparency = 1,
		ZIndex = 3,
		Parent = hpFrame,
	})
	hpTrailClip = clipFrame("TrailClip", 3)
	fillImage("Trail", hpTrailClip, TRAIL_TINT)
	hpFillClip = clipFrame("FillClip", 4)
	hpFill = fillImage("Fill", hpFillClip, HP_COLORS[1].color)
	hpFlash = clipFrame("Flash", 5)
	local flashImg = fillImage("FlashFill", hpFlash, Color3.new(1, 1, 1))
	flashImg.ImageTransparency = 1
	local heart: ImageLabel = create("ImageLabel", {
		Name = "Heart",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.035, 0.44),
		Size = UDim2.fromScale(1.3, 1.3),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 7,
		Parent = hpShake,
	})
	UiAssets.applyHud(heart, "glyph_heart")
	hpLabel = UiTheme.text({
		Name = "Label",
		Position = UDim2.fromScale(0.08, 0),
		Size = UDim2.fromScale(0.86, 0.78),
		Text = "",
		TextWrapped = false,
		ZIndex = 8,
		Parent = hpShake,
	}, { size = 13, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	hpFrame:GetPropertyChangedSignal("AbsoluteSize"):Connect(layoutHp)
	hpTrack:GetPropertyChangedSignal("AbsoluteSize"):Connect(layoutHp)
	task.defer(layoutHp)
	-- red (< 15 %): gentle breathing on the whole bar
	local t = 0
	RunService.Heartbeat:Connect(function(dt: number)
		if hpLow and hpRoot.Visible and not UiTheme.isReducedMotion() then
			t += dt
			hpPulse.Scale = 1 + 0.035 * (0.5 + 0.5 * math.sin(t * math.pi * 2 / 1.2))
		elseif hpPulse.Scale ~= 1 then
			hpPulse.Scale = 1
			t = 0
		end
	end)
end

------------------------------------------------------------------ transform hold circle (C7, left of the health bar)
-- Wood bezel (round_button_wood) + dark flat well + a solid gold disc that grows from the centre while the hold
-- runs (UIScale 0 -> 1, no gradient). Key hint "F" / "L1" in the well (nothing on touch: the on-screen "Bandit"
-- button is the input there). Caption = what you turn into. Progress comes from TransformController (server
-- attributes TransformStartedAt / TransformEndsAt; cosmetic only).
local tfRoot: Frame
local tfPunch: UIScale
local tfFill: UIScale
local tfKey: TextLabel
local tfCaption: TextLabel
local tfLock: ImageLabel? = nil
local tfBezel: ImageLabel? = nil
local tfDoneSeen = math.huge

local function layoutBottom()
	-- Health bar moves right by ~half a circle; the circle sits left of the bar (and its overhanging heart).
	-- Sizes from the gui height (not AbsoluteSize: the punch / low-health pulse UIScales would jiggle the layout).
	local H = gui.AbsoluteSize.Y
	if H < 2 then
		return
	end
	local circle = math.min(0.105 * H, 86)
	local hpW, hpH = math.min(0.56 * H, 460), math.min(0.085 * H, 70)
	local shift = math.floor(circle * 0.55 + 0.5)
	hpRoot.Position = UDim2.new(0.5, shift, 0.975, 0)
	local gap = math.floor(hpH * 0.65 + 6) -- the heart glyph overhangs the bar's left end
	tfRoot.Position = UDim2.new(0.5, shift - math.floor(hpW / 2) - gap, 0.975, 0)
end

local function buildTransformCircle(parent: Instance)
	tfRoot = create("Frame", {
		Name = "TransformHold",
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.fromScale(0.3, 0.975),
		Size = UDim2.fromScale(0.105, 0.105),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Visible = false,
		Parent = parent,
	})
	create("UISizeConstraint", { MaxSize = Vector2.new(86, 86), Parent = tfRoot })
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = tfRoot })
	tfPunch = create("UIScale", { Name = "Punch", Scale = 1, Parent = tfRoot })
	UiTheme.image("round_button_wood_normal", { Name = "Bezel", Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = tfRoot })
	local well: Frame = create("Frame", {
		Name = "Well",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.46),
		Size = UDim2.fromScale(0.64, 0.64),
		BackgroundColor3 = C.WoodDeep,
		ZIndex = 3,
		Parent = tfRoot,
	})
	UiTheme.corner(well, UDim.new(0.5, 0))
	local disc: Frame = create("Frame", {
		Name = "Fill",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = C.Gold,
		ZIndex = 4,
		Parent = well,
	})
	UiTheme.corner(disc, UDim.new(0.5, 0))
	UiTheme.stroke(disc, 1, C.GoldLip)
	tfFill = create("UIScale", { Name = "Grow", Scale = 0, Parent = disc })
	tfKey = UiTheme.text({
		Name = "Key",
		Size = UDim2.fromScale(1, 1),
		Text = "F",
		TextWrapped = false,
		ZIndex = 6,
		Parent = well,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	-- Feedback #3 Bandit lock: painted lock badge (hud atlas) in the well, caption "Locked", no fill.
	local lock: ImageLabel = create("ImageLabel", {
		Name = "Lock",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.62, 0.62),
		BackgroundTransparency = 1,
		ScaleType = Enum.ScaleType.Fit,
		Visible = false,
		ZIndex = 6,
		Parent = well,
	})
	UiTheme.Assets.applyHud(lock, "lock_badge")
	tfLock = lock
	tfBezel = tfRoot:FindFirstChild("Bezel") :: ImageLabel?
	tfCaption = UiTheme.text({
		Name = "Caption",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.95),
		Size = UDim2.fromScale(1.5, 0.3),
		Text = "Bandit",
		TextWrapped = false,
		ZIndex = 7,
		Parent = tfRoot,
	}, { size = 11, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })

	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(layoutBottom)
	task.defer(layoutBottom)

	local function keyText(): string
		local last = UserInputService:GetLastInputType()
		if last == Enum.UserInputType.Touch then
			return ""
		elseif string.sub(last.Name, 1, 7) == "Gamepad" then
			return "L1"
		end
		return "F"
	end
	RunService.RenderStepped:Connect(function()
		local on = TransformController.available()
		tfRoot.Visible = on
		if not on then
			tfFill.Scale = 0
			return
		end
		local locked = TransformController.locked()
		if tfLock then
			tfLock.Visible = locked
		end
		if tfBezel then
			tfBezel.ImageTransparency = if locked then 0.35 else 0
		end
		if locked then
			tfCaption.Text = "Locked"
			tfFill.Scale = 0
			tfKey.Text = ""
			return
		end
		tfCaption.Text = TransformController.target()
		local p = TransformController.progress()
		tfFill.Scale = p
		tfKey.Text = if p > 0 then "" else keyText()
		local done = TransformController.sinceDone()
		if done < tfDoneSeen then
			-- completed: one punch (no flash, nothing strobes)
			UiTheme.punch(tfPunch, 1.15)
		end
		tfDoneSeen = done
	end)
end

------------------------------------------------------------------ in-combat tag
local combatTag: Frame
local combatLabel: TextLabel

local function buildCombatTag(parent: Instance)
	combatTag = create("Frame", {
		Name = "CombatTag",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.172), -- below the moved Heat meter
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

-- Ranger shift timer (owner 2026-12-06, Config/RangerShift): pill above the health bar while on shift; turns red and
-- gently pulses in the last WarnSeconds. Mirrors the server attribute RangerShiftEndsAt (server time).
local shiftTag: Frame
local shiftLabel: TextLabel
local function buildShiftTag(parent: Instance)
	shiftTag = create("Frame", {
		Name = "RangerShift",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.fromScale(0.5, 0.875),
		Size = UDim2.fromScale(0.42, 0.046),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Visible = false,
		Parent = parent,
	})
	UiTheme.image("currency_pill_bg", { Name = "Bg", Size = UDim2.fromScale(1, 1), Parent = shiftTag })
	UiTheme.glyphImage("star", {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0.02, 0.45),
		Size = UDim2.fromScale(1.2, 1.2),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = shiftTag,
	})
	shiftLabel = UiTheme.text({
		Name = "Label",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.fromScale(0.95, 0.5),
		Size = UDim2.fromScale(0.74, 1),
		Text = "Ranger shift",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		ZIndex = 5,
		Parent = shiftTag,
	}, { size = 13, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
end

local function refreshShift()
	local endsAt = tonumber(player:GetAttribute("RangerShiftEndsAt")) or 0
	local left = endsAt - workspace:GetServerTimeNow()
	if endsAt > 0 and left > 0 and player:GetAttribute("Role") == "Ranger" then
		local s = math.ceil(left)
		shiftLabel.Text = ("Shift %d:%02d"):format(s // 60, s % 60)
		local warn = left <= RangerShift.WarnSeconds
		shiftLabel.TextColor3 = if warn and (s % 2 == 0) then C.Close else C.Cream
		shiftTag.Visible = true
	else
		shiftTag.Visible = false
	end
end

------------------------------------------------------------------ left stack
local leftStack: Frame
local stackLayout: UIListLayout
local backpackBadge: ImageLabel
local backpackCount: TextLabel
local keyHints: { GuiObject } = {}

-- Left-rail captions share one size that fits the widest word ("Backpack", "Settings"): on narrow phones the
-- breakpoint size overflowed the 1.3x-button caption box and the screen edge cut it to "ackpack" (2026-12-07).
local railCaptions: { TextLabel } = {}
local railFitQueued = false
local function fitRailCaptions()
	if railFitQueued then
		return
	end
	railFitQueued = true
	task.defer(function()
		railFitQueued = false
		local s = math.floor(11 * UiTheme.scaleFactor() + 0.5)
		local function allFit(): boolean
			for _, l in railCaptions do
				if l.Parent and l.Visible and l.AbsoluteSize.X > 0 and l.TextBounds.X > l.AbsoluteSize.X - 2 then
					return false
				end
			end
			return true
		end
		local function apply()
			for _, l in railCaptions do
				l.TextSize = s
			end
		end
		apply()
		while s > 8 and not allFit() do
			s -= 1
			apply()
		end
	end)
end

local function caption(btn: GuiButton, text: string)
	local lbl = UiTheme.text({
		Name = "Caption",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.9),
		Size = UDim2.fromScale(1.3, 0.3),
		Text = text,
		TextWrapped = false,
		ZIndex = btn.ZIndex + 3,
		Parent = btn,
	}, { size = 11, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	table.insert(railCaptions, lbl)
	lbl:GetPropertyChangedSignal("AbsoluteSize"):Connect(fitRailCaptions)
	fitRailCaptions()
end

local function keyHint(btn: GuiButton, key: string)
	local plate: ImageLabel = create("ImageLabel", {
		Name = "Key",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.1, 0.72),
		Size = UDim2.fromScale(0.42, 0.28),
		ZIndex = btn.ZIndex + 4,
		Parent = btn,
	})
	UiAssets.applyHud(plate, "badge_cream")
	UiTheme.text({
		Name = "Text",
		Size = UDim2.fromScale(1, 0.86),
		Text = key,
		TextWrapped = false,
		ZIndex = btn.ZIndex + 5,
		Parent = plate,
	}, { size = 9, font = UiTheme.HeaderFont, color = C.Outline })
	table.insert(keyHints, plate)
end

local function stackButton(name: string, order: number, glyph: string?): ImageButton
	local btn: ImageButton
	if glyph then
		btn = UiTheme.RoundIconButton(glyph, {
			Name = name,
			LayoutOrder = order,
			Size = UDim2.fromScale(1, 0.15),
			Parent = leftStack,
		}, function()
			fire(name)
		end)
	else
		btn = UiTheme.image("round_button_wood_normal", {
			Name = name,
			LayoutOrder = order,
			Size = UDim2.fromScale(1, 0.15),
			Selectable = true,
			Parent = leftStack,
		}, "ImageButton")
		btn.Activated:Connect(function()
			fire(name)
		end)
	end
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = btn })
	UiTheme.minTouch(btn)
	buttons[name] = btn
	return btn
end

local function buildLeftStack(parent: Instance)
	leftStack = create("Frame", {
		Name = "LeftStack",
		Position = UDim2.new(0, 22, 0.14, 0), -- offset re-set in relayout (left margin)
		Size = UDim2.fromScale(0.12, 0.72),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = parent,
	})
	stackLayout = create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = leftStack,
	})

	-- Backpack: 3D backpack icon on the round wood button + count badge
	local bp: ImageButton = stackButton("Backpack", 1, nil)
	local icon = UiTheme.iconImage("pass_backpack", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.44),
		Size = UDim2.fromScale(0.72, 0.72),
		ZIndex = bp.ZIndex + 1,
		Parent = bp,
	})
	UiTheme.attachPress(bp, "round_button_wood_normal", "round_button_wood_pressed", { icon })
	backpackBadge = create("ImageLabel", {
		Name = "Badge",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.84, 0.08),
		Size = UDim2.fromScale(0.6, 0.4),
		ZIndex = bp.ZIndex + 4,
		Visible = false,
		Parent = bp,
	})
	UiAssets.applyHud(backpackBadge, "badge_cream")
	backpackCount = UiTheme.text({
		Name = "Count",
		Size = UDim2.fromScale(1, 0.86),
		Text = "0/6",
		TextWrapped = false,
		ZIndex = bp.ZIndex + 5,
		Parent = backpackBadge,
	}, { size = 10, font = UiTheme.HeaderFont, color = C.Outline })
	caption(bp, "Backpack")
	keyHint(bp, "B")

	local map = stackButton("Map", 2, nil)
	local mg: ImageLabel = create("ImageLabel", {
		Name = "Glyph",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.45),
		Size = UDim2.fromScale(0.62, 0.62),
		ZIndex = map.ZIndex + 1,
		Parent = map,
	})
	UiAssets.applyHud(mg, "glyph_map")
	UiTheme.attachPress(map, "round_button_wood_normal", "round_button_wood_pressed", { mg })
	caption(map, "Map")
	keyHint(map, "M")

	caption(stackButton("Shop", 3, "shop"), "Shop")
	caption(stackButton("Den", 4, "den"), "Den")
	caption(stackButton("Settings", 5, "settings"), "Settings")

	-- Second column for touch screens (Config/HudLayout, CONTRACTS §8v): keeps the rail above the thumbstick.
	local leftStack2: Frame = create("Frame", {
		Name = "LeftStack2",
		Size = leftStack.Size,
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = parent,
	})
	local stackLayout2: UIListLayout = create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = leftStack2,
	})

	-- Touch: slightly smaller buttons and a second column so the rail ends above the thumbstick; keyboard: key hints.
	local function relayout()
		local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
		local b = if touch then 0.11 else 0.12
		leftStack.Size = UDim2.fromScale(b, 0.72)
		leftStack2.Size = leftStack.Size
		-- Left margin (phone bug 2026-12-06: "ackpack" clipped at the screen edge). The Hud ScreenGui already sits
		-- inside CoreUISafeInsets (notch / GuiInset); captions are 1.3x the button and centred, so they overhang
		-- the button by 0.15 of its width (plus the stroke). Margin = that overhang + a 10 px gutter.
		local btnPx = b * gui.AbsoluteSize.Y
		local left = math.floor(btnPx * 0.25) + 10
		leftStack.Position = UDim2.new(0, left, 0.14, 0)
		leftStack2.Position = UDim2.new(0, left + math.floor(btnPx * (1 + HudLayout.ColumnGapScale)), 0.14, 0)
		stackLayout.Padding = UDim.new(0.012 / 0.72, 0)
		stackLayout2.Padding = stackLayout.Padding
		local split = touch and HudLayout.TouchSecondColumnEnabled
		for _, n in HudLayout.TouchSecondColumn do
			local btn = buttons[n]
			if btn then
				btn.Parent = if split then leftStack2 else leftStack
			end
		end
		for _, n in { "Backpack", "Map", "Shop", "Den", "Settings" } do
			local btn = buttons[n]
			if btn then
				btn.Size = UDim2.fromScale(1, b / 0.72)
			end
		end
		for _, k in keyHints do
			k.Visible = UserInputService.KeyboardEnabled and not touch
		end
	end
	relayout()
	UiTheme.onScale(leftStack, function()
		fitRailCaptions() -- after the breakpoint text resize, shrink the rail captions back to fit
	end)
	UserInputService.LastInputTypeChanged:Connect(relayout)
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(relayout)
end

local function refreshCarry()
	local role = player:GetAttribute("Role")
	-- C8: the badge counts bag slots (CarrySlotsUsed / CarrySlots); weight only before the slot attributes arrive
	local slots = tonumber(player:GetAttribute("CarrySlots"))
	local weight = tonumber(player:GetAttribute("CarrySlotsUsed")) or tonumber(player:GetAttribute("CarryWeight")) or 0
	local cap = slots or tonumber(player:GetAttribute("CarryCapacity")) or 0
	backpackBadge.Visible = role ~= "Ranger" and cap > 0
	local function w(n: number): string
		return if n == math.floor(n) then tostring(n) else string.format("%.1f", n)
	end
	backpackCount.Text = w(weight) .. "/" .. w(cap)
	local f = if cap > 0 then weight / cap else 0
	local badge = if f >= 1 then "badge_red" elseif f >= 0.8 then "badge_orange" else "badge_cream"
	UiAssets.applyHud(backpackBadge, badge)
	backpackCount.TextColor3 = if badge == "badge_cream" then C.Outline else C.Cream
end

-- Wire a HUD button ("Backpack", "Map", "Shop", "Den", "Settings", "Gumdrops") to a callback.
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
		Position = UDim2.fromScale(0.5, 0.022), -- feedback #3: a little more room under the top inset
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
	UiTheme.minTouch(hit)
	UiTheme.attachPress(hit, nil, nil, {})
	hit.Activated:Connect(function()
		fire("Gumdrops")
	end)

	buildLeftStack(gui)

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

	-- Carry -> Backpack badge (same attributes the old Bag pill used)
	for _, attr in { "CarryWeight", "CarryCapacity", "CarrySlots", "CarrySlotsUsed", "CarryValue", "Role" } do
		player:GetAttributeChangedSignal(attr):Connect(refreshCarry)
	end
	refreshCarry()

	-- Health (CombatService) bottom centre + Heat (HeatService) top; read-only mirrors of server attributes.
	buildHealth(gui)
	buildTransformCircle(gui) -- C7 hold circle, left of the health bar (moves the bar right)
	buildHeat(gui)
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
	buildShiftTag(gui)
	player:GetAttributeChangedSignal("RangerShiftEndsAt"):Connect(refreshShift)
	refreshShift()
	task.spawn(function()
		while gui.Parent do
			if shiftTag.Visible or (tonumber(player:GetAttribute("RangerShiftEndsAt")) or 0) > 0 then
				refreshShift()
			end
			task.wait(0.5)
		end
	end)
	task.spawn(function()
		while gui.Parent do
			if combatTag.Visible or (tonumber(player:GetAttribute("InCombatUntil")) or 0) > workspace:GetServerTimeNow() then
				refreshCombat()
			end
			task.wait(0.1)
		end
	end)
end

return HudController
