--!strict
-- Subtle night glow (owner feedback #2 D14): outdoor lamps, lanterns and machines light up from dusk to dawn.
-- Client-only and cosmetic (GlowController); reads Lighting.ClockTime (+ workspace attribute EnvDim from the weather,
-- 0..1) and never writes Lighting. Phone budget: at most MaxLights lights on, the nearest to the camera within Range;
-- in full daylight every tagged light is off (they used to burn all day).
--  * Tag GlowLight: a Light (PointLight / SpotLight / SurfaceLight). Attribute GlowBase = its night Brightness
--    (set by tools/studio/TagGlowSources.luau, which also adds the missing lamp lights). Optional GlowMin (0..1) =
--    darkness floor for that light (machines glow a little by day).
--  * Tag GlowSurface: a BasePart that is Neon at night and its attribute DayMaterial (default SmoothPlastic) by day.
-- Interior light rigs (heist shops, bakery), neon signs (NeonSignController), home lights (CivilianService) and
-- gadget night-lights are not tagged and keep their own owners.
local Glow = {}

Glow.Enabled = true
Glow.MaxLights = 32
Glow.Range = 200          -- studs from the camera
Glow.FadeBand = 40        -- lights fade in over the last FadeBand studs of Range (no pop)
Glow.CheckEvery = 0.5     -- seconds between re-picks
Glow.EnvDimWeight = 0.6   -- a fully overcast / rainy day (EnvDim 1) counts as 60 % dark

-- Lighting.ClockTime ramps (hours). Dark = 0 in day, 1 at night, smooth in between.
Glow.DuskStart = 17.3
Glow.NightFull = 18.8
Glow.DawnStart = 5.4
Glow.DayFull = 6.9

-- Lights TagGlowSources adds (night values). Warm, small, no shadows.
-- Lamp heads sit ~12 studs up. Range is the real knob: 20 lit the whole lawn whatever the brightness; 13 just reaches the
-- ground, so each lamp gets a small warm pool and lit lantern glass (tested at night 2026-12-06; lighting takes a few
-- seconds to settle after a change). Plaza lamps are normalised to the same.
Glow.LampLight = { Brightness = 1.5, Range = 13, Color = Color3.fromRGB(255, 211, 150) }
Glow.MachineLight = { Brightness = 1.2, Range = 10, Color = Color3.fromRGB(255, 226, 170), Min = 0.5 } -- Min = GlowMin: glows by day too

return Glow
