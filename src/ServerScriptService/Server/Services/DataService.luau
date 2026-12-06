--!strict
-- DataService (CONTRACTS §5): session-locked PlayerData_v1 profiles, migrations, reconcile, autosave,
-- PlayerDataChanged delta batching (once per Heartbeat), offline income (§5.3), snapshot + settings remotes.
--
-- ProfileStore is not vendored, so this is a small self-contained session lock on UpdateAsync:
--   record = { v = 1, data = PlayerProfile, lock = { jobId = string, at = unix }? }
-- A lock held by another JobId is respected until it is LOCK_STALE seconds old (autosave refreshes `at`);
-- after LOAD_ATTEMPTS the lock is taken over. A server that finds its lock taken never writes again.
-- Studio with DataStore API access off falls back to an in-memory store.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Constants = require(Shared.Constants)
local Formulas = require(Shared.Formulas)
local SeasonClock = require(Shared.SeasonClock)
local Remotes = require(Shared.Remotes)
local Cosmetics = require(Shared.Config.Cosmetics)
local Util = require(script.Parent.Parent.Util)
local RemoteGuard = require(script.Parent.RemoteGuard)

type Profile = Types.PlayerProfile
type Session = {
	player: Player,
	key: string,
	profile: Profile,
	ready: boolean,
	isNew: boolean,
	dirty: { [string]: { string } },
	raw: { Types.DataDelta },
	saving: boolean,
	released: boolean,
	lost: boolean,
}
type LoadStep = { priority: number, name: string, fn: (Player, Profile) -> () }

export type PassHooks = {
	owns: (Player, string) -> boolean,
	ladderTier: (Player, string) -> number,
	ownedPasses: (Player) -> { [string]: boolean },
	denClubActive: (Player) -> boolean,
}

local STORE_NAME = "PlayerData_v1"
local LOCK_STALE = 120
local LOAD_ATTEMPTS = 6
local LOAD_RETRY_WAIT = 5
local RELEASE_ATTEMPTS = 3
local SHUTDOWN_BUDGET = 25

local DataService = {}

local sessions: { [Player]: Session } = {}
local loadSteps: { LoadStep } = {}
local memoryMode = false
local store: DataStore? = nil
local memoryStores: { [string]: { [string]: any } } = {}
local dataChanged: RemoteEvent? = nil

local ProfileLoaded: Util.Signal<Player> = Util.signal()
local ProfileReleasing: Util.Signal<Player> = Util.signal()
DataService.ProfileLoaded = ProfileLoaded       -- fired once the profile is ready (after load steps)
DataService.ProfileReleasing = ProfileReleasing -- fired on leave / shutdown, before the final save

-- Pass ownership lives in ShopService (higher layer); it fills these in during init.
local passHooks: PassHooks = {
	owns = function(_player: Player, _key: string): boolean
		return false
	end,
	ladderTier = function(_player: Player, _ladder: string): number
		return 1
	end,
	ownedPasses = function(_player: Player): { [string]: boolean }
		return {}
	end,
	denClubActive = function(_player: Player): boolean
		return false
	end,
}
DataService.passHooks = passHooks

------------------------------------------------------------------ migrations (§5.6)
-- Ordered { [fromVersion] = (data) -> data }. Run while version < SCHEMA_VERSION, then Reconcile.
local Migrations: { [number]: (any) -> any } = {}

local function runMigrations(data: any): any
	local v = 1
	if type(data.meta) == "table" and type(data.meta.schemaVersion) == "number" then
		v = data.meta.schemaVersion
	end
	while v < Constants.SCHEMA_VERSION do
		local step = Migrations[v]
		if step then
			data = step(data)
		end
		v += 1
	end
	if type(data.meta) == "table" then
		data.meta.schemaVersion = Constants.SCHEMA_VERSION
	end
	return data
end

------------------------------------------------------------------ defaults (§5.2)
local function defaultSeason(seasonId: number): Types.SeasonBlock
	return {
		seasonId = seasonId,
		crumbs = 0,
		crumbsEarned = 0,
		hibernates = 0,
		den = {
			denLevel = 0,
			bagLevel = 0,
			shelves = { "", "", "", "" },
			traps = { "", "" },
			pantry = {},
			jarCrumbs = 0,
		},
		catches = 0,
		goldenFinds = 0,
		milestonesClaimed = {},
	}
end
DataService.defaultSeason = defaultSeason

local function defaultProfile(): Profile
	local now = SeasonClock.unixNow()
	local species = Cosmetics.Species
	local power: { [string]: number } = {}
	for _, sp in species do
		power[sp] = 1
	end
	return {
		meta = {
			schemaVersion = Constants.SCHEMA_VERSION,
			createdAt = now,
			lastOnlineAt = now,
			lastSaveAt = 0,
			purchaseIds = {},
			giftIds = {},
		},
		season = defaultSeason(SeasonClock.current(now)),
		permanent = {
			snoozeStars = 0,
			shinyCaps = 0,
			snackBook = {},
			cosmetics = {},
			equipped = {},
			species = species[math.random(1, #species)],
			trapsUnlocked = {},
			rangerRank = 1,
			rangerXp = 0,
			snackPass = {
				chapterId = 0, xp = 0, level = 0, premium = false,
				claimedFree = {}, claimedPremium = {},
			},
			giftedPasses = {},
			giftTokens = {},
			seasonBadges = {},
			tutorialStep = 0,
			tutorialDone = false,
			firstHaulPaid = false,
			starterSackBought = false,
			invitedByUserId = 0,
			inviteRewardClaimed = false,
			lastDailyDay = 0,
			lastVipDailyDay = 0,
			lastDenClubDay = 0,
			settings = { reducedMotion = false, musicVolume = 0.6, sfxVolume = 0.8, showKeyHints = true },
			gumdrops = 0,
			pawXp = 0,
			power = power,
			rangerBadge = 1,
		},
	}
end

------------------------------------------------------------------ generic key-value access (memory-aware)
local function memTable(storeName: string): { [string]: any }
	local t = memoryStores[storeName]
	if not t then
		t = {}
		memoryStores[storeName] = t
	end
	return t
end

function DataService.isMemoryMode(): boolean
	return memoryMode
end

function DataService.kvGet(storeName: string, key: string): (boolean, any)
	if memoryMode then
		return true, Util.deepCopy(memTable(storeName)[key])
	end
	local ok, value = pcall(function(): any
		local v = DataStoreService:GetDataStore(storeName):GetAsync(key)
		return v
	end)
	if not ok then
		warn(string.format("[DataService] GetAsync %s/%s failed: %s", storeName, key, tostring(value)))
	end
	return ok, value
end

-- transform(old) returns the new value, or nil to cancel the write.
function DataService.kvUpdate(storeName: string, key: string, transform: (any) -> any): boolean
	if memoryMode then
		local t = memTable(storeName)
		local newValue = transform(Util.deepCopy(t[key]))
		if newValue ~= nil then
			t[key] = Util.deepCopy(newValue)
		end
		return true
	end
	local ok, err = pcall(function()
		DataStoreService:GetDataStore(storeName):UpdateAsync(key, function(old: any)
			return transform(old)
		end)
	end)
	if not ok then
		warn(string.format("[DataService] UpdateAsync %s/%s failed: %s", storeName, key, tostring(err)))
	end
	return ok
end

function DataService.kvSet(storeName: string, key: string, value: any): boolean
	if memoryMode then
		memTable(storeName)[key] = Util.deepCopy(value)
		return true
	end
	local ok, err = pcall(function()
		DataStoreService:GetDataStore(storeName):SetAsync(key, value)
	end)
	if not ok then
		warn(string.format("[DataService] SetAsync %s/%s failed: %s", storeName, key, tostring(err)))
	end
	return ok
end

------------------------------------------------------------------ session lock
local function lockIsForeignAndFresh(old: any, nowU: number): boolean
	return type(old) == "table"
		and type(old.lock) == "table"
		and old.lock.jobId ~= game.JobId
		and nowU - (tonumber(old.lock.at) or 0) < LOCK_STALE
end

-- Returns (acquired, data?) where data is nil for a brand-new player.
local function acquire(key: string): (boolean, any)
	if memoryMode then
		local rec = memTable(STORE_NAME)[key]
		if type(rec) == "table" then
			return true, Util.deepCopy(rec.data)
		end
		return true, nil
	end
	local ds = store :: DataStore
	for attempt = 1, LOAD_ATTEMPTS do
		local blocked = false
		local acquired = false
		local data: any = nil
		local ok, err = pcall(function()
			ds:UpdateAsync(key, function(old: any)
				blocked = false
				acquired = false
				local nowU = SeasonClock.unixNow()
				if attempt < LOAD_ATTEMPTS and lockIsForeignAndFresh(old, nowU) then
					blocked = true
					return nil
				end
				local rec: any = if type(old) == "table" then old else { v = 1 }
				rec.lock = { jobId = game.JobId, at = nowU }
				data = rec.data
				acquired = true
				return rec
			end)
		end)
		if ok and acquired then
			return true, data
		end
		if not ok then
			warn(string.format("[DataService] load %s attempt %d failed: %s", key, attempt, tostring(err)))
		end
		task.wait(LOAD_RETRY_WAIT)
	end
	return false, nil
end

local function releaseLockOnly(key: string)
	if memoryMode then
		return
	end
	pcall(function()
		(store :: DataStore):UpdateAsync(key, function(old: any)
			if type(old) ~= "table" or type(old.lock) ~= "table" or old.lock.jobId ~= game.JobId then
				return nil
			end
			old.lock = nil
			return old
		end)
	end)
end

local function onSessionLost(s: Session)
	s.lost = true
	warn("[DataService] session lock lost for " .. s.key .. "; this server will not save it again")
	if s.player.Parent then
		s.player:Kick("Your den was opened in another server. Please rejoin.")
	end
end

-- Writes the session. release = drop the lock. Saves for one session are serialized.
local function writeSession(s: Session, release: boolean): boolean
	if s.released or s.lost then
		return false
	end
	while s.saving do
		task.wait(0.1)
	end
	if s.released or s.lost then
		return false
	end
	s.saving = true
	s.profile.meta.lastSaveAt = SeasonClock.unixNow()
	local success = false
	if memoryMode then
		memTable(STORE_NAME)[s.key] = { v = 1, data = Util.deepCopy(s.profile) }
		success = true
	else
		local lost = false
		local ok, err = pcall(function()
			(store :: DataStore):UpdateAsync(s.key, function(old: any)
				lost = false
				if type(old) == "table" then
					if type(old.lock) == "table" and old.lock.jobId ~= game.JobId then
						lost = true
						return nil
					end
					-- Schema guard: never downgrade data written by a newer server.
					if type(old.data) == "table" and type(old.data.meta) == "table"
						and (tonumber(old.data.meta.schemaVersion) or 0) > Constants.SCHEMA_VERSION then
						lost = true
						return nil
					end
				end
				local lock = if release then nil else { jobId = game.JobId, at = SeasonClock.unixNow() }
				return { v = 1, data = s.profile, lock = lock }
			end)
		end)
		if not ok then
			warn(string.format("[DataService] save %s failed: %s", s.key, tostring(err)))
		end
		if lost then
			s.saving = false
			onSessionLost(s)
			return false
		end
		success = ok
	end
	if success and release then
		s.released = true
	end
	s.saving = false
	return success
end

------------------------------------------------------------------ public API
function DataService.addLoadStep(priority: number, name: string, fn: (Player, Profile) -> ())
	table.insert(loadSteps, { priority = priority, name = name, fn = fn })
	table.sort(loadSteps, function(a: LoadStep, b: LoadStep): boolean
		return a.priority < b.priority
	end)
end

-- Profile while the session is held (also during load steps). Nil once released.
function DataService.get(player: Player): Profile?
	local s = sessions[player]
	if s and not s.released and not s.lost then
		return s.profile
	end
	return nil
end

function DataService.isLoaded(player: Player): boolean
	local s = sessions[player]
	return s ~= nil and s.ready and not s.released and not s.lost
end

function DataService.isNewProfile(player: Player): boolean
	local s = sessions[player]
	return s ~= nil and s.isNew
end

function DataService.loadedPlayers(): { Player }
	local list: { Player } = {}
	for player, s in sessions do
		if s.ready and not s.released and not s.lost then
			table.insert(list, player)
		end
	end
	return list
end

-- Queue a delta for a profile path, e.g. { "season", "crumbs" }. Sent once per Heartbeat.
function DataService.markChanged(player: Player, path: { string })
	local s = sessions[player]
	if s then
		s.dirty[table.concat(path, ".")] = path
	end
end

-- Queue a delta for a snapshot-root path that isn't in the profile (e.g. { "ownedPasses" }).
function DataService.pushRaw(player: Player, path: { string }, value: any)
	local s = sessions[player]
	if s then
		local d: Types.DataDelta = { path = path, value = value }
		table.insert(s.raw, d)
	end
end

-- Saves now and yields until done (ProcessReceipt uses this). False on failure.
function DataService.saveNow(player: Player): boolean
	local s = sessions[player]
	if not s then
		return false
	end
	return writeSession(s, false)
end

-- (boosted, unboosted) den income per second for this profile, including passes and Power for boosted.
function DataService.denRates(player: Player, p: Profile): (number, number)
	local den = p.season.den
	local base = Formulas.denIncomeBase(Formulas.shelfValueSum(den.shelves), den.denLevel)
	if base <= 0 then
		return 0, 0
	end
	local perm = p.permanent
	local boosted = base
		* Formulas.mStars(perm.snoozeStars)
		* passHooks.ladderTier(player, "DenMult")
		* Formulas.powerDenMult(perm.power[perm.species] or 1)
	return boosted, base
end

------------------------------------------------------------------ derived attributes / leaderstats
local function ensureLeaderstats(player: Player)
	if player:FindFirstChild("leaderstats") then
		return
	end
	local folder = Instance.new("Folder")
	folder.Name = "leaderstats"
	local crumbs = Instance.new("IntValue")
	crumbs.Name = "Crumbs"
	crumbs.Parent = folder
	local stars = Instance.new("IntValue")
	stars.Name = "Stars"
	stars.Parent = folder
	folder.Parent = player
end

local function setStat(player: Player, name: string, value: number)
	local folder = player:FindFirstChild("leaderstats")
	local stat = folder and folder:FindFirstChild(name)
	if stat and stat:IsA("IntValue") then
		local iv = stat :: IntValue
		local v = math.floor(value)
		if iv.Value ~= v then
			iv.Value = v
		end
	end
end

local function refreshDerived(player: Player, p: Profile)
	local perm = p.permanent
	Util.setAttr(player, "Species", perm.species)
	Util.setAttr(player, "Gumdrops", perm.gumdrops)
	Util.setAttr(player, "PawXp", perm.pawXp)
	Util.setAttr(player, "SnoozeStars", perm.snoozeStars)
	Util.setAttr(player, "PowerLevel", perm.power[perm.species] or 1)
	Util.setAttr(player, "RangerBadge", perm.rangerBadge)
	Util.setAttr(player, "RangerRank", perm.rangerRank)
	setStat(player, "Crumbs", p.season.crumbs)
	setStat(player, "Stars", perm.snoozeStars)
end

function DataService.refresh(player: Player)
	local s = sessions[player]
	if s then
		refreshDerived(player, s.profile)
	end
end

------------------------------------------------------------------ offline income (§5.3 step 3)
local function offlineIncome(player: Player, p: Profile)
	local nowU = SeasonClock.unixNow()
	local endT = math.min(nowU, SeasonClock.endsAt(p.season.seasonId))
	local dt = math.clamp(endT - p.meta.lastOnlineAt, 0, Constants.OFFLINE_CAP)
	if dt <= 0 then
		return
	end
	local boosted, base = DataService.denRates(player, p)
	local earned = math.floor(boosted * Constants.OFFLINE_FRACTION * dt)
	local earnedBase = math.floor(base * Constants.OFFLINE_FRACTION * dt)
	if earned <= 0 then
		return
	end
	if passHooks.owns(player, "CrumbJarAutopilot") then
		p.season.crumbs += earned
	else
		p.season.den.jarCrumbs += earned
	end
	p.season.crumbsEarned += earnedBase
end

------------------------------------------------------------------ load / release
local function valueAt(root: any, path: { string }): any
	local node: any = root
	for _, key in path do
		if type(node) ~= "table" then
			return nil
		end
		node = node[key]
	end
	return node
end

local function releasePlayer(player: Player)
	local s = sessions[player]
	if not s or s.released then
		sessions[player] = nil
		return
	end
	if s.ready then
		ProfileReleasing.fire(player)
	end
	s.profile.meta.lastOnlineAt = SeasonClock.unixNow()
	for _ = 1, RELEASE_ATTEMPTS do
		if writeSession(s, true) or s.lost then
			break
		end
		task.wait(2)
	end
	sessions[player] = nil
end

local function loadPlayer(player: Player)
	if sessions[player] then
		return
	end
	local key = "u_" .. player.UserId
	local ok, data = acquire(key)
	if not ok then
		if player.Parent then
			player:Kick("Couldn't load your den, please rejoin")
		end
		return
	end
	if type(data) == "table" and type(data.meta) == "table"
		and (tonumber(data.meta.schemaVersion) or 1) > Constants.SCHEMA_VERSION then
		releaseLockOnly(key)
		if player.Parent then
			player:Kick("Update available, please rejoin")
		end
		return
	end
	local isNew = type(data) ~= "table"
	local raw: any = if isNew then defaultProfile() else data
	raw = runMigrations(raw)
	Util.reconcile(raw, defaultProfile())
	local profile = raw :: Profile

	local s: Session = {
		player = player,
		key = key,
		profile = profile,
		ready = false,
		isNew = isNew,
		dirty = {},
		raw = {},
		saving = false,
		released = false,
		lost = false,
	}
	sessions[player] = s
	if not player.Parent then
		releasePlayer(player)
		return
	end

	for _, step in loadSteps do
		local stepOk, err = pcall(step.fn, player, profile)
		if not stepOk then
			warn(string.format("[DataService] load step %s failed for %s: %s", step.name, key, tostring(err)))
		end
	end
	profile.meta.lastOnlineAt = SeasonClock.unixNow()
	ensureLeaderstats(player)
	refreshDerived(player, profile)
	s.ready = true

	if not player.Parent then
		releasePlayer(player)
		return
	end
	ProfileLoaded.fire(player)
end

------------------------------------------------------------------ lifecycle
function DataService.init()
	RemoteGuard.setLoadedCheck(DataService.isLoaded)
	dataChanged = Remotes.event("PlayerDataChanged")

	local ok, ds = pcall(function(): DataStore
		return DataStoreService:GetDataStore(STORE_NAME)
	end)
	if ok then
		store = ds
		if RunService:IsStudio() then
			local probeOk = pcall(function()
				ds:GetAsync("__studio_probe")
			end)
			if not probeOk then
				memoryMode = true
			end
		end
	else
		memoryMode = true
	end
	if memoryMode then
		warn("[DataService] DataStore unavailable (Studio API access off?); using in-memory profiles")
	end

	DataService.addLoadStep(10, "OfflineIncome", offlineIncome)

	RemoteGuard.onInvoke("RequestPlayerSnapshot", RemoteGuard.V.empty, function(player: Player, _: boolean): any
		local s = sessions[player]
		if not s then
			return RemoteGuard.fail("DataNotLoaded")
		end
		local snapshot: Types.PlayerSnapshot = {
			serverTime = workspace:GetServerTimeNow(),
			season = s.profile.season,
			permanent = s.profile.permanent,
			ownedPasses = passHooks.ownedPasses(player),
			denClubActive = passHooks.denClubActive(player),
			plotIndex = Util.numAttr(player, "DenPlotIndex", 0),
		}
		return snapshot
	end)

	RemoteGuard.onEvent("RequestSaveSettings", function(v: any): Types.Settings?
		if type(v) ~= "table" or type(v.settings) ~= "table" then
			return nil
		end
		local st = v.settings
		local rm = RemoteGuard.V.bool(st.reducedMotion)
		local mv = RemoteGuard.V.num(st.musicVolume)
		local sv = RemoteGuard.V.num(st.sfxVolume)
		local kh = RemoteGuard.V.bool(st.showKeyHints)
		if rm == nil or mv == nil or sv == nil or kh == nil then
			return nil
		end
		return {
			reducedMotion = rm,
			musicVolume = math.clamp(mv, 0, 1),
			sfxVolume = math.clamp(sv, 0, 1),
			showKeyHints = kh,
		}
	end, function(player: Player, settings: Types.Settings)
		local p = DataService.get(player)
		if p then
			p.permanent.settings = settings
		end
	end)
end

function DataService.start()
	Players.PlayerAdded:Connect(function(player: Player)
		loadPlayer(player)
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		local s = sessions[player]
		if s and s.ready then
			releasePlayer(player)
		end
		-- Not ready yet: loadPlayer notices player.Parent == nil and releases itself.
	end)
	for _, player in Players:GetPlayers() do
		task.spawn(loadPlayer, player)
	end

	-- Delta batching: once per Heartbeat.
	RunService.Heartbeat:Connect(function()
		local remote = dataChanged
		if not remote then
			return
		end
		for player, s in sessions do
			if not s.ready or s.released then
				continue
			end
			if next(s.dirty) == nil and #s.raw == 0 then
				continue
			end
			local deltas: { Types.DataDelta } = {}
			for _, path in s.dirty do
				local d: Types.DataDelta = { path = path, value = valueAt(s.profile, path) }
				table.insert(deltas, d)
			end
			for _, d in s.raw do
				table.insert(deltas, d)
			end
			table.clear(s.dirty)
			table.clear(s.raw)
			remote:FireClient(player, deltas)
			refreshDerived(player, s.profile)
		end
	end)

	-- Autosave
	task.spawn(function()
		while true do
			task.wait(Constants.AUTOSAVE_INTERVAL)
			for _, s in sessions do
				if s.ready and not s.saving and not s.released then
					task.spawn(writeSession, s, false)
				end
			end
		end
	end)

	game:BindToClose(function()
		local pending = 0
		for player in sessions do
			pending += 1
			task.spawn(function()
				releasePlayer(player)
				pending -= 1
			end)
		end
		local t0 = os.clock()
		while pending > 0 and os.clock() - t0 < SHUTDOWN_BUDGET do
			task.wait(0.1)
		end
	end)
end

return DataService
