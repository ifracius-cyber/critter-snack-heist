--!strict
-- Which place this server/client runs in (owner direction for SPEC v0.4: separate places).
-- Live: looked up from game.PlaceId. Studio / unknown place: workspace attribute "PlaceRole" ("City" | "Hollow" | "Assets"),
-- default "City". Fill in the place ids once the places exist.
export type Role = "City" | "Hollow" | "Assets"

local PLACE_IDS: { [number]: Role } = {
	-- [0000000000] = "City",
	-- [0000000000] = "Hollow",
	-- [0000000000] = "Assets",
}

local function resolve(): Role
	local byId = PLACE_IDS[game.PlaceId]
	if byId then
		return byId
	end
	local attr = workspace:GetAttribute("PlaceRole")
	if attr == "City" or attr == "Hollow" or attr == "Assets" then
		return attr
	end
	return "City"
end

local role: Role = resolve()

return role
