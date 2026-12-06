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


def ensure_pbr_material(name):
    """Procedural material for zone `name`. Node names used by the baker:
    CSH_COLOR (base colour source), CSH_ROUGH (roughness source), CSH_BSDF, CSH_OUT."""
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
    nodes, links = nt.nodes, nt.links
    for n in list(nodes):
        nodes.remove(n)

    out = nodes.new("ShaderNodeOutputMaterial")
    out.name = "CSH_OUT"
    out.location = (900, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "CSH_BSDF"
    bsdf.location = (600, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    coord = nodes.new("ShaderNodeTexCoord")
    coord.location = (-900, 0)

    def make_tex(kind, sc, y):
        if kind == "voronoi":
            t = nodes.new("ShaderNodeTexVoronoi")
            fac = t.outputs["Distance"]
        elif kind == "wave":
            t = nodes.new("ShaderNodeTexWave")
            t.wave_type = "BANDS"
            try:
                t.bands_direction = "Y"      # grain runs along X boards and up Z panels
            except (AttributeError, TypeError):
                pass
            if "Distortion" in t.inputs:
                t.inputs["Distortion"].default_value = 3.0
            if "Detail" in t.inputs:
                t.inputs["Detail"].default_value = 4.0
            fac = t.outputs["Fac"]
        else:
            t = nodes.new("ShaderNodeTexNoise")
            if "Detail" in t.inputs:
                t.inputs["Detail"].default_value = 6.0
            fac = t.outputs["Fac"]
        t.location = (-600, y)
        t.inputs["Scale"].default_value = sc
        links.new(coord.outputs["Object"], t.inputs["Vector"])
        return fac

    fac = make_tex("noise" if pattern == "smooth" else pattern, scale, 200)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.name = "CSH_COLOR"
    ramp.location = (-300, 200)
    lo, hi = (0.0, 1.0) if pattern == "smooth" else (0.25, 0.75)   # smooth: subtle tone drift only
    ramp.color_ramp.elements[0].position = lo
    ramp.color_ramp.elements[0].color = tuple(srgb_to_linear(c) for c in hex_to_srgb(var)) + (1.0,)
    ramp.color_ramp.elements[1].position = hi
    ramp.color_ramp.elements[1].color = tuple(srgb_to_linear(c) for c in hex_to_srgb(base)) + (1.0,)
    links.new(fac, ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    rmath = nodes.new("ShaderNodeMath")
    rmath.name = "CSH_ROUGH"
    rmath.operation = "MULTIPLY_ADD"
    rmath.use_clamp = True
    rmath.location = (-300, -50)
    links.new(fac, rmath.inputs[0])
    spread = 0.04 if pattern == "smooth" else 0.2
    rmath.inputs[1].default_value = spread
    rmath.inputs[2].default_value = max(rough - spread / 2.0, 0.02)
    links.new(rmath.outputs["Value"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = metal
    if bump > 0.0:
        bfac = make_tex("noise" if pattern == "wave" else pattern, scale * 2.5, -300)
        bnode = nodes.new("ShaderNodeBump")
        bnode.location = (300, -300)
        bnode.inputs["Strength"].default_value = min(bump, 1.0)
        if "Distance" in bnode.inputs:
            bnode.inputs["Distance"].default_value = 0.02
        links.new(bfac, bnode.inputs["Height"])
        links.new(bnode.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = tuple(srgb_to_linear(c) for c in hex_to_srgb(base)) + (1.0,)
    return mat
