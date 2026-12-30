# How to test Newton

Run these from the project folder.

## 1. Without any API key (about 3 minutes)

1. In a terminal, start the pretend AI provider and leave it running:

       .venv/bin/python tools/fake_ai.py

2. Start Newton: `bin/newton`, or open "Newton" from the application menu.
3. **Settings > AI provider**: choose **Custom endpoint**, set the endpoint to
   `http://127.0.0.1:8765/v1`, type any text as the key, press **List models**, then **Save**.
4. Press **Meta+Alt+G**, drag a box around something, type a question and press Enter.

You should see the screenshot in the chat and a canned answer with formatted maths that says
it received 1 image. Nothing leaves your computer. Afterwards delete this test provider in
Settings and stop the terminal with Ctrl+C.

## 2. With your own key

1. **Settings > AI provider**: pick Google Gemini, Anthropic, OpenAI, OpenRouter, a custom
   endpoint, or Ollama (local, no key). Paste the key, **List models**, **Test**, **Save**.
   The test sends a small picture, so it also tells you whether the model reads images.
2. Ask about a real physics or maths question with **Meta+Alt+G**, then ask a follow-up.
3. Attach a PDF with the paperclip and ask about it.
4. Try a wrong key and turn off the network: each should give a plain message.

Gemini requires users to be 18 or older, and Google may review free-tier content.

## 3. A clean install

GitHub runs `tools/clean_install_test.sh` and builds the package on a fresh Arch system for every
push (`.github/workflows/check.yml`). It needs the system `pyside6` package to run by hand.

## 4. Things only a person can check

| Try | Expect |
|---|---|
| Meta+Alt+G, then Esc | Nothing is attached |
| Meta+Alt+F over some text or a diagram | Google Lens opens in your default browser with results |
| Meta+Alt+A, or click the mascot | The quick panel opens above it |
| Drag the mascot, quit, start again | It stays where you left it |
| Play a video full screen | The mascot is not on top of it |
| Settings > General > Start when I log in, then log in again | Newton starts |
| Focus: start a 1 minute timer | A notification appears and the time shows in Progress |
| PDF: open a file, drag over a question | The crop appears in a new doubt |
| Research: any topic | A report with numbered sources |
| Home: Customise | Widgets hide and reorder, and stay that way |

If a shortcut does nothing, log out and in once. If something breaks, run `bin/newton quit`,
then `bin/newton -v` and read the terminal. The log is in `~/.local/state/newton/newton.log`.

## 4. Automated checks

    .venv/bin/python -m unittest discover -s tests -t .   # unit tests
    .venv/bin/python tools/e2e.py                         # every provider type, fake server
    .venv/bin/python tools/ui_e2e.py                      # clicks through the real UI, headless
    .venv/bin/python tools/smoke.py /tmp/newton-shots     # renders every page to PNG

These use temporary data folders and leave your own data and keyring alone.

## 5. On another computer

    git clone https://github.com/sdpin/Newton.git
    cd Newton
    ./install.sh

It needs Arch Linux with KDE Plasma on Wayland. The script prints the `sudo pacman` command and
asks before running it.
