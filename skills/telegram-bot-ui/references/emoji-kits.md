---
summary: "Premium emoji as interface parts: 2x2 icons, brand logos, bars, stars, checkboxes, toggles, animated parts; text mode per client, the seam, picker order, layouts, the Studio gallery."
verified: "2026-11-30"
bot_api: "10.5"
---

# Emoji kits: icons, bars and screens made of premium emoji

> Labels: **API** = Bot API catalog text (`tgui.py lookup show <Symbol>`), **Client code** = read in the
> open-source clients in Nov 2026 (lib_ui b635328ff7 for Telegram Desktop, Telegram-Android 5fc363df8f,
> Telegram-iOS 24638bc69b, telegram-tt 6a44e56ba8 = Web A, tweb 4cef169d5e = Web K; may change with any release),
> **Observed** = seen in a real client, **Heuristic** = this skill's design rule, **Unverified** = not confirmed.
> Tool: `scripts/emoji_kit.py` (`tgui.py kit …`); animated parts go through `scripts/emoji_mosaic.py`.

## Contents

- [The idea, read from a real screen](#the-idea-read-from-a-real-screen)
- [When a kit fits](#when-a-kit-fits)
- [Use cases: which part for which screen](#use-cases-which-part-for-which-screen)
- [Upgrading existing screens](#upgrading-existing-screens)
- [Text mode, client by client](#text-mode-client-by-client)
- [The seam: cutting an icon for overlapping rows](#the-seam-cutting-an-icon-for-overlapping-rows)
- [Plates, colour and adaptive sets](#plates-colour-and-adaptive-sets)
- [Icon libraries](#icon-libraries)
- [Brand logos](#brand-logos)
- [Bars and dividers](#bars-and-dividers)
- [Stars, checkboxes, radio buttons, toggles](#stars-checkboxes-radio-buttons-toggles)
- [Mini-charts and big digits](#mini-charts-and-big-digits)
- [Animated icons and mosaics inside a screen](#animated-icons-and-mosaics-inside-a-screen)
- [Order in the emoji picker](#order-in-the-emoji-picker)
- [The layout file](#the-layout-file)
- [Showing screens in the Studio](#showing-screens-in-the-studio)
- [Steps](#steps)
- [Someone else's set](#someone-elses-set)
- [Failures](#failures)

## The idea, read from a real screen

A channel post seen on Telegram Desktop (Night theme, Nov 2026) shows the pattern (**Observed**):

- **Items of two lines.** Line 1: two custom emoji, a space, the title. Line 2: two more custom emoji, a
  space, then a subtitle or a bar and a number. A blank line between items; plain paragraphs and an italic
  note between them are ordinary text, a blue title is a `text_link`.
- **The icon is four emoji of one picture:** a rounded dark plate with a light monoline glyph, cut 2x2. Its top
  half starts line 1, its bottom half line 2, so the icon stands beside the two lines like a list tile's leading
  icon. The four tiles read as one because custom emoji in text are as tall as a line or taller and touch side by
  side ([Text mode](#text-mode-client-by-client)).
- **The bar is a row of pieces:** a capsule about 45% of an emoji tall, centred. Its length follows the value:
  1 500 was 4.5 emoji and 2 000 was 6, so the set holds pieces that end at fractions of an emoji (the reference
  pack's first emoji). Its colour was exactly the theme's text colour, consistent with a set made with
  `needs_repainting` (**Observed**; the set itself was not read).

A kit makes all of that from code: one or more custom emoji sets drawn as parts (icons, bar pieces, a divider, a
set icon), a layout file that places them beside text, and the message built from the published ids.

## When a kit fits

**Heuristic.** Status and progress cards, dashboards, plan or price comparisons, an agent's report, a welcome
or about screen, a channel post with a few features. Two to six items in one message; one icon block per line and
at most one bar per line. Not on every screen, not for long lists, not on buttons: a button takes one
`icon_custom_emoji_id` and a quarter of an icon means nothing alone (button icons are `references/emoji-packs.md`).
A kit screen breaks the screen-text heuristic of three custom emoji on purpose; it keeps its intent, one mark per
line.

Same eligibility as any custom emoji (`references/custom-emoji.md`): the bot needs Fragment usernames, or its
owner's Premium in private chats, groups and supergroups; a channel post by a person needs that person's Premium.
Ineligible: Telegram strips the entities silently and the reader sees the fallback emoji, so every kit part has
a fallback that still reads ([Bars and dividers](#bars-and-dividers)). A message of custom emoji **only** is drawn
as big emoji (`references/emoji-mosaic.md`), so a kit screen always has text in it.

## Use cases: which part for which screen

Each part carries one kind of fact; pick by the fact, not by the look (**Heuristic**). The text it replaces stays
as its label, so the line reads without the emoji too.

| The screen says | Part (kit) | Block | Not when |
|---|---|---|---|
| a state: works, warns, failed, waits | status plate: check, alert, x, clock (`status`) | `item` with `plate` | one status alone: one emoji from the bot's pack |
| work going on now | live loader, `stripes`, `segments-live` (`live`) | `item`, `bar` | finished: edit to the static part |
| step 3 of 5, a course, an onboarding | `segments` (`ui`) | `bar` | more than 12 steps: `progress` |
| a share of a whole: quota, disk, budget used | `progress` or `ring` | `bar` | a discount, a rate, a fee: not a share |
| a rating, reviews | `stars` (`controls`) | `bar`; rating buttons with a star icon | |
| things to do, some done | `checks` (`controls`) | `checklist` | every line ticked: list markers, a `•` list |
| settings that are on or off | `toggles` | `toggles`, a keyboard button per row | the state can't change from this screen |
| one choice of several | `radios` | `checklist` with `style: radios` | many options: keyboard buttons |
| a balance, a total, a score, a countdown | big digits (`digits`) | `number` | over about 8 characters; prices in a list |
| a trend, a week by day | `spark`, `columns` (`charts`) | `chart`, an item's `bar` | exact values matter: a table |
| up or down by some % | `delta` | `bar` | |
| a service, payment method, source, integration | its logo (`brands-*`) | `item` | the bot's own identity; marks Simple Icons lacks |
| sections, features, list items with a detail | 2x2 icon (`ui`) | `item` | more than about six items; on buttons |
| a header, a launch, a celebration | a mosaic strip 6x1 | `mosaic` | a big picture: a message of its own |

## Upgrading existing screens

`tgui.py kit suggest <message.html | - | bot-ui/>` reads a message (or every screen of a bot-ui project) and
reports, line by line, the patterns above it found: ticks and empty boxes, radio marks, "Name: on/off", ratings
with a rating word, characters drawn as a bar, "3 of 5", percentages that are shares, +/- changes, a figure alone on
a bold line, brand names at a line start (case as the brand writes it), status emoji, emoji that mean a built-in
glyph followed by a title and a detail, "loading" words. Each finding has its lines, the reason, the kit and a
layout block; `needs` lists the glyphs and logos those kits must hold; `--out` writes one draft layout per
screen, the other lines kept as text. It refuses on purpose: every line ticked is a feature list (make it a `•`
list, `EMOJI_BULLETS` in the screen pass), a discount is not a share, one icon alone is not worth a kit.

1. Eligibility first (`references/custom-emoji.md`): without it the screen keeps its text; say why.
2. `kit suggest`, then drop what does not serve the screen's job (`references/screen-composition.md`).
3. `kit make` the kits it names with what `needs` lists (`--glyphs`, `--collection`); the person picks the
   library and plate first ([Icon libraries](#icon-libraries)).
4. `kit stage` the drafts next to the current screens and let the person approve each in the Studio.
5. Publish, then build the messages from `kit.json` and `ids.json` (`compose`, or the same entities in the
   bot's own builder); keep `callback_data`, routing and every fact; the fallback text still reads.
6. Done: approved in the Studio, `delivered` true on a phone, the screen pass clean.

## Text mode, client by client

When a message has text, each custom emoji is drawn at the reader's text size, centred on its line (**Client
code**):

| Client | Emoji box | Line pitch | Rows of an icon | Side by side |
|---|---|---|---|---|
| Telegram Desktop | round(1.12 x emoji size), 20 px at 100%, 27 at 135% | font height, about 18 px at 100%, 25 at 135% | overlap about 2 px (8-10%) | touch |
| Android | line height x 1.2 | the font's line height (16 dp default), 1 px less with 4+ custom emoji | overlap a sixth (17%) | overlap 1 px |
| iOS | floor(font x 24/17), 24 pt at 17 pt | (ascent + descent) x 1.12, about 22.7 pt | overlap about 1.3 pt (5%) | touch |
| Web A | max(1.25 em, 20 px) | 1.3125 em, 21 px at 16 px | 1 px apart | touch |
| Web K | text size + 4 px, 20 px at 16 px | 21 px | 1 px apart (**Unverified**: from CSS rules, not measured) | touch |

Font metrics (Open Sans, Roboto, SF) were computed outside the clients' code. Two consequences: the two rows of an
icon never meet exactly the same way on two clients, and anything lying on the middle line of an icon (the seam)
is duplicated, hidden or split. `preview` draws each row of this table on a light and a dark theme.

## The seam: cutting an icon for overlapping rows

Every client overlaps the two rows of a 2x2 icon by its own amount (Android 17%, about 18% with four or more custom
emoji; Desktop 7-10%; iOS 5%; web a 5% gap), so no single cut joins exactly on all of them. A plain cut for one
amount hides a strip of the art where a client overlaps more (a gear's hole cut in half) and draws it twice where it
overlaps less (a globe with two equators, a broken check mark).

`make` cuts halfway between them (`--seam balanced`, the default, 0.11 of an emoji, exact on Desktop): the art is
drawn (2 x 100 - 11) px tall and the bottom tiles start 11 px up it. Two things keep the other clients from breaking
the art:

- **The junction row repeats.** The top tiles' last 11 rows repeat the bottom tiles' first row instead of holding
  the art the bottom tiles hold again. A client that overlaps less (iOS, Desktop at 135%) shows part of that strip as a
  straight continuation: the shape grows up to 6 px of 200 there, never doubles.
- **The glyph stays centred.** A client that overlaps more (Android) hides up to 7 rows above the junction, so the
  shape is that much shorter there (a circle's sides get a small notch at the equator, an X's crossing thins). That
  is about 1 px on a phone. Every glyph, logo and digit sits in the middle of its plate. An earlier version moved
  each glyph up or down by up to 10 px of 200 to keep strokes off the junction. The glyphs sat visibly off-centre on
  every client, so the move was dropped (Nov 2026): a glyph off-centre on its plate is a defect, a slightly shorter
  middle is not.

| `--seam` | Share of an emoji | Exact on | Elsewhere |
|---|---|---|---|
| `balanced` (default) | 0.11 | Desktop | Android hides up to 7 rows of 200, iOS repeats the junction row 6 times; nothing doubled |
| `android` / `desktop` / `ios` | 0.167 / 0.08 / 0.054 | that client | larger overlaps hide rows; smaller ones repeat the junction row |
| `web` / `none` | -0.05 / 0 | that client | a plain cut, nothing repeated |

Design rules (**Heuristic**): prefer glyphs without thin horizontal strokes or small holes in the icon's middle
third (a gear's hole comes out a little flatter on Android); never move a glyph off centre to dodge the seam. A plate's edge is vertical there, so
it never shows; the web always shows a 1 px line through the icon, its rows stand apart. Look at the `preview` panels,
the Android and iOS ones above all, for a shape that grows or shrinks oddly.

## Plates, colour and adaptive sets

The plate is the icon's background. The defaults use the house palette, eight tokens (#FFFFFF, #0F172A, #62748E,
#CAD5E2, #155DFC, #00A63E, #E17100, #E7000B), flat, no gradients or shadows:

- **black**: #0F172A plate, white glyph, a #62748E hairline. Without it the plate melts into dark-theme bubbles
  (Desktop Night's bubble is #182533; the reference screen used a lighter hairline for the same reason).
- **white**: #FFFFFF plate, #0F172A glyph, a #CAD5E2 hairline, which keeps it apart from a white bubble.
- **blue** (the one accent: the main item), **green** (done, growing), **amber** (attention, in progress),
  **red** (errors, rarely), **mist** (#CAD5E2, quiet). One plate for every icon of a screen; a status plate only
  where the colour carries the status.
- **none**: the glyph alone, in the adaptive set.

A custom emoji set either keeps its colours or is repainted: `createNewStickerSet` with `needs_repainting`
"must be repainted to the color of text when used in messages" (**API**). So `make` writes two kinds of sets:
fixed colour (plates, coloured bars) and adaptive (`none` plates, glyph-only `inline` icons, text-coloured bars
and the divider), drawn white with transparency so the client paints them in the text colour. Whether
repainting keeps partial transparency (the adaptive track at 30%) is **Unverified**: check a sent message on a
phone. Adaptive bars and dividers are chrome, not icons, so they sit next to fixed-colour icons;
`references/visual-language.md` still holds for icons: one kind per bot.

## Icon libraries

| Library | Licence | Look | Lacks (of the 69 names) |
|---|---|---|---|
| `builtin` | MIT (this skill) | 2 px round stroke, drawn for the kit | none; no download |
| `lucide` | ISC | 2 px round stroke, friendly, a Feather fork | none |
| `tabler` | MIT | 2 px round stroke, a little geometric, the largest set | none |
| `phosphor` | MIT | outlines drawn as fills, rounder and heavier | none |
| `iconoir` | MIT | 1.5 px stroke, light | pie, bot, target, loader |
| `heroicons` | MIT | 1.5 px stroke, crisp | bot, target, hourglass, loader |

`kit fetch <library>` (online) takes the npm package from registry.npmjs.org and keeps only its SVG folder and
licence in `icon-libraries/<library>/`. `kit compare --libraries builtin,lucide,… --plates black,white` draws the
same twelve glyphs per library on each plate, on a light and a dark bubble, at a phone's size: **show it to the
person and let them choose** (library and plate) before `make`. One library per kit: a name the library lacks is
left out, never filled from another. `make` copies the licence into `<kit>/LICENSES/`; credit the library where
the bot credits its design. Own glyphs: `--svg file-or-folder` (any SVG on a square viewBox using path, line,
polyline, polygon, circle, ellipse or rect; no transforms, gradients, text or DOCTYPE).

## Brand logos

`kit fetch simple-icons` (online) takes Simple Icons: about 3 470 single-colour brand marks with each brand's
official colour, the drawings CC0. `kit make --collection ai,dev` draws the collections in
`data/emoji/kit-brands.json` (136 brands: `ai`, `dev`, `social`, `pay`, `crypto`, `work`, `platforms`, `media`,
`shop`; `all`), or `--library simple-icons --glyphs telegram,github` any slug. Plates: `brand` (default: the
brand's colour, the mark white, or dark slate where white would not read), `white` and `black` (the mark keeps its
colour where it stays readable, contrast 2 or more, else the plate's ink), `none` for text-coloured inline logos.
A logo's fallback is its collection's emoji (💬 for messengers, 💳 for payments).

**Trademarks** (**Heuristic**, not legal advice): the marks stay their owners'. Use them to name the service a
line is about (pay with, deployed to, find us on), never as the bot's own identity or to suggest endorsement; keep
the official colour and shape; read the brand's guidelines (`brands.<slug>.guidelines` where Simple Icons lists
them); a catalog or a public pack of logos says so. Brands that asked Simple Icons to remove their marks (OpenAI,
Slack, LinkedIn, Microsoft, Amazon and others, Nov 2026) are absent; never redraw or generate them. Logos are not
generated by an image model: a model draws them wrong and the owner's rules still apply.

## Bars and dividers

All pieces are 100x100 with the band centred, so a bar sits on its text line. Fill counts in quarters of an emoji.

| Style | Pieces | Use |
|---|---|---|
| `value` | `start`, `mid`, `end1`-`end4`, `solo1`-`solo4` | a length for a number: `value`, `max`, `width` (emoji at `max`); 1 500 of 2 000 at width 6 is 4.5 emoji |
| `progress` | `start` / `mid` / `end` x `empty`, `full`, `q1`-`q4` | a track filled to `value` 0-1 over `width` emoji (2 or more) |
| `segments` | `on`, `half`, `off` | separate pills: no join to break on any client |
| `divider` | `rule` | a thin line, `width` emoji |
| `progress-live` | as `progress`; pieces with fill are video | the fill's stripes move: work goes on |
| `stripes` | `start`, `mid`, `end`, all video | busy with no known share (`width` only) |
| `segments-live` | `on`, `half`, `off`, `live` (video) | the next step to fill pulses |

Live pieces are one-second loops at 30 FPS, every piece with the same frames (cut by `emoji_mosaic.make`); the
stripes repeat every 25 px, so a stripe leaving one piece enters the next in the same place. A piece that loads late
starts late and stays out of phase (`references/emoji-mosaic.md`): the stripes then jump at that join, the pulse
still reads. In a bar block or a bar inside an item, `"kit"` names the kit its pieces come from.

Colours: `blue`, `green`, `amber`, `red` (fixed, the track #62748E at 35%, so it blends into either theme) or
`adaptive` (text colour, track at 30%). Fallbacks read as a bar where custom emoji don't show: filled pieces are
🟦 🟩 🟧 🟥 or ⬛, empty ones ⬜, the divider ➖. An icon's fallback is its emoji on the first tile and ▫️ on the
other three, so a notification shows one icon, not four.

Width (**Heuristic**): icon (2) + bar (up to 6) + a short number fits a 360 dp Android chat and a 375 pt iPhone
(Android draws emoji about 23 dp, iOS 24 pt at default sizes); a longer bar goes on a line of its own (`bar`
block, up to 8-10).

## Stars, checkboxes, radio buttons, toggles

The `controls` preset draws them in `amber` (stars), `blue` and `green` (the rest) and in `adaptive` text colour:

| Style | Pieces | In a layout |
|---|---|---|
| `stars` | `full`, `half`, `empty` | a bar `{"style": "stars", "value": 4.5, "max": 5}`, on its own line or beside an item; half-star steps |
| `checks` | `on`, `off`, `mixed` | `{"type": "checklist", "items": [{"text", "done" or "state", "note"}], "strike_done": true}` |
| `radios` | `on`, `off` | `{"type": "checklist", "style": "radios", "items": [...]}`: one choice of several |
| `toggles` | `on.l`, `on.r`, `off.l`, `off.r` | `{"type": "toggles", "items": [{"text", "on"}]}`: a switch two emoji wide |

Adaptive pieces are white with the mark cut out, so the client's text-colour repaint keeps a tick, a knob or a
dot readable on any theme. Fallbacks: ⭐ ✨ ▫️ for a full, half and empty star; ✅ ⬜ ➖; 🔘 ⚪; a toggle is ✅▫️
or ⬜▫️. A piece can be a button's icon: `"icon": "stars/amber:full"` (part name, a colon, the piece), static, so
allowed on buttons; five buttons 1-5 with a star icon rate in one tap (`examples/emoji-kits/screens/15-reviews.json`).

These are pictures, not inputs (**Heuristic**): a press goes to a keyboard button, and the bot edits the message
to the new state. Say the state in words too where it matters (a screen reader reads ⬜ or 🔘, not "off"). Toggles
come first among a set's single pieces, so a switch's two halves never fall on two picker rows.

## Mini-charts and big digits

The `charts` preset (one emoji a piece; `blue`, `green`, `amber`, `adaptive`):

| Style | Pieces | In a layout |
|---|---|---|
| `columns` | `h0`-`h8` | `{"type": "chart", "style": "columns", "values": [21, 24, 19], "max": …}`: a column per value, eight heights, a small value never vanishes |
| `spark` | `a-b`, a and b 0-5 (36) | `"values": [...]` (and `min`, `max`): a line with a light area under it, N values in N - 1 emoji; each piece ends at the height the next one starts |
| `ring` | `r0`-`r8` | `"value": 0.62`: eighths of a ring, a percentage in one emoji |
| `delta` | `up`, `down`, `flat` | `"value": -2.5`: green up, red down, slate flat (one text colour when adaptive) |

A `chart` block is a `bar` block (a line of pieces and a `label`); either goes inside an item as its `bar`, so a
coin's logo stands beside its sparkline. Levels round halves up. Fallbacks: 🟦 or ▫️ for tall or short columns,
〰️ for a sparkline, ⭕ for a ring, ⬆️ ⬇️ ➡️.

The `digits` preset draws 0-9, + − % . , : $ € ₽ two lines tall, each character cut for the seam like a 2x2 icon,
on `black`, `white` and `blue` cards (a scoreboard) and plain in text colour (`none`). `{"type": "number", "plate":
"black", "value": "184 520", "title": "₽", "subtitle": "this week", "icon": …}` puts the top halves on the first
line and the bottom halves under them, the title and subtitle beside; a space stays a text space on both lines,
the same width, so the halves stay aligned. Each character is a whole emoji wide, so a decimal point takes as much
room as a digit: keep big numbers short (up to about 8 characters beside a title on a phone). Fallbacks: keycaps
1️⃣ 2️⃣ on the top tiles, ▫️ under them. In the picker, pairs of characters stand like 2x2 icons.

## Animated icons and mosaics inside a screen

`make` animates the preset's spinner through `emoji_mosaic.make`: frames drawn here, encoded and cut there, so the
four tiles share one frame rate, frame count and timestamps, stay under 64 KB and 3 s, and are checked like a
mosaic (`references/emoji-mosaic.md`, "Keeping the tiles in step"). Motions: `spin` (loaders, refresh, a gear),
`pulse`, `draw` (a check or a trend line drawn on), `blink`, `wiggle` (a bell ringing), `beat` (a heart), `pop`
(a gift appearing). The `live` preset makes twelve of them and every live bar. Rules (**Heuristic**): one or two
animated parts per screen, for a live state (the agent works, a payment is pending); edit the message to the
static parts when the state ends; never on buttons (`BUTTON_EMOJI_ANIMATED`). Tiles with rounded plates carry
transparency and may start a little late on some phones.

A mosaic made with `mosaic make` can stand in a screen as a header or banner (`mosaic` block, with the ids from its
`--save` file). Inside a message with text it is drawn at text size and its rows overlap like an icon's: best one
row (a 6x1 strip has no row seam at all, `examples/emoji-kits/screens/12-launch.json`), at most two with art free
of detail on the row line; a large picture stays a message of its own.

## Order in the emoji picker

People also pick kit emoji by hand (a channel post, a reply). The picker lays each set out in rows of C emoji, a
set always starts a new row, and installed sets of a Premium user are not collapsed; C comes from the panel's width
(**Client code**): 8 on Android below about 405 dp, on iPhones below 420 pt and in Web A and Web K on a computer;
9 in Telegram Desktop's default panel and on wider Android phones; 10 on the largest iPhones; 7 in Web K on a
narrow phone. `make` orders each set for 8 (`--picker-columns`, 0 keeps the drawing order): the top halves of four
icons, then their bottom halves, so every icon shows whole in the commonest picker; bar pieces follow in the order
they are typed (start, middles, end), some filling the last band. With 9 or 10 columns the halves fall apart, still
in order; the set's icon is set by `setCustomEmojiStickerSetThumbnail`, not by the first emoji. Right after the
last emoji is added Telegram sometimes refuses that call (`STICKER_THUMB_INVALID`); `publish` tries again after a
few seconds, and a set left without an icon still works.

## The layout file

`tg-emoji-layout/v1`, blocks in order, a blank line between blocks unless `"gap": false`. Keep the blank line
between two items (or an item and a big number): consecutive lines overlap like the two rows of one icon, so two
2x2 icons on adjacent lines run into each other.

```json
{"schema": "tg-emoji-layout/v1", "blocks": [
  {"type": "item", "icon": "terminal", "plate": "black", "title": "PR: 5 files, 10 tests",
   "bar": {"style": "value", "color": "blue", "value": 1500, "max": 2000, "width": 6}, "subtitle": "~1 500"},
  {"type": "item", "icon": "globe", "plate": "white", "title": "In the browser", "url": "https://example.com",
   "subtitle": "or the app"},
  {"type": "text", "text": "40 000 credits are 80-400 tasks", "italic": true},
  {"type": "bar", "style": "progress", "color": "blue", "value": 0.62, "width": 8, "label": "62%"},
  {"type": "item", "icon": "loader-spin", "plate": "black", "title": "Working", "subtitle": "step 3 of 5"},
  {"type": "divider", "width": 8},
  {"type": "inline", "icon": "bolt", "text": "Out of credits: paused", "bold": true}]}
```

Also `{"type": "mosaic", "path": "banner/", "ids": "banner-pack.json"}`, `{"type": "line", "runs": [...]}`
(runs: `{"part": "<name>", "piece": "<piece>"}`, `{"tile": "s1:12"}` or text with `bold`, `italic`, `url`) and
`{"type": "html", "html": "<h3>…</h3>"}` (markup as written, HTML and Rich HTML only). `"kit"` on the layout, a
block, a bar or a button picks one of several kits (brand logos with bars from a UI kit). `"format": "rich.html"`
makes a Rich Message (`compose --rich`, `sendRichMessage`): lines between blank lines become a `<p>` joined by
`<br>`, custom emoji are `<tg-emoji>` (**API**: Rich HTML takes them), and `<tg-button action="…">` in an html
block places a button inside the document. `"buttons"` are keyboard rows: `{"id", "label", "style", "url", "icon"
(an inline glyph of the kit, a static button icon), "inline": true (only inside the document)}`. Whether Rich
Messages draw custom emoji at the same size as regular text is **Unverified**: look at a sent one. `compose`
refuses more than 100 custom emoji (the clients' `message_animated_emoji_max`, 100 observed), more than 4096
characters (32768 for Rich), and links other than http(s) and tg://. Twenty-five worked screens:
`examples/emoji-kits/` (agent plan and live run, deploy, a Rich portfolio, checkout, socials, onboarding, order,
model choice, poll, team digest, a launch strip, service status, a game level, reviews, a checklist,
settings, a quiz, weekly revenue, coin rates, server load, a match score, a countdown, and an order screen
before and after `kit suggest`).

## Showing screens in the Studio

`tgui.py kit stage <layouts…> --root <folder> --kit ui=<kit> --kit tech=<kit> …` writes `<folder>/bot-ui/`, a
bot-ui project the Studio opens: a gallery screen with a button per layout, each layout a screen (regular or Rich,
its buttons on the keyboard, a way back), every tile copied to `.bot-ui/emoji/<id>.png|webm` with a placeholder
id that starts with 999 and is described in `emoji/library.json`. Placeholder ids are made up for previews and
never reach Telegram; real messages are composed again after `publish`. The folder must be outside the skill's
repository (the Studio refuses projects inside it). Run `py -3 studio/bot-ui.py studio --project
<folder>/bot-ui --open` (build `studio/web` once with `npm run build`). The Studio draws emoji in text at 1.45 em on
a 1.38 line, overlapping rows by about 5% like iOS. The person reviews each screen with "Request a change"
("approve" or "reject: why", saved to the project when its switch is on); read the notes with `tgui.py requests
list --root <folder>` and act on them (`references/bot-ui-projects.md`).

## Steps

1. Decide: a kit (this file), one existing pack for icons (`references/emoji-packs.md`), or someone's set
   ([Someone else's set](#someone-elses-set)). State eligibility first.
2. `tgui.py kit fetch <library>` for each candidate (online; ask first), then `tgui.py kit compare --libraries
   builtin,lucide,tabler,phosphor --plates black,white --out compare/`. Show `compare-black.png` and
   `compare-white.png` and let the person pick the library and plate.
3. `tgui.py kit make --library <pick> --plate <pick> [--glyphs …] --out kit/` (presets:
   `starter` 24 icons, bars, a divider, inline glyphs and a spinner; `live` animated icons and live bars; `all`;
   `bars`; brand logos: `--collection …`). Look at `kit/sheet.html`.
4. Write the screen as `screen.json` (start from `examples/emoji-kits/`); `tgui.py kit preview screen.json --kit
   kit/` and look at every panel: the seam, bar ends, the fallback text. A screen whose blocks or bars name
   another kit (brand logos with bars from `ui`) gets it with `--with ui=kits/ui` on `preview`, `compose` and
   `send`; `--kit` is the one the layout's own `"kit"` names. Several screens for a person to choose
   from: `kit stage` and the Studio ([Showing screens in the Studio](#showing-screens-in-the-studio)).
5. `tgui.py kit publish kit/ --owner <id> --dry-run --bot-username <bot>`, then live after the person's go
   (`TELEGRAM_LIVE=1`, token in an environment variable; `mosaic owner` finds the id). It writes `kit/ids.json`;
   rerunning resumes; exit code 5 means run it again. The default set title is "UI kit via @hlixli": say so or
   pass `--title`.
6. `tgui.py kit send screen.json --kit kit/ --chat <id>` (live): `delivered` true, then the person looks on a
   phone and on Desktop. `compose` (entities) or `compose --html` gives the payload for the bot's code; keep
   `kit.json` and `ids.json` with the bot and build messages from them, never from ids typed by hand.

Done when `check` is clean, the person chose the library and plate, the preview panels were looked at, `delivered`
is true and the message was seen on a phone.

## Someone else's set

`tgui.py kit adopt <set_name> --groups pieces:10,icons:2x2 --out theirs/` (live, read-only) reads a public set's ids
and emoji into a kit: ten single pieces, then 2x2 icons in order. It downloads no sticker file: the artwork stays
its author's (`references/emoji-packs.md`, Licensing). Open `t.me/addemoji/<set>` in Telegram, rename the parts in
`kit.json` to what they show, then `preview` (placeholders), `compose` and `send` as above. An adopted kit is never
published again (`publish` refuses it) and breaks if the author changes or deletes the set: for a product, make
your own kit in the same spirit.

## Failures

| Symptom | Cause | Fix |
|---|---|---|
| Squares or plain emoji instead of the kit | the bot may not use custom emoji there, or the entities were stripped | eligibility (`references/custom-emoji.md`); `send` reports `delivered` false |
| A stroke doubles at an icon's middle on iOS, or a hole is cut in half on Android | the kit was made by an older emoji_kit.py, whose plain cut drew that strip twice or hid it | make it again with the default `--seam balanced`, then publish the new sets |
| An icon looks a little shorter on Android and taller on iOS than on Desktop | the rows overlap by 17-18% on Android and 5% on iOS; the cut is exact for 11% | expected: up to 7 rows of 200 either way, nothing cut through or doubled |
| A thin line through every icon on the web | Web A and K leave 1 px between rows | expected; `--seam web` only for a web-first audience |
| A thin line between tiles in a preview, not in the app | the preview is scaled to fractional pixels: tiles that only touch let the background through their smoothed edges | the art is whole (plates run to the tile edge); overlapping images instead doubles a translucent track's alpha into a dark tick, so the Studio draws a run of still emoji as one canvas on whole device pixels and overlaps rows by 8%; look at a sent message |
| Adaptive bars look solid, no track | repainting dropped the transparency (**Unverified** per client) | use a fixed-colour bar or `segments` |
| Icons a different style or size | glyphs from two libraries, or `--glyph-size` changed between runs | one library per kit; make the kit again |
| `TOO_MANY_EMOJI` | more than 100 custom emoji in one message | fewer items or a narrower bar; split the screen |
| The second line wraps | icon + bar + text wider than the message | `width` 6 or less beside an icon, or the bar on its own line |
| `publish` made a second set | the tiles changed, so the name changed | keep `kit/`; delete the orphan with `mosaic delete <set> --yes` |
| A notification shows ▫️▫️ pairs | the fallback of an icon's other tiles | expected; the first tile carries the icon's emoji |
