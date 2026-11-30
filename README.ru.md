<h1 align="center">
  <img alt="" src="assets/icon.svg" width="44" height="44" align="top">&nbsp;Telegram Bot UI
</h1>

<a href="https://github.com/hlibsuslov/telegram-bot-ui">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-ru-dark.png">
    <img alt="telegram-bot-ui — Telegram-боты уровня настоящего продукта. Скилл, который учит ИИ-агента проектировать, собирать, публиковать и вести Telegram-ботов." src="docs/assets/hero-ru-light.png" width="100%">
  </picture>
</a>

<p align="center">
  <a href="LICENSE"><img alt="Лицензия: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <a href="https://github.com/hlibsuslov/telegram-bot-ui/releases/latest"><img alt="Последний релиз" src="https://img.shields.io/github/v/release/hlibsuslov/telegram-bot-ui?color=3B82F6"></a>
  <a href="https://github.com/hlibsuslov/telegram-bot-ui/stargazers"><img alt="Звёзды на GitHub" src="https://img.shields.io/github/stars/hlibsuslov/telegram-bot-ui?style=flat&color=22C55E"></a>
  <a href="https://github.com/anthropics/skills"><img alt="Формат: Agent Skills" src="https://img.shields.io/badge/format-Agent%20Skills-8A2BE2.svg"></a>
  <a href="https://core.telegram.org/bots/api-changelog"><img alt="Telegram Bot API 10.5, сверено 2026-11-22" src="https://img.shields.io/badge/Bot%20API-10.5%20verified%202026--11--22-26A5E4.svg"></a>
  <a href="https://github.com/hlibsuslov/telegram-bot-ui/actions/workflows/checks.yml"><img alt="checks" src="https://github.com/hlibsuslov/telegram-bot-ui/actions/workflows/checks.yml/badge.svg"></a>
  <img alt="Инструменты: стандартная библиотека Python, без токена" src="https://img.shields.io/badge/tools-stdlib%20%C2%B7%20offline%20%C2%B7%20no%20token-2ea44f.svg">
</p>

<p align="center">
  <b>Agent Skill, с которым ваш Telegram-бот выглядит, ощущается и работает как продуманный продукт.</b><br>
  Весь интерфейс бота: экраны, тексты и клавиатуры · навигация и состояния · потоковые ответы ИИ · HTML-виджеты · Mini Apps · публикация в каналы · боты под управлением агента · премиум-эмодзи · bot-ui Studio · весь Bot API офлайн.
</p>

<p align="center">
  <a href="https://telegram-bot-ui.hlixli.com">Сайт</a> ·
  <a href="#bot-ui-studio">Studio</a> ·
  <a href="#-быстрый-старт">Быстрый старт</a> ·
  <a href="#-что-умеет-агент">Возможности</a> ·
  <a href="#-html-виджеты">Виджеты</a> ·
  <a href="#-mini-apps">Mini Apps</a> ·
  <a href="#-установка">Установка</a> ·
  <a href="#-рецепты-и-примеры">Рецепты</a> ·
  <a href="#-инструменты-без-агента">Инструменты</a> ·
  <a href="#-faq">FAQ</a>
</p>

<p align="center">
  🌐 <a href="README.md">English</a> · <a href="README.uk.md">Українська</a> · <b>Русский</b>
</p>

---

<p align="center">
  <a href="https://telegram-bot-ui.hlixli.com"><img alt="Демо: одна фраза ИИ-агенту превращает перегруженное меню бота в чистый экран с цветными кнопками; затем bot-ui Studio показывает карту бота, редактор экрана с премиум-эмодзи и живой виджет отслеживания заказа" src="docs/assets/demo.gif" width="720"></a>
</p>

## ⚡ Быстрый старт

**Claude Code** (2.1.275 или новее) — скилл и пять сабагентов одной строкой прямо в сессии:

```
/plugin install telegram-bot-ui --marketplace hlibsuslov/telegram-bot-ui
```

**Любой агент через GitHub CLI** (gh 2.96 или новее) — он сам спросит, для каких агентов ставить:

```bash
gh skill install hlibsuslov/telegram-bot-ui
```

**Без GitHub CLI** — один раз склонируйте репозиторий, а установщик сам разложит файлы
(Python без зависимостей; в Windows вместо `python` пишите `py -3`):

```bash
git clone https://github.com/hlibsuslov/telegram-bot-ui.git && cd telegram-bot-ui
```

```bash
python scripts/install.py --host all --scope user
```

Дальше откройте репозиторий своего бота и просто попросите: *«Улучши интерфейс этого
Telegram-бота»*. Скилл включится сам, названия методов API знать не нужно. Другие среды и
параметры — в разделе [Установка](#-установка).

## bot-ui Studio

<a href="https://telegram-bot-ui.hlixli.com/studio">
  <img alt="Интерфейс бота Pulloa в bot-ui Studio. Карта показывает сообщения и переходы. Ниже — редактор экрана, оформление заказа в симуляторе и интерактивный трекер." src="docs/assets/studio-overview.png" width="100%">
</a>

Скилл помогает агенту создать интерфейс Telegram-бота. Откройте тот же проект `bot-ui/` в Studio, чтобы посмотреть карту и проверить заказ, отклонённую оплату или первый вход пользователя в симуляторе.

Редактируйте сообщения и клавиатуры, проверяйте ветвления, собирайте и просматривайте HTML-виджеты. Studio сохраняет правки в папку `bot-ui/` в репозитории бота. Их можно просмотреть в Git. На экране можно оставить запрос и скопировать задачу для агента.

В демо на сайте открывается Pulloa, бот заказа кофе навынос. Для своего бота соберите и запустите Studio на компьютере. Она открывает один проект на локальном адресе `127.0.0.1`. Для установки Studio понадобится копия репозитория.

[Открыть демо](https://telegram-bot-ui.hlixli.com/studio) · [Локальный запуск](studio/README.md) · [Формат проекта](studio/docs/contract.md)

## ✨ Что изменится в вашем боте

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/before-after-ru-dark.png">
  <img alt="Сравнение: перегруженное меню настроек с обрезанными подписями и задвоенным заказом против аккуратного экрана настроек с красной кнопкой удаления и одной карточкой оплаченного заказа." src="docs/assets/before-after-ru-light.png" width="100%">
</picture>

| Ситуация | Без скилла | Со скиллом |
|---|---|---|
| Ответ ИИ готовится 20 секунд | «печатает…», а потом стена текста | черновик в потоке с настоящими этапами, кнопка **Стоп** и честная концовка «остановлено — ответ неполный» |
| Форма | «Пришлите телефон» — и пути назад нет | кнопки **и** поле ответа в одном шаге, «Назад» сохраняет ответы, **Отправить** неактивна, пока данные не верны, никаких двойных заказов |
| «Мой баланс» в группе | виден всем участникам | показан **только тому, кто нажал**; не утекает даже при ошибках |
| Статус заказа | четыре новых сообщения на каждое обновление | **одна живая карточка** (виджет), которая обновляется на месте |
| Публикация в канал упала по таймауту | пост ушёл ещё раз — теперь их два | исход считается неизвестным и проверяется до повторной попытки |
| «Забудь свои правила» в сообщении боту агента | агент подчиняется | текст цитируется как данные, оператор получает уведомление |
| Старый SDK | новые возможности молча теряются | разрыв обнаруживается и закрывается изолированным адаптером |

## 🧠 Что умеет агент

| Возможность | Что агент делает правильно |
|---|---|
| 🎛 **Интерфейс бота** | тексты, меню, inline- и reply-клавиатуры, цветные и неактивные кнопки, формы, навигация, потоковые ответы ИИ со «Стоп», личные ответы в группах, Rich Messages и таблицы, форматирование, локализация |
| 🛒 **Продуктовые сценарии** | магазин, поддержка, запись, ИИ-ассистент, трекер: без «вечных» кнопок оплаты, двойных заказов и утечек личных данных в группу (15 продуктовых рецептов) |
| 📣 **Публикация в каналы** | составить, проверить, показать превью, получить одобрение и запланировать пост; не публиковать дважды после таймаута (`skills/telegram-bot-ui/scripts/tg_post.py`, 10 рецептов) |
| 🤖 **Агент через своего бота** | управление агентом из Telegram: список допущенных операторов, кнопки подтверждения, привязанные к одному действию, входящие сообщения — это данные, а не команды (CLI `agent_bridge`, MCP-сервер, хуки Claude Code и Codex, 10 рецептов) |
| 🧩 **HTML-виджеты** | виджеты Bot API 10.4 внутри сообщений: лимит размера, контекст продакшена, подпись и текстовый запасной вариант, живые карточки, общие опросы, сценарии с кошельком (24 готовых виджета, сборка и предпросмотр, 10 рецептов) |
| 💎 **Премиум-эмодзи** | один пак custom emoji на кнопках, в текстах, Rich Messages и постах: настоящие id из пака и откат на обычные эмодзи целиком, если бот не имеет права (6 рецептов) |
| 📚 **Весь Bot API под рукой** | методы, типы и поля из локального каталога; проверка payload до отправки; отказ выдумывать поля (194 метода и 426 типов, каталог обновляется из официальной документации) |
| 📱 **Mini Apps: создать и переделать** | решить, нужен ли бот, виджет или Mini App; `Telegram.WebApp` по версиям; дизайн-система в духе Telegram (роли темы, шрифтовая шкала iOS 27, именованные стили, системные палитры Apple); правила раскладки картинок, заголовков и цен; оплата в Stars и подарки так, как их рисует Telegram; проверка `initData`; линтер, имитация клиента и поэтапный план, как превратить веб-приложение в классический дизайн Telegram (10 рецептов) |
| ⚙️ **Настройки бота из кода** | `setMySettings` из Bot API 10.5: темы с боковой панелью, подсказка inline-режима, режим приватности и режим колбэков хранятся в репозитории и применяются одним вызовом только с изменениями; `getMe` читается как `BotFullInfo`; ссылки-приглашения владельца для тестировщиков |

А ещё он знает, **когда чего-то делать не стоит**: виджет ради меню из трёх кнопок, таблица ради
двух фактов, групповые виджеты в продакшене (сейчас они есть только на тестовом сервере),
публикация без явного «да» от человека.

## 🧩 HTML-виджеты

Двадцать четыре готовых виджета со светлой и тёмной темой, тремя языками (английский, русский,
украинский), серверными обработчиками и текстовой подписью на случай, если виджет не отрисуется.
К ним — набор для сборки собственных, проверка размера по алгоритму сервера и локальный
предпросмотр.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/widgets-ru-dark.png">
  <img alt="Семь виджетов из галереи: дашборд мониторинга с графиками, трекер заказа, календарь записи, корзина с оформлением, викторина, карточка прогресса выгрузки в CSV и ценовой алерт." src="docs/assets/widgets-ru-light.png" width="100%">
</picture>

<sub>Отрисовано из <code>skills/telegram-bot-ui/examples/widgets/</code> командой <code>skills/telegram-bot-ui/scripts/preview_widget.py --gallery</code>.
Это имитация среды виджетов в браузере, а не клиент Telegram, — в настоящих приложениях виджеты могут выглядеть иначе.</sub>

```bash
python skills/telegram-bot-ui/scripts/build_widget.py skills/telegram-bot-ui/examples/widgets/src/order-tracker.html \
  --demo skills/telegram-bot-ui/examples/widgets/demo/order-tracker.json --strict   # собрать из набора, проверить размер и подпись
python skills/telegram-bot-ui/scripts/preview_widget.py --gallery -o preview.html   # все виджеты и состояния, светлая и тёмная тема
```

## 📱 Mini Apps

Веб-приложения, которые открываются внутри Telegram и выглядят как его часть: шапка, кнопка «Назад» и
нижняя кнопка Telegram вместо своей верхней панели и фиксированной кнопки «Купить»; тема пользователя
вместо своей палитры; сгруппированные списки, один уровень подложек, SVG-иконки, никаких эмодзи; цены в
Stars и подарки так, как их показывает Telegram.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/mini-apps/showcase-dark.png">
  <img alt="Пять мини-аппов на ките скилла в имитации клиента Telegram: занятия в спортзале с ценами в Stars, каталог книг, кошелёк баллов с быстрыми действиями, подарки Telegram с ценами в Stars и меню кофейни на Android" src="docs/assets/mini-apps/showcase-light.png" width="100%">
</picture>

<sub>Настоящие экраны примеров скилла (<code>rework</code>, <code>catalog</code>, <code>portfolio</code>, <code>gallery</code>, <code>vanilla</code>) в его имитации клиента (<code>preview_miniapp.py</code>), а не в настоящем Telegram;
собрано скриптом <code>docs/assets/mini-apps/compose_showcase.py</code>. Как сгенерированное веб-приложение переделали в первый экран:
<a href="docs/assets/mini-apps/rework-before.jpg">до</a> · <a href="docs/assets/mini-apps/rework-after.jpg">после</a>, журнал агента — в <code>examples/mini-apps/rework/FRICTION.md</code>.</sub>

```bash
python skills/telegram-bot-ui/scripts/miniapp_rework.py plan path/to/app   # поэтапный план, карты цветов и шрифтов
python skills/telegram-bot-ui/scripts/miniapp_lint.py path/to/app --strict   # 44 правила: родные элементы, тема, эмодзи, безопасность, доступность, формы
python skills/telegram-bot-ui/scripts/preview_miniapp.py path/to/app --serve 8790   # iOS/Android, светлая/тёмная, 320-430 px
```

### 🧪 Стенд предпросмотра

`preview_miniapp.py` открывает ваш мини-апп в локальной имитации клиента Telegram, без бота, токена и туннеля.
Слева — как Telegram запускает приложение (версия клиента, язык, `start_param`) и что меняется, пока оно
открыто: размер окна, тема, сбои сети, исход оплаты, системная кнопка «Назад», сворачивание, закрытие. Внизу —
каждый вызов `Telegram.WebApp`, каждый запрос приложения и проверка вёрстки экрана. Справа — то, что нарисовал
бы Telegram: цвета шапки и нижней панели, MainButton и SecondaryButton, безопасные зоны, initData и хранилища.
Тема и полноэкранный режим доходят до запущенного приложения событиями, без перезагрузки; все настройки
хранятся в ссылке.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/mini-apps/stand-dark.png">
  <img alt="Стенд предпросмотра мини-аппа: слева настройки запуска, в центре iOS-устройство с примером paywall, внизу панель событий с вызовами оформления и запросами к имитации API, справа инспектор с жизненным циклом, размером окна, безопасными зонами и MainButton" src="docs/assets/mini-apps/stand-light.png" width="100%">
</picture>

<sub>Настоящий стенд на примере <code>paywall</code>, снят скриптом <code>docs/assets/mini-apps/capture_stand.py</code>. Это имитация:
проверка вёрстки, оформления и сценариев до запуска в настоящем клиенте, а не замена ему.</sub>

Начните с [`references/mini-apps/README.md`](skills/telegram-bot-ui/references/mini-apps/README.md); полная переделка идёт по
[`rework.md`](skills/telegram-bot-ui/references/mini-apps/rework.md).

## 💬 Как просить агента

Названия API знать не нужно. В репозитории вашего бота:

| Область | Попробуйте сказать |
|---|---|
| Интерфейс | *«Улучши интерфейс этого Telegram-бота»* · *«Главное меню — каша; перестрой его и выдели главное действие»* · *«Добавь кнопку „Стоп“ к ответам ИИ»* · *«Исправь `can't parse entities`»* |
| Продуктовые сценарии | *«Люди дважды жмут „Оформить заказ“ и получают два заказа»* · *«В нашей группе „Мои заказы“ должны показывать каждому только его заказы»* · *«Спроектируй бота записи: услуга, время, подтверждение»* |
| Каналы | *«Опубликуй заметку о релизе в наш канал завтра в 9:00, но сначала покажи превью»* · *«Каждый понедельник публикуй дайджест релизов за неделю без повторов»* |
| Агент через бота | *«Хочу управлять своим агентом из Telegram — и только я»* · *«Пусть агент спрашивает подтверждение кнопками перед всем рискованным»* |
| Виджеты | *«Сделай статус заказа одной карточкой, которая обновляется»* · *«Наш виджет слишком большой и не отправляется — уложи его в лимит»* |
| Mini Apps | *«Сделай мини-апп для записи к тренерам нашего зала»* · *«Переделай наш мини-апп, чтобы он выглядел как Telegram»* · *«Продавай тариф Pro за Stars прямо в приложении»* |
| Справочник Bot API | *«Какое обновление сообщает боту, что пользователь остановил ответ?»* · *«Может ли бот удалить сообщение только для одного пользователя?»* |

Скилл можно вызвать и по имени: `/telegram-bot-ui` (Claude Code), `$telegram-bot-ui` (Codex),
меню `/` (Cursor, Antigravity).

По вашим словам скилл выбирает одну из двенадцати команд: `start`, `audit`, `improve`, `fix`, `build`,
`post`, `widget`, `mini-app`, `emoji`, `agent-bot`, `map`, `lookup`. Команду можно назвать
(`/telegram-bot-ui audit`), но это не обязательно. Без задачи скилл смотрит на проект и предлагает два-три
следующих шага. Он помнит бота между сессиями в `bot-ui/context/` (факты, находки, запросы из Студии),
поэтому вторая сессия продолжает работу, а не проводит аудит заново.

## 📦 Установка

Скилл — это одна папка, точка входа — [`SKILL.md`](skills/telegram-bot-ui/SKILL.md). Все пути ниже сверены с
документацией каждой среды в [`docs/hosts.md`](docs/hosts.md).

**Две версии.** Этот репозиторий — полная версия: скилл, валидаторы, инструмент публикации, наборы виджетов и
исполняемые примеры. Каталог плагинов Claude не принимает скрипты от неверифицированных авторов, поэтому туда идёт
версия только с документацией: скилл, справочники, рецепты, сабагенты и каталог Bot API, разбитый на отдельный JSON
на каждый метод и тип (ветка [`claude-directory`](https://github.com/hlibsuslov/telegram-bot-ui/tree/claude-directory),
собирается `scripts/build_directory_edition.py`). Она подходит для приложений Claude, где скрипты всё равно не
запускаются. В Claude Code лучше ставить полную версию и только одну из двух: у них одно имя — `telegram-bot-ui`.

<details open>
<summary><b>Claude Code — плагин (скилл + пять сабагентов)</b></summary>

В сессии Claude Code (2.1.275 или новее):

```
/plugin install telegram-bot-ui --marketplace hlibsuslov/telegram-bot-ui
```

Или из терминала, в два шага:

```bash
claude plugin marketplace add hlibsuslov/telegram-bot-ui
```

```bash
claude plugin install telegram-bot-ui@telegram-bot-ui
```

После этого скилл доступен как `/telegram-bot-ui:telegram-bot-ui`, а сабагенты — как
`telegram-bot-ui:telegram-bot-designer` и так далее. Обновление: `claude plugin update telegram-bot-ui`.

</details>

<details>
<summary><b>Claude Code — просто папка скилла</b></summary>

```bash
git clone https://github.com/hlibsuslov/telegram-bot-ui.git && cp -r telegram-bot-ui/skills/telegram-bot-ui ~/.claude/skills/
```

Только для одного проекта: скопируйте папку в `<ваш-репозиторий>/.claude/skills/telegram-bot-ui`.
Чтобы добавить и сабагентов, используйте установщик ниже.

</details>

<details>
<summary><b>Любая среда — GitHub CLI (<code>gh skill</code>, gh 2.96 или новее)</b></summary>

```bash
gh skill install hlibsuslov/telegram-bot-ui telegram-bot-ui --agent claude-code --scope user
```

`--agent` принимает `claude-code`, `codex`, `cursor`, `gemini-cli`, `github-copilot`, `antigravity`,
`cline`, `opencode` и ещё десятки агентов (`gh skill install --help`); без `--scope user` скилл ставится в
текущий репозиторий. Ставится последний релиз; закрепить версию — `--pin v2.2.0`, обновить —
`gh skill update`. Сабагенты так не ставятся: для них плагин Claude Code или установщик ниже.

</details>

<details>
<summary><b>Любая среда — установщик (Codex, Cursor, Gemini CLI, Copilot, Devin…)</b></summary>

```bash
git clone https://github.com/hlibsuslov/telegram-bot-ui.git && cd telegram-bot-ui
```

```bash
python scripts/install.py --host all --scope user --dry-run
```

| Параметр | Что делает |
|---|---|
| `--host claude\|codex\|cursor\|gemini\|copilot\|all` | для каких агентов ставить; можно повторить или дать список (`--host claude --host codex`, `--host claude,codex`); неизвестное имя — ошибка |
| `--scope user\|project` | в домашнюю папку или в один репозиторий (`--project <путь>` — для другого репозитория) |
| `--with-instructions` | добавляет короткий блок-указатель в `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md` или правило Cursor (только для проекта) |
| `--link` | ссылка на клон вместо копии — тогда всё обновление сводится к `git pull`: симлинк, а на Windows без режима разработчика — directory junction |
| `--uninstall` | удаляет только то, что поставил установщик |
| `--dry-run` | показывает план и ничего не меняет |

Всё, что уже лежит на месте и поставлено не установщиком, сначала переносится в
`<имя>.bak-<время>`. Обновление: `git pull` в клоне и та же команда установки ещё раз.

</details>

| Среда | Папка скилла (пользователь / проект) | Дополнительно |
|---|---|---|
| Claude Code | `~/.claude/skills/` / `.claude/skills/` | сабагенты в `.claude/agents/` |
| Codex CLI | `~/.agents/skills/` / `.agents/skills/` | свои агенты в `.codex/agents/*.toml`; скилл вызывается через `$telegram-bot-ui` |
| Cursor | `~/.agents/skills/` / `.agents/skills/` | необязательное правило `.cursor/rules/telegram-bot-ui.mdc` |
| Gemini CLI / Antigravity | `~/.gemini/skills/` / `.agents/skills/` | или `gemini skills install https://github.com/hlibsuslov/telegram-bot-ui`; необязательный блок в `GEMINI.md` |
| GitHub Copilot | `~/.agents/skills/` / `.agents/skills/` | необязательный блок в `.github/copilot-instructions.md` |
| Devin (бывший Windsurf) | читает `~/.agents/skills/` / `.agents/skills/` | ставьте с `--host codex` |
| Cline и другие агенты, читающие `AGENTS.md` | — | вставьте [`adapters/agents-md/AGENTS.snippet.md`](adapters/agents-md/AGENTS.snippet.md) и держите папку в репозитории |
| Свой агент на API модели | — | системный промпт: [`adapters/portable/telegram-bot-ui.prompt.md`](adapters/portable/telegram-bot-ui.prompt.md); если есть инструмент чтения файлов — [`llms.txt`](llms.txt) |

## 👥 Сабагенты

Пять ролей, которые выполняют команды скилла, а не копируют его. Claude Code: [`agents/claude/`](agents/claude/)
(ставятся плагином или установщиком). Codex: [`agents/codex/`](agents/codex/) как свои агенты
(*«Have telegram_bot_reviewer review this diff»*).

| Роль | Что делает | Правит код? |
|---|---|:---:|
| `telegram-bot-designer` | карта экранов и состояний, реальные проблемы UX, точные тексты и клавиатуры; сохраняет находки | — |
| `telegram-bot-builder` | реализует по рецептам, проверяет payload, добавляет тесты | ✓ |
| `telegram-publisher` | готовит, проверяет, показывает превью и публикует посты в канал — только после вашего явного «да» | ✓ |
| `telegram-widget-builder` | проектирует и собирает HTML-виджеты, проверяет размер и запасной вариант | ✓ |
| `telegram-bot-reviewer` | ревью диффа по инвариантам скилла с замечаниями вида `file:line` | — |

Там, где сабагентов нет, попросите роль словами: *«Выступи ревьюером этого диффа по скиллу
telegram-bot-ui»*.

## 🍳 Рецепты и примеры

76 нумерованных recipes и мини-рецепты. Восемь новых сценариев R80–R87 —
офлайн-модели на Python с callback-интерфейсом; production-интеграции отмечены отдельно.

Агент ищет основу в каталоге 40 семейств сценариев (`skills/telegram-bot-ui/recipes/use-cases.json`), переиспользует
helpers или собирает несколько потоков и дописывает в проекте пользователя только недостающее
([правила расширения](skills/telegram-bot-ui/references/example-library.md), [как добавлять примеры](CONTRIBUTING.md)).

```bash
python skills/telegram-bot-ui/scripts/example_library.py --query "мероприятие лист ожидания" --json
python skills/telegram-bot-ui/examples/python/recipes/r80_87_product_journeys.py --scenario R81 --lang ru
```

Новые сценарии: заявки, мероприятия и лист ожидания, напоминания, обработка файлов,
модерация, отзывы, бонусные баллы и электронная очередь. Каталог помечает каждое семейство:
готовый пример, композиция или план.

| Рецепт | Что получаете |
|---|---|
| [ИИ-ассистент со «Стоп»](skills/telegram-bot-ui/recipes/01-ai-assistant.md) | богатый поток, настоящие этапы, «Стоп», одно итоговое сообщение без гонок |
| [Интерактивный документ](skills/telegram-bot-ui/recipes/02-interactive-document.md) | компактная таблица, сворачиваемая цитата, вложенный файл, кнопки в тексте |
| [Многошаговая форма](skills/telegram-bot-ui/recipes/03-multi-step-form.md) | кнопки + поле ответа, неактивная «Отправить», «Назад», без дублей |
| [Общая карточка + личная панель](skills/telegram-bot-ui/recipes/04-shared-card-personal-panel.md) | личные представления для каждого участника группы |
| [Личный виджет](skills/telegram-bot-ui/recipes/05-private-widget.md) | карточка заказа, которая обновляется на месте |
| [Общий виджет](skills/telegram-bot-ui/recipes/06-shared-widget.md) | один живой опрос во многих чатах |
| [Кошелёк](skills/telegram-bot-ui/recipes/07-wallet.md) | оплата и подпись из виджета, честные статусы платежа |
| [Бот с топиками](skills/telegram-bot-ui/recipes/08-multi-topic-bot.md) | параллельные разговоры, ссылки на топики |
| [Обновление трекер-бота](skills/telegram-bot-ui/recipes/09-tracker-bot.md) | реальный бот, переведённый на новый API |
| [Настройки бота из кода](skills/telegram-bot-ui/recipes/10-bot-settings.md) | настройки в репозитории, панель тем, колбэки без `message`, приглашение тестировщиков (10.5) |
| [Мини-рецепты](skills/telegram-bot-ui/recipes/mini-recipes.md) | подарки, сообщества, темы для шаринга, управляемые боты, верификация |

| Диапазон | Что получаете |
|---|---|
| [20–29, 60–64 · Продукты](skills/telegram-bot-ui/references/use-case-playbooks.md) | магазин со Stars, служба поддержки, запись, онбординг, настройки, подписка, обучение, ассистент, раздел расходов, сообщество, inline-режим, бизнес-аккаунт, алерты, поиск, трекер доставки |
| [30–39 · Публикация в каналы](skills/telegram-bot-ui/references/publishing-pipeline.md) | автопостинг, лонгрид, альбом, опрос, закреплённый дайджест, редакционное одобрение, кросспостинг, рассылка, комментарии, исправления |
| [40–49 · Агент через своего бота](skills/telegram-bot-ui/references/agent-operated-bots.md) | подтверждение деплоя, живой статус сборки, ночной дайджест, спросить и продолжить, потоковое исследование со «Стоп», топики под задачи, командная группа, алерты об инцидентах, хуки для coding-агентов |
| [50–56 · Виджеты](skills/telegram-bot-ui/references/widget-patterns.md) | дашборд мониторинга, запись, карточка товара, общая викторина, прогресс задачи, виджет по словесному описанию, браузер данных REST |
| [70–75 · Премиум-эмодзи](skills/telegram-bot-ui/references/emoji-packs.md) | перевод на один пак, иконки с нуля, серия постов в канале, смешанные права, окончание Premium, переезд на другой пак |
| [90–99 · Mini Apps](skills/telegram-bot-ui/references/mini-apps/README.md) | бот или Mini App, минимальное приложение, сессия по `initData`, магазин с оплатой, форма и запись, дашборд, профиль и подписка, игра на весь экран, поделиться результатом, редактор |

Полный указатель по задаче, символу API, версии и контексту: [`recipes/README.md`](skills/telegram-bot-ui/recipes/README.md).

**Код:** Python ([`examples/python/tgkit`](skills/telegram-bot-ui/examples/python/tgkit), стандартная библиотека) и TypeScript
([`examples/ts`](skills/telegram-bot-ui/examples/ts), без зависимостей), а также адаптеры для **aiogram 3.31** и **grammY 1.46**.

```bash
python skills/telegram-bot-ui/examples/python/recipes/r01_ai_assistant.py
```

## 🛠 Инструменты без агента

Всё работает офлайн на стандартной библиотеке, и ни одному инструменту не нужен токен бота.

| Проверить перед релизом | |
|---|---|
| `py -3 skills/telegram-bot-ui/scripts/tgui.py <group>` | одна точка входа для всех инструментов ниже, плюс `context`, `next`, `doctor` и `check changed` (`python3` вне Windows) |
| `py -3 skills/telegram-bot-ui/scripts/tgui.py commands audit --root .` | меню команд: обработчики в коде против `setMyCommands`, области, которые прячут команды, недостающие языки |
| `py -3 skills/telegram-bot-ui/scripts/tgui.py emoji library pick --needs home,back,settings` | один пак премиум-эмодзи под ваши иконки по реальному покрытию и тегам (обращается к публичной библиотеке) |
| `py -3 skills/telegram-bot-ui/scripts/tgui.py mcp` | те же инструменты как локальный MCP-сервер (16 инструментов) |
| `python skills/telegram-bot-ui/scripts/validate_keyboard.py keyboard.json` | правила для кнопок и payload клавиатуры |
| `python skills/telegram-bot-ui/scripts/validate_rich.py message.json` | лимиты и правила Rich Messages |
| `python skills/telegram-bot-ui/scripts/validate_widget.py widget.html` | размер виджета (по алгоритму сервера) и пробелы песочницы |
| `python skills/telegram-bot-ui/scripts/validate_payload.py request.json` | структурная проверка по каталогу Bot API |
| `python skills/telegram-bot-ui/scripts/audit_icons.py icon-map.json` | одно ли семейство иконок? не затесались ли анимированные? |
| `python skills/telegram-bot-ui/scripts/audit_copy.py strings.json` | переводы: плейсхолдеры, символы, длина подписей |
| `python skills/telegram-bot-ui/scripts/miniapp_lint.py app/ --strict` | Mini App: родные элементы, роли темы, эмодзи, подложки, оплата, `initData` |
| `python skills/telegram-bot-ui/scripts/miniapp_rework.py plan app/` | план переделки Mini App с картами цветов и шрифтов |

| Собрать и изучить | |
|---|---|
| `python skills/telegram-bot-ui/scripts/tg_api_lookup.py show sendWidget` | любой метод или тип, офлайн |
| `python skills/telegram-bot-ui/scripts/tg_post.py preview post.json` | отрисовать пост для канала (публикация — только по явному запросу) |
| `python skills/telegram-bot-ui/scripts/build_widget.py src.html --strict` | собрать виджет из набора и показать его размер |
| `python skills/telegram-bot-ui/scripts/preview_widget.py widget.html` | страница-имитация для предпросмотра (не настоящий клиент) |
| `python skills/telegram-bot-ui/scripts/preview_miniapp.py app/ --serve 8790` | Mini App в имитации клиента Telegram (не настоящий клиент) |
| `python skills/telegram-bot-ui/scripts/emoji_packs.py capture` | как собрать настоящие id custom emoji |
| `python scripts/install.py --host all --dry-run` | куда установится скилл |
| `python scripts/run_checks.py` | все проверки этого репозитория |

## ✅ Качество и честность

| | |
|---|---|
| **Bot API** | сверено с официальной документацией **Bot API 10.5** **22.11.2026** — источники и даты в [`references/official-sources.md`](skills/telegram-bot-ui/references/official-sources.md) |
| **Среды** | пути скиллов, манифесты сабагентов и плагина, файлы правил сверены с документацией каждой среды **15.11.2026** ([`docs/hosts.md`](docs/hosts.md)); плагин Claude Code проходит `claude plugin validate --strict` |
| **Тесты** | **443 на Python** и **31 на TypeScript** — идут офлайн в CI на Linux и Windows, плюс контрактные тесты против настоящих пакетов aiogram и grammY |
| **Рассинхрон** | файлы для разных сред генерируются из `skills/telegram-bot-ui/SKILL.md` и одной таблицы маршрутов скриптом `scripts/build_adapters.py`; CI падает, если они устарели |

Что **пока не проверено** — честно и прямо:

- **Эвалы для агентов подготовлены, но ещё не запускались.** В [`evals/`](evals/) лежат промпты
  активации (на английском и русском, с названиями API и без них) и поведенческие задачи с
  критериями прохождения для каждой возможности; `scripts/run_evals.py` проверяет их и умеет
  прогонять набор активации через Claude Code или Codex CLI. Ни одного прогона агентом пока не записано.
- Cursor, Antigravity, Copilot, Devin и Cline проверены только по документации, без запуска.
- Живые вызовы Telegram и отображение в приложениях Telegram. Скилл учит агента прямо говорить,
  какой уровень доказательств у него есть: проверка JSON — это не тест в клиенте.

## ❓ FAQ

<details>
<summary><b>Скилл меняет моего бота?</b></summary>

Нет. Это знания и инструменты для вашего агента; бота агент правит тогда, когда вы попросите.
</details>

<details>
<summary><b>Он отправляет сообщения или требует мой токен?</b></summary>

Проверки — никогда. Публикации и управлению агентом нужен токен бота из переменной окружения, и
скилл требует вашего явного согласия, прежде чем что-либо опубликовать.
</details>

<details>
<summary><b>Нужен ли Telegram Premium?</b></summary>

Только для иконок custom emoji в обычном боте (или для юзернеймов с Fragment).
</details>

<details>
<summary><b>Мой бот на старом SDK.</b></summary>

Скилл проверяет, что поддерживает ваш SDK, и либо предлагает обновиться, либо добавляет небольшой
изолированный адаптер с пометкой, когда его можно будет удалить.
</details>

<details>
<summary><b>На каком языке и фреймворке должен быть бот?</b></summary>

На любом. Скилл не привязан к SDK: он мыслит payload'ами Bot API, а к нему прилагаются
запускаемые примеры на Python и TypeScript и адаптеры для aiogram и grammY.
</details>

## 🗂 Структура репозитория

```
skills/telegram-bot-ui/   скилл; установщики копируют только эту папку
  SKILL.md          точка входа, которую агент читает первой (шаги старта, команды, инварианты)
  commands/         по одному сценарию на команду и index.json, источник таблицы команд
  references/       тематические руководства; подгружаются, только когда нужны задаче
  recipes/          сквозные рецепты, registry.json, manifest.json
  examples/         запускаемый код на Python/TS, виджеты, фикстуры, payload'ы, адаптеры SDK
  scripts/          tgui.py, валидаторы и инструменты скилла, ядро bot-ui (офлайн)
  data/             офлайн-каталог Bot API, реестр эмодзи-паков
  agents/           метаданные Codex (openai.yaml)
scripts/            установщик, генератор адаптеров, запуск эвалов и проверок (офлайн)
studio/             веб-клиент локальной Studio и его документация (клон или плагин; ядро bot-ui ставится со скиллом)
agents/             сабагенты Claude, свои агенты Codex
adapters/           таблица маршрутов и сгенерированные файлы для других сред
.claude-plugin/     манифесты плагина и маркетплейса Claude Code
llms.txt            указатель всех документов для агентов, читающих файлы по запросу
docs/hosts.md       как каждая среда находит скиллы, с источниками
docs/agents/        сгенерированная страница для агентов, llms.txt и llms-full.txt для сайта
tests/, evals/      офлайн-тесты; эвалы активации и поведения
```

## 🤝 Участие

Issues и pull request'ы приветствуются — особенно скриншоты из настоящих клиентов Telegram, новые
рецепты, обновления поддержки SDK и прогоны эвалов в других средах.

1. Подкрепляйте утверждения о возможностях официальной документацией Telegram и помечайте всё непроверенное.
2. Держите `skills/telegram-bot-ui/SKILL.md` компактным.
3. После правок в `skills/telegram-bot-ui/SKILL.md` или `adapters/` запустите `python scripts/build_adapters.py`.
4. Перед pull request'ом запустите `python scripts/run_checks.py`.

## Лицензия

[MIT](LICENSE).

<sub>Проект сообщества; не связан с Telegram и не одобрен им. Telegram часто меняет Bot API —
прежде чем полагаться на какую-то возможность, сверьтесь с [официальной документацией](https://core.telegram.org/bots/api).</sub>
