"""Gear display over the Zwift window (virtual shifting).

Zwift does not show the virtual gear: it knows nothing about it. Tretlager shows a small window
(GearOverlay.qml) in a corner of the Zwift window. Under Wayland an application cannot place
its own window or keep it on top, so a KWin script does that: it keeps the window above the
others, out of the task bar and the window switcher, and follows the Zwift window when it moves.

Settings in state.json ("gear_display"): overlay on/off and the position ("corner").
"""

from __future__ import annotations

import json
from typing import Callable

from . import launch, state

WINDOW_TITLE = "Tretlager Gear"
SCRIPT_NAME = "tretlager-gear"
# "left": left edge, just below Zwift's power panel – the one spot Zwift's HUD leaves free.
# The corners stay for other layouts; top right covers Zwift's minimap.
CORNERS = ("left", "top-right", "top-left", "bottom-right", "bottom-left")
DEFAULTS = {"overlay": True, "corner": "left"}
# Distance from the edges of the Zwift window, in pixels. At the top Zwift draws its own bar.
MARGIN = 24
TOP = 96
# Zwift scales its HUD with the window height; the power panel ends at about a fifth of it.
BELOW_POWER = 0.25


def settings() -> dict:
    raw = state.load().get("gear_display", {})
    out = dict(DEFAULTS)
    if isinstance(raw.get("overlay"), bool):
        out["overlay"] = raw["overlay"]
    if raw.get("corner") in CORNERS:
        out["corner"] = raw["corner"]
    return out


def set_option(name: str, value) -> None:
    if name == "overlay" and isinstance(value, bool) or name == "corner" and value in CORNERS:
        state.update("gear_display", **{name: value})


def script(corner: str, title: str = WINDOW_TITLE, below: int = 0) -> str:
    """KWin script: keep the window `title` above the Zwift window, in `corner`, `below` pixels lower
    (the voice chat box sits under the gear display)."""
    right = "right" in corner
    top = "top" in corner
    if corner == "left":
        y = f"z.y + Math.round(z.height * {BELOW_POWER})" + (f" + {below}" if below else "")
    elif top:
        y = f"z.y + {TOP}"
    else:
        y = f"z.y + z.height - w.height - {MARGIN}"
    return f"""
const isZwift = {launch.ZWIFT_WINDOW};
const isGear = (w) => w.caption === {json.dumps(title)};
function place() {{
    const zwift = workspace.windowList().find(isZwift);
    for (const w of workspace.windowList()) {{
        if (!isGear(w)) continue;
        w.keepAbove = true;
        w.skipTaskbar = true;
        w.skipPager = true;
        w.skipSwitcher = true;
        if (!zwift) continue;
        const z = zwift.clientGeometry;
        const x = {"z.x + z.width - w.width - " + str(MARGIN) if right else "z.x + " + str(MARGIN)};
        const y = {y};
        if (w.x !== x || w.y !== y) {{
            w.frameGeometry = {{x: x, y: y, width: w.width, height: w.height}};
        }}
    }}
}}
function watch(w) {{
    if (isZwift(w)) w.frameGeometryChanged.connect(place);
    if (isZwift(w) || isGear(w)) place();
}}
workspace.windowList().forEach(watch);
workspace.windowAdded.connect(watch);
"""


def available() -> bool:
    """Only under KWin: elsewhere nobody places the window over Zwift."""
    return launch.kwin_available()


def show(corner: str, log: Callable[[str], None]) -> bool:
    return launch.run_kwin_script(SCRIPT_NAME, script(corner), log, keep=True)


def hide() -> None:
    launch.unload_kwin_script(SCRIPT_NAME)


# Voice chat box (VoiceOverlay.qml): same mechanism, on the left below the gear display.
VOICE_TITLE = "Tretlager Voice"
VOICE_SCRIPT = "tretlager-voice"
VOICE_BELOW = 110


def show_voice(log: Callable[[str], None]) -> bool:
    return launch.run_kwin_script(VOICE_SCRIPT, script("left", VOICE_TITLE, VOICE_BELOW), log, keep=True)


def hide_voice() -> None:
    launch.unload_kwin_script(VOICE_SCRIPT)
