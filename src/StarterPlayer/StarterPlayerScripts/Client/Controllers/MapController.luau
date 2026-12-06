--!strict
-- MapController: full-screen island map (owner 2026-12-06: the zone status lives on the map + on the buildings,
-- not on the HUD). Opened only by the player: HUD Map button, M key, gamepad View/Select. Display only.
--
-- ScreenGui "Map" (Enabled false, DisplayOrder 32, ResetOnSpawn false, ScreenInsets CoreUISafeInsets)
--   Dim (TextButton, full screen, black 1 -> 0.45; tap outside = close)
--   Window (Frame, AnchorPoint .5,.5, Position {.5,0},{.53,0}, Size {0.9,0},{0.9,0} RelativeYY, AR 1) -> Bounce (UIScale)
--     Panel (panel_wood, Slice)  Header (header_plank + "ISLAND MAP")  Close (close_button, Menu.Back, >= 44 pt)
--     MapClip (Frame, Position/Size inset 6.5%, ClipsDescendants)
--       MapImage (ImageLabel, island_map_1024 = clean Blender top-down render, Size {1,0},{1,0})
--       Pins (Frame) -> Pin_<tag>_<n> (ImageButton, atlas pin glyph, Size {0.05,0} AR 1, min 32 px)
--                        (C9 Sell Stations pin_cart, C10 Exit Points pin_tunnel, C11 heist = glyph star 0.075)
--                     -> Zone_<zoneId> (Frame) -> Ring (ZoneRingWidget, Size {0.085,0} wide) + Hit (TextButton, 44 pt min)
--                     -> Player (ImageLabel, atlas pin_player, Rotation = character heading, north up)
--       Tooltip (ImageLabel tooltip_wood, Slice, AutomaticSize XY) -> UIPadding, UIListLayout, Name, Detail
--         + Pointer (ImageLabel, atlas tooltip_pointer) above it
-- World -> map: Config/MapView.toUV (same orthographic camera as the island top-down preview).
-- While open: pins/rings/arrow refresh at 10 Hz; tooltip text follows the selected ring's live status.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local UiAssets = require(Controllers.UiAssets)
local InputController = require(Controllers.InputController)
local ZoneInfo = require(Controllers.ZoneInfo)
local ZoneRingWidget = require(Controllers.ZoneRingWidget)
local MapView = require(ReplicatedStorage.Shared.Config.MapView)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local MapController = {}

local gui: ScreenGui
local dim: TextButton
local bounce: UIScale
local pinsFrame: Frame
local playerPin: ImageLabel
local tooltip: ImageLabel
local tipPointer: ImageLabel
local tipName: TextLabel
local tipDetail: TextLabel
local closeButton: ImageButton
local isOpen = false
local closeMenu: (() -> ())? = nil
local tipZone: string? = nil
local tipStatic: { name: string, detail: string }? = nil

type ZonePin = { zone: ZoneInfo.Zone, holder: Frame, ring: ZoneRingWidget.Ring }
local zonePins: { [string]: ZonePin } = {}
local poiPins: { ImageButton } = {}

local function uvPos(pos: Vector3): UDim2
	local uv = MapView.toUV(pos)
	return UDim2.fromScale(math.clamp(uv.X, 0, 1), math.clamp(uv.Y, 0, 1))
end

local function hideTip()
	tipZone = nil
	tipStatic = nil
	tooltip.Visible = false
	tipPointer.Visible = false
end

local function showTipAt(pos: UDim2, below: number, name: string, detail: string, detailColor: Color3)
	tipName.Text = name
	tipDetail.Text = detail
	tipDetail.TextColor3 = detailColor
	local u = pos.X.Scale
	tooltip.AnchorPoint = Vector2.new(if u < 0.22 then 0.1 elseif u > 0.78 then 0.9 else 0.5, 0)
	tooltip.Position = pos + UDim2.fromScale(0, below + 0.018)
	tipPointer.Position = pos + UDim2.fromScale(0, below)
	tooltip.Visible = true
	tipPointer.Visible = true
end

local function detailColor(phase: string): Color3
	return if phase == "open" then Color3.fromHex("8FE38A") elseif phase == "restock" then C.CreamLip else C.GoldHi
end

local function refreshTip()
	if tipZone then
		local p = zonePins[tipZone]
		if p then
			local st = ZoneInfo.status(p.zone)
			showTipAt(p.holder.Position, 0.05, p.zone.name, st.detail, detailColor(st.phase))
		end
	end
end

local function addZonePin(zone: ZoneInfo.Zone)
	if zonePins[zone.id] then
		return
	end
	local holder: Frame = create("Frame", {
		Name = "Zone_" .. zone.id,
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.4),
		Size = UDim2.fromScale(0.085, 0.106),
		Position = uvPos(zone.anchor),
		ZIndex = 20,
		Parent = pinsFrame,
	})
	local ring = ZoneRingWidget.new(zone, { textSize = 10, zIndex = 20 })
	ring.frame.Size = UDim2.fromScale(1, 1)
	ring.frame.Parent = holder
	local hit: TextButton = create("TextButton", {
		Name = "Hit",
		BackgroundTransparency = 1,
		Text = "",
		Size = UDim2.fromScale(1, 1),
		ZIndex = 30,
		Parent = holder,
	})
	UiTheme.minTouch(hit)
	UiTheme.attachPress(hit, nil, nil, {})
	hit.Activated:Connect(function()
		if tipZone == zone.id then
			hideTip()
		else
			tipStatic = nil
			tipZone = zone.id
			refreshTip()
		end
	end)
	zonePins[zone.id] = { zone = zone, holder = holder, ring = ring }
end

-- True when pos lies on the island map image (The Hollow, AllInOne test areas etc. fall off it).
local function onMap(pos: Vector3): boolean
	local uv = MapView.toUV(pos)
	return uv.X >= 0 and uv.X <= 1 and uv.Y >= 0 and uv.Y <= 1
end

local function addPoiPin(glyph: string, label: string, pos: Vector3, detail: string?): ImageButton
	local pin: ImageButton = create("ImageButton", {
		Name = "Pin_" .. glyph .. "_" .. (#poiPins + 1),
		BackgroundTransparency = 1,
		AutoButtonColor = false,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = uvPos(pos),
		Size = UDim2.fromScale(0.05, 0.05),
		ZIndex = 10,
		Parent = pinsFrame,
	})
	if UiAssets.HudRects[glyph] then
		UiAssets.applyHud(pin, glyph)
	else
		pin.Image = UiAssets.glyph(glyph)   -- C11: plain glyph pins (heist star)
		pin.ScaleType = Enum.ScaleType.Fit
	end
	create("UISizeConstraint", { MinSize = Vector2.new(28, 28), Parent = pin })
	UiTheme.attachPress(pin, nil, nil, {})
	pin.Activated:Connect(function()
		tipZone = nil
		tipStatic = { name = label, detail = detail or "" }
		showTipAt(pin.Position, 0.03, label, detail or "", C.Gold)
		tipDetail.Visible = detail ~= nil and detail ~= ""
	end)
	table.insert(poiPins, pin)
	return pin
end

-- C11: the current Big Heist (ServerState Heist* attributes), drawn bigger than the static pins.
local function addHeistPin()
	local state = ReplicatedStorage:FindFirstChild("ServerState")
	if not state then
		return
	end
	local phase = state:GetAttribute("HeistPhase")
	local pos = state:GetAttribute("HeistPos")
	if (phase ~= "Warning" and phase ~= "Live") or typeof(pos) ~= "Vector3" or not onMap(pos) then
		return
	end
	local title = state:GetAttribute("HeistTitle")
	local site = state:GetAttribute("HeistSiteName")
	local label = if type(title) == "string" and title ~= "" then title else "Big Heist"
	local detail = (if phase == "Live" then "LIVE NOW" else "Starting soon")
		.. (if type(site) == "string" and site ~= "" then " - " .. site else "")
	local pin = addPoiPin(MapView.heistGlyph, label, pos, detail)
	pin.Size = UDim2.fromScale(0.075, 0.075)
	pin.ZIndex = 12
end

local function rebuildPois()
	for _, p in poiPins do
		p:Destroy()
	end
	table.clear(poiPins)
	for _, def in MapView.pins do
		if def.parked then
			continue   -- C9/C10: replaced for players (kept in MapView for reference)
		end
		local found: { { pos: Vector3, label: string } } = {}
		for _, inst in CollectionService:GetTagged(def.tag) do
			local pos: Vector3? = nil
			if inst:IsA("BasePart") then
				pos = inst.Position
			elseif inst:IsA("Model") then
				pos = inst:GetPivot().Position
			end
			if pos and onMap(pos) then
				local label = def.label
				local attr = def.labelAttr
				if attr then
					local v = inst:GetAttribute(attr)
					if type(v) == "string" and v ~= "" then
						label = v
					end
				end
				table.insert(found, { pos = pos, label = label })
			end
		end
		-- Streamed-out markers: use the config positions for any not seen (match by proximity).
		for _, fb in def.fallback do
			local near = false
			for _, f in found do
				if (Vector2.new(f.pos.X, f.pos.Z) - Vector2.new(fb.X, fb.Z)).Magnitude < 40 then
					near = true
					break
				end
			end
			if not near then
				table.insert(found, { pos = fb, label = def.label })
			end
		end
		for _, f in found do
			addPoiPin(def.glyph, f.label, f.pos)
		end
	end
	addHeistPin()
end

local function refreshPins()
	local now = workspace:GetServerTimeNow()
	for _, p in zonePins do
		p.holder.Position = uvPos(p.zone.anchor)
		p.ring.set(ZoneInfo.status(p.zone, now))
	end
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if hrp and hrp:IsA("BasePart") then
		playerPin.Visible = true
		playerPin.Position = uvPos(hrp.Position)
		local look = hrp.CFrame.LookVector
		playerPin.Rotation = math.deg(math.atan2(look.X, -look.Z))
	else
		playerPin.Visible = false
	end
	if tipZone then
		refreshTip()
	end
end

function MapController.isOpen(): boolean
	return isOpen
end

function MapController.close()
	if not isOpen then
		return
	end
	isOpen = false
	hideTip()
	UiTheme.modalClose(gui, dim, bounce, function()
		return not isOpen
	end)
	if closeMenu then
		closeMenu()
		closeMenu = nil
	end
end

function MapController.open()
	if isOpen then
		return
	end
	isOpen = true
	rebuildPois()
	refreshPins()
	UiTheme.modalOpen(gui, dim, bounce)
	closeMenu = InputController.pushMenu({ back = MapController.close })
	if UserInputService.GamepadEnabled then
		GuiService.SelectedObject = closeButton
	end
	task.spawn(function()
		while isOpen do
			refreshPins()
			task.wait(0.1)
		end
	end)
end

function MapController.toggle()
	if isOpen then
		MapController.close()
	else
		MapController.open()
	end
end

function MapController.init()
	ZoneInfo.init()
	gui = UiTheme.screenGui("Map", 32)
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
	dim.Activated:Connect(MapController.close)

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.53),
		Size = UDim2.fromScale(0.9, 0.9),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	UiTheme.Header("ISLAND MAP", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.012),
		Size = UDim2.fromScale(0.5, 0.11),
		ZIndex = 40,
		Parent = window,
	}, 22)
	closeButton = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.975, 0.03),
		Size = UDim2.fromScale(0.11, 0.11),
		ZIndex = 41,
		Parent = window,
	}, MapController.close)
	UiTheme.minTouch(closeButton)
	InputController.bindMenuButton("Back", closeButton :: any)

	local clip: Frame = create("Frame", {
		Name = "MapClip",
		BackgroundColor3 = Color3.fromHex("4FA8D8"),
		BackgroundTransparency = 0,
		BorderSizePixel = 0,
		ClipsDescendants = true,
		Position = UDim2.fromScale(0.065, 0.075),
		Size = UDim2.fromScale(0.87, 0.85),
		ZIndex = 2,
		Parent = window,
	})
	-- keep the map square inside the clip (the clip is a touch taller than wide to clear the header)
	local mapImage: ImageLabel = create("ImageLabel", {
		Name = "MapImage",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Image = "rbxassetid://" .. tostring(MapView.image),
		ScaleType = Enum.ScaleType.Stretch,
		ZIndex = 3,
		Parent = clip,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1, Parent = mapImage })
	pinsFrame = create("Frame", {
		Name = "Pins",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 10,
		Parent = mapImage,
	})
	playerPin = create("ImageLabel", {
		Name = "Player",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Size = UDim2.fromScale(0.045, 0.045),
		ZIndex = 35,
		Parent = pinsFrame,
	})
	UiAssets.applyHud(playerPin, "pin_player")

	tooltip = UiTheme.image("tooltip_wood", {
		Name = "Tooltip",
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.fromOffset(0, 0),
		Visible = false,
		ZIndex = 50,
		Parent = pinsFrame,
	})
	local pad: UIPadding = create("UIPadding", { Parent = tooltip })
	UiTheme.onScale(tooltip, function(kk: number)
		local p = math.floor(9 * kk + 0.5)
		pad.PaddingLeft = UDim.new(0, p)
		pad.PaddingRight = UDim.new(0, p)
		pad.PaddingTop = UDim.new(0, math.floor(p * 0.6))
		pad.PaddingBottom = UDim.new(0, math.floor(p * 0.9))
	end)
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Vertical,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Parent = tooltip,
	})
	tipName = UiTheme.text({
		Name = "Name",
		LayoutOrder = 1,
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.fromOffset(0, 0),
		TextWrapped = false,
		Text = "",
		ZIndex = 51,
		Parent = tooltip,
	}, { size = 12, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	tipDetail = UiTheme.text({
		Name = "Detail",
		LayoutOrder = 2,
		AutomaticSize = Enum.AutomaticSize.XY,
		Size = UDim2.fromOffset(0, 0),
		TextWrapped = false,
		Text = "",
		ZIndex = 51,
		Parent = tooltip,
	}, { size = 12, font = UiTheme.BodyFont, color = C.GoldHi, stroke = 1 })
	tipPointer = create("ImageLabel", {
		Name = "Pointer",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0),
		Size = UDim2.fromScale(0.028, 0.017),
		Visible = false,
		ZIndex = 52,
		Parent = pinsFrame,
	})
	UiAssets.applyHud(tipPointer, "tooltip_pointer")
	-- re-show the detail line for zone tooltips
	tipName:GetPropertyChangedSignal("Text"):Connect(function()
		local static = tipStatic
		tipDetail.Visible = tipZone ~= nil or (static ~= nil and static.detail ~= "")   -- C11 heist pin has a detail
	end)
	ZoneInfo.onAdded(addZonePin)
	-- C11: redraw the heist pin while the map is open when the event changes phase / site.
	task.spawn(function()
		local state = ReplicatedStorage:WaitForChild("ServerState", 30)
		if not state then
			return
		end
		for _, attr in { "HeistPhase", "HeistPos" } do
			state:GetAttributeChangedSignal(attr):Connect(function()
				if isOpen then
					hideTip()
					rebuildPois()
				end
			end)
		end
	end)
	InputController.onHudAction("Map", MapController.toggle)
end

return MapController
