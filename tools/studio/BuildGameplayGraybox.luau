--[[
BuildGameplayGraybox.luau  (Critter Snack Heist, GAMEPLAY place)  owner: world-builder  2026-12-05
Run in Studio (Edit mode) via the command bar or the Studio MCP run-code tool. Idempotent: destroys and
rebuilds Workspace.StaticGeometry / Interactables / SpawnLocations and the CSH lighting effects.
Reads with docs/SPEC.md (§3.3 zones, §5 dens, §8.1 tags), docs/CONTRACTS.md §4.2, docs/world/BLUEPRINT.md.

World axes: +X = east (town), -X = west (Burrow Ring), Z north(-)/south(+). Ground top Y = 0. 1 unit = 1 stud.
Chase numbers: critter walk 18 (loaded 12.6 / 9.9), Ranger 17 walk / 22 sprint, Net reach 8, jump ~7.2.

AREA / PIECE                 CENTER (X,Z)     SIZE X x Y x Z        NOTES
The Hollow hub               (0,0)            160 x 60 x 160        HollowSafeZone volume, Persistent model
Hollow Gate arch / trigger   (80,0)           opening 24w x 18h     HollowGate trigger 4 x 18 x 24, GateId gate_main
Snack Swap stall             (56,-28)         16 x 13 x 12          SnackSwap model, faces lane (+Z)
Upgrade board                (56,30)          14 x 14 x 1           no SPEC tag (see BLUEPRINT open items)
Ranger Station               (0,-60)          24 x 15 x 14          RangerStation model, QueueLength 0
Hollow spawns (4)            (8,0)            8 x 1 x 8 each        SpawnLocations/HollowSpawn, Persistent
Burrow Ring                  (-280,0)         400 x 60 x 400        BurrowRing volume; ring road 24 wide
DenPlot x20                  ring, 48 pitch   40 x 1 x 40 base      1-8 north row, 9-12 west col, 13-20 south row; Atomic
  per plot                   local, -Z=road   20 ShelfSlot 3x0.4x3, 8 TrapSlot 4x0.2x4, CrumbJar d3.5 h4, RideDock 6x0.4x8
Crumbton town                (408,0)          656 x 640             streets 32 wide (20 road + 2x6 walk), hedges 16 tall
Butterbun Bakery  T1         bldg (184,-64)   72 x 16 x 56          vol 144x40x72 @ (212,-64); doors W(back) S E; ~120 from gate
Sugarplum Corner Candy Co T2 bldg (392,96)    80 x 16 x 64          vol 132x40x80 @ (410,96); doors N W E S
Food Truck Alley  T3         lot (600,-104)   160 x 12 x 160        vol = lot; gateways W E N S; 4 trucks 24x11x10
Lost & Found Pen             (400,-104)       28 x 15 x 28          town square; PenExit 1-3 at (336,-40) (464,-40) (400,-180)
Doorways                     all zones        8 w x 10 h            lintel above; invisible Shutter_N placeholders
Cover                        low 2.5-4 (vaultable), LOS blockers >= 8 tall, loop obstacles >= 12 wide (> Net 8)
]]

local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local WS = game:GetService("Workspace")

local stats = { parts = 0, models = 0, warnings = 0, tags = {} }
local RGB, V3, CF = Color3.fromRGB, Vector3.new, CFrame.new

-- Safe property set; value may be a function so Enum lookups that might not exist are also guarded.
local function try(obj, prop, value)
	local ok, err = pcall(function()
		local v = value
		if type(v) == "function" then v = v() end
		obj[prop] = v
	end)
	if not ok then
		stats.warnings += 1
		warn(("[CSH Graybox] could not set %s.%s: %s"):format(obj.Name, prop, tostring(err)))
	end
	return ok
end

local function tag(inst, tagName, attrs)
	CollectionService:AddTag(inst, tagName)
	stats.tags[tagName] = (stats.tags[tagName] or 0) + 1
	if attrs then
		for k, v in pairs(attrs) do inst:SetAttribute(k, v) end
	end
	return inst
end

local C = {
	safe = RGB(168, 222, 160), safeDark = RGB(128, 190, 122), hedge = RGB(78, 140, 84), hedgeLow = RGB(110, 170, 100),
	path = RGB(222, 200, 160), plot = RGB(196, 172, 132), burrow = RGB(120, 92, 70), shelf = RGB(150, 120, 90),
	slot = RGB(245, 245, 235), safeSlot = RGB(255, 205, 80), trap = RGB(230, 90, 90), jar = RGB(240, 180, 90),
	dock = RGB(90, 160, 230), grass = RGB(146, 196, 120), road = RGB(96, 98, 110), walk = RGB(206, 204, 196),
	houses = { RGB(240, 214, 190), RGB(200, 210, 240), RGB(236, 200, 220), RGB(210, 236, 206) }, roof = RGB(150, 90, 80),
	trunk = RGB(120, 84, 60), canopy = RGB(96, 170, 96), bush = RGB(70, 150, 80), bin = RGB(120, 130, 140),
	lamp = RGB(60, 60, 70), lampHead = RGB(255, 220, 150), planter = RGB(90, 150, 90), bench = RGB(160, 110, 70),
	beacon = RGB(70, 130, 255), tutorial = RGB(255, 200, 60), spawnMk = RGB(255, 255, 255), alarm = RGB(255, 90, 60),
	pen = RGB(255, 150, 200), penExit = RGB(255, 235, 120), ranger = RGB(70, 120, 200), swap = RGB(255, 180, 80),
	upgrade = RGB(140, 110, 220), gate = RGB(150, 110, 80), sign = RGB(40, 40, 60), volume = RGB(255, 255, 255),
}

-- Collision/query profiles. solid: walls/floors/cover (blocks LOS raycasts). decor: collides, ignored by queries.
-- visual: no collision. marker: gameplay slot shown at 50%. volume/trigger: invisible, never hit by raycasts.
local KIND = {
	solid   = { CanCollide = true,  CanQuery = true,  CanTouch = false, CastShadow = true,  Transparency = 0 },
	decor   = { CanCollide = true,  CanQuery = false, CanTouch = false, CastShadow = true,  Transparency = 0 },
	visual  = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = true,  Transparency = 0 },
	marker  = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 0.5 },
	volume  = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 1 },
	trigger = { CanCollide = false, CanQuery = false, CanTouch = true,  CastShadow = false, Transparency = 1 },
}

local function P(parent, name, size, cframe, color, kind, shape)
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	if shape then p.Shape = shape end
	p.Size = size
	p.CFrame = cframe
	p.Color = color
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	for prop, v in pairs(KIND[kind or "solid"]) do p[prop] = v end
	p.Parent = parent
	stats.parts += 1
	return p
end

-- Box with its bottom at yBase.
local function B(parent, name, sx, sy, sz, x, yBase, z, color, kind)
	return P(parent, name, V3(sx, sy, sz), CF(x, yBase + sy / 2, z), color, kind)
end

-- Vertical cylinder with its bottom at yBase.
local function CYL(parent, name, d, h, x, yBase, z, color, kind)
	return P(parent, name, V3(h, d, d), CF(x, yBase + h / 2, z) * CFrame.Angles(0, 0, math.rad(90)), color, kind, Enum.PartType.Cylinder)
end

local function BALL(parent, name, d, x, yc, z, color, kind)
	return P(parent, name, V3(d, d, d), CF(x, yc, z), color, kind, Enum.PartType.Ball)
end

local function M(parent, name, streamingMode)
	local m = Instance.new("Model")
	m.Name = name
	if streamingMode then
		try(m, "ModelStreamingMode", function() return Enum.ModelStreamingMode[streamingMode] end)
	end
	m.Parent = parent
	stats.models += 1
	return m
end

local function F(parent, name)
	local f = Instance.new("Folder")
	f.Name = name
	f.Parent = parent
	return f
end

local function label(part, text, face)
	local g = Instance.new("SurfaceGui")
	g.Face = face or Enum.NormalId.Front
	try(g, "SizingMode", function() return Enum.SurfaceGuiSizingMode.PixelsPerStud end)
	try(g, "PixelsPerStud", 20)
	try(g, "LightInfluence", 0)
	g.Parent = part
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.TextScaled = true
	t.Font = Enum.Font.FredokaOne
	t.Text = text
	t.TextColor3 = Color3.new(1, 1, 1)
	t.TextStrokeColor3 = RGB(26, 26, 46)
	t.TextStrokeTransparency = 0
	t.Parent = g
	return g
end

-- Axis-aligned wall between two points (any direction works), bottom at y = 0.
local function wallSeg(parent, name, x1, z1, x2, z2, h, thick, color, kind)
	local a, b = V3(x1, h / 2, z1), V3(x2, h / 2, z2)
	local len = (b - a).Magnitude
	return P(parent, name, V3(thick, h, len), CFrame.lookAt((a + b) / 2, b), color, kind or "solid")
end

-- 32-wide street: sidewalk slab (top 0.1) + 20-wide road (top 0.15).
local function street(parent, name, x1, z1, x2, z2)
	local a, b = V3(x1, 0, z1), V3(x2, 0, z2)
	local len = (b - a).Magnitude
	local cf = CFrame.lookAt((a + b) / 2, b)
	P(parent, name .. "_Walk", V3(32, 0.2, len), cf, C.walk, "solid")
	P(parent, name .. "_Road", V3(20, 0.2, len), cf * CF(0, 0.05, 0), C.road, "solid")
end

-- Rectangular room/lot walls with 8w x 10h doorways. doors = { {side "N"|"S"|"W"|"E", offset along side} }.
-- N = -Z side, S = +Z side. Returns door centre positions (in order given) for shutters / docs.
local DOOR_W, DOOR_H, WALL_T = 8, 10, 2
local function shell(parent, cx, cz, sx, sz, h, color, doors, baseY)
	baseY = baseY or 0.5
	local sides = {
		N = { x = cx, z = cz - sz / 2 + WALL_T / 2, len = sx, alongX = true },
		S = { x = cx, z = cz + sz / 2 - WALL_T / 2, len = sx, alongX = true },
		W = { x = cx - sx / 2 + WALL_T / 2, z = cz, len = sz - 2 * WALL_T, alongX = false },
		E = { x = cx + sx / 2 - WALL_T / 2, z = cz, len = sz - 2 * WALL_T, alongX = false },
	}
	local doorPos = {}
	for _, sideName in ipairs({ "N", "S", "W", "E" }) do
		local s = sides[sideName]
		local offs = {}
		for i, d in ipairs(doors) do
			if d[1] == sideName then
				table.insert(offs, d[2])
				doorPos[i] = s.alongX and V3(s.x + d[2], baseY + DOOR_H / 2, s.z) or V3(s.x, baseY + DOOR_H / 2, s.z + d[2])
			end
		end
		table.sort(offs)
		local function piece(name, a, b, y0, hh)
			local mid, len = (a + b) / 2, b - a
			if len <= 0.05 then return end
			if s.alongX then
				P(parent, name, V3(len, hh, WALL_T), CF(s.x + mid, y0 + hh / 2, s.z), color, "solid")
			else
				P(parent, name, V3(WALL_T, hh, len), CF(s.x, y0 + hh / 2, s.z + mid), color, "solid")
			end
		end
		local cur = -s.len / 2
		for i, off in ipairs(offs) do
			piece(("Wall%s_%d"):format(sideName, i), cur, off - DOOR_W / 2, baseY, h)
			piece(("Lintel%s_%d"):format(sideName, i), off - DOOR_W / 2, off + DOOR_W / 2, baseY + DOOR_H, h - DOOR_H)
			cur = off + DOOR_W / 2
		end
		piece(("Wall%s_end"):format(sideName), cur, s.len / 2, baseY, h)
	end
	return doorPos
end

local function tree(parent, x, z, i)
	CYL(parent, ("TreeTrunk_%02d"):format(i), 3, 12, x, 0, z, C.trunk, "solid")
	BALL(parent, ("TreeCanopy_%02d"):format(i), 14, x, 15, z, C.canopy, "visual")
end

local function bench(parent, x, z, rotY, i)
	P(parent, ("Bench_%02d"):format(i), V3(6, 2.5, 2), CF(x, 1.25, z) * CFrame.Angles(0, math.rad(rotY or 0), 0), C.bench, "decor")
end

local function planter(parent, x, z, i, size)
	size = size or 12
	B(parent, ("LoopPlanter_%02d"):format(i), size, 4, size, x, 0, z, C.planter, "solid")
end

local hideCount = 0
local function hideSpot(parent, hideType, x, z, baseY)
	hideCount += 1
	baseY = baseY or 0
	local m = M(parent, ("HideSpot_%s_%02d"):format(hideType, hideCount))
	local body
	if hideType == "Bin" then
		body = CYL(m, "Body", 4, 5, x, baseY, z, C.bin, "solid")
	else
		body = BALL(m, "Body", 7, x, baseY + 3, z, C.bush, "solid")
	end
	local a = Instance.new("Attachment")
	a.Name = "HidePoint"
	a.Parent = body
	m.PrimaryPart = body
	tag(m, "HideSpot", { HideType = hideType, Occupied = false })
	return m
end

------------------------------------------------------------------------------------------------
-- 0. Clean previous build (idempotent)
------------------------------------------------------------------------------------------------
for _, n in ipairs({ "StaticGeometry", "Interactables", "SpawnLocations" }) do
	local old = WS:FindFirstChild(n)
	while old do
		old:Destroy()
		old = WS:FindFirstChild(n)
	end
end

task.wait(0.1)
local Static = F(WS, "StaticGeometry")
local Inter = F(WS, "Interactables")
local Spawns = F(WS, "SpawnLocations")

------------------------------------------------------------------------------------------------
-- 1. Workspace streaming (matches default.project.json) and Lighting
------------------------------------------------------------------------------------------------
try(WS, "StreamingEnabled", true)
try(WS, "StreamingIntegrityMode", function() return Enum.StreamingIntegrityMode.PauseOutsideLoadedArea end)
try(WS, "StreamingMinRadius", 64)
try(WS, "StreamingTargetRadius", 1024)
try(WS, "ModelStreamingBehavior", function() return Enum.ModelStreamingBehavior.Improved end)
try(WS, "StreamOutBehavior", function() return Enum.StreamOutBehavior.Opportunistic end)

try(Lighting, "LightingStyle", function() return Enum.LightingStyle.Soft end)
try(Lighting, "PrioritizeLightingQuality", false)
local LIGHTING = {
	ClockTime = 17.4, GeographicLatitude = 30, Brightness = 2.4, ExposureCompensation = 0.15,
	Ambient = RGB(88, 78, 104), OutdoorAmbient = RGB(156, 138, 170),
	ColorShift_Top = RGB(255, 214, 170), ColorShift_Bottom = RGB(120, 100, 150),
	EnvironmentDiffuseScale = 0.7, EnvironmentSpecularScale = 0.35, GlobalShadows = true, ShadowSoftness = 0.35,
}
for prop, v in pairs(LIGHTING) do try(Lighting, prop, v) end

local removedFx = 0
for _, child in ipairs(Lighting:GetChildren()) do
	if child:IsA("Atmosphere") or child:IsA("BloomEffect") or child:IsA("ColorCorrectionEffect") or child:IsA("SunRaysEffect") then
		child:Destroy()
		removedFx += 1
	end
end
local function fx(className, name, props)
	local inst = Instance.new(className)
	inst.Name = name
	for prop, v in pairs(props) do try(inst, prop, v) end
	inst.Parent = Lighting
end
fx("Atmosphere", "CSH_Atmosphere", { Density = 0.26, Offset = 0.12, Color = RGB(255, 200, 168), Decay = RGB(150, 118, 178), Glare = 0.3, Haze = 1.1 })
fx("ColorCorrectionEffect", "CSH_ColorCorrection", { Brightness = 0.03, Contrast = 0.08, Saturation = 0.2, TintColor = RGB(255, 243, 230) })
fx("BloomEffect", "CSH_Bloom", { Intensity = 0.55, Size = 28, Threshold = 1.5 })
fx("SunRaysEffect", "CSH_SunRays", { Intensity = 0.06, Spread = 0.55 })

------------------------------------------------------------------------------------------------
-- 2. The Hollow hub (safe) + gate + hub interactables
------------------------------------------------------------------------------------------------
local hub = M(Static, "TheHollow", "Persistent")
local hubGround = B(hub, "HubGround", 160, 1, 160, 0, -1, 0, C.safe, "solid")
hub.PrimaryPart = hubGround
wallSeg(hub, "Hedge_HubN", -80, -80, 80, -80, 16, 4, C.hedge)
wallSeg(hub, "Hedge_HubS", -80, 80, 80, 80, 16, 4, C.hedge)
B(hub, "GatePillarN", 6, 20, 6, 80, 0, -15, C.gate, "solid")
B(hub, "GatePillarS", 6, 20, 6, 80, 0, 15, C.gate, "solid")
B(hub, "GateBeam", 6, 4, 36, 80, 18, 0, C.gate, "solid")
label(B(hub, "GateSignOut", 0.4, 3, 20, 83.2, 18.5, 0, C.sign, "visual"), "THE HOLLOW", Enum.NormalId.Right)
label(B(hub, "GateSignIn", 0.4, 3, 20, 76.8, 18.5, 0, C.sign, "visual"), "TO CRUMBTON", Enum.NormalId.Left)
B(hub, "LanePath", 80, 0.2, 24, 40, -0.05, 0, C.path, "solid")
CYL(hub, "HollowTreeTrunk", 10, 26, -40, 0, 40, C.trunk, "solid")
BALL(hub, "HollowTreeCanopy", 44, -40, 34, 40, C.canopy, "visual")
bench(hub, -20, 52, 0, 1)
bench(hub, -58, 18, 90, 2)
bench(hub, 30, 56, 0, 3)

local hollowFolder = F(Inter, "Hollow")
local safeZone = P(hollowFolder, "HollowSafeZone", V3(160, 60, 160), CF(0, 30, 0), C.volume, "volume")
tag(safeZone, "HollowSafeZone")
local gateTrigger = P(hollowFolder, "HollowGate_main", V3(4, 18, 24), CF(80, 9, 0), C.volume, "trigger")
tag(gateTrigger, "HollowGate", { GateId = "gate_main" })

local swap = M(hollowFolder, "SnackSwap")
local swapCounter = B(swap, "Counter", 16, 4, 4, 56, 0, -24, C.swap, "solid")
swap.PrimaryPart = swapCounter
B(swap, "Booth", 16, 10, 2, 56, 0, -34, C.swap, "solid")
B(swap, "Awning", 18, 1, 10, 56, 10, -29, C.trap, "visual")
label(B(swap, "Sign", 12, 3, 0.4, 56, 11.5, -23.6, C.sign, "visual"), "SNACK SWAP", Enum.NormalId.Back)
tag(swap, "SnackSwap")

local upgrade = M(hollowFolder, "UpgradeBoard")
B(upgrade, "PostL", 1, 6, 1, 50, 0, 30, C.gate, "decor")
B(upgrade, "PostR", 1, 6, 1, 62, 0, 30, C.gate, "decor")
local board = B(upgrade, "Board", 14, 8, 1, 56, 6, 30, C.upgrade, "solid")
upgrade.PrimaryPart = board
label(board, "UPGRADES", Enum.NormalId.Front)

local station = M(hollowFolder, "RangerStation")
local desk = B(station, "Desk", 20, 4, 5, 0, 0, -54, C.ranger, "solid")
station.PrimaryPart = desk
B(station, "Kiosk", 24, 14, 2, 0, 0, -66, C.ranger, "solid")
B(station, "Roof", 26, 1, 14, 0, 14, -60, C.sign, "visual")
label(B(station, "Sign", 16, 3, 0.4, 0, 9.5, -64.8, C.sign, "visual"), "RANGER STATION", Enum.NormalId.Back)
tag(station, "RangerStation", { QueueLength = 0 })

local spawnModel = M(Spawns, "HollowSpawn", "Persistent")
for i, p in ipairs({ { 16, -10 }, { 16, 10 }, { 0, -10 }, { 0, 10 } }) do
	local s = Instance.new("SpawnLocation")
	s.Name = ("HollowSpawn_%d"):format(i)
	s.Anchored = true
	s.Size = V3(8, 1, 8)
	s.CFrame = CF(p[1], 0.5, p[2])
	s.Color = C.spawnMk
	s.Material = Enum.Material.SmoothPlastic
	s.Neutral = true
	s.Duration = 0
	s.CanTouch = true
	s.Parent = spawnModel
	stats.parts += 1
	if i == 1 then spawnModel.PrimaryPart = s end
end

------------------------------------------------------------------------------------------------
-- 3. Burrow Ring: ground, hedges, ring road, 20 DenPlots
------------------------------------------------------------------------------------------------
local ringGeo = M(Static, "BurrowRingGeo")
B(ringGeo, "BurrowGround", 400, 1, 400, -280, -1, 0, C.safeDark, "solid")
wallSeg(ringGeo, "Hedge_X-80_N", -80, -200, -80, -30, 16, 4, C.hedge)
wallSeg(ringGeo, "Hedge_X-80_S", -80, 30, -80, 200, 16, 4, C.hedge)
wallSeg(ringGeo, "Hedge_RingN", -480, -200, -80, -200, 16, 4, C.hedge)
wallSeg(ringGeo, "Hedge_RingS", -480, 200, -80, 200, 16, 4, C.hedge)
wallSeg(ringGeo, "Hedge_RingW", -480, -200, -480, 200, 16, 4, C.hedge)
B(ringGeo, "RingRoad_N", 324, 0.2, 24, -254, -0.1, 136, C.path, "solid")
B(ringGeo, "RingRoad_S", 324, 0.2, 24, -254, -0.1, -136, C.path, "solid")
B(ringGeo, "RingRoad_W", 24, 0.2, 296, -404, -0.1, 0, C.path, "solid")
B(ringGeo, "RingRoad_E", 24, 0.2, 296, -104, -0.1, 0, C.path, "solid")
B(ringGeo, "RingRoad_HubLink", 28, 0.2, 60, -90, -0.1, 0, C.path, "solid")
planter(ringGeo, -254, 0, 1, 16)
for i, t in ipairs({ { -300, 60 }, { -200, -60 }, { -340, -50 }, { -180, 70 } }) do tree(ringGeo, t[1], t[2], i) end
bench(ringGeo, -254, 20, 0, 4)
bench(ringGeo, -254, -20, 0, 5)

local ringFolder = F(Inter, "BurrowRing")
tag(P(ringFolder, "BurrowRing", V3(400, 60, 400), CF(-280, 30, 0), C.volume, "volume"), "BurrowRing")
local denFolder = F(ringFolder, "DenPlots")

local TRAP_POS = { { -6, -14 }, { 6, -14 }, { -9, -7 }, { 9, -7 }, { -4, 0 }, { 4, 0 }, { -9, 7 }, { 9, 7 } }
local function buildDen(idx, px, pz, fx_, fz_)
	local origin = V3(px, 0, pz)
	local cf = CFrame.lookAt(origin, origin + V3(fx_, 0, fz_)) -- local -Z faces the ring road
	local function L(lx, ly, lz) return cf * CF(lx, ly, lz) end
	local m = M(denFolder, ("DenPlot_%02d"):format(idx), "Atomic")
	local base = P(m, "PlotBase", V3(40, 1, 40), L(0, 0.5, 0), C.plot, "solid")
	m.PrimaryPart = base
	tag(m, "DenPlot", { PlotIndex = idx, OwnerUserId = 0, DenLevel = 0, ShieldUntil = 0, ShieldReason = "None" })
	P(m, "BurrowEntrance", V3(12, 7, 8), L(0, 4.5, 16), C.burrow, "solid")
	P(m, "Hedge_Back", V3(40, 2.5, 1), L(0, 2.25, 19.5), C.hedgeLow, "decor")
	P(m, "Hedge_L", V3(1, 2.5, 30), L(-19.5, 2.25, 5), C.hedgeLow, "decor")
	P(m, "Hedge_R", V3(1, 2.5, 30), L(19.5, 2.25, 5), C.hedgeLow, "decor")
	P(m, "ShelfRack_L", V3(2, 8, 18), L(-17, 5, 3), C.shelf, "solid")
	P(m, "ShelfRack_R", V3(2, 8, 18), L(17, 5, 3), C.shelf, "solid")
	P(m, "SafeShelf", V3(8, 4, 4), L(12, 3, 15), C.safeSlot, "solid")
	-- ShelfSlots: 1-2 on the Safe Shelf, 3-11 left rack, 12-20 right rack (3 columns x 3 tiers)
	for s = 1, 20 do
		local lx, ly, lz
		if s <= 2 then
			lx, ly, lz = (s == 1) and 10 or 14, 5.2, 15
		else
			local k = (s - 3) % 9
			lx = (s <= 11) and -14.5 or 14.5
			lz = ({ -3, 3, 9 })[k % 3 + 1]
			ly = 1 + ({ 2, 4.5, 7 })[math.floor(k / 3) + 1]
		end
		local slot = P(m, ("ShelfSlot_%02d"):format(s), V3(3, 0.4, 3), L(lx, ly, lz), s <= 2 and C.safeSlot or C.slot, "marker")
		tag(slot, "ShelfSlot", { PlotIndex = idx, SlotIndex = s, IsSafeShelf = s <= 2, SnackId = "" })
	end
	for t, p in ipairs(TRAP_POS) do
		local slot = P(m, ("TrapSlot_%d"):format(t), V3(4, 0.2, 4), L(p[1], 1.1, p[2]), C.trap, "marker")
		tag(slot, "TrapSlot", { PlotIndex = idx, SlotIndex = t, TrapType = "", Armed = false })
	end
	local jar = M(m, "CrumbJar")
	local jarBody = P(jar, "Jar", V3(4, 3.5, 3.5), L(-12, 3, 14) * CFrame.Angles(0, 0, math.rad(90)), C.jar, "solid", Enum.PartType.Cylinder)
	P(jar, "Lid", V3(0.6, 3.8, 3.8), L(-12, 5.3, 14) * CFrame.Angles(0, 0, math.rad(90)), C.burrow, "visual", Enum.PartType.Cylinder)
	jar.PrimaryPart = jarBody
	tag(jar, "CrumbJar", { PlotIndex = idx, StoredCrumbs = 0 })
	tag(P(m, "RideDock", V3(6, 0.4, 8), L(13, 1.2, -15), C.dock, "marker"), "RideDock", { PlotIndex = idx })
	label(P(m, "PlotSign", V3(6, 4, 0.4), L(-13, 3, -19), C.sign, "visual"), ("Den %02d"):format(idx), Enum.NormalId.Front)
end

local plotIdx = 0
for i = 1, 8 do plotIdx += 1; buildDen(plotIdx, -112 - 48 * (i - 1), 176, 0, -1); task.wait(0.08) end -- north row, faces -Z
for j = 1, 4 do plotIdx += 1; buildDen(plotIdx, -448, 96 - 64 * (j - 1), 1, 0); task.wait(0.08) end -- west column, faces +X
for k = 1, 8 do plotIdx += 1; buildDen(plotIdx, -448 + 48 * (k - 1), -176, 0, 1); task.wait(0.08) end -- south row, faces +Z

------------------------------------------------------------------------------------------------
-- 4. Crumbton town: ground, perimeter, streets, houses, cover, lamps
------------------------------------------------------------------------------------------------
local town = F(Static, "Crumbton")
B(town, "TownGround", 656, 1, 640, 408, -1, 0, C.grass, "solid")
wallSeg(town, "Hedge_TownN", 80, -320, 736, -320, 16, 4, C.hedge)
wallSeg(town, "Hedge_TownS", 80, 320, 736, 320, 16, 4, C.hedge)
wallSeg(town, "Hedge_TownE", 736, -320, 736, 320, 16, 4, C.hedge)
wallSeg(town, "Hedge_X80_N", 80, -320, 80, -18, 16, 4, C.hedge) -- also the hub's east wall
wallSeg(town, "Hedge_X80_S", 80, 18, 80, 320, 16, 4, C.hedge)

local streets = F(town, "Streets")
for _, s in ipairs({
	{ "GateSt", 80, 0, 736, 0 }, { "NorthLn", 96, -208, 736, -208 }, { "SouthLn", 96, 208, 736, 208 },
	{ "HedgeRow", 112, -320, 112, 320 }, { "MiddleSt", 304, -320, 304, 320 }, { "MarketSt", 496, -320, 496, 320 },
	{ "EastEnd", 704, -320, 704, 320 },
}) do street(streets, s[1], s[2], s[3], s[4], s[5]) end

local houses = F(town, "Houses")
local hn = 0
for _, zc in ipairs({ -282, 282 }) do -- north and south house strips
	for _, r in ipairs({ { 128, 288 }, { 320, 480 }, { 512, 688 } }) do
		local x0 = r[1] + ((r[2] - r[1]) - 132) / 2 + 18
		for i = 0, 2 do
			hn += 1
			local h = ({ 22, 28, 24 })[i + 1]
			B(houses, ("House_%02d"):format(hn), 36, h, 40, x0 + 48 * i, 0, zc, C.houses[hn % 4 + 1], "solid")
			B(houses, ("HouseRoof_%02d"):format(hn), 38, 2, 42, x0 + 48 * i, h, zc, C.roof, "visual")
		end
	end
end
for _, h in ipairs({ { 168, 60, 26 }, { 248, 60, 22 }, { 208, 150, 24 } }) do -- block B4 houses with alleys
	hn += 1
	B(houses, ("House_%02d"):format(hn), 36, h[3], 30, h[1], 0, h[2], C.houses[hn % 4 + 1], "solid")
	B(houses, ("HouseRoof_%02d"):format(hn), 38, 2, 32, h[1], h[3], h[2], C.roof, "visual")
end

local cover = F(town, "Cover")
local pn = 1
for _, p in ipairs({ { 352, -136 }, { 448, -136 }, { 356, -68 }, { 444, -68 }, { 548, 52 }, { 652, 52 }, { 548, 156 }, { 652, 156 }, { 208, 104 }, { 176, -150 }, { 256, -150 } }) do
	pn += 1
	planter(cover, p[1], p[2], pn)
end
CYL(cover, "ParkFountain", 18, 3.5, 600, 0, 104, C.dock, "solid")
CYL(cover, "ParkFountainSpout", 2, 8, 600, 3.5, 104, C.slot, "decor")
for i, t in ipairs({ { 140, 186 }, { 276, 108 }, { 532, 32 }, { 668, 32 }, { 532, 176 }, { 668, 176 }, { 332, -182 }, { 468, -182 },
	{ 140, -180 }, { 280, -180 }, { 152, -240 }, { 400, -240 }, { 640, 240 }, { 260, 240 } }) do
	tree(cover, t[1], t[2], 10 + i)
end
for i, b in ipairs({ { 400, -40, 0 }, { 370, -160, 0 }, { 430, -160, 0 }, { 600, 72, 0 }, { 600, 136, 0 } }) do
	bench(cover, b[1], b[2], b[3], 10 + i)
end
local lamps = F(town, "Lamps")
for x = 144, 656, 64 do
	for _, z in ipairs({ -13, 13 }) do
		B(lamps, "LampPost", 0.8, 12, 0.8, x, 0, z, C.lamp, "decor")
		local head = BALL(lamps, "LampHead", 2, x, 12.6, z, C.lampHead, "visual")
		head.Material = Enum.Material.Neon
		local light = Instance.new("PointLight")
		light.Brightness = 1
		light.Range = 18
		light.Color = C.lampHead
		light.Shadows = false
		light.Parent = head
	end
end

------------------------------------------------------------------------------------------------
-- 5. Heist zones (HeistZone models, Atomic). Props/spawns/alarms are local to the building centre.
--    prop = {name, lx, lz, sx, sy, sz, kind?, cyl?}; spawn = {lx, lz, surfaceTopY}; alarm = {lx, lz}
------------------------------------------------------------------------------------------------
local ZONES = {
	{
		id = "zone_bakery", name = "Butterbun Bakery", tier = 1, unlock = 0, odds = "C80,R18,E2,L0",
		wall = RGB(236, 196, 140), floor = RGB(250, 232, 200), prop = RGB(200, 150, 100),
		vol = { 212, -64, 144, 72 }, bld = { 184, -64, 72, 56, 16 }, signSide = "S",
		doors = { { "W", 0 }, { "S", 20 }, { "E", -8 } }, -- W = tutorial back door off Hedge Row
		props = {
			{ "Counter", -6, 18, 30, 3.5, 4 }, { "DisplayIsland", 0, -2, 14, 4, 10 },
			{ "Oven1", -24, -22, 10, 10, 6 }, { "Oven2", -10, -22, 10, 10, 6 }, { "Oven3", 4, -22, 10, 10, 6 },
			{ "BreadRack", 24, -6, 3, 9, 16 }, { "FlourSacks", -24, 14, 6, 3, 8 },
			{ "YardCrate1", 52, -14, 6, 5, 6 }, { "YardCrate2", 72, 10, 6, 5, 6 }, { "YardCrate3", 88, -12, 6, 5, 6 },
			{ "YardFence", 68, -33, 40, 4, 1, "decor" },
		},
		spawns = { { -16, 18, 4 }, { -6, 18, 4 }, { 4, 18, 4 }, { -4, -2, 4.5 }, { 4, -2, 4.5 }, { -24, -16, 0.5 },
			{ -10, -16, 0.5 }, { 4, -16, 0.5 }, { 20, -6, 0.5 }, { -24, 14, 3.5 }, { 52, -6, 0.5 }, { 80, 10, 0.5 } },
		alarmsActive = 3, alarms = { { -14, 6 }, { 14, 8 }, { -30, -10 }, { 28, 18 }, { 60, 0 } },
	},
	{
		id = "zone_candy", name = "Sugarplum Corner Candy Co.", tier = 2, unlock = 2, odds = "C60,R30,E9,L1",
		wall = RGB(240, 150, 196), floor = RGB(255, 222, 236), prop = RGB(200, 100, 160),
		vol = { 410, 96, 132, 80 }, bld = { 392, 96, 80, 64, 16 }, signSide = "N",
		doors = { { "N", -20 }, { "W", 0 }, { "E", 10 }, { "S", 20 } },
		props = {
			{ "GumballTower", 0, 0, 12, 12, 12, "solid", true },
			{ "ShelfRow1", -20, -16, 20, 8, 3 }, { "ShelfRow2", -20, 16, 20, 8, 3 }, { "ShelfRow3", 22, -16, 20, 8, 3 },
			{ "Counter", 22, 18, 22, 3.5, 4 }, { "CandyBin1", -4, 22, 8, 3, 5 }, { "CandyBin2", -28, 0, 5, 3, 10 },
			{ "GardenPlanter", 60, 20, 12, 4, 12 }, { "Lollipop", 58, -12, 1, 10, 1, "decor" },
		},
		spawns = { { -26, -12, 0.5 }, { -14, -12, 0.5 }, { -26, 12, 0.5 }, { -14, 12, 0.5 }, { 16, -12, 0.5 }, { 28, -12, 0.5 },
			{ 16, 18, 4 }, { 28, 18, 4 }, { -4, 22, 3.5 }, { -28, 0, 3.5 }, { 0, -8, 0.5 }, { 0, 8, 0.5 }, { 8, 0, 0.5 }, { 60, 8, 0.5 } },
		alarmsActive = 4, alarms = { { -8, -24 }, { 8, 24 }, { -34, -24 }, { 34, -4 }, { -34, 24 }, { 50, -20 } },
	},
	{
		id = "zone_trucks", name = "Food Truck Alley", tier = 3, unlock = 4, odds = "C45,R35,E17,L3",
		wall = RGB(196, 110, 90), floor = RGB(150, 150, 160), prop = RGB(80, 190, 200),
		vol = { 600, -104, 160, 160 }, bld = { 600, -104, 160, 160, 12 }, signSide = "S",
		doors = { { "W", 0 }, { "E", 0 }, { "N", -30 }, { "S", 30 } },
		props = {
			{ "Truck1", -36, -40, 24, 11, 10 }, { "Truck2", 40, -36, 10, 11, 24 }, { "Truck3", -40, 36, 10, 11, 24 },
			{ "Truck4", 36, 40, 24, 11, 10 }, { "CondimentKiosk", 0, 0, 12, 7, 12 },
			{ "PicnicTable1", -16, 14, 10, 3, 6 }, { "PicnicTable2", 16, -14, 10, 3, 6 },
		},
		spawns = { { -44, -33, 0.5 }, { -36, -33, 0.5 }, { -28, -33, 0.5 }, { 33, -44, 0.5 }, { 33, -36, 0.5 }, { 33, -28, 0.5 },
			{ -33, 28, 0.5 }, { -33, 36, 0.5 }, { -33, 44, 0.5 }, { 28, 33, 0.5 }, { 36, 33, 0.5 }, { 44, 33, 0.5 },
			{ -16, 14, 3.5 }, { 16, -14, 3.5 }, { 0, -8, 0.5 }, { 0, 8, 0.5 } },
		alarmsActive = 5, alarms = { { -20, -20 }, { 20, 20 }, { -56, 0 }, { 56, 0 }, { 0, -56 }, { 0, 56 }, { -56, -60 } },
	},
}

local zonesFolder = F(Inter, "HeistZones")
for _, z in ipairs(ZONES) do task.wait(0.3)
	local m = M(zonesFolder, z.id, "Atomic")
	local vx, vz, vsx, vsz = table.unpack(z.vol)
	local bx, bz, bsx, bsz, bh = table.unpack(z.bld)
	local vol = P(m, "ZoneVolume", V3(vsx, 40, vsz), CF(vx, 20, vz), C.volume, "volume")
	m.PrimaryPart = vol
	tag(m, "HeistZone", { ZoneId = z.id, Tier = z.tier, State = "Open", NextStateAt = 0, UnlockDenLevel = z.unlock, DisplayName = z.name })
	local geo = F(m, "Geometry")
	B(geo, "FloorPad", vsx, 1, vsz, vx, -0.5, vz, z.floor, "solid") -- top at 0.5
	local doors = shell(geo, bx, bz, bsx, bsz, bh, z.wall, z.doors, 0.5)
	for i, pos in ipairs(doors) do
		local alongX = z.doors[i][1] == "N" or z.doors[i][1] == "S"
		local sh = P(geo, ("Shutter_%d"):format(i), alongX and V3(8, 10, 0.5) or V3(0.5, 10, 8), CF(pos), z.wall, "volume")
		sh:SetAttribute("DoorSide", z.doors[i][1]) -- placeholder for the shutter-door kit; scripted later
	end
	for _, p in ipairs(z.props) do
		local name, lx, lz, sx, sy, sz, kind, isCyl = table.unpack(p)
		if isCyl then
			CYL(geo, name, sx, sy, bx + lx, 0.5, bz + lz, z.prop, kind or "solid")
		else
			B(geo, name, sx, sy, sz, bx + lx, 0.5, bz + lz, z.prop, kind or "solid")
		end
	end
	local sz_ = (z.signSide == "S") and (bz + bsz / 2 + 0.3) or (bz - bsz / 2 - 0.3)
	label(B(geo, "ZoneSign", 30, 4, 0.4, bx, bh + 0.5, sz_, C.sign, "visual"), z.name,
		z.signSide == "S" and Enum.NormalId.Back or Enum.NormalId.Front)
	local spawnF = F(m, "SnackSpawns")
	for i, s in ipairs(z.spawns) do
		local sp = P(spawnF, ("SnackSpawn_%02d"):format(i), V3(2, 0.2, 2), CF(bx + s[1], s[3] + 0.1, bz + s[2]), C.spawnMk, "marker")
		tag(sp, "SnackSpawn", { ZoneId = z.id, Odds = z.odds, AllowGolden = (i % 3 == 0) })
	end
	local alarmF = F(m, "AlarmSlots")
	assert(#z.alarms == z.alarmsActive + 2, z.id .. ": AlarmSlot count must be alarms + 2 spares")
	for i, a in ipairs(z.alarms) do
		local al = P(alarmF, ("AlarmSlot_%02d"):format(i), V3(1.5, 0.4, 1.5), CF(bx + a[1], 0.7, bz + a[2]), C.alarm, "marker")
		tag(al, "AlarmSlot", { ZoneId = z.id, Active = false })
	end
	m:SetAttribute("AlarmCount", z.alarmsActive) -- design note for ZoneService (not in SPEC §8.1)
end

------------------------------------------------------------------------------------------------
-- 6. Lost & Found Pen (town square) + exits
------------------------------------------------------------------------------------------------
local pen = M(Inter, "LostFoundPen")
local penFloor = B(pen, "PenFloor", 28, 1, 28, 400, 0, -104, C.pen, "solid")
pen.PrimaryPart = penFloor
wallSeg(pen, "PenWallN", 386, -118, 414, -118, 15, 1, C.pen)
wallSeg(pen, "PenWallS", 386, -90, 414, -90, 15, 1, C.pen)
wallSeg(pen, "PenWallW", 386, -118, 386, -90, 15, 1, C.pen)
wallSeg(pen, "PenWallE", 414, -118, 414, -90, 15, 1, C.pen)
local penRoof = B(pen, "PenRoof", 28, 1, 28, 400, 15, -104, C.pen, "solid")
penRoof.Transparency = 0.6
P(pen, "PenInterior", V3(24, 12, 24), CF(400, 7, -104), C.volume, "volume") -- teleport target box
label(B(pen, "PenSign", 20, 4, 0.4, 400, 16, -89.6, C.sign, "visual"), "LOST & FOUND", Enum.NormalId.Back)
tag(pen, "LostFoundPen")
for i, e in ipairs({ { 336, -40 }, { 464, -40 }, { 400, -180 } }) do
	tag(P(pen, ("PenExit_%d"):format(i), V3(6, 0.4, 6), CF(e[1], 0.2, e[2]), C.penExit, "marker"), "PenExit", { ExitIndex = i })
	label(B(pen, ("PenExitSign_%d"):format(i), 4, 2, 0.3, e[1], 3, e[2] - 3.2, C.sign, "visual"), ("EXIT %d"):format(i), Enum.NormalId.Back)
end

------------------------------------------------------------------------------------------------
-- 7. Hide spots, patrol beacons, tutorial markers
------------------------------------------------------------------------------------------------
local hideF = F(Inter, "HideSpots")
for _, h in ipairs({
	{ "Bin", 125, -44 }, { "Bin", 270, -40 }, { "Bush", 160, -26 }, -- bakery (first bin = Bumble's trip bin)
	{ "Bush", 336, 40 }, { "Bush", 456, 120 }, { "Bin", 446, 60 }, -- candy
	{ "Bin", 530, -174 }, { "Bin", 670, -34 }, { "Bin", 670, -174 }, { "Bush", 530, -34 }, -- trucks
	{ "Bush", 572, 104 }, { "Bush", 628, 104 }, { "Bush", 600, 172 }, { "Bush", 208, 40 }, { "Bush", 160, 160 }, { "Bush", 470, -100 },
	{ "Bin", 184, -240 }, { "Bin", 376, 240 }, { "Bin", 576, -240 }, { "Bin", 624, 240 },
}) do
	local y = 0
	for _, z in ipairs(ZONES) do -- sit on a zone floor pad (top 0.5) when inside one
		local vx, vz, vsx, vsz = table.unpack(z.vol)
		if math.abs(h[2] - vx) <= vsx / 2 and math.abs(h[3] - vz) <= vsz / 2 then y = 0.5 end
	end
	hideSpot(hideF, h[1], h[2], h[3], y)
end

local beaconF = F(Inter, "PatrolBeacons")
for i, b in ipairs({ { 126, -222 }, { 318, -18 }, { 510, -18 }, { 718, -222 }, { 318, 222 }, { 510, 222 }, { 718, 18 }, { 126, 222 } }) do
	local post = B(beaconF, ("PatrolBeacon_%02d"):format(i), 1.5, 10, 1.5, b[1], 0, b[2], C.beacon, "visual")
	BALL(beaconF, ("PatrolBeaconTop_%02d"):format(i), 3, b[1], 11, b[2], C.beacon, "visual").Material = Enum.Material.Neon
	tag(post, "PatrolBeacon", { BeaconId = ("beacon_%02d"):format(i) })
end

local tutF = F(Inter, "TutorialMarkers")
for i, t in ipairs({ { 40, 0.1, 0 }, { 92, 0.25, -2 }, { 108, 0.25, -16 }, { 120, 0.25, -36 }, { 132, 0.25, -56 },
	{ 152, 0.6, -64 }, { 170, 0.6, -58 }, { 50, 0.1, -18 }, { 50, 0.1, 22 } }) do
	local mk = P(tutF, ("TutorialMarker_%02d"):format(i), V3(3, 0.2, 3), CF(t[1], t[2], t[3]), C.tutorial, "marker")
	tag(mk, "TutorialMarker", { Step = i })
end

------------------------------------------------------------------------------------------------
-- 8. Summary
------------------------------------------------------------------------------------------------
local EXPECT = {
	HollowSafeZone = 1, HollowGate = 1, SnackSwap = 1, RangerStation = 1, LostFoundPen = 1, PenExit = 3, BurrowRing = 1,
	DenPlot = 20, ShelfSlot = 400, TrapSlot = 160, CrumbJar = 20, RideDock = 20, HeistZone = 3, SnackSpawn = 42,
	AlarmSlot = 18, HideSpot = 20, PatrolBeacon = 8, TutorialMarker = 9,
}
local names = {}
for k in pairs(stats.tags) do table.insert(names, k) end
table.sort(names)
print(("[CSH Graybox] built: %d parts, %d models, %d property warnings, %d old Lighting effects replaced"):format(
	stats.parts, stats.models, stats.warnings, removedFx))
local mismatches = 0
for _, k in ipairs(names) do
	local ok = EXPECT[k] == nil or EXPECT[k] == stats.tags[k]
	if not ok then mismatches += 1 end
	print(("  tag %-15s %4d %s"):format(k, stats.tags[k], ok and "" or ("  << expected " .. tostring(EXPECT[k]))))
end
print(("[CSH Graybox] tag check: %s"):format(mismatches == 0 and "OK" or (mismatches .. " MISMATCH(ES)")))
if WS:FindFirstChild("Baseplate") then warn("[CSH Graybox] Workspace.Baseplate (template) still present: delete it.") end
for _, d in ipairs(WS:GetChildren()) do
	if d:IsA("SpawnLocation") then warn("[CSH Graybox] stray template SpawnLocation at Workspace root: delete it.") end
end
