--!strict
-- ShopController (Bakery Wood): wood window, plank header "SHOP", tabs Passes / Gumdrops / Boosts / Bundles / Codes.
-- Opens only from a player action (HUD Shop button / Gumdrops pill); never auto-opens, never mid-chase prompts.
-- Tiles come from RequestShopCatalog (ids + owned/eligible, no prices). Prices are read per viewer from
-- MarketplaceService:GetProductInfoAsync; id 0 (not created yet) shows "—". Purchases go through RequestPurchase
-- (the server issues the prompt). Buy buttons are disabled while CritterState is Bubbled/InPen/Hidden/KO/Traveling,
-- for Bandits outside The Hollow, or when the catalog says prompts aren't allowed. Copy is neutral ("Get", "View").
--
-- ScreenGui "Shop" (Enabled false, DisplayOrder 30, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   Dim (TextButton, full screen, black 1 -> 0.45; tap outside = close)
--   Window (Frame, AnchorPoint .5,.5, Position {.5,0},{.53,0}, Size {0.92,0},{0.84,0})
--     UIAspectRatioConstraint (1.6)  UISizeConstraint (max 1150 x 720)  Bounce (UIScale 0.85 -> 1)
--     Panel (ImageLabel panel_wood, Slice, full size)
--     Header (ImageLabel header_plank, AnchorPoint .5,.5, Position {.5,0},{0,0}, Size {0.36,0},{0.12,0})
--       Title (Frame) -> Shadow, Text (TextLabel "SHOP", Fredoka, cream, dark stroke, hard shadow)
--     Close (ImageButton close_button_normal/pressed, AnchorPoint .5,.5, Position {0.975,0},{0.035,0}, 0.12 H)
--     Body (Frame, Position {0.045,0},{0.1,0}, Size {0.91,0},{0.85,0})
--       Tabs (Frame {1,0},{0.14,0}) -> UIListLayout (Horizontal, centered) -> Tab_<name> (tab_wood_*, glyph_tab_*)
--       Hint (TextLabel, shown while buying is paused)
--       Well (ImageLabel panel_inner, Slice, Position {0,0},{0.2,0}, Size {1,0},{0.8,0})
--         Grid (ScrollingFrame, AutomaticCanvasSize Y) -> UIGridLayout (4 cols, AR 0.74), UIPadding
--           Tile_<key> (ImageButton rarity_frame_<r>, Slice; whole tile is the >= 44 pt hit target)
--             Tag (tag_best_value / tag_most_popular, Fit, top)   Icon (3D pack_* / pass_* / tab_* icon, Fit)
--             Name (TextLabel)  Detail (TextLabel)  PricePill (price_pill_gold -> Price)  Buy (button_green "Get")
--         Codes (Frame, Codes tab only) -> Box (panel_inner + TextBox), Redeem (button_sky), Note (TextLabel)
--         Status (TextLabel "Loading...")

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local MarketplaceService = game:GetService("MarketplaceService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")
local ContentProvider = game:GetService("ContentProvider")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local UiAssets = require(Controllers.UiAssets)
local Net = require(Controllers.Net)
local UiSounds = require(Controllers.UiSounds)
local InputController = require(Controllers.InputController)
local Types = require(ReplicatedStorage.Shared.Types)

type CatalogEntry = Types.CatalogEntry

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local ShopController = {}

local TABS = { "Passes", "Gumdrops", "Boosts", "Bundles", "Codes" }
local TAB_GLYPH: { [string]: string } = {
	Passes = "tab_passes",
	Gumdrops = "tab_gumdrops",
	Boosts = "tab_boosts",
	Bundles = "tab_bundles",
	Codes = "tab_codes",
}
local ROBUX = UiTheme.ROBUX
-- Tags only where true (UI_STYLE §4.2): Wagon has the best Gumdrops-per-Robux in the ladder; Basket is the
-- design's expected most-bought tier until real purchase data replaces it.
local TAGS: { [string]: "best_value" | "most_popular" } = { Gumdrops_Wagon = "best_value", Gumdrops_Basket = "most_popular" }
local BONUS: { [string]: string } = {
	Gumdrops_Pouch = "+10%",
	Gumdrops_Basket = "+20%",
	Gumdrops_Crate = "+31%",
	Gumdrops_Wagon = "+41%",
	Gumdrops_Trove = "+53%",
}
local NAMES: { [string]: string } = {
	StarterSnackSack = "Starter Snack Sack",
	Gumdrops_Handful = "Handful",
	Gumdrops_Pouch = "Pouch",
	Gumdrops_Basket = "Basket",
	Gumdrops_Crate = "Crate",
	Gumdrops_Wagon = "Wagon",
	Gumdrops_Trove = "Treasure Trove",
	GoldenWhiskerClub = "Golden Whisker Club",
	BurrowBasement = "Burrow Basement",
	CrumbJarAutopilot = "Crumb Jar Autopilot",
	ZoomiesRidePack = "Zoomies Ride Pack",
	SnackPassPremium = "Snack Pass Premium",
	SnackPassSkip = "Snack Pass Level",
	SnackRush_10 = "Snack Rush (10 min)",
	SnackRush_30 = "Snack Rush (30 min)",
	DenClub = "Den Club",
	-- Ride passes: short card names (the full ride name shows on the ride itself).
	Ride_CometKoiCruiser = "Comet Koi",
	Ride_DiscoDachshundLimo = "Disco Limo",
	Ride_ThunderPonyChariot = "Thunder Pony",
	Ride_AuroraNarwhalSled = "Aurora Narwhal",
	Ride_StardustAlpacaCoach = "Stardust Alpaca",
}
-- 3D icon (Q17 = C) and frame rarity per item.
local ICON_EXACT: { [string]: string } = {
	Gumdrops_Handful = "pack_handful",
	Gumdrops_Pouch = "pack_pouch",
	Gumdrops_Basket = "pack_basket",
	Gumdrops_Crate = "pack_crate",
	Gumdrops_Wagon = "pack_wagon",
	Gumdrops_Trove = "pack_trove",
	GoldenWhiskerClub = "pass_vip",
	BurrowBasement = "pass_basement",
	CrumbJarAutopilot = "pass_autopilot",
	ZoomiesRidePack = "pass_rides",
	SnackPassPremium = "tab_passes",
	DenClub = "pass_vip",
	StarterSnackSack = "tab_bundles",
}
local ICON_PREFIX: { { string } } = {
	{ "CrumbMult", "pass_crumbmult" },
	{ "DenMult", "pass_denmult" },
	{ "Backpack", "pass_backpack" },
	{ "Ride_", "pass_rides" },
	{ "SnackRush", "tab_boosts" },
	{ "SnackPass", "tab_boosts" },
	{ "Skin_", "tab_bundles" },
}
local RARITY: { [string]: string } = {
	Gumdrops_Handful = "common",
	Gumdrops_Pouch = "common",
	Gumdrops_Basket = "rare",
	Gumdrops_Crate = "rare",
	Gumdrops_Wagon = "epic",
	Gumdrops_Trove = "legendary",
	GoldenWhiskerClub = "legendary",
	StarterSnackSack = "epic",
	SnackPassPremium = "epic",
	DenClub = "legendary",
}
local SORT: { [string]: number } = {
	StarterSnackSack = 0,
	Gumdrops_Handful = 1,
	Gumdrops_Pouch = 2,
	Gumdrops_Basket = 3,
	Gumdrops_Crate = 4,
	Gumdrops_Wagon = 5,
	Gumdrops_Trove = 6,
	GoldenWhiskerClub = 1,
	SnackRush_10 = 1,
	SnackRush_30 = 2,
}
-- v2 (CONTRACTS §3.2 RequestPurchase): Bandits are blocked too (checked in buyBlocked)
local BLOCKED_STATES: { [string]: boolean } = { Bubbled = true, InPen = true, Hidden = true, KO = true, Traveling = true }

type Tile = { entry: CatalogEntry, frame: ImageButton, buy: UiTheme.ButtonObj, price: TextLabel }

local gui: ScreenGui
local dim: TextButton
local bounce: UIScale
local grid: ScrollingFrame
local codesPage: Frame
local statusLabel: TextLabel
local hintLabel: TextLabel
local tabObjs: { [string]: UiTheme.TabObj } = {}
local tiles: { Tile } = {}
local buyToEntry: { [GuiObject]: CatalogEntry } = {}
local entries: { CatalogEntry } = {}
local promptsAllowed = true
local currentTab = "Gumdrops"
local isOpen = false
local closeMenu: (() -> ())? = nil
local priceCache: { [string]: string } = {}
local lastBuyAt = 0
local monetization: any = nil
local preloaded = false

------------------------------------------------------------------ helpers
local function startsWith(s: string, prefix: string): boolean
	return string.sub(s, 1, #prefix) == prefix
end

local function displayName(key: string): string
	local known = NAMES[key]
	if known then
		return known
	end
	local n = string.match(key, "^CrumbMult(%d+)x$")
	if n then
		return "Crumbs " .. n .. "x"
	end
	n = string.match(key, "^DenMult(%d+)x$")
	if n then
		return "Den Income " .. n .. "x"
	end
	n = string.match(key, "^Backpack(%d+)$")
	if n then
		return ("Backpack +%d%%"):format((tonumber(n) or 100) - 100)
	end
	local s = string.gsub(key, "^Ride_", "")
	s = string.gsub(s, "^Skin_", "")
	s = string.gsub(s, "_", " ")
	return (string.gsub(s, "(%l)(%u)", "%1 %2"))
end

local function iconFor(key: string): string
	local exact = ICON_EXACT[key]
	if exact then
		return exact
	end
	for _, pair in ICON_PREFIX do
		if startsWith(key, pair[1]) then
			return pair[2]
		end
	end
	return "tab_bundles"
end

local function rarityFor(entry: CatalogEntry): string
	local r = RARITY[entry.key]
	if r then
		return r
	end
	if startsWith(entry.key, "Ride_") then
		return "rare"
	end
	return if entry.kind == "Pass" then "rare" else "common"
end

local function tabOf(entry: CatalogEntry): string?
	local key = entry.key
	if startsWith(key, "Gift_") or startsWith(key, "Ad_") or startsWith(key, "Cosmetic_") then
		return nil -- gifts, ad rewards and cosmetics live in other screens
	end
	if entry.kind == "Pass" or entry.kind == "Subscription" then
		return "Passes"
	end
	if startsWith(key, "Gumdrops_") then
		return "Gumdrops"
	end
	if startsWith(key, "SnackRush") or startsWith(key, "SnackPass") then
		return "Boosts"
	end
	return "Bundles" -- StarterSnackSack, skins and other bundles
end

local function grantInfo(key: string): any
	if not monetization then
		return nil
	end
	local ok, grant = pcall(function(): any
		local def = monetization.Products[key]
		return def and def.grant
	end)
	return if ok then grant else nil
end

local function formatNumber(n: number): string
	local rev = string.reverse(tostring(math.floor(n)))
	local withCommas = string.gsub(rev, "(%d%d%d)", "%1,")
	local out = string.reverse(withCommas)
	if string.sub(out, 1, 1) == "," then
		out = string.sub(out, 2)
	end
	return out
end

local NL = string.char(10) -- line break inside two-line card details

-- Pass contents in two short lines (SPEC §6.2/6.3). Exact effects only; none of them touch PvP.
local PASS_DETAIL: { [string]: string } = {
	GoldenWhiskerClub = "+10% sell, VIP tag" .. NL .. "15 Gumdrops a day",
	BurrowBasement = "+6 shelf slots, +1 oven" .. NL .. "+40 build items",
	CrumbJarAutopilot = "Den Crumb Jar" .. NL .. "collects itself",
	ZoomiesRidePack = "6 ride paints" .. NL .. "looks only, same stats",
	SnackPassPremium = "Bonus reward track" .. NL .. "this chapter",
	DenClub = "Daily Gumdrops" .. NL .. "+ monthly outfit",
}

local function passDetail(key: string): string?
	local known = PASS_DETAIL[key]
	if known then
		return known
	end
	local n = string.match(key, "^CrumbMult(%d+)x$")
	if n then
		return ("x%s Crumbs when" .. NL .. "you sell snacks"):format(n)
	end
	n = string.match(key, "^DenMult(%d+)x$")
	if n then
		return ("x%s den income"):format(n) .. NL .. "forever"
	end
	if string.match(key, "^Backpack%d+$") then
		return "Carry more snacks" .. NL .. "(slower when full)"
	end
	if string.sub(key, 1, 5) == "Ride_" then
		return "Special ride look" .. NL .. "same stats as Crumb rides"
	end
	return nil
end

-- Exact contents, no hype (UI_STYLE §4.1 #16).
local function detailFor(entry: CatalogEntry): string
	local grant = grantInfo(entry.key)
	if type(grant) == "table" then
		local amount = grant.amount or grant.gumdrops
		if grant.kind == "Gumdrops" and type(amount) == "number" then
			local bonus = BONUS[entry.key]
			return formatNumber(amount) .. " Gumdrops" .. (if bonus then NL .. bonus .. " bonus" else "")
		elseif grant.kind == "Bundle" and type(amount) == "number" then
			return formatNumber(amount) .. " Gumdrops" .. NL .. "+ outfit + ride paint"
		elseif grant.kind == "SnackRush" and type(grant.seconds) == "number" then
			return "+50% snack spawns" .. NL .. "for the whole server"
		elseif grant.kind == "PassLevelSkip" then
			return "+1 Snack Pass level"
		elseif grant.kind == "Skin" then
			return "Cosmetic skin"
		end
	end
	local pass = passDetail(entry.key)
	if pass then
		return pass
	end
	if entry.kind == "Subscription" then
		return "Monthly"
	end
	return if entry.kind == "Pass" then "Forever" else ""
end

local function buyBlocked(): boolean
	local state = tostring(player:GetAttribute("CritterState") or "Safe")
	local serverState = ReplicatedStorage:FindFirstChild("ServerState")
	local inHollow = serverState ~= nil and serverState:GetAttribute("PlaceKind") == "Hollow"
	local bandit = player:GetAttribute("Team") == "Bandit" and not inHollow -- everyone in The Hollow is a Bandit
	return BLOCKED_STATES[state] == true or bandit or not promptsAllowed
end

local function entryBuyable(entry: CatalogEntry): boolean
	return not entry.owned and entry.eligible and not buyBlocked()
end

------------------------------------------------------------------ prices
local function fetchPrice(entry: CatalogEntry, label: TextLabel)
	local cacheKey = entry.kind .. ":" .. tostring(entry.assetId)
	local cached = priceCache[cacheKey]
	if cached then
		label.Text = cached
		return
	end
	if entry.kind == "Subscription" or type(entry.assetId) ~= "number" or entry.assetId == 0 then
		-- TODO: subscriptions need GetSubscriptionProductInfoAsync; shown as "—" for now.
		label.Text = "—"
		return
	end
	local id = entry.assetId :: number
	local infoType = if entry.kind == "Pass" then Enum.InfoType.GamePass else Enum.InfoType.Product
	label.Text = "..."
	task.spawn(function()
		local mps: any = MarketplaceService
		local ok, info = pcall(function(): any
			return mps:GetProductInfoAsync(id, infoType)
		end)
		if not ok then
			ok, info = pcall(function(): any
				return mps:GetProductInfo(id, infoType)
			end)
		end
		local text = "—"
		if ok and type(info) == "table" and type(info.PriceInRobux) == "number" then
			text = ROBUX .. " " .. formatNumber(info.PriceInRobux)
			priceCache[cacheKey] = text
		end
		label.Text = text
	end)
end

------------------------------------------------------------------ tiles
local function refreshButtons()
	local blocked = buyBlocked()
	hintLabel.Visible = blocked and isOpen and currentTab ~= "Codes"
	for _, t in tiles do
		local e = t.entry
		if e.owned then
			t.buy.setText("Owned")
		elseif not e.eligible then
			t.buy.setText("Unavailable")
		else
			t.buy.setText(if e.kind == "Pass" or e.kind == "Subscription" then "View" else "Get")
		end
		local ok = entryBuyable(e)
		t.buy.setEnabled(ok)
		t.frame.Active = ok
	end
end

local function onBuy(entry: CatalogEntry)
	if not entryBuyable(entry) then
		return
	end
	local now = os.clock()
	if now - lastBuyAt < 1 then
		return
	end
	lastBuyAt = now
	Net.fire("RequestPurchase", { key = entry.key })
end

-- Card text with a fixed TextSize derived from the card's own height (no TextScaled): size = h * ratio,
-- then stepped down until it fits (wrapped text included), never below minPx. Re-fits when the card resizes.
local function cardText(card: GuiObject, props: { [string]: any }, ratio: number, minPx: number): TextLabel
	local lbl: TextLabel = create("TextLabel", {
		AnchorPoint = Vector2.new(0.5, 0),
		BackgroundTransparency = 1,
		TextScaled = false,
		TextWrapped = false,
		TextYAlignment = Enum.TextYAlignment.Top,
		ZIndex = 2,
	})
	for key, v in props do
		(lbl :: any)[key] = v
	end
	local function fit()
		local h = card.AbsoluteSize.Y
		if h <= 1 then
			return
		end
		lbl.TextSize = math.max(minPx, math.floor(h * ratio))
		local n = 0
		while not lbl.TextFits and lbl.TextSize > minPx and n < 30 do
			lbl.TextSize -= 1
			n += 1
		end
	end
	card:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	lbl.Parent = card
	task.defer(fit)
	return lbl
end

local function makeTile(entry: CatalogEntry, order: number): Tile
	local frame: ImageButton = UiTheme.RarityFrame(rarityFor(entry), {
		Name = "Tile_" .. entry.key,
		LayoutOrder = order,
		Selectable = false,
	}, "ImageButton")
	UiTheme.attachPress(frame, nil, nil, {}, false)
	frame.Activated:Connect(function()
		onBuy(entry)
	end)

	local tagKind = TAGS[entry.key]
	if tagKind then
		UiTheme.Tag(tagKind, {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.02),
			Size = UDim2.fromScale(0.96, 0.17),
			ZIndex = 4,
			Parent = frame,
		})
	end

	-- Card layout (fractions of tile height; tile AR 0.74): icon 0.07-0.45, name 0.455-0.54 (1 line),
	-- detail 0.545-0.68 (up to 2 lines, wrapped), price pill 0.69-0.80, Get button bottom.
	-- Inner cream area of the rarity frame is ~0.70 of the tile width (legendary gold border is thicker), so text never paints onto the border.
	UiTheme.iconImage(iconFor(entry.key), {
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.07),
		Size = UDim2.fromScale(0.52, 0.52),
		SizeConstraint = Enum.SizeConstraint.RelativeXX,
		ZIndex = 2,
		Parent = frame,
	})

	cardText(frame, {
		Name = "Name",
		Position = UDim2.fromScale(0.5, 0.452),
		Size = UDim2.fromScale(0.66, 0.09),
		Text = displayName(entry.key),
		FontFace = UiTheme.HeaderFont,
		TextColor3 = C.Outline,
	}, 0.074, 9)

	cardText(frame, {
		Name = "Detail",
		Position = UDim2.fromScale(0.5, 0.548),
		Size = UDim2.fromScale(0.68, 0.135),
		Text = detailFor(entry),
		TextWrapped = true,
		LineHeight = 0.95,
		FontFace = UiTheme.BodyFont,
		TextColor3 = C.WoodLip,
	}, 0.058, 8)

	local pill = UiTheme.PricePill({
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.69),
		Size = UDim2.fromScale(0.7, 0.11),
		ZIndex = 2,
		Parent = frame,
	})
	pill.label.ZIndex = 3

	local buy = UiTheme.Button({
		style = "green",
		text = "Get",
		textSize = 12,
		props = {
			Name = "Buy",
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.fromScale(0.5, 1.02),
			Size = UDim2.fromScale(0.82, 0.17),
			ZIndex = 3,
			Parent = frame,
		},
		onClick = function()
			onBuy(entry)
		end,
	})
	for _, d in buy.button:GetDescendants() do
		if d:IsA("GuiObject") then
			d.ZIndex = 4
		end
	end
	buyToEntry[buy.button] = entry

	frame.Parent = grid
	fetchPrice(entry, pill.label)
	return { entry = entry, frame = frame, buy = buy, price = pill.label }
end

local function clearTiles()
	for _, t in tiles do
		t.frame:Destroy()
	end
	table.clear(tiles)
	table.clear(buyToEntry)
end

local function renderTab()
	clearTiles()
	for name, tab in tabObjs do
		tab.setSelected(name == currentTab)
	end
	local codes = currentTab == "Codes"
	codesPage.Visible = codes
	grid.Visible = not codes
	if codes then
		statusLabel.Visible = false
		hintLabel.Visible = false
		return
	end
	local list: { CatalogEntry } = {}
	for _, entry in entries do
		if tabOf(entry) == currentTab then
			table.insert(list, entry)
		end
	end
	-- Ladder order (small -> big), then by key, so the grid never depends on catalog order.
	table.sort(list, function(a: CatalogEntry, b: CatalogEntry): boolean
		local oa, ob = SORT[a.key] or 50, SORT[b.key] or 50
		if oa ~= ob then
			return oa < ob
		end
		return a.key < b.key
	end)
	for order, entry in list do
		table.insert(tiles, makeTile(entry, order))
	end
	grid.CanvasPosition = Vector2.zero
	statusLabel.Visible = #tiles == 0
	if #tiles == 0 and statusLabel.Text ~= "Loading..." then
		statusLabel.Text = "Nothing here yet."
	end
	refreshButtons()
	if UserInputService.GamepadEnabled and tiles[1] then
		GuiService.SelectedObject = tiles[1].buy.button
	end
end

local function selectTab(name: string)
	if name == currentTab and #tiles > 0 then
		return
	end
	currentTab = name
	renderTab()
end

local function cycleTab(step: number)
	local idx = table.find(TABS, currentTab) or 1
	idx = ((idx - 1 + step) % #TABS) + 1
	selectTab(TABS[idx])
end

local function parseCatalog(res: any): any
	if type(res) ~= "table" then
		return nil
	end
	if res.ok == true and type(res.data) == "table" then
		res = res.data
	end
	if type(res.entries) ~= "table" then
		return nil
	end
	return res
end

local function loadCatalog()
	statusLabel.Text = "Loading..."
	statusLabel.Visible = currentTab ~= "Codes"
	local ok, res = Net.invoke("RequestShopCatalog", {})
	local catalog = if ok then parseCatalog(res) else nil
	if not catalog then
		statusLabel.Text = "Shop is unavailable right now."
		return
	end
	table.clear(entries)
	for _, e in catalog.entries do
		if type(e) == "table" and type(e.key) == "string" then
			table.insert(entries, e :: CatalogEntry)
		end
	end
	promptsAllowed = catalog.promptsAllowed ~= false
	statusLabel.Text = ""
	if isOpen then
		renderTab()
	end
end

------------------------------------------------------------------ open / close
function ShopController.close()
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
	if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(gui) then
		GuiService.SelectedObject = nil
	end
end

-- Player-initiated only (HUD button / Gumdrops pill). Never call this from gameplay events.
function ShopController.open(tab: string?)
	if isOpen then
		if tab and table.find(TABS, tab) then
			selectTab(tab)
		end
		return
	end
	isOpen = true
	if tab and table.find(TABS, tab) then
		currentTab = tab
	end
	UiTheme.modalOpen(gui, dim, bounce)
	if not preloaded then
		preloaded = true
		task.spawn(function()
			local list = {}
			for name in UiAssets.Icons do
				if startsWith(name, "pack_") or startsWith(name, "pass_") or startsWith(name, "tab_") then
					table.insert(list, UiAssets.icon(name))
				end
			end
			pcall(function()
				ContentProvider:PreloadAsync(list)
			end)
		end)
	end
	closeMenu = InputController.pushMenu({
		back = ShopController.close,
		tabLeft = function()
			cycleTab(-1)
		end,
		tabRight = function()
			cycleTab(1)
		end,
		confirm = function()
			local sel = GuiService.SelectedObject
			local entry = if sel then buyToEntry[sel] else nil
			if entry then
				onBuy(entry)
			end
		end,
	})
	renderTab()
	task.spawn(loadCatalog)
end

function ShopController.isOpen(): boolean
	return isOpen
end

------------------------------------------------------------------ codes page
local CODE_MAX = 20
local codeBox: TextBox? = nil
local codeNote: TextLabel? = nil
local redeemButton: UiTheme.ButtonObj? = nil
local redeeming = false

local CODE_ERRORS: { [string]: string } = {
	InvalidCode = "Hmm, that code doesn't exist.",
	CodeExpired = "That code has expired.",
	AlreadyClaimed = "You already used that code.",
	RateLimited = "Slow down a little, then try again.",
	DataNotLoaded = "Still loading your den...",
}

-- Server-checked (RequestRedeemCode, CONTRACTS §8e). The reward arrives as NotifyPayout / NotifyToast.
local function redeemCode()
	local box, note = codeBox, codeNote
	if redeeming or not box or not note then
		return
	end
	local code = box.Text
	if code == "" then
		note.Text = "Type a code first."
		UiSounds.play("error")
		return
	end
	redeeming = true
	note.Text = "Checking..."
	if redeemButton then
		redeemButton.setEnabled(false)
	end
	task.spawn(function()
		local ok, res = Net.invoke("RequestRedeemCode", { code = code })
		redeeming = false
		if redeemButton then
			redeemButton.setEnabled(true)
		end
		if ok and type(res) == "table" and res.ok == true then
			local data = if type(res.data) == "table" then res.data else {}
			note.Text = ("Redeemed! %s"):format(tostring(data.text or ""))
			box.Text = ""
			UiSounds.play("success")
		else
			local err = if type(res) == "table" then tostring(res.err or res.reason or "") else ""
			note.Text = CODE_ERRORS[err] or "Couldn't redeem that right now. Try again soon."
			UiSounds.play("error")
		end
	end)
end

local function buildCodes(parent: Instance)
	codesPage = create("Frame", {
		Name = "Codes",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		Visible = false,
		Parent = parent,
	})
	UiTheme.text({
		Name = "Prompt",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.12),
		Size = UDim2.fromScale(0.8, 0.12),
		Text = "Got a code? Type it here.",
		TextWrapped = false,
		Parent = codesPage,
	}, { size = 18, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	local boxBg = UiTheme.image("price_pill_gold", {
		Name = "BoxBg",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.3),
		Size = UDim2.fromScale(0.6, 0.18),
		Parent = codesPage,
	})
	create("UISizeConstraint", { MinSize = Vector2.new(0, 46), Parent = boxBg }) -- whole pill is the >= 44 pt tap target
	local box: TextBox = create("TextBox", {
		Name = "Box",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(0.94, 1),
		Position = UDim2.fromScale(0.03, 0),
		Text = "",
		PlaceholderText = "Enter code",
		PlaceholderColor3 = C.WoodLip,
		TextColor3 = C.Outline,
		FontFace = UiTheme.PriceFont,
		ClearTextOnFocus = false,
		Parent = boxBg,
	})
	UiTheme.registerText(box, 18)
	-- Codes are letters/digits, max 20 (server rejects longer): clamp + upper-case as the player types.
	box:GetPropertyChangedSignal("Text"):Connect(function()
		local clean = string.upper(string.sub(string.gsub(box.Text, "[^%w]", ""), 1, CODE_MAX))
		if clean ~= box.Text then
			box.Text = clean
		end
	end)
	codeBox = box
	box.FocusLost:Connect(function(enterPressed: boolean)
		if enterPressed then
			redeemCode()
		end
	end)
	local note = UiTheme.text({
		Name = "Note",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.78),
		Size = UDim2.fromScale(0.8, 0.1),
		Text = "",
		Parent = codesPage,
	}, { size = 13, font = UiTheme.BodyFont, color = C.Cream, stroke = 1 })
	codeNote = note
	local redeem = UiTheme.Button({
		style = "sky",
		text = "Redeem",
		textSize = 18,
		props = {
			Name = "Redeem",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(0.5, 0.54),
			Size = UDim2.fromScale(0.3, 0.18),
			Parent = codesPage,
		},
		onClick = function()
			redeemCode()
		end,
	})
	redeemButton = redeem
	create("UIAspectRatioConstraint", { AspectRatio = 192 / 80, DominantAxis = Enum.DominantAxis.Height, Parent = redeem.button })
	UiTheme.minTouch(redeem.button)
end

------------------------------------------------------------------ init
function ShopController.init()
	-- Optional: Gumdrop amounts for tile detail text. Prices never come from config.
	local shared = ReplicatedStorage:FindFirstChild("Shared")
	local cfg = shared and shared:FindFirstChild("Config")
	local mod = cfg and cfg:FindFirstChild("Monetization")
	if mod and mod:IsA("ModuleScript") then
		local ok, m = pcall(require, mod)
		if ok then
			monetization = m
		end
	end

	gui = UiTheme.screenGui("Shop", 30)
	gui.Enabled = false
	gui.ClipToDeviceSafeArea = false -- only the Dim bleeds under the notch / top bar; the window stays inside the insets

	dim = create("TextButton", {
		Name = "Dim",
		-- Bleeds past the safe-area insets (notch / top bar) so the whole screen dims evenly.
		Position = UDim2.fromOffset(-200, -200),
		Size = UDim2.new(1, 400, 1, 400),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 1,
		Text = "",
		AutoButtonColor = false,
		Selectable = false,
		Parent = gui,
	})
	dim.Activated:Connect(ShopController.close)

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.53),
		Size = UDim2.fromScale(0.92, 0.84),
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	local windowAspect: UIAspectRatioConstraint = create("UIAspectRatioConstraint", { AspectRatio = 1.6, Parent = window })
	create("UISizeConstraint", { MaxSize = Vector2.new(1150, 720), Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })

	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	UiTheme.Header("SHOP", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.005),
		Size = UDim2.fromScale(0.36, 0.13),
		ZIndex = 5,
		Parent = window,
	}, 28)

	local close = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.975, 0.04),
		Size = UDim2.fromScale(0.13, 0.13),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = window,
	}, ShopController.close)
	UiTheme.minTouch(close)
	InputController.bindMenuButton("Back", close :: any)

	local body: Frame = create("Frame", {
		Name = "Body",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.045, 0.095),
		Size = UDim2.fromScale(0.91, 0.85),
		Parent = window,
	})

	local tabsFrame: Frame = create("Frame", {
		Name = "Tabs",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 0.15),
		Parent = body,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Bottom,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.012, 0),
		Parent = tabsFrame,
	})
	for i, name in TABS do
		local tab = UiTheme.Tab(name, TAB_GLYPH[name], {
			Name = "Tab_" .. name,
			LayoutOrder = i,
			Size = UDim2.fromScale(0.19, 1),
			Parent = tabsFrame,
		}, function()
			selectTab(name)
		end)
		UiTheme.minTouch(tab.button)
		tabObjs[name] = tab
	end

	hintLabel = UiTheme.text({
		Name = "Hint",
		Position = UDim2.fromScale(0, 0.155),
		Size = UDim2.fromScale(1, 0.06),
		Text = "Buying is paused during a heist. Head somewhere safe to shop.",
		TextWrapped = false,
		Visible = false,
		Parent = body,
	}, { size = 12, font = UiTheme.BodyFont, color = C.CloseLip })

	local well = UiTheme.Inset({
		Name = "Well",
		Position = UDim2.fromScale(0, 0.215),
		Size = UDim2.fromScale(1, 0.785),
		Parent = body,
	})

	grid = create("ScrollingFrame", {
		Name = "Grid",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.015, 0.03),
		Size = UDim2.fromScale(0.97, 0.94),
		CanvasSize = UDim2.fromScale(0, 0),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ScrollBarThickness = 6,
		ScrollBarImageColor3 = C.Gold,
		BorderSizePixel = 0,
		Parent = well,
	})
	local gridLayout = create("UIGridLayout", {
		-- Width is scale; height comes from the aspect constraint (avoids scale-Y feedback with
		-- AutomaticCanvasSize). 4 columns on phone/tablet/PC.
		CellSize = UDim2.new(0.225, 0, 0, 2000),
		CellPadding = UDim2.new(0.025, 0, 0, 14),
		SortOrder = Enum.SortOrder.LayoutOrder,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		Parent = grid,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 0.74, DominantAxis = Enum.DominantAxis.Width, Parent = gridLayout })
	local gridPad: UIPadding = create("UIPadding", {
		PaddingLeft = UDim.new(0.01, 0),
		PaddingRight = UDim.new(0.02, 0),
		Parent = grid,
	})
	-- Responsive window (phones get almost the whole safe area so cards stay readable):
	--   regular (tablet / PC, short side >= 500): 0.92 x 0.84, AR 1.6, 4 columns
	--   compact landscape (phone, height < 500):  0.98 x 0.97, AR 2.2, 4 columns
	--   portrait (width < height):                0.97 x 0.80, AR 0.78, 3 columns
	local cols = 4
	local kNow = UiTheme.scaleFactor()
	local function applyGrid()
		local padX = if cols == 3 then 0.035 else 0.025
		gridLayout.CellSize = UDim2.new(1 / cols - padX, 0, 0, 2000)
		gridLayout.CellPadding = UDim2.new(padX, 0, 0, math.floor(16 * kNow))
	end
	local function layoutWindow()
		local cam = workspace.CurrentCamera
		local vp = if cam then cam.ViewportSize else Vector2.new(1280, 720)
		if vp.X < vp.Y then
			window.Size = UDim2.fromScale(0.97, 0.8)
			window.Position = UDim2.fromScale(0.5, 0.5)
			windowAspect.AspectRatio = 0.78
			cols = 3
		elseif vp.Y < 500 then
			window.Size = UDim2.fromScale(0.98, 0.97)
			window.Position = UDim2.fromScale(0.5, 0.515)
			windowAspect.AspectRatio = 2.2
			cols = 4
		else
			window.Size = UDim2.fromScale(0.92, 0.84)
			window.Position = UDim2.fromScale(0.5, 0.53)
			windowAspect.AspectRatio = 1.6
			cols = 4
		end
		applyGrid()
	end
	UiTheme.onScale(grid, function(kk: number)
		kNow = kk
		gridPad.PaddingTop = UDim.new(0, math.floor(14 * kk)) -- room for the tag planks
		gridPad.PaddingBottom = UDim.new(0, math.floor(10 * kk))
		applyGrid()
	end)
	layoutWindow()
	local function watchCamera()
		local cam = workspace.CurrentCamera
		if cam then
			cam:GetPropertyChangedSignal("ViewportSize"):Connect(layoutWindow)
		end
		layoutWindow()
	end
	watchCamera()
	workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera)

	buildCodes(well)

	statusLabel = UiTheme.text({
		Name = "Status",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 0.1),
		Text = "",
		Visible = false,
		Parent = well,
	}, { size = 16, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })

	-- Studio-only test hook (Device Simulator touch emulation ignores simulated mouse clicks): set the ScreenGui
	-- attribute DevOpen = "<Tab>" to open on that tab, "" to close. Never wired on live servers.
	if game:GetService("RunService"):IsStudio() then
		gui:GetAttributeChangedSignal("DevOpen"):Connect(function()
			local tab = gui:GetAttribute("DevOpen")
			if type(tab) == "string" and tab ~= "" then
				ShopController.open(tab)
			else
				ShopController.close()
			end
		end)
	end

	player:GetAttributeChangedSignal("CritterState"):Connect(function()
		if isOpen then
			refreshButtons()
		end
	end)
	-- Ownership changes after a purchase: refetch while open.
	Net.on("NotifyPayout", function(payload: any)
		if type(payload) == "table" and (payload.source == "Purchase" or payload.source == "Gift") then
			UiSounds.play("success") -- purchase/gift landed (dev products)
			if isOpen then
				task.spawn(loadCatalog)
			end
		end
	end)
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(who: Player, _passId: number, purchased: boolean)
		if who == player and purchased then
			UiSounds.play("success") -- pass bought
			if isOpen then
				task.spawn(loadCatalog)
			end
		end
	end)
end

return ShopController
