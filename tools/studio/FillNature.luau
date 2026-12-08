--!nocheck
--[[
FillNature.luau (owner feedback #2 D17, 2026-12-06). Run in the EDIT datamodel of Crumbton (Studio MCP execute_luau).

"Fill the dead areas on the main map with nature: spread out trees and the existing nature assets, without clumping,
and keep the frame rate in budget."

What it does
  * Clones the existing Blender foliage already in the place (fol_tree_shade / blossom / sapling, fol_bush_round /
    flowering, fol_grass_tall, fol_flowers_sunny / berry). Nothing new is modelled; WindSway tags and the shared
    FoliageAtlas SurfaceAppearance come with the clone, so WindController sways them (it is capped at 150 parts
    within 120 studs, so more foliage does not mean more sway work).
  * Poisson-disk dart throwing over the island: every pick keeps a minimum distance from every other tree (and from
    the foliage already on the map), so the fill is even, never clumped, and leaves open lawn between trees.
  * A spot is used only if it is open lawn: the ray down hits a "*_IslandGrass" ground part (never a path, paver,
    road, beach or roof), a ring of rays round it is grass too (so canopies stay off paths), the ground is flat, the
    trunk and canopy volumes hit no other part (buildings, lamps, fences, heist sites), and it is clear of every
    Interactables / SpawnLocations part (gameplay points stay open).
  * Budget: CAP counts below (about 75k extra tris at the defaults). Bushes, grass and flowers cast no shadow.
  * Output: workspace.StaticGeometry.NatureFill/{Trees,Bushes,Small}. Seeded, so a re-run gives the same layout.
    Idempotent: an older NatureFill is parked in ServerStorage.PendingAssets.NatureFill_Old, never deleted.
Globals you may set first: SEED (number), DRY = true (count only, place nothing).
]]

local SS = game:GetService("ServerStorage")

local SEED = SEED or 20261207
local DRY = DRY == true

local CAP = { tree = 70, bush = 60, small = 80 }
local MIX = {
	tree = { { "fol_tree_shade", 0.45 }, { "fol_tree_blossom", 0.25 }, { "fol_tree_sapling", 0.30 } },
	bush = { { "fol_bush_round", 0.6 }, { "fol_bush_flowering", 0.4 } },
	small = { { "fol_grass_tall", 0.5 }, { "fol_flowers_sunny", 0.25 }, { "fol_flowers_berry", 0.25 } },
}
-- min spacing (studs): same layer, and from the layers above it
local SPACE = { tree = 34, bush = 16, small = 9 }
local FROM_TREE = { bush = 9, small = 6 }
local FROM_BUSH = { small = 5 }
-- open lawn needed round the spot (ray ring radius) and the volume that must be free of other parts
local RING = { tree = 7, bush = 4, small = 2 }
local VOL = { -- {radius, y0, y1} above ground
	tree = { 3, 0.5, 7 }, bush = { 2.5, 0.5, 4 }, small = { 1.5, 0.5, 2 },
}
local CANOPY = { fol_tree_shade = { 8, 9, 26 }, fol_tree_blossom = { 6.5, 7, 18 }, fol_tree_sapling = { 3.5, 5, 11 } }
local SCALE = { tree = { 0.9, 1.15 }, bush = { 0.8, 1.1 }, small = { 0.85, 1.2 } }
local TRIS = { fol_tree_shade = 870, fol_tree_blossom = 810, fol_tree_sapling = 388, fol_bush_round = 470,
	fol_bush_flowering = 346, fol_grass_tall = 72, fol_flowers_sunny = 92, fol_flowers_berry = 92 }
local KEEP_OUT = 10 -- studs from any Interactables / SpawnLocations part
local BOX = { -100, 890, -500, 425 } -- island x0, x1, z0, z1
local TRIES = { tree = 6000, bush = 6000, small = 6000 }

local rng = Random.new(SEED)
local log = {}
local function say(s) table.insert(log, s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end

local sg = workspace.StaticGeometry

-- templates: first existing model of each name
local templates = {}
for _, d in sg:GetDescendants() do
	if d:IsA("Model") and TRIS[d.Name] and not templates[d.Name] and not d:FindFirstAncestor("NatureFill") then
		templates[d.Name] = d
	end
end
for name in TRIS do assert(templates[name], "missing template " .. name) end

-- park the old fill
local old = sg:FindFirstChild("NatureFill")
if old and not DRY then
	old:SetAttribute("ParkedFrom", old.Parent:GetFullName())
	old.Name = "NatureFill_" .. os.date("%H%M%S")
	old.Parent = folder(folder(SS, "PendingAssets"), "NatureFill_Old")
end

-- spatial hash of placed points per layer (existing foliage counts too)
local CELL = 40
local pts = { tree = {}, bush = {}, small = {} }
local function k(i, j) return i * 100003 + j end
local function addPt(layer, x, z)
	local key = k(math.floor(x / CELL), math.floor(z / CELL))
	local c = pts[layer][key]; if not c then c = {}; pts[layer][key] = c end
	table.insert(c, Vector2.new(x, z))
end
local function near(layer, x, z, r)
	for i = math.floor((x - r) / CELL), math.floor((x + r) / CELL) do
		for j = math.floor((z - r) / CELL), math.floor((z + r) / CELL) do
			local c = pts[layer][k(i, j)]
			if c then for _, p in c do if (p.X - x) ^ 2 + (p.Y - z) ^ 2 < r * r then return true end end end
		end
	end
	return false
end
local LAYER_OF = { fol_tree_shade = "tree", fol_tree_blossom = "tree", fol_tree_sapling = "tree", fol_tree_palm_twin = "tree",
	fol_bush_round = "bush", fol_bush_flowering = "bush", fol_hedge_trimmed = "bush", fol_planter_pot = "bush" }
local existing = 0
for _, d in sg:GetDescendants() do
	if d:IsA("Model") and d.Name:match("^fol_") then
		local p = d:GetPivot().Position
		addPt(LAYER_OF[d.Name] or "small", p.X, p.Z); existing += 1
	end
end
-- gameplay keep-out parts (Interactables, spawns), hashed by position
local keep = {}
local function addKeep(root)
	for _, d in root:GetDescendants() do
		if d:IsA("BasePart") then
			local key = k(math.floor(d.Position.X / CELL), math.floor(d.Position.Z / CELL))
			local c = keep[key]; if not c then c = {}; keep[key] = c end
			table.insert(c, d)
		end
	end
end
addKeep(workspace.Interactables); addKeep(workspace.SpawnLocations)
local function nearKeep(x, z, r)
	for i = math.floor((x - r - 30) / CELL), math.floor((x + r + 30) / CELL) do
		for j = math.floor((z - r - 30) / CELL), math.floor((z + r + 30) / CELL) do
			local c = keep[k(i, j)]
			if c then
				for _, p in c do
					local lp = p.CFrame:PointToObjectSpace(Vector3.new(x, p.Position.Y, z))
					local h = p.Size / 2
					local dx = math.max(math.abs(lp.X) - h.X, 0)
					local dz = math.max(math.abs(lp.Z) - h.Z, 0)
					if dx * dx + dz * dz < r * r then return true end
				end
			end
		end
	end
	return false
end

-- ground + clearance queries
local rayP = RaycastParams.new()
rayP.FilterType = Enum.RaycastFilterType.Exclude
rayP.FilterDescendantsInstances = { workspace.Interactables, workspace.SpawnLocations }
local ovP = OverlapParams.new()
ovP.FilterType = Enum.RaycastFilterType.Exclude
ovP.FilterDescendantsInstances = { workspace.Terrain, sg.Island }
local fol = {}
for _, d in sg:GetDescendants() do
	if d:IsA("BasePart") and (d.Name:match("^fol_") or (d.Name == "Collision" and d.Parent and d.Parent.Name:match("^fol_"))) then
		table.insert(fol, d)
	end
end
ovP:AddToFilter(fol) -- foliage spacing is handled by the point hash, not by overlap

-- Beaches: the flat sand at Bakery Beach etc. is drawn on the IslandGrass top, with the
-- *_IslandSand / *_IslandSandWet skirt underneath, so the top hit alone says "grass".
-- Owner rule: no trees/bushes/clumps on any beach. Reject any point with a sand layer
-- under it or within 16 studs of one.
local islandOnly = RaycastParams.new()
islandOnly.FilterType = Enum.RaycastFilterType.Include
islandOnly.FilterDescendantsInstances = { sg.Island }
local function sandUnder(x, z)
	local origin = Vector3.new(x, 400, z)
	for _ = 1, 6 do
		local r = workspace:Raycast(origin, Vector3.new(0, -500, 0), islandOnly)
		if not r then return false end
		if r.Instance.Name:match("_IslandSand") then return true end
		origin = r.Position - Vector3.new(0, 0.05, 0)
	end
	return false
end
local function nearBeach(x, z)
	if sandUnder(x, z) then return true end
	for _, rad in { 8, 12, 16 } do
		for k = 0, 7 do
			local a = k * math.pi / 4
			if sandUnder(x + math.cos(a) * rad, z + math.sin(a) * rad) then return true end
		end
	end
	return false
end

local function grassAt(x, z)
	local r = workspace:Raycast(Vector3.new(x, 400, z), Vector3.new(0, -500, 0), rayP)
	if r and r.Instance.Name:match("_IslandGrass$") and r.Normal.Y > 0.9 and not nearBeach(x, z) then
		return r.Position.Y
	end
	return nil
end
local function volFree(x, y, z, rad, y0, y1)
	local cf = CFrame.new(x, y + (y0 + y1) / 2, z)
	return #workspace:GetPartBoundsInBox(cf, Vector3.new(rad * 2, y1 - y0, rad * 2), ovP) == 0
end

local function pick(layer)
	local u, acc = rng:NextNumber(), 0
	for _, e in MIX[layer] do acc += e[2]; if u <= acc then return e[1] end end
	return MIX[layer][#MIX[layer]][1]
end

local out = (not DRY) and folder(sg, "NatureFill") or nil
local groups = { tree = "Trees", bush = "Bushes", small = "Small" }
local stats = { tris = 0 }
local function place(layer)
	local got, tries = 0, 0
	while got < CAP[layer] and tries < TRIES[layer] do
		tries += 1
		if tries % 400 == 0 then task.wait() end
		local x = rng:NextNumber(BOX[1], BOX[2])
		local z = rng:NextNumber(BOX[3], BOX[4])
		local asset = pick(layer)
		local s = SCALE[layer][1] + (SCALE[layer][2] - SCALE[layer][1]) * rng:NextNumber()
		local yaw = rng:NextNumber(0, math.pi * 2)
		local es = s * templates[asset]:GetScale() -- footprint checks use the real (template x pick) scale
		local ok = not near(layer, x, z, SPACE[layer])
		if ok and FROM_TREE[layer] then ok = not near("tree", x, z, FROM_TREE[layer]) end
		if ok and FROM_BUSH[layer] then ok = not near("bush", x, z, FROM_BUSH[layer]) end
		if ok then ok = not nearKeep(x, z, KEEP_OUT) end
		local y = ok and grassAt(x, z) or nil
		if y then
			local rr = RING[layer] * es
			for a = 0, 7 do
				local gy = grassAt(x + math.cos(a * math.pi / 4) * rr, z + math.sin(a * math.pi / 4) * rr)
				if not gy or math.abs(gy - y) > 1.2 then y = nil; break end
			end
		end
		if y then
			local v = VOL[layer]
			if not volFree(x, y, z, v[1] * es, v[2] * es, v[3] * es) then y = nil end
		end
		if y and CANOPY[asset] then
			local c = CANOPY[asset]
			if not volFree(x, y, z, c[1] * es, c[2] * es, c[3] * es) then y = nil end
		end
		if y then
			got += 1
			addPt(layer, x, z)
			stats.tris += TRIS[asset]
			stats[asset] = (stats[asset] or 0) + 1
			if not DRY then
				local m = templates[asset]:Clone()
				m:ScaleTo(m:GetScale() * s)
				m:PivotTo(CFrame.new(x, y, z) * CFrame.Angles(0, yaw, 0))
				if layer ~= "tree" then
					for _, p in m:GetDescendants() do if p:IsA("BasePart") then p.CastShadow = false end end
				end
				m:SetAttribute("NatureFill", true)
				m.Parent = folder(out, groups[layer])
			end
		end
	end
	say(("%s: %d placed in %d tries"):format(layer, got, tries))
end

say(("templates ok; existing foliage %d"):format(existing))
place("tree"); place("bush"); place("small")
local parts = {}
for a, n in stats do if a ~= "tris" then table.insert(parts, a .. " " .. n) end end
say(("added tris ~%d (%s)%s"):format(stats.tris, table.concat(parts, ", "), DRY and " [DRY]" or ""))
return "[FillNature] " .. table.concat(log, " | ")
