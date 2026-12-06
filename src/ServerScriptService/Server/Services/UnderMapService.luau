--!strict
-- UnderMapService (owner feedback #2 A3): a safety net for the map holes that let players slip under the island.
-- The holes themselves are patched in Studio (tools/studio/PatchMapHoles.luau); this catches anything still missed.
-- Every 0.5 s each player character is checked:
--   * safe = standing on something (FloorMaterial not Air), not swimming, root above UNDER_Y. Remembered as the
--     last safe spot.
--   * under = root below UNDER_Y, not swimming, with map geometry ABOVE it (a ray up hits StaticGeometry), and not
--     inside an underground lobby (tagged TunnelLobby, LOBBY_RADIUS).
-- After UNDER_GRACE seconds under, the player is set back on the last safe spot with a kind toast. No damage.
-- No remotes. Players only: bots run their own navigation.
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")

local Util = require(script.Parent.Parent.Util)

local UNDER_Y = -3        -- street level is ~0.5; the sea surface is ~-12
local UNDER_GRACE = 1.0
local LOBBY_RADIUS = 60
local TICK = 0.5

local UnderMapService = {}

type Rt = { safe: CFrame?, underSince: number? }
local rt: { [Player]: Rt } = {}

local function inLobby(pos: Vector3): boolean
	for _, p in CollectionService:GetTagged("TunnelLobby") do
		if p:IsA("BasePart") and (p.Position - pos).Magnitude < LOBBY_RADIUS then
			return true
		end
	end
	return false
end

local function mapAbove(root: BasePart): boolean
	local sg = workspace:FindFirstChild("StaticGeometry")
	if not sg then
		return false
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = { sg }
	return workspace:Raycast(root.Position, Vector3.new(0, 40, 0), params) ~= nil
end

local function check(player: Player, state: Rt)
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	local root = char and char.PrimaryPart
	if not (char and hum and root) or hum.Health <= 0 then
		state.underSince = nil
		return
	end
	local swimming = hum:GetState() == Enum.HumanoidStateType.Swimming
	local pos = root.Position
	if not swimming and pos.Y > UNDER_Y and hum.FloorMaterial ~= Enum.Material.Air then
		state.safe = root.CFrame
		state.underSince = nil
		return
	end
	if swimming or pos.Y > UNDER_Y or inLobby(pos) or not mapAbove(root) then
		state.underSince = nil
		return
	end
	local now = Util.now()
	state.underSince = state.underSince or now
	if now - (state.underSince :: number) >= UNDER_GRACE and state.safe then
		root.AssemblyLinearVelocity = Vector3.zero
		char:PivotTo((state.safe :: CFrame) + Vector3.new(0, 2, 0))
		state.underSince = nil
		Util.toast(player, "under_map_rescue")
	end
end

function UnderMapService.init() end

function UnderMapService.start()
	Players.PlayerRemoving:Connect(function(p)
		rt[p] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(TICK)
			for _, p in Players:GetPlayers() do
				local state = rt[p]
				if not state then
					state = {}
					rt[p] = state
				end
				check(p, state)
			end
		end
	end)
end

return UnderMapService
