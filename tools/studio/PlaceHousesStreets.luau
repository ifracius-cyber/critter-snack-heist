--!nocheck
-- PlaceHousesStreets.luau  (world-builder, 2026-12-06)
-- Replaces the Crumbton graybox houses, lamps, trees, loop planters and benches with the Blender kit from
-- assets/blender/build_houses_streets.py (out/fbx/crumbton_houses_streets/), adds palms along Gate St / Middle St /
-- Market St, traffic lights at Gate x Middle and Gate x Market, hydrants, and bin visuals for the town HideSpot bins.
-- Same method as PlaceRangerHQ_Plaza.luau / PlaceCandyCo_TruckAlley.luau:
--   * one inserted Model per mesh (insert_asset) under ServerStorage._IncomingHouses, cloned per placement
--   * placement from _PartCentres.json: an anchor MeshPart is snapped to pivotCF * LOCAL * Rpi (the importer's 180 flip)
--   * invisible collision boxes from _Collision.json (houses) and one proxy per prop (Layout); MeshParts never collide
--   * SurfaceAppearances cloned from the shared maps already in the place (no new texture uploads, except the palm atlas)
--   * nothing is deleted: replaced graybox parts go to ServerStorage.PendingAssets.<Name>
--
-- Asset ids (assets/asset_ids.json): bld_house_a 106751659229384, bld_house_b 119914149162404, bld_house_c 128084228921433,
--   prop_street_lamp 126897707076882, prop_traffic_light 90486726768363, prop_palm 102998599465790 (palm atlas image 107702292423352),
--   prop_hydrant 112415874450799, prop_street_bin 81174535244950, prop_loop_planter 77820640164702; bench = prop_plaza_bench (reused).
-- MODE "gameplay" (default) or "showroom" (asset place: one of each in a row, no collision / parking).

local MODE = MODE or "gameplay"
local Rpi = CFrame.Angles(0, math.pi, 0)
local SS = game:GetService("ServerStorage")
local IN = SS:WaitForChild("_IncomingHouses")

-- _PartCentres.json: anchor MeshPart centre in the asset's pivot frame (Roblox axes) + a second part for the residual check
local LOCAL = {
	bld_house_a_Walls = Vector3.new(0, 14.1, -3), bld_house_b_Walls = Vector3.new(0, 11.6, -3), bld_house_c_Walls = Vector3.new(0, 13.8, -0.5),
	prop_street_lamp_Trim = Vector3.new(0, 6.765, 1.437), prop_traffic_light_Paint = Vector3.new(-3.762, 7.75, -0.25),
	prop_palm_Palm = Vector3.new(1.604, 9.225, 0.773), prop_hydrant_Paint = Vector3.new(0, 1.31, 0.07),
	prop_street_bin_Paint = Vector3.new(0, 2.525, 0.04), prop_loop_planter_Trim = Vector3.new(0, 2.3, 0),
	prop_plaza_bench_Trim = Vector3.new(0, 1.862, -0.036),
}
local CHECK = {
	bld_house_a_Trim = Vector3.new(0, 15.8, 0), bld_house_b_Trim = Vector3.new(0, 10, 0.775), bld_house_b_Paint = Vector3.new(0, 17.5, -0.3),
	bld_house_c_Trim = Vector3.new(-0.31, 17, -0.225), bld_house_c_PlasterCream = Vector3.new(0, 14.4, 0),
}
local ANCHOR = {
	bld_house_a = "bld_house_a_Walls", bld_house_b = "bld_house_b_Walls", bld_house_c = "bld_house_c_Walls",
	prop_street_lamp = "prop_street_lamp_Trim", prop_traffic_light = "prop_traffic_light_Paint", prop_palm = "prop_palm_Palm",
	prop_hydrant = "prop_hydrant_Paint", prop_street_bin = "prop_street_bin_Paint", prop_loop_planter = "prop_loop_planter_Trim",
	prop_plaza_bench = "prop_plaza_bench_Trim",
}
-- _Collision.json (houses): {name, sx, sy, sz, ox, oy, oz} in the house pivot frame (front/porch on local +Z)
local HOUSE_BOXES = {
	bld_house_a = { {"Body",36,26.8,30,0,13.4,-3}, {"Porch",14.8,0.6,6,0,0.3,15}, {"ColumnW",1.2,9.85,1.2,-6.2,5.525,17.2}, {"ColumnE",1.2,9.85,1.2,6.2,5.525,17.2} },
	bld_house_b = { {"Body",36,29,30,0,14.5,-3}, {"Porch",36,0.8,6,0,0.4,15}, {"RailW",11.7,2.9,0.8,-12.15,2.25,17.6}, {"RailE",11.7,2.9,0.8,12.15,2.25,17.6},
		{"Post1",0.6,9.6,0.6,-17.4,5.6,17.5}, {"Post2",0.6,9.6,0.6,-6,5.6,17.5}, {"Post3",0.6,9.6,0.6,6,5.6,17.5}, {"Post4",0.6,9.6,0.6,17.4,5.6,17.5} },
	bld_house_c = { {"Body",36,26.8,30,0,13.4,-3}, {"Bay",10,26.8,5,-13,13.4,14.5}, {"Stoop",12,0.6,6,8.5,0.3,15} },
}
local PROXY = { -- prop collision proxies (Layout prop_proxy_size); bins use the HideSpot Body as collider
	prop_street_lamp = Vector3.new(1.4, 12, 1.4), prop_traffic_light = Vector3.new(1.2, 15, 1.2), prop_palm = Vector3.new(1.6, 12, 1.6),
	prop_hydrant = Vector3.new(1.3, 2.6, 1.3), prop_loop_planter = Vector3.new(12, 4, 12), prop_plaza_bench = Vector3.new(5.2, 3.8, 2),
}
local LAMP_LIGHT = Vector3.new(0, 11.2, 2.8)
local PALM_IMAGE = "rbxassetid://107702292423352"
local GROUP = { prop_street_lamp = "Lamps", prop_traffic_light = "TrafficLights", prop_palm = "Palms", prop_hydrant = "Hydrants",
	prop_street_bin = "HideSpotBins", prop_loop_planter = "LoopPlanters", prop_plaza_bench = "Benches" }

-- crumbton_houses_streets_Layout.json: {id, variant, wall SA, X, Z, yaw} and {mesh, X, Z, yaw}
local HOUSES = {
	{ "House_01", "bld_house_a", "StuccoCoral", 160, -282, 0 },
	{ "House_02", "bld_house_b", "StuccoMint", 208, -282, 0 },
	{ "House_03", "bld_house_c", "StuccoPink", 256, -282, 0 },
	{ "House_04", "bld_house_b", "StuccoCoral", 352, -282, 0 },
	{ "House_05", "bld_house_c", "StuccoMint", 400, -282, 0 },
	{ "House_06", "bld_house_a", "StuccoPink", 448, -282, 0 },
	{ "House_07", "bld_house_c", "StuccoCoral", 552, -282, 0 },
	{ "House_08", "bld_house_a", "StuccoMint", 600, -282, 0 },
	{ "House_09", "bld_house_b", "StuccoPink", 648, -282, 0 },
	{ "House_10", "bld_house_c", "StuccoMint", 160, 282, 180 },
	{ "House_11", "bld_house_a", "StuccoPink", 208, 282, 180 },
	{ "House_12", "bld_house_c", "StuccoCoral", 256, 282, 180 },
	{ "House_13", "bld_house_a", "StuccoMint", 352, 282, 180 },
	{ "House_14", "bld_house_b", "StuccoPink", 400, 282, 180 },
	{ "House_15", "bld_house_a", "StuccoCoral", 448, 282, 180 },
	{ "House_16", "bld_house_b", "StuccoMint", 552, 282, 180 },
	{ "House_17", "bld_house_c", "StuccoPink", 600, 282, 180 },
	{ "House_18", "bld_house_b", "StuccoCoral", 648, 282, 180 },
	{ "House_19", "bld_house_b", "StuccoPink", 168, 57, 180 },
	{ "House_20", "bld_house_c", "StuccoMint", 248, 57, 180 },
	{ "House_21", "bld_house_a", "StuccoCoral", 208, 153, 0 },
}
local PROPS = {
	{ "prop_street_lamp", 144, -13, 0 }, { "prop_street_lamp", 144, 13, 180 }, { "prop_street_lamp", 208, -13, 0 }, { "prop_street_lamp", 208, 13, 180 },
	{ "prop_street_lamp", 272, -13, 0 }, { "prop_street_lamp", 272, 13, 180 }, { "prop_street_lamp", 336, -13, 0 }, { "prop_street_lamp", 336, 13, 180 },
	{ "prop_street_lamp", 400, -13, 0 }, { "prop_street_lamp", 400, 13, 180 }, { "prop_street_lamp", 464, -13, 0 }, { "prop_street_lamp", 464, 13, 180 },
	{ "prop_street_lamp", 528, -13, 0 }, { "prop_street_lamp", 528, 13, 180 }, { "prop_street_lamp", 592, -13, 0 }, { "prop_street_lamp", 592, 13, 180 },
	{ "prop_street_lamp", 656, -13, 0 }, { "prop_street_lamp", 656, 13, 180 }, { "prop_palm", 140, 186, 98 }, { "prop_palm", 276, 108, 96 },
	{ "prop_palm", 532, 32, 220 }, { "prop_palm", 668, 32, 92 }, { "prop_palm", 532, 176, 292 }, { "prop_palm", 668, 176, 164 },
	{ "prop_palm", 332, -182, 338 }, { "prop_palm", 468, -182, 210 }, { "prop_palm", 140, -180, 80 }, { "prop_palm", 280, -180, 340 },
	{ "prop_palm", 152, -240, 344 }, { "prop_palm", 400, -240, 280 }, { "prop_palm", 640, 240, 160 }, { "prop_palm", 260, 240, 20 },
	{ "prop_palm", 176, -11.5, 39 }, { "prop_palm", 176, 11.5, 281 }, { "prop_palm", 240, -11.5, 359 }, { "prop_palm", 240, 11.5, 241 },
	{ "prop_palm", 368, -11.5, 279 }, { "prop_palm", 368, 11.5, 161 }, { "prop_palm", 432, -11.5, 239 }, { "prop_palm", 432, 11.5, 121 },
	{ "prop_palm", 560, -11.5, 159 }, { "prop_palm", 560, 11.5, 41 }, { "prop_palm", 624, 11.5, 1 }, { "prop_palm", 292.5, -144, 233 },
	{ "prop_palm", 315.5, -144, 159 }, { "prop_palm", 292.5, -80, 321 }, { "prop_palm", 315.5, -80, 247 }, { "prop_palm", 292.5, 48, 137 },
	{ "prop_palm", 315.5, 48, 63 }, { "prop_palm", 292.5, 144, 89 }, { "prop_palm", 315.5, 144, 15 }, { "prop_palm", 484.5, -144, 65 },
	{ "prop_palm", 507.5, -144, 351 }, { "prop_palm", 484.5, -80, 153 }, { "prop_palm", 507.5, -80, 79 }, { "prop_palm", 484.5, 48, 329 },
	{ "prop_palm", 507.5, 48, 255 }, { "prop_palm", 484.5, 144, 281 }, { "prop_palm", 507.5, 144, 207 }, { "prop_traffic_light", 317, -13, 0 },
	{ "prop_traffic_light", 291, -13, 90 }, { "prop_traffic_light", 291, 13, 180 }, { "prop_traffic_light", 317, 13, 270 }, { "prop_traffic_light", 509, -13, 0 },
	{ "prop_traffic_light", 483, -13, 90 }, { "prop_traffic_light", 483, 13, 180 }, { "prop_traffic_light", 509, 13, 270 }, { "prop_hydrant", 160, -11, 270 },
	{ "prop_hydrant", 220, 11, 90 }, { "prop_hydrant", 284, -11, 270 }, { "prop_hydrant", 348, 11, 90 }, { "prop_hydrant", 476, -11, 270 },
	{ "prop_hydrant", 528, 11, 90 }, { "prop_hydrant", 672, -11, 270 }, { "prop_street_bin", 125, -44, 0 }, { "prop_street_bin", 270, -40, 0 },
	{ "prop_street_bin", 446, 60, 0 }, { "prop_street_bin", 184, -240, 0 }, { "prop_street_bin", 376, 240, 0 }, { "prop_street_bin", 576, -240, 0 },
	{ "prop_street_bin", 624, 240, 0 }, { "prop_loop_planter", 352, -136, 0 }, { "prop_loop_planter", 448, -136, 0 }, { "prop_loop_planter", 356, -68, 0 },
	{ "prop_loop_planter", 444, -68, 0 }, { "prop_loop_planter", 548, 52, 0 }, { "prop_loop_planter", 652, 52, 0 }, { "prop_loop_planter", 548, 156, 0 },
	{ "prop_loop_planter", 652, 156, 0 }, { "prop_loop_planter", 208, 104, 0 }, { "prop_loop_planter", 176, -150, 0 }, { "prop_loop_planter", 256, -150, 0 },
	{ "prop_plaza_bench", 400, -40, 180 }, { "prop_plaza_bench", 370, -160, 180 }, { "prop_plaza_bench", 430, -160, 180 }, { "prop_plaza_bench", 600, 72, 180 },
	{ "prop_plaza_bench", 600, 136, 180 },
}

local function placeModel(model, pivotCF)
	local a = model:FindFirstChild(ANCHOR[model:GetAttribute("Mesh") or model.Name], true)
	assert(a, "anchor missing in " .. model.Name)
	local T = (pivotCF * CFrame.new(LOCAL[a.Name]) * Rpi) * a.CFrame:Inverse()
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") then p.Anchored = true; p.CFrame = T * p.CFrame end
	end
	model.WorldPivot = pivotCF
end
local function yawCF(x, y, z, deg) return CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(deg), 0) end
local function pendFolder(name)
	local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	pend.Name = "PendingAssets"; pend.Parent = SS
	local f = pend:FindFirstChild(name) or Instance.new("Folder")
	f.Name = name; f.Parent = pend
	return f
end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end

local CHS = game:GetService("ChangeHistoryService")
local rec = CHS:TryBeginRecording("Place Crumbton houses + street kit (" .. MODE .. ")")
local log = {}

-- 1. shared SurfaceAppearances already in the place (bakery / candy / truck alley MeshParts)
local function findSA(suffix)
	for _, d in workspace:GetDescendants() do
		if d:IsA("MeshPart") and d.Name:sub(-#suffix - 1) == "_" .. suffix then
			local sa = d:FindFirstChildOfClass("SurfaceAppearance"); if sa then return sa end
		end
	end
	for _, d in SS:GetDescendants() do
		if d:IsA("MeshPart") and d.Name:sub(-#suffix - 1) == "_" .. suffix then
			local sa = d:FindFirstChildOfClass("SurfaceAppearance"); if sa then return sa end
		end
	end
end
local SA = {}
for _, fam in { "StuccoCoral", "StuccoMint", "StuccoPink", "PlasterCream", "Trim", "Paint" } do
	SA[fam] = findSA(fam); assert(SA[fam], "no shared SurfaceAppearance for " .. fam)
end

-- 2. prepare the templates once: drop PackageLinks (package updates would undo the material set-up), textures, flags
local TEMPLATES = {}
for _, m in IN:GetChildren() do
	if m:IsA("Model") then
		for _, d in m:GetDescendants() do if d:IsA("PackageLink") then d:Destroy() end end
		for _, p in m:GetDescendants() do
			if p:IsA("MeshPart") then
				local fam = p.Name:match("_(%a+)$")
				for _, old in p:GetChildren() do if old:IsA("SurfaceAppearance") then old:Destroy() end end
				if fam == "Palm" then
					local sa = Instance.new("SurfaceAppearance"); sa.ColorMap = PALM_IMAGE; sa.AlphaMode = Enum.AlphaMode.Transparency; sa.Parent = p
				elseif fam ~= "Walls" and SA[fam] then
					SA[fam]:Clone().Parent = p
				end
				p.TextureID = ""
				p.CanCollide = false; p.CanQuery = false; p.CanTouch = false; p.Anchored = true
				pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end)
				p.CastShadow = not (m.Name == "prop_hydrant")
			end
		end
		TEMPLATES[m.Name] = m
	end
end
-- bench: pristine copy of a placed plaza bench
local plazaProps = workspace.StaticGeometry:FindFirstChild("HollowGatePlaza_Props")
local benchSrc = plazaProps and plazaProps:FindFirstChild("prop_plaza_bench_5")
if benchSrc then
	local bench = benchSrc:Clone()
	for _, c in bench:GetChildren() do if not c:IsA("MeshPart") then c:Destroy() end end
	bench.Name = "prop_plaza_bench"
	TEMPLATES.prop_plaza_bench = bench
end

local function spawnCopy(mesh, idName, cf, parent)
	local m = TEMPLATES[mesh]:Clone()
	m:SetAttribute("Mesh", mesh)
	m.Name = idName
	m.Parent = parent
	placeModel(m, cf)
	return m
end
local function collider(parent, name, size, cf)
	local p = Instance.new("Part"); p.Name = name; p.Anchored = true; p.Transparency = 1
	p.CanCollide = true; p.CanQuery = true; p.CanTouch = false; p.CastShadow = false
	p.Size = size; p.CFrame = cf; p.Parent = parent
	return p
end

local ROOT = MODE == "showroom" and folder(workspace.Showroom, "Kit_HousesStreets") or workspace.StaticGeometry
assert(not ROOT:FindFirstChild("CrumbtonHouses"), "already placed: CrumbtonHouses exists")
local housesF = folder(ROOT, "CrumbtonHouses")
local streetsF = folder(ROOT, "CrumbtonStreets")
local worst, added, tris = 0, 0, 0
local TRIS = { bld_house_a = 1792, bld_house_b = 1742, bld_house_c = 2390, prop_street_lamp = 398, prop_traffic_light = 230,
	prop_palm = 446, prop_hydrant = 193, prop_street_bin = 370, prop_loop_planter = 384, prop_plaza_bench = 344 }

if MODE == "showroom" then
	local x = 0
	HOUSES = { { "House_A", "bld_house_a", "StuccoCoral", 520, -330, 0 }, { "House_B", "bld_house_b", "StuccoMint", 566, -330, 0 },
		{ "House_C", "bld_house_c", "StuccoPink", 612, -330, 0 } }
	PROPS = {}
	for _, n in { "prop_street_lamp", "prop_traffic_light", "prop_palm", "prop_hydrant", "prop_street_bin", "prop_loop_planter" } do
		x += 16; table.insert(PROPS, { n, 500 + x, -300, 0 })
	end
end

-- 3. houses
for _, h in HOUSES do
	local id, variant, wall, X, Z, yaw = table.unpack(h)
	local cf = yawCF(X, 0, Z, yaw)
	local m = spawnCopy(variant, id, cf, housesF)
	local walls = m:FindFirstChild(variant .. "_Walls", true)
	SA[wall]:Clone().Parent = walls
	m:SetAttribute("WallFinish", wall)
	for _, p in m:GetDescendants() do
		local c = CHECK[p.Name] or LOCAL[p.Name]
		if c and p:IsA("BasePart") then worst = math.max(worst, (p.Position - (cf * c)).Magnitude) end
	end
	if MODE == "gameplay" then
		local col = Instance.new("Folder"); col.Name = "Collision"; col.Parent = m
		for _, b in HOUSE_BOXES[variant] do
			collider(col, b[1], Vector3.new(b[2], b[3], b[4]), cf * CFrame.new(b[5], b[6], b[7]))
		end
	end
	pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
	added += #m:GetDescendants() + 1
	tris += TRIS[variant]
end
table.insert(log, string.format("houses %d, max part-centre residual %.3f studs", #HOUSES, worst))

-- 4. props
local town = workspace.StaticGeometry:FindFirstChild("Crumbton")
local count = {}
for i, e in PROPS do
	local mesh, X, Z, yaw = table.unpack(e)
	local y = 0
	local hideBody
	if mesh == "prop_street_bin" and MODE == "gameplay" then -- sit on the HideSpot Body (zone floor pads are 0.5 high)
		for _, hs in game:GetService("CollectionService"):GetTagged("HideSpot") do
			local b = hs:FindFirstChild("Body")
			if b and math.abs(b.Position.X - X) < 0.5 and math.abs(b.Position.Z - Z) < 0.5 then hideBody = b end
		end
		assert(hideBody, "no HideSpot bin at " .. X .. "," .. Z)
		y = hideBody.Position.Y - hideBody.Size.X / 2
	end
	count[mesh] = (count[mesh] or 0) + 1
	local cf = yawCF(X, y, Z, yaw)
	local m = spawnCopy(mesh, ("%s_%02d"):format(mesh, count[mesh]), cf, folder(streetsF, GROUP[mesh]))
	if mesh == "prop_street_lamp" then
		local part = m:FindFirstChildWhichIsA("MeshPart", true)
		local att = Instance.new("Attachment"); att.Name = "LampLight"; att.Parent = part
		att.WorldCFrame = cf * CFrame.new(LAMP_LIGHT)
		local l = Instance.new("PointLight"); l.Range = 16; l.Brightness = 1; l.Color = Color3.fromRGB(255, 226, 170); l.Shadows = false; l.Parent = att
	end
	if MODE == "gameplay" and PROXY[mesh] then
		local s = PROXY[mesh]
		collider(m, "Collision", s, cf * CFrame.new(0, s.Y / 2, 0))
	end
	if hideBody then
		hideBody.Transparency = 1 -- stays the collider + HidePoint; the mesh is the visual
		m:SetAttribute("HideSpot", hideBody.Parent.Name)
	end
	pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
	added += #m:GetDescendants() + 1
	tris += TRIS[mesh]
	if i % 25 == 0 then task.wait() end
end
local parts = {}
for k, v in count do table.insert(parts, k .. "=" .. v) end
table.insert(log, "props: " .. table.concat(parts, ", "))

-- 5. park the replaced graybox (gameplay only; never deleted)
if MODE == "gameplay" then
	local moved = {}
	local function park(list, dest)
		local f = pendFolder(dest)
		for _, p in list do p.Parent = f end
		table.insert(moved, dest .. " " .. #list)
	end
	local hs, lp, tr, lpl, be = {}, {}, {}, {}, {}
	for _, c in town.Houses:GetChildren() do table.insert(hs, c) end
	for _, c in town.Lamps:GetChildren() do table.insert(lp, c) end
	for _, c in town.Cover:GetChildren() do
		if c.Name:match("^TreeTrunk_") or c.Name:match("^TreeCanopy_") then table.insert(tr, c)
		elseif c.Name:match("^LoopPlanter_") then table.insert(lpl, c)
		elseif c.Name:match("^Bench_") then table.insert(be, c) end
	end
	park(hs, "GrayboxHouses"); park(lp, "GrayboxLamps"); park(tr, "GrayboxTrees"); park(lpl, "GrayboxLoopPlanters"); park(be, "GrayboxBenches")
	table.insert(log, "parked: " .. table.concat(moved, ", "))
end
-- move the templates out of the incoming folder so a re-run is explicit
local keep = folder(SS, "KitTemplates_HousesStreets")
for _, t in TEMPLATES do t.Parent = keep end

table.insert(log, string.format("added instances %d, placed LOD0 tris %d", added, tris))
if rec then CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit) end
return table.concat(log, "\n")
