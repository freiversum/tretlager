import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami

// Voice chat over the Zwift window: recording, recognised text with countdown, sent/cancelled.
// Placed by a KWin script below the gear display (core/gearoverlay.py, show_voice). Clicks go
// through to Zwift; cancelling works with the trigger or by saying "stop".
Window {
    id: overlay
    title: "Tretlager Voice"  // the KWin script looks for this title; do not translate
    transientParent: null
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput
           | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    visible: backend.voiceChat.overlay === true
    width: box.implicitWidth
    height: box.implicitHeight

    readonly property var vc: backend.voiceChat
    readonly property bool small: vc.phase === "listening" || vc.phase === "sent" && !vc.text
                                  || vc.phase === "cancelled"
    readonly property real wide: Kirigami.Units.gridUnit * 20

    readonly property var errorText: ({
        "no companion link": i18n("no connection to the game"), "no speech model": i18n("speech model missing"),
        "nothing heard": i18n("nothing heard"), "not understood": i18n("not understood"),
        "sending failed": i18n("sending failed") })

    function status() {
        switch (vc.phase) {
        case "listening": return i18n("Listening for “%1”", ((vc.settings || {}).wake_word || "").replace(/^./, c => c.toUpperCase()))
        case "recording": return i18n("Speak now… a pause ends the message")
        case "recognizing": return i18n("Recognising…")
        case "countdown": return i18n("Chat · sending in %1 s", Math.ceil(vc.remaining))
        case "sending": return i18n("Sending…")
        case "sent": return i18n("Sent")
        case "cancelled": return i18n("Cancelled")
        case "failed": return i18n("Not sent: %1", errorText[vc.error] || vc.error)
        }
        return ""
    }

    Rectangle {
        id: box
        anchors.fill: parent
        implicitWidth: overlay.small ? col.implicitWidth + Kirigami.Units.gridUnit * 1.2 : overlay.wide
        implicitHeight: col.implicitHeight + Kirigami.Units.gridUnit * 0.9
        radius: Kirigami.Units.cornerRadius * 1.5
        color: Qt.rgba(0.08, 0.09, 0.10, 0.82)

        ColumnLayout {
            id: col
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
            anchors.leftMargin: Kirigami.Units.gridUnit * 0.6
            anchors.rightMargin: Kirigami.Units.gridUnit * 0.6
            spacing: Kirigami.Units.smallSpacing

            RowLayout {
                spacing: Kirigami.Units.smallSpacing
                Rectangle {   // red dot while the microphone records
                    visible: overlay.vc.phase === "recording"
                    width: Kirigami.Units.smallSpacing * 2.5
                    height: width
                    radius: width / 2
                    color: "#da4453"
                    SequentialAnimation on opacity {
                        running: overlay.vc.phase === "recording"
                        loops: Animation.Infinite
                        NumberAnimation { to: 0.25; duration: 500 }
                        NumberAnimation { to: 1; duration: 500 }
                    }
                }
                Kirigami.Icon {
                    visible: overlay.vc.phase === "listening"
                    source: "audio-input-microphone"
                    color: "#b9c2cb"
                    isMask: true
                    implicitWidth: Kirigami.Units.iconSizes.small
                    implicitHeight: implicitWidth
                }
                Controls.Label {
                    text: overlay.status()
                    color: overlay.vc.phase === "sent" ? "#7fd69c" : overlay.vc.phase === "failed" ? "#f08a95" : "#b9c2cb"
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                }
            }
            Controls.Label {
                visible: !overlay.small && overlay.vc.text !== "" && overlay.vc.phase !== "recording"
                Layout.fillWidth: true
                text: overlay.vc.text
                color: "white"
                wrapMode: Text.Wrap
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.15
            }
            Rectangle {   // level while recording, time left during the countdown
                visible: overlay.vc.phase === "recording" || overlay.vc.phase === "countdown"
                Layout.fillWidth: true
                implicitHeight: Kirigami.Units.smallSpacing
                radius: height / 2
                color: "#4d545b"
                Rectangle {
                    height: parent.height
                    radius: parent.radius
                    color: overlay.vc.phase === "recording" ? "#27ae60" : "#3daee9"
                    width: parent.width * (overlay.vc.phase === "recording"
                           ? Math.max(0, Math.min(1, (overlay.vc.level + 70) / 60))
                           : overlay.vc.remaining / Math.max(1, (overlay.vc.settings || {}).countdown || 3))
                    Behavior on width { NumberAnimation { duration: 100 } }
                }
            }
            Controls.Label {
                visible: overlay.vc.phase === "countdown"
                text: i18n("Cancel: trigger again or say “stop”")
                color: "#8d969e"
                font.pointSize: Kirigami.Theme.smallFont.pointSize
            }
        }
    }
}
