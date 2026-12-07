-- ImportSnackMeshes (owner feedback #3, item 6, 2026-12-07). ScanBlackParts found every spawned pickup in Crumbton
-- rendering as a plain SmoothPlastic cube ("Placeholder", PickupService.buildGeneric) floating over shelf meshes:
-- ReplicatedStorage.Assets.Snacks held only 9 downtown-heist snacks, not the 16 Blender snacks in the Assets place
-- (Showroom.Kit_Snacks, place 109324765792238). This rebuilds those 16 as Models in ReplicatedStorage.Assets.Snacks
-- from their uploaded mesh + SurfaceAppearance ids (data below was read from the Assets place).
-- Run in the Edit datamodel of Crumbton or The Hollow. An existing model with the same name is parked in
-- ServerStorage.PendingAssets.SnackMeshes_<time>, never deleted.
-- DATA[name] = { meshId, size, colorMap, normalMap, metalnessMap, roughnessMap }
local AssetService = game:GetService("AssetService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

local DATA = {
	snack_gummy = { "102643227276979", { 0.782, 1.146, 0.504 }, "111717755124834", "102552506470869", "125358900807452", "85781482716783" },
	snack_golden_burger = { "92893434323970", { 1.694, 0.95, 1.694 }, "134928925675797", "98410975870056", "108088031171656", "102081345700191" },
	snack_roll = { "115369780023373", { 1.3, 0.719, 0.896 }, "127369471162810", "139071823731038", "125358900807452", "136958861106873" },
	snack_candy_apple = { "117046107438905", { 1.358, 1.213, 1.356 }, "102194628481858", "74733332859888", "125028813759419", "117025784926486" },
	snack_golden_pie = { "119814971352221", { 1.616, 0.776, 1.616 }, "84131940779769", "78823399289606", "76101115239564", "133352338942619" },
	snack_taco = { "105119328517398", { 1.199, 0.722, 0.393 }, "81978019472788", "79974087514446", "125028813759419", "120106435795200" },
	snack_cake_slice = { "138819556567574", { 1.193, 0.934, 0.89 }, "80348152700404", "135308418380818", "125028813759419", "96120703664602" },
	snack_pretzel = { "103330987111704", { 1.196, 1.25, 0.213 }, "87026864872967", "100830973901913", "125358900807452", "78562086623288" },
	snack_donut = { "131810607166750", { 1.129, 0.352, 1.127 }, "136991684258635", "116167261033418", "125358900807452", "126459771521958" },
	snack_corndog = { "126968189820181", { 1.58, 0.453, 0.452 }, "92123319962665", "118037880710302", "125358900807452", "118398476992408" },
	snack_lollipop_giant = { "76697837833750", { 1.242, 1.871, 0.221 }, "107287745451681", "113596281324849", "125028813759419", "129075737625392" },
	snack_cheese_wheel = { "129296176487750", { 1.4, 0.595, 1.634 }, "80259479314342", "121361273099916", "125028813759419", "120833358553100" },
	snack_cupcake_tower = { "85526064958517", { 0.907, 1.757, 0.907 }, "115361060260388", "138726066309384", "125028813759419", "86643883362174" },
	snack_golden_cheese = { "74089000257308", { 1.307, 1.01, 1.048 }, "111386336158924", "136194939428198", "103307271795134", "87803244050513" },
	snack_cookie_choc = { "88690264786733", { 1.232, 0.255, 1.231 }, "99285316887688", "95120616348190", "125358900807452", "74213973699158" },
	snack_sundae_triple = { "83720211934693", { 0.997, 1.876, 0.991 }, "105202657454232", "72824296855604", "125028813759419", "78164177097092" },
}

local function id(n: string): string
	return "rbxassetid://" .. n
end

local assets = RS:FindFirstChild("Assets") or Instance.new("Folder")
assets.Name = "Assets"
assets.Parent = RS
local snacks = assets:FindFirstChild("Snacks") or Instance.new("Folder")
snacks.Name = "Snacks"
snacks.Parent = assets

local park: Folder? = nil
local made, parked, failed = 0, 0, {}
for name, d in DATA do
	local ok, mp = pcall(function()
		return AssetService:CreateMeshPartAsync(id(d[1]))
	end)
	if not ok or not mp then
		table.insert(failed, name)
		continue
	end
	mp.Name = name
	mp.Size = Vector3.new(d[2][1], d[2][2], d[2][3])
	mp.Anchored = true
	mp.CanCollide = false
	mp.CanTouch = false
	mp.CastShadow = true
	local sa = Instance.new("SurfaceAppearance")
	sa.ColorMap, sa.NormalMap, sa.MetalnessMap, sa.RoughnessMap = id(d[3]), id(d[4]), id(d[5]), id(d[6])
	sa.AlphaMode = Enum.AlphaMode.Overlay
	sa.Parent = mp
	local m = Instance.new("Model")
	m.Name = name
	mp.Parent = m
	m.PrimaryPart = mp
	m:SetAttribute("Source", "AssetsPlace.Showroom.Kit_Snacks")
	local old = snacks:FindFirstChild(name)
	if old then
		if not park then
			local pending = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
			pending.Name = "PendingAssets"
			pending.Parent = SS
			park = Instance.new("Folder")
			park.Name = "SnackMeshes_" .. os.time()
			park.Parent = pending
		end
		old.Parent = park
		parked += 1
	end
	m.Parent = snacks
	made += 1
end
return ("snacks: %d made, %d parked, failed: %s"):format(made, parked, table.concat(failed, ","))
