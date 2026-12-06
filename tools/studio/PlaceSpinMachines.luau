--!nocheck
--[[
PlaceSpinMachines.luau  (lead-scripter, C13, 2026-12-06)  THE HOLLOW place (or the AllInOne graybox), Edit mode.
Command bar script. Places one invisible "SpinMachine" marker in every den plot (tag DenPlot). SpinService
(server) gives each tagged marker its "SpinPrompt" ProximityPrompt at runtime; the client hides prompts on other
players' dens. The marker is gameplay only (owner rule: visible art is Blender): if ServerStorage.SpinMachineKit
(a Model from the Blender spin-machine export) exists, a clone is placed as the visual on the same pivot.

Layout (den kit frame, PlaceDenKit.luau): pivot = PlotBase top centre, local -Z = ring road, plot 40 x 40.
  BuildVolume x +-18, z -18..12 (floor up)   shell hill z ~11.8..20, |x| <= ~15   border segments x = +-19.5
  CrumbJar (-17, 15) left of the hill  ->  SpinMachine (17.2, 15.5) mirrors it on the right, facing the gate (-Z).
Marker: Part 3 x 5 x 3, Anchored, Transparency 1, CanCollide/CanTouch false, CanQuery true (prompt + range checks),
  tag SpinMachine, attribute PlotIndex = the plot's PlotIndex. Parent = the DenPlot model.
Idempotent: an existing SpinMachine in a plot is parked to ServerStorage.PendingAssets.SpinMachines_Old (never
deleted) before the new one is placed. Reports overlaps with BuildVolume / DoorPath / CrumbJar / kit collision.
Optional globals: LIMIT (plots to do, default all), OFFSET = Vector3 to override the local spot.
]]
local LIMIT = LIMIT or 999
local SPOT = OFFSET or Vector3.new(17.2, 0, 15.5)
local SIZE = Vector3.new(3, 5, 3)

local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local CF = CFrame.new

local log = {}
local function say(s) table.insert(log, s); print("[SpinMachines] " .. s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local function park(inst)
	if inst and inst.Parent then
		inst:SetAttribute("ParkedFrom", inst.Parent:GetFullName())
		inst.Parent = folder(folder(SS, "PendingAssets"), "SpinMachines_Old")
	end
end
-- OBB overlap (separating axis), pad shrinks/grows both boxes
local function overlaps(cfA, sA, cfB, sB, pad)
	pad = pad or 0
	local hA, hB = sA / 2 + Vector3.one * pad, sB / 2 + Vector3.one * pad
	local axes = { cfA.RightVector, cfA.UpVector, cfA.LookVector, cfB.RightVector, cfB.UpVector, cfB.LookVector }
	for _, a in { cfA.RightVector, cfA.UpVector, cfA.LookVector } do
		for _, b in { cfB.RightVector, cfB.UpVector, cfB.LookVector } do
			local c = a:Cross(b)
			if c.Magnitude > 1e-4 then table.insert(axes, c.Unit) end
		end
	end
	local d = cfB.Position - cfA.Position
	local function proj(cf, h, ax)
		return math.abs(cf.RightVector:Dot(ax)) * h.X + math.abs(cf.UpVector:Dot(ax)) * h.Y + math.abs(cf.LookVector:Dot(ax)) * h.Z
	end
	for _, ax in axes do
		if math.abs(d:Dot(ax)) > proj(cfA, hA, ax) + proj(cfB, hB, ax) then return false end
	end
	return true
end

local kitTemplate = SS:FindFirstChild("SpinMachineKit")
if kitTemplate and not kitTemplate:IsA("Model") then kitTemplate = nil end
say(kitTemplate and "visual: ServerStorage.SpinMachineKit found, cloning it onto each marker"
	or "visual: no ServerStorage.SpinMachineKit yet (Blender model pending); markers only")

local plots = CS:GetTagged("DenPlot")
table.sort(plots, function(a, b) return (a:GetAttribute("PlotIndex") or 0) < (b:GetAttribute("PlotIndex") or 0) end)
local placed, hits = 0, {}
for _, plot in plots do
	local idx = plot:GetAttribute("PlotIndex")
	local base = plot:FindFirstChild("PlotBase")
	if type(idx) ~= "number" or idx > LIMIT or not (base and base:IsA("BasePart")) then continue end
	for _, d in plot:GetChildren() do
		if d.Name == "SpinMachine" or CS:HasTag(d, "SpinMachine") then park(d) end
	end
	local top = base.CFrame * CF(0, base.Size.Y / 2, 0)
	-- facing -Z (toward the gate / road): the prompt reads from the plot's front.
	local cf = top * CF(SPOT.X, SPOT.Y + SIZE.Y / 2, SPOT.Z) * CFrame.Angles(0, math.pi, 0)
	local m = Instance.new("Part")
	m.Name = "SpinMachine"
	m.Size = SIZE
	m.CFrame = cf
	m.Anchored = true
	m.Transparency = 1
	m.CanCollide = false
	m.CanTouch = false
	m.CanQuery = true
	m.CastShadow = false
	m.Locked = true
	m:SetAttribute("PlotIndex", idx)
	CS:AddTag(m, "SpinMachine")
	m.Parent = plot
	if kitTemplate then
		local v = kitTemplate:Clone()
		v.Name = "SpinMachineVisual"
		v:PivotTo(top * CF(SPOT.X, SPOT.Y, SPOT.Z))   -- kit front is -Z (BuildPropKits): already faces the gate
		for _, p in v:GetDescendants() do
			if p:IsA("BasePart") then p.Anchored = true; p.CanTouch = false; p.CanQuery = false end
		end
		v.Parent = m
	end
	placed += 1
	-- keep-clear checks
	for _, d in plot:GetDescendants() do
		if d:IsA("BasePart") and d ~= m and not d:IsDescendantOf(m) then
			local tagged = CS:HasTag(d, "BuildVolume") or CS:HasTag(d, "DoorPath") or CS:HasTag(d, "CrumbJar")
				or (d:FindFirstAncestor("CrumbJar") ~= nil) or (d.Name:sub(1, 4) == "Col_" and d.CanCollide)
			if tagged and overlaps(cf, SIZE, d.CFrame, d.Size, -0.05) then
				table.insert(hits, plot.Name .. ":" .. d:GetFullName():sub(-40))
			end
		end
	end
	if idx % 5 == 0 then task.wait() end
end
say(("placed %d SpinMachine marker(s) in %d DenPlot(s); tag SpinMachine total = %d"):format(placed, #plots, #CS:GetTagged("SpinMachine")))
say(("keep-clear: %d overlap(s)%s"):format(#hits, #hits > 0 and (": " .. table.concat(hits, "; "):sub(1, 900)) or ""))
return table.concat(log, "\n")
