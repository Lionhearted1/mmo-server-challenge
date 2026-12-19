#!/usr/bin/env python3
"""Character bases for varied looks.

Each Ninja Adventure (CC0) base gets its clothes recoloured into the rank outfits, and its skin and hair painted
with fixed KEY colours. The browser swaps the keys for one of the SKINS / HAIRS ramps at load time
(render/looks.js), so 21 bases x 5 skins x 7 hairs need no extra atlas space.

Outputs:
  people.png + people.json   the base frames (Phaser atlas, json-hash)
  ../render/looktables.js    the ramps and base list, shared with the browser
  review/characters/lineup.png   every base, rank 0, front: original, default, 3 skins x 3 hairs, 4x, labelled
  DEBUG=path                 false colours per role, to check the role tables below
Run:  python3 tools/build_looks.py
"""
import json, os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, ".."); SRC = os.path.join(OUT, "sources")
NA = os.path.join(SRC, "ninja-adventure/Actor/Character")
def hx(s): s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
def h6(c): return "%02x%02x%02x" % c[:3]

PACK = [Image.open(os.path.join(SRC, p, "Tilemap/tilemap_packed.png")).convert("RGBA") for p in ("kenney-tiny-town", "kenney-tiny-city")]
KPAL = sorted({px[:3] for im in PACK for px in im.getdata() if px[3]})
OL = hx("3f2631")

# Ramps: (highlight, base, shade). Index 0 of each list is the KEY ramp baked into people.png.
SKINS = [("fcbc8f", "eaa56c", "cf8254"),   # peach
         ("fec99c", "fcbc8f", "e19a65"),   # fair
         ("eba66c", "cf8254", "bd6c4a"),   # tan
         ("be6c49", "97695a", "7b4d3e"),   # brown
         ("97695a", "7b4d3e", "763b36")]   # deep
HAIRS = [("97695a", "7b4d3e", "763b36"),   # brown
         ("52607c", "3d212d", "262b44"),   # black
         ("e38628", "c34b35", "7a3123"),   # ginger
         ("f7c282", "fdbe53", "e38628"),   # blonde
         ("e9d4d0", "c1ccdd", "8b9bb4"),   # grey
         ("76e4ff", "009adc", "3d5782"),   # dyed teal
         ("ff706d", "e84537", "773833")]   # dyed red
KEYS = {hx(c) for c in SKINS[0] + HAIRS[0]}

# Rank outfits: (shirt light, shirt dark, trousers light, trousers dark), as in build_atlas.py
OUTFITS = [("c0cbdc", "8b9bb4", "3d5782", "262b44"), ("ffffff", "bd6c4a", "52607c", "3f2631"), ("3d5782", "262b44", "3d5782", "262b44"),
           ("3d212d", "262b44", "52607c", "4a5773"), ("fdbe53", "e38628", "fdbe53", "e38628")]

# Roles per source colour: s0-2 skin, h0-2 hair, t0/t1 shirt, p0/p1 trousers; "a/b" = a on the head, b on the body.
# "_face": extra roles for the 38 x 38 Faceset portrait, which uses a few more colours. Unlisted colours are kept (snapped to the palette). Bases 0-3 are the original four, in the original order.
BASES = [
    ("Boy",       {"_label": "Spiky", "_face": {"f2eaf1": "t0"}, "ef914f": "s1", "d14b34": "h1", "965340": "h2", "e3f1f5": "t0", "d3a2c0": "t1", "548789": "p0"}),
    ("Villager3", {"_label": "Bowl cut", "a3754e": "s1", "965340": "s2", "4e484a": "h0", "3b3643": "h1", "a8a129": "t0", "56864c": "t1", "abc2bc": "p0", "8d977f": "p1"}),
    ("Woman",     {"_label": "Hairband", "ef914f": "s1", "cf736d": "s2", "f1c471": "h0", "d78b4a": "h1", "79b8ce": "t0", "548789": "t1"}),
    ("Villager4", {"_label": "Fringe", "_face": {"543c52": "t1"}, "ef914f": "s1", "d14b34": "s2", "f1c471": "h0", "d78b4a": "h1", "e0394c": "t0", "8f3e56": "t1", "abc2bc": "p0", "8d977f": "p1"}),
    ("Villager",  {"_label": "Bald", "_face": {"efa042": "s0"}, "f2ad7d": "s0", "ef914f": "s1", "d14b34": "s2", "79b8ce": "t0", "548789": "t1", "4e484a": "p0"}),
    ("Villager2", {"_label": "Afro", "_head": 11, "d14b34": "s1/t0", "8f3e56": "s2/t1", "4e484a": "h0", "3b3643": "h1", "548789": "p0", "4a5270": "p1"}),
    ("Villager5", {"_label": "Bun", "_head": 12, "d14b34": "s1/t0", "8f3e56": "s2/t1", "4e484a": "h0", "3b3643": "h1", "fce2ca": "p0", "c8966b": "p1"}),
    ("OldMan",    {"_label": "Cap", "_face": {"6f805b": "h0", "48543d": "h1", "2c3126": "h2", "f2eaf1": "t0"}, "f2ad7d": "s0", "ef914f": "s1", "8d977f": "h0", "5f7160": "h1", "4e484a": "h2", "79b8ce": "t0", "548789": "t1", "965340": "p0"}),
    ("Princess",  {"_label": "Long hair", "a3754e": "s1", "965340": "s2", "4e484a": "h0", "3b3643": "h1", "f1c471": "t0", "d78b4a": "t1", "abc2bc": "p0", "8d977f": "p1"}),
    ("Hunter",    {"_label": "Bandana", "_head": 11, "ef914f": "s1", "d14b34": "h1/t0", "8f3e56": "h2/t1", "548789": "p0", "4a5270": "p1"}),
    ("Cavegirl2", {"_label": "Curly", "_face": {"543c52": "h2"}, "fce2ca": "h0", "f1c471": "h0", "f2ad7d": "s1", "cf736d": "s2", "8f3e56": "h1", "a3754e": "t0", "965340": "t1"}),
    ("Village6",  {"_label": "Top bun", "_head": 12, "f1c471": "h0", "d78b4a": "h1", "ef914f": "s1/t0", "d14b34": "s2/t1", "fce2ca": "p0", "c8966b": "p1"}),
    ("Master",    {"_label": "Beard", "_face": {"8d977f": "h2", "d1513b": "s2", "f2ad7d": "s1"}, "_head": 11, "f2eaf1": "h1", "ef914f": "s1", "d14b34": "s2/t1", "e0394c": "t0", "8f3e56": "t1"}),
    ("Eskimo",    {"_label": "Hoodie", "_face": {"2d697b": "t1"}, "ef914f": "s1", "d14b34": "s2", "79b8ce": "t0", "548789": "t1", "2d697b": "p0"}),
    ("Monk",      {"_label": "Topknot", "4e484a": "h0", "3b3643": "h1", "ef914f": "s1", "d14b34": "s2", "345a52": "t1", "d3a2c0": "p0"}),
    ("FighterRed",   {"_label": "Big hair", "f1c471": "h0", "d78b4a": "h1", "f2ad7d": "s1", "ef914f": "s2", "e0394c": "t0", "8f3e56": "t1"}),
    ("FighterWhite", {"_label": "Sweatband", "4e484a": "h0", "3b3643": "h1", "ef914f": "s1", "d14b34": "s2", "f2eaf1": "t0", "d3a2c0": "t1"}),
    ("Vampire",      {"_label": "Slick", "_head": 12, "fce2ca": "h0", "c8966b": "h1", "f2ad7d": "s1", "cf736d": "s2/t1", "3b3643": "p0", "4e484a": "p1"}),
    ("OldWoman",     {"_label": "Granny", "f2eaf1": "h0", "d3a2c0": "h1", "a5608b": "h2", "ef914f": "s1", "d14b34": "s2", "548789": "t0", "2d697b": "t1", "4e484a": "p0"}),
    ("SorcererBlack", {"_label": "Bob", "_face": {"3b3643": "t1"}, "e0394c": "h1", "8f3e56": "h2", "f2ad7d": "s1", "cf736d": "s2", "5f7160": "t0", "4e484a": "t1"}),
    ("Cavegirl",  {"_label": "Wild hair", "fce2ca": "h0", "f1c471": "h0", "56864c": "h1", "345a52": "h2", "ef914f": "s1", "d14b34": "s2", "a3754e": "t0", "965340": "t1", "4e484a": "p0"}),
]
HEAD_ROWS = 9         # rows from the top opaque row that count as head, for "a/b" roles ("_head" overrides per base)
DIRS = ["down", "up", "left", "right"]

def snap(c, avoid=KEYS):
    r, g, b = c
    return min((k for k in KPAL if k not in avoid), key=lambda k: (k[0] - r) ** 2 * 3 + (k[1] - g) ** 2 * 4 + (k[2] - b) ** 2 * 2)

def role_colour(role, rank):
    kind, i = role[0], int(role[1])
    if kind == "s": return hx(SKINS[0][i])
    if kind == "h": return hx(HAIRS[0][i])
    sl, sd, pl, pd = OUTFITS[rank]
    return hx(((sl, sd) if kind == "t" else (pl, pd))[i])

DEBUG_COL = {"s": ((120, 255, 120), (40, 200, 40), (0, 120, 0)), "h": ((140, 160, 255), (60, 80, 255), (20, 20, 160)),
             "t": ((255, 240, 80), (200, 160, 0)), "p": ((255, 100, 255), (160, 0, 160))}

def paint(frame, roles, rank, debug=False, split=None):
    """A source frame (16 x 16, or a 38 x 38 face with split = the first body row) -> palette image with key skin/hair
    and the rank outfit."""
    im = frame.copy(); px = im.load(); W, H = im.size
    if split is None:
        rows = [y for y in range(H) if any(px[x, y][3] for x in range(W))]
        split = (rows[0] if rows else 0) + roles.get("_head", HEAD_ROWS)
    memo = {}
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if not a: continue
            c = h6((r, g, b))
            if c == "141b1b": px[x, y] = (*OL, 255); continue
            role = roles.get(c)
            if role and "/" in role: role = role.split("/")[0 if y < split else 1]
            if role:
                px[x, y] = (*(DEBUG_COL[role[0]][int(role[1])] if debug else role_colour(role, rank)), 255)
            else:
                if c not in memo: memo[c] = snap((r, g, b))
                px[x, y] = (*memo[c], 255)
    return im

def sheet(name): return Image.open(os.path.join(NA, name, "SpriteSheet.png")).convert("RGBA")
def frame(sh, col, row):
    rows = sh.height // 16                       # a few sheets only have 2 walk rows: reuse them for jump/hurt/cheer
    if row >= rows: row = {5: 1, 6: 0}.get(row, row % rows)
    return sh.crop((col * 16, row * 16, col * 16 + 16, row * 16 + 16))

def swap(im, skin, hair):
    m = {hx(k): hx(v) for k, v in zip(SKINS[0] + HAIRS[0], SKINS[skin] + HAIRS[hair])}
    im = im.copy(); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            p = px[x, y]
            if p[3] and p[:3] in m: px[x, y] = (*m[p[:3]], p[3])
    return im

def debug_sheet(path):
    S = 6; cols = [(0, 0), (1, 0), (2, 0), (3, 0), (0, 5), (0, 6)]
    out = Image.new("RGBA", (len(cols) * 2 * 16 * S + 140, len(BASES) * (16 * S + 6)), (110, 140, 100, 255)); d = ImageDraw.Draw(out)
    for i, (n, roles) in enumerate(BASES):
        sh = sheet(n)
        for j, (cx, cy) in enumerate(cols):
            for k, dbg in enumerate((False, True)):
                f = paint(frame(sh, cx, cy), roles, 0, dbg) if dbg else frame(sh, cx, cy)
                out.alpha_composite(f.resize((16 * S, 16 * S), Image.NEAREST), ((j * 2 + k) * 16 * S, i * (16 * S + 6)))
        d.text((len(cols) * 2 * 16 * S + 6, i * (16 * S + 6) + 40), roles["_label"], fill=(0, 0, 0))
    out.save(path)

def face(name): return Image.open(os.path.join(NA, name, "Faceset.png")).convert("RGBA")
FACE_SPLIT = 31       # first body row of a 38 x 38 Faceset

def debug_faces(path):
    S = 4; out = Image.new("RGBA", (len(BASES) * 2 * 40 * S // 2, 2 * 40 * S // 2 + 4), (110, 140, 100, 255))
    for i, (n, roles) in enumerate(BASES):
        f = face(n)
        for k, im in enumerate((f, paint(f, {**roles, **roles.get("_face", {})}, 0, True, FACE_SPLIT))):
            out.alpha_composite(im.resize((38 * S // 2, 38 * S // 2), Image.NEAREST), (i * 40 * S // 2, k * 40 * S // 2))
    out.save(path)

if os.environ.get("DEBUG"): debug_sheet(os.environ["DEBUG"]); debug_faces(os.environ["DEBUG"].replace(".png", "_faces.png")); sys.exit()

from people_art import with_hat

def pad(f):
    im = Image.new("RGBA", (16, 20)); im.alpha_composite(f, (0, 4)); return im

# Frames per base and rank (16 x 20, feet at the bottom): '<dir>_<k>' and 'jump_<dir>' wear the rank headwear;
# 'bare_<dir>_<k>', 'bare_jump_<dir>', 'hurt', 'cheer' are bare-headed (close-up scenes); 'face' is the 38 x 38 portrait.
RANKS = [int(r) for r in os.environ.get("RANKS", "0,1,2,3,4").split(",")]
IMG = {}
for b, (n, roles) in enumerate(BASES):
    sh, fc = sheet(n), face(n)
    for r in RANKS:
        for d, dn in enumerate(DIRS):
            for k, row in [(f"{dn}_0", 0), (f"{dn}_1", 1), (f"{dn}_2", 2), (f"{dn}_3", 3), (f"jump_{dn}", 5)]:
                f = paint(frame(sh, d, row), roles, r)
                IMG[f"l{b}_r{r}_{k}"] = with_hat(f, r, dn); IMG[f"l{b}_r{r}_bare_{k}"] = pad(f)
        IMG[f"l{b}_r{r}_hurt"] = pad(paint(frame(sh, 0, 6), roles, r)); IMG[f"l{b}_r{r}_cheer"] = pad(paint(frame(sh, 1, 6), roles, r))
        f = Image.new("RGBA", (38, 38)); f.alpha_composite(paint(fc, {**roles, **roles.get("_face", {})}, r, split=FACE_SPLIT))
        IMG[f"l{b}_r{r}_face"] = f

W = 1024; x = y = rowh = 0; pos = {}
for nm in sorted(IMG, key=lambda n: -IMG[n].height):          # shelf pack, tallest first
    im = IMG[nm]
    if x + im.width > W: x, y, rowh = 0, y + rowh, 0
    pos[nm] = (x, y); x += im.width; rowh = max(rowh, im.height)
H = y + rowh; atlas = Image.new("RGBA", (W, H)); frames = {}
for nm, (x, y) in pos.items():
    im = IMG[nm]; atlas.alpha_composite(im, (x, y)); w, h = im.size
    frames[nm] = {"frame": {"x": x, "y": y, "w": w, "h": h}, "rotated": False, "trimmed": False,
                  "spriteSourceSize": {"x": 0, "y": 0, "w": w, "h": h}, "sourceSize": {"w": w, "h": h}}
atlas.save(os.path.join(OUT, "people.png"), optimize=True)
json.dump({"frames": frames, "meta": {"app": "build_looks.py", "image": "people.png", "format": "RGBA8888", "size": {"w": W, "h": H}, "scale": "1"}},
          open(os.path.join(OUT, "people.json"), "w"), separators=(",", ":"))
with open(os.path.join(OUT, "..", "render", "looktables.js"), "w") as f:
    f.write("// Generated by assets/tools/build_looks.py: do not edit.\n")
    f.write(f"export const BASES = {json.dumps([r['_label'] for _, r in BASES])};\n")
    f.write(f"export const SKINS = {json.dumps(SKINS)};\nexport const HAIRS = {json.dumps(HAIRS)};\n")
    f.write(f"export const RANKS_BUILT = {json.dumps(RANKS)};\n")
print(f"people.png {W}x{H}, {len(IMG)} frames, {os.path.getsize(os.path.join(OUT, 'people.png'))} bytes")

# review lineup: every base, rank 0, front: the pack original, our default (s0 h0), then 3 skins x 3 hairs, 4x
SK, HR, S = (1, 2, 4), (1, 3, 5), 4
cw, ch = 16 * S + 6, 20 * S + 4; LW = 90
combos = [None, (0, 0)] + [(s, h) for s in SK for h in HR]
lu = Image.new("RGBA", (LW + len(combos) * cw + 16, 24 + len(BASES) * (ch + 14)), (98, 128, 86, 255)); d = ImageDraw.Draw(lu)
def cx(j): return LW + j * cw + (10 if j else 0)
for j, c in enumerate(combos):
    d.text((cx(j) + 2, 4), "original" if c is None else ("default" if c == (0, 0) else f"s{c[0]} h{c[1]}"), fill=(20, 20, 30))
for b, (n, roles) in enumerate(BASES):
    y = 24 + b * (ch + 14); d.text((4, y + ch // 2 - 6), f"{b} {roles['_label']}", fill=(20, 20, 30))
    for j, c in enumerate(combos):
        im = pad(frame(sheet(n), 0, 0)) if c is None else swap(IMG[f"l{b}_r0_down_0"], *c)
        lu.alpha_composite(im.resize((16 * S, 20 * S), Image.NEAREST), (cx(j), y))
os.makedirs(os.path.join(OUT, "review", "characters"), exist_ok=True)
lu.save(os.path.join(OUT, "review", "characters", "lineup.png"))
