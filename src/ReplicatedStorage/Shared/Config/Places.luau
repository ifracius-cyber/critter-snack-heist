--!strict
-- Place ids per PlaceKind (CONTRACTS v2 §1). 0 = not created yet (TravelService logs instead of teleporting).
-- Crumbton is the experience's START place.
local Places = {
	City = 105269257402040,     -- Crumbton (start place)
	Hollow = 0,                 -- The Hollow: fill in once the place exists
	Assets = 109324765792238,   -- Assets library: never a teleport destination, refuses joins
}
return table.freeze(Places)
