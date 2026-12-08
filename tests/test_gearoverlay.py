"""Gear display over Zwift: settings and the KWin script that places the window."""

import pytest

from tretlager.core import bridgectl, gearoverlay, paths


@pytest.fixture(autouse=True)
def state_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "STATE", tmp_path)


def test_defaults_and_validation():
    assert gearoverlay.settings() == {"overlay": True, "corner": "left"}
    gearoverlay.set_option("corner", "bottom-left")
    gearoverlay.set_option("corner", "middle")
    gearoverlay.set_option("overlay", "yes")
    gearoverlay.set_option("overlay", False)
    assert gearoverlay.settings() == {"overlay": False, "corner": "bottom-left"}


@pytest.mark.parametrize("corner,x,y", [
    ("left", "z.x + 24", "z.y + Math.round(z.height * 0.25)"),
    ("top-right", "z.x + z.width - w.width - 24", "z.y + 96"),
    ("bottom-left", "z.x + 24", "z.y + z.height - w.height - 24"),
])
def test_script_places_window_in_corner(corner, x, y):
    js = gearoverlay.script(corner)
    assert f"const x = {x};" in js and f"const y = {y};" in js
    assert '"Tretlager Gear"' in js and "keepAbove = true" in js and "zwiftapp.exe" in js


def test_signed_argument_for_shift():
    assert bridgectl._gvariant(bridgectl.Int32(-2)) == "int32 -2"
    assert bridgectl._gvariant(3) == "uint32 3"


def test_voice_box_sits_below_the_gear_display():
    js = gearoverlay.script("left", gearoverlay.VOICE_TITLE, gearoverlay.VOICE_BELOW)
    assert '"Tretlager Voice"' in js and "Tretlager Gear" not in js
    assert f"Math.round(z.height * 0.25) + {gearoverlay.VOICE_BELOW};" in js
