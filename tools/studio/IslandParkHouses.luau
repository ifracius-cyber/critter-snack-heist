--!nocheck
-- IslandParkHouses.luau  (world-builder, 2026-12-06, owner: "get rid of the houses in crumbton, make crumbton a city on
-- an island"). Run once in the Crumbton gameplay place (Edit). Nothing is deleted:
--   * the 21 Blender houses (StaticGeometry.CrumbtonHouses)        -> ServerStorage.PendingAssets.IslandHouses
--   * yard dressing inside the freed lots (trees, bushes, flowers, grass, hedges, planters, shade decals, yard palms,
--     the yard loop planter)                                          -> PendingAssets.IslandYardDressing
--   * town perimeter graybox hedges (TownN/S/E, X80_N/S; the ocean is the boundary now) -> PendingAssets.IslandPerimeterHedges
-- Gameplay markers inside the lots are MOVED, not parked: HideSpot bins 17-20 (+ their bin meshes) go from the
-- yard line (z = +-240) to the front setback strip (z = +-228); HideSpot bushes 14/15 (+ visuals) move out of the
-- west lot. Ground (TownGround, LawnOverlay_Yards*, meadow decals) stays.
-- Lots (also written to tools/studio/_FreedLots.json): rows N/S between the cross streets, setback 8 from the walk.

local SS = game:GetService("ServerStorage")
local CHS = game:GetService("ChangeHistoryService")
local SG = workspace.StaticGeometry

local LOTS = {
	{ id = "Lot_N_A", x0 = 128, x1 = 288, z0 = -320, z1 = -232 },
	{ id = "Lot_N_B", x0 = 320, x1 = 480, z0 = -320, z1 = -232 },
	{ id = "Lot_N_C", x0 = 512, x1 = 688, z0 = -320, z1 = -232 },
	{ id = "Lot_S_A", x0 = 128, x1 = 288, z0 = 232, z1 = 320 },
	{ id = "Lot_S_B", x0 = 320, x1 = 480, z0 = 232, z1 = 320 },
	{ id = "Lot_S_C", x0 = 512, x1 = 688, z0 = 232, z1 = 320 },
	{ id = "Lot_W", x0 = 148, x1 = 288, z0 = 40, z1 = 192 },
}
local function inLot(p: Vector3)
	for _, l in LOTS do
		if p.X >= l.x0 and p.X <= l.x1 and p.Z >= l.z0 and p.Z <= l.z1 then return l.id end
	end
end
local function pend(name)
	local root = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	root.Name = "PendingAssets"; root.Parent = SS
	local f = root:FindFirstChild(name) or Instance.new("Folder")
	f.Name = name; f.Parent = root
	return f
end
local function posOf(inst)
	if inst:IsA("Model") then return inst:GetPivot().Position end
	if inst:IsA("BasePart") then return inst.Position end
end
local function shift(inst, d: Vector3)
	if inst:IsA("Model") then inst:PivotTo(inst:GetPivot() + d)
	elseif inst:IsA("BasePart") then inst.CFrame = inst.CFrame + d end
end

assert(SG:FindFirstChild("CrumbtonHouses"), "already parked")
local rec = CHS:TryBeginRecording("Island: park houses + yard dressing")
local log = {}

-- 1. houses
local houses = SG.CrumbtonHouses
local nHouses = #houses:GetChildren()
houses.Parent = pend("IslandHouses")
table.insert(log, "houses parked " .. nHouses)

-- 2. gameplay markers inside lots: move first (their visuals live in the dressing folders)
local CS = game:GetService("CollectionService")
local moved = {}
local MOVE = {
	HideSpot_Bin_17 = Vector3.new(0, 0, 12), HideSpot_Bin_19 = Vector3.new(0, 0, 12),   -- z -240 -> -228
	HideSpot_Bin_18 = Vector3.new(0, 0, -12), HideSpot_Bin_20 = Vector3.new(0, 0, -12), -- z  240 ->  228
	HideSpot_Bush_14 = Vector3.new(16, 0, -14),   -- (208,40)  -> (224,26)  strip between Gate St and the W lot
	HideSpot_Bush_15 = Vector3.new(-22, 0, -10),  -- (160,160) -> (138,150) west of the W lot, by the Ranger Station
}
for _, hs in CS:GetTagged("HideSpot") do
	local d = MOVE[hs.Name]
	if d and hs:IsDescendantOf(workspace) then
		local before = posOf(hs)
		shift(hs, d)
		-- visual: bin mesh (CrumbtonStreets.HideSpotBins, attribute HideSpot) or bush visual (Foliage.HideSpotBushes)
		for _, v in SG:GetDescendants() do
			if (v:IsA("Model") or v:IsA("BasePart")) and (v:GetAttribute("HideSpot") == hs.Name or v.Name == hs.Name .. "_Visual") then
				shift(v, d)
			end
		end
		table.insert(moved, string.format("%s (%.0f,%.0f)->(%.0f,%.0f)", hs.Name, before.X, before.Z, before.X + d.X, before.Z + d.Z))
	end
end
table.insert(log, "moved: " .. table.concat(moved, "; "))

-- 3. yard dressing inside the lots
local dress = pend("IslandYardDressing")
local PARK_FOLIAGE = { Trees = true, Bushes = true, Flowers = true, Grass = true, GrassV2 = true, Hedges = true, Planters = true, Shade = true }
local counts = {}
local function parkIn(folder, groupName)
	local dest = dress:FindFirstChild(groupName) or Instance.new("Folder")
	dest.Name = groupName; dest.Parent = dress
	for _, c in folder:GetChildren() do
		local p = posOf(c)
		if p and inLot(p) and not CS:HasTag(c, "HideSpot") and not c.Name:match("_Visual$") then
			c.Parent = dest
			counts[groupName] = (counts[groupName] or 0) + 1
		end
	end
end
for _, sub in SG.Foliage:GetChildren() do
	if sub:IsA("Folder") and PARK_FOLIAGE[sub.Name] then parkIn(sub, "Foliage_" .. sub.Name) end
end
for _, sub in { "Palms", "LoopPlanters" } do
	local f = SG.CrumbtonStreets:FindFirstChild(sub)
	if f then parkIn(f, "Streets_" .. sub) end
end
local cl = {}
for k, v in counts do table.insert(cl, k .. "=" .. v) end
table.sort(cl)
table.insert(log, "yard dressing parked: " .. table.concat(cl, ", "))

-- 4. perimeter hedges (graybox walls that would hide the sea)
local hedges = pend("IslandPerimeterHedges")
local nh = 0
for _, n in { "Hedge_TownN", "Hedge_TownS", "Hedge_TownE", "Hedge_X80_N", "Hedge_X80_S" } do
	local h = SG.Crumbton:FindFirstChild(n)
	if h then h.Parent = hedges; nh += 1 end
end
table.insert(log, "perimeter hedges parked " .. nh)

if rec then CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit) end
return table.concat(log, "\n")
