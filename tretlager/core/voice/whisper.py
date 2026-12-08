"""Speech to text with whisper.cpp.

`whisper-server` keeps the model in memory during the ride, so a sentence takes about a second
(model "base") instead of loading the model again every time. It listens on 127.0.0.1 only.
Nothing leaves the computer.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
import uuid
import wave
from pathlib import Path

from .audio import RATE

START_TIMEOUT = 60.0
REQUEST_TIMEOUT = 60.0

# Words Zwift riders use; whisper spells them right more often with them in the prompt.
PROMPTS = {
    "de": "Zwift, Ride On, Windschatten, Gruppe, Watopia, Hinterrad.",
    "en": "Zwift, Ride On, draft, group ride, Watopia, wheel.",
}

# whisper invents these on silence or noise (subtitle credits it learned from)
_HALLUCINATIONS = re.compile(
    r"untertitel|vielen dank f(ü|ue)rs zuschauen|thanks? for watching|subtitles by|amara\.org|copyright", re.I)
_NOISE = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|♪")


def clean(text: str) -> str:
    """Recognised text as a chat line: no [Musik]/(Lachen) markers, no subtitle credits."""
    text = _NOISE.sub(" ", text)
    text = " ".join(text.split()).strip(" -")
    if not text or _HALLUCINATIONS.search(text):
        return ""
    return text


def wav_bytes(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return buf.getvalue()


def available() -> bool:
    return shutil.which("whisper-server") is not None


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def threads() -> int:
    """Leave most cores to Zwift."""
    return max(2, min(4, (os.cpu_count() or 4) // 2))


class WhisperError(Exception):
    pass


class WhisperServer:
    def __init__(self, model: Path, language: str = "de", popen=subprocess.Popen,
                 opener=urllib.request.urlopen) -> None:
        self.model = model
        self.language = language
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self._popen = popen
        self._open = opener

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self) -> None:
        if self.running:
            return
        exe = shutil.which("whisper-server")
        if not exe:
            raise WhisperError("whisper-server not found")
        if not self.model.is_file():
            raise WhisperError(f"model missing: {self.model.name}")
        self.port = _free_port()
        self.proc = self._popen(
            [exe, "-m", str(self.model), "--host", "127.0.0.1", "--port", str(self.port),
             "-l", self.language, "-t", str(threads()), "--no-timestamps"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise WhisperError(f"whisper-server ended (exit code {self.proc.returncode})")
            try:
                with self._open(f"http://127.0.0.1:{self.port}/", timeout=2):
                    return
            except (urllib.error.URLError, OSError):
                time.sleep(0.25)
        self.stop()
        raise WhisperError("whisper-server did not start")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def transcribe(self, pcm: bytes) -> str:
        if not self.running:
            self.start()
        boundary = uuid.uuid4().hex
        fields = {"response_format": "json", "temperature": "0.0"}
        prompt = PROMPTS.get(self.language)
        if prompt:
            fields["prompt"] = prompt
        body = io.BytesIO()
        for k, v in fields.items():
            body.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        body.write(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="chat.wav"\r\n'
                   f"Content-Type: audio/wav\r\n\r\n".encode())
        body.write(wav_bytes(pcm))
        body.write(f"\r\n--{boundary}--\r\n".encode())
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/inference", data=body.getvalue(),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        try:
            with self._open(req, timeout=REQUEST_TIMEOUT) as r:
                data = json.loads(r.read())
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise WhisperError(f"recognition failed: {e}") from None
        return clean(str(data.get("text", "")))
