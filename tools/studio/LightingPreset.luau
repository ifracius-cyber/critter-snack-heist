--!nocheck
-- LightingPreset.luau  (world-builder, 2026-12-06, NOTES row 34). Lighting + post-processing presets for the two
-- gameplay places. Run in Edit (command bar / Studio MCP execute_luau) in the place the preset belongs to:
--
--   LIGHT_PRESET = "CrumbtonDay"   -- or "CrumbtonDusk", "HollowDay", "HollowDusk"; set before running this file
--   LIGHT_PRESET = "revert"        -- restores the snapshot taken the first time any preset ran in this place
--
-- Touches ONLY game.Lighting: its properties, Atmosphere, Clouds, Bloom/ColorCorrection/SunRays/DepthOfField.
-- The Sky (custom cartoon skybox, build_skybox.py) is never replaced. Existing effect instances are reused
-- (first child of each class), so names from older passes stay; missing ones are created.
-- First run stores the previous Lighting state as JSON in the Lighting attribute "PreLight34" (revert source).
--
-- Notes
-- * Lighting.Technology is no longer script-writable (unified lighting migration: Lighting carries
--   RBX_LightingTechnologyUnifiedMigration). The look is chosen by LightingStyle (Soft) and
--   PrioritizeLightingQuality (false = keep view distance, the engine scales shadows/lights per device quality
--   level). Both are also pinned in default.project.json.
-- * Daytime is the default. The Dusk presets are for testing lamp/sign/interior glow (no day cycle in SPEC yet).
-- * Clouds: the sky is a painted cartoon skybox, so volumetric Clouds stay thin and bright (Crumbton) or off
--   (Hollow) to avoid realistic clouds fighting the painted ones.

local Lighting = game:GetService("Lighting")
local HttpService = game:GetService("HttpService")

local function rgb(r, g, b) return Color3.fromRGB(r, g, b) end

local PRESETS = {
	-- Sunny coastal art-deco town. Sun from the south-west at ~38 deg: long, soft shadows across streets,
	-- warm key / cool sky bounce, light sea haze so the horizon islands fade.
	CrumbtonDay = {
		props = {
			ClockTime = 15.4, GeographicLatitude = 32, Brightness = 3, ExposureCompensation = 0.08,
			ShadowSoftness = 0.22, GlobalShadows = true,
			-- shade side keeps its pastel (cartoon town): generous cool sky fill
			Ambient = rgb(96, 100, 118), OutdoorAmbient = rgb(160, 168, 188),
			EnvironmentDiffuseScale = 0.6, EnvironmentSpecularScale = 0.55,
			ColorShift_Top = rgb(255, 232, 196), ColorShift_Bottom = rgb(120, 150, 196),
			FogEnd = 100000,
		},
		Atmosphere = { Density = 0.17, Offset = 0.12, Color = rgb(205, 226, 244), Decay = rgb(122, 168, 214), Glare = 0.35, Haze = 1.3 },
		Clouds = { Enabled = true, Cover = 0.32, Density = 0.4, Color = rgb(255, 252, 246) },
		BloomEffect = { Enabled = true, Intensity = 0.4, Size = 24, Threshold = 1.7 },
		ColorCorrectionEffect = { Enabled = true, Brightness = 0.01, Contrast = 0.1, Saturation = 0.12, TintColor = rgb(255, 250, 240) },
		SunRaysEffect = { Enabled = true, Intensity = 0.04, Spread = 0.5 },
		DepthOfFieldEffect = { Enabled = false, FarIntensity = 0.08, FocusDistance = 200, InFocusRadius = 300, NearIntensity = 0 },
	},
	-- Golden hour -> early dusk test: low warm sun, cool shadows, neon signs / lamp heads / shop windows glow.
	CrumbtonDusk = {
		props = {
			-- sun ~6 deg: golden hour, still readable for chases (later than ~17.9 h goes muddy brown)
			ClockTime = 17.6, GeographicLatitude = 32, Brightness = 2, ExposureCompensation = 0.3,
			ShadowSoftness = 0.3, GlobalShadows = true,
			Ambient = rgb(84, 74, 100), OutdoorAmbient = rgb(132, 116, 150),
			EnvironmentDiffuseScale = 0.5, EnvironmentSpecularScale = 0.6,
			ColorShift_Top = rgb(255, 170, 110), ColorShift_Bottom = rgb(96, 110, 172),
			FogEnd = 100000,
		},
		Atmosphere = { Density = 0.2, Offset = 0.12, Color = rgb(240, 186, 164), Decay = rgb(150, 110, 156), Glare = 0.6, Haze = 1.5 },
		Clouds = { Enabled = true, Cover = 0.3, Density = 0.4, Color = rgb(255, 214, 190) },
		BloomEffect = { Enabled = true, Intensity = 0.7, Size = 28, Threshold = 1.25 },
		ColorCorrectionEffect = { Enabled = true, Brightness = 0.02, Contrast = 0.12, Saturation = 0.16, TintColor = rgb(255, 236, 220) },
		SunRaysEffect = { Enabled = true, Intensity = 0.1, Spread = 0.6 },
		DepthOfFieldEffect = { Enabled = false },
	},
	-- Warm late-afternoon desert. Lower, longer sun than before, darker ambient so rock forms and cast shadows
	-- read at play height; haze pushed out (Offset) and thinned so the aerial is no longer washed out.
	HollowDay = {
		props = {
			ClockTime = 16.5, GeographicLatitude = 34, Brightness = 2.9, ExposureCompensation = 0,
			ShadowSoftness = 0.22, GlobalShadows = true,
			Ambient = rgb(74, 60, 60), OutdoorAmbient = rgb(128, 108, 100),
			EnvironmentDiffuseScale = 0.55, EnvironmentSpecularScale = 0.4,
			ColorShift_Top = rgb(255, 214, 160), ColorShift_Bottom = rgb(118, 128, 176),
			FogEnd = 100000,
		},
		Atmosphere = { Density = 0.15, Offset = 0.32, Color = rgb(232, 200, 164), Decay = rgb(200, 146, 108), Glare = 0.3, Haze = 1.3 },
		Clouds = { Enabled = false },
		BloomEffect = { Enabled = true, Intensity = 0.35, Size = 24, Threshold = 1.9 },
		ColorCorrectionEffect = { Enabled = true, Brightness = 0, Contrast = 0.12, Saturation = 0.1, TintColor = rgb(255, 242, 226) },
		SunRaysEffect = { Enabled = true, Intensity = 0.05, Spread = 0.55 },
		DepthOfFieldEffect = { Enabled = false },
	},
	HollowDusk = {
		props = {
			-- 18.1 h put the sun below the mesas (too dark/brown); 17.7 h = sun ~4 deg, golden hour
			ClockTime = 17.7, GeographicLatitude = 34, Brightness = 2, ExposureCompensation = 0.35,
			ShadowSoftness = 0.3, GlobalShadows = true,
			Ambient = rgb(80, 62, 78), OutdoorAmbient = rgb(130, 102, 120),
			EnvironmentDiffuseScale = 0.5, EnvironmentSpecularScale = 0.45,
			ColorShift_Top = rgb(255, 150, 92), ColorShift_Bottom = rgb(100, 100, 168),
			FogEnd = 100000,
		},
		Atmosphere = { Density = 0.2, Offset = 0.25, Color = rgb(236, 168, 136), Decay = rgb(160, 96, 104), Glare = 0.6, Haze = 1.6 },
		Clouds = { Enabled = false },
		BloomEffect = { Enabled = true, Intensity = 0.7, Size = 28, Threshold = 1.25 },
		ColorCorrectionEffect = { Enabled = true, Brightness = 0.02, Contrast = 0.13, Saturation = 0.14, TintColor = rgb(255, 230, 212) },
		SunRaysEffect = { Enabled = true, Intensity = 0.1, Spread = 0.6 },
		DepthOfFieldEffect = { Enabled = false },
	},
}

local SNAP_PROPS = { "ClockTime", "GeographicLatitude", "Brightness", "ExposureCompensation", "ShadowSoftness",
	"GlobalShadows", "Ambient", "OutdoorAmbient", "EnvironmentDiffuseScale", "EnvironmentSpecularScale",
	"ColorShift_Top", "ColorShift_Bottom", "FogEnd" }
local CHILD_PROPS = {
	Atmosphere = { "Density", "Offset", "Color", "Decay", "Glare", "Haze" },
	Clouds = { "Enabled", "Cover", "Density", "Color" },
	BloomEffect = { "Enabled", "Intensity", "Size", "Threshold" },
	ColorCorrectionEffect = { "Enabled", "Brightness", "Contrast", "Saturation", "TintColor" },
	SunRaysEffect = { "Enabled", "Intensity", "Spread" },
	DepthOfFieldEffect = { "Enabled", "FarIntensity", "FocusDistance", "InFocusRadius", "NearIntensity" },
}

local function enc(v)
	if typeof(v) == "Color3" then return { c = { v.R, v.G, v.B } } end
	return v
end
local function dec(v)
	if type(v) == "table" and v.c then return Color3.new(v.c[1], v.c[2], v.c[3]) end
	return v
end

local function holder(className)
	-- Clouds live under workspace.Terrain; everything else under Lighting
	local parent = className == "Clouds" and workspace.Terrain or Lighting
	return parent:FindFirstChildOfClass(className), parent
end

local function snapshot()
	local s = { props = {}, children = {} }
	for _, p in SNAP_PROPS do s.props[p] = enc(Lighting[p]) end
	for cls, list in CHILD_PROPS do
		local inst = holder(cls)
		if inst then
			local t = {}
			for _, p in list do t[p] = enc(inst[p]) end
			s.children[cls] = t
		else
			s.children[cls] = false -- did not exist
		end
	end
	return s
end

local function applyChild(cls, values)
	local inst, parent = holder(cls)
	if values == false then
		if inst then inst:Destroy() end
		return
	end
	if not inst then
		if values.Enabled == false then return end -- no need to create a disabled effect
		inst = Instance.new(cls)
		inst.Name = "Light34_" .. cls
		inst.Parent = parent
	end
	for k, v in values do inst[k] = dec(v) end
end

local function apply(preset)
	for k, v in preset.props do Lighting[k] = dec(v) end
	for cls in CHILD_PROPS do
		if preset[cls] ~= nil then applyChild(cls, preset[cls]) end
	end
end

local name = LIGHT_PRESET or "CrumbtonDay"
if name == "revert" then
	local raw = Lighting:GetAttribute("PreLight34")
	assert(raw, "no PreLight34 snapshot in this place")
	local s = HttpService:JSONDecode(raw)
	apply({ props = s.props, Atmosphere = s.children.Atmosphere, Clouds = s.children.Clouds,
		BloomEffect = s.children.BloomEffect, ColorCorrectionEffect = s.children.ColorCorrectionEffect,
		SunRaysEffect = s.children.SunRaysEffect, DepthOfFieldEffect = s.children.DepthOfFieldEffect })
	Lighting:SetAttribute("LightPreset", nil)
	return "reverted to PreLight34"
end

local preset = PRESETS[name]
assert(preset, "unknown LIGHT_PRESET " .. tostring(name))
if not Lighting:GetAttribute("PreLight34") then
	Lighting:SetAttribute("PreLight34", HttpService:JSONEncode(snapshot()))
end
apply(preset)
Lighting:SetAttribute("LightPreset", name)
return "applied " .. name
