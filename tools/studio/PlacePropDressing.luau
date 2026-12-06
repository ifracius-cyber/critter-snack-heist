--!nocheck
--[[
PlacePropDressing.luau (owner feedback #2 art pass, 2026-12-06). Run in the EDIT datamodel of EACH place AFTER
BuildPropKits.luau (needs ReplicatedStorage.Assets.Props). Idempotent; the previous dressing is parked, never deleted.

Puts the Blender visuals on the invisible gameplay markers (owner rule: everything visible is a Blender model):
  * tag SellStation -> SellStand clone on the marker, sign = the marker's DisplayName, facing the marker LookVector.
  * tag ExitPoint   -> exit visual sized to the marker Radius (Ring mesh = 10 studs across -> scale Radius*2/10):
        full ExitGate (arch + ring + sign = DisplayName) where nothing else marks the spot (city street exits);
        ring only where the place already has a structure: tunnel mouths (city_plaza / city_north / city_south),
        trolley stops (city_southln, Hollow pads) and den-lane exits (20 arches on the ring road would crowd it).
    One-off (Crumbton, 2026-12-06): Downtown.Furniture.street.prop_plaza_bench stood inside the Clock Square ring and
    was parked to ServerStorage.PendingAssets.PropDressing_Clear (ParkedFrom / ParkedCFrame attributes).
    The gate faces the marker LookVector (= out of the exit), so you read the sign walking up to it.
Dressing goes to workspace.Dressing.PropDressing (non-queryable, so it never blocks prompts or the exit checks).
Markers and gameplay code are untouched. The Hollow spin machines are placed by PlaceSpinMachines.luau.
]]
local CS = game:GetService("CollectionService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

-- city_southln is a trolley stop (pole + sign already there), like the Hollow pads.
local RING_ONLY = { city_plaza = true, city_north = true, city_south = true, city_southln = true }
local function ringOnly(id: string): boolean
	return RING_ONLY[id] == true or id:sub(1, 7) == "hollow_"
end

local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local props = RS:FindFirstChild("Assets") and RS.Assets:FindFirstChild("Props")
assert(props and props:FindFirstChild("SellStand") and props:FindFirstChild("ExitGate"), "Run BuildPropKits.luau first")

local dressing = folder(workspace, "Dressing")
local old = dressing:FindFirstChild("PropDressing")
if old then
	old.Name = "PropDressing_" .. os.date("%H%M%S")
	old.Parent = folder(folder(SS, "PendingAssets"), "PropDressing_Old")
end
local root = folder(dressing, "PropDressing")

local function flatYaw(cf: CFrame, at: Vector3): CFrame
	local look = Vector3.new(cf.LookVector.X, 0, cf.LookVector.Z)
	look = if look.Magnitude < 0.1 then Vector3.new(0, 0, -1) else look.Unit
	return CFrame.lookAt(at, at + look)
end

local function finish(m: Model)
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanTouch = false
			p.CanQuery = false
		end
	end
	m.Parent = root
end

local function setSign(m: Model, text: string)
	local s = m:FindFirstChild("Sign")
	local t = s and s:FindFirstChildWhichIsA("TextLabel", true)
	if t then
		t.Text = string.upper(text)
	end
end

-- Stand spot: the marker, or the nearest clear spot within STAND_NUDGE studs (stays inside SELL_RANGE 12), so it
-- never sits inside island dressing (old carts, trolley signs, lamps). Facing: the most open side (longest free
-- ray at chest height), i.e. toward the street / plaza you walk up from.
local STAND_NUDGE = 6
local _, standSize = props.SellStand:GetBoundingBox()
local function solidParams(extra)
	local ex = { root, workspace.Terrain }
	for _, e in extra do table.insert(ex, e) end
	local op = OverlapParams.new()
	op.FilterType = Enum.RaycastFilterType.Exclude
	op.FilterDescendantsInstances = ex
	return op
end
local function clearAt(pos, yaw, op)
	local cf = CFrame.new(pos + Vector3.new(0, 0.6 + standSize.Y / 2, 0)) * CFrame.Angles(0, yaw, 0)
	for _, p in workspace:GetPartBoundsInBox(cf, standSize - Vector3.new(0, 1, 0), op) do
		if p.CanCollide and p.Transparency < 1 then return false end
	end
	return true
end
local function openYaw(pos, ignore)
	local rp = RaycastParams.new()
	rp.FilterType = Enum.RaycastFilterType.Exclude
	rp.FilterDescendantsInstances = ignore
	local best, bestYaw = -1, 0
	for i = 0, 7 do
		local yaw = i * math.pi / 4
		local dir = (CFrame.Angles(0, yaw, 0).LookVector) * 40
		local hit = workspace:Raycast(pos + Vector3.new(0, 3, 0), dir, rp)
		local d = if hit then hit.Distance else 40
		if d > best + 0.5 then best, bestYaw = d, yaw end
	end
	return bestYaw
end

local lines = {}
local stands = 0
for _, mk in CS:GetTagged("SellStation") do
	if not mk:IsA("BasePart") then continue end
	local base = mk.Position - Vector3.new(0, mk.Size.Y / 2, 0)
	local m = props.SellStand:Clone()
	m.Name = "SellStand_" .. tostring(mk:GetAttribute("StationId") or mk.Name)
	local op = solidParams({ mk })
	local spot, spotYaw = nil, 0
	for r = 0, STAND_NUDGE, 3 do
		for a = 0, (if r == 0 then 0 else 7) do
			local p = base + (if r == 0 then Vector3.zero else Vector3.new(math.cos(a * math.pi / 4), 0, math.sin(a * math.pi / 4)) * r)
			local yaw = openYaw(p, { root, mk })
			if clearAt(p, yaw, op) then spot, spotYaw = p, yaw break end
		end
		if spot then break end
	end
	if not spot then
		spot, spotYaw = base, openYaw(base, { root, mk })
		table.insert(lines, "  !! " .. m.Name .. ": no clear spot within " .. STAND_NUDGE .. " studs, CHECK IT")
	end
	m:PivotTo(CFrame.new(spot) * CFrame.Angles(0, spotYaw, 0))
	setSign(m, tostring(mk:GetAttribute("DisplayName") or "Sell Snacks"))
	finish(m)
	stands += 1
end
table.insert(lines, ("%d sell stands"):format(stands))

local gates, rings = 0, 0
for _, mk in CS:GetTagged("ExitPoint") do
	if not mk:IsA("BasePart") then continue end
	local id = tostring(mk:GetAttribute("ExitId") or mk.Name)
	local radius = tonumber(mk:GetAttribute("Radius")) or 7
	local base = mk.Position - Vector3.new(0, mk.Size.Y / 2, 0)
	local m = props.ExitGate:Clone()
	m.Name = "Exit_" .. id
	if ringOnly(id) then
		for _, c in m:GetChildren() do
			if c.Name ~= "Ring" then c:Destroy() end
		end
		m.PrimaryPart = m.Ring
		m.WorldPivot = CFrame.new()
		rings += 1
	else
		setSign(m, tostring(mk:GetAttribute("DisplayName") or "Exit"))
		gates += 1
	end
	-- Terrain renders a little above its ray height (the Hollow den-lane rings vanished under the sand): lift there.
	local rp = RaycastParams.new()
	rp.FilterType = Enum.RaycastFilterType.Exclude
	rp.FilterDescendantsInstances = { root, mk }
	local hit = workspace:Raycast(base + Vector3.new(0, 4, 0), Vector3.new(0, -10, 0), rp)
	local lift = if hit and hit.Instance == workspace.Terrain then 0.95 else 0.05
	m:PivotTo(flatYaw(mk.CFrame, base + Vector3.new(0, lift, 0)))
	m:ScaleTo(radius * 2 / 10)
	finish(m)
end
table.insert(lines, ("%d exit gates, %d ring-only exits"):format(gates, rings))

local msg = "[PlacePropDressing] " .. table.concat(lines, "; ")
print(msg)
return msg
