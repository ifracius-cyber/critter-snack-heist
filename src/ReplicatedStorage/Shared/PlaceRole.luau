--!strict
-- Which place this server/client runs in (SPEC v0.4 §1.1, CONTRACTS v2 §1).
-- Live: game.PlaceId looked up in Config/Places. Studio / unknown place: workspace attribute "PlaceRole"
-- ("City" | "Hollow" | "Assets"), default "City".
-- AllInOne: workspace attribute "AllInOne" = true on a City server also runs the Hollow den services on the
-- same map (single-map graybox test). Volume helpers below then decide City vs Hollow by position.
local Places = require(script.Parent.Config.Places)

export type Kind = "City" | "Hollow" | "Assets"

local function attrKind(): Kind?
	local attr = workspace:GetAttribute("PlaceRole")
	if attr == "City" or attr == "Hollow" or attr == "Assets" then
		return attr
	end
	return nil
end

local function resolve(): Kind
	-- Studio: the workspace attribute wins so one place file can test either role.
	local attr = attrKind()
	if attr and game:GetService("RunService"):IsStudio() then
		return attr
	end
	local id = game.PlaceId
	if id ~= 0 then
		if id == Places.City then
			return "City"
		elseif Places.Hollow ~= 0 and id == Places.Hollow then
			return "Hollow"
		elseif id == Places.Assets then
			return "Assets"
		end
	end
	return attr or "City"
end

local kind: Kind = resolve()
local allInOne = kind == "City" and workspace:GetAttribute("AllInOne") == true

local PlaceRole = {
	kind = kind,
	allInOne = allInOne,
	placeIds = Places,
}

-- True if this server should act as The Hollow at `pos` (always in the Hollow place; in AllInOne, inside the
-- Hollow volumes `inHollowVolume(pos)` supplied by the caller).
function PlaceRole.isHollowAt(inHollowVolume: boolean): boolean
	if kind == "Hollow" then
		return true
	end
	return allInOne and inHollowVolume
end

function PlaceRole.isCityAt(inHollowVolume: boolean): boolean
	if kind ~= "City" then
		return false
	end
	return not (allInOne and inHollowVolume)
end

return PlaceRole
