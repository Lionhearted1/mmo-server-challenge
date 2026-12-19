#!/usr/bin/env python3
"""Clean-up pipeline for generated images (ART_GUIDE.md section 6).

usage: clean.py in.png out.png --size 64x64 [--key magenta|green|auto] [--no-outline]

1 key out background  2 detect pixel size + nearest downscale  3 quantise to palette (no dither)
4 hard alpha  5 outline  (6 = check at 1x/2x/4x by eye, see --preview)
"""
import argparse, sys, os
from collections import Counter
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from palette import PALETTE, rgb

PAL = [rgb(k) for k in PALETTE]
OUTLINE = rgb("ol")

def key_out(img, key="auto", tol=60):
    img = img.convert("RGBA"); px = img.load(); w, h = img.size
    if key == "magenta": k = (255, 0, 255)
    elif key == "green": k = (0, 255, 0)
    else: k = px[0, 0][:3]  # auto: top-left pixel is background
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if abs(r - k[0]) + abs(g - k[1]) + abs(b - k[2]) <= tol: px[x, y] = (0, 0, 0, 0)
    return img

def detect_block(img):
    """True pixel size of an upscaled 'almost pixel art' image: most common run length of equal colours."""
    px = img.convert("RGBA").load(); w, h = img.size; runs = Counter()
    for y in range(0, h, max(1, h // 64)):
        run = 1
        for x in range(1, w):
            if all(abs(a - b) < 24 for a, b in zip(px[x, y], px[x - 1, y])): run += 1
            else:
                if run > 1: runs[run] += 1
                run = 1
    return max(1, runs.most_common(1)[0][0]) if runs else 1

def downscale(img, size):
    """Sample each target pixel's block by majority colour (coarse-quantised), not the average (no blur)."""
    tw, th = size; w, h = img.size; src = img.load(); out = Image.new("RGBA", size); o = out.load()
    for ty in range(th):
        for tx in range(tw):
            x0, x1 = tx * w // tw, max(tx * w // tw + 1, (tx + 1) * w // tw)
            y0, y1 = ty * h // th, max(ty * h // th + 1, (ty + 1) * h // th)
            c = Counter(); clear = 0; n = 0
            for y in range(y0, y1):
                for x in range(x0, x1):
                    r, g, b, a = src[x, y]; n += 1
                    if a < 128: clear += 1
                    else: c[(r // 16, g // 16, b // 16)] += 1
            if clear * 2 > n or not c: o[tx, ty] = (0, 0, 0, 0)
            else:
                q = c.most_common(1)[0][0]; o[tx, ty] = (q[0] * 16 + 8, q[1] * 16 + 8, q[2] * 16 + 8, 255)
    return out

def nearest(c):
    return min(PAL, key=lambda p: (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2)

def quantise(img):
    px = img.load(); w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            px[x, y] = (*nearest((r, g, b)), 255) if a >= 128 else (0, 0, 0, 0)  # hard alpha
    return img

def remove_strays(img):
    px = img.load(); w, h = img.size; kill = []
    for y in range(h):
        for x in range(w):
            if px[x, y][3] == 0: continue
            nb = [px[x + dx, y + dy] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if 0 <= x + dx < w and 0 <= y + dy < h]
            if all(p[3] == 0 for p in nb): kill.append((x, y))
    for p in kill: px[p] = (0, 0, 0, 0)
    return img

def outline(img):
    w, h = img.size; src = img.load(); out = Image.new("RGBA", (w + 2, h + 2)); o = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3]: o[x + 1, y + 1] = src[x, y]
    for y in range(h + 2):
        for x in range(w + 2):
            if o[x, y][3]: continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w + 2 and 0 <= ny < h + 2 and o[nx, ny][3] and o[nx, ny][:3] != OUTLINE:
                    o[x, y] = (*OUTLINE, 255); break
    return out

def clean(img, size, key="auto", add_outline=True):
    img = key_out(img, key)
    b = detect_block(img)
    if b > 1: img = img.resize((img.width // b, img.height // b), Image.NEAREST)
    img = quantise(downscale(img, size))
    img = remove_strays(img)
    if add_outline:
        o = outline(img); img = o.crop((1, 1, 1 + size[0], 1 + size[1]))  # keep target size; outline eats 1px border
    return img

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--size", required=True); ap.add_argument("--key", default="auto")
    ap.add_argument("--no-outline", action="store_true"); ap.add_argument("--preview", action="store_true")
    a = ap.parse_args(); w, h = map(int, a.size.lower().split("x"))
    res = clean(Image.open(a.src), (w, h), a.key, not a.no_outline); res.save(a.dst)
    if a.preview:
        sheet = Image.new("RGBA", (w * 7, h * 4), (200, 200, 200, 255)); x = 0
        for s in (1, 2, 4):
            sheet.alpha_composite(res.resize((w * s, h * s), Image.NEAREST), (x, 0)); x += w * s
        sheet.save(a.dst.replace(".png", "_preview.png"))
