--!strict
--[[
	Critter Snack Heist: client bootstrap.
	Starts controllers, then loads the PlayerSnapshot (RequestPlayerSnapshot RF) via DataController.

	ScreenGui instance tree created at runtime under PlayerGui (all ResetOnSpawn = false):

	UI is Bakery Wood sprites (UiAssets ids + UiTheme components; no UIGradient, no tinting, no TextScaled).

	Hud (ScreenGui, DisplayOrder 5, ScreenInsets CoreUISafeInsets)          -- HudController (HUD v2)
	  TopBar (Frame, top-center) -> CrumbsPill, GumdropsPill (currency_pill_bg + 3D currency icon, count-up + punch)
	  HeatMeter (gold bar, Bandits)   CombatTag
	  LeftStack (Frame, left) -> Backpack (3D icon + count badge), Map (map glyph), Shop, Den, Settings
	  HealthBar (bottom centre: hp_frame + tinted hp_fill, trail, flash, heart, label)
	ZoneRings (Folder in PlayerGui) -> Billboard_<zoneId> (BillboardGui) -> Ring_<zoneId>   -- ZoneRingController
	Map (ScreenGui, DisplayOrder 32, Enabled false) -> Dim, Window (panel_wood, ISLAND MAP, MapClip -> MapImage, Pins) -- MapController
	Backpack (ScreenGui, DisplayOrder 33, Enabled false) -> Dim, Window (panel_wood, BACKPACK, Body -> BagPanel / TargetPanel / EquipPanel, Footer) -- BackpackController (C8)
	Toasts (ScreenGui, DisplayOrder 20)                                         -- ToastController
	  ThemeLink
	  Stack (Frame, top-right) -> Toast_<n> (Frame) -> Plank (header_plank), Icon, Text   (max 3, ~2.5 s)
	TouchControls (ScreenGui, DisplayOrder 4, insets copied from TouchGui)      -- TouchButtons
	  ThemeLink
	  Critter (Frame) -> Grab, Dash(Scurry), Hide, Drop, Ping, Emote (TextButton -> Face (round_button_wood), Label, Cooldown)
	  Ranger (Frame)  -> Net, Bubble, Sprint, Whistle, Ping
	Shop (ScreenGui, DisplayOrder 30, Enabled false)                            -- ShopController
	  ThemeLink
	  Dim (TextButton)
	  Window (Frame, Bounce UIScale) -> Panel (panel_wood), Header (header_plank "SHOP"), Close (close_button),
	    Body -> Tabs (Tab_Passes/Gumdrops/Boosts/Bundles/Codes), Hint, Well (panel_inner) -> Grid
	      (Tile_<key> = rarity_frame ImageButton -> Tag?, Icon (3D), Name, Detail, PricePill, Buy (green)), Codes, Status
	Spin (ScreenGui, DisplayOrder 34, Enabled false) -> Dim, Window (panel_wood, SPIN MACHINE, ReelWell, Status, Progress,
	  Odds, SpinButton, Result, Workshop -> List -> Row_<gadget>)            -- SpinController (C13)
	ExitPicker (ScreenGui, DisplayOrder 35, Enabled false) -> Window (panel_wood, exit name, Well -> List -> Row_<dest>) -- ExitPointController (C10)
	HeistBanner (ScreenGui, DisplayOrder 6) -> Banner (header_plank ImageButton: Star, Title, Detail countdown)        -- HeistBannerController (C11)
	  + PlayerGui.HeistMarkerGui (BillboardGui on workspace.Terrain.HeistMarker Attachment)
	PlayerGui.WorldSigns (Folder) -> Sign_<n> (BillboardGui over SellStation / ExitPoint markers)          -- WorldSignsController (C9/C10)
	Settings (ScreenGui, DisplayOrder 31, Enabled false)                        -- SettingsController
	  ThemeLink
	  Dim (TextButton)
	  Window (Frame) -> Panel, Header "SETTINGS", Close, ReducedMotionRow -> Well, Label, Toggle (toggle_on/off)

	KoOverlay (ScreenGui, DisplayOrder 25, Enabled false)                       -- FeedbackController
	KoScreen (ScreenGui, DisplayOrder 24, Enabled while KO) -> Border (4 flat frames), Stars (Star1..5) -- FirstPersonController
	  + Lighting.KoDesaturate (ColorCorrectionEffect, client-local)
	Hud.TransformHold (wood bezel + gold Fill disc, left of HealthBar)          -- HudController + TransformController
	  Dim (Frame), Card (Frame) -> Panel (panel_wood), Header "Knocked out!", Stars (glyph_star x3), Detail, Countdown
	TravelFade (ScreenGui, DisplayOrder 40, Enabled false)                      -- FeedbackController
	  Fade (Frame) -> Label
	Bot models (workspace.RuntimeNpcs.<Name>) -> BotTag (BillboardGui) -> Frame (Name, Bot), Alert "!"   -- BotController
	NPC models (RuntimeNpcs + RuntimeTownsfolk) -> Awareness (BillboardGui) -> Shadow, Badge (Fill, Mark), Call, Speech, Name -- NpcAwarenessController
	ContextActionService "CSH_HoldUp" (touch button "Hold Up") while facing townsfolk  -- HoldUpController
	PlayerGui.DamageNumbers (Folder) -> Dmg_<n> (BillboardGui) -> Amount       -- FeedbackController

	Non-GUI client instances:
	  Character parts: Vfx_<Slot> Attachments + pooled ParticleEmitters/Trails, VfxHighlight -- VfxController
	  workspace.Terrain.VfxWorld_<n> (Attachment pool, max 24)                  -- VfxController
	  PlayerScripts.CritterTheme (StyleSheet)                                   -- UiTheme
	  PlayerScripts.InputContexts (Folder) -> Critter / Ranger / Menu / Hud (InputContext) -- InputController
	  workspace.CurrentCamera.ZoneRingAnchors (Folder) -> Anchor_<zoneId> (invisible local Part)  -- ZoneRingController
	  Snack models: GrabPrompt (ProximityPrompt), only if the server didn't provide one
	  Player attribute LocalReducedMotion (client-local)
	  Foliage MeshParts tagged WindSway: client-local sway CFrames; AmbientFoliageFx emitters toggled -- WindController
	  Local critter: Tail.LocalTransparencyModifier (tail fade) + Humanoid.CameraOffset    -- CritterController
	  WaterSurface Textures (Ripple/Sparkle) offsets + fade; ShoreFoam MeshParts pulse/lap CFrames -- WaterController
	  workspace.AmbientBirds (client-local folder of bird models) -- BirdController
	  Lights tagged GlowLight (Enabled/Brightness), parts tagged GlowSurface (Material) -- GlowController
	  Lighting (ClockTime, Brightness, ambients), Atmosphere, Clouds, workspace.GlobalWind + attribute EnvDim,
	  workspace.ClientWeather (Rain / Leaves emitters) -- EnvironmentController
	  workspace.ClientDesert (tumbleweed clones + Sand emitters; the Hollow only) -- DesertController
]]

local Controllers = script.Parent.Controllers

local UiTheme = require(Controllers.UiTheme)
local DataController = require(Controllers.DataController)
local ToastController = require(Controllers.ToastController)
local HudController = require(Controllers.HudController)
local TouchButtons = require(Controllers.TouchButtons)
local InputController = require(Controllers.InputController)
local ShopController = require(Controllers.ShopController)
local SettingsController = require(Controllers.SettingsController)
local FeedbackController = require(Controllers.FeedbackController)
local BotController = require(Controllers.BotController)
local WindController = require(Controllers.WindController)
local WaterController = require(Controllers.WaterController)
local BirdController = require(Controllers.BirdController)
local GlowController = require(Controllers.GlowController)
local EnvironmentController = require(Controllers.EnvironmentController)
local DesertController = require(Controllers.DesertController)
local DetailLodController = require(Controllers.DetailLodController)
local NeonSignController = require(Controllers.NeonSignController)
local NpcAwarenessController = require(Controllers.NpcAwarenessController)
local HoldUpController = require(Controllers.HoldUpController)
local DenCompassController = require(Controllers.DenCompassController)
local CritterController = require(Controllers.CritterController)
local ZoneRingController = require(Controllers.ZoneRingController)
local MapController = require(Controllers.MapController)
local BackpackController = require(Controllers.BackpackController)
local TransformController = require(Controllers.TransformController)
local FirstPersonController = require(Controllers.FirstPersonController)
local ShoulderCameraController = require(Controllers.ShoulderCameraController)
local CursorController = require(Controllers.CursorController)
local SpinController = require(Controllers.SpinController)
local ExitPointController = require(Controllers.ExitPointController)
local HeistBannerController = require(Controllers.HeistBannerController)
local WorldSignsController = require(Controllers.WorldSignsController)

local function start(name: string, fn: () -> ())
	local ok, err = pcall(fn)
	if not ok then
		warn(("[Client] %s failed to start: %s"):format(name, tostring(err)))
	end
end

start("UiTheme", UiTheme.init)
start("ToastController", ToastController.init)
start("HudController", HudController.init)
start("FeedbackController", FeedbackController.init) -- NotifyEffect/Hit/KO/Travel + VfxController
start("TouchButtons", TouchButtons.init)
start("InputController", InputController.init)
start("ShopController", ShopController.init)
start("SettingsController", SettingsController.init)
start("BotController", BotController.init) -- bot overhead tags, parked off (SHOW_BOT_TAG=false): bots blend in as players
start("WindController", WindController.init) -- foliage sway (tag WindSway) + park leaf drift; off with reduced motion
start("WaterController", WaterController.init) -- ocean ripple/sparkle drift (tag WaterSurface) + shore foam pulse (tag ShoreFoam)
start("BirdController", BirdController.init) -- ambient gulls (coast) + pigeons (downtown squares) that scatter; client-only (Config/Birds)
start("GlowController", GlowController.init) -- night glow: tagged lamp lights on from dusk to dawn, nearest 32 only (Config/Glow)
start("EnvironmentController", EnvironmentController.init) -- D15 day/night clock + weather blend (Lighting, GlobalWind, EnvDim) + camera rain/leaves (Config/Weather)
start("DesertController", DesertController.init) -- D16 Hollow only: tumbleweeds roll with the wind + blowing sand (Config/Desert)
start("DetailLodController", DetailLodController.init) -- phones, Crumbton: small props hidden past a per-kind distance (Config/DetailLod)
start("NeonSignController", NeonSignController.init) -- shop neon signs: day/night look + HeistZone State (tag NeonSign)
start("NpcAwarenessController", NpcAwarenessController.init) -- "?" -> "!" sight meters, call meter, "Paws up!" (CONTRACTS §8g)
start("HoldUpController", HoldUpController.init) -- context action "Hold Up" on townsfolk
start("DenCompassController", DenCompassController.init) -- The Hollow: own den + discovered dens edge pips
start("CritterController", CritterController.init) -- Blender critter: animations + tail fade vs camera
start("RideWheelController", require(Controllers.RideWheelController).init) -- owner 2026-12-08: car wheels spin with speed
start("ZoneRingController", ZoneRingController.init) -- heist-site rings above the shops, distance fade
start("MapController", MapController.init) -- island map (M / Map button)
start("BackpackController", BackpackController.init) -- backpack panel (B / Backpack button)
start("TransformController", TransformController.init) -- C7 hold F / "Bandit" button: Civilian <-> Bandit (server-timed)
start("FirstPersonController", FirstPersonController.init) -- KO screen; own paws only if Config/Camera.FirstPerson (parked B6)
start("ShoulderCameraController", ShoulderCameraController.init) -- feedback #3: over-the-shoulder third person (Config/Camera)
start("CursorController", CursorController.init) -- feedback #3: tiny centred ring cursor; OS cursor hidden while the mouse is locked
start("SpinController", SpinController.init) -- C13 den Spin Machine modal + gadget workshop (SpinPrompt)
start("ExitPointController", ExitPointController.init) -- C10 Exit Point destination picker (NotifyExitPoint)
start("HeistBannerController", HeistBannerController.init) -- C11 Big Heist banner + countdown + site marker
start("WorldSignsController", WorldSignsController.init) -- C9/C10 signs over Sell Stations / Exit Points; Bandit-only prompts

local function closeModals(except: string?)
	if except ~= "Shop" then
		ShopController.close()
	end
	if except ~= "Settings" then
		SettingsController.close()
	end
	if except ~= "Map" then
		MapController.close()
	end
	if except ~= "Backpack" then
		BackpackController.close()
	end
	if except ~= "Spin" then
		SpinController.close()
	end
	if except ~= "Exit" then
		ExitPointController.close()
	end
end
SpinController.beforeOpen = function()
	closeModals("Spin")
end
HeistBannerController.onOpenMap = function()   -- C11: tap the heist banner = map with the heist pin
	closeModals("Map")
	MapController.open()
end

-- Left stack buttons. Shop/Settings open only from these taps (never auto-opened).
HudController.bindButton("Shop", function()
	closeModals("Shop")
	ShopController.open()
end)
HudController.bindButton("Settings", function()
	closeModals("Settings")
	SettingsController.open()
end)
HudController.bindButton("Gumdrops", function()
	closeModals("Shop")
	ShopController.open("Gumdrops")
end)
HudController.bindButton("Map", function()
	closeModals("Map")
	MapController.toggle()
end)
HudController.bindButton("Backpack", function()
	closeModals("Backpack")
	BackpackController.toggle()
end)
InputController.onHudAction("Backpack", function()
	closeModals("Backpack")
	BackpackController.toggle()
end)
-- Keyboard / gamepad shortcuts (Hud input context: B, M) share the button paths.
InputController.onHudAction("Map", function()
	closeModals("Map")
	MapController.toggle()
end)
HudController.bindButton("Den", function()
	-- TODO(DenController): den panel (shelves, traps, upgrades).
	ToastController.showCode("coming_soon")
end)

-- Load the snapshot last so every listener is subscribed first.
DataController.load()
