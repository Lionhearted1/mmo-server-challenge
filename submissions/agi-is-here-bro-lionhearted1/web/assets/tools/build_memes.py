#!/usr/bin/env python3
"""Builds the meme reaction sheet: memes.png (16 rows x 3 frames of 28 x 28) + memes.json.
Original drawings in the Kenney palette with the shared #3f2631 outline, light from the top left.
The ids, moods and captions match render/memes.js (MEMES).
Your own meme images: put PNG / JPG / GIF files in assets/memes_custom/ (any size; each is fitted into 26 x 26 with an
outline, its colours kept) and, if you like, assets/memes_custom/list.json:
  [{ "file": "doge.png", "id": "doge", "moods": ["cheer", "win"], "caption": "SUCH WOW", "bar": true }]
Without list.json every image is used, with its file name as id and caption and the mood "custom". "bar": true puts it
on the emote bar (up to 10 buttons, keys 1-9 and 0; your memes come first). The script also writes render/memes_custom.js."""
import json, os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(HERE, "..")
S, FR = 28, 3
def hx(s): s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
OL = hx("3f2631"); INK = hx("262b44"); WHITE = hx("ffffff"); CREAM = hx("e9d4d0"); SKIN = hx("fcbc8f"); SKIN_D = hx("e19a65")
GREY_L = hx("c0cbdc"); GREY = hx("8b9bb4"); GREY_D = hx("5a6988"); SLATE = hx("4a5773")
GREEN_L = hx("84c669"); GREEN = hx("65a556"); GREEN_D = hx("479f4a"); GOLD = hx("fdbe53"); AMBER = hx("e38628")
RED = hx("e84537"); CORAL = hx("f28462"); PINK = hx("ff706d"); BLUE = hx("638bb6"); BLUE_L = hx("9daec7"); NAVY = hx("3d5782")
BROWN = hx("7b4d3e"); BROWN_L = hx("bd6c4a"); TAN = hx("eaa56c"); PLUM = hx("3d212d"); WINE = hx("763b36")

def ell(d, x0, y0, x1, y1, c): d.ellipse((x0, y0, x1, y1), fill=c)
def rect(d, x0, y0, x1, y1, c): d.rectangle((x0, y0, x1, y1), fill=c)
def px(d, pts, c):
    for p in pts: d.point(p, fill=c)
def line(d, pts, c): d.line(pts, fill=c, width=1)

def bald(d, c=CREAM, shade=GREY_L, y=4):
    ell(d, 5, y, 22, y + 19, c); ell(d, 15, y + 4, 22, y + 18, shade); ell(d, 6, y + 1, 19, y + 16, c)
def sad_eyes(d, y=11, c=OL):
    px(d, [(9, y), (10, y), (16, y), (17, y), (8, y - 2), (9, y - 2), (17, y - 2), (18, y - 2), (10, y - 3), (16, y - 3)], c)

def wojak(d, f):
    bald(d); sad_eyes(d); px(d, [(13, 13), (13, 14)], GREY); line(d, [(10, 18), (16, 18)], OL); px(d, [(9, 19), (17, 19)], OL)
    if f == 1: px(d, [(12, 18), (13, 18), (14, 18)], CREAM)
def crying(d, f):
    bald(d); sad_eyes(d); line(d, [(10, 18), (16, 18)], OL); px(d, [(9, 17), (17, 17)], OL)
    for x in (9, 17):
        for k in range(3): px(d, [(x, 12 + k * 2 + f), (x, 13 + k * 2 + f)], BLUE)
    px(d, [(9, 23 + f), (17, 22 + f)], BLUE_L)
def doomer(d, f):
    rect(d, 4, 20, 23, 27, INK); ell(d, 6, 6, 21, 23, CREAM); ell(d, 15, 9, 21, 22, GREY_L); ell(d, 7, 7, 18, 21, CREAM)
    ell(d, 5, 2, 22, 12, INK); rect(d, 5, 9, 22, 11, SLATE)
    rect(d, 8, 13, 11, 14, GREY_D); rect(d, 15, 13, 18, 14, GREY_D); px(d, [(9, 14), (16, 14)], OL); line(d, [(11, 19), (15, 19)], OL)
    if f: px(d, [(18, 1 + f), (19, 0 + f)], GREY_L)
def bloomer(d, f):
    bald(d, CREAM, GREY_L, 5)
    for i, x in enumerate(range(6, 23, 4)): ell(d, x - 1, 2 + (i % 2), x + 2, 5 + (i % 2), [PINK, GOLD, CORAL, GOLD, PINK][i]); px(d, [(x, 3 + (i % 2))], WHITE)
    px(d, [(9, 12), (10, 11), (11, 12), (16, 12), (17, 11), (18, 12)], OL); line(d, [(10, 18), (16, 18)], OL); px(d, [(9, 17), (17, 17)], OL)
    if f == 1: px(d, [(7, 15), (19, 15)], CORAL)
def npc(d, f):
    bald(d, GREY_L, GREY, 4); px(d, [(9, 12), (17, 12)] if f != 2 else [(9, 13), (17, 13)], OL); line(d, [(11, 18), (15, 18)], OL); px(d, [(13, 14), (13, 15)], GREY)
def chad(d, f):
    d.polygon([(6, 7), (21, 7), (22, 18), (18, 25), (9, 25), (5, 18)], fill=SKIN); d.polygon([(16, 8), (21, 7), (22, 18), (18, 25), (15, 25)], fill=SKIN_D)
    rect(d, 5, 3, 22, 8, GOLD); rect(d, 5, 3, 22, 4, hx("f7c282")); px(d, [(6, 9), (21, 9)], GOLD)
    d.polygon([(7, 19), (20, 19), (18, 25), (9, 25)], fill=AMBER); line(d, [(10, 21), (17, 21)], SKIN_D)
    rect(d, 8, 12, 11, 13, WHITE); rect(d, 16, 12, 19, 13, WHITE); px(d, [(10, 13), (18, 13)], OL); line(d, [(8, 11), (11, 11)], AMBER); line(d, [(16, 11), (19, 11)], AMBER)
    if f == 1: px(d, [(22, 4), (23, 3), (24, 4), (23, 5)], WHITE)
def frog(d, f):
    ell(d, 3, 8, 24, 25, GREEN); ell(d, 4, 9, 18, 22, GREEN_L); ell(d, 5, 4, 12, 12, GREEN_L); ell(d, 15, 4, 22, 12, GREEN)
    rect(d, 7, 7, 10, 9, WHITE); rect(d, 17, 7, 20, 9, WHITE); rect(d, 7, 7, 10, 7, GREEN_D); rect(d, 17, 7, 20, 7, GREEN_D)
    px(d, [(9, 9), (19, 9)] if f != 1 else [(8, 9), (18, 9)], OL)
    line(d, [(7, 18), (19, 18)], OL); line(d, [(19, 17), (21, 16)], OL); line(d, [(8, 19), (18, 19)], WINE)
def galaxy(d, f):
    ell(d, 4, 4, 23, 19, PINK); ell(d, 5, 5, 18, 15, CORAL)
    for x in (9, 13, 17): line(d, [(x, 6), (x - 1, 10), (x + 1, 14)], WINE)
    rect(d, 11, 19, 16, 24, GREY_D); rect(d, 9, 24, 18, 26, GREY_D)
    stars = [[(2, 3), (24, 6), (3, 18)], [(24, 2), (2, 10), (23, 20)], [(5, 1), (25, 13), (1, 22)]][f]
    for x, y in stars: px(d, [(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], GOLD)
def clown(d, f):
    bald(d, WHITE, GREY_L)
    ell(d, 2, 5, 8, 13, RED); ell(d, 19, 5, 25, 13, RED); ell(d, 11, 12, 15, 16, RED); px(d, [(12, 13)], WHITE)
    px(d, [(8, 10), (9, 9), (17, 9), (18, 10)], BLUE); px(d, [(9, 11), (17, 11)], OL)
    d.arc((8, 14, 18, 21), 20, 160, fill=RED); px(d, [(13, 22)], RED)
    if f == 1: px(d, [(5, 3), (21, 3)], GOLD)
def sweat(d, f):
    rect(d, 3, 22, 11, 26, GREY_D); rect(d, 4, 22, 10, 24, RED if f != 1 else CORAL); rect(d, 16, 22, 24, 26, GREY_D); rect(d, 17, 22, 23, 24, RED if f != 2 else CORAL)
    ell(d, 6, 2, 21, 19, SKIN); ell(d, 15, 5, 21, 18, SKIN_D); ell(d, 7, 3, 17, 15, SKIN)
    rect(d, 9, 9, 11, 11, WHITE); rect(d, 15, 9, 17, 11, WHITE); px(d, [(10, 10), (16, 10)], OL); line(d, [(11, 15), (15, 15)], OL)
    for k, (x, y) in enumerate([(5, 6), (22, 8), (6, 13)]): px(d, [(x, y + (k + f) % 3), (x, y + 1 + (k + f) % 3)], BLUE)
def fine(d, f):
    for i, x in enumerate(range(1, 27, 4)):
        h = 6 + ((i * 5 + f * 3) % 5); d.polygon([(x, 27), (x + 2, 27 - h), (x + 4, 27)], fill=AMBER if i % 2 else RED); px(d, [(x + 2, 25)], GOLD)
    ell(d, 7, 6, 20, 18, TAN); ell(d, 4, 7, 9, 15, BROWN_L); ell(d, 18, 7, 23, 15, BROWN_L); rect(d, 6, 3, 21, 6, BROWN); rect(d, 9, 0, 18, 3, BROWN)
    px(d, [(11, 11), (16, 11)], OL); ell(d, 12, 13, 15, 15, OL); line(d, [(11, 16), (16, 16)], WINE)
    rect(d, 20, 15, 23, 19, WHITE); rect(d, 21, 14, 22, 14, GREY_L)
def money(d, f):
    ell(d, 5, 4, 22, 22, SKIN); ell(d, 15, 7, 22, 21, SKIN_D); ell(d, 6, 5, 18, 18, SKIN)
    for x in (10, 17):
        line(d, [(x - 1, 9), (x + 1, 9)], GREEN_D); px(d, [(x - 1, 10)], GREEN_D); line(d, [(x - 1, 11), (x + 1, 11)], GREEN_D); px(d, [(x + 1, 12)], GREEN_D); line(d, [(x - 1, 13), (x + 1, 13)], GREEN_D); line(d, [(x, 8), (x, 14)], GREEN_D)
    d.arc((9, 13, 18, 20), 10, 170, fill=OL)
    for k in range(3):
        x, y = (2 + k * 9 + f * 3) % 24, 24 - ((k * 3 + f * 2) % 4); rect(d, x, y, x + 3, y + 1, GREEN_L)
def skull(d, f):
    ell(d, 5, 3, 22, 19, WHITE); ell(d, 15, 5, 22, 18, GREY_L); rect(d, 9, 17, 18, 22, WHITE); rect(d, 15, 17, 18, 22, GREY_L)
    ell(d, 7, 9, 11, 13, OL); ell(d, 16, 9, 20, 13, OL); px(d, [(13, 14), (14, 14), (13, 15)], OL)
    for x in (10, 13, 16): line(d, [(x, 19), (x, 22)], OL)
    if f: px(d, [(9, 11), (18, 11)], RED if f == 1 else WINE)
def rocket(d, f):
    d.polygon([(13, 1), (18, 8), (18, 19), (9, 19), (9, 8)], fill=WHITE); d.polygon([(15, 3), (18, 8), (18, 19), (15, 19)], fill=GREY_L)
    d.polygon([(13, 1), (16, 4), (11, 4)], fill=RED); ell(d, 11, 8, 15, 12, BLUE); px(d, [(12, 9)], BLUE_L)
    d.polygon([(9, 13), (5, 20), (9, 19)], fill=RED); d.polygon([(18, 13), (22, 20), (18, 19)], fill=RED)
    h = [4, 6, 5][f]; d.polygon([(10, 20), (17, 20), (13, 20 + h + 2)], fill=AMBER); d.polygon([(11, 20), (16, 20), (13, 20 + h)], fill=GOLD)
def chart(d, f):
    rect(d, 2, 3, 25, 25, INK); line(d, [(4, 23), (24, 23)], GREY_D); line(d, [(4, 5), (4, 23)], GREY_D)
    pts = [(5, 8), (9, 6), (12, 9), (15, 8), (18, 14), (21, 19 + f), (24, 22 + min(f, 1))]
    d.line(pts, fill=RED, width=2); x, y = pts[-1]; px(d, [(x - 2, y - 1), (x - 1, y), (x, y + 1)], RED)
    if f == 2: px(d, [(22, 4), (23, 5), (24, 4)], CORAL)
def blown(d, f):
    ell(d, 5, 9, 22, 26, SKIN); ell(d, 15, 12, 22, 25, SKIN_D); ell(d, 6, 10, 18, 22, SKIN)
    ell(d, 8, 15, 11, 18, WHITE); ell(d, 16, 15, 19, 18, WHITE); px(d, [(9, 16), (17, 16)], OL); ell(d, 11, 20, 15, 24, OL)
    r = [5, 7, 6][f]; cx = 13
    for k, c in enumerate([AMBER, GOLD, WHITE]): ell(d, cx - r + k * 2, 8 - r + k, cx + r - k * 2, 10 - k, c)
    for x, y in [(3, 2), (23, 3), (6, 0)][f:] + [(20, 0)]: px(d, [(x, y), (x + 1, y)], GOLD)

USE_DRAWN = False   # True adds the drawn pixel memes below to the sheet
DRAWN = [  # id, draw, moods, caption
    ("wojak", wojak, ["neutral", "behind"], "IT IS WHAT IT IS"), ("crying", crying, ["lose", "gasp", "behind"], "MY RUNWAY"),
    ("doomer", doomer, ["gasp", "lose"], "WE ARE SO BACK? NO"), ("bloomer", bloomer, ["cheer", "win"], "WE ARE SO BACK"),
    ("npc", npc, ["neutral"], "SYNERGY.EXE"), ("chad", chad, ["win", "ahead", "cheer"], "YES I RAISED"),
    ("smug_frog", frog, ["win", "ahead"], "CALLED IT"), ("galaxy_brain", galaxy, ["cheer"], "BIG BRAIN"),
    ("clown", clown, ["gasp", "lose"], "PRE-REVENUE"), ("sweating", sweat, ["behind", "gasp"], "PIVOT OR PANIC"),
    ("this_is_fine", fine, ["gasp", "lose", "behind"], "THIS IS FINE"), ("money_eyes", money, ["cheer", "win"], "TAKE MY MONEY"),
    ("skull", skull, ["lose", "gasp"], "I AM DEAD"), ("rocket", rocket, ["cheer", "ahead", "win"], "TO THE MOON"),
    ("crash_chart", chart, ["gasp", "lose", "behind"], "NUMBER GO DOWN"), ("mind_blown", blown, ["cheer", "win"], "MIND BLOWN"),
]

MEMES = DRAWN if USE_DRAWN else []

def outline(im):
    a = im.load(); o = im.copy(); q = o.load()
    for y in range(S):
        for x in range(S):
            if a[x, y][3]: continue
            if any(0 <= x + dx < S and 0 <= y + dy < S and a[x + dx, y + dy][3] and a[x + dx, y + dy][:3] != OL[:3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                q[x, y] = OL
    return o

CUSTOM = os.path.join(ASSETS, "memes_custom")
HD, HD_FIT = 96, 94                                           # memes_hd.png: one sharp copy of each custom image per 96 x 96 cell
def custom_memes():
    """Your own images from assets/memes_custom/: [(id, image, moods, caption, bar)]."""
    if not os.path.isdir(CUSTOM): return []
    lst = os.path.join(CUSTOM, "list.json")
    if os.path.exists(lst): rows = json.load(open(lst))
    else: rows = [{"file": f} for f in sorted(os.listdir(CUSTOM)) if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif"))]
    out, seen = [], {m[0] for m in MEMES}
    for r in rows:
        mid = "".join(c if c.isalnum() else "_" for c in r.get("id") or os.path.splitext(r["file"])[0]).lower()
        if mid in seen: raise SystemExit(f"meme id '{mid}' is used twice")
        seen.add(mid)
        src = Image.open(os.path.join(CUSTOM, r["file"])).convert("RGBA")
        k = min(26 / src.width, 26 / src.height); w, h = max(1, round(src.width * k)), max(1, round(src.height * k))
        small = src.resize((w, h), Image.NEAREST if k >= 1 else Image.LANCZOS)
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); x0, y0 = (S - w) // 2, S - 1 - h
        if small.getextrema()[3][0] < 255:                    # see-through picture: hard edges, outline follows its shape
            small.putalpha(small.getchannel("A").point(lambda v: 255 if v >= 128 else 0))
            im.alpha_composite(small, (x0, y0)); im = outline(im)
        else:                                                 # solid picture (photo, screenshot): a 1 px frame around it
            ImageDraw.Draw(im).rectangle((x0 - 1, y0 - 1, x0 + w, y0 + h), fill=OL); im.alpha_composite(small, (x0, y0))
        k = min(HD_FIT / src.width, HD_FIT / src.height); hd = src.resize((max(1, round(src.width * k)), max(1, round(src.height * k))), Image.LANCZOS)
        cap = (r.get("caption") or mid.replace("_", " ")).upper()
        out.append((mid, im, r.get("moods") or ["custom"], "".join(c for c in cap if 32 <= ord(c) < 127)[:24], bool(r.get("bar")), hd))
    return out

def main():
    custom = custom_memes()
    sheet = Image.new("RGBA", (S * FR, S * (len(MEMES) + len(custom))), (0, 0, 0, 0)); meta = []
    for row, (mid, fn, moods, cap) in enumerate(MEMES):
        for f in range(FR):
            im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); fn(ImageDraw.Draw(im), f)
            im = outline(im); sheet.paste(im, (f * S, row * S))
        meta.append({"id": mid, "row": row, "moods": moods, "caption": cap})
    hd_sheet = Image.new("RGBA", (HD, HD * max(1, len(custom))), (0, 0, 0, 0))
    for k, (mid, im, moods, cap, bar, hd) in enumerate(custom):
        row = len(MEMES) + k
        for f in range(FR): sheet.paste(im, (f * S, row * S))
        hd_sheet.alpha_composite(hd, ((HD - hd.width) // 2, k * HD + HD - 1 - hd.height))
        meta.append({"id": mid, "row": row, "moods": moods, "caption": cap, "custom": True, "bar": bar, "hd": k})
    with open(os.path.join(ASSETS, "..", "render", "memes_custom.js"), "w") as fh:
        fh.write("// Written by assets/tools/build_memes.py from assets/memes_custom/ (your own meme images). Do not edit by hand.\n")
        fh.write("export const CUSTOM_MEMES = " + json.dumps([[m, " ".join(mo), c, k] for k, (m, _, mo, c, _, _) in enumerate(custom)]) + ";\n")
        fh.write("export const USE_DRAWN = " + ("true" if USE_DRAWN else "false") + ";\n")
        fh.write("export const CUSTOM_BAR = " + json.dumps([m for m, _, _, _, b, _ in custom if b]) + ";\n")
    sheet.save(os.path.join(ASSETS, "memes.png"))
    hd_path = os.path.join(ASSETS, "memes_hd.png")
    if custom: hd_sheet.save(hd_path)
    elif os.path.exists(hd_path): os.remove(hd_path)
    with open(os.path.join(ASSETS, "memes.json"), "w") as fh:
        json.dump({"size": [S, S], "frames": FR, "memes": meta}, fh, indent=1)

if __name__ == "__main__":
    main()
