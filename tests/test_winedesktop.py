"""Wine virtual desktop with two or more monitors (core/winedesktop.py, docs/virtual-desktop.md)."""

import subprocess

from tretlager.core import launch, winedesktop
from tretlager.core.winedesktop import Monitor

EDP = Monitor("eDP-1", 276, 2100, 2880, 1800, primary=True)
HDMI = Monitor("HDMI-A-1", 0, 0, 3360, 2100)


def test_one_monitor_starts_directly():
    assert winedesktop.choose("auto", [EDP], None) is None
    assert winedesktop.choose("auto", [], "eDP-1") is None


def test_two_monitors_use_the_remembered_one():
    assert winedesktop.choose("auto", [EDP, HDMI], "HDMI-A-1") == HDMI


def test_unknown_remembered_monitor_falls_back_to_the_primary():
    assert winedesktop.choose("auto", [HDMI, EDP], "DP-3") == EDP
    assert winedesktop.choose("auto", [HDMI, Monitor("DP-1", 3360, 0, 1920, 1080)], None) == HDMI


def test_modes_override_the_count():
    assert winedesktop.choose("direct", [EDP, HDMI], "HDMI-A-1") is None
    assert winedesktop.choose("desktop", [EDP], None) == EDP


def test_mode_setting():
    winedesktop.set_mode("direct")
    assert winedesktop.mode() == "direct"
    winedesktop.set_mode("nonsense")
    assert winedesktop.mode() == "direct"
    winedesktop.set_mode("auto")


def _recorder():
    calls = []

    def run(cmd):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)
    return calls, run


def test_apply_sets_name_and_size():
    calls, run = _recorder()
    winedesktop.apply(run, HDMI)
    assert ["wine", "reg", "add", winedesktop.EXPLORER + r"\Desktops", "/v", "Zwift", "/t", "REG_SZ",
            "/d", "3360x2100", "/f"] in calls
    assert calls[-1] == ["wine", "reg", "add", winedesktop.EXPLORER, "/v", "Desktop", "/t", "REG_SZ", "/d", "Zwift", "/f"]


def test_apply_none_removes_the_desktop():
    calls, run = _recorder()
    winedesktop.apply(run, None)
    assert calls == [["wine", "reg", "delete", winedesktop.EXPLORER, "/v", "Desktop", "/f"]]


def test_kwin_scripts_know_the_desktop_window():
    assert winedesktop.TITLE in launch.ZWIFT_WINDOW
    script = launch.maximize_script("HDMI-A-1")
    assert "w.noBorder = true" in script and "w.fullScreen = false" in script
    assert "setMaximize(true, true)" in script  # Zwift's own window as before
    assert "w.stackingOrderChanged.connect(arrange)" in launch.WATCH_SCRIPT
    assert "workspace.stackingOrderChanged" not in launch.WATCH_SCRIPT  # not in KWin 6.7
    assert "Tretlager Gear" in launch.WATCH_SCRIPT


def test_fill_helper_is_bundled():
    assert winedesktop.FILL_SRC.exists()
    assert "SetWindowPos" in winedesktop.FILL_SRC.read_text()
