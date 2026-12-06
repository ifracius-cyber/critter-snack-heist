--!strict
-- BackpackController (owner feedback #2 C8, 2026-12-06): side-by-side Backpack panels in the Bakery Wood + gold kit.
--   Left    "Backpack": slot grid. Common 1x1, Rare 2x1, Epic 3x1, Legendary 4x1 tile (Config/Backpack). Tile = icon (or a flat colour
--           swatch with the snack name when there is no 3D icon), count, Crumbs value. Header: slots used / slots,
--           speed, carried-value total.
--   Middle  only at a sell spot ("Sell spot": quick move = sell) or at your den / the Hollow Market ("Den stash":
--           the pantry, sellable at the Market). Otherwise the Backpack takes the space (single panel).
--   Right   slim Equipment column: equipped gadget, den Lock Charm, Pocket (Pocket Crumbs, keys, found gadgets).
-- Actions: click/tap selects; Ctrl+click (PC), hold 0.45 s (phone) or X (gamepad) = Quick move to the other panel
-- (single panel: the ground = quick drop); right-click / Y / "Drop" = quick drop; "Sell all" = Take all into the
-- sell spot. Pull-only: the server owns the slot model (CarrySlots / CarrySlotsUsed, model Slots / CarryIndex,
-- CONTRACTS §8j); this module never changes carry state, it only fires RequestDropSnack / RequestSellSnacks.
-- Perf (phone 30+ FPS): nothing runs per frame; a 0.15 s loop runs only while open and rebuilds only when dirty;
-- tiles are pooled by key (uid / stash stack) and only changed properties are written.
--
-- ScreenGui "Backpack" (Enabled false, DisplayOrder 33, ResetOnSpawn false, ScreenInsets CoreUISafeInsets,
--   ZIndexBehavior Sibling)
--   Dim (TextButton, Size {1,0},{1,0}, black, BackgroundTransparency 1 -> 0.45 on open; tap = close)
--   Window (Frame, AnchorPoint .5,.5, Position {.5,0},{.53,0}, Size {.94,0},{.86,0}, Active)
--     UIAspectRatioConstraint (AspectRatio 2.25)  UISizeConstraint (MaxSize 1620x720)  Bounce (UIScale)
--     Panel (panel_wood 9-slice, {1,0},{1,0})
--     Header (header_plank, AnchorPoint .5,.5, Position {.5,0},{0,0}, Size {.3,0},{.15,0}, "BACKPACK")
--     Close (close_button, AnchorPoint .5,.5, Position {.985,0},{.04,0}, Size {.15,0},{.15,0} RelativeYY; Menu.Back)
--     Body (Frame, Position {.025,0},{.11,0}, Size {.95,0},{.7,0})
--       BagPanel (panel_inner, x 0, w .818 single / .47 split, h 1)
--         Top (Frame {.03,.02} {.94,.14}) -> Title "Backpack", Slots "12 / 20 slots", Speed "Speed 86%",
--           Value (Frame) -> Icon (currency_crumbs), Amount "340"
--         Well (ScrollingFrame {.03,.18} {.94,.79}, Y scroll, 6 px bar) -> Tile_<key> (rarity_frame_<r> ImageButton,
--           offset-positioned cells) -> Icon | Swatch (flat Frame + Name) , Count "x3", Value (Icon + Amount),
--           Select (Frame + gold UIStroke); Empty_<n> (panel_inner)
--       TargetPanel (panel_inner, x .482, w .336, visible at a sell spot / den / Market)
--         Top -> Title "Sell: Snack Swap Cart" | "Den stash", Sub "Pantry 12 / 40" | "Buys snacks"
--         Well (stash grid, same tiles)       DropZone (TextButton: pack_basket icon + hint; tap = move selected)
--         Status (TextLabel "Sold 3 for 120 Crumbs")
--       EquipPanel (panel_inner, x .83, w .17) -> GadgetLabel, GadgetSlot, CharmLabel, CharmSlot, PocketLabel,
--         Pocket (Frame + UIGridLayout 2 cols) -> Pocket_<key> (flat swatch + text)
--     Footer (Frame, Position {.025,0},{.83,0}, Size {.95,0},{.14,0})
--       Info (TextLabel, selected item or the input hint)  Drop (button red)  Move (button green "Sell"/"Drop")
--       TakeAll (button gold_m "Sell all")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local UiAssets = require(Controllers.UiAssets)
local Net = require(Controllers.Net)
local DataController = require(Controllers.DataController)
local InputController = require(Controllers.InputController)
local ToastController = require(Controllers.ToastController)
local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Snacks = require(Shared.Config.Snacks)
local Ingredients = require(Shared.Config.Ingredients)
local Gadgets = require(Shared.Config.Gadgets)
local Backpack = require(Shared.Config.Backpack)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local BackpackController = {}

------------------------------------------------------------------ types
type Source = "bag" | "stash"
type Entry = {
	key: string,
	source: Source,
	uid: string,                 -- bag only
	model: Instance?,            -- bag only (CarryIndex is read at send time)
	indices: { number },         -- stash only: pantry indices of this stack
	kind: string,
	itemId: string,
	rarity: string,
	name: string,
	value: number,               -- total for the stack
	count: number,
	cells: number,
	icon: string,                -- "" = no 3D icon (flat swatch + name)
	color: Color3,
}
type Tile = {
	frame: ImageButton,
	icon: ImageLabel,
	swatch: Frame,
	swatchText: TextLabel,
	count: TextLabel,
	valueRow: Frame,
	value: TextLabel,
	select: Frame,
	rarity: string,
	sig: string,
	entry: Entry,
	suppressUntil: number,
}
type Grid = {
	well: ScrollingFrame,
	tiles: { [string]: Tile },
	empties: { ImageLabel },
	source: Source,
}
type Context = { mode: "none" | "sell" | "den" | "market", spot: Backpack.SellSpot? }

------------------------------------------------------------------ state
local RARITY_RANK: { [string]: number } = { Common = 1, Rare = 2, Epic = 3, Legendary = 4 }
local HOLD_TIME = 0.45
local SELL_BATCH = 0.35

local gui: ScreenGui
local dim: TextButton
local bounce: UIScale
local closeButton: ImageButton
local bagPanel: ImageLabel
local targetPanel: ImageLabel
local equipPanel: ImageLabel
local slotsLabel: TextLabel
local speedLabel: TextLabel
local valueLabel: TextLabel
local targetTitle: TextLabel
local targetSub: TextLabel
local targetStatus: TextLabel
local dropZone: TextButton
local dropZoneText: TextLabel
local infoLabel: TextLabel
local dropBtn: UiTheme.ButtonObj
local moveBtn: UiTheme.ButtonObj
local takeAllBtn: UiTheme.ButtonObj
local gadgetSlot: ImageLabel
local gadgetText: TextLabel
local charmSlot: ImageLabel
local charmText: TextLabel
local pocketFrame: Frame
local bagGrid: Grid
local stashGrid: Grid

local isOpen = false
local closeMenu: (() -> ())? = nil
local dirty = true
local context: Context = { mode = "none", spot = nil }
local selectedKey: string? = nil
local pendingSell: { [string]: boolean } = {}   -- bag uids queued for one batched sell request
local sellBusy = false
local confirmAllUntil = 0
local pocketSig = ""

------------------------------------------------------------------ helpers
local function fmtValue(n: number): string
	n = math.floor(n + 0.5)
	if n >= 10000 then
		return string.format("%dk", n // 1000)
	elseif n >= 1000 then
		local s = string.format("%.1fk", n / 1000)
		return (string.gsub(s, "%.0k", "k"))
	end
	return tostring(n)
end

local function iconFor(itemId: string): string
	local id = (UiAssets.Icons :: any)[itemId .. "_icon"]
	return if id then "rbxassetid://" .. tostring(id) else ""
end

local function gadgetName(id: string): string
	local g: any = Gadgets
	local def = (g.Types and g.Types[id]) or (g.SpinTypes and g.SpinTypes[id])
	return if def and def.displayName then def.displayName else id
end

-- Display name, flat swatch colour and base value of an item (mirrors EconomyService.itemValue).
local function describe(kind: string, itemId: string, contents: { string }?, baked: number?): (string, Color3, number)
	if kind == "Snack" then
		local def = (Snacks :: any)[itemId]
		if def then
			return def.displayName, Backpack.PageColor[def.bookPage] or Backpack.OtherColor, def.value
		end
	elseif kind == "Ingredient" then
		local def = (Ingredients.Ingredients :: any)[itemId]
		if def then
			return def.displayName, Color3.fromRGB(160, 205, 120), if baked and baked > 0 then baked else def.value
		end
	elseif kind == "Crate" then
		local def = (Ingredients.Crates :: any)[itemId]
		local sum = 0
		for _, id in contents or {} do
			local s = (Snacks :: any)[id]
			sum += if s then s.value else 0
		end
		return if def then def.displayName else "Snack Crate", Color3.fromRGB(190, 140, 90), sum
	elseif kind == "Gadget" then
		return gadgetName(itemId), Color3.fromRGB(140, 175, 230), 0
	end
	return itemId, Backpack.OtherColor, if baked then baked else 0
end

local nearInst: Instance? = nil -- the last instance nearTag matched (station name in the Sell header)
local function nearTag(tag: string, pos: Vector3, range: number): boolean
	for _, inst in CollectionService:GetTagged(tag) do
		local p: Vector3? = nil
		if inst:IsA("BasePart") then
			p = (inst :: BasePart).Position
		elseif inst:IsA("Model") then
			p = (inst :: Model):GetPivot().Position
		end
		if p and (p - pos).Magnitude <= range then
			nearInst = inst
			return true
		end
	end
	return false
end

local function rootPos(): Vector3?
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then (root :: BasePart).Position else nil
end

local function computeContext(): Context
	local pos = rootPos()
	if not pos then
		return { mode = "none", spot = nil }
	end
	local range = Constants.SELL_RANGE + Constants.RANGE_SLACK
	for _, spot in Backpack.SellSpots do
		if nearTag(spot.tag, pos, range) then
			return { mode = "sell", spot = spot }
		end
	end
	if nearTag(Backpack.MarketTag, pos, range) then
		return { mode = "market", spot = nil }
	end
	local idx = player:GetAttribute("DenPlotIndex")
	local state = ReplicatedStorage:FindFirstChild("ServerState")
	if type(idx) == "number" and idx > 0 and state then
		local denPos = state:GetAttribute("DenPos_" .. idx)
		if typeof(denPos) == "Vector3" and ((denPos :: Vector3) - pos).Magnitude <= Backpack.DenStashRange then
			return { mode = "den", spot = nil }
		end
	end
	return { mode = "none", spot = nil }
end

local function hasTarget(): boolean
	return context.mode ~= "none"
end

local function isTouchOnly(): boolean
	return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
end

------------------------------------------------------------------ data -> entries
local function sortEntries(list: { Entry })
	table.sort(list, function(a: Entry, b: Entry): boolean
		if a.cells ~= b.cells then
			return a.cells > b.cells            -- widest tiles first: fewer gaps
		end
		local ra, rb = RARITY_RANK[a.rarity] or 0, RARITY_RANK[b.rarity] or 0
		if ra ~= rb then
			return ra > rb
		end
		if a.itemId ~= b.itemId then
			return a.itemId < b.itemId
		end
		return a.key < b.key
	end)
end

-- Carried pickups (server state): grid items (Slots > 0) and pocket items (Slots = 0).
local function bagEntries(): ({ Entry }, { Entry })
	local grid: { Entry } = {}
	local pocket: { Entry } = {}
	for _, m in CollectionService:GetTagged("Pickup") do
		if m:GetAttribute("CarrierUserId") ~= player.UserId then
			continue
		end
		local kind = tostring(m:GetAttribute("Kind") or "Snack")
		if kind == "CrumbPouch" then
			continue
		end
		local itemId = tostring(m:GetAttribute("ItemId") or "")
		local rarity = tostring(m:GetAttribute("Rarity") or "")
		if rarity == "" then
			rarity = tostring(m:GetAttribute("Tier") or "Common")
		end
		local slots = m:GetAttribute("Slots")
		local cells = if type(slots) == "number" then slots else Backpack.slotCost(kind, rarity)
		local name, color, _ = describe(kind, itemId, nil, nil)
		if kind == "Key" then
			local kc = tostring(m:GetAttribute("KeyColor") or "")
			name = kc .. " Key"
		end
		local uid = tostring(m:GetAttribute("Uid") or "")
		local e: Entry = {
			key = "u:" .. uid, source = "bag", uid = uid, model = m, indices = {},
			kind = kind, itemId = itemId, rarity = rarity, name = name,
			value = tonumber(m:GetAttribute("Value")) or 0, count = 1, cells = cells,
			icon = if kind == "Snack" then iconFor(itemId) else "", color = color,
		}
		table.insert(if cells > 0 then grid else pocket, e)
	end
	sortEntries(grid)
	return grid, pocket
end

-- Den stash (season.den.pantry, server data): identical items stack into one tile with a count.
local function stashEntries(): ({ Entry }, number)
	local pantry = DataController.get({ "season", "den", "pantry" })
	local list: { Entry } = {}
	if type(pantry) ~= "table" then
		return list, 0
	end
	local byKey: { [string]: Entry } = {}
	for i, item in pantry :: { any } do
		if type(item) ~= "table" then
			continue
		end
		local kind = tostring(item.kind or "Snack")
		local itemId = tostring(item.itemId or "")
		local contents: { string }? = if type(item.contents) == "table" then item.contents else nil
		local baked: number? = if type(item.value) == "number" then item.value else nil
		local name, color, value = describe(kind, itemId, contents, baked)
		local rarity = "Common"
		if kind == "Snack" then
			local def = (Snacks :: any)[itemId]
			rarity = if def then def.tier else "Common"
		elseif kind == "Ingredient" then
			local def = (Ingredients.Ingredients :: any)[itemId]
			rarity = if def then def.tier else "Common"
		end
		-- Crates and baked treats keep their own tile (contents / value differ).
		local key = if kind == "Snack" then "s:" .. itemId else "s:" .. kind .. ":" .. itemId .. ":" .. i
		local e = byKey[key]
		if e then
			e.count += 1
			e.value += value
			table.insert(e.indices, i)
		else
			e = {
				key = key, source = "stash", uid = "", model = nil, indices = { i },
				kind = kind, itemId = itemId, rarity = rarity, name = name, value = value, count = 1,
				cells = math.max(1, Backpack.slotCost(kind, rarity)),
				icon = if kind == "Snack" then iconFor(itemId) else "", color = color,
			}
			byKey[key] = e
			table.insert(list, e)
		end
	end
	sortEntries(list)
	return list, #(pantry :: { any })
end

------------------------------------------------------------------ actions (requests only)
local onTileActivated: (Tile, string) -> ()

local function flushSell()
	if sellBusy then
		task.delay(SELL_BATCH, flushSell)
		return
	end
	local spot = context.spot
	local indices: { number } = {}
	local count = 0
	for uid in pendingSell do
		count += 1
		local tile = bagGrid.tiles["u:" .. uid]
		local m = tile and tile.entry.model
		local idx = m and m:GetAttribute("CarryIndex")
		if type(idx) == "number" and idx > 0 then
			table.insert(indices, idx)
		end
	end
	table.clear(pendingSell)
	if count == 0 then
		return
	end
	if context.mode ~= "sell" or not spot or #indices == 0 then
		dirty = true
		return
	end
	sellBusy = true
	local ok, res = Net.invoke("RequestSellSnacks", { venue = spot.venue, indices = indices })
	sellBusy = false
	dirty = true
	if ok and type(res) == "table" and res.ok and type(res.data) == "table" then
		local data = res.data
		targetStatus.Text = string.format("Sold %d for %s Crumbs", tonumber(data.sold) or 0, fmtValue(tonumber(data.crumbs) or 0))
	else
		local code = if ok and type(res) == "table" then tostring(res.err or res.code or "") else ""
		local msg = if code == "TooFar" then "Move closer to the sell spot"
			elseif code == "WrongTeam" then "Only Bandits can sell here"
			elseif code == "BadPayload" then "Your bag changed, try again"
			else "Can't sell right now"
		targetStatus.Text = msg
	end
end

local function queueSell(entry: Entry)
	if pendingSell[entry.uid] then
		return
	end
	local wasEmpty = next(pendingSell) == nil
	pendingSell[entry.uid] = true
	dirty = true
	if wasEmpty then
		task.delay(SELL_BATCH, flushSell)
	end
end

local function sellStash(entry: Entry?)
	if sellBusy then
		return
	end
	sellBusy = true
	local payload = { venue = "HollowMarket", indices = if entry then entry.indices else nil }
	local ok, res = Net.invoke("RequestSellSnacks", payload)
	sellBusy = false
	dirty = true
	if ok and type(res) == "table" and res.ok and type(res.data) == "table" then
		targetStatus.Text = string.format("Sold %d for %s Crumbs", tonumber(res.data.sold) or 0, fmtValue(tonumber(res.data.crumbs) or 0))
	else
		targetStatus.Text = "Sell at the Hollow Market stall"
	end
end

local function dropEntry(entry: Entry)
	if entry.source ~= "bag" then
		ToastController.show("Stash snacks stay in your den")
		return
	end
	if selectedKey == entry.key then
		selectedKey = nil
	end
	Net.fire("RequestDropSnack", { uid = entry.uid })
end

-- Quick move = to the other panel (single panel: the ground).
local function moveEntry(entry: Entry)
	if entry.source == "stash" then
		if context.mode == "market" then
			if selectedKey == entry.key then
				selectedKey = nil
			end
			task.spawn(sellStash, entry)
		else
			ToastController.show("Sell stash snacks at the Hollow Market")
		end
		return
	end
	if context.mode == "sell" then
		local spot = context.spot
		if spot and spot.kinds[entry.kind] == true then
			if selectedKey == entry.key then
				selectedKey = nil
			end
			queueSell(entry)
		elseif spot then
			ToastController.show(spot.label .. " doesn't buy that")
		end
	elseif context.mode == "den" or context.mode == "market" then
		ToastController.show("Your haul goes to the stash at the Hollow Gate")
	else
		dropEntry(entry)
	end
end

local function selectedEntry(): Entry?
	local key = selectedKey
	if not key then
		return nil
	end
	local t = bagGrid.tiles[key] or stashGrid.tiles[key]
	return if t then t.entry else nil
end

local function takeAll()
	if context.mode == "sell" then
		local spot = context.spot
		if not spot or sellBusy then
			return
		end
		sellBusy = true
		local ok, res = Net.invoke("RequestSellSnacks", { venue = spot.venue })
		sellBusy = false
		dirty = true
		if ok and type(res) == "table" and res.ok and type(res.data) == "table" then
			targetStatus.Text = string.format("Sold %d for %s Crumbs", tonumber(res.data.sold) or 0, fmtValue(tonumber(res.data.crumbs) or 0))
		else
			targetStatus.Text = "Can't sell right now"
		end
	elseif context.mode == "market" then
		if os.clock() < confirmAllUntil then
			confirmAllUntil = 0
			sellStash(nil)
		else
			confirmAllUntil = os.clock() + 3
			dirty = true
			task.delay(3.05, function()
				dirty = true
			end)
		end
	end
end

------------------------------------------------------------------ tiles
local function newTile(grid: Grid, entry: Entry): Tile
	local frame: ImageButton = UiTheme.RarityFrame(entry.rarity, { Name = "Tile", ZIndex = 3 }, "ImageButton")
	frame.Selectable = true
	local icon: ImageLabel = create("ImageLabel", {
		Name = "Icon",
		BackgroundTransparency = 1,
		ScaleType = Enum.ScaleType.Fit,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.42),
		Size = UDim2.fromScale(0.7, 0.62),
		ZIndex = 4,
		Parent = frame,
	})
	-- No-icon fallback: flat colour swatch + name (no gradient, no sprite tint).
	local swatch: Frame = create("Frame", {
		Name = "Swatch",
		BorderSizePixel = 0,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.42),
		Size = UDim2.fromScale(0.8, 0.6),
		ZIndex = 4,
		Parent = frame,
	})
	UiTheme.stroke(swatch, 0.75)
	local swatchText = UiTheme.text({
		Name = "Name",
		Size = UDim2.fromScale(0.94, 0.94),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		TextWrapped = true,
		ZIndex = 5,
		Parent = swatch,
	}, { size = 9, font = UiTheme.BodyFont, color = C.Outline })
	local count = UiTheme.text({
		Name = "Count",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0.08, 0.95),
		Size = UDim2.fromScale(0.4, 0.22),
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 6,
		Parent = frame,
	}, { size = 11, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	local valueRow: Frame = create("Frame", {
		Name = "Value",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.fromScale(0.94, 0.95),
		Size = UDim2.fromScale(0.6, 0.2),
		ZIndex = 6,
		Parent = frame,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Right,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		Padding = UDim.new(0.04, 0),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = valueRow,
	})
	UiTheme.iconImage("currency_crumbs", {
		LayoutOrder = 1,
		Size = UDim2.fromScale(1, 1),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 7,
		Parent = valueRow,
	})
	local value = UiTheme.text({
		Name = "Amount",
		LayoutOrder = 2,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		TextWrapped = false,
		ZIndex = 7,
		Parent = valueRow,
	}, { size = 10, font = UiTheme.HeaderFont, color = C.GoldHi, stroke = 1 })
	local select: Frame = create("Frame", {
		Name = "Select",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		Visible = false,
		ZIndex = 8,
		Parent = frame,
	})
	create("UIStroke", { Color = C.Gold, Thickness = 3, LineJoinMode = Enum.LineJoinMode.Miter, Parent = select })
	UiTheme.attachPress(frame, nil, nil, nil, true)

	local tile: Tile = {
		frame = frame, icon = icon, swatch = swatch, swatchText = swatchText, count = count,
		valueRow = valueRow, value = value, select = select, rarity = string.lower(entry.rarity), sig = "",
		entry = entry, suppressUntil = 0,
	}
	-- Long-press (touch) = quick move; the release must not also select.
	frame.InputBegan:Connect(function(input: InputObject)
		if input.UserInputType ~= Enum.UserInputType.Touch then
			return
		end
		local startedAt = os.clock()
		local startPos = input.Position
		local released = false
		local conn: RBXScriptConnection
		conn = input.Changed:Connect(function()
			local state = input.UserInputState
			-- Lifting the finger, or dragging (scrolling the grid), cancels the hold.
			if state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel
				or (input.Position - startPos).Magnitude > 12 then
				released = true
				conn:Disconnect()
			end
		end)
		task.delay(HOLD_TIME, function()
			if not released and isOpen and os.clock() - startedAt >= HOLD_TIME - 0.01 then
				if conn.Connected then
					conn:Disconnect()
				end
				tile.suppressUntil = os.clock() + 1.5
				onTileActivated(tile, "move")
			end
		end)
	end)
	frame.Activated:Connect(function()
		if os.clock() < tile.suppressUntil then
			tile.suppressUntil = 0
			return
		end
		if UserInputService:IsKeyDown(Enum.KeyCode.LeftControl) or UserInputService:IsKeyDown(Enum.KeyCode.RightControl) then
			onTileActivated(tile, "move")
		else
			onTileActivated(tile, "select")
		end
	end)
	-- Right-click = quick drop (Shift is Scurry on keyboard, so it is not used as a modifier here).
	frame.MouseButton2Click:Connect(function()
		onTileActivated(tile, "drop")
	end)
	frame.Parent = grid.well
	return tile
end

local function applyTile(tile: Tile, entry: Entry, pending: boolean)
	tile.entry = entry
	local sig = table.concat({ entry.itemId, entry.rarity, tostring(entry.value), tostring(entry.count), entry.icon, entry.name,
		if pending then "p" else "" }, "|")
	if sig ~= tile.sig then
		tile.sig = sig
		local r = string.lower(entry.rarity)
		if r ~= tile.rarity then
			tile.rarity = r
			UiTheme.setSprite(tile.frame, "rarity_frame_" .. (if RARITY_RANK[entry.rarity] then r else "common"))
		end
		local hasIcon = entry.icon ~= ""
		tile.icon.Visible = hasIcon
		tile.icon.Image = entry.icon
		tile.swatch.Visible = not hasIcon
		tile.swatch.BackgroundColor3 = entry.color
		tile.swatchText.Text = entry.name
		tile.count.Text = if entry.count > 1 then "x" .. entry.count else ""
		tile.value.Text = fmtValue(entry.value)
		tile.valueRow.Visible = entry.value > 0
		local a = if pending then 0.55 else 0
		tile.frame.ImageTransparency = a
		tile.icon.ImageTransparency = a
	end
	local sel = selectedKey == entry.key
	if tile.select.Visible ~= sel then
		tile.select.Visible = sel
	end
end

-- First-fit packing into `cols` columns (widest tiles first, 1x1 tiles fill the gaps; the grid is >= 4 columns so a 4x1 always fits).
local function pack(entries: { Entry }, cols: number): ({ [string]: Vector2 }, { [number]: { [number]: boolean } }, number)
	local occ: { [number]: { [number]: boolean } } = {}
	local pos: { [string]: Vector2 } = {}
	local rows = 0
	for _, e in entries do
		local span = math.clamp(e.cells, 1, cols)
		local r = 0
		while true do
			local rowOcc = occ[r]
			if not rowOcc then
				rowOcc = {}
				occ[r] = rowOcc
			end
			local placedAt: number? = nil
			for c = 0, cols - span do
				local free = true
				for d = 0, span - 1 do
					if (rowOcc :: { [number]: boolean })[c + d] then
						free = false
						break
					end
				end
				if free then
					placedAt = c
					break
				end
			end
			if placedAt then
				for d = 0, span - 1 do
					(rowOcc :: { [number]: boolean })[placedAt + d] = true
				end
				pos[e.key] = Vector2.new(placedAt, r)
				rows = math.max(rows, r + 1)
				break
			end
			r += 1
		end
	end
	return pos, occ, rows
end

local function setIfChanged(obj: GuiObject, posv: UDim2, size: UDim2)
	if obj.Position ~= posv then
		obj.Position = posv
	end
	if obj.Size ~= size then
		obj.Size = size
	end
end

-- Diffs one grid: reuses tiles by key, creates new ones, destroys gone ones, pools empty cells.
local function renderGrid(grid: Grid, entries: { Entry }, totalCells: number)
	local well = grid.well
	local innerW = math.max(well.AbsoluteSize.X - well.ScrollBarThickness - 2, 60)
	-- ~4 rows visible; never under 46 px (>= 44 pt touch target). Phone 360-390 pt tall: 46-48 px cells.
	local target = math.max(well.AbsoluteSize.Y / 4.2, 46)
	local cols = math.clamp(math.floor(innerW / target), 4, 12)
	local cell = math.floor(innerW / cols)
	local gap = math.max(2, math.floor(cell * 0.06))
	local pos, occ, rows = pack(entries, cols)
	-- empty cells: the free slots, in the first free grid positions
	local usedCells = 0
	for _, e in entries do
		usedCells += math.clamp(e.cells, 1, cols)
	end
	local freeCells = math.max(totalCells - usedCells, 0)
	local emptyPos: { Vector2 } = {}
	local r = 0
	while #emptyPos < freeCells do
		local rowOcc = occ[r] or {}
		for c = 0, cols - 1 do
			if not rowOcc[c] then
				table.insert(emptyPos, Vector2.new(c, r))
				if #emptyPos >= freeCells then
					break
				end
			end
		end
		r += 1
		if r > 400 then
			break
		end
	end
	for _, p in emptyPos do
		rows = math.max(rows, p.Y + 1)
	end

	local seen: { [string]: boolean } = {}
	for _, e in entries do
		seen[e.key] = true
		local tile = grid.tiles[e.key]
		if not tile then
			tile = newTile(grid, e)
			grid.tiles[e.key] = tile
		end
		local t = tile :: Tile
		applyTile(t, e, e.source == "bag" and pendingSell[e.uid] == true)
		local p = pos[e.key]
		local span = math.clamp(e.cells, 1, cols)
		setIfChanged(t.frame, UDim2.fromOffset(p.X * cell + gap // 2, p.Y * cell + gap // 2),
			UDim2.fromOffset(span * cell - gap, cell - gap))
	end
	for key, tile in grid.tiles do
		if not seen[key] then
			tile.frame:Destroy()
			grid.tiles[key] = nil
			if selectedKey == key then
				selectedKey = nil
			end
		end
	end
	for i, p in emptyPos do
		local e = grid.empties[i]
		if not e then
			e = UiTheme.Inset({ Name = "Empty_" .. i, ZIndex = 2, Parent = well })
			grid.empties[i] = e
		end
		local img = e :: ImageLabel
		img.Visible = true
		setIfChanged(img, UDim2.fromOffset(p.X * cell + gap // 2, p.Y * cell + gap // 2), UDim2.fromOffset(cell - gap, cell - gap))
	end
	for i = #emptyPos + 1, #grid.empties do
		grid.empties[i].Visible = false
	end
	local canvas = UDim2.fromOffset(0, rows * cell + gap)
	if well.CanvasSize ~= canvas then
		well.CanvasSize = canvas
	end
end

------------------------------------------------------------------ pocket + equipment
local KEY_COLOR: { [string]: Color3 } = {
	Green = Color3.fromRGB(80, 200, 90), Purple = Color3.fromRGB(160, 80, 220), Gold = Color3.fromRGB(255, 200, 40),
}

local function pocketChip(order: number, text: string, color: Color3?, icon: string?)
	local chip: Frame = create("Frame", {
		Name = "Pocket_" .. order,
		LayoutOrder = order,
		BackgroundColor3 = color or C.Cream,
		BackgroundTransparency = if color then 0 else 1,
		BorderSizePixel = 0,
		Parent = pocketFrame,
	})
	if color then
		UiTheme.stroke(chip, 0.75)
	end
	if icon then
		UiTheme.iconImage(icon, {
			Size = UDim2.fromScale(0.36, 0.9),
			Position = UDim2.fromScale(0, 0.05),
			ZIndex = 4,
			Parent = chip,
		})
	end
	UiTheme.text({
		Name = "Text",
		Position = UDim2.fromScale(if icon then 0.36 else 0.04, 0),
		Size = UDim2.fromScale(if icon then 0.62 else 0.92, 1),
		Text = text,
		TextWrapped = true,
		TextXAlignment = if icon then Enum.TextXAlignment.Left else Enum.TextXAlignment.Center,
		ZIndex = 4,
		Parent = chip,
	}, { size = 9, font = UiTheme.BodyFont, color = if color then C.Outline else C.Cream, stroke = if color then 0 else 1 })
end

local function renderPocket(pocket: { Entry })
	local crumbs = tonumber(player:GetAttribute("PocketCrumbs")) or 0
	local parts = { tostring(crumbs) }
	for _, e in pocket do
		table.insert(parts, e.key .. e.name)
	end
	local sig = table.concat(parts, ";")
	if sig == pocketSig then
		return
	end
	pocketSig = sig
	for _, c in pocketFrame:GetChildren() do
		if c:IsA("GuiObject") then
			c:Destroy()
		end
	end
	local n = 0
	if crumbs > 0 then
		n += 1
		pocketChip(n, fmtValue(crumbs), nil, "currency_crumbs")
	end
	for _, e in pocket do
		n += 1
		local color = if e.kind == "Key" then KEY_COLOR[string.split(e.name, " ")[1]] or C.Cream else e.color
		pocketChip(n, e.name, color, nil)
	end
	if n == 0 then
		pocketChip(1, "Empty", nil, nil)
	end
end

local function renderEquipment()
	local gid = tostring(player:GetAttribute("GadgetId") or "")
	local grar = tostring(player:GetAttribute("GadgetRarity") or "Common")
	if gid ~= "" then
		UiTheme.setSprite(gadgetSlot, "rarity_frame_" .. (if RARITY_RANK[grar] then string.lower(grar) else "common"))
		gadgetText.Text = gadgetName(gid)
		gadgetText.TextColor3 = C.Cream
	else
		UiTheme.setSprite(gadgetSlot, "panel_inner")
		gadgetText.Text = "No gadget"
		gadgetText.TextColor3 = C.WoodMid
	end
	local charms = DataController.get({ "season", "charms" })
	local best = ""
	if type(charms) == "table" then
		for _, color in { "Gold", "Purple", "Green" } do
			if charms[color] == true then
				best = color
				break
			end
		end
	end
	local swatch = charmSlot:FindFirstChild("Swatch") :: Frame?
	if swatch then
		swatch.Visible = best ~= ""
		swatch.BackgroundColor3 = KEY_COLOR[best] or C.Cream
	end
	charmText.Text = if best ~= "" then best .. " Charm" else "No charm"
	charmText.TextColor3 = if best ~= "" then C.Outline else C.WoodMid
end

------------------------------------------------------------------ layout + rebuild
local function layoutPanels()
	local equipW, gap = 0.17, 0.012
	local split = hasTarget()
	local bagW = if split then 0.47 else 1 - equipW - gap
	bagPanel.Size = UDim2.fromScale(bagW, 1)
	targetPanel.Visible = split
	targetPanel.Position = UDim2.fromScale(bagW + gap, 0)
	targetPanel.Size = UDim2.fromScale(1 - equipW - bagW - gap * 2, 1)
	local showStash = context.mode == "den" or context.mode == "market"
	stashGrid.well.Visible = showStash
	dropZone.Visible = context.mode == "sell"
	if context.mode == "sell" and context.spot then
		local spot = context.spot :: Backpack.SellSpot
		local stationName = nearInst and nearInst:GetAttribute("DisplayName")
		targetTitle.Text = "Sell: " .. (if type(stationName) == "string" then stationName else spot.label)
		local buysSnack, buysCrate = spot.kinds.Snack == true, spot.kinds.Crate == true
		targetSub.Text = if buysSnack and buysCrate then "Buys snacks and crates"
			elseif buysCrate then "Buys snack crates"
			else "Buys snacks"
		dropZoneText.Text = if isTouchOnly() then "Hold a snack to sell it here" else "Ctrl+click a snack to sell it here"
	elseif showStash then
		targetTitle.Text = "Den stash"
	end
	targetStatus.Text = ""
	selectedKey = nil
end

local function refreshButtons()
	local entry = selectedEntry()
	if entry then
		infoLabel.Text = string.format("%s%s  ·  %s Crumbs", entry.name, if entry.count > 1 then " x" .. entry.count else "",
			fmtValue(entry.value))
	elseif isTouchOnly() then
		infoLabel.Text = if hasTarget() then "Tap: select  ·  Hold: quick move" else "Tap a snack, then Drop"
	elseif UserInputService.GamepadEnabled and not UserInputService.KeyboardEnabled then
		infoLabel.Text = "A: select  ·  X: quick move  ·  Y: drop"
	else
		infoLabel.Text = "Click: select  ·  Ctrl+click: quick move  ·  Right-click: drop"
	end
	dropBtn.setEnabled(entry ~= nil and entry.source == "bag")
	local canMove = false
	local moveText = "Move"
	if entry then
		if entry.source == "stash" then
			canMove = context.mode == "market"
			moveText = "Sell"
		elseif context.mode == "sell" then
			canMove = context.spot ~= nil and (context.spot :: Backpack.SellSpot).kinds[entry.kind] == true
			moveText = "Sell"
		end
	end
	moveBtn.button.Visible = hasTarget()
	moveBtn.setText(moveText)
	moveBtn.setEnabled(canMove and not sellBusy)
	takeAllBtn.button.Visible = context.mode == "sell" or context.mode == "market"
	if context.mode == "market" then
		takeAllBtn.setText(if os.clock() < confirmAllUntil then "Sure?" else "Sell stash")
	else
		takeAllBtn.setText("Sell all")
	end
	takeAllBtn.setEnabled(not sellBusy)
end

local function speedPercent(weight: number): number
	local bag = DataController.get({ "season", "den", "bagLevel" })
	local lv = if type(bag) == "number" then bag else 0
	local base = Formulas.walkSpeed(0, lv)
	return math.floor(Formulas.walkSpeed(weight, lv) / math.max(base, 1) * 100 + 0.5)
end

local function rebuild()
	dirty = false
	local slots = tonumber(player:GetAttribute("CarrySlots")) or 0
	local used = tonumber(player:GetAttribute("CarrySlotsUsed")) or 0
	local weight = tonumber(player:GetAttribute("CarryWeight")) or 0
	slotsLabel.Text = string.format("%d / %d slots", used, slots)
	slotsLabel.TextColor3 = if slots > 0 and used >= slots then C.Close else C.Cream
	speedLabel.Text = string.format("Speed %d%%", speedPercent(weight))
	valueLabel.Text = fmtValue(tonumber(player:GetAttribute("CarryValue")) or 0)

	local grid, pocket = bagEntries()
	renderGrid(bagGrid, grid, math.max(slots, used))
	renderPocket(pocket)
	renderEquipment()
	if context.mode == "den" or context.mode == "market" then
		local stash, n = stashEntries()
		targetSub.Text = string.format("Pantry %d / %d", n, Constants.PANTRY_MAX)
		renderGrid(stashGrid, stash, 0)
		if context.mode == "market" and targetStatus.Text == "" then
			targetStatus.Text = if isTouchOnly() then "Hold a stash tile to sell it" else "Ctrl+click a stash tile to sell it"
		end
	elseif next(stashGrid.tiles) ~= nil then
		renderGrid(stashGrid, {}, 0)
	end
	refreshButtons()
end

onTileActivated = function(tile: Tile, action: string)
	local entry = tile.entry
	if action == "move" then
		moveEntry(entry)
	elseif action == "drop" then
		dropEntry(entry)
	else
		selectedKey = if selectedKey == entry.key then nil else entry.key
	end
	dirty = true
end

------------------------------------------------------------------ open / close
function BackpackController.isOpen(): boolean
	return isOpen
end

function BackpackController.close()
	if not isOpen then
		return
	end
	isOpen = false
	selectedKey = nil
	UiTheme.modalClose(gui, dim, bounce, function()
		return not isOpen
	end)
	if closeMenu then
		closeMenu()
		closeMenu = nil
	end
end

function BackpackController.open()
	if isOpen then
		return
	end
	isOpen = true
	context = computeContext()
	layoutPanels()
	dirty = true
	UiTheme.modalOpen(gui, dim, bounce)
	task.defer(rebuild)
	closeMenu = InputController.pushMenu({ back = BackpackController.close })
	if UserInputService.GamepadEnabled then
		GuiService.SelectedObject = closeButton
	end
	task.spawn(function()
		local nextContext = 0
		while isOpen do
			if os.clock() >= nextContext then
				nextContext = os.clock() + 0.3
				local c = computeContext()
				if c.mode ~= context.mode or c.spot ~= context.spot then
					context = c
					layoutPanels()
					dirty = true
				end
			end
			if dirty then
				rebuild()
			end
			task.wait(0.15)
		end
	end)
end

function BackpackController.toggle()
	if isOpen then
		BackpackController.close()
	else
		BackpackController.open()
	end
end

------------------------------------------------------------------ build
local function panelTop(parent: GuiObject, title: string): (Frame, TextLabel)
	local top: Frame = create("Frame", {
		Name = "Top",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.04, 0.03),
		Size = UDim2.fromScale(0.92, 0.13),
		ZIndex = 3,
		Parent = parent,
	})
	local lbl = UiTheme.text({
		Name = "Title",
		Size = UDim2.fromScale(0.42, 1),
		Text = title,
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 4,
		Parent = top,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	return top, lbl
end

local function makeWell(parent: GuiObject, source: Source): Grid
	local well: ScrollingFrame = create("ScrollingFrame", {
		Name = "Well",
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromScale(0.04, 0.18),
		Size = UDim2.fromScale(0.92, 0.78),
		CanvasSize = UDim2.fromOffset(0, 0),
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ScrollBarThickness = 6,
		ScrollBarImageColor3 = C.WoodDeep,
		ZIndex = 3,
		Parent = parent,
	})
	well:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		dirty = true
	end)
	return { well = well, tiles = {}, empties = {}, source = source }
end

local function equipSlot(parent: GuiObject, y: number, h: number, name: string): (ImageLabel, TextLabel)
	local slot: ImageLabel = UiTheme.Inset({
		Name = name,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, y),
		Size = UDim2.fromScale(0.86, h),
		ZIndex = 3,
		Parent = parent,
	})
	local swatch: Frame = create("Frame", {
		Name = "Swatch",
		BorderSizePixel = 0,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.8, 0.62),
		Visible = false,
		ZIndex = 4,
		Parent = slot,
	})
	UiTheme.stroke(swatch, 0.75)
	local txt = UiTheme.text({
		Name = "Text",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.86, 0.8),
		Text = "",
		TextWrapped = true,
		ZIndex = 5,
		Parent = slot,
	}, { size = 10, font = UiTheme.BodyFont, color = C.Cream, stroke = 1 })
	return slot, txt
end

local function sectionLabel(parent: GuiObject, y: number, text: string)
	UiTheme.text({
		Name = text .. "Label",
		Position = UDim2.fromScale(0.07, y),
		Size = UDim2.fromScale(0.86, 0.07),
		Text = text,
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 3,
		Parent = parent,
	}, { size = 11, font = UiTheme.HeaderFont, color = C.GoldHi, stroke = 1 })
end

function BackpackController.init()
	gui = UiTheme.screenGui("Backpack", 33)
	gui.Enabled = false
	dim = create("TextButton", {
		Name = "Dim",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 1,
		Text = "",
		AutoButtonColor = false,
		Selectable = false,
		Parent = gui,
	})
	dim.Activated:Connect(BackpackController.close)
	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.53),
		Size = UDim2.fromScale(0.94, 0.86),
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 2.25, Parent = window })
	create("UISizeConstraint", { MaxSize = Vector2.new(1620, 720), Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	UiTheme.Header("BACKPACK", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0),
		Size = UDim2.fromScale(0.3, 0.15),
		ZIndex = 20,
		Parent = window,
	}, 22)
	closeButton = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.985, 0.04),
		Size = UDim2.fromScale(0.15, 0.15),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 21,
		Parent = window,
	}, BackpackController.close)
	UiTheme.minTouch(closeButton)
	InputController.bindMenuButton("Back", closeButton :: any)

	local body: Frame = create("Frame", {
		Name = "Body",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.025, 0.11),
		Size = UDim2.fromScale(0.95, 0.7),
		Parent = window,
	})

	-- Backpack (left)
	bagPanel = UiTheme.Inset({ Name = "BagPanel", Size = UDim2.fromScale(0.818, 1), ZIndex = 2, Parent = body })
	local bagTop = panelTop(bagPanel, "Backpack")
	slotsLabel = UiTheme.text({
		Name = "Slots",
		Position = UDim2.fromScale(0.3, 0),
		Size = UDim2.fromScale(0.26, 1),
		Text = "0 / 6 slots",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 4,
		Parent = bagTop,
	}, { size = 12, font = UiTheme.BodyFont, color = C.Cream, stroke = 1 })
	speedLabel = UiTheme.text({
		Name = "Speed",
		Position = UDim2.fromScale(0.55, 0),
		Size = UDim2.fromScale(0.22, 1),
		Text = "Speed 100%",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Left,
		ZIndex = 4,
		Parent = bagTop,
	}, { size = 11, font = UiTheme.BodyFont, color = C.CreamLip, stroke = 1 })
	local valueBox: Frame = create("Frame", {
		Name = "Value",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.24, 1),
		ZIndex = 4,
		Parent = bagTop,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Right,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		Padding = UDim.new(0.04, 0),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = valueBox,
	})
	UiTheme.iconImage("currency_crumbs", {
		LayoutOrder = 1,
		Size = UDim2.fromScale(1, 1),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 5,
		Parent = valueBox,
	})
	valueLabel = UiTheme.text({
		Name = "Amount",
		LayoutOrder = 2,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		Text = "0",
		TextWrapped = false,
		ZIndex = 5,
		Parent = valueBox,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.GoldHi, stroke = 1 })
	bagGrid = makeWell(bagPanel, "bag")

	-- Target (middle): sell spot / den stash
	targetPanel = UiTheme.Inset({ Name = "TargetPanel", Visible = false, ZIndex = 2, Parent = body })
	local tTop: Frame
	tTop, targetTitle = panelTop(targetPanel, "Den stash")
	targetTitle.Size = UDim2.fromScale(0.62, 1)
	targetSub = UiTheme.text({
		Name = "Sub",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.36, 1),
		Text = "",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Right,
		ZIndex = 4,
		Parent = tTop,
	}, { size = 10, font = UiTheme.BodyFont, color = C.CreamLip, stroke = 1 })
	stashGrid = makeWell(targetPanel, "stash")
	stashGrid.well.Size = UDim2.fromScale(0.92, 0.68)
	dropZone = create("TextButton", {
		Name = "DropZone",
		Text = "",
		AutoButtonColor = false,
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.04, 0.18),
		Size = UDim2.fromScale(0.92, 0.68),
		Visible = false,
		ZIndex = 3,
		Parent = targetPanel,
	})
	UiTheme.Inset({ Name = "Bg", Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = dropZone })
	UiTheme.iconImage("pack_basket", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.4),
		Size = UDim2.fromScale(0.45, 0.45),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 4,
		Parent = dropZone,
	})
	dropZoneText = UiTheme.text({
		Name = "Hint",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.7),
		Size = UDim2.fromScale(0.9, 0.24),
		Text = "",
		ZIndex = 4,
		Parent = dropZone,
	}, { size = 11, font = UiTheme.BodyFont, color = C.Cream, stroke = 1 })
	dropZone.Activated:Connect(function()
		local e = selectedEntry()
		if e then
			moveEntry(e)
			dirty = true
		end
	end)
	targetStatus = UiTheme.text({
		Name = "Status",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.fromScale(0.5, 0.98),
		Size = UDim2.fromScale(0.92, 0.1),
		Text = "",
		TextWrapped = false,
		TextTruncate = Enum.TextTruncate.AtEnd,
		ZIndex = 4,
		Parent = targetPanel,
	}, { size = 11, font = UiTheme.HeaderFont, color = C.GoldHi, stroke = 1 })

	-- Equipment (right)
	equipPanel = UiTheme.Inset({
		Name = "EquipPanel",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.17, 1),
		ZIndex = 2,
		Parent = body,
	})
	sectionLabel(equipPanel, 0.03, "Gadget")
	gadgetSlot, gadgetText = equipSlot(equipPanel, 0.1, 0.22, "GadgetSlot")
	sectionLabel(equipPanel, 0.34, "Charm")
	charmSlot, charmText = equipSlot(equipPanel, 0.41, 0.16, "CharmSlot")
	sectionLabel(equipPanel, 0.59, "Pocket")
	pocketFrame = create("Frame", {
		Name = "Pocket",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.67),
		Size = UDim2.fromScale(0.86, 0.3),
		ClipsDescendants = true,
		ZIndex = 3,
		Parent = equipPanel,
	})
	create("UIGridLayout", {
		CellSize = UDim2.fromScale(0.48, 0.3),
		CellPadding = UDim2.fromScale(0.04, 0.04),
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = pocketFrame,
	})

	-- Footer: selection info + actions
	local footer: Frame = create("Frame", {
		Name = "Footer",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.025, 0.83),
		Size = UDim2.fromScale(0.95, 0.14),
		Parent = window,
	})
	infoLabel = UiTheme.text({
		Name = "Info",
		Size = UDim2.fromScale(0.46, 1),
		Text = "",
		TextWrapped = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		Parent = footer,
	}, { size = 11, font = UiTheme.BodyFont, color = C.Cream, stroke = 1 })
	local function footerButton(style: UiTheme.ButtonStyle, text: string, x: number, w: number, onClick: () -> ()): UiTheme.ButtonObj
		local b = UiTheme.Button({
			style = style,
			text = text,
			textSize = 13,
			props = {
				Name = text,
				AnchorPoint = Vector2.new(1, 0.5),
				Position = UDim2.fromScale(x, 0.5),
				Size = UDim2.fromScale(w, 0.92),
				Parent = footer,
			},
			onClick = onClick,
		})
		UiTheme.minTouch(b.button)
		return b
	end
	takeAllBtn = footerButton("gold_m", "Sell all", 1, 0.16, function()
		task.spawn(takeAll)
	end)
	moveBtn = footerButton("green", "Move", 0.83, 0.15, function()
		local e = selectedEntry()
		if e then
			moveEntry(e)
			dirty = true
		end
	end)
	dropBtn = footerButton("red", "Drop", 0.67, 0.15, function()
		local e = selectedEntry()
		if e then
			dropEntry(e)
			dirty = true
		end
	end)

	-- Gamepad: X = quick move, Y = drop on the selected tile (Menu context owns A/B).
	UserInputService.InputBegan:Connect(function(input: InputObject)
		if not isOpen then
			return
		end
		local kc = input.KeyCode
		if kc ~= Enum.KeyCode.ButtonX and kc ~= Enum.KeyCode.ButtonY then
			return
		end
		local sel = GuiService.SelectedObject
		for _, grid in { bagGrid, stashGrid } do
			for _, tile in grid.tiles do
				if tile.frame == sel then
					onTileActivated(tile, if kc == Enum.KeyCode.ButtonX then "move" else "drop")
					return
				end
			end
		end
	end)

	for _, attr in { "CarryWeight", "CarryCapacity", "CarryValue", "CarrySlots", "CarrySlotsUsed", "PocketCrumbs", "Keys",
		"GadgetId", "GadgetRarity" } do
		player:GetAttributeChangedSignal(attr):Connect(function()
			dirty = true
		end)
	end
	CollectionService:GetInstanceAddedSignal("Pickup"):Connect(function()
		dirty = true
	end)
	CollectionService:GetInstanceRemovedSignal("Pickup"):Connect(function()
		dirty = true
	end)
	DataController.onChanged(function(path: DataController.Path)
		if #path == 0 or DataController.touches(path, { "season" }) then
			dirty = true
		end
	end)
	UserInputService.LastInputTypeChanged:Connect(function()
		dirty = true
	end)
	InputController.onHudAction("Backpack", BackpackController.toggle)
end

return BackpackController
