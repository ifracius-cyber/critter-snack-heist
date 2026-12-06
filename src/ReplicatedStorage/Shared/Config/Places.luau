--!strict
-- Place ids per PlaceKind (CONTRACTS v2 §1). 0 = not created yet (TravelService logs instead of teleporting).
-- Crumbton is the experience's START place.
local Places = {
	City = 105269257402040,     -- Crumbton (start place)
	Hollow = 90576063174246,    -- The Hollow (12062026_2)
	Assets = 109324765792238,   -- Assets library: never a teleport destination, refuses joins
}
return table.freeze(Places)
