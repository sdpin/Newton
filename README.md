# Newton

A local-first study companion for JEE preparation that lives on your KDE Plasma desktop.
Select a question anywhere on your screen, ask about it, and keep the answer for revision.

![Newton's dashboard](docs/screenshots/dashboard.png)

**Bring your own key.** Newton ships with no API keys and has no server of its own. Use your own
key for Google Gemini, Anthropic, OpenAI, OpenRouter or any OpenAI-compatible endpoint, or run a
local model with Ollama. Keys are kept in your desktop keyring, never in the project files.

Version 0.1.0 · Arch Linux + KDE Plasma (Wayland) · MIT ·
[Getting started](docs/STUDENT.md) · [Testing](docs/TESTING.md) ·
[Roadmap](docs/ROADMAP.md) · [Contributing](CONTRIBUTING.md)

## Features

**Ask**
- Select any screen region and it is attached to the chat for you
- Tutor modes: teacher, hint, step by step, find the mistake, concept, shortcut, similar questions
- PDF attachments, and select-to-ask inside a PDF
- Maths and chemistry rendering
- Google Lens search of a screen region, with no AI and no key

**Keep and revise**
- Doubt history with search, subjects, pins and saved answers
- Notes, a revision queue built from your doubts, and a weekly weak-topics report
- Research reports from Wikipedia and Wikibooks with numbered sources and follow-up questions

**Plan**
- Tasks with deadlines and repeats, JEE checklists
- Focus timer with a distraction-free mode, study hours and streak
- Calendar with month, week and day views and `.ics` import and export
- Optional weather

**Companion**
- A floating mascot with a quick panel. Eight original characters, ten colours and
  choice of eyes (Settings > Mascot)

## Install

    git clone https://github.com/sdpin/Newton.git
    cd Newton
    ./install.sh

The script lists any missing Arch packages (`pyside6`, `qt6-webengine`, `layer-shell-qt`,
`spectacle`, `libsecret`), prints the `sudo pacman` command and asks before running it. Then it
creates `.venv`, installs `requirements.txt` and adds the menu entry and shortcuts. Keep the
folder where it is, or run the script again after moving it.

To install it as a system package instead:

    cd packaging/aur && makepkg -si

## First run

1. Open **Newton** from the application menu, or run `bin/newton`.
2. The setup asks your age, lets you pick a mascot, connects a provider with your key and checks
   the shortcuts.
3. Press **Meta+Alt+G**, drag over a question and ask.

To try everything without a key, see [docs/TESTING.md](docs/TESTING.md).

| Provider | Key from | Notes |
|---|---|---|
| Google Gemini | aistudio.google.com/apikey | The provider Newton is tuned for. 18+ only, see below |
| Anthropic | console.anthropic.com | |
| OpenAI | platform.openai.com/api-keys | |
| OpenRouter | openrouter.ai/keys | |
| Custom endpoint | your server | Anything OpenAI-compatible |
| Ollama | none | Runs on your computer; needs a vision model for screenshots |

### Before using Gemini

Google's Gemini API terms require you to be **18 or older**, and forbid apps that are directed
towards, or likely to be used by, anyone under 18. A parent's key or an age checkbox does not
change that. On the free tier, Google may review what you send. If a user is under 18, choose
another provider: answering "under 18" in the setup blocks Gemini and OpenRouter. Offering Gemini
in a study app at all is at your own risk. See [docs/research/age-terms.md](docs/research/age-terms.md).

## Shortcuts and commands

| Shortcut | Action |
|---|---|
| Meta+Alt+G | Ask about a screen region |
| Meta+Alt+F | Search a screen region with Google Lens |
| Meta+Alt+A | Open the quick panel |
| Ctrl+K | Command palette and search, inside the window |

    bin/newton check       # what is installed and working
    bin/newton -v          # run with the log on the terminal
    bin/newton quit

## Your data

Conversations, screenshots, notes and study history stay in `~/.local/share/newton`. Messages and
attachments leave your computer only when you send them to your provider or search with Google
Lens. Newton backs the data up once a day and keeps seven copies. See [PRIVACY.md](PRIVACY.md).

AI answers can be wrong. Check them against NCERT, a teacher or an official key. Do not use Newton
during tests or exams. Newton is not affiliated with NTA, any IIT, Google or KDE.

## Status

Unit tests, an end-to-end run against a fake provider and a headless click-through pass.
**Not yet proven:** real providers with real keys, and the things only a person can check on a
desktop (shortcuts, region capture, dragging the mascot, full screen). See the
[roadmap](docs/ROADMAP.md).

## Remove

    ./uninstall.sh            # keeps your data
    ./uninstall.sh --purge    # also deletes data and keys, after confirmation

## Project layout

| Path | What is there |
|---|---|
| `newton/core` | Database, settings, keyring, module registry |
| `newton/ai` | Providers and tutor prompts |
| `newton/modules` | One folder per feature |
| `newton/desktop`, `newton/ui/qml` | Tray, mascot, capture, shortcuts |
| `newton/ui/web` | The application window |
| `tools` | Fake provider and UI checks |

More in [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/MODULES.md](docs/MODULES.md). Third-party
software is listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Licence

[MIT](LICENSE). Third-party parts keep their own licences.
