--!strict
-- UiAssets: the Bakery Wood UI asset map (generated from Assets/asset_ids.json keys ui_sprites / ui_glyphs /
-- ui_icons and Assets/ui/sprites/slices.json). Look things up by name; never paste raw ids into controllers.
--   UiAssets.sprite("button_green_normal") -> "rbxassetid://..."
--   UiAssets.slice("panel_wood")            -> { size, slice (Rect | nil = Fit), shadow }
--   UiAssets.glyph("shop")                  -> flat glyph (128 px source), small buttons (Q17 = C)
--   UiAssets.icon("currency_crumbs")        -> 3D Blender icon (256 px), currencies/items/packs/passes
-- Sprites are 2x sources: SliceScale 0.5 (0.75 on screens taller than 800 px), UI_STYLE §2.3.
-- Regenerate the tables if ids change (node one-liner in the UI pass notes, docs/progress/NOTES.md row 20).

local UiAssets = {}

export type SliceInfo = { size: Vector2, slice: Rect?, shadow: number }

UiAssets.Sprites = {
	panel_wood = 76898397910209,
	panel_inner = 118977343215195,
	header_plank = 117669416070108,
	button_gold_s_normal = 78215916741343,
	button_gold_s_pressed = 85284716961277,
	button_gold_m_normal = 74821556574537,
	button_gold_m_pressed = 138559343298381,
	button_gold_l_normal = 76004517744293,
	button_gold_l_pressed = 135301701474434,
	button_green_normal = 130120793229963,
	button_green_pressed = 99846622584975,
	button_red_normal = 72333584735847,
	button_red_pressed = 105240153317588,
	button_pink_normal = 93652911052577,
	button_pink_pressed = 127863062328978,
	button_sky_normal = 77631375564663,
	button_sky_pressed = 118273981898996,
	tab_wood_selected = 134954594489031,
	tab_wood_unselected = 77549893051016,
	price_pill_gold = 80448695505392,
	tag_best_value = 76611665598296,
	tag_most_popular = 117142884811017,
	progress_bar_bg = 73305109892632,
	progress_bar_fill_gold = 121986516897898,
	progress_bar_fill_green = 72752247579456,
	round_button_wood_normal = 104937771950311,
	round_button_wood_pressed = 71075020945425,
	close_button_normal = 134837919005653,
	close_button_pressed = 94941089324973,
	toggle_on = 113241160564198,
	toggle_off = 80536993027027,
	currency_pill_bg = 127570188982140,
	rarity_frame_common = 91804160471395,
	rarity_frame_rare = 106680745245966,
	rarity_frame_epic = 107025633651255,
	rarity_frame_legendary = 108799630399308,
	tooltip_wood = 91988269547106, -- HUD v2
	hp_frame = 115584035336366, -- HUD v2
	hp_fill = 136739271070034, -- HUD v2 (white, tinted per health range)
}

-- { size = {w,h} (2x px), slice = Rect or nil (Fit), shadow = bottom shadow margin (2x px) }
UiAssets.Slices = {
	panel_wood = { size = Vector2.new(256, 256), slice = Rect.new(64, 64, 192, 184), shadow = 8 },
	panel_inner = { size = Vector2.new(192, 192), slice = Rect.new(40, 40, 152, 152), shadow = 0 },
	header_plank = { size = Vector2.new(512, 128), slice = Rect.new(120, 0, 392, 128), shadow = 8 },
	button_gold_s_normal = { size = Vector2.new(160, 72), slice = Rect.new(30, 36, 130, 44), shadow = 8 },
	button_gold_s_pressed = { size = Vector2.new(160, 72), slice = Rect.new(30, 36, 130, 44), shadow = 8 },
	button_gold_m_normal = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_gold_m_pressed = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_gold_l_normal = { size = Vector2.new(256, 96), slice = Rect.new(36, 44, 220, 68), shadow = 8 },
	button_gold_l_pressed = { size = Vector2.new(256, 96), slice = Rect.new(36, 44, 220, 68), shadow = 8 },
	button_green_normal = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_green_pressed = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_red_normal = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_red_pressed = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_pink_normal = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_pink_pressed = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_sky_normal = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	button_sky_pressed = { size = Vector2.new(192, 80), slice = Rect.new(32, 38, 160, 52), shadow = 8 },
	tab_wood_selected = { size = Vector2.new(176, 72), slice = Rect.new(36, 36, 140, 46), shadow = 8 },
	tab_wood_unselected = { size = Vector2.new(176, 72), slice = Rect.new(36, 36, 140, 46), shadow = 8 },
	price_pill_gold = { size = Vector2.new(160, 64), slice = Rect.new(36, 26, 124, 38), shadow = 8 },
	tag_best_value = { size = Vector2.new(256, 80), slice = nil, shadow = 8 },
	tag_most_popular = { size = Vector2.new(256, 80), slice = nil, shadow = 8 },
	progress_bar_bg = { size = Vector2.new(128, 40), slice = Rect.new(20, 0, 108, 40), shadow = 0 },
	progress_bar_fill_gold = { size = Vector2.new(128, 40), slice = Rect.new(20, 0, 108, 40), shadow = 0 },
	progress_bar_fill_green = { size = Vector2.new(128, 40), slice = Rect.new(20, 0, 108, 40), shadow = 0 },
	round_button_wood_normal = { size = Vector2.new(96, 96), slice = nil, shadow = 8 },
	close_button_normal = { size = Vector2.new(96, 96), slice = nil, shadow = 8 },
	round_button_wood_pressed = { size = Vector2.new(96, 96), slice = nil, shadow = 8 },
	close_button_pressed = { size = Vector2.new(96, 96), slice = nil, shadow = 8 },
	toggle_on = { size = Vector2.new(128, 68), slice = nil, shadow = 8 },
	toggle_off = { size = Vector2.new(128, 68), slice = nil, shadow = 8 },
	currency_pill_bg = { size = Vector2.new(192, 64), slice = Rect.new(40, 0, 152, 64), shadow = 8 },
	rarity_frame_common = { size = Vector2.new(192, 240), slice = Rect.new(48, 48, 144, 184), shadow = 8 },
	rarity_frame_rare = { size = Vector2.new(192, 240), slice = Rect.new(48, 48, 144, 184), shadow = 8 },
	rarity_frame_epic = { size = Vector2.new(192, 240), slice = Rect.new(48, 48, 144, 184), shadow = 8 },
	rarity_frame_legendary = { size = Vector2.new(192, 240), slice = Rect.new(48, 48, 144, 184), shadow = 8 },
	tooltip_wood = { size = Vector2.new(192, 80), slice = Rect.new(32, 30, 160, 48), shadow = 8 },
	hp_frame = { size = Vector2.new(256, 80), slice = Rect.new(40, 24, 216, 46), shadow = 8 },
	hp_fill = { size = Vector2.new(128, 40), slice = Rect.new(20, 0, 108, 40), shadow = 0 },
}

UiAssets.Glyphs = {
	settings = 124410211891450,
	close = 139158936985570,
	menu = 132821264997689,
	info = 119974296380395,
	sound_on = 124872080564738,
	sound_off = 108808348941023,
	back = 105753867388368,
	check = 77133019654685,
	plus = 111950011759948,
	minus = 73936819412964,
	home = 91044197691536,
	shop = 131667840045874,
	den = 119411119708680,
	star = 85837384499334,
	tab_passes = 71044324949327,
	tab_gumdrops = 134525824920731,
	tab_boosts = 79587110170751,
	tab_bundles = 95297182020335,
	tab_codes = 109657110118665,
	combat = 106759744671678, -- "In combat" HUD tag (crossed swords), 2026-12-06
}

UiAssets.Icons = {
	currency_crumbs = 78503093274653,
	currency_gumdrops = 130479877802306,
	currency_shinycaps = 117545076862980,
	pack_basket = 78541842411753,
	pack_crate = 131900974518684,
	pack_handful = 95867968283335,
	pack_pouch = 78340391622753,
	pack_trove = 71387239665544,
	pack_wagon = 140410436174126,
	pass_autopilot = 104930854728327,
	pass_backpack = 95827211624590,
	pass_basement = 91178501905329,
	pass_crumbmult = 103511552141539,
	pass_denmult = 80906261115130,
	pass_rides = 115981611151187,
	pass_vip = 70787758832465,
	paw_xp = 100443890971674,
	prop_burrow_entrance_icon = 124070735112752,
	prop_crumb_jar_icon = 90254504844478,
	prop_safe_shelf_icon = 88993259797707,
	prop_shelf_icon = 108930751973824,
	prop_trap_banana_peel_icon = 124038178828928,
	snack_cake_slice_icon = 92883893644590,
	snack_candy_apple_icon = 74601096855371,
	snack_cheese_wheel_icon = 106051913451487,
	snack_cookie_choc_icon = 96315976771395,
	snack_corndog_icon = 106158914559404,
	snack_cupcake_tower_icon = 119402418010531,
	snack_donut_icon = 96340104377854,
	snack_golden_burger_icon = 99799805935583,
	snack_golden_cheese_icon = 91207246522368,
	snack_golden_pie_icon = 128974411091775,
	snack_gummy_icon = 97715188500449,
	snack_lollipop_giant_icon = 81049171433831,
	snack_pretzel_icon = 139452164695261,
	snack_roll_icon = 100304889453867,
	snack_sundae_triple_icon = 75306475241187,
	snack_taco_icon = 118721394008574,
	tab_boosts = 72730597722422,
	tab_bundles = 128773524845858,
	tab_codes = 103835054474345,
	tab_gumdrops = 90591964722363,
	tab_passes = 90240573605888,
}

-- HUD v2 (2026-12-06): zone rings, map, health bar, backpack badge. Image ids (Assets/asset_ids.json "ui_hud_v2").
-- The small Fit sprites share one 512x512 atlas (rects in 2x source px, Assets/ui/sprites/hud_v2_slices.json);
-- the three 9-slices are separate images (SliceCenter is per image). ring_fill_sheet and hp_fill are painted
-- WHITE with baked hard shading so they may be tinted with ImageColor3 (UI_STYLE §1.2 tint exception).

UiAssets.Hud = {
	atlas = 71632604775778,
	ringSheet = 139492414953017, -- 8x8 cells of 128, frame k (0..60) = k/60 of the ring, clockwise from 12
	zoneIcons = 87587522022929, -- 3 x 2 cells of 256 (MapView.zones[*].icon = cell index)
	map = 136146539056270,
}
UiAssets.HudRects = { -- x, y, w, h in hud_v2_atlas (2x source px)
	ring_bezel = { 4, 4, 128, 136 },
	ring_pulse = { 136, 4, 128, 128 },
	glyph_heart = { 268, 4, 96, 96 },
	glyph_map = { 368, 4, 96, 96 },
	pin_player = { 4, 144, 96, 96 },
	pin_pen = { 104, 144, 96, 96 },
	pin_ranger = { 204, 144, 96, 96 },
	pin_tunnel = { 304, 144, 96, 96 },
	pin_cart = { 404, 144, 96, 96 },
	lock_badge = { 4, 244, 56, 60 },
	badge_cream = { 64, 244, 72, 48 },
	badge_orange = { 140, 244, 72, 48 },
	badge_red = { 216, 244, 72, 48 },
	tooltip_pointer = { 292, 244, 36, 22 },
} :: { [string]: { number } }
UiAssets.RingArcCentre = Vector2.new(64, 62) -- arc + bezel groove centre inside a 128-wide cell
UiAssets.RingFrames = 60

-- Applies an atlas sprite to an ImageLabel/ImageButton (Fit).
function UiAssets.applyHud(img: ImageLabel | ImageButton, name: string)
	local r = UiAssets.HudRects[name]
	if not r then
		warn("[UiAssets] unknown hud sprite " .. name)
		return
	end
	img.Image = "rbxassetid://" .. tostring(UiAssets.Hud.atlas)
	img.ImageRectOffset = Vector2.new(r[1], r[2])
	img.ImageRectSize = Vector2.new(r[3], r[4])
	img.ScaleType = Enum.ScaleType.Stretch
end

-- Ring arc frame for a 0..1 fill.
function UiAssets.applyRingFrame(img: ImageLabel, frac: number)
	local f = math.clamp(math.floor(frac * UiAssets.RingFrames + 0.5), 0, UiAssets.RingFrames)
	img.Image = "rbxassetid://" .. tostring(UiAssets.Hud.ringSheet)
	img.ImageRectOffset = Vector2.new((f % 8) * 128, (f // 8) * 128)
	img.ImageRectSize = Vector2.new(128, 128)
end

function UiAssets.applyZoneIcon(img: ImageLabel, cell: number?)
	if cell == nil then
		img.Image = ""
		return
	end
	img.Image = "rbxassetid://" .. tostring(UiAssets.Hud.zoneIcons)
	img.ImageRectOffset = Vector2.new((cell % 3) * 256, (cell // 3) * 256)
	img.ImageRectSize = Vector2.new(256, 256)
end

-- UI sound ids live in UiSounds (Assets/asset_ids.json "ui_sounds"); kept here for callers that read a SoundId.
UiAssets.Sounds = {
	click = "rbxassetid://106623224876186",
}

local function asId(n: number?): string
	return if n and n ~= 0 then "rbxassetid://" .. tostring(n) else ""
end

function UiAssets.sprite(name: string): string
	local id = (UiAssets.Sprites :: any)[name]
	if not id then
		warn("[UiAssets] unknown sprite " .. name)
	end
	return asId(id)
end

function UiAssets.slice(name: string): SliceInfo
	return (UiAssets.Slices :: any)[name] or { size = Vector2.new(128, 128), slice = nil, shadow = 0 }
end

function UiAssets.glyph(name: string): string
	local id = (UiAssets.Glyphs :: any)[name]
	if not id then
		warn("[UiAssets] unknown glyph " .. name)
	end
	return asId(id)
end

function UiAssets.icon(name: string): string
	local id = (UiAssets.Icons :: any)[name]
	if not id then
		warn("[UiAssets] unknown icon " .. name)
	end
	return asId(id)
end

-- Every image id, for ContentProvider:PreloadAsync on first open.
function UiAssets.all(): { string }
	local out = {}
	for _, group in { UiAssets.Sprites, UiAssets.Glyphs, UiAssets.Icons, UiAssets.Hud } do
		for _, id in group :: any do
			table.insert(out, asId(id))
		end
	end
	return out
end

return UiAssets
