--!nocheck
--[[
PlaceHollowDressing.luau  (world-builder, 2026-12-06, v2)  THE HOLLOW place only, Edit mode.
Run order: BuildHollowLayout -> PlaceDenKit -> HideHollowGraybox -> RelayoutHollowDens -> PlaceHollowDressing.

Places the hollow_dressing kit (Assets/blender/build_hollow_dressing.py -> Assets/blender/out/hollow_dressing/) on
the spread-out desert (RelayoutHollowDens v2: 20 dens 341+ studs apart over x -1100..900, z -950..950, trail tree
from the hub). The 52 LOD0 FBXs were merged headless in Blender into hollow_dressing_kit.fbx -> Model 81127111947233
(104 MeshParts <asset>_<group>), in ServerStorage._IncomingHollowDressing; maps: HollowProps atlas (new) +
HollowScrub atlas v2 (grass / wildflower / willow cards; the OneDrive "-MustafasPC" copies were the newer files).
Rules as PlaceDenKit: MeshPart.CFrame = pivot * CFrame.new(CENTRE) * Rpi; visual MeshParts never collide (Box);
invisible collision boxes from _Collision.json inside the play area; walkable dunes/drift = the MeshPart itself
(CanCollide, Hull); *_Bulbs Neon + PointLight; HollowScrub AlphaMode Transparency + DoubleSided; SignBoard text on
invisible plates 0.05 proud; Paint (trolley rail strips) = flat dark metal.

  hub        _Layout.json hub placements on the gameplay markers (TrolleyPads at the station decks, HollowMarket =
             stall A counter, UpgradeBoard = notice board, GadgetBurrow / GadgetBench, arrival arch over the
             spawn -> TunnelArrival lane), "TO CRUMBTON" signpost at the town trolley, props kept off the trails
  trails     signposts at every hub exit / fork ("DENS 3 7 12"), lantern posts every ~150 studs, boardwalk planks
             only at the hub exits and the oasis piers (trails themselves are packed-Ground terrain)
  den spots  mesa (2 mesas behind, from BLOCKERS), canyon (7 cliff pieces in a U), dune (walkable dunes + drift),
             oasis (pond carved by RelayoutHollowDens, willows, flowers, pier); a lantern at every gate
  blockers   70 mesas (sightline breakers between near den pairs + open-desert fill; offline: 55 of 67 den pairs
             within 900 studs have no clear sightline), with collision boxes, scaled 1.4..2.6
  scatter    plants / props / walkable dunes over the whole desert (hashed keep-outs: plots +6, trails +6, blockers)
  edges      cliff tiles (visual only; the 4 invisible edge walls collide) + corners round the map, mesas, dunes
             and plants beyond, canyon arch landmark west
Old den-kit hub dressing parked (PendingAssets.DenKit_OldHubDressing). Idempotent: rebuilds
Workspace.StaticGeometry.HollowDressing only.
]]
local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")
local V3, CF, RGB = Vector3.new, CFrame.new, Color3.fromRGB
local ROT = CFrame.Angles(0, math.pi, 0)
local X0, X1, Z0, Z1 = -1100, 900, -950, 950

local IMG = { -- Image ids behind the Decal uploads (asset_ids.json "den" / "hollow_dressing")
	sand = { C = 76260757926052, N = 122091329454672, R = 75494420366138 },
	stone = { C = 70576334252389, N = 75885077929231, R = 73042568468264 },
	adobe = { C = 139217856632056 },
	desert = { C = 82561774870481, N = 111020347378745, R = 107205333004555, M = 119541126381132 },
	scrub = { C = 84811946265002, N = 83286325197268, R = 87046320984172 }, -- v2
	props = { C = 90147076982431, N = 137315691650893, R = 122389202944561, M = 98993989987171 },
}
local SIGN_TEXT = {
	hd_trolley_station_town = "TOWN TROLLEY", hd_trolley_station_ranger = "RANGER TROLLEY", hd_market_stall_a = "HOLLOW MARKET",
	hd_market_stall_b = "HONEY & JAM", hd_market_stall_c = "SWEET SACKS", hd_notice_board = "UPGRADES",
	hd_gadget_burrow = "GADGET BURROW", hd_workbench = "GADGET BENCH", hd_arrival_arch = "THE HOLLOW",
}
local CENTRE = { -- hollow_dressing_PartCentres.json (asset pivot frame, Roblox axes)
	hd_mesa_s_HollowSandstone = V3(1.446, 4.222, -0.502),
	hd_mesa_m_HollowSandstone = V3(-1.49, 7.196, -0.855),
	hd_mesa_l_HollowSandstone = V3(-1.116, 11.184, -2.227),
	hd_cliff_straight_HollowSandstone = V3(0, 12.808, 3.605),
	hd_cliff_corner_HollowSandstone = V3(-10, 12.802, -10),
	hd_cliff_end_HollowSandstone = V3(-8, 12.704, 2.959),
	hd_canyon_arch_HollowSandstone = V3(-0.046, 9.246, -0.119),
	hd_dune_a_HollowSand = V3(-0.37, 2.015, -0.204),
	hd_dune_b_HollowSand = V3(-0.023, 1.2, 0.276),
	hd_dune_c_HollowSand = V3(0.354, 0.9, -0.387),
	hd_sand_drift_HollowSand = V3(0, 0.6, -1.496),
	hd_dead_tree_HollowProps = V3(-1.111, 4.26, 0.743),
	hd_desert_willow_HollowProps = V3(0.047, 3.777, 0.685),
	hd_desert_willow_HollowScrub = V3(0.38, 7.164, -0.27),
	hd_ocotillo_Desert = V3(0.196, 4.567, -0.313),
	hd_ocotillo_HollowProps = V3(0.195, 4.227, -0.32),
	hd_ocotillo_HollowScrub = V3(0.099, 3.821, 0.099),
	hd_prickly_pear_Desert = V3(0, 3.75, 0),
	hd_prickly_pear_HollowProps = V3(0.137, 2.139, 0.127),
	hd_barrel_cactus_HollowProps = V3(0.5, 1.345, 0.05),
	hd_wildflowers_a_HollowScrub = V3(0.026, 0.764, -0.018),
	hd_wildflowers_b_HollowScrub = V3(-0.027, 0.715, -0.173),
	hd_grass_tuft_HollowScrub = V3(-0.202, 0.75, -0.03),
	hd_driftwood_HollowProps = V3(-0.385, 0.627, -0.181),
	hd_log_pile_HollowProps = V3(0, 0.965, 0.025),
	hd_wagon_Desert = V3(-0.5, 4.003, 0),
	hd_wagon_HollowProps = V3(2.054, 2.49, 0),
	hd_boardwalk_straight_Desert = V3(0, 0.5, 0),
	hd_boardwalk_corner_Desert = V3(0, 0.5, 0),
	hd_boardwalk_steps_Desert = V3(0, 0.5, 0),
	hd_lantern_hanging_Bulbs = V3(0, -1.325, 0),
	hd_lantern_hanging_HollowProps = V3(0, -1.028, 0),
	hd_lantern_post_Bulbs = V3(1.9, 7.475, 0),
	hd_lantern_post_Desert = V3(0.99, 4.9, 0),
	hd_lantern_post_HollowProps = V3(1.9, 7.772, 0),
	hd_lantern_post_HollowSandstone = V3(-0.006, 0.3, -0.014),
	hd_shade_sail_a_Desert = V3(0, 5.15, -0.938),
	hd_shade_sail_b_Desert = V3(0, 4.9, 0),
	hd_clay_pot_a_Desert = V3(0, 1.275, 0),
	hd_clay_pot_b_Desert = V3(0, 0.6, 0),
	hd_clay_pot_c_Desert = V3(0, 1.6, 0),
	hd_clay_pot_c_HollowProps = V3(0, 1.4, 0),
	hd_wind_chime_Desert = V3(0, -1.275, 0),
	hd_wind_chime_HollowProps = V3(0, -0.977, 0),
	hd_signpost_a_Desert = V3(0, 4.3, 0),
	hd_signpost_a_HollowProps = V3(1.75, 6.6, 0),
	hd_signpost_a_HollowSandstone = V3(0.028, 0.25, 0.039),
	hd_signpost_a_SignBoard = V3(1.95, 6.6, 0),
	hd_signpost_crumbton_Desert = V3(0, 4.3, 0),
	hd_signpost_crumbton_HollowProps = V3(0.8, 6.05, 0),
	hd_signpost_crumbton_HollowSandstone = V3(0.028, 0.25, 0.039),
	hd_signpost_crumbton_SignBoard = V3(0.8, 6.15, 0),
	hd_cookie_crates_Desert = V3(0.025, 3.1, -0.122),
	hd_cookie_crates_HollowProps = V3(0.012, 4.049, 0.273),
	hd_honey_jar_Desert = V3(0.25, 4.1, 0.045),
	hd_honey_jar_HollowProps = V3(0, 2.225, 0),
	hd_sugar_sacks_Desert = V3(-0.419, 1.088, 0.122),
	hd_sugar_sacks_HollowProps = V3(0.354, 0.853, 0.496),
	hd_trolley_station_town_Desert = V3(0, 5.775, -0.1),
	hd_trolley_station_town_HollowAdobe = V3(9.6, 5.2, -3.1),
	hd_trolley_station_town_HollowSandstone = V3(-8, 1.875, -4.2),
	hd_trolley_station_town_Paint = V3(0, 1.02, -5.75),
	hd_trolley_station_town_SignBoard = V3(0, 9.55, 6.6),
	hd_trolley_station_ranger_Desert = V3(0, 7.15, -0.1),
	hd_trolley_station_ranger_HollowAdobe = V3(-9.6, 5.2, -3.1),
	hd_trolley_station_ranger_HollowProps = V3(-8.135, 11.95, 2.665),
	hd_trolley_station_ranger_Paint = V3(0, 1.02, -5.75),
	hd_trolley_station_ranger_SignBoard = V3(0, 9.55, 6.6),
	hd_trolley_deck_Desert = V3(0, 0.5, 0),
	hd_trolley_deck_Paint = V3(0, 1.02, -5.75),
	hd_market_stall_a_Desert = V3(0, 5.1, -2.493),
	hd_market_stall_a_HollowAdobe = V3(0, 5.7, -4.5),
	hd_market_stall_a_HollowProps = V3(0.046, 6.425, -3.715),
	hd_market_stall_a_SignBoard = V3(0, 12.1, -9.7),
	hd_market_stall_b_Bulbs = V3(0, 9.275, 2.6),
	hd_market_stall_b_Desert = V3(0, 5.687, -2.7),
	hd_market_stall_b_HollowProps = V3(0.046, 7.322, 1.175),
	hd_market_stall_b_SignBoard = V3(0, 7.95, 3.75),
	hd_market_stall_c_Bulbs = V3(0, 7, -6.92),
	hd_market_stall_c_Desert = V3(0, 5.1, -1.8),
	hd_market_stall_c_HollowAdobe = V3(0, 4.949, -5.284),
	hd_market_stall_c_HollowProps = V3(-0.425, 4.95, 0.116),
	hd_market_stall_c_SignBoard = V3(0, 4.825, 2.45),
	hd_notice_board_Bulbs = V3(0, 11.675, 1),
	hd_notice_board_Desert = V3(0, 8.482, 0),
	hd_notice_board_HollowProps = V3(0, 12.035, 0.91),
	hd_notice_board_HollowSandstone = V3(-0.074, 0.292, 0.009),
	hd_notice_board_SignBoard = V3(0, 10, 0),
	hd_gadget_burrow_Bulbs = V3(2.4, 6.3, -3),
	hd_gadget_burrow_Desert = V3(-0.082, 6.65, -3.8),
	hd_gadget_burrow_HollowProps = V3(1.69, 7.3, -6.091),
	hd_gadget_burrow_HollowSand = V3(-0.328, 2.089, -10.818),
	hd_gadget_burrow_HollowSandstone = V3(0.315, 4.662, -8.35),
	hd_gadget_burrow_SignBoard = V3(0, 8.1, -2.1),
	hd_workbench_Bulbs = V3(-2.4, 5.9, -0.9),
	hd_workbench_Desert = V3(0, 3.6, 0.3),
	hd_workbench_HollowProps = V3(-0.699, 5.05, -0.55),
	hd_workbench_SignBoard = V3(0, 7.7, -1.9),
	hd_bench_Desert = V3(0, 3.025, -0.1),
	hd_bench_HollowSandstone = V3(0, 0.875, 0),
	hd_arrival_arch_Bulbs = V3(0, 4, 1.65),
	hd_arrival_arch_Desert = V3(0, 9.667, 0),
	hd_arrival_arch_HollowAdobe = V3(0, 8.9, 0),
	hd_arrival_arch_SignBoard = V3(0, 14.6, 2.25),
}
local SIGNBOARD = { -- SignBoard MeshPart centre + size (text plate goes on its +Z face)
	hd_signpost_a = { V3(1.95, 6.6, 0), V3(4.5, 1.1, 0.22) },
	hd_signpost_crumbton = { V3(0.8, 6.15, 0), V3(9.6, 2.9, 0.22) },
	hd_trolley_station_town = { V3(0, 9.55, 6.6), V3(14, 1.5, 0.3) },
	hd_trolley_station_ranger = { V3(0, 9.55, 6.6), V3(14, 1.5, 0.3) },
	hd_market_stall_a = { V3(0, 12.1, -9.7), V3(9, 1.8, 0.2) },
	hd_market_stall_b = { V3(0, 7.95, 3.75), V3(8, 1.1, 0.2) },
	hd_market_stall_c = { V3(0, 4.825, 2.45), V3(8, 1.55, 0.2) },
	hd_notice_board = { V3(0, 10, 0), V3(14, 8, 0.4) },
	hd_gadget_burrow = { V3(0, 8.1, -2.1), V3(6, 1.4, 0.2) },
	hd_workbench = { V3(0, 7.7, -1.9), V3(5, 1, 0.2) },
	hd_arrival_arch = { V3(0, 14.6, 2.25), V3(9, 1.4, 0.2) },
}
local BOXES = { -- hollow_dressing_Collision.json: {name, sx, sy, sz, ox, oy, oz}
	hd_mesa_s = { { "Body", 13.676, 7.765, 10.761, 1.445, 3.882, -0.5 } },
	hd_mesa_m = { { "Body", 25.449, 13.239, 19.218, -1.49, 6.619, -0.855 } },
	hd_mesa_l = { { "Body", 34.637, 20.58, 29.461, -1.115, 10.29, -2.23 } },
	hd_cliff_straight = { { "Wall", 32, 24, 6, 0, 12, 2 } },
	hd_cliff_corner = { { "A", 14, 24, 8, -7, 12, -17 }, { "B", 8, 24, 14, -17, 12, -7 }, { "C", 7, 24, 7, -12.5, 12, -12.5 } },
	hd_cliff_end = { { "High", 8, 19.2, 6, -4, 9.6, 2 }, { "Low", 8, 7.2, 5, -12, 3.6, 1.5 } },
	hd_canyon_arch = { { "LegL", 6.3, 11, 5.6, -8.35, 5.5, 0 }, { "LegR", 6.3, 11, 5.6, 8.35, 5.5, 0 }, { "Span", 22, 7, 5, 0, 14.5, 0 } },
	hd_dead_tree = { { "Trunk", 1.4, 6, 1.4, 0, 3, 0 } },
	hd_desert_willow = { { "Trunk", 1.4, 6, 1.4, 0, 3, 0 } },
	hd_ocotillo = { { "Base", 1.4, 2, 1.4, 0, 1, 0 } },
	hd_prickly_pear = { { "Body", 3.876, 4.333, 1.275, 0.14, 2.167, 0.13 } },
	hd_barrel_cactus = { { "Body", 2.55, 2.475, 1.785, 0.5, 1.237, 0.05 } },
	hd_driftwood = { { "Body", 7.86, 1.26, 1.92, -0.39, 0.63, -0.18 } },
	hd_log_pile = { { "Body", 6, 1.93, 2.25, 0, 0.965, 0.025 } },
	hd_wagon = { { "Body", 11.95, 5.05, 5, 2.055, 2.525, 0 } },
	hd_boardwalk_straight = { { "Deck", 8, 1, 4, 0, 0.5, 0 } },
	hd_boardwalk_corner = { { "Deck", 4, 1, 4, 0, 0.5, 0 } },
	hd_lantern_post = { { "Post", 0.7, 8, 0.7, 0, 4, 0 } },
	hd_shade_sail_a = { { "Post", 0.7, 8, 0.7, 0, 4, 0 } },
	hd_shade_sail_b = { { "Post", 0.7, 8, 0.7, 0, 4, 0 } },
	hd_clay_pot_a = { { "Body", 1.94, 2.55, 1.86, 0, 1.275, 0 } },
	hd_clay_pot_b = { { "Body", 2.6, 1.2, 2.6, 0, 0.6, 0 } },
	hd_clay_pot_c = { { "Body", 1.64, 3.2, 1.6, 0, 1.6, 0 } },
	hd_signpost_a = { { "Post", 0.7, 8, 0.7, 0, 4, 0 } },
	hd_signpost_crumbton = { { "Post", 0.7, 8, 0.7, 0, 4, 0 } },
	hd_cookie_crates = { { "Body", 8.43, 8.1, 3.89, 0.015, 4.05, -0.035 } },
	hd_honey_jar = { { "Body", 3.9, 5.05, 3.9, 0, 2.525, 0 } },
	hd_sugar_sacks = { { "Body", 5.59, 1.71, 3.82, 0.355, 0.855, 0.5 } },
	hd_trolley_station_town = { { "Deck", 24, 1, 12, 0, 0.5, 0 }, { "Hut", 4.4, 8.4, 4.6, 9.6, 5.2, -3.1 }, { "Post0", 0.6, 11, 0.6, -11.4, 5.5, -5.2 }, { "Post1", 0.6, 11, 0.6, 11.4, 5.5, -5.2 }, { "Post2", 0.6, 11, 0.6, -11.4, 5.5, 5.2 }, { "Post3", 0.6, 11, 0.6, 11.4, 5.5, 5.2 } },
	hd_trolley_station_ranger = { { "Deck", 24, 1, 12, 0, 0.5, 0 }, { "Hut", 4.4, 8.4, 4.6, -9.6, 5.2, -3.1 }, { "Post0", 0.6, 11, 0.6, -11.4, 5.5, -5.2 }, { "Post1", 0.6, 11, 0.6, 11.4, 5.5, -5.2 }, { "Post2", 0.6, 11, 0.6, -11.4, 5.5, 5.2 }, { "Post3", 0.6, 11, 0.6, 11.4, 5.5, 5.2 } },
	hd_trolley_deck = { { "Deck", 4, 1, 12, 0, 0.5, 0 } },
	hd_market_stall_a = { { "Counter", 16.4, 4.05, 4.2, 0, 2.025, 0.1 }, { "Back", 16, 11.4, 1.8, 0, 5.7, -9.9 }, { "WingL", 1, 6, 6.6, -7.5, 3, -5.7 }, { "WingR", 1, 6, 6.6, 7.5, 3, -5.7 } },
	hd_market_stall_b = { { "Counter", 16.4, 4.05, 4.2, 0, 2.025, 0.1 }, { "Back", 15.6, 9, 0.6, 0, 4.5, -9.1 } },
	hd_market_stall_c = { { "Counter", 16.4, 4.05, 4.2, 0, 2.025, 0.1 }, { "Alcove", 15.2, 10, 6, 0, 5, -9.4 } },
	hd_notice_board = { { "PostL", 0.8, 15, 0.8, -7.4, 7.5, 0 }, { "PostR", 0.8, 15, 0.8, 7.4, 7.5, 0 }, { "Board", 14.6, 8.6, 0.7, 0, 10, 0 } },
	hd_gadget_burrow = { { "Hill", 19.2, 9.4, 13, 0, 4.7, -9.1 }, { "Counter", 12.6, 4.05, 4.6, 0, 2.025, 0 } },
	hd_workbench = { { "Bench", 8, 3.5, 4, 0, 1.75, 0 }, { "Pegboard", 8, 4.7, 0.2, 0, 5.85, -1.9 } },
	hd_bench = { { "Seat", 8, 2, 2.6, 0, 1, -0.1 } },
	hd_arrival_arch = { { "PierL", 3.5, 16, 4, -7.75, 8, 0 }, { "PierR", 3.5, 16, 4, 7.75, 8, 0 }, { "Top", 19, 3.8, 4, 0, 15.9, 0 } },
}
local HULL = { hd_boardwalk_steps = true, hd_dune_a = true, hd_dune_b = true, hd_dune_c = true, hd_sand_drift = true } -- walkable ground pieces: MeshPart collides, Hull fidelity
local SIGNPOST_PLATES = { -- _Layout.json signposts: {centre, w, h, face ("Back" = local +Z), board}
	hd_signpost_a = {
		{ V3(1.455, 6.6, 0.16), 3.21, 0.85, "Back", 1 },
		{ V3(1.455, 6.6, -0.16), 3.21, 0.85, "Front", 1 },
	},
	hd_signpost_crumbton = {
		{ V3(2.001, 6.9, 0.16), 4.3, 1.15, "Back", 1 },
		{ V3(2.001, 6.9, -0.16), 4.3, 1.15, "Front", 1 },
		{ V3(-1.377, 5.2, 0.16), 3.05, 0.75, "Back", 2 },
		{ V3(-1.377, 5.2, -0.16), 3.05, 0.75, "Front", 2 },
	},
}
local HUB_LAYOUT = { -- _Layout.json hub.placements (ring benches 4/5 skipped: the arena moved)
	{ "hd_trolley_station_town", 36, 0, -60, 0 },
	{ "hd_trolley_station_ranger", 0, 0, -60, 0 },
	{ "hd_trolley_deck", -18, 0, -60, 0 },
	{ "hd_trolley_deck", -14, 0, -60, 0 },
	{ "hd_trolley_deck", 14, 0, -60, 0 },
	{ "hd_trolley_deck", 18, 0, -60, 0 },
	{ "hd_trolley_deck", 22, 0, -60, 0 },
	{ "hd_trolley_deck", 50, 0, -60, 0 },
	{ "hd_market_stall_a", 56, 0, -24, 0 },
	{ "hd_market_stall_b", 38, 0, -24, 0 },
	{ "hd_market_stall_c", 20, 0, -24, 0 },
	{ "hd_notice_board", 56, 0, 30, 0 },
	{ "hd_gadget_burrow", -56, 0, -40, 90 },
	{ "hd_workbench", -30, 0, -40, 0 },
	{ "hd_bench", -20, 0, 52, 180 },
	{ "hd_bench", -58, 0, 18, 270 },
	{ "hd_bench", 30, 0, 56, 180 },
	{ "hd_arrival_arch", 32, 0, 0, 90 },
}
local LAYOUT_STATS = [[{"minDenSpacing":341,"nearestAvg":398,"trailHits":0,"blockers":70,"losPairs":67,"losBlocked":55,"hubSeesDens":12,"hubToDenSec":[18,54,100],"denToParentDenSec":[24,29,34],"hubChildren":5,"signs":20}]]
local PLOTS = { -- {x, z, yaw, spot} plot centre (top y 1); gate (local -Z) faces its trail
	{ -909.78, -833.46, -93.16, "mesa" }, -- 1: via den 18, ~82 s from the hub
	{ -985.06, 785.47, -24.65, "canyon" }, -- 2: via den 16, ~100 s from the hub
	{ 746.67, -830.35, 174.84, "dune" }, -- 3: via den 20, ~85 s from the hub
	{ 787.9, 822.42, 54, "oasis" }, -- 4: via den 12, ~79 s from the hub
	{ -44.79, 749.47, 5.19, "mesa" }, -- 5: via den 19, ~45 s from the hub
	{ -773.78, -36.16, -127.48, "canyon" }, -- 6: via den 14, ~48 s from the hub
	{ 750.3, -33.34, 82.91, "dune" }, -- 7: via den 15, ~47 s from the hub
	{ -121.43, -815.37, 182.79, "oasis" }, -- 8: via den 11, ~59 s from the hub
	{ -509.45, 454.27, -54.34, "mesa" }, -- 9: via den 14, ~44 s from the hub
	{ 290.96, -418.11, 164.12, "canyon" }, -- 10: hub exit 7, ~26 s from the hub
	{ -336.75, -348.44, -119.24, "dune" }, -- 11: hub exit 5, ~25 s from the hub
	{ 416.93, 498.84, 65.33, "oasis" }, -- 12: via den 19, ~45 s from the hub
	{ -968.09, -411.97, -143.45, "mesa" }, -- 13: via den 6, ~77 s from the hub
	{ -340.42, 93.64, -83.77, "canyon" }, -- 14: hub exit 4, ~18 s from the hub
	{ 349.66, 117.82, 59.2, "dune" }, -- 15: hub exit 0, ~19 s from the hub
	{ -943.78, 392.76, -75.82, "oasis" }, -- 16: via den 9, ~73 s from the hub
	{ -425.84, 838.08, 14.59, "mesa" }, -- 17: via den 9, ~70 s from the hub
	{ -541.02, -786.5, -125.46, "canyon" }, -- 18: via den 11, ~57 s from the hub
	{ 65.27, 407.57, 26.78, "dune" }, -- 19: hub exit 2, ~21 s from the hub
	{ 714.24, -371.93, 94.26, "oasis" }, -- 20: via den 10, ~55 s from the hub
}
local TRAILS = { -- polylines {x, z, x, z, ...} (kind: hubring/hub/arena/den)
	{ kind = "hubring", den = 0, 100, 0, 70.71, 70.71, 0, 100, -70.71, 70.71, -100, 0, -70.71, -70.71, 0, -100, 70.71, -70.71, 100, 0 },
	{ kind = "hub", den = 0, 24, 0, 100, 0 },
	{ kind = "hub", den = 0, 24, 0, -100, 0 },
	{ kind = "arena", den = 0, 0, -100, 0, -162 },
	{ kind = "den", den = 1, -501.92, -758.65, -539.77, -719.31, -596.78, -759.92, -625.49, -770.58, -653.05, -785.53, -680.36, -801.44, -708.41, -814.56, -737.86, -822.44, -768.71, -825.07, -800.31, -824.91, -831.65, -825.72, -861.85, -830.81, -889.31, -832.32 },
	{ kind = "den", den = 2, -897.24, 381.01, -891.77, 435.32, -959.64, 452.46, -957.69, 481.45, -951.72, 510.51, -944.21, 539.6, -938.24, 568.66, -936.29, 597.64, -939.32, 626.53, -946.37, 655.35, -954.96, 684.14, -962.01, 712.95, -965.04, 741.84, -976.51, 766.84 },
	{ kind = "den", den = 3, 666.38, -368.37, 670.35, -422.82, 740.15, -428.01, 738.2, -457.57, 732.54, -487.15, 724.75, -516.74, 716.95, -546.34, 711.3, -575.92, 709.34, -605.47, 711.66, -635.01, 717.69, -664.51, 725.85, -694.01, 734.01, -723.5, 740.03, -753.01, 742.35, -782.54, 744.82, -809.93 },
	{ kind = "den", den = 4, 373.31, 478.8, 358.04, 531.21, 421.65, 560.43, 449.17, 575.13, 480.07, 585.12, 511.06, 594.98, 538.58, 609.68, 560.62, 632.07, 577.76, 661.32, 592.95, 693.31, 610.09, 722.56, 632.13, 744.95, 659.66, 759.65, 690.65, 769.51, 721.54, 779.5, 749.07, 794.2, 771.32, 810.37 },
	{ kind = "den", den = 5, 43.65, 364.72, -0.96, 396.19, 30.58, 458.68, 19.17, 484.84, 3.83, 509.71, -12.39, 534.3, -26.06, 559.72, -34.92, 586.72, -38.97, 615.29, -40.46, 644.71, -42.84, 673.83, -49.14, 701.67, -46.65, 729.05 },
	{ kind = "den", den = 6, -292.7, 88.43, -306.51, 35.62, -376.1, 43.21, -406.37, 41.2, -437.16, 42.94, -468.25, 46.85, -499.35, 50.76, -530.14, 52.51, -560.41, 50.49, -590.07, 44.15, -619.21, 34.04, -648.05, 21.77, -676.89, 9.5, -706.03, -0.6, -735.69, -6.95, -757.51, -23.68 },
	{ kind = "den", den = 7, 308.43, 93.24, 342.95, 50.95, 403.08, 86.79, 431.22, 77.47, 460.87, 71.75, 491.27, 67.81, 521.41, 63.26, 550.37, 55.91, 577.61, 44.45, 603.12, 28.88, 627.44, 10.51, 651.51, -8.47, 676.33, -25.67, 702.67, -39.27, 729.96, -35.88 },
	{ kind = "den", den = 8, -294.86, -324.99, -275.47, -376.02, -336.55, -410.21, -317.91, -433.84, -294.58, -454.6, -270.41, -474.86, -249.91, -497.36, -236.24, -524, -229.75, -555.02, -227.82, -588.82, -225.89, -622.61, -219.4, -653.63, -205.73, -680.28, -185.24, -702.77, -161.07, -723.03, -137.73, -743.8, -119.1, -767.42, -120.43, -794.89 },
	{ kind = "den", den = 9, -292.7, 88.43, -294.8, 142.98, -364.38, 150.57, -372.62, 179.06, -377.02, 209.01, -379.96, 239.53, -384.37, 269.49, -392.6, 297.97, -405.58, 324.63, -422.39, 349.82, -440.66, 374.44, -457.48, 399.62, -470.45, 426.28, -492.79, 442.32 },
	{ kind = "den", den = 10, 70.71, -70.71, 86.15, -97.06, 98.45, -125.58, 108.93, -155.34, 119.42, -185.1, 131.72, -213.62, 147.16, -239.97, 166.24, -263.82, 188.46, -285.51, 212.49, -305.95, 236.53, -326.4, 258.75, -348.09, 277.83, -371.94, 285.35, -398.39 },
	{ kind = "den", den = 11, -70.71, -70.71, -89.27, -95.43, -104.78, -122.84, -118.77, -151.58, -133.28, -179.87, -150.18, -206.06, -170.55, -229.17, -194.42, -249.22, -220.66, -267.17, -247.42, -284.66, -272.67, -303.48, -294.86, -324.99, -318.86, -338.43 },
	{ kind = "den", den = 12, 43.65, 364.72, 95.46, 347.53, 127, 410.02, 155.09, 415.07, 184.29, 416.15, 213.74, 416.32, 242.47, 419.09, 269.84, 426.73, 295.85, 439.25, 321.13, 454.36, 346.67, 468.57, 373.31, 478.8, 398.3, 490.28 },
	{ kind = "den", den = 13, -735.69, -6.95, -709.18, -54.67, -764.72, -97.26, -782.59, -121.12, -803.77, -142.87, -826.59, -163.59, -848.85, -184.66, -868.52, -207.37, -884.41, -232.48, -896.52, -259.98, -906.04, -289.11, -914.99, -318.6, -925.59, -347.06, -939.51, -373.41, -955.89, -395.5 },
	{ kind = "den", den = 14, -100, 0, -126.03, 15.9, -150.19, 35.87, -175.02, 54.38, -202.55, 67.02, -232.78, 73.76, -263.67, 79.06, -292.7, 88.43, -320.04, 91.41 },
	{ kind = "den", den = 15, 100, 0, 124.83, 14.4, 147.91, 32.69, 171, 50.98, 195.82, 65.38, 223.11, 74.29, 252.13, 79.31, 281.15, 84.33, 308.43, 93.24, 332.05, 107.32 },
	{ kind = "den", den = 16, -470.45, 426.28, -508.44, 387.08, -565.31, 427.89, -595.82, 426, -626.89, 428.1, -658.24, 432.17, -689.5, 435.56, -720.32, 435.85, -750.5, 431.59, -780.03, 422.77, -809.12, 410.85, -838.12, 398.26, -867.4, 387.64, -897.24, 381.01, -923.9, 387.74 },
	{ kind = "den", den = 17, -470.45, 426.28, -445.47, 474.82, -502.34, 515.63, -492.28, 545.62, -477.76, 574.57, -462.24, 603.28, -449.62, 632.68, -442.47, 663.34, -440.77, 695.28, -441.98, 727.9, -442.19, 760.28, -437.94, 791.63, -431.01, 818.24 },
	{ kind = "den", den = 18, -294.86, -324.99, -275.47, -376.02, -336.55, -410.21, -351.06, -436.16, -368.76, -460.6, -388.5, -484.08, -408.67, -507.34, -427.57, -531.21, -443.78, -556.36, -456.5, -583.16, -465.73, -611.62, -472.28, -641.36, -477.55, -671.7, -483.25, -701.83, -491, -730.99, -501.92, -758.65, -524.32, -774.6 },
	{ kind = "den", den = 19, 0, 100, 2.06, 129.87, -0.14, 160.45, -3.32, 191.19, -3.71, 221.46, 1.14, 250.87, 11.23, 279.42, 24.1, 307.51, 36.01, 335.76, 43.65, 364.72, 56.04, 389.27 },
	{ kind = "den", den = 20, 277.83, -371.94, 331.96, -364.86, 351.11, -432.19, 379.32, -424.13, 406.75, -412.29, 433.81, -398.58, 461, -385.5, 488.79, -375.38, 517.45, -369.58, 546.98, -368.1, 577.12, -369.57, 607.38, -371.68, 637.26, -371.92, 666.38, -368.37, 693.8, -370.41 },
}
local BLOCKERS = { -- sightline breakers {asset, x, z, yaw, scale, den (spot dressing) or 0}
	{ "hd_mesa_l", -987.66, -837.76, -105.28, 2.2, 1 },
	{ "hd_mesa_m", -952.92, -777.75, 67.81, 1.6, 1 },
	{ "hd_mesa_l", -37.73, 827.15, 20.67, 2.2, 5 },
	{ "hd_mesa_m", 16.59, 784.06, 225.81, 1.6, 5 },
	{ "hd_mesa_l", -572.82, 499.75, -61.87, 2.2, 9 },
	{ "hd_mesa_m", -508.13, 524.71, 249.75, 1.6, 9 },
	{ "hd_mesa_l", -1014.54, -474.63, -150.27, 2.2, 13 },
	{ "hd_mesa_m", -945.32, -478.64, 259.86, 1.6, 13 },
	{ "hd_mesa_l", -406.19, 913.56, 9.96, 2.2, 17 },
	{ "hd_mesa_m", -471.89, 891.4, 346.18, 1.6, 17 },
	{ "hd_mesa_m", -836.75, -409.49, 350.79, 1.84, 0 },
	{ "hd_mesa_l", -378.45, -836.69, 287.57, 1.8, 0 },
	{ "hd_mesa_l", -721.85, -666.04, 53.51, 1.7, 0 },
	{ "hd_mesa_l", -875.29, 310, 328.49, 2.39, 0 },
	{ "hd_mesa_m", -612.35, 808.52, 228.95, 2.56, 0 },
	{ "hd_mesa_l", 725.79, -274.21, 186, 2.37, 0 },
	{ "hd_mesa_l", 316.2, -823.19, 53.99, 1.63, 0 },
	{ "hd_mesa_l", 532.54, -624.34, 147.03, 2.03, 0 },
	{ "hd_mesa_l", 473.07, 809.12, 334.86, 1.92, 0 },
	{ "hd_mesa_m", 771.53, 240.79, 235.59, 1.99, 0 },
	{ "hd_mesa_m", 664.13, 697.41, 346.69, 2.29, 0 },
	{ "hd_mesa_l", 660.46, 605.13, 200.48, 1.71, 0 },
	{ "hd_mesa_m", 451.79, 625.56, 292.28, 1.93, 0 },
	{ "hd_mesa_l", -335.04, 560.8, 116.98, 1.85, 0 },
	{ "hd_mesa_m", 178.59, 631.27, 104.97, 2.57, 0 },
	{ "hd_mesa_l", -143.32, 502.58, 2.79, 2.18, 0 },
	{ "hd_mesa_l", 117.96, 519.75, 270.63, 2.29, 0 },
	{ "hd_mesa_l", -163.43, 766.6, 139.19, 1.96, 0 },
	{ "hd_mesa_l", 32.18, 557.64, 327.75, 1.62, 0 },
	{ "hd_mesa_l", -657.72, 197.11, 175.45, 2.17, 0 },
	{ "hd_mesa_l", -503.2, -239.67, 165.85, 2.21, 0 },
	{ "hd_mesa_l", -648.63, -482.87, 61.52, 2.32, 0 },
	{ "hd_mesa_l", 472.09, -275.71, 44.32, 2.29, 0 },
	{ "hd_mesa_m", 597.98, 193.87, 357.77, 2.57, 0 },
	{ "hd_mesa_l", 292.78, 263.59, 119.03, 1.97, 0 },
	{ "hd_mesa_m", 39.86, -666.16, 343.24, 2.4, 0 },
	{ "hd_mesa_l", -272.83, -821.98, 292.51, 1.92, 0 },
	{ "hd_mesa_m", -400.83, -95.57, 70, 2.11, 0 },
	{ "hd_mesa_m", -464.55, 329.62, 60.01, 2.1, 0 },
	{ "hd_mesa_m", -316.9, 455.63, 16.5, 2.53, 0 },
	{ "hd_mesa_l", -134.73, -382.39, 350.32, 2.09, 0 },
	{ "hd_mesa_m", 100.01, -257.09, 3.03, 2, 0 },
	{ "hd_mesa_m", 335.18, -102.76, 349.75, 1.95, 0 },
	{ "hd_mesa_m", 156.17, 139.17, 346.53, 2.42, 0 },
	{ "hd_mesa_m", -331.53, -167.01, 16.23, 2.41, 0 },
	{ "hd_mesa_l", -196.21, -80.04, 116.46, 1.66, 0 },
	{ "hd_mesa_l", -86.68, 236.3, 149.1, 1.99, 0 },
	{ "hd_mesa_l", 373, 329.69, 227.54, 1.72, 0 },
	{ "hd_mesa_m", -662.22, -152.09, 268.35, 2.36, 0 },
	{ "hd_mesa_l", -941.85, 53.09, 11.71, 1.86, 0 },
	{ "hd_mesa_l", -833.64, -543.5, 108.56, 2.27, 0 },
	{ "hd_mesa_l", -534.4, 194.42, 247.35, 1.75, 0 },
	{ "hd_mesa_m", -375.91, 397.97, 15.33, 1.92, 0 },
	{ "hd_mesa_m", -187.28, 205.98, 205.78, 2.1, 0 },
	{ "hd_mesa_l", 199.6, 291.35, 79.62, 1.99, 0 },
	{ "hd_mesa_m", 475.33, -70.12, 138.12, 2.19, 0 },
	{ "hd_mesa_l", -574.36, 687.17, 246.27, 1.94, 0 },
	{ "hd_mesa_l", -214.26, 642, 212.4, 1.85, 0 },
	{ "hd_mesa_m", 511.38, -498.48, 87.31, 2.06, 0 },
	{ "hd_mesa_s", -861.05, -636.26, 222.33, 1.59, 0 },
	{ "hd_mesa_m", -512.47, -58.59, 44.98, 1.58, 0 },
	{ "hd_mesa_m", -888.56, -364.63, 59.11, 1.63, 0 },
	{ "hd_mesa_s", 527.93, -868.43, 76.75, 1.5, 0 },
	{ "hd_mesa_s", -377.29, 747.45, 184.49, 1.98, 0 },
	{ "hd_mesa_s", 733.68, 520.78, 118.08, 1.64, 0 },
	{ "hd_mesa_m", -1025.84, 13.34, 92.54, 1.56, 0 },
	{ "hd_mesa_m", -129.73, 855.59, 13, 1.54, 0 },
	{ "hd_mesa_s", -429.46, 422.3, 255.63, 2.36, 0 },
	{ "hd_mesa_m", 794.83, 671.34, 341.99, 2.12, 0 },
	{ "hd_mesa_s", -279.13, 588.42, 359.58, 1.86, 0 },
}
local SIGNS = { -- trail signposts {x, z, pointX, pointZ, text}
	{ 102.68, 7.34, 124.83, 14.4, "DENS 7 15" },
	{ -4.57, 106.33, 2.06, 129.87, "DENS 4 5 12 19" },
	{ -107.73, -1.14, -126.03, 15.9, "DENS 2 6 9 13 14 16 17" },
	{ -70.32, -78.51, -89.27, -95.43, "DENS 1 8 11 18" },
	{ 78.06, -73.36, 86.15, -97.06, "DENS 3 10 20" },
	{ -506.25, -762.81, -539.77, -719.31, "DENS 1" },
	{ -903.21, 381.61, -891.77, 435.32, "DENS 2" },
	{ 672.36, -367.93, 670.35, -422.82, "DENS 3" },
	{ 367.55, 477.12, 358.04, 531.21, "DENS 4" },
	{ 40.19, 359.81, -0.96, 396.19, "DENS 5" },
	{ -286.9, 86.91, -306.51, 35.62, "DENS 6 13" },
	{ 313.08, 97.04, 342.95, 50.95, "DENS 7" },
	{ -289.25, -322.86, -275.47, -376.02, "DENS 8" },
	{ -298.7, 88.2, -294.8, 142.98, "DENS 2 9 16 17" },
	{ 45.54, 370.41, 95.46, 347.53, "DENS 4 12" },
	{ -730.45, -4.03, -709.18, -54.67, "DENS 13" },
	{ -466.14, 422.11, -508.44, 387.08, "DENS 2 16" },
	{ -475.79, 429.03, -445.47, 474.82, "DENS 17" },
	{ -289.25, -322.86, -275.47, -376.02, "DENS 1 18" },
	{ 277.05, -365.99, 331.96, -364.86, "DENS 3 20" },
}
local PONDS = { -- oasis ponds {x, z, den, side (+1 = plot-local +X)}, r 15, water y -0.8
	{ 826.11, 783.44, 4, 1 }, -- trail 61 studs away
	{ -175.75, -820.73, 8, 1 }, -- trail 61 studs away
	{ 446.74, 453.11, 12, 1 }, -- trail 61 studs away
	{ -964.76, 342.37, 16, -1 }, -- trail 61 studs away
	{ 726.23, -318.68, 20, -1 }, -- trail 61 studs away
}

local log = {}
local function say(s) table.insert(log, s); print("[Dressing] " .. s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local function yaw(deg) return CFrame.Angles(0, math.rad(deg), 0) end

------------------------------------------------------------------------------------------------ 1. templates
local KIT = SS:WaitForChild("_IncomingHollowDressing"):FindFirstChildWhichIsA("Model")
assert(KIT, "insert asset 81127111947233 into ServerStorage._IncomingHollowDressing")
local function sa(set, alpha)
	local s = Instance.new("SurfaceAppearance")
	s.ColorMap = "rbxassetid://" .. set.C
	if set.N then s.NormalMap = "rbxassetid://" .. set.N end
	if set.R then s.RoughnessMap = "rbxassetid://" .. set.R end
	if set.M then s.MetalnessMap = "rbxassetid://" .. set.M end
	if alpha then s.AlphaMode = Enum.AlphaMode.Transparency end
	return s
end
local FAM = {
	HollowSand = sa(IMG.sand), HollowSandstone = sa(IMG.stone), Desert = sa(IMG.desert), HollowProps = sa(IMG.props),
	SignBoard = sa(IMG.props), HollowScrub = sa(IMG.scrub, true), HollowAdobe = sa({ C = IMG.adobe.C, N = IMG.sand.N, R = IMG.sand.R }),
}
local TPL = {}
for _, p in KIT:GetDescendants() do
	if p:IsA("MeshPart") then
		local fam = p.Name:match("_(%a+)$")
		local asset = p.Name:sub(1, #p.Name - #fam - 1)
		for _, c in p:GetChildren() do if c:IsA("SurfaceAppearance") then c:Destroy() end end
		if fam == "Bulbs" then
			p.Material, p.Color = Enum.Material.Neon, RGB(255, 214, 150)
		elseif fam == "Paint" then
			p.Material, p.Color = Enum.Material.Metal, RGB(74, 66, 62)
		else
			FAM[fam]:Clone().Parent = p
		end
		p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery = true, false, false, false
		p.CollisionFidelity = if HULL[asset] then Enum.CollisionFidelity.Hull else Enum.CollisionFidelity.Box
		pcall(function() p.RenderFidelity = Enum.RenderFidelity.Automatic end)
		if fam == "HollowScrub" then pcall(function() p.DoubleSided = true end); p.Transparency = 0 end
		p.CastShadow = math.max(p.Size.X, p.Size.Y, p.Size.Z) >= 4 and not HULL[asset] and not asset:find("boardwalk")
		TPL[asset] = TPL[asset] or {}
		table.insert(TPL[asset], p)
	end
end
-- den kit shrubs use the same scrub atlas: move them to v2 too
for _, d in WS.StaticGeometry:GetDescendants() do
	if d:IsA("SurfaceAppearance") and d.Parent:IsA("MeshPart") and d.Parent.Name:match("_HollowScrub$") then
		d.ColorMap, d.NormalMap, d.RoughnessMap = FAM.HollowScrub.ColorMap, FAM.HollowScrub.NormalMap, FAM.HollowScrub.RoughnessMap
	end
end

------------------------------------------------------------------------------------------------ 2. root, parking
local SG = WS.StaticGeometry
local old = SG:FindFirstChild("HollowDressing"); if old then old:Destroy() end
local ROOT = Instance.new("Model"); ROOT.Name = "HollowDressing"; ROOT.Parent = SG
local pendHub = folder(folder(SS, "PendingAssets"), "DenKit_OldHubDressing")
local oldHub = SG:FindFirstChild("DenKit") and SG.DenKit:FindFirstChild("HubDressing")
if oldHub then oldHub.Parent = pendHub end
local function group(name, mode)
	local m = Instance.new("Model"); m.Name = name
	if mode then pcall(function() m.ModelStreamingMode = Enum.ModelStreamingMode[mode] end) end
	m.Parent = ROOT; return m
end

local nMesh, nBox, nLight, nPlate = 0, 0, 0, 0
local function plate(parent, cf, w, h, face, text)
	local p = Instance.new("Part")
	p.Name = "SignPlate"
	p.Size, p.CFrame = V3(w, h, 0.05), cf
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow, p.Transparency = true, false, false, false, false, 1
	local g = Instance.new("SurfaceGui")
	g.Face = Enum.NormalId[face]
	pcall(function() g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud; g.PixelsPerStud = 40; g.LightInfluence = 0.6 end)
	local t = Instance.new("TextLabel")
	t.Size, t.BackgroundTransparency, t.TextScaled, t.Font, t.Text = UDim2.fromScale(1, 1), 1, true, Enum.Font.FredokaOne, text
	t.TextColor3, t.TextStrokeColor3, t.TextStrokeTransparency = RGB(255, 246, 226), RGB(60, 36, 20), 0
	t.Parent = g
	g.Parent = p
	p.Parent = parent
	nPlate += 1
end
-- inside = true: walkable hull pieces collide; false (outside the play area): no collision at all
local function put(asset, pivotCF, parent, inside)
	local m = Instance.new("Model")
	m.Name = asset
	for _, t in assert(TPL[asset], "no template " .. asset) do
		local c = t:Clone()
		c.CFrame = pivotCF * CF(CENTRE[t.Name]) * ROT
		if HULL[asset] and inside then c.CanCollide = true; c.CanQuery = true end
		c.Parent = m
		nMesh += 1
		if t.Name:match("_Bulbs$") then
			local l = Instance.new("PointLight")
			l.Range, l.Brightness, l.Color, l.Shadows = 12, 0.8, RGB(255, 214, 150), false
			l.Parent = c
			nLight += 1
		end
	end
	if inside then
		for _, b in BOXES[asset] or {} do
			local p = Instance.new("Part")
			p.Name = "Col_" .. b[1]
			p.Size, p.CFrame = V3(b[2], b[3], b[4]), pivotCF * CF(b[5], b[6], b[7])
			p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow, p.Transparency = true, true, true, false, false, 1
			p.Parent = m
			nBox += 1
		end
	end
	local sb = SIGNBOARD[asset]
	if sb and SIGN_TEXT[asset] then
		plate(m, pivotCF * CF(sb[1] + V3(0, 0, sb[2].Z / 2 + 0.05)), sb[2].X * 0.92, sb[2].Y * 0.86, "Back", SIGN_TEXT[asset])
		if asset == "hd_arrival_arch" then
			plate(m, pivotCF * CF(sb[1] - V3(0, 0, sb[2].Z / 2 + 0.05)), sb[2].X * 0.92, sb[2].Y * 0.86, "Front", SIGN_TEXT[asset])
		end
	end
	m.WorldPivot = pivotCF
	m.Parent = parent
	return m
end
local rpT = RaycastParams.new(); rpT.FilterType = Enum.RaycastFilterType.Include; rpT.FilterDescendantsInstances = { WS.Terrain }
local function groundY(x, z)
	local hit = WS:Raycast(V3(x, 150, z), V3(0, -300, 0), rpT)
	return if hit then hit.Position.Y else 0
end
local function at(x, z, deg, sink) return CF(x, groundY(x, z) - (sink or 0), z) * yaw(deg or 0) end
-- yaw that turns local +X toward (dx, dz) / local +Z toward (dx, dz)
local function yawX(dx, dz) return math.deg(math.atan2(-dz, dx)) end
local function yawZ(dx, dz) return math.deg(math.atan2(dx, dz)) end


------------------------------------------------------------------------------------------------ 3. keep-out map (2D, hashed)
local CELL = 64
local OCC = {} -- cell key -> { {cf, hx, hz, circle?} }
local function occAdd(o, reach)
	local p = o[1].Position
	for gx = math.floor((p.X - reach) / CELL), math.floor((p.X + reach) / CELL) do
		for gz = math.floor((p.Z - reach) / CELL), math.floor((p.Z + reach) / CELL) do
			local k = gx * 4096 + gz
			OCC[k] = OCC[k] or {}
			table.insert(OCC[k], o)
		end
	end
end
local function occRect(cf, hx, hz) occAdd({ cf, hx, hz }, math.sqrt(hx * hx + hz * hz)) end
local function occCircle(x, z, r) occAdd({ CF(x, 0, z), r, r, true }, r) end
local function free(x, z, r)
	local list = OCC[math.floor(x / CELL) * 4096 + math.floor(z / CELL)]
	if not list then return true end
	for _, o in list do
		local rel = o[1]:PointToObjectSpace(V3(x, o[1].Y, z))
		if o[4] then
			if V3(rel.X, 0, rel.Z).Magnitude < o[2] + r then return false end
		elseif math.abs(rel.X) < o[2] + r and math.abs(rel.Z) < o[3] + r then
			return false
		end
	end
	return true
end
local plots = CS:GetTagged("DenPlot")
local TOPS = {}
for _, plot in plots do
	local top = plot.PrimaryPart.CFrame * CF(0, 0.5, 0)
	TOPS[plot:GetAttribute("PlotIndex")] = top
	occRect(top, 26, 26)
end
local SEGS = {} -- every trail segment {a, b} (y 0)
for _, t in TRAILS do
	for k = 1, (#t) // 2 - 1 do
		local a, b = V3(t[2 * k - 1], 0, t[2 * k]), V3(t[2 * k + 1], 0, t[2 * k + 2])
		table.insert(SEGS, { a, b, t.den })
		local mid, len = (a + b) / 2, (b - a).Magnitude
		occRect(CFrame.lookAt(mid, b), 7, len / 2 + 2)
	end
end
occCircle(0, -210, 50) -- arena (den kit)
local function trailClear(x, z)
	local m = math.huge
	for _, sg in SEGS do
		local a, b = sg[1], sg[2]
		local v = b - a
		local t = math.clamp(((x - a.X) * v.X + (z - a.Z) * v.Z) / (v.X * v.X + v.Z * v.Z + 1e-6), 0, 1)
		m = math.min(m, math.sqrt((x - a.X - t * v.X) ^ 2 + (z - a.Z - t * v.Z) ^ 2))
	end
	return m
end
for _, t in { "TrolleyPad", "TunnelArrival", "HollowMarket", "UpgradeBoard", "GadgetBurrow", "GadgetBench" } do
	for _, m in CS:GetTagged(t) do local p = m:GetPivot(); occCircle(p.X, p.Z, 10) end
end
for _, s in WS:GetDescendants() do if s:IsA("SpawnLocation") then occCircle(s.Position.X, s.Position.Z, 8) end end

------------------------------------------------------------------------------------------------ 4. hub structures + dressing
local hub = group("Hub", "Atomic")
for _, h in HUB_LAYOUT do
	put(h[1], CF(h[2], h[3], h[4]) * yaw(h[5]), hub, true)
	local sz = 0
	for _, t in TPL[h[1]] do sz = math.max(sz, t.Size.X, t.Size.Z) end
	occCircle(h[2], h[4], math.min(sz / 2, 13))
end
do -- "TO CRUMBTON" signpost beside the town trolley, top board points at it
	local x, z = 58, -46
	local m = put("hd_signpost_crumbton", CF(x, 0, z) * yaw(yawX(36 - x, -60 - z)), hub, true)
	for _, b in SIGNPOST_PLATES.hd_signpost_crumbton do
		plate(m, m.WorldPivot * CF(b[1]), b[2] * 0.95, b[3] * 0.9, b[4], if b[5] == 1 then "TO CRUMBTON" else "DENS")
	end
	occCircle(x, z, 4)
end
local function signA(x, z, towardX, towardZ, text, parent)
	local m = put("hd_signpost_a", CF(x, groundY(x, z), z) * yaw(yawX(towardX - x, towardZ - z)), parent, true)
	for _, b in SIGNPOST_PLATES.hd_signpost_a do plate(m, m.WorldPivot * CF(b[1]), b[2] * 0.95, b[3] * 0.9, b[4], text) end
	occCircle(x, z, 3)
end
signA(9, -112, 0, -210, "BURROW RING", hub)
local HUBPROPS = {
	{ "hd_lantern_post", -8, -28, 0 }, { "hd_lantern_post", -8, 28, 180 }, { "hd_lantern_post", 22, 28, 180 },
	{ "hd_lantern_post", 72, -8, 270 }, { "hd_lantern_post", 62, 46, 270 }, { "hd_lantern_post", -44, 62, 0 },
	{ "hd_lantern_post", -66, -16, 90 },
	{ "hd_shade_sail_a", -20, 46, 10 }, { "hd_shade_sail_b", 30, 50, -15 }, { "hd_shade_sail_a", -62, 26, 80 },
	{ "hd_clay_pot_a", 27, 12, 0 }, { "hd_clay_pot_b", 37, 12, 40 }, { "hd_clay_pot_c", 27, -12, 0 }, { "hd_clay_pot_a", 37, -12, 70 },
	{ "hd_clay_pot_b", 6, -20, 0 }, { "hd_clay_pot_c", 67, -16, 0 }, { "hd_clay_pot_a", 46, 36, 0 }, { "hd_clay_pot_b", 66, 36, 0 },
	{ "hd_wagon", 66, -44, 80 }, { "hd_log_pile", -60, 44, 20 }, { "hd_log_pile", 54, 60, -30 },
	{ "hd_cookie_crates", -34, -64, 0 }, { "hd_cookie_crates", 70, 22, 90 }, { "hd_honey_jar", 4, -30, 0 },
	{ "hd_honey_jar", -44, -60, 30 }, { "hd_honey_jar", 68, -28, 0 }, { "hd_sugar_sacks", -26, -50, 15 },
	{ "hd_sugar_sacks", 56, 42, -20 }, { "hd_ocotillo", -60, 60, 0 }, { "hd_ocotillo", 46, 74, 40 },
	{ "hd_prickly_pear", -50, -72, 0 }, { "hd_prickly_pear", -62, -56, 60 }, { "hd_barrel_cactus", 6, 62, 0 },
	{ "hd_barrel_cactus", 34, 64, 30 }, { "hd_barrel_cactus", -70, 32, 0 }, { "hd_desert_willow", -40, 30, 0 },
	{ "hd_wildflowers_a", -34, 36, 0 }, { "hd_wildflowers_b", 14, 40, 0 }, { "hd_wildflowers_a", 50, 66, 90 },
	{ "hd_grass_tuft", -46, 24, 0 }, { "hd_grass_tuft", -30, 60, 0 }, { "hd_grass_tuft", 0, 46, 0 }, { "hd_grass_tuft", 64, 10, 0 },
	{ "hd_grass_tuft", -60, -28, 0 }, { "hd_grass_tuft", 40, -46, 0 },
}
local skipped = 0
for _, h in HUBPROPS do
	if free(h[2], h[3], 2) then
		put(h[1], CF(h[2], 0, h[3]) * yaw(h[4]), hub, true)
		occCircle(h[2], h[3], 3)
	else
		skipped += 1
	end
end
for _, h in { { "hd_wind_chime", -18, 7.6, 47 }, { "hd_wind_chime", 32, 7.4, 51 }, { "hd_lantern_hanging", -22, 7.8, 45 },
	{ "hd_lantern_hanging", 28, 7.6, 49 }, { "hd_lantern_hanging", -61, 7.8, 25 }, { "hd_wind_chime", 33, 9.6, -20.6 }, { "hd_wind_chime", 43, 9.6, -20.6 } } do
	put(h[1], CF(h[2], h[3], h[4]), hub, false)
end
say(("hub placed (%d props skipped: on a trail)"):format(skipped))
task.wait()

------------------------------------------------------------------------------------------------ 5. trail furniture
local trailM = group("TrailFurniture")
for _, s in SIGNS do signA(s[1], s[2], s[3], s[4], s[5], trailM) end
local nLamp, nPlank = 0, 0
for _, t in TRAILS do
	if t.kind ~= "den" then continue end
	local acc, side = 0, 1
	for k = 1, (#t) // 2 - 1 do
		local a, b = V3(t[2 * k - 1], 0, t[2 * k]), V3(t[2 * k + 1], 0, t[2 * k + 2])
		acc += (b - a).Magnitude
		if acc >= 150 then
			local dir = (b - a).Unit
			local p = b + V3(-dir.Z, 0, dir.X) * 11 * side
			if free(p.X, p.Z, 1.5) then
				put("hd_lantern_post", CF(p.X, groundY(p.X, p.Z), p.Z) * yaw(yawX(b.X - p.X, b.Z - p.Z)), trailM, true)
				occCircle(p.X, p.Z, 2)
				nLamp += 1; acc = 0; side = -side
			end
		end
	end
end
-- boardwalk planks at the hub exits that lead to dens (first 2 legs from the ring)
for _, t in TRAILS do
	if t.kind == "den" and math.abs(math.sqrt(t[1] ^ 2 + t[2] ^ 2) - 100) < 1 then
		local a, b = V3(t[1], 0, t[2]), V3(t[3], 0, t[4])
		local dir = (b - a).Unit
		for k = 0, 2 do
			local p = a + dir * (6 + 7.8 * k)
			put("hd_boardwalk_straight", CF(p.X, groundY(p.X, p.Z) - 0.2, p.Z) * yaw(yawX(dir.X, dir.Z)), trailM, true)
			nPlank += 1
		end
	end
end
say(("trails: %d signposts, %d lanterns, %d hub-exit planks"):format(#SIGNS, nLamp, nPlank))
task.wait()

------------------------------------------------------------------------------------------------ 6. den spots
local spotsM = group("DenSpots")
local nSpot = 0
for i, p in PLOTS do
	local top = TOPS[i]
	if not top then continue end
	local m = Instance.new("Model"); m.Name = ("DenSpot_%02d_%s"):format(i, p[4]); m.Parent = spotsM
	local function L(lx, lz, dy) local w = top * CF(lx, 0, lz); return CF(w.X, groundY(w.X, w.Z) - (dy or 0), w.Z) end
	local base = p[3]
	put("hd_lantern_post", L(7, -25) * yaw(base + 90), m, true); nSpot += 1
	if p[4] == "canyon" then
		for _, x in { -32, 0, 32 } do put("hd_cliff_straight", L(x, 39, 0.6) * yaw(base + 180), m, true); nSpot += 1 end
		for _, z in { 22, -10 } do
			put("hd_cliff_straight", L(-39, z, 0.6) * yaw(base + 90), m, true)
			put("hd_cliff_straight", L(39, z, 0.6) * yaw(base - 90), m, true)
			nSpot += 2
		end
		put("hd_cliff_end", L(-39, -26 + 16, 0.6) * yaw(base + 90), m, false)
	elseif p[4] == "dune" then
		for _, d in { { "hd_dune_a", -64, 4, 1.8 }, { "hd_dune_a", 64, 4, 1.8 }, { "hd_dune_b", 0, 64, 2.2 }, { "hd_sand_drift", 28, 34, 1 }, { "hd_sand_drift", -28, 34, 1 } } do
			local w = L(d[2], d[3], 0.3)
			local half = ({ hd_dune_a = 15, hd_dune_b = 10.5, hd_sand_drift = 20 })[d[1]] * d[4]
			if trailClear(w.X, w.Z) > half + 6 then -- a child trail may detour round the plot
				local mm = put(d[1], w * yaw(base + (d[2] < 0 and 15 or -15)), m, true)
				if d[4] ~= 1 then mm:ScaleTo(d[4]) end
				nSpot += 1
			end
		end
	elseif p[4] == "oasis" then
		local side = 1
		for _, q in PONDS do if q[3] == i then side = q[4] end end
		local function S(lx, lz) return L(side * lx, lz) end
		for _, d in { { "hd_desert_willow", 36, 26 }, { "hd_desert_willow", 74, -4 }, { "hd_desert_willow", 70, 28 },
			{ "hd_wildflowers_a", 40, -8 }, { "hd_wildflowers_b", 62, 28 }, { "hd_wildflowers_a", 72, 12 }, { "hd_grass_tuft", 38, 14 },
			{ "hd_grass_tuft", 46, 28 }, { "hd_grass_tuft", 66, -8 }, { "hd_grass_tuft", 74, 20 }, { "hd_barrel_cactus", 34, -6 },
			{ "hd_clay_pot_b", 30, 4 } } do
			put(d[1], S(d[2], d[3]) * yaw(math.random(0, 359)), m, true); nSpot += 1
		end
		-- pier into the pond from the plot side
		for k = 0, 1 do
			local w = top * CF(side * (36 + 7.8 * k), 0, 8)
			put("hd_boardwalk_straight", CF(w.X, -0.6, w.Z) * yaw(base), m, true); nSpot += 1
		end
	end
end
say(("den spots: %d pieces"):format(nSpot))
task.wait()

------------------------------------------------------------------------------------------------ 7. sightline blockers (mesas)
local blockM = group("Blockers")
local nBlock = 0
for _, b in BLOCKERS do
	local r = ({ hd_mesa_l = 20, hd_mesa_m = 15, hd_mesa_s = 8 })[b[1]] * b[5]
	if trailClear(b[2], b[3]) > r + 4 then -- den-spot mesas can sit on a detour round the plot
		local mm = put(b[1], at(b[2], b[3], b[4], 0.5), blockM, true)
		if b[5] ~= 1 then mm:ScaleTo(b[5]) end
		occCircle(b[2], b[3], r)
		nBlock += 1
	end
end
say(("blockers: %d of %d mesas (rest on a trail detour)"):format(nBlock, #BLOCKERS))
task.wait()

------------------------------------------------------------------------------------------------ 8. desert scatter
local scatterM = group("Scatter")
local rng = Random.new(20261208)
local SCATTER = { -- asset, count, keep radius, walkable hull inside?
	{ "hd_ocotillo", 30, 3 }, { "hd_prickly_pear", 30, 2.5 }, { "hd_barrel_cactus", 30, 2 }, { "hd_desert_willow", 6, 5 },
	{ "hd_dead_tree", 14, 3.5 }, { "hd_wildflowers_a", 16, 2.5 }, { "hd_wildflowers_b", 14, 2.5 }, { "hd_grass_tuft", 90, 1.2 },
	{ "hd_driftwood", 14, 4 }, { "hd_log_pile", 6, 3.5 }, { "hd_wagon", 3, 6.5 }, { "hd_cookie_crates", 8, 4.5 },
	{ "hd_honey_jar", 8, 2.5 }, { "hd_sugar_sacks", 8, 3.2 }, { "hd_clay_pot_a", 4, 1.2 }, { "hd_clay_pot_b", 4, 1.5 },
	{ "hd_clay_pot_c", 4, 1.1 }, { "hd_shade_sail_b", 2, 7 }, { "hd_shade_sail_a", 2, 7 },
	{ "hd_dune_a", 14, 16 }, { "hd_dune_b", 14, 12 }, { "hd_dune_c", 12, 8 }, { "hd_sand_drift", 10, 20 },
}
local nScatter = 0
for _, s in SCATTER do
	local placed, tries = 0, 0
	while placed < s[2] and tries < 1500 do
		tries += 1
		local x, z = rng:NextNumber(X0 + 24, X1 - 24), rng:NextNumber(Z0 + 24, Z1 - 24)
		if free(x, z, s[3]) then
			put(s[1], at(x, z, rng:NextNumber(0, 360), if HULL[s[1]] then 0.3 else 0), scatterM, true)
			occCircle(x, z, s[3] + 1)
			placed += 1; nScatter += 1
		end
	end
end
say(("scatter: %d pieces"):format(nScatter))
task.wait()

------------------------------------------------------------------------------------------------ 9. map edges (visual; the invisible edge walls collide)
local edges = group("Edges")
local EDGES = {
	{ X0, Z0, X1, Z0, 0, 1 }, { X0, Z1, X1, Z1, 0, -1 }, { X0, Z0, X0, Z1, 1, 0 }, { X1, Z0, X1, Z1, -1, 0 },
}
local nCliff = 0
for _, e in EDGES do
	local a, b = V3(e[1], 0, e[2]), V3(e[3], 0, e[4])
	local dir, len, n = (b - a).Unit, (b - a).Magnitude, V3(e[5], 0, e[6])
	local y = yawZ(n.X, n.Z)
	for k = 0, math.ceil(len / 32) - 1 do
		local p = a + dir * (16 + 32 * k) - n * 1.5
		put("hd_cliff_straight", CF(p.X, -0.6, p.Z) * yaw(y), edges, false)
		nCliff += 1
	end
end
for _, c in { { X0, Z0, 1, 1 }, { X0, Z1, 1, -1 }, { X1, Z0, -1, 1 }, { X1, Z1, -1, -1 } } do
	local nx, nz, best = c[3], c[4], 0
	for _, yy in { 0, 90, 180, 270 } do
		local cf = CFrame.Angles(0, math.rad(yy), 0)
		local zx, zz, xx, xz = -cf.LookVector.X, -cf.LookVector.Z, cf.RightVector.X, cf.RightVector.Z
		if (math.abs(zx) < 0.1 and math.abs(zz - nz) < 0.1 and math.abs(xx - nx) < 0.1)
			or (math.abs(zx - nx) < 0.1 and math.abs(zz) < 0.1 and math.abs(xz - nz) < 0.1) then best = yy end
	end
	local p = V3(c[1], 0, c[2]) + V3(nx, 0, nz) * 17.5
	put("hd_cliff_corner", CF(p.X, -0.6, p.Z) * yaw(best), edges, false)
	nCliff += 1
end
local orng = Random.new(77)
local OUTS = { { "hd_mesa_l", 30, 36, 1, 2.4 }, { "hd_mesa_m", 30, 26, 1, 2.2 }, { "hd_mesa_s", 20, 14, 1, 2 },
	{ "hd_dune_a", 40, 16, 1.2, 2.6 }, { "hd_dune_b", 30, 12, 1.2, 2.4 }, { "hd_sand_drift", 16, 20, 1, 2 },
	{ "hd_dead_tree", 10, 4, 0.9, 1.3 }, { "hd_ocotillo", 10, 3, 0.9, 1.3 } }
local spots, nOut = {}, 0
for _, o in OUTS do
	local placed, tries = 0, 0
	while placed < o[2] and tries < 1500 do
		tries += 1
		local x, z = orng:NextNumber(X0 - 420, X1 + 420), orng:NextNumber(Z0 - 420, Z1 + 420)
		local s = orng:NextNumber(o[4], o[5])
		local r = o[3] * s * 0.5
		local outside = x < X0 - 12 - r or x > X1 + 12 + r or z < Z0 - 12 - r or z > Z1 + 12 + r
		if outside then
			local ok = true
			for _, q in spots do if (q[1] - x) ^ 2 + (q[2] - z) ^ 2 < (q[3] + r) ^ 2 then ok = false; break end end
			if ok then
				local m = put(o[1], at(x, z, orng:NextNumber(0, 360), 0.4), edges, false)
				if s ~= 1 then m:ScaleTo(s) end
				table.insert(spots, { x, z, r })
				placed += 1; nOut += 1
			end
		end
	end
end
put("hd_canyon_arch", at(X0 - 60, 40, 90, 0.3), edges, false); nOut += 1
say(("edges: %d cliff pieces, %d outskirts pieces"):format(nCliff, nOut))

------------------------------------------------------------------------------------------------ 10. checks
local keep = {}
for _, t in { "BuildVolume", "DoorPath", "TrolleyPad", "TunnelArrival", "RideDock", "LoosePile" } do
	for _, inst in CS:GetTagged(t) do table.insert(keep, { t, inst }) end
end
for _, s in WS:GetDescendants() do if s:IsA("SpawnLocation") then table.insert(keep, { "Spawn", s }) end end
-- precise overlap (GetPartsInPart) of dressing colliders with every gameplay marker part
local op = OverlapParams.new(); op.FilterType = Enum.RaycastFilterType.Include; op.FilterDescendantsInstances = { ROOT }
local hits = {}
for _, k in keep do
	local parts = {}
	if k[2]:IsA("BasePart") then parts = { k[2] } else for _, d in k[2]:GetDescendants() do if d:IsA("BasePart") then table.insert(parts, d) end end end
	for _, kp in parts do
		for _, c in WS:GetPartsInPart(kp, op) do
			if c.CanCollide and c.Parent.Name ~= "hd_boardwalk_straight" then table.insert(hits, c.Parent.Name .. "." .. c.Name .. " x " .. k[1]) end
		end
	end
end
-- trails walkable: rays along every TrailNode link (knee + chest height); a collider on a trail gets parked
local pendX = folder(folder(SS, "PendingAssets"), "HollowDressing_Removed")
local nodes = {}
for _, n in CS:GetTagged("TrailNode") do nodes[n:GetAttribute("NodeId")] = n end
local cast = RaycastParams.new(); cast.FilterType = Enum.RaycastFilterType.Include; cast.RespectCanCollide = true
cast.FilterDescendantsInstances = { ROOT }
local blocked, parkedT = {}, {}
for id, n in nodes do
	for sid in string.gmatch(n:GetAttribute("Links"), "%d+") do
		local o = nodes[tonumber(sid)]
		if o and id < tonumber(sid) then
			for _, h in { 0.5, 3 } do
				local a, b = n.Position + V3(0, h, 0), o.Position + V3(0, h, 0)
				local hit = WS:Raycast(a, b - a, cast)
				if hit and hit.Instance.CanCollide and hit.Instance.Parent.Name ~= "hd_boardwalk_straight" then
					local m = hit.Instance.Parent
					while m and m.Parent and not m.Name:match("^hd_") do m = m.Parent end
					if m and not parkedT[m] then parkedT[m] = true; table.insert(blocked, m:GetFullName()) end
				end
			end
		end
	end
end
for m in parkedT do m:SetAttribute("ParkedFrom", m.Parent:GetFullName()); m:SetAttribute("ParkedWhy", "trail"); m.Parent = pendX end
local mp, bp, lights = 0, 0, 0
for _, d in WS:GetDescendants() do
	if d:IsA("MeshPart") then mp += 1 end
	if d:IsA("BasePart") then bp += 1 end
	if d:IsA("PointLight") then lights += 1 end
end
say(("placed %d MeshParts, %d collision boxes, %d PointLights, %d sign plates"):format(nMesh, nBox, nLight, nPlate))
say(("keep-clear overlaps: %d %s"):format(#hits, table.concat(hits, "; "):sub(1, 500)))
say(("trail links clear; %d piece(s) parked off a trail: %s"):format(#blocked, table.concat(blocked, "; "):sub(1, 700)))
say(("workspace totals: %d MeshParts, %d BaseParts, %d PointLights"):format(mp, bp, lights))
return table.concat(log, "\n")
