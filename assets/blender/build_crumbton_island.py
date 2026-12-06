"""Crumbton island: the whole city map as Blender meshes (ground, roads, sidewalks, curbs, crosswalks, cliffs,
beaches, seawall boardwalk, NW ridge), split into streaming tiles, plus the layout file Studio re-places every
building and gameplay marker from. Layout reference: docs/art/crumbton_map_concept.png (owner concept, not
pixel-exact). Original IP; all-ages.

    blender --background --factory-startup --python build_crumbton_island.py -- --out <assets/blender/out>
    python build_crumbton_island.py --dry-run            (layout + JSON only, no Blender)

Flags (after --): --no-previews  --no-export  --no-fail  --regen-textures  --grid 3x3

Coordinates. Layout data is authored in ROBLOX axes (X east, Y up, Z south), studs. Blender: X = x, Y = -z, Z = y.
Concept pixel -> world: X = 400 + (px - 512) * 1.1, Z = (py - 512) * 1.1 (north = image up = -Z). The island centre
stays near the old town centre (x ~400, z 0).
Heights: road surface Y 0.0, curbs 0.5, sidewalks / lots / lawns Y 0.5 (building anchors sit at Y 0.5).
Cliffs and beaches drop to the sea floor (-27). Recommended Island.waterLevel = -12 (was -4) so the cliffs read
(owner concept); ocean stays Roblox Terrain Water, generated outside _Shoreline.json "waterline".

Outputs (<out>/crumbton_island/):
    tiles/<tile>.fbx + <tile>_LOD1.fbx    ground/road/sidewalk/cliff/beach tiles (textures referenced, not embedded)
    textures/                            new island maps (existing crumbton/park maps are referenced in place)
    crumbton_island_PartCentres.json      MeshPart AABB centre + size per tile group (world, Roblox axes)
    crumbton_island_Collision.json        walkable collision: boxes (CFrame + size) per tile
    crumbton_island_Layout.json           world anchors for buildings, districts, roundabouts, roads, gameplay markers
    crumbton_island_Shoreline.json        walkable edge + waterline polygons (swim-out line), offshore rocks
    crumbton_island_report.json           tris per tile/group, FBX sizes, textures, proxies, checks
    crumbton_island.blend
    previews: <out>/previews/crumbton_island_topdown_vs_concept.png, crumbton_island_aerial.png

Studio 3D Importer checklist (also in _Layout.json):
    1. Import each tile FBX (repo importer preset: FBX scale 0.01 = 1 stud, -Z forward, Y up). One MeshPart per
       material group; place each at its _PartCentres.json centre (tiles are authored in world space).
    2. Upload maps in textures/ once; existing crumbton_textures / park_kit maps are reused by their existing IDs.
    3. Visual MeshParts: Anchored, CanCollide/CanTouch/CanQuery false, CollisionFidelity Box,
       RenderFidelity Automatic, CastShadow off for ground groups (on for IslandRock).
    4. Collision = invisible anchored Parts from _Collision.json (CFrame.new(unpack(cframe)), Size = size),
       CanQuery true only for "walk" boxes (PickupService.groundAt raycasts land on them).
    5. One Model per tile, ModelStreamingMode Atomic, LevelOfDetail SLIM; LOD1 FBX for SLIM/StreamingMesh fallback.
    6. Re-place buildings and markers from _Layout.json; proxies are graybox Parts until the art lands.
"""

import json
import math
import os
import random
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    import bpy  # noqa: F401
    import bmesh  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

import build_building_kit as K  # noqa: E402
import hero_common as H  # noqa: E402
from build_building_kit import MB  # noqa: E402

NAME = "crumbton_island"
S_PX, CX0 = 1.1, 400.0
Y_ROAD, Y_TOP = 0.0, 0.5
WATER = -12.0
SEA_FLOOR = -27.0
MAX_MESH_TRIS = 20000          # Roblox per-mesh import cap
TARGET_GROUP_TRIS = 10000      # our own cap per MeshPart (auto-LOD headroom)
MAX_FBX_MB = 19.0


def C(px, py):
    """Concept pixel -> Roblox world (x, z)."""
    return (round(CX0 + (px - 512) * S_PX, 1), round((py - 512) * S_PX, 1))


def B(p, y=0.0):
    """Roblox (x, z) -> Blender (x, y, z)."""
    return (p[0], -p[1], y)


# =============================================================== materials (registered into the building kit)
GRASS, SAND, SAND_WET, ROCK, ASPH, PAVER, PLAZA, DIRT, WOOD, BRICK, TRIM = (
    "IslandGrass", "IslandSand", "IslandSandWet", "IslandRock", "IslandAsphalt", "IslandPaver", "IslandPlaza",
    "IslandDirt", "IslandWood", K.BRICK, "IslandTrim")
# road / sidewalk TRIM SHEET: 16 horizontal strips (64 px each, bottom-up), U tiles along the strip
TRIM_REGIONS = ["kerb_face", "kerb_top", "gutter", "lane_white",
                "lane_yellow", "zebra", "rail_white", "post_wood",
                "stone_cap", "concrete", "seawall_cap", "rope",
                "stair_tread", "_s13", "_s14", "_s15"]
EXIST = "../../fbx/"
NEW_TEX_FAMS = [GRASS, SAND, SAND_WET, ROCK, ASPH, PAVER, PLAZA, DIRT, WOOD, TRIM]
TEX = {f: {m: "isle_%s_%s.png" % (f[6:].lower(), m) for m in ("Color", "Normal", "Roughness")} for f in NEW_TEX_FAMS}
K.TILING.update({GRASS: 40.0, SAND: 24.0, SAND_WET: 24.0, ROCK: 20.0, ASPH: 24.0, PAVER: 8.0, PLAZA: 16.0,
                 DIRT: 16.0, WOOD: 8.0})
K.ATLASES[TRIM] = TRIM_REGIONS
# the building kit's own sets (Trim, Paint, Brick, stucco...) live in fbx/crumbton_textures: reference in place
for _f in list(K.TEXSETS):
    K.TEXSETS[_f] = {k: (v if v.startswith(EXIST) else EXIST + "crumbton_textures/" + v) for k, v in K.TEXSETS[_f].items()}
for _f, _t in TEX.items():
    K.TEXSETS[_f] = dict(_t)
_region_rect_kit = K.region_rect


def _region_rect(name, atlas="Trim"):
    if atlas == TRIM:
        i = TRIM_REGIONS.index(name)
        pad = 3.0 / 1024
        return (0.0, i / 16.0 + pad, 1.0, (i + 1) / 16.0 - pad)
    return _region_rect_kit(name, atlas)


K.region_rect = _region_rect


def TR(region):
    assert region in TRIM_REGIONS, region
    return "%s/%s" % (TRIM, region)


# =============================================================== layout: coast (concept px, segment type from here)
# C cliff, B beach, W seawall + harbour beach. Clockwise on the map from the NW corner.
COAST = [
    ((120, 190), "C"), ((150, 120), "C"), ((215, 95), "C"), ((300, 104), "C"), ((380, 116), "C"),
    ((450, 114), "C"), ((525, 128), "C"), ((575, 128), "B"), ((640, 98), "B"), ((710, 80), "C"),
    ((800, 80), "C"), ((870, 110), "C"), ((915, 165), "C"), ((935, 240), "C"), ((930, 320), "C"),
    ((915, 390), "C"), ((900, 450), "C"), ((918, 515), "C"), ((900, 568), "W"), ((830, 556), "W"),
    ((740, 548), "W"), ((650, 556), "W"), ((590, 590), "W"), ((552, 650), "W"), ((542, 720), "W"),
    ((552, 790), "B"), ((530, 845), "C"), ((480, 872), "C"), ((420, 876), "C"), ((360, 860), "C"),
    ((320, 842), "B"), ((250, 842), "B"), ((185, 818), "C"), ((130, 780), "C"), ((100, 715), "C"),
    ((92, 640), "C"), ((118, 575), "B"), ((172, 535), "B"), ((198, 470), "B"), ((196, 400), "B"),
    ((172, 352), "C"), ((128, 322), "C"), ((96, 270), "C"), ((102, 220), "C"),
]
# skirt profiles (outward distance from the plateau edge, height); same row count
PROFILES = {
    "C": [(0, 0.5), (0.8, -0.8), (2.2, -3.5), (3.4, -6.5), (5.2, -9.5), (7.2, -12.5), (10.0, -17.0), (14.0, SEA_FLOOR)],
    "B": [(0, 0.5), (9, 0.1), (24, -1.8), (42, -4.6), (62, -7.8), (82, -11.0), (96, -13.5), (100, SEA_FLOOR)],
    "W": [(0, 0.5), (0.3, -3.6), (6, -4.0), (26, -6.2), (50, -9.2), (72, -12.0), (86, -14.0), (90, SEA_FLOOR)],
}
OFFSHORE = [((70, 300), 9, 7), ((60, 410), 6, 5), ((70, 600), 8, 9), ((955, 270), 10, 8), ((975, 330), 6, 6),
            ((960, 600), 9, 10), ((935, 700), 7, 7), ((300, 930), 8, 7), ((440, 940), 6, 5), ((640, 900), 7, 6),
            ((990, 470), 6, 7), ((200, 60), 7, 6)]

# =============================================================== layout: roads (Roblox x, z)
SW = 8.0   # sidewalk width
ROUNDABOUTS = [
    dict(id="rb_cinnamon", name="Cinnamon Bun Roundabout", c=(200.0, -200.0), R=30.0, r=13.0, centre="cinnamon_bun"),
    dict(id="rb_seaview", name="Seaview Roundabout", c=(662.0, -63.0), R=26.0, r=10.0, centre="palm_planter"),
    dict(id="rb_crumbcake", name="Crumbcake Roundabout", c=(205.0, 86.0), R=26.0, r=10.0, centre="flower_planter"),
]
ROADS = [
    dict(id="loop_north", name="Crumb Loop (north)", kind="road", w=24,
         pts=[(200, -200), (255, -232), (350, -243), (450, -238), (540, -220), (600, -185), (640, -130), (662, -63)]),
    dict(id="loop_south", name="Crumb Loop (south)", kind="road", w=24,
         pts=[(662, -63), (625, -20), (565, 0), (490, 15), (420, 30), (340, 45), (270, 64), (205, 86)]),
    dict(id="loop_west", name="Crumb Loop (west)", kind="road", w=24,
         pts=[(205, 86), (172, 30), (160, -40), (162, -120), (178, -168), (200, -200)]),
    dict(id="boulevard", name="Sprinkle Boulevard", kind="boulevard", w=32,
         pts=[(200, -200), (262, -160), (330, -118), (400, -78), (470, -40), (522, -12), (565, 0)]),
    dict(id="clock_st", name="Clockwork Street", kind="road", w=24,
         pts=[(450, -238), (438, -160), (405, -78), (414, -20), (420, 30)]),
    dict(id="gate_way", name="Gate Way", kind="road", w=24, pts=[(148, -284), (178, -238), (200, -200)]),
    dict(id="ranger_rd", name="Ranger Road", kind="road", w=20, pts=[(300, -241), (301, -268), (300, -288)]),
    dict(id="park_gate", name="Park Gate Road", kind="road", w=20, pts=[(594, -197), (598, -225), (600, -246)]),
    dict(id="lookout_rd", name="Lookout Lane", kind="road", w=20, pts=[(662, -63), (720, -60), (782, -52)]),
    dict(id="bakery_row", name="Bakery Row", kind="road", w=24, pts=[(205, 86), (150, 102), (80, 98), (22, 88)]),
    dict(id="pen_lane", name="Pen Lane", kind="road", w=20, pts=[(300, 57), (292, 140), (300, 220), (318, 266)]),
    # back alleys / shortcuts (brick, sidewalk level) = chase routes between districts
    dict(id="alley_cocoa", name="Cocoa Alley", kind="alley", w=10, pts=[(350, -240), (360, -180), (350, -116)]),
    dict(id="alley_toffee", name="Toffee Alley", kind="alley", w=10,
         pts=[(170, -60), (250, -52), (330, -24), (410, -8)]),
    dict(id="alley_clock", name="Clock Passage", kind="alley", w=10, pts=[(520, -130), (575, -142), (628, -150)]),
    dict(id="alley_trucks", name="Truckers' Cut", kind="alley", w=10, pts=[(228, 118), (238, 210), (268, 290), (300, 300)]),
    dict(id="alley_candy", name="Wrapper Alley", kind="alley", w=10, pts=[(296, 172), (360, 176), (436, 172)]),
    # park + coastal trails (dirt, sidewalk level)
    dict(id="path_park_loop", name="Fountain Loop", kind="path", w=8, closed=True,
         pts=[(640, -300), (690, -385), (770, -372), (808, -315), (775, -262), (700, -252), (650, -262)]),
    dict(id="path_park_in", name="Park Walk", kind="path", w=8, pts=[(600, -246), (625, -262), (650, -262)]),
    dict(id="path_fountain", name="Fountain Spoke", kind="path", w=8, pts=[(700, -252), (712, -290), (717, -305)]),
    dict(id="path_north_beach", name="Dune Path", kind="path", w=8,
         pts=[(690, -385), (640, -410), (590, -422), (540, -425)]),
    dict(id="path_cliff", name="Cliff Walk", kind="path", w=8,
         pts=[(808, -315), (818, -230), (806, -150), (790, -80), (784, -56)]),
    dict(id="path_ranger", name="Ranger Trail", kind="path", w=8,
         pts=[(318, -300), (390, -330), (470, -340), (540, -300), (600, -262)]),
    dict(id="path_west", name="Westcliff Path", kind="path", w=8,
         pts=[(105, -262), (82, -205), (72, -140), (78, -80), (95, -40)]),
    dict(id="path_culvert", name="Culvert Trail", kind="path", w=8, pts=[(770, -372), (800, -385), (815, -392)]),
]
# paved / special lots (Roblox polygons or circles); class Walk (pavers), Brick, Dirt
PLAZA_C, PLAZA_YAW = (134.0, -299.0), -45.0     # Hollow Gate Plaza model pivot (PlazaSafeZone centre)


def local_to_world(c, yaw, lx, lz):
    a = math.radians(yaw)
    return (c[0] + lx * math.cos(a) + lz * math.sin(a), c[1] - lx * math.sin(a) + lz * math.cos(a))


def rot_rect(c, yaw, x0, x1, z0, z1):
    return [local_to_world(c, yaw, x, z) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]


def circle(c, r, n=40):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


LOTS = [
    dict(id="spawn_plaza", cls="Walk", poly=rot_rect(PLAZA_C, PLAZA_YAW, -31, 33, -63, 43)),
    dict(id="clock_plaza", cls="Plaza", poly=circle((492, -128), 38, 8)),
    # downtown core: everything inside the Crumb Loop is paved (city blocks), lawns only in small squares
    dict(id="downtown_core", cls="Plaza", poly=[(185, -185), (255, -218), (350, -228), (450, -224), (535, -205), (590, -172),
                                               (625, -125), (640, -70), (612, -32), (560, -14), (490, 0), (420, 14),
                                               (340, 30), (270, 48), (215, 66), (186, 30), (176, -40), (178, -120)]),
    dict(id="harbor_steps", cls="Walk", poly=circle((532, 36), 24, 12)),
    dict(id="truck_lot", cls="Brick", poly=rot_rect((125, 215), 0, -92, 92, -92, 92)),
    dict(id="pen_yard", cls="Dirt", poly=rot_rect((332, 300), 0, -34, 34, -28, 28)),
    dict(id="ranger_yard", cls="Dirt", poly=rot_rect((300, -308), 0, -26, 26, -22, 22)),
    dict(id="candy_court", cls="Walk", poly=rot_rect((376, 119), 0, -52, 48, -44, 42)),
    dict(id="bakery_court", cls="Walk", poly=rot_rect((100, 10), 0, -36, 52, -44, 44)),
    dict(id="park_entry", cls="Walk", poly=circle((600, -256), 16, 16)),
    dict(id="fountain_ring", cls="Walk", poly=circle((717, -325), 22, 20)),
    dict(id="lookout_pad", cls="Walk", poly=circle((790, -52), 14, 14)),
    dict(id="ranger_lawn_walk", cls="Walk", poly=rot_rect((300, -296), 0, -6, 6, -12, 8)),
]

# =============================================================== variants (owner options; --variant N)
# 1 = first blockout; 2 = A curved downtown streets + B green forested NW corner (tunnel in a rock face);
# 3 = 2 + C wavy organic coast (coves, headlands, cliffs all round; beaches only W, S coves, SE harbour).
VARIANT = {"n": 1, "green_ridge": False, "wobble": (3.2, (61.0, 23.0, 9.0), (1.0, 0.6, 0.3)), "beach_wobble": 0.0}
ROADS_A = {
    "boulevard": [(200, -200), (246, -150), (312, -134), (372, -102), (410, -58), (470, -36), (528, -20), (565, 0)],
    "clock_st": [(450, -238), (430, -196), (424, -152), (398, -104), (368, -62), (386, -18), (420, 30)],
    "alley_cocoa": [(340, -240), (322, -206), (334, -172), (318, -140)],
    "alley_toffee": [(170, -60), (226, -40), (282, -54), (330, -22), (372, -30)],
    "alley_clock": [(528, -134), (560, -160), (600, -150), (628, -160)],
}
COAST_C = {  # index -> (px, type) replacements / beach removal for the wavy coast
    7: ((575, 132), "C"), 8: ((640, 118), "C"), 9: ((700, 70), "C"), 13: ((952, 232), "C"), 14: ((892, 304), "C"),
    15: ((946, 392), "C"), 35: ((66, 650), "C"), 41: ((146, 306), "C"), 43: ((78, 214), "C"), 27: ((470, 848), "C"),
}


def apply_variant(n):
    VARIANT["n"] = n
    if n >= 2:
        for rd in ROADS:
            if rd["id"] in ROADS_A:
                rd["pts"] = ROADS_A[rd["id"]]
        VARIANT["green_ridge"] = True
        # downtown proxies: push clear of the new curved streets
        for k, pr in enumerate(PROXIES):
            pid, kind, x, z, w, d, h, yaw = pr
            if kind not in ("tower", "storefront"):
                continue
            for _ in range(40):
                best = None
                for rd in ROADS:
                    if rd["kind"] not in ("road", "boulevard", "alley"):
                        continue
                    hw = rd["w"] / 2.0 + (SW if rd["kind"] != "alley" else 1.0) + max(w, d) / 2.0 + 1.0
                    P = spline(rd["pts"], 4.0, False)
                    for q in P:
                        dd = math.hypot(x - q[0], z - q[1])
                        if dd < hw and (best is None or dd - hw < best[0]):
                            best = (dd - hw, q, dd)
                if best is None:
                    break
                q, dd = best[1], best[2] or 1.0
                x, z = x + (x - q[0]) / dd * 3.0, z + (z - q[1]) / dd * 3.0
            PROXIES[k] = (pid, kind, round(x, 1), round(z, 1), w, d, h, yaw)
    if n >= 3:
        for i, v in COAST_C.items():
            COAST[i] = v
        VARIANT["wobble"] = (11.0, (150.0, 53.0, 17.0), (1.0, 0.55, 0.25))
        VARIANT["beach_wobble"] = 0.35


# =============================================================== layout: buildings, proxies, markers
OUT_FBX = "../fbx/"
BUILDINGS = [
    dict(id="hollow_gate_plaza", asset="bld_hollow_gate_plaza", status="existing", fbx=OUT_FBX + "bld_hollow_gate_plaza/bld_hollow_gate_plaza.fbx",
         pos=PLAZA_C, yaw=PLAZA_YAW, size=(63, 28, 104), note="Spawn Plaza + Hollow Gate tunnel arch; arch on local -X faces the NW ridge"),
    dict(id="ranger_station", asset="bld_ranger_hq", status="existing", fbx=OUT_FBX + "bld_ranger_hq/bld_ranger_hq.fbx",
         pos=(300.0, -312.0), yaw=90.0, size=(18, 26, 18), note="opening (local -X) faces south down Ranger Road"),
    dict(id="butterbun_bakery", asset="bld_butterbun_bakery", status="existing", fbx=OUT_FBX + "bld_butterbun_bakery/bld_butterbun_bakery.fbx",
         pos=(100.0, 10.0), yaw=90.0, size=(80, 60, 62), note="front (local +Z, S door) faces Crumb Loop west"),
    dict(id="sugarplum_candy_co", asset="bld_sugarplum_candy_co", status="existing", fbx=OUT_FBX + "bld_sugarplum_candy_co/bld_sugarplum_candy_co.fbx",
         pos=(376.0, 119.0), yaw=0.0, size=(93, 51, 77), note="sign front (local -Z) faces Crumb Loop south"),
    dict(id="food_truck_alley", asset="bld_food_truck_alley", status="existing", fbx=OUT_FBX + "bld_food_truck_alley/bld_food_truck_alley.fbx",
         pos=(125.0, 215.0), yaw=180.0, size=(162, 20, 162), note="yaw 180: the S gate faces Bakery Row (north)"),
    dict(id="park_fountain", asset="prop_park_fountain", status="existing", fbx=OUT_FBX + "park_kit/park_kit.fbx",
         pos=(717.0, -325.0), yaw=0.0, size=(16, 8, 16), note="from park_kit"),
    dict(id="house_w1", asset="bld_house_a", status="existing", fbx=OUT_FBX + "crumbton_houses_streets/bld_house_a.fbx",
         pos=(110.0, -150.0), yaw=90.0, size=(36, 30, 36), note="porch (local +Z) faces the loop"),
    dict(id="house_w2", asset="bld_house_b", status="existing", fbx=OUT_FBX + "crumbton_houses_streets/bld_house_b.fbx",
         pos=(110.0, -106.0), yaw=90.0, size=(36, 30, 36), note=""),
    dict(id="house_w3", asset="bld_house_c", status="existing", fbx=OUT_FBX + "crumbton_houses_streets/bld_house_c.fbx",
         pos=(112.0, -62.0), yaw=90.0, size=(36, 30, 36), note=""),
    dict(id="house_b1", asset="bld_house_b", status="existing", fbx=OUT_FBX + "crumbton_houses_streets/bld_house_b.fbx",
         pos=(40.0, 136.0), yaw=180.0, size=(36, 30, 36), note="beach house on Bakery Row"),
]
# proxies: (id, kind, x, z, w, d, h, yaw)  kind -> owner
PROXY_OWNER = {"tower": "island_city agent", "storefront": "island_city agent", "clock_tower": "island_city agent",
               "lighthouse": "island_city agent", "pier": "island_city agent", "boat": "island_city agent",
               "pen": "not modelled yet", "culvert": "not modelled yet", "drainpipe": "not modelled yet",
               "crate_dock": "not modelled yet", "garage": "not modelled yet", "lookout_scope": "not modelled yet",
               "cinnamon_bun": "not modelled yet"}
PROXIES = [
    ("tower_a1", "tower", 300, -198, 40, 30, 70, 0), ("tower_a2", "tower", 388, -196, 36, 34, 92, 0),
    ("store_a3", "storefront", 404, -142, 26, 22, 30, -30), ("tower_b1", "tower", 528, -192, 40, 30, 80, -15),
    ("tower_b2", "tower", 590, -112, 30, 40, 62, -40), ("store_b3", "storefront", 546, -70, 40, 22, 28, -28),
    ("tower_c1", "tower", 222, -78, 30, 30, 86, 0), ("tower_c2", "tower", 300, -80, 40, 32, 66, -30),
    ("store_c3", "storefront", 222, 4, 44, 24, 32, 0), ("store_c4", "storefront", 290, 14, 40, 24, 28, -10),
    ("store_c5", "storefront", 360, -4, 36, 24, 30, -10), ("store_c6", "storefront", 370, -60, 24, 20, 26, -30),
    ("clock_tower", "clock_tower", 492, -128, 14, 14, 72, 0),
    ("lighthouse", "lighthouse", 690, 318, 18, 18, 64, 0),
    ("pier", "pier", 0, 0, 0, 0, 0, 0),
    ("boat_1", "boat", 640, 190, 10, 26, 6, 30), ("boat_2", "boat", 735, 165, 9, 22, 6, -20),
    ("boat_3", "boat", 805, 282, 10, 24, 6, 70), ("boat_4", "boat", 590, 282, 8, 20, 6, 10),
    ("pen", "pen", 332, 300, 60, 48, 12, 0),
    ("north_culvert", "culvert", 824, -394, 20, 14, 16, -45), ("south_drainpipe", "drainpipe", 836, 8, 18, 14, 14, 90),
    ("crate_dock", "crate_dock", 470, 318, 26, 18, 10, 10),
    ("garage_west", "garage", 232, -262, 16, 20, 11, 0), ("garage_east", "garage", 694, -118, 16, 20, 11, 0),
    ("lookout_scope", "lookout_scope", 800, -52, 3, 3, 6, 0),
    ("cinnamon_bun", "cinnamon_bun", 200, -200, 22, 22, 7, 0),
]
PIER = [(448, 330), (520, 352), (600, 360), (668, 344), (686, 334)]       # proxy centreline, deck 10 wide

DISTRICTS = [
    ("spawn_plaza", "Spawn Plaza", PLAZA_C, 70), ("ranger_station", "Ranger Station", (300, -312), 45),
    ("downtown", "Downtown", (400, -110), 190), ("clock_plaza", "Clock Plaza", (492, -128), 38),
    ("the_park", "The Park", (705, -320), 140), ("lookout", "Seaview Lookout", (792, -52), 30),
    ("bakery_district", "Bakery District", (90, -20), 110), ("food_truck_alley", "Food Truck Alley", (125, 215), 95),
    ("candy_shop", "Candy Shop", (376, 119), 55), ("the_pen", "The Pen", (332, 300), 40),
    ("seawall_boardwalk", "Seawall Boardwalk", (520, 140), 120), ("harbor", "Harbor", (660, 230), 140),
    ("north_beach", "Dune Beach", (560, -440), 60), ("west_beach", "Bakery Beach", (10, -10), 70),
]
TUNNELS = [  # BurrowTunnel mouth: position, walk-in direction (Roblox x, z), lobby (floor y -40, 16 inward)
    dict(id="tunnel_west", title="HOLLOW GATE", pos=local_to_world(PLAZA_C, PLAZA_YAW, -27, -30), dir=(-0.7071, -0.7071), w=24),
    dict(id="tunnel_north", title="NORTH CULVERT", pos=(824.0, -394.0), dir=(0.7071, -0.7071), w=24),
    dict(id="tunnel_south", title="SOUTH DRAINPIPE", pos=(836.0, 8.0), dir=(1.0, 0.0), w=24),
]
HEIST_ZONES = [
    dict(id="zone_bakery", building="butterbun_bakery", centre=(100.0, 10.0), size=(70, 24, 88), yaw=90.0, tier=1),
    dict(id="zone_candy", building="sugarplum_candy_co", centre=(376.0, 119.0), size=(100, 24, 86), yaw=0.0, tier=2),
    dict(id="zone_trucks", building="food_truck_alley", centre=(125.0, 215.0), size=(166, 24, 166), yaw=180.0, tier=3),
]
CART_SPOTS = [("spot_plaza", 168, -262, 135), ("spot_bakery", 148, 66, 90), ("spot_candy_1", 376, 66, 0),
              ("spot_candy_2", 436, 150, 90), ("spot_trucks_1", 222, 140, 270), ("spot_trucks_2", 250, 280, 270),
              ("spot_downtown", 470, -100, 45), ("spot_harbor", 532, 44, 160)]
HIDE_SPOTS = [("hide_01", "hedge", 82, -128), ("hide_02", "dumpster", 352, -150), ("hide_03", "dumpster", 250, -50),
              ("hide_04", "bush", 640, -310), ("hide_05", "bush", 760, -285), ("hide_06", "bush", 560, -380),
              ("hide_07", "crates", 236, 230), ("hide_08", "crates", 300, 168), ("hide_09", "beach_hut", 470, 210),
              ("hide_10", "under_boardwalk", 455, 120), ("hide_11", "bush", 410, -330), ("hide_12", "hedge", 145, 140),
              ("hide_13", "dumpster", 575, -142), ("hide_14", "planter", 470, -128), ("hide_15", "bush", 810, -200),
              ("hide_16", "rocks", 30, -300), ("hide_17", "beach_hut", 0, 40), ("hide_18", "bush", 250, -300),
              ("hide_19", "crates", 470, 300), ("hide_20", "hedge", 560, 28)]
PATROL_BEACONS = [("beacon_plaza", 170, -250), ("beacon_cinnamon", 236, -200), ("beacon_clock", 470, -150),
                  ("beacon_seaview", 690, -70), ("beacon_crumbcake", 236, 92), ("beacon_harbor", 520, 60),
                  ("beacon_pen", 300, 246), ("beacon_park", 650, -250)]
RESPAWNS = [("rp_01", 152, -262), ("rp_02", 330, -270), ("rp_03", 620, -250), ("rp_04", 700, -40),
            ("rp_05", 545, 30), ("rp_06", 330, 80), ("rp_07", 150, 60), ("rp_08", 80, -60), ("rp_09", 250, 150)]
TROLLEY_STOPS = [("stop_plaza", 160, -270), ("stop_southln", 310, 200)]
PEN_EXITS = [("penexit_lane", 304, 238), ("penexit_alley", 360, 186), ("penexit_cove", 392, 330)]
SPAWNS = [(-8, -8), (8, -8), (-8, 8), (8, 8)]           # SpawnLocation offsets in plaza local (x, z)


# =============================================================== geometry helpers (pure Python)
def _cr(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * p1[i] + (-p0[i] + p2[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t2
                        + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t3) for i in range(2))


def resample(pts, step, closed):
    q = list(pts) + ([pts[0]] if closed else [])
    L = [0.0]
    for i in range(1, len(q)):
        L.append(L[-1] + math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]))
    tot = L[-1]
    m = max(2, int(round(tot / step)))
    out, j = [], 0
    for k in range(m + (0 if closed else 1)):
        s = tot * k / m
        while j < len(L) - 2 and L[j + 1] < s:
            j += 1
        seg = max(L[j + 1] - L[j], 1e-9)
        t = (s - L[j]) / seg
        out.append((q[j][0] + (q[j + 1][0] - q[j][0]) * t, q[j][1] + (q[j + 1][1] - q[j][1]) * t))
    return out


def spline(ctrl, step, closed=False):
    P = [tuple(map(float, p)) for p in ctrl]
    n = len(P)
    dense = []
    for i in range(n if closed else n - 1):
        p0 = P[(i - 1) % n] if closed else P[max(i - 1, 0)]
        p1, p2 = P[i % n], P[(i + 1) % n]
        p3 = P[(i + 2) % n] if closed else P[min(i + 2, n - 1)]
        for k in range(24):
            dense.append(_cr(p0, p1, p2, p3, k / 24.0))
    if not closed:
        dense.append(P[-1])
    return resample(dense, step, closed)


def tangents(P, closed):
    n = len(P)
    T = []
    for i in range(n):
        a = P[(i - 1) % n] if closed else P[max(i - 1, 0)]
        b = P[(i + 1) % n] if closed else P[min(i + 1, n - 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dz) or 1.0
        T.append((dx / l, dz / l))
    return T


def area(P):
    return 0.5 * sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))


def inside(P, x, z):
    c, j = False, len(P) - 1
    for i in range(len(P)):
        xi, zi, xj, zj = P[i][0], P[i][1], P[j][0], P[j][1]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            c = not c
        j = i
    return c


def seg_dist(px, pz, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dz * dz
    t = max(0.0, min(1.0, ((px - a[0]) * dx + (pz - a[1]) * dz) / l2)) if l2 > 0 else 0.0
    return math.hypot(px - a[0] - dx * t, pz - a[1] - dz * t)


def poly_dist(P, x, z, closed=True):
    n = len(P)
    return min(seg_dist(x, z, P[i], P[(i + 1) % n]) for i in range(n if closed else n - 1))


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def noise1(s, seed, wl=(90.0, 37.0, 13.0), amp=(1.0, 0.5, 0.25)):
    r = random.Random(seed)
    v = 0.0
    for w, a in zip(wl, amp):
        v += a * math.sin(2 * math.pi * s / w + r.uniform(0, 6.283))
    return v / sum(amp)


def noise2(x, z, seed, scale=30.0):
    r = random.Random(seed)
    v, tot = 0.0, 0.0
    for k in range(5):
        a = r.uniform(0, math.pi)
        f = (1.0 + k * 0.9) / scale
        amp = 1.0 / (1 + k)
        v += amp * math.sin((x * math.cos(a) + z * math.sin(a)) * f * 2 * math.pi + r.uniform(0, 6.283))
        tot += amp
    return v / tot


# =============================================================== coast
def coast_samples(step=4.0):
    ctrl = [C(*p) for p, _ in COAST]
    pts = spline(ctrl, step, closed=True)
    # type per sample = type of the nearest control segment
    types = []
    n_c = len(ctrl)
    for p in pts:
        best, bt = 1e18, "C"
        for i in range(n_c):
            d = seg_dist(p[0], p[1], ctrl[i], ctrl[(i + 1) % n_c])
            if d < best:
                best, bt = d, COAST[i][1]
        types.append(bt)
    if area(pts) < 0:
        pts, types = pts[::-1], types[::-1]
    n = len(pts)
    T = tangents(pts, True)
    # wobble the cliff sections (organic edge); beaches + seawall stay smooth
    w_cliff = _smooth_weights([1.0 if t == "C" else 0.0 for t in types], 6)
    out = []
    s = 0.0
    for i in range(n):
        if i:
            s += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
        nx, nz = T[i][1], -T[i][0]
        amp, wl_, am_ = VARIANT["wobble"]
        wgt = w_cliff[i] + VARIANT["beach_wobble"] * (1 - w_cliff[i]) * (0.0 if types[i] == "W" else 1.0)
        d = amp * noise1(s, 11, wl_, am_) * wgt
        out.append((pts[i][0] + nx * d, pts[i][1] + nz * d))
    return out, types


def _smooth_weights(v, k):
    n = len(v)
    return [sum(v[(i + j) % n] for j in range(-k, k + 1)) / (2 * k + 1) for i in range(n)]


def skirt(edge, types):
    """Cliff / beach / seawall skirt rows. Returns rows[i] = [(x, z, y) per row], weights per column."""
    n = len(edge)
    T = tangents(edge, True)
    N = [(t[1], -t[0]) for t in T]
    Ns = []
    for i in range(n):
        sx = sum(N[(i + j) % n][0] for j in range(-7, 8))
        sz = sum(N[(i + j) % n][1] for j in range(-7, 8))
        l = math.hypot(sx, sz) or 1.0
        Ns.append((sx / l, sz / l))
    wt = {k: _smooth_weights([1.0 if t == k else 0.0 for t in types], 5) for k in PROFILES}
    rows, s = [], 0.0
    nrow = len(PROFILES["C"])
    for i in range(n):
        if i:
            s += math.hypot(edge[i][0] - edge[i - 1][0], edge[i][1] - edge[i - 1][1])
        col = []
        jag = 1.0 + 0.45 * noise1(s, 21, (47.0, 17.0, 7.0))
        for r in range(nrow):
            d = sum(wt[k][i] * PROFILES[k][r][0] for k in PROFILES)
            h = sum(wt[k][i] * PROFILES[k][r][1] for k in PROFILES)
            wc = wt["C"][i]
            if 0 < r < nrow - 1:
                strata = 1.3 * noise1(s * 1.7 + r * 31.0, 30 + r, (19.0, 7.0, 3.0))
                d = d * (1 - wc) + wc * max(0.3, d * jag + strata)
                h += wc * 0.6 * noise1(s + r * 13.0, 50 + r, (11.0, 5.0, 2.5))
            ni = Ns[i] if r else N[i]
            col.append((edge[i][0] + ni[0] * d, edge[i][1] + ni[1] * d, h))
        rows.append(col)
    return rows, wt, Ns


def waterline(rows):
    out = []
    for col in rows:
        for r in range(len(col) - 1):
            a, b = col[r], col[r + 1]
            if a[2] >= WATER > b[2]:
                t = (a[2] - WATER) / (a[2] - b[2])
                out.append((round(a[0] + (b[0] - a[0]) * t, 2), round(a[1] + (b[1] - a[1]) * t, 2)))
                break
    return out


# =============================================================== ribbons and solids (Blender coords)
def ribbon(P, hw, closed=False):
    """Left/right offset rails (Roblox x, z) of a centreline."""
    T = tangents(P, closed)
    L, R = [], []
    for p, t in zip(P, T):
        nx, nz = -t[1], t[0]
        L.append((p[0] + nx * hw, p[1] + nz * hw))
        R.append((p[0] - nx * hw, p[1] - nz * hw))
    return L, R


def road_shapes():
    """Per class: list of solids as ('ring' | 'poly', data) in Roblox xz."""
    sh = {"Centre": [], "Road": [], "Walk": [], "Plaza": [], "Brick": [], "Dirt": []}
    cl = {}
    for rd in ROADS:
        closed = rd.get("closed", False)
        P = spline(rd["pts"], 3.0, closed)
        cl[rd["id"]] = P
        hw = rd["w"] / 2.0
        if rd["kind"] in ("road", "boulevard"):
            sh["Road"].append(("strip", P, hw, closed))
            sh["Walk"].append(("strip", P, hw + SW + (2 if rd["kind"] == "boulevard" else 0), closed))
        elif rd["kind"] == "alley":
            sh["Brick"].append(("strip", P, hw, closed))
        else:
            sh["Dirt"].append(("strip", P, hw, closed))
    for rb in ROUNDABOUTS:
        sh["Road"].append(("poly", circle(rb["c"], rb["R"], 48)))
        sh["Walk"].append(("poly", circle(rb["c"], rb["R"] + SW, 48)))
        sh["Centre"].append(("poly", circle(rb["c"], rb["r"], 32)))
    for lot in LOTS:
        sh[lot["cls"]].append(("poly", lot["poly"]))
    for c, r in DT_PARKS:                      # downtown pocket parks (lawn)
        sh["Centre"].append(("poly", circle(c, r, 28)))
    return sh, cl


def promenade_strip(edge, types):
    """Paved promenade on the plateau behind the seawall (Walk class)."""
    n = len(edge)
    idx = [i for i in range(n) if types[i] == "W"]
    if not idx:
        return None
    # contiguous run (wraps never for our coast)
    run = sorted(idx)
    P = [edge[i] for i in run]
    T = tangents(P, False)
    inner = [(p[0] - t[1] * 0 + (-t[1]) * 0, p[1]) for p, t in zip(P, T)]  # placeholder, replaced below
    inner = []
    for p, t in zip(P, T):
        nx, nz = t[1], -t[0]          # outward
        inner.append((p[0] - nx * 16.0, p[1] - nz * 16.0))
    # strip between edge (shifted 1 stud outward so it fully covers the edge) and inner rail
    outer = [(p[0] + t[1] * 1.0, p[1] - t[0] * 1.0) for p, t in zip(P, T)]
    return outer + inner[::-1], run


# =============================================================== MB builders (Blender coords)
def quad_strip_top(mb, L, R, y, fam, closed, want_up=True):
    n = len(L)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        mb.face([B(L[i], y), B(L[j], y), B(R[j], y), B(R[i], y)], fam, None, (0, 0, 1))


def build_skirt(mb, rows, wt):
    n, nr = len(rows), len(rows[0])
    for i in range(n):
        j = (i + 1) % n
        sand = (wt["B"][i] + wt["W"][i] + wt["B"][j] + wt["W"][j]) / 2.0
        seaw = (wt["W"][i] + wt["W"][j]) / 2.0
        for r in range(nr - 1):
            a, b, c, d = rows[i][r], rows[j][r], rows[j][r + 1], rows[i][r + 1]
            if seaw > 0.5 and r == 0:
                fam = PAVER
            elif sand > 0.5 and not (r == nr - 2 and seaw < 0.5 and sand < 0.6):
                fam = SAND_WET if r >= 4 else SAND
            else:
                fam = ROCK
            ox, oz = (c[0] + d[0]) / 2 - (a[0] + b[0]) / 2, (c[1] + d[1]) / 2 - (a[1] + b[1]) / 2
            mb.face([(a[0], -a[1], a[2]), (b[0], -b[1], b[2]), (c[0], -c[1], c[2]), (d[0], -d[1], d[2])],
                    fam, None, (ox, -oz, 1.0 if fam == SAND else 0.25))


def rock_blob(mb, cx, cz, base, rx, rz, ry, seed, seg=12, rings=7, fam=ROCK):
    """Lumpy rock stack (Roblox centre cx, cz; base y). Rings top->bottom, bottom open (sits in the sea floor)."""
    rr = random.Random(seed)
    ph = [rr.uniform(0, 6.28) for _ in range(6)]

    def rad(a, v):
        return 1.0 + 0.18 * math.sin(3 * a + ph[0] + v * 2) + 0.1 * math.sin(5 * a + ph[1]) + 0.08 * math.sin(7 * a + ph[2] + v * 4)
    ringpts = []
    for k in range(rings + 1):
        v = k / float(rings)           # 0 top -> 1 bottom
        el = (1 - v) * math.pi / 2 * 0.95
        y = base + ry * (math.sin(el) if v < 1 else -0.2)
        sc = math.cos(el) if v < 1 else 1.05
        sc = max(sc, 0.18)
        ring = []
        for s in range(seg):
            a = 2 * math.pi * s / seg
            f = rad(a, v) * sc
            ring.append((cx + rx * f * math.cos(a), cz + rz * f * math.sin(a), y + 0.4 * ry * 0.1 * math.sin(4 * a + ph[3])))
        ringpts.append(ring)
    top = ringpts[0]
    tc = (cx, cz, base + ry * 1.02)
    for s in range(seg):
        t = (s + 1) % seg
        mb.face([(tc[0], -tc[1], tc[2]), (top[t][0], -top[t][1], top[t][2]), (top[s][0], -top[s][1], top[s][2])], fam, None, (0, 0, 1))
    for k in range(rings):
        A, Bq = ringpts[k], ringpts[k + 1]
        for s in range(seg):
            t = (s + 1) % seg
            mid = ((A[s][0] + A[t][0]) / 2 - cx, (A[s][1] + A[t][1]) / 2 - cz)
            mb.face([(A[s][0], -A[s][1], A[s][2]), (A[t][0], -A[t][1], A[t][2]), (Bq[t][0], -Bq[t][1], Bq[t][2]),
                     (Bq[s][0], -Bq[s][1], Bq[s][2])], fam, None, (mid[0], -mid[1], 0.3))


def heightfield(mb, origin, U, V, nu, nv, step, hfun, edge, fam=ROCK):
    """Grid in a rotated frame; cells kept when all 4 corners are on the plateau. Returns raster for collision."""
    grid = {}
    for i in range(nu + 1):
        for j in range(nv + 1):
            x = origin[0] + U[0] * i * step + V[0] * j * step
            z = origin[1] + U[1] * i * step + V[1] * j * step
            ok = inside(edge, x, z)
            grid[i, j] = (x, z, hfun(x, z, i * step, j * step) if ok else None)
    cells = []
    for i in range(nu):
        for j in range(nv):
            q = [grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]]
            if any(p[2] is None for p in q):
                continue
            if max(p[2] for p in q) < 0.3:
                continue
            f2 = fam
            if fam == "auto":
                ax, az, ay = q[2][0] - q[0][0], q[2][1] - q[0][1], q[2][2] - q[0][2]
                bx, bz, by = q[3][0] - q[1][0], q[3][1] - q[1][1], q[3][2] - q[1][2]
                nx_, ny_, nz_ = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
                nl = math.sqrt(nx_ * nx_ + ny_ * ny_ + nz_ * nz_) or 1.0
                f2 = GRASS if abs(ny_) / nl > 0.8 else ROCK
            mb.face([(p[0], -p[1], p[2]) for p in q], f2, None, (0, 0, 1))
            cells.append(q)
    return cells


def box_mb(mb, cx, cz, w, d, y0, y1, yaw, fam, faces="+z-x+x-y+y"):
    sub = MB()
    sub.box(-w / 2, -d / 2, y0, w / 2, d / 2, y1, fam, faces)
    a = math.radians(yaw)
    mb.add(sub, (cx, -cz, 0.0), (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)))


BW_STAIRS = []


def boardwalk(mb, edge, types):
    """Seawall boardwalk: deck along the seawall edge (3 in, 9 out over the beach), posts, sea-side rail."""
    n = len(edge)
    run = [i for i in range(n) if types[i] == "W"]
    if not run:
        return []
    P = [edge[i] for i in run]
    P = resample(P, 4.0, False)
    T = tangents(P, False)
    inner, outer, rail = [], [], []
    for p, t in zip(P, T):
        nx, nz = t[1], -t[0]
        inner.append((p[0] - nx * 3, p[1] - nz * 3))
        outer.append((p[0] + nx * 9, p[1] + nz * 9))
        rail.append((p[0] + nx * 8.6, p[1] + nz * 8.6))
    y = 0.9
    for i in range(len(P) - 1):
        mb.face([B(inner[i], y), B(outer[i], y), B(outer[i + 1], y), B(inner[i + 1], y)], WOOD, None, (0, 0, 1))
        # fascia on the sea side
        mb.face([B(outer[i], y), B(outer[i + 1], y), B(outer[i + 1], y - 0.8), B(outer[i], y - 0.8)], WOOD, None,
                (T[i][1], T[i][0], 0))
        if i % 2 == 0:
            o = outer[i]
            box_mb(mb, o[0] - T[i][1] * 0.6, o[1] + T[i][0] * 0.6, 0.6, 0.6, -6.0, y, 0, TR("post_wood"), "-x+x-y+y")
            r = rail[i]
            box_mb(mb, r[0], r[1], 0.3, 0.3, y, y + 3.2, 0, TR("rail_white"), "-x+x-y+y+z")
    stairs = [int(len(P) * f) for f in (0.2, 0.5, 0.8)]
    BW_STAIRS[:] = []
    for si in stairs:
        p, t = P[si], T[si]
        nx, nz = t[1], -t[0]
        yaw = yaw_facing(nx, nz)
        for k in range(10):
            top = y - 0.62 * (k + 1)
            c = (p[0] + nx * (9.5 + k), p[1] + nz * (9.5 + k))
            box_mb(mb, c[0], c[1], 6.0, 1.0, -7.0, top, yaw, WOOD if k % 2 else TR("stair_tread"), "+z-x+x-y+y")
        for sgn in (-1, 1):
            a0 = (p[0] + nx * 9 + t[0] * 3.3 * sgn, p[1] + nz * 9 + t[1] * 3.3 * sgn)
            a1 = (p[0] + nx * 19 + t[0] * 3.3 * sgn, p[1] + nz * 19 + t[1] * 3.3 * sgn)
            for hy in (2.6, 1.2):
                mb.face([B(a0, y + hy), B(a1, y + hy - 6.2), B(a1, y + hy - 6.0), B(a0, y + hy + 0.2)], TR("rail_white"), None,
                        (t[0] * sgn, -t[1] * sgn, 0))
                mb.face([B(a1, y + hy - 6.2), B(a0, y + hy), B(a0, y + hy + 0.2), B(a1, y + hy - 6.0)], TR("rail_white"), None,
                        (-t[0] * sgn, t[1] * sgn, 0))
        BW_STAIRS.append(dict(top=[round(p[0] + nx * 9, 2), round(p[1] + nz * 9, 2)], dir=[round(nx, 3), round(nz, 3)],
                              yaw=round(yaw, 1), from_y=y, to_y=round(y - 6.2, 2)))
    for i in range(len(P) - 1):
        if any(abs(i - si) <= 1 for si in stairs):
            continue
        a, b = rail[i], rail[i + 1]
        for hy in (y + 3.0, y + 1.6):
            mb.face([B(a, hy), B(b, hy), B(b, hy + 0.25), B(a, hy + 0.25)], TR("rail_white"), None, (T[i][1], T[i][0], 0))
            mb.face([B(b, hy), B(a, hy), B(a, hy + 0.25), B(b, hy + 0.25)], TR("rail_white"), None, (-T[i][1], -T[i][0], 0))
    return [(inner[i], outer[i]) for i in range(len(P))]


def lookout_deck(mb, c=(800.0, -52.0), yaw=-5.0):
    box_mb(mb, c[0], c[1], 28, 22, 0.5, 1.2, yaw, WOOD, "+z-x+x-y+y")
    a = math.radians(yaw)
    for lx, lz, w, d in ((14, 0, 0.4, 22), (0, -11, 28, 0.4), (0, 11, 28, 0.4)):
        x, z = local_to_world(c, yaw, lx, lz)
        box_mb(mb, x, z, w, d, 1.2, 4.4, yaw, TR("rail_white"), "-x+x-y+y+z")
    return c


# =============================================================== markings (Blender coords, st UVs)
def mark_quad(mb, p, t, along0, along1, across0, across1, y, region):
    nx, nz = -t[1], t[0]
    pts = []
    for a, c in ((along0, across0), (along1, across0), (along1, across1), (along0, across1)):
        pts.append(B((p[0] + t[0] * a + nx * c, p[1] + t[1] * a + nz * c), y))
    mb.face(pts, TR(region), ("st", [(0, 0), (1, 0), (1, 1), (0, 1)]), (0, 0, 1))


def junction_clear(p, rid, centrelines, extra=4.0):
    for rb in ROUNDABOUTS:
        if math.hypot(p[0] - rb["c"][0], p[1] - rb["c"][1]) < rb["R"] + extra:
            return True
    for rd in ROADS:
        if rd["id"] == rid or rd["kind"] not in ("road", "boulevard"):
            continue
        P = centrelines[rd["id"]]
        hw = rd["w"] / 2.0 + extra
        for q in P[::2]:
            if abs(q[0] - p[0]) < hw + 3 and abs(q[1] - p[1]) < hw + 3 and math.hypot(q[0] - p[0], q[1] - p[1]) < hw:
                return True
    return False


def zebra(mb, p, t, hw, y=0.03):
    k = -hw + 1.8
    while k + 1.6 <= hw - 1.0:
        mark_quad(mb, p, t, -3.0, 3.0, k, k + 1.6, y, "zebra")
        k += 3.2


def markings(mb, centrelines):
    crossings = []
    for rd in ROADS:
        if rd["kind"] not in ("road", "boulevard"):
            continue
        P = centrelines[rd["id"]]
        T = tangents(P, False)
        hw = rd["w"] / 2.0
        clear = [junction_clear(p, rd["id"], centrelines) for p in P]
        acc = 0.0
        for i in range(len(P) - 1):
            seglen = math.hypot(P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1])
            acc += seglen
            if clear[i] or clear[i + 1]:
                continue
            if rd["kind"] == "boulevard":
                for off in (-0.55, 0.25):
                    mark_quad(mb, P[i], T[i], 0, seglen + 0.05, off, off + 0.3, 0.03, "lane_yellow")
            elif (acc % 12.0) < seglen + 0.01 and i % 4 == 0:
                mark_quad(mb, P[i], T[i], 0, 5.0, -0.25, 0.25, 0.03, "lane_white")
        # crosswalk just outside each junction zone, at both ends
        for rng in (range(len(P)), range(len(P) - 1, -1, -1)):
            seen = False
            for i in rng:
                if clear[i]:
                    seen = True
                    continue
                if seen:
                    step = 1 if rng.step > 0 else -1
                    k = min(max(i + step * 2, 0), len(P) - 1)
                    zebra(mb, P[k], T[k], hw)
                    crossings.append(dict(road=rd["id"], at=[round(P[k][0], 1), round(P[k][1], 1)]))
                break
    # alley / trail mouths: crosswalk on the road they meet
    for rd in ROADS:
        if rd["kind"] in ("road", "boulevard"):
            continue
        for end in (rd["pts"][0], rd["pts"][-1]):
            best = None
            for ro in ROADS:
                if ro["kind"] not in ("road", "boulevard"):
                    continue
                P = centrelines[ro["id"]]
                for k, q in enumerate(P):
                    d = math.hypot(q[0] - end[0], q[1] - end[1])
                    if d < ro["w"] / 2.0 + SW + 6 and (best is None or d < best[0]):
                        best = (d, ro, k)
            if best and not junction_clear(centrelines[best[1]["id"]][best[2]], best[1]["id"], centrelines, 2.0):
                ro, k = best[1], best[2]
                P = centrelines[ro["id"]]
                zebra(mb, P[k], tangents(P, False)[k], ro["w"] / 2.0)
                crossings.append(dict(road=ro["id"], at=[round(P[k][0], 1), round(P[k][1], 1)], meets=rd["id"]))
    return crossings


# =============================================================== ridge + outcrops
RIDGE_A, RIDGE_B = (36.0, -246.0), (246.0, -434.0)


def ridge_fn(edge):
    ux, uz = RIDGE_B[0] - RIDGE_A[0], RIDGE_B[1] - RIDGE_A[1]
    L = math.hypot(ux, uz)
    U = (ux / L, uz / L)
    V = (U[1], -U[0])
    if V[0] > 0:
        V = (-V[0], -V[1])

    def h(x, z, u, v):
        dc = poly_dist(edge, x, z)
        if VARIANT["green_ridge"]:
            # grassy wooded hill; only the tunnel face (v ~ 0, middle of the run) and the sea side are rock
            mid = smooth(0.0, 60.0, u) * smooth(0.0, 60.0, L - u)
            face = smooth(0.0, 3.0 + 40.0 * (1 - mid), v)
            f = face * smooth(0.0, 10.0, dc) * smooth(0.0, 30.0, u) * smooth(0.0, 30.0, L - u)
            hill = (26.0 + 6.0 * noise2(x, z, 77, 80.0)) * (0.55 + 0.45 * smooth(0.0, 90.0, v)) + 2.0 * noise2(x, z, 78, 21.0)
            return -0.6 + f * hill
        f = smooth(0.0, 7.0, v) * smooth(0.0, 14.0, dc) * smooth(0.0, 45.0, u) * smooth(0.0, 45.0, L - u)
        hill = 38.0 + 12.0 * noise2(x, z, 77, 70.0) + 4.0 * noise2(x, z, 78, 17.0)
        return -0.6 + f * hill
    return U, V, L, h


def mound_fn(c, R, H, seed):
    def h(x, z, u, v):
        r = math.hypot(x - c[0], z - c[1])
        return -0.6 + H * smooth(R, R * 0.35, r) * (0.8 + 0.25 * noise2(x, z, seed, 14.0))
    return h


# =============================================================== tiles: clip MB faces to rectangles
def clip_face(pts, st, x0, x1, y0, y1):
    poly = [(p, s) for p, s in zip(pts, st)] if st else [(p, None) for p in pts]
    for axis, val, keep_ge in ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False)):
        if not poly:
            break
        out = []
        for i in range(len(poly)):
            a, sa = poly[i]
            b, sb = poly[(i + 1) % len(poly)]
            ina = a[axis] >= val if keep_ge else a[axis] <= val
            inb = b[axis] >= val if keep_ge else b[axis] <= val
            if ina:
                out.append((a, sa))
            if ina != inb:
                t = (val - a[axis]) / (b[axis] - a[axis])
                p = tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
                s = None if sa is None else (sa[0] + (sb[0] - sa[0]) * t, sa[1] + (sb[1] - sa[1]) * t)
                out.append((p, s))
        poly = out
    if len(poly) < 3:
        return None, None
    return [p for p, _ in poly], ([s for _, s in poly] if st else None)


def split_tiles(mb, edges_x, edges_y):
    tiles = {}
    for pts, fam, uv in mb.faces:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        st = uv[1] if (uv and uv[0] == "st") else None
        for ix in range(len(edges_x) - 1):
            if max(xs) < edges_x[ix] or min(xs) > edges_x[ix + 1]:
                continue
            for iy in range(len(edges_y) - 1):
                if max(ys) < edges_y[iy] or min(ys) > edges_y[iy + 1]:
                    continue
                cp, cst = clip_face(pts, st, edges_x[ix], edges_x[ix + 1], edges_y[iy], edges_y[iy + 1])
                if cp is None:
                    continue
                key = (ix, iy)
                tiles.setdefault(key, MB())
                tb = tiles[key]
                # keep the original orientation (clip preserves winding)
                tb.faces.append((cp, fam, ("st", cst) if cst else (uv if uv == "fit" else None)))
    return tiles


# =============================================================== collision (Roblox axes)
def cf_box(centre, right, up, size, kind, note=""):
    """Roblox CFrame components (x, y, z, R00..R22) from right/up axes (back = right x up)."""
    rx, ry, rz = right
    ux, uy, uz = up
    bx, by, bz = ry * uz - rz * uy, rz * ux - rx * uz, rx * uy - ry * ux
    cf = [round(v, 3) for v in (centre[0], centre[1], centre[2], rx, ux, bx, ry, uy, by, rz, uz, bz)]
    e = dict(kind=kind, cframe=cf, size=[round(s, 2) for s in size])
    if note:
        e["note"] = note
    return e


def raster_boxes(classify, x0, x1, z0, z1, cell=4.0):
    """Greedy-merge a class raster into axis boxes. classify(x, z) -> top y or None."""
    nx, nz = int(math.ceil((x1 - x0) / cell)), int(math.ceil((z1 - z0) / cell))
    g = [[classify(x0 + (i + 0.5) * cell, z0 + (j + 0.5) * cell) for j in range(nz)] for i in range(nx)]
    used = [[False] * nz for _ in range(nx)]
    out = []
    for i in range(nx):
        for j in range(nz):
            v = g[i][j]
            if v is None or used[i][j]:
                continue
            j1 = j
            while j1 + 1 < nz and not used[i][j1 + 1] and g[i][j1 + 1] == v:
                j1 += 1
            i1 = i
            while i1 + 1 < nx and all(not used[i1 + 1][k] and g[i1 + 1][k] == v for k in range(j, j1 + 1)):
                i1 += 1
            for a in range(i, i1 + 1):
                for b in range(j, j1 + 1):
                    used[a][b] = True
            out.append((x0 + i * cell, x0 + (i1 + 1) * cell, z0 + j * cell, z0 + (j1 + 1) * cell, v))
    return out


def skirt_boxes(rows, wt, chunk=8):
    """Tilted slabs following the skirt from the plateau edge to just under the waterline."""
    out = []
    n, nr = len(rows), len(rows[0])
    for i0 in range(0, n, chunk):
        idx = [(i0 + k) % n for k in range(chunk + 1)]
        sand = sum(wt["B"][i] + wt["W"][i] for i in idx) / len(idx)
        groups = [(0, 2), (2, 4), (4, 5)] if sand > 0.5 else [(0, 3), (3, 5)]
        for ra, rb in groups:
            top = [rows[i % n][ra] for i in idx]
            bot = [rows[i % n][rb] for i in idx]
            pa = [sum(p[k] for p in top) / len(top) for k in range(3)]
            pb = [sum(p[k] for p in bot) / len(bot) for k in range(3)]
            ta, tb = rows[idx[0] % n][ra], rows[idx[-1] % n][ra]
            tx, tz = tb[0] - ta[0], tb[1] - ta[1]
            w = math.hypot(tx, tz) + 3.0
            if w < 1.0:
                continue
            tx, tz = tx / (w - 3.0 or 1), tz / (w - 3.0 or 1)
            # down-slope vector in Roblox (x, y, z)
            dv = (pb[0] - pa[0], pb[2] - pa[2], pb[1] - pa[1])
            dl = math.sqrt(sum(c * c for c in dv)) or 1.0
            dv = tuple(c / dl for c in dv)
            right = (tx, 0.0, tz)
            up = (right[1] * dv[2] - right[2] * dv[1], right[2] * dv[0] - right[0] * dv[2], right[0] * dv[1] - right[1] * dv[0])
            if up[1] < 0:
                right = (-right[0], 0.0, -right[2])
                up = (-up[0], -up[1], -up[2])
            ul = math.sqrt(sum(c * c for c in up)) or 1.0
            up = tuple(c / ul for c in up)
            th = 4.0
            mid = ((pa[0] + pb[0]) / 2 - up[0] * th / 2, (pa[2] + pb[2]) / 2 - up[1] * th / 2, (pa[1] + pb[1]) / 2 - up[2] * th / 2)
            # local Z (back) is along the slope: size = (along coast, thickness, down-slope length)
            out.append(cf_box(mid, right, up, (w, th, dl + 1.0), "shore", "sand" if sand > 0.5 else "cliff"))
    return out


# =============================================================== downtown ("grey zone"): buildings, heist lots, plazas
# island_city kit footprints (local X width, local Z depth, height), measured from the FBXs; front = Blender -Y
DT_ASSETS = {
    "isl_tower_a": (40, 38, 198), "isl_tower_b": (40, 38, 178), "isl_tower_c": (40, 38, 207),
    "isl_midrise_a": (39, 38, 74), "isl_midrise_b": (39, 38, 96), "isl_midrise_c": (88, 39, 88),
    "isl_midrise_d": (39, 38, 81), "isl_shoprow_a": (134, 37, 32), "isl_shoprow_b": (86, 37, 50),
    "isl_shoprow_c": (39, 37, 39),
}
DT_TOWERS = ["isl_tower_a", "isl_tower_b", "isl_tower_c"]
MAX_TOWERS = 8
# owner 2026-12-06: three NEW robbable downtown sites (buildings by another Blender agent; we reserve + frame lots)
HEIST_LOTS = [
    dict(id="heist_lot_donuts", name="Sprinkle Ring Donuts", want=(208.0, -92.0), yaw=-90.0, size=(58.0, 44.0), h=22.0,
         tint=(0.96, 0.62, 0.74, 1), front_street="loop_west", exit_street="alley_toffee",
         note="corner shop on the cinnamon-bun side of downtown; front on Crumb Loop (west), side/back door onto Toffee Alley"),
    dict(id="heist_lot_creamery", name="Frosty Paws Creamery", want=(372.0, -174.0), yaw=90.0, size=(60.0, 50.0), h=22.0,
         tint=(0.62, 0.86, 0.96, 1), front_street="clock_st", exit_street="alley_cocoa",
         note="faces the clock plaza across Clockwork Street; back door onto Cocoa Alley"),
    dict(id="heist_lot_cereal", name="Crunchtime Cereal Depot", want=(586.0, -96.0), yaw=37.0, size=(88.0, 68.0), h=26.0,
         tint=(0.98, 0.80, 0.42, 1), front_street="loop_north", exit_street="alley_clock",
         note="snack warehouse + loading yard on the SE downtown edge toward the harbour; back gate onto Clock Passage"),
]
DT_PARKS = []          # [(centre, r)] pocket parks, filled by plan_downtown (ground class Centre = lawn)
DT = {}                # plan_downtown() result
ASSET_SRC = {          # relative to <out>
    "prop_plaza_lamp": "fbx/bld_hollow_gate_plaza/prop_plaza_lamp.fbx",
    "prop_plaza_bench": "fbx/bld_hollow_gate_plaza/prop_plaza_bench.fbx",
    "prop_plaza_planter": "fbx/bld_hollow_gate_plaza/prop_plaza_planter.fbx",
    "prop_street_lamp": "fbx/crumbton_houses_streets/prop_street_lamp.fbx",
    "prop_street_bin": "fbx/crumbton_houses_streets/prop_street_bin.fbx",
    "prop_hydrant": "fbx/crumbton_houses_streets/prop_hydrant.fbx",
    "prop_palm": "fbx/crumbton_houses_streets/prop_palm.fbx",
}
for _a in list(DT_ASSETS) + ["isl_clock_tower", "isl_lighthouse", "isl_pier_straight", "isl_pier_t_end", "isl_rowboat",
                             "isl_fishing_boat", "isl_motor_launch", "isl_snack_ferry", "isl_planter_round", "isl_planter_long",
                             "isl_paving_inlay"]:
    ASSET_SRC[_a] = "island_city/%s.fbx" % _a
KIT_PIECES = ["dt_trolley_shelter", "dt_newsstand", "dt_cafe_set", "dt_bike_rack", "dt_tree_grate", "dt_fountain_court"]
for _a in KIT_PIECES:
    ASSET_SRC[_a] = "crumbton_island/kit/%s.fbx" % _a
for _a in ("fol_tree_shade", "fol_tree_blossom", "fol_tree_sapling", "fol_flowers_sunny", "fol_flowers_berry",
           "fol_bush_round", "fol_bush_flowering", "fol_hedge_trimmed", "fol_tree_palm_twin"):
    ASSET_SRC[_a] = "fbx/foliage_kit/foliage_kit.fbx#" + _a
FURN_COLLISION = {"prop_plaza_lamp": "Box", "prop_street_lamp": "Box", "prop_plaza_bench": "Box", "prop_street_bin": "Box",
                  "prop_hydrant": "Box", "dt_trolley_shelter": "Hull", "dt_newsstand": "Box", "dt_cafe_set": "Box",
                  "dt_bike_rack": "Box", "dt_tree_grate": "none (walkable)", "dt_fountain_court": "Hull",
                  "isl_planter_round": "Box", "isl_planter_long": "Box", "isl_paving_inlay": "none (flush)",
                  "isl_clock_tower": "Box"}


def _seg_index(centrelines):
    cell = 16.0
    grid, segs = {}, []
    for rd in ROADS:
        P = centrelines[rd["id"]]
        if rd["kind"] in ("road", "boulevard"):
            clr = rd["w"] / 2.0 + SW + (2 if rd["kind"] == "boulevard" else 0)
        else:
            clr = rd["w"] / 2.0 + 0.5
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            k = len(segs)
            segs.append((a, b, clr, rd["id"], rd["kind"]))
            pad = clr + 14
            for gx in range(int(math.floor((min(a[0], b[0]) - pad) / cell)), int(math.floor((max(a[0], b[0]) + pad) / cell)) + 1):
                for gz in range(int(math.floor((min(a[1], b[1]) - pad) / cell)), int(math.floor((max(a[1], b[1]) + pad) / cell)) + 1):
                    grid.setdefault((gx, gz), []).append(k)
    return grid, segs, cell


def _road_ok(x, z, idx, margin=0.5, skip=None):
    grid, segs, cell = idx
    for k in grid.get((int(math.floor(x / cell)), int(math.floor(z / cell))), ()):
        a, b, clr, rid, kind = segs[k]
        if rid == skip:
            continue
        if seg_dist(x, z, a, b) < clr + margin:
            return False
    for rb in ROUNDABOUTS:
        if math.hypot(x - rb["c"][0], z - rb["c"][1]) < rb["R"] + SW + margin:
            return False
    return True


def _nearest_seg(x, z, idx, kinds=("road", "boulevard", "alley")):
    grid, segs, cell = idx
    best = None
    gx, gz = int(math.floor(x / cell)), int(math.floor(z / cell))
    for ddx in (-2, -1, 0, 1, 2):
        for ddz in (-2, -1, 0, 1, 2):
            for k in grid.get((gx + ddx, gz + ddz), ()):
                a, b, clr, rid, kind = segs[k]
                if kind not in kinds:
                    continue
                d = seg_dist(x, z, a, b)
                if best is None or d < best[0]:
                    best = (d, k)
    if best is None:
        return None
    a, b, clr, rid, kind = segs[best[1]]
    dx, dz = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dz * dz or 1.0
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (z - a[1]) * dz) / l2))
    return dict(d=best[0], q=(a[0] + dx * t, a[1] + dz * t), clr=clr, rid=rid, kind=kind)


def rect_samples(x, z, yaw, w, d, step=4.0):
    nu, nv = max(1, int(math.ceil(w / step))), max(1, int(math.ceil(d / step)))
    return [local_to_world((x, z), yaw, -w / 2 + w * i / nu, -d / 2 + d * j / nv) for i in range(nu + 1) for j in range(nv + 1)]


def in_rect(px, pz, r, margin=0.0):
    x, z, yaw, w, d = r[:5]
    a = math.radians(yaw)
    dx, dz = px - x, pz - z
    lx = dx * math.cos(a) - dz * math.sin(a)
    lz = dx * math.sin(a) + dz * math.cos(a)
    return abs(lx) <= w / 2 + margin and abs(lz) <= d / 2 + margin


def yaw_facing(fx, fz):
    """yaw whose local +Z (front) points along (fx, fz)."""
    return math.degrees(math.atan2(fx, fz))


STATS = {}
COURT = (440.0, -96.0)      # downtown fountain / statue court


def plan_downtown(centrelines, edge, crossings):
    rng = random.Random(1206)
    idx = _seg_index(centrelines)
    core = next(l["poly"] for l in LOTS if l["id"] == "downtown_core")
    clock_c, clock_r = (492.0, -128.0), 38.0
    rects = []          # occupied (x, z, yaw, w, d[, tag])
    other_lots = [l["poly"] for l in LOTS if l["id"] not in ("downtown_core", "clock_plaza")]

    def free_pt(px, pz, margin=0.5, need_core=True):
        if need_core and not inside(core, px, pz):
            return False
        if not inside(edge, px, pz):
            return False
        if math.hypot(px - clock_c[0], pz - clock_c[1]) < clock_r + 1.0:
            return False
        return _road_ok(px, pz, idx, margin)

    def overlaps(r, sep=1.5):
        x, z, yaw, w, d = r
        for o in rects:
            if math.hypot(o[0] - x, o[1] - z) > (math.hypot(o[3], o[4]) + math.hypot(w, d)) / 2 + sep:
                continue
            if any(in_rect(px, pz, o, sep) for px, pz in rect_samples(*r, step=5)):
                return True
            if any(in_rect(px, pz, r, sep) for px, pz in rect_samples(*o[:5], step=5)):
                return True
        return False

    def fits(r, need_core=True, sep=1.5):
        STATS["calls"] = STATS.get("calls", 0) + 1
        if not all(free_pt(px, pz, 0.5, need_core) for px, pz in rect_samples(*r, step=max(r[3], r[4]))):
            STATS["corner"] = STATS.get("corner", 0) + 1
            return False
        if overlaps(r, sep):
            STATS["overlap"] = STATS.get("overlap", 0) + 1
            return False
        if not all(free_pt(px, pz, 0.5, need_core) for px, pz in rect_samples(*r, step=max(r[3], r[4]))):
            return False
        if not all(free_pt(px, pz, 0.5, need_core) for px, pz in rect_samples(*r, step=4)):
            return False
        return not overlaps(r, sep)

    # 1) heist lots (reserved first, framed by an 8-stud apron so patrols / carts / yards stay clear)
    lots = []
    for hl in HEIST_LOTS:
        w, d = hl["size"]
        best = None
        for scale in (1.0, 0.94, 0.88):
            for dyaw in (0, -8, 8, -16, 16):
                for ox in range(-24, 25, 4):
                    for oz in range(-24, 25, 4):
                        cost = ox * ox + oz * oz + 4 * dyaw * dyaw + (1 - scale) * 4000
                        if best is not None and cost >= best[0]:
                            continue
                        r = (hl["want"][0] + ox, hl["want"][1] + oz, hl["yaw"] + dyaw, w * scale, d * scale)
                        if fits(r, need_core=False, sep=4.0):
                            best = (cost, r)
            if best:
                break
        if not best:
            print("[downtown] WARNING: no fit for %s" % hl["id"])
            continue
        x, z, yaw, w2, d2 = best[1]
        rects.append((x, z, yaw, w2 + 16, d2 + 16, hl["id"]))
        lots.append(dict(hl, x=x, z=z, yaw=yaw, w=w2, d=d2))
    # 2) frontage: island_city buildings along every downtown street, front to the street
    blds, towers = [], [0]
    IF = ["dt_infill_f", "dt_infill_e", "dt_infill_c", "dt_infill_b", "dt_infill_a", "dt_infill_d"]
    seq = {"boulevard": ["T", "isl_midrise_c", "isl_shoprow_b", "isl_midrise_b", "isl_midrise_d", "isl_shoprow_c"],
           "clock_st": ["isl_midrise_b", "T", "isl_shoprow_b", "isl_midrise_a", "isl_shoprow_c"],
           "loop": ["isl_shoprow_a", "isl_shoprow_b", "isl_midrise_c", "T", "isl_midrise_a", "isl_midrise_d",
                    "isl_shoprow_c"],
           "alley": ["isl_shoprow_c", "isl_midrise_a", "isl_midrise_d"],
           "infill": IF}
    # fountain court reserved up front (statue court at the Clockwork St / boulevard corner)
    court = dict(x=COURT[0], z=COURT[1], r=14.0)
    rects.append((COURT[0], COURT[1], 0.0, 31.0, 31.0, "court"))

    def cands(key):
        if PASS[0] == "infill":
            return list(IF)
        out = []
        for a in seq[key]:
            if a == "T":
                if towers[0] < MAX_TOWERS and rng.random() < (1.0 if key != "loop" else 0.5):
                    out.append(rng.choice(DT_TOWERS))
            else:
                out.append(a)
        head = out[:2]
        rng.shuffle(head)
        return head + out[2:]
    order = ["boulevard", "clock_st", "loop_north", "loop_south", "loop_west", "alley_cocoa", "alley_toffee", "alley_clock"]
    PASS = ["kit"]
    for rid in order + ["#"] + order:
        if rid == "#":
            PASS[0] = "infill"
            continue
        rd = next(r for r in ROADS if r["id"] == rid)
        key = "boulevard" if rid == "boulevard" else ("clock_st" if rid == "clock_st" else ("alley" if rd["kind"] == "alley" else "loop"))
        P = centrelines[rid]
        T = tangents(P, False)
        clr = rd["w"] / 2.0 + ((SW + (2 if rd["kind"] == "boulevard" else 0)) if rd["kind"] != "alley" else 0.5)
        for side in (1, -1):
            i = 0
            while i < len(P) - 1:
                nx, nz = -T[i][1] * side, T[i][0] * side
                placed = False
                for a in cands(key):
                    w, d, h = DT_ASSETS[a]
                    j = i + int(math.ceil(w / 3.0))
                    if j >= len(P):
                        continue
                    ux, uz = P[j][0] - P[i][0], P[j][1] - P[i][1]
                    ul = math.hypot(ux, uz) or 1.0
                    ux, uz = ux / ul, uz / ul
                    cnx, cnz = -uz * side, ux * side            # chord normal toward this side
                    mx, mz = (P[i][0] + P[j][0]) / 2, (P[i][1] + P[j][1]) / 2
                    sag = max(0.0, max((P[k][0] - mx) * cnx + (P[k][1] - mz) * cnz for k in range(i, j + 1)))
                    for extra in (0.0, 2.5, 5.0):
                        off = clr + sag + d / 2 + 1.0 + extra
                        cx, cz = mx + cnx * off, mz + cnz * off
                        r = (cx, cz, yaw_facing(-cnx, -cnz), w, d)
                        if fits(r):
                            rects.append(r + (a,))
                            blds.append(dict(asset=a, x=cx, z=cz, yaw=r[2], w=w, d=d, h=h, street=rid))
                            towers[0] += a in DT_TOWERS
                            i = j + 1
                            placed = True
                            break
                    if placed:
                        break
                if not placed:
                    i += 1
    # 3) interior fill (second row, front to the nearest street)
    xs, zs = [p[0] for p in core], [p[1] for p in core]
    for gx in range(int(min(xs)), int(max(xs)), 6):
        for gz in range(int(min(zs)), int(max(zs)), 6):
            if not free_pt(gx, gz, 2.0) or any(in_rect(gx, gz, o, 2.0) for o in rects):
                continue
            ns = _nearest_seg(gx, gz, idx)
            if not ns:
                continue
            yaw = yaw_facing(ns["q"][0] - gx, ns["q"][1] - gz)
            for a in (([rng.choice(DT_TOWERS)] if towers[0] < MAX_TOWERS + 2 else []) +
                      ["isl_midrise_b", "isl_midrise_d", "isl_midrise_a", "isl_shoprow_c"] + IF):
                w, d, h = DT_ASSETS[a]
                r = (gx, gz, yaw, w, d)
                if fits(r):
                    rects.append(r + (a,))
                    blds.append(dict(asset=a, x=gx, z=gz, yaw=yaw, w=w, d=d, h=h, street=ns["rid"] + " (2nd row)"))
                    towers[0] += a in DT_TOWERS
                    break
    # 4) leftovers -> fountain court, pocket parks, plaza dressing
    step = 6
    free, blocked = [], []
    for gx in range(int(min(xs)) - 6, int(max(xs)) + 7, step):
        for gz in range(int(min(zs)) - 6, int(max(zs)) + 7, step):
            if not inside(core, gx, gz):
                continue
            if free_pt(gx, gz, 1.0) and not any(in_rect(gx, gz, o, 2.0) for o in rects):
                free.append((gx, gz))
            else:
                blocked.append((gx, gz))
    blocked += resample(core, 6.0, True)
    blocked += circle(clock_c, clock_r + 2, 40)
    try:
        import numpy as np
        F = np.array(free, np.float32).reshape(-1, 2)
        Bk = np.array(blocked, np.float32)
        clear = [float(c) for c in np.sqrt(((F[:, None, :] - Bk[None, :, :]) ** 2).sum(-1)).min(1)] if len(F) else []
    except ImportError:
        clear = [min(math.hypot(f[0] - b[0], f[1] - b[1]) for b in blocked) for f in free]
    cand = sorted(zip(clear, free), reverse=True)
    parks, taken = [], [((court["x"], court["z"]), 16.0)]
    for c, p in cand:
        if math.hypot(p[0] - court["x"], p[1] - court["z"]) < 18:
            continue
        if c >= 9.0 and len(parks) < 14 and all(math.hypot(p[0] - q[0], p[1] - q[1]) > r + min(c - 1.5, 20) + 5 for q, r in taken):
            r = min(c - 1.5, 20.0)
            parks.append(dict(x=p[0], z=p[1], r=r))
            taken.append((p, r))
    DT_PARKS[:] = [((p["x"], p["z"]), p["r"]) for p in parks]
    furn = []

    def add(asset, x, z, yaw, tag="", **kw):
        e = dict(asset=asset, x=round(x, 2), z=round(z, 2), yaw=round(yaw, 1), tag=tag)
        e.update(kw)
        furn.append(e)
        return e

    def furn_ok(x, z, r=2.5):
        return all(math.hypot(f["x"] - x, f["z"] - z) > r for f in furn[-300:])
    # clock plaza: clock tower, benches, planters, lamps, inlays
    add("isl_clock_tower", clock_c[0], clock_c[1], 0, "clock_plaza")
    for k in range(4):
        a = math.radians(45 + 90 * k)
        add("isl_paving_inlay", clock_c[0] + 12 * math.cos(a), clock_c[1] + 12 * math.sin(a), 45, "clock_plaza", y=Y_TOP + 0.03)
        a2 = math.radians(90 * k)
        bx, bz = clock_c[0] + 19 * math.cos(a2), clock_c[1] + 19 * math.sin(a2)
        add("prop_plaza_bench", bx, bz, yaw_facing(clock_c[0] - bx, clock_c[1] - bz), "clock_plaza")
        add("isl_planter_round", clock_c[0] + 26 * math.cos(a), clock_c[1] + 26 * math.sin(a), 0, "clock_plaza")
        add("prop_plaza_lamp", clock_c[0] + 33 * math.cos(a2 + 0.4), clock_c[1] + 33 * math.sin(a2 + 0.4), 0, "clock_plaza")
    add("dt_bike_rack", clock_c[0] + 31 * math.cos(2.4), clock_c[1] + 31 * math.sin(2.4), 30, "clock_plaza")
    add("dt_newsstand", clock_c[0] + 30 * math.cos(-0.9), clock_c[1] + 30 * math.sin(-0.9),
        yaw_facing(-math.cos(-0.9), -math.sin(-0.9)), "clock_plaza")
    if court:
        add("dt_fountain_court", court["x"], court["z"], 0, "fountain_court")
        for k in range(4):
            a = math.radians(22 + 90 * k)
            bx, bz = court["x"] + 16.5 * math.cos(a), court["z"] + 16.5 * math.sin(a)
            if free_pt(bx, bz, 0.5):
                add("prop_plaza_bench", bx, bz, yaw_facing(court["x"] - bx, court["z"] - bz), "fountain_court")
    for k, pk in enumerate(parks):
        trees = 1 if pk["r"] < 14 else (2 if pk["r"] < 18 else 3)
        for t in range(trees):
            a = 2 * math.pi * (t + 0.3 * k) / trees
            rr = 0 if trees == 1 else pk["r"] * 0.45
            add("fol_tree_blossom" if (k + t) % 2 else "fol_tree_shade", pk["x"] + rr * math.cos(a), pk["z"] + rr * math.sin(a),
                rng.uniform(0, 360), "pocket_park", scale=1.5)
        for t in range(2):
            a = math.pi * t + 0.8
            bx, bz = pk["x"] + (pk["r"] - 2.5) * math.cos(a), pk["z"] + (pk["r"] - 2.5) * math.sin(a)
            add("prop_plaza_bench", bx, bz, yaw_facing(pk["x"] - bx, pk["z"] - bz), "pocket_park")
        for t in range(4):
            a = 2 * math.pi * t / 4 + 0.4
            add("fol_flowers_sunny" if t % 2 else "fol_flowers_berry", pk["x"] + pk["r"] * 0.7 * math.cos(a),
                pk["z"] + pk["r"] * 0.7 * math.sin(a), rng.uniform(0, 360), "pocket_park", scale=1.6)
    # plaza dressing on the remaining open paving
    items = ["isl_paving_inlay", "dt_tree_grate", "isl_planter_round", "dt_cafe_set", "isl_planter_long", "dt_tree_grate",
             "prop_plaza_bench", "dt_bike_rack"]
    used = [(q, r + 3) for q, r in taken]
    n_it = 0
    for c, p in cand:
        if c < 5.0:
            break
        if any(math.hypot(p[0] - q[0], p[1] - q[1]) < r for q, r in used):
            continue
        it = items[n_it % len(items)]
        n_it += 1
        ns = _nearest_seg(p[0], p[1], idx)
        yaw = yaw_facing(ns["q"][0] - p[0], ns["q"][1] - p[1]) if ns else 0.0
        add(it, p[0], p[1], yaw if it != "isl_paving_inlay" else 0.0, "plaza", y=Y_TOP + 0.03 if it == "isl_paving_inlay" else Y_TOP)
        if it == "dt_tree_grate":
            add(rng.choice(["fol_tree_shade", "fol_tree_sapling"]), p[0], p[1], rng.uniform(0, 360), "plaza", scale=1.3)
        used.append((p, 11.0))
    # 5) street furniture along every street (dense downtown, lamps elsewhere)
    cross = [c["at"] for c in crossings]
    for rd in ROADS:
        if rd["kind"] not in ("road", "boulevard"):
            continue
        P = centrelines[rd["id"]]
        T = tangents(P, False)
        hw = rd["w"] / 2.0
        wk = SW + (2 if rd["kind"] == "boulevard" else 0)
        for side in (1, -1):
            run = 0.0
            for i in range(1, len(P) - 1):
                run += math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])
                nx, nz = -T[i][1] * side, T[i][0] * side
                curb = (P[i][0] + nx * (hw + 1.4), P[i][1] + nz * (hw + 1.4))
                wall = (P[i][0] + nx * (hw + wk - 1.6), P[i][1] + nz * (hw + wk - 1.6))
                dense = inside(core, curb[0], curb[1]) or poly_dist(core, curb[0], curb[1]) < 20
                if junction_clear(P[i], rd["id"], centrelines, 6.0):
                    continue
                if any(abs(c[0] - curb[0]) < 9 and abs(c[1] - curb[1]) < 9 for c in cross):
                    continue
                if not inside(edge, wall[0], wall[1]) or any(inside(l, curb[0], curb[1]) for l in other_lots):
                    continue
                if not _road_ok(curb[0], curb[1], idx, -SW + 1.0, skip=rd["id"]):
                    continue
                face_road = yaw_facing(-nx, -nz)
                ph = run + (0 if side > 0 else 15)
                spacing = 30.0 if dense else 42.0
                free_wall = furn_ok(*wall) and not any(in_rect(wall[0], wall[1], o, 1.0) for o in rects)
                if (ph % spacing) < 3.05 and furn_ok(*curb):
                    add("prop_plaza_lamp" if dense else "prop_street_lamp", curb[0], curb[1], face_road, "street")
                elif dense and ((ph + 15) % 30) < 3.05 and furn_ok(*curb):
                    add("dt_tree_grate", curb[0], curb[1], face_road, "street")
                    add(rng.choice(["fol_tree_shade", "fol_tree_sapling"]), curb[0], curb[1], rng.uniform(0, 360), "street", scale=1.2)
                elif dense and ((ph + 8) % 60) < 3.05 and free_wall:
                    add("prop_plaza_bench", wall[0], wall[1], face_road, "street")
                elif ((ph + 38) % 60) < 3.05 and free_wall:
                    add("prop_street_bin", wall[0], wall[1], face_road, "street")
                elif ((ph + 50) % 120) < 3.05 and furn_ok(*curb):
                    add("prop_hydrant", curb[0], curb[1], face_road, "street")
    # trolley shelters + newsstands on the busiest frontages
    for rid, fr, side, asset in (("boulevard", 0.33, 1, "dt_trolley_shelter"), ("boulevard", 0.7, -1, "dt_trolley_shelter"),
                                 ("pen_lane", 0.6, 1, "dt_trolley_shelter"), ("boulevard", 0.52, 1, "dt_newsstand"),
                                 ("clock_st", 0.45, -1, "dt_newsstand"), ("loop_north", 0.45, -1, "dt_newsstand")):
        rd = next(r for r in ROADS if r["id"] == rid)
        P = centrelines[rid]
        T = tangents(P, False)
        hw = rd["w"] / 2.0 + SW + (2 if rd["kind"] == "boulevard" else 0)
        for k in range(0, 40):
            i = min(len(P) - 2, max(1, int(len(P) * fr) + (k // 2) * (1 if k % 2 else -1) * 2))
            nx, nz = -T[i][1] * side, T[i][0] * side
            x, z = P[i][0] + nx * (hw - 3.0), P[i][1] + nz * (hw - 3.0)
            if (furn_ok(x, z, 7.0) and not junction_clear(P[i], rid, centrelines, 8.0)
                    and not any(in_rect(x, z, o, 0.5) for o in rects)):
                add(asset, x, z, yaw_facing(-nx, -nz), "street")
                break
    # cafe tables in front of shop rows
    for b in blds:
        if not b["asset"].startswith("isl_shoprow"):
            continue
        for lx in (-b["w"] / 4, b["w"] / 4):
            x, z = local_to_world((b["x"], b["z"]), b["yaw"], lx, b["d"] / 2 + 3.6)
            if furn_ok(x, z, 4.0):
                add("dt_cafe_set", x, z, b["yaw"], "cafe")
    # heist lot anchors: entrance, exit, patrol loop, cart corner
    lot_out = []
    for lt in lots:
        c, yaw, w, d = (lt["x"], lt["z"]), lt["yaw"], lt["w"], lt["d"]
        def door_to(rid, default_lz):
            P = centrelines.get(rid)
            if not P:
                return local_to_world(c, yaw, 0, default_lz)
            q = min(P, key=lambda p: (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2)
            dx, dz = q[0] - c[0], q[1] - c[1]
            a = math.radians(yaw)
            lx, lz = dx * math.cos(a) - dz * math.sin(a), dx * math.sin(a) + dz * math.cos(a)
            k = 1.0 / max(abs(lx) / (w / 2 + 1.0), abs(lz) / (d / 2 + 1.0), 1e-6)
            return local_to_world(c, yaw, lx * k, lz * k)
        ent = door_to(lt["front_street"], d / 2 + 1.0)
        ext = door_to(lt["exit_street"], -d / 2 - 1.0)
        loop = [local_to_world(c, yaw, sx * (w / 2 + 5), sz * (d / 2 + 5)) for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        cart = local_to_world(c, yaw, w * 0.3, d / 2 + 6)
        lot_out.append(dict(lt, entrance=ent, exit=ext, patrol=loop, cart=cart))
    DT.update(buildings=blds, lots=lot_out, court=court, parks=parks, furniture=furn)
    return DT


# --------------------------------------------------------------- street furniture kit (Blender, front = -Y)
def k_trolley_shelter(lod):
    b = MB()
    W, D, Hh = 12.0, 5.0, 8.6
    seg = 8 if lod == 0 else 6
    for x in (-W / 2 + 0.4, W / 2 - 0.4):
        for y in (-D / 2 + 0.5, D / 2 - 0.4):
            H.cyl_z(b, x, y, 0.0, Hh - 0.4, 0.17, seg, K.IRON)
            if lod == 0:
                H.cyl_z(b, x, y, 0.0, 0.5, 0.28, seg, K.GOLD, r1=0.2, top=K.GOLD)
    b.box(-W / 2 + 0.6, D / 2 - 0.5, 0.6, W / 2 - 0.6, D / 2 - 0.42, Hh - 1.0, K.GLASS_WIN, "-y+y", uv="fit")
    b.box(-W / 2 + 0.4, D / 2 - 0.7, 0.25, W / 2 - 0.4, D / 2 - 0.25, 0.6, K.IRON, "-x+x-y+y+z")
    b.box(-W / 2 + 0.4, D / 2 - 0.7, Hh - 1.0, W / 2 - 0.4, D / 2 - 0.25, Hh - 0.75, K.GOLD, "-x+x-y+y+z-z")
    for x in ((-W / 2 + 0.6, W / 2 - 0.6) if lod else (-W / 2 + 0.6, -W / 6, W / 6, W / 2 - 0.6)):
        b.box(x - 0.08, D / 2 - 0.62, 0.6, x + 0.08, D / 2 - 0.3, Hh - 1.0, K.IRON, "-x+x-y+y")
    prof = [(-D / 2 - 0.9, Hh - 0.45), (-D / 4, Hh - 0.05), (D / 4, Hh + 0.2), (D / 2 + 0.4, Hh + 0.05)]
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        H.slanted_bar(b, -W / 2 - 0.3, W / 2 + 0.3, y0, z0, y1, z1, 0.22, K.P("paint_mint"))
    b.box(-W / 2 - 0.3, -D / 2 - 1.1, Hh - 0.85, W / 2 + 0.3, -D / 2 - 0.85, Hh - 0.4, K.GOLD, "-x+x-y+y+z-z")
    b.add(H.p_bench(lod, length=6.0), (0.0, D / 2 - 1.6, 0.0))
    b.box(W / 2 - 0.15, -D / 2 + 0.3, Hh - 3.4, W / 2 + 0.15, -D / 2 + 2.6, Hh - 1.4, K.T("sign_board"), "-x+x-y+y+z-z")
    b.box(W / 2 - 0.2, -D / 2 + 0.2, Hh - 3.5, W / 2 + 0.2, -D / 2 + 2.7, Hh - 3.35, K.GOLD, "-x+x-y+y+z-z")
    return b


def k_newsstand(lod):
    b = MB()
    W, D, Hh = 6.0, 4.4, 6.4
    b.box(-W / 2, -D / 2, 0.0, W / 2, D / 2, 0.45, K.STONE)
    b.box(-W / 2 + 0.2, -D / 2 + 0.2, 0.45, W / 2 - 0.2, D / 2 - 0.2, 2.6, K.P("paint_cocoa"), "-x+x-y+y")
    b.box(-W / 2 + 0.1, -D / 2 + 0.05, 2.6, W / 2 - 0.1, D / 2 - 0.1, 2.8, K.MARBLE, "-x+x-y+y+z-z")
    b.box(-W / 2 + 0.2, 0.2, 2.8, W / 2 - 0.2, D / 2 - 0.2, Hh - 0.6, K.P("paint_mint"), "-x+x-y+y")
    for x in (-W / 2 + 0.35, W / 2 - 0.35):
        b.box(x - 0.15, -D / 2 + 0.2, 2.8, x + 0.15, 0.2, Hh - 0.6, K.P("paint_mint"), "-x+x-y+y")
    b.box(-W / 2 - 0.35, -D / 2 - 0.35, Hh - 0.6, W / 2 + 0.35, D / 2 + 0.35, Hh - 0.25, K.MARBLE)
    b.box(-W / 2 - 0.3, -D / 2 - 0.3, Hh - 0.25, W / 2 + 0.3, D / 2 + 0.3, Hh - 0.05, K.GOLD, "-x+x-y+y+z")
    H.slanted_bar(b, -W / 2 - 0.2, W / 2 + 0.2, -D / 2 - 0.1, Hh - 0.8, -D / 2 - 1.8, Hh - 2.0, 0.12, K.T("awning_coral"))
    b.box(-W / 2 + 0.5, -0.15, Hh - 0.05, W / 2 - 0.5, 0.15, Hh + 1.3, K.T("sign_board"), "-x+x-y+y+z")
    if lod == 0:
        cols = [K.P("paint_coral"), K.P("paint_butter"), K.P("paint_sky"), K.P("paint_pink"), K.P("paint_cream")]
        for row in range(2):
            for k in range(8):
                x0 = -W / 2 + 0.45 + k * 0.63
                z0 = 3.0 + row * 1.2
                b.box(x0, 0.05, z0, x0 + 0.5, 0.2, z0 + 0.95, cols[(k + row) % 5], "-y+y+z-x+x")
        for k in range(5):
            x0 = -W / 2 + 0.5 + k * 1.0
            b.box(x0, -D / 2 - 0.1, 1.2, x0 + 0.85, -D / 2 + 0.05, 2.3, cols[k % 5], "-y+z-x+x")
    return b


def k_cafe_set(lod):
    b = MB()
    seg = 10 if lod == 0 else 6
    H.cyl_z(b, 0, 0, 0.0, 0.12, 0.65, seg, K.IRON, top=K.IRON)
    H.cyl_z(b, 0, 0, 0.12, 2.4, 0.08, 6, K.IRON)
    H.cyl_z(b, 0, 0, 2.4, 2.55, 1.15, seg, K.MARBLE, top=K.MARBLE, bottom=K.MARBLE)
    for k in range(3 if lod == 0 else 2):
        ch = MB()
        for x in (-0.45, 0.4):
            for y in (-0.45, 0.4):
                ch.box(x, y, 0.0, x + 0.07, y + 0.07, 1.5, K.IRON, "-x+x-y+y")
        ch.box(-0.5, -0.5, 1.5, 0.5, 0.5, 1.65, K.WOOD, "-x+x-y+y+z-z", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
        H.slanted_bar(ch, -0.45, 0.45, 0.45, 1.6, 0.6, 3.1, 0.12, K.IRON)
        if lod == 0:
            ch.box(-0.45, 0.5, 2.5, 0.45, 0.62, 3.0, K.WOOD, "-y+y+z")
        a = 2 * math.pi * k / 3 + 0.3
        rot = H.rotate_mb(ch, math.degrees(a) + 90)
        b.add(rot, (1.95 * math.cos(a), 1.95 * math.sin(a), 0.0))
    H.cyl_z(b, 0, 0, 2.55, 7.0, 0.07, 6, K.IRON)
    n = 8
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (3.2 * math.cos(a0), 3.2 * math.sin(a0), 6.1)
        p1 = (3.2 * math.cos(a1), 3.2 * math.sin(a1), 6.1)
        fam = K.T("awning_coral") if i % 2 == 0 else K.T("marble")
        mid = (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2))
        b.face([(0, 0, 7.3), p0, p1], fam, ("st", [(0.5, 1), (0, 0), (1, 0)]), (mid[0], mid[1], 1.5))
        b.face([(0, 0, 7.2), p1, p0], fam, ("st", [(0.5, 1), (1, 0), (0, 0)]), (0, 0, -1))
        if lod == 0:
            b.face([p0, p1, (p1[0], p1[1], 5.75), (p0[0], p0[1], 5.75)], fam, None, (mid[0], mid[1], 0))
    H.cyl_z(b, 0, 0, 7.3, 7.7, 0.14, 6, K.GOLD, r1=0.02)
    return b


def k_bike_rack(lod):
    b = MB()
    b.box(-3.2, -0.15, 0.0, 3.2, 0.15, 0.15, K.IRON, "-x+x-y+y+z")
    sides = 6 if lod == 0 else 4
    for k in range(4):
        x0 = -2.4 + k * 1.6
        path = [(x0 + 0.55 * math.cos(math.pi * t / 8), 0.0, 0.15 + 2.0 * math.sin(math.pi * t / 8)) for t in range(9)]
        H.tube(b, path, 0.07, sides, K.IRON if k % 2 else K.FRAME_MINT, closed=False)
    return b


def k_tree_grate(lod):
    b = MB()
    s = 2.5
    b.rect_z(0.04, -s + 0.3, s - 0.3, -s + 0.3, s - 0.3, 1, K.RUBBER)
    for x0, x1, y0, y1 in ((-s, s, -s, -s + 0.3), (-s, s, s - 0.3, s), (-s, -s + 0.3, -s + 0.3, s - 0.3), (s - 0.3, s, -s + 0.3, s - 0.3)):
        b.box(x0, y0, 0.0, x1, y1, 0.08, K.IRON, "-x+x-y+y+z")
    if lod == 0:
        for k in range(1, 6):
            y = -s + 0.3 + k * (2 * s - 0.6) / 6
            b.box(-s + 0.3, y - 0.05, 0.0, -0.6, y + 0.05, 0.07, K.IRON, "+z")
            b.box(0.6, y - 0.05, 0.0, s - 0.3, y + 0.05, 0.07, K.IRON, "+z")
        H.cyl_z(b, 0, 0, 0.0, 0.08, 0.6, 8, K.GOLD, top=K.GOLD)
    return b


def k_fountain_court(lod):
    b = MB()
    seg = 32 if lod == 0 else 16
    H.annulus_z(b, 0, 0, 0.05, 10.3, 14.0, seg, K.TERRAZZO)
    H.cyl_z(b, 0, 0, 0.0, 0.05, 14.0, seg, K.STONE, st=False)
    if lod == 0:
        for k in range(16):
            a = 2 * math.pi * k / 16
            H.cyl_z(b, 12.2 * math.cos(a), 12.2 * math.sin(a), 0.05, 0.07, 0.45, 6, K.GOLD, top=K.GOLD, st=False)
    H.cyl_z(b, 0, 0, 0.0, 1.8, 10.0, seg, K.STONE)
    H.cyl_z(b, 0, 0, 1.0, 1.8, 9.3, seg, K.STONE, inward=True)
    H.annulus_z(b, 0, 0, 1.8, 9.2, 10.4, seg, K.MARBLE)
    H.cyl_z(b, 0, 0, 1.6, 1.8, 10.4, seg, K.MARBLE, st=False)
    H.annulus_z(b, 0, 0, 1.6, 10.0, 10.4, seg, K.MARBLE, up=False)
    b.face([(9.3 * math.cos(2 * math.pi * i / seg), 9.3 * math.sin(2 * math.pi * i / seg), 1.25) for i in range(seg)],
           K.P("paint_sky"), None, (0, 0, 1))
    s2 = seg // 2
    H.cyl_z(b, 0, 0, 1.25, 4.0, 1.7, s2, K.STONE, r1=1.15)
    H.cyl_z(b, 0, 0, 4.0, 4.8, 1.2, s2, K.MARBLE, r1=4.2, bottom=K.MARBLE)
    b.face([(4.0 * math.cos(2 * math.pi * i / s2), 4.0 * math.sin(2 * math.pi * i / s2), 4.7) for i in range(s2)],
           K.P("paint_sky"), None, (0, 0, 1))
    H.annulus_z(b, 0, 0, 4.8, 4.0, 4.2, s2, K.GOLD)
    H.cyl_z(b, 0, 0, 4.7, 7.0, 0.75, s2, K.STONE, r1=0.55)
    H.cyl_z(b, 0, 0, 7.0, 7.5, 0.55, s2, K.MARBLE, r1=2.2, bottom=K.MARBLE)
    b.face([(2.1 * math.cos(2 * math.pi * i / s2), 2.1 * math.sin(2 * math.pi * i / s2), 7.4) for i in range(s2)],
           K.P("paint_sky"), None, (0, 0, 1))
    # finial: gold acorn-cupcake (original Crumbton emblem)
    H.cyl_z(b, 0, 0, 7.5, 8.4, 0.5, s2, K.GOLD, r1=0.75)
    H.sphere(b, 0, 0, 9.1, 0.95, 0.95, 0.9, 12 if lod == 0 else 8, 8 if lod == 0 else 5, K.GOLD)
    H.cyl_z(b, 0, 0, 9.9, 10.6, 0.25, 6, K.GOLD, r1=0.05)
    return b


KIT_BUILDERS = {"dt_trolley_shelter": k_trolley_shelter, "dt_newsstand": k_newsstand, "dt_cafe_set": k_cafe_set,
                "dt_bike_rack": k_bike_rack, "dt_tree_grate": k_tree_grate, "dt_fountain_court": k_fountain_court}

# --------------------------------------------------------------- deco infill buildings (new: fill the narrow downtown lots)
INFILL = {  # name: (width, depth, floors, wall, accent trim, awning)
    "dt_infill_a": (24.0, 20.0, 3, K.CORAL, "frame_mint", "awning_mint"),
    "dt_infill_b": (28.0, 22.0, 4, K.MINT, "gold", "awning_coral"),
    "dt_infill_c": (32.0, 20.0, 2, K.PINK, "frame_mint", "awning_mint"),
    "dt_infill_d": (20.0, 18.0, 3, K.CORAL, "frame_bronze", "awning_coral"),
    "dt_infill_e": (30.0, 26.0, 5, K.MINT, "frame_bronze", "awning_coral"),
    "dt_infill_f": (36.0, 24.0, 3, K.PINK, "gold", "awning_mint"),
}


def k_infill(name, lod):
    """Small art-deco block (v2): weathered stucco body (shared crumbton stucco maps: grime + rain streaks), glass
    shopfronts on the front AND both sides, back door, framed windows on all four sides, coloured deco bands
    (teal / coral / gold), plaster belt + cornice, stepped fin crown, corner downspouts. Front = Blender -Y."""
    w, d, floors, wall, acc, awn = INFILL[name]
    b = MB()
    g0, fh = 12.0, 10.0
    top = g0 + (floors - 1) * fh
    ACC, AWN = K.T(acc), K.T(awn)
    BAND = {"frame_mint": K.P("paint_coral"), "gold": K.P("paint_mint"), "frame_bronze": K.P("paint_mint")}[acc]
    b.box(-w / 2, -d / 2, 0.0, w / 2, d / 2, top, wall, "-x+x-y+y")
    b.box(-w / 2 - 0.15, -d / 2 - 0.15, 0.0, w / 2 + 0.15, d / 2 + 0.15, 1.0, K.STONE, "-x+x-y+y")
    b.box(-w / 2 - 0.4, -d / 2 - 0.4, g0 - 0.6, w / 2 + 0.4, d / 2 + 0.4, g0, K.PLASTER, "-x+x-y+y+z-z")
    b.box(-w / 2 - 0.3, -d / 2 - 0.3, g0, w / 2 + 0.3, d / 2 + 0.3, g0 + 0.45, BAND, "-x+x-y+y+z")       # colour band
    b.box(-w / 2 - 0.3, -d / 2 - 0.3, top - 1.0, w / 2 + 0.3, d / 2 + 0.3, top - 0.55, ACC, "-x+x-y+y-z")  # gold/teal band
    b.box(-w / 2 - 0.7, -d / 2 - 0.7, top, w / 2 + 0.7, d / 2 + 0.7, top + 0.9, K.PLASTER)
    b.box(-w / 2, -d / 2, top + 0.9, w / 2, d / 2, top + 2.6, wall, "-x+x-y+y")
    b.box(-w / 2 - 0.2, -d / 2 - 0.2, top + 2.6, w / 2 + 0.2, d / 2 + 0.2, top + 3.0, K.PLASTER)
    b.box(-w / 2 + 0.3, -d / 2 + 0.3, top + 0.9, w / 2 - 0.3, d / 2 - 0.3, top + 2.6, K.PLASTER, "-x+x-y+y")  # parapet inner
    b.rect_z(top + 0.9, -w / 2 + 0.3, w / 2 - 0.3, -d / 2 + 0.3, d / 2 - 0.3, 1, K.RUBBER)
    for k, (hw, z0, z1) in enumerate(((4.0, top + 0.9, top + 4.5), (2.6, top + 4.5, top + 6.5), (1.2, top + 6.5, top + 8.0))):
        b.box(-hw, -d / 2 - 0.5 + k * 0.2, z0, hw, -d / 2 + 1.2, z1, (K.PLASTER, ACC, BAND)[k])
    if lod == 0:
        for k in range(5):     # sunburst fins on the crown
            x = -1.6 + k * 0.8
            b.box(x - 0.12, -d / 2 - 0.65, top + 1.2, x + 0.12, -d / 2 - 0.45, top + 3.6 - abs(k - 2) * 0.5, K.GOLD, "-y-x+x+z")
    # --- street level: front shopfront (glass, door, sign, awning) + side shopfronts + back door
    fy = -d / 2 - 0.02
    b.rect_y(fy, -w / 2 + 1.6, -2.0, 1.2, 8.4, -1, K.GLASS_SHOP, "fit")
    b.rect_y(fy, 2.0, w / 2 - 1.6, 1.2, 8.4, -1, K.GLASS_SHOP, "fit")
    b.box(-1.6, -d / 2 - 0.1, 1.0, 1.6, -d / 2 + 0.05, 8.2, K.WOOD, "-y-x+x+z", uv="fit")
    b.box(-w / 2 + 1.0, -d / 2 - 0.5, 9.0, w / 2 - 1.0, -d / 2 + 0.05, 11.0, K.T("sign_board"), "-y-x+x+z-z")
    H.slanted_bar(b, -w / 2 + 1.2, w / 2 - 1.2, -d / 2 - 0.1, 8.8, -d / 2 - 3.2, 7.2, 0.12, AWN)
    for x in (-w / 2 + 0.6, w / 2 - 0.6):
        b.box(x - 0.6, -d / 2 - 0.35, 1.0, x + 0.6, -d / 2 + 0.05, g0 - 0.6, ACC, "-y-x+x")
    for sx in (-1, 1):
        xf = sx * (w / 2 + 0.02)
        b.rect_x(xf, -d / 2 + 2.0, d / 2 - 6.0, 1.2, 8.0, sx, K.GLASS_SHOP, "fit")
        if sx > 0:
            b.box(w / 2 - 0.05, d / 2 - 5.2, 1.0, w / 2 + 0.1, d / 2 - 2.0, 8.0, K.WOOD, "+x+z-y+y", uv="fit")    # side door
        if lod == 0:
            b.box(xf - (0.0 if sx < 0 else 0.0), -d / 2 + 1.6, 8.4, xf + sx * 1.8, d / 2 - 5.6, 8.7, AWN, "-x+x-y+y+z-z")  # side canopy
    b.box(-1.6, d / 2 - 0.05, 1.0, 1.6, d / 2 + 0.1, 8.0, K.WOOD, "+y-x+x+z", uv="fit")                       # back door
    b.rect_y(d / 2 + 0.02, -w / 2 + 1.6, -2.4, 3.0, 8.0, 1, K.GLASS_WIN, "fit")
    b.rect_y(d / 2 + 0.02, 2.4, w / 2 - 1.6, 3.0, 8.0, 1, K.GLASS_WIN, "fit")
    # --- upper floors: framed windows on all four sides
    bays = max(2, int(w // 6))
    sb = max(1, int(d // 7))
    for f in range(1, floors):
        z0 = g0 + (f - 1) * fh + 2.2
        z1 = z0 + 5.6
        for k in range(bays):
            x0 = -w / 2 + (k + 0.5) * w / bays - 1.6
            x1 = x0 + 3.2
            b.rect_y(fy - 0.01, x0, x1, z0, z1, -1, K.GLASS_WIN, "fit")
            b.rect_y(d / 2 + 0.03, x0, x1, z0, z1, 1, K.GLASS_WIN, "fit")
            if lod == 0:
                b.box(x0 - 0.3, -d / 2 - 0.25, z0 - 0.45, x1 + 0.3, -d / 2 + 0.02, z0, K.STONE, "-y+z-x+x")
                b.box(x0 - 0.25, -d / 2 - 0.18, z1, x1 + 0.25, -d / 2 + 0.02, z1 + 0.35, ACC, "-y+z-z-x+x")
                b.box(x0 - 0.3, d / 2 - 0.02, z0 - 0.45, x1 + 0.3, d / 2 + 0.25, z0, K.STONE, "+y+z-x+x")
        for k in range(sb):
            y0 = -d / 2 + (k + 0.5) * d / sb - 1.4
            for sx in (-1, 1):
                b.rect_x(sx * (w / 2 + 0.02), y0, y0 + 2.8, z0, z1, sx, K.GLASS_WIN, "fit")
                if lod == 0:
                    b.box(sx * (w / 2) - 0.02 + (0.0 if sx > 0 else -0.25), y0 - 0.3, z0 - 0.45,
                          sx * (w / 2) + (0.25 if sx > 0 else 0.02), y0 + 3.1, z0, K.STONE, "+z-y+y" + ("+x" if sx > 0 else "-x"))
    if lod == 0:
        for k in range(1, bays):
            x = -w / 2 + k * w / bays
            b.box(x - 0.25, -d / 2 - 0.3, g0, x + 0.25, -d / 2 + 0.02, top + 0.9, K.PLASTER, "-y-x+x")
        for sx in (-1, 1):          # downspouts on the back corners
            H.cyl_z(b, sx * (w / 2 - 0.5), d / 2 + 0.35, 0.3, top + 0.6, 0.18, 6, K.IRON)
    return b


# --------------------------------------------------------------- roof + wall dressing (new kit pieces, instanced)
def k_roof_tank(lod):
    b = MB()
    K.p_water_tank(b, lod)
    return b


def k_roof_ac(lod):
    b = MB()
    b.box(-1.6, -1.2, 0.0, 1.6, 1.2, 0.25, K.IRON, "-x+x-y+y+z")
    b.box(-1.5, -1.1, 0.25, 1.5, 1.1, 2.3, K.P("paint_cream"), "-x+x-y+y+z")
    H.cyl_z(b, 0.0, 0.0, 2.3, 2.45, 0.9, 12 if lod == 0 else 6, K.IRON, top=K.T("rubber_dark"))
    if lod == 0:
        for k in range(5):
            z = 0.6 + k * 0.32
            b.box(-1.52, -1.12, z, 1.52, -1.08, z + 0.12, K.IRON, "-y+z")
        H.cyl_z(b, 1.0, 1.1, 0.25, 0.5, 0.15, 6, K.IRON, top=K.IRON)
    return b


def k_roof_antenna(lod):
    b = MB()
    b.box(-0.8, -0.8, 0.0, 0.8, 0.8, 0.3, K.STONE, "-x+x-y+y+z")
    H.cyl_z(b, 0, 0, 0.3, 9.0, 0.12, 6, K.IRON, r1=0.06)
    for z, l in ((4.0, 2.2), (6.0, 1.6), (7.6, 1.0)):
        b.box(-l / 2, -0.05, z, l / 2, 0.05, z + 0.1, K.IRON, "-y+y+z-z")
    H.sphere(b, 0, 0, 9.1, 0.18, 0.18, 0.18, 6, 4, K.P("paint_cherry"))
    if lod == 0:   # small satellite dish
        H.cyl_z(b, 0.0, 0.0, 2.2, 2.25, 0.9, 10, K.P("paint_cream"), r1=1.1, top=K.P("paint_cream"))
    return b


def k_roof_garden(lod):
    b = MB()
    b.box(-4.0, -2.0, 0.0, 4.0, 2.0, 1.4, K.WOOD, "-x+x-y+y", uv=("st", [(0, 0), (1, 0), (1, 1), (0, 1)]))
    b.box(-4.15, -2.15, 1.4, 4.15, 2.15, 1.6, K.STONE, "-x+x-y+y+z")
    b.rect_z(1.45, -3.8, 3.8, -1.8, 1.8, 1, K.RUBBER)
    seg, rings = (8, 5) if lod == 0 else (5, 3)
    for k, (x, r) in enumerate(((-2.6, 1.3), (-0.6, 1.6), (1.6, 1.4), (3.0, 1.0))):
        H.sphere(b, x, 0.1 * (k % 2), 1.4 + r * 0.7, r, r * 0.9, r * 0.85, seg, rings, K.FRAME_MINT, z_min=1.4)
    if lod == 0:
        for k in range(6):
            H.octa(b, -3.2 + k * 1.3, -1.6 + (k % 2) * 3.2, 1.75, 0.25, 0.25, 0.2, K.T("awning_coral") if k % 2 else K.GOLD)
        b.add(H.p_bench(lod, length=4.0), (0.0, -3.6, 0.0))
    return b


def k_wall_mural(lod):
    """Painted art-deco mural panel for blank side walls (Paint atlas mural, 16 x 10), deco frame. Faces -Y."""
    b = MB()
    W, Hh = 16.0, 10.0
    b.box(-W / 2, -0.25, 1.5, W / 2, 0.0, 1.5 + Hh, K.P("mural"), "-y", uv="fit")
    b.box(-W / 2 - 0.4, -0.4, 1.2, W / 2 + 0.4, 0.0, 1.5, K.GOLD, "-y+z-x+x")
    b.box(-W / 2 - 0.4, -0.4, 1.5 + Hh, W / 2 + 0.4, 0.0, 1.8 + Hh, K.GOLD, "-y+z-z-x+x")
    for x in (-W / 2 - 0.4, W / 2):
        b.box(x, -0.4, 1.5, x + 0.4, 0.0, 1.5 + Hh, K.T("frame_mint"), "-y-x+x")
    if lod == 0:   # potted shrubs at the foot
        for x in (-W / 2 + 1.5, W / 2 - 1.5):
            H.cyl_z(b, x, -1.2, 0.0, 1.4, 0.9, 8, K.STONE, r1=1.1)
            H.sphere(b, x, -1.2, 2.2, 1.0, 1.0, 1.0, 8, 5, K.FRAME_MINT, z_min=1.3)
    return b


for _n, _f in (("dt_roof_tank", k_roof_tank), ("dt_roof_ac", k_roof_ac), ("dt_roof_antenna", k_roof_antenna),
               ("dt_roof_garden", k_roof_garden), ("dt_wall_mural", k_wall_mural)):
    KIT_PIECES.append(_n)
    KIT_BUILDERS[_n] = _f
    ASSET_SRC[_n] = "crumbton_island/kit/%s.fbx" % _n
FURN_COLLISION.update({"dt_roof_tank": "Hull", "dt_roof_ac": "Box", "dt_roof_antenna": "none", "dt_roof_garden": "Box",
                       "dt_wall_mural": "none (flush to wall)"})
# street furniture scale fixes (critter 5 tall, doors 7): bins ~3, lamps ~13, benches seat 1.7 (already)
FURN_SCALE = {"prop_street_bin": 0.6, "prop_plaza_lamp": 1.22}


def dress_buildings(roofs):
    """Roof dressing on every downtown building + murals on side walls that face open space.
    roofs: {asset: roof deck height above the pivot} (island_city measured by ray cast, infill known)."""
    rng = random.Random(77)
    blds = DT.get("buildings", [])
    others = [(b["x"], b["z"], b["yaw"], b["w"], b["d"]) for b in blds] + \
             [(l["x"], l["z"], l["yaw"], l["w"], l["d"]) for l in DT.get("lots", [])]
    furn = DT["furniture"]
    for b in blds:
        rh = roofs.get(b["asset"])
        if rh is None or b["asset"] in DT_TOWERS:
            continue
        w, d = b["w"], b["d"]
        y = Y_TOP + rh
        c = (b["x"], b["z"])
        spots = [(-w / 2 + 6, d / 2 - 6), (w / 2 - 6, d / 2 - 6), (0, d / 2 - 5), (-w / 2 + 6, -d / 2 + 9), (w / 2 - 7, 0)]
        kinds = ["dt_roof_tank", "dt_roof_ac", "dt_roof_ac", "dt_roof_garden", "dt_roof_antenna"]
        if w < 26:
            spots, kinds = spots[:3], ["dt_roof_ac", "dt_roof_garden", "dt_roof_antenna"]
        rng.shuffle(kinds)
        for (lx, lz), k in zip(spots, kinds):
            x, z = local_to_world(c, b["yaw"], lx, lz)
            furn.append(dict(asset=k, x=round(x, 2), z=round(z, 2), yaw=round(b["yaw"] + rng.choice((0, 90, 180)), 1),
                             tag="roof:" + b["asset"], y=round(y, 2)))
        if b["asset"].startswith("dt_infill"):
            continue                                   # infill has shopfronts / windows on every side
        for sx in (-1, 1):                             # island_city side walls facing open space get a mural
            px, pz = local_to_world(c, b["yaw"], sx * (w / 2 + 9), 0)
            if any(in_rect(px, pz, o, 1.0) for o in others if (o[0], o[1]) != c):
                continue
            mx, mz = local_to_world(c, b["yaw"], sx * (w / 2 + 0.05), 0)
            ox, oz = local_to_world((0, 0), b["yaw"], sx, 0)
            furn.append(dict(asset="dt_wall_mural", x=round(mx, 2), z=round(mz, 2), yaw=round(yaw_facing(ox, oz), 1),
                             tag="mural:" + b["asset"], y=Y_TOP))


for _n, _v in INFILL.items():
    DT_ASSETS[_n] = (_v[0], _v[1], 12.0 + (_v[2] - 1) * 10.0 + 8.0)
    KIT_PIECES.append(_n)
    ASSET_SRC[_n] = "crumbton_island/kit/%s.fbx" % _n
    KIT_BUILDERS[_n] = (lambda nm: (lambda lod: k_infill(nm, lod)))(_n)



# =============================================================== layout JSON
def yaw_cf(x, y, z, yaw):
    a = math.radians(yaw)
    c, s = math.cos(a), math.sin(a)
    # CFrame.Angles(0, a, 0): R = [[c,0,s],[0,1,0],[-s,0,c]]
    return [round(v, 4) for v in (x, y, z, c, 0, s, 0, 1, 0, -s, 0, c)]


def look_cf(x, y, z, d):
    """CFrame.lookAt(pos, pos + dir): LookVector = dir (local -Z)."""
    l = math.hypot(d[0], d[1]) or 1.0
    dx, dz = d[0] / l, d[1] / l
    yaw = math.degrees(math.atan2(-dx, -dz))
    return yaw_cf(x, y, z, yaw), round(yaw, 2)


def anchor(id_, x, z, yaw=0.0, y=Y_TOP, **kw):
    e = dict(id=id_, position=[round(x, 2), y, round(z, 2)], yaw_deg=round(yaw, 2), cframe=yaw_cf(x, y, z, yaw))
    e.update(kw)
    return e


def layout_json(centrelines, crossings, edge, rows, extras):
    L = dict(
        note="World anchors, Roblox axes (X east, Y up, Z south), studs. cframe = CFrame.new(unpack(cframe)). "
             "yaw_deg = CFrame.Angles(0, math.rad(yaw), 0). Ground: road Y 0, sidewalks/lots/lawns Y 0.5 "
             "(building anchors sit at Y 0.5). Generated by assets/blender/build_crumbton_island.py.",
        concept="docs/art/crumbton_map_concept.png (px -> X = 400 + (px - 512) * 1.1, Z = (py - 512) * 1.1)",
        recommended_island_config=dict(waterLevel=WATER, note="Island.outlines <- _Shoreline.json walkable_edge; "
                                       "terrain water/sea floor only outside the waterline (beaches/cliffs are meshes)."),
        ground_heights=dict(road=Y_ROAD, sidewalk=Y_TOP, curb=0.5, lawn=Y_TOP, boardwalk=0.9, sea_floor=SEA_FLOOR),
    )
    L["buildings"] = []
    for b in BUILDINGS:
        L["buildings"].append(anchor(b["id"], b["pos"][0], b["pos"][1], b["yaw"], asset=b["asset"], status=b["status"],
                                     fbx=b["fbx"], approx_size=list(b["size"]), note=b["note"]))
    L["proxies"] = []
    for pid, kind, x, z, w, d, h, yaw in PROXIES:
        if VARIANT["n"] >= 2 and kind not in PROXY_KEEP:
            continue
        if kind == "pier":
            L["proxies"].append(dict(id=pid, kind=kind, owner=PROXY_OWNER[kind], centreline=[[x2, z2] for x2, z2 in PIER],
                                     deck_width=10, deck_y=1.0, status="proxy"))
            continue
        y = -0.5 if kind == "boat" else (WATER if kind == "lighthouse" else Y_TOP)
        if kind == "boat":
            y = WATER
        L["proxies"].append(anchor(pid, x, z, yaw, y=y, kind=kind, owner=PROXY_OWNER[kind], size=[w, h, d], status="proxy"))
    L["districts"] = [dict(id=i, name=n, centre=[c[0], Y_TOP, c[1]], radius=r) for i, n, c, r in DISTRICTS]
    L["roundabouts"] = [dict(id=r["id"], name=r["name"], centre=[r["c"][0], Y_ROAD, r["c"][1]], road_radius=r["R"],
                             island_radius=r["r"], centrepiece=r["centre"]) for r in ROUNDABOUTS]
    L["roads"] = []
    for rd in ROADS:
        P = centrelines[rd["id"]]
        L["roads"].append(dict(id=rd["id"], name=rd["name"], kind=rd["kind"], width=rd["w"],
                               sidewalk=SW if rd["kind"] in ("road", "boulevard") else 0, closed=rd.get("closed", False),
                               centreline=[[round(p[0], 1), round(p[1], 1)] for p in P[::3]]))
    L["crosswalks"] = crossings
    L["heist_zones"] = [dict(id=z["id"], building=z["building"], tier=z["tier"], size=list(z["size"]),
                             **{k: v for k, v in anchor(z["id"], z["centre"][0], z["centre"][1], z["yaw"],
                                                        y=Y_TOP + z["size"][1] / 2).items() if k != "id"})
                        for z in HEIST_ZONES]
    L["cart_spots"] = [anchor(i, x, z, yaw, tag="CartSpot", note="cart corner") for i, x, z, yaw in CART_SPOTS]
    L["hide_spots"] = [anchor(i, x, z, 0, tag="HideSpot", dressing=k) for i, k, x, z in HIDE_SPOTS]
    L["patrol_beacons"] = [anchor(i, x, z, 0, tag="PatrolBeacon") for i, x, z in PATROL_BEACONS]
    L["respawn_points"] = [anchor(i, x, z, 0, tag="RespawnPoint") for i, x, z in RESPAWNS]
    L["trolley_stops"] = [anchor(i, x, z, 0, tag="TrolleyStop") for i, x, z in TROLLEY_STOPS]
    sp = []
    for k, (lx, lz) in enumerate(SPAWNS):
        x, z = local_to_world(PLAZA_C, PLAZA_YAW, lx + 10, lz + 10)
        sp.append(anchor("spawn_%d" % (k + 1), x, z, PLAZA_YAW + 90, tag="SpawnLocation"))
    L["spawn"] = dict(plaza_safe_zone=anchor("PlazaSafeZone", PLAZA_C[0], PLAZA_C[1], PLAZA_YAW, size=[64, 20, 106],
                                             tag="PlazaSafeZone"), spawn_locations=sp)
    L["pen"] = dict(lost_found_pen=anchor("LostFoundPen", 332, 300, 0, size=[60, 12, 48], tag="LostFoundPen"),
                    exits=[anchor(i, x, z, 0, tag="PenExit") for i, x, z in PEN_EXITS])
    L["ranger_hq"] = anchor("RangerHQ", 300, -293, 180, tag="RangerHQ", note="desk/front of the Ranger Station, faces Ranger Road")
    L["ride_garages"] = [anchor("garage_west", 232, -262, 0, tag="RideGarage"), anchor("garage_east", 694, -118, 0, tag="RideGarage")]
    L["crate_dock"] = anchor("CrateDock", 470, 318, 10, tag="CrateDock")
    L["tunnels"] = []
    for t in TUNNELS:
        cf, yaw = look_cf(t["pos"][0], Y_TOP, t["pos"][1], t["dir"])
        lx, lz = t["pos"][0] + t["dir"][0] * 16, t["pos"][1] + t["dir"][1] * 16
        L["tunnels"].append(dict(id=t["id"], title=t["title"], tag="BurrowTunnel", mouth_cframe=cf, yaw_deg=yaw,
                                 mouth_size=[t["w"], 10, 6], walk_in_dir=[t["dir"][0], 0, t["dir"][1]],
                                 lobby=dict(tag="TunnelLobby", floor_top=[round(lx, 1), -40, round(lz, 1)], size=[28, 14, 28])))
    def fbx_of(a):
        src = ASSET_SRC.get(a, "")
        return ("../" + src.split("#")[0]) if src else ""
    L["pier"] = dict(note="island_city pier pieces, pivot at the waterline (deck = Y %.0f, reached from the S-cove beach)"
                          % (WATER + 4), pieces=[anchor("pier_%02d" % k, pc["x"], pc["z"], pc["yaw"], y=WATER, asset=pc["asset"],
                                                         fbx=fbx_of(pc["asset"])) for k, pc in enumerate(pier_layout())])
    L["lighthouse"] = anchor("lighthouse", 690, 318, 0, y=WATER, asset="isl_lighthouse", fbx=fbx_of("isl_lighthouse"))
    L["boats"] = [anchor(pid, x, z, yaw, y=WATER, asset=BOAT_ASSET[pid], fbx=fbx_of(BOAT_ASSET[pid]))
                  for pid, kind, x, z, w, d, h, yaw in PROXIES if kind == "boat"]
    if DT:
        L["downtown"] = dict(
            note="Grey-zone fill. Buildings: island_city kit + new deco infill (kit/). Pivot = footprint centre at ground, "
                 "front (local +Z) faces its street. Furniture: pivot bottom centre; collision column = MeshPart "
                 "CollisionFidelity (Box/Hull) with CanCollide true, or none.",
            buildings=[anchor("dt_bld_%02d" % k, b["x"], b["z"], b["yaw"], asset=b["asset"], fbx=fbx_of(b["asset"]),
                              lod1=fbx_of(b["asset"]).replace(".fbx", "_LOD1.fbx"), footprint=[b["w"], b["d"]],
                              height=b["h"], street=b["street"]) for k, b in enumerate(DT["buildings"])],
            fountain_court=anchor("fountain_court", DT["court"]["x"], DT["court"]["z"], 0, asset="dt_fountain_court",
                                  radius=DT["court"]["r"]) if DT.get("court") else None,
            clock_plaza=anchor("clock_plaza", 492, -128, 0, radius=38, asset="isl_clock_tower"),
            pocket_parks=[dict(id="pocket_park_%d" % (k + 1), centre=[round(p["x"], 1), Y_TOP, round(p["z"], 1)],
                               radius=round(p["r"], 1)) for k, p in enumerate(DT["parks"])],
            street_furniture=[anchor("sf_%04d" % k, f["x"], f["z"], f["yaw"], y=f.get("y", Y_TOP), asset=f["asset"],
                                     fbx=fbx_of(f["asset"]), scale=f.get("scale", 1.0), group=f["tag"],
                                     collision=FURN_COLLISION.get(f["asset"], "none (foliage: CanCollide false)"))
                              for k, f in enumerate(DT["furniture"])])
        L["heist_lots"] = []
        for lt in DT["lots"]:
            short = lt["id"].split("_")[-1]
            ent, ext = lt["entrance"], lt["exit"]
            L["heist_lots"].append(dict(
                id=lt["id"], name=lt["name"], status="lot reserved; building by another Blender agent (preview = tinted proxy)",
                cframe=yaw_cf(lt["x"], Y_TOP, lt["z"], lt["yaw"]), yaw_deg=round(lt["yaw"], 2),
                size=[round(lt["w"], 1), lt["h"], round(lt["d"], 1)], front_street=lt["front_street"],
                exit_street=lt["exit_street"], note=lt["note"],
                entrance=anchor("%s_entrance" % short, ent[0], ent[1], yaw_facing(ent[0] - lt["x"], ent[1] - lt["z"])),
                exit=anchor("%s_exit" % short, ext[0], ext[1], yaw_facing(ext[0] - lt["x"], ext[1] - lt["z"])),
                patrol_loop=[anchor("beacon_%s_%d" % (short, k + 1), q[0], q[1], 0, tag="PatrolBeacon")
                             for k, q in enumerate(lt["patrol"])],
                cart_spot=anchor("spot_%s" % short, lt["cart"][0], lt["cart"][1], lt["yaw"], tag="CartSpot"),
                heist_zone=dict(id="zone_%s" % short, size=[round(lt["w"] + 6, 1), 24, round(lt["d"] + 6, 1)],
                                cframe=yaw_cf(lt["x"], Y_TOP + 12, lt["z"], lt["yaw"]))))
        L["cart_spots"] += [h["cart_spot"] for h in L["heist_lots"]]
        L["patrol_beacons"] += [b for h in L["heist_lots"] for b in h["patrol_loop"]]
    L["lookout"] = anchor("seaview_lookout", 800, -52, -5, y=1.2, note="was the map's NE 'Pen'; small railed deck")
    L.update(extras)
    L["studio_checklist"] = [l.strip() for l in __doc__.split("Studio 3D Importer checklist (also in _Layout.json):")[1]
                             .strip().split("\n") if l.strip()]
    return L


# =============================================================== the build (pure-Python part)
def build_geometry():
    """Everything that does not need bpy: coast, skirt, markings, boardwalk, ridge, rocks."""
    edge, types = coast_samples()
    rows, wt, Ns = skirt(edge, types)
    groups = MB()
    build_skirt(groups, rows, wt)
    U, V, Lr, hfun = ridge_fn(edge)
    ridge_cells = heightfield(groups, RIDGE_A, U, V, int(Lr / 6) + 1, 26, 6.0, hfun, edge,
                              "auto" if VARIANT["green_ridge"] else ROCK)
    outcrops = []
    for c, R, Hm, seed in (((842.0, -404.0), 30.0, 16.0, 91), ((852.0, 10.0), 26.0, 13.0, 92), ((20.0, -300.0), 26.0, 10.0, 93)):
        oc = heightfield(groups, (c[0] - R, c[1] - R), (1, 0), (0, 1), int(2 * R / 4), int(2 * R / 4), 4.0,
                         mound_fn(c, R, Hm, seed), edge, "auto" if VARIANT["green_ridge"] else ROCK)
        outcrops.append(dict(centre=c, radius=R, height=Hm, cells=oc))
    offshore = []
    for k, (p, rx, h) in enumerate(OFFSHORE):
        x, z = C(*p)
        rock_blob(groups, x, z, WATER - 6, rx, rx * 0.8, h + 6, 300 + k)
        offshore.append(dict(centre=[x, z], radius=rx, top_y=WATER + h))
    bw = boardwalk(groups, edge, types)
    lookout_deck(groups)
    centrelines = {rd["id"]: spline(rd["pts"], 3.0, rd.get("closed", False)) for rd in ROADS}
    crossings = markings(groups, centrelines)
    DT.clear()
    DT_PARKS[:] = []
    if VARIANT["n"] >= 2:
        plan_downtown(centrelines, edge, crossings)
    return dict(edge=edge, types=types, rows=rows, wt=wt, mb=groups, ridge_cells=ridge_cells, outcrops=outcrops,
                offshore=offshore, boardwalk=bw, centrelines=centrelines, crossings=crossings)


def classify_point(x, z, geo, shapes_cache):
    """Collision raster class -> top Y (None = not plateau)."""
    if not inside(geo["edge"], x, z):
        return None
    for rb in ROUNDABOUTS:
        d = math.hypot(x - rb["c"][0], z - rb["c"][1])
        if d < rb["r"]:
            return Y_TOP
        if d < rb["R"]:
            return Y_ROAD
    for rd in ROADS:
        if rd["kind"] not in ("road", "boulevard"):
            continue
        P = shapes_cache[rd["id"]]
        hw = rd["w"] / 2.0
        bb = shapes_cache.setdefault("_bb_" + rd["id"], (min(p[0] for p in P) - hw, max(p[0] for p in P) + hw,
                                                         min(p[1] for p in P) - hw, max(p[1] for p in P) + hw))
        if not (bb[0] <= x <= bb[1] and bb[2] <= z <= bb[3]):
            continue
        for i in range(0, len(P) - 1):
            a, b = P[i], P[i + 1]
            if min(a[0], b[0]) - hw > x or max(a[0], b[0]) + hw < x or min(a[1], b[1]) - hw > z or max(a[1], b[1]) + hw < z:
                continue
            if seg_dist(x, z, a, b) < hw:
                return Y_ROAD
    return Y_TOP




# =============================================================== harbour pieces, foam line, cameras (pure Python)
COLL_TOP = 0.25          # merged plateau collision slab top (roads Y 0, sidewalks/lawns Y 0.5)
PROXY_KEEP = {"pen", "culvert", "drainpipe", "crate_dock", "garage", "lookout_scope", "cinnamon_bun"}
BOAT_ASSET = {"boat_1": "isl_fishing_boat", "boat_2": "isl_motor_launch", "boat_3": "isl_snack_ferry", "boat_4": "isl_rowboat"}


def pier_layout():
    """isl_pier_straight (24 long, local X) chained along PIER, isl_pier_t_end at the lighthouse. Pivot = waterline."""
    P = spline(PIER, 1.0)
    L = [0.0]
    for i in range(1, len(P)):
        L.append(L[-1] + math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]))
    T = tangents(P, False)

    def at(s):
        k = min(range(len(L)), key=lambda j: abs(L[j] - s))
        return P[k], T[k]
    n = int((L[-1] - 26.0) // 24.0)
    out = []
    for k in range(n):
        p, t = at(12.0 + 24.0 * k)
        out.append(dict(asset="isl_pier_straight", x=round(p[0], 2), z=round(p[1], 2),
                        yaw=round(math.degrees(math.atan2(-t[1], t[0])), 2), len=24.0, width=10.6))
    p, t = at(24.0 * n + 12.0)
    out.append(dict(asset="isl_pier_t_end", x=round(p[0], 2), z=round(p[1], 2),
                    yaw=round(math.degrees(math.atan2(-t[1], t[0])), 2), len=26.0, width=32.6))
    return out


def foam_lines(geo):
    rows, types = geo["rows"], geo["types"]
    name = {"C": "cliff", "B": "beach", "W": "seawall"}
    pts = []
    for i, col in enumerate(rows):
        for r in range(len(col) - 1):
            a, b = col[r], col[r + 1]
            if a[2] >= WATER > b[2]:
                t = (a[2] - WATER) / (a[2] - b[2])
                x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                dx, dz = b[0] - a[0], b[1] - a[1]
                dl = math.hypot(dx, dz) or 1.0
                pts.append((name[types[i]], round(x + dx / dl * 1.5, 2), round(z + dz / dl * 1.5, 2)))
                break
    runs = []
    for kind, x, z in pts:
        if not runs or runs[-1]["type"] != kind:
            runs.append(dict(type=kind, points=[]))
        runs[-1]["points"].append([x, z])
    for r in runs:
        r["points"] = r["points"][::2] + ([r["points"][-1]] if len(r["points"]) % 2 == 0 else [])
        r["width"] = {"beach": 6.0, "cliff": 2.5, "seawall": 3.0}[r["type"]]
    return runs


def street_cams(geo):
    """Critter-eye cameras standing on carriageways / plazas (always clear of buildings)."""
    cl = geo["centrelines"]

    def along(rid, f, ahead, side=0.0, h=5.0, th=9.0, lens=24):
        P = cl[rid]
        T = tangents(P, False)
        i = max(0, min(len(P) - 1, int(len(P) * f)))
        j = max(0, min(len(P) - 1, i + ahead))
        nx, nz = -T[i][1], T[i][0]
        x, z = P[i][0] + nx * side, P[i][1] + nz * side
        return ((x, -z, h), (P[j][0], -P[j][1], th), lens)

    def look_from_street(rid, target, back=0, h=5.0, th=8.0, lens=24):
        P = cl[rid]
        k = min(range(len(P)), key=lambda q: (P[q][0] - target[0]) ** 2 + (P[q][1] - target[1]) ** 2)
        k = max(0, min(len(P) - 1, k + back))
        return ((P[k][0], -P[k][1], h), (target[0], -target[1], th), lens)
    cams = [along("boulevard", 0.30, 22, side=-4.0, th=12.0),
            ((492.0, -(-128.0 + 36), 5.5), (492.0, 128.0, 20.0), 24),
            look_from_street("clock_st", (COURT[0], COURT[1]), back=-6, th=4.0)]
    lots = DT.get("lots") or []
    if lots:
        lt = lots[1] if len(lots) > 1 else lots[0]
        cams.append(look_from_street(lt["front_street"], (lt["x"], lt["z"]), back=10, th=9.0))
    else:
        cams.append(along("loop_north", 0.5, 20))
    return cams


# =============================================================== Blender part
def bl_prism(name, poly_rb, z0, z1, coll):
    pts = [(p[0], -p[1]) for p in poly_rb]
    if area(pts) < 0:
        pts = pts[::-1]
    n = len(pts)
    v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    f = [list(range(n))[::-1], list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def bl_strip(name, P, hw, closed, z0, z1, coll):
    L, R = ribbon(P, hw, closed)
    if not closed:
        return bl_prism(name, L + R[::-1], z0, z1, coll)
    # closed ring: two loops
    Lb = [(p[0], -p[1]) for p in L]
    Rb = [(p[0], -p[1]) for p in R]
    if abs(area(Lb)) < abs(area(Rb)):
        Lb, Rb = Rb, Lb                      # Lb = outer
    if area(Lb) < 0:
        Lb, Rb = Lb[::-1], Rb[::-1]
    n = len(Lb)
    v = [(x, y, z0) for x, y in Lb] + [(x, y, z0) for x, y in Rb] + [(x, y, z1) for x, y in Lb] + [(x, y, z1) for x, y in Rb]
    o0, i0, o1, i1 = 0, n, 2 * n, 3 * n
    f = []
    for i in range(n):
        j = (i + 1) % n
        f.append([o1 + i, o1 + j, i1 + j, i1 + i][::-1] if False else [o1 + i, o1 + j, i1 + j, i1 + i])
        f.append([o0 + i, i0 + i, i0 + j, o0 + j])
        f.append([o0 + i, o0 + j, o1 + j, o1 + i])
        f.append([i0 + j, i0 + i, i1 + i, i1 + j])
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def bl_shape(name, shp, coll, z0=-3.0, z1=3.0):
    if shp[0] == "strip":
        return bl_strip(name, shp[1], shp[2], shp[3], z0, z1, coll)
    return bl_prism(name, shp[1], z0, z1, coll)


def bl_bool(base, ops, op, work):
    """Evaluate base <op> ops (MANIFOLD solver) into a new object; base/ops are left untouched."""
    m = base.modifiers.new("_b", "BOOLEAN")
    m.operation = op
    try:
        m.solver = "MANIFOLD"
    except TypeError:
        m.solver = "EXACT"
    tmp = None
    if len(ops) == 1:
        m.operand_type = "OBJECT"
        m.object = ops[0]
    else:
        tmp = bpy.data.collections.new("_ops")
        work.children.link(tmp)
        for o in ops:
            tmp.objects.link(o)
        m.operand_type = "COLLECTION"
        m.collection = tmp
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(base.evaluated_get(dg))
    base.modifiers.remove(m)
    if tmp is not None:
        for o in list(tmp.objects):
            tmp.objects.unlink(o)
        work.children.unlink(tmp)
        bpy.data.collections.remove(tmp)
    o = bpy.data.objects.new(base.name + "_" + op[:3].lower(), me)
    work.objects.link(o)
    return o


def bl_union(objs, work, name):
    if not objs:
        return None
    if len(objs) == 1:
        return objs[0]
    u = bl_bool(objs[0], objs[1:], "UNION", work)
    u.name = name
    return u


def top_faces(obj, y, fam, mb, y_min=0.4):
    # Blender's own loop triangles: robust for the concave / hole-bridged n-gons booleans emit
    me = obj.data
    me.calc_loop_triangles()
    n = 0
    for lt in me.loop_triangles:
        poly = me.polygons[lt.polygon_index]
        if poly.normal.z < 0.99:
            continue
        vs = [me.vertices[i].co for i in lt.vertices]
        if min(v.z for v in vs) < y_min:
            continue
        mb.face([(v.x, v.y, y) for v in vs], fam, None, (0, 0, 1))
        n += 1
    return n


def curb_walls(obj, mb, y0, y1):
    """Kerbs on the boundary of the road top region: chipped kerb face (into the road), kerb-top band on the
    sidewalk side, concrete gutter band with drains on the road side. Trim-sheet strips, U = studs / 4."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    tops = [f for f in bm.faces if f.normal.z > 0.99 and min(v.co.z for v in f.verts) > 0.4]
    top_set = set(tops)
    count = 0
    for f in tops:
        for e in f.edges:
            nb = [g for g in e.link_faces if g in top_set]
            if len(nb) != 1:
                continue
            a, b = e.verts[0].co, e.verts[1].co
            c = f.calc_center_median()
            mx, my = (a.x + b.x) / 2, (a.y + b.y) / 2
            want = (c.x - mx, c.y - my, 0.0)
            ex, ey = b.x - a.x, b.y - a.y
            el = math.hypot(ex, ey) or 1.0
            ux, uy = ex / el, ey / el
            # road side unit normal (towards the face centre)
            nx, ny = -uy, ux
            if nx * want[0] + ny * want[1] < 0:
                nx, ny = -nx, -ny
            s0 = (a.x * ux + a.y * uy) / 4.0
            s1 = s0 + el / 4.0
            st = ("st", [(s0, 0), (s1, 0), (s1, 1), (s0, 1)])
            mb.face([(a.x, a.y, y0), (b.x, b.y, y0), (b.x, b.y, y1), (a.x, a.y, y1)], TR("kerb_face"), st, want)
            kt = 0.7
            mb.face([(a.x, a.y, y1 + 0.03), (b.x, b.y, y1 + 0.03), (b.x - nx * kt, b.y - ny * kt, y1 + 0.03),
                     (a.x - nx * kt, a.y - ny * kt, y1 + 0.03)], TR("kerb_top"), st, (0, 0, 1))
            gw = 1.1
            mb.face([(a.x, a.y, y0 + 0.025), (b.x, b.y, y0 + 0.025), (b.x + nx * gw, b.y + ny * gw, y0 + 0.025),
                     (a.x + nx * gw, a.y + ny * gw, y0 + 0.025)], TR("gutter"), st, (0, 0, 1))
            count += 1
    bm.free()
    return count


def ground_classes(geo, work):
    """Booleans: plateau minus/intersect class unions -> top faces per class into MB."""
    shapes, _ = road_shapes()
    prom = promenade_strip(geo["edge"], geo["types"])
    if prom:
        shapes["Walk"].append(("poly", prom[0]))
    island = bl_prism("_island", geo["edge"], -1.0, Y_TOP, work)
    unions = {}
    order = ("Centre", "Road", "Walk", "Plaza", "Brick", "Dirt")
    for cls in order:
        objs = [bl_shape("_%s_%d" % (cls, i), s, work) for i, s in enumerate(shapes[cls])]
        unions[cls] = bl_union(objs, work, "_U_" + cls)
    mb = MB()
    remaining = island
    fam_of = {"Centre": GRASS, "Road": ASPH, "Walk": PAVER, "Plaza": PLAZA, "Brick": BRICK, "Dirt": DIRT}
    stats = {}
    road_obj = None
    for cls in order:
        U = unions[cls]
        if U is None:
            continue
        piece = bl_bool(remaining, [U], "INTERSECT", work)
        stats[cls] = top_faces(piece, Y_ROAD if cls == "Road" else Y_TOP, fam_of[cls], mb)
        if cls == "Road":
            road_obj = piece
        remaining = bl_bool(remaining, [U], "DIFFERENCE", work)
    stats["Grass"] = top_faces(remaining, Y_TOP, GRASS, mb)
    stats["Curb"] = curb_walls(road_obj, mb, Y_ROAD, Y_TOP) if road_obj else 0
    return mb, stats


# ---------------------------------------------------------------- textures
def gen_textures(folder, regen):
    """Stylized-realism PBR for the ground (OWNER RULE): layered noise + feature masks, cavity AO and edge wear
    baked into Color, real normal detail. Color 1024, Normal/Roughness 512 (PERF_BUDGET 6)."""
    np = K._np()
    os.makedirs(folder, exist_ok=True)
    n = 1024
    hx = K._hex
    X, Y = K._grid(n)

    def need(f):
        return regen or not os.path.exists(os.path.join(folder, TEX[f]["Color"]))

    def blur(h, sig):
        k1 = np.fft.fftfreq(h.shape[0])
        k0 = np.fft.fftfreq(h.shape[1])
        kx, ky = np.meshgrid(k0, k1)
        return np.real(np.fft.ifft2(np.fft.fft2(h) * np.exp(-2 * (np.pi * sig) ** 2 * (kx * kx + ky * ky)))).astype(np.float32)

    def cavity(h, sig=4.0, k=2.5):
        """baked AO / crevice term (1 = open, <1 = crevice) and ridge term for edge wear."""
        d = blur(h, sig) - h
        return np.clip(1 - np.clip(d * k, 0, 1) * 0.55, 0, 1), np.clip(-d * k, 0, 1)

    def put(fam, col, h, rough, nstr, ao=None):
        files = TEX[fam]
        if ao is None:
            ao, _ = cavity(h)
        col = np.clip(col * ao[..., None], 0, 1)
        K.save_png(os.path.join(folder, files["Color"]), col)
        K.save_png(os.path.join(folder, files["Normal"]), K.normal_map(h, nstr)[::2, ::2], True)
        K.save_png(os.path.join(folder, files["Roughness"]), np.clip(rough, 0.04, 1)[::2, ::2], True)

    if need(GRASS):   # lawn: blades, clover, dry patches, soil scuffs, tiny flowers
        macro = K.pnoise(n, 501, 1.9, 1)
        macro2 = K.pnoise(n, 502, 1.6, 2)
        blades = K.pnoise(n, 503, 0.25, 120, ax=1.0, ay=0.35)
        fine = K.pnoise(n, 504, 0.1, 260)
        clover = K._ss(1.2, 2.0, K.pnoise(n, 505, 1.0, 18))
        soil = K._ss(1.25, 2.1, macro2) * K._ss(-0.2, 1.0, K.pnoise(n, 506, 0.8, 40))
        flowers = (K.pnoise(n, 507, 0.0, 300) > 3.1).astype(np.float32)
        g = K._mix(hx("#4f8a35"), hx("#6fa344"), np.clip(0.5 + 0.3 * macro + 0.25 * blades, 0, 1))
        g = K._mix(g, hx("#9aa556"), K._ss(0.7, 1.8, macro) * 0.55)                 # sun-dried patches
        g = K._mix(g, hx("#3f7a33"), clover * 0.5)
        g = g * (1 + 0.1 * fine + 0.06 * blades)[..., None]
        g = K._mix(g, hx("#7a5f43"), soil * 0.75)                                  # soil scuffs
        g = K._mix(g, hx("#f4f1e4"), flowers * 0.8)
        h = 0.55 * blades + 0.35 * fine + 0.4 * clover - 0.9 * soil
        put(GRASS, g, h, 0.92 - 0.08 * soil + 0.03 * fine, 0.45)
    for fam, wet in ((SAND, False), (SAND_WET, True)):
        if not need(fam):
            continue
        m = K.pnoise(n, 401, 1.7, 1)
        f = K.pnoise(n, 402, 0.4, 80)
        warp = K.pnoise(n, 403, 1.6, 1)
        rip = np.sin((Y * 16 + 0.3 * warp + 0.05 * f) * 2 * np.pi)
        rip = np.sign(rip) * np.abs(rip) ** 0.6
        grit = (K.pnoise(n, 404, 0.2, 200) > 2.1).astype(np.float32)
        shell = (K.pnoise(n, 408, 0.4, 60) > 2.7).astype(np.float32)
        if wet:
            col = K._mix(hx("#b9a07a"), hx("#a28a66"), np.clip(0.5 + 0.25 * m, 0, 1)) * (1 + 0.04 * f)[..., None]
            sheen = K._ss(0.8, 1.8, K.pnoise(n, 409, 1.4, 2))
            col = K._mix(col, hx("#8f7c60"), sheen * 0.4)
            col = K._mix(col, hx("#e7e0d0"), shell * 0.6)
            put(fam, col, 0.25 * rip + 0.3 * f, 0.38 - 0.18 * sheen + 0.05 * f, 0.08)
        else:
            col = K._mix(hx("#ead9b0"), hx("#d6bf90"), np.clip(0.5 + 0.25 * m + 0.12 * rip, 0, 1)) * (1 + 0.06 * f)[..., None]
            col = K._mix(col, hx("#f7f0e2"), grit * 0.6)
            col = K._mix(col, hx("#efe3d0"), shell * 0.8)
            put(fam, col, 0.55 * rip + 0.45 * f + 0.4 * m + 0.6 * shell, 0.9 + 0.04 * f, 0.16)
    if need(ROCK):    # sea cliff: tilted strata, cracks, chips, salt + lichen, edge wear on ridges
        warp = K.pnoise(n, 410, 1.6, 1)
        m = K.pnoise(n, 411, 1.6, 1)
        mid = K.pnoise(n, 412, 1.0, 6)
        f = K.pnoise(n, 413, 0.5, 60)
        layers = (Y * 7 + 0.18 * warp + 0.08 * X)
        bed = np.abs(np.sin(layers * np.pi))
        strata = 1 - np.clip(bed * 4.0, 0, 1)                    # dark bedding seams
        tone = np.floor(layers) % 3
        crack = np.clip(1 - np.abs(K.pnoise(n, 415, 1.1, 4, ax=0.3, ay=1.0)) * 7, 0, 1) ** 3
        chips = K._ss(1.5, 2.6, K.pnoise(n, 417, 0.7, 30))
        lich = K._ss(1.1, 2.0, K.pnoise(n, 416, 1.3, 3)) * (1 - strata)
        salt = K._ss(1.3, 2.4, K.pnoise(n, 418, 1.0, 12)) * K._ss(0.55, 0.95, Y)
        h = 0.5 * mid + 0.45 * bed + 0.3 * f - 0.9 * strata - 1.3 * crack - 0.5 * chips
        ao, ridge = cavity(h, 5.0, 2.2)
        col = K._mix(hx("#958b7c"), hx("#6f675c"), np.clip(0.5 + 0.2 * m + 0.12 * (tone - 1) + 0.1 * mid, 0, 1))
        col = K._mix(col, hx("#4f4840"), strata * 0.55) * (1 + 0.08 * f)[..., None]
        col = K._mix(col, hx("#b4ab9b"), np.clip(ridge * 1.6 + chips * 0.5, 0, 1) * 0.55)  # worn edges, fresh chips
        col = K._mix(col, hx("#a7a27a"), lich * 0.5)
        col = K._mix(col, hx("#e4e1d6"), salt * 0.35)
        put(ROCK, col, h, 0.84 + 0.06 * f + 0.06 * strata - 0.1 * salt, 0.55, ao)
    if need(ASPH):    # asphalt: aggregate grain, tar seams, repair patches, oil stains, hairline cracks
        m = K.pnoise(n, 421, 1.7, 1)
        f = K.pnoise(n, 422, 0.1, 160)
        agg = K.pnoise(n, 424, 0.3, 90)
        spk = (f > 1.5).astype(np.float32)
        crack = np.clip(1 - np.abs(K.pnoise(n, 423, 1.2, 3)) * 10, 0, 1) ** 4
        px_, py_ = (X * 3 + 0.2 * K.pnoise(n, 425, 1.5, 1)) % 1.0, (Y * 2 + 0.1 * m) % 1.0
        patch = ((np.abs(px_ - 0.5) < 0.18) & (np.abs(py_ - 0.5) < 0.12) & (K.pnoise(n, 426, 1.8, 1) > 0.6)).astype(np.float32)
        oil = K._ss(1.4, 2.4, K.pnoise(n, 427, 1.3, 4))
        seam = np.clip(1 - np.abs(((X * 2 + 0.03 * m) % 1.0) - 0.5) * 220, 0, 1) * (K.pnoise(n, 428, 1.5, 2) > 0.2)
        col = K._mix(hx("#45464a"), hx("#54555a"), np.clip(0.5 + 0.25 * m + 0.2 * agg, 0, 1)) * (1 + 0.09 * f)[..., None]
        col = K._mix(col, hx("#8a8a8c"), spk * 0.45)
        col = K._mix(col, hx("#303134"), np.clip(patch * 0.8 + seam * 0.9 + oil * 0.5, 0, 1))
        col = col * (1 - 0.4 * crack)[..., None]
        h = 0.6 * f + 0.5 * agg - 1.2 * crack + 0.3 * patch
        put(ASPH, col, h, 0.88 - 0.06 * spk - 0.25 * oil - 0.1 * patch, 0.6)
    if need(PAVER):   # 2-stud concrete pavers: bevelled joints, chipped corners, per-slab tone and stains
        k = 4
        gx, gy = (X * k) % 1.0, (Y * k) % 1.0
        e = np.minimum(np.minimum(gx, 1 - gx), np.minimum(gy, 1 - gy))
        bevel = np.clip(e * 26, 0, 1)
        chip = K._ss(1.6, 2.6, K.pnoise(n, 433, 0.6, 40)) * (e < 0.08)
        cid = (np.floor(X * k) * 7 + np.floor(Y * k) * 13) % 5
        m = K.pnoise(n, 431, 1.5, 1)
        f = K.pnoise(n, 432, 0.5, 70)
        stain = K._ss(1.2, 2.4, K.pnoise(n, 434, 1.4, 3))
        base = K._mix(hx("#d7d0c4"), hx("#c3bbae"), np.clip(0.5 + 0.2 * m + 0.12 * (cid / 4.0 - 0.5), 0, 1))
        col = base * (1 + 0.06 * f)[..., None]
        col = K._mix(col, hx("#a79f92"), stain * 0.35)
        col = K._mix(hx("#7d7568"), col, np.clip(bevel - chip, 0, 1))
        h = bevel - chip * 0.8 + 0.15 * f
        put(PAVER, col, h, 0.78 + 0.08 * (1 - bevel) + 0.05 * f - 0.1 * stain, 0.5)
    if need(PLAZA):   # art-deco plaza: terrazzo squares, brass inlay lines, coral/mint diamonds at the crossings
        k = 2
        gx, gy = (X * k) % 1.0, (Y * k) % 1.0
        line = np.clip(1 - np.minimum(np.minimum(gx, 1 - gx), np.minimum(gy, 1 - gy)) * 90, 0, 1)
        dx, dy = np.abs(gx - 0.5), np.abs(gy - 0.5)
        diamond = ((np.abs(gx - 0.0) % 1 + 0) * 0)  # placeholder
        cx_, cy_ = np.minimum(gx, 1 - gx), np.minimum(gy, 1 - gy)
        diamond = ((cx_ + cy_) < 0.09).astype(np.float32)
        rosette = ((dx + dy) < 0.16).astype(np.float32) - ((dx + dy) < 0.12).astype(np.float32)
        sub = np.clip(1 - np.minimum(np.abs(((X * k * 4) % 1.0) - 0.5), np.abs(((Y * k * 4) % 1.0) - 0.5)) * 0 - 0, 0, 1)
        chips = (K.pnoise(n, 441, 0.0, 300) > 1.7).astype(np.float32)
        chips2 = (K.pnoise(n, 442, 0.0, 280) > 2.2).astype(np.float32)
        m = K.pnoise(n, 443, 1.5, 1)
        f = K.pnoise(n, 444, 0.5, 70)
        joint = np.clip(1 - np.minimum(np.abs(((X * k * 2) % 1.0) - 0.5), np.abs(((Y * k * 2) % 1.0) - 0.5)) * 0, 0, 1)
        del sub, joint
        col = K._mix(hx("#e6dccb"), hx("#d8ccb7"), np.clip(0.5 + 0.2 * m, 0, 1)) * (1 + 0.04 * f)[..., None]
        col = K._mix(col, hx("#c9786a"), chips * 0.5)
        col = K._mix(col, hx("#6fa89a"), chips2 * 0.6)
        col = K._mix(col, hx("#e59a85"), np.clip(diamond + rosette, 0, 1) * 0.85)
        col = K._mix(col, hx("#b48a3c"), line)                                        # brass
        h = -0.6 * line + 0.2 * f + 0.1 * chips
        rough = 0.5 + 0.08 * f - 0.25 * line
        put(PLAZA, col, h, rough, 0.25)
    if need(DIRT):
        m = K.pnoise(n, 441, 1.6, 1)
        f = K.pnoise(n, 442, 0.3, 90)
        peb = K._ss(1.4, 2.4, K.pnoise(n, 443, 0.6, 40))
        rut = K._ss(0.6, 1.4, K.pnoise(n, 445, 1.2, 2, ax=1.0, ay=0.2))
        col = K._mix(hx("#b39a74"), hx("#9a8060"), np.clip(0.5 + 0.25 * m + 0.2 * rut, 0, 1)) * (1 + 0.07 * f)[..., None]
        col = K._mix(col, hx("#d2c6b0"), peb * 0.6)
        put(DIRT, col, 0.5 * f + peb - 0.4 * rut, 0.9 - 0.1 * peb, 0.45)
    if need(WOOD):    # boardwalk planks, 1 stud each, nail heads, weathered silver-brown
        k = 8
        gy = (Y * k) % 1.0
        gap = np.clip(np.minimum(gy, 1 - gy) * 50, 0, 1)
        pid = np.floor(Y * k)
        grain = K.pnoise(n, 451, 1.0, 2, ax=0.05, ay=1.0)
        fg = K.pnoise(n, 453, 0.6, 30, ax=0.08, ay=1.0)
        m = K.pnoise(n, 452, 1.5, 1)
        ends = np.clip(1 - np.abs(((X * 2 + pid * 0.37) % 1.0) - 0.5) * 300, 0, 1)
        nails = (((np.abs(((X * 2 + pid * 0.37) % 1.0) - 0.47) < 0.004) & (np.abs(gy - 0.25) < 0.03)) |
                 ((np.abs(((X * 2 + pid * 0.37) % 1.0) - 0.47) < 0.004) & (np.abs(gy - 0.75) < 0.03))).astype(np.float32)
        tone = 0.88 + 0.12 * ((pid * 37) % 7) / 6.0
        col = K._mix(hx("#a1825f"), hx("#7a5d42"), np.clip(0.5 + 0.25 * grain + 0.15 * m, 0, 1)) * tone[..., None]
        col = K._mix(col, hx("#a7a39a"), K._ss(0.3, 1.5, m) * 0.35)                   # sun-silvered
        col = col * (1 + 0.1 * fg)[..., None]
        col = K._mix(hx("#2e2219"), col, np.clip(gap - ends, 0, 1))
        col = K._mix(col, hx("#3b3632"), nails)
        put(WOOD, col, gap - ends + 0.35 * grain + 0.2 * fg, 0.8 + 0.08 * grain, 0.5)
    if need(TRIM):    # road / sidewalk trim sheet: 16 strips, U tiles (4 studs per repeat; gutter 16)
        col = np.zeros((n, n, 3), np.float32)
        hgt = np.zeros((n, n), np.float32)
        rough = np.full((n, n), 0.8, np.float32)
        s = n // 16
        f = K.pnoise(n, 461, 0.5, 60)
        m = K.pnoise(n, 462, 1.4, 2)
        chips = K._ss(1.4, 2.4, K.pnoise(n, 463, 0.6, 30))
        wear = K._ss(0.9, 2.0, K.pnoise(n, 464, 0.8, 20))
        for i, name in enumerate(TRIM_REGIONS):
            sl = slice(i * s, (i + 1) * s)
            v = (np.arange(s, dtype=np.float32) + 0.5)[:, None] / s * np.ones((1, n), np.float32)
            u = np.ones((s, 1), np.float32) * (np.arange(n, dtype=np.float32) + 0.5)[None, :] / n
            fs, ms, cs, ws = f[sl], m[sl], chips[sl], wear[sl]
            if name in ("kerb_face", "kerb_top", "concrete", "stone_cap", "seawall_cap", "stair_tread"):
                base = {"kerb_face": "#bdb7ab", "kerb_top": "#cbc5b9", "concrete": "#b8b2a6", "stone_cap": "#d3cab8",
                        "seawall_cap": "#c9c2b2", "stair_tread": "#c4bdb0"}[name]
                c = K._mix(hx(base), hx("#a49d91"), np.clip(0.5 + 0.25 * ms, 0, 1)) * (1 + 0.07 * fs)[..., None]
                edge = v if name == "kerb_face" else (1 - v if name == "kerb_top" else np.minimum(v, 1 - v) * 2)
                ch = cs * (edge > 0.82) if name in ("kerb_face", "kerb_top") else cs * (edge < 0.15)
                c = K._mix(c, hx("#8d877c"), np.clip(ch, 0, 1) * 0.8)
                if name == "kerb_face":
                    c = K._mix(c, hx("#6f6a62"), K._ss(0.35, 0.0, v) * 0.5)              # wet / grime foot
                c = K._mix(c, hx("#e2ddd2"), K._ss(0.9, 1.0, edge) * 0.5 * (1 - ch))     # worn arris highlight
                hh = 0.2 * fs - 0.8 * ch + 0.4 * K._ss(0.75, 1.0, edge)
                joint = (np.abs(u * 4 % 1.0 - 0.5) > 0.495) if name != "stone_cap" else (np.abs(u * 2 % 1.0 - 0.5) > 0.497)
                c = K._mix(c, hx("#6e685f"), joint.astype(np.float32) * 0.7)
                hh = hh - 0.6 * joint
                r = 0.82 + 0.06 * fs
            elif name == "gutter":   # 16 studs per repeat: slab joints every 4, one drain grate
                c = K._mix(hx("#a9a398"), hx("#938c80"), np.clip(0.5 + 0.25 * ms, 0, 1)) * (1 + 0.06 * fs)[..., None]
                c = K._mix(c, hx("#6c665e"), K._ss(0.4, 1.0, v) * 0.35)
                joint = (np.abs(u * 4 % 1.0 - 0.5) > 0.494).astype(np.float32)
                gr = ((np.abs(u - 0.5) < 0.045) & (np.abs(v - 0.5) < 0.38)).astype(np.float32)
                slots = gr * (np.sin(u * n * 0.55) > 0.2)
                c = K._mix(c, hx("#5b5d61"), gr * 0.9)
                c = K._mix(c, hx("#141414"), slots)
                c = K._mix(c, hx("#6e685f"), joint * 0.7)
                hh = 0.2 * fs - 0.6 * joint - 0.9 * slots + 0.2 * gr
                r = 0.85 - 0.3 * gr
            elif name in ("lane_white", "lane_yellow", "zebra"):
                paint = {"lane_white": "#ecebe3", "lane_yellow": "#e6b53c", "zebra": "#eeede6"}[name]
                holes = K._ss(0.2, 0.9, ws + 0.4 * fs)
                c = K._mix(hx(paint), hx("#4a4b4f"), holes * 0.85) * (1 + 0.05 * fs)[..., None]
                hh = 0.3 * (1 - holes) + 0.2 * fs
                r = 0.55 + 0.35 * holes
            elif name == "rail_white":
                c = K._mix(hx("#f2eee6"), hx("#cfc7b8"), np.clip(ws * 0.7 + 0.3 * K._ss(0.0, 0.3, v), 0, 1))
                c = K._mix(c, hx("#8a5a3a"), K._ss(1.0, 2.2, fs) * 0.35)                 # rust specks
                hh = 0.2 * fs
                r = 0.45 + 0.2 * ws
            elif name == "post_wood":
                g = K.pnoise(n, 465, 1.0, 2, ax=1.0, ay=0.05)[sl]
                c = K._mix(hx("#6e5039"), hx("#4c3626"), np.clip(0.5 + 0.3 * g, 0, 1))
                c = K._mix(c, hx("#5f6b55"), K._ss(0.0, 0.25, v) * K._ss(0.5, 1.5, ms) * 0.5)  # algae at the foot
                hh = 0.4 * g
                r = 0.85
            elif name == "rope":
                tw = np.sin((u * 64 + v * 3) * 2 * np.pi)
                c = K._mix(hx("#c2a674"), hx("#8f7650"), np.clip(0.5 + 0.4 * tw, 0, 1))
                hh = 0.5 * tw
                r = 0.9
            else:
                c = np.ones((s, n, 3), np.float32) * 0.5
                hh = np.zeros((s, n), np.float32)
                r = np.full((s, n), 0.8, np.float32)
            col[sl] = c
            hgt[sl] = hh
            rough[sl] = r
        put(TRIM, col, hgt, rough, 0.35, np.ones((n, n), np.float32))


# ---------------------------------------------------------------- objects, LOD1, export
FLAT_GROUPS = {GRASS, ASPH, PAVER, BRICK, DIRT}


def lod1_object(obj, coll):
    me = obj.data.copy()
    o = bpy.data.objects.new(obj.name + "_LOD1", me)
    coll.objects.link(o)
    g = obj.name.split("_")[-1]
    m = o.modifiers.new("dec", "DECIMATE")
    if any(obj.name.endswith("_" + fg) for fg in FLAT_GROUPS):
        m.decimate_type = "DISSOLVE"
        m.angle_limit = math.radians(1.0)
    elif obj.name.endswith("_" + TRIM):
        m.ratio = 0.6
    else:
        m.ratio = 0.5
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.remove(m)
    o.data = me2
    bm = bmesh.new()
    bm.from_mesh(me2)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me2)
    bm.free()
    del g
    return o


# ---------------------------------------------------------------- preview scene
def preview_mat(name, rgba, rough=0.7, emit=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = rgba
    bs.inputs["Roughness"].default_value = rough
    if emit:
        for key in ("Emission Color", "Emission"):
            if key in bs.inputs:
                bs.inputs[key].default_value = rgba
        if "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = emit
    return m


def mesh_obj(name, verts, faces, mat, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def pbox(name, cx, cz, w, d, y0, y1, yaw, mat, coll):
    mb = MB()
    box_mb(mb, cx, cz, w, d, y0, y1, yaw, "Collision", "-x+x-y+y+z")
    vs, fs = [], []
    for pts, _, _ in mb.faces:
        fs.append(tuple(range(len(vs), len(vs) + len(pts))))
        vs.extend(pts)
    return mesh_obj(name, vs, fs, mat, coll)


def pcyl(name, cx, cz, r, y0, y1, mat, coll, seg=16, r1=None):
    r1 = r if r1 is None else r1
    vs = [(cx + r * math.cos(2 * math.pi * i / seg), -cz + r * math.sin(2 * math.pi * i / seg), y0) for i in range(seg)]
    vs += [(cx + r1 * math.cos(2 * math.pi * i / seg), -cz + r1 * math.sin(2 * math.pi * i / seg), y1) for i in range(seg)]
    fs = [tuple(range(seg, 2 * seg))] + [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    return mesh_obj(name, vs, fs, mat, coll)


def psphere(name, cx, cz, y, r, mat, coll, sy=1.0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(cx, -cz, y))
    o = bpy.context.active_object
    o.name = name
    o.scale = (1, 1, sy)
    for c in o.users_collection:
        c.objects.unlink(o)
    coll.objects.link(o)
    o.data.materials.append(mat)
    return o


def import_fbx(path, keep_prefix=None):
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.fbx(filepath=path)
    except Exception as exc:  # noqa: BLE001
        print("[preview] import failed %s: %s" % (path, exc))
        return []
    new = [o for o in bpy.data.objects if o not in before]
    if keep_prefix:
        keep = [o for o in new if o.name.startswith(keep_prefix)]
        for o in new:
            if o not in keep:
                bpy.data.objects.remove(o, do_unlink=True)
        new = keep
    return [o for o in new if o.type == "MESH"]


def place_imported(objs, pos, yaw, recentre=False, y=Y_TOP):
    import mathutils
    if not objs:
        return
    bpy.context.view_layer.update()
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], w[i]), max(hi[i], w[i])
    size = max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
    s = 0.01 if size > 3000 else (100.0 if size < 3 else 1.0)
    off = mathutils.Vector(((lo[0] + hi[0]) / 2 * s, (lo[1] + hi[1]) / 2 * s, lo[2] * s)) if recentre else mathutils.Vector((0, 0, 0))
    M = (mathutils.Matrix.Translation((pos[0], -pos[1], y)) @ mathutils.Matrix.Rotation(math.radians(yaw), 4, "Z")
         @ mathutils.Matrix.Translation(-off) @ mathutils.Matrix.Scale(s, 4))
    for o in objs:
        if o.parent is None or o.parent not in objs:
            o.matrix_world = M @ o.matrix_world


def foliage_library(fbx_dir, coll_hidden):
    """Import the foliage kit once; return {asset: [objects]} recentred at origin (hidden)."""
    import mathutils
    objs = import_fbx(os.path.join(fbx_dir, "foliage_kit", "foliage_kit.fbx"))
    objs += import_fbx(os.path.join(fbx_dir, "crumbton_houses_streets", "prop_palm.fbx"))
    lib = {}
    for o in objs:
        base = o.name.rsplit("_", 1)[0] if o.name.startswith("fol_") else ("prop_palm" if o.name.startswith("prop_palm") else None)
        if base is None:
            continue
        lib.setdefault(base, []).append(o)
    bpy.context.view_layer.update()
    for base, group in lib.items():
        lo = [1e9] * 3
        hi = [-1e9] * 3
        for o in group:
            for c in o.bound_box:
                w = o.matrix_world @ mathutils.Vector(c)
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], w[i]), max(hi[i], w[i])
        size = max(hi[0] - lo[0], hi[2] - lo[2])
        s = 0.01 if size > 3000 else (100.0 if size < 0.2 else 1.0)
        off = mathutils.Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
        for o in group:
            o.matrix_world = mathutils.Matrix.Scale(s, 4) @ mathutils.Matrix.Translation(-off) @ o.matrix_world
            for c in o.users_collection:
                c.objects.unlink(o)
            coll_hidden.objects.link(o)
    return {k: v for k, v in lib.items() if v}


def instance(lib, asset, x, z, yaw, scale, coll, y=Y_TOP):
    import mathutils
    out = []
    for o in lib.get(asset, []):
        c = o.copy()
        c.matrix_world = (mathutils.Matrix.Translation((x, -z, y)) @ mathutils.Matrix.Rotation(math.radians(yaw), 4, "Z")
                          @ mathutils.Matrix.Scale(scale, 4) @ o.matrix_world)
        coll.objects.link(c)
        out.append(c)
    return out


def scatter(rng, n, test, x0, x1, z0, z1, spacing, existing):
    pts = []
    tries = 0
    while len(pts) < n and tries < n * 60:
        tries += 1
        x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if not test(x, z):
            continue
        if any((x - a) ** 2 + (z - b) ** 2 < spacing * spacing for a, b in existing[-400:] + pts):
            continue
        pts.append((x, z))
    existing.extend(pts)
    return pts


def measure_roofs(out, names):
    """Roof deck height (studs above pivot) of island_city buildings: ray cast down on a grid over the footprint,
    the most common hit height = the flat roof deck (parapets and crowns ignored)."""
    import mathutils
    from mathutils.bvhtree import BVHTree
    res = {}
    tmp = bpy.data.collections.new("_roofprobe")
    bpy.context.scene.collection.children.link(tmp)
    for a in sorted(names):
        if a in DT_TOWERS:
            continue
        objs = import_fbx(os.path.join(out, ASSET_SRC[a]))
        if not objs:
            continue
        bpy.context.view_layer.update()
        size = max(abs((o.matrix_world @ mathutils.Vector(c))[k]) for o in objs for c in o.bound_box for k in range(3))
        sc = 100.0 if size < 2.5 else 1.0
        verts, polys = [], []
        for o in objs:
            M = mathutils.Matrix.Scale(sc, 4) @ o.matrix_world
            base = len(verts)
            verts += [M @ v.co for v in o.data.vertices]
            polys += [[base + i for i in p.vertices] for p in o.data.polygons]
        bvh = BVHTree.FromPolygons(verts, polys)
        w, d, h = DT_ASSETS[a]
        hits = []
        for i in range(9):
            for j in range(7):
                x = -w / 2 + w * (i + 0.5) / 9
                y = -d / 2 + d * (j + 0.5) / 7
                loc, nrm, idx, dist = bvh.ray_cast(mathutils.Vector((x, y, h + 50)), mathutils.Vector((0, 0, -1)))
                if loc is not None and nrm.z > 0.9:
                    hits.append(round(loc.z, 1))
        if hits:
            res[a] = max(set(hits), key=hits.count)
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.scene.collection.children.unlink(tmp)
    return res


def asset_library(out, names, hidden, kit_lib, flib):
    """{asset: [objects]} for instancing: kit pieces (built here), foliage (flib), else FBX import (x100 if tiny)."""
    import mathutils
    lib = {}
    for a in sorted(names):
        if a in kit_lib:
            lib[a] = kit_lib[a]
            continue
        if a in flib:
            lib[a] = flib[a]
            continue
        src = ASSET_SRC.get(a)
        if not src or "#" in src:
            continue
        objs = import_fbx(os.path.join(out, src))
        objs = [o for o in objs if "collision" not in o.name.lower()]
        if not objs:
            continue
        bpy.context.view_layer.update()
        size = 0.0
        for o in objs:
            for c in o.bound_box:
                w = o.matrix_world @ mathutils.Vector(c)
                size = max(size, abs(w[0]), abs(w[1]), abs(w[2]))
        sc = 100.0 if size < 2.5 else 1.0
        for o in objs:
            o.matrix_world = mathutils.Matrix.Scale(sc, 4) @ o.matrix_world
            for c in o.users_collection:
                c.objects.unlink(o)
            hidden.objects.link(o)
        lib[a] = objs
    return lib


def build_preview(geo, out, fbx_dir, stage, hidden, kit_lib=None):
    kit_lib = kit_lib or {}
    rng = random.Random(7)
    edge = geo["edge"]
    cl = geo["centrelines"]
    # sea
    water = preview_mat("_sea", (0.0, 0.30, 0.52, 1), 0.05)
    mesh_obj("_sea", [(-20000, -20000, WATER), (20000, -20000, WATER), (20000, 20000, WATER), (-20000, 20000, WATER)],
             [(0, 1, 2, 3)], water, stage)
    floor = preview_mat("_seafloor", (0.55, 0.72, 0.62, 1), 0.9)
    mesh_obj("_seafloor", [(-1400, -1500, SEA_FLOOR + 0.5), (2200, -1500, SEA_FLOOR + 0.5), (2200, 1500, SEA_FLOOR + 0.5),
                           (-1400, 1500, SEA_FLOOR + 0.5)], [(0, 1, 2, 3)], floor, stage)
    # buildings
    for b in BUILDINGS:
        path = os.path.normpath(os.path.join(out, NAME, b["fbx"]))
        objs = import_fbx(path, "prop_park_fountain" if b["asset"] == "prop_park_fountain" else None)
        objs = [o for o in objs if not o.name.lower().endswith("collision")]
        place_imported(objs, b["pos"], b["yaw"], recentre=(b["asset"] == "prop_park_fountain"))
        for o in objs:
            for c in o.users_collection:
                c.objects.unlink(o)
            stage.objects.link(o)
    # proxies
    pm = {"tower": preview_mat("_px_tower", (0.86, 0.80, 0.70, 1)), "storefront": preview_mat("_px_store", (0.93, 0.62, 0.55, 1)),
          "clock_tower": preview_mat("_px_clock", (0.62, 0.78, 0.68, 1)), "boat": preview_mat("_px_boat", (0.95, 0.95, 0.93, 1)),
          "pen": preview_mat("_px_pen", (0.55, 0.42, 0.3, 1)), "garage": preview_mat("_px_garage", (0.35, 0.62, 0.9, 1)),
          "crate_dock": preview_mat("_px_dock", (0.6, 0.45, 0.28, 1)), "dark": preview_mat("_px_dark", (0.05, 0.05, 0.06, 1)),
          "red": preview_mat("_px_red", (0.85, 0.18, 0.2, 1)), "white": preview_mat("_px_white", (0.95, 0.95, 0.92, 1)),
          "mint": preview_mat("_px_mint", (0.55, 0.85, 0.75, 1)), "wood": preview_mat("_px_wood", (0.72, 0.55, 0.38, 1)),
          "bun": preview_mat("_px_bun", (0.78, 0.5, 0.26, 1)), "icing": preview_mat("_px_icing", (0.97, 0.93, 0.85, 1)),
          "glow": preview_mat("_px_glow", (1.0, 0.85, 0.5, 1), 0.4, emit=3.0)}
    tones = [(0.86, 0.80, 0.70, 1), (0.80, 0.86, 0.82, 1), (0.92, 0.78, 0.72, 1), (0.78, 0.80, 0.88, 1), (0.93, 0.88, 0.72, 1)]
    for k, (pid, kind, x, z, w, d, h, yaw) in enumerate(PROXIES):
        if VARIANT["n"] >= 2 and kind not in PROXY_KEEP:
            continue
        if kind in ("tower", "storefront"):
            m = preview_mat("_px_%s_%d" % (kind, k % 5), tones[k % 5])
            pbox(pid, x, z, w, d, Y_TOP, Y_TOP + h, yaw, m, stage)
            pbox(pid + "_cap", x, z, w + 1.2, d + 1.2, Y_TOP + h, Y_TOP + h + 1.2, yaw, pm["white"], stage)
            if kind == "storefront":
                pbox(pid + "_awn", *local_to_world((x, z), yaw, 0, -d / 2 - 1.5), w * 0.9, 3, 8, 9, yaw, pm["red"], stage)
        elif kind == "clock_tower":
            pbox(pid, x, z, w, d, Y_TOP, Y_TOP + h, yaw, pm["clock_tower"], stage)
            pbox(pid + "_face", x, z, w + 1, d + 1, h - 14, h - 4, yaw, pm["icing"], stage)
            pcyl(pid + "_roof", x, z, w * 0.62, h, h + 12, pm["mint"], stage, 4, 0.5)
        elif kind == "lighthouse":
            pcyl(pid + "_base", x, z, 14, WATER - 2, 1.0, pm["white"], stage, 20)
            for s in range(7):
                pcyl("%s_s%d" % (pid, s), x, z, 7.5 - s * 0.35, 1 + s * 7, 8 + s * 7, pm["red"] if s % 2 == 0 else pm["white"], stage, 20, 7.5 - (s + 1) * 0.35)
            pcyl(pid + "_lamp", x, z, 4.5, 50, 56, pm["glow"], stage, 16)
            pcyl(pid + "_roof", x, z, 6, 56, 63, pm["mint"], stage, 16, 0.4)
        elif kind == "pier":
            P = resample(spline(PIER, 4.0), 4.0, False)
            T = tangents(P, False)
            for i in range(len(P) - 1):
                a, b = P[i], P[i + 1]
                cx, cz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                pbox("pier_%d" % i, cx, cz, 4.4, 10, 0.4, 1.0, math.degrees(math.atan2(-T[i][1], T[i][0])), pm["wood"], stage)
                if i % 3 == 0:
                    for sgn in (-1, 1):
                        px, pz = a[0] - T[i][1] * 4.6 * sgn, a[1] + T[i][0] * 4.6 * sgn
                        pcyl("pier_post_%d_%d" % (i, sgn), px, pz, 0.45, SEA_FLOOR, 3.2, pm["wood"], stage, 8)
            pcyl("pier_platform", 690, 318, 16, 0.4, 1.0, pm["wood"], stage, 24)
        elif kind == "boat":
            pbox(pid, x, z, w, d, WATER - 1.5, WATER + 2.2, yaw, pm["boat"], stage)
            pbox(pid + "_cab", *local_to_world((x, z), yaw, 0, 2), w * 0.6, d * 0.35, WATER + 2.2, WATER + 5.5, yaw, pm["mint"], stage)
            pbox(pid + "_bow", *local_to_world((x, z), yaw, 0, -d / 2 - 2), w * 0.55, 4, WATER - 1, WATER + 2.0, yaw, pm["red"], stage)
        elif kind == "pen":
            for lx, lz, ww, dd in ((-w / 2, 0, 1, d), (w / 2, 0, 1, d), (0, -d / 2, w, 1), (0, d / 2, w, 1)):
                pbox("%s_f_%d_%d" % (pid, lx, lz), *local_to_world((x, z), yaw, lx, lz), ww, dd, Y_TOP, Y_TOP + 8, yaw, pm["pen"], stage)
            pbox(pid + "_hut", *local_to_world((x, z), yaw, -16, -10), 14, 12, Y_TOP, Y_TOP + 10, yaw, pm["garage"], stage)
        elif kind in ("culvert", "drainpipe"):
            pcyl(pid, x, z, 7, 0.0, 1.5, pm["dark"], stage, 20)
            pbox(pid + "_frame", x, z, w, 3, Y_TOP, Y_TOP + h, yaw, pm["white"], stage)
        elif kind == "cinnamon_bun":
            pcyl(pid, x, z, 11.5, Y_TOP, Y_TOP + 1.2, pm["icing"], stage, 32)
            for t in range(3):
                pcyl("%s_%d" % (pid, t), x, z, 10 - t * 3.2, Y_TOP + 1.2 + t * 1.6, Y_TOP + 2.8 + t * 1.6, pm["bun"], stage, 32)
            pcyl(pid + "_ice", x, z, 3, Y_TOP + 6, Y_TOP + 7.2, pm["icing"], stage, 16)
        elif kind == "lookout_scope":
            pcyl(pid, x, z, 0.4, 1.2, 5, pm["dark"], stage, 8)
        else:
            pbox(pid, x, z, w, d, Y_TOP, Y_TOP + h, yaw, pm.get(kind, pm["white"]), stage)
    # vegetation
    lib = foliage_library(fbx_dir, hidden)
    if VARIANT["n"] >= 2:
        names = set(b["asset"] for b in DT.get("buildings", [])) | set(f["asset"] for f in DT.get("furniture", []))
        names |= {"isl_lighthouse", "isl_pier_straight", "isl_pier_t_end"} | set(BOAT_ASSET.values())
        alib = asset_library(out, names, hidden, kit_lib, lib)
        for b in DT.get("buildings", []):
            instance(alib, b["asset"], b["x"], b["z"], b["yaw"], 1.0, stage)
        for f in DT.get("furniture", []):
            instance(alib, f["asset"], f["x"], f["z"], f["yaw"], f.get("scale", 1.0), stage, y=f.get("y", Y_TOP))
        instance(alib, "isl_lighthouse", 690, 318, 0, 1.0, stage, y=WATER)
        for pid, kind, x, z, w, d, h, yaw in PROXIES:
            if kind == "boat":
                instance(alib, BOAT_ASSET[pid], x, z, yaw, 1.0, stage, y=WATER)
        for pc in pier_layout():
            instance(alib, pc["asset"], pc["x"], pc["z"], pc["yaw"], 1.0, stage, y=WATER)
        roofm = preview_mat("_lot_roof", (0.93, 0.91, 0.86, 1))
        for lt in DT.get("lots", []):
            m = preview_mat("_lot_" + lt["id"], lt["tint"], 0.6)
            yard = lt["id"].endswith("cereal")
            bw_, bd_ = lt["w"], (lt["d"] * 0.62 if yard else lt["d"])
            bx_, bz_ = local_to_world((lt["x"], lt["z"]), lt["yaw"], 0, -(lt["d"] - bd_) / 2)
            pbox(lt["id"], bx_, bz_, bw_, bd_, Y_TOP, Y_TOP + lt["h"], lt["yaw"], m, stage)
            pbox(lt["id"] + "_roof", bx_, bz_, bw_ + 1.5, bd_ + 1.5, Y_TOP + lt["h"], Y_TOP + lt["h"] + 1.2, lt["yaw"], roofm, stage)
            if yard:
                for lx, lz, ww, dd in ((-bw_ / 2, 0, 0.6, lt["d"] - bd_), (bw_ / 2, 0, 0.6, lt["d"] - bd_)):
                    yx, yz = local_to_world((lt["x"], lt["z"]), lt["yaw"], lx, lt["d"] / 2 - (lt["d"] - bd_) / 2)
                    pbox(lt["id"] + "_fence%d" % int(lx), yx, yz, ww, dd, Y_TOP, Y_TOP + 6, lt["yaw"], m, stage)
    taken = []

    def clear_of_roads(x, z, pad):
        for rd in ROADS:
            hw = rd["w"] / 2.0 + (SW if rd["kind"] in ("road", "boulevard") else 0) + pad
            for q in cl[rd["id"]][::2]:
                if abs(q[0] - x) < hw + 4 and abs(q[1] - z) < hw + 4 and math.hypot(q[0] - x, q[1] - z) < hw:
                    return False
        for rb in ROUNDABOUTS:
            if math.hypot(x - rb["c"][0], z - rb["c"][1]) < rb["R"] + SW + pad:
                return False
        for lot in LOTS:
            if inside(lot["poly"], x, z):
                return False
        for b in BUILDINGS:
            if math.hypot(x - b["pos"][0], z - b["pos"][1]) < max(b["size"][0], b["size"][2]) * 0.62:
                return False
        for pid, kind, px, pz, w, d, h, yaw in PROXIES:
            if kind in ("tower", "storefront", "clock_tower", "pen", "garage") and math.hypot(x - px, z - pz) < max(w, d) * 0.75:
                return False
        return True

    def land(x, z, margin=6.0):
        return inside(edge, x, z) and poly_dist(edge, x, z) > margin

    def in_ridge(x, z):
        U, V, Lr, _ = ridge_fn(edge)
        u = (x - RIDGE_A[0]) * U[0] + (z - RIDGE_A[1]) * U[1]
        v = (x - RIDGE_A[0]) * V[0] + (z - RIDGE_A[1]) * V[1]
        if VARIANT["green_ridge"]:
            return 0 < u < Lr and 4 < v < 150
        return 40 < u < Lr - 40 and 14 < v < 140
    forest = lambda x, z: land(x, z) and clear_of_roads(x, z, 3) and not in_ridge(x, z)  # noqa: E731
    shade = [k for k in ("fol_tree_shade", "fol_tree_sapling") if k in lib] or ["prop_palm"]
    # north forest band (Ranger woods) + NW
    for x, z in scatter(rng, 110, lambda x, z: forest(x, z) and (z < -262 and x < 560) and not (276 < x < 324 and -334 < z < -280),
                        0, 560, -470, -262, 14, taken):
        instance(lib, rng.choice(shade), x, z, rng.uniform(0, 360), rng.uniform(1.4, 2.2), stage)
    # ridge top trees
    U, V, Lr, hfun = ridge_fn(edge)
    ridge_n = 130 if VARIANT["green_ridge"] else 40

    def ridge_ok(x, z):
        if not (land(x, z, 12) and in_ridge(x, z)):
            return False
        if not VARIANT["green_ridge"]:
            return True
        u = (x - RIDGE_A[0]) * U[0] + (z - RIDGE_A[1]) * U[1]
        v = (x - RIDGE_A[0]) * V[0] + (z - RIDGE_A[1]) * V[1]
        return v > 10 or u < 60 or u > Lr - 60
    for x, z in scatter(rng, ridge_n, ridge_ok, -60, 260, -470, -240, 11 if VARIANT["green_ridge"] else 16, taken):
        u = (x - RIDGE_A[0]) * U[0] + (z - RIDGE_A[1]) * U[1]
        v = (x - RIDGE_A[0]) * V[0] + (z - RIDGE_A[1]) * V[1]
        kinds = shade + ([k for k in ("fol_bush_round", "fol_bush_flowering") if k in lib] if VARIANT["green_ridge"] else [])
        a = rng.choice(kinds)
        instance(lib, a, x, z, rng.uniform(0, 360), rng.uniform(1.4, 2.0) if "tree" in a else rng.uniform(1.5, 2.4), stage,
                 y=hfun(x, z, u, v) - 0.5)
    # park: palms + blossoms
    park = lambda x, z: forest(x, z) and x > 560 and z < -150  # noqa: E731
    bl = [k for k in ("fol_tree_blossom",) if k in lib] or shade
    palm = [k for k in ("prop_palm", "fol_tree_palm_twin") if k in lib] or shade
    for x, z in scatter(rng, 50, park, 560, 860, -470, -150, 18, taken):
        instance(lib, rng.choice(palm + bl), x, z, rng.uniform(0, 360), rng.uniform(1.2, 1.8), stage)
    # SW green, W coast, S cliffs, E headland
    for x, z in scatter(rng, 60, lambda x, z: forest(x, z) and (x < 40 or z > 300 or (x > 700 and z > -150)),
                        -80, 900, -260, 460, 16, taken):
        instance(lib, rng.choice(shade + palm), x, z, rng.uniform(0, 360), rng.uniform(1.2, 1.9), stage)
    # palms along the promenade + downtown street trees
    for i, (a, b) in enumerate(geo["boardwalk"][::7]):
        x, z = a[0] - (b[0] - a[0]) * 1.2, a[1] - (b[1] - a[1]) * 1.2
        if inside(edge, x, z):
            instance(lib, palm[0], x, z, rng.uniform(0, 360), 1.5, stage)
    for rd in ROADS:
        if rd["kind"] != "boulevard":
            continue
        P = cl[rd["id"]]
        T = tangents(P, False)
        for i in range(6, len(P) - 6, 9):
            for sgn in (-1, 1):
                off = rd["w"] / 2 + 6
                x, z = P[i][0] - T[i][1] * off * sgn, P[i][1] + T[i][0] * off * sgn
                if not junction_clear((x, z), rd["id"], cl, 6):
                    instance(lib, palm[0], x, z, rng.uniform(0, 360), 1.3, stage)
    # roundabout centres (palm on Seaview)
    instance(lib, palm[0], 662, -63, 0, 1.6, stage)


def labels(stage, items, size=17.0):
    plate = preview_mat("_lbl_plate", (0.98, 0.94, 0.82, 1), 0.9)
    ink = preview_mat("_lbl_ink", (0.08, 0.08, 0.16, 1), 0.6)
    edge_m = preview_mat("_lbl_edge", (0.10, 0.10, 0.18, 1), 0.6)
    for text, x, z in items:
        cu = bpy.data.curves.new("_lbl", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x, cu.align_y = "CENTER", "CENTER"
        ob = bpy.data.objects.new("_lbl_" + text[:10], cu)
        ob.location = (x, -z, 92.0)
        ob.data.materials.append(ink)
        stage.objects.link(ob)
        w = 0.56 * size * len(text) + 8
        h = size + 6
        a = pbox("_lblp_" + text[:10], x, z, w, h, 90.0, 91.6, 0, plate, stage)
        b = pbox("_lble_" + text[:10], x, z, w + 2, h + 2, 89.5, 91.0, 0, edge_m, stage)
        for o in (ob, a, b):
            try:
                o.visible_shadow = False
            except AttributeError:
                pass


def compose_side_by_side(concept_png, render_png, out_png):
    np = K._np()
    a = bpy.data.images.load(concept_png)
    b = bpy.data.images.load(render_png)
    A = np.array(a.pixels[:], np.float32).reshape(a.size[1], a.size[0], 4)
    Bp = np.array(b.pixels[:], np.float32).reshape(b.size[1], b.size[0], 4)
    h = max(A.shape[0], Bp.shape[0])
    gap = 24
    W = A.shape[1] + gap + Bp.shape[1]
    out = np.ones((h, W, 4), np.float32)
    out[..., :3] = 0.12
    out[h - A.shape[0]:, :A.shape[1]] = A
    out[h - Bp.shape[0]:, A.shape[1] + gap:] = Bp
    img = bpy.data.images.new("_compose", width=W, height=h, alpha=False)
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = out_png
    img.file_format = "PNG"
    img.save()


def compose_row(pngs, out_png, gap=24):
    np = K._np()
    arrs = []
    for f in pngs:
        im = bpy.data.images.load(f, check_existing=False)
        arrs.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
    h = max(a.shape[0] for a in arrs)
    W = sum(a.shape[1] for a in arrs) + gap * (len(arrs) - 1)
    out = np.ones((h, W, 4), np.float32)
    out[..., :3] = 0.12
    x = 0
    for a in arrs:
        out[h - a.shape[0]:, x:x + a.shape[1]] = a
        x += a.shape[1] + gap
    img = bpy.data.images.new("_row", width=W, height=h, alpha=False)
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = out_png
    img.file_format = "PNG"
    img.save()


def compose_grid(pngs, out_png, cols=2, gap=12):
    np = K._np()
    arrs = []
    for f in pngs:
        im = bpy.data.images.load(f, check_existing=False)
        arrs.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
    h, w = arrs[0].shape[:2]
    rows = (len(arrs) + cols - 1) // cols
    H_, W_ = rows * h + (rows - 1) * gap, cols * w + (cols - 1) * gap
    out = np.ones((H_, W_, 4), np.float32)
    out[..., :3] = 0.12
    for k, a in enumerate(arrs):
        r, c = k // cols, k % cols
        y0 = H_ - (r + 1) * h - r * gap
        out[y0:y0 + h, c * (w + gap):c * (w + gap) + w] = a[:h, :w]
    img = bpy.data.images.new("_grid", width=W_, height=H_, alpha=False)
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = out_png
    img.file_format = "PNG"
    img.save()


def render(cam, path, res, ortho=None, loc=None, target=None, lens=35):
    import pbr_bake
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    cam.data.clip_start = 1.0
    cam.data.clip_end = 6000
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho[2]
        cam.location = (ortho[0], ortho[1], 1500)
        cam.rotation_euler = (0, 0, 0)
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = loc
        pbr_bake._look_at(cam, target)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------- main Blender run
def run_blender(args):
    import pbr_bake
    out = os.path.abspath(args.out)
    root = os.path.join(out, NAME)
    tex_dir = os.path.join(root, "textures")
    tile_dir = os.path.join(root, "tiles")
    fbx_dir = os.path.join(out, "fbx")
    prev_dir = os.path.join(out, "previews")
    for d in (root, tex_dir, tile_dir, prev_dir):
        os.makedirs(d, exist_ok=True)
    apply_variant(args.variant)
    if args.option:
        root = os.path.join(root, "options", "option%d" % args.variant)
        tile_dir = os.path.join(root, "tiles")
        os.makedirs(root, exist_ok=True)
        args.no_export = True
    pbr_bake.clear_scene()
    gen_textures(tex_dir, args.regen_textures)
    geo = build_geometry()
    work = bpy.data.collections.new("_work")
    bpy.context.scene.collection.children.link(work)
    gmb, gstats = ground_classes(geo, work)
    print("[island] ground classes: %s" % gstats)
    allmb = MB()
    allmb.faces = gmb.faces + geo["mb"].faces
    # tiles
    xs = [p[0] for f in allmb.faces for p in f[0]]
    ys = [p[1] for f in allmb.faces for p in f[0]]
    nx, ny = [int(v) for v in args.grid.lower().split("x")]
    x0, x1, y0, y1 = math.floor(min(xs)) - 1, math.ceil(max(xs)) + 1, math.floor(min(ys)) - 1, math.ceil(max(ys)) + 1
    ex = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ey = [y0 + (y1 - y0) * i / ny for i in range(ny + 1)]
    tiles = split_tiles(allmb, ex, ey)
    # remove the boolean scratch objects
    for o in list(work.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    tcoll = bpy.data.collections.new("tiles")
    bpy.context.scene.collection.children.link(tcoll)
    report_tiles, centres, errors = [], [], []
    tile_objs = {}
    for (ix, iy), tmb in sorted(tiles.items()):
        # tile names: row letter north->south (Blender +Y = north), column number west->east
        tname = "%s_%s%d" % (NAME, "ABCDEFGH"[ny - 1 - iy], ix + 1)
        coll = bpy.data.collections.new(tname)
        tcoll.children.link(coll)
        o0 = K.build_objects(tmb, tname, coll, tex_dir)
        objs0 = list(o0.values())
        objs1 = [lod1_object(o, coll) for o in objs0]
        tile_objs[tname] = (objs0, objs1)
        groups = {}
        for o in objs0:
            t = K.tri_count(o)
            g = o.name[len(tname) + 1:]
            groups[g] = t
            if t > MAX_MESH_TRIS:
                errors.append("%s: %d tris > %d" % (o.name, t, MAX_MESH_TRIS))
            errors += ["%s: %s" % (o.name, e) for e in K.check_obj(o)]
            lo = [min(v.co[i] for v in o.data.vertices) for i in range(3)]
            hi = [max(v.co[i] for v in o.data.vertices) for i in range(3)]
            c = [round((lo[0] + hi[0]) / 2, 3), round((lo[2] + hi[2]) / 2, 3), round(-(lo[1] + hi[1]) / 2, 3)]
            sz = [round(hi[0] - lo[0], 3), round(hi[2] - lo[2], 3), round(hi[1] - lo[1], 3)]
            centres.append(dict(tile=tname, meshpart=o.name, centre=c, size=sz))
        t0 = sum(groups.values())
        t1 = sum(K.tri_count(o) for o in objs1)
        bounds_rb = dict(x=[round(ex[ix], 1), round(ex[ix + 1], 1)], z=[round(-ey[iy + 1], 1), round(-ey[iy], 1)])
        row = dict(tile=tname, bounds=bounds_rb, groups=groups, tris_lod0=t0, tris_lod1=t1,
                   lod1_ratio=round(t1 / float(max(t0, 1)), 2), meshparts=len(objs0))
        if not args.no_export:
            p0 = K.export_objects(objs0, os.path.join(tile_dir, tname + ".fbx"), embed=False)
            p1 = K.export_objects(objs1, os.path.join(tile_dir, tname + "_LOD1.fbx"), embed=False)
            row["fbx_mb"] = round(os.path.getsize(p0) / 2 ** 20, 2)
            row["fbx_lod1_mb"] = round(os.path.getsize(p1) / 2 ** 20, 2)
            if row["fbx_mb"] > MAX_FBX_MB:
                errors.append("%s.fbx %.1f MB > %.0f MB" % (tname, row["fbx_mb"], MAX_FBX_MB))
        report_tiles.append(row)
        for o in objs1:
            o.hide_render = True
            o.hide_set(True)
    # ---- downtown street-furniture kit + deco infill (new Blender pieces, instanced) -------------------------
    kit_lib, kit_rows = {}, {}
    if DT:
        kcoll = bpy.data.collections.new("kit_downtown")
        bpy.context.scene.collection.children.link(kcoll)
        kit_dir = os.path.join(root, "kit")
        os.makedirs(kit_dir, exist_ok=True)
        for kn in KIT_PIECES:
            sub = bpy.data.collections.new(kn)
            kcoll.children.link(sub)
            k0 = list(K.build_objects(KIT_BUILDERS[kn](0), kn, sub, tex_dir).values())
            k1 = list(K.build_objects(KIT_BUILDERS[kn](1), kn, sub, tex_dir, suffix="_LOD1").values())
            t0, t1 = sum(K.tri_count(o) for o in k0), sum(K.tri_count(o) for o in k1)
            errors += ["%s: %s" % (o.name, e) for o in k0 + k1 for e in K.check_obj(o)]
            kit_rows[kn] = dict(tris_lod0=t0, tris_lod1=t1, meshparts=len(k0), parts=sorted(o.name for o in k0))
            if not args.no_export:
                K.export_objects(k0, os.path.join(kit_dir, kn + ".fbx"), embed=False)
                K.export_objects(k1, os.path.join(kit_dir, kn + "_LOD1.fbx"), embed=False)
            for o in k1:
                o.hide_render = True
                o.hide_set(True)
            kit_lib[kn] = k0
        with open(os.path.join(kit_dir, "downtown_kit_PartCentres.json"), "w") as fh:
            json.dump(dict(pivot_note="Kit pieces: pivot = bottom centre at ground, front = Roblox local +Z (Blender -Y).",
                           parts=[e for kn in KIT_PIECES for e in H.part_entries(KIT_BUILDERS[kn](0), kn)]), fh, indent=1)
    # ---- v2: roof heights (island_city by ray cast), roof dressing + murals, furniture scale fixes
    if DT and not DT.get("_dressed"):
        roofs = {n: 12.0 + (v[2] - 1) * 10.0 + 0.9 for n, v in INFILL.items()}
        roofs.update(measure_roofs(out, set(b["asset"] for b in DT["buildings"] if b["asset"].startswith("isl_"))))
        print("[island] roof heights %s" % {k: round(v, 1) for k, v in roofs.items()})
        dress_buildings(roofs)
        for f in DT["furniture"]:
            if f["asset"] in FURN_SCALE:
                f["scale"] = FURN_SCALE[f["asset"]]
        DT["_dressed"] = True
    # ---- collision: big walk boxes per tile + convex hull MeshParts for cliffs / beaches / ridge -------------
    edge = geo["edge"]
    coll_boxes, hull_meta = {}, {}
    for row in report_tiles:
        bx, bz = row["bounds"]["x"], row["bounds"]["z"]
        boxes = raster_boxes(lambda x, z: COLL_TOP if inside(edge, x, z) else None, bx[0], bx[1], bz[0], bz[1], 8.0)
        coll_boxes[row["tile"]] = [cf_box(((a0 + a1) / 2, top - 2.0, (b0 + b1) / 2), (1, 0, 0), (0, 1, 0),
                                          (a1 - a0, 4.0, b1 - b0), "walk", "ground") for a0, a1, b0, b1, top in boxes]
        hull_meta[row["tile"]] = []

    def tile_of(x, z):
        best = None
        for row in report_tiles:
            bx, bz = row["bounds"]["x"], row["bounds"]["z"]
            d = max(bx[0] - x, x - bx[1], bz[0] - z, z - bz[1], 0)
            if best is None or d < best[0]:
                best = (d, row["tile"])
        return best[1]
    extra = []
    bw = geo["boardwalk"]
    for k in range(0, len(bw) - 6, 6):
        a, b2 = bw[k], bw[k + 6]
        cx, cz = (a[0][0] + a[1][0] + b2[0][0] + b2[1][0]) / 4, (a[0][1] + a[1][1] + b2[0][1] + b2[1][1]) / 4
        ux, uz = b2[0][0] - a[0][0], b2[0][1] - a[0][1]
        ul = math.hypot(ux, uz) or 1
        extra.append(cf_box((cx, 0.4, cz), (ux / ul, 0, uz / ul), (0, 1, 0), (ul + 1.0, 1.0, 13.0), "walk", "boardwalk"))
    for st in BW_STAIRS:
        dx, dz = st["dir"]
        top = (st["top"][0], st["from_y"], st["top"][1])
        bot = (st["top"][0] + dx * 10, st["to_y"], st["top"][1] + dz * 10)
        dv = (bot[0] - top[0], bot[1] - top[1], bot[2] - top[2])
        dl = math.sqrt(sum(c * c for c in dv))
        dv = tuple(c / dl for c in dv)
        right = (-dz, 0.0, dx)
        up = (right[1] * dv[2] - right[2] * dv[1], right[2] * dv[0] - right[0] * dv[2], right[0] * dv[1] - right[1] * dv[0])
        if up[1] < 0:
            right, up = (dz, 0.0, -dx), (-up[0], -up[1], -up[2])
        mid = ((top[0] + bot[0]) / 2 - up[0] * 0.5, (top[1] + bot[1]) / 2 - up[1] * 0.5, (top[2] + bot[2]) / 2 - up[2] * 0.5)
        extra.append(cf_box(mid, right, up, (6.0, 1.0, dl), "walk", "boardwalk stairs"))
    extra.append(cf_box((800, 0.85, -52), (math.cos(math.radians(-5)), 0, -math.sin(math.radians(-5))), (0, 1, 0),
                        (28, 0.7, 22), "walk", "lookout deck"))
    for e in extra:
        coll_boxes[tile_of(e["cframe"][0], e["cframe"][2])].append(e)
    # hull point sets (Roblox x, z, y)
    hulls = []
    rows = geo["rows"]
    n = len(rows)
    for i0 in range(0, n, 6):
        idx = [(i0 + k) % n for k in range(7)]
        pts = [rows[i][r] for i in idx for r in range(0, 7)]
        for i in idx:
            e0, e2 = rows[i][0], rows[i][2]
            dx, dz = e2[0] - e0[0], e2[1] - e0[1]
            dl = math.hypot(dx, dz) or 1.0
            pts += [(e0[0] - dx / dl * 5, e0[1] - dz / dl * 5, 0.5), (e0[0] - dx / dl * 5, e0[1] - dz / dl * 5, -6.0)]
        hulls.append(("shore", pts))
    blocks = {}
    for q in geo["ridge_cells"]:
        cx, cz = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
        blocks.setdefault((int(cx // 30), int(cz // 30)), []).extend(q)
    for pts in blocks.values():
        hulls.append(("ridge", pts + [(p[0], p[1], -1.0) for p in pts]))
    for oc in geo["outcrops"]:
        pts = [p for q in oc["cells"] for p in q]
        if pts:
            hulls.append(("outcrop", pts + [(p[0], p[1], -1.0) for p in pts]))
    hcoll = bpy.data.collections.new("collision_hulls")
    bpy.context.scene.collection.children.link(hcoll)
    hcoll.hide_render = True
    hull_objs = {}
    for k, (kind, pts) in enumerate(hulls):
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)
        tname = tile_of(cx, cz)
        bm = bmesh.new()
        vs = [bm.verts.new((p[0], -p[1], p[2])) for p in pts]
        res = bmesh.ops.convex_hull(bm, input=vs)
        dead = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
        if dead:
            bmesh.ops.delete(bm, geom=dead, context="VERTS")
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.05)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("%s_Hull_%03d" % (tname, k))
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(me.name, me)
        hcoll.objects.link(o)
        hull_objs.setdefault(tname, []).append(o)
        lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
        hull_meta[tname].append(dict(meshpart=me.name, kind=kind, tris=len(me.polygons),
                                     centre=[round((lo[0] + hi[0]) / 2, 3), round((lo[2] + hi[2]) / 2, 3), round(-(lo[1] + hi[1]) / 2, 3)],
                                     size=[round(hi[0] - lo[0], 3), round(hi[2] - lo[2], 3), round(hi[1] - lo[1], 3)]))
    if not args.no_export:
        for tname, objs in hull_objs.items():
            K.export_objects(objs, os.path.join(tile_dir, tname + "_Hulls.fbx"), embed=False)
    for o in hcoll.objects:
        o.hide_set(True)
    pier_boxes = []
    for pc in pier_layout():
        a = math.radians(pc["yaw"])
        pier_boxes.append(cf_box((pc["x"], WATER + 3.5, pc["z"]), (math.cos(a), 0, -math.sin(a)), (0, 1, 0),
                                 (pc["len"], 1.0, pc["width"]), "walk", "pier deck (%s)" % pc["asset"]))
    n_boxes = sum(len(v) for v in coll_boxes.values())
    n_hulls = sum(len(v) for v in hull_meta.values())
    with open(os.path.join(root, NAME + "_Collision.json"), "w") as fh:
        json.dump(dict(note="Walkable collision. boxes: invisible anchored Parts, cframe = CFrame.new(unpack(cframe)), "
                            "size = Vector3; 'walk' boxes CanCollide + CanQuery true (top = walk surface, Y %.2f on the "
                            "plateau: roads read 0.25 high, sidewalks/lawns 0.25 low, one merged slab per area). hulls: "
                            "tiles/<tile>_Hulls.fbx MeshParts (convex, CollisionFidelity Hull, Transparency 1, CanCollide + "
                            "CanQuery true) for cliffs, beaches, the NW hill and outcrops; place at 'centre'. Buildings and "
                            "street furniture keep their own collision (see _Layout.json)." % COLL_TOP,
                       boxes=coll_boxes, hulls=hull_meta, proxies=dict(pier=pier_boxes),
                       counts=dict(boxes=n_boxes, hulls=n_hulls, pier_boxes=len(pier_boxes), total=n_boxes + n_hulls + len(pier_boxes))),
                  fh, indent=1)
    with open(os.path.join(root, NAME + "_PartCentres.json"), "w") as fh:
        json.dump(dict(pivot_note="Tiles are authored in world space; put each MeshPart's bounding-box centre at "
                                  "'centre' (Roblox axes, studs). LOD1 parts share the tile's centre list with suffix _LOD1. "
                                  "Collision hull MeshParts: see _Collision.json hulls.",
                       parts=centres), fh, indent=1)
    wl = waterline(geo["rows"])
    with open(os.path.join(root, NAME + "_Shoreline.json"), "w") as fh:
        json.dump(dict(note="Roblox {x, z}. walkable_edge = plateau edge (Island.outlines). waterline = where cliffs/"
                            "beaches cross waterLevel (swim-out line / BoundaryService). Both closed, clockwise on the map. "
                            "foam_line = open polylines just outside the waterline for Studio shoreline foam (beach = "
                            "wide soft foam, cliff = narrow surge foam, seawall = lapping foam).",
                       water_level=WATER, walkable_edge=[[round(p[0], 2), round(p[1], 2)] for p in geo["edge"][::2]],
                       waterline=wl[::2], foam_line=foam_lines(geo), offshore_rocks=geo["offshore"]), fh, indent=1)
    extras = dict(tiles=[dict(tile=r["tile"], bounds=r["bounds"]) for r in report_tiles],
                  outcrops=[dict(centre=list(o["centre"]), radius=o["radius"], height=o["height"]) for o in geo["outcrops"]],
                  ridge=dict(face_from=list(RIDGE_A), face_to=list(RIDGE_B), note="NW wooded hill; Hollow Gate arch sits on its rock face"),
                  boardwalk_stairs=BW_STAIRS)
    with open(os.path.join(root, NAME + "_Layout.json"), "w") as fh:
        json.dump(layout_json(geo["centrelines"], geo["crossings"], geo["edge"], geo["rows"], extras), fh, indent=1)
    xs_e = [p[0] for p in geo["edge"]]
    zs_e = [p[1] for p in geo["edge"]]
    ic = {}
    try:
        with open(os.path.join(out, "island_city", "island_city_report.json")) as fh:
            ic = json.load(fh).get("assets", {})
    except (OSError, ValueError):
        pass
    dt_tris, dt_count = 0, {}
    for b in DT.get("buildings", []):
        dt_count[b["asset"]] = dt_count.get(b["asset"], 0) + 1
    for f in DT.get("furniture", []):
        dt_count[f["asset"]] = dt_count.get(f["asset"], 0) + 1
    unknown = []
    for a, c in dt_count.items():
        if a in kit_rows:
            dt_tris += kit_rows[a]["tris_lod0"] * c
        elif a in ic:
            dt_tris += ic[a].get("tris_lod0", 0) * c
        else:
            unknown.append(a)
    c_rgba, c_bc = K.tex_memory_mb(len(NEW_TEX_FAMS), 1024)
    nr_rgba, nr_bc = K.tex_memory_mb(2 * len(NEW_TEX_FAMS), 512)
    ground0 = sum(r["tris_lod0"] for r in report_tiles)
    report = dict(
        name=NAME, variant="option 3 (curved downtown streets + green wooded NW hill + wavy cliff coast), owner pick 2026-12-06",
        grid=args.grid, tiles=report_tiles,
        totals=dict(ground_tris_lod0=ground0, ground_tris_lod1=sum(r["tris_lod1"] for r in report_tiles),
                    meshparts=sum(r["meshparts"] for r in report_tiles),
                    downtown_instances=sum(dt_count.values()), downtown_tris_lod0_all_instances=dt_tris,
                    downtown_tris_note="sum over every instance (towers/mid-rises have _LOD1 FBXs; SLIM + streaming keep "
                                       "on-screen tris under PERF_BUDGET 500k); not counted: %s" % ", ".join(sorted(unknown)),
                    collision_boxes=n_boxes, collision_hulls=n_hulls, collision_pier_boxes=len(pier_boxes),
                    collision_total=n_boxes + n_hulls + len(pier_boxes)),
        water_level=dict(value=WATER, status="APPROVED by owner/coordinator 2026-12-06: set Island.waterLevel = -12 in Studio"),
        island=dict(plateau_bbox_x=[round(min(xs_e), 1), round(max(xs_e), 1)], plateau_bbox_z=[round(min(zs_e), 1), round(max(zs_e), 1)],
                    plateau_area_studs2=round(abs(area(geo["edge"]))), coast_samples=len(geo["edge"]),
                    waterline_bbox_x=[round(min(p[0] for p in wl), 1), round(max(p[0] for p in wl), 1)],
                    waterline_bbox_z=[round(min(p[1] for p in wl), 1), round(max(p[1] for p in wl), 1)]),
        ground_stats=gstats,
        downtown=dict(buildings=len(DT.get("buildings", [])), heist_lots=[l["id"] for l in DT.get("lots", [])],
                      pocket_parks=len(DT.get("parks", [])), furniture=len(DT.get("furniture", [])), instance_counts=dt_count,
                      kit=kit_rows),
        textures=dict(new=[os.path.join("textures", f) for fam in NEW_TEX_FAMS for f in TEX[fam].values()],
                      new_sets=len(NEW_TEX_FAMS), sizes="Color 1024, Normal/Roughness 512",
                      memory_mb=dict(rgba8_with_mips=round(c_rgba + nr_rgba, 1), block_compressed_est=round(c_bc + nr_bc, 1)),
                      reused="crumbton_textures (Trim, Paint, Brick, stucco, plaster) + island_city + foliage atlases by existing IDs"),
        proxies=sorted(set("%s (%s)" % (k, PROXY_OWNER[k]) for _, k, *_ in PROXIES if k in PROXY_KEEP)) +
        ["heist lots x3 (another Blender agent)"],
        errors=errors)
    with open(os.path.join(root, NAME + "_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    print("[island] tiles:")
    for r in report_tiles:
        print("  %-22s LOD0 %6d LOD1 %6d  MP %d  %s  %s" % (r["tile"], r["tris_lod0"], r["tris_lod1"], r["meshparts"],
                                                       r.get("fbx_mb", "-"), r["groups"]))
    print("[island] totals %s" % report["totals"])
    print("[island] downtown %s" % {k: v for k, v in report["downtown"].items() if k != "kit"})
    print("[island] textures %s" % report["textures"]["memory_mb"])
    if errors:
        print("[island] ERRORS: %s" % errors[:20])
    if not args.no_previews:
        stage = bpy.data.collections.new("_preview")
        bpy.context.scene.collection.children.link(stage)
        hidden = bpy.data.collections.new("_lib")
        bpy.context.scene.collection.children.link(hidden)
        hidden.hide_render = True
        cam, _, st2 = setup_scene()
        build_preview(geo, out, fbx_dir, stage, hidden, kit_lib)
        concept = os.path.normpath(os.path.join(os.path.dirname(out), "..", "..", "docs", "art", "crumbton_map_concept.png"))
        wx, wz = [p[0] for p in wl], [p[1] for p in wl]
        cxm, czm = (min(wx) + max(wx)) / 2, (min(wz) + max(wz)) / 2
        span = max(max(wx) - min(wx), max(wz) - min(wz)) * 1.06
        lbl = bpy.data.collections.new("_labels")
        bpy.context.scene.collection.children.link(lbl)
        items = [("Spawn Plaza + Hollow Gate", 150, -248), ("Ranger Station", 300, -350), ("Downtown", 400, -262),
                 ("Clock Plaza", 492, -165), ("The Park", 700, -420), ("Seaview Lookout", 790, -18),
                 ("Bakery District", 70, -40), ("Food Truck Alley", 125, 175), ("Candy Shop", 376, 175),
                 ("The Pen", 332, 342), ("Seawall Boardwalk", 520, 130), ("Lighthouse", 690, 360), ("Harbor", 690, 210),
                 ("N. Culvert", 800, -430), ("S. Drainpipe", 850, 50), ("Cinnamon Bun", 205, -165),
                 ("Bakery Beach", -20, 40)]
        if VARIANT["n"] < 3:
            items.append(("Dune Beach", 540, -470))
        for lt in DT.get("lots", []):
            items.append((lt["name"], lt["x"], lt["z"]))
        labels(lbl, items)
        if args.option:
            titles = {1: "1 Current", 2: "2 Streets + green NW", 3: "3 + wavy coast"}
            OPT = (402.65, 52.9, 1070.2)        # fixed top-down camera = option 1 framing
            labels(lbl, [(titles[args.variant], OPT[0], -OPT[1] - OPT[2] / 2 + 34)], size=40.0)
            topo = os.path.join(prev_dir, "island_option%d_topdown.png" % args.variant)
            render(cam, topo, (1024, 1024), ortho=OPT)
            if args.variant == 3:
                lbl.hide_render = True
                render(cam, os.path.join(prev_dir, "island_option3_coast_aerial.png"), (1600, 900),
                       loc=(1000, -190, 48), target=(700, 40, -6), lens=24)
            opts = [os.path.join(prev_dir, "island_option%d_topdown.png" % k) for k in (1, 2, 3)]
            if all(os.path.exists(f) for f in opts):
                compose_row(opts, os.path.join(prev_dir, "island_options_3panel.png"))
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root, NAME + "_option%d.blend" % args.variant))
            return False
        top = os.path.join(prev_dir, NAME + "_topdown.png")
        render(cam, top, (1024, 1024), ortho=(cxm, -czm, span))
        compose_side_by_side(concept, top, os.path.join(prev_dir, NAME + "_topdown_vs_concept.png"))
        lbl.hide_render = True
        aer = os.path.join(prev_dir, NAME + "_aerial.png")
        render(cam, aer, (1600, 900), loc=(cxm + 700, -czm - 980, 600), target=(cxm - 30, -czm - 20, -20), lens=30)
        # grey zone AFTER (same camera as the BEFORE render)
        after = os.path.join(prev_dir, NAME + "_greyzone_after_v2.png")
        render(cam, after, (1600, 900), loc=(720, -190, 230), target=(420, 95, 0), lens=32)
        before = os.path.join(prev_dir, NAME + "_greyzone_before.png")
        if os.path.exists(before):
            compose_row([before, after], os.path.join(prev_dir, NAME + "_greyzone_before_after_v2.png"))
        # downtown street level sheet (2 x 2)
        shots = []
        for k, (loc, tgt, lens) in enumerate(street_cams(geo)):
            f = os.path.join(prev_dir, "_street_%d.png" % k)
            render(cam, f, (960, 540), loc=loc, target=tgt, lens=lens)
            shots.append(f)
        compose_grid(shots, os.path.join(prev_dir, NAME + "_streetlevel_v2.png"), 2)
        for f in shots:
            try:
                os.remove(f)
            except OSError:
                pass
        print("[island] previews written to %s" % prev_dir)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root, NAME + ".blend"))
    return bool(errors)


def setup_scene():
    import pbr_bake
    scene = bpy.context.scene
    pbr_bake.set_engine(prefer_eevee=True)
    for attr, val in (("taa_render_samples", 32), ("use_shadows", True), ("use_gtao", True), ("gtao_distance", 4.0),
                      ("shadow_resolution_scale", 1.0)):
        try:
            setattr(scene.eevee, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.32, 0.55, 0.95, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    stage = bpy.data.collections.new("_light")
    scene.collection.children.link(stage)
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.color = (1.0, 0.95, 0.85)
    sun.data.angle = math.radians(2.0)
    stage.objects.link(sun)
    sun.rotation_euler = (math.radians(40), math.radians(12), math.radians(35))
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    stage.objects.link(cam)
    scene.camera = cam
    return cam, None, stage


def run_dry(args):
    apply_variant(args.variant)
    geo = build_geometry()
    edge = geo["edge"]
    xs, zs = [p[0] for p in edge], [p[1] for p in edge]
    print("Crumbton island (dry run)")
    print("  plateau bbox x %.0f..%.0f (%.0f), z %.0f..%.0f (%.0f), area %.0f studs^2, coast samples %d"
          % (min(xs), max(xs), max(xs) - min(xs), min(zs), max(zs), max(zs) - min(zs), abs(area(edge)), len(edge)))
    print("  skirt/ridge/markings faces %d (tris %d), crosswalks %d" % (len(geo["mb"].faces), geo["mb"].tris(), len(geo["crossings"])))
    wl = waterline(geo["rows"])
    print("  waterline bbox x %.0f..%.0f, z %.0f..%.0f" % (min(p[0] for p in wl), max(p[0] for p in wl),
                                                         min(p[1] for p in wl), max(p[1] for p in wl)))
    return False


def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the Crumbton island map tiles.")
    p.add_argument("--out")
    p.add_argument("--grid", default="3x3")
    p.add_argument("--variant", type=int, default=3, help="1 first blockout, 2 = A+B, 3 = A+B+C")
    p.add_argument("--option", action="store_true", help="owner-option preview only (no export/JSON in the main folder)")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--regen-textures", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else (sys.argv[1:] if not IN_BLENDER else [])
    args = _parse(argv)
    if args.dry_run or not IN_BLENDER:
        failed = run_dry(args)
    else:
        if not args.out:
            print("error: --out <dir> is required")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
