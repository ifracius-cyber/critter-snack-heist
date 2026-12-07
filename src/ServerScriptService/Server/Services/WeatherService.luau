--!strict
-- WeatherService (owner feedback #2 D15, Config/Weather, CONTRACTS §8p). Cosmetic weather picker, both places.
-- Every Weather.StayMin..StayMax seconds picks a weather from the place's weighted pool (never the same one twice
-- in a row when the pool has more than one) and sets workspace attributes:
--   Weather      string  Clear | Windy | Rain | Fog
--   WeatherSince number  workspace:GetServerTimeNow() at the change (clients blend from it)
-- Studio test hook: workspace attribute WeatherLock (string, a preset name) is applied at once and holds.
-- No remotes, no gameplay effect. Day/night needs no server: clients compute it from server time.
local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Weather = require(ReplicatedStorage.Shared.Config.Weather)
local PlaceRole = require(ReplicatedStorage.Shared.PlaceRole)

local WeatherService = {}

local rng = Random.new()

local function set(name: string)
	if Workspace:GetAttribute("Weather") ~= name then
		Workspace:SetAttribute("Weather", name)
		Workspace:SetAttribute("WeatherSince", Workspace:GetServerTimeNow())
	end
end

local function pick(pool: { [string]: number }, current: string?): string
	local total, n = 0, 0
	for name, w in pool do
		if name ~= current and Weather.Presets[name] then
			total += w
			n += 1
		end
	end
	if n == 0 then
		return current or "Clear"
	end
	local r = rng:NextNumber() * total
	for name, w in pool do
		if name ~= current and Weather.Presets[name] then
			r -= w
			if r <= 0 then
				return name
			end
		end
	end
	return current or "Clear"
end

function WeatherService.init()
	set("Clear")
end

function WeatherService.start()
	if not Weather.Enabled then
		return
	end
	local pool = Weather.Pools[if PlaceRole.kind == "Hollow" then "Hollow" else "City"] or Weather.Pools.City
	Workspace:GetAttributeChangedSignal("WeatherLock"):Connect(function()
		local lock = Workspace:GetAttribute("WeatherLock")
		if type(lock) == "string" and Weather.Presets[lock] then
			set(lock)
		end
	end)
	task.spawn(function()
		while true do
			task.wait(rng:NextNumber(Weather.StayMin, Weather.StayMax))
			local lock = Workspace:GetAttribute("WeatherLock")
			if type(lock) == "string" and Weather.Presets[lock] then
				set(lock)
			else
				set(pick(pool, Workspace:GetAttribute("Weather") :: string?))
			end
		end
	end)
end

return WeatherService
