--!strict
-- PresenceService (owner decision D4 = B): cross-server "is this player online anywhere?" plus raid/safe alerts.
--  * MemoryStore hash map "Presence_v1": key tostring(userId) -> { placeRole, jobId, at }, heartbeat every 30 s,
--    TTL 90 s. Removed on leave.
--  * Alerts: owner in this server -> NotifyRaidAlert directly; otherwise MessagingService topic "SafeAlert_<userId>"
--    (each server subscribes for its own players). Crewmates in this server get the same alert.
-- Both places run it. Every MemoryStore / MessagingService call is pcall'd (Studio may block them).
local Players = game:GetService("Players")
local MemoryStoreService = game:GetService("MemoryStoreService")
local MessagingService = game:GetService("MessagingService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Remotes = require(Shared.Remotes)
local PlaceRole = require(Shared.PlaceRole)
local SeasonClock = require(Shared.SeasonClock)
local Util = require(script.Parent.Parent.Util)
local Actor = require(script.Parent.Parent.Actor)
local DataService = require(script.Parent.DataService)

local MAP_NAME = "Presence_v1"
local HEARTBEAT = 30
local TTL = 90
local CACHE_TIME = 10

local PresenceService = {}

local map: MemoryStoreHashMap? = nil
local cache: { [number]: { online: boolean, at: number } } = {}
local subscriptions: { [Player]: RBXScriptConnection } = {}

local function write(player: Player)
	if Actor.isBot(player) then
		return   -- bots are only "online" in this server (isOnline checks them locally)
	end
	local m = map
	if not m then
		return
	end
	pcall(function()
		m:SetAsync(tostring(player.UserId), { placeRole = PlaceRole.kind, jobId = game.JobId, at = SeasonClock.unixNow() }, TTL)
	end)
end

-- True if the player has a live session in any server (this one first, then the Presence map, cached 10 s).
function PresenceService.isOnline(userId: number): boolean
	local here = Actor.byUserId(userId)
	if here and DataService.isLoaded(here) then
		return true
	end
	if userId < 0 then
		return false   -- a despawned bot
	end
	local c = cache[userId]
	local now = os.clock()
	if c and now - c.at < CACHE_TIME then
		return c.online
	end
	local m = map
	if not m then
		return false
	end
	local ok, value = pcall(function(): any
		return m:GetAsync(tostring(userId))
	end)
	local online = ok and type(value) == "table" and value.offline ~= true
	cache[userId] = { online = online, at = now }
	return online
end

local function deliver(player: Player, payload: Types.RaidAlertPayload)
	Util.fireClient(Remotes.event("NotifyRaidAlert"), player, payload)
end

-- Alert the den owner (+ crewmates in this server). rushHome = client shows a "Rush home" travel button.
function PresenceService.alertOwner(ownerUserId: number, payload: Types.RaidAlertPayload)
	local owner = Actor.byUserId(ownerUserId)
	if owner or ownerUserId < 0 then
		if not owner then
			return
		end
		deliver(owner, payload)
		for _, mate in Util.crewmates(owner) do
			deliver(mate, payload)
		end
		return
	end
	task.spawn(function()
		pcall(function()
			MessagingService:PublishAsync("SafeAlert_" .. ownerUserId, {
				plotIndex = payload.plotIndex, raiderUserId = payload.raiderUserId, phase = payload.phase,
				endsAt = payload.endsAt, rushHome = true,
			})
		end)
	end)
end

local function subscribe(player: Player)
	if Actor.isBot(player) then
		return
	end
	task.spawn(function()
		local ok, conn = pcall(function(): RBXScriptConnection
			return MessagingService:SubscribeAsync("SafeAlert_" .. player.UserId, function(msg: any)
				local d = msg and msg.Data
				if type(d) ~= "table" or not player.Parent then
					return
				end
				local payload: Types.RaidAlertPayload = {
					plotIndex = tonumber(d.plotIndex) or 0, raiderUserId = tonumber(d.raiderUserId) or 0,
					phase = d.phase, endsAt = tonumber(d.endsAt), rushHome = true,
				}
				deliver(player, payload)
				for _, mate in Util.crewmates(player) do
					deliver(mate, payload)
				end
			end)
		end)
		if ok and conn then
			if player.Parent then
				subscriptions[player] = conn
			else
				conn:Disconnect()
			end
		end
	end)
end

function PresenceService.init()
	local ok, m = pcall(function(): MemoryStoreHashMap
		return MemoryStoreService:GetHashMap(MAP_NAME)
	end)
	if ok then
		map = m
	end
	DataService.ProfileLoaded.connect(function(player: Player)
		task.spawn(write, player)
		subscribe(player)
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		local conn = subscriptions[player]
		subscriptions[player] = nil
		if conn then
			conn:Disconnect()
		end
		local hm = map
		if hm then
			task.spawn(function()
				-- Only clear our own entry: after a teleport the destination may already have written its heartbeat.
				pcall(function()
					hm:UpdateAsync(tostring(player.UserId), function(old: any): any
						if type(old) == "table" and old.jobId == game.JobId then
							return { placeRole = old.placeRole, jobId = game.JobId, at = old.at, offline = true }
						end
						return nil
					end, 10)
				end)
			end)
		end
	end)
end

function PresenceService.start()
	task.spawn(function()
		while true do
			task.wait(HEARTBEAT)
			for _, player in DataService.loadedPlayers() do
				write(player)
			end
		end
	end)
end

return PresenceService
