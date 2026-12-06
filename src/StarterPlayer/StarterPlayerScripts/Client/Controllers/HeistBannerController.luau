--!strict
-- HeistBannerController (owner feedback #2 C11, CONTRACTS §8k): announcement banner + countdown for the server-wide
-- Big Heist, a world marker over the drop site, and toasts. Display only (HeistEventService owns the event).
-- Its own GUI (HudController is not touched). State comes from NotifyHeistEvent and, for late joiners, the
-- ReplicatedStorage.ServerState Heist* attributes (Config/Heists).
--
-- ScreenGui "HeistBanner" (DisplayOrder 6, ResetOnSpawn false, CoreUISafeInsets)
--   Banner (ImageButton header_plank, top-centre under the currency bar, RelativeYY) -> Punch (UIScale)
--     Star (glyph star)  Title (TextLabel)  Detail (TextLabel: countdown + site, team-specific)
--   tap = open the island map (Main.client sets HeistBannerController.onOpenMap)
-- workspace.Terrain.HeistMarker (Attachment, client-local) -> HeistMarkerGui (BillboardGui, AlwaysOnTop)
--   -> Star (glyph star), Distance (TextLabel)
-- Wood + gold sprites only; no UIGradient, no TextScaled. Updates at 4 Hz only while an event is announced.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Controllers = script.Parent
local UiTheme = require(Controllers.UiTheme)
local Net = require(Controllers.Net)
local ToastController = require(Controllers.ToastController)
local Heists = require(ReplicatedStorage.Shared.Config.Heists)

local player = Players.LocalPlayer
local create = UiTheme.create
local C = UiTheme.Colors

local HeistBannerController = {}

-- Main.client sets this (closes other modals, then opens the map).
HeistBannerController.onOpenMap = nil :: (() -> ())?

type View = { phase: string, kind: string, title: string, site: string, pos: Vector3, startsAt: number, endsAt: number }

local gui: ScreenGui
local banner: ImageButton
local punch: UIScale
local titleLabel: TextLabel
local detailLabel: TextLabel
local markerAttach: Attachment
local markerGui: BillboardGui
local distLabel: TextLabel
local view: View? = nil
local running = false

------------------------------------------------------------------ helpers
local function fmtTime(seconds: number): string
	local s = math.max(math.floor(seconds + 0.5), 0)
	return ("%d:%02d"):format(s // 60, s % 60)
end

local function nameOf(userId: number?): string
	if type(userId) ~= "number" then
		return "A Bandit"
	end
	if userId == player.UserId then
		return "You"
	end
	local p = Players:GetPlayerByUserId(userId)
	return if p then p.DisplayName else "A Bandit"
end

local function isRanger(): boolean
	return player:GetAttribute("Team") == "Ranger"
end

local function siteName(siteId: string): string
	for _, s in Heists.Sites do
		if s.id == siteId then
			return s.name
		end
	end
	return "the island"
end

local function readState(): View?
	local state = ReplicatedStorage:FindFirstChild("ServerState")
	if not state then
		return nil
	end
	local phase = state:GetAttribute("HeistPhase")
	local pos = state:GetAttribute("HeistPos")
	if (phase ~= "Warning" and phase ~= "Live") or typeof(pos) ~= "Vector3" then
		return nil
	end
	local function str(name: string): string
		local v = state:GetAttribute(name)
		return if type(v) == "string" then v else ""
	end
	local function num(name: string): number
		local v = state:GetAttribute(name)
		return if type(v) == "number" then v else 0
	end
	return {
		phase = phase :: string, kind = str("HeistKind"), title = str("HeistTitle"),
		site = if str("HeistSiteName") ~= "" then str("HeistSiteName") else siteName(str("HeistSiteId")),
		pos = pos :: Vector3, startsAt = num("HeistStartsAt"), endsAt = num("HeistEndsAt"),
	}
end

------------------------------------------------------------------ banner
local function refresh()
	local v = view
	if not v then
		banner.Visible = false
		markerGui.Enabled = false
		return
	end
	local now = workspace:GetServerTimeNow()
	banner.Visible = true
	titleLabel.Text = string.upper(if v.title ~= "" then v.title else "Big Heist")
	if v.phase == "Warning" then
		detailLabel.Text = ("Starts in %s at %s"):format(fmtTime(v.startsAt - now), v.site)
	elseif isRanger() then
		detailLabel.Text = ("LIVE %s - guard %s!"):format(fmtTime(v.endsAt - now), v.site)
	else
		local verb = if v.kind == "Cargo" then "grab the cargo" else "crack it open"
		detailLabel.Text = ("LIVE %s - %s at %s"):format(fmtTime(v.endsAt - now), verb, v.site)
	end
	markerAttach.WorldPosition = v.pos + Vector3.new(0, 4, 0)
	markerGui.Enabled = true
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if hrp and hrp:IsA("BasePart") then
		distLabel.Text = ("%dm"):format(math.floor((hrp.Position - v.pos).Magnitude / 3.57 + 0.5))   -- ~studs -> metres
	else
		distLabel.Text = ""
	end
end

local function ensureLoop()
	if running then
		return
	end
	running = true
	task.spawn(function()
		while view do
			refresh()
			task.wait(0.25)
		end
		running = false
		refresh()
	end)
end

local function setView(v: View?)
	local was = view
	view = v
	if v and (not was or was.phase ~= v.phase) then
		UiTheme.punch(punch, 1.12)
	end
	if v then
		ensureLoop()
	end
	refresh()
end

------------------------------------------------------------------ events
local function onNotify(msg: any)
	if type(msg) ~= "table" or type(msg.phase) ~= "string" then
		return
	end
	local title = if type(msg.title) == "string" then msg.title else "Big Heist"
	local site = siteName(if type(msg.siteId) == "string" then msg.siteId else "")
	local st = readState()
	if st then
		site = st.site
	end
	local phase = msg.phase
	if phase == "Warning" then
		ToastController.show(("Big Heist in %s: %s at %s!"):format(
			fmtTime((tonumber(msg.startsAt) or 0) - workspace:GetServerTimeNow()), title, site), C.Gold)
	elseif phase == "Live" then
		ToastController.show(if isRanger()
			then ("%s is LIVE! Guard %s."):format(title, site)
			else ("%s is LIVE at %s! Check the map."):format(title, site), C.Gold)
	elseif phase == "Cracked" then
		ToastController.show(if msg.byUserId == player.UserId
			then "You cracked it! Grab the snack bags and run to a Sell Station!"
			else ("%s cracked the Snack-o-Matic!"):format(nameOf(msg.byUserId)), C.Gold)
	elseif phase == "Grabbed" then
		ToastController.show(if msg.byUserId == player.UserId
			then "You've got the cargo! Carry it to a Sell Station!"
			else ("%s grabbed the cargo crate!"):format(nameOf(msg.byUserId)), C.Gold)
	elseif phase == "Cashed" then
		ToastController.show(("%s cashed in heist loot for %d Crumbs!"):format(nameOf(msg.byUserId),
			math.floor(tonumber(msg.crumbs) or 0)), C.Crumb)
	elseif phase == "Ended" then
		ToastController.show(("%s is over!"):format(title), C.Gold)
	end
	if phase == "Ended" then
		setView(nil)
		return
	end
	if typeof(msg.position) == "Vector3" then
		local cur = view
		setView({
			phase = if phase == "Warning" then "Warning" else "Live",
			kind = if type(msg.kind) == "string" then msg.kind else (if cur then cur.kind else ""),
			title = title, site = site, pos = msg.position,
			startsAt = tonumber(msg.startsAt) or 0, endsAt = tonumber(msg.endsAt) or 0,
		})
	end
end

------------------------------------------------------------------ init
function HeistBannerController.init()
	gui = UiTheme.screenGui("HeistBanner", 6)
	banner = UiTheme.image("header_plank", {
		Name = "Banner",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0.215), -- below the Heat pill (0.115 covered it in play-test)
		Size = UDim2.fromScale(0.62, 0.115),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		Visible = false,
		Parent = gui,
	}, "ImageButton")
	create("UISizeConstraint", { MaxSize = Vector2.new(440, 82), MinSize = Vector2.new(250, 46), Parent = banner })
	punch = create("UIScale", { Name = "Punch", Scale = 1, Parent = banner })
	UiTheme.glyphImage("star", {
		Name = "Star",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.07, 0.45),
		Size = UDim2.fromScale(0.6, 0.6),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
		ZIndex = banner.ZIndex + 1,
		Parent = banner,
	})
	titleLabel = UiTheme.text({
		Name = "Title",
		Position = UDim2.fromScale(0.13, 0.08),
		Size = UDim2.fromScale(0.8, 0.46),
		Text = "",
		ZIndex = banner.ZIndex + 1,
		Parent = banner,
	}, { size = 17, font = UiTheme.HeaderFont, color = C.Cream, stroke = 1 })
	detailLabel = UiTheme.text({
		Name = "Detail",
		Position = UDim2.fromScale(0.13, 0.5),
		Size = UDim2.fromScale(0.84, 0.4),
		TextWrapped = true,
		Text = "",
		ZIndex = banner.ZIndex + 1,
		Parent = banner,
	}, { size = 11, font = UiTheme.BodyFont, color = C.GoldHi, stroke = 1 })
	banner.Activated:Connect(function()
		UiTheme.click()
		local hook = HeistBannerController.onOpenMap
		if hook then
			hook()
		end
	end)

	-- World marker over the drop site (client-local).
	markerAttach = create("Attachment", { Name = "HeistMarker", Parent = workspace.Terrain })
	markerGui = create("BillboardGui", {
		Name = "HeistMarkerGui",
		Adornee = markerAttach,
		Size = UDim2.fromOffset(64, 78),
		AlwaysOnTop = true,
		LightInfluence = 0,
		MaxDistance = 2500,
		Enabled = false,
		ResetOnSpawn = false,
		Parent = player:WaitForChild("PlayerGui"),
	})
	UiTheme.glyphImage("star", {
		Name = "Star",
		Size = UDim2.fromScale(1, 0.75),
		SizeConstraint = Enum.SizeConstraint.RelativeXX,
		Parent = markerGui,
	})
	distLabel = create("TextLabel", {
		Name = "Distance",
		BackgroundTransparency = 1,
		Position = UDim2.fromScale(0, 0.76),
		Size = UDim2.fromScale(1, 0.24),
		FontFace = UiTheme.HeaderFont,
		TextSize = 14,
		TextColor3 = C.Cream,
		Text = "",
		Parent = markerGui,
	})
	UiTheme.stroke(distLabel, 1, C.Outline)

	Net.on("NotifyHeistEvent", onNotify)
	-- Late join / missed events: the ServerState attributes are the source of truth.
	task.spawn(function()
		local state = ReplicatedStorage:WaitForChild("ServerState", 30)
		if not state then
			return
		end
		local function sync()
			local v = readState()
			if v or view then
				setView(v)
			end
		end
		state:GetAttributeChangedSignal("HeistPhase"):Connect(sync)
		sync()
	end)
	player:GetAttributeChangedSignal("Team"):Connect(function()
		if view then
			refresh()
		end
	end)
end

return HeistBannerController
