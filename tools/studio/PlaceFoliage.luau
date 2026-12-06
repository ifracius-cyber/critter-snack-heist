--!nocheck
-- PlaceFoliage.luau  (world-builder, 2026-12-06)
-- Crumbton foliage kit (assets/blender/build_foliage.py, out/fbx/foliage_kit/) + cartoon sky (build_skybox.py).
-- Run from the Studio MCP command bar (Edit). Globals you may set before the script body:
--   MODE = "gameplay" (default) | "showroom" (asset place: one of each in a row)
--   STEP = "foliage" | "sky" | "revert_sky" | "all" (default "all") | "park" (park polish pass, after "foliage"; see
--          the park polish section below)
-- Needs ServerStorage.foliage_kit (insert asset 121536053755280 once; this script never re-inserts it, every
-- placement is a :Clone() of a template built from it).
--
-- Method (same as PlaceHousesStreets.luau):
--   * part placement from _PartCentres.json: part.CFrame = pivotCF * CFrame.new(centre * scale) * Rpi (importer 180 flip)
--   * ONE SurfaceAppearance for every foliage MeshPart: atlas Color(+alpha) / Normal / Roughness, AlphaMode Transparency,
--     DoubleSided = true on card meshes, MeshParts never collide / query / touch, Box fidelity, small things CastShadow off
--   * invisible Box colliders: one per tree (trunk), hedge, planter; grass / flowers / bushes are walk-through
--   * keep-out: every BasePart in the place (roads, walks, buildings + their AABBs, zone volumes, HideSpots, spawns,
--     PenExit, tunnel mouth, carts, markers, plaza safe zone, Burrow Ring) is an obstacle; only TownGround / HubGround /
--     BurrowGround and the HollowSafeZone volume are ignored. Seeded Random, so a re-run (after clearing) is identical.
--   * wind: sway MeshParts get tag "WindSway" + attribute SwayAmp (degrees); WindController.luau animates them client-side
--   * nothing is deleted: replaced graybox goes to ServerStorage.PendingAssets.<Name>
--
-- Asset ids (Assets/asset_ids.json "foliage" / "sky"): foliage_kit 121536053755280; atlas Color 86683757704679,
--   Normal 80203650685322, Roughness 76428297402497; particles 116444364060111; sky faces + sun in SKY below.

local MODE = MODE or "gameplay"
local STEP = STEP or "all"
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local Rpi = CFrame.Angles(0, math.pi, 0)
local log = {}
local function say(s) table.insert(log, s) end

local IMG = { Color = "rbxassetid://86683757704679", Normal = "rbxassetid://80203650685322", Roughness = "rbxassetid://76428297402497" }
local PARTICLES = "rbxassetid://116444364060111"
local SKY = {
	Bk = 136982803960267, Dn = 123799000573297, Ft = 125796150791546, Lf = 119350422372028,
	Rt = 115869697935756, Up = 110648114306915, Sun = 85250509825802,
}

-- foliage_kit_PartCentres.json (Roblox axes, studs from the asset pivot = ground centre); [2] = sway part
local CENTRE = {
	fol_grass_clump_s_Grass = { Vector3.new(0.0978, 0.7193, 0.158), true },
	fol_grass_clump_m_Grass = { Vector3.new(0.1468, 1.0227, 0.0496), true },
	fol_grass_patch_l_Grass = { Vector3.new(0.0535, 0.9177, -0.0733), true },
	fol_grass_tall_Grass = { Vector3.new(-0.0527, 1.6785, 0.1332), true },
	fol_flowers_sunny_Flowers = { Vector3.new(-0.0192, 0.9397, 0.2644), true },
	fol_flowers_berry_Flowers = { Vector3.new(0.0838, 0.9399, 0.1038), true },
	fol_bush_round_Leaves = { Vector3.new(-0.2583, 3.093, 0.0653), true },
	fol_bush_flowering_Leaves = { Vector3.new(0.1605, 2.3835, 0.0042), true },
	fol_hedge_trimmed_Hedge = { Vector3.new(0, 2.4412, -0.014), false },
	fol_tree_shade_Trunk = { Vector3.new(-0.075, 8.0862, -0.8024), false },
	fol_tree_shade_Leaves = { Vector3.new(-0.0095, 16.2314, -0.2088), true },
	fol_tree_palm_twin_Trunk = { Vector3.new(0.5091, 10.0307, 0.6105), false },
	fol_tree_palm_twin_Leaves = { Vector3.new(1.4874, 16.1156, 0.1878), true },
	fol_tree_blossom_Trunk = { Vector3.new(-0.0816, 5.9544, 0.0522), false },
	fol_tree_blossom_Leaves = { Vector3.new(-0.0269, 12.3192, -0.1136), true },
	fol_tree_sapling_Trunk = { Vector3.new(0.0081, 3.2968, 0), false },
	fol_tree_sapling_Leaves = { Vector3.new(0.1754, 7.443, -0.1682), true },
	fol_planter_pot_Pot = { Vector3.new(0, 1.3, 0), false },
	fol_planter_pot_Plant = { Vector3.new(0.063, 3.2238, -0.1052), true },
}
-- foliage_kit_Collision.json proxy sizes (scaled with the placement), centred (0, Y/2, 0)
local COLLIDER = {
	fol_tree_shade = Vector3.new(2.4, 12, 2.4), fol_tree_blossom = Vector3.new(1.8, 8, 1.8), fol_tree_sapling = Vector3.new(0.8, 6, 0.8),
	fol_tree_palm_twin = Vector3.new(3, 12, 3), fol_hedge_trimmed = Vector3.new(12, 4.5, 4), fol_planter_pot = Vector3.new(3.4, 2.7, 3.4),
}
local TRIS = { fol_grass_clump_s = 40, fol_grass_clump_m = 72, fol_grass_patch_l = 144, fol_grass_tall = 72, fol_flowers_sunny = 92,
	fol_flowers_berry = 92, fol_bush_round = 406, fol_bush_flowering = 270, fol_hedge_trimmed = 74, fol_tree_shade = 870,
	fol_tree_palm_twin = 636, fol_tree_blossom = 810, fol_tree_sapling = 388, fol_planter_pot = 164,
	fol_grass_edge = 44, fol_grass_tuft = 48 } -- v2 bush tris (470 / 346) are applied when the v2 templates load
local SWAY = { Grass = 7, Flowers = 6, Plant = 5, Leaves = 1.4 } -- degrees; bushes override below
local BUSH_SWAY = 2.2
local SHADOW = { fol_bush_round = true, fol_hedge_trimmed = true, fol_tree_shade = true, fol_tree_palm_twin = true,
	fol_tree_blossom = true, fol_tree_sapling = true }
local GROUP = { Grass = "Grass", Flowers = "Flowers", Bush = "Bushes", Hedge = "Hedges", Tree = "Trees", Planter = "Planters" }
local function kindOf(asset)
	if asset:find("^gnd_") then return "Ground" end
	if asset:find("grass") then return "Grass" elseif asset:find("flowers") then return "Flowers"
	elseif asset:find("bush") then return "Bush" elseif asset:find("hedge") then return "Hedge"
	elseif asset:find("tree") then return "Tree" else return "Planter" end
end

local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local function pendFolder(name) return folder(folder(SS, "PendingAssets"), name) end

---------------------------------------------------------------------------------------------- sky + lighting
local LIGHT_KEYS = { "Ambient", "OutdoorAmbient", "Brightness", "ClockTime", "EnvironmentDiffuseScale", "EnvironmentSpecularScale",
	"ExposureCompensation", "GeographicLatitude", "ColorShift_Top", "ColorShift_Bottom" }
local FX = {
	Atmosphere = { "Density", "Offset", "Color", "Decay", "Glare", "Haze" },
	ColorCorrectionEffect = { "Brightness", "Contrast", "Saturation", "TintColor", "Enabled" },
	BloomEffect = { "Intensity", "Size", "Threshold", "Enabled" },
	SunRaysEffect = { "Intensity", "Spread", "Enabled" },
	Sky = { "SkyboxBk", "SkyboxDn", "SkyboxFt", "SkyboxLf", "SkyboxRt", "SkyboxUp", "SunTextureId", "SunAngularSize", "MoonTextureId",
		"MoonAngularSize", "StarCount", "CelestialBodiesShown" },
}
local function enc(v)
	local t = typeof(v)
	if t == "Color3" then return { "Color3", v.R, v.G, v.B } end
	return v
end
local function dec(v)
	if type(v) == "table" and v[1] == "Color3" then return Color3.new(v[2], v[3], v[4]) end
	return v
end

local function applySky()
	local Http = game:GetService("HttpService")
	if not Lighting:GetAttribute("PreCartoonSky") then -- record once, so revert always returns to the original look
		local snap = { Lighting = {}, Effects = {} }
		for _, k in LIGHT_KEYS do snap.Lighting[k] = enc(Lighting[k]) end
		for _, c in Lighting:GetChildren() do
			local keys = FX[c.ClassName]
			if keys then
				local e = { class = c.ClassName }
				for _, k in keys do e[k] = enc(c[k]) end
				snap.Effects[c.Name] = e
			end
		end
		Lighting:SetAttribute("PreCartoonSky", Http:JSONEncode(snap))
	end
	Lighting.ClockTime = 14.5
	Lighting.GeographicLatitude = 30
	Lighting.Brightness = 2.8
	Lighting.Ambient = Color3.fromRGB(112, 118, 140)
	Lighting.OutdoorAmbient = Color3.fromRGB(150, 160, 178)
	Lighting.EnvironmentDiffuseScale = 0.75
	Lighting.EnvironmentSpecularScale = 0.45
	Lighting.ExposureCompensation = 0.1
	Lighting.ColorShift_Top = Color3.fromRGB(255, 246, 224)
	Lighting.ColorShift_Bottom = Color3.fromRGB(0, 0, 0)
	pcall(function() Lighting.LightingStyle = Enum.LightingStyle.Soft end)
	pcall(function() Lighting.PrioritizeLightingQuality = false end)
	local sky = Lighting:FindFirstChildOfClass("Sky") or Instance.new("Sky")
	sky.Name = "CrumbtonCartoonSky"
	for _, f in { "Bk", "Dn", "Ft", "Lf", "Rt", "Up" } do sky["Skybox" .. f] = "rbxassetid://" .. SKY[f] end
	sky.SunTextureId = "rbxassetid://" .. SKY.Sun
	sky.SunAngularSize = 16
	sky.CelestialBodiesShown = true
	sky.StarCount = 0
	sky.Parent = Lighting
	local atm = Lighting:FindFirstChildOfClass("Atmosphere")
	if atm then
		atm.Density = 0.22; atm.Offset = 0.05; atm.Color = Color3.fromRGB(199, 232, 255); atm.Decay = Color3.fromRGB(120, 170, 230)
		atm.Glare = 0.15; atm.Haze = 0.6
	end
	local cc = Lighting:FindFirstChildOfClass("ColorCorrectionEffect")
	if cc then cc.Brightness = 0.02; cc.Contrast = 0.1; cc.Saturation = 0.22; cc.TintColor = Color3.fromRGB(255, 252, 244) end
	local bloom = Lighting:FindFirstChildOfClass("BloomEffect")
	if bloom then bloom.Intensity = 0.35; bloom.Size = 24; bloom.Threshold = 1.9 end
	local rays = Lighting:FindFirstChildOfClass("SunRaysEffect")
	if rays then rays.Intensity = 0.04; rays.Spread = 0.4 end
	local clouds = workspace.Terrain:FindFirstChildOfClass("Clouds") or Instance.new("Clouds")
	clouds.Cover = 0.42; clouds.Density = 0.35; clouds.Color = Color3.fromRGB(255, 255, 255); clouds.Enabled = true
	clouds.Parent = workspace.Terrain
	say("sky: CrumbtonCartoonSky + Clouds(Cover 0.42, Density 0.35); ClockTime 14.5; old values in Lighting@PreCartoonSky")
end

local function revertSky()
	local raw = Lighting:GetAttribute("PreCartoonSky")
	assert(raw, "no PreCartoonSky snapshot")
	local snap = game:GetService("HttpService"):JSONDecode(raw)
	for k, v in snap.Lighting do Lighting[k] = dec(v) end
	for name, e in snap.Effects do
		local c = Lighting:FindFirstChild(name) or Lighting:FindFirstChildOfClass(e.class)
		if c then for k, v in e do if k ~= "class" then c[k] = dec(v) end end; c.Name = name end
	end
	local clouds = workspace.Terrain:FindFirstChildOfClass("Clouds")
	if clouds then clouds.Parent = pendFolder("CartoonSkyClouds") end
	say("sky reverted from Lighting@PreCartoonSky")
end

---------------------------------------------------------------------------------------------- templates
local templates = {}
local templatesV1 = {} -- v1 entries of assets that v2 replaced (bush swap needs the old centres / sizes)
-- foliage_kit_v2 _PartCentres.json (Roblox axes, studs from the asset pivot)
local CENTRE_V2 = {
	fol_bush_round_Leaves = Vector3.new(-0.2693, 2.9167, -0.0461), fol_bush_flowering_Leaves = Vector3.new(0.0479, 2.0128, 0.1899),
	fol_grass_edge_Grass = Vector3.new(-0.3029, 0.9347, -0.072), fol_grass_tuft_Grass = Vector3.new(0.0976, 1.102, 0.3557),
}
local function buildTemplates()
	local kit = SS:FindFirstChild("foliage_kit") or SS:FindFirstChild("KitTemplates_Foliage")
	assert(kit, "insert foliage_kit (121536053755280) into ServerStorage first")
	for _, d in kit:GetDescendants() do if d:IsA("PackageLink") then d:Destroy() end end
	local sa = Instance.new("SurfaceAppearance")
	sa.Name = "FoliageAtlas"
	sa.ColorMap = IMG.Color; sa.NormalMap = IMG.Normal; sa.RoughnessMap = IMG.Roughness
	sa.AlphaMode = Enum.AlphaMode.Transparency
	for _, p in kit:GetDescendants() do
		if p:IsA("MeshPart") and CENTRE[p.Name] then
			local asset, group = p.Name:match("^(.+)_(%a+)$")
			for _, old in p:GetChildren() do if old:IsA("SurfaceAppearance") then old:Destroy() end end
			sa:Clone().Parent = p
			p.TextureID = ""
			p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false
			pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end)
			pcall(function() p.DoubleSided = group ~= "Pot" end)
			p.CastShadow = SHADOW[asset] == true
			p.Color = Color3.new(1, 1, 1)
			templates[asset] = templates[asset] or {}
			table.insert(templates[asset], { part = p, group = group, centre = CENTRE[p.Name][1], sway = CENTRE[p.Name][2], size = p.Size })
		end
	end
	local n = 0
	for _ in templates do n += 1 end
	assert(n == 14, "expected 14 foliage assets, got " .. n)
	kit.Name = "KitTemplates_Foliage"
	kit.Parent = SS
	-- v2 (park polish, 2026-12-06): softer bushes + grass edge strip + tuft cluster from foliage_kit_v2 (122063844829281).
	-- Fresh runs use the v2 bush meshes; the v1 templates stay for anything that still references them.
	local v2 = SS:FindFirstChild("foliage_kit_v2") or SS:FindFirstChild("KitTemplates_FoliageV2")
	if v2 then
		for _, d in v2:GetDescendants() do if d:IsA("PackageLink") then d:Destroy() end end
		for _, p in v2:GetDescendants() do
			if p:IsA("MeshPart") and CENTRE_V2[p.Name] then
				local asset, group = p.Name:match("^(.+)_(%a+)$")
				for _, old in p:GetChildren() do if old:IsA("SurfaceAppearance") then old:Destroy() end end
				sa:Clone().Parent = p
				p.TextureID = ""
				p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false
				pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end)
				pcall(function() p.DoubleSided = true end)
				p.CastShadow = SHADOW[asset] == true
				p.Color = Color3.new(1, 1, 1)
				templatesV1[asset] = templates[asset]
				TRIS[asset] = ({ fol_bush_round = 470, fol_bush_flowering = 346 })[asset] or TRIS[asset]
				templates[asset] = { { part = p, group = group, centre = CENTRE_V2[p.Name], sway = true, size = p.Size } }
			end
		end
		v2.Name = "KitTemplates_FoliageV2"
		v2.Parent = SS
	end
end

local placed = { count = {}, tris = 0, instances = 0, colliders = 0, sway = 0 }
local ROOT
local function spawn(asset, x, y, z, yawDeg, scale, parent, name)
	local pivot = CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(yawDeg), 0)
	local kind = kindOf(asset)
	local parts = templates[asset]
	local holder
	local multi = #parts > 1 or COLLIDER[asset] ~= nil
	if multi then
		holder = Instance.new("Model"); holder.Name = name or asset
		pcall(function() holder.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
	end
	for _, t in parts do
		local p = t.part:Clone()
		p.Size = t.size * scale
		p.CFrame = pivot * CFrame.new(t.centre * scale) * Rpi
		if t.sway then
			CS:AddTag(p, "WindSway")
			local amp = SWAY[t.group] or 0
			if kind == "Bush" then amp = BUSH_SWAY end
			if asset == "fol_tree_palm_twin" then amp = 2.2 end
			p:SetAttribute("SwayAmp", amp)
			placed.sway += 1
		end
		if holder then p.Parent = holder else p.Name = name or p.Name; p.Parent = parent end
		placed.instances += 1
	end
	if COLLIDER[asset] then
		local s = COLLIDER[asset] * scale
		local c = Instance.new("Part"); c.Name = "Collision"; c.Anchored = true; c.Transparency = 1
		c.CanCollide = true; c.CanQuery = true; c.CanTouch = false; c.CastShadow = false
		c.Size = s; c.CFrame = pivot * CFrame.new(0, s.Y / 2, 0); c.Parent = holder
		placed.colliders += 1; placed.instances += 1
	end
	if holder then
		holder.WorldPivot = pivot
		holder.Parent = parent
		placed.instances += 1
	end
	placed.count[asset] = (placed.count[asset] or 0) + 1
	placed.tris += TRIS[asset]
	return holder
end

---------------------------------------------------------------------------------------------- showroom (asset place)
local function showroom()
	local sr = folder(folder(workspace, "Showroom"), "Kit_Foliage")
	local order = { "fol_tree_shade", "fol_tree_palm_twin", "fol_tree_blossom", "fol_tree_sapling", "fol_bush_round", "fol_bush_flowering",
		"fol_hedge_trimmed", "fol_planter_pot", "fol_grass_patch_l", "fol_grass_clump_m", "fol_grass_clump_s", "fol_grass_tall",
		"fol_flowers_sunny", "fol_flowers_berry" }
	local x = 470
	for i, a in order do
		local w = (i <= 4) and 24 or 12
		spawn(a, x + w / 2, 0, -400, 0, 1, sr, a)
		x += w
	end
	say("showroom: Showroom.Kit_Foliage, 14 assets in a row at z -400 from x 470")
end

---------------------------------------------------------------------------------------------- keep-out grid
local CELL = 16
local grid = {}
local function key(i, j) return i * 100003 + j end
local IGNORE = { TownGround = true, HubGround = true, BurrowGround = true, HollowSafeZone = true }
local function ignored(d) return IGNORE[d.Name] or d:GetAttribute("LawnOverlay") == true end
local function addBox(list, b)
	for i = math.floor(b[1] / CELL), math.floor(b[2] / CELL) do
		for j = math.floor(b[3] / CELL), math.floor(b[4] / CELL) do
			local k = key(i, j); local c = list[k]; if not c then c = {}; list[k] = c end; table.insert(c, b)
		end
	end
end
local function aabb(p)
	local cf, s = p.CFrame, p.Size / 2
	local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
	local hx = math.abs(r.X) * s.X + math.abs(u.X) * s.Y + math.abs(l.X) * s.Z
	local hy = math.abs(r.Y) * s.X + math.abs(u.Y) * s.Y + math.abs(l.Y) * s.Z
	local hz = math.abs(r.Z) * s.X + math.abs(u.Z) * s.Y + math.abs(l.Z) * s.Z
	local c = cf.Position
	return { c.X - hx, c.X + hx, c.Z - hz, c.Z + hz, c.Y - hy, c.Y + hy, p }
end
local function buildGrid()
	local n = 0
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and not d:IsA("Terrain") and not ignored(d) and not d:IsDescendantOf(ROOT) then
			addBox(grid, aabb(d)); n += 1
		end
	end
	return n
end
-- circle (x, z, r) vs obstacle boxes whose vertical span overlaps [y0, y1]
local function hits(list, x, z, r, y0, y1)
	for i = math.floor((x - r) / CELL), math.floor((x + r) / CELL) do
		for j = math.floor((z - r) / CELL), math.floor((z + r) / CELL) do
			local c = list[key(i, j)]
			if c then
				for _, b in c do
					if b[5] < y1 and b[6] > y0 then
						local dx = math.max(b[1] - x, 0, x - b[2])
						local dz = math.max(b[3] - z, 0, z - b[4])
						if dx * dx + dz * dz < r * r then return b[7] or true end
					end
				end
			end
		end
	end
	return nil
end
-- own placements (circles), by layer
local own = { tree = {}, bush = {}, small = {} }
local function ownHit(layer, x, z, r)
	return hits(own[layer], x, z, r, -1e9, 1e9)
end
local function ownAdd(layer, x, z, r)
	addBox(own[layer], { x - r, x + r, z - r, z + r, -1e9, 1e9 })
end

-- footprint rules per asset: ground radius (y -0.5..h), canopy radius at canopy height, own-spacing
local RULE = {
	fol_tree_shade = { g = 2.2, h = 7, cr = 8.5, c0 = 8, c1 = 26, layer = "tree", sp = 16 },
	fol_tree_blossom = { g = 1.8, h = 6, cr = 6.5, c0 = 6, c1 = 18, layer = "tree", sp = 12 },
	fol_tree_palm_twin = { g = 2.5, h = 8, cr = 7, c0 = 12, c1 = 22, layer = "tree", sp = 14 },
	fol_tree_sapling = { g = 1.2, h = 5, cr = 3, c0 = 5, c1 = 11, layer = "tree", sp = 7 },
	fol_bush_round = { g = 3.6, h = 6, layer = "bush", sp = 7 },
	fol_bush_flowering = { g = 2.6, h = 4.5, layer = "bush", sp = 5 },
	fol_hedge_trimmed = { g = 6.4, h = 5, layer = "bush", sp = 6 },
	fol_planter_pot = { g = 1.9, h = 4.5, layer = "bush", sp = 3 },
	fol_flowers_sunny = { g = 2.1, h = 2, layer = "small", sp = 3.5 },
	fol_flowers_berry = { g = 2.1, h = 2, layer = "small", sp = 3.5 },
	fol_grass_patch_l = { g = 3.6, h = 2, layer = "small", sp = 6 },
	fol_grass_clump_m = { g = 1.5, h = 2, layer = "small", sp = 2.2 },
	fol_grass_clump_s = { g = 1.0, h = 1.5, layer = "small", sp = 1.6 },
	fol_grass_tall = { g = 1.6, h = 3.4, layer = "small", sp = 2.2 },
}
local MARGIN = 0.6
local function clearAt(asset, x, z, s)
	local R = RULE[asset]
	if hits(grid, x, z, R.g * s + MARGIN, -0.6, R.h * s) then return false end
	if R.cr and hits(grid, x, z, R.cr * s, R.c0 * s, R.c1 * s) then return false end
	if R.layer == "tree" then
		if ownHit("tree", x, z, R.sp * s) or ownHit("bush", x, z, R.g * s + 1) then return false end
	elseif R.layer == "bush" then
		if ownHit("tree", x, z, R.g * s + 1.5) or ownHit("bush", x, z, R.sp * s) then return false end
	else
		if ownHit("tree", x, z, R.g * s + 1.2) or ownHit("bush", x, z, R.g * s) or ownHit("small", x, z, R.sp * s) then return false end
	end
	return true
end
local function claim(asset, x, z, s)
	local R = RULE[asset]
	if R.layer == "tree" then ownAdd("tree", x, z, R.g * s) elseif R.layer == "bush" then ownAdd("bush", x, z, R.g * s)
	else ownAdd("small", x, z, R.g * s * 0.6) end
end

local rng = Random.new(20261206)
local SCALE = {
	fol_tree_shade = { 0.9, 1.15 }, fol_tree_blossom = { 0.9, 1.15 }, fol_tree_palm_twin = { 0.95, 1.1 }, fol_tree_sapling = { 0.85, 1.2 },
	fol_bush_round = { 0.75, 1.0 }, fol_bush_flowering = { 0.85, 1.15 }, fol_hedge_trimmed = { 1, 1 }, fol_planter_pot = { 0.95, 1.05 },
	fol_flowers_sunny = { 0.8, 1.15 }, fol_flowers_berry = { 0.8, 1.15 }, fol_grass_patch_l = { 0.85, 1.2 },
	fol_grass_clump_m = { 0.8, 1.25 }, fol_grass_clump_s = { 0.8, 1.3 }, fol_grass_tall = { 0.8, 1.15 },
}
local function rscale(a) local r = SCALE[a]; return r[1] + (r[2] - r[1]) * rng:NextNumber() end
local function tryPlace(asset, x, z, s, yaw)
	s = s or rscale(asset)
	if not clearAt(asset, x, z, s) then return nil end
	claim(asset, x, z, s)
	local kind = kindOf(asset)
	local m = spawn(asset, x, 0, z, yaw or rng:NextNumber(0, 360), s, folder(ROOT, GROUP[kind]))
	return { x = x, z = z, s = s, asset = asset }
end
local function scatter(asset, rect, n, out)
	local got, tries = 0, 0
	while got < n and tries < n * 60 do
		tries += 1
		local x = rng:NextNumber(rect[1], rect[2])
		local z = rng:NextNumber(rect[3], rect[4])
		local r = tryPlace(asset, x, z)
		if r then got += 1; if out then table.insert(out, r) end end
	end
	return got
end
local function ring(asset, cx, cz, r0, r1, n, out)
	local got = 0
	for _ = 1, n * 6 do
		if got >= n then break end
		local a = rng:NextNumber(0, math.pi * 2)
		local d = rng:NextNumber(r0, r1)
		local r = tryPlace(asset, cx + math.cos(a) * d, cz + math.sin(a) * d)
		if r then got += 1; if out then table.insert(out, r) end end
	end
	return got
end

---------------------------------------------------------------------------------------------- town layout
local REGIONS = { -- {x0, x1, z0, z1}
	B1 = { 128, 288, -192, -16 }, B2 = { 320, 480, -192, -16 }, B3 = { 512, 688, -192, -16 },
	B4 = { 128, 288, 16, 192 }, B5 = { 320, 480, 16, 192 }, B6 = { 512, 688, 16, 192 },
	N = { 100, 732, -316, -226 }, S = { 100, 732, 226, 316 }, Hub = { -74, 74, -74, 74 },
}
local TREES = { -- region = {shade, blossom, palm_twin, sapling}
	B6 = { 5, 4, 2, 3 }, B2 = { 3, 2, 0, 2 }, B4 = { 3, 3, 0, 2 }, B5 = { 1, 2, 0, 3 }, B1 = { 2, 1, 0, 2 }, B3 = { 2, 0, 0, 2 },
	N = { 3, 4, 1, 4 }, S = { 3, 4, 1, 4 }, Hub = { 0, 2, 0, 2 },
}
local BUSHES = { B6 = { 6, 5 }, B2 = { 4, 3 }, B4 = { 5, 4 }, B5 = { 4, 3 }, B1 = { 4, 3 }, B3 = { 3, 2 }, N = { 5, 4 }, S = { 5, 4 }, Hub = { 3, 2 } }
local FLOWERS = { B6 = 8, B4 = 5, B2 = 4, B5 = 4, B1 = 3, B3 = 2, N = 4, S = 4, Hub = 4 }
local PATCHES = { B6 = 10, B4 = 8, B2 = 6, B5 = 6, B1 = 6, B3 = 4, N = 8, S = 8, Hub = 6 }
local STRIP_HOUSE_X = { 160, 208, 256, 352, 400, 448, 552, 600, 648 }
local GRASS_CAP = 520

local function townLayout()
	-- 1. graybox tree blobs -> PendingAssets; HideSpot bushes keep their Body (collider + hide point), get a mesh visual
	local hollow = workspace.StaticGeometry:FindFirstChild("TheHollow")
	local parked = 0
	if hollow then
		local f = pendFolder("GrayboxHollowTree")
		for _, n in { "HollowTreeTrunk", "HollowTreeCanopy" } do
			local p = hollow:FindFirstChild(n); if p then p.Parent = f; parked += 1 end
		end
	end
	local nObs = buildGrid()
	say(("keep-out grid: %d obstacle parts (graybox tree parts parked: %d)"):format(nObs, parked))

	local trees, bushes = {}, {}
	-- Hollow Tree replacement (hub landmark): big shade tree at the old spot
	local ht = spawn("fol_tree_shade", -40, 0, 40, 25, 1.55, folder(ROOT, "Trees"), "HollowTree")
	claim("fol_tree_shade", -40, 40, 1.55)
	table.insert(trees, { x = -40, z = 40, s = 1.55, asset = "fol_tree_shade" })

	-- HideSpot bush visuals
	local hsCount = 0
	for _, m in workspace.Interactables.HideSpots:GetChildren() do
		local b = m:FindFirstChild("Body")
		if m.Name:match("^HideSpot_Bush") and b then
			local y = b.Position.Y - b.Size.Y / 2
			local v = spawn("fol_bush_round", b.Position.X, y, b.Position.Z, (b.Position.X * 7) % 360, 1.22, folder(ROOT, "HideSpotBushes"), m.Name .. "_Visual")
			b:SetAttribute("PreFoliageTransparency", b.Transparency)
			b.Transparency = 1 -- stays the collider + hide point; the mesh is the visual
			claim("fol_bush_round", b.Position.X, b.Position.Z, 1.0)
			table.insert(bushes, { x = b.Position.X, z = b.Position.Z, s = 1.22 })
			hsCount += 1
		end
	end
	say("HideSpot bush visuals: " .. hsCount)
	task.wait()

	-- 2. trees per region
	for reg, q in TREES do
		local r = REGIONS[reg]
		scatter("fol_tree_shade", r, q[1], trees); scatter("fol_tree_palm_twin", r, q[3], trees)
		scatter("fol_tree_blossom", r, q[2], trees); scatter("fol_tree_sapling", r, q[4], trees)
	end
	task.wait()
	-- 3. yard-divider hedges between strip houses (perpendicular to the street, from the house front toward the walk)
	local hedges = 0
	for i = 1, #STRIP_HOUSE_X - 1 do
		local xa, xb = STRIP_HOUSE_X[i], STRIP_HOUSE_X[i + 1]
		if xb - xa == 48 then
			local x = (xa + xb) / 2
			for _, zs in { -1, 1 } do
				if tryPlace("fol_hedge_trimmed", x, zs * 255, 1, 90) then hedges += 1 end
			end
		end
	end
	-- 4. planters beside every other strip-house porch, flower beds along house fronts
	local planters = 0
	for i, x in STRIP_HOUSE_X do
		for _, zs in { -1, 1 } do
			-- 256.5: clear of the porch / stoop boxes (the first live run tried 260.5 and every porch planter was rejected)
			if (i + (zs > 0 and 1 or 0)) % 2 == 0 and tryPlace("fol_planter_pot", x + 12, zs * 256.5, 1) then planters += 1 end
			for _, dx in { -9, 9 } do
				tryPlace(rng:NextNumber() < 0.5 and "fol_flowers_sunny" or "fol_flowers_berry", x + dx + rng:NextNumber(-1.5, 1.5), zs * 259.5)
			end
		end
	end
	for _, reg in { "B6", "Hub", "B4" } do scatter("fol_planter_pot", REGIONS[reg], 2) end
	task.wait()
	-- 5. bushes, flowers, lawn patches per region
	for reg, q in BUSHES do
		scatter("fol_bush_round", REGIONS[reg], q[1], bushes); scatter("fol_bush_flowering", REGIONS[reg], q[2], bushes)
	end
	for reg, n in FLOWERS do
		scatter("fol_flowers_sunny", REGIONS[reg], math.ceil(n / 2)); scatter("fol_flowers_berry", REGIONS[reg], math.floor(n / 2))
	end
	task.wait()
	-- 6. grass: clusters round tree bases and bushes (bigger clumps, few instances), then lawn patches
	local grass = 0
	local function g(asset, cx, cz, r0, r1, n) if grass < GRASS_CAP then grass += ring(asset, cx, cz, r0, r1, math.min(n, GRASS_CAP - grass)) end end
	for _, t in trees do
		local rr = (t.asset == "fol_tree_sapling") and 1.6 or 2.6
		g("fol_grass_clump_m", t.x, t.z, rr * t.s, (rr + 3) * t.s, 2)
		g("fol_grass_tall", t.x, t.z, rr * t.s, (rr + 3.5) * t.s, 1)
		g("fol_grass_clump_s", t.x, t.z, rr * t.s, (rr + 4) * t.s, 2)
	end
	for _, b in bushes do
		g("fol_grass_clump_s", b.x, b.z, 3.2 * b.s, 5 * b.s, 1)
		g("fol_grass_tall", b.x, b.z, 3.2 * b.s, 5.5 * b.s, 1)
	end
	task.wait()
	for reg, n in PATCHES do
		local before = placed.count.fol_grass_patch_l or 0
		scatter("fol_grass_patch_l", REGIONS[reg], n)
		grass += (placed.count.fol_grass_patch_l or 0) - before
	end
	say(("trees %d, hedges %d, planters %d, grass placements %d"):format(#trees, hedges, planters, grass))
end

-- second pass: gameplay points whose clear radius is larger than their part (PenExit 15 etc.); offenders are removed
local KEEP_CLEAR = { PenExit = 15, CartSpot = 8, RespawnPoint = 6, TunnelArrival = 8, TunnelLobby = 8, TrolleyPad = 8, TrolleyStop = 8,
	RideDock = 6, CrateSpawn = 4, KeySpawn = 4, LoosePile = 4, IngredientSpawn = 4, GadgetSpawn = 4, PracticePad = 6, SnackSwapCart = 6,
	CrateDock = 6, RideGarage = 8, GadgetBench = 6, BurrowTunnel = 10, PantryDoor = 6, DoorPath = 2, PatrolBeacon = 4, TutorialMarker = 4 }
local function keepClearPass()
	local items = {}
	for _, c in ROOT:GetChildren() do
		if c.Name ~= "HideSpotBushes" and c.Name ~= "Ambient" then
			for _, it in c:GetChildren() do
				local pos = it:IsA("Model") and it.WorldPivot.Position or (it:IsA("BasePart") and it.Position) or nil
				if pos then table.insert(items, { it, pos }) end
			end
		end
	end
	local removed = {}
	for tag, rad in KEEP_CLEAR do
		for _, inst in CS:GetTagged(tag) do
			local pos = inst:IsA("Model") and inst:GetPivot().Position or (inst:IsA("BasePart") and inst.Position) or nil
			if pos then
				for _, it in items do
					local d
					if inst:IsA("BasePart") and inst.Size.Magnitude > 6 then
						local rel = inst.CFrame:PointToObjectSpace(Vector3.new(it[2].X, inst.Position.Y, it[2].Z))
						local dx = math.max(math.abs(rel.X) - inst.Size.X / 2, 0)
						local dz = math.max(math.abs(rel.Z) - inst.Size.Z / 2, 0)
						d = math.sqrt(dx * dx + dz * dz)
					else
						d = ((it[2] - pos) * Vector3.new(1, 0, 1)).Magnitude
					end
					if d < rad then removed[it[1]] = true end
				end
			end
		end
	end
	local n = 0
	for inst in removed do inst:Destroy(); n += 1 end
	say("keep-clear pass removed " .. n)
end

---------------------------------------------------------------------------------------------- ambient particles
local function ambient()
	local amb = folder(ROOT, "Ambient")
	local spots = { { "B6_PicnicPark", 600, 104, 150 }, { "B2_CrumbtonSq", 400, -104, 120 }, { "Hub", 0, 0, 120 } }
	for _, s in spots do
		local p = Instance.new("Part"); p.Name = "LeafDrift_" .. s[1]
		p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false; p.CastShadow = false; p.Transparency = 1
		p.Size = Vector3.new(s[4], 1, s[4]); p.CFrame = CFrame.new(s[2], 16, s[3]); p.Parent = amb
		local e = Instance.new("ParticleEmitter"); e.Name = "LeafDrift"
		e.Texture = PARTICLES
		pcall(function()
			e.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid2x2
			e.FlipbookMode = Enum.ParticleFlipbookMode.Random
		end)
		e.Shape = Enum.ParticleEmitterShape.Box; e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
		e.EmissionDirection = Enum.NormalId.Bottom
		e.Rate = 3; e.Lifetime = NumberRange.new(7, 10); e.Speed = NumberRange.new(0.8, 1.6)
		e.Acceleration = Vector3.new(0, -0.6, 0); e.Drag = 0.6; e.WindAffectsDrag = true
		e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 0.3) })
		e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.1, 0), NumberSequenceKeypoint.new(0.85, 0), NumberSequenceKeypoint.new(1, 1) })
		e.Rotation = NumberRange.new(0, 360); e.RotSpeed = NumberRange.new(-60, 60)
		e.LightInfluence = 1; e.LightEmission = 0; e.Brightness = 1
		e.Orientation = Enum.ParticleOrientation.FacingCamera
		e.Parent = p
		p:SetAttribute("AmbientRange", 160)
		CS:AddTag(p, "AmbientFoliageFx")
	end
	say("ambient: 3 LeafDrift emitters (Rate 3, life 7-10 s, LightInfluence 1, tag AmbientFoliageFx)")
end

---------------------------------------------------------------------------------------------- park polish (STEP "park")
-- 2026-12-06 review of 22_after_park: flat tiled lawns, sparse grass, graybox fountain, teal planters, blobby bushes.
-- Needs ServerStorage.park_kit (94759480359455) and ServerStorage.foliage_kit_v2 (122063844829281) inserted once, and
-- StaticGeometry.Foliage from STEP "foliage". Adds, in this order:
--   1. MaterialVariants (MaterialService): CrumbtonLawn (lawn maps, 12 studs/tile, Organic pattern = no visible tiling),
--      CrumbtonLawnLush (same maps, 9 studs/tile, darker part tint), CrumbtonLawnMeadow (meadow maps, 14 studs/tile).
--      TownGround + HubGround -> CrumbtonLawn; thin overlay parts (attribute LawnOverlay, top +0.05, never collide):
--      park blocks B6 / B2 -> Meadow, house strips N / S -> Lush.
--   2. Fountain: graybox ParkFountain + Spout -> PendingAssets.GrayboxParkFountain; prop_park_fountain + 3 Box colliders.
--   3. Planters: the 11 teal prop_loop_planter visuals -> PendingAssets.ParkOriginalLoopPlanters; prop_park_planter in the
--      same models (their 12x4x12 Collision stays).
--   4. Dirt paths (gnd_path decal meshes along the PATHS polylines, B6 picnic park + B2 Crumbton Sq) + worn patches at
--      path mouths / benches / pen exits. Foliage in the path corridor: grass / flowers parked
--      (PendingAssets.FoliageOnParkPaths), trees / bushes / pots pushed sideways out of the corridor.
--   5. Ground decals: gnd_shade under every tree, gnd_meadow patches on the plain lawns (not under trees / on paths).
--      Heights: overlay 0.05, meadow 0.10, shade 0.13, path 0.16 / 0.17 (alternating), worn 0.19 (no z-fighting).
--   6. Grass density: fol_grass_edge strips + fol_grass_tuft clusters along both path edges, block lawn edges (inset from
--      the walks) and round tree bases; all WindSway, no collision, keep-out = same grid as the foliage pass + KEEP_CLEAR.
--   7. Bush swap: every Bushes / HideSpotBushes MeshPart -> v2 mesh at the same pivot / yaw / scale (old part parked in
--      PendingAssets.FoliageBushesV1).
local PARK = {
	kit = 94759480359455, foliage_v2 = 122063844829281,
	lawn = { Color = 113693888591367, Normal = 102660894460818, Roughness = 73883022356082 },
	meadow = { Color = 132630847254452, Normal = 99590861653715, Roughness = 133453476443838 },
	atlas = { Color = 104982295593596, Roughness = 132619060824181 }, -- Image ids (the Decal uploads resolve to these)
}
-- park_kit_PartCentres.json
local PCENTRE = {
	prop_park_fountain_PlasterCream = Vector3.new(0, 3.775, 0), prop_park_fountain_Trim = Vector3.new(0, 4.375, 0),
	prop_park_fountain_Water = Vector3.new(0, 5.7844, 0),
	prop_park_planter_PlasterCream = Vector3.new(0, 1.65, 0), prop_park_planter_Trim = Vector3.new(0, 1.65, 0),
	prop_park_planter_Leaves = Vector3.new(-0.016, 5.0019, -0.0154),
	gnd_shade_Decal = Vector3.new(0, 0.015, 0), gnd_worn_Decal = Vector3.new(0, 0.015, 0), gnd_path_Decal = Vector3.new(0, 0.015, 0),
	gnd_meadow_Decal = Vector3.new(0, 0.015, 0),
}
local FOUNTAIN_BOXES = { { "BasinA", Vector3.new(17, 2.6, 12), 1.3 }, { "BasinB", Vector3.new(12, 2.6, 17), 1.3 }, { "Core", Vector3.new(3.4, 9, 3.4), 4.5 } }
local PTRIS = { prop_park_fountain = 1632, prop_park_planter = 760, gnd = 8 }
local PATH_HW = 2.8 -- corridor half width (decal is 6 wide with soft edges)
local function circle(cx, cz, r, n)
	local t = {}
	for i = 0, n - 1 do local a = 2 * math.pi * i / n; table.insert(t, Vector2.new(cx + r * math.cos(a), cz + r * math.sin(a))) end
	return t
end
local function V(t) local o = {}; for _, p in t do table.insert(o, Vector2.new(p[1], p[2])) end; return o end
local PATHS = {
	{ name = "B6_Ring", pts = circle(600, 104, 14.5, 20), closed = true },
	{ name = "B6_W", pts = V({ { 512, 97 }, { 540, 98 }, { 565, 97.5 }, { 586, 101 } }) },
	{ name = "B6_E", pts = V({ { 688, 111 }, { 660, 112 }, { 635, 111 }, { 614, 107.5 } }) },
	{ name = "B6_N", pts = V({ { 610, 16 }, { 609, 40 }, { 607, 64 }, { 605, 90 } }) },
	{ name = "B6_S", pts = V({ { 622, 192 }, { 616, 170 }, { 609, 145 }, { 604, 118 } }) },
	{ name = "B2_Ring", pts = circle(400, -104, 26, 30), closed = true },
	{ name = "B2_N", pts = V({ { 400, -78 }, { 392, -58 }, { 390.5, -36 }, { 390, -16 } }) },
	{ name = "B2_S", pts = V({ { 400, -130 }, { 400.5, -155 }, { 400, -180 }, { 400, -192 } }) },
	{ name = "B2_W", pts = V({ { 374, -104 }, { 345, -100 }, { 320, -98 } }) },
	{ name = "B2_E", pts = V({ { 426, -104 }, { 455, -108.5 }, { 480, -110 } }) },
}
-- worn patches: path mouths at the walks, benches (in front), pen exits; {x, z, scale}
local WORN = {
	{ 514, 97, 0.8 }, { 686, 111, 0.8 }, { 610, 18, 0.8 }, { 622, 190, 0.8 }, { 390, -18, 0.8 }, { 400, -190, 0.8 },
	{ 322, -98, 0.8 }, { 478, -110, 0.8 }, { 600, 69, 0.7 }, { 600, 139, 0.7 }, { 400, -43, 0.7 }, { 370, -157, 0.7 },
	{ 430, -157, 0.7 }, { 336, -40, 0.9 }, { 464, -40, 0.9 }, { 400, -180, 0.9 },
}
local OVERLAYS = { -- {name, variant, x0, x1, z0, z1, tint}
	{ "LawnOverlay_B6", "CrumbtonLawnMeadow", 512, 688, 16, 192, Color3.fromRGB(255, 255, 255) },
	{ "LawnOverlay_B2", "CrumbtonLawnMeadow", 320, 480, -192, -16, Color3.fromRGB(255, 255, 255) },
	{ "LawnOverlay_YardsN", "CrumbtonLawnLush", 128, 688, -320, -224, Color3.fromRGB(214, 232, 206) },
	{ "LawnOverlay_YardsS", "CrumbtonLawnLush", 128, 688, 224, 320, Color3.fromRGB(214, 232, 206) },
}
local LAWN_BLOCKS = { "B1", "B2", "B3", "B4", "B5", "B6" }

local function img(id) return "rbxassetid://" .. id end
local function segDist(p, a, b)
	local ab = b - a
	local t = math.clamp((p - a):Dot(ab) / math.max(ab:Dot(ab), 1e-6), 0, 1)
	local q = a + ab * t
	return (p - q).Magnitude, q, ab.Unit
end
local function pathDist(p)
	local best, bq, bd = 1e9, nil, nil
	for _, path in PATHS do
		local n = #path.pts
		for i = 1, (path.closed and n or n - 1) do
			local d, q, dir = segDist(p, path.pts[i], path.pts[i % n + 1])
			if d < best then best, bq, bd = d, q, dir end
		end
	end
	return best, bq, bd
end

local function parkPolish()
	local MS = game:GetService("MaterialService")
	local pcount = { instances = 0, tris = 0, parts = {} }
	local function count(k, tris) pcount.parts[k] = (pcount.parts[k] or 0) + 1; pcount.tris += tris or 0 end
	local rng2 = Random.new(20261207)

	-- 0. templates
	local kit = SS:FindFirstChild("park_kit") or SS:FindFirstChild("KitTemplates_Park")
	assert(kit, "insert park_kit (94759480359455) into ServerStorage first")
	assert(SS:FindFirstChild("KitTemplates_FoliageV2"), "insert foliage_kit_v2 (122063844829281) into ServerStorage first")
	for _, d in kit:GetDescendants() do if d:IsA("PackageLink") then d:Destroy() end end
	local function findSA(suffix)
		for _, root in { workspace, SS } do
			for _, d in root:GetDescendants() do
				if d:IsA("MeshPart") and d.Name:sub(-#suffix - 1) == "_" .. suffix and not d:IsDescendantOf(kit) then
					local sa = d:FindFirstChildOfClass("SurfaceAppearance"); if sa then return sa end
				end
			end
		end
	end
	local SA = { PlasterCream = findSA("PlasterCream"), Trim = findSA("Trim") }
	assert(SA.PlasterCream and SA.Trim, "shared PlasterCream / Trim SurfaceAppearances not found")
	local folSA = SS.KitTemplates_Foliage:FindFirstChildWhichIsA("SurfaceAppearance", true)
	local gSA = Instance.new("SurfaceAppearance")
	gSA.Name = "ParkGroundAtlas"; gSA.ColorMap = img(PARK.atlas.Color); gSA.RoughnessMap = img(PARK.atlas.Roughness)
	gSA.AlphaMode = Enum.AlphaMode.Transparency
	local T = {}
	for _, p in kit:GetDescendants() do
		if p:IsA("MeshPart") and PCENTRE[p.Name] then
			local fam = p.Name:match("_(%a+)$")
			for _, old in p:GetChildren() do if old:IsA("SurfaceAppearance") then old:Destroy() end end
			local src = (fam == "Water" or fam == "Decal") and gSA or (fam == "Leaves" and folSA) or SA[fam]
			src:Clone().Parent = p
			p.TextureID = ""; p.Color = Color3.new(1, 1, 1)
			p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false
			pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end)
			pcall(function() p.DoubleSided = fam == "Leaves" end)
			p.CastShadow = fam == "PlasterCream" or fam == "Trim"
			T[p.Name] = p
		end
	end
	kit.Name = "KitTemplates_Park"; kit.Parent = SS
	local function put(name, pivot, scale, parent, sway)
		local t = T[name]
		local p = t:Clone()
		p.Size = t.Size * scale
		p.CFrame = pivot * CFrame.new(PCENTRE[name] * scale) * Rpi
		if sway then CS:AddTag(p, "WindSway"); p:SetAttribute("SwayAmp", sway) end
		p.Parent = parent
		pcount.instances += 1
		return p
	end

	-- 1. lawn MaterialVariants + overlays
	local function mv(name, maps, spt)
		local v = MS:FindFirstChild(name) or Instance.new("MaterialVariant")
		v.Name = name; v.BaseMaterial = Enum.Material.Grass
		v.ColorMap = img(maps.Color); v.NormalMap = img(maps.Normal); v.RoughnessMap = img(maps.Roughness)
		v.StudsPerTile = spt
		pcall(function() v.MaterialPattern = Enum.MaterialPattern.Organic end)
		v.Parent = MS
	end
	mv("CrumbtonLawn", PARK.lawn, 12); mv("CrumbtonLawnLush", PARK.lawn, 9); mv("CrumbtonLawnMeadow", PARK.meadow, 14)
	for _, gnd in { workspace.StaticGeometry.Crumbton:FindFirstChild("TownGround"), workspace.StaticGeometry.TheHollow:FindFirstChild("HubGround") } do
		if gnd and gnd:GetAttribute("PreParkColor") == nil then
			gnd:SetAttribute("PreParkColor", gnd.Color); gnd:SetAttribute("PreParkVariant", gnd.MaterialVariant)
			gnd.MaterialVariant = "CrumbtonLawn"; gnd.Color = Color3.fromRGB(240, 248, 236)
		end
	end
	local groundF = folder(ROOT, "ParkGround")
	for _, o in OVERLAYS do
		local p = Instance.new("Part"); p.Name = o[1]; p.Anchored = true
		p.CanCollide = false; p.CanQuery = false; p.CanTouch = false; p.CastShadow = false
		p.Material = Enum.Material.Grass; p.MaterialVariant = o[2]; p.Color = o[7]
		p.Size = Vector3.new(o[4] - o[3], 0.2, o[6] - o[5]); p.CFrame = CFrame.new((o[3] + o[4]) / 2, 0.05 - 0.1, (o[5] + o[6]) / 2)
		p:SetAttribute("LawnOverlay", true); p.Parent = groundF
		pcount.instances += 1
	end
	say("lawn: MaterialVariants CrumbtonLawn (12 spt) / Lush (9) / Meadow (14), Organic; TownGround+HubGround -> CrumbtonLawn; 4 overlays")

	-- 2. fountain
	local parksF = folder(workspace.StaticGeometry, "CrumbtonParks")
	local cover = workspace.StaticGeometry.Crumbton:FindFirstChild("Cover")
	local gf = pendFolder("GrayboxParkFountain")
	for _, n in { "ParkFountain", "ParkFountainSpout" } do local p = cover and cover:FindFirstChild(n); if p then p.Parent = gf end end
	local fm = Instance.new("Model"); fm.Name = "ParkFountain"
	pcall(function() fm.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
	local fpiv = CFrame.new(600, 0, 104)
	for _, n in { "prop_park_fountain_PlasterCream", "prop_park_fountain_Trim", "prop_park_fountain_Water" } do put(n, fpiv, 1, fm) end
	local colF = Instance.new("Folder"); colF.Name = "Collision"; colF.Parent = fm
	for _, b in FOUNTAIN_BOXES do
		local c = Instance.new("Part"); c.Name = b[1]; c.Anchored = true; c.Transparency = 1; c.CanCollide = true; c.CanQuery = true
		c.CanTouch = false; c.CastShadow = false; c.Size = b[2]; c.CFrame = fpiv * CFrame.new(0, b[3], 0); c.Parent = colF
	end
	fm.WorldPivot = fpiv; fm.Parent = parksF
	count("prop_park_fountain", PTRIS.prop_park_fountain)

	-- 3. planters (same models, same colliders)
	local lp = workspace.StaticGeometry.CrumbtonStreets:FindFirstChild("LoopPlanters")
	local pf = pendFolder("ParkOriginalLoopPlanters")
	for _, m in (lp and lp:GetChildren() or {}) do
		local vis = m:FindFirstChild("prop_loop_planter_Trim")
		if vis then
			local piv = m.WorldPivot
			vis.Name = m.Name .. "_prop_loop_planter_Trim"; vis.Parent = pf
			for _, n in { "prop_park_planter_PlasterCream", "prop_park_planter_Trim" } do put(n, piv, 1, m) end
			put("prop_park_planter_Leaves", piv, 1, m, 1.6)
			m:SetAttribute("Mesh", "prop_park_planter")
			count("prop_park_planter", PTRIS.prop_park_planter)
		end
	end
	task.wait()

	-- obstacle grid (everything but foliage / ground / overlays), after the fountain is in
	grid = {}
	local nObs = buildGrid()
	local KC = {}
	for tag, rad in KEEP_CLEAR do
		for _, inst in CS:GetTagged(tag) do
			local pos = inst:IsA("Model") and inst:GetPivot().Position or (inst:IsA("BasePart") and inst.Position) or nil
			if pos then table.insert(KC, { Vector2.new(pos.X, pos.Z), rad * 0.6 }) end
		end
	end
	local function kcHit(x, z) local p = Vector2.new(x, z); for _, k in KC do if (p - k[1]).Magnitude < k[2] then return true end end; return false end
	say(("park grid: %d obstacle parts, %d keep-clear points"):format(nObs, #KC))

	-- 4a. hard obstacles inside a path corridor (report only; paths were routed round benches / planters / hide spots)
	local blocked = {}
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and d.CanCollide and not ignored(d) and not d:IsDescendantOf(ROOT) and d.Size.Y > 0.5 and d.Size.Magnitude < 60 then
			local b = aabb(d)
			if b[6] > 0.3 and b[5] < 3 then
				local cx, cz = (b[1] + b[2]) / 2, (b[3] + b[4]) / 2
				local r = math.min(b[2] - b[1], b[4] - b[3]) / 2 -- thin long walls (Pen) are judged by their thickness
				local dd = pathDist(Vector2.new(cx, cz))
				if dd < PATH_HW + r then table.insert(blocked, d:GetFullName()) end
			end
		end
	end
	say("path corridor hard obstacles: " .. (#blocked == 0 and "none" or table.concat(blocked, ", ")))

	-- 4b. foliage in the corridor: small -> parked, trees / bushes / pots -> pushed out
	local onPath = pendFolder("FoliageOnParkPaths")
	local parked, pushed = 0, 0
	local RAD = { fol_tree_shade = 2.6, fol_tree_blossom = 2.1, fol_tree_palm_twin = 2.6, fol_tree_sapling = 1.4, fol_planter_pot = 1.9,
		fol_bush_round = 3.4, fol_bush_flowering = 2.6 }
	for _, gname in { "Grass", "Flowers", "Trees", "Bushes", "Planters" } do
		local g = ROOT:FindFirstChild(gname)
		for _, it in (g and g:GetChildren() or {}) do
			local pos = it:IsA("Model") and it.WorldPivot.Position or it.Position
			local p2 = Vector2.new(pos.X, pos.Z)
			local asset = (it:IsA("Model") and it.Name or it.Name:match("^(.+)_%a+$")) or it.Name
			local r = RAD[asset]
			if r and it:IsA("BasePart") then r *= it.Size.X / (asset == "fol_bush_round" and 8.3 or 6.3) end
			local d, q = pathDist(p2)
			if (gname == "Grass" or gname == "Flowers") then
				if d < PATH_HW + 0.8 then it.Parent = onPath; parked += 1 end
			elseif r and d < PATH_HW + r then
				local dir = (p2 - q).Magnitude > 0.01 and (p2 - q).Unit or Vector2.new(1, 0)
				local delta = dir * (PATH_HW + r + 0.6 - d)
				local np = p2 + delta
				if pathDist(np) >= PATH_HW + r and not hits(grid, np.X, np.Y, r, -0.6, 4) then
					local d3 = Vector3.new(delta.X, 0, delta.Y)
					if it:IsA("Model") then it:PivotTo(it:GetPivot() + d3) else it.CFrame += d3 end
					pushed += 1
				else
					it.Parent = onPath; parked += 1
				end
			end
		end
	end
	say(("path corridor foliage: %d parked (PendingAssets.FoliageOnParkPaths), %d pushed sideways"):format(parked, pushed))
	task.wait()

	-- 4c. path decals + worn patches
	local pathF = folder(groundF, "Paths")
	local nseg = 0
	for _, path in PATHS do
		local pts = path.pts
		local n = #pts
		-- resample at <= 8 studs
		local samp = {}
		for i = 1, (path.closed and n or n - 1) do
			local a, b = pts[i], pts[i % n + 1]
			local k = math.max(1, math.ceil((b - a).Magnitude / 8))
			for j = 0, k - 1 do table.insert(samp, a + (b - a) * (j / k)) end
		end
		if path.closed then table.insert(samp, samp[1]) else table.insert(samp, pts[n]) end
		for i = 1, #samp - 1 do
			local a, b = samp[i], samp[i + 1]
			local mid, len = (a + b) / 2, (b - a).Magnitude
			local yaw = math.atan2(-(b - a).X, -(b - a).Y) -- local -Z (look) along the segment
			nseg += 1
			local y = (nseg % 2 == 0) and 0.16 or 0.17
			local piv = CFrame.new(mid.X, y, mid.Y) * CFrame.Angles(0, yaw, 0)
			local p = put("gnd_path_Decal", piv, 1, pathF)
			p.Size = Vector3.new(6 * rng2:NextNumber(0.95, 1.08), p.Size.Y, (len + 4) )
			p.CFrame = piv * CFrame.new(PCENTRE.gnd_path_Decal) * Rpi
			count("gnd_path", PTRIS.gnd)
		end
	end
	local wornF = folder(groundF, "Worn")
	for _, w in WORN do
		put("gnd_worn_Decal", CFrame.new(w[1], 0.19, w[2]) * CFrame.Angles(0, rng2:NextNumber(0, 6.28), 0), w[3], wornF)
		count("gnd_worn", PTRIS.gnd)
	end
	task.wait()

	-- 5. shade under trees, meadow patches on plain lawns
	local shadeF = folder(groundF, "Shade")
	local SHADE = { fol_tree_shade = 1.45, fol_tree_blossom = 1.1, fol_tree_palm_twin = 0.95, fol_tree_sapling = 0.6 }
	local treeXZ = {}
	for _, t in ROOT.Trees:GetChildren() do
		local asset = t:GetAttribute("Asset") or (t.Name == "HollowTree" and "fol_tree_shade") or t.Name
		local s = SHADE[asset]
		if s then
			local piv = t.WorldPivot
			local trunk = t:FindFirstChild("Collision")
			local sc = trunk and (trunk.Size.X / (COLLIDER[asset] and COLLIDER[asset].X or trunk.Size.X)) or 1
			put("gnd_shade_Decal", CFrame.new(piv.X + 1.2, 0.13, piv.Z + 0.8) * CFrame.Angles(0, rng2:NextNumber(0, 6.28), 0), s * sc, shadeF)
			count("gnd_shade", PTRIS.gnd)
			table.insert(treeXZ, { piv.X, piv.Z, sc, asset })
		end
	end
	-- trees from the street kit (prop_palm) also get a small blot
	for _, m in workspace.StaticGeometry.CrumbtonStreets.Palms:GetChildren() do
		local piv = m.WorldPivot
		do
			local onWalk = false
			for _, b in (grid[key(math.floor(piv.X / CELL), math.floor(piv.Z / CELL))] or {}) do
				local part = b[7]
				if part and part.Name:match("_Walk$") and piv.X > b[1] and piv.X < b[2] and piv.Z > b[3] and piv.Z < b[4] then onWalk = true end
			end
			if not onWalk then
				put("gnd_shade_Decal", CFrame.new(piv.X + 1, 0.13, piv.Z + 0.6) * CFrame.Angles(0, rng2:NextNumber(0, 6.28), 0), 0.8, shadeF)
				count("gnd_shade", PTRIS.gnd)
			end
		end
	end
	local meadowF = folder(groundF, "Meadow")
	local nMeadow = 0
	for _, reg in { "B1", "B3", "B4", "B5", "N", "S", "Hub" } do
		local r = REGIONS[reg]
		local want = (reg == "Hub") and 3 or 6
		local got, tries = 0, 0
		while got < want and tries < 200 do
			tries += 1
			local x, z = rng2:NextNumber(r[1] + 8, r[2] - 8), rng2:NextNumber(r[3] + 8, r[4] - 8)
			local s = rng2:NextNumber(0.8, 1.4)
			local ok = not hits(grid, x, z, 7 * s, -0.6, 0.6)
			for _, t in treeXZ do if ok and (Vector2.new(t[1], t[2]) - Vector2.new(x, z)).Magnitude < 9 * s + 5 then ok = false end end
			if ok then
				put("gnd_meadow_Decal", CFrame.new(x, 0.10, z) * CFrame.Angles(0, rng2:NextNumber(0, 6.28), 0), s, meadowF)
				count("gnd_meadow", PTRIS.gnd); got += 1; nMeadow += 1
			end
		end
	end
	task.wait()

	-- 6. grass density
	local vT = { fol_grass_edge = templates.fol_grass_edge, fol_grass_tuft = templates.fol_grass_tuft }
	assert(vT.fol_grass_edge and vT.fol_grass_tuft, "v2 grass templates missing (KitTemplates_FoliageV2)")
	local grassF = folder(ROOT, "GrassV2")
	local nG = { path = 0, edge = 0, tree = 0 }
	local function grassAt(asset, x, z, yawRad, s, what, allowPath)
		local r = (asset == "fol_grass_edge") and 1.0 or 1.6
		if hits(grid, x, z, r * s, -0.6, 2) or kcHit(x, z) then return false end
		if not allowPath and pathDist(Vector2.new(x, z)) < PATH_HW + 0.6 then return false end
		if allowPath and pathDist(Vector2.new(x, z)) < PATH_HW - 0.4 then return false end
		local t = vT[asset][1]
		local p = t.part:Clone()
		p.Size = t.size * s
		p.CFrame = CFrame.new(x, 0, z) * CFrame.Angles(0, yawRad, 0) * CFrame.new(t.centre * s) * Rpi
		CS:AddTag(p, "WindSway"); p:SetAttribute("SwayAmp", 6)
		p.Parent = grassF
		pcount.instances += 1
		count(asset, TRIS[asset])
		nG[what] += 1
		return true
	end
	-- along path edges
	for _, path in PATHS do
		local pts, n = path.pts, #path.pts
		for i = 1, (path.closed and n or n - 1) do
			local a, b = pts[i], pts[i % n + 1]
			local L = (b - a).Magnitude
			local dir = (b - a).Unit
			local nrm = Vector2.new(-dir.Y, dir.X)
			local d = rng2:NextNumber(0, 3)
			while d < L do
				for _, side in { -1, 1 } do
					if rng2:NextNumber() < 0.8 then
						local off = PATH_HW + 0.5 + rng2:NextNumber(0, 0.6)
						local q = a + dir * (d + rng2:NextNumber(-1, 1)) + nrm * side * off
						local edge = rng2:NextNumber() < 0.6
						local yaw = math.atan2(-dir.Y, dir.X) -- local X along the path
						grassAt(edge and "fol_grass_edge" or "fol_grass_tuft", q.X, q.Y, edge and yaw or rng2:NextNumber(0, 6.28),
							rng2:NextNumber(0.8, 1.1), "path", true)
					end
				end
				d += rng2:NextNumber(6, 8.5)
			end
		end
	end
	task.wait()
	-- block lawn edges (inset 1.2 from the walks), strips along the street-facing yard edges
	local function edgeRun(x0, z0, x1, z1)
		local a, b = Vector2.new(x0, z0), Vector2.new(x1, z1)
		local L, dir = (b - a).Magnitude, (b - a).Unit
		local yaw = math.atan2(-dir.Y, dir.X)
		local d = rng2:NextNumber(0, 6)
		while d < L do
			if rng2:NextNumber() < 0.55 then
				local q = a + dir * d
				grassAt("fol_grass_edge", q.X, q.Y, yaw + rng2:NextNumber(-0.15, 0.15), rng2:NextNumber(0.85, 1.15), "edge", false)
			end
			d += rng2:NextNumber(10, 14)
		end
	end
	for _, reg in LAWN_BLOCKS do
		local r = REGIONS[reg]
		local i = 1.4
		edgeRun(r[1] + i, r[3] + i, r[2] - i, r[3] + i); edgeRun(r[1] + i, r[4] - i, r[2] - i, r[4] - i)
		edgeRun(r[1] + i, r[3] + i, r[1] + i, r[4] - i); edgeRun(r[2] - i, r[3] + i, r[2] - i, r[4] - i)
	end
	edgeRun(128, -225.4, 688, -225.4); edgeRun(128, 225.4, 688, 225.4)
	task.wait()
	-- tree bases
	for _, t in treeXZ do
		local nT = (t[4] == "fol_tree_sapling") and 1 or 2
		for _ = 1, nT do
			local a, rr = rng2:NextNumber(0, 6.28), rng2:NextNumber(2.6, 4.2) * t[3]
			grassAt("fol_grass_tuft", t[1] + math.cos(a) * rr, t[2] + math.sin(a) * rr, rng2:NextNumber(0, 6.28), rng2:NextNumber(0.85, 1.15), "tree", false)
		end
	end
	say(("grass v2: path edges %d, lawn edges %d, tree bases %d"):format(nG.path, nG.edge, nG.tree))
	task.wait()

	-- 7. bush swap (same pivot / yaw / scale)
	local bf = pendFolder("FoliageBushesV1")
	local swapped = 0
	for _, gname in { "Bushes", "HideSpotBushes" } do
		local g = ROOT:FindFirstChild(gname)
		for _, it in (g and g:GetChildren() or {}) do
			if it:IsA("MeshPart") and it:GetAttribute("BushV2") == nil then
				local asset = it.Name:match("^(fol_bush_%a+)_Leaves$") or "fol_bush_round" -- HideSpot visuals are round bushes
				local old, new = templatesV1[asset][1], templates[asset][1]
				local s = it.Size.X / old.size.X
				local pivot = it.CFrame * Rpi:Inverse() * CFrame.new(-old.centre * s)
				local p = new.part:Clone()
				p.Name = it.Name
				p.Size = new.size * s
				p.CFrame = pivot * CFrame.new(new.centre * s) * Rpi
				for k, v in it:GetAttributes() do p:SetAttribute(k, v) end
				for _, tg in CS:GetTags(it) do CS:AddTag(p, tg) end
				p.CastShadow = it.CastShadow
				p:SetAttribute("BushV2", true)
				p.Parent = g
				it.Parent = bf
				swapped += 1
				pcount.tris += TRIS[asset] - (asset == "fol_bush_round" and 406 or 270)
			end
		end
	end
	say("bush swap: " .. swapped .. " bushes -> v2 meshes (v1 parts in PendingAssets.FoliageBushesV1)")

	local parts = {}
	for k, v in pcount.parts do table.insert(parts, k .. "=" .. v) end
	table.sort(parts)
	say("park placed: " .. table.concat(parts, ", "))
	say(("park added instances ~%d, LOD0 tris +%d"):format(pcount.instances, pcount.tris))
end

---------------------------------------------------------------------------------------------- run
local CHS = game:GetService("ChangeHistoryService")
local rec = CHS:TryBeginRecording("PlaceFoliage " .. MODE .. " " .. STEP)
if STEP == "revert_sky" then
	revertSky()
elseif STEP == "park" then
	assert(MODE == "gameplay", "STEP park is gameplay-only")
	ROOT = workspace.StaticGeometry:FindFirstChild("Foliage")
	assert(ROOT, "run STEP foliage first")
	assert(not ROOT:FindFirstChild("ParkGround"), "already placed: Foliage.ParkGround exists")
	buildTemplates()
	parkPolish()
else
	if STEP == "all" or STEP == "sky" then applySky() end
	if STEP == "all" or STEP == "foliage" then
		buildTemplates()
		if MODE == "showroom" then
			ROOT = workspace
			showroom()
		else
			assert(not workspace.StaticGeometry:FindFirstChild("Foliage"), "already placed: StaticGeometry.Foliage exists")
			ROOT = folder(workspace.StaticGeometry, "Foliage")
			townLayout()
			keepClearPass()
			ambient()
			workspace.GlobalWind = Vector3.new(3, 0, 2)
			say("Workspace.GlobalWind = (3, 0, 2)")
			-- lively lawn: TownGround / HubGround to the Grass material (old values kept as attributes)
			for _, gnd in { workspace.StaticGeometry.Crumbton:FindFirstChild("TownGround"), workspace.StaticGeometry.TheHollow:FindFirstChild("HubGround") } do
				if gnd and not gnd:GetAttribute("PreFoliageMaterial") then
					gnd:SetAttribute("PreFoliageMaterial", gnd.Material.Name); gnd:SetAttribute("PreFoliageColor", gnd.Color)
					gnd.Material = Enum.Material.Grass; gnd.Color = Color3.fromRGB(104, 168, 74)
				end
			end
		end
		local parts = {}
		for k, v in placed.count do table.insert(parts, k .. "=" .. v) end
		table.sort(parts)
		say("placed: " .. table.concat(parts, ", "))
		say(("added instances %d, colliders %d, sway parts %d, LOD0 tris %d"):format(placed.instances, placed.colliders, placed.sway, placed.tris))
	end
end
if rec then CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit) end
return table.concat(log, "\n")
