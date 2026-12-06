--!strict
-- DenCompassController: The Hollow den markers (owner 2026-12-06: dens are spread over the whole desert).
--   * own den: round wood pip + flat "home" glyph + distance, always shown
--   * other dens: "den" glyph pips, only for dens this player discovered this session (player attribute
--     DiscoveredDens, written by DenService when within ~60 studs)
-- On screen the pip floats over the den door; off screen it clamps to the screen edge with an arrow (flat "back"
-- glyph rotated toward the den). Positions come from ReplicatedStorage.ServerState attributes DenPos_<PlotIndex>
-- (far plots are streamed out on the client). Bakery Wood sprites only (no gradients, no TextScaled).
--
-- PlayerGui.DenCompass (ScreenGui, DisplayOrder 6, Enabled only in The Hollow)
--   Pip_<index> (Frame) -> Bg (round_button_wood_normal), Glyph, Arrow (glyph back), Dist (TextLabel)
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UiTheme = require(script.Parent.UiTheme)

local DenCompassController = {}

local PIP = 46            -- px at the reference scale
local EDGE = 64           -- px from the screen edge when clamped
local HIDE_NEAR = 28      -- studs: no pip when standing at the den
local player = Players.LocalPlayer

type Pip = { frame: Frame, arrow: ImageLabel, dist: TextLabel }

local gui: ScreenGui
local pips: { [number]: Pip } = {}

local function makePip(index: number, own: boolean): Pip
	local frame = Instance.new("Frame")
	frame.Name = "Pip_" .. index
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.BackgroundTransparency = 1
	frame.Size = UDim2.fromOffset(PIP, PIP)
	frame.ZIndex = if own then 3 else 2
	UiTheme.image("round_button_wood_normal", { Name = "Bg", Size = UDim2.fromScale(1, 1), Parent = frame })
	UiTheme.glyphImage(if own then "home" else "den", {
		AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.46), Size = UDim2.fromScale(0.56, 0.56),
		ZIndex = 2, Parent = frame,
	})
	local arrow = UiTheme.glyphImage("back", {
		Name = "Arrow", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromScale(0.5, 0.5), Visible = false,
		ZIndex = 2, Parent = frame,
	})
	local dist = UiTheme.text({
		Name = "Dist", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 1),
		Size = UDim2.fromOffset(80, 18), Text = "", Parent = frame,
	}, { size = 14, color = UiTheme.Colors.Cream, stroke = 1 })
	frame.Parent = gui
	return { frame = frame, arrow = arrow, dist = dist }
end

local function wanted(): { [number]: boolean }
	local out: { [number]: boolean } = {}
	local own = player:GetAttribute("DenPlotIndex")
	if type(own) == "number" and own > 0 then
		out[own] = true
	end
	local list = player:GetAttribute("DiscoveredDens")
	if type(list) == "string" then
		for s in string.gmatch(list, "%d+") do
			out[tonumber(s) :: number] = true
		end
	end
	return out
end

local function update()
	local state = ReplicatedStorage:FindFirstChild("ServerState")
	local hollow = state ~= nil and state:GetAttribute("PlaceKind") == "Hollow"
	gui.Enabled = hollow
	if not hollow or not state then
		return
	end
	local cam = workspace.CurrentCamera
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not cam or not root then
		return
	end
	local own = player:GetAttribute("DenPlotIndex")
	local want = wanted()
	for index, pip in pips do
		if not want[index] then
			pip.frame:Destroy()
			pips[index] = nil
		end
	end
	local view = cam.ViewportSize
	local centre = view / 2
	for index in want do
		local pos = state:GetAttribute("DenPos_" .. index)
		if typeof(pos) ~= "Vector3" then
			continue
		end
		local pip = pips[index]
		if not pip then
			pip = makePip(index, index == own)
			pips[index] = pip
		end
		local d = (pos - root.Position) * Vector3.new(1, 0, 1)
		local studs = d.Magnitude
		if studs < HIDE_NEAR then
			pip.frame.Visible = false
			continue
		end
		pip.frame.Visible = true
		pip.dist.Text = string.format("%d", math.floor(studs + 0.5))
		local sp, onScreen = cam:WorldToViewportPoint(pos + Vector3.new(0, 14, 0))
		local p2 = Vector2.new(sp.X, sp.Y)
		local inside = onScreen and p2.X > EDGE and p2.X < view.X - EDGE and p2.Y > EDGE and p2.Y < view.Y - EDGE
		if inside then
			pip.frame.Position = UDim2.fromOffset(p2.X, p2.Y)
			pip.arrow.Visible = false
		else
			-- direction on screen: from the camera's flat forward/right basis (works behind the camera too)
			local look = cam.CFrame.LookVector * Vector3.new(1, 0, 1)
			local right = cam.CFrame.RightVector * Vector3.new(1, 0, 1)
			local dir = Vector2.new(d:Dot(right.Unit), -d:Dot(look.Unit))
			if dir.Magnitude < 1e-3 then
				dir = Vector2.new(0, -1)
			end
			dir = dir.Unit
			local half = centre - Vector2.new(EDGE, EDGE)
			local s = math.min(half.X / math.max(math.abs(dir.X), 1e-3), half.Y / math.max(math.abs(dir.Y), 1e-3))
			local at = centre + dir * s
			pip.frame.Position = UDim2.fromOffset(at.X, at.Y)
			pip.arrow.Visible = true
			pip.arrow.Position = UDim2.fromScale(0.5 + dir.X * 0.78, 0.5 + dir.Y * 0.78)
			-- "back" glyph points left (-X); rotate it to point along dir
			pip.arrow.Rotation = math.deg(math.atan2(dir.Y, dir.X)) + 180
		end
	end
end

function DenCompassController.init()
	gui = Instance.new("ScreenGui")
	gui.Name = "DenCompass"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 6
	gui.Enabled = false
	pcall(function()
		gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
	end)
	gui.Parent = player:WaitForChild("PlayerGui")
	local acc = 0
	RunService.RenderStepped:Connect(function(dt: number)
		acc += dt
		if acc < 1 / 30 then
			return
		end
		acc = 0
		update()
	end)
end

return DenCompassController
