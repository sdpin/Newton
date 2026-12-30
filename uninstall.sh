#!/usr/bin/env bash
# Remove Newton. Study data and API keys are kept unless --purge is given and confirmed.
set -euo pipefail
ROOT="$(dirname "$(readlink -f "$0")")"

purge=0
case "${1:-}" in
    "") ;;
    --purge) purge=1 ;;
    *) echo "usage: uninstall.sh [--purge]" >&2; exit 2 ;;
esac
[ "$EUID" -ne 0 ] || { echo "Run this as your normal user, not root." >&2; exit 1; }

# Same rule as newton/paths.py: a relative XDG value is ignored.
xdg() { if [[ ${1:-} == /* ]]; then printf '%s' "$1"; else printf '%s' "$HOME/$2"; fi; }

if command -v python3 >/dev/null; then
    python3 "$ROOT/bin/newton-ctl" quit || true
fi
"$ROOT/bin/newton" uninstall-desktop || {
    rm -f "$(xdg "${XDG_DATA_HOME:-}" .local/share)/applications/io.github.newton.Companion.desktop" \
          "$(xdg "${XDG_CONFIG_HOME:-}" .config)/autostart/io.github.newton.Companion.desktop"
}
rm -rf -- "$ROOT/.venv"

if ((purge)); then
    if [ -n "${NEWTON_HOME:-}" ]; then
        dirs=("$NEWTON_HOME/data" "$NEWTON_HOME/cache" "$NEWTON_HOME/state")
    else
        dirs=("$(xdg "${XDG_DATA_HOME:-}" .local/share)/newton"
              "$(xdg "${XDG_CACHE_HOME:-}" .cache)/newton"
              "$(xdg "${XDG_STATE_HOME:-}" .local/state)/newton")
    fi
    echo "This permanently deletes your study history, saved API keys and these folders:"
    printf '    %s\n' "${dirs[@]}"
    reply=""
    read -r -p "Type DELETE to confirm: " reply || true
    if [[ $reply == DELETE ]]; then
        rm -rf -- "${dirs[@]}"
        if command -v secret-tool >/dev/null; then
            secret-tool clear application newton || true
        fi
        echo "User data deleted."
    else
        echo "Not confirmed. User data kept."
    fi
else
    echo "User data and API keys kept. Use --purge to delete them."
fi
echo "Newton removed. System packages and this folder were left in place."
