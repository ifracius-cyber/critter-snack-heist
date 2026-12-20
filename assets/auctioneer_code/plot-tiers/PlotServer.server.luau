--!strict
-- PlotServer (Script, ServerScriptService.Plots): gives every player a lot with their plot tier's house, upgrades
-- it in place, and puts the lot back up for sale when they leave.
-- Plot tiers (Mustafa OK 2026-12-20): ReplicatedStorage.PlotTiers. The player's tier is the PlotTier attribute.
-- HOOK (Gunnu): load PlotTier from the profile before or after the player joins (changing it re-places the
-- house), and save it; BuildService.Economy pays for upgrades.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local ServerStorage = game:GetService("ServerStorage")
local Equipment = require(script.Parent:WaitForChild("EquipmentService"))
local PlotTiers = require(ReplicatedStorage:WaitForChild("PlotTiers"))
local BuildService = require(ServerScriptService:WaitForChild("BuildService")) :: any

local templates = ServerStorage:WaitForChild("AssetLibrary"):WaitForChild("Plots")
local plots = workspace:WaitForChild("Map"):WaitForChild("Plots"):GetChildren()
table.sort(plots, function(a, b)
	return a:GetAttribute("Number") < b:GetAttribute("Number")
end)

local remotes = ReplicatedStorage:FindFirstChild("PlotRemotes") or Instance.new("Folder")
remotes.Name = "PlotRemotes"
remotes.Parent = ReplicatedStorage
local function remote(name: string): RemoteEvent
	local r = remotes:FindFirstChild(name) or Instance.new("RemoteEvent")
	r.Name = name
	r.Parent = remotes
	return r :: RemoteEvent
end
local upgradeStarted = remote("UpgradeStarted") -- (plot, newTier, seconds) to everyone: scaffolding moment
local upgradeFinished = remote("UpgradeFinished") -- (plot, newTier) to everyone: confetti + banner
local upgradeDenied = remote("UpgradeDenied") -- (message) to the one player

local busy: { [Model]: boolean } = {}

local function tierOf(player: Player): number
	local t = player:GetAttribute("PlotTier")
	return if typeof(t) == "number" then math.clamp(math.floor(t), 1, PlotTiers.MAX) else 1
end

-- The highest built template at or below the tier (tiers 3-5 are added one by one).
local function templateFor(tier: number): (string, number)
	for t = tier, 1, -1 do
		local def = PlotTiers.get(t)
		if def and templates:FindFirstChild(def.template) then
			return def.template, t
		end
	end
	return "StarterHouse", 1
end

local function place(plot: Model, templateName: string): Model
	local old = plot:FindFirstChild("Contents")
	if old then
		old:Destroy()
	end
	local new = templates[templateName]:Clone()
	new.Name = "Contents"
	new:PivotTo(plot:GetPivot())
	new.Parent = plot
	return new
end

-- Gives the plot a build zone for every space this tier has, and none it doesn't. The garage zone lives on
-- every plot; new spaces come from the template's TierZones folder. Going up the ladder spaces only grow.
local function applyZones(plot: Model, contents: Model, tier: number)
	local def = PlotTiers.get(tier)
	local zones = plot:FindFirstChild("BuildZones")
	if not def or not zones then
		return
	end
	for _, z in zones:GetChildren() do
		if z.Name ~= "garage" and def.spaces[z.Name] == nil then
			z:Destroy() -- left over from a previous owner on a higher tier
		end
	end
	local source = contents:FindFirstChild("TierZones")
	for space, cap in def.spaces do
		local zone = zones:FindFirstChild(space) :: BasePart?
		if not zone and source then
			local proto = source:FindFirstChild(space) :: BasePart?
			if proto then
				local garage = zones:FindFirstChild("garage") :: BasePart?
				local z = proto:Clone()
				z.Anchored, z.CanCollide, z.CanTouch = true, false, false
				z.CanQuery = if garage then garage.CanQuery else false
				z.Transparency = 1
				z.Parent = zones
				zone = z
			end
		end
		if zone then
			zone:SetAttribute("ItemCap", cap)
		end
	end
	if source then
		source:Destroy() -- the live zones are on the plot; the template copies are only blueprints
	end
end

local function dress(plot: Model, player: Player, tier: number): Model
	local templateName, built = templateFor(tier)
	local contents = place(plot, templateName)
	local sign = contents:FindFirstChild("OwnerSign", true)
	local label = sign and sign:FindFirstChild("Label", true)
	if label and label:IsA("TextLabel") then
		label.Text = player.DisplayName .. "'s Auctions"
	end
	Equipment.setup(contents, player)
	applyZones(plot, contents, built)
	plot:SetAttribute("PlotTier", built)
	-- the upgrade sign shows what the next tier is, or switches off at the top
	local nextDef = PlotTiers.get(built + 1)
	local upgradeSign = contents:FindFirstChild("UpgradeSign", true)
	local prompt = upgradeSign and upgradeSign:FindFirstChild("UpgradePrompt", true) :: ProximityPrompt?
	if prompt then
		if nextDef and templates:FindFirstChild(nextDef.template) then
			prompt.ObjectText = "Next: " .. nextDef.name
			prompt.ActionText = "Upgrade (" .. PlotTiers.formatCost(nextDef) .. ")"
			prompt.Enabled = true
		else
			prompt.Enabled = false
		end
	end
	return contents
end

local function plotOf(player: Player): Model?
	for _, plot in plots do
		if plot:GetAttribute("OwnerUserId") == player.UserId then
			return plot
		end
	end
	return nil
end

local function claim(player: Player): Model?
	local plot = plotOf(player)
	if plot then
		return plot
	end
	for _, free in plots do
		if free:GetAttribute("OwnerUserId") == 0 then
			free:SetAttribute("OwnerUserId", player.UserId)
			player:SetAttribute("PlotNumber", free:GetAttribute("Number"))
			player:SetAttribute("IsLive", false)
			dress(free, player, tierOf(player))
			return free
		end
	end
	warn("[Plots] No free lot for " .. player.Name .. ". Set the server size to " .. #plots .. ".")
	return nil
end

local function sendHome(player: Player, character: Model)
	local plot = plotOf(player)
	local contents = plot and plot:FindFirstChild("Contents")
	local spot = contents and contents:FindFirstChild("SpawnSpot")
	local root = character:WaitForChild("HumanoidRootPart", 10)
	if not spot or not root or not character.Parent then
		return
	end
	task.wait() -- let the default spawn finish first
	character:PivotTo((spot :: BasePart).CFrame * CFrame.new(0, 3.5, 0))
end

local function upgrade(player: Player)
	local plot = plotOf(player)
	if not plot or busy[plot] then
		return
	end
	if player:GetAttribute("IsLive") then
		upgradeDenied:FireClient(player, "End your stream before upgrading.")
		return
	end
	local current = (plot:GetAttribute("PlotTier") :: number?) or 1
	local nextDef = PlotTiers.get(current + 1)
	if not nextDef or not templates:FindFirstChild(nextDef.template) then
		upgradeDenied:FireClient(player, "You're at the top tier for now!")
		return
	end
	local economy = BuildService.Economy
	if economy.getFollowers(player) < nextDef.followers then
		upgradeDenied:FireClient(player, string.format("You need %d followers for the %s.", nextDef.followers, nextDef.name))
		return
	end
	if not economy.spend(player, nextDef.cash) then
		upgradeDenied:FireClient(player, string.format("You need $%d for the %s.", nextDef.cash, nextDef.name))
		return
	end
	busy[plot] = true
	player:SetAttribute("PlotTier", nextDef.tier) -- HOOK: Gunnu saves this
	upgradeStarted:FireAllClients(plot, nextDef.tier, PlotTiers.UPGRADE_SECONDS)
	task.delay(PlotTiers.UPGRADE_SECONDS, function()
		if plot:GetAttribute("OwnerUserId") == player.UserId then
			dress(plot, player, nextDef.tier)
			upgradeFinished:FireAllClients(plot, nextDef.tier)
		end
		busy[plot] = nil
	end)
end

-- Every plot's Contents carries an upgrade sign prompt; only the owner's trigger counts.
local function hook(plot: Model, d: Instance)
	if d:IsA("ProximityPrompt") and d.Name == "UpgradePrompt" then
		d.Triggered:Connect(function(player)
			if plot:GetAttribute("OwnerUserId") == player.UserId then
				upgrade(player)
			end
		end)
	end
end
for _, plot in plots do
	plot.DescendantAdded:Connect(function(d)
		hook(plot, d)
	end)
	for _, d in plot:GetDescendants() do
		hook(plot, d)
	end
end

local function added(player: Player)
	claim(player)
	-- the profile may load the saved tier after the lot was handed out: re-place the house to match
	player:GetAttributeChangedSignal("PlotTier"):Connect(function()
		local plot = plotOf(player)
		if plot and not busy[plot] and tierOf(player) ~= plot:GetAttribute("PlotTier") then
			dress(plot, player, tierOf(player))
		end
	end)
	player.CharacterAdded:Connect(function(character)
		sendHome(player, character)
	end)
	if player.Character then
		sendHome(player, player.Character)
	end
end

Players.PlayerAdded:Connect(added)
for _, player in Players:GetPlayers() do
	task.spawn(added, player)
end

Players.PlayerRemoving:Connect(function(player)
	local plot = plotOf(player)
	if plot then
		plot:SetAttribute("OwnerUserId", 0)
		plot:SetAttribute("PlotTier", nil)
		busy[plot] = nil
		place(plot, "EmptyLot")
	end
end)
