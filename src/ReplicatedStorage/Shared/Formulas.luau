--!strict
-- Pure math shared by server and UI previews (SPEC §3.4, §4.3–§4.9, §6.1).
local Constants = require(script.Parent.Constants)
local Economy = require(script.Parent.Config.Economy)
local Power = require(script.Parent.Config.Power)
local Snacks = require(script.Parent.Config.Snacks)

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

function Formulas.walkSpeed(carryWeight: number, bagLevel: number): number
	local f = math.max(carryWeight, 0) / Formulas.carryBase(bagLevel)
	local speed = Constants.CRITTER_BASE_SPEED
		* (1 - Constants.LOAD_SLOW_TO_FULL * math.min(f, 1) - Constants.LOAD_SLOW_OVER * math.max(f - 1, 0))
	return math.max(speed, Constants.MIN_WALK_SPEED)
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

function Formulas.shelfValueSum(shelves: { string }): number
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

return Formulas
