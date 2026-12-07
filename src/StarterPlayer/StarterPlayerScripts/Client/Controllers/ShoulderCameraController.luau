--!strict
-- ShoulderCameraController (owner feedback #3, 2026-12-07): over-the-shoulder third person, like a modern survival
-- game. Replaces the B6 locked first person (parked: Config/Camera.FirstPerson).
--
-- The Roblox camera scripts are engine-side in this build (no PlayerModule to fork), so this module drives a
-- Scriptable camera itself, every frame at RenderPriority.Camera:
--   * Orbit: yaw/pitch around a pivot above the head (+ Humanoid.CameraOffset, so FeedbackController's hit shake
--     still moves the view). The camera sits ShoulderX studs right and ShoulderY up in camera space: the critter
--     stands a little left of centre, the screen centre (ring cursor, CursorController) is the aim point.
--   * Zoom 8-14 studs (Config/Camera, also Player.CameraMin/MaxZoomDistance from RoleService): mouse wheel, pinch.
--     Never first person.
--   * Look input: PC shift lock on = mouse locked to the centre (tap Alt or the Settings switch to toggle; menus
--     free it); shift lock off = normal mouse, hold the right mouse button to orbit,
--     touch drag anywhere outside the thumbstick zone, gamepad right stick.
--   * Facing: the body turns to the camera heading while the mouse is locked (PC) or while moving (touch, pad);
--     Humanoid.AutoRotate is off while this runs. Seated / KO / dead bodies are left alone.
--   * Collision: a sphere cast from the pivot to the shoulder point, then back to the camera; the camera snaps in
--     in front of walls and eases back out. Non-colliding or invisible pieces (leaves, triggers) are skipped.
-- Movement still follows the camera: the engine's control scripts read Workspace.CurrentCamera.
-- Runtime instances: none.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local CameraCfg = require(ReplicatedStorage.Shared.Config.Camera)
local InputController = require(script.Parent.InputController)

local player = Players.LocalPlayer

local ShoulderCameraController = {}

local yaw = 0
local pitch = math.rad(-12)
local zoom = CameraCfg.DefaultZoom
local zoomWant = CameraCfg.DefaultZoom
local dist = CameraCfg.DefaultZoom -- after collision
local padLook = Vector2.zero
local mouseLocked = false
local shiftLock = CameraCfg.ShiftLockDefault
local rmbDown = false

type TouchInfo = { pos: Vector3 }
local touches: { [InputObject]: TouchInfo } = {}
local pinchDist: number? = nil

local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Exclude
rayParams.IgnoreWater = true

local function zoomLimits(): (number, number)
	local lo = math.max(CameraCfg.MinZoom, player.CameraMinZoomDistance)
	local hi = math.min(CameraCfg.MaxZoom, player.CameraMaxZoomDistance)
	if hi < lo then
		hi = lo
	end
	return lo, hi
end

local function addLook(dx: number, dy: number)
	yaw -= dx
	pitch = math.clamp(pitch - dy, math.rad(CameraCfg.PitchMin), math.rad(CameraCfg.PitchMax))
end

local function wantsFreeMouse(): boolean
	if InputController.isMenuOpen() then
		return true
	end
	return player:GetAttribute("CameraFreeMouse") == true -- debug / other modals
end

local function usingMouse(): boolean
	local last = UserInputService:GetLastInputType()
	if last == Enum.UserInputType.Touch then
		return false
	end
	if last.Name:sub(1, 7) == "Gamepad" then
		return false
	end
	return UserInputService.MouseEnabled
end

-- Sphere cast that skips leaves, triggers and other non-solid pieces. Returns the free distance along dir.
local function castFree(from: Vector3, dir: Vector3, excl: { Instance }): number
	local len = dir.Magnitude
	if len < 1e-3 then
		return 0
	end
	local unit = dir / len
	for _ = 1, 6 do
		rayParams.FilterDescendantsInstances = excl
		local hit = Workspace:Spherecast(from, CameraCfg.CollisionRadius, unit * len, rayParams)
		if not hit then
			return len
		end
		local part = hit.Instance
		if part:IsA("BasePart") and (not part.CanCollide or part.Transparency > 0.95) then
			table.insert(excl, part)
			continue
		end
		return math.max(hit.Distance, 0)
	end
	return len
end

local function headOf(char: Model): BasePart?
	local h = char:FindFirstChild("Head")
	if h and h:IsA("BasePart") then
		return h
	end
	return char:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function step(dt: number)
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	local head = char and headOf(char)
	if not char or not hum or not root or not head then
		return -- keep whatever the engine shows until the critter is in
	end
	if cam.CameraType ~= Enum.CameraType.Scriptable then
		cam.CameraType = Enum.CameraType.Scriptable
	end

	-- mouse lock (PC)
	local mouse = usingMouse() and not wantsFreeMouse()
	local wantLock = mouse and shiftLock
	local orbit = mouse and not shiftLock and rmbDown -- shift lock off: right-drag orbits
	mouseLocked = wantLock
	local wantBehavior = if wantLock then Enum.MouseBehavior.LockCenter
		elseif orbit then Enum.MouseBehavior.LockCurrentPosition
		else Enum.MouseBehavior.Default
	if UserInputService.MouseBehavior ~= wantBehavior then
		UserInputService.MouseBehavior = wantBehavior
	end
	if wantLock or orbit then
		local d = UserInputService:GetMouseDelta()
		local s = CameraCfg.MouseSens * UserSettings():GetService("UserGameSettings").MouseSensitivity
		addLook(d.X * s, d.Y * s)
	end

	-- gamepad right stick
	if padLook.Magnitude > CameraCfg.GamepadDeadzone then
		local k = (padLook.Magnitude - CameraCfg.GamepadDeadzone) / (1 - CameraCfg.GamepadDeadzone)
		local v = padLook.Unit * k * CameraCfg.GamepadSpeed * dt
		addLook(v.X, -v.Y)
	end

	-- zoom
	local lo, hi = zoomLimits()
	zoomWant = math.clamp(zoomWant, lo, hi)
	zoom += (zoomWant - zoom) * math.min(1, CameraCfg.ZoomLerp * dt)

	-- pivot + shoulder + collision
	local rot = CFrame.fromEulerAnglesYXZ(pitch, yaw, 0)
	local pivot = head.Position + Vector3.new(0, CameraCfg.PivotUp, 0) + hum.CameraOffset
	local excl: { Instance } = { char }
	local shoulder = rot:VectorToWorldSpace(Vector3.new(CameraCfg.ShoulderX, CameraCfg.ShoulderY, 0))
	local sFree = castFree(pivot, shoulder, excl)
	local shoulderPos = pivot + shoulder.Unit * math.max(0, sFree - 0.1)
	local bFree = castFree(shoulderPos, rot.LookVector * -zoom, excl)
	local want = math.max(0.5, bFree - 0.15)
	if want < dist then
		dist = want -- snap in front of walls
	else
		dist += (want - dist) * math.min(1, CameraCfg.PushOutLerp * dt)
	end
	cam.CFrame = CFrame.new(shoulderPos - rot.LookVector * dist) * rot
	cam.Focus = CFrame.new(pivot)

	-- facing (shift-lock style)
	local alive = hum.Health > 0 and hum:GetState() ~= Enum.HumanoidStateType.Dead
	local loose = hum.Sit or hum.SeatPart ~= nil or hum.PlatformStand or player:GetAttribute("CritterState") == "KO"
	if alive and not loose then
		if hum.AutoRotate then
			hum.AutoRotate = false
		end
		if mouseLocked or hum.MoveDirection.Magnitude > 0.05 then
			local look = Vector3.new(rot.LookVector.X, 0, rot.LookVector.Z)
			if look.Magnitude > 1e-3 then
				local target = CFrame.lookAt(root.Position, root.Position + look)
				local a = if CameraCfg.TurnSpeed <= 0 then 1 else 1 - math.exp(-CameraCfg.TurnSpeed * dt)
				root.CFrame = root.CFrame:Lerp(target, a)
			end
		end
	elseif not alive and not hum.AutoRotate then
		hum.AutoRotate = true
	end
end

local function inThumbZone(pos: Vector3): boolean
	local cam = Workspace.CurrentCamera
	if not cam then
		return false
	end
	local vp = cam.ViewportSize
	return pos.X < vp.X * CameraCfg.ThumbZone.maxX and pos.Y > vp.Y * CameraCfg.ThumbZone.minY
end

local function bindInput()
	UserInputService.InputBegan:Connect(function(input: InputObject, processed: boolean)
		if table.find(CameraCfg.ShiftLockKeys, input.KeyCode) and not UserInputService:GetFocusedTextBox() then
			ShoulderCameraController.setShiftLock(not shiftLock)
			return
		end
		if input.UserInputType == Enum.UserInputType.MouseButton2 and not processed then
			rmbDown = true
		end
		if input.UserInputType == Enum.UserInputType.Touch and not processed and not inThumbZone(input.Position) then
			touches[input] = { pos = input.Position }
			pinchDist = nil
		end
	end)
	UserInputService.InputEnded:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton2 then
			rmbDown = false
		end
		if touches[input] then
			touches[input] = nil
			pinchDist = nil
		end
		if input.KeyCode == Enum.KeyCode.Thumbstick2 then
			padLook = Vector2.zero
		end
	end)
	UserInputService.InputChanged:Connect(function(input: InputObject, processed: boolean)
		local t = input.UserInputType
		if t == Enum.UserInputType.MouseWheel then
			if not processed and not InputController.isMenuOpen() then
				zoomWant -= input.Position.Z * CameraCfg.ZoomStep
			end
		elseif t == Enum.UserInputType.Touch then
			local info = touches[input]
			if not info then
				return
			end
			local list = {}
			for _, v in touches do
				table.insert(list, v)
			end
			info.pos = input.Position
			if #list >= 2 then
				-- pinch zoom with the first two camera touches
				local a, b = list[1].pos, list[2].pos
				local d = (Vector2.new(a.X, a.Y) - Vector2.new(b.X, b.Y)).Magnitude
				if pinchDist then
					zoomWant -= (d - pinchDist) * 0.04
				end
				pinchDist = d
				return
			end
			addLook(input.Delta.X * CameraCfg.TouchSens, input.Delta.Y * CameraCfg.TouchSens)
		elseif input.KeyCode == Enum.KeyCode.Thumbstick2 then
			padLook = Vector2.new(input.Position.X, input.Position.Y)
		end
	end)
end

-- Debug / tests: aim the camera (radians).
function ShoulderCameraController.setAngles(newYaw: number, newPitch: number?)
	yaw = newYaw
	if newPitch then
		pitch = math.clamp(newPitch, math.rad(CameraCfg.PitchMin), math.rad(CameraCfg.PitchMax))
	end
end

function ShoulderCameraController.isMouseLocked(): boolean
	return mouseLocked
end

-- PC shift lock (Alt / Settings). Mirrored to the client-local attribute LocalShiftLock for the Settings switch.
function ShoulderCameraController.setShiftLock(on: boolean)
	shiftLock = on
	player:SetAttribute("LocalShiftLock", on)
end

function ShoulderCameraController.isShiftLock(): boolean
	return shiftLock
end

-- Ring cursor: hidden only on PC with the mouse free (the OS cursor shows instead).
function ShoulderCameraController.wantsRing(): boolean
	return mouseLocked or not usingMouse()
end

function ShoulderCameraController.init()
	if CameraCfg.FirstPerson then
		return -- parked B6 path is active: the engine's LockFirstPerson camera runs instead
	end
	local function onChar(char: Model)
		task.spawn(function()
			local root = char:WaitForChild("HumanoidRootPart", 10) :: BasePart?
			if root then
				-- start behind the critter
				local lv = root.CFrame.LookVector
				yaw = math.atan2(-lv.X, -lv.Z)
				pitch = math.rad(-12)
				dist = zoom
			end
		end)
	end
	player.CharacterAdded:Connect(onChar)
	if player.Character then
		onChar(player.Character)
	end
	player:SetAttribute("LocalShiftLock", shiftLock)
	bindInput()
	RunService:BindToRenderStep("CshShoulderCamera", Enum.RenderPriority.Camera.Value, step)
	-- playtest hooks (execute_luau on the client): CameraDebugYaw / CameraDebugPitch in degrees
	local function debugAim()
		local y, p = player:GetAttribute("CameraDebugYaw"), player:GetAttribute("CameraDebugPitch")
		if type(y) == "number" then
			ShoulderCameraController.setAngles(math.rad(y), if type(p) == "number" then math.rad(p) else nil)
		end
	end
	player:GetAttributeChangedSignal("CameraDebugYaw"):Connect(debugAim)
	player:GetAttributeChangedSignal("CameraDebugPitch"):Connect(debugAim)
end

return ShoulderCameraController
