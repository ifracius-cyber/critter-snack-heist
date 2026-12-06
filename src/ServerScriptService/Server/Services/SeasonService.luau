--!strict
-- SeasonService (CONTRACTS §5.4): weekly rollover on load (load step) and live at SeasonEndsAt.
-- Season id is deterministic (SeasonClock); SeasonMeta_v1 "current" is read once at start as an emergency override.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Types = require(Shared.Types)
local Formulas = require(Shared.Formulas)
local Remotes = require(Shared.Remotes)
local SeasonClock = require(Shared.SeasonClock)
local Economy = require(Shared.Config.Economy)
local Util = require(script.Parent.Parent.Util)
local DataService = require(script.Parent.DataService)
local EconomyService = require(script.Parent.EconomyService)

type Profile = Types.PlayerProfile
type Override = { seasonId: number, endsAt: number }

local SeasonService = {}

-- v2 reset list (SPEC §4.8): the whole season block (Crumbs Loose + Safe, levels, shelves, pantry, jar, safes,
-- rides, gadgets, tools, denGear, charms, kitchen, raids) and the carry block (a Pending carry is discarded; Heat
-- resets). Kept: permanent.* incl. denLayout (functional placements become free ghost blueprints), furniture,
-- robuxRides, skins. Live side effects subscribe to RolledOver: PickupService (carried items vanish), RideService
-- (ride goes home), DenService (den re-render).
local RolledOver: Util.Signal<Player> = Util.signal()
SeasonService.RolledOver = RolledOver   -- live or on-load reset of a player's season block

local override: Override? = nil
local activeSeasonId = 0

function SeasonService.currentId(): number
	local o = override
	if o and SeasonClock.unixNow() < o.endsAt then
		return o.seasonId
	end
	return SeasonClock.current()
end

function SeasonService.endsAt(): number
	local o = override
	if o and SeasonClock.unixNow() < o.endsAt then
		return o.endsAt
	end
	return SeasonClock.endsAt(SeasonClock.current())
end

local function seasonPayload(rolledOver: boolean): Types.SeasonPayload
	return { seasonId = SeasonService.currentId(), endsAt = SeasonService.endsAt(), rolledOver = rolledOver }
end

local function writeServerState()
	local state = Util.serverState()
	state:SetAttribute("SeasonId", SeasonService.currentId())
	state:SetAttribute("SeasonEndsAt", SeasonService.endsAt())
end

-- §5.4 rollover steps 1–5. Steps 3 (Snack Book) and 6 (badges) live elsewhere.
local function rollover(player: Player, p: Profile, live: boolean)
	local old = p.season
	-- 1. auto-grant reached, unclaimed milestones of the old season
	for _, m in Economy.SeasonMilestones do
		if not old.milestonesClaimed[m.id] and old.crumbsEarned >= m.crumbsEarned then
			old.milestonesClaimed[m.id] = true
			p.permanent.shinyCaps += m.caps
			EconomyService:GrantGumdrops(player, m.gumdrops, "SeasonMilestone")
		end
	end
	-- 2. Leftovers
	local leftovers = Formulas.leftovers(old.crumbsEarned)
	-- 4. fresh season block (trap blueprints in permanent are kept)
	local fresh = DataService.defaultSeason(SeasonService.currentId())
	fresh.looseCrumbs = leftovers
	fresh.crumbs = leftovers
	p.season = fresh
	p.carry = DataService.defaultCarry()
	DataService.markChanged(player, { "carry" })
	DataService.markChanged(player, { "season" })
	DataService.markChanged(player, { "permanent", "shinyCaps" })
	-- 5. notify (live only; on load the snapshot carries the new state)
	if live and leftovers > 0 then
		local payout: Types.PayoutPayload = { source = "Leftovers", amount = leftovers, newBalance = fresh.crumbs, wallet = "Banked" }
		Util.fireClient(Remotes.event("NotifyPayout"), player, payout)
	end
	RolledOver.fire(player)
end

function SeasonService.init()
	local ok, value = DataService.kvGet("SeasonMeta_v1", "current")
	if ok and type(value) == "table" and type(value.seasonId) == "number" and type(value.endsAt) == "number" then
		override = { seasonId = value.seasonId, endsAt = value.endsAt }
		warn("[SeasonService] SeasonMeta_v1 override active: season " .. tostring(value.seasonId))
	end
	activeSeasonId = SeasonService.currentId()
	writeServerState()

	DataService.addLoadStep(20, "SeasonRollover", function(player: Player, p: Profile)
		if p.season.seasonId ~= SeasonService.currentId() then
			rollover(player, p, false)
		end
	end)

	DataService.ProfileLoaded.connect(function(player: Player)
		Util.fireClient(Remotes.event("SeasonChanged"), player, seasonPayload(false))
	end)
end

function SeasonService.start()
	Remotes.event("SeasonChanged"):FireAllClients(seasonPayload(false))
	task.spawn(function()
		while true do
			task.wait(1)
			local id = SeasonService.currentId()
			if id ~= activeSeasonId then
				activeSeasonId = id
				writeServerState()
				for _, player in DataService.loadedPlayers() do
					local p = DataService.get(player)
					if p and p.season.seasonId ~= id then
						rollover(player, p, true)
					end
				end
				Remotes.event("SeasonChanged"):FireAllClients(seasonPayload(true))
			end
		end
	end)
end

return SeasonService
