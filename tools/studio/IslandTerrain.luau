--!nocheck
-- IslandTerrain.luau  (world-builder, 2026-12-06). Crumbton becomes an island: terrain ocean all around, sandy
-- beaches ringing the land, terrain sloping down to the shoreline. Run in the Crumbton gameplay place (Edit).
-- PROVISIONAL coastline: regenerate any time from the outline points in ReplicatedStorage.Shared.Config.Island
-- (src/ReplicatedStorage/Shared/Config/Island.luau). To try another coast without syncing, set a global before
-- running:  OUTLINES = { { {x,z}, {x,z}, ... } }   (overrides Island.outlines for this run only).
-- Re-runnable: clears the whole terrain first (the place had no terrain before the island).
--
-- Profile by distance d outside the outline (Island.* numbers; a small noise wobble keeps the beach organic):
--   0..shelf        sand shelf, top -0.6 (seawall promenade / rocky shoreline / pier foundations)
--   shelf..beachEnd beach, eased -0.6 -> -5.5 (waterline ~46 with the defaults)
--   ..shallowEnd    -5.5 -> -16;  ..slopeEnd -16 -> seaFloor; then flat sea floor
-- Inside the outline: an 8-stud skirt of sand under the slab edge (y -12..-1.2) so the slab never floats.
-- Water only where the sand surface is below Island.waterLevel (no hidden water under dry sand: it showed through
-- as slivers at chunk seams). Fine band: WriteVoxelChannels; far ocean: FillBlock tiles to the horizon.

local Island = require(game:GetService("ReplicatedStorage").Shared.Config.Island)
if OUTLINES then Island.outlines = OUTLINES else Island.loadFromWorkspace() end
-- NOTE 2026-12-06: the whole island (ground, roads, cliffs, beaches) is moving to Blender mesh tiles
-- (docs/art/crumbton_map_concept.png); this terrain beach is TEMPORARY. Keep the ocean (water to y = -4 over a
-- sea floor at -28: deep enough for the mesh island's underwater skirt); set Island.shelf/beachEnd to 0 and re-run
-- to drop the sand once the mesh coast is placed.
local T = workspace.Terrain
local WATER_Y = Island.waterLevel
local FINE = { x0 = Island.fine.x0, x1 = Island.fine.x1, z0 = Island.fine.z0, z1 = Island.fine.z1, y0 = -40, y1 = 4 }
local FAR = Island.far

local function ease(t) t = math.clamp(t, 0, 1); return t * t * (3 - 2 * t) end
local function surface(d)
	if d <= Island.shelf then return -0.6 end
	if d <= Island.beachEnd then return -0.6 + (-5.5 + 0.6) * ease((d - Island.shelf) / (Island.beachEnd - Island.shelf)) end
	if d <= Island.shallowEnd then return -5.5 + (-16 + 5.5) * ease((d - Island.beachEnd) / (Island.shallowEnd - Island.beachEnd)) end
	if d <= Island.slopeEnd then return -16 + (Island.seaFloor + 16) * ease((d - Island.shallowEnd) / (Island.slopeEnd - Island.shallowEnd)) end
	return Island.seaFloor
end
local function outDist(x, z) return (Island.outside(x, z)) end

T:Clear()
T.WaterColor = Color3.fromRGB(22, 124, 156)
T.WaterWaveSize = 0.08
T.WaterWaveSpeed = 6
T.WaterReflectance = 0.3
T.WaterTransparency = 0.5
T:SetMaterialColor(Enum.Material.Sand, Color3.fromRGB(236, 214, 164))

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
				if d > 0 then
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
							mat[ix][iy][iz] = Enum.Material.Sand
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
					T:FillBlock(CFrame.new(mx, floorTop - 2, mz), Vector3.new(sx, 4, sz), Enum.Material.Sand)
					T:FillBlock(CFrame.new(mx, (floorTop + WATER_Y) / 2, mz), Vector3.new(sx, WATER_Y - floorTop, sz), Enum.Material.Water)
					tiles += 1
				end
			end
		end
		task.wait()
	end
end
return string.format("fine chunks %d, far ocean blocks %d, outlines %d", chunks, tiles, #Island.outlines)
