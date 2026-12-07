-- ImportPickupProps (owner feedback #3, item 6, 2026-12-07). Ingredients, crates, the crumb pouch and the three keys
-- spawned as plain SmoothPlastic "Placeholder" cubes (PickupService.buildGeneric falls back to one when
-- ReplicatedStorage.Assets.<folder>.<name> is missing): one of the "black parts" the owner reported. This builds those
-- 13 templates from the 12 Blender pickup props (assets/blender/build_pickup_props.py, report
-- assets/blender/out/pickup_props_report.json), same structure as ImportSnackMeshes: a Model whose PrimaryPart is one
-- anchored, non-colliding, CanTouch=false MeshPart with a SurfaceAppearance (Color/Normal/Metalness/Roughness).
-- Upload (2026-12-07): the 12 LOD0 FBXs were merged headless with assets/blender/merge_upload_fbx.py
-- (--ref crate_t1=2.49) into one Model asset (pickup_props_kit 132371014523195, one MeshPart per prop, sizes match the
-- report, no rotation); maps uploaded as Decals via Open Cloud, Image ids below = InsertService:LoadAsset(decal).Decal
-- .Texture. Identical Metalness maps share one upload. Ids also in Assets/asset_ids.json "pickup_props".
-- Keys: key_green / key_purple / key_gold are the one "key" mesh; its ColorMap is near-white, so SurfaceAppearance.Color
-- tints it (PickupService KEY_COLOR values).
-- Rerun: paste into the command bar (or MCP execute_luau) in the Edit datamodel of Crumbton or The Hollow. An existing
-- model with the same name is parked in ServerStorage.PendingAssets.PickupProps_<time>, never deleted.
-- DATA[name] = { folder, meshId, size, colorMap, normalMap, metalnessMap, roughnessMap, tint? }
local AssetService = game:GetService("AssetService")
local RS = game:GetService("ReplicatedStorage")
local SS = game:GetService("ServerStorage")

local M0 = "129039292380368" -- shared all-zero Metalness (flour, berry, butter, honey, CrumbPouch, key)
local MC = "71424781491730" -- shared crate_t1 / crate_t2 Metalness
local KEY = { "115615007853781", { 0.328, 0.848, 0.146 }, "139630900849564", "127167017032830", M0, "136244442689683" }

local DATA = {
	ing_flour = { "Ingredients", "79360684452008", { 0.927, 1.176, 0.85 }, "117070550159974", "75226260872473", M0, "131290126459449" },
	ing_berry = { "Ingredients", "114013974653765", { 0.976, 0.892, 0.959 }, "94264504604027", "86262191272364", M0, "131245645435997" },
	ing_butter = { "Ingredients", "118825092290962", { 1.264, 0.494, 0.917 }, "92877325429729", "139013424788976", M0, "123253666040649" },
	ing_cocoa = { "Ingredients", "102385617050904", { 0.728, 1.074, 0.722 }, "104898343001117", "118663080699857", "112318199599376", "129847953800641" },
	ing_honey = { "Ingredients", "130897287475355", { 0.908, 1.108, 0.908 }, "90455884972701", "92288955956183", M0, "99708066830167" },
	ing_vanilla = { "Ingredients", "86665261626879", { 1.346, 1.231, 0.331 }, "108301682219682", "117497575908054", "112062156573660", "119135749445288" },
	crate_t1 = { "Crates", "136684430326847", { 2.49, 1.76, 1.83 }, "113934849072450", "115639956025098", MC, "131788990192139" },
	crate_t2 = { "Crates", "110981654578561", { 2.49, 1.784, 1.848 }, "109163913729654", "137694107216867", MC, "85313893990327" },
	crate_t3 = { "Crates", "103883737881871", { 2.49, 1.784, 1.85 }, "140027288132047", "71143338505484", "86898080980654", "120404153813672" },
	heist_cargo_crate = { "Crates", "85577109960637", { 2.49, 1.845, 1.931 }, "76338961036978", "110272651741704", "104420319228576", "88398094214371" },
	CrumbPouch = { "Pickups", "95992902855164", { 0.811, 0.903, 0.826 }, "83970814288365", "94682669063791", M0, "77290099533684" },
	key_green = { "Keys", KEY[1], KEY[2], KEY[3], KEY[4], KEY[5], KEY[6], Color3.fromRGB(80, 200, 90) },
	key_purple = { "Keys", KEY[1], KEY[2], KEY[3], KEY[4], KEY[5], KEY[6], Color3.fromRGB(160, 80, 220) },
	key_gold = { "Keys", KEY[1], KEY[2], KEY[3], KEY[4], KEY[5], KEY[6], Color3.fromRGB(255, 200, 40) },
}

local function id(n: string): string
	return "rbxassetid://" .. n
end

local assets = RS:FindFirstChild("Assets") or Instance.new("Folder")
assets.Name = "Assets"
assets.Parent = RS

local park: Folder? = nil
local made, parked, failed = 0, {}, {}
for name, d in DATA do
	local folder = assets:FindFirstChild(d[1]) or Instance.new("Folder")
	folder.Name = d[1]
	folder.Parent = assets
	local ok, mp = pcall(function()
		return AssetService:CreateMeshPartAsync(id(d[2]))
	end)
	if not ok or not mp then
		table.insert(failed, name)
		continue
	end
	mp.Name = name
	mp.Size = Vector3.new(d[3][1], d[3][2], d[3][3])
	mp.Anchored = true
	mp.CanCollide = false
	mp.CanTouch = false
	mp.CanQuery = true
	mp.CastShadow = true
	local sa = Instance.new("SurfaceAppearance")
	sa.ColorMap, sa.NormalMap, sa.MetalnessMap, sa.RoughnessMap = id(d[4]), id(d[5]), id(d[6]), id(d[7])
	sa.AlphaMode = Enum.AlphaMode.Overlay
	if d[8] then
		sa.Color = d[8]
	end
	sa.Parent = mp
	local m = Instance.new("Model")
	m.Name = name
	mp.Parent = m
	m.PrimaryPart = mp
	m:SetAttribute("Source", "pickup_props_kit 132371014523195")
	local old = folder:FindFirstChild(name)
	if old then
		if not park then
			local pending = SS:FindFirstChild("PendingAssets") or Instance.new("Folder")
			pending.Name = "PendingAssets"
			pending.Parent = SS
			park = Instance.new("Folder")
			park.Name = "PickupProps_" .. os.time()
			park.Parent = pending
		end
		old.Parent = park
		table.insert(parked, d[1] .. "." .. name)
	end
	m.Parent = folder
	made += 1
end
return ("pickup props: %d made, parked: [%s] -> %s, failed: [%s]"):format(
	made, table.concat(parked, ","), park and park:GetFullName() or "-", table.concat(failed, ","))
