"""Wake word and "stop" with Vosk.

The recogniser only knows the given words plus "[unk]" (a grammar), which keeps it cheap enough
to run during the whole ride (a few percent of one core) and makes it ignore everything else.
The real sentence goes to whisper afterwards. Vosk is optional: without it the wake word and the
spoken "stop" are not offered, the shortcut, watch and Di2 buttons still work.

Talks to libvosk.so directly (ctypes, nine functions) instead of the Python package `vosk`,
which would pull in srt, requests and tqdm. The Flatpak takes the library from the vosk wheel.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import importlib.util
import json
import os
from pathlib import Path

# Words per recognition language; all of them are in the vocabulary of the small Vosk models
# (Vosk warns "missing in vocabulary" and ignores the word otherwise, checked 2026-12-08).
WAKE_WORDS = {
    "de": ("tretlager", "funkspruch", "durchsage", "computer"),
    "en": ("computer", "message", "broadcast"),
}
# No short words such as "nein"/"no": with a grammar Vosk hears them in every other sentence.
STOP_WORDS = {"de": ("stopp", "stop", "abbrechen"), "en": ("stop", "cancel")}
MIN_CONF = 0.8


def _candidates() -> list[str]:
    out = [os.environ.get("TRETLAGER_LIBVOSK", ""), "/app/lib/libvosk.so"]
    spec = importlib.util.find_spec("vosk")   # the pip package also ships the library
    if spec and spec.origin:
        out.append(str(Path(spec.origin).parent / "libvosk.so"))
    found = ctypes.util.find_library("vosk")
    if found:
        out.append(found)
    return [c for c in out if c]


_lib: ctypes.CDLL | None = None
_tried = False


def _load() -> ctypes.CDLL | None:
    global _lib, _tried
    if _tried:
        return _lib
    _tried = True
    for path in _candidates():
        try:
            lib = ctypes.CDLL(path)
        except OSError:
            continue
        lib.vosk_set_log_level.argtypes = [ctypes.c_int]
        lib.vosk_model_new.argtypes = [ctypes.c_char_p]
        lib.vosk_model_new.restype = ctypes.c_void_p
        lib.vosk_model_free.argtypes = [ctypes.c_void_p]
        lib.vosk_recognizer_new_grm.argtypes = [ctypes.c_void_p, ctypes.c_float, ctypes.c_char_p]
        lib.vosk_recognizer_new_grm.restype = ctypes.c_void_p
        lib.vosk_recognizer_accept_waveform.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        lib.vosk_recognizer_accept_waveform.restype = ctypes.c_int
        for fn in (lib.vosk_recognizer_result, lib.vosk_recognizer_partial_result):
            fn.argtypes = [ctypes.c_void_p]
            fn.restype = ctypes.c_char_p
        lib.vosk_recognizer_reset.argtypes = [ctypes.c_void_p]
        lib.vosk_recognizer_set_words.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.vosk_recognizer_free.argtypes = [ctypes.c_void_p]
        lib.vosk_set_log_level(-1)
        _lib = lib
        break
    return _lib


def available() -> bool:
    return _load() is not None


class Spotter:
    """Feed 16 kHz frames; feed() returns (word, end in seconds since the start) once one of `words`
    was heard, else None. Only final results count (Vosk ends an utterance at a short pause):
    partial results under a grammar turn far too many sounds into the word (tested 2026-12-08)."""

    def __init__(self, model_dir: Path, words: tuple[str, ...]) -> None:
        lib = _load()
        if lib is None:
            raise OSError("libvosk not found")
        self._lib = lib
        self.words = tuple(w.lower() for w in words)
        grammar = json.dumps([*self.words, "[unk]"]).encode()
        self._rec = lib.vosk_recognizer_new_grm(_model(lib, model_dir), 16000.0, grammar)
        if not self._rec:
            raise OSError("Vosk recogniser could not be created")
        lib.vosk_recognizer_set_words(self._rec, 1)   # per word: confidence and end time

    def feed(self, frame: bytes) -> tuple[str, float] | None:
        if self._lib.vosk_recognizer_accept_waveform(self._rec, frame, len(frame)) <= 0:
            return None
        return pick(json.loads(self._lib.vosk_recognizer_result(self._rec) or b"{}"), self.words)

    def reset(self) -> None:
        self._lib.vosk_recognizer_reset(self._rec)

    def __del__(self) -> None:
        rec, self._rec = getattr(self, "_rec", None), None
        if rec:
            self._lib.vosk_recognizer_free(rec)


def pick(result: dict, words: tuple[str, ...], min_conf: float = MIN_CONF) -> tuple[str, float] | None:
    """First of `words` in a final Vosk result with enough confidence."""
    for w in result.get("result") or []:
        if w.get("word") in words and float(w.get("conf", 0)) >= min_conf:
            return w["word"], float(w.get("end", 0))
    return None


_models: dict[Path, int] = {}


def _model(lib: ctypes.CDLL, path: Path) -> int:
    """Loading takes a second; keep the model for the whole session."""
    if path not in _models:
        m = lib.vosk_model_new(str(path).encode())
        if not m:
            raise OSError(f"Vosk model could not be loaded: {path.name}")
        _models[path] = m
    return _models[path]
