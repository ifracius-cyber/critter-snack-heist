--!strict
-- Deterministic weekly Season from unix time (CONTRACTS §5.4). Season 1 = Mon 2026-01-05 17:00 UTC.
local Constants = require(script.Parent.Constants)

local SeasonClock = {}

function SeasonClock.unixNow(): number
	return DateTime.now().UnixTimestamp
end

function SeasonClock.current(t: number?): number
	local now = t or SeasonClock.unixNow()
	return math.floor((now - Constants.SEASON_EPOCH) / Constants.SEASON_LENGTH) + 1
end

function SeasonClock.startsAt(seasonId: number): number
	return Constants.SEASON_EPOCH + (seasonId - 1) * Constants.SEASON_LENGTH
end

function SeasonClock.endsAt(seasonId: number): number
	return Constants.SEASON_EPOCH + seasonId * Constants.SEASON_LENGTH
end

function SeasonClock.secondsLeft(t: number?): number
	local now = t or SeasonClock.unixNow()
	return math.max(SeasonClock.endsAt(SeasonClock.current(now)) - now, 0)
end

return SeasonClock
