--!strict
-- GlowController (client, cosmetic only; owner feedback #2 D14, Config/Glow, CONTRACTS §8o).
-- Night glow on a phone budget: lights tagged GlowLight are off in daylight; from dusk to dawn the nearest
-- Glow.MaxLights within Glow.Range of the camera are on at GlowBase * darkness (fading in near the range edge).
-- Parts tagged GlowSurface are Neon at night, their DayMaterial by day. Darkness = ClockTime ramp, raised by the
-- weather's workspace attribute EnvDim (0..1) * Glow.EnvDimWeight. A light's attribute GlowMin (0..1) is its floor (the
-- den spin machines glow a little in the Hollow's daylight too). Reads Lighting, never writes it.
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Glow = require(ReplicatedStorage.Shared.Config.Glow)

local GlowController = {}

type Entry = { light: Light, base: number, min: number, dist: number }

local lights: { [Light]: Entry } = {}
local surfaces: { [BasePart]: Enum.Material } = {}
local lit: { [Light]: boolean } = {}
local surfacesNight: boolean? = nil

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local function darkness(): number
	local t = Lighting.ClockTime
	local d
	if t >= Glow.NightFull or t <= Glow.DawnStart then
		d = 1
	elseif t >= Glow.DuskStart then
		d = smooth((t - Glow.DuskStart) / (Glow.NightFull - Glow.DuskStart))
	elseif t <= Glow.DayFull then
		d = 1 - smooth((t - Glow.DawnStart) / (Glow.DayFull - Glow.DawnStart))
	else
		d = 0
	end
	local dim = tonumber(Workspace:GetAttribute("EnvDim")) or 0
	return math.max(d, math.clamp(dim, 0, 1) * Glow.EnvDimWeight)
end

local function lightPos(l: Light): Vector3?
	-- templates (ReplicatedStorage kits) carry tagged lights too; only lights in the world count
	if not l:IsDescendantOf(Workspace) then
		return nil
	end
	local p = l.Parent
	if p and p:IsA("Attachment") then
		return p.WorldPosition
	elseif p and p:IsA("BasePart") then
		return p.Position
	end
	return nil
end

local function addLight(inst: Instance)
	if inst:IsA("Light") and not lights[inst] then
		local base = tonumber(inst:GetAttribute("GlowBase")) or inst.Brightness
		lights[inst] = { light = inst, base = base, min = math.clamp(tonumber(inst:GetAttribute("GlowMin")) or 0, 0, 1), dist = math.huge }
		inst.Enabled = false
	end
end

local function removeLight(inst: Instance)
	if inst:IsA("Light") then
		lights[inst] = nil
		lit[inst] = nil
	end
end

local function addSurface(inst: Instance)
	if inst:IsA("BasePart") then
		local m = inst:GetAttribute("DayMaterial")
		local day = Enum.Material.SmoothPlastic
		if typeof(m) == "string" then
			local ok, mat = pcall(function() return (Enum.Material :: any)[m] end)
			if ok and mat then day = mat end
		end
		surfaces[inst] = day
		if surfacesNight ~= nil then
			inst.Material = if surfacesNight then Enum.Material.Neon else day
		end
	end
end

local function tick()
	local dark = darkness()
	-- surfaces flip at half dark (one write each per flip)
	local night = dark >= 0.5
	if night ~= surfacesNight then
		surfacesNight = night
		for part, day in surfaces do
			part.Material = if night then Enum.Material.Neon else day
		end
	end

	local cam = Workspace.CurrentCamera
	if not cam then return end
	local camPos = cam.CFrame.Position
	local pool: { Entry } = {}
	for l, e in lights do
		local p = lightPos(l)
		if p then
			e.dist = (p - camPos).Magnitude
			if e.dist <= Glow.Range and math.max(dark, e.min) > 0.01 then
				table.insert(pool, e)
			end
		end
	end
	table.sort(pool, function(a, b) return a.dist < b.dist end)

	local want: { [Light]: number } = {}
	for i = 1, math.min(#pool, Glow.MaxLights) do
		local e = pool[i]
		local edge = math.clamp((Glow.Range - e.dist) / Glow.FadeBand, 0, 1)
		want[e.light] = e.base * math.max(dark, e.min) * edge
	end
	for l in lit do
		if not want[l] then
			l.Enabled = false
			lit[l] = nil
		end
	end
	for l, b in want do
		if math.abs(l.Brightness - b) > 0.02 then
			l.Brightness = b
		end
		if not lit[l] then
			l.Enabled = true
			lit[l] = true
		end
	end
end

function GlowController.init()
	if not Glow.Enabled then
		return
	end
	for _, l in CollectionService:GetTagged("GlowLight") do addLight(l) end
	CollectionService:GetInstanceAddedSignal("GlowLight"):Connect(addLight)
	CollectionService:GetInstanceRemovedSignal("GlowLight"):Connect(removeLight)
	for _, p in CollectionService:GetTagged("GlowSurface") do addSurface(p) end
	CollectionService:GetInstanceAddedSignal("GlowSurface"):Connect(addSurface)
	CollectionService:GetInstanceRemovedSignal("GlowSurface"):Connect(function(p)
		if p:IsA("BasePart") then surfaces[p] = nil end
	end)
	task.spawn(function()
		while true do
			tick()
			task.wait(Glow.CheckEvery)
		end
	end)
end

return GlowController
