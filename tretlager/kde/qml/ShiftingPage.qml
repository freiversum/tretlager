import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

// Virtual shifting: the Di2 buttons shift virtual gears, the sensor bridge adapts the resistance.
ColumnsPage {
    // Not "page": FormComboBoxDelegate has a property of that name, which hides the id inside
    // Repeater delegates.
    id: sp
    title: i18n("Shifting")

    readonly property var se: backend.sensors
    readonly property var sh: backend.shifting
    readonly property var cfg: sh.config || ({})
    readonly property var display: sh.display || ({})
    readonly property var sound: sh.sound || ({})
    readonly property bool on: sh.enabled === true
    readonly property bool bridge: se.running && !se.companion
    readonly property var foundShifters: se.found.filter(function (d) { return d.role === "shifter" })
    readonly property var trainer: se.devices.find(function (d) { return d.role === "trainer" && d.enabled })

    function grade(v) {
        return v === null || v === undefined ? "–" : i18n("%1 %", Number(v).toLocaleString(Qt.locale(), "f", 1))
    }
    function ratio(v) { return Number(v || 0).toLocaleString(Qt.locale(), "f", 2) }
    function stateLine(d) {
        switch (d.state) {
        case "connected": return i18n("Connected – press a button to try")
        case "connecting": return i18n("Searching – press a button so the derailleur wakes up")
        case "reading": return i18n("Found, connecting…")
        case "paused": return i18n("Paused")
        case "error": return d.error || i18n("Unreachable")
        }
        return i18n("Disconnected, trying again")
    }

    Component.onCompleted: backend.setSensorPolling(true)

    PageHero {
        iconName: Qt.resolvedUrl("../../data/icons/tretlager-shifting-symbolic.svg")
        title: i18n("Virtual shifting")
        text: i18n("Leave the chain on one gear. The buttons of your Shimano Di2 shift virtual gears, and Tretlager has the trainer brake as hard as the road in that gear would. Zwift itself does not notice.")
    }

    PageMessage {
        visible: sp.se.companion
        type: Kirigami.MessageType.Warning
        text: i18n("Virtual shifting needs Tretlager's sensor bridge. The sensors currently come through the Zwift Companion app (Sensors page).")
    }
    PageMessage {
        visible: !sp.se.companion && !sp.se.running
        type: Kirigami.MessageType.Information
        text: i18n("Turn on the sensor bridge on the Sensors page.")
    }
    PageMessage {
        visible: sp.bridge && sp.on && !sp.trainer
        type: Kirigami.MessageType.Warning
        text: i18n("No smart trainer is paired. Shifting only changes the resistance of a trainer with FTMS.")
    }
    PageMessage {
        visible: sp.on && sp.sh.erg === true
        type: Kirigami.MessageType.Information
        text: i18n("Zwift sets a target power right now (workout or ERG mode). Shifting rests until Zwift drives the trainer with the road again.")
    }

    leftCards: [
        FormCard.FormHeader { title: i18n("Shifting") },
        FormCard.FormCard {
            FormCard.FormSwitchDelegate {
                text: i18n("Virtual shifting")
                description: sp.on ? i18n("The buttons shift virtual gears; the chain stays on %1 × %2.", sp.cfg.chainring, sp.cfg.cog)
                                     : i18n("Off – the trainer gets Zwift's gradient unchanged")
                checked: sp.on
                enabled: sp.bridge
                onToggled: backend.setShiftingOption("enabled", checked)
            }
            FormCard.FormDelegateSeparator {}
            // Gear with the gear ladder; − and + to try without buttons
            FormCard.AbstractFormDelegate {
                Layout.fillWidth: true
                background: null
                enabled: sp.bridge && sp.on
                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    Controls.Button {
                        text: "−"
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.6
                        Layout.preferredWidth: height * 1.3
                        Accessible.name: i18n("Easier gear")
                        Controls.ToolTip.text: i18n("Easier gear")
                        Controls.ToolTip.visible: hovered
                        onClicked: backend.shift(-1)
                    }
                    ColumnLayout {
                        spacing: 0
                        Layout.minimumWidth: Kirigami.Units.gridUnit * 5
                        Controls.Label {
                            Layout.alignment: Qt.AlignHCenter
                            text: sp.sh.gear || "–"
                            font.pointSize: Kirigami.Theme.defaultFont.pointSize * 3
                            font.weight: Font.Light
                        }
                        Controls.Label {
                            Layout.alignment: Qt.AlignHCenter
                            text: i18n("of %1 · %2", sp.sh.gears || 0, sp.ratio(sp.sh.ratio))
                            color: Kirigami.Theme.disabledTextColor
                            font: Kirigami.Theme.smallFont
                        }
                    }
                    Controls.Button {
                        text: "+"
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.6
                        Layout.preferredWidth: height * 1.3
                        Accessible.name: i18n("Harder gear")
                        Controls.ToolTip.text: i18n("Harder gear")
                        Controls.ToolTip.visible: hovered
                        onClicked: backend.shift(1)
                    }
                    // Gear ladder: one bar per gear, height = ratio
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Kirigami.Units.gridUnit * 3
                        Layout.leftMargin: Kirigami.Units.largeSpacing
                        spacing: 2
                        Repeater {
                            model: sp.sh.ratios || []
                            delegate: Item {
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Rectangle {
                                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                                    height: parent.height * (0.12 + 0.88 * modelData / sp.sh.ratios[sp.sh.ratios.length - 1])
                                    radius: 1
                                    color: index + 1 === sp.sh.gear ? Kirigami.Theme.highlightColor
                                         : index + 1 === sp.sh.neutral ? Kirigami.Theme.disabledTextColor
                                         : Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, 0.18)
                                }
                            }
                        }
                    }
                }
            }
            FormCard.FormDelegateSeparator {}
            FormCard.AbstractFormDelegate {
                Layout.fillWidth: true
                background: null
                contentItem: GridLayout {
                    columns: 3
                    columnSpacing: Kirigami.Units.largeSpacing
                    Repeater {
                        model: [[sp.grade(sp.sh.zwift_grade), i18n("Gradient from Zwift")],
                                [sp.sh.erg ? i18n("ERG") : sp.grade(sp.sh.trainer_grade), i18n("to the trainer")],
                                [i18n("%1 km/h", Number(sp.sh.speed_kmh || 0).toLocaleString(Qt.locale(), "f", 1)), i18n("speed of the trainer")]]
                        delegate: ColumnLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 0
                            Controls.Label { text: modelData[0]; font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.3 }
                            Controls.Label { text: modelData[1]; color: Kirigami.Theme.disabledTextColor; font: Kirigami.Theme.smallFont }
                        }
                    }
                }
            }
        },

        FormCard.FormHeader {
            title: i18n("Shift buttons")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("Tretlager reads the buttons of a wireless Shimano Di2 (12-speed, e.g. 105, Ultegra, Dura-Ace) through the rear derailleur. The buttons must be assigned to D-Fly channels in Shimano's E-TUBE app.")
            }
        },
        FormCard.FormCard {
            Repeater {
                model: sp.se.shifters || []
                delegate: ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 0
                    FormCard.FormDelegateSeparator { visible: index > 0 }
                    FormCard.FormTextDelegate {
                        Layout.fillWidth: true
                        text: modelData.name
                        icon.name: modelData.state === "connected" ? "data-success"
                                 : modelData.state === "error" ? "data-warning" : "network-bluetooth"
                        description: sp.stateLine(modelData)
                            + (modelData.values && modelData.values.last_press ? " · " + i18n("last: channel %1", modelData.values.last_press) : "")
                        trailing: RowLayout {
                            Controls.ToolButton {
                                icon.name: modelData.enabled ? "media-playback-pause" : "media-playback-start"
                                text: modelData.enabled ? i18n("Pause") : i18n("Resume")
                                display: Controls.AbstractButton.IconOnly
                                Controls.ToolTip.text: text
                                Controls.ToolTip.visible: hovered
                                onClicked: backend.setDeviceEnabled(modelData.address, !modelData.enabled)
                            }
                            Controls.ToolButton {
                                icon.name: "edit-delete-remove"
                                text: i18n("Remove")
                                display: Controls.AbstractButton.IconOnly
                                Controls.ToolTip.text: text
                                Controls.ToolTip.visible: hovered
                                onClicked: backend.removeDevice(modelData.address)
                            }
                        }
                    }
                }
            }
            FormCard.FormDelegateSeparator { visible: (sp.se.shifters || []).length > 0 }
            FormCard.FormButtonDelegate {
                text: sp.se.scanning ? i18n("Searching…") : i18n("Search for Di2")
                description: sp.bridge ? i18n("Press a shift button first so the derailleur wakes up.") : i18n("Turn on the sensor bridge for this.")
                icon.name: "system-search"
                enabled: sp.bridge && !sp.se.scanning
                onClicked: backend.scanDevices()
            }
            FormCard.FormDelegateSeparator { visible: sp.se.scanned && !sp.se.scanning }
            FormCard.FormPlaceholderMessageDelegate {
                visible: sp.se.scanned && !sp.se.scanning && sp.foundShifters.length === 0
                icon.name: "edit-none"
                text: i18n("No Di2 found")
                explanation: i18n("Press a shift button and search again. A Di2 connected to a bike computer or the E-TUBE app is not visible to other devices.")
            }
            Repeater {
                model: sp.se.scanning ? [] : sp.foundShifters
                delegate: FormCard.FormTextDelegate {
                    required property var modelData
                    Layout.fillWidth: true
                    text: modelData.name
                    description: i18n("Shimano Di2 · signal %1 dBm", modelData.rssi)
                    icon.name: "network-bluetooth"
                    trailing: Controls.Button {
                        text: modelData.configured ? i18n("Paired") : i18n("Add")
                        icon.name: modelData.configured ? "dialog-ok" : "list-add"
                        enabled: !modelData.configured
                        onClicked: backend.addDevice(modelData.address, modelData.name, "shifter")
                    }
                }
            }
        },

        FormCard.FormHeader { title: i18n("Button assignment") },
        FormCard.FormCard {
            Repeater {
                model: [1, 2, 3, 4]
                delegate: ColumnLayout {
                    required property int modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 0
                    readonly property var actions: ["down", "up", "dictate", "none"]
                    FormCard.FormDelegateSeparator { visible: index > 0 }
                    FormCard.FormComboBoxDelegate {
                        Layout.fillWidth: true
                        text: i18n("D-Fly channel %1", modelData)
                        description: index < 2 ? i18n("Hold: three gears at once") : ""
                        model: [i18n("One gear easier"), i18n("One gear harder"), i18n("Voice chat message"), i18n("Nothing")]
                        currentIndex: Math.max(0, parent.actions.indexOf((sp.cfg.buttons || {})[String(modelData)] || "none"))
                        onActivated: function (i) { backend.setShiftingOption("button" + modelData, parent.actions[i]) }
                    }
                }
            }
        }
    ]

    rightCards: [
        FormCard.FormHeader {
            title: i18n("Feel")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("For every gear Tretlager works out how much force the road would take at your speed and sends the matching gradient to the trainer. So shifting also works on the flat and downhill. Zwift's trainer difficulty still applies.")
            }
        },
        FormCard.FormCard {
            FormCard.FormComboBoxDelegate {
                text: i18n("Gears")
                description: i18n("24 gears, spaced like a road cassette")
                readonly property var presets: ["standard", "compact", "wide"]
                model: [i18n("Standard (0.75–5.49)"), i18n("Compact (1.00–4.00)"), i18n("Wide (0.50–6.50)")]
                currentIndex: Math.max(0, presets.indexOf(sp.cfg.preset || "standard"))
                enabled: sp.bridge
                onActivated: function (i) { backend.setShiftingOption("preset", presets[i]) }
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSpinBoxDelegate {
                id: chainring
                label: i18n("Chainring on the trainer")
                from: 20; to: 60
                value: sp.cfg.chainring || 50
                enabled: sp.bridge
                onValueModified: debounce.restart()
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSpinBoxDelegate {
                id: cog
                label: i18n("Sprocket on the trainer")
                description: i18n("The chain stays here during the ride. Virtual gear %1 equals this gear.", sp.sh.neutral || "–")
                from: 9; to: 52
                value: sp.cfg.cog || 17
                enabled: sp.bridge
                onValueModified: debounce.restart()
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSpinBoxDelegate {
                id: mass
                label: i18n("Weight of rider and bike (kg)")
                description: i18n("As entered in Zwift, plus the bike")
                from: 30; to: 200
                value: sp.cfg.mass || 85
                enabled: sp.bridge
                onValueModified: debounce.restart()
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSwitchDelegate {
                text: i18n("Shift impulse")
                description: i18n("Briefly overdoes each shift so that the trainer reaches the new resistance sooner. For trainers that ease into a new gradient slowly, such as the KICKR.")
                checked: sp.cfg.boost === true
                enabled: sp.bridge
                onToggled: backend.setShiftingOption("boost", checked)
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSwitchDelegate {
                text: i18n("Zwift's own shifting (experimental)")
                description: i18n("Offers Zwift the trainer as one that supports virtual shifting, so that a Zwift Click or Play connected through the Companion app can shift. Zwift picks the gear, Tretlager adapts the resistance; the buttons of a Di2 rest. Restart Zwift after changing this.")
                checked: sp.cfg.native === true
                enabled: sp.bridge
                onToggled: backend.setShiftingOption("native", checked)
            }
            Timer {
                id: debounce
                interval: 600
                onTriggered: {
                    if (chainring.value !== sp.cfg.chainring) backend.setShiftingOption("chainring", chainring.value)
                    if (cog.value !== sp.cfg.cog) backend.setShiftingOption("cog", cog.value)
                    if (mass.value !== sp.cfg.mass) backend.setShiftingOption("mass", mass.value)
                }
            }
        },

        FormCard.FormHeader { title: i18n("Display") },
        FormCard.FormCard {
            FormCard.FormSwitchDelegate {
                text: i18n("Show the gear over Zwift")
                description: sp.sh.overlayAvailable ? i18n("A small box over the Zwift window during the ride")
                                                      : i18n("Only on the Plasma desktop")
                checked: sp.display.overlay === true
                enabled: sp.sh.overlayAvailable === true
                onToggled: backend.setGearDisplay("overlay", checked)
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormComboBoxDelegate {
                text: i18n("Position")
                readonly property var corners: ["left", "top-right", "top-left", "bottom-right", "bottom-left"]
                model: [i18n("Left, below the power"), i18n("Top right"), i18n("Top left"), i18n("Bottom right"), i18n("Bottom left")]
                currentIndex: Math.max(0, corners.indexOf(sp.display.corner || "left"))
                enabled: sp.sh.overlayAvailable === true && sp.display.overlay === true
                onActivated: function (i) { backend.setGearDisplay("corner", corners[i]) }
            }
        },

        FormCard.FormHeader { title: i18n("Shift sound") },
        FormCard.FormCard {
            FormCard.FormSwitchDelegate {
                text: i18n("Sound when shifting")
                description: sp.sh.soundAvailable ? i18n("A derailleur sound on the active audio output, also during the ride")
                                                    : i18n("Not available: Qt Multimedia is missing")
                checked: sp.sound.enabled === true
                enabled: sp.sh.soundAvailable === true
                onToggled: backend.setShiftSound("enabled", checked)
            }
            FormCard.FormDelegateSeparator {}
            FormCard.AbstractFormDelegate {
                enabled: sp.sh.soundAvailable === true && sp.sound.enabled === true
                background: null
                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    Controls.Label {
                        text: i18n("Volume")
                        Layout.fillWidth: true
                    }
                    Controls.Slider {
                        id: volume
                        from: 0; to: 100; stepSize: 5
                        value: sp.sound.volume === undefined ? 60 : sp.sound.volume
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                        onPressedChanged: if (!pressed) {
                            backend.setShiftSound("volume", value)
                            backend.playShiftSound("up-1")
                        }
                        Accessible.name: i18n("Volume")
                    }
                }
            }
            FormCard.FormDelegateSeparator {}
            FormCard.AbstractFormDelegate {
                enabled: sp.sh.soundAvailable === true
                background: null
                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing
                    Controls.Label {
                        text: i18n("Listen")
                        Layout.fillWidth: true
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        Controls.Button { text: i18n("Harder"); onClicked: backend.playShiftSound("up-1") }
                        Controls.Button { text: i18n("Easier"); onClicked: backend.playShiftSound("down-1") }
                        Controls.Button { text: i18n("Three harder"); onClicked: backend.playShiftSound("up-3") }
                        Controls.Button { text: i18n("Three easier"); onClicked: backend.playShiftSound("down-3") }
                    }
                }
            }
        },

        FormCard.FormHeader { title: i18n("Set up the Di2") },
        FormCard.FormCard {
            Repeater {
                model: [
                    [i18n("1. Assign D-Fly channels"), "smartphone",
                     i18n("In Shimano's E-TUBE app, assign the extra buttons on top of the levers to D-Fly channels: left channel 1, right channel 2. The shift paddles keep shifting the real derailleur.")],
                    [i18n("2. Close E-TUBE and the bike computer"), "network-disconnect",
                     i18n("The derailleur accepts only a few connections. Disconnect E-TUBE and, if needed, the bike computer before searching.")],
                    [i18n("3. Chain on the middle"), "configure",
                     i18n("Shift the real chain to the gear entered under “Feel” and leave it there during the ride.")]
                ]
                delegate: ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 0
                    FormCard.FormDelegateSeparator { visible: index > 0 }
                    FormCard.FormTextDelegate {
                        Layout.fillWidth: true
                        text: modelData[0]
                        icon.name: modelData[1]
                        description: modelData[2]
                    }
                }
            }
        }
    ]
}
