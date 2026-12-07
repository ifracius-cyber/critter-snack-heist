--!strict
-- ToastController: NotifyToast + NotifyPayout -> top-right toasts. Max 3 on screen, ~2.5 s each,
-- extra toasts wait in a short queue (oldest dropped past 6).
--
-- ScreenGui "Toasts" (DisplayOrder 20, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   Stack (Frame, AnchorPoint (1,0), Position {0.99,0},{0.02,0}, Size {0.78,0},{0.36,0} RelativeYY, transparent)
--     UIListLayout (Vertical, Right aligned, Padding 0.03 scale)
--     Toast_<n> (Frame {1,0},{0.3,0}) -> Plank (header_plank, Slice), Icon (currency_crumbs 3D | glyph star/info),
--       Text (TextLabel, Builder Sans Bold 13 fixed size, dark brown)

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
	NotEnoughGumdrops = "Not enough Gumdrops.",
	RangerShiftWarn = "1 minute left on your Ranger shift!",
	RangerShiftEnded = "Your Ranger shift is over. Thanks for keeping Crumbton safe!",
	RangerShiftEndedExit = "You left your patrol: back to Civilian.",
	RangerReEnlist = "You can sign up as a Ranger again in {seconds}s.",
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
	code_redeemed = "Code {code}: {reward}",
	InvalidCode = "That code doesn't exist.",
	CodeExpired = "That code has expired.",
	bot_outrun = "You outran the Ranger! +{crumbs} Crumbs",
	bot_ko = "Bonked a rival Bandit! +{crumbs} Crumbs",
	current_too_strong = "The current's too strong, head back to shore!",
	swim_out_loot = "You swam out mid-fight, your loot washed ashore!",
	townsfolk_called = "{name} called the Rangers on you!",
	holdup_taken = "Someone else already has their paws up.",
	ranger_spotted = "A Ranger spotted you!",
	-- hold-to-transform (C7, TransformService; reuses the bandana rule codes)
	transform_interrupted = "Ouch! Transform interrupted.",
	under_map_rescue = "Whoops, you slipped under the town! Back you go.",
	bandana_locked_carrying = "Drop your snacks first to go back to Civilian.",
	bandana_locked_zone = "Leave the shop first to go back to Civilian.",
	bandana_locked_calm = "Stay calm a few seconds before going back to Civilian.",
	bandit_locked = "You're a Bandit now! Leave town or get knocked out to be a Civilian again.",
	-- C9 Sell Stations (EconomyService prompt) / C10 Exit Points / C11 Big Heists
	station_sold = "Sold {count} for {crumbs} Crumbs! Bank them at an Exit Point.",
	station_nothing = "Nothing to sell. Grab some snacks first!",
	station_bandits_only = "Only Bandits can sell here.",
	station_wrongstate = "Not right now!",
	station_toofar = "Get a bit closer to the stand.",
	station_locked = "This stand is closed.",
	station_badpayload = "",
	station_ratelimited = "",
	station_unavailable = "That's unavailable right now.",
	station_datanotloaded = "Still loading...",
	Carrying = "Your paws are full! Sell or bank first.",
	heist_bandits_only = "Only Bandits can crack the Snack-o-Matic.",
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
	Code = "Code redeemed!",
}

type QueuedToast = { text: string, icon: string }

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

	-- Wood plank toast: header_plank 3-slice, 3D crumb icon for payouts, flat glyph otherwise, dark-brown text.
	local toast: Frame = create("Frame", {
		Name = "Toast_" .. counter,
		LayoutOrder = counter,
		Size = UDim2.fromScale(1, 0.3),
		BackgroundTransparency = 1,
		Parent = stack,
	})
	local plank: ImageLabel = UiTheme.image("header_plank", { Name = "Plank", Size = UDim2.fromScale(1, 1), Parent = toast })
	local iconImg: ImageLabel = if item.icon == "crumbs"
		then UiTheme.iconImage("currency_crumbs", nil)
		else UiTheme.glyphImage(if item.icon == "info" then "info" else "star", nil)
	iconImg.AnchorPoint = Vector2.new(0, 0.5)
	iconImg.Position = UDim2.fromScale(0.04, 0.45)
	iconImg.Size = UDim2.fromScale(0.75, 0.75)
	iconImg.SizeConstraint = Enum.SizeConstraint.RelativeYY
	iconImg.ZIndex = 2
	iconImg.Parent = toast
	local label = UiTheme.text({
		Name = "Text",
		Position = UDim2.fromScale(0.17, 0.08),
		Size = UDim2.fromScale(0.78, 0.76),
		Text = item.text,
		TextWrapped = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 2,
		Parent = toast,
	}, { size = 13, font = UiTheme.BodyFont, color = C.Outline })

	local reduced = UiTheme.isReducedMotion()
	if not reduced then
		local scale: UIScale = create("UIScale", { Scale = 0.85, Parent = toast })
		TweenService:Create(scale, TweenInfo.new(0.15, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end

	task.delay(LIFETIME, function()
		local fade = TweenInfo.new(if reduced then 0 else 0.2)
		TweenService:Create(plank, fade, { ImageTransparency = 1 }):Play()
		TweenService:Create(iconImg, fade, { ImageTransparency = 1 }):Play()
		TweenService:Create(label, fade, { TextTransparency = 1 }):Play()
		task.wait(if reduced then 0 else 0.2)
		toast:Destroy()
		visible -= 1
		showNext()
	end)
end

-- accent is kept for older callers: the Crumb color picks the 3D crumb icon; Info/Catcher blue picks the info glyph.
function ToastController.show(text: string, accent: Color3?)
	if text == "" then
		return
	end
	local icon = if accent == C.Crumb then "crumbs" elseif accent == C.CatcherBlue or accent == C.Info then "info" else "star"
	table.insert(queue, { text = text, icon = icon })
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
		Position = UDim2.fromScale(0.99, 0.02),
		Size = UDim2.fromScale(0.78, 0.36),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = gui,
	})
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
