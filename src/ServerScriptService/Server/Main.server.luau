--!strict
-- Server bootstrap (CONTRACTS v2 §1): build Remotes + ServerState from the registry, then init/start only the
-- services this place runs (Shared/PlaceRole: City = Crumbton, Hollow = The Hollow, Assets = library, nothing runs).
-- Init runs in dependency order (lower layers first; higher layers fill the hooks of lower ones during init).
-- DataService starts last so ProfileLoaded fires only after every listener is connected.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Constants = require(Shared.Constants)
local Remotes = require(Shared.Remotes)
local PlaceRole = require(Shared.PlaceRole)
local Util = require(script.Parent.Util)

-- Assets refuses gameplay: nothing below is even required.
Remotes.build()
local state = Util.serverState()
state:SetAttribute("ContractVersion", Constants.CONTRACT_VERSION)
state:SetAttribute("PlaceKind", PlaceRole.kind)
state:SetAttribute("PlaceRole", PlaceRole.kind)   -- v1 name
state:SetAttribute("AllInOne", PlaceRole.allInOne)
for _, attr in { "SeasonId", "SeasonEndsAt", "SnackRushUntil", "SnackRushBuyerUserId", "NextGoldenTickAt", "RangerCount" } do
	if state:GetAttribute(attr) == nil then
		state:SetAttribute(attr, 0)
	end
end
if state:GetAttribute("RangerCap") == nil then
	state:SetAttribute("RangerCap", 1)
end
if PlaceRole.kind == "Assets" then
	print("[Main] Assets library place: no gameplay services started")
	return
end

local Services = script.Parent.Services
type Service = { name: string, init: () -> (), start: () -> () }

local function svc(name: string): Service
	local mod: any = require(Services:FindFirstChild(name) :: ModuleScript)
	return { name = name, init = mod.init, start = mod.start }
end

-- Both places, in dependency order.
local core: { Service } = {
	svc("TelemetryService"),
	svc("RemoteGuard"),
	svc("DataService"),
	svc("ShopService"),
	svc("EconomyService"),
	svc("SeasonService"),
	svc("BatchService"),      -- feedback #3: settlement batches (Config/Batches); RaidService asks canRob
	svc("PresenceService"),
	svc("MovementService"),
	svc("CritterService"),
	svc("RoleService"),
	svc("TransformService"),  -- C7 hold F: Civilian -> Bandit, server-timed (Config/Transform)
	svc("PickupService"),
	svc("HeatService"),
	svc("CombatService"),
	svc("UnderMapService"),   -- F2 A3: sets players back if they slip under the map
	svc("BoundaryService"),   -- island edge: shore current, swim-out loot rule, bot sea barrier (Crumbton only)
	svc("VisionService"),     -- NPC sight ("?" -> "!"): bot Rangers + townsfolk (CONTRACTS §8g); idle where no viewers
	svc("TravelService"),
	svc("RideService"),
	svc("GadgetService"),
	svc("SpinService"),       -- C13 den Spin Machine: earned tickets, server roll (Config/Spins); no purchase path
	svc("CrewService"),
	svc("SocialService"),
	svc("RewardService"),
	svc("RewardedAdService"),
	svc("LeaderboardService"),
	svc("WeatherService"),    -- D15 cosmetic weather pick (workspace Weather/WeatherSince); clients draw it (Config/Weather)
}

-- Crumbton: heist zones, Golden Snacks, Pen, Rangers, tutorial, AI bots.
local city: { Service } = {
	svc("ZoneService"),
	svc("GoldenService"),
	svc("PenService"),
	svc("RangerService"),
	svc("CivilianService"),  -- AI townsfolk: tenants + workers, call the Rangers (CONTRACTS §8g)
	svc("HoldUpService"),    -- kid-safe hold-up of townsfolk ("Paws up!")
	svc("TutorialService"),
	svc("HeistEventService"), -- C11 Big Heists every 30 min (Config/Heists, CONTRACTS §8k)
	svc("BotService"),      -- AI players (Config/Npc.luau); last so every rule service is ready
}

-- The Hollow: dens, Build Mode, raids, safes, kitchen, traps.
local hollow: { Service } = {
	svc("DenService"),
	svc("BuildService"),
	svc("RaidService"),
	svc("SafeService"),
	svc("KitchenService"),
	svc("TrapService"),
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

local active: { Service } = table.clone(core)
local extra = if PlaceRole.kind == "Hollow" then hollow else city
for _, s in extra do
	table.insert(active, s)
end
-- Studio-only: the Hollow place also runs BotService for DevBots / devSpawn raid tests (CONTRACTS §8d #15).
if PlaceRole.kind == "Hollow" and game:GetService("RunService"):IsStudio() then
	table.insert(active, svc("BotService"))
end
-- Single-map Studio graybox: workspace attributes PlaceRole = "City" + AllInOne = true also run the Hollow den
-- services on the same map (Hollow volumes decide which rules apply where).
if PlaceRole.allInOne then
	for _, s in hollow do
		table.insert(active, s)
	end
end

local RemoteGuard = require(Services.RemoteGuard)

-- Registry remotes whose feature is not built yet answer safely (RF -> Unavailable). Each has a TODO owner.
local function stubIfUnbound()
	-- TODO(v2 NibbleService): pantry-door Nibble Lock minigame (server-timed windows, NotifyNibble).
	RemoteGuard.stubEvent("RequestNibble")
	if PlaceRole.kind ~= "Hollow" and not PlaceRole.allInOne then
		-- Hollow-only RemoteFunctions must still answer in Crumbton.
		for _, name in { "RequestBuildPlace", "RequestBuildMove", "RequestBuildRemove", "RequestBuyBuildItem",
			"RequestSafeDeposit", "RequestSafeWithdraw", "RequestInstallCharm", "RequestKitchenStart",
			"RequestKitchenCollect", "RequestSkipOven", "RequestPlaceTrap" } do
			RemoteGuard.stubInvoke(name)
		end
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
stubIfUnbound()
run(others, "start")
if dataStart then
	run({ dataStart }, "start")
end
-- Studio-only playtest bridge to the live (already required) service modules; no-op on live servers.
do
	local live: { [string]: any } = {}
	for _, s in active do
		live[s.name] = require(Services:FindFirstChild(s.name) :: ModuleScript)
	end
	require(script.Parent.DevHooks).install(live)
end
print(string.format("[Main] %s server ready (contract v%d, %d services%s)", PlaceRole.kind, Constants.CONTRACT_VERSION,
	#active, if PlaceRole.allInOne then ", AllInOne" else ""))
