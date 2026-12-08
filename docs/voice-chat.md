# Voice chat

Speak a sentence during the ride; Tretlager recognises it on the computer and sends it to the
riders nearby. Inspired by zMod's "voice dictation" (Windows only, Windows speech engine, a
*Dictate* button, a pause ends the phrase, draft then *Send to Zwift*). Decided 2026-12-08:
variant **C** (button triggers by default, wake word optional, off at first) with **countdown**
confirmation. Mockup: [mockups/voice-chat.html](mockups/voice-chat.html).

## Flow

```
trigger ──► record until a pause ──► whisper.cpp ──► text over Zwift, countdown 3 s ──► Companion link
            (press again: end now)                    (press again / "stop": cancel)     SOCIAL_PLAYER_ACTION
```

| Part | Where | Notes |
|---|---|---|
| Microphone | `core/voice/audio.py` | `parec`, 16 kHz mono; `Segmenter` measures the room for 0.25 s after the trigger, speech = 12 dB above the floor, 0.9 s pause ends it, 15 s at most, 5 s without speech = "nothing heard" |
| Speech to text | `core/voice/whisper.py` | `whisper-server` (whisper.cpp 1.9.5) on 127.0.0.1, model kept loaded during the ride only; prompt with Zwift words; drops `[Musik]`, subtitle credits and other whisper hallucinations |
| Wake word, "stop" | `core/voice/wake.py` | Vosk small model with a grammar (word + `[unk]`), libvosk via ctypes; only **final** results with confidence ≥ 0.8 count |
| Models | `core/voice/models.py` | downloaded on request, SHA-256 pinned, into `~/.local/share/tretlager/models` |
| Shortcut | `core/voice/shortcut.py` | GlobalShortcuts portal (dbus-fast), preferred Meta+Space, the desktop asks once |
| Flow, settings | `core/voicechat.py` | one worker thread, `state.json` → `voice_chat` |
| Sending | `wristpilot/companion.py` `CompanionLink.chat()` | `CompanionToGameCommand` type 25 (`SOCIAL_PLAYER_ACTION`), field 11 `SocialPlayerAction{athleteId, toAthleteId 0, type TEXT_MESSAGE, firstName, lastName, message, avatar, countryCode, messageGroupType GLOBAL}` – as Sauce for Zwift's `chatMessage()` |
| Di2 button | bridge `shifting.py` / `service.py` | channel set to `dictate` → D-Bus signal `ButtonPressed("dictate")`, works with shifting off |
| Watch | Wristpilot action `0x82` (`DICTATE`) | handled by Tretlager through `Engine.handlers`; the watch app has no tile for it yet |
| Box over Zwift | `VoiceOverlay.qml`, `gearoverlay.show_voice()` | KWin script, left below the gear display |

## Measurements (2026-12-08)

- whisper.cpp on smokki (CPU, 4 threads), one 3 s sentence: model `base` 0.9 s, `small` 3.6–4.2 s.
  Default is `base`; during a ride Zwift competes for the CPU.
- Vosk `vosk-model-small-de-0.15`: "tretlager", "funkspruch", "durchsage", "computer", "stopp",
  "abbrechen" are in the vocabulary ("zwift" is not, so no "Hey Zwift").
- Partial results under a grammar trigger far too often; final results with confidence did not
  trigger on a 7 s negative sentence. "nein" as a stop word gave false hits (removed).
- Vosk reports the wake word only at the next pause. Whatever followed the word in the same breath
  is taken from the 20 s ring buffer as the start of the message.

## Limits and open points

- Needs the Companion link (*Watch remote* page). Without a watch the remote must still be switched
  on; the Bluetooth service for the watch then simply waits.
- Not tested in a real ride yet: does the game accept chat messages from the "phone", does it
  show them nearby, what is the length limit (cut at 200 characters, at a word boundary).
- No Vulkan build of whisper.cpp: the NVIDIA GPU is busy with Zwift; CPU is enough for `base`.
- The watch app (Wristpilot) needs a tile or button for the action `DICTATE`.
