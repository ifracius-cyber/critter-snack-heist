--!strict
-- UiTheme: one StyleSheet built in code (UI Styling: StyleSheet / StyleRule / StyleLink).
--
-- Tokens (StyleSheet attributes, referenced as "$Name" in rules):
--   $Gold $GoldDark $CatcherBlue $CatcherBlueDark $RobberOrange $RobberOrangeDark
--   $Stroke (#1A1A2E) $Radius (UDim 0.25) $Crumb $Gumdrop $GumdropDark $Panel $PanelDark $Disabled $Text
--
-- Rules (tags are CollectionService tags on GuiObjects):
--   .Btn                      AutoButtonColor off, body font, white text   + child ::UIScale Scale 1
--   .Btn:Press                child ::UIScale Scale 0.92 (press punch)
--   .BtnGold/.BtnBlue/.BtnOrange/.BtnPanel/.BtnGumdrop   fill token; :Hover/:Press darker token
--   .Disabled                 $Disabled fill (Priority 100)
--   .Header                   header font, white text
-- Every rule gets SetPropertyTransitions({["*"] = 0.08 s Quad}).
--
-- Robustness: base properties (colors, fonts, UICorner, UIStroke) are ALWAYS set directly on the
-- instance too; style rules override them when Styling works. If the Styling API is unavailable
-- (pcall fails) the module falls back to direct properties plus a small code press effect.

local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")

local UiTheme = {}

UiTheme.Colors = {
	Gold = Color3.fromRGB(255, 196, 46),
	GoldDark = Color3.fromRGB(214, 150, 20),
	CatcherBlue = Color3.fromRGB(64, 156, 255),
	CatcherBlueDark = Color3.fromRGB(36, 110, 200),
	RobberOrange = Color3.fromRGB(255, 140, 50),
	RobberOrangeDark = Color3.fromRGB(204, 98, 24),
	Stroke = Color3.fromHex("1A1A2E"),
	Crumb = Color3.fromRGB(214, 160, 92),
	Gumdrop = Color3.fromRGB(236, 72, 153),
	GumdropDark = Color3.fromRGB(180, 40, 110),
	Panel = Color3.fromRGB(44, 46, 74),
	PanelDark = Color3.fromRGB(30, 31, 52),
	Disabled = Color3.fromRGB(128, 128, 140),
	Text = Color3.fromRGB(255, 255, 255),
	Good = Color3.fromRGB(88, 204, 98),
	Danger = Color3.fromRGB(235, 70, 70),
}
UiTheme.Radius = UDim.new(0.25, 0)

export type Variant = "Gold" | "Blue" | "Orange" | "Panel" | "Gumdrop"

local VARIANT_COLORS: { [string]: { base: Color3, dark: Color3, baseToken: string, darkToken: string } } = {
	Gold = { base = UiTheme.Colors.Gold, dark = UiTheme.Colors.GoldDark, baseToken = "$Gold", darkToken = "$GoldDark" },
	Blue = {
		base = UiTheme.Colors.CatcherBlue,
		dark = UiTheme.Colors.CatcherBlueDark,
		baseToken = "$CatcherBlue",
		darkToken = "$CatcherBlueDark",
	},
	Orange = {
		base = UiTheme.Colors.RobberOrange,
		dark = UiTheme.Colors.RobberOrangeDark,
		baseToken = "$RobberOrange",
		darkToken = "$RobberOrangeDark",
	},
	Panel = { base = UiTheme.Colors.Panel, dark = UiTheme.Colors.PanelDark, baseToken = "$Panel", darkToken = "$PanelDark" },
	Gumdrop = {
		base = UiTheme.Colors.Gumdrop,
		dark = UiTheme.Colors.GumdropDark,
		baseToken = "$Gumdrop",
		darkToken = "$GumdropDark",
	},
}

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

local PRESS_TWEEN = TweenInfo.new(0.08, Enum.EasingStyle.Quad)

local styleSheet: any = nil
local stylingOk = false

-- Generic instance builder. Returns `any` so property tables stay terse under --!strict.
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

local function newRule(parent: any, selector: string, props: { [string]: any }, priority: number?): any
	local rule = create("StyleRule")
	rule.Selector = selector
	if priority then
		rule.Priority = priority
	end
	rule:SetProperties(props)
	pcall(function()
		rule:SetPropertyTransitions({ ["*"] = PRESS_TWEEN })
	end)
	rule.Parent = parent
	return rule
end

local function buildSheet(): any
	local sheet = create("StyleSheet", { Name = "CritterTheme" })
	for name, color in UiTheme.Colors do
		sheet:SetAttribute(name, color)
	end
	sheet:SetAttribute("Radius", UiTheme.Radius)

	local btn = newRule(sheet, ".Btn", {
		AutoButtonColor = false,
		BorderSizePixel = 0,
		TextColor3 = "$Text",
		FontFace = UiTheme.BodyFont,
	})
	newRule(btn, "::UIScale", { Scale = 1 })
	local pressed = newRule(sheet, ".Btn:Press", {}, 10)
	newRule(pressed, "::UIScale", { Scale = 0.92 })

	for variant, c in VARIANT_COLORS do
		newRule(sheet, ".Btn" .. variant, { BackgroundColor3 = c.baseToken }, 5)
		newRule(sheet, ".Btn" .. variant .. ":Hover", { BackgroundColor3 = c.darkToken }, 6)
		newRule(sheet, ".Btn" .. variant .. ":Press", { BackgroundColor3 = c.darkToken }, 7)
	end
	newRule(sheet, ".Disabled", { BackgroundColor3 = "$Disabled" }, 100)
	newRule(sheet, ".Header", { FontFace = UiTheme.HeaderFont, TextColor3 = "$Text" })
	return sheet
end

function UiTheme.init()
	if styleSheet or stylingOk then
		return
	end
	local ok, sheetOrErr = pcall(buildSheet)
	if ok then
		styleSheet = sheetOrErr
		stylingOk = true
		-- Keep the sheet somewhere client-local so StyleLinks can reference it.
		local playerScripts = Players.LocalPlayer:FindFirstChildOfClass("PlayerScripts")
		pcall(function()
			styleSheet.Parent = playerScripts or Players.LocalPlayer
		end)
	else
		warn("[UiTheme] UI Styling unavailable, using direct properties:", sheetOrErr)
	end
end

function UiTheme.isStyling(): boolean
	return stylingOk
end

-- Adds a StyleLink to a LayerCollector (ScreenGui). No-op without Styling.
function UiTheme.link(gui: Instance)
	if not stylingOk then
		return
	end
	pcall(function()
		create("StyleLink", { Name = "ThemeLink", StyleSheet = styleSheet, Parent = gui })
	end)
end

function UiTheme.isReducedMotion(): boolean
	return Players.LocalPlayer:GetAttribute("LocalReducedMotion") == true
end

function UiTheme.corner(parent: Instance, radius: UDim?): UICorner
	return create("UICorner", { CornerRadius = radius or UiTheme.Radius, Parent = parent })
end

function UiTheme.stroke(parent: Instance, thickness: number?, color: Color3?): UIStroke
	return create("UIStroke", {
		Color = color or UiTheme.Colors.Stroke,
		Thickness = thickness or 3,
		LineJoinMode = Enum.LineJoinMode.Round,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		Parent = parent,
	})
end

-- Touch targets never smaller than 44 x 44 pt.
function UiTheme.minTouch(parent: Instance)
	create("UISizeConstraint", { MinSize = Vector2.new(44, 44), Parent = parent })
end

-- Header text: header font, #1A1A2E stroke ~3 that scales with text, Round joins, vertical gradient.
function UiTheme.styleHeader(label: TextLabel | TextButton)
	label.FontFace = UiTheme.HeaderFont
	label.TextColor3 = UiTheme.Colors.Text
	label:AddTag("Header")
	-- TODO(verify in Studio): StrokeSizingMode.ScaledSize exists; confirm how Thickness is interpreted
	-- in that mode before switching to it. Fixed 3 px until then.
	create("UIStroke", {
		Color = UiTheme.Colors.Stroke,
		Thickness = 3,
		LineJoinMode = Enum.LineJoinMode.Round,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual,
		Parent = label,
	})
	create("UIGradient", {
		Rotation = 90,
		Color = ColorSequence.new(Color3.fromRGB(255, 255, 255), Color3.fromRGB(255, 226, 150)),
		Parent = label,
	})
end

local function attachFallbackPress(btn: GuiButton, variant: string)
	local c = VARIANT_COLORS[variant] or VARIANT_COLORS.Gold
	local scale: UIScale = btn:FindFirstChildOfClass("UIScale") or create("UIScale", { Parent = btn })
	local function setPressed(down: boolean)
		if btn:HasTag("Disabled") then
			return
		end
		local reduced = UiTheme.isReducedMotion()
		local goalScale = if down and not reduced then 0.92 else 1
		TweenService:Create(scale, PRESS_TWEEN, { Scale = goalScale }):Play()
		TweenService:Create(btn, PRESS_TWEEN, { BackgroundColor3 = if down then c.dark else c.base }):Play()
	end
	btn.InputBegan:Connect(function(input: InputObject)
		local t = input.UserInputType
		if t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch then
			setPressed(true)
		end
	end)
	btn.InputEnded:Connect(function(input: InputObject)
		local t = input.UserInputType
		if t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.Touch then
			setPressed(false)
		end
	end)
	btn.MouseLeave:Connect(function()
		setPressed(false)
	end)
end

-- Applies the button look. Structural children (UICorner, UIStroke) are always created in code.
function UiTheme.styleButton(btn: GuiButton, variant: Variant?, radius: UDim?)
	local v: string = variant or "Gold"
	local c = VARIANT_COLORS[v] or VARIANT_COLORS.Gold
	btn.AutoButtonColor = false
	btn.BorderSizePixel = 0
	btn.BackgroundColor3 = c.base
	if btn:IsA("TextButton") then
		btn.FontFace = UiTheme.BodyFont
		btn.TextColor3 = UiTheme.Colors.Text
	end
	if not btn:FindFirstChildOfClass("UICorner") then
		UiTheme.corner(btn, radius)
	end
	if not btn:FindFirstChildOfClass("UIStroke") then
		-- 3 px, darker than the fill.
		UiTheme.stroke(btn, 3, c.dark:Lerp(UiTheme.Colors.Stroke, 0.5))
	end
	pcall(function()
		create("UIShadow", { BlurRadius = 4, Offset = UDim2.fromOffset(0, 4), Parent = btn })
	end)
	btn:AddTag("Btn")
	btn:AddTag("Btn" .. v)
	if not stylingOk then
		attachFallbackPress(btn, v)
	end
end

-- Gray = disabled. Also blocks input so a broken style can never leave a live-looking dead button.
function UiTheme.setEnabled(btn: GuiButton, enabled: boolean)
	if enabled then
		btn:RemoveTag("Disabled")
	else
		btn:AddTag("Disabled")
	end
	btn.Active = enabled
	pcall(function()
		(btn :: any).Interactable = enabled
	end)
	if btn:IsA("TextButton") then
		btn.TextTransparency = if enabled then 0 else 0.35
	end
	if not stylingOk then
		local v = "Gold"
		for name in VARIANT_COLORS do
			if btn:HasTag("Btn" .. name) then
				v = name
			end
		end
		btn.BackgroundColor3 = if enabled then VARIANT_COLORS[v].base else UiTheme.Colors.Disabled
	end
end

-- Standard ScreenGui with safe insets and the theme linked.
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
