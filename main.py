#!/usr/bin/env python3
"""Cursor Over the Crescent - retro-futuristic night-shift mission patch.

Pure-stdlib procedural PNG. A bold circular patch: a thick orange crescent
cradles a glowing teal terminal cursor block under three stars, ringed by
legible NIGHT SHIFT / OPERATOR arc lettering. Teal and orange on deep navy,
every shape thick enough to read at sleeve-patch thumbnail size.
Deterministic: no randomness, no network, no clock.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor, box-downsampled at the end
CW, CH = W * SS, H * SS

NAVY   = (7, 20, 43)        # deep navy ground
NAVY2  = (10, 30, 60)       # inner disc, a breath lighter
ORANGE = (255, 122, 26)
AMBER  = (255, 176, 32)
CREAM  = (255, 243, 214)
TEAL   = (0, 214, 196)
TEAL_D = (0, 140, 140)
INK    = (4, 12, 28)

buf = bytearray(bytes(NAVY) * (CW * CH))


def _span(y, x0, x1, col):
    """Fill one supersampled scanline span [x0, x1) at row y."""
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(math.ceil(x0)))
    x1 = min(CW, int(math.floor(x1)))
    if x1 <= x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)


def disc(cx, cy, r, col):
    cx, cy, r = cx * SS, cy * SS, r * SS
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y + 0.5 - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        _span(y, cx - dx, cx + dx, col)


def ring(cx, cy, r_out, r_in, col):
    """Annulus via per-row outer span minus inner span (two side spans)."""
    cx, cy = cx * SS, cy * SS
    ro, ri = r_out * SS, r_in * SS
    for y in range(int(cy - ro), int(cy + ro) + 1):
        dy = y + 0.5 - cy
        if abs(dy) >= ro:
            continue
        dxo = math.sqrt(ro * ro - dy * dy)
        if abs(dy) < ri:
            dxi = math.sqrt(ri * ri - dy * dy)
            _span(y, cx - dxo, cx - dxi, col)
            _span(y, cx + dxi, cx + dxo, col)
        else:
            _span(y, cx - dxo, cx + dxo, col)


def crescent(cx, cy, r, ox, oy, r_cut, col):
    """Disc with an offset disc subtracted, row interval arithmetic."""
    cx, cy, r = cx * SS, cy * SS, r * SS
    ox, oy, rc = ox * SS, oy * SS, r_cut * SS
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y + 0.5 - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        a, b = cx - dx, cx + dx
        dyc = y + 0.5 - oy
        if abs(dyc) < rc:
            dxc = math.sqrt(rc * rc - dyc * dyc)
            ca, cb = ox - dxc, ox + dxc
            if ca > a:
                _span(y, a, min(b, ca), col)
            if cb < b:
                _span(y, max(a, cb), b, col)
        else:
            _span(y, a, b, col)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS)):
        _span(y, x0 * SS, x1 * SS, col)


def rounded_rect(x0, y0, x1, y1, rad, col):
    rect(x0 + rad, y0, x1 - rad, y1, col)
    rect(x0, y0 + rad, x1, y1 - rad, col)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        disc(cx, cy, rad, col)


def blend_rect(x0, y0, x1, y1, col, alpha):
    """Alpha-blend a rectangle (cursor glow layers)."""
    xa, xb = max(0, int(x0 * SS)), min(CW, int(x1 * SS))
    for y in range(max(0, int(y0 * SS)), min(CH, int(y1 * SS))):
        base = (y * CW + xa) * 3
        for x in range(xa, xb):
            i = base + (x - xa) * 3
            buf[i]     = int(buf[i]     * (1 - alpha) + col[0] * alpha)
            buf[i + 1] = int(buf[i + 1] * (1 - alpha) + col[1] * alpha)
            buf[i + 2] = int(buf[i + 2] * (1 - alpha) + col[2] * alpha)


def polygon(pts, col):
    """Scanline polygon fill; pts in output coordinates."""
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        yc = y + 0.5
        xs = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], col)


def star(cx, cy, r_out, r_in, col, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, col)


def sparkle(cx, cy, r, col):
    """Four-point retro sparkle: two crossed tapered diamonds."""
    w = r * 0.20
    polygon([(cx, cy - r), (cx + w, cy), (cx, cy + r), (cx - w, cy)], col)
    polygon([(cx - r, cy), (cx, cy - w), (cx + r, cy), (cx, cy + w)], col)


def write_png(path):
    """Box-downsample SSxSS then encode a truecolour PNG with zlib."""
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (y * SS) * CW * 3
        row1 = (y * SS + 1) * CW * 3
        for x in range(W):
            i0 = row0 + x * SS * 3
            i1 = row1 + x * SS * 3
            for c in range(3):
                raw.append((buf[i0 + c] + buf[i0 + 3 + c] +
                            buf[i1 + c] + buf[i1 + 3 + c] + 2) // 4)
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# --- Chunky 5x7 block font, only the glyphs the patch lettering needs. ---
FONT = {
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    " ": ("00000",) * 7,
}


def arc_text(text, cx, cy, radius, cell, col, top=True, spread=None):
    """Set block letters along a circular arc, each rotated to the tangent.

    Top arc reads left-to-right over the crown; bottom arc is flipped so it
    also reads left-to-right along the lower rim, classic patch style.
    """
    n = len(text)
    step = spread / max(1, n - 1) if spread else (cell * 6.4) / radius
    start = -step * (n - 1) / 2
    for k, ch in enumerate(text):
        glyph = FONT[ch]
        if top:
            ang = -math.pi / 2 + start + k * step
            flip = 1
        else:
            ang = math.pi / 2 - start - k * step
            flip = -1
        # Letter frame: u along tangent (reading direction), v radial out.
        ux, uy = -math.sin(ang) * flip, math.cos(ang) * flip
        vx, vy = math.cos(ang), math.sin(ang)
        gx = cx + radius * math.cos(ang)
        gy = cy + radius * math.sin(ang)
        if ch == "N":
            # Stroke-drawn N: pixel diagonals merge into an H crossbar at
            # arc rotation, so draw two stems and one thinner diagonal bar
            # joining the top of the left stem to the foot of the right.
            def pt(lx, ly):
                ly = ly * flip
                return (gx + ux * lx + vx * ly, gy + uy * lx + vy * ly)
            w, hh = cell * 2.3, cell * 3.4
            polygon([pt(-w - cell * .55, hh), pt(-w + cell * .55, hh),
                     pt(-w + cell * .55, -hh), pt(-w - cell * .55, -hh)], col)
            polygon([pt(w - cell * .55, hh), pt(w + cell * .55, hh),
                     pt(w + cell * .55, -hh), pt(w - cell * .55, -hh)], col)
            polygon([pt(-w, hh), pt(-w + cell * .8, hh),
                     pt(w, -hh), pt(w - cell * .8, -hh)], col)
            continue
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] != "1":
                    continue
                # Local coords: x across letter, y down from its top.
                lx = (col_i - 2) * cell
                ly = (3 - row) * cell * flip
                px = gx + ux * lx + vx * ly
                py = gy + uy * lx + vy * ly
                # One font pixel = a rotated square, slightly overfilled so
                # neighbouring pixels merge into solid strokes.
                s = cell * 0.56
                polygon([(px + ux * s + vx * s, py + uy * s + vy * s),
                         (px - ux * s + vx * s, py - uy * s + vy * s),
                         (px - ux * s - vx * s, py - uy * s - vy * s),
                         (px + ux * s - vx * s, py + uy * s - vy * s)], col)


def draw():
    cx = cy = 512

    # Sleeve ground: deep navy with two faint orbit rings for depth.
    ring(cx, cy, 506, 502, (16, 42, 78))
    ring(cx, cy, 488, 486, (13, 36, 68))

    # Patch body: orange rim, cream stitch line, navy lettering band,
    # teal pinstripe, inner disc.
    disc(cx, cy, 472, ORANGE)
    disc(cx, cy, 452, CREAM)
    disc(cx, cy, 444, NAVY)
    # Stitch dashes on the cream rim, like sewn patch edging.
    for i in range(72):
        a = i * math.pi / 36
        if i % 2 == 0:
            disc(cx + 462 * math.cos(a), cy + 462 * math.sin(a), 4.5, NAVY)
    ring(cx, cy, 348, 340, TEAL)
    ring(cx, cy, 336, 332, ORANGE)
    disc(cx, cy, 332, NAVY2)

    # Lettering on the band: crown and lower rim, side star separators.
    arc_text("NIGHT SHIFT", cx, cy, 396, 11.5, CREAM, top=True)
    arc_text("OPERATOR", cx, cy, 396, 11.5, TEAL, top=False)
    star(cx - 396, cy, 26, 11, ORANGE)
    star(cx + 396, cy, 26, 11, ORANGE)

    # Retro horizon stripes clipped to the inner disc, low in the field.
    for y0, col in ((742, TEAL_D), (766, TEAL), (790, ORANGE)):
        dy = (y0 + 7) - cy
        half = math.sqrt(max(0, 330 ** 2 - dy ** 2)) - 6
        rect(cx - half, y0, cx + half, y0 + 13, col)

    # Three stars over the crescent, descending sizes, cream and teal.
    star(330, 322, 34, 14, CREAM)
    star(512, 268, 27, 11, TEAL)
    star(682, 330, 34, 14, CREAM)
    sparkle(424, 392, 20, AMBER)
    sparkle(616, 408, 16, CREAM)

    # The crescent: thick amber-orange moon, horns up, cradling the cursor.
    # Drawn twice, a darker offset first, for a screen-print shadow edge.
    crescent(468, 566, 218, 566, 492, 192, (196, 74, 10))
    crescent(458, 556, 218, 556, 482, 192, ORANGE)
    crescent(458, 556, 218, 572, 470, 196, AMBER)

    # Terminal prompt chevron in cream: two thick strokes, open to the
    # left, nestled in the crescent's bowl pointing at the cursor.
    polygon([(386, 536), (416, 536), (478, 600), (448, 600)], CREAM)
    polygon([(448, 600), (478, 600), (416, 664), (386, 664)], CREAM)

    # Glowing cursor block: concentric screen-print halo shells in deepening
    # teal, then the solid core with a cream heart.
    rounded_rect(500, 452, 696, 716, 34, (0, 52, 66))
    rounded_rect(518, 470, 678, 698, 28, (0, 84, 92))
    rounded_rect(532, 484, 664, 684, 22, (0, 122, 124))
    rounded_rect(548, 500, 648, 668, 18, TEAL)
    rounded_rect(570, 522, 626, 646, 12, CREAM)
    # Cursor baseline underscore, the operator's quiet signature.
    rect(540, 694, 656, 712, TEAL)

    # Small orbit satellite dot trailing the crescent horn.
    disc(716, 452, 13, ORANGE)
    disc(716, 452, 6, CREAM)


def main():
    draw()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
