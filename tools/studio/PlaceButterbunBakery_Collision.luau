local BOXES = {
{"Floor",72,0.53,56,0,-0.235,0},
{"WallS_W",52,15,2,-10,7.5,27},
{"WallS_E",12.6,15,2.6,30.3,7.5,27.3},
{"LintelS",8,5,2,20,12.5,27},
{"WallE_S",2.6,15,30,35.3,7.5,11},
{"WallE_N",2,15,16,35,7.5,-20},
{"LintelE",2,5,8,35,12.5,-8},
{"WallN",72,15,2,0,7.5,-27},
{"WallW_S",2,15,22,-35,7.5,15},
{"WallW_N",2,15,22,-35,7.5,-15},
{"LintelW",2,5,8,-35,12.5,0},
{"UpperMass",72,25,56,0,27.5,0},
{"Tower",8.6,35.5,8.6,32.3,32.75,24.3},
{"ParapetS",72,4.8,0.6,0,42.4,27.7},
{"ParapetN",72,4.8,0.6,0,42.4,-27.7},
{"ParapetW",0.6,4.8,54.8,-35.7,42.4,0},
{"ParapetE",0.6,4.8,54.8,35.7,42.4,0},
{"Counter",30.6,3.5,4.6,-6,1.75,18},
{"RoofBulkhead",8.5,7.45,6.5,10,43.725,-15},
{"WaterTank",6.8,11.4,6.8,-18,45.7,-10}
}
local sg = workspace.StaticGeometry
local ext, int = sg.bld_butterbun_bakery, sg.bld_butterbun_bakery_Interior
local CHS = game:GetService('ChangeHistoryService')
local rec = CHS:TryBeginRecording('Bakery collision + park gray shell')
local old = ext:FindFirstChild('Collision'); if old then old:Destroy() end
local col = Instance.new('Folder'); col.Name = 'Collision'
local pivot = Vector3.new(184, 0.5, -64)
for _, b in BOXES do
	local p = Instance.new('Part'); p.Name = b[1]; p.Anchored = true; p.Transparency = 1; p.CanCollide = true; p.CanQuery = true; p.CanTouch = false; p.CastShadow = false
	p.Size = Vector3.new(b[2], b[3], b[4]); p.CFrame = CFrame.new(pivot + Vector3.new(b[5], b[6], b[7])); p.Parent = col
end
col.Parent = ext
for _, m in {ext, int} do for _, p in m:GetDescendants() do if p:IsA('MeshPart') then p.CanCollide = false; p.CanTouch = false; p.CanQuery = false; pcall(function() p.CollisionFidelity = Enum.CollisionFidelity.Box end) end end end
pcall(function() ext.ModelStreamingMode = Enum.ModelStreamingMode.Atomic; int.ModelStreamingMode = Enum.ModelStreamingMode.Atomic end)
-- park the gray shell (walls, lintels, sign) so nothing is deleted
local SS = game:GetService('ServerStorage')
local pend = SS:FindFirstChild('PendingAssets') or Instance.new('Folder'); pend.Name = 'PendingAssets'; pend.Parent = SS
local park = pend:FindFirstChild('GrayboxBakeryShell') or Instance.new('Folder'); park.Name = 'GrayboxBakeryShell'; park.Parent = pend
local geo = workspace.Interactables.HeistZones.zone_bakery.Geometry
local moved = {}
for _, p in geo:GetChildren() do
	local n = p.Name
	if n:match('^Wall') or n:match('^Lintel') or n == 'ZoneSign' then p.Parent = park; table.insert(moved, n) end
end
if rec then CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit) end
return #BOXES .. ' collision boxes; parked: ' .. table.concat(moved, ', ')