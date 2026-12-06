--!strict
-- BotController (CONTRACTS v2 §8d): remote-free visuals for AI players.
--  * Overhead tag on every bot model in workspace.RuntimeNpcs: name + "BOT" pill, team-colored; "!" bubble while
--    the model's AlertUntil (server time) is in the future (townsfolk witness).
--  * No Players/Bots board (owner 2026-12-06: removed); the overhead "BOT" label is how bots are identified.
-- Combat/VFX feedback for bots reuses NotifyHit / NotifyEffect / NotifyKO (negative userIds; VfxController maps
-- them to bot models).
local RunService = game:GetService("RunService")

local UiTheme = require(script.Parent.UiTheme)

local BotController = {}

-- PARKED (owner via coordinator, 2026-12-06): bots blend in as real players, so no overhead BOT tag, name or "!"
-- bubble. The tag code below is kept for a later "show bots" setting; set true to bring it back.
-- Bots stay server NPCs: not in Players / the player list, no chat, not in player counts or leaderboards.
local SHOW_BOT_TAG = false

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
	pill.BackgroundColor3 = UiTheme.Colors.WoodDark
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

function BotController.init()
	if not SHOW_BOT_TAG then
		return
	end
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
	end)
end

return BotController
