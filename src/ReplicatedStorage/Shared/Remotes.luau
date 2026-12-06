--!strict
-- Remote registry (CONTRACTS §3.2, §3.3, §8b, §8c). The only list of remotes.
-- Server: Remotes.build() creates ReplicatedStorage.Remotes; Remotes.get(name) creates on demand.
-- Client: Remotes.get(name) waits for the instance.
-- rate = sustained requests/s for client->server remotes (burst defaults to max(2 x rate, 1)).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

export type RemoteKind = "RE" | "RF" | "URE"
export type RemoteSpec = { kind: RemoteKind, rate: number?, burst: number? }

local Registry: { [string]: RemoteSpec } = {
	------------------------------------------------ client -> server (§3.2)
	RequestGrabSnack = { kind = "RE", rate = 4 },
	RequestDropSnack = { kind = "RE", rate = 2 },
	RequestSellSnacks = { kind = "RF", rate = 1 },
	RequestDisplaySnack = { kind = "RE", rate = 4 },
	RequestRemoveDisplay = { kind = "RE", rate = 4 },
	RequestCollectJar = { kind = "RE", rate = 1 },
	RequestUpgrade = { kind = "RF", rate = 2 },
	RequestPlaceTrap = { kind = "RF", rate = 2 },
	RequestDenLock = { kind = "RE", rate = 0.5 },
	RequestRaidGrab = { kind = "RE", rate = 2 },
	RequestBoop = { kind = "RE", rate = 2 },
	RequestRoleSwap = { kind = "RF", rate = 0.5 },
	RequestNetSwing = { kind = "RE", rate = 2 },
	RequestBubbleShot = { kind = "RE", rate = 1 },
	RequestWhistle = { kind = "RE", rate = 0.5 },
	RequestSprint = { kind = "RE", rate = 1 },
	RequestScurry = { kind = "RE", rate = 1 },
	RequestHide = { kind = "RE", rate = 1 },
	RequestPopBubble = { kind = "RE", rate = 2 },
	RequestHandOff = { kind = "RE", rate = 2 },
	RequestReturnSnack = { kind = "RE", rate = 4 },
	RequestPing = { kind = "RE", rate = 0.67, burst = 3 },
	RequestEmote = { kind = "RE", rate = 0.5 },
	RequestCrewInvite = { kind = "RE", rate = 0.33 },
	RequestCrewRespond = { kind = "RE", rate = 1 },
	RequestCrewLeave = { kind = "RE", rate = 0.2 },
	RequestHibernate = { kind = "RF", rate = 0.2 },
	RequestRide = { kind = "RE", rate = 0.5 },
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
	RequestSpendGumdrops = { kind = "RF", rate = 2 },     -- §8b
	RequestUpgradePower = { kind = "RF", rate = 2 },      -- §8c

	------------------------------------------------ server -> client (§3.3)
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
	NotifyRangerRadar = { kind = "URE" },
	NotifyEffect = { kind = "URE" },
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
