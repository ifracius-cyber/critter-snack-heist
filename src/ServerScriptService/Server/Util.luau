--!strict
-- Server helpers: signals, tag cache (world lookup only via CollectionService), attributes, volumes, notifications.
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Types = require(ReplicatedStorage.Shared.Types)
local Constants = require(ReplicatedStorage.Shared.Constants)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local PlaceRole = require(ReplicatedStorage.Shared.PlaceRole)
local Actor = require(script.Parent.Actor)

export type Signal<T> = {
	connect: (fn: (T) -> ()) -> (),
	fire: (value: T) -> (),
}

local Util = {}

------------------------------------------------------------------ signals
-- Listeners run synchronously in connection order; errors are isolated per listener.
function Util.signal(): Signal<any>
	local listeners: { (any) -> () } = {}
	local sig: Signal<any> = {
		connect = function(fn: (any) -> ())
			table.insert(listeners, fn)
		end,
		fire = function(value: any)
			for _, fn in listeners do
				local ok, err = pcall(fn, value)
				if not ok then
					warn("[Signal] listener error: " .. tostring(err))
				end
			end
		end,
	}
	return sig
end

------------------------------------------------------------------ tags
local tagCache: { [string]: { Instance } } = {}

-- Live list of instances with `tag` (do not mutate).
function Util.tagged(tag: string): { Instance }
	local existing = tagCache[tag]
	if existing then
		return existing
	end
	local list: { Instance } = CollectionService:GetTagged(tag)
	tagCache[tag] = list
	CollectionService:GetInstanceAddedSignal(tag):Connect(function(inst: Instance)
		if not table.find(list, inst) then
			table.insert(list, inst)
		end
	end)
	CollectionService:GetInstanceRemovedSignal(tag):Connect(function(inst: Instance)
		local i = table.find(list, inst)
		if i then
			table.remove(list, i)
		end
	end)
	return list
end

function Util.hasTag(inst: Instance, tag: string): boolean
	return CollectionService:HasTag(inst, tag)
end

------------------------------------------------------------------ attributes
function Util.numAttr(inst: Instance, name: string, default: number): number
	local v = inst:GetAttribute(name)
	if type(v) == "number" then
		return v
	end
	return default
end

function Util.strAttr(inst: Instance, name: string, default: string): string
	local v = inst:GetAttribute(name)
	if type(v) == "string" then
		return v
	end
	return default
end

function Util.boolAttr(inst: Instance, name: string, default: boolean): boolean
	local v = inst:GetAttribute(name)
	if type(v) == "boolean" then
		return v
	end
	return default
end

-- Write only when changed (avoids needless replication).
function Util.setAttr(inst: Instance, name: string, value: any)
	if inst:GetAttribute(name) ~= value then
		inst:SetAttribute(name, value)
	end
end

------------------------------------------------------------------ time
function Util.now(): number
	return workspace:GetServerTimeNow()
end

function Util.unix(): number
	return DateTime.now().UnixTimestamp
end

------------------------------------------------------------------ characters & geometry
function Util.getRoot(player: Player): BasePart?
	local char = player.Character
	if not char then
		return nil
	end
	local root = char:FindFirstChild("HumanoidRootPart")
	if root and root:IsA("BasePart") then
		return root :: BasePart
	end
	return nil
end

function Util.getHumanoid(player: Player): Humanoid?
	local char = player.Character
	if not char then
		return nil
	end
	return char:FindFirstChildOfClass("Humanoid")
end

function Util.pivotOf(inst: Instance): CFrame?
	if inst:IsA("PVInstance") then
		return (inst :: PVInstance):GetPivot()
	end
	return nil
end

-- Volume of a tagged instance: a BasePart, or a Model's PrimaryPart / child "Volume" part / bounding box.
function Util.volumeOf(inst: Instance): (CFrame?, Vector3?)
	if inst:IsA("BasePart") then
		local part = inst :: BasePart
		return part.CFrame, part.Size
	end
	if inst:IsA("Model") then
		local model = inst :: Model
		local primary: BasePart? = model.PrimaryPart
		if not primary then
			local vol = model:FindFirstChild("Volume")
			if vol and vol:IsA("BasePart") then
				primary = vol :: BasePart
			end
		end
		if primary then
			return primary.CFrame, primary.Size
		end
		local cf, size = model:GetBoundingBox()
		return cf, size
	end
	return nil, nil
end

function Util.contains(inst: Instance, pos: Vector3, margin: number?): boolean
	local cf, size = Util.volumeOf(inst)
	if not cf or not size then
		return false
	end
	local rel = cf:PointToObjectSpace(pos)
	local m = margin or 0
	return math.abs(rel.X) <= size.X / 2 + m and math.abs(rel.Y) <= size.Y / 2 + m and math.abs(rel.Z) <= size.Z / 2 + m
end

function Util.inTagged(tag: string, pos: Vector3, margin: number?): Instance?
	for _, inst in Util.tagged(tag) do
		if Util.contains(inst, pos, margin) then
			return inst
		end
	end
	return nil
end

-- The Hollow = hub (HollowSafeZone) + Burrow Ring. Rangers can't act and critters are Safe here.
function Util.inHollow(pos: Vector3): boolean
	return Util.inTagged("HollowSafeZone", pos) ~= nil or Util.inTagged("BurrowRing", pos) ~= nil
end

-- Place-aware: true when pos is in The Hollow (Hollow place, or the Hollow volumes of an AllInOne graybox).
function Util.isHollow(pos: Vector3): boolean
	if PlaceRole.kind == "Hollow" then
		return true
	end
	return PlaceRole.allInOne and Util.inHollow(pos)
end

-- Place-aware: true when pos is in Crumbton.
function Util.isCity(pos: Vector3): boolean
	return PlaceRole.kind == "City" and not (PlaceRole.allInOne and Util.inHollow(pos))
end

-- Within radius of any tagged instance's pivot.
function Util.nearAnyTagged(tag: string, pos: Vector3, radius: number): boolean
	return Util.nearestTagged(tag, pos, radius) ~= nil
end

-- No-combat zones (SPEC §2.1): Plaza, NoCombatZone volumes, Tunnel Lobby, the Hollow hub, and 15 studs around
-- PenExit / RespawnPoint / TrolleyStop. (Den plots in The Hollow are handled by CombatService Home Defense.)
function Util.inNoCombat(pos: Vector3): boolean
	if Util.inTagged("PlazaSafeZone", pos) or Util.inTagged("NoCombatZone", pos) or Util.inTagged("TunnelLobby", pos)
		or Util.inTagged("HollowSafeZone", pos) then
		return true
	end
	local r = Constants.NO_COMBAT_RADIUS
	return Util.nearAnyTagged("PenExit", pos, r) or Util.nearAnyTagged("RespawnPoint", pos, r)
		or Util.nearAnyTagged("TrolleyStop", pos, r)
end

------------------------------------------------------------------ teams / crews
function Util.team(player: Player): string
	return Util.strAttr(player, "Team", "Civilian")
end

function Util.sameCrew(a: Player, b: Player): boolean
	local ca = Util.strAttr(a, "CrewId", "")
	return ca ~= "" and ca == Util.strAttr(b, "CrewId", "")
end

function Util.crewmates(player: Player): { Player }
	local list: { Player } = {}
	for _, other in Actor.all() do
		if other ~= player and Util.sameCrew(player, other) then
			table.insert(list, other)
		end
	end
	return list
end

-- Nearest tagged instance whose pivot is within `range` of pos.
function Util.nearestTagged(tag: string, pos: Vector3, range: number): Instance?
	local best: Instance? = nil
	local bestDist = range
	for _, inst in Util.tagged(tag) do
		local pivot = Util.pivotOf(inst)
		if pivot then
			local d = (pivot.Position - pos).Magnitude
			if d <= bestDist then
				best = inst
				bestDist = d
			end
		end
	end
	return best
end

function Util.playerNearTagged(player: Player, tag: string, range: number): Instance?
	local root = Util.getRoot(player)
	if not root then
		return nil
	end
	return Util.nearestTagged(tag, root.Position, range + Constants.RANGE_SLACK)
end

function Util.characters(): { Instance }
	local list: { Instance } = {}
	for _, plr in Actor.all() do   -- players + bots (LOS exclusions)
		if plr.Character then
			table.insert(list, plr.Character)
		end
	end
	return list
end

-- Line of sight ignoring `exclude` and non-collidable parts.
function Util.losClear(from: Vector3, to: Vector3, exclude: { Instance }): boolean
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = exclude
	params.RespectCanCollide = true
	return workspace:Raycast(from, to - from, params) == nil
end

------------------------------------------------------------------ tables
function Util.deepCopy(v: any): any
	if type(v) ~= "table" then
		return v
	end
	local out = {}
	for k, x in v do
		out[k] = Util.deepCopy(x)
	end
	return out
end

local function isArray(t: { [any]: any }): boolean
	return #t > 0 or next(t) == nil
end

-- Fill missing keys from template (dictionaries only; arrays are kept as-is). Fixes type-mismatched values.
function Util.reconcile(target: { [any]: any }, template: { [any]: any })
	for k, v in template do
		local cur = target[k]
		if cur == nil or type(cur) ~= type(v) then
			target[k] = Util.deepCopy(v)
		elseif type(cur) == "table" and not isArray(v) then
			Util.reconcile(cur, v)
		end
	end
end

function Util.shuffle(list: { any })
	for i = #list, 2, -1 do
		local j = math.random(1, i)
		list[i], list[j] = list[j], list[i]
	end
end

function Util.pushRing(list: { string }, id: string)
	table.insert(list, id)
	while #list > Constants.RING_BUFFER do
		table.remove(list, 1)
	end
end

------------------------------------------------------------------ server state & notifications
function Util.serverState(): Configuration
	local existing = ReplicatedStorage:FindFirstChild("ServerState")
	if existing and existing:IsA("Configuration") then
		return existing :: Configuration
	end
	local cfg = Instance.new("Configuration")
	cfg.Name = "ServerState"
	cfg.Parent = ReplicatedStorage
	return cfg
end

-- FireClient that skips AI bots (Actor proxies have no client). Use for every server -> one-client send.
function Util.fireClient(remote: any, player: Player, ...: any)
	if Actor.isBot(player) then
		return
	end
	remote:FireClient(player, ...)
end

Util.isBot = Actor.isBot

-- player = nil broadcasts to everyone.
function Util.toast(player: Player?, code: string, args: { [string]: string | number }?)
	local payload: Types.ToastPayload = { code = code, args = args }
	local ev = Remotes.event("NotifyToast")
	if player then
		Util.fireClient(ev, player, payload)
	else
		ev:FireAllClients(payload)
	end
end

-- Cosmetic VFX/SFX only (never game state), to players within EFFECT_RANGE.
function Util.effect(effect: string, position: Vector3, userId: number)
	local payload: Types.EffectPayload = { effect = effect, position = position, userId = userId }
	local ev = Remotes.unreliable("NotifyEffect")
	for _, plr in Players:GetPlayers() do
		local root = Util.getRoot(plr)
		if root and (root.Position - position).Magnitude <= Constants.EFFECT_RANGE then
			ev:FireClient(plr, payload)
		end
	end
end

function Util.stub(name: string)
	print(string.format("[%s] TODO: not implemented in MVP-1 build", name))
end

return Util
