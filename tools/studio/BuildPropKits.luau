--!nocheck
--[[
BuildPropKits.luau (owner feedback #2 art pass, 2026-12-06). Run in the EDIT datamodel of EACH place (Crumbton,
The Hollow) via the command bar or Studio MCP execute_luau. Idempotent; old kits are parked, never deleted.

Builds the cartoony Blender props (assets/blender/build_feedback2_props.py -> out/fbx/*, uploaded as Model assets)
into ReplicatedStorage.Assets.Props:
  SnackOMatic  Body + Door (glass, HingeLocal attribute = hinge in door space; HeistEventService swings it on crack)
               + Sign plate "SNACK-O-MATIC"
  SellStand    Body + Sign plate (text = the station's DisplayName, set by PlacePropDressing)
  ExitGate     Arch + Ring (no collision) + Sign plate (text = the exit's DisplayName)
  SpinMachine  Body + Wheel + Dome (glass)
and copies them where the game code looks:
  ReplicatedStorage.Assets.HeistEvents.SnackOMatic  (Config/Heists.Templates.SnackDrop)
  ServerStorage.SpinMachineKit                      (PlaceSpinMachines.luau, Hollow)
Every kit: pivot = bottom centre, front = -Z. Sign plates are invisible Parts with a SurfaceGui (no mesh text), 0.08 studs in front of the mesh plate (z-fighting hid the text past ~10 studs).

Import notes: an imported FBX MeshPart's CFrame is its bbox centre relative to the FBX origin, but its PivotOffset
carries a -90 deg X turn (PivotTo lays it on its back) and the geometry comes in turned 180 deg about Y. So each
piece is placed with CFrame = at * R * local0 (R = 180 deg Y) and its PivotOffset reset.
]]
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")
local R = CFrame.Angles(0, math.pi, 0)

local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local pending = folder(SS, "PendingAssets")
local function park(inst, into)
	if inst and inst.Parent then
		inst:SetAttribute("ParkedFrom", inst.Parent:GetFullName())
		inst.Name = inst.Name .. "_" .. os.date("%H%M%S")
		inst.Parent = folder(pending, into)
	end
end

local function load(id, at)
	local m = IS:LoadAsset(id)
	local p = m:FindFirstChildWhichIsA("MeshPart", true)
	p.Parent = nil
	m:Destroy()
	local base = at or CFrame.new()
	p.CFrame = base * R * p.CFrame
	p.PivotOffset = p.CFrame:Inverse() * base
	p.Anchored = true
	return p
end

local function glass(p)
	local sa = Instance.new("SurfaceAppearance")
	sa.AlphaMode = Enum.AlphaMode.Transparency
	sa.ColorMap = p.TextureID
	sa.Parent = p
end

local function plate(model, cf, w, h, text)
	local p = Instance.new("Part")
	p.Name = "Sign"
	p.Size = Vector3.new(w, h, 0.05)
	p.CFrame = cf
	p.Transparency = 1
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	local g = Instance.new("SurfaceGui")
	g.Face = Enum.NormalId.Front
	g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	g.PixelsPerStud = 50
	g.LightInfluence = 0.6
	local t = Instance.new("TextLabel")
	t.Name = "Text"
	t.BackgroundTransparency = 1
	t.Size = UDim2.fromScale(0.92, 0.84)
	t.Position = UDim2.fromScale(0.04, 0.08)
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true   -- fixed card size in the world; the no-TextScaled rule is for ScreenGuis
	t.TextColor3 = Color3.fromRGB(94, 53, 28)
	t.Text = text
	t.Parent = g
	g.Parent = p
	p.Parent = model
	return p
end

local function kit(name, pieces, primary)
	local m = Instance.new("Model")
	m.Name = name
	for pname, def in pieces do
		local p = load(def.id, def.at)
		p.Name = pname
		p.Parent = m
	end
	m.PrimaryPart = m:FindFirstChild(primary)
	m.WorldPivot = CFrame.new()
	return m
end

local props = folder(folder(RS, "Assets"), "Props")
for _, c in props:GetChildren() do park(c, "Props_Old") end

local HINGE = CFrame.new(2.68, 4.5, -2.0)
local snack = kit("SnackOMatic", { Body = { id = 116400344729460 }, Door = { id = 100370751591641, at = HINGE } }, "Body")
glass(snack.Door)
snack.Door:SetAttribute("HingeLocal", snack.Door.CFrame:ToObjectSpace(HINGE))
plate(snack, CFrame.new(0, 8.14, -2.05), 3.76, 0.64, "SNACK-O-MATIC")
snack.Parent = props

local stand = kit("SellStand", { Body = { id = 126044281808855 } }, "Body")
plate(stand, CFrame.new(0, 7.15, -3.01), 4.0, 1.2, "SELL SNACKS")
stand.Parent = props

local gate = kit("ExitGate", { Arch = { id = 132772829056899 }, Ring = { id = 101884272523638 } }, "Arch")
plate(gate, CFrame.new(0, 8.2, -1.85), 5.0, 1.2, "EXIT")
gate.Ring.CanCollide, gate.Ring.CanQuery, gate.Ring.CastShadow = false, false, false
pcall(function() gate.Arch.CollisionFidelity = Enum.CollisionFidelity.PreciseConvexDecomposition end)   -- walkable doorway
gate.Parent = props

local spin = kit("SpinMachine", {
	Body = { id = 72526105625444 },
	Wheel = { id = 84997533652818, at = CFrame.new(0, 3.05, -2.02) },
	Dome = { id = 95786398170645, at = CFrame.new(0, 6.0, 0) },
}, "Body")
glass(spin.Dome)
spin.Parent = props

-- where the game code looks
local heist = folder(folder(RS, "Assets"), "HeistEvents")
park(heist:FindFirstChild("SnackOMatic"), "HeistEvents_Old")
snack:Clone().Parent = heist
park(SS:FindFirstChild("SpinMachineKit"), "SpinMachineKit_Old")
local sk = spin:Clone()
sk.Name = "SpinMachineKit"
sk.Parent = SS

return ("[BuildPropKits] %d kits in ReplicatedStorage.Assets.Props; HeistEvents.SnackOMatic + ServerStorage.SpinMachineKit set")
	:format(#props:GetChildren())
