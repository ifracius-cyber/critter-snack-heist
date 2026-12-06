--!nocheck
-- QAFixPlacement.luau: re-runnable placement fixer driven by QAScanPlacement.luau (Studio, Edit datamodel).
--
-- Run QAScanPlacement.luau first in the same Studio session (it stores itself in _G.QA), then paste this file.
-- It scans, fixes what is a PLACEMENT problem, and returns a JSON log of every change. Re-running is safe: a fixed
-- asset no longer shows up in the scan, so nothing is applied twice.
--
-- What it changes (everything else is report-only):
--   floating        snap the asset down onto the surface below (dy from the scan), natural rocks excluded
--   sunk            raise furniture/props so they sit 5 % into the ground (plants left)
--   building_gap    snap down only when the gap runs round the whole footprint (>= 12/16 samples)
--   seam            den border / boardwalk / pier / lobby / pen runs: slide the piece along its run onto the
--                   neighbour (only when its other end is free or overlapping, so no new gap opens)
--   orient          rotate seats to face their table/counter, signs/benches/counters away from walls, lamps and
--                   trail lanterns to overhang the road/trail, boats parallel to their pier; rotation about the
--                   asset's footprint centre. Den gates / WorkSpots are marker-bound: report only.
--   intersect       nudge props out of the building/prop they clip (0.5-stud steps, <= 6 studs, away from it);
--                   gameplay markers buried in geometry: minimal nudge (up to 4 studs) to the nearest free spot,
--                   listed in the log with before/after positions
--   leftover        duplicate stacked copies -> ServerStorage.PendingAssets.QA_Duplicates (never deleted)
-- Never touched: DenPlot / BuildVolume / zone / plot markers (except a buried marker nudge), Lighting, scale,
-- visible-part (Blender-only) leftovers, mesh-level issues. Every moved asset gets attribute QA_OrigPivot (the
-- CFrame it had before, as a string) the first time it is moved, so a move can be reverted.
--
-- Options (set before running): _G.QAFIX = { dry = true } logs without changing anything;
-- _G.QAFIX.only = { floating = true, orient = true, ... } limits the categories.

local QA = _G.QA
assert(QA, "load tools/studio/QAScanPlacement.luau first (it sets _G.QA)")
local H = QA._h
local HttpService = game:GetService("HttpService")
local CS = game:GetService("CollectionService")
local opt = _G.QAFIX or {}
local DRY = opt.dry == true
local ONLY = opt.only

local log = {}
local function note(cat, path, action, extra)
	local e = { cat = cat, path = path, action = action }
	if extra then for k, v in extra do e[k] = v end end
	table.insert(log, e)
end

local function want(cat) return (not ONLY) or ONLY[cat] end

local function getPivot(u)
	if u.inst:IsA("Model") then return u.inst:GetPivot() end
	return u.inst.CFrame
end

local function remember(inst, cf)
	if inst:GetAttribute("QA_OrigPivot") == nil then
		inst:SetAttribute("QA_OrigPivot", tostring(cf))
	end
end

-- apply a world-space transform T (CFrame) to the unit: new = T * old, for the model or every loose part
local function applyWorld(u, T)
	if DRY then return end
	if u.inst:IsA("Model") then
		local p = u.inst:GetPivot()
		remember(u.inst, p)
		u.inst:PivotTo(T * p)
	else
		for _, part in u.parts do
			remember(part, part.CFrame)
			part.CFrame = T * part.CFrame
		end
	end
end

local function translate(u, d) applyWorld(u, CFrame.new(d)) end
local function rotateYaw(u, deg)
	-- about the asset pivot (bottom centre / post foot), so a lamp turns on its post instead of swinging round
	local c = getPivot(u).Position
	applyWorld(u, CFrame.new(c) * CFrame.Angles(0, math.rad(deg), 0) * CFrame.new(-c))
end

local function isMarkerBound(u)
	if not u then return true end
	local a = u.inst
	while a and a ~= workspace do
		if CS:HasTag(a, "BuildVolume") or CS:HasTag(a, "DoorPath") or CS:HasTag(a, "LoosePile") then return true end
		a = a.Parent
	end
	return false
end

local function ensureFolder(parent, name)
	local f = parent:FindFirstChild(name)
	if not f then
		f = Instance.new("Folder")
		f.Name = name
		f.Parent = parent
	end
	return f
end

local function resolve(path)
	local inst = workspace
	for seg in string.gmatch(path, "[^%.]+") do
		inst = inst and inst:FindFirstChild(seg)
	end
	return inst
end

------------------------------------------------------------------------------------------------ run
local ctx = QA.scan()
local before = table.clone(ctx.counts)
local done = {}

for _, f in ctx.findings do
	local u = f._u
	if u and done[u.inst] then continue end
	local cat = f.cat
	if not want(cat) then continue end

	if cat == "floating" and u and not u.natural and f.dy then
		translate(u, Vector3.new(0, f.dy, 0))
		done[u.inst] = true
		note(cat, f.path, ("snapped down %.2f"):format(-f.dy), { pos = f.pos })

	elseif cat == "sunk" and u and not u.plant and f.dy then
		local d = f.dy - 0.05 * u.box.size.Y
		if d > 0.05 then
			translate(u, Vector3.new(0, d, 0))
			done[u.inst] = true
			note(cat, f.path, ("raised %.2f"):format(d), { pos = f.pos })
		end

	elseif cat == "building_gap" and u and f.dy then
		translate(u, Vector3.new(0, f.dy, 0))
		done[u.inst] = true
		note(cat, f.path, ("snapped down %.2f"):format(-f.dy), { pos = f.pos })

	elseif cat == "seam" and u and f.dir and f.run ~= "cliff_rim" and f.run ~= "island_tiles" and not isMarkerBound(u) then
		local dir = Vector3.new(f.dir[1], f.dir[2], f.dir[3])
		-- other end must be free (no neighbour within the gap) or overlapping its neighbour
		local len = math.abs(dir:Dot(u.box.cf.RightVector)) > 0.5 and u.box.size.X or u.box.size.Z
		local otherEnd = u.box.cf.Position - dir * (len / 2)
		local nearOther = math.huge
		for _, v in H.near(ctx, otherEnd, 4) do
			if v ~= u and (v.base == u.base or H.any(v.base, { "pillar", "gate", "post" })) then
				nearOther = math.min(nearOther, H.distToOBB(v.box, otherEnd))
			end
		end
		if nearOther > 3 or nearOther < 0.01 then
			translate(u, dir * f.value)
			done[u.inst] = true
			note(cat, f.path, ("slid %.2f along its run onto %s"):format(f.value, tostring(f.neighbour)), { pos = f.pos })
		else
			note(cat, f.path, "left: both ends have neighbours (needs a longer piece / Blender)", { pos = f.pos })
		end

	elseif cat == "orient" and u and f.rot and not f.markerBound and not isMarkerBound(u) then
		rotateYaw(u, f.rot)
		done[u.inst] = true
		note(cat, f.path, ("rotated %.0f deg (%s)"):format(f.rot, f.issue), { pos = f.pos })

	elseif cat == "intersect" and u and f.away and not f.marker then
		local away = Vector3.new(f.away[1], 0, f.away[3])
		if away.Magnitude < 1e-3 then away = u.frame.LookVector * -1 end
		away = away.Unit
		local other = resolve(f.other or "")
		local moved = 0
		local ou = other and ctx.byInst[other]
		if ou then
			for step = 1, 12 do
				local probe = u.box.cf * CFrame.new(0, 0.3, 0)
				local ok = true
				local h = u.box.size * 0.35
				for _, sx in { -1, 1 } do for _, sz in { -1, 1 } do
					local p = (probe * CFrame.new(h.X * sx, 0, h.Z * sz)).Position + away * moved
					if ou.building then
						local col = ou.inst:FindFirstChild("Collision")
						if col then
							for _, cp in col:GetChildren() do
								if cp:IsA("BasePart") and not string.find(string.lower(cp.Name), "floor") then
									local l = cp.CFrame:PointToObjectSpace(p)
									local hh = cp.Size / 2
									if math.abs(l.X) < hh.X and math.abs(l.Y) < hh.Y and math.abs(l.Z) < hh.Z then ok = false end
								end
							end
						elseif H.insideOBB(ou.box, p, -0.2) then ok = false end
					elseif H.insideOBB(ou.box, p, -0.15) then ok = false end
				end end
				if ok then break end
				moved += 0.5
			end
		end
		if moved > 0 and moved <= 6 then
			translate(u, away * moved)
			done[u.inst] = true
			note(cat, f.path, ("nudged %.1f out of %s"):format(moved, tostring(f.other)), { pos = f.pos })
		else
			note(cat, f.path, "left: no clear spot within 6 studs (re-place by hand)", { pos = f.pos })
		end

	elseif cat == "intersect" and f.marker then
		local m = resolve(f.path)
		if m and m:IsA("BasePart") then
			local p0 = m.Position
			local rp = RaycastParams.new()
			rp.FilterType = Enum.RaycastFilterType.Exclude
			rp.FilterDescendantsInstances = { m }
			local best
			for r = 1, 4 do
				for k = 0, 7 do
					local a = k * math.pi / 4
					local cand = p0 + Vector3.new(math.cos(a) * r, 0, math.sin(a) * r)
					local probe = cand + Vector3.new(0, -m.Size.Y / 2 + 1.6, 0)
					local hits = workspace:GetPartBoundsInRadius(probe, 0.6)
					local blocked = false
					for _, bp in hits do
						if bp ~= m and bp.CanCollide and bp.CanQuery and not bp:IsA("Terrain") then
							local rpi = RaycastParams.new()
							rpi.FilterType = Enum.RaycastFilterType.Include
							rpi.FilterDescendantsInstances = { bp }
							local n = 0
							for _, dir in { Vector3.xAxis, -Vector3.xAxis, Vector3.zAxis, -Vector3.zAxis, Vector3.yAxis } do
								local o = probe + dir * 80
								if workspace:Raycast(o, probe - o, rpi) then n += 1 else break end
							end
							if n == 5 then blocked = true; break end
						end
					end
					if not blocked then best = cand; break end
				end
				if best then break end
			end
			if best then
				if not DRY then
					remember(m, m.CFrame)
					m.CFrame = m.CFrame + (best - p0)
				end
				note(cat, f.path, ("marker nudged %.1f studs"):format((best - p0).Magnitude),
					{ from = { p0.X, p0.Y, p0.Z }, to = { best.X, best.Y, best.Z }, marker = true })
			else
				note(cat, f.path, "marker left: no free spot within 4 studs", { marker = true })
			end
		end

	elseif cat == "leftover" and f.duplicate and u and (function()
		-- two signposts on one spot with DIFFERENT text are a collision, not a duplicate: stack the second arm
		-- below the first (post sunk by one board height, 0.3 behind) so both labels read
		local keep = resolve(f.keep or "")
		local function texts(i)
			local t = {}
			for _, d in i:GetDescendants() do if d:IsA("TextLabel") then table.insert(t, d.Text) end end
			table.sort(t)
			return table.concat(t, "|")
		end
		return keep and texts(keep) ~= texts(u.inst) and texts(u.inst) ~= ""
	end)() then
		translate(u, Vector3.new(0, -1.7, 0) + u.frame.LookVector * 0.3)
		done[u.inst] = true
		note(cat, f.path, "sign collision (different text): stacked 1.7 below the other arm", { keep = f.keep })

	elseif cat == "leftover" and f.duplicate and u then
		if not DRY then
			local pa = ensureFolder(game:GetService("ServerStorage"), "PendingAssets")
			local dup = ensureFolder(pa, "QA_Duplicates")
			u.inst:SetAttribute("QA_ParkedFrom", u.inst.Parent:GetFullName())
			u.inst.Parent = dup
		end
		done[u.inst] = true
		note(cat, f.path, "parked duplicate in ServerStorage.PendingAssets.QA_Duplicates", { keep = f.keep })
	end
end

local after = QA.scan()
_G.QAFixLog = log
return HttpService:JSONEncode({ dry = DRY, fixes = #log, before = before, after = after.counts, log = log })
