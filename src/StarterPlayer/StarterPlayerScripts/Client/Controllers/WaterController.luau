--!strict
-- WaterController: client-only ocean surface detail (cosmetic; never touches gameplay state). CONTRACTS §8h.
--
-- * Surface layers: the invisible carrier Part tagged "WaterSurface" (tools/studio/IslandTerrain.luau places it with
--   its top face at Island.waterLevel + Island.surface.height, 2048 x 2048 studs, CanCollide/CanQuery/CanTouch off) holds two
--   Blender-made Texture layers on its Top face ("Ripple", "Sparkle"). Each Texture drifts by its attributes
--   DriftU / DriftV (studs per second) through OffsetStudsU/V, updated at 30 Hz.
--   Fade: layers fade out with camera height (FADE_Y0 -> FADE_Y1 above the water) and when the camera is further
--   than CULL_DIST from the island centre (horizontal); fully faded layers are hidden (Transparency 1), which also
--   saves the phone the overdraw from aerial / far views. Attribute BaseTransparency = the authored transparency.
-- * Shore foam: MeshParts tagged "ShoreFoam" (PlaceShoreFoam) within FOAM_RANGE of the camera gently pulse
--   (Transparency) and lap in/out along their local Z (shore normal) with a wave that travels along the shore
--   (attribute Along = distance along the foam line, attribute Rest = rest CFrame written at placement). Moved with
--   one Workspace:BulkMoveTo per tick (15 Hz, max FOAM_BUDGET parts).
-- * Reduced motion (player attribute LocalReducedMotion, SettingsController): no drift, no pulse, no lapping; layers
--   and foam stay at rest (still visible).
-- Runtime instances: none created. Client-local Texture offsets / transparencies and foam CFrames only.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Island = require(ReplicatedStorage.Shared.Config.Island)

local WaterController = {}

local SURFACE_TAG = "WaterSurface"
local FOAM_TAG = "ShoreFoam"
local LAYER_HZ = 1 / 30
local FOAM_HZ = 1 / 15
local FADE_Y0 = 220 -- camera height above water where layers start fading
local FADE_Y1 = 520 -- fully hidden above this
local CULL_DIST = 1500 -- horizontal distance from Island.surface.centre where layers hide
local FOAM_RANGE = 280
local FOAM_BUDGET = 80
local FOAM_REFRESH = 0.5
local FOAM_PULSE = 0.22 -- transparency swing
local FOAM_LAP = 0.9 -- studs in/out
local FOAM_SPEED = 0.9 -- rad/s
local FOAM_WAVELEN = 70 -- studs along the shore per pulse cycle

type Layer = { tex: Texture, du: number, dv: number, base: number }
type Foam = { part: BasePart, rest: CFrame, along: number, base: number }

local player = Players.LocalPlayer
local layers: { Layer } = {}
local foams: { [BasePart]: Foam } = {}
local nearFoam: { Foam } = {}
local reduced = false
local started = false

local function addSurface(inst: Instance)
	if not inst:IsA("BasePart") then
		return
	end
	for _, t in inst:GetChildren() do
		if t:IsA("Texture") then
			local du, dv, base = t:GetAttribute("DriftU"), t:GetAttribute("DriftV"), t:GetAttribute("BaseTransparency")
			table.insert(layers, {
				tex = t,
				du = if type(du) == "number" then du else 0,
				dv = if type(dv) == "number" then dv else 0,
				base = if type(base) == "number" then base else t.Transparency,
			})
		end
	end
end

local function addFoam(inst: Instance)
	if not inst:IsA("BasePart") or foams[inst :: BasePart] then
		return
	end
	local part = inst :: BasePart
	local rest = part:GetAttribute("Rest")
	local along = part:GetAttribute("Along")
	foams[part] = {
		part = part,
		rest = if typeof(rest) == "CFrame" then rest else part.CFrame,
		along = if type(along) == "number" then along else 0,
		base = part.Transparency,
	}
end

local function restFoam(list: { Foam })
	local parts, cfs = {}, {}
	for _, f in list do
		if f.part.Parent then
			f.part.Transparency = f.base
			table.insert(parts, f.part)
			table.insert(cfs, f.rest)
		end
	end
	if #parts > 0 then
		Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

local function refreshFoam()
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local cp = cam.CFrame.Position
	local r2 = FOAM_RANGE * FOAM_RANGE
	local fresh: { Foam } = {}
	local keep: { [Foam]: boolean } = {}
	for part, f in foams do
		if not part.Parent then
			foams[part] = nil
		else
			local d = f.rest.Position - cp
			if d.X * d.X + d.Z * d.Z <= r2 and #fresh < FOAM_BUDGET then
				table.insert(fresh, f)
				keep[f] = true
			end
		end
	end
	local leaving: { Foam } = {}
	for _, f in nearFoam do
		if not keep[f] then
			table.insert(leaving, f)
		end
	end
	restFoam(leaving)
	nearFoam = if reduced then {} else fresh
end

local function stepFoam(t: number)
	if reduced or #nearFoam == 0 then
		return
	end
	local parts, cfs = table.create(#nearFoam), table.create(#nearFoam)
	local k = 2 * math.pi / FOAM_WAVELEN
	for _, f in nearFoam do
		if f.part.Parent then
			local s = math.sin(t * FOAM_SPEED - f.along * k)
			f.part.Transparency = math.clamp(f.base + FOAM_PULSE * (0.5 - 0.5 * s), 0, 1)
			table.insert(parts, f.part)
			table.insert(cfs, f.rest * CFrame.new(0, 0, FOAM_LAP * s)) -- local Z = shore normal (+Z = sea)
		end
	end
	if #parts > 0 then
		Workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

local function stepLayers(t: number)
	if #layers == 0 then
		return
	end
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local cp = cam.CFrame.Position
	local c = Island.surface.centre
	local horiz = math.sqrt((cp.X - c[1]) ^ 2 + (cp.Z - c[2]) ^ 2)
	local height = cp.Y - Island.waterLevel
	local fade = math.clamp((height - FADE_Y0) / (FADE_Y1 - FADE_Y0), 0, 1)
	if horiz > CULL_DIST then
		fade = 1
	end
	for _, l in layers do
		local tex = l.tex
		if fade >= 1 then
			tex.Transparency = 1
		else
			tex.Transparency = l.base + (1 - l.base) * fade
			if not reduced then
				tex.OffsetStudsU = (t * l.du) % tex.StudsPerTileU
				tex.OffsetStudsV = (t * l.dv) % tex.StudsPerTileV
			end
		end
	end
end

function WaterController.init()
	if started then
		return
	end
	started = true
	for _, inst in CollectionService:GetTagged(SURFACE_TAG) do
		addSurface(inst)
	end
	CollectionService:GetInstanceAddedSignal(SURFACE_TAG):Connect(addSurface)
	for _, inst in CollectionService:GetTagged(FOAM_TAG) do
		addFoam(inst)
	end
	CollectionService:GetInstanceAddedSignal(FOAM_TAG):Connect(addFoam)
	CollectionService:GetInstanceRemovedSignal(FOAM_TAG):Connect(function(inst: Instance)
		foams[inst :: BasePart] = nil
	end)

	local function readReduced()
		reduced = player:GetAttribute("LocalReducedMotion") == true
		if reduced then
			restFoam(nearFoam)
			nearFoam = {}
		end
		refreshFoam()
	end
	readReduced()
	player:GetAttributeChangedSignal("LocalReducedMotion"):Connect(readReduced)

	local clock, accL, accF, accR = 0, 0, 0, 0
	RunService.Heartbeat:Connect(function(dt: number)
		clock += dt
		accL += dt
		accF += dt
		accR += dt
		if accR >= FOAM_REFRESH then
			accR = 0
			refreshFoam()
		end
		if accL >= LAYER_HZ then
			accL = 0
			stepLayers(clock)
		end
		if accF >= FOAM_HZ then
			accF = 0
			stepFoam(clock)
		end
	end)
end

return WaterController
