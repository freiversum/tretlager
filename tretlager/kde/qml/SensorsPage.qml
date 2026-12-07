import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

// Step 5 of the wizard and also the sensor management page from the sidebar.
ColumnsPage {
    id: page
    title: i18n("Sensors")

    property bool wizard: applicationWindow().inWizard
    readonly property var se: backend.sensors
    // Sensors through the Zwift Companion app on the phone: the bridge and everything about it is hidden
    readonly property bool companion: se.companion
    // A Di2 found by the search belongs to the page "Shifting"
    readonly property var found: se.found.filter(function (d) { return d.role !== "shifter" })
    readonly property var unstable: se.devices.filter(function (d) { return d.unstable && !d.compat })
    // Headphones and the like on the same adapter, while a sensor is still waiting
    readonly property var others: se.running && se.devices.some(function (d) { return d.enabled && d.state !== "connected" })
                                  ? (se.otherDevices || []) : []
    readonly property var roleText: ({ "trainer": i18n("Smart trainer"), "power": i18n("Power meter"),
        "cadence": i18n("Cadence sensor"), "heartrate": i18n("Heart rate strap"), "other": i18n("Sensor") })

    function signalText(rssi) {
        return i18n("%1 (%2 dBm)", rssi >= -65 ? i18n("strong") : rssi >= -80 ? i18n("medium") : i18n("weak"), rssi)
    }

    Component.onCompleted: backend.setSensorPolling(true)

    header: WizardHeader {
        visible: page.wizard
        stepId: "sensors"
        text: page.companion ? i18n("Have the phone with the Zwift Companion app at hand.")
                             : i18n("Pedal briefly and put on the heart rate strap.")
    }

    // --- Messages ---
    PageMessage {
        visible: page.se.error !== ""
        type: Kirigami.MessageType.Error
        text: page.se.error
    }
    PageMessage {
        visible: page.se.running && page.se.adapterMissing
        type: Kirigami.MessageType.Warning
        text: i18n("The selected Bluetooth adapter is unplugged or turned off. Until it is back, the bridge uses the built-in adapter and then switches back by itself.")
    }
    PageMessage {
        visible: page.others.length > 0
        type: Kirigami.MessageType.Warning
        text: page.others.some(function (o) { return o.audio })
            ? i18n("%1 is also connected through the sensors' Bluetooth adapter. While it plays audio, the adapter has hardly any time left for the sensors: they are no longer found or do not connect. Disconnect it, or connect it through another Bluetooth adapter.",
                   page.others.map(function (o) { return o.name }).join(", "))
            : i18n("Also connected through the sensors' Bluetooth adapter: %1. If a sensor does not connect, disconnect this device for a test.",
                   page.others.map(function (o) { return o.name }).join(", "))
    }
    PageMessage {
        visible: page.unstable.length > 0
        type: Kirigami.MessageType.Warning
        text: i18n("The connection to %1 drops often. Usually the radio path is too long. Remedy: move the computer closer to the trainer or place a USB Bluetooth dongle on an extension cable next to the trainer.",
                   page.unstable.map(function (d) { return d.name }).join(", "))
    }

    // --- Search at the top, paired sensors below ---
    leftCards: [
        // --- Companion app: nothing to pair here, only the steps on the phone and in Zwift ---
        FormCard.FormHeader {
            visible: page.companion
            title: i18n("Pairing through the Companion app")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("The Zwift Companion app connects to the trainer and heart rate strap through the phone's Bluetooth and passes them to Zwift over the local network. This computer needs no Bluetooth for it, and Tretlager's sensor bridge stays off.")
            }
        },
        FormCard.FormCard {
            visible: page.companion
            Repeater {
                model: [
                    [i18n("1. Same network"), "network-wireless",
                     i18n("Phone and computer must be on the same local network, without VPN and not on a guest network. Zwift on this computer connects to the phone, so the network must let the two reach each other.")],
                    [i18n("2. Open the Companion app"), "smartphone",
                     i18n("Sign in with the same Zwift account as here. The app needs the Bluetooth permission (Android: “Nearby devices”); without it Zwift searches and finds nothing. Leave the app open during the ride.")],
                    [i18n("3. Start Zwift"), "media-playback-start",
                     i18n("As soon as the Companion app reports that it is connected, Zwift's pairing screen searches for sensors through the phone. Select the trainer and heart rate strap there under their own names. If the list stays empty, switch the filter from “Recommended” to “All”.")],
                    [i18n("Sensors do not appear in Zwift"), "help-hint",
                     i18n("Pedal briefly and put on the strap, close other apps that hold the sensors, then restart the Companion app. Zwift and the app only connect while Zwift is running.")]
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
        },

        FormCard.FormHeader {
            visible: !page.companion
            title: i18n("Sensors nearby")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("The search takes about ten seconds and finds smart trainers, power meters, cadence sensors and heart rate straps. Pedal briefly beforehand so the trainer wakes up; a heart rate strap only transmits with skin contact.")
            }
        },
        FormCard.FormCard {
            visible: !page.companion
            FormCard.FormButtonDelegate {
                text: page.se.scanning ? i18n("Searching…") : i18n("Search for sensors")
                description: page.se.running ? "" : i18n("Turn on the sensor bridge for this.")
                icon.name: "system-search"
                enabled: page.se.running && !page.se.scanning
                onClicked: backend.scanDevices()
            }
            FormCard.FormDelegateSeparator { visible: page.se.scanned && !page.se.scanning }
            FormCard.FormPlaceholderMessageDelegate {
                visible: page.se.scanned && !page.se.scanning && page.found.length === 0
                icon.name: "edit-none"
                text: i18n("Nothing found")
                explanation: i18n("Wake up the trainer, put on the strap and search again.")
            }
            Repeater {
                model: page.se.scanning ? [] : page.found
                delegate: ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 0
                    FormCard.FormDelegateSeparator { visible: index > 0 }
                    FormCard.FormTextDelegate {
                        Layout.fillWidth: true
                        text: modelData.name
                        description: i18n("%1 · signal %2", page.roleText[modelData.role] || i18n("Sensor"), page.signalText(modelData.rssi))
                            + (modelData.compat_short ? "\n" + modelData.compat_short : "")
                        icon.name: modelData.compat ? "data-warning" : "network-bluetooth"
                        trailing: Controls.Button {
                            text: modelData.configured ? i18n("Paired") : i18n("Add")
                            icon.name: modelData.configured ? "dialog-ok" : "list-add"
                            enabled: !modelData.configured
                            onClicked: backend.addDevice(modelData.address, modelData.name, modelData.role)
                        }
                    }
                }
            }
        },

        FormCard.FormHeader { visible: !page.companion; title: i18n("Paired sensors") },
        FormCard.FormCard {
            visible: !page.companion
            FormCard.FormPlaceholderMessageDelegate {
                visible: page.se.devices.length === 0
                icon.name: "network-bluetooth"
                text: page.se.running ? i18n("No sensors paired yet") : i18n("Sensor bridge is off")
                explanation: page.se.running ? i18n("Search for sensors above and add them.")
                                             : i18n("Turn on the bridge to manage sensors.")
            }
            Repeater {
                model: page.se.devices
                delegate: ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 0
                    FormCard.FormDelegateSeparator { visible: index > 0 }
                    DeviceDelegate {
                        device: modelData
                        detailed: true
                        Layout.fillWidth: true
                        onRemoveRequested: backend.removeDevice(modelData.address)
                        onPauseRequested: function (pause) { backend.setDeviceEnabled(modelData.address, !pause) }
                    }
                }
            }
        }
    ]

    // --- Bridge ---
    rightCards: [
        FormCard.FormHeader {
            title: i18n("Sensors via")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("Zwift cannot use Bluetooth on Linux. Either Tretlager's sensor bridge on this computer connects to the trainer and heart rate strap, or the Zwift Companion app on the phone does. Use only one of the two: a sensor accepts one connection at a time.")
            }
        },
        FormCard.FormCard {
            FormCard.FormRadioDelegate {
                text: i18n("Tretlager sensor bridge")
                description: i18n("This computer connects to the sensors through Bluetooth. No phone needed.")
                checked: !page.companion
                enabled: !backend.launchInfo.zwiftRunning
                onToggled: if (checked) backend.setSensorSource("bridge")
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormRadioDelegate {
                text: i18n("Zwift Companion app")
                description: i18n("The phone connects to the sensors and passes them to Zwift over the network. The values reach Zwift through Zwift's own app.")
                checked: page.companion
                enabled: !backend.launchInfo.zwiftRunning
                onToggled: if (checked) backend.setSensorSource("companion")
            }
        },

        FormCard.FormHeader {
            visible: !page.companion
            title: i18n("Sensor bridge")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("The sensor bridge connects to the trainer and heart rate strap and offers them to Zwift as Wahoo devices with “Direct Connect”.")
            }
        },
        FormCard.FormCard {
            visible: !page.companion
            FormCard.FormSwitchDelegate {
                text: i18n("Sensor bridge")
                description: page.se.running ? i18n("Running and offering the sensors to Zwift") : i18n("Off – Zwift sees no sensors")
                checked: page.se.running
                enabled: page.se.installed
                onToggled: backend.setBridgeRunning(checked)
            }
            FormCard.FormDelegateSeparator { visible: page.se.adapters.length > 0 }
            FormCard.FormComboBoxDelegate {
                id: adapterBox
                visible: page.se.adapters.length > 1
                text: i18n("Bluetooth adapter")
                description: i18n("The bridge connects all sensors through this adapter.")
                enabled: page.se.running
                // Tell identical chips (two identical sticks) apart by their address
                model: page.se.adapters.map(function (a) {
                    const twins = page.se.adapters.filter(function (b) { return b.chip === a.chip }).length > 1
                    return twins ? a.chip + " (" + a.address + ")" : a.chip
                })
                currentIndex: page.se.adapters.findIndex(function (a) { return a.hci === page.se.adapterHci })
                onActivated: function (index) { backend.setBridgeAdapter(page.se.adapters[index].address) }
            }
            FormCard.FormTextDelegate {
                visible: page.se.adapters.length === 1
                text: i18n("Bluetooth adapter")
                description: page.se.adapters.length ? page.se.adapters[0].chip : ""
                trailing: Kirigami.ContextualHelpButton {
                    toolTipText: i18n("A USB Bluetooth dongle helps if the computer is far from the trainer (place it next to the trainer on an extension cable) or if the built-in chip does not get along with a sensor. Once plugged in, it can be selected here.")
                }
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSwitchDelegate {
                text: i18n("Start at login")
                description: i18n("Otherwise it starts with Tretlager and before every ride.")
                checked: page.se.autostart
                enabled: page.se.installed
                onToggled: backend.setBridgeAutostart(checked)
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSwitchDelegate {
                text: i18n("Offer on the network")
                description: page.se.network
                    ? i18n("Visible on the local network; any device on the network can then control the trainer.")
                    : i18n("Only needed if Zwift runs on another device (Apple TV, iPad, second computer).")
                checked: page.se.network
                enabled: page.se.installed && page.se.running
                onToggled: backend.setBridgeNetwork(checked)
            }
        }
    ]

    // --- Help: across the full width, cases in two columns (even count) ---
    bottomCards: [
        FormCard.FormHeader { visible: !page.companion; title: i18n("Troubleshooting") },
        FormCard.FormCard {
            visible: !page.companion
            GridLayout {
                Layout.fillWidth: true
                columns: page.wide ? 2 : 1
                columnSpacing: 0
                rowSpacing: 0
                Repeater {
                    model: [
                        [i18n("Sensor not in use right now"), "media-playback-pause",
                         i18n("Pause instead of removing: Tretlager then stops searching for it, and the pairing is kept.")],
                        [i18n("Zwift does not find the sensors"), "network-bluetooth",
                         i18n("The bridge must be running. In Zwift, select “Wahoo KICKR …” or “Wahoo HRM …” under Paired Devices.")],
                        [i18n("Heart rate far too high"), "emblem-important",
                         i18n("Moisten the electrodes, tighten the strap and wear only one strap. If that does not help, replace the strap's battery.")],
                        [i18n("Device stays at “Searching for the device…”"), "view-refresh",
                         i18n("Pedal briefly or unclip the strap for a moment; the bridge searches every ten seconds.")],
                        [i18n("Device never connects"), "data-warning",
                         i18n("Some sensors do not get along with certain Bluetooth chips. Tretlager reports known cases on the device; a USB Bluetooth dongle selected as the Bluetooth adapter helps then.")],
                        [i18n("Connection drops often"), "network-wireless-disconnected",
                         i18n("Bluetooth does not travel well through walls. Move the computer closer to the trainer or place a USB Bluetooth dongle on an extension cable next to the trainer.")]
                    ]
                    delegate: FormCard.FormTextDelegate {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.alignment: Qt.AlignTop
                        text: modelData[0]
                        icon.name: modelData[1]
                        description: modelData[2]
                    }
                }
            }
        }
    ]

    footer: WizardFooter {
        visible: page.wizard
        skipText: i18n("Skip")
        onSkip: applicationWindow().pageStack.push(Qt.resolvedUrl("FinishPage.qml"))
        nextEnabled: page.companion || page.se.devices.length > 0
        onNext: applicationWindow().pageStack.push(Qt.resolvedUrl("FinishPage.qml"))
    }
}
