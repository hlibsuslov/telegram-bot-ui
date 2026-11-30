---
summary: "The screen pass run on every screen created, changed or reviewed: job, parts and roles, cuts, an element per part, regular or Rich, actions, line breaks, emphasis, check."
verified: "2026-11-30"
bot_api: "10.5"
---

# The screen pass: compose every screen part by part

A **screen** is anything a person reads in the chat: a reply, a menu, an offer, a confirmation, a form
step, a notification, a welcome, a media caption, a Rich document. Screens rarely fail on the API. They
fail on composition: a flat stack of lines, emoji used as bullets, section labels with no hierarchy, the
price at the very bottom, two lines saying the same thing, a sentence that tells the reader to press the
button below. This pass is the base layer of the skill. It runs on **every** create, change or review of
something a user sees, before the specialised pages add their own rules: notifications
(`message-patterns.md`), the first message (`welcome-message.md`), channel posts (`channel-post-design.md`),
tables (`tables.md`), buttons inside a Rich Message (`rich-message-buttons.md`), wording
(`microcopy-and-labels.md`). Tags: **[API]** a Bot API fact · **[Official]** another core.telegram.org
page · **[heuristic]** this skill's design rule.

## Do this, in order

For every screen in scope, and for each of its states (normal, empty, error, done), the answer shows
these steps **[heuristic]**:

1. **Job line.** One sentence: who reads it, at what moment, what they must know, the one thing they do
   next. Name the screen type from §1.
2. **Parts.** Take the screen apart: `tgui.py screen parts draft.txt` (a pasted text, HTML or a request
   JSON) numbers every line and gives it a role, or do it by hand. Show a table: № · part · role ·
   decision (keep, cut, merge, move, fold) · element.
3. **Cut and merge** (§3) until what is left is what the job needs.
4. **Order:** header group (title, subject with the decisive fact), blank line, one or two sections in the
   order the reader decides, blank line, one hint line, the keyboard.
5. **An element per part** (§4): pick it from the whole toolbox, not only bold and emoji.
6. **The surface** (§5): a regular message, a photo caption or a Rich Message, chosen by the parts.
7. **Actions** (§6): keyboard, text link, copy, or a small button inside a Rich document.
8. **Line breaks** (§7) and **emphasis** (§8).
9. **Render and check:** write the screen as a spec and run `tgui.py screen render spec.json --out
   payload.json` (or `tgkit/screen.py` in Python), or keep the project's own builder and run `tgui.py
   check screen payload.json`; texts that live in code or locale files: `tgui.py screen scan <files>`.
   Then `tgui.py check changed`. Say "static checks, not seen in a client".

A one-line reply in a dialogue ("Saved", "Which size?") skips steps 4-8: it is a title or a question,
nothing more. Don't pad it.

## Contents

- [1. Screen types and their skeletons](#1-screen-types-and-their-skeletons)
- [2. Parts and roles](#2-parts-and-roles)
- [3. Cut, merge, fold](#3-cut-merge-fold)
- [4. An element for every part](#4-an-element-for-every-part)
- [5. The surface: regular, caption or Rich](#5-the-surface-regular-caption-or-rich)
- [6. Actions: keyboard, link, copy, small buttons](#6-actions-keyboard-link-copy-small-buttons)
- [7. Line breaks and spacing](#7-line-breaks-and-spacing)
- [8. Emphasis and emoji](#8-emphasis-and-emoji)
- [9. Worked screens](#9-worked-screens)
- [10. Tools and check codes](#10-tools-and-check-codes)
- [11. Self-check](#11-self-check)

## 1. Screen types and their skeletons

Name the type first; it fixes the skeleton **[heuristic]**:

| Type | The reader must… | Skeleton | More |
|---|---|---|---|
| Offer, paywall, product | decide to buy | title = the product · subject = what it is + the price · 3-5 benefits · optional detail folded · hint on delivery · `[Pay {price}]` `[← Back]` | `payments-pipeline.md` |
| Confirmation, success | know it worked, go on | ✅ + the result · the object · 1-2 facts (until, number) · `[the next destination]` | `message-patterns.md` receipt |
| Menu, home | choose where to go | title · one status line · keyboard | `welcome-message.md`, `visual-language.md` §4 |
| List | find one item | title + count and page · ≤ 8 rows · pager | `inline-keyboards.md`, `selection-lists.md` |
| Card, detail | inspect one object | title · subject · facts · status · actions | `data-views.md` |
| Form step | answer one question | "Step 2 of 3 · Field" · earlier answers · the question · options | `navigation-and-flows.md` |
| Report, document, long answer | read, compare, keep | Rich: headings, lists, tables, details | `tables.md`, `data-views.md` |
| Notification | notice, act | one pattern per type | `message-patterns.md` |
| Error, empty state | recover | what happened · what is safe · what to do · one action | `microcopy-and-labels.md` |

## 2. Parts and roles

Every line of a screen has one role. `screen parts` prints them; the names are the same here:

| Role | What it is | Typical form |
|---|---|---|
| `title` | the screen's name, the event or the result | bold first line, one icon at most |
| subject | which object; the decisive fact (price, date, status) | plain line under the title |
| `section` | the label of a group of lines | bold line of its own, no colon |
| `list-item` | one of several things of one kind | `• item`; `1.` when order matters |
| `fact` | a labelled value people check | `Label: <b>value</b>` |
| `price` | what it costs | in the subject and on the pay button |
| `total` | a sum of other lines | folded into the subject or the item it sums |
| `link` | a reference or a destination | words with `<a href>`, or a url button |
| `sentence` | prose: why, what it means | one short line |
| hint (footer) | the consequence, the next step, as-of time | italic last line |
| `ui-pointer` | text about the interface ("press the button below") | cut |
| filler | words that carry nothing ("успешно", "уважаемый") | cut |

## 3. Cut, merge, fold

Minimal is not short for its own sake: every line that stays must do the job of step 1 **[heuristic]**.

| Found | Do | Example (ru) |
|---|---|---|
| Text about the interface | cut; the button label says it | "🫰🏻Нажми на кнопку ниже, чтобы перейти в канал" → button `Открыть канал с тренировками` |
| One fact twice | keep it once, where the reader decides | "Доступ к видео в закрытом канале" and "Автоматическая выдача доступа в закрытый канал" → one line |
| Arithmetic | the result with its parts, once | "30 дней" + "➕7 дней в подарок!" + "Итого 37 дней" → "37 дней доступа: 30 + 7 в подарок" |
| Filler | cut the word | "успешно оформлен" → "открыт"; "Уважаемый клиент," → nothing |
| A list over five items | keep the 3-5 that decide; merge the rest into one line or fold it | five inventory lines → "Гиря 4–6 кг, коврик, роллер, фитнес-резинки, пилатес-мяч", folded |
| Detail only some readers need | fold it (expandable quote, `<details>`) or put it behind a button | "Что понадобится", terms, the full log |
| The bot's name, greetings, sign-offs | cut: the chat header shows who writes | "С уважением, команда" |
| Instructions the keyboard already shows | cut; keep them only for typed input | "Выберите действие" over a menu |

**Budget** of a regular screen: title, subject, at most two open sections, one hint; about 8-10
visible lines with folded parts not counted; at most three emoji. Over budget: cut again, then fold,
then move to a Rich Message (§5), never shrink by dropping a fact the job needs.

## 4. An element for every part

Pick by the part's role, from everything Telegram offers. Regular messages: `regular-formatting.md`;
Rich Messages: `telegram-capabilities.md` **[API]**.

| Part | Regular message (HTML) | Rich Message | Never |
|---|---|---|---|
| Title | `<b>✅ Доступ открыт</b>`: 2-6 words, one icon or none | `<h2>` | a section label as the first line ("Твой курс:"); a period or "!" |
| Subject | plain line: `Курс «Утренний тонус» · 37 дней` | `<p>` under the heading | a second title |
| Decisive fact | in the subject, bold when it is a value | same | at the bottom of the screen |
| Section label | `<b>Что внутри</b>` on its own line, blank line before | `<h3>` | plain text with a colon; a bold paragraph pretending to be a heading in Rich |
| List of one kind | `• item` lines, one marker bot-wide | `<ul><li>` | emoji as markers (✔️ on every line) |
| Steps in order | `1.` `2.` `3.` | `<ol>` | bullets for an order that matters |
| Things to do | `✓` done / `○` to do (a timeline) | task list `- [ ]` / `- [x]` | ✅ on every line |
| Labelled values | `Срок: <b>37 дней</b>` | same lines, or a table when 4+ rows are compared | bold labels and bold values together |
| Items × attributes (compare) | at most a 4×10 `<pre>` grid, else Rich | `<table>` with `<th>`, numbers `align="right"`, `compact` from 4 columns | spaces or pipes aligning columns in plain text |
| Optional detail | `<blockquote expandable>` with a bold first line | `<details><summary>` | the news itself folded |
| Someone's words | `<blockquote>` (expandable over 3 lines) | `<blockquote>`, `<cite>` | the bot's own text in a quote |
| A value to copy | `<code>` (tap to copy) | `<code>` | a code inside a sentence without `<code>` |
| Code, log | `<pre><code class="language-…">` | same | a log in the open body |
| Date or time | `<tg-time unix="…" format="D">6 января 2027</tg-time>` | same | ISO stamps, "06.01.2027" when the reader's language is unknown |
| Old price, cancelled item | `<s>1 490 Kč</s> 990 Kč` | same | strike as decoration |
| Answer revealed on tap | `<tg-spoiler>` | same | anything needed to decide |
| A reference (terms, source) | `<a href="…">условия возврата</a>` in the hint | same | a bare URL; "click here" as link text |
| A user | `<a href="tg://user?id=…">Ирина</a>` | same | a username typed as text when it may be absent |
| Hint, consequence, as-of | `<i>Канал откроется сразу после оплаты.</i>` | `<footer>` | a hint in bold |
| Media | the photo, the screen as its caption (≤ 1024) | `<figure><img src="tg://photo?id=…">` first | a decorative picture that shows nothing |

Facts behind the table **[API]**: `<blockquote expandable>`, `<tg-time>` (9.5+), `<tg-spoiler>`, `<code>`,
`<pre>` with a language are regular HTML; headings, lists, task lists, tables, `<details>` and `<footer>`
are Rich-only. Bold, italic, underline, strikethrough and spoiler may contain other entities (so
`<b><tg-time …>…</tg-time></b>` is valid); `code` and `pre` contain none; block quotes do not nest
**[Official: formatting options]**. `<tg-time>` formats: `r` relative, or `w` weekday, `d`/`D` short/long
date, `t`/`T` short/long time **[Official: date-time entity formatting]**. A date with no time: use 12:00
UTC of that day, so every time zone shows the same date **[heuristic]**.

## 5. The surface: regular, caption or Rich

One screen is one message. Choose its surface by the parts it kept after §3 **[heuristic]**:

| The parts | Surface |
|---|---|
| A title, a subject, one or two short sections, buttons | **regular message**, `parse_mode` HTML (or the project's entities) |
| The same plus one picture that shows the thing itself (the product, the place, the chart) | **photo with the screen as its caption**, ≤ 1024 characters **[API]** |
| A table people compare across columns, or 4+ sections, or a body past ~15 lines after cutting | **Rich Message** (`sendRichMessage`): headings, lists, tables, `<details>`; the keyboard stays under it **[API: reply_markup]** |
| A picture and a table or long text | **Rich Message** with the photo as its first block, not a photo plus a second message |
| A file the user keeps (PDF, CSV) | the document with a short caption; the summary in the caption, not a second message |

`tgkit/screen.py` (`choose_surface`) and `tgui.py screen render` apply this: a `table` block, more than
three open titled sections or more than 15 visible lines move a spec to Rich; `"surface": "regular"` or
`"rich"` in the spec overrides it, for example when the project's SDK has no `sendRichMessage` yet
(`sdk-compatibility.md`). Rich needs Bot API 10.1+ and the client's support; keep a regular fallback for
old clients (`errors-and-fallbacks.md`).

**Mixing surfaces in one flow** is normal: an offer as a regular message, its tariff comparison as a Rich
table, the receipt and the "access granted" as regular messages again. Rules for the transitions:

- Edit in place when the next state is the same kind of message: `editMessageText` for text and Rich
  (`rich_message`), `editMessageCaption` / `editMessageMedia` for media **[API]**. A text message can't
  become a photo: send a new message.
- Whether `editMessageText` turns a regular text message into a Rich one is not stated in the docs
  **[unverified]**: send the Rich screen as a new message, or test on a test bot first.
- A Rich document that grows interactive (a step toggled, a view switched) keeps its keyboard under it;
  buttons inside it only for per-element actions (§6).

## 6. Actions: keyboard, link, copy, small buttons

| The action | Where | Label and look |
|---|---|---|
| The commitment: pay, confirm, book, subscribe | inline keyboard, first row, `style: "primary"` (`success` when it commits) | verb + object + what it costs: `Оплатить 990 Kč`, `Pay ⭐250` |
| The destination: a channel, a site, the app | url / `web_app` button | `Открыть канал с тренировками`; a paid channel gets a personal invite link (`createChatInviteLink` with `member_limit: 1` or `creates_join_request`, and `expire_date`) **[API]** |
| A reference: terms, refund policy, a source | `<a href>` on words in the hint line; `link_preview_options.is_disabled` | `условия возврата`, not "здесь" |
| One value to copy | `<code>` in the text; a `copy_text` button for the value people copy most | `Скопировать промокод` |
| A per-element action inside a Rich document ("mini-buttons"): mark a step done, switch a table's view, explain one total | `RichTextButton` with `style: "link"` after the element, or a row of 2-4 right above the block it switches | one or two words: `Готово`, `Неделя` / `Месяц`, `Почему?`; never the main action (`rich-message-buttons.md` §4-§5) |
| A short explanation of one value | callback + `answerCallbackQuery` text (a toast); the message stays | `Почему такая цена?` |
| Back, menu, pages | keyboard, last row, unstyled | `← Назад` |

At most one `primary` per screen. Labels: ≤ ~24 characters in the longest locale, words before icons,
no emoji-only labels (`buttons-and-styles.md`). Never write in the text what the label already says.

## 7. Line breaks and spacing

Telegram shows every newline as written and wraps long lines itself, so line breaks are structure, not
layout **[heuristic]**:

- **Blank lines** go after the header group, between sections and before the hint. Never inside a
  section, never two in a row, never at the start or the end.
- **One fact per line, one thought per sentence.** Never break a sentence with a newline: on another
  screen width the break lands mid-line.
- **A section label sits directly on its content**, with the blank line above it, not below.
- **Line length:** a fact or a list line of up to ~40 characters fits one row on a phone. Longer: shorten
  the label, or let it be a sentence.
- **Keep together** with a no-break space (U+00A0): a number and its unit or currency (`990 Kč`,
  `37 дней`, `4–6 кг`), digit groups (`12 400`), `№ 12`. Ranges take an en dash: `4–6`. Nothing of this
  inside `<code>`.
- **Separators, one meaning each bot-wide:** `·` joins two short facts on one line (`Курс «…» · 37 дней`),
  `: ` separates a label from its value, `—` opens an aside. No decorative rules (`━━━`, `➖➖➖`) and no
  lines of emoji: they wrap on phones and read as noise.
- Currency and units in the locale's spelling: `990 Kč` (not `Kc`), `1 290 ₽`, `255 ₴`.

## 8. Emphasis and emoji

- **Bold:** the title, section labels, the values people check. At most one bold run per line; a screen
  where everything is bold has no emphasis.
- **Italic:** the hint, the as-of time, an aside. Never a whole paragraph.
- **Code:** values to copy only. **Underline:** almost never (it reads as a link). **Strikethrough:** an
  old price, a cancelled item. **Spoiler:** answers and codes revealed on tap.
- **Emoji:** one icon in the title, a status mark (✅ ⚠️ ❌ ⏳) or the screen type's category mark, or none
  bot-wide; status marks inside timelines; at most one per line and three per screen. Never as list
  markers, never as mood in a title (🥳 🔥 🚀 say nothing about the event), never on a line that also has
  a status mark. Premium emoji follow the same slots (`visual-language.md`, `emoji-packs.md`); one list
  per channel post may carry the pack's bullet (`emoji-in-posts.md`).
- **Kit parts (premium, eligible bots only):** a status card, a dashboard, a checklist, settings, a rating,
  a big figure or a trend can show its facts with premium emoji drawn as interface parts: a 2x2 icon beside
  a title and a detail line, a progress or segment bar, stars, checkboxes, switches, big digits, a sparkline,
  a brand's mark (`emoji-kits.md`, "Use cases"). The part sits where the text marker was and the words stay
  as its label; one icon block and one bar per line. `tgui.py kit suggest` finds the candidates in a message
  or a bot-ui project and drafts the layout; the person approves the drafts in the Studio (`kit stage`).

## 9. Worked screens

Both screens came from a real bot (the course name is changed). Specs and the drafts:
`examples/screens/`; `tests/test_screen_pass.py` checks that every *before* trips the codes below and
every *after* is clean.

### 9.1 An offer

```
Before (18 lines, 14 emoji)                     After (regular message, 7 lines)
Твой курс:                                      Курс «Утренний тонус»                       ← bold
✔️20 мини-комплексов                             20 мини-комплексов по 10 минут · 990 Kč    ← price bold
✔️Короткие тренировки по 10 минут
✔️Работа над мышцами живота и ягодицами          • Пресс, ягодицы и осанка
✔️Улучшение осанки                               • Видео в закрытом Telegram-канале
✔️Доступ к видео в закрытом Telegram-канале      • 37 дней доступа: 30 + 7 в подарок
Доступ к курсу:
✔️30 дней с момента покупки                      ▸ Что понадобится                          ← expandable quote
✔️Автоматическая выдача доступа в закрытый         Гиря 4–6 кг, коврик, роллер,
  Telegram-канал после успешной оплаты             фитнес-резинки, пилатес-мяч
➕7 дней бесплатно в подарок!
                                                Канал откроется сразу после оплаты.        ← italic
Итого 37 дней доступа к тренировкам
Инвентарь для курса:                            [ Оплатить 990 Kč ]                        ← primary
✔️Гиря 4-6 кг … ✔️Пилатес-мяч (5 lines)          [ ← Назад ]
💵 990 Kc
```

| Part | Role | Decision | Element |
|---|---|---|---|
| "Твой курс:" | title-label | replace with a title naming the product | `<b>Курс «Утренний тонус»</b>` |
| 20 мини-комплексов, 10 минут | list-item ×2 | merge into the subject | subject line |
| живот, ягодицы, осанка | list-item ×2 | merge into one item | `• Пресс, ягодицы и осанка` |
| видео в канале / выдача доступа после оплаты | list-item ×2, one fact twice | one item + the hint | `•` item; `<i>` hint |
| 30 дней, ➕7 в подарок, Итого 37 | list-item ×2 + total | one line: result with its parts | `• 37 дней доступа: 30 + 7 в подарок` |
| "Доступ к курсу:", "Инвентарь для курса:" | section ×2, plain | first dissolves, second folds | `<blockquote expandable><b>Что понадобится</b>…` |
| 5 inventory lines | list-item ×5 | merge into one line, folded | paragraph in the fold, `4–6` with an en dash |
| "💵 990 Kc" | price, buried | to the subject and the button; `Kč` | `<b>990 Kč</b>`, `[Оплатить 990 Kč]` |

Checks on the before: `TITLE_IS_LABEL`, `SECTION_LABEL_PLAIN`, `SECTION_NO_GAP`, `EMOJI_BULLETS`,
`PRICE_BURIED`, `HEADER_NOT_BOLD`, `NO_GAP`, `EMOJI_TOTAL`, `BODY_LONG`; notes `SECTIONS_MANY`,
`REPEATED_FACT`, `EMOJI_DECOR`. The after: no findings. Every fact survived; nothing was invented.

### 9.2 Access granted

```
Before                                                 After (regular message)
🥳Доступ к курсу «Утренний тонус» успешно оформлен      ✅ Доступ открыт                     ← bold
Период: 37 дней                                        Курс «Утренний тонус» · 37 дней
Дата окончания: 06.01.2027
Ты получаешь доступ к курсу в закрытом Telegram-канале  Действует до: 6 января 2027         ← bold, <tg-time format="D">
🫰🏻Нажми на кнопку ниже, чтобы перейти в канал           [ Открыть канал с тренировками ]   ← url, primary
   с тренировками
```

The title says the result (status mark ✅ instead of 🥳, "открыт" instead of "успешно оформлен"); the
period joins the subject; the end date is a `<tg-time>` so each reader sees it in their language; the two
sentences about the channel and the button became the button itself, a personal invite link. Checks on
the before: `HEADER_NOT_BOLD`, `NO_GAP`, `UI_POINTER`, `FILLER`; notes `FACTS_PLAIN`, `DATE_NUMERIC`,
`TITLE_ICON_DECOR`, `EMOJI_DECOR`.

### 9.3 The same offer with two tariffs: Rich

Two tariffs compared by access, gift and price are rows × columns, so the screen becomes a Rich Message
with a real table; the inventory folds into `<details>`; the keyboard stays under the document with one
`primary`:

```html
<h2>Курс «Утренний тонус»</h2>
<p>20 мини-комплексов по 10 минут: пресс, ягодицы, осанка</p>
<h3>Тарифы</h3>
<table compact><tr><th>Тариф</th><th>Доступ</th><th>Подарок</th><th align="right">Цена</th></tr>
<tr><td>Старт</td><td>30 дней</td><td>+7 дней</td><td align="right">990 Kč</td></tr>
<tr><td>Курс + поддержка</td><td>90 дней</td><td>+14 дней</td><td align="right">2 490 Kč</td></tr></table>
<details><summary>Что понадобится</summary><ul><li>Гиря 4–6 кг</li><li>Коврик и роллер</li>…</ul></details>
<footer>Канал откроется сразу после оплаты.</footer>
+ keyboard: [Старт · 990 Kč] (primary) / [С поддержкой · 2 490 Kč] / [← Назад]
```

Spec: `examples/screens/offer-tariffs.spec.json` (`tgui.py screen render` picks Rich because of the table).

## 10. Tools and check codes

- `tgui.py screen parts <draft.txt | payload.json>`: every line with its role and the element it should
  get, the suggested surface and the findings. Step 2 of the pass.
- `tgui.py screen render <spec.json> [--surface regular|rich] [--out payload.json]`: a spec of parts →
  the HTML or Rich HTML and the request, checked. Python projects can copy `tgkit/screen.py` instead.
- `tgui.py check screen <payload.json>` (= `screen check`): the findings for a request (regular or Rich),
  a bare Rich document, a spec or a draft. The anatomy codes of `patterns check` run on every regular text.
- `tgui.py screen scan <files or folders>`: the same for message texts inside `.py`, `.js`/`.ts` and
  locale `.json` files (strings of three or more lines, or with Telegram tags; docstrings and SQL skipped).
- `tgui.py check changed` runs the screen check on every changed request file and `screen scan` on every
  changed bot code or locale file; the opt-in Claude Code hook does the same after each edit.

| Code | Level | Finds | Fix |
|---|---|---|---|
| `TITLE_IS_LABEL` | warning | the first line is a section label ("Твой курс:") | a title that names the screen |
| `SECTION_LABEL_PLAIN` | warning | section labels in plain text with a colon | bold line, no colon; `<h3>` in Rich |
| `SECTION_NO_GAP` | warning | a section label right under the previous line | a blank line before it |
| `DOUBLE_GAP` | warning | two blank lines in a row | one |
| `EMOJI_BULLETS` | warning | list items marked with emoji | `•`, `1.`, a Rich list |
| `LIST_LONG` | warning | a list of more than six items | keep 3-5, merge or fold the rest |
| `UI_POINTER` | warning | "нажми на кнопку ниже", "👇", "выберите действие" | cut; the label says it |
| `FILLER` | warning | "успешно", "уважаемый", "данный", "рады сообщить", "просьба" | cut the word |
| `PRICE_BURIED` | warning | the price first appears in the last third of a long screen | subject line and pay button |
| `BARE_URL` | warning | a raw URL in the text | `<a href>` on words or a url button |
| `PSEUDO_TABLE` | warning | columns made of spaces or pipes | a Rich table, or label: value lines |
| `STRAY_PREVIEW` | warning | a link with no `link_preview_options` | `is_disabled`, or a chosen preview |
| `RICH_HEADING_BOLD` | warning | a bold paragraph used as a heading in Rich | `<h3>` |
| `SECTIONS_MANY` | note | three or more sections on a regular screen | keep two, fold one, or Rich |
| `REPEATED_FACT` | note | two lines that say much the same | keep one |
| `FACTS_PLAIN` | note | label: value lines with no value in bold | bold the values people check |
| `DATE_NUMERIC` | note | "06.01.2027" | `<tg-time format="D">` or the date in words |
| `EMOJI_DECOR` | note | emoji leading body lines | title icon and status marks only |
| `TITLE_ICON_DECOR` | note | 🥳 🔥 🚀 in the title | a status or category mark, or none |
| `CTA_NO_PRICE` | note | a pay button without the amount | `Оплатить 990 Kč` |
| `RICH_FOR_SHORT` | note | a short, flat Rich Message with buttons | a regular message |

Plus the anatomy codes shared with notifications: `HEADER_NOT_BOLD`, `HEADER_LONG`, `HEADER_PUNCTUATION`,
`HEADER_ICONS`, `FIRST_LINE_LONG`, `NO_GAP`, `EMOJI_PER_LINE`, `EMOJI_TOTAL`, `DECOR_RULE`, `SHOUTING`,
`SIGN_OFF`, `SEPARATOR_MIX`, `ISO_TIME`, `BODY_LONG`, `LINE_LONG`, `FOOTER_NOT_ITALIC`
(`message-patterns.md` §10). A clean report means the mechanical defects are gone; whether the parts
are the right ones is still step 1 and §3.

## 11. Self-check

- [ ] Each screen has a job line and a type; each part a role and a decision.
- [ ] Nothing talks about the interface; no fact twice; no filler; arithmetic shown once as a result.
- [ ] Title first, bold, the screen's name or result; the decisive fact in the subject.
- [ ] One or two open sections with bold labels and a blank line before each; optional detail folded.
- [ ] Lists use `•` or `1.`; values in bold, copyable values in `<code>`, dates via `<tg-time>`.
- [ ] Tables are real Rich tables; a long or many-section screen is Rich, a short one regular.
- [ ] One `primary` action with its cost or outcome on the label; references as text links with the
      preview off; destinations as url buttons; Back last.
- [ ] No hard breaks inside sentences; numbers keep their units; one separator per meaning.
- [ ] ≤ 3 emoji, none as bullets or mood; the screen reads the same with emoji removed.
- [ ] `tgui.py check screen` (or `screen scan`) has no warnings; `check changed` green; evidence named.

Related: [message-patterns.md](message-patterns.md), [welcome-message.md](welcome-message.md),
[format-selection.md](format-selection.md), [tables.md](tables.md),
[rich-message-buttons.md](rich-message-buttons.md), [microcopy-and-labels.md](microcopy-and-labels.md),
[visual-language.md](visual-language.md), [regular-formatting.md](regular-formatting.md).
