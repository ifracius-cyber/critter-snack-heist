return function(FOAM) FOAM_POLYLINES = FOAM
--!nocheck
-- PlaceShoreFoam.luau  (world-builder, 2026-12-06, row 30). Shoreline foam along any polyline. Run in the Crumbton
-- gameplay place (Edit, command bar / MCP). Re-runnable: replaces workspace.StaticGeometry.ShoreFoam.
--
--   placeShoreFoam(polylines, opts) -> (segments, length)
--     polylines  { { p1, p2, ... }, ... }; each point is {x, z} or a Vector3 (y ignored). A polyline whose last point
--                equals its first (or opts.closed) is treated as a loop.
--     opts.spacing  resample step, studs (default 14; the strip mesh is 16 long, so neighbours overlap 2 studs)
--     opts.y        foam height (default Island.waterLevel + Island.surface.foamHeight). Terrain water draws over
--                   anything within ~1 stud of its surface, so foam floats ~1.3 above it; dry sand above that
--                   height still hides the landward part of the strip.
--     opts.offset   push the strip seaward from the line by this many studs (default 2.6: dense foam edge just
--                   onto the wet sand, lace out over the water)
--     opts.landSide function(x, z, nx, nz) -> boolean, true if (nx, nz) points to land. Default: Island.outside.
--
-- Usage with the Blender island's foam line later: set a global before running this file
--   FOAM_POLYLINES = { { {x,z}, {x,z}, ... } }   (e.g. read from the island FBX's foam curve export)
-- otherwise the demo traces the current TEMPORARY terrain beach waterline (marching squares on a 4-stud grid of
-- downward terrain raycasts, water ignored: sand top == Island.waterLevel; cells far from the analytic waterline of
-- tools/studio/IslandTerrain.luau's profile skip the raycast) and places foam along it.
--
-- Each segment: clone of ServerStorage.WaterFx.FoamStrip (Blender mesh fx_foam_strip 74578945712955, 32 tris,
-- SurfaceAppearance AlphaMode Transparency: foam_strip_color/normal/roughness; part Transparency 0.05 (0 renders the
-- alpha as solid white)), local +Z = towards the sea (the texture's dense foam edge is at local -Z, on the beach).
-- Anchored, CanCollide/CanQuery/CanTouch false, CastShadow false, tag "ShoreFoam", attributes Along (distance along
-- the line, drives the travelling pulse) and Rest (CFrame). WaterController pulses/laps the ones near the camera.

local CollectionService = game:GetService("CollectionService")
local ServerStorage = game:GetService("ServerStorage")
local Island = require(game:GetService("ReplicatedStorage").Shared.Config.Island)
Island.loadFromWorkspace()

local function template()
	local fx = ServerStorage:FindFirstChild("WaterFx")
	local t = fx and fx:FindFirstChild("FoamStrip")
	assert(t, "ServerStorage.WaterFx.FoamStrip missing (insert Model asset 74578945712955, see NOTES row 30)")
	return t
end

local function xz(p)
	if typeof(p) == "Vector3" then return p.X, p.Z end
	return p[1], p[2]
end

local function defaultLandSide(x, z, nx, nz)
	return (Island.outside(x + nx * 6, z + nz * 6)) < (Island.outside(x - nx * 6, z - nz * 6))
end

-- resample a polyline at a fixed step; returns { {x, z, along} }
local function resample(poly, step, closed)
	local pts = {}
	for _, p in poly do
		local x, z = xz(p)
		table.insert(pts, { x, z })
	end
	if closed and (pts[1][1] ~= pts[#pts][1] or pts[1][2] ~= pts[#pts][2]) then
		table.insert(pts, { pts[1][1], pts[1][2] })
	end
	local out, along, carry = {}, 0, 0
	table.insert(out, { pts[1][1], pts[1][2], 0 })
	for i = 1, #pts - 1 do
		local ax, az, bx, bz = pts[i][1], pts[i][2], pts[i + 1][1], pts[i + 1][2]
		local len = math.sqrt((bx - ax) ^ 2 + (bz - az) ^ 2)
		local t = step - carry
		while t <= len do
			table.insert(out, { ax + (bx - ax) * t / len, az + (bz - az) * t / len, along + t })
			t += step
		end
		carry = len - (t - step)
		along += len
	end
	return out, along
end

function placeShoreFoam(polylines, opts)
	opts = opts or {}
	local step = opts.spacing or 14
	local y = opts.y or (Island.waterLevel + Island.surface.foamHeight)
	local offset = opts.offset or 2.6
	local landSide = opts.landSide or defaultLandSide
	local tpl = template()
	local geo = workspace:FindFirstChild("StaticGeometry") or workspace
	local old = geo:FindFirstChild("ShoreFoam")
	if old then old:Destroy() end
	local root = Instance.new("Model")
	root.Name = "ShoreFoam"
	root.ModelStreamingMode = Enum.ModelStreamingMode.Default
	local count, total = 0, 0
	for li, poly in polylines do
		local closed = opts.closed
		if closed == nil then
			local x1, z1 = xz(poly[1])
			local x2, z2 = xz(poly[#poly])
			closed = math.abs(x1 - x2) < 0.01 and math.abs(z1 - z2) < 0.01
		end
		local pts, len = resample(poly, step, closed)
		total += len
		local line = Instance.new("Folder")
		line.Name = "Line" .. li
		for i = 1, #pts - 1 do
			local a, b = pts[i], pts[i + 1]
			local tx, tz = b[1] - a[1], b[2] - a[2]
			local tl = math.sqrt(tx * tx + tz * tz)
			if tl > 0.01 then
				tx, tz = tx / tl, tz / tl
				local mx, mz = (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
				local nx, nz = -tz, tx                          -- a normal; flip it so it points to land
				if not landSide(mx, mz, nx, nz) then nx, nz = -nx, -nz end
				local pos = Vector3.new(mx - nx * offset, y, mz - nz * offset)
				local zAxis = Vector3.new(-nx, 0, -nz)         -- local +Z = sea; dense foam edge (local -Z) on the beach
				local cf = CFrame.fromMatrix(pos, Vector3.yAxis:Cross(zAxis), Vector3.yAxis, zAxis)
				local p = tpl:Clone()
				p.Name = "Foam"
				p.Size = Vector3.new(math.max(tl + 2, 8), p.Size.Y, p.Size.Z)
				p.CFrame = cf
				p.Anchored = true
				p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
				p:SetAttribute("Along", (a[3] + b[3]) / 2)
				p:SetAttribute("Rest", cf)
				CollectionService:AddTag(p, "ShoreFoam")
				p.Parent = line
				count += 1
			end
		end
		line.Parent = root
	end
	root.Parent = geo
	return count, total
end

------------------------------------------------------------------ demo: trace the terrain beach waterline
-- Analytic guess from the same profile as tools/studio/IslandTerrain.luau (keep in sync), refined by raycasts: beach eases -0.6 -> W - beachFoot over shelf..beachEnd,
-- with the low-frequency wobble pushing the coast in/out. The waterline is where surface == W.
local function waterlineDist()
	local W = Island.waterLevel
	local B1 = W - (Island.beachFoot or 4)
	local function ease(t) t = math.clamp(t, 0, 1); return t * t * (3 - 2 * t) end
	local lo, hi = Island.shelf, Island.beachEnd
	for _ = 1, 40 do
		local mid = (lo + hi) / 2
		local s = -0.6 + (B1 + 0.6) * ease((mid - Island.shelf) / (Island.beachEnd - Island.shelf))
		if s > W then lo = mid else hi = mid end
	end
	return (lo + hi) / 2
end

local function traceWaterline(cell)
	local dW = waterlineDist()
	local rp = RaycastParams.new()
	rp.FilterType = Enum.RaycastFilterType.Include
	rp.FilterDescendantsInstances = { workspace.Terrain }
	rp.IgnoreWater = true
	local F = Island.fine
	local nx, nz = math.floor((F.x1 - F.x0) / cell), math.floor((F.z1 - F.z0) / cell)
	local g = {}
	for i = 0, nx do
		g[i] = {}
		local x = F.x0 + i * cell
		for j = 0, nz do
			local z = F.z0 + j * cell
			local d = Island.outside(x, z)
			local w = Island.wobble * math.noise(x / 90, z / 90, 0.37) * math.clamp(d / Island.shelf - 1, 0, 1)
			local a = math.max(d - w, 0) - dW -- analytic: < 0 land side, > 0 sea side
			if math.abs(a) < 24 then
				local hit = workspace:Raycast(Vector3.new(x, 40, z), Vector3.new(0, -120, 0), rp)
				a = if hit then Island.waterLevel - hit.Position.Y else a -- sand top below the water -> sea side
				if a == 0 then a = 0.001 end
			end
			g[i][j] = a
		end
		if i % 20 == 0 then task.wait() end
	end
	-- marching squares: edge keys -> crossing points; segments between keys
	local pt = {}
	local function edgePoint(key, i1, j1, i2, j2)
		if not pt[key] then
			local a, b = g[i1][j1], g[i2][j2]
			local t = a / (a - b)
			pt[key] = { F.x0 + (i1 + (i2 - i1) * t) * cell, F.z0 + (j1 + (j2 - j1) * t) * cell }
		end
		return key
	end
	local adj = {}
	local function link(k1, k2)
		adj[k1] = adj[k1] or {}
		adj[k2] = adj[k2] or {}
		table.insert(adj[k1], k2)
		table.insert(adj[k2], k1)
	end
	for i = 0, nx - 1 do
		for j = 0, nz - 1 do
			local v = { g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1] }
			local edges = {}
			local corners = { { i, j }, { i + 1, j }, { i + 1, j + 1 }, { i, j + 1 } }
			for e = 1, 4 do
				local f = e % 4 + 1
				if (v[e] < 0) ~= (v[f] < 0) then
					local c1, c2 = corners[e], corners[f]
					local key = if c1[1] == c2[1]
						then ("v%d_%d"):format(c1[1], math.min(c1[2], c2[2]))
						else ("h%d_%d"):format(math.min(c1[1], c2[1]), c1[2])
					table.insert(edges, edgePoint(key, c1[1], c1[2], c2[1], c2[2]))
				end
			end
			if #edges == 2 then
				link(edges[1], edges[2])
			elseif #edges == 4 then
				link(edges[1], edges[2])
				link(edges[3], edges[4])
			end
		end
	end
	-- chain into polylines
	local used, lines = {}, {}
	local function edgeId(a, b) return if a < b then a .. "|" .. b else b .. "|" .. a end
	for start in adj do
		for _, nb in adj[start] do
			if not used[edgeId(start, nb)] then
				local line = { pt[start] }
				local prev, cur = start, nb
				used[edgeId(prev, cur)] = true
				while true do
					table.insert(line, pt[cur])
					local nxt
					for _, c in adj[cur] do
						if not used[edgeId(cur, c)] then nxt = c break end
					end
					if not nxt then break end
					used[edgeId(cur, nxt)] = true
					prev, cur = cur, nxt
				end
				if #line >= 6 then table.insert(lines, line) end
			end
		end
	end
	return lines, dW
end

local lines, dW
if FOAM_POLYLINES then
	lines = FOAM_POLYLINES
else
	lines, dW = traceWaterline(4)
end
local n, len = placeShoreFoam(lines)
return string.format("foam lines %d, segments %d, length %.0f studs, waterline d %.1f", #lines, n, len, dW or -1)

end
