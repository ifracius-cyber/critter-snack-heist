"""Critter Snack Heist: shared flat-color palette.

One palette is shared by every prop so the whole set uses ONE material and ONE small
texture atlas (SPEC 8.4: "1 texture atlas per set"). Each face gets:
  * a UV that points at the centre of its colour swatch in the atlas PNG, and
  * a matching per-corner vertex colour ("Col"), as a fallback.

Colours are bright, saturated, cartoon. Tier colours follow PLAYBOOK 5:
Common gray, Rare blue, Epic purple, Legendary gold.

This module is pure Python (no bpy import at module level) so build_prop_kit.py can
run a geometry dry run outside Blender. Blender-only helpers import bpy lazily.
"""

ATLAS_NAME = "CSH_PaletteAtlas"
MATERIAL_NAME = "CSH_Palette"
ATLAS_FILENAME = "critter_snack_palette.png"
GRID = 8            # 8 x 8 swatches
SWATCH_PX = 32      # 32 px per swatch -> 256 x 256 PNG (mip-safe at swatch centres)

# name -> sRGB hex. Order matters: index = swatch slot. Max GRID * GRID entries.
COLORS = [
    # --- tier colours (PLAYBOOK 5 rarity colours)
    ("tier_common", "#9AA3AD"),
    ("tier_rare", "#2F8CFF"),
    ("tier_epic", "#A04BFF"),
    ("tier_legendary", "#FFC21A"),
    # --- faces and details
    ("ink", "#2A1A1F"),            # eyes / smiles (soft dark brown-black)
    ("white", "#FFFFFF"),
    ("cheek_pink", "#FF8FB1"),
    ("sparkle", "#FFF7C2"),
    # --- bakery
    ("bread", "#F2B866"),
    ("bread_dark", "#C9782F"),
    ("dough", "#F7D9A0"),
    ("choc", "#6B3A22"),
    ("choc_dark", "#3E2116"),
    ("frosting_pink", "#FF6FAE"),
    ("frosting_white", "#FFF3F8"),
    ("salt", "#F4F4F4"),
    # --- candy / sprinkles
    ("sprinkle_yellow", "#FFE14D"),
    ("sprinkle_blue", "#4FC3FF"),
    ("sprinkle_green", "#6EE37A"),
    ("gummy_red", "#FF3B4E"),
    ("candy_red", "#E8202E"),
    ("swirl_pink", "#FF4FA3"),
    ("swirl_cyan", "#39D3FF"),
    ("caramel", "#D9822B"),
    # --- savoury
    ("sausage", "#D8572A"),
    ("mustard", "#FFD23F"),
    ("batter", "#F0B04A"),
    ("taco_shell", "#F7C24A"),
    ("lettuce", "#66D04B"),
    ("tomato", "#FF5A3C"),
    ("cheese", "#FFD84A"),
    ("cheese_rind", "#F29F05"),
    ("meat", "#8A4B2A"),
    # --- cake / ice cream
    ("sponge", "#FFE3A3"),
    ("cream", "#FFFDF4"),
    ("strawberry", "#FF4D6D"),
    ("ice_vanilla", "#FFF2C9"),
    ("ice_strawberry", "#FF9EC4"),
    ("ice_mint", "#9EF0C8"),
    ("cherry", "#E0102E"),
    ("glass", "#CFEFFF"),
    ("wrapper_blue", "#5AA9FF"),
    ("stick", "#F3E6CF"),
    # --- golden (Legendary) set
    ("gold", "#FFC21A"),
    ("gold_light", "#FFE57A"),
    ("gold_dark", "#D99400"),
    ("gold_lime", "#D7E84A"),
    ("gold_orange", "#FFA62B"),
    # --- den / props
    ("wood", "#C98A4B"),
    ("wood_dark", "#8C5A2B"),
    ("steel", "#8FA3B8"),
    ("jar_lid", "#FF6B6B"),
    ("crumb", "#E3A857"),
    ("dirt", "#8B5A35"),
    ("burrow_dark", "#2E1D14"),
    ("grass", "#5CCB4A"),
    ("stone", "#B4ADA3"),
    ("stone_dark", "#8E877E"),
    ("banana", "#FFE135"),
    ("banana_inner", "#FFF3B0"),
    ("banana_tip", "#6B4A1E"),
    ("mushroom_red", "#FF5148"),
]

assert len(COLORS) <= GRID * GRID, "palette overflow: raise GRID"
assert len({n for n, _ in COLORS}) == len(COLORS), "duplicate palette names"

INDEX = {name: i for i, (name, _) in enumerate(COLORS)}

TIER_COLOR = {
    "Common": "tier_common",
    "Rare": "tier_rare",
    "Epic": "tier_epic",
    "Legendary": "tier_legendary",
}


def hex_to_srgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def color_index(name):
    try:
        return INDEX[name]
    except KeyError:
        raise KeyError("unknown palette colour '%s'" % name)


def srgb(name):
    return hex_to_srgb(COLORS[color_index(name)][1])


def linear(name):
    return tuple(srgb_to_linear(c) for c in srgb(name))


def swatch_uv(index):
    """UV (0..1) at the centre of a swatch. Row 0 is the TOP row of the PNG."""
    col = index % GRID
    row = index // GRID
    u = (col + 0.5) / GRID
    v = 1.0 - (row + 0.5) / GRID      # Blender UV origin is bottom-left
    return (u, v)


def atlas_pixels():
    """Flat RGBA float list (bottom row first, as bpy Image.pixels expects), sRGB values."""
    size = GRID * SWATCH_PX
    px = [0.0] * (size * size * 4)
    for y in range(size):
        row_from_top = (size - 1 - y) // SWATCH_PX
        for x in range(size):
            idx = row_from_top * GRID + x // SWATCH_PX
            if idx < len(COLORS):
                r, g, b = hex_to_srgb(COLORS[idx][1])
            else:
                r, g, b = (1.0, 0.0, 1.0)   # unused slot: magenta, easy to spot
            o = (y * size + x) * 4
            px[o:o + 4] = (r, g, b, 1.0)
    return px


# ---------------------------------------------------------------- Blender-only helpers

def ensure_atlas_image(save_dir=None):
    """Create (or reuse) the atlas image. If save_dir is given, write the PNG there and
    point the image at it; then pack it so the .blend is self-contained."""
    import os
    import bpy

    size = GRID * SWATCH_PX
    img = bpy.data.images.get(ATLAS_NAME)
    if img is None:
        img = bpy.data.images.new(ATLAS_NAME, width=size, height=size, alpha=False)
    try:
        img.pixels.foreach_set(atlas_pixels())
    except AttributeError:          # very old API fallback
        img.pixels[:] = atlas_pixels()
    img.update()
    if save_dir:
        path = os.path.join(save_dir, ATLAS_FILENAME)
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        img.filepath = path
    try:
        img.pack()
    except RuntimeError as exc:     # packing is a convenience; PNG on disk is what matters
        print("[palette] warning: could not pack atlas image: %s" % exc)
    return img


def ensure_material(image):
    """Single flat material: atlas texture -> Principled Base Color. Roughness high,
    no metal, so it reads as a matte toy in Blender and imports cleanly into Studio."""
    import bpy

    mat = bpy.data.materials.get(MATERIAL_NAME)
    if mat is None:
        mat = bpy.data.materials.new(MATERIAL_NAME)
    try:
        mat.use_nodes = True        # deprecated (always on) in newer Blender; harmless
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    nodes = nt.nodes
    for n in list(nodes):
        nodes.remove(n)
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    tex = nodes.new("ShaderNodeTexImage")
    tex.location = (-250, 0)
    tex.image = image
    tex.interpolation = "Closest"   # crisp swatches in the Blender viewport
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    for key, val in (("Roughness", 0.8), ("Metallic", 0.0)):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val
    mat.diffuse_color = (1.0, 1.0, 1.0, 1.0)
    return mat


# =====================================================================================
# REALISTIC PBR RECIPES (owner decision 2026-12-06: realistic world, cartoon critters)
# =====================================================================================
# The same zone names used by the geometry builders map to procedural Blender materials
# that are BAKED to per-asset Color/Normal/Roughness/Metalness PNGs. Swap or tune a
# recipe here to restyle every asset that uses that zone.
#
# name: (base hex, variation hex, roughness, metallic, pattern, pattern scale, bump)
#   pattern: "noise" (crumb/crust/organic), "voronoi" (cells: sponge, salt, stone),
#            "wave" (wood grain / paper pleats), "smooth" (candy, glass, polished metal)
#   scale is in texture repeats per stud (1 Blender unit).
PBR = {
    # bakery
    "bread":          ("#C98A42", "#8A4E1E", 0.62, 0.0, "noise", 18, 0.35),
    "bread_dark":     ("#8E5021", "#5A2E10", 0.55, 0.0, "noise", 20, 0.40),
    "dough":          ("#E8C89A", "#C9A06A", 0.75, 0.0, "noise", 25, 0.20),
    "batter":         ("#C98536", "#9A5E22", 0.60, 0.0, "noise", 22, 0.30),
    "choc":           ("#4A2616", "#2E160C", 0.35, 0.0, "noise", 30, 0.10),
    "choc_dark":      ("#2E160C", "#1A0C06", 0.40, 0.0, "noise", 30, 0.15),
    "frosting_pink":  ("#F08CB0", "#D9739A", 0.25, 0.0, "noise", 12, 0.08),
    "frosting_white": ("#F5F0EA", "#E2D9CE", 0.30, 0.0, "noise", 12, 0.08),
    "salt":           ("#F2F2F2", "#CFCFCF", 0.50, 0.0, "voronoi", 60, 0.50),
    "sponge":         ("#EBCB8B", "#C9A35E", 0.85, 0.0, "voronoi", 40, 0.35),
    "cream":          ("#FAF6EC", "#E9E1D0", 0.35, 0.0, "noise", 10, 0.10),
    # candy
    "sprinkle_yellow": ("#F2C230", "#D9A61C", 0.35, 0.0, "smooth", 8, 0.02),
    "sprinkle_blue":   ("#3C8DDC", "#2A6EB8", 0.35, 0.0, "smooth", 8, 0.02),
    "sprinkle_green":  ("#4CB860", "#36964A", 0.35, 0.0, "smooth", 8, 0.02),
    "gummy_red":       ("#C8102E", "#8E0A1F", 0.18, 0.0, "smooth", 6, 0.02),
    "candy_red":       ("#B0101C", "#760811", 0.08, 0.0, "smooth", 6, 0.01),
    "swirl_pink":      ("#E8408A", "#C82E70", 0.12, 0.0, "smooth", 6, 0.01),
    "swirl_cyan":      ("#2FB6D6", "#1E92B0", 0.12, 0.0, "smooth", 6, 0.01),
    "caramel":         ("#B86A1E", "#8A4A10", 0.20, 0.0, "smooth", 6, 0.02),
    "cherry":          ("#9E0B1E", "#6A0614", 0.10, 0.0, "smooth", 6, 0.01),
    "white":           ("#F4F2EE", "#E2DED6", 0.40, 0.0, "noise", 10, 0.05),
    "stick":           ("#EDE3CF", "#D6C9AE", 0.60, 0.0, "wave", 14, 0.08),
    "wrapper_blue":    ("#4A7FC0", "#355F96", 0.50, 0.0, "wave", 40, 0.30),
    # savoury
    "sausage":     ("#9C3C1C", "#6E2410", 0.40, 0.0, "noise", 20, 0.15),
    "mustard":     ("#D9A21B", "#B88210", 0.40, 0.0, "smooth", 8, 0.05),
    "taco_shell":  ("#E0A838", "#B8781E", 0.55, 0.0, "noise", 25, 0.35),
    "lettuce":     ("#5FA83A", "#3E7E22", 0.45, 0.0, "noise", 15, 0.30),
    "tomato":      ("#D23A1E", "#A82812", 0.30, 0.0, "noise", 12, 0.08),
    "cheese":      ("#F2C43A", "#D9A522", 0.45, 0.0, "noise", 14, 0.10),
    "cheese_rind": ("#D98E1A", "#A8680E", 0.55, 0.0, "noise", 40, 0.20),
    "meat":        ("#5C3018", "#3A1C0C", 0.60, 0.0, "voronoi", 25, 0.50),
    # cake / ice cream
    "strawberry":     ("#C81D35", "#8E1024", 0.30, 0.0, "voronoi", 40, 0.15),
    "ice_vanilla":    ("#F3E3B5", "#DCC690", 0.50, 0.0, "noise", 10, 0.15),
    "ice_strawberry": ("#EFA0B4", "#D47E95", 0.50, 0.0, "noise", 10, 0.15),
    "ice_mint":       ("#A9E2C3", "#86C6A4", 0.50, 0.0, "noise", 10, 0.15),
    "glass":          ("#DDEEF5", "#C4DCE6", 0.05, 0.0, "smooth", 4, 0.00),
    # Legendary: realistic polished gold (metallic 1)
    "gold":           ("#FFC94D", "#E8A82E", 0.15, 1.0, "noise", 8, 0.03),
    "gold_light":     ("#FFD873", "#F0BD4A", 0.12, 1.0, "noise", 8, 0.03),
    "gold_dark":      ("#D9982A", "#B07418", 0.22, 1.0, "noise", 8, 0.04),
    "gold_lime":      ("#E3D25A", "#C8B640", 0.18, 1.0, "noise", 8, 0.03),
    "gold_orange":    ("#F0A63A", "#D08420", 0.15, 1.0, "noise", 8, 0.03),
    "sparkle":        ("#FFE08A", "#F2C860", 0.10, 1.0, "noise", 8, 0.02),
    "tier_legendary": ("#FFC94D", "#E8A82E", 0.15, 1.0, "noise", 8, 0.03),
    # painted / enamel accents
    "tier_common": ("#8C9399", "#737A80", 0.45, 0.0, "noise", 10, 0.05),
    "tier_rare":   ("#2F6FD0", "#2456A8", 0.30, 0.0, "noise", 10, 0.05),
    "tier_epic":   ("#7A3CC8", "#5E2CA0", 0.30, 0.0, "noise", 10, 0.05),
    "ink":         ("#1A1414", "#0E0A0A", 0.30, 0.0, "smooth", 6, 0.00),
    "cheek_pink":  ("#D9849B", "#B86A80", 0.55, 0.0, "noise", 20, 0.10),
    # den / world
    "wood":         ("#9C6A3A", "#7A4E2A", 0.55, 0.0, "wave", 4, 0.15),
    "wood_dark":    ("#5E3A1E", "#45291A", 0.50, 0.0, "wave", 4, 0.15),
    "steel":        ("#9AA4AE", "#7C858E", 0.35, 1.0, "noise", 30, 0.05),
    "jar_lid":      ("#C2362F", "#9A2620", 0.45, 0.0, "noise", 20, 0.05),
    "crumb":        ("#C8904A", "#9A6430", 0.80, 0.0, "voronoi", 30, 0.50),
    "dirt":         ("#6B4A30", "#4A3020", 0.90, 0.0, "noise", 6, 0.60),
    "burrow_dark":  ("#1C130D", "#0E0906", 0.95, 0.0, "noise", 4, 0.30),
    "grass":        ("#4E8A2E", "#355F1E", 0.80, 0.0, "noise", 20, 0.50),
    "stone":        ("#9C968E", "#76706A", 0.75, 0.0, "voronoi", 4, 0.60),
    "stone_dark":   ("#7A746C", "#5A554F", 0.80, 0.0, "voronoi", 4, 0.60),
    "banana":       ("#F0D040", "#C8A428", 0.45, 0.0, "noise", 10, 0.10),
    "banana_inner": ("#F2E6B8", "#D8C890", 0.70, 0.0, "noise", 30, 0.25),
    "banana_tip":   ("#4A3218", "#2E1E0E", 0.70, 0.0, "noise", 30, 0.30),
    "mushroom_red": ("#C42A22", "#962018", 0.45, 0.0, "noise", 12, 0.08),
}


def pbr_recipe(name):
    if name in PBR:
        return PBR[name]
    base = COLORS[color_index(name)][1]
    return (base, base, 0.5, 0.0, "noise", 10, 0.1)


# ------------------------------------------------------------------ surface features
# Layered detail per zone, on top of the base pattern. Each feature:
#   (kind, scale, colour hex, height sign, roughness delta, amount)
# kinds: "pores" (small cell holes), "specks" (tiny raised grains: sugar, salt, seeds),
#        "spots" (big cells: cheese holes, wood knots, banana freckles),
#        "streaks" (stretched noise: brushed metal, flaky crust, fibres, scuffs),
#        "smudge" (soft low-frequency blotches: gloss variation, fingerprints on glass)
FEATURES = {
    "bread":          [("pores", 45, "#6B3A15", -1, 0.10, 0.55), ("streaks", 9, "#E0A860", 1, -0.05, 0.35)],
    "bread_dark":     [("streaks", 12, "#B87436", 1, -0.08, 0.5), ("specks", 70, "#F2F2F2", 1, 0.1, 0.25)],
    "dough":          [("pores", 55, "#B8905C", -1, 0.08, 0.5)],
    "batter":         [("pores", 50, "#7A4416", -1, 0.10, 0.5), ("streaks", 10, "#E2A458", 1, -0.05, 0.3)],
    "taco_shell":     [("specks", 35, "#F6D27A", 1, -0.05, 0.45), ("pores", 60, "#8A5618", -1, 0.1, 0.35)],
    "sponge":         [("pores", 32, "#A8823E", -1, 0.05, 0.75)],
    "crumb":          [("pores", 40, "#6E4418", -1, 0.05, 0.6), ("specks", 90, "#F6E2B0", 1, -0.1, 0.3)],
    "frosting_pink":  [("specks", 140, "#FFF4F8", 1, -0.15, 0.4), ("smudge", 4, "#F7A4C3", 0, -0.18, 0.6)],
    "frosting_white": [("specks", 140, "#FFFFFF", 1, -0.15, 0.4), ("smudge", 4, "#FFFFFF", 0, -0.18, 0.6)],
    "cream":          [("smudge", 5, "#FFFFFF", 1, -0.15, 0.5)],
    "choc":           [("smudge", 6, "#6A3A22", 0, -0.25, 0.7), ("specks", 120, "#3A1C0E", -1, 0.1, 0.2)],
    "choc_dark":      [("smudge", 6, "#4A2614", 0, -0.25, 0.7)],
    "gummy_red":      [("specks", 160, "#F7E0E0", 1, 0.35, 0.45), ("smudge", 3, "#E0203E", 0, -0.1, 0.5)],
    "candy_red":      [("smudge", 3, "#D8283A", 0, 0.12, 0.6)],
    "cherry":         [("smudge", 4, "#C0182E", 0, 0.12, 0.5)],
    "swirl_pink":     [("smudge", 3, "#F070A8", 0, 0.1, 0.5)],
    "swirl_cyan":     [("smudge", 3, "#6AD0EA", 0, 0.1, 0.5)],
    "white":          [("smudge", 4, "#FFFFFF", 0, 0.1, 0.4)],
    "sprinkle_yellow": [("smudge", 6, "#FFE070", 0, -0.1, 0.4)],
    "sprinkle_blue":   [("smudge", 6, "#70B0F0", 0, -0.1, 0.4)],
    "sprinkle_green":  [("smudge", 6, "#80E090", 0, -0.1, 0.4)],
    "salt":           [("specks", 140, "#FFFFFF", 1, -0.2, 0.6)],
    "cheese":         [("spots", 5, "#C89418", -1, 0.1, 0.8), ("smudge", 5, "#FFE07A", 0, -0.1, 0.3)],
    "cheese_rind":    [("pores", 50, "#8A5208", -1, 0.1, 0.4), ("streaks", 14, "#F0B040", 1, 0.05, 0.3)],
    "strawberry":     [("specks", 45, "#F2D24A", 1, 0.1, 0.7)],
    "ice_vanilla":    [("pores", 70, "#C8B080", -1, 0.1, 0.35), ("specks", 160, "#FFFFFF", 1, -0.2, 0.3)],
    "ice_strawberry": [("pores", 70, "#C06078", -1, 0.1, 0.35), ("specks", 160, "#FFFFFF", 1, -0.2, 0.3)],
    "ice_mint":       [("pores", 70, "#70A888", -1, 0.1, 0.35), ("specks", 90, "#3A2216", 1, 0.1, 0.35)],
    "lettuce":        [("streaks", 10, "#9AD070", 1, -0.1, 0.5)],
    "tomato":         [("smudge", 5, "#F06040", 0, -0.15, 0.5), ("specks", 60, "#F6D060", 1, 0.0, 0.2)],
    "meat":           [("pores", 35, "#2A1206", -1, 0.1, 0.6), ("specks", 50, "#8A5A38", 1, 0.0, 0.3)],
    "sausage":        [("smudge", 5, "#B85030", 0, -0.2, 0.5)],
    "mustard":        [("smudge", 5, "#F0C030", 0, -0.2, 0.5)],
    "glass":          [("smudge", 3, "#E6EEF0", 0, 0.3, 0.7), ("specks", 40, "#FFFFFF", 0, 0.2, 0.15)],
    "wood":           [("spots", 1.4, "#4A2A12", -1, 0.05, 0.7), ("streaks", 3, "#C08A58", 1, 0.15, 0.4)],
    "wood_dark":      [("spots", 1.4, "#2A160A", -1, 0.05, 0.7), ("streaks", 3, "#7A5030", 1, 0.15, 0.4)],
    "stick":          [("streaks", 14, "#D8C8A8", 1, 0.05, 0.4)],
    "wrapper_blue":   [("streaks", 20, "#6A9AD8", 1, 0.05, 0.3)],
    "steel":          [("streaks", 40, "#C8D0D8", 1, 0.15, 0.6), ("specks", 50, "#5A626A", -1, 0.2, 0.2)],
    "jar_lid":        [("smudge", 5, "#D84A40", 0, 0.15, 0.5)],
    "stone":          [("pores", 12, "#5A554F", -1, 0.1, 0.5), ("spots", 2, "#7A8A5A", 0, 0.1, 0.3)],
    "stone_dark":     [("pores", 12, "#3E3A36", -1, 0.1, 0.5)],
    "dirt":           [("specks", 20, "#9A7A58", 1, 0.0, 0.5), ("pores", 10, "#3A2414", -1, 0.0, 0.4)],
    "grass":          [("streaks", 18, "#8AC050", 1, -0.05, 0.5)],
    "banana":         [("spots", 9, "#6B4A1E", -1, 0.1, 0.45), ("streaks", 6, "#FFE878", 1, -0.05, 0.3)],
    "banana_inner":   [("streaks", 25, "#FFF8D8", 1, 0.0, 0.5)],
    "banana_tip":     [("pores", 40, "#1E1206", -1, 0.1, 0.4)],
    "mushroom_red":   [("smudge", 4, "#E04A40", 0, -0.1, 0.4)],
    "cheek_pink":     [("streaks", 3, "#E8A0B0", 1, 0.1, 0.3)],
}
_METAL_FEATURES = [("streaks", 60, "#FFF0B0", 1, 0.14, 0.55), ("specks", 30, "#B07010", -1, 0.25, 0.25),
                   ("smudge", 3, "#FFE090", 0, -0.06, 0.5)]
for _g in ("gold", "gold_light", "gold_dark", "gold_lime", "gold_orange", "sparkle", "tier_legendary"):
    FEATURES[_g] = _METAL_FEATURES

# Fake subsurface: warm light bleed in thin parts (baked into Color; Roblox has no SSS).
# name: (bleed colour hex, amount)
SSS = {
    "bread": ("#FFB060", 0.35), "dough": ("#FFC888", 0.4), "batter": ("#FFB060", 0.3),
    "sponge": ("#FFD890", 0.35), "taco_shell": ("#FFC050", 0.35), "crumb": ("#FFB060", 0.25),
    "frosting_pink": ("#FFB0C8", 0.45), "frosting_white": ("#FFF0E0", 0.4), "cream": ("#FFF4E0", 0.45),
    "gummy_red": ("#FF4040", 0.7), "candy_red": ("#FF3030", 0.55), "cherry": ("#FF2040", 0.55),
    "swirl_pink": ("#FF80C0", 0.45), "swirl_cyan": ("#80F0FF", 0.45), "strawberry": ("#FF5050", 0.5),
    "ice_vanilla": ("#FFF0C8", 0.45), "ice_strawberry": ("#FFB8C8", 0.45), "ice_mint": ("#C8FFE0", 0.45),
    "cheese": ("#FFD050", 0.45), "cheese_rind": ("#FFB030", 0.25), "lettuce": ("#B0F060", 0.5),
    "tomato": ("#FF6040", 0.5), "meat": ("#C05030", 0.2), "sausage": ("#FF7040", 0.3),
    "banana": ("#FFF060", 0.35), "banana_inner": ("#FFF8C0", 0.4), "mushroom_red": ("#FF6050", 0.3),
    "choc": ("#8A4A20", 0.15), "mustard": ("#FFD040", 0.35), "white": ("#FFFFFF", 0.3),
}


def _lin(hexstr):
    return tuple(srgb_to_linear(c) for c in hex_to_srgb(hexstr)) + (1.0,)


def _sock(node, ident, outputs=False):
    for s in (node.outputs if outputs else node.inputs):
        if s.identifier == ident:
            return s
    raise KeyError("%s has no socket %s" % (node.bl_idname, ident))


def node_out(node):
    """Main output socket of a node (handles ShaderNodeMix's typed sockets)."""
    for ident in ("Result_Color", "Color", "Value", "Fac", "Result"):
        for s in node.outputs:
            if s.identifier == ident and s.enabled:
                return s
    return node.outputs[0]


class _G:
    """Tiny node-graph builder."""

    def __init__(self, nt):
        self.nt, self.n, self.l = nt, nt.nodes, nt.links
        self.x = -1400

    def new(self, kind, **props):
        node = self.n.new(kind)
        node.location = (self.x, -len(self.n) * 25)
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def put(self, socket, value):
        if hasattr(value, "is_output") or (hasattr(value, "bl_idname") and hasattr(value, "outputs")):
            src = value if hasattr(value, "is_output") else node_out(value)
            self.l.new(src, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=0.0, c=None, clamp=False, name=None):
        m = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        if name:
            m.name = name
        self.put(m.inputs[0], a)
        self.put(m.inputs[1], b)
        if c is not None:
            self.put(m.inputs[2], c)
        return m

    def mix(self, blend, fac, a, b, name=None):
        m = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend, clamp_result=True)
        if name:
            m.name = name
        self.put(_sock(m, "Factor_Float"), fac)
        self.put(_sock(m, "A_Color"), a)
        self.put(_sock(m, "B_Color"), b)
        return m

    def maprange(self, v, f0, f1, t0, t1):
        m = self.new("ShaderNodeMapRange", clamp=True)
        self.put(m.inputs["Value"], v)
        m.inputs["From Min"].default_value = f0
        m.inputs["From Max"].default_value = f1
        m.inputs["To Min"].default_value = t0
        m.inputs["To Max"].default_value = t1
        return m

    def tex(self, kind, vec, scale, detail=None, dist=None):
        if kind == "voronoi":
            t = self.new("ShaderNodeTexVoronoi")
            out = t.outputs["Distance"]
        elif kind == "wave":
            t = self.new("ShaderNodeTexWave", wave_type="BANDS")
            try:
                t.bands_direction = "Y"
            except (AttributeError, TypeError):
                pass
            if "Distortion" in t.inputs:
                t.inputs["Distortion"].default_value = 3.0 if dist is None else dist
            if "Detail" in t.inputs:
                t.inputs["Detail"].default_value = 4.0
            out = t.outputs["Fac"]
        else:
            t = self.new("ShaderNodeTexNoise")
            if "Detail" in t.inputs:
                t.inputs["Detail"].default_value = 6.0 if detail is None else detail
            if dist is not None and "Distortion" in t.inputs:
                t.inputs["Distortion"].default_value = dist
            out = t.outputs["Fac"]
        t.inputs["Scale"].default_value = scale
        self.l.new(vec, t.inputs["Vector"])
        return out


def ensure_pbr_material(name):
    """Layered procedural material for zone `name` (Cycles; baked by pbr_bake.py).

    Base colour = pattern ramp x macro mottling, + surface features, + fake subsurface
    bleed, + edge wear (Bevel-node curvature), x ambient occlusion (AO node, local only).
    Roughness varies with fine noise, macro noise, features and edges. Height from all
    layers drives a strong Bump. Node names the baker relies on: CSH_COLOR, CSH_ROUGH,
    CSH_BSDF, CSH_OUT, CSH_AO, CSH_THICK, CSH_BEVEL."""
    import bpy

    mat_name = "CSHPBR_" + name
    mat = bpy.data.materials.get(mat_name)
    if mat is not None:
        return mat
    base, var, rough, metal, pattern, scale, bump = pbr_recipe(name)
    mat = bpy.data.materials.new(mat_name)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    g = _G(nt)

    out = g.new("ShaderNodeOutputMaterial")
    out.name = "CSH_OUT"
    bsdf = g.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "CSH_BSDF"
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    vec = g.new("ShaderNodeTexCoord").outputs["Object"]

    # --- height layers
    main = g.tex("noise" if pattern == "smooth" else pattern, vec, scale)
    fine = g.tex("noise", vec, scale * 4.0, detail=10.0)
    macro = g.tex("noise", vec, max(scale * 0.2, 0.6), detail=3.0)
    height = g.math("MULTIPLY", main, 0.45 if pattern != "smooth" else 0.1)
    height = g.math("MULTIPLY_ADD", fine, 0.25, height)
    height = g.math("MULTIPLY_ADD", macro, 0.3, height)

    # --- base colour
    ramp = g.new("ShaderNodeValToRGB")
    lo, hi = (0.0, 1.0) if pattern == "smooth" else (0.25, 0.75)
    ramp.color_ramp.elements[0].position = lo
    ramp.color_ramp.elements[0].color = _lin(var)
    ramp.color_ramp.elements[1].position = hi
    ramp.color_ramp.elements[1].color = _lin(base)
    nt.links.new(main, ramp.inputs["Fac"])
    mottle = g.maprange(macro, 0.3, 0.7, 0.84, 1.06)
    color = g.mix("MULTIPLY", 1.0, ramp, mottle)
    grain = g.maprange(fine, 0.3, 0.7, 0.93, 1.04)
    color = g.mix("MULTIPLY", 1.0, color, grain)

    # --- roughness base
    rgh = g.math("MULTIPLY_ADD", fine, 0.25, rough - 0.125)
    rgh = g.math("MULTIPLY_ADD", macro, 0.2, rgh)
    rgh = g.math("SUBTRACT", rgh, 0.1)

    # --- features
    for kind, fscale, fcol, hsign, rdelta, amount in FEATURES.get(name, []):
        if kind in ("pores", "specks", "spots"):
            d = g.tex("voronoi", vec, fscale)
            thr = {"pores": 0.2, "specks": 0.12, "spots": 0.32}[kind]
            mask = g.maprange(d, 0.0, thr, 1.0, 0.0)
        elif kind == "streaks":
            mp = g.new("ShaderNodeMapping")
            nt.links.new(vec, mp.inputs["Vector"])
            mp.inputs["Scale"].default_value = (14.0, 1.0, 1.0)
            n_ = g.tex("noise", mp.outputs["Vector"], fscale, detail=8.0)
            mask = g.maprange(n_, 0.52, 0.72, 0.0, 1.0)
        else:  # smudge
            n_ = g.tex("noise", vec, fscale, detail=2.0)
            mask = g.maprange(n_, 0.48, 0.66, 0.0, 1.0)
        amt = g.math("MULTIPLY", mask, amount)
        color = g.mix("MIX", amt, color, _lin(fcol))
        if hsign:
            height = g.math("MULTIPLY_ADD", mask, 0.6 * hsign * amount, height)
        if rdelta:
            rgh = g.math("MULTIPLY_ADD", mask, rdelta, rgh)

    # --- fake subsurface: thin parts glow warm (inside-AO = thickness)
    if name in SSS:
        bleed_hex, bleed_amt = SSS[name]
        thick = g.new("ShaderNodeAmbientOcclusion", inside=True, only_local=True, samples=8)
        thick.name = "CSH_THICK"
        thick.inputs["Distance"].default_value = 0.15
        thin = g.maprange(thick.outputs["AO"], 0.35, 1.0, 0.0, 1.0)
        lit = g.math("MULTIPLY", thin, bleed_amt)
        color = g.mix("SCREEN", lit, color, _lin(bleed_hex))

    # --- edge wear / highlight (curvature from the Bevel node)
    bev = g.new("ShaderNodeBevel", samples=8)
    bev.name = "CSH_BEVEL"
    bev.inputs["Radius"].default_value = 0.02
    geo = g.new("ShaderNodeNewGeometry")
    dot = g.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    nt.links.new(bev.outputs["Normal"], dot.inputs[0])
    nt.links.new(geo.outputs["Normal"], dot.inputs[1])
    edge = g.maprange(node_out(dot), 0.995, 0.93, 0.0, 1.0)
    wear = 0.5 if metal > 0.5 else 0.3
    color = g.mix("SCREEN", g.math("MULTIPLY", edge, wear), color, (0.42, 0.38, 0.32, 1.0))
    rgh = g.math("MULTIPLY_ADD", edge, -0.08 if metal > 0.5 else 0.08, rgh)

    # --- cavity / contact shadow (AO, this object only)
    ao = g.new("ShaderNodeAmbientOcclusion", only_local=True, samples=16)
    ao.name = "CSH_AO"
    ao.inputs["Distance"].default_value = 0.12
    cav = g.maprange(ao.outputs["AO"], 0.0, 1.0, 0.42, 1.0)
    crevice = g.maprange(height, 0.15, 0.6, 0.78, 1.0)
    color = g.mix("MULTIPLY", 1.0, color, cav)
    color = g.mix("MULTIPLY", 1.0, color, crevice, name="CSH_COLOR")
    nt.links.new(node_out(color), bsdf.inputs["Base Color"])

    # polished metal still needs some blur or it mirrors the sky and reads dark
    rgh = g.math("MAXIMUM", rgh, 0.2 if metal > 0.5 else 0.04, clamp=True, name="CSH_ROUGH")
    nt.links.new(node_out(rgh), bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = metal

    bnode = g.new("ShaderNodeBump")
    bnode.inputs["Strength"].default_value = min(bump * 1.8 + 0.15, 1.0)
    if "Distance" in bnode.inputs:
        bnode.inputs["Distance"].default_value = 0.03
    nt.links.new(node_out(height), bnode.inputs["Height"])
    nt.links.new(bnode.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = _lin(base)
    return mat
