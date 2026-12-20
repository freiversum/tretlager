"""Look at a Zwift Click (or Play, Ride) over Bluetooth and write down what it says.

A measuring tool for the test builds of Zwift's own shifting, not part of the normal program:
whether and how the bridge could read the buttons of a Click itself, without the Companion app.
It looks for devices with Zwift's manufacturer data (0x094A), connects to the one you pick, lists its
services, subscribes to everything that notifies, greets it with the plain "RideOn" of the protocol
and then logs every message for a while, so you can press the buttons and hold them down.

    flatpak run --command=python3 de.linuxundich.Tretlager -m tretlager.bridge.clickprobe

Close Tretlager first (it uses the same adapter) and keep the Click away from the phone: switch the
Companion app off or Bluetooth off on the phone, a Click talks to one device at a time. The tool
sends only "RideOn" (the open greeting) and never pairs, writes settings or changes the firmware.
Only the last two bytes of the address are shown; the result goes to the screen and to
click-probe.txt in Tretlager's state folder.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time

from bleak import BleakClient, BleakScanner

ZWIFT_MANUFACTURER = 0x094A
SYNC_RX_SUFFIX = "-19ca-4651-86e5-fa29dcdd09d1"
HELLO = b"RideOn"


def masked(address: str) -> str:
    return re.sub(r"^(?:[0-9A-Fa-f]{2}[:-]){4}", "xx:xx:xx:xx:", address)


class Notes:
    def __init__(self, path) -> None:
        self.t0 = time.monotonic()
        self.file = None
        try:
            self.file = open(path, "w", encoding="utf-8")
        except OSError:
            pass

    def __call__(self, text: str = "") -> None:
        line = f"{time.monotonic() - self.t0:7.2f}  {text}" if text else ""
        print(line, flush=True)
        if self.file:
            self.file.write(line + "\n")
            self.file.flush()


async def find(seconds: float, notes: Notes):
    notes(f"looking for Zwift devices for {seconds:.0f} s (press a button on the Click to wake it) ...")
    seen = await BleakScanner.discover(timeout=seconds, return_adv=True)
    found = []
    for dev, adv in seen.values():
        mfg = adv.manufacturer_data.get(ZWIFT_MANUFACTURER)
        name = adv.local_name or dev.name or ""
        if mfg is None and "zwift" not in name.lower() and "click" not in name.lower():
            continue
        found.append((dev, adv))
        notes(f"[{len(found)}] {name or '(no name)'}  {masked(dev.address)}  rssi {adv.rssi}  "
              f"manufacturer 094a: {mfg.hex(' ') if mfg is not None else '-'}  "
              f"services: {', '.join(adv.service_uuids) or '-'}")
    return found


async def probe(dev, seconds: float, notes: Notes) -> None:
    def on_data(char):
        def handler(_, data: bytearray) -> None:
            notes(f"notify {char.uuid}  {bytes(data).hex(' ')}")
        return handler

    notes(f"connecting to {masked(dev.address)} ...")
    async with BleakClient(dev, timeout=20) as client:
        notes("connected. Services:")
        hello = []
        for service in client.services:
            notes(f"  service {service.uuid}")
            for char in service.characteristics:
                notes(f"    {char.uuid}  {','.join(char.properties)}")
                if char.uuid.lower().endswith(SYNC_RX_SUFFIX) and ("write" in char.properties
                                                                   or "write-without-response" in char.properties):
                    hello.append(char)
                if "read" in char.properties:
                    try:
                        notes(f"      value {bytes(await client.read_gatt_char(char)).hex(' ')}")
                    except Exception as e:  # unreadable characteristics are normal
                        notes(f"      read failed: {e}")
        for service in client.services:
            for char in service.characteristics:
                for prop in ("notify", "indicate"):
                    if prop in char.properties:
                        try:
                            await client.start_notify(char, on_data(char))
                            notes(f"subscribed {char.uuid} ({prop})")
                        except Exception as e:
                            notes(f"subscribe {char.uuid} failed: {e}")
                        break
        for char in hello:
            try:
                await client.write_gatt_char(char, HELLO, response="write" in char.properties)
                notes(f"wrote RideOn to {char.uuid}")
            except Exception as e:
                notes(f"RideOn to {char.uuid} failed: {e}")
        notes(f"now listening for {seconds:.0f} s: press every button, one after the other, also hold them down")
        await asyncio.sleep(seconds)
        notes("done")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scan", type=float, default=15, help="seconds to look for devices (15)")
    ap.add_argument("--listen", type=float, default=60, help="seconds to listen (60)")
    ap.add_argument("--pick", type=int, help="number of the device (default: ask, or the only one)")
    args = ap.parse_args(argv)

    from ..core import paths
    out = paths.STATE / "click-probe.txt"
    notes = Notes(out)

    async def run() -> int:
        found = await find(args.scan, notes)
        if not found:
            notes("no Zwift device found. Wake the Click with a button, keep it close, close the Companion app.")
            return 1
        pick = args.pick
        if pick is None:
            pick = 1 if len(found) == 1 else int(input("which device? number: "))
        await probe(found[pick - 1][0], args.listen, notes)
        notes(f"saved to {out}")
        return 0

    try:
        return asyncio.run(run())
    except Exception as e:
        notes(f"stopped: {type(e).__name__}: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
