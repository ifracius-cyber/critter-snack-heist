--!strict
-- Safes (SPEC §5.3). Bought as functional build items (BuildItems safe_*), Season-reset.
export type SafeDef = {
	tier: string, itemId: string, capacity: number, slots: number,
	protectedShare: number, protectedItems: number, raidCap: number, crackTime: number,
}
local Safes: { [string]: SafeDef } = {
	CookieTin = { tier = "CookieTin", itemId = "safe_cookie_tin", capacity = 5000, slots = 2, protectedShare = 0.50, protectedItems = 1, raidCap = 1500, crackTime = 20 },
	PantrySafe = { tier = "PantrySafe", itemId = "safe_pantry", capacity = 30000, slots = 4, protectedShare = 0.70, protectedItems = 3, raidCap = 5000, crackTime = 45 },
	VaultBox = { tier = "VaultBox", itemId = "safe_vault", capacity = 150000, slots = 8, protectedShare = 0.85, protectedItems = 6, raidCap = 12000, crackTime = 90 },
}
return Safes
