--!strict
-- CritterRig: the ONE place that turns a species template (ServerStorage.CritterRigs.<Species>) into a live critter
-- body, for players, bots, Rangers and townsfolk. Template contract (Config/Critters header):
--   Model "<Species>" with PrimaryPart HumanoidRootPart, Humanoid (+ Animator), the 15 R15 _Geo MeshParts renamed to
--   their R15 names, "Tail" (skinned MeshPart), the Bones, and every role outfit as "Outfit_<Role>" plus
--   "Prop_<Role>_<Name>" MeshParts (all skinned to the same bones). Unjointed parts get welded to LowerTorso here.
-- Returns nil when no template exists yet; callers then keep their placeholder rigs.
local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Critters = require(ReplicatedStorage.Shared.Config.Critters)

local CritterRig = {}

local function lib(): Instance?
	return ServerStorage:FindFirstChild("CritterRigs")
end

function CritterRig.template(species: string): Model?
	local l = lib()
	local t = l and l:FindFirstChild(species)
	if t and t:IsA("Model") and t:FindFirstChildOfClass("Humanoid") and t:FindFirstChild("HumanoidRootPart") then
		return t
	end
	return nil
end

-- True once at least one species template is imported (players switch to custom spawning then).
function CritterRig.ready(): boolean
	for _, sp in Critters.Species do
		if CritterRig.template(sp) then
			return true
		end
	end
	return false
end

-- Every part held by a joint. FBX-imported rigs use AnimationConstraint (Attachment0 on the parent part) instead
-- of Motor6D, so those count too; anything left over (tail, outfits, props) gets welded to LowerTorso so it sits in
-- the same assembly as the bones that skin it (a skinned mesh outside that assembly renders rigid, unposed).
local function jointedSet(model: Model): { [BasePart]: boolean }
	local set: { [BasePart]: boolean } = {}
	local function add(p: any)
		if p and p:IsA("BasePart") then
			set[p] = true
		end
	end
	for _, j in model:GetDescendants() do
		if j:IsA("JointInstance") or j:IsA("WeldConstraint") then
			add((j :: any).Part0)
			add((j :: any).Part1)
		elseif j:IsA("AnimationConstraint") or j:IsA("RigidConstraint") or j:IsA("BallSocketConstraint") then
			local c = j :: any
			add(c.Attachment0 and c.Attachment0.Parent)
			add(c.Attachment1 and c.Attachment1.Parent)
		end
	end
	return set
end

local function outfitRole(name: string): string?
	local r = string.match(name, "^Outfit_(%a+)$") or string.match(name, "^Prop_(%a+)_")
	return r
end

-- Shows the outfit (and hand props) of one role and hides the rest. Hidden pieces stay in the model so a role
-- change is instant (players / bots switching teams); townsfolk call strip() instead.
function CritterRig.setOutfit(model: Model, role: string)
	for _, d in model:GetChildren() do
		if d:IsA("BasePart") then
			local r = outfitRole(d.Name)
			if r then
				d.Transparency = if r == role then 0 else 1
				d.LocalTransparencyModifier = 0
			end
		end
	end
	model:SetAttribute("Role", role)
end

-- Removes every outfit that is not `role` (fixed-role NPCs: less memory on phones).
function CritterRig.strip(model: Model, role: string)
	for _, d in model:GetChildren() do
		if d:IsA("BasePart") then
			local r = outfitRole(d.Name)
			if r and r ~= role then
				d:Destroy()
			end
		end
	end
end

local function prepare(model: Model, species: string)
	-- FBX import names the meshes "<Part>_Geo": the R15 parts and the tail drop the suffix.
	for _, d in model:GetChildren() do
		if d:IsA("BasePart") and string.sub(d.Name, -4) == "_Geo" and outfitRole(d.Name) == nil
			and string.sub(d.Name, 1, 7) ~= "Outfit_" and string.sub(d.Name, 1, 5) ~= "Prop_" then
			d.Name = string.sub(d.Name, 1, -5)
		end
	end
	local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
	local lower = model:FindFirstChild("LowerTorso")
	model.PrimaryPart = root
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model:SetAttribute("Species", species)
	model:SetAttribute("CritterRig", true)
	root.Transparency = 1
	-- The FBX importer gives the root proxy a rotated PivotOffset: PivotTo would lay the critter on its back.
	root.PivotOffset = CFrame.identity
	local jointed = jointedSet(model)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d ~= root then
			d.CanCollide = false
			d.CanTouch = false
			d.Massless = true
			-- Only the R15 body answers raycasts (hits, vision); tail, outfits and props never block the camera,
			-- sight lines or clicks.
			local name = d.Name
			d.CanQuery = not (name == "Tail" or outfitRole(name) ~= nil)
			if lower and lower:IsA("BasePart") and not jointed[d] then
				local w = Instance.new("WeldConstraint")
				w.Part0, w.Part1 = lower, d
				w.Parent = d
			end
		end
	end
	local hum = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.HipHeight = (Critters.HipHeight :: any)[species] or hum.HipHeight
	hum.RigType = Enum.HumanoidRigType.R15
	hum.DisplayDistanceType, hum.NameDisplayDistance = Enum.HumanoidDisplayDistanceType.None, 0 -- B5: no overhead names
	if not hum:FindFirstChildOfClass("Animator") then
		Instance.new("Animator").Parent = hum
	end
end

-- New critter body (not parented). role picks the visible outfit; keepAll = false strips the other outfits.
function CritterRig.build(species: string, role: string, name: string, keepAll: boolean?): Model?
	local sp = if Critters.isSpecies(species) then species else ((Critters.Migrate :: any)[species] or species)
	local t = CritterRig.template(sp)
	if not t then
		return nil
	end
	local model = t:Clone()
	model.Name = name
	prepare(model, sp)
	if keepAll == false then
		CritterRig.strip(model, role)
	end
	CritterRig.setOutfit(model, role)
	return model
end

------------------------------------------------------------------ players
-- Standard spawn point for a player: a random enabled SpawnLocation that fits the player's Roblox team (neutral
-- spawns fit everyone), else the origin. Services that place players (dens, Pen, travel) still move them after
-- CharacterAdded, exactly as with the default character.
local function spawnCFrame(player: Player, height: number): (CFrame, SpawnLocation?)
	local fits: { SpawnLocation } = {}
	for _, d in workspace:GetDescendants() do
		if d:IsA("SpawnLocation") and d.Enabled and (d.Neutral or d.TeamColor == player.TeamColor) then
			table.insert(fits, d)
		end
	end
	if #fits == 0 then
		return CFrame.new(0, 10, 0), nil
	end
	local s = fits[math.random(1, #fits)]
	local top = s.CFrame * CFrame.new(0, s.Size.Y / 2 + height, 0)
	return CFrame.new(top.Position) * CFrame.Angles(0, select(2, s.CFrame:ToOrientation()), 0), s
end

-- Spawns (or respawns) a player as their critter. Falls back to the default character when the species template
-- is missing, so a half-finished import never leaves anyone without a body. at = keep this spot (species swap).
function CritterRig.spawnPlayer(player: Player, at: CFrame?): Model?
	if player.Parent ~= Players then
		return nil
	end
	local species = player:GetAttribute("Species")
	local team = player:GetAttribute("Team")
	local role = (Critters.RoleForTeam :: any)[if type(team) == "string" then team else "Civilian"] or "Civilian"
	local model = CritterRig.build(if type(species) == "string" then species else "Raccoon", role, player.Name)
	if not model then
		player:LoadCharacter()
		return player.Character
	end
	local hum = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	local root = model.PrimaryPart :: BasePart
	local height = hum.HipHeight + root.Size.Y / 2
	local cf, spawn = spawnCFrame(player, height + 0.2)
	local old = player.Character
	model:PivotTo(at or cf)
	player.Character = model
	model.Parent = workspace
	if old and old ~= model then
		old:Destroy()
	end
	if spawn and not at and spawn.Duration > 0 then
		local ff = Instance.new("ForceField")
		ff.Visible = true
		ff.Parent = model
		task.delay(spawn.Duration, function()
			ff:Destroy()
		end)
	end
	hum.Died:Once(function()
		task.wait(Players.RespawnTime)
		if player.Parent == Players and player.Character == model then
			CritterRig.spawnPlayer(player)
		end
	end)
	return model
end

-- Called by CritterService once the profile has set the Species attribute. Takes over spawning from Roblox when
-- critter templates exist (CharacterAutoLoads off), otherwise leaves the default flow alone.
function CritterRig.takeOverSpawning(): boolean
	if not CritterRig.ready() then
		return false
	end
	Players.CharacterAutoLoads = false
	return true
end

return CritterRig
