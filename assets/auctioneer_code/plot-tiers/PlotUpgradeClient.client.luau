--!strict
-- PlotUpgradeClient (LocalScript, StarterPlayerScripts): the plot upgrade moment (Mustafa OK 2026-12-20).
-- Scaffolding rises around the house with dust, the owner's camera swings round the plot, then the new tier
-- appears with a confetti burst and a banner. Everything here is local and cleaned up afterwards.
-- Also hides other people's "Upgrade Plot" prompts, so you only see your own.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local player = Players.LocalPlayer
local PlotTiers = require(ReplicatedStorage:WaitForChild("PlotTiers"))
local remotes = ReplicatedStorage:WaitForChild("PlotRemotes")
local plotsFolder = workspace:WaitForChild("Map"):WaitForChild("Plots")

local POLE = Color3.fromRGB(232, 178, 58)
local PLANK = Color3.fromRGB(176, 122, 74)
local CONFETTI = ColorSequence.new({
	ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 120, 120)),
	ColorSequenceKeypoint.new(0.25, Color3.fromRGB(255, 214, 92)),
	ColorSequenceKeypoint.new(0.5, Color3.fromRGB(127, 214, 194)),
	ColorSequenceKeypoint.new(0.75, Color3.fromRGB(120, 160, 255)),
	ColorSequenceKeypoint.new(1, Color3.fromRGB(214, 130, 255)),
})

local active: { [Model]: Model } = {}

-- ---------------------------------------------------------------- own prompt only
local function guardPrompt(plot: Instance, prompt: ProximityPrompt)
	local function apply()
		if plot:GetAttribute("OwnerUserId") ~= player.UserId and prompt.Enabled then
			prompt.Enabled = false
		end
	end
	prompt:GetPropertyChangedSignal("Enabled"):Connect(apply)
	plot:GetAttributeChangedSignal("OwnerUserId"):Connect(apply)
	apply()
end
for _, plot in plotsFolder:GetChildren() do
	plot.DescendantAdded:Connect(function(d)
		if d:IsA("ProximityPrompt") and d.Name == "UpgradePrompt" then
			guardPrompt(plot, d)
		end
	end)
	for _, d in plot:GetDescendants() do
		if d:IsA("ProximityPrompt") and d.Name == "UpgradePrompt" then
			guardPrompt(plot, d)
		end
	end
end

-- ---------------------------------------------------------------- helpers
local function newPart(parent: Instance, size: Vector3, cf: CFrame, color: Color3): Part
	local p = Instance.new("Part")
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
	p.Material = Enum.Material.SmoothPlastic
	p.Size, p.CFrame, p.Color = size, cf, color
	p.Parent = parent
	return p
end

local function houseBox(plot: Model): (CFrame, Vector3)
	local contents = plot:FindFirstChild("Contents")
	local house = contents and contents:FindFirstChild("House")
	if house and house:IsA("Model") then
		return house:GetBoundingBox()
	end
	return plot:GetBoundingBox()
end

local function banner(title: string, sub: string, good: boolean)
	local gui = Instance.new("ScreenGui")
	gui.Name = "PlotUpgradeBanner"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0.5, 0)
	frame.Position = UDim2.fromScale(0.5, -0.2)
	frame.Size = UDim2.fromScale(0.42, 0.13)
	frame.BackgroundColor3 = if good then Color3.fromRGB(62, 76, 122) else Color3.fromRGB(150, 64, 64)
	frame.Parent = gui
	Instance.new("UICorner", frame).CornerRadius = UDim.new(0.2, 0)
	local stroke = Instance.new("UIStroke", frame)
	stroke.Thickness, stroke.Color = 3, Color3.fromRGB(255, 214, 92)
	local function label(text: string, y: number, h: number, bold: boolean)
		local l = Instance.new("TextLabel")
		l.BackgroundTransparency = 1
		l.Position, l.Size = UDim2.fromScale(0.05, y), UDim2.fromScale(0.9, h)
		l.Font = if bold then Enum.Font.FredokaOne else Enum.Font.GothamMedium
		l.TextScaled, l.TextColor3, l.Text = true, Color3.new(1, 1, 1), text
		l.Parent = frame
	end
	label(title, 0.08, 0.5, true)
	label(sub, 0.6, 0.3, false)
	gui.Parent = player:WaitForChild("PlayerGui")
	local info = TweenInfo.new(0.45, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	TweenService:Create(frame, info, { Position = UDim2.fromScale(0.5, 0.06) }):Play()
	task.delay(if good then 4 else 2.5, function()
		local t = TweenService:Create(frame, TweenInfo.new(0.35), { Position = UDim2.fromScale(0.5, -0.2) })
		t:Play()
		t.Completed:Wait()
		gui:Destroy()
	end)
end

-- ---------------------------------------------------------------- scaffolding
local function raiseScaffold(plot: Model, seconds: number)
	local box, size = houseBox(plot)
	local rig = Instance.new("Model")
	rig.Name = "UpgradeScaffold"
	rig.Parent = workspace
	active[plot] = rig
	local ground = box.Position.Y - size.Y / 2
	local height = size.Y + 3
	local hx, hz = size.X / 2 + 2, size.Z / 2 + 2
	local rise = TweenInfo.new(seconds * 0.55, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	local c = { Vector3.new(-hx, 0, -hz), Vector3.new(hx, 0, -hz), Vector3.new(hx, 0, hz), Vector3.new(-hx, 0, hz) }
	local posts = {}
	for i = 1, 4 do
		local a, b = c[i], c[i % 4 + 1]
		local n = math.max(1, math.floor((b - a).Magnitude / 8))
		for k = 0, n - 1 do
			table.insert(posts, a:Lerp(b, k / n))
		end
	end
	-- poles every ~8 studs round the house, growing up from the ground
	for i, offset in posts do
		local w = (box * CFrame.new(offset)).Position
		local at = CFrame.new(w.X, ground, w.Z)
		local pole = newPart(rig, Vector3.new(0.5, 0.1, 0.5), at, POLE)
		task.delay(i * 0.03, function()
			TweenService:Create(pole, rise, { Size = Vector3.new(0.5, height, 0.5), CFrame = at * CFrame.new(0, height / 2, 0) }):Play()
		end)
	end
	-- plank decks at three levels, stretching out once the poles are up
	for level = 1, 3 do
		local y = ground + height * level / 3.4
		for side = 1, 4 do
			local a = (box * CFrame.new(c[side])).Position
			local b = (box * CFrame.new(c[side % 4 + 1])).Position
			local mid = (a + b) / 2
			local cf = CFrame.lookAt(Vector3.new(mid.X, y, mid.Z), Vector3.new(b.X, y, b.Z))
			local plank = newPart(rig, Vector3.new(1.6, 0.3, 0.1), cf, PLANK)
			local len = (Vector3.new(b.X, 0, b.Z) - Vector3.new(a.X, 0, a.Z)).Magnitude
			task.delay(seconds * 0.25 + level * 0.25, function()
				TweenService:Create(plank, TweenInfo.new(0.4), { Size = Vector3.new(1.6, 0.3, len) }):Play()
			end)
		end
	end
	-- dust puffs at the corners
	for _, corner in c do
		local w = (box * CFrame.new(corner)).Position
		local holder = newPart(rig, Vector3.new(1, 1, 1), CFrame.new(w.X, ground + 0.5, w.Z), POLE)
		holder.Transparency = 1
		local dust = Instance.new("ParticleEmitter")
		dust.Texture = "rbxasset://textures/particles/smoke_main.dds"
		dust.Color = ColorSequence.new(Color3.fromRGB(214, 200, 176))
		dust.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 2), NumberSequenceKeypoint.new(1, 7) })
		dust.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.4), NumberSequenceKeypoint.new(1, 1) })
		dust.Lifetime = NumberRange.new(1.2, 2)
		dust.Speed = NumberRange.new(3, 7)
		dust.SpreadAngle = Vector2.new(60, 60)
		dust.Rate = 14
		dust.Parent = holder
	end
	return rig
end

local function confetti(plot: Model)
	local box, size = houseBox(plot)
	local holder = newPart(workspace, Vector3.new(1, 1, 1), box * CFrame.new(0, size.Y / 2 + 4, 0), POLE)
	holder.Transparency = 1
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = CONFETTI
	e.Size = NumberSequence.new(0.9)
	e.Lifetime = NumberRange.new(2.5, 3.5)
	e.Speed = NumberRange.new(35, 60)
	e.SpreadAngle = Vector2.new(75, 75)
	e.Acceleration = Vector3.new(0, -35, 0)
	e.Drag = 1.2
	e.RotSpeed = NumberRange.new(-260, 260)
	e.Rate = 0
	e.Parent = holder
	e:Emit(220)
	task.delay(4, function()
		holder:Destroy()
	end)
end

-- ---------------------------------------------------------------- camera swing (owner only)
local function swingCamera(plot: Model, seconds: number)
	local camera = workspace.CurrentCamera
	local box, size = houseBox(plot)
	local centre = box.Position
	local radius = math.max(size.X, size.Z) * 0.95 + 20
	local oldType = camera.CameraType
	camera.CameraType = Enum.CameraType.Scriptable
	local start = os.clock()
	local street = (plot:GetPivot() * CFrame.new(0, 0, 60)).Position
	local a0 = math.atan2(street.X - centre.X, street.Z - centre.Z)
	local conn: RBXScriptConnection
	conn = RunService.RenderStepped:Connect(function()
		local t = math.clamp((os.clock() - start) / (seconds + 1.2), 0, 1)
		local a = a0 + math.rad(-50 + 100 * t)
		local pos = centre + Vector3.new(math.sin(a) * radius, size.Y * 0.9 + 10, math.cos(a) * radius)
		camera.CFrame = CFrame.lookAt(pos, centre)
		if t >= 1 then
			conn:Disconnect()
			camera.CameraType = oldType
		end
	end)
end

-- ---------------------------------------------------------------- remotes
local started = remotes:WaitForChild("UpgradeStarted") :: RemoteEvent
local finished = remotes:WaitForChild("UpgradeFinished") :: RemoteEvent
local denied = remotes:WaitForChild("UpgradeDenied") :: RemoteEvent

started.OnClientEvent:Connect(function(plot: Model, tier: number, seconds: number)
	if active[plot] then
		active[plot]:Destroy()
	end
	raiseScaffold(plot, seconds)
	if plot:GetAttribute("OwnerUserId") == player.UserId then
		swingCamera(plot, seconds)
		local def = PlotTiers.get(tier)
		banner("Building your " .. (if def then def.name else "upgrade") .. "...", "Hang tight!", true)
	end
end)

finished.OnClientEvent:Connect(function(plot: Model, tier: number)
	local rig = active[plot]
	active[plot] = nil
	if rig then
		for _, p in rig:GetDescendants() do
			if p:IsA("BasePart") then
				TweenService:Create(p, TweenInfo.new(0.5), { Transparency = 1 }):Play()
			elseif p:IsA("ParticleEmitter") then
				p.Enabled = false
			end
		end
		task.delay(0.6, function()
			rig:Destroy()
		end)
	end
	confetti(plot)
	if plot:GetAttribute("OwnerUserId") == player.UserId then
		local def = PlotTiers.get(tier)
		if def then
			banner(def.name .. " unlocked!", def.blurb, true)
		end
	end
end)

denied.OnClientEvent:Connect(function(message: string)
	banner("Not yet!", message, false)
end)
