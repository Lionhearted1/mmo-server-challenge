#!/usr/bin/env python3
"""Builds the HUD art: ui/icons.png + ui/icons.json (16 x 16 icons and emote bubbles), ui/pad_frame.png (the tablet's
9-slice bezel) and ui/turf_<id>.png (128 x 96 HQ turf cards) + ui/turfs.json (where their idle loops go).
Sources: Ninja Adventure items/emotes (CC0) and Kenney tiles (CC0), everything snapped to the Kenney palette; the few
missing shapes (desk, padlock, badges, arrows, ticker marks, bubble glyphs, GPU LEDs) are drawn here in that palette.
No real product names or logos: GPUs are just "GPU". build_atlas.py imports make_icons() for the in-world emotes."""
import json, os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(HERE, ".."); SRC = os.path.join(ASSETS, "sources")
NA = os.path.join(SRC, "ninja-adventure"); OUT = os.path.join(ASSETS, "ui")
def hx(s): s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
OL = hx("3f2631")
TOWN = Image.open(os.path.join(SRC, "kenney-tiny-town/Tilemap/tilemap_packed.png")).convert("RGBA")
CITY = Image.open(os.path.join(SRC, "kenney-tiny-city/Tilemap/tilemap_packed.png")).convert("RGBA")
KPAL = sorted({p[:3] for im in (TOWN, CITY) for p in im.getdata() if p[3]})
MINI = ImageFont.truetype(os.path.join(SRC, "kenney-fonts/Fonts/Kenney Mini.ttf"), 8)

def tile(pack, i): return pack.crop(((i % 12) * 16, (i // 12) * 16, (i % 12) * 16 + 16, (i // 12) * 16 + 16))
def snap(im):
    im = im.convert("RGBA"); px = im.load(); memo = {}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a < 128: px[x, y] = (0, 0, 0, 0); continue
            c = (r, g, b)
            if c not in memo: memo[c] = min(KPAL, key=lambda k: (k[0] - r) ** 2 * 3 + (k[1] - g) ** 2 * 4 + (k[2] - b) ** 2 * 2)
            px[x, y] = (*memo[c], 255)
    return im
def recolour(im, m):
    m = {hx(a): hx(b) for a, b in m.items()}; im = im.copy(); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and (r, g, b) in m: px[x, y] = (*m[(r, g, b)], a)
    return im
def outline(im):
    s = im.load(); o = im.copy(); q = o.load()
    for y in range(im.height):
        for x in range(im.width):
            if s[x, y][3]: continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < im.width and 0 <= ny < im.height and s[nx, ny][3] and s[nx, ny][:3] != OL: q[x, y] = (*OL, 255); break
    return o
def cell(src=None):
    """A 16 x 16 icon with src centred in it (Ninja item sprites come in several sizes)."""
    im = Image.new("RGBA", (16, 16))
    if src is not None:
        src = src.crop((0, 0, min(src.width, 16), min(src.height, 16))); im.alpha_composite(src, ((16 - src.width) // 2, (16 - src.height) // 2))
    return im
def item(path): return snap(Image.open(os.path.join(NA, "Items", path + ".png")).convert("RGBA"))
def canvas(w=16, h=16): im = Image.new("RGBA", (w, h)); return im, ImageDraw.Draw(im)
def mini(d, xy, text, col): d.text(xy, text, font=MINI, fill=hx(col))

# ---------- drawn shapes ----------
def star(c, hi):
    im, d = canvas(); d.polygon([(8, 1), (10, 6), (15, 6), (11, 9), (13, 14), (8, 11), (3, 14), (5, 9), (1, 6), (6, 6)], fill=hx(c)); d.point((7, 4), fill=hx(hi)); d.point((7, 5), fill=hx(hi)); return outline(im)
# ---------- rank crests (Clash-of-Clans-style leagues): big for UI (fits 16 x 16), small for over heads ----------
SHIELD_BIG = ["..OOOOOOOOO..", ".OAAAAAAAAAO.", "OAABBBBBBBAAO", "OABBBBBBBBBAO", "OABBBBBBBBBAO", "OABBBBBBBBBAO", "OABBBBBBBBBAO",
              "OABBBBBBBBBAO", ".OABBBBBBBAO.", ".OABBBBBBBAO.", "..OABBBBBAO..", "...OABBBAO...", "....OABAO....", ".....OOO....."]
SHIELD_SMALL = [".OOOOOOO.", "OAAAAAAAO", "OABBBBBAO", "OABBBBBAO", "OABBBBBAO", ".OABBBAO.", ".OABBBAO.", "..OABAO..", "...OAO...", "....O...."]
CREST = [  # rim, field, emblem, big 5x5 emblem, small 3x3 emblem
    ("8b9bb4", "52607c", "c0cbdc", [".X.X.", ".XXX.", "..X..", "..X..", "..X.."], ["X.X", ".X.", ".X."]),      # Garage: wrench
    ("eaa56c", "bd6c4a", "84c669", ["X...X", ".X.X.", "..X..", "..X..", ".XXX."], ["X.X", ".X.", ".X."]),      # Seed: sprout
    ("ffffff", "8b9bb4", "009adc", ["...X.", "..X..", ".XXX.", "..X..", ".X..."], [".XX", ".X.", "XX."]),      # Buzzword: bolt
    ("fdbe53", "e38628", "ffffff", ["....X", "...X.", "..XX.", ".XX..", "XX..."], ["..X", ".X.", "X.."]),      # Unicorn: horn
    ("ff706d", "8f3e56", "fdbe53", [".XXX.", "X...X", "X.X.X", "X...X", ".XXX."], ["XXX", "X.X", "XXX"]),      # AGI: eye
]
def crest(rank, big=True):
    rim, field, emb, eb, es = CREST[rank]; shape = SHIELD_BIG if big else SHIELD_SMALL
    W, H = (16, 16) if big else (11, 12); ox, oy = ((W - len(shape[0])) // 2, 2) if big else (1, 2)
    im = Image.new("RGBA", (W, H)); px = im.load(); col = {"O": OL, "A": hx(rim), "B": hx(field)}
    for y, row in enumerate(shape):
        for x, ch in enumerate(row):
            if ch in col: px[ox + x, oy + y] = (*col[ch], 255)
    em = eb if big else es; ex, ey = (ox + 4, oy + 3) if big else (ox + 3, oy + 2)
    for y, row in enumerate(em):
        for x, ch in enumerate(row):
            if ch == "X": px[ex + x, ey + y] = (*hx(emb), 255)
    d = ImageDraw.Draw(im)
    if rank == 3 and big:                                     # little white wings
        for x0, sgn in ((ox - 1, -1), (ox + 13, 1)):
            for k in range(3): d.point((x0 + (0 if sgn < 0 else 0), oy + 3 + k), fill=hx("ffffff"))
    if rank == 4:                                             # crown on top
        cx = ox + (6 if big else 4); y0 = oy - 2
        for dx in (-2, 0, 2): d.point((cx + dx, y0), fill=hx("fdbe53"))
        d.line([(cx - 2, y0 + 1), (cx + 2, y0 + 1)], fill=hx("fdbe53"))
    return outline(im) if rank >= 3 else im
def desk():
    im, d = canvas(); d.rectangle([2, 9, 13, 10], fill=hx("97695a")); d.rectangle([3, 11, 3, 14], fill=hx("7b4d3e")); d.rectangle([12, 11, 12, 14], fill=hx("7b4d3e"))
    d.rectangle([5, 3, 10, 7], fill=hx("262b44")); d.rectangle([6, 4, 9, 6], fill=hx("76e4ff")); d.rectangle([7, 8, 8, 8], fill=hx("52607c")); return outline(im)
def padlock():
    im, d = canvas(); d.rectangle([5, 3, 10, 8], outline=hx("8b9bb4")); d.rectangle([4, 7, 11, 13], fill=hx("fdbe53")); d.rectangle([7, 9, 8, 11], fill=hx("763b36")); return outline(im)
def badge(rank):
    fills = [("8b9bb4", "c0cbdc"), ("bd6c4a", "eaa56c"), ("c0cbdc", "ffffff"), ("e38628", "fdbe53"), ("8f3e56", "ff706d")]
    a, b = fills[rank]; im, d = canvas()
    d.polygon([(3, 2), (12, 2), (12, 9), (8, 13), (7, 13), (3, 9)], fill=hx(a)); d.polygon([(4, 3), (11, 3), (11, 8), (8, 11), (7, 11), (4, 8)], fill=hx(b))
    for k in range(rank + 1): d.point((5 + k * 1 if rank < 4 else 5 + k, 6), fill=hx("3f2631"))
    if rank == 4: d.rectangle([6, 5, 9, 7], fill=hx("fdbe53"))
    return outline(im)
def arrow(up):
    im, d = canvas(); c = "84c669" if up else "e84537"
    pts = [(8, 3), (13, 8), (10, 8), (10, 13), (6, 13), (6, 8), (3, 8)] if up else [(8, 13), (13, 8), (10, 8), (10, 3), (6, 3), (6, 8), (3, 8)]
    d.polygon(pts, fill=hx(c)); return outline(im)
def ticker(letters, bg, fg="ffffff"):
    im, d = canvas(); d.rectangle([1, 1, 14, 14], fill=hx(bg)); d.rectangle([1, 1, 14, 2], fill=hx("ffffff")) if False else None
    w = d.textlength(letters, font=MINI); mini(d, ((16 - w) // 2, 3), letters, fg); return outline(im)
def gpu(gold=False):
    src = item("Resource/BarGold" if gold else "Resource/BarIron"); im = cell(src); d = ImageDraw.Draw(im)
    for x in (5, 8, 11): d.point((x, 9), fill=hx("84c669"))                     # status LEDs: it's a GPU, no label
    return im
def neon():
    im, d = canvas(); d.rectangle([0, 3, 15, 12], fill=hx("262b44")); mini(d, (2, 4), "AGI", "ff706d"); return outline(im)
def megaphone():
    im, d = canvas(); d.polygon([(3, 6), (9, 3), (9, 12), (3, 9)], fill=hx("e84537")); d.rectangle([10, 4, 11, 11], fill=hx("c0cbdc")); d.rectangle([4, 10, 5, 13], fill=hx("52607c")); return outline(im)
def can():
    im, d = canvas(); d.rectangle([5, 3, 10, 13], fill=hx("479f4a")); d.rectangle([5, 3, 10, 4], fill=hx("c0cbdc")); d.rectangle([6, 7, 9, 9], fill=hx("fdbe53")); return outline(im)
def cold_brew():                                                          # iced coffee: clear cup, dark coffee, ice, a straw
    im, d = canvas(); d.polygon([(4, 4), (11, 4), (10, 14), (5, 14)], fill=hx("c0cbdc")); d.polygon([(5, 7), (10, 7), (9, 13), (6, 13)], fill=hx("7b4d3e"))
    d.rectangle([6, 8, 7, 9], fill=hx("e9d4d0")); d.rectangle([8, 10, 9, 11], fill=hx("e9d4d0")); d.rectangle([3, 3, 12, 4], fill=hx("ffffff"))
    d.line([(9, 1), (8, 6)], fill=hx("479f4a")); return outline(im)
def energy_drink():                                                       # Founder Fuel: a tall can with a lightning bolt
    im, d = canvas(); d.rectangle([5, 2, 10, 14], fill=hx("e84537")); d.rectangle([5, 2, 10, 3], fill=hx("c0cbdc")); d.rectangle([5, 13, 10, 14], fill=hx("8b9bb4"))
    d.polygon([(8, 4), (6, 8), (8, 8), (7, 12), (10, 7), (8, 7), (9, 4)], fill=hx("fdbe53")); d.line([(6, 5), (6, 11)], fill=hx("ff706d")); return outline(im)
def angel_check():                                                        # a cheque with a little halo
    im, d = canvas(); d.rectangle([1, 6, 14, 13], fill=hx("e9d4d0")); d.rectangle([1, 6, 14, 7], fill=hx("84c669"))
    d.line([(4, 8), (2, 8), (2, 9), (4, 10), (4, 11), (2, 11)], fill=hx("3e8948")); d.point((3, 7), fill=hx("3e8948")); d.point((3, 12), fill=hx("3e8948")); d.line([(6, 11), (12, 11)], fill=hx("8b9bb4")); d.line([(7, 10), (9, 9), (10, 10)], fill=hx("3d5782"))
    d.ellipse([5, 1, 10, 4], outline=hx("fdbe53")); return outline(im)
def people():
    sh = snap(Image.open(os.path.join(NA, "Actor/Character/Boy/SpriteSheet.png")).convert("RGBA").crop((0, 0, 16, 16))); return sh
# emote bubbles: Ninja's bubble with our glyph inside
BUBBLE_DIR = os.path.join(NA, "Ui/Emote")
def bubble(n): return snap(Image.open(os.path.join(BUBBLE_DIR, f"emote{n}.png")).convert("RGBA"))
def glyph_bubble(draw_fn):
    b = bubble(20); px = b.load(); bg = px[7, 5]                      # blank the "..." then draw a glyph
    for y in range(2, 10):
        for x in range(2, 12):
            if px[x, y][3] and px[x, y][:3] != bg[:3]: px[x, y] = bg
    d = ImageDraw.Draw(b); draw_fn(d); return cell(b)
def g_mic(d): d.rectangle([6, 3, 7, 6], fill=OL); d.point((5, 6), fill=OL); d.point((8, 6), fill=OL); d.rectangle([6, 7, 7, 8], fill=OL)
def g_case(d): d.rectangle([4, 4, 9, 8], fill=hx("97695a")); d.rectangle([6, 3, 7, 3], fill=OL); d.line([(4, 6), (9, 6)], fill=OL)
def g_chart(d): d.line([(3, 8), (5, 6), (7, 7), (10, 3)], fill=hx("479f4a")); d.point((10, 3), fill=hx("479f4a"))

def make_icons():
    I = {}
    I["cash"] = cell(item("Object/MoneyBag")); I["coin"] = cell(item("Treasure/GoldCoin")); I["rp"] = cell(item("Treasure/GoldCup"))
    I["employees"] = people(); I["income"] = arrow(True); I["desks"] = desk(); I["lock"] = padlock()
    I["up"] = arrow(True); I["down"] = arrow(False); I["time"] = cell(item("Object/Hourglass"))
    I["star"] = star("fdbe53", "fcbc8f"); I["star_off"] = star("52607c", "8b9bb4"); I["trophy"] = cell(item("Treasure/GoldCup")); I["skull"] = cell(bubble(26))
    for r in range(5): I[f"rank{r}"] = badge(r); I[f"crest{r}"] = crest(r); I[f"crestS{r}"] = cell(crest(r, False))
    # shop items (generic names only)
    I["hype_thread"] = megaphone(); I["pr_agency"] = cell(recolour(item("Other/Letter"), {})); I["energy_pallet"] = can()
    I["nda_pack"] = cell(item("Object/Scroll")); I["beanbags"] = cell(recolour(item("Object/Bag"), {"bd6c4a": "8f3e56", "eaa56c": "ff706d", "763b36": "3d212d", "cf8254": "8f3e56", "e19a65": "ff706d"}))
    I["gpu_rack"] = gpu(); I["gpu_gold"] = gpu(True); I["hot_desking"] = desk(); I["neon_agi"] = neon(); I["book"] = cell(item("Object/Book"))
    # ticker marks (parody)
    I["t_gpux"] = ticker("GPU", "479f4a"); I["t_hype"] = ticker("HYP", "e84537"); I["t_wrap"] = ticker("WRP", "3d5782")
    # emotes over heads: activity (flags bits 3-4) and short reactions (bits 5-7)
    I["emo_pitch"] = glyph_bubble(g_mic); I["emo_poach"] = glyph_bubble(g_case); I["emo_trade"] = glyph_bubble(g_chart)
    I["emo_chat"] = cell(bubble(20)); I["emo_wow"] = cell(bubble(21)); I["emo_heart"] = cell(bubble(27)); I["emo_star"] = cell(bubble(29)); I["emo_zz"] = cell(bubble(28))
    # CEO expression placeholders for the pitch portrait (P3)
    for k, n in (("confident", 11), ("smug", 18), ("sweating", 15), ("panicking", 3), ("triumphant", 29), ("walked_out", 26)): I["face_" + k] = cell(bubble(n))
    I["cold_brew"] = cold_brew(); I["energy_drink"] = energy_drink(); I["angel_check"] = angel_check()   # consumables (appended: positions above unchanged)
    return I

# ---------- the tablet bezel (9-slice: 48 x 48, corners 16) ----------
def pad_frame():
    im, d = canvas(48, 48)
    d.rounded_rectangle([0, 0, 47, 47], radius=10, fill=hx("3f2631"))
    d.rounded_rectangle([1, 1, 46, 46], radius=9, fill=hx("52607c"))
    d.rounded_rectangle([2, 2, 45, 45], radius=8, fill=hx("262b44"))
    d.line([(10, 2), (37, 2)], fill=hx("8b9bb4"))                                  # top highlight
    d.rectangle([9, 9, 38, 38], fill=hx("3f2631")); d.rectangle([10, 10, 37, 37], fill=hx("262b44"))   # screen inset
    return im

# ---------- HQ turf cards (128 x 96) ----------
PEOPLE = {k: snap(Image.open(os.path.join(NA, f"Actor/Character/{k}/SpriteSheet.png")).convert("RGBA")) for k in ("Boy", "Villager3", "Woman", "Villager4")}
def person(who, col=0, row=0): return PEOPLE[who].crop((col * 16, row * 16, col * 16 + 16, row * 16 + 16))
def box(d, x0, y0, x1, y1, fill, line="3f2631"): d.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], fill=hx(line)); d.rectangle([x0, y0, x1, y1], fill=hx(fill))
def floor(d, y, a, b, step=8):
    d.rectangle([0, y, 127, 95], fill=hx(a))
    for yy in range(y + 4, 96, step): d.line([(0, yy), (127, yy)], fill=hx(b))
def turf_basement():
    im, d = canvas(128, 96); d.rectangle([0, 0, 127, 60], fill=hx("8b9bb4"))
    for y in range(4, 60, 8):
        for x in range((y // 8) % 2 * 8, 128, 16): d.rectangle([x, y, x + 14, y + 6], outline=hx("9daec7"))
    box(d, 10, 6, 40, 16, "638bb6"); d.rectangle([10, 13, 40, 16], fill=hx("84c669"))                 # high window, lawn outside
    floor(d, 60, "52607c", "4a5773")
    box(d, 96, 36, 120, 66, "ffffff"); d.ellipse([101, 42, 115, 56], fill=hx("c0cbdc"), outline=hx("3f2631")); d.ellipse([104, 45, 112, 53], fill=hx("638bb6"))   # washing machine
    box(d, 40, 50, 84, 56, "97695a"); d.rectangle([42, 57, 43, 70], fill=hx("7b4d3e")); d.rectangle([81, 57, 82, 70], fill=hx("7b4d3e"))
    box(d, 56, 42, 68, 49, "262b44"); d.rectangle([57, 43, 67, 48], fill=hx("76e4ff"))                 # laptop
    box(d, 74, 36, 77, 49, "e84537")                                                                    # lava lamp (bubbles in code)
    im.alpha_composite(person("Boy", 1), (54, 58)); im.alpha_composite(cell(recolour(item("Object/Bag"), {"bd6c4a": "8f3e56", "eaa56c": "ff706d"})), (12, 64))
    mini(d, (16, 22), "MOM SAYS", "3f2631"); mini(d, (16, 30), "BE HOME 6", "3f2631")
    return im, [{"type": "lava", "x": 74, "y": 36, "w": 4, "h": 14}, {"type": "glow", "x": 57, "y": 43, "w": 11, "h": 6}]
def turf_cafe():
    im, d = canvas(128, 96); d.rectangle([0, 0, 127, 58], fill=hx("e9d4d0"))
    box(d, 6, 6, 58, 40, "638bb6"); d.rectangle([6, 30, 58, 40], fill=hx("8b9bb4")); d.line([(32, 6), (32, 40)], fill=hx("ffffff"))
    im.alpha_composite(tile(TOWN, 16), (12, 22)); im.alpha_composite(tile(TOWN, 4), (12, 6))
    floor(d, 58, "97695a", "7b4d3e", 6)
    box(d, 70, 30, 124, 50, "7b4d3e"); d.rectangle([70, 30, 124, 33], fill=hx("c19c94"))               # counter
    box(d, 104, 18, 118, 29, "8b9bb4"); d.rectangle([108, 22, 114, 24], fill=hx("262b44"))              # espresso machine
    box(d, 70, 8, 100, 24, "262b44"); mini(d, (72, 9), "OAT LATTE", "fdbe53"); mini(d, (72, 16), "$9.99", "ffffff")
    box(d, 24, 66, 52, 70, "c19c94"); d.rectangle([37, 71, 39, 82], fill=hx("7b4d3e"))                  # round table
    box(d, 30, 59, 39, 65, "262b44"); d.rectangle([31, 60, 38, 64], fill=hx("76e4ff")); box(d, 44, 61, 46, 65, "ffffff")
    im.alpha_composite(person("Villager3", 3), (52, 60))
    return im, [{"type": "steam", "x": 111, "y": 17}, {"type": "steam", "x": 45, "y": 60}, {"type": "glow", "x": 31, "y": 60, "w": 8, "h": 5}]
def turf_cowork():
    im, d = canvas(128, 96)
    for y in range(0, 58, 16):
        for x in range(0, 128, 16): im.alpha_composite(tile(CITY, 37 + (x // 16 + y // 16) % 3), (x, y))       # Kenney brick
    for x in (8, 48, 88): box(d, x, 8, x + 30, 34, "638bb6"); d.line([(x + 15, 8), (x + 15, 34)], fill=hx("ffffff"))
    floor(d, 58, "8b9bb4", "9daec7")
    box(d, 16, 68, 112, 74, "c19c94"); d.rectangle([18, 75, 19, 86], fill=hx("7b4d3e")); d.rectangle([109, 75, 110, 86], fill=hx("7b4d3e"))
    for k, who in enumerate(("Woman", "Boy", "Villager4")):
        im.alpha_composite(person(who, 1), (26 + k * 30, 57)); box(d, 28 + k * 30, 64, 38 + k * 30, 67, "262b44")
    box(d, 40, 40, 88, 50, "262b44"); mini(d, (46, 42), "HUSTLE", "ff706d")
    im.alpha_composite(tile(CITY, 71), (2, 74)); im.alpha_composite(tile(CITY, 71), (110, 74))
    return im, [{"type": "neon", "x": 40, "y": 40, "w": 49, "h": 11}, {"type": "bounce", "x": 2, "y": 58}]
def turf_penthouse():
    im, d = canvas(128, 96); d.rectangle([0, 0, 127, 58], fill=hx("638bb6"))
    for k, (x, w, h) in enumerate(((4, 14, 30), (22, 10, 44), (36, 18, 24), (58, 12, 38), (74, 16, 28), (94, 10, 46), (108, 16, 32))):
        d.rectangle([x, 58 - h, x + w, 58], fill=hx("3d5782"))
        for yy in range(58 - h + 3, 56, 5):
            for xx in range(x + 2, x + w - 1, 4): d.point((xx, yy), fill=hx("c0cbdc"))
    for x in range(0, 128, 32): d.rectangle([x, 0, x + 1, 58], fill=hx("ffffff"))
    floor(d, 58, "e9d4d0", "c19c94", 12)
    box(d, 12, 66, 52, 78, "ffffff"); d.rectangle([12, 62, 52, 66], fill=hx("c0cbdc"))                    # sofa
    box(d, 74, 64, 116, 70, "fdbe53"); d.rectangle([76, 71, 77, 84], fill=hx("e38628")); d.rectangle([113, 71, 114, 84], fill=hx("e38628"))   # gold desk
    im.alpha_composite(person("Boy", 1), (88, 54)); im.alpha_composite(tile(CITY, 70), (58, 70))
    return im, [{"type": "twinkle", "x": 0, "y": 10, "w": 128, "h": 48}]
def turf_volcano():
    im, d = canvas(128, 96); d.rectangle([0, 0, 127, 62], fill=hx("3d212d"))
    for k in range(18): x, y = (k * 37) % 120, (k * 23) % 56; d.line([(x, y), (x + 5, y + 3)], fill=hx("262b44"))
    box(d, 36, 6, 92, 34, "262b44"); d.line([(40, 30), (52, 24), (62, 26), (74, 14), (88, 10)], fill=hx("84c669"), width=1)   # world-domination chart
    for x in (6, 104): box(d, x, 22, x + 16, 60, "4a5773")
    floor(d, 62, "52607c", "3d212d"); d.rectangle([0, 84, 127, 95], fill=hx("e38628")); d.rectangle([0, 84, 127, 85], fill=hx("fdbe53"))   # lava
    box(d, 56, 44, 72, 66, "8f3e56"); d.rectangle([58, 40, 70, 46], fill=hx("e84537"))                     # throne
    p = person("Villager4", 0); im.alpha_composite(recolour(p, {}), (56, 48))
    return im, [{"type": "lava", "x": 0, "y": 84, "w": 128, "h": 12}, {"type": "leds", "x": 8, "y": 26}, {"type": "leds", "x": 106, "y": 26}, {"type": "alarm", "x": 62, "y": 2}]
TURFS = {"basement": turf_basement, "cafe": turf_cafe, "cowork": turf_cowork, "penthouse": turf_penthouse, "volcano": turf_volcano}

def main():
    os.makedirs(OUT, exist_ok=True)
    icons = make_icons(); names = list(icons); cols = 16; W = cols * 16; H = ((len(names) + cols - 1) // cols) * 16
    sheet = Image.new("RGBA", (W, H)); index = {}
    for k, n in enumerate(names):
        x, y = (k % cols) * 16, (k // cols) * 16; sheet.alpha_composite(icons[n], (x, y)); index[n] = [x, y]
    sheet.save(os.path.join(OUT, "icons.png")); json.dump({"size": [W, H], "icons": index}, open(os.path.join(OUT, "icons.json"), "w"), separators=(",", ":"))
    pad_frame().save(os.path.join(OUT, "pad_frame.png"))
    anims = {}
    for k, fn in TURFS.items():
        im, a = fn(); snap(im).save(os.path.join(OUT, f"turf_{k}.png")); anims[k] = a
    json.dump(anims, open(os.path.join(OUT, "turfs.json"), "w"), separators=(",", ":"))
    print(f"icons {len(names)} ({W}x{H}), pad frame, {len(TURFS)} turfs")
if __name__ == "__main__": main()
