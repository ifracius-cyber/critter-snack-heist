--!strict
-- VfxController: character-powered, attachment-based VFX (PLAYBOOK §5 owner decision 2026-12-06).
-- No clouds: the critter / Ranger channels the power itself (paws, eyes, back, tail, rune at the feet).
-- Cosmetic only. Reads server attributes (PowerLevel, RangerBadge, Team); never writes game state.
--
-- Entry points
--   VfxController.play(effect, position, userId)   -- NotifyEffect ids (server Util.effect) + client ids
--   VfxController.beginCharge(userId, power) -> handle   /  VfxController.endCharge(handle)
--   VfxController.tierColor(userId) -> Color3
--
-- Runtime instances (all client-local, never replicated):
--   <Character>.<Part>.Vfx_<Slot> (Attachment)          slots: PawL PawR FootL FootR Feet Eyes Back Tail Ground
--     <Preset> (ParticleEmitter, pooled per character + slot + preset, Rate 0 until a stream runs)
--     VfxTrail (Trail, Attachment0 = Vfx_<Slot>, Attachment1 = Vfx_<Slot>_T)
--   <Part>.Vfx_<Slot>_T (Attachment, trail second point)
--   <Character>.VfxHighlight (Highlight, Enabled only during a pulse)
--   workspace.Terrain.VfxWorld_<n> (Attachment pool, max 24) -> <Preset> (ParticleEmitter)
--
-- Tint: Power Level tier of the effect's player (SPEC §4.9: 1-3 gray, 4-6 blue, 7-9 purple, 10-11 gold).
-- Reduced motion (LocalReducedMotion): counts and rates halved, motion presets (spark crackle, star burst)
-- skipped, rune ring static, no FOV punch, Highlight outline only. Nothing ever strobes.

local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)

local player = Players.LocalPlayer
local create = UiTheme.create

local VfxController = {}

------------------------------------------------------------------ config
local function asset(id: number): string
	return "rbxassetid://" .. tostring(id)
end

-- assets/asset_ids.json -> vfx_images
local TEXTURES: { [string]: string } = {
	charge_swirl = asset(108812583113751),
	charge_swirl_color = asset(108176187454780),
	energy_ring = asset(120746375546182),
	energy_ring_color = asset(90990917910098),
	energy_wisp = asset(98600496800343),
	energy_wisp_color = asset(93912751325421),
	paw_print_fade = asset(105900857013356),
	paw_print_fade_color = asset(121956884002130),
	rune_circle_spin = asset(78767106415084),
	rune_circle_spin_color = asset(123344272196499),
	spark_crackle = asset(125088938802363),
	spark_crackle_color = asset(99717550386879),
	sparkle_motes = asset(96449160776776),
	sparkle_motes_color = asset(93663108145244),
	star_burst = asset(72502814392179),
	star_burst_color = asset(94491411878063),
	glow_soft = asset(84673126577768),
	paw_print = asset(87986455541762),
	rune_circle = asset(107072367931192),
	streak = asset(119163300239890),
}

local TIER_COLORS: { Color3 } = {
	Color3.fromHex("9AA3AD"), -- Common gray  (Power 1-3)
	Color3.fromHex("2F8CFF"), -- Rare blue    (4-6)
	Color3.fromHex("A04BFF"), -- Epic purple  (7-9)
	Color3.fromHex("FFC21A"), -- Legendary gold (10-11)
}
local ALERT_COLOR = Color3.fromRGB(255, 140, 50)
local WHITE = Color3.new(1, 1, 1)

export type Preset = {
	texture: string,
	flipbook: boolean,
	loop: boolean,
	lifetime: NumberRange,
	size: NumberSequence,
	speed: NumberRange,
	spread: Vector2,
	accel: Vector3,
	drag: number,
	orientation: Enum.ParticleOrientation,
	emitDir: Enum.NormalId,
	rotation: NumberRange,
	rotSpeed: NumberRange,
	locked: boolean,
	transparency: NumberSequence,
	brightness: number,
	lightEmission: number,
	zOffset: number,
	motion: boolean, -- skipped entirely under reduced motion
}

local PRESET_DEFAULTS: { [string]: any } = {
	flipbook = true,
	loop = false,
	lifetime = NumberRange.new(0.55, 0.6),
	size = NumberSequence.new(1.5),
	speed = NumberRange.new(0),
	spread = Vector2.new(0, 0),
	accel = Vector3.zero,
	drag = 0,
	orientation = Enum.ParticleOrientation.FacingCamera,
	emitDir = Enum.NormalId.Top,
	rotation = NumberRange.new(0),
	rotSpeed = NumberRange.new(0),
	locked = false,
	transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(0.8, 0.1),
		NumberSequenceKeypoint.new(1, 1),
	}),
	brightness = 2.5,
	lightEmission = 0.8,
	zOffset = 0.75,
	motion = false,
}

local function preset(t: { [string]: any }): Preset
	local out: { [string]: any } = table.clone(PRESET_DEFAULTS)
	for k, v in t do
		out[k] = v
	end
	return (out :: any) :: Preset
end

local function grow(a: number, b: number): NumberSequence
	return NumberSequence.new({ NumberSequenceKeypoint.new(0, a), NumberSequenceKeypoint.new(1, b) })
end

local FLAT = Enum.ParticleOrientation.VelocityPerpendicular
local GROUND_SPEED = NumberRange.new(0.01) -- tiny upward velocity so VelocityPerpendicular lies flat

VfxController.Presets = {
	swirl = preset({ texture = "charge_swirl", lifetime = NumberRange.new(0.6), size = grow(2, 2.6), locked = true }),
	motes = preset({
		texture = "sparkle_motes",
		loop = true,
		lifetime = NumberRange.new(0.8, 1.2),
		size = grow(0.7, 0.3),
		speed = NumberRange.new(1.5, 3),
		spread = Vector2.new(35, 35),
		accel = Vector3.new(0, 2, 0),
		drag = 1,
	}),
	star = preset({ texture = "star_burst", lifetime = NumberRange.new(0.55), size = grow(2.4, 3), motion = true }),
	star_color = preset({ texture = "star_burst_color", lifetime = NumberRange.new(0.6), size = grow(4, 5), motion = true }),
	ring = preset({ texture = "energy_ring", lifetime = NumberRange.new(0.5), size = grow(1.2, 4) }),
	ring_flat = preset({
		texture = "energy_ring",
		lifetime = NumberRange.new(0.55),
		size = grow(2, 6),
		orientation = FLAT,
		speed = GROUND_SPEED,
		zOffset = 0,
	}),
	rune_spin = preset({
		texture = "rune_circle_spin",
		loop = true,
		lifetime = NumberRange.new(0.7),
		size = NumberSequence.new(4.5),
		orientation = FLAT,
		speed = GROUND_SPEED,
		locked = true,
		zOffset = 0,
		transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.2, 0.15),
			NumberSequenceKeypoint.new(0.8, 0.15),
			NumberSequenceKeypoint.new(1, 1),
		}),
	}),
	rune_static = preset({
		texture = "rune_circle",
		flipbook = false,
		lifetime = NumberRange.new(0.7),
		size = NumberSequence.new(4.5),
		orientation = FLAT,
		speed = GROUND_SPEED,
		locked = true,
		zOffset = 0,
		transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.25, 0.25),
			NumberSequenceKeypoint.new(0.75, 0.25),
			NumberSequenceKeypoint.new(1, 1),
		}),
	}),
	paw_trail = preset({
		texture = "paw_print_fade",
		lifetime = NumberRange.new(0.9),
		size = NumberSequence.new(1.1),
		orientation = FLAT,
		speed = GROUND_SPEED,
		zOffset = 0,
	}),
	wisp = preset({
		texture = "energy_wisp",
		loop = true,
		lifetime = NumberRange.new(0.6, 0.8),
		size = NumberSequence.new(1.2),
		speed = NumberRange.new(0.5, 1),
		spread = Vector2.new(20, 20),
		locked = true,
	}),
	crackle = preset({
		texture = "spark_crackle",
		loop = true,
		lifetime = NumberRange.new(0.25, 0.4),
		size = NumberSequence.new(1.2, 1.8),
		speed = NumberRange.new(0.5),
		spread = Vector2.new(180, 180),
		locked = true,
		motion = true,
	}),
	glow = preset({
		texture = "glow_soft",
		flipbook = false,
		lifetime = NumberRange.new(0.4),
		size = NumberSequence.new(1.1),
		locked = true,
		brightness = 3,
		transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.3, 0.25),
			NumberSequenceKeypoint.new(1, 1),
		}),
	}),
}
local Presets: { [string]: Preset } = VfxController.Presets

-- Reduced motion swaps (README: keep the rune ring static).
local REDUCED_SWAP: { [string]: string } = { rune_spin = "rune_static", star_color = "ring" }

export type Slot = "PawL" | "PawR" | "FootL" | "FootR" | "Feet" | "Eyes" | "Back" | "Tail" | "Ground"

-- kind: "burst" (Emit count) | "stream" (Rate for duration; duration nil = until endCharge)
--       | "trail" (enable a streak Trail on the slot) | "highlight" (outline pulse) | "fov" (local player only)
export type Step = {
	kind: string,
	preset: string?,
	slot: Slot?,
	count: number?,
	rate: number?,
	duration: number?,
	delay: number?,
	world: boolean?, -- always at the payload position, even if the character is found
	amount: number?, -- fov
}
export type EffectDef = { steps: { Step }, tint: string? } -- tint: "Tier" (default) | "Alert" | "White"

local function burst(p: string, slot: Slot, count: number, delay: number?): Step
	return { kind = "burst", preset = p, slot = slot, count = count, delay = delay }
end
local function stream(p: string, slot: Slot, rate: number, duration: number?, delay: number?): Step
	return { kind = "stream", preset = p, slot = slot, rate = rate, duration = duration, delay = delay }
end
local function trail(slot: Slot, duration: number, delay: number?): Step
	return { kind = "trail", slot = slot, duration = duration, delay = delay }
end
local function worldBurst(p: string, count: number, delay: number?): Step
	return { kind = "burst", preset = p, count = count, delay = delay, world = true }
end

-- Dash timings from Shared/Constants (fallbacks if the module is missing).
local DASH_WINDUP, DASH_TIME = 0.25, 0.35
do
	local shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared", 10)
	local mod = shared and shared:FindFirstChild("Constants")
	if mod and mod:IsA("ModuleScript") then
		local ok, c: any = pcall(require, mod)
		if ok and type(c) == "table" then
			DASH_WINDUP = if type(c.DASH_WINDUP) == "number" then c.DASH_WINDUP else DASH_WINDUP
			DASH_TIME = if type(c.DASH_TIME) == "number" then c.DASH_TIME else DASH_TIME
		end
	end
end

-- Effect ids: every server Util.effect id (CombatService, EconomyService, PickupService, RaidService,
-- RangerService, RoleService, TravelService, ZoneService, CritterService) plus client-only ids.
local EFFECTS: { [string]: EffectDef } = {
	-- Powers (PawSwipe / ChargeDash / EnergyBolt)
	paw_swipe = { steps = { trail("PawR", 0.22), burst("wisp", "PawR", 4), burst("ring", "PawR", 1, 0.08) } },
	dash_windup = {
		steps = {
			burst("rune_spin", "Ground", 1),
			burst("swirl", "Feet", 1),
			stream("motes", "Feet", 32, DASH_WINDUP),
			burst("ring_flat", "Ground", 1, DASH_WINDUP),
			trail("Back", DASH_TIME + 0.15, DASH_WINDUP),
			stream("paw_trail", "Ground", 18, DASH_TIME + 0.25, DASH_WINDUP),
		},
	},
	energy_bolt = {
		steps = { trail("PawR", 0.2), burst("ring", "PawR", 1), burst("star", "PawR", 1), burst("wisp", "PawR", 3) },
	},
	bolt_fizzle = { steps = { worldBurst("ring", 1), worldBurst("motes", 6) } },
	gadget = { steps = { burst("star", "PawR", 1), burst("motes", "PawR", 6), burst("ring", "PawR", 1) } },
	-- Hold-up (HoldUpService): the charged paw glow "aims" at a townsfolk; no projectile, no damage.
	holdup = { steps = { burst("ring", "PawR", 1), burst("star", "PawR", 1), burst("motes", "PawR", 6) } },
	ko_dizzy = { steps = { burst("star", "Eyes", 1), stream("motes", "Eyes", 10, 3) } },
	-- Critter / economy
	hibernate = { steps = { stream("glow", "Back", 6, 1.5), stream("motes", "Back", 8, 1.5) } },
	snack_grab = {
		steps = {
			burst("crackle", "Back", 3),
			burst("crackle", "PawL", 2),
			burst("crackle", "PawR", 2),
			burst("star", "PawR", 1),
			burst("motes", "PawR", 6),
			{ kind = "fov", amount = 6 },
		},
	},
	boop = { steps = { worldBurst("star", 1), worldBurst("ring", 1) } },
	bandana_up = { steps = { burst("wisp", "Eyes", 4), burst("star", "Eyes", 1) } },
	bandana_down = { steps = { burst("motes", "Eyes", 6), burst("ring", "Eyes", 1) } },
	-- Hold-to-transform (C7, TransformService): paw + eye glow, a charge ring expanding at the feet, a short
	-- sparkle. No clouds; about 20 particles total.
	transform_bandit = {
		steps = {
			{ kind = "highlight", duration = 0.7 },
			stream("glow", "Eyes", 10, 0.7),
			burst("glow", "PawL", 2),
			burst("glow", "PawR", 2),
			burst("ring_flat", "Ground", 1),
			burst("ring_flat", "Ground", 1, 0.15),
			burst("motes", "Feet", 10),
			burst("star", "Back", 1, 0.2),
		},
	},
	transform_civilian = {
		steps = { stream("glow", "Eyes", 6, 0.4), burst("ring_flat", "Ground", 1), burst("motes", "Feet", 8) },
	},
	role_swap = {
		steps = {
			burst("rune_spin", "Ground", 1),
			stream("motes", "Feet", 30, 0.4),
			burst("star", "Back", 1, 0.35),
			{ kind = "highlight", duration = 0.6 },
		},
	},
	-- Ranger
	net_swing = { steps = { trail("PawR", 0.3), burst("ring", "PawR", 1) } },
	net_wiggle_free = { steps = { burst("crackle", "Back", 3), burst("ring_flat", "Ground", 1), burst("motes", "Back", 8) } },
	bubble_shot = { steps = { burst("ring", "PawR", 1), burst("wisp", "PawR", 3) } },
	bubble_hit = { steps = { worldBurst("ring", 1), worldBurst("motes", 8) } },
	bubble_pop = { steps = { worldBurst("star", 1), worldBurst("motes", 6) } },
	whistle = { steps = { burst("ring", "Eyes", 1), burst("ring", "Eyes", 1, 0.25), burst("motes", "Eyes", 6) } },
	-- World / travel
	swim_splash = { steps = { worldBurst("ring", 2), worldBurst("motes", 14) }, tint = "White" },   -- BoundaryService swim-out
	loot_washed_ashore = { steps = { worldBurst("star", 1), worldBurst("motes", 8), worldBurst("ring", 1) } },
	tunnel_banked = {
		steps = { worldBurst("star_color", 1), worldBurst("ring_flat", 1), worldBurst("ring", 1, 0.1), worldBurst("motes", 16) },
	},
	alarm_squeak = { tint = "Alert", steps = { worldBurst("ring", 1), worldBurst("crackle", 2) } },
	-- Client-only ids
	hit_pop = { steps = { worldBurst("ring", 1), worldBurst("star", 1) } },
	power_milestone = {
		steps = {
			{ kind = "highlight", duration = 1.4 },
			stream("glow", "Eyes", 10, 1.4),
			burst("ring_flat", "Ground", 1),
			stream("motes", "Feet", 20, 0.8),
		},
	},
	power_milestone_tier = { -- crossed into a new glow tier (4, 7, 10)
		steps = {
			{ kind = "highlight", duration = 1.8 },
			stream("glow", "Eyes", 10, 1.8),
			burst("rune_spin", "Ground", 1),
			burst("ring_flat", "Ground", 1, 0.3),
			stream("motes", "Feet", 26, 1.2),
			burst("star", "Back", 1, 0.4),
		},
	},
	fallback = { steps = { worldBurst("ring", 1) } },
}
VfxController.Effects = EFFECTS

-- Looping charge-up (local player: while holding EnergyBolt, during the ChargeDash windup).
local CHARGES: { [string]: { Step } } = {
	EnergyBolt = {
		stream("rune_spin", "Ground", 1.5),
		stream("motes", "Feet", 18),
		stream("swirl", "PawR", 1.7),
		stream("glow", "PawR", 6),
	},
	ChargeDash = {
		stream("rune_spin", "Ground", 1.5),
		stream("motes", "Feet", 24),
		stream("swirl", "Feet", 1.7),
	},
	-- Hold-to-transform (C7): rune at the feet, rising motes, glowing paws while the hold fills.
	Transform = {
		stream("rune_spin", "Ground", 1.5),
		stream("motes", "Feet", 16),
		stream("glow", "PawL", 5),
		stream("glow", "PawR", 5),
	},
}
VfxController.Charges = CHARGES

-- Slot -> candidate parts (R15, R6, custom critter names) and rig attachments to copy the pose from.
type SlotDef = { parts: { string }, rigAttachments: { string }, offset: CFrame }
local SLOTS: { [string]: SlotDef } = {
	PawL = { parts = { "LeftHand", "LeftFrontPaw", "LeftLowerArm", "Left Arm" }, rigAttachments = { "LeftGripAttachment" }, offset = CFrame.new(0, -0.4, 0) },
	PawR = { parts = { "RightHand", "RightFrontPaw", "RightLowerArm", "Right Arm" }, rigAttachments = { "RightGripAttachment" }, offset = CFrame.new(0, -0.4, 0) },
	FootL = { parts = { "LeftFoot", "LeftBackPaw", "LeftLowerLeg", "Left Leg" }, rigAttachments = { "LeftFootAttachment" }, offset = CFrame.new(0, -0.5, 0) },
	FootR = { parts = { "RightFoot", "RightBackPaw", "RightLowerLeg", "Right Leg" }, rigAttachments = { "RightFootAttachment" }, offset = CFrame.new(0, -0.5, 0) },
	Eyes = { parts = { "Head" }, rigAttachments = { "FaceFrontAttachment" }, offset = CFrame.new(0, 0.1, -0.5) },
	Back = { parts = { "UpperTorso", "Torso" }, rigAttachments = { "BodyBackAttachment" }, offset = CFrame.new(0, 0, 0.5) },
	Tail = { parts = { "Tail", "LowerTorso", "Torso" }, rigAttachments = { "TailAttachment", "WaistBackAttachment" }, offset = CFrame.new(0, -0.3, 0.5) },
	-- Feet / Ground hang off the root part (computed in slotAttachment).
}

------------------------------------------------------------------ state
type CharCache = {
	slots: { [string]: Attachment },
	emitters: { [string]: ParticleEmitter },
	trails: { [string]: Trail },
	highlight: Highlight?,
	highlightToken: number,
}
local charCache: { [Model]: CharCache } = setmetatable({}, { __mode = "k" }) :: any

type WorldAnchor = { att: Attachment, emitters: { [string]: ParticleEmitter }, freeAt: number }
local WORLD_POOL_MAX = 24
local worldPool: { WorldAnchor } = {}

local streamUntil: { [Instance]: number } = setmetatable({}, { __mode = "k" }) :: any
local trailUntil: { [Instance]: number } = setmetatable({}, { __mode = "k" }) :: any

type ChargeHandle = { emitters: { ParticleEmitter }, active: boolean }
local charges: { [number]: ChargeHandle } = {}
local nextChargeId = 0

local warnedUnknown: { [string]: boolean } = {}

------------------------------------------------------------------ helpers
local function reduced(): boolean
	return UiTheme.isReducedMotion()
end

local function tierOfLevel(level: number): number
	if level >= 10 then
		return 4
	elseif level >= 7 then
		return 3
	elseif level >= 4 then
		return 2
	end
	return 1
end
VfxController.tierOfLevel = tierOfLevel

local function levelOf(plr: Player): number
	local attrName = if plr:GetAttribute("Team") == "Ranger" and plr:GetAttribute("RangerBadge") ~= nil
		then "RangerBadge"
		else "PowerLevel"
	return tonumber(plr:GetAttribute(attrName)) or 1
end

function VfxController.tierColor(userId: number): Color3
	local plr = if userId ~= 0 then Players:GetPlayerByUserId(userId) else nil
	if not plr then
		return TIER_COLORS[1]
	end
	return TIER_COLORS[tierOfLevel(levelOf(plr))]
end

local function rootOf(char: Model): BasePart?
	local r = char:FindFirstChild("HumanoidRootPart")
	if r and r:IsA("BasePart") then
		return r
	end
	return char.PrimaryPart
end

local function cacheOf(char: Model): CharCache
	local c = charCache[char]
	if not c then
		c = { slots = {}, emitters = {}, trails = {}, highlight = nil, highlightToken = 0 }
		charCache[char] = c
		char.Destroying:Connect(function()
			charCache[char] = nil
		end)
	end
	return c
end

local function findPart(char: Model, names: { string }): BasePart?
	for _, n in names do
		local p = char:FindFirstChild(n)
		if p and p:IsA("BasePart") then
			return p
		end
	end
	return nil
end

local function slotAttachment(char: Model, slot: string): Attachment?
	local cache = cacheOf(char)
	local existing = cache.slots[slot]
	if existing and existing.Parent then
		return existing
	end
	local root = rootOf(char)
	if not root then
		return nil
	end
	local part: BasePart = root
	local cf = CFrame.identity
	if slot == "Ground" or slot == "Feet" then
		local hum = char:FindFirstChildOfClass("Humanoid")
		local legs = if hum and hum.RigType == Enum.HumanoidRigType.R6 then 2 elseif hum then hum.HipHeight else 2
		local groundY = -(root.Size.Y / 2 + legs) + 0.15
		cf = CFrame.new(0, if slot == "Ground" then groundY else groundY + 0.6, 0)
	else
		local def = SLOTS[slot]
		if not def then
			return nil
		end
		local p = findPart(char, def.parts)
		if p then
			part = p
			local rig: Attachment? = nil
			for _, an in def.rigAttachments do
				local a = p:FindFirstChild(an)
				if a and a:IsA("Attachment") then
					rig = a
					break
				end
			end
			cf = if rig then rig.CFrame else def.offset
		else
			-- Missing limb (simple critter rig): approximate from the root.
			local fallback: { [string]: CFrame } = {
				PawL = CFrame.new(-0.6, -0.4, -0.5),
				PawR = CFrame.new(0.6, -0.4, -0.5),
				FootL = CFrame.new(-0.4, -1.2, 0),
				FootR = CFrame.new(0.4, -1.2, 0),
				Eyes = CFrame.new(0, 1.2, -0.5),
				Back = CFrame.new(0, 0.4, 0.6),
				Tail = CFrame.new(0, -0.4, 0.8),
			}
			cf = fallback[slot] or CFrame.identity
		end
	end
	local att: Attachment = create("Attachment", { Name = "Vfx_" .. slot, CFrame = cf, Parent = part })
	cache.slots[slot] = att
	return att
end

local function applyPreset(e: ParticleEmitter, p: Preset)
	e.Texture = TEXTURES[p.texture] or ""
	if p.flipbook then
		e.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid4x4
		e.FlipbookMode = if p.loop then Enum.ParticleFlipbookMode.Loop else Enum.ParticleFlipbookMode.OneShot
		e.FlipbookFramerate = NumberRange.new(24, 30)
		e.FlipbookStartRandom = p.loop
	else
		e.FlipbookLayout = Enum.ParticleFlipbookLayout.None
	end
	e.Lifetime = p.lifetime
	e.Size = p.size
	e.Speed = p.speed
	e.SpreadAngle = p.spread
	e.Acceleration = p.accel
	e.Drag = p.drag
	e.Orientation = p.orientation
	e.EmissionDirection = p.emitDir
	e.Rotation = p.rotation
	e.RotSpeed = p.rotSpeed
	e.LockedToPart = p.locked
	e.Transparency = p.transparency
	e.Brightness = p.brightness
	e.LightEmission = p.lightEmission
	e.LightInfluence = 0
	e.ZOffset = p.zOffset
	e.Rate = 0
	e.Enabled = true
end

-- Pooled emitter: one per (store, key), built from the preset the first time, reused afterwards.
local function getEmitter(
	store: { [string]: ParticleEmitter },
	parent: Attachment,
	key: string,
	presetName: string
): ParticleEmitter?
	local p = Presets[presetName]
	if not p then
		return nil
	end
	local e = store[key]
	if e and e.Parent == parent then
		return e
	end
	local new: ParticleEmitter = create("ParticleEmitter", { Name = presetName })
	applyPreset(new, p)
	new.Parent = parent
	store[key] = new
	return new
end

local function acquireWorld(pos: Vector3, hold: number): WorldAnchor?
	local now = os.clock()
	local pick: WorldAnchor? = nil
	for _, a in worldPool do
		if a.freeAt <= now and a.att.Parent then
			pick = a
			break
		end
	end
	if not pick and #worldPool < WORLD_POOL_MAX then
		local att: Attachment = create("Attachment", {
			Name = "VfxWorld_" .. tostring(#worldPool + 1),
			Parent = workspace.Terrain,
		})
		pick = { att = att, emitters = {}, freeAt = 0 }
		table.insert(worldPool, pick :: WorldAnchor)
	end
	if not pick then
		-- Pool exhausted: recycle the anchor that frees up first.
		for _, a in worldPool do
			if a.att.Parent and (pick == nil or a.freeAt < (pick :: WorldAnchor).freeAt) then
				pick = a
			end
		end
	end
	if not pick then
		return nil
	end
	pick.att.WorldPosition = pos
	pick.freeAt = now + hold
	return pick
end

local function scaledCount(n: number): number
	if reduced() then
		return math.max(1, math.floor(n / 2))
	end
	return math.clamp(math.floor(n), 1, 40)
end

local function resolvePreset(name: string): (string?, Preset?)
	local n = name
	if reduced() then
		n = REDUCED_SWAP[n] or n
	end
	local p = Presets[n]
	if not p then
		return nil, nil
	end
	if p.motion and reduced() then
		return nil, nil
	end
	return n, p
end

local function startStream(e: ParticleEmitter, rate: number, duration: number?)
	local r = if reduced() then rate / 2 else rate
	e.Rate = math.min(r, 40)
	if duration == nil then
		streamUntil[e] = math.huge
		return
	end
	local untilAt = os.clock() + duration
	streamUntil[e] = math.max(streamUntil[e] or 0, untilAt)
	task.delay(duration, function()
		if e.Parent and os.clock() >= (streamUntil[e] or 0) - 0.02 then
			e.Rate = 0
		end
	end)
end

local function getTrail(char: Model, slot: string, color: Color3): Trail?
	local cache = cacheOf(char)
	local a0 = slotAttachment(char, slot)
	if not a0 then
		return nil
	end
	local tr = cache.trails[slot]
	if not (tr and tr.Parent) then
		local part = a0.Parent :: Instance
		local width = if slot == "Back" then 0.8 else 0.4
		local a1: Attachment = create("Attachment", {
			Name = "Vfx_" .. slot .. "_T",
			CFrame = a0.CFrame * CFrame.new(0, -width, 0),
			Parent = part,
		})
		tr = create("Trail", {
			Name = "VfxTrail",
			Attachment0 = a0,
			Attachment1 = a1,
			Texture = TEXTURES.streak,
			TextureMode = Enum.TextureMode.Stretch,
			LightInfluence = 0,
			LightEmission = 0.8,
			Brightness = 2,
			FaceCamera = true,
			Lifetime = 0.25,
			MinLength = 0.05,
			Transparency = NumberSequence.new(0, 1),
			WidthScale = NumberSequence.new(1, 0.2),
			Enabled = false,
			Parent = part,
		})
		cache.trails[slot] = tr :: Trail
	end
	local t = tr :: Trail
	t.Color = ColorSequence.new(color:Lerp(WHITE, 0.35), color)
	return t
end

local function pulseHighlight(char: Model, color: Color3, duration: number)
	local cache = cacheOf(char)
	local h = cache.highlight
	if not (h and h.Parent) then
		h = create("Highlight", {
			Name = "VfxHighlight",
			Adornee = char,
			DepthMode = Enum.HighlightDepthMode.Occluded,
			FillTransparency = 1,
			OutlineTransparency = 1,
			Enabled = false,
			Parent = char,
		})
		cache.highlight = h
	end
	local hl = h :: Highlight
	cache.highlightToken += 1
	local token = cache.highlightToken
	local rm = reduced()
	hl.FillColor = color
	hl.OutlineColor = color:Lerp(WHITE, 0.3)
	hl.Enabled = true
	-- One slow rise and fall (never a repeated flash). Reduced motion: outline only.
	local rise = TweenInfo.new(if rm then 0.4 else 0.25, Enum.EasingStyle.Sine)
	TweenService:Create(hl, rise, {
		OutlineTransparency = 0.15,
		FillTransparency = if rm then 1 else 0.75,
	}):Play()
	task.delay(math.max(0.3, duration - 0.6), function()
		if cache.highlightToken ~= token or not hl.Parent then
			return
		end
		local fall = TweenService:Create(hl, TweenInfo.new(0.6, Enum.EasingStyle.Sine), {
			OutlineTransparency = 1,
			FillTransparency = 1,
		})
		fall.Completed:Connect(function()
			if cache.highlightToken == token then
				hl.Enabled = false
			end
		end)
		fall:Play()
	end)
end

local fovToken = 0
local function fovPunch(amount: number)
	if reduced() then
		return
	end
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	fovToken += 1
	local token = fovToken
	local base = cam:GetAttribute("LocalBaseFov")
	if type(base) ~= "number" then
		base = cam.FieldOfView
		cam:SetAttribute("LocalBaseFov", base)
	end
	local b = base :: number
	local up = TweenService:Create(cam, TweenInfo.new(0.07, Enum.EasingStyle.Quad), { FieldOfView = b + math.min(amount, 8) })
	up.Completed:Connect(function()
		if fovToken ~= token then
			return
		end
		local down = TweenService:Create(cam, TweenInfo.new(0.15, Enum.EasingStyle.Quad), { FieldOfView = b })
		down.Completed:Connect(function()
			if fovToken == token then
				cam:SetAttribute("LocalBaseFov", nil)
			end
		end)
		down:Play()
	end)
	up:Play()
end

------------------------------------------------------------------ playback
-- AI bots have negative userIds; their models live in workspace.RuntimeNpcs (attribute BotUserId).
local function botCharacter(userId: number): Model?
	local folder = workspace:FindFirstChild("RuntimeNpcs")
	if not folder then
		return nil
	end
	for _, m in folder:GetChildren() do
		if m:IsA("Model") and m:GetAttribute("BotUserId") == userId then
			return m
		end
	end
	return nil
end

local function characterFor(userId: number, position: Vector3): Model?
	if userId == 0 then
		return nil
	end
	local plr = if userId > 0 then Players:GetPlayerByUserId(userId) else nil
	local char = if userId < 0 then botCharacter(userId) else (plr and plr.Character)
	if not char or not char.Parent then
		return nil
	end
	local root = rootOf(char)
	-- Stale or teleported (e.g. tunnel): play at the reported position instead.
	if not root or (root.Position - position).Magnitude > 30 then
		return nil
	end
	return char
end

local function runStep(step: Step, char: Model?, position: Vector3, color: Color3, userId: number)
	local kind = step.kind
	if kind == "fov" then
		if userId == player.UserId then
			fovPunch(step.amount or 6)
		end
		return
	elseif kind == "highlight" then
		if char then
			pulseHighlight(char, color, step.duration or 1)
		end
		return
	elseif kind == "trail" then
		if char and step.slot then
			local tr = getTrail(char, step.slot, color)
			if tr then
				local d = step.duration or 0.25
				trailUntil[tr] = math.max(trailUntil[tr] or 0, os.clock() + d)
				tr.Enabled = true
				task.delay(d, function()
					if tr.Parent and os.clock() >= (trailUntil[tr] or 0) - 0.02 then
						tr.Enabled = false
					end
				end)
			end
		end
		return
	end

	local name, p = resolvePreset(step.preset or "")
	if not (name and p) then
		return
	end
	local emitter: ParticleEmitter? = nil
	if char and not step.world and step.slot then
		local att = slotAttachment(char, step.slot)
		if att then
			emitter = getEmitter(cacheOf(char).emitters, att, (step.slot :: string) .. "_" .. name, name)
		end
	end
	if not emitter then
		local life = p.lifetime.Max + (step.duration or 0) + 0.2
		local anchor = acquireWorld(position, life)
		if anchor then
			emitter = getEmitter(anchor.emitters, anchor.att, name, name)
		end
	end
	if not emitter then
		return
	end
	local e = emitter :: ParticleEmitter
	e.Color = ColorSequence.new(color)
	if kind == "burst" then
		e:Emit(scaledCount(step.count or 1))
	elseif kind == "stream" then
		startStream(e, step.rate or 10, step.duration)
	end
end

local function effectColor(def: EffectDef, userId: number): Color3
	if def.tint == "Alert" then
		return ALERT_COLOR
	elseif def.tint == "White" then
		return WHITE
	end
	return VfxController.tierColor(userId)
end

-- Plays a configured effect. Never throws; unknown ids play a small fallback ring.
function VfxController.play(effect: string, position: Vector3, userId: number?)
	if type(effect) ~= "string" or typeof(position) ~= "Vector3" then
		return
	end
	local uid = if type(userId) == "number" then userId else 0
	local def = EFFECTS[effect]
	if not def and string.sub(effect, 1, 7) == "gadget_" then
		def = EFFECTS.gadget
	end
	if not def then
		if not warnedUnknown[effect] then
			warnedUnknown[effect] = true
			warn(("[VfxController] no config for effect '%s', using fallback"):format(effect))
		end
		def = EFFECTS.fallback
	end
	local d = def :: EffectDef
	local char = characterFor(uid, position)
	local color = effectColor(d, uid)
	for _, step in d.steps do
		local delay = step.delay or 0
		if delay > 0 then
			task.delay(delay, function()
				local ok, err = pcall(runStep, step, char, position, color, uid)
				if not ok then
					warn("[VfxController] step failed:", err)
				end
			end)
		else
			local ok, err = pcall(runStep, step, char, position, color, uid)
			if not ok then
				warn("[VfxController] step failed:", err)
			end
		end
	end
end

-- Starts a looping charge-up on a player's character. Returns a handle for endCharge (0 = nothing started).
function VfxController.beginCharge(userId: number, power: string): number
	local steps = CHARGES[power]
	local plr = Players:GetPlayerByUserId(userId)
	local char = plr and plr.Character
	if not (steps and char) then
		return 0
	end
	local color = VfxController.tierColor(userId)
	nextChargeId += 1
	local id = nextChargeId
	local handle: ChargeHandle = { emitters = {}, active = true }
	charges[id] = handle
	for _, step in steps do
		local name, p = resolvePreset(step.preset or "")
		local att = step.slot and slotAttachment(char, step.slot)
		local e = if name and p and att
			then getEmitter(cacheOf(char).emitters, att, (step.slot :: string) .. "_" .. name, name)
			else nil
		if e then
			e.Color = ColorSequence.new(color)
			startStream(e, step.rate or 10, nil)
			table.insert(handle.emitters, e)
		end
	end
	-- Safety: a lost release never leaves a charge running.
	task.delay(4, function()
		VfxController.endCharge(id)
	end)
	return id
end

function VfxController.endCharge(handle: number)
	local h = charges[handle]
	if not h or not h.active then
		return
	end
	h.active = false
	charges[handle] = nil
	for _, e in h.emitters do
		streamUntil[e] = 0
		if e.Parent then
			e.Rate = 0
		end
	end
end

------------------------------------------------------------------ Power Level milestones
local lastLevel: { [Player]: number } = setmetatable({}, { __mode = "k" }) :: any

local function watchPlayer(plr: Player)
	local function check()
		local level = tonumber(plr:GetAttribute("PowerLevel"))
		if not level then
			return
		end
		local prev = lastLevel[plr]
		lastLevel[plr] = level
		if prev == nil or level <= prev then
			return -- first value (load / species switch baseline) or not an increase
		end
		local char = plr.Character
		local root = char and rootOf(char)
		if not root then
			return
		end
		local crossed = tierOfLevel(level) > tierOfLevel(prev)
		VfxController.play(if crossed then "power_milestone_tier" else "power_milestone", root.Position, plr.UserId)
	end
	lastLevel[plr] = tonumber(plr:GetAttribute("PowerLevel"))
	plr:GetAttributeChangedSignal("PowerLevel"):Connect(check)
	-- Species switch rewrites PowerLevel; re-baseline so it never reads as a level-up.
	plr:GetAttributeChangedSignal("Species"):Connect(function()
		lastLevel[plr] = nil
		task.defer(function()
			lastLevel[plr] = tonumber(plr:GetAttribute("PowerLevel"))
		end)
	end)
end

function VfxController.init()
	for _, plr in Players:GetPlayers() do
		watchPlayer(plr)
	end
	Players.PlayerAdded:Connect(watchPlayer)
end

return VfxController
