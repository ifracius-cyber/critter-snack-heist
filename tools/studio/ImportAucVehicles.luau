-- ImportAucVehicles (Auctioneer, owner 2026-12-20: "Exhaust is good, car models are also good").
-- Builds one template Model per vehicle skin in ServerStorage.AssetLibrary.Vehicles.<Type>.<Skin> from the Blender
-- vehicles (Assets/blender/auctioneer/vehicles/export_vehicles.py -> out/vehicles/export/<veh>.fbx, uploaded as one
-- Model asset per vehicle; MeshParts named "<Skin>__<Part>", flat colours from a palette atlas Image).
-- Template: pivot at the ground centre, front = -Z, PrimaryPart = Body (anchored, everything welded to it),
-- Glass parts see-through, Lights parts Neon, wheels/steering keep their own origins (axle / hub) for spinning.
-- Attributes: VehicleType, SkinKey. Tags: SportsCar / SportBike (FlameFXClient reads these for the exhaust flame).
-- Attachments on Body: DriverSeat / PassengerSeat / SeatPoint (Blender empties). LOD: StreamingMesh, Atomic streaming,
-- RenderFidelity Automatic. Rerun in Edit: an existing Vehicles folder is parked in ServerStorage.PendingAssets.
local IS = game:GetService("InsertService")
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")

local VEHICLES = {
	{ type = "SportsCar", asset = 73584854509749, palette = "rbxassetid://107133871558373", tag = "SportsCar",
		seats = { DriverSeat = { 1.2, 0.45, 1.13 }, PassengerSeat = { -1.2, 0.45, 1.13 } } },
	{ type = "SportBike", asset = 124150676819782, palette = "rbxassetid://125462900402209", tag = "SportBike",
		seats = { SeatPoint = { 0, 0.95, 2.52 } } },
	{ type = "Sedan", asset = 101962623720879, palette = "rbxassetid://136399795157598",
		seats = { DriverSeat = { 1.35, -0.45, 2.0 }, PassengerSeat = { -1.35, 1.95, 2.0 } } },
	{ type = "Scooter", asset = 89449947920375, palette = "rbxassetid://72390155897938",
		seats = { SeatPoint = { 0, 0.993, 2.2 } } },
	{ type = "Bike", asset = 115968578698293, palette = "rbxassetid://135928418168543",
		seats = { SeatPoint = { 0, 0.775, 3.923 } } },
}

local function bToR(v) return Vector3.new(-v[1], v[3], v[2]) end

local lib = SS:FindFirstChild("AssetLibrary") or Instance.new("Folder")
lib.Name = "AssetLibrary"
lib.Parent = SS
local old = lib:FindFirstChild("Vehicles")
if old then
	local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	pend.Name = "PendingAssets"; pend.Parent = SS
	old.Name = "Vehicles_" .. os.time(); old.Parent = pend
end
local root = Instance.new("Folder")
root.Name = "Vehicles"

local summary = {}
for _, V in VEHICLES do
	local src = IS:LoadAsset(V.asset)
	local folder = Instance.new("Folder")
	folder.Name = V.type
	local skins = {}
	for _, p in src:GetDescendants() do
		if p:IsA("MeshPart") then
			local skin, part = p.Name:match("^(.-)__(.+)$")
			if skin then
				skins[skin] = skins[skin] or {}
				skins[skin][part] = p
			end
		end
	end
	local n = 0
	for skin, parts in skins do
		local m = Instance.new("Model")
		m.Name = skin
		local body = parts.Body
		for name, p in parts do
			p.Name = name
			p.TextureID = V.palette
			p.Color = Color3.new(1, 1, 1)
			p.Material = Enum.Material.SmoothPlastic
			p.RenderFidelity = Enum.RenderFidelity.Automatic
			p.CastShadow = true
			p.Anchored = p == body
			p.CanCollide = p == body
			p.CanQuery = p == body
			p.CanTouch = false
			p.Massless = p ~= body
			if name:match("^Glass") then
				p.Material = Enum.Material.Glass
				p.Transparency = 0.35
				p.CastShadow = false
			elseif name:match("^Lights") then
				p.Material = Enum.Material.Neon
				p.CastShadow = false
			end
			p.Parent = m
		end
		if body then
			body.CollisionFidelity = Enum.CollisionFidelity.Hull
			m.PrimaryPart = body
			for name, p in parts do
				if p ~= body then
					local w = Instance.new("WeldConstraint")
					w.Name = "Weld_" .. name
					w.Part0 = body; w.Part1 = p
					w.Parent = p
				end
			end
			for sname, pos in V.seats do
				local a = Instance.new("Attachment")
				a.Name = sname
				a.Parent = body
				a.WorldPosition = bToR(pos)
			end
		end
		-- FBX MeshParts arrive with a rotated PivotOffset (Y-up conversion): clear it, pivot = ground centre
		for _, p in parts do p.PivotOffset = CFrame.new() end
		if body then body.PivotOffset = body.CFrame:Inverse() end
		m.LevelOfDetail = Enum.ModelLevelOfDetail.StreamingMesh
		m.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
		m:SetAttribute("VehicleType", V.type)
		m:SetAttribute("SkinKey", skin)
		if V.tag then CS:AddTag(m, V.tag) end
		m.Parent = folder
		n += 1
	end
	src:Destroy()
	folder.Parent = root
	table.insert(summary, V.type .. ": " .. n .. " skins")
	task.wait()
end
root.Parent = lib
return table.concat(summary, ", ")
