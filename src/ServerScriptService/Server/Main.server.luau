--!strict
-- Server bootstrap: build Remotes + ServerState from the registry, then init/start only the services this
-- place runs (Shared/PlaceRole: "City" | "Hollow" | "Assets"). Init runs in dependency order; DataService
-- starts last so ProfileLoaded fires only after every listener is connected.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Remotes = require(Shared.Remotes)
local PlaceRole = require(Shared.PlaceRole)
local Util = require(script.Parent.Util)

local Services = script.Parent.Services
local TelemetryService = require(Services.TelemetryService)
local RemoteGuard = require(Services.RemoteGuard)
local DataService = require(Services.DataService)
local ShopService = require(Services.ShopService)
local EconomyService = require(Services.EconomyService)
local SeasonService = require(Services.SeasonService)
local MovementService = require(Services.MovementService)
local ZoneService = require(Services.ZoneService)
local CritterService = require(Services.CritterService)
local SnackService = require(Services.SnackService)
local GoldenService = require(Services.GoldenService)
local PenService = require(Services.PenService)
local RoleService = require(Services.RoleService)
local RangerService = require(Services.RangerService)
local DenService = require(Services.DenService)
local RaidService = require(Services.RaidService)
local TrapService = require(Services.TrapService)
local CrewService = require(Services.CrewService)
local SocialService = require(Services.SocialService)
local RideService = require(Services.RideService)
local TutorialService = require(Services.TutorialService)
local RewardService = require(Services.RewardService)
local RewardedAdService = require(Services.RewardedAdService)
local LeaderboardService = require(Services.LeaderboardService)

type Service = { name: string, init: () -> (), start: () -> () }

local function svc(name: string, init: () -> (), start: () -> ()): Service
	return { name = name, init = init, start = start }
end

-- Common to every gameplay place, in dependency order.
local core: { Service } = {
	svc("TelemetryService", TelemetryService.init, TelemetryService.start),
	svc("RemoteGuard", RemoteGuard.init, RemoteGuard.start),
	svc("DataService", DataService.init, DataService.start),
	svc("ShopService", ShopService.init, ShopService.start),
	svc("EconomyService", EconomyService.init, EconomyService.start),
	svc("SeasonService", SeasonService.init, SeasonService.start),
	svc("MovementService", MovementService.init, MovementService.start),
	svc("ZoneService", ZoneService.init, ZoneService.start),
	svc("CritterService", CritterService.init, CritterService.start),
	svc("RoleService", RoleService.init, RoleService.start),
	svc("CrewService", CrewService.init, CrewService.start),
	svc("SocialService", SocialService.init, SocialService.start),
	svc("RideService", RideService.init, RideService.start),
	svc("RewardService", RewardService.init, RewardService.start),
	svc("RewardedAdService", RewardedAdService.init, RewardedAdService.start),
	svc("LeaderboardService", LeaderboardService.init, LeaderboardService.start),
}

-- Heists, Rangers, Pen, Golden Snacks.
local city: { Service } = {
	svc("SnackService", SnackService.init, SnackService.start),
	svc("GoldenService", GoldenService.init, GoldenService.start),
	svc("PenService", PenService.init, PenService.start),
	svc("RangerService", RangerService.init, RangerService.start),
	svc("TutorialService", TutorialService.init, TutorialService.start),
}

-- Dens, selling/upgrades (EconomyService in core), raids, traps.
local hollow: { Service } = {
	svc("DenService", DenService.init, DenService.start),
	svc("RaidService", RaidService.init, RaidService.start),
	svc("TrapService", TrapService.init, TrapService.start),
}

local function run(list: { Service }, phase: "init" | "start")
	for _, s in list do
		local fn = if phase == "init" then s.init else s.start
		local ok, err = pcall(fn)
		if not ok then
			warn(string.format("[Main] %s.%s failed: %s", s.name, phase, tostring(err)))
		end
	end
end

-- Remotes + ServerState first: services bind remotes and write ServerState during init.
Remotes.build()
local state = Util.serverState()
state:SetAttribute("ContractVersion", Constants.CONTRACT_VERSION)
state:SetAttribute("PlaceRole", PlaceRole)
for _, attr in { "SeasonId", "SeasonEndsAt", "SnackRushUntil", "SnackRushBuyerUserId", "NextGoldenTickAt", "RangerCount" } do
	if state:GetAttribute(attr) == nil then
		state:SetAttribute(attr, 0)
	end
end
if state:GetAttribute("RangerCap") == nil then
	state:SetAttribute("RangerCap", 1)
end

if PlaceRole == "Assets" then
	print("[Main] Assets library place: no gameplay services started")
	return
end

local active: { Service } = table.clone(core)
local extra = if PlaceRole == "Hollow" then hollow else city
for _, s in extra do
	table.insert(active, s)
end
-- Single-place Studio graybox: workspace attribute "PlaceRole" = "City" also runs the Hollow den services
-- when "AllInOne" is true, so the old one-map loop stays testable until the places are split.
if workspace:GetAttribute("AllInOne") == true and PlaceRole == "City" then
	for _, s in hollow do
		table.insert(active, s)
	end
end

-- DataService starts last.
local dataStart: Service? = nil
local others: { Service } = {}
for _, s in active do
	if s.name == "DataService" then
		dataStart = s
	else
		table.insert(others, s)
	end
end

run(active, "init")
run(others, "start")
if dataStart then
	run({ dataStart }, "start")
end
print(string.format("[Main] %s server ready (contract v%d, %d services)", PlaceRole, Constants.CONTRACT_VERSION, #active))
