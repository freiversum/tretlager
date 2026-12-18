"""Virtual shifting: the chain stays on one real gear, buttons shift virtual gears.

Zwift sends the road as FTMS "Set Indoor Bike Simulation Parameters" (op code 0x11: wind, grade,
rolling resistance, wind resistance). The bridge rewrites the grade so that the trainer brakes as
hard as the virtual gear would need, and sends it again on every shift. Zwift knows nothing about
it: speed and power in the game remain what the trainer measures. ERG mode (op code 0x05, target
power in workouts) passes through unchanged; shifting rests then.

Native mode (`ShiftingConfig.native`): Zwift shifts itself. The bridge offers Zwift's own trainer
service (bridge/zwiftsvc.py), Zwift sends the gear ratio and the weights, and the same physics
turns them into the gradient. The buttons of a Di2 are ignored then: the gear comes from Zwift.

Physics ("ratio" model, like BikeControl's "Recommended" mode): with the virtual ratio r and the
real ratio r0, k = r / r0. At the same cadence the rider in the virtual gear would ride v·k and
need the force k·F(g, v·k) at the real wheel; the bridge looks for the grade g' with
F(g', v) = k·F(g, v·k), where F(g, v) = m·9.81·(sin θ + Crr·cos θ) + Cw·(v + w)² and θ = atan(g).
"""

from __future__ import annotations

import math
import struct
import time
from dataclasses import dataclass, field

OP_SET_TARGET_POWER = 0x05
OP_SET_SIMULATION = 0x11
SIM = struct.Struct("<BhhBB")  # op code, wind 0.001 m/s, grade 0.01 %, Crr 0.0001, Cw 0.01 kg/m

# BikeControl's default: 24 gears from 0.75 to 5.49 (gear 12 = 2.40).
STANDARD = [0.75, 0.87, 0.99, 1.11, 1.23, 1.38, 1.53, 1.68, 1.86, 2.04, 2.22, 2.40,
            2.61, 2.82, 3.03, 3.24, 3.49, 3.74, 3.99, 4.24, 4.54, 4.84, 5.14, 5.49]
PRESETS = {"standard": (0.75, 5.49), "compact": (1.00, 4.00), "wide": (0.50, 6.50)}

# What trainers accept; FTMS allows ±327 %, a KICKR brakes up to about 20 %.
MIN_GRADE = -10.0
MAX_GRADE = 20.0
# Send again when the speed has changed the grade by at least this much (in %), at most every
# RESEND_INTERVAL seconds: the grade depends on the speed (wind resistance).
RESEND_STEP = 0.2
RESEND_INTERVAL = 2.0

# "dictate" does not shift: the bridge reports the press (ButtonPressed) and the voice chat records
ACTIONS = {"down": -1, "up": 1, "none": 0, "dictate": 0}
LONG_PRESS_GEARS = 3
# Shift impulse: trainers such as the KICKR ease into a new grade over about two seconds
# (shift-trace.log, 2026-12-09). On a shift the bridge first sends the step overdone by
# BOOST_FACTOR, then after BOOST_TIME the right grade, so the trainer gets there sooner.
BOOST_FACTOR = 1.0
BOOST_TIME = 1.0      # s
BOOST_MIN_STEP = 0.1  # % grade; smaller steps get no impulse


def table(preset: str) -> list[float]:
    """Gear ratios for a preset: the curve of the standard table stretched to the preset's range."""
    lo, hi = PRESETS.get(preset, PRESETS["standard"])
    a, b = STANDARD[0], STANDARD[-1]
    return [round(lo + (r - a) / (b - a) * (hi - lo), 2) for r in STANDARD]


def road_force(grade: float, speed: float, mass: float, crr: float, cw: float, wind: float = 0.0) -> float:
    """Force (N) at the wheel on a road with `grade` (%) at `speed` (m/s)."""
    theta = math.atan(grade / 100)
    air = speed + wind
    return mass * 9.81 * (math.sin(theta) + crr * math.cos(theta)) + cw * air * abs(air)


def virtual_grade(grade: float, speed_kmh: float, k: float, mass: float, crr: float, cw: float,
                  wind: float = 0.0) -> float:
    """Grade (%) for the trainer so that it brakes like gear factor `k` on Zwift's `grade`."""
    v = max(speed_kmh, 0.0) / 3.6
    target = k * road_force(grade, v * k, mass, crr, cw, wind)
    lo, hi = MIN_GRADE, MAX_GRADE
    if road_force(lo, v, mass, crr, cw, wind) >= target:
        return lo
    if road_force(hi, v, mass, crr, cw, wind) <= target:
        return hi
    for _ in range(40):  # F grows monotonically with the grade
        mid = (lo + hi) / 2
        if road_force(mid, v, mass, crr, cw, wind) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


@dataclass
class ShiftingConfig:
    enabled: bool = False
    preset: str = "standard"
    chainring: int = 50  # real gear the chain stays on
    cog: int = 17
    mass: int = 85  # rider and bike, kg
    boost: bool = False  # shift impulse (BOOST_FACTOR)
    native: bool = False  # Zwift shifts (its own trainer service); implies shifting is on
    # D-Fly channel (1-4) -> "down" (easier), "up" (harder) or "none"
    buttons: dict = field(default_factory=lambda: {"1": "down", "2": "up", "3": "none", "4": "none"})

    @classmethod
    def from_dict(cls, raw: dict | None) -> "ShiftingConfig":
        cfg = cls()
        for key, value in (raw or {}).items():
            if key == "buttons" and isinstance(value, dict):
                cfg.buttons = {**cfg.buttons, **{str(k): v for k, v in value.items() if v in ACTIONS}}
            elif key in ("enabled", "boost", "native") and isinstance(value, bool):
                setattr(cfg, key, value)
            elif key == "preset" and value in PRESETS:
                cfg.preset = value
            elif key in ("chainring", "cog", "mass") and isinstance(value, int) and not isinstance(value, bool):
                limits = {"chainring": (20, 60), "cog": (9, 52), "mass": (30, 200)}[key]
                setattr(cfg, key, min(max(value, limits[0]), limits[1]))
        return cfg

    def to_dict(self) -> dict:
        return {"enabled": self.enabled, "preset": self.preset, "chainring": self.chainring, "cog": self.cog,
                "mass": self.mass, "boost": self.boost, "native": self.native, "buttons": dict(self.buttons)}

    @property
    def real_ratio(self) -> float:
        return self.chainring / self.cog


class Shifter:
    """Gear state and the rewriting of Zwift's simulation parameters (no I/O)."""

    def __init__(self, cfg: ShiftingConfig, clock=time.monotonic) -> None:
        self.cfg = cfg
        self.clock = clock
        self.ratios = self._table()
        self.gear = self.neutral_gear()
        self.native_ratio: float | None = None  # gear ratio Zwift has chosen (native mode)
        self.native_mass: float | None = None  # rider and bike as Zwift knows them (kg)
        self.erg = False
        self.sim: tuple[float, float, float, float] | None = None  # wind m/s, grade %, Crr, Cw from Zwift
        self.speed_kmh = 0.0
        self.sent_grade: float | None = None
        self.sent_at = 0.0
        self.target_grade: float | None = None  # grade for the gear last sent, without impulse
        self.boost_grade = 0.0
        self.boost_until = 0.0

    def _table(self) -> list[float]:
        """Zwift's own gears in native mode (it chooses the gear, the preset does not apply)."""
        return list(STANDARD) if self.cfg.native else table(self.cfg.preset)

    def configure(self, cfg: ShiftingConfig) -> None:
        old = (self.cfg.preset, self.cfg.chainring, self.cfg.cog, self.cfg.native)
        self.cfg = cfg
        self.ratios = self._table()
        if (cfg.preset, cfg.chainring, cfg.cog, cfg.native) != old:
            self.gear = self.neutral_gear()
            self.native_ratio = None
            if not cfg.native:
                self.native_mass = None

    @property
    def gears(self) -> int:
        return len(self.ratios)

    def neutral_gear(self) -> int:
        """Virtual gear (1-based) closest to the real gear: there the trainer gets Zwift's grade."""
        real = self.cfg.real_ratio
        return min(range(len(self.ratios)), key=lambda i: abs(self.ratios[i] - real)) + 1

    @property
    def on(self) -> bool:
        """Virtual gears are applied: the buttons are on, or Zwift shifts itself."""
        return self.cfg.enabled or self.cfg.native

    @property
    def mass(self) -> float:
        """Rider and bike (kg): what Zwift sent, else the setting."""
        return self.native_mass or self.cfg.mass

    @property
    def k(self) -> float:
        if self.cfg.native:  # no ratio from Zwift: no virtual gear, the road as Zwift sends it
            return self.native_ratio / self.cfg.real_ratio if self.native_ratio else 1.0
        return self.ratios[self.gear - 1] / self.cfg.real_ratio

    @property
    def active(self) -> bool:
        """Shifting changes the resistance right now (on, Zwift in simulation mode)."""
        return self.on and not self.erg and self.sim is not None

    def shift(self, delta: int) -> bool:
        """Shift by `delta` gears; True if the gear changed. Not in native mode: Zwift shifts."""
        if self.cfg.native:
            return False
        gear = min(max(self.gear + delta, 1), self.gears)
        changed = gear != self.gear
        self.gear = gear
        if changed:
            self._impulse()
        return changed

    def _impulse(self) -> None:
        """After a shift: start the shift impulse (if on) for the step to the new grade."""
        if self.cfg.boost and self.active and self.target_grade is not None:
            target = self.trainer_grade()
            step = target - self.target_grade if target is not None else 0.0
            if abs(step) >= BOOST_MIN_STEP:
                self.boost_grade = min(max(target + BOOST_FACTOR * step, MIN_GRADE), MAX_GRADE)
                self.boost_until = self.clock() + BOOST_TIME

    def set_native_ratio(self, ratio: float | None) -> bool:
        """Native mode: the gear ratio Zwift has chosen (0 or None = none); True if it changed."""
        ratio = ratio or None
        if not self.cfg.native or ratio == self.native_ratio:
            return False
        self.native_ratio = ratio
        self.gear = (min(range(len(self.ratios)), key=lambda i: abs(self.ratios[i] - ratio)) + 1
                     if ratio else self.neutral_gear())
        self._impulse()
        return True

    def set_simulation(self, wind: float | None = None, grade: float | None = None,
                       crr: float | None = None, cw: float | None = None) -> None:
        """Native mode: the road from Zwift's own service. A message may carry only some values
        (the keep-alive carries only the grade); the others stay as they were."""
        old = self.sim or (0.0, 0.0, 0.004, 0.51)
        self.sim = tuple(new if new is not None else was
                         for new, was in zip((wind, grade, crr, cw), old))  # type: ignore[assignment]
        self.erg = False

    @property
    def boosting(self) -> bool:
        return self.clock() < self.boost_until

    def action(self, channel: int, long: bool) -> int:
        """Gear change for a press of D-Fly channel `channel` (1-based)."""
        step = ACTIONS.get(self.cfg.buttons.get(str(channel), "none"), 0)
        return step * (LONG_PRESS_GEARS if long else 1)

    def command(self, channel: int) -> str:
        """What channel `channel` is set to: "down", "up", "dictate" or "none"."""
        return self.cfg.buttons.get(str(channel), "none")

    def trainer_grade(self) -> float | None:
        if self.sim is None:
            return None
        wind, grade, crr, cw = self.sim
        if not self.on:
            return grade
        return virtual_grade(grade, self.speed_kmh, self.k, self.mass, crr, cw, wind)

    def rewrite(self, data: bytes) -> bytes:
        """Control point write from Zwift -> what goes to the trainer."""
        if not data:
            return data
        if data[0] == OP_SET_TARGET_POWER:
            self.erg = True
        elif data[0] == OP_SET_SIMULATION and len(data) >= SIM.size:
            _op, wind, grade, crr, cw = SIM.unpack_from(data)
            self.erg = False
            self.sim = (wind / 1000, grade / 100, crr / 10000, cw / 100)
            if self.on:
                return self.encode()
        return data

    def encode(self) -> bytes:
        """Simulation parameters with the grade for the current gear."""
        wind, _grade, crr, cw = self.sim  # type: ignore[misc]
        target = self.trainer_grade() or 0.0
        self.target_grade = target
        grade = self.boost_grade if self.on and self.boosting else target
        self.sent_grade = grade
        return SIM.pack(OP_SET_SIMULATION, round(wind * 1000), round(grade * 100), round(crr * 10000),
                        round(cw * 100))

    def needs_resend(self, now: float) -> bool:
        """After a speed change: is the grade for the current gear off by enough to send again?"""
        if not self.active or self.sent_grade is None or now - self.sent_at < RESEND_INTERVAL or self.boosting:
            return False
        grade = self.trainer_grade()
        return grade is not None and abs(grade - self.sent_grade) >= RESEND_STEP

    def status(self) -> dict:
        grade = self.trainer_grade()
        ratio = self.native_ratio or self.ratios[self.gear - 1]
        return {"enabled": self.cfg.enabled, "native": self.cfg.native, "gear": self.gear, "gears": self.gears,
                "ratio": ratio, "ratios": list(self.ratios), "neutral": self.neutral_gear(),
                "erg": self.erg, "zwift": self.sim is not None,
                "zwift_grade": None if self.sim is None else round(self.sim[1], 2),
                "trainer_grade": None if grade is None else round(grade, 2),
                "speed_kmh": round(self.speed_kmh, 1), "config": self.cfg.to_dict()}
