# Contributing to Newton

Newton is [MIT licensed](LICENSE); contributions are accepted under the same licence.

## Set up

You need Arch Linux with KDE Plasma on Wayland for the desktop parts. The core, the providers and
most tests also run headless.

    git clone https://github.com/sdpin/Newton.git
    cd Newton
    ./install.sh

## Run and check

    bin/newton -v                                          # run with logs
    .venv/bin/python -m unittest discover -s tests -t .    # unit tests
    .venv/bin/python tools/e2e.py                          # every provider type, fake server
    .venv/bin/python tools/ui_e2e.py                       # clicks through the UI, headless
    .venv/bin/python tools/smoke.py /tmp/newton-shots      # renders every page to PNG
    .venv/bin/python tools/qml_check.py /tmp/newton-qml    # renders mascot and panel
    tools/clean_install_test.sh                            # install, run, remove as a new user

All of these use temporary data and leave your own data and keyring alone. No test may need a real
API key or the network.

## Where things go

- A feature is a module: `newton/modules/<id>/`, a view in `newton/ui/web/js/views/`. Read
  [docs/MODULES.md](docs/MODULES.md) first.
- Modules do not import Qt at module level and do not import each other's internals.
- Mascot characters are drawn in code in `newton/core/mascots.py`: paths and gradients only, one
  frame per mood, shared by the desktop and the window. They must be **original**: do not add
  another product's or anyone else's character. After changing the default one, regenerate
  `newton/ui/mascot/idle.svg` (a test checks it).

## Rules that are not negotiable

- **Bring your own key.** Never commit, bundle or log an API key, and never add a shared one.
- Nothing is sent anywhere unless the person asked for it, and the interface says where it goes.
- No personal data in the repository: no real screenshots, chats, names or home directory paths.
- Model output is untrusted. Render it only with `Newton.md`, never with `innerHTML`.
- Never widen the Content Security Policy to make something work.

## Code and commits

- Python 3.14, standard library first. A new dependency needs a reason and a licence check, and
  goes in `THIRD_PARTY_NOTICES.md`.
- JavaScript is plain, with no build step.
- LF line endings (`.gitattributes` enforces this).
- Commit messages: a short imperative subject, then why. One logical change per commit.

## Pull requests

Say what changed and how you checked it. Add a test that goes through `registry.call`, the way the
interface does; a bug once slipped past tests that called methods directly. For anything visual,
attach a screenshot made with `tools/smoke.py` or `tools/qml_check.py`.
