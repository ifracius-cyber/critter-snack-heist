--!strict
-- UiSounds: every UI sound in one place (click, hover, open, close, success, error).
-- Ids are free Creator Store sounds from the "Daily Sounds" set (synthesized originals, no samples), recorded in
-- Assets/asset_ids.json "ui_sounds". Volume = base * settings.sfxVolume, read from the client-local player
-- attribute LocalSfxVolume (SettingsController mirrors permanent.settings.sfxVolume; default 0.8).
-- Sounds live in SoundService.UiSfx (SoundGroup) and are played with PlayLocalSound semantics (2D, client only).
--
-- SoundService
--   UiSfx (SoundGroup, Volume = sfxVolume)
--     Ui_click / Ui_hover / Ui_open / Ui_close / Ui_success / Ui_error (Sound, SoundGroup = UiSfx)

local Players = game:GetService("Players")
local SoundService = game:GetService("SoundService")

local UiSounds = {}

export type SoundName = "click" | "hover" | "open" | "close" | "success" | "error"

type Def = { id: number, volume: number, speed: number, jitter: number, minGap: number }

-- Base volumes are tuned so a 0.8 sfx setting sits under gameplay audio; hover is barely there.
local DEFS: { [SoundName]: Def } = {
	click = { id = 106623224876186, volume = 0.55, speed = 1.0, jitter = 0.08, minGap = 0.04 },  -- Tiny Click
	hover = { id = 138409154614452, volume = 0.12, speed = 1.35, jitter = 0.05, minGap = 0.07 }, -- Toggle Click, soft + high
	open = { id = 106984966606682, volume = 0.5, speed = 1.0, jitter = 0.04, minGap = 0.15 },    -- Cartoon Pop
	close = { id = 89056149423727, volume = 0.25, speed = 1.6, jitter = 0.04, minGap = 0.15 },   -- Swift Swoosh (sped up)
	success = { id = 130378474223829, volume = 0.6, speed = 1.0, jitter = 0, minGap = 0.3 },     -- Coin Pickup
	error = { id = 91501650514390, volume = 0.3, speed = 1.1, jitter = 0, minGap = 0.3 },        -- Error Buzz
}
UiSounds.Ids = {} :: { [string]: number }
for name, def in DEFS do
	UiSounds.Ids[name] = def.id
end

local DEFAULT_SFX = 0.8
local group: SoundGroup? = nil
local sounds: { [string]: Sound } = {}
local lastAt: { [string]: number } = {}

local function sfxVolume(): number
	local v = Players.LocalPlayer and Players.LocalPlayer:GetAttribute("LocalSfxVolume")
	return if type(v) == "number" then math.clamp(v, 0, 1) else DEFAULT_SFX
end

local function ensure(): SoundGroup
	if group then
		return group
	end
	local g = Instance.new("SoundGroup")
	g.Name = "UiSfx"
	g.Volume = sfxVolume()
	g.Parent = SoundService
	group = g
	for name, def in DEFS do
		local s = Instance.new("Sound")
		s.Name = "Ui_" .. name
		s.SoundId = "rbxassetid://" .. tostring(def.id)
		s.Volume = def.volume
		s.SoundGroup = g
		s.Parent = g
		sounds[name] = s
	end
	if Players.LocalPlayer then
		Players.LocalPlayer:GetAttributeChangedSignal("LocalSfxVolume"):Connect(function()
			g.Volume = sfxVolume()
		end)
	end
	return g
end

function UiSounds.init()
	ensure()
end

function UiSounds.play(name: SoundName)
	local def = DEFS[name]
	if not def then
		return
	end
	local g = ensure()
	if g.Volume <= 0 then
		return
	end
	local now = os.clock()
	if now - (lastAt[name] or 0) < def.minGap then
		return
	end
	lastAt[name] = now
	local s = sounds[name]
	s.PlaybackSpeed = def.speed + (math.random() * 2 - 1) * def.jitter
	s.TimePosition = 0
	s:Play()
end

return UiSounds
