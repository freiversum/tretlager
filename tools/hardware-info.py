#!/usr/bin/env python3
"""Print the hardware and software Tretlager runs on, to paste into a mail or an issue.

    python3 hardware-info.py

Standard library only, changes nothing, sends nothing. It reads the computer's model, CPU, RAM,
graphics, the Bluetooth adapter, the distribution, Tretlager's version and the sensors Tretlager
has used (from its bridge settings and bridge.log). No Bluetooth addresses, no host name, no user
name, no account data: read the output once before you send it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

APP_ID = "de.linuxundich.Tretlager"
MAC = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")


def read(path: str | Path) -> str:
    try:
        return Path(path).read_text(errors="replace").strip()
    except OSError:
        return ""


def run(*cmd: str) -> str:
    if not shutil.which(cmd[0]):
        return ""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def clean(text: str) -> str:
    """Remove what must not leave the computer: Bluetooth addresses and the home folder."""
    text = MAC.sub("<address>", text)
    return text.replace(str(Path.home()), "~")


def os_name() -> str:
    for line in read("/etc/os-release").splitlines():
        if line.startswith("PRETTY_NAME="):
            return line.split("=", 1)[1].strip('"')
    return "unknown"


def computer() -> str:
    vendor = read("/sys/class/dmi/id/sys_vendor")
    product = read("/sys/class/dmi/id/product_name")
    version = read("/sys/class/dmi/id/product_version")
    board = read("/sys/class/dmi/id/board_name")
    text = " ".join(x for x in (vendor, product) if x)
    if version and version not in product and not re.search(r"not applicable|default|none|^\W*$", version, re.I):
        text += f" ({version})"
    if board and board not in text:
        text += f", board {board}" if text else f"board {board}"
    return text or "unknown"


def cpu() -> str:
    for line in read("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            return re.sub(r"\s+", " ", line.split(":", 1)[1].strip())
    return "unknown"


def ram() -> str:
    for line in read("/proc/meminfo").splitlines():
        if line.startswith("MemTotal:"):
            return f"{round(int(line.split()[1]) / 1024 / 1024)} GB"
    return "unknown"


def graphics() -> list[str]:
    out = []
    for line in run("lspci", "-nn").splitlines():
        if re.search(r"VGA|3D controller|Display controller", line):
            out.append(line.split(" ", 1)[1] if " " in line else line)
    nvidia = read("/proc/driver/nvidia/version").splitlines()
    if nvidia:
        m = re.search(r"Kernel Module\s+(\S+)", nvidia[0])
        out.append(f"NVIDIA driver {m.group(1) if m else nvidia[0]}")
    return out or ["unknown (lspci not installed?)"]


def bluetooth() -> list[str]:
    out = []
    for hci in sorted(Path("/sys/class/bluetooth").glob("hci*")):
        if not re.fullmatch(r"hci\d+", hci.name) or not (hci / "device").exists():
            continue
        info = {}
        for d in (hci / "device", hci / "device" / ".."):
            for key in ("idVendor", "idProduct", "manufacturer", "product"):
                value = read(d / key)
                if value and key not in info:
                    info[key] = value
        usb = f"{info['idVendor']}:{info['idProduct']}" if "idVendor" in info else "not USB (built in)"
        name = " ".join(x for x in (info.get("manufacturer"), info.get("product")) if x)
        out.append(f"{hci.name}: {name + ' ' if name else ''}[{usb}]")
    version = run("bluetoothd", "--version") or run("/usr/libexec/bluetooth/bluetoothd", "--version") \
        or run("/usr/lib/bluetooth/bluetoothd", "--version")
    if version:
        out.append(f"BlueZ {version}")
    return out or ["no adapter found"]


def tretlager_dirs() -> list[Path]:
    home = Path.home()
    flatpak = home / ".var/app" / APP_ID
    dirs = [flatpak, home]
    return [d for d in dirs if d.exists()]


def tretlager_version() -> str:
    text = run("flatpak", "info", APP_ID)
    ver = re.search(r"Version:\s*(\S+)", text)
    commit = re.search(r"Commit:\s*(\S{7})", text)
    if ver:
        return f"{ver.group(1)} (Flatpak, build {commit.group(1) if commit else '?'})"
    return "not installed as Flatpak"


def find(*relative: str) -> Path | None:
    for base in tretlager_dirs():
        for rel in relative:
            if (base / rel).exists():
                return base / rel
    return None


def sensors() -> list[str]:
    seen: dict[str, str] = {}  # label -> detail
    settings = find("config/tretlager/bridge.json", ".config/tretlager/bridge.json")
    if settings:
        try:
            for dev in json.loads(settings.read_text()).get("devices", []):
                seen[f"{dev.get('role', '?')}: {dev.get('name') or '?'}"] = "saved in the bridge settings"
        except (OSError, ValueError):
            pass
    log = find(".local/state/tretlager/bridge.log", "state/tretlager/bridge.log")
    text = read(log) if log else ""
    for m in re.finditer(r"connected, services after \d+ s \(([^;]*); (.*)\)\s*$", text, re.M):
        seen[f"{m.group(1).split(',')[0].strip()} ({m.group(1).split(',')[-1].strip()})"] = m.group(2)
    for m in re.finditer(r'mDNS: "([^"]+)" announced', text):
        seen.setdefault(m.group(1), "announced to Zwift")
    return [f"{k}: {v}" for k, v in seen.items()] or ["no sensors found in Tretlager's files "
                                                       "(please write down trainer and strap by hand)"]


def zwift_version() -> str:
    state = find("state/tretlager/state.json", ".local/state/tretlager/state.json",
                 "data/tretlager/state.json", ".local/share/tretlager/state.json")
    if state:
        try:
            return json.loads(state.read_text()).get("game", {}).get("local") or "unknown"
        except (OSError, ValueError):
            pass
    return "unknown"


def main() -> None:
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "unknown")
    session = os.environ.get("XDG_SESSION_TYPE", "unknown")
    lines = [
        "Tretlager hardware report",
        "",
        f"Tretlager:   {tretlager_version()}",
        f"Zwift:       {zwift_version()}",
        f"System:      {os_name()}, kernel {os.uname().release}",
        f"Desktop:     {desktop} on {session}, language {os.environ.get('LANG', 'unknown')}",
        f"Computer:    {computer()}",
        f"CPU:         {cpu()}",
        f"RAM:         {ram()}",
        "Graphics:",
        *[f"  - {g}" for g in graphics()],
        "Bluetooth:",
        *[f"  - {b}" for b in bluetooth()],
        "Sensors Tretlager has used:",
        *[f"  - {s}" for s in sensors()],
    ]
    print(clean("\n".join(lines)))


if __name__ == "__main__":
    main()
