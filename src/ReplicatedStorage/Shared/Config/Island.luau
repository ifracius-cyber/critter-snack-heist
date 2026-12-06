--!strict
-- Island config (SPEC §2.10): the land outline the ocean is generated around and the play boundary is measured
-- from. Outline = the Blender island's walkable edge (tools/studio/ImportCrumbtonIsland.luau step "terrain" builds the
-- sea around it); BoundaryService follows automatically. Units are studs, points are {x, z} on the ground plane (ground slab top y = 0), any winding.
-- Several polygons = several land masses (union). The outline is the edge of the walkable slab, not the waterline:
-- the beach is generated outside it.
local Island = {}

export type Point = { number } -- {x, z}

Island.outlines = {
	-- Blender island option 3 (owner pick 2026-12-06): crumbton_island_Shoreline.json walkable_edge (plateau edge,
	-- 433 points resampled every ~6 studs). Beaches / cliffs are meshes; terrain is only the sea around them.
	{
		{ -31.1, -354.1 }, { -24.8, -359.9 }, { -18.4, -366.3 }, { -19, -375.2 }, { -15.3, -382.5 }, { -15.3, -390.8 }, { -7.8, -396.8 }, { -6, -404.4 },
		{ -0.7, -410.4 }, { -2.9, -419.7 }, { -0.9, -427.7 }, { 0.6, -437.8 }, { 7.6, -442.8 }, { 15, -447.1 }, { 23.3, -449.1 }, { 30.8, -452.4 },
		{ 37.8, -457.6 }, { 45.6, -460.5 }, { 53.5, -463.4 }, { 62.6, -459 }, { 70.9, -457.5 }, { 79.1, -451.7 }, { 86.7, -454.1 }, { 94.3, -452.6 },
		{ 102.5, -456.8 }, { 110.1, -453 }, { 118, -452.8 }, { 125.3, -447.8 }, { 133.6, -449.4 }, { 141.9, -450.6 }, { 150.8, -455.2 }, { 159.1, -457 },
		{ 166.9, -455.9 }, { 174.7, -453.4 }, { 182.1, -448.8 }, { 190.3, -449 }, { 198.1, -447 }, { 206.6, -449.2 }, { 213.7, -443.8 }, { 221.4, -441.3 },
		{ 228.1, -432.1 }, { 236.1, -431 }, { 244, -427.4 }, { 252.6, -431.9 }, { 260.8, -431.6 }, { 268.9, -433.9 }, { 277.1, -431.6 }, { 285.2, -432.1 },
		{ 293.1, -434 }, { 300.7, -438.6 }, { 308.4, -444.6 }, { 316.6, -446.2 }, { 325, -447.1 }, { 333.1, -441.3 }, { 341.1, -440.2 }, { 348.6, -435.6 },
		{ 357.2, -438.2 }, { 364.6, -434.3 }, { 372.8, -433.8 }, { 379.1, -425.3 }, { 386.5, -421.8 }, { 393.5, -415.8 }, { 402.1, -417.4 }, { 410.5, -418 },
		{ 419, -420.7 }, { 427, -419.9 }, { 434.7, -417.5 }, { 442.8, -416.8 }, { 450.8, -416.6 }, { 458.8, -422.3 }, { 466.4, -424.5 }, { 473.9, -429.2 },
		{ 482.2, -425.2 }, { 490.1, -425.2 }, { 498.9, -420 }, { 506.4, -423.5 }, { 514.6, -423.3 }, { 521.5, -428.2 }, { 530.4, -426.8 }, { 538.8, -428 },
		{ 549, -427.7 }, { 556.5, -433 }, { 561.4, -440.6 }, { 564.3, -449.2 }, { 566.5, -458 }, { 572.3, -463.6 }, { 577.2, -470 }, { 585, -473.4 },
		{ 588.9, -481.8 }, { 596, -486.6 }, { 602.4, -495.6 }, { 611.9, -494.8 }, { 620.4, -495.6 }, { 628.9, -488.5 }, { 636.9, -487.5 }, { 644.6, -484.1 },
		{ 652.8, -486.1 }, { 660.6, -484.5 }, { 668.3, -482.5 }, { 675.6, -477.8 }, { 682.8, -473.3 }, { 690.7, -473 }, { 698.9, -473.3 }, { 708.2, -478.2 },
		{ 716.2, -477.4 }, { 724.8, -478.6 }, { 731.5, -472.5 }, { 739.9, -472.4 }, { 747.1, -468.3 }, { 756.8, -471 }, { 764.2, -467.3 }, { 772.5, -465.3 },
		{ 777, -456.1 }, { 782.4, -449.3 }, { 786.5, -441.3 }, { 792.9, -437 }, { 799.7, -433.1 }, { 805.7, -428 }, { 810.9, -422.2 }, { 812.6, -413.5 },
		{ 817.6, -407.6 }, { 821.2, -400.6 }, { 831.4, -397.9 }, { 837.6, -392.4 }, { 847, -389.1 }, { 848.9, -381 }, { 854.5, -375.4 }, { 856.4, -366.8 },
		{ 864.1, -362.7 }, { 869.2, -356.4 }, { 876.5, -351.6 }, { 878.8, -343 }, { 879.6, -334 }, { 878.2, -324.9 }, { 876.8, -317.3 }, { 878.6, -311 },
		{ 877.6, -304.9 }, { 876.9, -296.9 }, { 869.6, -293.2 }, { 864.6, -287.3 }, { 856.2, -285 }, { 853.4, -276 }, { 848.2, -269.7 }, { 847, -258.8 },
		{ 841, -253.9 }, { 836.7, -247.5 }, { 828.5, -244.9 }, { 824.2, -238.7 }, { 821.1, -232.2 }, { 822.8, -225.4 }, { 825.2, -219 }, { 825.7, -211 },
		{ 826.9, -202.5 }, { 826.6, -192.1 }, { 831.9, -185.8 }, { 836.2, -178.8 }, { 845.8, -176.4 }, { 850.3, -169.7 }, { 857.6, -165.5 }, { 859.2, -156.6 },
		{ 866, -151.9 }, { 870, -145.3 }, { 879.8, -140.8 }, { 884, -131.8 }, { 885.3, -120.8 }, { 878.4, -112.8 }, { 870.5, -107.7 }, { 863.1, -103.5 },
		{ 856.5, -98.8 }, { 851.8, -91.9 }, { 844.5, -88.3 }, { 838.3, -83.3 }, { 827.5, -81.9 }, { 821.6, -74.2 }, { 815.5, -64.5 }, { 821.4, -55 },
		{ 824.1, -46.7 }, { 831.9, -40.8 }, { 832.7, -32.5 }, { 837.1, -25.7 }, { 838.8, -17.7 }, { 845.3, -11.7 }, { 850.9, -4.4 }, { 855.4, 4.5 },
		{ 855.8, 13 }, { 851.4, 21.1 }, { 847.7, 28.9 }, { 841.7, 35.9 }, { 841.4, 44.1 }, { 836.8, 50.7 }, { 833.6, 58.5 }, { 825.4, 60.3 },
		{ 818.2, 62 }, { 810.5, 61.4 }, { 802.4, 61.5 }, { 794.6, 59.6 }, { 786.9, 57.4 }, { 779.3, 55.1 }, { 771.6, 53 }, { 763.8, 51 },
		{ 756, 49.4 }, { 748.1, 48.2 }, { 740.1, 47.2 }, { 732.2, 46.2 }, { 724.3, 45.2 }, { 716.3, 44.2 }, { 708.4, 43.3 }, { 700.4, 42.5 },
		{ 692.5, 41.7 }, { 684.5, 41.1 }, { 676.5, 40.5 }, { 668.5, 40.1 }, { 660.6, 39.8 }, { 652.6, 39.6 }, { 644.6, 39.6 }, { 636.6, 39.7 },
		{ 628.6, 39.8 }, { 620.6, 40 }, { 612.6, 40.3 }, { 604.6, 40.8 }, { 596.6, 41.3 }, { 588.7, 42 }, { 580.7, 42.9 }, { 572.8, 44 },
		{ 564.9, 45.4 }, { 557.1, 47 }, { 549.4, 49.1 }, { 541.7, 51.5 }, { 534.2, 54.3 }, { 526.9, 57.5 }, { 519.7, 61 }, { 512.8, 65 },
		{ 506, 69.3 }, { 499.6, 74 }, { 493.3, 79 }, { 487.4, 84.3 }, { 481.7, 89.9 }, { 476.3, 95.9 }, { 471.3, 102.1 }, { 466.6, 108.6 },
		{ 462.2, 115.2 }, { 458, 122.1 }, { 454.2, 129.1 }, { 450.6, 136.2 }, { 447.3, 143.5 }, { 444.3, 150.9 }, { 441.7, 158.5 }, { 439.6, 166.2 },
		{ 437.8, 174 }, { 436.3, 181.9 }, { 435.2, 189.8 }, { 434.3, 197.7 }, { 433.7, 205.7 }, { 433.3, 213.7 }, { 433.1, 221.7 }, { 433, 229.7 },
		{ 433.5, 237.6 }, { 434.5, 245.6 }, { 436, 253.4 }, { 437.7, 261.3 }, { 439.5, 269 }, { 441.2, 276.9 }, { 442.7, 284.7 }, { 443.8, 292.6 },
		{ 444.2, 300.6 }, { 442.2, 308.4 }, { 440.1, 316.1 }, { 438.3, 323.8 }, { 437.2, 331.6 }, { 436.1, 339.5 }, { 433.3, 346.9 }, { 429.8, 354 },
		{ 423.7, 359 }, { 419.2, 365.3 }, { 412.4, 368.6 }, { 405, 376.1 }, { 396.4, 377 }, { 387.8, 380 }, { 380.3, 373.6 }, { 372.6, 372.3 },
		{ 364.8, 368.1 }, { 357.3, 371.3 }, { 350, 373.1 }, { 343.3, 376.8 }, { 334.6, 378.1 }, { 325.3, 379.2 }, { 317.7, 382.1 }, { 311.1, 385.6 },
		{ 307.4, 393.3 }, { 301, 396.9 }, { 293.7, 401.9 }, { 286, 398 }, { 277.9, 398.5 }, { 270.8, 394.2 }, { 261.2, 397.7 }, { 253.1, 396.3 },
		{ 243.8, 398.2 }, { 237.5, 392.4 }, { 230.7, 388 }, { 225, 380 }, { 218.5, 375.3 }, { 211.6, 371.3 }, { 204.3, 368 }, { 196.9, 365 },
		{ 189.6, 360.1 }, { 181.4, 358.4 }, { 173.1, 356.9 }, { 165.1, 359.9 }, { 157.1, 361.2 }, { 149.3, 364.2 }, { 141.3, 364.3 }, { 133.3, 365.4 },
		{ 125.3, 364.1 }, { 117.2, 364.7 }, { 109.2, 363.7 }, { 100.9, 363.8 }, { 93, 361.7 }, { 85.4, 358.9 }, { 78.3, 354.7 }, { 71.4, 350.3 },
		{ 64.2, 347 }, { 57.2, 343.1 }, { 49.4, 340.9 }, { 43.1, 335.6 }, { 36.2, 331.6 }, { 31.7, 323.2 }, { 24.2, 320.4 }, { 17.9, 315.8 },
		{ 7.1, 318.2 }, { -0.3, 314.9 }, { -9.4, 313.2 }, { -13.6, 305.5 }, { -19.7, 300 }, { -24.3, 293 }, { -31.5, 287.8 }, { -37.7, 281.5 },
		{ -41.1, 273.9 }, { -42.3, 265.5 }, { -39.2, 255.7 }, { -39.9, 247.4 }, { -39.3, 238.5 }, { -45.9, 232.4 }, { -47.9, 224.4 }, { -54.2, 218.4 },
		{ -54.3, 208.7 }, { -59.7, 202.4 }, { -62.5, 194.4 }, { -72, 191.6 }, { -79, 186.8 }, { -88.3, 183 }, { -92.2, 175.3 }, { -94.4, 166.7 },
		{ -93.9, 157.6 }, { -92.8, 149 }, { -93.1, 139.9 }, { -89.9, 132 }, { -87, 123.9 }, { -77.5, 120.2 }, { -70.9, 115 }, { -60.9, 112.8 },
		{ -57.9, 105.2 }, { -51.9, 99.9 }, { -50.5, 90.6 }, { -43.7, 86 }, { -39.2, 79.3 }, { -32.2, 74.9 }, { -28.4, 67.7 }, { -23.7, 61.2 },
		{ -18.6, 54.5 }, { -12.2, 49.4 }, { -5.2, 45.5 }, { 2, 42 }, { 9.5, 39 }, { 15.6, 34 }, { 21.7, 29.1 }, { 25.6, 22.2 },
		{ 31.3, 16.5 }, { 35.5, 9.7 }, { 41.6, 3.8 }, { 44.9, -3.6 }, { 48.6, -10.9 }, { 49.4, -19.2 }, { 51.5, -27 }, { 52.6, -35 },
		{ 55.1, -42.6 }, { 56.5, -50.6 }, { 57, -58.6 }, { 56.3, -66.7 }, { 54.6, -74.7 }, { 54.2, -82.6 }, { 53.5, -90.4 }, { 54.9, -98.5 },
		{ 54.1, -106.4 }, { 54.3, -114.5 }, { 51.5, -122.1 }, { 50.3, -130 }, { 47.1, -137.3 }, { 45.8, -145.5 }, { 42.4, -152.9 }, { 39.9, -160.8 },
		{ 35.2, -167.3 }, { 30.4, -173.6 }, { 24.8, -179.6 }, { 20.5, -186.4 }, { 18.4, -194.2 }, { 14.5, -201.3 }, { 10.9, -208.4 }, { 1.8, -212.1 },
		{ -3.6, -217.4 }, { -11.3, -219.9 }, { -13.1, -228.1 }, { -18.8, -233.3 }, { -22.2, -242.9 }, { -30.1, -245.2 }, { -36.1, -250.8 }, { -44.4, -252.6 },
		{ -48.7, -260.1 }, { -52.5, -266.9 }, { -53.2, -275.3 }, { -56.6, -281.8 }, { -62.5, -287.2 }, { -69, -292.7 }, { -76.3, -298.6 }, { -77.9, -306.6 },
		{ -80.6, -314.5 }, { -77.7, -322.7 }, { -79.4, -332.3 }, { -72.2, -339.2 }, { -65.9, -348.1 }, { -57.2, -347.8 }, { -50, -349.8 }, { -40.2, -346.3 },
		{ -32.8, -350.1 },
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
Island.currentSpeed = 18        -- studs/s toward shore at swimRelease (swim speed is 16) ...
Island.currentSpeedMax = 30     -- ... ramping up to this at hardLimit
Island.currentForce = 4000      -- LinearVelocity MaxForce = assembly mass * this: the current always beats swimming
Island.landInset = 10            -- washed-up loot / hard-limit resets: this far inland from the plateau edge
Island.dryHeight = 7             -- root this far above waterLevel = on a pier / deck, not swimming (no current)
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
