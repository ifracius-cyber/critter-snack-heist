--!nocheck
-- ImportShippingProps (owner OK 2026-12-20 "Looks good!"): 12 packing mini-game props from
-- Assets/blender/auctioneer/build_shipping_props.py -> export_propset_roblox.py (palette atlas, LOD1 0.35).
-- Group 6338302: Model 128493512279808 (LOD0), Model 95685772021298 (LOD1), palette Image 132773549197342 tex_ship_props_palette (sRGB; the first upload 98846289555639 held linear colours and showed too dark).
-- Templates: ReplicatedStorage.Stream.Shipping.<name> = Hitbox Part (mesh bounds, PrimaryPart, pivot at the bottom
-- centre, invisible, no collision) + "Mesh" MeshPart (palette, RenderFidelity Automatic, front -Z).
-- LOD1 MeshParts -> ReplicatedStorage.Stream.ShippingLOD1.<name>. Nothing is placed in the world.
-- Attributes: PackingStep (Pad/Tape/Label/Deliver), PaddingLevel (Basic/Standard/Extra) to match OrderService.
-- *_fill and ship_tape_seal are made for a 1-stud box opening/width: scale them to the box.
-- Re-run safe: old folders are parked in ServerStorage.PendingAssets.ShippingProps_<time>.
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

local LOD0, LOD1, PALETTE = 128493512279808, 95685772021298, "rbxassetid://132773549197342"
local META = {
	ship_paper_wad = { "Pad", "Basic" },
	ship_paper_fill = { "Pad", "Basic" },
	ship_bubble_roll = { "Pad", "Standard" },
	ship_bubble_wrap = { "Pad", "Standard" },
	ship_peanuts_carton = { "Pad", "Extra" },
	ship_peanut_fill = { "Pad", "Extra" },
	ship_tape_gun = { "Tape" },
	ship_tape_roll = { "Tape" },
	ship_tape_seal = { "Tape" },
	ship_label = { "Label" },
	ship_label_printer = { "Label" },
	ship_dropoff_bin = { "Deliver" },
}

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
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"
pend.Parent = SS
local park = Instance.new("Folder")
park.Name = "ShippingProps_" .. os.time()
for _, n in { "Shipping", "ShippingLOD1" } do
	local o = stream:FindFirstChild(n)
	if o then
		o.Parent = park
	end
end
local tpl = Instance.new("Folder")
tpl.Name = "Shipping"
local lodF = Instance.new("Folder")
lodF.Name = "ShippingLOD1"

local hi, hiModel = meshes(LOD0)
local lo, loModel = meshes(LOD1)
local report = {}
for name, meta in META do
	local src = hi[name]
	if not src then
		table.insert(report, name .. " MISSING")
		continue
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
	local size = mp.Size
	local hb = Instance.new("Part")
	hb.Name = "Hitbox"
	hb.Size = Vector3.new(math.max(size.X, 0.05), math.max(size.Y, 0.05), math.max(size.Z, 0.05))
	hb.CFrame = CFrame.new(mp.Position.X, hb.Size.Y / 2, mp.Position.Z)
	hb.Transparency = 1
	hb.Anchored, hb.CanCollide, hb.CanQuery, hb.CanTouch = true, false, true, false
	hb.Parent = model
	model.PrimaryPart = hb
	hb.PivotOffset = CFrame.new(0, -hb.Size.Y / 2, 0)
	model:SetAttribute("PackingStep", meta[1])
	if meta[2] then
		model:SetAttribute("PaddingLevel", meta[2])
	end
	model:SetAttribute("BlenderProp", true)
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model.Parent = tpl
	local bottom = mp.Position.Y - size.Y / 2
	table.insert(report, string.format("%s size=%.2f,%.2f,%.2f bottom=%.3f", name, size.X, size.Y, size.Z, bottom))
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
hiModel:Destroy()
loModel:Destroy()
tpl.Parent = stream
lodF.Parent = stream
if #park:GetChildren() > 0 then
	park.Parent = pend
else
	park:Destroy()
end
table.sort(report)
return table.concat(report, "\n")
