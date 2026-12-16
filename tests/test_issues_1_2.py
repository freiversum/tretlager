"""GitHub issues #1 (sensor scan) and #2 (start fails with UnicodeDecodeError)."""

import asyncio
import subprocess
import sys

import pytest

from tretlager.core import applog, bridgectl, launch

# Finnish column header as a Windows codepage writes it: "ä" is the byte 0x84, invalid in UTF-8
TASKLIST = (b"Prosessin nimi      PID  K\x84ytt\x94\r\n"
            b"ZwiftLauncher.exe   123  Console\r\n")


def test_tasklist_in_windows_codepage():
    def run(_cmd, **kw):
        emit = f"import sys; sys.stdout.buffer.write({TASKLIST!r})"
        return subprocess.run([sys.executable, "-c", emit], **kw)

    assert launch.wine_tasks({}, run=run) == {"ZwiftLauncher.exe": 123}


def test_gdbus_messages_untranslated():
    seen = {}

    def run(cmd, **kw):
        seen.update(kw["env"])
        return subprocess.CompletedProcess(cmd, 0, "(true,)\n", "")

    bridgectl._call("SetLocalOnly", True, run=run)
    assert seen["LC_ALL"] == "C.UTF-8" and seen["LANGUAGE"] == "C"


@pytest.mark.parametrize("stderr,text", [
    ("Error: GDBus.Error:de.linuxundich.Tretlager.Error.ScanTimeout: Bluetooth scan did not finish",
     "search does not respond"),
    ("Error: GDBus.Error:org.bluez.Error.NotReady: No powered Bluetooth adapters found", "switched off"),
])
def test_scan_errors_have_a_sentence(stderr, text):
    assert text in bridgectl.describe_dbus_error(stderr)


@pytest.mark.parametrize("raw", [
    "[org.freedesktop.DBus.Error.TimedOut] Failed to activate service 'org.bluez': timed out",
    "No powered Bluetooth adapters found. Turn on Bluetooth and try again.",
])
def test_bluez_not_running_is_bluetooth_off(raw):
    pytest.importorskip("bleak")
    from tretlager.bridge import device
    assert "Bluetooth is off" in device.describe_error(RuntimeError(raw))[0]


def test_hanging_scan_ends_with_an_error(monkeypatch):
    pytest.importorskip("bleak")
    from dbus_fast import DBusError
    from tretlager.bridge import service

    class Scanner:
        @staticmethod
        async def discover(**_kw):
            await asyncio.sleep(3600)

    async def adapters():
        return "hci0 powered=True discovering=False"

    class Self:
        hci = ""
        scanning = False
        _discover = service.Bridge._discover
        _scan = service.Bridge._scan

        def _mark_dirty(self):
            pass

    monkeypatch.setattr(service, "BleakScanner", Scanner)
    monkeypatch.setattr(service.adapters, "describe", adapters)
    monkeypatch.setattr(service, "SCAN_MARGIN", -2.9)  # 3 s scan, limit after 0.1 s
    bridge = Self()
    scan = getattr(service.Bridge.Scan, "__wrapped__", service.Bridge.Scan)  # behind @method()
    with pytest.raises(DBusError) as error:
        asyncio.run(scan(bridge, 3))
    assert error.value.type.endswith("ScanTimeout") and not bridge.scanning


def test_where_names_the_line_without_the_message():
    try:
        b"\x84".decode("utf-8")
    except UnicodeDecodeError as e:
        spot = applog.where(e)
    assert spot.startswith("test_issues_1_2.py:") and "0x84" not in spot
