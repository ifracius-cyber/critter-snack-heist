--!strict
-- Critter Snack Heist: reference Luau for the critter animation set (rigger-animator handoff, phase 1).
-- NOT synced by Rojo. Copy the pieces you need into src/ (lead-scripter / ui-gameplay-scripter own the real modules).
--
-- 1) CommandBarPrep  : run once in Studio's command bar after importing each anim_<clip>.fbx in the Animation Editor
--                      (and saving the KeyframeSequence). Strips channels a clip must not own, sets Loop/Priority and
--                      inserts the KeyframeMarkers listed in anim_clips.json.
-- 2) CritterAnimPlayer: runtime wrapper around Animator (never Humanoid:LoadAnimation).

--------------------------------------------------------------------------------------------------- 1. command bar prep
local BODY = {
	LowerTorso = true, UpperTorso = true, Head = true,
	LeftUpperArm = true, LeftLowerArm = true, LeftHand = true, RightUpperArm = true, RightLowerArm = true, RightHand = true,
	LeftUpperLeg = true, LeftLowerLeg = true, LeftFoot = true, RightUpperLeg = true, RightLowerLeg = true, RightFoot = true,
	Tail1 = true, Tail2 = true, Tail3 = true, Tail4 = true,
}
local FACE = { Eye_L = true, Eye_R = true, Lid_L = true, Lid_R = true, Brow_L = true, Brow_R = true, Mouth_L = true, Mouth_R = true }
local UPPER = { UpperTorso = true, Head = true, LeftUpperArm = true, LeftLowerArm = true, LeftHand = true,
	RightUpperArm = true, RightLowerArm = true, RightHand = true }

-- FBX import keys every bone. Poses outside `keep` get Weight 0 (ignored by the Animator, hierarchy preserved),
-- so a face clip never freezes the body and a body clip never fights the face track.
local function stripChannels(seq: KeyframeSequence, keep: { [string]: boolean })
	for _, kf in seq:GetChildren() do
		if kf:IsA("Keyframe") then
			for _, pose in kf:GetDescendants() do
				if pose:IsA("Pose") and not keep[pose.Name] then
					pose.Weight = 0
					pose.CFrame = CFrame.identity
				end
			end
		end
	end
end

local function addMarker(seq: KeyframeSequence, name: string, time: number, value: string)
	local best: Keyframe? = nil
	for _, kf in seq:GetChildren() do
		if kf:IsA("Keyframe") and (best == nil or math.abs(kf.Time - time) < math.abs((best :: Keyframe).Time - time)) then
			best = kf
		end
	end
	if best then
		local m = Instance.new("KeyframeMarker")
		m.Name = name
		m.Value = value
		m.Parent = best
	end
end

export type ClipMeta = { loop: boolean, priority: string, channels: string, mask: string?,
	markers: { { name: string, time: number, value: string } } }

-- usage (command bar): prep(workspace.AnimSaves.anim_paw_swipe, meta, true) ; meta comes from anim_clips.json
local function prep(seq: KeyframeSequence, meta: ClipMeta, upperOnly: boolean?)
	local keep = if meta.channels == "face" then FACE elseif upperOnly then UPPER else BODY
	stripChannels(seq, keep)
	seq.Loop = meta.loop
	seq.Priority = (Enum.AnimationPriority :: any)[meta.priority]
	for _, mk in meta.markers do
		addMarker(seq, mk.name, mk.time, mk.value)
	end
end

------------------------------------------------------------------------------------------- 2. runtime player
-- Every critter (player, bot, Ranger, townsfolk) shares the same rig, so one map of action -> AnimationId serves all.
-- Species variants (anim_<clip>_<species>) override the base id when present.
local CritterAnimPlayer = {}
CritterAnimPlayer.__index = CritterAnimPlayer

export type Player = typeof(setmetatable({} :: {
	animator: Animator, species: string, ids: { [string]: string }, tracks: { [string]: AnimationTrack },
	loco: AnimationTrack?, face: AnimationTrack?,
}, CritterAnimPlayer))

function CritterAnimPlayer.new(model: Model, species: string, ids: { [string]: string }): Player
	-- players / walking NPCs: Humanoid > Animator ; stationary townsfolk: AnimationController > Animator
	local holder = model:FindFirstChildOfClass("Humanoid") or model:FindFirstChildOfClass("AnimationController")
	assert(holder, "critter needs a Humanoid or AnimationController")
	local animator = holder:FindFirstChildOfClass("Animator") or Instance.new("Animator", holder)
	return setmetatable({ animator = animator :: Animator, species = species, ids = ids, tracks = {} }, CritterAnimPlayer)
end

function CritterAnimPlayer.track(self: Player, clip: string): AnimationTrack
	local t = self.tracks[clip]
	if t then return t end
	local id = self.ids[clip .. "_" .. self.species] or self.ids[clip]
	assert(id, "no animation id for " .. clip)
	local a = Instance.new("Animation")
	a.AnimationId = id
	t = self.animator:LoadAnimation(a)
	self.tracks[clip] = t
	return t
end

-- one-shot or looping action; returns the track so callers can hook markers
function CritterAnimPlayer.play(self: Player, clip: string, fade: number?, speed: number?): AnimationTrack
	local t = self:track(clip)
	t:Play(fade or 0.12, 1, speed or 1)
	return t
end

-- locomotion layer: only one at a time (idle / walk / run / sneak / carry_* / swim / fall / ride_sit / sit)
function CritterAnimPlayer.setLoco(self: Player, clip: string, speed: number?)
	local t = self:track(clip)
	if self.loco ~= t then
		if self.loco then self.loco:Stop(0.2) end
		t:Play(0.2)
		self.loco = t
	end
	t:AdjustSpeed(speed or 1)
end

-- face layer: face_* clips only own face bones (after prep), so they sit on top of everything
function CritterAnimPlayer.setFace(self: Player, clip: string)
	local t = self:track(clip)
	if self.face == t then return end
	if self.face then self.face:Stop(0.1) end
	t:Play(0.1)
	self.face = t
end

-- example: Paw Swipe with gameplay on the HitFrame marker (server still validates the hit)
function CritterAnimPlayer.pawSwipe(self: Player, onHit: () -> ())
	local t = self:play("paw_swipe", 0.05)
	local c: RBXScriptConnection
	c = t:GetMarkerReachedSignal("HitFrame"):Connect(function()
		c:Disconnect()
		onHit()
	end)
end

-- carry speed: heavier bag -> slower stride. walkSpeed is the Humanoid speed, load01 = bag fill 0..1
function CritterAnimPlayer.carryLoco(self: Player, walkSpeed: number, load01: number)
	if walkSpeed < 0.5 then
		self:setLoco("carry_idle")
	elseif walkSpeed > 18 then
		self:setLoco("carry_run", walkSpeed / 22)
	elseif load01 > 0.66 then
		self:setLoco("carry_walk_heavy", walkSpeed / 9)
	else
		self:setLoco("carry_walk", walkSpeed / 11)
	end
end

return { prep = prep, CritterAnimPlayer = CritterAnimPlayer }
