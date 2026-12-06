--!nocheck
-- PlaceRangerHQ_Plaza.luau
-- Places the Crumbton Park Ranger Station (exterior + interior) and the Hollow Gate Plaza (gateway, paving,
-- Sticky Bun Fountain + instanced lamps/benches/planters) from their uploaded Model assets, adds collision boxes
-- from the Blender *_Collision.json files (+ one proxy box per prop from _Layout.json), sign text plates, lights,
-- moves the RangerHQ Desk and parks the replaced graybox parts. Same method as PlaceCandyCo_TruckAlley.luau.
--
-- Usage (Studio command bar / MCP execute_luau), with the 6 assets already inserted (insert_asset) under ROOT:
--   bld_ranger_hq 104766459791398, bld_ranger_hq_Interior 123395167097872, bld_hollow_gate_plaza 79669710469080,
--   prop_plaza_lamp 140539946660659, prop_plaza_bench 90862095304223, prop_plaza_planter 107443117374928
--   MODE = "gameplay": ROOT = workspace.StaticGeometry, artist pivots, collision, desk move + graybox parking.
--   MODE = "showroom": ROOT = workspace.Showroom.Kit_Buildings in the asset place, no collision/parking.
--
-- LOCAL = each MeshPart's bounding-box centre in its model's pivot frame (Roblox axes, studs) from the
-- *_PartCentres.json files. One anchor part per model is snapped to pivotCF * LOCAL * Rpi (Rpi = the importer's
-- 180 flip of the part frame) and the rest of the model follows rigidly (see PlaceCandyCo_TruckAlley.luau).
-- Prop LOCALs are in the prop's own ground-pivot frame (PartCentres centre minus Layout position, un-yawed).

local MODE = MODE or "gameplay"

local Rpi = CFrame.Angles(0, math.pi, 0)
local LOCAL = {
	bld_ranger_hq_Brick = Vector3.new(0, 9.5, 0),
	bld_ranger_hq_Int_Tile = Vector3.new(-4.3, 0.1, 0),
	bld_hollow_gate_plaza_Brick = Vector3.new(1.0, 5.5, -10.0),
	prop_plaza_lamp_Trim = Vector3.new(0, 5.375, 0),
	prop_plaza_bench_Trim = Vector3.new(0, 1.862, -0.036),
	prop_plaza_planter_Trim = Vector3.new(0, 3.125, 0),
}
-- full PartCentres (pivot frame) for the residual check
local CHECK = {
	bld_ranger_hq_Paint = Vector3.new(0, 12.9, 0), bld_ranger_hq_Sign = Vector3.new(-8.625, 11.05, 0),
	bld_ranger_hq_Trim = Vector3.new(-0.175, 13.075, 0), bld_ranger_hq_Int_Trim = Vector3.new(-3.5, 5.6, 0),
	bld_hollow_gate_plaza_Sign = Vector3.new(-23.325, 16.4, -30.0), bld_hollow_gate_plaza_SignBlade = Vector3.new(-23.4, 12.85, -30.0),
	bld_hollow_gate_plaza_Paint = Vector3.new(-11.81, 13.275, -13.96), bld_hollow_gate_plaza_Trim = Vector3.new(1.05, 14.125, -15.787),
}
local ANCHOR = {
	bld_ranger_hq = "bld_ranger_hq_Brick",
	bld_ranger_hq_Interior = "bld_ranger_hq_Int_Tile",
	bld_hollow_gate_plaza = "bld_hollow_gate_plaza_Brick",
	prop_plaza_lamp = "prop_plaza_lamp_Trim",
	prop_plaza_bench = "prop_plaza_bench_Trim",
	prop_plaza_planter = "prop_plaza_planter_Trim",
}

-- bld_hollow_gate_plaza_Layout.json (gameplay world coords; plaza pivot (114, 0, 30)); {mesh, id, pos, yaw, proxy}
local PLAZA = Vector3.new(114, 0, 30)
local PROPS = {
	{ "prop_plaza_lamp", 1, Vector3.new(93, 0.12, -16.5), 0 }, { "prop_plaza_lamp", 2, Vector3.new(93, 0.12, 16.5), 0 },
	{ "prop_plaza_lamp", 3, Vector3.new(100, 0.12, 52), 0 }, { "prop_plaza_lamp", 4, Vector3.new(144, 0.12, 44), 0 },
	{ "prop_plaza_bench", 5, Vector3.new(110, 0.12, 68.2), 180 }, { "prop_plaza_bench", 6, Vector3.new(118, 0.12, 68.2), 180 },
	{ "prop_plaza_bench", 7, Vector3.new(90.2, 0.12, 23), 90 }, { "prop_plaza_bench", 8, Vector3.new(90.2, 0.12, 29.5), 90 },
	{ "prop_plaza_planter", 9, Vector3.new(90.5, 0.12, 35.5), 0 }, { "prop_plaza_planter", 10, Vector3.new(91, 0.12, -22), 0 },
	{ "prop_plaza_planter", 11, Vector3.new(143.5, 0.12, 37), 0 }, { "prop_plaza_planter", 12, Vector3.new(125, 0.12, 70), 0 },
	{ "prop_plaza_planter", 13, Vector3.new(92, 0.12, 66), 0 }, { "prop_plaza_planter", 14, Vector3.new(143.5, 0.12, 19.5), 0 },
}
local PROXY = { prop_plaza_lamp = Vector3.new(1.2, 10.8, 1.2), prop_plaza_bench = Vector3.new(5.2, 3.8, 2.0), prop_plaza_planter = Vector3.new(4.4, 2.5, 4.4) }
local LAMP_LIGHT_Y = 9.75

-- Collision JSON boxes {name, sx, sy, sz, ox, oy, oz}
local HQ_BOXES = {
	{"Cabin",8,12,16.8,4,6,0}, {"FrontN",1,12,4.4,-7.5,6,-6.2}, {"FrontS",1,12,4.4,-7.5,6,6.2},
	{"Lintel",1,2,8,-7.5,11,0}, {"SideN",7,12,1,-3.5,6,-7.9}, {"SideS",7,12,1,-3.5,6,7.9},
	{"Roof",17.1,5.35,17.8,0,14.675,0},
	-- "Desk" box (2 x 3.5 x 8 at -2.6, 1.75, 0) is provided by the moved graybox Desk part (RangerHQ PrimaryPart)
}
local PLAZA_BOXES = {
	{"PylonN",8.4,26,7.5,-26.3,13,-45.75}, {"PylonS",8.4,26,7.5,-26.3,13,-14.25},
	{"FriezeAndSigns",7,13.8,24,-26.5,17.9,-30}, {"WingN",4,8,12.5,-28,4,-55.75}, {"WingS",4,8,12.5,-28,4,-4.25},
	{"FountainA",12.7,1.9,8.8,0,0.95,28}, {"FountainB",8.8,1.9,12.7,0,0.95,28}, {"FountainCore",6.6,12,6.6,0,6,28},
}
-- RangerHQ desk target (bld_ranger_hq_report.json gameplay.desk_part), lanterns (world)
local DESK_POS, DESK_SIZE = Vector3.new(134.4, 1.85, 58), Vector3.new(8, 3.3, 2) -- size in the desk's W-facing frame
local LANTERNS = { Vector3.new(128.2, 7.65, 52), Vector3.new(128.2, 7.65, 64) }

-- Sign plates: {model, sign meshpart, outward normal (world), text, width scale, height scale}
local SIGNS = {
	{ "bld_ranger_hq", "bld_ranger_hq_Sign", Vector3.new(-1, 0, 0), "RANGER STATION", 0.82 }, -- narrower: clears the mint end caps
	{ "bld_hollow_gate_plaza", "bld_hollow_gate_plaza_Sign", Vector3.new(1, 0, 0), "THE HOLLOW" },
	{ "bld_hollow_gate_plaza", "bld_hollow_gate_plaza_SignBlade", Vector3.new(1, 0, 0), "HOLLOW GATE TUNNEL" },
}
local PROUD = 1.2 -- studs in front of the sign mesh face (bakery fix, NOTES row 15)
local CORAL, CREAM = Color3.fromRGB(214, 92, 104), Color3.fromRGB(255, 250, 240)

local ROOT, HQ_PIVOT, PLAZA_PIVOT
if MODE == "showroom" then
	ROOT = workspace.Showroom.Kit_Buildings
	HQ_PIVOT = Vector3.new(560, 0, -200)
	PLAZA_PIVOT = Vector3.new(650, 0, -200)
else
	ROOT = workspace.StaticGeometry
	HQ_PIVOT = Vector3.new(137, 0, 58)
	PLAZA_PIVOT = PLAZA
end
local function plazaToWorld(p) return PLAZA_PIVOT + (p - PLAZA) end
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
local rec = CHS:TryBeginRecording("Place Ranger HQ + Hollow Gate Plaza (" .. MODE .. ")")
local log = {}

local hq, hqInt, plaza = ROOT.bld_ranger_hq, ROOT.bld_ranger_hq_Interior, ROOT.bld_hollow_gate_plaza

-- 1. textures: interior + props have no embedded maps; clone the shared SurfaceAppearances by name suffix
local function findSA(partName)
	for _, d in workspace:GetDescendants() do
		if d.Name == partName and d:IsA("MeshPart") then
			local sa = d:FindFirstChildOfClass("SurfaceAppearance"); if sa then return sa end
		end
	end
end
local SRC = {
	PlasterCream = hq.bld_ranger_hq_PlasterCream:FindFirstChildOfClass("SurfaceAppearance"),
	Trim = hq.bld_ranger_hq_Trim:FindFirstChildOfClass("SurfaceAppearance"),
	-- tile maps never uploaded; same stand-in the bakery/candy interiors use
	Tile = findSA("bld_sugarplum_candy_co_Int_Tile") or findSA("bld_sugarplum_candy_co_StuccoMint"),
}
local texModels = { hqInt, ROOT.prop_plaza_lamp, ROOT.prop_plaza_bench, ROOT.prop_plaza_planter }
for _, m in texModels do
	for _, p in m:GetDescendants() do
		if p:IsA("MeshPart") and not p:FindFirstChildOfClass("SurfaceAppearance") then
			local fam = p.Name:match("_(%a+)$")
			if SRC[fam] then SRC[fam]:Clone().Parent = p; table.insert(log, "SA " .. fam .. " -> " .. p.Name) end
		end
	end
end

-- 2. buildings
local hqCF = CFrame.new(HQ_PIVOT)
placeModel(hq, hqCF); placeModel(hqInt, hqCF)
placeModel(plaza, CFrame.new(PLAZA_PIVOT))

-- residual check against _PartCentres.json
local worst = 0
for _, m in { { hq, HQ_PIVOT }, { hqInt, HQ_PIVOT }, { plaza, PLAZA_PIVOT } } do
	for _, p in m[1]:GetDescendants() do
		local c = CHECK[p.Name] or LOCAL[p.Name]
		if c and p:IsA("BasePart") then worst = math.max(worst, (p.Position - (m[2] + c)).Magnitude) end
	end
end
table.insert(log, string.format("max part-centre residual %.3f studs", worst))

-- 3. props: one inserted model per mesh, cloned per Layout entry
local props = ROOT:FindFirstChild("HollowGatePlaza_Props") or Instance.new("Folder")
props.Name = "HollowGatePlaza_Props"; props.Parent = ROOT
local TEMPLATES = { prop_plaza_lamp = ROOT.prop_plaza_lamp, prop_plaza_bench = ROOT.prop_plaza_bench, prop_plaza_planter = ROOT.prop_plaza_planter }
local PRISTINE = {}
for k, t in TEMPLATES do PRISTINE[k] = t:Clone() end -- unparented copies taken before any placement/extras
local used = {}
for _, e in PROPS do
	local mesh, idx, pos, yaw = e[1], e[2], e[3], e[4]
	local m = used[mesh] and PRISTINE[mesh]:Clone() or TEMPLATES[mesh]
	used[mesh] = true
	m.Parent = props
	local cf = yawCF(plazaToWorld(pos), yaw)
	placeModel(m, cf)
	m.Name = mesh .. "_" .. idx
	m:SetAttribute("LayoutIndex", idx)
	if mesh == "prop_plaza_lamp" then
		local part = m:FindFirstChildWhichIsA("MeshPart", true)
		local att = Instance.new("Attachment"); att.Name = "LampLight"
		att.CFrame = part.CFrame:ToObjectSpace(cf * CFrame.new(0, LAMP_LIGHT_Y, 0)); att.Parent = part
		local l = Instance.new("PointLight"); l.Range = 16; l.Brightness = 1.2; l.Color = Color3.fromRGB(255, 226, 170); l.Shadows = false; l.Parent = att
	end
	if MODE == "gameplay" then
		local sz = PROXY[mesh]
		local b = Instance.new("Part"); b.Name = "Collision"; b.Anchored = true; b.Transparency = 1
		b.CanCollide = true; b.CanQuery = true; b.CanTouch = false; b.CastShadow = false
		b.Size = sz; b.CFrame = cf * CFrame.new(0, sz.Y / 2, 0); b.Parent = m
	end
end

-- 4. lanterns on the HQ front (PointLights on attachments of the Trim part)
for i, w in LANTERNS do
	local trim = hq.bld_ranger_hq_Trim
	local att = Instance.new("Attachment"); att.Name = "Lantern" .. i
	att.WorldPosition = HQ_PIVOT + (w - Vector3.new(137, 0, 58)); att.Parent = trim
	att.WorldPosition = HQ_PIVOT + (w - Vector3.new(137, 0, 58))
	local l = Instance.new("PointLight"); l.Range = 10; l.Brightness = 1; l.Shadows = false; l.Parent = att
end

-- 5. sign text on invisible face plates PROUD studs in front of each sign mesh
for _, s in SIGNS do
	local model = ROOT[s[1]]
	local sign = model[s[2]]
	local n = s[3]
	local old = model:FindFirstChild(s[2] .. "_Face"); if old then old.Parent = pendFolder("OldSignFaces") end
	local half = math.min(sign.Size.X, sign.Size.Z) / 2 -- thin axis (signs are axis-aligned after placement)
	local width = math.max(sign.Size.X, sign.Size.Z)
	local centre = sign.Position + n * (half + PROUD)
	local plate = Instance.new("Part"); plate.Name = s[2] .. "_Face"; plate.Anchored = true; plate.Transparency = 1
	plate.CanCollide = false; plate.CanQuery = false; plate.CanTouch = false; plate.CastShadow = false
	plate.Size = Vector3.new(width * (s[5] or 0.94), sign.Size.Y * 0.82, 0.05)
	plate.CFrame = CFrame.lookAt(centre, centre + n) -- LookVector = outward -> SurfaceGui on Front
	local gui = Instance.new("SurfaceGui"); gui.Name = "SignText"; gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud; gui.PixelsPerStud = 40; gui.LightInfluence = 0.6
	local tl = Instance.new("TextLabel"); tl.Size = UDim2.fromScale(1, 1); tl.BackgroundTransparency = 1
	tl.Text = s[4]; tl.TextScaled = true; tl.TextColor3 = CORAL
	tl.FontFace = Font.new("rbxasset://fonts/families/FredokaOne.json")
	local st = Instance.new("UIStroke"); st.Color = CREAM; st.Thickness = 2; st.Parent = tl
	tl.Parent = gui; gui.Parent = plate; plate.Parent = model
	table.insert(log, "sign " .. s[4] .. " plate at " .. tostring(centre))
end

local allModels = { hq, hqInt, plaza, props }

if MODE == "gameplay" then
	-- 6. collision boxes, MeshParts non-colliding, atomic streaming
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
	boxes(hq, HQ_BOXES, HQ_PIVOT)
	boxes(plaza, PLAZA_BOXES, PLAZA_PIVOT)
	for _, m in allModels do
		for _, p in m:GetDescendants() do
			if p:IsA("MeshPart") then
				p.CanCollide = false; p.CanTouch = false; p.CanQuery = false
				pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end)
			end
		end
	end
	for _, m in { hq, hqInt, plaza } do pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end) end

	-- 7. RangerHQ (tagged graybox model stays the gameplay object): move the Desk into the porch, park the shell
	local city = workspace.Interactables.V2Markers.City
	local station = city.RangerHQ_Plaza
	local desk = station.Desk
	local rot = desk.CFrame - desk.CFrame.Position -- keep facing W (eject = pivot * (0, 3, -6))
	desk:SetAttribute("GrayboxCFrame", desk.CFrame); desk:SetAttribute("GrayboxSize", desk.Size)
	desk.Size = DESK_SIZE
	desk.CFrame = CFrame.new(DESK_POS) * rot
	desk.Transparency = 1 -- the Blender interior has the desk mesh; this part stays the collider + PrimaryPart
	local parkHQ = pendFolder("GrayboxRangerHQShell")
	local moved = {}
	for _, n in { "Kiosk", "Roof", "Sign" } do
		local p = station:FindFirstChild(n); if p then p.Parent = parkHQ; table.insert(moved, "RangerHQ." .. n) end
	end
	-- 8. Hollow Gate: graybox tunnel Posts + Lintel and the PlazaPaving pad
	local parkG = pendFolder("GrayboxPlazaGate")
	local tunnel = city.BurrowTunnel_tunnel_west
	for _, p in tunnel:GetChildren() do
		if p.Name == "Post" or p.Name == "Lintel" then p.Parent = parkG; table.insert(moved, "tunnel_west." .. p.Name) end
	end
	local pav = city:FindFirstChild("PlazaPaving"); if pav then pav.Parent = parkG; table.insert(moved, "PlazaPaving") end
	table.insert(log, "desk -> " .. tostring(desk.Position) .. "; eject " .. tostring((station:GetPivot() * CFrame.new(0, 3, -6)).Position))
	table.insert(log, "parked: " .. table.concat(moved, ", "))
end

if rec then CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit) end
return table.concat(log, "\n")
