--!strict
-- CritterController: the local player's Blender critter (server spawns it via CritterRig; model attribute CritterRig).
-- * Animation: replaces Roblox's Animate script for critters. Locomotion from Humanoid state + speed + carry fill
--   (CritterAnim.pickLoco), jump / land one-shots, KO -> ko + ko_loop + face_dizzy -> get_up, idle fidget, blinks.
--   Tracks are played on the client-owned Animator, so they replicate to everyone.
-- * Camera vs tail: the squirrel's tall tail used to fill the third-person view. The Tail MeshPart fades
--   (LocalTransparencyModifier, this client only) while its tip bones sit between the camera and the head; the
--   Humanoid.CameraOffset lifts the camera a little per species (Config/Critters TailFade + CameraOffsetY).
--   Tail / outfits are CanQuery false on the server, so they never pop the camera in either.
--   Feedback #3 (2026-12-07): third person again (ShoulderCameraController, over the right shoulder, 8-14 studs),
--   so the tail fade is live again; CameraOffsetY nudges the camera pivot per species (eye height only if the
--   parked first person, Config/Camera.FirstPerson, is turned back on).
-- Other code can call CritterController.play(clip) for actions (grab, paw_swipe, emotes ...).
-- Runtime instances: none (Animation objects only, parented nowhere).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Critters = require(ReplicatedStorage.Shared.Config.Critters)
local CritterAnim = require(ReplicatedStorage.Shared.CritterAnim)

local CritterController = {}

local player = Players.LocalPlayer
local current: CritterAnim.Anim? = nil
local conns: { RBXScriptConnection } = {}

local FADE_SPEED = 10       -- alpha per second
local FIDGET_EVERY = 12     -- s of standing still before idle2
local BLINK_MIN, BLINK_MAX = 2.5, 6

local function disconnect()
	for _, c in conns do
		c:Disconnect()
	end
	table.clear(conns)
	if current then
		current:destroy()
		current = nil
	end
end

local function distToSegment(p: Vector3, a: Vector3, b: Vector3): (number, number)
	local ab = b - a
	local t = math.clamp((p - a):Dot(ab) / math.max(ab:Dot(ab), 1e-6), 0, 1)
	return (p - (a + ab * t)).Magnitude, t
end

local function setup(char: Model)
	disconnect()
	if char:GetAttribute("CritterRig") ~= true then
		return   -- placeholder / default character: Roblox's Animate script handles it
	end
	local hum = char:WaitForChild("Humanoid", 10) :: Humanoid?
	local root = char:WaitForChild("HumanoidRootPart", 10) :: BasePart?
	if not hum or not root then
		return
	end
	local anim = CritterAnim.new(char)
	if not anim then
		return
	end
	current = anim
	local species = char:GetAttribute("Species") :: string
	-- Camera pivot nudge per species (eye height in the parked first person). Stored on the Humanoid so the
	-- hit shake (FeedbackController) settles back to it instead of zero.
	local eyeY = (Critters.CameraOffsetY :: any)[species] or 0.3
	hum:SetAttribute("BaseCameraOffsetY", eyeY)
	hum.CameraOffset = Vector3.new(0, eyeY, 0)

	local head = char:FindFirstChild("Head") :: BasePart?
	local tail = char:FindFirstChild("Tail") :: BasePart?
	local tailBones: { Bone } = {}
	for _, d in char:GetDescendants() do
		if d:IsA("Bone") and (d.Name == "Tail3" or d.Name == "Tail4") then
			table.insert(tailBones, d)
		end
	end
	local fadeCfg = (Critters.TailFade :: any)[species] or { radius = 1, alpha = 0.6 }
	local fade = 0
	local stillFor = 0
	local nextBlink = os.clock() + BLINK_MIN
	local lastState = ""

	table.insert(conns, hum.StateChanged:Connect(function(_, new)
		if new == Enum.HumanoidStateType.Jumping then
			anim:play("jump", 0.05, false)
		elseif new == Enum.HumanoidStateType.Landed then
			anim:stop("jump", 0.05)
			anim:play("land", 0.05, false)
		end
	end))

	table.insert(conns, RunService.RenderStepped:Connect(function(dt)
		-- KO / recovery (server sets CritterState on the player)
		local state = player:GetAttribute("CritterState")
		if state ~= lastState then
			if state == "KO" then
				local t = anim:play("ko", 0.1, false)
				anim:play("face_dizzy", 0.1, true)
				if t then
					t.Stopped:Once(function()
						if player:GetAttribute("CritterState") == "KO" then
							anim:play("ko_loop", 0.1, true)
						end
					end)
				end
			elseif lastState == "KO" then
				anim:stop("ko", 0.1)
				anim:stop("ko_loop", 0.1)
				anim:stop("face_dizzy", 0.2)
				anim:play("get_up", 0.1, false)
			end
			lastState = if type(state) == "string" then state else ""
		end

		-- locomotion
		if state ~= "KO" then
			local v = root.AssemblyLinearVelocity
			local speed = Vector3.new(v.X, 0, v.Z).Magnitude
			local cap = player:GetAttribute("CarryCapacity")
			local w = player:GetAttribute("CarryWeight")
			local fill = if type(w) == "number" and w > 0 then w / math.max(if type(cap) == "number" then cap else 6, 1) else 0
			local st = hum:GetState()
			local clip = CritterAnim.pickLoco(speed, fill, st == Enum.HumanoidStateType.Swimming,
				st == Enum.HumanoidStateType.Freefall, player:GetAttribute("Sneaking") == true)
			local riding = player:GetAttribute("RideId")
			if type(riding) == "string" and riding ~= "" then
				-- owner 2026-12-08: sitting in your car (RideService welds the car under the root)
				stillFor = 0
				anim:setLoco("ride_sit")
			else
				stillFor = if clip == "idle" then stillFor + dt else 0
				if clip == "idle" and stillFor > FIDGET_EVERY then
					stillFor = 0
					anim:play("idle2", 0.3, false)
				end
				anim:setLoco(clip, speed)
			end
		end

		-- blinks
		if os.clock() >= nextBlink then
			nextBlink = os.clock() + BLINK_MIN + math.random() * (BLINK_MAX - BLINK_MIN)
			if not anim.face then
				anim:play("face_blink", 0.05, false)
			end
		end

		-- tail fade for this camera only
		if tail and head and #tailBones > 0 then
			local cam = Workspace.CurrentCamera
			local want = 0
			if cam then
				local camPos = cam.CFrame.Position
				local headPos = head.Position
				for _, b in tailBones do
					local d, t = distToSegment(b.WorldPosition, camPos, headPos)
					if t > 0.05 and t < 0.98 and d < fadeCfg.radius then
						want = math.max(want, fadeCfg.alpha * (1 - d / fadeCfg.radius) ^ 0.5)
					end
				end
			end
			fade += math.clamp(want - fade, -FADE_SPEED * dt, FADE_SPEED * dt)
			-- the zoom-to-first-person modifier (Roblox camera) still wins when it is larger
			tail.LocalTransparencyModifier = math.max(fade, head.LocalTransparencyModifier)
		end
	end))
end

function CritterController.play(clip: string, looped: boolean?): AnimationTrack?
	return if current then current:play(clip, 0.1, looped) else nil
end

function CritterController.stop(clip: string)
	if current then
		current:stop(clip)
	end
end

function CritterController.init()
	player.CharacterAdded:Connect(setup)
	player.CharacterRemoving:Connect(function()
		disconnect()
	end)
	if player.Character then
		task.spawn(setup, player.Character)
	end
end

return CritterController
