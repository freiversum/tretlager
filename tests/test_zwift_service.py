"""Zwift's own trainer service (native shifting): protocol, gear physics, device and bridge."""

import asyncio

import pytest

from tretlager.bridge import dircon, shifting, zwiftsvc
from tretlager.bridge.dircon import Packet, Session, uuid_bytes
from tretlager.bridge.shifting import Shifter, ShiftingConfig

pytest.importorskip("bleak")
from tretlager.bridge import device, gatt  # noqa: E402
from tretlager.bridge.config import DeviceConfig  # noqa: E402

from test_shifting import grade_of  # noqa: E402


# --- an encoder of its own, so that the decoder is not tested against itself ---

def vi(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def zz(n: int) -> int:
    return (n << 1) if n >= 0 else ((-n) << 1) - 1


def field_uint(num: int, v: int) -> bytes:
    return vi(num << 3) + vi(v)


def field_msg(num: int, body: bytes) -> bytes:
    return vi((num << 3) | 2) + vi(len(body)) + body


def cmd_sim(grade=None, wind=None, cw=None, crr=None) -> bytes:
    body = b""
    if wind is not None:
        body += field_uint(1, zz(round(wind * 100)))
    if grade is not None:
        body += field_uint(2, zz(round(grade * 100)))
    if cw is not None:
        body += field_uint(3, round(cw * 10000))
    if crr is not None:
        body += field_uint(4, round(crr * 100000))
    return b"\x04" + field_msg(4, body)


def cmd_gear(ratio: float, bike=None, rider=None) -> bytes:
    body = field_uint(2, round(ratio * 10000))
    if bike is not None:
        body += field_uint(4, round(bike * 100))
    if rider is not None:
        body += field_uint(5, round(rider * 100))
    return b"\x04" + field_msg(5, body)


def cmd_erg(watts: int) -> bytes:
    return b"\x04" + field_uint(3, watts)


# --- protocol ---

def test_service_uuids_and_properties():
    svc = zwiftsvc.dircon_service()
    assert svc.uuid == "00000001-19ca-4651-86e5-fa29dcdd09d1"
    props = {c.uuid[7]: c.properties for c in svc.characteristics}
    assert props == {"2": dircon.PROP_NOTIFY, "3": dircon.PROP_WRITE, "4": dircon.PROP_INDICATE}


def test_parse_simulation_with_sign_and_defaults():
    cmd = zwiftsvc.parse_command(cmd_sim(grade=-3.25, wind=0, cw=0.51, crr=0.004))
    assert cmd.grade == pytest.approx(-3.25)
    assert (cmd.wind, cmd.cw, cmd.crr) == (0.0, pytest.approx(0.51), pytest.approx(0.004))
    assert cmd.simulation and cmd.ratio is None and cmd.erg_watts is None
    assert zwiftsvc.parse_command(cmd_sim(grade=7.5)).grade == pytest.approx(7.5)


def test_parse_message_seen_from_a_real_zwift():
    # 04 22 09 | 10 8D 01 | 18 EC 27 | 20 90 03 as logged by SHIFTR: grade field zigzag 141 = -71
    cmd = zwiftsvc.parse_command(bytes.fromhex("04 22 09 10 8d 01 18 ec 27 20 90 03"))
    assert cmd.grade == pytest.approx(-0.71)
    assert cmd.cw == pytest.approx(0.51) and cmd.crr == pytest.approx(0.004)


def test_parse_keepalive_carries_only_the_grade():
    cmd = zwiftsvc.parse_command(cmd_sim(grade=2.0))
    assert cmd.grade == pytest.approx(2.0) and cmd.cw is None and cmd.crr is None and cmd.wind is None


def test_parse_gear_and_weights():
    cmd = zwiftsvc.parse_command(cmd_gear(2.40, bike=9.5, rider=75))
    assert cmd.ratio == pytest.approx(2.40) and cmd.weight == pytest.approx(84.5) and not cmd.simulation
    assert zwiftsvc.parse_command(cmd_gear(0)).ratio == 0.0  # no virtual gear
    assert zwiftsvc.parse_command(cmd_gear(1.23)).weight is None  # one weight is not enough


def test_parse_erg():
    assert zwiftsvc.parse_command(cmd_erg(215)).erg_watts == 215


def test_parse_ignores_what_is_not_a_command_or_makes_no_sense():
    assert zwiftsvc.parse_command(b"") is None
    assert zwiftsvc.parse_command(b"\x00\x08\x00") is None  # information request
    assert zwiftsvc.parse_command(bytes.fromhex("41 08 05")) is None
    assert zwiftsvc.parse_command(b"\x04") is None
    assert zwiftsvc.parse_command(b"\x04\xff\xff\xff") is None  # garbage
    assert zwiftsvc.parse_command(cmd_sim(grade=250)) is None  # not 250 %
    assert zwiftsvc.parse_command(cmd_gear(99)) is None
    assert zwiftsvc.parse_command(cmd_erg(60000)) is None


def test_ride_on_and_riding_data():
    assert zwiftsvc.is_ride_on(b"RideOn\x02\x01") and not zwiftsvc.is_ride_on(b"\x04\x18\x01")
    assert zwiftsvc.riding_data(250, 90) == bytes.fromhex("03 08 fa 01 10 5a 18 00 20 00 28 00 30 00")
    assert zwiftsvc.riding_data(-5, 0.4) == bytes.fromhex("03 08 00 10 00 18 00 20 00 28 00 30 00")


# --- gear physics in native mode ---

def native(**kw) -> Shifter:
    s = Shifter(ShiftingConfig(native=True, chainring=50, cog=17, mass=85, **kw))
    s.speed_kmh = 30
    return s


def test_native_ratio_picks_gear_and_scales_the_grade():
    s = native()
    s.set_simulation(0.0, 5.0, 0.004, 0.51)
    assert s.trainer_grade() == pytest.approx(5.0, abs=0.01)  # no ratio from Zwift yet: Zwift's road
    assert s.set_native_ratio(2.40) and s.gear == 12
    k = 2.40 / (50 / 17)
    assert s.k == pytest.approx(k)
    assert s.trainer_grade() == pytest.approx(shifting.virtual_grade(5.0, 30, k, 85, 0.004, 0.51, 0.0))
    easy = s.trainer_grade()
    assert s.set_native_ratio(4.24) and s.gear == 20
    assert s.trainer_grade() > easy
    assert not s.set_native_ratio(4.24)  # unchanged
    assert s.set_native_ratio(0) and s.k == 1.0 and s.trainer_grade() == pytest.approx(5.0, abs=0.01)


def test_native_uses_zwifts_weight_and_ignores_presets():
    s = native()
    assert s.ratios == shifting.STANDARD
    s.set_simulation(0.0, 2.0, 0.004, 0.51)
    s.set_native_ratio(3.49)  # a gear that does not hit the grade limits
    heavy = s.trainer_grade()
    assert s.mass == 85  # the setting, until Zwift tells
    s.native_mass = 60.0
    assert s.mass == 60.0 and abs(s.trainer_grade() - heavy) > 0.05
    s.configure(ShiftingConfig(native=False, enabled=True))
    assert s.native_mass is None and s.native_ratio is None  # back to the buttons


def test_native_simulation_merges_partial_messages():
    s = native()
    s.set_simulation(0.0, 4.0, 0.005, 0.40)
    s.set_simulation(grade=6.0)  # the keep-alive
    assert s.sim == (0.0, 6.0, 0.005, 0.40)
    s.erg = True
    s.set_simulation(grade=1.0)
    assert s.erg is False


def test_native_buttons_do_not_shift_and_status_says_so():
    s = native()
    s.set_native_ratio(1.23)
    assert s.shift(+3) is False and s.gear == 5
    st = s.status()
    assert st["native"] is True and st["ratio"] == 1.23 and st["gear"] == 5 and st["enabled"] is False


def test_native_ratio_ignored_when_native_is_off():
    s = Shifter(ShiftingConfig(enabled=True))
    assert s.set_native_ratio(2.4) is False and s.native_ratio is None


def test_config_roundtrip_and_old_files():
    cfg = ShiftingConfig.from_dict({"native": True, "enabled": False})
    assert cfg.native and ShiftingConfig.from_dict(cfg.to_dict()).native
    assert ShiftingConfig.from_dict({"enabled": True}).native is False
    assert ShiftingConfig.from_dict({"native": "yes"}).native is False


def test_rewrite_in_native_mode_uses_the_same_gear():
    s = native()
    s.set_native_ratio(3.99)
    out = s.rewrite(shifting.SIM.pack(0x11, 0, 500, 40, 51))  # Zwift also writes FTMS
    assert grade_of(out) == pytest.approx(shifting.virtual_grade(5.0, 30, 3.99 / (50 / 17), 85, 0.004, 0.51),
                                          abs=0.01)


# --- the device ---

class Char:
    def __init__(self, uuid, props):
        self.uuid, self.properties = uuid, props


class Svc:
    def __init__(self, uuid, chars):
        self.uuid, self.characteristics = uuid, chars


class FakeClient:
    def __init__(self, dev, with_control_point=True):
        self.dev = dev
        self.is_connected = True
        self.written = []
        self.notifying = []
        ctrl = [Char(gatt.FTMS_CONTROL_POINT, ["write", "indicate"])] if with_control_point else []
        self.services = [Svc(gatt.FTMS, [Char(gatt.INDOOR_BIKE_DATA, ["notify"])] + ctrl),
                         Svc(gatt.CYCLING_POWER, [Char(gatt.CP_MEASUREMENT, ["notify"])])]

    async def write_gatt_char(self, uuid, data, response=False):
        self.written.append(bytes(data))
        asyncio.get_running_loop().call_soon(self.dev._notified, uuid, bytearray([0x80, data[0], 0x01]))

    async def start_notify(self, uuid, cb):
        self.notifying.append(uuid)


class Hooks(device.ShiftHooks):
    def __init__(self, native=True):
        self.native = native
        self.commands = []

    def zwift_service(self, dev):
        return self.native

    def zwift_write(self, dev, data):
        self.commands.append(data)


def make_device(monkeypatch, native=True, control_point=True):
    hooks = Hooks(native)
    dev = device.BridgedDevice(DeviceConfig("AA:BB:CC:DD:EE:FF", "KICKR", "trainer", 0), None, lambda: None,
                               hooks=hooks)
    client = FakeClient(dev, control_point)
    dev._client = client
    dev.state = "connected"
    monkeypatch.setattr(dev, "_char_props", lambda u: {"write", "indicate"} if u == gatt.FTMS_CONTROL_POINT else set())
    dev._services = dev._collect_services(client)
    dev._zwift_offered = any(s.uuid == zwiftsvc.SERVICE for s in dev._services)
    sent = []
    monkeypatch.setattr(dev._server, "notify", lambda u, v: sent.append((u, v)))
    return dev, client, hooks, sent


def test_service_is_offered_first_and_only_when_wanted(monkeypatch):
    dev, *_ = make_device(monkeypatch)
    assert [s.uuid for s in dev._services][0] == zwiftsvc.SERVICE and gatt.FTMS in [s.uuid for s in dev._services]
    dev, *_ = make_device(monkeypatch, native=False)
    assert zwiftsvc.SERVICE not in [s.uuid for s in dev._services]
    dev, *_ = make_device(monkeypatch, control_point=False)  # a trainer we could not drive
    assert zwiftsvc.SERVICE not in [s.uuid for s in dev._services]


def test_a_shifter_and_other_roles_never_offer_it(monkeypatch):
    for role in ("shifter", "heartrate", "power"):
        dev = device.BridgedDevice(DeviceConfig("AA:BB:CC:DD:EE:01", "x", role, 0), None, lambda: None,
                                   hooks=Hooks())
        client = FakeClient(dev)
        dev._client = client
        assert zwiftsvc.SERVICE not in [s.uuid for s in dev._collect_services(client)]


def test_dircon_session_sees_the_service_and_handshake_works(monkeypatch):
    async def run():
        dev, client, hooks, sent = make_device(monkeypatch)
        session = Session(dev, None)
        r = await session.handle(Packet(dircon.MSG_DISCOVER_SERVICES, 1))
        assert r.payload.startswith(uuid_bytes(zwiftsvc.SERVICE))
        r = await session.handle(Packet(dircon.MSG_DISCOVER_CHARACTERISTICS, 2, 0, uuid_bytes(zwiftsvc.SERVICE)))
        assert len(r.payload) == 16 + 3 * 17
        for char in (zwiftsvc.ASYNC, zwiftsvc.SYNC_TX):
            r = await session.handle(Packet(dircon.MSG_ENABLE_NOTIFICATIONS, 3, 0, uuid_bytes(char) + b"\x01"))
            assert r.response == dircon.RESP_SUCCESS
        assert client.notifying == []  # nothing of this exists on the trainer

        r = await session.handle(Packet(dircon.MSG_WRITE_CHARACTERISTIC, 4, 0,
                                        uuid_bytes(zwiftsvc.SYNC_RX) + b"RideOn\x02\x01"))
        assert r.response == dircon.RESP_SUCCESS and r.payload == uuid_bytes(zwiftsvc.SYNC_RX)  # no echo
        await asyncio.sleep(0.1)
        assert (zwiftsvc.SYNC_TX, zwiftsvc.RIDE_ON_REPLY) in sent
        assert (zwiftsvc.ASYNC, zwiftsvc.RIDE_ON_ASYNC) in sent
        # the bridge took control of the trainer itself, once
        assert client.written == [b"\x00", b"\x07"]
        await dev.take_control()
        assert client.written == [b"\x00", b"\x07"]
        assert hooks.commands == []
    asyncio.run(run())


def test_commands_go_to_the_hook_not_to_the_trainer(monkeypatch):
    async def run():
        dev, client, hooks, sent = make_device(monkeypatch)
        session = Session(dev, None)
        for data in (cmd_gear(2.4, 9, 75), cmd_sim(grade=3.0), bytes.fromhex("00 08 00")):
            r = await session.handle(Packet(dircon.MSG_WRITE_CHARACTERISTIC, 5, 0,
                                            uuid_bytes(zwiftsvc.SYNC_RX) + data))
            assert r.response == dircon.RESP_SUCCESS
        assert [c[0] for c in hooks.commands] == [4, 4, 0]
        assert client.written == []  # Zwift's own commands never reach the trainer as they are
    asyncio.run(run())


def test_riding_data_follows_the_trainer(monkeypatch):
    async def run():
        dev, client, hooks, sent = make_device(monkeypatch)
        # FTMS Indoor Bike Data: flags 0x0044 = speed (always), cadence and power; 30.00 km/h, 90 rpm, 250 W
        dev._notified(gatt.INDOOR_BIKE_DATA, bytearray(bytes.fromhex("44 00 b8 0b b4 00 fa 00")))
        assert (zwiftsvc.ASYNC, bytes.fromhex("03 08 fa 01 10 5a 18 00 20 00 28 00 30 00")) in sent
        # a trainer that is not offered as Zwift Ready sends nothing of this kind
        dev2, _c, _h, sent2 = make_device(monkeypatch, native=False)
        dev2._notified(gatt.INDOOR_BIKE_DATA, bytearray(bytes.fromhex("44 00 b8 0b b4 00 fa 00")))
        assert all(u != zwiftsvc.ASYNC for u, _ in sent2)
    asyncio.run(run())


def test_control_is_taken_again_after_zwift_stops_the_trainer(monkeypatch):
    async def run():
        dev, client, hooks, sent = make_device(monkeypatch)
        await dev.take_control()
        assert dev._controlled
        await dev.write(gatt.FTMS_CONTROL_POINT, b"\x08\x01")  # Zwift: stop
        assert not dev._controlled
        await dev.take_control()
        assert client.written.count(b"\x00") == 2
        await dev._teardown()
        assert not dev._controlled
    asyncio.run(run())


# --- the bridge ---

def test_bridge_drives_the_trainer_from_zwifts_commands(monkeypatch, tmp_path):
    pytest.importorskip("dbus_fast")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from tretlager.bridge import service

    class Trainer:
        cfg = DeviceConfig("AA:BB:CC:DD:EE:FF", "KICKR", "trainer", 0)

        def __init__(self):
            self.sent = []
            self.controlled = 0

        def has_char(self, uuid):
            return uuid == gatt.FTMS_CONTROL_POINT

        async def take_control(self):
            self.controlled += 1

        async def write_own(self, uuid, data):
            self.sent.append(data)
            return True

    async def run():
        bridge = service.Bridge()
        signals = []
        monkeypatch.setattr(bridge, "GearChanged", lambda s: signals.append(s))
        trainer = Trainer()
        bridge.devices[trainer.cfg.address] = trainer
        bridge.shifter.configure(ShiftingConfig(native=True, chainring=50, cog=17))
        bridge.shifter.speed_kmh = 30
        assert bridge.hooks.zwift_service(trainer) is True

        bridge.hooks.zwift_write(trainer, cmd_gear(2.40, bike=9, rider=75))
        bridge.hooks.zwift_write(trainer, cmd_sim(grade=5.0, wind=0, cw=0.51, crr=0.004))
        await asyncio.sleep(0.05)
        k = 2.40 / (50 / 17)
        want = shifting.virtual_grade(5.0, 30, k, 84.0, 0.004, 0.51, 0.0)
        assert grade_of(trainer.sent[-1]) == pytest.approx(want, abs=0.01)
        assert trainer.controlled >= 1 and signals

        before = len(trainer.sent)
        bridge.hooks.zwift_write(trainer, cmd_gear(3.99))  # Zwift shifts up
        await asyncio.sleep(0.05)
        assert len(trainer.sent) == before + 1 and grade_of(trainer.sent[-1]) > want
        assert bridge.shifter.status()["gear"] == 19

        bridge.hooks.zwift_write(trainer, cmd_erg(180))  # workout
        await asyncio.sleep(0.05)
        assert trainer.sent[-1] == bytes([0x05, 180, 0]) and bridge.shifter.erg

        bridge.hooks.zwift_write(trainer, cmd_sim(grade=2.0))  # back on the road (keep-alive form)
        await asyncio.sleep(0.05)
        assert not bridge.shifter.erg and trainer.sent[-1][0] == 0x11

        bridge.hooks.zwift_write(trainer, bytes.fromhex("04 ff ff"))  # nonsense: nothing happens
        bridge.hooks.zwift_write(trainer, bytes.fromhex("00 08 00"))
        await asyncio.sleep(0.02)
    asyncio.run(run())


def test_bridge_ignores_zwifts_service_when_native_is_off(monkeypatch, tmp_path):
    pytest.importorskip("dbus_fast")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from tretlager.bridge import service

    async def run():
        bridge = service.Bridge()
        trainer = type("T", (), {"cfg": DeviceConfig("AA:BB:CC:DD:EE:FF", "K", "trainer", 0)})()
        assert bridge.hooks.zwift_service(trainer) is False
        other = type("H", (), {"cfg": DeviceConfig("AA:BB:CC:DD:EE:02", "H", "heartrate", 1)})()
        bridge.shifter.configure(ShiftingConfig(native=True))
        bridge.hooks.zwift_write(other, cmd_gear(2.4))  # not from the trainer: no effect
        assert bridge.shifter.native_ratio is None
    asyncio.run(run())


def test_switching_native_announces_the_trainer_again(monkeypatch, tmp_path):
    pytest.importorskip("dbus_fast")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from tretlager.bridge import service

    async def run():
        bridge = service.Bridge()
        restarts = []

        async def restart():
            restarts.append(1)
        monkeypatch.setattr(bridge, "restart_devices", restart)
        bridge.SetShifting('{"chainring": 52}')
        await asyncio.sleep(0)
        assert restarts == []
        bridge.SetShifting('{"native": true}')
        await asyncio.sleep(0.01)
        assert restarts == [1] and bridge.config.shifting["native"] is True
        bridge.SetShifting('{"native": true, "cog": 15}')  # unchanged native: no new announcement
        await asyncio.sleep(0.01)
        assert restarts == [1]
        bridge.SetShifting('{"native": false}')
        await asyncio.sleep(0.01)
        assert restarts == [1, 1]
    asyncio.run(run())


def test_over_a_real_socket(monkeypatch):
    """What a Zwift client sees on the wire: framing, the handshake, the answers and the data."""
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    async def run():
        hooks = Hooks()
        dev = device.BridgedDevice(DeviceConfig("AA:BB:CC:DD:EE:FF", "KICKR", "trainer", port), None,
                                   lambda: None, hooks=hooks)
        client = FakeClient(dev)
        dev._client, dev.state = client, "connected"
        monkeypatch.setattr(dev, "_char_props",
                            lambda u: {"write", "indicate"} if u == gatt.FTMS_CONTROL_POINT else set())
        dev._services = dev._collect_services(client)
        dev._zwift_offered = True
        await dev._server.start()
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            buf = bytearray()

            async def request(message, payload=b"", seq=1):
                writer.write(Packet(message, seq, 0, payload).encode())
                await writer.drain()

            async def packets(count):
                got = []
                while len(got) < count:
                    buf.extend(await asyncio.wait_for(reader.read(4096), 2))
                    got += dircon.parse_packets(buf)
                return got

            await request(dircon.MSG_DISCOVER_SERVICES)
            (reply,) = await packets(1)
            assert reply.payload[:16] == uuid_bytes(zwiftsvc.SERVICE)

            await request(dircon.MSG_ENABLE_NOTIFICATIONS, uuid_bytes(zwiftsvc.ASYNC) + b"\x01", 2)
            await request(dircon.MSG_ENABLE_NOTIFICATIONS, uuid_bytes(zwiftsvc.SYNC_TX) + b"\x01", 3)
            assert [p.response for p in await packets(2)] == [0, 0]

            await request(dircon.MSG_WRITE_CHARACTERISTIC, uuid_bytes(zwiftsvc.SYNC_RX) + b"RideOn\x02\x01", 4)
            got = await packets(3)  # the write response and the two answers
            assert got[0].message == dircon.MSG_WRITE_CHARACTERISTIC and got[0].sequence == 4
            notes = {p.payload[:16]: p.payload[16:] for p in got[1:] if p.message == dircon.MSG_NOTIFICATION}
            assert notes == {uuid_bytes(zwiftsvc.SYNC_TX): zwiftsvc.RIDE_ON_REPLY,
                             uuid_bytes(zwiftsvc.ASYNC): zwiftsvc.RIDE_ON_ASYNC}

            dev._notified(gatt.INDOOR_BIKE_DATA, bytearray(bytes.fromhex("44 00 b8 0b b4 00 fa 00")))
            got = await packets(2)  # the trainer's own FTMS data goes through as before, plus Zwift's
            by_char = {p.payload[:16]: p.payload[16:] for p in got if p.message == dircon.MSG_NOTIFICATION}
            assert by_char[uuid_bytes(zwiftsvc.ASYNC)] == zwiftsvc.riding_data(250, 90)
            assert uuid_bytes(gatt.INDOOR_BIKE_DATA) in by_char
            writer.close()
        finally:
            await dev._server.stop()
    asyncio.run(run())
