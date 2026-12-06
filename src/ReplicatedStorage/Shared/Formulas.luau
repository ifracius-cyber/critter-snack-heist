--!strict
-- Pure math shared by server and UI previews (SPEC v0.4 §2.5–§2.7, §3.4–§3.8, §4.3–§4.9, §5.3–§5.5, §6.1).
local Constants = require(script.Parent.Constants)
local Economy = require(script.Parent.Config.Economy)
local Power = require(script.Parent.Config.Power)
local Snacks = require(script.Parent.Config.Snacks)
local Gadgets = require(script.Parent.Config.Gadgets)
local Rides = require(script.Parent.Config.Rides)
local Safes = require(script.Parent.Config.Safes)
local Charms = require(script.Parent.Config.Charms)
local BuildItems = require(script.Parent.Config.BuildItems)
local Critters = require(script.Parent.Config.Critters)

local Formulas = {}

local function clampLevel(level: number): number
	return math.clamp(math.floor(level), 1, Power.MaxLevel)
end

function Formulas.round10(x: number): number
	return math.floor(x / 10 + 0.5) * 10
end

------------------------------------------------------------------ carry & speed (§3.4)
function Formulas.carryBase(bagLevel: number): number
	return Constants.BAG_BASE + Constants.BAG_PER_LEVEL * bagLevel
end

-- backpackTier = highest owned Backpack ladder tierValue (1 = none, 1.5 / 2 / 3)
function Formulas.carryMax(bagLevel: number, backpackTier: number): number
	return Formulas.carryBase(bagLevel) * math.max(backpackTier, 1)
end

-- species (optional, C13): base speed x the species speed stat; the load fraction uses the species carry stat, so a
-- big-cheeked Hamster slows down later. nil = the old uniform critter (BackpackController previews keep working).
function Formulas.walkSpeed(carryWeight: number, bagLevel: number, species: string?): number
	local st = Critters.statsOf(species)
	local f = math.max(carryWeight, 0) / (Formulas.carryBase(bagLevel) * st.carry)
	local speed = Constants.CRITTER_BASE_SPEED * st.speed
		* (1 - Constants.LOAD_SLOW_TO_FULL * math.min(f, 1) - Constants.LOAD_SLOW_OVER * math.max(f - 1, 0))
	return math.max(speed, Constants.MIN_WALK_SPEED)
end

------------------------------------------------------------------ species stats (C13, Config/Critters.Stats)
-- These are THE functions every system uses for species stats (never read Critters.Stats fields directly in rules).
-- Carry hand-off to the backpack / slot system: capacity = carryMaxFor(bagLevel, backpackTier, species), or, for a
-- slot grid, slots = baseSlots + speciesCarrySlots(baseSlots, species) (bonus may be negative for small carriers).

-- Carry capacity multiplier (Hamster 1.20 ... Squirrel 0.86).
function Formulas.speciesCarryMult(species: string?): number
	return Critters.statsOf(species).carry
end

-- Bonus (or fewer) slots for a slot-capacity backpack: round(baseSlots x (carry - 1)).
function Formulas.speciesCarrySlots(baseSlots: number, species: string?): number
	local d = baseSlots * (Critters.statsOf(species).carry - 1)
	return if d >= 0 then math.floor(d + 0.5) else -math.floor(-d + 0.5)
end

-- Weight capacity with the species stat: carryMax(bag, backpack) x species carry.
function Formulas.carryMaxFor(bagLevel: number, backpackTier: number, species: string?): number
	return Formulas.carryMax(bagLevel, backpackTier) * Formulas.speciesCarryMult(species)
end

-- Ranger on-foot walk speed (RANGER_WALK x species speed).
function Formulas.rangerWalkSpeed(species: string?): number
	return Constants.RANGER_WALK * Critters.statsOf(species).speed
end

-- Humanoid JumpPower (UseJumpPower rigs) and JumpHeight (the rest) for a species. Height grows with power squared.
function Formulas.speciesJump(species: string?): (number, number)
	local m = Critters.statsOf(species).jump
	return Critters.BaseJumpPower * m, Critters.BaseJumpHeight * m * m
end

-- MaxHealth for a species (integer). Net threshold (NET_HP_THRESHOLD) stays an absolute 40.
function Formulas.speciesMaxHealth(species: string?): number
	return math.floor(Constants.MAX_HEALTH * Critters.statsOf(species).health + 0.5)
end

-- NPC sight meter fill multiplier for a target of this species (VisionService): 1 / stealth.
function Formulas.speciesDetectionMult(species: string?): number
	return 1 / math.max(Critters.statsOf(species).stealth, 0.1)
end

------------------------------------------------------------------ upgrades (§4.3)
function Formulas.maxLevel(kind: string): number
	return if kind == "Bag" then Economy.MaxBagLevel else Economy.MaxDenLevel
end

-- Cost to reach `level` (1-based). Rounded to 10; levels 1..10 match the SPEC table exactly.
function Formulas.upgradeCost(kind: string, level: number): number
	local tableCosts = if kind == "Bag" then Economy.BagCostTable else Economy.DenCostTable
	local exact = tableCosts[level]
	if exact then
		return exact
	end
	if kind == "Bag" then
		return Formulas.round10(Economy.BagCostBase * Economy.BagCostGrowth ^ (level - 1))
	end
	return Formulas.round10(Economy.DenCostBase * Economy.DenCostGrowth ^ (level - 1))
end

function Formulas.shelfCount(denLevel: number, hasBasement: boolean): number
	return math.min(4 + 2 * denLevel, Constants.SHELF_CAP) + (if hasBasement then Constants.BASEMENT_SHELVES else 0)
end

function Formulas.incomeMultiplier(denLevel: number): number
	return 1 + 0.1 * denLevel
end

function Formulas.trapSlots(denLevel: number): number
	return math.min(2 + math.floor(denLevel / 2), Constants.TRAP_SLOT_CAP)
end

------------------------------------------------------------------ stars & den income (§4.4, §4.5)
function Formulas.mStars(stars: number): number
	return 1 + 0.2 * math.min(stars, 10) + 0.1 * math.max(stars - 10, 0)
end

function Formulas.shelfValueSum(shelves: { [string]: string }): number
	local sum = 0
	for _, id in shelves do
		local def = Snacks[id]
		if def then
			sum += def.value
		end
	end
	return sum
end

-- Unboosted den income per second: Σ value × 0.0004 × (1 + 0.1 × DenLv). Multiply by M_stars, passes, Power.
function Formulas.denIncomeBase(shelfValueSum: number, denLevel: number): number
	return shelfValueSum * Constants.INCOME_RATE * Formulas.incomeMultiplier(denLevel)
end

-- SPEC §4.4 online formula (with M_stars, no passes).
function Formulas.denIncomePerSecond(shelfValueSum: number, denLevel: number, stars: number): number
	return Formulas.denIncomeBase(shelfValueSum, denLevel) * Formulas.mStars(stars)
end

function Formulas.hibernateCost(n: number): number
	return math.floor(Constants.HIBERNATE_BASE * Constants.HIBERNATE_GROWTH ^ n)
end

function Formulas.leftovers(crumbsEarned: number): number
	return math.min(math.floor(Constants.LEFTOVERS_FRACTION * crumbsEarned), Constants.LEFTOVERS_CAP)
end

------------------------------------------------------------------ selling & co-play (§3.5, §7)
function Formulas.crewBonus(crewmatesNearby: number): number
	return math.min(crewmatesNearby * Constants.CREW_BONUS_EACH, Constants.CREW_BONUS_MAX)
end

function Formulas.friendBonus(friendsInServer: number): number
	return math.min(friendsInServer * Constants.FRIEND_BONUS_EACH, Constants.FRIEND_BONUS_MAX)
end

function Formulas.heistPawXp(haulValue: number): number
	return math.clamp(Economy.HeistXpMin + math.floor(haulValue / Economy.HeistXpValueDivisor), Economy.HeistXpMin, Economy.HeistXpMax)
end

------------------------------------------------------------------ Ranger pay (§4.7)
function Formulas.rangerSalaryPerMin(denLevel: number, medianCritterRate: number, rangerRank: number, badgeLevel: number): number
	local base = math.max(Economy.RangerBaseSalary * (1 + Economy.RangerDenFactor * denLevel), medianCritterRate)
	return base * (1 + Economy.RangerRankBonus * rangerRank) * Formulas.rangerBadgeMult(badgeLevel)
end

function Formulas.catchBounty(carriedValue: number, streak: number, badgeLevel: number): number
	local streakMult = math.min(1 + Economy.BountyStreakStep * streak, Economy.BountyStreakMax)
	return math.floor((Economy.BountyBase + Economy.BountyValueFactor * carriedValue) * streakMult * Formulas.rangerBadgeMult(badgeLevel))
end

------------------------------------------------------------------ Power (§4.9) — PvE only, never speed/carry/odds
function Formulas.powerSellMult(level: number): number
	return 1 + Power.SellBonusPerLv * (clampLevel(level) - 1)
end

function Formulas.powerDenMult(level: number): number
	return 1 + Power.DenBonusPerLv * (clampLevel(level) - 1)
end

function Formulas.rangerBadgeMult(level: number): number
	return 1 + Power.RangerPayPerLv * (clampLevel(level) - 1)
end

-- Returns (pawXp, gumdrops) to go from `level` to `level + 1`, or nil at max.
function Formulas.powerUpgradeCost(level: number): (number?, number?)
	local lv = math.floor(level)
	if lv < 1 or lv >= Power.MaxLevel then
		return nil, nil
	end
	return Power.XpCost[lv], Power.GumdropCost[lv]
end

------------------------------------------------------------------ Gumdrops (§6.1)
function Formulas.crumbBoost(gumdrops: number, denLevel: number): number
	return math.floor(gumdrops * Economy.CrumbBoostRate * (1 + Economy.CrumbBoostDenFactor * denLevel))
end

------------------------------------------------------------------ Heat (§2.5)
function Formulas.heatLevel(heatPts: number): number
	return 1 + math.floor(math.clamp(heatPts, 0, 99) / 20)
end

function Formulas.heatSellMult(heatPts: number): number
	return Constants.HEAT_SELL[Formulas.heatLevel(heatPts)] or 1
end

function Formulas.heatBountyMult(heatPts: number): number
	return 1 + Constants.HEAT_BOUNTY_STEP * (Formulas.heatLevel(heatPts) - 1)
end

-- Live Bandit bounty B (§4.7), before streak / badge / KO fraction.
function Formulas.bounty(carriedValue: number, pocketCrumbs: number, grabbedThisTrip: number, heatPts: number): number
	local raw = (Economy.BountyBase + Economy.BountyValueFactor * (carriedValue + 0.5 * pocketCrumbs)
		+ 0.1 * grabbedThisTrip) * Formulas.heatBountyMult(heatPts)
	return math.floor(math.min(raw, Constants.BOUNTY_CAP))
end

-- Ranger payout for a live bounty: net arrest = 1.0, KO = KO_BOUNTY_FRACTION.
function Formulas.bountyPayout(bounty: number, streak: number, badgeLevel: number, fraction: number): number
	local streakMult = math.min(1 + Economy.BountyStreakStep * streak, Economy.BountyStreakMax)
	return math.floor(bounty * streakMult * fraction * Formulas.rangerBadgeMult(badgeLevel))
end

------------------------------------------------------------------ rides (§3.8)
-- Highest Crumb ride tier this Den Level unlocks this Season (0 = Starter only).
function Formulas.denRideTier(denLevel: number): number
	local best = 0
	for tier = 1, Rides.MaxTier do
		local def = Rides.ByTier[tier]
		if def and denLevel >= def.denLevel then
			best = tier
		end
	end
	return best
end

-- (topSpeed, saddleCap) for a ride def; Robux rides use min(matchesTier, Den-unlocked tier).
function Formulas.rideStats(rideId: string, denLevel: number): (number, number)
	local def = Rides.Rides[rideId]
	if not def then
		return 0, 0
	end
	if def.kind == "Robux" then
		local tier = math.min(def.tier, Formulas.denRideTier(denLevel))
		local src = Rides.ByTier[tier]
		if not src then
			return 0, 0
		end
		return src.speed, src.saddle
	end
	return def.speed, def.saddle
end

-- Top x (1 - 0.15 x saddleFill); personal carry never slows a ride.
function Formulas.rideSpeed(top: number, saddleWeight: number, saddleCap: number): number
	local fill = if saddleCap > 0 then math.clamp(saddleWeight / saddleCap, 0, 1) else 0
	return top * (1 - Constants.SADDLE_SLOW * fill)
end

------------------------------------------------------------------ gadgets (§2.7)
function Formulas.rarityMult(rarity: string): (number, number)
	local r = Gadgets.Rarity[rarity] or Gadgets.Rarity.Common
	return r.dmg, r.cd
end

-- Gadget damage/block and cooldown multipliers for rarity x level (C13), with the Gadgets.Levels caps.
function Formulas.gadgetLevelMult(level: number): (number, number)
	local L = Gadgets.Levels
	local lv = math.clamp(math.floor(level), 1, L.MaxLevel)
	return 1 + L.DamagePerLevel * (lv - 1), 1 - L.CooldownPerLevel * (lv - 1)
end

function Formulas.gadgetMults(rarity: string, level: number): (number, number)
	local rd, rc = Formulas.rarityMult(rarity)
	local ld, lc = Formulas.gadgetLevelMult(level)
	local L = Gadgets.Levels
	return math.min(rd * ld, L.MaxDamageMult), math.max(rc * lc, L.MinCooldownMult)
end

-- Cost to go from level to level + 1: (crumbs, parts), or nil at max.
function Formulas.gadgetLevelCost(level: number): (number?, number?)
	local nextLv = math.floor(level) + 1
	local L = Gadgets.Levels
	if nextLv < 2 or nextLv > L.MaxLevel then
		return nil, nil
	end
	return L.Crumbs[nextLv], L.Parts[nextLv]
end

function Formulas.nextRarity(rarity: string): string?
	local r = Gadgets.Rarity[rarity]
	if not r then
		return nil
	end
	return Gadgets.RarityOrder[r.order + 1]
end

------------------------------------------------------------------ Hollow (§3.7, §5)
-- 0.05 per other occupied Home den in the same district, max +0.20.
function Formulas.districtBonus(otherHomeDens: number): number
	return math.min(otherHomeDens * Constants.DISTRICT_BONUS_EACH, Constants.DISTRICT_BONUS_MAX)
end

function Formulas.round5(x: number): number
	return math.floor(x / 5 + 0.5) * 5
end

function Formulas.kitchenValue(inputValueSum: number, denLevel: number): number
	return Formulas.round5(Constants.KITCHEN_MULT * inputValueSum * (1 + 0.05 * denLevel))
end

-- Safe crack seconds: tier base + installed charms.
function Formulas.crackTime(safeTier: string, charms: { Green: boolean, Purple: boolean, Gold: boolean }): number
	local def = Safes[safeTier]
	local t = if def then def.crackTime else 20
	for color, on in charms :: any do
		local c = Charms[color]
		if on and c then
			t += c.crack
		end
	end
	return t
end

-- Nibble Picks needed on a den door: 1 + charms (max 7).
function Formulas.doorPicks(charms: { Green: boolean, Purple: boolean, Gold: boolean }): number
	local n = 1
	for color, on in charms :: any do
		local c = Charms[color]
		if on and c then
			n += c.picks
		end
	end
	return n
end

-- Raidable Crumb Sack from Loose Crumbs: 10 %, min 50, max 3,000, never more than the pile.
function Formulas.looseGrab(loose: number): number
	local amount = math.clamp(math.floor(loose * Constants.LOOSE_GRAB_FRACTION), Constants.LOOSE_GRAB_MIN, Constants.LOOSE_GRAB_MAX)
	return math.min(amount, math.floor(loose))
end

------------------------------------------------------------------ build caps (§4.3, §5.4)
function Formulas.buildItemCap(denLevel: number, hasBasement: boolean): number
	return math.min(60 + 10 * denLevel, Constants.BUILD_ITEM_MAX) + (if hasBasement then Constants.BUILD_BASEMENT_ITEMS else 0)
end

local function stepCap(steps: { { lv: number, n: number } }, denLevel: number): number
	local n = 0
	for _, s in steps do
		if denLevel >= s.lv then
			n = s.n
		end
	end
	return n
end

-- Max placed functional items of a category at this Den Level. nil = no category cap.
function Formulas.functionalCap(category: string, denLevel: number, hasBasement: boolean): number?
	if category == "Oven" then
		return stepCap(BuildItems.OvenCap, denLevel) + (if hasBasement then 1 else 0)
	elseif category == "Safe" then
		return stepCap(BuildItems.SafeCap, denLevel)
	elseif category == "Stash" then
		return stepCap(BuildItems.StashCap, denLevel)
	elseif category == "Trap" then
		return Formulas.trapSlots(denLevel)
	elseif category == "Shelf" then
		return math.ceil(Formulas.shelfCount(denLevel, hasBasement) / Constants.SHELF_SLOTS)
	end
	return nil
end

return Formulas
