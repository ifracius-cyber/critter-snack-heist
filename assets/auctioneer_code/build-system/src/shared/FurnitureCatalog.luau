--!nonstrict
-- FurnitureCatalog: one entry per buyable furniture / gear item.
-- The server reads prices and stats ONLY from here; nothing a client sends is trusted.
--
-- model   = name of the model in ReplicatedStorage.Furniture (Blender export, approved by Mustafa).
--           If the model is missing, a grey box of `size` is used so the system can be tested now.
-- size    = hitbox size in studs (X wide, Y tall, Z deep). Must match the model's Hitbox part.
-- surface = where it can go: "floor", "top" (tabletops/shelves), "wall", "ceiling".
-- providesSurface = true if other items can sit on it (it needs a Surface part on top).
-- gearSlot = "camera" | "light" | "mic" | "monitor" | nil (decor/furniture).
-- Prices are placeholders for Gunnu to tune.

export type Entry = {
	id: string,
	name: string,
	tab: string,
	model: string,
	size: Vector3,
	surface: { string },
	providesSurface: boolean?,
	price: number,
	robuxOnly: boolean?,
	rarity: string,
	quality: number?,
	vibe: number?,
	gearSlot: string?,
	unlock: { followers: number }?,
	set: string?,
	starter: number?, -- how many every new player owns
}

local Tabs = {
	"Gear",
	"Desks & Tables",
	"Seating",
	"Storage & Display",
	"Decor",
}

local entries: { Entry } = {
	-- Gear: 3 upgrade tiers per Streaming Quality slot (owner picked 3 tiers, 2026-12-20). Models: build_gear_tiers.py
	-- camera
	{ id = "phone_tripod", name = "Phone on tripod", tab = "Gear", model = "furn_gear_phone_tripod", size = Vector3.new(1.5, 4.5, 1.5), surface = { "floor" }, price = 0, rarity = "Common", quality = 5, gearSlot = "camera", starter = 1 },
	{ id = "webcam", name = "HD webcam", tab = "Gear", model = "furn_gear_webcam", size = Vector3.new(0.9, 0.8, 0.6), surface = { "top" }, price = 700, rarity = "Uncommon", quality = 12, gearSlot = "camera" },
	{ id = "dslr_tripod", name = "DSLR on tripod", tab = "Gear", model = "furn_gear_dslr_tripod", size = Vector3.new(2, 5, 2), surface = { "floor" }, price = 4500, rarity = "Legendary", quality = 30, gearSlot = "camera", unlock = { followers = 2000 } },
	-- light
	{ id = "ring_light_clip", name = "Ring light", tab = "Gear", model = "furn_gear_ring_light", size = Vector3.new(1.5, 5, 1.5), surface = { "floor" }, price = 150, rarity = "Uncommon", quality = 6, gearSlot = "light" },
	{ id = "softbox_kit", name = "Softbox light kit", tab = "Gear", model = "furn_gear_softbox", size = Vector3.new(2.5, 6, 2), surface = { "floor" }, price = 1800, rarity = "Rare", quality = 18, gearSlot = "light" },
	{ id = "rgb_tubes", name = "RGB light tubes", tab = "Gear", model = "furn_gear_rgb_tubes", size = Vector3.new(2.5, 5.5, 1.5), surface = { "floor" }, price = 3600, rarity = "Epic", quality = 26, vibe = 4, gearSlot = "light", unlock = { followers = 1000 } },
	-- mic
	{ id = "gaming_headset", name = "Gaming headset", tab = "Gear", model = "furn_gear_headset", size = Vector3.new(0.9, 1.1, 0.7), surface = { "top" }, price = 120, rarity = "Common", quality = 4, gearSlot = "mic" },
	{ id = "usb_mic", name = "Pro USB mic", tab = "Gear", model = "furn_gear_usb_mic", size = Vector3.new(0.6, 1.2, 0.6), surface = { "top" }, price = 900, rarity = "Uncommon", quality = 10, gearSlot = "mic" },
	{ id = "boom_mic", name = "Studio boom mic", tab = "Gear", model = "furn_gear_boom_mic", size = Vector3.new(1.2, 2.4, 2.0), surface = { "top" }, price = 3200, rarity = "Epic", quality = 20, gearSlot = "mic", unlock = { followers = 1000 } },
	-- monitor
	{ id = "single_monitor", name = "Monitor", tab = "Gear", model = "furn_gear_single_monitor", size = Vector3.new(2.4, 1.8, 0.8), surface = { "top" }, price = 300, rarity = "Common", quality = 6, gearSlot = "monitor" },
	{ id = "dual_monitor", name = "Dual monitor arm", tab = "Gear", model = "furn_gear_dual_monitor", size = Vector3.new(4, 2, 1), surface = { "top" }, price = 2400, rarity = "Epic", quality = 14, gearSlot = "monitor" },
	{ id = "triple_monitor", name = "Triple curved setup", tab = "Gear", model = "furn_gear_triple_monitor", size = Vector3.new(6, 2.2, 1.6), surface = { "top" }, price = 5500, rarity = "Legendary", quality = 24, vibe = 4, gearSlot = "monitor", unlock = { followers = 3000 } },

	-- Desks & Tables
	{ id = "folding_table", name = "Folding table", tab = "Desks & Tables", model = "furn_desk_folding_table", size = Vector3.new(6, 3, 3), surface = { "floor" }, providesSurface = true, price = 0, rarity = "Common", starter = 1 },
	{ id = "streaming_desk", name = "Streaming desk", tab = "Desks & Tables", model = "furn_desk_streaming_desk", size = Vector3.new(7, 3, 3.5), surface = { "floor" }, providesSurface = true, price = 1200, rarity = "Rare", vibe = 4 },

	-- Seating
	{ id = "plastic_chair", name = "Plastic chair", tab = "Seating", model = "furn_seat_plastic_chair", size = Vector3.new(2, 3.5, 2), surface = { "floor" }, price = 0, rarity = "Common", starter = 1 },
	{ id = "gaming_chair", name = "Gaming chair", tab = "Seating", model = "furn_seat_gaming_chair", size = Vector3.new(2.5, 4.5, 2.5), surface = { "floor" }, price = 600, rarity = "Uncommon", vibe = 4 },
	{ id = "couch", name = "Comfy couch", tab = "Seating", model = "furn_seat_couch", size = Vector3.new(7, 3.5, 3.25), surface = { "floor" }, price = 900, rarity = "Uncommon", vibe = 5 },
	{ id = "cc_lounge_chair", name = "Collector lounge chair", tab = "Seating", model = "furn_cc_lounge_chair", size = Vector3.new(3, 3.75, 3), surface = { "floor" }, price = 1500, rarity = "Rare", vibe = 7, set = "collector_corner" },
	{ id = "bed_double", name = "Cozy double bed", tab = "Seating", model = "furn_bed_double", size = Vector3.new(5.5, 3.5, 7.5), surface = { "floor" }, price = 1100, rarity = "Uncommon", vibe = 5 },

	-- Storage & Display
	{ id = "box_stack", name = "Cardboard box stack", tab = "Storage & Display", model = "furn_store_box_stack", size = Vector3.new(3, 3, 3), surface = { "floor" }, price = 0, rarity = "Common", starter = 1 },
	{ id = "wire_card_shelf", name = "Wire card shelf", tab = "Storage & Display", model = "furn_store_wire_shelf", size = Vector3.new(4, 6, 1.5), surface = { "floor" }, providesSurface = true, price = 250, rarity = "Uncommon", vibe = 2 },
	{ id = "slab_wall", name = "Graded slab wall", tab = "Storage & Display", model = "furn_store_slab_wall", size = Vector3.new(5, 4, 0.5), surface = { "wall" }, price = 3000, rarity = "Epic", vibe = 10 },
	{ id = "bookshelf", name = "Bookshelf", tab = "Storage & Display", model = "furn_store_bookshelf", size = Vector3.new(4, 6.5, 1.5), surface = { "floor" }, providesSurface = true, price = 450, rarity = "Common", vibe = 3 },
	{ id = "cc_display_cabinet", name = "Collector display cabinet", tab = "Storage & Display", model = "furn_cc_display_cabinet", size = Vector3.new(4, 6.5, 1.75), surface = { "floor" }, price = 4000, rarity = "Epic", vibe = 12, set = "collector_corner" },
	{ id = "cc_trophy_pedestal", name = "Trophy pedestal", tab = "Storage & Display", model = "furn_cc_trophy_pedestal", size = Vector3.new(1.75, 4.5, 1.75), surface = { "floor" }, price = 2500, rarity = "Rare", vibe = 8, set = "collector_corner" },

	-- Decor
	{ id = "small_rug", name = "Small rug", tab = "Decor", model = "furn_decor_small_rug", size = Vector3.new(6, 0.1, 4), surface = { "floor" }, price = 120, rarity = "Common", vibe = 2 },
	{ id = "cork_board", name = "Cork board", tab = "Decor", model = "furn_decor_cork_board", size = Vector3.new(3, 2, 0.2), surface = { "wall" }, price = 80, rarity = "Common", vibe = 1 },
	{ id = "potted_plant", name = "Potted plant", tab = "Decor", model = "furn_decor_potted_plant", size = Vector3.new(1.5, 3, 1.5), surface = { "floor", "top" }, price = 200, rarity = "Common", vibe = 3 },
	{ id = "live_neon", name = "\"LIVE\" neon sign", tab = "Decor", model = "furn_decor_live_neon", size = Vector3.new(3, 1.2, 0.2), surface = { "wall" }, price = 150, robuxOnly = true, rarity = "Epic", vibe = 6 },
	{ id = "desk_lamp", name = "Desk lamp", tab = "Decor", model = "furn_decor_desk_lamp", size = Vector3.new(0.8, 1.5, 0.8), surface = { "top" }, price = 180, rarity = "Common", vibe = 2 },
	{ id = "ceiling_light", name = "Shop ceiling light", tab = "Decor", model = "furn_decor_ceiling_light", size = Vector3.new(4, 0.4, 1), surface = { "ceiling" }, price = 300, rarity = "Uncommon", vibe = 2 },
	{ id = "sold_poster", name = "SOLD! poster", tab = "Decor", model = "furn_decor_sold_poster", size = Vector3.new(2, 3, 0.1), surface = { "wall" }, price = 100, rarity = "Uncommon", vibe = 3 },
	{ id = "cc_grail_frame", name = "Grail card frame", tab = "Decor", model = "furn_cc_grail_frame", size = Vector3.new(4, 2.5, 0.35), surface = { "wall" }, price = 2000, rarity = "Rare", vibe = 7, set = "collector_corner" },
	{ id = "cc_neon_sign", name = "\"COLLECTOR\" neon sign", tab = "Decor", model = "furn_cc_neon_sign", size = Vector3.new(4, 1.5, 0.25), surface = { "wall" }, price = 1200, rarity = "Rare", vibe = 6, set = "collector_corner" },
}

-- Set bonuses (applied by the server's stat calculation)
local Sets = {
	collector_corner = {
		name = "Collector Corner",
		-- pieces placed -> bonus
		bonuses = {
			{ pieces = 3, hypeFromRaresBonus = 0.05 },
			{ pieces = 5, hypeFromRaresBonus = 0.05, shelfGlow = true },
		},
	},
}

local byId: { [string]: Entry } = {}
for _, entry in entries do
	assert(byId[entry.id] == nil, "duplicate furniture id " .. entry.id)
	byId[entry.id] = entry
end

local FurnitureCatalog = {}
FurnitureCatalog.Tabs = Tabs
FurnitureCatalog.Entries = entries
FurnitureCatalog.Sets = Sets

function FurnitureCatalog.get(id: string): Entry?
	return byId[id]
end

function FurnitureCatalog.allowsSurface(entry: Entry, surface: string): boolean
	return table.find(entry.surface, surface) ~= nil
end

return FurnitureCatalog
