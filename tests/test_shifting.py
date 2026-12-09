"""Virtual shifting: gear table, physics, rewriting of Zwift's commands, Di2 D-Fly decoding."""

import struct

import pytest

from tretlager.bridge import di2, shifting
from tretlager.bridge.shifting import Shifter, ShiftingConfig


def sim(grade: float, wind: float = 0.0, crr: float = 0.004, cw: float = 0.51) -> bytes:
    return shifting.SIM.pack(0x11, round(wind * 1000), round(grade * 100), round(crr * 10000), round(cw * 100))


def grade_of(data: bytes) -> float:
    return shifting.SIM.unpack_from(data)[2] / 100


# --- gear table and physics ---

def test_presets_keep_the_curve():
    assert shifting.table("standard") == shifting.STANDARD
    compact = shifting.table("compact")
    assert compact[0] == 1.0 and compact[-1] == 4.0 and len(compact) == 24
    assert compact == sorted(compact)
    assert shifting.table("nonsense") == shifting.STANDARD


def test_neutral_gear_matches_real_gear():
    s = Shifter(ShiftingConfig(enabled=True, chainring=50, cog=17))  # 2.94
    assert s.ratios[s.neutral_gear() - 1] == 3.03
    assert s.gear == s.neutral_gear()


def test_virtual_grade_k1_is_zwift_grade():
    for g in (-5, 0, 3, 8):
        assert shifting.virtual_grade(g, 30, 1.0, 85, 0.004, 0.51) == pytest.approx(g, abs=0.01)


def test_virtual_grade_harder_gear_more_grade_also_on_the_flat():
    easy = shifting.virtual_grade(0, 30, 0.8, 85, 0.004, 0.51)
    hard = shifting.virtual_grade(0, 30, 1.2, 85, 0.004, 0.51)
    assert easy < 0 < hard


def test_virtual_grade_clamped():
    assert shifting.virtual_grade(10, 40, 2.0, 85, 0.004, 0.51) == shifting.MAX_GRADE
    assert shifting.virtual_grade(-8, 40, 0.3, 85, 0.004, 0.51) == shifting.MIN_GRADE


def test_standstill_scales_the_climb():
    # without speed only gravity and rolling resistance count: grade roughly times k
    assert shifting.virtual_grade(4, 0, 1.5, 85, 0.004, 0.51) == pytest.approx(6.2, abs=0.2)


# --- rewriting Zwift's control point writes ---

def test_off_passes_through():
    s = Shifter(ShiftingConfig(enabled=False))
    data = sim(3.0)
    assert s.rewrite(data) is data
    assert s.sim == pytest.approx((0.0, 3.0, 0.004, 0.51))


def test_on_rewrites_grade_only():
    s = Shifter(ShiftingConfig(enabled=True))
    s.speed_kmh = 30
    s.shift(4)
    out = s.rewrite(sim(2.0, wind=1.5))
    assert out[0] == 0x11 and len(out) == 7
    assert out[1:3] == struct.pack("<h", 1500) and out[5:] == bytes([40, 51])
    assert grade_of(out) > 2.0


def test_erg_rests_and_resumes():
    s = Shifter(ShiftingConfig(enabled=True))
    s.rewrite(sim(2.0))
    assert s.active
    target = bytes([0x05, 0xC8, 0x00])
    assert s.rewrite(target) is target
    assert s.erg and not s.active
    s.rewrite(sim(1.0))
    assert not s.erg and s.active


def test_other_commands_untouched():
    s = Shifter(ShiftingConfig(enabled=True))
    for data in (bytes([0x00]), bytes([0x07]), bytes([0x11, 0x00])):
        assert s.rewrite(data) is data


def test_shift_limits_and_buttons():
    s = Shifter(ShiftingConfig(enabled=True))
    assert s.shift(-100) and s.gear == 1
    assert not s.shift(-1)
    assert s.action(1, False) == -1 and s.action(2, True) == 3 and s.action(3, False) == 0


def test_resend_after_speed_change():
    s = Shifter(ShiftingConfig(enabled=True))
    s.speed_kmh = 20
    s.shift(6)
    s.rewrite(sim(1.0))
    s.sent_at = 100.0
    assert not s.needs_resend(100.5)  # too soon
    s.speed_kmh = 40
    assert s.needs_resend(103.0)


def test_config_validation():
    cfg = ShiftingConfig.from_dict({"enabled": True, "preset": "wide", "cog": 3, "mass": "x",
                                    "buttons": {"1": "up", "2": "explode"}})
    assert cfg.enabled and cfg.preset == "wide" and cfg.cog == 9 and cfg.mass == 85
    assert cfg.buttons == {"1": "up", "2": "up", "3": "none", "4": "none"}  # unknown action ignored
    assert ShiftingConfig.from_dict(cfg.to_dict()) == cfg


# --- Di2 D-Fly reports ---

def test_first_report_of_link_carries_press():
    d = di2.DflyDecoder()
    assert d.feed(bytes([0x20, 0x11, 0xF0, 0xF0, 0xF0])) == [(1, "short")]


def test_later_first_report_is_only_the_state():
    d = di2.DflyDecoder()
    assert d.feed(bytes([0x25, 0x13, 0xF0, 0xF0, 0xF0])) == []
    assert d.feed(bytes([0x26, 0x13, 0x14, 0xF0, 0xF0])) == [(2, "short")]


def test_each_short_press_counts():
    d = di2.DflyDecoder()
    d.feed(bytes([0x30, 0x10, 0x10, 0xF0, 0xF0]))
    assert d.feed(bytes([0x31, 0x11, 0x10, 0xF0, 0xF0])) == [(1, "short")]
    assert d.feed(bytes([0x32, 0x42, 0x10, 0xF0, 0xF0])) == [(1, "short")]  # quick follow-up


def test_long_press_then_held():
    d = di2.DflyDecoder()
    d.feed(bytes([0x30, 0x00, 0x00, 0xF0, 0xF0]))
    assert d.feed(bytes([0x31, 0x00, 0x21, 0xF0, 0xF0])) == [(2, "long")]
    assert d.feed(bytes([0x32, 0x00, 0x12, 0xF0, 0xF0])) == []  # still held
    assert d.feed(bytes([0x33, 0x00, 0x03, 0xF0, 0xF0])) == []  # released
    assert d.feed(bytes([0x34, 0x00, 0x14, 0xF0, 0xF0])) == [(2, "short")]


def test_reset_on_new_link():
    d = di2.DflyDecoder()
    d.feed(bytes([0x30, 0x11, 0xF0]))
    d.reset()
    assert d.feed(bytes([0x20, 0x11, 0xF0])) == [(1, "short")]


# --- shift impulse ---

class Clock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


def test_impulse_overdoes_the_step_then_settles():
    clock = Clock()
    s = Shifter(ShiftingConfig(enabled=True, boost=True), clock=clock)
    s.speed_kmh = 30
    first = grade_of(s.rewrite(sim(1.0)))
    assert not s.boosting                      # Zwift's write alone is no shift
    s.shift(2)
    target = s.trainer_grade()
    boosted = grade_of(s.encode())
    assert s.boosting
    assert boosted == pytest.approx(target + (target - first), abs=0.01)
    s.sent_at = clock.now - 10
    s.speed_kmh = 40
    assert not s.needs_resend(clock.now)       # no resend while the impulse runs
    s.speed_kmh = 30
    clock.now += 0.5
    assert grade_of(s.rewrite(sim(1.0))) == pytest.approx(boosted, abs=0.01)  # Zwift keeps it
    clock.now += shifting.BOOST_TIME
    assert not s.boosting
    assert grade_of(s.encode()) == pytest.approx(target, abs=0.01)


def test_impulse_both_directions_and_clamped():
    clock = Clock()
    s = Shifter(ShiftingConfig(enabled=True, boost=True), clock=clock)
    s.speed_kmh = 20
    first = grade_of(s.rewrite(sim(2.0)))
    s.shift(-3)
    target = s.trainer_grade()
    assert target < first and grade_of(s.encode()) < target   # easier: overdone downwards
    clock.now += shifting.BOOST_TIME
    s.encode()
    s.rewrite(sim(14.0))
    s.shift(9)
    assert grade_of(s.encode()) == shifting.MAX_GRADE


def test_no_impulse_when_off_or_in_erg():
    clock = Clock()
    s = Shifter(ShiftingConfig(enabled=True, boost=False), clock=clock)
    s.speed_kmh = 30
    s.rewrite(sim(1.0))
    s.shift(2)
    assert not s.boosting
    s.cfg.boost = True
    s.rewrite(bytes([0x05, 200, 0]))  # ERG
    s.shift(2)
    assert not s.boosting


def test_boost_setting_round_trip():
    cfg = ShiftingConfig.from_dict({"boost": True})
    assert cfg.boost and cfg.to_dict()["boost"] is True
    assert ShiftingConfig.from_dict({"boost": "yes"}).boost is False
