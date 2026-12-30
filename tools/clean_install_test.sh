#!/usr/bin/env bash
# Install, run and remove Newton as a brand-new user would. Safe on a working
# machine: it copies the tracked files elsewhere and uses a throwaway home with
# no session bus, display or keyring.
set -euo pipefail
SOURCE="$(dirname "$(dirname "$(readlink -f "$0")")")"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -m 700 "$T/run"
mkdir "$T/home" "$T/app"
git -C "$SOURCE" ls-files -z | (cd "$SOURCE" && xargs -0 cp --parents -t "$T/app")
cd "$T/app"

clean=(env -i "HOME=$T/home" PATH=/usr/bin:/bin "XDG_RUNTIME_DIR=$T/run" LANG=C.UTF-8
       QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu)
# Containers cannot start Chromium's sandbox; only they set this.
[ -z "${QTWEBENGINE_DISABLE_SANDBOX:-}" ] || clean+=(QTWEBENGINE_DISABLE_SANDBOX=1)
entry="$T/home/.local/share/applications/io.github.newton.Companion.desktop"
data="$T/home/.local/share/newton"
ok() { echo "ok: $1"; }
fail() { echo "FAIL: $1" >&2; exit 1; }

"${clean[@]}" ./install.sh </dev/null
"${clean[@]}" ./install.sh </dev/null
[ -f "$entry" ] || fail "no menu entry"
ok "install.sh runs twice"
"${clean[@]}" ./bin/newton check || fail "newton check"
"${clean[@]}" ./.venv/bin/python -m unittest discover -s tests -t . || fail "unit tests"
"${clean[@]}" ./.venv/bin/python tools/e2e.py || fail "end to end"
"${clean[@]}" ./.venv/bin/python tools/ui_e2e.py "$T/shots" || fail "click through"
ok "tests"

"${clean[@]}" ./bin/newton --hidden >"$T/app.log" 2>&1 &
pid=$!
for _ in $(seq 60); do [ -S "$T/run/newton.sock" ] && break; sleep 0.5; done
[ -S "$T/run/newton.sock" ] || { cat "$T/app.log"; fail "the app did not start"; }
sleep 3
"${clean[@]}" ./bin/newton-ctl quit
wait "$pid" || { cat "$T/app.log"; fail "the app did not exit cleanly"; }
[ -f "$data/newton.sqlite3" ] || fail "no database"
ok "starts and quits"

"${clean[@]}" ./uninstall.sh
[ ! -f "$entry" ] && [ ! -d .venv ] || fail "uninstall left files"
[ -f "$data/newton.sqlite3" ] || fail "uninstall without --purge removed data"
ok "uninstall.sh keeps data"
"${clean[@]}" ./install.sh </dev/null
echo DELETE | "${clean[@]}" ./uninstall.sh --purge
[ ! -e "$data" ] && [ ! -f "$entry" ] || fail "--purge left data behind"
ok "uninstall.sh --purge removes data"
