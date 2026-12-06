--!strict
-- ToastController: NotifyToast + NotifyPayout -> top-right toasts. Max 3 on screen, ~2.5 s each,
-- extra toasts wait in a short queue (oldest dropped past 6).
--
-- ScreenGui "Toasts" (DisplayOrder 20, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   ThemeLink (StyleLink)
--   Stack (Frame, AnchorPoint (1,0), Position {0.99,0},{0.01,0}, Size {0.3,0},{0.3,0}, transparent)
--     UIAspectRatioConstraint (2.2)
--     UIListLayout (Vertical, Right aligned, Padding 0.03 scale)
--     Toast_<n> (Frame, Size {1,0},{0.3,0}, $Panel fill, UICorner, UIStroke #1A1A2E)
--       Accent (Frame, left bar, 0.025 wide)
--       Text (TextLabel, TextScaled, Builder Sans)

local TweenService = game:GetService("TweenService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)

local create = UiTheme.create
local C = UiTheme.Colors

local ToastController = {}

local MAX_VISIBLE = 3
local MAX_QUEUED = 6
local LIFETIME = 2.5

-- Localization keys -> English. Unknown codes are humanized. "{name}" is replaced by args.name.
local TEXT: { [string]: string } = {
	RateLimited = "",
	BadPayload = "",
	WrongRole = "You can't do that in this role.",
	WrongState = "Not right now!",
	TooFar = "Get a bit closer.",
	OnCooldown = "Still recharging...",
	NotOwner = "That's not your den.",
	NotEnoughCrumbs = "Not enough Crumbs.",
	NotEnoughCaps = "Not enough Shiny Caps.",
	BagFull = "Your bag is full! Head home.",
	PantryFull = "Your pantry is full.",
	MaxLevel = "Already at max level.",
	Locked = "That's locked for now.",
	ZoneClosed = "This shop is closed. Come back after restock!",
	RangerCapFull = "Ranger spots are full. You're in the queue.",
	NotEligible = "That isn't available for you.",
	AlreadyClaimed = "Already claimed.",
	Unavailable = "That's unavailable right now.",
	DataNotLoaded = "Still loading your den...",
	den_raided = "Someone is sneaking snacks from your den!",
	shop_busy = "Finish your heist first, then visit the shop.",
	coming_soon = "Coming soon!",
	bot_outrun = "You outran the Ranger! +{crumbs} Crumbs",
	bot_ko = "Bonked a rival Bandit! +{crumbs} Crumbs",
}

local PAYOUT_TEXT: { [string]: string } = {
	Sell = "Sold!",
	FirstHaul = "First haul bonus!",
	DenJar = "Crumb Jar collected",
	DenIncomeAuto = "Den income",
	RangerSalary = "Patrol pay",
	CatchBounty = "Catch bounty",
	ReturnBonus = "Snacks returned",
	PatrolBeacon = "Beacon visited",
	GoldenAssist = "Golden assist",
	Purchase = "Thanks for your support!",
	Gift = "You got a gift!",
	Reward = "Reward claimed",
	AdDouble = "Haul doubled!",
	Leftovers = "Leftovers from last season",
}

type QueuedToast = { text: string, accent: Color3 }

local stack: Frame
local visible = 0
local queue: { QueuedToast } = {}
local counter = 0

local function humanize(code: string): string
	local s = string.gsub(code, "_", " ")
	s = string.gsub(s, "(%l)(%u)", "%1 %2")
	return (string.gsub(s, "^%l", string.upper))
end

local function formatArgs(template: string, args: any): string
	if type(args) ~= "table" then
		return template
	end
	return (string.gsub(template, "{(%w+)}", function(key: string): string
		local v = args[key]
		return if v ~= nil then tostring(v) else "{" .. key .. "}"
	end))
end

local function showNext()
	if visible >= MAX_VISIBLE or #queue == 0 then
		return
	end
	local item = table.remove(queue, 1) :: QueuedToast
	visible += 1
	counter += 1

	local toast: Frame = create("Frame", {
		Name = "Toast_" .. counter,
		LayoutOrder = counter,
		Size = UDim2.fromScale(1, 0.3),
		BackgroundColor3 = C.Panel,
		BackgroundTransparency = 0.08,
		Parent = stack,
	})
	UiTheme.corner(toast)
	UiTheme.stroke(toast, 2)
	create("Frame", {
		Name = "Accent",
		Size = UDim2.fromScale(0.025, 0.7),
		Position = UDim2.fromScale(0.03, 0.15),
		BackgroundColor3 = item.accent,
		BorderSizePixel = 0,
		Parent = toast,
	})
	local label: TextLabel = create("TextLabel", {
		Name = "Text",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.09, 0.12),
		Size = UDim2.fromScale(0.87, 0.76),
		Text = item.text,
		TextScaled = true,
		TextWrapped = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		FontFace = UiTheme.BodyFont,
		TextColor3 = C.Text,
		Parent = toast,
	})
	create("UITextSizeConstraint", { MaxTextSize = 28, Parent = label })

	local reduced = UiTheme.isReducedMotion()
	if not reduced then
		local scale: UIScale = create("UIScale", { Scale = 0.85, Parent = toast })
		TweenService:Create(scale, TweenInfo.new(0.15, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end

	task.delay(LIFETIME, function()
		local fade = TweenInfo.new(if reduced then 0 else 0.2)
		TweenService:Create(toast, fade, { BackgroundTransparency = 1 }):Play()
		TweenService:Create(label, fade, { TextTransparency = 1 }):Play()
		task.wait(if reduced then 0 else 0.2)
		toast:Destroy()
		visible -= 1
		showNext()
	end)
end

function ToastController.show(text: string, accent: Color3?)
	if text == "" then
		return
	end
	table.insert(queue, { text = text, accent = accent or C.Gold })
	while #queue > MAX_QUEUED do
		table.remove(queue, 1)
	end
	showNext()
end

-- Show a toast from a localization code (also used by other controllers).
function ToastController.showCode(code: string, args: any?)
	local template = TEXT[code]
	if template == nil then
		template = humanize(code)
	end
	ToastController.show(formatArgs(template, args), C.Gold)
end

local function formatNumber(n: number): string
	local s = tostring(math.floor(math.abs(n) + 0.5))
	local rev = string.reverse(s)
	local withCommas = string.gsub(rev, "(%d%d%d)", "%1,")
	local out = string.reverse(withCommas)
	if string.sub(out, 1, 1) == "," then
		out = string.sub(out, 2)
	end
	return out
end

function ToastController.init()
	local gui = UiTheme.screenGui("Toasts", 20)
	stack = create("Frame", {
		Name = "Stack",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(0.99, 0.01),
		Size = UDim2.fromScale(0.3, 0.3),
		BackgroundTransparency = 1,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 2.2, Parent = stack })
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		HorizontalAlignment = Enum.HorizontalAlignment.Right,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.03, 0),
		Parent = stack,
	})

	Net.on("NotifyToast", function(payload: any)
		if type(payload) == "table" and type(payload.code) == "string" then
			ToastController.showCode(payload.code, payload.args)
		end
	end)

	Net.on("NotifyPayout", function(payload: any)
		if type(payload) ~= "table" or type(payload.amount) ~= "number" or payload.amount <= 0 then
			return
		end
		local source = tostring(payload.source)
		local label = PAYOUT_TEXT[source] or humanize(source)
		local unit = if source == "Purchase" or source == "Gift" then "" else " Crumbs"
		local text = if unit == "" then label else ("+%s%s  %s"):format(formatNumber(payload.amount), unit, label)
		ToastController.show(text, C.Crumb)
	end)
end

return ToastController
