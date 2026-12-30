# Architecture

One PySide6 process per user. See `docs/MODULES.md` for the module contract.

| Part | Role |
|---|---|
| `bin/newton` | launcher; `newton/__main__.py` parses commands |
| `bin/newton-ctl` | Qt-free forwarder used by shortcuts, over `$XDG_RUNTIME_DIR/newton.sock` |
| `newton/desktop/` | app, window, web bridge, mascot, IPC, Spectacle capture, desktop entry |
| `newton/ui/web/` | dashboard (HTML, CSS, plain JS) in Qt WebEngine |
| `newton/ui/qml/` | mascot and quick panel (layer-shell) |
| `newton/modules/<id>/` | auto-discovered features with their own SQL migrations and API |
| `newton/core/` | SQLite, events, settings, keyring, attachments, registry |
| `newton/ai/` | provider adapters; Gemini is listed first |
| `newton/runtime.py` | uses `.vendor/` PySide6 if present (development machine only) |

Flow for a question: shortcut -> newton-ctl -> running app -> Spectacle -> attachment ->
provider -> answer in the dashboard. Lens search follows the same capture step but uses no AI
provider; it hands the image to Google through the default browser.

Data lives in `~/.local/share/newton`, `~/.cache/newton` and `~/.local/state/newton`
(`NEWTON_HOME` overrides). Temporary captures go to `$XDG_RUNTIME_DIR/newton`.
