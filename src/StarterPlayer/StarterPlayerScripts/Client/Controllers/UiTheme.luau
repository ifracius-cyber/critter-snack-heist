--!strict
-- UiTheme: Bakery Wood sprite components (Q16 = B, docs/art/UI_STYLE.md). Code only lays out the painted 9-slice
-- sprites from UiAssets and animates them. Rules this module enforces:
--   * No UIGradient anywhere, no ImageColor3 tinting of painted sprites, no UICorner on 9-slice images.
--   * Sprites are 2x sources: SliceScale follows the screen-height breakpoint (0.5 at the 390-pt phone reference,
--     growing with height, capped at 0.85) via one registry updated on viewport resize.
--   * No TextScaled: every label gets a fixed TextSize = base * k (k = viewport height / 390, clamped), re-set on
--     resize. Text outlines are UIStroke (the one allowed exception, UI_STYLE §2.5); hard text shadows are a
--     duplicate label offset straight down (no blur).
--   * Motion animates UIScale (never Size inside a layout); every motion honors LocalReducedMotion.
--
-- Components (all return plain tables / instances, nothing is parented unless props.Parent is given):
--   image(name, props, class?)            sliced or Fit ImageLabel/ImageButton for a sprite name
--   Panel(props) / Inset(props)            panel_wood / panel_inner (9-slice)
--   Header(text, props)                    header_plank + Fredoka title, dark stroke + hard 2 px shadow
--   Title(text, props, opts)               live display text with stroke + hard shadow (container Frame)
--   text(props, opts)                      fixed-size TextLabel (registered for resize)
--   Button(opts)                           gold_s/m/l, green, red, pink, sky; normal/pressed swap, UIScale
--                                          press 0.92 / hover 1.05, click sound
--   Tab(opts)                              tab_wood_selected/unselected + flat glyph + label
--   PricePill(props)                       price_pill_gold + ExtraBold price text
--   Tag(kind, props)                       tag_best_value / tag_most_popular (Fit)
--   ProgressBar(opts)                      progress_bar_bg + clipped fill (gold/green); animates the clip frame
--   RoundIconButton(glyph, opts)           round_button_wood + flat glyph
--   CloseButton(opts)                      close_button normal/pressed
--   Toggle(on, opts)                       toggle_on/off; whole row may be the hit target
--   CurrencyPill(icon, props)              currency_pill_bg + 3D icon overlapping the left end + amount
--   RarityFrame(rarity, props)             rarity_frame_<common|rare|epic|legendary>
--   modalOpen / modalClose                 dim 0 -> 0.45 + wrapper UIScale 0.85 -> 1 (Back Out); close 0.12 s
-- Legacy (TouchButtons): styleButton(btn, variant, radius) re-skins a TextButton with a wood/gold sprite face.
--
-- StyleSheet "CritterTheme" still carries the palette tokens ($Outline, $Gold, $Buy, ...) for UI Styling users;
-- sprite state swaps are code-driven because each state is a different image asset (no atlas yet).

local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local UiAssets = require(script.Parent.UiAssets)
local UiSounds = require(script.Parent.UiSounds)

local UiTheme = {}
UiTheme.Assets = UiAssets

------------------------------------------------------------------ palette (UI_STYLE §2.1)
local hex = Color3.fromHex
UiTheme.Colors = {
	Outline = hex("3B2314"),
	WoodLight = hex("D9A066"),
	WoodMid = hex("B47442"),
	WoodDark = hex("7E4B29"),
	WoodLip = hex("5E351C"),
	WoodDeep = hex("4A2A16"),
	Gold = hex("FFC83D"),
	GoldHi = hex("FFE58C"),
	GoldLip = hex("C7861A"),
	Cream = hex("FFF1D6"),
	CreamLip = hex("E6CB9C"),
	Buy = hex("45C15A"),
	BuyLip = hex("2A8A3B"),
	Close = hex("E5484D"),
	CloseLip = hex("A52C33"),
	Premium = hex("EC4899"),
	PremiumLip = hex("AE2C6E"),
	Info = hex("38BDF8"),
	InfoLip = hex("1C82B5"),
	Disabled = hex("80808C"),
	RarityCommon = hex("A8ADB8"),
	RarityRare = hex("3C8CFF"),
	RarityEpic = hex("A050FF"),
	RarityLegendary = hex("FFC42E"),
	TeamRobber = hex("FF8C32"),
	TeamCatcher = hex("3C8CFF"),
	-- Legacy aliases (older callers: VfxController, FeedbackController damage numbers, BotController).
	Stroke = hex("3B2314"),
	GoldDark = hex("C7861A"),
	CatcherBlue = hex("3C8CFF"),
	CatcherBlueDark = hex("1C82B5"),
	RobberOrange = hex("FF8C32"),
	RobberOrangeDark = hex("CC6218"),
	Crumb = hex("D9A066"),
	Gumdrop = hex("EC4899"),
	GumdropDark = hex("AE2C6E"),
	Panel = hex("7E4B29"),
	PanelDark = hex("4A2A16"),
	Text = hex("FFF1D6"),
	Good = hex("45C15A"),
	Danger = hex("E5484D"),
}
local C = UiTheme.Colors
UiTheme.Radius = UDim.new(0.25, 0)

local function makeFont(name: string, weight: Enum.FontWeight, fallback: Enum.Font): Font
	local ok, f = pcall(Font.fromName, name, weight)
	if ok then
		return f
	end
	return Font.fromEnum(fallback)
end

UiTheme.HeaderFont = makeFont("FredokaOne", Enum.FontWeight.Regular, Enum.Font.FredokaOne)
UiTheme.BodyFont = makeFont("BuilderSans", Enum.FontWeight.Bold, Enum.Font.SourceSansBold)
UiTheme.BodyFontRegular = makeFont("BuilderSans", Enum.FontWeight.Medium, Enum.Font.SourceSans)
UiTheme.PriceFont = makeFont("BuilderSans", Enum.FontWeight.ExtraBold, Enum.Font.SourceSansBold)

UiTheme.ROBUX = utf8.char(0xE002)

------------------------------------------------------------------ builder
function UiTheme.create(className: string, props: { [string]: any }?, children: { Instance }?): any
	local new: any = Instance.new
	local inst = new(className)
	local parent = nil
	if props then
		for k, v in props do
			if k == "Parent" then
				parent = v
			else
				inst[k] = v
			end
		end
	end
	if children then
		for _, child in children do
			child.Parent = inst
		end
	end
	if parent then
		inst.Parent = parent
	end
	return inst
end
local create = UiTheme.create

function UiTheme.isReducedMotion(): boolean
	return Players.LocalPlayer:GetAttribute("LocalReducedMotion") == true
end

------------------------------------------------------------------ breakpoints (UI_STYLE §2.3, PERF_BUDGET §9)
local REF_HEIGHT = 390
local k = 1
local sliceScale = 0.5
local strokePx = 2
local textRegistry: { [TextLabel | TextButton | TextBox]: number } = setmetatable({}, { __mode = "k" }) :: any
local strokeRegistry: { [UIStroke]: number } = setmetatable({}, { __mode = "k" }) :: any
local sliceRegistry: { [ImageLabel | ImageButton]: Vector2 } = setmetatable({}, { __mode = "k" }) :: any
local offsetRegistry: { [GuiObject]: (number) -> () } = setmetatable({}, { __mode = "k" }) :: any

local function computeBreakpoints()
	local cam = workspace.CurrentCamera
	-- Short side of the viewport (= height in landscape), so a rotated phone/tablet never scales the UI by its long side.
	local h = if cam then math.min(cam.ViewportSize.X, cam.ViewportSize.Y) else 720
	if h <= 1 then
		h = 720
	end
	k = math.clamp(h / REF_HEIGHT, 0.85, 2.6)
	sliceScale = math.clamp(math.floor(0.5 * k * 20 + 0.5) / 20, 0.5, 0.85)
	strokePx = if h <= 450 then 2 elseif h <= 800 then 3 else 4
end

-- Breakpoint SliceScale, but never so large that the corners overflow the image itself (thin pills, small
-- buttons inside tiles keep their painted caps instead of squashing).
local function fitSlice(img: ImageLabel | ImageButton, src: Vector2)
	local abs = img.AbsoluteSize
	local s = sliceScale
	if abs.X > 1 and abs.Y > 1 then
		s = math.min(s, abs.Y / src.Y, abs.X / src.X)
	end
	img.SliceScale = math.max(0.15, s)
end

local function applyBreakpoints()
	computeBreakpoints()
	for lbl, base in textRegistry do
		lbl.TextSize = math.floor(base * k + 0.5)
	end
	for s, mult in strokeRegistry do
		s.Thickness = math.max(1, math.floor(strokePx * mult + 0.5))
	end
	for img, src in sliceRegistry do
		fitSlice(img, src)
	end
	for _obj, fn in offsetRegistry do
		fn(k)
	end
end
computeBreakpoints()

function UiTheme.scaleFactor(): number
	return k
end

function UiTheme.sliceScale(): number
	return sliceScale
end

-- Calls fn(k) now and on every breakpoint change while `owner` exists (for pixel offsets that scale).
function UiTheme.onScale(owner: GuiObject, fn: (number) -> ())
	offsetRegistry[owner] = fn
	fn(k)
end

------------------------------------------------------------------ text
export type TextOpts = {
	size: number?, -- base TextSize at the 390-pt reference
	font: Font?,
	color: Color3?,
	stroke: number?, -- stroke multiplier (1 = breakpoint stroke), nil/0 = no stroke
	strokeColor: Color3?,
	align: Enum.TextXAlignment?,
}

function UiTheme.stroke(parent: Instance, mult: number?, color: Color3?): UIStroke
	local s: UIStroke = create("UIStroke", {
		Color = color or C.Outline,
		Thickness = math.max(1, math.floor(strokePx * (mult or 1) + 0.5)),
		LineJoinMode = Enum.LineJoinMode.Round,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual,
		Parent = parent,
	})
	strokeRegistry[s] = mult or 1
	return s
end

function UiTheme.registerText(lbl: TextLabel | TextButton | TextBox, base: number)
	lbl.TextScaled = false
	textRegistry[lbl] = base
	lbl.TextSize = math.floor(base * k + 0.5)
end

function UiTheme.text(props: { [string]: any }, opts: TextOpts?): TextLabel
	local o: TextOpts = opts or {}
	local lbl: TextLabel = create("TextLabel", {
		BackgroundTransparency = 1,
		FontFace = o.font or UiTheme.BodyFont,
		TextColor3 = o.color or C.Outline,
		TextWrapped = true,
	})
	for key, v in props do
		if key ~= "Parent" then
			(lbl :: any)[key] = v
		end
	end
	UiTheme.registerText(lbl, o.size or 16)
	if o.stroke and o.stroke > 0 then
		UiTheme.stroke(lbl, o.stroke, o.strokeColor)
	end
	if props.Parent then
		lbl.Parent = props.Parent
	end
	return lbl
end

export type TitleObj = { frame: Frame, label: TextLabel, shadow: TextLabel, setText: (string) -> () }

-- One-time shrink-to-fit for a fixed-size label (no TextScaled): steps TextSize down (px) until it fits.
function UiTheme.shrinkToFit(lbl: TextLabel, minPx: number)
	task.defer(function()
		local n = 0
		while lbl.Parent and not lbl.TextFits and lbl.TextSize > minPx and n < 24 do
			lbl.TextSize -= 1
			n += 1
		end
	end)
end

-- Display text: Fredoka, cream fill, dark stroke and a hard shadow label 2 px (at reference) straight down.
function UiTheme.Title(text: string, props: { [string]: any }, opts: TextOpts?): TitleObj
	local o: TextOpts = opts or {}
	local frame: Frame = create("Frame", { BackgroundTransparency = 1, Name = props.Name or "Title" })
	for key, v in props do
		if key ~= "Parent" and key ~= "Name" then
			(frame :: any)[key] = v
		end
	end
	local size = o.size or 24
	local shadow = UiTheme.text({
		Name = "Shadow",
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextWrapped = false,
		ZIndex = frame.ZIndex,
		Parent = frame,
	}, { size = size, font = o.font or UiTheme.HeaderFont, color = C.Outline, stroke = o.stroke or 1 })
	local label = UiTheme.text({
		Name = "Text",
		Size = UDim2.fromScale(1, 1),
		Text = text,
		TextWrapped = false,
		ZIndex = frame.ZIndex + 1,
		Parent = frame,
	}, { size = size, font = o.font or UiTheme.HeaderFont, color = o.color or C.Cream, stroke = o.stroke or 1 })
	label.TextXAlignment = o.align or Enum.TextXAlignment.Center
	shadow.TextXAlignment = label.TextXAlignment
	UiTheme.onScale(shadow, function(kk: number)
		shadow.Position = UDim2.fromOffset(0, math.max(2, math.floor(2 * kk + 0.5)))
	end)
	if props.Parent then
		frame.Parent = props.Parent
	end
	return {
		frame = frame,
		label = label,
		shadow = shadow,
		setText = function(t: string)
			label.Text = t
			shadow.Text = t
		end,
	}
end

-- Kept for older callers: stroke + flat fill on a live label (no UIGradient, owner rule 2026-12-06).
function UiTheme.styleHeader(label: TextLabel | TextButton)
	label.FontFace = UiTheme.HeaderFont
	label.TextColor3 = C.Cream
	if not label:FindFirstChildOfClass("UIStroke") then
		UiTheme.stroke(label, 1)
	end
end

------------------------------------------------------------------ sprites
function UiTheme.image(name: string, props: { [string]: any }?, className: string?): any
	local info = UiAssets.slice(name)
	local img = create(className or "ImageLabel", {
		Name = name,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Image = UiAssets.sprite(name),
	})
	if info.slice then
		img.ScaleType = Enum.ScaleType.Slice
		img.SliceCenter = info.slice
		img.SliceScale = sliceScale
		sliceRegistry[img] = info.size
		img:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
			fitSlice(img, info.size)
		end)
	else
		img.ScaleType = Enum.ScaleType.Fit
	end
	if className == "ImageButton" then
		img.AutoButtonColor = false
	end
	if props then
		for key, v in props do
			if key ~= "Parent" then
				img[key] = v
			end
		end
		if props.Parent then
			img.Parent = props.Parent
		end
	end
	return img
end

-- Swap a sprite in place (same canvas size + SliceCenter for normal/pressed pairs).
function UiTheme.setSprite(img: ImageLabel | ImageButton, name: string)
	img.Image = UiAssets.sprite(name)
	local info = UiAssets.slice(name)
	if info.slice then
		img.SliceCenter = info.slice
	end
end

function UiTheme.glyphImage(glyph: string, props: { [string]: any }?): ImageLabel
	local img: ImageLabel = create("ImageLabel", {
		Name = "Glyph",
		BackgroundTransparency = 1,
		Image = UiAssets.glyph(glyph),
		ScaleType = Enum.ScaleType.Fit,
	})
	if props then
		for key, v in props do
			if key ~= "Parent" then
				(img :: any)[key] = v
			end
		end
		img.Parent = props.Parent
	end
	return img
end

function UiTheme.iconImage(icon: string, props: { [string]: any }?): ImageLabel
	local img: ImageLabel = create("ImageLabel", {
		Name = "Icon",
		BackgroundTransparency = 1,
		Image = UiAssets.icon(icon),
		ScaleType = Enum.ScaleType.Fit,
	})
	if props then
		for key, v in props do
			if key ~= "Parent" then
				(img :: any)[key] = v
			end
		end
		img.Parent = props.Parent
	end
	return img
end

function UiTheme.Panel(props: { [string]: any }?): ImageLabel
	return UiTheme.image("panel_wood", props)
end

function UiTheme.Inset(props: { [string]: any }?): ImageLabel
	return UiTheme.image("panel_inner", props)
end

------------------------------------------------------------------ sound
-- All UI audio goes through UiSounds (ids + sfxVolume). Kept as UiTheme.click for existing callers.
UiTheme.Sounds = UiSounds
function UiTheme.click()
	UiSounds.play("click")
end

------------------------------------------------------------------ press / hover behaviour
type PressState = {
	normal: string?,
	pressed: string?,
	enabled: boolean,
	hovered: boolean,
	down: boolean,
	scale: UIScale,
	content: { GuiObject },
	dropPx: number,
	sound: boolean,
}
local pressStates: { [GuiButton]: PressState } = setmetatable({}, { __mode = "k" }) :: any

local function tweenScale(st: PressState, goal: number, t: number, style: Enum.EasingStyle)
	if UiTheme.isReducedMotion() then
		st.scale.Scale = 1
		return
	end
	TweenService:Create(st.scale, TweenInfo.new(t, style, Enum.EasingDirection.Out), { Scale = goal }):Play()
end

local function setDown(btn: GuiButton, st: PressState, down: boolean)
	if st.down == down then
		return
	end
	st.down = down
	if st.pressed and st.normal and (btn:IsA("ImageButton") or btn:IsA("ImageLabel")) then
		UiTheme.setSprite(btn :: any, if down then st.pressed else st.normal)
	end
	-- Pressed sprites drop the face ~7 px (2x source): nudge content with it.
	local drop = if down then math.floor(st.dropPx * sliceScale + 0.5) else 0
	for _, c in st.content do
		local base = c:GetAttribute("BaseY")
		if type(base) ~= "number" then
			c:SetAttribute("BaseY", c.Position.Y.Offset)
			base = c.Position.Y.Offset
		end
		c.Position = UDim2.new(c.Position.X.Scale, c.Position.X.Offset, c.Position.Y.Scale, (base :: number) + drop)
	end
	if down then
		tweenScale(st, 0.92, 0.06, Enum.EasingStyle.Quad)
	else
		tweenScale(st, if st.hovered then 1.05 else 1, 0.12, Enum.EasingStyle.Back)
	end
end

-- Wires normal/pressed swap, UIScale 0.92 press / 1.05 hover, and the click sound onto any GuiButton.
function UiTheme.attachPress(btn: GuiButton, normal: string?, pressed: string?, content: { GuiObject }?, sound: boolean?)
	local scale: UIScale = btn:FindFirstChild("PressScale") :: any or create("UIScale", { Name = "PressScale", Parent = btn })
	local st: PressState = {
		normal = normal,
		pressed = pressed,
		enabled = true,
		hovered = false,
		down = false,
		scale = scale,
		content = content or {},
		dropPx = 7,
		sound = sound ~= false,
	}
	pressStates[btn] = st
	btn.AutoButtonColor = false
	btn.MouseEnter:Connect(function()
		st.hovered = true
		if st.enabled and not st.down then
			tweenScale(st, 1.05, 0.08, Enum.EasingStyle.Quad)
			-- Hover tick for mouse only (touch fires MouseEnter on tap; the click covers it).
			if st.sound and UserInputService:GetLastInputType() == Enum.UserInputType.MouseMovement then
				UiSounds.play("hover")
			end
		end
	end)
	btn.MouseLeave:Connect(function()
		st.hovered = false
		if st.down then
			setDown(btn, st, false)
		elseif st.enabled then
			tweenScale(st, 1, 0.08, Enum.EasingStyle.Quad)
		end
	end)
	btn.SelectionGained:Connect(function()
		st.hovered = true
		if st.enabled then
			tweenScale(st, 1.05, 0.08, Enum.EasingStyle.Quad)
		end
	end)
	btn.SelectionLost:Connect(function()
		st.hovered = false
		tweenScale(st, 1, 0.08, Enum.EasingStyle.Quad)
	end)
	btn.InputBegan:Connect(function(input: InputObject)
		local t = input.UserInputType
		if st.enabled and (t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch) then
			setDown(btn, st, true)
		end
	end)
	btn.InputEnded:Connect(function(input: InputObject)
		local t = input.UserInputType
		if t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch then
			setDown(btn, st, false)
		end
	end)
	btn.Activated:Connect(function()
		if st.enabled and st.sound then
			UiTheme.click()
		end
	end)
end

------------------------------------------------------------------ Button
export type ButtonStyle = "gold_s" | "gold_m" | "gold_l" | "green" | "red" | "pink" | "sky"
export type ButtonOpts = {
	style: ButtonStyle?,
	text: string?,
	textSize: number?,
	glyph: string?,
	icon: string?,
	props: { [string]: any }?,
	onClick: (() -> ())?,
}
export type ButtonObj = {
	button: ImageButton,
	label: TextLabel,
	setText: (string) -> (),
	setEnabled: (boolean) -> (),
	setStyle: (ButtonStyle) -> (),
}

local function spriteFor(style: string, state: string): string
	if style == "gold_s" or style == "gold_m" or style == "gold_l" then
		return "button_" .. style .. "_" .. state
	end
	return "button_" .. style .. "_" .. state
end

local function labelColorFor(style: string): Color3
	return if string.sub(style, 1, 4) == "gold" then C.Outline else Color3.new(1, 1, 1)
end

function UiTheme.Button(opts: ButtonOpts): ButtonObj
	local style: string = opts.style or "gold_m"
	local btn: ImageButton = UiTheme.image(spriteFor(style, "normal"), nil, "ImageButton")
	btn.Name = "Button"
	btn.Selectable = true
	local info = UiAssets.slice(spriteFor(style, "normal"))
	-- Content area = the face (the painted shadow sits in the bottom ~10% of the canvas).
	local faceFrac = 1 - info.shadow / info.size.Y
	local content: Frame = create("Frame", {
		Name = "Content",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, faceFrac),
		Parent = btn,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.03, 0),
		Parent = content,
	})
	local white = labelColorFor(style) ~= C.Outline
	if opts.glyph or opts.icon then
		local g = if opts.glyph
			then UiTheme.glyphImage(opts.glyph :: string, nil)
			else UiTheme.iconImage(opts.icon :: string, nil)
		g.LayoutOrder = 1
		g.Size = UDim2.fromScale(0.62, 0.62)
		g.SizeConstraint = Enum.SizeConstraint.RelativeYY
		g.Parent = content
	end
	local label = UiTheme.text({
		Name = "Label",
		LayoutOrder = 2,
		Size = UDim2.fromScale(0, 0.8),
		AutomaticSize = Enum.AutomaticSize.X,
		Text = opts.text or "",
		TextWrapped = false,
		Parent = content,
	}, {
		size = opts.textSize or 18,
		font = UiTheme.HeaderFont,
		color = labelColorFor(style),
		stroke = if white then 1 else 0,
	})
	label.Visible = (opts.text or "") ~= ""
	if not (opts.glyph or opts.icon) then
		-- Text-only buttons: fixed box so long labels truncate instead of spilling past the sprite.
		label.AutomaticSize = Enum.AutomaticSize.None
		label.Size = UDim2.fromScale(0.92, 0.8)
		label.TextTruncate = Enum.TextTruncate.AtEnd
	end
	if opts.props then
		for key, v in opts.props do
			if key ~= "Parent" then
				(btn :: any)[key] = v
			end
		end
	end
	UiTheme.attachPress(btn, spriteFor(style, "normal"), spriteFor(style, "pressed"), { content })
	local obj: ButtonObj
	obj = {
		button = btn,
		label = label,
		setText = function(t: string)
			label.Text = t
			label.Visible = t ~= ""
		end,
		setEnabled = function(on: boolean)
			UiTheme.setEnabled(btn, on)
		end,
		setStyle = function(s: ButtonStyle)
			local st = pressStates[btn]
			style = s
			if st then
				st.normal = spriteFor(s, "normal")
				st.pressed = spriteFor(s, "pressed")
			end
			UiTheme.setSprite(btn, spriteFor(s, "normal"))
			label.TextColor3 = labelColorFor(s)
		end,
	}
	if opts.onClick then
		local cb = opts.onClick
		btn.Activated:Connect(function()
			local st = pressStates[btn]
			if st and st.enabled then
				cb()
			end
		end)
	end
	if opts.props and opts.props.Parent then
		btn.Parent = opts.props.Parent
	end
	return obj
end

-- Gray-out = transparency on the painted sprite (no tint) + muted label. Also blocks input.
function UiTheme.setEnabled(btn: GuiButton, enabled: boolean)
	local st = pressStates[btn]
	if st then
		st.enabled = enabled
		if not enabled then
			setDown(btn, st, false)
			st.scale.Scale = 1
		end
	end
	if enabled then
		btn:RemoveTag("Disabled")
	else
		btn:AddTag("Disabled")
	end
	btn.Active = enabled
	pcall(function()
		(btn :: any).Interactable = enabled
	end)
	if btn:IsA("ImageButton") then
		btn.ImageTransparency = if enabled then 0 else 0.45
	end
	local face = btn:FindFirstChild("Face")
	if face and face:IsA("ImageLabel") then
		face.ImageTransparency = if enabled then 0 else 0.45
	end
	for _, d in btn:GetDescendants() do
		if d:IsA("TextLabel") then
			d.TextTransparency = if enabled then 0 else 0.4
		elseif d:IsA("ImageLabel") and d.Name ~= "Face" then
			d.ImageTransparency = if enabled then 0 else 0.45
		end
	end
	if btn:IsA("TextButton") and not btn:FindFirstChild("Face") then
		btn.TextTransparency = if enabled then 0 else 0.35
	end
end

------------------------------------------------------------------ Tab
export type TabObj = { button: ImageButton, label: TextLabel, setSelected: (boolean) -> () }

function UiTheme.Tab(text: string, glyph: string?, props: { [string]: any }?, onClick: (() -> ())?): TabObj
	local btn: ImageButton = UiTheme.image("tab_wood_unselected", nil, "ImageButton")
	btn.Name = "Tab"
	local content: Frame = create("Frame", {
		Name = "Content",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 0.88),
		Parent = btn,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.04, 0),
		Parent = content,
	})
	if glyph then
		UiTheme.glyphImage(glyph, {
			LayoutOrder = 1,
			Size = UDim2.fromScale(0.6, 0.6),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			Parent = content,
		})
	end
	local label = UiTheme.text({
		Name = "Label",
		LayoutOrder = 2,
		Size = UDim2.fromScale(0, 0.8),
		AutomaticSize = Enum.AutomaticSize.X,
		Text = text,
		TextWrapped = false,
		Parent = content,
	}, { size = 12, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	if props then
		for key, v in props do
			if key ~= "Parent" then
				(btn :: any)[key] = v
			end
		end
	end
	UiTheme.attachPress(btn, nil, nil, { content })
	if onClick then
		btn.Activated:Connect(onClick)
	end
	if props and props.Parent then
		btn.Parent = props.Parent
	end
	return {
		button = btn,
		label = label,
		setSelected = function(on: boolean)
			UiTheme.setSprite(btn, if on then "tab_wood_selected" else "tab_wood_unselected")
			-- Selected tab is raised 8 px (2x) in the sprite: lift its content with it.
			content.Position = UDim2.fromOffset(0, if on then -math.floor(8 * sliceScale + 0.5) else 0)
			label.TextColor3 = if on then C.Outline else C.Cream
			local s = label:FindFirstChildOfClass("UIStroke")
			if s then
				s.Enabled = not on
			end
		end,
	}
end

------------------------------------------------------------------ small pieces
export type PillObj = { frame: ImageLabel, label: TextLabel }

function UiTheme.PricePill(props: { [string]: any }): PillObj
	local pill: ImageLabel = UiTheme.image("price_pill_gold", props)
	pill.Name = "PricePill"
	local label = UiTheme.text({
		Name = "Price",
		Size = UDim2.fromScale(1, 0.86),
		Text = "—",
		TextWrapped = false,
		Parent = pill,
	}, { size = 15, font = UiTheme.PriceFont, color = C.Outline })
	return { frame = pill, label = label }
end

function UiTheme.Tag(kind: "best_value" | "most_popular", props: { [string]: any }?): ImageLabel
	local tag: ImageLabel = UiTheme.image("tag_" .. kind, props)
	tag.Name = "Tag"
	return tag
end

function UiTheme.RarityFrame(rarity: string, props: { [string]: any }?, className: string?): any
	local r = string.lower(rarity)
	if r ~= "common" and r ~= "rare" and r ~= "epic" and r ~= "legendary" then
		r = "common"
	end
	return UiTheme.image("rarity_frame_" .. r, props, className)
end

export type BarObj = { frame: ImageLabel, clip: Frame, fill: ImageLabel, set: (number, boolean?) -> (), setFill: (string) -> () }

-- Track + fill in a ClipsDescendants frame. The fill keeps the track's full pixel size so its painted caps never
-- squash; only the clip frame's width animates (UI_STYLE §2.2).
function UiTheme.ProgressBar(fillColor: "gold" | "green", props: { [string]: any }?): BarObj
	local bg: ImageLabel = UiTheme.image("progress_bar_bg", props)
	bg.Name = "Bar"
	local clip: Frame = create("Frame", {
		Name = "Clip",
		BackgroundTransparency = 1,
		ClipsDescendants = true,
		Size = UDim2.fromScale(0, 1),
		Parent = bg,
	})
	local fill: ImageLabel = UiTheme.image("progress_bar_fill_" .. fillColor, { Name = "Fill", Parent = clip })
	local function sync()
		fill.Size = UDim2.fromOffset(bg.AbsoluteSize.X, bg.AbsoluteSize.Y)
	end
	bg:GetPropertyChangedSignal("AbsoluteSize"):Connect(sync)
	sync()
	local current = -1
	return {
		frame = bg,
		clip = clip,
		fill = fill,
		set = function(ratio: number, instant: boolean?)
			ratio = math.clamp(ratio, 0, 1)
			if ratio == current then
				return
			end
			current = ratio
			local goal = UDim2.fromScale(ratio, 1)
			if instant or UiTheme.isReducedMotion() then
				clip.Size = goal
			else
				TweenService:Create(clip, TweenInfo.new(0.2, Enum.EasingStyle.Quad), { Size = goal }):Play()
			end
		end,
		setFill = function(c: string)
			UiTheme.setSprite(fill, "progress_bar_fill_" .. c)
		end,
	}
end

function UiTheme.RoundIconButton(glyph: string, props: { [string]: any }?, onClick: (() -> ())?): ImageButton
	local btn: ImageButton = UiTheme.image("round_button_wood_normal", nil, "ImageButton")
	btn.Name = "RoundButton"
	-- Face is the top ~92% of the 96x96 canvas (8 px shadow).
	local g = UiTheme.glyphImage(glyph, {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.46),
		Size = UDim2.fromScale(0.6, 0.6),
	})
	g.Parent = btn
	if props then
		for key, v in props do
			if key ~= "Parent" then
				(btn :: any)[key] = v
			end
		end
	end
	UiTheme.attachPress(btn, "round_button_wood_normal", "round_button_wood_pressed", { g })
	if onClick then
		btn.Activated:Connect(onClick)
	end
	if props and props.Parent then
		btn.Parent = props.Parent
	end
	return btn
end

function UiTheme.CloseButton(props: { [string]: any }?, onClick: (() -> ())?): ImageButton
	local btn: ImageButton = UiTheme.image("close_button_normal", nil, "ImageButton")
	btn.Name = "Close"
	if props then
		for key, v in props do
			if key ~= "Parent" then
				(btn :: any)[key] = v
			end
		end
	end
	UiTheme.attachPress(btn, "close_button_normal", "close_button_pressed", {})
	if onClick then
		btn.Activated:Connect(onClick)
	end
	if props and props.Parent then
		btn.Parent = props.Parent
	end
	return btn
end

export type ToggleObj = { button: ImageButton, set: (boolean) -> () }

function UiTheme.Toggle(on: boolean, props: { [string]: any }?, onChange: ((boolean) -> ())?): ToggleObj
	local btn: ImageButton = UiTheme.image(if on then "toggle_on" else "toggle_off", nil, "ImageButton")
	btn.Name = "Toggle"
	if props then
		for key, v in props do
			if key ~= "Parent" then
				(btn :: any)[key] = v
			end
		end
	end
	UiTheme.attachPress(btn, nil, nil, {})
	local state = on
	local function set(v: boolean)
		state = v
		UiTheme.setSprite(btn, if v then "toggle_on" else "toggle_off")
	end
	if onChange then
		btn.Activated:Connect(function()
			onChange(not state)
		end)
	end
	if props and props.Parent then
		btn.Parent = props.Parent
	end
	return { button = btn, set = set }
end

export type CurrencyPillObj = { frame: Frame, amount: TextLabel, icon: ImageLabel, punch: UIScale }

-- Frame (sized by caller) -> Bg (currency_pill_bg, 0.8 W) + Icon (3D, 1.12 H, covers only the left cap) + Amount.
function UiTheme.CurrencyPill(icon: string, props: { [string]: any }): CurrencyPillObj
	local frame: Frame = create("Frame", { BackgroundTransparency = 1, Name = props.Name or "CurrencyPill" })
	for key, v in props do
		if key ~= "Parent" and key ~= "Name" then
			(frame :: any)[key] = v
		end
	end
	local punch: UIScale = create("UIScale", { Name = "Punch", Scale = 1, Parent = frame })
	-- Feedback #3 UI cutoff: the icon used to be 1.35x the pill height and sat high, so it poked above the
	-- frame (clipped by the top inset) and covered a big piece of the bar's left end. Now 1.12x, centred, and
	-- the bar starts further right: the icon only covers the rounded cap.
	UiTheme.image("currency_pill_bg", {
		Name = "Bg",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.fromScale(1, 0.5),
		Size = UDim2.fromScale(0.8, 1),
		Parent = frame,
	})
	local iconImg = UiTheme.iconImage(icon, {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0, 0.5),
		Size = UDim2.fromScale(1.12, 1.12),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 3,
		Parent = frame,
	})
	local amount = UiTheme.text({
		Name = "Amount",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(0.95, 0),
		Size = UDim2.fromScale(0.62, 0.86),
		Text = "0",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Center,
		ZIndex = 2,
		Parent = frame,
	}, { size = 18, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	if props.Parent then
		frame.Parent = props.Parent
	end
	return { frame = frame, amount = amount, icon = iconImg, punch = punch }
end

-- Header plank with a live Fredoka title (dark stroke + hard shadow, no gradient).
export type HeaderObj = { plank: ImageLabel, title: TitleObj }
function UiTheme.Header(text: string, props: { [string]: any }, textSize: number?): HeaderObj
	local plank: ImageLabel = UiTheme.image("header_plank", props)
	plank.Name = "Header"
	local title = UiTheme.Title(text, {
		Name = "Title",
		Size = UDim2.fromScale(1, 0.8),
		ZIndex = plank.ZIndex + 1,
		Parent = plank,
	}, { size = textSize or 26 })
	return { plank = plank, title = title }
end

-- One-shot 1 -> 1.15 -> 1 punch on a UIScale (count-up pills, heat).
function UiTheme.punch(scale: UIScale, peak: number?)
	if UiTheme.isReducedMotion() then
		return
	end
	scale.Scale = 1
	local up = TweenService:Create(scale, TweenInfo.new(0.08, Enum.EasingStyle.Quad), { Scale = peak or 1.15 })
	up.Completed:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.15, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end)
	up:Play()
end

------------------------------------------------------------------ modals
-- Panel open: dim 0 -> 0.45 (0.15 s), wrapper UIScale 0.85 -> 1 (0.22 s Back Out). Reduced motion: no scale.
function UiTheme.modalOpen(gui: ScreenGui, dim: GuiObject, scale: UIScale)
	gui.Enabled = true
	UiSounds.play("open")
	if UiTheme.isReducedMotion() then
		dim.BackgroundTransparency = 0.45
		scale.Scale = 1
		return
	end
	dim.BackgroundTransparency = 1
	scale.Scale = 0.85
	TweenService:Create(dim, TweenInfo.new(0.15), { BackgroundTransparency = 0.45 }):Play()
	TweenService:Create(scale, TweenInfo.new(0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
end

-- Panel close: always faster than open (0.12 s Quad In), then disables the ScreenGui.
function UiTheme.modalClose(gui: ScreenGui, dim: GuiObject, scale: UIScale, isStillClosed: () -> boolean)
	UiSounds.play("close")
	if UiTheme.isReducedMotion() then
		gui.Enabled = false
		return
	end
	TweenService:Create(dim, TweenInfo.new(0.12), { BackgroundTransparency = 1 }):Play()
	local tw = TweenService:Create(scale, TweenInfo.new(0.12, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Scale = 0.9 })
	tw.Completed:Connect(function()
		if isStillClosed() then
			gui.Enabled = false
		end
	end)
	tw:Play()
end

------------------------------------------------------------------ legacy skin (TouchButtons)
export type Variant = "Gold" | "Blue" | "Orange" | "Panel" | "Gumdrop"

-- Re-skins a code-built TextButton: transparent background, a painted sprite "Face" child, and a mirrored
-- "Label" (fixed TextSize, cream + stroke on wood). radius given -> round wood button; otherwise a pill sprite.
function UiTheme.styleButton(btn: GuiButton, variant: Variant?, radius: UDim?)
	btn.AutoButtonColor = false
	btn.BorderSizePixel = 0
	btn.BackgroundTransparency = 1
	local round = radius ~= nil
	local style = if variant == "Gumdrop" then "pink" elseif variant == "Blue" then "sky" else "gold_m"
	local normal = if round then "round_button_wood_normal" else "button_" .. style .. "_normal"
	local pressed = if round then "round_button_wood_pressed" else "button_" .. style .. "_pressed"
	local face: ImageLabel = UiTheme.image(normal, {
		Name = "Face",
		Size = UDim2.fromScale(1, 1),
		ZIndex = btn.ZIndex,
		Parent = btn,
	})
	local content: { GuiObject } = {}
	if btn:IsA("TextButton") then
		local tb = btn :: TextButton
		local lbl = UiTheme.text({
			Name = "Label",
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.46),
			Size = UDim2.fromScale(0.86, 0.5),
			Text = tb.Text,
			ZIndex = btn.ZIndex + 1,
			Parent = btn,
		}, {
			size = 12,
			font = UiTheme.HeaderFont,
			color = if round or style ~= "gold_m" then C.Cream else C.Outline,
			stroke = if round or style ~= "gold_m" then 1 else 0,
		})
		tb.TextTransparency = 1
		tb.TextScaled = false
		tb:GetPropertyChangedSignal("Text"):Connect(function()
			lbl.Text = tb.Text
		end)
		table.insert(content, lbl)
		-- Padding on the button would squeeze the face; content is positioned explicitly instead.
		local pad = btn:FindFirstChildOfClass("UIPadding")
		if pad then
			pad:Destroy()
		end
	end
	-- Swap sprites on the Face child (the button itself is transparent).
	local st = { normal = normal, pressed = pressed }
	UiTheme.attachPress(btn, nil, nil, content)
	btn.InputBegan:Connect(function(input: InputObject)
		local t = input.UserInputType
		if btn.Active and (t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch) then
			UiTheme.setSprite(face, st.pressed)
		end
	end)
	local function up()
		UiTheme.setSprite(face, st.normal)
	end
	btn.InputEnded:Connect(up)
	btn.MouseLeave:Connect(up)
end

function UiTheme.minTouch(parent: Instance)
	create("UISizeConstraint", { MinSize = Vector2.new(44, 44), Parent = parent })
end

-- Code-built fallback only for hairline/indicator dots (UI_STYLE §2.5); never on sliced images.
function UiTheme.corner(parent: Instance, radius: UDim?): UICorner
	return create("UICorner", { CornerRadius = radius or UiTheme.Radius, Parent = parent })
end

------------------------------------------------------------------ StyleSheet tokens + ScreenGuis
local styleSheet: any = nil
local stylingOk = false

local function buildSheet(): any
	local sheet = create("StyleSheet", { Name = "CritterTheme" })
	for name, color in C do
		sheet:SetAttribute(name, color)
	end
	sheet:SetAttribute("SliceScale", sliceScale)
	sheet:SetAttribute("TextStroke", strokePx)
	return sheet
end

function UiTheme.init()
	if stylingOk then
		return
	end
	local ok, sheetOrErr = pcall(buildSheet)
	if ok then
		styleSheet = sheetOrErr
		stylingOk = true
		local playerScripts = Players.LocalPlayer:FindFirstChildOfClass("PlayerScripts")
		pcall(function()
			styleSheet.Parent = playerScripts or Players.LocalPlayer
		end)
	end
	local function hookCamera()
		local cam = workspace.CurrentCamera
		if cam then
			cam:GetPropertyChangedSignal("ViewportSize"):Connect(function()
				applyBreakpoints()
				if styleSheet then
					styleSheet:SetAttribute("SliceScale", sliceScale)
					styleSheet:SetAttribute("TextStroke", strokePx)
				end
			end)
		end
		applyBreakpoints()
	end
	hookCamera()
	workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(hookCamera)
	-- Warm the texture cache for the shared sprites (not icons: those load per shop tab).
	task.spawn(function()
		local list = {}
		for name in UiAssets.Sprites do
			table.insert(list, UiAssets.sprite(name))
		end
		pcall(function()
			game:GetService("ContentProvider"):PreloadAsync(list)
		end)
	end)
end

function UiTheme.isStyling(): boolean
	return stylingOk
end

function UiTheme.link(gui: Instance)
	if not stylingOk then
		return
	end
	pcall(function()
		create("StyleLink", { Name = "ThemeLink", StyleSheet = styleSheet, Parent = gui })
	end)
end

function UiTheme.screenGui(name: string, displayOrder: number?): ScreenGui
	local gui: ScreenGui = create("ScreenGui", {
		Name = name,
		ResetOnSpawn = false,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets,
		DisplayOrder = displayOrder or 0,
	})
	UiTheme.link(gui)
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	return gui
end

return UiTheme
