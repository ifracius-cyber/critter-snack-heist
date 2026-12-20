-- ImportGearTiers (owner OK 2026-12-20 "OK!"): builds the 12 streaming gear tier models for the build system.
-- Blender: Assets/blender/auctioneer/build_gear_tiers.py -> export_gear_tiers_roblox.py (palette atlas, LOD1 0.35).
-- Group 6338302 assets: Model 92507834505976 (LOD0), Model 119269188280861 (LOD1), palette Image 138982535730634.
-- Same structure as furniture pack 1: ReplicatedStorage.Furniture.<model> = Hitbox Part (catalog size, PrimaryPart,
-- PivotOffset at the bottom) + "Mesh" MeshPart (palette TextureID, RenderFidelity Automatic, turned 180 so the
-- front faces -Z) + PointLights on the light gear. LOD1 MeshParts go to ReplicatedStorage.FurnitureLOD1.<model>.
-- Re-run safe: an existing model with the same name is parked in ServerStorage.PendingAssets.GearTiers_<time>.
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

local LOD0, LOD1, PALETTE = 92507834505976, 119269188280861, "rbxassetid://138982535730634"
local SIZES = {
	furn_gear_phone_tripod = Vector3.new(1.5, 4.5, 1.5),
	furn_gear_webcam = Vector3.new(0.9, 0.8, 0.6),
	furn_gear_dslr_tripod = Vector3.new(2, 5, 2),
	furn_gear_ring_light = Vector3.new(1.5, 5, 1.5),
	furn_gear_softbox = Vector3.new(2.5, 6, 2),
	furn_gear_rgb_tubes = Vector3.new(2.5, 5.5, 1.5),
	furn_gear_headset = Vector3.new(0.9, 1.1, 0.7),
	furn_gear_usb_mic = Vector3.new(0.6, 1.2, 0.6),
	furn_gear_boom_mic = Vector3.new(1.2, 2.4, 2.0),
	furn_gear_single_monitor = Vector3.new(2.4, 1.8, 0.8),
	furn_gear_dual_monitor = Vector3.new(4, 2, 1),
	furn_gear_triple_monitor = Vector3.new(6, 2.2, 1.6),
}
-- lights: offset from the model's bottom-centre pivot (Roblox axes, front = -Z), colour, brightness, range
local LIGHTS = {
	furn_gear_ring_light = { { Vector3.new(0, 4.32, -0.1), Color3.fromRGB(255, 244, 225), 1.4, 10 } },
	furn_gear_softbox = { { Vector3.new(0, 4.0, -0.7), Color3.fromRGB(255, 250, 236), 1.6, 12 } },
	furn_gear_rgb_tubes = {
		{ Vector3.new(0.9, 3.0, -0.1), Color3.fromRGB(255, 79, 216), 1.2, 9 },
		{ Vector3.new(-0.9, 3.0, -0.1), Color3.fromRGB(63, 224, 255), 1.2, 9 },
	},
}

-- these three were modeled with their working face toward +Y in Blender; all gear must face -Z (the streamer)
local FACES_PLUS_Y = { furn_gear_ring_light = true, furn_gear_softbox = true, furn_gear_webcam = true }

local function meshes(id)
	local m = IS:LoadAsset(id)
	local t = {}
	for _, d in m:GetDescendants() do
		if d:IsA("MeshPart") then
			t[(d.Name:gsub("_LOD1$", ""))] = d
		end
	end
	return t, m
end

local hi, hiModel = meshes(LOD0)
local lo, loModel = meshes(LOD1)
local furn = RS:WaitForChild("Furniture")
local lodFolder = RS:FindFirstChild("FurnitureLOD1")
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"
pend.Parent = SS
local park = Instance.new("Folder")
park.Name = "GearTiers_" .. os.time()

local report = {}
for name, size in SIZES do
	local src = hi[name]
	if not src then
		table.insert(report, name .. " MISSING")
		continue
	end
	local old = furn:FindFirstChild(name)
	if old then
		old.Parent = park
	end
	local model = Instance.new("Model")
	model.Name = name
	local hb = Instance.new("Part")
	hb.Name = "Hitbox"
	hb.Size = size
	hb.CFrame = CFrame.new(0, size.Y / 2, 0)
	hb.Transparency = 1
	hb.Anchored = true
	hb.CanCollide = true
	hb.CanQuery = true
	hb.Parent = model
	local mp = src:Clone()
	mp.Name = "Mesh"
	local p = src.Position
	-- FACES_PLUS_Y pieces were modeled facing +Y, so they skip the 180 turn; the softbox mesh is also re-centred in Z
	if FACES_PLUS_Y[name] then
		mp.CFrame = CFrame.new(p.X, p.Y, if name == "furn_gear_softbox" then 0 else p.Z)
	else
		mp.CFrame = CFrame.new(-p.X, p.Y, -p.Z) * CFrame.Angles(0, math.pi, 0)
	end
	mp.TextureID = PALETTE
	mp.Material = Enum.Material.SmoothPlastic
	mp.RenderFidelity = Enum.RenderFidelity.Automatic
	mp.Anchored = true
	mp.CanCollide = false
	mp.CanQuery = false
	mp.CanTouch = false
	mp.CastShadow = true
	mp.Parent = model
	for _, L in LIGHTS[name] or {} do
		local a = Instance.new("Attachment")
		a.Parent = mp
		a.WorldPosition = L[1]
		local pl = Instance.new("PointLight")
		pl.Color, pl.Brightness, pl.Range, pl.Shadows = L[2], L[3], L[4], false
		pl.Parent = a
	end
	model.PrimaryPart = hb
	hb.PivotOffset = CFrame.new(0, -size.Y / 2, 0)
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model.Parent = furn
	-- checks: mesh bottom on the floor, mesh inside the hitbox
	local bottom = mp.Position.Y - mp.Size.Y / 2
	local inside = mp.Size.X <= size.X + 1e-3 and mp.Size.Y <= size.Y + 1e-3 and mp.Size.Z <= size.Z + 1e-3
		and math.abs(mp.Position.X) + mp.Size.X / 2 <= size.X / 2 + 1e-3
		and math.abs(mp.Position.Z) + mp.Size.Z / 2 <= size.Z / 2 + 1e-3
	table.insert(report, string.format("%s bottom=%.3f inside=%s", name, bottom, tostring(inside)))
	if lodFolder and lo[name] then
		local o = lodFolder:FindFirstChild(name)
		if o then
			o.Parent = park
		end
		local l = lo[name]:Clone()
		l.Name = name
		l.TextureID = PALETTE
		l.CFrame = mp.CFrame
		l.RenderFidelity = Enum.RenderFidelity.Automatic
		l.Anchored, l.CanCollide, l.CanQuery, l.CanTouch = true, false, false, false
		l.Parent = lodFolder
	end
end
hiModel:Destroy()
loModel:Destroy()
if #park:GetChildren() > 0 then
	park.Parent = pend
else
	park:Destroy()
end
table.sort(report)
return table.concat(report, "\n")
