--!nocheck
--[[
ImportCrumbtonIsland_Heists.luau  (world-builder, 2026-12-06)  CRUMBTON place only, Edit mode.  Step 10 of the island import.

Fills the 3 reserved downtown lots with the Blender heist shops (Assets/blender/out/downtown_heists, kit
downtown_heists_kit_v2 124498308221104 -> ServerStorage.IslandKit templates via ImportCrumbtonIsland "kits") and tags
every marker exactly like zone_bakery (SPEC 8.1 / CONTRACTS 4.2):
  workspace.StaticGeometry.Heists.<shop>: Exterior (shell, Atomic, SLIM) + Interior (fit-out, Atomic) + sign plates + lights
  workspace.Interactables.HeistZones.zone_<shop> (Model, tag HeistZone, PrimaryPart ZoneVolume, attrs ZoneId/Tier/State/
      UnlockDenLevel/AlarmCount/NextStateAt/DisplayName) with Collision (walls tagged VisionBlocker), SnackSpawns, AlarmSlots
  workspace.Interactables.V2Markers.ZoneMarkers.zone_<shop>: KeySpawn, CrateSpawn, IngredientSpawn, GadgetSpawn, PantryDoor
      (Closet + Door, gp_pantry_door welded to the Door), NightLight (+SpotLight)
  HideSpot models (HideSpots folder), WorkSpot (Townsfolk.WorkSpots), CartSpot (SnackSwapCarts).
Data: tools/studio/HeistData.luau (gen_heist_data.js). Shop-local coordinates -> world: LOT[shop] * CFrame.new(offset).
Re-runnable: rebuilds everything named zone_<shop> / Heists.<shop>.
M.run(IslandModule, HeistData) -> log.
]]
local M = {}
local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local RS = game:GetService("ReplicatedStorage")
local WS = game:GetService("Workspace")
local V3, CF, RGB = Vector3.new, CFrame.new, Color3.fromRGB
local function yaw(d) return CFrame.Angles(0, math.rad(d), 0) end

local LOT = { -- crumbton_island_Layout.json heist_lots[].cframe (lot centre at ground, front = local +Z faces the street)
	donuts = CF(208, 0.5, -92) * yaw(-90),
	creamery = CF(372, 0.5, -178) * yaw(90),
	cereal = CF(578, 0.5, -88) * yaw(37),
}
local CONF = { -- director brief 2026-12-06 (Zones.luau mirrors this)
	donuts = { zone = "zone_donuts", name = "Sprinkle Ring Donuts", tier = 1, unlock = 1, odds = "C70,R25,E5,L0", alarms = 3, gadget = "C80,R20,E0,L0", crate = 1, role = "Baker", spot = "spot_donuts" },
	creamery = { zone = "zone_creamery", name = "Frosty Paws Creamery", tier = 2, unlock = 3, odds = "C52,R33,E13,L2", alarms = 4, gadget = "C55,R35,E10,L0", crate = 2, role = "Shopkeeper", spot = "spot_creamery" },
	cereal = { zone = "zone_cereal", name = "Crunchtime Cereal Depot", tier = 3, unlock = 5, odds = "C40,R35,E20,L5", alarms = 6, gadget = "C35,R40,E20,L5", crate = 3, role = "Cashier", spot = "spot_cereal" },
}
local SPOTS = { -- _Layout cart_spots (world)
	spot_donuts = CF(180, 0.5, -74.6) * yaw(-90), spot_creamery = CF(403, 0.5, -196) * yaw(90), spot_cereal = CF(623.16, 0.5, -71.94) * yaw(37),
}
local log = {}
local function say(s) table.insert(log, s); print("[Heists] " .. s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name)
	if not f then f = Instance.new("Folder"); f.Name = name; f.Parent = parent end
	return f
end
local function v(t) return V3(t[1], t[2], t[3]) end
local function marker(name, cf, size, parent, tag, attrs)
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = cf
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow, p.Transparency = true, false, false, false, false, 1
	if tag then CS:AddTag(p, tag) end
	for k, x in attrs or {} do p:SetAttribute(k, x) end
	p.Parent = parent
	return p
end
local function plate(parent, cf, w, h, text)
	local p = Instance.new("Part")
	p.Name = "SignPlate"
	p.Size, p.CFrame = V3(w, h, 0.05), cf
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow, p.Transparency = true, false, false, false, false, 1
	local g = Instance.new("SurfaceGui")
	g.Face = Enum.NormalId.Back
	pcall(function() g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud; g.PixelsPerStud = 40; g.LightInfluence = 0.6 end)
	local t = Instance.new("TextLabel")
	t.Size, t.BackgroundTransparency, t.TextScaled, t.Font, t.Text = UDim2.fromScale(1, 1), 1, true, Enum.Font.FredokaOne, text
	t.TextColor3, t.TextStrokeColor3, t.TextStrokeTransparency = RGB(255, 246, 226), RGB(60, 36, 20), 0
	t.Parent = g
	g.Parent = p
	p.Parent = parent
end

function M.run(I, H)
	log = {}
	local IA = WS.Interactables
	local ZM = IA.V2Markers.ZoneMarkers
	local city = IA.V2Markers.City
	local root = folder(WS.StaticGeometry, "Heists")
	local refPantry = ZM.zone_bakery:FindFirstChild("PantryDoor_pantry_bakery_1")
	local refNight = ZM.zone_bakery:FindFirstChild("NightLight_1")
	local refWork = city.Townsfolk.WorkSpots:FindFirstChildWhichIsA("BasePart")
	local refCart = city.SnackSwapCarts:FindFirstChild("CartSpot_spot_plaza")
	local refHide = IA.HideSpots:FindFirstChildWhichIsA("Model")
	for shop, sd in H.shops do
		local c = CONF[shop]
		local lot = LOT[shop]
		local function W(off, extraYaw) return lot * CF(off[1], off[2], off[3]) * yaw(extraYaw or 0) end
		-- clean previous run
		for _, x in { root:FindFirstChild(shop), IA.HeistZones:FindFirstChild(c.zone), ZM:FindFirstChild(c.zone) } do if x then x:Destroy() end end
		for _, f in { IA.HideSpots, city.Townsfolk.WorkSpots, city.SnackSwapCarts } do
			for _, x in f:GetChildren() do if x:GetAttribute("ZoneId") == c.zone or x.Name:match("_" .. c.zone .. "$") or x.Name == "CartSpot_" .. c.spot then x:Destroy() end end
		end
		-- visuals
		local bm = Instance.new("Model"); bm.Name = shop; bm.Parent = root
		local ext = I.place("dh_" .. shop .. "_shell", lot, bm, { name = "Exterior", atomic = true, slim = true })
		local int = I.place("dh_" .. shop .. "_fitout", lot, bm, { name = "Interior", atomic = true })
		if shop == "cereal" then I.place("dh_cereal_pallet_mover", W({ 0, 0, -4 }), int) end
		for _, inst in sd.Instances or {} do
			if inst.mesh and inst.position and inst.mesh ~= "gp_alarm_squeak_pad" then I.place(inst.mesh, W(inst.position, inst.yaw_deg), int) end
		end
		for _, sp in sd.SignPlates or {} do
			local n = v(sp.normal)
			local ctr = v(sp.centre) + n * 0.05
			local look = lot:VectorToWorldSpace(n)
			local pos = lot:PointToWorldSpace(ctr)
			plate(ext, CFrame.lookAt(pos, pos - look), sp.size[1], sp.size[2], sp.text)
		end
		for _, b in sd.AlarmBell or {} do I.place("gp_alarm_bell_box", W(b.position), int) end
		-- interior lights (<= 4 per shop, no shadows)
		local lp = Instance.new("Part"); lp.Name = "LightRig"; lp.Transparency, lp.Anchored, lp.CanCollide, lp.CanQuery, lp.CanTouch = 1, true, false, false, false
		lp.Size = V3(1, 1, 1); lp.CFrame = lot * CF(0, 11, 0); lp.Parent = int
		for _, o in { { -12, -10 }, { 12, -10 }, { -12, 10 }, { 12, 10 } } do
			local a = Instance.new("Attachment"); a.Position = V3(o[1], 0, o[2]); a.Parent = lp
			local l = Instance.new("PointLight"); l.Range, l.Brightness, l.Color, l.Shadows = 15, 0.8, RGB(255, 236, 200), false; l.Parent = a
		end
		-- zone model
		local z = Instance.new("Model"); z.Name = c.zone
		local _, ssize = ext:GetBoundingBox()
		local vol = Instance.new("Part"); vol.Name = "ZoneVolume"
		vol.Size = V3(ssize.X + 4, 40, ssize.Z + 4)
		vol.CFrame = lot * CF(0, 20 - 0.5, 0)
		vol.Anchored, vol.CanCollide, vol.CanQuery, vol.CanTouch, vol.CastShadow, vol.Transparency = true, false, false, false, false, 1
		vol.Parent = z
		z.PrimaryPart = vol
		for k, x in { ZoneId = c.zone, Tier = c.tier, State = "Open", UnlockDenLevel = c.unlock, AlarmCount = c.alarms, NextStateAt = 0, DisplayName = c.name } do z:SetAttribute(k, x) end
		CS:AddTag(z, "HeistZone")
		local col = folder(z, "Collision")
		for _, b in sd.boxes do
			local p = Instance.new("Part"); p.Name = b[1]
			p.Size = V3(b[2], b[3], b[4]); p.CFrame = lot * CF(b[5], b[6], b[7]) * yaw(b[8])
			p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow, p.Transparency = true, true, true, false, false, 1
			if b[1]:match("^Wall") or b[1]:match("^P%d") or b[1]:match("^O%d") or b[1]:match("Rack") or b[1]:match("^Part") then CS:AddTag(p, "VisionBlocker") end
			-- counters / cases: collision capped at 3.2 high so eye-level LOS (hold-up, worker sight) passes over them
			local nm = b[1]
			if b[3] <= 5 and b[3] > 3.2 and nm ~= "Floor" and nm ~= "Roof" and nm ~= "MezzDeck" and nm ~= "OfficeRoof" and not nm:match("L_%d+$") then
				local bottom = p.CFrame * CF(0, -b[3] / 2, 0)
				p.Size = V3(b[2], 3.2, b[4]); p.CFrame = bottom * CF(0, 1.6, 0)
			end
			p.Parent = col
		end
		for _, b in sd.wedges or {} do
			local w = Instance.new("WedgePart"); w.Name = b[1]
			w.Size = V3(b[2], b[3], b[4]); w.CFrame = lot * CF(b[5], b[6], b[7]) * yaw(180)
			w.Anchored, w.CanCollide, w.CanQuery, w.CanTouch, w.Transparency = true, true, true, false, 1
			w.Parent = col
		end
		local snacks = folder(z, "SnackSpawns")
		for i, s in sd.SnackSpawn do
			marker(("SnackSpawn_%02d"):format(i), W(s.position), V3(2, 0.2, 2), snacks, "SnackSpawn",
				{ ZoneId = c.zone, Odds = c.odds, AllowGolden = s.attributes and s.attributes.AllowGolden or false, InCloset = s.in_closet or false })
		end
		local alarms = folder(z, "AlarmSlots")
		for i, a in sd.AlarmSlot do
			local p = marker(("AlarmSlot_%02d"):format(i), W(a.position) * CF(0, 0.2, 0), V3(1.5, 0.4, 1.5), alarms, "AlarmSlot", { ZoneId = c.zone, Active = false })
			p.CanTouch = true
			I.place("gp_alarm_squeak_pad", W(a.position), int)
		end
		z.Parent = IA.HeistZones
		-- zone markers
		local zf = Instance.new("Folder"); zf.Name = c.zone; zf.Parent = ZM
		for i, k in sd.KeySpawn or {} do marker("KeySpawn_" .. i, W(k) * CF(0, 0.1, 0), V3(2, 0.2, 2), zf, "KeySpawn", { ZoneId = c.zone, KeyColor = sd.Closet and sd.Closet.key_colour or "Green" }) end
		for i, k in sd.CrateSpawn or {} do marker("CrateSpawn_" .. i, W(k) * CF(0, 0.1, 0), V3(2, 0.2, 2), zf, "CrateSpawn", { ZoneId = c.zone, CrateTier = c.crate }) end
		for i, k in sd.IngredientSpawn or {} do marker("IngredientSpawn_" .. i, W(k) * CF(0, 0.1, 0), V3(2, 0.2, 2), zf, "IngredientSpawn", { ZoneId = c.zone, Odds = c.odds:gsub(",L%d+", "") }) end
		local gk = (sd.CrateSpawn and sd.CrateSpawn[1]) or sd.WorkerSpot.position
		marker("GadgetSpawn_1", W(gk) * CF(2.5, 0.1, 0), V3(2, 0.2, 2), zf, "GadgetSpawn", { ZoneId = c.zone, RarityOdds = c.gadget })
		if refPantry and sd.KeyDoor then
			local kd = sd.KeyDoor
			local pd = refPantry:Clone()
			pd.Name = "PantryDoor_" .. kd.attributes.PantryId
			for _, x in pd:GetChildren() do if not x:IsA("BasePart") then x:Destroy() end end
			for k, x in kd.attributes do pd:SetAttribute(k, x) end
			pd:SetAttribute("OpenUntil", 0); pd:SetAttribute("IslandMoved", nil)
			local frame = W(kd.position, kd.yaw_deg)
			local door, closet = pd.Door, pd.Closet
			door.Size = V3(kd.opening_w_h[1], kd.opening_w_h[2], 0.4)
			door.CFrame = frame * CF(0, kd.opening_w_h[2] / 2, 0)
			local cl = sd.Closet
			closet.Size = v(cl.size)
			closet.CFrame = lot * CF(cl.centre[1], cl.centre[2] + cl.size[2] / 2, cl.centre[3])
			closet.CanCollide = false
			door.Transparency, closet.Transparency = 1, 1
			pd.Parent = zf
			local dm = I.place("gp_pantry_door_" .. tostring(kd.attributes.KeyColor):lower(), frame, int)
			if dm then I.weldVisualTo(dm, door) end
		end
		for i, n in sd.NightLight or {} do
			local p = refNight:Clone()
			p.Name = "NightLight_" .. i
			p.CFrame = CFrame.lookAt(lot:PointToWorldSpace(v(n.position)), lot:PointToWorldSpace(v(n.look_at)))
			p:SetAttribute("ZoneId", c.zone); p:SetAttribute("IslandMoved", nil); p.Transparency = 1
			p.Parent = zf
			I.place("gp_night_light_head", p.CFrame, int)
		end
		-- hide spots
		for i, h in sd.HideSpot or {} do
			local m = Instance.new("Model"); m.Name = ("HideSpot_%s_%s_%d"):format(h.HideType or "Counter", shop, i)
			local b = Instance.new("Part"); b.Name = "Body"; b.Size = v(h.size); b.CFrame = W(h.position) * CF(0, h.size[2] / 2, 0)
			b.Anchored, b.CanCollide, b.CanQuery, b.CanTouch, b.Transparency = true, false, true, true, 1
			b.Parent = m; m.PrimaryPart = b
			m:SetAttribute("HideType", h.HideType or "Counter"); m:SetAttribute("Occupied", false); m:SetAttribute("ZoneId", c.zone)
			if refHide then for k, x in refHide:GetAttributes() do if m:GetAttribute(k) == nil and k ~= "IslandMoved" and k ~= "Dressing" then m:SetAttribute(k, x) end end end
			CS:AddTag(m, "HideSpot")
			m.Parent = IA.HideSpots
		end
		-- worker station
		if refWork then
			local wsp = refWork:Clone()
			wsp.Name = ("WorkSpot_%s_%s"):format(shop, c.zone)
			local f = sd.WorkerSpot.faces
			local pos = lot:PointToWorldSpace(v(sd.WorkerSpot.position)) + V3(0, wsp.Size.Y / 2, 0)
			wsp.CFrame = CFrame.lookAt(pos, pos + lot:VectorToWorldSpace(V3(f[1], 0, f[3])))
			wsp:SetAttribute("ZoneId", c.zone); wsp:SetAttribute("Role", c.role); wsp:SetAttribute("IslandMoved", nil)
			wsp.Parent = city.Townsfolk.WorkSpots
		end
		-- cart spot
		if refCart and SPOTS[c.spot] then
			local cs = refCart:Clone()
			cs.Name = "CartSpot_" .. c.spot
			cs:SetAttribute("SpotId", c.spot); cs:SetAttribute("IslandMoved", nil)
			cs.CFrame = SPOTS[c.spot] * CF(0, cs.Size.Y / 2 - 0.25, 0)
			cs.Parent = city.SnackSwapCarts
		end
		-- entrance / back exit (for bots + docs)
		marker("EntranceFront", W(sd.EntranceFront.position), V3(2, 0.2, 2), zf, nil, { ZoneId = c.zone })
		marker("ExitBack", W(sd.ExitBack.position), V3(2, 0.2, 2), zf, nil, { ZoneId = c.zone })
		say(("%s: shell + fit-out, %d snack spawns, %d alarm slots, %d collision boxes, %d hide spots, %d night lights"):format(
			c.zone, #sd.SnackSpawn, #sd.AlarmSlot, #sd.boxes, #(sd.HideSpot or {}), #(sd.NightLight or {})))
	end
	-- loot meshes -> ReplicatedStorage.Assets.Snacks.<snack id> (PickupService.buildGeneric)
	local A = folder(folder(RS, "Assets"), "Snacks")
	local LOOT_ID = { dh_loot_donut_glazed = "snack_donut_glazed", dh_loot_donut_sprinkle = "snack_donut_rainbow", dh_loot_donut_filled = "snack_donut_jam",
		dh_loot_icecream_tub = "snack_icecream_tub", dh_loot_icecream_cone = "snack_icecream_cone", dh_loot_icecream_sundae = "snack_icecream_sundae",
		dh_loot_cereal_box = "snack_cereal_box", dh_loot_cereal_bag = "snack_cereal_bag", dh_loot_cereal_crate = "snack_cereal_crate" }
	local nl = 0
	for mesh, id in LOOT_ID do
		local t = SS.IslandKit:FindFirstChild(mesh)
		if t then
			local old = A:FindFirstChild(id); if old then old:Destroy() end
			local m = t:Clone(); m.Name = id
			for _, p in m:GetDescendants() do
				if p:IsA("BasePart") then p.Anchored = false; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false; p.Massless = false end
			end
			m.PrimaryPart = m:FindFirstChildWhichIsA("BasePart")
			m.Parent = A
			nl += 1
		end
	end
	for _, l in root:GetDescendants() do if l:IsA("PointLight") then l.Shadows = false end end
	say("loot: " .. nl .. " snack models in ReplicatedStorage.Assets.Snacks")
	return table.concat(log, "\n")
end
return M
