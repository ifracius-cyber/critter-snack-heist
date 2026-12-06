--[[
GrayboxV2Markers.luau  (Critter Snack Heist, AllInOne gameplay place)  owner: world-builder  2026-12-05
ADD-ON to BuildGameplayGraybox.luau (v0.3). Adds the SPEC v0.4 / CONTRACTS v2 §4.2 markers the server reads.
Run in Studio Edit mode (command bar / MCP run-code) AFTER the v0.3 graybox exists. Idempotent:
  * destroys and rebuilds ONLY Workspace.Interactables.V2Markers;
  * re-applies tags/attributes on existing v0.3 instances (DenPlot attrs, SnackSwap -> +HollowMarket,
    UpgradeBoard -> +UpgradeBoard). Never deletes or moves v0.3 geometry.
Reads with docs/SPEC.md §1.1 / §3.3 / §3.6 / §3.7 / §8.1, docs/CONTRACTS.md §4.2, docs/world/BLUEPRINT.md §8.

How code consumes these (grep of Server/Services, 2026-12-05):
  * Volumes (PlazaSafeZone, NoCombatZone, TunnelLobby, BurrowTunnel) are point-in-box math (Util.contains), never
    raycast or Touched -> CanQuery false, CanTouch false. PickupService.groundAt raycasts WITHOUT RespectCanCollide,
    so every invisible volume MUST stay CanQuery false or dropped loot lands on its roof.
  * BurrowTunnel: entry = 5 Hz sample goes outside -> inside, only where Util.isCity (not in Hollow volumes).
  * TunnelLobby: toLobby() teleports to Util.tagged("TunnelLobby")[1] pivot + 3, so lobbies must NOT overlap a
    tunnel (a teleport into a tunnel counts as a cheat step). Lobbies are sealed rooms under each mouth (SPEC §1.1).
  * Point markers (TrolleyStop, RespawnPoint, RideGarage, TunnelArrival, TrolleyPad, carts, dock, HQ, market,
    gadget stations, DenDoor) are read by pivot distance -> Models carry a PrimaryPart.
  * Zone spawns must be BaseParts with ZoneId (PickupService.taggedIn); pickup spawns at part top + 1.
  * BuildVolume / DoorPath: BaseParts matched by PlotIndex; build floor = volume bottom; DenDoor pivot * (0,3,-5)
    is the den-door respawn, so the door's LookVector points at the ring road.
]]

local CS = game:GetService("CollectionService")
local WS = game:GetService("Workspace")

-- Options ---------------------------------------------------------------------------------------------------------
-- Off by default: RoleService swaps need Util.isCity, Ranger KO respawn uses the NEAREST RangerHQ and the Ring eject
-- uses tagged("RangerHQ")[1]; a Hollow-hub RangerHQ would respawn/eject Rangers into the hub. The town HQ (Plaza) is
-- the real one. Set true only if lead-scripter changes those lookups to City-only.
local RETAG_HOLLOW_RANGER_STATION = false
-- AllInOne: travel is tunnel -> den door / trolley -> TrolleyStop. Walking through the v0.3 gate would bypass banking.
local BLOCK_HOLLOW_GATE = true

local Inter = WS:FindFirstChild("Interactables")
assert(Inter, "[CSH V2] Workspace.Interactables missing: run tools/studio/BuildGameplayGraybox.luau first")
local HollowV3 = Inter:FindFirstChild("Hollow")

local RGB, V3, CF = Color3.fromRGB, Vector3.new, CFrame.new
local nParts = 0

local KIND = { -- same profiles as the v0.3 builder
	solid  = { CanCollide = true,  CanQuery = true,  CanTouch = false, CastShadow = true,  Transparency = 0 },
	decor  = { CanCollide = true,  CanQuery = false, CanTouch = false, CastShadow = true,  Transparency = 0 },
	visual = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 0 },
	marker = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 0.5 },
	volume = { CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 1 },
	blocker = { CanCollide = true, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 1 },
}
local C = {
	vol = RGB(255, 255, 255), tunnel = RGB(70, 50, 40), tunnelFrame = RGB(130, 96, 70), lobby = RGB(150, 120, 96),
	plaza = RGB(255, 230, 150), stop = RGB(255, 210, 60), respawn = RGB(120, 230, 160), cart = RGB(255, 170, 70),
	awning = RGB(240, 90, 120), spot = RGB(255, 200, 140), dock = RGB(110, 120, 140), crate = RGB(196, 150, 90),
	garage = RGB(90, 170, 240), hq = RGB(70, 120, 200), market = RGB(255, 180, 80), gadget = RGB(170, 120, 255),
	pad = RGB(255, 140, 60), padRanger = RGB(70, 120, 200), arrival = RGB(120, 255, 200), sign = RGB(40, 40, 60),
	Green = RGB(80, 200, 90), Purple = RGB(160, 90, 220), Gold = RGB(255, 200, 40), ing = RGB(250, 240, 200),
	gspawn = RGB(200, 140, 255), crateSp = RGB(196, 150, 90), pantry = RGB(170, 130, 90), light = RGB(255, 245, 190),
	post = RGB(60, 60, 70), practice = RGB(255, 200, 60), door = RGB(150, 100, 60), doorPath = RGB(255, 255, 255),
}
local DIR = { N = V3(0, 0, -1), S = V3(0, 0, 1), E = V3(1, 0, 0), W = V3(-1, 0, 0) }

local function tag(inst, name, attrs)
	CS:AddTag(inst, name)
	for k, v in pairs(attrs or {}) do inst:SetAttribute(k, v) end
	return inst
end
local function P(parent, name, size, cframe, color, kind)
	local p = Instance.new("Part")
	p.Name, p.Anchored, p.Size, p.CFrame, p.Color = name, true, size, cframe, color
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	for prop, v in pairs(KIND[kind or "solid"]) do p[prop] = v end
	p.Parent = parent
	nParts += 1
	return p
end
local function F(parent, name)
	local f = Instance.new("Folder")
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
-- Frame at ground point (x, y, z) looking along dir (local -Z = dir).
local function frame(x, y, z, dir) local o = V3(x, y, z); return CFrame.lookAt(o, o + dir) end
-- Sign board on a station frame: text on the Front face (local -Z, the customer side).
local function sign(parent, text, cf, w)
	label(P(parent, "Sign", V3(w or 10, 2.5, 0.4), cf, C.sign, "visual"), text, Enum.NormalId.Front)
end
-- Flat marker pad on a surface of height top.
local function pad(parent, name, x, top, z, sx, sz, color)
	return P(parent, name, V3(sx, 0.2, sz), CF(x, top + 0.1, z), color, "marker")
end

------------------------------------------------------------------------------------------------------------------
-- 0. Clean own folder only
------------------------------------------------------------------------------------------------------------------
do
	local old = Inter:FindFirstChild("V2Markers")
	while old do old:Destroy(); old = Inter:FindFirstChild("V2Markers") end
end
task.wait(0.1)
local Root = F(Inter, "V2Markers")
local CityF, HollowF, ZonesF, DensF = F(Root, "City"), F(Root, "Hollow"), F(Root, "ZoneMarkers"), F(Root, "Dens")

------------------------------------------------------------------------------------------------------------------
-- 1. Burrow Tunnels (City edge chokepoints) + sealed lobbies underneath
--    mouth trigger W x 10 x 6 (dir = walk-in direction); back plate blocks walking past; lobby room floor y -40.
------------------------------------------------------------------------------------------------------------------
local TUNNELS = {
	{ id = "tunnel_west",  title = "HOLLOW GATE", x = 87,  z = 0,    dir = DIR.W, w = 24, lobby = { 100, 0 } },
	{ id = "tunnel_north", title = "NORTH CULVERT", x = 704, z = -312, dir = DIR.N, w = 24, lobby = { 704, -296 } },
	{ id = "tunnel_south", title = "SOUTH DRAINPIPE", x = 704, z = 312, dir = DIR.S, w = 24, lobby = { 704, 296 } },
}
for _, t in ipairs(TUNNELS) do
	local m = M(CityF, "BurrowTunnel_" .. t.id)
	local f = frame(t.x, 0, t.z, t.dir)
	tag(P(m, "MouthTrigger", V3(t.w, 10, 6), f * CF(0, 5, 0), C.vol, "volume"), "BurrowTunnel", { TunnelId = t.id })
	P(m, "BackPlate", V3(t.w + 2, 14, 1), f * CF(0, 7, -3.5), C.tunnel, "solid")
	P(m, "MouthFloor", V3(t.w, 0.2, 6), f * CF(0, 0.3, 0), C.tunnel, "visual")
	for _, sx in ipairs({ -1, 1 }) do P(m, "Post", V3(2, 13, 2), f * CF(sx * (t.w / 2 + 1), 6.5, 0), C.tunnelFrame, "solid") end
	local lintel = P(m, "Lintel", V3(t.w + 4, 2, 2), f * CF(0, 13, 0), C.tunnelFrame, "visual")
	label(lintel, t.title .. " TUNNEL", Enum.NormalId.Back)
	-- Lobby: safe room 28 x 14 x 28 (inside 24 x 12 x 24), floor top y -40. Never overlaps the mouth.
	local lx, lz = t.lobby[1], t.lobby[2]
	local room = M(CityF, "TunnelLobby_" .. t.id)
	P(room, "Floor", V3(28, 1, 28), CF(lx, -40.5, lz), C.lobby, "solid")
	P(room, "Ceiling", V3(28, 1, 28), CF(lx, -26.5, lz), C.lobby, "solid")
	for _, w in ipairs({ { 0, -13.5, 28, 1 }, { 0, 13.5, 28, 1 }, { -13.5, 0, 1, 26 }, { 13.5, 0, 1, 26 } }) do
		P(room, "Wall", V3(w[3], 13, w[4]), CF(lx + w[1], -33.5, lz + w[2]), C.lobby, "solid")
	end
	local lamp = P(room, "Lamp", V3(2, 1, 2), CF(lx, -27.5, lz), C.light, "visual")
	lamp.Material = Enum.Material.Neon
	local pl = Instance.new("PointLight"); pl.Range, pl.Brightness, pl.Shadows = 24, 1.5, false; pl.Parent = lamp
	label(P(room, "LobbySign", V3(14, 3, 0.4), CF(lx, -33, lz - 12.8), C.sign, "visual"), "TUNNEL LOBBY", Enum.NormalId.Back)
	tag(P(room, "LobbyVolume", V3(24, 12, 24), CF(lx, -34, lz), C.vol, "volume"), "TunnelLobby", { TunnelId = t.id })
end
if BLOCK_HOLLOW_GATE then
	P(CityF, "HollowGateBlocker", V3(2, 18, 24), CF(80, 9, 0), C.vol, "blocker") -- v0.3 arch opening 24 w x 18 h
end

------------------------------------------------------------------------------------------------------------------
-- 2. Hollow Gate Plaza (town side of the gate): safe/no-combat volume 64 x 40 x 84 -> x 82..146, z -12..72.
--    Holds the West tunnel mouth, TrolleyStop (spawn-in), Ranger HQ, Snack Swap cart and a RespawnPoint (SPEC §1.1).
------------------------------------------------------------------------------------------------------------------
local PLAZA_CF, PLAZA_SIZE = CF(114, 20, 30), V3(64, 40, 84)
tag(P(CityF, "PlazaSafeZone", PLAZA_SIZE, PLAZA_CF, C.vol, "volume"), "PlazaSafeZone")
tag(P(CityF, "NoCombatZone_Plaza", PLAZA_SIZE + V3(0, 4, 0), PLAZA_CF * CF(0, 2, 0), C.vol, "volume"), "NoCombatZone")
pad(CityF, "PlazaPaving", 114, 0.15, 44, 40, 40, C.plaza).Transparency = 0.7

local hq = M(CityF, "RangerHQ_Plaza", "Atomic")
local hqf = frame(131, 0, 58, DIR.W) -- desk faces the Hedge Row road; RoleService ejects to pivot * (0,3,-6)
local desk = P(hq, "Desk", V3(10, 4, 4), hqf * CF(0, 2, 0), C.hq, "solid")
hq.PrimaryPart = desk
P(hq, "Kiosk", V3(16, 14, 12), hqf * CF(0, 7, 8), C.hq, "solid")
P(hq, "Roof", V3(18, 1, 16), hqf * CF(0, 14.5, 6), C.sign, "visual")
sign(hq, "RANGER HQ", hqf * CF(0, 11, 1.8), 12)
tag(hq, "RangerHQ", { QueueLength = 0 })

-- Trolley stops: random arrival point (TravelService); one in the Plaza (SPEC §1.1).
for _, s in ipairs({ { "stop_plaza", 112, 44 }, { "stop_southln", 600, 208 } }) do
	local p = pad(CityF, "TrolleyStop_" .. s[1], s[2], 0.25, s[3], 12, 8, C.stop)
	tag(p, "TrolleyStop", { StopId = s[1] })
	P(CityF, "TrolleyStopPole", V3(0.6, 9, 0.6), CF(s[2] + 7, 4.5, s[3]), C.post, "decor")
	label(P(CityF, "TrolleyStopSign", V3(5, 2, 0.3), CF(s[2] + 7, 9, s[3]), C.sign, "visual"), "TROLLEY", Enum.NormalId.Front)
end

-- Respawn points (PointId): KO respawn = nearest to the KO spot; also Back-to-town and pending-carry rejoin.
-- Each gets a 15-stud no-combat bubble (Util.inNoCombat), so all sit >= 20 studs from zone volumes.
local RESPAWNS = { { 112, -180 }, { 304, -260 }, { 496, -260 }, { 704, -150 }, { 704, 160 }, { 496, 260 }, { 304, 260 },
	{ 112, 250 }, { 100, 64 } }
for i, r in ipairs(RESPAWNS) do
	tag(pad(CityF, ("RespawnPoint_%02d"):format(i), r[1], 0.2, r[2], 6, 6, C.respawn), "RespawnPoint", { PointId = ("rp_%02d"):format(i) })
end

-- Snack Swap carts (Model, CartId) on CartSpots (Part, SpotId). Spot = {id, x, z, facing}; carts sit on spots 1/3/5.
local SPOTS = { { "spot_plaza", 138, 28, "W" }, { "spot_bakery", 240, -22, "S" }, { "spot_candy_1", 410, 36, "N" },
	{ "spot_candy_2", 332, 120, "W" }, { "spot_trucks_1", 516, -100, "W" }, { "spot_trucks_2", 684, -60, "E" } }
local CARTS = { cart_plaza = "spot_plaza", cart_candy = "spot_candy_1", cart_trucks = "spot_trucks_1" }
local cartF = F(CityF, "SnackSwapCarts")
for _, s in ipairs(SPOTS) do
	local f = frame(s[2], 0, s[3], DIR[s[4]])
	tag(P(cartF, "CartSpot_" .. s[1], V3(10, 0.2, 6), f * CF(0, 0.2, 0), C.spot, "marker"), "CartSpot", { SpotId = s[1] })
	for cartId, spotId in pairs(CARTS) do
		if spotId == s[1] then
			local m = M(cartF, "SnackSwapCart_" .. cartId, "Atomic")
			local body = P(m, "Body", V3(8, 4, 4), f * CF(0, 2.4, 0), C.cart, "solid")
			m.PrimaryPart = body
			P(m, "Awning", V3(9, 0.6, 6), f * CF(0, 7.5, -0.5), C.awning, "visual")
			for _, sx in ipairs({ -1, 1 }) do P(m, "Pole", V3(0.4, 3.2, 0.4), f * CF(sx * 4, 5.8, 1.6), C.post, "visual") end
			sign(m, "SNACK SWAP", f * CF(0, 5.6, -2.3), 7)
			tag(m, "SnackSwapCart", { CartId = cartId, SpotId = spotId })
		end
	end
end

-- Crate Dock: east edge, away from the gate (SPEC §3.7). Platform x 721..733, z 84..108.
do
	local m = M(CityF, "CrateDock", "Atomic")
	local f = frame(727, 0, 96, DIR.W)
	local deck = P(m, "Deck", V3(24, 1, 12), f * CF(0, 0.5, 0), C.dock, "solid")
	m.PrimaryPart = deck
	P(m, "CranePost", V3(1.5, 16, 1.5), f * CF(10, 8, 4), C.post, "solid")
	P(m, "CraneArm", V3(1, 1, 10), f * CF(10, 16, 0), C.post, "visual")
	for i, c in ipairs({ { -8, 4 }, { -4, 4 }, { -8, 4, 4 } }) do
		P(m, "CrateStack_" .. i, V3(4, 4, 4), f * CF(c[1], 3 + (c[3] or 0), c[2]), C.crate, "solid")
	end
	sign(m, "CRATE DOCK", f * CF(0, 6, 5.6), 12)
	tag(m, "CrateDock")
end

-- Ride garages (Part, GarageId): rides spawn within 15 studs; never inside the Plaza or a zone (auto-park areas).
for _, g in ipairs({ { "garage_west", 164, 28 }, { "garage_east", 440, 168 } }) do
	tag(pad(CityF, "RideGarage_" .. g[1], g[2], 0.15, g[3], 12, 16, C.garage), "RideGarage", { GarageId = g[1] })
	P(CityF, "RideGarageRoof", V3(14, 0.6, 18), CF(g[2], 10, g[3]), C.garage, "visual")
	for _, c in ipairs({ { -6.5, -8.5 }, { 6.5, -8.5 }, { -6.5, 8.5 }, { 6.5, 8.5 } }) do
		P(CityF, "RideGaragePost", V3(0.6, 10, 0.6), CF(g[2] + c[1], 5, g[3] + c[2]), C.post, "decor")
	end
end

------------------------------------------------------------------------------------------------------------------
-- 3. Zone markers (City). Positions are local to the v0.3 building/lot centre; floor pads top at Y 0.5.
--    pantry = {PantryId, KeyColor, TapsNeeded, lx, lz, facing (into the room)}; light = {lx, lz, y, facing|"C", post?}
------------------------------------------------------------------------------------------------------------------
local ZM = {
	{ id = "zone_bakery", c = { 184, -64 }, tier = 1, ingOdds = "C80,R18,E2", gadOdds = "C80,R20,E0,L0",
		keys = { { "Green", 30, -20 } }, crates = { { 80, -24 } }, gadgets = { { 30, 10 } },
		ingredients = { { -30, 2 }, { 12, -12 }, { -14, -12 }, { 60, 20 } },
		pantries = { { "pantry_bakery_1", "Green", 3, 20, -20.5, "S" } },
		lights = { { 0, 25, 8, "N" } }, practice = { -26, 6 } },
	{ id = "zone_candy", c = { 392, 96 }, tier = 2, ingOdds = "C60,R30,E10", gadOdds = "C55,R35,E10,L0",
		keys = { { "Green", -34, 10 }, { "Purple", 26, -2 } }, crates = { { 70, 0 } }, gadgets = { { -20, 26 } },
		ingredients = { { -18, 0 }, { 16, 4 }, { -4, -20 }, { 64, -30 } },
		pantries = { { "pantry_candy_1", "Green", 3, 6, -24.5, "S" }, { "pantry_candy_2", "Purple", 4, 31.5, -22, "W" } }, -- lx 33 -> 31.5: closet clipped the Blender Candy Co east wall
		lights = { { 0, -29, 8, "S" }, { 0, 29, 8, "N" } } },
	{ id = "zone_trucks", c = { 600, -104 }, tier = 3, ingOdds = "C45,R35,E20", gadOdds = "C35,R40,E20,L5",
		keys = { { "Purple", -64, 40 }, { "Gold", 64, -40 } }, crates = { { -66, -30 }, { 66, 30 } }, gadgets = { { 0, 30 } },
		ingredients = { { -20, 40 }, { 20, -40 }, { 44, 64 }, { -44, -66 } },
		pantries = { { "pantry_trucks_1", "Purple", 4, 30, -73, "S" }, { "pantry_trucks_2", "Gold", 5, -30, 73, "N" } },
		lights = { { 0, -40, 10, "C", true }, { -60, 60, 10, "C", true }, { 60, -60, 10, "C", true } } },
}
local FLOOR = 0.5
for _, z in ipairs(ZM) do
	local zf = F(ZonesF, z.id)
	local cx, cz = z.c[1], z.c[2]
	local function sp(name, l, color, tagName, attrs)
		local p = pad(zf, name, cx + l[2], FLOOR, cz + l[3], 2, 2, color)
		attrs.ZoneId = z.id
		return tag(p, tagName, attrs)
	end
	for i, k in ipairs(z.keys) do sp("KeySpawn_" .. i, k, C[k[1]], "KeySpawn", { KeyColor = k[1] }) end
	for i, c in ipairs(z.crates) do sp("CrateSpawn_" .. i, { 0, c[1], c[2] }, C.crateSp, "CrateSpawn", { CrateTier = z.tier }) end
	for i, g in ipairs(z.ingredients) do sp("IngredientSpawn_" .. i, { 0, g[1], g[2] }, C.ing, "IngredientSpawn", { Odds = z.ingOdds }) end
	for i, g in ipairs(z.gadgets) do sp("GadgetSpawn_" .. i, { 0, g[1], g[2] }, C.gspawn, "GadgetSpawn", { RarityOdds = z.gadOdds }) end
	for _, pd in ipairs(z.pantries) do
		local m = M(zf, "PantryDoor_" .. pd[1], "Atomic")
		local f = frame(cx + pd[4], FLOOR, cz + pd[5], DIR[pd[6]])
		P(m, "Closet", V3(10, 10, 5), f * CF(0, 5, 2.5), C.pantry, "solid")
		local door = P(m, "Door", V3(6, 8, 0.4), f * CF(0, 4, -0.25), C[pd[2]], "decor")
		m.PrimaryPart = door
		local a = Instance.new("Attachment"); a.Name = "LootPoint"; a.CFrame = CF(0, -3.5, -3); a.Parent = door
		tag(m, "PantryDoor", { ZoneId = z.id, PantryId = pd[1], KeyColor = pd[2], OpenUntil = 0, TapsNeeded = pd[3] })
	end
	for i, l in ipairs(z.lights) do
		local pos = V3(cx + l[1], FLOOR + l[3], cz + l[2])
		local look = l[4] == "C" and (V3(cx, pos.Y, cz) - pos).Unit or DIR[l[4]]
		if l[5] then P(zf, "NightLightPost_" .. i, V3(0.8, l[3], 0.8), CF(pos.X, FLOOR + l[3] / 2, pos.Z), C.post, "decor") end
		local head = P(zf, "NightLight_" .. i, V3(1.6, 1.6, 1.6), CFrame.lookAt(pos, pos + look), C.light, "visual")
		head.Material = Enum.Material.Neon
		local s = Instance.new("SpotLight")
		s.Face, s.Angle, s.Range, s.Brightness, s.Shadows = Enum.NormalId.Front, 30, 25, 2, false
		s.Parent = head
		tag(head, "NightLight", { ZoneId = z.id, Active = true, SweepDeg = 90, Period = 4, Range = 25 })
	end
	if z.practice then -- tutorial practice Squeak Pad (SPEC §3.1; can't fail, no server reader yet)
		tag(pad(zf, "PracticePad", cx + z.practice[1], FLOOR, cz + z.practice[2], 4, 4, C.practice), "PracticePad", { ZoneId = z.id })
	end
end

------------------------------------------------------------------------------------------------------------------
-- 4. Hollow hub (inside HollowSafeZone x/z -80..80): arrival, trolley pads, gadget stations, retags.
------------------------------------------------------------------------------------------------------------------
tag(pad(HollowF, "TunnelArrival", 48, 0, 0, 8, 8, C.arrival), "TunnelArrival")
for _, tp in ipairs({ { "pad_town", "Critter", 32, -50, C.pad, "TOWN TROLLEY" }, { "pad_ranger", "Ranger", -30, -10, C.padRanger, "RANGER TROLLEY" } }) do
	tag(pad(HollowF, "TrolleyPad_" .. tp[1], tp[3], 0, tp[4], 10, 10, tp[5]), "TrolleyPad", { PadId = tp[1], Mode = tp[2] })
	P(HollowF, "TrolleyPadPole", V3(0.6, 9, 0.6), CF(tp[3], 4.5, tp[4] - 6), C.post, "decor")
	label(P(HollowF, "TrolleyPadSign", V3(8, 2, 0.3), CF(tp[3], 9, tp[4] - 6), C.sign, "visual"), tp[6], Enum.NormalId.Back)
end
do -- Gadget Burrow (buy / sell / trade up) and Gadget Bench (craft)
	local gb = M(HollowF, "GadgetBurrow", "Atomic")
	local gf = frame(-56, 0, -40, DIR.E)
	local counter = P(gb, "Counter", V3(12, 4, 4), gf * CF(0, 2, 0), C.gadget, "solid")
	gb.PrimaryPart = counter
	P(gb, "Mound", V3(16, 9, 8), gf * CF(0, 4.5, 6), C.tunnelFrame, "solid")
	sign(gb, "GADGET BURROW", gf * CF(0, 7, 1.8), 12)
	tag(gb, "GadgetBurrow")
	local bench = M(HollowF, "GadgetBench", "Atomic")
	local bf = frame(-30, 0, -40, DIR.S)
	local top = P(bench, "Bench", V3(8, 3.5, 4), bf * CF(0, 1.75, 0), C.gadget, "solid")
	bench.PrimaryPart = top
	sign(bench, "GADGET BENCH", bf * CF(0, 5, 2.2), 8)
	tag(bench, "GadgetBench")
end
local function retag(name, tagName, fallback)
	local inst = HollowV3 and HollowV3:FindFirstChild(name)
	if inst then tag(inst, tagName); return "retagged v0.3 " .. name end
	fallback(); return "fallback marker (v0.3 " .. name .. " missing)"
end
local marketNote = retag("SnackSwap", "HollowMarket", function()
	local m = M(HollowF, "HollowMarket", "Atomic")
	m.PrimaryPart = P(m, "Counter", V3(16, 4, 4), CF(56, 2, -24), C.market, "solid")
	tag(m, "HollowMarket")
end)
local boardNote = retag("UpgradeBoard", "UpgradeBoard", function()
	local m = M(HollowF, "UpgradeBoard", "Atomic")
	m.PrimaryPart = P(m, "Board", V3(14, 8, 1), CF(56, 10, 30), C.gadget, "solid")
	tag(m, "UpgradeBoard")
end)
local station = HollowV3 and HollowV3:FindFirstChild("RangerStation")
if station then
	if RETAG_HOLLOW_RANGER_STATION then tag(station, "RangerHQ", { QueueLength = 0 }) else CS:RemoveTag(station, "RangerHQ") end
end

------------------------------------------------------------------------------------------------------------------
-- 5. Den plots: v2 attributes + BuildVolume / DoorPath / DenDoor sized from each PlotBase (local -Z = ring road).
--    BuildVolume (W-4) x 16 x (D-10): z -D/2+2 .. D/2-8 (stops at the burrow entrance), floor = plot top.
--    DoorPath 6 wide x 8 tall along the same span. DenDoor at the open front edge, LookVector -> road.
------------------------------------------------------------------------------------------------------------------
local nDens = 0
for _, plot in ipairs(CS:GetTagged("DenPlot")) do
	local idx = plot:GetAttribute("PlotIndex")
	local base = plot:IsA("Model") and (plot.PrimaryPart or plot:FindFirstChild("PlotBase"))
	if type(idx) ~= "number" or not (base and base:IsA("BasePart")) then
		warn("[CSH V2] DenPlot without PlotIndex/PlotBase skipped: " .. plot:GetFullName())
		continue
	end
	nDens += 1
	plot:SetAttribute("District", math.ceil(idx / 5))
	for k, v in pairs({ DenState = "Empty", RaidCooldownUntil = 0, RaidsThisHour = 0, RaidInProgress = false }) do
		plot:SetAttribute(k, v)
	end
	local W, D = base.Size.X, base.Size.Z
	local top = base.CFrame * CF(0, base.Size.Y / 2, 0) -- plot frame at the walking surface
	local df = F(DensF, ("Den_%02d"):format(idx))
	local spanZ, midZ = D - 10, (-D / 2 + 2 + D / 2 - 8) / 2
	tag(P(df, "BuildVolume", V3(W - 4, 16, spanZ), top * CF(0, 8, midZ), C.vol, "volume"), "BuildVolume", { PlotIndex = idx })
	tag(P(df, "DoorPath", V3(6, 8, spanZ), top * CF(0, 4, midZ), C.doorPath, "volume"), "DoorPath", { PlotIndex = idx })
	local door = M(df, "DenDoor", "Atomic")
	local dcf = top * CF(0, 0, -D / 2 + 0.5)
	local panel = P(door, "Panel", V3(8, 8, 0.4), dcf * CF(0, 4, 0), C.door, "visual") -- no collision: no open/close code yet
	panel.Transparency = 0.3
	door.PrimaryPart = panel
	for _, sx in ipairs({ -1, 1 }) do P(door, "Post", V3(1, 9, 1), dcf * CF(sx * 4.5, 4.5, 0), C.tunnelFrame, "decor") end
	P(door, "Lintel", V3(10, 1, 1), dcf * CF(0, 9.5, 0), C.tunnelFrame, "visual")
	tag(door, "DenDoor", { PlotIndex = idx, PicksNeeded = 1, CharmGreen = false, CharmPurple = false, CharmGold = false,
		OpenUntil = 0, OpenForCrewId = "" })
	-- LoosePile marker (raid target "Crumb Sack from Loose Crumbs", SPEC §5.2; DenService sets SizeTier). 2026-12-06.
	local pile = P(df, "LoosePile", V3(3, 1.5, 3), top * CF(W / 2 - 5, 0.75, -D / 2 + 7), C.door, "visual")
	tag(pile, "LoosePile", { PlotIndex = idx, SizeTier = 0 })
	if nDens % 5 == 0 then task.wait(0.05) end
end

------------------------------------------------------------------------------------------------------------------
-- 5b. Playtest fixes (2026-12-06):
--   * v2 creates ShelfSlot/TrapSlot at runtime (children of placed shelves); the v0.3 fixed slot parts on DenPlots
--     would be picked up by raid/den code, so their tags are removed (parts kept as decor; reversible).
--   * New players spawn in the Hollow Gate Plaza as Civilians (SPEC §3.1): move SpawnLocations into PlazaSafeZone.
------------------------------------------------------------------------------------------------------------------
local untagged = 0
for _, plot in CS:GetTagged("DenPlot") do
	for _, d in plot:GetDescendants() do
		for _, t in { "ShelfSlot", "TrapSlot" } do
			if CS:HasTag(d, t) then
				CS:RemoveTag(d, t)
				d:SetAttribute("LegacyV03Tag", t)
				untagged += 1
			end
		end
	end
end
local plaza = CS:GetTagged("PlazaSafeZone")[1]
if plaza and plaza:IsA("BasePart") then
	local i = 0
	for _, s in WS:GetDescendants() do
		if s:IsA("SpawnLocation") then
			i += 1
			local x = plaza.Position.X + ((i - 1) % 3 - 1) * 8
			local z = plaza.Position.Z + (math.floor((i - 1) / 3) - 0.5) * 8
			local hit = WS:Raycast(Vector3.new(x, plaza.Position.Y + 40, z), Vector3.new(0, -120, 0))
			s.CFrame = CFrame.new(x, (if hit then hit.Position.Y else 0) + s.Size.Y / 2, z)
		end
	end
end
print(("[CSH V2] untagged %d v0.3 den slot parts; spawns moved to the Plaza"):format(untagged))

------------------------------------------------------------------------------------------------------------------
-- 6. Tag-count table (live CollectionService counts, so retags and v0.3 tags are included)
------------------------------------------------------------------------------------------------------------------
local EXPECT = {
	{ "BurrowTunnel", 3 }, { "TunnelLobby", 3 }, { "PlazaSafeZone", 1 }, { "NoCombatZone", 1 }, { "TrolleyStop", 2 },
	{ "RespawnPoint", #RESPAWNS }, { "SnackSwapCart", 3 }, { "CartSpot", #SPOTS }, { "CrateDock", 1 }, { "RideGarage", 2 },
	{ "RangerHQ", RETAG_HOLLOW_RANGER_STATION and 2 or 1 }, { "KeySpawn", 5 }, { "CrateSpawn", 4 }, { "IngredientSpawn", 12 },
	{ "GadgetSpawn", 3 }, { "PantryDoor", 5 }, { "NightLight", 6 }, { "PracticePad", 1 },
	{ "TunnelArrival", 1 }, { "TrolleyPad", 2 }, { "HollowMarket", 1 }, { "GadgetBurrow", 1 }, { "GadgetBench", 1 },
	{ "UpgradeBoard", 1 }, { "DenPlot", 20 }, { "BuildVolume", 20 }, { "DoorPath", 20 }, { "DenDoor", 20 }, { "LoosePile", 20 }, { "RideDock", 20 },
	{ "HeistZone", 3 }, { "SnackSpawn", 42 }, { "AlarmSlot", 18 }, { "HideSpot", 20 }, { "LostFoundPen", 1 }, { "PenExit", 3 },
	{ "PatrolBeacon", 8 }, { "TutorialMarker", 9 }, { "HollowSafeZone", 1 }, { "BurrowRing", 1 },
}
print(("[CSH V2] V2Markers built: %d parts, %d dens. HollowMarket: %s. UpgradeBoard: %s. Gate blocked: %s. Hollow RangerStation as RangerHQ: %s"):format(
	nParts, nDens, marketNote, boardNote, tostring(BLOCK_HOLLOW_GATE), tostring(RETAG_HOLLOW_RANGER_STATION)))
print("  TAG               COUNT  EXPECT")
local bad = 0
for _, e in ipairs(EXPECT) do
	local n = #CS:GetTagged(e[1])
	if n ~= e[2] then bad += 1 end
	print(("  %-17s %5d  %5d%s"):format(e[1], n, e[2], n == e[2] and "" or "  << MISMATCH"))
end
print(("[CSH V2] tag check: %s"):format(bad == 0 and "OK" or (bad .. " MISMATCH(ES)")))
