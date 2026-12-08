"""
Generate a 3D interior model (GLB) of the C-201 apartment plan.

Plan coordinates are in centimetres: x = west -> east (0..1180),
y = south -> north (0..1090), measured from the outer faces of the
corner columns (圖一). Output is in metres, glTF Y-up, north = -Z.

Run:  python3 build_apartment.py  ->  apartment_C201.glb
"""
import io
import math
import os

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WALL_H = 280.0  # cm

# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------

def make_oak_texture(size=1024, seed=7):
    """Procedural light-oak plank texture (planks run along X)."""
    rng = np.random.default_rng(seed)
    w = h = size
    img = np.zeros((h, w, 3), dtype=np.float32)
    plank_h = size // 8              # 8 planks per tile -> 15 cm planks on 1.2 m tile
    base = np.array([214, 184, 140], dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for i in range(8):
        y0, y1 = i * plank_h, (i + 1) * plank_h
        tint = base * (0.92 + 0.12 * rng.random()) + rng.normal(0, 4, 3)
        # grain: stretched sinusoids along x with noise
        f1, f2 = rng.uniform(0.02, 0.05), rng.uniform(0.15, 0.35)
        ph = rng.uniform(0, 6.28)
        band = yy[y0:y1] - y0
        grain = (np.sin(band * f2 + np.sin(xx[y0:y1] * 0.004 + ph) * 6 + ph) * 0.5 + 0.5)
        grain = grain * 0.06 + np.sin(xx[y0:y1] * f1 * 0.05 + band * 0.4) * 0.015
        img[y0:y1] = tint * (0.95 + grain[..., None])
        # plank end joints (staggered)
        off = int(rng.uniform(0, w))
        for j in range(2):
            xj = (off + j * w // 2) % w
            img[y0:y1, max(xj - 1, 0):xj + 1] *= 0.80
        img[y0:y0 + 2] *= 0.78  # long joint
    noise = rng.normal(0, 3, (h, w, 1))
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    im = Image.fromarray(img).filter(ImageFilter.GaussianBlur(0.6))
    return im


def make_tile_texture(size=512, n=4, color=(226, 224, 219), grout=(190, 188, 184)):
    im = Image.new("RGB", (size, size), grout)
    d = ImageDraw.Draw(im)
    step = size // n
    rng = np.random.default_rng(3)
    for i in range(n):
        for j in range(n):
            c = tuple(int(v + rng.normal(0, 2)) for v in color)
            d.rectangle([i * step + 2, j * step + 2, (i + 1) * step - 2, (j + 1) * step - 2], fill=c)
    return im


def pbr(name, rgb, alpha=1.0, rough=0.8, metal=0.0, tex=None, double=False):
    color = [rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, alpha]
    kw = dict(name=name, baseColorFactor=color, roughnessFactor=rough,
              metallicFactor=metal, doubleSided=double)
    if alpha < 1.0:
        kw["alphaMode"] = "BLEND"
    if tex is not None:
        kw["baseColorTexture"] = tex
        kw["baseColorFactor"] = [1, 1, 1, alpha]
    return trimesh.visual.material.PBRMaterial(**kw)


OAK_TEX = make_oak_texture()
TILE_TEX = make_tile_texture()
BALC_TEX = make_tile_texture(color=(178, 174, 168), grout=(150, 147, 142), n=3)

MAT = {
    "oak":        pbr("Floor_LightOak", (214, 184, 140), rough=0.55, tex=OAK_TEX),
    "tile":       pbr("Floor_Tile", (226, 224, 219), rough=0.35, tex=TILE_TEX),
    "balc_tile":  pbr("Floor_Balcony", (178, 174, 168), rough=0.8, tex=BALC_TEX),
    "wall":       pbr("Wall_WarmWhite", (242, 236, 225), rough=0.9),
    "column":     pbr("Column_WarmWhite", (236, 230, 219), rough=0.9),
    "parapet":    pbr("Parapet_LightGrey", (214, 211, 205), rough=0.9),
    "frame":      pbr("Aluminium_Charcoal", (62, 64, 68), rough=0.4, metal=0.6),
    "glass":      pbr("Glass", (190, 215, 225), alpha=0.28, rough=0.05, double=True),
    "door":       pbr("Door_LightWood", (205, 178, 140), rough=0.6),
    "entry_door": pbr("EntryDoor_Charcoal", (70, 68, 66), rough=0.5),
    "handle":     pbr("Metal_Brushed", (180, 180, 182), rough=0.3, metal=1.0),
    "white_lac":  pbr("Cabinet_WhiteMatte", (246, 244, 240), rough=0.6),
    "oak_furn":   pbr("Furniture_Oak", (196, 160, 116), rough=0.6),
    "walnut":     pbr("Furniture_Walnut", (110, 82, 60), rough=0.6),
    "fabric_g":   pbr("Fabric_LightGrey", (196, 194, 190), rough=1.0),
    "fabric_b":   pbr("Fabric_Beige", (222, 210, 190), rough=1.0),
    "fabric_dk":  pbr("Fabric_Charcoal", (88, 90, 94), rough=1.0),
    "linen":      pbr("Bedding_White", (248, 247, 244), rough=1.0),
    "rug":        pbr("Rug_Oatmeal", (200, 192, 178), rough=1.0),
    "black":      pbr("Black_Gloss", (22, 22, 24), rough=0.2),
    "steel":      pbr("Stainless", (200, 202, 205), rough=0.25, metal=1.0),
    "stone":      pbr("Countertop_Stone", (232, 230, 226), rough=0.3),
    "porcelain":  pbr("Porcelain", (250, 250, 250), rough=0.15),
    "plant":      pbr("Plant_Green", (78, 120, 72), rough=0.9),
    "pot":        pbr("Pot_Terracotta", (190, 130, 95), rough=0.9),
    "shaft":      pbr("Shaft_Brick", (232, 226, 214), rough=0.9),
}

# --------------------------------------------------------------------------
# Geometry helpers (all inputs in cm, plan coordinates)
# --------------------------------------------------------------------------

GROUPS = {}  # group name -> list of (mesh, material key)


def to_world(m):
    """plan(x, y, z) cm  ->  glTF (X=x, Y=z, Z=-y) metres."""
    T = np.array([[0.01, 0, 0, 0],
                  [0, 0, 0.01, 0],
                  [0, -0.01, 0, 0],
                  [0, 0, 0, 1]], dtype=float)
    m.apply_transform(T)
    return m


def add(group, mesh, mat):
    GROUPS.setdefault(group, []).append((mesh, mat))


def box(group, x0, x1, y0, y1, z0, z1, mat, rot=None):
    """Axis-aligned box; optional rotation (deg) about its own vertical centre axis."""
    if x1 < x0: x0, x1 = x1, x0
    if y1 < y0: y0, y1 = y1, y0
    if z1 < z0: z0, z1 = z1, z0
    ext = (x1 - x0, y1 - y0, z1 - z0)
    if min(ext) <= 0.01:
        return
    m = trimesh.creation.box(extents=ext)
    if rot:
        m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(rot), [0, 0, 1]))
    m.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    add(group, m, mat)


def cyl(group, cx, cy, r, z0, z1, mat, sections=32):
    m = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=sections)
    m.apply_translation((cx, cy, (z0 + z1) / 2))
    add(group, m, mat)


def rbox(group, cx, cy, w, d, z0, z1, mat, rot):
    """Box centred at (cx, cy), width w along local x, depth d along local y, rotated."""
    m = trimesh.creation.box(extents=(w, d, z1 - z0))
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(rot), [0, 0, 1]))
    m.apply_translation((cx, cy, (z0 + z1) / 2))
    add(group, m, mat)


def floor_quad(group, x0, x1, y0, y1, z, mat, tile_cm):
    """Textured horizontal quad with world-space UVs (repeat every tile_cm)."""
    v = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], dtype=float)
    f = np.array([[0, 1, 2], [0, 2, 3]])
    uv = v[:, :2] / tile_cm
    m = trimesh.Trimesh(vertices=v, faces=f, process=False)
    m.visual = trimesh.visual.TextureVisuals(uv=uv, material=MAT[mat])
    add(group, m, mat)


# ---- walls with openings ---------------------------------------------------

def wall(group, axis, c0, c1, a, b, openings=(), mat="wall", h=WALL_H):
    """
    A straight wall.
    axis='x': runs along x from a to b, occupying y in [c0, c1].
    axis='y': runs along y from a to b, occupying x in [c0, c1].
    openings: list of (s, e, bottom, top) along the run.
    """
    ops = sorted(openings)
    pos = a
    pieces = []
    for s, e, zb, zt in ops:
        if s > pos:
            pieces.append((pos, s, 0, h))
        if zb > 0:
            pieces.append((s, e, 0, zb))
        if zt < h:
            pieces.append((s, e, zt, h))
        pos = e
    if pos < b:
        pieces.append((pos, b, 0, h))
    for s, e, z0, z1 in pieces:
        if axis == "x":
            box(group, s, e, c0, c1, z0, z1, mat)
        else:
            box(group, c0, c1, s, e, z0, z1, mat)


def window(group, axis, c0, c1, s, e, zb, zt, panes=2, fixed_bottom=0.0, sliding=False):
    """Aluminium framed window/door glazing in an opening."""
    fw = 5.0  # frame width
    cm = (c0 + c1) / 2
    ft0, ft1 = cm - 3.5, cm + 3.5  # frame depth 7 cm

    def B(u0, u1, z0, z1, mat, d0=ft0, d1=ft1):
        if axis == "x":
            box(group, u0, u1, d0, d1, z0, z1, mat)
        else:
            box(group, d0, d1, u0, u1, z0, z1, mat)

    # outer frame
    B(s, e, zb, zb + fw, "frame")
    B(s, e, zt - fw, zt, "frame")
    B(s, s + fw, zb, zt, "frame")
    B(e - fw, e, zb, zt, "frame")
    z_glass_bottom = zb + fw
    if fixed_bottom > 0:
        zf = zb + fixed_bottom
        B(s, e, zf - fw / 2, zf + fw / 2, "frame")
        B(s + fw, e - fw, zb + fw, zf - fw / 2, "glass", cm - 0.4, cm + 0.4)
        z_glass_bottom = zf + fw / 2
    width = (e - s - 2 * fw) / panes
    for i in range(panes):
        u0 = s + fw + i * width
        u1 = u0 + width
        if i > 0:
            B(u0 - fw / 2, u0 + fw / 2, z_glass_bottom, zt - fw, "frame")
        off = (1.5 if i % 2 else -1.5) if sliding else 0.0
        B(u0 + fw / 2, u1 - fw / 2, z_glass_bottom, zt - fw, "glass",
          cm + off - 0.4, cm + off + 0.4)


def door(group, axis, c0, c1, s, e, hinge, swing, h=210.0, mat="door", angle=90.0, z0=0.0):
    """
    Hinged door leaf shown open by `angle` degrees.
    hinge: 's' or 'e' (which end of opening carries the hinge)
    swing: +1 / -1 -> direction (positive / negative cross-axis) the door opens to.
    """
    t = 4.0
    w = e - s
    cm = (c0 + c1) / 2
    hx = s if hinge == "s" else e
    # closed leaf along the run, from hinge toward the other end
    dir_run = 1 if hinge == "s" else -1
    ang = math.radians(angle)
    # leaf direction after opening (in run/cross coordinates)
    du = dir_run * math.cos(ang)
    dc = swing * math.sin(ang)
    cu = hx + du * w / 2
    cc = cm + swing * (c1 - c0) / 2 * 0 + dc * w / 2
    rot = math.degrees(math.atan2(dc, du))
    if axis == "x":
        cx, cy, r = cu, cc, rot
    else:
        cx, cy, r = cc, cu, 90 - rot
    rbox(group, cx, cy, w - 1, t, z0, z0 + h, mat, r)
    # handle near free edge
    fu = hx + du * (w - 8)
    fc = cm + dc * (w - 8)
    if axis == "x":
        hx_, hy_ = fu, fc
    else:
        hx_, hy_ = fc, fu
    cyl(group, hx_, hy_, 1.2, z0 + 95, z0 + 110, "handle", 12)
    # casing / frame around opening
    fwid = 4.0
    if axis == "x":
        box(group, s - fwid, s, c0 - 1, c1 + 1, 0, z0 + h + fwid, mat)
        box(group, e, e + fwid, c0 - 1, c1 + 1, 0, z0 + h + fwid, mat)
        box(group, s - fwid, e + fwid, c0 - 1, c1 + 1, z0 + h, z0 + h + fwid, mat)
    else:
        box(group, c0 - 1, c1 + 1, s - fwid, s, 0, z0 + h + fwid, mat)
        box(group, c0 - 1, c1 + 1, e, e + fwid, 0, z0 + h + fwid, mat)
        box(group, c0 - 1, c1 + 1, s - fwid, e + fwid, z0 + h, z0 + h + fwid, mat)


# ==========================================================================
# 1. STRUCTURE  (圖一)
# ==========================================================================
# Exterior RC wall (15 cm): outer face 32.5 from column outer line, so the
# interior face sits at 47.5 -> interior clear zone x 47.5..1132.5, y 47.5..1042.5
EW0, EW1 = 32.5, 47.5          # west wall x-range / south wall y-range
EE0, EE1 = 1132.5, 1147.5      # east wall x-range
EN0, EN1 = 1042.5, 1057.5      # north wall y-range
IN_X0, IN_X1, IN_Y0, IN_Y1 = EW1, EE0, EW1, EN0

# Columns 80x80
COLS = [(0, 0), (420, 0), (1100, 0),
        (0, 460), (420, 460), (1100, 460),
        (0, 1010), (420, 1010), (1100, 1010)]
for (cx, cy) in COLS:
    box("Structure_Columns", cx, cx + 80, cy, cy + 80, 0, WALL_H, "column")

# Window / door heights from the schedule (門窗表)
W1 = (60, 240)    # 60 sill + 40 fixed + 140 sash
W2 = (100, 240)
W3 = (100, 240)
W4 = (100, 240)
DW = (10, 240)
D1 = (0, 220)
D2 = (10, 220)

# North wall: W1 x180-320, W3 x555-625, W1 x810-950
wall("Structure_ExteriorWalls", "x", EN0, EN1, 80, 420,
     [(180, 320, *W1)])
wall("Structure_ExteriorWalls", "x", EN0, EN1, 500, 1100,
     [(555, 625, *W3), (810, 950, *W1)])
window("Windows", "x", EN0, EN1, 180, 320, *W1, panes=2, fixed_bottom=40, sliding=True)
window("Windows", "x", EN0, EN1, 555, 625, *W3, panes=1)
window("Windows", "x", EN0, EN1, 810, 950, *W1, panes=2, fixed_bottom=40, sliding=True)

# South wall: D1 x515-635 (entrance)
wall("Structure_ExteriorWalls", "x", EW0, EW1, 80, 420)
wall("Structure_ExteriorWalls", "x", EW0, EW1, 500, 1100, [(515, 635, *D1)])

# West wall: DW2 y770-930, W2 y320-460, D2 y140-240
wall("Structure_ExteriorWalls", "y", EW0, EW1, 540, 1010, [(770, 930, *DW)])
wall("Structure_ExteriorWalls", "y", EW0, EW1, 80, 460, [(140, 240, *D2), (320, 460, *W2)])
window("Windows", "y", EW0, EW1, 770, 930, *DW, panes=2, sliding=True)
window("Windows", "y", EW0, EW1, 320, 460, *W2, panes=2, sliding=True)

# East wall: DW2 y770-930, W4 y598-668, DW1 y110-430
wall("Structure_ExteriorWalls", "y", EE0, EE1, 540, 1010, [(598, 668, *W4), (770, 930, *DW)])
wall("Structure_ExteriorWalls", "y", EE0, EE1, 80, 460, [(110, 430, *DW)])
window("Windows", "y", EE0, EE1, 770, 930, *DW, panes=2, sliding=True)
window("Windows", "y", EE0, EE1, 598, 668, *W4, panes=1)
window("Windows", "y", EE0, EE1, 110, 430, *DW, panes=3, sliding=True)

# Entrance door D1 (120 wide, mother-and-child leaf shown as single), opens inward
door("Doors", "x", EW0, EW1, 515, 635, hinge="s", swing=+1, h=220, mat="entry_door", angle=80)
# D2 kitchen -> service balcony, opens outward to balcony
door("Doors", "y", EW0, EW1, 140, 240, hinge="s", swing=-1, h=210, z0=10, angle=95)

# Pipe shafts (1/2B brick, 12 cm)
box("Structure_Shafts", 500, 545, 982, EN0, 0, WALL_H, "shaft")      # N (beside W3)
box("Structure_Shafts", IN_X0, 80, 80, 172.5, 0, WALL_H, "shaft")    # SW (kitchen)
box("Structure_Shafts", 1060, IN_X1, 540, 598, 0, WALL_H, "shaft")   # E (daughter room)

# --------------------------------------------------------------------------
# Balconies (parapet 12 cm, h 110 cm, depth 105 cm from wall face)
# --------------------------------------------------------------------------
PAR_H = 110.0
BAL_Z = -5.0  # balcony slab 5 cm lower than indoor floor


def balcony(name, xo, xi, y0, y1, west):
    """xo = outer parapet face, xi = building wall outer face."""
    g = "Balcony_" + name
    if west:
        floor_quad(g, xo, xi, y0, y1, BAL_Z, "balc_tile", 60)
        box(g, xo, xo + 12, y0, y1, BAL_Z - 15, PAR_H, "parapet")
        box(g, xo, xi, y0, y0 + 12, BAL_Z - 15, PAR_H, "parapet")
        box(g, xo, xi, y1 - 12, y1, BAL_Z - 15, PAR_H, "parapet")
        box(g, xo, xi, y0, y1, BAL_Z - 15, BAL_Z - 0.2, "parapet")
    else:
        floor_quad(g, xi, xo, y0, y1, BAL_Z, "balc_tile", 60)
        box(g, xo - 12, xo, y0, y1, BAL_Z - 15, PAR_H, "parapet")
        box(g, xi, xo, y0, y0 + 12, BAL_Z - 15, PAR_H, "parapet")
        box(g, xi, xo, y1 - 12, y1, BAL_Z - 15, PAR_H, "parapet")
        box(g, xi, xo, y0, y1, BAL_Z - 15, BAL_Z - 0.2, "parapet")


balcony("NW_Master", -72.5, 0, 695, 1010, west=True)
balcony("SW_Service", -72.5, 0, 80, 460, west=True)
balcony("NE_Study", 1252.5, 1180, 695, 1010, west=False)
balcony("SE_Living", 1252.5, 1180, 80, 460, west=False)
# floor strip between column line and wall outer face (x 0..32.5 / 1147.5..1180)
for (y0, y1) in [(695, 1010), (80, 460)]:
    floor_quad("Balcony_Strips", 0, EW0, y0, y1, BAL_Z, "balc_tile", 60)
    floor_quad("Balcony_Strips", EE1, 1180, y0, y1, BAL_Z, "balc_tile", 60)

# ==========================================================================
# 2. FLOORS
# ==========================================================================
floor_quad("Floor_Oak", IN_X0, IN_X1, IN_Y0, IN_Y1, 0.0, "oak", 120)
# Raised tile finishes (wet areas) laid 3 mm above oak
floor_quad("Floor_Tile_MasterBath", 359, 545, 797, IN_Y1, 0.3, "tile", 60)
floor_quad("Floor_Tile_PublicBath", 557, 709, 797, IN_Y1, 0.3, "tile", 60)
floor_quad("Floor_Tile_Kitchen", IN_X0, 488, IN_Y0, 235, 0.3, "tile", 60)
floor_quad("Floor_Tile_Entry", 500, 640, IN_Y0, 200, 0.3, "tile", 60)

# ==========================================================================
# 3. INTERIOR PARTITIONS (砌1/2B磚牆 12 cm)  — layout from 圖二
# ==========================================================================
P = "Partitions"
DOOR_H = (0, 210)
# master bedroom / master bath
wall(P, "y", 347, 359, 785, IN_Y1)
# master bath + public bath + lobby north wall (y 785..797)
wall(P, "x", 785, 797, 347, 827, [(365, 445, *DOOR_H), (565, 640, *DOOR_H)])
# master bath / public bath
wall(P, "y", 545, 557, 797, 982)
# public bath / study
wall(P, "y", 709, 721, 797, IN_Y1)
# study west wall (from lobby) with study door
wall(P, "y", 815, 827, 695, 785, [(700, 782, *DOOR_H)])
# master suite / hallway (vestibule east wall) with master door
wall(P, "y", 488, 500, 695, 785, [(700, 782, *DOOR_H)])
# master bedroom south wall (to dressing & piano) — open walk-in to dressing
wall(P, "x", 683, 695, IN_X0, 500, [(180, 280, *DOOR_H)])
# dressing / piano partition
wall(P, "y", 293, 305, 540, 683)
# dressing & piano south wall on column line (dining feature wall 主牆)
wall(P, "x", 528, 540, 80, 420)
# piano room east wall – wide opening to the hallway (flexible shared space)
wall(P, "y", 488, 500, 540, 683, [(555, 670, 0, 230)])
# storage + daughter north wall, study south wall (y 683..695)
wall(P, "x", 683, 695, 590, IN_X1, [(610, 690, *DOOR_H), (730, 812, *DOOR_H)])
# storage west wall (hallway side)
wall(P, "y", 590, 602, 467, 683)
# storage / daughter
wall(P, "y", 709, 721, 467, 683)
# TV wall: storage+daughter south wall facing living room
wall(P, "x", 455, 467, 590, 1100)
# dining / kitchen
wall(P, "x", 235, 247, IN_X0, 500)
# kitchen east wall with kitchen door
wall(P, "y", 488, 500, IN_Y0, 247, [(150, 232, *DOOR_H)])

D = "Doors"
door(D, "y", 488, 500, 700, 782, hinge="e", swing=-1)          # master bedroom (opens into vestibule)
door(D, "x", 785, 797, 365, 445, hinge="s", swing=+1, angle=85)  # master bath
door(D, "x", 785, 797, 565, 640, hinge="s", swing=+1, angle=85)  # public bath
door(D, "y", 815, 827, 700, 782, hinge="s", swing=+1)          # study
door(D, "x", 683, 695, 610, 690, hinge="s", swing=-1, angle=85)  # storage
door(D, "x", 683, 695, 730, 812, hinge="e", swing=-1)          # daughter
door(D, "y", 488, 500, 150, 232, hinge="e", swing=-1)          # kitchen

# Piano room sliding glass panel (parked against wall)
box("Doors", 486, 487.5, 555, 615, 0, 230, "glass")
box("Doors", 485, 489, 552, 618, 228, 232, "frame")

# ==========================================================================
# 4. FURNITURE
# ==========================================================================

def sofa(g, x0, x1, y0, y1, facing, seats, mat="fabric_g", arm=18, seat_h=42, back_h=82):
    """Rectangular sofa; facing = 'N','S','E','W' (direction the sitter looks)."""
    box(g, x0, x1, y0, y1, 6, 20, "fabric_dk")  # plinth
    # back + arms
    if facing in ("N", "S"):
        by0, by1 = (y0, y0 + 20) if facing == "N" else (y1 - 20, y1)
        box(g, x0, x1, by0, by1, 20, back_h, mat)
        box(g, x0, x0 + arm, y0, y1, 20, 62, mat)
        box(g, x1 - arm, x1, y0, y1, 20, 62, mat)
        sx0, sx1 = x0 + arm, x1 - arm
        cy0, cy1 = (y0 + 20, y1) if facing == "N" else (y0, y1 - 20)
        sw = (sx1 - sx0) / seats
        for i in range(seats):
            box(g, sx0 + i * sw + 0.5, sx0 + (i + 1) * sw - 0.5, cy0, cy1 - 2, 20, seat_h, mat)
    else:
        bx0, bx1 = (x0, x0 + 20) if facing == "E" else (x1 - 20, x1)
        box(g, bx0, bx1, y0, y1, 20, back_h, mat)
        box(g, x0, x1, y0, y0 + arm, 20, 62, mat)
        box(g, x0, x1, y1 - arm, y1, 20, 62, mat)
        sy0, sy1 = y0 + arm, y1 - arm
        cx0, cx1 = (x0 + 20, x1) if facing == "E" else (x0, x1 - 20)
        sw = (sy1 - sy0) / seats
        for i in range(seats):
            box(g, cx0, cx1 - 2, sy0 + i * sw + 0.5, sy0 + (i + 1) * sw - 0.5, 20, seat_h, mat)


def table(g, x0, x1, y0, y1, h, top_mat="oak_furn", leg_mat="walnut", leg=5, top_t=4):
    box(g, x0, x1, y0, y1, h - top_t, h, top_mat)
    for (lx, ly) in [(x0 + 4, y0 + 4), (x1 - 4 - leg, y0 + 4), (x0 + 4, y1 - 4 - leg), (x1 - 4 - leg, y1 - 4 - leg)]:
        box(g, lx, lx + leg, ly, ly + leg, 0, h - top_t, leg_mat)


def chair(g, cx, cy, facing, mat="oak_furn", seat="fabric_b"):
    s = 44
    x0, x1, y0, y1 = cx - s / 2, cx + s / 2, cy - s / 2, cy + s / 2
    for (lx, ly) in [(x0 + 2, y0 + 2), (x1 - 5, y0 + 2), (x0 + 2, y1 - 5), (x1 - 5, y1 - 5)]:
        box(g, lx, lx + 3, ly, ly + 3, 0, 43, mat)
    box(g, x0, x1, y0, y1, 43, 47, seat)
    if facing == "E":
        box(g, x0, x0 + 3, y0, y1, 47, 85, mat)
    elif facing == "W":
        box(g, x1 - 3, x1, y0, y1, 47, 85, mat)
    elif facing == "N":
        box(g, x0, x1, y0, y0 + 3, 47, 85, mat)
    else:
        box(g, x0, x1, y1 - 3, y1, 47, 85, mat)


def bed(g, x0, x1, y0, y1, head, frame="oak_furn"):
    """head: side where headboard is ('E','W','N','S')."""
    box(g, x0, x1, y0, y1, 8, 30, frame)
    box(g, x0 + 2, x1 - 2, y0 + 2, y1 - 2, 30, 52, "linen")
    # duvet covering foot 2/3, pillows at head
    if head in ("E", "W"):
        L = x1 - x0
        hb = (x1, x1 + 6) if head == "E" else (x0 - 6, x0)
        box(g, hb[0], hb[1], y0 - 4, y1 + 4, 0, 105, frame)
        if head == "E":
            box(g, x0 - 1, x0 + L * 0.68, y0 - 1, y1 + 1, 40, 56, "fabric_b")
            px0, px1 = x1 - 55, x1 - 8
        else:
            box(g, x1 - L * 0.68, x1 + 1, y0 - 1, y1 + 1, 40, 56, "fabric_b")
            px0, px1 = x0 + 8, x0 + 55
        W = y1 - y0
        n = 2 if W > 120 else 1
        pw = (W - 20) / n
        for i in range(n):
            box(g, px0, px1, y0 + 10 + i * pw + 3, y0 + 10 + (i + 1) * pw - 3, 52, 64, "linen")
    else:
        L = y1 - y0
        hb = (y1, y1 + 6) if head == "N" else (y0 - 6, y0)
        box(g, x0 - 4, x1 + 4, hb[0], hb[1], 0, 105, frame)
        if head == "N":
            box(g, x0 - 1, x1 + 1, y0 - 1, y0 + L * 0.68, 40, 56, "fabric_b")
            py0, py1 = y1 - 55, y1 - 8
        else:
            box(g, x0 - 1, x1 + 1, y1 - L * 0.68, y1 + 1, 40, 56, "fabric_b")
            py0, py1 = y0 + 8, y0 + 55
        W = x1 - x0
        n = 2 if W > 120 else 1
        pw = (W - 20) / n
        for i in range(n):
            box(g, x0 + 10 + i * pw + 3, x0 + 10 + (i + 1) * pw - 3, py0, py1, 52, 64, "linen")


def nightstand(g, x0, x1, y0, y1, lamp=True):
    box(g, x0, x1, y0, y1, 10, 55, "walnut")
    box(g, x0 + 3, x1 - 3, y0 + 3, y1 - 3, 0, 10, "walnut")
    if lamp:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cyl(g, cx, cy, 6, 55, 75, "porcelain")
        cyl(g, cx, cy, 14, 75, 95, "fabric_b")


def wardrobe(g, x0, x1, y0, y1, h=240, mat="white_lac", door_w=50, along="x"):
    box(g, x0, x1, y0, y1, 0, h, mat)
    # door reveals as thin dark grooves on the front face
    if along == "x":
        n = max(1, int(round((x1 - x0) / door_w)))
        dw = (x1 - x0) / n
        front = y1 if y1 > y0 else y0
        for i in range(1, n):
            box(g, x0 + i * dw - 0.3, x0 + i * dw + 0.3, front - 0.1, front + 0.2, 5, h - 5, "frame")
    else:
        n = max(1, int(round((y1 - y0) / door_w)))
        dw = (y1 - y0) / n
        for i in range(1, n):
            box(g, x1 - 0.1, x1 + 0.2, y0 + i * dw - 0.3, y0 + i * dw + 0.3, 5, h - 5, "frame")


def plant(g, cx, cy, h=120, r=16):
    cyl(g, cx, cy, r, 0, 38, "pot", 20)
    m = trimesh.creation.icosphere(subdivisions=2, radius=r * 1.9)
    m.apply_scale((1, 1, h / (r * 3.8)))
    m.apply_translation((cx, cy, 38 + h / 2.2))
    add(g, m, "plant")


def toilet(g, cx, cy, facing):
    """facing: direction the seat faces (away from wall)."""
    # tank against wall, bowl in front
    if facing == "W":
        box(g, cx + 10, cx + 28, cy - 20, cy + 20, 0, 80, "porcelain")
        m = trimesh.creation.cylinder(radius=19, height=40, sections=32)
        m.apply_scale((1.25, 1, 1)); m.apply_translation((cx - 10, cy, 20)); add(g, m, "porcelain")
    elif facing == "E":
        box(g, cx - 28, cx - 10, cy - 20, cy + 20, 0, 80, "porcelain")
        m = trimesh.creation.cylinder(radius=19, height=40, sections=32)
        m.apply_scale((1.25, 1, 1)); m.apply_translation((cx + 10, cy, 20)); add(g, m, "porcelain")
    elif facing == "S":
        box(g, cx - 20, cx + 20, cy + 10, cy + 28, 0, 80, "porcelain")
        m = trimesh.creation.cylinder(radius=19, height=40, sections=32)
        m.apply_scale((1, 1.25, 1)); m.apply_translation((cx, cy - 10, 20)); add(g, m, "porcelain")


def vanity(g, x0, x1, y0, y1, mirror_side):
    box(g, x0, x1, y0, y1, 30, 80, "oak_furn")       # floating cabinet
    box(g, x0, x1, y0, y1, 80, 84, "stone")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    m = trimesh.creation.cylinder(radius=17, height=12, sections=32)
    m.apply_translation((cx, cy, 90)); add(g, m, "porcelain")
    if mirror_side == "E":
        box(g, x1 - 1.5, x1, y0 + 5, y1 - 5, 110, 190, "glass")
        cyl(g, x1 - 10, cy, 1.5, 84, 104, "steel", 12)
    elif mirror_side == "W":
        box(g, x0, x0 + 1.5, y0 + 5, y1 - 5, 110, 190, "glass")
        cyl(g, x0 + 10, cy, 1.5, 84, 104, "steel", 12)


def shower(g, x0, x1, y0, y1, glass_sides):
    box(g, x0, x1, y0, y1, 0.3, 2.5, "stone")   # tray
    for side in glass_sides:
        if side == "S":
            box(g, x0, x1, y0, y0 + 1, 2.5, 200, "glass")
        elif side == "W":
            box(g, x0, x0 + 1, y0, y1, 2.5, 200, "glass")
        elif side == "N":
            box(g, x0, x1, y1 - 1, y1, 2.5, 200, "glass")
    # shower head + bar
    cyl(g, (x0 + x1) / 2, y1 - 6, 1.2, 90, 200, "steel", 12)
    cyl(g, (x0 + x1) / 2, y1 - 14, 10, 196, 198, "steel", 24)


def bathtub(g, x0, x1, y0, y1):
    h = 55
    t = 8
    box(g, x0, x1, y0, y1, 0, 6, "porcelain")
    box(g, x0, x1, y0, y0 + t, 0, h, "porcelain")
    box(g, x0, x1, y1 - t, y1, 0, h, "porcelain")
    box(g, x0, x0 + t, y0, y1, 0, h, "porcelain")
    box(g, x1 - t, x1, y0, y1, 0, h, "porcelain")
    box(g, x0 + t, x1 - t, y0 + t, y1 - t, 6, 20, "glass")  # water hint


# ---- 玄關 Entrance: shoe cabinet --------------------------------------------
g = "Furn_Entrance"
wardrobe(g, 643, 685, IN_Y0, 287, h=230, along="y", door_w=45)
box(g, 641, 643, IN_Y0 + 4, 283, 95, 125, "walnut")  # open niche shelf hint
box(g, 520, 600, 60, 62, 0, 0.8, "rug")             # door mat

# ---- 客廳 Living room --------------------------------------------------------
g = "Furn_Living"
box(g, 726, 1059, 85, 340, 0.2, 1.2, "rug")
sofa(g, 798, 1094, IN_Y0 + 2, 140, "N", 3, "fabric_g")          # 3-seater on south wall
sofa(g, 691, 780, 150, 287, "E", 1, "fabric_g")                 # side armchair west
sofa(g, 1005, 1094, 150, 287, "W", 1, "fabric_g")               # side armchair east
table(g, 830, 960, 190, 275, 40, top_mat="oak_furn", leg_mat="walnut")
box(g, 698, 768, IN_Y0 + 4, 135, 0, 55, "walnut")               # side table
cyl(g, 733, 95, 7, 55, 75, "porcelain"); cyl(g, 733, 95, 16, 75, 98, "fabric_b")
# TV console + TV (SP) on TV wall
box(g, 690, 1000, 415, 455, 10, 48, "white_lac")
box(g, 690, 1000, 415, 455, 0, 10, "walnut")
box(g, 790, 950, 451, 454, 95, 185, "black")                    # 75" TV
box(g, 788, 804, 425, 440, 48, 135, "black")                    # speakers SP
box(g, 936, 952, 425, 440, 48, 135, "black")
# display cabinet (展示櫃)
box(g, 1010, 1098, 412, 455, 0, 220, "walnut")
box(g, 1013, 1095, 411.5, 412.5, 15, 215, "glass")
for z in (70, 120, 170):
    box(g, 1013, 1095, 414, 452, z, z + 2, "oak_furn")
plant(g, 1112, 110, h=130)

# ---- 餐廳 Dining -------------------------------------------------------------
g = "Furn_Dining"
table(g, 215, 305, 345, 525, 75)
for cy_ in (375, 435, 495):
    chair(g, 180, cy_, "E")
    chair(g, 340, cy_, "W")
box(g, 120, 400, 520, 528, 0, 280, "oak_furn")                  # feature wall panel (主牆)
cyl(g, 260, 435, 0.5, 160, 280, "frame", 8)                     # pendant
cyl(g, 260, 435, 22, 150, 162, "black", 32)
box(g, 440, 488, 345, 455, 0, 210, "white_lac")                 # tall storage / pantry cabinet
box(g, IN_X0, 90, 260, 520, 0, 80, "white_lac")                 # sideboard under window W2
box(g, IN_X0, 90, 260, 520, 80, 82, "stone")

# ---- 廚房 Kitchen -------------------------------------------------------------
g = "Furn_Kitchen"
KX0, KX1 = 80, 478
box(g, KX0, KX1, IN_Y0, IN_Y0 + 60, 10, 86, "white_lac")       # base cabinets
box(g, KX0, KX1, IN_Y0 + 5, IN_Y0 + 55, 0, 10, "fabric_dk")     # toe kick
box(g, KX0, 352, IN_Y0, IN_Y0 + 62, 86, 90, "stone")            # counter top
box(g, 100, 180, IN_Y0 + 8, IN_Y0 + 52, 90, 91, "black")        # hob
for (bx, by) in [(120, 75), (160, 75), (120, 90), (160, 90)]:
    cyl(g, bx, by, 8, 91, 91.5, "frame", 20)
box(g, 250, 330, IN_Y0 + 10, IN_Y0 + 50, 82, 90.2, "steel")     # sink
cyl(g, 290, IN_Y0 + 6, 1.5, 90, 120, "steel", 12)
box(g, 352, 422, IN_Y0, IN_Y0 + 68, 0, 185, "steel")            # fridge (REF.)
box(g, 422, KX1, IN_Y0, IN_Y0 + 60, 0, 220, "white_lac")        # tall cabinet
box(g, KX0, 352, IN_Y0, IN_Y0 + 35, 150, 220, "white_lac")      # wall cabinets
box(g, 100, 180, IN_Y0, IN_Y0 + 45, 140, 150, "steel")          # range hood
# kitchen island/breakfast counter is not in plan — keep it open

# ---- 主臥房 Master bedroom ----------------------------------------------------
g = "Furn_Master"
bed(g, 145, 347, 822, 1002, head="E")                           # 180 x 200 double bed
nightstand(g, 300, 345, 1005, 1045)
nightstand(g, 300, 345, 777, 817)
box(g, 135, 300, 760, 1015, 0.2, 1.2, "rug")
# lounge chair + side table by the balcony door (沙發)
sofa(g, 58, 128, 705, 775, "E", 1, "fabric_b", arm=12, back_h=78)
cyl(g, 155, 730, 18, 0, 50, "walnut")
plant(g, 70, 1015, h=110, r=14)
# vestibule bench / low cabinet
box(g, 362, 400, 700, 780, 0, 45, "oak_furn")

# ---- 更衣室 Dressing room (衣櫃) ----------------------------------------------
g = "Furn_Dressing"
wardrobe(g, 80, 293, 540, 600, h=240, door_w=53, along="x")
box(g, IN_X0, 80, 540, 683, 0, 240, "white_lac")                # end cabinet over column corner
box(g, 110, 160, 630, 670, 0, 75, "white_lac")                  # vanity table
box(g, 110, 160, 668, 670, 90, 170, "glass")
cyl(g, 135, 610, 16, 0, 45, "fabric_b")                         # stool

# ---- 練琴空間 Piano room -------------------------------------------------------
g = "Furn_Piano"
PX0, PX1, PY0 = 325, 475, 540
box(g, PX0, PX1, PY0, PY0 + 58, 0, 125, "black")                # upright piano body
box(g, PX0 + 4, PX1 - 4, PY0 + 58, PY0 + 70, 70, 76, "porcelain")  # keys
box(g, PX0 + 4, PX1 - 4, PY0 + 64, PY0 + 70, 76, 77, "black")
box(g, PX0, PX0 + 4, PY0 + 58, PY0 + 70, 0, 80, "black")
box(g, PX1 - 4, PX1, PY0 + 58, PY0 + 70, 0, 80, "black")
box(g, 365, 435, 618, 653, 0, 48, "black")                      # bench
box(g, 310, 345, 650, 680, 0, 100, "walnut")                    # score shelf
plant(g, 465, 660, h=100, r=12)

# ---- 主臥衛浴 Master bath (shower + bathtub) -----------------------------------
g = "Furn_MasterBath"
bathtub(g, 359, 499, 972, IN_Y1)
shower(g, 455, 545, 862, 972, glass_sides=("W", "S"))
toilet(g, 385, 900, "E")
vanity(g, 488, 545, 800, 858, mirror_side="E")

# ---- 公共衛浴 Public bath (3-piece, shower) ------------------------------------
g = "Furn_PublicBath"
shower(g, 557, 709, 952, IN_Y1, glass_sides=("S",))
toilet(g, 685, 905, "W")
vanity(g, 652, 709, 800, 860, mirror_side="E")

# ---- 書房兼客房 Study / guest room ---------------------------------------------
g = "Furn_Study"
# sofa bed along west wall (pull-out guest bed)
sofa(g, 721, 806, 840, 1030, "E", 2, "fabric_b", arm=15)
# desk under north window W1
box(g, 905, 1090, 982, IN_Y1, 72, 76, "oak_furn")
box(g, 907, 912, 984, IN_Y1 - 2, 0, 72, "oak_furn")
box(g, 1083, 1088, 984, IN_Y1 - 2, 0, 72, "oak_furn")
box(g, 960, 1010, 1020, 1040, 76, 110, "black")                 # monitor
chair(g, 997, 955, "N", mat="fabric_dk", seat="fabric_dk")
# bookshelf on east wall
box(g, 1097, IN_X1, 940, 1040, 0, 210, "oak_furn")
for z in (40, 80, 120, 160):
    box(g, 1096, 1098, 945, 1035, z, z + 2, "walnut")
# lounge chair angled in SE corner
rbox(g, 1075, 745, 75, 75, 0, 40, "fabric_g", 45)
rbox(g, 1094, 765, 75, 18, 40, 80, "fabric_g", 45)
box(g, 840, 1060, 840, 960, 0.2, 1.2, "rug")

# ---- 女兒房 Daughter's room ----------------------------------------------------
g = "Furn_Daughter"
bed(g, 958, 1050, 478, 678, head="N")                           # single bed 90 x 200
nightstand(g, 1055, 1100, 638, 678)
wardrobe(g, 721, 815, 467, 527, h=240, door_w=47, along="x")
box(g, 815, 950, 467, 527, 72, 76, "oak_furn")                  # desk (PC)
box(g, 945, 950, 467, 527, 0, 72, "oak_furn")
box(g, 818, 860, 470, 525, 0, 72, "white_lac")                  # drawer pedestal
box(g, 862, 912, 470, 480, 76, 110, "black")                    # monitor
chair(g, 887, 560, "S", mat="fabric_dk", seat="fabric_b")
box(g, 815, 950, 467, 495, 150, 185, "oak_furn")                # wall shelf above desk

# ---- 儲藏室 Storage ------------------------------------------------------------
g = "Furn_Storage"
box(g, 602, 709, 467, 527, 0, 230, "white_lac")                 # full-height shelving
for z in (45, 90, 135, 180):
    box(g, 602, 640, 530, 680, z, z + 2, "oak_furn")            # open shelves on west side
box(g, 602, 640, 530, 680, 0, 2, "oak_furn")

# ---- Balcony appliances ---------------------------------------------------------
g = "Furn_ServiceBalcony"
box(g, -58, -2, 350, 440, BAL_Z, 85, "white_lac")              # laundry sink cabinet
box(g, -50, -10, 365, 425, 80, 86, "steel")
box(g, -60, 0, 262, 322, BAL_Z, 85, "porcelain")               # washing machine (WM)
cyl(g, -30, 292, 16, 86, 87, "glass", 24)
cyl(g, -32, 112, 22, 40, 150, "porcelain")                     # water heater (WH)

# ==========================================================================
# 5. EXPORT
# ==========================================================================
scene = trimesh.Scene()
for gname, parts in GROUPS.items():
    by_mat = {}
    for mesh, mk in parts:
        by_mat.setdefault(mk, []).append(mesh)
    for mk, meshes in by_mat.items():
        if len(meshes) == 1:
            m = meshes[0].copy()
        else:
            textured = isinstance(meshes[0].visual, trimesh.visual.TextureVisuals)
            if textured:
                m = trimesh.util.concatenate(meshes)
            else:
                m = trimesh.util.concatenate([mm.copy() for mm in meshes])
        to_world(m)
        if not isinstance(m.visual, trimesh.visual.TextureVisuals) or m.visual.uv is None:
            m.visual = trimesh.visual.TextureVisuals(material=MAT[mk])
        else:
            m.visual.material = MAT[mk]
        name = f"{gname}__{MAT[mk].name}"
        scene.add_geometry(m, node_name=name, geom_name=name)

out = os.path.join(HERE, "apartment_C201.glb")
scene.export(out)
b = scene.bounds
print("wrote", out, os.path.getsize(out) // 1024, "KB")
print("bounds (m):", np.round(b, 3))
print("nodes:", len(scene.graph.nodes_geometry))
