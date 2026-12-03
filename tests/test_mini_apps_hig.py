"""Apple HIG bundle, miniapp_hig.py and references/mini-apps/apple-design.md agree. Offline."""
import contextlib
import io
import os
import re
import unittest

import _paths
import miniapp_hig as hig

DOC = _paths.read("references", "mini-apps", "apple-design.md")
INDEX = hig.load()


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = hig.main(list(args))
    return code, out.getvalue() + err.getvalue()


class Bundle(unittest.TestCase):
    def test_consistent(self):
        self.assertEqual(hig.bundle_problems(INDEX), [])

    def test_notice_and_license_ship_with_the_pages(self):
        self.assertIn("Copyright Apple Inc.", _paths.read("data", "mini-apps", "apple-hig", "NOTICE.md"))
        self.assertIn("Peilin Wu", _paths.read("data", "mini-apps", "apple-hig", "LICENSE.apple-design-skill.txt"))
        self.assertRegex(INDEX["meta"]["commit"], r"^[0-9a-f]{40}$")

    def test_payment_and_sign_in_pages_stay_out(self):
        for name in ("apple-pay", "apple-in-app-purchase", "sign-in-with-apple"):
            self.assertIn(name, INDEX["omitted"])

    def test_every_route_reads_in_one_sitting(self):
        for t in INDEX["topics"]:
            size = sum(len(hig.page_text(r["page"])) if s == "*" else
                       sum(map(len, hig.sections(hig.page_text(r["page"]), s)))
                       for r in t["read"] for s in r["sections"])
            self.assertLess(size, 36_000, t["id"])


class Guide(unittest.TestCase):
    def test_topic_table_matches_the_index(self):
        part = DOC[DOC.index("## 2. "):DOC.index("## 3. ")]
        self.assertEqual(set(re.findall(r"\| `([a-z]+)` \|$", part, re.M)), {t["id"] for t in INDEX["topics"]})

    def test_quotes_are_apples_words(self):
        count, problems = hig.verify_text(INDEX, DOC)
        self.assertEqual(problems, [])
        self.assertGreaterEqual(count, 8)

    def test_page_count_is_current(self):
        for f in ("apple-design.md", "README.md", "design-sources.md"):
            self.assertIn(f"{len(INDEX['pages'])} ", _paths.read("references", "mini-apps", f), f)

    def test_playbook_routes_here(self):
        self.assertIn("miniapp hig route", _paths.read("commands", "mini-app.md"))


class Tool(unittest.TestCase):
    def test_route_by_word_and_unknown(self):
        code, out = run("route", "sheet")
        self.assertEqual(code, 0)
        self.assertIn("## overlays", out)
        self.assertEqual(run("route", "nonsense")[0], 2)

    def test_show(self):
        code, out = run("show", "sheets", "-s", "best practices")
        self.assertEqual(code, 0)
        self.assertIn("Display only one sheet at a time", out)
        self.assertNotIn("## Anatomy", out)
        code, out = run("show", "apple-pay")
        self.assertEqual(code, 2)
        self.assertIn("payments.md", out)

    def test_search(self):
        self.assertEqual(run("search", "safe area")[0], 0)
        self.assertEqual(run("search", "zzqqzz")[0], 1)

    def test_verify(self):
        good = '`sheets.md › Best practices`: "Display only one sheet at a time … main interface."'
        self.assertEqual(hig.verify_text(INDEX, good), (1, []))
        for bad in ('`sheets.md › Best practices`: "Use three sheets."', "`sheets.md › Nowhere`",
                    '`apple-pay.md › Button size`'):
            self.assertTrue(hig.verify_text(INDEX, bad)[1], bad)
        self.assertEqual(hig.verify_text(INDEX, "`notes.md › Anything`"), (0, []))


if __name__ == "__main__":
    unittest.main()
