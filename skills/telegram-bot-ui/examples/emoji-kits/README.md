# Emoji kit screens

Twenty-five `tg-emoji-layout/v1` screens that combine kits, a mosaic strip, Rich Message buttons and keyboard buttons
with kit icons, for `scripts/emoji_kit.py` (`tgui.py kit`). Rules and measurements: `references/emoji-kits.md`.

| Screen | Shows |
|---|---|
| `01-agent-plan` | the reference post: 2x2 icons, value bars, a linked title, an italic note |
| `02-agent-working` | live parts: a spinning icon, a pulsing step in a segment bar, a striped bar |
| `03-deploy` | brand logos as pipeline steps, bars from two other kits |
| `04-portfolio` | a Rich Message: heading, coin logos with share bars, a document button |
| `05-checkout` | payment marks, the price on the one primary button |
| `06-socials` | audience bars beside network logos, url buttons |
| `07-onboarding` | steps on two plates, one segment bar, a button with a kit icon |
| `08-order` | status plates for a delivery timeline, a progress bar |
| `09-model-choice` | a provider picker by logo |
| `10-poll` | results on one scale, the winner first |
| `11-team-digest` | work tools by logo, a divider, an inline glyph |
| `12-launch` | an animated 6x1 mosaic strip as the header |
| `13-services` | status plates as the whole message, a striped bar for an open incident |
| `14-level` | an XP bar, a live heart, adaptive bars for secondary stats |
| `15-reviews` | half stars beside a product, the distribution as bars, rating buttons with star icons |
| `16-checklist` | checkboxes with done items struck through, one half done |
| `17-settings` | toggles two emoji wide and radio buttons |
| `18-quiz` | text-colour radio buttons and stars |
| `19-revenue` | a big number on scoreboard cards, a column per day, a delta arrow |
| `20-rates` | coin logos with sparklines |
| `21-server` | rings coloured by threshold, a sparkline of memory |
| `22-score` | a match score on blue cards |
| `23-countdown` | a countdown on white cards, a date in text-colour digits |
| `24-order-before` | an order screen as plain text, as many bots send it |
| `25-order-after` | what `kit suggest` drafts from 24 without hand edits |

Kits the screens name (`"kit"` on the layout, a block, a bar or a button), made with these commands from a folder
that holds `icon-libraries/` (`kit fetch lucide`, `kit fetch simple-icons`):

```text
kit make --preset starter --library lucide --plate black,white --out kits/ui
kit make --preset starter --library lucide --glyphs check,x,alert,clock,info,bolt,trend-up,trend-down --plate green,amber,red,blue --no-inline --no-animated --out kits/status
kit make --preset live --library lucide --plate black --out kits/live
kit make --collection ai,dev --out kits/brands-tech
kit make --collection social,pay,crypto --out kits/brands-money-social
kit make --collection work,platforms,media,shop --out kits/brands-life
kit make --preset controls --out kits/controls
kit make --preset charts --out kits/charts
kit make --preset digits --out kits/digits
mosaic make <a 6x1 clip> --grid 6x1 --out mosaics/launch
```

Into the Studio, with placeholder ids that never reach Telegram (the root must be outside this repository):

```text
kit stage examples/emoji-kits/screens/*.json --root <folder> --kit ui=<folder>/kits/ui --kit status=<folder>/kits/status --kit live=<folder>/kits/live --kit tech=<folder>/kits/brands-tech --kit money=<folder>/kits/brands-money-social --kit life=<folder>/kits/brands-life --kit controls=<folder>/kits/controls --kit charts=<folder>/kits/charts --kit digits=<folder>/kits/digits
py -3 studio/bot-ui.py studio --project <folder>/bot-ui --open
```

Figures in the screens are examples, not data about the brands shown.
