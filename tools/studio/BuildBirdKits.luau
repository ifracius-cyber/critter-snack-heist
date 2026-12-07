--!nocheck
--[[
BuildBirdKits.luau (owner feedback #2 C12, 2026-12-06). Run in the EDIT datamodel of Crumbton (and The Hollow if it
ever gets bird zones) via the command bar or Studio MCP execute_luau. Idempotent; old kits are parked, never deleted.

Builds the Blender birds (Assets/blender/build_birds.py -> out/fbx/birds/*, uploaded as Model assets, ids in
out/birds_report.json "asset_ids") into ReplicatedStorage.Assets.Birds:
  Gull, Pigeon = Model { Body, WingL, WingR }; pivot = feet (ground), front = -Z.
  WingL / WingR carry attribute HingeLocal = the shoulder hinge in wing space (axes = body axes), which
  BirdController (client) flaps and folds about.
Every piece is exported at its own pivot (body: between the feet; wing: the shoulder hinge), so a wing is loaded
straight at its hinge offset. Same import fix as BuildPropKits: CFrame = at * R * local0 (R = 180 deg Y), PivotOffset reset.
Parts are cosmetic only: no collision, query, touch or shadow.
]]
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")
local R = CFrame.Angles(0, math.pi, 0)

local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local pending = folder(SS, "PendingAssets")

local function load(id, at)
	local m = IS:LoadAsset(id)
	local p = m:FindFirstChildWhichIsA("MeshPart", true)
	p.Parent = nil
	m:Destroy()
	p.CFrame = at * R * p.CFrame
	p.PivotOffset = p.CFrame:Inverse() * at
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	return p
end

local BIRDS = {
	Gull = { body = 118662521532348, wingL = 137944041074893, wingR = 70459585233443,
		hingeL = Vector3.new(-0.34, 0.912, -0.07), hingeR = Vector3.new(0.34, 0.912, -0.07) },
	Pigeon = { body = 136711838472898, wingL = 84345973907330, wingR = 113448026637532,
		hingeL = Vector3.new(-0.22, 0.538, -0.04), hingeR = Vector3.new(0.22, 0.538, -0.04) },
}

local birds = folder(folder(RS, "Assets"), "Birds")
for _, c in birds:GetChildren() do
	c:SetAttribute("ParkedFrom", c.Parent:GetFullName())
	c.Name = c.Name .. "_" .. os.date("%H%M%S")
	c.Parent = folder(pending, "Birds_Old")
end

local lines = {}
for name, def in BIRDS do
	local m = Instance.new("Model")
	m.Name = name
	local body = load(def.body, CFrame.new())
	body.Name = "Body"
	body.Parent = m
	for _, w in { { "WingL", def.wingL, def.hingeL }, { "WingR", def.wingR, def.hingeR } } do
		local hinge = CFrame.new(w[3])
		local p = load(w[2], hinge)
		p.Name = w[1]
		p:SetAttribute("HingeLocal", p.CFrame:ToObjectSpace(hinge))
		p.Parent = m
	end
	m.PrimaryPart = body
	m.WorldPivot = CFrame.new()
	m.Parent = birds
	-- sanity: left wing spreads to -X, beak (body front) toward -Z
	table.insert(lines, ("%s wingL.x=%.2f wingR.x=%.2f body=%s"):format(name, m.WingL.Position.X, m.WingR.Position.X,
		tostring(body.Position)))
end

return "[BuildBirdKits] " .. table.concat(lines, "; ")
