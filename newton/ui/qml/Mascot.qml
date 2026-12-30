// Newton, the desktop companion: a layer-shell surface in the bottom-right corner.
// The characters are drawn by newton/core/mascots.py, one frame per mood. Only the
// transform and visibility of those frames change (old integrated GPU), and nothing
// loops while idle.
import QtQuick
import QtQuick.Window
import org.kde.layershell 1.0 as LayerShell

Window {
    id: win
    readonly property int side: companion.size + 20
    property int posRight: companion.marginRight
    property int posBottom: companion.marginBottom
    property bool dragging: false
    readonly property bool expanded: dragging && width > side
    readonly property string mood: hover.containsMouse && companion.mood === "idle" ? "hover" : companion.mood
    readonly property bool animate: !companion.reducedMotion
    readonly property bool hideInFullscreen: companion.hideInFullscreen
    onHideInFullscreenChanged: update() // a layer change applies on the next commit

    function endDrag() {
        pet.tracking = false
        dragging = false
        width = side // the compositor's configure replaced the bindings
        height = side
        update()
    }

    width: side
    height: side
    color: "transparent"
    title: "Newton companion"
    visible: companion.mascotVisible && !companion.capturing

    LayerShell.Window.scope: "dock"
    // KWin keeps an active fullscreen window above LayerTop and below LayerOverlay.
    LayerShell.Window.layer: companion.hideInFullscreen
        ? LayerShell.Window.LayerTop : LayerShell.Window.LayerOverlay
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.exclusionZone: 0
    LayerShell.Window.anchors: dragging
        ? LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom
          | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
        : LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorRight
    LayerShell.Window.margins.right: dragging ? 0 : posRight
    LayerShell.Window.margins.bottom: dragging ? 0 : posBottom

    Item {
        id: pet
        width: win.side
        height: win.side
        property point pointer
        property point grab
        property bool tracking: false
        x: !win.expanded ? 0 : !tracking ? win.width - win.posRight - width
            : Math.max(0, Math.min(win.width - width, pointer.x - grab.x))
        y: !win.expanded ? 0 : !tracking ? win.height - win.posBottom - height
            : Math.max(0, Math.min(win.height - height, pointer.y - grab.y))

        Item {
            id: art
            width: 128
            height: 128
            anchors.centerIn: parent
            scale: companion.size / 128

            readonly property var frames: companion.frames
            readonly property int pixels: Math.ceil(companion.size * Screen.devicePixelRatio)
            property bool blinking: false
            property bool mouthOpen: true
            property real hop: 0
            property real squash: 0 // positive flattens, negative stretches
            property real sway: 0
            property real lean: win.mood === "listening" ? -6 : 0
            Behavior on lean { enabled: win.animate; NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }

            readonly property string pose: {
                if (win.dragging) return "listening"
                switch (win.mood) {
                case "responding": return mouthOpen ? "talking" : "idle"
                case "celebrating": return "happy"
                case "hover":
                case "listening":
                case "thinking":
                case "sleeping": return win.mood
                default: return blinking ? "blink" : "idle"
                }
            }

            component Frame: Image {
                width: 128
                height: 128
                sourceSize: Qt.size(art.pixels, art.pixels)
            }

            Frame {
                source: art.frames.shadow
                transform: Scale { origin.x: 64; origin.y: 118; xScale: 1 + art.hop / 40; yScale: xScale }
            }

            Item {
                width: 128
                height: 128
                transform: [
                    Scale { origin.x: 64; origin.y: 112; xScale: 1 + art.squash; yScale: 1 - art.squash },
                    Rotation { origin.x: 64; origin.y: 112; angle: art.lean + art.sway },
                    Translate { y: art.hop }
                ]
                Repeater {
                    model: ["idle", "blink", "hover", "listening", "thinking", "talking", "happy", "sleeping"]
                    Frame {
                        required property string modelData
                        source: art.frames[modelData]
                        visible: art.pose === modelData
                    }
                }
            }

            Repeater {
                model: 6
                Rectangle {
                    required property int index
                    property real spread: 0
                    readonly property real angle: index * Math.PI / 3
                    visible: win.mood === "celebrating" && win.animate
                    width: 7; height: 7; radius: 2
                    color: index % 2 ? "#ffd34d" : companion.bodyColor
                    x: 61 + Math.cos(angle) * 58 * spread
                    y: 61 + Math.sin(angle) * 58 * spread
                    opacity: 1 - spread
                    NumberAnimation on spread {
                        running: visible; from: 0; to: 1; duration: 900; easing.type: Easing.OutCubic
                    }
                }
            }
        }
    }

    // A change of mood lands with a small squash; a hover also gets a wiggle.
    onMoodChanged: {
        breathe.stop()
        art.squash = 0
        if (!animate || mood === "celebrating") return
        pop.restart()
        if (mood === "hover") wiggle.restart()
    }
    SequentialAnimation {
        id: pop
        NumberAnimation { target: art; property: "squash"; to: 0.07; duration: 70; easing.type: Easing.OutQuad }
        NumberAnimation { target: art; property: "squash"; to: 0; duration: 260; easing.type: Easing.OutBack }
    }
    SequentialAnimation {
        id: wiggle
        onStopped: art.sway = 0
        NumberAnimation { target: art; property: "sway"; to: 6; duration: 110; easing.type: Easing.OutQuad }
        NumberAnimation { target: art; property: "sway"; to: -4; duration: 150; easing.type: Easing.InOutQuad }
        NumberAnimation { target: art; property: "sway"; to: 0; duration: 160; easing.type: Easing.InOutQuad }
    }

    // Idle life is only a blink or a breath now and then: short animations, no loop.
    Timer {
        interval: 3500 + Math.random() * 3000
        running: win.visible && win.animate && win.mood === "idle"
        repeat: true
        onTriggered: {
            interval = 3500 + Math.random() * 3000
            if (Math.random() < 0.35) breathe.restart()
            else blink.restart()
        }
    }
    SequentialAnimation {
        id: blink
        PropertyAction { target: art; property: "blinking"; value: true }
        PauseAnimation { duration: 120 }
        PropertyAction { target: art; property: "blinking"; value: false }
    }
    SequentialAnimation {
        id: breathe
        NumberAnimation { target: art; property: "squash"; to: -0.025; duration: 700; easing.type: Easing.InOutSine }
        NumberAnimation { target: art; property: "squash"; to: 0; duration: 700; easing.type: Easing.InOutSine }
    }
    SequentialAnimation {
        running: win.mood === "thinking" && win.animate
        loops: Animation.Infinite
        onStopped: art.sway = 0
        NumberAnimation { target: art; property: "sway"; to: 4; duration: 1100; easing.type: Easing.InOutSine }
        NumberAnimation { target: art; property: "sway"; to: -4; duration: 1100; easing.type: Easing.InOutSine }
    }
    Timer {
        interval: 160
        running: win.mood === "responding" && win.animate
        repeat: true
        onTriggered: art.mouthOpen = !art.mouthOpen
        onRunningChanged: art.mouthOpen = true
    }
    SequentialAnimation {
        running: win.mood === "celebrating" && win.animate
        loops: 2
        onStopped: { art.hop = 0; art.squash = 0 }
        NumberAnimation { target: art; property: "squash"; to: 0.1; duration: 90 }
        ParallelAnimation {
            NumberAnimation { target: art; property: "hop"; to: -12; duration: 180; easing.type: Easing.OutQuad }
            NumberAnimation { target: art; property: "squash"; to: -0.05; duration: 180 }
        }
        NumberAnimation { target: art; property: "hop"; to: 0; duration: 200; easing.type: Easing.InQuad }
        NumberAnimation { target: art; property: "squash"; to: 0.1; duration: 80 }
        NumberAnimation { target: art; property: "squash"; to: 0; duration: 160; easing.type: Easing.OutBack }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onPressed: e => pet.grab = Qt.point(e.x, e.y)
        onPositionChanged: e => {
            if (!(pressedButtons & Qt.LeftButton)) return
            if (!win.dragging && Math.hypot(e.x - pet.grab.x, e.y - pet.grab.y) < 8) return
            win.dragging = true
            if (win.expanded) { pet.pointer = Qt.point(e.x, e.y); pet.tracking = true }
        }
        onReleased: {
            if (!win.dragging) { companion.togglePanel(); return }
            if (win.expanded && pet.tracking) {
                win.posRight = win.width - pet.x - win.side
                win.posBottom = win.height - pet.y - win.side
                companion.saveMargins(win.posRight, win.posBottom)
            }
            win.endDrag()
        }
        // Without this a lost grab would leave a full-screen surface eating clicks.
        onCanceled: if (win.dragging) win.endDrag()
    }
}
