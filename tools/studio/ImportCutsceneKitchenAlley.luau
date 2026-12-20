--!nocheck
-- ImportCutsceneKitchenAlley (owner OK 2026-12-20): the 8 Blender props from
-- Assets/blender/auctioneer/build_cutscene_restaurant.py -> export_propset_roblox.py (palette atlas, LOD1 0.35).
-- Group 6338302: Model 119637132390901 (LOD0), Model 74253920060136 (LOD1), palette Image 81627892023500.
-- 1) Templates in ServerStorage.AssetLibrary.CutsceneProps (+ CutscenePropsLOD1): Hitbox + "Mesh", pivot at the bottom.
-- 2) Swaps them into the intro's hidden sets (ReplicatedStorage.Intro.Sets.Kitchen / Alley, set-local coords, floor y=0):
--    the part-built oven, counter, wall shelf, back door, pendant lamps, dumpster and alley lamp are parked in
--    ServerStorage.PendingAssets.CutsceneSets_<time> and replaced. Lamps get a SpotLight (owner lights rule).
-- Re-run safe: Blender props placed earlier (attribute BlenderProp) are parked before placing again.
local IS = game:GetService("InsertService")
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")

local LOD0, LOD1, PALETTE = 119637132390901, 74253920060136, "rbxassetid://81627892023500"
local SIZES = {
	rest_pizza_oven = Vector3.new(6, 6, 4.6), rest_prep_counter = Vector3.new(7, 3.6, 2.8),
	rest_wall_shelf = Vector3.new(5, 3.2, 1.4), rest_pendant_lamp = Vector3.new(1.8, 3, 1.8),
	rest_back_door = Vector3.new(4.6, 8.4, 0.5), alley_dumpster = Vector3.new(6.6, 4.8, 3.8),
	alley_trash_bags = Vector3.new(3.4, 2.0, 2.6), alley_wall_lamp = Vector3.new(1.2, 1.5, 1.4),
}
local WARM = Color3.fromRGB(255, 214, 160)
-- { offset from the bottom-centre pivot, kind, colour, brightness, range }
local LIGHTS = {
	rest_pendant_lamp = { { Vector3.new(0, 0.2, 0), "spot", WARM, 2, 18 }, { Vector3.new(0, 0.3, 0), "point", WARM, 0.6, 10 } },
	alley_wall_lamp = { { Vector3.new(0, 0.4, -0.1), "spot", Color3.fromRGB(255, 200, 130), 2.2, 20 }, { Vector3.new(0, 0.7, -0.1), "point", Color3.fromRGB(255, 190, 120), 0.8, 14 } },
	rest_pizza_oven = { { Vector3.new(0, 3.0, -2.6), "point", Color3.fromRGB(255, 140, 60), 1.5, 12 } },
}

local function meshes(id)
	local m = IS:LoadAsset(id)
	local t = {}
	for _, d in m:GetDescendants() do
		if d:IsA("MeshPart") then t[(d.Name:gsub("_LOD1$", ""))] = d end
	end
	return t, m
end

local lib = SS.AssetLibrary
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"; pend.Parent = SS
local park = Instance.new("Folder"); park.Name = "CutsceneSets_" .. os.time()
for _, n in { "CutsceneProps", "CutscenePropsLOD1" } do
	local o = lib:FindFirstChild(n); if o then o.Parent = park end
end
local tpl = Instance.new("Folder"); tpl.Name = "CutsceneProps"; tpl.Parent = lib
local lodF = Instance.new("Folder"); lodF.Name = "CutscenePropsLOD1"; lodF.Parent = lib

local hi, hiModel = meshes(LOD0)
local lo, loModel = meshes(LOD1)
local report = {}
for name, size in SIZES do
	local src = hi[name]
	if not src then table.insert(report, name .. " MISSING"); continue end
	local model = Instance.new("Model"); model.Name = name
	local hb = Instance.new("Part")
	hb.Name = "Hitbox"; hb.Size = size; hb.CFrame = CFrame.new(0, size.Y / 2, 0)
	hb.Transparency = 1; hb.Anchored = true; hb.CanCollide = false; hb.CanQuery = false; hb.CanTouch = false
	hb.Parent = model
	local mp = src:Clone(); mp.Name = "Mesh"
	local p = src.Position
	mp.CFrame = CFrame.new(-p.X, p.Y, -p.Z) * CFrame.Angles(0, math.pi, 0)
	mp.TextureID = PALETTE; mp.Material = Enum.Material.SmoothPlastic
	mp.RenderFidelity = Enum.RenderFidelity.Automatic
	mp.Anchored = true; mp.CanCollide = false; mp.CanQuery = false; mp.CanTouch = false
	mp.Parent = model
	for _, L in LIGHTS[name] or {} do
		local a = Instance.new("Attachment"); a.Name = "FixtureSpotAtt"; a.Parent = mp
		a.WorldCFrame = CFrame.new(L[1])
		local l
		if L[2] == "spot" then
			l = Instance.new("SpotLight"); l.Face = Enum.NormalId.Bottom; l.Angle = 110; l.Shadows = true; l.Name = "FixtureSpot"
		else
			l = Instance.new("PointLight"); l.Shadows = false; l.Name = "Glow"
		end
		l.Color, l.Brightness, l.Range = L[3], L[4], L[5]
		l:SetAttribute("CullDist", 90)
		CS:AddTag(l, "CullLight")
		l.Parent = a
	end
	model.PrimaryPart = hb
	hb.PivotOffset = CFrame.new(0, -size.Y / 2, 0)
	model.Parent = tpl
	local bottom = mp.Position.Y - mp.Size.Y / 2
	table.insert(report, string.format("%s bottom=%.3f mesh=%s", name, bottom, tostring(mp.Size)))
	if lo[name] then
		local l = lo[name]:Clone(); l.Name = name; l.TextureID = PALETTE; l.CFrame = mp.CFrame
		l.RenderFidelity = Enum.RenderFidelity.Automatic
		l.Anchored, l.CanCollide, l.CanQuery, l.CanTouch = true, false, false, false
		l.Parent = lodF
	end
end
hiModel:Destroy(); loModel:Destroy()

-- ------------------------------------------------------------------ swap into the intro sets
local sets = game.ReplicatedStorage.Intro.Sets
local function parkNamed(set, names)
	local f = Instance.new("Folder"); f.Name = set.Name; f.Parent = park
	local lookup = {}
	for _, n in names do lookup[n] = true end
	local n = 0
	for _, c in set:GetChildren() do
		if lookup[c.Name] then c.Parent = f; n += 1 end
	end
	return n
end
local function put(set, name, x, y, z, yaw, label)
	local m = tpl[name]:Clone()
	m.Name = label
	m:PivotTo(CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(yaw), 0))
	m:SetAttribute("BlenderProp", true)
	m.Parent = set
	return m
end
local function clearOld(set)
	local f = Instance.new("Folder"); f.Name = set.Name .. "_BlenderProps"; f.Parent = park
	for _, c in set:GetChildren() do
		if c:IsA("Model") and c:GetAttribute("BlenderProp") then c.Parent = f end
	end
end

-- Kitchen (floor y=0, back wall inner face z=-26, right wall x=15, left wall x=-15, ceiling bottom y=13.55)
local K = sets.Kitchen
clearOld(K)
local nk = parkNamed(K, { "Oven", "OvenHood", "OvenMouth", "Fire", "BakePizza", "Flue", "Counter", "CLeg", "Lower",
	"Dough", "Flour", "Tray", "Food", "Cheese", "Shelf", "Can", "BoxStack", "Tub", "DoorFrame", "Door", "DoorGlass",
	"DoorBar", "Cord", "Shade", "Shade2", "Bulb" })
put(K, "rest_pizza_oven", -12.2, 0, -11, -90, "PizzaOven") -- mouth faces +X into the room
for i, z in { -10.5, -3.5, 3.5 } do
	put(K, "rest_prep_counter", 15 - 1.4, 0, z, 90, "PrepCounter" .. i) -- front faces -X
end
put(K, "rest_wall_shelf", -3.5, 3.6, -26 + 0.7, 180, "WallShelf")
put(K, "rest_back_door", 6.6, 0, -26 + 0.25, 180, "BackDoor")
for i, xz in { { -5.5, -12 }, { 3.5, -11 }, { 9.0, -3 } } do
	put(K, "rest_pendant_lamp", xz[1], 13.55 - 3, xz[2], 0, "PendantLamp" .. i)
end

-- Alley (ground y=0, back wall face z=-6.0 for x -30..5)
local Al = sets.Alley
clearOld(Al)
local na = parkNamed(Al, { "Bin", "BinRim", "BinRib", "BinLid", "Wheel", "Lamp", "LampCap", "DoorFrame", "Door", "DoorGlass", "PushBar" })
put(Al, "alley_dumpster", 14, 0, -3.5, 180, "Dumpster")
put(Al, "alley_trash_bags", 8.6, 0, -4.2, 160, "TrashBags")
put(Al, "rest_back_door", -5.8, 0, -6.0 + 0.25, 180, "BackDoor")
put(Al, "alley_wall_lamp", -4.2, 9.6, -6.0 + 0.7, 180, "WallLamp")

if #park:GetChildren() > 0 then park.Parent = pend else park:Destroy() end
table.sort(report)
return table.concat(report, "\n") .. string.format("\nparked kitchen=%d alley=%d", nk, na)
