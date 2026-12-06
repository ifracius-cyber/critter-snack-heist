--!strict
-- DevHooks: Studio-only test bridge. Modules required from the Studio command bar / MCP execute_luau get their
-- own module instances (separate require cache), so calling services that way tests empty copies. This exposes
-- the LIVE service modules through ServerStorage.DevHook (BindableFunction) for playtest scripts:
--   game.ServerStorage.DevHook:Invoke("PickupService", "giveCarried", player, item, {})
-- Never created outside Studio (RunService:IsStudio()), so it can't exist on live servers.
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local DevHooks = {}

function DevHooks.install(services: { [string]: any })
	if not RunService:IsStudio() then
		return
	end
	local old = ServerStorage:FindFirstChild("DevHook")
	if old then
		old:Destroy()
	end
	local bf = Instance.new("BindableFunction")
	bf.Name = "DevHook"
	bf.OnInvoke = function(serviceName: string, fnName: string, ...: any): any
		-- Bindables copy tables, so profile edits need an explicit setter: ("__profile", "set", player, {"permanent","denUnlocked"}, true)
		if serviceName == "__profile" and fnName == "set" then
			local player, path, value = ...
			local data = services.DataService.get(player)
			assert(data, "DevHook: profile not loaded")
			local node: any = data
			for i = 1, #path - 1 do
				node = node[path[i]]
			end
			node[path[#path]] = value
			services.DataService.markChanged(player, path)
			return true
		end
		local mod = services[serviceName]
		if mod == nil then
			error("DevHook: unknown service " .. tostring(serviceName))
		end
		local fn = mod[fnName]
		if typeof(fn) ~= "function" then
			error("DevHook: " .. serviceName .. "." .. tostring(fnName) .. " is not a function")
		end
		return fn(...)
	end
	bf.Parent = ServerStorage
	print("[DevHooks] ServerStorage.DevHook ready (Studio only)")
end

return DevHooks
