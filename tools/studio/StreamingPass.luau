-- StreamingPass (owner feedback #3, 2026-12-07): "assets load in as players get closer", every device, both places.
-- Run in the Edit datamodel of Crumbton or The Hollow (detects which by PlaceId). Reversible: every changed Model
-- keeps its old values in attributes PreStreamMode / PreStreamLod, the Workspace in PreStream* attributes, and
-- marker Folders turned into Models carry PreStreamClass = "Folder" (the emptied Folders are parked in
-- ServerStorage.PendingAssets.StreamingPass_Folders). MODE = "revert" undoes it, "report" only counts.
--
-- Rules:
--  * Workspace: StreamingEnabled on, StreamOutBehavior Opportunistic, IntegrityMode PauseOutsideLoadedArea,
--    MinRadius 64 both places, TargetRadius per place (Crumbton 512, the Hollow 768: open desert, long sightlines).
--  * Atomic: the outermost Default Model of every building / shop / prop / foliage / den piece, so it pops in whole
--    (never half a stall). Skips characters (Humanoid), runtime folders, and huge ground-like models (any side >
--    MAX_ATOMIC studs), which stream per part; models inside those are still considered.
--  * SLIM level of detail: Atomic models bigger than SLIM_MIN studs (buildings, mesas, cliffs) keep a low-detail
--    stand-in when streamed out, so the skyline does not pop.
--  * Persistent: only what scripts must always have: the marker folders (sell stations, exit points, heist zone
--    markers, big heist sites). They are invisible parts; each Folder becomes a Persistent Model with the same
--    name and children (paths unchanged).
local MODE = "apply" -- "apply" | "revert" | "report"

local CS = game:GetService("CollectionService")
local Players = game:GetService("Players")
local W = workspace

local PLACES = {
	[105269257402040] = { name = "Crumbton", target = 512 },
	[90576063174246] = { name = "Hollow", target = 768 },
}
local place = PLACES[game.PlaceId]
assert(place, "StreamingPass: unknown place " .. tostring(game.PlaceId))

local MAX_ATOMIC = 260 -- studs, largest side of a model that is still sent whole
local SLIM_MIN = 40    -- studs, largest side above which an Atomic model gets SLIM
local SKIP_TOP = { Camera = true, Terrain = true, RuntimePickups = true, RuntimeNpcs = true, RuntimeTownsfolk = true,
	RuntimeDens = true, AmbientBirds = true, ClientWeather = true, ClientDesert = true }
local PERSIST_FOLDERS = { SellStations = true, ExitPoints = true, ZoneMarkers = true, HeistEventSites = true }

local report = { atomic = 0, slim = 0, persistent = 0, skippedBig = 0 }

local function maxSide(m: Model): number
	local ok, _, size = pcall(function()
		return m:GetBoundingBox()
	end)
	if not ok or not size then
		return 0
	end
	return math.max(size.X, size.Y, size.Z)
end

local function remember(m: Model)
	if m:GetAttribute("PreStreamMode") == nil then
		m:SetAttribute("PreStreamMode", m.ModelStreamingMode.Name)
		m:SetAttribute("PreStreamLod", m.LevelOfDetail.Name)
	end
end

local function parkFolder(f: Folder, wasAt: string)
	local SS = game:GetService("ServerStorage")
	local pending = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	pending.Name = "PendingAssets"
	pending.Parent = SS
	local park = pending:FindFirstChild("StreamingPass_Folders") or Instance.new("Folder")
	park.Name = "StreamingPass_Folders"
	park.Parent = pending
	f:SetAttribute("WasAt", wasAt)
	f.Parent = park
end

local function folderToModel(f: Folder)
	local m = Instance.new("Model")
	m.Name = f.Name
	for k, v in f:GetAttributes() do
		m:SetAttribute(k, v)
	end
	for _, t in CS:GetTags(f) do
		CS:AddTag(m, t)
	end
	m:SetAttribute("PreStreamClass", "Folder")
	m.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
	local parent = f.Parent
	for _, c in f:GetChildren() do
		c.Parent = m
	end
	m.Parent = parent
	parkFolder(f, parent and parent:GetFullName() or "?")
	report.persistent += 1
end

local handle: (Instance) -> ()

local function walk(inst: Instance)
	for _, c in inst:GetChildren() do
		handle(c)
	end
end

handle = function(c: Instance)
	if c:IsA("Folder") then
		if PERSIST_FOLDERS[c.Name] then
			folderToModel(c)
		else
			walk(c)
		end
		return
	end
	if not c:IsA("Model") then
		return
	end
	local mode = c.ModelStreamingMode
	if mode == Enum.ModelStreamingMode.Persistent or mode == Enum.ModelStreamingMode.PersistentPerPlayer then
		return -- already chosen on purpose (Ocean, marker models)
	end
	if mode == Enum.ModelStreamingMode.Atomic then
		if maxSide(c) > SLIM_MIN and c.LevelOfDetail ~= Enum.ModelLevelOfDetail.SLIM then
			remember(c)
			c.LevelOfDetail = Enum.ModelLevelOfDetail.SLIM
			report.slim += 1
		end
		return
	end
	if c:FindFirstChildWhichIsA("Humanoid", true) or not c:FindFirstChildWhichIsA("BasePart", true) then
		walk(c)
		return
	end
	local side = maxSide(c)
	if side > MAX_ATOMIC then
		report.skippedBig += 1
		walk(c)
		return
	end
	remember(c)
	c.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	report.atomic += 1
	if side > SLIM_MIN then
		c.LevelOfDetail = Enum.ModelLevelOfDetail.SLIM
		report.slim += 1
	end
end

local function count(): string
	local c = {}
	for _, d in W:GetDescendants() do
		if d:IsA("Model") then
			local k = d.ModelStreamingMode.Name .. "/" .. d.LevelOfDetail.Name
			c[k] = (c[k] or 0) + 1
		end
	end
	local s = {}
	for k, v in c do
		table.insert(s, k .. "=" .. v)
	end
	table.sort(s)
	return table.concat(s, " ")
end

local function revert(): string
	local n = 0
	for _, d in W:GetDescendants() do
		if d:IsA("Model") then
			if d:GetAttribute("PreStreamClass") == "Folder" then
				local f = Instance.new("Folder")
				f.Name = d.Name
				for k, v in d:GetAttributes() do
					if k ~= "PreStreamClass" then
						f:SetAttribute(k, v)
					end
				end
				for _, t in CS:GetTags(d) do
					CS:AddTag(f, t)
				end
				for _, c in d:GetChildren() do
					c.Parent = f
				end
				f.Parent = d.Parent
				d.Parent = nil -- the empty wrapper this pass made; its children went back to a Folder
				n += 1
			else
				local pm, pl = d:GetAttribute("PreStreamMode"), d:GetAttribute("PreStreamLod")
				if type(pm) == "string" then
					d.ModelStreamingMode = (Enum.ModelStreamingMode :: any)[pm]
					if type(pl) == "string" then
						d.LevelOfDetail = (Enum.ModelLevelOfDetail :: any)[pl]
					end
					d:SetAttribute("PreStreamMode", nil)
					d:SetAttribute("PreStreamLod", nil)
					n += 1
				end
			end
		end
	end
	local t = W:GetAttribute("PreStreamTargetRadius")
	if type(t) == "number" then
		W.StreamingTargetRadius = t
		W.StreamingMinRadius = W:GetAttribute("PreStreamMinRadius") or W.StreamingMinRadius
	end
	return "reverted " .. n .. " models"
end

if MODE == "revert" then
	return revert()
elseif MODE == "report" then
	return place.name .. ": target " .. W.StreamingTargetRadius .. " | " .. count()
end

local before = count()
if W:GetAttribute("PreStreamTargetRadius") == nil then
	W:SetAttribute("PreStreamTargetRadius", W.StreamingTargetRadius)
	W:SetAttribute("PreStreamMinRadius", W.StreamingMinRadius)
end
W.StreamingEnabled = true
W.StreamingMinRadius = 64
W.StreamingTargetRadius = place.target
W.StreamOutBehavior = Enum.StreamOutBehavior.Opportunistic
W.StreamingIntegrityMode = Enum.StreamingIntegrityMode.PauseOutsideLoadedArea

for _, top in W:GetChildren() do
	if not SKIP_TOP[top.Name] and not Players:GetPlayerFromCharacter(top) then
		handle(top)
	end
end

return ("%s: target %d | atomic +%d, slim +%d, persistent +%d, big kept per-part %d\nbefore: %s\nafter:  %s")
	:format(place.name, place.target, report.atomic, report.slim, report.persistent, report.skippedBig, before, count())
