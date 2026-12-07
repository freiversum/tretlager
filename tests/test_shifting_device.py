"""Virtual shifting in the device: rewriting on the way to the trainer, own writes stay away from Zwift."""

import asyncio

import pytest

pytest.importorskip("bleak")
from tretlager.bridge import device, gatt  # noqa: E402
from tretlager.bridge.config import DeviceConfig  # noqa: E402
from tretlager.bridge.shifting import Shifter, ShiftingConfig  # noqa: E402

from test_shifting import grade_of, sim  # noqa: E402




class FakeClient:
    def __init__(self, dev):
        self.dev = dev
        self.is_connected = True
        self.written = []

    async def write_gatt_char(self, uuid, data, response=False):
        self.written.append(bytes(data))
        # the trainer answers by indication
        asyncio.get_running_loop().call_soon(self.dev._notified, uuid, bytearray([0x80, data[0], 0x01]))

    async def start_notify(self, uuid, cb):
        pass


class Hooks(device.ShiftHooks):
    def __init__(self):
        self.shifter = Shifter(ShiftingConfig(enabled=True))
        self.shifter.speed_kmh = 30
        self.shifter.shift(5)

    def rewrite(self, dev, char_uuid, data):
        return self.shifter.rewrite(data) if char_uuid == gatt.FTMS_CONTROL_POINT else data


def test_device_rewrites_and_hides_own_answers(monkeypatch):
    async def run():
        hooks = Hooks()
        dev = device.BridgedDevice(DeviceConfig("AA:BB:CC:DD:EE:FF", "KICKR", "trainer", 0), None, lambda: None,
                                   hooks=hooks)
        client = FakeClient(dev)
        dev._client = client
        dev._notifying.add(gatt.FTMS_CONTROL_POINT)
        monkeypatch.setattr(dev, "_char_props", lambda _u: {"write", "indicate"})
        to_zwift = []
        monkeypatch.setattr(dev._server, "notify", lambda u, v: to_zwift.append(v))

        answer = await dev.write(gatt.FTMS_CONTROL_POINT, sim(1.0))
        assert answer == bytes([0x80, 0x11, 0x01])
        assert grade_of(client.written[-1]) > 1.0
        assert to_zwift == [answer]

        assert await dev.write_own(gatt.FTMS_CONTROL_POINT, hooks.shifter.encode())
        assert len(client.written) == 2 and to_zwift == [answer]  # own answer not passed on
    asyncio.run(run())


def test_bridge_sends_grade_on_shift_and_hides_it_from_zwift(monkeypatch, tmp_path):
    pytest.importorskip("dbus_fast")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from tretlager.bridge import service

    class Trainer:
        cfg = DeviceConfig("AA:BB:CC:DD:EE:FF", "KICKR", "trainer", 0)
        sent = []

        def has_char(self, uuid):
            return uuid == gatt.FTMS_CONTROL_POINT

        async def write_own(self, uuid, data):
            self.sent.append(data)
            return True

    async def run():
        bridge = service.Bridge()
        signals = []
        monkeypatch.setattr(bridge, "GearChanged", lambda s: signals.append(s))
        trainer = Trainer()
        bridge.devices[trainer.cfg.address] = trainer
        bridge.shifter.configure(ShiftingConfig(enabled=True))
        bridge.shifter.speed_kmh = 30
        # Zwift drives the road: the write is rewritten, nothing extra is sent yet
        out = bridge.hooks.rewrite(trainer, gatt.FTMS_CONTROL_POINT, sim(1.0))
        assert out != sim(1.0) or bridge.shifter.k == 1
        bridge.hooks.presses(trainer, [(2, "short")])  # channel 2 = one gear harder
        await asyncio.sleep(0.01)
        assert len(trainer.sent) == 1 and grade_of(trainer.sent[0]) > grade_of(out)
        assert signals
        # ERG: shifting changes the gear but sends nothing
        bridge.hooks.rewrite(trainer, gatt.FTMS_CONTROL_POINT, bytes([0x05, 0xC8, 0x00]))
        bridge.hooks.presses(trainer, [(1, "long")])
        await asyncio.sleep(0.01)
        assert len(trainer.sent) == 1
    asyncio.run(run())
