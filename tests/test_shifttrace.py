"""Shift trace: milliseconds from the press to the trainer's answer and the following samples."""

import logging

from tretlager.bridge.shifttrace import WINDOW, ShiftTrace


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_trace_lines(tmp_path):
    clock = Clock()
    path = tmp_path / "shift-trace.log"
    logger = logging.getLogger("tretlager.shifttrace")
    for h in list(logger.handlers):
        logger.removeHandler(h)
    trace = ShiftTrace(path, clock=clock)
    trace.sample({"power": 200})            # no press yet: nothing
    trace.event("sent grade 1.00 %")        # likewise
    trace.press(2, "short")
    clock.now += 0.004
    trace.event("sent grade 1.50 %")
    clock.now += 0.041
    trace.event("trainer ack")
    clock.now += 0.25
    trace.sample({"power": 210, "cadence": 90.5, "speed_kmh": 31.2, "heart_rate": 120})
    clock.now += WINDOW
    trace.sample({"power": 250})            # window over
    for h in logger.handlers:
        h.flush()
    lines = [line.split(" ", 1)[1] for line in path.read_text().splitlines()]
    assert lines == [
        "#1 +0 ms press channel 2 short",
        "#1 +4 ms sent grade 1.50 %",
        "#1 +45 ms trainer ack",
        "#1 +295 ms trainer power 210, cadence 90.5, speed_kmh 31.2",
    ]
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()
