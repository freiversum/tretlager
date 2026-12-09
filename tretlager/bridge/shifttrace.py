"""Timing of virtual shifting: where the time between a button press and the felt resistance goes.

Each press starts a trace; the times are milliseconds since the D-Fly report arrived:

    press      the shifter's report reached the bridge
    sent       the bridge started writing the new grade to the trainer
    ack        the trainer answered on its control point
    sample     what the trainer reports afterwards (power, cadence, speed), for WINDOW seconds

Written to shift-trace.log next to bridge.log, one line per event, so that a test ride can be
read without the rest of the bridge log. Cheap enough to stay on.
"""

from __future__ import annotations

import logging
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

WINDOW = 6.0          # s of trainer samples after the last press
MAX_BYTES = 512 * 1024

log = logging.getLogger(__name__)


class ShiftTrace:
    def __init__(self, path: Path | None = None, clock=time.monotonic) -> None:
        self.clock = clock
        self.t0: float | None = None      # time of the press the trace belongs to
        self.until = 0.0
        self.number = 0
        self._out = logging.getLogger("tretlager.shifttrace")
        self._out.propagate = False
        if path is not None and not self._out.handlers:
            try:
                handler = RotatingFileHandler(path, encoding="utf-8", backupCount=1, maxBytes=MAX_BYTES,
                                              delay=True)
                handler.setFormatter(logging.Formatter("%(asctime)s.%(msecs)03d %(message)s", "%H:%M:%S"))
                self._out.addHandler(handler)
                self._out.setLevel(logging.INFO)
            except OSError as e:
                log.warning("shift trace not written: %s", e)

    @property
    def active(self) -> bool:
        return self.t0 is not None and self.clock() < self.until

    def _ms(self) -> int:
        return round((self.clock() - self.t0) * 1000)

    def press(self, channel: int, kind: str) -> None:
        now = self.clock()
        self.number += 1
        self.t0 = now
        self.until = now + WINDOW
        self._out.info("#%d +0 ms press channel %d %s", self.number, channel, kind)

    def event(self, text: str) -> None:
        """A step of the current press (shift, sent, ack); ignored outside a trace."""
        if self.t0 is not None and self.clock() < self.until:
            self._out.info("#%d +%d ms %s", self.number, self._ms(), text)

    def sample(self, values: dict) -> None:
        if not self.active:
            return
        parts = [f"{k} {values[k]:g}" for k in ("power", "cadence", "speed_kmh") if k in values]
        if parts:
            self._out.info("#%d +%d ms trainer %s", self.number, self._ms(), ", ".join(parts))
