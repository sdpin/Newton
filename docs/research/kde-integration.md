# KDE integration research (Plasma/KWin 6.8.3, Qt 6.12.1, Wayland), 2026-12-30

VERIFIED = read in upstream source at the installed version, in docs, or on this machine.
UNVERIFIED = inference or untested. **Nothing below has been run**: PySide6 is not installed
and no GUI, capture or D-Bus action was performed. `APPID` = a reverse-DNS id the vendor owns.

## 1. Recommendations

### 0. Blocker and packaging
- Install the distro `pyside6` (6.12.1; needs sudo). Do not use the PyPI wheel: it bundles its own Qt,
  while LayerShellQt is built against system Qt *private* Wayland headers. Private headers [VERIFIED]; wheel failure [UNVERIFIED].
- Consequence for redistribution: depend on distro packages (`pyside6`, `layer-shell-qt`, `qt6-webengine`,
  `spectacle`). Portable bundles are a separate project [UNVERIFIED].
- Licence headers: PySide6 offers LGPL-3.0; LayerShellQt is LGPL-2.1/3.0. Spectacle is GPL; run it only
  as a separate process [VERIFIED licences; legal effect UNVERIFIED].

### 1.1 Mascot: use layer-shell via `org.kde.layershell` 1.0
- Attached type `LayerShell.Window` [VERIFIED qmltypes]: `anchors` (`AnchorTop|Bottom|Left|Right`), `margins`
  (`.left/.top/.right/.bottom`), `layer` (`LayerBackground|Bottom|Top|Overlay`), `keyboardInteractivity`
  (`KeyboardInteractivityNone|Exclusive|OnDemand`), `exclusionZone` (spelled this way), `scope`, `screen`,
  `wantsToBeOnActiveScreen`, `activateOnShow`. `screenConfiguration` is deprecated.
- **Dangerous defaults**: all four anchors (full-screen surface that eats clicks), `LayerTop`, `OnDemand` [VERIFIED].
- Only windows that touch `LayerShell.Window` become layer surfaces; others stay normal [VERIFIED window.cpp].
  Never set `QT_WAYLAND_SHELL_INTEGRATION=layer-shell` or call `useLayerShell()` (affects every window) [VERIFIED shell.cpp].
- Layer: **LayerTop**. KWin maps it to AboveLayer, below the active-fullscreen layer, so fullscreen apps cover it.
  Never Overlay. If focus moves to another window on that screen, the fullscreen app drops and the mascot shows [VERIFIED].
- `exclusionZone: 0` keeps it clear of panels; `-1` ignores them [VERIFIED].
- Focus: mascot = `None`. For a text popup, map it with `None`, then switch to `OnDemand`: KWin then activates a
  Top-layer surface itself. A plain show without a recent input serial may get no focus. Avoid `Exclusive` [VERIFIED source, untested].
- Main chat / study window: a normal window, not a layer surface (resize, Alt-Tab, taskbar).
- Input: transparent pixels still take clicks. Restrict with `QWindow.setMask(QRegion)` from Python (sets the
  Wayland input region only, does not clip drawing). `Qt.WindowTransparentForInput` = click-through [VERIFIED qtbase].
- Margin, focus and mask changes are double-buffered and LayerShellQt does not commit: call `update()`
  on the window afterwards [VERIFIED no commit; `update()` sufficiency UNVERIFIED].
- Drag: `startSystemMove()` is useless (layer windows are not movable) [VERIFIED]. Naive "margins -= mouse delta"
  can double-count motion events queued before the move applies (jitter) [UNVERIFIED]. Recommended: during a
  drag expand to all anchors, move the sprite inside, then collapse and store margins (snippet A) [UNVERIFIED design;
  prototype first]. Permanent full-screen + mask is simpler but repaints a full screen on an HD 5500.
- Multi-screen: the output is fixed when the surface is created. Set `Window.screen` (an entry of
  `Qt.application.screens`), and to move: `visible=false`, set, `visible=true`. Leave `LayerShell.Window.screen`
  unset. Unplugging closes the window: handle `screenRemoved/Added`, `setQuitOnLastWindowClosed(False)` [VERIFIED].
- `scope: "dock"`: KWin types the window as dock, so open/close animations skip it (matters before capture).
  Stacking still follows `layer`. Set before first show [VERIFIED].
- Plasmoid: rejected. It lives in plasmashell, on the desktop (under windows) or in a panel, needs the user to
  add it, and needs IPC to Python [UNVERIFIED].
- KWin script: rejected. It can write `frameGeometry`/`keepAbove` [VERIFIED docs] but must be installed and
  enabled in the user's KWin config, and the mascot stays an ordinary window [UNVERIFIED].

### 1.2 Region capture: Spectacle
`spectacle -i -b -n -r -k -d 300 -o /abs/path.png`
- `-i` is essential: without it, if Spectacle is already running, the call hands arguments to that instance and
  returns at once. `-n`: no notification. `-k`: capture on mouse release (else Enter/double-click) [VERIFIED except double-click].
- **Cancel (Esc): exit 0, no file.** Background-mode capture errors also quit with 0. Success = normal exit AND
  file exists AND size > 0 (exit 1 if KWin's screenshot effect is missing) [VERIFIED source].
- If the user presses Copy in the overlay, no file is written (treat as cancel) [VERIFIED source].
- Screens are grabbed first, then the selector opens on that frozen image: hide our windows before launch [VERIFIED].
- 125%: grabbed at native resolution and not downscaled on single-screen export, so a 400x300 logical box should
  give about 500x375 px [capture/export VERIFIED; final crop size UNVERIFIED, crop is in KQuickImageEditor].
- Hiding: `setVisible(False)` on all windows, then `-d 300`. Default Scale effect is 200 ms; the optional Fade
  close is about 600 ms (use `-d 700` if normal windows were visible) [VERIFIED durations; margin UNVERIFIED].
- One capture at a time; keep the QProcess so it can be killed; write to a 0700 dir in `$XDG_RUNTIME_DIR`, delete after use.
- Portal `Screenshot(interactive=true)`: **no region selection** on KDE (only Full Screen / Current Screen /
  Active Window), and saves a file into Pictures. Not suitable [VERIFIED xdg-desktop-portal-kde].
- `org.kde.KWin.ScreenShot2`: `hide-caller-windows` defaults true (no flicker), but needs our own selector UI and
  is KDE-private. KWin 6.6 required `X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2` in a desktop file
  matching the executable (awkward for Python); 6.8 source/binary no longer contain the check. Do not depend on it
  [VERIFIED source; not called].

### 1.3 Global shortcut: desktop actions with `X-KDE-Shortcuts` (primary)
- kglobalaccel runs inside `kwin_wayland` [VERIFIED]. It finds applications whose desktop file or actions have
  `X-KDE-Shortcuts`, rescans when the KDE service cache changes, and prunes them when the file is removed [VERIFIED].
  Installer should run `kbuildsycoca6`; pickup without re-login is [UNVERIFIED].
- No permission dialog, works when the app is closed, user can rebind in System Settings. Each press launches
  the action's `Exec`, so use a tiny forwarding client (snippet C).
- A taken key is still assigned and may silently not fire [VERIFIED]. Spectacle owns Meta+Shift+S/R; screen
  reader Meta+Alt+S. Proposed Meta+Alt+G (capture), Meta+Alt+A (toggle): no binding seen here; test on target.
- Portal GlobalShortcuts (v2 here) is the fallback: only while running, consent dialog on first bind, and needs
  an app id. Host apps get one from their systemd unit (`app-APPID@...`) or from
  `org.freedesktop.host.portal.Registry.Register`, which requires an installed `APPID.desktop` with a findable
  `Exec` and must precede other portal calls on that connection. Qt 6.12 does this itself once
  `desktopFileName` is set. Started from a terminal without it, you inherit the terminal's id or none
  ("An app id is required") [VERIFIED]. Use Qt's D-Bus connection, not a second library. Triggers: `LOGO+ALT+g`.
  Marshalling `a(sa{sv})` in PySide6 is a risk [UNVERIFIED].
- Raw KGlobalAccel D-Bus registration: not worth it (QKeySequence marshalling) [UNVERIFIED].

### 1.4 Tray, autostart, single instance, identity
- `QSystemTrayIcon` + `QMenu` with `QApplication`; it is a StatusNotifierItem and the watcher lives in kded6
  [VERIFIED watcher]. At login, retry if `isSystemTrayAvailable()` is false [UNVERIFIED].
- Autostart: write `~/.config/autostart/APPID.desktop` only when the user opts in. Plasma runs these as
  `app-APPID@autostart.service` [VERIFIED units on machine].
- Single instance: `QLockFile` + `QLocalServer` at an absolute path in `$XDG_RUNTIME_DIR` (a bare name goes to
  the temp dir) with `UserAccessOption` [VERIFIED qtbase].
- `setDesktopFileName("APPID")` (no `.desktop`) gives the Wayland app_id and portal identity [VERIFIED portal; app_id UNVERIFIED].
- Notifications: `showMessage` is simplest, but Qt's own D-Bus tray sends no `desktop-entry` hint [VERIFIED; KDE
  platform-theme tray not read]. For reliable attribution use portal `Notification.AddNotification` (backend here:
  plasmanotify) [VERIFIED config; behaviour UNVERIFIED].

### 1.5 Pitfalls (one process: PySide6 + WebEngine + layer-shell)
- Import `PySide6.QtWebEngineQuick` and set `AA_ShareOpenGLContexts` before creating the application.
  `QtWebEngineQuick.initialize()` is deprecated in 6.140 ("not any longer in use") [VERIFIED docs]; whether the
  attribute is still needed is [UNVERIFIED].
- Set layer properties declaratively before the first show, or LayerShellQt warns and it has no effect [VERIFIED].
- Hide/show keeps the layer role [VERIFIED qtbase]. `QT_QPA_PLATFORM=xcb` disables layer-shell [VERIFIED].
- Popups of a layer window work as xdg_popup [VERIFIED]; separate dialogs cannot be parented to it [UNVERIFIED].
- 7.5 GB and no swap: create WebEngine views lazily and destroy when closed; measure memory [UNVERIFIED].

## 2. Snippets (untested)

### A. Mascot
```qml
import QtQuick
import org.kde.layershell 1.0 as LayerShell

Window {
    id: win
    readonly property int side: 140
    property int posRight: 24; property int posBottom: 24
    property bool dragging: false
    readonly property bool expanded: dragging && width > side
    width: side; height: side; color: "transparent"; visible: false
    LayerShell.Window.scope: "dock"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.exclusionZone: 0
    LayerShell.Window.anchors: dragging
        ? LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
        : LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorRight
    LayerShell.Window.margins.right: dragging ? 0 : posRight
    LayerShell.Window.margins.bottom: dragging ? 0 : posBottom

    Item {
        id: pet
        width: win.side; height: win.side
        property point m; property point grab
        property bool tracking: false   // true after the first motion in expanded coordinates
        x: !win.expanded ? 0 : !tracking ? win.width - win.posRight - width
            : Math.max(0, Math.min(win.width - width, m.x - grab.x))
        y: !win.expanded ? 0 : !tracking ? win.height - win.posBottom - height
            : Math.max(0, Math.min(win.height - height, m.y - grab.y))
    }
    MouseArea {   // fills the window so coordinates are surface-local
        anchors.fill: parent
        onPressed: e => pet.grab = Qt.point(e.x, e.y)
        onPositionChanged: e => {
            if (!win.dragging && Math.hypot(e.x - pet.grab.x, e.y - pet.grab.y) < 8) return
            win.dragging = true      // clear the input mask here if one is set
            if (win.expanded) { pet.m = Qt.point(e.x, e.y); pet.tracking = true }
        }
        onReleased: {
            if (!win.dragging) return   // plain click: open the popup
            if (win.expanded && pet.tracking) {
                win.posRight = win.width - pet.x - win.side
                win.posBottom = win.height - pet.y - win.side
            }
            pet.tracking = false
            win.dragging = false
            win.width = win.side; win.height = win.side   // bindings are overwritten by configure
            win.update()
        }
    }
}
```
Show it with `visible = true` after load. Window `x`/`y` do not position it; only anchors and margins do.

### B. Startup order and single instance
```python
import os, sys
from PySide6.QtCore import Qt, QCoreApplication, QLockFile
from PySide6 import QtWebEngineQuick          # before the application object
from PySide6.QtWidgets import QApplication
from PySide6.QtNetwork import QLocalServer

QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setDesktopFileName("APPID")
app.setQuitOnLastWindowClosed(False)

sock = os.path.join(os.environ["XDG_RUNTIME_DIR"], "APPID.sock")
lock = QLockFile(sock + ".lock"); lock.setStaleLockTime(0)
if not lock.tryLock(100):
    sys.exit(0)                               # first send "show" to sock (as in C)
QLocalServer.removeServer(sock)               # safe: we hold the lock
server = QLocalServer()
server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
server.listen(sock)                           # check result; accept newline-terminated commands
```

### C. `newton-ctl` (fast forwarder, stdlib only)
```python
#!/usr/bin/python3 -IS
import os, socket, sys
s = socket.socket(socket.AF_UNIX); s.settimeout(2)
try:
    s.connect(os.environ["XDG_RUNTIME_DIR"] + "/APPID.sock")
except OSError:
    os.execv("/ABS/PATH/newton", ["newton", "--do", sys.argv[1]])
s.sendall(f'{sys.argv[1]} {os.environ.get("XDG_ACTIVATION_TOKEN", "")}\n'.encode())
```
To raise a normal window, the app may set `os.environ["XDG_ACTIVATION_TOKEN"]` from the message before
`requestActivate()`. Whether KDE supplies a token on a shortcut launch is [UNVERIFIED].

### D. Capture
```python
args = ["-i", "-b", "-n", "-r", "-k", "-d", "300", "-o", path]
proc.finished.connect(lambda code, status: done(
    path if status == QProcess.ExitStatus.NormalExit and code == 0
    and os.path.isfile(path) and os.path.getsize(path) > 0 else None))  # done() restores windows
proc.start("/usr/bin/spectacle", args)        # also handle errorOccurred
```

### E. `~/.local/share/applications/APPID.desktop` (installer writes absolute paths; `~`/`$HOME` do not expand)
```ini
[Desktop Entry]
Type=Application
Name=Newton Study Companion
Comment=Study companion for exam preparation
Exec=/ABS/PATH/newton
Icon=APPID
Terminal=false
Categories=Education;
StartupWMClass=APPID
Actions=Capture;Toggle;

[Desktop Action Capture]
Name=Ask about a screen region
Exec=/ABS/PATH/newton-ctl capture
X-KDE-Shortcuts=Meta+Alt+G

[Desktop Action Toggle]
Name=Show or hide the companion
Exec=/ABS/PATH/newton-ctl toggle
X-KDE-Shortcuts=Meta+Alt+A
```
### F. `~/.config/autostart/APPID.desktop`
```ini
[Desktop Entry]
Type=Application
Name=Newton Study Companion
Exec=/ABS/PATH/newton --background
Icon=APPID
Terminal=false
```

## 3. Prototype tests needed
Drag smoothness; popup focus from a shortcut; hidden under fullscreen; capture cancel and pixel size at 125%;
shortcut pickup without re-login; tray at login; WebEngine + mascot in one process; memory.

## 4. Sources
Local: `/usr/lib/qt6/qml/org/kde/layershell/`, `/usr/lib/qt6/qml/builtins.qmltypes`, `/usr/include/LayerShellQt/`,
`spectacle --help`, `/usr/share/xdg-desktop-portal/`, installed desktop files, user bus and systemd unit listings.
- https://invent.kde.org/plasma/layer-shell-qt/-/tree/v6.8.3/src (window.cpp, qwaylandlayersurface.cpp, shell.cpp)
- https://invent.kde.org/plasma/kwin/-/tree/v6.8.3/src (layershellv1window.cpp, layershellv1integration.cpp, window.cpp, plugins/screenshot, plugins/scale, plugins/fade)
- https://invent.kde.org/plasma/kwin/-/blob/v6.6.0/src/plugins/screenshot/screenshotdbusinterface2.cpp
- https://invent.kde.org/plasma/spectacle/-/tree/v6.8.3/src (Main.cpp, SpectacleCore.cpp, ExportManager.cpp, Gui, Platforms)
- https://invent.kde.org/plasma/xdg-desktop-portal-kde/-/tree/v6.8.3/src (screenshot*.cpp, globalshortcuts.cpp, xdgshortcut.cpp)
- https://invent.kde.org/plasma/kglobalacceld/-/tree/v6.8.3/src
- https://github.com/flatpak/xdg-desktop-portal/tree/1.22.1/src (registry.c, xdp-app-info-host.c, global-shortcuts.c)
- https://github.com/qt/qtbase/tree/v6.12.1 (qwaylandwindow.cpp, qdesktopunixservices.cpp, qdbustrayicon.cpp, qlocalserver_unix.cpp)
- https://wayland.app/protocols/wlr-layer-shell-unstable-v1
- https://doc.qt.io/qt-6/qtwebenginequick-obsolete.html
- https://develop.kde.org/docs/plasma/kwin/api/
