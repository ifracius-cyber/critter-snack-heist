--!strict
-- CritterAnim: one Animator wrapper for every critter (local player on the client; bots, Rangers and townsfolk on
-- the server). Always Animator:LoadAnimation (never Humanoid:LoadAnimation). One locomotion track at a time, actions
-- on top, one face track on top of everything (ANIM_README §4). Clips that are not uploaded yet are skipped; for
-- locomotion the Roblox default walk/idle ids are the fallback so placeholder rigs keep moving.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Critters = require(ReplicatedStorage.Shared.Config.Critters)

local FALLBACK = {
	idle = "rbxassetid://507766666",
	walk = "rbxassetid://507777826",
	run = "rbxassetid://507767714",
	jump = "rbxassetid://507765000",
	fall = "rbxassetid://507767968",
	swim = "rbxassetid://507784897",
	sit = "rbxassetid://2506281703",
}

local CritterAnim = {}
CritterAnim.__index = CritterAnim

export type Anim = typeof(setmetatable({} :: {
	model: Model,
	species: string?,
	animator: Animator,
	tracks: { [string]: AnimationTrack },
	loco: AnimationTrack?,
	locoName: string?,
	face: AnimationTrack?,
}, CritterAnim))

local function animatorOf(model: Model): Animator?
	local holder: Instance? = model:FindFirstChildOfClass("Humanoid") or model:FindFirstChildOfClass("AnimationController")
	if not holder then
		return nil
	end
	local a = holder:FindFirstChildOfClass("Animator")
	if not a then
		local na = Instance.new("Animator")
		na.Parent = holder
		a = na
	end
	return a
end

function CritterAnim.new(model: Model): Anim?
	local animator = animatorOf(model)
	if not animator then
		return nil
	end
	local sp = model:GetAttribute("Species")
	local self = setmetatable({
		model = model,
		species = if Critters.isSpecies(sp) then sp :: string else nil,
		animator = animator,
		tracks = {},
		loco = nil,
		locoName = nil,
		face = nil,
	}, CritterAnim)
	return self
end

-- True when the model is a Blender critter (has a species template) rather than a placeholder rig.
function CritterAnim.isCritter(model: Model): boolean
	return model:GetAttribute("CritterRig") == true
end

function CritterAnim.track(self: Anim, clip: string): AnimationTrack?
	local t = self.tracks[clip]
	if t then
		return t
	end
	local id = Critters.clipId(clip, self.species)
	if not id then
		id = FALLBACK[clip]   -- not uploaded yet: Roblox default R15 locomotion (same joint names on critters)
	end
	if not id then
		return nil
	end
	local a = Instance.new("Animation")
	a.AnimationId = id
	local ok, res = pcall(function(): AnimationTrack
		return self.animator:LoadAnimation(a)
	end)
	if not ok then
		return nil
	end
	self.tracks[clip] = res
	return res
end

-- Switches the locomotion loop (idle / walk / run / sneak / carry_* / swim / fall ...). speed scales the playback
-- rate against the authored speed when given.
function CritterAnim.setLoco(self: Anim, clip: string, speed: number?, fade: number?)
	if self.locoName ~= clip then
		local t = self:track(clip)
		if not t then
			-- missing variant (e.g. carry_run not uploaded): degrade to walk / idle
			if clip ~= "walk" and clip ~= "idle" then
				local alt = if string.find(clip, "idle") then "idle" else "walk"
				return self:setLoco(alt, speed, fade)
			end
			return
		end
		if self.loco then
			self.loco:Stop(fade or 0.2)
		end
		t.Looped = true
		t:Play(fade or 0.2)
		self.loco, self.locoName = t, clip
	end
	if speed and self.loco then
		local authored = (Critters.AuthoredSpeed :: any)[clip]
		if authored then
			self.loco:AdjustSpeed(math.clamp(speed / authored, 0.5, 2))
		end
	end
end

-- One-shot or looped action on top of locomotion. Returns the track (to listen for markers) or nil.
function CritterAnim.play(self: Anim, clip: string, fade: number?, looped: boolean?): AnimationTrack?
	local t = self:track(clip)
	if not t then
		return nil
	end
	if looped ~= nil then
		t.Looped = looped
	end
	if string.sub(clip, 1, 5) == "face_" then
		if self.face and self.face ~= t then
			self.face:Stop(0.15)
		end
		self.face = t
	end
	t:Play(fade or 0.1)
	return t
end

function CritterAnim.stop(self: Anim, clip: string, fade: number?)
	local t = self.tracks[clip]
	if t and t.IsPlaying then
		t:Stop(fade or 0.2)
	end
	if self.face == t then
		self.face = nil
	end
end

function CritterAnim.isPlaying(self: Anim, clip: string): boolean
	local t = self.tracks[clip]
	return t ~= nil and t.IsPlaying
end

-- Locomotion clip for a moving critter. fill = carried weight / capacity (0 = not carrying).
function CritterAnim.pickLoco(speed: number, fill: number, swimming: boolean?, airborne: boolean?, sneaking: boolean?): string
	if swimming then
		return "swim"
	end
	if airborne then
		return "fall"
	end
	if fill > 0 then
		if speed < 1 then
			return "carry_idle"
		elseif fill > 2 / 3 then
			return "carry_walk_heavy"
		end
		return if speed > 16 then "carry_run" else "carry_walk"
	end
	if speed < 1 then
		return "idle"
	end
	if sneaking then
		return "sneak"
	end
	return if speed > 16 then "run" else "walk"
end

function CritterAnim.destroy(self: Anim)
	for _, t in self.tracks do
		t:Stop(0)
		t:Destroy()
	end
	table.clear(self.tracks)
	self.loco, self.locoName, self.face = nil, nil, nil
end

return CritterAnim
