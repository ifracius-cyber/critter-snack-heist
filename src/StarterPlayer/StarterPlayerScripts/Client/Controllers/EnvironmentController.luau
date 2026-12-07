--!strict
-- EnvironmentController (client, cosmetic; owner feedback #2 D15, Config/Weather, CONTRACTS §8p).
-- * Day/night: Lighting.ClockTime from workspace:GetServerTimeNow() (Weather.Day), shared by everyone, no remotes.
--   The place's authored Lighting is the day look; Weather.Day.Night is the night look; blended by the same
--   dusk/dawn ramps GlowController uses (Config/Glow), so lamps come on exactly as the sky darkens.
-- * Weather: follows workspace attributes Weather / WeatherSince (WeatherService). Blends over Weather.BlendSeconds:
--   GlobalWind (WindController sway follows it), Atmosphere density/haze/offset and Clouds relative to the place's
--   own look, overcast Dim (greyer ambient, lower brightness), and workspace attribute EnvDim (client-local; lamps
--   glow on dark rainy days).
-- * Camera particles in workspace.ClientWeather (client-local): Rain (streaks slanted by the wind, off under a roof
--   within Weather.RoofCheck studs) and Leaves (blown leaves on windy days; off with reduced motion).
-- * Studio hook: workspace attribute ClockOverride (hours) pins the clock.
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Weather = require(ReplicatedStorage.Shared.Config.Weather)
local Glow = require(ReplicatedStorage.Shared.Config.Glow)
local PlaceRole = require(ReplicatedStorage.Shared.PlaceRole)

local leavesHere = Weather.LeavesIn[if PlaceRole.kind == "Hollow" then "Hollow" else "City"] == true

local EnvironmentController = {}

type Look = {
	Brightness: number,
	Ambient: Color3,
	OutdoorAmbient: Color3,
	ExposureCompensation: number,
	EnvironmentDiffuseScale: number,
	EnvironmentSpecularScale: number,
}

local player = Players.LocalPlayer
local day: Look
local atmos: Atmosphere? = nil
local clouds: Clouds? = nil
local grade: ColorCorrectionEffect? = nil -- the place grade (not KoDesaturate); Dim lowers its Saturation
local baseSat = 0
local base = { density = 0.3, haze = 0, offset = 0, acolor = Color3.new(1, 1, 1), adecay = Color3.new(1, 1, 1), cover = 0.5, cdensity = 0.5, ccolor = Color3.new(1, 1, 1) }

local fromP: Weather.Preset = Weather.Presets.Clear
local toP: Weather.Preset = Weather.Presets.Clear
local since = 0
local current: Weather.Preset = Weather.Presets.Clear

local rainPart: BasePart? = nil
local rainFx: ParticleEmitter? = nil
local leafPart: BasePart? = nil
local leafFx: ParticleEmitter? = nil
local covered = false
local lastRoof = 0

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local function lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

local function clock(): number
	local o = Workspace:GetAttribute("ClockOverride")
	if type(o) == "number" then
		return o % 24
	end
	local d = Weather.Day
	local p = (Workspace:GetServerTimeNow() / d.CycleSeconds) % 1
	if p < d.DayShare then
		return 6 + 12 * (p / d.DayShare)
	end
	return (18 + 12 * ((p - d.DayShare) / (1 - d.DayShare))) % 24
end

-- same ramps as GlowController (Config/Glow): 0 day .. 1 night
local function nightness(t: number): number
	if t >= Glow.NightFull or t <= Glow.DawnStart then
		return 1
	elseif t >= Glow.DuskStart then
		return smooth((t - Glow.DuskStart) / (Glow.NightFull - Glow.DuskStart))
	elseif t <= Glow.DayFull then
		return 1 - smooth((t - Glow.DawnStart) / (Glow.DayFull - Glow.DawnStart))
	end
	return 0
end

local function blend(a: Weather.Preset, b: Weather.Preset, t: number): Weather.Preset
	return {
		Wind = a.Wind:Lerp(b.Wind, t),
		Dim = lerp(a.Dim, b.Dim, t),
		AtmosDensityMul = lerp(a.AtmosDensityMul, b.AtmosDensityMul, t),
		AtmosHazeAdd = lerp(a.AtmosHazeAdd, b.AtmosHazeAdd, t),
		AtmosOffsetAdd = lerp(a.AtmosOffsetAdd, b.AtmosOffsetAdd, t),
		CloudCoverAdd = lerp(a.CloudCoverAdd, b.CloudCoverAdd, t),
		CloudDensityAdd = lerp(a.CloudDensityAdd, b.CloudDensityAdd, t),
		Rain = lerp(a.Rain, b.Rain, t),
		Leaves = lerp(a.Leaves, b.Leaves, t),
	}
end

local function onWeather()
	local name = Workspace:GetAttribute("Weather")
	local p = if type(name) == "string" then Weather.Presets[name] else nil
	if not p or p == toP then
		return
	end
	fromP = current
	toP = p
	local s = Workspace:GetAttribute("WeatherSince")
	since = if type(s) == "number" then s else Workspace:GetServerTimeNow()
end

-- write only when it moved (Lighting writes can re-render)
local function setNum(inst: Instance, prop: string, v: number, eps: number)
	local cur = (inst :: any)[prop] :: number
	if math.abs(cur - v) > eps then
		(inst :: any)[prop] = v
	end
end

local function setCol(inst: Instance, prop: string, v: Color3)
	local cur = (inst :: any)[prop] :: Color3
	if math.abs(cur.R - v.R) + math.abs(cur.G - v.G) + math.abs(cur.B - v.B) > 0.004 then
		(inst :: any)[prop] = v
	end
end

local function makeEmitterPart(name: string, folder: Folder): (BasePart, ParticleEmitter)
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
	p.Transparency = 1
	p.Parent = folder
	local e = Instance.new("ParticleEmitter")
	e.Name = name
	e.Rate = 0
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.EmissionDirection = Enum.NormalId.Front
	e.Parent = p
	return p, e
end

local function buildParticles()
	local folder = Instance.new("Folder")
	folder.Name = "ClientWeather"
	folder.Parent = Workspace

	local rp, re = makeEmitterPart("Rain", folder)
	rp.Size = Vector3.new(Weather.RainBoxSize, Weather.RainBoxSize, 1)
	re.Texture = Weather.RainTexture
	re.Lifetime = NumberRange.new(0.6, 0.75) -- falls ~RainHeight + a camera height, then gone
	re.Speed = NumberRange.new(70, 80)
	re.Size = NumberSequence.new(1.8)
	re.Transparency = NumberSequence.new(0.35)
	re.Color = ColorSequence.new(Color3.fromRGB(205, 218, 236))
	re.LightEmission = 0.15
	re.LightInfluence = 0.6
	re.Orientation = Enum.ParticleOrientation.FacingCameraWorldUp -- texture is a vertical streak
	rainPart, rainFx = rp, re

	local lp, le = makeEmitterPart("Leaves", folder)
	lp.Size = Vector3.new(90, 30, 90)
	le.Texture = Weather.LeafTexture
	pcall(function()
		le.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid2x2
		le.FlipbookMode = Enum.ParticleFlipbookMode.Random
	end)
	le.Lifetime = NumberRange.new(4, 6)
	le.Speed = NumberRange.new(9, 15)
	le.SpreadAngle = Vector2.new(15, 25)
	le.Acceleration = Vector3.new(0, -1.2, 0)
	le.Size = NumberSequence.new(0.55)
	le.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.1, 0),
		NumberSequenceKeypoint.new(0.85, 0), NumberSequenceKeypoint.new(1, 1) })
	le.Rotation = NumberRange.new(0, 360)
	le.RotSpeed = NumberRange.new(-180, 180)
	le.LightInfluence = 1
	leafPart, leafFx = lp, le
end

local function roofCheck(camPos: Vector3)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local ignore: { Instance } = {}
	if player.Character then
		table.insert(ignore, player.Character)
	end
	local cw = Workspace:FindFirstChild("ClientWeather")
	if cw then
		table.insert(ignore, cw)
	end
	params.FilterDescendantsInstances = ignore
	params.IgnoreWater = true
	covered = Workspace:Raycast(camPos, Vector3.new(0, Weather.RoofCheck, 0), params) ~= nil
end

local function update()
	local now = Workspace:GetServerTimeNow()
	local t = smooth((now - since) / Weather.BlendSeconds)
	current = blend(fromP, toP, t)
	local w = current

	-- sky
	local c = clock()
	setNum(Lighting, "ClockTime", c, 0.004)
	local n = nightness(c)
	local night = Weather.Day.Night
	local dim = math.clamp(w.Dim, 0, 1)
	local dayAmb = day.Ambient:Lerp(Weather.OvercastAmbient, dim * 0.85)
	local dayOut = day.OutdoorAmbient:Lerp(Weather.OvercastOutdoor, dim * 0.85)
	setNum(Lighting, "Brightness", lerp(day.Brightness * (1 - dim * Weather.DimBrightnessCut), night.Brightness * (1 - dim * 0.2), n), 0.01)
	setCol(Lighting, "Ambient", dayAmb:Lerp(night.Ambient, n))
	setCol(Lighting, "OutdoorAmbient", dayOut:Lerp(night.OutdoorAmbient, n))
	setNum(Lighting, "ExposureCompensation", lerp(day.ExposureCompensation, night.ExposureCompensation, n), 0.005)
	setNum(Lighting, "EnvironmentDiffuseScale", lerp(day.EnvironmentDiffuseScale, night.EnvironmentDiffuseScale, n), 0.005)
	setNum(Lighting, "EnvironmentSpecularScale", lerp(day.EnvironmentSpecularScale, night.EnvironmentSpecularScale, n), 0.005)
	if atmos then
		setNum(atmos, "Density", math.clamp(base.density * w.AtmosDensityMul, 0, 1), 0.002)
		setNum(atmos, "Haze", math.clamp(base.haze + w.AtmosHazeAdd, 0, 10), 0.01)
		setNum(atmos, "Offset", math.clamp(base.offset + w.AtmosOffsetAdd, 0, 1), 0.002)
		-- thick air reads as pale grey mist, not the place's blue haze
		local mist = math.clamp((w.AtmosDensityMul - 1) / 2.2, 0, 1) * Weather.FogTint
		setCol(atmos, "Color", base.acolor:Lerp(Weather.FogColor, mist))
		setCol(atmos, "Decay", base.adecay:Lerp(Weather.FogDecay, mist)) -- Decay is what tints distant haze
	end
	if clouds then
		setNum(clouds, "Cover", math.clamp(base.cover + w.CloudCoverAdd, 0, 1), 0.002)
		setNum(clouds, "Density", math.clamp(base.cdensity + w.CloudDensityAdd, 0, 1), 0.002)
		setCol(clouds, "Color", base.ccolor:Lerp(Weather.OvercastCloud, dim))
	end

	if grade then
		setNum(grade, "Saturation", baseSat - dim * Weather.DimSaturationCut, 0.005)
	end

	-- wind + lamps
	if (Workspace.GlobalWind - w.Wind).Magnitude > 0.02 then
		Workspace.GlobalWind = w.Wind
	end
	local envDim = math.floor(dim * 100 + 0.5) / 100
	if Workspace:GetAttribute("EnvDim") ~= envDim then
		Workspace:SetAttribute("EnvDim", envDim)
	end

	-- camera particles
	local cam = Workspace.CurrentCamera
	if not cam or not rainPart or not rainFx or not leafPart or not leafFx then
		return
	end
	local camPos = cam.CFrame.Position
	if os.clock() - lastRoof > 0.5 then
		lastRoof = os.clock()
		roofCheck(camPos)
	end
	-- rain box above the camera, pushed ahead of the view (most of it is seen) and upwind (slant lands around it)
	local look = Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z)
	look = if look.Magnitude > 0.01 then look.Unit else Vector3.zero
	local fall = Vector3.new(w.Wind.X * 1.6, -75, w.Wind.Z * 1.6)
	local top = camPos + look * Weather.RainAhead + Vector3.new(-fall.X * 0.3, Weather.RainHeight, -fall.Z * 0.3)
	rainPart.CFrame = CFrame.lookAt(top, top + fall)
	local rate = if covered then 0 else w.Rain
	if math.abs(rainFx.Rate - rate) > 1 then
		rainFx.Rate = rate
	end

	local flat = Vector3.new(w.Wind.X, 0, w.Wind.Z)
	local reduced = player:GetAttribute("LocalReducedMotion") == true
	local lrate = if not leavesHere or reduced or covered or flat.Magnitude < 0.1 then 0 else w.Leaves
	if math.abs(leafFx.Rate - lrate) > 0.2 then
		leafFx.Rate = lrate
	end
	if lrate > 0 then
		local look = Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z)
		look = if look.Magnitude > 0.01 then look.Unit else Vector3.zero
		local at = camPos + look * 25 + Vector3.new(0, 4, 0) - flat.Unit * 25
		leafPart.CFrame = CFrame.lookAt(at, at + flat.Unit)
	end
end

function EnvironmentController.init()
	if not Weather.Enabled then
		return
	end
	day = {
		Brightness = Lighting.Brightness,
		Ambient = Lighting.Ambient,
		OutdoorAmbient = Lighting.OutdoorAmbient,
		ExposureCompensation = Lighting.ExposureCompensation,
		EnvironmentDiffuseScale = Lighting.EnvironmentDiffuseScale,
		EnvironmentSpecularScale = Lighting.EnvironmentSpecularScale,
	}
	atmos = Lighting:FindFirstChildOfClass("Atmosphere")
	if atmos then
		base.density, base.haze, base.offset, base.acolor, base.adecay = atmos.Density, atmos.Haze, atmos.Offset, atmos.Color, atmos.Decay
	end
	clouds = Workspace.Terrain:FindFirstChildOfClass("Clouds")
	if clouds then
		base.cover, base.cdensity, base.ccolor = clouds.Cover, clouds.Density, clouds.Color
	end
	for _, e in Lighting:GetChildren() do
		if e:IsA("ColorCorrectionEffect") and e.Name ~= "KoDesaturate" then
			grade = e
			baseSat = e.Saturation
			break
		end
	end
	buildParticles()
	-- join mid-weather: already fully blended
	local name = Workspace:GetAttribute("Weather")
	local p = if type(name) == "string" then Weather.Presets[name] else nil
	if p then
		fromP, toP, current = p, p, p
		local s = Workspace:GetAttribute("WeatherSince")
		since = if type(s) == "number" then s else 0
	end
	Workspace:GetAttributeChangedSignal("Weather"):Connect(onWeather)
	task.spawn(function()
		while true do
			local ok, err = pcall(update)
			if not ok then
				warn("[EnvironmentController] " .. tostring(err))
				task.wait(5)
			end
			task.wait(Weather.UpdateEvery)
		end
	end)
end

return EnvironmentController
