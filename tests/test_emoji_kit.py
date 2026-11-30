"""emoji_kit.py and emoji_kit_draw.py: the rasterizer and SVG subset, bar piece arithmetic, seam-cut icon tiles, kit
manifests split into sets, layouts composed into UTF-16 entities and HTML, the client preview, publish and adopt
against a fake Bot API, the npm fetch filter, and (when ffmpeg is installed) an animated icon cut by emoji_mosaic."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

import _paths
import emoji_kit as ek
import emoji_kit_draw as draw
import emoji_mosaic as em

CLI = os.path.join(_paths.ROOT, "scripts", "emoji_kit.py")
TGUI = os.path.join(_paths.ROOT, "scripts", "tgui.py")
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def alpha_at(png: bytes, x: int, y: int) -> int:
    w, _, rgba = draw.decode_png_rgba(png)
    return rgba[(y * w + x) * 4 + 3]


def pixel(png: bytes, x: int, y: int) -> tuple:
    w, _, rgba = draw.decode_png_rgba(png)
    k = (y * w + x) * 4
    return tuple(rgba[k:k + 4])


class Raster(unittest.TestCase):
    def test_fill_cover_of_a_square_is_exact(self):
        cov = draw.fill_cover(20, 20, [[(2, 2), (12, 2), (12, 12), (2, 12)]])
        self.assertAlmostEqual(sum(cov.buf), 100.0, places=3)
        self.assertEqual(cov.buf[5 * 20 + 5], 1.0)
        self.assertEqual(cov.buf[1 * 20 + 1], 0.0)

    def test_nonzero_fill_keeps_a_hole_drawn_the_other_way(self):
        outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
        inner = [(3, 3), (3, 7), (7, 7), (7, 3)]          # opposite winding: a hole
        cov = draw.fill_cover(10, 10, [outer, inner])
        self.assertEqual(cov.buf[5 * 10 + 5], 0.0)
        self.assertEqual(cov.buf[1 * 10 + 1], 1.0)

    def test_stroke_has_round_caps(self):
        cov = draw.stroke_cover(40, 40, [([(10, 20), (30, 20)], False)], 6)
        self.assertEqual(cov.buf[20 * 40 + 20], 1.0)
        self.assertGreater(cov.buf[20 * 40 + 8], 0.5)       # the cap reaches 3 px past the end
        self.assertEqual(cov.buf[20 * 40 + 4], 0.0)

    def test_png_round_trip(self):
        cv = draw.Canvas(7, 5)
        cv.paint(draw.round_rect_cover(7, 5, 0, 0, 7, 5, 0), draw.hex_color("#155DFC"))
        w, h, rgba = draw.decode_png_rgba(cv.png())
        self.assertEqual((w, h), (7, 5))
        self.assertEqual(tuple(rgba[:4]), (0x15, 0x5D, 0xFC, 255))

    def test_path_commands_and_arcs(self):
        subs = draw.parse_path("M2 2h4v4H2zM10 10a2 2 0 1 0 4 0a2 2 0 1 0-4 0")
        self.assertEqual(len(subs), 2)
        self.assertTrue(subs[0][1])
        xs = [p[0] for p in subs[1][0]]
        self.assertAlmostEqual(min(xs), 10, delta=0.01)
        self.assertAlmostEqual(max(xs), 14, delta=0.01)
        # compact arc flags, as minifiers write them
        self.assertEqual(draw.parse_path("M0 0a5 5 0 015 5")[0][0][-1], (5.0, 5.0))

    def test_svg_documents_and_fragments(self):
        doc = """<!-- @license ISC --><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2"><path stroke="none" d="M0 0h24v24H0z" fill="none"/>
          <circle cx="12" cy="12" r="9"/><rect x="2" y="2" width="4" height="4" rx="1" fill="#E7000B"/></svg>"""
        view, shapes = draw.parse_svg(doc)
        self.assertEqual(view, (0.0, 0.0, 24.0, 24.0))
        self.assertEqual([(s.stroke, s.fill) for s in shapes], [(None, None), ("ink", None), ("ink", "#E7000B")])
        view, shapes = draw.parse_svg("<path d='M5 8l4 4'/>")
        self.assertEqual(shapes[0].width, 2.0)
        with self.assertRaises(Exception):
            draw.parse_svg("<!DOCTYPE x [<!ENTITY a 'b'>]><svg viewBox='0 0 0 0'/>")

    def test_every_builtin_glyph_parses(self):
        for name, g in ek.builtin_glyphs().items():
            view, shapes = draw.parse_svg(g["svg"])
            self.assertTrue(shapes, name)
            self.assertTrue(em.looks_like_emoji(g["emoji"]), name)


class Bars(unittest.TestCase):
    def test_value_bar_length_in_quarters(self):
        self.assertEqual(ek.value_pieces(1500, 2000, 6), ["start", "mid", "mid", "mid", "end2"])  # 18 quarters
        self.assertEqual(ek.value_pieces(2000, 2000, 6), ["start"] + ["mid"] * 4 + ["end4"])
        self.assertEqual(ek.value_pieces(1, 2000, 6), ["solo1"])         # never vanishes above zero
        self.assertEqual(ek.value_pieces(0, 2000, 6), [])
        self.assertEqual(ek.value_pieces(5000, 2000, 2), ["start", "end4"])

    def test_progress_bar_states(self):
        self.assertEqual(ek.progress_pieces(0, 4), ["start.empty", "mid.empty", "mid.empty", "end.empty"])
        self.assertEqual(ek.progress_pieces(1, 4), ["start.full", "mid.full", "mid.full", "end.q4"])
        self.assertEqual(ek.progress_pieces(0.5, 4), ["start.full", "mid.q4", "mid.empty", "end.empty"])
        self.assertEqual(ek.progress_pieces(0.62, 8), ["start.full"] + ["mid.full"] * 3 + ["mid.q4", "mid.empty",
                                                                                          "mid.empty", "end.empty"])
        with self.assertRaises(ek.KitError):
            ek.progress_pieces(0.5, 1)
        for pieces in (ek.progress_pieces(f / 20, 5) for f in range(21)):
            self.assertTrue(set(pieces) <= set(ek.BAR_PIECES["progress"]))

    def test_segments(self):
        self.assertEqual(ek.segment_pieces(0.5, 5), ["on", "on", "half", "off", "off"])
        self.assertEqual(len(ek.segment_pieces(0.99, 5)), 5)

    def test_pieces_join_without_a_seam(self):
        mid = ek.bar_piece("value", "mid", "blue")
        start = ek.bar_piece("value", "start", "blue")
        for x in (0, 99):
            self.assertEqual(alpha_at(mid, x, 50), 255)
        self.assertEqual(alpha_at(start, 99, 50), 255)
        self.assertEqual(alpha_at(start, 2, 50), 0)                     # the left cap starts after the pad
        self.assertEqual(alpha_at(mid, 50, 20), 0)                      # the band is centred, 40 px tall

    def test_progress_track_is_translucent_and_adaptive_is_white(self):
        empty = ek.bar_piece("progress", "mid.empty", "blue")
        self.assertTrue(0 < alpha_at(empty, 50, 50) < 255)
        full = ek.bar_piece("progress", "mid.full", "adaptive")
        self.assertEqual(pixel(full, 50, 50), (255, 255, 255, 255))

    def test_fallbacks_read_as_a_bar(self):
        self.assertEqual(ek.piece_emoji("progress", "mid.full", "blue"), "\U0001f7e6")
        self.assertEqual(ek.piece_emoji("progress", "mid.empty", "blue"), "⬜")
        self.assertEqual(ek.piece_emoji("divider", "rule", "adaptive"), "➖")
        for style, pieces in ek.BAR_PIECES.items():
            for piece in pieces:
                self.assertTrue(em.looks_like_emoji(ek.piece_emoji(style, piece, "green")))


class Icons(unittest.TestCase):
    def glyph(self, name="terminal"):
        found, missing = ek.load_glyphs("builtin", only=[name])
        self.assertFalse(missing)
        return found[name]

    def test_bottom_tiles_start_one_overlap_higher(self):
        art = ek.render_icon(self.glyph(), ek.plate_of("black"), 2, seam=0.11)
        self.assertEqual((art.w, art.h), (200, 189))
        tiles = ek.cut_icon(art, 2, 0.11)
        self.assertEqual(len(tiles), 4)
        self.assertTrue(all(em.image_size(t) == ("png", 100, 100) for t in tiles))
        art_png = art.png()
        self.assertEqual(pixel(tiles[2], 50, 0), pixel(art_png, 50, 89))   # BL's first row is art row 100 - 11

    def test_a_negative_seam_skips_the_rows_a_gap_hides(self):
        art = ek.render_icon(self.glyph(), ek.plate_of("white"), 2, seam=-0.05)
        self.assertEqual(art.h, 205)
        self.assertEqual(ek.parse_seam("web"), -0.05)
        self.assertEqual(ek.parse_seam("0.2"), 0.2)
        with self.assertRaises(ek.KitError):
            ek.parse_seam("0.9")

    def test_plates(self):
        black = ek.render_icon(self.glyph("info"), ek.plate_of("black"), 1).png()
        self.assertEqual(alpha_at(black, 0, 0), 0)                          # rounded, inset corner
        self.assertEqual(pixel(black, 50, 8)[:3], (0x0F, 0x17, 0x2A))       # the plate under the glyph's top
        with self.assertRaises(ek.KitError):
            ek.plate_of("pink")

    def test_unknown_library_and_missing_folder(self):
        with self.assertRaises(ek.KitError):
            ek.load_glyphs("nope")
        with self.assertRaises(ek.KitError):
            ek.load_glyphs("lucide", icons_dir=os.path.join(tempfile.gettempdir(), "no-such-icons"))

    def test_library_names_point_at_files_named_like_the_package(self):
        libs = ek.libraries()
        for name, lib in libs.items():
            if name == "builtin":
                continue
            self.assertTrue(set(lib["names"]) <= set(ek.builtin_glyphs()), name)
            self.assertIn(lib["license"], ("MIT", "ISC", "CC0-1.0"))

    def test_own_svg_glyphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "star-badge.svg"), "w", encoding="utf-8") as fh:
                fh.write("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48' fill='none' stroke='black' "
                         "stroke-width='4'><path d='M8 24h32'/></svg>")
            found, _ = ek.load_glyphs("builtin", extra_svg=[tmp], only=["check"])
            self.assertIn("star-badge", found)
            self.assertEqual(found["star-badge"].view, (0.0, 0.0, 48.0, 48.0))


def small_kit(out, glyphs=("terminal", "globe"), plates=("black", "white"), **kw):
    return ek.make_kit(out, preset="starter", glyphs=list(glyphs), plates=list(plates), animated=False,
                       log=lambda _: None, **kw)


class SeamAcrossClients(unittest.TestCase):
    """Clients overlap the two rows of a 2x2 part by different amounts (Android 17-18%, Desktop 7-10%, iOS 5%). The
    cut is exact for 11%; the top tiles end with the junction row repeated, so a smaller overlap stretches the shape
    instead of doubling it, and the glyph stays centred on its plate."""

    def glyph(self, name):
        found, missing = ek.load_glyphs("builtin", only=[name])
        self.assertFalse(missing)
        return found[name]

    def test_the_default_cut_sits_between_the_clients(self):
        self.assertEqual(ek.parse_seam("balanced"), ek.DEFAULT_SEAM)
        self.assertLess(ek.SEAMS["ios"], ek.DEFAULT_SEAM)
        self.assertLess(ek.DEFAULT_SEAM, ek.SEAMS["android"])
        laps = [round(o * 100) - round(ek.DEFAULT_SEAM * 100) for o in ek.CLIENT_OVERLAPS]
        self.assertLessEqual(max(abs(d) for d in laps), 7)                # no client off by more than 7 rows of 200
        self.assertTrue(min(laps) < 0 < max(laps))                         # some hide rows, some repeat one

    def assert_repeats_junction(self, top: bytes, bottom: bytes, lap: int):
        for x in range(0, 100, 7):
            first = pixel(bottom, x, 0)
            for y in range(100 - lap, 100):
                self.assertEqual(pixel(top, x, y), first, (x, y))

    def test_icon_top_rows_repeat_the_junction_row(self):
        lap = round(ek.DEFAULT_SEAM * 100)
        for name in ("settings", "check", "clock"):
            art = ek.render_icon(self.glyph(name), ek.plate_of("black"), 2)
            self.assertEqual(art.h, 200 - lap)
            tl, tr, bl, br = ek.cut_icon(art, 2, ek.DEFAULT_SEAM)
            self.assert_repeats_junction(tl, bl, lap)
            self.assert_repeats_junction(tr, br, lap)
            art_png = art.png()
            self.assertEqual(pixel(bl, 50, 0), pixel(art_png, 50, 100 - lap))  # the bottom row starts at the junction
            self.assertEqual(pixel(tl, 50, 100 - lap - 1), pixel(art_png, 50, 100 - lap - 1))  # art down to it

    def test_digit_top_rows_repeat_the_junction_row(self):
        lap = round(ek.DEFAULT_SEAM * 100)
        for ch in ("8", "3", ":"):
            top, bottom = ek.render_digit(ch, ek.plate_of("black"))
            self.assert_repeats_junction(top, bottom, lap)

    def ink_box(self, art, fill):
        """The glyph's bounding box inside the plate: pixels far from the plate's colour, away from its edge."""
        w, h, px = draw.decode_png_rgba(art.png())
        xs, ys = [], []
        for y in range(20, h - 20):
            for x in range(20, w - 20):
                o = (y * w + x) * 4
                if px[o + 3] > 200 and sum(abs(px[o + k] - fill[k]) for k in range(3)) > 120:
                    xs.append(x)
                    ys.append(y)
        return min(xs), max(xs), min(ys), max(ys), w, h

    def test_glyphs_and_logos_sit_in_the_middle_of_the_plate(self):
        black = ek.plate_of("black")
        for name in ("settings", "check", "clock", "terminal", "plus", "database"):  # horizontal strokes included
            x0, x1, y0, y1, w, h = self.ink_box(ek.render_icon(self.glyph(name), black, 2), (15, 23, 42))
            self.assertLessEqual(abs((x0 + x1) / 2 - w / 2), 1.5, name)
            self.assertLessEqual(abs((y0 + y1) / 2 - h / 2), 1.5, name)

    def test_check_reports_a_glyph_off_centre(self):
        with tempfile.TemporaryDirectory() as tmp:
            small_kit(tmp, glyphs=("check", "globe"), plates=("black",), inline=False, bars=[])
            kit = ek.load_kit(tmp)
            self.assertEqual([p for p in ek.check_kit(kit) if p["code"] == "ICON_OFF_CENTRE"], [])
            s = next(s for s in kit.manifest["sets"] if not s["adaptive"])
            part = next(p for p in s["parts"] if p["kind"] == "icon" and p["name"] == "globe")
            moved = ek.render_icon(self.glyph("globe"), ek.plate_of("black"), 2, dy=10)   # what users saw in Nov 2026
            for i, png in zip(part["tiles"], ek.cut_icon(moved, 2)):
                with open(kit.tile_path(s["key"], i), "wb") as fh:
                    fh.write(png)
            found = [p for p in ek.check_kit(ek.load_kit(tmp)) if p["code"] == "ICON_OFF_CENTRE"]
            self.assertEqual(len(found), 1)
            self.assertIn("globe", found[0]["detail"])
            self.assertIn("+10.0 px", found[0]["detail"])

    def test_digits_share_the_middle_line(self):
        lap = round(ek.DEFAULT_SEAM * 100)
        for ch in ("8", "1", "-"):
            (_, _, top), (_, _, bottom) = (draw.decode_png_rgba(t) for t in ek.render_digit(ch, ek.plate_of("black")))
            ink = [y for y in range(100 - lap) for x in range(20, 80) if top[(y * 100 + x) * 4] > 200] +                   [100 - lap + y for y in range(100) for x in range(20, 80) if bottom[(y * 100 + x) * 4] > 200]
            middle = (200 - lap) / 2
            self.assertLessEqual(abs((min(ink) + max(ink)) / 2 - middle), 2.0, ch)

    def test_a_negative_seam_still_cuts_plainly(self):
        art = ek.render_icon(self.glyph("info"), ek.plate_of("white"), 2, seam=-0.05)
        tiles = ek.cut_icon(art, 2, -0.05)
        self.assertEqual(len(tiles), 4)
        self.assertEqual(pixel(tiles[0], 50, 99), pixel(art.png(), 50, 99))


class Make(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_manifest_sets_and_parts(self):
        m = small_kit(self.tmp)
        self.assertEqual(m["schema"], ek.SCHEMA)
        colour = [s for s in m["sets"] if not s["adaptive"]]
        adaptive = [s for s in m["sets"] if s["adaptive"]]
        self.assertEqual(len(colour), 1)
        self.assertEqual(len(adaptive), 1)
        parts = {(p["kind"], p["name"], p.get("plate")) for s in m["sets"] for p in s["parts"]}
        self.assertIn(("icon", "terminal", "black"), parts)
        self.assertIn(("icon", "globe", "white"), parts)
        self.assertIn(("inline", "globe", None), parts)
        self.assertIn(("bar", "progress/blue", None), parts)
        self.assertIn(("divider", "divider/adaptive", None), parts)
        self.assertEqual(colour[0]["parts"][0]["kind"], "cover")            # the set's icon comes first
        icon = next(p for p in colour[0]["parts"] if p["name"] == "terminal")
        self.assertEqual([colour[0]["tiles"][i]["emoji"] for i in icon["tiles"]],
                         ["\U0001f4bb", ek.SPACER, ek.SPACER, ek.SPACER])
        self.assertEqual(ek.check_kit(ek.load_kit(self.tmp)), [])
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "sheet.html")))

    def test_sets_split_without_splitting_an_icon(self):
        names = list(ek.builtin_glyphs())[:5]
        with mock.patch.object(ek, "MAX_SET", 10):        # 200 in Telegram; small here to keep the test quick
            m = small_kit(self.tmp, glyphs=names, plates=("black",), inline=False, bars=[])
        colour = [s for s in m["sets"] if not s["adaptive"]]
        self.assertEqual([len(s["tiles"]) for s in colour], [9, 8, 4])       # cover + 2 icons, 2 icons, 1 icon
        self.assertEqual([s["title"][-2:] for s in colour], [" 1", " 2", " 3"])
        for s in m["sets"]:
            self.assertLessEqual(len(s["tiles"]), 10)
            for p in s["parts"]:
                self.assertTrue(all(0 <= i < len(s["tiles"]) for i in p.get("tiles", [])))

    def test_rerun_replaces_its_own_tiles_only(self):
        small_kit(self.tmp)
        keep = os.path.join(self.tmp, "tiles", "notes.txt")
        with open(keep, "w") as fh:
            fh.write("mine")
        small_kit(self.tmp, glyphs=("check",), plates=("blue",))
        self.assertTrue(os.path.isfile(keep))
        self.assertEqual(ek.check_kit(ek.load_kit(self.tmp)), [])

    def test_check_finds_a_broken_tile(self):
        small_kit(self.tmp)
        with open(os.path.join(self.tmp, "tiles", "s1", "001.png"), "wb") as fh:
            fh.write(b"not a png" * 10)
        codes = [p["code"] for p in ek.check_kit(ek.load_kit(self.tmp))]
        self.assertIn("NOT_100X100", codes)


def layout(*blocks):
    return {"schema": ek.LAYOUT_SCHEMA, "blocks": list(blocks)}


def with_ids(kit_dir):
    kit = ek.load_kit(kit_dir)
    ids = {"schema": ek.IDS_SCHEMA, "sets": {}}
    n = 0
    for s in kit.manifest["sets"]:
        ids["sets"][s["key"]] = {"name": f"kit_{s['key']}", "ids": [str(5000000000 + n + i) for i in range(len(s["tiles"]))]}
        n += 1000
    with open(os.path.join(kit_dir, "ids.json"), "w", encoding="utf-8") as fh:
        json.dump(ids, fh)
    return ek.load_kit(kit_dir)


class Compose(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        small_kit(cls.tmp)
        cls.kit = with_ids(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_item_spans_two_lines(self):
        lines = ek.layout_lines(layout({"type": "item", "icon": "terminal", "plate": "black", "title": "PR: 5 files",
                                        "bar": {"style": "value", "color": "blue", "value": 3, "max": 4, "width": 4},
                                        "subtitle": "~1 500"}), self.kit)
        self.assertEqual(len(lines), 2)
        self.assertEqual(ek.count_tiles(lines[:1]), 2)
        self.assertEqual(ek.count_tiles(lines[1:]), 2 + 3)                   # BL, BR and a 3-emoji value bar
        out = ek.compose(lines)
        self.assertTrue(out["text"].startswith("\U0001f4bb" + ek.SPACER + " PR: 5 files\n"))
        emoji = [e for e in out["entities"] if e["type"] == "custom_emoji"]
        self.assertEqual(len(emoji), 7)
        # UTF-16 offsets: 💻 is 2 units, ▫️ is 2 (U+25AB U+FE0F)
        self.assertEqual([e["offset"] for e in emoji[:2]], [0, 2])
        self.assertEqual(emoji[0]["length"], 2)
        units = out["text"].encode("utf-16-le")
        for e in emoji:
            piece = units[e["offset"] * 2:(e["offset"] + e["length"]) * 2].decode("utf-16-le")
            self.assertIn(piece, (ek.SPACER, "\U0001f4bb", "\U0001f7e6"))

    def test_an_item_without_a_second_line_ends_with_its_tiles(self):
        lines = ek.layout_lines(layout({"type": "item", "icon": "globe", "plate": "white", "title": "Alone"}),
                                self.kit)
        self.assertEqual(len(lines[1]), 2)
        self.assertTrue(all(isinstance(r, ek.Tile) for r in lines[1]))

    def test_styles_links_and_html(self):
        lines = ek.layout_lines(layout(
            {"type": "item", "icon": "globe", "plate": "white", "title": "Via <browser>", "url": "https://example.com",
             "subtitle": "or the app"},
            {"type": "text", "text": "Plan & credits", "italic": True},
            {"type": "inline", "icon": "terminal", "text": "Paused", "bold": True}), self.kit)
        out = ek.compose(lines)
        kinds = [e["type"] for e in out["entities"]]
        self.assertIn("text_link", kinds)
        self.assertIn("italic", kinds)
        self.assertIn("bold", kinds)
        h = ek.compose_html(lines)
        self.assertIn('<a href="https://example.com">Via &lt;browser&gt;</a>', h)
        self.assertIn("<i>Plan &amp; credits</i>", h)
        self.assertEqual(h.count("<tg-emoji emoji-id="), ek.count_tiles(lines))
        self.assertIn("\n\n", out["text"])                                   # blocks are set apart by a blank line
        with self.assertRaises(ek.KitError):
            ek.compose(ek.layout_lines(layout({"type": "item", "icon": "globe", "plate": "white", "title": "x",
                                               "url": "javascript:alert(1)"}), self.kit))

    def test_needs_ids_and_respects_the_emoji_cap(self):
        bare = ek.load_kit(self.tmp, ids_path=os.path.join(self.tmp, "missing.json"))
        lines = ek.layout_lines(layout({"type": "divider", "width": 3}), bare)
        with self.assertRaises(ek.KitError):
            ek.compose(lines)
        many = ek.layout_lines(layout(*[{"type": "bar", "style": "progress", "color": "blue", "value": 0.5,
                                         "width": 10, "gap": False}] * 11), self.kit)
        with self.assertRaises(ek.KitError):
            ek.compose(many)
        self.assertEqual(len(ek.compose(many, max_emoji=200)["entities"]), 110)

    def test_ambiguous_or_unknown_icon(self):
        with self.assertRaises(ek.KitError):
            ek.layout_lines(layout({"type": "item", "icon": "terminal", "title": "x"}), self.kit)   # two plates
        with self.assertRaises(ek.KitError):
            ek.layout_lines(layout({"type": "item", "icon": "rocket", "plate": "black", "title": "x"}), self.kit)

    def test_fallback_text_and_preview(self):
        lines = ek.layout_lines(layout({"type": "bar", "style": "progress", "color": "blue", "value": 0.5, "width": 4,
                                        "label": "50%"}), self.kit)
        self.assertEqual(ek.fallback_text(lines), "\U0001f7e6\U0001f7e6⬜⬜ 50%")
        path = os.path.join(self.tmp, "p.html")
        ek.write_preview(path, lines)
        with open(path, encoding="utf-8") as fh:
            page = fh.read()
        for client in ek.CLIENTS.values():
            self.assertIn(client["label"], page)
        self.assertIn("tiles/", page)

    def test_raw_line_and_mosaic_blocks(self):
        lines = ek.layout_lines(layout({"type": "line", "runs": [{"part": "divider/adaptive", "piece": "rule"},
                                                                 {"text": " end"}]}), self.kit)
        self.assertEqual(ek.count_tiles(lines), 1)
        mosaic = os.path.join(self.tmp, "m")
        os.makedirs(os.path.join(mosaic, "tiles"))
        names = em.tile_names(2, 1, "png")
        for name in names:
            with open(os.path.join(mosaic, *name.split("/")), "wb") as fh:
                fh.write(ek.bar_piece("value", "mid", "blue"))
        with open(os.path.join(mosaic, "mosaic.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": em.SCHEMA, "format": "static", "grid": {"cols": 2, "rows": 1}, "tiles": names}, fh)
        with open(os.path.join(self.tmp, "m-ids.json"), "w", encoding="utf-8") as fh:
            json.dump({"ids": ["1", "2"]}, fh)
        lines = ek.layout_lines(layout({"type": "mosaic", "path": "m", "ids": "m-ids.json"}), self.kit, self.tmp)
        self.assertEqual([t.id for t in lines[0]], ["1", "2"])


class FakeBot:
    def __init__(self, *, strip=False, thumb_fails=0):
        self.calls, self.sets, self.strip, self.n, self.params = [], {}, strip, 0, []
        self.thumb_fails = thumb_fails

    def call(self, method, params, files=None):
        self.calls.append(method)
        self.params.append((method, params))
        if method == "getMe":
            return {"id": 1, "is_bot": True, "username": "KitMakerBot"}
        if method == "setCustomEmojiStickerSetThumbnail":
            if self.thumb_fails:
                self.thumb_fails -= 1
                raise em.TelegramError(method, 400, "Bad Request: STICKER_THUMB_INVALID")
            return True
        if method == "getStickerSet":
            if params["name"] not in self.sets:
                raise em.TelegramError(method, 400, "Bad Request: STICKERSET_INVALID")
            s = self.sets[params["name"]]
            return {"name": params["name"], "title": "Theirs", "sticker_type": "custom_emoji",
                    "stickers": [{"custom_emoji_id": i, "file_id": f"f{i}", "emoji": "⬜",
                                  "needs_repainting": s["repaint"]} for i in s["ids"]]}
        if method == "uploadStickerFile":
            self.n += 1
            return {"file_id": f"file{self.n}"}
        if method == "createNewStickerSet":
            self.n += 1
            self.sets[params["name"]] = {"repaint": bool(params.get("needs_repainting")),
                                         "ids": [f"7{self.n:03d}{i:05d}" for i in range(len(params["stickers"]))]}
            return True
        if method == "addStickerToSet":
            s = self.sets[params["name"]]
            s["ids"].append(f"8{len(s['ids']):08d}{params['name'][-4:]}")
            return True
        if method == "sendMessage":
            return {"message_id": 9, "entities": [] if self.strip else params["entities"]}
        raise AssertionError(method)


class Live(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_publish_creates_each_set_and_repaints_the_adaptive_one(self):
        names = list(ek.builtin_glyphs())[:4]
        with mock.patch.object(ek, "MAX_SET", 60), mock.patch.object(em, "MAX_INITIAL", 20):
            small_kit(self.tmp, glyphs=names, plates=("black",))      # several sets, some filled one by one
        kit = ek.load_kit(self.tmp)
        bot = FakeBot()
        result = ek.publish(bot, kit, owner=42, log=lambda _: None)
        creates = [p for m, p in bot.params if m == "createNewStickerSet"]
        self.assertEqual(len(creates), len(kit.manifest["sets"]))
        for create, s in zip(creates, kit.manifest["sets"]):
            self.assertEqual(bool(create.get("needs_repainting")), s["adaptive"])
            self.assertTrue(create["name"].endswith("_by_kitmakerbot"))
            self.assertLessEqual(len(create["stickers"]), em.MAX_INITIAL)
        for s in kit.manifest["sets"]:
            self.assertEqual(len(result["sets"][s["key"]]["ids"]), len(s["tiles"]))
        self.assertIn("setCustomEmojiStickerSetThumbnail", bot.calls)
        again = ek.publish(bot, kit, owner=42, log=lambda _: None)            # resumes, creates nothing new
        self.assertEqual(sum(1 for m in bot.calls if m == "createNewStickerSet"), len(creates))
        self.assertEqual(again["sets"], result["sets"])
        plan = ek.plan_publish(kit, "KitMakerBot")
        self.assertEqual([p["set"] for p in plan], [v["name"] for v in result["sets"].values()])

    def test_a_refused_icon_is_tried_again_once(self):
        bot, lines = FakeBot(thumb_fails=1), []
        with mock.patch.object(em.time, "sleep") as nap:
            self.assertTrue(em.set_icon(bot, "kit_x_by_kitmakerbot", "5", lines.append))
        self.assertEqual(bot.calls.count("setCustomEmojiStickerSetThumbnail"), 2)
        nap.assert_called_once()
        self.assertEqual(lines, [])
        bot = FakeBot(thumb_fails=2)
        with mock.patch.object(em.time, "sleep"):
            self.assertFalse(em.set_icon(bot, "kit_x_by_kitmakerbot", "5", lines.append))
        self.assertIn("icon wasn't set", lines[0])

    def test_send_says_when_entities_were_stripped(self):
        small_kit(self.tmp)
        kit = with_ids(self.tmp)
        lines = ek.layout_lines(layout({"type": "divider", "width": 4}), kit)
        self.assertTrue(ek.send(FakeBot(), lines, 42)["delivered"])
        self.assertFalse(ek.send(FakeBot(strip=True), lines, 42)["delivered"])

    def test_adopt_groups_someone_elses_set(self):
        bot = FakeBot()
        bot.sets["neuro_by_other_bot"] = {"repaint": False, "ids": [str(100 + i) for i in range(18)]}
        m = ek.adopt(bot, "neuro_by_other_bot", self.tmp, "pieces:10,icons:2x2", log=lambda _: None)
        self.assertNotIn("getFile", bot.calls)                                  # the art is never downloaded
        parts = m["sets"][0]["parts"]
        self.assertEqual([p["name"] for p in parts][:2], ["pieces-01", "pieces-02"])
        self.assertEqual([p["tiles"] for p in parts if p["kind"] == "icon"], [[10, 11, 12, 13], [14, 15, 16, 17]])
        kit = ek.load_kit(self.tmp)
        self.assertEqual(kit.tile_id("s1", 10), "110")
        self.assertEqual(ek.check_kit(kit), [])
        lines = ek.layout_lines(layout({"type": "item", "icon": "icons-01", "title": "Theirs"}), kit)
        self.assertEqual(ek.compose(lines)["entities"][0]["custom_emoji_id"], "110")
        path = os.path.join(self.tmp, "p.html")
        ek.write_preview(path, lines)                                           # placeholders, no pictures
        with open(path, encoding="utf-8") as fh:
            self.assertIn("class='fb'", fh.read())
        with self.assertRaises(ek.KitError):
            ek.publish(bot, kit, owner=1)                                       # never republished
        self.assertEqual(ek.parse_groups("a:3,b:2x2*1", 9), [("a", 1, 3), ("b", 2, 1), ("rest", 1, 2)])
        with self.assertRaises(ek.KitError):
            ek.parse_groups("a:20", 9)

    def test_live_commands_need_the_flag(self):
        env = {k: v for k, v in os.environ.items() if k not in ("TELEGRAM_LIVE", "TELEGRAM_TEST_BOT_TOKEN")}
        small_kit(self.tmp, glyphs=("check",), plates=("black",))
        proc = subprocess.run([sys.executable, CLI, "publish", self.tmp, "--owner", "1"], capture_output=True,
                              text=True, env=env)
        self.assertEqual(proc.returncode, 4)
        proc = subprocess.run([sys.executable, CLI, "publish", self.tmp, "--owner", "1", "--dry-run",
                               "--bot-username", "my_bot"], capture_output=True, text=True, env=env, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("kit_", proc.stdout)


class Fetch(unittest.TestCase):
    def test_only_the_svg_folder_and_licence_are_kept(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for name, data in (("package/icons/terminal.svg", b"<svg viewBox='0 0 24 24'/>"),
                               ("package/icons/../../evil.svg", b"x"), ("package/icons/sub/deep.svg", b"x"),
                               ("package/LICENSE", b"ISC"), ("package/index.js", b"alert(1)"),
                               ("package/icons/Bad Name.svg", b"x")):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        blob = buf.getvalue()

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake(url, timeout=0):
            if url.endswith("/latest"):
                return Resp(json.dumps({"version": "9.9.9", "license": "ISC", "dist": {
                    "tarball": "https://registry.npmjs.org/lucide-static/-/lucide-static-9.9.9.tgz"}}).encode())
            return Resp(blob)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ek.urllib.request, "urlopen", fake):
            info = ek.fetch_library("lucide", to=tmp)
            self.assertEqual(sorted(os.listdir(tmp)), ["LICENSE", "library.json", "terminal.svg"])
            self.assertEqual(info["svg_files"], 1)
            self.assertFalse(os.path.exists(os.path.join(os.path.dirname(tmp), "evil.svg")))


class Brands(unittest.TestCase):
    """Brand logos from a Simple Icons folder: colours from its data file, plates by contrast, collections."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.lib = os.path.join(self.tmp, "si")
        os.makedirs(self.lib)
        for slug in ("telegram", "github", "spotify"):
            with open(os.path.join(self.lib, f"{slug}.svg"), "w", encoding="utf-8") as fh:
                fh.write("<svg role='img' viewBox='0 0 24 24' xmlns='http://www.w3.org/2000/svg'><title>x</title>"
                         "<path d='M12 0a12 12 0 1 0 0 24a12 12 0 1 0 0-24z'/></svg>")
        with open(os.path.join(self.lib, "simple-icons.json"), "w", encoding="utf-8") as fh:
            json.dump([{"slug": "telegram", "title": "Telegram", "hex": "26A5E4"},
                       {"slug": "github", "title": "GitHub", "hex": "181717"},
                       {"slug": "spotify", "title": "Spotify", "hex": "1ED760"}], fh)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_colours_and_plates(self):
        found, missing = ek.load_glyphs("simple-icons", self.lib, only=["telegram", "github", "spotify", "openai"])
        self.assertEqual(missing, ["openai"])
        self.assertEqual(found["telegram"].color, "#26A5E4")
        self.assertEqual(found["telegram"].emoji, "\U0001f4ac")                # its collection's emoji
        brand = ek.plate_of("brand")
        self.assertEqual(ek.icon_colors(found["telegram"], brand), ("#26A5E4", ek.WHITE))
        self.assertEqual(ek.icon_colors(found["spotify"], brand), ("#1ED760", ek.INK))    # white would not read
        white, black = ek.plate_of("white"), ek.plate_of("black")
        self.assertEqual(ek.icon_colors(found["telegram"], white)[1], "#26A5E4")  # keeps its colour on white
        self.assertEqual(ek.icon_colors(found["github"], black)[1], ek.WHITE)     # too dark on black
        self.assertGreater(ek.contrast("#FFFFFF", "#000000"), 20.9)

    def test_a_brand_kit(self):
        m = ek.make_kit(self.tmp + "/kit", library="simple-icons", icons_dir=self.lib, glyphs=["telegram", "github"],
                        plates=["brand"], bars=[], inline=True, animated=False, log=lambda _: None)
        names = {(p["kind"], p["name"]) for s in m["sets"] for p in s["parts"]}
        self.assertIn(("icon", "telegram"), names)
        self.assertIn(("inline", "github"), names)
        with self.assertRaises(ek.KitError):
            ek.load_glyphs("simple-icons", self.lib)                            # thousands: name them
        m = ek.make_kit(self.tmp + "/kit2", library="simple-icons", icons_dir=self.lib, collections=["social"],
                        inline=False, log=lambda _: None)
        self.assertEqual(m["collections"], ["social"])                         # the site reads industries here
        self.assertIn("telegram", {p["name"] for s in m["sets"] for p in s["parts"]})

    def test_collections(self):
        ai = ek.collection_glyphs(["ai"])
        self.assertIn("anthropic", ai)
        self.assertNotIn("openai", ai)                                          # removed at the owner's request
        self.assertEqual(len(set(ek.collection_glyphs(["all"]))), len(ek.collection_glyphs(["all"])))
        with self.assertRaises(ek.KitError):
            ek.collection_glyphs(["nope"])
        for slug, b in ek.brands()["brands"].items():
            self.assertRegex(b["hex"], r"^[0-9A-F]{6}$", slug)


class Picker(unittest.TestCase):
    def test_icons_show_whole_in_rows_of_eight(self):
        parts = [{"cells": 2, "tiles": [4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3]} for i in range(5)]
        parts.append({"pieces": {"a": 20, "b": 21, "c": 22, "d": 23, "e": 24, "f": 25, "g": 26, "h": 27}})
        order = ek.picker_order(parts, 28, 8)
        self.assertEqual(sorted(order), list(range(28)))
        rows = [order[i:i + 8] for i in range(0, 28, 8)]
        self.assertEqual(rows[0], [0, 1, 4, 5, 8, 9, 12, 13])                  # four top halves
        self.assertEqual(rows[1], [2, 3, 6, 7, 10, 11, 14, 15])                # their bottom halves
        self.assertEqual(rows[2][:2], [16, 17])                                 # the fifth icon, then singles
        self.assertEqual(rows[3][:2], [18, 19])
        self.assertEqual(ek.picker_order(parts, 28, 9), list(range(28)))       # an odd picker: keep the order

    def test_make_remaps_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = small_kit(tmp, glyphs=("terminal", "globe", "check"), plates=("black",))
            kit = ek.load_kit(tmp)
            s = m["sets"][0]
            icon = next(p for p in s["parts"] if p["name"] == "check")
            self.assertEqual(s["tiles"][icon["tiles"][0]]["emoji"], "\u2705")
            first = next(p for p in s["parts"] if p["name"] == "terminal")
            self.assertEqual(first["tiles"][:2], [0, 1])                        # leads the top row
            self.assertEqual(ek.check_kit(kit), [])


class LiveParts(unittest.TestCase):
    def test_live_pieces_and_names(self):
        self.assertTrue(ek.piece_is_live("progress-live", "mid.q2"))
        self.assertFalse(ek.piece_is_live("progress-live", "mid.empty"))
        self.assertTrue(ek.piece_is_live("segments-live", "live"))
        self.assertFalse(ek.piece_is_live("progress", "mid.full"))

    def test_stripes_join_across_pieces(self):
        a = ek._bar_canvas("stripes", "mid", "blue", 0.3).png()
        for y in range(32, 68, 5):      # 25 px periodic, so the next piece (x = 100) starts as this one (x = 0) does
            for x in range(0, 75, 7):
                self.assertEqual(pixel(a, x, y), pixel(a, x + 25, y))
        moved = ek._bar_canvas("stripes", "mid", "blue", 0.6).png()
        self.assertNotEqual(a, moved)

    def test_motions_loop(self):
        for motion in ek.MOTIONS:
            if motion in ("draw", "pop"):
                continue                                                        # these restart on purpose
            first, last = ek._motion(motion, 0.0), ek._motion(motion, 0.999)
            for key in set(first) | set(last):
                default = 1.0 if key in ("scale", "reveal", "opacity") else 0.0
                a, b = first.get(key, default), last.get(key, default)
                if key == "angle":                                              # 359.6 degrees is 0 again
                    self.assertLess(min(abs(a - b) % 360, 360 - abs(a - b) % 360), 1.0, motion)
                else:
                    self.assertAlmostEqual(a, b, delta=0.05, msg=motion)

    def test_compose_live_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = with_live_parts(tmp)
            seg = ek.layout_lines(layout({"type": "bar", "style": "segments-live", "color": "green", "value": 0.5,
                                          "width": 4}), kit)
            self.assertEqual(ek.count_tiles(seg), 4)
            stripes = ek.layout_lines(layout({"type": "bar", "style": "stripes", "color": "blue", "width": 5}), kit)
            self.assertEqual(ek.count_tiles(stripes), 5)


def with_live_parts(tmp):
    """A kit whose live bar parts point at static pieces: compose only needs the piece names."""
    small_kit(tmp, glyphs=("check",), plates=("black",), bars=[{"style": "segments", "color": "green"}])
    kit = ek.load_kit(tmp)
    for s in kit.manifest["sets"]:
        for part in list(s["parts"]):
            if part.get("style") == "segments":
                s["parts"].append({**part, "name": "segments-live/green", "style": "segments-live",
                                   "pieces": {**part["pieces"], "live": part["pieces"]["off"]}})
                s["parts"].append({**part, "name": "stripes/blue", "style": "stripes", "color": "blue",
                                   "pieces": {"start": part["pieces"]["on"], "mid": part["pieces"]["on"],
                                              "end": part["pieces"]["on"]}})
    return kit


class Stage(unittest.TestCase):
    """A gallery project for the Studio: placeholder ids, local previews, valid screens."""

    def test_stage_writes_a_valid_gallery(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit_dir = os.path.join(tmp, "kits", "ui")
            small_kit(kit_dir, glyphs=("check", "globe"), plates=("black", "white"))
            layouts = []
            for name, doc in (("a.json", {"schema": ek.LAYOUT_SCHEMA, "title": "Plain", "kit": "ui", "blocks": [
                    {"type": "item", "icon": "check", "plate": "black", "title": "Done",
                     "bar": {"style": "progress", "color": "blue", "value": 0.5, "width": 4}, "subtitle": "50%"}],
                    "buttons": [[{"id": "go", "label": "Go", "style": "primary", "icon": "globe"}]]}),
                              ("b.json", {"schema": ek.LAYOUT_SCHEMA, "title": "Rich", "kit": "ui",
                                          "format": "rich.html", "blocks": [
                                              {"type": "html", "html": "<h3>Title</h3>"},
                                              {"type": "item", "icon": "globe", "plate": "white", "title": "Web"},
                                              {"type": "html", "html": "<p><tg-button action=\"more\"></tg-button></p>"}],
                                          "buttons": [[{"id": "more", "label": "More", "inline": True}]]})):
                path = os.path.join(tmp, name)
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(doc, fh)
                layouts.append(path)
            result = ek.stage(tmp, {"ui": kit_dir}, layouts)
            project = result["project"]
            screens = sorted(os.listdir(os.path.join(project, "screens")))
            self.assertEqual(screens, ["gallery.index.json", "kits.a.json", "kits.b.json"])
            with open(os.path.join(project, "screens", "kits.b.json"), encoding="utf-8") as fh:
                rich = json.load(fh)
            self.assertEqual(rich["message"]["format"], "rich.html")
            self.assertTrue(rich["message"]["text"]["ru"].startswith("<h3>Title</h3><p><tg-emoji emoji-id=\"999"))
            self.assertNotIn("more", rich["keyboard"]["rows"][0])                # the document button stays inside
            with open(os.path.join(project, "screens", "kits.a.json"), encoding="utf-8") as fh:
                plain = json.load(fh)
            self.assertTrue(plain["actions"]["go"]["icon"]["customEmojiId"].startswith("999"))
            previews = os.listdir(os.path.join(project, ".bot-ui", "emoji"))
            self.assertTrue(previews and all(f.startswith("999") for f in previews))
            stale = os.path.join(project, ".bot-ui", "emoji", "99901010000.webm")
            with open(stale, "wb") as fh:
                fh.write(b"old")
            ek.stage(tmp, {"ui": kit_dir}, layouts)                               # a second run clears its old previews
            self.assertFalse(os.path.exists(stale))
            proc = subprocess.run([sys.executable, os.path.join(_paths.REPO, "studio", "bot-ui.py"), "validate",
                                   "--project", project, "--json"], capture_output=True, text=True, encoding="utf-8")
            report = json.loads(proc.stdout)
            self.assertEqual(report["summary"]["error"], 0, report["diagnostics"][:3])
            with open(os.path.join(project, "project.json"), "w", encoding="utf-8") as fh:
                json.dump({"projectId": "someone-elses"}, fh)
            with self.assertRaises(ek.KitError):
                ek.stage(tmp, {"ui": kit_dir}, layouts)                          # never over another project

    def test_rich_paragraphs(self):
        lines = [[{"t": "a"}], [{"t": "b"}], [], [{"t": "", "raw": "<h3>H</h3>"}], [{"t": "c"}]]
        self.assertEqual(ek.compose_rich(lines), "<p>a<br>b</p><h3>H</h3><p>c</p>")
        with self.assertRaises(ek.KitError):
            ek.compose([[{"t": "", "raw": "<b>x</b>"}]])                          # entities can't carry markup


class Examples(unittest.TestCase):
    def test_example_screens_are_layouts(self):
        folder = os.path.join(_paths.ROOT, "examples", "emoji-kits", "screens")
        files = sorted(f for f in os.listdir(folder) if f.endswith(".json"))
        self.assertGreaterEqual(len(files), 10)
        known = {"item", "text", "bar", "divider", "inline", "mosaic", "line", "html", "checklist", "toggles",
                 "number", "chart"}
        for name in files:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                doc = json.load(fh)
            self.assertEqual(doc["schema"], ek.LAYOUT_SCHEMA, name)
            self.assertTrue(doc.get("title") and doc.get("about"), name)
            for block in doc["blocks"]:
                self.assertIn(block.get("type", "item"), known, name)
                bar = block.get("bar") or (block if block.get("type") == "bar" else None)
                if bar:
                    self.assertIn(bar.get("style", "progress"), ek.BAR_PIECES, name)
            for row in doc.get("buttons", []):
                for b in row:
                    self.assertRegex(b["id"], r"^[a-z][a-z0-9_]{0,30}$", name)


class Controls(unittest.TestCase):
    """Stars, checkboxes, radio buttons and two-emoji toggles."""

    def test_star_pieces(self):
        self.assertEqual(ek.star_pieces(4.5), ["full"] * 4 + ["half"])
        self.assertEqual(ek.star_pieces(4.2), ["full"] * 4 + ["empty"])
        self.assertEqual(ek.star_pieces(0), ["empty"] * 5)
        self.assertEqual(ek.star_pieces(9, 3), ["full"] * 3)
        with self.assertRaises(ek.KitError):
            ek.star_pieces(1, 0)

    def test_drawings(self):
        half = ek._bar_canvas("stars", "half", "amber").png()
        self.assertEqual(pixel(half, 40, 55)[:3], (0xE1, 0x71, 0x00))         # filled on the left
        self.assertEqual(alpha_at(half, 60, 55), 0)                            # hollow on the right
        on = ek._bar_canvas("checks", "on", "adaptive").png()
        self.assertEqual(alpha_at(on, 50, 20), 255)                            # solid along the top edge
        self.assertEqual(alpha_at(on, 44, 64), 0)                              # the tick is cut out
        left = ek._bar_canvas("toggles", "on.l", "blue").png()
        right = ek._bar_canvas("toggles", "on.r", "blue").png()
        self.assertEqual(alpha_at(left, 99, 50), 255)                          # the track runs on
        self.assertEqual(alpha_at(right, 0, 50), 255)
        self.assertEqual(pixel(right, 57, 50)[:3], (255, 255, 255))            # the knob sits right when on
        for style in ek.CONTROL_STYLES:
            for piece in ek.BAR_PIECES[style]:
                self.assertTrue(em.looks_like_emoji(ek.piece_emoji(style, piece, "blue")), (style, piece))
        with self.assertRaises(ek.KitError):
            ek._bar_canvas("toggles", "on", "blue")

    def test_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            ek.make_kit(tmp, preset="controls", animated=False, log=lambda _: None)
            kit = with_ids(tmp)
            parts = {p["name"]: p for p in kit.parts()}
            self.assertEqual(parts["toggles/blue"]["kind"], "control")
            lines = ek.layout_lines(layout(
                {"type": "bar", "style": "stars", "color": "amber", "value": 3.5, "label": "3,5"},
                {"type": "checklist", "color": "blue", "strike_done": True, "items": [
                    {"text": "Done", "done": True}, {"text": "Next"}, {"text": "Half", "state": "mixed"}]},
                {"type": "checklist", "style": "radios", "color": "blue", "gap": False, "items": [
                    {"text": "Daily", "on": True}, {"text": "Weekly"}]},
                {"type": "toggles", "color": "green", "items": [{"text": "Sound", "on": True}, {"text": "Dark"}]}),
                kit)
            out = ek.compose(lines)
            self.assertTrue(out["text"].startswith("\u2b50\u2b50\u2b50\u2728\u25ab\ufe0f 3,5"))
            strikes = [e for e in out["entities"] if e["type"] == "strikethrough"]
            self.assertEqual(len(strikes), 1)
            self.assertIn("<s>Done</s>", ek.compose_html(lines))
            toggle_lines = [ln for ln in lines if len([r for r in ln if isinstance(r, ek.Tile)]) == 2]
            self.assertEqual(len(toggle_lines), 2)                              # each toggle is two emoji wide
            with self.assertRaises(ek.KitError):
                ek.layout_lines(layout({"type": "bar", "style": "checks", "color": "blue"}), kit)

    def test_toggle_pairs_never_straddle_a_picker_row(self):
        parts = [{"cells": 2, "tiles": [0, 1, 2, 3]},
                 {"style": "stars", "pieces": {"full": 4, "half": 5, "empty": 6}},
                 {"style": "toggles", "pieces": {"on.l": 7, "on.r": 8, "off.l": 9, "off.r": 10}}]
        order = ek.picker_order(parts, 11, 8)
        for a, b in ((7, 8), (9, 10)):
            i = order.index(a)
            self.assertEqual(order[i + 1], b)
            self.assertEqual(i % 2, 0)


class ChartsAndDigits(unittest.TestCase):
    """Columns, sparklines, rings, deltas and two-line digits."""

    def test_piece_arithmetic(self):
        self.assertEqual(ek.column_pieces([0, 1, 4, 8]), ["h0", "h1", "h4", "h8"])
        self.assertEqual(ek.column_pieces([0.1, 100]), ["h1", "h8"])           # a small value still shows
        self.assertEqual(ek.spark_pieces([1, 2, 3]), ["0-3", "3-5"])          # N values, N - 1 pieces
        self.assertEqual(ek.spark_pieces([5, 5]), ["2-2"])                    # a flat line sits mid-height
        with self.assertRaises(ek.KitError):
            ek.spark_pieces([1])
        self.assertEqual(ek.number_pieces("1 240,5%"), ["1", None, "2", "4", "0", "comma", "5", "percent"])
        self.assertEqual(ek.number_pieces("\u2212" + "3"), ["minus", "3"])
        with self.assertRaises(ek.KitError):
            ek.number_pieces("12 kg")

    def test_sparkline_pieces_meet(self):
        a = ek._bar_canvas("spark", "1-4", "green").png()
        b = ek._bar_canvas("spark", "4-2", "green").png()
        right = [y for y in range(100) if pixel(a, 99, y)[3] == 255 and pixel(a, 99, y)[1] > 120 and pixel(a, 99, y)[0] < 60]
        left = [y for y in range(100) if pixel(b, 0, y)[3] == 255 and pixel(b, 0, y)[1] > 120 and pixel(b, 0, y)[0] < 60]
        self.assertTrue(right and left)
        self.assertLessEqual(abs(sum(right) / len(right) - sum(left) / len(left)), 1.5)

    def test_digits_are_cut_for_the_seam(self):
        top, bottom = ek.render_digit("8", ek.plate_of("black"), seam=0.11)
        self.assertEqual(em.image_size(top), ("png", 100, 100))
        self.assertEqual(alpha_at(top, 50, 2), 0)                                # the card starts below the top
        plain_top, _ = ek.render_digit("1", ek.plate_of("none"))
        self.assertEqual(alpha_at(plain_top, 10, 50), 0)                        # no card without a plate

    def test_kits_and_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            ek.make_kit(os.path.join(tmp, "c"), preset="charts", animated=False, log=lambda _: None)
            ek.make_kit(os.path.join(tmp, "d"), preset="digits", animated=False, log=lambda _: None)
            charts, digits = with_ids(os.path.join(tmp, "c")), with_ids(os.path.join(tmp, "d"))
            self.assertEqual(ek.check_kit(digits), [])
            kinds = {p["kind"] for p in digits.parts()}
            self.assertEqual(kinds, {"digits"})
            lines = ek.layout_lines(layout(
                {"type": "number", "kit": "d", "plate": "black", "value": "1 240", "title": "Orders",
                 "subtitle": "this week"},
                {"type": "chart", "kit": "c", "style": "columns", "color": "blue", "values": [3, 5, 8], "label": "x"},
                {"type": "bar", "kit": "c", "style": "spark", "color": "green", "values": [1, 3, 2, 5]},
                {"type": "bar", "kit": "c", "style": "ring", "color": "blue", "value": 0.62, "label": "62%"},
                {"type": "bar", "kit": "c", "style": "delta", "color": "blue", "value": -2.5, "label": "-2.5%"}),
                None, kits={"c": charts, "d": digits})
            self.assertEqual(ek.count_tiles(lines[:1]), 4)                       # four digits on the top line
            self.assertEqual(ek.count_tiles(lines[1:2]), 4)
            self.assertEqual(lines[0][1], {"t": " "})                            # the space sits on both lines
            self.assertEqual(lines[1][1], {"t": " "})
            out = ek.compose(lines)
            self.assertTrue(out["text"].startswith("1\ufe0f\u20e3 2\ufe0f\u20e3"))
            self.assertIn("\u2b07\ufe0f -2.5%", out["text"])
            # picker: digit pairs stand like 2x2 icons
            s0 = digits.manifest["sets"][0]
            part = s0["parts"][0]
            order_top = [part["pieces"]["0.t"], part["pieces"]["1.t"]]
            self.assertEqual(order_top, [0, 1])
            self.assertEqual([part["pieces"]["0.b"], part["pieces"]["1.b"]], [8, 9])


class Suggest(unittest.TestCase):
    """kit suggest: which text patterns become kit parts, and which on purpose do not."""

    SAMPLE = "\n".join([
        "<b>Статус заказа №4821</b>", "", "\u2705 Оплачен \u2014 сегодня", "\u23f3 В пути \u2014 к 18:00", "",
        "Доставлено 62% пути", "<b>Итого: 4 990 \u20bd</b>", "Рейтинг магазина: 4,7 из 5", "",
        "Уведомления: вкл", "Звук ночью: выкл", "",
        "\u2705 Домен", "\u2b1c Тест на телефонах", "", "Шаг 2 из 4", "Выручка +12% к прошлой неделе",
        "GitHub: 128 тестов прошли", "\U0001f4e6 Посылка", "передана в доставку", "Генерирую отчёт..."])

    def kinds(self, text):
        return [f["kind"] for f in ek.suggest(text)["findings"]]

    def test_every_pattern(self):
        res = ek.suggest(self.SAMPLE, screen="order")
        self.assertEqual([f["kind"] for f in res["findings"]],
                         ["status", "status", "ring", "number", "stars", "toggles", "checklist", "segments", "delta",
                          "brand", "icon", "live"])
        self.assertEqual(res["needs"]["status"], ["check", "clock"])
        self.assertEqual(res["needs"]["ui"], ["box"])
        self.assertEqual(res["needs"]["brands-tech"], ["github"])
        number = next(f["block"] for f in res["findings"] if f["kind"] == "number")
        self.assertEqual((number["value"], number["title"], number["subtitle"]), ("4 990", "\u20bd", "Итого"))
        draft = res["draft"]
        self.assertEqual(draft["schema"], ek.LAYOUT_SCHEMA)
        self.assertEqual(draft["blocks"][0], {"type": "text", "text": "Статус заказа №4821", "bold": True,
                                              "gap": True})

    def test_what_it_refuses(self):
        features = "\n".join(["\u2714\ufe0f 20 комплексов", "\u2714\ufe0f Видео в канале"])
        res = ek.suggest(features)
        self.assertEqual([f["kind"] for f in res["findings"]], ["bullets"])   # ticks on every line: markers
        self.assertIsNone(res["findings"][0]["block"])
        self.assertTrue(any(b["text"].startswith("\u2022 ") for b in res["draft"]["blocks"]))
        self.assertEqual(self.kinds("Скидка 20% до пятницы"), [])
        self.assertEqual(self.kinds("Шаг 3 из 5"), ["segments"])                   # a count, not a rating
        self.assertEqual(self.kinds("a signal: the build is green"), [])         # the word, not the app
        self.assertEqual(self.kinds("Signal \u2014 канал поддержки"), ["brand"])
        self.assertIn("one icon alone", ek.suggest("\u2705 Оплачено \u2014 спасибо")["notes"][0])

    def test_a_project_and_the_cli(self):
        project = os.path.join(_paths.ROOT, "scripts", "bot_ui", "templates", "checkout")
        results = ek.suggest_project(project)
        self.assertTrue(results and all("findings" in r for r in results))
        proc = subprocess.run([sys.executable, CLI, "suggest", "-"], input="Шаг 2 из 4\n".encode("utf-8"),
                              capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("segments", proc.stdout.decode("utf-8"))


class Cli(unittest.TestCase):
    def test_glyphs_through_tgui(self):
        proc = subprocess.run([sys.executable, TGUI, "kit", "glyphs", "--json"], capture_output=True, text=True,
                              encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("lucide", data["libraries"])
        self.assertTrue(any(g["name"] == "terminal" for g in data["glyphs"]))

    def test_rich_buttons_get_their_label_and_the_keyboard_the_rest(self):
        buttons = [[{"id": "refresh", "label": "Обновить цены", "inline": True}],
                   [{"id": "buy", "label": {"ru": "Купить", "en": "Buy"}, "style": "success"}, {"id": "site", "label": "Сайт",
                                                                                            "url": "https://example.com"}]]
        html_out = ek.bind_rich_buttons('<p>Цены <tg-button action="refresh"></tg-button></p>', buttons, "pf:")
        self.assertIn('<tg-button type="callback_data" data="pf:refresh" style="link">Обновить цены</tg-button>', html_out)
        with self.assertRaises(ek.KitError):                     # Telegram refuses a button without text
            ek.bind_rich_buttons('<tg-button action="gone"></tg-button>', buttons)
        kb = ek.inline_keyboard({"buttons": buttons}, {}, "pf:")
        self.assertEqual(kb, {"inline_keyboard": [[{"text": "Купить", "style": "success", "callback_data": "pf:buy"},
                                                   {"text": "Сайт", "url": "https://example.com"}]]})
        self.assertIsNone(ek.inline_keyboard({}, {}))

    def test_compose_takes_the_other_kits_a_layout_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            brands, ui = os.path.join(tmp, "brands"), os.path.join(tmp, "ui")
            small_kit(brands, glyphs=("terminal",), plates=("black",))
            small_kit(ui, glyphs=("globe",), plates=("black",))
            with_ids(brands)
            with_ids(ui)
            with open(os.path.join(ui, "ids.json"), encoding="utf-8") as fh:
                text = fh.read().replace('"5', '"6')                      # the ui kit's ids start with 6
            with open(os.path.join(ui, "ids.json"), "w", encoding="utf-8") as fh:
                fh.write(text)
            screen = {**layout({"type": "item", "icon": "terminal", "plate": "black", "title": "Plan",
                                "bar": {"kit": "ui", "style": "value", "color": "blue", "value": 1, "max": 2,
                                        "width": 4}}), "kit": "brands"}
            path = os.path.join(tmp, "screen.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(screen, fh)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertNotEqual(ek.main(["compose", path, "--kit", brands]), 0)
            self.assertIn("which is not given", err.getvalue())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(ek.main(["compose", path, "--kit", brands, "--with", f"ui={ui}"]), 0)
            ids = [e["custom_emoji_id"] for e in json.loads(out.getvalue())["entities"]
                   if e["type"] == "custom_emoji"]
            self.assertGreater(len(ids), 4, ids)          # the 2x2 icon (two lines), then the bar
            self.assertTrue(all(i.startswith("5") for i in ids[:4]), ids)
            self.assertTrue(all(i.startswith("6") for i in ids[4:]), ids)


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg and ffprobe are not installed")
class Animated(unittest.TestCase):
    def test_spinner_tiles_share_their_frames(self):
        found, _ = ek.load_glyphs("builtin", only=["loader"])
        tiles = ek.animated_icon(found["loader"], ek.plate_of("black"), "spin", seconds=0.5, fps=20)
        self.assertEqual(len(tiles), 4)
        with tempfile.TemporaryDirectory() as tmp:
            counts = []
            for i, data in enumerate(tiles):
                self.assertLessEqual(len(data), em.MAX_EMOJI_VIDEO_BYTES)
                path = os.path.join(tmp, f"{i}.webm")
                with open(path, "wb") as fh:
                    fh.write(data)
                counts.append(em.packet_count(path))
            self.assertEqual(len(set(counts)), 1)
            self.assertEqual(counts[0], 10)

    def test_live_bar_piece_is_a_short_video(self):
        data = ek.live_piece("progress-live", "mid.full", "blue", fps=10, seconds=0.5)
        self.assertLessEqual(len(data), em.MAX_EMOJI_VIDEO_BYTES)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.webm")
            with open(path, "wb") as fh:
                fh.write(data)
            self.assertEqual(em.packet_count(path), 5)


if __name__ == "__main__":
    unittest.main()
