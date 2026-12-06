--!strict
-- HoldUpService (SPEC §12.3, CONTRACTS §8g): kid-safe hold-up of townsfolk (no guns, no damage).
-- RequestHoldUp (RE, rate 4) payload { phase: "Begin" | "End", target: Model? }:
--   Begin: target must be a townsfolk body (CivilianService) within HoldUp.Range, inside the player's facing cone
--   (HoldUp.ConeDeg) with line of sight; the player must be a Free Bandit in Crumbton; Trigger "gadget" also needs an
--   equipped gadget of HoldUp.GadgetType. One holder per NPC, one target per player. Bot Rangers / Rangers are never
--   valid targets (Rangers ignore hold-ups).
--   While held (checked every HoldUp.CheckEvery s): NPC attrs HeldUp = true, HeldBy = UserId, PawsUp pose, speech
--   "Paws up!"; CivilianService freezes it and drains + blocks its call meter. Ends on End, out of KeepRange / cone,
--   the player not Free, leaving, or MaxHoldSeconds. On end: HeldUp = false, CallResumeAt = now + ResumeDelay.
-- A hold-up counts as a crime for VisionService (HoldUp.CountsAsCrime) while it lasts.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local HoldUp = require(Shared.Config.HoldUp)
local Gadgets = require(Shared.Config.Gadgets)
local Constants = require(Shared.Constants)
local Util = require(script.Parent.Parent.Util)
local NpcBody = require(script.Parent.Parent.NpcBody)
local RemoteGuard = require(script.Parent.RemoteGuard)
local DataService = require(script.Parent.DataService)
local CivilianService = require(script.Parent.CivilianService)
local VisionService = require(script.Parent.VisionService)
local TelemetryService = require(script.Parent.TelemetryService)

type Hold = { player: Player, npc: Model, startT: number }

local HoldUpService = {}

local byPlayer: { [Player]: Hold } = {}
local byNpc: { [Model]: Hold } = {}
local started = false

local function now(): number
	return Util.now()
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function gadgetOk(player: Player): boolean
	if HoldUp.Trigger ~= "gadget" then
		return true
	end
	local p = DataService.get(player)
	if not p then
		return false
	end
	for _, g in p.season.gadgets.items do
		if g.gid == p.season.gadgets.equipped then
			return g.type == HoldUp.GadgetType and (Gadgets.Types :: any)[g.type] ~= nil
		end
	end
	return false
end

-- Why the player can't hold npc up (nil = ok). coneDeg / range differ for start vs keep.
local function holdError(player: Player, npc: Model, range: number, coneDeg: number): string?
	if not HoldUp.Enabled then
		return "Unavailable"
	end
	if not CivilianService.isTownsfolk(npc) or not npc:IsDescendantOf(workspace) then
		return "NotEligible"   -- Rangers (bot or player) and other critters are never held up
	end
	if Util.team(player) ~= "Bandit" then
		return "WrongRole"
	end
	local st = Util.strAttr(player, "CritterState", "Free")
	if st ~= "Free" then
		return "WrongState"
	end
	local root = Util.getRoot(player)
	local nroot = npc.PrimaryPart
	if not root or not nroot or not Util.isCity(root.Position) then
		return "WrongState"
	end
	local d = nroot.Position - root.Position
	if d.Magnitude > range + Constants.RANGE_SLACK then
		return "TooFar"
	end
	local fd, fl = flat(d), flat(root.CFrame.LookVector)
	if fd.Magnitude > 1 and fl.Magnitude > 0.1 then
		local angle = math.deg(math.acos(math.clamp(fd.Unit:Dot(fl.Unit), -1, 1)))
		if angle > coneDeg / 2 then
			return "NotEligible"
		end
	end
	local exclude = Util.characters()
	table.insert(exclude, npc)
	if not Util.losClear(root.Position + Vector3.new(0, 1.5, 0), nroot.Position + Vector3.new(0, 1.5, 0), exclude) then
		return "NotEligible"
	end
	if not gadgetOk(player) then
		return "NotEligible"
	end
	return nil
end

local function release(h: Hold, why: string)
	if byPlayer[h.player] == h then
		byPlayer[h.player] = nil
	end
	if byNpc[h.npc] == h then
		byNpc[h.npc] = nil
	end
	local m = h.npc
	if m.Parent then
		m:SetAttribute("HeldUp", false)
		m:SetAttribute("HeldBy", 0)
		m:SetAttribute("CallResumeAt", now() + HoldUp.ResumeDelay)
		NpcBody.setPawsUp(m, false)
	end
	TelemetryService.log("HoldUpEnd", { player = h.player.UserId, npc = m.Name, why = why,
		seconds = math.floor(now() - h.startT) })
end

local function begin(player: Player, npc: Model)
	local cur = byPlayer[player]
	if cur and cur.npc == npc then
		return
	end
	if cur then
		release(cur, "switch")
	end
	if byNpc[npc] then
		Util.toast(player, "holdup_taken")
		return
	end
	local err = holdError(player, npc, HoldUp.Range, HoldUp.ConeDeg)
	if err then
		if err ~= "NotEligible" or not CivilianService.isTownsfolk(npc) then
			Util.toast(player, err)
		end
		return
	end
	local h: Hold = { player = player, npc = npc, startT = now() }
	byPlayer[player] = h
	byNpc[npc] = h
	npc:SetAttribute("HeldUp", true)
	npc:SetAttribute("HeldBy", player.UserId)
	NpcBody.setPawsUp(npc, true)
	CivilianService.say(npc, HoldUp.Copy, 2.5)
	if HoldUp.CountsAsCrime then
		VisionService.noteCrime(player)
	end
	Util.effect("holdup", npc.PrimaryPart and (npc.PrimaryPart :: BasePart).Position or Vector3.zero, player.UserId)
	TelemetryService.log("HoldUp", { player = player.UserId, npc = npc.Name })
end

local function check()
	local t = now()
	for player, h in byPlayer do
		local why: string? = nil
		if not player.Parent or not h.npc.Parent or not h.npc:IsDescendantOf(workspace) then
			why = "gone"
		elseif t - h.startT > HoldUp.MaxHoldSeconds then
			why = "timeout"
		else
			why = holdError(player, h.npc, HoldUp.KeepRange, HoldUp.KeepConeDeg)
		end
		if why then
			release(h, why)
		elseif HoldUp.CountsAsCrime then
			VisionService.noteCrime(player)
		end
	end
end

-- Studio test helpers (DevHook).
function HoldUpService.devBegin(player: Player, npcName: string): string
	local m = CivilianService.modelByName(npcName)
	if not m then
		return "no npc"
	end
	local err = holdError(player, m, HoldUp.Range, HoldUp.ConeDeg)
	begin(player, m)
	return if byPlayer[player] then "held" else ("refused: " .. tostring(err))
end

function HoldUpService.devEnd(player: Player): boolean
	local h = byPlayer[player]
	if h then
		release(h, "end")
		return true
	end
	return false
end

function HoldUpService.isHeld(npc: Model): boolean
	return byNpc[npc] ~= nil
end

function HoldUpService.init()
	RemoteGuard.onEvent("RequestHoldUp", function(v: any): { phase: string, target: Model? }?
		if type(v) ~= "table" then
			return nil
		end
		local phase = RemoteGuard.V.enum(v.phase, { "Begin", "End" })
		if not phase then
			return nil
		end
		local target: Model? = nil
		if phase == "Begin" then
			if typeof(v.target) ~= "Instance" or not (v.target :: Instance):IsA("Model") then
				return nil
			end
			target = v.target :: Model
		end
		return { phase = phase, target = target }
	end, function(player: Player, payload: { phase: string, target: Model? })
		if payload.phase == "End" then
			local h = byPlayer[player]
			if h then
				release(h, "end")
			end
		elseif payload.target then
			begin(player, payload.target)
		end
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		local h = byPlayer[player]
		if h then
			release(h, "left")
		end
	end)
end

function HoldUpService.start()
	if started then
		return
	end
	started = true
	local acc = 0
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc >= HoldUp.CheckEvery then
			acc = 0
			check()
		end
	end)
end

return HoldUpService
