-- ReplaceTreeGrates (owner 2026-12-07: "Fix the underline of the trees as well"). Run in the Crumbton Edit datamodel.
-- Problem: the 87 street-tree grates (`dt_tree_grate`, StaticGeometry.Downtown.Furniture) were a flat 5x5 plate
-- on a near-black part of the downtown trim sheet: from street level a jet-black square, and 5 studs is wider than
-- the sidewalk strip, so it hung over the curb onto the road (screens 61_tree_grate_before*).
-- Fix: a new Blender grate `tree_grate_v2` (assets/blender/build_tree_grate.py: slate-teal iron frame, mulch bed,
-- brass trunk ring). Per grate:
--   1. find the street tree (trunk within 1.5 studs)
--   2. pick the largest size (half 1.6 / 1.4 / 1.2) and the smallest move (0..3 studs, 8 directions) where the whole
--      grate plus a MARGIN ring stays on island ground at sidewalk height and never on asphalt, and nothing else
--      (lamps, bins, benches, hydrants) stands in the footprint
--   3. move the tree with it when a move is needed; place tree_grate_v2 scaled to that size, flush on the paving
--   4. park the old grate in ServerStorage.PendingAssets.TreeGratesV1_<time> (never deleted)
-- MODE "report" only counts. Ids come from assets/asset_ids.json "tree_grate_v2".
local MODE = "apply" -- "apply" | "report"
local MARGIN = 0.9
local SIDEWALK_Y = 0.5
local DATA = {
	meshId = "rbxassetid://124548946705695",
	meshSize = Vector3.new(4, 0.12, 4), -- studs at scale 1 (Blender 4 x 4 footprint)
	color = "rbxassetid://87990139456852",
	normal = "rbxassetid://126844695662723",
	roughness = "rbxassetid://103789194015625",
	metalness = "rbxassetid://77265092446466",
}

local AssetService = game:GetService("AssetService")
local SS = game:GetService("ServerStorage")

local grates, trunks = {}, {}
for _, d in workspace:GetDescendants() do
	if d:IsA("Model") and d.Name == "dt_tree_grate" then
		table.insert(grates, d)
	elseif d:IsA("MeshPart") and string.find(d.Name, "_Trunk", 1, true) then
		table.insert(trunks, d)
	end
end

local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
local function surf(x: number, z: number, ex0: { Instance }): (number?, string)
	local ex = table.clone(ex0)
	for _ = 1, 8 do
		params.FilterDescendantsInstances = ex
		local r = workspace:Raycast(Vector3.new(x, 20, z), Vector3.new(0, -40, 0), params)
		if not r then
			return nil, ""
		end
		local i = r.Instance
		if i.Transparency > 0.9 or not i:IsA("MeshPart") or not string.find(i.Name, "crumbton_island", 1, true) then
			table.insert(ex, i)
		else
			return r.Position.Y, i.Name
		end
	end
	return nil, ""
end

local function fits(ex: { Instance }, cx: number, cz: number, h: number): boolean
	for _, rr in { h, h + MARGIN } do
		for sx = -1, 1, 0.25 do
			for sz = -1, 1, 0.25 do
				if math.abs(sx) == 1 or math.abs(sz) == 1 then
					local y, n = surf(cx + sx * rr, cz + sz * rr, ex)
					if not y or math.abs(y - SIDEWALK_Y) > 0.12 or string.find(n, "Asphalt", 1, true) then
						return false
					end
				end
			end
		end
	end
	return true
end

local op = OverlapParams.new()
op.FilterType = Enum.RaycastFilterType.Exclude
local function blocked(ex: { Instance }, cx: number, cz: number, h: number): boolean
	op.FilterDescendantsInstances = ex
	for _, p in workspace:GetPartBoundsInBox(CFrame.new(cx, 3.5, cz), Vector3.new(h * 2, 5.5, h * 2), op) do
		local n = p.Name
		if not (string.find(n, "crumbton_island", 1, true) or n == "Underlay" or n == "Walk" or string.find(n, "Leaves", 1, true)
			or string.find(n, "Trunk", 1, true) or string.find(n, "grate", 1, true) or string.find(n, "gnd_", 1, true)) then
			return true
		end
	end
	return false
end

local template: MeshPart? = nil
if MODE == "apply" then
	local mp = AssetService:CreateMeshPartAsync(DATA.meshId, { CollisionFidelity = Enum.CollisionFidelity.Box })
	mp.Name = "tree_grate_v2"
	mp.Anchored = true
	mp.CanCollide = false
	mp.CanQuery = false
	mp.CanTouch = false
	mp.CastShadow = false
	local sa = Instance.new("SurfaceAppearance")
	sa.ColorMap, sa.NormalMap, sa.RoughnessMap, sa.MetalnessMap = DATA.color, DATA.normal, DATA.roughness, DATA.metalness
	sa.Parent = mp
	template = mp
end

local park: Folder? = nil
local stats = { stay = 0, moved = 0, fail = 0, noTree = 0, sizes = {} :: { [number]: number } }
local fails = {}
for gi, g in grates do
	local c = g:GetPivot().Position
	local tree: Instance? = nil
	for _, t in trunks do
		if Vector2.new(t.Position.X - c.X, t.Position.Z - c.Z).Magnitude < 1.5 then
			tree = t.Parent
			break
		end
	end
	if not tree then
		stats.noTree += 1
	end
	local ex: { Instance } = { g }
	if tree then
		table.insert(ex, tree)
	end
	local best = nil
	for _, h in { 1.6, 1.4, 1.2 } do
		for r10 = 0, 30, 2 do
			local r = r10 / 10
			local dirs = if r == 0 then { Vector2.zero } else {
				Vector2.new(1, 0), Vector2.new(-1, 0), Vector2.new(0, 1), Vector2.new(0, -1),
				Vector2.new(1, 1).Unit, Vector2.new(1, -1).Unit, Vector2.new(-1, 1).Unit, Vector2.new(-1, -1).Unit }
			for _, d in dirs do
				local nx, nz = c.X + d.X * r, c.Z + d.Y * r
				if fits(ex, nx, nz, h) and not blocked(ex, nx, nz, h) then
					best = { dx = d.X * r, dz = d.Y * r, h = h }
					break
				end
			end
			if best then
				break
			end
		end
		if best then
			break
		end
	end
	if not best then
		stats.fail += 1
		table.insert(fails, ("(%.0f,%.0f)"):format(c.X, c.Z))
		continue
	end
	stats.sizes[best.h] = (stats.sizes[best.h] or 0) + 1
	if best.dx == 0 and best.dz == 0 then
		stats.stay += 1
	else
		stats.moved += 1
	end
	if MODE == "apply" and template then
		local shift = Vector3.new(best.dx, 0, best.dz)
		if tree and shift.Magnitude > 0 and tree:IsA("Model") then
			tree:PivotTo(tree:GetPivot() + shift)
			tree:SetAttribute("MovedForGrate", shift)
		end
		local q = template:Clone()
		local k = best.h * 2 / DATA.meshSize.X
		q.Size = Vector3.new(DATA.meshSize.X * k, DATA.meshSize.Y, DATA.meshSize.Z * k)
		local yaw = select(2, g:GetPivot():ToEulerAnglesYXZ())
		q.CFrame = CFrame.new(c.X + best.dx, SIDEWALK_Y + 0.02 + q.Size.Y / 2, c.Z + best.dz) * CFrame.Angles(0, yaw, 0)
		q.Parent = g.Parent
		if not park then
			local pending = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
			pending.Name = "PendingAssets"
			pending.Parent = SS
			park = Instance.new("Folder")
			park.Name = "TreeGratesV1_" .. os.time()
			park.Parent = pending
		end
		g.Parent = park
	end
	if gi % 3 == 0 then
		task.wait()
	end
end
if template then
	template:Destroy()
end
return ("%s: %d grates, stay %d, moved %d, fail %d, no tree %d; half 1.6 %d / 1.4 %d / 1.2 %d; fails %s")
	:format(MODE, #grates, stats.stay, stats.moved, stats.fail, stats.noTree, stats.sizes[1.6] or 0,
		stats.sizes[1.4] or 0, stats.sizes[1.2] or 0, table.concat(fails, " "))
