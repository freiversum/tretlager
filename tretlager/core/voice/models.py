"""Speech models for the voice chat: downloaded once on request, checked against fixed checksums,
then used without network. Stored in ~/.local/share/tretlager/models (in the Flatpak: the app's
data directory)."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import paths

MODELS = paths.DATA / "models"
CHUNK = 1 << 20


@dataclass(frozen=True)
class Model:
    id: str
    kind: str          # "whisper" (one .bin file) or "vosk" (zip with one folder)
    url: str
    sha256: str
    size: int          # bytes of the download
    folder: str = ""   # vosk: top folder in the zip

    @property
    def path(self) -> Path:
        return MODELS / (self.folder if self.kind == "vosk" else Path(self.url).name)

    @property
    def present(self) -> bool:
        return self.path.is_dir() if self.kind == "vosk" else self.path.is_file()


_HF = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
_VOSK = "https://alphacephei.com/vosk/models/"

# Multilingual whisper models (German and English with the same file). Checksums 2026-12-08.
WHISPER = {
    "base": Model("base", "whisper", _HF + "ggml-base.bin",
                  "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe", 147_951_465),
    "small": Model("small", "whisper", _HF + "ggml-small.bin",
                   "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b", 487_601_967),
}
# Wake word and "stop": small Vosk models per language.
VOSK = {
    "de": Model("vosk-de", "vosk", _VOSK + "vosk-model-small-de-0.15.zip",
                "b7e53c90b1f0a38456f4cd62b366ecd58803cd97cd42b06438e2c131713d5e43", 46_499_967,
                "vosk-model-small-de-0.15"),
    "en": Model("vosk-en", "vosk", _VOSK + "vosk-model-small-en-us-0.15.zip",
                "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498", 41_205_931,
                "vosk-model-small-en-us-0.15"),
}


class DownloadError(Exception):
    pass


def download(model: Model, progress: Callable[[int, int], None] = lambda done, total: None,
             cancelled: Callable[[], bool] = lambda: False, opener=urllib.request.urlopen) -> Path:
    """Fetch, verify and install `model`; returns its path. Nothing is kept on a checksum error."""
    if model.present:
        return model.path
    MODELS.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    done = 0
    with tempfile.NamedTemporaryFile(dir=MODELS, prefix=".part-", delete=False) as tmp:
        part = Path(tmp.name)
        try:
            with opener(model.url, timeout=60) as r:
                while chunk := r.read(CHUNK):
                    if cancelled():
                        raise DownloadError("cancelled")
                    tmp.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    progress(done, model.size)
        except DownloadError:
            part.unlink(missing_ok=True)
            raise
        except OSError as e:
            part.unlink(missing_ok=True)
            raise DownloadError(str(e)) from None
    if h.hexdigest() != model.sha256:
        part.unlink(missing_ok=True)
        raise DownloadError("checksum differs")
    try:
        if model.kind == "vosk":
            with tempfile.TemporaryDirectory(dir=MODELS, prefix=".unpack-") as tmpdir:
                with zipfile.ZipFile(part) as z:
                    for name in z.namelist():   # only the expected folder, no paths outside
                        if not name.startswith(model.folder + "/") or ".." in Path(name).parts:
                            raise DownloadError(f"unexpected entry {name}")
                    z.extractall(tmpdir)
                shutil.move(str(Path(tmpdir) / model.folder), model.path)
        else:
            part.replace(model.path)
    finally:
        part.unlink(missing_ok=True)
    return model.path


def remove(model: Model) -> None:
    if model.kind == "vosk":
        shutil.rmtree(model.path, ignore_errors=True)
    else:
        model.path.unlink(missing_ok=True)
