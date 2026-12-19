#!/usr/bin/env python3
"""Builds the HQ room art: hq.png + hq.json (Phaser atlas) and hq_catalog.json (rooms, tiles, furniture, starter layouts).
Original drawings in the shared Kenney palette (every colour is checked against KPAL), 1 px #3f2631 outline, light from
the top left. Frames: t_<tile> (16 x 16, windows and doors 16 x 32) and i_<item>_<n> (n = idle frame), i_<item>_back
(drawn behind seated people). Run: python3 tools/build_hq.py (from web/assets)."""
import json, os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(HERE, "..")
T = 16
def hx(s): s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
OL, INK, PLUM, NAVY, SLATE, STEEL_D = hx("3f2631"), hx("262b44"), hx("3d212d"), hx("3d5782"), hx("4a5773"), hx("5a6988")
SKY, BLUE, STEEL, PALE, MIST, WHITE = hx("4f749c"), hx("638bb6"), hx("8b9bb4"), hx("9daec7"), hx("c0cbdc"), hx("ffffff")
CREAM, SAND, WOOD, WOOD_D, WINE = hx("e9d4d0"), hx("c19c94"), hx("97695a"), hx("7b4d3e"), hx("763b36")
BRICK_D, BRICK, RED, CORAL, PINK = hx("7a3123"), hx("c34b35"), hx("e84537"), hx("f28462"), hx("ff706d")
TERRA, TERRA_L, TAN, TAN_L, PEACH, SKIN, APRICOT = hx("bd6c4a"), hx("cf8254"), hx("e19a65"), hx("eaa56c"), hx("f7c282"), hx("fcbc8f"), hx("fec99c")
GOLD, AMBER, GREEN_D, GREEN, GREEN_L, MINT, AZURE = hx("fdbe53"), hx("e38628"), hx("479f4a"), hx("65a556"), hx("84c669"), hx("8bd87d"), hx("009adc")
KPAL = {hx(c) for c in "009adc 00c6f4 262b44 3d212d 3d5782 3f2631 479f4a 4a5773 4f749c 51607d 52607c 5a6988 638bb6 65a556 763b36 76e4ff "
        "773833 7a3123 7b4d3e 84c669 8b9bb4 8bd87d 8c9cb5 97695a 9daec7 bd6c4a be6c49 c0cbdc c19c94 c1ccdd c34b35 cf8254 e19a65 e38628 "
        "e84537 e94334 e9d4d0 eaa56c eba66c f28462 f7c282 fcbc8f fdbe53 fec99c ff706d ffffff".split()}

FRAMES = {}                                    # name -> Image
def new(w, h): im = Image.new("RGBA", (w, h)); return im, ImageDraw.Draw(im)
def R(d, x0, y0, x1, y1, c): d.rectangle((x0, y0, x1, y1), fill=c)
def P(d, pts, c):
    for p in pts: d.point(p, fill=c)
def box(d, x0, y0, x1, y1, fill, hi=None, lo=None):
    """Outlined box (inclusive coords) with an optional light top-left edge and dark bottom-right edge."""
    R(d, x0, y0, x1, y1, OL); R(d, x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill)
    if hi: R(d, x0 + 1, y0 + 1, x1 - 1, y0 + 1, hi); R(d, x0 + 1, y0 + 1, x0 + 1, y1 - 1, hi)
    if lo: R(d, x0 + 1, y1 - 1, x1 - 1, y1 - 1, lo); R(d, x1 - 1, y0 + 2, x1 - 1, y1 - 1, lo)
def text3(d, x, y, s, c):
    """Tiny 3 x 5 capitals for signs and posters."""
    G = {"A": "010101111101101", "G": "011100101101011", "I": "111010010010111", "S": "011100010001110", "H": "101101111101101",
         "P": "110101110100100", "T": "111010010010010", "O": "010101101101010", "M": "101111111101101", "N": "110101101101101",
         "E": "111100110100111", "U": "101101101101111", "C": "011100100100011", "L": "100100100100111", "D": "110101101101110",
         "R": "110101110101101", "Y": "101101010010010", "K": "101110100110101", "$": "011110010011110", "2": "110001010100111",
         "!": "010010010000010", "?": "110001010000010", "0": "010101101101010", "1": "010110010010111", "X": "101101010101101",
         "F": "111100110100100", "7": "111001010010010", "9": "111101111001110", "W": "101101111111101", "B": "110101110101110", " ": "000000000000000"}
    for ch in s:
        g = G.get(ch, G[" "])
        for i, b in enumerate(g):
            if b == "1": d.point((x + i % 3, y + i // 3), fill=c)
        x += 4

def put(name, im): FRAMES[name] = im

# ---------------- room shells: floor, wall, windows, door per theme ----------------
def floor(theme, k):
    im, d = new(T, T)
    if theme == "basement":                                       # bare concrete with a crack or two
        R(d, 0, 0, 15, 15, MIST); R(d, 0, 15, 15, 15, PALE); R(d, 15, 0, 15, 15, PALE)
        P(d, [(3, 4), (9, 11), (12, 3)], PALE)
        if k: P(d, [(5, 9), (6, 10), (7, 10), (8, 11)], STEEL)
    elif theme == "cafe":                                          # warm checker tiles
        for j in range(2):
            for i in range(2): R(d, i * 8, j * 8, i * 8 + 7, j * 8 + 7, CREAM if (i + j + k) % 2 else TERRA_L)
        R(d, 0, 0, 15, 0, SAND); R(d, 0, 0, 0, 15, SAND)
    elif theme == "loft":                                          # wooden planks
        R(d, 0, 0, 15, 15, TAN)
        for y in (3, 7, 11, 15): R(d, 0, y, 15, y, TERRA)
        for j, x in enumerate((5 + k * 4, 12 - k * 3, 2 + k * 6, 9)): R(d, x, j * 4, x, j * 4 + 2, TERRA)
        P(d, [(2, 1), (10, 5), (6, 9)], TAN_L)
    elif theme == "penthouse":                                     # marble slabs with soft veins
        R(d, 0, 0, 15, 15, WHITE); R(d, 0, 15, 15, 15, MIST); R(d, 15, 0, 15, 15, MIST)
        P(d, [(2, 3), (3, 4), (4, 4), (5, 5), (6, 7)] if k else [(9, 2), (10, 3), (10, 4), (11, 6), (12, 7), (12, 8)], CREAM)
        P(d, [(11, 11), (12, 12)], MIST)
        P(d, [(0, 0), (15, 0), (0, 15), (15, 15)], GOLD)          # a gold inlay dot where four slabs meet
    else:                                                          # lair: polished obsidian slabs, a thin magma seam, gold studs
        R(d, 0, 0, 15, 15, INK); R(d, 0, 0, 15, 0, SLATE); R(d, 0, 0, 0, 15, SLATE); R(d, 0, 15, 15, 15, OL); R(d, 15, 0, 15, 15, OL)
        P(d, [(3, 2), (4, 2), (2, 3)], STEEL_D)                    # a cool sheen in the top-left
        if k: P(d, [(5, 9), (6, 9), (7, 10), (8, 10), (9, 11), (10, 11)], BRICK); P(d, [(7, 10)], AMBER)
        else: P(d, [(10, 4), (11, 5), (11, 6)], PLUM)
    return im

def wall(theme, part):
    """part: top (ceiling trim), mid, base (skirting)."""
    im, d = new(T, T)
    if theme == "basement":
        R(d, 0, 0, 15, 15, PALE)
        for y in (3, 7, 11, 15): R(d, 0, y, 15, y, STEEL)
        for j, y in enumerate((0, 4, 8, 12)): R(d, (j % 2) * 8, y, (j % 2) * 8, y + 2, STEEL)
        if part == "top": R(d, 0, 0, 15, 2, STEEL_D); R(d, 0, 3, 15, 3, OL); P(d, [(4, 1), (12, 1)], SLATE)   # a pipe along the ceiling
    elif theme == "cafe":
        R(d, 0, 0, 15, 15, APRICOT); P(d, [(3, 4), (11, 9), (7, 13)], PEACH)
        if part == "base": R(d, 0, 4, 15, 15, WOOD); R(d, 0, 4, 15, 4, TAN); R(d, 0, 5, 15, 5, OL)
        for x in (3, 11):
            if part == "base": R(d, x, 7, x, 15, WOOD_D)
        if part == "top": R(d, 0, 0, 15, 3, CREAM); R(d, 0, 4, 15, 4, SAND)
    elif theme == "loft":                                          # exposed brick
        R(d, 0, 0, 15, 15, BRICK)
        for y in (3, 7, 11, 15): R(d, 0, y, 15, y, BRICK_D)
        for j, y in enumerate((0, 4, 8, 12)):
            for x in ((0, 8) if j % 2 else (4, 12)): R(d, x, y, x, y + 2, BRICK_D)
        P(d, [(2, 1), (10, 5), (6, 9), (13, 13)], TERRA_L)
        if part == "top": R(d, 0, 0, 15, 2, SLATE); R(d, 0, 3, 15, 3, OL); P(d, [(0, 1), (8, 1)], STEEL_D)     # a steel beam
    elif theme == "penthouse":
        R(d, 0, 0, 15, 15, CREAM); R(d, 15, 0, 15, 15, SAND)
        if part == "top": R(d, 0, 0, 15, 2, WHITE); R(d, 0, 3, 15, 3, GOLD); R(d, 0, 4, 15, 4, AMBER)          # crown moulding with a gold rail
        if part == "base": R(d, 0, 4, 15, 14, WOOD_D); R(d, 0, 3, 15, 3, GOLD); R(d, 0, 4, 15, 4, AMBER); R(d, 2, 6, 13, 12, WINE); R(d, 2, 6, 13, 6, WOOD)
    else:                                                          # lair: dark dressed basalt
        R(d, 0, 0, 15, 15, INK)
        for (x, y, w, h) in ((1, 1, 6, 4), (9, 3, 5, 5), (3, 8, 7, 5), (11, 10, 4, 4)): R(d, x, y, x + w, y + h, SLATE); R(d, x, y, x + w, y, STEEL_D)
        P(d, [(8, 14), (0, 7), (15, 2)], OL)
        if part == "top": R(d, 0, 0, 15, 1, OL); R(d, 0, 2, 15, 2, GOLD); R(d, 0, 3, 15, 3, AMBER)
    if part == "base" and theme not in ("cafe",):
        if theme != "penthouse": R(d, 0, 12, 15, 14, {"basement": STEEL, "loft": WOOD, "lair": WINE}[theme])
        if theme == "lair": R(d, 0, 11, 15, 11, GOLD); P(d, [(4, 13), (12, 13)], GOLD)
        R(d, 0, 15, 15, 15, OL)
    elif part == "base": R(d, 0, 15, 15, 15, OL)
    return im

def window(theme):
    """A window two wall tiles tall (16 x 32); the basement gets a tiny one."""
    im, d = new(T, 2 * T)
    if theme == "basement":
        box(d, 2, 4, 13, 11, SKY); R(d, 3, 5, 12, 6, BLUE); R(d, 3, 9, 12, 10, GREEN); P(d, [(4, 8), (7, 8), (11, 8)], GREEN_L)   # grass at eye level
        R(d, 7, 5, 8, 10, MIST); return im
    if theme == "penthouse":                                       # floor-to-ceiling glass: the skyline (twinkle is drawn in code)
        R(d, 0, 0, 15, 31, OL); R(d, 1, 1, 14, 31, SKY); R(d, 1, 1, 14, 8, BLUE)
        for (x, h, c) in ((1, 12, NAVY), (5, 18, SLATE), (9, 9, NAVY), (12, 15, STEEL_D)): R(d, x, 31 - h, x + 3, 31, c)
        for (x, y) in ((2, 22), (6, 16), (7, 20), (13, 19), (10, 25)): P(d, [(x, y)], PALE)
        R(d, 0, 0, 0, 31, GOLD); R(d, 15, 0, 15, 31, AMBER); P(d, [(3, 3), (4, 3), (3, 4)], WHITE); return im
    frame = {"cafe": WOOD, "loft": SLATE}[theme] if theme in ("cafe", "loft") else STEEL
    box(d, 1, 3, 14, 30, frame); R(d, 3, 5, 12, 28, SKY); R(d, 3, 5, 12, 10, BLUE)
    R(d, 3, 20, 5, 28, NAVY); R(d, 6, 16, 8, 28, SLATE); R(d, 10, 22, 12, 28, NAVY)
    R(d, 7, 5, 8, 28, frame); R(d, 3, 16, 12, 16, frame)
    P(d, [(4, 6), (5, 6), (4, 7)], WHITE)
    if theme == "cafe": R(d, 0, 28, 15, 30, WOOD_D); R(d, 0, 31, 15, 31, OL); R(d, 2, 25, 4, 27, GREEN); R(d, 11, 25, 13, 27, RED)   # flower box
    return im

def door(theme):
    im, d = new(T, 2 * T)
    c = {"basement": STEEL, "cafe": WOOD, "loft": WOOD_D, "penthouse": SAND, "lair": INK}[theme]
    box(d, 1, 6, 14, 31, c, lo=OL if theme == "lair" else None); R(d, 3, 8, 12, 12, SKY if theme in ("cafe", "penthouse") else c)
    R(d, 11, 19, 12, 20, GOLD)
    if theme == "lair": R(d, 3, 8, 12, 9, RED); text3(d, 3, 13, "XX", RED); R(d, 2, 7, 13, 7, GOLD); R(d, 2, 30, 13, 30, GOLD)
    if theme == "penthouse": R(d, 2, 7, 13, 7, GOLD); R(d, 3, 13, 12, 13, AMBER)
    return im

def lava(k):
    im, d = new(T, T)
    R(d, 0, 0, 15, 15, RED); R(d, 0, 0, 15, 1, OL); R(d, 0, 2, 15, 3, BRICK_D)
    for i, (x, y) in enumerate(((2, 7), (9, 5), (12, 11), (5, 12))):
        xx = (x + k * 3) % 14; R(d, xx, y, xx + 2, y + 1, AMBER if i % 2 else GOLD)
    P(d, [((7 + k * 5) % 15, 9)], WHITE if k else GOLD)
    R(d, 0, 14, 15, 15, BRICK_D)
    return im

THEMES = ["basement", "cafe", "loft", "penthouse", "lair"]
for th in THEMES:
    put(f"t_floor_{th}_0", floor(th, 0)); put(f"t_floor_{th}_1", floor(th, 1))
    for part in ("top", "mid", "base"): put(f"t_wall_{th}_{part}", wall(th, part))
    if th != "lair": put(f"t_window_{th}", window(th))
    put(f"t_door_{th}", door(th))
put("t_lava_0", lava(0)); put("t_lava_1", lava(1))

# ---------------- furniture ----------------
ITEMS = {}
def item(id, name, cat, w, h, frames, tags=(), wall=False, flat=False, back=None, front=None, seats=(), sparkle=None, idle=None, rooms=None):
    """frames: list of images (w*16 wide; floor items may be taller than h*16: they rise above the footprint)."""
    for i, im in enumerate(frames): put(f"i_{id}_{i}", im)
    if back is not None: put(f"i_{id}_back", back)
    if front is not None: put(f"i_{id}_front", front)
    ITEMS[id] = {k: v for k, v in dict(name=name, cat=cat, w=w, h=h, frames=len(frames), tags=list(tags), wall=wall or None, flat=flat or None,
                                         back=back is not None or None, front=front is not None or None, seats=[list(s) for s in seats] or None, sparkle=sparkle, idle=idle,
                                         height=frames[0].height, rooms=rooms).items() if v is not None}

def laptop(d, x, y, k, back=True):
    """A laptop seen from behind (the person sits beyond it): lid with a sticker, a screen glow at the top edge."""
    box(d, x, y, x + 9, y + 6, MIST if back else STEEL, hi=WHITE); P(d, [(x + 4, y + 3), (x + 5, y + 3)], CORAL if k else PINK)
    R(d, x + 1, y + 7, x + 8, y + 7, STEEL_D)

def desk_front(w, laptops, k, top=11):
    """A desk w tiles wide, 32 px tall image: the person sits in the top half, the tabletop and front panel below."""
    W = w * T; im, d = new(W, 2 * T)
    R(d, 0, top + 6, W - 1, 31, OL); R(d, 1, top + 7, W - 2, top + 9, TAN_L); R(d, 1, top + 10, W - 2, 29, WOOD); R(d, 1, top + 10, W - 2, top + 10, WOOD_D)
    if w > 1: R(d, 3, top + 12, W - 4, 28, WOOD_D)
    R(d, 2, 29, 4, 31, OL); R(d, W - 5, 29, W - 3, 31, OL)
    for x in laptops: laptop(d, x - 5, top - 1, k)
    if w >= 2: R(d, W - 8, top + 3, W - 6, top + 6, WHITE); R(d, W - 8, top + 3, W - 6, top + 3, OL)   # a coffee cup
    return im

def chair(w, xs):
    W = w * T; im, d = new(W, 2 * T)
    for x in xs: box(d, x - 5, 4, x + 4, 15, STEEL_D, hi=STEEL); R(d, x - 1, 16, x, 20, OL)
    return im

def desk_pod(w, xs_back, xs_front, k):
    """Back row faces the camera behind the desk, front row sits with their backs to us (drawn by the scene in front)."""
    W = w * T; im, d = new(W, 3 * T)
    top = 13
    R(d, 0, top + 6, W - 1, 34, OL); R(d, 1, top + 7, W - 2, top + 10, TAN_L); R(d, 1, top + 11, W - 2, 32, WOOD); R(d, 1, top + 11, W - 2, top + 11, WOOD_D)
    for x in range(T * 2 - 1, W - 2, T * 2): R(d, x, top + 7, x, top + 10, SAND)                  # desk dividers
    for x in xs_back: laptop(d, x - 5, top - 1, k)
    for x in xs_front: box(d, x - 4, top + 3, x + 4, top + 8, STEEL, hi=MIST); P(d, [(x, top + 5)], GOLD if k else WHITE)   # the front row's laptops, lids towards them
    R(d, 2, 33, 4, 35, OL); R(d, W - 5, 33, W - 3, 35, OL)
    return im

def pod_front(w, xs):
    """The front row's chair backs, drawn over the people sitting with their backs to us."""
    im, d = new(w * T, 3 * T)
    for x in xs: box(d, x - 5, 38, x + 4, 47, STEEL_D, hi=STEEL)
    return im

item("desk", "Desk", "desks", 2, 2, [desk_front(2, [12], k) for k in range(2)], ["seats:1"], back=chair(2, [12]), seats=[(12, 18, "down")])
item("desk_duo", "Twin Desk", "desks", 3, 2, [desk_front(3, [12, 36], k) for k in range(2)], ["seats:2"], back=chair(3, [12, 36]), seats=[(12, 18, "down"), (36, 18, "down")])
item("pod_4", "Desk Pod", "desks", 4, 3, [desk_pod(4, [16, 48], [16, 48], k) for k in range(2)], ["seats:4"], back=chair(4, [16, 48]), front=pod_front(4, [16, 48]),
     seats=[(16, 20, "down"), (48, 20, "down"), (16, 44, "up"), (48, 44, "up")])
item("pod_6", "Hack Pod", "desks", 6, 3, [desk_pod(6, [16, 48, 80], [16, 48, 80], k) for k in range(2)], ["seats:6"], back=chair(6, [16, 48, 80]), front=pod_front(6, [16, 48, 80]),
     seats=[(16, 20, "down"), (48, 20, "down"), (80, 20, "down"), (16, 44, "up"), (48, 44, "up"), (80, 44, "up")])

def beanbag(c, hi, lo):
    im, d = new(T, T); d.ellipse((0, 3, 15, 15), fill=OL); d.ellipse((1, 4, 14, 14), fill=c); d.ellipse((2, 4, 9, 9), fill=hi); d.ellipse((4, 9, 13, 14), fill=lo)
    d.ellipse((4, 7, 11, 11), fill=c); return im
item("beanbag_red", "Beanbag", "seating", 1, 1, [beanbag(RED, CORAL, BRICK)], ["boost:energy"])
item("beanbag_blue", "Beanbag", "seating", 1, 1, [beanbag(BLUE, PALE, SKY)], ["boost:energy"])
def sofa(c, hi, lo, w=3):
    W = w * T; im, d = new(W, T + 8)
    box(d, 0, 0, W - 1, 13, c, hi=hi); box(d, 0, 8, W - 1, 21, c, lo=lo); R(d, 1, 9, W - 2, 10, hi)
    box(d, 0, 4, 4, 21, lo); box(d, W - 5, 4, W - 1, 21, lo)
    for x in range(16, W - 4, 16): R(d, x, 10, x, 18, lo)
    R(d, 2, 22, 3, 23, OL); R(d, W - 4, 22, W - 3, 23, OL); return im
item("sofa", "Sofa", "seating", 3, 1, [sofa(GREEN, GREEN_L, GREEN_D)], ["seating"])
item("sofa_velvet", "Velvet Sofa", "seating", 3, 1, [sofa(WINE, BRICK, PLUM)], ["seating", "vanity"], rooms=["penthouse", "lair"])
def armchair():
    im, d = new(T, T + 6); box(d, 1, 0, 14, 12, AMBER, hi=GOLD); box(d, 1, 8, 14, 19, AMBER, lo=TERRA); box(d, 0, 6, 3, 19, TERRA); box(d, 12, 6, 15, 19, TERRA)
    R(d, 2, 20, 3, 21, OL); R(d, 12, 20, 13, 21, OL); return im
item("armchair", "Armchair", "seating", 1, 1, [armchair()], ["seating"])

def rack(k, gold=False):
    im, d = new(T, 2 * T + 4); box(d, 1, 0, 14, 35, INK, hi=SLATE)
    for j in range(5):
        y = 3 + j * 6; R(d, 3, y, 12, y + 4, SLATE); R(d, 3, y, 12, y, STEEL_D)
        for i in range(3): P(d, [(4 + i * 2, y + 2)], (GREEN_L if (i + j + k) % 3 else GOLD) if (i * 7 + j * 3 + k) % 4 else INK)
        R(d, 10, y + 2, 11, y + 2, AZURE if (j + k) % 2 else STEEL)
    R(d, 2, 33, 13, 34, SLATE); return im
item("gpu_rack", "GPU Rack", "tech", 1, 1, [rack(k) for k in range(2)], ["boost:income"], idle="leds")
def cabinet(k):
    im, d = new(T, 2 * T + 6); box(d, 0, 0, 15, 37, SLATE, hi=STEEL_D, lo=INK)
    for j in range(8): y = 3 + j * 4; R(d, 2, y, 13, y + 2, INK); P(d, [(3 + (j * 5 + k * 3) % 9, y + 1)], GREEN_L if (j + k) % 3 else AMBER)
    R(d, 6, 35, 9, 35, STEEL); return im
item("server_cabinet", "Server Cabinet", "tech", 1, 1, [cabinet(k) for k in range(2)], ["boost:income"], idle="leds")
def coffee(k):
    im, d = new(T, T + 10)
    box(d, 0, 12, 15, 25, WOOD, hi=TAN)                                              # little counter
    box(d, 3, 1, 12, 14, STEEL_D, hi=STEEL); R(d, 5, 3, 10, 5, INK); P(d, [(6, 4)], RED if k else GREEN_L); R(d, 6, 8, 9, 10, OL)
    R(d, 6, 10, 9, 13, WHITE); R(d, 6, 10, 9, 10, TAN)
    return im
item("coffee_machine", "Coffee Machine", "tech", 1, 1, [coffee(k) for k in range(2)], ["boost:energy"], idle="steam")
def cooler():
    im, d = new(T, 2 * T); box(d, 3, 10, 12, 31, WHITE, lo=MIST); d.ellipse((3, 0, 12, 12), fill=OL); d.ellipse((4, 1, 11, 11), fill=BLUE); d.ellipse((5, 2, 8, 6), fill=PALE)
    R(d, 6, 16, 9, 18, AZURE); R(d, 7, 19, 8, 19, OL); return im
item("water_cooler", "Water Cooler", "tech", 1, 1, [cooler()], ["boost:energy"])
def big_screen(k):
    W = 4 * T; im, d = new(W, 2 * T); box(d, 0, 0, W - 1, 27, INK); R(d, 2, 2, W - 3, 25, NAVY)
    pts = [3, 5, 4, 8, 7, 11, 10, 14, 17, 16, 20] if k else [3, 4, 6, 6, 9, 10, 12, 13, 15, 19, 21]
    for i, v in enumerate(pts): R(d, 5 + i * 5, 23 - min(v, 14), 7 + i * 5, 23, GREEN_L if i < len(pts) - 1 else GOLD)
    text3(d, 4, 3, "AGI 2027", WHITE); R(d, 28, 27, 35, 31, SLATE); R(d, 24, 31, 39, 31, OL)
    return im
item("big_screen", "Big Screen", "tech", 4, 2, [big_screen(k) for k in range(2)], ["vanity"], wall=True, idle="screen")
def whiteboard():
    W = 2 * T; im, d = new(W, 2 * T - 4); box(d, 0, 0, W - 1, 21, WHITE, lo=MIST)
    d.line((4, 15, 10, 9, 15, 12, 24, 4), fill=BLUE); d.line((4, 17, 20, 17), fill=RED); text3(d, 4, 3, "SHIP", GREEN_D)
    R(d, 3, 22, 28, 23, STEEL); R(d, 6, 21, 9, 21, RED); return im
item("whiteboard", "Whiteboard", "decor", 2, 2, [whiteboard()], ["decor"], wall=True)

def plant(kind):
    if kind == "small":
        im, d = new(T, T); box(d, 4, 9, 11, 15, TERRA, hi=TERRA_L); d.ellipse((2, 0, 13, 10), fill=OL); d.ellipse((3, 1, 12, 9), fill=GREEN); d.ellipse((4, 1, 9, 6), fill=GREEN_L); return im
    if kind == "tall":
        im, d = new(T, 2 * T); box(d, 3, 22, 12, 31, WHITE, lo=MIST)
        for (x0, y0, x1, y1) in ((1, 2, 10, 13), (6, 0, 15, 11), (2, 10, 13, 22)): d.ellipse((x0, y0, x1, y1), fill=OL)
        for (x0, y0, x1, y1) in ((2, 3, 9, 12), (7, 1, 14, 10), (3, 11, 12, 21)): d.ellipse((x0, y0, x1, y1), fill=GREEN)
        P(d, [(4, 4), (5, 5), (9, 2), (10, 3), (5, 13), (6, 14)], GREEN_L); R(d, 7, 18, 8, 22, WOOD_D); return im
    im, d = new(T, 2 * T - 4)                                                        # monstera
    box(d, 4, 19, 11, 27, SAND, hi=CREAM)
    for (x0, y0, x1, y1) in ((0, 6, 9, 16), (6, 2, 15, 13), (3, 0, 11, 8)): d.ellipse((x0, y0, x1, y1), fill=OL)
    for (x0, y0, x1, y1) in ((1, 7, 8, 15), (7, 3, 14, 12), (4, 1, 10, 7)): d.ellipse((x0, y0, x1, y1), fill=GREEN_D)
    P(d, [(3, 10), (5, 12), (10, 6), (12, 8), (6, 3)], GREEN); d.line((7, 13, 7, 19), fill=GREEN_D); return im
item("plant_small", "Desk Plant", "decor", 1, 1, [plant("small")], ["decor"])
item("plant_tall", "Fiddle Fig", "decor", 1, 1, [plant("tall")], ["decor"])
item("monstera", "Monstera", "decor", 1, 1, [plant("monstera")], ["decor"])
def poster(lines, bg, fg, art=None):
    im, d = new(2 * T, T + 10); box(d, 3, 0, 28, 25, bg, lo=OL)
    if art: art(d)
    for i, s in enumerate(lines): text3(d, 16 - len(s) * 2, 14 + i * 6 - (len(lines) - 1) * 3, s, fg)
    P(d, [(15, 0), (16, 0)], STEEL); return im
item("poster_ship", "Poster: Ship It", "decor", 2, 2, [poster(["SHIP", "IT"], NAVY, GOLD, lambda d: (R(d, 14, 3, 17, 9, RED), P(d, [(15, 2), (16, 2)], RED), R(d, 13, 10, 18, 11, AMBER)))], ["decor"], wall=True)
item("poster_moon", "Poster: To The Moon", "decor", 2, 2, [poster(["MOON"], INK, WHITE, lambda d: (d.ellipse((11, 2, 20, 11), fill=CREAM), P(d, [(14, 4), (17, 7)], SAND), P(d, [(6, 4), (24, 8), (8, 9)], WHITE)))], ["decor"], wall=True)
item("poster_wrapper", "Poster: Is This A Wrapper?", "decor", 2, 2, [poster(["WRAP?"], APRICOT, WINE, lambda d: (box(d, 11, 2, 20, 9, WHITE), R(d, 13, 4, 18, 7, RED)))], ["decor"], wall=True)
def clock():
    im, d = new(T, T); d.ellipse((1, 1, 14, 14), fill=OL); d.ellipse((2, 2, 13, 13), fill=WHITE); d.line((7, 7, 7, 3), fill=OL); d.line((7, 7, 10, 8), fill=RED); return im
item("clock", "Wall Clock", "decor", 1, 1, [clock()], ["decor"], wall=True)
def agi_sign(k):
    """A painted wooden sign with a tin frame and warm marquee bulbs (no neon)."""
    W = 3 * T; im, d = new(W, T + 4); box(d, 0, 0, W - 1, 19, STEEL_D, hi=STEEL)
    R(d, 3, 3, W - 4, 16, WOOD); R(d, 3, 3, W - 4, 3, TAN); R(d, 3, 16, W - 4, 16, WOOD_D)
    for (x, s) in ((10, "A"), (21, "G"), (32, "I")):                                # big painted letters, 7 x 9
        g = {"A": ["0011100", "0110110", "1100011", "1100011", "1111111", "1100011", "1100011", "1100011", "1100011"],
             "G": ["0111110", "1100011", "1100000", "1100000", "1101111", "1100011", "1100011", "1100011", "0111110"],
             "I": ["1111110", "0011000", "0011000", "0011000", "0011000", "0011000", "0011000", "0011000", "1111110"]}[s]
        for j, row in enumerate(g):
            for i, b in enumerate(row):
                if b == "1": d.point((x - 3 + i, 5 + j), fill=GOLD if j < 3 else AMBER)
    for i, x in enumerate(range(3, W - 2, 6)):
        on = (i + k) % 2 == 0; P(d, [(x, 1), (x, 18)], GOLD if on else TAN)
    return im
item("agi_sign", "AGI Sign", "decor", 3, 1, [agi_sign(k) for k in range(2)], ["vanity"], wall=True, idle="bulbs")
def gold_gpu():
    im, d = new(T, T + 10); box(d, 2, 14, 13, 25, CREAM, hi=WHITE, lo=SAND); R(d, 4, 19, 11, 20, SAND)
    box(d, 1, 4, 14, 13, GOLD, hi=PEACH, lo=AMBER); d.ellipse((3, 6, 8, 11), fill=AMBER); d.ellipse((4, 7, 7, 10), fill=GOLD); d.ellipse((9, 6, 14, 11), fill=AMBER)
    R(d, 3, 1, 12, 3, AMBER); R(d, 3, 1, 12, 1, OL); return im
item("gold_gpu", "Golden GPU", "decor", 1, 1, [gold_gpu()], ["vanity"], sparkle="gold")
def statue():
    im, d = new(T, 2 * T + 4); box(d, 2, 26, 13, 35, SAND, hi=CREAM)
    d.ellipse((4, 0, 11, 8), fill=OL); d.ellipse((5, 1, 10, 7), fill=WHITE)
    box(d, 3, 7, 12, 26, WHITE, lo=MIST); R(d, 5, 12, 7, 20, MIST); R(d, 1, 9, 3, 16, OL); R(d, 1, 9, 2, 15, WHITE)   # a thinker's arm
    P(d, [(6, 3), (8, 3)], MIST); return im
item("marble_statue", "Marble Bust", "decor", 1, 1, [statue()], ["vanity"], sparkle="white", rooms=["penthouse", "lair"])
def rug(c, edge, w=3, h=2):
    W, H = w * T, h * T; im, d = new(W, H); R(d, 1, 2, W - 2, H - 2, OL); R(d, 2, 3, W - 3, H - 3, c); R(d, 4, 5, W - 5, H - 5, edge); R(d, 6, 7, W - 7, H - 7, c)
    for x in range(3, W - 2, 3): P(d, [(x, 1), (x, H - 1)], edge)
    return im
item("rug", "Rug", "decor", 3, 2, [rug(RED, GOLD)], ["decor"], flat=True)
item("rug_blue", "Blue Rug", "decor", 3, 2, [rug(NAVY, PALE)], ["decor"], flat=True)
def bookshelf():
    W = 2 * T; im, d = new(W, 2 * T + 2); box(d, 0, 0, W - 1, 33, WOOD, hi=TAN)
    cols = [RED, BLUE, GOLD, GREEN, CORAL, NAVY, AMBER, GREEN_D]
    for j, y in enumerate((3, 13, 23)):
        R(d, 2, y + 8, W - 3, y + 8, WOOD_D)
        for i in range(7): x = 3 + i * 4; R(d, x, y + 1 + (i + j) % 3, x + 2, y + 7, cols[(i + j * 3) % 8])
    return im
item("bookshelf", "Bookshelf", "decor", 2, 1, [bookshelf()], ["decor"])
def pingpong():
    W = 3 * T; im, d = new(W, 2 * T); box(d, 0, 4, W - 1, 23, GREEN_D, hi=GREEN); R(d, 23, 5, 24, 22, WHITE); R(d, 1, 13, W - 2, 13, WHITE)
    R(d, 21, 2, 26, 4, OL); R(d, 22, 2, 25, 3, WHITE); R(d, 2, 24, W - 3, 27, SLATE); R(d, 3, 28, 4, 31, OL); R(d, W - 5, 28, W - 4, 31, OL)
    d.ellipse((8, 7, 12, 11), fill=RED); P(d, [(36, 9)], WHITE); return im
item("pingpong", "Ping-Pong Table", "fun", 3, 2, [pingpong()], ["fun"])
def arcade(k):
    im, d = new(T, 2 * T + 4); box(d, 0, 0, 15, 35, PLUM, hi=WINE); R(d, 2, 2, 13, 5, GOLD); text3(d, 2, 1, "AGI", PLUM)
    box(d, 2, 7, 13, 17, INK); R(d, 3, 8, 12, 16, NAVY); P(d, [(5 + k * 3, 11), (6 + k * 3, 11), (9, 14 - k * 2)], GOLD); P(d, [(10 - k * 4, 9)], RED)
    R(d, 1, 19, 14, 22, SLATE); P(d, [(4, 20)], RED); P(d, [(9, 20), (11, 21)], GOLD); R(d, 3, 25, 12, 33, WINE); return im
item("arcade", "Arcade Cabinet", "fun", 1, 1, [arcade(k) for k in range(2)], ["fun"], idle="screen")
def foosball():
    W = 2 * T; im, d = new(W, T + 8); box(d, 0, 2, W - 1, 17, WOOD, hi=TAN); R(d, 2, 4, W - 3, 15, GREEN)
    for x in (7, 13, 19, 25): R(d, x, 0, x, 19, STEEL); P(d, [(x, 7), (x, 12)], RED if x % 2 else BLUE)
    R(d, 2, 18, 4, 23, OL); R(d, W - 5, 18, W - 3, 23, OL); return im
item("foosball", "Foosball", "fun", 2, 1, [foosball()], ["fun"])
def boiler():
    W = 2 * T; im, d = new(W, 2 * T + 4); box(d, 2, 4, W - 3, 35, STEEL, hi=MIST, lo=STEEL_D)
    d.ellipse((8, 12, 23, 27), fill=OL); d.ellipse((9, 13, 22, 26), fill=WHITE); d.line((15, 20, 19, 16), fill=RED)
    R(d, 6, 0, 9, 4, STEEL_D); R(d, 6, 0, 9, 0, OL); R(d, 4, 30, 27, 31, STEEL_D); R(d, 22, 8, 25, 10, RED); return im
item("boiler", "Old Boiler", "tech", 2, 1, [boiler()], ["decor"], idle="steam", rooms=["basement"])
def washer(k):
    im, d = new(T, T + 4); box(d, 0, 0, 15, 19, WHITE, lo=MIST); R(d, 1, 1, 14, 3, MIST); P(d, [(3, 2)], GREEN_L if k else STEEL)
    d.ellipse((3, 5, 12, 14), fill=OL); d.ellipse((4, 6, 11, 13), fill=SKY); P(d, [(6 + k, 8), (8, 11 - k)], PALE); return im
item("washer", "Washing Machine", "tech", 1, 1, [washer(k) for k in range(2)], ["decor"], idle="spin", rooms=["basement"])
def floor_lamp():
    im, d = new(T, 2 * T); d.polygon([(3, 9), (12, 9), (10, 2), (5, 2)], fill=OL); d.polygon([(4, 8), (11, 8), (9, 3), (6, 3)], fill=APRICOT); R(d, 7, 9, 8, 29, OL); R(d, 4, 29, 11, 31, OL); return im
item("floor_lamp", "Floor Lamp", "decor", 1, 1, [floor_lamp()], ["decor"])
def counter(k):
    W = 3 * T; im, d = new(W, T + 10); box(d, 0, 6, W - 1, 25, WOOD, hi=TAN); R(d, 1, 7, W - 2, 9, CREAM)
    for x in range(4, W - 4, 8): R(d, x, 13, x + 4, 22, WOOD_D)
    box(d, 30, 0, 41, 8, STEEL_D, hi=STEEL); P(d, [(33, 3)], RED if k else GREEN_L)                 # espresso machine
    R(d, 5, 3, 8, 7, WHITE); R(d, 11, 4, 14, 7, WHITE); R(d, 5, 3, 8, 3, TAN); return im
item("counter", "Cafe Counter", "tech", 3, 1, [counter(k) for k in range(2)], ["boost:energy"], idle="steam", rooms=["cafe"])
def chalkboard():
    W = 2 * T; im, d = new(W, 2 * T - 4); box(d, 0, 0, W - 1, 27, INK, hi=WOOD, lo=WOOD_D)
    text3(d, 4, 3, "MENU", WHITE); text3(d, 3, 11, "API $2", PEACH); text3(d, 3, 18, "GPU $9", MINT); return im
item("chalkboard", "Chalkboard Menu", "decor", 2, 2, [chalkboard()], ["decor"], wall=True, rooms=["cafe"])
def cafe_table():
    im, d = new(T, T + 6); d.ellipse((0, 1, 15, 10), fill=OL); d.ellipse((1, 2, 14, 9), fill=CREAM); R(d, 7, 10, 8, 18, OL); R(d, 4, 19, 11, 21, OL)
    R(d, 3, 2, 5, 5, WHITE); R(d, 10, 3, 12, 6, CORAL); return im
item("cafe_table", "Cafe Table", "seating", 1, 1, [cafe_table()], ["seating"])
def console(k):
    W = 4 * T; im, d = new(W, 2 * T)
    R(d, 0, 17, W - 1, 31, OL); R(d, 1, 18, W - 2, 21, SLATE); R(d, 1, 22, W - 2, 30, INK)
    for i, x in enumerate(range(4, W - 4, 5)): P(d, [(x, 19)], [RED, GOLD, GREEN_L, AZURE][(i + k) % 4])
    for x in (10, 54): box(d, x - 8, 4, x + 7, 15, INK); R(d, x - 6, 6, x + 5, 13, NAVY); P(d, [(x - 3 + k * 2, 9), (x + 2, 11 - k)], GREEN_L)
    R(d, 29, 18, 34, 20, OL); R(d, 30, 18, 33, 19, RED); P(d, [(31, 18)], CORAL)               # the big red button
    return im
item("control_desk", "Control Console", "desks", 4, 2, [console(k) for k in range(2)], ["seats:2", "vanity"], back=chair(4, [24, 40]),
     seats=[(24, 18, "down"), (40, 18, "down")], idle="screen", rooms=["lair"])
def globe():
    im, d = new(T, T + 10); R(d, 4, 22, 11, 25, OL); R(d, 7, 14, 8, 22, WOOD_D); d.arc((1, 0, 14, 15), 200, 340, fill=GOLD)
    d.ellipse((2, 1, 13, 13), fill=OL); d.ellipse((3, 2, 12, 12), fill=BLUE); R(d, 4, 5, 7, 8, GREEN); R(d, 9, 8, 11, 10, GREEN); P(d, [(5, 3)], PALE); return im
item("globe", "World Globe", "decor", 1, 1, [globe()], ["vanity"], rooms=["penthouse", "lair"])
def aquarium(k):
    W = 2 * T; im, d = new(W, T + 14); box(d, 0, 0, W - 1, 19, SKY, hi=PALE); R(d, 1, 15, W - 2, 18, SAND)
    R(d, 4, 10, 5, 15, GREEN); R(d, 24, 8, 25, 15, GREEN_D); P(d, [(8 + k * 6, 6), (9 + k * 6, 6), (10 + k * 6, 6)], AMBER); P(d, [(20 - k * 4, 11), (21 - k * 4, 11)], CORAL)
    R(d, 1, 20, W - 2, 29, WOOD_D); R(d, 0, 20, W - 1, 20, OL); R(d, 0, 29, W - 1, 29, OL); return im
item("aquarium", "Aquarium", "decor", 2, 1, [aquarium(k) for k in range(2)], ["vanity"], idle="fish", rooms=["penthouse", "lair"])

# ---- high-end pieces for the top rooms: gold, marble, velvet (flat colours, no glow) ----
def pool_table():
    """Billiards with gilded rails: 3x2, green felt, six pockets, a rack of balls and a cue."""
    W, H = 3 * T, 2 * T; im, d = new(W, H + 4)
    box(d, 0, 0, W - 1, H - 5, WOOD_D, hi=WOOD); R(d, 0, 0, W - 1, 0, GOLD)                 # rail, gilded top edge
    R(d, 3, 3, W - 4, H - 8, OL); R(d, 4, 4, W - 5, H - 9, GREEN); R(d, 4, 4, W - 5, 4, GREEN_D)   # felt
    for x in (2, W // 2 - 1, W - 5):
        for y in (2, H - 9): R(d, x, y, x + 2, y + 2, OL); P(d, [(x + 1, y)], GOLD)         # pockets with gold caps
    for i, (x, y) in enumerate(((30, 10), (32, 9), (32, 11), (34, 8), (34, 10), (34, 12))):
        R(d, x, y, x + 1, y + 1, (RED, GOLD, BLUE, CORAL, PLUM, GREEN_D)[i])                 # the rack
    R(d, 12, 11, 13, 12, WHITE)                                                              # cue ball
    d.line((5, 20, 11, 13), fill=TAN); P(d, [(5, 20), (6, 19)], WOOD_D)                       # the cue
    R(d, 2, H - 4, 4, H + 3, OL); R(d, W - 5, H - 4, W - 3, H + 3, OL); R(d, W // 2 - 1, H - 4, W // 2, H + 2, OL)
    return im
item("pool_table", "Pool Table", "fun", 3, 2, [pool_table()], ["fun", "vanity"], rooms=["penthouse", "lair"])
def pickleball():
    """An indoor pickleball court laid on the floor: 4x2, seen from above, net across the middle."""
    W, H = 4 * T, 2 * T; im, d = new(W, H); R(d, 0, 0, W - 1, H - 1, OL); R(d, 1, 1, W - 2, H - 2, GREEN_D)
    R(d, 4, 4, W - 5, H - 5, WHITE); R(d, 5, 5, W - 6, H - 6, BLUE)                          # court and its outer lines
    m = W // 2; k = 9
    for x in (m - k, m + k - 1): R(d, x, 5, x, H - 6, WHITE)                                  # kitchen (no-volley) lines
    R(d, m - k + 1, 5, m + k - 2, H - 6, SKY)                                                 # the kitchen, a lighter blue
    R(d, 5, H // 2, m - k - 1, H // 2, WHITE); R(d, m + k, H // 2, W - 6, H // 2, WHITE)       # centre lines
    R(d, m - 1, 2, m, H - 3, OL); R(d, m - 1, 3, m - 1, H - 4, WHITE)                         # net and its tape
    R(d, m - 2, 1, m + 1, 2, STEEL); R(d, m - 2, H - 3, m + 1, H - 2, STEEL)                  # net posts
    for x, y, c in ((10, 9, RED), (W - 14, 20, NAVY)):
        R(d, x, y, x + 3, y + 4, OL); R(d, x + 1, y + 1, x + 2, y + 3, c); R(d, x + 1, y + 5, x + 2, y + 6, WOOD_D)   # paddles
    R(d, 40, 11, 41, 12, GOLD); return im                                                     # the ball
item("pickleball_court", "Pickleball Court", "fun", 4, 2, [pickleball()], ["fun", "vanity"], flat=True, rooms=["penthouse", "lair"])
def piano(k):
    W = 2 * T; im, d = new(W, 2 * T + 6)
    d.polygon([(1, 2), (20, 2), (30, 12), (30, 30), (1, 30)], fill=OL); d.polygon([(2, 3), (19, 3), (29, 13), (29, 29), (2, 29)], fill=INK)
    d.polygon([(3, 4), (18, 4), (27, 13), (27, 17), (3, 17)], fill=NAVY); P(d, [(5, 6), (6, 6), (5, 7)], PALE)          # the lid's shine
    d.line((4, 15, 26, 15), fill=GOLD)                                                    # gilded rim
    R(d, 1, 20, 30, 25, OL); R(d, 2, 21, 29, 24, WHITE)
    for x in range(4, 29, 3): R(d, x, 21, x, 22, INK)                                     # black keys
    R(d, 2, 26, 29, 26, GOLD); R(d, 3, 31, 4, 37, OL); R(d, 27, 31, 28, 37, OL)
    for i, (x, y) in enumerate(((9, 0), (14, 1), (22, 0))): P(d, [(x + k * 2, y + (i + k) % 2)], GOLD)              # little notes drifting up
    return im
item("grand_piano", "Grand Piano", "fun", 2, 2, [piano(k) for k in range(2)], ["vanity"], idle="bulbs", rooms=["penthouse", "lair"])
def champagne():
    im, d = new(T, T + 12); box(d, 1, 21, 14, 27, WOOD_D, hi=WOOD); R(d, 1, 21, 14, 21, GOLD)
    for row, (n, y) in enumerate(((4, 16), (3, 11), (2, 6), (1, 1))):
        x0 = 8 - n * 3 // 2 - 1
        for i in range(n):
            x = x0 + i * 3; R(d, x, y, x + 2, y + 3, OL); R(d, x + 1, y, x + 1, y + 2, GOLD if row else PEACH); P(d, [(x + 1, y + 4)], OL)
    P(d, [(4, 18), (11, 13)], WHITE); return im
item("champagne_tower", "Champagne Tower", "decor", 1, 1, [champagne()], ["vanity"], sparkle="gold", rooms=["penthouse", "lair"])
def throne():
    im, d = new(T, 2 * T + 4)
    box(d, 1, 0, 14, 25, GOLD, hi=PEACH, lo=AMBER); P(d, [(1, 0), (14, 0), (7, 0), (8, 0)], (0, 0, 0, 0))
    R(d, 6, 0, 9, 0, OL); R(d, 7, 0, 8, 2, RED)                                           # a ruby on the crest
    box(d, 3, 4, 12, 22, WINE, hi=BRICK, lo=PLUM)
    box(d, 0, 18, 15, 27, GOLD, hi=PEACH, lo=AMBER); box(d, 2, 20, 13, 26, WINE, hi=BRICK)
    box(d, 1, 27, 14, 35, AMBER, lo=TERRA); P(d, [(4, 31), (11, 31)], GOLD); return im
item("throne", "Founder's Throne", "seating", 1, 1, [throne()], ["vanity"], sparkle="gold", rooms=["penthouse", "lair"])
def banner(field, emblem):
    im, d = new(T, 2 * T)
    R(d, 0, 0, 15, 2, OL); R(d, 1, 1, 14, 1, GOLD)                                        # gilded rod
    d.polygon([(2, 3), (13, 3), (13, 26), (8, 30), (7, 30), (2, 26)], fill=OL); d.polygon([(3, 3), (12, 3), (12, 25), (8, 29), (7, 29), (3, 25)], fill=field)
    R(d, 4, 4, 4, 24, emblem); R(d, 11, 4, 11, 24, emblem)
    d.polygon([(7, 9), (10, 13), (7, 17), (4, 13)], fill=OL); d.polygon([(7, 10), (9, 13), (7, 16), (5, 13)], fill=GOLD); P(d, [(6, 12)], PEACH)   # a gold diamond crest
    P(d, [(7, 21), (8, 21), (7, 22), (8, 22)], GOLD); return im
item("banner_wine", "Velvet Banner", "decor", 1, 2, [banner(WINE, GOLD)], ["vanity"], wall=True, rooms=["penthouse", "lair"])
item("banner_navy", "Midnight Banner", "decor", 1, 2, [banner(NAVY, GOLD)], ["vanity"], wall=True, rooms=["penthouse", "lair"])
def sconce(k):
    im, d = new(T, T); R(d, 6, 9, 9, 14, OL); R(d, 7, 10, 8, 13, GOLD); R(d, 4, 8, 11, 9, OL); R(d, 5, 8, 10, 8, AMBER)
    R(d, 7, 6 - k, 8, 7, OL); d.polygon([(7, 2 + k), (9, 5), (8, 7), (6, 6)], fill=AMBER if k else GOLD); P(d, [(7, 5)], PEACH); return im
item("sconce", "Gold Sconce", "decor", 1, 1, [sconce(k) for k in range(2)], ["vanity"], wall=True, idle="bulbs", rooms=["penthouse", "lair"])
def runner(h):
    im, d = new(T, h * T); R(d, 1, 0, 14, h * T - 1, OL); R(d, 2, 0, 13, h * T - 1, RED); R(d, 3, 0, 3, h * T - 1, GOLD); R(d, 12, 0, 12, h * T - 1, GOLD)
    for y in range(6, h * T, 12): P(d, [(7, y), (8, y), (7, y + 1), (8, y + 1)], BRICK)
    return im
item("red_carpet", "Red Carpet", "decor", 1, 3, [runner(3)], ["vanity"], flat=True, rooms=["penthouse", "lair"])
def trophy_case():
    W = 2 * T; im, d = new(W, T + 12); box(d, 0, 0, W - 1, 27, WOOD_D, hi=WOOD); R(d, 2, 2, W - 3, 19, SKY); R(d, 2, 2, W - 3, 4, BLUE)
    R(d, 2, 11, W - 3, 11, WOOD); R(d, 0, 0, W - 1, 0, GOLD)
    for x, y in ((5, 5), (14, 6), (23, 5)): R(d, x, y, x + 3, y + 2, GOLD); R(d, x + 1, y + 3, x + 2, y + 4, AMBER); R(d, x, y + 5, x + 3, y + 5, GOLD)   # cups
    for x in (6, 16, 24): R(d, x, 14, x + 2, 18, GOLD); P(d, [(x + 1, 15)], PEACH)      # medals
    P(d, [(4, 3), (5, 3)], WHITE); R(d, 4, 22, W - 5, 24, WOOD); return im
item("trophy_case", "Trophy Case", "decor", 2, 1, [trophy_case()], ["vanity"], sparkle="gold", rooms=["penthouse", "lair"])

# ---------------- rooms and starter layouts ----------------
ROOMS = {
    "basement": dict(name="Mom's Basement", theme="basement", w=8, h=6, desks=3, rank=0, windows=[2], door=6),
    "cafe": dict(name="Corner Cafe Table", theme="cafe", w=10, h=7, desks=8, rank=1, windows=[1, 3, 6], door=9),
    "cowork": dict(name="CoWork Loft", theme="loft", w=14, h=9, desks=20, rank=2, windows=[1, 2, 5, 6], door=None, alias="loft"),
    "penthouse": dict(name="Glass Penthouse", theme="penthouse", w=18, h=11, desks=60, rank=3, windows=list(range(0, 18)), door=None),
    "volcano": dict(name="Volcano Lair", theme="lair", w=32, h=18, desks=200, rank=4, windows=[], door=26, alias="lair", lava=dict(row=9, bridge=[15, 16])),   # biggest by far: one zoom for every room
}
L = lambda *a: [dict(item=i, x=x, y=y) for i, x, y in a]
LAYOUTS = {
    "basement": L(("boiler", 0, 0), ("washer", 2, 0), ("desk_duo", 4, 3), ("beanbag_red", 7, 1), ("plant_small", 7, 5),
                  ("coffee_machine", 3, 0), ("floor_lamp", 0, 5), ("rug_blue", 3, 1), ("poster_moon", 4, 0), ("clock", 7, 0)),
    "cafe": L(("counter", 0, 0), ("coffee_machine", 3, 0), ("chalkboard", 4, 0), ("desk_duo", 0, 4), ("desk_duo", 3, 4), ("pod_4", 6, 3),
              ("cafe_table", 8, 1), ("cafe_table", 6, 1), ("plant_tall", 9, 1), ("monstera", 8, 6), ("plant_small", 5, 6), ("poster_ship", 7, 0), ("rug", 4, 1)),
    "cowork": L(("pod_4", 1, 2), ("pod_4", 6, 2), ("pod_4", 1, 6), ("pod_4", 6, 6), ("desk_duo", 11, 2), ("beanbag_red", 11, 6), ("beanbag_blue", 12, 6),
                ("sofa", 10, 5), ("coffee_machine", 0, 0), ("water_cooler", 11, 0), ("gpu_rack", 12, 0), ("gpu_rack", 13, 0), ("plant_tall", 0, 4), ("monstera", 13, 8),
                ("whiteboard", 7, 0), ("poster_ship", 3, 0), ("poster_wrapper", 9, 0), ("foosball", 11, 8), ("plant_small", 0, 8)),
    "penthouse": L(("pod_6", 1, 2), ("pod_6", 1, 6), ("pod_6", 8, 2), ("pod_6", 8, 6), ("sofa_velvet", 14, 2), ("armchair", 17, 3), ("rug", 14, 4),
                   ("marble_statue", 16, 0), ("gold_gpu", 17, 9), ("aquarium", 14, 8), ("coffee_machine", 0, 0), ("gpu_rack", 6, 0), ("gpu_rack", 7, 0),
                   ("plant_tall", 0, 10), ("monstera", 13, 0), ("globe", 15, 9), ("plant_small", 7, 10), ("agi_sign", 7, 0),
                   ("foosball", 3, 0), ("trophy_case", 9, 0), ("pickleball_court", 1, 9), ("pool_table", 9, 9),
                   ("red_carpet", 7, 2), ("red_carpet", 7, 5), ("grand_piano", 16, 6), ("champagne_tower", 13, 10)),
    "volcano": L(("control_desk", 14, 2), ("pod_6", 1, 6), ("pod_6", 8, 6), ("pod_6", 18, 6), ("pod_6", 25, 6), ("pod_6", 24, 3),      # north: command deck
                 ("pod_6", 1, 11), ("pod_6", 8, 11), ("pod_6", 18, 11), ("pod_6", 25, 11),                                          # south: across the lava
                 *[("server_cabinet", x, 1) for x in (0, 1, 2, 3, 28, 29, 30, 31)], ("gold_gpu", 12, 5), ("marble_statue", 19, 5),
                 ("pickleball_court", 1, 3), ("aquarium", 7, 1), ("coffee_machine", 11, 1), ("globe", 19, 2), ("throne", 21, 3), ("trophy_case", 22, 1),
                 ("big_screen", 14, 0), ("agi_sign", 4, 0), ("banner_wine", 12, 0), ("banner_wine", 19, 0), ("sconce", 11, 0), ("sconce", 20, 0),
                 ("red_carpet", 15, 6), ("red_carpet", 16, 6), ("red_carpet", 15, 10), ("red_carpet", 16, 10),
                 ("sofa_velvet", 14, 14), ("sofa_velvet", 17, 14), ("pingpong", 1, 15), ("foosball", 5, 16), ("pool_table", 9, 15), ("arcade", 13, 16), ("arcade", 14, 16),
                 ("grand_piano", 20, 15), ("champagne_tower", 23, 16), ("arcade", 28, 16), ("arcade", 29, 16), ("arcade", 30, 16),
                 ("plant_tall", 0, 17), ("monstera", 31, 17), ("monstera", 31, 8), ("plant_tall", 0, 10), ("water_cooler", 24, 1)),
}

# ---------------- pack ----------------
def main():
    names = sorted(FRAMES, key=lambda n: (-FRAMES[n].height, n))
    W, x, y, row, pos = 512, 0, 0, 0, {}
    for n in names:
        im = FRAMES[n]
        if x + im.width > W: x, y, row = 0, y + row + 1, 0
        pos[n] = (x, y); x += im.width + 1; row = max(row, im.height)
    H = y + row
    sheet = Image.new("RGBA", (W, H))
    bad = set()
    for n in names:
        im = FRAMES[n]; sheet.alpha_composite(im, pos[n])
        bad |= {c for _, c in im.getcolors(1 << 16) if c[3] and c[:3] + (255,) not in KPAL}
    assert not bad, f"colours outside the shared palette: {sorted(bad)[:8]}"
    sheet.save(os.path.join(ASSETS, "hq.png"))
    frames = {n: {"frame": {"x": pos[n][0], "y": pos[n][1], "w": FRAMES[n].width, "h": FRAMES[n].height}, "rotated": False, "trimmed": False,
                  "spriteSourceSize": {"x": 0, "y": 0, "w": FRAMES[n].width, "h": FRAMES[n].height}, "sourceSize": {"w": FRAMES[n].width, "h": FRAMES[n].height}} for n in names}
    json.dump({"frames": frames, "meta": {"image": "hq.png", "size": {"w": W, "h": H}, "scale": "1"}}, open(os.path.join(ASSETS, "hq.json"), "w"), separators=(",", ":"))
    for k, lay in LAYOUTS.items(): assert len(lay) <= 64 and all(e["item"] in ITEMS for e in lay), k
    json.dump({"tile": T, "wallRows": 3, "themes": THEMES, "rooms": ROOMS, "items": ITEMS, "layouts": LAYOUTS}, open(os.path.join(ASSETS, "hq_catalog.json"), "w"), indent=1)
    print(f"hq.png {W}x{H}: {len(FRAMES)} frames, {len(ITEMS)} items, {len(ROOMS)} rooms")

if __name__ == "__main__":
    main()
