"""Shared person art: the rank headwear drawn over Ninja Adventure frames (used by build_atlas.py and build_looks.py)."""
from PIL import Image, ImageDraw

def hx(s): s = s.lstrip("#"); return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
OL = hx("3f2631")  # the packs' outline colour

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

def head_box(f):
    """Top row and left/right columns of the head (the opaque pixels in the top 6 rows) of a 16 x 16 person frame."""
    px = f.load(); rows = [y for y in range(16) if any(px[x, y][3] for x in range(16))]; top = rows[0] if rows else 0
    xs = [x for y in range(top, min(16, top + 6)) for x in range(16) if px[x, y][3]]
    return top, (min(xs) if xs else 3), (max(xs) if xs else 12)
def with_hat(f, rank, d):
    """Rank headwear, readable from every side: 1 beanie with a pompom, 2 VR goggles, 3 unicorn-horn headband,
    4 gold crown with a halo. Rank 0 keeps just the hoodie."""
    im = Image.new("RGBA", (16, 20)); im.alpha_composite(f, (0, 4))
    if rank == 0: return im
    top, l, r = head_box(f); top += 4; cx = (l + r) // 2; hat = Image.new("RGBA", (16, 20)); d2 = ImageDraw.Draw(hat)
    if rank == 1:
        d2.rectangle([l + 1, top - 1, r - 1, top + 2], fill=hx("e38628")); d2.line([(l + 1, top + 2), (r - 1, top + 2)], fill=hx("fdbe53"))
        for x in range(l + 2, r - 1, 2): d2.point((x, top), fill=hx("c34b35"))
        d2.rectangle([cx - 1, top - 3, cx, top - 2], fill=hx("ffffff"))
    elif rank == 2:
        y = top + 6
        if d == "up": d2.line([(l + 1, y), (r - 1, y)], fill=hx("262b44"))
        else:
            x0, x1 = (l + 2, r - 2) if d == "down" else ((l, cx + 1) if d == "left" else (cx - 1, r))
            d2.rectangle([x0, y - 1, x1, y + 1], fill=hx("262b44")); d2.line([(x0 + 1, y), (x1 - 1, y)], fill=hx("76e4ff"))
            d2.line([(l + 1, y - 2), (r - 1, y - 2)], fill=hx("262b44"))
    elif rank == 3:
        d2.line([(l + 1, top + 1), (r - 1, top + 1)], fill=hx("ff706d"))
        hx0 = cx if d in ("down", "up") else (cx - 2 if d == "left" else cx + 2)
        for k, w in enumerate((3, 3, 2, 2, 1, 1)):     # a chunky striped horn, 6 px tall
            d2.line([(hx0 - (w - 1) // 2 - (w == 2), top - k), (hx0 + w // 2 - (w == 2), top - k)], fill=hx("ffffff" if k % 2 else "fdbe53"))
    elif rank == 4:
        d2.rectangle([l + 2, top - 2, r - 2, top], fill=hx("fdbe53")); d2.line([(l + 2, top), (r - 2, top)], fill=hx("e38628"))
        for x in (l + 2, cx, r - 2): d2.point((x, top - 3), fill=hx("fdbe53"))
        d2.point((cx, top - 1), fill=hx("e84537"))
        d2.line([(l + 3, top - 6), (r - 3, top - 6)], fill=hx("fdbe53")); d2.point((l + 2, top - 5), fill=hx("fdbe53")); d2.point((r - 2, top - 5), fill=hx("fdbe53"))
    hat = outline(hat)
    if rank == 4:                                       # the halo floats: no outline between it and the crown
        hp = hat.load()
        for x in range(16): hp[x, max(0, top - 7)] = (0, 0, 0, 0) if hp[x, max(0, top - 7)][:3] == OL else hp[x, max(0, top - 7)]
    im.alpha_composite(hat); return im
