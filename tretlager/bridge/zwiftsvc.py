"""Zwift's own trainer service ("Zwift Ready"), offered to Zwift over DIRCON.

Zwift only switches its virtual shifting on for a trainer that speaks this service. A trainer that
offers FTMS only counts as a generic trainer: Zwift then answers a Zwift Click or Play with "this
trainer does not support virtual shifting", although the trainer would brake correctly. The bridge
therefore offers the service next to the trainer's standard ones and does the part of a "Zwift
Ready" trainer itself: Zwift sends the gear ratio, the road and the weights; the bridge turns them
into the gradient for the FTMS trainer (bridge/shifting.py) and sends power and cadence back.

The service is Zwift's own and not published. The format follows what the community found out
by reverse engineering (Makinolo's write-ups of the Zwift trainer protocol, SHIFTR, vshift,
TrainerHUD, qdomyos-zwift); the protobuf field numbers are those of the open reimplementations.
No code is taken from them; only the shape of the data is described. The one exception is the
two fixed handshake answers below (RIDE_ON_REPLY, RIDE_ON_ASYNC): their bytes are the ones SHIFTR
(GPL-3.0) sends, because Zwift expects exactly these. They are protocol data, not program code.

Every message is an opcode byte followed by a protobuf message:

    Zwift -> trainer, characteristic SYNC_RX (write)
        "RideOn" + 2 bytes       handshake
        0x04 + HubCommand        the command, see below
        0x00 ..., 0x41 ...       information requests; the bridge ignores them

    HubCommand (all fields optional, a message carries a few of them)
        3  uint32            target power in watts (ERG mode)
        4  SimulationParam   the road
             1 sint32          wind in m/s * 100
             2 sint32          grade in % * 100 (zigzag encoded, so the low bit is the sign)
             3 uint32          wind resistance coefficient in kg/m * 10000 (Zwift: 5100)
             4 uint32          rolling resistance * 100000 (Zwift: 400)
        5  PhysicalParam     the bike and the gear
             2 uint32          gear ratio * 10000 (0 = no virtual gear)
             4 uint32          weight of the bike in kg * 100
             5 uint32          weight of the rider in kg * 100

    trainer -> Zwift, characteristic SYNC_TX (indicate): the answer to the handshake
    trainer -> Zwift, characteristic ASYNC (notify): 0x03 + riding data, about once a second
        1 power in watts, 2 cadence in rpm; 3 speed (km/h * 100), 4 heart rate and the two fields
        after them stay 0: Zwift takes speed and heart rate from the standard services
"""

from __future__ import annotations

from dataclasses import dataclass

from .dircon import PROP_INDICATE, PROP_NOTIFY, PROP_WRITE, Characteristic, Service

SERVICE = "00000001-19ca-4651-86e5-fa29dcdd09d1"
ASYNC = "00000002-19ca-4651-86e5-fa29dcdd09d1"
SYNC_RX = "00000003-19ca-4651-86e5-fa29dcdd09d1"
SYNC_TX = "00000004-19ca-4651-86e5-fa29dcdd09d1"
CHARACTERISTICS = (ASYNC, SYNC_RX, SYNC_TX)

RIDE_ON = b"RideOn"
# Answers to the handshake as a Zwift Ready trainer gives them (same bytes as in SHIFTR, DirConManager.cpp).
RIDE_ON_REPLY = RIDE_ON + b"\x02\x00"  # on SYNC_TX
RIDE_ON_ASYNC = bytes.fromhex("2a 08 03 12 0d 22 0b 52 49 44 45 5f 4f 4e 28 30 29 00")  # on ASYNC

OP_RIDING_DATA = 0x03
OP_COMMAND = 0x04

# Plausibility limits: anything outside is not applied (a corrupt message must not brake the rider).
MAX_GRADE = 100.0  # %
MAX_RATIO = 20.0
MAX_WATTS = 4000
MAX_WEIGHT = 500.0  # kg


def dircon_service() -> Service:
    """The service as Zwift finds it over DIRCON."""
    return Service(SERVICE, [Characteristic(ASYNC, PROP_NOTIFY),
                             Characteristic(SYNC_RX, PROP_WRITE),
                             Characteristic(SYNC_TX, PROP_INDICATE)])


# --- protobuf (just enough) ---

def varint(value: int) -> bytes:
    value = max(0, int(value))
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def unzigzag(value: int) -> int:
    return (value >> 1) ^ -(value & 1)


def fields(buf: bytes) -> list[tuple[int, int, int | bytes]]:
    """Top-level fields of a protobuf message as (number, wire type, value); stops at garbage."""
    out: list[tuple[int, int, int | bytes]] = []
    i, n = 0, len(buf)

    def read() -> int:
        nonlocal i
        shift = result = 0
        while i < n:
            byte = buf[i]
            i += 1
            result |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return result
            shift += 7
            if shift > 63:
                break
        raise ValueError("bad varint")

    try:
        while i < n:
            key = read()
            number, wire = key >> 3, key & 7
            if wire == 0:
                out.append((number, 0, read()))
            elif wire == 2:
                size = read()
                if i + size > n:
                    break
                out.append((number, 2, bytes(buf[i:i + size])))
                i += size
            elif wire == 1:
                i += 8
            elif wire == 5:
                i += 4
            else:
                break
    except ValueError:
        pass
    return out


def _walk(buf: bytes, depth: int = 0) -> str | None:
    """Every field of a protobuf message as text (all wire types, nested messages guessed);
    None if the bytes do not parse completely."""
    parts: list[str] = []
    i, n = 0, len(buf)

    def read() -> int:
        nonlocal i
        shift = result = 0
        while i < n:
            byte = buf[i]
            i += 1
            result |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return result
            shift += 7
            if shift > 63:
                break
        raise ValueError("bad varint")

    try:
        while i < n:
            key = read()
            number, wire = key >> 3, key & 7
            if number == 0:
                return None
            if wire == 0:
                value = read()
                parts.append(f"{number}={value}" + (f"(z{unzigzag(value)})" if value > 63 else ""))
            elif wire == 2:
                size = read()
                if i + size > n:
                    return None
                chunk = bytes(buf[i:i + size])
                i += size
                inner = _walk(chunk, depth + 1) if chunk and depth < 4 else None
                parts.append(f"{number}={{{inner}}}" if inner else f"{number}=h:{chunk.hex()}")
            elif wire == 1:
                if i + 8 > n:
                    return None
                parts.append(f"{number}=d:{bytes(buf[i:i + 8]).hex()}")
                i += 8
            elif wire == 5:
                if i + 4 > n:
                    return None
                parts.append(f"{number}=f:{bytes(buf[i:i + 4]).hex()}")
                i += 4
            else:
                return None
    except ValueError:
        return None
    return " ".join(parts)


def describe(data: bytes) -> str:
    """A message to or from the Zwift service as one line for the log: hex, opcode, all fields."""
    if not data:
        return "(empty)"
    if is_ride_on(data):
        return f"RideOn +{data[len(RIDE_ON):].hex()}"
    body = _walk(data[1:]) if len(data) > 1 else ""
    shown = f"op 0x{data[0]:02x} [{body}]" if body is not None else f"op 0x{data[0]:02x} (not protobuf)"
    return f"{data.hex(' ')}  =>  {shown}"


# --- messages from Zwift ---

@dataclass
class Command:
    """What a write from Zwift sets; None = not in this message."""
    erg_watts: int | None = None
    wind: float | None = None      # m/s
    grade: float | None = None     # %
    cw: float | None = None        # kg/m
    crr: float | None = None
    ratio: float | None = None     # gear ratio; 0.0 = no virtual gear
    bike_kg: float | None = None
    rider_kg: float | None = None

    @property
    def simulation(self) -> bool:
        return any(v is not None for v in (self.wind, self.grade, self.cw, self.crr))

    @property
    def weight(self) -> float | None:
        """Rider and bike together (kg), once Zwift has sent both."""
        if self.bike_kg is None or self.rider_kg is None:
            return None
        return self.bike_kg + self.rider_kg

    def __bool__(self) -> bool:
        return self.simulation or any(v is not None for v in
                                      (self.erg_watts, self.ratio, self.bike_kg, self.rider_kg))


def is_ride_on(data: bytes) -> bool:
    return data.startswith(RIDE_ON)


def parse_command(data: bytes) -> Command | None:
    """Decode a write to SYNC_RX; None if it is not a command (handshake, information request)."""
    if len(data) < 2 or data[0] != OP_COMMAND:
        return None
    cmd = Command()
    for number, wire, value in fields(data[1:]):
        if number == 3 and wire == 0:
            if 0 <= value <= MAX_WATTS:
                cmd.erg_watts = value  # type: ignore[assignment]
        elif number == 4 and wire == 2:
            for n, w, v in fields(value):  # type: ignore[arg-type]
                if w != 0:
                    continue
                if n == 1:
                    cmd.wind = unzigzag(v) / 100  # type: ignore[arg-type]
                elif n == 2:
                    grade = unzigzag(v) / 100  # type: ignore[arg-type]
                    if abs(grade) <= MAX_GRADE:
                        cmd.grade = grade
                elif n == 3:
                    cmd.cw = v / 10000  # type: ignore[operator]
                elif n == 4:
                    cmd.crr = v / 100000  # type: ignore[operator]
        elif number == 5 and wire == 2:
            for n, w, v in fields(value):  # type: ignore[arg-type]
                if w != 0:
                    continue
                if n == 2 and v / 10000 <= MAX_RATIO:  # type: ignore[operator]
                    cmd.ratio = v / 10000  # type: ignore[operator]
                elif n == 4 and v / 100 <= MAX_WEIGHT:  # type: ignore[operator]
                    cmd.bike_kg = v / 100  # type: ignore[operator]
                elif n == 5 and v / 100 <= MAX_WEIGHT:  # type: ignore[operator]
                    cmd.rider_kg = v / 100  # type: ignore[operator]
    return cmd if cmd else None


# --- messages to Zwift ---

def riding_data(power: float, cadence: float) -> bytes:
    """Notification on ASYNC: power and cadence; speed, heart rate and the rest stay 0."""
    out = bytearray([OP_RIDING_DATA])
    for tag, value in ((0x08, power), (0x10, cadence), (0x18, 0), (0x20, 0), (0x28, 0), (0x30, 0)):
        out.append(tag)
        out += varint(round(max(0, value)))
    return bytes(out)
