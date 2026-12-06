--!strict
-- KitchenService (SPEC v0.4 §5.5, owner decision D5 = B): den ovens bake 3 same-tier ingredients into a treat in
-- 30 real minutes (offline too: readyAt is a unix time). Oven contents are never raidable. Gumdrop skip:
-- cost = max(2, ceil(minutesLeft / 2)); PvE only (never touches combat, raids or safes).
-- Treats land in the Pantry as { kind = "Snack", itemId = treat_*, value = baked value }.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local Recipes = require(Shared.Config.Recipes)
local Ingredients = require(Shared.Config.Ingredients)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local EconomyService = require(script.Parent.EconomyService)
local BuildService = require(script.Parent.BuildService)
local DenService = require(script.Parent.DenService)

local KitchenService = {}
local fail = RemoteGuard.fail
local ok = RemoteGuard.ok

-- Own, placed (non-ghost) oven within reach; returns the oven part.
local function ownOven(player: Player, pid: number): BasePart?
	local plot = DenService.plotIndexOf(player)
	local part = if plot > 0 then BuildService.partOf(plot, pid) else nil
	local root = Util.getRoot(player)
	if not part or not root or Util.strAttr(part, "Category", "") ~= "Oven" or Util.team(player) ~= "Bandit" then
		return nil
	end
	if (part.Position - root.Position).Magnitude > Constants.SAFE_RANGE + Constants.RANGE_SLACK then
		return nil
	end
	return part
end

local function writeOven(part: BasePart, batch: Types.KitchenBatch?)
	Util.setAttr(part, "RecipeId", if batch then batch.recipeId else "")
	Util.setAttr(part, "ReadyAt", if batch then batch.readyAt else 0)
end

local function handleStart(player: Player, payload: Types.KitchenStartPayload): any
	local p = DataService.get(player)
	local oven = ownOven(player, payload.pid)
	local recipe = Recipes[payload.recipeId]
	if not p or not oven or not recipe then
		return fail("NotEligible")
	end
	local key = tostring(payload.pid)
	if p.season.kitchen[key] then
		return fail("WrongState")   -- oven busy
	end
	if #payload.pantryIndices ~= 3 then
		return fail("BadPayload")
	end
	local sum = 0
	for _, i in payload.pantryIndices do
		local item = p.season.den.pantry[i]
		local def = item and item.kind == "Ingredient" and Ingredients.Ingredients[item.itemId]
		if not def or def.tier ~= recipe.tier then
			return fail("NotEligible")
		end
		sum += def.value
	end
	local sorted = table.clone(payload.pantryIndices)
	table.sort(sorted, function(a: number, b: number): boolean
		return a > b
	end)
	for _, i in sorted do
		table.remove(p.season.den.pantry, i)
	end
	local batch: Types.KitchenBatch = {
		recipeId = recipe.id, readyAt = Util.unix() + Constants.KITCHEN_TIME,
		outValue = Formulas.kitchenValue(sum, p.season.den.denLevel),
	}
	p.season.kitchen[key] = batch
	DataService.markChanged(player, { "season", "den", "pantry" })
	DataService.markChanged(player, { "season", "kitchen" })
	writeOven(oven, batch)
	return ok(batch)
end

local function handleCollect(player: Player, payload: Types.KitchenCollectPayload): any
	local p = DataService.get(player)
	local oven = ownOven(player, payload.pid)
	if not p or not oven then
		return fail("NotEligible")
	end
	local key = tostring(payload.pid)
	local batch = p.season.kitchen[key]
	if not batch or batch.readyAt > Util.unix() then
		return fail("WrongState")
	end
	if #p.season.den.pantry >= Constants.PANTRY_MAX then
		return fail("PantryFull")
	end
	p.season.kitchen[key] = nil
	table.insert(p.season.den.pantry, { kind = "Snack", itemId = batch.recipeId, crewBonus = 0, value = batch.outValue })
	DataService.markChanged(player, { "season", "den", "pantry" })
	DataService.markChanged(player, { "season", "kitchen" })
	writeOven(oven, nil)
	return ok({ itemId = batch.recipeId, value = batch.outValue })
end

local function handleSkip(player: Player, payload: Types.SkipOvenPayload): any
	local p = DataService.get(player)
	local oven = ownOven(player, payload.pid)
	if not p or not oven then
		return fail("NotEligible")
	end
	local batch = p.season.kitchen[tostring(payload.pid)]
	local now = Util.unix()
	if not batch or batch.readyAt <= now then
		return fail("WrongState")
	end
	local minutesLeft = math.ceil((batch.readyAt - now) / 60)
	local cost = math.max(2, math.ceil(minutesLeft / 2))
	if not EconomyService.spendGumdrops(player, cost) then
		return fail("NotEnoughGumdrops")
	end
	batch.readyAt = now
	DataService.markChanged(player, { "season", "kitchen" })
	writeOven(oven, batch)
	local result: Types.SkipOvenResult = { gumdrops = cost, newGumdrops = p.permanent.gumdrops }
	return ok(result)
end

function KitchenService.init()
	RemoteGuard.onInvoke("RequestKitchenStart", function(v: any): Types.KitchenStartPayload?
		if type(v) ~= "table" then
			return nil
		end
		local pid = RemoteGuard.V.int(v.pid, 1, 1e6)
		local recipeId = RemoteGuard.V.str(v.recipeId)
		local list = RemoteGuard.V.intList(v.pantryIndices, 1, Constants.PANTRY_MAX, 3)
		if not pid or not recipeId or not list then
			return nil
		end
		return { pid = pid, recipeId = recipeId, pantryIndices = list }
	end, handleStart)
	local function pidPayload(v: any): { pid: number }?
		local pid = if type(v) == "table" then RemoteGuard.V.int(v.pid, 1, 1e6) else nil
		return if pid then { pid = pid } else nil
	end
	RemoteGuard.onInvoke("RequestKitchenCollect", pidPayload, handleCollect)
	RemoteGuard.onInvoke("RequestSkipOven", pidPayload, handleSkip)
end

function KitchenService.start() end

return KitchenService
