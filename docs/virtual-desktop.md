# Zwift in a Wine virtual desktop with two or more monitors

Status: plan, 2026-12-10. Mockup: `docs/mockups/two-monitors.html`. Nothing is built yet.

## Problem

With a second monitor, mouse clicks do not reach Zwift; the keyboard works. Tests on tinytin,
2026-12-10, with an HDMI monitor at scale 1 and the panel at scale 2 (XWayland scale 2):

| Layout (X11 coordinates) | Zwift on | Clicks |
|---|---|---|
| HDMI +0+0, eDP +276+2100, eDP primary | eDP | no |
| eDP +0+0, HDMI +2880+0, eDP primary | eDP | yes (without restarting Zwift) |
| same | HDMI (moved) | no, the cursor disappears over the window |
| HDMI primary, same positions, Zwift not restarted | HDMI | no |
| same, Zwift restarted | HDMI | yes |
| original layout, `UseXRandR=Y` | HDMI | Zwift crashed when maximised, the next start crashed after 10 s |
| original layout, Wine virtual desktop 2560×1440 | eDP, then HDMI | yes on both |

Cause: Tretlager sets `UseXRandR=N` (and `UseXVidMode=N`) so that Zwift cannot change the
resolution. Without XRandR, Wine reads a wrong monitor list. A probe inside the running prefix
(EnumDisplayMonitors) showed `DISPLAY1 0,0 1680x1050 PRIMARY` and `DISPLAY2 0,0 1680x1050`, so
the second monitor is a copy of the first. `explorer` also logs "Changing DISPLAY2 display settings
returned -2". Clicks only arrive when the Zwift window happens to sit inside the one rectangle
Wine knows. That affects every layout with two monitors, not only mixed scaling.

## Approach

With more than one monitor, Tretlager starts Zwift in a Wine virtual desktop. Wine then sees
exactly one monitor of the desktop's size, and the mouse position is relative to the desktop
window, whatever the layout. With one monitor nothing changes.

1. **Detect the monitors** before the start: RandR monitors of the X server Wine uses
   (`XRRGetMonitors` via ctypes, like `core/x11window.py`). That works on Plasma and GNOME and
   gives sizes in X11 pixels, which is what the desktop size needs.
2. **Choose the target monitor**: the remembered one (`state.window.output`, already written by
   the KWin watch script), else the primary.
3. **Desktop size** = size of the target monitor in X11 pixels (tinytin: eDP 2880×1800,
   HDMI 3360×2100). Size for a maximised window instead: see the open decisions.
4. **Start**: set `HKCU\Software\Wine\Explorer` `Desktop=Tretlager` and
   `…\Explorer\Desktops` `Tretlager=WxH` before `wine start … ZwiftLauncher.exe`, remove both
   after the ride (and on the next start, in case Tretlager was killed). A named desktop gives the
   window a title of its own, so it is not mixed up with other Wine desktops.
   The command line form `explorer /desktop=…` was not tested.
5. **Find the window**: the visible X11 window is now Wine's desktop (`WM_CLASS explorer.exe`,
   title of the desktop), not `zwiftapp.exe`. Every place that looks for Zwift's window needs
   the alternative:
   - `launch.ZWIFT_WINDOW` (KWin: move to the remembered monitor, maximise, watch the monitor);
   - `gearoverlay.py` (placement next to Zwift's HUD, uses the same predicate);
   - `x11window.maximize` (GNOME);
   - Wristpilot `XTestSink` (watch remote: "Zwift running/focused", bring to front). This lives
     in the Wristpilot core: `find()` also matches the desktop title, then `tools/sync-tretlager.sh`.
6. **Keep `UseXRandR=N`**: the virtual desktop does not need XRandR, and `Y` crashed Zwift.
7. **Report**: one line in the log ("Two monitors: Zwift runs in its own Wine desktop on HDMI-A-1,
   3360×2100"), and a line in `core/report.py`.

## Open decisions (Christoph)

- **D1 Control**: fully automatic (mockup A), automatic with a choice in the Zwift card (B), or
  B plus a choice of monitor before the start (C).
- **D2 Window**: fullscreen on the target monitor (no title bar or panel, desktop size = monitor
  size; leaving it needs Alt+Tab or the Meta key), or maximised (title bar and panel stay; the
  desktop size has to match the work area minus the title bar, which Tretlager must compute
  before the start).
- **D3 Moving during the ride**: the desktop has a fixed size. Moved to a monitor of a different
  size, Zwift does not fill it until the next start. Accept that, or resize the desktop live?
  The test showed that a maximised desktop window did not make Zwift bigger; whether Wine 11
  resizes the virtual desktop with the window still needs checking.

## Checks before it counts as done

- Clicks in menus and in the ride on both monitors, in the layout that failed before.
- No resolution change on either monitor (the reason for `UseXRandR=N`).
- Watch remote: "Zwift running", keyboard actions arrive, bring to front works.
- Gear overlay sits next to Zwift's HUD.
- One monitor: no virtual desktop, everything as before (regression).
- GNOME (Fedora VM from `build-aux/vm/` or `werkbank vm`): maximising via EWMH finds the desktop.
- Clips and photos (F10/F9) still work inside the desktop.
