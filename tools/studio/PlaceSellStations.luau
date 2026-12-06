--!strict
-- C9 Sell Stations (owner feedback #2, CONTRACTS §8k). Run in the Crumbton EDIT datamodel (command bar or Studio MCP
-- execute_luau) AFTER Rojo has synced ReplicatedStorage.Shared.Config.SellStations. Idempotent.
--   MODE = "place"  : rebuilds workspace.Interactables.V2Markers.City.SellStations from Config/SellStations.Stations
--                     and parks every old sell point (tags SnackSwapCart / CrateDock).
--   MODE = "unpark" : puts the parked sell points back (tags + original parent/CFrame). Stations stay.
-- Markers are invisible, non-collidable, non-queryable parts (owner rule: only Blender meshes are visible). The
-- visible stand is Blender dressing placed on top by the art pass; EconomyService adds the "Sell snacks" prompt.
--
-- Parking (never deleting) old sell points:
--   * tag removed, attributes ParkedTags (CSV), ParkedFrom (full name), ParkedCFrame (CFrame) written;
--   * an old cart within KEEP_AS_DRESSING studs of a new station stays where it is as dressing (DressingFor = id);
--   * other INVISIBLE markers and visible carts move to ServerStorage.PendingAssets.SellPoints_C9;
--   * visible CrateDock geometry stays in place (dock dressing), only its tag is removed.
--
-- Why these coordinates (north = -Z; heist zone anchors: bakery (98,38) candy (394,119) trucks (125,215)
-- donuts (208,-92) creamery (372,-178) cereal (578,-88)); every station is >= 90 studs from a heist zone anchor:
--   ss_plaza     (168,-262) Gate Plaza: the old plaza cart spot, next to spawn and the west exit (first sale).
--   ss_westside  (80,-85)   West house row between Bakery and Donut Den, ~125 studs from each.
--   ss_crumbcake (244,92)   Central-south shop street between Bakery, Candy Co. and the truck yard.
--   ss_downtown  (470,-100) Clock Square between Creamery and Cereal Co.
--   ss_harbor    (532,44)   Harbor shops, the drop for the dock / pier cargo heists (C11).
--   ss_park      (600,-240) West edge of the park (meadow snack drops, C11).
--   ss_seaview   (780,-110) East seafront kiosk by the lookout.
-- Each spot is snapped to the ground (first CanCollide surface, not water) and nudged up to 24 studs in a spiral if
-- the 6 x 6 footprint is blocked by collision. The report below prints the final positions.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local MODE = "place" -- "place" | "unpark"
local KEEP_AS_DRESSING = 8
local OLD_TAGS = { "SnackSwapCart", "CrateDock" }

type StationDef = { id: string, name: string, pos: Vector3, why: string }
local okCfg, cfg = pcall(function(): any
	return require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("SellStations") :: any)
end)
assert(okCfg and type(cfg) == "table", "Sync Rojo first: ReplicatedStorage.Shared.Config.SellStations is missing")
local STATIONS: { StationDef } = cfg.Stations

local function child(parent: Instance, name: string, class: string?): Instance
	local found = parent:FindFirstChild(name)
	if found then
		return found
	end
	local f = Instance.new(class or "Folder")
	f.Name = name
	f.Parent = parent
	return f
end

local cityFolder = child(child(child(workspace, "Interactables"), "V2Markers"), "City")
local parkFolder = child(child(ServerStorage, "PendingAssets"), "SellPoints_C9")

local function isVisible(inst: Instance): boolean
	local parts: { Instance } = if inst:IsA("BasePart") then { inst } else inst:GetDescendants()
	for _, d in parts do
		if d:IsA("BasePart") and (d :: BasePart).Transparency < 0.99 then
			return true
		end
	end
	return false
end

local function pivotOf(inst: Instance): CFrame?
	if inst:IsA("BasePart") then
		return inst.CFrame
	elseif inst:IsA("Model") then
		return inst:GetPivot()
	end
	return nil
end

------------------------------------------------------------------ unpark
if MODE == "unpark" then
	local n = 0
	for _, inst in parkFolder:GetChildren() do
		local tags = inst:GetAttribute("ParkedTags")
		local cf = inst:GetAttribute("ParkedCFrame")
		local from = inst:GetAttribute("ParkedParent")
		if type(tags) == "string" then
			for t in string.gmatch(tags, "[^,]+") do
				CollectionService:AddTag(inst, t)
			end
		end
		local parent: Instance = workspace
		if type(from) == "string" then
			local node: Instance? = game
			for part in string.gmatch(from, "[^%.]+") do
				node = node and node:FindFirstChild(part)
			end
			parent = node or workspace
		end
		inst.Parent = parent
		if typeof(cf) == "CFrame" then
			if inst:IsA("BasePart") then
				inst.CFrame = cf
			elseif inst:IsA("Model") then
				inst:PivotTo(cf)
			end
		end
		n += 1
	end
	for _, inst in workspace:GetDescendants() do
		local tags = inst:GetAttribute("ParkedTags")
		if type(tags) == "string" and inst:GetAttribute("ParkedBy") == "C9" then
			for t in string.gmatch(tags, "[^,]+") do
				CollectionService:AddTag(inst, t)
			end
			inst:SetAttribute("DressingFor", nil)
			n += 1
		end
	end
	print(("[PlaceSellStations] unparked %d old sell points (Config/SellStations.LegacyCartsForPlayers decides if humans may use them)"):format(n))
	return
end

------------------------------------------------------------------ ground + clearance
local markerRoot = child(cityFolder, "SellStations")
for _, c in markerRoot:GetChildren() do
	c:Destroy() -- our own invisible markers only (rebuilt below)
end

local function groundAt(x: number, z: number): (number?, boolean)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = false
	local exclude: { Instance } = { markerRoot }
	for _ = 1, 12 do
		params.FilterDescendantsInstances = exclude
		local hit = workspace:Raycast(Vector3.new(x, 250, z), Vector3.new(0, -400, 0), params)
		if not hit then
			return nil, false
		end
		if hit.Instance == workspace.Terrain then
			return hit.Position.Y, hit.Material ~= Enum.Material.Water
		end
		local part = hit.Instance :: BasePart
		if part.CanCollide then
			return hit.Position.Y, true
		end
		table.insert(exclude, part)
	end
	return nil, false
end

local function blocked(pos: Vector3, footprint: number): boolean
	local op = OverlapParams.new()
	op.FilterType = Enum.RaycastFilterType.Exclude
	op.FilterDescendantsInstances = { markerRoot }
	local parts = workspace:GetPartBoundsInBox(CFrame.new(pos + Vector3.new(0, 3.5, 0)), Vector3.new(footprint, 5, footprint), op)
	for _, p in parts do
		if p.CanCollide then
			return true
		end
	end
	return false
end

local function findSpot(x: number, z: number, footprint: number): (Vector3?, number)
	local offsets: { Vector2 } = { Vector2.zero }
	for r = 4, 24, 4 do
		for a = 0, 315, 45 do
			table.insert(offsets, Vector2.new(math.cos(math.rad(a)), math.sin(math.rad(a))) * r)
		end
	end
	for _, o in offsets do
		local px, pz = x + o.X, z + o.Y
		local y, dry = groundAt(px, pz)
		if y and dry and not blocked(Vector3.new(px, y, pz), footprint) then
			return Vector3.new(px, y, pz), o.Magnitude
		end
	end
	return nil, 0
end

------------------------------------------------------------------ place stations
local placed: { { def: StationDef, pos: Vector3 } } = {}
local lines: { string } = {}
for _, def in STATIONS do
	local found, moved = findSpot(def.pos.X, def.pos.Z, 6)
	if not found then
		table.insert(lines, ("  !! %s: no clear dry spot within 24 studs; placed at the plan spot, CHECK IT"):format(def.id))
	end
	local pos: Vector3 = found or Vector3.new(def.pos.X, groundAt(def.pos.X, def.pos.Z) or def.pos.Y, def.pos.Z)
	local p = Instance.new("Part")
	p.Name = "SellStation_" .. def.id
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
	p.Transparency = 1
	p.Size = Vector3.new(6, 1, 6)
	p.CFrame = CFrame.new(pos + Vector3.new(0, 0.5, 0))
	p:SetAttribute("StationId", def.id)
	p:SetAttribute("DisplayName", def.name)
	p:SetAttribute("Why", def.why)
	CollectionService:AddTag(p, "SellStation")
	p.Parent = markerRoot
	table.insert(placed, { def = def, pos = pos })
	table.insert(lines, ("  %-13s %-17s (%.0f, %.1f, %.0f)%s"):format(def.id, def.name, pos.X, pos.Y, pos.Z,
		if moved > 0 then (" nudged %.0f studs"):format(moved) else ""))
end

------------------------------------------------------------------ park old sell points
local parked = 0
for _, tag in OLD_TAGS do
	for _, inst in CollectionService:GetTagged(tag) do
		if not inst:IsDescendantOf(workspace) then
			continue
		end
		local cf = pivotOf(inst)
		local tags: { string } = {}
		for _, t in OLD_TAGS do
			if CollectionService:HasTag(inst, t) then
				table.insert(tags, t)
				CollectionService:RemoveTag(inst, t)
			end
		end
		inst:SetAttribute("ParkedTags", table.concat(tags, ","))
		inst:SetAttribute("ParkedBy", "C9")
		inst:SetAttribute("ParkedFrom", inst:GetFullName())
		if cf then
			inst:SetAttribute("ParkedCFrame", cf)
		end
		local nearest: StationDef? = nil
		if cf then
			for _, s in placed do
				if (Vector2.new(s.pos.X, s.pos.Z) - Vector2.new(cf.Position.X, cf.Position.Z)).Magnitude <= KEEP_AS_DRESSING then
					nearest = s.def
				end
			end
		end
		local visible = isVisible(inst)
		local where: string
		if nearest and visible then
			inst:SetAttribute("DressingFor", nearest.id)
			where = "kept as dressing for " .. nearest.id
		elseif visible and tag == "CrateDock" then
			where = "kept in place (dock dressing), tag removed"
		else
			inst:SetAttribute("ParkedParent", if inst.Parent then inst.Parent:GetFullName() else "Workspace")
			inst.Parent = parkFolder
			where = "moved to ServerStorage.PendingAssets.SellPoints_C9"
		end
		parked += 1
		table.insert(lines, ("  parked %s %s: %s"):format(tag, inst.Name, where))
	end
end

print(("[PlaceSellStations] %d stations, %d old sell points parked\n%s"):format(#placed, parked, table.concat(lines, "\n")))
