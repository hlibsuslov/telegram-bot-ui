"""Screens built part by part: an element for every part, a surface for the whole screen
(references/screen-composition.md, "the screen pass").

A screen spec names its parts in reading order:

    {
      "title": "Курс «Утренний тонус»",            # the screen's name, the event or the result
      "icon": "",                                     # one icon or none (status or category mark)
      "subject": ["20 тренировок по 10 минут · ", {"b": "990 Kč"}],
      "sections": [                                   # one or two on a regular screen
        {"title": "Что внутри", "block": {"type": "bullets", "items": ["…", "…"]}},
        {"title": "Что понадобится", "fold": true,   # collapsed: optional detail
         "block": {"type": "paragraph", "text": "Гиря 4–6 кг, коврик, роллер"}}
      ],
      "footer": "Канал откроется сразу после оплаты.",  # italic: hint, consequence, as-of time
      "buttons": [[{"text": "Оплатить 990 Kč", "callback_data": "buy:tonus", "style": "primary"}]],
      "photo": "<file_id>",                           # optional: the screen becomes its caption
      "surface": "auto"                               # auto | regular | rich
    }

Text values are a string or a list of spans, so every kind of inline formatting is available and
everything is escaped:

    "plain" | {"b": …} | {"i": …} | {"u": …} | {"s": …} | {"code": …} | {"spoiler": …}
    {"link": "words", "url": "https://…"}            (https, http, tg:// and t.me links only)
    {"time": 1767657600, "format": "D", "text": "6 января 2027"}   (<tg-time>, Bot API 9.5+)
    {"mention": "Ирина", "user_id": 123}             (tg://user?id=…)

Blocks: paragraph, bullets, steps, facts, table, plus every tgkit.notify block (sentence,
timeline, quote, details, code, kpi, progress, grid). `choose_surface` keeps a short screen a
regular message and moves a table, many sections or a long body to a Rich Message; a spec may
force either. Nothing is sent here.
"""
from __future__ import annotations

import html as _html
import re
from typing import Any, Iterable

from . import notify
from .text import escape_html

CAPTION_LIMIT, TEXT_LIMIT, RICH_LIMIT = 1024, 4096, 32768  # API: characters after entity parsing
REGULAR_LINES_MAX = 15        # heuristic: beyond this a regular screen stops being glanceable
REGULAR_SECTIONS_MAX = 3      # heuristic: titled, open sections on one regular screen
GRID_MAX = (4, 10)            # a <pre> grid only as the fallback of a small table (columns, rows)
SAFE_URL = re.compile(r"^(https?://|tg://|t\.me/)", re.I)
INLINE = {"b": "b", "i": "i", "u": "u", "s": "s", "code": "code", "spoiler": "tg-spoiler"}
_TAG = re.compile(r"<[^>]+>")


# ---------------------------------------------------------------- inline spans

def spans(value: Any) -> str:
    """A string or a list of spans -> escaped HTML that regular HTML and Rich HTML both accept."""
    if value is None:
        return ""
    if isinstance(value, (str, int, float)):
        return escape_html(str(value))
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        raise ValueError(f"text must be a string or a list of spans, not {type(value).__name__}")
    out = []
    for span in value:
        if isinstance(span, (str, int, float)):
            out.append(escape_html(str(span)))
        elif not isinstance(span, dict):
            raise ValueError(f"unknown span {span!r}")
        elif "link" in span:
            url = str(span.get("url", ""))
            if not SAFE_URL.match(url):
                raise ValueError(f"link url must start with https://, http://, tg:// or t.me/: {url!r}")
            out.append(f'<a href="{escape_html(url)}">{spans(span["link"])}</a>')
        elif "time" in span:
            fmt = str(span.get("format", "wDT"))
            if not re.fullmatch(r"[rwdDtT]{0,4}", fmt):
                raise ValueError(f"tg-time format {fmt!r}: r (relative) or w, d/D, t/T")
            fallback = span.get("text")
            if not fallback:
                raise ValueError("a time span needs its fallback text (what old clients show)")
            out.append(f'<tg-time unix="{int(span["time"])}" format="{fmt}">{escape_html(str(fallback))}</tg-time>')
        elif "mention" in span:
            out.append(f'<a href="tg://user?id={int(span["user_id"])}">{escape_html(str(span["mention"]))}</a>')
        else:
            key = next((k for k in INLINE if k in span), None)
            if key is None:
                raise ValueError(f"unknown span {span!r}; one of {', '.join([*INLINE, 'link', 'time', 'mention'])}")
            tag = INLINE[key]
            out.append(f"<{tag}>{spans(span[key])}</{tag}>")
    return "".join(out)


def visible(html: str) -> str:
    """Near enough the text a reader sees: tags dropped, entities decoded."""
    return _html.unescape(_TAG.sub("", html))


# ---------------------------------------------------------------- blocks

def _items(block: dict) -> list:
    items = block.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{block.get('type')}: 'items' must be a non-empty list")
    return items


def _facts(block: dict) -> list[tuple[str, str]]:
    """[(label html, value html)]; an item is [label, value] or [label, value, false] (value not bold)."""
    out = []
    for item in _items(block):
        label, value = item[0], item[1]
        bold = item[2] if len(item) > 2 else True
        v = spans(value)
        out.append((escape_html(str(label)), f"<b>{v}</b>" if bold else v))
    return out


def _table(block: dict) -> tuple[list[str], list[list[str]], set[int]]:
    head = block.get("header")
    rows = block.get("rows")
    if not isinstance(head, list) or not isinstance(rows, list) or not rows:
        raise ValueError("table: 'header' and a non-empty 'rows' are required")
    right = set(block.get("right", ()))
    return [str(h) for h in head], [[str(c) for c in r] for r in rows], right


def block_regular(block: dict, lang: str = "en") -> str:
    """One block as regular-message HTML (parse_mode HTML)."""
    kind = block.get("type")
    if kind == "paragraph":
        return spans(block["text"])
    if kind == "bullets":
        more = block.get("more", "")
        return "\n".join([f"{block.get('mark', '•')} {spans(i)}" for i in _items(block)]
                         + ([escape_html(more)] if more else []))
    if kind == "steps":
        return "\n".join(f"{n}. {spans(i)}" for n, i in enumerate(_items(block), 1))
    if kind == "facts":
        sep = escape_html(block.get("sep", ": "))
        return "\n".join(f"{label}{sep}{value}" for label, value in _facts(block))
    if kind == "table":
        head, rows, right = _table(block)
        if len(head) > GRID_MAX[0] or len(rows) > GRID_MAX[1]:
            raise ValueError(f"a {len(head)}x{len(rows)} table needs a Rich Message (surface rich); "
                             f"a regular screen shows at most a {GRID_MAX[0]}x{GRID_MAX[1]} <pre> grid")
        return notify.grid(head, rows, right)
    if kind in notify.BLOCKS:
        return notify.BLOCKS[kind](block, lang)
    raise ValueError(f"unknown block {kind!r}; one of paragraph, bullets, steps, facts, table, {', '.join(notify.BLOCKS)}")


def _lines_p(html_lines: str) -> str:
    return "<p>" + "<br>".join(html_lines.split("\n")) + "</p>"


def block_rich(block: dict, lang: str = "en") -> str:
    """One block as Rich HTML (sendRichMessage rich_message.html)."""
    kind = block.get("type")
    if kind == "paragraph":
        return f"<p>{spans(block['text'])}</p>"
    if kind == "sentence":
        return f"<p>{escape_html(block['text'])}</p>"
    if kind == "bullets":
        more = block.get("more", "")
        return ("<ul>" + "".join(f"<li>{spans(i)}</li>" for i in _items(block)) + "</ul>"
                + (f"<p>{escape_html(more)}</p>" if more else ""))
    if kind == "steps":
        return "<ol>" + "".join(f"<li>{spans(i)}</li>" for i in _items(block)) + "</ol>"
    if kind == "facts":
        sep = escape_html(block.get("sep", ": "))
        return "<p>" + "<br>".join(f"{label}{sep}{value}" for label, value in _facts(block)) + "</p>"
    if kind in ("table", "grid"):
        head, rows, right = _table(block)
        compact = block.get("compact", len(head) >= 4)
        align = ' align="right"'

        def cell(i: int, c: str, tag: str) -> str:
            return f"<{tag}{align if i in right else ''}>{escape_html(c)}</{tag}>"
        trs =["<tr>" + "".join(cell(i, h, "th") for i, h in enumerate(head)) + "</tr>"]
        trs += ["<tr>" + "".join(cell(i, c, "td") for i, c in enumerate(r)) + "</tr>" for r in rows]
        caption = f"<caption>{escape_html(block['caption'])}</caption>" if block.get("caption") else ""
        return f"<table{' compact' if compact else ''}>{caption}{''.join(trs)}</table>"
    if kind == "quote":
        return "<blockquote>" + "<br>".join(escape_html(block["text"]).split("\n")) + "</blockquote>"
    if kind == "details":
        return "<blockquote expandable>" + "<br>".join(escape_html(block["text"]).split("\n")) + "</blockquote>"
    if kind in notify.BLOCKS:  # code, timeline, kpi, progress: their lines in one paragraph
        return _lines_p(notify.BLOCKS[kind](block, lang))
    raise ValueError(f"unknown block {kind!r}")


# ---------------------------------------------------------------- the screen

def _sections(spec: dict) -> list[dict]:
    secs = spec.get("sections", [])
    if not isinstance(secs, list):
        raise ValueError("'sections' must be a list")
    for s in secs:
        if not isinstance(s, dict) or not isinstance(s.get("block"), dict):
            raise ValueError("every section needs a 'block' object")
    return secs


def render_regular(spec: dict) -> str:
    """Header group, a blank line, each section (bold title on its own line, folded ones in an
    expandable quote), a blank line, the italic footer."""
    if not spec.get("title"):
        raise ValueError("a screen needs a 'title': the product, the event or the result")
    lang = spec.get("lang", "en")
    head = notify.header(spec["title"], spec.get("icon", ""))
    if spec.get("subject"):
        head += "\n" + spans(spec["subject"])
    parts = [head]
    for sec in _sections(spec):
        body = block_regular(sec["block"], lang)
        title = f"<b>{escape_html(sec['title'])}</b>\n" if sec.get("title") else ""
        if sec.get("fold"):
            if "<pre>" in body:
                raise ValueError("a folded section can't hold a <pre> grid; keep the grid open or use Rich")
            parts.append(f"<blockquote expandable>{title}{body}</blockquote>")
        else:
            parts.append(title + body)
    if spec.get("footer"):
        parts.append(f"<i>{spans(spec['footer'])}</i>")
    return "\n\n".join(parts)


def render_rich(spec: dict) -> str:
    """The same parts as Rich HTML: <h2> title, <h3> section titles, real lists and tables, a folded
    section as <details>, the footer as <footer>. A photo goes first, bound as tg://photo?id=cover."""
    if not spec.get("title"):
        raise ValueError("a screen needs a 'title': the product, the event or the result")
    lang = spec.get("lang", "en")
    icon = spec.get("icon", "")
    out = ['<figure><img src="tg://photo?id=cover"></figure>'] if spec.get("photo") else []
    out.append(f"<h2>{escape_html(icon) + ' ' if icon else ''}{escape_html(spec['title'])}</h2>")
    if spec.get("subject"):
        out.append(f"<p>{spans(spec['subject'])}</p>")
    for sec in _sections(spec):
        body = block_rich(sec["block"], lang)
        if sec.get("fold"):
            out.append(f"<details><summary>{escape_html(sec.get('title') or '…')}</summary>{body}</details>")
        else:
            out.append((f"<h3>{escape_html(sec['title'])}</h3>" if sec.get("title") else "") + body)
    if spec.get("footer"):
        out.append(f"<footer>{spans(spec['footer'])}</footer>")
    return "\n".join(out)


def choose_surface(spec: dict) -> tuple[str, str]:
    """('regular' | 'rich', reason). The spec's own "surface" wins; otherwise a table, more than
    three open sections or a body too long to glance at moves the screen to a Rich Message."""
    forced = spec.get("surface", "auto")
    if forced in ("regular", "rich"):
        return forced, "set in the spec"
    if forced != "auto":
        raise ValueError(f"surface must be auto, regular or rich, not {forced!r}")
    secs = _sections(spec)
    if any(s["block"].get("type") == "table" for s in secs):
        return "rich", "a table: rows and columns people compare need a real Rich table (tables.md)"
    open_titled = sum(1 for s in secs if s.get("title") and not s.get("fold"))
    if open_titled > REGULAR_SECTIONS_MAX:
        return "rich", f"{open_titled} titled sections: a document with headings, not bold lines"
    html = render_regular(spec)
    limit = CAPTION_LIMIT if spec.get("photo") else TEXT_LIMIT
    if len(visible(html)) > limit:
        return "rich", f"{len(visible(html))} characters: over the {'caption' if spec.get('photo') else 'text'} limit"
    lines = [ln for ln in visible(html).split("\n") if ln.strip()]
    if len(lines) > REGULAR_LINES_MAX:
        return "rich", f"{len(lines)} lines: past what a regular screen shows at a glance; cut first, else Rich"
    return "regular", "a short screen: a regular message keeps it light"


def render(spec: dict) -> dict[str, str]:
    """{"surface", "reason", "html"} for a screen spec."""
    surface, reason = choose_surface(spec)
    return {"surface": surface, "reason": reason,
            "html": render_rich(spec) if surface == "rich" else render_regular(spec)}


def payload(spec: dict, *, chat_id: int | str = 0, sound: str = "ping") -> dict[str, Any]:
    """The request for a screen: sendMessage / sendPhoto with parse_mode HTML, or sendRichMessage.
    sound "silent" sets disable_notification; `buttons` are inline keyboard rows under the message
    (actions live there, also for a Rich Message: references/rich-message-buttons.md)."""
    r = render(spec)
    params: dict[str, Any] = {"chat_id": spec.get("chat_id", chat_id)}
    if r["surface"] == "rich":
        method = "sendRichMessage"
        rich: dict[str, Any] = {"html": r["html"]}
        if spec.get("photo"):
            rich["media"] = [{"id": "cover", "media": {"type": "photo", "media": spec["photo"]}}]
        if len(r["html"]) > RICH_LIMIT:
            raise ValueError(f"{len(r['html'])} characters of Rich HTML, the limit is {RICH_LIMIT}; split the document")
        params["rich_message"] = rich
    elif spec.get("photo"):
        method = "sendPhoto"
        params.update(photo=spec["photo"], caption=r["html"], parse_mode="HTML")
        if len(visible(r["html"])) > CAPTION_LIMIT:
            raise ValueError(f"caption is {len(visible(r['html']))} characters, the limit is {CAPTION_LIMIT}")
    else:
        method = "sendMessage"
        params.update(text=r["html"], parse_mode="HTML")
        preview = spec.get("preview")
        params["link_preview_options"] = {"url": preview, "prefer_large_media": True} if preview else {"is_disabled": True}
        if len(visible(r["html"])) > TEXT_LIMIT:
            raise ValueError(f"text is {len(visible(r['html']))} characters, the limit is {TEXT_LIMIT}")
    if sound == "silent" or spec.get("sound") == "silent":
        params["disable_notification"] = True
    if spec.get("buttons"):
        params["reply_markup"] = {"inline_keyboard": spec["buttons"]}
    return {"method": method, "params": params, "surface": r["surface"], "reason": r["reason"]}


def outline(spec: dict) -> Iterable[str]:
    """The part map of a spec, one line per part, for the answer: part -> element."""
    yield f"title    -> bold first line{' with icon ' + spec['icon'] if spec.get('icon') else ''}"
    if spec.get("subject"):
        yield "subject  -> plain line under the title"
    for sec in _sections(spec):
        kind = sec["block"].get("type")
        where = "folded (expandable)" if sec.get("fold") else "open"
        yield f"section  -> {sec.get('title') or '(no title)'}: {kind}, {where}"
    if spec.get("footer"):
        yield "footer   -> italic last line"
    rows = spec.get("buttons") or []
    if rows:
        yield f"keyboard -> {sum(len(r) for r in rows)} button(s) in {len(rows)} row(s)"
