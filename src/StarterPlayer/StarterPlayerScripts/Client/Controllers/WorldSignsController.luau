--!strict
-- WorldSignsController (owner feedback #2 C9 / C10 / C11): client-local signs over the invisible gameplay markers,
-- and local visibility of Bandit-only prompts. Display only; the server validates everything.
--
-- PlayerGui.WorldSigns (Folder)
--   Sign_<n> (BillboardGui, Adornee = marker, MaxDistance from config, LightInfluence 0)
--     Plank (header_plank sprite) -> Title (TextLabel "SELL SNACKS" / "TRAVEL"), Sub (TextLabel, marker DisplayName)
-- Markers: tag "SellStation" (Config/SellStations), tag "ExitPoint" (Config/ExitPoints).
-- Prompts with attribute BanditOnly = true (SellStation "Sell snacks", Snack-o-Matic "Crack open") are enabled
-- locally only while the local player's Team attribute is "Bandit" (the server refuses others anyway).
-- Cost: one BillboardGui per marker (~15), no per-frame work; prompt sync runs on team change / prompt shown.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local SellStations = require(ReplicatedStorage.Shared.Config.SellStations)
local ExitPoints = require(ReplicatedStorage.Shared.Config.ExitPoints)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local WorldSignsController = {}

type SignDef = { tag: string, title: string, maxDistance: number, height: number }
local SIGNS: { SignDef } = {
	{ tag = "SellStation", title = "SELL SNACKS", maxDistance = SellStations.SignMaxDistance, height = 8 },
	{ tag = "ExitPoint", title = "TRAVEL", maxDistance = ExitPoints.SignMaxDistance, height = 9 },
}

local folder: Folder
local signs: { [Instance]: BillboardGui } = {}
local banditPrompts: { [ProximityPrompt]: boolean } = {}
local count = 0

------------------------------------------------------------------ signs
local function anchorOf(inst: Instance): BasePart?
	if inst:IsA("BasePart") then
		return inst
	end
	if inst:IsA("Model") then
		return inst.PrimaryPart or inst:FindFirstChildWhichIsA("BasePart", true)
	end
	return nil
end

local function label(props: { [string]: any }, font: Font, size: number, color: Color3): TextLabel
	local lbl: TextLabel = create("TextLabel", {
		BackgroundTransparency = 1,
		FontFace = font,
		TextSize = size,
		TextColor3 = color,
		TextWrapped = false,
	})
	for k, v in props do
		if k ~= "Parent" then
			(lbl :: any)[k] = v
		end
	end
	UiTheme.stroke(lbl, 1, C.Outline)
	lbl.Parent = props.Parent
	return lbl
end

local function addSign(def: SignDef, inst: Instance)
	if signs[inst] or not inst:IsDescendantOf(workspace) then
		return
	end
	local anchor = anchorOf(inst)
	if not anchor then
		return
	end
	count += 1
	local bb: BillboardGui = create("BillboardGui", {
		Name = "Sign_" .. count,
		Adornee = anchor,
		Size = UDim2.fromOffset(180, 58),
		StudsOffsetWorldSpace = Vector3.new(0, def.height, 0),
		MaxDistance = def.maxDistance,
		LightInfluence = 0,
		AlwaysOnTop = false,
		ResetOnSpawn = false,
		Parent = folder,
	})
	local plank: ImageLabel = UiTheme.image("header_plank", {
		Name = "Plank",
		Size = UDim2.fromScale(1, 1),
		Parent = bb,
	})
	label({
		Name = "Title",
		Position = UDim2.fromScale(0, 0.06),
		Size = UDim2.fromScale(1, 0.5),
		Text = def.title,
		ZIndex = plank.ZIndex + 1,
		Parent = plank,
	}, UiTheme.HeaderFont, 20, C.Cream)
	local sub = label({
		Name = "Sub",
		Position = UDim2.fromScale(0, 0.52),
		Size = UDim2.fromScale(1, 0.36),
		Text = "",
		ZIndex = plank.ZIndex + 1,
		Parent = plank,
	}, UiTheme.BodyFont, 13, C.GoldHi)
	local function syncName()
		local v = inst:GetAttribute("DisplayName")
		sub.Text = if type(v) == "string" then v else ""
	end
	syncName()
	inst:GetAttributeChangedSignal("DisplayName"):Connect(syncName)
	signs[inst] = bb
end

local function removeSign(inst: Instance)
	local bb = signs[inst]
	signs[inst] = nil
	if bb then
		bb:Destroy()
	end
end

------------------------------------------------------------------ Bandit-only prompts
local function isBandit(): boolean
	return player:GetAttribute("Team") == "Bandit"
end

local function syncPrompt(prompt: ProximityPrompt)
	prompt.Enabled = isBandit()
end

local function trackPrompt(d: Instance)
	if not d:IsA("ProximityPrompt") or d:GetAttribute("BanditOnly") ~= true then
		return
	end
	local prompt = d :: ProximityPrompt
	if banditPrompts[prompt] then
		return
	end
	banditPrompts[prompt] = true
	syncPrompt(prompt)
	prompt.Destroying:Connect(function()
		banditPrompts[prompt] = nil
	end)
end

local function watchPromptsUnder(inst: Instance)
	for _, d in inst:GetDescendants() do
		trackPrompt(d)
	end
	inst.DescendantAdded:Connect(trackPrompt)
end

local function syncAllPrompts()
	for prompt in banditPrompts do
		if prompt.Parent then
			syncPrompt(prompt)
		else
			banditPrompts[prompt] = nil
		end
	end
end

------------------------------------------------------------------ init
function WorldSignsController.init()
	folder = create("Folder", { Name = "WorldSigns", Parent = player:WaitForChild("PlayerGui") })
	for _, def in SIGNS do
		for _, inst in CollectionService:GetTagged(def.tag) do
			addSign(def, inst)
		end
		CollectionService:GetInstanceAddedSignal(def.tag):Connect(function(inst: Instance)
			addSign(def, inst)
		end)
		CollectionService:GetInstanceRemovedSignal(def.tag):Connect(removeSign)
	end

	-- Sell prompts live under SellStation markers; the Snack-o-Matic is a direct child of workspace.
	for _, inst in CollectionService:GetTagged("SellStation") do
		watchPromptsUnder(inst)
	end
	CollectionService:GetInstanceAddedSignal("SellStation"):Connect(watchPromptsUnder)
	workspace.ChildAdded:Connect(function(child: Instance)
		if child:GetAttribute("HeistMachine") == true then
			watchPromptsUnder(child)
		end
	end)
	for _, child in workspace:GetChildren() do
		if child:GetAttribute("HeistMachine") == true then
			watchPromptsUnder(child)
		end
	end
	-- Fallback for any other BanditOnly prompt: hide it the first time it shows.
	ProximityPromptService.PromptShown:Connect(function(prompt: ProximityPrompt)
		trackPrompt(prompt)
	end)
	player:GetAttributeChangedSignal("Team"):Connect(syncAllPrompts)
end

return WorldSignsController
