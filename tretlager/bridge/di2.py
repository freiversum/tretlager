"""Shimano Di2 buttons over D-Fly channels (wireless Di2 rear derailleur, e.g. RD-R8150).

The derailleur offers the D-Fly state without pairing. The buttons must be assigned to D-Fly
channels in Shimano's E-TUBE app. UUIDs and report format as in BikeControl
(OpenBikeControl/bikecontrol, tag 5.0, lib/bluetooth/devices/shimano/shimano_di2.dart):

    service 000018ef-5348-494d-414e-4f5f424c4500 ("SHIMANO_BLE" in the base)
    characteristic 00002ac2-…: indications, also readable
    report: byte 0 counter (a new link starts at 0x20), then one byte per channel (Ch1-Ch4)
    channel byte, high nibble: 0xF_ not pressed, 0x1_ short press, 0x2_ long press,
    0x4_ quick follow-up press (counts as a short press), anything else released
"""

from __future__ import annotations

SERVICE = "000018ef-5348-494d-414e-4f5f424c4500"
CONFIG_SERVICE = "000018ff-5348-494d-414e-4f5f424c4500"  # E-TUBE settings, needs pairing; unused
DFLY_CHANNELS = "00002ac2-5348-494d-414e-4f5f424c4500"

FIRST_REPORT = 0x20
UNPRESSED = 0xF0

RELEASED, SHORT, LONG, KEEP = "released", "short", "long", "keep"


class DflyDecoder:
    """Turns D-Fly reports into presses: feed() returns [(channel 1-based, "short" | "long"), …]."""

    def __init__(self) -> None:
        self.last: dict[int, tuple[int, str]] = {}  # channel index -> (value, state)
        self.initialized = False

    def reset(self) -> None:
        """New link: the next report starts from scratch."""
        self.last.clear()
        self.initialized = False

    def feed(self, report: bytes) -> list[tuple[int, str]]:
        if len(report) < 2:
            return []
        channels = report[1:]
        if not self.initialized:
            self.initialized = True
            first_of_link = report[0] == FIRST_REPORT
            # A link's first report already carries a press; a later first report only says
            # where the channels stand.
            start = [UNPRESSED] * len(channels) if first_of_link else list(channels)
            self.last = {i: (v, RELEASED) for i, v in enumerate(start)}
            if not first_of_link:
                return []
        presses = []
        for i, value in enumerate(channels):
            old_value, old_state = self.last.get(i, (UNPRESSED, RELEASED))
            if value == old_value:
                continue
            if value >> 4 == UNPRESSED >> 4:
                state = RELEASED
            elif value & 0x10:
                # After a long press the derailleur reports short presses until release.
                if old_state in (LONG, KEEP):
                    state = KEEP
                else:
                    state = SHORT
                    presses.append((i + 1, SHORT))
            elif value & 0x20:
                state = LONG
                presses.append((i + 1, LONG))
            elif value & 0x40:
                state = SHORT
                presses.append((i + 1, SHORT))
            else:
                state = RELEASED
            self.last[i] = (value, state)
        return presses
