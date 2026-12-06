--!nocheck
--[[
PolishHollowLandscape.luau  (world-builder, 2026-12-06, v1)  THE HOLLOW place only (placeId 90576063174246), Edit mode.
Run order: BuildHollowLayout -> PlaceDenKit -> HideHollowGraybox -> RelayoutHollowDens -> PlaceHollowDressing
           -> PolishHollowLandscape (this).
Owner art note: the approved layout (20 dens, trails, hub, sightline blocking) stays; the LOOK was "placed" (polka-dot
mesas, square cliff rim, three-panel canyon boxes, flat sand, ~120 lights). Nothing here moves a DenPlot, gate,
marker or TrailNode; every new solid is kept off plots (+14), trails (+8), hub, arena and ponds.

How to run: this file is a ModuleScript body. Paste it into ServerStorage.PolishHollowLandscape (ModuleScript) and
call  require(ServerStorage.PolishHollowLandscape:Clone())(STEP, ARG)  for each STEP in order (each call stays short):
  prep, terrain {1,100}, terrain {101,272}, hubtrails, resnap, formations, edges, nooks, plants, lights, colliders,
  trim, remesh, checks.  Not idempotent for terrain heights: "terrain" adds dunes on top of the v2 ground, so re-run
  it only with ARG[3] = true (materials only) or after re-running RelayoutHollowDens terrain.
  (2026-12-06 run: the same steps were executed piecewise through the Studio MCP; the edge fade was applied as a
  follow-up pass and is folded into "terrain" here.)
  "prep"        terrain material colours; records each Scatter/TrailFurniture/DenSpot piece's height above ground
  "terrain"     ARG = {from, to, matOnly} chunk indices 1..272 (128-stud chunks over x -1152..1024, z -1024..1024):
                dune fields (elongated crests, faded to 0 near trails/plots/hub/ponds/arena), canyon-nook banks,
                materials: compact trail Ground (noisy edge), reddish Sandstone hardpan patches + scree round the
                formations, pale Salt dune crests, Grass/LeafyGrass rings round the oasis ponds
  "resnap"      re-seats every recorded piece on the new ground
  "formations"  replaces the 69 evenly spread mesas: the old blocker spots become nodes; nodes within LINK studs join
                into ranges (MST ridges of linked mesas), big layered massifs (core + stacked top) on 3+ node ranges,
                buttes on singles, clustered base rocks, varied scale/yaw/tilt, sunk 12-30 %; MeshParts collide
                themselves (Hull) so no extra collision boxes; then extra buttes on any den pair still in sight until
                the blocked count is >= the v2 count; Scatter pieces inside a formation are removed
  "edges"       replaces the square cliff rim: a rounded-corner double ring (inner cliffs staggered + jittered, the
                corner arcs collide and round the playable corners away; outer mesa/cliff row 75-115 tall) and a far
                horizon ring of scaled-up mesas on the terrain border (RenderFidelity Performance, no shadows,
                StreamingMesh LOD so it stays visible when streamed out)
  "nooks"       canyon dens: the 3-panel U becomes an overlapping horseshoe of cliffs at varied angles/heights with a
                mesa back row, boulder scatter at the base and sand-drift talus at the mouth (the terrain bank from
                "terrain" is the slope into the nook); the front stays open to the gate and trail
  "plants"      dry grass + wildflower clusters along trail edges, grass/flower/willow ring round each oasis pond
  "lights"      PointLights: keep the hub + the 5 oasis den lanterns (<= 30); every other lantern stays a Neon mesh
  "hubtrails"   hub ring road (r 84..112) repainted with the smooth trail edge (the v2 paint was stair-stepped)
  "colliders"   props with Col_ boxes: their biggest MeshPart collides itself (Hull) and the boxes go (-253 parts)
  "trim"        ARG = {budget}: smallest base rocks / outer-row masses removed until BaseParts <= budget (4,404)
  "remesh"      forces Studio to rebuild cached terrain meshes after the colour change (editor-only cosmetic)
  "checks"      keep-clear overlaps, trail-link rays (a hull on a trail is nudged away, parked if that fails),
                sightlines, totals
Pass 3 (place v29): the 2026-12-06 run had Destroy()'d removed pieces; they were rebuilt from the same RNG/keep-out
maps and parked in PendingAssets.HollowPolish_Removed (Scatter 158, RimOuter 70, FormationRocks 36); this script now
parks (park()) instead. Den floors pass 3 (Floor2 models): talus at every cliff foot, boulder groups, shrubs/grass,
path-edge rocks around Den 4 and the 5 canyon dens, Den 4 floor undulation; paid for by parking far-desert scatter
(> 110 from plots, > 35 from trails) in HollowPolish_Removed.FarScatter.
Pass 2 (review of 29_hollow_after_den04; place v28): "cliffsv2" (v2 Blender cliffs/mesas swapped in place with random
mirror/yaw/non-uniform scale; rim end pieces -> shortened straights), "oases", "floors", then "trim" {4404} and
"checks" (one formation mesa was widened x1.12-1.48 on X/Z so den pair 5-19 stays blocked: 61/67).
Result 2026-12-06 (place v26): 20 formations (largest range 24 nodes) + 2 sightline buttes, 61/67 den pairs blocked
at eye 5 (v2 layout measured the same way: 60/67; v2 offline figure 55/67), 59/67 at eye 12; rim 192 inner (14
colliding corner pieces) + 111 outer + 51 horizon; 5 nooks 86 pieces; 180 plants; lights 120 -> 20; BaseParts
4,404 -> 4,402, MeshParts 2,741 -> 3,126; keep-clear 0, 270/270 trail links clear.
]]
local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")
local V3, CF = Vector3.new, CFrame.new
local ROT = CFrame.Angles(0, math.pi, 0)
local X0, X1, Z0, Z1 = -1100, 900, -950, 950
local SEED, LINK = 20261229, 200
local T = WS.Terrain
local M = Enum.Material

local IMG = {
	sand = { C = 76260757926052, N = 122091329454672, R = 75494420366138 },
	stone = { C = 70576334252389, N = 75885077929231, R = 73042568468264 },
	scrub = { C = 84811946265002, N = 83286325197268, R = 87046320984172 },
	props = { C = 90147076982431, N = 137315691650893, R = 122389202944561, M = 98993989987171 },
}
local CENTRE = { -- hollow_dressing_PartCentres.json (asset pivot frame, Roblox axes)
	hd_mesa_s_HollowSandstone = V3(1.446, 4.222, -0.502),
	hd_mesa_m_HollowSandstone = V3(-1.49, 7.196, -0.855),
	hd_mesa_l_HollowSandstone = V3(-1.116, 11.184, -2.227),
	hd_cliff_straight_HollowSandstone = V3(0, 12.808, 3.605),
	hd_cliff_end_HollowSandstone = V3(-8, 12.704, 2.959),
	hd_sand_drift_HollowSand = V3(0, 0.6, -1.496),
	hd_desert_willow_HollowProps = V3(0.047, 3.777, 0.685),
	hd_desert_willow_HollowScrub = V3(0.38, 7.164, -0.27),
	hd_wildflowers_a_HollowScrub = V3(0.026, 0.764, -0.018),
	hd_wildflowers_b_HollowScrub = V3(-0.027, 0.715, -0.173),
	hd_grass_tuft_HollowScrub = V3(-0.202, 0.75, -0.03),
}
local RAD = { hd_mesa_l = 20, hd_mesa_m = 14, hd_mesa_s = 8, hd_cliff_straight = 16, hd_cliff_end = 8 } -- footprint radius at scale 1
local HGT = { hd_mesa_l = 20.6, hd_mesa_m = 13.2, hd_mesa_s = 7.8, hd_cliff_straight = 25.6, hd_cliff_end = 25.4 }
local PONDS = { { 826.11, 783.44 }, { -175.75, -820.73 }, { 446.74, 453.11 }, { -964.76, 342.37 }, { 726.23, -318.68 } } -- r 15
local BLOCKERS = { -- PlaceHollowDressing v2 sightline mesas {asset, x, z, yaw, scale, den}: they become formation nodes
	{ "hd_mesa_l", -987.66, -837.76, -105.28, 2.2, 1 }, { "hd_mesa_m", -952.92, -777.75, 67.81, 1.6, 1 },
	{ "hd_mesa_l", -37.73, 827.15, 20.67, 2.2, 5 }, { "hd_mesa_m", 16.59, 784.06, 225.81, 1.6, 5 },
	{ "hd_mesa_l", -572.82, 499.75, -61.87, 2.2, 9 }, { "hd_mesa_m", -508.13, 524.71, 249.75, 1.6, 9 },
	{ "hd_mesa_l", -1014.54, -474.63, -150.27, 2.2, 13 }, { "hd_mesa_m", -945.32, -478.64, 259.86, 1.6, 13 },
	{ "hd_mesa_l", -406.19, 913.56, 9.96, 2.2, 17 }, { "hd_mesa_m", -471.89, 891.4, 346.18, 1.6, 17 },
	{ "hd_mesa_m", -836.75, -409.49, 350.79, 1.84, 0 }, { "hd_mesa_l", -378.45, -836.69, 287.57, 1.8, 0 },
	{ "hd_mesa_l", -721.85, -666.04, 53.51, 1.7, 0 }, { "hd_mesa_l", -875.29, 310, 328.49, 2.39, 0 },
	{ "hd_mesa_m", -612.35, 808.52, 228.95, 2.56, 0 }, { "hd_mesa_l", 725.79, -274.21, 186, 2.37, 0 },
	{ "hd_mesa_l", 316.2, -823.19, 53.99, 1.63, 0 }, { "hd_mesa_l", 532.54, -624.34, 147.03, 2.03, 0 },
	{ "hd_mesa_l", 473.07, 809.12, 334.86, 1.92, 0 }, { "hd_mesa_m", 771.53, 240.79, 235.59, 1.99, 0 },
	{ "hd_mesa_m", 664.13, 697.41, 346.69, 2.29, 0 }, { "hd_mesa_l", 660.46, 605.13, 200.48, 1.71, 0 },
	{ "hd_mesa_m", 451.79, 625.56, 292.28, 1.93, 0 }, { "hd_mesa_l", -335.04, 560.8, 116.98, 1.85, 0 },
	{ "hd_mesa_m", 178.59, 631.27, 104.97, 2.57, 0 }, { "hd_mesa_l", -143.32, 502.58, 2.79, 2.18, 0 },
	{ "hd_mesa_l", 117.96, 519.75, 270.63, 2.29, 0 }, { "hd_mesa_l", -163.43, 766.6, 139.19, 1.96, 0 },
	{ "hd_mesa_l", 32.18, 557.64, 327.75, 1.62, 0 }, { "hd_mesa_l", -657.72, 197.11, 175.45, 2.17, 0 },
	{ "hd_mesa_l", -503.2, -239.67, 165.85, 2.21, 0 }, { "hd_mesa_l", -648.63, -482.87, 61.52, 2.32, 0 },
	{ "hd_mesa_l", 472.09, -275.71, 44.32, 2.29, 0 }, { "hd_mesa_m", 597.98, 193.87, 357.77, 2.57, 0 },
	{ "hd_mesa_l", 292.78, 263.59, 119.03, 1.97, 0 }, { "hd_mesa_m", 39.86, -666.16, 343.24, 2.4, 0 },
	{ "hd_mesa_l", -272.83, -821.98, 292.51, 1.92, 0 }, { "hd_mesa_m", -400.83, -95.57, 70, 2.11, 0 },
	{ "hd_mesa_m", -464.55, 329.62, 60.01, 2.1, 0 }, { "hd_mesa_m", -316.9, 455.63, 16.5, 2.53, 0 },
	{ "hd_mesa_l", -134.73, -382.39, 350.32, 2.09, 0 }, { "hd_mesa_m", 100.01, -257.09, 3.03, 2, 0 },
	{ "hd_mesa_m", 335.18, -102.76, 349.75, 1.95, 0 }, { "hd_mesa_m", 156.17, 139.17, 346.53, 2.42, 0 },
	{ "hd_mesa_m", -331.53, -167.01, 16.23, 2.41, 0 }, { "hd_mesa_l", -196.21, -80.04, 116.46, 1.66, 0 },
	{ "hd_mesa_l", -86.68, 236.3, 149.1, 1.99, 0 }, { "hd_mesa_l", 373, 329.69, 227.54, 1.72, 0 },
	{ "hd_mesa_m", -662.22, -152.09, 268.35, 2.36, 0 }, { "hd_mesa_l", -941.85, 53.09, 11.71, 1.86, 0 },
	{ "hd_mesa_l", -833.64, -543.5, 108.56, 2.27, 0 }, { "hd_mesa_l", -534.4, 194.42, 247.35, 1.75, 0 },
	{ "hd_mesa_m", -375.91, 397.97, 15.33, 1.92, 0 }, { "hd_mesa_m", -187.28, 205.98, 205.78, 2.1, 0 },
	{ "hd_mesa_l", 199.6, 291.35, 79.62, 1.99, 0 }, { "hd_mesa_m", 475.33, -70.12, 138.12, 2.19, 0 },
	{ "hd_mesa_l", -574.36, 687.17, 246.27, 1.94, 0 }, { "hd_mesa_l", -214.26, 642, 212.4, 1.85, 0 },
	{ "hd_mesa_m", 511.38, -498.48, 87.31, 2.06, 0 }, { "hd_mesa_s", -861.05, -636.26, 222.33, 1.59, 0 },
	{ "hd_mesa_m", -512.47, -58.59, 44.98, 1.58, 0 }, { "hd_mesa_m", -888.56, -364.63, 59.11, 1.63, 0 },
	{ "hd_mesa_s", 527.93, -868.43, 76.75, 1.5, 0 }, { "hd_mesa_s", -377.29, 747.45, 184.49, 1.98, 0 },
	{ "hd_mesa_s", 733.68, 520.78, 118.08, 1.64, 0 }, { "hd_mesa_m", -1025.84, 13.34, 92.54, 1.56, 0 },
	{ "hd_mesa_m", -129.73, 855.59, 13, 1.54, 0 }, { "hd_mesa_s", -429.46, 422.3, 255.63, 2.36, 0 },
	{ "hd_mesa_m", 794.83, 671.34, 341.99, 2.12, 0 }, { "hd_mesa_s", -279.13, 588.42, 359.58, 1.86, 0 },
}

local log = {}
local function say(s) table.insert(log, s); print("[Polish] " .. s) end
local function ss(a, b, x) local t = math.clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t) end
local function yaw(deg) return CFrame.Angles(0, math.rad(deg), 0) end
local function yawZ(dx, dz) return math.deg(math.atan2(dx, dz)) end -- local +Z toward (dx, dz)
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local HD = WS.StaticGeometry.HollowDressing
-- project rule: never delete placed content, park it (ServerStorage.PendingAssets.HollowPolish_Removed.<group>)
local function park(inst, group, why)
	local f = folder(folder(folder(SS, "PendingAssets"), "HollowPolish_Removed"), group)
	inst:SetAttribute("ParkedWhy", why); inst:SetAttribute("ParkedFrom", inst.Parent and inst.Parent:GetFullName() or "?")
	inst.Parent = f
end

------------------------------------------------------------------------------------------------ shared data
local rpT = RaycastParams.new(); rpT.FilterType = Enum.RaycastFilterType.Include; rpT.FilterDescendantsInstances = { T }
local function groundY(x, z)
	local hit = WS:Raycast(V3(x, 300, z), V3(0, -600, 0), rpT)
	return if hit then hit.Position.Y else 0, hit ~= nil
end
local function gmin(x, z, r)
	local m = groundY(x, z)
	for _, o in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do m = math.min(m, (groundY(x + o[1] * r * 0.6, z + o[2] * r * 0.6))) end
	return m
end
local TOPS, SPOT = {}, {}
for _, plot in CS:GetTagged("DenPlot") do TOPS[plot:GetAttribute("PlotIndex")] = plot.PrimaryPart.CFrame * CF(0, 0.5, 0) end
for _, d in HD.DenSpots:GetChildren() do
	local i, kind = d.Name:match("^DenSpot_(%d+)_(%a+)$")
	if i then SPOT[tonumber(i)] = kind end
end
local function plotDist(x, z, only)
	local m = math.huge
	for i, top in TOPS do
		if only == nil or only == i then
			local l = top:PointToObjectSpace(V3(x, top.Y, z))
			local dx, dz = math.max(math.abs(l.X) - 26, 0), math.max(math.abs(l.Z) - 26, 0)
			m = math.min(m, math.sqrt(dx * dx + dz * dz))
		end
	end
	return m
end
local SEGH, HC = {}, 64 -- trail segments from the TrailNode graph, hashed
do
	local nodes = {}
	for _, n in CS:GetTagged("TrailNode") do nodes[n:GetAttribute("NodeId")] = n end
	for id, n in nodes do
		for sid in string.gmatch(n:GetAttribute("Links") or "", "%d+") do
			local o = nodes[tonumber(sid)]
			if o and id < tonumber(sid) then
				local a, b = V3(n.Position.X, 0, n.Position.Z), V3(o.Position.X, 0, o.Position.Z)
				local s = { a, b }
				for gx = math.floor((math.min(a.X, b.X) - HC) / HC), math.floor((math.max(a.X, b.X) + HC) / HC) do
					for gz = math.floor((math.min(a.Z, b.Z) - HC) / HC), math.floor((math.max(a.Z, b.Z) + HC) / HC) do
						local k = gx * 4096 + gz
						SEGH[k] = SEGH[k] or {}
						table.insert(SEGH[k], s)
					end
				end
			end
		end
	end
end
local function trailDist(x, z)
	local list = SEGH[math.floor(x / HC) * 4096 + math.floor(z / HC)]
	if not list then return 999 end
	local m = 999
	for _, sg in list do
		local a, b = sg[1], sg[2]
		local vx, vz = b.X - a.X, b.Z - a.Z
		local t = math.clamp(((x - a.X) * vx + (z - a.Z) * vz) / (vx * vx + vz * vz + 1e-6), 0, 1)
		m = math.min(m, math.sqrt((x - a.X - t * vx) ^ 2 + (z - a.Z - t * vz) ^ 2))
	end
	return m
end
local function pondDist(x, z)
	local m = math.huge
	for _, p in PONDS do m = math.min(m, math.sqrt((x - p[1]) ^ 2 + (z - p[2]) ^ 2) - 15) end
	return m
end
local function okSolid(x, z, r) -- formation piece keep-outs
	if x < X0 + r * 0.4 or x > X1 - r * 0.4 or z < Z0 + r * 0.4 or z > Z1 - r * 0.4 then return false end
	if math.sqrt(x * x + z * z) < 135 + r then return false end
	if math.sqrt(x * x + (z + 210) ^ 2) < 60 + r then return false end
	if pondDist(x, z) < 20 + r then return false end
	return plotDist(x, z) > r + 14 and trailDist(x, z) > r + 8
end

------------------------------------------------------------------------------------------------ templates
local function sa(set, alpha)
	local s = Instance.new("SurfaceAppearance")
	s.ColorMap = "rbxassetid://" .. set.C
	if set.N then s.NormalMap = "rbxassetid://" .. set.N end
	if set.R then s.RoughnessMap = "rbxassetid://" .. set.R end
	if set.M then s.MetalnessMap = "rbxassetid://" .. set.M end
	if alpha then s.AlphaMode = Enum.AlphaMode.Transparency end
	return s
end
local FAM = { HollowSand = sa(IMG.sand), HollowSandstone = sa(IMG.stone), HollowProps = sa(IMG.props), HollowScrub = sa(IMG.scrub, true) }
local TPL, TPLH = {}, {} -- asset -> {MeshPart}; TPLH = self-colliding Hull copies
do
	local KIT = SS._IncomingHollowDressing:FindFirstChildWhichIsA("Model")
	for _, p in KIT:GetDescendants() do
		if p:IsA("MeshPart") and CENTRE[p.Name] then
			local fam = p.Name:match("_(%a+)$")
			local asset = p.Name:sub(1, #p.Name - #fam - 1)
			local c = p:Clone()
			for _, ch in c:GetChildren() do ch:Destroy() end
			FAM[fam]:Clone().Parent = c
			c.Anchored, c.CanCollide, c.CanTouch, c.CanQuery = true, false, false, false
			c.CollisionFidelity = Enum.CollisionFidelity.Box
			pcall(function() c.RenderFidelity = Enum.RenderFidelity.Automatic end)
			if fam == "HollowScrub" then pcall(function() c.DoubleSided = true end) end
			TPL[asset] = TPL[asset] or {}
			table.insert(TPL[asset], c)
			local h = c:Clone()
			h.CanCollide, h.CanQuery = true, true
			h.CollisionFidelity = Enum.CollisionFidelity.Hull
			TPLH[asset] = TPLH[asset] or {}
			table.insert(TPLH[asset], h)
		end
	end
	-- den-kit rocks (single MeshPart, placed by centre)
	local function rock(name, src)
		if not src then return end
		local c = src:Clone()
		for _, ch in c:GetChildren() do ch:Destroy() end
		FAM.HollowSandstone:Clone().Parent = c
		c.Anchored, c.CanTouch = true, false
		c.CanCollide, c.CanQuery = true, true
		c.CollisionFidelity = Enum.CollisionFidelity.Hull
		TPL[name] = { c }
	end
	local ring = SS.PendingAssets:FindFirstChild("DenKit_OldRingDressing", true)
	local dk = SS._IncomingDenKit:FindFirstChildWhichIsA("Model")
	for _, n in { "hol_rock_a", "hol_rock_b", "hol_rock_c" } do
		rock(n, (ring and ring:FindFirstChild(n .. "_HollowSandstone", true)) or dk:FindFirstChild(n .. "_HollowSandstone", true))
	end
	for _, n in { "ring_arena_boulder_a", "ring_arena_boulder_b" } do rock(n, dk:FindFirstChild(n .. "_HollowSandstone", true)) end
end
local ROCKS = {}
for _, n in { "hol_rock_a", "hol_rock_b", "hol_rock_c", "ring_arena_boulder_a", "ring_arena_boulder_b" } do if TPL[n] then table.insert(ROCKS, n) end end

local nMesh = 0
local function put(asset, pivotCF, s, collide, parent, perf)
	for _, t in assert((collide and TPLH or TPL)[asset], "no template " .. asset) do
		local c = t:Clone()
		c.Size = t.Size * s
		c.CFrame = pivotCF * CF(CENTRE[t.Name] * s) * ROT
		if perf then c.CastShadow = false; pcall(function() c.RenderFidelity = Enum.RenderFidelity.Performance end) end
		c.Parent = parent
		nMesh += 1
	end
end
local function putRock(name, x, z, s, sinkFrac, deg, parent, rng)
	local t = TPL[name][1]
	local c = t:Clone()
	c.Size = t.Size * s
	local gy = groundY(x, z)
	c.CFrame = CF(x, gy + c.Size.Y * (0.5 - sinkFrac), z) * yaw(deg) * CFrame.Angles(math.rad(rng:NextNumber(-12, 12)), 0, math.rad(rng:NextNumber(-12, 12)))
	if c.Size.Y < 3 then c.CanCollide = false; c.CanQuery = false end
	c.Parent = parent
	nMesh += 1
end
-- big pieces: pivot sits on the lowest ground under the footprint, sunk sinkFrac of its height, slightly tilted
local function putBig(asset, x, z, s, deg, sinkFrac, collide, parent, rng, perf)
	local gy = gmin(x, z, RAD[asset] * s)
	local cf = CF(x, gy - HGT[asset] * s * sinkFrac, z) * yaw(deg)
	if rng then cf *= CFrame.Angles(math.rad(rng:NextNumber(-4, 4)), 0, math.rad(rng:NextNumber(-4, 4))) end
	put(asset, cf, s, collide, parent, perf)
	return cf
end

------------------------------------------------------------------------------------------------ formation plan (deterministic)
local function planFormations()
	local rng = Random.new(SEED)
	local nodes = {}
	for _, b in BLOCKERS do table.insert(nodes, { x = b[2], z = b[3], den = b[6], s0 = b[5], a0 = b[1] }) end
	local parent = {}
	for i in nodes do parent[i] = i end
	local function find(i) while parent[i] ~= i do parent[i] = parent[parent[i]]; i = parent[i] end return i end
	for i = 1, #nodes do for j = i + 1, #nodes do
		local a, b = nodes[i], nodes[j]
		if (a.x - b.x) ^ 2 + (a.z - b.z) ^ 2 < LINK * LINK then parent[find(i)] = find(j) end
	end end
	local comps = {}
	for i in nodes do local r = find(i); comps[r] = comps[r] or {}; table.insert(comps[r], i) end
	local F = {} -- {pieces = {...}, n = node count}
	local keys = {}
	for k in comps do table.insert(keys, k) end
	table.sort(keys) -- deterministic order: "terrain" and "formations" must see the same plan
	for _, key in keys do
		local comp = comps[key]
		local f = { pieces = {}, n = #comp }
		local function try(asset, x, z, s, deg, kind)
			for k = 0, 3 do
				local s2 = s * (1 - 0.14 * k)
				for _, o in { { 0, 0 }, { 18, 0 }, { -18, 0 }, { 0, 18 }, { 0, -18 }, { 26, 26 }, { -26, -26 } } do
					local px, pz = x + o[1], z + o[2]
					if okSolid(px, pz, RAD[asset] * s2) then
						local p = { a = asset, x = px, z = pz, s = s2, yaw = deg, sink = rng:NextNumber(0.12, 0.3), kind = kind }
						table.insert(f.pieces, p)
						return p
					end
				end
			end
		end
		-- cores
		for _, i in comp do
			local n = nodes[i]
			local s = if #comp >= 3 then rng:NextNumber(2.7, 3.5) elseif #comp == 2 then rng:NextNumber(2.3, 2.9) else rng:NextNumber(2.0, 2.7)
			if n.den > 0 then s = math.max(s, 2.5) end
			local core = try("hd_mesa_l", n.x, n.z, s, rng:NextNumber(0, 360), "core")
			if core then
				if #comp >= 2 and rng:NextNumber() < 0.75 then -- layered massif: a stacked top tier
					core.top = { a = "hd_mesa_m", s = core.s * rng:NextNumber(0.5, 0.62), yaw = rng:NextNumber(0, 360),
						ox = rng:NextNumber(-0.2, 0.2) * RAD.hd_mesa_l * core.s, oz = rng:NextNumber(-0.2, 0.2) * RAD.hd_mesa_l * core.s }
				elseif rng:NextNumber() < 0.5 then
					core.top = { a = "hd_mesa_s", s = core.s * rng:NextNumber(0.7, 0.9), yaw = rng:NextNumber(0, 360), ox = 0, oz = 0 }
				end
				-- flank: a mid mesa leaning on the core
				if rng:NextNumber() < 0.6 then
					local ang = rng:NextNumber(0, math.pi * 2)
					local d = RAD.hd_mesa_l * core.s * 0.85
					try("hd_mesa_m", core.x + math.cos(ang) * d, core.z + math.sin(ang) * d, core.s * rng:NextNumber(0.55, 0.75), rng:NextNumber(0, 360), "flank")
				end
				-- base rocks cluster
				for _ = 1, rng:NextInteger(3, 5) do
					local ang = rng:NextNumber(0, math.pi * 2)
					local d = RAD.hd_mesa_l * core.s * rng:NextNumber(0.85, 1.2)
					local px, pz = core.x + math.cos(ang) * d, core.z + math.sin(ang) * d
					if rng:NextNumber() < 0.45 then
						local s2 = rng:NextNumber(0.6, 1.2)
						if okSolid(px, pz, 8 * s2) then table.insert(f.pieces, { a = "hd_mesa_s", x = px, z = pz, s = s2, yaw = rng:NextNumber(0, 360), sink = rng:NextNumber(0.15, 0.35), kind = "rock" }) end
					elseif #ROCKS > 0 then
						local s2 = rng:NextNumber(1.8, 3.6)
						if okSolid(px, pz, 4 * s2) then table.insert(f.pieces, { rock = ROCKS[rng:NextInteger(1, #ROCKS)], x = px, z = pz, s = s2, yaw = rng:NextNumber(0, 360), sink = rng:NextNumber(0.1, 0.3), kind = "rock" }) end
					end
				end
			end
		end
		-- ridges: MST over the component, linked mesas along each edge (a trail crossing leaves a natural pass)
		if #comp >= 2 then
			local inT, edges = { [comp[1]] = true }, {}
			for _ = 2, #comp do
				local best, bi, bj = math.huge, nil, nil
				for _, i in comp do if inT[i] then for _, j in comp do if not inT[j] then
					local d = (nodes[i].x - nodes[j].x) ^ 2 + (nodes[i].z - nodes[j].z) ^ 2
					if d < best then best, bi, bj = d, i, j end
				end end end end
				inT[bj] = true
				table.insert(edges, { nodes[bi], nodes[bj] })
			end
			for _, e in edges do
				local a, b = e[1], e[2]
				local dx, dz = b.x - a.x, b.z - a.z
				local L = math.sqrt(dx * dx + dz * dz)
				local n = math.floor((L - 60) / 70)
				for k = 1, n do
					local t = k / (n + 1)
					local lat = rng:NextNumber(-16, 16)
					local px, pz = a.x + dx * t - dz / L * lat, a.z + dz * t + dx / L * lat
					local big = rng:NextNumber() < 0.55
					try(big and "hd_mesa_l" or "hd_mesa_m", px, pz, big and rng:NextNumber(1.5, 2.2) or rng:NextNumber(1.9, 2.7),
						yawZ(dx, dz) + 90 + rng:NextNumber(-28, 28), "ridge")
				end
			end
		end
		if #f.pieces > 0 then table.insert(F, f) end
	end
	return F
end

------------------------------------------------------------------------------------------------ steps
local STEPS = {}

function STEPS.prep()
	-- Ground renders much darker than its colour value: (226,184,136) reads as compact sand a step darker than Sand
	T:SetMaterialColor(M.Ground, Color3.fromRGB(226, 184, 136)) -- compact trail sand
	T:SetMaterialColor(M.Sandstone, Color3.fromRGB(204, 146, 106)) -- reddish hardpan / scree
	T:SetMaterialColor(M.Salt, Color3.fromRGB(230, 208, 172)) -- pale dune crests
	T:SetMaterialColor(M.Grass, Color3.fromRGB(150, 142, 80)) -- dry grass
	T:SetMaterialColor(M.LeafyGrass, Color3.fromRGB(108, 128, 60)) -- oasis rim
	local n = 0
	for _, g in { HD.Scatter, HD.TrailFurniture, HD.DenSpots } do
		for _, m in g:GetDescendants() do
			if m:IsA("Model") and m.Name:match("^hd_") and m:GetAttribute("GOff") == nil then
				local p = m:GetPivot()
				m:SetAttribute("GOff", p.Y - (groundY(p.X, p.Z)))
				n += 1
			end
		end
	end
	say(("prep: terrain colours set, %d pieces recorded"):format(n))
end

function STEPS.terrain(arg)
	local F = planFormations()
	local SCREE, SCH = {}, 128
	for _, f in F do for _, p in f.pieces do
		if p.kind == "core" or p.kind == "ridge" then
			local r = RAD[p.a] * p.s * 1.15 + 10
			for gx = math.floor((p.x - r) / SCH), math.floor((p.x + r) / SCH) do
				for gz = math.floor((p.z - r) / SCH), math.floor((p.z + r) / SCH) do
					local k = gx * 4096 + gz; SCREE[k] = SCREE[k] or {}; table.insert(SCREE[k], { p.x, p.z, r })
				end
			end
		end
	end end
	local CANYON = {}
	for i, kind in SPOT do if kind == "canyon" and TOPS[i] then table.insert(CANYON, TOPS[i]) end end
	local function scree(x, z)
		local l = SCREE[math.floor(x / SCH) * 4096 + math.floor(z / SCH)]
		if not l then return false end
		for _, c in l do if (x - c[1]) ^ 2 + (z - c[2]) ^ 2 < (c[3] + 6 * math.noise(x / 13, z / 13, 7.7)) ^ 2 then return true end end
		return false
	end
	local function dune(x, z)
		local mask = ss(-0.05, 0.35, math.noise(x / 320, z / 320, 2.2))
		if mask <= 0 then return 0, 0 end
		local ph = (x * 0.6 + z * 0.8) / 38 + 2.6 * math.noise(x / 180, z / 180, 9.9)
		local r = (1 - math.abs(math.sin(ph))) ^ 2.4
		return mask * (3.5 + 5 * ss(-0.3, 0.4, math.noise(x / 210, z / 210, 5.5))) * r, r
	end
	local NX, NZ = 17, 16
	local from, to = arg and arg[1] or 1, arg and arg[2] or NX * NZ
	local MATONLY = arg and arg[3] -- true: repaint materials only (heights are cumulative: never re-add dunes)
	local changed = 0
	for k = from, math.min(to, NX * NZ) do
		local cx, cz = (k - 1) % NX, (k - 1) // NX
		local x0, z0 = -1152 + cx * 128, -1024 + cz * 128
		local reg = Region3.new(V3(x0, -16, z0), V3(x0 + 128, 24, z0 + 128))
		local mats, occs = T:ReadVoxels(reg, 4)
		local nx, ny, nz = #mats, #mats[1], #mats[1][1]
		for ix = 1, nx do
			for iz = 1, nz do
				local x, z = x0 + (ix - 0.5) * 4, z0 + (iz - 0.5) * 4
				local dHub = math.sqrt(x * x + z * z)
				local dPl = plotDist(x, z)
				local water, F_, top = false, 0, 0
				for iy = 1, ny do
					local mt = mats[ix][iy][iz]
					if mt == M.Water then water = true elseif mt ~= M.Air then F_ += occs[ix][iy][iz] * 4; top = iy end
				end
				if water or top == 0 or dHub < 112 or dPl < 3 then continue end
				local dT = trailDist(x, z)
				local dP = pondDist(x, z)
				local inside = x > X0 and x < X1 and z > Z0 and z < Z1
				local dh, ridge = 0, 0
				if inside then
					local w = ss(10, 45, dT) * ss(10, 70, dPl) * ss(125, 240, dHub) * ss(25, 70, dP) * ss(60, 110, math.sqrt(x * x + (z + 210) ^ 2))
						* ss(0, 60, math.min(x - X0, X1 - x, z - Z0, Z1 - z)) -- fade to 0 at the map edge (no step line under the rim)
					if w > 0 then
						local d0, r0 = dune(x, z)
						dh, ridge = w * (d0 + 1.2 * math.max(0, math.noise(x / 90, z / 90, 4.4))), r0
					end
					for _, top_ in CANYON do -- canyon nook bank: floor rises toward the cliffs, open at the mouth
						local l = top_:PointToObjectSpace(V3(x, top_.Y, z))
						if math.abs(l.X) < 110 and math.abs(l.Z) < 110 then
							local e = math.sqrt((l.X / 50) ^ 2 + ((l.Z - 4) / 48) ^ 2)
							local ang = math.deg(math.atan2(l.X, -(l.Z - 4))) -- 0 = straight out of the mouth
							local mouth = ss(38, 62, math.abs(ang))
							local b = 7 * ss(0.72, 1.0, e) * (1 - ss(1.5, 2.1, e)) * mouth * ss(6, 18, dT)
							dh = math.max(dh, b)
						end
					end
				end
				-- material
				local mat
				if dP < 6 + 3 * math.noise(x / 11, z / 11, 1.1) then mat = M.LeafyGrass
				elseif dP < 19 + 6 * math.noise(x / 13, z / 13, 2.2) then mat = M.Grass
				else
					local edge = 5.2 + 1.2 * math.noise(x / 16, z / 16, 3.3) -- smooth noisy edge (a dither reads as jaggies at res 4)
					if dT < edge then mat = M.Ground
					elseif scree(x, z) then mat = M.Sandstone
					elseif math.noise(x / 120, z / 120, 3.7) + 0.45 * math.noise(x / 38, z / 38, 8.1) > 0.42 and dh < 2.2 then mat = M.Sandstone
					elseif ridge > 0.78 and dh > 3 then mat = M.Salt
					else mat = M.Sand end
				end
				local newF = F_ + (MATONLY and 0 or dh)
				-- the v2 trails were sunk to y 0 (occupancy 0.5): a lower partial cell next to fuller Sand renders as Sand,
				-- so trail columns are lifted to the sand level (fill 15.4 = surface y 1.4) for the Ground to show
				if mat == M.Ground and newF < 15.4 then newF = 15.4 end
				local topNew = 0
				for iy = 1, ny do
					local o = math.clamp((newF - (iy - 1) * 4) / 4, 0, 1)
					if o > 0 then
						occs[ix][iy][iz] = o
						topNew = iy
						if mats[ix][iy][iz] == M.Air then mats[ix][iy][iz] = mat end
					else
						occs[ix][iy][iz] = 0; mats[ix][iy][iz] = M.Air
					end
				end
				for iy = math.max(1, topNew - 1), topNew do mats[ix][iy][iz] = mat end
				changed += 1
			end
		end
		T:WriteVoxels(reg, 4, mats, occs)
		task.wait()
	end
	say(("terrain chunks %d..%d: %d columns"):format(from, to, changed))
end

function STEPS.resnap()
	local n = 0
	for _, g in { HD.Scatter, HD.TrailFurniture, HD.DenSpots } do
		for _, m in g:GetDescendants() do
			local off = m:IsA("Model") and m:GetAttribute("GOff")
			if off then
				local p = m:GetPivot()
				local y = groundY(p.X, p.Z) + off
				if math.abs(y - p.Y) > 0.05 then m:PivotTo(p + V3(0, y - p.Y, 0)); n += 1 end
			end
		end
	end
	say(("resnap: %d pieces moved onto the new ground"):format(n))
end

local function sightlines(extra)
	local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.RespectCanCollide = true
	rp.FilterDescendantsInstances = { HD, T }
	local tot, blk, open = 0, 0, {}
	for i = 1, 20 do for j = i + 1, 20 do
		local a, b = TOPS[i], TOPS[j]
		if a and b and (a.Position - b.Position).Magnitude < 900 then
			tot += 1
			local A, B = a.Position + V3(0, extra or 5, 0), b.Position + V3(0, extra or 5, 0)
			local d = (B - A).Unit
			A, B = A + d * 30, B - d * 30
			if WS:Raycast(A, B - A, rp) then blk += 1 else table.insert(open, { i, j }) end
		end
	end end
	return tot, blk, open
end

function STEPS.formations()
	local pend = folder(folder(SS, "PendingAssets"), "HollowPolish_OldBlockers")
	for _, c in HD.Blockers:GetChildren() do c.Parent = pend end
	local old = HD:FindFirstChild("Formations"); if old then old:Destroy() end
	local root = Instance.new("Model"); root.Name = "Formations"
	local F = planFormations()
	local rng = Random.new(SEED + 1)
	local circles = {}
	for fi, f in F do
		local fm = Instance.new("Model"); fm.Name = ("Formation_%02d_n%d"):format(fi, f.n)
		pcall(function() fm.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
		for _, p in f.pieces do
			if p.rock then
				putRock(p.rock, p.x, p.z, p.s, p.sink, p.yaw, fm, rng)
			else
				local cf = putBig(p.a, p.x, p.z, p.s, p.yaw, p.sink, true, fm, rng)
				table.insert(circles, { p.x, p.z, RAD[p.a] * p.s })
				if p.top then
					local h = HGT[p.a] * p.s * (1 - p.sink)
					local tcf = CF(p.x + p.top.ox, cf.Y + h - HGT[p.top.a] * p.top.s * 0.3, p.z + p.top.oz) * yaw(p.top.yaw)
					put(p.top.a, tcf, p.top.s, true, fm)
				end
			end
		end
		fm.Parent = root
	end
	root.Parent = HD
	task.wait()
	-- extra buttes on den pairs still in sight (target: >= the v2 count of 60 at eye height 5)
	local tot, blk, open = sightlines()
	local added = 0
	for _, pr in open do
		local a, b = TOPS[pr[1]].Position, TOPS[pr[2]].Position
		local cands = {}
		for _, s in { 2.2, 1.8, 1.45, 1.15 } do for t = 0.5, 0.8, 0.04 do table.insert(cands, { t, s }); table.insert(cands, { 1 - t, s }) end end
		for _, cand in cands do
			local p = a:Lerp(b, cand[1])
			local s = cand[2]
			if okSolid(p.X, p.Z, RAD.hd_mesa_l * s) then
				local fm = Instance.new("Model"); fm.Name = ("Butte_%d_%d"):format(pr[1], pr[2]); fm.Parent = root
				putBig("hd_mesa_l", p.X, p.Z, s, rng:NextNumber(0, 360), 0.18, true, fm, rng)
				for _ = 1, 3 do
					local ang = rng:NextNumber(0, math.pi * 2)
					local d = RAD.hd_mesa_l * s * rng:NextNumber(0.9, 1.2)
					local px, pz = p.X + math.cos(ang) * d, p.Z + math.sin(ang) * d
					if #ROCKS > 0 and okSolid(px, pz, 8) then putRock(ROCKS[rng:NextInteger(1, #ROCKS)], px, pz, rng:NextNumber(2, 3.4), 0.2, rng:NextNumber(0, 360), fm, rng) end
				end
				table.insert(circles, { p.X, p.Z, RAD.hd_mesa_l * s })
				added += 1
				break
			end
		end
	end
	local tot2, blk2 = sightlines()
	-- scatter pieces now inside a formation footprint go
	local removed = 0
	for _, m in HD.Scatter:GetChildren() do
		local p = m:GetPivot()
		for _, c in circles do
			if (p.X - c[1]) ^ 2 + (p.Z - c[2]) ^ 2 < (c[3] * 0.95 + 3) ^ 2 then park(m, "Scatter", "inside a formation"); removed += 1; break end
		end
	end
	local nf = 0; for _ in F do nf += 1 end
	say(("formations: %d formations from %d nodes (LINK %d), %d meshes, %d sightline buttes; sightlines blocked %d/%d (before buttes %d); %d scatter pieces removed")
		:format(nf, #BLOCKERS, LINK, nMesh, added, blk2, tot2, blk, removed))
end

local function ringPath(xa, xb, za, zb, R, d, step)
	local pts = {}
	local function arc(cx, cz, a0, a1)
		local r = R + d
		local n = math.max(2, math.floor(math.rad(math.abs(a1 - a0)) * r / step))
		for k = 0, n - 1 do
			local a = math.rad(a0 + (a1 - a0) * k / n)
			table.insert(pts, { cx + math.cos(a) * r, cz + math.sin(a) * r, -math.cos(a), -math.sin(a), true })
		end
	end
	local function line(ax, az, bx, bz, nx, nz)
		local L = math.sqrt((bx - ax) ^ 2 + (bz - az) ^ 2)
		local n = math.max(1, math.floor(L / step))
		for k = 0, n - 1 do table.insert(pts, { ax + (bx - ax) * k / n, az + (bz - az) * k / n, nx, nz, false }) end
	end
	line(xa + R, za - d, xb - R, za - d, 0, 1); arc(xb - R, za + R, -90, 0)
	line(xb + d, za + R, xb + d, zb - R, -1, 0); arc(xb - R, zb - R, 0, 90)
	line(xb - R, zb + d, xa + R, zb + d, 0, -1); arc(xa + R, zb - R, 90, 180)
	line(xa - d, zb - R, xa - d, za + R, 1, 0); arc(xa + R, za + R, 180, 270)
	return pts
end
local function walkRing(pts, spacingFn, place)
	local acc, need = 0, 0
	for k = 2, #pts do
		local a, b = pts[k - 1], pts[k]
		acc += math.sqrt((b[1] - a[1]) ^ 2 + (b[2] - a[2]) ^ 2)
		if acc >= need then place(b); acc = 0; need = spacingFn() end
	end
end

function STEPS.edges()
	local pend = folder(folder(SS, "PendingAssets"), "HollowPolish_OldEdges")
	if HD:FindFirstChild("Edges") then HD.Edges.Name = "Edges_v2"; HD.Edges_v2.Parent = pend end
	for _, n in { "Rim", "Horizon" } do local o = HD:FindFirstChild(n); if o then o:Destroy() end end
	local rng = Random.new(SEED + 2)
	local rim = Instance.new("Model"); rim.Name = "Rim"
	pcall(function() rim.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
	pcall(function() rim.LevelOfDetail = Enum.ModelLevelOfDetail.StreamingMesh end)
	local nIn, nOut, nCol, nHor, skipped = 0, 0, 0, 0, 0
	local R = 170
	-- inner row: staggered cliffs (corner arcs inside the play area collide and round the corners away)
	local stag = 1
	walkRing(ringPath(X0, X1, Z0, Z1, R, 16, 2), function() return rng:NextNumber(32, 46) end, function(p)
		stag = -stag
		local off = stag * rng:NextNumber(4, 11)
		local x, z = p[1] - p[3] * off, p[2] - p[4] * off
		local r = rng:NextNumber()
		local asset = if r < 0.7 then "hd_cliff_straight" elseif r < 0.84 then "hd_cliff_end" else "hd_mesa_l"
		local s = if asset == "hd_mesa_l" then rng:NextNumber(1.7, 2.5) elseif asset == "hd_cliff_end" then rng:NextNumber(1.5, 2.5) else rng:NextNumber(1.6, 2.6)
		local inPlay = x > X0 - 4 and x < X1 + 4 and z > Z0 - 4 and z < Z1 + 4
		if inPlay and (plotDist(x, z) < 16 + RAD[asset] * s or trailDist(x, z) < 10 + RAD[asset] * s * 0.6) then skipped += 1; return end
		local deg = yawZ(p[3], p[4]) + rng:NextNumber(-14, 14) + (if asset == "hd_mesa_l" then rng:NextNumber(0, 360) else 0)
		putBig(asset, x, z, s, deg, rng:NextNumber(0.03, 0.15), inPlay, rim, rng)
		nIn += 1; if inPlay then nCol += 1 end
	end)
	task.wait()
	-- outer row: irregular clumps of 1-2 big masses with gaps, wide depth jitter (an even row read as a bead necklace)
	rng = Random.new(SEED + 7)
	walkRing(ringPath(X0, X1, Z0, Z1, R, 95, 3), function() return rng:NextNumber(55, 120) end, function(p)
		for _ = 1, rng:NextInteger(1, 2) do
			local off, along = rng:NextNumber(-45, 40), rng:NextNumber(-25, 25)
			local x, z = p[1] - p[3] * off + p[4] * along, p[2] - p[4] * off - p[3] * along
			local m = rng:NextNumber() < 0.55
			local asset = m and "hd_mesa_l" or "hd_cliff_straight"
			local s = m and rng:NextNumber(2.2, 5.2) or rng:NextNumber(2.6, 4.6)
			putBig(asset, x, z, s, yawZ(p[3], p[4]) + rng:NextNumber(-35, 35) + (m and rng:NextNumber(0, 360) or 0), rng:NextNumber(0.05, 0.3), false, rim, rng)
			nOut += 1
		end
	end)
	rim.Parent = HD
	task.wait()
	-- far horizon: scaled-up mesas on the terrain border (low LOD, no shadow)
	local hor = Instance.new("Model"); hor.Name = "Horizon"
	pcall(function() hor.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
	pcall(function() hor.LevelOfDetail = Enum.ModelLevelOfDetail.StreamingMesh end)
	walkRing(ringPath(-1450, 1250, -1250, 1250, 380, 0, 6), function() return rng:NextNumber(110, 280) end, function(p)
		local off = rng:NextNumber(-130, 130)
		local x, z = p[1] - p[3] * off, p[2] - p[4] * off
		local m = rng:NextNumber() < 0.7
		local asset = m and "hd_mesa_l" or "hd_mesa_m"
		local s = m and rng:NextNumber(5, 12) or rng:NextNumber(6, 14)
		local gy = groundY(x, z)
		put(asset, CF(x, gy - HGT[asset] * s * rng:NextNumber(0.25, 0.55), z) * yaw(rng:NextNumber(0, 360)), s, false, hor, true)
		nHor += 1
	end)
	hor.Parent = HD
	say(("edges: inner %d (%d colliding corner pieces, %d skipped near plots/trails), outer %d, horizon %d"):format(nIn, nCol, skipped, nOut, nHor))
end

function STEPS.nooks()
	local pend = folder(folder(SS, "PendingAssets"), "HollowPolish_OldNookWalls")
	local rng = Random.new(SEED + 3)
	local n, skipped = 0, 0
	for i, kind in SPOT do
		if kind ~= "canyon" or not TOPS[i] then continue end
		local top = TOPS[i]
		local spot = HD.DenSpots:FindFirstChild(("DenSpot_%02d_canyon"):format(i))
		for _, c in spot:GetChildren() do
			if c.Name == "hd_cliff_straight" or c.Name == "hd_cliff_end" then c.Parent = pend end
		end
		local old = spot:FindFirstChild("Nook"); if old then old:Destroy() end
		local nook = Instance.new("Model"); nook.Name = "Nook"
		local function okLine(x, z, deg, halfW, halfD)
			local cf = CF(x, 0, z) * yaw(deg)
			for _, lx in { -halfW, 0, halfW } do
				local w = cf * V3(lx, 0, 0)
				if trailDist(w.X, w.Z) < halfD + 6 or plotDist(w.X, w.Z, i) < 3 then return false end
			end
			return true
		end
		-- horseshoe: angle 0 = back (+Z, away from the gate), +-140 = the mouth ends
		local th = -140
		while th <= 140 do
			local rx, rz = 52 + rng:NextNumber(-4, 6), 50 + rng:NextNumber(-4, 6)
			local l = V3(math.sin(math.rad(th)) * rx, 0, math.cos(math.rad(th)) * rz + 4)
			local w = top * l
			local asset = if math.abs(th) > 120 then "hd_cliff_end" else "hd_cliff_straight"
			local s = rng:NextNumber(1.1, 1.75)
			if math.abs(th) < 60 then s += 0.25 end -- the back wall is the tallest
			local deg = yawZ(top.Position.X - w.X, top.Position.Z - w.Z) + rng:NextNumber(-20, 20)
			if asset == "hd_cliff_end" then deg += (th > 0 and 90 or -90) end
			if okLine(w.X, w.Z, deg, 16 * s * 0.8, 4.5 * s) then
				putBig(asset, w.X, w.Z, s, deg, rng:NextNumber(0.02, 0.1), true, nook, rng); n += 1
			else skipped += 1 end
			-- back row: mesas for layered height
			if math.abs(th) < 115 and rng:NextNumber() < 0.6 then
				local l2 = V3(math.sin(math.rad(th)) * (rx + 22), 0, math.cos(math.rad(th)) * (rz + 22) + 4)
				local w2 = top * l2
				local s2 = rng:NextNumber(1.3, 2.1)
				if okLine(w2.X, w2.Z, 0, 14 * s2 * 0.7, 14 * s2 * 0.7) then
					putBig("hd_mesa_m", w2.X, w2.Z, s2, rng:NextNumber(0, 360), rng:NextNumber(0.1, 0.25), true, nook, rng); n += 1
				end
			end
			-- boulders at the cliff foot (outside the plot)
			if #ROCKS > 0 and rng:NextNumber() < 0.75 then
				local l3 = V3(math.sin(math.rad(th)) * (rx - 10), 0, math.cos(math.rad(th)) * (rz - 10) + 4)
				local w3 = top * l3
				if plotDist(w3.X, w3.Z, i) > 4 and trailDist(w3.X, w3.Z) > 9 then
					putRock(ROCKS[rng:NextInteger(1, #ROCKS)], w3.X, w3.Z, rng:NextNumber(1.6, 3), 0.2, rng:NextNumber(0, 360), nook, rng); n += 1
				end
			end
			th += rng:NextNumber(24, 32)
		end
		-- sand-drift talus at the mouth flanks (walkable)
		for _, sx in { -1, 1 } do
			local w = top * V3(sx * 40, 0, -30)
			if trailDist(w.X, w.Z) > 22 and plotDist(w.X, w.Z, i) > 6 then
				local g = groundY(w.X, w.Z)
				for _, t in TPLH.hd_sand_drift do
					local c = t:Clone(); c.Size = t.Size * 1.1
					c.CFrame = CF(w.X, g - 0.3, w.Z) * yaw(yawZ(top.Position.X - w.X, top.Position.Z - w.Z) + 90) * CF(CENTRE[t.Name] * 1.1) * ROT
					c.Parent = nook; n += 1
				end
			end
		end
		nook.Parent = spot
		task.wait()
	end
	say(("nooks: %d pieces in the 5 canyon pockets (%d cliff spots skipped near trails)"):format(n, skipped))
end

function STEPS.plants()
	local old = HD:FindFirstChild("Plants"); if old then old:Destroy() end
	local root = Instance.new("Model"); root.Name = "Plants"
	local rng = Random.new(SEED + 4)
	local rpS = RaycastParams.new(); rpS.FilterType = Enum.RaycastFilterType.Include; rpS.FilterDescendantsInstances = { HD }
	local function clearSpot(x, z, r)
		return plotDist(x, z) > 3 and #WS:GetPartBoundsInRadius(V3(x, groundY(x, z) + 2, z), r, (function()
			local o = OverlapParams.new(); o.FilterType = Enum.RaycastFilterType.Include; o.FilterDescendantsInstances = { HD.Formations, HD.Rim }; return o
		end)()) == 0
	end
	local nT, nO = 0, 0
	local function plant(asset, x, z, s)
		put(asset, CF(x, groundY(x, z) - 0.1, z) * yaw(rng:NextNumber(0, 360)), s, false, root)
	end
	-- trail edges: a cluster every ~120 studs, alternating sides
	local nodes = {}
	for _, nd in CS:GetTagged("TrailNode") do nodes[nd:GetAttribute("NodeId")] = nd end
	local acc, side = 0, 1
	local ids = {}
	for id in nodes do table.insert(ids, id) end
	table.sort(ids)
	for _, id in ids do
		local nd = nodes[id]
		for sid in string.gmatch(nd:GetAttribute("Links") or "", "%d+") do
			local o = nodes[tonumber(sid)]
			if o and id < tonumber(sid) then
				local a, b = V3(nd.Position.X, 0, nd.Position.Z), V3(o.Position.X, 0, o.Position.Z)
				acc += (b - a).Magnitude
				if acc > 120 and math.sqrt(b.X ^ 2 + b.Z ^ 2) > 115 then
					acc = 0; side = -side
					local dir = (b - a).Unit
					local nrm = V3(-dir.Z, 0, dir.X) * side
					local c = (a + b) / 2 + nrm * rng:NextNumber(8, 12)
					if clearSpot(c.X, c.Z, 4) and trailDist(c.X, c.Z) > 6 then
						plant("hd_grass_tuft", c.X, c.Z, rng:NextNumber(1.3, 1.9)); nT += 1
						local c2 = c + dir * rng:NextNumber(2.5, 4) + nrm * rng:NextNumber(0.5, 2)
						if trailDist(c2.X, c2.Z) > 6 then
							plant(rng:NextNumber() < 0.45 and (rng:NextNumber() < 0.5 and "hd_wildflowers_a" or "hd_wildflowers_b") or "hd_grass_tuft", c2.X, c2.Z, rng:NextNumber(1.1, 1.6)); nT += 1
						end
					end
				end
			end
		end
	end
	-- oasis ponds: grass + flowers ring, one more willow at the water
	for _, pd in PONDS do
		for k = 1, 9 do
			local ang = (k / 9) * math.pi * 2 + rng:NextNumber(-0.25, 0.25)
			local r = rng:NextNumber(16.5, 22)
			local x, z = pd[1] + math.cos(ang) * r, pd[2] + math.sin(ang) * r
			if trailDist(x, z) > 6 and plotDist(x, z) > 3 then
				local a = if k % 3 == 0 then (k % 2 == 0 and "hd_wildflowers_a" or "hd_wildflowers_b") else "hd_grass_tuft"
				plant(a, x, z, rng:NextNumber(1.3, 2.0)); nO += 1
			end
		end
		local ang = rng:NextNumber(0, math.pi * 2)
		local x, z = pd[1] + math.cos(ang) * 19, pd[2] + math.sin(ang) * 19
		if trailDist(x, z) > 8 and plotDist(x, z) > 6 then plant("hd_desert_willow", x, z, rng:NextNumber(1.1, 1.35)); nO += 1 end
	end
	root.Parent = HD
	say(("plants: %d trail-edge pieces, %d oasis pieces"):format(nT, nO))
end

function STEPS.lights()
	local keep, removed = 0, 0
	local oasisSpots = {}
	for i, kind in SPOT do if kind == "oasis" then oasisSpots[HD.DenSpots:FindFirstChild(("DenSpot_%02d_oasis"):format(i))] = true end end
	for _, l in WS:GetDescendants() do
		if l:IsA("PointLight") or l:IsA("SpotLight") or l:IsA("SurfaceLight") then
			local ok = l:IsDescendantOf(HD.Hub)
			for s in oasisSpots do if s and l:IsDescendantOf(s) then ok = true end end
			if ok then
				keep += 1
				if not l:IsDescendantOf(HD.Hub) then l.Range, l.Brightness = 16, 1 end
			else
				park(l, "Lights", "PointLight cut (perf); the lantern stays a Neon mesh"); removed += 1
			end
		end
	end
	say(("lights: kept %d real PointLights (hub + oasis lanterns), %d removed; lanterns stay Neon meshes"):format(keep, removed))
end

function STEPS.hubtrails() -- the hub ring road (r 84..112, skipped by "terrain") repainted with the same smooth trail edge
	local reg = Region3.new(V3(-128, -16, -128), V3(128, 24, 128))
	local mats, occs = T:ReadVoxels(reg, 4)
	local nx, ny, nz = #mats, #mats[1], #mats[1][1]
	local n = 0
	for ix = 1, nx do for iz = 1, nz do
		local x, z = -128 + (ix - 0.5) * 4, -128 + (iz - 0.5) * 4
		local dHub = math.sqrt(x * x + z * z)
		if dHub < 84 or dHub >= 112 then continue end
		local F_, top = 0, 0
		for iy = 1, ny do local mt = mats[ix][iy][iz]; if mt == M.Water then top = -1; break elseif mt ~= M.Air then F_ += occs[ix][iy][iz] * 4; top = iy end end
		if top <= 0 then continue end
		local mat = if trailDist(x, z) < 5.2 + 1.2 * math.noise(x / 16, z / 16, 3.3) then M.Ground else M.Sand
		local newF = if mat == M.Ground then math.max(F_, 15.4) else F_
		local topNew = 0
		for iy = 1, ny do
			local o = math.clamp((newF - (iy - 1) * 4) / 4, 0, 1)
			if o > 0 then occs[ix][iy][iz] = o; topNew = iy; if mats[ix][iy][iz] == M.Air then mats[ix][iy][iz] = mat end
			else occs[ix][iy][iz] = 0; mats[ix][iy][iz] = M.Air end
		end
		for iy = math.max(1, topNew - 1), topNew do mats[ix][iy][iz] = mat end
		n += 1
	end end
	T:WriteVoxels(reg, 4, mats, occs)
	say(("hubtrails: %d columns"):format(n))
end

function STEPS.colliders() -- one invisible Col_ box per prop -> the prop's biggest MeshPart collides itself (Hull)
	local merged = 0
	for _, g in { HD.Scatter, HD.TrailFurniture, HD.DenSpots } do
		for _, m in g:GetDescendants() do
			if not m:IsA("Model") or not m.Name:match("^hd_") or m.Name:match("boardwalk") then continue end
			local cols, best, bv = {}, nil, 0
			for _, c in m:GetChildren() do
				if c:IsA("Part") and c.Name:match("^Col_") then table.insert(cols, c)
				elseif c:IsA("MeshPart") and not c.Name:match("_Bulbs$") then local v = c.Size.X * c.Size.Y * c.Size.Z; if v > bv then best, bv = c, v end end
			end
			-- Scatter props may have several boxes; trail/den furniture only when it has exactly one
			if best and not best.CanCollide and #cols > 0 and (g == HD.Scatter or #cols == 1) then
				best.CollisionFidelity = Enum.CollisionFidelity.Hull
				best.CanCollide, best.CanQuery = true, true
				for _, c in cols do park(c, "ColliderBoxes", "replaced by the prop's own Hull collision") end
				merged += 1
			end
		end
	end
	say(("colliders: %d props now self-colliding (their Col_ boxes removed)"):format(merged))
end

function STEPS.trim(arg) -- part budget (<= the v2 4,404 BaseParts): drop the smallest base rocks / outer-row masses
	local budget = arg and arg[1] or 4404
	local function count() local n = 0; for _, d in WS:GetDescendants() do if d:IsA("BasePart") then n += 1 end end; return n end
	local function sdf(x, z) -- distance outside the rounded play rectangle (R 170)
		local qx, qz = math.abs(x + 100) - (1000 - 170), math.abs(z) - (950 - 170)
		return math.sqrt(math.max(qx, 0) ^ 2 + math.max(qz, 0) ^ 2) + math.min(math.max(qx, qz), 0) - 170
	end
	local small, outer = {}, {}
	for _, d in HD.Formations:GetDescendants() do if d:IsA("MeshPart") and d.Name == "hd_mesa_s_HollowSandstone" then table.insert(small, d) end end
	for _, p in HD.Rim:GetChildren() do if p:IsA("MeshPart") and sdf(p.Position.X, p.Position.Z) > 48 then table.insert(outer, p) end end
	table.sort(small, function(a, b) return a.Size.Y < b.Size.Y end)
	table.sort(outer, function(a, b) return a.Size.Y < b.Size.Y end)
	local n, i, j = count(), 1, 1
	local over = n - budget
	while over > 0 and (small[i] or outer[j]) do
		if small[i] and (i <= 36 or not outer[j]) then park(small[i], "FormationRocks", "part budget"); i += 1 else park(outer[j], "RimOuter", "part budget"); j += 1 end
		over -= 1
	end
	say(("trim: %d small formation rocks, %d outer-row masses removed; BaseParts %d"):format(i - 1, j - 1, count()))
end

function STEPS.remesh() -- Studio keeps cached terrain meshes after a colour change: swap each recoloured material out and back
	for _, mat in { M.Ground, M.Sandstone, M.Salt } do
		for x = -1600, 1400, 256 do
			local r = Region3.new(V3(x, -16, -1400), V3(x + 256, 40, 1400)):ExpandToGrid(4)
			T:ReplaceMaterial(r, 4, mat, M.CrackedLava); T:ReplaceMaterial(r, 4, M.CrackedLava, mat)
			task.wait()
		end
	end
	say("remesh done")
end

---------------------------------------------------------------------------------------------- pass 2 (review of 29_after_den04)
-- v2 cliffs/mesas: build_hollow_dressing.py --cliffs-v2 -> hollow_cliffs_v2_kit 75604052795127 (insert into
-- ServerStorage._IncomingHollowCliffsV2), HollowCliff maps (asset_ids.json "hollow_dressing").
local V2C = { -- hollow_cliffs_v2_PartCentres.json
	hd_cliff_straight = V3(0, 12.504, 3.617), hd_cliff_corner = V3(-10, 12.536, -10), hd_cliff_end = V3(-8, 11.694, 3.539),
	hd_mesa_s = V3(0.23, 5.07, -0.497), hd_mesa_m = V3(-0.552, 8.696, -1.519), hd_mesa_l = V3(4.029, 13.476, -3.069),
	hd_cliff_straight_mir = V3(0, 12.504, 3.617), hd_cliff_end_mir = V3(8, 11.694, 3.539),
	hd_mesa_m_mir = V3(0.552, 8.696, -1.519), hd_mesa_l_mir = V3(-4.029, 13.476, -3.069),
}
local V1C = { hd_mesa_s = CENTRE.hd_mesa_s_HollowSandstone, hd_mesa_m = CENTRE.hd_mesa_m_HollowSandstone,
	hd_mesa_l = CENTRE.hd_mesa_l_HollowSandstone, hd_cliff_straight = CENTRE.hd_cliff_straight_HollowSandstone,
	hd_cliff_end = CENTRE.hd_cliff_end_HollowSandstone, hd_cliff_corner = V3(-10, 12.802, -10) }
local CLIFF_SA = { C = 78013842631335, N = 87195177385492, R = 132137277810676 }

function STEPS.cliffsv2() -- swap every placed v1 cliff/mesa in place: same pivot + scale, random mirror / yaw / non-uniform scale
	local sa0 = sa(CLIFF_SA)
	local NEW = {}
	for _, p in SS._IncomingHollowCliffsV2:GetDescendants() do
		if p:IsA("MeshPart") then
			local t = p:Clone(); for _, c in t:GetChildren() do c:Destroy() end
			sa0:Clone().Parent = t
			t.Anchored, t.CanTouch = true, false
			local h = t:Clone(); h.CollisionFidelity = Enum.CollisionFidelity.Hull; h.CanCollide, h.CanQuery = true, true
			t.CanCollide, t.CanQuery = false, false; t.CollisionFidelity = Enum.CollisionFidelity.Box
			NEW[(p.Name:gsub("_HollowCliff$", ""))] = { v = t, h = h }
		end
	end
	local OLDS = {}
	for _, p in SS._IncomingHollowDressing:GetDescendants() do
		local a = p:IsA("MeshPart") and p.Name:match("^(hd_[%a_]-)_HollowSandstone$")
		if a and V1C[a] then OLDS[a] = p.Size end
	end
	local rng = Random.new(31031)
	local pend = folder(folder(SS, "PendingAssets"), "HollowPolish_V1Rock")
	local roots = { HD.Formations, HD.Rim, HD.Horizon }
	for _, s in HD.DenSpots:GetChildren() do if s:FindFirstChild("Nook") then table.insert(roots, s.Nook) end end
	local n = 0
	for _, r in roots do
		for _, p in r:GetDescendants() do
			local a = p:IsA("MeshPart") and p.Name:match("^(hd_[%a_]-)_HollowSandstone$")
			if not (a and V1C[a]) then continue end
			local s = p.Size.X / OLDS[a].X
			local pivot = p.CFrame * ROT:Inverse() * CF(-V1C[a] * s)
			local na = if NEW[a .. "_mir"] and rng:NextNumber() < 0.5 then a .. "_mir" else a
			local dyaw = if r == HD.Horizon then 0 elseif a:find("cliff") then rng:NextNumber(-10, 10) else rng:NextNumber(0, 360)
			pivot *= CFrame.Angles(0, math.rad(dyaw), 0)
			local k = V3(s * rng:NextNumber(0.88, 1.15), s * rng:NextNumber(0.88, 1.15), s * rng:NextNumber(0.9, 1.12))
			local tpl = if p.CanCollide then NEW[na].h else NEW[na].v
			local c = tpl:Clone()
			c.Size = tpl.Size * k
			c.CFrame = pivot * CF(V2C[na] * k) * ROT
			c.CastShadow = p.CastShadow
			pcall(function() c.RenderFidelity = p.RenderFidelity end)
			c.Parent = p.Parent; p.Parent = pend
			n += 1
		end
	end
	-- the rim's tapered end pieces read as a V notch against the wall behind: shortened straight pieces instead
	for _, p in HD.Rim:GetChildren() do
		local a = p:IsA("MeshPart") and p.Name:match("^(hd_cliff_end[%a_]-)_HollowCliff$")
		if a then
			local base = NEW[a].v.Size
			local k = V3(p.Size.X / base.X, p.Size.Y / base.Y, p.Size.Z / base.Z)
			local pivot = p.CFrame * ROT:Inverse() * CF(-(V2C[a] * k))
			local na = if a:find("mir") then "hd_cliff_straight_mir" else "hd_cliff_straight"
			local c = (if p.CanCollide then NEW[na].h else NEW[na].v):Clone()
			local k2 = k * V3(0.6, 1, 1)
			c.Size = NEW[na].v.Size * k2
			c.CFrame = pivot * CF(-8 * k.X, 0, 0) * CF(V2C[na] * k2) * ROT
			c.Parent = p.Parent; park(p, "RimEnds", "tapered end read as a V notch; shortened straight instead")
		end
	end
	say(("cliffsv2: %d v1 cliffs/mesas swapped (v1 parked in PendingAssets.HollowPolish_V1Rock)"):format(n))
end

local function regionEdit(cx, cz, half, fn) -- fn(x, z, topMaterial) -> dh, material|nil
	local x0, z0 = math.floor((cx - half) / 4) * 4, math.floor((cz - half) / 4) * 4
	local reg = Region3.new(V3(x0, -16, z0), V3(x0 + half * 2 + 4, 24, z0 + half * 2 + 4))
	local mats, occs = T:ReadVoxels(reg, 4)
	local nx, ny, nz = #mats, #mats[1], #mats[1][1]
	for ix = 1, nx do for iz = 1, nz do
		local x, z = x0 + (ix - 0.5) * 4, z0 + (iz - 0.5) * 4
		local F_, top, water = 0, 0, false
		for iy = 1, ny do local mt = mats[ix][iy][iz]; if mt == M.Water then water = true elseif mt ~= M.Air then F_ += occs[ix][iy][iz] * 4; top = iy end end
		if top == 0 or water then continue end
		local dh, mat = fn(x, z, mats[ix][top][iz])
		if (dh or 0) < 0.02 and not mat then continue end
		local m0, newF, topNew = mat or mats[ix][top][iz], F_ + (dh or 0), 0
		for iy = 1, ny do
			local o = math.clamp((newF - (iy - 1) * 4) / 4, 0, 1)
			if o > 0 then occs[ix][iy][iz] = o; topNew = iy; if mats[ix][iy][iz] == M.Air then mats[ix][iy][iz] = m0 end
			else occs[ix][iy][iz] = 0; mats[ix][iy][iz] = M.Air end
		end
		for iy = math.max(1, topNew - 1), topNew do mats[ix][iy][iz] = m0 end
	end end
	T:WriteVoxels(reg, 4, mats, occs)
end

function STEPS.oases() -- irregular grass falloff + damp (Mud-coloured) waterline ring; v1 grass outside the new falloff -> Sand
	T:SetMaterialColor(M.Mud, Color3.fromRGB(150, 112, 80))
	for k, p in PONDS do
		regionEdit(p[1], p[2], 48, function(x, z, cur)
			local dP = math.sqrt((x - p[1]) ^ 2 + (z - p[2]) ^ 2) - 15
			if dP < 0 or trailDist(x, z) < 5.5 then return 0, nil end
			if dP < 3.2 + 1.6 * math.noise(x / 9, z / 9, k) then return 0, M.Mud end
			local g = ss(24 + 9 * math.noise(x / 30, z / 30, k + 5), 5, dP) -- 1 near the water -> 0 at ~24-33
			if math.noise(x / 8, z / 8, k * 7) * 0.5 + 0.5 < g * 0.95 then
				return 0, if dP < 9 + 3 * math.noise(x / 10, z / 10, k) then M.LeafyGrass else M.Grass
			end
			if cur == M.Grass or cur == M.LeafyGrass then return 0, M.Sand end
			return 0, nil
		end)
	end
	say("oases: 5 ponds re-blended")
end

function STEPS.floors() -- canyon + mesa dens: floor undulation, scree clusters, fallen boulders, dry shrubs, grass; oasis clumps
	for i, kind in SPOT do
		if kind ~= "canyon" and kind ~= "mesa" then continue end
		local top = TOPS[i]
		regionEdit(top.X, top.Z, 76, function(x, z)
			local d = plotDist(x, z, i)
			if d < 3 then return 0 end
			local l = top:PointToObjectSpace(V3(x, top.Y, z))
			local e = if kind == "canyon" then math.sqrt((l.X / 50) ^ 2 + ((l.Z - 4) / 48) ^ 2) else math.sqrt(l.X ^ 2 + l.Z ^ 2) / 62
			local w = (if kind == "canyon" then ss(0.8, 0.62, e) else ss(1, 0.7, e)) * ss(3, 10, d) * ss(8, 16, trailDist(x, z))
			if math.abs(l.X) < 12 and l.Z < -20 then w = 0 end -- gate path stays flat
			if w <= 0 then return 0 end
			return w * (0.6 + 1.3 * math.max(0, math.noise(x / 14, z / 14, i) + 0.2) + 0.5 * math.noise(x / 6, z / 6, i * 3))
		end)
	end
	-- templates: den-kit rocks / boulders / shrubs (scrub v2 maps) + the hub grass tuft
	local TP = {}
	local function grab(name, src)
		local t = src:Clone(); for _, c in t:GetChildren() do if not c:IsA("SurfaceAppearance") then c:Destroy() end end
		t.Anchored, t.CanTouch, t.CanCollide, t.CanQuery, t.CastShadow = true, false, false, false, false
		local s = t:FindFirstChildOfClass("SurfaceAppearance")
		if s and name:find("shrub") then s.ColorMap, s.NormalMap, s.RoughnessMap = "rbxassetid://" .. IMG.scrub.C, "rbxassetid://" .. IMG.scrub.N, "rbxassetid://" .. IMG.scrub.R end
		TP[name] = t
	end
	local pa = SS.PendingAssets
	for _, n in { "hol_shrub_a", "hol_shrub_b" } do grab(n, pa:FindFirstChild(n .. "_HollowScrub", true)) end
	for _, n in { "hol_rock_a", "hol_rock_b", "hol_rock_c" } do grab(n, WS:FindFirstChild(n .. "_HollowSandstone", true) or pa:FindFirstChild(n .. "_HollowSandstone", true)) end
	for _, n in { "ring_arena_boulder_a", "ring_arena_boulder_b" } do grab(n, WS:FindFirstChild(n .. "_HollowSandstone", true)) end
	grab("grass", HD.Hub:FindFirstChild("hd_grass_tuft", true):FindFirstChildWhichIsA("MeshPart"))
	local rng, np = Random.new(31313), 0
	local function place(name, x, z, s, parent, tilt, collide, sink)
		local c = TP[name]:Clone(); c.Size = TP[name].Size * s
		c.CFrame = CF(x, groundY(x, z) + c.Size.Y * (0.5 - sink), z) * CFrame.Angles(0, rng:NextNumber(0, 6.28), 0)
			* CFrame.Angles(math.rad(rng:NextNumber(-tilt, tilt)), 0, math.rad(rng:NextNumber(-tilt, tilt)))
		if collide then c.CanCollide, c.CanQuery, c.CastShadow = true, true, true; c.CollisionFidelity = Enum.CollisionFidelity.Hull end
		c.Parent = parent; np += 1
	end
	local function ok(i, x, z, clear)
		local l = TOPS[i]:PointToObjectSpace(V3(x, TOPS[i].Y, z))
		if math.abs(l.X) < 13 and l.Z < -18 then return false end
		return plotDist(x, z) > clear and trailDist(x, z) > 8
	end
	local RK = { "hol_rock_a", "hol_rock_b", "hol_rock_c" }
	for i, kind in SPOT do
		if kind ~= "canyon" and kind ~= "mesa" then continue end
		local top = TOPS[i]
		local spot = HD.DenSpots:FindFirstChild(("DenSpot_%02d_%s"):format(i, kind))
		local old = spot:FindFirstChild("Floor"); if old then old:Destroy() end
		local fl = Instance.new("Model"); fl.Name = "Floor"
		local R = if kind == "canyon" then 50 else 52
		local function L(th, rad, zoff) return top * V3(math.sin(math.rad(th)) * rad, 0, math.cos(math.rad(th)) * rad + (zoff or 0)) end
		for _, th0 in { -75, -10, 55 } do -- scree at the cliff / mesa feet
			local c = L(th0 + rng:NextNumber(-15, 15), R * rng:NextNumber(0.78, 0.86), if kind == "canyon" then 4 else 0)
			for k = 1, 3 do
				local x, z = c.X + rng:NextNumber(-4, 4), c.Z + rng:NextNumber(-4, 4)
				if ok(i, x, z, 4) then place(RK[rng:NextInteger(1, 3)], x, z, rng:NextNumber(0.5, 1.3) * (if k == 1 then 1.4 else 1), fl, 25, false, 0.25) end
			end
		end
		for _, sg in { -1, 1 } do -- fallen boulders (collide)
			if kind == "canyon" or sg == 1 then
				local p = L(sg * rng:NextNumber(95, 125), R * rng:NextNumber(0.66, 0.74), 4)
				if ok(i, p.X, p.Z, 5) then place(if rng:NextNumber() < 0.5 then "ring_arena_boulder_a" else "ring_arena_boulder_b", p.X, p.Z, rng:NextNumber(1.5, 2.2), fl, 35, true, 0.15) end
			end
		end
		for _ = 1, (if kind == "canyon" then 3 else 2) do
			local p = L(rng:NextNumber(-130, 130), R * rng:NextNumber(0.6, 0.76), 2)
			if ok(i, p.X, p.Z, 3) then place(if rng:NextNumber() < 0.5 then "hol_shrub_a" else "hol_shrub_b", p.X, p.Z, rng:NextNumber(0.8, 1.2), fl, 6, false, 0.1) end
		end
		for _ = 1, (if kind == "canyon" then 4 else 3) do
			local p = L(rng:NextNumber(-140, 140), R * rng:NextNumber(0.56, 0.8), 2)
			if ok(i, p.X, p.Z, 2) then place("grass", p.X, p.Z, rng:NextNumber(1.2, 1.8), fl, 5, false, 0.05) end
		end
		fl.Parent = spot
	end
	for _, p in PONDS do -- oasis clumps thinning outward
		for j = 1, 7 do
			local a, r = rng:NextNumber(0, 6.28), 15 + rng:NextNumber(9, 26)
			local x, z = p[1] + math.cos(a) * r, p[2] + math.sin(a) * r
			if trailDist(x, z) > 6 and plotDist(x, z) > 3 then
				place(if j == 1 then "hol_shrub_a" elseif j == 2 then "hol_shrub_b" else "grass", x, z, rng:NextNumber(0.9, 1.6) * (1.2 - (r - 15) / 40), HD.Plants, 5, false, 0.05)
			end
		end
	end
	-- part budget: open-desert grass / flowers (> 90 from a plot, > 40 from a pond) and lone snack props (> 60) go
	local rem = 0
	for _, m in HD.Scatter:GetChildren() do
		local q = m:GetPivot().Position
		local lone = m.Name:match("^hd_cookie") or m.Name:match("^hd_honey") or m.Name:match("^hd_sugar") or m.Name:match("^hd_clay")
			or m.Name:match("^hd_shade") or m.Name == "hd_wagon"
		if ((m.Name == "hd_grass_tuft" or m.Name:match("^hd_wildflowers")) and plotDist(q.X, q.Z) > 90 and pondDist(q.X, q.Z) > 40)
			or (lone and plotDist(q.X, q.Z) > 60) then park(m, "Scatter", "pass-2 part budget"); rem += 1 end
	end
	STEPS.resnap()
	say(("floors: %d pieces placed, %d open-desert pieces removed (then trim {4404})"):format(np, rem))
end

function STEPS.checks()
	local keep = {}
	for _, t in { "BuildVolume", "DoorPath", "TrolleyPad", "TunnelArrival", "RideDock", "LoosePile" } do
		for _, inst in CS:GetTagged(t) do table.insert(keep, { t, inst }) end
	end
	for _, s in WS:GetDescendants() do if s:IsA("SpawnLocation") then table.insert(keep, { "Spawn", s }) end end
	local op = OverlapParams.new(); op.FilterType = Enum.RaycastFilterType.Include; op.FilterDescendantsInstances = { HD }
	local hits = {}
	for _, k in keep do
		local parts = {}
		if k[2]:IsA("BasePart") then parts = { k[2] } else for _, d in k[2]:GetDescendants() do if d:IsA("BasePart") then table.insert(parts, d) end end end
		for _, kp in parts do
			for _, c in WS:GetPartsInPart(kp, op) do
				if c.CanCollide and c.Parent.Name ~= "hd_boardwalk_straight" then table.insert(hits, c:GetFullName():sub(-60) .. " x " .. k[1]) end
			end
		end
	end
	-- trail links: knee + chest rays; a new solid on a trail is parked
	local pendX = folder(folder(SS, "PendingAssets"), "HollowPolish_Removed")
	local nodes = {}
	for _, n in CS:GetTagged("TrailNode") do nodes[n:GetAttribute("NodeId")] = n end
	local cast = RaycastParams.new(); cast.FilterType = Enum.RaycastFilterType.Include; cast.RespectCanCollide = true
	cast.FilterDescendantsInstances = { HD }
	local parked, nLinks = {}, 0
	for id, n in nodes do
		for sid in string.gmatch(n:GetAttribute("Links") or "", "%d+") do
			local o = nodes[tonumber(sid)]
			if o and id < tonumber(sid) then
				nLinks += 1
				for _, h in { 0.5, 3 } do
					local a, b = n.Position + V3(0, h, 0), o.Position + V3(0, h, 0)
					local hit = WS:Raycast(a, b - a, cast)
					if hit and hit.Instance.Parent.Name ~= "hd_boardwalk_straight" then
						-- a hull overhanging a trail: nudge it straight away from the link (6-stud steps), park only if that fails
						local p = hit.Instance
						local v = (b - a) * V3(1, 0, 1)
						local q = a + v * math.clamp((p.Position - a):Dot(v) / v:Dot(v), 0, 1)
						local away = ((p.Position - q) * V3(1, 0, 1)).Unit
						local moved = 0
						for _ = 1, 8 do
							p.CFrame += away * 6; moved += 6
							local h2 = WS:Raycast(a, b - a, cast)
							if not h2 or h2.Instance ~= p then break end
						end
						local h3 = WS:Raycast(a, b - a, cast)
						if h3 and h3.Instance == p then
							p:SetAttribute("ParkedFrom", p.Parent:GetFullName()); p.Parent = pendX
							table.insert(parked, "parked " .. p:GetFullName():sub(-60))
						else
							table.insert(parked, ("nudged %d: %s"):format(moved, p:GetFullName():sub(-60)))
						end
					end
				end
			end
		end
	end
	local tot, blk = sightlines(5)
	local tot12, blk12 = sightlines(12)
	local mp, bp, lights = 0, 0, 0
	for _, d in WS:GetDescendants() do
		if d:IsA("MeshPart") then mp += 1 end
		if d:IsA("BasePart") then bp += 1 end
		if d:IsA("PointLight") or d:IsA("SpotLight") or d:IsA("SurfaceLight") then lights += 1 end
	end
	say(("keep-clear overlaps: %d %s"):format(#hits, table.concat(hits, "; "):sub(1, 400)))
	say(("trail links: %d checked, %d hit(s): %s"):format(nLinks, #parked, table.concat(parked, "; "):sub(1, 500)))
	say(("sightlines: %d/%d den pairs blocked at eye 5, %d/%d at 12"):format(blk, tot, blk12, tot12))
	say(("workspace totals: %d MeshParts, %d BaseParts, %d lights"):format(mp, bp, lights))
end

return function(step, arg)
	log = {}
	nMesh = 0
	assert(game.PlaceId == 90576063174246 or game.PlaceId == 0, "The Hollow place only")
	assert(STEPS[step], "unknown step " .. tostring(step))
	STEPS[step](arg)
	return table.concat(log, "\n")
end
