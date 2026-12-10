"""Zwift in a Wine virtual desktop when there are two or more monitors (docs/virtual-desktop.md).

Tretlager sets `UseXRandR=N` so that Zwift cannot change the resolution. Without XRandR, Wine
reads a wrong monitor list with two monitors: on tinytin both came out as `0,0 1680x1050`, the
second one a copy of the first (2026-12-10). Mouse clicks then only reach Zwift while its window
happens to lie inside that one rectangle; the keyboard is not affected. `UseXRandR=Y` crashed
Zwift. In a Wine virtual desktop Wine sees one monitor of the desktop's size, and the mouse
position is relative to the desktop window, whatever the layout: clicks work on every monitor.

The desktop gets the size of the monitor Zwift is going to run on (in X11 pixels, as XWayland
reports them via RandR), the remembered one or the primary one. Inside the desktop Wine draws
Zwift's Windows caption itself, and Zwift keeps the size it chose; ZwiftFill.exe removes the
caption and fills the desktop (FULLSCREEN=1 in Zwift's own settings would change the desktop's
resolution, exactly what UseXRandR=N is there to prevent). Under KWin the desktop window then
lies borderless over the whole monitor, above the panel, without real fullscreen, so the gear
display stays visible (launch.WATCH_SCRIPT).

Setting in state.json ("window.mode"): auto (default: a desktop with two or more monitors),
desktop (always), direct (never, as before).
"""

from __future__ import annotations

import ctypes
import ctypes.util
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import state

MODES = ("auto", "desktop", "direct")
NAME = "Zwift"
TITLE = f"{NAME} - Wine Desktop"  # the X11 window title Wine gives the desktop (measured, Wine 11.20)
EXPLORER = r"HKCU\Software\Wine\Explorer"
FILL_SRC = Path(__file__).resolve().parent.parent / "data" / "ZwiftFill.cs"


@dataclass(frozen=True)
class Monitor:
    name: str
    x: int
    y: int
    width: int
    height: int
    primary: bool = False

    @property
    def size(self) -> str:
        return f"{self.width}x{self.height}"


def mode() -> str:
    value = state.load().get("window", {}).get("mode", "auto")
    return value if value in MODES else "auto"


def set_mode(value: str) -> None:
    if value in MODES:
        state.update("window", mode=value)


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("name", ctypes.c_ulong), ("primary", ctypes.c_int), ("automatic", ctypes.c_int),
                ("noutput", ctypes.c_int), ("x", ctypes.c_int), ("y", ctypes.c_int),
                ("width", ctypes.c_int), ("height", ctypes.c_int), ("mwidth", ctypes.c_int),
                ("mheight", ctypes.c_int), ("outputs", ctypes.c_void_p)]


def monitors(display: str | None = None) -> list[Monitor]:
    """The active monitors of the X server Wine uses (RandR 1.5), in X11 pixels.
    Empty if there is no X display or no RandR: then Tretlager starts Zwift as before."""
    xlib, xrandr = ctypes.util.find_library("X11"), ctypes.util.find_library("Xrandr")
    if not xlib or not xrandr:
        return []
    x, r = ctypes.CDLL(xlib), ctypes.CDLL(xrandr)
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x.XDefaultRootWindow.restype = ctypes.c_ulong
    x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x.XGetAtomName.restype = ctypes.c_void_p
    x.XGetAtomName.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    x.XFree.argtypes = [ctypes.c_void_p]
    x.XCloseDisplay.argtypes = [ctypes.c_void_p]
    r.XRRGetMonitors.restype = ctypes.POINTER(_MonitorInfo)
    r.XRRGetMonitors.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    r.XRRFreeMonitors.argtypes = [ctypes.c_void_p]
    dpy = x.XOpenDisplay(display.encode() if display else None)
    if not dpy:
        return []
    try:
        count = ctypes.c_int()
        info = r.XRRGetMonitors(dpy, x.XDefaultRootWindow(dpy), 1, ctypes.byref(count))
        if not info:
            return []
        out = []
        for i in range(count.value):
            m = info[i]
            p = x.XGetAtomName(dpy, m.name)
            name = ctypes.string_at(p).decode(errors="replace") if p else f"monitor{i}"
            if p:
                x.XFree(p)
            out.append(Monitor(name, m.x, m.y, m.width, m.height, bool(m.primary)))
        r.XRRFreeMonitors(info)
        return out
    finally:
        x.XCloseDisplay(dpy)


def choose(how: str, mons: list[Monitor], remembered: str | None) -> Monitor | None:
    """The monitor whose size the desktop gets, or None for the direct start."""
    if how == "direct" or not mons or how == "auto" and len(mons) < 2:
        return None
    return (next((m for m in mons if m.name == remembered), None)
            or next((m for m in mons if m.primary), None) or mons[0])


def target() -> Monitor | None:
    """The choice for this start: setting, monitors of the X display, remembered monitor."""
    return choose(mode(), monitors(), state.load().get("window", {}).get("output"))


def apply(run: Callable[[list[str]], subprocess.CompletedProcess], mon: Monitor | None) -> None:
    """Switch the prefix's virtual desktop on (in the size of `mon`) or off (None).
    `run` runs a Wine command in the prefix. Done on every start and after the ride, so that a
    desktop never stays switched on by accident (Zwift updates also go through the launcher)."""
    if mon is None:
        run(["wine", "reg", "delete", EXPLORER, "/v", "Desktop", "/f"])
        return
    run(["wine", "reg", "add", EXPLORER + r"\Desktops", "/v", NAME, "/t", "REG_SZ", "/d", mon.size, "/f"])
    run(["wine", "reg", "add", EXPLORER, "/v", "Desktop", "/t", "REG_SZ", "/d", NAME, "/f"])
