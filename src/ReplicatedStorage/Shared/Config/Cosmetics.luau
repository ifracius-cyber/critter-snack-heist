--!strict
-- Minimal cosmetics (MVP seed): 4 species, Starter Snack Sack items, 8 free emotes (SPEC §7).
local Types = require(script.Parent.Parent.Types)

export type CosmeticDef = {
	id: string, slot: Types.CosmeticSlot, displayName: string,
	free: boolean,               -- owned by everyone
	species: Types.Species?,     -- species-locked item, nil = any
	productId: number,           -- direct-buy dev product, 0 = not sold for Robux
}

local Species: { Types.Species } = { "Squirrel", "Raccoon", "Hamster", "RedPanda" }   -- launch line-up 2026-12-06

local Items: { [string]: CosmeticDef } = {
	outfit_picnic = { id = "outfit_picnic", slot = "Outfit", displayName = "Picnic Outfit", free = false, productId = 0 },
	ridepaint_picnic = { id = "ridepaint_picnic", slot = "RideSkin", displayName = "Picnic Board Paint", free = false, productId = 0 },
	emote_wave = { id = "emote_wave", slot = "Emote", displayName = "Wave", free = true, productId = 0 },
	emote_dance = { id = "emote_dance", slot = "Emote", displayName = "Dance", free = true, productId = 0 },
	emote_cheer = { id = "emote_cheer", slot = "Emote", displayName = "Cheer", free = true, productId = 0 },
	emote_tiptoe = { id = "emote_tiptoe", slot = "Emote", displayName = "Sneak Tiptoe", free = true, productId = 0 },
	emote_bellyflop = { id = "emote_bellyflop", slot = "Emote", displayName = "Belly Flop", free = true, productId = 0 },
	emote_munch = { id = "emote_munch", slot = "Emote", displayName = "Munch", free = true, productId = 0 },
	emote_bow = { id = "emote_bow", slot = "Emote", displayName = "Bow", free = true, productId = 0 },
	emote_shrug = { id = "emote_shrug", slot = "Emote", displayName = "Shrug", free = true, productId = 0 },
}

return {
	Species = Species,
	Items = Items,
}
