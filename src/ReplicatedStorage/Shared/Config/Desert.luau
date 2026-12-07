--!strict
-- Desert wind (owner feedback #2 D16, CONTRACTS §8q). The Hollow only, client-only and cosmetic (DesertController).
--  * Tumbleweeds: a few clones of ReplicatedStorage.Assets.Desert.Tumbleweed (Blender, tools/studio/BuildDesertKit.luau)
--    roll downwind near the camera, hopping and spinning, and steer around walls. They spawn upwind out of view and
--    are recycled once far behind. Speed follows workspace.GlobalWind (set by the weather, Config/Weather), so a
--    Windy spell sends them flying and a calm day barely moves them.
--  * Sand: grains skitter and lift off the ground around the camera, plus soft dust wisps, both scaled by the wind.
--    Off under a roof (dens). Reduced motion (player attr LocalReducedMotion): tumbleweeds and sand off.
local Desert = {}

Desert.Enabled = true
Desert.Places = { Hollow = true } -- PlaceRole kinds that get it

Desert.Tumbleweed = {
	Count = 6,               -- alive at once (each 1056 tris, no collision)
	SpawnMin = 45,           -- studs upwind of the camera
	SpawnMax = 85,
	SpawnSpread = 60,        -- +- studs across the wind
	Despawn = 130,           -- recycled beyond this from the camera
	SpeedPerWind = 1.5,      -- studs/s per stud/s of flat wind (calm 3.6 -> 5.4, windy 9.4 -> 14)
	MinSpeed = 2.5,
	ScaleMin = 0.8,
	ScaleMax = 1.25,
	HopHeight = 1.1,         -- at windy speed; smaller when calm
	HopFreq = 1.7,           -- bounces per second at windy speed
	Wander = 18,             -- +- degrees off the wind line, per tumbleweed
	FadeIn = 1.2,            -- seconds
}

Desert.Sand = {
	Texture = "rbxassetid://84673126577768", -- vfx_glow_soft (soft round dot) for grains
	WispTexture = "rbxasset://textures/particles/smoke_main.dds", -- built-in soft smoke for dust wisps
	Box = 45,                -- studs around (and ahead of) the camera (70 spread the grains too thin)
	Ahead = 15,
	GrainsPerWind = 20,      -- grains/s per stud/s of flat wind (calm ~72, windy ~190)
	WispsPerWind = 0.8,      -- dust wisps/s per stud/s of flat wind
	GrainColor = Color3.fromRGB(190, 148, 98), -- darker than the sand so grains read (pale ones looked like fireflies)
	WispColor = Color3.fromRGB(226, 196, 150),
	Lift = 14,               -- degrees the emitter tilts up from the wind line
}

return Desert
