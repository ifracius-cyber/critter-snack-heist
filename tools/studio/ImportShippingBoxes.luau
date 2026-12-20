--!nocheck
-- ImportShippingBoxes (owner OK 2026-12-20 "Ok!"): Small + Medium regular slotted cartons, open and closed, from
-- Assets/blender/auctioneer/build_shipping_props.py (--only=ship_box_*) -> export_propset_roblox.py (LOD1 0.35).
-- Group 6338302: Model 92051274403499 src_ship_boxes (LOD0), Model 124438419689796 src_ship_boxes_lod1,
-- palette Image 96852173634036 tex_ship_boxes_palette (sRGB, export_propset_roblox.py --srgb).
-- Adds ship_box_{small,medium}_{open,closed} to ReplicatedStorage.Stream.Shipping (same structure as
-- ImportShippingProps: Hitbox PrimaryPart at the bottom centre + "Mesh") and LOD1 to Stream.ShippingLOD1.
-- Attributes: PackingStep "Box", BoxSize "Small"/"Medium", BoxState "Open"/"Closed", BlenderProp.
-- The open box's Hitbox covers the opened flaps; "Inner" (an invisible Part) is the box's carton body for fills.
-- No Large box: the existing 3.4 x 2.6 x 3 Studio CardboardBox stays the big size (owner).
-- Re-run safe: only these four names are replaced; old copies go to ServerStorage.PendingAssets.ShippingBoxes_<time>.
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

local LOD0, LOD1, PALETTE = 92051274403499, 124438419689796, "rbxassetid://96852173634036"
-- carton body (Roblox X width, Y height, Z depth) for each size, from BOX_SIZES in the Blender script
local BODY = { small = Vector3.new(1.8, 1.4, 1.5), medium = Vector3.new(2.6, 2.0, 2.2) }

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

local stream = RS:FindFirstChild("Stream") or Instance.new("Folder")
stream.Name = "Stream"
stream.Parent = RS
local function folder(name)
	local f = stream:FindFirstChild(name) or Instance.new("Folder")
	f.Name = name
	f.Parent = stream
	return f
end
local tpl, lodF = folder("Shipping"), folder("ShippingLOD1")
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"
pend.Parent = SS
local park = Instance.new("Folder")
park.Name = "ShippingBoxes_" .. os.time()

local hi, hiModel = meshes(LOD0)
local lo, loModel = meshes(LOD1)
local report = {}
for size, body in BODY do
	for _, state in { "closed", "open" } do
		local name = string.format("ship_box_%s_%s", size, state)
		local src = hi[name]
		if not src then
			table.insert(report, name .. " MISSING")
			continue
		end
		for _, f in { tpl, lodF } do
			local old = f:FindFirstChild(name)
			if old then
				old.Parent = park
			end
		end
		local model = Instance.new("Model")
		model.Name = name
		local mp = src:Clone()
		mp.Name = "Mesh"
		local p = src.Position
		mp.CFrame = CFrame.new(-p.X, p.Y, -p.Z) * CFrame.Angles(0, math.pi, 0)
		mp.TextureID = PALETTE
		mp.Material = Enum.Material.SmoothPlastic
		mp.RenderFidelity = Enum.RenderFidelity.Automatic
		mp.Anchored, mp.CanCollide, mp.CanQuery, mp.CanTouch = true, false, false, false
		mp.CastShadow = true
		mp.Parent = model
		local hb = Instance.new("Part")
		hb.Name = "Hitbox"
		hb.Size = mp.Size
		hb.CFrame = CFrame.new(mp.Position.X, mp.Size.Y / 2, mp.Position.Z)
		hb.Transparency = 1
		hb.Anchored, hb.CanCollide, hb.CanQuery, hb.CanTouch = true, false, true, false
		hb.Parent = model
		if state == "open" then
			local inner = Instance.new("Part")
			inner.Name = "Inner"
			inner.Size = body
			inner.CFrame = CFrame.new(0, body.Y / 2, 0)
			inner.Transparency = 1
			inner.Anchored, inner.CanCollide, inner.CanQuery, inner.CanTouch = true, false, false, false
			inner.Parent = model
		end
		model.PrimaryPart = hb
		hb.PivotOffset = CFrame.new(0, -hb.Size.Y / 2, 0)
		model:SetAttribute("PackingStep", "Box")
		model:SetAttribute("BoxSize", size == "small" and "Small" or "Medium")
		model:SetAttribute("BoxState", state == "open" and "Open" or "Closed")
		model:SetAttribute("BlenderProp", true)
		model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
		model.Parent = tpl
		local s = mp.Size
		table.insert(report, string.format("%s size=%.2f,%.2f,%.2f bottom=%.3f", name, s.X, s.Y, s.Z,
			mp.Position.Y - s.Y / 2))
		if lo[name] then
			local l = lo[name]:Clone()
			l.Name = name
			l.TextureID = PALETTE
			l.CFrame = mp.CFrame
			l.RenderFidelity = Enum.RenderFidelity.Automatic
			l.Anchored, l.CanCollide, l.CanQuery, l.CanTouch = true, false, false, false
			l.Parent = lodF
		end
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
