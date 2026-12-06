--!strict
-- Net: thin client wrapper over Shared/Remotes.luau (CONTRACTS §3).
-- Resolves each remote once and caches it. The client only ever sends intents (Request*).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = require(ReplicatedStorage.Shared.Remotes)

local Net = {}

local cache: { [string]: Instance } = {}

local function resolve(name: string): Instance?
	local hit = cache[name]
	if hit then
		return hit
	end
	local ok, inst = pcall(function(): any
		return (Remotes :: any).get(name)
	end)
	if ok and typeof(inst) == "Instance" then
		cache[name] = inst
		return inst
	end
	-- Defensive fallback if Remotes.get is missing or errors.
	local folder = ReplicatedStorage:WaitForChild("Remotes", 20)
	if folder then
		local child = folder:WaitForChild(name, 20)
		if child then
			cache[name] = child
			return child
		end
	end
	warn(("[Net] remote '%s' not found"):format(name))
	return nil
end

local function fireResolved(inst: Instance, payload: any)
	if inst:IsA("RemoteEvent") then
		(inst :: RemoteEvent):FireServer(payload)
	elseif inst:IsA("UnreliableRemoteEvent") then
		(inst :: UnreliableRemoteEvent):FireServer(payload)
	end
end

-- Fire-and-forget intent. Never yields the caller.
function Net.fire(name: string, payload: any)
	local inst = cache[name]
	if inst then
		fireResolved(inst, payload)
		return
	end
	task.spawn(function()
		local r = resolve(name)
		if r then
			fireResolved(r, payload)
		end
	end)
end

-- Yields. Returns (callSucceeded, result). Never throws.
function Net.invoke(name: string, payload: any): (boolean, any)
	local r = resolve(name)
	if not (r and r:IsA("RemoteFunction")) then
		return false, nil
	end
	local rf = r :: RemoteFunction
	return pcall(function(): any
		return rf:InvokeServer(payload)
	end)
end

-- Listen to a server -> client event. Non-blocking.
function Net.on(name: string, callback: (any) -> ())
	task.spawn(function()
		local r = resolve(name)
		if not r then
			return
		end
		if r:IsA("RemoteEvent") then
			(r :: RemoteEvent).OnClientEvent:Connect(callback)
		elseif r:IsA("UnreliableRemoteEvent") then
			(r :: UnreliableRemoteEvent).OnClientEvent:Connect(callback)
		end
	end)
end

-- Warm the cache so the first intent of a hold flow (Begin) is never reordered after Complete.
function Net.preload(names: { string })
	for _, name in names do
		task.spawn(resolve, name)
	end
end

return Net
