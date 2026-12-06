"""Crumbton building kit: modular art-deco building pieces (owner decision 2026-12-06:
buildings are Blender models, realistic world / cartoon critters).

Run inside Blender (generates the shared textures, builds every kit piece + LOD1,
validates, saves the .blend, exports FBX, renders the contact sheet):
    blender --background --factory-startup --python build_building_kit.py -- --out <dir>

Geometry-only dry run (any Python 3.8+, writes nothing):
    python build_building_kit.py --dry-run

Options (after "--"): --only kit_a,kit_b  --no-previews  --no-fail  --reuse-textures

Conventions
    * 1 Blender unit = 1 stud, Z up (FBX export converts to Y up), 4-stud grid.
    * Piece frame: x along the facade (0..w), front plane y = 0 facing -Y (the street),
      +Y goes into the wall/building, z = 0 is the piece base.
    * One mesh object per material family per piece (<piece>_<Family>), because a
      Roblox MeshPart takes one SurfaceAppearance. Families:
        StuccoCoral, StuccoMint  - troweled stucco (tiling, 8-stud repeat)
        PlasterCream             - smooth cast/painted plaster for trims (tiling)
        Brick                    - red brick (tiling; also the sidewalk)
        Tile                     - checker floor tile (tiling)
        Trim                     - 4x4 trim atlas: glass, frames, awning fabric, wood,
                                   iron, gold, marble, terrazzo, sign blank...
        Sign / SignBlade         - blank sign faces (Trim material, own MeshPart so a
                                   SurfaceGui can sit on the bounding-box face)
    * Textures are shared by every piece and building (17 maps, 1024 px, seamless),
      written once to <out>/fbx/crumbton_textures/. Detail lives in the maps; the
      geometry stays lean so a whole building fits ~10k tris.
"""

import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import palette  # noqa: E402

try:
    import bpy      # noqa: F401
    import bmesh    # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# =============================================================== constants
GRID = 4.0
WT = 2.0                 # wall thickness (graybox walls are 2 thick)
TEX_SIZE = 1024
ATLAS_GRID = 4
ATLAS_PAD = 8            # px inset per atlas region (mip bleed guard)
ATLAS_S = 4.0            # studs one atlas region spans at native scale
KIT_MAX_TRIS = 1500
TEX_DIR_NAME = "crumbton_textures"

CORAL, MINT, PLASTER, BRICK, TILE = "StuccoCoral", "StuccoMint", "PlasterCream", "Brick", "Tile"
PINK = "StuccoPink"      # candy-pink stucco (Sugarplum Candy Co.); shares the stucco Normal/Roughness
TILING = {CORAL: 8.0, MINT: 8.0, PINK: 8.0, PLASTER: 8.0, BRICK: 8.0, TILE: 8.0}
# object group -> material family. "Bulbs" = string-light bulbs (Neon in Studio, no SurfaceAppearance).
GROUP_MAT = {"Sign": "Trim", "SignBlade": "Trim", "Bulbs": "Paint"}

REGIONS = ["glass_shop", "glass_window", "frame_bronze", "frame_mint",
           "awning_coral", "awning_mint", "wood_door", "sign_board",
           "iron_black", "tank_wood", "cast_stone", "marble",
           "counter_panel", "rubber_dark", "gold", "terrazzo"]


# Vehicle / painted-metal atlas (food trucks, rides, Trolley, carts): 4x4 cells, the mural spans
# the last two cells (512 x 256 px). Normal map is the shared plaster normal (near-flat).
PAINT_REGIONS = ["paint_coral", "paint_cherry", "paint_butter", "paint_mint",
                 "paint_pink", "paint_sky", "paint_cream", "paint_toast",
                 "chrome", "tire", "lens_clear", "paint_cocoa",
                 "diamond_plate", "menu_board", "mural", "_mural_b"]
ATLASES = {"Trim": REGIONS, "Paint": PAINT_REGIONS}


def T(region, group="Trim"):
    assert region in REGIONS, region
    return "%s/%s" % (group, region)


def P(region, group="Paint"):
    assert region in PAINT_REGIONS and not region.startswith("_"), region
    return "%s/%s" % (group, region)


GLASS_SHOP, GLASS_WIN = T("glass_shop"), T("glass_window")
BRONZE, FRAME_MINT, IRON, GOLD = T("frame_bronze"), T("frame_mint"), T("iron_black"), T("gold")
WOOD, STONE, MARBLE, PANEL = T("wood_door"), T("cast_stone"), T("marble"), T("counter_panel")
RUBBER, TERRAZZO, TANK = T("rubber_dark"), T("terrazzo"), T("tank_wood")

TEXSETS = {
    CORAL: {"Color": "crumbton_stucco_coral_Color.png", "Normal": "crumbton_stucco_Normal.png",
            "Roughness": "crumbton_stucco_Roughness.png"},
    MINT: {"Color": "crumbton_stucco_mint_Color.png", "Normal": "crumbton_stucco_Normal.png",
           "Roughness": "crumbton_stucco_Roughness.png"},
    PINK: {"Color": "crumbton_stucco_pink_Color.png", "Normal": "crumbton_stucco_Normal.png",
           "Roughness": "crumbton_stucco_Roughness.png"},
    PLASTER: {"Color": "crumbton_plaster_cream_Color.png", "Normal": "crumbton_plaster_Normal.png",
              "Roughness": "crumbton_plaster_Roughness.png"},
    BRICK: {"Color": "crumbton_brick_Color.png", "Normal": "crumbton_brick_Normal.png",
            "Roughness": "crumbton_brick_Roughness.png"},
    TILE: {"Color": "crumbton_tile_Color.png", "Normal": "crumbton_tile_Normal.png",
           "Roughness": "crumbton_tile_Roughness.png"},
    "Trim": {"Color": "crumbton_trim_Color.png", "Normal": "crumbton_trim_Normal.png",
             "Roughness": "crumbton_trim_Roughness.png", "Metalness": "crumbton_trim_Metalness.png"},
    "Paint": {"Color": "crumbton_paint_Color.png", "Normal": "crumbton_plaster_Normal.png",
              "Roughness": "crumbton_paint_Roughness.png", "Metalness": "crumbton_paint_Metalness.png"},
}


def unique_texture_files():
    out = []
    for fam in TEXSETS.values():
        for f in fam.values():
            if f not in out:
                out.append(f)
    return out


# =============================================================== small vector math
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    l = math.sqrt(_dot(a, a))
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-12 else (0.0, 0.0, 1.0)


def _newell(pts):
    nx = ny = nz = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return (nx, ny, nz)


# =============================================================== mesh builder (pure Python)
class MB:
    """Face soup: (points, family 'Group[/region]', uv spec). UVs are computed at the end
    from final positions, so tiling materials run continuously across placed pieces."""

    def __init__(self):
        self.faces = []

    def face(self, pts, fam, uv=None, want=None):
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
        n = _newell(pts)
        if math.sqrt(_dot(n, n)) < 1e-9:
            return
        if want is not None and _dot(n, want) < 0:
            pts = pts[::-1]
            if uv and uv[0] == "st":
                uv = ("st", uv[1][::-1])
        self.faces.append((pts, fam, uv))

    def tris(self):
        return sum(len(f[0]) - 2 for f in self.faces)

    def rect_x(self, x, y0, y1, z0, z1, s, fam, uv=None):
        self.face([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], fam, uv, (s, 0, 0))

    def rect_y(self, y, x0, x1, z0, z1, s, fam, uv=None):
        self.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], fam, uv, (0, s, 0))

    def rect_z(self, z, x0, x1, y0, y1, s, fam, uv=None):
        self.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], fam, uv, (0, 0, s))

    def box(self, x0, y0, z0, x1, y1, z1, fam, faces="-x+x-y+y-z+z", fams=None, uv=None):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        fams = fams or {}
        toks = [faces[i:i + 2] for i in range(0, len(faces), 2)]
        for t in toks:
            f = fams.get(t, fam)
            if t == "-x":
                self.rect_x(x0, y0, y1, z0, z1, -1, f, uv)
            elif t == "+x":
                self.rect_x(x1, y0, y1, z0, z1, 1, f, uv)
            elif t == "-y":
                self.rect_y(y0, x0, x1, z0, z1, -1, f, uv)
            elif t == "+y":
                self.rect_y(y1, x0, x1, z0, z1, 1, f, uv)
            elif t == "-z":
                self.rect_z(z0, x0, x1, y0, y1, -1, f, uv)
            elif t == "+z":
                self.rect_z(z1, x0, x1, y0, y1, 1, f, uv)

    def add(self, other, origin=(0.0, 0.0, 0.0), a=(1.0, 0.0), inn=(0.0, 1.0)):
        """Append another builder, local x -> a, local y -> inn (a proper rotation about Z)."""
        ox, oy, oz = origin
        for pts, fam, uv in other.faces:
            new = [(ox + p[0] * a[0] + p[1] * inn[0], oy + p[0] * a[1] + p[1] * inn[1], oz + p[2]) for p in pts]
            self.faces.append((new, fam, uv))

    def extrude_x(self, prof, x0, x1, fams):
        """Profile [(y, z)...] ordered bottom->top from the wall outward; one fam per segment."""
        for i in range(len(prof) - 1):
            (ya, za), (yb, zb) = prof[i], prof[i + 1]
            f = fams[i] if isinstance(fams, (list, tuple)) else fams
            self.face([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], f)


# Side frames of a rectangular footprint (half sizes hx, hy): start corner, along, inward.
def side_frames(hx, hy):
    return {
        "S": ((-hx, -hy), (1.0, 0.0), (0.0, 1.0), 2 * hx),
        "E": ((hx, -hy), (0.0, 1.0), (-1.0, 0.0), 2 * hy),
        "N": ((hx, hy), (-1.0, 0.0), (0.0, -1.0), 2 * hx),
        "W": ((-hx, hy), (0.0, -1.0), (1.0, 0.0), 2 * hy),
    }


def loop_sweep(mb, prof, hx, hy, z0, fams):
    """Sweep a profile around the whole footprint with mitred corners (belt courses,
    cornice + parapet). Profile y < 0 is outward."""
    for side, ((sx, sy), a, inn, length) in side_frames(hx, hy).items():
        half = length / 2.0
        mx, my = sx + a[0] * half, sy + a[1] * half
        sub = MB()
        for i in range(len(prof) - 1):
            (ya, za), (yb, zb) = prof[i], prof[i + 1]
            la, lb = half - ya, half - yb           # outward offset d = -y
            f = fams[i] if isinstance(fams, (list, tuple)) else fams
            sub.face([(-la, ya, z0 + za), (la, ya, z0 + za), (lb, yb, z0 + zb), (-lb, yb, z0 + zb)], f)
        mb.add(sub, (mx, my, 0.0), a, inn)


# =============================================================== shared building blocks
def wall_holes(b, x0, x1, z0, z1, holes, fam, y=0.0, facing=-1):
    """Wall face (plane y) with rectangular holes [(xa, xb, za, zb)], as few quads as possible."""
    xs = sorted(set([x0, x1] + [h[0] for h in holes] + [h[1] for h in holes]))
    xs = [x for x in xs if x0 - 1e-6 <= x <= x1 + 1e-6]
    for xa, xb in zip(xs, xs[1:]):
        if xb - xa < 1e-6:
            continue
        xm = (xa + xb) / 2.0
        cov = sorted((h[2], h[3]) for h in holes if h[0] <= xm <= h[1])
        cur = z0
        for ha, hb in cov:
            ha, hb = max(ha, z0), min(hb, z1)
            if ha > cur + 1e-6:
                b.rect_y(y, xa, xb, cur, ha, facing, fam)
            cur = max(cur, hb)
        if z1 > cur + 1e-6:
            b.rect_y(y, xa, xb, cur, z1, facing, fam)


def reveal(b, xa, xb, za, zb, y0, y1, fam, sill=True, head=True):
    """Opening jambs/head/sill between planes y0..y1, all facing into the opening."""
    b.rect_x(xa, y0, y1, za, zb, 1, fam)
    b.rect_x(xb, y0, y1, za, zb, -1, fam)
    if head:
        b.rect_z(zb, xa, xb, y0, y1, -1, fam)
    if sill:
        b.rect_z(za, xa, xb, y0, y1, 1, fam)


def frame_ring(b, xa, xb, za, zb, yf, depth, w, fam, bottom=True):
    b.box(xa, yf, za, xa + w, yf + depth, zb, fam, "-y+x")
    b.box(xb - w, yf, za, xb, yf + depth, zb, fam, "-y-x")
    b.box(xa + w, yf, zb - w, xb - w, yf + depth, zb, fam, "-y-z")
    if bottom:
        b.box(xa + w, yf, za, xb - w, yf + depth, za + w, fam, "-y+z")


def solid_edges(b, w, h, fam, depth=WT):
    b.rect_z(h, 0, w, 0, depth, 1, fam)
    b.rect_z(0, 0, w, 0, depth, -1, fam)
    b.rect_x(0, 0, depth, 0, h, -1, fam)
    b.rect_x(w, 0, depth, 0, h, 1, fam)


# =============================================================== kit pieces
def p_wall(b, w=4.0, h=12.0, fam=CORAL, banded=False, plinth=False, solid=False, lod=0):
    """Wall panel. plain = PlasterCream, brick = Brick (+cast-stone plinth),
    stucco = StuccoCoral with three art-deco 'speed line' bands."""
    b.rect_y(0.0, 0, w, 0, h, -1, fam)
    if plinth:
        b.box(0, -0.3, 0, w, 0, 1.4, PLASTER, "-y+z" + ("-x+x" if solid else ""))
    if banded and lod == 0:
        for zc in (h - 1.2, h - 2.0, h - 2.8):
            b.box(0, -0.15, zc - 0.15, w, 0, zc + 0.15, PLASTER, "-y+z-z" + ("-x+x" if solid else ""))
    if solid:
        b.rect_y(WT, 0, w, 0, h, 1, fam)
        solid_edges(b, w, h, fam)
    return []


def p_window_bay(b, w=8.0, h=12.0, wall=CORAL, accent=MINT, door=False, solid=False, lod=0, ow=None):
    """8 x 12 upper-floor bay: wall with opening, plaster reveal, framed glass (one opaque
    layer with baked curtain/interior hint), cast sill, stepped deco head, fluted spandrel.
    door=True: balcony french door (pair with p_balcony)."""
    ow = ow or (4.0 if door else 4.4)
    xa, xb = (w - ow) / 2.0, (w + ow) / 2.0
    xc = w / 2.0
    za, zb = (0.0, 8.6) if door else (3.0, 9.6)
    gy = 0.6
    wall_holes(b, 0, w, 0, h, [(xa, xb, za, zb)], wall)
    reveal(b, xa, xb, za, zb, 0.0, WT if solid else gy, PLASTER, sill=not door)
    glass = GLASS_SHOP if door else GLASS_WIN
    b.rect_y(gy, xa, xb, za, zb, -1, glass, "fit")
    if door:
        b.rect_z(0.0, xa, xb, 0.0, gy, 1, TERRAZZO)
    frame_ring(b, xa, xb, za, zb, gy - 0.18, 0.18, 0.26, FRAME_MINT, bottom=not door)
    if lod == 0:
        b.box(xc - 0.11, gy - 0.14, za, xc + 0.11, gy, zb, FRAME_MINT, "-y-x+x")
        zt = za + (zb - za) * (0.78 if door else 0.7)
        b.box(xa, gy - 0.14, zt - 0.1, xb, gy, zt + 0.1, FRAME_MINT, "-y+z-z")
    if not door:
        b.box(xa - 0.45, -0.5, za - 0.4, xb + 0.45, 0.0, za, PLASTER, "-y+z-z-x+x")
    b.box(xa - 0.5, -0.35, zb, xb + 0.5, 0.0, zb + 0.5, PLASTER, "-y+z-z-x+x")
    if lod == 0:
        b.box(xc - 1.0, -0.35, zb + 0.5, xc + 1.0, 0.0, zb + 0.95, PLASTER, "-y+z-x+x")
        if not door:
            b.box(xa, -0.12, 0.7, xb, 0.0, za - 0.6, accent, "-y+z-z-x+x")
            for k in (1, 2, 3):
                xr = xa + ow * k / 4.0
                b.box(xr - 0.12, -0.26, 0.95, xr + 0.12, -0.12, za - 0.85, PLASTER, "-y-x+x+z")
    if solid:
        wall_holes(b, 0, w, 0, h, [(xa, xb, za, zb)], wall, y=WT, facing=1)
        b.rect_y(gy + 0.02, xa, xb, za, zb, 1, glass, "fit")
        solid_edges(b, w, h, wall)
    return [(xa, xb, za, zb)]


def p_storefront(b, w=8.0, h=16.0, wall=CORAL, o=(0.4, 7.6), oz=11.6, wt=WT, solid=False, lod=0):
    """Ground-floor shop bay: terrazzo kick base, one opaque shop-glass layer (baked warm
    interior hint; a back face for the inside), bronze frame + transom, sign band above."""
    xa, xb = o
    gy = 1.0
    wall_holes(b, 0, w, 0, h, [(xa, xb, 0.0, oz)], wall)
    reveal(b, xa, xb, 0.0, oz, 0.0, wt, PLASTER, sill=False)
    b.rect_z(0.01, xa, xb, 0.0, 0.6, 1, TERRAZZO)
    b.rect_y(0.6, xa, xb, 0.0, 1.4, -1, TERRAZZO)
    b.rect_z(1.4, xa, xb, 0.6, gy, 1, TERRAZZO)
    b.rect_y(gy, xa, xb, 1.4, oz, -1, GLASS_SHOP, "fit")
    b.rect_y(gy + 0.02, xa, xb, 0.0, oz, 1, GLASS_SHOP, "fit")      # inside view of the glass
    b.rect_z(0.01, xa, xb, gy + 0.02, wt, 1, TERRAZZO)
    frame_ring(b, xa, xb, 1.4, oz, gy - 0.2, 0.2, 0.3, BRONZE)
    if lod == 0:
        xc = (xa + xb) / 2.0
        b.box(xc - 0.12, gy - 0.16, 1.4, xc + 0.12, gy, oz, BRONZE, "-y-x+x")
        b.box(xa, gy - 0.16, 9.2, xb, gy, 9.45, BRONZE, "-y+z-z")
    if solid:
        wall_holes(b, 0, w, 0, h, [(xa, xb, 0.0, oz)], wall, y=wt, facing=1)
        solid_edges(b, w, h, wall, wt)
    return [(xa, xb, 0.0, oz)]


def p_door_bay(b, w=8.0, h=16.0, wall=CORAL, wt=WT, solid=False, lod=0):
    """Open doorway exactly 8 w x 10 h (SPEC) through the full wall, stepped cast surround,
    bronze fanlight above. Door leaves are a separate piece (p_door_leaf)."""
    fan = (1.6, w - 1.6, 11.6, 13.6)
    wall_holes(b, 0, w, 0, h, [(0.0, w, 0.0, 10.0), fan], wall)
    reveal(b, 0.0, w, 0.0, 10.0, 0.0, wt, PLASTER, sill=False)
    b.rect_z(0.01, 0.0, w, 0.0, wt, 1, TERRAZZO)
    reveal(b, fan[0], fan[1], fan[2], fan[3], 0.0, 0.5, PLASTER)
    b.rect_y(0.5, fan[0], fan[1], fan[2], fan[3], -1, GLASS_SHOP, "fit")
    if lod == 0:
        for k in (1, 2, 3):
            xr = fan[0] + (fan[1] - fan[0]) * k / 4.0
            b.box(xr - 0.08, 0.36, fan[2], xr + 0.08, 0.5, fan[3], BRONZE, "-y-x+x")
    b.box(-0.7, -0.75, 0.0, 0.0, 0.0, 10.8, PLASTER, "-y-x+x+z")
    b.box(w, -0.75, 0.0, w + 0.7, 0.0, 10.8, PLASTER, "-y+x-x+z")
    b.box(-0.7, -0.75, 10.0, w + 0.7, 0.0, 10.8, PLASTER, "-y+z-z-x+x")
    if lod == 0:
        b.box(w / 2 - 1.6, -0.75, 10.8, w / 2 + 1.6, 0.0, 11.4, PLASTER, "-y+z-x+x")
    if solid:
        wall_holes(b, 0, w, 0, h, [(0.0, w, 0.0, 10.0)], wall, y=wt, facing=1)
        b.rect_z(h, 0, w, 0, wt, 1, wall)
    return [(0.0, w, 0.0, 10.0)]


def p_door_leaf(b, w=4.0, h=10.0, t=0.25, lod=0):
    """One shop door leaf (4 x 10): wood stiles, glass light, kick plate, gold push bar."""
    b.box(0, 0, 0, w, t, h, WOOD)
    b.rect_y(-0.01, 0.7, w - 0.7, 4.6, 8.9, -1, GLASS_SHOP, "fit")
    b.rect_y(t + 0.01, 0.7, w - 0.7, 4.6, 8.9, 1, GLASS_SHOP, "fit")
    if lod == 0:
        b.rect_y(-0.01, 0.3, w - 0.3, 0.3, 1.5, -1, GOLD)
        b.rect_y(t + 0.01, 0.3, w - 0.3, 0.3, 1.5, 1, GOLD)
        b.box(0.5, -0.3, 4.0, w - 0.5, -0.12, 4.25, GOLD, "-y+z-z-x+x")
        b.box(0.5, t + 0.12, 4.0, w - 0.5, t + 0.3, 4.25, GOLD, "+y+z-z-x+x")
        for side, y0, y1 in ((-1, -0.04, -0.01), (1, t + 0.01, t + 0.04)):
            b.box(0.55, y0, 4.45, w - 0.55, y1, 4.6, WOOD, "-y+y+z")
            b.box(0.55, y0, 8.9, w - 0.55, y1, 9.05, WOOD, "-y+y-z")
    return []


def p_awning(b, w=8.0, depth=4.0, top=3.2, drop=2.2, val=1.0, stripe=T("awning_coral"), lod=0):
    """Striped fabric awning. Local z: back edge at `top`, valance bottom at 0."""
    zf = top - drop
    st_top = ("st", [(0, 1), (1, 1), (1, 0), (0, 0)])
    b.face([(0, 0, top), (w, 0, top), (w, -depth, zf), (0, -depth, zf)], stripe, st_top, (0, -0.4, 1))
    b.face([(0, 0.02, top - 0.03), (w, 0.02, top - 0.03), (w, -depth + 0.02, zf - 0.03), (0, -depth + 0.02, zf - 0.03)],
           stripe, st_top, (0, 0.4, -1))
    n = 8 if lod == 0 else 1
    for i in range(n):
        x0, x1 = w * i / n, w * (i + 1) / n
        if lod == 0:
            pts = [(x0, -depth, 0.25), (x0 + (x1 - x0) / 2, -depth, 0.0), (x1, -depth, 0.25),
                   (x1, -depth, zf), (x0, -depth, zf)]
        else:
            pts = [(x0, -depth, 0.0), (x1, -depth, 0.0), (x1, -depth, zf), (x0, -depth, zf)]
        st = [(p[0] / w, p[2] / zf) for p in pts]
        b.face(pts, stripe, ("st", st), (0, -1, 0))
        back = [(p[0], p[1] + 0.02, p[2]) for p in pts]
        b.face(back, stripe, ("st", st), (0, 1, 0))
    for x, s in ((0.0, -1), (w, 1)):
        tri = [(x, 0, top), (x, -depth, zf), (x, 0, zf)]
        b.face(tri, stripe, ("st", [(1, 1), (0, 0), (1, 0)]), (s, 0, 0))
    b.box(0, -0.3, top - 0.1, w, 0, top + 0.2, IRON, "-y+z-z-x+x")
    return []


def p_sign_board(b, w=24.0, h=3.6, depth=0.6, group="Sign", lod=0):
    """Blank sign. The face (front-most, facing -Y) and body are their own object group so a
    SurfaceGui on the MeshPart's bounding-box face lands on the sign. End caps go to Trim."""
    face = T("sign_board", group)
    edge = T("cast_stone", group)
    b.rect_y(-depth, 0, w, 0, h, -1, face, "fit")
    b.box(0, -depth, 0, w, 0, h, edge, "+z-z-x+x")
    b.rect_y(-depth - 0.01, 0, w, h - 0.14, h, -1, T("gold", group))
    b.rect_y(-depth - 0.01, 0, w, 0, 0.14, -1, T("gold", group))
    for x0, x1 in ((-0.7, 0.0), (w, w + 0.7)):
        b.box(x0, -depth + 0.05, -0.3, x1, 0, h + 0.3, MINT, "-y-x+x+z-z")
        if lod == 0:
            b.box(x0 + 0.15, -depth + 0.05, h + 0.3, x1 - 0.15, 0, h + 0.9, PLASTER, "-y-x+x+z")
    return []


def p_pilaster(b, h=12.0, w=4.0, proj=0.5, fam=PLASTER, lod=0):
    """Full-height art-deco pilaster: shaft, 3 reeds, plinth, stepped cap (above parapet)."""
    b.box(0, -proj, 0, w, 0, h, fam, "-y-x+x")
    if lod == 0:
        for xc in (w * 0.3, w * 0.5, w * 0.7):
            b.box(xc - 0.15, -proj - 0.15, 1.6, xc + 0.15, -proj, h - 1.2, fam, "-y-x+x+z-z")
    b.box(-0.25, -proj - 0.35, 0, w + 0.25, 0, 1.4, fam, "-y-x+x+z")
    b.box(-0.2, -proj - 0.25, h, w + 0.2, 0.6, h + 0.6, fam, "-y+y-x+x+z-z")
    b.box(0.5, -proj - 0.1, h + 0.6, w - 0.5, 0.45, h + 1.4, MINT, "-y+y-x+x+z")
    if lod == 0:
        b.box(1.2, -proj, h + 1.4, w - 1.2, 0.3, h + 2.0, GOLD, "-y+y-x+x+z")
    return []


def p_corner_pilaster(b, h=12.0, lod=0):
    """Corner column at the origin: building extends +X and +Y, outer faces -X and -Y."""
    b.rect_y(-0.5, -0.5, 4.0, 0, h, -1, PLASTER)
    b.rect_x(-0.5, -0.5, 4.0, 0, h, -1, PLASTER)
    b.rect_x(4.0, -0.5, 0.0, 0, h, 1, PLASTER)
    b.rect_y(4.0, -0.5, 0.0, 0, h, 1, PLASTER)
    if lod == 0:
        for c in (1.4, 2.6):
            b.box(c - 0.15, -0.65, 1.6, c + 0.15, -0.5, h - 1.2, PLASTER, "-y-x+x+z-z")
            b.box(-0.65, c - 0.15, 1.6, -0.5, c + 0.15, h - 1.2, PLASTER, "-x-y+y+z-z")
    b.box(-0.85, -0.85, 0, 4.3, 0.0, 1.4, PLASTER, "-y+z-x+x")
    b.box(-0.85, 0.0, 0, 0.0, 4.3, 1.4, PLASTER, "-x+z+y")
    b.box(-0.75, -0.75, h, 4.25, 4.25, h + 0.7, PLASTER)
    b.box(0.0, 0.0, h + 0.7, 3.5, 3.5, h + 1.5, MINT, "-x+x-y+y+z")
    if lod == 0:
        b.box(1.0, 1.0, h + 1.5, 2.5, 2.5, h + 2.3, GOLD, "-x+x-y+y+z")
    return []


def p_balcony(b, w=8.0, depth=3.0, lod=0):
    """Balcony slab with corbels and an iron railing. z = 0 is the floor level."""
    b.box(0.4, -depth, -0.6, w - 0.4, 0, 0, PLASTER, "-y-x+x+z-z")
    if lod == 0:
        b.box(0.3, -depth - 0.1, -0.75, w - 0.3, -depth + 0.3, -0.45, MINT, "-y-x+x-z+z")
        for x0 in (1.0, w - 1.6):
            b.box(x0, -depth * 0.8, -1.8, x0 + 0.6, 0, -0.6, PLASTER, "-y-x+x-z")
    yr0, yr1 = -depth + 0.05, -depth + 0.35
    for x0 in (0.5, w - 0.8):
        b.box(x0, yr0, 0, x0 + 0.3, yr1, 3.2, IRON, "-y+y-x+x+z")
    b.box(0.5, yr0, 3.0, w - 0.5, yr1, 3.25, IRON, "-y+y+z-z")
    for x0 in (0.5, w - 0.8):
        b.box(x0, yr1, 3.0, x0 + 0.3, 0, 3.25, IRON, "-x+x+z-z")
    b.box(0.8, yr0 + 0.05, 0.3, w - 0.8, yr1 - 0.05, 0.5, IRON, "-y+y+z-z")
    if lod == 0:
        for k in range(1, 8):
            xc = 0.8 + (w - 1.6) * k / 8.0
            b.box(xc - 0.06, yr0 + 0.07, 0.5, xc + 0.06, yr1 - 0.07, 3.0, IRON, "-y+y-x+x")
        for x0 in (0.6, w - 0.7):
            for k in (1, 2):
                yc = -depth + 0.35 + (depth - 0.35) * k / 3.0
                b.box(x0, yc - 0.06, 0.0, x0 + 0.12, yc + 0.06, 3.0, IRON, "-y+y-x+x")
    else:
        b.rect_y(yr0 + 0.12, 0.8, w - 0.8, 0.5, 3.0, -1, IRON)
        b.rect_y(yr0 + 0.14, 0.8, w - 0.8, 0.5, 3.0, 1, IRON)
    return []


CORNICE_PROFILE = [(0, 0), (-0.35, 0), (-0.35, 0.35), (-0.75, 0.35), (-0.75, 0.75), (-1.1, 0.75),
                   (-1.1, 1.4), (0, 1.4), (0, 4.4), (-0.3, 4.4), (-0.3, 4.8), (0.9, 4.8), (0.9, 4.4),
                   (0.6, 4.4), (0.6, 0.0)]
CORNICE_FAMS = [PLASTER] * 7 + [CORAL] + [PLASTER] * 5 + [PLASTER]
CORNICE_PROFILE_LOD1 = [(0, 0), (-1.1, 0), (-1.1, 1.4), (0, 1.4), (0, 4.4), (-0.3, 4.4), (-0.3, 4.8),
                        (0.9, 4.8), (0.9, 4.4), (0.6, 4.4), (0.6, 0.0)]
CORNICE_FAMS_LOD1 = [PLASTER] * 3 + [CORAL] + [PLASTER] * 6
PARAPET_TOP = 4.8
BELT_PROFILE = [(0, 0), (-0.9, 0), (-0.9, 0.25), (-0.7, 0.45), (-0.7, 0.8), (0, 0.8)]


def cornice_profile(lod):
    return (CORNICE_PROFILE, CORNICE_FAMS) if lod == 0 else (CORNICE_PROFILE_LOD1, CORNICE_FAMS_LOD1)


def p_cornice(b, length=8.0, lod=0):
    """Straight run of the stepped cornice + parapet + coping (the hero sweeps the same
    profile around the roof line with mitred corners)."""
    prof, fams = cornice_profile(lod)
    b.extrude_x(prof, 0.0, length, fams)
    cap = [(0.0, y, z) for y, z in prof]
    b.face(cap, PLASTER, None, (-1, 0, 0))
    b.face([(length, y, z) for y, z in prof], PLASTER, None, (1, 0, 0))
    return []


def p_parapet_crown(b, w=16.0, sunburst=True, lod=0):
    """Stepped ziggurat crown that sits on the parapet top, with an optional gold sunburst."""
    tiers = [(0.0, w, 0.0, 1.8), (w * 0.18, w * 0.82, 1.8, 3.4), (w * 0.34, w * 0.66, 3.4, 4.8)]
    for x0, x1, z0, z1 in tiers:
        b.box(x0, -0.3, z0, x1, 0.9, z1, MINT, "-x+x-y+y+z")
        if lod == 0:
            b.box(x0 - 0.15, -0.45, z1, x1 + 0.15, 1.05, z1 + 0.25, PLASTER)
    if sunburst and lod == 0:
        cx, cz, y = w / 2.0, 0.25, -0.32
        for k in range(9):
            ang = math.radians(12 + k * 19.5)
            da = math.radians(4.0)
            r0, r1 = 1.0, 3.0
            pts = [(cx + r0 * math.cos(ang - da), y, cz + r0 * math.sin(ang - da)),
                   (cx + r1 * math.cos(ang), y, cz + r1 * math.sin(ang)),
                   (cx + r0 * math.cos(ang + da), y, cz + r0 * math.sin(ang + da))]
            b.face(pts, GOLD, None, (0, -1, 0))
        hub = [(cx + 0.85 * math.cos(math.radians(a)), y - 0.01, cz + 0.85 * math.sin(math.radians(a)))
               for a in range(0, 181, 30)]
        b.face(hub, GOLD, None, (0, -1, 0))
    return []


def _cylinder(b, cx, cy, z0, z1, r, seg, fam, region_st=True):
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0))
        p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
        pts = [(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1)]
        mid = (cx + r * math.cos((a0 + a1) / 2), cy + r * math.sin((a0 + a1) / 2))
        want = (mid[0] - cx, mid[1] - cy, 0)
        uv = ("st", [(i / seg, 0), ((i + 1) / seg, 0), ((i + 1) / seg, 1), (i / seg, 1)]) if region_st else None
        b.face(pts, fam, uv, want)


def _cone(b, cx, cy, z0, z1, r, seg, fam):
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        pts = [(cx + r * math.cos(a0), cy + r * math.sin(a0), z0), (cx + r * math.cos(a1), cy + r * math.sin(a1), z0),
               (cx, cy, z1)]
        b.face(pts, fam, ("st", [(i / seg, 0), ((i + 1) / seg, 0), ((i + 0.5) / seg, 1)]), (0, 0, 1))


def p_water_tank(b, lod=0):
    """Rooftop wooden water tank on an iron stand (classic coastal-town skyline)."""
    seg = 12 if lod == 0 else 8
    for sx in (-2.4, 2.4):
        for sy in (-2.4, 2.4):
            b.box(sx - 0.25, sy - 0.25, 0, sx + 0.25, sy + 0.25, 3.0, IRON, "-x+x-y+y")
    if lod == 0:
        for sy in (-2.4, 2.4):
            b.box(-2.15, sy - 0.08, 1.4, 2.15, sy + 0.08, 1.6, IRON, "-y+y+z-z")
        for sx in (-2.4, 2.4):
            b.box(sx - 0.08, -2.15, 1.4, sx + 0.08, 2.15, 1.6, IRON, "-x+x+z-z")
    b.box(-3.4, -3.4, 3.0, 3.4, 3.4, 3.4, IRON)
    _cylinder(b, 0, 0, 3.4, 9.4, 3.0, seg, TANK)
    _cone(b, 0, 0, 9.4, 11.4, 3.3, seg, RUBBER)
    if lod == 0:
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            pts = [(3.0 * math.cos(a0), 3.0 * math.sin(a0), 9.4), (3.3 * math.cos(a0), 3.3 * math.sin(a0), 9.4),
                   (3.3 * math.cos(a1), 3.3 * math.sin(a1), 9.4), (3.0 * math.cos(a1), 3.0 * math.sin(a1), 9.4)]
            b.face(pts, RUBBER, None, (0, 0, -1))
        b.box(-0.2, -0.2, 11.2, 0.2, 0.2, 12.0, GOLD, "-x+x-y+y+z")
        for x in (-0.55, 0.55):
            b.box(x - 0.08, -3.65, 0.0, x + 0.08, -3.45, 9.2, IRON, "-y+y-x+x")
        for k in range(6):
            z = 1.0 + k * 1.4
            b.box(-0.55, -3.6, z, 0.55, -3.5, z + 0.12, IRON, "-y+z-z")
    return []


def p_roof_cap(b, w=8.0, d=6.0, h=7.0, lod=0):
    """Rooftop stair bulkhead (roof access) with coping, iron door and vents."""
    b.box(0, 0, 0, w, d, h, CORAL, "-x+x-y+y")
    b.box(-0.25, -0.25, h, w + 0.25, d + 0.25, h + 0.45, PLASTER)
    b.rect_y(-0.02, 2.5, 5.5, 0, 6.2, -1, IRON, "fit")
    if lod == 0:
        b.box(2.2, -0.3, 0, 2.5, 0, 6.5, PLASTER, "-y-x+x+z")
        b.box(5.5, -0.3, 0, 5.8, 0, 6.5, PLASTER, "-y-x+x+z")
        b.box(2.2, -0.3, 6.2, 5.8, 0, 6.5, PLASTER, "-y+z-z")
        b.box(1.0, 1.5, h + 0.45, 2.4, 2.9, h + 1.6, RUBBER, "-x+x-y+y+z")
        _cylinder(b, 6.2, 4.2, h + 0.45, h + 2.4, 0.35, 8, RUBBER)
    return []


def p_tower_band(b, w=8.6, h=8.6, lod=0):
    """Corner-tower top band above the roof: mint stucco, two slot windows, deco fins."""
    slots = [(2.0, 3.2, 1.0, 7.6), (5.4, 6.6, 1.0, 7.6)]
    wall_holes(b, 0, w, 0, h, slots, MINT)
    for xa, xb, za, zb in slots:
        reveal(b, xa, xb, za, zb, 0.0, 0.4, PLASTER)
        b.rect_y(0.4, xa, xb, za, zb, -1, GLASS_WIN, "fit")
    if lod == 0:
        for xc in (0.9, w / 2.0, w - 0.9):
            b.box(xc - 0.25, -0.45, 0.6, xc + 0.25, 0.0, h - 0.6, PLASTER, "-y-x+x+z-z")
    return []


# name -> (builder(b, lod), description)
KIT = [
    ("kit_wall_plain", lambda b, lod: p_wall(b, 4, 12, PLASTER, solid=True, lod=lod), "4x12 smooth cream plaster panel"),
    ("kit_wall_brick", lambda b, lod: p_wall(b, 4, 12, BRICK, plinth=True, solid=True, lod=lod), "4x12 red brick panel, cast plinth"),
    ("kit_wall_stucco", lambda b, lod: p_wall(b, 4, 12, CORAL, banded=True, solid=True, lod=lod), "4x12 coral stucco, deco speed lines"),
    ("kit_window_bay", lambda b, lod: p_window_bay(b, solid=True, lod=lod), "8x12 window bay"),
    ("kit_balcony", lambda b, lod: p_balcony(b, lod=lod), "8-wide balcony + railing"),
    ("kit_storefront_bay", lambda b, lod: p_storefront(b, solid=True, lod=lod), "8x16 shop glass bay"),
    ("kit_door_bay", lambda b, lod: p_door_bay(b, solid=True, lod=lod), "8x16 bay, 8x10 doorway"),
    ("kit_door", lambda b, lod: p_door_leaf(b, lod=lod), "4x10 door leaf"),
    ("kit_awning", lambda b, lod: p_awning(b, lod=lod), "8-wide striped awning"),
    ("kit_cornice", lambda b, lod: p_cornice(b, lod=lod), "8 run: stepped cornice + parapet"),
    ("kit_parapet_crown", lambda b, lod: p_parapet_crown(b, lod=lod), "16-wide stepped crown + sunburst"),
    ("kit_corner_pilaster", lambda b, lod: p_corner_pilaster(b, 12, lod=lod), "corner column, 12 tall"),
    ("kit_pilaster", lambda b, lod: p_pilaster(b, 12, lod=lod), "4-wide pilaster, 12 tall"),
    ("kit_roof_cap", lambda b, lod: p_roof_cap(b, lod=lod), "roof bulkhead 8x6x7 + vents"),
    ("kit_water_tank", lambda b, lod: p_water_tank(b, lod=lod), "rooftop water tank"),
    ("kit_sign_board", lambda b, lod: p_sign_board(b, 16, 3.2, lod=lod), "16x3.2 blank sign"),
]
KIT_IDS = [k[0] for k in KIT]


def build_piece(name, lod):
    b = MB()
    dict((k[0], k[1]) for k in KIT)[name](b, lod)
    return b


def groups_of(mb):
    out = {}
    for pts, fam, uv in mb.faces:
        g = fam.split("/")[0]
        out[g] = out.get(g, 0) + len(pts) - 2
    return out


# =============================================================== textures (numpy, seamless)
def _np():
    import numpy as np
    return np


def pnoise(n, seed, beta=1.0, kmin=1.0, kmax=None, ax=1.0, ay=1.0):
    """Periodic noise (zero mean, unit std) by spectral filtering of white noise.
    ax/ay > 1 make it smoother along that axis (streaks)."""
    np = _np()
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    k1 = np.fft.fftfreq(n) * n
    kx, ky = np.meshgrid(k1, k1)
    k = np.sqrt((kx * ax) ** 2 + (ky * ay) ** 2)
    filt = np.zeros_like(k)
    m = k >= kmin
    filt[m] = 1.0 / k[m] ** beta
    if kmax:
        filt *= np.exp(-(k / kmax) ** 2)
    out = np.real(np.fft.ifft2(F * filt))
    out -= out.mean()
    out /= out.std() + 1e-9
    return out.astype(np.float32)


def _grid(n):
    np = _np()
    c = (np.arange(n, dtype=np.float32) + 0.5) / n
    return np.meshgrid(c, c)            # X along columns, Y along rows (row 0 = bottom = v 0)


def _hex(h):
    return _np().array(palette.hex_to_srgb(h), dtype=_np().float32)


def _mix(c0, c1, t):
    t = t[..., None]
    return c0 * (1.0 - t) + c1 * t


def _ss(e0, e1, x):
    np = _np()
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def normal_map(h, target):
    np = _np()
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    rms = float(np.sqrt(np.mean(dx * dx + dy * dy)))
    s = target / rms if rms > 1e-6 else 0.0
    nx, ny = -dx * s, -dy * s
    l = np.sqrt(nx * nx + ny * ny + 1.0)
    return np.stack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, 1.0 / l * 0.5 + 0.5], -1)


def tex_stucco(n):
    np = _np()
    macro = pnoise(n, 101, beta=1.8, kmin=1)
    mid = pnoise(n, 102, beta=1.1, kmin=5)
    fine = pnoise(n, 103, beta=0.6, kmin=48)
    trowel = pnoise(n, 104, beta=1.3, kmin=4, ax=1.0, ay=2.5)
    streak = pnoise(n, 105, beta=1.0, kmin=3, ax=1.0, ay=14.0)
    tr = np.clip(trowel - 0.3, 0, None)
    h = 0.35 * mid + 0.3 * fine + 0.55 * tr
    shade = 1.0 + 0.045 * macro + 0.03 * mid + 0.03 * fine + 0.03 * tr
    dirt = _ss(0.9, 2.4, streak) * 0.14 + _ss(1.6, 2.8, -macro) * 0.06
    rough = np.clip(0.84 + 0.04 * mid - 0.06 * tr + 0.05 * dirt, 0, 1)
    return shade, dirt, normal_map(h, 0.16), rough


def tex_plaster(n):
    np = _np()
    macro = pnoise(n, 201, beta=1.8, kmin=1)
    mid = pnoise(n, 202, beta=1.0, kmin=6)
    fine = pnoise(n, 203, beta=0.5, kmin=60)
    streak = pnoise(n, 204, beta=1.0, kmin=3, ax=1.0, ay=14.0)
    h = 0.25 * mid + 0.3 * fine
    shade = 1.0 + 0.03 * macro + 0.015 * mid + 0.012 * fine
    dirt = _ss(1.0, 2.6, streak) * 0.08
    rough = np.clip(0.6 + 0.04 * mid + 0.05 * dirt, 0, 1)
    return shade, dirt, normal_map(h, 0.05), rough


def tex_brick(n):
    np = _np()
    rows, cols = 24, 8                  # tile = 8 studs: bricks 1.0 x 0.333 studs
    X, Y = _grid(n)
    Yr = Y * rows
    r = np.floor(Yr).astype(np.int32)
    xs = X * cols + (r % 2) * 0.5
    c = np.floor(xs).astype(np.int32) % cols
    fx, fy = xs - np.floor(xs), Yr - np.floor(Yr)
    d = np.minimum(np.minimum(fx, 1 - fx) * 1.0, np.minimum(fy, 1 - fy) * (8.0 / rows))   # studs to joint
    face = _ss(0.028, 0.055, d)
    rng = np.random.default_rng(301)
    ids = (r % rows) * cols + c
    pal = np.array([palette.hex_to_srgb(h) for h in ("#9C3E2D", "#B04A33", "#8A3528", "#BD5B3E", "#7F3024",
                                                     "#A8543C", "#94402F")], dtype=np.float32)
    pick = rng.integers(0, len(pal), rows * cols)[ids]
    tone = (0.88 + 0.22 * rng.random(rows * cols))[ids]
    fine = pnoise(n, 302, beta=0.6, kmin=40)
    mid = pnoise(n, 303, beta=1.2, kmin=4)
    speck = _ss(1.6, 2.6, pnoise(n, 304, beta=0.3, kmin=80))
    brick = pal[pick] * (tone * (1.0 + 0.05 * fine + 0.04 * mid))[..., None]
    brick = _mix(brick, _hex("#3A2420"), speck * 0.35)
    mortar = _hex("#B9AE9E") * (1.0 + 0.05 * fine)[..., None]
    col = _mix(mortar, brick, face)
    col = col * (1.0 + 0.035 * pnoise(n, 305, beta=1.8, kmin=1))[..., None]
    h = face * (0.9 + 0.08 * fine) + (1 - face) * 0.1 * fine
    rough = np.clip(face * (0.8 + 0.05 * mid) + (1 - face) * 0.93, 0, 1)
    return col, normal_map(h, 0.3), rough


def tex_tile(n):
    np = _np()
    k = 4                               # 4 x 4 checker in 8 studs = 2-stud tiles
    X, Y = _grid(n)
    ix, iy = np.floor(X * k).astype(np.int32), np.floor(Y * k).astype(np.int32)
    fx, fy = X * k - ix, Y * k - iy
    d = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) * (8.0 / k)
    face = _ss(0.015, 0.05, d)
    checker = ((ix + iy) % 2).astype(np.float32)
    rng = np.random.default_rng(401)
    tone = (0.95 + 0.08 * rng.random(k * k))[(iy % k) * k + (ix % k)]
    base = _mix(np.broadcast_to(_hex("#EFE5D0"), X.shape + (3,)), np.broadcast_to(_hex("#73C2A7"), X.shape + (3,)), checker)
    fine = pnoise(n, 402, beta=0.7, kmin=40)
    smudge = _ss(0.6, 2.0, pnoise(n, 403, beta=1.5, kmin=2))
    col = base * (tone * (1.0 + 0.025 * fine))[..., None]
    col = _mix(_hex("#9C9488") * np.ones_like(col), col, face)
    h = face * (1.0 + 0.03 * fine)
    rough = np.clip(face * (0.22 + 0.2 * smudge) + (1 - face) * 0.85, 0, 1)
    return col, normal_map(h, 0.25), rough


def _region(name, s, seed):
    """One 256 px trim-atlas cell: returns col (s,s,3 sRGB), height, rough, metal, normal target."""
    np = _np()
    X, Y = _grid(s)
    one = np.ones_like(X)
    fine = pnoise(s, seed, beta=0.6, kmin=20)
    mid = pnoise(s, seed + 1, beta=1.4, kmin=2)
    h = 0.15 * fine
    metal = 0.0 * one
    tgt = 0.12
    if name in ("glass_shop", "glass_window"):
        top = _hex("#86AFC2") if name == "glass_window" else _hex("#7FA6B7")
        col = _mix(np.broadcast_to(_hex("#1F3038"), X.shape + (3,)), np.broadcast_to(top, X.shape + (3,)), Y ** 1.4)
        band = _ss(0.08, 0.0, np.abs(((X * 0.9 + Y * 0.6) * 1.6) % 1.0 - 0.35))
        col = col + band[..., None] * 0.1
        smudge = _ss(0.4, 2.0, mid)
        warm = _ss(0.6, 0.05, Y) * (0.42 if name == "glass_shop" else 0.3)
        col = _mix(col, _hex("#7A5238") * one[..., None], warm)          # fake lit interior hint
        rough = 0.05 + 0.14 * smudge
        if name == "glass_window":
            cur = _ss(0.70, 0.74, Y)
            fold = 0.86 + 0.14 * np.sin(X * 2 * math.pi * 7)
            col = _mix(col, _hex("#EADBBD") * fold[..., None], cur)
            side = _ss(0.16, 0.12, X) + _ss(0.84, 0.88, X)
            col = _mix(col, _hex("#E7A890") * (0.85 + 0.15 * np.sin(Y * 2 * math.pi * 9))[..., None],
                       np.clip(side, 0, 1) * (1 - cur) * 0.9)
            rough = rough * (1 - cur) + 0.85 * cur
            h = cur * 0.3 * np.sin(X * 2 * math.pi * 7)
        col = col * (1.0 - 0.03 * smudge)[..., None]
        tgt = 0.04
    elif name == "frame_bronze":
        br = pnoise(s, seed + 2, beta=0.8, kmin=4, ax=14.0, ay=1.0)
        col = _hex("#5B4532") * (0.9 + 0.08 * br + 0.04 * fine)[..., None]
        rough, metal, h = 0.36 + 0.06 * br, one, 0.2 * br
    elif name == "frame_mint":
        chips = _ss(1.9, 2.4, pnoise(s, seed + 2, beta=0.9, kmin=8))
        col = _mix(_hex("#62B89E") * (0.96 + 0.04 * fine)[..., None], _hex("#8B9094") * one[..., None], chips)
        rough, metal, h = 0.45 - 0.1 * chips, chips, -0.3 * chips + 0.1 * fine
    elif name in ("awning_coral", "awning_mint"):
        stripe = (np.floor(X * 8) % 2).astype(np.float32)
        c1 = _hex("#DE5F4C") if name == "awning_coral" else _hex("#4DAA8C")
        col = _mix(np.broadcast_to(_hex("#F4E9D6"), X.shape + (3,)), np.broadcast_to(c1, X.shape + (3,)), stripe)
        weave = np.sin(X * s * math.pi * 0.5) * np.sin(Y * s * math.pi * 0.5)
        col = col * (0.95 + 0.03 * weave + 0.03 * fine + 0.05 * Y)[..., None]
        rough, h = 0.88 + 0.04 * fine, 0.3 * weave + 0.2 * fine
        tgt = 0.08
    elif name == "wood_door":
        g = np.sin((X * 22 + 1.6 * pnoise(s, seed + 2, beta=1.6, kmin=1, ax=1.0, ay=6.0)) * 2 * math.pi) * 0.5 + 0.5
        col = _mix(_hex("#6A3F24") * one[..., None], _hex("#9C6A42") * one[..., None], g) * (0.94 + 0.05 * fine)[..., None]
        rough, h = 0.42 + 0.08 * g, 0.3 * g
    elif name == "sign_board":
        col = _hex("#F6EEDC") * (0.985 + 0.015 * fine)[..., None] * one[..., None]
        rough, tgt = 0.55 + 0.03 * fine, 0.03
    elif name == "iron_black":
        col = _hex("#2B2E34") * (0.95 + 0.06 * fine + 0.03 * mid)[..., None]
        rough = 0.42 + 0.06 * mid
    elif name == "tank_wood":
        st = np.floor(X * 16).astype(np.int32)
        rng = np.random.default_rng(seed + 3)
        tone = (0.82 + 0.3 * rng.random(16))[st % 16]
        gap = _ss(0.0, 0.06, np.minimum(X * 16 % 1.0, 1 - X * 16 % 1.0))
        streak = pnoise(s, seed + 4, beta=1.0, kmin=2, ax=1.0, ay=10.0)
        col = _hex("#86705A") * (tone * (0.92 + 0.06 * streak) * (0.45 + 0.55 * gap))[..., None]
        hoop = np.clip(_ss(0.17, 0.18, Y) * _ss(0.25, 0.24, Y) + _ss(0.75, 0.76, Y) * _ss(0.83, 0.82, Y), 0, 1)
        col = _mix(col, _hex("#3C3F43") * one[..., None], hoop)
        rough, metal, h = 0.82 - 0.3 * hoop, hoop, gap * 0.5 + hoop * 0.6 + 0.1 * streak
        tgt = 0.2
    elif name == "cast_stone":
        pores = _ss(1.4, 2.4, pnoise(s, seed + 2, beta=0.3, kmin=40))
        col = _hex("#EADCC0") * (0.97 + 0.03 * mid - 0.12 * pores)[..., None] * one[..., None]
        rough, h = 0.75 + 0.05 * pores, -0.5 * pores + 0.2 * fine
    elif name == "marble":
        v = np.abs(np.sin((X * 2.5 + Y * 1.5 + 0.9 * pnoise(s, seed + 2, beta=1.6, kmin=1)) * 2 * math.pi))
        vein = _ss(0.12, 0.0, v)
        col = _mix(_hex("#F3EEE8") * one[..., None], _hex("#BBA9A0") * one[..., None], vein * 0.8)
        rough, tgt = 0.14 + 0.06 * fine, 0.03
    elif name == "counter_panel":
        pin = _ss(0.465, 0.485, np.abs(X * 4 % 1.0 - 0.5))
        col = _mix(_hex("#73C3A9") * (0.97 + 0.03 * fine)[..., None], _hex("#D9AE55") * one[..., None], pin)
        rough, metal, h = 0.4 - 0.12 * pin, pin, pin * 0.4
    elif name == "rubber_dark":
        col = _hex("#2C2C2F") * (0.95 + 0.06 * fine)[..., None] * one[..., None]
        rough = 0.85 + 0.05 * fine
    elif name == "gold":
        br = pnoise(s, seed + 2, beta=0.8, kmin=4, ax=14.0, ay=1.0)
        col = _hex("#E3B551") * (0.93 + 0.06 * br)[..., None] * one[..., None]
        rough, metal, h = 0.26 + 0.05 * br, one, 0.2 * br
    else:  # terrazzo
        col = _hex("#EDE4D3") * (0.98 + 0.02 * fine)[..., None] * one[..., None]
        for sd, hx in ((7, "#D9775F"), (8, "#6FBFA3"), (9, "#8E8A85")):
            chip = _ss(1.7, 1.9, pnoise(s, seed + sd, beta=0.4, kmin=24))
            col = _mix(col, _hex(hx) * one[..., None], chip)
        rough, tgt = 0.28 + 0.04 * fine, 0.05
    rough = np.clip(rough * one, 0, 1)
    return np.clip(col, 0, 1), h * one, rough, np.clip(metal * one, 0, 1), tgt


def tex_trim(n):
    np = _np()
    s = n // ATLAS_GRID
    col = np.zeros((n, n, 3), np.float32)
    nrm = np.zeros((n, n, 3), np.float32)
    rough = np.zeros((n, n), np.float32)
    metal = np.zeros((n, n), np.float32)
    for i, name in enumerate(REGIONS):
        c, h, r, m, tgt = _region(name, s, 500 + i * 13)
        cx, ry = i % ATLAS_GRID, ATLAS_GRID - 1 - i // ATLAS_GRID
        sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 1) * s))
        col[sl], rough[sl], metal[sl] = c, r, m
        nrm[sl] = normal_map(h, tgt)
    return col, nrm, rough, metal


def region_rect(name, atlas="Trim"):
    i = ATLASES[atlas].index(name)
    s = TEX_SIZE / ATLAS_GRID
    cx, ry = i % ATLAS_GRID, ATLAS_GRID - 1 - i // ATLAS_GRID
    span = 2 if (atlas == "Paint" and name == "mural") else 1
    return ((cx * s + ATLAS_PAD) / TEX_SIZE, (ry * s + ATLAS_PAD) / TEX_SIZE,
            ((cx + span) * s - ATLAS_PAD) / TEX_SIZE, ((ry + 1) * s - ATLAS_PAD) / TEX_SIZE)


def save_png(path, arr, non_color=False):
    np = _np()
    a = np.asarray(arr, dtype=np.float32)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, -1)
    h, w = a.shape[:2]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(a, 0, 1)
    img = bpy.data.images.new("_tmp_save", width=w, height=h, alpha=False)
    if non_color:
        try:
            img.colorspace_settings.name = "Non-Color"
        except TypeError:
            pass
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def _paint_region(name, s, seed):
    """One 256 px Paint-atlas cell: col (sRGB), rough, metal."""
    np = _np()
    X, Y = _grid(s)
    one = np.ones_like(X)
    fine = pnoise(s, seed, beta=0.6, kmin=20)
    mid = pnoise(s, seed + 1, beta=1.4, kmin=2)
    metal = 0.0 * one
    paints = {"paint_coral": "#E8735A", "paint_cherry": "#D23A3F", "paint_butter": "#F3C74E",
              "paint_mint": "#6CC7A6", "paint_pink": "#F09BBE", "paint_sky": "#6DB4E0",
              "paint_cream": "#F3EBDB", "paint_toast": "#C98A47", "paint_cocoa": "#6B4331"}
    if name in paints:                       # glossy automotive enamel, faint orange peel + dust
        dust = _ss(0.8, 2.4, mid)
        col = _hex(paints[name]) * (0.985 + 0.02 * fine - 0.03 * dust)[..., None] * one[..., None]
        rough = 0.24 + 0.05 * fine + 0.12 * dust
        if name == "paint_cocoa":
            rough = rough + 0.3
    elif name == "chrome":
        br = pnoise(s, seed + 2, beta=0.8, kmin=4, ax=14.0, ay=1.0)
        col = _mix(_hex("#9EA6AE") * one[..., None], _hex("#E3E7EB") * one[..., None], _ss(0.2, 0.8, Y))
        col = col * (0.95 + 0.05 * br)[..., None]
        rough, metal = 0.14 + 0.05 * br, one
    elif name == "tire":
        tread = _ss(0.3, 0.5, np.abs(np.sin(X * 2 * math.pi * 12)))
        col = _hex("#26262A") * (0.9 + 0.08 * tread + 0.04 * fine)[..., None] * one[..., None]
        rough = 0.88 - 0.05 * tread
    elif name == "lens_clear":
        col = _mix(np.broadcast_to(_hex("#1E2C35"), X.shape + (3,)), np.broadcast_to(_hex("#93B8CC"), X.shape + (3,)),
                   Y ** 1.3)
        band = _ss(0.07, 0.0, np.abs(((X * 0.9 + Y * 0.6) * 1.6) % 1.0 - 0.35))
        col = col + band[..., None] * 0.12
        rough = 0.06 + 0.04 * _ss(0.5, 2.0, mid)
    elif name == "diamond_plate":
        u, v = (X + Y) * 6.0, (X - Y) * 6.0
        du, dv = np.abs(u - np.round(u)), np.abs(v - np.round(v))
        lug = _ss(0.16, 0.08, np.minimum(du, 0.5) * 0.6 + np.minimum(dv, 0.5) * 0.25)
        col = _hex("#8F969C") * (0.9 + 0.12 * lug + 0.04 * fine)[..., None] * one[..., None]
        rough, metal = 0.42 - 0.12 * lug, one
    elif name == "menu_board":                # blank chalkboard (menu text is a SurfaceGui), cream frame
        edge = np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y))
        frame = _ss(0.075, 0.06, edge)
        chalk = _ss(0.9, 2.6, pnoise(s, seed + 3, beta=1.0, kmin=6, ax=1.0, ay=4.0)) * 0.18
        col = _mix(_hex("#24352F") * one[..., None], _hex("#7D8F86") * one[..., None], chalk)
        col = _mix(col, _hex("#EADCC0") * one[..., None], frame)
        rough = 0.86 - 0.4 * frame
    else:
        raise ValueError(name)
    return np.clip(col, 0, 1), np.clip(rough * one, 0, 1), np.clip(metal * one, 0, 1)


def _paint_mural(w, h, seed):
    """Original kid-safe seaside mural (512 x 256): sun, sky, polka dots, waves, scalloped border."""
    np = _np()
    xs = (np.arange(w, dtype=np.float32) + 0.5) / w * 2.0       # 0..2 (aspect 2:1)
    ys = (np.arange(h, dtype=np.float32) + 0.5) / h             # 0..1, row 0 = bottom
    X, Y = np.meshgrid(xs, ys)
    one = np.ones_like(X)
    fine = pnoise(h, seed, beta=0.6, kmin=20)
    fine = np.tile(fine, (1, 2))[:, :w]
    col = np.broadcast_to(_hex("#8ED3EC"), X.shape + (3,)).copy()
    col = _mix(col, _hex("#B9E6F3") * one[..., None], _ss(0.5, 0.95, Y) * 0.6)
    for k, (dx, dy) in enumerate(((1.25, 0.78), (1.55, 0.62), (1.82, 0.84), (1.4, 0.92), (0.95, 0.88), (1.7, 0.7))):
        d = np.sqrt((X - dx) ** 2 + (Y - dy) ** 2)
        col = _mix(col, _hex("#F6B3CF" if k % 2 else "#FFFFFF") * one[..., None], _ss(0.045, 0.04, d))
    sx, sy = 0.48, 0.62
    d = np.sqrt((X - sx) ** 2 + (Y - sy) ** 2)
    ang = np.arctan2(Y - sy, X - sx)
    ray = (_ss(0.3, 0.25, d) * _ss(0.0, 0.25, np.cos(ang * 12)))
    col = _mix(col, _hex("#F9D978") * one[..., None], np.clip(ray, 0, 1) * _ss(0.16, 0.18, d))
    col = _mix(col, _hex("#F5BE3C") * one[..., None], _ss(0.165, 0.155, d))
    col = _mix(col, _hex("#FBE7A0") * one[..., None], _ss(0.1, 0.09, np.sqrt((X - sx + 0.04) ** 2 + (Y - sy - 0.04) ** 2)) * 0.6)
    for k, (base, amp, hx) in enumerate(((0.36, 0.035, "#4FB3C4"), (0.27, 0.03, "#6CC7A6"), (0.17, 0.025, "#3E97B0"))):
        wave = base + amp * np.sin(X * math.pi * 7 + k * 1.7)
        col = _mix(col, _hex(hx) * one[..., None], _ss(wave + 0.004, wave - 0.004, Y))
        col = _mix(col, _hex("#F4F1E6") * one[..., None], _ss(0.007, 0.0, np.abs(Y - wave)) * 0.85)
    scal = 0.055 + 0.02 * np.abs(np.sin(X * math.pi * 10))
    border = (Y < scal) | (Y > 1 - scal) | (X < 0.03) | (X > 1.97)
    col = np.where(border[..., None], _hex("#E8735A") * one[..., None], col)
    col = col * (0.97 + 0.04 * fine)[..., None]
    rough = 0.78 + 0.05 * fine
    return np.clip(col, 0, 1), np.clip(rough, 0, 1), 0.0 * one


def tex_paint(n):
    np = _np()
    s = n // ATLAS_GRID
    col = np.zeros((n, n, 3), np.float32)
    rough = np.zeros((n, n), np.float32)
    metal = np.zeros((n, n), np.float32)
    for i, name in enumerate(PAINT_REGIONS):
        cx, ry = i % ATLAS_GRID, ATLAS_GRID - 1 - i // ATLAS_GRID
        if name == "_mural_b":
            continue
        if name == "mural":
            c, r, m = _paint_mural(2 * s, s, 900)
            sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 2) * s))
        else:
            c, r, m = _paint_region(name, s, 700 + i * 13)
            sl = (slice(ry * s, (ry + 1) * s), slice(cx * s, (cx + 1) * s))
        col[sl], rough[sl], metal[sl] = c, r, m
    return col, rough, metal


def generate_textures(folder, reuse=False):
    """Write the shared maps. reuse=True only writes maps that are missing (so adding a new
    family, e.g. StuccoPink or Paint, never rewrites the maps other buildings already embed)."""
    os.makedirs(folder, exist_ok=True)
    files = unique_texture_files()
    p = lambda f: os.path.join(folder, f)  # noqa: E731
    missing = [f for f in files if not (reuse and os.path.exists(p(f)))]
    if not missing:
        print("[tex] reusing %d maps in %s" % (len(files), folder))
        return
    np = _np()
    n = TEX_SIZE

    def need(*fs):
        return any(f in missing for f in fs)

    def put(f, arr, nonc=False):
        if f in missing:
            save_png(p(f), arr, nonc)

    stucco = [TEXSETS[f]["Color"] for f in (CORAL, MINT, PINK)] + [TEXSETS[CORAL]["Normal"], TEXSETS[CORAL]["Roughness"]]
    if need(*stucco):
        shade, dirt, nrm, rough = tex_stucco(n)
        for fam, hx in ((CORAL, "#E5866C"), (MINT, "#97D3BB"), (PINK, "#F4A2B4")):
            base = _hex(hx) * shade[..., None]
            put(TEXSETS[fam]["Color"], _mix(base, base * 0.6, dirt))
        put(TEXSETS[CORAL]["Normal"], nrm, True)
        put(TEXSETS[CORAL]["Roughness"], rough, True)
    if need(*TEXSETS[PLASTER].values()):
        shade, dirt, nrm, rough = tex_plaster(n)
        base = _hex("#F0E3C8") * shade[..., None]
        put(TEXSETS[PLASTER]["Color"], _mix(base, base * 0.7, dirt))
        put(TEXSETS[PLASTER]["Normal"], nrm, True)
        put(TEXSETS[PLASTER]["Roughness"], rough, True)
    for fam, fn in ((BRICK, tex_brick), (TILE, tex_tile)):
        if need(*TEXSETS[fam].values()):
            c, nm, r = fn(n)
            put(TEXSETS[fam]["Color"], c)
            put(TEXSETS[fam]["Normal"], nm, True)
            put(TEXSETS[fam]["Roughness"], r, True)
    if need(*TEXSETS["Trim"].values()):
        c, nm, r, m = tex_trim(n)
        put(TEXSETS["Trim"]["Color"], c)
        put(TEXSETS["Trim"]["Normal"], nm, True)
        put(TEXSETS["Trim"]["Roughness"], r, True)
        put(TEXSETS["Trim"]["Metalness"], m, True)
    if need(TEXSETS["Paint"]["Color"], TEXSETS["Paint"]["Roughness"], TEXSETS["Paint"]["Metalness"]):
        c, r, m = tex_paint(n)
        put(TEXSETS["Paint"]["Color"], c)
        put(TEXSETS["Paint"]["Roughness"], r, True)
        put(TEXSETS["Paint"]["Metalness"], m, True)
    del np
    print("[tex] wrote %d of %d maps (%d px) to %s: %s" % (len(missing), len(files), n, folder, ", ".join(missing)))


# =============================================================== Blender objects
def ensure_material(fam, tex_dir):
    name = "crumbton_" + fam
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = mat.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if fam == "Collision":
        bsdf.inputs["Base Color"].default_value = (0.5, 0.5, 0.55, 1.0)
        return mat
    files = TEXSETS[fam]

    def tex(key, y, nonc):
        img = bpy.data.images.load(os.path.join(tex_dir, files[key]), check_existing=True)
        if nonc:
            try:
                img.colorspace_settings.name = "Non-Color"
            except TypeError:
                pass
        nd = nt.nodes.new("ShaderNodeTexImage")
        nd.image = img
        nd.location = (-400, y)
        return nd

    nt.links.new(tex("Color", 300, False).outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex("Roughness", 0, True).outputs["Color"], bsdf.inputs["Roughness"])
    if "Metalness" in files:
        nt.links.new(tex("Metalness", -300, True).outputs["Color"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Metallic"].default_value = 0.0
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.location = (-50, -600)
    nt.links.new(tex("Normal", -600, True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def face_uvs(pts, fam, uv):
    parts = fam.split("/")
    group = parts[0]
    matfam = GROUP_MAT.get(group, group)
    if matfam in TILING:
        t = TILING[matfam]
        n = _newell(pts)
        ax = max(range(3), key=lambda i: abs(n[i]))
        if ax == 2:
            return [(p[0] / t, p[1] / t) for p in pts]
        if ax == 0:
            sg = 1.0 if n[0] > 0 else -1.0
            return [(sg * p[1] / t, p[2] / t) for p in pts]
        sg = -1.0 if n[1] > 0 else 1.0
        return [(sg * p[0] / t, p[2] / t) for p in pts]
    if matfam == "Collision":
        return [(0.0, 0.0)] * len(pts)
    u0, v0, u1, v1 = region_rect(parts[1], matfam)
    if uv and uv[0] == "st":
        st = uv[1]
    else:
        n = _norm(_newell(pts))
        tng = (1.0, 0.0, 0.0) if abs(n[2]) > 0.9 else _norm(_cross((0.0, 0.0, 1.0), n))
        bit = _cross(n, tng)
        cs = [(_dot(p, tng), _dot(p, bit)) for p in pts]
        mn = (min(c[0] for c in cs), min(c[1] for c in cs))
        ex = (max(c[0] for c in cs) - mn[0], max(c[1] for c in cs) - mn[1])
        if uv == "fit":
            den = (max(ex[0], 1e-6), max(ex[1], 1e-6))
        else:
            den = (max(ex[0], ATLAS_S), max(ex[1], ATLAS_S))
        st = [((c[0] - mn[0]) / den[0], (c[1] - mn[1]) / den[1]) for c in cs]
    return [(u0 + s * (u1 - u0), v0 + t * (v1 - v0)) for s, t in st]


def build_objects(mb, base, coll, tex_dir, suffix="", only_groups=None, rename=None):
    """One mesh object per group: <base>_<Group><suffix>. Returns {group: obj}."""
    import pbr_bake
    groups = {}
    for pts, fam, uv in mb.faces:
        g = fam.split("/")[0]
        if only_groups and g not in only_groups:
            continue
        groups.setdefault(g, []).append((pts, fam, uv))
    objs = {}
    for g in sorted(groups):
        verts, polys, uvs = [], [], []
        for pts, fam, uv in groups[g]:
            i0 = len(verts)
            verts.extend(pts)
            polys.append(list(range(i0, i0 + len(pts))))
            uvs.extend(face_uvs(pts, fam, uv))
        name = "%s_%s%s" % (base, (rename or {}).get(g, g), suffix)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", [c for p in uvs for c in p])
        me.materials.append(ensure_material(GROUP_MAT.get(g, g), tex_dir))
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(me)
        bm.free()
        me.update()
        obj = bpy.data.objects.new(name, me)
        coll.objects.link(obj)
        pbr_bake.shade(obj, 35.0)
        objs[g] = obj
    return objs


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def check_obj(obj):
    errs = []
    if any(len(p.vertices) != 3 for p in obj.data.polygons):
        errs.append("non-triangle faces")
    m = obj.matrix_world
    ident = all(abs(m[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(3) for j in range(3))
    if not ident or any(abs(m[i][3]) > 1e-6 for i in range(3)):
        errs.append("non-identity transform")
    return errs


def export_objects(objs, path, embed):
    import export_fbx
    vl = bpy.context.view_layer
    vl.update()
    for o in bpy.data.objects:
        if o is not None and o.name in vl.objects:
            o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    vl.objects.active = objs[0]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        export_fbx._export(path, 0.01, embed=embed)
    except Exception as exc:                       # noqa: BLE001
        print("[export] embedded export failed (%s); retrying with relative textures" % exc)
        export_fbx._export(path, 0.01, embed=False)
    return path


def tex_memory_mb(n_maps, size=TEX_SIZE):
    """(RGBA8 incl. mips, block-compressed ~1 byte/px incl. mips) in MB."""
    px = size * size * 4.0 / 3.0
    return n_maps * px * 4 / 2 ** 20, n_maps * px * 1 / 2 ** 20


# =============================================================== previews
def render_kit_contact(collections, out_png, tmp_dir, res=512):
    import pbr_bake
    from mathutils import Vector
    scene = bpy.context.scene
    engine = pbr_bake.set_engine(prefer_eevee=True)
    if engine != "CYCLES":
        try:
            scene.eevee.taa_render_samples = 48
        except AttributeError:
            pass
    scene.render.resolution_x = scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    backdrop, cam, lights = pbr_bake._studio(scene)
    all_objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("_")]
    os.makedirs(tmp_dir, exist_ok=True)
    paths = []
    for coll in collections:
        objs = [o for o in coll.objects if o.type == "MESH" and not o.name.endswith("_LOD1")]
        for o in all_objs:
            o.hide_render = o not in objs
        cs = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        lo = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
        hi = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
        center = (lo + hi) / 2.0
        radius = max((hi - lo).length / 2.0, 0.5)
        span = radius * 4.0
        backdrop.scale = (span, span, span)
        backdrop.location = (center.x, center.y - span * 0.2, lo.z)
        fov = 2.0 * math.atan(cam.data.sensor_width / (2.0 * cam.data.lens))
        cam.location = center + Vector((0.45, -1.0, 0.45)).normalized() * (radius / math.sin(fov / 2.0) * 1.05)
        pbr_bake._look_at(cam, center)
        for (lo_obj, energy), off in zip(lights, ((2.2, -2.6, 3.0), (-3.0, -1.6, 1.4), (0.5, 3.0, 2.6))):
            lo_obj.location = center + Vector(off) * radius
            lo_obj.data.size = 2.0 * radius
            lo_obj.data.energy = 260.0 * energy * radius * radius
            pbr_bake._look_at(lo_obj, center)
        scene.render.filepath = os.path.join(tmp_dir, coll.name + ".png")
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)
    for o in all_objs:
        o.hide_render = False
    pbr_bake.contact_sheet(paths, out_png, tile=256, cols=4)
    for pth in paths:
        try:
            os.remove(pth)
        except OSError:
            pass
    try:
        os.rmdir(tmp_dir)
    except OSError:
        pass
    return out_png


# =============================================================== main
def _parse(argv):
    import argparse
    p = argparse.ArgumentParser(description="Build the Crumbton building kit.")
    p.add_argument("--out", help="output directory (assets/blender/out)")
    p.add_argument("--only", default="")
    p.add_argument("--no-previews", action="store_true")
    p.add_argument("--no-fail", action="store_true")
    p.add_argument("--reuse-textures", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    a.only = [s.strip() for s in a.only.split(",") if s.strip()]
    return a


def run_dry(args):
    print("Crumbton building kit (dry run)")
    for name in args.only or KIT_IDS:
        l0, l1 = build_piece(name, 0), build_piece(name, 1)
        print("  %-22s LOD0 %5d  LOD1 %5d  parts %s" % (name, l0.tris(), l1.tris(), sorted(groups_of(l0))))
    return False


def run_blender(args):
    import pbr_bake
    out = os.path.abspath(args.out)
    tex_dir = os.path.join(out, "fbx", TEX_DIR_NAME)
    pbr_bake.clear_scene()
    generate_textures(tex_dir, reuse=args.reuse_textures)
    rows, colls, failed = [], [], False
    for name in args.only or KIT_IDS:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
        o0 = build_objects(build_piece(name, 0), name, coll, tex_dir)
        o1 = build_objects(build_piece(name, 1), name, coll, tex_dir, suffix="_LOD1")
        t0 = sum(tri_count(o) for o in o0.values())
        t1 = sum(tri_count(o) for o in o1.values())
        errs = [e for o in list(o0.values()) + list(o1.values()) for e in check_obj(o)]
        if t0 > KIT_MAX_TRIS:
            errs.append("LOD0 %d > %d tris" % (t0, KIT_MAX_TRIS))
        failed = failed or bool(errs)
        mats = sorted(set(GROUP_MAT.get(g, g) for g in o0))
        texs = sorted(set(f for m in mats for f in TEXSETS[m].values()))
        rows.append(dict(name=name, desc=dict((k[0], k[2]) for k in KIT)[name], meshparts=len(o0),
                         parts=sorted(o.name for o in o0.values()), tris_lod0=t0, tris_lod1=t1,
                         lod1_ratio=round(t1 / float(t0), 2), textures=texs, errors=errs))
        colls.append(coll)
        folder = os.path.join(out, "fbx", name)
        export_objects(list(o0.values()), os.path.join(folder, name + ".fbx"), embed=False)
        export_objects(list(o1.values()), os.path.join(folder, name + "_LOD1.fbx"), embed=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "crumbton_building_kit.blend"))
    mem = tex_memory_mb(len(unique_texture_files()))
    report = dict(pieces=rows, texture_dir=tex_dir, textures=unique_texture_files(), texture_size=TEX_SIZE,
                  texture_memory_mb=dict(rgba8_with_mips=round(mem[0], 1), compressed_est=round(mem[1], 1)))
    with open(os.path.join(out, "building_kit_report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    print("")
    print("Crumbton building kit")
    print("  %-22s %6s %6s %5s %4s  %s" % ("piece", "LOD0", "LOD1", "ratio", "MP", "status"))
    for r in rows:
        print("  %-22s %6d %6d %5.2f %4d  %s" % (r["name"], r["tris_lod0"], r["tris_lod1"], r["lod1_ratio"],
                                               r["meshparts"], "; ".join(r["errors"]) or "ok"))
    print("  textures: %d unique maps at %d px, est. %.1f MB RGBA8 / %.1f MB compressed (shared by all buildings)"
          % (len(unique_texture_files()), TEX_SIZE, mem[0], mem[1]))
    if not args.no_previews:
        png = os.path.join(out, "previews", "building_kit_contact.png")
        render_kit_contact(colls, png, os.path.join(out, "previews", "_kit_tmp"))
        print("  contact sheet: %s" % png)
    return failed


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else (sys.argv[1:] if not IN_BLENDER else [])
    args = _parse(argv)
    if args.dry_run or not IN_BLENDER:
        failed = run_dry(args)
    else:
        if not args.out:
            print("error: --out <dir> is required")
            sys.exit(2)
        failed = run_blender(args)
    if failed and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
