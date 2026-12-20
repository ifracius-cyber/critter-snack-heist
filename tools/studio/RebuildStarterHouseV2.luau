--!nocheck
-- Starter house v2 (owner-approved floor plan, 2026-12-20): bigger house with real rooms, garage moved 4 studs
-- right, driveway narrowed to 14 wide. Run once in Studio Edit (command bar or MCP execute_luau).
-- Backs up the old template to ServerStorage.Backups.StarterHouse_v1 first. Edits only the template in
-- ServerStorage.AssetLibrary.Plots.StarterHouse (PlotServer copies it when a player joins).
--
-- Plan (template space, studs): main house x -40..14, z -40..6, floor top y 3.05, walls to y 15.
--   Living x -40..-12 / Kitchen x -12..14 (z -11..6), hall z -16..-11,
--   Mom's room x -40..-20, bath x -20..-14 and corridor x -14..-10 (z -28..-16), mudroom x -20..-10 (z -40..-28),
--   player bedroom x -10..14 (z -40..-16), laundry + storage behind the garage (x 14..39.5, z -40..-20.5).
local T = game.ServerStorage.AssetLibrary.Plots.StarterHouse
if T:GetAttribute("HouseVersion") == 2 then return "already v2" end

local backups = game.ServerStorage:FindFirstChild("Backups")
if not backups then backups = Instance.new("Folder"); backups.Name = "Backups"; backups.Parent = game.ServerStorage end
if not backups:FindFirstChild("StarterHouse_v1") then
	local c = T:Clone(); c.Name = "StarterHouse_v1"; c.Parent = backups
end

local H = T.House
local S, R, P, G, Y = H.Structure, H.Roof, H.Porch, H.Garage, T.Yard

local function near(a, b, tol) return math.abs(a - b) <= (tol or 0.6) end
local function posOf(i) if i:IsA("BasePart") then return i.Position end local cf = i:GetBoundingBox() return cf.Position end
local function find(parent, name, x, z, pred)
	for _, c in ipairs(parent:GetChildren()) do
		if c.Name == name then
			local p = posOf(c)
			if (x == nil or near(p.X, x)) and (z == nil or near(p.Z, z)) and (not pred or pred(c)) then return c end
		end
	end
end
local function move(i, d) if i then i:PivotTo(i:GetPivot() + d) end end

-- ---------------------------------------------------------------- samples
local brick = find(S, "Wall", -32.5, -0.5)
local inner = find(S, "Wall", 9.8, -18)
local roofS = find(R, "Roof", 1, -7.8)
local rake = find(R, "Roof", -36, -7.6)
local fasciaS = find(R, "Fascia", -13.8, 2)
local gFront = find(R, "Gable", -33.5, -9)
local gBack = find(R, "Gable", -33.5, -27)
local ridgeS = find(R, "RidgeCap", 1, -18)
local chim, chimCap, flue = R.Chimney, R.ChimneyCap, R.Flue
assert(brick and inner and roofS and rake and fasciaS and gFront and gBack and ridgeS, "sample parts missing")
local brickT = brick:Clone(); local innerT = inner:Clone(); local roofT = roofS:Clone(); local rakeT = rake:Clone()
local fasciaT = fasciaS:Clone(); local gableT = gFront:Clone(); local ridgeT = ridgeS:Clone()
local rotFront = gFront.CFrame - gFront.Position
local rotBack = gBack.CFrame - gBack.Position

local function part(tpl, parent, name, size, cf)
	local p = tpl:Clone(); p.Name = name; p.Size = size; p.CFrame = cf; p.Parent = parent; return p
end

-- wall segment builder: axis "x" runs along X at z = line; axis "z" runs along Z at x = line
local function seg(tpl, parent, axis, line, a1, a2, y1, y2, t)
	if a2 - a1 < 0.05 or y2 - y1 < 0.05 then return end
	if axis == "x" then
		part(tpl, parent, "Wall", Vector3.new(a2 - a1, y2 - y1, t), CFrame.new((a1 + a2) / 2, (y1 + y2) / 2, line))
	else
		part(tpl, parent, "Wall", Vector3.new(t, y2 - y1, a2 - a1), CFrame.new(line, (y1 + y2) / 2, (a1 + a2) / 2))
	end
end
local function wall(tpl, parent, axis, line, a1, a2, y1, y2, t, holes)
	holes = holes or {}
	table.sort(holes, function(a, b) return a.c < b.c end)
	local cur = a1
	for _, h in ipairs(holes) do
		local h1, h2 = h.c - h.w / 2, h.c + h.w / 2
		seg(tpl, parent, axis, line, cur, h1, y1, y2, t)
		seg(tpl, parent, axis, line, h1, h2, y1, h.y1, t)
		seg(tpl, parent, axis, line, h1, h2, h.y2, y2, t)
		cur = h2
	end
	seg(tpl, parent, axis, line, cur, a2, y1, y2, t)
end
local function win(c, w) return { c = c, w = w, y1 = 6, y2 = 12.5 } end
local function door(c, w) return { c = c, w = w or 4, y1 = 3, y2 = 11.5 } end

-- ---------------------------------------------------------------- move doors, windows, small fixtures first
local winFL = find(S, "Window", -27, -0.3); local winFR = find(S, "Window", 2, -0.3)
local winBL = find(S, "Window", -23.5, -35.7); local winBR = find(S, "Window", 9.5, -35.7)
local winL1 = find(S, "Window", -33.7, -26); local winL2 = find(S, "Window", -33.7, -10)
local winR1 = find(S, "Window", 35.7, -31); local winR2 = find(S, "Window", 35.7, -25)
assert(winFL and winFR and winBL and winBR and winL1 and winL2 and winR1 and winR2, "windows missing")
local winAnnex = winBR:Clone(); winAnnex.Parent = S
move(winAnnex, Vector3.new(11.5, 0, -4)) -- x 21 on the back wall (laundry)
move(winFL, Vector3.new(-6, 0, 6)); move(winFR, Vector3.new(-1, 0, 6))
move(winBL, Vector3.new(-6.5, 0, -4)); move(winBR, Vector3.new(-7.5, 0, -4))
move(winL1, Vector3.new(-6, 0, -2)); move(winL2, Vector3.new(-6, 0, 8))
move(winR1, Vector3.new(4, 0, 0)); move(winR2, Vector3.new(4, 0, 0))
move(S.FrontDoor, Vector3.new(-9, 0, 6))
move(S.BackDoor, Vector3.new(-7.5, 0, -4))
move(S.Downspout, Vector3.new(4, 0, 0)); move(S.MeterBox, Vector3.new(4, 0, 0))

-- ---------------------------------------------------------------- shell: delete old walls, rebuild
for _, c in ipairs(S:GetChildren()) do if c.Name == "Wall" then c:Destroy() end end
S.Foundation.Size = Vector3.new(54, 3, 46); S.Foundation.CFrame = CFrame.new(-13, 1.5, -17)
S.HouseFloorRear.Size = Vector3.new(25.5, 3, 19.5); S.HouseFloorRear.CFrame = CFrame.new(26.75, 1.5, -30.25)
S.WoodFloor.Size = Vector3.new(52.5, 0.1, 44.5); S.WoodFloor.CFrame = CFrame.new(-12.75, 3.0, -17.25)

local tileT = S.WoodFloor:Clone(); tileT.Material = Enum.Material.SmoothPlastic
local kt = part(tileT, S, "KitchenTile", Vector3.new(25.25, 0.1, 15.75), CFrame.new(0.875, 3.02, -2.875))
kt.Color = Color3.fromRGB(236, 228, 210)
local bt = part(tileT, S, "BathTile", Vector3.new(5.5, 0.1, 11.5), CFrame.new(-17, 3.02, -22))
bt.Color = Color3.fromRGB(190, 222, 232)
local lt = part(tileT, S, "LaundryFloor", Vector3.new(24.5, 0.1, 18.5), CFrame.new(26.75, 3.02, -30.25))
lt.Color = Color3.fromRGB(205, 205, 200)

-- exterior (brick, 1 thick)
wall(brickT, S, "x", 5.5, -40, 14, 3, 15, 1, { win(-33, 8), door(-20, 5), win(1, 8) })            -- front
wall(brickT, S, "x", -39.5, -40, 40, 3, 15, 1, { win(-30, 9), door(-15, 5), win(2, 7), win(21, 7) }) -- back
wall(brickT, S, "z", -39.5, -39, 5, 3, 15, 1, { win(-28, 6), win(-2, 6) })                         -- left
wall(brickT, S, "z", 39.5, -39, 6, 1, 15, 1, { { c = -31, w = 4, y1 = 6, y2 = 12 }, { c = -25, w = 4, y1 = 6, y2 = 12 } }) -- right
wall(brickT, S, "x", 5.5, 14, 39, 1, 15, 1, { { c = 27, w = 21, y1 = 1, y2 = 12 } })               -- garage front
-- house | garage / annex wall (kitchen->garage door, bedroom->laundry door)
wall(innerT, S, "z", 14, -39, 5, 1, 15, 1, { { c = -7, w = 4, y1 = 3, y2 = 11.5 }, { c = -30, w = 4, y1 = 3, y2 = 11.5 } })
wall(innerT, S, "x", -20.5, 14.5, 39, 1, 15, 1)                                                   -- annex | garage
wall(innerT, S, "z", 30, -39, -21, 3, 15, 0.5, { door(-27, 4) })                                  -- laundry | storage
-- interior partitions (0.5 thick)
wall(innerT, S, "x", -11, -39, 13.5, 3, 15, 0.5, { { c = -24, w = 6, y1 = 3, y2 = 12 }, { c = 4, w = 6, y1 = 3, y2 = 12 } })
wall(innerT, S, "x", -16, -39, 13.5, 3, 15, 0.5, { door(-27), { c = -12, w = 4, y1 = 3, y2 = 12 }, door(2) })
wall(innerT, S, "z", -12, -10.75, 5, 3, 15, 0.5, { { c = -3, w = 8, y1 = 3, y2 = 12 } })
wall(innerT, S, "z", -20, -39, -16.25, 3, 15, 0.5)
wall(innerT, S, "z", -10, -39, -16.25, 3, 15, 0.5)
wall(innerT, S, "x", -28, -19.75, -14, 3, 15, 0.5)
wall(innerT, S, "z", -14, -27.75, -16.25, 3, 15, 0.5, { { c = -22, w = 3.5, y1 = 3, y2 = 11.5 } })

-- ---------------------------------------------------------------- porch + garage move
P:PivotTo(P:GetPivot() + Vector3.new(-9, 0, 6))
G:PivotTo(G:GetPivot() + Vector3.new(4, 0, 0))
-- kitchen door hole through the garage's inner left panel (now at x 15.1)
local lw = G.LeftWall
local lwTop, lwBot = lw.Position.Y + lw.Size.Y / 2, lw.Position.Y - lw.Size.Y / 2
local z1, z2 = lw.Position.Z - lw.Size.Z / 2, lw.Position.Z + lw.Size.Z / 2
local lwT = lw:Clone(); lw:Destroy()
part(lwT, G, "LeftWall", Vector3.new(lwT.Size.X, lwTop - lwBot, -9 - z1), CFrame.new(lwT.Position.X, (lwTop + lwBot) / 2, (z1 - 9) / 2))
part(lwT, G, "LeftWall", Vector3.new(lwT.Size.X, lwTop - lwBot, z2 + 5), CFrame.new(lwT.Position.X, (lwTop + lwBot) / 2, (z2 - 5) / 2))
part(lwT, G, "LeftWall", Vector3.new(lwT.Size.X, lwTop - 11.5, 4), CFrame.new(lwT.Position.X, (lwTop + 11.5) / 2, -7))
local stepT = G.Floor:Clone()
part(stepT, G, "KitchenStep", Vector3.new(2.4, 1.8, 4.4), CFrame.new(16.25, 2.1, -7))

-- ---------------------------------------------------------------- roof
local keep = {}
for _, c in ipairs(R:GetChildren()) do
	local p = posOf(c)
	local isCross = (c.Name == "Vent") or (c.Name == "RidgeCap" and near(p.X, 23))
		or (c.Name == "Roof" and (near(p.X, 15.3) or near(p.X, 30.7) or near(p.X, 15.1) or near(p.X, 30.9)) and p.Z > -6)
		or (c.Name == "Gable" and near(p.Z, 5.5)) or (c.Name == "Fascia" and near(p.X, 37.8))
	if c == chim or c == chimCap or c == flue then
		-- reused below
	elseif isCross then table.insert(keep, c) else c:Destroy() end
end
for _, c in ipairs(keep) do move(c, Vector3.new(4, 0, 0)) end

local RY, EY, X1, X2 = 30, 13.8, -42, 41.5
local function slab(name, tpl, xa, xb, zEave, zTop, yEave, yTop, thick)
	local dz, dy = zTop - zEave, yTop - yEave
	local L = math.sqrt(dz * dz + dy * dy)
	local ang = math.atan2(dy, math.abs(dz)) * (dz < 0 and 1 or -1)
	local cf = CFrame.new((xa + xb) / 2, (yEave + yTop) / 2, (zEave + zTop) / 2) * CFrame.Angles(ang, 0, 0)
	return part(tpl, R, name, Vector3.new(xb - xa, thick, L), cf + cf.UpVector * (thick / 2))
end
-- front slope: full depth left of the garage, short behind the garage cross gable
slab("Roof", roofT, X1, 14.5, 8, -17, EY, RY, 0.9)
local yCut = RY - (17 - 2) * (RY - EY) / 25 -- main slope height at z -2
slab("Roof", roofT, 14.5, X2, -2, -17, yCut, RY, 0.9)
slab("Roof", roofT, X1, X2, -42, -17, EY, RY, 0.9)
-- rake boards on the gable ends
for _, x in ipairs({ X1 - 0.05, X2 + 0.05 }) do
	slab("Roof", rakeT, x - 0.35, x + 0.35, -42.2, -17, EY - 0.3, RY - 0.3, 1.3)
end
slab("Roof", rakeT, X1 - 0.4, X1 + 0.3, 8.2, -17, EY - 0.3, RY - 0.3, 1.3)
slab("Roof", rakeT, X2 - 0.3, X2 + 0.4, -2, -17, yCut - 0.3, RY - 0.3, 1.3)
part(fasciaT, R, "Fascia", Vector3.new(14.5 - X1, 1.2, 0.9), CFrame.new((X1 + 14.5) / 2, 13.4, 8.0))
part(fasciaT, R, "Fascia", Vector3.new(X2 - X1, 1.2, 0.9), CFrame.new((X1 + X2) / 2, 13.4, -42.0))
part(ridgeT, R, "RidgeCap", Vector3.new(X2 - X1, 0.9, 1.0), CFrame.new((X1 + X2) / 2, RY + 0.6, -17))
-- gable walls (wedges; same orientation as the old ones)
local function gable(x, zc, d, y1, h, rot)
	part(gableT, R, "Gable", Vector3.new(1, h, d), CFrame.new(x, y1 + h / 2, zc) * rot)
end
gable(-39.5, -5.5, 23, 15, 15, rotFront); gable(-39.5, -28.5, 23, 15, 15, rotBack)
gable(39.5, -28.5, 23, 15, 15, rotBack)
gable(39.5, -9.5, 15, yCut, RY - yCut, rotFront)
part(brickT, R, "GableBase", Vector3.new(1, yCut - 15, 15), CFrame.new(39.5, (15 + yCut) / 2, -9.5))
-- infill wall under the short slab edge, behind the garage cross gable
part(brickT, R, "GableBase", Vector3.new(25, yCut - 15, 1), CFrame.new(27, (15 + yCut) / 2, -2.4))
-- chimney over Mom's room
chim.Size = Vector3.new(3.5, 15, 3.5); chim.CFrame = CFrame.new(-30, 26.5, -27)
chimCap.CFrame = CFrame.new(-30, 34.4, -27)
flue.CFrame = CFrame.new(-30, 35.3, -27)

-- ---------------------------------------------------------------- yard
local dw = Y.Driveway; dw.Size = Vector3.new(14, dw.Size.Y, dw.Size.Z); dw.CFrame = CFrame.new(27, dw.Position.Y, dw.Position.Z)
for _, c in ipairs(Y:GetChildren()) do
	if c.Name == "Path" then
		if near(c.Position.Z, 14.6) then c:Destroy() else c.CFrame = c.CFrame + Vector3.new(-9, 0, 0) end
	end
end
-- side gate fences: keep only the stretch between the new walls and the side fences
for _, c in ipairs(Y:GetChildren()) do
	if c:IsA("BasePart") and c.Name == "Plank" and near(c.Position.Z, -4, 0.4) and c.Position.X > -39.9 and c.Position.X < 41 then c:Destroy() end
end
for _, c in ipairs(Y:GetChildren()) do
	if c.Name == "FenceRail" and near(c.Position.Z, -3.7, 0.3) then
		local rot = c.CFrame - c.Position
		if c.Position.X < 0 then c.Size = Vector3.new(c.Size.X, c.Size.Y, 4.2); c.CFrame = CFrame.new(-41.9, c.Position.Y, -3.7) * rot
		else c.Size = Vector3.new(c.Size.X, c.Size.Y, 4.6); c.CFrame = CFrame.new(41.9, c.Position.Y, -3.7) * rot end
	end
end
local function moveTo(name, x, z, nx, nz)
	local m = find(Y, name, x, z); if m then local p = posOf(m); move(m, Vector3.new(nx - p.X, 0, nz - p.Z)) end
end
moveTo("TrashCan", -39.5, -0.5, -42, 1.5)
moveTo("Bush", -31, 5, -35.5, 9.3)
moveTo("Bush", -25, 5.6, 4, 9.6)
moveTo("Bush", 5.5, 11.5, 10.2, 10)
moveTo("Bush", -25, 10, -27.5, 18)
moveTo("Bush", 0, 11, -36.5, 17.5)
moveTo("FlowerBush", -38, 12, -40, 12.6)
moveTo("Bush", -30, -39.8, -30, -44)
moveTo("FlowerBush", -16, -39.6, -23, -43.5)
moveTo("Bush", -40, -30, -38, -47)
moveTo("ACUnit", 24, -40.6, 24, -44.5)
moveTo("GrassTuft", -20, 20, -13.5, 21)
moveTo("PatioSet", -8, -48.6, -15, -51.6)
for _, c in ipairs(Y:GetChildren()) do
	if c.Name == "Patio" then c.CFrame = c.CFrame + Vector3.new(-7, 0, -3) end
end
local bs1 = find(Y, "BackStep", -7.5, -38); local bs2 = find(Y, "BackStep", -7.5, -40.8)
if bs1 then bs1.CFrame = CFrame.new(-15, bs1.Position.Y, -42.05) end
if bs2 then bs2.CFrame = CFrame.new(-15, bs2.Position.Y, -44.8) end
local bl = find(Y, "BackLight", -3, -36.7); if bl then bl.CFrame = CFrame.new(-10.5, bl.Position.Y, -40.7) end
move(T.Mailbox, Vector3.new(-3, 0, 0))
T.SellerStep.CFrame = T.SellerStep.CFrame + Vector3.new(4, 0, 0)
T.SellerSpot.CFrame = T.SellerSpot.CFrame + Vector3.new(4, 0, 0)
T.SpawnSpot.CFrame = CFrame.new(24, T.SpawnSpot.Position.Y, T.SpawnSpot.Position.Z) * (T.SpawnSpot.CFrame - T.SpawnSpot.Position)

for _, t in ipairs({ brickT, innerT, roofT, rakeT, fasciaT, gableT, ridgeT, tileT, lwT, stepT }) do t:Destroy() end
T:SetAttribute("HouseVersion", 2)
local n = 0; for _, d in ipairs(T:GetDescendants()) do if d:IsA("BasePart") then n += 1 end end
return "v2 built, parts=" .. n
