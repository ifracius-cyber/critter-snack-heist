# UI sprite kit: theme "Bakery Wood" (Q16 = B)

Warm wood-plank panels, gold buttons and bars, color-coded accent buttons, cozy storybook feel.
Original art. No gradients, no blur, no soft glow (UI_STYLE.md §4.1, PLAYBOOK §5).

**Made by:** Blender 5.3 headless, `assets/blender/build_ui_sprites.py` (every sprite and glyph).
**Not Canva, and why:** checked 2026-12-06. The owner's Canva account is on the Free plan, so PNG export
can't have a transparent background, and the Canva connector can't place shapes at exact pixel positions
(only AI generation / template layouts), so measured 9-slice geometry was impossible there.

```powershell
$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
cd assets\blender
& $blender --background --factory-startup --python build_ui_sprites.py -- --out ..\ui   # ~20 s, deterministic
```

How the script paints: Blender renders a wood-grain plate (Wave + Noise textures) and a fine paint-grain
plate with an orthographic camera on a transparent film, both posterized to 3 hard tone steps. Tag lettering
is a Blender text object (Arial Black) rendered the same way. Each sprite is then built from signed-distance
shapes: hard cast shadow (straight down, `$Outline` at 45%), 4 px (1x) dark-brown outline, darker bottom lip,
flat face, hard-edged highlight band, top-left inner shadow, posterized grain in the face, and specks / scuffs /
nails **only in the corner regions** that 9-slice never stretches. Slice lines are kept off every hard edge
(band edge, lip edge), so stretching never smears an edge into a gradient.

## Conventions
- All files are **2x sources**, straight-alpha RGBA PNG. In Studio: `ScaleType = Slice`, `SliceCenter` from the
  table, **`SliceScale = 0.5`** (0.75 on screens taller than 800 px, UI_STYLE §2.3). Fit sprites: `ScaleType = Fit`.
- `SliceCenter` is `Rect.new(x0, y0, x1, y1)` in source px. Machine copy: `slices.json` (also has `shadowMargin`).
- **Shadow margin:** most sprites carry an 8 px (2x) hard shadow below the face. Size the ImageLabel to face +
  margin; the hit box is the face. `panel_inner` and the progress bar parts have no shadow.
- **Normal/pressed** pairs have identical canvas size and SliceCenter, so the state swap is just an Image change.
  Pressed = face drops 7 px (2x), lip squashed from 10 to 3 px, shadow shorter.
- Buttons have no baked label: live Fredoka text (dark brown on gold, white + dark stroke on green/red/pink/sky).
- Don't tint with `ImageColor3` and don't put UICorner on these (UI_STYLE §1.2).
- Asset ids: `assets/asset_ids.json` → `ui_sprites`, `ui_glyphs`, `ui_icons` (all moderation Approved 2026-12-06).
- Contact sheets: `assets/ui/sprites_contact.png` (every sprite on mid-gray + wood, plus a 9-slice demo panel
  assembled only from these sprites at SliceScale 0.5) and `assets/ui/glyphs_contact.png`.

## Sprites

| File | Size (2x) | SliceCenter | Use | Asset id |
|---|---|---|---|---|
| `panel_wood.png` | 256x256 | Rect(64, 64, 192, 184) | Modal/panel frame: wood frame + recessed light board. Nails in corners. | 76898397910209 |
| `panel_inner.png` | 192x192 | Rect(40, 40, 152, 152) | Darker inset well inside panels: lists, stat boxes, codes box. No drop shadow. | 118977343215195 |
| `header_plank.png` | 512x128 | Rect(120, 0, 392, 128) | Panel title plank (horizontal 3-slice). Live Fredoka title or lettered title_* on top. | 117669416070108 |
| `button_gold_s_normal.png` | 160x72 | Rect(30, 36, 130, 44) | Gold S button (normal). Primary non-purchase action; dark-brown label. | 78215916741343 |
| `button_gold_s_pressed.png` | 160x72 | Rect(30, 36, 130, 44) | Gold S button (pressed). Primary non-purchase action; dark-brown label. | 85284716961277 |
| `button_gold_m_normal.png` | 192x80 | Rect(32, 38, 160, 52) | Gold M button (normal). Primary non-purchase action; dark-brown label. | 74821556574537 |
| `button_gold_m_pressed.png` | 192x80 | Rect(32, 38, 160, 52) | Gold M button (pressed). Primary non-purchase action; dark-brown label. | 138559343298381 |
| `button_gold_l_normal.png` | 256x96 | Rect(36, 44, 220, 68) | Gold L button (normal). Primary non-purchase action; dark-brown label. | 76004517744293 |
| `button_gold_l_pressed.png` | 256x96 | Rect(36, 44, 220, 68) | Gold L button (pressed). Primary non-purchase action; dark-brown label. | 135301701474434 |
| `button_green_normal.png` | 192x80 | Rect(32, 38, 160, 52) | Buy / confirm button, M size (normal). White label + dark stroke. | 130120793229963 |
| `button_green_pressed.png` | 192x80 | Rect(32, 38, 160, 52) | Buy / confirm button, M size (pressed). White label + dark stroke. | 99846622584975 |
| `button_red_normal.png` | 192x80 | Rect(32, 38, 160, 52) | Close / cancel / destructive button, M size (normal). White label + dark stroke. | 72333584735847 |
| `button_red_pressed.png` | 192x80 | Rect(32, 38, 160, 52) | Close / cancel / destructive button, M size (pressed). White label + dark stroke. | 105240153317588 |
| `button_pink_normal.png` | 192x80 | Rect(32, 38, 160, 52) | Gumdrops / premium button, M size (normal). White label + dark stroke. | 93652911052577 |
| `button_pink_pressed.png` | 192x80 | Rect(32, 38, 160, 52) | Gumdrops / premium button, M size (pressed). White label + dark stroke. | 127863062328978 |
| `button_sky_normal.png` | 192x80 | Rect(32, 38, 160, 52) | Info / help / Codes button, M size (normal). White label + dark stroke. | 77631375564663 |
| `button_sky_pressed.png` | 192x80 | Rect(32, 38, 160, 52) | Info / help / Codes button, M size (pressed). White label + dark stroke. | 118273981898996 |
| `tab_wood_selected.png` | 176x72 | Rect(36, 36, 140, 46) | Shop/inventory tab (selected). Selected is raised 8 px with gold top trim. | 134954594489031 |
| `tab_wood_unselected.png` | 176x72 | Rect(36, 36, 140, 46) | Shop/inventory tab (unselected). Selected is raised 8 px with gold top trim. | 77549893051016 |
| `price_pill_gold.png` | 160x64 | Rect(36, 26, 124, 38) | Price pill (Robux glyph + number, Builder Sans ExtraBold, dark-brown text). | 80448695505392 |
| `tag_best_value.png` | 256x80 | Fit (no slice) | 'BEST VALUE' plank tag, Fit (not sliced). Only when true (UI_STYLE 4.2). | 76611665598296 |
| `tag_most_popular.png` | 256x80 | Fit (no slice) | 'MOST POPULAR' plank tag, Fit (not sliced). Only when true (UI_STYLE 4.2). | 117142884811017 |
| `progress_bar_bg.png` | 128x40 | Rect(20, 0, 108, 40) | Bar track (recessed dark wood). Fill goes in a ClipsDescendants frame on top. | 73305109892632 |
| `progress_bar_fill_gold.png` | 128x40 | Rect(20, 0, 108, 40) | Bar fill (gold); same size as the track, sits inside its outline. Animate the clip frame width. | 121986516897898 |
| `progress_bar_fill_green.png` | 128x40 | Rect(20, 0, 108, 40) | Bar fill (green); same size as the track, sits inside its outline. Animate the clip frame width. | 72752247579456 |
| `round_button_wood_normal.png` | 96x96 | Fit (no slice) | Round wood icon button (HUD/side menu); put a 256 icon on it at ~64% size. (normal) | 104937771950311 |
| `close_button_normal.png` | 96x96 | Fit (no slice) | Close button: red with cream X, top-right of every panel. Fit. (normal) | 134837919005653 |
| `round_button_wood_pressed.png` | 96x96 | Fit (no slice) | Round wood icon button (HUD/side menu); put a 256 icon on it at ~64% size. (pressed) | 71075020945425 |
| `close_button_pressed.png` | 96x96 | Fit (no slice) | Close button: red with cream X, top-right of every panel. Fit. (pressed) | 94941089324973 |
| `toggle_on.png` | 128x68 | Fit (no slice) | Settings toggle (on), knob baked in. Fit; whole row is the hit target. | 113241160564198 |
| `toggle_off.png` | 128x68 | Fit (no slice) | Settings toggle (off), knob baked in. Fit; whole row is the hit target. | 80536993027027 |
| `currency_pill_bg.png` | 192x64 | Rect(40, 0, 152, 64) | HUD currency pill; icon overlaps the left end by 25%, cream/white number text. | 127570188982140 |
| `rarity_frame_common.png` | 192x240 | Rect(48, 48, 144, 184) | Item tile frame, common: wood frame with common inlay, cream icon plate in the middle. | 91804160471395 |
| `rarity_frame_rare.png` | 192x240 | Rect(48, 48, 144, 184) | Item tile frame, rare: wood frame with rare inlay, cream icon plate in the middle. | 106680745245966 |
| `rarity_frame_epic.png` | 192x240 | Rect(48, 48, 144, 184) | Item tile frame, epic: wood frame with epic inlay, cream icon plate in the middle. | 107025633651255 |
| `rarity_frame_legendary.png` | 192x240 | Rect(48, 48, 144, 184) | Item tile frame, legendary: wood frame with legendary inlay, cream icon plate in the middle. | 108799630399308 |

## Flat glyphs (Q17 = C)

Small UI-button symbols are **flat glyphs**; currencies, items, snacks, packs and passes stay **3D Blender
renders** (`assets/ui/icons/`). Glyph style: cream (`#FFF1D6`) or gold (`#FFC83D`) fill, dark-brown
(`#3B2314`) outline 7 px at 128, hard drop shadow 5 px straight down, small accents (gold door, red mute X,
dark den hole) with a thin inner outline. No gradients, no texture. Drawn on a 128-unit grid and evaluated
natively at each size (not downscaled), transparent PNG.

- `assets/ui/glyphs/128/<name>.png` (uploaded) and `assets/ui/glyphs/64/<name>.png` (local, for tiny HUD use
  or a later upload if 128 looks soft at 32-40 px on device).
- Use: `ImageLabel` with `ScaleType = Fit`, centered on `round_button_wood_*` or a button at ~60-65% of its face.

| Glyph | Asset id (128) |
|---|---|
| `glyph_settings` | 124410211891450 |
| `glyph_close` | 139158936985570 |
| `glyph_menu` | 132821264997689 |
| `glyph_info` | 119974296380395 |
| `glyph_sound_on` | 124872080564738 |
| `glyph_sound_off` | 108808348941023 |
| `glyph_back` | 105753867388368 |
| `glyph_check` | 77133019654685 |
| `glyph_plus` | 111950011759948 |
| `glyph_minus` | 73936819412964 |
| `glyph_home` | 91044197691536 |
| `glyph_combat` | 106759744671678 (In combat HUD tag; render alone: `-- --out <ui> --glyph glyph_combat`) |
| `glyph_shop` | 131667840045874 |
| `glyph_den` | 119411119708680 |
| `glyph_star` | 85837384499334 |
| `glyph_tab_passes` | 71044324949327 |
| `glyph_tab_gumdrops` | 134525824920731 |
| `glyph_tab_boosts` | 79587110170751 |
| `glyph_tab_bundles` | 95297182020335 |
| `glyph_tab_codes` | 109657110118665 |
