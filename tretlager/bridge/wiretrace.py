"""What Zwift says to the bridge over DIRCON, in one small file (zwift-service.log).

For a test build of Zwift's own shifting (docs/zwift-native-shifting.md): every request that
changes something or asks something is written down with the time, the characteristic and the
bytes, and for Zwift's own trainer service the decoded protobuf fields as well. That shows what
Zwift asks of a "Zwift Ready" trainer beyond what the bridge answers today (information requests,
fields it does not know, other characteristics). Notifications from the bridge to Zwift are not
logged here, except the handshake. No Bluetooth address, no names: only UUIDs and bytes.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

NAME = "tretlager.wire"
MAX_BYTES = 768 * 1024

log = logging.getLogger(NAME)
log.propagate = False
log.setLevel(logging.INFO)


def setup(path: Path) -> None:
    """Write to path (once; later calls do nothing). Without it, everything is dropped."""
    if log.handlers:
        return
    try:
        handler = RotatingFileHandler(path, encoding="utf-8", backupCount=1, maxBytes=MAX_BYTES, delay=True)
    except OSError as e:
        logging.getLogger(__name__).warning("zwift service log not written: %s", e)
        return
    handler.setFormatter(logging.Formatter("%(asctime)s.%(msecs)03d %(message)s", "%H:%M:%S"))
    log.addHandler(handler)


def short(uuid: str) -> str:
    """Readable name of a UUID: 2ad9 for Bluetooth's standard ones, zwift-3 for Zwift's own."""
    uuid = uuid.lower()
    if uuid.endswith("-0000-1000-8000-00805f9b34fb") and uuid.startswith("0000"):
        return uuid[4:8]
    if uuid.endswith("-19ca-4651-86e5-fa29dcdd09d1"):
        return "zwift-" + str(int(uuid[:8], 16))
    return uuid
