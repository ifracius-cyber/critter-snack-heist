--!strict
-- SpinController (C13): the den Spin Machine modal + the gadget level-up workshop.
-- Opens when the player triggers a SpinMachine's "SpinPrompt" (ProximityPrompt made by SpinService).
-- Every roll, payment and unlock is server-side (RequestSpin / RequestGadgetLevelUp, CONTRACTS §8l); this file
-- only shows the result. Spins are earned in play (daily free spin, heist trips, deliveries); there is NO Robux path.
--
-- ScreenGui "Spin" (Enabled false, DisplayOrder 34, ResetOnSpawn false)
--   Dim (TextButton, tap = close)
--   Window (Frame, UIAspectRatioConstraint 1.7) -> Bounce (UIScale)
--     Panel (panel_wood)  Header (header_plank "SPIN MACHINE")  Close (close_button, Menu.Back)
--     ReelWell (panel_inner) -> Clip (Frame, ClipsDescendants) -> Strip (Frame) -> Tile_<n> (rarity_frame + Name)
--                            -> Marker (gold frame outline, centre)
--     Status (TextLabel: free spin / tickets)  Progress (ProgressBar gold) + ProgressLabel  Odds (TextLabel)
--     SpinButton (gold_l)  Result (TextLabel)
--     Workshop (panel_inner) -> Title, List (ScrollingFrame) -> Row_<gadgetType> (Name, Level, Crumbs button, Parts button)
-- Wood + gold sprites only; no UIGradient, no TextScaled. Reduced motion: the reel jumps straight to the result.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local TweenService = game:GetService("TweenService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)
local DataController = require(Controllers.DataController)
local InputController = require(Controllers.InputController)
local ToastController = require(Controllers.ToastController)
local Shared = ReplicatedStorage.Shared
local Spins = require(Shared.Config.Spins)
local Gadgets = require(Shared.Config.Gadgets)
local Formulas = require(Shared.Formulas)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local SpinController = {}

local TAG = "SpinMachine"
local REEL_TILES = 32         -- tiles in the strip; the result lands on tile RESULT_AT
local RESULT_AT = 28
local VISIBLE = 4             -- tiles visible across the window
local REEL_TIME = math.max(Spins.SpinTime - 0.2, 0.5)

local gui: ScreenGui
local dim: TextButton
local bounce: UIScale
local strip: Frame
local statusLabel: TextLabel
local progressBar: UiTheme.BarObj
local progressLabel: TextLabel
local resultLabel: TextLabel
local spinButton: UiTheme.ButtonObj
local gumButton: UiTheme.ButtonObj? -- Gumdrop spin (Spins.Gumdrops; owner decision 2026-12-06)
local list: ScrollingFrame
local isOpen = false
local spinning = false
local closeMenu: (() -> ())? = nil
local currentMachine: Instance? = nil
local lastTickets: number? = nil

------------------------------------------------------------------ data helpers (display only)
local function spinState(): { [string]: any }
	local s = DataController.get({ "permanent", "spin" })
	return if type(s) == "table" then s else {}
end

local function num(v: any, default: number): number
	return if type(v) == "number" then v else default
end

local function utcDay(): number
	return math.floor(workspace:GetServerTimeNow() / 86400)
end

local function hasFree(): boolean
	return Spins.Earn.DailyFree and num(spinState().lastFreeDay, -1) ~= utcDay()
end

local function gadgetLevel(gadgetType: string): number
	local levels = DataController.get({ "season", "gadgetLevels" })
	local lv = if type(levels) == "table" then levels[gadgetType] else nil
	return math.clamp(math.floor(num(lv, 1)), 1, Gadgets.Levels.MaxLevel)
end

local function bankedCrumbs(): number
	-- Banked Crumbs live at season.crumbs (fall back to 0 if the snapshot shape differs).
	return num(DataController.get({ "season", "crumbs" }), 0)
end

------------------------------------------------------------------ reel
local function makeTile(index: number, rarity: string, name: string): ImageLabel
	local tile: ImageLabel = UiTheme.RarityFrame(rarity, {
		Name = "Tile_" .. index,
		Position = UDim2.fromScale((index - 1) / REEL_TILES + 0.004, 0.08),
		Size = UDim2.fromScale(1 / REEL_TILES - 0.008, 0.84),
		Parent = strip,
	})
	UiTheme.text({
		Name = "Name",
		Position = UDim2.fromScale(0.08, 0.15),
		Size = UDim2.fromScale(0.84, 0.7),
		Text = name,
		ZIndex = tile.ZIndex + 1,
		Parent = tile,
	}, { size = 13, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	return tile
end

-- Visual filler drawn with the same rarity weights the server uses (the result tile is the server's pick).
local function fillerEntry(): Spins.Entry?
	local odds = Spins.odds()
	local r = math.random()
	local acc = 0
	for _, rarity in Spins.RarityOrder do
		acc += odds[rarity] or 0
		if r <= acc then
			local pool = Spins.entriesOf(rarity)
			if #pool > 0 then
				return pool[math.random(1, #pool)]
			end
		end
	end
	return Spins.Pool[1]
end

local function buildStrip(resultId: string?)
	for _, child in strip:GetChildren() do
		child:Destroy()
	end
	for i = 1, REEL_TILES do
		local e: Spins.Entry? = nil
		if i == RESULT_AT and resultId then
			e = Spins.entry(resultId)
		end
		e = e or fillerEntry()
		if e then
			makeTile(i, e.rarity, Spins.displayName(e))
		end
	end
end

-- Strip X (scale of the clip) that centres tile k.
local function stripXFor(k: number): number
	return 0.5 - (k - 0.5) / VISIBLE
end

local function runReel(resultId: string, done: () -> ())
	buildStrip(resultId)
	strip.Position = UDim2.fromScale(stripXFor(3), 0)
	local goal = UDim2.fromScale(stripXFor(RESULT_AT) + (math.random() - 0.5) * 0.12 / VISIBLE, 0)
	if UiTheme.isReducedMotion() then
		strip.Position = UDim2.fromScale(stripXFor(RESULT_AT), 0)
		task.delay(0.2, done)
		return
	end
	local tween = TweenService:Create(strip, TweenInfo.new(REEL_TIME, Enum.EasingStyle.Quint, Enum.EasingDirection.Out),
		{ Position = goal })
	tween.Completed:Once(function()
		-- settle exactly on the result tile
		TweenService:Create(strip, TweenInfo.new(0.15, Enum.EasingStyle.Quad), { Position = UDim2.fromScale(stripXFor(RESULT_AT), 0) }):Play()
		done()
	end)
	tween:Play()
end

------------------------------------------------------------------ status + workshop
local function refreshStatus()
	if not gui then
		return
	end
	local s = spinState()
	local tickets = num(s.tickets, 0)
	local free = hasFree()
	if free then
		statusLabel.Text = ("Free spin ready!  Tickets: %d"):format(tickets)
	else
		statusLabel.Text = ("Spin tickets: %d"):format(tickets)
	end
	local prog = math.clamp(num(s.progress, 0), 0, 1)
	progressBar.set(prog)
	progressLabel.Text = ("Next ticket %d%%  (heists + deliveries)   Parts: %d"):format(math.floor(prog * 100), num(s.parts, 0))
	spinButton.setText(if free then "FREE SPIN" else "SPIN")
	spinButton.setEnabled(not spinning and (free or tickets >= 1))
	if gumButton then
		local gumToday = if num(s.gumDay, -1) == utcDay() then num(s.gumToday, 0) else 0
		local left = Spins.Gumdrops.DailyCap - gumToday
		gumButton.setText(if left > 0 then ("%d GUMDROPS"):format(Spins.Gumdrops.Price) else "DAILY LIMIT")
		gumButton.setEnabled(not spinning and left > 0 and num(player:GetAttribute("Gumdrops"), 0) >= Spins.Gumdrops.Price)
	end
end

local function unlockedGadgets(): { string }
	local out: { string } = {}
	for gadgetType in Gadgets.Types do
		table.insert(out, gadgetType)
	end
	local owned = spinState().gadgets
	if type(owned) == "table" then
		for gadgetType in Gadgets.SpinTypes do
			if owned[gadgetType] == true then
				table.insert(out, gadgetType)
			end
		end
	end
	table.sort(out)
	return out
end

local function levelUp(gadgetType: string, pay: "Crumbs" | "Parts")
	local ok, res = Net.invoke("RequestGadgetLevelUp", { gadgetType = gadgetType, pay = pay })
	if ok and type(res) == "table" and res.ok == true then
		local data = if type(res.data) == "table" then res.data else {}
		local def = Gadgets.def(gadgetType)
		ToastController.show(("%s is now level %d!"):format(if def then def.displayName else gadgetType, num(data.level, 1)), C.Gold)
	elseif ok and type(res) == "table" and type(res.err) == "string" then
		ToastController.showCode(res.err)
	end
end

local function rebuildWorkshop()
	if not list then
		return
	end
	for _, child in list:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	local crumbs = bankedCrumbs()
	local parts = num(spinState().parts, 0)
	for i, gadgetType in unlockedGadgets() do
		local def = Gadgets.def(gadgetType)
		local lv = gadgetLevel(gadgetType)
		local costCrumbs, costParts = Formulas.gadgetLevelCost(lv)
		local row: Frame = create("Frame", {
			Name = "Row_" .. gadgetType,
			LayoutOrder = i,
			BackgroundTransparency = 1,
			Size = UDim2.new(1, 0, 0, 52),
			Parent = list,
		})
		UiTheme.text({
			Name = "Name",
			Position = UDim2.fromScale(0.02, 0),
			Size = UDim2.fromScale(0.42, 1),
			Text = ("%s\nLv %d%s"):format(if def then def.displayName else gadgetType, lv,
				if lv >= Gadgets.Levels.MaxLevel then " (max)" else ""),
			TextXAlignment = Enum.TextXAlignment.Left,
			Parent = row,
		}, { size = 13, color = C.Cream })
		if costCrumbs then
			local b = UiTheme.Button({
				style = "gold_s",
				text = ("%d Crumbs"):format(costCrumbs),
				textSize = 12,
				props = { Position = UDim2.fromScale(0.45, 0.08), Size = UDim2.fromScale(0.28, 0.84), Parent = row },
				onClick = function()
					levelUp(gadgetType, "Crumbs")
				end,
			})
			b.setEnabled(crumbs >= costCrumbs)
		end
		if costParts then
			local b = UiTheme.Button({
				style = "sky",
				text = ("%d Parts"):format(costParts),
				textSize = 12,
				props = { Position = UDim2.fromScale(0.75, 0.08), Size = UDim2.fromScale(0.24, 0.84), Parent = row },
				onClick = function()
					levelUp(gadgetType, "Parts")
				end,
			})
			b.setEnabled(parts >= costParts)
		end
	end
end

------------------------------------------------------------------ spin
local function describe(data: { [string]: any }): string
	local name = tostring(data.name or "?")
	local rarity = tostring(data.rarity or "Common")
	if data.duplicate == true then
		if num(data.parts, 0) > 0 then
			return ("%s %s again: +%d Gizmo Parts"):format(rarity, name, num(data.parts, 0))
		end
		return ("%s %s again: +%d Crumbs"):format(rarity, name, num(data.crumbs, 0))
	end
	if data.kind == "Species" then
		return ("NEW %s critter: %s! Pick it in the Wardrobe."):format(rarity, name)
	end
	if data.gaveItem == true then
		return ("NEW %s gadget: %s! It's in your backpack."):format(rarity, name)
	end
	return ("NEW %s gadget: %s! Unlocked in the shop."):format(rarity, name)
end

local function doSpin(gumdrops: boolean?)
	if spinning or not currentMachine then
		return
	end
	spinning = true
	resultLabel.Text = ""
	refreshStatus()
	local ok, res = Net.invoke("RequestSpin", { machine = currentMachine, gumdrops = gumdrops == true })
	if not (ok and type(res) == "table" and res.ok == true and type(res.data) == "table") then
		spinning = false
		refreshStatus()
		if ok and type(res) == "table" and type(res.err) == "string" then
			ToastController.showCode(res.err)
		end
		return
	end
	local data = res.data :: { [string]: any }
	lastTickets = num(data.tickets, 0)
	runReel(tostring(data.id), function()
		local text = describe(data)
		resultLabel.Text = text
		resultLabel.TextColor3 = (C :: any)["Rarity" .. tostring(data.rarity)] or C.Cream
		if not isOpen then
			ToastController.show(text, C.Gold)
		end
		UiTheme.click()
		-- the server reel lock ends at SpinTime; re-enable just after
		task.delay(math.max(Spins.SpinTime - REEL_TIME, 0.1), function()
			spinning = false
			refreshStatus()
			rebuildWorkshop()
		end)
	end)
end

------------------------------------------------------------------ open / close
function SpinController.close()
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
end

-- Main.client sets this to close the other modals first.
SpinController.beforeOpen = nil :: (() -> ())?

function SpinController.open(machine: Instance)
	currentMachine = machine
	if isOpen then
		return
	end
	local hook = SpinController.beforeOpen
	if hook then
		hook()
	end
	isOpen = true
	if not spinning then
		buildStrip(nil)
		strip.Position = UDim2.fromScale(stripXFor(3), 0)
		resultLabel.Text = ""
	end
	refreshStatus()
	rebuildWorkshop()
	UiTheme.modalOpen(gui, dim, bounce)
	closeMenu = InputController.pushMenu({
		back = SpinController.close,
		confirm = function()
			doSpin(false)
		end,
	})
	if UserInputService.GamepadEnabled then
		GuiService.SelectedObject = spinButton.button
	end
end

function SpinController.isOpen(): boolean
	return isOpen
end

------------------------------------------------------------------ machines (local prompt visibility)
local function machineOf(prompt: ProximityPrompt): Instance?
	local node: Instance? = prompt.Parent
	while node and node ~= workspace do
		if CollectionService:HasTag(node, TAG) then
			return node
		end
		node = node.Parent
	end
	return nil
end

-- A den machine is its owner's: hide the prompt locally on other players' dens (the server refuses anyway).
local function syncPrompt(machine: Instance)
	local prompt = machine:FindFirstChild("SpinPrompt", true)
	if prompt and prompt:IsA("ProximityPrompt") then
		local plot = machine:GetAttribute("PlotIndex")
		local mine = player:GetAttribute("DenPlotIndex")
		prompt.Enabled = type(plot) ~= "number" or plot <= 0 or plot == mine
	end
end

local function watchMachine(machine: Instance)
	syncPrompt(machine)
	machine.DescendantAdded:Connect(function(d: Instance)
		if d:IsA("ProximityPrompt") and d.Name == "SpinPrompt" then
			syncPrompt(machine)
		end
	end)
	machine:GetAttributeChangedSignal("PlotIndex"):Connect(function()
		syncPrompt(machine)
	end)
end

------------------------------------------------------------------ init
function SpinController.init()
	gui = UiTheme.screenGui("Spin", 34)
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
	dim.Activated:Connect(SpinController.close)

	local window: Frame = create("Frame", {
		Name = "Window",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.53),
		Size = UDim2.fromScale(1.45, 0.82),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Active = true,
		Parent = gui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 1.7, Parent = window })
	create("UISizeConstraint", { MaxSize = Vector2.new(980, 580), Parent = window })
	bounce = create("UIScale", { Name = "Bounce", Scale = 1, Parent = window })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = window })
	UiTheme.Header("SPIN MACHINE", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.01),
		Size = UDim2.fromScale(0.46, 0.14),
		ZIndex = 5,
		Parent = window,
	}, 24)
	local close = UiTheme.CloseButton({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.975, 0.04),
		Size = UDim2.fromScale(0.15, 0.15),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = 6,
		Parent = window,
	}, SpinController.close)
	UiTheme.minTouch(close)
	InputController.bindMenuButton("Back", close :: any)

	-- Left: reel + status + spin
	local reelWell = UiTheme.Inset({
		Name = "ReelWell",
		Position = UDim2.fromScale(0.04, 0.12),
		Size = UDim2.fromScale(0.56, 0.3),
		Parent = window,
	})
	local clip: Frame = create("Frame", {
		Name = "Clip",
		BackgroundTransparency = 1,
		ClipsDescendants = true,
		Position = UDim2.fromScale(0.03, 0.06),
		Size = UDim2.fromScale(0.94, 0.88),
		ZIndex = 2,
		Parent = reelWell,
	})
	strip = create("Frame", {
		Name = "Strip",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(REEL_TILES / VISIBLE, 1),
		ZIndex = 2,
		Parent = clip,
	})
	local marker: Frame = create("Frame", {
		Name = "Marker",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1 / VISIBLE + 0.01, 1.02),
		BackgroundTransparency = 1,
		ZIndex = 4,
		Parent = clip,
	})
	UiTheme.stroke(marker, 2, C.Gold)

	statusLabel = UiTheme.text({
		Name = "Status",
		Position = UDim2.fromScale(0.04, 0.44),
		Size = UDim2.fromScale(0.56, 0.08),
		Text = "",
		Parent = window,
	}, { size = 18, font = UiTheme.HeaderFont, color = C.Gold, stroke = 1 })
	progressBar = UiTheme.ProgressBar("gold", {
		Position = UDim2.fromScale(0.08, 0.53),
		Size = UDim2.fromScale(0.48, 0.06),
		Parent = window,
	})
	progressLabel = UiTheme.text({
		Name = "ProgressLabel",
		Position = UDim2.fromScale(0.04, 0.6),
		Size = UDim2.fromScale(0.56, 0.06),
		Text = "",
		Parent = window,
	}, { size = 12, color = C.Cream })
	local odds = Spins.odds()
	local parts: { string } = {}
	for _, r in Spins.RarityOrder do
		if (odds[r] or 0) > 0 then
			table.insert(parts, ("%s %d%%"):format(r, math.floor(odds[r] * 100 + 0.5)))
		end
	end
	UiTheme.text({
		Name = "Odds",
		Position = UDim2.fromScale(0.04, 0.67),
		Size = UDim2.fromScale(0.56, 0.06),
		Text = "Odds: " .. table.concat(parts, "  ") .. ("   (Epic+ at least every %d spins)"):format(Spins.Pity.EpicPlus),
		Parent = window,
	}, { size = 11, color = C.CreamLip })
	spinButton = UiTheme.Button({
		style = "gold_l",
		text = "SPIN",
		textSize = 22,
		props = {
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(0.18, 0.75),
			Size = UDim2.fromScale(0.26, 0.13),
			Parent = window,
		},
		onClick = function()
			doSpin(false)
		end,
	})
	if Spins.Gumdrops.Enabled then
		-- same roll, odds and pity as every spin; price + daily cap from Config/Spins
		gumButton = UiTheme.Button({
			style = "gold_l",
			text = "GUMDROPS",
			textSize = 16,
			props = {
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.fromScale(0.46, 0.75),
				Size = UDim2.fromScale(0.26, 0.13),
				Parent = window,
			},
			onClick = function()
				doSpin(true)
			end,
		})
	end
	resultLabel = UiTheme.text({
		Name = "Result",
		Position = UDim2.fromScale(0.04, 0.89),
		Size = UDim2.fromScale(0.56, 0.08),
		Text = "",
		Parent = window,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })

	-- Right: gadget workshop (level-ups)
	local shop = UiTheme.Inset({
		Name = "Workshop",
		Position = UDim2.fromScale(0.63, 0.12),
		Size = UDim2.fromScale(0.34, 0.84),
		Parent = window,
	})
	UiTheme.text({
		Name = "Title",
		Position = UDim2.fromScale(0.05, 0.02),
		Size = UDim2.fromScale(0.9, 0.09),
		Text = "GADGET WORKSHOP",
		ZIndex = 2,
		Parent = shop,
	}, { size = 15, font = UiTheme.HeaderFont, color = C.Gold, stroke = 1 })
	list = create("ScrollingFrame", {
		Name = "List",
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromScale(0.04, 0.12),
		Size = UDim2.fromScale(0.92, 0.85),
		CanvasSize = UDim2.new(),
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y,
		ScrollBarThickness = 6,
		ScrollBarImageColor3 = C.WoodLight,
		ZIndex = 2,
		Parent = shop,
	})
	create("UIListLayout", { SortOrder = Enum.SortOrder.LayoutOrder, Padding = UDim.new(0, 4), Parent = list })

	-- Prompt -> open (own den machine or a shared one).
	ProximityPromptService.PromptTriggered:Connect(function(prompt: ProximityPrompt, who: Player)
		if who ~= player or prompt:GetAttribute("SpinMachine") ~= true then
			return
		end
		local machine = machineOf(prompt)
		if machine then
			SpinController.open(machine)
		end
	end)
	for _, m in CollectionService:GetTagged(TAG) do
		watchMachine(m)
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(watchMachine)
	player:GetAttributeChangedSignal("DenPlotIndex"):Connect(function()
		for _, m in CollectionService:GetTagged(TAG) do
			syncPrompt(m)
		end
	end)

	-- Ticket toast + live refresh.
	DataController.onChanged(function(path, _value)
		if DataController.touches(path, { "permanent", "spin" }) then
			local t = num(spinState().tickets, 0)
			if lastTickets ~= nil and t > lastTickets then
				ToastController.show(("+%d Spin ticket%s! Spin it at your den."):format(t - lastTickets,
					if t - lastTickets == 1 then "" else "s"), C.Gold)
			end
			lastTickets = t
		end
		if isOpen and not spinning then
			refreshStatus()
			if DataController.touches(path, { "season" }) or DataController.touches(path, { "permanent", "spin" }) then
				rebuildWorkshop()
			end
		end
	end)
	local t0 = spinState().tickets
	lastTickets = if type(t0) == "number" then t0 else nil
end

return SpinController
