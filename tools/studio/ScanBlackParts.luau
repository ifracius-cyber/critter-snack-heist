-- ScanBlackParts (owner feedback #3, 2026-12-07): "black parts / shapes hanging over the meshes". Read-only scan;
-- run in the Edit (or Server) datamodel of either place. Lists suspects by category with full name, position, size:
--   A  visible Part / Wedge / Union (not a MeshPart) that is not invisible collision: Transparency < 0.95 and not
--      Neon / glass / water. Owner rule: everything visible is a Blender model.
--   B  invisible but shadow-casting: Transparency >= 0.95 with CastShadow = true -> a dark shadow shape with
--      nothing visible above it.
--   C  MeshPart with no texture: TextureID empty, no SurfaceAppearance (or one with an empty ColorMap) and a dark
--      Color -> renders as a flat dark shape.
--   D  very dark visible surface: luminance < DARK and not Neon / glass, no colour map (failed texture / leftover).
--   E  backface risk: MeshPart with DoubleSided false whose name says it is a thin card / sheet / leaf / sign.
-- MAX_LIST examples per category; counts are complete.
local MAX_LIST = 25
local DARK = 0.09

local SKIP_TOP = { Camera = true, Terrain = true, RuntimePickups = true, RuntimeNpcs = true, RuntimeTownsfolk = true,
	AmbientBirds = true, ClientWeather = true, ClientDesert = true }
local Players = game:GetService("Players")

local function lum(c: Color3): number
	return 0.2126 * c.R + 0.7152 * c.G + 0.0722 * c.B
end

local cats = { A = {}, B = {}, C = {}, D = {}, E = {} }
local counts = { A = 0, B = 0, C = 0, D = 0, E = 0 }

local function add(cat: string, p: BasePart, why: string)
	counts[cat] += 1
	if #cats[cat] < MAX_LIST then
		local pos = p.Position
		table.insert(cats[cat], ("%s | %s | pos %.0f,%.0f,%.0f size %.1fx%.1fx%.1f | %s"):format(
			p:GetFullName(), p.ClassName, pos.X, pos.Y, pos.Z, p.Size.X, p.Size.Y, p.Size.Z, why))
	end
end

local function scan(p: BasePart)
	if p.Transparency >= 0.95 then
		if p.CastShadow then
			add("B", p, "invisible + CastShadow")
		end
		return
	end
	local glassy = p.Material == Enum.Material.Glass or p.Material == Enum.Material.ForceField or p.Transparency > 0.4
	local sa = p:FindFirstChildOfClass("SurfaceAppearance")
	local hasColorMap = sa ~= nil and sa.ColorMap ~= ""
	if not p:IsA("MeshPart") then
		local name = p.Name:lower()
		local allowed = p.Material == Enum.Material.Neon or glassy or name:find("water") ~= nil or name:find("ocean") ~= nil
		if not allowed then
			add("A", p, ("%s %s T%.2f"):format(p.Material.Name, p.BrickColor.Name, p.Transparency))
		end
	else
		local textured = ((p :: MeshPart).TextureID ~= "") or hasColorMap
		if not textured and lum(p.Color) < 0.25 then
			add("C", p, ("untextured, colour %d,%d,%d"):format(p.Color.R * 255, p.Color.G * 255, p.Color.B * 255))
		end
		if not (p :: MeshPart).DoubleSided then
			local n = p.Name:lower()
			for _, w in { "card", "sheet", "leaf", "leaves", "sign", "awning", "flag" } do
				if n:find(w) then
					add("E", p, "single-sided thin mesh")
					break
				end
			end
		end
	end
	if lum(p.Color) < DARK and p.Material ~= Enum.Material.Neon and not glassy and not hasColorMap then
		add("D", p, ("dark colour %d,%d,%d %s"):format(p.Color.R * 255, p.Color.G * 255, p.Color.B * 255, p.Material.Name))
	end
end

local n = 0
for _, top in workspace:GetChildren() do
	if SKIP_TOP[top.Name] or Players:GetPlayerFromCharacter(top) then
		continue
	end
	for _, d in top:GetDescendants() do
		if d:IsA("BasePart") and not (d.Parent and d.Parent:FindFirstChildOfClass("Humanoid")) then
			scan(d)
			n += 1
			if n % 3000 == 0 then
				task.wait()
			end
		end
	end
end

local out = { ("%d: %d parts scanned | A visible non-mesh %d | B invisible shadow %d | C untextured dark mesh %d | D very dark %d | E single-sided thin %d")
	:format(game.PlaceId, n, counts.A, counts.B, counts.C, counts.D, counts.E) }
for _, k in { "A", "B", "C", "D", "E" } do
	if #cats[k] > 0 then
		table.insert(out, "-- " .. k)
		for _, line in cats[k] do
			table.insert(out, line)
		end
	end
end
return table.concat(out, "\n")
