--!strict
-- Placeholder townsfolk markers for Crumbton (CONTRACTS §8g, Config/Civilians Tags). Run in the Edit datamodel
-- (Studio MCP execute_luau). Idempotent: rebuilds workspace.Interactables.V2Markers.City.Townsfolk.
-- All markers are invisible, non-collidable, non-queryable parts (owner rule: only Blender meshes are visible).
-- The city is being rebuilt: the new Blender buildings keep these tags (HomeDoor / HomeLight per apartment door,
-- WorkSpot per station, Hangout per stop), so CivilianService needs no code change.
local CollectionService = game:GetService("CollectionService")

local city = workspace:WaitForChild("Interactables"):WaitForChild("V2Markers"):WaitForChild("City")
local old = city:FindFirstChild("Townsfolk")
if old then
	old:Destroy()
end
local root = Instance.new("Folder")
root.Name = "Townsfolk"

local function marker(parent: Instance, name: string, cf: CFrame, size: Vector3, tag: string, attrs: { [string]: any }): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
	p.Transparency = 1
	p.Size = size
	p.CFrame = cf
	for k, v in attrs do
		p:SetAttribute(k, v)
	end
	CollectionService:AddTag(p, tag)
	p.Parent = parent
	return p
end

local function floorY(x: number, z: number, top: number?): number
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { root }
	local hit = workspace:Raycast(Vector3.new(x, top or 60, z), Vector3.new(0, -((top or 60) + 60), 0), params)
	return if hit then hit.Position.Y else 0
end

-- Homes: apartment / mid-rise doors facing the sidewalks of South Ln (+Z) and North Ln (-Z).
local homes = Instance.new("Folder")
homes.Name = "Homes"
homes.Parent = root
local HOMES = {
	{ "home_01", 160, 188, 1 }, { "home_02", 240, 188, 1 }, { "home_03", 360, 188, 1 }, { "home_04", 560, 188, 1 },
	{ "home_05", 650, 188, 1 }, { "home_06", 240, -188, -1 }, { "home_07", 360, -188, -1 }, { "home_08", 450, -188, -1 },
}
for _, h in HOMES do
	local id, x, z, dir = h[1] :: string, h[2] :: number, h[3] :: number, h[4] :: number
	local y = floorY(x, z)
	local facing = CFrame.lookAt(Vector3.new(x, y + 3.5, z), Vector3.new(x, y + 3.5, z + dir * 10))
	marker(homes, "HomeDoor_" .. id, facing, Vector3.new(4, 7, 1), "HomeDoor", { HomeId = id })
	local light = marker(homes, "HomeLight_" .. id, facing * CFrame.new(3, 6, 0.6), Vector3.new(2, 2, 0.2), "HomeLight",
		{ HomeId = id, LightOn = false })
	local pl = Instance.new("PointLight")
	pl.Range = 14
	pl.Brightness = 2.2
	pl.Color = Color3.fromRGB(255, 205, 140)
	pl.Shadows = false
	pl.Enabled = false
	pl.Parent = light
end

-- Hangouts: park, shop fronts, street corners (CartSpot parts are also used as stops).
local hang = Instance.new("Folder")
hang.Name = "Hangouts"
hang.Parent = root
local HANG = {
	{ "Park", 588, 92 }, { "Park", 612, 118 }, { "Park", 590, 120 },
	{ "Shop", 212, -18 }, { "Shop", 410, 146 }, { "Shop", 600, -14 },
	{ "Corner", 392, 192 }, { "Corner", 424, -192 }, { "Corner", 288, 16 }, { "Corner", 512, -16 },
}
for i, h in HANG do
	local kind, x, z = h[1] :: string, h[2] :: number, h[3] :: number
	marker(hang, "Hangout_" .. i, CFrame.new(x, floorY(x, z) + 1, z), Vector3.new(2, 2, 2), "Hangout", { Kind = kind })
end

-- Work stations inside the heist buildings (ZoneId + Role).
local work = Instance.new("Folder")
work.Name = "WorkSpots"
work.Parent = root
local WORK = {
	{ "zone_bakery", "Baker", 172, -56 }, { "zone_bakery", "Cashier", 196, -74 }, { "zone_bakery", "Baker", 208, -52 },
	{ "zone_candy", "Shopkeeper", 372, 96 }, { "zone_candy", "Cashier", 414, 96 }, { "zone_candy", "Shopkeeper", 440, 110 },
	{ "zone_trucks", "TruckCook", 560, -126 }, { "zone_trucks", "Cashier", 628, -126 }, { "zone_trucks", "TruckCook", 600, -84 },
}
local report: { string } = {}
for i, w in WORK do
	local zone, role, x, z = w[1] :: string, w[2] :: string, w[3] :: number, w[4] :: number
	local y = floorY(x, z, 9)   -- below roofs: interior floor
	local p = marker(work, string.format("WorkSpot_%02d_%s", i, zone), CFrame.new(x, y + 1, z), Vector3.new(2, 2, 2),
		"WorkSpot", { ZoneId = zone, Role = role })
	local params = OverlapParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { root }
	params.RespectCanCollide = true
	local hits = workspace:GetPartBoundsInRadius(p.Position + Vector3.new(0, 2, 0), 1.2, params)
	table.insert(report, string.format("%s y=%.1f blockers=%d", p.Name, y, #hits))
end

root.Parent = city
return table.concat(report, "\n")
