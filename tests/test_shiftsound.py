import wave

import pytest

from tretlager.core import paths, shiftsound


@pytest.fixture(autouse=True)
def state_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "STATE", tmp_path)


def st(gear, gears=24, enabled=True):
    return {"enabled": enabled, "gear": gear, "gears": gears}


def test_direction_and_multi_shift():
    assert shiftsound.clip_for(st(12), st(13)) == "up-1"
    assert shiftsound.clip_for(st(12), st(11)) == "down-1"
    assert shiftsound.clip_for(st(12), st(15)) == "up-3"
    assert shiftsound.clip_for(st(3), st(1)) == "down-3"  # long press, stopped at the end


def test_no_sound_without_a_real_shift():
    assert shiftsound.clip_for(st(12), st(12)) is None
    assert shiftsound.clip_for({}, st(12)) is None                       # first status after start
    assert shiftsound.clip_for(st(12, enabled=False), st(12)) is None   # just switched on
    assert shiftsound.clip_for(st(12), st(13, enabled=False)) is None
    assert shiftsound.clip_for(st(12, gears=24), st(9, gears=18)) is None  # other preset


def test_settings_defaults_and_validation():
    assert shiftsound.settings() == {"enabled": True, "volume": 60}
    shiftsound.set_option("enabled", False)
    shiftsound.set_option("volume", 85.4)
    assert shiftsound.settings() == {"enabled": False, "volume": 85}
    shiftsound.set_option("volume", 250)
    assert shiftsound.settings()["volume"] == 100
    shiftsound.set_option("enabled", "no")
    shiftsound.set_option("volume", True)
    shiftsound.set_option("other", 1)
    assert shiftsound.settings() == {"enabled": False, "volume": 100}


def test_sounds_are_shipped():
    for clip in shiftsound.CLIPS:
        with wave.open(str(shiftsound.path(clip))) as w:
            assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == 48000
            assert 0.3 < w.getnframes() / 48000 < 1.2
