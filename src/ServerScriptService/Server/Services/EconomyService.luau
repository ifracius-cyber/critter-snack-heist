--!strict
-- EconomyService: crumbs in/out, sell (M_stars, crew, friend, pass ladders, VIP, Power, FirstHaul +55),
-- Bag/Den upgrades, Hibernate, Gumdrop grants/spends (§8b), Power upgrades (§8c), unboosted MedianCritterRate.
-- crumbsEarned (leaderboards, Leftovers, milestones) only ever receives UNBOOSTED amounts (§8b).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local SeasonClock = require(Shared.SeasonClock)
local Economy = require(Shared.Config.Economy)
local Snacks = require(Shared.Config.Snacks)
local Power = require(Shared.Config.Power)
local GumdropShop = require(Shared.Config.GumdropShop)
local Cosmetics = require(Shared.Config.Cosmetics)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local TelemetryService = require(script.Parent.TelemetryService)

type Profile = Types.PlayerProfile
type SellEntry = { t: number, amount: number }
type Ledger = { day: number, bySource: { [string]: number } }

local EconomyService = {}

local DenChanged: Util.Signal<Player> = Util.signal()
EconomyService.DenChanged = DenChanged   -- den level / shelves changed: DenService rebuilds the plot

local sellLog: { [Player]: { SellEntry } } = {}
local lastSell: { [Player]: SellEntry } = {}
local lastAdDouble: { [Player]: number } = {}
local starPerkReady: { [Player]: boolean } = {}
local friendCache: { [Player]: { [number]: boolean } } = {}
local gumdropLedger: { [number]: Ledger } = {}
local medianRate = 0

local fail = RemoteGuard.fail
local okResult = RemoteGuard.ok

------------------------------------------------------------------ crumbs
-- Adds crumbs and notifies. earnedAmount = what counts toward crumbsEarned (unboosted); defaults to amount.
function EconomyService.addCrumbs(player: Player, amount: number, source: Types.PayoutSource, earnedAmount: number?): number
	local p = DataService.get(player)
	if not p then
		return 0
	end
	local n = math.floor(amount)
	if n ~= n or n <= 0 or n >= math.huge then
		return p.season.crumbs
	end
	p.season.crumbs += n
	local earned = math.floor(earnedAmount or n)
	if earned == earned and earned > 0 and earned < math.huge then
		p.season.crumbsEarned += earned
		DataService.markChanged(player, { "season", "crumbsEarned" })
	end
	DataService.markChanged(player, { "season", "crumbs" })
	local payout: Types.PayoutPayload = { source = source, amount = n, newBalance = p.season.crumbs }
	Remotes.event("NotifyPayout"):FireClient(player, payout)
	return p.season.crumbs
end

function EconomyService.spendCrumbs(player: Player, amount: number): boolean
	local p = DataService.get(player)
	local n = math.floor(amount)
	if not p or n ~= n or n < 0 or p.season.crumbs < n then
		return false
	end
	p.season.crumbs -= n
	DataService.markChanged(player, { "season", "crumbs" })
	return true
end

------------------------------------------------------------------ sell multipliers
local function isFriend(a: Player, b: Player): boolean
	local cache = friendCache[a]
	if not cache then
		cache = {}
		friendCache[a] = cache
	end
	local known = (cache :: { [number]: boolean })[b.UserId]
	if known ~= nil then
		return known
	end
	local ok, result = pcall(function(): boolean
		return a:IsFriendsWith(b.UserId)
	end)
	local value = ok and result == true
	if ok then
		(cache :: { [number]: boolean })[b.UserId] = value
	end
	return value
end

local function friendsInServer(player: Player): number
	local n = 0
	for _, other in Players:GetPlayers() do
		if other ~= player and isFriend(player, other) then
			n += 1
		end
	end
	return n
end

-- Everything except crew bonus (crew bonus is per pantry item, captured at extraction).
function EconomyService.sellMultiplier(player: Player, p: Profile): number
	local perm = p.permanent
	local vip = if ShopService.ownsPass(player, "GoldenWhiskerClub") then 1 + Economy.VipSellBonus else 1
	return Formulas.mStars(perm.snoozeStars)
		* ShopService.ladderTier(player, "CrumbMult")
		* vip
		* Formulas.powerSellMult(perm.power[perm.species] or 1)
		* (1 + Formulas.friendBonus(friendsInServer(player)))
end

local function recordSell(player: Player, unboosted: number, paid: number)
	local now = Util.now()
	local log = sellLog[player]
	if not log then
		log = {}
		sellLog[player] = log
	end
	table.insert(log :: { SellEntry }, { t = now, amount = unboosted })
	lastSell[player] = { t = now, amount = paid }
end

-- Auto-sell overflow (pantry full, shelves shrinking). Returns crumbs paid.
function EconomyService.sellOverflow(player: Player, snackIds: { string }): number
	local p = DataService.get(player)
	if not p or #snackIds == 0 then
		return 0
	end
	local base = 0
	for _, id in snackIds do
		local def = Snacks[id]
		if def then
			base += def.value
		end
	end
	local paid = math.floor(base * EconomyService.sellMultiplier(player, p))
	if paid > 0 then
		EconomyService.addCrumbs(player, paid, "Sell", base)
		Util.toast(player, "pantry_full_autosold", { count = #snackIds, crumbs = paid })
	end
	return paid
end

-- Called by SnackService on every extraction: Star Perk applies to the next snack sold.
function EconomyService.noteExtraction(player: Player)
	starPerkReady[player] = true
end

------------------------------------------------------------------ den normalization
-- Shelf/trap arrays always match the den level (and Burrow Basement). Extra shelf snacks go to the pantry,
-- or are auto-sold when it is full.
function EconomyService.normalizeDen(player: Player, p: Profile)
	local den = p.season.den
	local count = Formulas.shelfCount(den.denLevel, ShopService.ownsPass(player, "BurrowBasement"))
	local overflow: { string } = {}
	while #den.shelves > count do
		local id = table.remove(den.shelves)
		if id and id ~= "" then
			if #den.pantry < Constants.PANTRY_MAX then
				local item: Types.PantryItem = { snackId = id, crewBonus = 0 }
				table.insert(den.pantry, item)
			else
				table.insert(overflow, id)
			end
		end
	end
	while #den.shelves < count do
		table.insert(den.shelves, "")
	end
	local trapSlots = Formulas.trapSlots(den.denLevel)
	while #den.traps > trapSlots do
		table.remove(den.traps)
	end
	while #den.traps < trapSlots do
		table.insert(den.traps, "")
	end
	if #overflow > 0 then
		EconomyService.sellOverflow(player, overflow)
	end
	DataService.markChanged(player, { "season", "den" })
end

------------------------------------------------------------------ handlers
local function inHollow(player: Player): boolean
	local root = Util.getRoot(player)
	return root ~= nil and Util.inHollow(root.Position)
end

local function handleSell(player: Player, payload: Types.SellSnacksPayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	if Util.strAttr(player, "Role", "Critter") ~= "Critter" then
		return fail("WrongRole")
	end
	if Util.strAttr(player, "CritterState", "Safe") ~= "Safe" then
		return fail("WrongState")
	end
	if not Util.playerNearTagged(player, "SnackSwap", Constants.SELL_RANGE) then
		return fail("TooFar")
	end
	local pantry = p.season.den.pantry
	local indices: { number } = {}
	if payload.pantryIndices == nil then
		for i = 1, #pantry do
			table.insert(indices, i)
		end
	else
		local seen: { [number]: boolean } = {}
		for _, i in payload.pantryIndices do
			if i > #pantry or seen[i] then
				return fail("BadPayload")
			end
			seen[i] = true
			table.insert(indices, i)
		end
	end
	if #indices == 0 then
		local empty: Types.SellResult = { crumbs = 0, sold = 0, newBalance = p.season.crumbs }
		return okResult(empty)
	end

	local mult = EconomyService.sellMultiplier(player, p)
	local starPerk = starPerkReady[player] == true and (p.permanent.power[p.permanent.species] or 1) >= Power.StarPerkLevel
	local total = 0
	local unboosted = 0
	for n, i in indices do
		local item = pantry[i]
		local def = Snacks[item.snackId]
		local base = if def then def.value else 0
		local value = base * (1 + math.clamp(item.crewBonus, 0, Constants.CREW_BONUS_MAX)) * mult
		if n == 1 and starPerk then
			value *= 1 + Power.StarPerkBonus
		end
		total += value
		unboosted += base
	end
	starPerkReady[player] = nil

	table.sort(indices, function(a: number, b: number): boolean
		return a > b
	end)
	for _, i in indices do
		table.remove(pantry, i)
	end
	DataService.markChanged(player, { "season", "den", "pantry" })

	local paid = math.floor(total)
	local balance = p.season.crumbs
	if paid > 0 then
		balance = EconomyService.addCrumbs(player, paid, "Sell", unboosted)
	end
	recordSell(player, unboosted, paid)

	if not p.permanent.firstHaulPaid then
		p.permanent.firstHaulPaid = true
		DataService.markChanged(player, { "permanent", "firstHaulPaid" })
		balance = EconomyService.addCrumbs(player, Economy.FirstHaulBonus, "FirstHaul")
	end

	local result: Types.SellResult = { crumbs = paid, sold = #indices, newBalance = balance }
	return okResult(result)
end

local function handleUpgrade(player: Player, payload: Types.UpgradePayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	if not inHollow(player) then
		return fail("TooFar")
	end
	local den = p.season.den
	local kind = payload.kind
	local level = if kind == "Bag" then den.bagLevel else den.denLevel
	if level >= Formulas.maxLevel(kind) then
		return fail("MaxLevel")
	end
	local cost = Formulas.upgradeCost(kind, level + 1)
	if not EconomyService.spendCrumbs(player, cost) then
		return fail("NotEnoughCrumbs")
	end
	if kind == "Bag" then
		den.bagLevel += 1
		DataService.markChanged(player, { "season", "den", "bagLevel" })
	else
		den.denLevel += 1
		EconomyService.normalizeDen(player, p)
		DenChanged.fire(player)
	end
	local result: Types.UpgradeResult = {
		kind = kind,
		newLevel = if kind == "Bag" then den.bagLevel else den.denLevel,
		newBalance = p.season.crumbs,
	}
	return okResult(result)
end

local function handleHibernate(player: Player, _: boolean): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	local season = p.season
	local den = season.den
	if den.denLevel < Constants.HIBERNATE_DEN_LEVEL then
		return fail("Locked")
	end
	if Util.strAttr(player, "CritterState", "Safe") ~= "Safe" then
		return fail("WrongState")
	end
	if season.crumbs < Formulas.hibernateCost(season.hibernates) then
		return fail("NotEnoughCrumbs")
	end
	-- Shelves go to the pantry; overflow is auto-sold after the reset.
	local overflow: { string } = {}
	for i, id in den.shelves do
		if id ~= "" then
			if #den.pantry < Constants.PANTRY_MAX then
				local item: Types.PantryItem = { snackId = id, crewBonus = 0 }
				table.insert(den.pantry, item)
			else
				table.insert(overflow, id)
			end
			den.shelves[i] = ""
		end
	end
	season.hibernates += 1
	season.crumbs = Constants.HIBERNATE_CRUMBS_AFTER
	den.bagLevel = 0
	den.denLevel = 0
	p.permanent.snoozeStars += 1
	p.permanent.shinyCaps += Economy.HibernateCaps
	EconomyService.normalizeDen(player, p)
	if #overflow > 0 then
		EconomyService.sellOverflow(player, overflow)
	end
	DataService.markChanged(player, { "season" })
	DataService.markChanged(player, { "permanent" })
	DenChanged.fire(player)
	local root = Util.getRoot(player)
	if root then
		Util.effect("hibernate", root.Position, player.UserId)
	end
	local result: Types.HibernateResult = { snoozeStars = p.permanent.snoozeStars, shinyCaps = p.permanent.shinyCaps }
	return okResult(result)
end

------------------------------------------------------------------ Gumdrops (§8b)
-- Every free Gumdrop grant goes through here: per-source daily cap + analytics event.
function EconomyService:GrantGumdrops(player: Player, amount: number, source: string): number
	local p = DataService.get(player)
	if not p then
		return 0
	end
	local n = math.floor(amount)
	if n ~= n or n <= 0 or n >= math.huge then
		return 0
	end
	local day = math.floor(SeasonClock.unixNow() / 86400)
	local ledger = gumdropLedger[player.UserId]
	if not ledger or ledger.day ~= day then
		ledger = { day = day, bySource = {} }
		gumdropLedger[player.UserId] = ledger
	end
	local l = ledger :: Ledger
	local used = l.bySource[source] or 0
	local cap = Economy.GumdropDailyCaps[source]
	if cap then
		n = math.min(n, cap - used)
	end
	if n <= 0 then
		return 0
	end
	l.bySource[source] = used + n
	p.permanent.gumdrops += n
	DataService.markChanged(player, { "permanent", "gumdrops" })
	TelemetryService.log("GumdropGrant", { userId = player.UserId, source = source, amount = n })
	Util.toast(player, "gumdrops_earned", { amount = n, source = source })
	return n
end

local function spendResult(ok: boolean, p: Profile?, reason: string?): Types.SpendGumdropsResult
	return { ok = ok, newGumdrops = if p then p.permanent.gumdrops else 0, reason = reason }
end

local function handleSpendGumdrops(player: Player, payload: Types.SpendGumdropsPayload): any
	local p = DataService.get(player)
	if not p then
		return spendResult(false, nil, "DataNotLoaded")
	end
	local sku = GumdropShop.Skus[payload.sku]
	if not sku then
		return spendResult(false, p, "Unavailable")
	end
	local perm = p.permanent
	if sku.kind == "Cosmetic" then
		local itemId = sku.itemId
		if not itemId or not Cosmetics.Items[itemId] then
			return spendResult(false, p, "Unavailable")
		end
		if perm.cosmetics[itemId] then
			return spendResult(false, p, "AlreadyOwned")
		end
	end
	if perm.gumdrops < sku.gumdrops then
		return spendResult(false, p, "NotEnoughGumdrops")
	end
	perm.gumdrops -= sku.gumdrops
	DataService.markChanged(player, { "permanent", "gumdrops" })
	if sku.kind == "CrumbBoost" then
		local crumbs = Formulas.crumbBoost(sku.gumdrops, p.season.den.denLevel)
		EconomyService.addCrumbs(player, crumbs, "Purchase", 0)   -- bought crumbs never count as earned
	elseif sku.kind == "SnackRush" then
		ShopService.addSnackRush(sku.seconds or 600, player.UserId)
	elseif sku.kind == "Cosmetic" and sku.itemId then
		perm.cosmetics[sku.itemId] = true
		DataService.markChanged(player, { "permanent", "cosmetics" })
	end
	TelemetryService.log("GumdropSpend", { userId = player.UserId, sku = payload.sku, amount = sku.gumdrops })
	return spendResult(true, p, nil)
end

------------------------------------------------------------------ Power (§8c)
local function handleUpgradePower(player: Player, payload: Types.UpgradePowerPayload): any
	local p = DataService.get(player)
	local function result(ok: boolean, level: number, reason: string?): Types.UpgradePowerResult
		return {
			ok = ok,
			newLevel = level,
			pawXp = if p then p.permanent.pawXp else 0,
			gumdrops = if p then p.permanent.gumdrops else 0,
			reason = reason,
		}
	end
	if not p then
		return result(false, 0, "DataNotLoaded")
	end
	local perm = p.permanent
	local isRanger = payload.target == "Ranger"
	local level = if isRanger then perm.rangerBadge else (perm.power[payload.target] or 1)
	local xpCost, gumCost = Formulas.powerUpgradeCost(level)
	if not xpCost or not gumCost then
		return result(false, level, "MaxLevel")
	end
	if perm.pawXp < xpCost then
		return result(false, level, "NotEnoughPawXp")
	end
	if perm.gumdrops < gumCost then
		return result(false, level, "NotEnoughGumdrops")
	end
	perm.pawXp -= xpCost
	perm.gumdrops -= gumCost
	level += 1
	if isRanger then
		perm.rangerBadge = level
	else
		perm.power[payload.target] = level
	end
	DataService.markChanged(player, { "permanent", "pawXp" })
	DataService.markChanged(player, { "permanent", "gumdrops" })
	DataService.markChanged(player, { "permanent", if isRanger then "rangerBadge" else "power" })
	TelemetryService.log("PowerUpgrade", { userId = player.UserId, target = payload.target, level = level })
	return result(true, level, nil)
end

------------------------------------------------------------------ Ranger median (§4.7)
function EconomyService.medianCritterRate(): number
	return medianRate
end

local function recomputeMedian()
	local now = Util.now()
	local rates: { number } = {}
	for _, player in Players:GetPlayers() do
		if Util.strAttr(player, "Role", "Critter") == "Critter" and DataService.isLoaded(player) then
			local log = sellLog[player]
			local sum = 0
			if log then
				local i = 1
				while i <= #log do
					if now - log[i].t > Constants.MEDIAN_WINDOW then
						table.remove(log, i)
					else
						sum += log[i].amount
						i += 1
					end
				end
			end
			table.insert(rates, sum / (Constants.MEDIAN_WINDOW / 60))
		end
	end
	if #rates == 0 then
		medianRate = 0
		return
	end
	table.sort(rates)
	local mid = #rates // 2
	medianRate = if #rates % 2 == 1 then rates[mid + 1] else (rates[mid] + rates[mid + 1]) / 2
end

------------------------------------------------------------------ lifecycle
local SPECIES_AND_RANGER = { "Raccoon", "Possum", "Squirrel", "Hedgehog", "Ranger" }

function EconomyService.init()
	ShopService.adDoubleHaulAmount = function(player: Player): number
		local last = lastSell[player]
		local now = Util.now()
		if not last or now - last.t > Economy.AdDoubleWindow then
			return 0
		end
		if now - (lastAdDouble[player] or -math.huge) < Economy.AdDoubleCooldown then
			return 0
		end
		lastAdDouble[player] = now
		return math.min(last.amount, Economy.AdDoubleMax)
	end

	RemoteGuard.onInvoke("RequestSellSnacks", function(v: any): Types.SellSnacksPayload?
		if type(v) ~= "table" then
			return nil
		end
		if v.pantryIndices == nil then
			return { pantryIndices = nil }
		end
		if type(v.pantryIndices) ~= "table" then
			return nil
		end
		local list: { number } = {}
		for _, raw in v.pantryIndices do
			local i = RemoteGuard.V.int(raw, 1, Constants.PANTRY_MAX)
			if not i or #list >= Constants.MAX_ARRAY then
				return nil
			end
			table.insert(list, i)
		end
		return { pantryIndices = list }
	end, handleSell)

	RemoteGuard.onInvoke("RequestUpgrade", function(v: any): Types.UpgradePayload?
		if type(v) ~= "table" then
			return nil
		end
		local kind = RemoteGuard.V.enum(v.kind, { "Bag", "Den" })
		if not kind then
			return nil
		end
		return { kind = kind :: any }
	end, handleUpgrade)

	RemoteGuard.onInvoke("RequestHibernate", RemoteGuard.V.empty, handleHibernate)

	RemoteGuard.onInvoke("RequestSpendGumdrops", function(v: any): Types.SpendGumdropsPayload?
		if type(v) ~= "table" then
			return nil
		end
		local sku = RemoteGuard.V.str(v.sku)
		if not sku then
			return nil
		end
		return { sku = sku }
	end, handleSpendGumdrops)

	RemoteGuard.onInvoke("RequestUpgradePower", function(v: any): Types.UpgradePowerPayload?
		if type(v) ~= "table" then
			return nil
		end
		local target = RemoteGuard.V.enum(v.target, SPECIES_AND_RANGER)
		if not target then
			return nil
		end
		return { target = target :: any }
	end, handleUpgradePower)

	Players.PlayerRemoving:Connect(function(player: Player)
		sellLog[player] = nil
		lastSell[player] = nil
		lastAdDouble[player] = nil
		starPerkReady[player] = nil
		friendCache[player] = nil
		for _, cache in friendCache do
			cache[player.UserId] = nil
		end
	end)
end

function EconomyService.start()
	task.spawn(function()
		while true do
			recomputeMedian()
			task.wait(15)
		end
	end)
end

return EconomyService
