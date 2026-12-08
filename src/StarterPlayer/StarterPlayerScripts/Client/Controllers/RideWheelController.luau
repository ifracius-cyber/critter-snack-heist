--!strict
-- RideWheelController (owner 2026-12-08 cars): spins the wheels of every ride car near the camera. RideService gives
-- each "Wheel_*" part of a car a Motor6D named WheelMotor (Part0 = Body); this sets Motor6D.Transform, which is
-- client-local (never replicates), from the car body's forward speed. Cars past SPIN_RANGE studs are skipped.
-- Runtime instances: none.
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local RideWheelController = {}

local SPIN_RANGE = 160
local DEFAULT_RADIUS = 0.8

type Wheel = { motor: Motor6D, radius: number, angle: number }
local cars: { [Model]: { Wheel } } = {}

local function collect(model: Model)
	if model:GetAttribute("IsCar") ~= true then
		return
	end
	local list: { Wheel } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Motor6D") and d.Name == "WheelMotor" then
			local part = d.Part1
			local r = if part then math.max(part.Size.Y, part.Size.Z) / 2 else DEFAULT_RADIUS
			table.insert(list, { motor = d, radius = math.max(r, 0.2), angle = 0 })
		end
	end
	if #list > 0 then
		cars[model] = list
	end
end

function RideWheelController.init()
	for _, m in CollectionService:GetTagged("Ride") do
		if m:IsA("Model") then
			task.defer(collect, m)
		end
	end
	CollectionService:GetInstanceAddedSignal("Ride"):Connect(function(m)
		if m:IsA("Model") then
			task.defer(collect, m)
		end
	end)
	CollectionService:GetInstanceRemovedSignal("Ride"):Connect(function(m)
		cars[m :: any] = nil
	end)
	RunService.RenderStepped:Connect(function(dt)
		local cam = Workspace.CurrentCamera
		local camPos = if cam then cam.CFrame.Position else Vector3.zero
		for model, wheels in cars do
			local body = model.PrimaryPart
			if not body or not model.Parent then
				cars[model] = nil
				continue
			end
			if (body.Position - camPos).Magnitude > SPIN_RANGE then
				continue
			end
			local speed = body.AssemblyLinearVelocity:Dot(body.CFrame.LookVector)   -- + = forward (front = -Z)
			for _, w in wheels do
				w.angle = (w.angle - speed * dt / w.radius) % (math.pi * 2)
				w.motor.Transform = CFrame.Angles(w.angle, 0, 0)
			end
		end
	end)
end

return RideWheelController
