-- LoadCodeSync: swaps the code folders in the open place for the latest version of the private CodeSync model
-- (built by tools/sync/code_to_rbxmx.js, uploaded as a new version of asset 128970115496600 via Open Cloud).
-- Old folders are parked in ServerStorage.PendingAssets.SyncBackup (never deleted). Run in the Edit datamodel.
local IS = game:GetService("InsertService")
local ASSET = 128970115496600

local ver = IS:GetLatestAssetVersionAsync(ASSET)
local m = IS:LoadAssetVersion(ver)
local model = m:FindFirstChild("CodeSync") or m:FindFirstChildWhichIsA("Model")
assert(model, "no CodeSync model in asset version " .. tostring(ver))

local SS = game:GetService("ServerStorage")
local pending = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
pending.Name = "PendingAssets"
pending.Parent = SS
local backup = pending:FindFirstChild("SyncBackup") or Instance.new("Folder")
backup.Name = "SyncBackup"
backup.Parent = pending
local stamp = Instance.new("Folder")
stamp.Name = os.date("!%Y%m%d_%H%M%S")
stamp.Parent = backup

local parents = {
	ReplicatedStorage = game:GetService("ReplicatedStorage"),
	ServerScriptService = game:GetService("ServerScriptService"),
	StarterPlayerScripts = game:GetService("StarterPlayer"):WaitForChild("StarterPlayerScripts"),
}
local report = {}
for _, svcFolder in model:GetChildren() do
	local parent = parents[svcFolder.Name]
	if parent then
		for _, root in svcFolder:GetChildren() do
			local old = parent:FindFirstChild(root.Name)
			if old then
				old.Name = svcFolder.Name .. "_" .. old.Name
				old.Parent = stamp
			end
			root.Parent = parent
			local n = 0
			for _, d in root:GetDescendants() do
				if d:IsA("LuaSourceContainer") then
					n += 1
				end
			end
			table.insert(report, svcFolder.Name .. "." .. root.Name .. "=" .. n)
		end
	end
end
m:Destroy() -- the empty LoadAsset wrapper, not scene content
return "version " .. tostring(ver) .. ": " .. table.concat(report, ", ") .. " (old parked in SyncBackup." .. stamp.Name .. ")"
