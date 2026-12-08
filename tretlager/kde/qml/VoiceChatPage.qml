import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

// Voice chat: speak a sentence during the ride, it goes to the riders nearby (docs/voice-chat.md).
ColumnsPage {
    id: page
    title: i18n("Voice chat")

    readonly property var vc: backend.voiceChat
    readonly property var cfg: vc.settings || {}
    readonly property bool downloading: (vc.download || {}).id !== undefined && !(vc.download || {}).error
    readonly property var missing: {
        const out = []
        if (!vc.whisperPresent) out.push(vc.whisperModel)
        if (cfg.wake && vc.wakeAvailable && !vc.voskPresent) out.push(vc.voskId)
        return out
    }
    readonly property var errorText: ({
        "no companion link": i18n("No connection to the game – turn on the Companion link"),
        "no speech model": i18n("The speech model is missing"),
        "nothing heard": i18n("Nothing heard"),
        "not understood": i18n("Not understood"),
        "sending failed": i18n("Sending failed") })

    function word(w) { return w ? w.charAt(0).toUpperCase() + w.slice(1) : "" }
    function size(bytes) { return i18n("%1 MB", Math.round(bytes / 1000000)) }
    function phaseText() {
        switch (vc.phase) {
        case "listening": return i18n("Listening for “%1”", word(cfg.wake_word))
        case "recording": return i18n("Speak now – a pause ends the message")
        case "recognizing": return i18n("Recognising…")
        case "countdown": return i18n("Sending in %1 s", Math.ceil(vc.remaining))
        case "sending": return i18n("Sending…")
        case "sent": return vc.test ? i18n("Recognised (test, not sent)") : i18n("Sent")
        case "cancelled": return i18n("Cancelled")
        case "failed": return errorText[vc.error] || vc.error
        case "off": return i18n("Off")
        }
        return vc.active ? i18n("Ready – waiting for the trigger") : i18n("Ready – works during a ride")
    }

    Component.onCompleted: backend.refreshVoiceSources()

    PageHero {
        iconName: "audio-input-microphone"
        title: i18n("Voice chat")
        text: i18n("Speak a sentence during the ride and Tretlager sends it to the riders nearby. The speech recognition runs on this computer; no audio leaves it.")
    }

    PageMessage {
        visible: !page.vc.whisperAvailable
        type: Kirigami.MessageType.Error
        text: i18n("whisper.cpp is missing (whisper-server). The Flatpak of Tretlager brings it along.")
    }
    PageMessage {
        visible: page.cfg.enabled && !page.vc.companionOn
        type: Kirigami.MessageType.Warning
        text: page.vc.companionAllowed
              ? i18n("Messages reach Zwift through the Companion link. Turn on the watch remote and its “Zwift Companion link” – a watch is not needed for it.")
              : i18n("Not available while the sensors come through the Zwift Companion app: Zwift accepts only one phone per account.")
        actions: [
            Kirigami.Action {
                text: i18n("Watch remote")
                icon.name: "input-gamepad"
                visible: page.vc.companionAllowed
                onTriggered: applicationWindow().show("watch")
            }
        ]
    }
    PageMessage {
        visible: page.missing.length > 0 && page.vc.whisperAvailable
        type: (page.vc.download || {}).error ? Kirigami.MessageType.Error : Kirigami.MessageType.Information
        text: (page.vc.download || {}).error
              ? i18n("Download failed: %1", page.vc.download.error)
              : page.downloading
                ? i18n("Downloading the speech model… %1 of %2", page.size(page.vc.download.done), page.size(page.vc.download.total))
                : i18n("The speech recognition needs its models once (%1). After that it works without network.",
                       page.size((page.vc.whisperPresent ? 0 : page.vc.whisperSize)
                                 + (page.cfg.wake && !page.vc.voskPresent ? page.vc.voskSize : 0)))
        actions: [
            Kirigami.Action {
                text: i18n("Download")
                icon.name: "download"
                visible: !page.downloading
                onTriggered: backend.downloadVoiceModels(page.missing)
            }
        ]
    }

    leftCards: [
        FormCard.FormHeader {
            title: i18n("Voice chat")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("Uses the same undocumented connection as the Zwift Companion app. This contradicts Zwift's terms of service. Messages go to the public chat, like messages from the Companion app.")
            }
        },
        FormCard.FormCard {
            FormCard.FormSwitchDelegate {
                text: i18n("Voice messages to the chat")
                description: page.phaseText()
                checked: page.cfg.enabled === true
                onToggled: backend.setVoiceOption("enabled", checked)
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormTextDelegate {
                text: i18n("Connection to the game")
                icon.name: page.vc.chatReady ? "data-success" : "network-disconnect"
                description: page.vc.chatReady ? i18n("connected") : page.vc.companionOn ? i18n("waiting for Zwift") : i18n("Companion link off")
            }
        },

        FormCard.FormHeader {
            title: i18n("Trigger")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("Press once to start, a pause ends the message. Pressing again during the recording ends it at once, during the countdown it cancels the message.")
            }
        },
        FormCard.FormCard {
            FormCard.FormSwitchDelegate {
                text: i18n("Keyboard shortcut")
                description: !page.cfg.shortcut ? i18n("Off")
                           : page.vc.shortcutError !== "" ? i18n("Not available: %1", page.vc.shortcutError)
                           : page.vc.shortcutTrigger !== "" ? i18n("%1 – works while Zwift is in front", page.vc.shortcutTrigger)
                           : page.vc.shortcutActive ? i18n("No key yet – set it in the system settings under Shortcuts")
                           : i18n("The desktop asks once to confirm the key (Meta+Space)")
                checked: page.cfg.shortcut === true
                enabled: page.cfg.enabled === true
                onToggled: backend.setVoiceOption("shortcut", checked)
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormButtonDelegate {
                text: i18n("Shimano Di2 button")
                description: i18n("Set a D-Fly channel to “Voice chat message” on the page Shifting")
                icon.source: Qt.resolvedUrl("../../data/icons/tretlager-shifting-symbolic.svg")
                icon.color: Kirigami.Theme.textColor
                onClicked: applicationWindow().show("shifting")
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormTextDelegate {
                text: i18n("Watch")
                description: i18n("The Wristpilot action “Dictate chat message” starts a message")
                icon.name: "input-gamepad"
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormSwitchDelegate {
                text: i18n("Wake word")
                description: !page.vc.wakeAvailable ? i18n("Not available: Vosk is missing")
                           : i18n("Say “%1”, then the message. The microphone stays open during the ride; only this word is recognised until then.", page.word(page.cfg.wake_word))
                checked: page.cfg.wake === true
                enabled: page.cfg.enabled === true && page.vc.wakeAvailable
                onToggled: backend.setVoiceOption("wake", checked)
            }
            FormCard.FormComboBoxDelegate {
                visible: page.cfg.wake === true
                text: i18n("Word")
                model: (page.vc.wakeWords || []).map(w => page.word(w))
                currentIndex: Math.max(0, (page.vc.wakeWords || []).indexOf(page.cfg.wake_word))
                onActivated: function (i) { backend.setVoiceOption("wake_word", page.vc.wakeWords[i]) }
            }
        },

        FormCard.FormHeader { title: i18n("Before sending") },
        FormCard.FormCard {
            FormCard.FormComboBoxDelegate {
                text: i18n("Send after")
                description: page.vc.wakeAvailable && page.vc.voskPresent
                             ? i18n("Until then the text stands over Zwift. Cancel with the trigger or by saying “stop”.")
                             : i18n("Until then the text stands over Zwift. Cancel with the trigger.")
                model: [i18n("3 seconds"), i18n("5 seconds")]
                currentIndex: page.cfg.countdown === 5 ? 1 : 0
                onActivated: function (i) { backend.setVoiceOption("countdown", i === 1 ? 5 : 3) }
            }
        }
    ]

    rightCards: [
        FormCard.FormHeader { title: i18n("Microphone and recognition") },
        FormCard.FormCard {
            FormCard.FormComboBoxDelegate {
                id: mic
                readonly property var names: [""].concat((page.vc.sources || []).map(s => s.name))
                text: i18n("Microphone")
                description: i18n("A headset hears you better than the fan and the trainer")
                model: [i18n("System default")].concat((page.vc.sources || []).map(s => s.description))
                currentIndex: Math.max(0, names.indexOf(page.cfg.device || ""))
                onActivated: function (i) { backend.setVoiceOption("device", names[i]) }
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormComboBoxDelegate {
                readonly property var codes: ["de", "en", "auto"]
                text: i18n("Language")
                model: [i18n("German"), i18n("English"), i18n("Detect automatically")]
                currentIndex: Math.max(0, codes.indexOf(page.cfg.language))
                onActivated: function (i) { backend.setVoiceOption("language", codes[i]) }
            }
            FormCard.FormDelegateSeparator {}
            FormCard.FormComboBoxDelegate {
                readonly property var codes: ["base", "small"]
                text: i18n("Speech model")
                description: page.cfg.model === "small" ? i18n("More accurate, takes a few seconds per message (488 MB)")
                                                        : i18n("Fast, about a second per message (148 MB)")
                model: [i18n("Fast (base)"), i18n("Accurate (small)")]
                currentIndex: Math.max(0, codes.indexOf(page.cfg.model))
                onActivated: function (i) { backend.setVoiceOption("model", codes[i]) }
            }
        },

        FormCard.FormHeader {
            title: i18n("Try it")
            trailing: Kirigami.ContextualHelpButton {
                toolTipText: i18n("Records one sentence and shows what Tretlager understood. Nothing is sent.")
            }
        },
        FormCard.FormCard {
            FormCard.FormButtonDelegate {
                text: page.vc.test && page.vc.phase === "recording" ? i18n("Listening… press to finish") : i18n("Speak a test sentence")
                icon.name: "audio-input-microphone"
                enabled: page.vc.whisperPresent && page.vc.whisperAvailable
                         && ["recognizing", "countdown", "sending"].indexOf(page.vc.phase) < 0
                onClicked: page.vc.phase === "recording" ? backend.voiceTrigger() : backend.voiceTest()
            }
            Controls.ProgressBar {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.largeSpacing
                Layout.rightMargin: Kirigami.Units.largeSpacing
                visible: page.vc.phase === "recording"
                from: -70; to: -10
                value: page.vc.level
            }
            FormCard.FormTextDelegate {
                visible: page.vc.test && page.vc.phase !== "recording"
                text: page.vc.phase === "recognizing" ? i18n("Recognising…")
                    : page.vc.phase === "failed" ? (page.errorText[page.vc.error] || page.vc.error)
                    : page.vc.testResult
                description: i18n("Understood")
            }
        },

        FormCard.FormHeader { title: i18n("Last messages") },
        FormCard.FormCard {
            FormCard.FormPlaceholderMessageDelegate {
                visible: (page.vc.history || []).length === 0
                icon.name: "dialog-messages"
                text: i18n("No messages yet")
            }
            Repeater {
                model: page.vc.history || []
                delegate: ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    Layout.maximumWidth: Infinity
                    spacing: 0
                    FormCard.FormDelegateSeparator { visible: index > 0 }
                    FormCard.FormTextDelegate {
                        Layout.fillWidth: true
                        text: modelData.text
                        description: modelData.time
                    }
                }
            }
        }
    ]
}
