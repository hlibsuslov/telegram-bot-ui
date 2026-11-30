# bot-ui Studio (optional)

A local editor and toolchain for a bot interface kept as files in the bot's repository
(`bot-ui/`). The skill (`skills/telegram-bot-ui`) works without it; installing the skill does
not copy this folder. Everything here runs offline after dependencies are prepared: no
account, no token, no Telegram connection is needed to edit, simulate or build. The one
exception is opt-in: importing a premium emoji pack by its link sends the pack name to the
telegram-bot-ui resolver (no token needed; `BOT_UI_EMOJI_RESOLVER=off` turns it off), see
[docs/contract.md](docs/contract.md#premium-emoji-library-optional).

Format and rules: [docs/contract.md](docs/contract.md).

## Requirements

- Python 3.12+ (Windows: `py -3`), standard library only for the CLI, the Studio server and
  the raw adapter.
- Node 22.18+ and the npm it ships with (npm 10.9 or newer, npm 11 and 12 included) to build the
  Studio client once (`studio/web`). No pinned npm is needed; if `npm ci` reports a package
  "Missing ... from lock file", the lockfile is stale: report it, don't install another npm.
- aiogram 3.31.0 for the aiogram adapter only:
  `py -3 -m pip install -r skills/telegram-bot-ui/examples/python/sdk_aiogram/requirements.txt`.

## From a clean checkout

```powershell
git clone https://github.com/hlibsuslov/telegram-bot-ui
cd telegram-bot-ui
cd studio/web; npm ci; npm run build; npm run build:artifact; cd ../..
py -3 studio/bot-ui.py init --project ..\my-bot\bot-ui
py -3 studio/bot-ui.py validate --project ..\my-bot\bot-ui
py -3 studio/bot-ui.py simulate --all --project ..\my-bot\bot-ui
py -3 studio/bot-ui.py studio --project ..\my-bot\bot-ui --screen checkout.payment.confirm
```

`studio` prints `http://127.0.0.1:<port>/#/screen/<id>`; it serves only that project, only on
loopback, and stops with Ctrl+C. Saving in the browser writes the screen file in the bot's
repository; `git diff` shows it. Studio drafts live in the browser's local storage, never in
the repository.

The page is served from this checkout's `studio/web/dist`. If that folder lies inside the
repository you open (for example a project-scope install, or a bot kept inside the checkout),
the Studio refuses to serve it, because a repository could ship its own page and the Studio hands
the page a token for its API. Set `BOT_UI_STUDIO_DIR` to the `studio` folder of a checkout you
trust to override.

## Without a reachable port

```powershell
py -3 studio/bot-ui.py export-snapshot --project ..\my-bot\bot-ui --output studio.html
# open studio.html, edit texts and rules, simulate both branches, "Export patch"
py -3 studio/bot-ui.py apply-patch --project ..\my-bot\bot-ui --patch-file bot-ui-patch-demo-shop-1a2b3c4d.json
```

The artifact is one self-contained HTML file (no network, no paths, no widget sources). The
patch is pending until `apply-patch` reports `written`; a patch exported from an older
revision is refused with `REVISION_CONFLICT` (exit 3): export a fresh snapshot
(`export-snapshot --format json`, then "Load snapshot JSON" in the artifact) and redo the edit.

## CLI

The CLI and its core (`skills/telegram-bot-ui/scripts/bot_ui/`) ship with the skill, so an agent runs the same
commands as `tgui.py map <command>` from any install; `py -3 studio/bot-ui.py` is the same CLI in a clone.
Requests for the agent stay in the browser unless you switch on "Also save new requests in the project" on the
Changes page: then each one is also written to `bot-ui/context/requests/` (and goes into git), where the agent
picks it up with `tgui.py requests list`.

| Command | What it does |
| --- | --- |
| `init --project P [--template checkout]` | builds the project in a temp folder next to P, validates, then moves it into place; never overwrites |
| `list`, `show <id>` | screens; one screen by exact ID with file, incoming/outgoing links and rendering per locale |
| `validate` | every diagnostic with code, file and JSON pointer |
| `set <id> <pointer> <value> --expected-revision R`, `patch <id> --patch-file F`, `apply-patch --patch-file F` | the one write path; `--dry-run`, `--rebase` |
| `simulate --scenario S \| --all [--context f=v] [--locale l]` | replays fixtures, prints the trace (`simulated`) |
| `render <id>` | the Bot API request of a screen, structurally checked (`static`) |
| `build [--output D]` | widget builds per language + sendWidget payloads (default `<project>/.bot-ui/build`) |
| `studio`, `export-snapshot` | the two editors |
| `emoji import <t.me/addemoji/name> [--from-json F]`, `emoji icon --slot S --id ID`, `emoji list`, `emoji remove <pack>`, `emoji brief` | premium emoji library (`emoji/library.json`): import a pack by link (through the telegram-bot-ui resolver, no token; or your own token with the resolver off), give emoji meanings, the agent's brief |
| `emoji import-used [--no-icon-map]` | an existing bot's premium emoji: finds the pack of every custom emoji id its screens and code use (`getCustomEmojiStickers`, through the resolver or a bot token), imports those packs and adopts the button icons into the icon map; `import --emoji-packs` does it right after `import` |
| `import --source <bot> [--into D] [--report F] [--emoji-packs]` | builds a project from an existing aiogram bot: screens, keyboards, texts and callbacks, with a report of what needs a person |
| `inventory --source <bot>` | read-only inventory of an existing aiogram bot: commands, callbacks, buttons, texts, proposed screens |

`--json` gives a stable object on stdout; messages for people go to stderr. Exit codes: 0 ok,
1 validation or scenario failure, 2 usage, 3 revision conflict, 4 refused or I/O. In Git Bash
set `MSYS_NO_PATHCONV=1` so `/message/text/ru` is not turned into a Windows path.

## Adapters

`adapters/aiogram_adapter.py` (aiogram 3.31.0) and `adapters/raw_adapter.py` (tgkit, no SDK)
share `adapters/runtime.py`: update -> engine event -> effects -> Bot API requests through an
injected transport. The project is re-read when its revision changes, so a Studio save
reaches the next update without a restart. Replay without network:

```powershell
py -3 studio/adapters/demo_bot.py --project ..\my-bot\bot-ui --replay studio/fixtures/updates/checkout.json
```

A live run needs a separate, approved task: a test bot, `BOT_TOKEN` in the environment outside
the repository, `demo_bot.py --live`, and a fresh check of the target clients. Messages sent
earlier keep their own life cycle: a new screen text applies to new sends and edits; an old
keyboard whose action was removed is answered as stale.

## What each surface does (22.11.2026)

| Scenario | CLI | Studio (localhost) | Artifact | Adapter |
| --- | --- | --- | --- | --- |
| Screens, map, links | list/show | list, map, inspector | list, map | reads |
| Edit text, labels, keyboard, actions, targets, rule | set/patch | edit + save | text + rule, export patch | renders |
| Create a screen / action | patch `create` | yes | no | - |
| Simulate (`/start`, Back, error + retry, loading, input, event, stale, fallback) | simulate | yes (TS engine, parity-tested) | yes | same engine, live |
| Widgets: build, sizes, mock preview, export | build | yes | no | sendWidget |
| Regular HTML / plain | edit, render | edit, safe preview | edit, safe preview | sendMessage / editMessageText |
| MarkdownV2 | render | read-only | read-only | render |
| Rich Messages, entities, media | kept, read-only | read-only with reason | read-only | not rendered (fallback text) |
| Rich Messages as JSON blocks (`InputRichMessage.blocks`) | not supported: no screen format; send blocks from code (`tgkit.rich`) | not supported | not supported | - |
| Streaming answer with Stop | not in v1 | not in v1 | not in v1 | not in v1 |
| Premium emoji packs and icon map | emoji | Emoji page: import by link, pickers in text and buttons, real pictures in previews and the simulator | read-only, pictures inlined | - |
| Find an emoji pack by tags, pick one for the screens | `emoji_packs.py library pick` | Emoji page: filters (style, colour, theme fit, motion), pick for the screens' slots with reasons; online or `--emoji-library-file` | filters and the embedded pick, no network | - |
| Import an existing bot | inventory (aiogram, read-only) | - | - | - |

Levels: `static` (structure and limits checked offline), `simulated` (engine and test
transport), `live` (only after a separately approved run against Telegram; none so far).
