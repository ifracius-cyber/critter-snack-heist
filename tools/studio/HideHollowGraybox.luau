--!nocheck
--[[
HideHollowGraybox.luau  (world-builder, 2026-12-06)  THE HOLLOW place only, Edit mode. Run AFTER PlaceDenKit.luau.
Owner rule (2026-12-06): everything visible in The Hollow is a new desert Blender asset. No visible Roblox part
builds, no reused Crumbton props. Gameplay-tagged volumes/markers stay but are invisible.
  * pure graybox decor (trees, well, benches, paving, roads, rails, signs, booth/awning/mound/posts) ->
    ServerStorage.PendingAssets.GrayboxHollow_Decor (never deleted)
  * boundary walls (hub + Burrow Ring) stay as INVISIBLE colliders until the hollow_dressing cliff walls land
  * tagged markers (pads, market/board/burrow/bench PrimaryParts, RideDock, LoosePile, DenDoor panel, spawns,
    trolley platform) -> Transparency 1, CanCollide false (point markers read by pivot / distance only)
  * SurfaceGui labels off except the den number on each gate sign board (PlotSign plate, already invisible)
  * terrain re-written as a gentle base only (no mesas; dunes halved): mesas/cliffs/dunes come as Blender meshes
Audit at the end: visible BaseParts outside the Blender kits (should be 0).
]]
local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")
local V3 = Vector3.new
local log = {}
local function say(s) table.insert(log, s); print("[HideGraybox] " .. s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local pendDecor = folder(folder(SS, "PendingAssets"), "GrayboxHollow_Decor")
local nPark, nHide = 0, 0
local function park(inst)
	inst:SetAttribute("ParkedFrom", inst.Parent:GetFullName())
	inst.Parent = pendDecor
	nPark += 1
end
local function hide(p, collide)
	if p:IsA("BasePart") then
		p.Transparency = 1
		p.CastShadow = false
		if collide ~= nil then p.CanCollide = collide end
		nHide += 1
	end
	for _, g in p:GetDescendants() do if g:IsA("SurfaceGui") then g.Enabled = false end end
end

local geo = WS.StaticGeometry.HollowGeo
-- 1. hub + ring graybox geometry: walls stay as invisible colliders, everything else parked
for _, m in { geo:FindFirstChild("HubGeo"), geo:FindFirstChild("BurrowRingGeo") } do
	if not m then continue end
	for _, d in m:GetChildren() do
		if d:IsA("BasePart") and (d.Name:find("Wall")) then hide(d, true) else park(d) end
	end
end
-- 2. Hollow interactables (tagged models keep their PrimaryPart as an invisible, non-colliding pivot)
local hollowF = WS.Interactables.Hollow
for _, d in hollowF:GetChildren() do
	if d:IsA("Model") then
		local keepSet = {}
		if d.PrimaryPart then keepSet[d.PrimaryPart] = true end
		for _, p in d:GetChildren() do
			if p:IsA("BasePart") and (keepSet[p] or CS:HasTag(p, "TrolleyPad")) then hide(p, false)
			elseif p:IsA("BasePart") then park(p) end
		end
	elseif d:IsA("BasePart") then
		hide(d, false) -- HollowSafeZone (already invisible), TunnelArrival pad
	end
end
-- 3. spawns
for _, s in WS:GetDescendants() do if s:IsA("SpawnLocation") then hide(s, false) end end
-- 4. den plot markers
for _, t in { "RideDock", "LoosePile" } do for _, p in CS:GetTagged(t) do hide(p, false) end end
for _, door in CS:GetTagged("DenDoor") do
	for _, p in door:GetDescendants() do if p:IsA("BasePart") then hide(p, false) end end
end
for _, plot in CS:GetTagged("DenPlot") do
	local base = plot:FindFirstChild("PlotBase"); if base then hide(base, true) end -- invisible walk collider
	local jar = plot:FindFirstChild("CrumbJar")
	if jar then for _, p in jar:GetDescendants() do if p:IsA("BasePart") then hide(p, false) end end end
end

-- 4b. invisible parts that cut the terrain surface draw a faint seam line: keep their bottoms >= 0.3 above ground
for _, w in geo:GetDescendants() do
	if w:IsA("BasePart") and w.Position.Y - w.Size.Y / 2 < 0.3 then w.CFrame += V3(0, 0.4, 0) end
end
for _, root in { WS.Interactables, WS.SpawnLocations } do
	for _, p in root:GetDescendants() do
		if p:IsA("BasePart") and p.Transparency >= 1 and not CS:HasTag(p, "BuildVolume") and not CS:HasTag(p, "DoorPath") then
			local bottom = p.Position.Y - p.Size.Y / 2
			if bottom > -1 and bottom < 0.3 then p.CFrame += V3(0, 0.3 - bottom, 0) end
		end
	end
end

-- 5. terrain: gentle base only (no mesas, dunes halved)
do
	local PLAY = { x0 = -488, x1 = 88, z0 = -208, z1 = 208 }
	local function smooth(t) t = math.clamp(t, 0, 1); return t * t * (3 - 2 * t) end
	local function column(x, z)
		local dx = math.max(PLAY.x0 - x, 0, x - PLAY.x1)
		local dz = math.max(PLAY.z0 - z, 0, z - PLAY.z1)
		local d = math.sqrt(dx * dx + dz * dz)
		local dune = 3 + math.noise(x / 110, z / 110, 0.37) * 4.5 + math.noise(x / 36, z / 36, 1.71) * 1.2 + math.sin(x * 0.021 + z * 0.008)
		return math.max(dune, 0.5) * smooth(d / 64)
	end
	local T = WS.Terrain
	local RES, X0, X1, Z0, Z1, Y0, Y1 = 4, -1280, 896, -1088, 1088, -16, 80
	local ny, CH = (Y1 - Y0) / RES, 32
	for cx = X0, X1 - 1, CH * RES do
		for cz = Z0, Z1 - 1, CH * RES do
			local nx, nz = math.min(CH, (X1 - cx) / RES), math.min(CH, (Z1 - cz) / RES)
			local mats, occ = table.create(nx), table.create(nx)
			for i = 1, nx do
				local mi, oi = table.create(ny), table.create(ny)
				for j = 1, ny do mi[j] = table.create(nz); oi[j] = table.create(nz) end
				mats[i], occ[i] = mi, oi
				local x = cx + (i - 0.5) * RES
				for k = 1, nz do
					local h = column(x, cz + (k - 0.5) * RES)
					for j = 1, ny do
						local yb = Y0 + (j - 1) * RES
						local o = math.clamp((h - 2 - yb) / RES, 0, 1) -- rendered surface = cell bottom + 4*occ + 2
						mi[j][k] = if o <= 0 then Enum.Material.Air elseif h - yb > 10 then Enum.Material.Sandstone else Enum.Material.Sand
						oi[j][k] = o
					end
				end
			end
			T:WriteVoxels(Region3.new(V3(cx, Y0, cz), V3(cx + nx * RES, Y1, cz + nz * RES)), RES, mats, occ)
			task.wait()
		end
	end
	say("terrain: gentle sand base (no mesas, dunes <= ~8)")
end
-- re-seat outskirts props on the new ground
local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = { WS.Terrain }
local out = WS.StaticGeometry.DenKit:FindFirstChild("Outskirts")
if out then
	for _, m in out:GetChildren() do
		local piv = m:GetPivot()
		local hit = WS:Raycast(V3(piv.X, 120, piv.Z), V3(0, -240, 0), rp)
		if hit then m:PivotTo(piv + V3(0, hit.Position.Y - 0.25 - piv.Y, 0)) end
	end
end

-- 6. audit: visible BaseParts that are not Blender kit MeshParts
local vis = {}
for _, p in WS:GetDescendants() do
	if p:IsA("BasePart") and not p:IsA("Terrain") and p.Transparency < 1 and not p:IsA("MeshPart") then
		table.insert(vis, p:GetFullName())
	end
end
say(("parked %d graybox decor parts, hid %d markers/colliders; visible non-mesh BaseParts left: %d %s"):format(
	nPark, nHide, #vis, table.concat(vis, ", "):sub(1, 600)))
return table.concat(log, "\n")
