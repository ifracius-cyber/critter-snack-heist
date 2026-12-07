--!strict
-- HUD left-rail layout on touch screens (owner pick B follow-up, 2026-12-07, CONTRACTS §8v). Client only
-- (HudController.relayout). On phones the five-button rail ran down into the resting thumbstick ring
-- (iPhone 17 Pro: ring y 230-304 of 323, Settings at 237-281). On touch screens the buttons named in
-- TouchSecondColumn move to a second column beside the rail's top, so the rail ends above the thumbstick.
-- PC / keyboard keeps the single column. Turn it off with TouchSecondColumnEnabled = false.
local HudLayout = {}

HudLayout.TouchSecondColumnEnabled = true
HudLayout.TouchSecondColumn = { "Den", "Settings" } -- in this order, top to bottom
HudLayout.ColumnGapScale = 0.6 -- gap between the columns, as a fraction of a button's width (captions are 1.3x wide, so >= 0.3 + stroke)

return HudLayout
