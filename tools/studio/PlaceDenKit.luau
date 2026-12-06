--!nocheck
--[[
PlaceDenKit.luau  (world-builder, 2026-12-06)  THE HOLLOW place only (placeId 90576063174246), Edit mode.
Replaces the Hollow graybox visuals (BuildHollowLayout.luau) with the Blender den settlement kit
(Assets/blender/build_den_settlement.py -> Assets/blender/out/den/). Gameplay-tagged volumes/markers stay.

Upload (Open Cloud, all Approved, Assets/asset_ids.json "den"): the 25 LOD0 FBXs were merged headless in Blender into
ONE file den_kit.fbx (51 MeshParts, names = <asset>_<material group>) -> Model 133869302337166; 14 maps as Decals
(image ids below). The kit model sits in ServerStorage._IncomingDenKit; SurfaceAppearances are built once on the
templates and every placement is a Clone (never re-imported).

Placement (same method as PlaceHousesStreets.luau): MeshPart.CFrame = pivotCF * CFrame.new(CENTRE[name]) * ROT,
ROT = the importer's 180 flip (Rpi; verified on a shell facade). Plot pieces pivot = DenPlot TOP centre
(PlotBase.CFrame * (0, 0.5, 0)), local -Z = ring road; arena pivot = (-254, 0, 0) (Burrow Ring middle, between the
ring roads); dressing pivot = bottom centre on the ground (terrain raycast).
Visual MeshParts: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box, CastShadow off < 4 studs.
Collision: invisible anchored boxes from _Collision.json (CanQuery true, CanTouch false).
*_Bulbs: Neon 255,214,150, no SA (PointLight on gate + light poles). HollowScrub: AlphaMode Transparency + DoubleSided.
HollowAdobe has no own Normal/Roughness upload (crumbton_stucco maps are not in this place) -> HollowSand N/R stand-in.

Kept, never deleted: graybox visuals go to ServerStorage.PendingAssets.GrayboxHollow_*; tagged gameplay instances
(DenPlot/PlotBase collider, BuildVolume, DoorPath, DenDoor + Panel pivot, LoosePile, RideDock, CrumbJar, pads,
volumes, market/board/burrow/bench, spawns) stay and keep their positions (CrumbJar moved out of the shell hill).
Idempotent: rebuilds only Workspace.StaticGeometry.DenKit and the per-plot "Kit" models.
]]
local LIMIT = LIMIT or 20 -- plots to dress (1 for a quick orientation test)
local ROT = CFrame.Angles(0, math.pi, 0)

local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")
local V3, CF, RGB = Vector3.new, CFrame.new, Color3.fromRGB

local IMG = { -- Image ids behind the Decal uploads (InsertService:LoadAsset(decal).Decal.Texture)
	sand = { C = 76260757926052, N = 122091329454672, R = 75494420366138 },
	stone = { C = 70576334252389, N = 75885077929231, R = 73042568468264 },
	adobe = { C = 139217856632056 },
	desert = { C = 82561774870481, N = 111020347378745, R = 107205333004555, M = 119541126381132 },
	scrub = { C = 101228137948964, N = 132110427049165, R = 82669539626744 },
}
local CENTRE = { -- den_settlement_PartCentres.json (asset pivot frame, Roblox axes)
	den_plot_base_HollowSand = V3(0, -0.452, -0.5),
	den_plot_base_HollowSandstone = V3(0, -0.34, 0),
	den_border_segment_Desert = V3(3.913, 1.6, 0),
	den_border_segment_HollowSandstone = V3(3.343, 1.7, -0.016),
	den_border_pillar_HollowSandstone = V3(0.037, 1.7, -0.016),
	den_gate_Bulbs = V3(0, 8.65, 0),
	den_gate_Desert = V3(0, 5.7, 0),
	den_gate_GateLeaf = V3(0, 1.95, 0.05),
	den_gate_HollowSandstone = V3(-3.915, 1.7, -0.03),
	den_shell_a_Bulbs = V3(0.355, 5.5, 11.665),
	den_shell_a_Desert = V3(-1.646, 6.713, 14.397),
	den_shell_a_HollowAdobe = V3(0, 6.11, 14.8),
	den_shell_a_HollowSand = V3(0.389, 5.607, 16.188),
	den_shell_a_HollowSandstone = V3(1.161, 4.831, 14.612),
	den_shell_b_Bulbs = V3(0, 4.175, 12.672),
	den_shell_b_Desert = V3(0.148, 6.049, 15.75),
	den_shell_b_HollowAdobe = V3(0, 3.2, 13.758),
	den_shell_b_HollowSand = V3(-0.163, 4.082, 16.279),
	den_shell_b_HollowSandstone = V3(0.012, 0.828, 14.955),
	den_shell_c_Bulbs = V3(7.505, 3.9, 12.599),
	den_shell_c_Desert = V3(1.347, 5.15, 15.578),
	den_shell_c_HollowAdobe = V3(4.254, 4.541, 16.349),
	den_shell_c_HollowSand = V3(-0.192, 3.093, 18.068),
	den_shell_c_HollowSandstone = V3(-5.196, 0.636, 13.771),
	hol_rock_a_HollowSandstone = V3(0.248, 1.025, 0.231),
	hol_rock_b_HollowSandstone = V3(0.149, 2.51, -0.299),
	hol_rock_c_HollowSandstone = V3(0.14, 1.469, -0.361),
	hol_shrub_a_HollowScrub = V3(-0.122, 1.228, 0.056),
	hol_shrub_b_HollowScrub = V3(0.036, 2.177, -0.088),
	hol_tumbleweed_Desert = V3(0.074, 1.556, -0.055),
	hol_water_tower_Desert = V3(0.481, 9.487, 0.481),
	hol_windmill_Desert = V3(0.991, 10.536, -1.441),
	hol_windmill_Rotor = V3(0, 19.6, 1.75),
	hol_crate_Desert = V3(0, 1.5, 0),
	hol_barrel_Desert = V3(0, 1.4, 0),
	hol_supply_pile_Desert = V3(-0.301, 2.7, -0.019),
	hol_light_pole_Bulbs = V3(0, 5.216, 0),
	hol_light_pole_Desert = V3(0, 6.25, 0),
	hol_succulent_agave_Desert = V3(0.077, 0.549, 0),
	hol_succulent_column_Desert = V3(0, 2.555, -0.281),
	hol_succulent_column_HollowSandstone = V3(-0.061, 0.127, 0.543),
	hol_path_tile_HollowSand = V3(0, 0.03, 0),
	hol_path_tile_HollowSandstone = V3(-0.131, 0.06, -0.182),
	ring_arena_floor_HollowSand = V3(0, 0.06, 0),
	ring_arena_floor_HollowSandstone = V3(0, 0.325, 0),
	ring_arena_boulder_a_Desert = V3(0, 3.7, 2.15),
	ring_arena_boulder_a_HollowSandstone = V3(-0.115, 4.241, 0.11),
	ring_arena_boulder_b_Desert = V3(-1.2, 3.2, 2.1),
	ring_arena_boulder_b_HollowSandstone = V3(0.058, 3.213, 0.076),
	ring_arena_arch_Desert = V3(0, 7.6, 1.75),
	ring_arena_arch_HollowSandstone = V3(-0.273, 4.395, 0.027),
}
local BOXES = { -- den_settlement_Collision.json: {name, sx, sy, sz, ox, oy, oz}
	den_border_segment = { { "Run", 7.8, 3.15, 1, 3.4, 1.575, 0 } },
	den_border_pillar = { { "Pillar", 1.2, 3.15, 1.2, 0, 1.575, 0 } },
	den_gate = { { "PillarL", 1.2, 3.15, 1.2, -3.9, 1.575, 0 }, { "PostL", 0.4, 10, 0.6, -3.2, 5, 0 }, { "PostR", 0.4, 10, 0.6, 3.2, 5, 0 }, { "Beam", 9.4, 2.2, 0.7, 0, 10.3, 0 } },
	den_shell_a = { { "Facade", 16.4, 10.6, 1.4, 0, 5.3, 12.7 }, { "Hill", 29, 9, 6.8, 0, 4.5, 16.8 }, { "HillTop", 18, 2.8, 5.6, 0, 10.4, 16.8 }, { "Step", 5.9, 0.5, 1.6, 0, 0.25, 11.8 } },
	den_shell_b = { { "Wall", 18, 6.4, 2.8, 0, 3.2, 13.4 }, { "Hill", 28, 8, 5, 0, 4, 17.3 }, { "Roof", 24, 5.5, 7.9, 0, 9.15, 15.95 }, { "Step", 5.9, 0.5, 1.6, 0, 0.25, 11.8 } },
	den_shell_c = { { "BigDome", 11.6, 9.2, 8.6, 0, 4.6, 16.5 }, { "Vestibule", 8, 7, 2.8, 0, 3.5, 13.4 }, { "SmallDome", 8, 6.4, 7, 10.2, 3.2, 16.9 }, { "Hill", 30.4, 6, 4.4, 0, 3, 18 }, { "Pole", 0.6, 9.2, 0.6, 16.2, 4.6, 12.7 }, { "Step", 5.9, 0.5, 1.6, 0, 0.25, 11.8 } },
	hol_rock_a = { { "Body", 6.383, 1.947, 3.757, 0.245, 0.974, 0.23 } },
	hol_rock_b = { { "Body", 3.485, 4.769, 3.077, 0.15, 2.384, -0.3 } },
	hol_rock_c = { { "Body", 4.828, 2.793, 3.383, 0.14, 1.396, -0.36 } },
	hol_shrub_a = { { "Body", 4.471, 2.622, 4.003, -0.12, 1.311, 0.055 } },
	hol_shrub_b = { { "Clump", 1.8, 1, 1.8, 0, 0.5, 0 } },
	hol_water_tower = { { "Legs", 7.2, 10.4, 7.2, 0, 5.2, 0 }, { "Tank", 6.6, 8.3, 6.6, 0, 14.55, 0 } },
	hol_windmill = { { "Tower", 6.2, 18, 6.2, 0, 9, 0 } },
	hol_crate = { { "Body", 3.02, 3, 3.08, 0, 1.5, 0 } },
	hol_barrel = { { "Body", 2.4, 2.8, 2.4, 0, 1.4, 0 } },
	hol_supply_pile = { { "Body", 6.68, 5.4, 5.17, -0.3, 2.7, -0.015 } },
	hol_light_pole = { { "Pole", 0.7, 12, 0.7, 0, 6, 0 } },
	hol_succulent_agave = { { "Body", 4.96, 1.1, 5.04, 0.08, 0.55, 0 } },
	hol_succulent_column = { { "Body", 3.14, 5.11, 2.12, 0, 2.555, -0.1 } },
	ring_arena_boulder_a = { { "Body", 4.904, 8.056, 3.468, -0.115, 4.028, 0.11 } },
	ring_arena_boulder_b = { { "Body", 5.993, 6.108, 3.442, 0.055, 3.054, 0.075 } },
	ring_arena_arch = { { "PillarL", 3.2, 7.6, 3.2, -5, 3.8, 0 }, { "PillarR", 3.2, 7.6, 3.2, 5, 3.8, 0 }, { "Lintel", 13.2, 2.5, 3.2, 0, 7.65, 0 } },
}
local PLOT_PIECES = { -- _Layout.json plot.pieces: {mesh, ox, oy, oz, yaw}
	{ "den_plot_base", 0, 0, 0, 0 },
	{ "den_border_segment", -19.5, 0, -19.5, 0 },
	{ "den_border_segment", -11.7, 0, -19.5, 0 },
	{ "den_gate", 0, 0, -19.5, 0 },
	{ "den_border_segment", 3.9, 0, -19.5, 0 },
	{ "den_border_segment", 11.7, 0, -19.5, 0 },
	{ "den_border_segment", 19.5, 0, -19.5, -90 },
	{ "den_border_segment", 19.5, 0, -11.7, -90 },
	{ "den_border_segment", 19.5, 0, -3.9, -90 },
	{ "den_border_segment", 19.5, 0, 3.9, -90 },
	{ "den_border_segment", 19.5, 0, 11.7, -90 },
	{ "den_border_segment", 19.5, 0, 19.5, 180 },
	{ "den_border_segment", 11.7, 0, 19.5, 180 },
	{ "den_border_segment", 3.9, 0, 19.5, 180 },
	{ "den_border_segment", -3.9, 0, 19.5, 180 },
	{ "den_border_segment", -11.7, 0, 19.5, 180 },
	{ "den_border_segment", -19.5, 0, 19.5, 90 },
	{ "den_border_segment", -19.5, 0, 11.7, 90 },
	{ "den_border_segment", -19.5, 0, 3.9, 90 },
	{ "den_border_segment", -19.5, 0, -3.9, 90 },
	{ "den_border_segment", -19.5, 0, -11.7, 90 },
}
local ARENA_PIECES = { -- _Layout.json arena.pieces
	{ "ring_arena_floor", 0, 0, 0, 0 },
	{ "ring_arena_arch", 34.5, 0, 0, 90 },
	{ "ring_arena_boulder_a", 31.874, 0, -13.203, -67.5 },
	{ "ring_arena_boulder_b", 24.395, 0, -24.395, -45 },
	{ "ring_arena_boulder_a", 13.203, 0, -31.874, -22.5 },
	{ "ring_arena_arch", 0, 0, -34.5, 180 },
	{ "ring_arena_boulder_a", -13.203, 0, -31.874, 22.5 },
	{ "ring_arena_boulder_b", -24.395, 0, -24.395, 45 },
	{ "ring_arena_boulder_a", -31.874, 0, -13.203, 67.5 },
	{ "ring_arena_arch", -34.5, 0, 0, 270 },
	{ "ring_arena_boulder_a", -31.874, 0, 13.203, 112.5 },
	{ "ring_arena_boulder_b", -24.395, 0, 24.395, 135 },
	{ "ring_arena_boulder_a", -13.203, 0, 31.874, 157.5 },
	{ "ring_arena_arch", 0, 0, 34.5, 360 },
	{ "ring_arena_boulder_a", 13.203, 0, 31.874, 202.5 },
	{ "ring_arena_boulder_b", 24.395, 0, 24.395, 225 },
	{ "ring_arena_boulder_a", 31.874, 0, 13.203, 247.5 },
}

local log = {}
local function say(s) table.insert(log, s); print("[DenKit] " .. s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local function pend(name) return folder(folder(SS, "PendingAssets"), name) end
local function park(inst, bucket)
	if inst and inst.Parent then inst:SetAttribute("ParkedFrom", inst.Parent:GetFullName()); inst.Parent = pend(bucket) end
end

------------------------------------------------------------------------------------------------ 1. templates
local KIT = SS:WaitForChild("_IncomingDenKit"):FindFirstChildWhichIsA("Model")
assert(KIT, "den_kit model missing: insert asset 133869302337166 into ServerStorage._IncomingDenKit")
local function sa(set, alpha)
	local s = Instance.new("SurfaceAppearance")
	s.ColorMap = "rbxassetid://" .. set.C
	if set.N then s.NormalMap = "rbxassetid://" .. set.N end
	if set.R then s.RoughnessMap = "rbxassetid://" .. set.R end
	if set.M then s.MetalnessMap = "rbxassetid://" .. set.M end
	if alpha then s.AlphaMode = Enum.AlphaMode.Transparency end
	return s
end
local FAM = {
	HollowSand = sa(IMG.sand), HollowSandstone = sa(IMG.stone), Desert = sa(IMG.desert), GateLeaf = sa(IMG.desert),
	Rotor = sa(IMG.desert), HollowScrub = sa(IMG.scrub, true),
	HollowAdobe = sa({ C = IMG.adobe.C, N = IMG.sand.N, R = IMG.sand.R }),
}
local TPL = {}      -- asset -> { MeshPart templates }
for _, p in KIT:GetDescendants() do
	if p:IsA("MeshPart") then
		local fam = p.Name:match("_(%a+)$")
		local asset = p.Name:sub(1, #p.Name - #fam - 1)
		for _, c in p:GetChildren() do if c:IsA("SurfaceAppearance") then c:Destroy() end end
		if fam == "Bulbs" then
			p.Material, p.Color = Enum.Material.Neon, RGB(255, 214, 150)
		else
			FAM[fam]:Clone().Parent = p
		end
		p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery = true, false, false, false
		p.CollisionFidelity = Enum.CollisionFidelity.Box
		pcall(function() p.RenderFidelity = Enum.RenderFidelity.Automatic end)
		if fam == "HollowScrub" then pcall(function() p.DoubleSided = true end); p.Transparency = 0 end
		p.CastShadow = math.max(p.Size.X, p.Size.Y, p.Size.Z) >= 4 and not asset:find("border") and not asset:find("path_tile")
		TPL[asset] = TPL[asset] or {}
		table.insert(TPL[asset], p)
	end
end

local nMesh, nBox, nLight = 0, 0, 0
local function put(asset, pivotCF, parent, noCollide)
	local m = Instance.new("Model")
	m.Name = asset
	for _, t in assert(TPL[asset], "no template " .. asset) do
		local c = t:Clone()
		c.CFrame = pivotCF * CF(CENTRE[t.Name]) * ROT
		c.Parent = m
		nMesh += 1
	end
	if not noCollide then
		for _, b in BOXES[asset] or {} do
			local p = Instance.new("Part")
			p.Name = "Col_" .. b[1]
			p.Size, p.CFrame = V3(b[2], b[3], b[4]), pivotCF * CF(b[5], b[6], b[7])
			p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow, p.Transparency = true, true, true, false, false, 1
			p.Parent = m
			nBox += 1
		end
	end
	m.WorldPivot = pivotCF
	m.Parent = parent
	return m
end
local function light(model, range, bright)
	local bulb = model:FindFirstChild(model.Name .. "_Bulbs")
	if not bulb then return end
	local l = Instance.new("PointLight")
	l.Range, l.Brightness, l.Color, l.Shadows = range, bright, RGB(255, 214, 150), false
	l.Parent = bulb
	nLight += 1
end
local function yaw(deg) return CFrame.Angles(0, math.rad(deg), 0) end

------------------------------------------------------------------------------------------------ 2. den plots
local SHELLS = { "den_shell_a", "den_shell_b", "den_shell_c" }
local plots = CS:GetTagged("DenPlot")
table.sort(plots, function(a, b) return a:GetAttribute("PlotIndex") < b:GetAttribute("PlotIndex") end)
for _, plot in plots do
	local idx = plot:GetAttribute("PlotIndex")
	if idx > LIMIT then continue end
	local old = plot:FindFirstChild("Kit"); if old then old:Destroy() end
	local base = plot:FindFirstChild("PlotBase")
	local top = base.CFrame * CF(0, base.Size.Y / 2, 0)
	local kit = Instance.new("Model"); kit.Name = "Kit"; kit.Parent = plot
	for _, pc in PLOT_PIECES do
		local m = put(pc[1], top * CF(pc[2], pc[3], pc[4]) * yaw(pc[5]), kit)
		if pc[1] == "den_gate" then light(m, 12, 0.8) end
	end
	for _, c in { { -19.5, -19.5 }, { 19.5, -19.5 }, { 19.5, 19.5 }, { -19.5, 19.5 } } do put("den_border_pillar", top * CF(c[1], 0, c[2]), kit) end
	local shell = put(SHELLS[(idx - 1) % 3 + 1], top, kit)
	light(shell, 12, 0.8)
	-- graybox visuals -> PendingAssets; PlotBase stays as the invisible walk collider + PrimaryPart
	base.Transparency = 1
	for _, n in { "BurrowEntrance", "Fence_Back", "Fence_L", "Fence_R" } do park(plot:FindFirstChild(n), "GrayboxHollow_DenPlots") end
	local door = plot:FindFirstChild("DenDoor")
	if door then
		for _, d in door:GetChildren() do
			if d.Name == "Post" or d.Name == "Lintel" then park(d, "GrayboxHollow_DenDoors") end
		end
		door.PrimaryPart.Transparency = 1 -- Panel = DenDoor pivot; the kit GateLeaf is the visual
	end
	local sign = plot:FindFirstChild("PlotSign")
	if sign then -- label moves onto the gate's sign board (local (0, 10.3, -19.5), faces the road)
		sign.Size, sign.CFrame, sign.Transparency = V3(6.4, 1.6, 0.2), top * CF(0, 10.3, -19.5 - 0.5), 1
	end
	local jar = plot:FindFirstChild("CrumbJar")
	if jar and not jar:GetAttribute("MovedForKit") then -- was inside the shell hill (local -12, 14)
		jar:PivotTo(CF(top:VectorToWorldSpace(V3(-5, 0, 1))) * jar:GetPivot()) -- local (-12, 14) -> (-17, 15), beside the hill
		jar:SetAttribute("MovedForKit", true)
	end
	if idx % 4 == 0 then task.wait() end
end

------------------------------------------------------------------------------------------------ 3. shared dressing root
local root = folder(WS, "StaticGeometry")
local oldRoot = root:FindFirstChild("DenKit"); if oldRoot then oldRoot:Destroy() end
local DK = Instance.new("Model"); DK.Name = "DenKit"; DK.Parent = root
local function sub(name, mode)
	local m = Instance.new("Model"); m.Name = name
	if mode then pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode[mode] end) end
	m.Parent = DK; return m
end
local geo = root:FindFirstChild("HollowGeo")
local rp = RaycastParams.new()
rp.FilterType = Enum.RaycastFilterType.Include
do
	local inc = { WS.Terrain }
	for _, d in geo:GetDescendants() do
		if d:IsA("BasePart") and (d.Name:find("Paving") or d.Name:find("Path") or d.Name:find("Road")) then table.insert(inc, d) end
	end
	rp.FilterDescendantsInstances = inc
end
local function ground(x, z)
	local hit = WS:Raycast(V3(x, 120, z), V3(0, -240, 0), rp)
	return if hit then hit.Position.Y else 0
end
local function at(x, z, deg, sink) return CF(x, ground(x, z) - (sink or 0), z) * yaw(deg or 0) end

------------------------------------------------------------------------------------------------ 4. Burrow Ring arena
local ARENA_C = CF(-254, 0, 0)
local arena = sub("BurrowRingArena", "Atomic")
for _, pc in ARENA_PIECES do put(pc[1], ARENA_C * CF(pc[2], pc[3], pc[4]) * yaw(pc[5]), arena) end
local ringGeo = geo and geo:FindFirstChild("BurrowRingGeo")
if ringGeo then
	for _, d in ringGeo:GetChildren() do
		if d.Name == "OasisRim" or d.Name == "OasisWater" or d.Name:match("^Bench.*_[45]$") then park(d, "GrayboxHollow_Arena") end
	end
end

------------------------------------------------------------------------------------------------ 5. hub plaza + ring + outskirts dressing
local HUB = { -- {asset, x, z, yaw}
	{ "hol_light_pole", 26, -28, 0 }, { "hol_light_pole", 26, 28, 0 }, { "hol_light_pole", -26, -20, 0 }, { "hol_light_pole", -26, 24, 0 },
	{ "hol_light_pole", 70, 0, 0 }, { "hol_light_pole", -60, -18, 0 }, { "hol_light_pole", -60, 18, 0 },
	{ "hol_water_tower", 66, 66, 20 }, { "hol_windmill", -66, -68, 30 },
	{ "hol_supply_pile", 70, -50, 90 }, { "hol_crate", 61, -47, 10 }, { "hol_crate", 61.5, -43.4, -5 }, { "hol_barrel", 44, -40, 0 },
	{ "hol_barrel", 41.3, -41.6, 40 }, { "hol_succulent_agave", -30, 64, 0 }, { "hol_succulent_agave", 44, 68, 30 },
	{ "hol_succulent_agave", -70, 44, 60 }, { "hol_succulent_agave", -70, -26, 15 }, { "hol_succulent_column", 70, 48, 0 },
	{ "hol_succulent_column", -46, 66, 50 }, { "hol_succulent_column", -70, 58, 120 }, { "hol_shrub_a", 74, 74, 0 },
	{ "hol_shrub_b", -74, -50, 40 }, { "hol_tumbleweed", -60, 60, 0 },
}
for x = -76, -20, 8 do table.insert(HUB, { "hol_path_tile", x, 0, 0 }) end
local RING = {
	{ "hol_rock_a", -330, 90, 20 }, { "hol_rock_b", -170, -100, 0 }, { "hol_rock_c", -360, -100, 40 }, { "hol_rock_a", -150, 30, -30 },
	{ "hol_rock_b", -300, -110, 80 }, { "hol_rock_c", -200, 110, 10 }, { "hol_shrub_a", -320, -20, 0 }, { "hol_shrub_b", -190, 20, 30 },
	{ "hol_shrub_a", -350, 40, 60 }, { "hol_shrub_b", -160, -60, 90 }, { "hol_shrub_a", -230, 95, 120 }, { "hol_shrub_b", -280, -95, 150 },
	{ "hol_succulent_agave", -310, 110, 0 }, { "hol_succulent_agave", -140, 100, 40 }, { "hol_succulent_column", -370, 10, 0 },
	{ "hol_succulent_column", -130, -20, 70 }, { "hol_supply_pile", -370, -60, 30 }, { "hol_crate", -364, -66, 0 },
	{ "hol_barrel", -376, -53, 0 }, { "hol_water_tower", -380, 108, 15 }, { "hol_windmill", -130, -108, 200 },
	{ "hol_tumbleweed", -220, -110, 0 }, { "hol_tumbleweed", -300, 20, 0 },
}
for _, x in { -150, -254, -358 } do
	table.insert(RING, { "hol_light_pole", x, 118, 0 }); table.insert(RING, { "hol_light_pole", x, -118, 0 })
end
for _, z in { -60, 60 } do
	table.insert(RING, { "hol_light_pole", -386, z, 0 }); table.insert(RING, { "hol_light_pole", -122, z, 0 })
end
local hubM, ringM = sub("HubDressing", "Atomic"), sub("RingDressing")
for _, d in HUB do
	local m = put(d[1], at(d[2], d[3], d[4]), hubM)
	if d[1] == "hol_light_pole" then light(m, 16, 1) end
end
for _, d in RING do
	local m = put(d[1], at(d[2], d[3], d[4]), ringM)
	if d[1] == "hol_light_pole" then light(m, 16, 1) end
end
-- outskirts: seeded scatter on the dunes outside the walls (unreachable: no collision boxes)
local outM = sub("Outskirts")
local rng = Random.new(20261206)
local OUT = { { "hol_rock_a", 16 }, { "hol_rock_b", 14 }, { "hol_rock_c", 14 }, { "hol_shrub_a", 16 }, { "hol_shrub_b", 14 },
	{ "hol_tumbleweed", 10 }, { "hol_succulent_agave", 6 }, { "hol_succulent_column", 6 } }
local nOut = 0
for _, o in OUT do
	local placed, tries = 0, 0
	while placed < o[2] and tries < 400 do
		tries += 1
		local x, z = rng:NextNumber(-700, 300), rng:NextNumber(-420, 420)
		local dx = math.max(-500 - x, 0, x - 100); local dz = math.max(-220 - z, 0, z - 220)
		local d = math.sqrt(dx * dx + dz * dz)
		if d < 14 or d > 260 then continue end
		local s = rng:NextNumber(0.85, 1.6)
		local m = put(o[1], at(x, z, rng:NextNumber(0, 360), 0.25), outM, true)
		if s ~= 1 then pcall(function() m:ScaleTo(s) end) end
		placed += 1; nOut += 1
	end
end

------------------------------------------------------------------------------------------------ 6. checks
local keep = {}
for _, t in { "BuildVolume", "DoorPath", "TrolleyPad", "TunnelArrival", "HollowMarket", "UpgradeBoard", "GadgetBurrow", "GadgetBench", "RideDock", "LoosePile" } do
	for _, inst in CS:GetTagged(t) do table.insert(keep, { t, inst }) end
end
for _, s in WS:GetDescendants() do if s:IsA("SpawnLocation") then table.insert(keep, { "Spawn", s }) end end
local function aabb(inst)
	if inst:IsA("BasePart") then return inst.CFrame, inst.Size end
	return inst:GetBoundingBox()
end
local function overlaps(cf1, s1, cf2, s2, margin)
	-- conservative axis-aligned test on world AABBs
	local function box(cf, s)
		local h = (cf.RightVector * s.X):Abs() + (cf.UpVector * s.Y):Abs() + (cf.LookVector * s.Z):Abs()
		return cf.Position - h / 2, cf.Position + h / 2
	end
	local a0, a1 = box(cf1, s1); local b0, b1 = box(cf2, s2)
	return a0.X < b1.X + margin and a1.X > b0.X - margin and a0.Y < b1.Y and a1.Y > b0.Y and a0.Z < b1.Z + margin and a1.Z > b0.Z - margin
end
local hits = {}
for _, c in DK:GetDescendants() do
	if c:IsA("Part") and c.Name:sub(1, 4) == "Col_" then
		for _, k in keep do
			local kcf, ks = aabb(k[2])
			if overlaps(c.CFrame, c.Size, kcf, ks, k[1] == "Spawn" and 2 or 0) then table.insert(hits, c.Parent.Name .. "." .. c.Name .. " x " .. k[1]) end
		end
	end
end
-- plot kits vs their own BuildVolume / DoorPath (shell Step is the only expected touch: floor-level, 1 stud)
for _, plot in plots do
	local kit = plot:FindFirstChild("Kit")
	if not kit then continue end
	local bv, dp
	for _, d in plot:GetDescendants() do
		if CS:HasTag(d, "BuildVolume") then bv = d elseif CS:HasTag(d, "DoorPath") then dp = d end
	end
	for _, c in kit:GetDescendants() do
		if c:IsA("Part") and c.Name:sub(1, 4) == "Col_" and c.Name ~= "Col_Step" then
			for _, v in { bv, dp } do
				if v and overlaps(c.CFrame, c.Size, v.CFrame, v.Size, -0.05) then table.insert(hits, plot.Name .. "." .. c.Parent.Name .. "." .. c.Name .. " x " .. v.Name) end
			end
		end
	end
end
-- gate opening raycast: 3 heights x 3 offsets through every den gate (must be clear of collidable parts)
local blocked = 0
local cast = RaycastParams.new(); cast.FilterType = Enum.RaycastFilterType.Exclude; cast.RespectCanCollide = true
cast.FilterDescendantsInstances = { WS.Terrain }
for _, plot in plots do
	local base = plot:FindFirstChild("PlotBase")
	local top = base.CFrame * CF(0, base.Size.Y / 2, 0)
	for _, x in { -2, 0, 2 } do
		for _, y in { 1.5, 4, 7 } do
			local from = (top * CF(x, y, -24)).Position
			local to = (top * CF(x, y, -14)).Position
			if WS:Raycast(from, to - from, cast) then blocked += 1 end
		end
	end
end
local tri = 0
for _, d in WS:GetDescendants() do if d:IsA("BasePart") then tri += 1 end end
say(("placed %d MeshParts, %d collision boxes, %d PointLights, %d outskirts props; workspace BaseParts %d"):format(nMesh, nBox, nLight, nOut, tri))
say(("keep-clear: %d overlap(s)%s"):format(#hits, #hits > 0 and (": " .. table.concat(hits, "; "):sub(1, 900)) or ""))
say(("den gate rays blocked: %d / %d"):format(blocked, #plots * 9))
local tags = {}
for _, t in { "DenPlot", "BuildVolume", "DoorPath", "DenDoor", "LoosePile", "CrumbJar", "RideDock", "TrolleyPad", "TunnelArrival", "HollowSafeZone", "BurrowRing" } do
	table.insert(tags, t .. "=" .. #CS:GetTagged(t))
end
say("tags: " .. table.concat(tags, " "))
return table.concat(log, "\n")
