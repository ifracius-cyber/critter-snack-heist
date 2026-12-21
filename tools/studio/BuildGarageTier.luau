-- BuildGarageTier.luau (run in Studio Edit via execute_luau). Plot ladder v2 (Mustafa 2026-12-21, 1A 2A 3A 4B):
-- turns the Tier2 template (house + fixed-up garage) into the standalone "Garage" unit. The house parts are removed,
-- the garage interior is kept as is (glass door, LED panels, cream hex wall), and a brick garage shell with a
-- street-facing gable roof is wrapped around it. The footprint stays within the lot like the Storage Unit.
-- Backup of the old template: ServerStorage.Backups.Tier2_withHouse.
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")
local plots = SS.AssetLibrary.Plots
local t = plots.Tier2

local backups = SS:FindFirstChild("Backups") or Instance.new("Folder")
backups.Name = "Backups"
backups.Parent = SS
if not backups:FindFirstChild("Tier2_withHouse") then
	local b = t:Clone()
	b.Name = "Tier2_withHouse"
	b.Parent = backups
end

-- 1. drop the house
for _, n in { "Structure", "Roof", "Porch", "Interior" } do
	local m = t.House:FindFirstChild(n)
	if m then m:Destroy() end
end
local g = t.House.Garage
local step = g:FindFirstChild("KitchenStep")
if step then step:Destroy() end

local function part(parent: Instance, name: string, size: Vector3, cf: CFrame, color: string, mat: Enum.Material?, cls: string?): BasePart
	local p = Instance.new(cls or "Part") :: BasePart
	p.Name = name
	p.Size = size
	p.CFrame = cf
	p.Color = Color3.fromHex(color)
	p.Material = mat or Enum.Material.SmoothPlastic
	p.Anchored = true
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Parent = parent
	return p
end

-- close the old kitchen doorway in the garage's left wall
if not g:FindFirstChild("KitchenPatch") then
	part(g, "KitchenPatch", Vector3.new(0.3, 10.25, 4), CFrame.new(15.1, 6.325, -7), "f1ece4")
end

-- 2. the brick shell
local old = t.House:FindFirstChild("GarageShell")
if old then old:Destroy() end
local shell = Instance.new("Model")
shell.Name = "GarageShell"
shell.Parent = t.House

local BRICK, TRIM, SHINGLE, CONCRETE = "ac4232", "ece8e0", "4a4a52", "b0aeaa"
local X0, X1 = 14.15, 39.75 -- outer walls
local Z0, Z1 = -21.2, 6.2
local CX = (X0 + X1) / 2
-- the shell follows the garage's ceiling (it was raised from 13.2 to 17.25 on 2026-12-21 by another editor)
local ceiling = g:FindFirstChild("Ceiling") :: BasePart
local WALL_TOP = math.max(14.8, ceiling.Position.Y + ceiling.Size.Y / 2 + 0.5)

part(shell, "Foundation", Vector3.new(X1 - X0 + 0.5, 1.0, Z1 - Z0 + 0.3), CFrame.new(CX, 0.5, (Z0 + Z1) / 2 - 0.15), CONCRETE, Enum.Material.Concrete)
part(shell, "WallLeft", Vector3.new(0.8, WALL_TOP - 1, Z1 - Z0), CFrame.new(X0 + 0.4, (WALL_TOP + 1) / 2, (Z0 + Z1) / 2), BRICK, Enum.Material.Brick)
part(shell, "WallRight", Vector3.new(0.8, WALL_TOP - 1, Z1 - Z0), CFrame.new(X1 - 0.4, (WALL_TOP + 1) / 2, (Z0 + Z1) / 2), BRICK, Enum.Material.Brick)
part(shell, "WallBack", Vector3.new(X1 - X0, WALL_TOP - 1, 0.8), CFrame.new(CX, (WALL_TOP + 1) / 2, Z0 + 0.4), BRICK, Enum.Material.Brick)
-- front: piers either side of the door opening + header
part(shell, "PierLeft", Vector3.new(15.7 - X0, WALL_TOP - 1, 0.6), CFrame.new((X0 + 15.7) / 2, (WALL_TOP + 1) / 2, 5.9), BRICK, Enum.Material.Brick)
part(shell, "PierRight", Vector3.new(X1 - 38.3, WALL_TOP - 1, 0.6), CFrame.new((38.3 + X1) / 2, (WALL_TOP + 1) / 2, 5.9), BRICK, Enum.Material.Brick)
part(shell, "Header", Vector3.new(38.3 - 15.7, WALL_TOP - 12.6, 0.6), CFrame.new((15.7 + 38.3) / 2, (12.6 + WALL_TOP) / 2, 5.9), BRICK, Enum.Material.Brick)
-- white corner boards
for _, x in { X0 + 0.2, X1 - 0.2 } do
	for _, z in { Z0 + 0.2, Z1 - 0.2 } do
		part(shell, "CornerBoard", Vector3.new(0.6, WALL_TOP - 1, 0.6), CFrame.new(x, (WALL_TOP + 1) / 2, z), TRIM)
	end
end
-- wall-top band
part(shell, "BandFront", Vector3.new(X1 - X0 + 0.2, 0.5, 0.7), CFrame.new(CX, WALL_TOP - 0.25, Z1 - 0.25), TRIM)
part(shell, "BandBack", Vector3.new(X1 - X0 + 0.2, 0.5, 0.7), CFrame.new(CX, WALL_TOP - 0.25, Z0 + 0.25), TRIM)

-- gable roof, ridge running front to back, gables facing the street and the back
local OVER = 1
local EAVE_Y, RIDGE_Y = WALL_TOP - 0.2, WALL_TOP + 5.6
local run = (X1 - X0) / 2 + OVER
local rise = RIDGE_Y - EAVE_Y
local theta = math.atan2(rise, run)
local len = math.sqrt(run * run + rise * rise) + 0.3
local zLen = (Z1 - Z0) + 2 * OVER
local zMid = (Z0 + Z1) / 2
local TH = 0.9
for _, side in { -1, 1 } do
	local eaveX = CX + side * run
	local mid = Vector3.new((eaveX + CX) / 2, (EAVE_Y + RIDGE_Y) / 2, zMid)
	local normal = Vector3.new(side * math.sin(theta), math.cos(theta), 0)
	local cf = CFrame.new(mid + normal * TH / 2) * CFrame.Angles(0, 0, -side * theta)
	part(shell, "RoofSlope", Vector3.new(len, TH, zLen), cf, SHINGLE, Enum.Material.RoofShingles)
	-- white fascia board along the eave
	local fcf = CFrame.new(Vector3.new(eaveX, EAVE_Y, zMid) + normal * 0.2) * CFrame.Angles(0, 0, -side * theta)
	part(shell, "Fascia", Vector3.new(0.5, 1.1, zLen + 0.1), fcf, TRIM)
	-- rake trim on both gable ends
	for _, zz in { Z0 - OVER - 0.05, Z1 + OVER + 0.05 } do
		part(shell, "Rake", Vector3.new(len, 0.6, 0.35), CFrame.new(Vector3.new(mid.X, mid.Y, zz) + normal * (TH + 0.1)) * CFrame.Angles(0, 0, -side * theta), TRIM)
	end
end
part(shell, "RidgeCap", Vector3.new(1.0, 0.5, zLen + 0.1), CFrame.new(CX, RIDGE_Y + TH + 0.1, zMid), SHINGLE)

-- gable triangles (WedgePart: tall end is local +Z)
local gH = RIDGE_Y - WALL_TOP + 0.3
local halfW = (X1 - X0) / 2
for _, zc in { Z1 - 0.3, Z0 + 0.4 } do
	for _, side in { -1, 1 } do
		local vY = Vector3.new(0, 1, 0)
		local vZ = Vector3.new(-side, 0, 0) -- tall end toward the ridge
		local vX = vY:Cross(vZ)
		local pos = Vector3.new(CX + side * halfW / 2, WALL_TOP + gH / 2, zc)
		part(shell, "Gable", Vector3.new(0.6, gH, halfW), CFrame.fromMatrix(pos, vX, vY, vZ), BRICK, Enum.Material.Brick, "WedgePart")
	end
end
-- round gable vent on the street side
local vent = part(shell, "GableVent", Vector3.new(0.3, 2.6, 2.6), CFrame.new(CX, WALL_TOP + 2.0, Z1 + 0.05) * CFrame.Angles(0, math.rad(90), 0), TRIM)
vent.Shape = Enum.PartType.Cylinder
local louver = part(shell, "GableVentLouver", Vector3.new(0.3, 2.0, 2.0), CFrame.new(CX, WALL_TOP + 2.0, Z1 + 0.12) * CFrame.Angles(0, math.rad(90), 0), "5a5a62")
louver.Shape = Enum.PartType.Cylinder

-- details: downspout, meter box, two wall lanterns with SpotLights
part(shell, "Downspout", Vector3.new(0.4, WALL_TOP - 0.5, 0.4), CFrame.new(X1 + 0.25, (WALL_TOP + 0.5) / 2 - 0.2, Z1 - 0.9), TRIM)
part(shell, "MeterBox", Vector3.new(0.5, 1.6, 1.1), CFrame.new(X1 + 0.25, 6.5, -3), "969a9e", Enum.Material.Metal)
for _, x in { (X0 + 15.7) / 2, (38.3 + X1) / 2 } do
	local lamp = Instance.new("Model")
	lamp.Name = "WallLantern"
	lamp.Parent = shell
	part(lamp, "Plate", Vector3.new(0.7, 1.1, 0.15), CFrame.new(x, 9.4, Z1 + 0.08), "26262a", Enum.Material.Metal)
	part(lamp, "Cage", Vector3.new(0.6, 0.9, 0.6), CFrame.new(x, 9.0, Z1 + 0.45), "26262a", Enum.Material.Metal)
	local bulb = part(lamp, "Bulb", Vector3.new(0.4, 0.6, 0.4), CFrame.new(x, 9.0, Z1 + 0.45), "ffd9a0", Enum.Material.Neon)
	part(lamp, "Cap", Vector3.new(0.8, 0.15, 0.8), CFrame.new(x, 9.5, Z1 + 0.45), "26262a", Enum.Material.Metal)
	local sl = Instance.new("SpotLight")
	sl.Face = Enum.NormalId.Bottom
	sl.Angle = 110
	sl.Range = 14
	sl.Brightness = 1.6
	sl.Color = Color3.fromHex("ffd9a0")
	sl.Parent = bulb
	CS:AddTag(bulb, "CullLight")
	bulb:SetAttribute("CullDist", 70)
end

for _, d in shell:GetDescendants() do
	if d:IsA("BasePart") then
		d.CastShadow = d.Name ~= "Bulb"
	end
end
t:SetAttribute("TierName", "Garage")
t:SetAttribute("HouseVersion", 3)
return "ok " .. #shell:GetDescendants()
