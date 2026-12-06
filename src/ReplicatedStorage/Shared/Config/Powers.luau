--!strict
-- Critter magic powers (SPEC §2.6). Identical for every critter and Ranger; Power Level never changes these.
export type PowerDef = {
	damage: number, range: number, cooldown: number,
	shape: "Melee" | "Dash" | "Projectile",
	speed: number?,        -- projectile studs/s
	hold: number?,         -- min charge time (EnergyBolt)
	knockback: number?,    -- studs
	usableMounted: boolean,
}

local Powers: { [string]: PowerDef } = {
	PawSwipe = { damage = 12, range = 6, cooldown = 0.6, shape = "Melee", knockback = 2, usableMounted = false },
	ChargeDash = { damage = 18, range = 14, cooldown = 8, shape = "Dash", usableMounted = false },
	EnergyBolt = { damage = 15, range = 50, cooldown = 3, shape = "Projectile", speed = 80, hold = 0.4, usableMounted = true },
}
return Powers
