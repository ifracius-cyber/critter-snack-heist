--!strict
-- EconomyService (SPEC v0.4 §3.7, §4): Pocket vs Banked crumbs, venues (Snack Swap carts, Crate Dock, Hollow
-- Market), sell multipliers (Heat, M_stars, crew, friend, ladders, VIP, Power, district), Bag/Den upgrades,
-- Hibernate, Gumdrop grants/spends (§8b), Power upgrades (§8c), unboosted MedianCritterRate.
-- Banked = Loose Crumbs + Safe Crumbs. Income auto-stashes into Safes up to capacity, rest goes Loose.
-- Spending takes Loose first, then Safes. season.crumbs is the derived Banked total (DataService.recomputeBanked).
-- crumbsEarned only ever receives UNBOOSTED amounts.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local SeasonClock = require(Shared.SeasonClock)
local Economy = require(Shared.Config.Economy)
local Snacks = require(Shared.Config.Snacks)
local Ingredients = require(Shared.Config.Ingredients)
local Safes = require(Shared.Config.Safes)
local Power = require(Shared.Config.Power)
local GumdropShop = require(Shared.Config.GumdropShop)
local Cosmetics = require(Shared.Config.Cosmetics)
local SellStations = require(Shared.Config.SellStations)   -- C9
local Heists = require(Shared.Config.Heists)               -- C11 loot values
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local TelemetryService = require(script.Parent.TelemetryService)

type Profile = Types.PlayerProfile
type SellEntry = { t: number, amount: number }
type Ledger = { day: number, bySource: { [string]: number } }
export type CarriedEntry = { uid: string, item: Types.PickupItem }
export type CarryHooks = {
	list: (Player) -> { CarriedEntry },
	remove: (Player, { string }) -> (),
	heatPts: (Player) -> number,
	crewBonus: (Player) -> number,
}

local EconomyService = {}

local DenChanged: Util.Signal<Player> = Util.signal()
EconomyService.DenChanged = DenChanged   -- den level / shelves changed: DenService rebuilds the plot

-- Filled by PickupService / HeatService (higher layers) during init.
local carryHooks: CarryHooks = {
	list = function(_player: Player): { CarriedEntry }
		return {}
	end,
	remove = function(_player: Player, _uids: { string }) end,
	heatPts = function(_player: Player): number
		return 0
	end,
	crewBonus = function(_player: Player): number
		return 0
	end,
}
EconomyService.carryHooks = carryHooks
-- Filled by DenService: district bonus (0..0.20) for the player's den.
EconomyService.districtBonusOf = function(_player: Player): number
	return 0
end
-- C11: set by HeistEventService. Called after a Crumbton sale that included heist loot (Config/Heists.isLoot).
EconomyService.onCitySold = function(_player: Player, _heistItems: { Types.PickupItem }, _heistCrumbs: number) end
-- C13: set by SpinService. Called after any Sell Station sale with the unboosted value sold (spin ticket progress,
-- same rule as tunnel banking).
EconomyService.onStationSold = function(_player: Player, _value: number) end

local sellLog: { [Player]: { SellEntry } } = {}
local lastMarketSell: { [Player]: SellEntry } = {}
local lastAdDouble: { [Player]: number } = {}
local starPerkReady: { [Player]: boolean } = {}
local friendCache: { [Player]: { [number]: boolean } } = {}
local gumdropLedger: { [number]: Ledger } = {}
local medianRate = 0

local fail = RemoteGuard.fail
local okResult = RemoteGuard.ok

local function payout(player: Player, source: Types.PayoutSource, amount: number, newBalance: number, wallet: Types.Wallet)
	local msg: Types.PayoutPayload = { source = source, amount = amount, newBalance = newBalance, wallet = wallet }
	Util.fireClient(Remotes.event("NotifyPayout"), player, msg)
end

local function validAmount(amount: number): number?
	local n = math.floor(amount)
	if n ~= n or n <= 0 or n >= math.huge then
		return nil
	end
	return n
end

local function countEarned(player: Player, p: Profile, earned: number?)
	local e = math.floor(earned or 0)
	if e == e and e > 0 and e < math.huge then
		p.season.crumbsEarned += e
		DataService.markChanged(player, { "season", "crumbsEarned" })
	end
end

------------------------------------------------------------------ Banked crumbs
-- Puts `n` crumbs into the Banked wallet: Safes first (auto-stash, up to capacity), rest Loose.
local function depositBanked(p: Profile, n: number)
	local remaining = n
	local pids: { string } = {}
	for pid in p.season.safes do
		table.insert(pids, pid)
	end
	table.sort(pids)
	for _, pid in pids do
		if remaining <= 0 then
			break
		end
		local safe = p.season.safes[pid]
		local def = Safes[safe.tier]
		if def and (p.season.denGear[def.itemId] or 0) > 0 then
			local room = math.max(def.capacity - safe.crumbs, 0)
			local put = math.min(room, remaining)
			safe.crumbs += put
			remaining -= put
		end
	end
	p.season.looseCrumbs += remaining
end

-- Adds Banked crumbs and notifies. earnedAmount = what counts toward crumbsEarned (unboosted); defaults to amount.
function EconomyService.addBanked(player: Player, amount: number, source: Types.PayoutSource, earnedAmount: number?): number
	local p = DataService.get(player)
	if not p then
		return 0
	end
	local n = validAmount(amount)
	if not n then
		return p.season.crumbs
	end
	depositBanked(p, n)
	DataService.recomputeBanked(player, p)
	countEarned(player, p, earnedAmount or n)
	payout(player, source, n, p.season.crumbs, "Banked")
	return p.season.crumbs
end
EconomyService.addCrumbs = EconomyService.addBanked   -- v1 name (Ranger pay, den jar, raids)

-- Loose first, then Safes. Never goes below zero.
function EconomyService.spendBanked(player: Player, amount: number): boolean
	local p = DataService.get(player)
	local n = math.floor(amount)
	if not p or n ~= n or n < 0 or p.season.crumbs < n then
		return false
	end
	local fromLoose = math.min(p.season.looseCrumbs, n)
	p.season.looseCrumbs -= fromLoose
	local remaining = n - fromLoose
	if remaining > 0 then
		local pids: { string } = {}
		for pid in p.season.safes do
			table.insert(pids, pid)
		end
		table.sort(pids)
		for _, pid in pids do
			local safe = p.season.safes[pid]
			local take = math.min(safe.crumbs, remaining)
			safe.crumbs -= take
			remaining -= take
			if remaining <= 0 then
				break
			end
		end
	end
	DataService.recomputeBanked(player, p)
	return true
end
EconomyService.spendCrumbs = EconomyService.spendBanked

-- Removes up to `amount` Loose Crumbs (raids). Returns how many were removed.
function EconomyService.takeLoose(player: Player?, p: Profile, amount: number): number
	local n = math.clamp(math.floor(amount), 0, math.floor(p.season.looseCrumbs))
	p.season.looseCrumbs -= n
	DataService.recomputeBanked(player, p)
	return n
end

------------------------------------------------------------------ Pocket crumbs (city only, at risk)
function EconomyService.addPocket(player: Player, amount: number, source: Types.PayoutSource, earnedAmount: number?): number
	local p = DataService.get(player)
	if not p then
		return 0
	end
	local n = validAmount(amount)
	if not n then
		return p.carry.pocketCrumbs
	end
	p.carry.pocketCrumbs += n
	DataService.markChanged(player, { "carry", "pocketCrumbs" })
	Util.setAttr(player, "PocketCrumbs", p.carry.pocketCrumbs)
	countEarned(player, p, earnedAmount or n)
	payout(player, source, n, p.carry.pocketCrumbs, "Pocket")
	return p.carry.pocketCrumbs
end

-- Empties the Pocket (arrest = returned, KO = dropped as a CrumbPouch, tunnel = banked). Returns the amount.
function EconomyService.takePocket(player: Player): number
	local p = DataService.get(player)
	if not p then
		return 0
	end
	local n = math.max(math.floor(p.carry.pocketCrumbs), 0)
	p.carry.pocketCrumbs = 0
	DataService.markChanged(player, { "carry", "pocketCrumbs" })
	Util.setAttr(player, "PocketCrumbs", 0)
	return n
end

------------------------------------------------------------------ item values
function EconomyService.itemValue(kind: string, itemId: string, contents: { string }?, value: number?): number
	if value and value > 0 then
		return value
	end
	if kind == "Snack" then
		local def = Snacks[itemId]
		return if def then def.value else 0
	elseif kind == "Ingredient" then
		local def = Ingredients.Ingredients[itemId]
		return if def then def.value else 0
	elseif kind == "Crate" then
		local sum = 0
		for _, id in contents or {} do
			local def = Snacks[id]
			sum += if def then def.value else 0
		end
		return sum
	end
	return 0
end

function EconomyService.pantryValue(item: Types.PantryItem): number
	return EconomyService.itemValue(item.kind, item.itemId, item.contents, item.value)
end

------------------------------------------------------------------ sell multipliers
local function isFriend(a: Player, b: Player): boolean
	if Actor.isBot(a) or Actor.isBot(b) then
		return false
	end
	local cache = friendCache[a]
	if not cache then
		cache = {}
		friendCache[a] = cache
	end
	local c = cache :: { [number]: boolean }
	local known = c[b.UserId]
	if known ~= nil then
		return known
	end
	local ok, result = pcall(function(): boolean
		return a:IsFriendsWith(b.UserId)
	end)
	local value = ok and result == true
	if ok then
		c[b.UserId] = value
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

-- M_stars x CrumbMult x VIP x Power x (1 + friend). Heat, crew and district are applied per venue.
function EconomyService.sellMultiplier(player: Player, p: Profile): number
	local perm = p.permanent
	local vip = if ShopService.ownsPass(player, "GoldenWhiskerClub") then 1 + Economy.VipSellBonus else 1
	return Formulas.mStars(perm.snoozeStars)
		* ShopService.ladderTier(player, "CrumbMult")
		* vip
		* Formulas.powerSellMult(perm.power[perm.species] or 1)
		* (1 + Formulas.friendBonus(friendsInServer(player)))
end

local function recordSell(player: Player, unboosted: number)
	local log = sellLog[player]
	if not log then
		log = {}
		sellLog[player] = log
	end
	table.insert(log :: { SellEntry }, { t = Util.now(), amount = unboosted })
end

-- Auto-sell overflow at the Hollow Market rate (pantry full). Returns crumbs paid (Banked).
function EconomyService.sellOverflow(player: Player, items: { Types.PantryItem }): number
	local p = DataService.get(player)
	if not p or #items == 0 then
		return 0
	end
	local base = 0
	for _, item in items do
		base += EconomyService.pantryValue(item)
	end
	local paid = math.floor(base * EconomyService.sellMultiplier(player, p) * (1 + EconomyService.districtBonusOf(player)))
	if paid > 0 then
		EconomyService.addBanked(player, paid, "Sell", base)
		Util.toast(player, "pantry_full_autosold", { count = #items, crumbs = paid })
	end
	return paid
end

-- Adds to the pantry, auto-selling what doesn't fit.
function EconomyService.addToPantry(player: Player, p: Profile, items: { Types.PantryItem })
	local overflow: { Types.PantryItem } = {}
	for _, item in items do
		if #p.season.den.pantry < Constants.PANTRY_MAX then
			table.insert(p.season.den.pantry, item)
		else
			table.insert(overflow, item)
		end
	end
	DataService.markChanged(player, { "season", "den", "pantry" })
	if #overflow > 0 then
		EconomyService.sellOverflow(player, overflow)
	end
end

-- Called on every tunnel banking: Star Perk applies to the next snack sold.
function EconomyService.noteExtraction(player: Player)
	starPerkReady[player] = true
end

------------------------------------------------------------------ den normalization
-- Displayed snacks never exceed shelfCount(DenLv); extras go to the pantry (overflow auto-sold).
function EconomyService.normalizeDen(player: Player, p: Profile)
	local den = p.season.den
	local cap = Formulas.shelfCount(den.denLevel, ShopService.ownsPass(player, "BurrowBasement"))
	local keys: { string } = {}
	for key in den.shelves do
		table.insert(keys, key)
	end
	table.sort(keys)
	local extra: { Types.PantryItem } = {}
	for i = cap + 1, #keys do
		local key = keys[i]
		table.insert(extra, { kind = "Snack", itemId = den.shelves[key], crewBonus = 0 })
		den.shelves[key] = nil
	end
	if #extra > 0 then
		EconomyService.addToPantry(player, p, extra)
	end
	DataService.markChanged(player, { "season", "den" })
end

------------------------------------------------------------------ selling (§3.7)
local function sellCity(player: Player, p: Profile, venue: Types.SellVenue, indices: { number }?): any
	if not Util.isCity((Util.getRoot(player) :: BasePart).Position) then
		return fail("WrongState")
	end
	if Util.team(player) ~= "Bandit" then
		return fail("WrongTeam")
	end
	if Util.strAttr(player, "RideId", "") ~= "" then
		return fail("WrongState")
	end
	-- C9: Sell Stations are the player venue; the old carts / Crate Dock are parked for humans (flag), bots keep them.
	local station = venue == "SellStation"
	if station and not SellStations.Enabled then
		return fail("Locked")
	end
	if not station then
		local legacyOk = if Actor.isBot(player) then SellStations.LegacyCartsForBots else SellStations.LegacyCartsForPlayers
		if not legacyOk then
			return fail("Locked")
		end
	end
	local tag = if station then "SellStation" elseif venue == "SnackSwapCart" then "SnackSwapCart" else "CrateDock"
	if not Util.playerNearTagged(player, tag, Constants.SELL_RANGE) then
		return fail("TooFar")
	end
	local wantKind = if venue == "SnackSwapCart" then "Snack" else "Crate"
	local function wanted(kind: string): boolean
		if station then
			return SellStations.Kinds[kind] == true
		end
		return kind == wantKind
	end
	local carried = carryHooks.list(player)
	local chosen: { CarriedEntry } = {}
	if indices then
		for _, i in indices do
			local e = carried[i]
			if not e or not wanted(e.item.kind) or table.find(chosen, e) then
				return fail("BadPayload")
			end
			table.insert(chosen, e)
		end
	else
		for _, e in carried do
			if wanted(e.item.kind) then
				table.insert(chosen, e)
			end
		end
	end
	if #chosen == 0 then
		local empty: Types.SellResult = { crumbs = 0, sold = 0, newBalance = p.carry.pocketCrumbs, wallet = "Pocket" }
		return okResult(empty)
	end
	local mult = EconomyService.sellMultiplier(player, p) * Formulas.heatSellMult(carryHooks.heatPts(player))
	local crew = carryHooks.crewBonus(player)
	local venueMult = if venue == "CrateDock" then Constants.CRATE_DOCK_MULT else 1
	local starPerk = starPerkReady[player] == true and (p.permanent.power[p.permanent.species] or 1) >= Power.StarPerkLevel
	local total, unboosted = 0, 0
	local heistTotal = 0
	local heistItems: { Types.PickupItem } = {}
	local uids: { string } = {}
	for n, e in chosen do
		local loot = Heists.isLoot(e.item.itemId)
		-- C11 heist loot carries its own value (no Snacks def); everything else is priced from config as before.
		local base = EconomyService.itemValue(e.item.kind, e.item.itemId, e.item.crateContents, if loot then e.item.value else nil)
		local kindMult = venueMult
		local crewMult = if venue == "SnackSwapCart" then 1 + crew else 1
		if station then
			kindMult = if e.item.kind == "Crate" then SellStations.CrateMult else 1
			crewMult = if e.item.kind == "Snack" and SellStations.CrewBonusOnSnacks then 1 + crew else 1
		end
		local value = base * kindMult * mult * crewMult * (if loot then Heists.SellBonus else 1)
		if n == 1 and starPerk then
			value *= 1 + Power.StarPerkBonus
		end
		total += value
		unboosted += base
		if loot then
			heistTotal += value
			table.insert(heistItems, e.item)
		end
		table.insert(uids, e.uid)
	end
	starPerkReady[player] = nil
	carryHooks.remove(player, uids)
	if #heistItems > 0 then
		task.spawn(EconomyService.onCitySold, player, heistItems, math.floor(heistTotal))
	end
	local paid = math.floor(total)
	local balance = p.carry.pocketCrumbs
	if paid > 0 then
		balance = EconomyService.addPocket(player, paid, "Sell", unboosted)
	end
	recordSell(player, unboosted)
	if station and unboosted > 0 then
		task.spawn(EconomyService.onStationSold, player, unboosted)
	end
	if not p.permanent.firstHaulPaid then
		p.permanent.firstHaulPaid = true
		-- TODO(TutorialService): the tutorial end unlocks the den; until it exists the first cart sale does.
		p.permanent.denUnlocked = true
		DataService.markChanged(player, { "permanent", "firstHaulPaid" })
		DataService.markChanged(player, { "permanent", "denUnlocked" })
		balance = EconomyService.addPocket(player, Economy.FirstHaulBonus, "FirstHaul")
	end
	local result: Types.SellResult = { crumbs = paid, sold = #chosen, newBalance = balance, wallet = "Pocket" }
	return okResult(result)
end

local function sellMarket(player: Player, p: Profile, indices: { number }?): any
	local root = Util.getRoot(player)
	if not root or not Util.isHollow(root.Position) then
		return fail("WrongState")
	end
	if not Util.playerNearTagged(player, "HollowMarket", Constants.SELL_RANGE) then
		return fail("TooFar")
	end
	local pantry = p.season.den.pantry
	local list: { number } = {}
	if indices then
		for _, i in indices do
			if i > #pantry then
				return fail("BadPayload")
			end
			table.insert(list, i)
		end
	else
		for i = 1, #pantry do
			table.insert(list, i)
		end
	end
	if #list == 0 then
		local empty: Types.SellResult = { crumbs = 0, sold = 0, newBalance = p.season.crumbs, wallet = "Banked" }
		return okResult(empty)
	end
	local mult = EconomyService.sellMultiplier(player, p) * (1 + EconomyService.districtBonusOf(player))
	local starPerk = starPerkReady[player] == true and (p.permanent.power[p.permanent.species] or 1) >= Power.StarPerkLevel
	local total, unboosted = 0, 0
	for n, i in list do
		local item = pantry[i]
		local base = EconomyService.pantryValue(item)
		local value = base * (1 + math.clamp(item.crewBonus, 0, Constants.CREW_BONUS_MAX)) * mult
		if n == 1 and starPerk then
			value *= 1 + Power.StarPerkBonus
		end
		total += value
		unboosted += base
	end
	starPerkReady[player] = nil
	table.sort(list, function(a: number, b: number): boolean
		return a > b
	end)
	for _, i in list do
		table.remove(pantry, i)
	end
	DataService.markChanged(player, { "season", "den", "pantry" })
	local paid = math.floor(total)
	local balance = p.season.crumbs
	if paid > 0 then
		balance = EconomyService.addBanked(player, paid, "Sell", unboosted)
	end
	recordSell(player, unboosted)
	lastMarketSell[player] = { t = Util.now(), amount = paid }   -- "Double this haul" is Market-only
	local result: Types.SellResult = { crumbs = paid, sold = #list, newBalance = balance, wallet = "Banked" }
	return okResult(result)
end

local function handleSell(player: Player, payload: Types.SellSnacksPayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	if not Util.getRoot(player) then
		return fail("WrongState")
	end
	local state = Util.strAttr(player, "CritterState", "Free")
	if state == "KO" or state == "InPen" or state == "Traveling" or state == "Bubbled" or state == "Hidden" then
		return fail("WrongState")
	end
	if payload.venue == "HollowMarket" then
		return sellMarket(player, p, payload.indices)
	end
	return sellCity(player, p, payload.venue, payload.indices)
end

------------------------------------------------------------------ upgrades / hibernate
local function inHollow(player: Player): boolean
	local root = Util.getRoot(player)
	return root ~= nil and Util.isHollow(root.Position)
end

local function handleUpgrade(player: Player, payload: Types.UpgradePayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	-- BotAway: an AI bot on its off-map den trip (split-place servers, BotService) upgrades from "home".
	if not inHollow(player) and not (Actor.isBot(player) and Util.boolAttr(player, "BotAway", false)) then
		return fail("TooFar")
	end
	local den = p.season.den
	local kind = payload.kind
	local level = if kind == "Bag" then den.bagLevel else den.denLevel
	if level >= Formulas.maxLevel(kind) then
		return fail("MaxLevel")
	end
	local cost = Formulas.upgradeCost(kind, level + 1)
	if not EconomyService.spendBanked(player, cost) then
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

-- Hibernate (§4.5): Crumbs -> 150 (Loose; Safe crumbs cleared), Bag/Den 0, displayed snacks -> Pantry.
-- Rides, gadgets, safes, charms and furniture survive.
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
	if not inHollow(player) then
		return fail("WrongState")
	end
	if season.crumbs < Formulas.hibernateCost(season.hibernates) then
		return fail("NotEnoughCrumbs")
	end
	local moved: { Types.PantryItem } = {}
	for key, id in den.shelves do
		table.insert(moved, { kind = "Snack", itemId = id, crewBonus = 0 })
		den.shelves[key] = nil
	end
	season.hibernates += 1
	season.looseCrumbs = Constants.HIBERNATE_CRUMBS_AFTER
	for _, safe in season.safes do
		safe.crumbs = 0
	end
	DataService.recomputeBanked(player, p)
	den.bagLevel = 0
	den.denLevel = 0
	p.permanent.snoozeStars += 1
	p.permanent.shinyCaps += Economy.HibernateCaps
	EconomyService.addToPantry(player, p, moved)
	EconomyService.normalizeDen(player, p)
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

function EconomyService.spendGumdrops(player: Player, amount: number): boolean
	local p = DataService.get(player)
	local n = math.floor(amount)
	if not p or n ~= n or n < 0 or p.permanent.gumdrops < n then
		return false
	end
	p.permanent.gumdrops -= n
	DataService.markChanged(player, { "permanent", "gumdrops" })
	return true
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
		EconomyService.addBanked(player, crumbs, "Purchase", 0)   -- bought crumbs never count as earned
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
	for _, player in Actor.all() do   -- bots earn through the same sells, so they count toward the median
		if Util.team(player) ~= "Ranger" and DataService.isLoaded(player) then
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
local SPECIES_AND_RANGER = { "Squirrel", "Raccoon", "Hamster", "RedPanda", "Ranger" }
local VENUES = { "SnackSwapCart", "CrateDock", "HollowMarket", "SellStation" }   -- C9 SellStation

------------------------------------------------------------------ C9 Sell Station prompts (Crumbton)
-- Each SellStation marker (invisible part) gets a server-created "Sell" ProximityPrompt. Triggered = the same
-- server path as RequestSellSnacks {venue = "SellStation"} (all carried snacks / crates / heist loot), with a small
-- per-player cooldown. Feedback goes out as toasts (ToastController codes station_*).
local stationCooldown: { [Player]: number } = {}

local function stationAnchor(inst: Instance): BasePart?
	if inst:IsA("BasePart") then
		return inst
	end
	if inst:IsA("Model") then
		local primary = inst.PrimaryPart
		if primary then
			return primary
		end
		return inst:FindFirstChildWhichIsA("BasePart", true)
	end
	return nil
end

local function onStationTriggered(player: Player)
	local now = Util.now()
	if now < (stationCooldown[player] or 0) then
		return
	end
	stationCooldown[player] = now + SellStations.PromptCooldown
	local res = handleSell(player, { venue = "SellStation", indices = nil })
	if type(res) ~= "table" then
		return
	end
	if res.ok then
		local data = res.data
		if type(data) == "table" and (tonumber(data.sold) or 0) > 0 then
			Util.toast(player, "station_sold", { count = tonumber(data.sold) or 0, crumbs = tonumber(data.crumbs) or 0 })
		else
			Util.toast(player, "station_nothing")
		end
	else
		local err = tostring(res.err)
		Util.toast(player, if err == "WrongTeam" then "station_bandits_only" else "station_" .. string.lower(err))
	end
end

local function addStationPrompt(inst: Instance)
	if not inst:IsDescendantOf(workspace) then
		return   -- parked copies (ServerStorage) never get a prompt
	end
	local anchor = stationAnchor(inst)
	if not anchor or anchor:FindFirstChild("SellPrompt") then
		return
	end
	if not Util.isCity(anchor.Position) then
		return
	end
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "SellPrompt"
	prompt.ActionText = "Sell snacks"
	prompt.ObjectText = Util.strAttr(inst, "DisplayName", "Sell Station")
	prompt.HoldDuration = SellStations.PromptHold
	prompt.MaxActivationDistance = Constants.SELL_RANGE
	prompt.RequiresLineOfSight = false
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt:SetAttribute("BanditOnly", true)   -- client hides it for non-Bandits (WorldSignsController)
	prompt.Parent = anchor
	prompt.Triggered:Connect(onStationTriggered)
end

function EconomyService.init()
	ShopService.adDoubleHaulAmount = function(player: Player): number
		local last = lastMarketSell[player]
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

	-- { venue, indices? }: indices = carried-list indices (carts / Dock) or pantry indices (Market); nil = all.
	RemoteGuard.onInvoke("RequestSellSnacks", function(v: any): Types.SellSnacksPayload?
		if type(v) ~= "table" then
			return nil
		end
		local venue = RemoteGuard.V.enum(v.venue, VENUES)
		if not venue then
			return nil
		end
		if v.indices == nil then
			return { venue = venue :: any, indices = nil }
		end
		local list = RemoteGuard.V.intList(v.indices, 1, Constants.PANTRY_MAX, Constants.MAX_ARRAY)
		if not list then
			return nil
		end
		return { venue = venue :: any, indices = list }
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

	-- Open a banked Snack Crate in your den (SPEC §3.6): the crate becomes its 5 rolled snacks.
	RemoteGuard.onInvoke("RequestOpenCrate", function(v: any): Types.OpenCratePayload?
		local i = if type(v) == "table" then RemoteGuard.V.int(v.pantryIndex, 1, Constants.PANTRY_MAX) else nil
		return if i then { pantryIndex = i } else nil
	end, function(player: Player, payload: Types.OpenCratePayload): any
		local p = DataService.get(player)
		if not p then
			return fail("DataNotLoaded")
		end
		if not inHollow(player) or Util.team(player) ~= "Bandit" then
			return fail("WrongState")
		end
		local pantry = p.season.den.pantry
		local crate = pantry[payload.pantryIndex]
		if not crate or crate.kind ~= "Crate" then
			return fail("NotEligible")
		end
		local contents = crate.contents or {}
		if #pantry - 1 + #contents > Constants.PANTRY_MAX then
			return fail("PantryFull")
		end
		table.remove(pantry, payload.pantryIndex)
		for _, id in contents do
			table.insert(pantry, { kind = "Snack", itemId = id, crewBonus = crate.crewBonus })
		end
		DataService.markChanged(player, { "season", "den", "pantry" })
		return okResult({ snacks = contents })
	end)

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
		lastMarketSell[player] = nil
		lastAdDouble[player] = nil
		starPerkReady[player] = nil
		friendCache[player] = nil
		for _, cache in friendCache do
			cache[player.UserId] = nil
		end
	end)
end

function EconomyService.start()
	-- C9: Sell prompts on every SellStation marker (and on markers placed / un-parked later).
	for _, inst in CollectionService:GetTagged("SellStation") do
		addStationPrompt(inst)
	end
	CollectionService:GetInstanceAddedSignal("SellStation"):Connect(function(inst: Instance)
		task.defer(addStationPrompt, inst)
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		stationCooldown[player] = nil
	end)
	task.spawn(function()
		while true do
			recomputeMedian()
			task.wait(15)
		end
	end)
end

return EconomyService
