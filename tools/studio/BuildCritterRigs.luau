-- BuildCritterRigs (Studio command bar / MCP, Edit mode): builds ServerStorage.CritterRigs.<Species> from the
-- uploaded <species>_<role>_R15.fbx Model assets (Open Cloud, ids in assets/asset_ids.json "characters").
-- Base = the civilian import; the other 5 roles donate their skinned Outfit + Prop_* MeshParts (renamed
-- Outfit_<Role> / Prop_<Role>_<Name>; they bind to the same bones/parts by name). Body parts get the species
-- game_512 SurfaceAppearance, outfits/props the shared OutfitAtlas. Importer extras are parked, never deleted:
-- the second "HumanoidRootPart" (plain Part the importer adds; the Root joint uses the MeshPart proxy) and the
-- default "face" Decal -> ServerStorage.PendingAssets.CritterImportLeftovers. Joints are AnimationConstraints.
local IS = game:GetService("InsertService")
local SS = game:GetService("ServerStorage")

local RIGS = {
	Squirrel = { civilian = 88476765113513, bandit = 111729423045774, ranger = 108536830217865, baker = 78517446857979,
		cashier = 134595542141071, cook = 100436146503141 },
	Raccoon = { civilian = 131316226361351, bandit = 118648104607889, ranger = 72818747595395, baker = 103847858364166,
		cashier = 135403707353439, cook = 98744273211194 },
	Hamster = { civilian = 123771302140968, bandit = 129656435721946, ranger = 76041197040518, baker = 87842609418510,
		cashier = 110269216350164, cook = 74246246153432 },
	RedPanda = { civilian = 118685995011626, bandit = 115332587904231, ranger = 73101431366860, baker = 77561134281472,
		cashier = 75244590453252, cook = 99772425449056 },
}
local IMG = { -- Image ids (behind the Decal uploads)
	Squirrel = { "rbxassetid://91036043484520", "rbxassetid://83592601570362", "rbxassetid://89487871881036" },
	Raccoon = { "rbxassetid://97363761421693", "rbxassetid://128579189462233", "rbxassetid://136396000186882" },
	Hamster = { "rbxassetid://112738732122901", "rbxassetid://133814421787385", "rbxassetid://74808028076809" },
	RedPanda = { "rbxassetid://83535461443452", "rbxassetid://106460023865657", "rbxassetid://104628479523695" },
	Atlas = { "rbxassetid://133608267833798", "rbxassetid://124324047032396", "rbxassetid://127215803136984",
		"rbxassetid://88384999170531" },
}
local HIP = { Squirrel = 0.75, Raccoon = 0.70, Hamster = 0.46, RedPanda = 0.70 }
local ROLE = { civilian = "Civilian", bandit = "Bandit", ranger = "Ranger", baker = "Baker", cashier = "Cashier",
	cook = "Cook" }

-- Decal ids -> Image ids (run once per new upload; LoadAsset(decal).Decal.Texture)
local function imageOf(decalId: number): string
	local m = IS:LoadAsset(decalId)
	local d = m:FindFirstChildWhichIsA("Decal", true)
	local t = d and d.Texture or ""
	m:Destroy()
	return t
end
local _ = imageOf

local function park(inst: Instance, name: string)
	local p = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
	p.Name = "PendingAssets"
	p.Parent = SS
	local f = p:FindFirstChild("CritterImportLeftovers") or Instance.new("Folder")
	f.Name = "CritterImportLeftovers"
	f.Parent = p
	inst.Name = name
	inst.Parent = f
end

local function sa(p: MeshPart, maps)
	local old = p:FindFirstChildOfClass("SurfaceAppearance")
	if old then
		park(old, p.Name .. "_oldSA")
	end
	local s = Instance.new("SurfaceAppearance")
	s.ColorMap, s.NormalMap, s.RoughnessMap = maps[1], maps[2], maps[3]
	if maps[4] then
		s.MetalnessMap = maps[4]
	end
	s.Parent = p
end

local function load(id: number): Model
	local c = IS:LoadAsset(id)
	local m = c:FindFirstChildOfClass("Model") :: Model
	m.Parent = nil
	c:Destroy()
	return m
end

local function build(species: string): Model
	local ids = RIGS[species]
	local base = load(ids.civilian)
	for _, c in base:GetChildren() do
		if c.Name == "HumanoidRootPart" and c.ClassName == "Part" then
			park(c, "HumanoidRootPart_ImporterPart_" .. species)
		end
	end
	local face = base.Head:FindFirstChild("face")
	if face then
		park(face, "face_" .. species)
	end
	for _, c in base:GetChildren() do
		if c:IsA("MeshPart") and c.Name == "Outfit" then
			c.Name = "Outfit_Civilian"
		elseif c:IsA("MeshPart") and string.sub(c.Name, 1, 5) == "Prop_" then
			c.Name = "Prop_Civilian_" .. string.sub(c.Name, 6)
		end
	end
	for key, id in ids do
		if key ~= "civilian" then
			local donor = load(id)
			for _, c in donor:GetChildren() do
				if c:IsA("MeshPart") and (c.Name == "Outfit" or string.sub(c.Name, 1, 5) == "Prop_") then
					c.Name = if c.Name == "Outfit" then "Outfit_" .. ROLE[key] else "Prop_" .. ROLE[key] .. "_" .. string.sub(c.Name, 6)
					c.Parent = base
				end
			end
			donor:Destroy() -- temporary LoadAsset container copy, not scene content
		end
	end
	for _, p in base:GetChildren() do
		if p:IsA("MeshPart") and p.Name ~= "HumanoidRootPart" then
			local outfit = string.sub(p.Name, 1, 7) == "Outfit_" or string.sub(p.Name, 1, 5) == "Prop_"
			sa(p, if outfit then IMG.Atlas else IMG[species])
		end
	end
	local root = base:FindFirstChild("HumanoidRootPart") :: BasePart
	root.Transparency = 1
	base.PrimaryPart = root
	root.PivotOffset = CFrame.identity -- importer leaves a rotated offset: PivotTo would lay the critter flat
	local hum = base:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.HipHeight = HIP[species]
	hum.RigType = Enum.HumanoidRigType.R15
	if not hum:FindFirstChildOfClass("Animator") then
		Instance.new("Animator").Parent = hum
	end
	base.Name = species
	base:SetAttribute("Species", species)
	return base
end

local lib = SS:FindFirstChild("CritterRigs") or Instance.new("Folder")
lib.Name = "CritterRigs"
lib.Parent = SS
local report = {}
for _, species in { "Squirrel", "Raccoon", "Hamster", "RedPanda" } do
	local old = lib:FindFirstChild(species)
	if old then
		park(old, species .. "_previous")
	end
	local m = build(species)
	m.Parent = lib
	local n = 0
	for _, c in m:GetChildren() do
		if c:IsA("MeshPart") then
			n += 1
		end
	end
	table.insert(report, species .. ": " .. n .. " meshparts")
	task.wait()
end
return table.concat(report, "; ")
