--!strict
-- C10 Exit Points (owner feedback #2, CONTRACTS §8k). Run in the EDIT datamodel of EACH place (Crumbton, The Hollow;
-- an AllInOne test place gets both) via the command bar or Studio MCP execute_luau. Idempotent.
-- Writes invisible, non-collidable, non-queryable marker parts tagged "ExitPoint":
--   ExitId (string), DisplayName (string), Destinations (CSV of Config/ExitPoints.Destinations ids), Radius (number)
-- The marker's LookVector points OUT of the exit; arrivals land Radius + ArrivalClear studs in front of it.
-- TravelService does the rest (detection, picker options, travel). The old travel paths are parked in code by flags
-- (Config/ExitPoints.LegacyBurrowTunnels / LegacyTrolley = false); the BurrowTunnel / TrolleyPad markers stay
-- because AI bots still use them (BotsUseLegacy), so nothing is moved or deleted here.
--
-- Crumbton exits (north = -Z) and why:
--   city_plaza    West tunnel mouth "Hollow Gate" (136,-339), beside spawn: the classic way home.
--   city_north    North culvert mouth (824,-394): the north-east corner, far from the plaza.
--   city_south    South drainpipe mouth (836,8): the east bay side.
--   city_southln  South Lane trolley stop (310,200): homes, trucks and the Pen side of town.
--   city_harbor   Harbor front (575,35): docks and pier (cargo heists, C11).
--   city_downtown Clock Square east side (500,-150): downtown, Creamery / Cereal Co.
--   city_park     Park gate (660,-250): the park and the meadow snack drops.
--   city_rangerhq In front of the Ranger Station (300,-262): Rangers' fast way back to patrol.
-- Tunnel mouths keep their exact spot (the tunnel mesh is there); the others snap to the ground and nudge up to 20
-- studs in a spiral if the footprint is blocked by collision or water.
-- The Hollow: hollow_hub on the town TrolleyPad (Mode Critter), hollow_ranger on the Ranger TrolleyPad, and one
-- den exit per DenPlot at plot-local (-14, 0, -30): on the road in front of the plot, off to the side of the door
-- (local -Z = road; the door is at (0, -19.5), so stepping out of the den does not pop the picker).
local CollectionService = game:GetService("CollectionService")

local RADIUS = 7
local CITY_DESTS = "Den,HollowHub,Plaza,Downtown,Harbor,Park,SouthLane,RangerHQ"
local HUB_DESTS = "Den,Plaza,Downtown,Harbor,Park,SouthLane"
local RANGER_DESTS = "RangerHQ"
local DEN_DESTS = "HollowHub,Plaza,Downtown,Harbor,Park,SouthLane"

type CityExit = { id: string, name: string, pos: Vector3, out: Vector3, nudge: boolean, dests: string }
local CITY: { CityExit } = {
	{ id = "city_plaza", name = "Hollow Gate", pos = Vector3.new(136.12, 0.5, -339.31), out = Vector3.new(0.71, 0, 0.71), nudge = false, dests = CITY_DESTS },
	{ id = "city_north", name = "North Culvert", pos = Vector3.new(824, 0.5, -394), out = Vector3.new(-0.71, 0, 0.71), nudge = false, dests = CITY_DESTS },
	{ id = "city_south", name = "South Drainpipe", pos = Vector3.new(836, 0.5, 8), out = Vector3.new(-1, 0, 0), nudge = false, dests = CITY_DESTS },
	{ id = "city_southln", name = "South Lane Stop", pos = Vector3.new(310, 0.5, 200), out = Vector3.new(1, 0, 0), nudge = true, dests = CITY_DESTS },
	{ id = "city_harbor", name = "Harbor Front", pos = Vector3.new(575, 0.5, 35), out = Vector3.new(-1, 0, 0), nudge = true, dests = CITY_DESTS },
	{ id = "city_downtown", name = "Clock Square", pos = Vector3.new(500, 0.5, -150), out = Vector3.new(-1, 0, 0), nudge = true, dests = CITY_DESTS },
	{ id = "city_park", name = "Park Gate", pos = Vector3.new(660, 0.5, -250), out = Vector3.new(-1, 0, 0), nudge = true, dests = CITY_DESTS },
	{ id = "city_rangerhq", name = "Ranger Station", pos = Vector3.new(300, 0.5, -262), out = Vector3.new(0, 0, 1), nudge = true, dests = CITY_DESTS },
}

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

local interactables = child(workspace, "Interactables")
local lines: { string } = {}
local made = 0

local function groundAt(x: number, z: number, exclude: { Instance }): (number?, boolean)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = false
	local ex = table.clone(exclude)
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

local function blocked(pos: Vector3, exclude: { Instance }): boolean
	local op = OverlapParams.new()
	op.FilterType = Enum.RaycastFilterType.Exclude
	op.FilterDescendantsInstances = exclude
	for _, p in workspace:GetPartBoundsInBox(CFrame.new(pos + Vector3.new(0, 3.5, 0)), Vector3.new(6, 5, 6), op) do
		if p.CanCollide then
			return true
		end
	end
	return false
end

local function findSpot(x: number, z: number, nudge: boolean, exclude: { Instance }): (Vector3?, number)
	local offsets: { Vector2 } = { Vector2.zero }
	if nudge then
		for r = 4, 20, 4 do
			for a = 0, 315, 45 do
				table.insert(offsets, Vector2.new(math.cos(math.rad(a)), math.sin(math.rad(a))) * r)
			end
		end
	end
	for _, o in offsets do
		local px, pz = x + o.X, z + o.Y
		local y, dry = groundAt(px, pz, exclude)
		if y and (not nudge or (dry and not blocked(Vector3.new(px, y, pz), exclude))) then
			return Vector3.new(px, y, pz), o.Magnitude
		end
	end
	return nil, 0
end

local function marker(parent: Instance, id: string, name: string, pos: Vector3, out: Vector3, dests: string): Part
	local flat = Vector3.new(out.X, 0, out.Z)
	flat = if flat.Magnitude < 0.1 then Vector3.new(0, 0, -1) else flat.Unit
	local p = Instance.new("Part")
	p.Name = "ExitPoint_" .. id
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
	p.Transparency = 1
	p.Size = Vector3.new(RADIUS * 2, 1, RADIUS * 2)
	p.CFrame = CFrame.lookAt(pos + Vector3.new(0, 0.5, 0), pos + Vector3.new(0, 0.5, 0) + flat)
	p:SetAttribute("ExitId", id)
	p:SetAttribute("DisplayName", name)
	p:SetAttribute("Destinations", dests)
	p:SetAttribute("Radius", RADIUS)
	CollectionService:AddTag(p, "ExitPoint")
	p.Parent = parent
	made += 1
	return p
end

------------------------------------------------------------------ Crumbton
local v2 = interactables:FindFirstChild("V2Markers")
local cityMarkers = v2 and v2:FindFirstChild("City")
local isHollowPlace = workspace:GetAttribute("PlaceRole") == "Hollow"
if cityMarkers and not isHollowPlace then
	local root = child(cityMarkers, "ExitPoints")
	for _, c in root:GetChildren() do
		c:Destroy()
	end
	local exclude: { Instance } = { root }
	for _, e in CITY do
		local found, moved = findSpot(e.pos.X, e.pos.Z, e.nudge, exclude)
		if e.nudge and not found then
			table.insert(lines, ("  !! %s: no clear dry spot within 20 studs; placed at the plan spot, CHECK IT"):format(e.id))
		end
		local pos: Vector3 = if found then found elseif e.nudge then Vector3.new(e.pos.X, groundAt(e.pos.X, e.pos.Z, exclude) or e.pos.Y, e.pos.Z) else e.pos
		if not e.nudge then
			pos = e.pos   -- tunnel mouths: exact spot from IslandData (the tunnel mesh overlaps the footprint)
		end
		marker(root, e.id, e.name, pos, e.out, e.dests)
		table.insert(lines, ("  %-14s %-16s (%.0f, %.1f, %.0f)%s"):format(e.id, e.name, pos.X, pos.Y, pos.Z,
			if moved > 0 then (" nudged %.0f studs"):format(moved) else ""))
	end
else
	table.insert(lines, "  (no workspace.Interactables.V2Markers.City: Crumbton exits skipped)")
end

------------------------------------------------------------------ The Hollow
local pads = CollectionService:GetTagged("TrolleyPad")
local plots = CollectionService:GetTagged("DenPlot")
if #pads > 0 or #plots > 0 then
	local root = child(child(interactables, "Hollow"), "ExitPoints")
	for _, c in root:GetChildren() do
		c:Destroy()
	end
	local exclude: { Instance } = { root }
	local arrival = CollectionService:GetTagged("TunnelArrival")[1]
	local arrivalPos: Vector3? = if arrival and arrival:IsA("BasePart") then arrival.Position else nil
	for _, pad in pads do
		local cf = if pad:IsA("BasePart") then pad.CFrame elseif pad:IsA("Model") then pad:GetPivot() else nil
		if not cf then
			continue
		end
		local mode = pad:GetAttribute("Mode")
		local ranger = mode == "Ranger"
		local out = if arrivalPos then arrivalPos - cf.Position else cf.LookVector
		local y = groundAt(cf.Position.X, cf.Position.Z, exclude) or cf.Position.Y
		local pos = Vector3.new(cf.Position.X, y, cf.Position.Z)
		local id = if ranger then "hollow_ranger" else "hollow_hub"
		if root:FindFirstChild("ExitPoint_" .. id) then
			id ..= "_" .. made   -- more than one pad of a mode: keep ids unique
		end
		marker(root, id, if ranger then "Ranger Trolley" else "Hollow Crossroads", pos, out, if ranger then RANGER_DESTS else HUB_DESTS)
		table.insert(lines, ("  %-14s on TrolleyPad %s (%.0f, %.1f, %.0f)"):format(id, pad.Name, pos.X, pos.Y, pos.Z))
	end
	for _, plot in plots do
		local base = if plot:IsA("Model") then plot.PrimaryPart else nil
		if not base then
			continue
		end
		local idx = plot:GetAttribute("PlotIndex")
		local cf = base.CFrame * CFrame.new(-14, 0, -30)
		local y = groundAt(cf.Position.X, cf.Position.Z, exclude) or cf.Position.Y
		local pos = Vector3.new(cf.Position.X, y, cf.Position.Z)
		local id = ("hollow_den_%02d"):format(if type(idx) == "number" then idx else made)
		marker(root, id, "Den Lane", pos, cf.LookVector, DEN_DESTS)
	end
	table.insert(lines, ("  %d den exits (hollow_den_NN, plot-local (-14,0,-30))"):format(#plots))
else
	table.insert(lines, "  (no TrolleyPad / DenPlot: Hollow exits skipped)")
end

print(("[PlaceExitPoints] %d exit markers\n%s"):format(made, table.concat(lines, "\n")))
