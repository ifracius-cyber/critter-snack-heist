--!nocheck
-- BuildIntroAlleyCity (owner 2026-12-20: "add buildings surrounding the pizza place outside and add ambient lighting
-- + spotlights to add a nice visual affect. Add snow falling down too.")
-- Builds ReplicatedStorage.Intro.Sets.Alley.City from Studio parts (owner art rule: buildings are parts; cartoony,
-- basic materials): apartment block with a fire escape, corner shop, a tall block closing the lane, a far skyline,
-- the pizza place's roof parapet and neon blade sign, two lane street lamps and a wall floodlight (SpotLights),
-- snow caps on ledges, roofs, sills and drifts along the walls. Set-local coords: ground y=0, pizza back wall face
-- z=-6 (x -30..5), pizza side wall Wall2 face x=5 (z -58..-6), lane x 5..20. The shot-2 camera looks down -Z from
-- about (7, 4, 13). Re-run safe: the old City model is destroyed and rebuilt.
local SetA = game.ReplicatedStorage.Intro.Sets.Alley
local old = SetA:FindFirstChild("City")
if old then old:Destroy() end
local City = Instance.new("Model")
City.Name = "City"

local RGB = Color3.fromRGB
local rng = Random.new(2026)
local SNOW = RGB(246, 250, 255)
local METAL = RGB(46, 46, 58)
local WARMLIT = RGB(255, 206, 128)
local DARKGLASS = RGB(44, 52, 86)
local count = 0

local function part(parent, name, size, cf, color, mat, shape)
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = mat or Enum.Material.SmoothPlastic
	if shape then p.Shape = shape end
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = size.Magnitude > 3
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Parent = parent
	count += 1
	return p
end
local function box(parent, name, x0, y0, z0, x1, y1, z1, color, mat)
	return part(parent, name, Vector3.new(x1 - x0, y1 - y0, z1 - z0), CFrame.new((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), color, mat)
end
-- a flat thing on a wall face: centre on the face, u = along the face, n = outward normal
local function onFace(parent, name, centre, u, n, w, h, t, color, mat)
	return part(parent, name, Vector3.new(w, h, t), CFrame.fromMatrix(centre + n * (t / 2), u, Vector3.yAxis), color, mat)
end

-- windows: a grid on a face; origin = bottom-left corner of the grid on the face
local function windows(parent, origin, u, n, cols, rows, du, dy, w, h, litChance)
	for r = 0, rows - 1 do
		for c = 0, cols - 1 do
			local centre = origin + u * (c * du + w / 2) + Vector3.new(0, r * dy + h / 2, 0)
			onFace(parent, "WinFrame", centre, u, n, w + 0.5, h + 0.5, 0.2, RGB(248, 240, 226))
			local lit = rng:NextNumber() < litChance
			local g = onFace(parent, lit and "WinLit" or "Win", centre + n * 0.2, u, n, w, h, 0.1, lit and WARMLIT or DARKGLASS, lit and Enum.Material.Neon or Enum.Material.SmoothPlastic)
			-- lit windows stay fully opaque Neon so they glow
			local sill = centre - Vector3.new(0, h / 2 + 0.35, 0)
			onFace(parent, "Sill", sill, u, n, w + 0.9, 0.3, 0.6, RGB(232, 222, 206))
			onFace(parent, "SnowSill", sill + Vector3.new(0, 0.26, 0), u, n, w + 0.8, 0.22, 0.55, SNOW)
		end
	end
end

local function roof(parent, x0, z0, x1, z1, top, color)
	box(parent, "Roof", x0, top - 0.2, z0, x1, top, z1, color)
	box(parent, "RoofSnow", x0 + 0.3, top, z0 + 0.3, x1 - 0.3, top + 0.5, z1 - 0.3, SNOW)
	for _, e in { { x0, z0, x1, z0 + 0.8 }, { x0, z1 - 0.8, x1, z1 }, { x0, z0, x0 + 0.8, z1 }, { x1 - 0.8, z0, x1, z1 } } do
		box(parent, "Parapet", e[1], top, e[2], e[3], top + 1.4, e[4], color)
		box(parent, "ParapetSnow", e[1], top + 1.4, e[2], e[3], top + 1.75, e[4], SNOW)
	end
	box(parent, "Cornice", x0 - 0.4, top - 1.0, z0 - 0.4, x1 + 0.4, top - 0.4, z1 + 0.4, RGB(240, 232, 218))
end

-- SpotLight on an attachment; Face Front shines along the attachment's look vector
local function spotlight(parent, name, cf, color, bright, range, angle)
	local a = Instance.new("Attachment")
	a.Name = name .. "Att"
	a.Parent = parent
	a.WorldCFrame = cf
	local s = Instance.new("SpotLight")
	s.Name = "FixtureSpot"
	s.Face = Enum.NormalId.Front
	s.Color, s.Brightness, s.Range, s.Angle, s.Shadows = color, bright, range, angle, true
	s.Parent = a
	return s
end

-- 1. Apartment block across the lane (brick); face x=20 looks into the lane ------------------------------
local B1 = Instance.new("Model"); B1.Name = "Apartments"; B1.Parent = City
box(B1, "Body", 20, 0, -38, 44, 30, -8, RGB(178, 86, 70), Enum.Material.Brick)
box(B1, "BaseBand", 19.8, 0, -38, 20, 3, -8, RGB(96, 70, 66))
roof(B1, 20, -38, 44, -8, 30, RGB(150, 72, 60))
windows(B1, Vector3.new(20, 5, -11.5), Vector3.new(0, 0, -1), Vector3.new(-1, 0, 0), 5, 4, 5.4, 6.4, 2.8, 3.8, 0.45)
local FE = Instance.new("Model"); FE.Name = "FireEscape"; FE.Parent = B1
for i, y in { 9.6, 16, 22.4 } do
	box(FE, "Landing", 16.8, y - 0.25, -30.5, 20, y, -19.5, METAL)
	box(FE, "LandingSnow", 16.9, y, -30.4, 19.95, y + 0.25, -19.6, SNOW)
	box(FE, "RailTop", 16.8, y + 3, -30.5, 17.0, y + 3.2, -19.5, METAL)
	for z = -30.4, -19.6, 1.35 do box(FE, "Baluster", 16.82, y, z - 0.07, 16.98, y + 3, z + 0.07, METAL) end
	for _, z in { -30.5, -19.5 } do box(FE, "RailEnd", 16.8, y + 3, z - 0.1, 20, y + 3.2, z + 0.1, METAL) end
	if i < 3 then
		local len = math.sqrt(6.4 ^ 2 + 9 ^ 2)
		local tilt = math.atan2(6.4, 9) * (i == 1 and 1 or -1)
		part(FE, "Stair", Vector3.new(1.6, 0.25, len), CFrame.new(18.6, y + 3.2, -25) * CFrame.Angles(tilt, 0, 0), METAL)
	end
end
box(FE, "Ladder", 18.2, 3.5, -20.2, 18.4, 9.6, -19.9, METAL)
do -- floodlight on the apartment wall, aimed at the dumpster and the pizza back door
	local head = part(B1, "FloodHead", Vector3.new(1.2, 0.8, 1.0), CFrame.lookAt(Vector3.new(19.3, 11, -9.5), Vector3.new(6, 0, -3)), METAL)
	local lens = part(B1, "FloodLens", Vector3.new(0.9, 0.55, 0.1), head.CFrame * CFrame.new(0, 0, -0.52), RGB(255, 236, 190), Enum.Material.Neon)
	spotlight(lens, "Flood", head.CFrame, RGB(255, 226, 176), 5, 34, 55)
end

-- 2. Corner shop (cream stucco) with an awning and a lit shop window ----------------------------------------
local B2 = Instance.new("Model"); B2.Name = "CornerShop"; B2.Parent = City
box(B2, "Body", 20, 0, -8, 40, 17, 12, RGB(244, 226, 190))
roof(B2, 20, -8, 40, 12, 17, RGB(226, 206, 168))
box(B2, "ShopWindow", 19.85, 1.2, -5, 20, 6.2, 3, WARMLIT, Enum.Material.Neon)
box(B2, "ShopFrame", 19.7, 6.2, -5.3, 20, 6.6, 3.3, RGB(60, 120, 110))
for i = 0, 7 do
	part(B2, "Awning", Vector3.new(2.6, 0.2, 1.05), CFrame.new(18.9, 7.4, -4.7 + i * 1.05) * CFrame.Angles(0, 0, math.rad(-22)), i % 2 == 0 and RGB(70, 170, 150) or RGB(250, 250, 244))
end
part(B2, "AwningSnow", Vector3.new(2.5, 0.25, 8.3), CFrame.new(18.95, 7.62, -1.0) * CFrame.Angles(0, 0, math.rad(-22)), SNOW)
windows(B2, Vector3.new(20, 9.5, 10), Vector3.new(0, 0, -1), Vector3.new(-1, 0, 0), 3, 1, 6, 6, 3, 3.6, 0.6)

-- 3. Tall block closing the end of the lane (teal), behind the low Far building ------------------------------
local B3 = Instance.new("Model"); B3.Name = "LaneEnd"; B3.Parent = City
box(B3, "Body", -4, 0, -76, 52, 38, -60.5, RGB(92, 156, 170))
roof(B3, -4, -76, 52, -60.5, 38, RGB(74, 130, 146))
windows(B3, Vector3.new(-1, 14, -60.5), Vector3.new(1, 0, 0), Vector3.new(0, 0, 1), 9, 3, 6, 7.4, 3, 4.2, 0.4)
do -- water tower on the roof
	local wx, wz, top = 34, -70, 39.75
	for _, o in { { -2, -2 }, { 2, -2 }, { -2, 2 }, { 2, 2 } } do box(B3, "TowerLeg", wx + o[1] - 0.2, top, wz + o[2] - 0.2, wx + o[1] + 0.2, top + 5, wz + o[2] + 0.2, METAL) end
	part(B3, "Tank", Vector3.new(6, 6.4, 6.4), CFrame.new(wx, top + 8, wz) * CFrame.Angles(0, 0, math.rad(90)), RGB(150, 98, 66), Enum.Material.WoodPlanks, Enum.PartType.Cylinder)
	part(B3, "TankLid", Vector3.new(1.4, 7, 7), CFrame.new(wx, top + 11.6, wz) * CFrame.Angles(0, 0, math.rad(90)), METAL, nil, Enum.PartType.Cylinder)
	part(B3, "TankSnow", Vector3.new(0.6, 6.8, 6.8), CFrame.new(wx, top + 12.55, wz) * CFrame.Angles(0, 0, math.rad(90)), SNOW, nil, Enum.PartType.Cylinder)
end

-- 4. The pizza place: roof parapet with snow and a neon blade sign on the lane side ------------------------
local PZ = Instance.new("Model"); PZ.Name = "PizzaPlace"; PZ.Parent = City
local PRED = RGB(196, 58, 52)
box(PZ, "Parapet", -30, 22, -7, 5, 23.4, -6, PRED)
box(PZ, "ParapetSnow", -30, 23.4, -7, 5, 23.8, -6, SNOW)
box(PZ, "SideParapet", 4, 22, -58, 5, 23.4, -7, PRED)
box(PZ, "SideParapetSnow", 4, 23.4, -58, 5, 23.8, -7, SNOW)
do
	local sign = box(PZ, "BladeSign", 5.6, 12, -14.2, 9.6, 20, -13.8, RGB(214, 46, 46))
	box(PZ, "SignArmTop", 5, 19.4, -14.1, 5.6, 19.8, -13.9, METAL)
	box(PZ, "SignArmLow", 5, 12.4, -14.1, 5.6, 12.8, -13.9, METAL)
	for _, e in { { 5.5, 11.9, 9.7, 12.2 }, { 5.5, 19.8, 9.7, 20.1 }, { 5.5, 11.9, 5.7, 20.1 }, { 9.5, 11.9, 9.7, 20.1 } } do
		box(PZ, "SignNeon", e[1], e[2], -14.25, e[3], e[4], -13.75, RGB(255, 214, 90), Enum.Material.Neon)
	end
	box(PZ, "SignSnow", 5.5, 20.1, -14.3, 9.7, 20.4, -13.7, SNOW)
	for _, face in { Enum.NormalId.Front, Enum.NormalId.Back } do
		local g = Instance.new("SurfaceGui")
		g.Face = face
		g.CanvasSize = Vector2.new(200, 400)
		g.LightInfluence = 0
		g.Brightness = 2
		g.Parent = sign
		local t = Instance.new("TextLabel")
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundTransparency = 1
		t.Text = "P\nI\nZ\nZ\nA"
		t.TextScaled = true
		t.Font = Enum.Font.FredokaOne
		t.TextColor3 = RGB(255, 246, 214)
		t.Parent = g
	end
	local glow = Instance.new("PointLight")
	glow.Color, glow.Brightness, glow.Range = RGB(255, 110, 80), 1.6, 16
	glow.Parent = sign
end

-- 5. Far skyline above the lane, and a mid-rise left of the pizza place ----------------------------------
local SK = Instance.new("Model"); SK.Name = "Skyline"; SK.Parent = City
local tones = { RGB(104, 92, 150), RGB(86, 104, 150), RGB(124, 96, 140), RGB(78, 88, 132) }
local x, i = -50, 0
while x < 110 do
	i += 1
	local w = rng:NextInteger(14, 24)
	local h = rng:NextInteger(44, 72)
	local z0 = -128 - rng:NextInteger(0, 14)
	box(SK, "Tower", x, 0, z0 - 16, x + w, h, z0, tones[(i % #tones) + 1])
	box(SK, "TowerSnow", x + 0.2, h, z0 - 15.8, x + w - 0.2, h + 0.6, z0 - 0.2, SNOW)
	for y = 10, h - 6, 6 do
		if rng:NextNumber() < 0.55 then
			local a = x + rng:NextNumber(1, w * 0.4)
			local b = math.min(x + w - 1, a + rng:NextNumber(3, w * 0.6))
			box(SK, "LitRow", a, y, z0, b, y + 2, z0 + 0.15, WARMLIT, Enum.Material.Neon).Transparency = 0.25
		end
	end
	x += w + rng:NextInteger(1, 4)
end
box(SK, "LeftBlock", -52, 0, -40, -30, 34, -8, RGB(160, 110, 150))
roof(SK, -52, -40, -30, -8, 34, RGB(138, 92, 130))
windows(SK, Vector3.new(-50, 24, -8), Vector3.new(1, 0, 0), Vector3.new(0, 0, 1), 4, 1, 5, 6, 2.6, 3.6, 0.5)

-- 6. Lane street lamps: SpotLight down plus a soft glow --------------------------------------------------
local LM = Instance.new("Model"); LM.Name = "StreetLamps"; LM.Parent = City
for _, z in { -18, -40 } do
	local px = 17.6
	part(LM, "Post", Vector3.new(12, 0.5, 0.5), CFrame.new(px, 6, z) * CFrame.Angles(0, 0, math.rad(90)), METAL, nil, Enum.PartType.Cylinder)
	part(LM, "Foot", Vector3.new(0.8, 1.2, 1.2), CFrame.new(px, 0.4, z) * CFrame.Angles(0, 0, math.rad(90)), METAL, nil, Enum.PartType.Cylinder)
	box(LM, "Arm", px - 2.6, 11.7, z - 0.15, px, 12, z + 0.15, METAL)
	box(LM, "Head", px - 3.4, 11.3, z - 0.7, px - 1.8, 12.1, z + 0.7, METAL)
	box(LM, "HeadSnow", px - 3.4, 12.1, z - 0.7, px - 1.8, 12.35, z + 0.7, SNOW)
	local bulb = box(LM, "Bulb", px - 3.2, 11.05, z - 0.5, px - 2.0, 11.3, z + 0.5, RGB(255, 228, 170), Enum.Material.Neon)
	spotlight(bulb, "Lamp", CFrame.lookAt(bulb.Position, bulb.Position - Vector3.new(0, 1, 0.001)), RGB(255, 220, 160), 5, 30, 80)
	local g = Instance.new("PointLight"); g.Color, g.Brightness, g.Range = RGB(255, 214, 150), 0.6, 10; g.Parent = bulb
end

-- 7. Snow drifts along the wall bases (kept away from where the player kneels: x 0..6, z 0..6) ---------------
local SN = Instance.new("Model"); SN.Name = "SnowDrifts"; SN.Parent = City
local function drift(cx, cz, len, alongX, depth, height)
	local w, d = alongX and len or depth, alongX and depth or len
	box(SN, "Drift", cx - w / 2, -0.2, cz - d / 2, cx + w / 2, height * 0.6, cz + d / 2, SNOW)
	box(SN, "DriftTop", cx - w * 0.44, height * 0.6, cz - d * 0.32, cx + w * 0.44, height, cz + d * 0.32, SNOW)
end
drift(-20, -5.3, 14, true, 1.4, 0.7)   -- along the pizza back wall, left of the door
drift(-1.5, -5.35, 3, true, 1.2, 0.5)  -- right of the door, by the bollard
drift(19.2, -24, 26, false, 1.6, 0.8)  -- along the apartments
drift(19.3, 4, 14, false, 1.4, 0.6)    -- along the corner shop
drift(5.7, -32, 40, false, 1.4, 0.7)   -- along the pizza side wall, down the lane

City.Parent = SetA
return "City built, parts=" .. count
-- Also applied by hand on 2026-12-20 (playtest-tuned): in ReplicatedStorage.Intro.Cutscene, shot 2 calls
-- light(0.5, RGB(96, 92, 138), ...) and shot 3 calls light(0.55, RGB(100, 94, 142), ...) instead of the darker
-- RGB(62, 56, 88) / RGB(74, 64, 98) night ambient (owner: "add ambient lighting").
