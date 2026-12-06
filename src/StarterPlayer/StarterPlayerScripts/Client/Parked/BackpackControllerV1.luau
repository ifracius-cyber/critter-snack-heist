--!nocheck
-- PARKED 2026-12-06 (C8): the pre-slot-grid Backpack panel (one slot per weight unit, Drop with "Sure?").
-- Not required by Main. To restore: move back to Controllers/BackpackController.luau (it requires its siblings via
-- script.Parent, so it only runs from the Controllers folder).
-- BackpackController: the Backpack panel (owner 2026-12-06: replaces the "Bag 0/6" HUD pill). Opened only by the
-- player (HUD Backpack button, B, gamepad DPadRight); closed by X, B again, Back, or tapping outside.
-- Reads the carry from the same server state the old Bag pill used: player attributes CarryWeight / CarryCapacity /
-- CarryValue, plus the carried Pickup models (tag Pickup, attribute CarrierUserId = me; Uid, ItemId, Kind, Tier,
-- Value, Weight, Rarity). Never mutates anything: Drop fires RequestDropSnack {uid} (CONTRACTS §3.2) after a
-- second tap within 3 s ("Sure?").
--
-- Capacity is weight (SPEC §3.4), so the grid shows one slot per weight unit: a Common fills 1 slot, a Rare 2,
-- an Epic 4, a Legendary 8 (capped to one row, with an "xN" weight tag); free weight shows as empty slots.
--
-- ScreenGui "Backpack" (Enabled false, DisplayOrder 33, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   Dim (TextButton, full screen; tap outside = close)
--   Window (Frame, AnchorPoint .5,.5, Position {.5,0},{.54,0}, Size {1.72,0},{0.74,0} RelativeYY, AR 2.32) -> Bounce
--     Panel (panel_wood)  Header (header_plank "BACKPACK")  Close (close_button, Menu.Back)
--     WeightRow (Frame) -> Label "Weight 4 / 6", Bar (UiTheme.ProgressBar gold), Speed "Speed 80%"
--     Well (ScrollingFrame, 6 slot columns, rows grow, AutomaticCanvasSize Y)
--       Slot_<n> (rarity_frame_<r> ImageLabel, spans weight columns) -> Icon (3D), Name, Value (crumb icon + text),
--         Drop (UiTheme.Button red "Drop" -> "Sure?")      Empty_<n> (panel_inner, "empty")
--     Footer -> Crumbs icon + "Total 65", Hint ("B / X / tap outside to close")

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
local Shared = ReplicatedStorage.Shared
local Formulas = require(Shared.Formulas)
local Snacks = require(Shared.Config.Snacks)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local BackpackController = {}

local COLS = 6
local gui: ScreenGui
local dim: TextButton
local bounce: UIScale
local well: ScrollingFrame
local weightLabel: TextLabel
local weightBar: UiTheme.BarObj
local speedLabel: TextLabel
local totalLabel: TextLabel
local closeButton: ImageButton
local isOpen = false
local closeMenu: (() -> ())? = nil
local confirmUid: string? = nil
local confirmUntil = 0
local dirty = true

type Carried = { uid: string, itemId: string, kind: string, rarity: string, value: number, weight: number, name: string }

local function fmt(n: number): string
	return if n == math.floor(n) then tostring(n) else string.format("%.1f", n)
end

local function carriedItems(): { Carried }
	local out: { Carried } = {}
	for _, m in CollectionService:GetTagged("Pickup") do
		if m:GetAttribute("CarrierUserId") == player.UserId then
			local kind = tostring(m:GetAttribute("Kind") or "Snack")
			local weight = tonumber(m:GetAttribute("Weight")) or 0
			if kind ~= "CrumbPouch" and weight > 0 then
				local itemId = tostring(m:GetAttribute("ItemId") or "")
				local def: any = (Snacks :: any)[itemId]
				local rarity = tostring(m:GetAttribute("Rarity") or "")
				if rarity == "" then
					rarity = tostring(m:GetAttribute("Tier") or "Common")
				end
				table.insert(out, {
					uid = tostring(m:GetAttribute("Uid") or ""),
					itemId = itemId,
					kind = kind,
					rarity = rarity,
					value = tonumber(m:GetAttribute("Value")) or 0,
					weight = weight,
					name = if def then def.displayName else itemId,
				})
			end
		end
	end
	table.sort(out, function(a: Carried, b: Carried): boolean
		return a.uid < b.uid
	end)
	return out
end

local function iconFor(item: Carried): string
	local id = (UiAssets.Icons :: any)[item.itemId .. "_icon"]
	if id then
		return "rbxassetid://" .. tostring(id)
	end
	return UiAssets.icon("pack_handful")
end

local function speedPercent(weight: number): number
	local bag = DataController.get({ "season", "den", "bagLevel" })
	local lv = if type(bag) == "number" then bag else 0
	local base = Formulas.walkSpeed(0, lv)
	return math.floor(Formulas.walkSpeed(weight, lv) / math.max(base, 1) * 100 + 0.5)
end

local function clearWell()
	for _, c in well:GetChildren() do
		if c:IsA("GuiObject") then
			c:Destroy()
		end
	end
end

local function slotRect(col: number, row: number, span: number): (UDim2, UDim2)
	local cw = 1 / COLS
	local gap = 0.012
	return UDim2.new(col * cw + gap / 2, 0, 0, 0), UDim2.new(span * cw - gap, 0, 0, 0)
end

local function rebuild()
	dirty = false
	local weight = tonumber(player:GetAttribute("CarryWeight")) or 0
	local cap = tonumber(player:GetAttribute("CarryCapacity")) or 0
	local value = tonumber(player:GetAttribute("CarryValue")) or 0
	weightLabel.Text = string.format("Weight %s / %s", fmt(weight), fmt(cap))
	weightBar.set(if cap > 0 then weight / cap else 0)
	speedLabel.Text = string.format("Speed %d%%", speedPercent(weight))
	totalLabel.Text = "Total " .. tostring(math.floor(value + 0.5))
	clearWell()
	-- pixel row height from the well width (tiles keep AR ~0.62 per column)
	local wellW = math.max(well.AbsoluteSize.X, 60)
	local rowH = math.floor(wellW / COLS / 0.62)
	local rowGap = math.floor(rowH * 0.06)
	local col, row = 0, 0
	local used = 0
	local function place(obj: GuiObject, span: number)
		if col + span > COLS then
			col, row = 0, row + 1
		end
		local pos, size = slotRect(col, row, span)
		obj.Position = UDim2.new(pos.X.Scale, 0, 0, row * (rowH + rowGap))
		obj.Size = UDim2.new(size.X.Scale, 0, 0, rowH)
		obj.Parent = well
		col += span
	end
	for i, item in carriedItems() do
		local span = math.clamp(math.floor(item.weight + 0.5), 1, COLS)
		used += math.max(1, math.floor(item.weight + 0.5))
		local tile: ImageLabel = UiTheme.RarityFrame(item.rarity, { Name = "Slot_" .. i })
		tile.ZIndex = 3
		UiTheme.iconImage("pack_handful", {
			Name = "Icon",
			Image = iconFor(item),
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(0.5, 0.06),
			Size = UDim2.fromScale(0.6, 0.6),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			ZIndex = 4,
			Parent = tile,
		})
		local nameLbl = UiTheme.text({
			Name = "Name",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(0.5, 0.42),
			Size = UDim2.fromScale(0.86, 0.2),
			Text = item.name,
			TextWrapped = true,
			ZIndex = 4,
			Parent = tile,
		}, { size = 10, font = UiTheme.BodyFont, color = C.Outline })
		nameLbl.TextYAlignment = Enum.TextYAlignment.Top
		local valueRow: Frame = create("Frame", {
			Name = "Value",
			BackgroundTransparency = 1,
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(0.5, 0.62),
			Size = UDim2.fromScale(0.9, 0.11),
			ZIndex = 4,
			Parent = tile,
		})
		create("UIListLayout", {
			FillDirection = Enum.FillDirection.Horizontal,
			HorizontalAlignment = Enum.HorizontalAlignment.Center,
			VerticalAlignment = Enum.VerticalAlignment.Center,
			Padding = UDim.new(0.03, 0),
			SortOrder = Enum.SortOrder.LayoutOrder,
			Parent = valueRow,
		})
		UiTheme.iconImage("currency_crumbs", {
			LayoutOrder = 1,
			Size = UDim2.fromScale(1, 1),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			ZIndex = 5,
			Parent = valueRow,
		})
		UiTheme.text({
			Name = "Amount",
			LayoutOrder = 2,
			AutomaticSize = Enum.AutomaticSize.X,
			Size = UDim2.fromScale(0, 1),
			Text = tostring(item.value) .. (if item.weight > COLS then ("  x" .. fmt(item.weight)) else ""),
			TextWrapped = false,
			ZIndex = 5,
			Parent = valueRow,
		}, { size = 11, font = UiTheme.HeaderFont, color = C.GoldHi, stroke = 1 })
		local confirming = confirmUid == item.uid and os.clock() < confirmUntil
		local btn = UiTheme.Button({
			style = "red",
			text = if confirming then "Sure?" else "Drop",
			textSize = 11,
			props = {
				Name = "Drop",
				AnchorPoint = Vector2.new(0.5, 1),
				Position = UDim2.fromScale(0.5, 0.95),
				Size = UDim2.new(math.min(0.84, 0.84 / span * 1.6), 0, 0.2, 0),
				ZIndex = 6,
				Parent = tile,
			},
			onClick = function()
				if confirmUid == item.uid and os.clock() < confirmUntil then
					confirmUid = nil
					Net.fire("RequestDropSnack", { uid = item.uid })
				else
					confirmUid = item.uid
					confirmUntil = os.clock() + 3
					dirty = true
					task.delay(3.05, function()
						if confirmUid == item.uid and os.clock() >= confirmUntil then
							confirmUid = nil
							dirty = true
						end
					end)
				end
			end,
		})
		if confirming then
			UiTheme.setSprite(btn.button, "button_red_pressed")
		end
		place(tile, span)
	end
	local slots = math.max(COLS, math.floor(cap + 0.5))
	for n = used + 1, slots do
		local empty: ImageLabel = UiTheme.Inset({ Name = "Empty_" .. n })
		empty.ZIndex = 3
		UiTheme.text({
			Name = "Label",
			Size = UDim2.fromScale(1, 1),
			Text = "empty",
			ZIndex = 4,
			Parent = empty,
		}, { size = 10, font = UiTheme.BodyFont, color = C.WoodMid })
		place(empty, 1)
	end
	well.CanvasSize = UDim2.fromOffset(0, (row + 1) * (rowH + rowGap))
end

function BackpackController.isOpen(): boolean
	return isOpen
end

function BackpackController.close()
	if not isOpen then
		return
	end
	isOpen = false
	confirmUid = nil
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
	UiTheme.modalOpen(gui, dim, bounce)
	task.defer(rebuild)
	closeMenu = InputController.pushMenu({ back = BackpackController.close })
	if UserInputService.GamepadEnabled then
		GuiService.SelectedObject = closeButton
	end
	task.spawn(function()
		while isOpen do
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
		Position = UDim2.fromScale(0.5, 0.54),
		Size = UDim2.fromScale(1.72, 0.74),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 2.32, Parent = window })
	create("UISizeConstraint", { MaxSize = Vector2.new(1100, 480), Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	UiTheme.Header("BACKPACK", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.0),
		Size = UDim2.fromScale(0.36, 0.17),
		ZIndex = 20,
		Parent = window,
	}, 22)
	closeButton = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.985, 0.04),
		Size = UDim2.fromScale(0.16, 0.16),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 21,
		Parent = window,
	}, BackpackController.close)
	UiTheme.minTouch(closeButton)
	InputController.bindMenuButton("Back", closeButton :: any)

	local wrow: Frame = create("Frame", {
		Name = "WeightRow",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.05, 0.12),
		Size = UDim2.fromScale(0.9, 0.09),
		Parent = window,
	})
	weightLabel = UiTheme.text({
		Name = "Label",
		Size = UDim2.fromScale(0.24, 1),
		Text = "Weight 0 / 6",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Left,
		Parent = wrow,
	}, { size = 14, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	weightBar = UiTheme.ProgressBar("gold", {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0.25, 0.5),
		Size = UDim2.fromScale(0.55, 0.62),
		Parent = wrow,
	})
	speedLabel = UiTheme.text({
		Name = "Speed",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.18, 1),
		Text = "Speed 100%",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Right,
		Parent = wrow,
	}, { size = 13, font = UiTheme.BodyFont, color = C.GoldHi, stroke = 1 })

	well = create("ScrollingFrame", {
		Name = "Well",
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromScale(0.05, 0.24),
		Size = UDim2.fromScale(0.9, 0.58),
		CanvasSize = UDim2.fromOffset(0, 0),
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ScrollBarThickness = 6,
		ScrollBarImageColor3 = C.WoodDeep,
		Parent = window,
	})
	well:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		dirty = true
	end)

	local footer: Frame = create("Frame", {
		Name = "Footer",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0.05, 0.84),
		Size = UDim2.fromScale(0.9, 0.09),
		Parent = window,
	})
	UiTheme.iconImage("currency_crumbs", {
		Size = UDim2.fromScale(1, 1),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		Parent = footer,
	})
	totalLabel = UiTheme.text({
		Name = "Total",
		Position = UDim2.fromScale(0.06, 0),
		Size = UDim2.fromScale(0.3, 1),
		Text = "Total 0",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Left,
		Parent = footer,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.GoldHi, stroke = 1 })
	UiTheme.text({
		Name = "Hint",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.fromScale(1, 0),
		Size = UDim2.fromScale(0.62, 1),
		Text = "Drop asks twice  ·  B / X / tap outside to close",
		TextWrapped = false,
		TextXAlignment = Enum.TextXAlignment.Right,
		Parent = footer,
	}, { size = 10, font = UiTheme.BodyFont, color = C.Cream })

	for _, attr in { "CarryWeight", "CarryCapacity", "CarryValue" } do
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
	InputController.onHudAction("Backpack", BackpackController.toggle)
end

return BackpackController
