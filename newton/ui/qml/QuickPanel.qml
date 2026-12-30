// The compact panel that opens beside the mascot.
import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import org.kde.layershell 1.0 as LayerShell

Window {
    id: panel
    readonly property bool dark: companion.theme !== "light"
    readonly property color bg: dark ? "#1f1f1c" : "#ffffff"
    readonly property color raised: dark ? "#2e2e29" : "#efede6"
    readonly property color line: dark ? "#33332e" : "#e0ddd3"
    readonly property color text: dark ? "#ecebe4" : "#1d1c19"
    readonly property color soft: dark ? "#bfbdb3" : "#4b4942"
    readonly property color accent: dark ? "#4fc1b0" : "#12766c"
    readonly property color onAccent: dark ? "#08201d" : "#ffffff"
    property bool wasActive: false

    function has(item) { return companion.items.indexOf(item) !== -1 }

    width: 340
    height: column.implicitHeight + 28
    color: "transparent"
    title: "Newton quick panel"
    visible: companion.panelOpen && !companion.capturing

    LayerShell.Window.scope: "newton-panel"
    LayerShell.Window.layer: LayerShell.Window.LayerTop
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand
    LayerShell.Window.exclusionZone: 0
    LayerShell.Window.anchors: LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorRight
    LayerShell.Window.margins.right: companion.marginRight
    LayerShell.Window.margins.bottom: companion.marginBottom
        + (companion.mascotVisible ? companion.size + 28 : 0)

    onVisibleChanged: {
        wasActive = false
        if (visible) { requestActivate(); question.forceActiveFocus() }
    }
    onActiveChanged: {
        if (active) wasActive = true
        else if (wasActive && visible) companion.closePanel()
    }

    component Press: Rectangle {
        id: press
        property string label
        property bool primary: false
        property bool quiet: false
        property bool leading: false
        signal clicked()
        implicitHeight: 34
        implicitWidth: caption.implicitWidth + 24
        radius: 8
        color: primary ? panel.accent : area.containsMouse ? panel.raised : quiet ? "transparent" : panel.raised
        opacity: area.pressed ? 0.8 : 1
        border.width: activeFocus ? 2 : 0
        border.color: panel.accent
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: label
        Keys.onReturnPressed: clicked()
        Keys.onSpacePressed: clicked()
        Text {
            id: caption
            anchors.verticalCenter: parent.verticalCenter
            x: press.leading ? 8 : (parent.width - width) / 2
            text: press.label
            color: press.primary ? panel.onAccent : press.quiet ? panel.soft : panel.text
            font.pixelSize: 13
        }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: press.clicked() }
    }

    Rectangle {
        anchors.fill: parent
        radius: 16
        color: panel.bg
        border.color: panel.line

        Keys.onEscapePressed: companion.closePanel()

        ColumnLayout {
            id: column
            x: 14
            y: 14
            width: parent.width - 28
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Text { text: "Newton"; color: panel.text; font.pixelSize: 16; font.bold: true }
                Text { text: companion.statusText; color: panel.soft; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                Press { label: "✕"; quiet: true; implicitWidth: 34; Accessible.name: "Close"; onClicked: companion.closePanel() }
            }

            Press {
                visible: panel.has("capture")
                Layout.fillWidth: true
                primary: true
                label: "Ask about my screen   (Meta+Alt+G)"
                onClicked: companion.capture()
            }
            Press {
                visible: panel.has("lens")
                Layout.fillWidth: true
                label: "Search selection on Google Lens   (Meta+Alt+F)"
                onClicked: companion.lensSearch()
            }

            Rectangle {
                visible: panel.has("chat")
                Layout.fillWidth: true
                implicitHeight: 36
                radius: 8
                color: panel.raised
                border.width: question.activeFocus ? 2 : 0
                border.color: panel.accent
                TextInput {
                    id: question
                    anchors.fill: parent
                    anchors.margins: 10
                    verticalAlignment: TextInput.AlignVCenter
                    color: panel.text
                    font.pixelSize: 13
                    clip: true
                    selectByMouse: true
                    activeFocusOnTab: true
                    maximumLength: 2000
                    Accessible.name: "Ask a doubt"
                    onAccepted: { if (text.trim().length) { companion.ask(text); text = "" } }
                    Keys.onEscapePressed: companion.closePanel()
                }
                Text {
                    anchors.fill: question
                    verticalAlignment: Text.AlignVCenter
                    visible: question.text.length === 0
                    text: "Ask anything, then press Enter"
                    color: panel.soft
                    font.pixelSize: 13
                }
            }

            RowLayout {
                visible: panel.has("timer") && companion.timerAvailable
                Layout.fillWidth: true
                Text {
                    text: companion.timerText
                    color: panel.text
                    font.pixelSize: 24
                    font.features: { "tnum": 1 }
                }
                Text { text: companion.timerLabel; color: panel.soft; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                Press { label: companion.timerRunning ? "Pause" : "Start"; onClicked: companion.timerToggle() }
                Press { visible: companion.timerActive; label: "End"; quiet: true; onClicked: companion.timerStop() }
            }

            ColumnLayout {
                visible: panel.has("tasks") && companion.tasks.length > 0
                Layout.fillWidth: true
                spacing: 2
                Text { text: "Today"; color: panel.soft; font.pixelSize: 12 }
                Repeater {
                    model: companion.tasks
                    Press {
                        required property var modelData
                        Layout.fillWidth: true
                        quiet: true
                        leading: true
                        label: "○  " + (modelData.title.length > 36 ? modelData.title.slice(0, 35) + "…" : modelData.title)
                        Accessible.name: "Complete " + modelData.title
                        onClicked: companion.completeTask(modelData.id)
                    }
                }
            }

            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: panel.line }

            RowLayout {
                Layout.fillWidth: true
                Press { visible: panel.has("dashboard"); label: "Open Newton"; onClicked: companion.openApp("home") }
                Item { Layout.fillWidth: true }
                Press { label: companion.mascotVisible ? "Hide mascot" : "Show mascot"; quiet: true; onClicked: companion.toggleMascot() }
                Press { label: "Quit"; quiet: true; onClicked: companion.quit() }
            }
        }
    }
}
