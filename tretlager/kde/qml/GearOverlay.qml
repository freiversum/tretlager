import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami

// Gear display over the Zwift window during a ride with virtual shifting. Tretlager cannot place
// a window itself under Wayland: a KWin script (core/gearoverlay.py) finds it by its title, keeps it
// above Zwift and moves it into the chosen corner. Clicks go through to Zwift.
Window {
    id: overlay
    title: "Tretlager Gear"  // the KWin script looks for this title; do not translate
    transientParent: null    // not tied to the main window, which is minimised during the ride
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput
           | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    visible: backend.shifting.overlay === true
    width: box.implicitWidth
    height: box.implicitHeight

    readonly property var sh: backend.shifting

    Rectangle {
        id: box
        anchors.fill: parent
        implicitWidth: row.implicitWidth + Kirigami.Units.gridUnit * 1.4
        implicitHeight: row.implicitHeight + Kirigami.Units.gridUnit * 0.6
        radius: Kirigami.Units.cornerRadius * 1.5
        color: Qt.rgba(0.08, 0.09, 0.10, 0.78)

        RowLayout {
            id: row
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing * 1.5
            Controls.Label {
                text: i18n("Gear")
                color: "#d0d4d8"
                Layout.alignment: Qt.AlignBaseline
            }
            Controls.Label {
                id: gear
                text: overlay.sh.gear || "–"
                color: overlay.sh.erg ? "#8a9096" : "white"
                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 2.4
                Layout.alignment: Qt.AlignBaseline
                // Brief flash on every shift
                Behavior on text {
                    SequentialAnimation {
                        PropertyAction { target: box; property: "color"; value: Qt.rgba(0.24, 0.68, 0.91, 0.9) }
                        PauseAnimation { duration: 220 }
                        ColorAnimation { target: box; property: "color"; to: Qt.rgba(0.08, 0.09, 0.10, 0.78); duration: 280 }
                    }
                }
            }
            Controls.Label {
                text: overlay.sh.erg ? i18n("ERG") : "/ " + (overlay.sh.gears || 0)
                color: "#9aa2a9"
                Layout.alignment: Qt.AlignBaseline
            }
        }
    }
}
