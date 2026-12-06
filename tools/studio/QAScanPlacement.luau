--!nocheck
-- QAScanPlacement.luau: reusable READ-ONLY placement QA scanner (Studio, Edit datamodel, run via the Studio MCP
-- execute_luau or the command bar). Changes nothing in the place. Returns a JSON report string.
--
-- Usage: paste the whole file; it stores itself in _G.QA (so later calls in the same Studio session can run
-- _G.QA.scan() / _G.QA.main() without re-pasting) and the last line runs QA.main(). QAFixPlacement.luau needs
-- _G.QA loaded first. Optional per-place settings before a scan: _G.QA.cfg.waterLevel = -12 (Crumbton).
-- Big places: run it deferred (task.delay(0.2, function() _G.QActx = _G.QA.scan() end)) and poll _G.QActx, so the
-- MCP call returns before the scan finishes.
--
-- Checks (category ids used in the report):
--   floating     visible asset bottom > 0.4 studs above whatever is under it (ray down from 4 footprint corners
--                + centre; the closest support wins). Flyers (signs on walls, lantern heads, hanging lanterns,
--                awnings, shade sails, birds, murals, roof dressing, foam, horizon) are ignored by name.
--   sunk         furniture/props sunk into ground/terrain/floor slabs > 30 % of their height (rocks, cliffs,
--                dunes, formations exempt; plants allowed 50 %).
--   building_gap building/den shell footprint perimeter (12 samples) with ground > 0.5 below the bottom
--                (visible gap under the foundation).
--   seam         modular runs (den border segments/pillars/gates, cliff rim, boardwalks, piers, lobby/pen walls
--                and floors): run endpoints with a 0.25..R stud gap to the next member; coplanar overlaps
--                (z-fight) between same-kit pieces; island tile AABB seams.
--   orient       seats vs nearest table/counter/fountain (angle error), seats/benches/signs facing into a wall,
--                den gates vs their trail/plot outward direction, street lamps/trail lanterns arm side,
--                counters with the customer side blocked, WorkSpots vs counter, boats vs pier.
--   intersect    props / trees clipping building collision or other solid props; gameplay markers buried.
--   scale        MeshPart scale (Size / MeshSize) off the family median, or non-uniform stretch.
--   leftover     visible non-mesh Parts (Blender-only rule), duplicate stacked copies, assets below the
--                ground/water plane or outside the map bounds.
--   mesh         known mesh-level issues (listed for the Blender artists, never fixed in Studio).
--
-- Conventions (from the Blender kits): 1 stud = 1 BU, origin bottom centre, asset front = pivot local +Z
-- (Blender -Y); den_gate front = pivot local -Z (LookVector); hd_lantern_post arm = pivot +X; street lamps
-- face the road with their front (+Z).

local QA = {}
local HttpService = game:GetService("HttpService")
local CS = game:GetService("CollectionService")

------------------------------------------------------------------------------------------------ config
QA.cfg = {
	floatTol = 0.4,
	sinkFrac = 0.30,
	plantSinkFrac = 0.50,
	seamTol = 0.25,
	seatTableRadius = 9,
	seatAngleTol = 35,
	gateAngleTol = 25,
	scaleTol = 0.22, -- ratio off the family median
	stretchTol = 1.15,
	dupPosTol = 0.1,
	waterLevel = nil, -- set per place (Crumbton -12)
	bounds = nil, -- {minX, maxX, minZ, maxZ}; nil = derived
	maxFindingsPerCat = 400,
}

local function low(s) return string.lower(s) end
local function any(name, list)
	local n = low(name)
	for _, p in list do if string.find(n, p, 1, true) then return true end end
	return false
end

local P = {
	flyer = { "sign", "lantern_hanging", "wind_chime", "shade_sail", "awning", "bird", "mural", "dt_roof_",
		"night_light_head", "bulbs", "foam", "ocean", "horizon", "banner", "lobby_ceiling", "pen_roof", "chime",
		"water", "lamp_head", "clothesline", "bunting", "string_light", "lobby_lamp", "frieze" },
	natural = { "rock", "cliff", "mesa", "butte", "boulder", "dune", "sand_drift", "formation", "driftwood", "rim",
		"stone_", "pebble" },
	plant = { "grass", "flower", "shrub", "bush", "tree", "cactus", "ocotillo", "prickly", "willow", "sapling",
		"palm", "wildflower", "hedge", "fern", "reed", "blossom", "fol_" },
	ground = { "crumbton_island", "den_plot_base", "arena_floor", "boardwalk", "pier", "lobby_floor", "pen_floor",
		"paving_inlay", "tree_grate", "gnd_", "fountain_court", "trolley_deck", "platform", "plotbase_vis" },
	building = { "bld_", "dt_infill", "isl_midrise", "isl_shoprow", "isl_tower", "house_", "den_shell",
		"trolley_station", "ride_garage", "lighthouse", "clock_tower", "gadget_burrow", "arrival_arch",
		"hollow_gate", "market_stall", "pantry_closet", "tunnel_mouth", "trolley_shelter", "newsstand" },
	seat = { "bench", "chair", "stool", "seat" },
	notSeat = { "workbench", "gadgetbench", "gadget_bench" },
	table = { "table", "counter", "cafe", "desk", "kiosk", "fountain", "clock_tower", "firepit", "fire_pit",
		"market_stall", "workbench" },
	wallSign = { "notice_board", "lobby_sign", "pen_sign", "wall_sign", "plot_sign" },
	lamp = { "street_lamp", "plaza_lamp", "lantern_post", "night_light_post" },
	boat = { "boat", "launch", "ferry", "rowboat" },
	pier = { "pier_straight", "pier_t_end" },
	counter = { "counter", "market_stall", "kiosk" },
	solidProp = { "crate", "cart", "wagon", "barrel", "counter", "stall", "kiosk", "oven", "rack", "shelf", "bin",
		"tower", "display", "sacks", "closet", "planter", "bench", "table", "newsstand", "hydrant" },
}

local function stripName(n)
	n = string.gsub(n, "_%d+$", "")
	n = string.gsub(n, "_[A-Z][%w]*$", "") -- material suffix (hd_grass_tuft_HollowScrub)
	n = string.gsub(n, "_%d+$", "")
	return n
end

------------------------------------------------------------------------------------------------ units
-- A unit = one placed asset: a Model with <= 12 direct visible MeshParts (its MeshParts = the asset), or a loose
-- visible MeshPart sitting in a bigger container (Plants, Rim, Horizon, Foam lines).
local function isVisibleMesh(p)
	return p:IsA("MeshPart") and p.Transparency < 0.98
end

local function pathOf(i)
	local s = i:GetFullName()
	return (string.gsub(s, "^Workspace%.", ""))
end

local function obbOf(parts, frame)
	local inv = frame:Inverse()
	local mn = Vector3.new(math.huge, math.huge, math.huge)
	local mx = -mn
	for _, p in parts do
		local h = p.Size / 2
		for _, sx in { -1, 1 } do for _, sy in { -1, 1 } do for _, sz in { -1, 1 } do
			local w = p.CFrame * Vector3.new(h.X * sx, h.Y * sy, h.Z * sz)
			local l = inv * w
			mn = mn:Min(l); mx = mx:Max(l)
		end end end
	end
	local c = (mn + mx) / 2
	return { cf = frame * CFrame.new(c), size = mx - mn, lmin = mn, lmax = mx, frame = frame }
end

local function yawFrame(cf)
	local look = cf.LookVector * Vector3.new(1, 0, 1)
	if look.Magnitude < 1e-3 then return CFrame.new(cf.Position) end
	return CFrame.lookAt(cf.Position, cf.Position + look.Unit)
end

function QA.collectUnits(roots)
	local units, seen = {}, {}
	for _, root in roots do
		for _, d in root:GetDescendants() do
			if isVisibleMesh(d) and not seen[d] then
				local par = d.Parent
				local unitInst
				if par:IsA("Model") then
					-- the Model is one asset only when its MeshParts carry its name (den_gate -> den_gate_Desert);
					-- clusters (DenSpot Floor / Nook, Formations, Plants, Rim) are scanned per MeshPart
					local n, own = 0, 0
					local pb = stripName(par.Name)
					for _, k in par:GetChildren() do
						if isVisibleMesh(k) then
							n += 1
							if string.sub(k.Name, 1, #pb) == pb then own += 1 end
						end
					end
					unitInst = (n <= 12 and own > 0) and par or d
				else
					unitInst = d
				end
				if not seen[unitInst] then
					seen[unitInst] = true
					local parts, all = {}, {}
					if unitInst:IsA("Model") then
						for _, k in unitInst:GetChildren() do
							if isVisibleMesh(k) then table.insert(parts, k); seen[k] = true end
						end
						for _, k in unitInst:GetDescendants() do if k:IsA("BasePart") then table.insert(all, k) end end
					else
						-- loose multi-material asset (willow trunk _HollowProps + canopy _HollowScrub): siblings with the
						-- same asset name and the same pivot are one unit
						parts = { unitInst }; all = { unitInst }
						local b0 = stripName(unitInst.Name)
						for _, k in unitInst.Parent:GetChildren() do
							if k ~= unitInst and k.Name ~= unitInst.Name and isVisibleMesh(k) and not seen[k] and stripName(k.Name) == b0
								and k.CFrame.LookVector:Dot(unitInst.CFrame.LookVector) > 0.999
								and ((k:GetPivot().Position - unitInst:GetPivot().Position).Magnitude < 0.05
									or (k.Position - unitInst.Position) * Vector3.new(1, 0, 1) == Vector3.zero
									or ((k.Position - unitInst.Position) * Vector3.new(1, 0, 1)).Magnitude < 2.5) then
								table.insert(parts, k); table.insert(all, k); seen[k] = true
							end
						end
					end
					local pivot = unitInst:IsA("Model") and unitInst:GetPivot() or unitInst.CFrame
					if not unitInst:IsA("Model") then
						-- loose MeshParts: imported meshes carry a 180 deg yaw vs the asset pivot
						pivot = pivot * CFrame.Angles(0, math.pi, 0)
					end
					local fr = yawFrame(pivot)
					local box = obbOf(parts, fr)
					local base = stripName(unitInst.Name)
					table.insert(units, {
						inst = unitInst, parts = parts, all = all, name = unitInst.Name, base = base, pivot = pivot,
						frame = fr, box = box, bottom = box.cf.Position.Y - box.size.Y / 2,
						top = box.cf.Position.Y + box.size.Y / 2, path = pathOf(unitInst),
						flyer = any(base, P.flyer), natural = any(base, P.natural), plant = any(base, P.plant),
						ground = any(base, P.ground), building = any(base, P.building),
						seat = any(base, P.seat) and not any(base, P.notSeat),
					})
				end
			end
		end
	end
	return units
end

------------------------------------------------------------------------------------------------ spatial hash
local CELL = 32
local function hkey(x, z) return math.floor(x / CELL) .. ":" .. math.floor(z / CELL) end
local function buildHash(units)
	local h = {}
	for i, u in units do
		local c, s = u.box.cf.Position, u.box.size
		local r = math.max(s.X, s.Z) / 2
		for gx = math.floor((c.X - r) / CELL), math.floor((c.X + r) / CELL) do
			for gz = math.floor((c.Z - r) / CELL), math.floor((c.Z + r) / CELL) do
				local k = gx .. ":" .. gz
				h[k] = h[k] or {}
				table.insert(h[k], i)
			end
		end
	end
	return h
end
local function near(ctx, pos, r)
	local out, seen = {}, {}
	for gx = math.floor((pos.X - r) / CELL), math.floor((pos.X + r) / CELL) do
		for gz = math.floor((pos.Z - r) / CELL), math.floor((pos.Z + r) / CELL) do
			local l = ctx.hash[gx .. ":" .. gz]
			if l then for _, i in l do if not seen[i] then seen[i] = true; table.insert(out, ctx.units[i]) end end end
		end
	end
	return out
end

local function insideOBB(box, p, pad)
	pad = pad or 0
	local l = box.cf:PointToObjectSpace(p)
	local h = box.size / 2
	return math.abs(l.X) <= h.X + pad and math.abs(l.Y) <= h.Y + pad and math.abs(l.Z) <= h.Z + pad
end
local function distToOBB(box, p)
	local l = box.cf:PointToObjectSpace(p)
	local h = box.size / 2
	local d = Vector3.new(math.max(math.abs(l.X) - h.X, 0), math.max(math.abs(l.Y) - h.Y, 0),
		math.max(math.abs(l.Z) - h.Z, 0))
	return d.Magnitude
end
-- top Y of a unit's OBB at XZ point (only when the point lies inside its footprint)
local function topAt(u, p)
	local l = u.box.cf:PointToObjectSpace(Vector3.new(p.X, u.box.cf.Position.Y, p.Z))
	local h = u.box.size / 2
	if math.abs(l.X) <= h.X and math.abs(l.Z) <= h.Z then return u.top end
	return nil
end

local function horiz(v)
	v = v * Vector3.new(1, 0, 1)
	return v.Magnitude > 1e-4 and v.Unit or Vector3.zero
end
local function angleBetween(a, b)
	a, b = horiz(a), horiz(b)
	if a == Vector3.zero or b == Vector3.zero then return 0 end
	return math.deg(math.acos(math.clamp(a:Dot(b), -1, 1)))
end
local function yawErrSigned(front, want)
	front, want = horiz(front), horiz(want)
	local a = math.atan2(front.X, front.Z)
	local b = math.atan2(want.X, want.Z)
	local d = math.deg(b - a)
	while d > 180 do d -= 360 end
	while d < -180 do d += 360 end
	return d
end

------------------------------------------------------------------------------------------------ context
function QA.context(opts)
	opts = opts or {}
	local roots = {}
	-- opts.roots: workspace folder names to scan (asset place: { "Showroom" })
	for _, n in (opts.roots or { "StaticGeometry", "Interactables", "SpawnLocations" }) do
		local f = workspace:FindFirstChild(n)
		if f then table.insert(roots, f) end
	end
	local units = QA.collectUnits(roots)
	local ctx = { units = units, opts = opts, findings = {}, counts = {} }
	ctx.hash = buildHash(units)
	local byInst = {}
	for i, u in units do byInst[u.inst] = u end
	ctx.byInst = byInst
	-- flat ground slabs (CanQuery-off ground meshes): analytic top
	ctx.slabs = {}
	for _, u in units do
		if u.ground and u.box.size.Y < 3 then table.insert(ctx.slabs, u) end
	end
	-- ray params: everything queryable except plants/flyers' own parts (filled per query with self)
	local plantParts = {}
	for _, u in units do
		if u.plant or u.flyer then for _, p in u.all do table.insert(plantParts, p) end end
	end
	-- markers (gameplay): never count as support
	local markerParts = {}
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency >= 0.98 and not d.CanCollide then table.insert(markerParts, d) end
	end
	ctx.plantParts = plantParts
	ctx.markerParts = markerParts
	-- ground include list: Terrain + queryable parts named like floors/decks or in ground units
	local groundInc = { workspace.Terrain }
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and d.CanQuery and d.CanCollide then
			local n = low(d.Name)
			local pu = d.Parent and (d.Parent.Name == "Collision" and d.Parent.Parent or d.Parent)
			local pn = pu and low(pu.Name) or ""
			if string.find(n, "floor") or string.find(n, "deck") or string.find(n, "platform")
				or string.find(n, "ground") or string.find(n, "plotbase") or any(pn, P.ground)
				or string.find(pn, "crumbton_island") then
				table.insert(groundInc, d)
			end
		end
	end
	ctx.groundInc = groundInc
	ctx.rpGround = RaycastParams.new()
	ctx.rpGround.FilterType = Enum.RaycastFilterType.Include
	ctx.rpGround.FilterDescendantsInstances = groundInc
	ctx.rpGround.IgnoreWater = true
	ctx.rpAll = RaycastParams.new()
	ctx.rpAll.FilterType = Enum.RaycastFilterType.Exclude
	local ex = table.clone(plantParts)
	for _, m in markerParts do table.insert(ex, m) end
	ctx.rpAll.FilterDescendantsInstances = ex
	ctx.rpAll.IgnoreWater = false -- a water surface supports pond-edge plants / floating props
	-- trail segments (Hollow)
	ctx.trailSegs = {}
	local tr = workspace:FindFirstChild("Interactables") and workspace.Interactables:FindFirstChild("Trails")
	if tr then
		local byId = {}
		for _, n in tr:GetChildren() do
			local id = n:GetAttribute("NodeId")
			if id then byId[id] = n end
		end
		for id, n in byId do
			for l in string.gmatch(n:GetAttribute("Links") or "", "%d+") do
				local m = byId[tonumber(l)]
				if m and tonumber(l) > id then table.insert(ctx.trailSegs, { n.Position, m.Position }) end
			end
		end
	end
	-- bounds
	if QA.cfg.bounds then
		ctx.bounds = QA.cfg.bounds
	else
		local mn, mx = Vector3.new(math.huge, 0, math.huge), Vector3.new(-math.huge, 0, -math.huge)
		local any_ = false
		for _, u in units do
			if u.ground and u.box.size.X > 30 then
				any_ = true
				mn = mn:Min(u.box.cf.Position - u.box.size / 2); mx = mx:Max(u.box.cf.Position + u.box.size / 2)
			end
		end
		local ew = workspace:FindFirstChild("MapEdgeWalls", true)
		if ew then
			for _, p in ew:GetChildren() do
				if p:IsA("BasePart") then
					any_ = true; mn = mn:Min(p.Position - p.Size / 2); mx = mx:Max(p.Position + p.Size / 2)
				end
			end
		end
		ctx.bounds = any_ and { mn.X - 60, mx.X + 60, mn.Z - 60, mx.Z + 60 } or nil
	end
	return ctx
end

local function add(ctx, cat, u, issue, value, fix, extra)
	ctx.counts[cat] = (ctx.counts[cat] or 0) + 1
	local list = ctx.findings
	local f = {
		cat = cat, path = u and u.path or (extra and extra.path) or "?", issue = issue,
		value = value and (type(value) == "number" and math.floor(value * 100 + 0.5) / 100 or value) or "",
		fix = fix or "", pos = u and { math.floor(u.box.cf.Position.X), math.floor(u.bottom), math.floor(u.box.cf.Position.Z) }
			or (extra and extra.pos) or nil,
	}
	if extra then for k, v in extra do if k ~= "path" and k ~= "pos" then f[k] = v end end end
	f._u = u
	table.insert(list, f)
end

------------------------------------------------------------------------------------------------ support
local function excludeFor(ctx, u)
	local ex = { table.unpack(ctx.plantParts) }
	for _, p in u.all do table.insert(ex, p) end
	return ex
end

local function samples(u, inset, extraPerimeter)
	local h = u.box.size / 2
	local pts = { Vector3.zero }
	local f = inset or 0.6
	for _, sx in { -1, 1 } do for _, sz in { -1, 1 } do
		table.insert(pts, Vector3.new(h.X * f * sx, 0, h.Z * f * sz))
	end end
	if extraPerimeter then
		pts = {}
		local n = extraPerimeter
		for i = 0, n - 1 do
			local t = i / n * 4
			local side, s = math.floor(t), (t % 1) * 2 - 1
			local p
			if side == 0 then p = Vector3.new(h.X * s, 0, -h.Z)
			elseif side == 1 then p = Vector3.new(h.X, 0, h.Z * s)
			elseif side == 2 then p = Vector3.new(-h.X * s, 0, h.Z)
			else p = Vector3.new(-h.X, 0, -h.Z * s) end
			table.insert(pts, p * 0.97)
		end
	end
	local out = {}
	for _, l in pts do
		table.insert(out, (u.box.cf * CFrame.new(l.X, 0, l.Z)).Position)
	end
	return out
end

-- highest support under p at or below y0 (rays + analytic slabs/OBB tops of solid units)
function QA.supportAt(ctx, u, p, y0, groundOnly)
	local rp = groundOnly and ctx.rpGround or ctx.rpAll
	local best, by = nil, nil
	local o = Vector3.new(p.X, y0, p.Z)
	for _ = 1, 6 do
		local r = workspace:Raycast(o, Vector3.new(0, -200, 0), rp)
		if not r then break end
		if r.Instance == u.inst or r.Instance:IsDescendantOf(u.inst) then
			o = r.Position - Vector3.new(0, 0.02, 0) -- own part: look further down
		else
			best = r.Position.Y; by = r.Instance
			break
		end
	end
	for _, s in (groundOnly and ctx.slabs or near(ctx, p, 2)) do
		if s ~= u and s.inst ~= u.inst and not s.plant and not s.flyer then
			local t = topAt(s, p)
			if t and t <= y0 + 0.01 and (not best or t > best) then best = t; by = s.inst end
		end
	end
	return best, by
end

------------------------------------------------------------------------------------------------ checks
function QA.checkFloatSink(ctx)
	local cfg = QA.cfg
	for _, u in ctx.units do
		if u.flyer or u.ground then continue end
		if u.box.size.Y < 0.15 then continue end
		local h = u.box.size.Y
		local pts = samples(u, 0.6)
		-- floating: closest support under the footprint (any solid but self/plants/markers)
		local minGap, supBy = math.huge, nil
		for _, p in pts do
			-- cast from above the asset: a ray that starts inside terrain (slightly sunk prop) misses the terrain
			local s, by = QA.supportAt(ctx, u, p, u.top + 0.5, false)
			if s then
				local g = u.bottom - s
				if g < minGap then minGap = g; supBy = by end
			end
		end
		if minGap > cfg.floatTol and minGap < 1e6 and u.natural then
			-- rocks/mesas in formations lean on each other (hull collision is bigger than the mesh): only a piece
			-- that touches no other rock and clears the terrain everywhere counts as floating
			local touching = false
			for _, v in near(ctx, u.box.cf.Position, math.max(u.box.size.X, u.box.size.Z)) do
				if v ~= u and (v.natural or v.building) then
					if distToOBB(v.box, u.box.cf.Position) < math.max(u.box.size.X, u.box.size.Z) / 2 + 0.5 then touching = true; break end
				end
			end
			local gMin = math.huge
			for _, p in pts do
				local g = QA.supportAt(ctx, u, p, u.top + 0.5, true)
				if g then gMin = math.min(gMin, u.bottom - g) end
			end
			if touching or gMin <= cfg.floatTol then minGap = 0 end
		end
		if minGap > cfg.floatTol and minGap < 1e6 and not u.building then
			add(ctx, "floating", u, "bottom above surface", minGap, ("snap down %.2f"):format(minGap),
				{ support = supBy and pathOf(supBy) or "", dy = -minGap })
		end
		-- sunk: ground (terrain/floors/slabs) above the bottom
		if not u.natural and not u.building then
			local sum, n = 0, 0
			for _, p in pts do
				local g = QA.supportAt(ctx, u, p, u.top + 0.5, true)
				if g and g < u.top + 0.4 then sum += (g - u.bottom); n += 1 end
			end
			if n >= 3 then
				local sink = sum / n
				local frac = u.plant and cfg.plantSinkFrac or cfg.sinkFrac
				if sink > 0.3 and sink > frac * h then
					add(ctx, "sunk", u, ("sunk %d%% of height"):format(math.floor(sink / h * 100)), sink,
						("raise %.2f"):format(sink), { dy = sink })
				end
				if sink > h + 0.2 then
					add(ctx, "leftover", u, "fully below ground", sink, "park or raise", {})
				end
			end
		end
	end
end

function QA.checkBuildingGaps(ctx)
	for _, u in ctx.units do
		if not u.building then continue end
		if u.box.size.X < 6 then continue end
		local pts = samples(u, nil, 16)
		local maxGap, worst = 0, nil
		local nGap = 0
		for _, p in pts do
			local g = QA.supportAt(ctx, u, p, u.bottom + 2, true)
			if g then
				local gap = u.bottom - g
				if gap > 0.5 then nGap += 1 end
				if gap > maxGap then maxGap = gap; worst = p end
			end
		end
		if maxGap > 0.5 then
			add(ctx, "building_gap", u, ("gap under foundation at %d/16 perimeter samples"):format(nGap), maxGap,
				nGap >= 12 and ("snap down %.2f"):format(maxGap) or "Blender: add plinth/skirt (terrain slopes away)",
				{ dy = (nGap >= 12) and -maxGap or nil })
		end
	end
end

-- modular runs: endpoint gaps + coplanar overlaps
local RUNS = {
	{ id = "den_border", match = { "den_border_segment", "den_border_pillar", "den_gate" }, linear = { "den_border_segment" },
		groupBy = "DenPlot", radius = 3 },
	{ id = "cliff_rim", match = { "hd_cliff_straight", "hd_cliff_end", "hd_cliff_corner", "hd_mesa" },
		linear = { "hd_cliff_straight" }, groupBy = "Rim", radius = 8 },
	{ id = "boardwalk", match = { "hd_boardwalk" }, linear = { "hd_boardwalk" }, radius = 3, axis = "X" },
	{ id = "pier", match = { "isl_pier" }, linear = { "isl_pier_straight" }, radius = 3 },
	{ id = "lobby", match = { "gp_lobby_wall", "gp_lobby_floor" }, linear = { "gp_lobby_wall" }, radius = 2 },
	{ id = "pen", match = { "gp_pen_wall", "gp_pen_corner_post", "gp_pen_exit_gate" }, linear = { "gp_pen_wall" }, radius = 2 },
}

local function groupKey(u, by)
	if not by then return "all" end
	local a = u.inst
	while a and a ~= workspace do
		if string.find(a.Name, by, 1, true) then return a:GetFullName() end
		a = a.Parent
	end
	return "none"
end

function QA.checkSeams(ctx)
	local cfg = QA.cfg
	for _, run in RUNS do
		local groups = {}
		for _, u in ctx.units do
			if any(u.base, run.match) then
				local k = groupKey(u, run.groupBy)
				groups[k] = groups[k] or {}
				table.insert(groups[k], u)
			end
		end
		for _, g in groups do
			for _, u in g do
				if not any(u.base, run.linear) then continue end
				local len = u.box.size.X
				local axis = u.box.cf.RightVector
				if u.box.size.Z > u.box.size.X then len = u.box.size.Z; axis = u.box.cf.LookVector end
				for _, sgn in { -1, 1 } do
					local ep = u.box.cf.Position + axis * (len / 2) * sgn
					local best, bu = math.huge, nil
					for _, v in g do
						if v ~= u then
							local d = distToOBB(v.box, ep)
							if d < best then best = d; bu = v end
						end
					end
					local seeThrough = true
					if best > cfg.seamTol and best <= run.radius and run.id == "cliff_rim" then
						-- staggered cliff segments overlap in depth: only a gap you can see through counts
						-- (rim meshes are CanQuery off, so the line of sight is tested against the rock OBBs; checked
						-- against screenshots 2026-12-06: staggered segments with an OBB behind them show no sky)
						seeThrough = false
						local front = u.frame.LookVector * -1
						local cands = near(ctx, ep, 80)
						for _, hgt in { 3, 8, 15 } do
							local covered = false
							local o = Vector3.new(ep.X, u.bottom + hgt, ep.Z) + front * (u.box.size.Z / 2 + 2)
							for s = 0, 70, 2 do
								local p = o - front * s
								for _, v in cands do
									if v.natural then
										local l = v.box.cf:PointToObjectSpace(p)
										local hh = v.box.size * 0.5
										if math.abs(l.X) < hh.X and math.abs(l.Y) < hh.Y and math.abs(l.Z) < hh.Z then covered = true; break end
									end
								end
								if covered then break end
							end
							if not covered then seeThrough = true; break end
						end
					end
					if best > cfg.seamTol and best <= run.radius and seeThrough then
						add(ctx, "seam", u, ("%s run gap to %s"):format(run.id, bu.name), best,
							("close %.2f (snap end to neighbour)"):format(best),
							{ run = run.id, neighbour = bu.path, dir = { axis.X * sgn, axis.Y * sgn, axis.Z * sgn } })
					end
				end
				-- coplanar overlap (z-fight)
				for _, v in g do
					if v ~= u and v.base == u.base and tostring(v.inst) >= tostring(u.inst) and v.inst ~= u.inst then
						if math.abs(v.box.cf.LookVector:Dot(u.box.cf.LookVector)) > 0.999 then
							local l = u.box.cf:PointToObjectSpace(v.box.cf.Position)
							local lenU = u.box.size.X
							if math.abs(l.Z) < 0.05 and math.abs(l.Y) < 0.05 and math.abs(l.X) > cfg.dupPosTol
								and math.abs(l.X) < lenU - 0.3 then
								add(ctx, "seam", u, "coplanar overlap (z-fight) with " .. v.name, lenU - math.abs(l.X),
									"offset 0.02 or trim overlap", { run = run.id, neighbour = v.path })
							end
						end
					end
				end
			end
		end
	end
	-- island tiles: AABB seams between neighbouring tiles
	local tiles = {}
	for _, u in ctx.units do if string.find(u.base, "crumbton_island_", 1, true) then table.insert(tiles, u) end end
	-- tiles are multi-material models: merge by model
	local byModel = {}
	for _, u in tiles do byModel[u.inst] = u end
	local tl = {}
	for _, u in byModel do table.insert(tl, u) end
	for i = 1, #tl do for j = i + 1, #tl do
		local a, b = tl[i], tl[j]
		local amn, amx = a.box.cf.Position - a.box.size / 2, a.box.cf.Position + a.box.size / 2
		local bmn, bmx = b.box.cf.Position - b.box.size / 2, b.box.cf.Position + b.box.size / 2
		local gx = math.max(bmn.X - amx.X, amn.X - bmx.X)
		local gz = math.max(bmn.Z - amx.Z, amn.Z - bmx.Z)
		local ovx, ovz = gx < 0, gz < 0
		if (ovz and gx > cfg.seamTol and gx < 6) or (ovx and gz > cfg.seamTol and gz < 6) then
			add(ctx, "seam", a, "island tile seam to " .. b.name, math.max(gx, gz), "Blender: tiles must share edges",
				{ run = "island_tiles", neighbour = b.path })
		end
	end end
end

local function nearestTrailDir(ctx, p)
	local best, bp = math.huge, nil
	for _, s in ctx.trailSegs do
		local a, b = s[1] * Vector3.new(1, 0, 1), s[2] * Vector3.new(1, 0, 1)
		local q = p * Vector3.new(1, 0, 1)
		local ab = b - a
		local t = ab.Magnitude > 0 and math.clamp((q - a):Dot(ab) / ab:Dot(ab), 0, 1) or 0
		local c = a + ab * t
		local d = (q - c).Magnitude
		if d < best then best = d; bp = c end
	end
	return bp, best
end

local function wallAt(ctx, u, p)
	-- a solid (building / cliff / hedge / big prop) occupies point p (excluding u)
	for _, v in near(ctx, p, 2) do
		if v ~= u and (v.building or v.natural or string.find(v.base, "hedge", 1, true)) and not v.ground
			and insideOBB(v.box, p, -0.1) then
			return v
		end
	end
	return nil
end

function QA.checkOrientation(ctx)
	local cfg = QA.cfg
	local tables = {}
	for _, u in ctx.units do if any(u.base, P.table) and not u.seat then table.insert(tables, u) end end
	for _, u in ctx.units do
		local c = u.box.cf.Position
		local front = u.frame.LookVector * -1 -- pivot local +Z
		if u.seat then
			local best, bt = cfg.seatTableRadius, nil
			for _, t in tables do
				if t.inst ~= u.inst then
					local d = distToOBB(t.box, c)
					if d < best then best = d; bt = t end
				end
			end
			if bt then
				local want = bt.box.cf.Position - c
				local err = yawErrSigned(front, want)
				if math.abs(err) > cfg.seatAngleTol then
					add(ctx, "orient", u, ("seat faces away from %s"):format(bt.name), math.abs(err),
						("rotate %.0f deg to face it"):format(err), { rot = err, target = bt.path })
				end
			else
				local y = u.bottom + 1.5
				local pf = Vector3.new(c.X, y, c.Z) + front * (u.box.size.Z / 2 + 1.5)
				local pb = Vector3.new(c.X, y, c.Z) - front * (u.box.size.Z / 2 + 1.5)
				local wf, wb = wallAt(ctx, u, pf), wallAt(ctx, u, pb)
				if wf and not wb then
					add(ctx, "orient", u, "seat faces into " .. wf.name, 180, "rotate 180", { rot = 180, target = wf.path })
				end
			end
		end
		if any(u.base, P.wallSign) then
			local pf = c + front * (u.box.size.Z / 2 + 1)
			local pb = c - front * (u.box.size.Z / 2 + 1)
			local wf, wb = wallAt(ctx, u, pf), wallAt(ctx, u, pb)
			if wf and not wb then
				add(ctx, "orient", u, "sign faces the wall " .. wf.name, 180, "rotate 180", { rot = 180, target = wf.path })
			end
		end
		if u.base == "den_gate" then
			-- gate front = LookVector; plot outward = gate - plot centre; trail = nearest trail point
			local plot = u.inst:FindFirstAncestorWhichIsA("Model")
			while plot and not CS:HasTag(plot, "DenPlot") do plot = plot.Parent and plot.Parent:FindFirstAncestorWhichIsA("Model") end
			if plot then
				local out = c - plot:GetPivot().Position
				local err = yawErrSigned(u.frame.LookVector, out)
				if math.abs(err) > cfg.gateAngleTol then
					add(ctx, "orient", u, "den gate not facing out of its plot", math.abs(err), "rotate (marker-bound: report only)",
						{ markerBound = true })
				end
				local tp, td = nearestTrailDir(ctx, c)
				if tp and td < 120 then
					local err2 = yawErrSigned(u.frame.LookVector, tp - c * Vector3.new(1, 0, 1))
					if math.abs(err2) > 60 then
						add(ctx, "orient", u, ("den gate %.0f deg off its nearest trail (%.0f studs)"):format(err2, td),
							math.abs(err2), "trail re-route (report only; gates are plot-bound)", { markerBound = true })
					end
				end
			end
		end
		if any(u.base, P.lamp) then
			local arm = (u.base == "hd_lantern_post") and u.frame.RightVector or front
			local tip, base = c + arm * 2, c
			if #ctx.trailSegs > 0 and u.base == "hd_lantern_post" then
				local _, dt = nearestTrailDir(ctx, tip)
				local _, db = nearestTrailDir(ctx, base)
				if db < 20 and dt > db + 0.5 then
					add(ctx, "orient", u, "lantern arm points away from the trail", 180, "rotate 180", { rot = 180 })
				end
			else
				local wt, wb = wallAt(ctx, u, tip + Vector3.new(0, 3, 0)), nil
				local bt = c - arm * 2
				wb = wallAt(ctx, u, bt + Vector3.new(0, 3, 0))
				if wt and not wb then
					add(ctx, "orient", u, "lamp arm overhangs " .. wt.name .. " not the road", 180, "rotate 180", { rot = 180 })
				end
			end
		end
		if any(u.base, P.counter) and not u.seat then
			local pf = Vector3.new(c.X, u.bottom + 2, c.Z) + front * (u.box.size.Z / 2 + 2)
			local pb = Vector3.new(c.X, u.bottom + 2, c.Z) - front * (u.box.size.Z / 2 + 2)
			local wf, wb = wallAt(ctx, u, pf), wallAt(ctx, u, pb)
			if wf and not wb then
				add(ctx, "orient", u, "counter customer side blocked by " .. wf.name, 180, "rotate 180", { rot = 180 })
			end
		end
		if any(u.base, P.boat) then
			local best, bp = 25, nil
			for _, v in near(ctx, c, 25) do
				if any(v.base, P.pier) then
					local d = distToOBB(v.box, c)
					if d < best then best = d; bp = v end
				end
			end
			if bp then
				local a = angleBetween(u.box.size.X > u.box.size.Z and u.box.cf.RightVector or u.box.cf.LookVector,
					bp.box.size.X > bp.box.size.Z and bp.box.cf.RightVector or bp.box.cf.LookVector)
				local dev = math.min(a % 90, 90 - a % 90)
				if dev > 12 then
					add(ctx, "orient", u, "boat not aligned with pier " .. bp.name, dev, ("rotate %.0f deg"):format(dev),
						{ rot = (a % 90 < 45) and -(a % 90) or (90 - a % 90) })
				end
				if best > 4 then
					add(ctx, "orient", u, "boat moored off the pier", best, "move alongside", {})
				end
			end
		end
	end
	-- WorkSpots (townsfolk): look toward the nearest counter, standing behind it
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and string.find(d.Name, "WorkSpot", 1, true) then
			local best, bt = 12, nil
			for _, t in near(ctx, d.Position, 12) do
				if any(t.base, P.counter) or any(t.base, P.table) then
					local dd = distToOBB(t.box, d.Position)
					if dd < best then best = dd; bt = t end
				end
			end
			if bt then
				local err = yawErrSigned(d.CFrame.LookVector, bt.box.cf.Position - d.Position)
				if math.abs(err) > 45 then
					add(ctx, "orient", nil, "WorkSpot not facing " .. bt.name, math.abs(err), "rotate marker (marker: report)",
						{ path = pathOf(d), pos = { math.floor(d.Position.X), math.floor(d.Position.Y), math.floor(d.Position.Z) }, markerBound = true })
				end
			end
		end
	end
end

function QA.checkIntersections(ctx)
	for _, u in ctx.units do
		if u.flyer or u.ground or u.building or u.natural then continue end
		local isTree = string.find(u.base, "tree", 1, true) or string.find(u.base, "willow", 1, true)
			or string.find(u.base, "palm", 1, true)
		local solid = any(u.base, P.solidProp) or u.seat or isTree
		if not solid then continue end
		local c = u.box.cf.Position
		local s = u.box.size
		local probe = isTree and Vector3.new(s.X * 0.15, s.Y * 0.8, s.Z * 0.15) or s * 0.7
		local pc = c + Vector3.new(0, 0.3, 0)
		local hit
		for _, v in near(ctx, c, math.max(s.X, s.Z)) do
			if v ~= u and (v.building or (not v.plant and not v.ground and not v.flyer and not v.natural and any(v.base, P.solidProp)))
				and v.inst ~= u.inst and not v.inst:IsAncestorOf(u.inst) then
				-- OBB-vs-OBB overlap via probe corners
				local h = probe / 2
				local inside = 0
				for _, sx in { -1, 1 } do for _, sz in { -1, 1 } do
					local p = (u.box.cf * CFrame.new(h.X * sx, 0.3, h.Z * sz)).Position
					if v.building then
						-- buildings: use their Collision parts (walls) not the whole OBB (interiors are hollow)
						local col = v.inst:FindFirstChild("Collision")
						if col then
							for _, cp in col:GetChildren() do
								if cp:IsA("BasePart") and not string.find(low(cp.Name), "floor") then
									local l = cp.CFrame:PointToObjectSpace(p)
									local hh = cp.Size / 2
									if math.abs(l.X) < hh.X and math.abs(l.Y) < hh.Y and math.abs(l.Z) < hh.Z then inside += 1; break end
								end
							end
						elseif insideOBB(v.box, p, -0.2) and v.box.size.X < 40 then
							inside += 1
						end
					elseif insideOBB(v.box, p, -0.15) then
						inside += 1
					end
				end end
				if inside >= 2 then hit = v; break end
			end
		end
		if hit then
			local away = horiz(c - hit.box.cf.Position)
			add(ctx, "intersect", u, (isTree and "tree through " or "clips into ") .. hit.name, 0,
				"nudge out of " .. hit.name, { other = hit.path, away = { away.X, 0, away.Z } })
		end
	end
	-- gameplay markers buried in geometry
	local markerTags = { "DoorPath", "LoosePile", "RideDock", "TrolleyPad", "TunnelArrival", "TrailNode", "CrumbJar" }
	local seen = {}
	local function checkMarker(m)
		if seen[m] then return end
		seen[m] = true
		local p = m:IsA("Model") and m:GetPivot().Position or m.Position
		local probe = Vector3.new(p.X, (m:IsA("BasePart") and (m.Position.Y - m.Size.Y / 2) or p.Y) + 1.6, p.Z)
		if not ctx.opMarkers then
			local op = OverlapParams.new()
			op.FilterType = Enum.RaycastFilterType.Exclude
			local ex = table.clone(ctx.markerParts)
			for _, pp in ctx.plantParts do table.insert(ex, pp) end
			op.FilterDescendantsInstances = ex
			ctx.opMarkers = op
		end
		local parts = workspace:GetPartBoundsInRadius(probe, 0.6, ctx.opMarkers)
		local blocker
		-- precise test: the probe point is inside a candidate's collision geometry when rays cast from 5 sides
		-- (4 horizontal + above) toward the point all hit that candidate before reaching it (AABB alone lies)
		local rpi = RaycastParams.new()
		rpi.FilterType = Enum.RaycastFilterType.Include
		for _, bp in parts do
			if bp.CanCollide and bp.CanQuery and bp ~= m and not bp:IsDescendantOf(m) and not bp:IsA("Terrain") then
				rpi.FilterDescendantsInstances = { bp }
				local hits = 0
				for _, dir in { Vector3.xAxis, -Vector3.xAxis, Vector3.zAxis, -Vector3.zAxis, Vector3.yAxis } do
					local o = probe + dir * 80
					if workspace:Raycast(o, probe - o, rpi) then hits += 1 else break end
				end
				if hits == 5 then blocker = bp; break end
			end
		end
		if not blocker then
			local reg = Region3.new(probe - Vector3.new(0.5, 0.5, 0.5), probe + Vector3.new(0.5, 0.5, 0.5)):ExpandToGrid(4)
			local _, occ = workspace.Terrain:ReadVoxels(reg, 4)
			local o = occ[1] and occ[1][1] and occ[1][1][1] or 0
			if o > 0.6 then blocker = workspace.Terrain end
		end
		if blocker then
			add(ctx, "intersect", nil, "marker buried/blocked by " .. blocker.Name, 0, "nudge marker out (minimal)",
				{ path = pathOf(m), pos = { math.floor(p.X), math.floor(p.Y), math.floor(p.Z) }, marker = true, other = pathOf(blocker) })
		end
	end
	for _, t in markerTags do for _, m in CS:GetTagged(t) do if m:IsDescendantOf(workspace) then checkMarker(m) end end end
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and (string.find(d.Name, "WorkSpot", 1, true) or string.find(d.Name, "SnackSpawn", 1, true)
			or string.find(d.Name, "Hangout", 1, true) or string.find(d.Name, "HomeDoor", 1, true)
			or string.find(d.Name, "TutorialMarker", 1, true) or string.find(d.Name, "PatrolBeacon", 1, true)) then
			checkMarker(d)
		end
	end
end

function QA.checkScale(ctx)
	local cfg = QA.cfg
	local fam = {}
	for _, u in ctx.units do
		if u.natural or u.plant or u.ground or u.building then continue end
		for _, p in u.parts do
			local ms = p.MeshSize
			if ms.X > 0.01 and ms.Y > 0.01 and ms.Z > 0.01 then
				local sc = p.Size / ms
				local k = p.Name
				fam[k] = fam[k] or {}
				table.insert(fam[k], { u = u, s = (sc.X + sc.Y + sc.Z) / 3, sc = sc })
			end
		end
	end
	local flagged = {}
	for k, l in fam do
		if #l >= 3 then
			local arr = {}
			for _, e in l do table.insert(arr, e.s) end
			table.sort(arr)
			local med = arr[math.ceil(#arr / 2)]
			for _, e in l do
				local r = e.s / med
				if (r > 1 + cfg.scaleTol or r < 1 / (1 + cfg.scaleTol)) and not flagged[e.u] then
					flagged[e.u] = true
					add(ctx, "scale", e.u, ("%.2fx the %s family median"):format(r, k), r,
						("rescale to %.2f"):format(med), { ratio = r })
				end
			end
		end
		for _, e in l do
			local mx = math.max(e.sc.X, e.sc.Y, e.sc.Z)
			local mn = math.min(e.sc.X, e.sc.Y, e.sc.Z)
			if mn > 0 and mx / mn > cfg.stretchTol and not flagged[e.u] then
				flagged[e.u] = true
				add(ctx, "scale", e.u, ("non-uniform stretch %.2f (x%.2f y%.2f z%.2f)"):format(mx / mn, e.sc.X, e.sc.Y, e.sc.Z),
					mx / mn, "report (could be intentional)", { stretch = true })
			end
		end
	end
end

function QA.checkLeftovers(ctx)
	local cfg = QA.cfg
	-- visible non-mesh parts
	for _, d in workspace:GetDescendants() do
		if d:IsA("BasePart") and not d:IsA("MeshPart") and not d:IsA("Terrain") and d.Transparency < 0.98
			and not d:IsDescendantOf(workspace.CurrentCamera) then
			local hasGui = d:FindFirstChildWhichIsA("SurfaceGui") or d:FindFirstChildWhichIsA("Decal")
			add(ctx, "leftover", nil, ("visible %s (%s)%s"):format(d.ClassName, d.Material.Name, hasGui and " with GUI/decal" or ""),
				d.Transparency, "Blender-only rule: replace with mesh or make invisible proxy",
				{ path = pathOf(d), pos = { math.floor(d.Position.X), math.floor(d.Position.Y), math.floor(d.Position.Z) }, visiblePart = true })
		end
	end
	-- duplicates
	local buckets = {}
	for _, u in ctx.units do
		local p = u.pivot.Position
		local k = u.base .. "|" .. math.floor(p.X * 5 + 0.5) .. "|" .. math.floor(p.Y * 5 + 0.5) .. "|" .. math.floor(p.Z * 5 + 0.5)
		if buckets[k] and buckets[k].pivot.LookVector:Dot(u.pivot.LookVector) > 0.99 then
			add(ctx, "leftover", u, "duplicate stacked copy of " .. buckets[k].path, 0, "park in PendingAssets.QA_Duplicates",
				{ duplicate = true, keep = buckets[k].path })
		else
			buckets[k] = buckets[k] or u
		end
	end
	-- out of bounds / below water
	local b = ctx.bounds
	for _, u in ctx.units do
		local c = u.box.cf.Position
		if b and not (u.natural or string.find(u.path, "Horizon", 1, true) or string.find(low(u.base), "ocean", 1, true)) then
			if c.X < b[1] or c.X > b[2] or c.Z < b[3] or c.Z > b[4] then
				add(ctx, "leftover", u, "outside the map bounds", 0, "park or move in", { oob = true })
			end
		end
		if cfg.waterLevel and u.top < cfg.waterLevel - 0.5 and not (u.natural or any(u.base, P.boat)
			or string.find(u.base, "pier", 1, true) or string.find(u.base, "crumbton_island", 1, true)
			or string.find(low(u.base), "foam", 1, true) or string.find(low(u.base), "ocean", 1, true)) then
			add(ctx, "leftover", u, "fully below the water plane", cfg.waterLevel - u.top, "park or raise", {})
		end
	end
end

-- known mesh-level issues (verified in the Blender sources; Studio cannot fix them)
QA.knownMesh = {
	{ match = "dt_cafe_set", issue = "cafe chairs baked into the table mesh face AWAY from the table (k_cafe_set rotates each chair by a+90 deg; sitter faces local -Y, so -Y maps to (cos a, sin a) = outward). Fix in assets/blender/build_crumbton_island.py k_cafe_set: rotate_mb(ch, degrees(a) - 90), re-export dt_cafe_set + LOD1, re-upload, swap MeshIds.", value = 180 },
}
function QA.checkKnownMesh(ctx)
	for _, k in QA.knownMesh do
		local n = 0
		for _, u in ctx.units do
			if u.base == k.match then
				n += 1
				add(ctx, "mesh", u, k.issue, k.value, "Blender (mesh-level)", { meshLevel = true })
			end
		end
	end
end

------------------------------------------------------------------------------------------------ run
function QA.scan(opts)
	local ctx = QA.context(opts)
	QA.checkFloatSink(ctx); task.wait()
	QA.checkBuildingGaps(ctx); task.wait()
	QA.checkSeams(ctx); task.wait()
	QA.checkOrientation(ctx); task.wait()
	QA.checkIntersections(ctx); task.wait()
	QA.checkScale(ctx); task.wait()
	QA.checkLeftovers(ctx)
	QA.checkKnownMesh(ctx)
	return ctx
end

function QA.report(ctx, maxPerCat)
	maxPerCat = maxPerCat or QA.cfg.maxFindingsPerCat
	local per, out = {}, {}
	-- worst first per category
	table.sort(ctx.findings, function(a, b)
		local va = type(a.value) == "number" and a.value or 0
		local vb = type(b.value) == "number" and b.value or 0
		return va > vb
	end)
	for _, f in ctx.findings do
		per[f.cat] = (per[f.cat] or 0) + 1
		if per[f.cat] <= maxPerCat then
			local g = {}
			for k, v in f do if k ~= "_u" then g[k] = v end end
			table.insert(out, g)
		end
	end
	return { place = game.Name, placeId = game.PlaceId, units = #ctx.units, counts = ctx.counts, findings = out }
end

function QA.main(opts)
	local ctx = QA.scan(opts)
	return HttpService:JSONEncode(QA.report(ctx))
end

-- helpers exposed so a session can keep the scanner in _G.QA and patch single checks without re-pasting
QA._h = { near = near, add = add, insideOBB = insideOBB, distToOBB = distToOBB, topAt = topAt, horiz = horiz,
	yawErrSigned = yawErrSigned, angleBetween = angleBetween, samples = samples, wallAt = wallAt, any = any, P = P,
	pathOf = pathOf, nearestTrailDir = nearestTrailDir, low = low, RUNS = RUNS, groupKey = groupKey }
_G.QA = QA

return QA.main() -- QA_MAIN
