# Getting started with Newton

Newton sits in the corner of your screen. Select a question anywhere, ask about it, and keep the
answer for revision.

**You need:** Arch Linux (or a distribution based on it) with KDE Plasma on Wayland. It does not
run on Windows, macOS or other desktops.

## Install

    git clone https://github.com/sdpin/Newton.git
    cd Newton
    ./install.sh

If packages are missing, it shows the command and asks before running it. Keep the `Newton` folder
where it is. Then open **Newton** from the application menu. A four-step setup asks your age, lets
you pick a mascot, connects an AI and checks the shortcuts.

## Choosing an AI

Newton has no AI of its own. You connect an account, and that account pays for what you use.
**If you are under 18, ask a parent first**; the account and key should be theirs.

| Choice | Under 18? | Cost |
|---|---|---|
| OpenAI or Anthropic | With a parent's permission | Paid per question |
| Ollama (runs on your computer) | Yes | Free, private, much weaker at JEE questions |
| Google Gemini or OpenRouter | No, their terms require 18+ | |

Set a monthly limit under **Settings > AI provider** so a bill cannot surprise anyone.

## Every day

| Keys | Does |
|---|---|
| Meta+Alt+G | Drag over a question and ask about it |
| Meta+Alt+F | Search a part of the screen with Google Lens (no AI) |
| Meta+Alt+A | Quick panel |

(Meta is the Windows key.)

- **Check the answers.** AI can be wrong, with great confidence. Compare with NCERT, a teacher or
  the official key.
- Do not select anything with names, faces, messages or passwords.
- Do not use Newton during tests or exams.

## Your work is backed up

Newton backs itself up once a day and keeps the last seven. These are on the same disk, so now and
then use **Settings > Data & privacy > Create backup** and copy the file somewhere else.

## Update, fix, remove

    cd Newton && git pull && ./install.sh    # update, then restart Newton
    bin/newton check                         # what is installed and working
    ./uninstall.sh                           # remove, keeping your work

If something breaks, note what you did and look at `~/.local/state/newton/newton.log`. Report it at
https://github.com/sdpin/Newton/issues. Never paste an API key there.
