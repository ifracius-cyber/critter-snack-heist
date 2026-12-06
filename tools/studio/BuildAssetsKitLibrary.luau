--[[
BuildAssetsKitLibrary.luau  (Critter Snack Heist, ASSETS place)  owner: world-builder  2026-12-05
Run in Studio (Edit mode) via the command bar or the Studio MCP run-code tool. Idempotent: destroys and
rebuilds Workspace.KitLibrary. One graybox Model per SPEC §8.4 asset with attribute TriBudget, laid out on a
labeled grid (one row per kit, labels are SurfaceGui TextLabels on plates in front of each asset).
These are PROPORTION references for blender-3d-artist (see docs/world/BLUEPRINT.md §6), not final art.
Scale: R15 critter ~5.5 studs to top of head; doorways 8w x 10h; snacks sized to stack on a critter head.
Part spec: { type, sx, sy, sz, x, yBottom, z, color, opts }  type b=box c=vertical cylinder (sx=d, sy=h)
h=horizontal cylinder along X (sx=len, sy=d) s=ball (sx=d) w=wedge; opts { n=name, r=rotY deg, tr=transparency, neon=true }
]]

local WS = game:GetService("Workspace")
local RGB, V3, CF = Color3.fromRGB, Vector3.new, CFrame.new
local stats = { parts = 0, models = 0, warnings = 0 }

local function try(obj, prop, value)
	local ok, err = pcall(function()
		local v = value
		if type(v) == "function" then v = v() end
		obj[prop] = v
	end)
	if not ok then
		stats.warnings += 1
		warn(("[CSH KitLibrary] could not set %s.%s: %s"):format(obj.Name, prop, tostring(err)))
	end
end

local COL = {
	fur = RGB(130, 130, 140), dark = RGB(40, 40, 46), light = RGB(235, 230, 220), pink = RGB(250, 160, 190),
	orange = RGB(214, 120, 60), brown = RGB(130, 90, 60), dbrown = RGB(80, 56, 40), cream = RGB(250, 236, 200),
	bread = RGB(220, 160, 90), red = RGB(220, 50, 60), yellow = RGB(250, 210, 70), green = RGB(100, 180, 90),
	gold = RGB(255, 200, 40), blue = RGB(70, 120, 200), cyan = RGB(140, 220, 255), purple = RGB(150, 100, 220),
	gray = RGB(150, 150, 160), wood = RGB(170, 120, 80), hedge = RGB(78, 140, 84), road = RGB(96, 98, 110),
	walk = RGB(206, 204, 196), wall = RGB(236, 196, 140), candy = RGB(240, 150, 196), brick = RGB(196, 110, 90),
	teal = RGB(80, 190, 200), choc = RGB(110, 70, 40), cheese = RGB(250, 200, 80), white = RGB(250, 250, 250),
	plate = RGB(60, 64, 80), honey = RGB(240, 170, 40),
}

local function b(sx, sy, sz, x, y, z, col, o) return { "b", sx, sy, sz, x, y, z, col, o } end
local function c(d, h, x, y, z, col, o) return { "c", d, h, d, x, y, z, col, o } end
local function hc(len, d, x, y, z, col, o) return { "h", len, d, d, x, y, z, col, o } end
local function s(d, x, y, z, col, o) return { "s", d, d, d, x, y, z, col, o } end
local function w(sx, sy, sz, x, y, z, col, o) return { "w", sx, sy, sz, x, y, z, col, o } end

-- Critter graybox: ~5.5 studs to top of head, R15-style part names for the rigger. Front = -Z.
local function critter(body, belly, extra, scale)
	scale = scale or 1
	local t = {
		b(0.9, 1.8, 1.0, -0.55, 0, 0, body, { n = "LeftLeg" }), b(0.9, 1.8, 1.0, 0.55, 0, 0, body, { n = "RightLeg" }),
		b(2.2, 2.0, 1.4, 0, 1.8, 0, body, { n = "Torso" }), b(1.6, 1.6, 0.1, 0, 2.0, -0.75, belly, { n = "Belly" }),
		b(0.7, 1.8, 0.8, -1.5, 1.9, 0, body, { n = "LeftArm" }), b(0.7, 1.8, 0.8, 1.5, 1.9, 0, body, { n = "RightArm" }),
		b(2.4, 1.7, 2.0, 0, 3.8, 0, body, { n = "Head" }), b(0.9, 0.7, 0.9, 0, 4.0, -1.4, belly, { n = "Snout" }),
		b(0.6, 0.8, 0.3, -0.8, 5.5, 0.2, body, { n = "LeftEar" }), b(0.6, 0.8, 0.3, 0.8, 5.5, 0.2, body, { n = "RightEar" }),
	}
	for _, e in ipairs(extra) do table.insert(t, e) end
	if scale ~= 1 then
		for _, p in ipairs(t) do for i = 2, 7 do p[i] *= scale end end
	end
	return t
end

local raccoonTail = {}
for i = 0, 3 do table.insert(raccoonTail, b(0.8, 0.8, 0.7, 0, 1.9, 1.05 + 0.7 * i, i % 2 == 0 and COL.fur or COL.dark, { n = "Tail" })) end
table.insert(raccoonTail, b(2.45, 0.5, 0.1, 0, 4.6, -1.05, COL.dark, { n = "Mask" }))

local function wallsWithDoor(sx, sz, h, col) -- simple room shell: floor + 3 walls + front wall with an 8x10 door
	return {
		b(sx, 1, sz, 0, 0, 0, COL.cream, { n = "Floor" }),
		b(sx, h, 2, 0, 1, sz / 2 - 1, col, { n = "WallBack" }),
		b(2, h, sz - 4, -sx / 2 + 1, 1, 0, col, { n = "WallL" }), b(2, h, sz - 4, sx / 2 - 1, 1, 0, col, { n = "WallR" }),
		b((sx - 8) / 2, h, 2, -(sx + 8) / 4, 1, -sz / 2 + 1, col, { n = "WallFrontL" }),
		b((sx - 8) / 2, h, 2, (sx + 8) / 4, 1, -sz / 2 + 1, col, { n = "WallFrontR" }),
		b(8, h - 10, 2, 0, 11, -sz / 2 + 1, col, { n = "Lintel" }),
		b(sx * 0.45, 5, 1, 0, h + 1, -sz / 2 + 0.5, COL.plate, { n = "Sign" }),
	}
end

local function truck(col, accent)
	return {
		b(18, 9, 10, -3, 1.5, 0, col, { n = "Body" }), b(6, 6, 9.5, 9, 1.5, 0, accent, { n = "Cab" }),
		b(10, 3, 0.3, -3, 5, -5.1, COL.dark, { n = "ServiceWindow" }), b(12, 0.4, 3, -3, 8.5, -6.5, accent, { n = "Awning" }),
		hc(1, 3, -8, 0, -5.2, COL.dark, { r = 90, n = "Wheel" }), hc(1, 3, -8, 0, 5.2, COL.dark, { r = 90, n = "Wheel" }),
		hc(1, 3, 8, 0, -5.2, COL.dark, { r = 90, n = "Wheel" }), hc(1, 3, 8, 0, 5.2, COL.dark, { r = 90, n = "Wheel" }),
		b(4, 3, 4, -3, 10.5, 0, accent, { n = "RoofProp" }),
	}
end

local function house(h, col, porch)
	local t = {
		b(36, h, 30, 0, 0, 0, col, { n = "Body" }),
		w(38, 8, 16, 0, h, -7.5, COL.brick, { n = "RoofFront" }), w(38, 8, 16, 0, h, 7.5, COL.brick, { n = "RoofBack", r = 180 }),
		b(6, 10, 0.4, 0, 0, -15.2, COL.wood, { n = "Door" }), b(6, 5, 0.4, -10, 9, -15.2, COL.cyan, { n = "Window" }),
		b(6, 5, 0.4, 10, 9, -15.2, COL.cyan, { n = "Window" }),
	}
	if porch then table.insert(t, b(14, 1, 6, 0, 0, -18, COL.wood, { n = "Porch" })) end
	return t
end

local KITS = {
	{ "Kit_Hollow", {
		{ "HollowGate_Arch", 6000, { b(6, 20, 6, -15, 0, 0, COL.wood), b(6, 20, 6, 15, 0, 0, COL.wood), b(6, 4, 36, 0, 18, 0, COL.wood, { r = 90 }), b(20, 3, 0.6, 0, 18.5, -3.3, COL.plate, { n = "Sign" }) } },
		{ "SnackSwap_Stall", 5000, { b(16, 4, 4, 0, 0, -3, COL.orange), b(16, 10, 2, 0, 0, 4, COL.orange), b(1, 10, 1, -7.5, 0, -4.5, COL.wood), b(1, 10, 1, 7.5, 0, -4.5, COL.wood), b(18, 1, 10, 0, 10, 0, COL.red, { n = "Awning" }) } },
		{ "RangerStation", 6000, { b(20, 4, 5, 0, 0, -4, COL.blue), b(24, 14, 2, 0, 0, 5, COL.blue), b(26, 1, 14, 0, 14, 0, COL.plate, { n = "Roof" }), c(0.5, 18, 11, 0, 4, COL.gray, { n = "FlagPole" }) } },
		{ "TreetopLounge", 8000, { c(8, 20, 0, 0, 0, COL.brown, { n = "Trunk" }), b(24, 1, 24, 0, 20, 0, COL.wood, { n = "Deck" }), b(24, 3, 1, 0, 21, -11.5, COL.wood), b(24, 3, 1, 0, 21, 11.5, COL.wood), b(4, 20, 2, 10, 0, -9, COL.wood, { n = "Ladder" }), s(30, 0, 22, 0, COL.green, { n = "Canopy", tr = 0.5 }) } },
		{ "UpgradeBoard", 3000, { b(1, 6, 1, -6, 0, 0, COL.wood), b(1, 6, 1, 6, 0, 0, COL.wood), b(14, 8, 1, 0, 6, 0, COL.purple, { n = "Board" }) } },
	} },
	{ "Kit_Crumbton", {
		{ "Road_Tile", 150, { b(20, 0.2, 20, 0, 0, 0, COL.road), b(1, 0.05, 6, 0, 0.2, 0, COL.yellow, { n = "LaneMark" }) } },
		{ "Road_CornerTile", 150, { b(20, 0.2, 20, 0, 0, 0, COL.road), b(20, 0.05, 2, 0, 0.2, -6, COL.white, { n = "Crosswalk" }) } },
		{ "Sidewalk_Tile", 150, { b(6, 0.4, 20, 0, 0, 0, COL.walk) } },
		{ "Lamp_Post", 400, { c(0.8, 12, 0, 0, 0, COL.dark), s(2, 0, 11.6, 0, COL.yellow, { neon = true, n = "Head" }) } },
		{ "Fence_Segment", 300, { b(0.5, 4, 0.5, -3.75, 0, 0, COL.wood), b(0.5, 4, 0.5, 3.75, 0, 0, COL.wood), b(8, 0.5, 0.3, 0, 1.2, 0, COL.wood), b(8, 0.5, 0.3, 0, 3, 0, COL.wood) } },
		{ "Tree", 1500, { c(3, 12, 0, 0, 0, COL.brown, { n = "Trunk" }), s(14, 0, 8, 0, COL.green, { n = "Canopy" }) } },
		{ "HouseFacade_A", 2500, house(22, COL.cream, false) },
		{ "HouseFacade_B", 2500, house(28, RGB(200, 210, 240), true) },
		{ "HouseFacade_C", 2500, house(24, RGB(236, 200, 220), false) },
		{ "Bench", 300, { b(6, 0.5, 2, 0, 1.8, 0, COL.wood, { n = "Seat" }), b(6, 1.5, 0.4, 0, 2.3, 0.8, COL.wood, { n = "Back" }), b(0.4, 1.8, 1.6, -2.6, 0, 0, COL.dark), b(0.4, 1.8, 1.6, 2.6, 0, 0, COL.dark) } },
		{ "HideSpot_TrashBin", 400, { c(4, 5, 0, 0, 0, COL.gray, { n = "Bin" }), c(4.4, 0.5, 0, 5, 0, COL.dark, { n = "Lid" }) } },
		{ "HideSpot_Bush", 600, { s(7, 0, 0, 0, COL.green, { n = "Bush" }), s(4, 2, 3, 1, COL.hedge) } },
		{ "PatrolBeacon", 300, { c(1.5, 10, 0, 0, 0, COL.blue, { n = "Post" }), s(3, 0, 9.5, 0, COL.cyan, { neon = true, n = "Lamp" }) } },
		{ "PenExit_Sign", 200, { b(6, 0.4, 6, 0, 0, 0, COL.yellow, { n = "Pad" }), b(0.5, 6, 0.5, 0, 0, 3.2, COL.wood), b(4, 2, 0.3, 0, 4, 3.2, COL.plate, { n = "Sign" }) } },
		{ "Tutorial_PawPrint", 100, { c(1.6, 0.2, 0, 0, 0, COL.gold, { n = "Pad" }), c(0.6, 0.2, -0.8, 0, -1.1, COL.gold), c(0.6, 0.2, 0, 0, -1.3, COL.gold), c(0.6, 0.2, 0.8, 0, -1.1, COL.gold) } },
	} },
	{ "Kit_Zones", {
		{ "Bakery_Shell", 8000, wallsWithDoor(72, 56, 16, COL.wall) },
		{ "Bakery_InteriorKit", 4000, { b(30, 3.5, 4, 0, 0, -12, COL.bread, { n = "Counter" }), b(10, 10, 6, -20, 0, 2, COL.gray, { n = "Oven" }), b(14, 4, 10, 0, 0, 4, COL.bread, { n = "DisplayIsland" }), b(3, 9, 16, 16, 0, 4, COL.wood, { n = "BreadRack" }), b(6, 3, 8, -20, 0, -12, COL.cream, { n = "FlourSacks" }), b(6, 5, 6, 26, 0, -12, COL.wood, { n = "Crate" }) } },
		{ "CandyCo_Shell", 8000, wallsWithDoor(80, 64, 16, COL.candy) },
		{ "CandyCo_InteriorKit", 4000, { c(12, 12, 0, 0, 0, COL.pink, { n = "GumballTower" }), s(10, 0, 9, 0, COL.cyan, { n = "GumballGlobe", tr = 0.4 }), b(20, 8, 3, -20, 0, 0, COL.candy, { n = "CandyShelf" }), b(22, 3.5, 4, 22, 0, 0, COL.purple, { n = "Counter" }), b(8, 3, 5, 0, 0, -14, COL.yellow, { n = "CandyBin" }), c(1, 10, 16, 0, -14, COL.white, { n = "LollipopStick" }), hc(0.6, 6, 16, 8, -14, COL.red, { r = 90, n = "LollipopDisc" }) } },
		{ "FoodTruck_Tacos", 2500, truck(COL.teal, COL.yellow) },
		{ "FoodTruck_Corndogs", 2500, truck(COL.red, COL.yellow) },
		{ "FoodTruck_Pretzels", 2500, truck(COL.orange, COL.cream) },
		{ "FoodTruck_Burgers", 2500, truck(COL.purple, COL.cheese) },
		{ "FoodTruckAlley_Kit", 4000, { b(32, 12, 2, 0, 0, 10, COL.brick, { n = "BrickWall" }), b(3, 12, 3, -22, 0, 0, COL.brick, { n = "GatewayPillarL" }), b(3, 12, 3, -11, 0, 0, COL.brick, { n = "GatewayPillarR" }), b(14, 2, 3, -16.5, 10, 0, COL.brick, { n = "GatewayLintel" }), b(10, 3, 6, 8, 0, -8, COL.wood, { n = "PicnicTable" }), b(6, 5, 4, 22, 0, -8, COL.green, { n = "Dumpster" }), b(12, 7, 12, 0, 0, -26, COL.teal, { n = "CondimentKiosk" }) } },
		{ "SqueakAlarm", 300, { c(1.5, 0.5, 0, 0, 0, COL.gray), s(1.2, 0, 0.5, 0, COL.red, { n = "Speaker" }), b(0.4, 0.5, 0.1, 0.4, 1.5, 0, COL.pink, { n = "Ear" }) } },
		{ "ShutterDoor", 400, { b(8, 10, 0.5, 0, 0, 0, COL.gray, { n = "Shutter" }), b(9, 1.2, 1.2, 0, 10, 0, COL.dark, { n = "Housing" }) } },
	} },
	{ "Kit_Den", {
		{ "DenPlot_Base", 1500, { b(40, 1, 40, 0, 0, 0, RGB(196, 172, 132)), b(40, 2.5, 1, 0, 1, 19.5, COL.hedge), b(1, 2.5, 30, -19.5, 1, 5, COL.hedge), b(1, 2.5, 30, 19.5, 1, 5, COL.hedge) } },
		{ "Burrow_Entrance", 3000, { b(12, 7, 8, 0, 0, 0, COL.brown, { n = "Mound" }), b(5, 4.5, 0.4, 0, 0, -4.1, COL.dark, { n = "Hole" }), s(4, -4, 5, 0, COL.green) } },
		{ "Den_FloorTier", 2000, { b(36, 1, 36, 0, 0, 0, COL.wood), b(4, 1, 8, 0, 1, -14, COL.wood, { n = "Step" }) } },
		{ "Den_Shelf", 800, { b(2, 8, 18, 0, 0, 0, COL.wood, { n = "Rack" }), b(3, 0.3, 18, 1.5, 2.6, 0, COL.wood), b(3, 0.3, 18, 1.5, 5.1, 0, COL.wood), b(3, 0.3, 18, 1.5, 7.6, 0, COL.wood) } },
		{ "Den_SafeShelf", 1000, { b(8, 4, 4, 0, 0, 0, COL.gold, { n = "Pedestal" }), b(8.5, 0.4, 4.5, 0, 4, 0, COL.white, { n = "Top" }) } },
		{ "Den_CrumbJar", 600, { c(3.5, 4, 0, 0, 0, COL.honey, { n = "Jar", tr = 0.3 }), c(3.8, 0.6, 0, 4, 0, COL.brown, { n = "Lid" }), s(2, 0, 1, 0, COL.bread, { n = "Crumbs" }) } },
		{ "Den_Decor_Mushroom", 300, { c(0.8, 2, 0, 0, 0, COL.cream), c(2.6, 0.8, 0, 2, 0, COL.red, { n = "Cap" }) } },
		{ "Den_Decor_Lantern", 300, { c(0.3, 4, 0, 0, 0, COL.dark), b(1, 1.4, 1, 0, 4, 0, COL.yellow, { neon = true }) } },
		{ "Den_Decor_Rug", 300, { c(8, 0.1, 0, 0, 0, COL.purple) } },
		{ "Den_Decor_Flowerpot", 300, { c(1.6, 1.4, 0, 0, 0, COL.brick), s(1.8, 0, 1.4, 0, COL.pink, { n = "Flowers" }) } },
	} },
	{ "Kit_Traps", {
		{ "Trap_BananaPeel", 200, { b(1.6, 0.2, 0.6, 0, 0, 0, COL.yellow), b(1.6, 0.2, 0.6, 0, 0, 0, COL.yellow, { r = 60 }), b(1.6, 0.2, 0.6, 0, 0, 0, COL.yellow, { r = 120 }) } },
		{ "Trap_StickyHoney", 300, { c(3.2, 0.15, 0, 0, 0, COL.honey, { n = "Puddle" }), c(1.2, 1.4, 1.4, 0, 0.8, COL.brown, { n = "Pot" }) } },
		{ "Trap_Sprinkler", 600, { c(1.4, 0.6, 0, 0, 0, COL.green), c(0.4, 1.4, 0, 0.6, 0, COL.gray), s(0.8, 0, 1.8, 0, COL.cyan, { n = "Head" }) } },
		{ "Trap_AlarmSqueaker", 300, { b(1.2, 0.8, 1.2, 0, 0, 0, COL.red), s(0.8, 0, 0.8, 0, COL.yellow, { n = "Bulb" }) } },
	} },
	{ "Kit_Props", {
		{ "snack_roll", 200, { hc(1.8, 1.1, 0, 0, 0, COL.bread) } },
		{ "snack_donut", 200, { c(1.6, 0.6, 0, 0, 0, COL.bread), c(1.5, 0.15, 0, 0.6, 0, COL.pink, { n = "Icing" }) } },
		{ "snack_cookie_choc", 200, { c(1.5, 0.3, 0, 0, 0, COL.bread), s(0.3, -0.3, 0.2, 0.2, COL.choc), s(0.3, 0.35, 0.2, -0.1, COL.choc) } },
		{ "snack_pretzel", 200, { b(1.6, 0.35, 0.35, 0, 0, 0.5, COL.bread), b(0.35, 0.35, 1.4, -0.6, 0, -0.1, COL.bread), b(0.35, 0.35, 1.4, 0.6, 0, -0.1, COL.bread) } },
		{ "snack_gummy", 200, { b(0.8, 0.9, 0.5, 0, 0, 0, COL.green, { tr = 0.2 }), s(0.6, 0, 0.8, 0, COL.green, { tr = 0.2, n = "Head" }) } },
		{ "snack_corndog", 200, { c(0.15, 0.9, 0, 0, 0, COL.wood, { n = "Stick" }), c(0.6, 1.8, 0, 0.8, 0, COL.bread) } },
		{ "snack_cake_slice", 400, { w(1.4, 1.6, 2.0, 0, 0, 0, COL.cream), w(1.4, 0.3, 2.0, 0, 1.6, 0, COL.pink, { n = "Frosting" }), s(0.4, 0, 1.6, 0.6, COL.red, { n = "Cherry" }) } },
		{ "snack_candy_apple", 400, { s(1.6, 0, 0, 0, COL.red), c(0.15, 1.0, 0, 1.5, 0, COL.wood, { n = "Stick" }) } },
		{ "snack_taco", 400, { hc(2.0, 1.4, 0, 0, 0, COL.yellow, { n = "Shell" }), b(1.8, 0.4, 0.5, 0, 1.1, 0, COL.green, { n = "Filling" }) } },
		{ "snack_cupcake_tower", 400, { c(2.2, 0.6, 0, 0, 0, COL.white), c(1.7, 0.6, 0, 0.6, 0, COL.white), c(1.2, 0.6, 0, 1.2, 0, COL.white), s(0.9, -0.6, 0.6, 0, COL.pink), s(0.9, 0.6, 0.6, 0, COL.cyan), s(1.0, 0, 1.8, 0, COL.purple) } },
		{ "snack_lollipop_giant", 800, { c(0.25, 3, 0, 0, 0, COL.white, { n = "Stick" }), hc(0.4, 2.6, 0, 2.6, 0, COL.pink, { r = 90, n = "Disc" }) } },
		{ "snack_cheese_wheel", 800, { c(2.6, 1.2, 0, 0, 0, COL.cheese), w(1.3, 1.2, 1.3, 1.6, 0, 0, COL.cheese, { n = "Wedge" }) } },
		{ "snack_sundae_triple", 800, { c(1.6, 1.0, 0, 0, 0, COL.cyan, { tr = 0.3, n = "Cup" }), s(1.1, -0.45, 1.0, 0, COL.pink), s(1.1, 0.45, 1.0, 0, COL.cream), s(1.1, 0, 1.8, 0, COL.choc), s(0.4, 0, 2.85, 0, COL.red, { n = "Cherry" }) } },
		{ "snack_golden_pie", 1200, { c(2.4, 0.8, 0, 0, 0, COL.gold), c(2.6, 0.15, 0, 0.8, 0, COL.gold, { n = "Crust" }) } },
		{ "snack_golden_cheese", 1200, { w(1.8, 1.6, 2.6, 0, 0, 0, COL.gold) } },
		{ "snack_golden_burger", 1200, { c(2.4, 0.7, 0, 0, 0, COL.gold, { n = "BunBottom" }), c(2.5, 0.5, 0, 0.7, 0, COL.choc, { n = "Patty" }), b(2.4, 0.12, 2.4, 0, 1.2, 0, COL.cheese, { n = "Cheese" }), c(2.4, 0.9, 0, 1.32, 0, COL.gold, { n = "BunTop" }) } },
		{ "HeadStack_Sack", 600, { s(3.2, 0, 0, 0, COL.wood, { n = "Sack" }), c(0.8, 0.6, 0, 3.0, 0, COL.brown, { n = "Knot" }) } },
		{ "Ranger_Hat", 400, { c(3, 0.25, 0, 0, 0, COL.brown, { n = "Brim" }), c(1.8, 1.2, 0, 0.25, 0, COL.brown, { n = "Crown" }), c(1.85, 0.25, 0, 0.35, 0, COL.green, { n = "Band" }) } },
		{ "Ranger_Vest", 600, { b(2.4, 2.1, 1.6, 0, 0, 0, COL.green), b(0.5, 0.5, 0.1, 0.6, 1.3, -0.85, COL.gold, { n = "Badge" }) } },
		{ "Ranger_ButterflyNet", 500, { c(0.25, 5, 0, 0, 0, COL.wood, { n = "Handle" }), c(2.4, 0.2, 0, 5, 0, COL.white, { n = "Hoop" }), s(2.2, 0, 4.2, 0, COL.white, { tr = 0.5, n = "Mesh" }) } },
		{ "Ranger_BubbleWand", 300, { c(0.2, 2.5, 0, 0, 0, COL.blue, { n = "Handle" }), hc(0.15, 1.2, 0, 2.5, 0, COL.cyan, { r = 90, n = "Hoop" }) } },
		{ "Ranger_Whistle", 100, { b(0.8, 0.4, 0.4, 0, 0, 0, COL.gold), c(0.4, 0.3, 0.3, 0.4, 0, COL.gold) } },
		{ "Bubble", 300, { s(6, 0, 0, 0, COL.cyan, { tr = 0.55, n = "Sphere" }), c(6.2, 0.2, 0, 2.9, 0, COL.white, { tr = 0.3, n = "Rim" }) } },
		{ "Pen_BouncyCell", 3000, { b(28, 1, 28, 0, 0, 0, COL.pink, { n = "Floor" }), b(28, 14, 1, 0, 1, -13.5, COL.pink), b(28, 14, 1, 0, 1, 13.5, COL.pink), b(1, 14, 26, -13.5, 1, 0, COL.pink), b(1, 14, 26, 13.5, 1, 0, COL.pink), b(28, 1, 28, 0, 15, 0, COL.pink, { tr = 0.6, n = "Roof" }) } },
		{ "Ride_BottleCapBoard", 800, { c(4, 0.5, 0, 0.4, 0, COL.red, { n = "Cap" }), hc(0.4, 0.8, -1.2, 0, 0, COL.dark, { r = 90 }), hc(0.4, 0.8, 1.2, 0, 0, COL.dark, { r = 90 }) } },
		{ "Ride_LidRacer", 1500, { c(5, 0.6, 0, 0.6, 0, COL.gray, { n = "Lid" }), b(1.6, 1.4, 1.6, 0, 1.2, 0.8, COL.red, { n = "Seat" }), hc(0.6, 1.2, -2, 0, -1.6, COL.dark, { r = 90 }), hc(0.6, 1.2, 2, 0, -1.6, COL.dark, { r = 90 }), hc(0.6, 1.2, -2, 0, 1.6, COL.dark, { r = 90 }), hc(0.6, 1.2, 2, 0, 1.6, COL.dark, { r = 90 }) } },
		{ "Ride_TeacupKart", 1500, { c(4, 2.5, 0, 0.5, 0, COL.cream, { n = "Cup" }), b(0.5, 1.4, 1.4, 2.2, 1.2, 0, COL.cream, { n = "Handle" }), c(4.6, 0.5, 0, 0, 0, COL.cyan, { n = "Saucer" }) } },
		{ "Ride_PineconeScooter", 1200, { b(1.2, 0.3, 4, 0, 0.6, 0, COL.brown, { n = "Deck" }), c(0.3, 3, 0, 0.9, -1.8, COL.dark, { n = "Stem" }), s(2.4, 0, 0.9, 1.6, COL.dbrown, { n = "Pinecone" }), hc(0.4, 0.8, 0, 0, -1.6, COL.dark, { r = 90 }), hc(0.4, 0.8, 0, 0, 1.6, COL.dark, { r = 90 }) } },
	} },
	{ "Characters", {
		{ "Critter_Raccoon", 4000, critter(COL.fur, COL.light, raccoonTail) },
		{ "Critter_Possum", 4000, critter(RGB(200, 200, 205), COL.white, { b(0.3, 0.3, 2.6, 0, 1.6, 2.0, COL.pink, { n = "Tail" }), b(0.3, 0.8, 0.3, 0, 1.6, 3.3, COL.pink, { n = "TailCurl" }) }) },
		{ "Critter_Squirrel", 4000, critter(COL.orange, COL.cream, { b(1.6, 3.4, 1.2, 0, 1.8, 1.4, COL.orange, { n = "Tail" }), b(1.4, 1.0, 1.0, 0, 4.6, 1.9, COL.cream, { n = "TailTuft" }) }) },
		{ "Critter_Hedgehog", 4000, critter(COL.brown, COL.cream, { b(2.8, 3.2, 1.2, 0, 1.8, 1.1, COL.dbrown, { n = "Spines" }), b(2.6, 0.8, 1.6, 0, 5.3, 0.4, COL.dbrown, { n = "HeadSpines" }) }) },
		{ "NPC_Bumble_Badger", 4000, critter(COL.dark, COL.light, { b(0.6, 0.15, 2.05, 0, 5.5, 0, COL.white, { n = "Stripe" }), c(3, 0.25, 0, 5.7, 0, COL.brown, { n = "HatBrim" }), c(1.8, 1.0, 0, 5.95, 0, COL.brown, { n = "HatCrown" }) }, 1.1) },
	} },
}

------------------------------------------------------------------------------------------------
local old = WS:FindFirstChild("KitLibrary")
while old do
	old:Destroy()
	old = WS:FindFirstChild("KitLibrary")
end
local root = Instance.new("Folder")
root.Name = "KitLibrary"
root.Parent = WS
local gridFolder = Instance.new("Folder")
gridFolder.Name = "_Grid"
gridFolder.Parent = root

local function newPart(className, name, parent)
	local p = Instance.new(className)
	p.Name = name
	p.Anchored = true
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.CanTouch = false
	p.Parent = parent
	stats.parts += 1
	return p
end

local function label(part, text)
	local g = Instance.new("SurfaceGui")
	g.Face = Enum.NormalId.Top
	try(g, "SizingMode", function() return Enum.SurfaceGuiSizingMode.PixelsPerStud end)
	try(g, "PixelsPerStud", 25)
	try(g, "LightInfluence", 0)
	g.Parent = part
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.TextScaled = true
	t.Font = Enum.Font.FredokaOne
	t.TextColor3 = Color3.new(1, 1, 1)
	t.Text = text
	t.Parent = g
end

local function extents(p) -- half extents on X/Z after optional 90-degree Y rotation
	local t, sx, sy, sz, o = p[1], p[2], p[3], p[4], p[9] or {}
	local ex, ez = sx / 2, sz / 2
	if t == "h" then ex, ez = sx / 2, sy / 2 end
	if o.r and (o.r % 180) ~= 0 then
		local m = math.max(ex, ez) -- conservative for any non-axis rotation
		if o.r % 90 == 0 then ex, ez = ez, ex else ex, ez = m, m end
	end
	return ex, ez
end

local function buildPart(model, p, origin, index)
	local t, sx, sy, sz, x, y, z, col, o = table.unpack(p)
	o = o or {}
	local part = newPart(t == "w" and "WedgePart" or "Part", o.n or ("P%02d"):format(index), model)
	local rot = CFrame.Angles(0, math.rad(o.r or 0), 0)
	local centre = origin + V3(x, y + sy / 2, z)
	if t == "c" then
		part.Shape = Enum.PartType.Cylinder
		part.Size = V3(sy, sx, sx)
		part.CFrame = CF(centre) * rot * CFrame.Angles(0, 0, math.rad(90))
	elseif t == "h" then
		part.Shape = Enum.PartType.Cylinder
		part.Size = V3(sx, sy, sy)
		part.CFrame = CF(centre) * rot
	elseif t == "s" then
		part.Shape = Enum.PartType.Ball
		part.Size = V3(sx, sx, sx)
		part.CFrame = CF(centre) * rot
	else
		part.Size = V3(sx, sy, sz)
		part.CFrame = CF(centre) * rot
	end
	part.Color = typeof(col) == "Color3" and col or COL.gray
	if o.tr then part.Transparency = o.tr end
	if o.neon then part.Material = Enum.Material.Neon end
	return part
end

local GAP, LABEL_D = 6, 6
local rowZ, assetCount = 0, 0
for _, kit in ipairs(KITS) do
	local kitName, assets = kit[1], kit[2]
	local folder = Instance.new("Folder")
	folder.Name = kitName
	folder.Parent = root
	-- measure
	local cells, rowDepth = {}, 0
	for _, a in ipairs(assets) do
		local minX, maxX, minZ, maxZ = math.huge, -math.huge, math.huge, -math.huge
		for _, p in ipairs(a[3]) do
			local ex, ez = extents(p)
			minX, maxX = math.min(minX, p[5] - ex), math.max(maxX, p[5] + ex)
			minZ, maxZ = math.min(minZ, p[7] - ez), math.max(maxZ, p[7] + ez)
		end
		local cw, cd = math.max(maxX - minX, 6) + GAP, math.max(maxZ - minZ, 6) + GAP
		table.insert(cells, { a = a, cw = cw, midX = (minX + maxX) / 2, midZ = (minZ + maxZ) / 2 })
		rowDepth = math.max(rowDepth, cd)
	end
	-- row header
	local header = newPart("Part", "RowHeader_" .. kitName, gridFolder)
	header.Size = V3(24, 0.4, rowDepth + LABEL_D)
	header.CFrame = CF(-16, -0.2, rowZ + (rowDepth + LABEL_D) / 2)
	header.Color = COL.purple
	label(header, kitName)
	-- place
	local x = 0
	for _, cell in ipairs(cells) do
		local a = cell.a
		local cx, cz = x + cell.cw / 2, rowZ + LABEL_D + rowDepth / 2
		local plate = newPart("Part", "Plate_" .. a[1], gridFolder)
		plate.Size = V3(cell.cw - 1, 0.4, rowDepth - 1)
		plate.CFrame = CF(cx, -0.2, cz)
		plate.Color = RGB(200, 200, 210)
		local tagPlate = newPart("Part", "Label_" .. a[1], gridFolder)
		tagPlate.Size = V3(cell.cw - 1, 0.4, LABEL_D - 1)
		tagPlate.CFrame = CF(cx, -0.2, rowZ + LABEL_D / 2)
		tagPlate.Color = COL.plate
		label(tagPlate, ("%s\n<= %d tris"):format(a[1], a[2]))
		local m = Instance.new("Model")
		m.Name = a[1]
		m:SetAttribute("TriBudget", a[2])
		m:SetAttribute("Kit", kitName)
		local origin = V3(cx - cell.midX, 0, cz - cell.midZ)
		for i, p in ipairs(a[3]) do
			local part = buildPart(m, p, origin, i)
			if i == 1 then m.PrimaryPart = part end
		end
		m.Parent = folder
		stats.models += 1
		assetCount += 1
		x += cell.cw
	end
	rowZ += LABEL_D + rowDepth + 10
end

print(("[CSH KitLibrary] built %d asset models in %d kits, %d parts (incl. grid plates), %d property warnings"):format(
	assetCount, #KITS, stats.parts, stats.warnings))
for _, kit in ipairs(KITS) do
	print(("  %-13s %2d assets"):format(kit[1], #kit[2]))
end
