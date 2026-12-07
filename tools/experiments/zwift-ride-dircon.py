"""Experiment: does Zwift (under Wine) pair a "Zwift Ride" controller offered over DIRCON?

Serves Zwift's controller service over Wahoo Direct Connect, announced with avahi-publish, logs
everything Zwift does, answers the unencrypted Ride handshake ("RideOn") and, once Zwift listens,
sends a shift-up press every 6 s. Standard library only; DIRCON code from tretlager/wristpilot.

    python3 tools/experiments/zwift-ride-dircon.py [--fc82] [port]

Result (2026-12-07, Zwift under Wine): Zwift never connected, see docs/zwift-native-shifting.md.
"""

import asyncio
import logging
import subprocess
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "tretlager" / "wristpilot"))
import dircon  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("ride")

FC82 = "--fc82" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
PORT = int(args[0]) if args else 36890

OLD_SERVICE = "00000001-19ca-4651-86e5-fa29dcdd09d1"
SERVICE = dircon.full_uuid("fc82") if FC82 else OLD_SERVICE
MEASURE = "00000002-19ca-4651-86e5-fa29dcdd09d1"   # notify: key pad status
CONTROL = "00000003-19ca-4651-86e5-fa29dcdd09d1"   # write: commands from Zwift
RESPONSE = "00000004-19ca-4651-86e5-fa29dcdd09d1"  # indicate/read: answers
MAC = "C4:2B:7A:11:3E:58"
NAME = "Zwift SF2"

SHIFT_UP_R = 0x2000
SHIFT_DN_L = 0x400
ALL_UP = 0xFFFFFFFF
# Answer to the info request "00 08 00", as captured from a real Ride (Makinolo, 2024).
INFO = bytes.fromhex("3c 08 00 12 2d 0a 2b 12 04 00 00 00 01 1a 09 5a 77 69 66 74 20 53 46 32 32 0f 30 38 2d 46 39 36 43 36 32 46 33 33 41 41 43 3a 03 42 2e 30 48 01 50 08")


def varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def keypad(pressed: int) -> bytes:
    """Message 0x23 RideKeyPadStatus: bitmap (pressed = bit cleared) and four analog values 0."""
    analog = b"".join(b"\x0a\x04\x08" + bytes([i]) + b"\x10\x00" for i in range(4))
    return b"\x23\x08" + varint(ALL_UP & ~pressed) + b"\x12" + varint(len(analog)) + analog


class Backend:
    def __init__(self):
        self.server = None
        self.resp = b""

    def services(self):
        return [dircon.Service(SERVICE, [
            dircon.Characteristic(MEASURE, dircon.PROP_NOTIFY),
            dircon.Characteristic(CONTROL, dircon.PROP_WRITE),
            dircon.Characteristic(RESPONSE, dircon.PROP_INDICATE | dircon.PROP_READ),
        ])]

    async def read(self, char_uuid):
        log.info("Zwift reads %s -> %s", char_uuid[:8], self.resp.hex(" "))
        return self.resp

    async def write(self, char_uuid, data):
        log.info("Zwift writes %s: %s (%r)", char_uuid[:8], data.hex(" "), data)
        if char_uuid != CONTROL:
            return None
        if data.startswith(b"RideOn"):
            answer = b"RideOn"
        elif data[:3] == b"\x00\x08\x00":
            answer = INFO
        else:
            return None
        self.resp = answer
        asyncio.get_running_loop().call_later(0.02, self.server.notify, RESPONSE, answer)
        return None

    async def set_notify(self, char_uuid, enabled):
        log.info("Zwift %s %s", "listens to" if enabled else "stops", char_uuid[:8])


async def main():
    backend = Backend()
    server = dircon.Server(backend, port=PORT)
    backend.server = server
    await server.start()
    txt = [f"ble-service-uuids={SERVICE.upper()}", f"mac-address={MAC}",
           f"serial-number={MAC.replace(':', '')}"]
    pub = subprocess.Popen(["avahi-publish", "-s", NAME, "_wahoo-fitness-tnp._tcp", str(PORT), *txt])
    log.info("offering %s with service %s on port %d", NAME, SERVICE, PORT)
    n = 0
    try:
        while True:
            await asyncio.sleep(0.5)
            n += 1
            if MEASURE not in server.subscribed():
                continue
            if n % 12 == 0:
                log.info("press shift up")
                server.notify(MEASURE, keypad(SHIFT_UP_R))
                await asyncio.sleep(0.15)
                server.notify(MEASURE, keypad(0))
            elif n % 2 == 0:
                server.notify(MEASURE, b"\x15")  # idle, as the Ride sends periodically
    finally:
        pub.terminate()
        await server.stop()


asyncio.run(main())
