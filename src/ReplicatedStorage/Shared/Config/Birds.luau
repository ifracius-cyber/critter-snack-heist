--!strict
-- Ambient birds (owner feedback #2 C12): gulls along the coast, pigeons downtown. Client-only and cosmetic
-- (BirdController); nothing here touches gameplay, the server or data.
--  * Art: ReplicatedStorage.Assets.Birds.<template> = Model { Body, WingL, WingR } from the Blender birds
--    (tools/studio/BuildBirdKits.luau). Pivot = feet, front -Z. WingL / WingR carry attribute HingeLocal (CFrame: the
--    shoulder hinge in wing space). No template -> that kind is skipped (owner rule: no placeholder art).
--  * A zone is simulated only while the camera is within ActiveRange + its radius (birds are built / dropped then).
--  * Pigeons walk and peck inside their zone. Anyone (player, bot, townsfolk) closer than ScareClose, or closer than
--    ScareRadius while moving faster than ScareSpeed, makes them burst up, circle, and land somewhere else in the zone.
--  * Gulls glide in loose circles over their stretch of coast; some stand on the shore and take off the same way.
local Birds = {}

export type Kind = {
	template: string,
	walkSpeed: number,     -- studs/s on the ground (0 = stands and looks around)
	flySpeed: number,      -- studs/s cruising
	flapHz: number,        -- wing beats per second while flapping
	flapDeg: number,       -- wing beat amplitude (degrees)
	glide: boolean,        -- glides between flap bursts when cruising
	circleHeight: { number }, -- min / max height above the zone ground while circling
	circleRadius: { number },
	airTime: { number },   -- seconds circling before landing again
	groundTime: { number },-- seconds on the ground before taking off by itself (0 = only when scared)
	scale: number,
}

export type Zone = {
	id: string,
	place: string,         -- workspace attribute PlaceRole ("Crumbton" when unset)
	kind: string,
	center: Vector3,       -- Y = ground height of the zone
	radius: number,        -- landing / walking area
	count: number,
	airShare: number,      -- fraction of the flock that starts in the air
}

Birds.Enabled = true
Birds.ActiveRange = 240
Birds.ScareRadius = 14
Birds.ScareSpeed = 7
Birds.ScareClose = 5
Birds.FarUpdateEvery = 3    -- birds farther than FarRange from the camera update every Nth frame
Birds.FarRange = 120

Birds.Kinds = {
	Gull = {
		template = "Gull", walkSpeed = 0, flySpeed = 15, flapHz = 2.6, flapDeg = 38, glide = true,
		circleHeight = { 20, 42 }, circleRadius = { 28, 70 }, airTime = { 18, 45 }, groundTime = { 12, 35 }, scale = 1,
	},
	Pigeon = {
		template = "Pigeon", walkSpeed = 2.4, flySpeed = 19, flapHz = 8, flapDeg = 55, glide = false,
		circleHeight = { 12, 22 }, circleRadius = { 14, 26 }, airTime = { 4, 9 }, groundTime = { 0, 0 }, scale = 1,
	},
} :: { [string]: Kind }

-- Coast spots: the land edge found by marching in from the sea (2026-12-06 survey); downtown: the open squares.
Birds.Zones = {
	{ id = "gull_harbor", place = "Crumbton", kind = "Gull", center = Vector3.new(610, 1, 345), radius = 45, count = 6, airShare = 0.6 },
	{ id = "gull_east", place = "Crumbton", kind = "Gull", center = Vector3.new(835, 0.5, -60), radius = 35, count = 5, airShare = 0.6 },
	{ id = "gull_south", place = "Crumbton", kind = "Gull", center = Vector3.new(335, 0.5, 385), radius = 35, count = 5, airShare = 0.6 },
	{ id = "gull_west", place = "Crumbton", kind = "Gull", center = Vector3.new(-40, 0.5, 110), radius = 35, count = 4, airShare = 0.5 },
	{ id = "gull_north", place = "Crumbton", kind = "Gull", center = Vector3.new(500, 0.5, -455), radius = 40, count = 5, airShare = 0.6 },
	{ id = "pigeon_clock", place = "Crumbton", kind = "Pigeon", center = Vector3.new(500, 0.5, -136), radius = 14, count = 8, airShare = 0 },
	{ id = "pigeon_cinnamon", place = "Crumbton", kind = "Pigeon", center = Vector3.new(270, 0.5, -180), radius = 10, count = 6, airShare = 0 },
	{ id = "pigeon_plaza", place = "Crumbton", kind = "Pigeon", center = Vector3.new(178, 1, -300), radius = 14, count = 7, airShare = 0 },
} :: { Zone }

return Birds
