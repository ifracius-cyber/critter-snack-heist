---
name: UI Style Guide — Critter Snack Heist
owner: graphics-designer (Canva 2D sprites) + blender-3d-artist (3D icons) + ui-gameplay-scripter (wiring)
status: v1.2, 2026-12-06. THEME LOCKED: Q16 = B "Bakery Wood". Icon style: Q17 = C (3D renders for items, flat glyphs for small buttons). Sprite kit shipped in assets/ui/sprites + assets/ui/glyphs.
reads-with: docs/PLAYBOOK.md §0, §4, §5; docs/art/PERF_BUDGET.md §9; docs/agents/graphics-designer.md; src/StarterPlayer/StarterPlayerScripts/Client/Controllers/UiTheme.luau
---

# UI Style Guide

**What this is:** the rules for making our UI read as premium, hand-made and fast, not "default Roblox frames" and not "AI mockup". Part 1 covers what makes top Roblox UI look premium. Part 2 is our spec (token slots, components, sizes). Part 3 covers assets and how they're made. Part 4 lists anti-patterns and fairness rules.

**Owner decisions baked in (2026-12-06):**
1. **All 2D UI art is painted sprites.** That covers 9-slice frames, buttons, tabs, ribbons/headers, price pills, tags, rarity frames, bars, toggles, and pass/product card art. The graphics-designer makes them (in **Canva** where the plan allows; the current kit is Blender, see #6) and exports transparent PNGs to `assets/ui/sprites/` with a SliceCenter for each file. **3D item/currency icons are Blender renders** in `assets/ui/icons/`. Code only lays out ImageLabels and animates them.
2. **No UIGradient and no smooth color gradients anywhere** (panels, buttons, tabs, bars, icons, header text). Depth comes from **hand-shaded lighting baked into the sprite**: a flat base color, a **hard-edged highlight band** on top, a **darker bottom lip/bevel**, an inner shadow, a **thick dark outline**, and a **hard cast drop shadow** (offset, no blur). Add a **painted surface texture** on top: subtle grain plus paper, candy, frosting or biscuit texture, specks and scuffs.
3. **UICorner/UIStroke only where a sprite isn't practical.** Examples: hairline dividers, and the outline on *dynamic text* (text can't be pre-painted). Each exception is listed in §2.6.
4. **Theme locked: Q16 = B "Bakery Wood"** (owner, 2026-12-06). Warm wood-plank panels, gold buttons and bars, round/square icon buttons, stars, check/cross: a cozy storybook feel. Color-coded accents sit on top of the wood: **green = buy, red = close, pink = Gumdrops, sky = info**. Palette values are in §2.1. The other mockups (A Candy Shop slate, C Purple ribbon, D Snack Glossy) are dropped.
5. **Icon style: Q17 = C (mix)** (owner, 2026-12-06). Currencies, items, snacks, packs and passes are **3D Blender renders** (`assets/ui/icons/`). Small UI-button symbols are **flat glyphs** (`assets/ui/glyphs/`): cream or gold fill, dark-brown outline, hard drop shadow, no gradients (§3.2b).
6. **Tooling note (2026-12-06):** the first sprite kit was made in **Blender** (`assets/blender/build_ui_sprites.py`), not Canva, because the owner's Canva plan can't export transparent PNGs and the Canva connector can't place shapes at exact pixels. Canva stays the tool for card art, thumbnails and promo art; if the account moves to Canva Pro, sprites can be re-painted there to the same sizes and SliceCenters.

The owner's reference images are vibe only: we copy no layout, color, frame or icon from them.
Source notation: *[doc]* = Roblox Creator Docs, *[DF]* = DevForum, *[team rec]* = our judgment. All links accessed 2026-12-05.

---

## Part 1 — What makes Roblox UI read as premium

### 1.1 Five things top games share
1. **One outline weight everywhere.** Every frame, button, tile, icon and header uses the same thick near-black outline, 3–4 px at the reference size. Mixed weights are the fastest tell of a kit-bashed UI.
2. **Volume from painted light, not gradients.** Use a flat face, a hard highlight band, a darker lip under the bottom edge and a hard cast shadow. That's how cartoon UI kits (and the owner's references) get their chunky "toy" feel. A smooth gradient reads as a web button or generated art.
3. **Surface texture.** A faint grain or material (paper, candy, frosting, wood, stone) stops large panels looking like flat vector fills. Keep it subtle: about 4–8% contrast, never noisy behind text.
4. **Illustrated icons do the selling.** Shop tiles are 60–70% icon. Icons are 3D-ish renders with an outline and rim light, never emoji, font glyphs or live `ViewportFrame` models.
5. **Color = meaning, plus motion with weight.** Green always buys and red always closes. Panels pop in with a small overshoot, buttons squash, and numbers count up.

### 1.2 Painted 9-slice sprites (our default)
- Set `ImageLabel/ImageButton.ScaleType = Slice` and pick the corner/edge regions with `SliceCenter`. Corners don't scale, edges stretch in one direction and the center stretches both ways ([doc: 9-slice](https://create.roblox.com/docs/ui/9-slice)).
- **Paint at 2× and set `SliceScale = 0.5`.** Corners stay crisp on high-DPI phones and tablets. One source serves every size.
- **Texture must survive stretching.** The *center and edge* regions stretch, so put grain in them as low-frequency, direction-neutral noise. Put specks, scuffs and glints **only in the corner regions** (which never stretch) or on separate overlay sprites. A speck painted in an edge region becomes a streak.
- **One atlas per screen** (Shop, HUD, Den, Settings, Common), max 1024×1024, addressed with `ImageRectOffset`/`ImageRectSize` ([doc: Improve performance](https://create.roblox.com/docs/performance-optimization/improve)). `SliceCenter` is measured inside the ImageRect. **Verify on the first atlas in Studio** before packing the rest.
- **Never put UICorner on a Slice ImageLabel.** It causes edge artifacts ([DF: GUI Optimization tips, Oct 2025](https://devforum.roblox.com/t/gui-optimization-tips/3986563)). Paint rounded corners into the sprite.
- **Color variants are painted, not tinted.** `ImageColor3` multiplies, so it muddies a painted highlight band and outline. Each color variant (Buy, Primary, Premium, Info, Close, Disabled) is its own small painted sprite in the atlas. Tinting is allowed only for rarity glows and the radial behind icons, which are painted white.
- **Hard drop shadow is part of the sprite.** Each sprite has its shadow painted at a fixed offset (down-right 4 px at 1×). The layout's hit-box is the *face*, not the shadow: SliceCenter and component padding account for the shadow margin (see §2.2 "shadow margin").

### 1.3 What's still code
- **UI Styling** (released 2026-01-20, [DF](https://devforum.roblox.com/t/full-release-ui-styling-is-officially-released/4275082)) stays our state system. Rules swap `ImageRectOffset` (normal → hover → pressed sprite) and animate `UIScale`. A known limit is that multiple pseudo-instances of one class can't be styled without unique names or tags.
- **UIStroke on text:** text is dynamic, so its outline is a UIStroke (`ApplyStrokeMode = Contextual`, `LineJoinMode = Round`, `$Outline` color). This is the one universal UIStroke exception.
- **Hard text shadow:** a duplicate TextLabel behind the text, offset (0, +3 px), `$Outline`-colored, no blur. No UIShadow on text.
- **UIShadow:** not needed, because shadows are painted. The upgraded UIShadow post (2026-11-05) still requires a Studio beta flag anyway ([DF](https://devforum.roblox.com/t/full-release-upgraded-uishadow-capabilities/4934553)).
- **UIGradient: banned** (owner rule). That includes header text. The current `UiTheme.styleHeader` adds a UIGradient, which **must be removed** in the next UI pass (§4.3).

### 1.4 Fonts (checked against `Enum.Font` on 2026-12-05)
[doc: Enum.Font](https://create.roblox.com/docs/reference/engine/enums/Font) lists **FredokaOne (26), LuckiestGuy (32), Bangers (22), BuilderSans / Medium / Bold / ExtraBold (46–49)**. **Builder Extended is not in Enum.Font.** It is a built-in family at `rbxasset://fonts/families/BuilderExtended.json`, reachable with `Font.new(...)`/`Font.fromName("BuilderExtended", weight)` ([doc: Font](https://create.roblox.com/docs/reference/engine/datatypes/Font)). Staff only confirm Builder Sans as pre-downloaded ([DF: Builder font](https://devforum.roblox.com/t/introducing-builder-font-deprecating-gotham-and-arial/2868222)). Gotham is still in the enum but deprecated, so don't use it.

**Decision [team rec]:**
- **Display: Fredoka One.** Use it for button labels, tab labels and big numbers. It's rounded and kid-readable, and already wired as `UiTheme.HeaderFont`. Luckiest Guy is the stock "simulator" font. Builder Extended is the fallback only.
- **Body: Builder Sans Bold.** Use **ExtraBold** for prices and stats.
- **Static titles** ("SHOP", "YOUR DEN", pass names on card art) are **lettered in Canva** as part of the header/card sprite. They get a painted highlight, outline and shadow, which live text can't match. Live text is used only for anything localised or dynamic.
- Sizes at the 390-pt-tall phone reference: button 20–24, tab 18, body 14–16, **min 12**. The text UIStroke is about 10% of TextSize (3 px at 28; 2 px at ≤18).
- **Prices:** the Robux glyph `utf8.char(0xE002)` + number in Builder Sans ExtraBold. **Verify on device.** Read the price from `MarketplaceService` and never hard-code it (PLAYBOOK §4).

### 1.5 Motion (client-only, all honor reduced motion)
| Interaction | Spec |
|---|---|
| Hover / gamepad focus | UIScale 1 → **1.05**, 0.08 s Quad Out; swap to the `_hover` sprite rect (slightly brighter highlight band) |
| Press | UIScale → **0.95**, 0.06 s Quad Out; swap to the `_pressed` sprite (lip collapsed, face shifted down, shadow shorter) |
| Release | back to 1 (or 1.05 if still hovered), 0.12 s **Back Out** |
| Click sounds | Short soft "pop" ≤0.12 s, pitch randomized ±5%: `ui_click`, `ui_tab`, `ui_open`, `ui_close`, `ui_buy_success`, `ui_error`. Mix about −10 dB under gameplay SFX |
| Panel open ("open bounce") | Overlay 0 → 0.45 black in 0.15 s; panel wrapper UIScale **0.85 → 1.0, 0.22 s Back Out** (about 1.04 peak); the header sprite drops in 0.05 s later with its own small bounce |
| Panel close | UIScale 1 → 0.9 + fade, **0.12 s Quad In** (always faster than open) |
| Tab switch | Old page fades 0.08 s; new page slides 6% in from the tab's side 0.15 s Quad Out; the active tab swaps to its `_on` sprite (raised) |
| Count-up | 0.4–0.6 s Quad Out, +N pop, 1.15 punch (PLAYBOOK §5); ticks ≤10/s |
| Purchase success | Icon flies to the wallet pill 0.35 s, wallet punch 1.15, `ui_buy_success`, a 12–20-sprite sparkle burst |
| Can't afford / error | ±6 px horizontal shake, 3 cycles, 0.25 s + `ui_error`; price text → `$Close` |
| Idle | Only the featured tile may breathe (1.00–1.02, 1.6 s sine). Nothing else idles. |
| Reduced motion | Fades only: no overshoot, shake or fly-to |

Animate **UIScale on a wrapper**, never `Size` inside a layout (layout recompute, PERF_BUDGET §9). Update the `.Btn:Press` rule from 0.92 to **0.95** and add a `.Btn:Hover` rule at **1.05**.

### 1.6 Layout, safe areas, touch
- **Mobile-first landscape.** Reference: an 844×390-pt phone. Also check 1334×750, 1024×768 (tablet), 1920×1080 (PC) and console at 10-ft.
- **Scale + UIAspectRatioConstraint everywhere.** Size from **screen height** (`SizeConstraint = RelativeYY`) so physical size holds from phone to tablet. Add `UISizeConstraint` caps for PC/4K.
- **Safe area:** `ScreenInsets = CoreUISafeInsets` (already in `UiTheme.screenGui`). Keep the bottom-left stick and bottom-right jump zones clear ([doc: cross-platform](https://create.roblox.com/docs/ui/cross-platform-design)).
- **Touch targets ≥ 44 pt** (`UiTheme.minTouch`) measured on the *face*, not including the painted shadow, with ≥8 pt between targets. Primary buttons are 48–56 pt tall on phone.
- **Console:** every button is selectable; `SelectionImageObject` is the `sel_ring` sprite; grids get row-major `NextSelection*`; InputActionLabel hints (PLAYBOOK §5).
- Spacing scale: 8/12/16/24 pt at the reference (≈0.02/0.03/0.04/0.06 of screen height).

---

## Part 2 — Our spec

### 2.1 Palette tokens — **Bakery Wood (Q16 = B, locked)**
Each slot is a UI Styling attribute *and* the swatch the sprites are painted with (`assets/blender/build_ui_sprites.py`, dict `P`). Colors are painted into sprites, so in code the tokens mainly drive live text and the few code-built exceptions. No gradients: every value below is a flat fill; "hi" values are the hard highlight band, "lip" values the bottom bevel.

| Slot | Role | Hex |
|---|---|---|
| `$Outline` | The one outline (4 px at 1x), text stroke, hard shadow (45% alpha) | `#3B2314` dark brown |
| `$WoodLight` / `$WoodLightHi` | Header plank, panel board, selected tab | `#D9A066` / `#ECC08A` |
| `$WoodMid` / `$WoodMidHi` (= `$Surface`) | Panel frame, tile frames, round button, tags | `#B47442` / `#CF9358` |
| `$WoodDark` / `$WoodDarkHi` (= `$Inset`) | Inner wells, unselected tab, HUD currency pill, toggle-off track | `#7E4B29` / `#94603A` |
| `$WoodLip` (= `$SurfaceLip`) | Bottom bevel of all wood | `#5E351C` |
| `$WoodDeep` | Recess shadow, bar track, den hole in glyphs | `#4A2A16` |
| `$SurfaceTexture` | Painted wood grain (posterized, 3 hard steps, ±8.5%) + nails/specks/scuffs in corners only | — |
| `$Gold` / `$GoldHi` / `$GoldLip` (= `$Header`, `$Primary`) | Gold buttons (main non-purchase action), price pill, bar fill, trims, toggle knob, glyph accents | `#FFC83D` / `#FFE58C` / `#C7861A` |
| `$Cream` / `$CreamLip` | Text plate, tile icon plate, glyph fill, close-button X, tag lettering | `#FFF1D6` / `#E6CB9C` |
| `$Buy` (+hi/lip) | Every purchase/confirm button | `#45C15A` (`#8FE38A` / `#2A8A3B`) |
| `$Close` (+hi/lip) | Close/cancel/destructive only | `#E5484D` (`#FF8E86` / `#A52C33`) |
| `$Premium` (+hi/lip) | Gumdrops, passes, premium items | `#EC4899` (`#FF9CCB` / `#AE2C6E`) |
| `$Info` (+hi/lip) | Info, help, secondary, Codes | `#38BDF8` (`#A3E6FF` / `#1C82B5`) |
| `$Disabled` | Disabled (no sprite yet; desaturated text over `$WoodDark`) | `#80808C` |
| `$TextOnSurface` / `$TextOnInset` | Body text on wood / on cream | `$Cream` / `$Outline` |
| `$TextOnGold` | Labels on gold buttons and price pills | `$Outline` |
| `$RarityCommon/Rare/Epic/Legendary` | Tile-frame inlays, glows (PLAYBOOK §5) | `#A8ADB8` / `#3C8CFF` / `#A050FF` / `#FFC42E` |
| `$TeamRobber` / `$TeamCatcher` | Team identity only, never shop buttons | `#FF8C32` / `#3C8CFF` |

`$Primary` moved from orange to **gold** in this theme (gold is the "go" button on wood). Orange remains `$TeamRobber` only. Update `UiTheme.Colors` to these hexes in the next UI pass.

Painting rules for every sprite: the lip is the face color at about 70–75% value; the highlight band is a **hard-edged** lighter shape covering the top 25–35% of the face (about +20% value, no feathering); the inner shadow is a 2–3 px darker line under the outline on the top/left inside edge; outline 4 px at 1× (8 px in the 2× source); the hard shadow is `$Outline` at 35–50% opacity offset (0, +4 px) at 1×. Text contrast ≥4.5:1.

### 2.2 Component specs
Sizes are at the 844×390-pt phone reference. "H" = fraction of **screen height**. AR = `UIAspectRatioConstraint.AspectRatio` (w/h, face only). **Shadow margin:** every sprite carries an extra 4 px (1×) for the painted shadow (bottom only in the shipped Bakery Wood kit). Size ImageLabels by face + margin and offset content by the margin.

| Component | Sprite(s) | Size / AR | Details |
|---|---|---|---|
| **Modal panel** | `panel_frame` (9-slice, surface texture) | 0.86 H tall, AR **1.55**, `UISizeConstraint` max 980×632 px | Painted outer outline, bevel, inner shadow; corner radius 24 px (1×) painted. Content padding 0.04 H. The close button overlaps the top-right corner by 30%. |
| **Header (ribbon / bar / frosting)** | `header_<theme>` (horizontal 3-slice: SliceCenter cuts left/right only) | 0.13 H tall, AR ≈**4.2**, overlaps the panel top edge by 50% | Static titles are lettered into a separate `title_<screen>` sprite placed on the header. Dynamic titles use live Fredoka text with a UIStroke + hard text shadow. |
| **Pill button** | `btn_pill_<color>_{normal,hover,pressed}` | 0.13 H (≈50 pt), AR **3.0** | Label Fredoka 22, white, 3 px text stroke. Optional left icon at 70% of face height. Pressed sprite: lip gone, face 5 px lower, shadow shorter. |
| **Small pill (in tiles)** | same family, `btn_pill_s_*` | 0.115 H (≈45 pt ≥44), AR 2.4 | |
| **Square icon button** | `btn_square_<color>_*` | 0.13 H, AR 1 | Icon 64% of face; red notification dot sprite (0.3 size, top-right). HUD left stack. |
| **Close button** | `btn_close_*` (red circle with painted X) | 0.12 H, AR 1 | Always top-right of a panel. Gamepad B closes. |
| **Tab** | `tab_{off,on}` + category icon | 0.11 H, AR **2.6**; UIListLayout horizontal, padding 0.015 H | `on` is raised 4 px, brighter, with a `$Header`-colored outline. On narrow phones hide the label and keep the icon (≥44 pt). |
| **Item tile** | `tile_frame_<rarity>` + `tile_inset` + `tile_glow` (white, tinted) | AR **0.78**; `UIGridLayout` (Scale CellSize + aspect constraint) **4 columns phone/tablet, 5 on ≥1600 px wide** | Top 62%: icon over the radial glow. Name Builder Sans Bold 15, max 2 lines. Bottom: small price pill. Tag badge top-left. |
| **Featured tile** | `tile_featured` (painted sparkle corners) | Spans 2 rows: AR **0.39** at the same column width, placed in its own container left of the grid | Pack art at 512, "BEST VALUE"/"MOST POPULAR" tag, exact contents ("1,200 Gumdrops + 150 bonus"). |
| **Price pill** | `btn_pill_s_buy_*` (Robux), `btn_pill_s_premium_*` (Gumdrops), `btn_pill_s_buy_*` + crumb icon (Crumbs) | as small pill | `\u{E002} 399` Builder Sans ExtraBold 20. Can't afford: price text `$Close`, opens the "get more" flow. Owned: `btn_pill_s_disabled` + check icon, not clickable. |
| **Tag** | `tag_{best_value,most_popular,new,owned,limited}` (lettered in Canva, not 9-slice) | 0.055 H tall | `LIMITED` only for real season items whose real end date is shown in the Season tab. **Never** "-%", "SALE" or crossed-out prices (§4.2). |
| **Toggle** | `toggle_track_{off,on}` + `toggle_knob` | Track 0.07 H, AR 1.9; knob 0.85 of track height | Knob slides 0.12 s Quad Out; the whole row is the hit target (≥44 pt). |
| **Progress bar** | `bar_track` (9-slice) + `bar_fill_<color>` (9-slice) inside a `ClipsDescendants` Frame | 0.05 H, AR 6–10 | Animate the **clip Frame width**, not the fill's Size, so the painted fill never squashes; the fill sprite stays full size. Optional "lag" fill uses `bar_fill_white` at 50%. Season bar has painted tick marks. |
| **Currency pill (HUD)** | `pill_currency` (9-slice) + currency icon overlapping the left edge by 25% | 0.075 H, AR 3.4 | The "+" (Gumdrops only) is a `btn_round_buy` sprite and opens the Gumdrops tab, never a prompt. |
| **Toast** | `toast_frame` (9-slice) | 0.08 H, AR 5 | Top-right, max 3, ~2.5 s. |
| **Pass/product card art** | `card_<passId>` (Canva, full illustrated card face incl. lettered name + Blender icon composited) | Fit inside tile top | Composited in Canva from the Blender icon render so lighting and outline match. |

### 2.3 Breakpoints
Sprites are 2× with `SliceScale 0.5` at screen height ≤ 800 px. For > 800 px set `SliceScale 0.75` so outlines don't go thin on tablets/PC. Text stroke 2/3/4 px at ≤450 / 451–800 / >800 px height. Set these once from `workspace.CurrentCamera.ViewportSize` via `$SliceScale` and `$TextStroke` tokens.

### 2.4 Shop structure
Tab bar (left → right): **Passes · Gumdrops · Boosts · Bundles · Codes**.
- **Passes:** one card per pass (PLAYBOOK §4 items 2–8); a "Gift" toggle at the top-right shows the [GIFT] copies.
- **Gumdrops:** a 5-pack ladder (49/149/399/899/1,999 R$ tiers). Pack art grows per tier. Featured "BEST VALUE" only if its Gumdrops-per-Robux is truly best; otherwise no badge.
- **Boosts:** Rush Hour, with a preview of the "thanks" banner.
- **Bundles:** Starter Pack (eligible accounts only) and cosmetic bundles, each with its full contents listed.
- **Codes:** text box + `$Info` Redeem button + redeemed list.

### 2.5 What is code-built (complete list of exceptions)
1. **Text outline:** UIStroke (text is dynamic).
2. **Hard text shadow:** a duplicate TextLabel (no blur).
3. **Hairline dividers and list separators** (1–2 px): a Frame, optionally with UICorner.
4. **Modal overlay dim:** a black Frame at 0.45 transparency.
5. **Debug/dev-only panels.**

Everything else is a sprite.

---

## Part 3 — Assets: list, naming, production

### 3.1 Folders & naming
> **Shipped v1 kit (2026-12-06), Bakery Wood:** `assets/ui/sprites/<name>.png` (2x, e.g. `button_green_pressed.png`), `slices.json`, and `README.md` (file, px size, SliceCenter, use, asset id); flat glyphs in `assets/ui/glyphs/{128,64}/glyph_<name>.png`; contact sheets `assets/ui/sprites_contact.png` and `assets/ui/glyphs_contact.png`. Made by `assets/blender/build_ui_sprites.py`. The v1 sprites were uploaded **one by one** (owner-approved) and recorded in `assets/asset_ids.json` under `ui_sprites`, `ui_glyphs`, `ui_icons`. Atlas packing below stays the perf goal for a later pass. Shadow margin in this kit is **bottom only** (8 px at 2x), not bottom/right. The planning names below (`btn_pill_*`, `tile_frame_*`, `bar_*`, `pill_currency`) map to the shipped names `button_*`, `rarity_frame_*`, `progress_bar_*`, `currency_pill_bg`.

- `assets/ui/sprites/` holds 2D sprite exports: `<component>_<variant>_<state>@2x.png` (e.g. `btn_pill_buy_pressed@2x.png`). Canva sources, when used, are linked in `assets/ui/sprites/SOURCES.md`.
- `assets/ui/sprites/slices.json` holds **one entry per file**: `{ "file", "size":[w,h], "sliceCenter":[x0,y0,x1,y1], "shadowMargin":[r,b], "sliceScale":0.5 }`. `UiTheme` reads this, so art and code never drift. Canva has no 9-slice tool, so the designer measures the slice lines on a fixed grid (§3.3) and records them here.
- `assets/ui/atlas/` holds packed per-screen atlases `atlas_<screen>@2x.png` (≤1024×1024 each, i.e. 2048 source is **not** allowed) plus rects in `atlas_<screen>.json`. They're packed by a small Pillow script. Sprites are never uploaded one by one.
- `assets/ui/icons/` holds Blender renders: `icon_<group>_<name>@{512,256}.png`.
- Asset IDs go in `assets/asset_ids.json` under `ui.atlas.*` and `ui.icons.*`.

### 3.2 Sprite list (Canva, transparent PNG, 2×)
| Sprite | Source px (2×) | SliceCenter (2× px) | States / variants |
|---|---|---|---|
| `panel_frame` | 256×256 | 64,64,192,192 | 1 per theme |
| `header_<theme>` | 512×128 | 120,0,392,128 | 1 |
| `title_<screen>` | fit text, ≤512×128 | none (Fit) | shop, den, settings, season, codes, crew |
| `btn_pill_<c>_<s>` | 192×80 | 40,24,152,56 | c ∈ buy, primary, premium, info, close, disabled; s ∈ normal, hover, pressed (18) |
| `btn_pill_s_<c>_<s>` | 160×72 | 36,22,124,50 | buy, premium, disabled × 3 states |
| `btn_square_<c>_<s>` | 112×112 | 36,36,76,76 | primary, info, premium × 3 |
| `btn_close_<s>`, `btn_round_buy_<s>` | 96×96 | none (Fit) | 3 states each |
| `tab_off`, `tab_on` | 176×72 | 36,24,140,48 | 2 |
| `tile_frame_<rarity>` | 192×240 | 48,48,144,192 | common, rare, epic, legendary, neutral |
| `tile_inset` | 128×128 | 32,32,96,96 | 1 |
| `tile_featured` | 192×480 | 56,56,136,424 | 1 |
| `tile_glow` | 256×256 | Fit (white, tinted) | 1 |
| `tag_<name>` | ≤192×64 | Fit | best_value, most_popular, new, owned, limited |
| `toggle_track_off/on`, `toggle_knob` | 128×68 / 60×60 | 34,0,94,68 / Fit | 3 |
| `bar_track`, `bar_fill_<c>` | 128×40 | 20,0,108,40 | fill: buy, primary, premium, info, close, header, white |
| `pill_currency` | 192×64 | 40,0,152,64 | 1 |
| `toast_frame` | 256×72 | 40,24,216,48 | 1 |
| `sel_ring` | 128×128 | 40,40,88,88 | 1 (gamepad focus) |
| `dot_notify` | 32×32 | Fit | 1 |
| `ui_glyph_<name>` | 64×64 | Fit | check, cross, lock, star, plus, arrow_l/r, info, gift, x |
| `card_<passId>` | 384×384 | Fit | one per pass/product |

Atlas plan: `atlas_common` (buttons, close, glyphs, toggle, bars, sel_ring, dot), `atlas_shop` (panel, header, tabs, tiles, tags, titles, cards), `atlas_hud` (pills, toast, square buttons). If a screen overflows 1024², split by state (normal/hover/pressed in one sheet so swaps don't load a new texture).

Still to make (not in the v1 kit): `_hover` states, `button_disabled`, square icon buttons, `title_<screen>` lettering, `tag_new/owned/limited`, `toast_frame`, `sel_ring`, `dot_notify`, `tile_featured`, `tile_glow`, `card_<passId>`.

### 3.2b Flat glyphs (Q17 = C)
- 3D renders stay for **currencies, items, snacks, packs, passes** (§3.4). **Small UI buttons use flat glyphs.**
- Style: `$Cream` or `$Gold` fill, `$Outline` outline (7 px at 128, scales with size), hard drop shadow 5 px straight down at 128 (`$Outline` 45%), small accents (gold door, red mute X, `$WoodDeep` den hole) with a thin inner outline. No gradients, no texture, no soft edges beyond 1 px antialiasing.
- Files: `assets/ui/glyphs/128/` and `assets/ui/glyphs/64/`, transparent PNG, each size drawn natively from the same 128-unit vector design (not downscaled). Set: `glyph_settings, close, menu, info, sound_on, sound_off, back, check, plus, minus, home, shop, den, star, tab_passes, tab_gumdrops, tab_boosts, tab_bundles, tab_codes`.
- Use: `ScaleType = Fit`, centered on `round_button_wood_*` or a button face at ~60–65% of the face. Shop tab buttons use the flat `glyph_tab_*`; the 3D `tab_*` renders are for larger headers/cards.

### 3.3 Canva production rules (graphics-designer)
- Canvas sizes exactly as the table above; a **4 px (2×) grid**; slice lines on grid lines. Transparent-background PNG export (Canva Pro feature, so confirm the account has it).
- Build every variant from **one master component** per shape (duplicate and recolor). Outline, highlight band, lip, shadow offset and corner radius are identical across variants.
- **Painted lighting only:** flat base, hard highlight band, lip, inner shadow, outline, hard shadow. **No gradient fills, no soft glows, no blurred shadows, no Canva "effects" (shadows/neon/duotone).**
- Surface texture: one shared seamless texture per theme, overlaid at 4–8% with multiply/overlay **inside the face only**. Specks and scuffs only in corner regions.
- Export at 2×; never upscale. Check each sprite at 1× on a mid gray and on the panel color before handing off.

### 3.4 Icons (Blender headless, `assets/blender/render_icons.py`, `blender -b -P`)
- Subjects: currency ladders `icon_crumbs_{1..5}` (pinch → bowl → sack → cart → mountain) and `icon_gumdrops_{1..5}` (one → handful → jar → chest → overflowing vault); pass icons (`vip`, `2xcash`, `bigbag`, `base_expand`, `autocollect`, `ride_pack`, `season`); `boost_rushhour`; tab icons (`passes`, `gumdrops`, `boosts`, `bundles`, `codes`); nav icons (`shop`, `den`, `settings`, `crew`, `snackbook`, `heat`, `carry`); rarity gems; inline `crumb@64`, `gumdrop@64`.
- One fixed rig for **every** icon: perspective 40 mm, 3/4 view ~25° above, warm key top-left, cool fill, strong rim back-right; Eevee; **Standard** view transform so palette colors stay true.
- **Toon shading to match the no-gradient rule:** use a Shader-to-RGB + **constant ColorRamp (2–3 hard steps)** for a flat base, hard highlight and hard shadow. No smooth falloff.
- Outline: Grease Pencil Line Art (or inverted-hull Solidify) in `$Outline`, tuned to 3–4 px at the 256 export. Baked hard contact shadow (shadow-catcher plane, sharp light).
- Render 1024² transparent, 12% padding; downscale to 512 (shop/pack/card art) and 256 (HUD/tabs/buttons) with Lanczos.
- Review gate: every icon is checked at 64/128/256 px on `$Surface` and `$Inset`. Reject if its silhouette doesn't read at 64 px.

---

## Part 4 — Anti-patterns and fairness

### 4.1 Looks cheap / "AI-made": never ship
1. **Smooth color gradients anywhere** (UIGradient, Canva gradient fills, soft-airbrushed shading on icons). This is the strongest "cheap/AI" tell. Use hard-banded painted light instead.
2. **Soft blurred drop shadows and outer glows.** Shadows are hard and offset.
3. **Inconsistent outline weights** or elements missing outlines.
4. **The default Roblox look:** gray sharp Frames, SourceSans, `AutoButtonColor` flashing, no outline.
5. **Tinting painted sprites with ImageColor3**, which muddies highlights and outlines. Paint each variant.
6. **Stretched texture:** specks or scuffs in 9-slice edge/center regions become streaks.
7. **Emoji or font glyphs as icons**, and live `ViewportFrame` models in grids (also a perf cost).
8. **Mismatched icons:** different camera, lighting, outline or shading style in one grid.
9. **Over-detailed, mushy AI-style illustrations:** noisy micro-detail, fake text, lighting from random directions, melted edges.
10. **TextScaled everywhere**, so every label ends up a different size. Use fixed TextSize per breakpoint.
11. **Everything animated:** idle bounces, rotating shines on every tile, spinning ray backgrounds.
12. **Floaty or linear tweens** (≥0.4 s open/close, Linear easing).
13. **Broken color meaning:** green Close, red Buy, pink on non-premium.
14. **Pixel-offset layouts** that break on tablet/notch; tap targets under 44 pt.
15. **Copying a reference's signature look** (for example red ribbon + gold lettering + purple stone together). Mockup C must change at least the ribbon or lettering treatment to stay original.
16. **Hype copy** ("EPIC MEGA PACK!!!"). Copy names the real contents.

### 4.2 Fairness (PLAYBOOK §0.4, §4)
- **No paid random items:** no crates, spins, eggs, mystery boxes or luck boosts for Robux or Gumdrops, and no "opening" animation for anything bought.
- **No fake discounts:** no "-%" tags, crossed-out prices or invented "was" values. "Best Value" only when arithmetically true; "Most Popular" only from real purchase data.
- **No countdowns or pressure copy** on shop items or buy buttons. A real season end date may appear in the Season tab.
- **Neutral prompts:** "View Item", "Open Shop"; never a purchase prompt mid-chase. The Gumdrops "+" opens the shop tab.
- **Exact contents and stat parity** on every card (e.g. "Same speed as Tier 2 Crumb ride").
- **Prices from `MarketplaceService`** (Managed/regional pricing), never hard-coded.

### 4.3 Changes needed in `UiTheme.luau` / `HudController.luau` (next UI pass)
- Remove the UIGradient from `styleHeader`; add the hard text shadow (duplicate label) and keep the UIStroke.
- Replace the Frame+UICorner+UIStroke button construction with `ImageButton` + atlas rect + `ScaleType.Slice`, reading `slices.json`. StyleRules swap `ImageRectOffset` for `:Hover`/`:Press` and set UIScale 1.05/0.95. Drop the UIShadow pcall.
- Rename tokens to the slot names in §2.1 (`$Outline`, `$Surface`, `$Inset`, `$Header`, `$Buy`, `$Primary`, `$Premium`, `$Info`, `$Close`), keeping the old names as aliases until callers move.
- Add `$SliceScale` and `$TextStroke` breakpoint tokens, and a click-sound hook in the button helper.
- Move HUD labels off TextScaled (PERF_BUDGET §9).
- Q16 is answered (Bakery Wood) and the v1 sprites have landed with asset ids, so the code-built placeholder look can now be swapped for `ImageLabel` + Slice using `assets/ui/sprites/slices.json` and `assets/asset_ids.json` (`ui_sprites`, `ui_glyphs`, `ui_icons`). Retint `UiTheme.Colors` to the §2.1 hexes.
