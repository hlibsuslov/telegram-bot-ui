#!/usr/bin/env python3
"""Emoji UI kits: icons drawn across 2x2 premium emoji, progress and value bars, dividers, animated icons, and the
messages that lay them out next to text.

A kit is one or two custom emoji sets made as interface parts, not as a picture: an icon spans two text lines (its
top tiles start the title line, its bottom tiles start the line under it), a bar is a row of pieces whose fill is
counted in quarters, a divider is one repeated piece. Offline unless a command says live or online.

  py -3 scripts/emoji_kit.py glyphs [--library lucide]               # what can be drawn
  py -3 scripts/emoji_kit.py fetch lucide --to icon-libraries/lucide # online: SVG files and licence from npm
  py -3 scripts/emoji_kit.py compare --libraries builtin,lucide,tabler --out compare/   # pick a look
  py -3 scripts/emoji_kit.py make --preset starter --library lucide --plate black --out kit/
  py -3 scripts/emoji_kit.py preview layout.json --kit kit/          # the screen as each client draws it
  py -3 scripts/emoji_kit.py check kit/
  py -3 scripts/emoji_kit.py publish kit/ --owner 123 --dry-run --bot-username my_bot
  TELEGRAM_LIVE=1 TELEGRAM_TEST_BOT_TOKEN=... py -3 scripts/emoji_kit.py publish kit/ --owner 123
  py -3 scripts/emoji_kit.py compose layout.json --kit kit/ [--html]  # text + entities from the published ids
  TELEGRAM_LIVE=1 ... py -3 scripts/emoji_kit.py send layout.json --kit kit/ --chat 123
  TELEGRAM_LIVE=1 ... py -3 scripts/emoji_kit.py adopt some_set_by_bot --groups pieces:10,icons:2x2 --out theirs/

Rules, client measurements and design guidance: references/emoji-kits.md. Video tiles come from emoji_mosaic.py, so
an animated icon keeps the mosaic's frame rules (one frame rate, frame count and timestamps for its four tiles).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emoji_kit_draw as draw     # noqa: E402
import emoji_mosaic as em         # noqa: E402

SCHEMA = "tg-emoji-kit/v1"
IDS_SCHEMA = "tg-emoji-kit-ids/v1"
LAYOUT_SCHEMA = "tg-emoji-layout/v1"
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLYPHS_FILE = os.path.join(SKILL, "data", "emoji", "kit-glyphs.json")
LIBRARIES_FILE = os.path.join(SKILL, "data", "emoji", "kit-libraries.json")
BRANDS_FILE = os.path.join(SKILL, "data", "emoji", "kit-brands.json")
TILE = em.TILE
MAX_SET = em.MAX_SET
DEFAULT_MAX_EMOJI = em.DEFAULT_MAX_EMOJI
MAX_TEXT = 4096                  # sendMessage: 1-4096 characters after entities parsing
DEFAULT_TITLE = "UI kit via @hlixli"
SPACER = "▫️"         # ▫️ under an icon's other three tiles: notifications show one icon, not four
EXIT_UNKNOWN = em.EXIT_UNKNOWN

# The house palette (the same eight tokens as every preview this skill writes): a kit draws only these colours.
INK, SLATE, MIST, WHITE = "#0F172A", "#62748E", "#CAD5E2", "#FFFFFF"
BLUE, GREEN, AMBER, RED = "#155DFC", "#00A63E", "#E17100", "#E7000B"

# A plate is the icon's background. Black and white each carry a hairline so they stay apart from the bubble they sit
# on: a dark plate on a dark theme and a white plate on a white bubble would otherwise vanish into it.
PLATES = {
    "black": {"fill": INK, "glyph": WHITE, "ring": SLATE,
              "about": "dark slate, white glyph; a slate hairline parts it from dark bubbles"},
    "white": {"fill": WHITE, "glyph": INK, "ring": MIST,
              "about": "white, dark slate glyph; a light slate hairline parts it from white bubbles"},
    "blue": {"fill": BLUE, "glyph": WHITE, "about": "brand blue: the one accent, for the main item"},
    "green": {"fill": GREEN, "glyph": WHITE, "about": "done, healthy, growing"},
    "amber": {"fill": AMBER, "glyph": WHITE, "about": "attention, in progress"},
    "red": {"fill": RED, "glyph": WHITE, "about": "errors only, sparingly"},
    "mist": {"fill": MIST, "glyph": INK, "about": "quiet light slate"},
    "none": {"fill": None, "glyph": WHITE, "about": "glyph only, repainted to the text colour (adaptive set)"},
    "brand": {"fill": "brand", "glyph": "auto",
              "about": "a logo's own colour as the plate, the mark in white or dark slate, whichever reads better"},
}
BAR_COLORS = {"blue": BLUE, "green": GREEN, "amber": AMBER, "red": RED, "adaptive": WHITE}
SQUARES = {"blue": "\U0001f7e6", "green": "\U0001f7e9", "amber": "\U0001f7e7", "red": "\U0001f7e5",
           "adaptive": "⬛"}
EMPTY_SQUARE = "⬜"
TRACK_ALPHA = 0.35               # fixed-colour bars: the track is slate at 35%, so it blends into either theme
ADAPTIVE_TRACK_ALPHA = 0.3       # adaptive bars: the track is the text colour at 30% (Unverified: kept by repainting)

# Text mode (a custom emoji next to text) per client, read from their source code in Nov 2026 (lib_ui b635328ff7,
# Telegram-Android 5fc363df8f, Telegram-iOS 24638bc69b, telegram-tt 6a44e56ba8, tweb 4cef169d5e). An emoji is taller
# than the line on Desktop, Android and iOS, so the rows of a 2x2 icon overlap; the web clients leave a 1 px gap.
# Adjacent emoji on one line touch everywhere (Android overlaps them by 1 physical px).
CLIENTS = {
    "desktop": {"label": "Telegram Desktop, 135%", "emoji": 27.0, "line": 25.0, "font": 17.5, "dx": 0.0,
                "light": ("#FFFFFF", "#000000"), "dark": ("#182533", "#F5F5F5")},
    "android": {"label": "Android, 16 dp", "emoji": 22.8, "line": 19.0, "font": 16.0, "dx": -0.33,
                "light": ("#FFFFFF", "#000000"), "dark": ("#1F2936", "#FFFFFF")},
    "ios": {"label": "iOS, 17 pt", "emoji": 24.0, "line": 22.7, "font": 17.0, "dx": 0.0,
            "light": ("#FFFFFF", "#000000"), "dark": ("#262628", "#FFFFFF")},
    "web": {"label": "Web A and Web K, 16 px", "emoji": 20.0, "line": 21.0, "font": 16.0, "dx": 0.0,
            "light": ("#FFFFFF", "#000000"), "dark": ("#212121", "#FFFFFF")},
}
# How far the rows of a 2x2 icon overlap, as a share of the emoji: Android 0.167, about 0.18 once a message holds four
# or more custom emoji (a 2x2 icon always does), Desktop 0.07-0.10, iOS 0.054, web -0.05 (a gap). No cut is exact on
# all of them. A plain cut hides a band of the art where a client overlaps more and draws a band twice where it
# overlaps less (a gear's hole cut in half on Android, a globe's equator doubled on iOS). So a 2x2 part's top tiles
# end with the junction row repeated instead of the art the bottom tiles hold again (seam_tiles): a client that
# overlaps less shows the shape a few rows taller, straight, never doubled. The default cut sits halfway between
# Android and iOS, so neither is off by more than 7 rows of a 200 px icon: the shape is a few rows shorter or taller
# at the junction, never cut through or doubled. The glyph stays centred on its plate: an earlier version moved it up
# to 10 px to keep strokes off the junction, and an off-centre glyph showed on every client (Nov 2026).
DEFAULT_SEAM = 0.11
# The overlaps a 2x2 part meets: Android with four or more custom emoji, Android, Desktop at 100% and 135%, iOS.
CLIENT_OVERLAPS = (0.18, 0.167, 0.10, 0.074, 0.054)
# The emoji picker lays each set out in rows of C, a new row per set, with no collapse for installed sets of a Premium
# user. C comes from the panel's width (Client code, Nov 2026): 8 on Android below about 405 dp, on iPhones below
# 420 pt and in Web A and Web K on a computer; 9 on Telegram Desktop's default panel and on wider Android phones; 10 on
# the largest iPhones; 7 in Web K on a narrow phone. Sets are ordered for 8: whole icons in the commonest picker.
PICKER_COLUMNS = 8
SEAMS = {"balanced": DEFAULT_SEAM, "android": 0.167, "desktop": 0.08, "ios": 0.054, "web": -0.05, "none": 0.0}


def parse_seam(text) -> float:
    """A seam name (balanced, the default; android, desktop, ios, web, none) or a share of an emoji, -0.1..0.5. A
    positive seam is exact for a client that overlaps the rows by that much; a client that overlaps them less sees the
    junction row repeated (seam_tiles). Negative means the rows stand apart (the web's gap), so the art skips the rows
    that fall into it."""
    if isinstance(text, (int, float)):
        value = float(text)
    elif str(text).strip().lower() in SEAMS:
        value = SEAMS[str(text).strip().lower()]
    else:
        try:
            value = float(text)
        except ValueError:
            raise KitError(f"--seam is one of {', '.join(SEAMS)} or a number") from None
    if not -0.1 <= value <= 0.5:
        raise KitError("--seam is a share of an emoji, -0.1..0.5")
    return value


class KitError(Exception):
    """A rule of Telegram or of this tool would be broken; the message says which."""


# ---------------------------------------------------------------- glyph sources

def _load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def libraries() -> dict:
    return _load_json(LIBRARIES_FILE)["libraries"]


class Glyph:
    def __init__(self, name: str, view, shapes, emoji: str, source: str, words=(), slots=(), color: str | None = None,
                 title: str | None = None):
        self.name, self.view, self.shapes, self.emoji, self.source = name, view, shapes, emoji, source
        self.words, self.slots, self.color, self.title = list(words), list(slots), color, title or name


def brands() -> dict:
    return _load_json(BRANDS_FILE)


def collection_glyphs(keys: list[str]) -> list[str]:
    """Brand slugs of the named collections ("all" for every one), in collection order, without repeats."""
    cols = brands()["collections"]
    chosen = list(cols) if keys == ["all"] else keys
    out = []
    for key in chosen:
        if key not in cols:
            raise KitError(f"unknown collection {key!r}; known: {', '.join(cols)}")
        out += [b for b in cols[key]["brands"] if b not in out]
    return out


def _brand_facts(folder: str) -> dict[str, dict]:
    """slug -> {hex, title, emoji}: the fetched package's own data first, then this skill's collections."""
    data = brands()
    emoji_of = {slug: col["emoji"] for col in data["collections"].values() for slug in col["brands"]}
    facts = {slug: {"hex": b["hex"], "title": b["title"]} for slug, b in data["brands"].items()}
    path = os.path.join(folder, "simple-icons.json")
    if os.path.isfile(path):
        listed = _load_json(path)
        for item in listed if isinstance(listed, list) else []:
            facts[item["slug"]] = {"hex": item.get("hex"), "title": item.get("title")}
    for slug in facts:
        facts[slug]["emoji"] = emoji_of.get(slug, "\U0001f3f7\ufe0f")
    return facts


def builtin_glyphs() -> dict[str, dict]:
    return _load_json(GLYPHS_FILE)["glyphs"]


def library_dir(name: str, explicit: str | None) -> str:
    return explicit or os.path.join("icon-libraries", name)


def load_glyphs(library: str = "builtin", icons_dir: str | None = None, extra_svg: list[str] | None = None,
                only: list[str] | None = None) -> tuple[dict[str, Glyph], list[str]]:
    """Glyphs by built-in name from one library, plus any SVG files given; and the names that library lacks."""
    base = builtin_glyphs()
    wanted = only or list(base)
    found: dict[str, Glyph] = {}
    missing: list[str] = []
    if library == "builtin":
        for name in wanted:
            if name not in base:
                missing.append(name)
                continue
            g = base[name]
            view, shapes = draw.parse_svg(g["svg"])
            found[name] = Glyph(name, view, shapes, g["emoji"], "builtin", g.get("words", ()), g.get("slots", ()))
    else:
        libs = libraries()
        if library not in libs:
            raise KitError(f"unknown library {library!r}; known: {', '.join(libs)}")
        folder = library_dir(library, icons_dir)
        if not os.path.isdir(folder):
            raise KitError(f"{folder} does not exist: run `emoji_kit.py fetch {library}` first (online), or pass "
                           "--icons-dir to where its SVG files are")
        is_brands = bool(libs[library].get("brands"))
        names = libs[library].get("names", {})
        facts = _brand_facts(folder) if is_brands else {}
        if is_brands and not only:
            raise KitError(f"{library} holds thousands of logos: name them (--glyphs) or pick --collection")
        for name in wanted:
            file = name if is_brands else names.get(name)
            path = os.path.join(folder, f"{file}.svg") if file and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", file) \
                else None
            if not path or not os.path.isfile(path):
                missing.append(name)
                continue
            with open(path, encoding="utf-8") as fh:
                view, shapes = draw.parse_svg(fh.read())
            if is_brands:
                f = facts.get(name, {})
                color = f"#{f['hex']}" if re.fullmatch(r"[0-9A-Fa-f]{6}", f.get("hex") or "") else None
                found[name] = Glyph(name, view, shapes, f.get("emoji", "\U0001f3f7\ufe0f"), library, color=color,
                                    title=f.get("title"))
                continue
            g = base.get(name, {})
            found[name] = Glyph(name, view, shapes, g.get("emoji", "\u2b1c"), library, g.get("words", ()),
                                g.get("slots", ()))
    for path in extra_svg or []:
        files = ([os.path.join(path, f) for f in sorted(os.listdir(path)) if f.endswith(".svg")]
                 if os.path.isdir(path) else [path])
        for file in files:
            name = os.path.splitext(os.path.basename(file))[0].lower()
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", name):
                raise KitError(f"{file}: glyph names are lowercase letters, digits and dashes")
            with open(file, encoding="utf-8") as fh:
                view, shapes = draw.parse_svg(fh.read())
            found[name] = Glyph(name, view, shapes, base.get(name, {}).get("emoji", "⬜"), "svg")
    return found, missing


# ---------------------------------------------------------------- drawing parts

def plate_of(name: str, custom: dict | None = None) -> dict:
    plates = {**PLATES, **(custom or {})}
    if name not in plates:
        raise KitError(f"unknown plate {name!r}; known: {', '.join(plates)}")
    p = plates[name]
    for key in ("fill", "glyph", "ring"):
        if p.get(key) and p[key] not in ("brand", "auto"):
            draw.hex_color(p[key])
    return p


def _luminance(hex_: str) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b, _ = draw.hex_color(hex_)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two #RRGGBB colours, 1..21."""
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


LOGO_CONTRAST = 2.0      # Heuristic: below this a brand-coloured mark is hard to see on its plate at phone size


def icon_colors(glyph: Glyph, plate: dict) -> tuple[str | None, str]:
    """(plate fill, glyph ink) for this glyph. A brand plate takes the logo's colour and inks the mark white or dark
    slate, whichever contrasts more; on any other filled plate a logo keeps its own colour when it stays readable
    there, else the plate's usual ink."""
    fill = plate.get("fill")
    ink = plate.get("glyph") or WHITE
    if fill == "brand":
        fill = glyph.color or BLUE
    if ink == "auto":
        ink = WHITE if contrast(WHITE, fill or WHITE) >= LOGO_CONTRAST else INK
    elif glyph.color and fill and plate.get("fill") != "brand" and contrast(glyph.color, fill) >= LOGO_CONTRAST:
        ink = glyph.color
    return fill, ink


def render_icon(glyph: Glyph, plate: dict, cells: int, *, seam: float = DEFAULT_SEAM, glyph_size: float = 0.54,
                stroke_scale: float = 1.0, angle: float = 0.0, scale: float = 1.0, reveal: float = 1.0,
                opacity: float = 1.0, dy: float = 0.0) -> draw.Canvas:
    """The art of one icon, cells x cells emoji wide. A 2x2 icon is drawn (2*100 - overlap) px tall, the height it
    has once Telegram overlaps its two rows; the bottom tiles are cut from overlap px higher (cut_icon). The glyph is
    centred on the plate; `dy` moves it down (tests only)."""
    side = cells * TILE
    lap = round(seam * TILE) if cells > 1 else 0
    w, h = side, side - lap * (cells - 1)
    cv = draw.Canvas(w, h)
    inset = round(side * 0.04)
    radius = side * 0.23
    fill, ink = icon_colors(glyph, plate)
    if fill:
        cv.paint(draw.round_rect_cover(w, h, inset, inset, w - 2 * inset, h - 2 * inset, radius),
                 draw.hex_color(fill))
        if plate.get("ring"):
            cv.paint(draw.round_rect_cover(w, h, inset, inset, w - 2 * inset, h - 2 * inset, radius,
                                           ring=max(2.0, side * 0.018)), draw.hex_color(plate["ring"]))
    size = min(w, h) * (glyph_size if fill else 0.8)
    x, y = (w - size) / 2, (h - size) / 2
    if glyph.color:                      # a logo: centre what is drawn, not its box (QIWI sat 4.5 px off in its own)
        cx, cy = ink_centre(glyph, size, stroke_scale)
        x, y = x + size / 2 - cx, y + size / 2 - cy
    draw.draw_glyph(cv, glyph.view, glyph.shapes, x=x, y=y + dy, size=size,
                    ink=draw.hex_color(ink), angle=angle, scale=scale, reveal=reveal, opacity=opacity,
                    stroke_scale=stroke_scale)
    return cv


_INK_CENTRES: dict = {}


def ink_centre(glyph: Glyph, size: float, stroke_scale: float = 1.0) -> tuple[float, float]:
    """The centre of a glyph's drawn pixels when it is drawn `size` px wide at (0, 0). Line icons keep their designed
    grid (a play triangle sits right of centre on purpose); logos are centred by this, since Simple Icons fits each
    mark to its 24 px box by its longer side only and leaves some off-centre in the other."""
    key = (id(glyph.shapes), round(size, 2), stroke_scale)
    if key not in _INK_CENTRES:
        side = math.ceil(size) + 2
        probe = draw.Canvas(side, side)
        draw.draw_glyph(probe, glyph.view, glyph.shapes, x=1, y=1, size=size, ink=draw.hex_color(WHITE),
                        stroke_scale=stroke_scale)
        px = probe.px
        xs, ys = [], []
        for yy in range(side):
            for xx in range(side):
                if px[(yy * side + xx) * 4 + 3] > 127:
                    xs.append(xx)
                    ys.append(yy)
        _INK_CENTRES[key] = ((min(xs) + max(xs) + 1) / 2 - 1, (min(ys) + max(ys) + 1) / 2 - 1) if xs else             (size / 2, size / 2)
    return _INK_CENTRES[key]


def seam_tiles(art: draw.Canvas, cols: int, lap: int) -> list[draw.Canvas]:
    """The tiles of a part two rows tall, row by row. The bottom row holds art rows 100 - lap .. 200 - lap; the top
    row holds the art above them and, in its last `lap` rows, the bottom row's first art row repeated. A client that
    overlaps the rows by `lap` hides that strip, one that overlaps less shows part of it as a straight continuation
    where a plain cut would show the bottom row's first rows twice; one that overlaps more hides the art's last rows
    above the junction. With lap <= 0 (rows apart) the art is cut as it is."""
    row_bytes = TILE * 4
    tiles = []
    for r in range(2):
        y = r * (TILE - lap)
        for c in range(cols):
            tile = draw.Canvas(TILE, TILE)
            rows = min(TILE, art.h - y) if r or lap <= 0 else TILE - lap
            part = art.crop(c * TILE, y, TILE, rows)
            tile.px[:len(part.px)] = part.px
            if r == 0 and lap > 0:
                junction = art.crop(c * TILE, TILE - lap, TILE, 1).px
                for k in range(TILE - lap, TILE):
                    tile.px[k * row_bytes:(k + 1) * row_bytes] = junction
            tiles.append(tile)
    return tiles


def cut_icon(cv: draw.Canvas, cells: int, seam: float = DEFAULT_SEAM) -> list[bytes]:
    """PNG tiles row by row. Row r starts r * (100 - overlap) px down the art, so where a client overlaps the rows
    by `seam` of an emoji the art joins exactly; a 2x2 icon's top row repeats the junction row below that (seam_tiles),
    so clients that overlap less show the art whole too."""
    if cells == 2:
        return [t.png() for t in seam_tiles(cv, 2, round(seam * TILE))]
    lap = round(seam * TILE) if cells > 1 else 0
    tiles = []
    for r in range(cells):
        for c in range(cells):
            y = r * (TILE - lap)
            tile = cv.crop(c * TILE, y, TILE, min(TILE, cv.h - y))
            if tile.h < TILE:                     # only when a seam is larger than a tile: pad with transparency
                pad = draw.Canvas(TILE, TILE)
                pad.px[:len(tile.px)] = tile.px
                tile = pad
            tiles.append(tile.png())
    return tiles


BAND = 40.0          # bar band height in a 100 px tile (the reference design's bar is about 45% of the emoji)
PAD = 6.0            # space before a bar's first cap and after its last one


def _end(q: int) -> float:
    return TILE - PAD if q == 4 else TILE * q / 4


def _stripes(cov: "draw.Cover", shift: float, period: float = 25.0) -> "draw.Cover":
    """The part of `cov` under diagonal stripes half a period wide, moving right by `shift` px. The period divides
    the 100 px tile, so a stripe leaving one piece enters the next one in the same place."""
    out = draw.Cover(cov.w, cov.h)
    out.box = cov.box
    half = period / 2
    x0, y0, x1, y1 = cov.box
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = cov.buf[y * cov.w + x]
            if c <= 0:
                continue
            u = (x + 0.5 + (y + 0.5) - shift) % period
            d = min(u, half - u) if u < half else -min(u - half, period - u)   # signed distance along u
            k = min(1.0, max(0.0, d / 1.4142 + 0.5))
            out.buf[y * cov.w + x] = c * k
    return out


def _bar_canvas(style: str, piece: str, color: str, t: float | None = None) -> "draw.Canvas":
    """One 100x100 bar piece; t (0..1, the loop's phase) moves the stripes of live fills and pulses a live segment.
    Names: value `start`, `mid`, `end1`..`end4`, `solo1`..`solo4`; progress and progress-live
    `<start|mid|end>.<empty|full|q1..q4>` (q = the fill's rounded end at that quarter of the piece; the end piece has
    no `full`, its q4 is full); stripes `start`, `mid`, `end`; segments `on`, `half`, `off`, and `live` in
    segments-live; divider `rule`."""
    cv = draw.Canvas(TILE, TILE)
    fill = draw.hex_color(BAR_COLORS[color])
    adaptive = color == "adaptive"
    track = draw.hex_color(WHITE, ADAPTIVE_TRACK_ALPHA) if adaptive else draw.hex_color(SLATE, TRACK_ALPHA)
    cy = TILE / 2
    live = t is not None and style in ("progress-live", "stripes")

    def band(x0, x1, left, right, paint, height=BAND, striped=False):
        cov = draw.capsule_cover(TILE, TILE, x0, x1, cy, height, left, right)
        if striped and live:
            if adaptive:      # repainted to one colour: the stripes are where the fill is thinner
                cv.paint(cov, (paint[0], paint[1], paint[2], 0.55))
                cv.paint(_stripes(cov, t * 25.0), (paint[0], paint[1], paint[2], 1.0))
                return
            cv.paint(cov, paint)
            cv.paint(_stripes(cov, t * 25.0), draw.hex_color(WHITE, 0.3))
            return
        cv.paint(cov, paint)
    if style == "value":
        if piece == "start":
            band(PAD, TILE, True, False, fill)
        elif piece == "mid":
            band(0, TILE, False, False, fill)
        elif re.fullmatch(r"end[1-4]", piece):
            band(0, _end(int(piece[3])), False, True, fill)
        elif re.fullmatch(r"solo[1-4]", piece):
            band(PAD, max(_end(int(piece[4])), PAD + 8), True, True, fill)
        else:
            raise KitError(f"no value bar piece {piece!r}")
    elif style in ("progress", "progress-live", "stripes"):
        if style == "stripes":
            if piece not in ("start", "mid", "end"):
                raise KitError(f"no stripes piece {piece!r}")
            piece = {"start": "start.full", "mid": "mid.full", "end": "end.q4"}[piece]
        m = re.fullmatch(r"(start|mid|end)\.(empty|full|q[1-4])", piece)
        if not m or (m.group(1) == "end" and m.group(2) == "full"):
            raise KitError(f"no progress bar piece {piece!r}")
        pos, state = m.groups()
        x0, x1 = (PAD if pos == "start" else 0.0), (TILE - PAD if pos == "end" else float(TILE))
        band(x0, x1, pos == "start", pos == "end", track)
        if state == "full":
            band(x0, x1, pos == "start", False, fill, striped=True)
        elif state.startswith("q"):
            q = int(state[1])
            band(x0, max(_end(q) if pos == "end" or q < 4 else float(TILE), x0 + 8), pos == "start", True, fill,
                 striped=True)
    elif style in ("segments", "segments-live"):
        if piece == "on":
            band(10, 90, True, True, fill, 36)
        elif piece == "off":
            band(10, 90, True, True, track, 36)
        elif piece == "half":
            band(10, 90, True, True, track, 36)
            band(10, 50, True, True, fill, 36)
        elif piece == "live" and style == "segments-live":
            band(10, 90, True, True, track, 36)
            phase = 0.0 if t is None else 0.5 - 0.5 * math.cos(2 * math.pi * t)
            band(10, 90, True, True, (fill[0], fill[1], fill[2], 0.25 + 0.75 * phase), 36)
        else:
            raise KitError(f"no segments piece {piece!r}")
    elif style == "divider":
        band(0, TILE, False, False, draw.hex_color(WHITE, 0.45) if adaptive else draw.hex_color(SLATE, 0.6), 5)
    elif style in CONTROL_STYLES:
        return _control_canvas(style, piece, color)
    elif style in CHART_STYLES:
        return _chart_canvas(style, piece, color)
    else:
        raise KitError(f"unknown bar style {style!r}")
    return cv


CONTROL_STYLES = ("stars", "checks", "radios", "toggles")


def _star(cx: float, cy: float, outer: float, inner_ratio: float = 0.45) -> list[tuple[float, float]]:
    pts = []
    for i in range(10):
        r = outer if i % 2 == 0 else outer * inner_ratio
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _minus(a: "draw.Cover", b: "draw.Cover") -> "draw.Cover":
    """a with b cut out: an adaptive control's mark is a hole, so the client's repaint leaves it see-through."""
    out = draw.Cover(a.w, a.h)
    out.box = a.box
    out.buf = [x * (1.0 - min(1.0, y)) for x, y in zip(a.buf, b.buf)]
    return out


def _clip_left(cov: "draw.Cover", x_max: int) -> "draw.Cover":
    out = draw.Cover(cov.w, cov.h)
    out.box = cov.box
    out.buf = [v if (i % cov.w) < x_max else 0.0 for i, v in enumerate(cov.buf)]
    return out


CHART_STYLES = ("columns", "spark", "ring", "delta")
SPARK_LEVELS = 6          # a sparkline piece runs from one of 6 heights at its left edge to one at its right


def _spark_y(level: int) -> float:
    return 84.0 - level * (68.0 / (SPARK_LEVELS - 1))


def _chart_canvas(style: str, piece: str, color: str) -> "draw.Canvas":
    """Mini-charts, one emoji a piece: `columns` h0..h8 (a column per emoji, eight heights), `spark` "a-b" (a line
    from height a at the left edge to b at the right, 0..5, with a light area under it: consecutive pieces meet at
    the same height), `ring` r0..r8 (eighths of a circle), `delta` up, down, flat (green, red, slate; or the text
    colour when adaptive)."""
    cv = draw.Canvas(TILE, TILE)
    adaptive = color == "adaptive"
    fill = draw.hex_color(BAR_COLORS[color])
    quiet = draw.hex_color(WHITE, ADAPTIVE_TRACK_ALPHA) if adaptive else draw.hex_color(SLATE, TRACK_ALPHA)
    if style == "columns":
        m = re.fullmatch(r"h([0-8])", piece)
        if not m:
            raise KitError(f"no columns piece {piece!r}")
        level = int(m.group(1))
        cv.paint(draw.capsule_cover(TILE, TILE, 8, 92, 90, 4, False, False), quiet)       # the baseline
        if level:
            top = 88 - level * 9.5
            cv.paint(draw.round_rect_cover(TILE, TILE, 24, top, 52, 88 - top, min(10.0, (88 - top) / 2)), fill)
        return cv
    if style == "spark":
        m = re.fullmatch(r"([0-5])-([0-5])", piece)
        if not m:
            raise KitError(f"no spark piece {piece!r}")
        a, b = _spark_y(int(m.group(1))), _spark_y(int(m.group(2)))
        area = draw.fill_cover(TILE, TILE, [[(0, a), (TILE, b), (TILE, 92), (0, 92)]])
        cv.paint(area, (fill[0], fill[1], fill[2], 0.22))
        cv.paint(draw.stroke_cover(TILE, TILE, [([(-20, a - (b - a) / 5), (TILE + 20, b + (b - a) / 5)], False)], 8),
                 fill)
        return cv
    if style == "ring":
        m = re.fullmatch(r"r([0-8])", piece)
        if not m:
            raise KitError(f"no ring piece {piece!r}")
        k = int(m.group(1))
        track = [(50 + 32 * math.cos(2 * math.pi * i / 96), 50 + 32 * math.sin(2 * math.pi * i / 96))
                 for i in range(96)]
        cv.paint(draw.stroke_cover(TILE, TILE, [(track, True)], 13), quiet)
        if k:
            steps = 12 * k
            arc = [(50 + 32 * math.cos(-math.pi / 2 + 2 * math.pi * k / 8 * i / steps),
                    50 + 32 * math.sin(-math.pi / 2 + 2 * math.pi * k / 8 * i / steps)) for i in range(steps + 1)]
            cv.paint(draw.stroke_cover(TILE, TILE, [(arc, k == 8)], 13), fill)
        return cv
    if style == "delta":
        if piece not in ("up", "down", "flat"):
            raise KitError(f"no delta piece {piece!r}")
        ink = fill if adaptive else draw.hex_color({"up": GREEN, "down": RED, "flat": SLATE}[piece])
        pts = {"up": [(28, 62), (50, 36), (72, 62)], "down": [(28, 38), (50, 64), (72, 38)],
               "flat": [(30, 50), (70, 50)]}[piece]
        tri = {"up": [(22, 68), (50, 30), (78, 68)], "down": [(22, 32), (50, 70), (78, 32)]}.get(piece)
        if tri:
            cv.paint(draw.fill_cover(TILE, TILE, [tri]), ink)
            cv.paint(draw.stroke_cover(TILE, TILE, [(tri, True)], 8), ink)
        else:
            cv.paint(draw.stroke_cover(TILE, TILE, [(pts, False)], 11), ink)
        return cv
    raise KitError(f"unknown chart style {style!r}")


# ---- two-line digits
DIGIT_SVG = {
    "0": "<rect x='1.6' y='2' width='8.8' height='20' rx='4.4'/>",
    "1": "<path d='M3 6.2l4.6-4.2v20'/>",
    "2": "<path d='M1.8 6.4a4.3 4.3 0 0 1 8.5 .3c0 3.3-2.6 5.7-8.5 15.3h8.8'/>",
    "3": "<path d='M2.2 2.5h7.6l-4.3 7.6a5.9 5.9 0 1 1-3.9 9.6'/>",
    "4": "<path d='M8.2 22V2L1.4 15.3h9.6'/>",
    "5": "<path d='M9.8 2.5H3.4l-.9 8a5.8 5.8 0 1 1-.6 9.2'/>",
    "6": "<path d='M8.7 2.4C4.4 3.8 1.8 8.6 1.8 15.6a4.2 4.2 0 0 0 8.4 0 4.2 4.2 0 0 0-8.4 0'/>",
    "7": "<path d='M1.5 2.5h9L4.4 22'/>",
    "8": "<circle cx='6' cy='7' r='4'/><circle cx='6' cy='16.6' r='4.8'/>",
    "9": "<path d='M3.3 21.6c4.3-1.4 6.9-6.2 6.9-13.2a4.2 4.2 0 0 0-8.4 0 4.2 4.2 0 0 0 8.4 0'/>",
    "+": "<path d='M6 7.5v9M1.5 12h9'/>",
    "-": "<path d='M2.2 12h7.6'/>",
    "%": "<path d='M10 3L2 21'/><circle cx='3' cy='5.4' r='2'/><circle cx='9' cy='18.6' r='2'/>",
    ".": "<circle cx='6' cy='20.4' r='1.6' fill='currentColor'/>",
    ",": "<path d='M6.6 19.2v1.7c0 1.3-.7 2.3-1.8 2.9'/>",
    ":": "<circle cx='6' cy='8.5' r='1.6' fill='currentColor'/><circle cx='6' cy='17' r='1.6' fill='currentColor'/>",
    "$": "<path d='M9.6 6.6C9 4.9 7.6 4 5.9 4 3.6 4 2 5.3 2 7.2c0 4.6 8 2.8 8 7.8 0 2-1.7 3.4-4.1 3.4-1.9 0-3.4-.9-4-2.7M6 1.5v21'/>",
    "\u20ac": "<path d='M10.3 5.3A5.6 7.7 0 1 0 10.3 18.7'/><path d='M.8 10h7M.8 14h7'/>",
    "\u20bd": "<path d='M4 22V2.5h3.8a4 4 0 0 1 0 8H1.5M1.5 15.6h7.5'/>",
}
DIGIT_NAMES = {"+": "plus", "-": "minus", "%": "percent", ".": "dot", ",": "comma", ":": "colon", "$": "dollar",
               "\u20ac": "euro", "\u20bd": "rouble"}
KEYCAPS = {str(d): f"{d}\ufe0f\u20e3" for d in range(10)}


def digit_name(ch: str) -> str:
    return ch if ch.isdigit() else DIGIT_NAMES[ch]


def render_digit(ch: str, plate: dict, *, seam: float = DEFAULT_SEAM, stroke: float = 2.0) -> list[bytes]:
    """One character two lines tall: its top and bottom tiles, cut for the rows' overlap like a 2x2 icon. On a plate
    each character stands on its own rounded card (a scoreboard); without one it is drawn white for the text-colour
    repaint."""
    view, shapes = draw.parse_svg(DIGIT_SVG[ch], stroke_width=stroke)
    lap = round(seam * TILE)
    w, h = TILE, 2 * TILE - lap
    cv = draw.Canvas(w, h)
    fill = plate.get("fill")
    ink = plate.get("glyph") or WHITE
    if fill:
        cv.paint(draw.round_rect_cover(w, h, 5, 6, w - 10, h - 12, 20), draw.hex_color(fill))
        if plate.get("ring"):
            cv.paint(draw.round_rect_cover(w, h, 5, 6, w - 10, h - 12, 20, ring=3.0), draw.hex_color(plate["ring"]))
    _paint_digit(cv, shapes, fill, ink, 0.0)
    return [t.png() for t in seam_tiles(cv, 1, lap)]


def _paint_digit(cv: draw.Canvas, shapes, fill, ink: str, shift: float) -> None:
    w, h = cv.w, cv.h
    height = h * (0.66 if fill else 0.8)
    k = height / 24.0
    x0, y0 = (w - 12 * k) / 2, (h - height) / 2 + shift
    m = (k, 0.0, 0.0, k, x0, y0)
    for shape in shapes:
        subs = [(draw._transform(pts, m), closed) for pts, closed in shape.subpaths]
        if shape.fill:
            cv.paint(draw.fill_cover(w, h, [pts for pts, _ in subs]), draw.hex_color(ink))
        if shape.stroke:
            cv.paint(draw.stroke_cover(w, h, subs, shape.width * k), draw.hex_color(ink))


def number_pieces(text: str) -> list[str | None]:
    """The characters of a number as digit part keys; a space stays a space (None), the same width on both lines."""
    out: list[str | None] = []
    for ch in str(text):
        if ch in (" ", "\u00a0", "\u202f"):
            out.append(None)
        elif ch in DIGIT_SVG:
            out.append(digit_name(ch))
        elif ch == "\u2212":
            out.append("minus")
        else:
            raise KitError(f"a big number takes digits, spaces and + - % . , : $ \u20ac \u20bd, not {ch!r}")
    return out


def _control_canvas(style: str, piece: str, color: str) -> "draw.Canvas":
    """Stars (`full`, `half`, `empty`), checkboxes (`on`, `off`, `mixed`), radio buttons (`on`, `off`) and toggles
    two emoji wide (`on.l`, `on.r`, `off.l`, `off.r`). Fixed colours fill the mark and draw the empty state in slate;
    adaptive ones are white with the mark cut out, so the text-colour repaint keeps it readable on any theme."""
    adaptive = color == "adaptive"
    fill = draw.hex_color(BAR_COLORS[color])
    quiet = draw.hex_color(WHITE, 0.5) if adaptive else draw.hex_color(SLATE)
    if style == "toggles":
        m = re.fullmatch(r"(on|off)\.(l|r)", piece)
        if not m:
            raise KitError(f"no toggles piece {piece!r}")
        wide = draw.Canvas(2 * TILE, TILE)
        on = m.group(1) == "on"
        track = draw.capsule_cover(2 * TILE, TILE, 14, 2 * TILE - 14, TILE / 2, 58, True, True)
        knob = draw.round_rect_cover(2 * TILE, TILE, 134 if on else 20, 27, 46, 46, 23)
        if adaptive:
            if on:
                wide.paint(_minus(track, knob), fill)
            else:
                wide.paint(track, draw.hex_color(WHITE, ADAPTIVE_TRACK_ALPHA))
                wide.paint(knob, fill)
        else:
            wide.paint(track, fill if on else draw.hex_color(SLATE, TRACK_ALPHA))
            wide.paint(knob, draw.hex_color(WHITE))
            if not on:
                wide.paint(draw.round_rect_cover(2 * TILE, TILE, 20, 27, 46, 46, 23, ring=3.0), draw.hex_color(SLATE))
        return wide.crop(0 if m.group(2) == "l" else TILE, 0, TILE, TILE)
    cv = draw.Canvas(TILE, TILE)
    if style == "stars":
        if piece not in ("full", "half", "empty"):
            raise KitError(f"no stars piece {piece!r}")
        star = _star(50, 53, 42)
        edge = draw.stroke_cover(TILE, TILE, [(star, True)], 7)
        if piece != "full":
            cv.paint(edge, quiet)
        if piece in ("full", "half"):
            solid = draw.fill_cover(TILE, TILE, [star])
            for i, v in enumerate(edge.buf):
                solid.buf[i] = max(solid.buf[i], v)
            solid.grow(*edge.box)
            cv.paint(_clip_left(solid, 50) if piece == "half" else solid, fill)
        return cv
    if style == "checks":
        if piece not in ("on", "off", "mixed"):
            raise KitError(f"no checks piece {piece!r}")
        box = draw.round_rect_cover(TILE, TILE, 16, 16, 68, 68, 18)
        if piece == "off":
            cv.paint(draw.round_rect_cover(TILE, TILE, 16, 16, 68, 68, 18, ring=7.0), quiet)
            return cv
        mark = ([([(31, 51), (44, 64), (70, 37)], False)] if piece == "on" else [([(32, 50), (68, 50)], False)])
        cut = draw.stroke_cover(TILE, TILE, mark, 11)
        if adaptive:
            cv.paint(_minus(box, cut), fill)
        else:
            cv.paint(box, fill)
            cv.paint(cut, draw.hex_color(WHITE))
        return cv
    if style == "radios":
        if piece not in ("on", "off"):
            raise KitError(f"no radios piece {piece!r}")
        ring = draw.round_rect_cover(TILE, TILE, 16, 16, 68, 68, 34, ring=7.0)
        cv.paint(ring, fill if piece == "on" else quiet)
        if piece == "on":
            cv.paint(draw.round_rect_cover(TILE, TILE, 33, 33, 34, 34, 17), fill)
        return cv
    raise KitError(f"unknown control style {style!r}")


def bar_piece(style: str, piece: str, color: str) -> bytes:
    """One static 100x100 bar piece as PNG (a live piece's first frame)."""
    return _bar_canvas(style, piece, color, 0.0 if style in LIVE_STYLES else None).png()


def piece_is_live(style: str, piece: str) -> bool:
    """Whether this piece moves: a progress-live piece with fill, every stripes piece, the live segment."""
    if style == "progress-live":
        return not piece.endswith(".empty")
    return style == "stripes" or (style == "segments-live" and piece == "live")


def encode_frames(frames: list["draw.Canvas"], cols: int, rows: int, fps: int) -> list[bytes]:
    """Video tiles of an animation drawn here, row by row: encoded and cut by emoji_mosaic.make, so the tiles share
    one frame rate, frame count and timestamps and meet the 64 KB and 3 s limits."""
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise KitError("animated parts need ffmpeg with ffprobe on PATH")
    with tempfile.TemporaryDirectory(prefix="kit_anim_") as tmp:
        for i, frame in enumerate(frames):
            with open(os.path.join(tmp, f"f{i:03d}.png"), "wb") as fh:
                fh.write(frame.png())
        seq = os.path.join(tmp, "seq.mkv")
        em._run_ffmpeg(["-framerate", str(fps), "-i", os.path.join(tmp, "f%03d.png"), "-c:v", "png",
                        "-pix_fmt", "rgba", seq])
        out = os.path.join(tmp, "m")
        manifest = em.make(seq, out, grid=f"{cols}x{rows}", fit="fill", duration=len(frames) / fps, fps=fps)
        problems = [p for p in em.check(em.load_mosaic(out)) if p.get("severity") != "warning"]
        if problems:
            raise KitError(f"animation tiles break a rule: {problems[:2]}")
        tiles = []
        for name in manifest["tiles"]:
            with open(os.path.join(out, *name.split("/")), "rb") as fh:
                tiles.append(fh.read())
        return tiles


LIVE_SECONDS = 1.0       # one stripe period per second: calm, and short tiles stay small


def live_piece(style: str, piece: str, color: str, *, fps: int = 30, seconds: float = LIVE_SECONDS) -> bytes:
    frames = max(2, round(seconds * fps))
    return encode_frames([_bar_canvas(style, piece, color, i / frames) for i in range(frames)], 1, 1, fps)[0]


BAR_PIECES = {
    "value": ["start", "mid", "end1", "end2", "end3", "end4", "solo1", "solo2", "solo3", "solo4"],
    "progress": [f"{p}.{s}" for p in ("start", "mid") for s in ("empty", "full", "q1", "q2", "q3", "q4")]
                + [f"end.{s}" for s in ("empty", "q1", "q2", "q3", "q4")],
    "segments": ["on", "half", "off"],
    "divider": ["rule"],
    "stripes": ["start", "mid", "end"],
    "segments-live": ["on", "half", "off", "live"],
    "stars": ["full", "half", "empty"],
    "checks": ["on", "off", "mixed"],
    "radios": ["on", "off"],
    "toggles": ["on.l", "on.r", "off.l", "off.r"],
    "columns": [f"h{i}" for i in range(9)],
    "spark": [f"{a}-{b}" for a in range(SPARK_LEVELS) for b in range(SPARK_LEVELS)],
    "ring": [f"r{i}" for i in range(9)],
    "delta": ["up", "down", "flat"],
}
BAR_PIECES["progress-live"] = list(BAR_PIECES["progress"])
LIVE_STYLES = ("progress-live", "stripes", "segments-live")


def piece_emoji(style: str, piece: str, color: str) -> str:
    """The Unicode under a piece, so a stripped or notified bar still reads as a bar: filled 🟦, empty ⬜."""
    if style == "divider":
        return "➖"
    if style in CONTROL_STYLES:
        return CONTROL_EMOJI[style][piece]
    if style == "columns":
        return SQUARES.get(color, "\u2b1b") if int(piece[1]) >= 4 else "\u25ab\ufe0f"
    if style == "spark":
        return "\u3030\ufe0f"
    if style == "ring":
        return "\u2b55"
    if style == "delta":
        return {"up": "\u2b06\ufe0f", "down": "\u2b07\ufe0f", "flat": "\u27a1\ufe0f"}[piece]
    empty = piece in ("off", "live") or piece.endswith(".empty") or piece.endswith(".q1")
    return EMPTY_SQUARE if empty else SQUARES.get(color, "⬛")


CONTROL_EMOJI = {      # what a notification or a stripped message shows instead
    "stars": {"full": "⭐", "half": "✨", "empty": "▫️"},
    "checks": {"on": "✅", "off": "⬜", "mixed": "➖"},
    "radios": {"on": "🔘", "off": "⚪"},
    "toggles": {"on.l": "✅", "on.r": "▫️", "off.l": "⬜", "off.r": "▫️"},
}


# ---------------------------------------------------------------- bars as piece lists

def value_pieces(value: float, maximum: float, width: int) -> list[str]:
    """A bar `width` emoji long at `maximum`, as long as value/maximum in quarters of an emoji."""
    if maximum <= 0 or width < 1:
        raise KitError("a value bar needs max > 0 and width >= 1")
    quarters = round(max(0.0, min(value / maximum, 1.0)) * width * 4)
    if value > 0 and quarters == 0:
        quarters = 1
    if quarters == 0:
        return []
    if quarters <= 4:
        return [f"solo{quarters}"]
    n = math.ceil(quarters / 4)
    return ["start"] + ["mid"] * (n - 2) + [f"end{quarters - 4 * (n - 1)}"]


def progress_pieces(fraction: float, width: int) -> list[str]:
    """`width` pieces (2 or more), filled to `fraction` in quarters of an emoji."""
    if width < 2:
        raise KitError("a progress bar is at least 2 emoji wide")
    quarters = round(max(0.0, min(fraction, 1.0)) * width * 4)
    out = []
    edge = (quarters - 1) // 4 if quarters else -1     # the piece that holds the fill's rounded end
    for i in range(width):
        pos = "start" if i == 0 else "end" if i == width - 1 else "mid"
        if i < edge:
            state = "full"
        elif i == edge:
            state = f"q{quarters - 4 * i}"
        else:
            state = "empty"
        if pos == "end" and state == "full":
            state = "q4"
        out.append(f"{pos}.{state}")
    return out


def _levels(values: list[float], top: int, lo: float | None = None, hi: float | None = None,
            floor_one: bool = False) -> list[int]:
    vals = [float(v) for v in values]
    if not vals:
        raise KitError("a chart needs values")
    lo = min(vals) if lo is None else float(lo)
    hi = max(vals) if hi is None else float(hi)
    if hi <= lo:
        return [top // 2 if not floor_one else top] * len(vals)
    out = []
    for v in vals:
        level = int(math.floor((min(max(v, lo), hi) - lo) / (hi - lo) * top + 0.5))   # halves round up
        out.append(max(1, level) if floor_one and v > lo else level)
    return out


def column_pieces(values: list[float], maximum: float | None = None) -> list[str]:
    """A column per value, eight heights, scaled to `maximum` (default the largest value); zero has none."""
    return [f"h{lv}" for lv in _levels(values, 8, 0.0, maximum, floor_one=True)]


def spark_pieces(values: list[float], lo: float | None = None, hi: float | None = None) -> list[str]:
    """A line through the values: one piece between each pair, so N values make N - 1 emoji."""
    if len(values) < 2:
        raise KitError("a sparkline needs two values or more")
    lv = _levels(values, SPARK_LEVELS - 1, lo, hi)
    return [f"{a}-{b}" for a, b in zip(lv, lv[1:])]


def star_pieces(value: float, maximum: int = 5) -> list[str]:
    """A rating in half stars: 4.4 of 5 is four full stars, a half and none empty."""
    if not 1 <= maximum <= 10:
        raise KitError("a rating has 1-10 stars")
    halves = round(max(0.0, min(float(value), maximum)) * 2)
    return ["full"] * (halves // 2) + (["half"] if halves % 2 else []) + ["empty"] * (maximum - halves // 2 - halves % 2)


def segment_pieces(fraction: float, width: int) -> list[str]:
    halves = round(max(0.0, min(fraction, 1.0)) * width * 2)
    return ["on"] * (halves // 2) + (["half"] if halves % 2 else []) + ["off"] * (width - halves // 2 - halves % 2)


# ---------------------------------------------------------------- kit spec and make

PRESETS = {
    "starter": {
        "glyphs": ["terminal", "code", "trend-up", "chart-bar", "globe", "link", "folder", "file", "bot", "sparkles",
                   "bolt", "rocket", "check", "x", "alert", "info", "clock", "bell", "chat", "user", "lock",
                   "settings", "cart", "gift"],
        "bars": [{"style": "value", "color": "blue"}, {"style": "progress", "color": "blue"},
                 {"style": "segments", "color": "green"}, {"style": "progress", "color": "adaptive"},
                 {"style": "value", "color": "adaptive"}, {"style": "divider", "color": "adaptive"}],
        "inline": True,
        "animated": [{"glyph": "loader", "motion": "spin"}],
    },
    "all": {"glyphs": "all", "bars": [{"style": "value", "color": "blue"}, {"style": "progress", "color": "blue"},
                                       {"style": "progress", "color": "adaptive"}],
            "inline": False, "animated": []},
    "bars": {"glyphs": [], "bars": [{"style": s, "color": c} for c in ("blue", "green", "amber", "adaptive")
                                    for s in ("value", "progress", "segments")]
             + [{"style": "divider", "color": "adaptive"}], "inline": False, "animated": []},
    "charts": {"glyphs": [], "bars": [{"style": "columns", "color": "blue"}, {"style": "columns", "color": "adaptive"},
                                      {"style": "spark", "color": "blue"}, {"style": "spark", "color": "green"},
                                      {"style": "spark", "color": "adaptive"}, {"style": "ring", "color": "blue"},
                                      {"style": "ring", "color": "green"}, {"style": "ring", "color": "amber"},
                                      {"style": "ring", "color": "adaptive"}, {"style": "delta", "color": "blue"},
                                      {"style": "delta", "color": "adaptive"}],
               "inline": False, "animated": []},
    "digits": {"glyphs": [], "bars": [], "digits": ["black", "white", "blue", "none"], "inline": False, "animated": []},
    "controls": {"glyphs": [], "bars": [{"style": "stars", "color": "amber"}, {"style": "stars", "color": "adaptive"},
                                        {"style": "checks", "color": "blue"}, {"style": "checks", "color": "green"},
                                        {"style": "checks", "color": "adaptive"}, {"style": "radios", "color": "blue"},
                                        {"style": "radios", "color": "adaptive"}, {"style": "toggles", "color": "blue"},
                                        {"style": "toggles", "color": "green"}, {"style": "toggles", "color": "adaptive"}],
                 "inline": False, "animated": []},
    "live": {"glyphs": [], "bars": [{"style": "progress-live", "color": "blue"}, {"style": "stripes", "color": "blue"},
                                    {"style": "segments-live", "color": "green"},
                                    {"style": "progress-live", "color": "adaptive"}],
             "inline": False,
             "animated": [{"glyph": g, "motion": m} for g, m in (
                 ("loader", "spin"), ("refresh", "spin"), ("settings", "spin"), ("bell", "wiggle"),
                 ("heart", "beat"), ("check", "draw"), ("trend-up", "draw"), ("sparkles", "pulse"),
                 ("bolt", "blink"), ("rocket", "wiggle"), ("gift", "pop"), ("send", "draw"))]},
}
MOTIONS = ("spin", "pulse", "draw", "blink", "wiggle", "beat", "pop")


def _motion(motion: str, t: float) -> dict:
    if motion == "spin":
        return {"angle": 360.0 * t}
    if motion == "pulse":
        return {"scale": 1.0 + 0.12 * math.sin(2 * math.pi * t)}
    if motion == "draw":
        if t < 0.55:
            return {"reveal": t / 0.55}
        return {"reveal": 1.0, "opacity": 1.0 if t < 0.85 else max(0.0, (1.0 - t) / 0.15)}
    if motion == "blink":
        return {"opacity": 0.35 + 0.65 * (0.5 + 0.5 * math.cos(2 * math.pi * t))}
    if motion == "wiggle":          # a bell's ring: a few swings that die out, then rest
        return {"angle": 16.0 * math.sin(2 * math.pi * t / 0.45 * 2) * (1 - t / 0.45) if t < 0.45 else 0.0}
    if motion == "beat":            # a heartbeat: two bumps, then rest
        bump = math.exp(-((t - 0.12) / 0.05) ** 2) + 0.7 * math.exp(-((t - 0.32) / 0.05) ** 2)
        return {"scale": 1.0 + 0.14 * bump}
    if motion == "pop":             # appears with a small overshoot, then holds
        if t < 0.2:
            return {"scale": 0.6 + 0.48 * t / 0.2, "opacity": min(1.0, t / 0.1)}
        return {"scale": 1.08 - 0.08 * min(1.0, (t - 0.2) / 0.15)}
    raise KitError(f"motion is one of {', '.join(MOTIONS)}")


def animated_icon(glyph: Glyph, plate: dict, motion: str, *, seconds: float = 2.0, fps: int = 30,
                  seam: float = DEFAULT_SEAM, glyph_size: float = 0.54) -> list[bytes]:
    """Four video tiles of a moving 2x2 icon, cut for the seam like a still one (encode_frames keeps them in step)."""
    seconds = min(max(seconds, 0.5), em.MAX_SECONDS - 0.1)
    frames = max(2, round(seconds * fps))
    lap = round(seam * TILE)
    canvases = []
    for i in range(frames):
        art = render_icon(glyph, plate, 2, seam=seam, glyph_size=glyph_size, **_motion(motion, i / frames))
        full = draw.Canvas(2 * TILE, 2 * TILE)   # the four tiles laid out again (seam_tiles, as a still icon)
        for n, tile in enumerate(seam_tiles(art, 2, lap)):
            r, c = divmod(n, 2)
            for k in range(TILE):
                dst = ((r * TILE + k) * 2 * TILE + c * TILE) * 4
                full.px[dst:dst + TILE * 4] = tile.px[k * TILE * 4:(k + 1) * TILE * 4]
        canvases.append(full)
    return encode_frames(canvases, 2, 2, fps)


def make_kit(out: str, *, preset: str = "starter", library: str = "builtin", icons_dir: str | None = None,
             svg: list[str] | None = None, glyphs: list[str] | None = None, plates: list[str] | None = None,
             title: str = DEFAULT_TITLE, seam: float = DEFAULT_SEAM, glyph_size: float = 0.54,
             stroke_scale: float = 1.0, inline: bool | None = None, animated: bool = True,
             bars: list[dict] | None = None, collections: list[str] | None = None,
             picker_columns: int = PICKER_COLUMNS, digits: list[str] | None = None,
             log=lambda line: print(line, file=sys.stderr, flush=True)) -> dict:
    """Draw every part, split the tiles into sets of at most 200 (an icon never straddles two sets), write the
    tiles, kit.json and sheet.html. `collections` makes a brand kit: those logos from Simple Icons, on brand plates
    by default, with text-coloured inline logos and no bars."""
    if preset not in PRESETS:
        raise KitError(f"preset is one of {', '.join(PRESETS)}")
    p = PRESETS[preset]
    if collections:
        library = "simple-icons" if library == "builtin" else library
        if not libraries().get(library, {}).get("brands"):
            raise KitError("--collection draws brand logos: use --library simple-icons")
        glyphs = (glyphs or []) + [g for g in collection_glyphs(collections) if g not in (glyphs or [])]
        plates = plates or ["brand"]
        bars = [] if bars is None else bars
        animated = False
        glyph_size = 0.60 if glyph_size == 0.54 else glyph_size     # a logo fills its box edge to edge, so 0.60 reads
        # as large as a 0.54 line icon; 0.46 (until Nov 2026) left logos small on their plates
        if title == DEFAULT_TITLE:
            names = [brands()["collections"][c]["title"] for c in collections if c != "all"]
            title = (f"{', '.join(names)} logos via @hlixli" if names and len(names) <= 2 else "Brand logos via @hlixli")
    seam = parse_seam(seam)
    plates = plates or ["black"]
    for name in plates:
        plate_of(name)
    want = glyphs if glyphs is not None else (None if p["glyphs"] == "all" else list(p["glyphs"]))
    found, missing = load_glyphs(library, icons_dir, svg, only=want if want else None)
    if want == []:
        found = {k: v for k, v in found.items() if v.source == "svg"}
    if missing:
        log(f"{library} has no {', '.join(missing)}: left out (never a look-alike from another library)")
    bars = p["bars"] if bars is None else bars
    use_inline = p["inline"] if inline is None else inline
    digits = p.get("digits", []) if digits is None else digits

    # (part, tile list) in set order: cover, bars, icons, inline glyphs, animated icons
    colour: list[tuple[dict, list[tuple[bytes, str, str]]]] = []
    adaptive: list[tuple[dict, list[tuple[bytes, str, str]]]] = []
    names = list(found)
    if names:
        first = found[names[0]]
        cover_plate = plate_of(plates[0])
        target = adaptive if plates[0] == "none" else colour
        target.append(({"name": "cover", "kind": "cover", "glyph": first.name, "plate": plates[0]},
                       [(cut_icon(render_icon(first, cover_plate, 1, glyph_size=0.62, stroke_scale=stroke_scale),
                                  1)[0], first.emoji, "static")]))
    for spec in bars:
        style, color = spec.get("style", "progress"), spec.get("color", "blue")
        if style not in BAR_PIECES or color not in BAR_COLORS:
            raise KitError(f"bar style is one of {', '.join(BAR_PIECES)}, colour one of {', '.join(BAR_COLORS)}")
        tiles = []
        for piece in BAR_PIECES[style]:
            if piece_is_live(style, piece):
                if not animated:
                    continue
                tiles.append((live_piece(style, piece, color), piece_emoji(style, piece, color), "video"))
            else:
                tiles.append((bar_piece(style, piece, color), piece_emoji(style, piece, color), "static"))
        if style in LIVE_STYLES and not animated:
            log(f"{style}/{color} left out: live bars need animation (drop --no-animated)")
            continue
        kind = ("divider" if style == "divider" else "control" if style in CONTROL_STYLES
                else "chart" if style in CHART_STYLES else "bar")
        part = {"name": f"{style}/{color}", "kind": kind, "style": style,
                "color": color, "pieces": BAR_PIECES[style]}
        (adaptive if color == "adaptive" else colour).append((part, tiles))
    for plate_name in digits or []:
        plate = plate_of(plate_name)
        tiles, pieces = [], []
        for ch in DIGIT_SVG:
            top, bottom = render_digit(ch, plate, seam=seam)
            key = digit_name(ch)
            first = KEYCAPS.get(ch) or {"+": "\u2795", "-": "\u2796"}.get(ch, "\u25ab\ufe0f")
            tiles += [(top, first, "static"), (bottom, SPACER, "static")]
            pieces += [f"{key}.t", f"{key}.b"]
        part = {"name": f"digits/{plate_name}", "kind": "digits", "style": "digits", "color": plate_name,
                "pieces": pieces}
        (adaptive if plate_name == "none" else colour).append((part, tiles))
    for plate_name in plates:
        plate = plate_of(plate_name)
        for name in names:
            g = found[name]
            art = render_icon(g, plate, 2, seam=seam, glyph_size=glyph_size, stroke_scale=stroke_scale)
            tiles = cut_icon(art, 2, seam)
            emoji = [g.emoji, SPACER, SPACER, SPACER]
            part = {"name": name, "kind": "icon", "plate": plate_name, "cells": 2, "source": g.source}
            (adaptive if plate_name == "none" else colour).append(
                (part, [(t, e, "static") for t, e in zip(tiles, emoji)]))
    if use_inline:
        bare = plate_of("none")
        for name in names:
            g = found[name]
            tile = cut_icon(render_icon(g, bare, 1, stroke_scale=stroke_scale * 1.1), 1)[0]
            adaptive.append(({"name": name, "kind": "inline", "cells": 1, "source": g.source},
                             [(tile, g.emoji, "static")]))
    if animated:
        for spec in p["animated"]:
            same, _ = load_glyphs(library, icons_dir, only=[spec["glyph"]])   # the kit's own library, never another
            g = found.get(spec["glyph"]) or same.get(spec["glyph"])
            if not g:
                log(f"{library} has no {spec['glyph']}: no animated {spec['motion']} icon")
                continue
            plate_name = spec.get("plate", plates[0])
            log(f"animating {g.name} ({spec['motion']}) through emoji_mosaic")
            tiles = animated_icon(g, plate_of(plate_name), spec["motion"], seam=seam, glyph_size=glyph_size)
            part = {"name": f"{g.name}-{spec['motion']}", "kind": "icon", "plate": plate_name, "cells": 2,
                    "motion": spec["motion"], "source": g.source}
            (adaptive if plate_name == "none" else colour).append(
                (part, [(t, e, "video") for t, e in zip(tiles, [g.emoji, SPACER, SPACER, SPACER])]))

    sets = []
    for group, is_adaptive in ((colour, False), (adaptive, True)):
        current = None
        for part, tiles in group:
            if len(tiles) > MAX_SET:
                raise KitError(f"{part['name']} alone has more than {MAX_SET} tiles")
            if current is None or len(current["tiles"]) + len(tiles) > MAX_SET:
                current = {"key": f"s{len(sets) + 1}", "adaptive": is_adaptive, "tiles": [], "parts": []}
                sets.append(current)
            start = len(current["tiles"])
            for i, (data, emoji, fmt) in enumerate(tiles):
                current["tiles"].append({"data": data, "emoji": emoji, "format": fmt})
            part = {**part, "set": current["key"], "tiles": list(range(start, start + len(tiles)))}
            if "pieces" in part:
                part["pieces"] = {name: start + i for i, name in enumerate(part["pieces"])}
                part.pop("tiles")
            current["parts"].append(part)
    if not sets:
        raise KitError("nothing to draw: no glyphs found and no bars asked for")
    for s_ in sets:
        apply_order(s_, picker_order(s_["parts"], len(s_["tiles"]), picker_columns))

    os.makedirs(out, exist_ok=True)
    tiles_root = os.path.join(out, "tiles")
    if os.path.isdir(tiles_root):
        for key in os.listdir(tiles_root):     # only this tool's own tile folders from an earlier run
            if re.fullmatch(r"s\d+", key):
                shutil.rmtree(os.path.join(tiles_root, key))
    lib_meta = libraries().get(library, {})
    manifest = {"schema": SCHEMA, "title": title[:64], "seam": seam, "preset": preset, "picker_columns": picker_columns,
                "library": {"name": library, "title": lib_meta.get("title", library),
                            "license": lib_meta.get("license", "")},
                "plates": {n: {k: v for k, v in plate_of(n).items() if k != "about"} for n in plates},
                "made": dt.date.today().isoformat(), "made_by": "telegram-bot-ui emoji_kit.py", "sets": []}
    if collections:                         # brand kits name their industries (data/emoji/kit-brands.json keys)
        manifest["collections"] = list(brands()["collections"]) if collections == ["all"] else list(collections)
    for s in sets:
        os.makedirs(os.path.join(tiles_root, s["key"]), exist_ok=True)
        files = []
        for i, t in enumerate(s["tiles"]):
            rel = f"tiles/{s['key']}/{i:03d}.{'webm' if t['format'] == 'video' else 'png'}"
            with open(os.path.join(out, *rel.split("/")), "wb") as fh:
                fh.write(t["data"])
            files.append({"file": rel, "emoji": t["emoji"], "format": t["format"]})
        kin = [x for x in sets if x["adaptive"] == s["adaptive"]]
        part_no = f" {kin.index(s) + 1}" if len(kin) > 1 else ""
        set_title = (title[:50] + part_no + (" · text colour" if s["adaptive"] else ""))[:64]
        manifest["sets"].append({"key": s["key"], "adaptive": s["adaptive"], "title": set_title, "tiles": files,
                                 "parts": s["parts"]})
    licence = os.path.join(library_dir(library, icons_dir), "LICENSE")
    if library != "builtin" and os.path.isfile(licence):
        os.makedirs(os.path.join(out, "LICENSES"), exist_ok=True)
        shutil.copyfile(licence, os.path.join(out, "LICENSES", f"{library}.txt"))
    _write_json(os.path.join(out, "kit.json"), manifest)
    write_sheet(out, manifest)
    return manifest


def picker_order(parts: list[dict], count: int, columns: int = PICKER_COLUMNS) -> list[int]:
    """A set's tile order for a picker `columns` wide: 2x2 icons in bands of two rows (the top halves of
    columns/2 icons, then their bottom halves), so each shows whole; single pieces after them in their own order,
    some filling the last band's gaps so its bottom row still starts under its top row. With too few single pieces
    for that, the last band's icons sit side by side instead of stacked."""
    icons = [p for p in parts if p.get("cells") == 2 and len(p.get("tiles") or []) == 4]
    for d in [p for p in parts if p.get("kind") == "digits"]:     # pairs of characters stand like 2x2 icons
        keys = list(d["pieces"])
        for i in range(0, len(keys) - 3, 4):
            icons.append({"cells": 2, "tiles": [d["pieces"][keys[i]], d["pieces"][keys[i + 2]],
                                                d["pieces"][keys[i + 1]], d["pieces"][keys[i + 3]]]})
    if columns < 2 or columns % 2 or not icons:
        return list(range(count))
    taken = {i for p in icons for i in p["tiles"]}
    pairs = [i for p in parts if p.get("style") == "toggles" for i in p.get("pieces", {}).values()]
    singles = pairs + [i for i in range(count) if i not in taken and i not in pairs]
    per = columns // 2
    order: list[int] = []
    for b in range(0, len(icons), per):
        band = icons[b:b + per]
        top = [t for p in band for t in p["tiles"][:2]]
        bottom = [t for p in band for t in p["tiles"][2:]]
        gap = columns - len(top)
        if gap and len(singles) >= 2 * gap:
            top += singles[:gap]
            bottom += singles[gap:2 * gap]
            singles = singles[2 * gap:]
        elif gap and len(singles) >= gap:      # the set ends with this band: its bottom row needs no filling
            top += singles[:gap]
            bottom += singles[gap:]
            singles = []
        order += top + bottom
    return order + singles


def apply_order(s: dict, order: list[int]) -> None:
    """Reorder a set's tiles and point its parts at the new places."""
    where = {old: new for new, old in enumerate(order)}
    s["tiles"] = [s["tiles"][old] for old in order]
    for part in s["parts"]:
        if "tiles" in part:
            part["tiles"] = [where[i] for i in part["tiles"]]
        if "pieces" in part:
            part["pieces"] = {k: where[i] for k, i in part["pieces"].items()}


def _write_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


# ---------------------------------------------------------------- reading a kit

class Kit:
    def __init__(self, root: str, manifest: dict, ids: dict | None = None):
        self.root, self.manifest, self.ids = root, manifest, ids or {}
        self.sets = {s["key"]: s for s in manifest["sets"]}

    def parts(self, kind: str | None = None) -> list[dict]:
        return [p for s in self.manifest["sets"] for p in s["parts"] if kind is None or p["kind"] == kind]

    def find_icon(self, name: str, plate: str | None = None, kind: str = "icon") -> dict:
        hits = [p for p in self.parts(kind) if p["name"] == name and (plate is None or p.get("plate") == plate)]
        if not hits:
            have = sorted({p["name"] for p in self.parts(kind)})
            raise KitError(f"the kit has no {kind} {name!r}{' on ' + plate if plate else ''}; it has: "
                           f"{', '.join(have[:40])}")
        if len(hits) > 1 and plate is None:
            raise KitError(f"{name!r} exists on several plates ({', '.join(p['plate'] for p in hits)}): name one")
        return hits[0]

    def find_bar(self, style: str, color: str | None) -> dict:
        hits = [p for p in self.parts() if p.get("style") == style and (color is None or p.get("color") == color)]
        if not hits:
            raise KitError(f"the kit has no {style} bar{' in ' + color if color else ''}")
        return hits[0]

    def tile_path(self, set_key: str, index: int) -> str | None:
        """The tile's picture, or None for an adopted set (its art stays on Telegram's servers)."""
        file = self.sets[set_key]["tiles"][index].get("file")
        return os.path.join(self.root, *file.split("/")) if file else None

    def tile_id(self, set_key: str, index: int) -> str | None:
        entry = (self.ids.get("sets") or {}).get(set_key) or {}
        ids = entry.get("ids") or []
        return str(ids[index]) if index < len(ids) and ids[index] else None


def load_kit(path: str, ids_path: str | None = None) -> Kit:
    with open(os.path.join(path, "kit.json"), encoding="utf-8-sig") as fh:
        manifest = json.load(fh)
    if manifest.get("schema") != SCHEMA or not isinstance(manifest.get("sets"), list):
        raise KitError(f"{path}/kit.json is not a {SCHEMA} manifest")
    ids_file = ids_path or os.path.join(path, "ids.json")
    ids = None
    if os.path.isfile(ids_file):
        with open(ids_file, encoding="utf-8-sig") as fh:
            ids = json.load(fh)
        if ids.get("schema") != IDS_SCHEMA:
            raise KitError(f"{ids_file} is not a {IDS_SCHEMA} file")
    return Kit(path, manifest, ids)


# ---------------------------------------------------------------- layouts: blocks -> lines of runs

class Tile:
    """One custom emoji in a line: where its picture is, its fallback, its id once published."""

    def __init__(self, path: str, emoji: str, cid: str | None, adaptive: bool, video: bool):
        self.path, self.emoji, self.id, self.adaptive, self.video = path, emoji, cid, adaptive, video


def _kit_tiles(kit: Kit, set_key: str, indexes: list[int]) -> list[Tile]:
    s = kit.sets[set_key]
    return [Tile(kit.tile_path(set_key, i), s["tiles"][i]["emoji"], kit.tile_id(set_key, i), s["adaptive"],
                 s["tiles"][i]["format"] == "video") for i in indexes]


def _text_runs(value, **style) -> list[dict]:
    if value is None or value == "":
        return []
    if not isinstance(value, str):
        raise KitError("text in a layout is a string")
    return [{"t": value, **{k: v for k, v in style.items() if v}}]


def _bar_tiles(kit: Kit, bar: dict) -> list[Tile]:
    style = bar.get("style", "progress")
    part = kit.find_bar(style, bar.get("color"))
    if style == "value":
        names = value_pieces(float(bar.get("value", 0)), float(bar.get("max", 1)), int(bar.get("width", 6)))
    elif style in ("progress", "progress-live"):
        names = progress_pieces(float(bar.get("value", 0)), int(bar.get("width", 8)))
    elif style == "segments":
        names = segment_pieces(float(bar.get("value", 0)), int(bar.get("width", 8)))
    elif style == "segments-live":       # the next segment to fill pulses
        names = segment_pieces(float(bar.get("value", 0)), int(bar.get("width", 8)))
        if "off" in names:
            names[names.index("off")] = "live"
    elif style == "stripes":             # busy, no known share: the whole track moves
        width = max(2, int(bar.get("width", 8)))
        names = ["start"] + ["mid"] * (width - 2) + ["end"]
    elif style == "stars":
        names = star_pieces(float(bar.get("value", 0)), int(bar.get("max", 5)))
    elif style == "columns":
        names = column_pieces(bar.get("values") or [], bar.get("max"))
    elif style == "spark":
        names = spark_pieces(bar.get("values") or [], bar.get("min"), bar.get("max"))
    elif style == "ring":
        names = [f"r{round(max(0.0, min(float(bar.get('value', 0)), 1.0)) * 8)}"]
    elif style == "delta":
        v = float(bar.get("value", 0))
        names = ["up" if v > 0 else "down" if v < 0 else "flat"]
    elif style in ("checks", "radios", "toggles"):
        raise KitError(f"{style} go in a checklist or toggles block, not in a bar")
    else:
        names = ["rule"] * int(bar.get("width", 8))
    return _kit_tiles(kit, part["set"], [part["pieces"][n] for n in names])


def layout_lines(layout: dict, kit: Kit | None, base: str = ".", kits: dict[str, Kit] | None = None,
                 mosaic_ids: dict[str, list[str]] | None = None) -> list[list]:
    """Blocks -> lines; a line is a list of runs: Tile, or {"t": text, "b", "i", "u": url, "code"} ({"raw": html}
    for an html block).

    Blocks: item (2x2 icon beside a title line and a second line: subtitle, bar, note), text, bar, divider,
    inline (one text-coloured glyph before a line of text), mosaic (a made emoji_mosaic, row by row), line (raw runs:
    {"tile": "<set>:<index>"} or {"part": "<name>", "piece": "<piece>"} and text), html (markup kept as written,
    for HTML and Rich HTML only), checklist (checkboxes or radio buttons, one item a line) and toggles (a switch
    two emoji wide before each item). A block's "kit" (or the layout's) names one of `kits`."""
    if not isinstance(layout, dict) or layout.get("schema", LAYOUT_SCHEMA) != LAYOUT_SCHEMA:
        raise KitError(f"a layout is a {LAYOUT_SCHEMA} object with blocks")
    default_kit = kit
    lines: list[list] = []
    for n, block in enumerate(layout.get("blocks") or []):
        kind = block.get("type", "item")
        name = block.get("kit") or layout.get("kit")
        if name and kits is not None:
            if name not in kits:
                raise KitError(f"the layout names kit {name!r}; given: {', '.join(kits)}")
            kit = kits[name]
        else:
            kit = default_kit
        if kit is None and kind not in ("text", "html", "mosaic"):
            raise KitError(f"block {n + 1} ({kind}) needs a kit")
        if n and block.get("gap", True):
            lines.append([])
        if kind == "item":
            part = kit.find_icon(block["icon"], block.get("plate"))
            tiles = _kit_tiles(kit, part["set"], part["tiles"])
            title = _text_runs(block.get("title"), b=block.get("bold"), u=block.get("url"))
            bar_kit = kit
            if block.get("bar") and block["bar"].get("kit"):
                if not kits or block["bar"]["kit"] not in kits:
                    raise KitError(f"the bar names kit {block['bar']['kit']!r}, which is not given")
                bar_kit = kits[block["bar"]["kit"]]
            rest = _bar_tiles(bar_kit, block["bar"]) if block.get("bar") else []
            sub = _text_runs(block.get("subtitle"), i=block.get("italic"))
            rest += ([{"t": " "}] if rest and sub else []) + sub
            lines += [tiles[:2] + ([{"t": " "}] + title if title else []),
                      tiles[2:] + ([{"t": " "}] + rest if rest else [])]
        elif kind == "text":
            for i, chunk in enumerate(str(block.get("text", "")).split("\n")):
                lines.append(_text_runs(chunk, b=block.get("bold"), i=block.get("italic")))
        elif kind in ("bar", "chart"):
            lines.append(_bar_tiles(kit, block) + ([{"t": " "}] if block.get("label") else [])
                         + _text_runs(block.get("label")))
        elif kind == "divider":
            lines.append(_bar_tiles(kit, {"style": "divider", "width": block.get("width", 8)}))
        elif kind == "inline":
            part = kit.find_icon(block["icon"], kind="inline")
            lines.append(_kit_tiles(kit, part["set"], part["tiles"]) + [{"t": " "}]
                         + _text_runs(block.get("text"), b=block.get("bold")))
        elif kind == "mosaic":
            mosaic_dir = os.path.join(base, block["path"])
            mosaic = em.load_mosaic(mosaic_dir)
            ids = (mosaic_ids or {}).get(os.path.abspath(mosaic_dir), [])
            if block.get("ids") and not ids:
                with open(os.path.join(base, block["ids"]), encoding="utf-8") as fh:
                    data = json.load(fh)
                ids = data.get("ids") if isinstance(data, dict) else data
            alts = em.tile_emoji(mosaic.manifest)
            for r in range(mosaic.rows):
                row = []
                for c in range(mosaic.cols):
                    i = r * mosaic.cols + c
                    row.append(Tile(os.path.join(mosaic_dir, *mosaic.tiles[i].split("/")), alts[i],
                                    str(ids[i]) if i < len(ids) else None, False,
                                    mosaic.manifest["format"] == "video"))
                lines.append(row)
        elif kind == "line":
            row = []
            for run in block.get("runs") or []:
                if "tile" in run:
                    key, index = str(run["tile"]).split(":")
                    row += _kit_tiles(kit, key, [int(index)])
                elif "part" in run:
                    part = next((p for p in kit.parts() if p["name"] == run["part"]), None)
                    if not part:
                        raise KitError(f"no part {run['part']!r}")
                    idx = [part["pieces"][run["piece"]]] if "piece" in run else part["tiles"]
                    row += _kit_tiles(kit, part["set"], idx)
                else:
                    row += _text_runs(run.get("text"), b=run.get("bold"), i=run.get("italic"), u=run.get("url"))
            lines.append(row)
        elif kind == "html":
            lines.append([{"t": "", "raw": str(block.get("html", ""))}])
        elif kind == "number":
            part = kit.find_bar("digits", block.get("plate"))
            chars = number_pieces(block.get("value", ""))
            rows = [[], []]
            for key in chars:
                if key is None:
                    rows[0].append({"t": " "})
                    rows[1].append({"t": " "})
                    continue
                for r, half in enumerate(("t", "b")):
                    rows[r] += _kit_tiles(kit, part["set"], [part["pieces"][f"{key}.{half}"]])
            if block.get("icon"):
                icon_kit = kits[block["icon_kit"]] if block.get("icon_kit") and kits else kit
                ip = icon_kit.find_icon(block["icon"], block.get("icon_plate"))
                it = _kit_tiles(icon_kit, ip["set"], ip["tiles"])
                rows = [it[:2] + [{"t": " "}] + rows[0], it[2:] + [{"t": " "}] + rows[1]]
            title = _text_runs(block.get("title"), b=block.get("bold", True))
            sub = _text_runs(block.get("subtitle"), i=block.get("italic"))
            lines += [rows[0] + ([{"t": " "}] + title if title else []),
                      rows[1] + ([{"t": " "}] + sub if sub else [])]
        elif kind in ("checklist", "toggles"):
            style = "toggles" if kind == "toggles" else block.get("style", "checks")
            if style not in ("checks", "radios", "toggles"):
                raise KitError("a checklist's style is checks or radios")
            part = kit.find_bar(style, block.get("color"))
            for item in block.get("items") or []:
                state = item.get("state") or ("on" if item.get("on", item.get("done")) else "off")
                names = [f"{state}.l", f"{state}.r"] if style == "toggles" else [state]
                if any(n not in part["pieces"] for n in names):
                    raise KitError(f"{style} has no state {state!r}")
                strike = bool(block.get("strike_done")) and state == "on" and style == "checks"
                lines.append(_kit_tiles(kit, part["set"], [part["pieces"][n] for n in names]) + [{"t": " "}]
                             + _text_runs(item.get("text"), b=item.get("bold"), s=strike)
                             + ([{"t": " "}] + _text_runs(item.get("note"), i=True) if item.get("note") else []))
        else:
            raise KitError(f"unknown block type {kind!r}")
    return lines


def _utf16(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def compose(lines: list[list], *, max_emoji: int = DEFAULT_MAX_EMOJI) -> dict:
    """sendMessage text and entities (UTF-16 offsets): one custom_emoji entity per tile over its fallback emoji,
    bold, italic, text_link and code for the text runs. Every tile needs an id: publish the kit first."""
    text, entities, count = "", [], 0
    for n, line in enumerate(lines):
        if n:
            text += "\n"
        for run in line:
            if isinstance(run, Tile):
                if not run.id:
                    raise KitError("a tile has no custom_emoji_id yet: publish the kit (and the mosaic) first; "
                                   "`preview` works without ids")
                entities.append({"type": "custom_emoji", "offset": _utf16(text), "length": _utf16(run.emoji),
                                 "custom_emoji_id": run.id})
                text += run.emoji
                count += 1
                continue
            if "raw" in run:
                raise KitError("an html block goes only into HTML or Rich HTML (compose --html or --rich)")
            start, chunk = _utf16(text), run["t"]
            text += chunk
            length = _utf16(chunk)
            if not chunk.strip():
                continue
            if run.get("b"):
                entities.append({"type": "bold", "offset": start, "length": length})
            if run.get("i"):
                entities.append({"type": "italic", "offset": start, "length": length})
            if run.get("code"):
                entities.append({"type": "code", "offset": start, "length": length})
            if run.get("s"):
                entities.append({"type": "strikethrough", "offset": start, "length": length})
            if run.get("u"):
                if not re.match(r"https?://|tg://", run["u"]):
                    raise KitError(f"a link is http(s):// or tg://, got {run['u']!r}")
                entities.append({"type": "text_link", "offset": start, "length": length, "url": run["u"]})
    problems = message_problems(text, count, max_emoji)
    if any(p["severity"] == "error" for p in problems):
        raise KitError("; ".join(p["detail"] for p in problems if p["severity"] == "error"))
    entities.sort(key=lambda e: (e["offset"], -e["length"]))
    return {"text": text, "entities": entities}


def _line_html(line: list) -> tuple[str, int, str]:
    """One line as HTML: (markup, custom emoji in it, its plain text)."""
    row, count, plain = "", 0, ""
    for run in line:
        if isinstance(run, Tile):
            if not run.id:
                raise KitError("a tile has no custom_emoji_id yet: publish the kit first")
            row += f'<tg-emoji emoji-id="{run.id}">{run.emoji}</tg-emoji>'
            plain += run.emoji
            count += 1
            continue
        if "raw" in run:
            row += run["raw"]
            plain += re.sub(r"<[^>]+>", "", run["raw"])
            continue
        piece = html.escape(run["t"], quote=False)
        plain += run["t"]
        if run.get("code"):
            piece = f"<code>{piece}</code>"
        if run.get("s"):
            piece = f"<s>{piece}</s>"
        if run.get("i"):
            piece = f"<i>{piece}</i>"
        if run.get("b"):
            piece = f"<b>{piece}</b>"
        if run.get("u"):
            if not re.match(r"https?://|tg://", run["u"]):
                raise KitError(f"a link is http(s):// or tg://, got {run['u']!r}")
            piece = f'<a href="{html.escape(run["u"])}">{piece}</a>'
        row += piece
    return row, count, plain


def compose_html(lines: list[list], *, max_emoji: int = DEFAULT_MAX_EMOJI) -> str:
    """The message for parse_mode HTML: <tg-emoji emoji-id> over each fallback."""
    rows = [_line_html(line) for line in lines]
    problems = message_problems("\n".join(r[2] for r in rows), sum(r[1] for r in rows), max_emoji)
    if any(p["severity"] == "error" for p in problems):
        raise KitError("; ".join(p["detail"] for p in problems if p["severity"] == "error"))
    return "\n".join(r[0] for r in rows)


BLOCK_TAG = re.compile(r"\s*<(h[1-6]|table|ul|ol|blockquote|details|hr|footer|figure|tg-button-row|p|aside)\b", re.I)


def compose_rich(lines: list[list], *, max_emoji: int = DEFAULT_MAX_EMOJI) -> str:
    """The message as Rich HTML (sendRichMessage): lines between blank lines become one paragraph joined by <br>;
    an html block that starts with a block tag (a heading, table, list, quote, button row) stands on its own."""
    out, para, count, plain = [], [], 0, ""

    def flush():
        if para:
            out.append("<p>" + "<br>".join(para) + "</p>")
            para.clear()
    for line in lines:
        markup, n, text = _line_html(line)
        count += n
        plain += text + "\n"
        if not line:
            flush()
        elif len(line) == 1 and isinstance(line[0], dict) and "raw" in line[0] and BLOCK_TAG.match(line[0]["raw"]):
            flush()
            out.append(markup)
        else:
            para.append(markup)
    flush()
    problems = message_problems(plain, count, max_emoji)
    if len(plain) > 32768:
        problems.append({"severity": "error", "detail": "a Rich Message holds at most 32768 characters"})
    if any(p["severity"] == "error" for p in problems):
        raise KitError("; ".join(p["detail"] for p in problems if p["severity"] == "error"))
    return "".join(out)


RICH_BUTTON = re.compile(r'<tg-button action="([^"]+)"\s*>(.*?)</tg-button>', re.S)


def _label(value) -> str:
    if isinstance(value, dict):
        return str(value.get("ru") or value.get("en") or next(iter(value.values()), ""))
    return "" if value is None else str(value)


def button_icon_id(a: dict, layout: dict, kits: dict) -> str | None:
    """A layout button's icon as a custom emoji id: an inline glyph ("check") or a piece ("stars/amber:full")
    from the kit the button (or the layout) names."""
    name = a.get("kit") or layout.get("kit")
    if name not in kits:
        raise KitError(f"the button {a.get('id')!r} takes its icon from kit {name!r}, which is not given")
    k = kits[name]
    if ":" in a["icon"]:
        part_name, _, piece = a["icon"].partition(":")
        part = next((x for x in k.parts() if x["name"] == part_name), None)
        if not part or piece not in part.get("pieces", {}):
            raise KitError(f"no piece {a['icon']!r} in kit {name!r}")
        return k.tile_id(part["set"], part["pieces"][piece])
    part = k.find_icon(a["icon"], kind="inline")
    return k.tile_id(part["set"], part["tiles"][0])


def inline_keyboard(layout: dict, kits: dict, prefix: str = "") -> dict | None:
    """The layout's buttons (all but those placed inside a Rich document) as an InlineKeyboardMarkup: label, style,
    icon_custom_emoji_id, a url or callback_data "<prefix><id>"."""
    rows = []
    for row in layout.get("buttons") or []:
        out = []
        for a in row:
            if a.get("inline"):
                continue
            b = {"text": _label(a.get("label")) or str(a.get("id", ""))}
            if a.get("style") in ("primary", "success", "danger"):
                b["style"] = a["style"]
            if a.get("url"):
                b["url"] = a["url"]
            else:
                b["callback_data"] = (prefix + str(a.get("id", "x")))[:64]
            if a.get("icon"):
                b["icon_custom_emoji_id"] = button_icon_id(a, layout, kits)
            out.append(b)
        if out:
            rows.append(out)
    return {"inline_keyboard": rows} if rows else None


def bind_rich_buttons(markup: str, buttons, prefix: str = "") -> str:
    """The Studio's <tg-button action="id"> (bound to a screen's actions) as Rich HTML Telegram takes: a callback
    button labelled from the layout's button with that id, data "<prefix><id>". Telegram refuses a button without
    text (400 RICH_MESSAGE_BUTTON_TEXT_EMPTY), which is what the bare Studio tag sends."""
    by_id = {b.get("id"): b for row in (buttons or []) for b in row}

    def one(m):
        b = by_id.get(m.group(1)) or {}
        text = m.group(2).strip() or html.escape(_label(b.get("label")))
        if not text:
            raise KitError(f'<tg-button action="{m.group(1)}"> has no text and the layout no button with that id')
        style = b.get("style") if b.get("style") in ("primary", "success", "danger", "link") else "link"
        return (f'<tg-button type="callback_data" data="{html.escape(prefix + m.group(1))}" style="{style}">'
                f'{text}</tg-button>')
    return RICH_BUTTON.sub(one, markup)


def fallback_text(lines: list[list]) -> str:
    """What a notification, the chat list or a message stripped of its custom emoji shows."""
    return "\n".join("".join(r.emoji if isinstance(r, Tile) else re.sub(r"<[^>]+>", "", r.get("raw", r["t"]))
                              for r in line) for line in lines)


def message_problems(text: str, count: int, max_emoji: int = DEFAULT_MAX_EMOJI) -> list[dict]:
    out = []
    if count > max_emoji:
        out.append({"code": "TOO_MANY_EMOJI", "severity": "error",
                    "detail": f"{count} custom emoji in one message; clients show at most {max_emoji} "
                              "(appConfig message_animated_emoji_max, 100 observed): split the screen"})
    if _utf16(text) > MAX_TEXT:
        out.append({"code": "MESSAGE_TOO_LONG", "severity": "error",
                    "detail": f"{_utf16(text)} characters; sendMessage takes 1-{MAX_TEXT}"})
    return out


def count_tiles(lines: list[list]) -> int:
    return sum(1 for line in lines for r in line if isinstance(r, Tile))


# ---------------------------------------------------------------- preview

def _rel(path: str, start: str) -> str:
    try:
        return os.path.relpath(path, start).replace(os.sep, "/")
    except ValueError:
        return "file:///" + os.path.abspath(path).replace(os.sep, "/")


def _lines_html(lines: list[list], client: dict, here: str) -> str:
    """One message body as `client` draws it in text mode: each line `line` px tall, every emoji `emoji` px and
    centred on its line (so taller emoji overlap the next row, later rows on top), emoji side by side with `dx`."""
    e, lh = client["emoji"], client["line"]
    rows = []
    for line in lines:
        cells, prev_tile = [], False
        for run in line:
            if isinstance(run, Tile):
                margin = f"margin-left:{client['dx']}px;" if prev_tile and client["dx"] else ""
                box = f"width:{e}px;height:{e}px;{margin}"
                prev_tile = True
                if not run.path:
                    cells.append(f"<span class='fb' style='{box}font-size:{e * 0.8:.1f}px'>"
                                 f"{html.escape(run.emoji)}</span>")
                    continue
                src = html.escape(_rel(run.path, here))
                if run.adaptive:
                    cells.append(f"<span class='ad' style='{box}-webkit-mask-image:url({src});mask-image:url({src})'>"
                                 "</span>")
                elif run.video:
                    cells.append(f"<video src='{src}' style='{box}' autoplay loop muted playsinline></video>")
                else:
                    cells.append(f"<img src='{src}' style='{box}' alt=''>")
                continue
            prev_tile = False
            if "raw" in run:
                cells.append(f"<span class='t'>{run['raw']}</span>")
                continue
            piece = html.escape(run["t"])
            if run.get("b"):
                piece = f"<b>{piece}</b>"
            if run.get("i"):
                piece = f"<i>{piece}</i>"
            if run.get("s"):
                piece = f"<s>{piece}</s>"
            if run.get("u"):
                piece = f"<span class='a'>{piece}</span>"
            cells.append(f"<span class='t'>{piece}</span>")
        if any(isinstance(r, Tile) for r in line):
            rows.append(f"<div class='ln' style='height:{lh}px'>{''.join(cells)}</div>")
        else:      # a line of text only wraps like any message text
            rows.append(f"<div class='tx' style='line-height:{lh}px'>{''.join(cells) or '&nbsp;'}</div>")
    return "".join(rows)


def write_preview(path: str, lines: list[list], *, title: str = "Emoji kit screen") -> str:
    here = os.path.dirname(os.path.abspath(path))
    panels = []
    for key, client in CLIENTS.items():
        for theme in ("light", "dark"):
            bg, fg = client[theme]
            body = _lines_html(lines, client, here)
            lap = client["emoji"] - client["line"]
            seam = (f"rows overlap {lap:.1f} px ({lap / client['emoji'] * 100:.0f}% of an emoji)" if lap > 0
                    else f"rows {-lap:.1f} px apart")
            panels.append(f"<figure><figcaption>{html.escape(client['label'])} · {theme} · {seam}</figcaption>"
                          f"<div class='bubble' style='background:{bg};color:{fg};font-size:{client['font']}px'>"
                          f"{body}</div></figure>")
    count = count_tiles(lines)
    fallback = html.escape(fallback_text(lines))
    problems = message_problems(fallback_text(lines), count)
    warn = "".join(f"<p class='bad'>{html.escape(p['code'])}: {html.escape(p['detail'])}</p>" for p in problems)
    page = f"""<!doctype html><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>body{{font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;margin:24px;color:#0F172A;background:#FFFFFF}}
h1{{font-size:20px;font-weight:600;margin:0 0 8px}}p{{color:#62748E;max-width:80ch;margin:0 0 10px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:20px;margin-top:16px}}
figure{{margin:0}}figcaption{{font-size:12px;color:#62748E;margin-bottom:6px}}.bad{{color:#E17100}}
.bubble{{padding:10px 14px;border-radius:14px;border:1px solid #CAD5E2;font-family:-apple-system,"Segoe UI",Roboto,sans-serif;max-width:360px;overflow:hidden}}
.ln{{display:flex;align-items:center;white-space:pre;position:relative}}.ln>img,.ln>video,.ln>.ad{{flex:none;display:block;position:relative}}
.tx{{white-space:pre-wrap}}.fb{{display:flex;align-items:center;justify-content:center;flex:none;line-height:1}}.ad{{background:currentColor;-webkit-mask-size:100% 100%;mask-size:100% 100%}}.a{{color:#155DFC}}
pre{{background:#FFFFFF;border:1px solid #CAD5E2;border-radius:12px;padding:12px;white-space:pre-wrap;max-width:80ch}}</style>
<h1>{html.escape(title)}: {count} custom emoji</h1>
<p>Each client draws custom emoji next to text at its own size: taller than the line on Desktop, Android and iOS (so
an icon's two rows overlap), a pixel apart on the web. Tiles are cut for an overlap of the kit's seam; look at every
panel for a stroke that jumps or doubles at the middle of an icon. Theme colours are approximate. A preview, not
proof: send the message to yourself and look on the phones you target.</p>{warn}
<div class="grid">{''.join(panels)}</div>
<h1 style="margin-top:24px">What notifications and the chat list show</h1>
<p>Custom emoji never appear there, nor in a message whose sender may not use them: each tile becomes its fallback.</p>
<pre>{fallback}</pre>
"""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    return path


def write_sheet(out: str, manifest: dict) -> str:
    """sheet.html: every part of the kit at the size a phone shows it and at 3x, on light and dark bubbles."""
    rows = []
    for s in manifest["sets"]:
        for part in s["parts"]:
            idx = part.get("tiles") or list(part.get("pieces", {}).values())
            cells = int(part.get("cells", 1))
            imgs = []
            for i in idx:
                t = s["tiles"][i]
                if not t.get("file"):
                    imgs.append(f"<span class='fb' title='tile {i}'>{html.escape(t['emoji'])}<sub>{i}</sub></span>")
                    continue
                src = html.escape(t["file"])
                if s["adaptive"]:
                    imgs.append(f"<span class='ad' style='-webkit-mask-image:url({src});mask-image:url({src})'></span>")
                elif t["format"] == "video":
                    imgs.append(f"<video src='{src}' autoplay loop muted playsinline></video>")
                else:
                    imgs.append(f"<img src='{src}' alt=''>")
            cols = cells if part["kind"] in ("icon", "cover", "inline") else len(idx)
            body = f"<div class='g' style='grid-template-columns:repeat({cols},var(--e))'>{''.join(imgs)}</div>"
            label = f"{part['name']}{' · ' + part['plate'] if part.get('plate') else ''} · {s['key']}"
            rows.append(f"<div class='part'><div class='lbl'>{html.escape(label)}</div>"
                        f"<div class='w l' style='--e:24px'>{body}</div><div class='w d' style='--e:24px'>{body}</div>"
                        f"<div class='w l' style='--e:72px'>{body}</div></div>")
    page = f"""<!doctype html><meta charset="utf-8"><title>{html.escape(manifest['title'])}</title>
<style>body{{font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;margin:24px;color:#0F172A;background:#FFFFFF}}
h1{{font-size:20px;font-weight:600;margin:0 0 8px}}p{{color:#62748E;max-width:80ch}}
.part{{display:flex;gap:16px;align-items:center;padding:10px 0;border-bottom:1px solid #CAD5E2}}.lbl{{width:200px;font-size:13px}}
.w{{padding:8px;border-radius:12px;color:#000000}}.l{{background:#FFFFFF;border:1px solid #CAD5E2}}.d{{background:#182533;color:#F5F5F5}}
.g{{display:grid}}.g>*{{width:var(--e);height:var(--e);display:block}}.fb{{font-size:calc(var(--e)*.6);text-align:center}}
.fb sub{{font-size:9px;color:#62748E}}.ad{{background:currentColor;-webkit-mask-size:100% 100%;mask-size:100% 100%}}</style>
<h1>{html.escape(manifest['title'])}</h1>
<p>{sum(len(s['tiles']) for s in manifest['sets'])} emoji in {len(manifest['sets'])} set(s); glyphs from
{html.escape(manifest['library']['title'])} {html.escape(manifest['library']['license'])}. Tiles are shown edge to
edge here; in a message the rows of an icon overlap (preview a layout to see each client). Text-colour parts are
shown in the bubble's text colour.</p>
{''.join(rows)}
"""
    path = os.path.join(out, "sheet.html")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    return path


# ---------------------------------------------------------------- compare libraries and plates

COMPARE_GLYPHS = ["terminal", "trend-up", "globe", "chart-bar", "bot", "sparkles", "check", "alert", "bell", "lock",
                  "cart", "settings"]
COMPARE_BG = {"light": "#FFFFFF", "dark": "#182533"}


def compare_sheet(out: str, *, libs: list[str], plates: list[str], glyphs: list[str] | None = None,
                  icons_root: str = "icon-libraries", size: int = 56) -> dict:
    """compare-<plate>.png per plate: one row per library, the same glyphs on a light and a dark bubble side by side,
    at about the size a phone shows a 2x2 icon; compare.html names the rows. For a person to pick a look."""
    glyphs = glyphs or COMPARE_GLYPHS
    pad, gap = 16, 10
    loaded = []
    for lib in libs:
        found, missing = load_glyphs(lib, None if lib == "builtin" else os.path.join(icons_root, lib), only=glyphs)
        loaded.append((lib, found, missing))
    band_w = len(glyphs) * (size + gap) - gap + 2 * pad
    row_h = size + 2 * pad
    width, height = band_w * 2 + gap, row_h * len(libs) + gap * (len(libs) - 1)
    os.makedirs(out, exist_ok=True)
    pngs = {}
    for plate_name in plates:
        plate = plate_of(plate_name)
        cv = draw.Canvas(width, height)
        for li, (lib, found, _) in enumerate(loaded):
            y0 = li * (row_h + gap)
            small = {name: _downscale(render_icon(found[name], plate, 2, seam=0.0), size)
                     for name in glyphs if name in found}
            for ti, theme in enumerate(("light", "dark")):
                x0 = ti * (band_w + gap)
                cv.paint(draw.round_rect_cover(width, height, x0, y0, band_w, row_h, 14),
                         draw.hex_color(COMPARE_BG[theme]))
                if theme == "light":
                    cv.paint(draw.round_rect_cover(width, height, x0, y0, band_w, row_h, 14, ring=1.0),
                             draw.hex_color(MIST))
                for gi, name in enumerate(glyphs):
                    if name in small:
                        _blit(cv, small[name], x0 + pad + gi * (size + gap), y0 + pad)
        pngs[plate_name] = os.path.join(out, f"compare-{plate_name}.png")
        with open(pngs[plate_name], "wb") as fh:
            fh.write(cv.png())
    info = libraries()
    rows = "".join(
        f"<li><b>{html.escape(info.get(lib, {}).get('title', lib))}</b> <span>{html.escape(info.get(lib, {}).get('license', ''))}"
        f" · {html.escape(info.get(lib, {}).get('look', ''))}</span>"
        + (f" <span class='bad'>lacks {html.escape(', '.join(missing))}</span>" if missing else "") + "</li>"
        for lib, _, missing in loaded)
    figures = "".join(f"<h2>{html.escape(p)}: {html.escape(PLATES.get(p, {}).get('about', ''))}</h2>"
                      f"<img src='compare-{html.escape(p)}.png' alt='{html.escape(p)} plates'>" for p in plates)
    page = f"""<!doctype html><meta charset="utf-8"><title>Icon libraries and plates</title>
<style>body{{font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;margin:24px;color:#0F172A;background:#FFFFFF}}
h1{{font-size:20px;font-weight:600;margin:0 0 8px}}h2{{font-size:16px;font-weight:600;margin:20px 0 8px}}
p,span{{color:#62748E}}.bad{{color:#E17100}}img{{max-width:100%}}</style>
<h1>Icon libraries on {html.escape(', '.join(plates))} plates</h1>
<p>Rows top to bottom, a light bubble on the left and a dark one on the right, icons at about the size a phone shows
a 2x2 icon beside two lines of text:</p><ol>{rows}</ol>{figures}
"""
    with open(os.path.join(out, "compare.html"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    return {"png": pngs, "html": os.path.join(out, "compare.html"),
            "missing": {lib: missing for lib, _, missing in loaded if missing}}


def _downscale(src: draw.Canvas, size: int) -> draw.Canvas:
    """Box-filter a canvas down to size x size (premultiplied, so edges stay clean)."""
    out = draw.Canvas(size, size)
    kx, ky = src.w / size, src.h / size
    for y in range(size):
        ys, ye = int(y * ky), max(int(y * ky) + 1, int((y + 1) * ky))
        for x in range(size):
            xs, xe = int(x * kx), max(int(x * kx) + 1, int((x + 1) * kx))
            acc = [0.0, 0.0, 0.0, 0.0]
            n = 0
            for yy in range(ys, min(ye, src.h)):
                base = yy * src.w
                for xx in range(xs, min(xe, src.w)):
                    k = (base + xx) * 4
                    acc[0] += src.px[k]
                    acc[1] += src.px[k + 1]
                    acc[2] += src.px[k + 2]
                    acc[3] += src.px[k + 3]
                    n += 1
            k = (y * size + x) * 4
            out.px[k:k + 4] = [v / max(n, 1) for v in acc]
    return out


def _blit(dst: draw.Canvas, src: draw.Canvas, x0: int, y0: int) -> None:
    for y in range(src.h):
        for x in range(src.w):
            k = (y * src.w + x) * 4
            a = src.px[k + 3]
            if a <= 0:
                continue
            d = ((y0 + y) * dst.w + x0 + x) * 4
            t = 1 - a
            for c in range(3):
                dst.px[d + c] = src.px[k + c] + dst.px[d + c] * t
            dst.px[d + 3] = a + dst.px[d + 3] * t


# ---------------------------------------------------------------- check

def check_kit(kit: Kit) -> list[dict]:
    problems = []
    names = set()
    for s in kit.manifest["sets"]:
        if len(s["tiles"]) > MAX_SET:
            problems.append({"code": "SET_TOO_BIG", "detail": f"{s['key']}: {len(s['tiles'])} > {MAX_SET}"})
        videos = []
        for i, t in enumerate(s["tiles"]):
            path = kit.tile_path(s["key"], i)
            if not em.looks_like_emoji(t.get("emoji")):
                problems.append({"code": "BAD_FALLBACK", "tile": t.get("file") or str(i),
                                 "detail": "one emoji per tile"})
            if path is None and kit.manifest.get("adopted"):
                continue
            if path is None or not os.path.isfile(path):
                problems.append({"code": "MISSING_TILE", "tile": t.get("file") or str(i)})
                continue
            with open(path, "rb") as fh:
                data = fh.read()
            if t["format"] == "static":
                size = em.image_size(data)
                if not size or size[1:] != (TILE, TILE):
                    problems.append({"code": "NOT_100X100", "tile": t["file"]})
            else:
                videos.append(t["file"])
                if len(data) > em.MAX_EMOJI_VIDEO_BYTES:
                    problems.append({"code": "VIDEO_TOO_BIG", "tile": t["file"], "detail": f"{len(data)} bytes"})
        for part in s["parts"]:
            key = (part["kind"], part["name"], part.get("plate"))
            if key in names:
                problems.append({"code": "DUPLICATE_PART", "detail": f"{part['kind']} {part['name']}"})
            names.add(key)
            idx = part.get("tiles") or list(part.get("pieces", {}).values())
            if any(not 0 <= i < len(s["tiles"]) for i in idx):
                problems.append({"code": "BAD_INDEX", "detail": part["name"]})
            if part.get("motion") and shutil.which("ffprobe"):
                timing = {}
                for i in idx:
                    info = em.probe(kit.tile_path(s["key"], i), packets=True)
                    video = next((v for v in info.get("streams", []) if v.get("codec_type") == "video"), {})
                    packets = [p.get("pts_time") for p in info.get("packets", [])]
                    timing[s["tiles"][i]["file"]] = {"frames": len(packets), "fps": round(em._rate(
                        video.get("avg_frame_rate")), 3), "seconds": 0, "pts": tuple(packets)}
                problems += em.timing_problems(timing)
            if part["kind"] == "icon" and len(part.get("tiles", [])) == 4 and all(
                    s["tiles"][i]["format"] == "static" for i in part["tiles"]):
                off = icon_offset(kit, s["key"], part["tiles"], kit.manifest.get("seam", DEFAULT_SEAM))
                if off and max(abs(off[0]), abs(off[1])) > CENTRE_TOLERANCE:
                    problems.append({"code": "ICON_OFF_CENTRE", "detail": f"{part['name']} on {part.get('plate')}: "
                                     f"glyph {off[0]:+.1f}, {off[1]:+.1f} px of 200 from the plate's centre"})
    return problems


CENTRE_TOLERANCE = 3.0   # px of a 200 px icon: past this a glyph shows off-centre on its plate (Nov 2026, users saw 10)


def icon_offset(kit: Kit, set_key: str, tiles: list[int], seam: float) -> tuple[float, float] | None:
    """How far a 2x2 icon's glyph sits from its plate's centre (dx, dy in px of the 200 px icon), measured on the
    tiles joined as a client that overlaps the rows by `seam` draws them. The plate is the icon's most common opaque
    colour; the glyph, every pixel far from it that is not the plate's ring (a colour between plate and ring: the
    ring curves inward at the rounded corners). None for an icon without a plate (a glyph in text colour)."""
    lap = round(seam * TILE)
    h = 2 * TILE - max(lap, 0)
    art = [[None] * (2 * TILE) for _ in range(h)]
    for n, i in enumerate(tiles):
        with open(kit.tile_path(set_key, i), "rb") as fh:
            w, th, px = draw.decode_png_rgba(fh.read())
        r, c = divmod(n, 2)
        y0 = r * (TILE - max(lap, 0))
        for y in range(TILE if r else TILE - max(lap, 0)):
            if y0 + y >= h:
                break
            for x in range(TILE):
                o = (y * TILE + x) * 4
                art[y0 + y][c * TILE + x] = (px[o], px[o + 1], px[o + 2], px[o + 3])
    counts: dict = {}
    opaque = []
    for y in range(h):
        for x in range(2 * TILE):
            p = art[y][x]
            if p and p[3] > 200:
                opaque.append((x, y))
                counts[p[:3]] = counts.get(p[:3], 0) + 1
    if len(opaque) < 0.5 * h * 2 * TILE:
        return None
    fill = max(counts, key=counts.get)
    x0, x1 = min(x for x, _ in opaque), max(x for x, _ in opaque)
    y0, y1 = min(y for _, y in opaque), max(y for _, y in opaque)
    def far(p, q, limit):
        return sum(abs(p[k] - q[k]) for k in range(3)) > limit
    mid = (y0 + y1) // 2                 # a ring (black and white plates): its colour, just inside the plate's edge
    rim = next((art[mid][x][:3] for x in range(x0 + 1, x0 + 6) if art[mid][x] and art[mid][x][3] > 200
                and far(art[mid][x], fill, 60)), None)

    def ring(p):                         # the ring or its smooth edge: a colour between the plate's and the ring's
        d = [rim[k] - fill[k] for k in range(3)]
        t = max(0.0, min(1.0, sum((p[k] - fill[k]) * d[k] for k in range(3)) / max(1, sum(v * v for v in d))))
        return sum(abs(p[k] - fill[k] - t * d[k]) for k in range(3)) < 45
    gx, gy = [], []
    for y in range(y0 + 6, y1 - 5):
        for x in range(x0 + 6, x1 - 5):
            p = art[y][x]
            if p and p[3] > 200 and far(p, fill, 120) and not (rim and ring(p)):
                gx.append(x)
                gy.append(y)
    if not gx:
        return None
    return ((min(gx) + max(gx) - x0 - x1) / 2, (min(gy) + max(gy) - y0 - y1) / 2)


# ---------------------------------------------------------------- suggest: kit parts for existing screens

# The kits a suggestion names, as `kit make` folders the examples build (examples/emoji-kits/README.md).
SUGGEST_KITS = {"icons": "ui", "status": "status", "controls": "controls", "charts": "charts", "digits": "digits",
                "live": "live", "ai": "brands-tech", "dev": "brands-tech", "social": "brands-money-social",
                "pay": "brands-money-social", "crypto": "brands-money-social", "work": "brands-life",
                "platforms": "brands-life", "media": "brands-life", "shop": "brands-life"}
STATUS_EMOJI = {"\u2705": ("check", "green"), "\U0001f7e2": ("check", "green"), "\u2714\ufe0f": ("check", "green"),
                "\u26a0\ufe0f": ("alert", "amber"), "\U0001f7e1": ("alert", "amber"),
                "\u23f3": ("clock", "amber"), "\u274c": ("x", "red"), "\U0001f534": ("x", "red"),
                "\u2139\ufe0f": ("info", "blue")}
CHECK_ON, CHECK_OFF = ("\u2705", "\u2611\ufe0f", "\u2714\ufe0f", "[x]", "[X]", "\u2611"), ("\u2b1c", "\u2610", "[ ]", "\u25ab\ufe0f", "\u25fb\ufe0f")
RADIO_ON, RADIO_OFF = ("\U0001f518", "\u25c9", "\u29bf"), ("\u26aa", "\u25cb", "\u25ef")
ON_WORDS = r"(?:вкл(?:\.|ючен[оаы]?)?|on|enabled)"
OFF_WORDS = r"(?:выкл(?:\.|ючен[оаы]?)?|off|disabled)"
RATING_WORDS = re.compile(r"рейтинг|оценк|отзыв|rating|review|stars|звёзд|звезд|★|⭐", re.I)
NOT_A_SHARE = re.compile(r"скидк|discount|комисси|налог|ндс|vat|кэшбэк|cashback|годовых|apr", re.I)
LIVE_WORDS = re.compile(r"(загрузк|обработк|в процессе|генерир|думаю|ищу|собира|processing|loading|generating|"
                        r"thinking|building|running)", re.I)
TEXT_BAR = re.compile(r"[\u2588\u2593\u25a0\u25b0\u2501#=]{2,}[\u2591\u2592\u25a1\u25b1\u2500\-. ]*|"
                      r"\[[#=\u2588]+[\-. ]*\]")


def _plain_lines(text: str) -> list[dict]:
    """A message's lines as {text, bold}: HTML tags dropped, entities decoded."""
    out = []
    for raw in re.split(r"<br\s*/?>|\n|</p>|</li>|</h[1-6]>", text or ""):
        bold = bool(re.match(r"\s*(<p>)?\s*<(b|strong|h[1-6])>", raw)) and len(re.sub(r"<[^>]+>", "", raw).strip()) \
            == len(re.sub(r"<[^>]+>", "", re.sub(r"</?(b|strong|h[1-6])>", "", raw)).strip())
        plain = html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()
        out.append({"text": plain, "bold": bold})
    while out and not out[-1]["text"]:
        out.pop()
    return out


def _emoji_glyphs() -> dict[str, str]:
    """A leading Unicode emoji -> the built-in glyph that means it (its own emoji, then its slots')."""
    base = builtin_glyphs()
    slots = _load_json(os.path.join(SKILL, "data", "emoji", "slots.json")).get("slots", {})
    out: dict[str, str] = {}
    for name, g in base.items():
        out.setdefault(g["emoji"], name)
        out.setdefault(g["emoji"].replace("\ufe0f", ""), name)
    for name, g in base.items():
        for slot in g.get("slots", []):
            for u in slots.get(slot, {}).get("unicode", []):
                out.setdefault(u, name)
                out.setdefault(u.replace("\ufe0f", ""), name)
    return out


def _lead(text: str) -> tuple[str, str]:
    """(leading emoji or "", the rest) of a line."""
    m = re.match(r"^((?:[\U0001F000-\U0001FAFF\u2190-\u2BFF\u2600-\u27BF\u3030\u303D\u3297\u3299]"
                 r"(?:\ufe0f|\u20e3)?(?:\u200d[\U0001F000-\U0001FAFF\u2600-\u27BF]\ufe0f?)*)|\[[ xX]\])\s*(.*)$",
                 text)
    return (m.group(1), m.group(2)) if m else ("", text)


def _split_title(rest: str) -> tuple[str, str]:
    for sep in (" \u2014 ", " \u2013 ", " - ", ": ", " \u00b7 "):
        if sep in rest:
            a, b = rest.split(sep, 1)
            return a.strip(), b.strip()
    return rest.strip(), ""


def _brand_index() -> dict[str, tuple[str, str]]:
    """Brand title as written (case matters: "Signal" the app, not "signal" the word) -> (slug, collection);
    titles under three letters are left out (X)."""
    data = brands()
    col_of = {slug: key for key, col in data["collections"].items() for slug in col["brands"]}
    return {b["title"]: (slug, col_of.get(slug, "")) for slug, b in data["brands"].items() if len(b["title"]) >= 3}


def suggest(text: str, *, screen: str = "") -> dict:
    """Kit parts that would carry this message better than its text, each with the lines it replaces, the reason
    and a layout block, plus a draft tg-emoji-layout/v1 of the whole message (the other lines kept as text). A
    suggestion is a proposal: premium emoji need an eligible bot, and the person picks in the Studio."""
    lines = _plain_lines(text)
    emoji_map = _emoji_glyphs()
    brand_idx = _brand_index()
    used: set[int] = set()
    found: list[dict] = []

    def add(kind, idx, why, block, kit_key):
        used.update(idx)
        found.append({"kind": kind, "lines": [i + 1 for i in idx], "text": [lines[i]["text"] for i in idx],
                      "why": why, "kit": SUGGEST_KITS[kit_key], "block": block, "at": min(idx)})

    n = len(lines)
    i = 0
    while i < n:                                  # runs of check, radio and toggle lines
        def kind_of(t):
            lead, rest = _lead(t)
            if lead in CHECK_ON or lead in CHECK_OFF:
                return "check", lead, rest
            if lead in RADIO_ON or lead in RADIO_OFF:
                return "radio", lead, rest
            m = re.match(rf"^(.+?)\s*[:\u2014\-]\s*({ON_WORDS}|{OFF_WORDS})\s*$", t, re.I)
            if m:
                return "toggle", m.group(2).lower(), m.group(1)
            return None, "", t
        k, _, _ = kind_of(lines[i]["text"])
        if k:
            j = i
            items = []
            while j < n and kind_of(lines[j]["text"])[0] == k:
                _, lead, rest = kind_of(lines[j]["text"])
                if k == "check":
                    items.append({"text": _lead(lines[j]["text"])[1], "done": lead in CHECK_ON})
                elif k == "radio":
                    items.append({"text": _lead(lines[j]["text"])[1], "on": lead in RADIO_ON})
                else:
                    label = re.sub(r"^\W+", "", _lead(rest)[1]).strip()
                    items.append({"text": label, "on": bool(re.fullmatch(ON_WORDS, lead, re.I))})
                j += 1
            bullets = k == "check" and j - i >= 2 and all(item["done"] for item in items)   # ✔️ on every line: markers
            if bullets:
                used.update(range(i, j))
                found.append({"kind": "bullets", "lines": list(range(i + 1, j + 1)),
                              "text": [lines[x]["text"] for x in range(i, j)], "kit": None, "block": None, "at": i,
                              "why": "every line ticked: these are list markers, not tasks; make it a • list "
                                     "(screen pass, EMOJI_BULLETS), no kit"})
                i = j
                continue
            if j - i >= 2 or k == "toggle":
                if k == "check":
                    block = {"type": "checklist", "kit": SUGGEST_KITS["controls"], "color": "green",
                             "strike_done": True, "items": items}
                    why = "a to-do list written with check marks: checkboxes read as one list and strike what is done"
                elif k == "radio":
                    block = {"type": "checklist", "kit": SUGGEST_KITS["controls"], "style": "radios",
                             "color": "blue", "items": items}
                    why = "one choice of several: radio buttons show which one is set"
                else:
                    block = {"type": "toggles", "kit": SUGGEST_KITS["controls"], "color": "blue", "items": items}
                    why = "on/off settings written as words: switches show the state before the label"
                add({"check": "checklist", "radio": "radios", "toggle": "toggles"}[k], list(range(i, j)), why, block,
                    "controls")
                i = j
                continue
        i += 1

    for i, ln in enumerate(lines):
        t = ln["text"]
        if i in used or not t:
            continue
        lead, rest = _lead(t)
        low = t.lower()
        # a rating
        m = re.search(r"(\d(?:[.,]\d)?)\s*(?:/\s*5|из 5|of 5|\u2605|\u2b50)", t) or (
            re.search(r"(\u2b50{2,5})", t))
        if m and RATING_WORDS.search(t):
            value = float(m.group(1).replace(",", ".")) if m.group(1)[0].isdigit() else float(len(m.group(1)))
            words = re.sub(r"\s*\d(?:[.,]\d)?\s*(?:/\s*5|\u0438\u0437 5|of 5)|\u2b50+|\u2605+", "", t).strip(" :\u00b7\u2014-")
            number = m.group(1) if m.group(1)[0].isdigit() else ""
            stars = {"type": "bar", "kit": SUGGEST_KITS["controls"], "style": "stars", "color": "amber",
                     "value": value, "label": number}
            # five stars and a long label don't fit one phone line: the words stay a line of their own above
            add("stars", [i], "a rating: half stars show it at a glance, the number stays as the label",
                [{"type": "text", "text": words}, {**stars, "gap": False}] if words else stars, "controls")
            continue
        # a text-drawn bar
        mb = TEXT_BAR.search(t)
        if mb and len(mb.group(0).strip()) >= 4:
            bar = mb.group(0)
            filled = len(re.findall(r"[\u2588\u2593\u25a0\u25b0\u2501#=]", bar))
            total = max(filled, len(bar.strip(" []")))
            add("progress", [i], "a progress bar drawn with characters: kit pieces join into a real bar",
                {"type": "bar", "kit": SUGGEST_KITS["icons"], "style": "progress", "color": "blue",
                 "value": round(filled / total, 3), "width": 8,
                 "label": (t[:mb.start()] + t[mb.end():]).strip()}, "icons")
            continue
        # steps: 3 of 5
        m = re.search(r"(?:шаг|step|этап|задач|урок|lesson|task)?\D{0,12}?(\d+)\s*(?:/|из|of)\s*(\d+)", low)
        if m and 0 < int(m.group(2)) <= 12 and int(m.group(1)) <= int(m.group(2)) and re.search(
                r"шаг|step|этап|задач|урок|lesson|task|из|of", low):
            a, b = int(m.group(1)), int(m.group(2))
            add("segments", [i], "a count of steps: one segment per step shows where the reader is",
                {"type": "bar", "kit": SUGGEST_KITS["icons"], "style": "segments", "color": "green",
                 "value": round(a / b, 3), "width": b, "label": t}, "icons")
            continue
        # a share in percent
        m = re.search(r"(\d{1,3})(?:[.,]\d+)?\s*%", t)
        if m and 0 <= int(m.group(1)) <= 100 and not NOT_A_SHARE.search(t) and \
                not re.search(r"[+\-\u2212]\s*\d{1,3}(?:[.,]\d+)?\s*%", t):
            value = int(m.group(1)) / 100
            compact = len(t) <= 28
            add("ring" if compact else "progress", [i],
                "a share: a ring keeps it to one emoji" if compact else "a share of a whole: a progress bar shows it",
                {"type": "bar", "kit": SUGGEST_KITS["charts" if compact else "icons"],
                 "style": "ring" if compact else "progress", "color": "blue", "value": value,
                 **({} if compact else {"width": 8}), "label": t}, "charts" if compact else "icons")
            continue
        # a change
        m = re.search(r"([+\-\u2212])\s*(\d+(?:[.,]\d+)?)\s*%|([\u25b2\u25bc\U0001f4c8\U0001f4c9])", t)
        if m:
            sign = -1 if (m.group(1) in ("-", "\u2212") or m.group(3) in ("\u25bc", "\U0001f4c9")) else 1
            add("delta", [i], "a change: a green or red arrow says the direction before the reader parses the sign",
                {"type": "bar", "kit": SUGGEST_KITS["charts"], "style": "delta", "color": "blue", "value": sign,
                 "label": re.sub(r"[\u25b2\u25bc\U0001f4c8\U0001f4c9]", "", t).strip()}, "charts")
            continue
        # a big total on its own bold line
        m = re.fullmatch(r"(?:[^\d+\-\u2212]{0,24}?[:\s])?\s*([+\-\u2212]?\d[\d \u00a0\u202f.,:%]*\d%?)\s*"
                         r"([\u20bd$\u20ac]|руб\.?|USD|EUR|\u2b50|Stars)?\s*", t)
        if m and ln["bold"] and len(re.sub(r"\s", "", m.group(1))) <= 8:
            label = t.replace(m.group(1), "").replace(m.group(2) or "\x00", "").strip(" :")
            add("number", [i], "the decisive figure: big digits make it the first thing seen",
                {"type": "number", "kit": SUGGEST_KITS["digits"], "plate": "black", "value": m.group(1).strip(),
                 "title": (m.group(2) or "").strip(), "subtitle": label}, "digits")
            continue
        # work in progress
        if LIVE_WORDS.search(t) and len(t) <= 60:
            add("live", [i], "work still going: one animated loader says so without a new message",
                {"type": "item", "kit": SUGGEST_KITS["live"], "icon": "loader-spin",
                 "title": _split_title(_lead(t)[1])[0], "subtitle": _split_title(_lead(t)[1])[1]}, "live")
            continue
        # a brand at the start of a line
        body = _lead(t)[1]
        hit = next(((title, v) for title, v in brand_idx.items()
                    if re.match(rf"{re.escape(title)}\s*($|[:\u2014\u2013\u00b7(\-])", body)), None)
        if hit:
            title, (slug, col) = hit
            head, sub = _split_title(body)
            add("brand", [i], f"the line is about {brands()['brands'][slug]['title']}: its mark names the service "
                "faster than the word (a trademark: to refer to it, not as the bot's own)",
                {"type": "item", "kit": SUGGEST_KITS.get(col, "brands-tech"), "icon": slug, "title": head,
                 "subtitle": sub}, col or "dev")
            continue
        # a status mark
        if lead in STATUS_EMOJI:
            glyph, plate = STATUS_EMOJI[lead]
            head, sub = _split_title(rest)
            add("status", [i], "a status line: a coloured plate carries the state, the words stay",
                {"type": "item", "kit": SUGGEST_KITS["status"], "icon": glyph, "plate": plate, "title": head,
                 "subtitle": sub}, "status")
            continue
        # an emoji that means a glyph, and a line with a title and a detail
        glyph = emoji_map.get(lead) or emoji_map.get(lead.replace("\ufe0f", ""))
        if lead and glyph:
            head, sub = _split_title(rest)
            nxt = lines[i + 1]["text"] if i + 1 < n and i + 1 not in used else ""
            if not sub and nxt and not _lead(nxt)[0] and len(nxt) <= 48:
                sub, idx = nxt, [i, i + 1]
            else:
                idx = [i]
            if sub:
                add("icon", idx, f"a list item with {lead}: a 2x2 icon beside its title and detail lines",
                    {"type": "item", "kit": SUGGEST_KITS["icons"], "icon": glyph, "plate": "black", "title": head,
                     "subtitle": sub}, "icons")
    found.sort(key=lambda f: f["at"])
    blocks, k = [], 0
    starts = {f["at"]: f for f in found}
    i, prev_blank = 0, True
    while i < n:
        if i in starts and starts[i]["block"] is None:       # list markers: a plain • list, kept as text
            f = starts[i]
            for x, line_no in enumerate(f["lines"]):
                blocks.append({"type": "text", "text": "• " + _lead(lines[line_no - 1]["text"])[1],
                               "gap": prev_blank if x == 0 else False})
            i = max(f["lines"])
            prev_blank = False
            continue
        if i in starts:
            f = starts[i]
            for x, blk in enumerate(f["block"] if isinstance(f["block"], list) else [f["block"]]):
                blocks.append({**blk, "gap": prev_blank if x == 0 else blk.get("gap", False)})
            i = max(f["lines"])          # 1-based last line -> next index
            prev_blank = False
            continue
        if i in used:
            i += 1
            continue
        t = lines[i]["text"]
        if not t:
            prev_blank = True
            i += 1
            continue
        blocks.append({"type": "text", "text": t, "bold": lines[i]["bold"], "gap": prev_blank})
        prev_blank = False
        i += 1
    if blocks:
        blocks[0]["gap"] = True
    emoji_count = sum({"item": 4, "number": 2 * len(str(b.get("value", "")).replace(" ", "")),
                       "checklist": 1, "toggles": 2}.get(b["type"], 6) * (len(b.get("items", [])) or 1)
                      for b in blocks if b["type"] != "text")
    notes = []
    kit_found = [f for f in found if f["block"]]
    if not kit_found:
        notes.append("nothing here reads better as kit parts: keep the text")
    elif len(kit_found) == 1 and kit_found[0]["kind"] in ("icon", "brand", "status"):
        notes.append("one icon alone is not worth a kit: a single emoji from the bot's pack does the job")
    if emoji_count > 90:
        notes.append(f"about {emoji_count} custom emoji: near the 100 a message shows; split the screen")
    kits = sorted({f["kit"] for f in kit_found})
    needs: dict[str, list[str]] = {}         # glyphs and logos the kits must hold (kit make --glyphs / --collection)
    for f in found:
        icon = f["block"].get("icon") if isinstance(f["block"], dict) else None
        if icon and f["kind"] in ("icon", "brand", "status"):
            needs.setdefault(f["kit"], [])
            if icon not in needs[f["kit"]]:
                needs[f["kit"]].append(icon)
    return {"screen": screen, "findings": [{k_: v for k_, v in f.items() if k_ != "at"} for f in found],
            "kits": kits, "needs": needs, "notes": notes,
            "draft": {"schema": LAYOUT_SCHEMA, "title": screen or "Draft", "kit": kits[0] if kits else SUGGEST_KITS["icons"],
                      "about": "Drafted by kit suggest from the screen's text; check every block before staging.",
                      "blocks": blocks}}


def suggest_project(project: str, locale: str | None = None) -> list[dict]:
    """suggest() for every screen of a bot-ui project, in its default locale unless one is named."""
    meta = _load_json(os.path.join(project, "project.json"))
    loc = locale or meta.get("defaultLocale", "en")
    out = []
    folder = os.path.join(project, "screens")
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json"):
            continue
        screen = _load_json(os.path.join(folder, name))
        text = ((screen.get("message") or {}).get("text") or {})
        body = text.get(loc) or next(iter(text.values()), "") if isinstance(text, dict) else str(text)
        if not body:
            continue
        res = suggest(body, screen=screen.get("id", name[:-5]))
        res["title"] = screen.get("title", "")
        out.append(res)
    return out


# ---------------------------------------------------------------- stage: a gallery project for the Studio

STAGE_PREFIX = "999"     # placeholder ids start 999: made up for the Studio's previews, never sent to Telegram


def stage_ids(kit: Kit, number: int) -> dict:
    """Placeholder ids for every tile of a kit: 999 + kit number + set number + tile number."""
    sets = {}
    for si, s in enumerate(kit.manifest["sets"]):
        sets[s["key"]] = {"name": f"staged_{s['key']}",
                          "ids": [f"{STAGE_PREFIX}{number:02d}{si + 1:02d}{i:04d}" for i in range(len(s["tiles"]))]}
    return {"schema": IDS_SCHEMA, "staged": True, "sets": sets}


def _stage_action(a: dict, n: int) -> tuple[str, dict]:
    aid = a.get("id") or f"act{n}"
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", aid):
        raise KitError(f"a button id is lowercase letters, digits and _, got {aid!r}")
    action = {"label": {"ru": a["label"], "en": a["label"]}}
    if a.get("url"):
        action.update(type="url", url=a["url"])
    else:
        action.update(type="answer", text={"ru": a.get("answer", "Демо: здесь бот сделает своё"),
                                           "en": a.get("answer", "Demo: the bot acts here")})
    if a.get("style") in ("primary", "success", "danger"):
        action["style"] = a["style"]
    return aid, action


def stage(root: str, kits: dict[str, str], layouts: list[str], *, title: str = "Emoji kit gallery") -> dict:
    """Write a bot-ui project at <root>/bot-ui whose screens are the layouts, for the Studio: every kit tile is
    copied to .bot-ui/emoji/<placeholder id>.<ext> (the Studio's local previews), described in emoji/library.json,
    and composed into the screens' HTML or Rich HTML. A gallery screen links them all. The placeholder ids are made
    up (they start 999) and never reach Telegram; publish the kits and compose again for real messages."""
    project = os.path.join(root, "bot-ui")
    for sub in ("screens", "emoji", os.path.join(".bot-ui", "emoji")):
        os.makedirs(os.path.join(project, sub), exist_ok=True)
    marker = os.path.join(project, "project.json")
    if os.path.isfile(marker) and _load_json(marker).get("projectId") != "kit-gallery":
        raise KitError(f"{project} holds another bot-ui project; stage writes only its own gallery")
    previews = os.path.join(project, ".bot-ui", "emoji")
    for old in os.listdir(previews):      # this gallery's earlier placeholders: ids move when the kits change
        if re.fullmatch(STAGE_PREFIX + r"\d+\.(png|webm|webp)", old):
            os.remove(os.path.join(previews, old))
    loaded: dict[str, Kit] = {}
    packs = {}
    for number, (name, path) in enumerate(sorted(kits.items()), 1):
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", name):
            raise KitError(f"a kit name is lowercase letters, digits and dashes, got {name!r}")
        kit = load_kit(path)
        kit.ids = stage_ids(kit, number)
        loaded[name] = kit
        for s in kit.manifest["sets"]:
            entries = []
            for i, t in enumerate(s["tiles"]):
                cid = kit.ids["sets"][s["key"]]["ids"][i]
                src = kit.tile_path(s["key"], i)
                if src:
                    ext = os.path.splitext(src)[1].lower()
                    shutil.copyfile(src, os.path.join(project, ".bot-ui", "emoji", f"{cid}{ext}"))
                entries.append({"id": cid, "fallback": t["emoji"], "format": t["format"], "adaptive": s["adaptive"]})
            packs[f"kit_{name.replace('-', '_')}_{s['key']}"] = {
                "title": f"{kit.manifest['title']} ({s['key']}, staged)", "link": "",
                "importedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "formats": sorted({e["format"] for e in entries}), "source": "emoji_kit.py stage: placeholder ids",
                "emoji": entries}
    mosaic_ids: dict[str, list[str]] = {}
    for path in layouts:
        for block in _load_layout(path).get("blocks") or []:
            if block.get("type") != "mosaic":
                continue
            mdir = os.path.abspath(os.path.join(root, block["path"]))     # asset paths are relative to --root
            if mdir in mosaic_ids:
                continue
            mosaic = em.load_mosaic(mdir)
            number = 50 + len(mosaic_ids)
            ids = [f"{STAGE_PREFIX}{number:02d}00{i:04d}" for i in range(len(mosaic.tiles))]
            mosaic_ids[mdir] = ids
            video = mosaic.manifest["format"] == "video"
            alts = em.tile_emoji(mosaic.manifest)
            for cid, name in zip(ids, mosaic.tiles):
                shutil.copyfile(os.path.join(mdir, *name.split("/")),
                                os.path.join(project, ".bot-ui", "emoji", cid + os.path.splitext(name)[1]))
            packs[f"kit_mosaic_{number}"] = {
                "title": f"Mosaic {os.path.basename(mdir)} (staged)", "link": "",
                "importedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "formats": ["video" if video else "static"], "source": "emoji_kit.py stage: placeholder ids",
                "emoji": [{"id": cid, "fallback": alt, "format": "video" if video else "static", "adaptive": False}
                          for cid, alt in zip(ids, alts)]}
    library_path = os.path.join(project, "emoji", "library.json")
    library = _load_json(library_path) if os.path.isfile(library_path) else {"format": "bot-ui-emoji/v1", "packs": {},
                                                                              "icons": {}}
    library["packs"] = {**{k: v for k, v in library.get("packs", {}).items() if not k.startswith("kit_")}, **packs}
    _write_json(library_path, library)

    for old in os.listdir(os.path.join(project, "screens")):       # only the gallery's own screens
        if re.fullmatch(r"(kits|gallery)\.[a-z0-9_.-]+\.json", old):
            os.remove(os.path.join(project, "screens", old))
    index_rows, index_actions, made = [], {}, []
    for path in layouts:
        layout = _load_layout(path)
        sid = "kits." + re.sub(r"[^a-z0-9_]+", "_", os.path.splitext(os.path.basename(path))[0].lower()).strip("_")
        lines = layout_lines(layout, None, root, loaded, mosaic_ids)
        rich = layout.get("format") == "rich.html"
        text = compose_rich(lines) if rich else compose_html(lines)
        actions, rows = {}, []
        for r, row in enumerate(layout.get("buttons") or []):
            ids = []
            for c, a in enumerate(row):
                aid, action = _stage_action(a, r * 10 + c)
                if a.get("icon"):
                    action["icon"] = {"customEmojiId": button_icon_id(a, layout, loaded)}
                actions[aid] = action
                if not a.get("inline"):
                    ids.append(aid)
            if ids:
                rows.append(ids)
        actions["gallery"] = {"label": {"ru": "Все экраны", "en": "All screens"}, "type": "navigate",
                              "to": "gallery.index"}
        rows.append(["gallery"])
        screen = {"id": sid, "title": layout.get("title", sid), "kind": layout.get("kind", "status"),
                  "audience": "private",
                  "message": {"id": "main", "format": "rich.html" if rich else "regular.html",
                              "text": {"ru": text, "en": text}},
                  "keyboard": {"type": "inline", "rows": rows}, "actions": actions,
                  "notes": layout.get("about", "")}
        _write_json(os.path.join(project, "screens", f"{sid}.json"), screen)
        go = "go_" + sid.split(".", 1)[1][:24]
        index_actions[go] = {"label": {"ru": layout.get("title", sid)[:60], "en": layout.get("title", sid)[:60]},
                             "type": "navigate", "to": sid}
        index_rows.append([go])
        made.append({"screen": sid, "emoji": count_tiles(lines), "rich": rich})
    intro = (f"<b>{html.escape(title)}</b>\n\n{len(made)} экранов из наборов премиум-эмодзи. Откройте экран, "
             "посмотрите его и оставьте заметку «Request a change»: «approve» или «reject: почему».")
    _write_json(os.path.join(project, "screens", "gallery.index.json"), {
        "id": "gallery.index", "title": title, "kind": "menu", "audience": "private",
        "message": {"id": "main", "format": "regular.html", "text": {"ru": intro, "en": intro}},
        "keyboard": {"type": "inline", "rows": index_rows}, "actions": index_actions})
    _write_json(marker, {"schemaVersion": 1, "projectId": "kit-gallery", "title": title, "defaultLocale": "ru",
                         "locales": ["ru", "en"],
                         "entryPoints": [{"id": "start", "type": "command", "command": "start",
                                          "screen": "gallery.index"}],
                         "contexts": ["private"], "fields": {},
                         "capabilities": {"richMessages": True, "customEmoji": "owner_premium"}})
    return {"project": project, "screens": made, "kits": sorted(loaded)}


# ---------------------------------------------------------------- publish, send, adopt (live)

def set_name(fingerprint: str, bot_username: str) -> str:
    name = f"kit_{fingerprint[:10]}_by_{bot_username}".lower()
    if len(name) > 64 or "__" in name or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise KitError(f"can't build a valid set name for @{bot_username}")
    return name


def set_fingerprint(kit: Kit, s: dict) -> str:
    h = hashlib.sha256(f"{s['key']}:{int(s['adaptive'])}".encode())
    for i in range(len(s["tiles"])):
        with open(kit.tile_path(s["key"], i), "rb") as fh:
            h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def plan_publish(kit: Kit, bot_username: str) -> list[dict]:
    out = []
    for s in kit.manifest["sets"]:
        name = set_name(set_fingerprint(kit, s), bot_username)
        out.append({"set": name, "link": f"https://t.me/addemoji/{name}", "title": s["title"],
                    "needs_repainting": s["adaptive"], "tiles": len(s["tiles"]),
                    "create_with": min(em.MAX_INITIAL, len(s["tiles"])),
                    "add_one_by_one": max(0, len(s["tiles"]) - em.MAX_INITIAL)})
    return out


def publish(bot, kit: Kit, *, owner: int, log=lambda line: print(line, file=sys.stderr, flush=True)) -> dict:
    """Create or finish every set of the kit (adaptive sets with needs_repainting), read them back and return the
    ids per set. Idempotent: a set's name comes from its tiles, so a second run finishes the same sets."""
    if kit.manifest.get("adopted"):
        raise KitError("an adopted kit points at someone else's set; it is used as it is, never published again")
    problems = [p for p in check_kit(kit) if p.get("severity") != "warning"]
    if problems:
        raise KitError("fix the kit first: " + json.dumps(problems[:3], ensure_ascii=False))
    me = bot.call("getMe", {})
    result = {"schema": IDS_SCHEMA, "bot": me["username"], "sets": {}}
    for s in kit.manifest["sets"]:
        name = set_name(set_fingerprint(kit, s), me["username"])
        current = em._read_set(bot, name)
        have = len(current["stickers"]) if current else 0
        if current and current.get("sticker_type") != "custom_emoji":
            raise KitError(f"{name} exists and is not a custom emoji set")

        def upload(i: int) -> dict:
            t = s["tiles"][i]
            with open(kit.tile_path(s["key"], i), "rb") as fh:
                data = fh.read()
            fmt = "video" if t["format"] == "video" else "static"
            mime = "video/webm" if fmt == "video" else "image/png"
            for attempt in range(3):
                try:
                    f = bot.call("uploadStickerFile", {"user_id": owner, "sticker_format": fmt},
                                 {"sticker": (os.path.basename(t["file"]), data, mime)})
                    break
                except em.OutcomeUnknown:
                    if attempt == 2:
                        raise
            return {"sticker": f["file_id"], "format": fmt, "emoji_list": [t["emoji"]]}
        if have == 0:
            log(f"creating {name} ({len(s['tiles'])} emoji{', text colour' if s['adaptive'] else ''})")
            first = [upload(i) for i in range(min(em.MAX_INITIAL, len(s["tiles"])))]
            params = {"user_id": owner, "name": name, "title": s["title"], "sticker_type": "custom_emoji",
                      "stickers": first}
            if s["adaptive"]:
                params["needs_repainting"] = True
            try:
                bot.call("createNewStickerSet", params)
            except em.OutcomeUnknown:
                if not em._read_set(bot, name):
                    raise
            current = em._read_set(bot, name)
            have = len(current["stickers"]) if current else 0
        for i in range(have, len(s["tiles"])):
            log(f"{name}: adding {i + 1}/{len(s['tiles'])}")
            sticker = upload(i)
            try:
                bot.call("addStickerToSet", {"user_id": owner, "name": name, "sticker": sticker})
            except em.OutcomeUnknown:
                again = em._read_set(bot, name)
                if not again or len(again["stickers"]) <= i:
                    raise
        final = em._read_set(bot, name) or {}
        ids = [st.get("custom_emoji_id") for st in final.get("stickers", [])]
        if len(ids) != len(s["tiles"]) or len(set(ids)) != len(ids) or not all(ids):
            raise KitError(f"{name} holds {len(ids)} emoji, expected {len(s['tiles'])}; run publish again")
        cover = next((p for p in s["parts"] if p["kind"] == "cover"), None)
        if cover:
            em.set_icon(bot, name, ids[cover["tiles"][0]], log)
        result["sets"][s["key"]] = {"name": name, "link": f"https://t.me/addemoji/{name}", "ids": ids,
                                    "fingerprint": set_fingerprint(kit, s)}
    return result


def send(bot, lines: list[list], chat_id: int, *, max_emoji: int = DEFAULT_MAX_EMOJI,
         reply_markup: dict | None = None) -> dict:
    body = compose(lines, max_emoji=max_emoji)
    params = {"chat_id": chat_id, **body, "link_preview_options": {"is_disabled": True}}
    if reply_markup:
        params["reply_markup"] = reply_markup
    sent = bot.call("sendMessage", params)
    expected = count_tiles(lines)
    got = sum(1 for e in sent.get("entities", []) if e.get("type") == "custom_emoji")
    return {"message_id": sent.get("message_id"), "custom_emoji_sent": got, "expected": expected,
            "delivered": got == expected}


def parse_groups(text: str, total: int) -> list[tuple[str, int, int]]:
    """'pieces:10,icons:2x2' -> (label, cells, count): 10 single pieces, then the rest as 2x2 icons."""
    out, used = [], 0
    for item in [p for p in (text or "").split(",") if p.strip()]:
        m = re.fullmatch(r"\s*([a-z][a-z0-9-]{0,20})\s*:\s*(?:(\d+)|(\d)x\3(?:\*(\d+))?)\s*", item)
        if not m:
            raise KitError(f"a group is label:N or label:2x2 or label:2x2*K, got {item!r}")
        label, single, cells, k = m.group(1), m.group(2), m.group(3), m.group(4)
        if single:
            count, size = int(single), 1
        else:
            size = int(cells)
            count = int(k) if k else (total - used) // (size * size)
        out.append((label, size, count))
        used += count * size * size
    if used > total:
        raise KitError(f"the groups need {used} emoji, the set has {total}")
    if used < total:
        out.append(("rest", 1, total - used))
    return out


def adopt(bot, set_name_: str, out: str, groups: str,
          log=lambda line: print(line, file=sys.stderr, flush=True)) -> dict:
    """Describe someone's public custom emoji set as a kit: its ids and emoji as they are, grouped as asked (an icon
    is the next cells x cells emoji, row by row). Read-only, and no sticker file is downloaded: the artwork stays the
    author's and on Telegram's servers (references/emoji-packs.md, Licensing); look at it in Telegram."""
    data = bot.call("getStickerSet", {"name": set_name_})
    if data.get("sticker_type") != "custom_emoji":
        raise KitError(f"{set_name_} is not a custom emoji set")
    stickers = data.get("stickers") or []
    tiles = [{"file": None, "emoji": st.get("emoji") or "\u2b1c",
              "format": "video" if st.get("is_video") else "animated" if st.get("is_animated") else "static"}
             for st in stickers]
    parts, index = [], 0
    for label, size, count in parse_groups(groups, len(stickers)):
        for k in range(count):
            n = size * size
            parts.append({"name": f"{label}-{k + 1:02d}", "kind": "icon" if size > 1 else "piece",
                          "cells": size, "set": "s1", "tiles": list(range(index, index + n)),
                          **({"plate": "theirs"} if size > 1 else {})})
            index += n
    adaptive = any(st.get("needs_repainting") for st in stickers)
    manifest = {"schema": SCHEMA, "title": data.get("title", set_name_), "seam": None,
                "adopted": {"set": set_name_, "link": f"https://t.me/addemoji/{set_name_}",
                            "read": dt.date.today().isoformat()},
                "library": {"name": "adopted", "title": data.get("title", set_name_), "license": "the set author's"},
                "sets": [{"key": "s1", "adaptive": adaptive, "title": data.get("title", ""), "tiles": tiles,
                          "parts": parts}]}
    os.makedirs(out, exist_ok=True)
    _write_json(os.path.join(out, "kit.json"), manifest)
    _write_json(os.path.join(out, "ids.json"), {"schema": IDS_SCHEMA, "sets": {"s1": {
        "name": set_name_, "link": f"https://t.me/addemoji/{set_name_}",
        "ids": [st.get("custom_emoji_id") for st in stickers]}}})
    write_sheet(out, manifest)
    log(f"{len(stickers)} emoji from {set_name_}: open {manifest['adopted']['link']} in Telegram, then rename the "
        "parts in kit.json")
    return manifest


# ---------------------------------------------------------------- fetch (online)

NPM = "https://registry.npmjs.org/"
MAX_TARBALL = 40 * 1024 * 1024


def fetch_library(name: str, to: str | None = None, version: str = "latest") -> dict:
    """Download one icon library's npm package and keep only its SVG folder and licence. Online."""
    libs = libraries()
    if name not in libs or name == "builtin":
        raise KitError(f"fetch one of {', '.join(k for k in libs if k != 'builtin')}")
    lib = libs[name]
    if not re.fullmatch(r"latest|\d+\.\d+\.\d+", version):
        raise KitError("--version is latest or X.Y.Z")
    pkg = lib["npm"].replace("/", "%2F") if lib["npm"].startswith("@") else lib["npm"]
    with urllib.request.urlopen(f"{NPM}{pkg}/{version}", timeout=60) as resp:     # noqa: S310
        meta = json.loads(resp.read(2 * 1024 * 1024).decode("utf-8"))
    tarball = meta.get("dist", {}).get("tarball", "")
    if not tarball.startswith(NPM):
        raise KitError("the registry answered an unexpected tarball address")
    with urllib.request.urlopen(tarball, timeout=120) as resp:     # noqa: S310
        blob = resp.read(MAX_TARBALL + 1)
    if len(blob) > MAX_TARBALL:
        raise KitError("the package is larger than expected")
    folder = to or library_dir(name, None)
    os.makedirs(folder, exist_ok=True)
    prefix = f"package/{lib['folder'].strip('/')}/"
    count = 0
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            base = os.path.basename(member.name)
            if member.name.startswith(prefix) and "/" not in member.name[len(prefix):] \
                    and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}\.svg", base) and member.size < 64 * 1024:
                target = os.path.join(folder, base)
            elif member.name in ("package/LICENSE", "package/LICENSE.md", "package/license"):
                target = os.path.join(folder, "LICENSE")
            elif member.name[len("package/"):] in lib.get("extra", {}) and member.size < 8 * 1024 * 1024:
                target = os.path.join(folder, os.path.basename(lib["extra"][member.name[len("package/"):]]))
            else:
                continue
            fh = tar.extractfile(member)
            with open(target, "wb") as out:
                out.write(fh.read())
            count += base.endswith(".svg")
    info = {"library": name, "package": lib["npm"], "version": meta.get("version"), "license": meta.get("license"),
            "svg_files": count, "fetched": dt.date.today().isoformat()}
    _write_json(os.path.join(folder, "library.json"), info)
    return info


# ---------------------------------------------------------------- CLI

def _live_token(env_name: str) -> str | None:
    token = os.environ.get(env_name)
    return token if os.environ.get("TELEGRAM_LIVE") == "1" and token else None


def _load_layout(path: str) -> dict:
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def with_kits(items: list[str], layout: dict, kit: Kit) -> dict[str, Kit] | None:
    """`--with NAME=PATH`: the other kits a layout's blocks and bars name (a brand screen with bars from the ui kit).
    The `--kit` one answers to the layout's own "kit" name. None without --with: every block uses `--kit`."""
    if not items:
        return None
    kits: dict[str, Kit] = {}
    for item in items:
        name, _, path = item.partition("=")
        if not name or not path:
            raise KitError("--with is NAME=PATH")
        kits[name] = load_kit(path)
    if layout.get("kit") and layout["kit"] not in kits:
        kits[layout["kit"]] = kit
    return kits


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="emoji_kit.py", description=__doc__.split("\n\n")[0],
                                 epilog="Exit codes: 0 ok, 1 a rule or Telegram refused, 2 usage, 4 live mode not "
                                        f"enabled, {EXIT_UNKNOWN} outcome unknown (run publish again: it resumes).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("glyphs", help="glyph names, their fallback emoji and which libraries have them")
    g.add_argument("--library", default=None)
    g.add_argument("--json", action="store_true")

    f = sub.add_parser("fetch", help="online: an icon library's SVG files and licence from npm")
    f.add_argument("library")
    f.add_argument("--to")
    f.add_argument("--version", default="latest")

    c = sub.add_parser("compare", help="compare.png and compare.html: libraries x plates on light and dark")
    c.add_argument("--libraries", default="builtin")
    c.add_argument("--plates", default="black,white")
    c.add_argument("--glyphs")
    c.add_argument("--icons-root", default="icon-libraries")
    c.add_argument("--out", default="compare")

    m = sub.add_parser("make", help="draw a kit: tiles, kit.json, sheet.html; offline")
    m.add_argument("--out", default="kit")
    m.add_argument("--preset", default="starter", choices=list(PRESETS))
    m.add_argument("--library", default="builtin")
    m.add_argument("--icons-dir")
    m.add_argument("--svg", action="append", help="an SVG file or folder of your own glyphs (repeatable)")
    m.add_argument("--glyphs", help="comma-separated names instead of the preset's")
    m.add_argument("--collection", help="brand logos: comma-separated collections (" +
                   ", ".join(brands()["collections"]) + ") or all; needs `fetch simple-icons`")
    m.add_argument("--plate", help="comma-separated: " + ", ".join(PLATES) + " (default black; brand for logos)")
    m.add_argument("--title", default=DEFAULT_TITLE)
    m.add_argument("--seam", default="balanced", help="how the tiles meet the rows' overlap: " + ", ".join(SEAMS)
                   + " or a share of an emoji")
    m.add_argument("--glyph-size", type=float, default=0.54)
    m.add_argument("--stroke-scale", type=float, default=1.0)
    m.add_argument("--no-inline", action="store_true")
    m.add_argument("--picker-columns", type=int, default=PICKER_COLUMNS,
                   help="order each set so 2x2 icons show whole in a picker this many emoji wide (0: keep order)")
    m.add_argument("--no-animated", action="store_true")
    m.add_argument("--json", action="store_true")

    k = sub.add_parser("check", help="every rule a kit folder breaks")
    k.add_argument("path")
    k.add_argument("--json", action="store_true")

    p = sub.add_parser("preview", help="preview.html: a layout as Desktop, Android, iOS and the web draw it")
    p.add_argument("layout")
    p.add_argument("--kit", required=True)
    p.add_argument("--ids")
    p.add_argument("--out")
    p.add_argument("--with", dest="with_", action="append", default=[], metavar="NAME=PATH",
                    help="another kit the layout's blocks or bars name, e.g. ui=kits/ui (repeatable)")

    st = sub.add_parser("stage", help="a bot-ui gallery project of layouts for the Studio, with placeholder ids")
    st.add_argument("layouts", nargs="+", help="layout files (tg-emoji-layout/v1)")
    st.add_argument("--kit", action="append", required=True, help="NAME=PATH of a made kit (repeatable)")
    st.add_argument("--root", required=True, help="folder that gets bot-ui/ (outside this repository)")
    st.add_argument("--title", default="Emoji kit gallery")

    sg = sub.add_parser("suggest", help="kit parts for an existing screen's text or a bot-ui project; drafts")
    sg.add_argument("source", help="a text/HTML file, - for stdin, or a bot-ui project folder")
    sg.add_argument("--locale")
    sg.add_argument("--out", help="write one draft layout per screen with findings here")
    sg.add_argument("--json", action="store_true")

    o = sub.add_parser("compose", help="sendMessage text and entities (or HTML) from the published ids; offline")
    o.add_argument("layout")
    o.add_argument("--kit", required=True)
    o.add_argument("--ids")
    o.add_argument("--with", dest="with_", action="append", default=[], metavar="NAME=PATH",
                    help="another kit the layout's blocks or bars name, e.g. ui=kits/ui (repeatable)")
    o.add_argument("--html", action="store_true")
    o.add_argument("--rich", action="store_true", help="Rich HTML for sendRichMessage")
    o.add_argument("--max-emoji", type=int, default=DEFAULT_MAX_EMOJI)

    u = sub.add_parser("publish", help="live: create the kit's sets with your bot; ids go to <kit>/ids.json")
    u.add_argument("path")
    u.add_argument("--owner", type=int, required=True)
    u.add_argument("--token-env", default="TELEGRAM_TEST_BOT_TOKEN")
    u.add_argument("--dry-run", action="store_true")
    u.add_argument("--bot-username")

    s = sub.add_parser("send", help="live: send a composed layout and check every custom emoji came back")
    s.add_argument("layout")
    s.add_argument("--kit", required=True)
    s.add_argument("--ids")
    s.add_argument("--with", dest="with_", action="append", default=[], metavar="NAME=PATH",
                    help="another kit the layout's blocks or bars name, e.g. ui=kits/ui (repeatable)")
    s.add_argument("--chat", type=int, required=True)
    s.add_argument("--token-env", default="TELEGRAM_TEST_BOT_TOKEN")
    s.add_argument("--max-emoji", type=int, default=DEFAULT_MAX_EMOJI)

    a = sub.add_parser("adopt", help="live, read-only: someone's public set as a kit (ids and emoji; no files)")
    a.add_argument("set")
    a.add_argument("--out", required=True)
    a.add_argument("--groups", default="icons:2x2", help="e.g. pieces:10,icons:2x2")
    a.add_argument("--token-env", default="TELEGRAM_TEST_BOT_TOKEN")

    args = ap.parse_args(argv)
    try:
        if args.cmd == "glyphs":
            base = builtin_glyphs()
            libs = libraries()
            rows = []
            for name, gl in base.items():
                have = [lib for lib, meta in libs.items() if lib == "builtin" or name in meta.get("names", {})]
                if args.library and args.library not in have:
                    continue
                rows.append({"name": name, "emoji": gl["emoji"], "slots": gl.get("slots", []), "libraries": have})
            text = "\n".join(f"{r['name']:<12} {r['emoji']}  {', '.join(r['libraries'])}" for r in rows)
            text += "\n\nlibraries: " + "; ".join(f"{k} ({v.get('license')}): {v.get('look')}" for k, v in libs.items())
            print(json.dumps({"glyphs": rows, "libraries": libs}, ensure_ascii=False, indent=2) if args.json else text)
            return 0
        if args.cmd == "fetch":
            print(json.dumps(fetch_library(args.library, args.to, args.version), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "compare":
            res = compare_sheet(args.out, libs=[v.strip() for v in args.libraries.split(",") if v.strip()],
                                plates=[v.strip() for v in args.plates.split(",") if v.strip()],
                                glyphs=args.glyphs.split(",") if args.glyphs else None, icons_root=args.icons_root)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "make":
            manifest = make_kit(args.out, preset=args.preset, library=args.library, icons_dir=args.icons_dir,
                                svg=args.svg, glyphs=args.glyphs.split(",") if args.glyphs else None,
                                plates=[v.strip() for v in args.plate.split(",") if v.strip()] if args.plate else None,
                                collections=[v.strip() for v in args.collection.split(",")] if args.collection else None,
                                title=args.title,
                                seam=args.seam, glyph_size=args.glyph_size, stroke_scale=args.stroke_scale,
                                picker_columns=args.picker_columns,
                                inline=False if args.no_inline else None, animated=not args.no_animated)
            problems = check_kit(load_kit(args.out))
            summary = "; ".join(f"{s['key']}: {len(s['tiles'])} emoji{' (text colour)' if s['adaptive'] else ''}"
                                for s in manifest["sets"])
            text = (f"{summary} in {args.out}; look at {os.path.join(args.out, 'sheet.html')}\n"
                    + ("\n".join(f"  {p['code']} {p.get('tile', '')} {p.get('detail', '')}" for p in problems)
                       or "  every tile meets Telegram's rules"))
            print(json.dumps({"manifest": manifest, "problems": problems}, ensure_ascii=False, indent=2)
                  if args.json else text)
            return 1 if problems else 0
        if args.cmd == "check":
            problems = check_kit(load_kit(args.path))
            print(json.dumps({"problems": problems, "ok": not problems}, ensure_ascii=False, indent=2) if args.json
                  else "\n".join(f"{p['code']} {p.get('tile', '')} {p.get('detail', '')}" for p in problems) or "ok")
            return 1 if problems else 0
        if args.cmd == "preview":
            kit = load_kit(args.kit, args.ids)
            layout = _load_layout(args.layout)
            lines = layout_lines(layout, kit, os.path.dirname(os.path.abspath(args.layout)),
                                 kits=with_kits(args.with_, layout, kit))
            out = args.out or os.path.splitext(args.layout)[0] + ".preview.html"
            write_preview(out, lines, title=layout.get("title", "Emoji kit screen"))
            print(f"{count_tiles(lines)} custom emoji; open {out}")
            return 0
        if args.cmd == "suggest":
            if os.path.isdir(args.source):
                results = suggest_project(args.source, args.locale)
            else:
                if args.source == "-":
                    if hasattr(sys.stdin, "reconfigure"):
                        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
                    body = sys.stdin.read()
                else:
                    with open(args.source, encoding="utf-8-sig") as fh:
                        body = fh.read()
                results = [suggest(body, screen=os.path.splitext(os.path.basename(args.source))[0]
                                   if args.source != "-" else "message")]
            if args.out:
                os.makedirs(args.out, exist_ok=True)
                for r in results:
                    if any(f["block"] for f in r["findings"]):
                        slug = re.sub(r"[^a-z0-9_.-]+", "_", (r["screen"] or "message").lower())
                        _write_json(os.path.join(args.out, f"{slug}.json"), {**r["draft"], "title": r.get("title") or
                                                                              r["draft"]["title"]})
            if args.json:
                print(json.dumps(results, ensure_ascii=False, indent=2))
            else:
                for r in results:
                    print(f"{r['screen'] or 'message'}: {len(r['findings'])} suggestion(s)"
                          + (f", kits {', '.join(r['kits'])}" if r["kits"] else ""))
                    for f in r["findings"]:
                        print(f"  line {', '.join(map(str, f['lines']))}: {f['kind']} ({f['kit'] or 'no kit'}) - {f['why']}")
                    for kit_name, icons in r.get("needs", {}).items():
                        print(f"  {kit_name} must hold: {', '.join(icons)}")
                    for note in r["notes"]:
                        print(f"  note: {note}")
                if args.out:
                    print(f"drafts in {args.out}: stage them with kit stage to look in the Studio")
            return 0
        if args.cmd == "stage":
            kits = {}
            for item in args.kit:
                name, _, path = item.partition("=")
                if not path:
                    raise KitError("--kit is NAME=PATH")
                kits[name] = path
            result = stage(args.root, kits, args.layouts, title=args.title)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "compose":
            kit = load_kit(args.kit, args.ids)
            layout = _load_layout(args.layout)
            lines = layout_lines(layout, kit, os.path.dirname(os.path.abspath(args.layout)),
                                 kits=with_kits(args.with_, layout, kit))
            if args.rich:
                print(bind_rich_buttons(compose_rich(lines, max_emoji=args.max_emoji), layout.get("buttons")))
            elif args.html:
                print(compose_html(lines, max_emoji=args.max_emoji))
            else:
                print(json.dumps(compose(lines, max_emoji=args.max_emoji), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "publish":
            kit = load_kit(args.path)
            token = _live_token(args.token_env)
            if args.dry_run:
                username = args.bot_username
                if token:
                    username = em.Bot(token).call("getMe", {})["username"]
                if not username:
                    raise KitError("--dry-run needs live mode or --bot-username to name the sets")
                problems = check_kit(kit)
                print(json.dumps({"plan": plan_publish(kit, username), "problems": problems}, ensure_ascii=False,
                                 indent=2))
                return 1 if problems else 0
            if not token:
                print(f"publish is live: set TELEGRAM_LIVE=1 and the bot token in {args.token_env}", file=sys.stderr)
                return 4
            result = publish(em.Bot(token), kit, owner=args.owner)
            _write_json(os.path.join(args.path, "ids.json"), result)
            print(json.dumps({k: {"name": v["name"], "link": v["link"], "emoji": len(v["ids"])}
                              for k, v in result["sets"].items()}, ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "send":
            token = _live_token(args.token_env)
            if not token:
                print(f"send is live: set TELEGRAM_LIVE=1 and the bot token in {args.token_env}", file=sys.stderr)
                return 4
            kit = load_kit(args.kit, args.ids)
            layout = _load_layout(args.layout)
            kits = with_kits(args.with_, layout, kit)
            lines = layout_lines(layout, kit, os.path.dirname(os.path.abspath(args.layout)), kits=kits)
            markup = inline_keyboard(layout, kits or {layout.get("kit"): kit})
            if layout.get("format") == "rich.html":
                params = {"chat_id": args.chat, "rich_message": {
                    "html": bind_rich_buttons(compose_rich(lines, max_emoji=args.max_emoji), layout.get("buttons"))}}
                if markup:
                    params["reply_markup"] = markup
                sent = em.Bot(token).call("sendRichMessage", params)
                print(json.dumps({"message_id": sent.get("message_id"), "rich": True,
                                  "custom_emoji": count_tiles(lines)}, indent=2))
                return 0
            result = send(em.Bot(token), lines, args.chat, max_emoji=args.max_emoji, reply_markup=markup)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if not result["delivered"]:
                print("NOT DONE: custom emoji came back stripped. The bot's owner needs Telegram Premium (private "
                      "chats, groups) or the bot Fragment usernames (any chat).", file=sys.stderr)
                return 1
            return 0
        if args.cmd == "adopt":
            token = _live_token(args.token_env)
            if not token:
                print(f"adopt is live: set TELEGRAM_LIVE=1 and the bot token in {args.token_env}", file=sys.stderr)
                return 4
            adopt(em.Bot(token), args.set, args.out, args.groups)
            return 0
    except em.OutcomeUnknown as err:
        print(f"outcome unknown: {err}. Run the same command again: publish reads the sets back and resumes.",
              file=sys.stderr)
        return EXIT_UNKNOWN
    except (KitError, em.MosaicError, em.TelegramError, OSError, ValueError, KeyError, TypeError,
            tarfile.TarError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
