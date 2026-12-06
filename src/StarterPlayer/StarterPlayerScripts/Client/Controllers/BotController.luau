--!strict
-- BotController (CONTRACTS v2 §8d): remote-free visuals for AI players.
--  * Overhead tag on every bot model in workspace.RuntimeNpcs: name + "BOT" pill, team-colored; "!" bubble while
--    the model's AlertUntil (server time) is in the future (townsfolk witness).
--  * Board (ScreenGui "Board", DisplayOrder 6, right side, collapsed by default): real players + bots sorted by
--    Crumbs, team dot, Heat, "BOT" tag. Reads Player attributes and ReplicatedStorage.Bots.<Name> attributes.
-- Combat/VFX feedback for bots reuses NotifyHit / NotifyEffect / NotifyKO (negative userIds; VfxController maps
-- them to bot models).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local UiTheme = require(script.Parent.UiTheme)

local BotController = {}

local player = Players.LocalPlayer
local TEAM_COLORS: { [string]: Color3 } = {
	Civilian = Color3.fromRGB(200, 200, 210),
	Bandit = UiTheme.Colors.RobberOrange,
	Ranger = UiTheme.Colors.CatcherBlue,
}
local tags: { [Model]: { gui: BillboardGui, name: TextLabel, alert: TextLabel } } = {}

local function stroke(parent: GuiObject, thickness: number)
	local s = Instance.new("UIStroke")
	s.Color = UiTheme.Colors.Stroke
	s.Thickness = thickness
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual
	s.Parent = parent
end

local function label(parent: Instance, name: string, text: string, size: number, font: Font): TextLabel
	local l = Instance.new("TextLabel")
	l.Name = name
	l.BackgroundTransparency = 1
	l.Text = text
	l.TextSize = size
	l.FontFace = font
	l.TextColor3 = UiTheme.Colors.Text
	l.Parent = parent
	return l
end

------------------------------------------------------------------ overhead tags
local function addTag(model: Model)
	if tags[model] or model:GetAttribute("IsBot") ~= true then
		return
	end
	local head = model:WaitForChild("Head", 5)
	if not head or not head:IsA("BasePart") then
		return
	end
	local gui = Instance.new("BillboardGui")
	gui.Name = "BotTag"
	gui.Size = UDim2.fromOffset(160, 44)
	gui.StudsOffset = Vector3.new(0, 2.6, 0)
	gui.MaxDistance = 90
	gui.AlwaysOnTop = false
	gui.Adornee = head
	local row = Instance.new("Frame")
	row.BackgroundTransparency = 1
	row.Size = UDim2.new(1, 0, 0, 20)
	row.Position = UDim2.new(0, 0, 1, -20)
	row.Parent = gui
	local list = Instance.new("UIListLayout")
	list.FillDirection = Enum.FillDirection.Horizontal
	list.HorizontalAlignment = Enum.HorizontalAlignment.Center
	list.VerticalAlignment = Enum.VerticalAlignment.Center
	list.Padding = UDim.new(0, 4)
	list.Parent = row
	local name = label(row, "Name", tostring(model:GetAttribute("BotName") or model.Name), 15, UiTheme.BodyFont)
	name.AutomaticSize = Enum.AutomaticSize.X
	name.Size = UDim2.fromOffset(0, 20)
	stroke(name, 2)
	local pill = label(row, "Bot", "BOT", 11, UiTheme.BodyFont)
	pill.BackgroundTransparency = 0
	pill.BackgroundColor3 = UiTheme.Colors.Panel
	pill.Size = UDim2.fromOffset(30, 15)
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.4, 0)
	corner.Parent = pill
	stroke(pill, 1.5)
	local alert = label(gui, "Alert", "!", 28, UiTheme.HeaderFont)
	alert.Size = UDim2.new(1, 0, 0, 24)
	alert.TextColor3 = UiTheme.Colors.Gold
	alert.Visible = false
	stroke(alert, 3)
	gui.Parent = model
	tags[model] = { gui = gui, name = name, alert = alert }
	model.Destroying:Connect(function()
		tags[model] = nil
	end)
end

local function refreshTags()
	local t = workspace:GetServerTimeNow()
	for model, tag in tags do
		if not model.Parent then
			tags[model] = nil
			continue
		end
		local team = tostring(model:GetAttribute("Team") or "Civilian")
		tag.name.TextColor3 = TEAM_COLORS[team] or UiTheme.Colors.Text
		local alertUntil = tonumber(model:GetAttribute("AlertUntil")) or 0
		tag.alert.Visible = alertUntil > t
	end
end

------------------------------------------------------------------ board
type Row = { name: string, bot: boolean, team: string, crumbs: number, heat: number, me: boolean }

local board: Frame
local rowsFrame: Frame
local header: TextButton
local expanded = false

local function buildBoard()
	local gui = Instance.new("ScreenGui")
	gui.Name = "Board"
	gui.DisplayOrder = 6
	gui.ResetOnSpawn = false
	gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
	board = Instance.new("Frame")
	board.Name = "Panel"
	board.AnchorPoint = Vector2.new(1, 0)
	board.Position = UDim2.new(1, -8, 0.3, 0)
	board.Size = UDim2.fromOffset(210, 30)
	board.AutomaticSize = Enum.AutomaticSize.Y
	board.BackgroundColor3 = UiTheme.Colors.PanelDark
	board.BackgroundTransparency = 0.15
	board.Parent = gui
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 10)
	corner.Parent = board
	stroke(board, 2)
	local layout = Instance.new("UIListLayout")
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = board
	header = Instance.new("TextButton")
	header.Name = "Header"
	header.Size = UDim2.new(1, 0, 0, 30)
	header.BackgroundTransparency = 1
	header.FontFace = UiTheme.HeaderFont
	header.TextSize = 16
	header.TextColor3 = UiTheme.Colors.Text
	header.Text = "Players"
	header.LayoutOrder = 0
	header.Parent = board
	header.Activated:Connect(function()
		expanded = not expanded
		rowsFrame.Visible = expanded
	end)
	rowsFrame = Instance.new("Frame")
	rowsFrame.Name = "Rows"
	rowsFrame.BackgroundTransparency = 1
	rowsFrame.Size = UDim2.new(1, 0, 0, 0)
	rowsFrame.AutomaticSize = Enum.AutomaticSize.Y
	rowsFrame.LayoutOrder = 1
	rowsFrame.Visible = expanded
	rowsFrame.Parent = board
	local rl = Instance.new("UIListLayout")
	rl.SortOrder = Enum.SortOrder.LayoutOrder
	rl.Parent = rowsFrame
	local pad = Instance.new("UIPadding")
	pad.PaddingBottom = UDim.new(0, 6)
	pad.PaddingLeft = UDim.new(0, 8)
	pad.PaddingRight = UDim.new(0, 8)
	pad.Parent = rowsFrame
	gui.Parent = player:WaitForChild("PlayerGui")
end

local function collect(): { Row }
	local rows: { Row } = {}
	for _, plr in Players:GetPlayers() do
		table.insert(rows, {
			name = plr.DisplayName, bot = false, team = tostring(plr:GetAttribute("Team") or "Civilian"),
			crumbs = tonumber(plr:GetAttribute("Crumbs")) or 0, heat = tonumber(plr:GetAttribute("Heat")) or 1,
			me = plr == player,
		})
	end
	local folder = ReplicatedStorage:FindFirstChild("Bots")
	if folder then
		for _, cfg in folder:GetChildren() do
			table.insert(rows, {
				name = tostring(cfg:GetAttribute("DisplayName") or cfg.Name), bot = true,
				team = tostring(cfg:GetAttribute("Team") or "Civilian"),
				crumbs = tonumber(cfg:GetAttribute("Crumbs")) or 0, heat = tonumber(cfg:GetAttribute("Heat")) or 1, me = false,
			})
		end
	end
	table.sort(rows, function(a: Row, b: Row): boolean
		if a.crumbs ~= b.crumbs then
			return a.crumbs > b.crumbs
		end
		return a.name < b.name
	end)
	return rows
end

local function rowFrame(i: number): Frame
	local existing = rowsFrame:FindFirstChild("Row_" .. i)
	if existing and existing:IsA("Frame") then
		return existing :: Frame
	end
	local f = Instance.new("Frame")
	f.Name = "Row_" .. i
	f.BackgroundTransparency = 1
	f.Size = UDim2.new(1, 0, 0, 20)
	f.LayoutOrder = i
	local dot = Instance.new("Frame")
	dot.Name = "Dot"
	dot.Size = UDim2.fromOffset(8, 8)
	dot.Position = UDim2.new(0, 0, 0.5, -4)
	dot.Parent = f
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(1, 0)
	c.Parent = dot
	local n = label(f, "Name", "", 13, UiTheme.BodyFont)
	n.TextXAlignment = Enum.TextXAlignment.Left
	n.Position = UDim2.fromOffset(12, 0)
	n.Size = UDim2.new(1, -86, 1, 0)
	n.TextTruncate = Enum.TextTruncate.AtEnd
	local tag = label(f, "Bot", "BOT", 10, UiTheme.BodyFont)
	tag.BackgroundTransparency = 0
	tag.BackgroundColor3 = UiTheme.Colors.Panel
	tag.AnchorPoint = Vector2.new(1, 0.5)
	tag.Position = UDim2.new(1, -46, 0.5, 0)
	tag.Size = UDim2.fromOffset(26, 13)
	local tc = Instance.new("UICorner")
	tc.CornerRadius = UDim.new(0.4, 0)
	tc.Parent = tag
	local crumbs = label(f, "Crumbs", "", 13, UiTheme.BodyFont)
	crumbs.TextXAlignment = Enum.TextXAlignment.Right
	crumbs.AnchorPoint = Vector2.new(1, 0)
	crumbs.Position = UDim2.new(1, 0, 0, 0)
	crumbs.Size = UDim2.new(0, 44, 1, 0)
	crumbs.TextColor3 = UiTheme.Colors.Crumb
	f.Parent = rowsFrame
	return f
end

local function refreshBoard()
	local rows = collect()
	local bots = 0
	for _, r in rows do
		if r.bot then
			bots += 1
		end
	end
	header.Text = string.format("Players %d  ·  Bots %d  %s", #rows - bots, bots, if expanded then "▾" else "▸")
	if not expanded then
		return
	end
	for i, r in rows do
		local f = rowFrame(i)
		f.Visible = true
		local dot = f:FindFirstChild("Dot") :: Frame
		dot.BackgroundColor3 = TEAM_COLORS[r.team] or UiTheme.Colors.Text
		local n = f:FindFirstChild("Name") :: TextLabel
		n.Text = r.name .. (if r.team == "Bandit" and r.heat > 1 then "  H" .. r.heat else "")
		n.TextColor3 = if r.me then UiTheme.Colors.Gold else UiTheme.Colors.Text
		local botTag = f:FindFirstChild("Bot") :: TextLabel
		botTag.Visible = r.bot
		local c = f:FindFirstChild("Crumbs") :: TextLabel
		c.Text = if r.crumbs >= 10000 then string.format("%.1fk", r.crumbs / 1000) else tostring(math.floor(r.crumbs))
	end
	for _, child in rowsFrame:GetChildren() do
		if child:IsA("Frame") then
			local idx = tonumber(string.match(child.Name, "%d+")) or 0
			if idx > #rows then
				child.Visible = false
			end
		end
	end
end

function BotController.init()
	buildBoard()
	local function watch(folder: Instance)
		for _, m in folder:GetChildren() do
			if m:IsA("Model") then
				task.spawn(addTag, m)
			end
		end
		folder.ChildAdded:Connect(function(m: Instance)
			if m:IsA("Model") then
				task.spawn(addTag, m)
			end
		end)
	end
	task.spawn(function()
		local folder = workspace:WaitForChild("RuntimeNpcs", math.huge)
		if folder then
			watch(folder)
		end
	end)
	local acc = 0
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc < 0.5 then
			return
		end
		acc = 0
		refreshTags()
		refreshBoard()
	end)
end

return BotController
