// Newton, the desktop companion: a layer-shell surface in the bottom-right corner.
// Geometry matches docs/design/mascot/*.svg on a 128x128 canvas. Only transforms
// and opacity animate (old integrated GPU), and nothing loops while idle.
import QtQuick
import QtQuick.Window
import QtQuick.Shapes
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

            readonly property color body: companion.bodyColor
            readonly property color ink: "#fff9ee"
            readonly property color spark: "#f2b134"
            property real blink: 1

            Rectangle { x: 30; y: 113; width: 68; height: 10; radius: 5; color: "#000000"; opacity: 0.18 }

            Item {
                id: character
                width: 128
                height: 128
                property real hop: 0
                transform: [
                    Scale { origin.x: 64; origin.y: 111; yScale: win.mood === "sleeping" ? 0.92 : 1 },
                    Translate { y: character.hop }
                ]

                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        fillColor: art.body
                        strokeColor: "transparent"
                        PathSvg { path: "M47 30 H74 L98 54 C101 66 104 77 104 89 C104 104 89 111 64 111 C39 111 24 104 24 89 C24 72 27 55 30 45 C33 35 38 30 47 30 Z" }
                    }
                }
                Shape {
                    id: fold
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    transform: Rotation {
                        origin.x: 74; origin.y: 54
                        angle: win.mood === "hover" || win.mood === "celebrating" ? -12 : 0
                        Behavior on angle { NumberAnimation { duration: 160; easing.type: Easing.OutBack } }
                    }
                    ShapePath {
                        fillColor: art.spark
                        strokeColor: "transparent"
                        PathSvg { path: "M74 30 L98 54 H81 C77 54 74 51 74 47 Z" }
                    }
                }
                Repeater {
                    model: [45, 71]
                    Rectangle {
                        required property int modelData
                        x: modelData; y: 62; width: 8; height: 15; radius: 4
                        color: art.ink
                        transform: Scale {
                            origin.y: 7.5
                            yScale: win.mood === "sleeping" ? 0.15 : art.blink
                        }
                    }
                }
                Shape {
                    anchors.fill: parent
                    visible: win.mood !== "responding"
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: art.ink
                        strokeWidth: 3
                        fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathSvg { path: "M56 87 Q62 91 68 87" }
                    }
                }
                Shape {
                    anchors.fill: parent
                    visible: win.mood === "responding"
                    preferredRendererType: Shape.CurveRenderer
                    transform: Scale { id: mouth; origin.x: 62; origin.y: 85 }
                    ShapePath {
                        fillColor: art.ink
                        strokeColor: "transparent"
                        PathSvg { path: "M53 85 H71 C71 91 67 96 62 96 C57 96 53 91 53 85 Z" }
                    }
                }
            }

            Item {
                id: orbit
                width: 128
                height: 128
                Rectangle {
                    x: 103
                    y: win.mood === "sleeping" ? 100 : win.mood === "hover" ? 11 : 17
                    width: 14; height: 14; radius: 7
                    color: art.spark
                    border.color: art.body
                    border.width: 3
                    scale: win.mood === "listening" ? 1.35 : 1
                    Behavior on y { NumberAnimation { duration: 200 } }
                }
            }

            Text {
                x: 92; y: 26
                visible: win.mood === "sleeping"
                text: "z z"
                color: art.body
                font.pixelSize: 20
                font.bold: true
            }

            Repeater {
                id: confetti
                model: 6
                Rectangle {
                    required property int index
                    property real spread: 0
                    readonly property real angle: index * Math.PI / 3
                    visible: win.mood === "celebrating" && win.animate
                    width: 7; height: 7; radius: 2
                    color: index % 2 ? art.spark : art.body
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

    // Blink now and then: a single short animation, not a loop.
    Timer {
        interval: 4000 + Math.random() * 3000
        running: win.visible && win.animate && win.mood !== "sleeping"
        repeat: true
        onTriggered: { interval = 4000 + Math.random() * 3000; blinkAnimation.start() }
    }
    SequentialAnimation {
        id: blinkAnimation
        NumberAnimation { target: art; property: "blink"; to: 0.1; duration: 70 }
        NumberAnimation { target: art; property: "blink"; to: 1; duration: 70 }
    }
    SequentialAnimation {
        running: win.mood === "thinking" && win.animate
        loops: Animation.Infinite
        onStopped: orbit.rotation = 0
        NumberAnimation { target: orbit; property: "rotation"; from: -20; to: 20; duration: 1200; easing.type: Easing.InOutSine }
        NumberAnimation { target: orbit; property: "rotation"; from: 20; to: -20; duration: 1200; easing.type: Easing.InOutSine }
    }
    SequentialAnimation {
        running: win.mood === "responding" && win.animate
        loops: Animation.Infinite
        NumberAnimation { target: mouth; property: "yScale"; from: 0.35; to: 1; duration: 140 }
        NumberAnimation { target: mouth; property: "yScale"; from: 1; to: 0.35; duration: 140 }
    }
    SequentialAnimation {
        running: win.mood === "celebrating" && win.animate
        loops: 2
        onStopped: character.hop = 0
        NumberAnimation { target: character; property: "hop"; to: -14; duration: 180; easing.type: Easing.OutQuad }
        NumberAnimation { target: character; property: "hop"; to: 0; duration: 240; easing.type: Easing.InQuad }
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
