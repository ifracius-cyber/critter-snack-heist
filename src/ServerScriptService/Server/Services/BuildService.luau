--!strict
-- BuildService (SPEC v0.4 §5.4, D3 = A): grid furniture/decor/functional placement inside the fixed den house.
-- Layout = permanent.denLayout { v, nextPid, items = { "pid,itemId,x,y,z,r,layer" } } in integer BuildVolume-local
-- coords (x/z centre, y = height above the volume floor, r = 45° steps 0..7, layer 0 Floor / 1 Wall / 2 Surface).
-- Server validation: own plot, in The Hollow as Bandit, Build Mode on, no raid in progress / alert in the last 30 s,
-- item owned (count > placed), inside BuildVolume, rotated AABB no overlap on the same layer, DoorPath clear, Safes
-- keep 3 studs clear around them, item / cozy / functional caps, layout <= 200 items and <= 12 KB, 5 ops/s.
-- Functional items without an owned copy (after the weekly reset) render as free ghost blueprints.
-- Rendering is placeholder parts tagged PlacedItem (+ ShelfSlot / Safe / Oven / TrapSlot / Stash).
local Players = game:GetService("Players")
local HttpService = game:GetService("HttpService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local BuildItems = require(Shared.Config.BuildItems)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local RemoteGuard = require(script.Parent.RemoteGuard)
local ShopService = require(script.Parent.ShopService)
local EconomyService = require(script.Parent.EconomyService)
local SeasonService = require(script.Parent.SeasonService)
local CritterService = require(script.Parent.CritterService)

export type Placement = { pid: number, itemId: string, x: number, y: number, z: number, r: number, layer: number }
type Box = { minX: number, maxX: number, minY: number, maxY: number, minZ: number, maxZ: number }

local LAYERS: { [string]: number } = { Floor = 0, Wall = 1, Surface = 2 }

local BuildService = {}

local Changed: Util.Signal<Player> = Util.signal()
BuildService.Changed = Changed   -- layout or ownership changed: DenService re-decorates shelves, SafeService syncs
-- Set by RaidService: true while a raid on this plot is in progress or alerted in the last 30 s.
BuildService.raidLocked = function(_plotIndex: number): boolean
	return false
end

local rendered: { [number]: Folder } = {}

local fail = RemoteGuard.fail
local ok = RemoteGuard.ok

------------------------------------------------------------------ codec
function BuildService.decode(s: string): Placement?
	local parts = string.split(s, ",")
	if #parts ~= 7 then
		return nil
	end
	local nums: { number } = {}
	for i, raw in parts do
		if i ~= 2 then
			local n = tonumber(raw)
			if not n or n % 1 ~= 0 then
				return nil
			end
			nums[i] = n
		end
	end
	if not BuildItems.Items[parts[2]] then
		return nil
	end
	return { pid = nums[1], itemId = parts[2], x = nums[3], y = nums[4], z = nums[5], r = nums[6] % 8, layer = nums[7] }
end

function BuildService.encode(pl: Placement): string
	return string.format("%d,%s,%d,%d,%d,%d,%d", pl.pid, pl.itemId, pl.x, pl.y, pl.z, pl.r, pl.layer)
end

-- Decoded placements; undecodable entries are skipped (the stored string is kept untouched).
function BuildService.placements(p: Types.PlayerProfile): { Placement }
	local out: { Placement } = {}
	for _, s in p.permanent.denLayout.items do
		local pl = BuildService.decode(s)
		if pl then
			table.insert(out, pl)
		end
	end
	return out
end

------------------------------------------------------------------ geometry
local function volumeOf(plotIndex: number, tag: string): BasePart?
	for _, inst in Util.tagged(tag) do
		if inst:IsA("BasePart") and Util.numAttr(inst, "PlotIndex", 0) == plotIndex then
			return inst :: BasePart
		end
	end
	return nil
end

local function boxOf(pl: Placement, def: BuildItems.BuildItemDef, inflate: number): Box
	local sx, sz = def.size.x, def.size.z
	local hw: number, hd: number
	if pl.r % 2 == 1 then
		local d = (sx + sz) / math.sqrt(2) / 2
		hw, hd = d, d
	elseif pl.r % 4 == 2 then
		hw, hd = sz / 2, sx / 2
	else
		hw, hd = sx / 2, sz / 2
	end
	return {
		minX = pl.x - hw - inflate, maxX = pl.x + hw + inflate,
		minY = pl.y, maxY = pl.y + def.size.y,
		minZ = pl.z - hd - inflate, maxZ = pl.z + hd + inflate,
	}
end

local function overlaps(a: Box, b: Box): boolean
	return a.minX < b.maxX and a.maxX > b.minX and a.minY < b.maxY and a.maxY > b.minY and a.minZ < b.maxZ and a.maxZ > b.minZ
end

-- DoorPath part as a box in BuildVolume-local coords (floor-relative y).
local function doorBox(volume: BasePart, door: BasePart): Box
	local minX, maxX, minY, maxY, minZ, maxZ = math.huge, -math.huge, math.huge, -math.huge, math.huge, -math.huge
	local floorY = -volume.Size.Y / 2
	for _, sx in { -1, 1 } do
		for _, sy in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local world = door.CFrame:PointToWorldSpace(Vector3.new(sx, sy, sz) * door.Size / 2)
				local l = volume.CFrame:PointToObjectSpace(world)
				minX, maxX = math.min(minX, l.X), math.max(maxX, l.X)
				minY, maxY = math.min(minY, l.Y - floorY), math.max(maxY, l.Y - floorY)
				minZ, maxZ = math.min(minZ, l.Z), math.max(maxZ, l.Z)
			end
		end
	end
	return { minX = minX, maxX = maxX, minY = minY, maxY = maxY, minZ = minZ, maxZ = maxZ }
end

------------------------------------------------------------------ ownership / caps
local function ownedCount(p: Types.PlayerProfile, def: BuildItems.BuildItemDef): number
	if def.functional then
		return p.season.denGear[def.id] or 0
	end
	local f = p.permanent.furniture[def.id]
	return if f then f.count else 0
end

local function placedCount(list: { Placement }, itemId: string, exceptPid: number?): number
	local n = 0
	for _, pl in list do
		if pl.itemId == itemId and pl.pid ~= exceptPid then
			n += 1
		end
	end
	return n
end

local function categoryCount(list: { Placement }, category: string, exceptPid: number?): number
	local n = 0
	for _, pl in list do
		local def = BuildItems.Items[pl.itemId]
		if def and def.category == category and pl.pid ~= exceptPid then
			n += 1
		end
	end
	return n
end

-- Full placement check. exceptPid = the item being moved.
local function validate(player: Player, p: Types.PlayerProfile, list: { Placement }, pl: Placement, exceptPid: number?): Types.ErrorCode?
	local def = BuildItems.Items[pl.itemId]
	local plot = Util.numAttr(player, "DenPlotIndex", 0)
	local volume = volumeOf(plot, "BuildVolume")
	if not def or not volume then
		return "BuildInvalid"
	end
	if pl.r < 0 or pl.r >= Constants.BUILD_ROT_STEPS then
		return "BuildInvalid"
	end
	local box = boxOf(pl, def, 0)
	local half = volume.Size / 2
	if box.minX < -half.X or box.maxX > half.X or box.minZ < -half.Z or box.maxZ > half.Z
		or box.minY < 0 or box.maxY > volume.Size.Y then
		return "BuildInvalid"
	end
	local door = volumeOf(plot, "DoorPath")
	if door and def.layer ~= "Wall" and overlaps(box, doorBox(volume, door)) then
		return "BuildInvalid"
	end
	local isSafe = def.category == "Safe"
	for _, other in list do
		local odef = BuildItems.Items[other.itemId]
		if odef and other.pid ~= exceptPid then
			local sameLayer = (LAYERS[odef.layer] or 0) == (LAYERS[def.layer] or 0)
			local clearance = if isSafe or odef.category == "Safe" then Constants.SAFE_FRONT_CLEAR else 0
			if (sameLayer or clearance > 0) and overlaps(boxOf(pl, def, if isSafe then clearance else 0),
				boxOf(other, odef, if odef.category == "Safe" then clearance else 0)) then
				return "BuildInvalid"
			end
		end
	end
	-- ownership: one more placed copy than owned is only allowed for a move of an existing placement
	if placedCount(list, def.id, exceptPid) + 1 > ownedCount(p, def) then
		return "NotOwner"
	end
	local basement = ShopService.ownsPass(player, "BurrowBasement")
	local total = #list - (if exceptPid then 1 else 0) + 1
	if total > Formulas.buildItemCap(p.season.den.denLevel, basement) then
		return "BuildCap"
	end
	local cozy = def.cozyPoints
	for _, other in list do
		local odef = BuildItems.Items[other.itemId]
		if odef and other.pid ~= exceptPid then
			cozy += odef.cozyPoints
		end
	end
	if cozy > Constants.COZY_BUDGET then
		return "BuildCap"
	end
	if def.functional then
		local cap = Formulas.functionalCap(def.category, p.season.den.denLevel, basement)
		if cap and categoryCount(list, def.category, exceptPid) + 1 > cap then
			return "BuildCap"
		end
	end
	return nil
end

------------------------------------------------------------------ rendering
local function denFolder(plot: number): Folder
	local f = rendered[plot]
	if f and f.Parent then
		f:ClearAllChildren()
		return f
	end
	local root = workspace:FindFirstChild("RuntimeDens")
	if not root then
		local made = Instance.new("Folder")
		made.Name = "RuntimeDens"
		made.Parent = workspace
		root = made
	end
	local folder = Instance.new("Folder")
	folder.Name = "Den_" .. plot
	folder.Parent = root
	rendered[plot] = folder
	return folder
end

function BuildService.clear(plot: number)
	local f = rendered[plot]
	if f then
		f:Destroy()
		rendered[plot] = nil
	end
end

function BuildService.render(player: Player)
	local p = DataService.get(player)
	local plot = Util.numAttr(player, "DenPlotIndex", 0)
	local volume = volumeOf(plot, "BuildVolume")
	if not p or plot <= 0 or not volume then
		return
	end
	local folder = denFolder(plot)
	local list = BuildService.placements(p)
	local usedByItem: { [string]: number } = {}
	for _, pl in list do
		local def = BuildItems.Items[pl.itemId]
		if def then
			usedByItem[def.id] = (usedByItem[def.id] or 0) + 1
			local ghost = def.functional and usedByItem[def.id] > ownedCount(p, def)
			local part = Instance.new("Part")
			part.Name = def.id .. "_" .. pl.pid
			part.Anchored = true
			part.Size = Vector3.new(def.size.x, def.size.y, def.size.z)
			part.CFrame = volume.CFrame * CFrame.new(pl.x, -volume.Size.Y / 2 + pl.y + def.size.y / 2, pl.z)
				* CFrame.Angles(0, math.rad(45 * pl.r), 0)
			part.Transparency = if ghost then 0.7 else 0
			part.CanCollide = not ghost and def.layer == "Floor"
			part.Color = if def.functional then Color3.fromRGB(190, 150, 100) else Color3.fromRGB(220, 200, 170)
			part:SetAttribute("PlotIndex", plot)
			part:SetAttribute("Pid", pl.pid)
			part:SetAttribute("ItemId", def.id)
			part:SetAttribute("Category", def.category)
			part:SetAttribute("Ghost", ghost)
			CollectionService:AddTag(part, "PlacedItem")
			part.Parent = folder
			if not ghost then
				if def.category == "Shelf" then
					for slot = 1, Constants.SHELF_SLOTS do
						local s = Instance.new("Part")
						s.Name = "ShelfSlot" .. slot
						s.Anchored = true
						s.CanCollide = false
						s.Size = Vector3.new(def.size.x / Constants.SHELF_SLOTS - 0.2, 0.2, def.size.z)
						s.CFrame = part.CFrame * CFrame.new((slot - 2) * def.size.x / Constants.SHELF_SLOTS, def.size.y / 2, 0)
						s.Transparency = 1
						s:SetAttribute("PlotIndex", plot)
						s:SetAttribute("Pid", pl.pid)
						s:SetAttribute("SlotIndex", slot)
						s:SetAttribute("SnackId", "")
						s:SetAttribute("IsSafeShelf", false)
						CollectionService:AddTag(s, "ShelfSlot")
						s.Parent = part
					end
				elseif def.category == "Safe" then
					part:SetAttribute("SafeTier", def.safeTier or "CookieTin")
					part:SetAttribute("CrackingByUserId", 0)
					part:SetAttribute("CrackEndsAt", 0)
					CollectionService:AddTag(part, "Safe")
				elseif def.category == "Oven" then
					local batch = p.season.kitchen[tostring(pl.pid)]
					part:SetAttribute("RecipeId", if batch then batch.recipeId else "")
					part:SetAttribute("ReadyAt", if batch then batch.readyAt else 0)
					CollectionService:AddTag(part, "Oven")
				elseif def.category == "Trap" then
					part:SetAttribute("TrapType", def.trapType or "")
					part:SetAttribute("Armed", true)
					CollectionService:AddTag(part, "TrapSlot")
				elseif def.category == "Stash" then
					CollectionService:AddTag(part, "Stash")
				end
			end
		end
	end
	Changed.fire(player)
end

-- Placed, non-ghost instance of a pid in the player's den (Safe / Oven parts).
function BuildService.partOf(plot: number, pid: number): BasePart?
	local f = rendered[plot]
	if not f then
		return nil
	end
	for _, child in f:GetChildren() do
		if child:IsA("BasePart") and Util.numAttr(child, "Pid", 0) == pid and not Util.boolAttr(child, "Ghost", false) then
			return child :: BasePart
		end
	end
	return nil
end

function BuildService.placementOf(p: Types.PlayerProfile, pid: number): Placement?
	for _, pl in BuildService.placements(p) do
		if pl.pid == pid then
			return pl
		end
	end
	return nil
end

------------------------------------------------------------------ handlers
local function editAllowed(player: Player): Types.ErrorCode?
	local root = Util.getRoot(player)
	local plot = Util.numAttr(player, "DenPlotIndex", 0)
	if not root or plot <= 0 or not Util.isHollow(root.Position) then
		return "WrongState"
	end
	if Util.team(player) ~= "Bandit" then
		return "WrongTeam"   -- everyone in The Hollow is a Bandit
	end
	if not Util.boolAttr(player, "BuildMode", false) then
		return "WrongState"
	end
	if BuildService.raidLocked(plot) then
		return "Locked"
	end
	return nil
end

local function save(player: Player, p: Types.PlayerProfile, list: { Placement }): boolean
	local items: { string } = {}
	for _, pl in list do
		table.insert(items, BuildService.encode(pl))
	end
	if #items > Constants.BUILD_ITEM_MAX + Constants.BUILD_BASEMENT_ITEMS then
		return false
	end
	local layout: Types.DenLayout = { v = p.permanent.denLayout.v, nextPid = p.permanent.denLayout.nextPid, items = items }
	if #HttpService:JSONEncode(layout) > Constants.LAYOUT_MAX_BYTES then
		return false   -- keep the last good layout
	end
	p.permanent.denLayout = layout
	DataService.markChanged(player, { "permanent", "denLayout" })
	BuildService.render(player)
	return true
end

local function handlePlace(player: Player, payload: Types.BuildPlacePayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	local err = editAllowed(player)
	if err then
		return fail(err)
	end
	local def = BuildItems.Items[payload.itemId]
	if not def then
		return fail("BuildInvalid")
	end
	local list = BuildService.placements(p)
	local pl: Placement = {
		pid = p.permanent.denLayout.nextPid, itemId = def.id, x = payload.x, y = payload.y, z = payload.z,
		r = payload.r, layer = LAYERS[def.layer] or 0,
	}
	local verr = validate(player, p, list, pl, nil)
	if verr then
		return fail(verr)
	end
	table.insert(list, pl)
	p.permanent.denLayout.nextPid += 1
	if not save(player, p, list) then
		p.permanent.denLayout.nextPid -= 1
		return fail("BuildCap")
	end
	if def.category == "Safe" and def.safeTier then
		p.season.safes[tostring(pl.pid)] = { tier = def.safeTier :: any, crumbs = 0, items = {} }
		DataService.markChanged(player, { "season", "safes" })
	end
	return ok({ pid = pl.pid })
end

local function handleMove(player: Player, payload: Types.BuildMovePayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	local err = editAllowed(player)
	if err then
		return fail(err)
	end
	local list = BuildService.placements(p)
	for i, pl in list do
		if pl.pid == payload.pid then
			local moved: Placement = { pid = pl.pid, itemId = pl.itemId, x = payload.x, y = payload.y, z = payload.z, r = payload.r, layer = pl.layer }
			local verr = validate(player, p, list, moved, pl.pid)
			if verr then
				return fail(verr)
			end
			list[i] = moved
			return if save(player, p, list) then ok({ pid = pl.pid }) else fail("BuildCap")
		end
	end
	return fail("NotOwner")
end

local function handleRemove(player: Player, payload: Types.BuildRemovePayload): any
	local p = DataService.get(player)
	if not p then
		return fail("DataNotLoaded")
	end
	local err = editAllowed(player)
	if err then
		return fail(err)
	end
	local list = BuildService.placements(p)
	for i, pl in list do
		if pl.pid == payload.pid then
			local def = BuildItems.Items[pl.itemId]
			local key = tostring(pl.pid)
			local safe = p.season.safes[key]
			if safe and (safe.crumbs > 0 or #safe.items > 0) then
				return fail("NotEligible")   -- empty the safe first
			end
			local batch = p.season.kitchen[key]
			if batch then
				return fail("NotEligible")   -- collect the oven first
			end
			for slotKey in p.season.den.shelves do
				if string.sub(slotKey, 1, #key + 1) == key .. ":" then
					return fail("NotEligible")   -- take the snacks off the shelf first
				end
			end
			table.remove(list, i)
			if not save(player, p, list) then
				return fail("BuildInvalid")
			end
			p.season.safes[key] = nil
			local refund = 0
			if payload.sell and def and def.currency == "Crumbs" then
				if def.functional and (p.season.denGear[def.id] or 0) > 0 then
					p.season.denGear[def.id] -= 1
					refund = math.floor(def.price * Constants.BUILD_SELL_BACK)
				elseif not def.functional then
					local f = p.permanent.furniture[def.id]
					local season = SeasonService.currentId()
					local idx = f and table.find(f.boughtSeason, season)
					if f and idx then
						table.remove(f.boughtSeason, idx)
						f.count -= 1
						refund = math.floor(def.price * Constants.BUILD_SELL_BACK)
					end
				end
			end
			if refund > 0 then
				EconomyService.addBanked(player, refund, "BuildSale", 0)
			end
			DataService.markChanged(player, { "season", "denGear" })
			DataService.markChanged(player, { "permanent", "furniture" })
			BuildService.render(player)
			return ok({ refund = refund })
		end
	end
	return fail("NotOwner")
end

local function handleBuy(player: Player, payload: Types.BuyBuildItemPayload): any
	local p = DataService.get(player)
	local def = BuildItems.Items[payload.itemId]
	local root = Util.getRoot(player)
	if not p or not def or not root then
		return fail("Unavailable")
	end
	if not Util.isHollow(root.Position) or Util.team(player) ~= "Bandit" then
		return fail("WrongState")
	end
	local qty = payload.qty
	local denLv = p.season.den.denLevel
	if def.functional then
		if def.safeTier and denLv < (BuildItems.SafeUnlock[def.safeTier] or 0) then
			return fail("Locked")
		end
		local cap = Formulas.functionalCap(def.category, denLv, ShopService.ownsPass(player, "BurrowBasement"))
		if cap then
			local owned = 0
			for id, n in p.season.denGear do
				local d = BuildItems.Items[id]
				if d and d.category == def.category then
					owned += n
				end
			end
			if owned + qty > cap then
				return fail("BuildCap")
			end
		end
	end
	local cost = def.price * qty
	if def.currency == "Gumdrops" then
		if not EconomyService.spendGumdrops(player, cost) then
			return fail("NotEnoughGumdrops")
		end
	elseif not EconomyService.spendBanked(player, cost) then
		return fail("NotEnoughCrumbs")
	end
	if def.functional then
		p.season.denGear[def.id] = (p.season.denGear[def.id] or 0) + qty
		DataService.markChanged(player, { "season", "denGear" })
	else
		local f = p.permanent.furniture[def.id] or { count = 0, boughtSeason = {} }
		f.count += qty
		if def.currency == "Crumbs" then
			for _ = 1, qty do
				table.insert(f.boughtSeason, SeasonService.currentId())
			end
		end
		p.permanent.furniture[def.id] = f
		DataService.markChanged(player, { "permanent", "furniture" })
	end
	BuildService.render(player)   -- ghosts may come alive
	return ok({ itemId = def.id, qty = qty })
end

------------------------------------------------------------------ lifecycle
local function coordsPayload(v: any, withItem: boolean): { [string]: any }?
	if type(v) ~= "table" then
		return nil
	end
	local m = Constants.BUILD_COORD_MAX
	local x, y, z = RemoteGuard.V.int(v.x, -m, m), RemoteGuard.V.int(v.y, 0, m), RemoteGuard.V.int(v.z, -m, m)
	local r = RemoteGuard.V.int(v.r, 0, Constants.BUILD_ROT_STEPS - 1)
	if not x or not y or not z or not r then
		return nil
	end
	local out: { [string]: any } = { x = x, y = y, z = z, r = r }
	if withItem then
		local itemId = RemoteGuard.V.str(v.itemId)
		if not itemId then
			return nil
		end
		out.itemId = itemId
	else
		local pid = RemoteGuard.V.int(v.pid, 1, 1e6)
		if not pid then
			return nil
		end
		out.pid = pid
	end
	return out
end

function BuildService.init()
	RemoteGuard.onEvent("RequestBuildMode", function(v: any): Types.BuildModePayload?
		local on = if type(v) == "table" then RemoteGuard.V.bool(v.on) else nil
		return if on ~= nil then { on = on } else nil
	end, function(player: Player, payload: Types.BuildModePayload)
		if payload.on then
			local root = Util.getRoot(player)
			local plot = Util.numAttr(player, "DenPlotIndex", 0)
			if not root or plot <= 0 or not Util.isHollow(root.Position) or Util.team(player) ~= "Bandit"
				or BuildService.raidLocked(plot) or CritterService.carryingAnything(player) then
				return
			end
		end
		Util.setAttr(player, "BuildMode", payload.on)
	end)
	RemoteGuard.onInvoke("RequestBuildPlace", function(v: any): Types.BuildPlacePayload?
		return coordsPayload(v, true) :: any
	end, handlePlace)
	RemoteGuard.onInvoke("RequestBuildMove", function(v: any): Types.BuildMovePayload?
		return coordsPayload(v, false) :: any
	end, handleMove)
	RemoteGuard.onInvoke("RequestBuildRemove", function(v: any): Types.BuildRemovePayload?
		if type(v) ~= "table" then
			return nil
		end
		local pid = RemoteGuard.V.int(v.pid, 1, 1e6)
		local sell = RemoteGuard.V.bool(v.sell)
		if not pid or sell == nil then
			return nil
		end
		return { pid = pid, sell = sell }
	end, handleRemove)
	RemoteGuard.onInvoke("RequestBuyBuildItem", function(v: any): Types.BuyBuildItemPayload?
		if type(v) ~= "table" then
			return nil
		end
		local itemId = RemoteGuard.V.str(v.itemId)
		local qty = RemoteGuard.V.int(v.qty, 1, 10)
		if not itemId or not qty then
			return nil
		end
		return { itemId = itemId, qty = qty }
	end, handleBuy)
	Players.PlayerRemoving:Connect(function(player: Player)
		local plot = Util.numAttr(player, "DenPlotIndex", 0)
		if plot > 0 then
			BuildService.clear(plot)
		end
	end)
end

function BuildService.start() end

return BuildService
