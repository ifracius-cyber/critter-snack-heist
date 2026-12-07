--!strict
-- Weather + day/night (owner feedback #2 D15, CONTRACTS §8p). Cosmetic only: nothing in gameplay reads it.
--  * Day/night: every client computes Lighting.ClockTime from workspace:GetServerTimeNow(), so all players (and all
--    servers) share the same sky with no network traffic. One game day = Day.CycleSeconds of real time, of which
--    Day.DayShare is daylight (06:00 -> 18:00); the rest is night (18:00 -> 06:00).
--  * Weather: WeatherService (server) picks one of the place's weathers every StayMin..StayMax seconds (weighted)
--    and sets workspace attributes Weather (string) + WeatherSince (server time). EnvironmentController (client)
--    blends Lighting / Atmosphere / Clouds / GlobalWind to it over BlendSeconds, sets workspace attribute EnvDim
--    (GlowController lights lamps on dark rainy days) and runs the camera rain / leaf emitters.
--  * Wind: workspace.GlobalWind is set client-side from the weather; WindController foliage sway already scales with
--    it (|wind| / 3.6, clamped 0..2), so a windy spell doubles the sway.
--  * Studio test hooks: workspace attribute ClockOverride (number, hours) pins the clock; WeatherService honours
--    workspace attribute WeatherLock (string) instead of picking.
local Weather = {}

Weather.Enabled = true

Weather.Day = {
	CycleSeconds = 1200, -- one game day = 20 min
	DayShare = 0.7,      -- 14 min of daylight, 6 min of night
	-- Night look (tested 2026-12-06: readable, lamps carry it). The day look is whatever the place's Lighting is at
	-- client start (each place keeps its own tuned daylight).
	Night = {
		Brightness = 2,
		Ambient = Color3.fromRGB(58, 62, 90),
		OutdoorAmbient = Color3.fromRGB(96, 106, 145),
		ExposureCompensation = -0.05,
		EnvironmentDiffuseScale = 0.3,
		EnvironmentSpecularScale = 0.3,
	},
}

Weather.BlendSeconds = 25 -- weather cross-fade
Weather.StayMin = 240     -- seconds a weather lasts
Weather.StayMax = 420

-- Per place: weighted pool. The Hollow (desert) has no rain or fog.
Weather.Pools = {
	City = { Clear = 50, Windy = 20, Rain = 15, Fog = 15 },
	Hollow = { Clear = 60, Windy = 40 },
}

-- Atmosphere and cloud values are RELATIVE to the place's own tuned look (captured at client start), so the
-- Hollow's desert haze and Crumbton's blue haze both keep their character: Clear = exactly the place as authored.
export type Preset = {
	Wind: Vector3,          -- workspace.GlobalWind (absolute)
	Dim: number,            -- 0..1 overcast: greys the ambient, lowers brightness, EnvDim for the lamps
	AtmosDensityMul: number, -- Atmosphere.Density * this
	AtmosHazeAdd: number,
	AtmosOffsetAdd: number,
	CloudCoverAdd: number,   -- clamped to 0..1
	CloudDensityAdd: number,
	Rain: number,           -- rain particles per second at full blend (0 = none)
	Leaves: number,         -- blown-leaf particles per second around the camera (0 = none)
}

Weather.Presets = {
	Clear = { Wind = Vector3.new(3, 0, 2), Dim = 0, AtmosDensityMul = 1, AtmosHazeAdd = 0, AtmosOffsetAdd = 0,
		CloudCoverAdd = 0, CloudDensityAdd = 0, Rain = 0, Leaves = 0 },
	Windy = { Wind = Vector3.new(8, 0, 5), Dim = 0.1, AtmosDensityMul = 1.15, AtmosHazeAdd = 0.3, AtmosOffsetAdd = 0,
		CloudCoverAdd = 0.22, CloudDensityAdd = 0.1, Rain = 0, Leaves = 30 },
	Rain = { Wind = Vector3.new(5, 0, 3), Dim = 0.75, AtmosDensityMul = 1.9, AtmosHazeAdd = 0.9, AtmosOffsetAdd = 0.06,
		CloudCoverAdd = 0.53, CloudDensityAdd = 0.35, Rain = 900, Leaves = 0 },
	Fog = { Wind = Vector3.new(1, 0, 0.6), Dim = 0.45, AtmosDensityMul = 3.2, AtmosHazeAdd = 1.7, AtmosOffsetAdd = 0.18,
		CloudCoverAdd = 0.28, CloudDensityAdd = 0.15, Rain = 0, Leaves = 0 },
} :: { [string]: Preset }

-- Overcast colours that Dim blends the ambient / cloud colour toward.
Weather.OvercastAmbient = Color3.fromRGB(92, 96, 110)
Weather.OvercastOutdoor = Color3.fromRGB(112, 118, 134)
Weather.FogColor = Color3.fromRGB(222, 226, 232) -- Atmosphere.Color as the air thickens (fog, rain)
Weather.FogDecay = Color3.fromRGB(200, 204, 212) -- Atmosphere.Decay likewise (the blue Decay made fog teal)
Weather.FogTint = 0.8
Weather.OvercastCloud = Color3.fromRGB(150, 156, 168)
Weather.DimBrightnessCut = 0.5 -- Brightness * (1 - Dim * cut)
Weather.DimSaturationCut = 0.3 -- place ColorCorrection Saturation - Dim * cut (grey rainy look)

-- Camera-local particles (client).
Weather.RainTexture = "rbxassetid://122277785523255" -- vfx_rain_streak (Decal 79072824681523, tools/gen_rain_texture.js)
Weather.LeavesIn = { City = true, Hollow = false } -- green leaves read wrong in the desert (D16 adds sand there)
Weather.LeafTexture = "rbxassetid://116444364060111" -- the park LeafDrift 2x2 atlas
Weather.RainBoxSize = 70       -- studs wide, emitter box sits RainHeight above the camera, RainAhead in front of it
Weather.RainAhead = 22
Weather.RainHeight = 30
Weather.RoofCheck = 40         -- a roof this close above the camera hides the rain (indoors)
Weather.UpdateEvery = 0.1      -- seconds between Lighting writes

return Weather
