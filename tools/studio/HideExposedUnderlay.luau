-- HideExposedUnderlay (owner feedback #3, item 6, 2026-12-07): "black parts that hang over the meshes".
-- Cause: StaticGeometry.MapHolePatch "Underlay" sheets (PatchMapHoles.luau, feedback #2 A3) are dark opaque parts
-- 0.35 under the street-level ground, merged into long 4-stud strips that run from coast to coast. Along the coast
-- the grass sheet overhangs the cliff, so the strip ends under that lip stick out past the rock face: seen from the
-- sea or the cliff walk they read as a black stepped ledge (screens 59_*). A few short sheets are also uncovered
-- from above.
-- Fix (collision unchanged, so the fall-through fix stays):
--   * every sheet is split along its long axis into runs: SAFE where the whole sheet width is on land and at least
--     MARGIN studs inside the plateau edge (Config/Island.outlines = walkable_edge), EDGE elsewhere.
--   * SAFE runs stay dark (street seams still show ground colour). EDGE runs become invisible colliders
--     (Transparency 1, CastShadow off).
--   * sheets whose top can be seen (no visible ground above some point) become invisible as a whole.
-- The original sheets are parked in ServerStorage.PendingAssets.MapHolePatch_split_<time> (never deleted); new
-- pieces carry attribute UnderlaySplit = "safe" | "edge" | "top". MODE = "report" only counts.
-- Run in the Edit datamodel of Crumbton.
local MODE = "apply" -- "apply" | "report"
local MARGIN = 3 -- studs inside the plateau edge that a visible sheet must keep
local STEP = 1 -- sampling step along a sheet, studs
local MIN_PIECE = 1 -- shorter runs merge into their neighbour's kind

local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")
local Island = require(RS.Shared.Config.Island)

local patch = workspace:FindFirstChild("StaticGeometry") and workspace.StaticGeometry:FindFirstChild("MapHolePatch")
assert(patch, "no StaticGeometry.MapHolePatch")
local sheets = {}
for _, p in patch:GetChildren() do
	if p:IsA("BasePart") and p:GetAttribute("UnderlaySplit") == nil then
		table.insert(sheets, p)
	end
end

local function edgeDist(x: number, z: number): number
	local best = math.huge
	for _, poly in Island.outlines do
		local n = #poly
		for i = 1, n do
			local a, b = poly[i], poly[i % n + 1]
			local dx, dz = b[1] - a[1], b[2] - a[2]
			local l2 = dx * dx + dz * dz
			local t = if l2 > 0 then math.clamp(((x - a[1]) * dx + (z - a[2]) * dz) / l2, 0, 1) else 0
			best = math.min(best, math.sqrt((x - a[1] - dx * t) ^ 2 + (z - a[2] - dz * t) ^ 2))
		end
	end
	return best
end

local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
local function groundY(x: number, z: number): number?
	local skip: { Instance } = { patch }
	for _ = 1, 12 do
		params.FilterDescendantsInstances = skip
		local r = workspace:Raycast(Vector3.new(x, 200, z), Vector3.new(0, -260, 0), params)
		if not r then
			return nil
		end
		if r.Instance:IsA("Terrain") or r.Instance.Transparency < 0.9 then
			return r.Position.Y
		end
		table.insert(skip, r.Instance)
	end
	return nil
end

local park: Folder? = nil
local function parkSheet(p: BasePart)
	if not park then
		local pending = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
		pending.Name = "PendingAssets"
		pending.Parent = SS
		park = Instance.new("Folder")
		park.Name = "MapHolePatch_split_" .. os.time()
		park.Parent = pending
	end
	p.Parent = park
end

local function piece(src: BasePart, alongZ: boolean, a: number, b: number, kind: string)
	local q = src:Clone()
	local len = b - a
	local mid = (a + b) / 2
	if alongZ then
		q.Size = Vector3.new(src.Size.X, src.Size.Y, len)
		q.Position = Vector3.new(src.Position.X, src.Position.Y, mid)
	else
		q.Size = Vector3.new(len, src.Size.Y, src.Size.Z)
		q.Position = Vector3.new(mid, src.Position.Y, src.Position.Z)
	end
	q:SetAttribute("UnderlaySplit", kind)
	if kind ~= "safe" then
		q.Transparency = 1
		q.CastShadow = false
	end
	q.Parent = patch
end

local stats = { sheets = #sheets, safeArea = 0, edgeArea = 0, topSheets = 0, pieces = 0 }
for i, p in sheets do
	local top = p.Position.Y + p.Size.Y / 2
	local alongZ = p.Size.Z >= p.Size.X
	local len = if alongZ then p.Size.Z else p.Size.X
	local half = (if alongZ then p.Size.X else p.Size.Z) / 2
	local c0 = (if alongZ then p.Position.Z else p.Position.X) - len / 2
	-- top check: any sample with no visible ground over the sheet
	local seenTop = false
	for s = STEP / 2, len, STEP * 2 do
		for _, off in { -half * 0.8, 0, half * 0.8 } do
			local x = if alongZ then p.Position.X + off else c0 + s
			local z = if alongZ then c0 + s else p.Position.Z + off
			local g = groundY(x, z)
			if g == nil or g < top - 0.02 then
				seenTop = true
				break
			end
		end
		if seenTop then
			break
		end
	end
	if seenTop then
		stats.topSheets += 1
		stats.edgeArea += p.Size.X * p.Size.Z
		if MODE == "apply" then
			piece(p, alongZ, c0, c0 + len, "top")
			parkSheet(p)
			stats.pieces += 1
		end
	else
		-- runs of safe / edge along the long axis
		local runs: { { kind: string, a: number, b: number } } = {}
		local s = 0
		while s < len do
			local e = math.min(s + STEP, len)
			local m = c0 + (s + e) / 2
			local safe = true
			for _, off in { -half, 0, half } do
				local x = if alongZ then p.Position.X + off else m
				local z = if alongZ then m else p.Position.Z + off
				if not Island.isLand(x, z) or edgeDist(x, z) < MARGIN then
					safe = false
					break
				end
			end
			local kind = if safe then "safe" else "edge"
			local last = runs[#runs]
			if last and last.kind == kind then
				last.b = c0 + e
			else
				table.insert(runs, { kind = kind, a = c0 + s, b = c0 + e })
			end
			s = e
		end
		-- fold tiny runs into the previous one
		local merged = {}
		for _, r in runs do
			local last = merged[#merged]
			if last and (r.b - r.a < MIN_PIECE or last.kind == r.kind) then
				last.b = r.b
			else
				table.insert(merged, r)
			end
		end
		for _, r in merged do
			if r.kind == "safe" then
				stats.safeArea += (r.b - r.a) * half * 2
			else
				stats.edgeArea += (r.b - r.a) * half * 2
			end
		end
		if #merged > 1 or merged[1].kind ~= "safe" then
			if MODE == "apply" then
				for _, r in merged do
					piece(p, alongZ, r.a, r.b, r.kind)
					stats.pieces += 1
				end
				parkSheet(p)
			else
				stats.pieces += #merged
			end
		end
	end
	if i % 25 == 0 then
		task.wait()
	end
end
return ("%s: %d sheets, %d sheets seen from above (hidden), %d new pieces, dark area kept %d, hidden area %d studs^2")
	:format(MODE, stats.sheets, stats.topSheets, stats.pieces, stats.safeArea, stats.edgeArea)
