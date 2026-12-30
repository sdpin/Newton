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

            readonly property var look: companion.look
            readonly property color body: look.bodyColor
            readonly property color spark: look.spark
            property real blink: 1
            property real glance: 0

            // Shape for the morphing preset: two ripples and a squash, eased without overshoot.
            property real ripple2: look.morph && win.mood === "responding" ? 0.07 : 0
            property real ripple3: !look.morph ? 0 : win.mood === "celebrating" ? 0.13 : win.mood === "thinking" ? 0.08 : 0
            property real wide: win.mood === "sleeping" ? 1.12 : win.mood === "listening" ? 0.92 : win.mood === "hover" ? 1.04 : 1
            property real tall: win.mood === "sleeping" ? 0.84 : win.mood === "listening" ? 1.08 : win.mood === "hover" ? 0.97 : 1
            Behavior on ripple2 { enabled: win.animate; NumberAnimation { duration: 320; easing.type: Easing.OutExpo } }
            Behavior on ripple3 { enabled: win.animate; NumberAnimation { duration: 320; easing.type: Easing.OutExpo } }
            Behavior on wide { enabled: win.animate; NumberAnimation { duration: 260; easing.type: Easing.OutExpo } }
            Behavior on tall { enabled: win.animate; NumberAnimation { duration: 260; easing.type: Easing.OutExpo } }

            function blobPath(a2, a3) {
                let path = ""
                for (let i = 0; i < 48; i++) {
                    const t = i / 48 * 2 * Math.PI
                    const r = 37 * (1 + a2 * Math.cos(2 * t) + a3 * Math.cos(3 * t + Math.PI / 2))
                    path += (i ? " L" : "M") + (64 + r * Math.cos(t)).toFixed(2) + " " + (74 + r * Math.sin(t)).toFixed(2)
                }
                return path + " Z"
            }

            component Part: Shape {
                required property var modelData
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                transform: Rotation {
                    origin.x: modelData.wiggle ? modelData.wiggle[0] : 0
                    origin.y: modelData.wiggle ? modelData.wiggle[1] : 0
                    angle: modelData.wiggle && (win.mood === "hover" || win.mood === "celebrating") ? -12 : 0
                    Behavior on angle { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                }
                ShapePath {
                    fillColor: modelData.fill
                    strokeColor: modelData.stroke
                    strokeWidth: modelData.width > 0 ? modelData.width : -1
                    capStyle: ShapePath.RoundCap
                    joinStyle: ShapePath.RoundJoin
                    PathSvg { path: modelData.d }
                }
            }

            Rectangle { x: 30; y: 113; width: 68; height: 10; radius: 5; color: "#000000"; opacity: 0.18 }

            Item {
                id: character
                width: 128
                height: 128
                property real hop: 0
                transform: [
                    Scale { origin.x: 64; origin.y: 111; xScale: art.wide; yScale: art.tall },
                    Translate { y: character.hop }
                ]

                Repeater { model: art.look.behind; delegate: Part {} }
                Shape {
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        fillColor: art.body
                        strokeColor: "transparent"
                        PathSvg { path: art.look.morph ? art.blobPath(art.ripple2, art.ripple3) : art.look.body }
                    }
                }
                Repeater { model: art.look.front; delegate: Part {} }

                Item {
                    width: 128
                    height: 128
                    transform: Translate { x: art.glance }

                    Repeater {
                        model: art.look.eyes.style === "happy" ? [] : art.look.eyes.centers
                        Rectangle {
                            required property var modelData
                            x: modelData[0] - width / 2
                            y: modelData[1] - height / 2
                            width: art.look.eyes.w
                            height: art.look.eyes.h
                            radius: art.look.eyes.style === "square" ? 3 : width / 2
                            color: art.look.eyes.color
                            transform: Scale {
                                origin.y: art.look.eyes.h / 2
                                yScale: win.mood === "sleeping" ? 0.15 : art.blink
                            }
                        }
                    }
                    Repeater {
                        model: art.look.eyes.style === "happy" ? art.look.eyes.arcs : []
                        Shape {
                            required property var modelData
                            anchors.fill: parent
                            preferredRendererType: Shape.CurveRenderer
                            ShapePath {
                                strokeColor: art.look.eyes.color
                                strokeWidth: 4
                                fillColor: "transparent"
                                capStyle: ShapePath.RoundCap
                                PathSvg { path: modelData }
                            }
                        }
                    }
                }

                Shape {
                    anchors.fill: parent
                    visible: art.look.mouth.shown && win.mood !== "responding"
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: art.look.mouth.color
                        strokeWidth: 3
                        fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathSvg { path: art.look.mouth.smile }
                    }
                }
                Shape {
                    anchors.fill: parent
                    visible: art.look.mouth.shown && win.mood === "responding"
                    preferredRendererType: Shape.CurveRenderer
                    transform: Scale { id: mouth; origin.x: art.look.mouth.x; origin.y: art.look.mouth.y - 3 }
                    ShapePath {
                        fillColor: art.look.mouth.color
                        strokeColor: "transparent"
                        PathSvg { path: art.look.mouth.open }
                    }
                }
            }

            Item {
                id: orbit
                width: 128
                height: 128
                visible: art.look.dot || win.mood === "thinking" || win.mood === "listening"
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

    // Idle life is only a blink or a glance now and then: short animations, no loop.
    Timer {
        interval: 4000 + Math.random() * 3000
        running: win.visible && win.animate && win.mood !== "sleeping"
        repeat: true
        onTriggered: {
            interval = 4000 + Math.random() * 3000
            if (Math.random() < 0.3 && win.mood === "idle") {
                glanceAnimation.to = Math.random() < 0.5 ? -3 : 3
                glanceAnimation.start()
            } else {
                blinkAnimation.start()
            }
        }
    }
    SequentialAnimation {
        id: glanceAnimation
        property real to: 3
        NumberAnimation { target: art; property: "glance"; to: glanceAnimation.to; duration: 140; easing.type: Easing.OutExpo }
        PauseAnimation { duration: 700 }
        NumberAnimation { target: art; property: "glance"; to: 0; duration: 180; easing.type: Easing.OutExpo }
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
