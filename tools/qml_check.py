#!/usr/bin/env python3
"""Render the mascot and quick panel offscreen to PNGs and report QML warnings.

usage: tools/qml_check.py OUTPUT_DIR

Nothing reaches the real desktop: the display, session bus and keyring are cut off
and all data goes to a temporary directory.
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SANDBOX = tempfile.TemporaryDirectory(prefix="newton-qml-")
for name in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
    os.environ.pop(name, None)
os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                  NEWTON_HOME=SANDBOX.name, XDG_RUNTIME_DIR=SANDBOX.name)

from newton import runtime  # noqa: E402

runtime.prepare()

from PySide6.QtCore import QEventLoop, QPoint, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402,F401  (types the QML roots)
from PySide6.QtTest import QTest  # noqa: E402

from newton import bootstrap  # noqa: E402
from newton.core import mascots  # noqa: E402
from newton.core.secrets import SecretStore  # noqa: E402
from newton.desktop import companion as companion_module  # noqa: E402

MOODS = ("idle", "hover", "thinking", "responding", "listening", "sleeping", "celebrating")


class Desktop:
    theme = "dark"

    def appearance_theme(self):
        return self.theme

    def appearance(self):
        return {"system_theme": self.theme, "reduced_motion": False}

    def notify(self, title, body):
        print(f"notify: {title}: {body}")


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def enter(mood, companion, mascot):
    """Put the companion into a mood the same way the app does."""
    chat = {"conversation_id": 1}
    # The offscreen pointer rests over the window, so hover is switched off except when wanted.
    for item in mascot.contentItem().childItems():
        if "MouseArea" in item.metaObject().className():
            item.setProperty("hoverEnabled", mood == "hover")
    if mood == "hover":
        QTest.mouseMove(mascot, QPoint(mascot.width() // 2, mascot.height() // 2))
    elif mood == "thinking":
        companion._on_event("chat.started", chat)
    elif mood == "responding":
        companion._on_event("chat.delta", chat)
    elif mood == "listening":
        companion.set_capturing(True)
        mascot.setProperty("visible", True)  # hidden in real captures; shown here to inspect
    elif mood == "sleeping":
        companion.set_capturing(False)
        companion._sleep()
    elif mood == "celebrating":
        companion._wake()
        companion._on_event("tasks.completed", {})
    if mood == "listening":
        companion._on_event("chat.done", chat)


def shot(window, path, backdrop):
    grabbed = window.grabWindow()
    image = QImage(grabbed.size(), QImage.Format.Format_ARGB32)
    image.fill(QColor(backdrop))
    painter = QPainter(image)
    painter.drawImage(0, 0, grabbed)
    painter.end()
    image.save(str(path))
    return image


def sheet(images, path):
    out = QImage(sum(i.width() for i in images), max(i.height() for i in images),
                 QImage.Format.Format_ARGB32)
    out.fill(QColor("#808080"))
    painter = QPainter(out)
    x = 0
    for image in images:
        painter.drawImage(x, 0, image)
        x += image.width()
    painter.end()
    out.save(str(path))


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    output = Path(argv[1])
    output.mkdir(parents=True, exist_ok=True)

    app = QGuiApplication(argv[:1])
    desktop = Desktop()
    ctx, registry = bootstrap.build(secrets=SecretStore(tool=None), desktop=desktop)
    companion = companion_module.Companion(ctx, registry, desktop)
    warnings = []
    loaded = False
    try:
        registry.call("tasks.add", {"title": "Rotational mechanics: 20 problems"})
        registry.call("tasks.add", {"title": "Revise the organic chemistry named reactions list"})
        loaded = companion.load()
        companion.engine.warnings.connect(
            lambda found: warnings.extend(w.toString() for w in found))
        if not loaded:
            sys.exit("QML failed to load")
        mascot, panel = companion.engine.rootObjects()

        moods = []
        for mood in MOODS:
            enter(mood, companion, mascot)
            wait(50)
            print(f"{mood}: qml shows {mascot.property('mood')}")
            wait(350)
            moods.append(shot(mascot, output / f"mascot-{mood}.png", "#5b6470"))
        sheet(moods, output / "mascot-all.png")

        # Every preset, one row each, in the moods that change the drawing most.
        rows = []
        for preset in mascots.PRESETS:
            companion._on_event("chat.done", {"conversation_id": 1})
            companion.set_capturing(False)
            companion._wake()
            ctx.settings.set("mascot.preset", preset)
            ctx.settings.set("mascot.style", "default")
            row = []
            for mood in ("idle", "hover", "listening", "thinking", "responding", "celebrating", "sleeping"):
                # Each mood starts from rest, so the one before does not leak into the picture.
                companion.set_capturing(False)
                companion._calm()
                companion._on_event("chat.done", {"conversation_id": 1})
                wait(80)
                enter(mood, companion, mascot)
                wait(450)
                row.append(shot(mascot, output / f"preset-{preset}-{mood}.png", "#5b6470"))
            rows.append(row)
        ctx.settings.set("mascot.preset", "classic")
        ctx.settings.set("mascot.style", "default")
        width = sum(i.width() for i in rows[0])
        grid = QImage(width, sum(r[0].height() for r in rows), QImage.Format.Format_ARGB32)
        grid.fill(QColor("#808080"))
        painter = QPainter(grid)
        for y, row in enumerate(rows):
            for x, image in enumerate(row):
                painter.drawImage(x * image.width(), y * image.height(), image)
        painter.end()
        grid.save(str(output / "presets.png"))

        panels = []
        for theme in ("dark", "light"):
            desktop.theme = theme
            companion.set_panel(True)
            wait(400)
            panels.append(shot(panel, output / f"panel-{theme}.png", "#5b6470"))
            registry.call("focus.start", {"label": "Physics: electrostatics"})
            companion.refresh()
            wait(300)
            panels.append(shot(panel, output / f"panel-{theme}-timer.png", "#5b6470"))
            registry.call("focus.stop", {})
            companion.set_panel(False)
        sheet(panels, output / "panel-all.png")
    finally:
        companion.close()
        registry.shutdown()
    for warning in warnings:
        print("qml warning:", warning)
    print(f"loaded={loaded} warnings={len(warnings)} -> {output}")
    del app
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
