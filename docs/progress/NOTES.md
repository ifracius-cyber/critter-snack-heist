# Build progress log

| # | Screenshot | When (UTC) | Note |
|---|---|---|---|
| 00 | `00_baseline_empty_place.png` | 2026-12-06 01:05 | Start place of the Assets-RobRun experience (placeId 105269257402040) before work: Baseplate + default Lighting only. Owner chose option A: this place becomes the Critter Snack Heist gameplay place; an "Assets" sub-place will hold the kit library. |
| 01 | `01_graybox_overview.png` | 2026-12-06 01:22 | `tools/studio/BuildGameplayGraybox.luau` run live: 1,198 parts, 70 models. Left: The Hollow hub + Burrow Ring with 20 dens. Middle: Hollow Gate. Right: Crumbton town grid with Butterbun Bakery, Sugarplum Corner Candy Co., Food Truck Alley, Lost & Found Pen. Tag check OK (HeistZone 3, SnackSpawn 42, AlarmSlot 18, DenPlot 20, ShelfSlot 400, TrapSlot 160, HideSpot 20, PatrolBeacon 8, PenExit 3, TutorialMarker 9...). The colorful voxel models along the bottom are the owner's `CatchingAnimalsPack` (not part of the graybox). |
| 02 | `02_hollow_and_dens.png` | 2026-12-06 01:22 | The Hollow and Burrow Ring dens. |
| 03 | `03_town_and_zones.png` | 2026-12-06 01:22 | Town streets and the three heist zones. |

Known issues from this run:
- `Workspace.ModelStreamingBehavior` can't be set from a script ("not a valid member" in this Studio build); set it in Workspace properties by hand or via Rojo project.
- Template `Workspace.Baseplate` still present (owner's call whether to delete).
- `CatchingAnimalsPack` (35.6k instances, 7 scripts, no risky API use found) overlaps the town's south house row; planned to move into the Assets sub-place.
