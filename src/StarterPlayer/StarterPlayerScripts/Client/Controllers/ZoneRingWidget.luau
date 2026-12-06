--!strict
-- ZoneRingWidget: one heist-site ring (Bakery Wood bezel + tinted progress arc + 3D location icon + lock + label),
-- shared by the world BillboardGuis (ZoneRingController) and the map pins (MapController). No UIGradient, no
-- TextScaled; the arc is a frame of the white ring sheet tinted with ImageColor3 (UI_STYLE §2.2 "Zone ring").
--
--   Ring (Frame, caller sizes it; width = ring diameter, height = 1.25 x width)
--     Pulse  (ImageLabel, atlas ring_pulse, tinted, OPEN only; UIScale breathes 1 -> 1.12, alpha fades)
--     Bezel  (ImageLabel, atlas ring_bezel, Size {1,0},{0.85,0})
--     Arc    (ImageLabel, ring_fill_sheet frame, Size {1,0},{0.8,0}, ImageColor3 = zone colour / grey)
--     Icon   (ImageLabel, zone_icons_sheet cell, 60% of the ring, centred on the arc centre)
--     Lock   (ImageLabel, atlas lock_badge, locked only)
--     Label  (TextLabel, Fredoka, cream + UIStroke, under the ring: clock / "Lv 5")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local UiAssets = require(Controllers.UiAssets)
local ZoneInfo = require(Controllers.ZoneInfo)

local create = UiTheme.create
local C = UiTheme.Colors

local ZoneRingWidget = {}

export type Ring = {
	frame: Frame,
	pulse: ImageLabel,
	pulseScale: UIScale,
	label: TextLabel,
	stroke: UIStroke,
	set: (ZoneInfo.Status) -> (),
	setAlpha: (number) -> (),
	phase: string,
}

local GREY = Color3.fromHex("B9B2A8")
local AX, AY = UiAssets.RingArcCentre.X / 128, UiAssets.RingArcCentre.Y / 128

local function restockTint(c: Color3): Color3
	return c:Lerp(GREY, 0.75)
end

-- opts.textSize: base size registered with UiTheme (screen UI); nil = caller drives TextSize (billboards).
function ZoneRingWidget.new(zone: ZoneInfo.Zone, opts: { textSize: number?, zIndex: number? }?): Ring
	local o = opts or {}
	local z0 = o.zIndex or 1
	local frame: Frame = create("Frame", {
		Name = "Ring_" .. zone.id,
		BackgroundTransparency = 1,
		ZIndex = z0,
	})
	-- inner square (ring) occupies the top 80% of the frame
	local sq: Frame = create("Frame", {
		Name = "Square",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 0.8),
		ZIndex = z0,
		Parent = frame,
	})
	local pulse: ImageLabel = create("ImageLabel", {
		Name = "Pulse",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(AX, AY),
		Position = UDim2.fromScale(AX, AY),
		Size = UDim2.fromScale(1, 1),
		ImageColor3 = zone.color,
		ImageTransparency = 1,
		ZIndex = z0,
		Parent = sq,
	})
	UiAssets.applyHud(pulse, "ring_pulse")
	local pulseScale: UIScale = create("UIScale", { Scale = 1, Parent = pulse })
	local bezel: ImageLabel = create("ImageLabel", {
		Name = "Bezel",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 136 / 128),
		ZIndex = z0 + 1,
		Parent = sq,
	})
	UiAssets.applyHud(bezel, "ring_bezel")
	local arc: ImageLabel = create("ImageLabel", {
		Name = "Arc",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		ImageColor3 = zone.color,
		ZIndex = z0 + 2,
		Parent = sq,
	})
	UiAssets.applyRingFrame(arc, 0)
	local icon: ImageLabel = create("ImageLabel", {
		Name = "Icon",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(AX, AY - 0.01),
		Size = UDim2.fromScale(0.6, 0.6),
		ScaleType = Enum.ScaleType.Fit,
		ZIndex = z0 + 3,
		Parent = sq,
	})
	if zone.icon ~= nil then
		UiAssets.applyZoneIcon(icon, zone.icon)
	else
		icon.Image = UiAssets.icon("currency_crumbs")
	end
	local lock: ImageLabel = create("ImageLabel", {
		Name = "Lock",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.74, 0.72),
		Size = UDim2.fromScale(0.36, 0.385),
		Visible = false,
		ZIndex = z0 + 4,
		Parent = sq,
	})
	UiAssets.applyHud(lock, "lock_badge")
	local label: TextLabel = create("TextLabel", {
		Name = "Label",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.79),
		Size = UDim2.fromScale(1.4, 0.21),
		FontFace = UiTheme.HeaderFont,
		TextColor3 = C.Cream,
		Text = "",
		TextWrapped = false,
		TextScaled = false,
		TextSize = 14,
		ZIndex = z0 + 5,
		Parent = frame,
	})
	local stroke: UIStroke
	if o.textSize then
		UiTheme.registerText(label, o.textSize)
		stroke = UiTheme.stroke(label, 1)
	else
		stroke = create("UIStroke", {
			Color = C.Outline,
			Thickness = 2,
			LineJoinMode = Enum.LineJoinMode.Round,
			Parent = label,
		})
	end

	local alpha = 1
	local phase = ""
	local lastFrame = -1
	local ring: Ring
	local function applyAlpha()
		local t = 1 - alpha
		local dimmed = if phase == "locked" then 0.25 else 0
		bezel.ImageTransparency = t
		arc.ImageTransparency = t
		icon.ImageTransparency = math.max(t, dimmed)
		lock.ImageTransparency = t
		label.TextTransparency = t
		stroke.Transparency = t
	end
	ring = {
		frame = frame,
		pulse = pulse,
		pulseScale = pulseScale,
		label = label,
		stroke = stroke,
		phase = "",
		set = function(st: ZoneInfo.Status)
			if st.phase ~= phase then
				phase = st.phase
				ring.phase = phase
				lock.Visible = phase == "locked"
				arc.Visible = phase ~= "locked"
				arc.ImageColor3 = if phase == "restock" then restockTint(zone.color) else zone.color
				bezel.ImageColor3 = if phase == "locked" then Color3.fromRGB(150, 140, 132) else Color3.new(1, 1, 1)
				icon.ImageColor3 = if phase == "locked" then Color3.fromRGB(120, 112, 106) else Color3.new(1, 1, 1)
				label.TextColor3 = if phase == "open"
					then C.Cream
					elseif phase == "restock" then Color3.fromHex("D9CDBC")
					else Color3.fromHex("BFB3A3")
				pulse.Visible = phase == "open"
				applyAlpha()
			end
			local f = math.floor(st.frac * UiAssets.RingFrames + 0.5)
			if f ~= lastFrame then
				lastFrame = f
				UiAssets.applyRingFrame(arc, st.frac)
			end
			if label.Text ~= st.label then
				label.Text = st.label
			end
		end,
		setAlpha = function(a: number)
			a = math.clamp(a, 0, 1)
			if math.abs(a - alpha) < 0.01 and a ~= 0 and a ~= 1 then
				return
			end
			alpha = a
			applyAlpha()
		end,
	}
	return ring
end

return ZoneRingWidget
