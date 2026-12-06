--!nocheck
-- PlaceCandyCo_TruckAlley.luau
-- Places Sugarplum Corner Candy Co. (exterior + interior) and Food Truck Alley (lot, 4 trucks on one shared
-- chassis mesh, crates, HideSpot bins) from their uploaded Model assets, adds collision boxes from the Blender
-- *_Collision.json files, and parks the v0.3 graybox shell parts.
--
-- Usage (Studio command bar / MCP execute_luau), with the 10 assets already inserted (insert_asset) under ROOT:
--   MODE = "gameplay": ROOT = workspace.StaticGeometry, pivots from the artist, collision + parking.
--   MODE = "showroom": ROOT = workspace.Showroom.Kit_Buildings in the asset place, pivots next to the bakery, no collision.
--
-- Why it does not just "rotate by RightVector": the 3D importer centres every model on its own bounding box and
-- applies the same arbitrary yaw (here ~231 deg = 51.5 deg + 180). So exterior and interior lose their shared origin.
-- LOCAL below holds each MeshPart's bounding-box centre in the FBX/pivot frame (Roblox axes, studs), read from the
-- FBX with headless Blender. One anchor part per model is snapped to pivotCF * LOCAL * Rpi (Rpi = the importer's 180
-- flip of the part frame, verified on 3 multi-part models: residual < 0.11 stud) and the rest of the model follows
-- with the same rigid transform, so intra-model offsets stay exact.

local MODE = MODE or "gameplay"

local Rpi = CFrame.Angles(0, math.pi, 0)
local LOCAL = {
	bld_sugarplum_candy_co_PlasterCream = Vector3.new(-3.8, 22.6, -3.9),
	bld_sugarplum_candy_co_Sign = Vector3.new(0, 37.0, -29.9),
	bld_sugarplum_candy_co_StuccoMint = Vector3.new(-3.7, 22.1, -3.7),
	bld_sugarplum_candy_co_StuccoPink = Vector3.new(-2.3, 22.5, -2.3),
	bld_sugarplum_candy_co_Trim = Vector3.new(-1.9, 25.6, -1.9),
	bld_sugarplum_candy_co_Int_PlasterCream = Vector3.new(0, 7.5, 0),
	bld_sugarplum_candy_co_Int_Tile = Vector3.new(0, 0, 0),
	bld_sugarplum_candy_co_Int_Trim = Vector3.new(0, 7.5, 0),
	bld_food_truck_alley_Brick = Vector3.new(0, 6.0, 0),
	bld_food_truck_alley_Bulbs = Vector3.new(0.1, 15.6, 0),
	bld_food_truck_alley_Paint = Vector3.new(17.5, 9.1, 1.4),
	bld_food_truck_alley_PlasterCream = Vector3.new(0, 8.9, 0),
	bld_food_truck_alley_Sign = Vector3.new(30.0, 14.9, 80.3),
	bld_food_truck_alley_Trim = Vector3.new(0, 13.2, 0.3),
	ftruck_chassis_Paint = Vector3.new(0, 4.3, 0),
	ftruck_taco_Paint = Vector3.new(-2.6, 7.7, 1.3),
	ftruck_taco_Sign = Vector3.new(-5.4, 11.7, 4.2),
	ftruck_pretzel_Paint = Vector3.new(-2.6, 8.6, 1.3),
	ftruck_pretzel_Sign = Vector3.new(-5.4, 11.7, 4.2),
	ftruck_icecream_Paint = Vector3.new(-2.6, 8.6, 1.3),
	ftruck_icecream_Sign = Vector3.new(-5.4, 11.7, 4.2),
	ftruck_burger_Paint = Vector3.new(-2.6, 7.7, 1.3),
	ftruck_burger_Sign = Vector3.new(-5.4, 11.7, 4.2),
	prop_alley_crate_Trim = Vector3.new(0, 2.0, 0),
	prop_alley_bin_Paint = Vector3.new(0, 2.6, 0),
}
-- anchor part per model (floor / base part)
local ANCHOR = {
	bld_sugarplum_candy_co = "bld_sugarplum_candy_co_StuccoPink",
	bld_sugarplum_candy_co_Interior = "bld_sugarplum_candy_co_Int_Tile",
	bld_food_truck_alley = "bld_food_truck_alley_Brick",
	ftruck_chassis = "ftruck_chassis_Paint",
	ftruck_taco = "ftruck_taco_Paint",
	ftruck_pretzel = "ftruck_pretzel_Paint",
	ftruck_icecream = "ftruck_icecream_Paint",
	ftruck_burger = "ftruck_burger_Paint",
	prop_alley_crate = "prop_alley_crate_Trim",
	prop_alley_bin = "prop_alley_bin_Paint",
}

-- Layout (bld_food_truck_alley_Layout.json), gameplay world coords; lot pivot (600, 0.5, -104)
local LOT = Vector3.new(600, 0.5, -104)
local TRUCKS = {
	{ "ftruck_taco", "Truck1", Vector3.new(564, 0.5, -144), 0 },
	{ "ftruck_pretzel", "Truck2", Vector3.new(640, 0.5, -140), -90 },
	{ "ftruck_icecream", "Truck3", Vector3.new(560, 0.5, -68), 90 },
	{ "ftruck_burger", "Truck4", Vector3.new(636, 0.5, -64), 180 },
}
local CRATES = {
	{ Vector3.new(538, 0.5, -176), 0 }, { Vector3.new(542, 0.5, -176), 10 }, { Vector3.new(540, 4.5, -176), -8 },
	{ Vector3.new(654, 0.5, -32), 0 }, { Vector3.new(658.2, 0.5, -32.4), -12 }, { Vector3.new(656, 4.5, -32), 6 },
	{ Vector3.new(528, 0.5, -80), 0 }, { Vector3.new(528, 0.5, -84.6), 7 },
	{ Vector3.new(672, 0.5, -130), 0 }, { Vector3.new(672, 4.5, -130), 12 },
}
local BINS = { { Vector3.new(530, 0.5, -174), 0 }, { Vector3.new(670, 0.5, -34), 30 }, { Vector3.new(670, 0.5, -174), -20 } }

-- Collision JSON boxes {name, sx, sy, sz, ox, oy, oz}
local CANDY_BOXES = {
	{"Floor",80,0.53,64,0,-0.235,0}, {"WallN_0",56,15,2,12,7.5,-31}, {"LintelN_0",8,5,2,-20,12.5,-31},
	{"WallN_end",16,15,2,-32,7.5,-31}, {"WallW_0",2,15,28,-39,7.5,-18}, {"LintelW_0",2,5,8,-39,12.5,0},
	{"WallW_end",2,15,28,-39,7.5,18}, {"WallE_0",2,15,18,39,7.5,23}, {"LintelE_0",2,5,8,39,12.5,10},
	{"WallE_end",2,15,38,39,7.5,-13}, {"WallS_0",56,15,2,-12,7.5,31}, {"LintelS_0",8,5,2,20,12.5,31},
	{"WallS_end",16,15,2,32,7.5,31}, {"UpperMass",80,13,64,0,21.5,0}, {"ParapetS",80,4.8,0.6,0,30.4,31.7},
	{"ParapetN",80,4.8,0.6,0,30.4,-31.7}, {"ParapetW",0.6,4.8,62.8,-39.7,30.4,0}, {"ParapetE",0.6,4.8,62.8,39.7,30.4,0},
	{"TowerA",14.8,41,5,-40,20.5,-32.5}, {"TowerB",5,41,14.8,-40.5,20.5,-32}, {"TowerC",7.66,41,11.32,-41.83,20.5,-32},
	{"TowerD",3.66,41,7.66,-36.17,20.5,-33.83}, {"Counter",22.6,3.5,4.6,22,1.75,18},
	{"RoofBulkhead",8.5,7.45,6.5,22,31.725,-19}, {"RoofSign",35,13.1,1.5,0,34.55,-29.65},
}
local ALLEY_BOXES = {
	{"WallS_0",106,12,2,-27,6,79}, {"LintelS_0",8,2,2,30,11,79}, {"WallS_end",46,12,2,57,6,79},
	{"WallN_0",106,12,2,27,6,-79}, {"LintelN_0",8,2,2,-30,11,-79}, {"WallN_end",46,12,2,-57,6,-79},
	{"WallW_0",2,12,76,-79,6,-42}, {"LintelW_0",2,2,8,-79,11,0}, {"WallW_end",2,12,76,-79,6,42},
	{"WallE_0",2,12,76,79,6,42}, {"LintelE_0",2,2,8,79,11,0}, {"WallE_end",2,12,76,79,6,-42},
	{"Truck1",24,11,10,-36,5.5,-40}, {"Truck2",10,11,24,40,5.5,-36}, {"Truck3",10,11,24,-40,5.5,36},
	{"Truck4",24,11,10,36,5.5,40}, {"Crate_1",4,8,4,-62,4,-72}, {"Crate_2",4.634,8,4.634,-58,4,-72},
	{"Crate_4",4,8,4,54,4,72}, {"Crate_5",4.744,8,4.744,58.2,4,71.6}, {"Crate_7",4,4,4,-72,2,24},
	{"Crate_8",4.458,4,4.458,-72,2,19.4}, {"Crate_9",4,8,4,72,4,-26},
}

local ROOT, CANDY_PIVOT, ALLEY_PIVOT
if MODE == "showroom" then
	ROOT = workspace.Showroom.Kit_Buildings
	CANDY_PIVOT = Vector3.new(290, 0, -200)
	ALLEY_PIVOT = Vector3.new(440, 0, -200)
else
	ROOT = workspace.StaticGeometry
	CANDY_PIVOT = Vector3.new(392, 0.5, 96)
	ALLEY_PIVOT = LOT
end
local function lotToWorld(p) return ALLEY_PIVOT + (p - LOT) end
local function yawCF(pos, deg) return CFrame.new(pos) * CFrame.Angles(0, math.rad(deg), 0) end

local function placeModel(model, pivotCF)
	local a = model:FindFirstChild(ANCHOR[model.Name], true)
	assert(a, "anchor missing in " .. model.Name)
	local T = (pivotCF * CFrame.new(LOCAL[a.Name]) * Rpi) * a.CFrame:Inverse()
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") then p.Anchored = true; p.CFrame = T * p.CFrame end
	end
	model.WorldPivot = pivotCF
end

local SS = game:GetService("ServerStorage")
local function pendFolder(name)
	local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	pend.Name = "PendingAssets"; pend.Parent = SS
	local f = pend:FindFirstChild(name) or Instance.new("Folder")
	f.Name = name; f.Parent = pend
	return f
end

local CHS = game:GetService("ChangeHistoryService")
local rec = CHS:TryBeginRecording("Place Candy Co + Food Truck Alley (" .. MODE .. ")")
local log = {}

local candy, candyInt, alley = ROOT.bld_sugarplum_candy_co, ROOT.bld_sugarplum_candy_co_Interior, ROOT.bld_food_truck_alley

-- 1. textures: clone SurfaceAppearances by material family onto untextured parts; bulbs -> Neon
local SRC = {
	PlasterCream = candy.bld_sugarplum_candy_co_PlasterCream:FindFirstChildOfClass("SurfaceAppearance"),
	Trim = candy.bld_sugarplum_candy_co_Trim:FindFirstChildOfClass("SurfaceAppearance"),
	Tile = candy.bld_sugarplum_candy_co_StuccoMint:FindFirstChildOfClass("SurfaceAppearance"), -- tile maps never uploaded; same stand-in as the bakery
	Paint = alley.bld_food_truck_alley_Paint:FindFirstChildOfClass("SurfaceAppearance"),
	Sign = alley.bld_food_truck_alley_Sign:FindFirstChildOfClass("SurfaceAppearance"), -- Trim atlas
}
local bulbs = alley.bld_food_truck_alley_Bulbs
local bsa = bulbs:FindFirstChildOfClass("SurfaceAppearance")
if bsa then bsa.Name = "Bulbs_SurfaceAppearance"; bsa.Parent = pendFolder("RemovedSurfaceAppearances") end
bulbs.Material = Enum.Material.Neon; bulbs.Color = Color3.fromRGB(255, 214, 140)
local texModels = { candyInt }
for _, n in { "ftruck_chassis", "ftruck_taco", "ftruck_pretzel", "ftruck_icecream", "ftruck_burger", "prop_alley_crate", "prop_alley_bin" } do
	table.insert(texModels, ROOT[n])
end
for _, m in texModels do
	for _, p in m:GetDescendants() do
		if p:IsA("MeshPart") and not p:FindFirstChildOfClass("SurfaceAppearance") then
			local fam = p.Name:match("_(%a+)$")
			if SRC[fam] then SRC[fam]:Clone().Parent = p; table.insert(log, "SA " .. fam .. " -> " .. p.Name) end
		end
	end
end

-- 2. buildings
local candyCF = CFrame.new(CANDY_PIVOT)
placeModel(candy, candyCF); placeModel(candyInt, candyCF)
placeModel(alley, CFrame.new(ALLEY_PIVOT))

-- 3. trucks: one chassis model cloned per truck (same mesh -> instanced), body per truck
local trucks = ROOT:FindFirstChild("FoodTruckAlley_Trucks") or Instance.new("Folder")
trucks.Name = "FoodTruckAlley_Trucks"; trucks.Parent = ROOT
local chassisTemplate = ROOT.ftruck_chassis
for i, t in TRUCKS do
	local id, gb, pos, yaw = t[1], t[2], t[3], t[4]
	local cf = yawCF(lotToWorld(pos), yaw)
	local truck = Instance.new("Model"); truck.Name = id .. "_" .. gb; truck.Parent = trucks
	local body = ROOT[id]; body.Parent = truck; placeModel(body, cf)
	local ch = (i == 1) and chassisTemplate or chassisTemplate:Clone()
	ch.Parent = truck; placeModel(ch, cf)
	truck.WorldPivot = cf
end
-- 4. crates + bins (clones of the single inserted model)
local props = ROOT:FindFirstChild("FoodTruckAlley_Props") or Instance.new("Folder")
props.Name = "FoodTruckAlley_Props"; props.Parent = ROOT
local crateT, binT = ROOT.prop_alley_crate, ROOT.prop_alley_bin
for i, c in CRATES do
	local m = (i == 1) and crateT or crateT:Clone(); m.Parent = props; placeModel(m, yawCF(lotToWorld(c[1]), c[2]))
	m:SetAttribute("LayoutIndex", i)
end
for i, b in BINS do
	local m = (i == 1) and binT or binT:Clone(); m.Parent = props; placeModel(m, yawCF(lotToWorld(b[1]), b[2]))
	m:SetAttribute("HideSpot", true); m:SetAttribute("LayoutIndex", i)
end

local allModels = { candy, candyInt, alley, trucks, props }

if MODE == "gameplay" then
	-- 5. collision boxes, MeshParts non-colliding, atomic streaming
	local function boxes(model, list, pivot)
		local old = model:FindFirstChild("Collision"); if old then old.Parent = pendFolder("OldCollision") end
		local col = Instance.new("Folder"); col.Name = "Collision"
		for _, b in list do
			local p = Instance.new("Part"); p.Name = b[1]; p.Anchored = true; p.Transparency = 1
			p.CanCollide = true; p.CanQuery = true; p.CanTouch = false; p.CastShadow = false
			p.Size = Vector3.new(b[2], b[3], b[4]); p.CFrame = CFrame.new(pivot + Vector3.new(b[5], b[6], b[7])); p.Parent = col
		end
		col.Parent = model
	end
	boxes(candy, CANDY_BOXES, CANDY_PIVOT)
	boxes(alley, ALLEY_BOXES, ALLEY_PIVOT) -- includes the 4 truck boxes and crate stacks
	for _, m in allModels do
		for _, p in m:GetDescendants() do
			if p:IsA("MeshPart") then
				p.CanCollide = false; p.CanTouch = false; p.CanQuery = false
				pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end)
			end
		end
	end
	for _, m in { candy, candyInt, alley } do pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end) end
	for _, m in trucks:GetChildren() do pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end) end

	-- 6. park the v0.3 gray shells (nothing deleted)
	local HZ = workspace.Interactables.HeistZones
	local parkC, parkT = pendFolder("GrayboxCandyShell"), pendFolder("GrayboxTrucksShell")
	local moved = {}
	for _, p in HZ.zone_candy.Geometry:GetChildren() do
		local n = p.Name
		if n:match("^Wall") or n:match("^Lintel") or n == "ZoneSign" then p.Parent = parkC; table.insert(moved, "candy." .. n) end
	end
	for _, p in HZ.zone_trucks.Geometry:GetChildren() do
		local n = p.Name
		if n:match("^Wall") or n:match("^Lintel") or n == "ZoneSign" or n:match("^Truck%d$") then p.Parent = parkT; table.insert(moved, "trucks." .. n) end
	end
	table.insert(log, "parked: " .. table.concat(moved, ", "))
end

if rec then CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit) end
return table.concat(log, "\n")
