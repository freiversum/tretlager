"""Bridge service: manage devices and make them controllable over D-Bus (session bus).

Interface de.linuxundich.Tretlager.Bridge at /de/linuxundich/Tretlager/Bridge.
State goes out as a JSON string; this keeps the interface lean and the user interface
(GLib/Gio) needs no D-Bus types of its own.
"""

# No `from __future__ import annotations`: dbus-fast reads the signatures ("s", "u", …) from
# the annotations.
import asyncio
import json
import logging
import signal
import struct
import time

from bleak import BleakScanner
from bleak.exc import BleakDBusError, BleakError
from dbus_fast import DBusError, NameFlag, RequestNameReply
from dbus_fast.aio import MessageBus
from dbus_fast.service import ServiceInterface, method, signal as dbus_signal

from .. import BRIDGE_BUS_NAME, BRIDGE_OBJECT_PATH, __version__
from . import adapters, gatt, wiretrace, zwiftsvc
from .config import BridgeConfig
from . import device
from .device import BridgedDevice, ShiftHooks, connect_lock, describe_error
from .mdns import Announcer
from .shifting import BOOST_TIME, Shifter, ShiftingConfig
from .shifttrace import ShiftTrace
from ..core import paths

log = logging.getLogger(__name__)

TICK = 1.0  # seconds between live updates
# How much longer than asked a scan may take before it counts as hanging. BlueZ can leave
# StartDiscovery unanswered, and bleak has no timeout of its own (issue #1).
SCAN_MARGIN = 15.0


class _Hooks(ShiftHooks):
    """Connects the devices to virtual shifting."""

    def __init__(self, bridge: "Bridge") -> None:
        self.bridge = bridge

    def rewrite(self, dev: BridgedDevice, char_uuid: str, data: bytes) -> bytes:
        if char_uuid != gatt.FTMS_CONTROL_POINT or dev.cfg.role != "trainer":
            return data
        shifter = self.bridge.shifter
        before = (shifter.erg, shifter.sim is None)
        out = shifter.rewrite(data)
        if out is not data:
            shifter.sent_at = time.monotonic()
            self.bridge.trace.event(f"Zwift grade {shifter.sim[1]:g} %, sent {shifter.sent_grade:.2f} %"
                                    if shifter.sim and shifter.sent_grade is not None else "Zwift write rewritten")
        if (shifter.erg, shifter.sim is None) != before:
            self.bridge.gear_changed()
        return out

    def speed(self, dev: BridgedDevice, kmh: float) -> None:
        if dev.cfg.role != "trainer":
            return
        self.bridge.shifter.speed_kmh = kmh
        if self.bridge.shifter.needs_resend(time.monotonic()):
            self.bridge.send_grade()

    def trainer_data(self, dev: BridgedDevice, values: dict) -> None:
        if dev.cfg.role == "trainer":
            self.bridge.trace.sample(values)

    def zwift_service(self, dev: BridgedDevice) -> bool:
        return self.bridge.shifter.cfg.native

    def zwift_write(self, dev: BridgedDevice, data: bytes) -> None:
        if dev.cfg.role == "trainer":
            self.bridge.zwift_write(data)

    def presses(self, dev: BridgedDevice, presses: list) -> None:
        for channel, kind in presses:
            log.info("shifter: channel %d %s press", channel, kind)
            self.bridge.trace.press(channel, kind)
            if self.bridge.shifter.command(channel) == "dictate":
                self.bridge.ButtonPressed("dictate")   # voice chat in the interface, also without shifting
                continue
            delta = self.bridge.shifter.action(channel, kind == "long")
            if delta and self.bridge.shifter.cfg.enabled:
                self.bridge.shift(delta)


class Bridge(ServiceInterface):
    def __init__(self) -> None:
        super().__init__(BRIDGE_BUS_NAME)
        self.config = BridgeConfig.load()
        self.announcer = Announcer()
        self.devices: dict[str, BridgedDevice] = {}
        self.scanning = False
        self.last_scan: dict = {}  # result of StartScan, part of the status
        self._scan_task: asyncio.Task | None = None
        self._dirty = True
        self.stop_event = asyncio.Event()
        self.adapters: dict[str, str] = {}  # hciN -> address according to BlueZ
        self.hci = ""  # resolved adapter, empty = default
        self.adapter_missing = False
        self._adapter_check = 0
        self.others: list[dict] = []  # other devices connected through the adapter (headphones)
        self.shifter = Shifter(ShiftingConfig.from_dict(self.config.shifting))
        self.hooks = _Hooks(self)
        self.trace = ShiftTrace(paths.STATE / "shift-trace.log")
        wiretrace.setup(paths.STATE / "zwift-service.log")
        self._send_wanted = asyncio.Event()
        self._sender: asyncio.Task | None = None
        self._background: set[asyncio.Task] = set()  # fire-and-forget tasks, kept until they finish

    async def resolve_adapter(self) -> bool:
        """Resolve the selected adapter; True if the adapter in use has changed."""
        self.adapters = await adapters.bluez_adapters()
        hci, missing = adapters.resolve(self.config.adapter, self.adapters)
        changed = hci != self.hci
        newly_missing = missing and not self.adapter_missing
        self.hci, self.adapter_missing = hci, missing
        if newly_missing:
            log.warning("adapter %s missing, using default adapter", self.config.adapter)
        if changed:
            log.info("adapter: %s", hci or "default")
        return changed

    async def restart_devices(self) -> None:
        for address in list(self.devices):
            await self._stop(address)
        self.start_devices()
        self._mark_dirty()

    # --- Lifecycle ---

    def start_devices(self) -> None:
        # Trainer first: connections are made one after another, and a sleeping strap should not
        # hold up the trainer.
        for cfg in sorted(self.config.devices, key=lambda c: c.role != "trainer"):
            if cfg.enabled:
                self._start(cfg.address)

    def _start(self, address: str) -> None:
        cfg = self.config.find(address)
        if cfg and address not in self.devices:
            dev = BridgedDevice(cfg, self.announcer, self._mark_dirty, local_only=self.config.local_only,
                                adapter=self.hci, bridged=lambda: [c.address for c in self.config.devices],
                                hooks=self.hooks)
            self.devices[address] = dev
            dev.start()

    async def _stop(self, address: str) -> None:
        dev = self.devices.pop(address, None)
        if dev:
            await dev.stop()

    async def shutdown(self) -> None:
        if self._scan_task:
            self._scan_task.cancel()
        for address in list(self.devices):
            await self._stop(address)
        await self.announcer.close()

    async def tick(self) -> None:
        while True:
            await asyncio.sleep(TICK)
            # If an adapter is selected, check every ten seconds whether it is still present and
            # powered (USB dongle unplugged or switched off), or has come back.
            self._adapter_check += 1
            # Not while the bridge switches the adapter off and on itself (stuck controller).
            if self.config.adapter and self._adapter_check % 10 == 0 and not device.resetting:
                if await self.resolve_adapter():
                    await self.restart_devices()
            if self._adapter_check % 5 == 0 and not device.resetting:
                others = await device.other_devices(self.hci, [c.address for c in self.config.devices])
                if others != self.others:
                    if others:
                        log.info("also connected through the adapter: %s", ", ".join(o["address"] for o in others))
                    self.others = others
                    self._mark_dirty()
            live = any(d.state == "connected" for d in self.devices.values())
            if self._dirty or live:
                self._dirty = False
                self.Changed(self._status_json())

    def _mark_dirty(self) -> None:
        self._dirty = True

    # --- Virtual shifting ---

    def shift(self, delta: int) -> None:
        if self.shifter.shift(delta):
            log.info("gear %d of %d", self.shifter.gear, self.shifter.gears)
            self.trace.event(f"gear {self.shifter.gear}" + ("" if self.shifter.active else " (not sent: shifting idle or ERG)"))
            if self.shifter.active:
                self.send_grade()
                if self.shifter.boosting:  # back to the right grade once the impulse is over
                    asyncio.get_running_loop().call_later(BOOST_TIME + 0.02, self.send_grade)
        self.gear_changed()

    def _spawn(self, coro, name: str) -> None:
        task = asyncio.get_running_loop().create_task(coro, name=name)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    def _trainer(self) -> BridgedDevice | None:
        return next((d for d in self.devices.values()
                     if d.cfg.role == "trainer" and d.has_char(gatt.FTMS_CONTROL_POINT)), None)

    def zwift_write(self, data: bytes) -> None:
        """Native shifting: Zwift wrote a command to its own trainer service (gear ratio, the
        road, weights or ERG power). The trainer itself only ever hears FTMS."""
        cmd = zwiftsvc.parse_command(data)
        if cmd is None:
            if data[:1] not in (b"\x00", b"\x41"):  # information requests: nothing to do
                log.info("Zwift service: message not understood: %s", data.hex(" "))
            return
        shifter = self.shifter
        if cmd.weight:
            shifter.native_mass = cmd.weight
        changed = cmd.ratio is not None and shifter.set_native_ratio(cmd.ratio)
        if cmd.erg_watts is not None:
            shifter.erg = True
            self.trace.event(f"Zwift service: ERG {cmd.erg_watts} W")
            self._spawn(self._send_erg(cmd.erg_watts), "erg")
        elif cmd.simulation:
            shifter.set_simulation(cmd.wind, cmd.grade, cmd.crr, cmd.cw)
        if cmd.simulation or changed:
            if changed:
                log.info("Zwift service: gear %d of %d (ratio %.2f)", shifter.gear, shifter.gears,
                         shifter.native_ratio or 0)
            self.trace.event(f"Zwift service: grade {cmd.grade if cmd.grade is not None else '-'} %, "
                             f"ratio {shifter.native_ratio or '-'} -> gear {shifter.gear}")
            if shifter.active:
                self.send_grade()
                if shifter.boosting:  # back to the right grade once the impulse is over
                    asyncio.get_running_loop().call_later(BOOST_TIME + 0.02, self.send_grade)
            self.gear_changed()
        log.debug("Zwift service: %s", cmd)

    async def _send_erg(self, watts: int) -> None:
        trainer = self._trainer()
        if trainer is None:
            return
        await trainer.take_control()
        await trainer.write_own(gatt.FTMS_CONTROL_POINT, struct.pack("<Bh", 0x05, watts))

    def gear_changed(self) -> None:
        """Tell the interface right away (gear display over Zwift), not only on the next tick."""
        self._mark_dirty()
        self.GearChanged(json.dumps(self.shifter.status()))

    def send_grade(self) -> None:
        """Send the grade for the current gear to the trainer (coalesced: the latest gear wins)."""
        self._send_wanted.set()
        if self._sender is None or self._sender.done():
            self._sender = asyncio.create_task(self._send_loop(), name="shifting")

    async def _send_loop(self) -> None:
        while self._send_wanted.is_set():
            self._send_wanted.clear()
            if self.shifter.sim is None or self.shifter.erg:
                return
            trainer = self._trainer()
            if trainer is None:
                return
            if self.shifter.cfg.native:
                await trainer.take_control()  # Zwift does not do it over the control point
            data = self.shifter.encode()
            self.shifter.sent_at = time.monotonic()
            self.trace.event(f"sent grade {self.shifter.sent_grade:.2f} %"
                             + (" (impulse)" if self.shifter.boosting else ""))
            answer = await trainer.write_own(gatt.FTMS_CONTROL_POINT, data)
            self.trace.event("trainer ack" if answer else "no ack from trainer")
            if answer:
                log.debug("grade %.2f %% for gear %d sent", self.shifter.sent_grade, self.shifter.gear)

    def _status_json(self) -> str:
        devices = []
        for cfg in self.config.devices:
            dev = self.devices.get(cfg.address)
            if dev:
                devices.append(dev.status())
            else:
                devices.append({"address": cfg.address, "name": cfg.name, "role": cfg.role,
                                "enabled": cfg.enabled, "port": cfg.port, "state": "paused",
                                "error": "", "services": [], "zwift_clients": 0, "values": {}})
        return json.dumps({"running": True, "version": __version__, "scanning": self.scanning, "scan": self.last_scan,
                           "local_only": self.config.local_only,
                           "adapter": self.config.adapter, "adapter_hci": self.hci or next(iter(self.adapters), ""),
                           "adapter_missing": self.adapter_missing, "other_devices": self.others,
                           "shifting": self.shifter.status(), "devices": devices})

    # --- D-Bus ---

    @method()
    def GetStatus(self) -> "s":
        return self._status_json()

    @method()
    def StartScan(self, seconds: "u") -> "s":
        """Start a search and return its number at once; the result appears under "scan" in the
        status. The interface must not wait for a late D-Bus reply: on one system the reply of a
        finished search never arrived (issue #1)."""
        if self._scan_task is None or self._scan_task.done():
            self.last_scan = {"id": self.last_scan.get("id", 0) + 1, "done": False}
            self._scan_task = asyncio.get_running_loop().create_task(self._background_scan(seconds))
        return str(self.last_scan["id"])

    async def _background_scan(self, seconds: int) -> None:
        result = {"found": [], "error": ""}
        try:
            result["found"] = await self._scan(seconds)
        except DBusError as e:
            result["error"] = f"{e.type}: {e.text}"
        except Exception as e:  # the interface waits for "done", whatever happens
            log.warning("scan failed: %s: %s", type(e).__name__, e)
            result["error"] = f"{type(e).__name__}: {e}"
        self.last_scan = dict(result, id=self.last_scan["id"], done=True)
        self._mark_dirty()

    @method()
    async def Scan(self, seconds: "u") -> "s":
        """Search and reply when done. The interface uses StartScan; this stays for diagnosis with
        gdbus (issue #1)."""
        found = await self._scan(seconds)
        log.info("scan: sending the reply to Scan")
        return json.dumps(found)

    async def _scan(self, seconds: int) -> list[dict]:
        """BLE devices in range that advertise a service the bridge can relay."""
        self.scanning = True
        self._mark_dirty()
        duration = float(min(max(seconds, 3), 30))
        log.info("scan: %.0f s on %s", duration, self.hci or "the default adapter")
        try:
            found = await self._discover(duration)
        except (asyncio.TimeoutError, BleakError, OSError) as e:
            log.warning("scan failed: %s: %s; adapters: %s", type(e).__name__, e,
                        await adapters.describe())
            if isinstance(e, asyncio.TimeoutError):
                raise DBusError("de.linuxundich.Tretlager.Error.ScanTimeout",
                                "Bluetooth scan did not finish") from e
            if describe_error(e)[0] == "Bluetooth is off or the adapter is missing":
                raise DBusError("org.bluez.Error.NotReady", str(e)) from e
            raise
        finally:
            self.scanning = False
            self._mark_dirty()
        out = []
        for address, (device, adv) in found.items():
            uuids = [u.lower() for u in adv.service_uuids]
            bridged = [u for u in uuids if u in gatt.SCANNED_SERVICES]
            if not bridged:
                continue
            out.append({"address": address.upper(), "name": adv.local_name or device.name or address,
                        "rssi": adv.rssi, "services": bridged, "role": gatt.role_for(bridged),
                        "configured": self.config.find(address) is not None})
        out.sort(key=lambda d: -d["rssi"])
        log.info("scan: %d BLE devices in range, %d usable", len(found), len(out))
        return out

    async def _discover(self, seconds: float) -> dict:
        # Same lock as for connecting: BlueZ does not scan and connect in parallel.
        for attempt in range(3):
            try:
                async with connect_lock:
                    return await asyncio.wait_for(
                        BleakScanner.discover(timeout=seconds, return_adv=True,
                                              bluez={"adapter": self.hci} if self.hci else {}),
                        seconds + SCAN_MARGIN)
            except BleakDBusError as e:
                if "InProgress" not in e.dbus_error or attempt == 2:
                    raise
                await asyncio.sleep(2)
        return {}

    @method()
    def AddDevice(self, address: "s", name: "s", role: "s") -> "s":
        cfg = self.config.add(address, name, role)
        self.config.save()
        self._start(cfg.address)
        self._mark_dirty()
        return self._status_json()

    @method()
    async def RemoveDevice(self, address: "s") -> "b":
        address = address.upper()
        await self._stop(address)
        removed = self.config.remove(address)
        self.config.save()
        self._mark_dirty()
        return removed

    @method()
    async def SetDeviceEnabled(self, address: "s", enabled: "b") -> "b":
        cfg = self.config.find(address)
        if not cfg:
            return False
        cfg.enabled = enabled
        self.config.save()
        if enabled:
            self._start(cfg.address)
        else:
            await self._stop(cfg.address)
        self._mark_dirty()
        return True

    @method()
    async def SetLocalOnly(self, local_only: "b") -> "b":
        """Only for Zwift on this computer (True) or also in the network (False); re-announce devices."""
        if self.config.local_only == local_only:
            return True
        self.config.local_only = local_only
        self.config.save()
        await self.restart_devices()
        return True

    @method()
    async def SetAdapter(self, address: "s") -> "b":
        """Select the Bluetooth adapter by address (empty = default); reconnect devices through it."""
        address = address.upper()
        if address == self.config.adapter:
            return True
        self.config.adapter = address
        self.config.save()
        await self.resolve_adapter()
        await self.restart_devices()
        return True

    @method()
    def Shift(self, delta: "i") -> "s":
        """Shift virtual gears (negative = easier); only while virtual shifting is on."""
        if self.shifter.cfg.enabled and delta:
            self.shift(max(-30, min(30, delta)))
        return json.dumps(self.shifter.status())

    @method()
    def SetShifting(self, changes: "s") -> "s":
        """Change settings of virtual shifting (JSON object with the keys of ShiftingConfig)."""
        try:
            patch = json.loads(changes)
        except ValueError:
            patch = {}
        if isinstance(patch, dict):
            cfg = ShiftingConfig.from_dict({**self.shifter.cfg.to_dict(), **patch})
            native_changed = cfg.native != self.shifter.cfg.native
            self.config.shifting = cfg.to_dict()
            self.config.save()
            self.shifter.configure(cfg)
            if native_changed:
                # Zwift's own service is announced with the trainer: connect the devices again
                log.info("native shifting %s: announcing the trainer again", "on" if cfg.native else "off")
                self._spawn(self.restart_devices(), "native restart")
            if self.shifter.sim is not None and not self.shifter.erg:
                self.send_grade()  # on, off or another real gear: the trainer gets the new grade now
            self.gear_changed()
        return json.dumps(self.shifter.status())

    @method()
    def Quit(self) -> "b":
        """Quit the bridge (replaces `systemctl stop`; devices are disconnected cleanly)."""
        log.info("quit requested over D-Bus")
        self.stop_event.set()
        return True

    @dbus_signal()
    def Changed(self, status: "s") -> "s":
        return status

    @dbus_signal()
    def GearChanged(self, status: "s") -> "s":
        return status

    @dbus_signal()
    def ButtonPressed(self, command: "s") -> "s":
        """A Di2 button set to a command for the interface ("dictate": voice chat)."""
        return command


async def run() -> None:
    bridge = Bridge()
    bus = await MessageBus().connect()
    bus.export(BRIDGE_OBJECT_PATH, bridge)
    # Without DO_NOT_QUEUE a second bridge waits in the queue and still connects every sensor:
    # two bridges fight over the same devices (seen with bt-debug, 2026-11-05).
    reply = await bus.request_name(BRIDGE_BUS_NAME, NameFlag.DO_NOT_QUEUE)
    if reply not in (RequestNameReply.PRIMARY_OWNER, RequestNameReply.ALREADY_OWNER):
        log.warning("another bridge is already running, exiting")
        bus.disconnect()
        return
    log.info("bridge ready, %d device(s) configured", len(bridge.config.devices))
    await bridge.resolve_adapter()
    bridge.start_devices()

    stop = bridge.stop_event
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    ticker = asyncio.create_task(bridge.tick())
    await stop.wait()
    ticker.cancel()
    await bridge.shutdown()
    bus.disconnect()
    log.info("bridge stopped")
