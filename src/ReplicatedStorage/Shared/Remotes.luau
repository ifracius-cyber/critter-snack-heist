--!strict
-- Remote registry (CONTRACTS v2 §3.2, §3.3). The only list of remotes; payloads are documented there.
-- Server: Remotes.build() creates ReplicatedStorage.Remotes; Remotes.get(name) creates on demand.
-- Client: Remotes.get(name) waits for the instance.
-- rate = sustained requests/s for client->server remotes (burst defaults to max(2 x rate, 1)).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

export type RemoteKind = "RE" | "RF" | "URE"
export type RemoteSpec = { kind: RemoteKind, rate: number?, burst: number? }

local Registry: { [string]: RemoteSpec } = {
	------------------------------------------------ client -> server (CONTRACTS v2 §3.2)
	-- pickups / carry
	RequestGrabPickup = { kind = "RE", rate = 4 },        -- v2: replaces RequestGrabSnack
	RequestDropSnack = { kind = "RE", rate = 2 },
	RequestHandOff = { kind = "RE", rate = 2 },
	RequestReturnSnack = { kind = "RE", rate = 4 },
	RequestPendingCarry = { kind = "RF", rate = 0.2 },
	-- selling / economy
	RequestSellSnacks = { kind = "RF", rate = 1 },
	RequestUpgrade = { kind = "RF", rate = 2 },
	RequestHibernate = { kind = "RF", rate = 0.2 },
	RequestSpendGumdrops = { kind = "RF", rate = 2 },
	RequestUpgradePower = { kind = "RF", rate = 2 },
	-- teams / combat / movement
	RequestToggleBandana = { kind = "RE", rate = 1 },    -- parked for real players (C7): bots only
	RequestTransform = { kind = "RE", rate = 4 },        -- C7 hold F: { action = "start" | "cancel" }, server-timed
	RequestAttack = { kind = "RE", rate = 6 },            -- global attack cap 6/s
	RequestHide = { kind = "RE", rate = 1 },
	RequestPopBubble = { kind = "RE", rate = 2 },
	RequestRoleSwap = { kind = "RF", rate = 0.5 },
	RequestNetSwing = { kind = "RE", rate = 2 },
	RequestBubbleShot = { kind = "RE", rate = 1 },
	RequestWhistle = { kind = "RE", rate = 0.5 },
	RequestSprint = { kind = "RE", rate = 1 },
	-- heist depth
	RequestNibble = { kind = "RE", rate = 8 },
	RequestScan = { kind = "RE", rate = 0.5 },
	RequestOpenCrate = { kind = "RF", rate = 1 },
	-- travel
	RequestTravel = { kind = "RF", rate = 0.2 },
	RequestTravelRespond = { kind = "RE", rate = 1 },
	-- gadgets
	RequestGadgetBuy = { kind = "RF", rate = 1 },
	RequestGadgetSell = { kind = "RF", rate = 1 },
	RequestGadgetCraft = { kind = "RF", rate = 0.5 },
	RequestEquipGadget = { kind = "RE", rate = 1 },
	RequestScannerTradeUp = { kind = "RF", rate = 0.5 },
	-- rides
	RequestRide = { kind = "RE", rate = 0.5 },
	RequestBuyRide = { kind = "RF", rate = 0.5 },
	RequestLoadSaddle = { kind = "RE", rate = 1 },
	-- den / raids / safes
	RequestDisplaySnack = { kind = "RE", rate = 4 },
	RequestRemoveDisplay = { kind = "RE", rate = 4 },
	RequestCollectJar = { kind = "RE", rate = 1 },
	RequestPlaceTrap = { kind = "RF", rate = 2 },
	RequestDenLock = { kind = "RE", rate = 0.5 },
	RequestDoorPick = { kind = "RE", rate = 1 },
	RequestRaidGrab = { kind = "RE", rate = 2 },
	RequestBoop = { kind = "RE", rate = 2 },
	RequestSafeDeposit = { kind = "RF", rate = 2 },
	RequestSafeWithdraw = { kind = "RF", rate = 2 },
	RequestSafeCrack = { kind = "RE", rate = 1 },
	RequestInstallCharm = { kind = "RF", rate = 0.5 },
	-- build / kitchen
	RequestBuildMode = { kind = "RE", rate = 0.5 },
	RequestBuildPlace = { kind = "RF", rate = 5 },
	RequestBuildMove = { kind = "RF", rate = 5 },
	RequestBuildRemove = { kind = "RF", rate = 5 },
	RequestBuyBuildItem = { kind = "RF", rate = 2 },
	RequestKitchenStart = { kind = "RF", rate = 1 },
	RequestKitchenCollect = { kind = "RF", rate = 1 },
	RequestSkipOven = { kind = "RF", rate = 1 },          -- D5 = B
	-- social / meta
	RequestPing = { kind = "RE", rate = 0.67, burst = 3 },
	RequestEmote = { kind = "RE", rate = 0.5 },
	RequestCrewInvite = { kind = "RE", rate = 0.33 },
	RequestCrewRespond = { kind = "RE", rate = 1 },
	RequestCrewLeave = { kind = "RE", rate = 0.2 },
	RequestTutorialStep = { kind = "RE", rate = 1 },
	RequestClaimReward = { kind = "RF", rate = 1 },
	RequestRewardedAd = { kind = "RF", rate = 0.2 },
	RequestPlayerSnapshot = { kind = "RF", rate = 0.2 },
	RequestShopCatalog = { kind = "RF", rate = 0.2 },
	RequestPurchase = { kind = "RE", rate = 0.5 },
	RequestSendGift = { kind = "RE", rate = 0.2 },
	RequestSetSpecies = { kind = "RE", rate = 0.5 },
	RequestEquipCosmetic = { kind = "RE", rate = 2 },
	RequestSaveSettings = { kind = "RE", rate = 1 },
	RequestCapShopBuy = { kind = "RF", rate = 1 },
	RequestRedeemCode = { kind = "RF", rate = 0.5, burst = 3 }, -- §8e: {code: string} (1-20 chars)
	RequestHoldUp = { kind = "RE", rate = 4 },            -- §8g: {phase: "Begin"|"End", target: Model?} (townsfolk)
	-- C13 den Spin Machine + gadget levels (CONTRACTS §8l). Earned in play only; there is no purchase path.
	RequestSpin = { kind = "RF", rate = 0.4, burst = 2 },           -- {machine: Instance(tag SpinMachine), gumdrops: boolean?} -> {ok, data = SpinResult}
	RequestGadgetLevelUp = { kind = "RF", rate = 1 },               -- {gadgetType: string, pay: "Crumbs"|"Parts"} -> {ok, data = {gadgetType, level}}
	-- C10 exit points (CONTRACTS §8k). The only player travel path; the server tracks which ExitPoint you stand in.
	RequestExitTravel = { kind = "RF", rate = 0.5, burst = 2 },     -- {exitId: string, dest: string} -> {ok, data = {dest}}

	------------------------------------------------ server -> client (CONTRACTS v2 §3.3)
	PlayerDataChanged = { kind = "RE" },
	ZoneStateChanged = { kind = "RE" },
	NotifyGoldenSnack = { kind = "RE" },
	NotifyCaught = { kind = "RE" },
	NotifyPayout = { kind = "RE" },
	NotifyToast = { kind = "RE" },
	NotifyPing = { kind = "RE" },
	NotifyEmote = { kind = "RE" },
	NotifyCrewInvite = { kind = "RE" },
	SnackRushChanged = { kind = "RE" },
	SeasonChanged = { kind = "RE" },
	NotifyTravel = { kind = "RE" },
	NotifyTravelInvite = { kind = "RE" },
	NotifyNibble = { kind = "RE" },
	NotifyScan = { kind = "RE" },
	NotifyRaidAlert = { kind = "RE" },
	NotifyKO = { kind = "RE" },
	NotifyRangerRadar = { kind = "URE" },
	NotifyEffect = { kind = "URE" },
	-- C10 / C11 (CONTRACTS §8k)
	NotifyExitPoint = { kind = "RE" },    -- ExitPoints.ExitNotify: {phase="Enter"|"Leave", exitId, title?, options?}
	NotifyHeistEvent = { kind = "RE" },   -- Heists.Notify: {phase, kind, siteId, title, position, startsAt, endsAt, ...}
	NotifyHit = { kind = "URE" },
}

local FOLDER_NAME = "Remotes"

local Remotes = {}
Remotes.Registry = Registry

local folderCache: Folder? = nil
local instanceCache: { [string]: Instance } = {}

local function getFolder(): Folder
	local cached = folderCache
	if cached then
		return cached
	end
	local inst: Instance
	if RunService:IsServer() then
		local found = ReplicatedStorage:FindFirstChild(FOLDER_NAME)
		if found then
			inst = found
		else
			local f = Instance.new("Folder")
			f.Name = FOLDER_NAME
			f.Parent = ReplicatedStorage
			inst = f
		end
	else
		inst = ReplicatedStorage:WaitForChild(FOLDER_NAME)
	end
	assert(inst:IsA("Folder"), "ReplicatedStorage.Remotes must be a Folder")
	local folder = inst :: Folder
	folderCache = folder
	return folder
end

local function create(kind: RemoteKind): Instance
	if kind == "RF" then
		return Instance.new("RemoteFunction")
	elseif kind == "URE" then
		return Instance.new("UnreliableRemoteEvent")
	end
	return Instance.new("RemoteEvent")
end

function Remotes.get(name: string): Instance
	local cached = instanceCache[name]
	if cached then
		return cached
	end
	local spec = Registry[name]
	assert(spec ~= nil, "Unknown remote: " .. name)
	local folder = getFolder()
	local inst: Instance
	if RunService:IsServer() then
		local found = folder:FindFirstChild(name)
		if found then
			inst = found
		else
			local made = create(spec.kind)
			made.Name = name
			made.Parent = folder
			inst = made
		end
	else
		inst = folder:WaitForChild(name)
	end
	instanceCache[name] = inst
	return inst
end

function Remotes.event(name: string): RemoteEvent
	local inst = Remotes.get(name)
	assert(inst:IsA("RemoteEvent"), name .. " is not a RemoteEvent")
	return inst :: RemoteEvent
end

function Remotes.func(name: string): RemoteFunction
	local inst = Remotes.get(name)
	assert(inst:IsA("RemoteFunction"), name .. " is not a RemoteFunction")
	return inst :: RemoteFunction
end

function Remotes.unreliable(name: string): UnreliableRemoteEvent
	local inst = Remotes.get(name)
	assert(inst:IsA("UnreliableRemoteEvent"), name .. " is not an UnreliableRemoteEvent")
	return inst :: UnreliableRemoteEvent
end

-- Server bootstrap: create every remote in the registry.
function Remotes.build(): Folder
	assert(RunService:IsServer(), "Remotes.build is server-only")
	local folder = getFolder()
	for name in Registry do
		Remotes.get(name)
	end
	return folder
end

return Remotes
