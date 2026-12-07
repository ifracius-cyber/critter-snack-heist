--!strict
-- Phone detail radius (CONTRACTS §8u, Config/DetailLod). Client-only, cosmetic.
-- Hides small decorative props past a per-kind distance from the camera on phones by setting
-- LocalTransparencyModifier = 1 on their parts (drops their triangles and draw calls). Nothing is deleted, moved
-- or replicated; turning it off (Enabled = false, or workspace attr ForceDetailLod = false) shows everything again.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local DetailLod = require(ReplicatedStorage.Shared.Config.DetailLod)
local PlaceRole = require(ReplicatedStorage.Shared.PlaceRole)

local DetailLodController = {}

type Unit = { model: Instance, parts: { BasePart }, pos: Vector3, radius: number, hidden: boolean }

local units: { Unit } = {}
local known: { [Instance]: Unit } = {}
local cursor = 1

local function radiusFor(name: string): number?
	for _, k in DetailLod.Keep do
		if string.match(name, k) then
			return nil
		end
	end
	for _, r in DetailLod.Rules do
		if string.match(name, r[1]) then
			return r[2]
		end
	end
	return nil
end

local function resolve(path: { string }): Instance?
	local node: Instance? = Workspace
	for _, n in path do
		node = node and node:FindFirstChild(n)
	end
	return node
end

local function setHidden(u: Unit, hide: boolean)
	u.hidden = hide
	local v = if hide then 1 else 0
	for _, p in u.parts do
		if p.Parent then
			p.LocalTransparencyModifier = v
		end
	end
end

local function rescan()
	-- drop units that streamed out
	local keep: { Unit } = {}
	for _, u in units do
		if u.model.Parent then
			table.insert(keep, u)
		else
			known[u.model] = nil
		end
	end
	units = keep
	for _, path in DetailLod.Roots do
		local root = resolve(path)
		if root then
			for _, m in root:GetChildren() do
				if not known[m] then
					local r = radiusFor(m.Name)
					if r then
						local parts: { BasePart } = {}
						for _, d in m:GetDescendants() do
							if d:IsA("BasePart") then
								table.insert(parts, d)
							end
						end
						if m:IsA("BasePart") then
							table.insert(parts, m)
						end
						if #parts > 0 then
							local pos = if m:IsA("Model") then m:GetPivot().Position else (m :: BasePart).Position
							local u: Unit = { model = m, parts = parts, pos = pos, radius = r, hidden = false }
							known[m] = u
							table.insert(units, u)
						end
					end
				end
			end
		end
	end
end

local function active(): boolean
	local force = Workspace:GetAttribute("ForceDetailLod")
	if force ~= nil then
		return force == true
	end
	if not DetailLod.PhonesOnly then
		return true
	end
	return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
end

local function step()
	local n = #units
	local cam = Workspace.CurrentCamera
	if n == 0 or not cam then
		return
	end
	local on = active()
	local c = cam.CFrame.Position
	for _ = 1, math.min(DetailLod.UnitsPerStep, n) do
		if cursor > n then
			cursor = 1
		end
		local u = units[cursor]
		cursor += 1
		if not on then
			if u.hidden then
				setHidden(u, false)
			end
		else
			local d = (u.pos - c).Magnitude
			if not u.hidden and d > u.radius then
				setHidden(u, true)
			elseif u.hidden and d < u.radius - DetailLod.Hysteresis then
				setHidden(u, false)
			end
		end
	end
end

function DetailLodController.init()
	if not DetailLod.Enabled or not DetailLod.Places[PlaceRole.kind] then
		return
	end
	task.spawn(function()
		local lastScan = -math.huge
		while true do
			if os.clock() - lastScan > DetailLod.RescanEvery then
				lastScan = os.clock()
				rescan()
			end
			step()
			task.wait(DetailLod.StepEvery)
		end
	end)
end

return DetailLodController
