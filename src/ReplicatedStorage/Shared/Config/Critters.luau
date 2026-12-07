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

------------------------------------------------------------------ species stats (owner feedback #2 C13, 2026-12-06)
-- Every species has its own physical stats from its real traits. Each stat is a multiplier on the shared base
-- (1.00 = old uniform critter): speed x CRITTER_BASE_SPEED (Rangers: x RANGER_WALK), jump x JumpPower 50,
-- carry x carry capacity (Formulas.speciesCarryMult / carryMaxFor), health x MAX_HEALTH 100, stealth = how hard the
-- critter is to notice (NPC sight meters fill at 1 / stealth speed, VisionService). Trade-off rule: the five
-- (mult - 1) values of every species sum to 0 (+-0.01), and health falls as speed rises (fast = fragile, slow = tanky).
-- Applied server-side only (MovementService, CombatService, PickupService via Formulas, VisionService); clients may
-- read the same table for the picker UI. Never sold: species come from play (starter or the den Spin Machine).
export type SpeciesStats = {
	speed: number, jump: number, carry: number, health: number, stealth: number,
	starter: boolean,           -- owned by everyone from the start
	needsModel: boolean,        -- true = no Blender rig yet: never offered by spins, never selectable
	spinRarity: string?,        -- Config/Spins pool rarity for non-starter species
	displayName: string,
	why: string,                -- one-line rationale from the real animal
}
Critters.Stats = {
	-- Launch line-up (all starters).
	Squirrel = { speed = 1.10, jump = 1.22, carry = 0.86, health = 0.85, stealth = 0.97, starter = true, needsModel = false,
		displayName = "Squirrel",
		why = "Tree-top sprinter with springy legs: fastest runner and best jumper, but small cheeks and a fragile frame; the bushy tail gives it away." },
	Hamster = { speed = 1.02, jump = 0.80, carry = 1.20, health = 0.90, stealth = 1.08, starter = true, needsModel = false,
		displayName = "Hamster",
		why = "Wheel-runner with stretchy cheek pouches: carries the most and is tiny to spot, but stubby legs barely jump and it bruises easily." },
	Raccoon = { speed = 0.96, jump = 0.88, carry = 1.10, health = 1.00, stealth = 1.06, starter = true, needsModel = false,
		displayName = "Raccoon",
		why = "Masked night prowler with clever hands: sneaky and carries a lot, but a plodding walker and heavy jumper." },
	RedPanda = { speed = 0.92, jump = 1.06, carry = 0.96, health = 1.15, stealth = 0.91, starter = true, needsModel = false,
		displayName = "Red Panda",
		why = "Sure-footed climber in a thick fluffy coat: toughest critter and a good jumper, but slow on the ground and its bright red fur stands out in town." },
	-- Future animals: config only until a Blender model + rig exists (needsModel = true keeps them out of spins).
	Bunny = { speed = 1.05, jump = 1.35, carry = 0.85, health = 0.85, stealth = 0.90, starter = false, needsModel = true,
		spinRarity = "Rare", displayName = "Bunny",
		why = "Big hind legs make it the champion hopper, but it carries little, tires easily and those tall ears poke out of every hiding spot." },
	Otter = { speed = 0.98, jump = 0.96, carry = 1.06, health = 0.98, stealth = 1.02, starter = false, needsModel = true,
		spinRarity = "Rare", displayName = "Otter",
		why = "Sleek all-rounder that tucks snacks in its arm-pit pocket, but a waddler on land with no standout strength." },
	Turtle = { speed = 0.80, jump = 0.70, carry = 1.15, health = 1.40, stealth = 0.95, starter = false, needsModel = true,
		spinRarity = "Epic", displayName = "Turtle",
		why = "Shell-armoured tank that can stack snacks on its back, but the slowest walker and barely leaves the ground." },
	CheetahCub = { speed = 1.22, jump = 1.10, carry = 0.85, health = 0.75, stealth = 1.08, starter = false, needsModel = true,
		spinRarity = "Legendary", displayName = "Cheetah Cub",
		why = "Spotted speedster with a camouflage coat: fastest of all and well hidden, but light-boned and fragile with tiny carrying paws." },
} :: { [string]: SpeciesStats }

-- Roblox Humanoid defaults the jump stat multiplies (Formulas.speciesJump).
Critters.BaseJumpPower = 50
Critters.BaseJumpHeight = 7.2

-- Order for pickers / docs (launch first).
Critters.AllSpecies = { "Squirrel", "Hamster", "Raccoon", "RedPanda", "Bunny", "Otter", "Turtle", "CheetahCub" }

local NEUTRAL: SpeciesStats = { speed = 1, jump = 1, carry = 1, health = 1, stealth = 1, starter = true, needsModel = false,
	displayName = "Critter", why = "" }

-- Stats for a species (neutral 1.0 profile for unknown / placeholder species).
function Critters.statsOf(species: any): SpeciesStats
	local s = if type(species) == "string" then Critters.Stats[species] else nil
	return s or NEUTRAL
end

-- Animation ids (filled after upload; "" = not uploaded yet, the caller falls back to Roblox defaults for
-- locomotion and skips the rest). Keys are clip names from anim_clips.json; a species variant is
-- "<clip>_<filekey>" (e.g. "paws_up_squirrel", "walk_hamster") and wins over the base clip.
Critters.Clips = {
	idle = "rbxassetid://78419302223829", idle_squirrel = "rbxassetid://104810079308097", idle_raccoon = "rbxassetid://138739657491149", idle_hamster = "rbxassetid://134660690463472", idle_redpanda = "rbxassetid://104491293704719",
	idle2 = "rbxassetid://139662577843382", idle2_squirrel = "rbxassetid://76388383173055",
	walk = "rbxassetid://81095108026530", walk_squirrel = "rbxassetid://101981834683220", walk_raccoon = "rbxassetid://90096959225095", walk_hamster = "rbxassetid://96504629691131", walk_redpanda = "rbxassetid://140007209239874",
	run = "rbxassetid://88431479972485", run_squirrel = "rbxassetid://115787616066708", run_raccoon = "rbxassetid://130879661312084", run_hamster = "rbxassetid://127075983864011", run_redpanda = "rbxassetid://89739017656754",
	sneak = "rbxassetid://93756562503226", sneak_squirrel = "rbxassetid://104564005021888", sneak_raccoon = "rbxassetid://130821932538696", sneak_hamster = "rbxassetid://90850759456436", sneak_redpanda = "rbxassetid://104080881886373",
	jump = "rbxassetid://139877860196608", jump_squirrel = "rbxassetid://102936118064478", jump_raccoon = "rbxassetid://140457256344283", jump_hamster = "rbxassetid://102947466292403", jump_redpanda = "rbxassetid://111648022745046",
	fall = "rbxassetid://115112288591791", fall_squirrel = "rbxassetid://129855786962725",
	land = "rbxassetid://134178616511259", land_squirrel = "rbxassetid://112570444835098",
	swim = "rbxassetid://104309094871493", swim_squirrel = "rbxassetid://129265399651476",
	climb = "rbxassetid://92610118283145", climb_squirrel = "rbxassetid://100298398995063", climb_raccoon = "rbxassetid://98014033142680", climb_hamster = "rbxassetid://107875128354387", climb_redpanda = "rbxassetid://73028902791715",
	carry_idle = "rbxassetid://96051742335068", carry_idle_squirrel = "rbxassetid://87748784009712",
	carry_walk = "rbxassetid://101657077874012", carry_walk_squirrel = "rbxassetid://76963379642494", carry_walk_raccoon = "rbxassetid://84358675000378", carry_walk_hamster = "rbxassetid://107513172151380", carry_walk_redpanda = "rbxassetid://111217873670629",
	carry_run = "rbxassetid://133478149053763", carry_run_squirrel = "rbxassetid://73974973166959",
	carry_walk_heavy = "rbxassetid://125386820877729", carry_walk_heavy_squirrel = "rbxassetid://105706837657463",
	grab = "rbxassetid://71988873473295", grab_squirrel = "rbxassetid://101680621663763",
	drop = "rbxassetid://110384406028730", drop_squirrel = "rbxassetid://88636267660111",
	throw = "rbxassetid://130738323366395", throw_squirrel = "rbxassetid://113410614573216",
	paw_swipe = "rbxassetid://120461416071404", paw_swipe_squirrel = "rbxassetid://135897930286821",
	charge_dash = "rbxassetid://132943098808040", charge_dash_squirrel = "rbxassetid://71692698504327",
	energy_bolt = "rbxassetid://125798991167249", energy_bolt_squirrel = "rbxassetid://135568498192101",
	hit_react = "rbxassetid://70755093220136", hit_react_squirrel = "rbxassetid://90067595915585",
	ko = "rbxassetid://89323176415112", ko_squirrel = "rbxassetid://138542974918552", ko_raccoon = "rbxassetid://71683478183746", ko_hamster = "rbxassetid://123241610703606", ko_redpanda = "rbxassetid://110237912899007",
	ko_loop = "rbxassetid://79505773713470", ko_loop_squirrel = "rbxassetid://136470046392150", ko_loop_raccoon = "rbxassetid://125899085542527", ko_loop_hamster = "rbxassetid://112144320244369", ko_loop_redpanda = "rbxassetid://138001694227995",
	get_up = "rbxassetid://94116207645202", get_up_squirrel = "rbxassetid://134850421297049", get_up_raccoon = "rbxassetid://94721207610472", get_up_hamster = "rbxassetid://129274471721085", get_up_redpanda = "rbxassetid://74722876258578",
	paws_up = "rbxassetid://91766568043339", paws_up_squirrel = "rbxassetid://91401466607186",
	wave = "rbxassetid://114774529137808", wave_squirrel = "rbxassetid://106277885375715",
	dance = "rbxassetid://78428003527563", dance_squirrel = "rbxassetid://82962725894953",
	cheer = "rbxassetid://98235693711401", cheer_squirrel = "rbxassetid://74151963250522",
	laugh = "rbxassetid://109891439933110", laugh_squirrel = "rbxassetid://82802874779138",
	sit = "rbxassetid://118315321799679", sit_squirrel = "rbxassetid://79825819888816",
	ride_sit = "rbxassetid://131690897169082", ride_sit_squirrel = "rbxassetid://103724804525185",
	ranger_net_throw = "rbxassetid://99034964803184", ranger_net_throw_squirrel = "rbxassetid://103826086310577",
	ranger_whistle_point = "rbxassetid://103440210111736", ranger_whistle_point_squirrel = "rbxassetid://139367579402665",
	baker_knead = "rbxassetid://100765177397441", baker_knead_squirrel = "rbxassetid://106569915389671",
	cashier_idle = "rbxassetid://70421399925764", cashier_idle_squirrel = "rbxassetid://116980779438442",
	cook_flip = "rbxassetid://103060279538261", cook_flip_squirrel = "rbxassetid://102614672660971",
	face_blink = "rbxassetid://107047076583230",
	face_neutral = "rbxassetid://135082502661608",
	face_happy = "rbxassetid://119013243481755",
	face_worried = "rbxassetid://138461195674622",
	face_surprised = "rbxassetid://86365695085407",
	face_dizzy = "rbxassetid://75717176670292",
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
