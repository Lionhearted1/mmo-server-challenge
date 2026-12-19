#!/usr/bin/env python3
"""Bakes Kenney's CC0 pixel fonts into BMFont bitmap fonts (PNG + XML) for Phaser BitmapText, rendered at each font's
native pixel size so every pixel is fully on or off (never blurry). White glyphs: tint them in code.
Also copies the TTFs for DOM/canvas use (minimap) at the same native sizes."""
import os, shutil
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "fonts"); SRC = os.path.join(HERE, "..", "sources", "kenney-fonts", "Fonts")
FONTS = {"mini": ("Kenney Mini.ttf", 8), "pixel": ("Kenney Pixel.ttf", 16)}
CHARS = [chr(c) for c in range(32, 127)]
os.makedirs(OUT, exist_ok=True)
for key, (ttf, size) in FONTS.items():
    f = ImageFont.truetype(os.path.join(SRC, ttf), size); asc, desc = f.getmetrics(); glyphs = []
    for ch in CHARS:
        x0, y0, x1, y1 = f.getbbox(ch); w, h = max(1, x1 - x0), max(1, y1 - y0)
        im = Image.new("L", (w, h)); ImageDraw.Draw(im).text((-x0, -y0), ch, font=f, fill=255)
        glyphs.append((ch, im.point(lambda p: 255 if p > 127 else 0), x0, y0, round(f.getlength(ch))))
    W = 256; x = y = rowh = 0; pos = []
    for ch, im, *_ in glyphs:
        if x + im.width + 1 > W: x, y, rowh = 0, y + rowh + 1, 0
        pos.append((x, y)); x += im.width + 1; rowh = max(rowh, im.height)
    H = y + rowh + 1; sheet = Image.new("RGBA", (W, H))
    xml = [f'<?xml version="1.0"?>\n<font>\n<info face="{key}" size="{size}" />\n<common lineHeight="{asc + desc}" base="{asc}" scaleW="{W}" scaleH="{H}" pages="1" />',
           f'<pages><page id="0" file="{key}.png" /></pages>', f'<chars count="{len(glyphs)}">']
    for (ch, im, x0, y0, adv), (px, py) in zip(glyphs, pos):
        sheet.paste(Image.new("RGBA", im.size, (255, 255, 255, 255)), (px, py), im)
        xml.append(f'<char id="{ord(ch)}" x="{px}" y="{py}" width="{im.width}" height="{im.height}" xoffset="{x0}" yoffset="{y0}" xadvance="{adv}" page="0" chnl="15" />')
    xml += ["</chars>", "</font>"]
    sheet.save(os.path.join(OUT, key + ".png")); open(os.path.join(OUT, key + ".xml"), "w").write("\n".join(xml))
    shutil.copy(os.path.join(SRC, ttf), os.path.join(OUT, ttf.replace(" ", "")))
    print(key, size, "px, line", asc + desc, "sheet", W, "x", H)
