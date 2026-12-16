"""Microphone input for the voice chat: 16 kHz mono 16-bit from PipeWire/PulseAudio.

`parec` records (part of the KDE runtime and of pulseaudio-utils / pipewire-pulse on the host);
the Flatpak only needs the pulseaudio socket it already has. `Segmenter` finds the spoken
sentence by level: it learns the noise floor (fan, trainer) while nobody speaks and ends the
sentence after a pause, like zMod's "a pause ends the phrase".
"""

from __future__ import annotations

import array
import json
import math
import shutil
import subprocess
from dataclasses import dataclass

RATE = 16000
FRAME_MS = 30
FRAME_BYTES = RATE * FRAME_MS // 1000 * 2   # 16-bit mono


def level_db(frame: bytes) -> float:
    """RMS level in dBFS (-90 for silence)."""
    samples = array.array("h", frame[:len(frame) // 2 * 2])
    if not samples:
        return -90.0
    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    return max(-90.0, 20 * math.log10(rms / 32768)) if rms else -90.0


def sources(run=subprocess.run) -> list[dict]:
    """Microphones as [{"name", "description"}], without monitors of outputs; [] if unknown."""
    try:
        r = run(["pactl", "-f", "json", "list", "sources"], capture_output=True, encoding="utf-8", errors="replace", timeout=5)
        items = json.loads(r.stdout) if r.returncode == 0 else []
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []
    out = []
    for s in items if isinstance(items, list) else []:
        name = str(s.get("name", ""))
        if not name or name.endswith(".monitor") or s.get("monitor_source"):
            continue
        out.append({"name": name, "description": str(s.get("description") or name)})
    return out


class Microphone:
    """Raw frames from `parec`; read() blocks for one frame and returns b"" when the stream ended."""

    def __init__(self, device: str = "", popen=subprocess.Popen) -> None:
        exe = shutil.which("parec")
        if not exe:
            raise OSError("parec not found (pulseaudio-utils)")
        cmd = [exe, "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1", f"--latency-msec={FRAME_MS}",
               "--client-name=Tretlager", "--stream-name=Voice chat"]
        if device:
            cmd.append(f"--device={device}")
        self.proc = popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)

    def read(self) -> bytes:
        out = self.proc.stdout.read(FRAME_BYTES) if self.proc.stdout else b""
        return out or b""

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.proc.stdout:
            self.proc.stdout.close()


@dataclass
class SegmenterConfig:
    above_floor_db: float = 12.0   # speech = this much louder than the noise floor
    min_speech_db: float = -45.0   # ... and at least this loud
    start_timeout: float = 5.0     # nobody spoke: give up
    end_silence: float = 0.9       # pause that ends the sentence
    max_length: float = 15.0       # hard stop
    pre_roll: float = 0.3          # keep a little audio before the first loud frame
    calibrate: float = 0.25        # first frames after the trigger: measure the room, never speech


class Segmenter:
    """Feed frames; `done` turns true at the end of the sentence. `audio` is the sentence (PCM)."""

    def __init__(self, floor_db: float = -60.0, cfg: SegmenterConfig | None = None,
                 calibrate: bool = True) -> None:
        self.cfg = cfg or SegmenterConfig()
        self._calibrating = self.cfg.calibrate if calibrate else 0.0
        self._cal: list[float] = []
        self.floor = floor_db
        self.frames: list[bytes] = []
        self.started = False
        self.done = False
        self.timed_out = False
        self._t = 0.0
        self._last_voice = 0.0

    def threshold(self) -> float:
        return max(self.floor + self.cfg.above_floor_db, self.cfg.min_speech_db)

    def feed(self, frame: bytes) -> float:
        """Returns the level of the frame (for the meter)."""
        if self.done:
            return -90.0
        dt = len(frame) / 2 / RATE
        self._t += dt
        db = level_db(frame)
        self.frames.append(frame)
        if self._t <= self._calibrating:
            # Nobody speaks in the first moment after pressing the button: that is the fan and the
            # trainer. The room sets the floor (never below what was learned before).
            self._cal.append(db)
            self.frames = self.frames[-(int(self.cfg.pre_roll / dt) + 1):]
            return db
        if self._cal:
            self.floor = max(self.floor, sorted(self._cal)[len(self._cal) // 2])
            self._cal = []
        if db >= self.threshold():
            if not self.started:
                self.started = True
                keep = int(self.cfg.pre_roll / dt) + 1
                self.frames = self.frames[-keep:]
            self._last_voice = self._t
        elif not self.started:
            self.floor = 0.95 * self.floor + 0.05 * db     # learn the room while nobody speaks
            keep = int(self.cfg.pre_roll / dt) + 1
            self.frames = self.frames[-keep:]
            if self._t >= self.cfg.start_timeout:
                self.done = self.timed_out = True
        if self.started and (self._t - self._last_voice >= self.cfg.end_silence or self._t >= self.cfg.max_length):
            self.done = True
        return db

    def finish(self) -> None:
        """End now (the trigger was pressed again)."""
        self.done = True
        if not self.started:
            self.timed_out = True

    @property
    def audio(self) -> bytes:
        return b"".join(self.frames) if self.started else b""


class FloorTracker:
    """Noise floor while the microphone runs between sentences (wake word mode)."""

    def __init__(self, floor_db: float = -60.0) -> None:
        self.floor = floor_db

    def feed(self, db: float) -> None:
        # follow quickly down, slowly up: speech must not raise the floor
        self.floor = db if db < self.floor else 0.995 * self.floor + 0.005 * db
