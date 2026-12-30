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

## Status

Nothing below has been verified end to end on a clean machine. Treat every feature as untested
until it is ticked in `TODO.md`.

| Feature | State |
|---|---|
| Ask about a screen region (Spectacle) | code present, not verified |
| Chat with Gemini (primary provider) | code present, not verified with a live key |
| Anthropic, OpenAI, OpenRouter, Ollama providers | code present, not verified |
| Mascot and quick panel | loads on KDE Wayland without errors; interactions not yet checked by hand |
| Google Lens search of a screen region (no AI, no API key) | upload verified in a headless browser with synthetic images; button, shortcut and your own browser not verified |
| Dashboard: home, tasks, focus timer, progress, calendar, notes, PDF, research | every page renders without errors in a headless run; 44 automated tests pass; not yet used by hand |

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

See also `PRIVACY.md`, `ARCHITECTURE.md`, `THIRD_PARTY_NOTICES.md`.
