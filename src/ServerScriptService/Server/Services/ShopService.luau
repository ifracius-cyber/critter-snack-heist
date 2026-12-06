--!strict
-- ShopService (CONTRACTS §6): pass ownership cache + ladders, catalog (no prices), server-issued prompts,
-- idempotent ProcessReceipt (§6.2), Gifts_v1 mailbox, Snack Rush state. Every id of 0 is skipped.
local Players = game:GetService("Players")
local MarketplaceService = game:GetService("MarketplaceService")
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Remotes = require(Shared.Remotes)
local Monetization = require(Shared.Config.Monetization)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)

type Profile = Types.PlayerProfile
type GrantOutcome = { undo: () -> (), after: () -> () }
type GiftMemo = { targetUserId: number, passKey: string, at: number }

local GIFT_MEMO_TTL = 300
local RECEIPTS_STORE = "Receipts_v1"
local GIFTS_STORE = "Gifts_v1"
local SNACK_PASS_MAX_LEVEL = 40
-- v2: no prompts while a Bandit in Crumbton (everyone in The Hollow is a Bandit), Bubbled, KO'd, InPen, Hidden or Traveling (SPEC §6.4).
local BLOCKED_STATES = { "Bubbled", "InPen", "Hidden", "KO", "Traveling" }

local ShopService = {}

local passCache: { [Player]: { [string]: boolean } } = {}
local denClubCache: { [Player]: boolean } = {}
local productKeyById: { [number]: string } = {}
local passKeyById: { [number]: string } = {}
local giftMemo: { [number]: GiftMemo } = {}
local rushUntil = 0
local rushAnnouncedEnd = true

-- Set by EconomyService: crumbs to grant for an Ad_DoubleHaul receipt (0 = nothing eligible).
ShopService.adDoubleHaulAmount = function(_player: Player): number
	return 0
end

------------------------------------------------------------------ ownership
local function isPlaceholderSubscription(id: string): boolean
	return string.match(id, "^EXP%-0+$") ~= nil
end

function ShopService.ownsPass(player: Player, key: string): boolean
	if Actor.isBot(player) then
		return false   -- bots never own passes (no paid advantage, nothing to look up)
	end
	local p = DataService.get(player)
	if p and p.permanent.giftedPasses[key] then
		return true
	end
	local cache = passCache[player]
	if cache and cache[key] ~= nil then
		return cache[key]
	end
	local def = Monetization.Passes[key]
	if not def or def.id == 0 then
		return false
	end
	local ok, owned = pcall(function(): boolean
		return MarketplaceService:UserOwnsGamePassAsync(player.UserId, def.id)
	end)
	if ok then
		if not cache then
			cache = {}
			passCache[player] = cache
		end
		(cache :: { [string]: boolean })[key] = owned == true
	end
	return ok and owned == true
end

-- Highest owned tierValue in a ladder; 1 when none (tiers never stack).
function ShopService.ladderTier(player: Player, ladder: string): number
	local best = 1
	for key, def in Monetization.Passes do
		local tier = def.tierValue or 1
		if def.ladder == ladder and tier > best and ShopService.ownsPass(player, key) then
			best = tier
		end
	end
	return best
end

function ShopService.ownedPasses(player: Player): { [string]: boolean }
	local owned: { [string]: boolean } = {}
	for key in Monetization.Passes do
		owned[key] = ShopService.ownsPass(player, key)
	end
	return owned
end

function ShopService.denClubActive(player: Player): boolean
	if Actor.isBot(player) then
		return false
	end
	local cached = denClubCache[player]
	if cached ~= nil then
		return cached
	end
	local sub = Monetization.Subscriptions.DenClub
	if not sub or isPlaceholderSubscription(sub.id) then
		return false
	end
	local ok, status = pcall(function(): any
		return MarketplaceService:GetUserSubscriptionStatusAsync(player, sub.id)
	end)
	local active = ok and type(status) == "table" and status.IsSubscribed == true
	if ok then
		denClubCache[player] = active
	end
	return active
end

------------------------------------------------------------------ Snack Rush (server-wide boost)
function ShopService.isSnackRush(): boolean
	return Util.now() < rushUntil
end

function ShopService.addSnackRush(seconds: number, buyerUserId: number)
	local now = Util.now()
	rushUntil = math.max(now, rushUntil) + seconds
	rushAnnouncedEnd = false
	local state = Util.serverState()
	state:SetAttribute("SnackRushUntil", rushUntil)
	state:SetAttribute("SnackRushBuyerUserId", buyerUserId)
	local payload: Types.SnackRushPayload = { activeUntil = rushUntil, buyerUserId = buyerUserId }
	Remotes.event("SnackRushChanged"):FireAllClients(payload)
	local buyer = Players:GetPlayerByUserId(buyerUserId)
	Util.toast(nil, "snack_rush_thanks", { buyer = if buyer then buyer.DisplayName else "" })
end

------------------------------------------------------------------ gifts mailbox (Gifts_v1)
local function drainMailbox(player: Player)
	local p = DataService.get(player)
	if not p then
		return
	end
	local key = "g_" .. player.UserId
	local ok, box = DataService.kvGet(GIFTS_STORE, key)
	if not ok or type(box) ~= "table" then
		return
	end
	local handled: { string } = {}
	local granted = 0
	for _, entry in box do
		if type(entry) == "table" and type(entry.purchaseId) == "string" and type(entry.passKey) == "string" then
			if not table.find(p.meta.giftIds, entry.purchaseId) and Monetization.Passes[entry.passKey] then
				p.permanent.giftedPasses[entry.passKey] = true
				Util.pushRing(p.meta.giftIds, entry.purchaseId)
				granted += 1
				Util.toast(player, "gift_received", { passKey = entry.passKey })
			end
			table.insert(handled, entry.purchaseId)
		end
	end
	if #handled == 0 then
		return
	end
	if granted > 0 then
		passCache[player] = nil
		DataService.markChanged(player, { "permanent", "giftedPasses" })
		DataService.pushRaw(player, { "ownedPasses" }, ShopService.ownedPasses(player))
		ShopService.syncRobuxRides(player)
	end
	task.spawn(function()
		-- Remove only after the profile (with giftIds) is saved; giftIds dedupe covers a failed removal.
		if DataService.saveNow(player) then
			DataService.kvUpdate(GIFTS_STORE, key, function(old: any): any
				if type(old) ~= "table" then
					return nil
				end
				local keep = {}
				for _, entry in old do
					if not (type(entry) == "table" and table.find(handled, entry.purchaseId)) then
						table.insert(keep, entry)
					end
				end
				return keep
			end)
		end
	end)
end

local function mailGift(targetUserId: number, passKey: string, fromUserId: number, purchaseId: string): boolean
	return DataService.kvUpdate(GIFTS_STORE, "g_" .. targetUserId, function(old: any): any
		local box = if type(old) == "table" then old else {}
		for _, entry in box do
			if type(entry) == "table" and entry.purchaseId == purchaseId then
				return nil -- already mailed
			end
		end
		table.insert(box, { purchaseId = purchaseId, passKey = passKey, fromUserId = fromUserId, at = Util.unix() })
		return box
	end)
end

------------------------------------------------------------------ grants
local function noop() end

local function applyGrant(player: Player, p: Profile, key: string, def: Monetization.ProductDef, purchaseId: string): GrantOutcome?
	local g = def.grant
	local perm = p.permanent
	if g.kind == "Gumdrops" then
		local amount = g.amount
		perm.gumdrops += amount
		return {
			undo = function()
				perm.gumdrops -= amount
			end,
			after = function()
				DataService.markChanged(player, { "permanent", "gumdrops" })
				Util.toast(player, "gumdrops_added", { amount = amount })
			end,
		}
	elseif g.kind == "Crumbs" then
		local amount = g.amount
		p.season.looseCrumbs += amount
		DataService.recomputeBanked(nil, p)
		return {
			undo = function()
				p.season.looseCrumbs -= amount
				DataService.recomputeBanked(nil, p)
			end,
			after = function()
				DataService.recomputeBanked(player, p)
				local payout: Types.PayoutPayload = { source = "Purchase", amount = amount, newBalance = p.season.crumbs, wallet = "Banked" }
				Util.fireClient(Remotes.event("NotifyPayout"), player, payout)
			end,
		}
	elseif g.kind == "Bundle" then
		local gumdrops = g.gumdrops
		local added: { string } = {}
		perm.gumdrops += gumdrops
		for _, itemId in g.cosmetics do
			if not perm.cosmetics[itemId] then
				perm.cosmetics[itemId] = true
				table.insert(added, itemId)
			end
		end
		local wasBought = perm.starterSackBought
		if def.oncePerAccount then
			perm.starterSackBought = true
		end
		return {
			undo = function()
				perm.gumdrops -= gumdrops
				for _, itemId in added do
					perm.cosmetics[itemId] = nil
				end
				perm.starterSackBought = wasBought
			end,
			after = function()
				DataService.markChanged(player, { "permanent" })
				Util.toast(player, "bundle_added", { key = key })
			end,
		}
	elseif g.kind == "Cosmetic" then
		local itemId = g.itemId
		local had = perm.cosmetics[itemId] == true
		perm.cosmetics[itemId] = true
		return {
			undo = function()
				if not had then
					perm.cosmetics[itemId] = nil
				end
			end,
			after = function()
				DataService.markChanged(player, { "permanent", "cosmetics" })
			end,
		}
	elseif g.kind == "GiftPass" then
		local passKey = g.passKey
		local memo = giftMemo[player.UserId]
		if memo and memo.passKey == passKey and Util.now() - memo.at <= GIFT_MEMO_TTL then
			if not mailGift(memo.targetUserId, passKey, player.UserId, purchaseId) then
				return nil -- NotProcessedYet; mailbox dedupes by purchaseId on retry
			end
			local targetUserId = memo.targetUserId
			return {
				undo = noop,
				after = function()
					giftMemo[player.UserId] = nil
					Util.toast(player, "gift_sent", { passKey = passKey })
					local target = Players:GetPlayerByUserId(targetUserId)
					if target and DataService.isLoaded(target) then
						drainMailbox(target)
					end
				end,
			}
		end
		-- Memo lost (Q8): buyer keeps an unsent gift token.
		perm.giftTokens[passKey] = (perm.giftTokens[passKey] or 0) + 1
		return {
			undo = function()
				perm.giftTokens[passKey] = math.max((perm.giftTokens[passKey] or 1) - 1, 0)
			end,
			after = function()
				DataService.markChanged(player, { "permanent", "giftTokens" })
				Util.toast(player, "gift_token_added", { passKey = passKey })
			end,
		}
	elseif g.kind == "SnackRush" then
		local seconds = g.seconds
		return {
			undo = noop,
			after = function()
				ShopService.addSnackRush(seconds, player.UserId)
			end,
		}
	elseif g.kind == "AdDoubleHaul" then
		local amount = math.max(math.floor(ShopService.adDoubleHaulAmount(player)), 0)
		p.season.looseCrumbs += amount
		DataService.recomputeBanked(nil, p)
		return {
			undo = function()
				p.season.looseCrumbs -= amount
				DataService.recomputeBanked(nil, p)
			end,
			after = function()
				if amount > 0 then
					DataService.recomputeBanked(player, p)
					local payout: Types.PayoutPayload = { source = "AdDouble", amount = amount, newBalance = p.season.crumbs, wallet = "Banked" }
					Util.fireClient(Remotes.event("NotifyPayout"), player, payout)
				end
			end,
		}
	elseif g.kind == "Skin" then
		local skinId = g.skinId
		local had = perm.skins[skinId] == true
		perm.skins[skinId] = true
		return {
			undo = function()
				if not had then
					perm.skins[skinId] = nil
				end
			end,
			after = function()
				DataService.markChanged(player, { "permanent", "skins" })
			end,
		}
	elseif g.kind == "PassLevelSkip" then
		local sp = perm.snackPass
		local before = sp.level
		sp.level = math.min(sp.level + g.levels, SNACK_PASS_MAX_LEVEL)
		return {
			undo = function()
				sp.level = before
			end,
			after = function()
				DataService.markChanged(player, { "permanent", "snackPass" })
			end,
		}
	end
	return nil
end

------------------------------------------------------------------ ProcessReceipt (§6.2)
local function processReceipt(info: any): Enum.ProductPurchaseDecision
	local player = Players:GetPlayerByUserId(info.PlayerId)
	if not player or not DataService.isLoaded(player) then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	local p = DataService.get(player)
	if not p then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	local purchaseId = tostring(info.PurchaseId)
	if table.find(p.meta.purchaseIds, purchaseId) then
		return Enum.ProductPurchaseDecision.PurchaseGranted
	end
	local readOk, record = DataService.kvGet(RECEIPTS_STORE, "r_" .. purchaseId)
	if not readOk then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	if record ~= nil then
		Util.pushRing(p.meta.purchaseIds, purchaseId)
		return Enum.ProductPurchaseDecision.PurchaseGranted
	end
	local key = productKeyById[tonumber(info.ProductId) or 0]
	local def = key and Monetization.Products[key]
	if not key or not def then
		warn("[ShopService] unknown product id " .. tostring(info.ProductId))
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	local outcome = applyGrant(player, p, key, def, purchaseId)
	if not outcome then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	Util.pushRing(p.meta.purchaseIds, purchaseId)
	if not DataService.saveNow(player) then
		outcome.undo()
		local i = table.find(p.meta.purchaseIds, purchaseId)
		if i then
			table.remove(p.meta.purchaseIds, i)
		end
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end
	task.spawn(function()
		local memo = giftMemo[player.UserId]
		DataService.kvSet(RECEIPTS_STORE, "r_" .. purchaseId, {
			userId = player.UserId,
			productKey = key,
			grantedAt = Util.unix(),
			giftTo = if memo then memo.targetUserId else 0,
		})
	end)
	outcome.after()
	return Enum.ProductPurchaseDecision.PurchaseGranted
end

------------------------------------------------------------------ catalog / prompts
local function promptsAllowed(player: Player): boolean
	local root = Util.getRoot(player)
	local cityBandit = Util.strAttr(player, "Team", "Civilian") == "Bandit" and root ~= nil and Util.isCity(root.Position)
	return table.find(BLOCKED_STATES, Util.strAttr(player, "CritterState", "Free")) == nil and not cityBandit
end

-- Robux rides (SPEC §6.4): permanent.robuxRides mirrors pass ownership + gifts (RideService reads it).
function ShopService.syncRobuxRides(player: Player)
	local p = DataService.get(player)
	if not p then
		return
	end
	local changed = false
	for key, def in Monetization.Passes do
		if def.rideId and not p.permanent.robuxRides[key] and ShopService.ownsPass(player, key) then
			p.permanent.robuxRides[key] = true
			changed = true
		end
	end
	if changed then
		DataService.markChanged(player, { "permanent", "robuxRides" })
	end
end

local function buildCatalog(player: Player): Types.ShopCatalog
	local p = DataService.get(player)
	local entries: { Types.CatalogEntry } = {}
	for key, def in Monetization.Passes do
		local owned = ShopService.ownsPass(player, key)
		local e: Types.CatalogEntry = {
			key = key, kind = "Pass", assetId = def.id,
			owned = owned, eligible = def.id ~= 0 and not owned, giftKey = def.giftProduct,
		}
		table.insert(entries, e)
	end
	for key, def in Monetization.Products do
		local kind = def.grant.kind
		if def.phase == "MVP" and kind ~= "GiftPass" and kind ~= "AdDoubleHaul" then
			local blockedOnce = def.oncePerAccount == true and p ~= nil and p.permanent.starterSackBought
			local e: Types.CatalogEntry = {
				key = key, kind = "Product", assetId = def.id,
				owned = false, eligible = def.id ~= 0 and not blockedOnce,
			}
			table.insert(entries, e)
		end
	end
	for key, def in Monetization.Subscriptions do
		local active = ShopService.denClubActive(player)
		local e: Types.CatalogEntry = {
			key = key, kind = "Subscription", assetId = def.id,
			owned = active, eligible = def.phase == "MVP" and not isPlaceholderSubscription(def.id) and not active,
		}
		table.insert(entries, e)
	end
	return { entries = entries, promptsAllowed = promptsAllowed(player) }
end

local function handlePurchase(player: Player, payload: Types.PurchasePayload)
	if not promptsAllowed(player) then
		Util.toast(player, "shop_not_now")
		return
	end
	local key = payload.key
	local giftTo = payload.giftTo
	if giftTo then
		-- Gift: key is a PassKey (or its Gift_ product key).
		local passKey = key
		local product = Monetization.Products[key]
		if product then
			local grant = product.grant
			if grant.kind == "GiftPass" then
				passKey = grant.passKey
			end
		end
		local pass = Monetization.Passes[passKey]
		local giftKey = pass and pass.giftProduct
		local giftDef = giftKey and Monetization.Products[giftKey]
		if not pass or not giftDef or giftDef.id == 0 or giftDef.phase ~= "MVP" then
			Util.toast(player, "shop_unavailable")
			return
		end
		if giftTo == player or not DataService.isLoaded(giftTo) or ShopService.ownsPass(giftTo, passKey) then
			Util.toast(player, "gift_not_eligible")
			return
		end
		giftMemo[player.UserId] = { targetUserId = giftTo.UserId, passKey = passKey, at = Util.now() }
		MarketplaceService:PromptProductPurchase(player, giftDef.id)
		return
	end

	local pass = Monetization.Passes[key]
	if pass then
		if ShopService.ownsPass(player, key) then
			Util.toast(player, "already_owned")
		elseif pass.id == 0 then
			Util.toast(player, "shop_unavailable")
		else
			MarketplaceService:PromptGamePassPurchase(player, pass.id)
		end
		return
	end

	local product = Monetization.Products[key]
	if product then
		local p = DataService.get(player)
		local kind = product.grant.kind
		if product.id == 0 or product.phase ~= "MVP" or kind == "GiftPass" or kind == "AdDoubleHaul" then
			Util.toast(player, "shop_unavailable")
		elseif product.oncePerAccount and p and p.permanent.starterSackBought then
			Util.toast(player, "already_owned")
		else
			MarketplaceService:PromptProductPurchase(player, product.id)
		end
		return
	end

	local sub = Monetization.Subscriptions[key]
	if sub and sub.phase == "MVP" and not isPlaceholderSubscription(sub.id) then
		MarketplaceService:PromptSubscriptionPurchase(player, sub.id)
		return
	end
	Util.toast(player, "shop_unavailable")
end

local function handleSendGift(player: Player, payload: Types.SendGiftPayload)
	local p = DataService.get(player)
	if not p then
		return
	end
	local passKey = payload.passKey
	local target = payload.target
	if (p.permanent.giftTokens[passKey] or 0) < 1 then
		Util.toast(player, "gift_no_token")
		return
	end
	if target == player or not DataService.isLoaded(target) or ShopService.ownsPass(target, passKey) then
		Util.toast(player, "gift_not_eligible")
		return
	end
	local giftId = "tok_" .. HttpService:GenerateGUID(false)
	p.permanent.giftTokens[passKey] -= 1
	if not mailGift(target.UserId, passKey, player.UserId, giftId) then
		p.permanent.giftTokens[passKey] += 1
		Util.toast(player, "shop_unavailable")
		return
	end
	DataService.markChanged(player, { "permanent", "giftTokens" })
	task.spawn(DataService.saveNow, player)
	drainMailbox(target)
	Util.toast(player, "gift_sent", { passKey = passKey })
end

------------------------------------------------------------------ lifecycle
function ShopService.init()
	DataService.passHooks.owns = ShopService.ownsPass
	DataService.passHooks.ladderTier = ShopService.ladderTier
	DataService.passHooks.ownedPasses = ShopService.ownedPasses
	DataService.passHooks.denClubActive = ShopService.denClubActive

	for key, def in Monetization.Products do
		if def.id ~= 0 then
			productKeyById[def.id] = key
		end
	end
	for key, def in Monetization.Passes do
		if def.id ~= 0 then
			passKeyById[def.id] = key
		end
	end

	local state = Util.serverState()
	state:SetAttribute("SnackRushUntil", 0)
	state:SetAttribute("SnackRushBuyerUserId", 0)

	-- §5.3: prefetch pass ownership before offline income; drain gift mailbox after season rollover.
	DataService.addLoadStep(5, "PassPrefetch", function(player: Player, _p: Profile)
		for key in Monetization.Passes do
			ShopService.ownsPass(player, key)
		end
		ShopService.denClubActive(player)
	end)
	DataService.addLoadStep(30, "GiftMailbox", function(player: Player, _p: Profile)
		drainMailbox(player)
		ShopService.syncRobuxRides(player)
	end)

	MarketplaceService.ProcessReceipt = processReceipt

	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player: Player, passId: number, purchased: boolean)
		local key = passKeyById[passId]
		if not purchased or not key then
			return
		end
		local cache = passCache[player] or {}
		cache[key] = true
		passCache[player] = cache
		DataService.pushRaw(player, { "ownedPasses" }, ShopService.ownedPasses(player))
		Util.toast(player, "pass_owned", { passKey = key })
	end)

	RemoteGuard.onInvoke("RequestShopCatalog", RemoteGuard.V.empty, function(player: Player, _: boolean): any
		return buildCatalog(player)
	end)

	RemoteGuard.onEvent("RequestPurchase", function(v: any): Types.PurchasePayload?
		if type(v) ~= "table" then
			return nil
		end
		local key = RemoteGuard.V.str(v.key)
		if not key then
			return nil
		end
		local giftTo: Player? = nil
		if v.giftTo ~= nil then
			giftTo = RemoteGuard.V.player(v.giftTo)
			if not giftTo then
				return nil
			end
		end
		return { key = key, giftTo = giftTo }
	end, handlePurchase)

	RemoteGuard.onEvent("RequestSendGift", function(v: any): Types.SendGiftPayload?
		if type(v) ~= "table" then
			return nil
		end
		local passKey = RemoteGuard.V.str(v.passKey)
		local target = RemoteGuard.V.player(v.target)
		if not passKey or not target or not Monetization.Passes[passKey] then
			return nil
		end
		return { passKey = passKey :: any, target = target }
	end, handleSendGift)

	Players.PlayerRemoving:Connect(function(player: Player)
		passCache[player] = nil
		denClubCache[player] = nil
		giftMemo[player.UserId] = nil
	end)
end

function ShopService.start()
	if not RunService:IsStudio() then
		for key, def in Monetization.Products do
			if def.phase == "MVP" and def.id == 0 then
				warn("[ShopService] MVP product id is 0: " .. key)
			end
		end
		for key, def in Monetization.Passes do
			if def.id == 0 and key ~= "SnackPassPremium" then
				warn("[ShopService] pass id is 0: " .. key)
			end
		end
	end
	task.spawn(function()
		while true do
			task.wait(1)
			if not rushAnnouncedEnd and Util.now() >= rushUntil then
				rushAnnouncedEnd = true
				local payload: Types.SnackRushPayload = { activeUntil = rushUntil, buyerUserId = 0 }
				Remotes.event("SnackRushChanged"):FireAllClients(payload)
			end
		end
	end)
end

return ShopService
