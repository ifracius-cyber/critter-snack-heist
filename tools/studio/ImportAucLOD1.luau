-- ImportAucLOD1 (Auctioneer LOD audit, 2026-12-20): brings in the LOD1 meshes that were exported with the approved
-- vehicles, products, shop interior and grading lab but never uploaded. Nothing placed in the world changes.
-- Uploaded (group 6338302, all Approved): sedan 107706245166686, scooter 95037510477824, bike 95213980123017,
-- sportscar 77056624184641, sportbike 104918837585520, products_cards 85439709842628, products_elec 111506844166565,
-- products_style 116138085162761, shop_interior 132878816428696, grading_lab 115718696576103.
-- Output (same convention as HomePropsLOD1 / FurnitureLOD1: one MeshPart per LOD0 mesh, CFrame = the LOD0 mesh's
-- CFrame in template space, LOD0's texture/material/colour/transparency, RenderFidelity Automatic, anchored, no collision):
--   ServerStorage.AssetLibrary.ShopKitLOD1.<prop>[_Glass]      ServerStorage.AssetLibrary.GradingKitLOD1.<prop>[_Glass]
--   ReplicatedStorage.Stream.ProductsLOD1.<id>  (one merged mesh per product, centred on the LOD0 parts' bounds)
--   ServerStorage.AssetLibrary.VehiclesLOD1.<Type>.<Skin>.<Part> (only the parts that were decimated; the rest are
--   already the same mesh at LOD0). Rerun in Edit: old LOD1 folders are parked in ServerStorage.PendingAssets.
local IS = game:GetService("InsertService")
local SS = game:GetService("ServerStorage")
local RS = game:GetService("ReplicatedStorage")

local VEH = { Sedan = 107706245166686, Scooter = 95037510477824, Bike = 95213980123017,
	SportsCar = 77056624184641, SportBike = 104918837585520 }
local PRODUCTS = { 85439709842628, 111506844166565, 116138085162761 }
local SHOP, GRADING = 132878816428696, 115718696576103

local lib = SS.AssetLibrary
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"; pend.Parent = SS
local park = Instance.new("Folder"); park.Name = "AucLOD1_" .. os.time()

local function fresh(parent, name)
	local o = parent:FindFirstChild(name)
	if o then o.Parent = park end
	local f = Instance.new("Folder"); f.Name = name; f.Parent = parent
	return f
end

local function load(id)
	local m = IS:LoadAsset(id)
	local t = {}
	for _, d in m:GetDescendants() do
		if d:IsA("MeshPart") then t[d.Name] = d end
	end
	return t, m
end

local function dress(l, src, name)
	l.Name = name
	l.TextureID = src.TextureID
	l.Material, l.Color, l.Transparency, l.Reflectance = src.Material, src.Color, src.Transparency, src.Reflectance
	l.CastShadow = src.CastShadow
	l.RenderFidelity = Enum.RenderFidelity.Automatic
	l.Anchored, l.CanCollide, l.CanQuery, l.CanTouch = true, false, false, false
	for _, c in l:GetChildren() do c:Destroy() end
end

local report = {}

-- shop + grading kits: LOD0 template = Model with "Main" (+ "Glass") MeshParts
local function kit(id, lodName, tplFolder)
	local out = fresh(lib, lodName)
	local lo, m = load(id)
	local n = 0
	for _, tpl in tplFolder:GetChildren() do
		for _, part in { "Main", "Glass" } do
			local src = tpl:FindFirstChild(part)
			local key = part == "Main" and (tpl.Name .. "_LOD1") or (tpl.Name .. "_Glass_LOD1")
			if src and src:IsA("MeshPart") and lo[key] then
				local l = lo[key]:Clone()
				dress(l, src, part == "Main" and tpl.Name or (tpl.Name .. "_Glass"))
				l.CFrame = src.CFrame
				l.Parent = out
				n += 1
			elseif src and src:IsA("MeshPart") then
				table.insert(report, lodName .. " missing " .. key)
			end
		end
	end
	m:Destroy()
	table.insert(report, lodName .. " " .. n)
end
kit(SHOP, "ShopKitLOD1", lib.ShopKit)
kit(GRADING, "GradingKitLOD1", lib.GradingKit)

-- products: LOD0 = Model with Main/Part2/Part3 MeshParts; LOD1 = one merged mesh
do
	local stream = RS.Stream
	local out = fresh(stream, "ProductsLOD1")
	local lo = {}
	local models = {}
	for _, id in PRODUCTS do
		local t, m = load(id)
		for k, v in t do lo[k] = v end
		table.insert(models, m)
	end
	local n = 0
	for _, tpl in stream.Products:GetChildren() do
		local l0 = lo[tpl.Name .. "_LOD1"]
		local main = tpl:FindFirstChild("Main")
		if l0 and main and main:IsA("MeshPart") then
			local mn, mx = Vector3.new(math.huge, math.huge, math.huge), -Vector3.new(math.huge, math.huge, math.huge)
			for _, p in tpl:GetDescendants() do
				if p:IsA("MeshPart") then
					local cf, h = p.CFrame, p.Size / 2
					for _, sx in { -1, 1 } do for _, sy in { -1, 1 } do for _, sz in { -1, 1 } do
						local w = cf:PointToWorldSpace(Vector3.new(sx * h.X, sy * h.Y, sz * h.Z))
						mn, mx = mn:Min(w), mx:Max(w)
					end end end
				end
			end
			local l = l0:Clone()
			dress(l, main, tpl.Name)
			l.CFrame = CFrame.new((mn + mx) / 2) * main.CFrame.Rotation
			l.Parent = out
			n += 1
		else
			table.insert(report, "ProductsLOD1 missing " .. tpl.Name)
		end
	end
	for _, m in models do m:Destroy() end
	table.insert(report, "ProductsLOD1 " .. n)
end

-- vehicles: MeshParts "<Skin>__<Part>[_LOD1]"; keep only the decimated ones
do
	local out = fresh(lib, "VehiclesLOD1")
	for vtype, id in VEH do
		local lo, m = load(id)
		local tf = Instance.new("Folder"); tf.Name = vtype; tf.Parent = out
		local n = 0
		for _, tpl in lib.Vehicles[vtype]:GetChildren() do
			local skin = Instance.new("Model"); skin.Name = tpl.Name
			for _, src in tpl:GetDescendants() do
				if src:IsA("MeshPart") and lo[tpl.Name .. "__" .. src.Name .. "_LOD1"] then
					local l = lo[tpl.Name .. "__" .. src.Name .. "_LOD1"]:Clone()
					dress(l, src, src.Name)
					l.CFrame = src.CFrame
					l.Parent = skin
					n += 1
				end
			end
			skin.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
			skin.Parent = tf
		end
		m:Destroy()
		table.insert(report, "VehiclesLOD1." .. vtype .. " " .. n)
	end
end

if #park:GetChildren() > 0 then park.Parent = pend else park:Destroy() end
return table.concat(report, "\n")
