--!strict
-- Lock Charms on the den door (SPEC §5.3): extra Nibble Picks and safe crack seconds. Season-reset.
export type CharmDef = { color: string, price: number, denLevel: number, picks: number, crack: number }
local Charms: { [string]: CharmDef } = {
	Green = { color = "Green", price = 500, denLevel = 3, picks = 1, crack = 10 },
	Purple = { color = "Purple", price = 2500, denLevel = 5, picks = 2, crack = 20 },
	Gold = { color = "Gold", price = 10000, denLevel = 8, picks = 3, crack = 30 },
}
return Charms
