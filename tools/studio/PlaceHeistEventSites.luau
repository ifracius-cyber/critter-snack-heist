--!strict
-- C11 Big Heist drop sites (owner feedback #2, CONTRACTS §8k). Run in the Crumbton EDIT datamodel (command bar or
-- Studio MCP execute_luau) AFTER Rojo has synced ReplicatedStorage.Shared.Config.Heists. Idempotent: rebuilds
-- workspace.Interactables.V2Markers.City.HeistEventSites.
-- Writes invisible, non-collidable, non-queryable parts tagged "HeistEventSite" with attributes
--   SiteId (string), Kind ("SnackDrop" | "Cargo"), DisplayName (string)
-- HeistEventService uses these markers (they override Config/Heists.Sites per kind; without markers it falls back
-- to the config list, so the event works even before this runs).
--
-- Why these spots (open ground, >= 120 studs from every Sell Station so cashing in is a real run):
--   drop_meadow   (700,-380) Park meadow, big open lawn on the north-east; Park Gate station ~170 studs.
--   drop_cinnamon (270,-180) Cinnamon Square, open plaza between Donut Den, Creamery and the Ranger Station.
--   drop_lawn     (420,235)  South Lane lawn by the Pen side of town; Crumbcake Row ~230 studs.
--   cargo_pier    (600,358)  Out on the pier (deck): the long carry back along the pier.
--   cargo_dock    (470,318)  The old Crate Dock at the harbor.
--   cargo_quay    (700,30)   East quay between the harbor and the drainpipe.
-- Each spot snaps to the first CanCollide surface (pier decks count) and nudges up to 16 studs if the 10 x 10
-- footprint is blocked or in water. The report prints final positions and the nearest Sell Station distance.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

type SiteDef = { id: string, kind: string, name: string, pos: Vector3 }
local okCfg, cfg = pcall(function(): any
	return require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Heists") :: any)
end)
assert(okCfg and type(cfg) == "table", "Sync Rojo first: ReplicatedStorage.Shared.Config.Heists is missing")
local SITES: { SiteDef } = cfg.Sites

local function child(parent: Instance, name: string): Instance
	local found = parent:FindFirstChild(name)
	if found then
		return found
	end
	local f = Instance.new("Folder")
	f.Name = name
	f.Parent = parent
	return f
end

local root = child(child(child(child(workspace, "Interactables"), "V2Markers"), "City"), "HeistEventSites")
for _, c in root:GetChildren() do
	c:Destroy()
end

local function groundAt(x: number, z: number): (number?, boolean)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = false
	local ex: { Instance } = { root }
	for _ = 1, 12 do
		params.FilterDescendantsInstances = ex
		local hit = workspace:Raycast(Vector3.new(x, 250, z), Vector3.new(0, -400, 0), params)
		if not hit then
			return nil, false
		end
		if hit.Instance == workspace.Terrain then
			return hit.Position.Y, hit.Material ~= Enum.Material.Water
		end
		if (hit.Instance :: BasePart).CanCollide then
			return hit.Position.Y, true
		end
		table.insert(ex, hit.Instance)
	end
	return nil, false
end

local function blocked(pos: Vector3): boolean
	local op = OverlapParams.new()
	op.FilterType = Enum.RaycastFilterType.Exclude
	op.FilterDescendantsInstances = { root }
	for _, p in workspace:GetPartBoundsInBox(CFrame.new(pos + Vector3.new(0, 5, 0)), Vector3.new(10, 8, 10), op) do
		if p.CanCollide then
			return true
		end
	end
	return false
end

local function findSpot(x: number, z: number): (Vector3?, number)
	local offsets: { Vector2 } = { Vector2.zero }
	for r = 4, 16, 4 do
		for a = 0, 315, 45 do
			table.insert(offsets, Vector2.new(math.cos(math.rad(a)), math.sin(math.rad(a))) * r)
		end
	end
	for _, o in offsets do
		local y, dry = groundAt(x + o.X, z + o.Y)
		local p = Vector3.new(x + o.X, y or 0, z + o.Y)
		if y and dry and not blocked(p) then
			return p, o.Magnitude
		end
	end
	return nil, 0
end

local stations: { Vector3 } = {}
for _, s in CollectionService:GetTagged("SellStation") do
	if s:IsA("BasePart") and s:IsDescendantOf(workspace) then
		table.insert(stations, s.Position)
	end
end

local lines: { string } = {}
for _, s in SITES do
	local found, moved = findSpot(s.pos.X, s.pos.Z)
	if not found then
		table.insert(lines, ("  !! %s: no clear dry spot within 16 studs; placed at the plan spot, CHECK IT"):format(s.id))
	end
	local pos: Vector3 = found or s.pos
	local p = Instance.new("Part")
	p.Name = "HeistSite_" .. s.id
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
	p.Transparency = 1
	p.Size = Vector3.new(10, 1, 10)
	p.CFrame = CFrame.new(pos + Vector3.new(0, 0.5, 0))
	p:SetAttribute("SiteId", s.id)
	p:SetAttribute("Kind", s.kind)
	p:SetAttribute("DisplayName", s.name)
	CollectionService:AddTag(p, "HeistEventSite")
	p.Parent = root
	local nearest = math.huge
	for _, st in stations do
		nearest = math.min(nearest, (Vector2.new(st.X, st.Z) - Vector2.new(pos.X, pos.Z)).Magnitude)
	end
	table.insert(lines, ("  %-14s %-9s %-16s (%.0f, %.1f, %.0f)%s  nearest Sell Station %s"):format(s.id, s.kind, s.name,
		pos.X, pos.Y, pos.Z, if moved > 0 then (" nudged %.0f"):format(moved) else "",
		if nearest < math.huge then ("%.0f studs"):format(nearest) else "(run PlaceSellStations first)"))
end
print(("[PlaceHeistEventSites] %d sites\n%s"):format(#SITES, table.concat(lines, "\n")))
