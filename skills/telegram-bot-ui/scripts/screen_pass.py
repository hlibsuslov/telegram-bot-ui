#!/usr/bin/env python3
"""The screen pass: take a screen apart, give every part its element, check the whole.

Standard library only; reads local files, never needs a token, never sends.

  py -3 scripts/screen_pass.py parts draft.txt            every part of a draft: role, element, issues
  py -3 scripts/screen_pass.py parts payload.json --json  the same for the texts of a Bot API request
  py -3 scripts/screen_pass.py check payload.json         screen findings for a request, regular or Rich
  py -3 scripts/screen_pass.py render spec.json [--out payload.json]   a screen spec -> HTML or Rich HTML + request
  py -3 scripts/screen_pass.py scan handlers.py locales/ru.json   screen texts inside code and locale files

The procedure and the reasons behind every rule: references/screen-composition.md. Renderer:
examples/python/tgkit/screen.py. `check` reads {method, params}, {steps: [...]}, a list of them, or a bare
Rich document ({html|markdown|blocks}). The anatomy checks of `patterns check` (header, gaps, emoji,
separators, shouting, greetings, ISO times, length, footer) run on every regular text as well.
Findings are warnings and notes (design defects to fix); exit 1 only when a file can't be read.

  warnings  TITLE_IS_LABEL, SECTION_LABEL_PLAIN, SECTION_NO_GAP, DOUBLE_GAP, EMOJI_BULLETS, LIST_LONG,
            UI_POINTER, FILLER, PRICE_BURIED, BARE_URL, PSEUDO_TABLE, STRAY_PREVIEW, RICH_HEADING_BOLD
            (+ the patterns anatomy codes: HEADER_NOT_BOLD, NO_GAP, EMOJI_TOTAL, ...)
  notes     SECTIONS_MANY, REPEATED_FACT, FACTS_PLAIN, DATE_NUMERIC, EMOJI_DECOR, TITLE_ICON_DECOR,
            CTA_NO_PRICE, RICH_FOR_SHORT
"""
from __future__ import annotations

import argparse
import ast
import html
import json
import os
import re
import sys
from html.parser import HTMLParser

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(SCRIPTS)
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.join(SKILL, "examples", "python"))
import message_patterns  # noqa: E402
from tgkit import screen as tgscreen  # noqa: E402

EMOJI = message_patterns.EMOJI
TAG = re.compile(r"<[^>]+>")
CODE_SPAN = re.compile(r"<(code|pre)\b[^>]*>.*?</\1>", re.S | re.I)
TG_TAGS = re.compile(r"</?(b|strong|i|em|u|ins|s|strike|del|a|code|pre|blockquote|tg-spoiler|tg-emoji|tg-time)\b",
                     re.I)
STATUS = {"✅", "⚠", "❌", "⏳", "✓", "●", "○", "▲", "▼", "🔴", "🟡", "🟢"}
CELEBRATION = set("🥳🎉🎊🔥🚀✨💥🤩😍🥰😎💪👏🙌🤑💯⚡🫶🫰")
LIST_MARK = re.compile(r"^(?P<m>[•·▪▫◦‣∙►▶➤➜→]|[-–—*+](?=\s)|\d{1,2}[.)](?=\s))\s*(?P<rest>\S.*)$")
CUR = r"(?:₽|руб\.?|р\.|€|\$|₴|грн\.?|Kč|Kc|CZK|zł|PLN|£|USD|EUR|UAH|RUB|⭐️?|Stars?\b|звёзд\w*|звезд\w*|зір\w*)"
PRICE = re.compile(rf"\d[\d\s  .,]*\s?{CUR}(?!\w)|(?:[$€£]|⭐️?)\s?\d[\d\s  .,]*", re.I)
DATE_NUM = re.compile(r"\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b")
URL = re.compile(r"https?://\S+|\bt\.me/\S+|\bwww\.\S+", re.I)
TOTAL = re.compile(r"^(итого|всего|в сумме|total|in total|разом|усього|всього)\b", re.I)
UI_POINTER = re.compile(
    r"\b(нажм\w*|нажима\w*|жми\w*|тисн\w*|натисн\w*|кликн\w*|клацн\w*|press|tap|click)\s+(?:\S+\s+){0,2}"
    r"(кнопк\w*|button\w*|ниже|нижче|below)"
    r"|\b(кнопк\w*|button)\s+(ниже|нижче|below)\b"
    r"|👇|⬇️"
    r"|\bвыбер\w* (действие|пункт|вариант|опцию)\b|\bоберіть (дію|пункт|варіант|опцію)\b"
    r"|\b(choose|select) an? (option|action)\b|\bперейд\w* по кнопке\b", re.I)
FILLER = [
    (re.compile(r"\b(успешно|успішно|successfully)\b", re.I), "'успешно / successfully': the state already says it"),
    (re.compile(r"\b(уважаем\w*|шановн\w*)\b|\bdear (user|customer|client)\b", re.I), "a form of address"),
    (re.compile(r"\bданн(ый|ая|ое|ого|ому|ом|ую)\b", re.I), "'данный': name the thing"),
    (re.compile(r"в настоящее время|в данный момент|на данный момент|\bat this time\b", re.I), "'в настоящее время'"),
    (re.compile(r"обращаем (ваше )?внимание|обратите внимание|please note|зверніть увагу|звертаємо увагу", re.I),
     "'обратите внимание / please note'"),
    (re.compile(r"\b(рады|рада|раді|радий) (сообщить|повідомити)\b|сообщаем,? что|повідомляємо,? що|"
                r"\bwe are (happy|pleased) to\b", re.I), "'рады сообщить'"),
    (re.compile(r"убедительная просьба|\bпросьба\b|\bwe kindly ask\b", re.I), "'просьба'"),
]
PAY_WORDS = re.compile(r"оплат|купить|куплю|заплат|оформить|подписат|pay\b|buy\b|purchase|subscribe|придбат|сплат|"
                       r"оформит|підписат", re.I)
STOP = {"чтобы", "после", "этого", "который", "которые", "можно", "будет", "через", "также", "всего", "только",
        "with", "from", "that", "this", "your", "will", "have", "after", "about", "після", "можна", "буде",
        "також", "який", "яка"}
SECTION_WORDS_MAX = 6
LIST_MAX = 6
SECTIONS_NOTE = 3
TEXT_METHODS = message_patterns.TEXT_METHODS
ELEMENT = {
    "title": "bold first line: the product, the event or the result; one icon at most",
    "title-label": "a title instead: name the screen ('Курс «…»'), not its first section",
    "section": "bold line of its own after a blank line, no colon; <h3> in a Rich Message",
    "list-item": "'• item' (or '1.' when order matters); one marker for the whole bot; <ul>/<ol> in Rich",
    "fact": "'Label: <b>value</b>'; a table only when 4+ rows are compared across columns",
    "price": "in the subject line and on the pay button ('Оплатить 990 Kč'); an old price in <s>",
    "total": "fold into the subject: the result and its parts once ('37 дней: 30 + 7 в подарок')",
    "ui-pointer": "cut: the button label says what the tap does",
    "link": "<a href> on descriptive words, or a url button when it is the main destination",
    "sentence": "one short line; <i> when it is a hint or a consequence (the footer)",
    "heading": "Rich heading",
    "table-row": "a real table row (Rich) or a <pre> grid row (small, regular)",
    "rich-item": "Rich list item",
    "grid": "<pre> grid: fine for at most 4 columns and 10 rows",
}


# ---------------------------------------------------------------- reading screens

def screens_of(doc) -> list[dict]:
    """Screens in a JSON document: requests ({method, params}, {steps}, lists) or a bare Rich document."""
    out = []
    if isinstance(doc, dict) and sum(k in doc for k in ("html", "markdown", "blocks")) == 1 and "method" not in doc:
        return [{"where": "rich document", "kind": "rich", "rich": doc, "params": {}}]
    if isinstance(doc, dict) and isinstance(doc.get("title"), str) and isinstance(doc.get("sections"), list):
        pay = tgscreen.payload(doc)  # a screen spec: check what it renders to
        doc = {"method": pay["method"], "params": pay["params"]}
    for i, (method, params) in enumerate(message_patterns.steps_of(doc)):
        where = f"step {i + 1} {method}"
        if isinstance(params.get("rich_message"), dict):
            out.append({"where": where, "kind": "rich", "rich": params["rich_message"], "params": params,
                        "method": method})
            continue
        field = TEXT_METHODS.get(method)
        if method == "editMessageMedia" and isinstance(params.get("media"), dict):
            media = params["media"]
            params = {**params, "caption": media.get("caption", ""), "parse_mode": media.get("parse_mode"),
                      "caption_entities": media.get("caption_entities")}
            field = "caption"
        text = params.get(field) if field else None
        if isinstance(text, str):
            ent = params.get("entities" if field == "text" else "caption_entities")
            out.append({"where": where, "kind": "regular", "text": text, "mode": params.get("parse_mode"),
                        "entities": ent if isinstance(ent, list) else None, "params": params, "method": method,
                        "field": field})
    return out


def screen_of_text(text: str) -> dict:
    """A pasted draft: HTML when it carries Telegram tags, plain text otherwise."""
    text = text.replace(chr(13) + chr(10), chr(10)).rstrip(chr(10))
    mode = "HTML" if TG_TAGS.search(text) else None
    return {"where": "draft", "kind": "regular", "text": text, "mode": mode, "entities": None, "params": {}}


# ---------------------------------------------------------------- lines

def _u16(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def regular_lines(scr: dict) -> list[dict]:
    """[{raw, text, bold, italic}] per line of a regular text (HTML, MarkdownV2 roughly, entities, plain)."""
    text, mode = scr["text"], (scr.get("mode") or "").lower()
    if mode == "html":
        raws = text.split("\n")
        return [{"raw": r, "text": html.unescape(TAG.sub("", r)), "bold": _whole(r, ("b", "strong")),
                 "italic": _whole(r, ("i", "em"))} for r in raws]
    if mode.startswith("markdown"):
        out = []
        for r in text.split("\n"):
            plain = re.sub(r"\\(.)", r"\1", re.sub(r"[*_~`|]|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", r))
            out.append({"raw": r, "text": plain, "bold": bool(re.fullmatch(r"\s*\*[^*]+\*\s*", r)),
                        "italic": bool(re.fullmatch(r"\s*_[^_]+_\s*", r))})
        return out
    ents = scr.get("entities") or []
    out, pos = [], 0
    for r in text.split("\n"):
        start, end = pos, pos + _u16(r)
        core = r.strip()
        lead = _u16(r) - _u16(r.lstrip())
        cs, ce = start + lead, start + lead + _u16(core)

        def covers(kind: str) -> bool:
            return bool(core) and any(isinstance(e, dict) and e.get("type") == kind and e.get("offset", 1 << 30) <= cs
                                      + _emoji_skip(core) and e.get("offset", 0) + e.get("length", 0) >= ce
                                      for e in ents)
        out.append({"raw": html.escape(r, quote=False), "text": r, "bold": covers("bold"), "italic": covers("italic")})
        pos = end + 1
    return out


def _emoji_skip(core: str) -> int:
    m = EMOJI.match(core)
    return _u16(core[:m.end()].rstrip() + " ") if m else 0


def _whole(raw: str, tags: tuple[str, ...]) -> bool:
    """The line's visible text sits inside one of `tags` (a leading icon may stay outside)."""
    s = raw.strip()
    m = re.match(r"(<tg-emoji[^>]*>.*?</tg-emoji>|[^\s<]{1,4})\s+(?=<)", s)
    if m and EMOJI.search(html.unescape(TAG.sub("", m.group(1)))):
        s = s[m.end():]
    for t in tags:
        if re.fullmatch(rf"<{t}>.*</{t}>", s, re.S) and f"</{t}>" not in s[len(t) + 2:-(len(t) + 3)]:
            return True
    return False


class _RichLines(HTMLParser):
    """Rich HTML -> lines with roles taken from the tags (heading, list item, table row, paragraph)."""
    BLOCK = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "summary", "footer", "figcaption", "pre",
             "blockquote", "caption", "aside", "details"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[dict] = []
        self.cur: dict | None = None
        self.stack: list[str] = []
        self.list_kind: list[str] = []
        self.bold_depth = 0
        self.nonbold_chars = 0

    def _open(self, role: str, tag: str) -> None:
        self._close()
        self.cur = {"role": role, "tag": tag, "text": "", "bold_chars": 0, "chars": 0}

    def _close(self) -> None:
        if self.cur is not None:
            c = self.cur
            text = c["text"].strip()
            if text or c["role"] in ("heading",):
                self.lines.append({"raw": text, "text": text, "role0": c["role"], "tag": c["tag"],
                                   "bold": bool(text) and c["bold_chars"] >= c["chars"] - 1, "italic": False})
            self.cur = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in ("ul", "ol"):
            self.list_kind.append(tag)
        if tag in ("b", "strong"):
            self.bold_depth += 1
        if tag == "br" and self.cur is not None:
            role, t = self.cur["role"], self.cur["tag"]
            self._close()
            self._open(role, t)
        elif tag in self.BLOCK:
            role = ("heading" if tag[0] == "h" and len(tag) == 2 else "rich-item" if tag == "li" else
                    "table-row" if tag == "tr" else "fold" if tag in ("summary", "details") else "paragraph")
            self._open(role, tag)
        elif tag in ("th", "td") and self.cur is not None:
            self.cur["text"] += " | "

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("ul", "ol") and self.list_kind:
            self.list_kind.pop()
        if tag in ("b", "strong"):
            self.bold_depth = max(0, self.bold_depth - 1)
        if tag in self.BLOCK:
            self._close()

    def handle_data(self, data):
        if self.cur is None:
            if not data.strip():
                return
            self._open("paragraph", "#text")
        self.cur["text"] += data
        n = len(data.strip())
        self.cur["chars"] += n
        if self.bold_depth:
            self.cur["bold_chars"] += n

    def close(self):
        super().close()
        self._close()


def rich_lines(rich: dict) -> list[dict]:
    if isinstance(rich.get("html"), str):
        p = _RichLines()
        p.feed(rich["html"])
        p.close()
        return p.lines
    if isinstance(rich.get("markdown"), str):
        out = []
        for r in rich["markdown"].split("\n"):
            s = r.strip()
            if not s:
                continue
            role = ("heading" if s.startswith("#") else "table-row" if s.startswith("|") else
                    "rich-item" if re.match(r"([-*+]|\d+[.)])\s", s) else "paragraph")
            text = re.sub(r"^(#+|[-*+]|\d+[.)])\s*", "", s) if role in ("heading", "rich-item") else s
            bold = bool(re.fullmatch(r"\*\*[^*]+\*\*|__[^_]+__", text))
            out.append({"raw": s, "text": re.sub(r"[*_`]", "", text), "role0": role, "tag": "md", "bold": bold,
                        "italic": False})
        return out
    out: list[dict] = []

    def plain(rt) -> str:
        if isinstance(rt, str):
            return rt
        if isinstance(rt, list):
            return "".join(plain(x) for x in rt)
        if isinstance(rt, dict):
            return plain(rt.get("text", ""))
        return ""

    def walk(blocks) -> None:
        for b in blocks if isinstance(blocks, list) else []:
            if not isinstance(b, dict):
                continue
            t = b.get("type")
            if t == "heading":
                out.append({"raw": plain(b.get("text")), "text": plain(b.get("text")), "role0": "heading",
                            "tag": "block", "bold": False, "italic": False})
            elif t == "paragraph":
                txt = b.get("text")
                bold = isinstance(txt, dict) and txt.get("type") == "bold"
                for ln in plain(txt).split("\n"):
                    out.append({"raw": ln, "text": ln, "role0": "paragraph", "tag": "block", "bold": bold,
                                "italic": False})
            elif t == "list":
                for item in b.get("items", []):
                    texts = [plain(x.get("text")) for x in (item.get("blocks") or []) if isinstance(x, dict)]
                    out.append({"raw": " ".join(texts), "text": " ".join(texts), "role0": "rich-item", "tag": "block",
                                "bold": False, "italic": False})
            elif t == "table":
                for row in b.get("cells", []):
                    txt = " | ".join(plain(c.get("text")) for c in row if isinstance(c, dict))
                    out.append({"raw": txt, "text": txt, "role0": "table-row", "tag": "block", "bold": False,
                                "italic": False})
            else:
                walk(b.get("blocks"))
    walk(rich.get("blocks"))
    return out


# ---------------------------------------------------------------- roles

def _lead_emoji(text: str) -> str:
    m = EMOJI.match(text.strip())
    return m.group(0) if m else ""


def _is_status(mark: str) -> bool:
    return mark.replace("️", "")[:1] in STATUS


def classify(lines: list[dict], rich: bool) -> list[dict]:
    """Give every line a role: title, title-label, section, list-item, fact, price, total, ui-pointer, link,
    sentence (regular); heading, rich-item, table-row, paragraph (Rich)."""
    nonblank = [i for i, ln in enumerate(lines) if ln["text"].strip()]
    first = nonblank[0] if nonblank else -1
    for idx, ln in enumerate(lines):
        t = ln["text"].strip()
        ln["blank"] = not t
        ln["marker"] = ""
        if not t:
            ln["role"] = "blank"
            continue
        emo = _lead_emoji(t)
        bare = t[len(emo):].strip() if emo else t
        nxt = next((j for j in nonblank if j > idx), None)
        words = len(re.findall(r"\w+", bare))
        label_like = bare.endswith(":") and 0 < words <= SECTION_WORDS_MAX and nxt is not None
        m = LIST_MARK.match(t)
        if rich and ln.get("role0") in ("heading", "rich-item", "table-row", "fold"):
            ln["role"] = ln["role0"]
            if ln["role"] == "rich-item" and emo:
                ln["marker"] = emo
            continue
        if rich:  # a Rich paragraph keeps its role: headings and lists are tags there, not guesses
            ln["role"] = "ui-pointer" if UI_POINTER.search(t) else "paragraph"
            if emo:
                ln["lead_emoji"] = emo
            continue
        if idx == first:
            ln["role"] = "title-label" if label_like else "title"
        elif UI_POINTER.search(t):
            ln["role"] = "ui-pointer"
        elif m:
            ln["role"], ln["marker"] = "list-item", m.group("m")
        elif emo and not label_like and not message_patterns.SEPS[":"].match(bare) and words <= 12 \
                and not PRICE.fullmatch(bare.strip()) and not _is_status(emo):
            ln["role"], ln["marker"] = "list-item", emo
        elif label_like or (ln["bold"] and 0 < words <= SECTION_WORDS_MAX and not bare.endswith(".")
                            and not PRICE.search(bare)):
            ln["role"] = "section"
        elif TOTAL.match(bare):
            ln["role"] = "total"
        elif message_patterns.SEPS[":"].match(bare):
            ln["role"] = "fact"
        elif PRICE.search(bare) and words <= 4:
            ln["role"] = "price"
        elif URL.search(bare) and len(URL.sub("", bare).split()) <= 2:
            ln["role"] = "link"
        else:
            ln["role"] = "sentence"
        if emo and ln["role"] != "list-item":
            ln["lead_emoji"] = emo
    return lines


# ---------------------------------------------------------------- analysis

def _stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", text.lower()) if w not in STOP}


def _buttons(params: dict) -> list[dict]:
    rows = ((params or {}).get("reply_markup") or {}).get("inline_keyboard") or []
    return [b for row in rows if isinstance(row, list) for b in row if isinstance(b, dict)]


def analyze(scr: dict) -> dict:
    """{lines, findings, summary} for one screen."""
    rich = scr["kind"] == "rich"
    lines = classify(rich_lines(scr["rich"]) if rich else regular_lines(scr), rich)
    found: list[dict] = []
    where = scr["where"]

    def add(level: str, code: str, msg: str, line: int | None = None) -> None:
        found.append({"level": level, "code": code, "where": where + (f" line {line + 1}" if line is not None else ""),
                      "message": msg})

    if not rich:  # the shared anatomy; a greeting is fine in a dialogue reply, so that one stays a notification rule
        found += [f for f in message_patterns.check_text(scr["text"], parse_mode=scr.get("mode"),
                                                         entities=scr.get("entities"), where=where,
                                                         params=scr.get("params")) if f["code"] != "GREETING"]
    shown = [ln for ln in lines if not ln["blank"]]
    visible_all = "\n".join(ln["text"] for ln in shown)
    no_code = "\n".join(CODE_SPAN.sub(" ", ln["raw"]) for ln in lines)

    # title and sections
    sections = [i for i, ln in enumerate(lines) if ln["role"] in ("section", "title-label")]
    if any(ln["role"] == "title-label" for ln in lines):
        i = next(i for i, ln in enumerate(lines) if ln["role"] == "title-label")
        add("warning", "TITLE_IS_LABEL", f"the first line {lines[i]['text'].strip()!r} labels a section: start with "
            "a title that names the screen (the product, the event, the result)", i)
    if not rich:
        plain = [i for i in sections if lines[i]["role"] == "section" and not lines[i]["bold"]]
        if plain:
            labels = ", ".join(repr(lines[i]["text"].strip()) for i in plain[:3])
            add("warning", "SECTION_LABEL_PLAIN", f"section labels in plain text ({labels}): a bold line of its own, "
                "no colon ('<b>Что внутри</b>'), or a heading in a Rich Message", plain[0])
        nogap = [i for i in sections if lines[i]["role"] == "section" and i > 0 and not lines[i - 1]["blank"]]
        if nogap:
            add("warning", "SECTION_NO_GAP", "a section starts right under the previous one: put a blank line "
                "before each section title, none inside a section", nogap[0])
        if len(sections) >= SECTIONS_NOTE:
            add("note", "SECTIONS_MANY", f"{len(sections)} sections on one regular screen: keep one or two, fold "
                "the optional one into an expandable quote, or move to a Rich Message with headings")
        for i in range(1, len(lines)):
            if lines[i]["blank"] and lines[i - 1]["blank"] and any(not ln["blank"] for ln in lines[i + 1:]):
                add("warning", "DOUBLE_GAP", "two blank lines in a row: one blank line separates groups", i)
                break
    # lists
    runs, cur = [], []
    for i, ln in enumerate(lines):
        if ln["role"] in ("list-item", "rich-item"):
            cur.append(i)
        elif not (rich and ln["role"] == "paragraph" and not ln["text"].strip()):
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    custom_runs = [r for r in runs if sum(1 for i in r if lines[i]["raw"].lstrip().startswith("<tg-emoji")) >= 2]
    for run in runs:
        marks = [lines[i]["marker"] for i in run if lines[i]["marker"]]
        emoji_marks = [m for m in marks if EMOJI.match(m)]
        if run in custom_runs and len(custom_runs) == 1:
            continue  # one list per post may carry the pack's bullet mark (emoji-in-posts.md)
        if len(emoji_marks) >= 2:
            same = len({m.replace("️", "") for m in emoji_marks}) == 1
            if same or not all(_is_status(m) for m in emoji_marks):
                add("warning", "EMOJI_BULLETS", f"list items start with emoji ({''.join(dict.fromkeys(emoji_marks))}): "
                    "emoji are not list markers; '•' for a list, '1.' for steps, a real list in Rich", run[0])
                break
    else:  # the same status mark on every line says nothing: ✅ ✅ ✅ is decoration, ✅ ⏳ ❌ is a status list
        leads = [(i, ln.get("lead_emoji", "").replace("️", "")) for i, ln in enumerate(lines) if not ln["blank"]]
        for (i, a), (_, b) in zip(leads, leads[1:]):
            if a and a == b and _is_status(a) and a not in ("✓", "●", "○"):
                add("warning", "EMOJI_BULLETS", f"every line starts with {a}: a status mark that never changes is "
                    "decoration; '•' for a list, or ✅ ⏳ ❌ only where the states differ", i)
                break
    for run in runs:
        if not rich and len(run) > LIST_MAX:
            add("warning", "LIST_LONG", f"a list of {len(run)} items: keep the 3-5 that decide, merge the rest into "
                "one line or fold them into an expandable quote", run[0])
            break
    # words
    for i, ln in enumerate(lines):
        if ln["role"] == "ui-pointer" or UI_POINTER.search(ln["text"]):
            add("warning", "UI_POINTER", f"{ln['text'].strip()[:50]!r} talks about the interface: cut it, the button "
                "label says what the tap does", i)
            break
    seen_filler = set()
    for i, ln in enumerate(lines):
        for rx, label in FILLER:
            if label not in seen_filler and rx.search(ln["text"]):
                seen_filler.add(label)
                add("warning", "FILLER", f"filler {label} in {ln['text'].strip()[:40]!r}", i)
    # facts and values
    facts = [i for i, ln in enumerate(lines) if ln["role"] == "fact"]
    if not rich and len(facts) >= 2 and not any("<b>" in lines[i]["raw"] or "<strong>" in lines[i]["raw"]
                                                  or lines[i]["bold"] for i in facts):
        add("note", "FACTS_PLAIN", "label: value lines with plain values: bold the values people check "
            "('Amount: <b>255 ₴</b>')", facts[0])
    run_of, run_id = {}, 0
    for i, ln in enumerate(lines):  # a run: neighbouring lines of one role, such as the items of one list
        if i and ln["role"] != lines[i - 1]["role"]:
            run_id += 1
        run_of[i] = run_id
    pairs = [(i, _stems(lines[i]["text"])) for i, ln in enumerate(lines)
             if ln["role"] not in ("blank", "section", "title-label", "heading", "table-row")]
    for a in range(len(pairs)):
        for b in range(a + 1, len(pairs)):
            (ia, sa), (ib, sb) = pairs[a], pairs[b]
            parallel = run_of[ia] == run_of[ib] and lines[ia]["role"] in ("list-item", "rich-item", "fact", "sentence")
            if parallel and lines[ia]["text"].strip() != lines[ib]["text"].strip():
                continue  # items of one list share their wording by design
            if len(sa & sb) >= 3 and len(sa & sb) / min(len(sa), len(sb)) >= 0.6:
                add("note", "REPEATED_FACT", f"lines {pairs[a][0] + 1} and {pairs[b][0] + 1} say much the same: keep one "
                    f"({lines[pairs[b][0]]['text'].strip()[:40]!r})", pairs[b][0])
                break
        else:
            continue
        break
    # price
    price_lines = [k for k, ln in enumerate(shown) if PRICE.search(ln["text"])]
    if price_lines and len(shown) >= 8 and price_lines[0] >= 3 and price_lines[0] >= len(shown) * 2 // 3:
        btn_has_price = any(PRICE.search(str(b.get("text", ""))) for b in _buttons(scr.get("params")))
        at = lines.index(shown[price_lines[0]])
        add("warning", "PRICE_BURIED", f"the price first appears in line {price_lines[0] + 1} of {len(shown)}: it is "
            "what the reader decides on; put it in the subject line"
            + ("" if btn_has_price else " and on the pay button ('Оплатить 990 Kč')"), at)
    if price_lines:
        for b in _buttons(scr.get("params")):
            label = str(b.get("text", ""))
            if (b.get("pay") or PAY_WORDS.search(label)) and not re.search(r"\d", label):
                add("note", "CTA_NO_PRICE", f"the pay button {label!r} has no amount: 'Оплатить 990 Kč' says what the "
                    "tap costs")
                break
    # links, dates, tables
    if URL.search(TAG.sub("", no_code)):
        add("warning", "BARE_URL", "a bare URL in the text: put it on descriptive words (<a href>) or on a url button")
    params = scr.get("params") or {}
    if not rich and scr.get("field") == "text" and scr.get("method") in ("sendMessage", "editMessageText") and \
            (URL.search(no_code) or "<a href=\"http" in scr["text"]) and "link_preview_options" not in params:
        add("warning", "STRAY_PREVIEW", "a link with no link_preview_options: its preview takes over the screen; "
            "set is_disabled, or choose the preview on purpose (url, show_above_text)")
    for i, ln in enumerate(lines):
        if DATE_NUM.search(ln["text"]) and "<tg-time" not in ln["raw"]:
            add("note", "DATE_NUMERIC", f"a numeric date in {ln['text'].strip()[:40]!r}: <tg-time unix=… format=\"D\"> "
                "shows it in the reader's language, or write it in words ('6 января 2027')", i)
            break
    if not rich:
        piped = [i for i, ln in enumerate(lines) if ln["text"].count(" | ") >= 2 or ln["text"].count("\t") >= 2
                 or len(re.findall(r"\S {3,}\S", ln["text"])) >= 2]
        if len(piped) >= 3 and "<pre>" not in scr["text"]:
            add("warning", "PSEUDO_TABLE", f"{len(piped)} lines laid out as columns with spaces or pipes: a real table "
                "in a Rich Message (tables.md), or label: value lines", piped[0])
    # emoji
    title_i = next((i for i, ln in enumerate(lines) if ln["role"] in ("title", "title-label", "heading")), None)
    if title_i is not None:
        emo = _lead_emoji(lines[title_i]["text"])
        if emo and emo.replace("️", "")[:1] in CELEBRATION:
            add("note", "TITLE_ICON_DECOR", f"{emo} in the title is mood, not meaning: a status mark (✅ done) or the "
                "category icon of this screen type, or none", title_i)
    decor = [i for i, ln in enumerate(lines) if ln.get("lead_emoji") and i != title_i
             and not _is_status(ln["lead_emoji"])]
    if decor:
        add("note", "EMOJI_DECOR", "emoji at the start of body lines (" + ", ".join(
            repr(lines[i]["text"].strip()[:24]) for i in decor[:3]) + "): one icon in the title, status marks only "
            "where they carry a status", decor[0])
    # Rich specifics
    if rich:
        structured = any(ln["role"] in ("heading", "rich-item", "table-row", "fold") for ln in lines)
        tags = scr["rich"].get("html") or ""
        # A menu or a prompt sent as a document: a short, flat Rich Message with a keyboard. Drafts are skipped;
        # the final message of a streamed rich draft (an AI answer) may stay Rich, which the note says.
        draft = str(scr.get("method", "")).endswith("Draft") or "Draft" in where
        interactive = bool(_buttons(scr.get("params")))
        media = re.search(r"<(figure|img|blockquote|pre|tg-button|tg-document|tg-map|video|audio)", tags)
        if shown and interactive and not draft and not structured and len(shown) <= 6 and not media:
            add("note", "RICH_FOR_SHORT", f"a Rich Message of {len(shown)} plain lines with buttons: a regular message "
                "does this with less (format-selection.md), unless it ends a streamed rich draft")
        boldp = [i for i, ln in enumerate(lines) if ln["role"] == "paragraph" and ln["bold"]
                 and 0 < len(ln["text"].split()) <= SECTION_WORDS_MAX and not ln["text"].strip().endswith(".")]
        if boldp:
            add("warning", "RICH_HEADING_BOLD", f"{lines[boldp[0]]['text'].strip()!r} is a bold paragraph doing a "
                "heading's job: <h3> (a heading block) in a Rich Message", boldp[0])
    summary = {
        "lines": len(shown), "sections": len(sections), "list_items": sum(len(r) for r in runs),
        "lists": len(runs), "facts": len(facts), "prices": len(price_lines), "buttons": len(_buttons(scr.get("params"))),
        "emoji": len(EMOJI.findall(visible_all)), "surface": "rich" if rich else "regular",
        "suggest": suggest_surface(lines, runs, sections, rich),
    }
    return {"where": where, "kind": scr["kind"], "lines": lines, "findings": found, "summary": summary}


def suggest_surface(lines: list[dict], runs: list, sections: list, rich: bool) -> str:
    """One line: which surface fits these parts, before or after cutting."""
    tableish = sum(1 for ln in lines if ln["role"] == "table-row" or ln["text"].count(" | ") >= 2)
    nonblank = sum(1 for ln in lines if not ln["blank"])
    if tableish >= 3:
        return "rich: rows that share columns are a table (tables.md)"
    if len(sections) > tgscreen.REGULAR_SECTIONS_MAX or nonblank > 20:
        return ("rich: a document with headings; or cut to one or two sections and keep a regular message"
                if not rich else "rich: headings fit this length")
    if rich and nonblank <= 6 and not any(ln["role"] in ("heading", "rich-item", "table-row") for ln in lines):
        return "regular: a short screen needs no document"
    return "regular: title, one or two sections, keyboard under it" if not rich else "rich"


# ---------------------------------------------------------------- code and locale files

PY_EXT = {".py"}
JS_EXT = {".js", ".jsx", ".mjs", ".ts", ".tsx"}
TEMPLATE = re.compile(r"`((?:[^`\\]|\\.)*)`", re.S)
QUOTED_NL = re.compile(r"(['\"])((?:(?!\1)[^\\\n]|\\.)*\\n(?:(?!\1)[^\\\n]|\\.)*\\n(?:(?!\1)[^\\\n]|\\.)*)\1")


def _looks_like_screen(text: str) -> bool:
    lines = [ln for ln in text.split("\n") if ln.strip()]
    wordy = [ln for ln in lines if len(re.findall(r"[^\W\d_]{2,}", ln)) >= 1]
    if len(wordy) < 2:
        return False
    if re.search(r"\b(SELECT|INSERT|UPDATE|CREATE TABLE|def |class |import |function |return |const |=>)\b", text):
        return False
    if text.count("{") > 6 and text.count("{") > len(lines):
        return False  # a code template, not a message
    return len(wordy) >= 3 or bool(TG_TAGS.search(text))


def texts_in_file(path: str) -> list[tuple[int, str]]:
    """(line number, text) of the strings in a source or locale file that look like screens."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            src = fh.read()
    except OSError:
        return []
    ext = os.path.splitext(path)[1].lower()
    found: list[tuple[int, str]] = []
    if ext in PY_EXT:
        try:
            tree = ast.parse(src)
        except SyntaxError:
            return []
        docs = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant):
                    docs.add(id(first.value))
        for node in ast.walk(tree):
            text = None
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                text = node.value
            elif isinstance(node, ast.JoinedStr):
                parts = []
                for v in node.values:
                    if isinstance(v, ast.Constant):
                        parts.append(str(v.value))
                    else:
                        parts.append("{" + (ast.unparse(v.value) if hasattr(ast, "unparse") else "x") + "}")
                text = "".join(parts)
                for v in node.values:  # the parts of an f-string are visited again as constants: skip them
                    docs.add(id(v))
            if text and _looks_like_screen(text):
                found.append((getattr(node, "lineno", 0), text))
    elif ext in JS_EXT:
        for m in TEMPLATE.finditer(src):
            text = re.sub(r"\$\{([^}]*)\}", r"{\1}", m.group(1))
            if _looks_like_screen(text):
                found.append((src.count("\n", 0, m.start()) + 1, text))
        for m in QUOTED_NL.finditer(src):
            try:
                text = json.loads('"' + m.group(2).replace('"', '\\"').replace("\\'", "'") + '"')
            except ValueError:
                continue
            if _looks_like_screen(text):
                found.append((src.count("\n", 0, m.start()) + 1, text))
    elif ext == ".json":
        try:
            doc = json.loads(src)
        except ValueError:
            return []

        def walk(v) -> None:
            if isinstance(v, str):
                if _looks_like_screen(v):
                    probe = json.dumps(v, ensure_ascii=False)[1:41]
                    at = src.find(probe)
                    found.append((src.count("\n", 0, at) + 1 if at >= 0 else 0, v))
            elif isinstance(v, list):
                for x in v:
                    walk(x)
            elif isinstance(v, dict):
                for x in v.values():
                    walk(x)
        walk(doc)
    found.sort(key=lambda lt: lt[0])
    return found


def scan_file(path: str) -> list[dict]:
    """Screen findings (warnings only) for every screen-like text in a code or locale file."""
    out = []
    for lineno, text in texts_in_file(path):
        scr = screen_of_text(text)
        scr["where"] = f"{os.path.basename(path)}:{lineno}"
        res = analyze(scr)
        for f in res["findings"]:
            if f["level"] == "warning":
                out.append({**f, "where": scr["where"]})
    return out


# ---------------------------------------------------------------- doc-level API (tgui check changed)

def check_doc(doc) -> list[dict]:
    found = []
    for scr in screens_of(doc):
        found += analyze(scr)["findings"]
    return found


# ---------------------------------------------------------------- commands

def _load(path: str):
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    if path.endswith(".json") or raw.lstrip().startswith(("{", "[")):
        try:
            return json.loads(raw), raw
        except ValueError:
            pass
    return None, raw


def _print_findings(found: list[dict]) -> None:
    for f in found:
        print(f"{'WARN' if f['level'] == 'warning' else 'NOTE'}: {f['code']} {f['where']}: {f['message']}")
    print(f"{sum(f['level'] == 'warning' for f in found)} warning(s), {sum(f['level'] == 'note' for f in found)} note(s)")


def cmd_parts(args) -> int:
    try:
        doc, raw = _load(args.file)
    except OSError as exc:
        print(f"FAIL: {exc}")
        return 1
    screens = screens_of(doc) if doc is not None else [screen_of_text(raw)]
    if not screens:
        print("FAIL: no message text or rich_message found")
        return 1
    results = [analyze(s) for s in screens]
    if args.json:
        print(json.dumps([{"where": r["where"], "kind": r["kind"], "summary": r["summary"], "findings": r["findings"],
                           "parts": [{"line": i + 1, "role": ln["role"], "marker": ln["marker"], "text": ln["text"],
                                      "element": ELEMENT.get(ln["role"], "")}
                                     for i, ln in enumerate(r["lines"]) if not ln["blank"]]} for r in results],
                         ensure_ascii=False, indent=2))
        return 0
    for r in results:
        s = r["summary"]
        print(f"== {r['where']} ({r['kind']}): {s['lines']} lines, {s['sections']} section(s), {s['list_items']} list "
              f"item(s), {s['facts']} fact(s), {s['prices']} price line(s), {s['buttons']} button(s), {s['emoji']} emoji")
        prev = None
        for i, ln in enumerate(r["lines"]):
            if ln["blank"]:
                print(f"{i + 1:>3}  {'(blank)':14}")
                continue
            mark = f" [{ln['marker']}]" if ln["marker"] else ""
            print(f"{i + 1:>3}  {ln['role'] + mark:14} {ln['text'].strip()[:56]}")
            if ln["role"] != prev:  # one hint per run of the same role
                print(f"     {'':14} -> {ELEMENT.get(ln['role'], '')}")
            prev = ln["role"]
        print(f"surface: {s['suggest']}")
        _print_findings(r["findings"])
    return 0


def cmd_check(args) -> int:
    try:
        doc, raw = _load(args.file)
    except OSError as exc:
        print(f"FAIL: {exc}")
        return 1
    try:
        found = check_doc(doc) if doc is not None else analyze(screen_of_text(raw))["findings"]
    except ValueError as exc:
        print(f"FAIL: {exc}")
        return 1
    if args.json:
        print(json.dumps({"findings": found}, ensure_ascii=False, indent=2))
    else:
        _print_findings(found)
    return 0


def cmd_render(args) -> int:
    try:
        with open(args.spec, encoding="utf-8") as fh:
            spec = json.load(fh)
        if args.surface:
            spec["surface"] = args.surface
        pay = tgscreen.payload(spec, chat_id=spec.get("chat_id", 0))
    except (OSError, KeyError, ValueError) as exc:
        print(f"FAIL: {exc}")
        return 1
    request = {"method": pay["method"], "params": pay["params"]}
    found = check_doc(request)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(request, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    if args.json:
        print(json.dumps({"surface": pay["surface"], "reason": pay["reason"], "payload": request, "findings": found},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"surface: {pay['surface']} ({pay['reason']})")
    for line in tgscreen.outline(spec):
        print("  " + line)
    p = pay["params"]
    print("\n--- " + ("Rich HTML" if pay["surface"] == "rich" else "HTML (parse_mode HTML)"))
    print(p.get("text") or p.get("caption") or p["rich_message"]["html"])
    print("\n--- payload\n" + json.dumps(request, ensure_ascii=False, indent=2))
    _print_findings(found)
    return 0


def cmd_scan(args) -> int:
    found = []
    for path in args.files:
        if os.path.isdir(path):
            for base, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in {".git", "node_modules", ".venv", "venv", "__pycache__", "dist"}]
                for name in files:
                    if os.path.splitext(name)[1].lower() in PY_EXT | JS_EXT | {".json"}:
                        found += scan_file(os.path.join(base, name))
        else:
            found += scan_file(path)
    if args.json:
        print(json.dumps({"findings": found}, ensure_ascii=False, indent=2))
    else:
        _print_findings(found)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parts", help="every part of a screen: role, element, issues")
    p.add_argument("file", help="a draft (text or HTML), a payload JSON, or - for stdin")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_parts)
    p = sub.add_parser("check", help="screen findings for a request, a Rich document or a draft")
    p.add_argument("file", help="a payload JSON, a Rich document, a screen spec, a draft, or - for stdin")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("render", help="a screen spec -> the message and its request")
    p.add_argument("spec")
    p.add_argument("--surface", choices=("auto", "regular", "rich"))
    p.add_argument("--out", help="also write the request to this file, ready for `tgui.py check payload`")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_render)
    p = sub.add_parser("scan", help="screen texts inside .py / .js / .ts / locale .json files")
    p.add_argument("files", nargs="+")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_scan)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    sys.exit(main())
