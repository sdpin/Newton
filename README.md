# Newton

A study companion for JEE preparation on Arch Linux with KDE Plasma (Wayland). Version 0.1.0.

**Bring your own key.** Newton ships with no API keys and has no server of its own. Add your own
key for Google Gemini, Anthropic, OpenAI, OpenRouter or any OpenAI-compatible endpoint, or run a
local model with Ollama. Keys are kept in your desktop keyring, never in the project files.

No licence is granted yet: all rights are reserved.

## Read this before using Gemini

**Google's Gemini API terms require you to be 18 or older.** They also forbid using the API in an
app that is directed towards, or likely to be accessed by, anyone under 18. A parent's API key or
an age checkbox does not change that. The terms also describe the API as for professional or
business use, not consumer use. If any user is under 18, do not use Gemini here; pick another
provider in Settings.

## Features

- Ask about any screen region: the screenshot is attached to the chat for you
- Tutor modes: teacher, hint, step by step, find the mistake, concept, shortcut, similar questions
- PDF attachments and select-to-ask inside a PDF; maths and chemistry rendering
- Doubt history with search, subjects, pins and saved answers
- Tasks, JEE checklists, focus timer, calendar, notes
- Study hours, streak, revision queue and a weekly weak-topics report
- Web research with numbered sources, optional weather
- Google Lens search of a screen region, with no AI and no key
- Floating mascot with a quick panel

## Status

Automated tests, an end-to-end run against a fake provider and a headless click-through pass.
**Not yet tried:** any real provider with a real key, and the desktop behaviour a person has to
check (shortcuts, region capture, dragging the mascot, full screen). See `docs/TESTING.md`.

## Install

    ./install.sh

It lists any missing Arch packages, prints the `sudo pacman` command and asks before running it.
Then it creates `.venv`, installs `requirements.txt` and adds the menu entry and shortcuts.
Keep the folder where it is, or run the script again after moving it.

Developed against Plasma 6.8.3, Qt 6.12.1 and Python 3.14. Arch is a rolling release, so an
upgrade can break the app.

## Use

| Shortcut | Action |
|---|---|
| Meta+Alt+G | Ask Newton about a screen region |
| Meta+Alt+F | Search a screen region with Google Lens |
| Meta+Alt+A | Open the quick panel |

Press Esc to cancel a selection. To use AI answers, add your own API key in Settings. Keys are
stored in KWallet through the Secret Service; without a keyring they last for that session only.
AI usage is billed to the key's owner. Google Lens needs no key.

Commands: `bin/newton check` (diagnose), `bin/newton -v` (log to terminal), `bin/newton quit`.

AI answers can be wrong. Check them against NCERT, a teacher or an official key. Do not use the
app during tests or exams. Newton is not affiliated with NTA, any IIT, Google or KDE.

## Remove

    ./uninstall.sh            # keeps your data
    ./uninstall.sh --purge    # also deletes data and keys, after confirmation

See also `docs/TESTING.md`, `PRIVACY.md`, `ARCHITECTURE.md`, `THIRD_PARTY_NOTICES.md`.
