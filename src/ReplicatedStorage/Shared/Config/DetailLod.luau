--!strict
-- Phone detail radius (owner pick "make Crumbton lighter for phones", 2026-12-07, CONTRACTS §8u). Client-only,
-- cosmetic (DetailLodController). On phones, small decorative props (street furniture, rooftop clutter, grass and
-- bushes) and shop interiors are hidden past a per-kind distance from the camera (LocalTransparencyModifier = 1,
-- which drops their triangles and draw calls; nothing is deleted or moved, and the server copy is untouched). Up
-- close nothing changes. Trees, building shells, heist exteriors and anything interactive (workspace.Interactables)
-- are never matched below.
-- Studio test: workspace attribute ForceDetailLod = true runs it on PC too; false forces it off on a phone.
local DetailLod = {}

DetailLod.Enabled = true
DetailLod.Places = { City = true } -- PlaceRole kinds (The Hollow is already light: NOTES 51)

-- which devices: a touch screen with no keyboard (phones and tablets)
DetailLod.PhonesOnly = true

-- folders (paths under workspace) whose direct children are the units that can hide
DetailLod.Roots = {
	{ "StaticGeometry", "Downtown", "Furniture", "street" },
	{ "StaticGeometry", "IslandFoliage" },
	{ "StaticGeometry", "NatureFill", "Bushes" },
	{ "StaticGeometry", "NatureFill", "Small" },
	{ "StaticGeometry", "Heists", "cereal", "Interior" },   -- fit-out pieces one by one (signs stay: Keep)
	{ "StaticGeometry", "Heists", "creamery", "Interior" },
	{ "StaticGeometry", "Heists", "donuts", "Interior" },
	{ "StaticGeometry" },      -- bld_<shop>_Interior models
}

-- never hidden, checked before Rules: landmarks seen from far away (heist rooftop signs, roofs, wall murals, glow)
DetailLod.Keep = {
	"RoofSign",
	"_fitout_Roof$",
	"_fitout_Mural$",
	"_fitout_Glow$",
	"^LightRig$",
}

-- hide distance (studs from the camera) by unit name (Lua pattern); first match wins; no match = never hidden
DetailLod.Rules = {
	{ "^fol_grass", 90 },
	{ "^fol_flowers", 90 },
	{ "^prop_hydrant", 110 },
	{ "^prop_street_bin", 110 },
	{ "^prop_plaza_bench", 120 },
	{ "^dt_cafe_set", 120 },
	{ "^dt_roof_", 140 },      -- rooftop AC units, antennas, roof gardens
	{ "^isl_planter", 140 },
	{ "^dh_", 140 },           -- heist fit-out inside the site (loot is in workspace.Interactables, never hidden)
	{ "^gp_", 140 },           -- heist dressing: pantry doors, crates, alarm pads, night lights
	{ "_Interior$", 140 },     -- shop interiors
	{ "^fol_bush", 160 },
	{ "^prop_plaza_lamp", 220 },
	{ "^prop_street_lamp", 220 },
	{ "^prop_", 160 },         -- any other small street prop
	{ "^isl_paving_inlay", 220 },
}

DetailLod.Hysteresis = 12     -- studs: shows again at (radius - this), so props do not flicker at the edge
DetailLod.UnitsPerStep = 120  -- distance checks per step (spread over frames)
DetailLod.StepEvery = 0.1     -- seconds between steps
DetailLod.RescanEvery = 6     -- seconds: pick up units that streamed in

return DetailLod
