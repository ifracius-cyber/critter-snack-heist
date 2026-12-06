--!strict
--[[
	Critter Snack Heist: client bootstrap.
	Starts controllers, then loads the PlayerSnapshot (RequestPlayerSnapshot RF) via DataController.

	ScreenGui instance tree created at runtime under PlayerGui (all ResetOnSpawn = false):

	Hud (ScreenGui, DisplayOrder 5, ScreenInsets CoreUISafeInsets)          -- HudController
	  ThemeLink (StyleLink -> CritterTheme StyleSheet)
	  TopBar (Frame, top-center) -> CrumbsPill, GumdropsPill
	    <Pill> (Frame) -> Punch (UIScale), Icon (Frame), Amount (TextLabel), Pop (TextLabel "+N")
	  CarryMeter (Frame, under TopBar) -> Fill (Frame), Label (TextLabel)
	  Zones (Frame, top-left) -> Zone_<zoneId> (Frame) -> Dot, Label
	  LeftStack (Frame, left middle) -> Shop, Den, Settings (TextButton)
	Toasts (ScreenGui, DisplayOrder 20)                                         -- ToastController
	  ThemeLink
	  Stack (Frame, top-right) -> Toast_<n> (Frame) -> Accent, Text   (max 3, ~2.5 s)
	TouchControls (ScreenGui, DisplayOrder 4, insets copied from TouchGui)      -- TouchButtons
	  ThemeLink
	  Critter (Frame) -> Grab, Dash(Scurry), Hide, Drop, Ping, Emote (TextButton -> Cooldown Frame)
	  Ranger (Frame)  -> Net, Bubble, Sprint, Whistle, Ping
	Shop (ScreenGui, DisplayOrder 30, Enabled false)                            -- ShopController
	  ThemeLink
	  Dim (TextButton)
	  Window (Frame) -> Title, Close, Tabs (Tab_Gumdrops/Tab_Passes/Tab_Products), Hint, Status,
	                    Grid (ScrollingFrame -> UIGridLayout, Tile_<key> -> Ribbon?, Name, Detail, Price, Buy)
	Settings (ScreenGui, DisplayOrder 31, Enabled false)                        -- SettingsController
	  ThemeLink
	  Dim (TextButton)
	  Window (Frame) -> Title, Close, ReducedMotionRow -> Label, Toggle

	  (Hud also has Vitals -> HealthBar (Health/MaxHealth) + HeatMeter (Heat 1-5), under CarryMeter)
	KoOverlay (ScreenGui, DisplayOrder 25, Enabled false)                       -- FeedbackController
	  Dim (Frame), Card (Frame) -> Stars, Title "Knocked out!", Detail, Countdown
	TravelFade (ScreenGui, DisplayOrder 40, Enabled false)                      -- FeedbackController
	  Fade (Frame) -> Label
	Board (ScreenGui, DisplayOrder 6) -> Panel -> Header (TextButton), Rows -> Row_<n> (Dot, Name, Bot, Crumbs) -- BotController
	Bot models (workspace.RuntimeNpcs.<Name>) -> BotTag (BillboardGui) -> Frame (Name, Bot), Alert "!"   -- BotController
	PlayerGui.DamageNumbers (Folder) -> Dmg_<n> (BillboardGui) -> Amount       -- FeedbackController

	Non-GUI client instances:
	  Character parts: Vfx_<Slot> Attachments + pooled ParticleEmitters/Trails, VfxHighlight -- VfxController
	  workspace.Terrain.VfxWorld_<n> (Attachment pool, max 24)                  -- VfxController
	  PlayerScripts.CritterTheme (StyleSheet)                                   -- UiTheme
	  PlayerScripts.InputContexts (Folder) -> Critter / Ranger / Menu (InputContext) -- InputController
	  Snack models: GrabPrompt (ProximityPrompt), only if the server didn't provide one
	  Player attribute LocalReducedMotion (client-local)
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
start("BotController", BotController.init) -- AI bot overhead tags, "!" bubbles, Players/Bots board

-- Left stack buttons. Shop/Settings open only from these taps (never auto-opened).
HudController.bindButton("Shop", function()
	SettingsController.close()
	ShopController.open()
end)
HudController.bindButton("Settings", function()
	ShopController.close()
	SettingsController.open()
end)
HudController.bindButton("Den", function()
	-- TODO(DenController): den panel (shelves, traps, upgrades).
	ToastController.showCode("coming_soon")
end)

-- Load the snapshot last so every listener is subscribed first.
DataController.load()
