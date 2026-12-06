--!strict
-- Island config (SPEC §2.10): the land outline the ocean is generated around and the play boundary is measured
-- from. PROVISIONAL: the owner is drawing an organic concept map; when it lands, replace `outlines` with the new
-- coastline points and re-run tools/studio/IslandTerrain.luau (it requires this module), BoundaryService follows
-- automatically. Units are studs, points are {x, z} on the ground plane (ground slab top y = 0), any winding.
-- Several polygons = several land masses (union). The outline is the edge of the walkable slab, not the waterline:
-- the beach is generated outside it.
local Island = {}

export type Point = { number } -- {x, z}

Island.outlines = {
	-- current Crumbton slabs traced as one polygon: Town (80..736, -320..320), Hub (-80..80, -80..80),
	-- Burrow test ring (-480..-80, -200..200)
	{
		{ -480, -200 }, { -80, -200 }, { -80, -80 }, { 80, -80 }, { 80, -320 }, { 736, -320 },
		{ 736, 320 }, { 80, 320 }, { 80, 80 }, { -80, 80 }, { -80, 200 }, { -480, 200 },
	},
} :: { { Point } }

-- Ocean parameter (2026-12-06, row 30): every height below is relative to waterLevel, so changing it and re-running
-- tools/studio/IslandTerrain.luau (+ PlaceShoreFoam / the WaterSurface layer, which read it) moves the whole sea.
-- The Blender island (ground slab y 0) sits 12 studs above the water.
Island.waterLevel = -12         -- terrain water surface (y)
-- terrain profile by distance outside the outline (tools/studio/IslandTerrain.luau)
Island.shelf = 14               -- flat sand shelf, top -0.6 (seawall / rocks / promenade go here)
Island.beachEnd = 58            -- beach eased -0.6 -> waterLevel - beachFoot (waterline at ~43)
Island.beachFoot = 4            -- beach toe depth below the water (steep enough for a clean voxel waterline)
Island.shallowEnd = 150         -- turquoise shallows, sand floor -> waterLevel - shallowDepth
Island.shallowDepth = 9
Island.slopeEnd = 330           -- drop-off -> seaFloor, then flat sea floor (deep blue)
Island.seaFloor = -48
Island.deepFrom = 175           -- seabed material turns from Sand to the dark DeepSeabed rock beyond this (dithered)
Island.wobble = 10              -- low-frequency noise on the beach width so the coast isn't ruler-straight
Island.fine = { x0 = -832, x1 = 1088, z0 = -672, z1 = 672 }     -- WriteVoxelChannels band (must cover outline + slopeEnd)
Island.far = { x0 = -2944, x1 = 3200, z0 = -3072, z1 = 3072 }   -- FillBlock ocean to the horizon

-- Ocean look (tools/studio/IslandTerrain.luau applies it; WaterController reads `surface`)
Island.water = {
	color = Color3.fromRGB(12, 128, 160),        -- cartoon teal; reads turquoise over sand, deep blue over DeepSeabed
	reflectance = 0.35,
	transparency = 0.6,
	waveSize = 0.12,
	waveSpeed = 9,
	sand = Color3.fromRGB(236, 214, 164),
	deepSeabed = Color3.fromRGB(14, 58, 92),     -- terrain Basalt colour (only used for the sea floor)
}
Island.surface = {   -- ripple/sparkle Texture layers on one invisible 2048-stud carrier Part (WaterController)
	height = 1.1,        -- carrier top face above waterLevel: terrain water draws over anything within ~1 stud of it
	foamHeight = 1.3,    -- shore foam strips (tools/studio/PlaceShoreFoam.luau), just over the ripple layer
	size = 2048,
	centre = { 128, 0 },
}

-- play boundary (BoundaryService), distance outside the outline
Island.swimLimit = 96           -- shore current starts (50 past the waterline); in-combat swimmers lose carried loot
Island.swimRelease = 84         -- current lets go once back inside this
Island.hardLimit = 150          -- gentle reset to the beach beyond this
Island.beachDist = 24           -- dry-sand point used for washed-up loot and resets
Island.currentSpeed = 24        -- studs/s toward shore (faster than swim speed 16)
Island.botWall = 34             -- invisible bot-only wall this far out (dry sand; bots never reach the water)

-- Swap-in without code changes: if workspace has a Folder "IslandOutline" (one child Folder/Model per land mass,
-- each holding BaseParts or Attachments whose numeric attribute "Order" (else numeric Name) gives the point order),
-- those points replace `outlines`. The Blender island's shoreline polygon (Assets/blender/out/crumbton_island/) is
-- meant to be dropped in this way. Returns true when an override was loaded. BoundaryService calls it at start.
function Island.loadFromWorkspace(): boolean
	local root = workspace:FindFirstChild("IslandOutline")
	if not root then
		return false
	end
	local polys: { { Point } } = {}
	for _, group in root:GetChildren() do
		local pts: { { order: number, p: Vector3 } } = {}
		for _, d in group:GetDescendants() do
			local pos: Vector3? = if d:IsA("BasePart") then d.Position elseif d:IsA("Attachment") then d.WorldPosition else nil
			if pos then
				local order = tonumber(d:GetAttribute("Order")) or tonumber(d.Name) or (#pts + 1)
				table.insert(pts, { order = order, p = pos })
			end
		end
		table.sort(pts, function(a, b)
			return a.order < b.order
		end)
		if #pts >= 3 then
			local poly: { Point } = {}
			for _, e in pts do
				table.insert(poly, { e.p.X, e.p.Z })
			end
			table.insert(polys, poly)
		end
	end
	if #polys == 0 then
		return false
	end
	Island.outlines = polys
	return true
end

local function segDist(px: number, pz: number, ax: number, az: number, bx: number, bz: number): (number, number, number)
	local dx, dz = bx - ax, bz - az
	local len2 = dx * dx + dz * dz
	local t = if len2 > 0 then math.clamp(((px - ax) * dx + (pz - az) * dz) / len2, 0, 1) else 0
	local qx, qz = ax + dx * t, az + dz * t
	return math.sqrt((px - qx) ^ 2 + (pz - qz) ^ 2), qx, qz
end

local function inside(poly: { Point }, x: number, z: number): boolean
	local c = false
	local n = #poly
	local j = n
	for i = 1, n do
		local xi, zi, xj, zj = poly[i][1], poly[i][2], poly[j][1], poly[j][2]
		if (zi > z) ~= (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi then
			c = not c
		end
		j = i
	end
	return c
end

function Island.isLand(x: number, z: number): boolean
	for _, poly in Island.outlines do
		if inside(poly, x, z) then
			return true
		end
	end
	return false
end

-- Distance outside the land (0 on land) and the nearest point on the outline.
function Island.outside(x: number, z: number): (number, number, number)
	local best, bx, bz = math.huge, x, z
	for _, poly in Island.outlines do
		local n = #poly
		for i = 1, n do
			local a, b = poly[i], poly[(i % n) + 1]
			local d, qx, qz = segDist(x, z, a[1], a[2], b[1], b[2])
			if d < best then
				best, bx, bz = d, qx, qz
			end
		end
	end
	if Island.isLand(x, z) then
		return 0, bx, bz
	end
	return best, bx, bz
end

-- Point `dist` studs out from the nearest outline point, toward (x, z) (the sea side). Ground y is up to the caller.
function Island.shorePoint(x: number, z: number, dist: number): (number, number)
	local d, qx, qz = Island.outside(x, z)
	if d <= 0.01 then
		return x, z
	end
	local ux, uz = (x - qx) / d, (z - qz) / d
	return qx + ux * dist, qz + uz * dist
end

return Island
