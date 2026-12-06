--!strict
-- Actor: "a player or an AI bot" (CONTRACTS v2 §8d). Bots are not real Players, so they are represented by a small
-- proxy table that quacks like a Player for the parts our services use:
--   fields   Name, DisplayName, UserId (negative), Character, Parent (ReplicatedStorage.Bots while alive, else nil),
--            CharacterAdded (BindableEvent.Event)
--   methods  GetAttribute / SetAttribute / GetAttributes / GetAttributeChangedSignal / FindFirstChild /
--            IsA("Player") = true / Kick (no-op) / IsFriendsWith (false)
-- Attributes live on a backing Configuration ReplicatedStorage.Bots.<Name> so clients can read them (HUD, board,
-- overhead tag) exactly like Player attributes. The same rule code (CombatService, PickupService, RangerService, ...)
-- runs for both; only network sends (FireClient) and DataStore saves skip bots (Util.fireClient, DataService).
-- This module has no service dependencies (Util/RemoteGuard/DataService require it).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

export type BotProxy = Player   -- typed as Player so every service signature accepts it unchanged

local Actor = {}

local bots: { any } = {}
local byId: { [number]: any } = {}
local byChar: { [Instance]: any } = {}

local function botsFolder(): Folder
	local f = ReplicatedStorage:FindFirstChild("Bots")
	if f and f:IsA("Folder") then
		return f :: Folder
	end
	local nf = Instance.new("Folder")
	nf.Name = "Bots"
	nf.Parent = ReplicatedStorage
	return nf
end
Actor.botsFolder = botsFolder

local BotMethods = {}
function BotMethods.GetAttribute(self: any, name: string): any
	return self._inst:GetAttribute(name)
end
function BotMethods.SetAttribute(self: any, name: string, value: any)
	self._inst:SetAttribute(name, value)
end
function BotMethods.GetAttributes(self: any): { [string]: any }
	return self._inst:GetAttributes()
end
function BotMethods.GetAttributeChangedSignal(self: any, name: string): RBXScriptSignal
	return self._inst:GetAttributeChangedSignal(name)
end
function BotMethods.FindFirstChild(self: any, name: string): Instance?
	return self._inst:FindFirstChild(name)
end
function BotMethods.IsA(_self: any, className: string): boolean
	return className == "Player" or className == "Instance"
end
function BotMethods.Kick(_self: any, _msg: string?) end
function BotMethods.IsFriendsWith(_self: any, _userId: number): boolean
	return false
end
function BotMethods.IsDescendantOf(self: any, inst: Instance): boolean
	return self.Parent ~= nil and (inst == game or inst == ReplicatedStorage)
end
local BotMeta = { __index = BotMethods, __tostring = function(self: any): string
	return self.Name
end }

-- Creates a bot proxy. userId must be negative and unique. Call Actor.setCharacter once its model exists.
function Actor.newBot(name: string, userId: number): Player
	assert(userId < 0, "bot userId must be negative")
	local inst = Instance.new("Configuration")
	inst.Name = name
	inst:SetAttribute("IsBot", true)
	inst:SetAttribute("UserId", userId)
	inst:SetAttribute("DisplayName", name)
	local added = Instance.new("BindableEvent")
	local proxy: any = setmetatable({
		__bot = true,
		_inst = inst,
		_added = added,
		Name = name,
		DisplayName = name,
		UserId = userId,
		Character = nil,
		Parent = nil,
		CharacterAdded = added.Event,
	}, BotMeta)
	inst.Parent = botsFolder()
	proxy.Parent = inst.Parent
	table.insert(bots, proxy)
	byId[userId] = proxy
	return proxy :: Player
end

function Actor.setCharacter(bot: Player, model: Model?)
	local b: any = bot
	if b.Character then
		byChar[b.Character] = nil
	end
	b.Character = model
	if model then
		byChar[model] = b
		b._added:Fire(model)
	end
end

-- Removes the bot from every lookup (call after DataService.removeBot so ProfileReleasing listeners still see it).
function Actor.removeBot(bot: Player)
	local b: any = bot
	local i = table.find(bots, b)
	if i then
		table.remove(bots, i)
	end
	byId[b.UserId] = nil
	if b.Character then
		byChar[b.Character] = nil
	end
	b.Parent = nil
	b._inst:Destroy()
	b._added:Destroy()
end

function Actor.isBot(x: any): boolean
	return type(x) == "table" and rawget(x, "__bot") == true
end

-- Real Players + live bots (rule loops: targeting, alarms, state refresh). Network loops keep Players:GetPlayers().
function Actor.all(): { Player }
	local list: { Player } = Players:GetPlayers()
	for _, b in bots do
		if b.Parent then
			table.insert(list, b :: Player)
		end
	end
	return list
end

function Actor.bots(): { Player }
	local list: { Player } = {}
	for _, b in bots do
		if b.Parent then
			table.insert(list, b :: Player)
		end
	end
	return list
end

function Actor.byUserId(userId: number): Player?
	if userId < 0 then
		local b = byId[userId]
		return if b and b.Parent then b :: Player else nil
	end
	return Players:GetPlayerByUserId(userId)
end

function Actor.fromCharacter(model: Instance?): Player?
	if not model then
		return nil
	end
	local b = byChar[model]
	if b and b.Parent then
		return b :: Player
	end
	if model:IsA("Model") then
		return Players:GetPlayerFromCharacter(model)
	end
	return nil
end

-- Backing Configuration of a bot (client-visible attributes), nil for real players.
function Actor.instanceOf(bot: Player): Configuration?
	local b: any = bot
	if Actor.isBot(b) then
		return b._inst
	end
	return nil
end

return Actor
