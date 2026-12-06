--!strict
-- Build Mode catalog (SPEC §5.4). Footprint in studs at r = 0 (x along local X, z along local Z), height in studs.
-- layer: items only collide with items on the same layer ("Floor" furniture, "Wall" hangings, "Surface" small decor).
-- functional = Season item counted in season.denGear (Crumbs); otherwise furniture/decor in permanent.furniture.
-- currency "Gumdrops" = cosmetic-only premium set: storable, never sold back.
export type Category = "Shelf" | "Oven" | "Safe" | "Trap" | "Stash" | "Furniture" | "Decor"
export type BuildItemDef = {
	id: string, displayName: string, category: Category, layer: "Floor" | "Wall" | "Surface",
	size: { x: number, y: number, z: number }, cozyPoints: number,
	currency: "Crumbs" | "Gumdrops", price: number, functional: boolean,
	safeTier: string?, trapType: string?,
}

local Items: { [string]: BuildItemDef } = {}
local function add(def: BuildItemDef)
	Items[def.id] = def
end

-- functional (Season, Crumbs)
add({ id = "shelf_basic", displayName = "Snack Shelf", category = "Shelf", layer = "Floor", size = { x = 4, y = 4, z = 1 }, cozyPoints = 20, currency = "Crumbs", price = 150, functional = true })
add({ id = "oven_basic", displayName = "Cozy Oven", category = "Oven", layer = "Floor", size = { x = 3, y = 3, z = 3 }, cozyPoints = 40, currency = "Crumbs", price = 1000, functional = true })
add({ id = "safe_cookie_tin", displayName = "Cookie Tin", category = "Safe", layer = "Floor", size = { x = 2, y = 2, z = 2 }, cozyPoints = 20, currency = "Crumbs", price = 600, functional = true, safeTier = "CookieTin" })
add({ id = "safe_pantry", displayName = "Pantry Safe", category = "Safe", layer = "Floor", size = { x = 3, y = 4, z = 2 }, cozyPoints = 40, currency = "Crumbs", price = 6000, functional = true, safeTier = "PantrySafe" })
add({ id = "safe_vault", displayName = "Vault Box", category = "Safe", layer = "Floor", size = { x = 4, y = 5, z = 3 }, cozyPoints = 60, currency = "Crumbs", price = 40000, functional = true, safeTier = "VaultBox" })
add({ id = "trap_alarm_squeaker", displayName = "Alarm Squeaker", category = "Trap", layer = "Floor", size = { x = 2, y = 1, z = 2 }, cozyPoints = 10, currency = "Crumbs", price = 150, functional = true, trapType = "AlarmSqueaker" })
add({ id = "trap_banana_peel", displayName = "Banana Peel", category = "Trap", layer = "Floor", size = { x = 2, y = 1, z = 2 }, cozyPoints = 10, currency = "Crumbs", price = 300, functional = true, trapType = "BananaPeel" })
add({ id = "trap_sticky_honey", displayName = "Sticky Honey", category = "Trap", layer = "Floor", size = { x = 3, y = 1, z = 3 }, cozyPoints = 10, currency = "Crumbs", price = 800, functional = true, trapType = "StickyHoney" })
add({ id = "trap_sprinkler", displayName = "Sprinkler", category = "Trap", layer = "Floor", size = { x = 2, y = 2, z = 2 }, cozyPoints = 15, currency = "Crumbs", price = 2000, functional = true, trapType = "Sprinkler" })
add({ id = "stash_flowerpot", displayName = "Flowerpot", category = "Stash", layer = "Floor", size = { x = 1, y = 2, z = 1 }, cozyPoints = 10, currency = "Crumbs", price = 400, functional = true })
add({ id = "stash_teapot", displayName = "Teapot", category = "Stash", layer = "Surface", size = { x = 1, y = 1, z = 1 }, cozyPoints = 10, currency = "Crumbs", price = 400, functional = true })
-- furniture / decor (permanent)
add({ id = "furn_rug_round", displayName = "Round Rug", category = "Decor", layer = "Surface", size = { x = 6, y = 1, z = 6 }, cozyPoints = 15, currency = "Crumbs", price = 200, functional = false })
add({ id = "furn_armchair", displayName = "Puffy Armchair", category = "Furniture", layer = "Floor", size = { x = 3, y = 3, z = 3 }, cozyPoints = 40, currency = "Crumbs", price = 500, functional = false })
add({ id = "furn_table_small", displayName = "Little Table", category = "Furniture", layer = "Floor", size = { x = 3, y = 2, z = 3 }, cozyPoints = 30, currency = "Crumbs", price = 350, functional = false })
add({ id = "furn_bed_leaf", displayName = "Leaf Bed", category = "Furniture", layer = "Floor", size = { x = 4, y = 2, z = 6 }, cozyPoints = 60, currency = "Crumbs", price = 900, functional = false })
add({ id = "furn_lamp_mushroom", displayName = "Mushroom Lamp", category = "Decor", layer = "Floor", size = { x = 1, y = 3, z = 1 }, cozyPoints = 25, currency = "Crumbs", price = 250, functional = false })
add({ id = "furn_painting_acorn", displayName = "Acorn Painting", category = "Decor", layer = "Wall", size = { x = 3, y = 2, z = 1 }, cozyPoints = 10, currency = "Crumbs", price = 150, functional = false })
add({ id = "furn_lantern_star", displayName = "Star Lantern (Premium)", category = "Decor", layer = "Floor", size = { x = 1, y = 3, z = 1 }, cozyPoints = 30, currency = "Gumdrops", price = 60, functional = false })

-- Functional caps by Den Level (SPEC §4.3). Shelves: enough shelves to hold shelfCount slots.
local OvenCap = { { lv = 2, n = 1 }, { lv = 5, n = 2 }, { lv = 9, n = 3 } }
local SafeCap = { { lv = 3, n = 1 }, { lv = 6, n = 2 }, { lv = 9, n = 3 } }
local StashCap = { { lv = 4, n = 2 }, { lv = 8, n = 3 } }
local SafeUnlock: { [string]: number } = { CookieTin = 3, PantrySafe = 6, VaultBox = 9 }

return {
	Items = Items,
	OvenCap = OvenCap,
	SafeCap = SafeCap,
	StashCap = StashCap,
	SafeUnlock = SafeUnlock,
}
