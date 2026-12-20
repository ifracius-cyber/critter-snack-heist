-- ImportFurniturePack2 (owner OK 2026-12-20 "OK!"; bed sent back for a fix, so it is not in this upload).
-- Blender: Assets/blender/auctioneer/build_furniture_pack2.py -> export_furniture_pack2_roblox.py --skip furn_bed_double --tag _set7
-- Group 6338302 assets: Model 140504866499668 (src_furn_pack2_set7), LOD1 Model 127171471815829
-- (src_furn_pack2_set7_lod1), palette Image 133716564975293 (tex_furn_pack2_palette).
-- Builds ReplicatedStorage.Furniture.<model> like pack 1: Hitbox Part (catalog size, PrimaryPart, PivotOffset at the
-- bottom) + "Mesh" MeshPart (palette, RenderFidelity Automatic, turned 180 so the front faces -Z) + "Glass" MeshPart
-- (Material Glass, see-through) + "Neon" MeshPart (Material Neon) + Surface part on the bookshelf + FixtureSpot
-- SpotLights / PointLights tagged CullLight with CullDist (LightCuller turns them off far away). LOD1 main meshes go to
-- ReplicatedStorage.FurnitureLOD1.<model>. Re-run safe: old models are parked in ServerStorage.PendingAssets.FurnPack2_<time>.
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")

local LOD0, LOD1, PALETTE = 140504866499668, 127171471815829, "rbxassetid://133716564975293"
local SIZES = {
	furn_cc_display_cabinet = Vector3.new(4, 6.5, 1.75),
	furn_cc_trophy_pedestal = Vector3.new(1.75, 4.5, 1.75),
	furn_cc_grail_frame = Vector3.new(4, 2.5, 0.35),
	furn_cc_lounge_chair = Vector3.new(3, 3.75, 3),
	furn_cc_neon_sign = Vector3.new(4, 1.5, 0.25),
	furn_seat_couch = Vector3.new(7, 3.5, 3.25),
	furn_store_bookshelf = Vector3.new(4, 6.5, 1.5),
}
local SURFACE_TOP = { furn_store_bookshelf = 6.5 }
-- lights: { kind, offset from the bottom-centre pivot (Roblox axes, front = -Z), colour, brightness, range, face, angle }
local LIGHTS = {
	furn_cc_display_cabinet = {
		{ "spot", Vector3.new(0, 5.5, -0.45), Color3.fromRGB(255, 231, 168), 2.2, 9, Enum.NormalId.Bottom, 75 },
	},
	furn_cc_trophy_pedestal = {
		{ "spot", Vector3.new(0, 4.35, -0.15), Color3.fromRGB(255, 244, 214), 1.8, 6, Enum.NormalId.Bottom, 45 },
	},
	furn_cc_grail_frame = {
		{ "spot", Vector3.new(0, 2.28, -0.3), Color3.fromRGB(255, 231, 168), 1.5, 6, Enum.NormalId.Bottom, 80 },
	},
	furn_cc_neon_sign = {
		{ "point", Vector3.new(0, 0.75, -0.4), Color3.fromRGB(255, 201, 74), 1.0, 8 },
		{ "spot", Vector3.new(0, 0.75, -0.2), Color3.fromRGB(255, 201, 74), 1.2, 9, Enum.NormalId.Front, 130 },
	},
}
local CULL = 70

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

local function place(src, model, name)
	local mp = src:Clone()
	mp.Name = name
	local p = src.Position
	mp.CFrame = CFrame.new(-p.X, p.Y, -p.Z) * CFrame.Angles(0, math.pi, 0)
	mp.RenderFidelity = Enum.RenderFidelity.Automatic
	mp.Anchored, mp.CanCollide, mp.CanQuery, mp.CanTouch = true, false, false, false
	mp.Parent = model
	return mp
end

local hi, hiModel = meshes(LOD0)
local lo, loModel = meshes(LOD1)
local furn = RS:WaitForChild("Furniture")
local lodFolder = RS:FindFirstChild("FurnitureLOD1")
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"
pend.Parent = SS
local park = Instance.new("Folder")
park.Name = "FurnPack2_" .. os.time()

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
	hb.Anchored, hb.CanCollide, hb.CanQuery = true, true, true
	hb.Parent = model

	local mp = place(src, model, "Mesh")
	mp.TextureID = PALETTE
	mp.Material = Enum.Material.SmoothPlastic
	mp.CastShadow = true

	local g = hi[name .. "__glass"]
	if g then
		local gp = place(g, model, "Glass")
		gp.TextureID = ""
		gp.Material = Enum.Material.Glass
		gp.Color = Color3.fromRGB(214, 238, 255)
		gp.Transparency = 0.6
		gp.CastShadow = false
	end
	local n = hi[name .. "__neon"]
	if n then
		local np = place(n, model, "Neon")
		np.TextureID = PALETTE
		np.Material = Enum.Material.Neon
		np.CastShadow = false
	end

	local top = SURFACE_TOP[name]
	if top then
		local sf = Instance.new("Part")
		sf.Name = "Surface"
		sf.Size = Vector3.new(size.X - 0.1, 0.05, size.Z - 0.1)
		sf.CFrame = CFrame.new(0, top - 0.025, 0)
		sf.Transparency = 1
		sf.Anchored, sf.CanCollide, sf.CanQuery, sf.CanTouch = true, false, true, false
		sf.Parent = model
	end

	for _, L in LIGHTS[name] or {} do
		local a = Instance.new("Attachment")
		a.Name = "FixtureSpotAtt"
		a.Parent = hb
		a.WorldPosition = L[2]
		local light
		if L[1] == "spot" then
			light = Instance.new("SpotLight")
			light.Name = "FixtureSpot"
			light.Face = L[6]
			light.Angle = L[7]
		else
			light = Instance.new("PointLight")
		end
		light.Color, light.Brightness, light.Range, light.Shadows = L[3], L[4], L[5], false
		light:SetAttribute("CullDist", CULL)
		CS:AddTag(light, "CullLight")
		light.Parent = a
	end

	model.PrimaryPart = hb
	hb.PivotOffset = CFrame.new(0, -size.Y / 2, 0)
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model.Parent = furn

	-- checks: every mesh part inside the hitbox, bottom on the floor
	local ok = true
	for _, part in model:GetChildren() do
		if part:IsA("MeshPart") then
			local c, s = part.Position, part.Size
			if c.Y - s.Y / 2 < -1e-2 or c.Y + s.Y / 2 > size.Y + 1e-2 or math.abs(c.X) + s.X / 2 > size.X / 2 + 1e-2
				or math.abs(c.Z) + s.Z / 2 > size.Z / 2 + 1e-2 then
				ok = false
			end
		end
	end
	table.insert(report, string.format("%s bottom=%.3f inside=%s parts=%d", name, mp.Position.Y - mp.Size.Y / 2,
		tostring(ok), #model:GetChildren()))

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
-- Bed (owner OK 2026-12-20 21:28 UTC on the v2 bedding fix): exported separately with
--   export_furniture_pack2_roblox.py --skip <the other 7> --tag _bed
-- Model 123855626312203 (src_furn_pack2_bed), LOD1 99207829848561, palette Image 132907140243909.
-- Built in Studio the same way as above (Hitbox 5.5x3.5x7.5 + Mesh, no lights), catalog id bed_double.
