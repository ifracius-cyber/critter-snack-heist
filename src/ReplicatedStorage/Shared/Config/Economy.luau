--!strict
-- Economy tuning (SPEC §4). Cost tables are the SPEC §4.3 table; levels past the table use the curve.

local TierValue: { [string]: number } = { Common = 10, Rare = 45, Epic = 200, Legendary = 1000 }
local TierWeight: { [string]: number } = { Common = 1, Rare = 2, Epic = 4, Legendary = 8 }

export type Milestone = { id: string, crumbsEarned: number, caps: number, gumdrops: number }

-- Q3 default: milestones are thousands of (unboosted) crumbs earned this Season.
-- Caps amounts are not in SPEC yet (placeholder); Gumdrops 5/10/15 come from SPEC §4.9.
local SeasonMilestones: { Milestone } = {
	{ id = "10", crumbsEarned = 10000, caps = 10, gumdrops = 5 },
	{ id = "25", crumbsEarned = 25000, caps = 15, gumdrops = 10 },
	{ id = "50", crumbsEarned = 50000, caps = 25, gumdrops = 15 },
}

-- Per-source daily caps for free Gumdrop grants (EconomyService:GrantGumdrops). Unlisted source = no cap.
local GumdropDailyCaps: { [string]: number } = {
	DailyLogin = 5, VipDaily = 15, DenClubDaily = 25, WeeklyQuest = 25,
	SeasonMilestone = 30, SnackBook = 150, RangerRank = 50, SnackPass = 750,
}

local Economy = {
	TierValue = TierValue,
	TierWeight = TierWeight,

	BagCostTable = { 100, 160, 260, 410, 660, 1050, 1680, 2680, 4290, 6870 },
	DenCostTable = { 250, 440, 770, 1340, 2340, 4100, 7180, 12570, 21990, 38480 },
	BagCostBase = 100, BagCostGrowth = 1.6,
	DenCostBase = 250, DenCostGrowth = 1.75,
	MaxBagLevel = 25, MaxDenLevel = 12,

	FirstHaulBonus = 55,
	VipSellBonus = 0.10,             -- Golden Whisker Club
	HibernateCaps = 25,

	CrumbBoostRate = 6, CrumbBoostDenFactor = 0.5,   -- crumbs = gumdrops * 6 * (1 + 0.5 * DenLv)

	HeistXpMin = 20, HeistXpMax = 60, HeistXpValueDivisor = 25,
	CatchPawXp = 15, RangerXpPerCatch = 10,

	RangerBaseSalary = 40, RangerDenFactor = 0.1, RangerRankBonus = 0.05,
	BountyBase = 25, BountyValueFactor = 0.5, BountyStreakStep = 0.1, BountyStreakMax = 1.5,

	SnackRushSpawnMult = 1.5, SnackRushSalaryMult = 1.5,

	AdDoubleMax = 2000, AdDoubleWindow = 120, AdDoubleCooldown = 600,   -- Q7 defaults

	SeasonMilestones = SeasonMilestones,
	GumdropDailyCaps = GumdropDailyCaps,
}

return Economy
