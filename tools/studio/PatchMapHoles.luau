-- PatchMapHoles (Studio command bar / MCP, Edit mode). Owner feedback #2 A3: seams between the island ground meshes
-- (curb vs road, road edge at the shore) let players see the sky or water through them, and in places slip under.
-- Fix: a thin opaque, colliding "underlay" sheet just below every street-level ground cell, so a seam shows a dark
-- ground colour instead of sky and nobody can fall through.
-- Steps:
--   1. Scan a STEP-stud grid top-down. Keep cells whose first visible hit is an island ground mesh
--      (crumbton_island_*) with a surface height between LOW and HIGH.
--   2. Skip cells within KEEP_OUT studs of tunnels and lobbies (tags below), so their openings stay open.
--   3. Merge runs of similar height into rectangles.
--   4. Place each rectangle's top 0.35 below its lowest cell.
-- Output: StaticGeometry.MapHolePatch, which is rebuilt on every run; the previous folder is parked in
-- ServerStorage.PendingAssets as MapHolePatch_old_<time>. UnderMapService (server) is the runtime safety net.
-- AFTER EVERY RUN: run tools/studio/HideExposedUnderlay.luau (feedback #3). The strips reach under the grass lip at
-- the coast and show from the sea as a black stepped ledge; that pass makes the edge runs invisible colliders.
local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local STEP, LOW, HIGH, KEEP_OUT = 4, -0.6, 2.5, 14
local X0, X1, Z0, Z1 = -110, 932, -510, 477
local KEEP_TAGS = { "TunnelLobby", "BurrowTunnel", "TunnelArrival", "BurrowRing", "HollowGate", "GadgetBurrow" }

local keep: { Vector3 } = {}
for _, t in KEEP_TAGS do
	for _, p in CS:GetTagged(t) do
		if p:IsA("BasePart") then
			table.insert(keep, p.Position)
		end
	end
end
for _, d in workspace.StaticGeometry:GetDescendants() do
	if d:IsA("Model") and string.find(d.Name, "tunnel_mouth", 1, true) then
		table.insert(keep, d:GetPivot().Position)
	end
end
local function nearKeep(p: Vector3): boolean
	for _, k in keep do
		if (Vector3.new(k.X, 0, k.Z) - Vector3.new(p.X, 0, p.Z)).Magnitude < KEEP_OUT then
			return true
		end
	end
	return false
end

local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
local function ground(x: number, z: number): number?
	local ex = {}
	for _ = 1, 6 do
		params.FilterDescendantsInstances = ex
		local h = workspace:Raycast(Vector3.new(x, 70, z), Vector3.new(0, -130, 0), params)
		if not h or h.Instance:IsA("Terrain") then
			return nil
		end
		local inst = h.Instance
		if inst.Transparency >= 0.99 or not inst:IsA("MeshPart") or string.find(inst.Name, "Leaves", 1, true) then
			table.insert(ex, inst)
		elseif string.sub(inst.Name, 1, 15) == "crumbton_island" then
			return if h.Position.Y >= LOW and h.Position.Y <= HIGH then h.Position.Y else nil
		else
			table.insert(ex, inst) -- props, buildings: look for the ground under them
		end
	end
	return nil
end

local nx, nz = math.floor((X1 - X0) / STEP), math.floor((Z1 - Z0) / STEP)
-- pass 1: sample every cell; pass 2 keeps only cells whose 4 neighbours are ground too, so no sheet pokes out past
-- a shoreline or a plaza edge
local cells: { [number]: { [number]: number? } } = {}
for i = -1, nx + 1 do
	cells[i] = {}
	for j = -1, nz + 1 do
		local x, z = X0 + i * STEP, Z0 + j * STEP
		cells[i][j] = if nearKeep(Vector3.new(x, 0, z)) then nil else ground(x, z)
	end
	if i % 6 == 0 then
		task.wait()
	end
end
local function cellY(i: number, j: number): number?
	local y = cells[i] and cells[i][j]
	if not y then
		return nil
	end
	for _, d in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do
		local n = cells[i + d[1]] and cells[i + d[1]][j + d[2]]
		if not n or math.abs(n - y) > 1.5 then
			return nil
		end
	end
	return y
end
local rects = {}
local open: { [string]: any } = {} -- runs from the previous column, keyed by "j0_j1"
for i = 0, nx do
	local runs = {}
	local cur = nil
	for j = 0, nz + 1 do
		local y = if j <= nz then cellY(i, j) else nil
		if y and cur and math.abs(y - cur.min) < 0.8 then
			cur.j1 = j
			cur.min = math.min(cur.min, y)
		else
			if cur then
				table.insert(runs, cur)
			end
			cur = if y then { j0 = j, j1 = j, min = y } else nil
		end
	end
	local nextOpen = {}
	for _, r in runs do
		local key = r.j0 .. "_" .. r.j1
		local prev = open[key]
		if prev and math.abs(prev.min - r.min) < 0.8 then
			prev.i1 = i
			prev.min = math.min(prev.min, r.min)
			nextOpen[key] = prev
		else
			local rect = { i0 = i, i1 = i, j0 = r.j0, j1 = r.j1, min = r.min }
			table.insert(rects, rect)
			nextOpen[key] = rect
		end
	end
	open = nextOpen
	if i % 6 == 0 then
		task.wait()
	end
end

local old = workspace.StaticGeometry:FindFirstChild("MapHolePatch")
if old then
	local pa = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	pa.Name = "PendingAssets"
	pa.Parent = SS
	old.Name = "MapHolePatch_old_" .. os.time()
	old.Parent = pa
end
local folder = Instance.new("Folder")
folder.Name = "MapHolePatch"
local n = 0
for _, r in rects do
	local sx = (r.i1 - r.i0 + 1) * STEP
	local sz = (r.j1 - r.j0 + 1) * STEP
	local top = r.min - 0.35
	local p = Instance.new("Part")
	p.Name = "Underlay"
	p.Anchored = true
	p.CanCollide = true
	p.CanQuery = true
	p.CanTouch = false
	p.CastShadow = false
	p.Material = Enum.Material.SmoothPlastic
	p.Color = Color3.fromRGB(58, 56, 62)
	p.Size = Vector3.new(sx, 1, sz)
	p.Position = Vector3.new(X0 + (r.i0 + r.i1) / 2 * STEP, top - 0.5, Z0 + (r.j0 + r.j1) / 2 * STEP)
	p.Parent = folder
	n += 1
end
folder.Parent = workspace.StaticGeometry

-- Pass 2 (added after the first run): on gentle hills a 4-stud cell can miss a dip, so a sheet poked through the
-- ground. Re-sample every sheet on a 1-stud grid and lower its top to 0.35 below the lowest ground point under it.
local lowered = 0
params.FilterDescendantsInstances = { folder }
for _, p in folder:GetChildren() do
	local lo = math.huge
	local half = p.Size / 2
	for x = -half.X, half.X, 1 do
		for z = -half.Z, half.Z, 1 do
			local y = ground(p.Position.X + x, p.Position.Z + z)
			if y and y < lo then
				lo = y
			end
		end
	end
	local top = p.Position.Y + 0.5
	if lo < math.huge and top > lo - 0.35 then
		p.Position = Vector3.new(p.Position.X, lo - 0.35 - 0.5, p.Position.Z)
		lowered += 1
	end
	task.wait()
end
return n .. " underlay sheets, " .. lowered .. " lowered"
