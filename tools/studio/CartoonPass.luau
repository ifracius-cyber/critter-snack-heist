--!nocheck
--[[
CartoonPass.luau (owner feedback #2 D18, 2026-12-06). Run in the EDIT datamodel of a place (Studio MCP execute_luau).
"Shift the textures and shading to cartoon. This is a texture/material pass only, the cheapest way possible."

What it does (every change is recorded in attributes, so REVERT = true puts it all back; nothing is deleted):
  1. SurfaceAppearances (workspace + ReplicatedStorage): NormalMap and MetalnessMap cleared (flat, painted shading,
     and fewer textures to load). Originals in attributes CartoonOrigNormal / CartoonOrigMetal.
  2. Tiling surface Color maps (walls, plaster, stucco, brick, trim, ground) swapped for repainted "toon" versions
     (assets/blender/cartoonize_textures.py: Kuwahara + flatten + saturation; ids in
     assets/blender/out/toon_textures/toon_ids.json). Original in attribute CartoonOrigColor.
     Signs, vehicles, foliage, loot and other atlases keep their detail.
  3. Plastic parts -> SmoothPlastic (attribute CartoonOrigMaterial).
  4. Lighting: EnvironmentSpecularScale -> 0.12 (no glossy, real-glass reflections). EnvironmentController captures
     the place Lighting at start as the day look, so weather and night still blend from this. Original in the
     Lighting attribute CartoonOrig.
Globals you may set first: REVERT = true.
]]

local REVERT = REVERT == true
local TOON = { -- old Color map id -> toon id
	["93805070883038"] = "112983606118059", -- island_plaster
	["139842387527385"] = "110794260130039", -- island_trim
	["109479778746943"] = "75048191886623", -- island_coast
	["72044789331067"] = "76570766760439", -- island_paving
	["75799217607098"] = "121294662384756", -- island_wall_coral
	["135686370243562"] = "85745030272248", -- island_wall_mint
	["134309279944717"] = "121415936826363", -- island_wall_pink
	["134599270986282"] = "126288148033797", -- island_wall_cream
	["71755724202166"] = "107307997435554", -- island_wall_butter
	["89310132442351"] = "97013991752566", -- island_wall_lilac
	["131691032014056"] = "126354163671137", -- island_wall_sky
	["106784316985797"] = "108623491694472", -- island_base_coral
	["86162209747193"] = "83859745146186", -- island_base_mint
	["108283593489028"] = "113626931902955", -- island_base_pink
	["132341343661793"] = "139722210973300", -- island_base_butter
	["77136955540360"] = "82353657895397", -- island_base_lilac
	["111120051550786"] = "89844413435169", -- island_base_sky
	["101501039581270"] = "117073355351277", -- isle_grass
	["78624440553836"] = "81982523589910", -- isle_rock
	["79009940073195"] = "116611195284512", -- isle_trim
	["93920126874630"] = "117799991191266", -- isle_paver
	["70601956364387"] = "70403973993815", -- isle_asphalt
	["92604518986826"] = "83658484582421", -- isle_sandwet
	["133820532932316"] = "133497804700616", -- isle_dirt
	["140709645124667"] = "102402916114106", -- isle_sand
	["133936591301008"] = "100746619347428", -- isle_plaza
	["95387373136297"] = "88591292168377", -- isle_wood
	["118889041212440"] = "111422904548759", -- crumbton_plaster_cream
	["112299794645750"] = "81436295474722", -- crumbton_stucco_coral
	["139033153294020"] = "139888641002932", -- crumbton_stucco_pink
	["108974716239761"] = "140056997055773", -- crumbton_brick
}
local SPECULAR = 0.12

local n = { sa = 0, color = 0, plastic = 0 }
for _, root in { workspace, game:GetService("ReplicatedStorage") } do
	for i, d in root:GetDescendants() do
		if i % 2000 == 0 then task.wait() end
		if d:IsA("SurfaceAppearance") then
			if REVERT then
				if d:GetAttribute("CartoonOrigNormal") ~= nil then
					d.NormalMap = d:GetAttribute("CartoonOrigNormal"); d.MetalnessMap = d:GetAttribute("CartoonOrigMetal")
					d:SetAttribute("CartoonOrigNormal", nil); d:SetAttribute("CartoonOrigMetal", nil); n.sa += 1
				end
				if d:GetAttribute("CartoonOrigColor") ~= nil then
					d.ColorMap = d:GetAttribute("CartoonOrigColor"); d:SetAttribute("CartoonOrigColor", nil); n.color += 1
				end
			else
				if d:GetAttribute("CartoonOrigNormal") == nil then
					d:SetAttribute("CartoonOrigNormal", d.NormalMap); d:SetAttribute("CartoonOrigMetal", d.MetalnessMap)
				end
				d.NormalMap = ""; d.MetalnessMap = ""; n.sa += 1
				local id = d.ColorMap:match("(%d+)$")
				local new = id and TOON[id]
				if new then
					if d:GetAttribute("CartoonOrigColor") == nil then d:SetAttribute("CartoonOrigColor", d.ColorMap) end
					d.ColorMap = "rbxassetid://" .. new; n.color += 1
				end
			end
		elseif d:IsA("BasePart") and not d:IsA("Terrain") then
			if REVERT then
				if d:GetAttribute("CartoonOrigMaterial") then
					d.Material = Enum.Material[d:GetAttribute("CartoonOrigMaterial")]; d:SetAttribute("CartoonOrigMaterial", nil); n.plastic += 1
				end
			elseif d.Material == Enum.Material.Plastic then
				d:SetAttribute("CartoonOrigMaterial", "Plastic"); d.Material = Enum.Material.SmoothPlastic; n.plastic += 1
			end
		end
	end
end
local L = game:GetService("Lighting")
if REVERT then
	local o = L:GetAttribute("CartoonOrig")
	if o then L.EnvironmentSpecularScale = tonumber(o:match("^([^|]+)")); L:SetAttribute("CartoonOrig", nil) end
else
	if L:GetAttribute("CartoonOrig") == nil then L:SetAttribute("CartoonOrig", tostring(L.EnvironmentSpecularScale)) end
	L.EnvironmentSpecularScale = SPECULAR
end
return ("[CartoonPass]%s SA maps %d, color maps %d, plastic %d"):format(REVERT and " REVERT" or "", n.sa, n.color, n.plastic)
