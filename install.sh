#!/usr/bin/env bash
# Install Newton for the current user. Safe to run again.
set -euo pipefail
ROOT="$(dirname "$(readlink -f "$0")")"
PACKAGES=(pyside6 qt6-webengine layer-shell-qt spectacle libsecret)

[ "$EUID" -ne 0 ] || { echo "Run this as your normal user, not root." >&2; exit 1; }
command -v pacman >/dev/null || { echo "This installer supports Arch Linux only." >&2; exit 1; }

missing=()
for package in "${PACKAGES[@]}"; do
    pacman -Qq "$package" >/dev/null 2>&1 || missing+=("$package")
done
command -v python3 >/dev/null || missing+=(python)

if ((${#missing[@]})); then
    echo "Missing system packages. This command will be run:"
    echo "    sudo pacman -S --needed ${missing[*]}"
    reply=""
    read -r -p "Run it now? [y/N] " reply || true
    [[ $reply == [yY] ]] || { echo "Nothing installed. Run the command above, then run this script again."; exit 1; }
    sudo pacman -S --needed "${missing[@]}"
fi

python3 -m venv --system-site-packages "$ROOT/.venv"
"$ROOT/.venv/bin/python" -m pip install --disable-pip-version-check -r "$ROOT/requirements.txt"
chmod +x "$ROOT/bin/newton" "$ROOT/bin/newton-ctl"
"$ROOT/bin/newton" install-desktop
"$ROOT/bin/newton" check

cat <<MSG

Installed. Start Newton from the application menu or with: $ROOT/bin/newton
Shortcuts: Meta+Alt+G ask, Meta+Alt+F Google Lens, Meta+Alt+A quick panel.
If a shortcut does nothing, log out and in, then check System Settings > Shortcuts.
Keep this folder where it is; if you move it, run install.sh again.
MSG
