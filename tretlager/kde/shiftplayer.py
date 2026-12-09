"""Plays the shift sounds (core/shiftsound.py) on the active audio output."""
from __future__ import annotations

from PySide6.QtCore import QObject, QUrl

from ..core import applog, shiftsound

try:
    from PySide6.QtMultimedia import QMediaDevices, QSoundEffect
except ImportError:  # PySide6 without Qt Multimedia
    QMediaDevices = QSoundEffect = None


class ShiftPlayer(QObject):
    """One preloaded effect per sound; follows the default output (headphones plugged in etc.)."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._effects: dict = {}
        self._devices = None

    @staticmethod
    def available() -> bool:
        return QSoundEffect is not None and all(shiftsound.path(c).exists() for c in shiftsound.CLIPS)

    def _load(self) -> None:
        if self._effects or not self.available():
            return
        self._devices = QMediaDevices(self)
        self._devices.audioOutputsChanged.connect(self._follow_output)
        for clip in shiftsound.CLIPS:
            effect = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(str(shiftsound.path(clip))))
            self._effects[clip] = effect
        self._follow_output()

    def _follow_output(self) -> None:
        device = QMediaDevices.defaultAudioOutput()
        for effect in self._effects.values():
            effect.setAudioDevice(device)

    def preload(self) -> None:
        """Load the sounds ahead of the first shift, so it is not delayed."""
        self._load()

    def play(self, clip: str, volume: int | None = None) -> None:
        self._load()
        effect = self._effects.get(clip)
        if effect is None:
            return
        if volume is None:
            volume = shiftsound.settings()["volume"]
        if QMediaDevices.defaultAudioOutput() != effect.audioDevice():
            self._follow_output()
        for other in self._effects.values():  # a new shift cuts the previous sound short
            if other is not effect and other.isPlaying():
                other.stop()
        effect.setVolume(volume / 100)
        effect.play()
        applog.debug("shift sound %s", clip)
