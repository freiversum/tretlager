"""Voice chat: speak a sentence during the ride, Tretlager recognises it on the computer and sends it
to the riders nearby (docs/voice-chat.md).

- audio.py   microphone (parec, 16 kHz mono) and end of the sentence by level
- whisper.py speech to text with whisper.cpp (whisper-server, model stays loaded during the ride)
- wake.py    wake word and "stop" with Vosk (one word plus "unknown", cheap enough to run all ride)
- models.py  model downloads with fixed checksums
- shortcut.py global shortcut through the GlobalShortcuts portal
"""
