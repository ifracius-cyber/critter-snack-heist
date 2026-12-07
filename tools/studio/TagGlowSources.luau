--!nocheck
--[[
TagGlowSources.luau (owner feedback #2 D14, 2026-12-06). Run in the EDIT datamodel of EACH place (Crumbton, The Hollow)
AFTER the code sync (needs ReplicatedStorage.Shared.Config.Glow). Idempotent: lights it added before are reused,
nothing is deleted. GlowController (client) then switches every tagged light by time of day and distance.

Crumbton
  prop_street_lamp (46)  adds Attachment GlowAt (lantern centre, Trim local 0, 4.6, 1.6) + PointLight GlowLight
  prop_plaza_lamp (72)   tags the existing LampLight (it burned all day; now night only), same Range/Brightness as lamps
  ranger HQ Lantern1/2   tags the existing lights
  gp_lobby_lamp (3)      adds a light at the Glow piece; Glow piece tagged GlowSurface (Neon at night only)
  isl_*_Lamp heads       pier end, lighthouse (bigger), towers, fishing boat: adds a light
  Snack-o-Matic template ReplicatedStorage.Assets.HeistEvents.SnackOMatic (+ Assets.Props copy): machine light
Hollow
  den spin machines      every model with a Dome piece under workspace (+ ServerStorage.SpinMachineKit): machine light
Interiors (LightRig), neon signs, HomeLight and gadget night-lights are left alone (their own owners).
Every added light: Shadows false, Enabled false in Edit (client turns it on), attribute GlowBase = night brightness.
]]
local CS = game:GetService("CollectionService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")
local Glow = require(RS.Shared.Config.Glow)

local added, tagged, surfaces = 0, 0, 0

local function tagLight(l, base)
	l:SetAttribute("GlowBase", base or l:GetAttribute("GlowBase") or l.Brightness)
	l.Shadows = false
	l.Enabled = false
	if not CS:HasTag(l, "GlowLight") then
		CS:AddTag(l, "GlowLight")
		tagged += 1
	end
end

-- one attachment + light per host part, reused on re-runs
local function addLight(part, localPos, def, rangeMul)
	local at = part:FindFirstChild("GlowAt")
	if not at then
		at = Instance.new("Attachment")
		at.Name = "GlowAt"
		at.Parent = part
	end
	at.Position = localPos
	local l = at:FindFirstChild("GlowLight")
	if not l then
		l = Instance.new("PointLight")
		l.Name = "GlowLight"
		l.Parent = at
		added += 1
	end
	l.Color = def.Color
	l.Range = def.Range * (rangeMul or 1)
	l.Brightness = def.Brightness
	tagLight(l, def.Brightness)
	l:SetAttribute("GlowMin", def.Min)
	return l
end

local isHollow = workspace:GetAttribute("PlaceRole") == "Hollow"

if not isHollow then
	for _, d in workspace:GetDescendants() do
		if d:IsA("Model") and d.Name == "prop_street_lamp" then
			local trim = d:FindFirstChild("prop_street_lamp_Trim")
			if trim then addLight(trim, Vector3.new(0, 4.6, 1.6), Glow.LampLight) end
		elseif d:IsA("Light") and d.Parent.Name == "LampLight" then
			d.Range, d.Color = Glow.LampLight.Range, Glow.LampLight.Color
			tagLight(d, Glow.LampLight.Brightness)
		elseif d:IsA("Light") and (d.Parent.Name == "Lantern1" or d.Parent.Name == "Lantern2") then
			tagLight(d)
		elseif d:IsA("BasePart") and d.Name == "gp_lobby_lamp_Glow" then
			addLight(d, Vector3.zero, Glow.LampLight)
			d:SetAttribute("DayMaterial", "SmoothPlastic")
			if not CS:HasTag(d, "GlowSurface") then CS:AddTag(d, "GlowSurface") surfaces += 1 end
		elseif d:IsA("BasePart") and d.Name:match("^isl_.+_Lamp$") then
			local mul = if d.Name:find("lighthouse") then 2 else 1.2
			addLight(d, Vector3.zero, Glow.LampLight, mul)
		end
	end
	-- Snack-o-Matic: a soft light just inside the glass front (front = -Z, glass ~ y 4.5)
	local assets = RS:FindFirstChild("Assets")
	for _, path in { { "HeistEvents", "SnackOMatic" }, { "Props", "SnackOMatic" } } do
		local m = assets and assets:FindFirstChild(path[1]) and assets[path[1]]:FindFirstChild(path[2])
		if m and m:FindFirstChild("Body") then
			addLight(m.Body, m.Body.CFrame:PointToObjectSpace(m:GetPivot() * Vector3.new(0, 4.5, -1.2)), Glow.MachineLight)
		end
	end
else
	local function machine(m)
		local dome = m:FindFirstChild("Dome")
		if dome and dome:IsA("BasePart") then
			addLight(dome, Vector3.zero, Glow.MachineLight)
		end
	end
	for _, d in workspace:GetDescendants() do
		if d:IsA("Model") and d:FindFirstChild("Dome") and d:FindFirstChild("Wheel") then machine(d) end
	end
	if SS:FindFirstChild("SpinMachineKit") then machine(SS.SpinMachineKit) end
	local props = RS:FindFirstChild("Assets") and RS.Assets:FindFirstChild("Props")
	if props and props:FindFirstChild("SpinMachine") then machine(props.SpinMachine) end
end

local total = #CS:GetTagged("GlowLight")
local msg = ("[TagGlowSources] %s: %d lights added, %d newly tagged, %d glow surfaces; %d GlowLight in place")
	:format(if isHollow then "Hollow" else "Crumbton", added, tagged, surfaces, total)
print(msg)
return msg
