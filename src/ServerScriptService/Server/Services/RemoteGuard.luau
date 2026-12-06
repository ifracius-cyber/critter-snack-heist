--!strict
-- RemoteGuard (CONTRACTS v2 §3.1): loaded check, payload type checks, per-remote token buckets,
-- 30 req/s global cap, strike log (> 200 strikes/min = friendly kick, never a ban).
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Types = require(ReplicatedStorage.Shared.Types)
local Constants = require(ReplicatedStorage.Shared.Constants)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local TelemetryService = require(script.Parent.TelemetryService)
local Actor = require(script.Parent.Parent.Actor)

type Bucket = { tokens: number, last: number }
type Guard = { buckets: { [string]: Bucket }, global: Bucket, strikes: number, windowStart: number }

local RemoteGuard = {}

local guards: { [Player]: Guard } = {}
-- Every registered intent, so AI bots (Actor proxies) can send the SAME intents through the SAME validators,
-- rate buckets and handlers as real clients (RemoteGuard.actAs). Bots never get strikes/kicks.
type Dispatch = { kind: "Event" | "Invoke", validate: (any) -> any, handler: (Player, any) -> any }
local dispatch: { [string]: Dispatch } = {}
local loadedCheck: (Player) -> boolean = function(_player: Player): boolean
	return true
end

local function guardFor(player: Player): Guard
	local g = guards[player]
	if not g then
		local now = os.clock()
		g = {
			buckets = {},
			global = { tokens = Constants.GLOBAL_RATE, last = now },
			strikes = 0,
			windowStart = now,
		}
		guards[player] = g
	end
	return g
end

local function take(bucket: Bucket, rate: number, burst: number): boolean
	local now = os.clock()
	bucket.tokens = math.min(burst, bucket.tokens + (now - bucket.last) * rate)
	bucket.last = now
	if bucket.tokens >= 1 then
		bucket.tokens -= 1
		return true
	end
	return false
end

local function fail(code: Types.ErrorCode): any
	-- `reason` mirrors `err` so §8b/§8c result shapes ({ ok, reason }) read it too.
	return { ok = false, err = code, reason = code }
end

function RemoteGuard.setLoadedCheck(fn: (Player) -> boolean)
	loadedCheck = fn
end

function RemoteGuard.strike(player: Player, reason: string)
	local g = guardFor(player)
	local now = os.clock()
	if now - g.windowStart > 60 then
		g.windowStart = now
		g.strikes = 0
	end
	g.strikes += 1
	TelemetryService.log("Strike", { userId = player.UserId, reason = reason, count = g.strikes })
	if g.strikes > Constants.STRIKE_KICK and player.Parent and not Actor.isBot(player) then
		player:Kick("Connection hiccup! Please rejoin.")
	end
end

local function admit(player: Player, name: string): boolean
	local spec = Remotes.Registry[name]
	local rate = (spec and spec.rate) or 1
	local burst = (spec and spec.burst) or math.max(2 * rate, 1)
	local g = guardFor(player)
	if not take(g.global, Constants.GLOBAL_RATE, Constants.GLOBAL_RATE) then
		RemoteGuard.strike(player, "GlobalRate")
		return false
	end
	local bucket = g.buckets[name]
	if not bucket then
		bucket = { tokens = burst, last = os.clock() }
		g.buckets[name] = bucket
	end
	if not take(bucket, rate, burst) then
		RemoteGuard.strike(player, "Rate:" .. name)
		return false
	end
	return true
end

-- RemoteEvent intent. `validate` returns the typed payload or nil (bad payload = drop + strike).
function RemoteGuard.onEvent<T>(name: string, validate: (any) -> T?, handler: (Player, T) -> ())
	dispatch[name] = { kind = "Event", validate = validate :: any, handler = handler :: any }
	Remotes.event(name).OnServerEvent:Connect(function(player: Player, payload: any)
		if not loadedCheck(player) then
			return
		end
		local value = validate(payload)
		if value == nil then
			RemoteGuard.strike(player, "BadPayload:" .. name)
			return
		end
		if not admit(player, name) then
			return
		end
		handler(player, value)
	end)
end

-- RemoteFunction intent. Handler errors return Unavailable instead of hanging the client.
function RemoteGuard.onInvoke<T>(name: string, validate: (any) -> T?, handler: (Player, T) -> any)
	dispatch[name] = { kind = "Invoke", validate = validate :: any, handler = handler :: any }
	Remotes.func(name).OnServerInvoke = function(player: Player, payload: any): any
		if not loadedCheck(player) then
			return fail("DataNotLoaded")
		end
		local value = validate(payload)
		if value == nil then
			RemoteGuard.strike(player, "BadPayload:" .. name)
			return fail("BadPayload")
		end
		if not admit(player, name) then
			return fail("RateLimited")
		end
		local ok, result = pcall(handler, player, value)
		if not ok then
			warn(string.format("[RemoteGuard] %s handler error: %s", name, tostring(result)))
			return fail("Unavailable")
		end
		return result
	end
end

RemoteGuard.fail = fail

-- AI bot intent (server-side only): same validator, rate bucket and handler as the client remote of that name.
-- Events run in a new thread (like OnServerEvent); invokes return the handler result ({ ok, data } / { ok=false, err }).
function RemoteGuard.actAs(bot: Player, name: string, payload: any): any
	assert(Actor.isBot(bot), "RemoteGuard.actAs is for AI bots only")
	local d = dispatch[name]
	if not d then
		return fail("Unavailable")
	end
	if not loadedCheck(bot) then
		return fail("DataNotLoaded")
	end
	local value = d.validate(payload)
	if value == nil then
		return fail("BadPayload")
	end
	if not admit(bot, name) then
		return fail("RateLimited")
	end
	if d.kind == "Event" then
		task.spawn(d.handler, bot, value)
		return { ok = true }
	end
	local ok, result = pcall(d.handler, bot, value)
	if not ok then
		warn(string.format("[RemoteGuard] bot %s handler error: %s", name, tostring(result)))
		return fail("Unavailable")
	end
	return result
end

function RemoteGuard.forget(player: Player)
	guards[player] = nil
end

function RemoteGuard.ok(data: any): any
	return { ok = true, data = data }
end

------------------------------------------------------------------ validators (runtime type checks)
local V = {}

function V.table(v: any): { [any]: any }?
	if type(v) == "table" then
		return v
	end
	return nil
end

function V.num(v: any): number?
	if type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge then
		return v
	end
	return nil
end

function V.int(v: any, lo: number, hi: number): number?
	local n = V.num(v)
	if n and n % 1 == 0 and n >= lo and n <= hi then
		return n
	end
	return nil
end

function V.bool(v: any): boolean?
	if type(v) == "boolean" then
		return v
	end
	return nil
end

function V.str(v: any, maxLen: number?): string?
	if type(v) == "string" and #v <= (maxLen or Constants.MAX_STRING) then
		return v
	end
	return nil
end

function V.enum(v: any, allowed: { string }): string?
	if type(v) == "string" and table.find(allowed, v) ~= nil then
		return v
	end
	return nil
end

function V.vec(v: any, maxMagnitude: number): Vector3?
	if typeof(v) == "Vector3" then
		local m = v.Magnitude
		if m == m and m <= maxMagnitude then
			return v
		end
	end
	return nil
end

function V.tagged(v: any, className: string, tag: string): Instance?
	if typeof(v) == "Instance" and v:IsA(className) and CollectionService:HasTag(v, tag) then
		return v
	end
	return nil
end

function V.player(v: any): Player?
	if typeof(v) == "Instance" and v:IsA("Player") and v.Parent == Players then
		return v
	end
	if Actor.isBot(v) and v.Parent ~= nil then
		return v   -- only reachable from RemoteGuard.actAs (remote payloads can't carry the proxy table)
	end
	return nil
end

-- Payload must be a table (e.g. `{}` remotes).
function V.empty(v: any): boolean?
	if type(v) == "table" then
		return true
	end
	return nil
end

-- Unit direction vector (±0.02).
function V.dir(v: any): Vector3?
	if typeof(v) == "Vector3" then
		local m = v.Magnitude
		if m == m and m >= 0.98 and m <= 1.02 then
			return v.Unit
		end
	end
	return nil
end

-- Any Instance carrying the tag (class not checked).
function V.taggedAny(v: any, tag: string): Instance?
	if typeof(v) == "Instance" and CollectionService:HasTag(v, tag) then
		return v
	end
	return nil
end

-- Array of ints in [lo, hi], unique, at most maxLen entries.
function V.intList(v: any, lo: number, hi: number, maxLen: number): { number }?
	if type(v) ~= "table" then
		return nil
	end
	local out: { number } = {}
	local seen: { [number]: boolean } = {}
	for _, raw in v do
		local i = V.int(raw, lo, hi)
		if not i or seen[i] or #out >= maxLen then
			return nil
		end
		seen[i] = true
		table.insert(out, i)
	end
	return out
end

RemoteGuard.V = V

-- Remotes in the v2 registry whose feature is not built yet: RF answers Unavailable, RE is ignored.
-- Rate limits and payload-is-a-table checks still apply. Each call site carries a TODO.
function RemoteGuard.stubInvoke(name: string)
	RemoteGuard.onInvoke(name, V.table, function(_player: Player, _payload: { [any]: any }): any
		return fail("Unavailable")
	end)
end

function RemoteGuard.stubEvent(name: string)
	RemoteGuard.onEvent(name, V.table, function(_player: Player, _payload: { [any]: any }) end)
end

function RemoteGuard.init()
	Players.PlayerRemoving:Connect(function(player: Player)
		guards[player] = nil
	end)
end

function RemoteGuard.start() end

return RemoteGuard
