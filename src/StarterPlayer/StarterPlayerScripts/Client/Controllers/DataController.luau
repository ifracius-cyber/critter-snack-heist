--!strict
-- DataController: read-only local mirror of PlayerSnapshot (CONTRACTS §2.1) kept current by
-- PlayerDataChanged deltas ({ path, value }). The server is the authority; the only local write
-- allowed is setLocal() for player preferences (settings) that are also sent to the server.

local Net = require(script.Parent.Net)

export type Path = { string }
export type Listener = (path: Path, value: any) -> ()

local DataController = {}

local state: { [string]: any } = {}
local loaded = false
local listeners: { Listener } = {}
local loadedEvent = Instance.new("BindableEvent")

local function emit(path: Path, value: any)
	for _, fn in table.clone(listeners) do
		task.spawn(fn, path, value)
	end
end

local function setAt(path: Path, value: any)
	if #path == 0 then
		return
	end
	local node: { [string]: any } = state
	for i = 1, #path - 1 do
		local key = path[i]
		local nextNode = node[key]
		if type(nextNode) ~= "table" then
			nextNode = {}
			node[key] = nextNode
		end
		node = nextNode
	end
	node[path[#path]] = value
end

function DataController.get(path: Path): any
	local node: any = state
	for _, key in path do
		if type(node) ~= "table" then
			return nil
		end
		node = node[key]
	end
	return node
end

function DataController.isLoaded(): boolean
	return loaded
end

function DataController.waitForLoad()
	if not loaded then
		loadedEvent.Event:Wait()
	end
end

-- Called with path {} after the full snapshot loads, then once per delta.
function DataController.onChanged(fn: Listener): () -> ()
	table.insert(listeners, fn)
	return function()
		local idx = table.find(listeners, fn)
		if idx then
			table.remove(listeners, idx)
		end
	end
end

-- True if `path` touches `prefix` (either is an ancestor of the other). Empty path = full snapshot.
function DataController.touches(path: Path, prefix: Path): boolean
	for i = 1, math.min(#path, #prefix) do
		if path[i] ~= prefix[i] then
			return false
		end
	end
	return true
end

-- Preferences only (e.g. settings). Never use for currency, levels or anything the server owns.
function DataController.setLocal(path: Path, value: any)
	setAt(path, value)
	emit(path, value)
end

local function applySnapshot(snapshot: { [string]: any })
	state = snapshot
	local wasLoaded = loaded
	loaded = true
	emit({}, state)
	if not wasLoaded then
		loadedEvent:Fire()
	end
end

local function parseSnapshot(res: any): { [string]: any }?
	if type(res) ~= "table" then
		return nil
	end
	if res.ok == false then
		return nil
	end
	if res.ok == true and type(res.data) == "table" then
		res = res.data
	end
	if type(res.season) == "table" or type(res.permanent) == "table" then
		return res
	end
	return nil
end

-- Bootstrap: subscribe to deltas, then RequestPlayerSnapshot (retries while the profile loads).
function DataController.load()
	Net.on("PlayerDataChanged", function(deltas: any)
		-- Deltas before the snapshot are ignored: the snapshot is authoritative and newer.
		if not loaded or type(deltas) ~= "table" then
			return
		end
		for _, delta in deltas do
			if type(delta) == "table" and type(delta.path) == "table" then
				local path: Path = {}
				for _, k in delta.path do
					table.insert(path, tostring(k))
				end
				if #path == 0 then
					-- Full snapshot push (e.g. after Hibernate).
					if type(delta.value) == "table" then
						state = delta.value
						emit(path, state)
					end
				else
					setAt(path, delta.value)
					emit(path, delta.value)
				end
			end
		end
	end)

	task.spawn(function()
		for attempt = 1, 30 do
			local ok, res = Net.invoke("RequestPlayerSnapshot", {})
			local snap = if ok then parseSnapshot(res) else nil
			if snap then
				applySnapshot(snap)
				return
			end
			task.wait(math.min(1 + attempt * 0.5, 5))
		end
		warn("[DataController] could not load player snapshot")
	end)
end

-- Re-request after events that replace much of the profile (season rollover, hibernate).
function DataController.refresh()
	task.spawn(function()
		local ok, res = Net.invoke("RequestPlayerSnapshot", {})
		local snap = if ok then parseSnapshot(res) else nil
		if snap then
			applySnapshot(snap)
		end
	end)
end

return DataController
