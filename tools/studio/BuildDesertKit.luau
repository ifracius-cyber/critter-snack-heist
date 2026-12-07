--!nocheck
--[[
BuildDesertKit.luau (owner feedback #2 D16, 2026-12-06). Run in the EDIT datamodel of The Hollow (command bar or
Studio MCP execute_luau). Idempotent; an older kit is parked in ServerStorage.PendingAssets.Desert_Old, never deleted.

Builds ReplicatedStorage.Assets.Desert.Tumbleweed: one MeshPart from the Blender tumbleweed
(assets/blender/build_tumbleweed.py -> out/fbx/tumbleweed/tumbleweed.fbx, Model asset 136694312465693, 1056 tris,
pivot = ball centre, ~2.8 studs across, roll radius 1.42). Untextured: Color = dry straw. Cosmetic only: no collision,
query, touch or shadow. DesertController (client, Config/Desert) clones it and rolls it with the wind.
]]
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

local ASSET = 136694312465693
local COLOR = Color3.fromRGB(196, 152, 96)

local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end

local desert = folder(folder(RS, "Assets"), "Desert")
local old = desert:FindFirstChild("Tumbleweed")
if old then
	old:SetAttribute("ParkedFrom", old.Parent:GetFullName())
	old.Name = "Tumbleweed_" .. os.date("%H%M%S")
	old.Parent = folder(folder(SS, "PendingAssets"), "Desert_Old")
end

local m = IS:LoadAsset(ASSET)
local p = m:FindFirstChildWhichIsA("MeshPart", true)
p.Parent = nil
m:Destroy()
p.Name = "Tumbleweed"
p.CFrame = CFrame.new()
p.PivotOffset = CFrame.new()
p.Anchored = true
p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
p.Color = COLOR
p.Material = Enum.Material.SmoothPlastic
p:SetAttribute("RollRadius", math.max(p.Size.X, p.Size.Y, p.Size.Z) / 2)
p.Parent = desert

return ("[BuildDesertKit] Tumbleweed size %s, RollRadius %.2f"):format(tostring(p.Size), p:GetAttribute("RollRadius"))
