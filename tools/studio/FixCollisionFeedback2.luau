-- FixCollisionFeedback2 (Studio command bar / MCP, Edit mode). Owner feedback #2 A1 + A4:
-- "every physical object collides" and "hitboxes don't match the models".
-- Before: every visible MeshPart was visual-only (CanCollide/CanQuery off) and collision came from hand-placed invisible
-- block colliders, which were missing on some props and only approximate on others (one box per building).
-- After: the visible mesh IS the collision.
--   * Hull for small solid props.
--   * Default (precise decomposition) for buildings and anything with shelves, openings or interiors.
--   * Box for flat or tiny-but-walkable pieces.
-- The invisible colliders that duplicated a now-colliding mesh in the same Model are parked in place: CanCollide,
-- CanQuery and CanTouch off, plus attribute ParkedCollider = "F2". They are never deleted.
-- Invisible parts with no visible mesh in their Model (map barriers, harbor floors, island ground hulls) are kept.
-- Island ground keeps its hull meshes; its visible meshes only become queryable, so raycasts see the real surface.
-- Re-runnable. Returns a report.
local CHS = game:GetService("ChangeHistoryService")
local CollectionService = game:GetService("CollectionService")
local SG = workspace:WaitForChild("StaticGeometry")

-- Pieces that must never block a walk: leaves, flowers, grass, glow and neon tubes, water, shore foam, sign letters.
local SOFT = { "Leaves", "Flowers", "Grass", "Glow", "Lamp", "Bulbs", "Tube", "Letter", "Water", "Foam" }
-- Props with shelves, openings or several surfaces: precise decomposition, so snacks rest on the real shelf.
local PRECISE = { "rack", "shelf", "display", "counter", "table", "bin_", "kitchen", "store", "freezer", "seating",
	"sundae", "cabinet", "closet", "oven", "pen_", "lobby_", "fitout", "shell", "cafe_set", "fountain", "shelter",
	"truck", "boat", "launch", "ferry", "pier", "garage", "tunnel", "kiosk", "newsstand", "cart" }
local GROUND = { Island = true, ShoreFoam = true, Ocean = true }

local function has(name: string, list: { string }): boolean
	local n = string.lower(name)
	for _, k in list do
		if string.find(n, string.lower(k), 1, true) then
			return true
		end
	end
	return false
end

local report = { hull = 0, precise = 0, box = 0, soft = 0, groundQuery = 0, parked = 0, keptInvisible = 0 }
local rec = CHS:TryBeginRecording("FixCollisionFeedback2")

local function visibleMesh(d: Instance): boolean
	return d:IsA("MeshPart") and d.Transparency < 1
end

for _, top in SG:GetChildren() do
	local ground = GROUND[top.Name] == true
	local collidingModels: { [Instance]: boolean } = {}
	local n = 0
	for _, d in top:GetDescendants() do
		if visibleMesh(d) then
			local p = d :: MeshPart
			n += 1
			if ground then
				p.CanQuery = not has(p.Name, { "Foam" })
				report.groundQuery += 1
			elseif has(p.Name, SOFT) then
				p.CanCollide = false
				p.CanQuery = false
				report.soft += 1
			else
				local model = p:FindFirstAncestorOfClass("Model")
				local size = p.Size
				local big = math.max(size.X, size.Y, size.Z)
				local small = math.min(size.X, size.Y, size.Z)
				if big < 1.2 then
					-- crumbs, handles and cutlery: walking into them would feel wrong
					p.CanCollide = false
					p.CanQuery = true
					report.soft += 1
				else
					if big >= 25 or has(p.Name, PRECISE) or (model and has(model.Name, PRECISE)) then
						p.CollisionFidelity = Enum.CollisionFidelity.Default
						report.precise += 1
					elseif small < 0.6 then
						p.CollisionFidelity = Enum.CollisionFidelity.Box
						report.box += 1
					else
						p.CollisionFidelity = Enum.CollisionFidelity.Hull
						report.hull += 1
					end
					p.CanCollide = true
					p.CanQuery = true
					p.CanTouch = false
					if model then
						collidingModels[model] = true
					end
				end
			end
			if n % 150 == 0 then
				task.wait()
			end
		end
	end
	-- park the invisible duplicates
	for _, d in top:GetDescendants() do
		-- only real colliders: never touch tagged gameplay markers, trigger volumes (CanCollide off) or parts with attributes
		if d:IsA("BasePart") and d.Transparency >= 1 and d.CanCollide and not ground then
			local model = d:FindFirstAncestorOfClass("Model")
			local marker = #CollectionService:GetTags(d) > 0 or next(d:GetAttributes()) ~= nil
			if model and collidingModels[model] and not marker and d.Name ~= "HumanoidRootPart" then
				d.CanCollide = false
				d.CanQuery = false
				d.CanTouch = false
				d:SetAttribute("ParkedCollider", "F2")
				report.parked += 1
			else
				report.keptInvisible += 1
			end
		end
	end
	task.wait()
end

-- Pass 2 (added after the reachability test): precise decomposition of whole-building meshes (>= 25 studs) sealed
-- door openings (candy 13 of 14, bakery 9 of 12 spawns unreachable). Every Model holding such a mesh goes back to
-- its designed colliders: its visible meshes stop colliding (still queryable) and its parked colliders are restored.
-- The cereal mezzanine fix (Stairs collide, Mezz off, Col_MezzDeck_F2) and the heist _fitout_ meshes were hand-tuned
-- in Studio afterwards; this pass skips names containing "fitout" so a re-run keeps them.
report.bigModels = 0
report.unparked = 0
for _, top in SG:GetChildren() do
	if not GROUND[top.Name] then
		local bigModels: { [Instance]: boolean } = {}
		for _, d in top:GetDescendants() do
			if visibleMesh(d) and not has(d.Name, { "fitout" }) then
				local s = (d :: MeshPart).Size
				local model = d:FindFirstAncestorOfClass("Model")
				if model and math.max(s.X, s.Y, s.Z) >= 25 then
					bigModels[model] = true
				end
			end
		end
		for model in bigModels do
			report.bigModels += 1
			for _, d in model:GetDescendants() do
				if visibleMesh(d) and not has(d.Name, { "fitout", "Stairs" }) then
					(d :: MeshPart).CanCollide = false
				elseif d:IsA("BasePart") and d:GetAttribute("ParkedCollider") == "F2" then
					d.CanCollide = true
					d.CanQuery = true
					d:SetAttribute("ParkedCollider", nil)
					report.unparked += 1
				end
			end
		end
	end
end

if rec then
	CHS:FinishRecording(rec, Enum.FinishRecordingOperation.Commit)
end
local out = {}
for k, v in report do
	table.insert(out, k .. "=" .. v)
end
return table.concat(out, " ")
