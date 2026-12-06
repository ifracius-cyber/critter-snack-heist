--!strict
-- FeedbackController: listens to the cosmetic server -> client remotes (CONTRACTS §3.3) and turns
-- them into feel: NotifyEffect (URE) -> VfxController.play, NotifyHit (URE) -> hit pop + damage
-- number, NotifyKO -> "Knocked out!" overlay with respawn countdown, NotifyTravel -> toast + fade.
-- Payloads are untrusted shapes: every field is type-checked; nothing here writes game state.
-- Copy rule: never "dead", "kill" or "die". KO copy is "Knocked out!" with dizzy stars.
--
-- ScreenGui "KoOverlay" (DisplayOrder 25, Enabled false, ResetOnSpawn false, IgnoreGuiInset true)
--   Dim (Frame, full screen, black, BackgroundTransparency 1 -> 0.5)
--   Card (Frame, AnchorPoint .5,.5, Position {0.5,0},{0.45,0}, Size {0.95,0},{0.48,0} RelativeYY, AR 2) -> UIScale pop
--     Panel (panel_wood, Slice)  Header (header_plank + "Knocked out!" Fredoka, stroke + hard shadow)
--     Stars (Frame) -> Star1..3 (flat glyph_star, gentle sway; static under reduced motion)
--     Detail (TextLabel "Your snacks dropped nearby!", Builder Sans Bold 16, dark brown)
--     Countdown (TextLabel "Back to town in 3", Fredoka 20, gold + stroke)
--
-- ScreenGui "TravelFade" (DisplayOrder 40, Enabled false, ResetOnSpawn false, IgnoreGuiInset true)
--   Fade (Frame, full screen, #1A1A2E, BackgroundTransparency 1 -> 0)
--     Label (TextLabel "Off we go...", header style, AnchorPoint .5,.5, Size {0.5,0},{0.08,0})
--
-- Folder "DamageNumbers" under PlayerGui
--   Dmg_<n> (BillboardGui, Adornee = pooled world Attachment, Size {3,0},{1.2,0} studs, AlwaysOnTop)
--     Amount (TextLabel, header style; gold = your hit, orange = you got hit)

local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)
local VfxController = require(Controllers.VfxController)
local ToastController = require(Controllers.ToastController)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local FeedbackController = {}

------------------------------------------------------------------ payload guards
local function num(v: any, default: number): number
	return if type(v) == "number" and v == v then v else default
end

local function vec(v: any): Vector3?
	return if typeof(v) == "Vector3" then v else nil
end

------------------------------------------------------------------ damage numbers
local MAX_NUMBERS = 8
local numbersFolder: Folder
local numberCount = 0
local liveNumbers = 0

local function showDamageNumber(position: Vector3, amount: number, received: boolean)
	if liveNumbers >= MAX_NUMBERS then
		return
	end
	liveNumbers += 1
	numberCount += 1
	local rm = UiTheme.isReducedMotion()
	local anchor: Attachment = create("Attachment", {
		Name = "DmgAnchor",
		Parent = workspace.Terrain,
	})
	anchor.WorldPosition = position + Vector3.new((math.random() - 0.5) * 1.2, 1.5, 0)
	local bb: BillboardGui = create("BillboardGui", {
		Name = "Dmg_" .. numberCount,
		Adornee = anchor,
		Size = UDim2.fromOffset(120, 48),
		AlwaysOnTop = true,
		LightInfluence = 0,
		MaxDistance = 120,
		ResetOnSpawn = false,
		Parent = numbersFolder,
	})
	local label: TextLabel = create("TextLabel", {
		Name = "Amount",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		Text = (if received then "-" else "") .. tostring(math.floor(amount + 0.5)),
		TextSize = 30,
		Parent = bb,
	})
	UiTheme.styleHeader(label)
	label.TextColor3 = if received then C.RobberOrange else C.Gold
	local life = 0.7
	if rm then
		TweenService:Create(label, TweenInfo.new(life, Enum.EasingStyle.Linear), { TextTransparency = 1 }):Play()
	else
		local scale: UIScale = create("UIScale", { Scale = 1.3, Parent = label })
		TweenService:Create(scale, TweenInfo.new(0.12, Enum.EasingStyle.Back), { Scale = 1 }):Play()
		TweenService:Create(bb, TweenInfo.new(life, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
			StudsOffsetWorldSpace = Vector3.new(0, 2, 0),
		}):Play()
		TweenService:Create(label, TweenInfo.new(life * 0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, life * 0.5), {
			TextTransparency = 1,
		}):Play()
	end
	task.delay(life + 0.05, function()
		bb:Destroy()
		anchor:Destroy()
		liveNumbers -= 1
	end)
end

-- Small camera nudge when the local player is hit (≤ 0.3 studs, ≤ 0.25 s; smaller on touch).
local shakeToken = 0
local function hitShake()
	if UiTheme.isReducedMotion() then
		return
	end
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not hum then
		return
	end
	shakeToken += 1
	local token = shakeToken
	local mag = if UserInputService.TouchEnabled then 0.15 else 0.28
	local h = hum :: Humanoid
	-- B6 first person: shake around the critter's eye height (CritterController), not the head centre.
	local base = Vector3.new(0, tonumber(h:GetAttribute("BaseCameraOffsetY")) or 0, 0)
	task.spawn(function()
		local t0 = os.clock()
		while os.clock() - t0 < 0.2 and shakeToken == token and h.Parent do
			local k = 1 - (os.clock() - t0) / 0.2
			h.CameraOffset = base + Vector3.new((math.random() - 0.5) * 2 * mag * k, (math.random() - 0.5) * 2 * mag * k, 0)
			task.wait()
		end
		if shakeToken == token and h.Parent then
			h.CameraOffset = base
		end
	end)
end

local function onHit(payload: any)
	if type(payload) ~= "table" then
		return
	end
	local pos = vec(payload.position)
	local amount = num(payload.amount, 0)
	if not pos then
		return
	end
	local attacker = num(payload.attackerUserId, 0)
	local target = num(payload.targetUserId, 0)
	VfxController.play("hit_pop", pos, attacker)
	if amount <= 0 then
		return
	end
	if attacker == player.UserId then
		showDamageNumber(pos, amount, false)
	elseif target == player.UserId then
		showDamageNumber(pos, amount, true)
		hitShake()
	end
end

------------------------------------------------------------------ KO overlay
local koGui: ScreenGui
local koDim: Frame
local koCard: Frame
local koStars: Frame
local koDetail: TextLabel
local koCountdown: TextLabel
local koToken = 0

local RESPAWN_TEXT: { [string]: string } = {
	Town = "Back to town in %d",
	Den = "Heading home in %d",
	RangerHQ = "Back to Ranger HQ in %d",
}

local function buildKoOverlay()
	koGui = UiTheme.screenGui("KoOverlay", 25)
	koGui.IgnoreGuiInset = true
	koGui.ScreenInsets = Enum.ScreenInsets.None
	koGui.Enabled = false
	koDim = create("Frame", {
		Name = "Dim",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Parent = koGui,
	})
	-- Storybook card: wood panel, plank title, three flat gold stars swaying, cream text on the board.
	koCard = create("Frame", {
		Name = "Card",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.45),
		Size = UDim2.fromScale(0.95, 0.48),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		BackgroundTransparency = 1,
		Parent = koGui,
	})
	create("UIAspectRatioConstraint", { AspectRatio = 2, Parent = koCard })
	UiTheme.Panel({ Name = "Panel", Size = UDim2.fromScale(1, 1), Parent = koCard })
	UiTheme.Header("Knocked out!", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.02),
		Size = UDim2.fromScale(0.7, 0.24),
		ZIndex = 4,
		Parent = koCard,
	}, 24)
	koStars = create("Frame", {
		Name = "Stars",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.2),
		Size = UDim2.fromScale(0.5, 0.26),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = koCard,
	})
	create("UIListLayout", {
		FillDirection = Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		Padding = UDim.new(0.06, 0),
		Parent = koStars,
	})
	for i = 1, 3 do
		UiTheme.glyphImage("star", {
			Name = "Star" .. i,
			LayoutOrder = i,
			Size = UDim2.fromScale(if i == 2 then 1 else 0.8, if i == 2 then 1 else 0.8),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			ZIndex = 2,
			Parent = koStars,
		})
	end
	koDetail = UiTheme.text({
		Name = "Detail",
		Position = UDim2.fromScale(0.08, 0.5),
		Size = UDim2.fromScale(0.84, 0.16),
		Text = "",
		TextWrapped = false,
		ZIndex = 2,
		Parent = koCard,
	}, { size = 16, font = UiTheme.BodyFont, color = C.Outline })
	koCountdown = UiTheme.text({
		Name = "Countdown",
		Position = UDim2.fromScale(0.08, 0.68),
		Size = UDim2.fromScale(0.84, 0.18),
		Text = "",
		TextWrapped = false,
		ZIndex = 2,
		Parent = koCard,
	}, { size = 20, font = UiTheme.HeaderFont, color = C.Gold, stroke = 1 })
end

local function hideKo(token: number)
	if koToken ~= token then
		return
	end
	local rm = UiTheme.isReducedMotion()
	local fade = TweenService:Create(koDim, TweenInfo.new(if rm then 0 else 0.3), { BackgroundTransparency = 1 })
	fade.Completed:Connect(function()
		if koToken == token then
			koGui.Enabled = false
		end
	end)
	fade:Play()
	koCard.Visible = false
end

local function onKO(payload: any)
	if type(payload) ~= "table" then
		return
	end
	koToken += 1
	local token = koToken
	local respawnAt = num(payload.respawnAt, workspace:GetServerTimeNow() + 3)
	local kind = if type(payload.respawnKind) == "string" then payload.respawnKind else "Town"
	local template = RESPAWN_TEXT[kind] or RESPAWN_TEXT.Town
	local dropped = num(payload.dropped, 0)
	koDetail.Text = if dropped > 0 then "Your snacks dropped nearby!" else "Shake it off..."

	local rm = UiTheme.isReducedMotion()
	koGui.Enabled = true
	koCard.Visible = true
	for _, st in koStars:GetChildren() do
		if st:IsA("GuiObject") then
			st.Rotation = 0
		end
	end
	if rm then
		koDim.BackgroundTransparency = 0.5
	else
		koDim.BackgroundTransparency = 1
		TweenService:Create(koDim, TweenInfo.new(0.3), { BackgroundTransparency = 0.5 }):Play()
		local s: UIScale = koCard:FindFirstChildOfClass("UIScale") or create("UIScale", { Parent = koCard })
		s.Scale = 0.85
		TweenService:Create(s, TweenInfo.new(0.2, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end

	task.spawn(function()
		local t0 = os.clock()
		while koToken == token do
			local left = respawnAt - workspace:GetServerTimeNow()
			if left <= 0 then
				break
			end
			koCountdown.Text = string.format(template, math.max(1, math.ceil(left)))
			if not rm then
				-- Gentle dizzy sway: ±10° over ~1.2 s, never a flash.
				local r = math.sin((os.clock() - t0) * 5) * 10
				for i, st in koStars:GetChildren() do
					if st:IsA("GuiObject") then
						st.Rotation = if i % 2 == 0 then -r else r
					end
				end
			end
			task.wait(0.05)
		end
		hideKo(token)
	end)
end

------------------------------------------------------------------ travel
local travelGui: ScreenGui
local travelFade: Frame
local travelLabel: TextLabel
local travelToken = 0

local LOBBY_TEXT: { [string]: string } = {
	SaveFailed = "Couldn't save your trip. Try again from the lobby.",
	TeleportFailed = "Couldn't reach the other side. Try again from the lobby.",
}

local function buildTravelFade()
	travelGui = UiTheme.screenGui("TravelFade", 40)
	travelGui.IgnoreGuiInset = true
	travelGui.ScreenInsets = Enum.ScreenInsets.None
	travelGui.Enabled = false
	travelFade = create("Frame", {
		Name = "Fade",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = C.Stroke,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Parent = travelGui,
	})
	travelLabel = create("TextLabel", {
		Name = "Label",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.5, 0.08),
		Text = "Off we go...",
		TextTransparency = 1,
		Parent = travelFade,
	})
	UiTheme.styleHeader(travelLabel)
	UiTheme.registerText(travelLabel, 26)
end

local function setFade(on: boolean, text: string?)
	travelToken += 1
	local token = travelToken
	local t = if UiTheme.isReducedMotion() then 0 else 0.4
	if text then
		travelLabel.Text = text
	end
	if on then
		travelGui.Enabled = true
		TweenService:Create(travelFade, TweenInfo.new(t), { BackgroundTransparency = 0 }):Play()
		TweenService:Create(travelLabel, TweenInfo.new(t), { TextTransparency = 0 }):Play()
		-- Safety: never leave the screen dark if the follow-up phase is lost (Studio simulates arrival).
		task.delay(8, function()
			if travelToken == token then
				setFade(false)
			end
		end)
	else
		TweenService:Create(travelLabel, TweenInfo.new(t), { TextTransparency = 1 }):Play()
		local tw = TweenService:Create(travelFade, TweenInfo.new(t), { BackgroundTransparency = 1 })
		tw.Completed:Connect(function()
			if travelToken == token then
				travelGui.Enabled = false
			end
		end)
		tw:Play()
	end
end

local function onTravel(payload: any)
	if type(payload) ~= "table" or type(payload.phase) ~= "string" then
		return
	end
	local phase: string = payload.phase
	if phase == "Boarding" then
		local endsAt = num(payload.boardingEndsAt, 0)
		local left = math.max(0, math.ceil(endsAt - workspace:GetServerTimeNow()))
		ToastController.show(if left > 0 then ("All aboard! Leaving in %d s"):format(left) else "All aboard!", C.CatcherBlue)
	elseif phase == "Banked" then
		local b = if type(payload.banked) == "table" then payload.banked else {}
		local items = num(b.items, 0)
		local crumbs = num(b.crumbs, 0)
		local value = num(b.value, 0)
		local text = if items > 0
			then ("Banked %d snack%s safely! Worth %d"):format(items, if items == 1 then "" else "s", math.floor(value + 0.5))
			else "Home safe!"
		if crumbs > 0 then
			text ..= ("  +%d Crumbs"):format(math.floor(crumbs + 0.5))
		end
		ToastController.show(text, C.Gold)
	elseif phase == "Teleporting" then
		setFade(true, "Off we go...")
	elseif phase == "Retry" then
		setFade(true, "Still traveling...")
	elseif phase == "Failed" then
		setFade(false)
		ToastController.show("That trip didn't work. Try again!", C.RobberOrange)
	elseif phase == "Lobby" then
		setFade(false)
		local reason = if type(payload.reason) == "string" then payload.reason else ""
		ToastController.show(LOBBY_TEXT[reason] or "Back in the tunnel lobby.", C.CatcherBlue)
	end
end

------------------------------------------------------------------ effects
local function onEffect(payload: any)
	if type(payload) ~= "table" or type(payload.effect) ~= "string" then
		return
	end
	local pos = vec(payload.position)
	if not pos then
		return
	end
	VfxController.play(payload.effect, pos, num(payload.userId, 0))
end

------------------------------------------------------------------ init
function FeedbackController.init()
	VfxController.init()
	numbersFolder = create("Folder", { Name = "DamageNumbers", Parent = player:WaitForChild("PlayerGui") })
	buildKoOverlay()
	buildTravelFade()

	Net.on("NotifyEffect", onEffect)
	Net.on("NotifyHit", onHit)
	Net.on("NotifyKO", onKO)
	Net.on("NotifyTravel", onTravel)

	-- Close the KO overlay early if the server clears KO before the countdown ends.
	player:GetAttributeChangedSignal("CritterState"):Connect(function()
		if koGui.Enabled and player:GetAttribute("CritterState") ~= "KO" then
			local left = num(player:GetAttribute("KOUntil"), 0) - workspace:GetServerTimeNow()
			if left <= 0 then
				hideKo(koToken)
			end
		end
	end)
end

return FeedbackController
