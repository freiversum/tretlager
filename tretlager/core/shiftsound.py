"""Shift sound: a short derailleur sound on every virtual shift, played by the interface.

The sounds in data/sounds/ are synthesised (tools/shift-sounds/), modelled on a Shimano Di2:
two clicks with the motor running between them; a harder gear sounds different from an easier
one, and a shift over several gears (long press) plays three shifts in a row.

Settings in state.json ("shift_sound"): on/off and the volume in percent.
"""
from __future__ import annotations

from pathlib import Path

from . import state

SOUND_DIR = Path(__file__).resolve().parent.parent / "data" / "sounds"
DEFAULTS = {"enabled": True, "volume": 60}
CLIPS = ("up-1", "up-3", "down-1", "down-3")


def settings() -> dict:
    raw = state.load().get("shift_sound", {})
    out = dict(DEFAULTS)
    if isinstance(raw.get("enabled"), bool):
        out["enabled"] = raw["enabled"]
    vol = raw.get("volume")
    if isinstance(vol, int) and not isinstance(vol, bool) and 0 <= vol <= 100:
        out["volume"] = vol
    return out


def set_option(name: str, value) -> None:
    if name == "enabled" and isinstance(value, bool):
        state.update("shift_sound", enabled=value)
    elif name == "volume" and isinstance(value, (int, float)) and not isinstance(value, bool):
        state.update("shift_sound", volume=max(0, min(100, int(round(value)))))


def path(clip: str) -> Path:
    return SOUND_DIR / f"shift-{clip}.wav"


def clip_for(before: dict, after: dict) -> str | None:
    """The sound for a change of the shifting status, or None (no shift, or not a real one).

    A higher gear number is a harder gear ("up"). Several gears at once (long press) get the
    multi-shift sound. A new gear count (other preset) or shifting just switched on is no shift.
    """
    if not (before.get("enabled") and after.get("enabled")):
        return None
    old, new = before.get("gear"), after.get("gear")
    if not isinstance(old, int) or not isinstance(new, int) or old == new:
        return None
    if before.get("gears") != after.get("gears"):
        return None
    direction = "up" if new > old else "down"
    return f"{direction}-{3 if abs(new - old) > 1 else 1}"
