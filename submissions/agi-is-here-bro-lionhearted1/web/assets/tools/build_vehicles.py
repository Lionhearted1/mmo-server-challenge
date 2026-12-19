#!/usr/bin/env python3
"""Vehicles for the city traffic, drawn here in the shared palette with the packs' outline, as
the packs have no top-down cars. Each type in 4 directions x 2 frames (wheel flicker):
  '<type>_<right|left|down|up>_<0|1>'   horizontal ~2 x 1 cells, vertical ~1 x 2 cells (bus and limo longer).
Outputs vehicles.png + vehicles.json (Phaser atlas) and vehicles_meta.json ({ type: { len (px), kind } }).
Run:  python3 tools/build_vehicles.py
"""
import json, os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from people_art import outline, hx

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
GLASS, GLASS_HI, TYRE, HUB = hx("3d5782"), hx("9daec7"), hx("3d212d"), hx("8b9bb4")
HEAD, TAIL, WHITE, DARK = hx("fdbe53"), hx("e84537"), hx("ffffff"), hx("262b44")
RAMP = {   # light, mid, dark
    "red": ("ff706d", "e84537", "c34b35"), "blue": ("9daec7", "638bb6", "4f749c"), "green": ("8bd87d", "65a556", "479f4a"),
    "grey": ("c0cbdc", "8b9bb4", "5a6988"), "white": ("ffffff", "e9d4d0", "c1ccdd"), "yellow": ("fdbe53", "e38628", "bd6c4a"),
    "orange": ("eba66c", "e38628", "c34b35"), "black": ("52607c", "3d212d", "262b44"), "teal": ("76e4ff", "009adc", "3d5782"),
    "pink": ("ff706d", "c19c94", "97695a"), "gold": ("f7c282", "fdbe53", "e38628"),
}
# type: length px, colour, cabin (start, end) as fractions of the length from the back, extras
TYPES = {
    "sedan_red": (26, "red", (0.16, 0.76), ()), "sedan_blue": (26, "blue", (0.16, 0.76), ()), "sedan_green": (26, "green", (0.16, 0.76), ()),
    "sedan_grey": (26, "grey", (0.16, 0.76), ()), "hatch_orange": (22, "orange", (0.06, 0.74), ()), "hatch_teal": (22, "teal", (0.06, 0.74), ()),
    "taxi": (26, "yellow", (0.16, 0.76), ("sign",)), "robotaxi": (26, "white", (0.16, 0.78), ("dome", "stripe")),
    "van": (30, "white", (0.05, 0.78), ("stripe",)), "foodtruck": (32, "pink", (0.02, 0.62), ("awning", "box")),
    "bus": (46, "orange", (0.03, 0.97), ("windows",)), "limo": (42, "black", (0.18, 0.80), ("windows",)),
    "scooter": (12, "red", None, ("rider",)),
    "sports_red": (24, "red", (0.26, 0.70), ("low",)), "supercar_gold": (26, "gold", (0.28, 0.70), ("low", "spoiler")),
}
# status tiers, like the player ranks: 0 beaters, 1 everyday, 2 exec (cyan aura), 3 unicorn (gold aura)
TIER = {"scooter": 0, "hatch_orange": 0, "hatch_teal": 0, "sedan_red": 1, "sedan_blue": 1, "sedan_green": 1, "sedan_grey": 1, "taxi": 1,
        "van": 1, "foodtruck": 1, "bus": 1, "robotaxi": 2, "sports_red": 2, "limo": 3, "supercar_gold": 3}

def side(L, col, cab, ex, f):
    """Facing right, in the city's 3/4 view: the roof and bonnet from above plus the near side (windows, doors),
    wheels under it. Canvas (L + 2) x 18."""
    lt, md, dk = (hx(c) for c in RAMP[col]); im = Image.new("RGBA", (L + 2, 18)); d = ImageDraw.Draw(im)
    if cab is None:                                                   # scooter with its rider
        d.rectangle([2, 9, L - 1, 12], fill=md); d.line([(2, 12), (L - 1, 12)], fill=dk); d.rectangle([L - 3, 6, L - 2, 10], fill=dk)
        for x in (2, L - 4): d.rectangle([x, 12, x + 2, 15], fill=TYRE); d.point((x + 1, 13 + f), fill=HUB)
        d.rectangle([4, 4, 7, 9], fill=hx("3d5782")); d.rectangle([4, 0, 8, 3], fill=lt); d.line([(4, 0), (8, 0)], fill=WHITE); d.point((8, 2), fill=GLASS_HI)
        d.point((L - 1, 9), fill=HEAD)
        return outline(im)
    deck, belt, sill = 5, 9, 13                                       # bonnet/boot top from row 5, side panel 9..13
    c0, c1 = 1 + round(cab[0] * (L - 1)), 1 + round(cab[1] * (L - 1))
    tall = "box" in ex or "windows" in ex
    roof_y = 1 if tall else 2
    for x in ([3, L - 7] if L < 40 else [3, 10, L - 8]):             # wheels behind the panel
        d.rectangle([x, sill - 1, x + 3, sill + 3], fill=TYRE); d.point((x + 1 + f, sill + 1), fill=HUB)
    d.rectangle([1, deck, L, belt - 1], fill=lt)                      # bonnet and boot, seen from above
    d.rectangle([1, belt, L, sill], fill=md)                          # the side facing us: shaded darker towards the ground
    for x in range(1, L + 1): d.point((x, sill - 2), fill=dk if x % 2 else md)
    d.rectangle([1, sill - 1, L, sill], fill=dk)
    roof = hx("e9d4d0") if col == "white" else (hx("8b9bb4") if col == "black" else lt)
    if "box" in ex:                                                   # food truck: a tall box with a striped awning roof
        d.rectangle([c0, roof_y, c1, belt - 1], fill=md)
        for x in range(c0, c1 + 1): d.line([(x, roof_y), (x, roof_y + 3)], fill=WHITE if (x // 2) % 2 else TAIL)
        d.rectangle([c0 + 3, belt - 2, c1 - 3, belt + 2], fill=DARK); d.rectangle([c0 + 4, belt - 1, c1 - 4, belt + 1], fill=HEAD)
        d.rectangle([c1 + 1, deck - 2, c1 + 3, belt - 1], fill=GLASS); d.point((c1 + 1, deck - 2), fill=GLASS_HI)
    elif "windows" in ex:                                             # bus / limo: long roof, a row of side windows
        d.rectangle([c0, roof_y, c1, belt - 1], fill=md); d.rectangle([c0, roof_y, c1, roof_y + 2], fill=roof); d.line([(c0, roof_y), (c1, roof_y)], fill=WHITE)
        for x in range(c0 + 2, c1 - 3, 5): d.rectangle([x, roof_y + 4, x + 3, belt - 1], fill=GLASS); d.point((x, roof_y + 4), fill=GLASS_HI)
        d.rectangle([c1 - 2, roof_y + 3, c1, belt - 1], fill=GLASS)
        if L > 44: d.line([(c0 + 1, sill - 2), (c1 - 1, sill - 2)], fill=lt)
    else:                                                             # a car: a tall cabin, steep glass, big side windows
        d.rectangle([1, deck, L, belt - 1], fill=md); d.line([(1, deck), (L, deck)], fill=lt)              # bonnet and boot: below the roof
        top, sl = (2, 3) if "low" in ex else (0, 1)                       # low cars: lower roof, longer sloped glass
        d.polygon([(c0 + 2, top), (c1 - 2, top), (c1 + sl, deck + 1), (c0 - sl, deck + 1)], fill=GLASS)          # cabin, glass all round
        d.rectangle([c0 + 2, top, c1 - 2, top + 2], fill=roof); d.line([(c0 + 3, top), (c1 - 3, top)], fill=WHITE)     # roof
        d.rectangle([c0, top + 3, c1 - 1, belt - 1], fill=GLASS); d.point((c1 - 2, top + 3), fill=GLASS_HI)
        d.line([(c0, belt - 1), (c1, belt - 1)], fill=md)                                                  # window sill
        mid = (c0 + c1) // 2; d.line([(mid, min(top + 3, belt - 1)), (mid, sill - 1)], fill=dk)                                 # door pillar + seam
        d.line([(c1, top + 3), (c1 + 1, deck + 1)], fill=dk); d.line([(c0 - 1, deck + 1), (c0 + 1, top + 3)], fill=dk)  # A and C pillars
        if "spoiler" in ex: d.rectangle([1, deck - 3, 4, deck - 2], fill=dk); d.line([(2, deck - 1), (2, deck)], fill=dk)
    if "stripe" in ex: d.line([(1, belt + 2), (L, belt + 2)], fill=hx("009adc"))
    if "sign" in ex: d.rectangle([(c0 + c1) // 2 - 2, 0, (c0 + c1) // 2 + 1, 1], fill=WHITE); d.point(((c0 + c1) // 2 - 1, 0), fill=TAIL)
    if "dome" in ex: d.rectangle([(c0 + c1) // 2 - 2, 0, (c0 + c1) // 2 + 1, 1], fill=DARK); d.point(((c0 + c1) // 2 - 1 + f, 0), fill=hx("76e4ff"))
    d.line([(1, belt), (L, belt)], fill=dk)                           # thin crease where the top meets the side
    d.line([(1, belt), (1, sill)], fill=dk); d.line([(L, belt), (L, sill)], fill=dk)                     # side panel ends
    d.rectangle([L, belt + 1, L, belt + 2], fill=HEAD); d.rectangle([1, belt + 1, 1, belt + 2], fill=TAIL)
    return outline(im)

def end(L, col, cab, ex, f, front):
    """Facing down (front = True, we see the bonnet and headlights) or up (the boot and tail lights).
    Canvas 16 x (L * 0.8 + 4), wheels sticking out at both sides."""
    lt, md, dk = (hx(c) for c in RAMP[col]); H = round(L * 0.8) + 4; im = Image.new("RGBA", (16, H)); d = ImageDraw.Draw(im)
    if cab is None:
        d.rectangle([7, 2, 8, H - 2], fill=md); d.rectangle([6, 1, 9, 2], fill=dk)
        for y in (2, H - 4): d.rectangle([7, y, 8, y + 2], fill=TYRE)
        d.rectangle([5, H // 2 - 4, 10, H // 2 + 1], fill=hx("3d5782")); d.rectangle([5, H // 2 - 7, 10, H // 2 - 4], fill=lt)
        if front: d.point((7, H - 2), fill=HEAD)
        return outline(im)
    x0, x1, y0, y1 = 2, 13, 1, H - 2
    for y in ([y0 + 2, y1 - 6] if L < 40 else [y0 + 2, y0 + (y1 - y0) // 2 - 2, y1 - 6]):
        for x in (x0 - 1, x1): d.rectangle([x, y, x + 1, y + 3], fill=TYRE)
        d.point((x0 - 1, y + 1 + f), fill=HUB); d.point((x1 + 1, y + 1 + f), fill=HUB)
    d.rectangle([x0, y0, x1, y1], fill=md); d.line([(x0, y0), (x0, y1)], fill=lt); d.line([(x1, y0), (x1, y1)], fill=dk)
    d.rectangle([x0, y1 - 4, x1, y1], fill=md); d.line([(x0, y1 - 4), (x1, y1 - 4)], fill=lt); d.line([(x0, y1), (x1, y1)], fill=dk)   # the face we look at
    d.rectangle([7, y1 - 2, 8, y1 - 1], fill=WHITE if front else HEAD)                                                              # number plate
    a, b = cab if front else (1 - cab[1], 1 - cab[0])                 # cabin span, measured from the sprite's bottom
    c0, c1 = y0 + round((1 - b) * (y1 - 5 - y0)), y0 + round((1 - a) * (y1 - 5 - y0))
    roof = hx("e9d4d0") if col == "white" else (hx("8b9bb4") if col == "black" else lt)
    near, far = (c1 - 2, c0) if front else (c1 - 1, c0 - 1)          # windshield towards us when facing down
    d.rectangle([x0 + 1, max(y0, far), x1 - 1, max(y0, far) + 1], fill=GLASS)
    d.rectangle([x0 + 1, near, x1 - 1, near + 2], fill=GLASS); d.point((x0 + 2, near), fill=GLASS_HI)
    d.rectangle([x0 + 1, max(y0, far) + 2, x1 - 1, near - 1], fill=roof)
    if "windows" in ex or "box" in ex:
        for y in range(max(y0, far) + 3, near - 1, 4):
            d.line([(x0, y), (x0, y + 2)], fill=GLASS); d.line([(x1, y), (x1, y + 2)], fill=GLASS)
        if "box" in ex:
            for y in range(max(y0, far) + 2, near - 1, 2): d.line([(x0 + 2, y), (x1 - 2, y)], fill=WHITE if (y // 2) % 2 else TAIL)
    else:
        d.line([(x0 + 1, max(y0, far) + 2), (x1 - 1, max(y0, far) + 2)], fill=WHITE)
    hood = (near + 3, y1 - 5) if front else (y0, max(y0, far) - 1)
    if hood[1] >= hood[0]: d.line([((x0 + x1) // 2, hood[0]), ((x0 + x1) // 2, hood[1])], fill=lt)
    if "stripe" in ex: d.line([(x0, y0 + 2), (x0, y1 - 3)], fill=hx("009adc")); d.line([(x1, y0 + 2), (x1, y1 - 3)], fill=hx("009adc"))
    if "sign" in ex: d.rectangle([6, (c0 + c1) // 2 - 1, 9, (c0 + c1) // 2], fill=WHITE); d.point((7, (c0 + c1) // 2 - 1), fill=TAIL)
    if "dome" in ex: d.rectangle([6, (c0 + c1) // 2 - 1, 9, (c0 + c1) // 2 + 1], fill=DARK); d.point((7 + f, (c0 + c1) // 2), fill=hx("76e4ff"))
    lamp = HEAD if front else TAIL
    d.rectangle([x0, y1 - 3, x0 + 1, y1 - 2], fill=lamp); d.rectangle([x1 - 1, y1 - 3, x1, y1 - 2], fill=lamp)
    return outline(im)

def add_doors(name, L, col, cab):
    """'<type>_<dir>_door': the near front door swung open towards us (for getting in and out)."""
    lt, md, dk = (hx(c) for c in RAMP[col]); c0, c1 = 1 + round(cab[0] * (L - 1)), 1 + round(cab[1] * (L - 1)); mid = (c0 + c1) // 2
    r = IMG[f"{name}_right_0"].copy(); d = ImageDraw.Draw(r)
    d.rectangle([mid + 1, 9, c1 - 1, 12], fill=DARK)                                   # the dark doorway
    d.polygon([(c1 - 1, 9), (c1 + 3, 11), (c1 + 3, 17), (c1 - 1, 14)], fill=md); d.line([(c1 - 1, 9), (c1 + 3, 11)], fill=lt)
    d.line([(c1 + 3, 11), (c1 + 3, 17)], fill=dk); d.point((c1 + 1, 13), fill=GLASS_HI)
    IMG[f"{name}_right_door"] = outline(r); IMG[f"{name}_left_door"] = IMG[f"{name}_right_door"].transpose(Image.FLIP_LEFT_RIGHT)
    for dn in ("down", "up"):                                                          # the door sticks out on the left side
        im = IMG[f"{name}_{dn}_0"]; w = Image.new("RGBA", (im.width + 4, im.height)); w.alpha_composite(im, (4, 0)); d = ImageDraw.Draw(w)
        y = im.height // 2 - 2; d.rectangle([5, y, 6, y + 4], fill=DARK); d.polygon([(5, y), (1, y + 1), (1, y + 6), (5, y + 5)], fill=md); d.line([(1, y + 1), (1, y + 6)], fill=lt)
        IMG[f"{name}_{dn}_door"] = outline(w)

IMG, META = {}, {}
for name, (L, col, cab, ex) in TYPES.items():
    META[name] = {"len": L}
    for f in (0, 1):
        r = side(L, col, cab, ex, f)
        IMG[f"{name}_right_{f}"] = r; IMG[f"{name}_left_{f}"] = r.transpose(Image.FLIP_LEFT_RIGHT)
        IMG[f"{name}_down_{f}"] = end(L, col, cab, ex, f, True); IMG[f"{name}_up_{f}"] = end(L, col, cab, ex, f, False)
    META[name]["tier"] = TIER[name]
    if cab is not None and "windows" not in ex and "box" not in ex: add_doors(name, L, col, cab)

# ---------- aircraft (Job 5): seen straight from above, 8 headings, plus a ground shadow per heading ----------
# Drawn facing east at 4x with smooth shapes, rotated, then sampled back to 1x, snapped to the palette and outlined.
#   '<type>_a<0-7>_<0|1>'  heading index 0 = east, then clockwise in 45 degree steps (1 = south-east, 2 = south ...)
#   '<type>_s<0-7>'        the shadow silhouette (tinted dark and faded in code)
KPAL = sorted({px[:3] for p in ("kenney-tiny-town", "kenney-tiny-city")
               for px in Image.open(os.path.join(OUT, "sources", p, "Tilemap/tilemap_packed.png")).convert("RGBA").getdata() if px[3]})
def snap(im):
    px = im.load(); memo = {}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a < 128: px[x, y] = (0, 0, 0, 0); continue
            c = (r, g, b)
            if c not in memo: memo[c] = min(KPAL, key=lambda k: (k[0] - r) ** 2 * 3 + (k[1] - g) ** 2 * 4 + (k[2] - b) ** 2 * 2)
            px[x, y] = (*memo[c], 255)
    return im
Q = 4
def plane(w, h, fn):
    im = Image.new("RGBA", (w * Q, h * Q)); fn(ImageDraw.Draw(im), w * Q, h * Q); return im
def P(d, pts, c): d.polygon([(x * Q, y * Q) for x, y in pts], fill=hx(c) if isinstance(c, str) else c)
def E(d, box, c): d.ellipse([v * Q for v in box], fill=hx(c) if isinstance(c, str) else c)
def jet(d, W, H, body="ffffff", wing="c0cbdc", line="fdbe53"):   # "Unicorn One" bizjet: swept wings, T-tail, cheatline
    P(d, [(12, 3), (17, 3), (13, 10), (10, 10)], wing); P(d, [(12, 21), (17, 21), (13, 14), (10, 14)], wing)              # wings
    P(d, [(1, 9), (4, 9), (3, 11), (1, 11)], wing); P(d, [(1, 13), (4, 13), (3, 15), (1, 15)], wing)                      # tailplane
    E(d, (1, 9.5, 29, 14.5), body); P(d, [(3, 11.5), (27, 11.5), (27, 12.5), (3, 12.5)], line)                            # body, stripe
    P(d, [(25, 10.5), (28, 11.2), (28, 12.8), (25, 13.5)], "3d5782")                                                      # cockpit
    for x in range(8, 23, 3): E(d, (x, 10.2, x + 1, 11.2), "3d5782")
def jet_gold(d, W, H): jet(d, W, H, "fdbe53", "f7c282", "ffffff")       # the unicorn tier: all gold
def prop(d, W, H):          # "Seed Round" prop plane: red with white wings
    P(d, [(10, 1), (15, 1), (15, 21), (10, 21)], "ffffff"); P(d, [(10, 1), (15, 1), (15, 3), (10, 3)], "e84537"); P(d, [(10, 19), (15, 19), (15, 21), (10, 21)], "e84537")
    P(d, [(1, 7), (4, 7), (4, 15), (1, 15)], "ffffff"); E(d, (1, 8.5, 22, 13.5), "e84537"); E(d, (13, 9.5, 17, 12.5), "3d5782")
    E(d, (20, 9.8, 23, 12.2), "8b9bb4")
def heli(d, W, H, body="e38628", tail="c34b35"):    # "Hype Heli": bubble cabin, tail boom, skids
    P(d, [(5, 4), (18, 4), (18, 5), (5, 5)], "52607c"); P(d, [(5, 15), (18, 15), (18, 16), (5, 16)], "52607c")              # skids
    P(d, [(0, 9), (9, 9), (9, 11), (0, 11)], body); P(d, [(0, 7), (2, 7), (2, 13), (0, 13)], tail)                         # boom, tail
    E(d, (7, 5, 21, 15), body); E(d, (14, 6.5, 20.5, 13.5), "3d5782"); E(d, (15, 7, 17, 9), "9daec7")
def heli_black(d, W, H): heli(d, W, H, "3d212d", "fdbe53")              # exec heli: black with a gold tail
def drone(d, W, H):         # "AGI Air Taxi": white pod with 4 rotor arms, teal trim
    for cx, cy in ((4, 4), (4, 16), (16, 4), (16, 16)):
        P(d, [(10, 10), (cx, cy - 1), (cx + 1, cy), (10, 10.5)], "8b9bb4"); E(d, (cx - 3, cy - 3, cx + 3, cy + 3), "c0cbdc"); E(d, (cx - 1, cy - 1, cx + 1, cy + 1), "52607c")
    E(d, (5, 6, 16, 14), "ffffff"); E(d, (11, 7.5, 15.5, 12.5), "3d5782"); P(d, [(5.5, 9.5), (13, 9.5), (13, 10.5), (5.5, 10.5)], "009adc")
def blimp(d, W, H):         # "Hype Blimp": a silver envelope with a gold banner and fins
    P(d, [(1, 2), (6, 6), (6, 14), (1, 18)], "8b9bb4"); E(d, (2, 4, 39, 16), "c0cbdc"); E(d, (4, 5, 37, 9), "ffffff")
    P(d, [(12, 8), (28, 8), (28, 12), (12, 12)], "fdbe53"); P(d, [(13, 9.5), (27, 9.5), (27, 10.5), (13, 10.5)], "e38628")
    E(d, (17, 15, 23, 17), "52607c")
AIR = {"jet": (30, 24, jet), "jet_gold": (30, 24, jet_gold), "prop": (24, 22, prop), "heli": (22, 20, heli), "heli_black": (22, 20, heli_black),
       "drone": (20, 20, drone), "blimp": (40, 20, blimp)}

def rotor(im, f, k):        # helicopter / drone rotors, drawn on top after rotation so they read at any heading
    d = ImageDraw.Draw(im); cx, cy = im.width // 2, im.height // 2
    if k == "heli":
        import math
        for a in (f * 45, f * 45 + 90):
            dx, dy = round(math.cos(math.radians(a)) * 11), round(math.sin(math.radians(a)) * 11)
            d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=hx("52607c"))
        d.point((cx, cy), fill=hx("262b44"))
    return im

for name, (w, h, fn) in AIR.items():
    big = plane(w, h, fn); S = max(w, h) + 6
    for i in range(8):
        rot = big.rotate(-45 * i, resample=Image.NEAREST, expand=True)
        small = Image.new("RGBA", (S, S))
        sm = rot.resize((rot.width // Q, rot.height // Q), Image.NEAREST)
        small.alpha_composite(sm, ((S - sm.width) // 2, (S - sm.height) // 2))
        small = snap(small)
        sil = Image.new("RGBA", small.size); sp = sil.load(); px = small.load()
        for yy in range(S):
            for xx in range(S):
                if px[xx, yy][3]: sp[xx, yy] = (30, 20, 50, 255)
        IMG[f"{name}_s{i}"] = sil
        for f in (0, 1):
            im = outline(small.copy())
            if name.startswith("heli"): im = rotor(im, f + i, "heli")
            if name == "drone" and f: im = im.point(lambda v: v)          # same art; the rotors blink in code
            if name == "prop" and f:                                       # spinning propeller: a blur bar across the nose
                import math
                d = ImageDraw.Draw(im); a = math.radians(45 * i); nx, ny = S / 2 + math.cos(a) * (w / 2 - 0.5), S / 2 + math.sin(a) * (w / 2 - 0.5)
                d.line([(nx - math.sin(a) * 4, ny + math.cos(a) * 4), (nx + math.sin(a) * 4, ny - math.cos(a) * 4)], fill=hx("c0cbdc"))
            IMG[f"{name}_a{i}_{f}"] = im
    META[name] = {"len": w, "air": True}


W = 512; x = y = rowh = 0; pos = {}
for nm in sorted(IMG, key=lambda n: -IMG[n].height):
    im = IMG[nm]
    if x + im.width > W: x, y, rowh = 0, y + rowh, 0
    pos[nm] = (x, y); x += im.width + 1; rowh = max(rowh, im.height + 1)
H = y + rowh; sheet = Image.new("RGBA", (W, H)); frames = {}
for nm, (x, y) in pos.items():
    im = IMG[nm]; sheet.alpha_composite(im, (x, y)); w, h = im.size
    frames[nm] = {"frame": {"x": x, "y": y, "w": w, "h": h}, "rotated": False, "trimmed": False,
                  "spriteSourceSize": {"x": 0, "y": 0, "w": w, "h": h}, "sourceSize": {"w": w, "h": h}}
sheet.save(os.path.join(OUT, "vehicles.png"), optimize=True)
json.dump({"frames": frames, "meta": {"app": "build_vehicles.py", "image": "vehicles.png", "format": "RGBA8888", "size": {"w": W, "h": H}, "scale": "1"}},
          open(os.path.join(OUT, "vehicles.json"), "w"), separators=(",", ":"))
json.dump(META, open(os.path.join(OUT, "vehicles_meta.json"), "w"), separators=(",", ":"))
print(f"vehicles.png {W}x{H}, {len(IMG)} frames, {os.path.getsize(os.path.join(OUT, 'vehicles.png'))} bytes")
if os.environ.get("PREVIEW"):
    S = 4; names = list(TYPES); cw = 52
    pv = Image.new("RGBA", (len(names) * cw * S // 2 + 20, 5 * 48 * S // 2), (91, 95, 112, 255))
    for i, n in enumerate(names):
        for j, dn in enumerate(("right", "left", "down", "up")):
            im = IMG[f"{n}_{dn}_0"]; pv.alpha_composite(im.resize((im.width * S // 2, im.height * S // 2), Image.NEAREST), (i * cw * S // 2 + 4, j * 50 * S // 2 + 4))
    pv.save(os.environ["PREVIEW"])
