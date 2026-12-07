"""Gear display over the Zwift window (virtual shifting).

Zwift does not show the virtual gear: it knows nothing about it. Tretlager shows a small window
(GearOverlay.qml) in a corner of the Zwift window. Under Wayland an application cannot place
its own window or keep it on top, so a KWin script does that: it keeps the window above the
others, out of the task bar and the window switcher, and follows the Zwift window when it moves.

Settings in state.json ("gear_display"): overlay on/off and the corner.
"""

from __future__ import annotations

import json
from typing import Callable

from . import launch, state

WINDOW_TITLE = "Tretlager Gear"
SCRIPT_NAME = "tretlager-gear"
CORNERS = ("top-right", "top-left", "bottom-right", "bottom-left")
DEFAULTS = {"overlay": True, "corner": "top-right"}
# Distance from the edges of the Zwift window, in pixels. At the top Zwift draws its own bar.
MARGIN = 24
TOP = 96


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


def script(corner: str) -> str:
    """KWin script: keep the gear window above the Zwift window, in `corner`."""
    right = "right" in corner
    top = "top" in corner
    return f"""
const isZwift = {launch.ZWIFT_WINDOW};
const isGear = (w) => w.caption === {json.dumps(WINDOW_TITLE)};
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
        const y = {"z.y + " + str(TOP) if top else "z.y + z.height - w.height - " + str(MARGIN)};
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
