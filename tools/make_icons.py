#!/usr/bin/env python3
"""Draw the app icon (stdlib only): warm gradient tile with a white compass-star."""
import math, os, struct, zlib
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "icons")

def png(path, w, h, px):
    raw = b"".join(b"\x00" + bytes(px[y * w * 3:(y + 1) * w * 3]) for y in range(h))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    open(path, "wb").write(data)

def star(x, y, n=4, r_out=0.36, r_in=0.09):
    # point-in-star test in polar coords around centre (0.5, 0.5)
    dx, dy = x - 0.5, y - 0.5
    r = math.hypot(dx, dy); a = math.atan2(dy, dx) + math.pi / 4
    seg = (a % (2 * math.pi / n)) / (2 * math.pi / n)   # 0..1 within a point
    t = abs(seg - 0.5) * 2                               # 1 at the tip line? 0 at tip
    lim = r_in + (r_out - r_in) * (1 - t) ** 2.2
    return r <= lim

def draw(size):
    px = bytearray(size * size * 3)
    c1, c2 = (0xE0, 0x7A, 0x55), (0x9B, 0x3E, 0x2A)
    S = 3  # supersample
    for y in range(size):
        for x in range(size):
            acc = 0
            for sy in range(S):
                for sx in range(S):
                    u, v = (x + (sx + .5) / S) / size, (y + (sy + .5) / S) / size
                    if star(u, v) or (math.hypot(u - .5, v - .5) < 0.055): acc += 1
            f = (x + y) / (2 * size)
            bg = [int(c1[i] * (1 - f) + c2[i] * f) for i in range(3)]
            k = acc / (S * S)
            col = [int(bg[i] * (1 - k) + 255 * k) for i in range(3)]
            i0 = (y * size + x) * 3
            px[i0:i0 + 3] = bytes(col)
    return px

os.makedirs(OUT, exist_ok=True)
for s in (180, 192, 512):
    png(os.path.join(OUT, "icon-%d.png" % s), s, s, draw(s))
    print("icon-%d.png" % s)
