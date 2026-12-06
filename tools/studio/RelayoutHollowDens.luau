--!nocheck
--[[
RelayoutHollowDens.luau  (world-builder, 2026-12-06, v2)  THE HOLLOW place only, Edit mode.
Owner (typed): "make sure that the dens in the hollow are spread out all over the desert, putting them really close
to each other makes the raiding part of the game too easy" (replaces the v1 organic ring).
Run order: BuildHollowLayout -> PlaceDenKit -> HideHollowGraybox -> RelayoutHollowDens -> PlaceHollowDressing.
STEP = "plots" | "terrain_a" | "terrain_b" | "terrain_c" | "nodes" | "all" (terrain is split so each Studio call
stays short).

Layout (generated offline, scratch script layout2.js, seeded; numbers in LAYOUT_STATS): desert x -1100..900,
z -950..950; hub (0, 0) unchanged; Burrow Ring arena moved to (0, -210) just north of the trolley station;
20 dens best-candidate scattered over the whole map (min 341 studs apart, nearest-neighbour avg 398, >= 320 from the
hub), each gate (local -Z) facing its trail, every heading different; spot types cycle mesa / canyon / dune / oasis
(PlaceHollowDressing builds the spot). Trails: a tree from a ring road (r 100) round the hub: each den hangs off the
nearest hub exit or a den closer to the hub; winding polylines, painted into the terrain as packed Ground (9 wide).
Walking at 18 studs/s: hub -> den 18..100 s (avg 54), den -> parent den 24..34 s; child trails detour round
the parent plot (0 trail/plot crossings).
Each DenPlot model (Atomic) moves as ONE rigid CFrame (base, kit, BuildVolume, DoorPath, DenDoor, LoosePile,
CrumbJar, RideDock, sign). BurrowRing volume = the whole desert (2000 x 60 x 1900); the hub stays safe through
HollowSafeZone (Util.inNoCombat). Hub boundary walls parked (hub is open to the trails); 4 invisible map-edge walls.
TrailNode parts (Interactables.Trails, tag TrailNode, NodeId, Links) for bot navigation (CONTRACTS §8d #18).
]]
local STEP = STEP or "all"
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
local X0, X1, Z0, Z1 = -1100, 900, -950, 950
local ARENA = Vector3.new(0, 0, -210)

local CS = game:GetService("CollectionService")
local SS = game:GetService("ServerStorage")
local WS = game:GetService("Workspace")
local V3, CF = Vector3.new, CFrame.new
local log = {}
local function say(s) table.insert(log, s); print("[Relayout] " .. s) end
local function folder(parent, name)
	local f = parent:FindFirstChild(name) or Instance.new("Folder"); f.Name = name; f.Parent = parent; return f
end
local function local2world(p, lx, lz)
	local y = math.rad(p[3])
	return p[1] + lx * math.cos(y) + lz * math.sin(y), p[2] - lx * math.sin(y) + lz * math.cos(y)
end

------------------------------------------------------------------------------------------------ plots, volumes, walls
if STEP == "plots" or STEP == "all" then
	for _, plot in CS:GetTagged("DenPlot") do
		local t = PLOTS[plot:GetAttribute("PlotIndex")]
		local base = plot.PrimaryPart
		if t and base then
			local k = plot:FindFirstChild("Kit") and plot.Kit:FindFirstChild("den_plot_base")
			if k then base.CFrame = k:GetPivot() * CF(0, -base.Size.Y / 2, 0) end -- undo the invisible-part lift
			plot:PivotTo(CF(t[1], 0.5, t[2]) * CFrame.Angles(0, math.rad(t[3]), 0))
			plot:SetAttribute("SpotType", t[4])
		end
	end
	local dk = WS.StaticGeometry:FindFirstChild("DenKit")
	local arena = dk and dk:FindFirstChild("BurrowRingArena")
	if arena then
		local c = arena:FindFirstChild("ring_arena_floor"):GetPivot().Position
		arena:PivotTo(arena:GetPivot() + V3(ARENA.X - c.X, 0, ARENA.Z - c.Z))
	end
	local ringVol = CS:GetTagged("BurrowRing")[1]
	ringVol.Size = V3(X1 - X0, 60, Z1 - Z0)
	ringVol.CFrame = CF((X0 + X1) / 2, 30.3, (Z0 + Z1) / 2)
	-- walls: park the hub + ring walls, add 4 invisible map-edge walls
	local geo = WS.StaticGeometry.HollowGeo
	local pend = folder(folder(SS, "PendingAssets"), "GrayboxHollow_Walls")
	for _, m in { geo:FindFirstChild("HubGeo"), geo:FindFirstChild("BurrowRingGeo") } do
		if m then for _, w in m:GetChildren() do if w:IsA("BasePart") and w.Name:find("Wall") then w.Parent = pend end end end
	end
	local edge = geo:FindFirstChild("MapEdgeWalls") or Instance.new("Model")
	edge.Name = "MapEdgeWalls"; edge:ClearAllChildren(); edge.Parent = geo
	for _, w in { { "Edge_N", (X0 + X1) / 2, Z0, X1 - X0 + 8, 4 }, { "Edge_S", (X0 + X1) / 2, Z1, X1 - X0 + 8, 4 },
		{ "Edge_W", X0, 0, 4, Z1 - Z0 + 8 }, { "Edge_E", X1, 0, 4, Z1 - Z0 + 8 } } do
		local p = Instance.new("Part")
		p.Name, p.Anchored, p.Size, p.CFrame = w[1], true, V3(w[4], 60, w[5]), CF(w[2], 30.4, w[3])
		p.Transparency, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = 1, true, false, false, false
		p.Parent = edge
	end
	say(("plots moved; arena -> (0, -210); BurrowRing %dx%d; walls parked, 4 edge walls"):format(X1 - X0, Z1 - Z0))
end

------------------------------------------------------------------------------------------------ terrain
local function terrainSlice(xa, xb)
	-- trail segments in a 64-stud hash
	local CELL = 64
	local grid = {}
	for _, t in TRAILS do
		local n = (#t) // 2
		for k = 1, n - 1 do
			local ax, az, bx, bz = t[2 * k - 1], t[2 * k], t[2 * k + 1], t[2 * k + 2]
			for gx = math.floor((math.min(ax, bx) - 20) / CELL), math.floor((math.max(ax, bx) + 20) / CELL) do
				for gz = math.floor((math.min(az, bz) - 20) / CELL), math.floor((math.max(az, bz) + 20) / CELL) do
					local key = gx * 4096 + gz
					grid[key] = grid[key] or {}
					table.insert(grid[key], { ax, az, bx, bz })
				end
			end
		end
	end
	local function trailDist(x, z)
		local list = grid[math.floor(x / CELL) * 4096 + math.floor(z / CELL)]
		local m = 1e9
		if list then
			for _, s in list do
				local vx, vz = s[3] - s[1], s[4] - s[2]
				local t = math.clamp(((x - s[1]) * vx + (z - s[2]) * vz) / (vx * vx + vz * vz + 1e-6), 0, 1)
				m = math.min(m, math.sqrt((x - s[1] - t * vx) ^ 2 + (z - s[2] - t * vz) ^ 2))
			end
		end
		return m
	end
	local flats = {} -- {x, z, r0, r1}
	for _, p in PLOTS do table.insert(flats, { p[1], p[2], 34, 64 }) end
	table.insert(flats, { ARENA.X, ARENA.Z, 60, 90 })
	local ponds = {}
	for _, p in PONDS do table.insert(ponds, { p[1], p[2], 15 }) end -- side away from any trail
	local function smooth(t) t = math.clamp(t, 0, 1); return t * t * (3 - 2 * t) end
	local function column(x, z)
		local dx = math.max(X0 - x, 0, x - X1); local dz = math.max(Z0 - z, 0, z - Z1)
		local out = math.sqrt(dx * dx + dz * dz)
		local n = math.noise(x / 140, z / 140, 0.37) * 1 + math.noise(x / 45, z / 45, 1.71) * 0.3 + math.sin(x * 0.017 + z * 0.011) * 0.25
		local h = (1.6 + n * 2.6) * 0.6 + smooth(out / 90) * (5 + n * 6) -- gentle inside, dunes beyond the edge
		h = math.max(h, 0)
		local k = 1
		local hd = math.max(math.abs(x) - 110, 0, math.abs(z) - 110)
		k = math.min(k, smooth(hd / 40))
		for _, f in flats do
			local d = math.sqrt((x - f[1]) ^ 2 + (z - f[2]) ^ 2)
			if d < f[4] then k = math.min(k, smooth((d - f[3]) / (f[4] - f[3]))) end
		end
		local td = trailDist(x, z)
		if td < 18 then k = math.min(k, smooth((td - 6) / 12)) end
		h *= k
		local water = nil
		for _, p in ponds do
			local d = math.sqrt((x - p[1]) ^ 2 + (z - p[2]) ^ 2)
			if d < p[3] + 6 then
				h = math.min(h, -4 * (1 - smooth((d - p[3] + 6) / 12)))
				if d < p[3] then water = -0.8 end
			end
		end
		return h, (if td < 5 then Enum.Material.Ground else Enum.Material.Sand), water
	end
	local T = WS.Terrain
	local RES, Y0, Y1 = 4, -16, 32
	local ZA, ZB = -1456, 1456
	local ny, CH = (Y1 - Y0) / RES, 32
	local chunks = 0
	for cx = xa, xb - 1, CH * RES do
		for cz = ZA, ZB - 1, CH * RES do
			local nx, nz = math.min(CH, (xb - cx) / RES), math.min(CH, (ZB - cz) / RES)
			local mats, occ = table.create(nx), table.create(nx)
			for i = 1, nx do
				local mi, oi = table.create(ny), table.create(ny)
				for j = 1, ny do mi[j] = table.create(nz); oi[j] = table.create(nz) end
				mats[i], occ[i] = mi, oi
				local x = cx + (i - 0.5) * RES
				for kk = 1, nz do
					local h, top, water = column(x, cz + (kk - 0.5) * RES)
					for j = 1, ny do
						local yb = Y0 + (j - 1) * RES
						local o = math.clamp((h - 2 - yb) / RES, 0, 1) -- rendered surface = cell bottom + 4*occ + 2
						local m = if o <= 0 then Enum.Material.Air elseif h - yb > 10 then Enum.Material.Sandstone else top
						if water then
							local ow = math.clamp((water - 2 - yb) / RES, 0, 1)
							if ow > o then m, o = Enum.Material.Water, ow end
						end
						mi[j][kk] = m
						oi[j][kk] = o
					end
				end
			end
			T:WriteVoxels(Region3.new(V3(cx, Y0, cz), V3(cx + nx * RES, Y1, cz + nz * RES)), RES, mats, occ)
			chunks += 1
			task.wait()
		end
	end
	say(("terrain x %d..%d: %d chunks"):format(xa, xb, chunks))
end
if STEP == "all" or STEP == "terrain_a" then
	local T = WS.Terrain
	T:FillBlock(CF(-100, 40, 0), V3(3200, 16, 3200), Enum.Material.Air) -- clear the old y 32..48 band (old mesas)
	terrainSlice(-1600, -576)
end
if STEP == "all" or STEP == "terrain_b" then terrainSlice(-576, 448) end
if STEP == "all" or STEP == "terrain_c" then terrainSlice(448, 1472) end

------------------------------------------------------------------------------------------------ trail nodes
if STEP == "all" or STEP == "nodes" then
	local inter = WS.Interactables
	local old = inter:FindFirstChild("Trails"); if old then old:Destroy() end
	local fold = Instance.new("Folder"); fold.Name = "Trails"
	local rp = RaycastParams.new(); rp.FilterType = Enum.RaycastFilterType.Include; rp.FilterDescendantsInstances = { WS.Terrain }
	local ids, nodes, links = {}, {}, {}
	local function node(x, z)
		local key = math.floor(x / 3 + 0.5) .. "," .. math.floor(z / 3 + 0.5)
		if ids[key] then return ids[key] end
		local id = #nodes + 1
		ids[key] = id
		nodes[id] = { x, z }
		links[id] = {}
		return id
	end
	local function link(a, b) if a ~= b then links[a][b] = true; links[b][a] = true end end
	for _, t in TRAILS do
		local prev
		for k = 1, (#t) // 2 do
			local id = node(t[2 * k - 1], t[2 * k])
			if prev then link(prev, id) end
			prev = id
		end
	end
	local nLinks = 0
	for id, p in nodes do
		local hit = WS:Raycast(V3(p[1], 60, p[2]), V3(0, -120, 0), rp)
		local part = Instance.new("Part")
		part.Name = "TrailNode_" .. id
		part.Anchored, part.Size = true, V3(1, 1, 1)
		part.CFrame = CF(p[1], (if hit then hit.Position.Y else 0) + 2, p[2])
		part.Transparency, part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = 1, false, false, false, false
		local l = {}
		for o in links[id] do table.insert(l, tostring(o)); nLinks += 1 end
		table.sort(l)
		part:SetAttribute("NodeId", id)
		part:SetAttribute("Links", table.concat(l, ","))
		CS:AddTag(part, "TrailNode")
		part.Parent = fold
	end
	fold.Parent = inter
	say(("trail nodes: %d, links %d"):format(#nodes, nLinks // 2))
end

------------------------------------------------------------------------------------------------ checks
if STEP == "all" or STEP == "plots" then
	local bad, rays = 0, 0
	local cast = RaycastParams.new(); cast.FilterType = Enum.RaycastFilterType.Exclude; cast.RespectCanCollide = true
	cast.FilterDescendantsInstances = { WS.Terrain }
	local minD = math.huge
	local list = CS:GetTagged("DenPlot")
	for i, plot in list do
		local base = plot.PrimaryPart
		local top = base.CFrame * CF(0, base.Size.Y / 2, 0)
		for _, d in plot:GetDescendants() do
			local want = (CS:HasTag(d, "BuildVolume") and V3(0, 8, -3)) or (CS:HasTag(d, "DoorPath") and V3(0, 4, -3)) or nil
			if want and (top:PointToObjectSpace(d.Position) - want).Magnitude > 0.05 then bad += 1 end
			if CS:HasTag(d, "DenDoor") and math.abs(top:PointToObjectSpace(d:GetPivot().Position).Z + 19.5) > 0.05 then bad += 1 end
		end
		for _, x in { -2, 0, 2 } do
			for _, y in { 1.5, 4, 7 } do
				local from, to = (top * CF(x, y, -30)).Position, (top * CF(x, y, -14)).Position
				if WS:Raycast(from, to - from, cast) then rays += 1 end
			end
		end
		for j = i + 1, #list do minD = math.min(minD, (list[j]:GetPivot().Position - plot:GetPivot().Position).Magnitude) end
	end
	say(("marker offset errors %d; gate rays blocked %d / 180; min den spacing %.0f"):format(bad, rays, minD))
	say("layout: " .. LAYOUT_STATS)
end
return table.concat(log, "\n")
