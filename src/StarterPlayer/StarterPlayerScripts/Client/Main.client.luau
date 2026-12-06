--!strict
--[[
	Critter Snack Heist: client bootstrap.
	Starts controllers, then loads the PlayerSnapshot (RequestPlayerSnapshot RF) via DataController.

	ScreenGui instance tree created at runtime under PlayerGui (all ResetOnSpawn = false):

	UI is Bakery Wood sprites (UiAssets ids + UiTheme components; no UIGradient, no tinting, no TextScaled).

	Hud (ScreenGui, DisplayOrder 5, ScreenInsets CoreUISafeInsets)          -- HudController
	  TopBar (Frame, top-center) -> CrumbsPill, GumdropsPill (currency_pill_bg + 3D currency icon, count-up + punch)
	  BagBar (progress_bar_bg + gold fill, pass_backpack icon)   Vitals -> HealthBar (green/gold), HeatMeter (gold)
	  Zones (panel_wood, top-left) -> Zone_<zoneId> (RichText label)
	  LeftStack (Frame, left middle) -> Shop, Den, Settings (round_button_wood + flat glyph + caption)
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
	Settings (ScreenGui, DisplayOrder 31, Enabled false)                        -- SettingsController
	  ThemeLink
	  Dim (TextButton)
	  Window (Frame) -> Panel, Header "SETTINGS", Close, ReducedMotionRow -> Well, Label, Toggle (toggle_on/off)

	  (Hud also has Vitals -> HealthBar (Health/MaxHealth) + HeatMeter (Heat 1-5), under BagBar)
	KoOverlay (ScreenGui, DisplayOrder 25, Enabled false)                       -- FeedbackController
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
	  PlayerScripts.InputContexts (Folder) -> Critter / Ranger / Menu (InputContext) -- InputController
	  Snack models: GrabPrompt (ProximityPrompt), only if the server didn't provide one
	  Player attribute LocalReducedMotion (client-local)
	  Foliage MeshParts tagged WindSway: client-local sway CFrames; AmbientFoliageFx emitters toggled -- WindController
	  Local critter: Tail.LocalTransparencyModifier (tail fade) + Humanoid.CameraOffset    -- CritterController
	  WaterSurface Textures (Ripple/Sparkle) offsets + fade; ShoreFoam MeshParts pulse/lap CFrames -- WaterController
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
local NpcAwarenessController = require(Controllers.NpcAwarenessController)
local HoldUpController = require(Controllers.HoldUpController)
local DenCompassController = require(Controllers.DenCompassController)
local CritterController = require(Controllers.CritterController)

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
start("BotController", BotController.init) -- AI bot overhead tags ("BOT" label) + "!" bubbles
start("WindController", WindController.init) -- foliage sway (tag WindSway) + park leaf drift; off with reduced motion
start("WaterController", WaterController.init) -- ocean ripple/sparkle drift (tag WaterSurface) + shore foam pulse (tag ShoreFoam)
start("NpcAwarenessController", NpcAwarenessController.init) -- "?" -> "!" sight meters, call meter, "Paws up!" (CONTRACTS §8g)
start("HoldUpController", HoldUpController.init) -- context action "Hold Up" on townsfolk
start("DenCompassController", DenCompassController.init) -- The Hollow: own den + discovered dens edge pips
start("CritterController", CritterController.init) -- Blender critter: animations + tail fade vs camera

-- Left stack buttons. Shop/Settings open only from these taps (never auto-opened).
HudController.bindButton("Shop", function()
	SettingsController.close()
	ShopController.open()
end)
HudController.bindButton("Settings", function()
	ShopController.close()
	SettingsController.open()
end)
HudController.bindButton("Gumdrops", function()
	SettingsController.close()
	ShopController.open("Gumdrops")
end)
HudController.bindButton("Den", function()
	-- TODO(DenController): den panel (shelves, traps, upgrades).
	ToastController.showCode("coming_soon")
end)

-- Load the snapshot last so every listener is subscribed first.
DataController.load()
