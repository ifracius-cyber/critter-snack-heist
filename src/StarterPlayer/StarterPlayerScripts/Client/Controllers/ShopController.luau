--!strict
-- ShopController: shop SHELL modal. Opens only from a player action (HUD Shop button); never auto-opens.
-- Tiles come from RequestShopCatalog (ids + owned/eligible, no prices). Prices are read per viewer
-- from MarketplaceService:GetProductInfoAsync; id 0 (not created yet) shows "—".
-- Purchases go through RequestPurchase; the server issues the prompt. Buy buttons are disabled
-- while CritterState is Sneaking/Bubbled/InPen/Hidden or the catalog says prompts aren't allowed.
--
-- ScreenGui "Shop" (Enabled false, DisplayOrder 30, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   ThemeLink (StyleLink)
--   Dim (TextButton, full screen, black 0.45, no text; tap outside = close)
--   Window (Frame, AnchorPoint .5,.5, Position {.5,0},{.5,0}, Size {0.82,0},{0.82,0}, $PanelDark)
--     UIAspectRatioConstraint (1.6)  UICorner  UIStroke  UIPadding (0.03)
--     Title (TextLabel "Shop", header style)
--     Close (TextButton "X", 44 pt min)                      -- also bound to Menu.Back
--     Tabs (Frame, UIListLayout horizontal) -> Tab_Gumdrops / Tab_Passes / Tab_Products
--     Hint (TextLabel, shown while buying is paused)
--     Status (TextLabel "Loading...")
--     Grid (ScrollingFrame, AutomaticCanvasSize Y) -> UIGridLayout (+UIAspectRatioConstraint 0.8), UIPadding
--       Tile_<key> (Frame, $Panel, UICorner, UIStroke)
--         Ribbon (TextLabel "MOST POPULAR" / "BEST VALUE", optional)
--         Name (TextLabel)  Detail (TextLabel)  Price (TextLabel)  Buy (TextButton "Get"/"View"/"Owned")

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local MarketplaceService = game:GetService("MarketplaceService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)
local InputController = require(Controllers.InputController)
local Types = require(ReplicatedStorage.Shared.Types)

type CatalogEntry = Types.CatalogEntry

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local ShopController = {}

local TABS = { "Gumdrops", "Passes", "Products" }
local ROBUX = utf8.char(0xE002) -- Robux glyph in Roblox fonts
local RIBBONS: { [string]: string } = { Gumdrops_Basket = "MOST POPULAR", Gumdrops_Wagon = "BEST VALUE" }
local BONUS: { [string]: string } = {
	Gumdrops_Pouch = "+10%",
	Gumdrops_Basket = "+20%",
	Gumdrops_Crate = "+31%",
	Gumdrops_Wagon = "+41%",
	Gumdrops_Trove = "+53%",
}
local NAMES: { [string]: string } = {
	StarterSnackSack = "Starter Snack Sack",
	Gumdrops_Handful = "Handful of Gumdrops",
	Gumdrops_Pouch = "Pouch of Gumdrops",
	Gumdrops_Basket = "Basket of Gumdrops",
	Gumdrops_Crate = "Crate of Gumdrops",
	Gumdrops_Wagon = "Wagon of Gumdrops",
	Gumdrops_Trove = "Treasure Trove",
	GoldenWhiskerClub = "Golden Whisker Club",
	BurrowBasement = "Burrow Basement",
	CrumbJarAutopilot = "Crumb Jar Autopilot",
	ZoomiesRidePack = "Zoomies Ride Pack",
	SnackPassPremium = "Snack Pass Premium",
	SnackRush_10 = "Snack Rush (10 min)",
	SnackRush_30 = "Snack Rush (30 min)",
	DenClub = "Den Club",
}
-- v2 (CONTRACTS §3.2 RequestPurchase): Bandits are blocked too (checked in buyBlocked)
local BLOCKED_STATES: { [string]: boolean } = { Bubbled = true, InPen = true, Hidden = true, KO = true, Traveling = true }

type Tile = { entry: CatalogEntry, frame: Frame, buy: TextButton, price: TextLabel }

local gui: ScreenGui
local grid: ScrollingFrame
local statusLabel: TextLabel
local hintLabel: TextLabel
local tabButtons: { [string]: TextButton } = {}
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
		return "Crumb Multiplier " .. n .. "x"
	end
	n = string.match(key, "^DenMult(%d+)x$")
	if n then
		return "Den Income " .. n .. "x"
	end
	n = string.match(key, "^Backpack(%d+)$")
	if n then
		return ("Bottomless Backpack +%d%%"):format((tonumber(n) or 100) - 100)
	end
	local s = string.gsub(key, "_", " ")
	return (string.gsub(s, "(%l)(%u)", "%1 %2"))
end

local function tabOf(entry: CatalogEntry): string?
	local key = entry.key
	if startsWith(key, "Gift_") or startsWith(key, "Ad_") or startsWith(key, "Cosmetic_") then
		return nil -- gifts, ad rewards and cosmetics live in other screens
	end
	if entry.kind == "Pass" or entry.kind == "Subscription" then
		return "Passes"
	end
	if startsWith(key, "Gumdrops_") or key == "StarterSnackSack" then
		return "Gumdrops"
	end
	return "Products"
end

local function gumdropAmount(key: string): number?
	if not monetization then
		return nil
	end
	local ok, amount = pcall(function(): any
		local def = monetization.Products[key]
		local grant = def and def.grant
		if grant then
			return grant.amount or grant.gumdrops
		end
		return nil
	end)
	return if ok and type(amount) == "number" then amount else nil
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

local function buyBlocked(): boolean
	local state = tostring(player:GetAttribute("CritterState") or "Safe")
	local serverState = game:GetService("ReplicatedStorage"):FindFirstChild("ServerState")
	local inHollow = serverState ~= nil and serverState:GetAttribute("PlaceKind") == "Hollow"
	local bandit = player:GetAttribute("Team") == "Bandit" and not inHollow   -- everyone in The Hollow is a Bandit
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
	hintLabel.Visible = blocked and isOpen
	for _, t in tiles do
		local e = t.entry
		if e.owned then
			t.buy.Text = "Owned"
		elseif not e.eligible then
			t.buy.Text = "Unavailable"
		else
			t.buy.Text = if e.kind == "Pass" or e.kind == "Subscription" then "View" else "Get"
		end
		UiTheme.setEnabled(t.buy, entryBuyable(e))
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

local function makeTile(entry: CatalogEntry, order: number): Tile
	local frame: Frame = create("Frame", {
		Name = "Tile_" .. entry.key,
		LayoutOrder = order,
		BackgroundColor3 = C.Panel,
		Parent = grid,
	})
	UiTheme.corner(frame, UDim.new(0.08, 0))
	UiTheme.stroke(frame, 3)

	local ribbonText = RIBBONS[entry.key]
	if ribbonText then
		local ribbon: TextLabel = create("TextLabel", {
			Name = "Ribbon",
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.02),
			Size = UDim2.fromScale(0.8, 0.11),
			BackgroundColor3 = if entry.key == "Gumdrops_Wagon" then C.Gumdrop else C.Gold,
			Text = ribbonText,
			TextScaled = true,
			ZIndex = 3,
			Parent = frame,
		})
		UiTheme.corner(ribbon, UDim.new(0.5, 0))
		UiTheme.styleHeader(ribbon)
	end

	local nameLabel: TextLabel = create("TextLabel", {
		Name = "Name",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.06, 0.12),
		Size = UDim2.fromScale(0.88, 0.2),
		Text = displayName(entry.key),
		TextScaled = true,
		TextWrapped = true,
		Parent = frame,
	})
	UiTheme.styleHeader(nameLabel)

	local detailParts: { string } = {}
	local amount = gumdropAmount(entry.key)
	if amount then
		table.insert(detailParts, formatNumber(amount) .. " Gumdrops")
	end
	local bonus = BONUS[entry.key]
	if bonus then
		table.insert(detailParts, bonus .. " bonus")
	end
	create("TextLabel", {
		Name = "Detail",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.06, 0.34),
		Size = UDim2.fromScale(0.88, 0.2),
		Text = table.concat(detailParts, "\n"),
		TextScaled = true,
		TextWrapped = true,
		FontFace = UiTheme.BodyFontRegular,
		TextColor3 = C.Text,
		Parent = frame,
	})

	local price: TextLabel = create("TextLabel", {
		Name = "Price",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.06, 0.56),
		Size = UDim2.fromScale(0.88, 0.13),
		Text = "—",
		TextScaled = true,
		FontFace = UiTheme.BodyFont,
		TextColor3 = C.Gold,
		Parent = frame,
	})

	local buy: TextButton = create("TextButton", {
		Name = "Buy",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.fromScale(0.5, 0.95),
		Size = UDim2.fromScale(0.8, 0.2),
		Text = "Get",
		TextScaled = true,
		Parent = frame,
	})
	UiTheme.minTouch(buy)
	create("UIPadding", { PaddingTop = UDim.new(0.2, 0), PaddingBottom = UDim.new(0.2, 0), Parent = buy })
	UiTheme.styleButton(buy, "Gold")
	buy.Activated:Connect(function()
		onBuy(entry)
	end)
	buyToEntry[buy] = entry

	fetchPrice(entry, price)
	return { entry = entry, frame = frame, buy = buy, price = price }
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
	for name, btn in tabButtons do
		UiTheme.setEnabled(btn, true)
		btn.BackgroundTransparency = if name == currentTab then 0 else 0.45
	end
	local order = 0
	for _, entry in entries do
		if tabOf(entry) == currentTab then
			order += 1
			table.insert(tiles, makeTile(entry, order))
		end
	end
	statusLabel.Visible = #tiles == 0
	if #tiles == 0 and statusLabel.Text ~= "Loading..." then
		statusLabel.Text = "Nothing here yet."
	end
	refreshButtons()
	if UserInputService.GamepadEnabled and tiles[1] then
		GuiService.SelectedObject = tiles[1].buy
	end
end

local function selectTab(name: string)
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
	statusLabel.Visible = true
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
	gui.Enabled = false
	if closeMenu then
		closeMenu()
		closeMenu = nil
	end
	if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(gui) then
		GuiService.SelectedObject = nil
	end
end

-- Player-initiated only (HUD button). Never call this from gameplay events.
function ShopController.open(tab: string?)
	if isOpen then
		return
	end
	isOpen = true
	if tab and table.find(TABS, tab) then
		currentTab = tab
	end
	gui.Enabled = true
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

	local dim: TextButton = create("TextButton", {
		Name = "Dim",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.45,
		Text = "",
		AutoButtonColor = false,
		Parent = gui,
	})
	dim.Activated:Connect(ShopController.close)

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.82, 0.82),
		BackgroundColor3 = C.PanelDark,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1.6, Parent = window })
	UiTheme.corner(window, UDim.new(0.04, 0))
	UiTheme.stroke(window, 4)
	create("UIPadding", {
		PaddingTop = UDim.new(0.03, 0),
		PaddingBottom = UDim.new(0.03, 0),
		PaddingLeft = UDim.new(0.03, 0),
		PaddingRight = UDim.new(0.03, 0),
		Parent = window,
	})

	local title: TextLabel = create("TextLabel", {
		Name = "Title",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(0.4, 0.1),
		Text = "Shop",
		TextScaled = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		Parent = window,
	})
	UiTheme.styleHeader(title)

	local close: TextButton = create("TextButton", {
		Name = "Close",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.1, 0.1),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		Text = "X",
		TextScaled = true,
		Parent = window,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = close })
	UiTheme.minTouch(close)
	UiTheme.styleButton(close, "Panel")
	close.Activated:Connect(ShopController.close)
	InputController.bindMenuButton("Back", close)

	local tabsFrame: Frame = create("Frame", {
		Name = "Tabs",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0, 0.13),
		Size = UDim2.fromScale(1, 0.1),
		Parent = window,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0.02, 0),
		Parent = tabsFrame,
	})
	for i, name in TABS do
		local tb: TextButton = create("TextButton", {
			Name = "Tab_" .. name,
			LayoutOrder = i,
			Size = UDim2.fromScale(0.25, 1),
			Text = name,
			TextScaled = true,
			Parent = tabsFrame,
		})
		create("UIPadding", { PaddingTop = UDim.new(0.18, 0), PaddingBottom = UDim.new(0.18, 0), Parent = tb })
		UiTheme.minTouch(tb)
		UiTheme.styleButton(tb, if name == "Gumdrops" then "Gumdrop" else "Blue")
		tb.Activated:Connect(function()
			selectTab(name)
		end)
		tabButtons[name] = tb
	end

	hintLabel = create("TextLabel", {
		Name = "Hint",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0, 0.24),
		Size = UDim2.fromScale(1, 0.05),
		Text = "Buying is paused during a heist. Head somewhere safe to shop.",
		TextScaled = true,
		FontFace = UiTheme.BodyFontRegular,
		TextColor3 = C.RobberOrange,
		Visible = false,
		Parent = window,
	})

	grid = create("ScrollingFrame", {
		Name = "Grid",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0, 0.3),
		Size = UDim2.fromScale(1, 0.7),
		CanvasSize = UDim2.fromScale(0, 0),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ScrollBarThickness = 8,
		BorderSizePixel = 0,
		Parent = window,
	})
	local gridLayout = create("UIGridLayout", {
		-- Width is scale; height comes from the aspect constraint (avoids scale-Y feedback with
		-- AutomaticCanvasSize).
		CellSize = UDim2.new(0.235, 0, 0, 100),
		CellPadding = UDim2.new(0.02, 0, 0, 12),
		SortOrder = Enum.SortOrder.LayoutOrder,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		Parent = grid,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 0.8, Parent = gridLayout })
	create("UIPadding", {
		PaddingTop = UDim.new(0, 14), -- room for ribbons
		PaddingLeft = UDim.new(0.01, 0),
		PaddingRight = UDim.new(0.01, 0),
		Parent = grid,
	})

	statusLabel = create("TextLabel", {
		Name = "Status",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0, 0.5),
		Size = UDim2.fromScale(1, 0.08),
		Text = "",
		TextScaled = true,
		FontFace = UiTheme.BodyFont,
		TextColor3 = C.Text,
		Visible = false,
		Parent = window,
	})

	player:GetAttributeChangedSignal("CritterState"):Connect(function()
		if isOpen then
			refreshButtons()
		end
	end)
	-- Ownership changes after a purchase: refetch while open.
	Net.on("NotifyPayout", function(payload: any)
		if isOpen and type(payload) == "table" and (payload.source == "Purchase" or payload.source == "Gift") then
			task.spawn(loadCatalog)
		end
	end)
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(who: Player, _passId: number, purchased: boolean)
		if who == player and purchased and isOpen then
			task.spawn(loadCatalog)
		end
	end)
end

return ShopController
