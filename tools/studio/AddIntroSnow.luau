--!nocheck
-- AddIntroSnow (owner 2026-12-20: "Add snow falling down too"; flakes approved "yes thats fine").
-- The look is made in Blender (Assets/blender/auctioneer/vfx/build_snow_flakes.py); Studio only plays the sheets.
-- Images (group 6338302): crystals 99645401706386, soft 91747258467163, each Grid2x2 white on transparent.
-- Adds a SnowFall model to the outdoor intro sets (Alley, Street, and the yard in front of Home's door, never over
-- the interior). Each volume is a transparent part high up with layered emitters: crisp crystals near, soft flakes
-- for depth. FlipbookStartRandom + framerate 0 keeps each flake on one random design. Re-run safe.
local CRYSTALS = "rbxassetid://99645401706386"
local SOFT = "rbxassetid://91747258467163"
local Sets = game.ReplicatedStorage.Intro.Sets
local NS, NR = NumberSequence.new, NumberRange.new
local K = NumberSequenceKeypoint.new

local function emitter(parent, name, tex, rate, size, alpha)
	local e = Instance.new("ParticleEmitter")
	e.Name = name
	e.Texture = tex
	e.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid2x2
	e.FlipbookMode = Enum.ParticleFlipbookMode.Loop
	e.FlipbookFramerate = NR(0)
	e.FlipbookStartRandom = true
	e.EmissionDirection = Enum.NormalId.Bottom
	e.Shape = Enum.ParticleEmitterShape.Box
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.Rate = rate
	e.Lifetime = NR(8, 11)
	e.Speed = NR(3, 5)
	e.SpreadAngle = Vector2.new(12, 12)
	e.Acceleration = Vector3.new(0.5, -0.4, 0.25) -- light drift
	e.Rotation = NR(0, 360)
	e.RotSpeed = NR(-45, 45)
	e.Size = NS({ K(0, size), K(1, size * 0.85) })
	e.Transparency = NS({ K(0, 1), K(0.08, alpha), K(0.9, alpha), K(1, 1) })
	e.LightEmission = 0.25
	e.LightInfluence = 0.6
	e.Orientation = Enum.ParticleOrientation.FacingCamera
	e.Parent = parent
	return e
end

local function volume(set, name, x0, z0, x1, z1, top, near)
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
	p.Transparency = 1
	p.CastShadow = false
	p.Size = Vector3.new(x1 - x0, 2, z1 - z0)
	p.CFrame = CFrame.new((x0 + x1) / 2, top, (z0 + z1) / 2)
	local area = (x1 - x0) * (z1 - z0)
	if near then emitter(p, "Crystals", CRYSTALS, math.floor(area / 70), 0.5, 0.05) end
	emitter(p, "Soft", SOFT, math.floor(area / (near and 45 or 60)), near and 0.38 or 0.6, near and 0.25 or 0.4)
	p.Parent = set
	return p
end

for _, setName in { "Alley", "Street", "Home" } do
	local old = Sets[setName]:FindFirstChild("SnowFall")
	if old then old:Destroy() end
end
local function fall(setName)
	local m = Instance.new("Model"); m.Name = "SnowFall"; m.Parent = Sets[setName]
	return m
end
-- Alley: camera near (7, 4, 13) looking down -Z; near flakes over the alley mouth, soft flakes down the lane
local A = fall("Alley")
volume(A, "SnowNear", -12, -14, 24, 24, 26, true)
volume(A, "SnowLane", -20, -64, 50, -14, 34, false)
-- Street: the bike rides along x -3 from z 9 to z -19, camera behind and above
local S = fall("Street")
volume(S, "SnowNear", -26, -36, 26, 34, 26, true)
volume(S, "SnowFar", -70, -110, 70, -36, 40, false)
-- Home: only the porch and yard in front of the door (house front wall at z 0)
local H = fall("Home")
volume(H, "SnowYard", -18, 3, 22, 34, 22, true)
local made = {}
for _, s in { A, S, H } do
	for _, p in s:GetChildren() do table.insert(made, s.Parent.Name .. "." .. p.Name .. " emitters=" .. #p:GetChildren()) end
end
return table.concat(made, "\n")
-- Then capped for cheap devices (applied 2026-12-20): Street SnowNear Crystals 30/s, Soft 50/s; SnowFar Soft 70/s.
-- Playtest-tuned (2026-12-20): all emitters LightInfluence 0.3; Crystals Size 0.32 -> 0.28; Alley SnowNear resized to
-- 36x30 at (6, 26, -7) (z -22..8, so flakes stay a few studs from the camera at z ~13), Crystals 16/s, Soft 26/s.
-- Owner 2026-12-20 12:18 "Make the particles smaller and more dense with less offset" (applied): every emitter Rate x2.5,
-- SpreadAngle 3, Acceleration (0.12, -0.4, 0.06), Speed 3.5..4.5; sizes Crystals 0.18, near Soft 0.2, far Soft 0.32.
-- Rates now: Alley near 40/65, lane 145; Street near 75/125, far 175; Home yard 42/67.
-- Owner 2026-12-20 12:19 "Make the flakes fall slowly too, not too fast" (applied): Speed 1.6..2.2, Acceleration
-- (0.06, -0.08, 0.03), RotSpeed -25..25, Rate x0.6; each volume part now spans ground to its top (Size.Y = top,
-- centred at top/2) so the air is full the moment a shot cuts in; Lifetime 10..14.
