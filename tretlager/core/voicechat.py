"""Voice chat: a spoken sentence goes to the riders nearby (docs/voice-chat.md).

Flow: trigger (shortcut, watch, Di2 button or wake word) -> record until a pause -> whisper.cpp
-> the text stands over Zwift for a few seconds (countdown) -> sent over the Companion link.
Pressing the trigger again or saying "stop" during the countdown cancels.

Everything runs in one worker thread; the interface reads `snapshot()` and calls the thread-safe
methods. Settings in state.json ("voice_chat"). Off by default.
"""

from __future__ import annotations

import threading
import time
from typing import Callable

from ..i18n import LANGUAGE
from . import applog, state
from .voice import audio, models, wake, whisper

PHASES = ("off", "idle", "listening", "recording", "recognizing", "countdown", "sending", "sent",
          "failed", "cancelled")
SHOWN = 2.0            # how long "sent", "cancelled" and errors stay over Zwift
LEVEL_EVERY = 0.1      # level meter updates
HISTORY = 5
PREFILL_MAX = 20.0     # seconds of audio kept while listening for the wake word

DEFAULTS = {"enabled": False, "language": "de" if LANGUAGE == "de" else "en", "model": "base", "device": "",
            "wake": False, "wake_word": "", "countdown": 3, "shortcut": True}
LANGUAGES = ("de", "en", "auto")
COUNTDOWNS = (3, 5)


def settings() -> dict:
    raw = state.load().get("voice_chat", {})
    out = dict(DEFAULTS)
    for k, v in raw.items():
        if k in out and type(v) is type(out[k]):
            out[k] = v
    if out["language"] not in LANGUAGES:
        out["language"] = DEFAULTS["language"]
    if out["model"] not in models.WHISPER:
        out["model"] = "base"
    if out["countdown"] not in COUNTDOWNS:
        out["countdown"] = 3
    words = wake_words(out["language"])
    if out["wake_word"] not in words:
        out["wake_word"] = words[0]
    return out


def set_option(name: str, value) -> bool:
    if name not in DEFAULTS or type(value) is not type(DEFAULTS[name]):
        return False
    state.update("voice_chat", **{name: value})
    return True


def wake_words(language: str) -> tuple[str, ...]:
    return wake.WAKE_WORDS["en" if language == "en" else "de"]


def vosk_model(language: str) -> models.Model:
    return models.VOSK["en" if language == "en" else "de"]


class VoiceChat:
    """`send(text) -> bool` sends to Zwift, `chat_ready()` says whether the Companion link is up.
    `on_change()` is called from the worker thread."""

    def __init__(self, send: Callable[[str], bool], chat_ready: Callable[[], bool],
                 on_change: Callable[[], None] = lambda: None) -> None:
        self.send = send
        self.chat_ready = chat_ready
        self.on_change = on_change
        self.phase = "off"
        self.text = ""
        self.error = ""
        self.remaining = 0.0
        self.level = -90.0
        self.test_result = ""
        self.history: list[dict] = []
        self.download: dict = {}      # {"id", "done", "total", "error"} while a model downloads
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = False
        self._active = False          # a ride runs: preload whisper, listen for the wake word
        self._pressed = False         # trigger pressed (again)
        self._test = False            # recording from the page: recognise, never send
        self._meter = False           # page wants the level meter
        self._mic: audio.Microphone | None = None
        self._whisper: whisper.WhisperServer | None = None
        self._thread: threading.Thread | None = None
        self._floor = audio.FloorTracker()
        self._prefill: list[bytes] = []   # audio after the wake word, start of the sentence

    # --- Thread-safe API ---

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop = False
        self._thread = threading.Thread(target=self._run, name="voice-chat", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop = True
        self._wake.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(5)
        self._thread = None

    def set_active(self, on: bool) -> None:
        if on != self._active:
            self._active = on
            self._wake.set()

    def trigger(self, test: bool = False) -> None:
        """Start recording; while recording: end the sentence now; during the countdown: cancel."""
        with self._lock:
            self._pressed = True
            if self.phase in ("idle", "listening", "sent", "failed", "cancelled"):
                self._test = test
        self._wake.set()

    def set_meter(self, on: bool) -> None:
        self._meter = on
        self._wake.set()

    def fetch_models(self, ids: list[str]) -> None:
        threading.Thread(target=self._download, args=(ids,), name="voice-models", daemon=True).start()

    def snapshot(self) -> dict:
        cfg = settings()
        w, v = models.WHISPER[cfg["model"]], vosk_model(cfg["language"])
        return {
            "phase": self.phase, "text": self.text, "error": self.error, "remaining": round(self.remaining, 1),
            "level": round(self.level), "test": self._test, "testResult": self.test_result,
            "history": list(self.history), "download": dict(self.download), "settings": cfg,
            "whisperModel": w.id, "whisperPresent": w.present, "whisperSize": w.size,
            "voskPresent": v.present, "voskSize": v.size, "voskId": v.id,
            "whisperAvailable": whisper.available(), "wakeAvailable": wake.available(),
            "wakeWords": list(wake_words(cfg["language"])), "chatReady": bool(self.chat_ready()),
            "active": self._active,
        }

    # --- Worker ---

    def _set(self, phase: str, **kw) -> None:
        self.phase = phase
        for k, v in kw.items():
            setattr(self, k, v)
        self.on_change()

    def _take_press(self) -> bool:
        with self._lock:
            p, self._pressed = self._pressed, False
        return p

    def _run(self) -> None:
        self._set("idle")
        try:
            while not self._stop:
                cfg = settings()
                self._sync_whisper(cfg)
                if self._take_press():
                    self._sentence(cfg)
                    continue
                listen = self._active and cfg["wake"] and wake.available() and vosk_model(cfg["language"]).present
                if listen or self._meter:
                    self._listen(cfg, listen)
                    continue
                self._close_mic()
                if self.phase != "idle":
                    self._set("idle")
                self._wake.wait(1.0)
                self._wake.clear()
        except Exception as e:  # noqa: BLE001 - keep the app running, report on the page
            applog.warning("Voice chat stopped: %s", e)
            self._set("failed", error=str(e))
        finally:
            self._close_mic()
            if self._whisper:
                self._whisper.stop()
                self._whisper = None
            self._set("off")

    def _sync_whisper(self, cfg: dict) -> None:
        """Keep the model loaded during the ride; free the memory after it."""
        model = models.WHISPER[cfg["model"]]
        lang = cfg["language"]
        w = self._whisper
        if w and (not self._active or w.model != model.path or w.language != lang):
            w.stop()
            self._whisper = w = None
        if self._active and not w and model.present and whisper.available():
            self._whisper = whisper.WhisperServer(model.path, lang)
            try:
                self._whisper.start()
                applog.info("Voice chat: speech model %s loaded", model.id)
            except whisper.WhisperError as e:
                applog.warning("Voice chat: %s", e)
                self._whisper = None

    def _open_mic(self, cfg: dict) -> audio.Microphone:
        if not self._mic:
            self._mic = audio.Microphone(cfg["device"])
        return self._mic

    def _close_mic(self) -> None:
        if self._mic:
            self._mic.close()
            self._mic = None

    def _listen(self, cfg: dict, wake_on: bool) -> None:
        """Microphone open between sentences: level meter and/or wake word, until something changes."""
        try:
            mic = self._open_mic(cfg)
        except OSError as e:
            self._set("failed", error=str(e))
            self._wake.wait(SHOWN)
            return
        spotter = None
        if wake_on:
            try:
                spotter = wake.Spotter(vosk_model(cfg["language"]).path, (cfg["wake_word"],))
            except Exception as e:  # noqa: BLE001
                applog.warning("Voice chat: wake word unavailable (%s)", e)
        self._set("listening" if spotter else "idle")
        self._wake.clear()
        last = 0.0
        frames: list[bytes] = []          # since the spotter started; Vosk reports times on this axis
        keep = int(PREFILL_MAX * 1000 / audio.FRAME_MS)
        dropped = 0
        while not self._stop and not self._wake.is_set():
            frame = mic.read()
            if not frame:
                self._close_mic()
                self._set("failed", error="microphone stream ended")
                return
            db = audio.level_db(frame)
            self._floor.feed(db)
            now = time.monotonic()
            if self._meter and now - last >= LEVEL_EVERY:   # only the page shows it, not the ride
                last = now
                self.level = db
                self.on_change()
            if not spotter:
                continue
            frames.append(frame)
            if len(frames) > keep:
                frames.pop(0)
                dropped += 1
            hit = spotter.feed(frame)
            if hit:
                # Vosk reports the word only at the next pause: whatever followed it is the start
                # of the message ("Tretlager, thanks for the pull" in one breath).
                first = int(hit[1] * 1000 / audio.FRAME_MS) - dropped
                applog.info("Voice chat: wake word heard")
                with self._lock:
                    self._prefill = frames[max(0, first):]
                    self._pressed, self._test = True, False
                return
        self._wake.clear()

    def _sentence(self, cfg: dict) -> None:
        test = self._test
        if not test and not self.chat_ready():
            self._show("failed", error="no companion link")
            return
        model = models.WHISPER[cfg["model"]]
        if not model.present or not whisper.available():
            self._show("failed", error="no speech model")
            return
        try:
            mic = self._open_mic(cfg)
        except OSError as e:
            self._show("failed", error=str(e))
            return
        # 1. record until a pause
        with self._lock:
            prefill, self._prefill = self._prefill, []
        # after the wake word the room is known and the message may follow at once: no calibration
        seg = audio.Segmenter(self._floor.floor, calibrate=not prefill)
        for frame in prefill:
            seg.feed(frame)
        if seg.done and not seg.started:      # only silence after the wake word: wait for the message
            seg = audio.Segmenter(self._floor.floor, calibrate=False)
        self._set("recording", text="", error="", remaining=0.0)
        last = 0.0
        while not seg.done:
            if self._take_press() or self._stop:
                seg.finish()
                break
            frame = mic.read()
            if not frame:
                seg.finish()
                break
            db = seg.feed(frame)
            now = time.monotonic()
            if now - last >= LEVEL_EVERY:
                last = now
                self.level = db
                self.on_change()
        if not (self._active and cfg["wake"]) and not self._meter:
            self._close_mic()
        self._floor.floor = seg.floor   # the latest measurement of the room
        if seg.timed_out or not seg.audio:
            self._show("failed", error="nothing heard")
            return
        # 2. recognise
        self._set("recognizing")
        try:
            if not self._whisper:
                self._whisper = whisper.WhisperServer(model.path, cfg["language"])
            started = time.monotonic()
            text = self._whisper.transcribe(seg.audio)
            applog.info("Voice chat: recognised %d characters in %.1f s", len(text), time.monotonic() - started)
        except whisper.WhisperError as e:
            self._show("failed", error=str(e))
            return
        finally:
            if not self._active and self._whisper:   # outside a ride the model is not kept
                self._whisper.stop()
                self._whisper = None
        if not text:
            self._show("failed", error="not understood")
            return
        if test:
            self.test_result = text
            self._show("sent", text=text)
            return
        # 3. countdown: cancel with the trigger or by saying "stop"
        if not self._countdown(cfg, text):
            applog.info("Voice chat: message cancelled")
            self._show("cancelled")
            return
        # 4. send
        self._set("sending")
        ok = self.send(text)
        if ok:
            self.history = [{"time": time.strftime("%H:%M"), "text": text}] + self.history[:HISTORY - 1]
            self._show("sent")
        else:
            self._show("failed", error="sending failed")

    def _countdown(self, cfg: dict, text: str) -> bool:
        total = float(cfg["countdown"])
        spotter = mic = None
        if wake.available() and vosk_model(cfg["language"]).present:
            try:
                mic = self._open_mic(cfg)
                spotter = wake.Spotter(vosk_model(cfg["language"]).path,
                                       wake.STOP_WORDS["en" if cfg["language"] == "en" else "de"])
            except Exception as e:  # noqa: BLE001 - cancel by button still works
                applog.warning("Voice chat: spoken stop unavailable (%s)", e)
                spotter = None
        end = time.monotonic() + total
        self._set("countdown", text=text, remaining=total)
        last = 0.0
        try:
            while (left := end - time.monotonic()) > 0:
                if self._take_press() or self._stop:
                    return False
                if spotter and mic:
                    frame = mic.read()
                    if frame and spotter.feed(frame):
                        applog.info("Voice chat: stop heard")
                        return False
                else:
                    time.sleep(0.05)
                if time.monotonic() - last >= LEVEL_EVERY:
                    last = time.monotonic()
                    self.remaining = max(0.0, left)
                    self.on_change()
            return True
        finally:
            if not (self._active and cfg["wake"]) and not self._meter:
                self._close_mic()

    def _show(self, phase: str, **kw) -> None:
        """Show a result for a moment over Zwift, then back to idle (the run loop decides)."""
        if phase == "failed":
            applog.info("Voice chat: %s", kw.get("error", ""))
        self._set(phase, **kw)
        deadline = time.monotonic() + SHOWN
        while time.monotonic() < deadline and not self._stop:
            with self._lock:
                if self._pressed:   # a new sentence right away
                    return
            time.sleep(0.05)

    def _download(self, ids: list[str]) -> None:
        catalog = {m.id: m for m in (*models.WHISPER.values(), *models.VOSK.values())}
        for mid in ids:
            m = catalog.get(mid)
            if not m or m.present:
                continue
            self.download = {"id": mid, "done": 0, "total": m.size, "error": ""}
            self.on_change()
            last = [0.0]

            def progress(done: int, total: int) -> None:
                if time.monotonic() - last[0] > 0.25:
                    last[0] = time.monotonic()
                    self.download = {"id": mid, "done": done, "total": total, "error": ""}
                    self.on_change()
            try:
                models.download(m, progress, lambda: self._stop)
                applog.info("Voice chat: model %s downloaded", mid)
            except models.DownloadError as e:
                applog.warning("Voice chat: download of %s failed: %s", mid, e)
                self.download = {"id": mid, "done": 0, "total": m.size, "error": str(e)}
                self.on_change()
                return
        self.download = {}
        self.on_change()
        self._wake.set()
