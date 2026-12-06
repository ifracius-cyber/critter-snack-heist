--!nocheck
-- IslandTerrain.luau  (world-builder, 2026-12-06). Crumbton becomes an island: terrain ocean all around, sandy
-- beaches ringing the land, terrain sloping down to the shoreline. Run in the Crumbton gameplay place (Edit).
-- PROVISIONAL coastline: regenerate any time from the outline points in ReplicatedStorage.Shared.Config.Island
-- (src/ReplicatedStorage/Shared/Config/Island.luau). To try another coast without syncing, set a global before
-- running:  OUTLINES = { { {x,z}, {x,z}, ... } }   (overrides Island.outlines for this run only).
-- Re-runnable: clears the whole terrain first (the place had no terrain before the island).
--
-- Profile by distance d outside the outline (Island.* numbers; a small noise wobble keeps the beach organic).
-- Everything below the shelf is relative to W = Island.waterLevel (row 30: the water level is a parameter):
--   0..shelf        sand shelf, top -0.6 (seawall promenade / rocky shoreline / pier foundations)
--   shelf..beachEnd beach, eased -0.6 -> W - beachFoot (waterline ~43 with the defaults)
--   ..shallowEnd    turquoise shallows, sand -> W - shallowDepth
--   ..slopeEnd      drop-off -> seaFloor; then flat sea floor. Seabed past Island.deepFrom is Basalt tinted
--                   Island.water.deepSeabed (dithered edge), so the water reads turquoise -> deep blue offshore.
-- Water look (WaterColor/Reflectance/Transparency/WaveSize/Speed) comes from Island.water.
-- Inside the outline: an 8-stud skirt of sand under the slab edge (y -12..-1.2) so the slab never floats.
-- Water only where the sand surface is below Island.waterLevel (no hidden water under dry sand: it showed through
-- as slivers at chunk seams). Fine band: WriteVoxelChannels; far ocean: FillBlock tiles to the horizon.

local Island = require(game:GetService("ReplicatedStorage").Shared.Config.Island)
if OUTLINES then Island.outlines = OUTLINES else Island.loadFromWorkspace() end
-- NOTE 2026-12-06: the whole island (ground, roads, cliffs, beaches) is moving to Blender mesh tiles
-- (docs/art/crumbton_map_concept.png); this terrain beach is TEMPORARY. Keep the ocean (water to Island.waterLevel
-- (-12) over a sloped seabed to Island.seaFloor); set Island.shelf/beachEnd to 0 and re-run to drop the sand once
-- the mesh coast is placed. After a re-run, re-run tools/studio/PlaceShoreFoam.luau (demo foam follows the beach).
local T = workspace.Terrain
local WATER_Y = Island.waterLevel
local Y0 = math.floor((Island.seaFloor - 8) / 4) * 4
local FINE = { x0 = Island.fine.x0, x1 = Island.fine.x1, z0 = Island.fine.z0, z1 = Island.fine.z1, y0 = Y0, y1 = 4 }
assert((WATER_Y - Y0) % 4 == 0, "waterLevel must sit on the 4-stud voxel grid (multiple of 4)")
local FAR = Island.far

local function ease(t) t = math.clamp(t, 0, 1); return t * t * (3 - 2 * t) end
local B1 = WATER_Y - (Island.beachFoot or 4)  -- beach toe
local S1 = WATER_Y - (Island.shallowDepth or 7) -- shallows floor
local function surface(d)
	if d <= Island.shelf then return -0.6 end
	if d <= Island.beachEnd then return -0.6 + (B1 + 0.6) * ease((d - Island.shelf) / (Island.beachEnd - Island.shelf)) end
	if d <= Island.shallowEnd then return B1 + (S1 - B1) * ease((d - Island.beachEnd) / (Island.shallowEnd - Island.beachEnd)) end
	if d <= Island.slopeEnd then return S1 + (Island.seaFloor - S1) * ease((d - Island.shallowEnd) / (Island.slopeEnd - Island.shallowEnd)) end
	return Island.seaFloor
end
local DEEP_FROM = Island.deepFrom or math.huge
local function outDist(x, z) return (Island.outside(x, z)) end

T:Clear()
local WL = Island.water
T.WaterColor = WL.color
T.WaterWaveSize = WL.waveSize
T.WaterWaveSpeed = WL.waveSpeed
T.WaterReflectance = WL.reflectance
T.WaterTransparency = WL.transparency
T:SetMaterialColor(Enum.Material.Sand, WL.sand)
T:SetMaterialColor(Enum.Material.Basalt, WL.deepSeabed) -- Basalt is reserved for the deep seabed in this place

local RES = 4
local nyv = (FINE.y1 - FINE.y0) / RES
local CH = 64 -- voxels per chunk side
local chunks = 0
for cx = FINE.x0, FINE.x1 - 1, CH * RES do
	for cz = FINE.z0, FINE.z1 - 1, CH * RES do
		local x1 = math.min(cx + CH * RES, FINE.x1)
		local z1 = math.min(cz + CH * RES, FINE.z1)
		local nx, nz = (x1 - cx) / RES, (z1 - cz) / RES
		local mat, occ, liq = {}, {}, {}
		for ix = 1, nx do
			mat[ix], occ[ix], liq[ix] = {}, {}, {}
			for iy = 1, nyv do
				mat[ix][iy], occ[ix][iy], liq[ix][iy] = table.create(nz, Enum.Material.Air), table.create(nz, 0), table.create(nz, 0)
			end
			local x = cx + (ix - 0.5) * RES
			for iz = 1, nz do
				local z = cz + (iz - 0.5) * RES
				local d = outDist(x, z)
				local top, bottom, water = nil, FINE.y0, true
				local floorMat = Enum.Material.Sand
				if d > 0 then
					if d > DEEP_FROM + 24 * math.noise(x / 37, z / 37, 2.1) then floorMat = Enum.Material.Basalt end
					local w = Island.wobble * math.noise(x / 90, z / 90, 0.37) * math.clamp(d / Island.shelf - 1, 0, 1)
					top = surface(math.max(d - w, 0))
				elseif outDist(x + 8, z) > 0 or outDist(x - 8, z) > 0 or outDist(x, z + 8) > 0 or outDist(x, z - 8) > 0 then
					top, bottom, water = -1.2, -12, false -- skirt under the slab edge
				end
				if top then
					for iy = 1, nyv do
						local y0 = FINE.y0 + (iy - 1) * RES
						local s = math.clamp((top - y0) / RES, 0, 1)
						if y0 + RES <= bottom then s = 0 end
						if s > 0 then
							mat[ix][iy][iz] = floorMat
							occ[ix][iy][iz] = s
						end
						if water and top < WATER_Y and s < 1 and y0 + RES <= WATER_Y then
							liq[ix][iy][iz] = 1
						end
					end
				end
			end
		end
		T:WriteVoxelChannels(Region3.new(Vector3.new(cx, FINE.y0, cz), Vector3.new(x1, FINE.y1, z1)), RES,
			{ SolidMaterial = mat, SolidOccupancy = occ, LiquidOccupancy = liq })
		chunks += 1
		task.wait()
	end
end

-- far ocean: tiles outside the fine band (sand floor one voxel thick + water to the surface)
local tiles = 0
local TILE = 512
local floorTop = Island.seaFloor
for x = FAR.x0, FAR.x1 - 1, TILE do
	for z = FAR.z0, FAR.z1 - 1, TILE do
		local xs = { x, math.clamp(FINE.x0, x, x + TILE), math.clamp(FINE.x1, x, x + TILE), x + TILE }
		local zs = { z, math.clamp(FINE.z0, z, z + TILE), math.clamp(FINE.z1, z, z + TILE), z + TILE }
		for i = 1, 3 do
			for j = 1, 3 do
				local ax, bx, az, bz = xs[i], xs[i + 1], zs[j], zs[j + 1]
				local insideFine = ax >= FINE.x0 and bx <= FINE.x1 and az >= FINE.z0 and bz <= FINE.z1
				if bx > ax and bz > az and not insideFine then
					local mx, mz, sx, sz = (ax + bx) / 2, (az + bz) / 2, bx - ax, bz - az
					T:FillBlock(CFrame.new(mx, floorTop - 2, mz), Vector3.new(sx, 4, sz), Enum.Material.Basalt)
					T:FillBlock(CFrame.new(mx, (floorTop + WATER_Y) / 2, mz), Vector3.new(sx, WATER_Y - floorTop, sz), Enum.Material.Water)
					tiles += 1
				end
			end
		end
		task.wait()
	end
end
-- surface detail carrier (row 30): one invisible 2048-stud Part just over the water with two Blender-made Texture
-- layers (water_ripple_color / water_sparkle_color, assets/blender/build_water_fx.py) on its Top face, ~1 stud over
-- the water (terrain water hides anything closer). It sits below the dry sand / island ground, so land hides it. WaterController (client) drifts + fades the layers.
local geo = workspace:FindFirstChild("StaticGeometry") or workspace
local ocean = geo:FindFirstChild("Ocean") or Instance.new("Model")
ocean.Name = "Ocean"
ocean.ModelStreamingMode = Enum.ModelStreamingMode.Persistent -- one Part; must never stream out (it is 2048 wide)
local old = ocean:FindFirstChild("WaterSurface")
if old then old:Destroy() end
local S = Island.surface
local carrier = Instance.new("Part")
carrier.Name = "WaterSurface"
carrier.Size = Vector3.new(S.size, 0.2, S.size)
carrier.CFrame = CFrame.new(S.centre[1], WATER_Y + S.height - 0.1, S.centre[2]) -- top face at WATER_Y + height
carrier.Anchored = true
carrier.Transparency = 1
carrier.CanCollide, carrier.CanQuery, carrier.CanTouch, carrier.CastShadow = false, false, false, false
carrier.Locked = true
for _, L in {
	{ "Ripple", "rbxassetid://139439007958583", 48, 0, 1.1, 0.45 },
	{ "Sparkle", "rbxassetid://77146415157600", 30, 0, -0.6, 0.85 },
} do
	local t = Instance.new("Texture")
	t.Name = L[1]
	t.Texture = L[2]
	t.Face = Enum.NormalId.Top
	t.StudsPerTileU, t.StudsPerTileV = L[3], L[3]
	t.Transparency = L[4]
	t:SetAttribute("BaseTransparency", L[4])
	t:SetAttribute("DriftU", L[5])
	t:SetAttribute("DriftV", L[6])
	t.Parent = carrier
end
game:GetService("CollectionService"):AddTag(carrier, "WaterSurface")
carrier.Parent = ocean
ocean.Parent = geo

return string.format("fine chunks %d, far ocean blocks %d, outlines %d, water y %d", chunks, tiles, #Island.outlines, WATER_Y)
