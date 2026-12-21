--!nocheck
-- ImportPlotTier2 (owner OK 2026-12-20 21:30 UTC "Everything else is OK"): the Tier 2 "Fixed-Up Garage" Blender
-- pieces from Assets/blender/auctioneer/build_plot_tier2.py -> export_propset_roblox.py (palette atlas, LOD1 0.35).
-- Group 6338302: Model 129919793095435 plot_t2_props (LOD0), Model 90682514245630 plot_t2_props_lod1,
-- Image 125111489088344 tex_plot_t2_palette (v1), 135801257909074 tex_plot_t2_palette_v3 (cream hex felt, live; v2 126925252991178 was an unchanged re-upload).
-- Installs into ServerStorage.AssetLibrary.Plots.Tier2.House.Garage:
--   * GarageDoor Panel1..4 -> full-view glass panels. Same track; Offset = CFrame.new(import position), the
--     same maths as the old door (Angles(0,pi,0) * import-rel CFrame).
--   * StripLight -> Model "StripLight" with 4 LED ceiling panels behind the door's open run (z -10.5 / -16.5),
--     each with a SpotLight pointing down + a "Diffuser" part the LightSwitch makes glow (EquipmentService).
--   * AcousticPanels: hex felt cluster centred on the navy back wall.
-- Raw meshes kept in AssetLibrary.PlotTier2 / PlotTier2LOD1. Old pieces parked in PendingAssets.PlotTier2_<time>.
local IS = game:GetService("InsertService")
local SS = game:GetService("ServerStorage")
local CS = game:GetService("CollectionService")

local LOD0, LOD1, PALETTE = 129919793095435, 90682514245630, "rbxassetid://135801257909074"
local H = 2.7
local COOL = Color3.fromRGB(255, 248, 236)

local function meshes(id)
	local m = IS:LoadAsset(id)
	local t = {}
	for _, d in m:GetDescendants() do
		if d:IsA("MeshPart") then
			t[(d.Name:gsub("_LOD1$", ""))] = d
		end
	end
	return t
end

local function prep(src, name)
	local mp = src:Clone()
	mp.Name = name
	mp.TextureID = PALETTE
	mp.Material = Enum.Material.SmoothPlastic
	mp.RenderFidelity = Enum.RenderFidelity.Automatic
	mp.Anchored, mp.CanCollide, mp.CanQuery, mp.CanTouch = true, false, false, false
	return mp
end

-- import-relative CFrame: piece pivot (bottom centre) at the origin, front facing Roblox -Z
local function rel(src)
	local p = src.Position
	return CFrame.new(-p.X, p.Y, -p.Z) * CFrame.Angles(0, math.pi, 0)
end

local lib = SS.AssetLibrary
local garage = lib.Plots.Tier2.House.Garage
local pend = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pend.Name = "PendingAssets"
pend.Parent = SS
local park = Instance.new("Folder")
park.Name = "PlotTier2_" .. os.time()
park.Parent = pend

local hi, lo = meshes(LOD0), meshes(LOD1)
local report = {}

-- raw templates
for _, pair in { { "PlotTier2", hi }, { "PlotTier2LOD1", lo } } do
	local old = lib:FindFirstChild(pair[1])
	if old then
		old.Parent = park
	end
	local f = Instance.new("Folder")
	f.Name = pair[1]
	f.Parent = lib
	for name, src in pair[2] do
		local mp = prep(src, name)
		mp.CFrame = rel(src)
		mp.Parent = f
	end
end

-- 1) garage door panels
local door = garage.GarageDoor
local frame = door.DoorFrame
for i = 1, 4 do
	local src = hi["t2_door_panel_" .. i]
	local old = door:FindFirstChild("Panel" .. i)
	if src and old then
		local mp = prep(src, "Panel" .. i)
		mp.CanCollide, mp.CanQuery = old.CanCollide, old.CanQuery
		local offset = CFrame.new(src.Position)
		mp:SetAttribute("Offset", offset)
		mp.CFrame = frame.CFrame * CFrame.new(0, (i - 1) * H, 0) * offset
		mp.Parent = door
		old.Parent = park
		table.insert(report, "Panel" .. i .. " swapped")
	end
end

-- 2) LED ceiling panels as the switchable StripLight
local oldStrip = garage:FindFirstChild("StripLight")
if oldStrip then
	oldStrip.Parent = park
end
local strip = Instance.new("Model")
strip.Name = "StripLight"
local ceilingBottom = garage.Ceiling.Position.Y - garage.Ceiling.Size.Y / 2
local led = hi.t2_led_panel
local ledH = led.Size.Y
local n = 0
for _, x in { 27 - 5.5, 27 + 5.5 } do
	for _, z in { -10.5, -16.5 } do
		n += 1
		local mp = prep(led, "LedPanel" .. n)
		mp.CFrame = rel(led) -- orientation
		mp.Position = Vector3.new(x, ceilingBottom - ledH / 2, z) -- top flush with the ceiling
		mp.Parent = strip
		local diff = Instance.new("Part")
		diff.Name = "Diffuser"
		diff.Anchored, diff.CanCollide, diff.CanQuery, diff.CanTouch, diff.CastShadow = true, false, false, false, false
		diff.Size = Vector3.new(5.6, 0.04, 2.6)
		diff.CFrame = CFrame.new(x, ceilingBottom - ledH - 0.01, z)
		diff.Material = Enum.Material.Neon
		diff.Color = Color3.fromRGB(255, 244, 228)
		diff.Parent = strip
		local att = Instance.new("Attachment")
		att.Name = "FixtureSpotAtt"
		att.Parent = diff
		local spot = Instance.new("SpotLight")
		spot.Name = "FixtureSpot"
		spot.Face = Enum.NormalId.Bottom
		spot.Angle = 120
		spot.Brightness = 1.3
		spot.Range = 18
		spot.Color = COOL
		spot.Shadows = n == 1 -- one shadow caster is plenty indoors
		spot:SetAttribute("CullDist", 70)
		CS:AddTag(spot, "CullLight")
		spot.Parent = att
	end
end
strip.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
strip.Parent = garage
table.insert(report, "LED panels: " .. n)

-- 3) hex felt acoustic panels on the back wall (front faces the room, +Z)
local oldHex = garage:FindFirstChild("AcousticPanels")
if oldHex then
	oldHex.Parent = park
end
local back = garage.BackWall
local wallFace = back.Position.Z + back.Size.Z / 2
local hexes = Instance.new("Model")
hexes.Name = "AcousticPanels"
local hx = prep(hi.t2_hex_cluster, "Felt")
hx.CFrame = CFrame.new(27, 1.2 + 4.6, wallFace) * CFrame.Angles(0, math.pi, 0) * rel(hi.t2_hex_cluster)
hx.Parent = hexes
hexes.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
hexes.Parent = garage
table.insert(report, string.format("hex z %.2f..%.2f, wall face %.2f, y %.2f..%.2f", hx.Position.Z - hx.Size.Z / 2,
	hx.Position.Z + hx.Size.Z / 2, wallFace, hx.Position.Y - hx.Size.Y / 2, hx.Position.Y + hx.Size.Y / 2))
for i = 1, 4 do
	local p = door["Panel" .. i]
	table.insert(report, string.format("Panel%d pos (%.2f, %.2f, %.2f) size (%.2f, %.2f, %.2f)", i, p.Position.X, p.Position.Y,
		p.Position.Z, p.Size.X, p.Size.Y, p.Size.Z))
end
return table.concat(report, "\n")
