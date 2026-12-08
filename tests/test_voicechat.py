"""Voice chat: segmentation, whisper output, model downloads, wake word results and the whole flow
with a fake microphone, fake whisper and a fake Zwift."""

import hashlib
import io
import math
import struct
import threading
import time
import zipfile

import pytest

from tretlager.core import paths, state, voicechat
from tretlager.core.voice import audio, models, wake, whisper
from tretlager.wristpilot import companion


@pytest.fixture(autouse=True)
def tmp_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "STATE", tmp_path / "state")
    monkeypatch.setattr(models, "MODELS", tmp_path / "models")


def tone(seconds: float, db: float, freq: float = 220.0) -> bytes:
    amp = 32767 * 10 ** (db / 20) * math.sqrt(2)
    n = int(seconds * audio.RATE)
    return struct.pack(f"<{n}h", *(int(amp * math.sin(2 * math.pi * freq * i / audio.RATE)) for i in range(n)))


def frames(pcm: bytes) -> list[bytes]:
    return [pcm[i:i + audio.FRAME_BYTES] for i in range(0, len(pcm), audio.FRAME_BYTES)]


# --- audio ---

def test_level_db():
    assert audio.level_db(bytes(960)) == -90.0
    assert abs(audio.level_db(tone(0.03, -20)) + 20) < 0.5


def test_segmenter_ends_after_pause_and_keeps_pre_roll():
    seg = audio.Segmenter(-60)
    for f in frames(tone(1.0, -65) + tone(1.0, -20) + tone(1.5, -65)):
        seg.feed(f)
        if seg.done:
            break
    assert seg.done and seg.started and not seg.timed_out
    seconds = len(seg.audio) / 2 / audio.RATE
    assert 1.0 + 0.9 <= seconds <= 1.0 + 0.3 + 1.0  # speech, pause, at most the pre-roll more


def test_segmenter_times_out_on_silence_and_learns_noise():
    seg = audio.Segmenter(-70)
    for f in frames(tone(6.0, -40)):   # loud fan, nobody speaks
        seg.feed(f)
        if seg.done:
            break
    assert seg.timed_out and seg.audio == b""
    assert seg.floor > -45


def test_segmenter_finish_without_speech():
    seg = audio.Segmenter()
    seg.feed(tone(0.03, -70))
    seg.finish()
    assert seg.done and seg.timed_out


def test_sources_skip_monitors():
    class R:
        returncode = 0
        stdout = ('[{"name":"alsa_input.usb","description":"Headset"},'
                  '{"name":"alsa_output.pci.monitor","description":"Monitor"}]')
    assert audio.sources(run=lambda *a, **k: R()) == [{"name": "alsa_input.usb", "description": "Headset"}]


# --- whisper ---

@pytest.mark.parametrize("raw,out", [
    (" Danke fürs Ziehen, ich bleibe am Hinterrad.\n", "Danke fürs Ziehen, ich bleibe am Hinterrad."),
    ("[Musik] Ride On! (Lachen)", "Ride On!"),
    ("Untertitel im Auftrag des ZDF, 2020", ""),
    (" Vielen Dank fürs Zuschauen!", ""),
    ("  ", ""),
])
def test_clean(raw, out):
    assert whisper.clean(raw) == out


def test_wav_header():
    data = whisper.wav_bytes(bytes(3200))
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE" and len(data) == 44 + 3200


# --- chat line ---

def test_chat_text():
    assert companion.chat_text(" a \n b ") == "a b"
    out = companion.chat_text("wort " * 60, 20)
    assert len(out) <= 20 and out.endswith("wort")


# --- models ---

def _zip(folder: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(f"{folder}/am/final.mdl", b"x")
    return buf.getvalue()


def _opener(payload: bytes):
    def open_(url, timeout=0):
        return io.BytesIO(payload)
    return open_


def test_download_vosk_checks_and_unpacks():
    payload = _zip("vosk-test")
    m = models.Model("t", "vosk", "https://example.invalid/vosk-test.zip", hashlib.sha256(payload).hexdigest(),
                     len(payload), "vosk-test")
    seen = []
    path = models.download(m, lambda d, t: seen.append(d), opener=_opener(payload))
    assert path.is_dir() and (path / "am" / "final.mdl").read_bytes() == b"x" and m.present
    assert seen[-1] == len(payload)
    assert not list(models.MODELS.glob(".part-*"))


def test_download_rejects_wrong_checksum():
    m = models.Model("t", "whisper", "https://example.invalid/ggml-x.bin", "0" * 64, 3)
    with pytest.raises(models.DownloadError, match="checksum"):
        models.download(m, opener=_opener(b"abc"))
    assert not m.present and not list(models.MODELS.iterdir())


def test_download_rejects_paths_outside_the_folder():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("vosk-test/../../evil", b"x")
    payload = buf.getvalue()
    m = models.Model("t", "vosk", "https://example.invalid/v.zip", hashlib.sha256(payload).hexdigest(),
                     len(payload), "vosk-test")
    with pytest.raises(models.DownloadError, match="unexpected"):
        models.download(m, opener=_opener(payload))


def test_catalog_pins_checksums():
    for m in (*models.WHISPER.values(), *models.VOSK.values()):
        assert len(m.sha256) == 64 and m.url.startswith("https://") and m.size > 10**7


# --- wake word ---

def test_pick_needs_confidence_and_word():
    res = {"result": [{"word": "[unk]", "conf": 1.0, "end": 1.0}, {"word": "tretlager", "conf": 0.95, "end": 2.5}]}
    assert wake.pick(res, ("tretlager",)) == ("tretlager", 2.5)
    assert wake.pick({"result": [{"word": "tretlager", "conf": 0.5, "end": 1}]}, ("tretlager",)) is None
    assert wake.pick({"text": ""}, ("tretlager",)) is None


def test_wake_words_have_no_short_stop_words():
    assert "nein" not in wake.STOP_WORDS["de"] and "no" not in wake.STOP_WORDS["en"]
    assert voicechat.settings()["wake_word"] in wake.WAKE_WORDS[voicechat.settings()["language"]]


# --- settings ---

def test_settings_validate():
    assert voicechat.settings()["enabled"] is False
    assert not voicechat.set_option("countdown", "5")       # wrong type
    assert voicechat.set_option("countdown", 5) and voicechat.settings()["countdown"] == 5
    state.update("voice_chat", countdown=4, model="huge", language="fr")
    s = voicechat.settings()
    assert (s["countdown"], s["model"], s["language"]) == (3, "base", voicechat.DEFAULTS["language"])


# --- flow ---

class FakeMic:
    """Plays a scripted signal, then silence, in real time-ish (no sleeping: frames are fast)."""
    script = b""

    def __init__(self, device=""):
        self.pcm = FakeMic.script
        self.pos = 0
        self.closed = False

    def read(self):
        if self.pos < len(self.pcm):
            f = self.pcm[self.pos:self.pos + audio.FRAME_BYTES]
            self.pos += audio.FRAME_BYTES
        else:
            f = tone(0.03, -70)
        time.sleep(0.002)
        return f

    def close(self):
        self.closed = True


class FakeWhisper:
    heard: list = []

    def __init__(self, model, language="de"):
        self.model, self.language = model, language

    def start(self):
        pass

    def stop(self):
        pass

    def transcribe(self, pcm):
        FakeWhisper.heard.append(len(pcm))
        return "Danke fürs Ziehen"


@pytest.fixture
def flow(monkeypatch):
    monkeypatch.setattr(audio, "Microphone", FakeMic)
    monkeypatch.setattr(whisper, "WhisperServer", FakeWhisper)
    monkeypatch.setattr(whisper, "available", lambda: True)
    monkeypatch.setattr(wake, "available", lambda: False)
    models.MODELS.mkdir(parents=True)
    models.WHISPER["base"].path.write_bytes(b"model")
    monkeypatch.setattr(voicechat, "SHOWN", 0.2)
    FakeWhisper.heard = []
    FakeMic.script = tone(0.3, -70) + tone(0.8, -20) + tone(1.2, -70)
    voicechat.set_option("enabled", True)
    voicechat.set_option("countdown", 3)
    sent, phases = [], []
    vc = voicechat.VoiceChat(send=lambda t: sent.append(t) or True, chat_ready=lambda: True)
    vc.on_change = lambda: phases.append(vc.phase) if not phases or phases[-1] != vc.phase else None
    vc.start()
    yield vc, sent, phases
    vc.stop()


def wait_for(cond, timeout=8.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_flow_records_recognises_counts_down_and_sends(flow, monkeypatch):
    vc, sent, phases = flow
    monkeypatch.setattr(voicechat, "settings", lambda: dict(voicechat.DEFAULTS, enabled=True, countdown=3,
                                                             wake_word="tretlager"))
    start = time.monotonic()
    vc.trigger()
    assert wait_for(lambda: sent, 10)
    assert sent == ["Danke fürs Ziehen"] and vc.history[0]["text"] == "Danke fürs Ziehen"
    assert time.monotonic() - start >= 3.0          # the countdown ran
    for p in ("recording", "recognizing", "countdown", "sending", "sent"):
        assert p in phases
    assert FakeWhisper.heard and FakeWhisper.heard[0] > 0.8 * audio.RATE * 2


def test_flow_cancel_during_countdown(flow):
    vc, sent, phases = flow
    vc.trigger()
    assert wait_for(lambda: vc.phase == "countdown")
    vc.trigger()
    assert wait_for(lambda: "cancelled" in phases)
    time.sleep(0.3)
    assert sent == []


def test_flow_test_mode_never_sends(flow):
    vc, sent, phases = flow
    vc.trigger(test=True)
    assert wait_for(lambda: vc.test_result == "Danke fürs Ziehen")
    assert "countdown" not in phases and sent == []


def test_flow_needs_companion_link(flow):
    vc, sent, phases = flow
    vc.chat_ready = lambda: False
    vc.trigger()
    assert wait_for(lambda: vc.phase == "failed" and vc.error == "no companion link")
    assert "recording" not in phases


def test_flow_nothing_heard(flow):
    vc, sent, phases = flow
    FakeMic.script = b""
    vc.trigger()
    assert wait_for(lambda: vc.error == "nothing heard", 10)
    assert sent == [] and not FakeWhisper.heard


def test_wake_word_prefill_starts_the_message(flow, monkeypatch):
    """The audio after the wake word (same breath) is the start of the message."""
    vc, sent, phases = flow

    class FakeSpotter:
        def __init__(self, model_dir, words):
            self.n = 0
            self.words = words

        def feed(self, frame):
            self.n += 1
            # "tretlager" ends at 0.6 s; Vosk reports it at the pause after the message (~2 s)
            if "tretlager" in self.words and self.n == 2000 // audio.FRAME_MS:
                return ("tretlager", 0.6)
            return None

    monkeypatch.setattr(wake, "available", lambda: True)
    monkeypatch.setattr(wake, "Spotter", FakeSpotter)
    (models.MODELS / models.VOSK["de"].folder).mkdir()
    (models.MODELS / models.VOSK["en"].folder).mkdir()
    monkeypatch.setattr(voicechat, "settings", lambda: dict(voicechat.DEFAULTS, enabled=True, wake=True,
                                                             wake_word="tretlager", countdown=3))
    FakeMic.script = tone(0.3, -70) + tone(0.3, -20) + tone(0.1, -70) + tone(0.9, -20) + tone(2.0, -70)
    vc.set_active(True)
    assert wait_for(lambda: sent, 12)
    # recorded audio = the message after the wake word, not the word itself
    assert 0.9 * audio.RATE * 2 <= FakeWhisper.heard[0] <= 2.5 * audio.RATE * 2
