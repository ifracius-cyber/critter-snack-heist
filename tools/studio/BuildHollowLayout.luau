--[[
BuildHollowLayout.luau  (Critter Snack Heist, THE HOLLOW place "12062026_2", placeId 90576063174246)  owner: world-builder
2026-12-06. Run in Studio Edit mode (command bar / Studio MCP execute_luau) in The Hollow place ONLY.

Ports the Hollow half of the AllInOne graybox (BuildGameplayGraybox.luau §2-3 + GrayboxV2Markers.luau §4-5) to its
own place, same world coordinates, so den/build/raid code and bot paths see identical numbers:
  +X = east, -X = west (Burrow Ring), Z north(-)/south(+). Ground top Y = 0. 1 unit = 1 stud.

AREA / PIECE                 CENTER (X,Z)     SIZE X x Y x Z        NOTES
Hollow hub (safe)            (0,0)            160 x 60 x 160        HollowSafeZone volume; adobe walls 12 tall N/S/E
Hollow spawns (4)            (0|16, +-10)     8 x 1 x 8 each        SpawnLocations.HollowSpawn, Persistent
TunnelArrival                (48,0)           8 x 0.2 x 8           arrival when no den door (CombatService fallback)
Trolley platform             (16,-60)         72 x 1 x 12           TrolleyPad town (Mode Critter) @ (36,-60), ranger @ (0,-60)
  rails                      z -70            x -40..72             visual only; "TO CRUMBTON" = the return route
HollowMarket stall           (56,-24)         16 x 13 x 12          counter faces +Z (lane)
UpgradeBoard                 (56,30)          14 x 14 x 1
GadgetBurrow / GadgetBench   (-56,-40) / (-30,-40)                  counter faces E / bench faces S
Shade tree + benches         (-40,40)         trunk d10 h26, canopy d44
Burrow Ring                  (-280,0)         400 x 60 x 400        BurrowRing volume; rock walls 14 tall; road 24 wide
  hub link gap               x -80, z -30..30                        60-wide opening hub <-> ring road
DenPlot x20                  ring, 48 pitch   40 x 1 x 40 base      1-8 z=+176 row (faces -Z), 9-12 x=-448 col (faces +X),
                                                                    13-20 z=-176 row (faces +Z); Atomic; District = ceil(i/5)
  per plot (local, -Z=road)  BuildVolume 36 x 16 x 30 @ z -3 (floor = plot top), DoorPath 6 x 8 x 30, DenDoor at z -19.5
                             (LookVector -> road; respawn = pivot*(0,3,-5)), LoosePile (-15,-13), RideDock (13,-15),
                             CrumbJar (-12,14), BurrowEntrance 12 x 7 x 8 @ z 16 (behind the build span), low fence 2.5
Terrain                      x -1280..896, z -1088..1088, res 4: flat Sand floor (y 0) under hub+ring (+8 margin),
                             48-stud blend to Sand dunes (0..~14), 7 Sandstone mesas 36-70 tall on the outskirts.

Not placed here (City-only per CONTRACTS §4.2 / SPEC §8.1): RangerHQ, RespawnPoint, TrolleyStop, tunnels, zones.
Obsolete v0.3 pieces NOT ported: HollowGate trigger, fixed ShelfSlot/TrapSlot parts, shelf racks, SafeShelf, Ranger
Station (all runtime / removed in v2).

How code consumes these (see GrayboxV2Markers.luau header): volumes are point-in-box math -> CanQuery/CanTouch false;
point markers read by pivot -> Models carry a PrimaryPart; BuildVolume/DoorPath matched by PlotIndex.

Idempotent: rebuilds only what it owns (StaticGeometry.HollowGeo, Interactables.Hollow, Interactables.BurrowRing,
SpawnLocations.HollowSpawn, terrain inside the region). Never deletes anything else: stray top-level Workspace parts
(default Baseplate / SpawnLocation) are moved to ServerStorage.PendingAssets.DefaultPlace.
STEP = "all" | "geometry" | "terrain" | "lighting".
Then run PlaceDenKit.luau and HideHollowGraybox.luau (owner rule 2026-12-06: nothing visible but desert Blender assets;
that pass parks the graybox decor, hides markers and rewrites the terrain as a gentle base without mesas), then
RelayoutHollowDens.luau (dens spread over the whole desert, trails, TrailNodes) and PlaceHollowDressing.luau.
]]
local STEP = "all"

local CS = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local ServerStorage = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")

local RGB, V3, CF = Color3.fromRGB, Vector3.new, CFrame.new
local nParts = 0
local log = {}
local function say(s) table.insert(log, s); print("[Hollow] " .. s) end

local SKY = { -- Assets/asset_ids.json "sky" (cartoon skybox, Approved; same as Crumbton)
	Bk = 136982803960267, Dn = 123799000573297, Ft = 125796150791546, Lf = 119350422372028, Rt = 115869697935756,
	Up = 110648114306915, Sun = 85250509825802,
}

local KIND = {
	solid   = { CanCollide = true,  CanQuery = true,  CanTouch = false, CastShadow = true,  Transparency = 0 },
	decor   = { CanCollide = true,  CanQuery = false, CanTouch = false, CastShadow = true,  Transparency = 0 },
	visual  = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = true,  Transparency = 0 },
	marker  = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 0.5 },
	volume  = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 1 },
}
local C = {
	adobe = RGB(214, 170, 122), rock = RGB(186, 128, 86), path = RGB(226, 198, 152), paving = RGB(232, 210, 170),
	plot = RGB(204, 172, 128), burrow = RGB(112, 80, 58), fence = RGB(176, 126, 82), wood = RGB(150, 104, 66),
	jar = RGB(240, 180, 90), dock = RGB(90, 160, 230), sign = RGB(40, 40, 60), vol = RGB(255, 255, 255),
	market = RGB(255, 180, 80), awning = RGB(60, 160, 160), gadget = RGB(170, 120, 255), upgrade = RGB(140, 110, 220),
	pad = RGB(255, 140, 60), padRanger = RGB(70, 120, 200), arrival = RGB(120, 255, 200), rail = RGB(90, 80, 76),
	sleeper = RGB(120, 86, 60), trunk = RGB(120, 84, 60), canopy = RGB(110, 160, 80), spawn = RGB(255, 236, 200),
	post = RGB(60, 60, 70), door = RGB(150, 100, 60), doorFrame = RGB(130, 96, 70), water = RGB(90, 170, 200),
}
local DIR = { N = V3(0, 0, -1), S = V3(0, 0, 1), E = V3(1, 0, 0), W = V3(-1, 0, 0) }

local function tag(inst, name, attrs)
	CS:AddTag(inst, name)
	for k, v in pairs(attrs or {}) do inst:SetAttribute(k, v) end
	return inst
end
local function P(parent, name, size, cframe, color, kind, material, shape)
	local p = Instance.new("Part")
	p.Name, p.Anchored, p.Size, p.CFrame, p.Color = name, true, size, cframe, color
	if shape then p.Shape = shape end
	p.Material = material or Enum.Material.SmoothPlastic
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	for prop, v in pairs(KIND[kind or "solid"]) do p[prop] = v end
	p.Parent = parent
	nParts += 1
	return p
end
local function F(parent, name)
	local f = parent:FindFirstChild(name)
	if f then return f end
	f = Instance.new("Folder")
	f.Name, f.Parent = name, parent
	return f
end
local function M(parent, name, streaming)
	local m = Instance.new("Model")
	m.Name = name
	if streaming then pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode[streaming] end) end
	m.Parent = parent
	return m
end
local function label(part, text, face)
	local g = Instance.new("SurfaceGui")
	g.Face = face or Enum.NormalId.Front
	pcall(function() g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud; g.PixelsPerStud = 20; g.LightInfluence = 0 end)
	g.Parent = part
	local t = Instance.new("TextLabel")
	t.Size, t.BackgroundTransparency, t.TextScaled, t.Font, t.Text = UDim2.fromScale(1, 1), 1, true, Enum.Font.FredokaOne, text
	t.TextColor3, t.TextStrokeColor3, t.TextStrokeTransparency = Color3.new(1, 1, 1), RGB(26, 26, 46), 0
	t.Parent = g
end
local function frame(x, y, z, dir) local o = V3(x, y, z); return CFrame.lookAt(o, o + dir) end
-- Axis-aligned wall between (x1,z1) and (x2,z2), bottom at y 0.
local function wall(parent, name, x1, z1, x2, z2, h, t, color, material)
	local len = math.max(math.abs(x2 - x1), math.abs(z2 - z1))
	local size = if x1 == x2 then V3(t, h, len + t) else V3(len + t, h, t)
	return P(parent, name, size, CF((x1 + x2) / 2, h / 2, (z1 + z2) / 2), color, "solid", material)
end
local function pad(parent, name, x, top, z, sx, sz, color)
	return P(parent, name, V3(sx, 0.2, sz), CF(x, top + 0.1, z), color, "marker")
end
local function bench(parent, x, z, rotDeg, i)
	local cf = CF(x, 0, z) * CFrame.Angles(0, math.rad(rotDeg), 0)
	P(parent, "Bench_" .. i, V3(8, 1, 2.5), cf * CF(0, 2, 0), C.wood, "decor")
	P(parent, "BenchBack_" .. i, V3(8, 2, 0.5), cf * CF(0, 3.5, 1.1), C.wood, "decor")
	for _, sx in ipairs({ -3.5, 3.5 }) do P(parent, "BenchLeg_" .. i, V3(0.6, 1.5, 2), cf * CF(sx, 0.75, 0), C.post, "visual") end
end
local function tree(parent, x, z, i, scale)
	scale = scale or 1
	P(parent, "TreeTrunk_" .. i, V3(26 * scale, 10 * scale, 10 * scale), CF(x, 13 * scale, z) * CFrame.Angles(0, 0, math.rad(90)),
		C.trunk, "solid", Enum.Material.Wood, Enum.PartType.Cylinder)
	P(parent, "TreeCanopy_" .. i, V3(44, 30, 44) * scale, CF(x, 34 * scale, z), C.canopy, "visual", Enum.Material.Grass, Enum.PartType.Ball)
end

------------------------------------------------------------------------------------------------------------------
-- 0. Place role, strays, own folders
------------------------------------------------------------------------------------------------------------------
local function setup()
	WS:SetAttribute("PlaceRole", "Hollow")
	WS:SetAttribute("AllInOne", nil)
	for prop, v in pairs({ StreamingEnabled = true, StreamingMinRadius = 64, StreamingTargetRadius = 1024 }) do
		pcall(function() WS[prop] = v end)
	end
	pcall(function() WS.StreamingIntegrityMode = Enum.StreamingIntegrityMode.PauseOutsideLoadedArea end)
	pcall(function() WS.ModelStreamingBehavior = Enum.ModelStreamingBehavior.Improved end)
	pcall(function() WS.StreamOutBehavior = Enum.StreamOutBehavior.Opportunistic end)
	pcall(function() game:GetService("StarterGui").ScreenOrientation = Enum.ScreenOrientation.LandscapeSensor end)
	local pend = F(F(ServerStorage, "PendingAssets"), "DefaultPlace")
	for _, c in WS:GetChildren() do
		if c:IsA("BasePart") and not c:IsA("Terrain") then
			c.Parent = pend
			say("parked stray " .. c.Name .. " in ServerStorage.PendingAssets.DefaultPlace")
		end
	end
end

------------------------------------------------------------------------------------------------------------------
-- 1. Lighting: warm late afternoon, dusty desert air, cartoon sky (existing Lighting children are re-used, not deleted)
------------------------------------------------------------------------------------------------------------------
local function lighting()
	local L = {
		ClockTime = 16.8, GeographicLatitude = 28, Brightness = 2.6, ExposureCompensation = 0.1,
		Ambient = RGB(96, 80, 72), OutdoorAmbient = RGB(170, 140, 120),
		ColorShift_Top = RGB(255, 206, 150), ColorShift_Bottom = RGB(130, 96, 120),
		EnvironmentDiffuseScale = 0.65, EnvironmentSpecularScale = 0.3, GlobalShadows = true, ShadowSoftness = 0.3,
	}
	for k, v in pairs(L) do pcall(function() Lighting[k] = v end) end
	pcall(function() Lighting.LightingStyle = Enum.LightingStyle.Soft end)
	pcall(function() Lighting.PrioritizeLightingQuality = false end)
	local function one(className, name, props)
		local inst = Lighting:FindFirstChildOfClass(className)
		if not inst then inst = Instance.new(className); inst.Parent = Lighting end
		inst.Name = name
		for k, v in pairs(props) do pcall(function() inst[k] = v end) end
		return inst
	end
	one("Atmosphere", "Hollow_Atmosphere", { Density = 0.24, Offset = 0.08, Color = RGB(255, 214, 172), Decay = RGB(200, 150, 120), Glare = 0.35, Haze = 0.9 })
	one("ColorCorrectionEffect", "Hollow_ColorCorrection", { Brightness = 0.02, Contrast = 0.1, Saturation = 0.18, TintColor = RGB(255, 238, 214) })
	one("BloomEffect", "Hollow_Bloom", { Intensity = 0.4, Size = 24, Threshold = 1.8 })
	one("SunRaysEffect", "Hollow_SunRays", { Intensity = 0.06, Spread = 0.5 })
	local dof = Lighting:FindFirstChildOfClass("DepthOfFieldEffect")
	if dof then dof.Enabled = false end -- phones: no DOF (kept, not deleted)
	local sky = one("Sky", "HollowCartoonSky", { SunAngularSize = 16, CelestialBodiesShown = true, StarCount = 0 })
	for _, f in { "Bk", "Dn", "Ft", "Lf", "Rt", "Up" } do sky["Skybox" .. f] = "rbxassetid://" .. SKY[f] end
	sky.SunTextureId = "rbxassetid://" .. SKY.Sun
	local clouds = WS.Terrain:FindFirstChildOfClass("Clouds") or Instance.new("Clouds")
	clouds.Cover, clouds.Density, clouds.Color, clouds.Enabled = 0.32, 0.3, RGB(255, 246, 236), true
	clouds.Parent = WS.Terrain
	say("lighting: ClockTime 16.8 warm, Atmosphere D0.24 Haze0.9, CC Sat0.18, Bloom 0.4/24/1.8, SunRays 0.06, cartoon sky, Clouds 0.32")
end

------------------------------------------------------------------------------------------------------------------
-- 2. Terrain: flat floor under the play area, sand dunes, sandstone mesas (resolution 4)
------------------------------------------------------------------------------------------------------------------
local PLAY = { x0 = -488, x1 = 88, z0 = -208, z1 = 208 } -- hub + ring + 8 margin
local BLEND = 48
local MESAS = { -- x, z, radius, height
	{ -720, -430, 70, 62 }, { -700, 380, 80, 48 }, { -640, -40, 46, 36 }, { 330, -450, 64, 70 },
	{ 380, 390, 74, 54 }, { -180, -520, 58, 44 }, { -220, 520, 60, 40 },
}
local function smooth(t) t = math.clamp(t, 0, 1); return t * t * (3 - 2 * t) end
local function column(x, z)
	local dx = math.max(PLAY.x0 - x, 0, x - PLAY.x1)
	local dz = math.max(PLAY.z0 - z, 0, z - PLAY.z1)
	local d = math.sqrt(dx * dx + dz * dz)
	local dune = 6 + math.noise(x / 110, z / 110, 0.37) * 9 + math.noise(x / 36, z / 36, 1.71) * 2.5
		+ math.sin(x * 0.021 + z * 0.008) * 2
	dune = math.max(dune, 1) * smooth(d / BLEND)
	local h, mat = dune, Enum.Material.Sand
	for _, m in MESAS do
		local r = math.sqrt((x - m[1]) ^ 2 + (z - m[2]) ^ 2)
		local edge = m[3] + math.noise(x / 40, z / 40, m[1] * 0.01) * 14
		local s = smooth((edge - r) / 14)
		local mh = if s > 0 then m[4] * s + math.noise(x / 18, z / 18, 3.3) * 2 * s else 0
		if mh > h + 1 then h, mat = mh, Enum.Material.Sandstone end
	end
	return h, mat
end
local function terrain()
	local T = WS.Terrain
	pcall(function()
		T:SetMaterialColor(Enum.Material.Sand, RGB(226, 194, 146))
		T:SetMaterialColor(Enum.Material.Sandstone, RGB(194, 132, 88))
		T:SetMaterialColor(Enum.Material.Ground, RGB(184, 148, 106))
	end)
	local RES = 4
	local X0, X1, Z0, Z1, Y0, Y1 = -1280, 896, -1088, 1088, -16, 80
	local ny = (Y1 - Y0) / RES
	local CH = 32
	local chunks = 0
	for cx = X0, X1 - 1, CH * RES do
		for cz = Z0, Z1 - 1, CH * RES do
			local nx = math.min(CH, (X1 - cx) / RES)
			local nz = math.min(CH, (Z1 - cz) / RES)
			local mats, occ = table.create(nx), table.create(nx)
			for i = 1, nx do
				local mi, oi = table.create(ny), table.create(ny)
				for j = 1, ny do mi[j] = table.create(nz); oi[j] = table.create(nz) end
				mats[i], occ[i] = mi, oi
				local x = cx + (i - 0.5) * RES
				for k = 1, nz do
					local z = cz + (k - 0.5) * RES
					local h, top = column(x, z)
					for j = 1, ny do
						local yb = Y0 + (j - 1) * RES
						local o = math.clamp((h - 2 - yb) / RES, 0, 1) -- measured in Studio: rendered surface = cell bottom + 4*occ + 2
						mi[j][k] = if o <= 0 then Enum.Material.Air elseif h - yb > 10 and top ~= Enum.Material.Sandstone
							then Enum.Material.Sandstone else top
						oi[j][k] = o
					end
				end
			end
			local region = Region3.new(V3(cx, Y0, cz), V3(cx + nx * RES, Y1, cz + nz * RES))
			T:WriteVoxels(region, RES, mats, occ)
			chunks += 1
			task.wait()
		end
	end
	say(("terrain: %d chunks, region x %d..%d z %d..%d, floor y 0 under hub+ring, dunes + %d mesas"):format(chunks, X0, X1, Z0, Z1, #MESAS))
end

------------------------------------------------------------------------------------------------------------------
-- 3. Geometry + markers
------------------------------------------------------------------------------------------------------------------
local function geometry()
	local Static, Inter, Spawns = F(WS, "StaticGeometry"), F(WS, "Interactables"), F(WS, "SpawnLocations")
	for _, pair in { { Static, "HollowGeo" }, { Inter, "Hollow" }, { Inter, "BurrowRing" }, { Spawns, "HollowSpawn" } } do
		local old = pair[1]:FindFirstChild(pair[2])
		while old do old:Destroy(); old = pair[1]:FindFirstChild(pair[2]) end
	end
	task.wait()
	local geo = M(Static, "HollowGeo")

	-- Hub ------------------------------------------------------------------------------------------------------
	local hub = M(geo, "HubGeo", "Persistent")
	hub.PrimaryPart = P(hub, "PlazaPaving", V3(112, 0.2, 112), CF(8, 0, 0), C.paving, "solid", Enum.Material.Sandstone)
	wall(hub, "HubWall_N", -80, -80, 80, -80, 12, 4, C.adobe, Enum.Material.Sandstone)
	wall(hub, "HubWall_S", -80, 80, 80, 80, 12, 4, C.adobe, Enum.Material.Sandstone)
	wall(hub, "HubWall_E", 80, -80, 80, 80, 12, 4, C.adobe, Enum.Material.Sandstone)
	label(P(hub, "HubSign", V3(0.4, 4, 28), CF(77.8, 9, 0), C.sign, "visual"), "THE HOLLOW", Enum.NormalId.Left)
	P(hub, "LinkPath", V3(60, 0.2, 28), CF(-50, 0, 0), C.path, "solid", Enum.Material.Ground)
	tree(hub, -40, 40, 1, 1)
	P(hub, "WellRim", V3(3, 12, 12), CF(-12, 1.5, 34) * CFrame.Angles(0, 0, math.rad(90)), C.adobe, "solid", Enum.Material.Sandstone, Enum.PartType.Cylinder)
	P(hub, "WellWater", V3(0.4, 9, 9), CF(-12, 2.9, 34) * CFrame.Angles(0, 0, math.rad(90)), C.water, "visual", Enum.Material.Glass, Enum.PartType.Cylinder)
	bench(hub, -20, 52, 0, 1); bench(hub, -58, 18, 90, 2); bench(hub, 30, 56, 0, 3)

	local hollowF = F(Inter, "Hollow")
	tag(P(hollowF, "HollowSafeZone", V3(160, 60, 160), CF(0, 30, 0), C.vol, "volume"), "HollowSafeZone")
	tag(pad(hollowF, "TunnelArrival", 48, 0.1, 0, 8, 8, C.arrival), "TunnelArrival")

	-- Trolley platform (return route to Crumbton): pads on a 1-stud platform, rails behind it.
	local trolley = M(hollowF, "TrolleyPlatform", "Persistent")
	trolley.PrimaryPart = P(trolley, "Platform", V3(72, 1, 12), CF(16, 0.5, -60), C.adobe, "solid", Enum.Material.Sandstone)
	for _, rz in ipairs({ -68.5, -71.5 }) do P(trolley, "Rail", V3(112, 0.5, 0.5), CF(16, 0.45, rz), C.rail, "visual", Enum.Material.Metal) end
	for sx = -38, 70, 6 do P(trolley, "Sleeper", V3(1.2, 0.3, 6), CF(sx, 0.15, -70), C.sleeper, "visual", Enum.Material.Wood) end
	P(trolley, "Bumper", V3(2, 3, 6), CF(73, 1.5, -70), C.pad, "decor")
	for _, tp in ipairs({ { "pad_town", "Critter", 36, C.pad, "TOWN TROLLEY - TO CRUMBTON" }, { "pad_ranger", "Ranger", 0, C.padRanger, "RANGER TROLLEY" } }) do
		tag(pad(trolley, "TrolleyPad_" .. tp[1], tp[3], 1, -60, 10, 10, tp[4]), "TrolleyPad", { PadId = tp[1], Mode = tp[2] })
		P(trolley, "TrolleyPadPole", V3(0.6, 10, 0.6), CF(tp[3] - 6, 6, -65), C.post, "decor")
		label(P(trolley, "TrolleyPadSign", V3(14, 2.5, 0.3), CF(tp[3], 10.5, -65), C.sign, "visual"), tp[5], Enum.NormalId.Back)
	end

	do -- Hollow Market (ex v0.3 SnackSwap booth position), counter faces the lane (+Z)
		local m = M(hollowF, "HollowMarket", "Atomic")
		m.PrimaryPart = P(m, "Counter", V3(16, 4, 4), CF(56, 2, -24), C.market, "solid")
		P(m, "Booth", V3(16, 10, 2), CF(56, 5, -34), C.adobe, "solid", Enum.Material.Sandstone)
		P(m, "Awning", V3(18, 1, 10), CF(56, 10.5, -29), C.awning, "visual", Enum.Material.Fabric)
		label(P(m, "Sign", V3(12, 3, 0.4), CF(56, 13, -23.6), C.sign, "visual"), "HOLLOW MARKET", Enum.NormalId.Back)
		tag(m, "HollowMarket")
	end
	do -- Upgrade board
		local m = M(hollowF, "UpgradeBoard", "Atomic")
		P(m, "PostL", V3(1, 6, 1), CF(50, 3, 30), C.wood, "decor")
		P(m, "PostR", V3(1, 6, 1), CF(62, 3, 30), C.wood, "decor")
		local board = P(m, "Board", V3(14, 8, 1), CF(56, 10, 30), C.upgrade, "solid")
		m.PrimaryPart = board
		label(board, "UPGRADES", Enum.NormalId.Back)
		tag(m, "UpgradeBoard")
	end
	do -- Gadget Burrow + Gadget Bench
		local gb = M(hollowF, "GadgetBurrow", "Atomic")
		local gf = frame(-56, 0, -40, DIR.E)
		gb.PrimaryPart = P(gb, "Counter", V3(12, 4, 4), gf * CF(0, 2, 0), C.gadget, "solid")
		P(gb, "Mound", V3(16, 9, 8), gf * CF(0, 4.5, 6), C.rock, "solid", Enum.Material.Sandstone)
		label(P(gb, "Sign", V3(12, 2.5, 0.4), gf * CF(0, 7, 1.8), C.sign, "visual"), "GADGET BURROW", Enum.NormalId.Front)
		tag(gb, "GadgetBurrow")
		local bench2 = M(hollowF, "GadgetBench", "Atomic")
		local bf = frame(-30, 0, -40, DIR.S)
		bench2.PrimaryPart = P(bench2, "Bench", V3(8, 3.5, 4), bf * CF(0, 1.75, 0), C.gadget, "solid")
		label(P(bench2, "Sign", V3(8, 2.5, 0.4), bf * CF(0, 5, 2.2), C.sign, "visual"), "GADGET BENCH", Enum.NormalId.Front)
		tag(bench2, "GadgetBench")
	end

	local spawnModel = M(F(WS, "SpawnLocations"), "HollowSpawn", "Persistent")
	for i, p in ipairs({ { 16, -10 }, { 16, 10 }, { 0, -10 }, { 0, 10 } }) do
		local s = Instance.new("SpawnLocation")
		s.Name, s.Anchored, s.Size, s.CFrame = ("HollowSpawn_%d"):format(i), true, V3(8, 1, 8), CF(p[1], 0.6, p[2])
		s.Color, s.Material, s.Neutral, s.Duration = C.spawn, Enum.Material.Sandstone, true, 0
		s.TopSurface = Enum.SurfaceType.Smooth
		s.Parent = spawnModel
		nParts += 1
		if i == 1 then spawnModel.PrimaryPart = s end
	end
	task.wait()

	-- Burrow Ring ------------------------------------------------------------------------------------------------
	local ringGeo = M(geo, "BurrowRingGeo")
	local R = Enum.Material.Sandstone
	wall(ringGeo, "RingWall_E_N", -80, -200, -80, -30, 14, 4, C.rock, R)
	wall(ringGeo, "RingWall_E_S", -80, 30, -80, 200, 14, 4, C.rock, R)
	wall(ringGeo, "RingWall_N", -480, -200, -80, -200, 14, 4, C.rock, R)
	wall(ringGeo, "RingWall_S", -480, 200, -80, 200, 14, 4, C.rock, R)
	wall(ringGeo, "RingWall_W", -480, -200, -480, 200, 14, 4, C.rock, R)
	local G = Enum.Material.Ground
	P(ringGeo, "RingRoad_S", V3(324, 0.2, 24), CF(-254, 0, 136), C.path, "solid", G)
	P(ringGeo, "RingRoad_N", V3(324, 0.2, 24), CF(-254, 0, -136), C.path, "solid", G)
	P(ringGeo, "RingRoad_W", V3(24, 0.2, 296), CF(-404, 0, 0), C.path, "solid", G)
	P(ringGeo, "RingRoad_E", V3(24, 0.2, 296), CF(-104, 0, 0), C.path, "solid", G)
	P(ringGeo, "RingRoad_HubLink", V3(28, 0.2, 60), CF(-90, 0, 0), C.path, "solid", G)
	P(ringGeo, "OasisRim", V3(2, 32, 32), CF(-254, 1, 0) * CFrame.Angles(0, 0, math.rad(90)), C.adobe, "solid", R, Enum.PartType.Cylinder)
	P(ringGeo, "OasisWater", V3(0.4, 28, 28), CF(-254, 1.9, 0) * CFrame.Angles(0, 0, math.rad(90)), C.water, "visual", Enum.Material.Glass, Enum.PartType.Cylinder)
	for i, t in ipairs({ { -300, 60 }, { -200, -60 }, { -340, -50 }, { -180, 70 } }) do tree(ringGeo, t[1], t[2], i + 1, 0.8) end
	bench(ringGeo, -254, 24, 0, 4); bench(ringGeo, -254, -24, 180, 5)

	local ringF = F(Inter, "BurrowRing")
	tag(P(ringF, "BurrowRing", V3(400, 60, 400), CF(-280, 30, 0), C.vol, "volume"), "BurrowRing")
	local denF = F(ringF, "DenPlots")

	local function buildDen(idx, px, pz, fx, fz)
		local origin = V3(px, 0, pz)
		local cf = CFrame.lookAt(origin, origin + V3(fx, 0, fz)) -- local -Z faces the ring road
		local function L(lx, ly, lz) return cf * CF(lx, ly, lz) end
		local m = M(denF, ("DenPlot_%02d"):format(idx), "Atomic")
		local base = P(m, "PlotBase", V3(40, 1, 40), L(0, 0.5, 0), C.plot, "solid", Enum.Material.Ground)
		m.PrimaryPart = base
		tag(m, "DenPlot", { PlotIndex = idx, District = math.ceil(idx / 5), OwnerUserId = 0, DenLevel = 0, DenState = "Empty",
			RaidCooldownUntil = 0, RaidsThisHour = 0, RaidInProgress = false, ShieldUntil = 0, ShieldReason = "None" })
		P(m, "BurrowEntrance", V3(12, 7, 8), L(0, 4.5, 16), C.burrow, "solid", Enum.Material.Sandstone)
		P(m, "Fence_Back", V3(40, 2.5, 1), L(0, 2.25, 19.5), C.fence, "decor", Enum.Material.Wood)
		P(m, "Fence_L", V3(1, 2.5, 30), L(-19.5, 2.25, 5), C.fence, "decor", Enum.Material.Wood)
		P(m, "Fence_R", V3(1, 2.5, 30), L(19.5, 2.25, 5), C.fence, "decor", Enum.Material.Wood)
		local jar = M(m, "CrumbJar")
		jar.PrimaryPart = P(jar, "Jar", V3(4, 3.5, 3.5), L(-12, 3, 14) * CFrame.Angles(0, 0, math.rad(90)), C.jar, "solid", nil, Enum.PartType.Cylinder)
		P(jar, "Lid", V3(0.6, 3.8, 3.8), L(-12, 5.3, 14) * CFrame.Angles(0, 0, math.rad(90)), C.burrow, "visual", nil, Enum.PartType.Cylinder)
		tag(jar, "CrumbJar", { PlotIndex = idx, StoredCrumbs = 0 })
		tag(P(m, "RideDock", V3(6, 0.4, 8), L(13, 1.2, -15), C.dock, "marker"), "RideDock", { PlotIndex = idx })
		label(P(m, "PlotSign", V3(6, 4, 0.4), L(-13, 3, -19), C.sign, "visual"), ("Den %02d"):format(idx), Enum.NormalId.Front)
		-- v2 markers (GrayboxV2Markers §5): BuildVolume / DoorPath / DenDoor / LoosePile
		local top = L(0, 1, 0)
		tag(P(m, "BuildVolume", V3(36, 16, 30), top * CF(0, 8, -3), C.vol, "volume"), "BuildVolume", { PlotIndex = idx })
		tag(P(m, "DoorPath", V3(6, 8, 30), top * CF(0, 4, -3), C.vol, "volume"), "DoorPath", { PlotIndex = idx })
		local door = M(m, "DenDoor", "Atomic")
		local dcf = top * CF(0, 0, -19.5)
		local panel = P(door, "Panel", V3(8, 8, 0.4), dcf * CF(0, 4, 0), C.door, "visual")
		panel.Transparency = 0.3
		door.PrimaryPart = panel
		for _, sx in ipairs({ -1, 1 }) do P(door, "Post", V3(1, 9, 1), dcf * CF(sx * 4.5, 4.5, 0), C.doorFrame, "decor") end
		P(door, "Lintel", V3(10, 1, 1), dcf * CF(0, 9.5, 0), C.doorFrame, "visual")
		tag(door, "DenDoor", { PlotIndex = idx, PicksNeeded = 1, CharmGreen = false, CharmPurple = false, CharmGold = false,
			OpenUntil = 0, OpenForCrewId = "" })
		tag(P(m, "LoosePile", V3(3, 1.5, 3), top * CF(-15, 0.75, -13), C.door, "visual"), "LoosePile", { PlotIndex = idx, SizeTier = 0 })
	end
	local idx = 0
	for i = 1, 8 do idx += 1; buildDen(idx, -112 - 48 * (i - 1), 176, 0, -1) end
	task.wait()
	for j = 1, 4 do idx += 1; buildDen(idx, -448, 96 - 64 * (j - 1), 1, 0) end
	for k = 1, 8 do idx += 1; buildDen(idx, -448 + 48 * (k - 1), -176, 0, 1) end
	task.wait()
	say(("geometry: %d parts, %d dens"):format(nParts, idx))

	local EXPECT = { { "HollowSafeZone", 1 }, { "BurrowRing", 1 }, { "TunnelArrival", 1 }, { "TrolleyPad", 2 }, { "HollowMarket", 1 },
		{ "UpgradeBoard", 1 }, { "GadgetBurrow", 1 }, { "GadgetBench", 1 }, { "DenPlot", 20 }, { "BuildVolume", 20 },
		{ "DoorPath", 20 }, { "DenDoor", 20 }, { "LoosePile", 20 }, { "CrumbJar", 20 }, { "RideDock", 20 },
		{ "ShelfSlot", 0 }, { "TrapSlot", 0 }, { "RangerHQ", 0 }, { "TrolleyStop", 0 }, { "BurrowTunnel", 0 } }
	local bad = 0
	for _, e in EXPECT do
		local n = #CS:GetTagged(e[1])
		if n ~= e[2] then bad += 1; say(("tag %s = %d (expected %d) << MISMATCH"):format(e[1], n, e[2])) end
	end
	say(("tag check: %s"):format(bad == 0 and "OK (" .. #EXPECT .. " tags)" or bad .. " mismatch(es)"))
end

setup()
if STEP == "all" or STEP == "lighting" then lighting() end
if STEP == "all" or STEP == "geometry" then geometry() end
if STEP == "all" or STEP == "terrain" then terrain() end
return table.concat(log, "\n")
