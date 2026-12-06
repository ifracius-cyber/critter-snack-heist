--!strict
-- ZoneRingController: a world ring above every heist site (owner 2026-12-06: "put these rings on the building
-- location themselves and make them fade in and out based on distance"). Display only; reads ZoneInfo.
--
-- Client-local instances (nothing replicates):
--   workspace.CurrentCamera.ZoneRingAnchors (Folder) -> Anchor_<zoneId> (Part, Anchored, Transparency 1,
--       CanCollide/CanQuery/CanTouch false, 0.2 stud) at ZoneInfo anchor (camera children never stream out)
--   PlayerGui.ZoneRings (Folder) -> Billboard_<zoneId> (BillboardGui, Adornee = Anchor, AlwaysOnTop false,
--       LightInfluence 0, MaxDistance 230, Size {5,48},{6.25,60} = 5 studs + 48 px wide: grows a little as you
--       approach, never vanishes far away, ResetOnSpawn n/a) -> Ring (ZoneRingWidget, Size {1,0},{1,0})
-- One 10 Hz loop: distance from the camera focus (character root, else camera) -> alpha
--   0 beyond 220, 220 -> 160 fade in, 160 -> 40 full, 40 -> 25 ... 15 fade out (never covers the door)
-- plus state/arc/clock refresh and label TextSize from the billboard's pixel height (fixed sizes, no TextScaled).
-- OPEN pulse: UIScale 1.12 <-> 1.26 + alpha, 1.6 s sine on Heartbeat only while a pulsing ring is visible;
-- reduced motion = no pulse. Phase change (open/restock) on a visible ring plays UiSounds "success"/"close" once.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local UiSounds = require(Controllers.UiSounds)
local ZoneInfo = require(Controllers.ZoneInfo)
local ZoneRingWidget = require(Controllers.ZoneRingWidget)
local MapView = require(ReplicatedStorage.Shared.Config.MapView)

local player = Players.LocalPlayer
local create = UiTheme.create

local ZoneRingController = {}

type Entry = {
	zone: ZoneInfo.Zone,
	anchor: Part,
	billboard: BillboardGui,
	ring: ZoneRingWidget.Ring,
	alpha: number,
	phase: string,
	textSize: number,
}

local entries: { [string]: Entry } = {}
local anchorFolder: Folder
local guiFolder: Folder

local R = MapView.ring

local function alphaFor(d: number): number
	if d >= R.fadeInFar then
		return 0
	elseif d > R.fullFar then
		return (R.fadeInFar - d) / (R.fadeInFar - R.fullFar)
	elseif d >= R.fullNear then
		return 1
	elseif d > R.fadeOutNear then
		return 0.35 + 0.65 * (d - R.fadeOutNear) / (R.fullNear - R.fadeOutNear)
	elseif d > R.goneNear then
		return 0.35 * (d - R.goneNear) / (R.fadeOutNear - R.goneNear)
	end
	return 0
end

local function focusPosition(): Vector3
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if hrp and hrp:IsA("BasePart") then
		return hrp.Position
	end
	local cam = workspace.CurrentCamera
	return if cam then cam.CFrame.Position else Vector3.zero
end

local function add(zone: ZoneInfo.Zone)
	if entries[zone.id] then
		return
	end
	local anchor: Part = create("Part", {
		Name = "Anchor_" .. zone.id,
		Anchored = true,
		CanCollide = false,
		CanQuery = false,
		CanTouch = false,
		CastShadow = false,
		Transparency = 1,
		Size = Vector3.new(0.2, 0.2, 0.2),
		Position = zone.anchor,
		Parent = anchorFolder,
	})
	local bb: BillboardGui = create("BillboardGui", {
		Name = "Billboard_" .. zone.id,
		Adornee = anchor,
		AlwaysOnTop = false,
		LightInfluence = 0,
		MaxDistance = R.fadeInFar + 10,
		Size = UDim2.new(5, 48, 6.25, 60),
		ResetOnSpawn = false,
		Enabled = false,
		Parent = guiFolder,
	})
	local ring = ZoneRingWidget.new(zone, nil)
	ring.frame.Size = UDim2.fromScale(1, 1)
	ring.frame.Parent = bb
	entries[zone.id] = { zone = zone, anchor = anchor, billboard = bb, ring = ring, alpha = 0, phase = "", textSize = 0 }
end

local function tick()
	local focus = focusPosition()
	local now = workspace:GetServerTimeNow()
	for _, e in entries do
		if (e.anchor.Position - e.zone.anchor).Magnitude > 0.05 then
			e.anchor.Position = e.zone.anchor
		end
		local d = (e.zone.anchor - focus).Magnitude
		local a = if e.zone.anchor == Vector3.zero then 0 else alphaFor(d)
		local visible = a > 0.01
		if e.billboard.Enabled ~= visible then
			e.billboard.Enabled = visible
		end
		if visible then
			local st = ZoneInfo.status(e.zone, now)
			if e.phase ~= "" and st.phase ~= e.phase and st.phase ~= "locked" and e.phase ~= "locked" and a > 0.5 then
				UiSounds.play(if st.phase == "open" then "success" else "close")
			end
			e.phase = st.phase
			e.ring.set(st)
			e.ring.setAlpha(a)
			e.alpha = a
			local h = e.billboard.AbsoluteSize.Y
			local ts = math.clamp(math.floor(h * 0.16), 11, 24)
			if ts ~= e.textSize then
				e.textSize = ts
				e.ring.label.TextSize = ts
				e.ring.stroke.Thickness = if ts >= 18 then 3 else 2
			end
		else
			e.phase = ZoneInfo.status(e.zone, now).phase
			e.alpha = 0
		end
	end
end

local pulseClock = 0
local function pulse(dt: number)
	if UiTheme.isReducedMotion() then
		for _, e in entries do
			e.ring.pulse.ImageTransparency = 1
		end
		return
	end
	pulseClock += dt
	local s = 0.5 + 0.5 * math.sin(pulseClock * (2 * math.pi / 1.6))
	for _, e in entries do
		if e.billboard.Enabled and e.ring.phase == "open" then
			e.ring.pulseScale.Scale = 1.12 + 0.14 * s
			e.ring.pulse.ImageTransparency = 1 - e.alpha * (0.15 + 0.4 * (1 - s))
		end
	end
end

function ZoneRingController.init()
	ZoneInfo.init()
	local cam = workspace.CurrentCamera
	anchorFolder = create("Folder", { Name = "ZoneRingAnchors", Parent = cam })
	workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(function()
		if workspace.CurrentCamera then
			anchorFolder.Parent = workspace.CurrentCamera
		end
	end)
	guiFolder = create("Folder", { Name = "ZoneRings", Parent = player:WaitForChild("PlayerGui") })
	ZoneInfo.onAdded(add)
	task.spawn(function()
		while guiFolder.Parent do
			tick()
			task.wait(0.1)
		end
	end)
	RunService.Heartbeat:Connect(pulse)
end

return ZoneRingController
