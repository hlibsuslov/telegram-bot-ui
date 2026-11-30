"""The screen pass (references/screen-composition.md): parts, the composer, the check, the code scan and its wiring."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import _paths
import screen_pass as sp
import tgui
import validate_keyboard as vk
import validate_payload as vp
import validate_rich as vr
from tgkit import screen

SCREENS = os.path.join(_paths.EXAMPLES, "screens")
REFERENCE = os.path.join(_paths.ROOT, "references", "screen-composition.md")


def read(name):
    with open(os.path.join(SCREENS, name), encoding="utf-8") as fh:
        return fh.read()


def spec(name):
    with open(os.path.join(SCREENS, name), encoding="utf-8") as fh:
        return json.load(fh)


def codes(found, level=None):
    return {f["code"] for f in found if level is None or f["level"] == level}


def draft_findings(text):
    return sp.analyze(sp.screen_of_text(text))["findings"]


class WorkedScreens(unittest.TestCase):
    """The two screens of references/screen-composition.md §9, before and after."""

    def test_offer_before_trips_the_composition_codes(self):
        found = draft_findings(read("offer-before.txt"))
        self.assertTrue({"TITLE_IS_LABEL", "SECTION_LABEL_PLAIN", "SECTION_NO_GAP", "EMOJI_BULLETS", "PRICE_BURIED",
                         "HEADER_NOT_BOLD", "NO_GAP", "EMOJI_TOTAL", "BODY_LONG"} <= codes(found, "warning"), codes(found))
        self.assertTrue({"SECTIONS_MANY", "REPEATED_FACT", "EMOJI_DECOR"} <= codes(found, "note"), codes(found))

    def test_access_before_trips_the_composition_codes(self):
        found = draft_findings(read("access-before.txt"))
        self.assertTrue({"HEADER_NOT_BOLD", "NO_GAP", "UI_POINTER", "FILLER"} <= codes(found, "warning"), codes(found))
        self.assertTrue({"FACTS_PLAIN", "DATE_NUMERIC", "TITLE_ICON_DECOR", "EMOJI_DECOR"} <= codes(found, "note"))

    def test_every_after_renders_clean_and_valid(self):
        validator = vp.Validator(vp.load_catalog(vp.DATA_DIR))
        for name, surface in (("offer-after.spec.json", "regular"), ("access-after.spec.json", "regular"),
                              ("offer-tariffs.spec.json", "rich")):
            with self.subTest(name=name):
                pay = screen.payload(spec(name))
                self.assertEqual(pay["surface"], surface)
                request = {"method": pay["method"], "params": pay["params"]}
                self.assertEqual(sp.check_doc(request), [])
                self.assertEqual(validator.check_request(pay["method"], pay["params"]).errors, [])
                kb = vk.validate(pay["params"]["reply_markup"])
                self.assertEqual((kb.errors, kb.warnings), ([], []))
                if surface == "rich":
                    errors, warnings, _ = vr.validate({"rich_message": pay["params"]["rich_message"]})
                    self.assertEqual((errors, warnings), ([], []))

    def test_the_after_keeps_every_fact_of_the_before(self):
        html = screen.render(spec("offer-after.spec.json"))["html"]
        text = screen.visible(html)
        for fact in ("20 мини-комплексов", "10 минут", "ягодицы", "осанка", "закрытом Telegram-канале", "30", "7",
                     "37 дней", "сразу после оплаты", "Гиря 4–6 кг", "коврик", "роллер", "фитнес-резинки",
                     "пилатес-мяч", "990 Kč"):
            self.assertIn(fact, text)
        before = sum(1 for ln in read("offer-before.txt").splitlines() if ln.strip())
        after = sum(1 for ln in text.splitlines() if ln.strip())
        self.assertLess(after, before // 2)

    def test_the_reference_names_what_the_tests_check(self):
        with open(REFERENCE, encoding="utf-8") as fh:
            ref = fh.read()
        for code in ("TITLE_IS_LABEL", "SECTION_LABEL_PLAIN", "EMOJI_BULLETS", "PRICE_BURIED", "UI_POINTER", "FILLER",
                     "FACTS_PLAIN", "DATE_NUMERIC", "TITLE_ICON_DECOR", "REPEATED_FACT", "RICH_HEADING_BOLD"):
            self.assertIn(f"`{code}`", ref)
        for name in ("offer-before.txt", "access-before.txt", "offer-tariffs.spec.json"):
            self.assertTrue(os.path.exists(os.path.join(SCREENS, name)))
        documented = set(re.findall(r"^\| `([A-Z_]+)` \|", ref, re.M))
        self.assertTrue(documented <= set(re.findall(r"[A-Z][A-Z_]{4,}", sp.__doc__)) | {"RICH_FOR_SHORT"},
                        documented - set(re.findall(r"[A-Z][A-Z_]{4,}", sp.__doc__)))


class Roles(unittest.TestCase):
    def roles(self, text):
        return [(ln["role"], ln["marker"]) for ln in sp.analyze(sp.screen_of_text(text))["lines"] if not ln["blank"]]

    def test_roles_of_a_plain_draft(self):
        r = self.roles("Ваш заказ:\n• Пицца\n✔️Кола\nСумма: 990 ₽\nИтого 2 позиции\n990 ₽\nhttps://example.com")
        self.assertEqual([x[0] for x in r],
                         ["title-label", "list-item", "list-item", "fact", "total", "price", "link"])
        self.assertEqual(r[1][1], "•")
        self.assertEqual(r[2][1], "✔️")

    def test_status_lists_and_timelines_are_not_emoji_bullets(self):
        found = draft_findings("<b>Заказ #1042</b>\n\n✓ Оплачен · 10:02\n<b>● В пути</b>\n○ Доставлен")
        self.assertNotIn("EMOJI_BULLETS", codes(found))
        found = draft_findings("<b>Сборка</b>\n\n✅ Тесты\n⏳ Деплой\n❌ Миграции")
        self.assertNotIn("EMOJI_BULLETS", codes(found))
        found = draft_findings("<b>Сборка</b>\n\n✅ Тесты\n✅ Деплой\n✅ Миграции")
        self.assertIn("EMOJI_BULLETS", codes(found))

    def test_one_custom_emoji_list_in_a_post_is_allowed(self):
        text = ('<b>Version 2.4</b>\n\nFaster sync.\n\n<b>New</b>\n<tg-emoji emoji-id="1">🔸</tg-emoji> Offline drafts\n'
                '<tg-emoji emoji-id="1">🔸</tg-emoji> Two-step delete')
        self.assertNotIn("EMOJI_BULLETS", codes(draft_findings(text)))

    def test_bold_labels_with_a_gap_pass(self):
        text = "<b>Курс</b>\n990 Kč\n\n<b>Что внутри</b>\n• Пресс\n• Осанка\n\n<b>Что понадобится</b>\n• Коврик"
        found = codes(draft_findings(text))
        self.assertFalse({"SECTION_LABEL_PLAIN", "SECTION_NO_GAP", "TITLE_IS_LABEL"} & found, found)

    def test_parallel_items_are_not_repeats(self):
        found = draft_findings("<b>Settle up</b>\n\nОлена pays you ₴700 — not paid yet\nDana pays you ₴200 — marked as paid")
        self.assertNotIn("REPEATED_FACT", codes(found))
        found = draft_findings("<b>Settle up</b>\n\nDana pays you ₴200 — not paid yet\nDana pays you ₴200 — not paid yet")
        self.assertIn("REPEATED_FACT", codes(found))

    def test_skin_tone_is_part_of_one_emoji(self):
        self.assertEqual(len(sp.EMOJI.findall("🫰🏻 ok")), 1)

    def test_entities_mode_reads_bold_lines(self):
        text = "Курс\nЧто внутри\n• Пресс\n• Осанка"
        scr = {"where": "t", "kind": "regular", "text": text, "mode": None,
               "entities": [{"type": "bold", "offset": 0, "length": 4}, {"type": "bold", "offset": 5, "length": 10}],
               "params": {}}
        lines = sp.analyze(scr)["lines"]
        self.assertTrue(lines[0]["bold"])
        self.assertEqual(lines[1]["role"], "section")
        self.assertTrue(lines[1]["bold"])


class Rich(unittest.TestCase):
    def rich(self, html, buttons=True):
        params = {"chat_id": 1, "rich_message": {"html": html}}
        if buttons:
            params["reply_markup"] = {"inline_keyboard": [[{"text": "Menu", "callback_data": "m"}]]}
        return sp.check_doc({"method": "sendRichMessage", "params": params})

    def test_bold_paragraph_heading_and_short_flat_document(self):
        found = self.rich("<p><b>Тарифы</b></p><p>Старт 990 Kč</p>")
        self.assertIn("RICH_HEADING_BOLD", codes(found))
        self.assertIn("RICH_FOR_SHORT", codes(found))

    def test_structured_document_is_clean(self):
        found = self.rich("<h2>Отчёт</h2><p>Неделя</p><h3>Итоги</h3><ul><li>Выручка выросла</li><li>Возвраты в норме</li>"
                          "</ul><table><tr><th>День</th><th>Выручка</th></tr><tr><td>Пн</td><td>10</td></tr></table>")
        self.assertEqual(codes(found), set())

    def test_emoji_list_items_in_rich(self):
        found = self.rich("<h2>Курс</h2><ul><li>✔️ Пресс</li><li>✔️ Осанка</li></ul>")
        self.assertIn("EMOJI_BULLETS", codes(found))

    def test_drafts_and_answers_without_buttons_are_not_short(self):
        found = sp.check_doc({"method": "sendRichMessageDraft", "params": {"chat_id": 1, "draft_id": 1,
                                                                           "rich_message": {"html": "<p>Hi</p>"}}})
        self.assertNotIn("RICH_FOR_SHORT", codes(found))
        self.assertNotIn("RICH_FOR_SHORT", codes(self.rich("<p>Short answer.</p>", buttons=False)))

    def test_markdown_and_blocks(self):
        md = sp.check_doc({"markdown": "**Тарифы**\n\n- ✔️ Старт\n- ✔️ Плюс"})
        self.assertTrue({"RICH_HEADING_BOLD", "EMOJI_BULLETS"} <= codes(md), codes(md))
        blocks = sp.check_doc({"blocks": [{"type": "paragraph", "text": {"type": "bold", "text": "Тарифы"}},
                                          {"type": "paragraph", "text": "Старт"}]})
        self.assertIn("RICH_HEADING_BOLD", codes(blocks))


class Composer(unittest.TestCase):
    def test_spans_escape_and_format(self):
        html = screen.spans(["a < b ", {"b": "990 Kč"}, " ", {"link": "условия", "url": "https://example.com/t?a=1&b=2"},
                             " ", {"time": 1799236800, "format": "D", "text": "6 января"}, " ",
                             {"mention": "Ирина", "user_id": 7}, " ", {"s": "1 490"}, {"spoiler": "x"}])
        self.assertIn("a &lt; b <b>990 Kč</b>", html)
        self.assertIn('<a href="https://example.com/t?a=1&amp;b=2">условия</a>', html)
        self.assertIn('<tg-time unix="1799236800" format="D">6 января</tg-time>', html)
        self.assertIn('<a href="tg://user?id=7">Ирина</a>', html)
        self.assertIn("<s>1 490</s><tg-spoiler>x</tg-spoiler>", html)

    def test_spans_refuse_unsafe_input(self):
        for bad in ({"link": "x", "url": "javascript:alert(1)"}, {"time": 1, "format": "Q", "text": "x"},
                    {"time": 1}, {"weird": "x"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                screen.spans([bad])

    def test_surface_choice(self):
        base = {"title": "T", "sections": [{"block": {"type": "bullets", "items": ["a", "b"]}}]}
        self.assertEqual(screen.choose_surface(base)[0], "regular")
        table = {**base, "sections": [{"block": {"type": "table", "header": ["a", "b"], "rows": [["1", "2"]]}}]}
        self.assertEqual(screen.choose_surface(table)[0], "rich")
        many = {**base, "sections": [{"title": f"S{i}", "block": {"type": "paragraph", "text": "x"}} for i in range(4)]}
        self.assertEqual(screen.choose_surface(many)[0], "rich")
        long = {**base, "sections": [{"block": {"type": "bullets", "items": [str(i) for i in range(20)]}}]}
        self.assertEqual(screen.choose_surface(long)[0], "rich")
        self.assertEqual(screen.choose_surface({**table, "surface": "regular"})[0], "regular")

    def test_regular_fallback_of_a_table_and_folded_grid(self):
        small = {"title": "T", "surface": "regular",
                 "sections": [{"block": {"type": "table", "header": ["a", "b"], "rows": [["1", "2"]]}}]}
        self.assertIn("<pre>", screen.render(small)["html"])
        wide = {**small, "sections": [{"block": {"type": "table", "header": list("abcde"), "rows": [list("12345")]}}]}
        with self.assertRaises(ValueError):
            screen.render(wide)
        folded = {**small, "sections": [{"fold": True, **small["sections"][0]}]}
        with self.assertRaises(ValueError):
            screen.render(folded)

    def test_photo_caption_and_rich_photo(self):
        s = {"title": "T", "photo": "FILE", "sections": [{"block": {"type": "paragraph", "text": "x"}}]}
        self.assertEqual(screen.payload(s)["method"], "sendPhoto")
        rich = screen.payload({**s, "surface": "rich"})
        self.assertEqual(rich["params"]["rich_message"]["media"][0]["id"], "cover")
        self.assertIn('tg://photo?id=cover', rich["params"]["rich_message"]["html"])
        errors, _, _ = vr.validate({"rich_message": rich["params"]["rich_message"]})
        self.assertEqual(errors, [])

    def test_a_title_is_required(self):
        with self.assertRaises(ValueError):
            screen.render({"sections": []})


class CodeScan(unittest.TestCase):
    SOURCE = '''"""Handlers."""
from aiogram import Router

TEXT = (
    "Твой курс:\\n"
    "✔️20 мини-комплексов\\n"
    "✔️Улучшение осанки\\n"
    "Доступ к курсу:\\n"
    "✔️30 дней"
)


async def paid(message, end):
    """Tell the buyer.
    Second line.
    Third line."""
    await message.answer(f"Доступ успешно оформлен\\nПериод: 37 дней\\nДо: {end}\\nНажми на кнопку ниже")
    sql = "SELECT id\\nFROM users\\nWHERE x"
'''

    def test_python_strings_and_fstrings_are_scanned_docstrings_and_sql_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "handlers.py")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.SOURCE)
            texts = sp.texts_in_file(path)
            self.assertEqual([t[0] for t in texts], [5, 17])
            found = sp.scan_file(path)
            self.assertIn("TITLE_IS_LABEL", codes(found))
            self.assertIn("UI_POINTER", codes(found))
            self.assertTrue(all(f["where"].startswith("handlers.py:") for f in found))

    def test_js_templates_and_locale_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            js = os.path.join(tmp, "bot.ts")
            with open(js, "w", encoding="utf-8") as fh:
                fh.write("bot.on('x', ctx => ctx.reply(`Ваш заказ:\n✔️Пицца\n✔️Кола\nНажмите кнопку ниже 👇`))\n"
                         "const s = 'Готово\\nЗаказ оформлен успешно\\nСпасибо';\n")
            self.assertIn("UI_POINTER", codes(sp.scan_file(js)))
            self.assertEqual(len(sp.texts_in_file(js)), 2)
            loc = os.path.join(tmp, "ru.json")
            with open(loc, "w", encoding="utf-8") as fh:
                json.dump({"menu": "Меню", "paid": "Доступ успешно оформлен\nПериод: {days}\nНажмите кнопку ниже 👇"},
                          fh, ensure_ascii=False)
            self.assertTrue({"FILLER", "UI_POINTER"} <= codes(sp.scan_file(loc)))


class Wiring(unittest.TestCase):
    def run_tgui(self, *args):
        proc = subprocess.run([sys.executable, os.path.join(_paths.ROOT, "scripts", "tgui.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return proc.returncode, proc.stdout + proc.stderr

    def test_check_file_adds_screen_warnings_to_payloads_and_scans_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            pay = os.path.join(tmp, "offer.json")
            with open(pay, "w", encoding="utf-8") as fh:
                json.dump({"method": "sendMessage", "params": {"chat_id": 1, "text": read("offer-before.txt")}}, fh,
                          ensure_ascii=False)
            name, code, out = tgui.check_file(pay)
            self.assertEqual((name, code), ("check payload", 0))
            self.assertIn("WARN: screen EMOJI_BULLETS", out)
            src = os.path.join(tmp, "handlers.py")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("from aiogram import Router\n" + CodeScan.SOURCE)
            name, code, out = tgui.check_file(src)
            self.assertEqual((name, code), ("screen scan", 0))
            self.assertIn("screen warning(s)", out.splitlines()[0])
            clean = os.path.join(tmp, "clean.py")
            with open(clean, "w", encoding="utf-8") as fh:
                fh.write("from aiogram import Router\nX = 1\n")
            self.assertIsNone(tgui.check_file(clean))

    def test_tgui_groups(self):
        code, out = self.run_tgui("screen", "parts", os.path.join(SCREENS, "access-before.txt"))
        self.assertEqual(code, 0)
        self.assertIn("ui-pointer", out)
        code, out = self.run_tgui("check", "screen", os.path.join(SCREENS, "offer-after.spec.json"))
        self.assertEqual(code, 0)
        self.assertIn("0 warning(s)", out)
        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "p.json")
            code, out = self.run_tgui("screen", "render", os.path.join(SCREENS, "offer-tariffs.spec.json"),
                                      "--out", out_file)
            self.assertEqual(code, 0)
            with open(out_file, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["method"], "sendRichMessage")


if __name__ == "__main__":
    unittest.main()
