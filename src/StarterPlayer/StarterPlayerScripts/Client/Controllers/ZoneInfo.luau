--!strict
-- ZoneInfo: read-only client mirror of every heist site for the world rings (ZoneRingController) and the map
-- (MapController). Never writes game state.
--   * Zone list = Config/Zones + Config/MapView.zones + every HeistZone-tagged model (so zones placed later by the
--     world-builder appear automatically when their model streams in / is added).
--   * State = HeistZone attributes State/NextStateAt or ZoneStateChanged {zoneId, state, nextStateAt}; until one
--     arrives the deterministic cycle (Constants ZONE_OPEN/CLOSING/RESTOCK + Zones.cycleOffset, the same formula as
--     ZoneService.stateAt) fills in so far-away rings still read correctly.
--   * Anchor = Tag "ZoneRingAnchor" (BasePart/Attachment with ZoneId, exact) > EntranceFront marker
--     (Interactables.V2Markers.ZoneMarkers.<zoneId>) + ring height > ZoneVolume base + volumeHeight > MapView fallback.
--     Anchors are cached once seen so a streamed-out zone keeps its ring/pin.
--   * Locked = player's den level (snapshot season.den.denLevel) < UnlockDenLevel attribute / config.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")

local Controllers = script.Parent
local Net = require(Controllers.Net)
local DataController = require(Controllers.DataController)
local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local ZonesConfig = require(Shared.Config.Zones)
local MapView = require(Shared.Config.MapView)

local ZoneInfo = {}

export type Zone = {
	id: string,
	name: string,
	color: Color3,
	icon: number?,
	anchor: Vector3,
	anchorExact: boolean, -- came from a live marker (not the config fallback)
	unlock: number,
	tier: number,
	offset: number,
	state: string?, -- server-reported state ("Open" | "Closing" | "Restocking")
	nextAt: number,
}

export type Status = {
	phase: "open" | "restock" | "locked",
	state: string,
	left: number, -- seconds until the phase ends
	frac: number, -- arc fill: OPEN = time left / open length, RESTOCK = time served / restock length
	clock: string, -- "1:04"
	label: string, -- under-ring label: clock, or "Lv 5" when locked
	detail: string, -- tooltip line: "Open 1:04" / "Restocks in 0:54" / "Unlocks at Den lvl 5"
}

local K: any = Constants
local OPEN = tonumber(K.ZONE_OPEN) or 210
local CLOSING = tonumber(K.ZONE_CLOSING) or 30
local RESTOCK = tonumber(K.ZONE_RESTOCK) or 60
local PERIOD = OPEN + CLOSING + RESTOCK

local zones: { [string]: Zone } = {}
local order: { string } = {}
local addedListeners: { (Zone) -> () } = {}
local autoColor = 0

function ZoneInfo.formatClock(seconds: number): string
	seconds = math.max(0, math.ceil(seconds))
	return string.format("%d:%02d", seconds // 60, seconds % 60)
end

local function humanize(zoneId: string): string
	local s = string.gsub(zoneId, "^zone_", "")
	s = string.gsub(s, "_", " ")
	return (string.gsub(s, "(%a)([%w]*)", function(a: string, b: string): string
		return string.upper(a) .. b
	end))
end

local function sortOrder()
	table.sort(order, function(a: string, b: string): boolean
		local za, zb = zones[a], zones[b]
		if za.unlock ~= zb.unlock then
			return za.unlock < zb.unlock
		end
		return za.id < zb.id
	end)
end

local function ensure(zoneId: string): Zone
	local z = zones[zoneId]
	if z then
		return z
	end
	local cfg: any = (ZonesConfig :: any)[zoneId]
	local style = MapView.zones[zoneId]
	local color: Color3
	if style then
		color = style.color
	else
		autoColor += 1
		color = MapView.autoColors[(autoColor - 1) % #MapView.autoColors + 1]
	end
	z = {
		id = zoneId,
		name = if cfg then cfg.displayName else (MapView.names[zoneId] or humanize(zoneId)),
		color = color,
		icon = if style then style.icon else nil,
		anchor = if style then style.fallback else Vector3.zero,
		anchorExact = false,
		unlock = if cfg then cfg.unlockDenLevel else (MapView.defaultUnlock[zoneId] or 0),
		tier = if cfg then cfg.tier else 1,
		offset = if cfg then cfg.cycleOffset else 0,
		state = nil,
		nextAt = 0,
	}
	zones[zoneId] = z
	table.insert(order, zoneId)
	sortOrder()
	for _, fn in addedListeners do
		task.spawn(fn, z)
	end
	return z
end

local function markerAnchor(zoneId: string): Vector3?
	for _, inst in CollectionService:GetTagged("ZoneRingAnchor") do
		if inst:GetAttribute("ZoneId") == zoneId then
			if inst:IsA("BasePart") then
				return inst.Position
			elseif inst:IsA("Attachment") then
				return inst.WorldPosition
			end
		end
	end
	local ia = workspace:FindFirstChild("Interactables")
	local v2 = ia and ia:FindFirstChild("V2Markers")
	local zm = v2 and v2:FindFirstChild("ZoneMarkers")
	local folder = zm and zm:FindFirstChild(zoneId)
	local entrance = folder and folder:FindFirstChild("EntranceFront")
	if entrance and entrance:IsA("BasePart") then
		return entrance.Position + Vector3.new(0, MapView.ring.height, 0)
	end
	return nil
end

local function fromModel(model: Instance)
	local id = model:GetAttribute("ZoneId")
	if type(id) ~= "string" or id == "" then
		return
	end
	local z = ensure(id)
	local dn = model:GetAttribute("DisplayName")
	if type(dn) == "string" and dn ~= "" then
		z.name = dn
	end
	local ul = model:GetAttribute("UnlockDenLevel")
	if type(ul) == "number" then
		z.unlock = ul
		sortOrder()
	end
	local tier = model:GetAttribute("Tier")
	if type(tier) == "number" then
		z.tier = tier
	end
	local st, at = model:GetAttribute("State"), model:GetAttribute("NextStateAt")
	if type(st) == "string" and type(at) == "number" and at > 0 then
		z.state, z.nextAt = st, at
	end
	local exact = markerAnchor(id)
	if exact then
		z.anchor, z.anchorExact = exact, true
	elseif model:IsA("Model") then
		local vol = model.PrimaryPart or model:FindFirstChild("ZoneVolume")
		if vol and vol:IsA("BasePart") then
			local base = vol.Position - Vector3.new(0, vol.Size.Y / 2, 0)
			z.anchor, z.anchorExact = base + Vector3.new(0, MapView.ring.volumeHeight, 0), true
		end
	end
end

local function watchModel(model: Instance)
	fromModel(model)
	for _, attr in { "State", "NextStateAt", "DisplayName", "UnlockDenLevel" } do
		model:GetAttributeChangedSignal(attr):Connect(function()
			fromModel(model)
		end)
	end
end

-- Deterministic cycle (mirrors ZoneService.stateAt) for zones with no server report yet.
local function cycleAt(z: Zone, t: number): (string, number)
	local tt = (t - z.offset) % PERIOD
	local start = t - tt
	if tt < OPEN then
		return "Open", start + OPEN
	elseif tt < OPEN + CLOSING then
		return "Closing", start + OPEN + CLOSING
	end
	return "Restocking", start + PERIOD
end

function ZoneInfo.denLevel(): number
	local v = DataController.get({ "season", "den", "denLevel" })
	return if type(v) == "number" then v else 0
end

function ZoneInfo.status(z: Zone, now: number?): Status
	local t = now or workspace:GetServerTimeNow()
	local state, endsAt = z.state, z.nextAt
	if not state or endsAt <= t - 1 then
		state, endsAt = cycleAt(z, t)
	end
	local left = math.max(0, endsAt - t)
	if ZoneInfo.denLevel() < z.unlock then
		return {
			phase = "locked",
			state = state :: string,
			left = left,
			frac = 0,
			clock = "",
			label = "Lv " .. z.unlock,
			detail = "Unlocks at Den lvl " .. z.unlock,
		}
	end
	local clock = ZoneInfo.formatClock(left)
	if state == "Restocking" then
		return {
			phase = "restock",
			state = state :: string,
			left = left,
			frac = math.clamp(1 - left / RESTOCK, 0, 1),
			clock = clock,
			label = clock,
			detail = "Restocks in " .. clock,
		}
	end
	-- Open + Closing read as one OPEN phase counting down to the restock.
	local untilRestock = if state == "Closing" then left else left + CLOSING
	local total = OPEN + CLOSING
	local c2 = ZoneInfo.formatClock(untilRestock)
	return {
		phase = "open",
		state = state :: string,
		left = untilRestock,
		frac = math.clamp(untilRestock / total, 0, 1),
		clock = c2,
		label = c2,
		detail = if state == "Closing" then "Closing  " .. c2 else "Open  " .. c2,
	}
end

function ZoneInfo.list(): { Zone }
	local out = {}
	for _, id in order do
		table.insert(out, zones[id])
	end
	return out
end

function ZoneInfo.get(zoneId: string): Zone?
	return zones[zoneId]
end

-- fn(zone) for every zone now and every zone added later.
function ZoneInfo.onAdded(fn: (Zone) -> ())
	table.insert(addedListeners, fn)
	for _, id in order do
		task.spawn(fn, zones[id])
	end
end

local started = false
function ZoneInfo.init()
	if started then
		return
	end
	started = true
	for id in ZonesConfig :: any do
		ensure(id)
	end
	for id in MapView.zones do
		ensure(id)
	end
	for _, m in CollectionService:GetTagged("HeistZone") do
		watchModel(m)
	end
	CollectionService:GetInstanceAddedSignal("HeistZone"):Connect(watchModel)
	-- New-shop entrance markers / explicit ring anchors may stream in after their zone model.
	local function reanchor(inst: Instance)
		local id = inst:GetAttribute("ZoneId")
		if type(id) == "string" and zones[id] then
			local exact = markerAnchor(id)
			if exact then
				zones[id].anchor, zones[id].anchorExact = exact, true
			end
		end
	end
	CollectionService:GetInstanceAddedSignal("ZoneRingAnchor"):Connect(reanchor)
	Net.on("ZoneStateChanged", function(payload: any)
		if type(payload) == "table" and type(payload.zoneId) == "string" and type(payload.state) == "string" then
			local z = ensure(payload.zoneId)
			z.state = payload.state
			z.nextAt = tonumber(payload.nextStateAt) or 0
		end
	end)
	-- EntranceFront markers carry ZoneId too: pick them up as they stream in.
	task.spawn(function()
		local ia = workspace:WaitForChild("Interactables", 30)
		local v2 = ia and ia:WaitForChild("V2Markers", 30)
		if v2 then
			v2.DescendantAdded:Connect(function(d: Instance)
				if d.Name == "EntranceFront" then
					reanchor(d)
				end
			end)
			for _, d in v2:GetDescendants() do
				if d.Name == "EntranceFront" then
					reanchor(d)
				end
			end
		end
	end)
end

return ZoneInfo
