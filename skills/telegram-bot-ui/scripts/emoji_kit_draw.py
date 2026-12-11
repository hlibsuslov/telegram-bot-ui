#!/usr/bin/env python3
"""A small vector rasterizer for emoji UI kits, standard library only.

Draws what emoji_kit.py needs into RGBA canvases: monoline glyphs from a subset of SVG (path with M L H V C S Q T
A Z, line, polyline, polygon, circle, ellipse, rect with rx), round caps and joins, nonzero fills, rounded-rect
plates, bar bands, rotation and scale about a point, partial stroke reveal (for drawing animations) and PNG
output. Strokes are distance fields (a pixel's cover is how far it lies inside the stroke), fills are scanlines
with four sub-rows and exact horizontal cover, so edges are antialiased without supersampling the whole canvas.

Not a general SVG renderer: no transforms inside the SVG, no gradients, masks, text or CSS. Glyph sets such as
Lucide (ISC) or Tabler (MIT) draw with exactly these elements on a 24x24 viewBox.
"""
from __future__ import annotations

import math
import re
import struct
import xml.etree.ElementTree as ET
import zlib

Color = tuple[float, float, float, float]   # r, g, b in 0..1, alpha 0..1


def hex_color(text: str, alpha: float = 1.0) -> Color:
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", text.strip())
    if not m:
        raise ValueError(f"a colour is #RRGGBB, got {text!r}")
    v = int(m.group(1), 16)
    return ((v >> 16) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255, alpha)


# ---------------------------------------------------------------- canvas and PNG

class Canvas:
    """Premultiplied RGBA floats, row by row."""

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self.px = [0.0] * (width * height * 4)

    def paint(self, cover: "Cover", color: Color) -> None:
        """Source-over `color` through `cover`."""
        if cover.empty():
            return
        cr, cg, cb, ca = color
        px, w = self.px, self.w
        x0, y0, x1, y1 = cover.box
        buf = cover.buf
        for y in range(y0, y1):
            row = y * w
            for x in range(x0, x1):
                c = buf[row + x]
                if c <= 0.0:
                    continue
                s = ca * (c if c < 1.0 else 1.0)
                k = (row + x) * 4
                t = 1.0 - s
                px[k] = cr * s + px[k] * t
                px[k + 1] = cg * s + px[k + 1] * t
                px[k + 2] = cb * s + px[k + 2] * t
                px[k + 3] = s + px[k + 3] * t

    def crop(self, x: int, y: int, w: int, h: int) -> "Canvas":
        out = Canvas(w, h)
        for row in range(h):
            src = ((y + row) * self.w + x) * 4
            out.px[row * w * 4:(row + 1) * w * 4] = self.px[src:src + w * 4]
        return out

    def rgba(self) -> bytes:
        """Straight (not premultiplied) 8-bit RGBA."""
        out = bytearray(self.w * self.h * 4)
        px = self.px
        for i in range(self.w * self.h):
            k = i * 4
            a = px[k + 3]
            if a <= 0.0:
                continue
            inv = 1.0 / a
            out[k] = min(255, int(px[k] * inv * 255 + 0.5))
            out[k + 1] = min(255, int(px[k + 1] * inv * 255 + 0.5))
            out[k + 2] = min(255, int(px[k + 2] * inv * 255 + 0.5))
            out[k + 3] = min(255, int(a * 255 + 0.5))
        return bytes(out)

    def png(self) -> bytes:
        return encode_png(self.w, self.h, self.rgba())


def encode_png(width: int, height: int, rgba: bytes) -> bytes:
    """An 8-bit RGBA PNG, each row with the Sub filter (small for flat art)."""
    stride = width * 4
    raw = bytearray()
    for y in range(height):
        line = rgba[y * stride:(y + 1) * stride]
        raw.append(1)
        raw += line[:4]
        raw += bytes((line[i] - line[i - 4]) & 255 for i in range(4, stride))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def decode_png_rgba(data: bytes) -> tuple[int, int, bytes]:
    """Width, height and RGBA bytes of an 8-bit RGBA or RGB PNG (what this module and ffmpeg write)."""
    pos, idat, width, height, color = 8, b"", 0, 0, 6
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or color not in (2, 6) or interlace:
                raise ValueError("only 8-bit RGB or RGBA PNG without interlace")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    bpp = 4 if color == 6 else 3
    stride = width * bpp
    raw, prev, out = zlib.decompress(idat), bytearray(stride), bytearray()
    for y in range(height):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], (prev[i - bpp] if i >= bpp else 0)
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        if bpp == 4:
            out += line
        else:
            for i in range(0, stride, 3):
                out += line[i:i + 3] + b"\xff"
    return width, height, bytes(out)


# ---------------------------------------------------------------- cover buffers

class Cover:
    """How much of each pixel a shape covers (0..1), with the box that holds any cover."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.buf = [0.0] * (w * h)
        self.box = (w, h, 0, 0)

    def empty(self) -> bool:
        return self.box[0] >= self.box[2] or self.box[1] >= self.box[3]

    def grow(self, x0: int, y0: int, x1: int, y1: int) -> None:
        a, b, c, d = self.box
        self.box = (min(a, x0), min(b, y0), max(c, x1), max(d, y1))

    def scale(self, k: float) -> "Cover":
        if k < 1.0:
            self.buf = [v * k for v in self.buf]
        return self


def stroke_cover(w: int, h: int, polylines: list[tuple[list[tuple[float, float]], bool]], width: float) -> Cover:
    """Round-capped, round-joined strokes of `width` px along each polyline (closed ones join their ends)."""
    cov = Cover(w, h)
    buf = cov.buf
    hw = width / 2.0
    reach = hw + 1.0
    for points, closed in polylines:
        pts = list(points) + ([points[0]] if closed and len(points) > 1 else [])
        segs = list(zip(pts, pts[1:])) or ([(pts[0], pts[0])] if pts else [])
        for (ax, ay), (bx, by) in segs:
            x0 = max(0, int(math.floor(min(ax, bx) - reach)))
            x1 = min(w, int(math.ceil(max(ax, bx) + reach)) + 1)
            y0 = max(0, int(math.floor(min(ay, by) - reach)))
            y1 = min(h, int(math.ceil(max(ay, by) + reach)) + 1)
            if x0 >= x1 or y0 >= y1:
                continue
            cov.grow(x0, y0, x1, y1)
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            inv = 1.0 / l2 if l2 > 1e-12 else 0.0
            for y in range(y0, y1):
                py = y + 0.5 - ay
                row = y * w
                for x in range(x0, x1):
                    px = x + 0.5 - ax
                    t = (px * dx + py * dy) * inv
                    if t < 0.0:
                        t = 0.0
                    elif t > 1.0:
                        t = 1.0
                    ex, ey = px - t * dx, py - t * dy
                    c = hw + 0.5 - math.sqrt(ex * ex + ey * ey)
                    if c > buf[row + x]:
                        buf[row + x] = c if c < 1.0 else 1.0
    return cov


def fill_cover(w: int, h: int, polygons: list[list[tuple[float, float]]]) -> Cover:
    """Nonzero fill of the polygons: four sub-rows per pixel, exact cover along each sub-row."""
    cov = Cover(w, h)
    edges = []
    for poly in polygons:
        if len(poly) < 3:
            continue
        for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
            if ay != by:
                edges.append((ax, ay, bx, by, 1 if by > ay else -1))
    if not edges:
        return cov
    ymin = max(0, int(math.floor(min(min(e[1], e[3]) for e in edges))))
    ymax = min(h, int(math.ceil(max(max(e[1], e[3]) for e in edges))) + 1)
    buf = cov.buf
    for y in range(ymin, ymax):
        row = y * w
        for sub in (0.125, 0.375, 0.625, 0.875):
            sy = y + sub
            hits = []
            for ax, ay, bx, by, d in edges:
                lo, hi = (ay, by) if ay < by else (by, ay)
                if lo <= sy < hi:
                    hits.append((ax + (sy - ay) * (bx - ax) / (by - ay), d))
            if len(hits) < 2:
                continue
            hits.sort()
            wind = 0
            for i, (x, d) in enumerate(hits[:-1]):
                wind += d
                if wind == 0:
                    continue
                a, b = max(0.0, x), min(float(w), hits[i + 1][0])
                if b <= a:
                    continue
                cov.grow(int(a), y, min(w, int(math.ceil(b)) + 1), y + 1)
                for px in range(int(a), min(w, int(math.ceil(b)))):
                    part = min(b, px + 1.0) - max(a, float(px))
                    if part > 0:
                        buf[row + px] += part * 0.25
    x0, y0, x1, y1 = cov.box
    for y in range(y0, y1):
        for x in range(x0, x1):
            if buf[y * w + x] > 1.0:
                buf[y * w + x] = 1.0
    return cov


def round_rect_cover(w: int, h: int, x: float, y: float, rw: float, rh: float, radius: float,
                     ring: float = 0.0) -> Cover:
    """A rounded rectangle, or with ring > 0 only its inner border `ring` px wide."""
    cov = Cover(w, h)
    cx, cy, hx, hy = x + rw / 2, y + rh / 2, rw / 2, rh / 2
    r = max(0.0, min(radius, hx, hy))
    x0, y0 = max(0, int(math.floor(x - 1))), max(0, int(math.floor(y - 1)))
    x1, y1 = min(w, int(math.ceil(x + rw + 1))), min(h, int(math.ceil(y + rh + 1)))
    if x0 >= x1 or y0 >= y1:
        return cov
    cov.grow(x0, y0, x1, y1)
    buf = cov.buf
    for py in range(y0, y1):
        qy = abs(py + 0.5 - cy) - (hy - r)
        for px in range(x0, x1):
            qx = abs(px + 0.5 - cx) - (hx - r)
            out = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r
            if ring > 0:
                c = min(0.5 - out, out + ring + 0.5)
            else:
                c = 0.5 - out
            if c > 0:
                buf[py * w + px] = c if c < 1.0 else 1.0
    return cov


def capsule_cover(w: int, h: int, x0: float, x1: float, cy: float, height: float, round_left: bool,
                  round_right: bool) -> Cover:
    """A horizontal band from x0 to x1, `height` tall around cy; each end either a half circle inside [x0, x1]
    or a straight cut exactly on the pixel edge (so pieces placed side by side join without a seam)."""
    cov = Cover(w, h)
    r = height / 2.0
    if x1 - x0 <= 0:
        return cov
    if round_left and round_right and x1 - x0 < height:   # too short for two caps: one circle-ish blob
        r = (x1 - x0) / 2.0
    ly, hy = cy - height / 2.0, cy + height / 2.0
    bx0, by0 = max(0, int(math.floor(x0))), max(0, int(math.floor(ly)))
    bx1, by1 = min(w, int(math.ceil(x1))), min(h, int(math.ceil(hy)))
    cov.grow(bx0, by0, bx1, by1)
    buf = cov.buf
    lc, rc = x0 + r, x1 - r       # centres of the end circles
    for py in range(by0, by1):
        sy = py + 0.5
        vy = min(1.0, max(0.0, min(sy + 0.5 - ly, hy - (sy - 0.5))))   # vertical cover of a straight band
        for px in range(bx0, bx1):
            sx = px + 0.5
            if round_left and sx < lc:
                c = min(1.0, max(0.0, r + 0.5 - math.hypot(sx - lc, sy - cy)))
            elif round_right and sx > rc:
                c = min(1.0, max(0.0, r + 0.5 - math.hypot(sx - rc, sy - cy)))
            else:
                hcov = min(1.0, max(0.0, min(sx + 0.5 - x0, x1 - (sx - 0.5))))
                c = vy * hcov
            if c > buf[py * w + px]:
                buf[py * w + px] = c
    return cov


# ---------------------------------------------------------------- SVG subset

NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


class _Scanner:
    def __init__(self, text: str):
        self.s, self.i = text, 0

    def _skip(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t\r\n,":
            self.i += 1

    def command(self) -> str | None:
        self._skip()
        if self.i < len(self.s) and self.s[self.i].isalpha():
            self.i += 1
            return self.s[self.i - 1]
        return None

    def has_number(self) -> bool:
        self._skip()
        return self.i < len(self.s) and (self.s[self.i].isdigit() or self.s[self.i] in "+-.")

    def number(self) -> float:
        self._skip()
        m = NUM.match(self.s, self.i)
        if not m:
            raise ValueError(f"a number was expected at {self.s[self.i:self.i + 12]!r}")
        self.i = m.end()
        return float(m.group(0))

    def flag(self) -> int:
        self._skip()
        ch = self.s[self.i:self.i + 1]
        if ch not in ("0", "1"):
            raise ValueError("an arc flag is 0 or 1")
        self.i += 1
        return int(ch)


def _arc_points(x1, y1, rx, ry, phi_deg, large, sweep, x2, y2) -> list[tuple[float, float]]:
    """Points along an SVG elliptical arc (endpoint form, SVG 1.1 F.6.5), without the start point."""
    if (x1, y1) == (x2, y2):
        return []
    if rx == 0 or ry == 0:
        return [(x2, y2)]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(phi_deg % 360)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1:
        k = math.sqrt(lam)
        rx, ry = rx * k, ry * k
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a
    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    n = max(2, int(math.ceil(abs(dt) / (math.pi / 48))))
    out = []
    for i in range(1, n + 1):
        t = t1 + dt * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        out.append((cp * ex - sp * ey + cx, sp * ex + cp * ey + cy))
    out[-1] = (x2, y2)
    return out


def _bezier(p0, p1, p2, p3=None, steps: int = 20) -> list[tuple[float, float]]:
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        if p3 is None:
            out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
        else:
            out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                        u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def parse_path(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """SVG path data -> subpaths as (points, closed), curves and arcs flattened."""
    sc = _Scanner(d)
    subs: list[tuple[list[tuple[float, float]], bool]] = []
    pts: list[tuple[float, float]] = []
    x = y = sx = sy = 0.0
    last_ctrl = None
    cmd = None
    while True:
        c = sc.command()
        if c is None:
            if cmd is None or not sc.has_number():
                break
            c = {"M": "L", "m": "l"}.get(cmd, cmd)   # implicit repeat; a repeated moveto is a lineto
        cmd = c
        rel = c.islower()
        C = c.upper()
        if C == "Z":
            if pts:
                subs.append((pts, True))
            pts, x, y = [], sx, sy
            last_ctrl = None
            continue
        if C == "M":
            if pts:
                subs.append((pts, False))
            nx, ny = sc.number(), sc.number()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            sx, sy, pts = x, y, [(x, y)]
            last_ctrl = None
            continue
        if not pts:
            pts = [(x, y)]
        if C == "L":
            nx, ny = sc.number(), sc.number()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            pts.append((x, y))
            last_ctrl = None
        elif C == "H":
            nx = sc.number()
            x = x + nx if rel else nx
            pts.append((x, y))
            last_ctrl = None
        elif C == "V":
            ny = sc.number()
            y = y + ny if rel else ny
            pts.append((x, y))
            last_ctrl = None
        elif C in ("C", "S"):
            if C == "C":
                c1 = (sc.number(), sc.number())
                c1 = (x + c1[0], y + c1[1]) if rel else c1
            else:
                c1 = (2 * x - last_ctrl[0], 2 * y - last_ctrl[1]) if last_ctrl and last_ctrl[2] == "C" else (x, y)
            c2 = (sc.number(), sc.number())
            end = (sc.number(), sc.number())
            if rel:
                c2, end = (x + c2[0], y + c2[1]), (x + end[0], y + end[1])
            pts += _bezier((x, y), c1, c2, end)
            last_ctrl = (c2[0], c2[1], "C")
            x, y = end
        elif C in ("Q", "T"):
            if C == "Q":
                c1 = (sc.number(), sc.number())
                c1 = (x + c1[0], y + c1[1]) if rel else c1
            else:
                c1 = (2 * x - last_ctrl[0], 2 * y - last_ctrl[1]) if last_ctrl and last_ctrl[2] == "Q" else (x, y)
            end = (sc.number(), sc.number())
            if rel:
                end = (x + end[0], y + end[1])
            pts += _bezier((x, y), c1, end, None, 16)
            last_ctrl = (c1[0], c1[1], "Q")
            x, y = end
        elif C == "A":
            rx, ry, rot = sc.number(), sc.number(), sc.number()
            large, sweep = sc.flag(), sc.flag()
            nx, ny = sc.number(), sc.number()
            ex, ey = (x + nx, y + ny) if rel else (nx, ny)
            pts += _arc_points(x, y, rx, ry, rot, large, sweep, ex, ey)
            x, y = ex, ey
            last_ctrl = None
        else:
            raise ValueError(f"path command {c!r} is not supported")
    if pts:
        subs.append((pts, False))
    return subs


def _ellipse(cx, cy, rx, ry, n: int = 96) -> list[tuple[float, float]]:
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _rect(x, y, w, h, rx, ry) -> list[tuple[float, float]]:
    if rx <= 0 and ry <= 0:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    rx, ry = min(rx or ry, w / 2), min(ry or rx, h / 2)
    out = []
    for cx, cy, a0 in ((x + w - rx, y + ry, -90), (x + w - rx, y + h - ry, 0), (x + rx, y + h - ry, 90),
                       (x + rx, y + ry, 180)):
        for i in range(13):
            a = math.radians(a0 + 90 * i / 12)
            out.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return out


class Shape:
    """One SVG element: its outline (subpaths) and how it is painted."""

    def __init__(self, subpaths, stroke: str | None, fill: str | None, width: float):
        self.subpaths, self.stroke, self.fill, self.width = subpaths, stroke, fill, width


def _num(el, name, default=0.0) -> float:
    v = el.get(name)
    if v is None:
        return default
    m = NUM.match(v.strip())
    return float(m.group(0)) if m else default


INK_NAMES = {"currentcolor", "#000", "#000000", "black", "inherit"}


def _paint(value: str | None, inherited: str | None) -> str | None:
    if value is None:
        return inherited
    v = value.strip().lower()
    if v in ("none", "transparent"):
        return None
    if v in INK_NAMES:
        return "ink"
    return value.strip()


def parse_svg(text: str, *, stroke_width: float = 2.0) -> tuple[tuple[float, float, float, float], list[Shape]]:
    """viewBox and shapes of an SVG document or of bare elements (wrapped in a 24x24 <svg>)."""
    if re.search(r"<!DOCTYPE|<!ENTITY", text, flags=re.I):
        raise ValueError("an SVG with a DOCTYPE or entities is not read")   # no entity expansion, ever
    body = re.sub(r"<\?xml.*?\?>|<!--.*?-->", "", text, flags=re.S).strip()   # a licence comment, a prolog
    if not body.startswith("<svg"):
        body = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
                f"stroke-width='{stroke_width}'>{body}</svg>")
    root = ET.fromstring(body)

    def tag(el) -> str:
        return el.tag.rsplit("}", 1)[-1]
    if tag(root) != "svg":
        raise ValueError("not an SVG document")
    vb = root.get("viewBox") or root.get("viewbox")
    if vb:
        box = tuple(float(v) for v in re.split(r"[ ,]+", vb.strip()))
    else:
        box = (0.0, 0.0, _num(root, "width", 24), _num(root, "height", 24))
    if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
        raise ValueError("the SVG needs a viewBox with a size")
    shapes: list[Shape] = []

    def walk(el, stroke, fill, width):
        stroke = _paint(el.get("stroke"), stroke)
        fill = _paint(el.get("fill"), fill)
        if el.get("stroke-width") is not None:
            width = _num(el, "stroke-width", width)
        name = tag(el)
        subs = None
        if name == "path":
            subs = parse_path(el.get("d", ""))
        elif name == "line":
            subs = [([(_num(el, "x1"), _num(el, "y1")), (_num(el, "x2"), _num(el, "y2"))], False)]
        elif name in ("polyline", "polygon"):
            nums = [float(v) for v in NUM.findall(el.get("points", ""))]
            pts = list(zip(nums[0::2], nums[1::2]))
            subs = [(pts, name == "polygon")]
        elif name == "circle":
            r = _num(el, "r")
            subs = [(_ellipse(_num(el, "cx"), _num(el, "cy"), r, r), True)] if r > 0 else []
        elif name == "ellipse":
            subs = [(_ellipse(_num(el, "cx"), _num(el, "cy"), _num(el, "rx"), _num(el, "ry")), True)]
        elif name == "rect":
            subs = [(_rect(_num(el, "x"), _num(el, "y"), _num(el, "width"), _num(el, "height"), _num(el, "rx"),
                           _num(el, "ry")), True)]
        elif name in ("svg", "g"):
            for child in el:
                walk(child, stroke, fill, width)
            return
        if subs:
            shapes.append(Shape(subs, stroke, fill, width))
    root_width = _num(root, "stroke-width", stroke_width) if root.get("stroke-width") else stroke_width
    for child in root:
        walk(child, _paint(root.get("stroke"), None), _paint(root.get("fill"), "ink"), root_width)
    return box, shapes


# ---------------------------------------------------------------- drawing glyphs

def _transform(points, m):
    a, b, c, d, e, f = m
    return [(a * x + c * y + e, b * x + d * y + f) for x, y in points]


def glyph_matrix(view: tuple[float, float, float, float], x: float, y: float, size: float, *, angle: float = 0.0,
                 scale: float = 1.0) -> tuple[float, ...]:
    """viewBox -> a size x size box at (x, y), the glyph centred, then turned by `angle` degrees and scaled
    about the box centre."""
    vx, vy, vw, vh = view
    k = size / max(vw, vh) * scale
    cx, cy = x + size / 2, y + size / 2
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    vcx, vcy = vx + vw / 2, vy + vh / 2          # p' = R * S * (p - view centre) + box centre
    return (k * ca, k * sa, -k * sa, k * ca, cx - k * (ca * vcx - sa * vcy), cy - k * (sa * vcx + ca * vcy))


def _clip_length(subpaths, keep: float):
    """The first `keep` share (0..1) of the total outline length, for a drawing-on animation."""
    if keep >= 1.0:
        return subpaths
    runs = []
    for pts, closed in subpaths:
        seq = list(pts) + ([pts[0]] if closed and len(pts) > 1 else [])
        runs.append(seq)
    total = sum(math.dist(a, b) for seq in runs for a, b in zip(seq, seq[1:]))
    left = total * max(0.0, keep)
    out = []
    for seq in runs:
        if left <= 0:
            break
        kept = [seq[0]]
        for a, b in zip(seq, seq[1:]):
            step = math.dist(a, b)
            if step <= left:
                kept.append(b)
                left -= step
            else:
                t = left / step if step else 0
                kept.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                left = 0
                break
        out.append((kept, False))
    return out


def draw_glyph(canvas: Canvas, view, shapes: list[Shape], *, x: float, y: float, size: float, ink: Color,
               angle: float = 0.0, scale: float = 1.0, reveal: float = 1.0, opacity: float = 1.0,
               stroke_scale: float = 1.0, colors: dict[str, Color] | None = None) -> None:
    """Paint the glyph's shapes into `canvas`: fills first, then strokes, in document order."""
    m = glyph_matrix(view, x, y, size, angle=angle, scale=scale)
    k = math.hypot(m[0], m[1])
    for shape in shapes:
        subs = [(_transform(pts, m), closed) for pts, closed in shape.subpaths]
        for paint, which in ((shape.fill, "fill"), (shape.stroke, "stroke")):
            if paint is None:
                continue
            color = ink if paint == "ink" else (colors or {}).get(paint) or hex_color(paint)
            color = (color[0], color[1], color[2], color[3] * opacity)
            if which == "fill":
                if reveal < 1.0:
                    color = (color[0], color[1], color[2], color[3] * max(0.0, (reveal - 0.6) / 0.4))
                cov = fill_cover(canvas.w, canvas.h, [pts for pts, _ in subs])
            else:
                cov = stroke_cover(canvas.w, canvas.h, _clip_length(subs, reveal), shape.width * k * stroke_scale)
            canvas.paint(cov, color)
