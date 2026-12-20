--!nocheck
-- ImportHomeProps (owner OK 2026-12-20 "All the models look good"): 15 starter-house props from
-- Assets/blender/auctioneer/build_home_props.py -> export_propset_roblox.py (palette atlas, LOD1 0.35).
-- Group 6338302: Model 84365593215360 (LOD0), Model 95334902150868 (LOD1), palette Image 102242011503482.
-- 1) Templates: ServerStorage.AssetLibrary.HomeProps.<name> = Hitbox Part (catalog size, PrimaryPart, pivot at
--    the bottom) + "Mesh" MeshPart (palette, RenderFidelity Automatic, front -Z). LOD1 -> AssetLibrary.HomePropsLOD1.
--    Lamps get a warm SpotLight pointing down plus a soft PointLight (owner lights rule), tagged CullLight.
-- 2) Furnishes the StarterHouse template (v2 layout) in House.Interior: player bedroom + living room.
--    Placements are checked for overlaps between props and against the house walls.
-- Re-run safe: old templates/Interior are parked in ServerStorage.PendingAssets.HomeProps_<time>.
local IS = game:GetService("InsertService")
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")

local LOD0, LOD1, PALETTE = 84365593215360, 95334902150868, "rbxassetid://102242011503482"
local SIZES = {
	home_bed_single = Vector3.new(4.6, 3.4, 8.2), home_nightstand = Vector3.new(2.0, 2.3, 1.8),
	home_table_lamp = Vector3.new(1.3, 2.0, 1.3), home_dresser = Vector3.new(4.2, 3.6, 2.0),
	home_backpack = Vector3.new(1.7, 2.1, 1.1), home_red_cap = Vector3.new(1.2, 0.65, 1.55),
	home_phone = Vector3.new(0.5, 0.07, 0.95), home_sofa = Vector3.new(7.6, 3.4, 3.3),
	home_armchair = Vector3.new(3.4, 3.5, 3.3), home_coffee_table = Vector3.new(4.2, 1.4, 2.4),
	home_bookshelf = Vector3.new(4.0, 7.0, 1.4), home_floor_lamp = Vector3.new(1.7, 6.6, 1.7),
	home_side_table = Vector3.new(1.7, 2.1, 1.7), home_tv_stand = Vector3.new(6.0, 5.2, 1.6),
	home_rug = Vector3.new(10, 0.08, 7),
}
-- { offset from the bottom-centre pivot, spot?, colour, brightness, range }
local WARM = Color3.fromRGB(255, 214, 160)
local LIGHTS = {
	home_table_lamp = { { Vector3.new(0, 1.1, 0), true, WARM, 1.6, 12 }, { Vector3.new(0, 1.3, 0), false, WARM, 0.6, 9 } },
	home_floor_lamp = { { Vector3.new(0, 5.25, 0), true, WARM, 1.8, 16 }, { Vector3.new(0, 5.5, 0), false, WARM, 0.7, 12 } },
	home_phone = { { Vector3.new(0, 0.25, 0), false, Color3.fromRGB(150, 200, 255), 0.5, 4 } },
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
local park = Instance.new("Folder"); park.Name = "HomeProps_" .. os.time()
for _, n in { "HomeProps", "HomePropsLOD1" } do
	local o = lib:FindFirstChild(n); if o then o.Parent = park end
end
local tplFolder = Instance.new("Folder"); tplFolder.Name = "HomeProps"; tplFolder.Parent = lib
local lodFolder = Instance.new("Folder"); lodFolder.Name = "HomePropsLOD1"; lodFolder.Parent = lib

local hi, hiModel = meshes(LOD0)
local lo, loModel = meshes(LOD1)
local report = {}
for name, size in SIZES do
	local src = hi[name]
	if not src then table.insert(report, name .. " MISSING"); continue end
	local model = Instance.new("Model"); model.Name = name
	local hb = Instance.new("Part")
	hb.Name = "Hitbox"; hb.Size = size; hb.CFrame = CFrame.new(0, size.Y / 2, 0)
	hb.Transparency = 1; hb.Anchored = true; hb.CanCollide = true; hb.CanQuery = true; hb.CanTouch = false
	hb.Parent = model
	local mp = src:Clone(); mp.Name = "Mesh"
	local p = src.Position
	mp.CFrame = CFrame.new(-p.X, p.Y, -p.Z) * CFrame.Angles(0, math.pi, 0)
	mp.TextureID = PALETTE; mp.Material = Enum.Material.SmoothPlastic
	mp.RenderFidelity = Enum.RenderFidelity.Automatic
	mp.Anchored = true; mp.CanCollide = false; mp.CanQuery = false; mp.CanTouch = false; mp.CastShadow = true
	mp.Parent = model
	for _, L in LIGHTS[name] or {} do
		local a = Instance.new("Attachment"); a.Name = "FixtureSpotAtt"; a.Parent = mp
		a.WorldCFrame = CFrame.new(L[1])
		local l
		if L[2] then
			l = Instance.new("SpotLight"); l.Face = Enum.NormalId.Bottom; l.Angle = 100; l.Shadows = true; l.Name = "FixtureSpot"
		else
			l = Instance.new("PointLight"); l.Shadows = false; l.Name = "Glow"
		end
		l.Color, l.Brightness, l.Range = L[3], L[4], L[5]
		l:SetAttribute("CullDist", 70)
		CS:AddTag(l, "CullLight")
		l.Parent = a
	end
	model.PrimaryPart = hb
	hb.PivotOffset = CFrame.new(0, -size.Y / 2, 0)
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model.Parent = tplFolder
	local bottom = mp.Position.Y - mp.Size.Y / 2
	local inside = mp.Size.X <= size.X + 1e-3 and mp.Size.Y <= size.Y + 1e-3 and mp.Size.Z <= size.Z + 1e-3
	table.insert(report, string.format("%s bottom=%.3f inside=%s top=%.2f", name, bottom, tostring(inside), bottom + mp.Size.Y))
	if lo[name] then
		local l = lo[name]:Clone(); l.Name = name; l.TextureID = PALETTE; l.CFrame = mp.CFrame
		l.RenderFidelity = Enum.RenderFidelity.Automatic
		l.Anchored, l.CanCollide, l.CanQuery, l.CanTouch = true, false, false, false
		l.Parent = lodFolder
	end
end
hiModel:Destroy(); loModel:Destroy()

-- ---------------------------------------------------------------- furnish the starter house (template space)
local T = lib.Plots.StarterHouse
local house = T.House
local old = house:FindFirstChild("Interior"); if old then old.Parent = park end
local interior = Instance.new("Model"); interior.Name = "Interior"; interior.Parent = house
local FLOOR = 3.05
local placed = {}
local function put(name, x, y, z, yawDeg, label)
	local m = tplFolder[name]:Clone()
	m.Name = label or name
	m:PivotTo(CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(yawDeg), 0))
	m.Parent = interior
	placed[m.Name] = m
	return m
end
local function topOf(m) local mp = m.Mesh return mp.Position.Y + mp.Size.Y / 2 end

-- Player bedroom (x -10..14, z -40..-16): bed head against the x -9.75 wall
put("home_bed_single", -9.75 + 4.1, FLOOR, -33, -90, "Bed")
local ns = put("home_nightstand", -9.75 + 0.9, FLOOR, -36.6, -90, "Nightstand")
put("home_table_lamp", -8.85, topOf(ns), -37.0, -90, "TableLamp")
put("home_phone", -8.75, topOf(ns), -35.95, -80, "Phone") -- beside the lamp, not under it
put("home_dresser", 10, FLOOR, -39 + 1.0, 180, "Dresser")
put("home_backpack", 1.2, FLOOR, -30.2, 160, "Backpack")
put("home_red_cap", -3.2, FLOOR + 1.93, -32.2, 30, "RedCap") -- on the blanket (raycast in a preview: blanket top 4.98 above floor 3.05)

-- Living room (x -40..-12, z -11..6); front door at x -20 stays clear
put("home_tv_stand", -33, FLOOR, -10.75 + 0.8, 180, "TVStand")
local rug = put("home_rug", -33, FLOOR, -4.7, 0, "Rug")
put("home_sofa", -33, FLOOR, 0.6, 0, "Sofa")
put("home_coffee_table", -33, topOf(rug), -4.6, 0, "CoffeeTable")
put("home_armchair", -25.8, FLOOR, -4.0, 90, "Armchair")
put("home_side_table", -38.1, FLOOR, 0.9, 0, "SideTable")
put("home_floor_lamp", -28.0, FLOOR, 1.4, 0, "FloorLamp")
put("home_bookshelf", -25.9, FLOOR, 5 - 0.7, 0, "Bookshelf")

-- checks: axis-aligned mesh boxes (shrunk 0.02) against each other and the house walls
local function aabb(mp)
	local m = Instance.new("Model"); local c = mp:Clone(); c.Parent = m
	local cf, s = m:GetBoundingBox(); m:Destroy(); return cf.Position, s
end
local function overlaps(a, sa, b, sb)
	local ha, hb = sa / 2 - Vector3.new(0.02, 0.02, 0.02), sb / 2 - Vector3.new(0.02, 0.02, 0.02)
	return math.abs(a.X - b.X) < ha.X + hb.X and math.abs(a.Y - b.Y) < ha.Y + hb.Y and math.abs(a.Z - b.Z) < ha.Z + hb.Z
end
local walls = {}
for _, d in house.Structure:GetChildren() do if d:IsA("BasePart") and d.Name == "Wall" then table.insert(walls, d) end end
local names = {}
for n in placed do table.insert(names, n) end
table.sort(names)
local bad = {}
for i, n in names do
	local a, sa = aabb(placed[n].Mesh)
	for _, w in walls do if overlaps(a, sa, w.Position, w.Size) then table.insert(bad, n .. " x wall@" .. tostring(w.Position)) end end
	for j = i + 1, #names do
		local b, sb = aabb(placed[names[j]].Mesh)
		if overlaps(a, sa, b, sb) then table.insert(bad, n .. " x " .. names[j]) end
	end
end
if #park:GetChildren() > 0 then park.Parent = pend else park:Destroy() end
table.sort(report)
return table.concat(report, "\n") .. "\nOVERLAPS: " .. (#bad == 0 and "none" or table.concat(bad, "; "))
