--!strict
-- Critters: the Blender critter rigs every character uses (players, bots, Rangers, townsfolk).
-- Source: assets/blender/out/characters (build_character_final.py + build_character_anim.py, ANIM_README.md).
-- One species template per species lives in ServerStorage.CritterRigs.<Species> (a Model: the 15 R15 _Geo parts,
-- HumanoidRootPart, Tail, the Bones, Humanoid + Animator, and every role outfit as Outfit_<Role> + Prop_<Role>_<Name>).
-- Until a template exists, every caller falls back to its old placeholder rig, so nothing breaks before the import.
local Critters = {}

export type Species = "Squirrel" | "Raccoon" | "Hamster" | "RedPanda"
export type Role = "Civilian" | "Bandit" | "Ranger" | "Baker" | "Cashier" | "Cook"

Critters.Species = { "Squirrel", "Raccoon", "Hamster", "RedPanda" } :: { Species }
Critters.Roles = { "Civilian", "Bandit", "Ranger", "Baker", "Cashier", "Cook" } :: { Role }

-- Lower-case key used by the Blender files (anim_<clip>_<key>.fbx).
Critters.FileKey = { Squirrel = "squirrel", Raccoon = "raccoon", Hamster = "hamster", RedPanda = "redpanda" }

-- Humanoid.HipHeight per species (character_final_report.json, studs).
Critters.HipHeight = { Squirrel = 0.75, Raccoon = 0.70, Hamster = 0.46, RedPanda = 0.70 }

-- Saved profiles from before the launch line-up (Possum / Hedgehog were shelved 2026-12-06).
Critters.Migrate = { Possum = "Hamster", Hedgehog = "RedPanda" } :: { [string]: Species }

-- Team attribute -> outfit. Townsfolk pass their role directly.
Critters.RoleForTeam = { Civilian = "Civilian", Bandit = "Bandit", Ranger = "Ranger" } :: { [string]: Role }

-- Local camera vs the critter's own tail (CritterCameraController): the tail fades when it sits between the camera
-- and the head. Squirrel first; other species only fade when the camera is very close.
Critters.TailFade = {
	Squirrel = { radius = 1.6, alpha = 0.8 },
	Raccoon = { radius = 0.9, alpha = 0.6 },
	Hamster = { radius = 0.5, alpha = 0.5 },
	RedPanda = { radius = 1.1, alpha = 0.7 },
}
Critters.CameraOffsetY = { Squirrel = 0.6, Raccoon = 0.35, Hamster = 0.3, RedPanda = 0.4 }

-- Animation ids (filled after upload; "" = not uploaded yet, the caller falls back to Roblox defaults for
-- locomotion and skips the rest). Keys are clip names from anim_clips.json; a species variant is
-- "<clip>_<filekey>" (e.g. "paws_up_squirrel", "walk_hamster") and wins over the base clip.
Critters.Clips = {
	idle = "", idle2 = "", walk = "", run = "", sneak = "", jump = "", fall = "", land = "", swim = "", climb = "",
	carry_idle = "", carry_walk = "", carry_run = "", carry_walk_heavy = "",
	grab = "", drop = "", throw = "", paw_swipe = "", charge_dash = "", energy_bolt = "", hit_react = "",
	ko = "", ko_loop = "", get_up = "", paws_up = "", wave = "", dance = "", cheer = "", laugh = "", sit = "",
	ride_sit = "", ranger_net_throw = "", ranger_whistle_point = "", baker_knead = "", cashier_idle = "",
	cook_flip = "",
	face_blink = "", face_neutral = "", face_happy = "", face_worried = "", face_surprised = "", face_dizzy = "",
} :: { [string]: string }

-- Locomotion speeds the clips were authored at (ANIM_README §5: AdjustSpeed = speed / authored).
Critters.AuthoredSpeed = { walk = 11, run = 22, sneak = 8, carry_walk = 10, carry_run = 18, carry_walk_heavy = 8 }

-- Workplace idle per townsfolk role (looped while Working).
Critters.WorkIdle = { Baker = "baker_knead", Cashier = "cashier_idle", Cook = "cook_flip" } :: { [string]: string }

function Critters.isSpecies(s: any): boolean
	return type(s) == "string" and Critters.HipHeight[s] ~= nil
end

-- Asset id for a clip on a species (variant first), or nil when it is not uploaded yet.
function Critters.clipId(clip: string, species: string?): string?
	if species then
		local key = (Critters.FileKey :: any)[species]
		local v = key and Critters.Clips[clip .. "_" .. key]
		if v and v ~= "" then
			return v
		end
	end
	local base = Critters.Clips[clip]
	if base and base ~= "" then
		return base
	end
	return nil
end

return Critters
