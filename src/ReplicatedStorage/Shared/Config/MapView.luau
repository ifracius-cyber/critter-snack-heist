--!strict
-- MapView (client display config, CONTRACTS §8h): island map image bounds, zone ring style per heist site, and
-- fallback anchors for things that may be streamed out. Display only: nothing here changes gameplay.
--
-- Map image: Assets/ui/map/island_map_2048.png (render_island_map.py; uploaded at 1024). Same camera as the
-- crumbton_island_topdown.png preview: orthographic, centre (X 395.435, Z -46.875), span 1038.535 studs.
--   u = (X - minX) / span (left -> right = west -> east), v = (Z - minZ) / span (top -> bottom = north -> south)
local MapView = {}

MapView.image = 136146539056270 -- Image id (Decal upload 113435591136860), Assets/asset_ids.json ui_hud_v2
MapView.centre = Vector2.new(395.435, -46.875) -- (X, Z)
MapView.span = 1038.535
MapView.minX = 395.435 - 1038.535 / 2
MapView.minZ = -46.875 - 1038.535 / 2

function MapView.toUV(pos: Vector3): Vector2
	return Vector2.new((pos.X - MapView.minX) / MapView.span, (pos.Z - MapView.minZ) / MapView.span)
end

export type ZoneStyle = {
	color: Color3, -- neon-sign colour: arc tint (OPEN), desaturated for RESTOCK
	icon: number, -- cell in zone_icons_sheet (0-based, 3 x 2 grid of 256)
	ringHeight: number?, -- studs above the anchor (EntranceFront marker or ZoneVolume base)
	fallback: Vector3, -- anchor used until the zone model streams in (ZoneVolume centre, ground)
}

-- Keyed by ZoneId. Zones missing here still get a ring (auto colour + generic icon) once their HeistZone exists.
MapView.zones = {
	zone_bakery = { color = Color3.fromHex("FF7A6B"), icon = 0, fallback = Vector3.new(98, 0.5, 38) },
	zone_candy = { color = Color3.fromHex("FF4FA3"), icon = 1, fallback = Vector3.new(394, 0.5, 119) },
	zone_trucks = { color = Color3.fromHex("FF9A1F"), icon = 2, fallback = Vector3.new(125, 0.5, 215) },
	zone_donuts = { color = Color3.fromHex("D946EF"), icon = 3, fallback = Vector3.new(208, 0.5, -92) },
	zone_creamery = { color = Color3.fromHex("4EE0B5"), icon = 4, fallback = Vector3.new(372, 0.5, -178) },
	zone_cereal = { color = Color3.fromHex("FFD23F"), icon = 5, fallback = Vector3.new(578, 0.5, -88) },
} :: { [string]: ZoneStyle }

MapView.autoColors = { Color3.fromHex("38BDF8"), Color3.fromHex("45C15A"), Color3.fromHex("A050FF") }

-- Default display names for zones not yet in Config/Zones (the model's DisplayName attribute wins).
MapView.names = {
	zone_donuts = "Sprinkle Ring Donuts",
	zone_creamery = "Frosty Paws Creamery",
	zone_cereal = "Crunchtime Cereal Depot",
} :: { [string]: string }

MapView.defaultUnlock = { zone_donuts = 3, zone_creamery = 5, zone_cereal = 6 } :: { [string]: number }

-- Ring placement (studs above the anchor) and distance fade (studs from the camera focus / character).
MapView.ring = {
	height = 16, -- above EntranceFront (or 30 above a ZoneVolume base when there is no entrance marker)
	volumeHeight = 30,
	fadeInFar = 220, -- invisible beyond this
	fullFar = 160, -- fully visible from here ...
	fullNear = 40, -- ... down to here
	fadeOutNear = 25, -- gone by this distance (never covers the door)
	goneNear = 15,
}

-- Map pins (tag -> glyph). Positions come from the tagged instances; fallbacks cover streamed-out ones.
-- glyph: a UiAssets.HudRects pin (pin_*) or a UiAssets.Glyphs name. labelAttr: per-marker label attribute.
-- parked = true: kept for reference, not drawn (C9/C10 replaced the carts and tunnels for players).
export type PinDef = { tag: string, glyph: string, label: string, labelAttr: string?, parked: boolean, fallback: { Vector3 } }
MapView.pins = {
	{ tag = "LostFoundPen", glyph = "pin_pen", label = "The Pen", parked = false, fallback = { Vector3.new(332, 1, 300) } },
	{ tag = "RangerHQ", glyph = "pin_ranger", label = "Ranger Station", parked = false, fallback = { Vector3.new(300, 2.85, -293) } },
	{
		tag = "BurrowTunnel",
		glyph = "pin_tunnel",
		label = "Burrow Tunnel",
		parked = true, -- C10: Exit Points replace the tunnels for players (pins below)
		fallback = { Vector3.new(135.8, 5.3, -339), Vector3.new(836, 5.3, 7.5), Vector3.new(823.6, 5.3, -394.4) },
	},
	{
		tag = "SnackSwapCart",
		glyph = "pin_cart",
		label = "Snack Cart",
		parked = true, -- C9: Sell Stations replace the carts for players (pins below)
		fallback = { Vector3.new(222, 2.5, 140), Vector3.new(168, 2.5, -262), Vector3.new(376, 2.5, 66) },
	},
	{
		tag = "SellStation",
		glyph = "pin_cart",
		label = "Sell Station",
		labelAttr = "DisplayName",
		parked = false,
		-- Config/SellStations.Stations (PlaceSellStations.luau)
		fallback = {
			Vector3.new(168, 0.5, -262), Vector3.new(80, 0.5, -85), Vector3.new(244, 0.5, 92), Vector3.new(470, 0.5, -100),
			Vector3.new(532, 0.5, 44), Vector3.new(600, 0.5, -240), Vector3.new(780, 0.5, -110),
		},
	},
	{
		tag = "ExitPoint",
		glyph = "pin_tunnel",
		label = "Exit Point",
		labelAttr = "DisplayName",
		parked = false,
		-- Crumbton exits (PlaceExitPoints.luau CITY list); Hollow exits fall off this map and are skipped
		fallback = {
			Vector3.new(136, 0.5, -339), Vector3.new(824, 0.5, -394), Vector3.new(836, 0.5, 8), Vector3.new(310, 0.5, 200),
			Vector3.new(575, 0.5, 35), Vector3.new(500, 0.5, -150), Vector3.new(660, 0.5, -250), Vector3.new(300, 0.5, -262),
		},
	},
} :: { PinDef }
MapView.heistGlyph = "star"   -- C11 live heist pin (UiAssets.Glyphs), drawn from ServerState Heist* attributes

return MapView
