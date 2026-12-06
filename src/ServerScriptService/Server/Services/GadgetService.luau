--!strict
-- GadgetService (SPEC v0.4 §2.7, §3.6): gadget inventory (6, Season), equip (Hollow or Plaza), Gadget Burrow shop
-- (Common/Rare gadgets, Nibble Picks, Wiggle Whisk, Pocket Scanner; Banked crumbs only), buy-back, crafting
-- (3 same type + rarity -> next rarity), Snack Scanner scan + trade-up. Never sold for Robux/Gumdrops.
local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local Gadgets = require(Shared.Config.Gadgets)
local Scanner = require(Shared.Config.Scanner)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local EconomyService = require(script.Parent.EconomyService)

local GadgetService = {}
local scanReady: { [Player]: number } = {}

local fail = RemoteGuard.fail
local ok = RemoteGuard.ok

local function changed(player: Player)
	DataService.markChanged(player, { "season", "gadgets" })
	DataService.markChanged(player, { "season", "tools" })
	DataService.refresh(player)
end

local function atBurrow(player: Player, tag: string): boolean
	local root = Util.getRoot(player)
	return root ~= nil and Util.isHollow(root.Position) and Util.playerNearTagged(player, tag, Constants.STATION_RANGE) ~= nil
end

local function find(p: Types.PlayerProfile, gid: string): (number?, Types.GadgetItem?)
	for i, g in p.season.gadgets.items do
		if g.gid == gid then
			return i, g
		end
	end
	return nil, nil
end

local function handleBuy(player: Player, payload: Types.GadgetBuyPayload): any
	local p = DataService.get(player)
	local sku = Gadgets.Shop[payload.sku]
	if not p or not sku then
		return fail("Unavailable")
	end
	if not atBurrow(player, "GadgetBurrow") then
		return fail("TooFar")
	end
	if p.season.den.denLevel < sku.denLevel then
		return fail("Locked")
	end
	local tools = p.season.tools
	if sku.kind == "Gadget" then
		if #p.season.gadgets.items >= Constants.GADGET_INVENTORY then
			return fail("InventoryFull")
		end
	elseif sku.kind == "Picks" then
		if tools.nibblePicks + (sku.qty or 1) > Constants.NIBBLE_PICKS_MAX then
			return fail("InventoryFull")
		end
	elseif sku.kind == "Whisk" then
		if tools.whisk then
			return fail("AlreadyClaimed")
		end
	elseif sku.kind == "Scanner" then
		if tools.scannerTier > 0 then
			return fail("AlreadyClaimed")
		end
	end
	if not EconomyService.spendBanked(player, sku.price) then
		return fail("NotEnoughCrumbs")
	end
	if sku.kind == "Gadget" and sku.gadgetType and sku.rarity then
		table.insert(p.season.gadgets.items, { type = sku.gadgetType :: any, rarity = sku.rarity :: any, gid = HttpService:GenerateGUID(false) })
	elseif sku.kind == "Picks" then
		tools.nibblePicks += sku.qty or 1
	elseif sku.kind == "Whisk" then
		tools.whisk = true
	elseif sku.kind == "Scanner" then
		tools.scannerTier = 1
		tools.scannerCharge = Scanner[1].charges
	end
	changed(player)
	return ok({ sku = payload.sku })
end

local function handleSell(player: Player, payload: Types.GadgetSellPayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	if not atBurrow(player, "GadgetBurrow") then
		return fail("TooFar")
	end
	local i, g = find(p, payload.gid)
	if not i or not g then
		return fail("NotOwner")
	end
	table.remove(p.season.gadgets.items, i)
	if p.season.gadgets.equipped == g.gid then
		p.season.gadgets.equipped = ""
	end
	local price = Gadgets.BuyBack[g.rarity] or 0
	if price > 0 then
		EconomyService.addBanked(player, price, "GadgetSale")
	end
	changed(player)
	return ok({ crumbs = price })
end

local function handleCraft(player: Player, payload: Types.GadgetCraftPayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	if not (atBurrow(player, "GadgetBench") or atBurrow(player, "GadgetBurrow")) then
		return fail("TooFar")
	end
	if #payload.gids ~= 3 then
		return fail("BadPayload")
	end
	local first: Types.GadgetItem? = nil
	local seen: { [string]: boolean } = {}
	for _, gid in payload.gids do
		local _, g = find(p, gid)
		if not g or seen[gid] then
			return fail("NotOwner")
		end
		seen[gid] = true
		if first and (g.type ~= first.type or g.rarity ~= first.rarity) then
			return fail("NotEligible")
		end
		first = first or g
	end
	local base = first :: Types.GadgetItem
	local nextRarity = Formulas.nextRarity(base.rarity)
	local cost = Gadgets.CraftCost[base.rarity]
	if not nextRarity or not cost then
		return fail("MaxLevel")
	end
	if not EconomyService.spendBanked(player, cost) then
		return fail("NotEnoughCrumbs")
	end
	for _, gid in payload.gids do
		local i = find(p, gid)
		if i then
			table.remove(p.season.gadgets.items, i)
		end
		if p.season.gadgets.equipped == gid then
			p.season.gadgets.equipped = ""
		end
	end
	local made: Types.GadgetItem = { type = base.type, rarity = nextRarity :: any, gid = HttpService:GenerateGUID(false) }
	table.insert(p.season.gadgets.items, made)
	changed(player)
	return ok(made)
end

local function handleEquip(player: Player, payload: Types.EquipGadgetPayload)
	local p = DataService.get(player)
	local root = Util.getRoot(player)
	if not p or not root then
		return
	end
	if not (Util.isHollow(root.Position) or Util.inTagged("PlazaSafeZone", root.Position)) then
		return
	end
	if payload.gid ~= "" and not find(p, payload.gid) then
		return
	end
	p.season.gadgets.equipped = payload.gid
	changed(player)
end

------------------------------------------------------------------ Snack Scanner
local function handleScan(player: Player)
	local p = DataService.get(player)
	local root = Util.getRoot(player)
	if not p or not root then
		return
	end
	local tools = p.season.tools
	local def = Scanner[tools.scannerTier]
	local now = Util.now()
	if not def or tools.scannerCharge < 1 or now < (scanReady[player] or 0) then
		return
	end
	scanReady[player] = now + Constants.SCAN_TIME
	tools.scannerCharge -= 1
	changed(player)
	local marks: { Types.ScanMark } = {}
	local function add(kind: string, pos: Vector3, tier: string?)
		if #marks < 60 then
			table.insert(marks, { kind = kind, position = pos, tier = tier })
		end
	end
	local pos = root.Position
	if Util.isHollow(pos) then
		for _, stash in Util.tagged("Stash") do
			local cf = Util.pivotOf(stash)
			if cf and (cf.Position - pos).Magnitude <= 20 then
				add("Stash", cf.Position, nil)
			end
		end
	else
		for _, inst in Util.tagged("Pickup") do
			if inst:IsA("Model") then
				local cf = (inst :: Model):GetPivot()
				local kind = Util.strAttr(inst, "Kind", "Snack")
				local golden = Util.boolAttr(inst, "IsGolden", false)
				local allowed = (kind == "Snack" and not golden) or kind == "Key" or kind == "Ingredient"
					or ((kind == "Crate" or kind == "Gadget") and def.showsCrates) or (golden and def.showsGolden)
				if allowed and Util.numAttr(inst, "CarrierUserId", 0) == 0 and (cf.Position - pos).Magnitude <= def.radius then
					add(kind, cf.Position, Util.strAttr(inst, "Tier", ""))
				end
			end
		end
		for _, tag in { "AlarmSlot", "NightLight" } do
			for _, inst in Util.tagged(tag) do
				local cf = Util.pivotOf(inst)
				if cf and Util.boolAttr(inst, "Active", true) and (cf.Position - pos).Magnitude <= def.radius then
					add(tag, cf.Position, nil)
				end
			end
		end
	end
	local payload: Types.ScanPayload = { untilAt = now + Constants.SCAN_TIME, marks = marks }
	local ev = Remotes.event("NotifyScan")
	Util.fireClient(ev, player, payload)
	for _, mate in Util.crewmates(player) do
		Util.fireClient(ev, mate, payload)
	end
end

local function handleTradeUp(player: Player, _: boolean): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	if not atBurrow(player, "GadgetBurrow") then
		return fail("TooFar")
	end
	local tools = p.season.tools
	local cur = Scanner[tools.scannerTier]
	local nextDef = Scanner[tools.scannerTier + 1]
	if not cur or not nextDef then
		return fail("MaxLevel")
	end
	if tools.scannerCharge < cur.charges then
		return fail("NotEligible")   -- needs a full charge
	end
	if not EconomyService.spendBanked(player, nextDef.tradeUpCost) then
		return fail("NotEnoughCrumbs")
	end
	tools.scannerTier += 1
	tools.scannerCharge = nextDef.charges
	changed(player)
	return ok({ scannerTier = tools.scannerTier })
end

------------------------------------------------------------------ lifecycle
function GadgetService.init()
	RemoteGuard.onInvoke("RequestGadgetBuy", function(v: any): Types.GadgetBuyPayload?
		local sku = if type(v) == "table" then RemoteGuard.V.str(v.sku) else nil
		return if sku then { sku = sku } else nil
	end, handleBuy)
	RemoteGuard.onInvoke("RequestGadgetSell", function(v: any): Types.GadgetSellPayload?
		local gid = if type(v) == "table" then RemoteGuard.V.str(v.gid) else nil
		return if gid then { gid = gid } else nil
	end, handleSell)
	RemoteGuard.onInvoke("RequestGadgetCraft", function(v: any): Types.GadgetCraftPayload?
		if type(v) ~= "table" or type(v.gids) ~= "table" then
			return nil
		end
		local gids: { string } = {}
		for _, raw in v.gids do
			local gid = RemoteGuard.V.str(raw)
			if not gid or #gids >= 3 then
				return nil
			end
			table.insert(gids, gid)
		end
		return { gids = gids }
	end, handleCraft)
	RemoteGuard.onEvent("RequestEquipGadget", function(v: any): Types.EquipGadgetPayload?
		local gid = if type(v) == "table" then RemoteGuard.V.str(v.gid) else nil
		return if gid then { gid = gid } else nil
	end, handleEquip)
	RemoteGuard.onEvent("RequestScan", RemoteGuard.V.empty, function(player: Player, _: boolean)
		handleScan(player)
	end)
	RemoteGuard.onInvoke("RequestScannerTradeUp", RemoteGuard.V.empty, handleTradeUp)
	Players.PlayerRemoving:Connect(function(player: Player)
		scanReady[player] = nil
	end)
end

function GadgetService.start() end

return GadgetService
