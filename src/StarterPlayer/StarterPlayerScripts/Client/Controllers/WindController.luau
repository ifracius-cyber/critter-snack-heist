--!strict
-- WindController: client-only foliage wind (cosmetic; never touches gameplay state).
--
-- * Sways every MeshPart tagged "WindSway" (placed by tools/studio/PlaceFoliage.luau: grass, flowers, bushes, tree
--   canopies, palm fronds, planter plants). Each part rotates a few degrees about its own base, the axis perpendicular
--   to Workspace.GlobalWind, so tips move with the wind. Amplitude = attribute SwayAmp (degrees) x wind strength.
-- * Only parts within RANGE studs of the camera move; the nearby set is rebuilt every REFRESH seconds from a 64-stud
--   spatial hash. At most BUDGET parts are moved per frame with one workspace:BulkMoveTo (staggered round-robin when
--   more are in range). Parts leaving the range snap back to their rest CFrame.
-- * Park leaf / petal / pollen ParticleEmitters (parts tagged "AmbientFoliageFx", attribute AmbientRange) are enabled
--   only while the camera is within range.
-- * Reduced motion (player attribute LocalReducedMotion, SettingsController): no sway (everything at rest) and the
--   ambient emitters are off.
-- Runtime instances: none created; anchored foliage parts get client-local CFrames only.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local WindController = {}

local TAG = "WindSway"
local FX_TAG = "AmbientFoliageFx"
local RANGE = 120
local BUDGET = 150
local REFRESH = 0.5
local CELL = 64
local REF_WIND = 3.6 -- |GlobalWind| that gives the authored SwayAmp

type Entry = {
	part: BasePart,
	rest: CFrame,
	pivot: Vector3,
	offset: CFrame, -- rest relative to pivot (translation-only frame at the pivot)
	amp: number, -- radians at REF_WIND
	phase: number,
	freq: number,
	cell: number,
	active: boolean,
}

local player = Players.LocalPlayer
local entries: { [BasePart]: Entry } = {}
local cells: { [number]: { [BasePart]: Entry } } = {}
local nearby: { Entry } = {}
local cursor = 1
local reduced = false
local started = false
local fxParts: { [BasePart]: boolean } = {}
local fxOn: { [BasePart]: boolean } = {}

local function cellKey(x: number, z: number): number
	return math.floor(x / CELL) * 65536 + math.floor(z / CELL)
end

local function register(inst: Instance)
	if not inst:IsA("BasePart") then
		return
	end
	local part = inst :: BasePart
	if entries[part] then
		return
	end
	local rest = part.CFrame
	local pivot = rest.Position - Vector3.new(0, part.Size.Y * 0.5, 0)
	local ampDeg = part:GetAttribute("SwayAmp")
	local amp = math.rad(if type(ampDeg) == "number" then ampDeg else 2)
	local p = rest.Position
	local e: Entry = {
		part = part,
		rest = rest,
		pivot = pivot,
		offset = CFrame.new(pivot):Inverse() * rest,
		amp = amp,
		phase = (p.X * 0.071 + p.Z * 0.053) % (math.pi * 2),
		freq = 1.1 + ((p.X * 13.7 + p.Z * 7.3) % 1) * 0.8 + (if part.Size.Y > 8 then -0.5 else 0),
		cell = cellKey(p.X, p.Z),
		active = false,
	}
	entries[part] = e
	local c = cells[e.cell]
	if not c then
		c = {}
		cells[e.cell] = c
	end
	c[part] = e
end

local function unregister(inst: Instance)
	local part = inst :: BasePart
	local e = entries[part]
	if not e then
		return
	end
	entries[part] = nil
	local c = cells[e.cell]
	if c then
		c[part] = nil
	end
	e.active = false
end

local function registerFx(inst: Instance)
	if inst:IsA("BasePart") then
		fxParts[inst :: BasePart] = true
	end
end

local function setFx(part: BasePart, on: boolean)
	if fxOn[part] == on then
		return
	end
	fxOn[part] = on
	for _, ch in part:GetChildren() do
		if ch:IsA("ParticleEmitter") then
			ch.Enabled = on
		end
	end
end

local function restoreAll(list: { Entry })
	local parts, cfs = {}, {}
	for _, e in list do
		if e.part.Parent then
			table.insert(parts, e.part)
			table.insert(cfs, e.rest)
		end
		e.active = false
	end
	if #parts > 0 then
		Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

local function refresh()
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local cp = cam.CFrame.Position
	-- ambient emitters
	for part in fxParts do
		if part.Parent then
			local r = part:GetAttribute("AmbientRange")
			local range = if type(r) == "number" then r else 160
			setFx(part, (not reduced) and (part.Position - cp).Magnitude <= range)
		else
			fxParts[part] = nil
			fxOn[part] = nil
		end
	end
	if reduced then
		if #nearby > 0 then
			restoreAll(nearby)
			nearby = {}
		end
		return
	end
	local fresh: { Entry } = {}
	local r2 = RANGE * RANGE
	local n = math.ceil(RANGE / CELL)
	local ci, cj = math.floor(cp.X / CELL), math.floor(cp.Z / CELL)
	for i = ci - n, ci + n do
		for j = cj - n, cj + n do
			local c = cells[i * 65536 + j]
			if c then
				for _, e in c do
					local d = e.rest.Position - cp
					if d.X * d.X + d.Z * d.Z <= r2 then
						table.insert(fresh, e)
					end
				end
			end
		end
	end
	local keep: { [Entry]: boolean } = {}
	for _, e in fresh do
		keep[e] = true
	end
	local leaving: { Entry } = {}
	for _, e in nearby do
		if not keep[e] and e.active then
			table.insert(leaving, e)
		end
	end
	restoreAll(leaving)
	nearby = fresh
	if cursor > #nearby then
		cursor = 1
	end
end

local function step(t: number)
	local count = #nearby
	if reduced or count == 0 then
		return
	end
	local wind = Workspace.GlobalWind
	local flat = Vector3.new(wind.X, 0, wind.Z)
	local strength = math.clamp(flat.Magnitude / REF_WIND, 0, 2)
	if strength < 0.01 then
		return
	end
	local axis = Vector3.yAxis:Cross(flat.Unit) -- rotating about this tips the top toward the wind direction
	local parts, cfs = table.create(math.min(count, BUDGET)), table.create(math.min(count, BUDGET))
	local todo = math.min(count, BUDGET)
	for _ = 1, todo do
		local e = nearby[cursor]
		cursor += 1
		if cursor > count then
			cursor = 1
		end
		if e and e.part.Parent then
			local s = math.sin(t * e.freq + e.phase) * 0.65 + math.sin(t * e.freq * 2.3 + e.phase * 1.7) * 0.25 + 0.3
			local ang = e.amp * strength * s
			table.insert(parts, e.part)
			table.insert(cfs, CFrame.new(e.pivot) * CFrame.fromAxisAngle(axis, ang) * e.offset)
			e.active = true
		end
	end
	if #parts > 0 then
		Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

function WindController.init()
	if started then
		return
	end
	started = true
	for _, inst in CollectionService:GetTagged(TAG) do
		register(inst)
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(register)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(unregister)
	for _, inst in CollectionService:GetTagged(FX_TAG) do
		registerFx(inst)
	end
	CollectionService:GetInstanceAddedSignal(FX_TAG):Connect(registerFx)

	local function readReduced()
		local was = reduced
		reduced = player:GetAttribute("LocalReducedMotion") == true
		if reduced ~= was then
			refresh()
		end
	end
	readReduced()
	player:GetAttributeChangedSignal("LocalReducedMotion"):Connect(readReduced)

	local acc = REFRESH
	local clock = 0
	RunService.Heartbeat:Connect(function(dt: number)
		clock += dt
		acc += dt
		if acc >= REFRESH then
			acc = 0
			refresh()
		end
		step(clock)
	end)
end

return WindController
