#!/usr/bin/env python3
"""Builds atlas.png + atlas.json (Aseprite json-hash, read directly by Phaser) + catalog.json
from the Kenney Tiny Town / Tiny City packs (CC0) in sources/. 16 art px per cell, drawn at 1x.

- Buildings are composed from pack tiles into WHOLE footprints (w x h cells): flat-roof city blocks
  (9-slice roof slab + window rows + a ground row with doors) and pitched-roof houses (2 roof rows + wall rows).
- New looks (glass towers, stone civic buildings, dark datacenters) are palette recolours of pack tiles,
  so everything stays inside the packs' own 46-colour palette.
- The few things the packs lack (fountain, statue, tents, stage, solar panels) are drawn here
  with that same palette and the same dark outline colour.

catalog.json: { name: { w, h (cells), kind: building|prop|tree|tile|char|icon, tags: [...],
                        lights: [[x, y, w, h], ...] (window panes, px), smoke: [x, y], fx: [...], label } }
Re-run after editing the CATALOGUE section:  python3 tools/build_atlas.py
"""
import json, os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, ".."); SRC = os.path.join(OUT, "sources")
T = 16
PACK = {
    "t": Image.open(os.path.join(SRC, "kenney-tiny-town/Tilemap/tilemap_packed.png")).convert("RGBA"),
    "c": Image.open(os.path.join(SRC, "kenney-tiny-city/Tilemap/tilemap_packed.png")).convert("RGBA"),
}
def hx(s): s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
OL = hx("3f2631")  # the packs' outline colour

def tile(p, i):
    x, y = (i % 12) * T, (i // 12) * T
    return PACK[p].crop((x, y, x + T, y + T))
def grid(p, rows):
    im = Image.new("RGBA", (len(rows[0]) * T, len(rows) * T))
    for r, row in enumerate(rows):
        for c, i in enumerate(row):
            if i is not None: im.alpha_composite(tile(p, i), (c * T, r * T))
    return im
def recolour(im, mapping):
    m = {hx(a): hx(b) for a, b in mapping.items()}; im = im.copy(); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and (r, g, b) in m: px[x, y] = (*m[(r, g, b)], a)
    return im

GLASS = {"c34b35": "4f749c", "7a3123": "3d5782", "f28462": "638bb6", "e9d4d0": "c0cbdc", "c19c94": "8b9bb4", "97695a": "52607c"}
STONE = {"c34b35": "e9d4d0", "7a3123": "c19c94", "f28462": "fcbc8f", "e9d4d0": "ffffff", "97695a": "c19c94"}
DARK  = {"97695a": "5a6988", "7b4d3e": "4a5773", "c19c94": "8b9bb4", "84c669": "76e4ff"}
SLAB = {"brown": (0, 1, 2, 12, 13, 14, 24, 25, 26), "grey": (6, 7, 8, 18, 19, 20, 30, 31, 32)}
FACADE = {  # upper row: L, mids, window, R ; ground row: L, mid, double door (2), door, R, shopfront (2) or None
    "red":   dict(uL=36, uM=(37, 38, 39), uW=40, uR=41, gL=48, gM=49, gDD=(50, 51), gD=52, gR=53, gS=None),
    "brown": dict(uL=42, uM=(43, 44, 45), uW=46, uR=47, gL=54, gM=55, gDD=None, gD=58, gR=59, gS=(56, 57)),
}
WIN_PANE = (5, 5, 6, 6)  # lit-window rect inside a window tile (same in both packs)

def flat(w, floors, roof="grey", facade="red", roof_rows=2, ground="door", look=None, pattern="all"):
    """Flat-roof city building: 9-slice roof slab, `floors` window rows, then a ground row. Returns (image, lights)."""
    s = SLAB[roof]; f = FACADE[facade]; rows = []
    for r in range(roof_rows):
        a, b, c = (s[0:3] if r == 0 else s[6:9] if r == roof_rows - 1 else s[3:6])
        rows.append([a] + [b] * (w - 2) + [c])
    lights = []
    for fl in range(floors):
        row = [f["uL"]]
        for i in range(w - 2):
            win = pattern == "all" or (pattern == "alt" and i % 2 == 0) or (pattern == "pairs" and i % 3 != 2)
            row.append(f["uW"] if win else f["uM"][(i + fl) % 3])
            if win: lights.append([(i + 1) * T + WIN_PANE[0], (roof_rows + fl) * T + WIN_PANE[1], WIN_PANE[2], WIN_PANE[3]])
        rows.append(row + [f["uR"]])
    inner = [f["gM"]] * (w - 2)
    mid = (w - 2) // 2
    if ground == "door":
        if f["gDD"] and w - 2 >= 4: inner[mid - 1], inner[mid] = f["gDD"]
        elif w - 2 >= 1: inner[min(mid, w - 3)] = f["gD"]
    elif ground == "shop" and f["gS"]:
        for k in range(0, w - 2 - 1, 3): inner[k], inner[k + 1] = f["gS"]
        if w - 2 >= 3: inner[-1] = f["gD"]
    rows.append([f["gL"]] + inner + [f["gR"]])
    im = grid("c", rows)
    if look: im = recolour(im, look)
    return im, lights

ROOF = {"red": dict(L=52, M=53, C=55, R=54, l=64, m=65, g=67, r=66), "blue": dict(L=48, M=49, C=51, R=50, l=60, m=61, g=63, r=62)}
WALL = {"wood": dict(L=72, M=73, A=74, R=75, W=84, D=85, DD=(86, 87)), "stone": dict(L=76, M=77, A=78, R=79, W=88, D=89, DD=(90, 91))}

def pitched(w, walls=1, roof="red", wall="wood", door="door", chimney=False, gable=True):
    """Pitched-roof house: 2 roof rows (gable in the middle, optional chimney) + wall rows, door centred."""
    R, W = ROOF[roof], WALL[wall]; mid = w // 2
    top = [R["L"]] + [R["M"]] * (w - 2) + [R["R"]]
    if chimney and w >= 3: top[-2] = R["C"]
    low = [R["l"]] + [R["m"]] * (w - 2) + [R["r"]]
    if gable and w >= 3 and w % 2 == 1: low[mid] = R["g"]
    rows = [top, low]; lights = []
    for k in range(walls - 1):
        row = [W["L"]] + [W["W"] if i % 2 == 0 else W["M"] for i in range(w - 2)] + [W["R"]]
        for c, t in enumerate(row):
            if t == W["W"]: lights.append([c * T + WIN_PANE[0], (2 + k) * T + WIN_PANE[1], WIN_PANE[2], WIN_PANE[3]])
        rows.append(row)
    g = [W["W"]] + [W["M"] if i % 2 else W["W"] for i in range(w - 2)] + [W["W"]]
    if door == "double" and w >= 4: g[mid - 1], g[mid] = W["DD"]
    elif door == "arch": g[mid] = W["A"]
    else: g[mid] = W["D"]
    if w == 2: g = [W["W"], W["A"] if door == "arch" else W["D"]]
    for c, t in enumerate(g):
        if t == W["W"]: lights.append([c * T + WIN_PANE[0], (1 + walls) * T + WIN_PANE[1], WIN_PANE[2], WIN_PANE[3]])
    rows.append(g)
    return border(grid("t", rows)), lights

def border(im):
    """Tiny Town's wall/window tiles (and the left roof tile) have no outline on their outer edge, so a composed house
    looks sliced off at the sides and bottom: close it with a 1 px border in the packs' outline colour."""
    px = im.load(); W, H = im.size
    for y in range(H):
        for x in (0, W - 1):
            if px[x, y][3]: px[x, y] = (*OL, 255)
    for x in range(W):
        if px[x, H - 1][3]: px[x, H - 1] = (*OL, 255)
    return im

# ---------- things the packs lack: drawn with the pack palette + outline ----------
def canvas(wc, hc): im = Image.new("RGBA", (wc * T, hc * T)); return im, ImageDraw.Draw(im)
def outline(im):
    s = im.load(); o = im.copy(); q = o.load()
    for y in range(im.height):
        for x in range(im.width):
            if s[x, y][3]: continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < im.width and 0 <= ny < im.height and s[nx, ny][3] and s[nx, ny][:3] != OL:
                    q[x, y] = (*OL, 255); break
    return o
def fountain():
    im, d = canvas(5, 4); W, H = im.size
    d.ellipse([2, 18, W - 3, H - 3], fill=hx("8b9bb4"))                 # rim side
    d.ellipse([2, 14, W - 3, H - 8], fill=hx("c0cbdc"))                 # rim top
    d.ellipse([7, 18, W - 8, H - 12], fill=hx("3d5782"))                # water
    d.ellipse([10, 20, W - 11, H - 15], fill=hx("4f749c"))
    for x, y in ((20, 30), (52, 34), (30, 42), (46, 26)): d.point((x, y), fill=hx("76e4ff")); d.point((x + 1, y), fill=hx("c0cbdc"))
    cx = W // 2; d.rectangle([cx - 3, 18, cx + 2, 38], fill=hx("c0cbdc")); d.rectangle([cx + 1, 18, cx + 2, 38], fill=hx("8b9bb4"))
    d.ellipse([cx - 10, 12, cx + 9, 22], fill=hx("c0cbdc")); d.ellipse([cx - 8, 13, cx + 7, 18], fill=hx("4f749c"))
    return outline(im)
def statue():
    im, d = canvas(2, 3); W, H = im.size
    d.rectangle([6, 30, 25, 46], fill=hx("c0cbdc")); d.rectangle([6, 42, 25, 46], fill=hx("8b9bb4")); d.rectangle([22, 30, 25, 46], fill=hx("9daec7"))
    d.rectangle([4, 27, 27, 30], fill=hx("e9d4d0"))
    src = tile("c", 120); bronze = Image.new("RGBA", src.size); p, q = src.load(), bronze.load()
    for y in range(src.height):                         # bronze statue: map every colour by brightness onto a bronze ramp
        for x in range(src.width):
            r, g, b, a = p[x, y]
            if not a: continue
            if (r, g, b) == OL: q[x, y] = (*OL, 255); continue
            lum = (r * 3 + g * 6 + b) / 10
            q[x, y] = (*hx("eaa56c" if lum > 200 else "cf8254" if lum > 150 else "bd6c4a" if lum > 100 else "763b36"), 255)
    im.alpha_composite(bronze, (8, 12))
    return outline(im)
def tent(a="e84537", b="ffffff"):
    im, d = canvas(3, 3); W, H = im.size
    for x in range(3, W - 3):                       # striped roof
        d.line([(x, 8 + abs(x - W // 2) // 3), (x, 26)], fill=hx(a if (x // 4) % 2 == 0 else b))
    d.rectangle([5, 27, W - 6, H - 3], fill=hx("e9d4d0")); d.rectangle([W // 2 - 5, 31, W // 2 + 4, H - 3], fill=hx("3f2631"))
    d.rectangle([3, 25, W - 4, 27], fill=hx(a)); d.line([(W // 2, 2), (W // 2, 8)], fill=hx("3f2631")); d.rectangle([W // 2 + 1, 2, W // 2 + 5, 4], fill=hx("fdbe53"))
    return outline(im)
def booth(a="009adc"):
    im, d = canvas(2, 2); W, H = im.size
    for x in range(2, W - 2): d.line([(x, 3), (x, 10)], fill=hx(a if (x // 4) % 2 == 0 else "ffffff"))
    d.rectangle([4, 11, W - 5, H - 3], fill=hx("97695a")); d.rectangle([4, 11, W - 5, 14], fill=hx("c19c94"))
    d.line([(4, 10), (4, H - 3)], fill=hx("52607c")); d.line([(W - 5, 10), (W - 5, H - 3)], fill=hx("52607c"))
    return outline(im)
def stage():
    im, d = canvas(8, 5); W, H = im.size
    d.rectangle([2, 50, W - 3, H - 2], fill=hx("97695a")); d.rectangle([2, 50, W - 3, 54], fill=hx("c19c94")); d.rectangle([2, H - 6, W - 3, H - 2], fill=hx("7b4d3e"))
    d.rectangle([14, 4, W - 15, 48], fill=hx("262b44")); d.rectangle([17, 7, W - 18, 45], fill=hx("3d5782"))        # big screen (content drawn in code)
    for x in (4, W - 12):                                                                                          # speaker towers
        d.rectangle([x, 18, x + 7, 50], fill=hx("3d212d")); d.ellipse([x + 1, 22, x + 6, 28], fill=hx("52607c")); d.ellipse([x + 1, 33, x + 6, 40], fill=hx("52607c"))
    return outline(im)
def solar():
    im, d = canvas(3, 2); W, H = im.size
    d.rectangle([2, 4, W - 3, H - 7], fill=hx("262b44"))
    for x in range(2, W - 2, 6): d.line([(x, 4), (x, H - 7)], fill=hx("4f749c"))
    for y in range(4, H - 6, 6): d.line([(2, y), (W - 3, y)], fill=hx("4f749c"))
    d.line([(5, H - 6), (5, H - 3)], fill=hx("8b9bb4")); d.line([(W - 6, H - 6), (W - 6, H - 3)], fill=hx("8b9bb4"))
    return outline(im)
def chiller():
    im, d = canvas(2, 2); W, H = im.size
    d.rectangle([3, 7, W - 4, H - 3], fill=hx("8b9bb4")); d.rectangle([3, 7, W - 4, 19], fill=hx("c0cbdc"))
    d.ellipse([9, 8, 22, 18], fill=hx("52607c"))
    return outline(im)
def barrier():
    im, d = canvas(2, 1); W, H = im.size
    d.rectangle([2, 4, W - 3, 9], fill=hx("fdbe53"))
    for x in range(5, W - 3, 7): d.rectangle([x, 4, x + 2, 9], fill=hx("3f2631"))
    d.line([(4, 10), (4, 14)], fill=hx("52607c")); d.line([(W - 5, 10), (W - 5, 14)], fill=hx("52607c"))
    return outline(im)

# ---------- CATALOGUE ----------
CAT = {}; IMG = {}
def add(name, im, kind, tags=(), lights=None, **extra):
    assert kind == "char" or (im.width % T == 0 and im.height % T == 0), name      # people aren't placed on the grid
    IMG[name] = im; CAT[name] = {"w": -(-im.width // T), "h": -(-im.height // T), "kind": kind, "tags": list(tags)}
    if lights: CAT[name]["lights"] = lights
    CAT[name].update({k: v for k, v in extra.items() if v is not None})
def B(name, tags, fn, *a, **k):
    im, lights = fn(*a, **k); add(name, im, "building", tags, lights)

# ground tiles (stamped into chunk ground canvases)
for n, (p, i) in {"grass_0": ("t", 0), "grass_1": ("t", 1), "grass_2": ("t", 2), "pave_0": ("c", 88), "pave_1": ("c", 100),
                  "asphalt": ("c", 19), "asphalt_1": ("c", 35), "stones": ("t", 43), "sprout": ("t", 17)}.items():
    add(n, tile(p, i), "tile")
for k, i in zip(("tl", "t", "tr", "l", "c", "r", "bl", "b", "br"), (12, 13, 14, 24, 25, 26, 36, 37, 38)): add("dirt_" + k, tile("t", i), "tile")
WARM = {"c0cbdc": "e9d4d0", "9daec7": "c19c94", "8b9bb4": "c19c94"}          # plaza paving: the sidewalk tile in warm stone
add("plaza_0", recolour(tile("c", 88), WARM), "tile"); add("plaza_1", recolour(tile("c", 100), WARM), "tile")

# suburbs / old town
for w, walls, roof, wall, ch in ((2, 1, "red", "wood", 0), (2, 1, "blue", "stone", 0), (3, 1, "red", "wood", 1), (3, 1, "blue", "wood", 0),
                                 (3, 1, "red", "stone", 0), (3, 2, "blue", "stone", 1), (4, 1, "red", "wood", 1), (4, 2, "red", "stone", 0),
                                 (5, 1, "blue", "wood", 1), (5, 2, "red", "wood", 0), (4, 1, "blue", "stone", 1)):
    im, li = pitched(w, walls, roof, wall, "double" if w >= 4 else "door", bool(ch))
    add(f"house_{w}x{walls + 2}_{roof}_{wall}", im, "building", ["suburb", "house"], li, smoke=[(w - 2) * T + 8, 3] if ch and w >= 3 else None)
for w, roof in ((3, "red"), (4, "blue"), (3, "blue"), (5, "red")):
    im, li = pitched(w, 1, roof, "wood", "arch", w >= 4); add(f"garage_{w}_{roof}", im, "building", ["startup", "garage"], li, fx=["laptop"])
for w, fac, fl in ((3, "red", 0), (3, "brown", 0), (4, "brown", 0), (4, "red", 1)):
    B(f"shop_{w}_{fac}_{fl}", ["suburb", "shop", "startup"], flat, w, fl, "brown" if fac == "red" else "grey", fac, 2, "shop" if fac == "brown" else "door")
# startup alley
for w, fl in ((4, 0), (5, 0), (5, 1), (6, 1)):
    B(f"cafe_{w}_{fl}", ["startup", "cafe"], flat, w, fl, "grey", "brown", 2, "shop"); CAT[f"cafe_{w}_{fl}"]["fx"] = ["steam", "wifi"]
for w, fl, fac in ((5, 2, "red"), (6, 2, "red"), (6, 3, "red"), (5, 3, "brown")):
    B(f"loft_{w}_{fl}_{fac}", ["startup", "loft"], flat, w, fl, "brown" if fac == "red" else "grey", fac, 2, "door", pattern="pairs")
# downtown
for w, fl, look, roof, rr in ((4, 4, "glass", "grey", 2), (5, 5, "glass", "grey", 2), (6, 6, "glass", "grey", 3), (7, 7, "glass", "grey", 3),
                              (5, 6, "glass", "grey", 2), (4, 5, "red", "brown", 2), (5, 4, "red", "brown", 2), (6, 5, "red", "grey", 2),
                              (5, 5, "stone", "grey", 2), (6, 4, "stone", "brown", 2), (7, 5, "red", "grey", 3), (4, 6, "glass", "grey", 2)):
    B(f"tower_{w}x{fl}_{look}", ["downtown", "tower"], flat, w, fl, roof, "red", rr, "door", {"glass": GLASS, "stone": STONE}.get(look))
B("hotel", ["landmark"], flat, 7, 6, "brown", "red", 2, "door", STONE); CAT["hotel"]["label"] = "Hotel"
B("vc_office", ["downtown", "landmark"], flat, 6, 3, "grey", "red", 2, "door", GLASS); CAT["vc_office"]["label"] = "Sandpile Capital"
# civic / landmarks
B("hype_exchange", ["landmark"], flat, 12, 2, "grey", "red", 3, "door", STONE); CAT["hype_exchange"].update(fx=["ticker"], label="Hype Exchange")
im, li = pitched(9, 2, "blue", "stone", "double", False, True); add("city_hall", im, "building", ["landmark"], li, label="City Hall")
B("museum", ["landmark"], flat, 9, 1, "brown", "red", 3, "door", STONE); CAT["museum"]["label"] = "Museum"
# university
for nm, args in {"uni_hall": (8, 2, "blue", "stone", "double", False, False), "uni_library": (11, 2, "red", "stone", "double", False, True),
                 "uni_lab": (7, 2, "blue", "stone", "double", True, True), "uni_dorm": (5, 2, "red", "wood", "door", True, True)}.items():
    im, li = pitched(*args); add(nm, im, "building", ["university"], li)
CAT["uni_library"]["label"] = "Prompt University"
# convention + tech campus
B("convention_hall", ["convention", "landmark"], flat, 22, 1, "grey", "red", 6, "door", GLASS); CAT["convention_hall"]["label"] = "Convention Centre"
B("convention_annex", ["convention"], flat, 12, 1, "grey", "red", 4, "door", GLASS)
for w, rr in ((10, 3), (12, 3), (8, 2)):
    B(f"datacenter_{w}", ["tech", "datacenter"], flat, w, 0, "grey", "brown", rr, "door", DARK); CAT[f"datacenter_{w}"]["fx"] = ["fans", "leds"]
B("tech_office", ["tech"], flat, 6, 2, "grey", "red", 2, "door", GLASS)
# farm
for w, door in ((4, "door"), (5, "arch")):
    im, li = pitched(w, 1, "red", "wood", door, w == 4); add(f"farm_{w}", im, "building", ["farm"], li)
# specials
add("fountain", fountain(), "prop", ["square"], fx=["fountain"])
add("statue", statue(), "prop", ["square"], label="The Founder")
add("kiosk", grid("c", [[0, 2], [56, 57]]), "building", ["kiosk"], fx=["steam"])
# Demo Day pieces: built like the city (Kenney tiles, outlines, palette) but in the festival's own gold/red/white
# identity, so the event ground never looks like ordinary city blocks.
def stripes(im, family, cols, width=4):
    """Recolour the pixels of one colour family into vertical stripes (circus tents, awnings), keeping the shading:
    family = [main, light, lighter...] source colours; cols = list of stripe ramps, each the same length as family."""
    im = im.copy(); px = im.load(); idx = {hx(c): k for k, c in enumerate(family)}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and (r, g, b) in idx: px[x, y] = (*hx(cols[(x // width) % len(cols)][idx[(r, g, b)]]), a)
    return im
ROOF_RED = ["c34b35", "f28462", "fcbc8f"]
RED_W = ["e84537", "ff706d", "fcbc8f"]; WHITE = ["e9d4d0", "ffffff", "ffffff"]; BLUE = ["009adc", "00c6f4", "76e4ff"]; GOLD = ["e38628", "fdbe53", "f7c282"]
def pennant(im, col):
    d = ImageDraw.Draw(im); W = im.width; d.line([(W // 2, 0), (W // 2, 4)], fill=hx("3f2631")); d.polygon([(W // 2 + 1, 0), (W // 2 + 5, 1), (W // 2 + 1, 3)], fill=hx(col)); return im
stage_im = grid("c", [[None, None, 6, 7, 7, 8, None, None], [None, None, 18, 19, 19, 20, None, None], [None, None, 30, 31, 31, 32, None, None],
                      [0, 1, 1, 1, 1, 1, 1, 2], [24, 25, 25, 25, 25, 25, 25, 26]])
plat = stage_im.crop((0, 48, 128, 80)); plat = recolour(plat, {"e9d4d0": "fdbe53", "c19c94": "e38628"}); stage_im.paste(plat, (0, 48))   # gold-trimmed platform
add("stage", stage_im, "prop", ["demoday"], fx=["screen"])
for nm, cols, flag in (("tent_red", [RED_W, WHITE], "fdbe53"), ("tent_blue", [BLUE, WHITE], "e84537"), ("tent_gold", [GOLD, WHITE], "009adc")):
    im = border(grid("t", [[52, 53, 54], [64, 67, 66], [72, 74, 75]]))   # roof + plain wall with the open arch (no windows)
    top = Image.new("RGBA", (im.width, im.height + 6)); top.alpha_composite(stripes(im, ROOF_RED, cols), (0, 6)); top = pennant(top, flag)
    add(nm, top.crop((0, 6 - 6, im.width, im.height + 6)).resize((im.width, im.height + 6)) if False else Image.new("RGBA", (im.width, im.height)), "prop", ["demoday"])
    IMG[nm] = stripes(im, ROOF_RED, cols); pennant(IMG[nm], flag)
for nm, cols in (("booth_red", [RED_W, WHITE]), ("booth_blue", [BLUE, WHITE]), ("booth_gold", [GOLD, WHITE])):
    add(nm, stripes(grid("c", [[0, 2], [56, 57]]), ["84c669", "52607c"], [[c[0], c[0]] if c is not WHITE else ["ffffff", "c0cbdc"] for c in cols], 3), "prop", ["demoday"])
add("barrier", recolour(grid("t", [[80, 81, 82]]), {"bd6c4a": "fdbe53", "eaa56c": "ffffff", "763b36": "e38628"}), "prop", ["demoday"])
def gate():
    """The DEMO DAY entrance arch: two wooden posts and a red banner with gold trim (text drawn in code)."""
    im, d = canvas(5, 3); W, H = im.size
    for x in (4, W - 10):
        d.rectangle([x, 8, x + 5, H - 2], fill=hx("97695a")); d.rectangle([x + 4, 8, x + 5, H - 2], fill=hx("7b4d3e")); d.rectangle([x - 1, H - 4, x + 6, H - 2], fill=hx("7b4d3e"))
    d.rectangle([1, 4, W - 2, 17], fill=hx("e84537")); d.rectangle([1, 4, W - 2, 5], fill=hx("fdbe53")); d.rectangle([1, 16, W - 2, 17], fill=hx("fdbe53"))
    for x in range(4, W - 4, 8): d.polygon([(x, 18), (x + 4, 18), (x + 2, 21)], fill=hx("c34b35"))
    return outline(im)
add("fest_gate", gate(), "prop", ["demoday"])
# G-greenways venues and streets
def pitch_stage():
    im, d = canvas(6, 4); W, H = im.size
    d.rectangle([3, 4, W - 4, 36], fill=hx("7b4d3e")); d.rectangle([6, 7, W - 7, 33], fill=hx("e9d4d0"))       # painted backdrop board
    d.rectangle([6, 7, W - 7, 12], fill=hx("cf8254")); d.rectangle([6, 28, W - 7, 33], fill=hx("c19c94"))
    for x in range(9, W - 9, 6): d.point((x, 9), fill=hx("fdbe53")); d.point((x + 1, 9), fill=hx("fec99c"))
    d.rectangle([30, 16, W - 31, 24], fill=hx("c34b35")); d.rectangle([33, 18, W - 34, 22], fill=hx("e84537"))   # a painted star badge
    d.rectangle([1, 37, W - 2, H - 3], fill=hx("97695a")); d.rectangle([1, 37, W - 2, 40], fill=hx("c19c94"))
    for x in range(1, W - 2, 8): d.line([(x, 41), (x, H - 3)], fill=hx("7b4d3e"))
    d.rectangle([1, H - 5, W - 2, H - 3], fill=hx("763b36"))
    cx = W // 2; d.rectangle([cx - 5, 28, cx + 4, 44], fill=hx("bd6c4a")); d.rectangle([cx - 6, 27, cx + 5, 29], fill=hx("eaa56c"))   # lectern
    d.line([(cx + 2, 20), (cx + 2, 27)], fill=hx("52607c")); d.rectangle([cx + 1, 18, cx + 3, 20], fill=hx("3f2631"))
    return outline(im)
def job_board():
    im, d = canvas(3, 3); W, H = im.size
    for x in (5, W - 9): d.rectangle([x, 8, x + 3, H - 2], fill=hx("97695a")); d.line([(x + 3, 8), (x + 3, H - 2)], fill=hx("7b4d3e"))
    d.polygon([(2, 9), (W // 2, 2), (W - 3, 9)], fill=hx("7a3123")); d.line([(2, 9), (W - 3, 9)], fill=hx("c34b35"))
    d.rectangle([4, 11, W - 5, 33], fill=hx("7b4d3e")); d.rectangle([6, 13, W - 7, 31], fill=hx("bd6c4a"))
    for x, y, w, h, c in ((8, 15, 9, 7, "e9d4d0"), (19, 14, 8, 9, "fdbe53"), (29, 15, 10, 7, "c0cbdc"), (9, 24, 10, 6, "fec99c"), (22, 24, 8, 6, "e9d4d0"), (32, 24, 7, 6, "84c669")):
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=hx(c)); d.point((x + w // 2, y), fill=hx("e84537"))
        for k in range(y + 2, y + h - 1, 2): d.line([(x + 1, k), (x + w - 3, k)], fill=hx("8b9bb4"))
    return outline(im)
def bike_rack():
    im, d = canvas(2, 1); W, H = im.size
    for x in (4, 12, 20): d.arc([x, 3, x + 7, 14], 180, 360, fill=hx("8b9bb4")); d.line([(x, 8), (x, 14)], fill=hx("8b9bb4")); d.line([(x + 7, 8), (x + 7, 14)], fill=hx("52607c"))
    for cx in (9, 17): d.ellipse([cx - 4, 8, cx, 12], outline=hx("3f2631")); d.ellipse([cx + 3, 8, cx + 7, 12], outline=hx("3f2631"))
    d.line([(7, 10), (11, 7), (14, 10)], fill=hx("e84537")); d.line([(15, 10), (19, 7), (22, 10)], fill=hx("009adc"))
    return outline(im)
def picnic_table():
    im, d = canvas(2, 2); W, H = im.size
    d.rectangle([3, 6, W - 4, 8], fill=hx("bd6c4a")); d.rectangle([3, 9, W - 4, 9], fill=hx("7b4d3e"))
    d.rectangle([2, 12, W - 3, 19], fill=hx("eaa56c")); d.line([(2, 16), (W - 3, 16)], fill=hx("cf8254")); d.rectangle([2, 20, W - 3, 21], fill=hx("bd6c4a"))
    for x in (5, W - 7): d.rectangle([x, 22, x + 1, 26], fill=hx("7b4d3e"))
    d.rectangle([3, 26, W - 4, 28], fill=hx("bd6c4a")); d.rectangle([3, 29, W - 4, 29], fill=hx("7b4d3e"))
    return outline(im)
def dropoff_sign():
    im, d = canvas(1, 2); W, H = im.size
    d.rectangle([7, 12, 8, H - 2], fill=hx("8b9bb4")); d.rectangle([2, 2, 13, 13], fill=hx("3d5782")); d.rectangle([3, 3, 12, 12], fill=hx("4f749c"))
    d.rectangle([5, 6, 10, 8], fill=hx("ffffff")); d.rectangle([4, 8, 11, 10], fill=hx("ffffff")); d.point((5, 11), fill=hx("ffffff")); d.point((10, 11), fill=hx("ffffff"))
    return outline(im)
def bollard():
    im, d = canvas(1, 1); W, H = im.size
    d.rectangle([6, 6, 9, 14], fill=hx("8b9bb4")); d.rectangle([8, 6, 9, 14], fill=hx("52607c")); d.rectangle([6, 5, 9, 7], fill=hx("fdbe53"))
    return outline(im)
add("pitch_stage", pitch_stage(), "prop", ["venue"]); add("job_board", job_board(), "prop", ["venue"])
add("bike_rack", bike_rack(), "prop", ["street"]); add("picnic_table", picnic_table(), "prop", ["park"])
add("dropoff_sign", dropoff_sign(), "prop", ["street"]); add("bollard", bollard(), "prop", ["street"])
add("solar", solar(), "prop", ["tech"]); add("chiller", chiller(), "prop", ["tech"], fx=["fan"])
# pack props
for nm, (p, rows) in {
    "food_truck": ("c", [[112, 113], [124, 125]]), "car_grey": ("c", [[110, 111], [122, 123]]),
    "bus_stop": ("c", [[91, 92], [103, 104]]), "bench": ("c", [[93, 94, 95]]), "planter": ("c", [[81, 82, 83]]),
    "lamp": ("c", [[86], [98]]), "lamp_curved": ("c", [[85], [97]]), "power_pole": ("c", [[87], [99]]),
    "hydrant": ("c", [[102]]), "bin": ("c", [[109]]), "stop_sign": ("c", [[84]]), "info_sign": ("c", [[96]]),
    "boulder": ("c", [[118]]), "pot_tree_o": ("c", [[70]]), "pot_tree_g": ("c", [[71]]),
    "chain_fence": ("c", [[126, 127, 128]]), "plank_fence": ("c", [[129, 130, 131]]), "fence_h": ("t", [[80, 81, 82]]),
    "signpost": ("t", [[83]]), "beehive": ("t", [[94]]), "log": ("t", [[106]]),
}.items():
    add(nm, grid(p, rows), "prop")
# Tiny Town's big tree is two tiles (crown 4/3 over trunk half 16/15); 28/27 are complete small pines.
SWAY = {"tree_round": 18, "tree_orange": 18, "pine": 8, "pine_o": 8, "tall_tree": 14, "tall_tree_o": 14}
for nm, (p, rows) in {"tree_round": ("t", [[4], [16]]), "tree_orange": ("t", [[3], [15]]), "bush": ("t", [[5]]), "pine": ("t", [[28]]),
                      "pine_o": ("t", [[27]]), "tall_tree": ("c", [[68], [80]]), "tall_tree_o": ("c", [[67], [79]]),
                      "sprouts": ("t", [[17]]), "mushrooms": ("t", [[29]])}.items():
    # crowns are filled with the grass colour in the packs, so on a lawn they read as hollow outlines: shift that one green
    add(nm, recolour(grid(p, rows), {"84c669": "65a556", "65a556": "479f4a"}), "tree", sway=SWAY.get(nm))
for i, t in enumerate((108, 120, 121)): add(f"char_{i}", tile("c", t), "char")

# ---------- people: Ninja Adventure (CC0) sheets, clothes recoloured into the 5 rank outfits ----------
# Sheet: 4 columns = facing down, up, left, right; rows 0-3 walk, 4 attack, 5 jump, 6 [hurt, arms-up, ...]. 16 x 16 frames.
NA = os.path.join(SRC, "ninja-adventure/Actor/Character")
# per person: shirt colours (light -> dark) and trouser colours (light -> dark), read off the front frame
PEOPLE = [("Boy", ["e3f1f5", "d3a2c0"], ["548789"]), ("Villager3", ["a8a129", "56864c"], ["abc2bc", "8d977f"]),
          ("Woman", ["79b8ce", "548789"], []), ("Villager4", ["e0394c", "8f3e56"], ["abc2bc", "8d977f"])]
OUTFITS = [  # (shirt light, shirt dark, trousers light, trousers dark), all from the Kenney palettes
    ("c0cbdc", "8b9bb4", "3d5782", "262b44"),   # 0 Garage Prompt Bro: grey hoodie, jeans
    ("ffffff", "bd6c4a", "52607c", "3f2631"),   # 1 Seed-Stage Hustler: white tee + brown vest
    ("3d5782", "262b44", "3d5782", "262b44"),   # 2 Buzzword Baron: navy blazer suit
    ("3d212d", "262b44", "52607c", "4a5773"),   # 3 Unicorn Mogul: black turtleneck
    ("fdbe53", "e38628", "fdbe53", "e38628"),   # 4 AGI Overlord: gold suit (+ glow in code)
]
DIRS = ["down", "up", "left", "right"]
KPAL = sorted({px[:3] for im in PACK.values() for px in im.getdata() if px[3]})          # the shared 46-colour palette
def to_palette(im):
    """Snap every colour to the nearest Kenney colour (Ninja Adventure has its own palette; its outline becomes ours)."""
    im = im.copy(); px = im.load(); memo = {}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if not a: continue
            c = (r, g, b)
            if c not in memo: memo[c] = min(KPAL, key=lambda k: (k[0] - r) ** 2 * 3 + (k[1] - g) ** 2 * 4 + (k[2] - b) ** 2 * 2)
            px[x, y] = (*memo[c], 255)
    return im
from people_art import head_box, with_hat   # rank headwear, shared with build_looks.py
for pi, (who, shirt, pants) in enumerate(PEOPLE):
    sheet = Image.open(os.path.join(NA, who, "SpriteSheet.png")).convert("RGBA")
    sheet = recolour(sheet, {"141b1b": "3f2631"})
    for r, (sl, sd, pl, pd) in enumerate(OUTFITS):
        m = {c: (sl, sd)[min(1, i)] for i, c in enumerate(shirt)}; m.update({c: (pl, pd)[min(1, i)] for i, c in enumerate(pants)})
        rs = to_palette(recolour(sheet, m))
        fr = lambda cx, cy: rs.crop((cx * 16, cy * 16, cx * 16 + 16, cy * 16 + 16))
        for d, dn in enumerate(DIRS):
            for k in range(4): add(f"p{pi}_r{r}_{dn}_{k}", fr(d, k), "char")
            add(f"p{pi}_r{r}_jump_{dn}", fr(d, 5), "char")
        add(f"p{pi}_r{r}_cheer", fr(1, 6), "char"); add(f"p{pi}_r{r}_hurt", fr(0, 6), "char")
        for d, dn in enumerate(DIRS):                    # the same frames wearing the rank's headwear (16 x 20, 4 px headroom)
            for k, row in [(0, 0), (1, 1), (2, 2), (3, 3), ("jump", 5)]:
                add(f"q{pi}_r{r}_{dn}_{k}" if k != "jump" else f"q{pi}_r{r}_jump_{dn}", with_hat(fr(d, row), r, dn), "char")
CAT["_people"] = {"w": 1, "h": 1, "kind": "meta", "tags": [], "people": len(PEOPLE), "outfits": len(OUTFITS)}
for nm, (p, i) in {"icon_vc": ("t", 93), "icon_raid": ("t", 95), "icon_talent": ("t", 83)}.items(): add(nm, tile(p, i), "icon")

# ---------- pack (tallest first, shelf) ----------
W = 1024; order = sorted(IMG, key=lambda n: (-IMG[n].height, -IMG[n].width)); x = y = rowh = 0; pos = {}
for n in order:
    im = IMG[n]
    if x + im.width > W: x, y, rowh = 0, y + rowh, 0
    pos[n] = (x, y); x += im.width; rowh = max(rowh, im.height)
H = y + rowh; sheet = Image.new("RGBA", (W, H))
frames = {}
for n in IMG:
    (x, y), im = pos[n], IMG[n]; sheet.alpha_composite(im, (x, y))
    frames[n] = {"frame": {"x": x, "y": y, "w": im.width, "h": im.height}, "rotated": False, "trimmed": False,
                 "spriteSourceSize": {"x": 0, "y": 0, "w": im.width, "h": im.height}, "sourceSize": {"w": im.width, "h": im.height}, "duration": 100}
sheet.save(os.path.join(OUT, "atlas.png"), optimize=True)
json.dump({"frames": frames, "meta": {"app": "build_atlas.py", "image": "atlas.png", "format": "RGBA8888", "size": {"w": W, "h": H}, "scale": "1", "frameTags": []}},
          open(os.path.join(OUT, "atlas.json"), "w"), separators=(",", ":"))
json.dump(CAT, open(os.path.join(OUT, "catalog.json"), "w"), separators=(",", ":"))
if os.path.exists(os.path.join(OUT, "anchors.json")): os.remove(os.path.join(OUT, "anchors.json"))
print(f"atlas {W}x{H}, {len(IMG)} sprites, {os.path.getsize(os.path.join(OUT, 'atlas.png'))} bytes")
if os.environ.get("ATLAS_PREVIEW"):
    bg = Image.new("RGBA", sheet.size, (110, 150, 90, 255)); bg.alpha_composite(sheet); bg.save(os.environ["ATLAS_PREVIEW"])
