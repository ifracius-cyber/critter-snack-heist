--!strict
-- NeonSignController (client, cosmetic only; CONTRACTS §8i). Drives the Blender neon title signs (tag NeonSign,
-- tools/studio/ImportNeonSigns.luau) per Assets/blender/out/neon_signs/VFX_NOTES.md:
--   day (Lighting.ClockTime 7..17.5): tubes read as unlit coloured glass (SmoothPlastic, colour 45 % to white), no light
--   dusk/night: Material Neon; the heist zone's State attribute sets the mood:
--     Open        tubes pulse (Transparency 0..0.12, ~2.8 s), bulb chase 0.18 s, light 1.2, icon sparkle Rate 1.5
--     Closing     line B blinks 1 Hz, chase 0.35 s, light 1.0, sparkle 0.5
--     Restocking  everything dim (Transparency 0.55), bulbs steady, light 0.3, sparkle 0
-- Only signs within 200 studs of the camera animate (checked each tick); others keep their last static look.
-- Reduced motion (player attribute LocalReducedMotion): no pulse, blink or chase. Never faster than 3 Hz.
-- Reads Lighting, never writes it (the lighting owner sets the time of day).
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")

local NeonSignController = {}

type Sign = { model: Model, tubesA: { BasePart }, tubesB: { BasePart }, bulbs: { { BasePart } }, base: { [BasePart]: Color3 },
	light: SurfaceLight?, sparkle: ParticleEmitter?, phase: number }

local signs: { [Model]: Sign } = {}
local TICK = 0.18
local RANGE = 200
local WHITE = Color3.new(1, 1, 1)

local function collect(model: Model): Sign
	local s: Sign = { model = model, tubesA = {}, tubesB = {}, bulbs = { {}, {}, {} }, base = {}, light = nil, sparkle = nil,
		phase = math.random() * 3 }
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local role = tostring(d:GetAttribute("Role") or "")
			if d.Material == Enum.Material.Neon then
				s.base[d] = d.Color
				local p = role:match("^BulbsP(%d)")
				if p then
					table.insert(s.bulbs[(tonumber(p) or 0) % 3 + 1], d)
				elseif role:match("^TubeB") then
					table.insert(s.tubesB, d)
				else
					table.insert(s.tubesA, d)
				end
			end
		elseif d:IsA("SurfaceLight") then
			s.light = d
		elseif d:IsA("ParticleEmitter") then
			s.sparkle = d
		end
	end
	return s
end

local function zoneState(model: Model): string
	local id = model:GetAttribute("ZoneId")
	local ia = Workspace:FindFirstChild("Interactables")
	local hz = ia and ia:FindFirstChild("HeistZones")
	local z = hz and typeof(id) == "string" and hz:FindFirstChild(id)
	return if z then tostring(z:GetAttribute("State") or "Open") else "Open"
end

local function setAll(list: { BasePart }, s: Sign, night: boolean, transparency: number)
	for _, p in list do
		local c = s.base[p]
		if night then
			p.Material, p.Color = Enum.Material.Neon, c
		else
			p.Material, p.Color = Enum.Material.SmoothPlastic, c:Lerp(WHITE, 0.45)
		end
		p.Transparency = transparency
	end
end

local function step(t: number)
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local clock = Lighting.ClockTime
	local night = clock < 7 or clock >= 17.5
	local reduced = Players.LocalPlayer:GetAttribute("LocalReducedMotion") == true
	for model, s in signs do
		if not model.Parent then
			signs[model] = nil
			continue
		end
		if (model:GetPivot().Position - cam.CFrame.Position).Magnitude > RANGE then
			continue
		end
		local state = zoneState(model)
		local pulse, blinkB, dim, chase, light, rate = 0, false, 0, TICK, 1.2, 1.5
		if state == "Restocking" then
			dim, chase, light, rate = 0.55, 0, 0.3, 0
		elseif state == "Closing" then
			blinkB, chase, light, rate = true, 0.35, 1.0, 0.5
		elseif not reduced then
			pulse = 0.06 - 0.06 * math.cos((t + s.phase) * 2 * math.pi / 2.8)
		end
		if not night then
			light, rate = 0, 0
		end
		local tB = dim + pulse
		if blinkB and night and not reduced and math.floor(t) % 2 == 0 then
			tB = 0.6
		end
		setAll(s.tubesA, s, night, dim + pulse)
		setAll(s.tubesB, s, night, tB)
		local lit = if chase > 0 and night and not reduced then math.floor(t / chase) % 3 + 1 else 0
		for i, list in s.bulbs do
			setAll(list, s, night, if lit == 0 then (if dim > 0 then dim else 0) elseif i == lit then 0 else 0.55)
		end
		if s.light then
			s.light.Brightness = light
		end
		if s.sparkle then
			s.sparkle.Rate = if reduced then 0 else rate
		end
	end
end

function NeonSignController.init()
	for _, m in CollectionService:GetTagged("NeonSign") do
		if m:IsA("Model") then
			signs[m] = collect(m)
		end
	end
	CollectionService:GetInstanceAddedSignal("NeonSign"):Connect(function(m: Instance)
		if m:IsA("Model") then
			task.defer(function()
				if m.Parent then
					signs[m] = collect(m)
				end
			end)
		end
	end)
	-- Streaming (feedback #3): a sign that streams out is a dead copy; forget it (it comes back as a new instance).
	CollectionService:GetInstanceRemovedSignal("NeonSign"):Connect(function(m: Instance)
		signs[m :: any] = nil
	end)
	task.spawn(function()
		local t0 = os.clock()
		while true do
			step(os.clock() - t0)
			task.wait(TICK)
		end
	end)
end

return NeonSignController
