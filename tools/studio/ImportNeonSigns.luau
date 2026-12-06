--!nocheck
--[[
ImportNeonSigns.luau  (world-builder, 2026-12-06)  CRUMBTON place only, Edit mode. Island import step 11.

Places the 6 Blender neon title signs (Assets/blender/out/neon_signs, merged kit neon_signs_kit 98344177338458 in
ServerStorage._IncomingIsland.neon_signs_kit; atlas ids in asset_ids.json "neon_signs") on the hero buildings and the
3 downtown heist shops. Data: tools/studio/NeonData.luau (gen_neon_data.js). Per VFX_NOTES.md:
  <building>/NeonSign (Model, tag NeonSign, attrs ZoneId, NeonA, NeonB, NeonBulbs): Cabinet/Hardware/letter solids =
  ns_atlas PBR SurfaceAppearance; tubes / bulbs / letter tubes = Material Neon, colour A / B / bulbs; one light per sign
  (SurfaceLight on the cabinet front, Shadows off); icon sparkle Attachment "Sparkle" + ParticleEmitter (Rate set by
  the client NeonSignController). Sign CFrame = buildingPivot * CFrame.lookAt(pos, pos + look) (building-local mount),
  nudged out along the plate normal until it clears the facade trim. The old flat plate (SurfaceGui text) is parked.
Re-runnable. M.run(NeonData) -> log.
]]
local M = {}
local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")
local V3, CF = Vector3.new, CFrame.new
local ROT = CFrame.Angles(0, math.pi, 0)
local ATLAS = { C = 74772523097204, N = 132210874697762, R = 136859109023115, M = 126595393524463 }
local SPARK = "rbxassetid://125088938802363" -- vfx_spark_crackle (asset_ids.json vfx_images)

local function hex(h)
	h = h:gsub("#", "")
	return Color3.fromRGB(tonumber(h:sub(1, 2), 16), tonumber(h:sub(3, 4), 16), tonumber(h:sub(5, 6), 16))
end
local function building(key)
	local SG = WS.StaticGeometry
	if key == "bakery" then return SG:FindFirstChild("bld_butterbun_bakery") end
	if key == "candy" then return SG:FindFirstChild("bld_sugarplum_candy_co") end
	if key == "trucks" then return SG:FindFirstChild("bld_food_truck_alley") end
	local h = SG:FindFirstChild("Heists") and SG.Heists:FindFirstChild(key)
	return h and h:FindFirstChild("Exterior")
end
local function park(inst)
	local f = SS:FindFirstChild("PendingAssets")
	f = f:FindFirstChild("IslandV1") or f
	local p = f:FindFirstChild("OldSignPlates") or Instance.new("Folder")
	p.Name = "OldSignPlates"; p.Parent = f
	inst.Parent = p
end

function M.run(N)
	local log = {}
	local kit = SS._IncomingIsland:FindFirstChild("neon_signs_kit")
	assert(kit, "insert neon_signs_kit 98344177338458 into ServerStorage._IncomingIsland")
	local byName = {}
	for _, p in kit:GetDescendants() do if p:IsA("MeshPart") then byName[p.Name] = p end end
	local sa = Instance.new("SurfaceAppearance")
	sa.ColorMap, sa.NormalMap = "rbxassetid://" .. ATLAS.C, "rbxassetid://" .. ATLAS.N
	sa.RoughnessMap, sa.MetalnessMap = "rbxassetid://" .. ATLAS.R, "rbxassetid://" .. ATLAS.M
	local function prep(p, neon, col)
		for _, c in p:GetChildren() do c:Destroy() end
		p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery = true, false, false, false
		p.CollisionFidelity = Enum.CollisionFidelity.Box
		pcall(function() p.RenderFidelity = Enum.RenderFidelity.Automatic end)
		if neon then
			p.Material, p.Color, p.CastShadow = Enum.Material.Neon, col, false
		else
			sa:Clone().Parent = p
			p.CastShadow = p.Name:match("_Cabinet$") ~= nil
		end
	end
	local rp = RaycastParams.new()
	rp.FilterType = Enum.RaycastFilterType.Include
	for key, s in N do
		local b = building(key)
		if not b then table.insert(log, key .. ": building missing"); continue end
		local old = b:FindFirstChild("NeonSign"); if old then old:Destroy() end
		local piv = b:GetPivot()
		local pos, look = V3(s.pos[1], s.pos[2], s.pos[3]), V3(s.look[1], s.look[2], s.look[3])
		local n = -look
		-- nudge out along the normal until the cabinet clears the facade (raycast the building's MeshParts)
		local meshes = {}
		for _, d in b:GetDescendants() do if d:IsA("MeshPart") then table.insert(meshes, d) end end
		rp.FilterDescendantsInstances = meshes
		local saved = {}
		for _, m in meshes do saved[m] = m.CanQuery; m.CanQuery = true end
		local push = 0
		local w, h = s.plate.size[1], s.plate.size[2] + 0.8
		for _, o in { { -0.45, 0 }, { 0.45, 0 }, { 0, 0.5 }, { 0, -0.5 }, { -0.45, 0.5 }, { 0.45, 0.5 } } do
			local right = n:Cross(V3(0, 1, 0)).Unit
			local sample = piv:PointToWorldSpace(pos + right * (o[1] * w) + V3(0, o[2] * h, 0) + n * 3)
			local hit = WS:Raycast(sample, piv:VectorToWorldSpace(-n) * 3.6, rp)
			if hit then push = math.max(push, 3.6 - (hit.Position - sample).Magnitude) end
		end
		for m, q in saved do m.CanQuery = q end
		pos += n * math.clamp(push - 0.35 + 0.15, 0, 2.5)
		local signCF = piv * CFrame.lookAt(pos, pos + look)
		local model = Instance.new("Model"); model.Name = "NeonSign"
		CS:AddTag(model, "NeonSign")
		local A, B, BL = hex(s.neon.A), hex(s.neon.B), hex(s.neon.bulbs or s.neon.A)
		model:SetAttribute("ZoneId", s.zone); model:SetAttribute("NeonA", A); model:SetAttribute("NeonB", B); model:SetAttribute("NeonBulbs", BL)
		local cabinet
		for _, e in s.parts do
			local src = byName[e[1]]
			if src then
				local p = src:Clone()
				p.CFrame = signCF * (ROT * src.CFrame)
				local role = e[2]
				local neon = role:match("^Tube") or role:match("^Bulbs")
				prep(p, neon, role:match("^TubeB") and B or role:match("^Bulbs") and BL or A)
				p:SetAttribute("Role", role)
				p.Parent = model
				if role == "Cabinet" then cabinet = p end
			end
		end
		for _, l in s.letters do
			local solid, tube = byName[l[1]], byName[l[2]]
			local cf = signCF * CF(l[5], l[6], l[7]) * ROT
			local size = V3(l[8], l[9], l[10])
			if solid then local p = solid:Clone(); prep(p, false); p.Size = size; p.CFrame = cf; p.Name = "Letter"; p.Parent = model end
			if tube then local p = tube:Clone(); prep(p, true, hex(l[3])); p.Size = size; p.CFrame = cf; p.Name = "LetterTube"; p:SetAttribute("Role", "Tube" .. l[4]); p.Parent = model end
		end
		if cabinet then
			local L = Instance.new("SurfaceLight")
			L.Face, L.Range, L.Brightness, L.Angle, L.Color, L.Shadows = Enum.NormalId.Front, 14, 1.2, 120, A, false
			L.Parent = cabinet
		end
		local sp = s.icon and s.icon.sparkle
		if sp and cabinet then
			local a = Instance.new("Attachment"); a.Name = "Sparkle"
			a.Parent = cabinet
			a.WorldCFrame = signCF * CF(sp[1], sp[2], sp[3])
			local pe = Instance.new("ParticleEmitter")
			pe.Texture, pe.Rate, pe.Lifetime, pe.Speed = SPARK, 0, NumberRange.new(0.6, 0.9), NumberRange.new(0.5)
			pe.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(1, 0) })
			pe.SpreadAngle, pe.LightEmission, pe.Color, pe.ZOffset = Vector2.new(180, 180), 1, ColorSequence.new(B), 0.5
			pe.Parent = a
		end
		model.WorldPivot = signCF
		model.Parent = b
		-- park the flat plate this sign replaces
		local plateW = piv:PointToWorldSpace(V3(s.plate.centre[1], s.plate.centre[2], s.plate.centre[3]))
		local parked = 0
		for _, d in b:GetDescendants() do
			if d:IsA("BasePart") and (d.Name == "SignPlate" or d:FindFirstChildOfClass("SurfaceGui")) and (d.Position - plateW).Magnitude < 4 then
				park(d); parked += 1
			end
		end
		table.insert(log, ("%s: %d parts, push %.2f, plates parked %d"):format(key, #model:GetChildren(), push, parked))
	end
	return table.concat(log, "\n")
end
return M
