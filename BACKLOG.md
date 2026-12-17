# Backlog

## Decisions

- [x] **E1 Wine source.** Approved 2026-10-29 for tinytin (T2). Debian forky has no Wine. Recommendation: WineHQ repo (`winehq-devel`,
  suite forky) via a pkexec helper with a fixed action, a pinned key and
  explicit consent. Alternative: umu-launcher + Proton in the user directory (no
  root, but Steam Runtime container and less proven with Zwift).
- [x] **E2 Sign-in.** My decision 2026-10-29: browser sign-in is offered as an explicit option with
  a reference to ToS §5 (the official sign-in does not work under Wine, see T2). Starting via
  `RunFromProcess` (game as a child of the launcher) is part of it.
- [x] **E3 Sensors.** Implemented (tretlager/bridge, since 0.8.0 via D-Bus activation instead of systemd). Own lean bridge (Python, bleak, systemd user service) BlueZ →
  DIRCON instead of qdomyos-zwift. Project licence GPL-3, so that qdomyos protocol code may be
  adopted as a reference.
- [x] **E4 Desktop.** My decision 2026-10-29: GTK4/libadwaita or Qt/Plasma, both allowed.
  Implementation as in Stafette: core as a UI-free Python library (diagnostics, installation,
  updates, bridge control), with GTK/libadwaita and Qt/Kirigami on top. Which UI comes
  first is decided in phase C; the target machine tinytin runs Plasma.
- [x] **E5 Test hardware.** Machine settled: `testt@tinytin` (forky, Plasma, Intel + RTX 3050 Ti
  with PRIME offload, driver 580, AX201). Devices: Wahoo KICKR V4, Garmin HRM-Pro Plus
  (BLE + ANT+), built-in adapter; plus Wahoo TICKR and USB stick TP-Link UB500 (Oct 30).
- [x] **E6 Language.** Python (core, bridge), Debian package.
- [x] **E8 Distribution.** My decision 2026-10-29: for now only a locally built Debian package; later a
  package source on bender (the Arch repo `pacman-repo` already runs there).
- [x] **E9 UI first.** My decision 2026-10-29: Kirigami (target Plasma). The GTK UI of the
  bridge stays and will be adapted to the core later.
- [x] **E10 Wine policy.** My decision 2026-10-29: always the latest `winehq-devel`, no pinning.
  Consequence: Tretlager checks itself after every Wine update (GL test, start test) and reports breakage.
  In the Flatpak (since 0.8.0), Wine comes with the Tretlager version; “latest Wine” there means: bump Wine in the
  manifest with every Tretlager version and test beforehand. After the switch, Tretlager reconciles
  the environment by itself (docs/updates.md).
- [ ] **E7 Name.** Working title “Tretlager”.

## Phases

- [x] A Feasibility (research) – [FEASIBILITY.md](FEASIBILITY.md)
- [x] D' Feasibility tests T1–T7 (FEASIBILITY.md, section 9): Zwift, graphics, sign-in and bridge run on tinytin (Oct 29/30)
- [x] B Read-only system diagnostics (core/systemcheck.py; in the Flatpak without Debian assumptions) (os-release, sysfs/DRM, nvidia-smi, EGL test, BlueZ via D-Bus,
  Wine version + stub check, space, existing prefixes)
- [x] ~~C GTK4 prototype~~ dropped: my decision 2026-10-30, it stays with the Kirigami UI
- [x] ~~D Installation: PackageKit~~ dropped in the Flatpak (Wine in the package); implemented are (simulation + installation), pkexec helper for the WineHQ source,
  download + Authenticode, prefix, launcher, steps with resume (core/setup.py)
- [x] E Bridge BLE → DIRCON with real hardware (power, cadence, ERG, heart rate; test rides Oct 29/30)
- [x] F Updates (SilentLaunch, `Zwift_ver_cur.xml`, reconciliation before the start, progress; plan docs/updates.md, 0.9.0)
- [ ] G End-to-end on a fresh TUXEDO OS Forky → merged into F5 (Flatpak acceptance)
- [ ] later: native ANT+ in the bridge (openant/libusb)

## Bridge (T5/T6)

- [x] Bridge core (DIRCON, GATT proxy, avahi, D-Bus, systemd user service)
- [x] UI: service on/off, autostart, search/add/remove devices, live values
- [x] HRM-Pro Plus on tinytin: LE 1M cross-check (`btmgmt phy`), otherwise test a USB Bluetooth stick
  (warning since 0.6.2 via `core/btcompat.py`; add new findings there). Not a PHY problem: the remembered
  slow interval (2026-11-06), fixed in 0.11.2, warning removed
- [x] Switch the bridge to a selectable adapter (0.6.3; switching, missing adapter and fallback
  verified on tinytin, not yet with a real USB stick)
- [x] Test with a real USB Bluetooth stick (Oct 30, TP-Link UB500): HRM-Pro Plus via the stick ok,
  switching, turning the stick off and on ok
- [ ] Pull the stick during a ride in Zwift (real unplugging instead of switching off)
- [x] HRM-Pro Plus via UB500 unreliable (explained 2026-11-06 by the remembered slow interval, fixed in 0.11.2): on the morning of Oct 30 connected twice (after 40–120 s),
  at midday despite signal (−74 dBm), without phone Bluetooth, worn alone and after restarting the stick
  only timeouts; KICKR on the same stick connected immediately. Approaches: btmon capture (root),
  force LE 1M (`btmgmt phy`), connection parameters/timeout of the bridge, a second stick of a different make.
  After restarting tinytin, connected again immediately (30 s, 62 bpm) → stuck state in BlueZ
  or in the controller (restarting the stick via Powered was not enough). Next time try
  `systemctl restart bluetooth` first; possibly a Tretlager notice “Restart Bluetooth” for a device that is
  found but never connects.
  Live test Oct 30 12:3x (Flatpak): stuck again, BlueZ reports `Connected=true` on the UB500,
  `ServicesResolved=false` → GATT service discovery hangs as on the AX201, even after RemoveDevice and
  replugging the stick. Next step: btmon capture and force LE 1M (`btmgmt --index 1 phy`,
  root); the bridge could do a targeted disconnect + clear cache when service discovery hangs
- [x] After switching, the first connection attempt of the HRM-Pro sometimes needs one more round (same cause, 0.11.2)
  (incomplete service discovery → wait time grows); possibly reset the wait time after an adapter change
- [x] Package update does not restart the running bridge → solved in the Flatpak: Tretlager restarts an
  older bridge on opening (version comparison, since 0.8.0; requires a new version number)
- [x] Sensors page: the *Sensor bridge* switch looked off under Plasma although `checked` was true
  (Oct 30, still FormCardPage); rendered correctly since the new page layout (0.6.4), not seen again since
- [x] Check TICKR with a clean signal (electrodes moistened: values like the heart rate watch)
- [x] Zwift pairs KICKR (power, cadence) and heart rate strap via DIRCON, values realistic (2026-10-29)
- [x] ERG and gradient simulation via FTMS control point (response in the write response, 2026-10-29)
- [ ] UI: notice on hanging service discovery (“unclip the strap briefly”) instead of an endless “Connecting …”
- [ ] UI: Plasma polish (icons checked, remove button new)
- [x] Network change: close connections whose local address has disappeared
- [ ] Test without any network connection (announcement on lo present)
- [x] Check a longer ride (≥ 30 min) for stability (100 km on tinytin, 2026-11-03: Zwift stable)
- [x] Strap that drops during a break never came back (stuck controller, AX201): adapter reset after three timeouts in a row (2026-11-03)
- [ ] Ride on tinytin: walk away from the trainer during a break and check that the TICKR comes back by itself (look for "seems stuck" in `bridge.log`)
- [x] HRM-Pro Plus stuck after a drop (fixed in 0.11.1/0.11.2; bt-debug + btmon on tinytin, 2026-11-06): the strap sends an L2CAP
  connection parameter update for a 1980–1999 ms interval, the kernel accepts it and keeps it per adapter,
  so every later connection starts at 1995 ms (6 s supervision timeout); service discovery then outlasts the
  bridge timeout and the bridge loops on "Connection timed out". `bluetoothctl remove` and switching the
  adapter off/on (our "seems stuck" reset) do not clear it; unplugging the USB stick or a reboot does.
  Partly fixed 2026-11-06: link and discovery are split, discovery may take 90 s (TICKR recovered by
  itself after 40 s); repeated failures show a replug hint. Still open: does the HRM-Pro Plus (2 s
  interval, 6 s supervision timeout) get through discovery in 90 s, and is there a way without root to
  clear the remembered interval (Flatpak has no mgmt socket).
  Trigger (seen while pairing with bluetoothctl): the strap asks for 240 ms and then 1980 ms as soon as it is
  connected and nobody has subscribed to the heart rate. Pairing makes it worse: BlueZ then stores the
  parameters on disk and loads them again after a replug; keep sensors unpaired. Android starts every new
  connection with its own defaults, which is why the strap is fine on the Pixel. Ideas: detect "link up but
  discovery times out" and show "unplug and replug the Bluetooth stick" instead of resetting; try whether
  Trusted on/off (mgmt Add/Remove Device) clears the kernel parameters without root
- [x] The "seems stuck" adapter reset fires on discovery timeouts with an established link too, and drops the
  KICKR each time without helping: only reset when no connection was established (2026-11-06)
- [ ] HRM-Pro Plus ends the connection by itself after about 7 minutes (0x13, twice on 2026-11-06, also with the
  Garmin watch and phone Bluetooth off) and then stops advertising for minutes. Firmware is current. On the
  Pixel (nRF Connect, paired) it stayed connected for 25 minutes; unclear whether pairing or Android makes the
  difference
- [x] A second bridge instance runs next to the first when the name is taken (`request_name` queues instead of
  failing): exit if the bridge is not the primary owner (2026-11-06)
- [x] Retest the HRM-Pro Plus on the built-in AX201 with 0.11.1: the "discovery hangs" finding of 2026-10-29
  (btcompat warning) looks like the same remembered slow interval, which also hit the UB500 on 2026-11-06.
  If it connects now, drop the warning (2026-11-06: connects through the AX201 in 7–12 s, warning removed)
- [x] Repeat the stuck-strap test for the TICKR (2026-11-06): same cause. The TICKR switches its own connection
  to 997.5 ms right after connecting (link layer procedure, heart rate keeps flowing); after a drop out of
  range every new connection starts at 500 ms or more and service discovery times out. Adapter off/on does
  not help, replugging the stick does. The KICKR also had discovery timeouts on reconnect (stored ~100 ms)
- [ ] Headphones on the bridge adapter: check the notice in the real window (tinytin, AX201) and whether a second adapter for the headphones keeps the sensors stable
- [ ] Keep screen on: check on a real Plasma and GNOME ride that the screen neither dims nor locks during a break
- [x] Network change during the ride: announcement on 127.0.0.1, listening only on loopback (2026-10-29)
- [ ] Repeat the network change test: cable off/on during the ride

## User reports (GitHub, 2026-12-16)

- [ ] #2 Start fails with UnicodeDecodeError under a Finnish locale: fixed in code (tolerant
      decoding); confirm with a build on the reporter's machine (Ubuntu 26.04, GNOME), then
      close the issue
- [ ] #1 Sensor search finds nothing until Zwift has started: cause open. Error texts and
      logging are in; next report should show `scan:` lines and the adapter state. Ask for
      `journalctl -u bluetooth` (at 11:10 on 12-16 activating org.bluez timed out). Chip
      USB 0b05:17cb
- [ ] Zwift Click (V2) as input for virtual shifting (blog comment; reporter offers to test,
      Van Rysel D500; Tommi from Finland asked for it again on 2026-12-17). Not looked into yet.
      Different from Zwift's own shifting (blocked, docs/zwift-native-shifting.md): here the bridge
      connects to the Click like to the Di2 and reads its buttons, the shifting stays ours. Risk:
      Click and Play talk encrypted (only the Ride is open); check first whether the V2's button
      messages can be read at all (service/handshake, prior art: SHIFTR, Makinolo's write-ups).
      Told Tommi on 2026-12-17: no date, no promise; he can test once there is a build.
- [x] 0.16.1 released (2026-12-17, v0.16.1); #1 and #2 closed; project page (DE + EN) and README brought up to date
- [x] Tommi answered 2026-12-17 (hardware report, setup may be listed; README, HARDWARE.md and project page filled in). Was: waiting for Tommi (mail sent 2026-12-17): output of `tools/hardware-info.py`, trainer, strap and adapter model,
      whether a whole ride worked, OK to list his setup as "reported by a user". Then fill the trainer and strap rows in
      README, `docs/HARDWARE.md` and the project page (`projects-page/build.py`, DE + EN, `deploy.py … --update --only=tretlager`)
- [ ] Next release: error report lists the Bluetooth adapter and the sensors (committed, not released); mention it in the notes
- [ ] Try `tools/hardware-info.py` with a real Flatpak install (paths `~/.var/app/de.linuxundich.Tretlager/…` are guessed from a report, not seen)
- [ ] `tools/hardware-info.py` prints "Zwift: unknown" on a real Flatpak install (Tommi, 2026-12-17): find where the Flatpak keeps the game version (`setup.game_version`) and read it from there
- [ ] Zwift Click via the Companion app plus bridge: Zwift says "trainer does not support virtual shifting" (Tommi, D500 V2). Expected, Zwift's own shifting needs a trainer speaking Zwift's protocol; make clear in the app/README that virtual shifting is Tretlager's own (Di2 today, Click planned)
- [ ] Delete the pre-releases v0.16.1-test.1 and -test.2 on GitHub once Tommi is on 0.16.1
- [ ] `docs/HARDWARE.md`: Zwift and Wine versions are old (Zwift 1.124.0 in the table, 1.127.0 seen on a user's system)

## Operation (concept: docs/ux-concept.md)

- [x] Decisions: E2 yes, local .deb (later bender), Kirigami first, latest Wine (2026-10-29)
Implementation in milestones (core Python `tretlager/core`, UI PySide6 + Kirigami `tretlager/kde`):

- [x] M1 System check in the core (without root) + Kirigami skeleton: Welcome, check page with traffic lights (verified on tinytin 2026-10-29)
- [x] M2 Prepare: Polkit helper `setup-system` (WineHQ source, package list via APT simulation), page with list of changes — run on tinytin with the Polkit dialog (2026-10-29, after fixing the gpg working directory)
- [x] M3 Set up Zwift (core): steps with resume, download + signature, prefix, winetricks, launcher, game, GL test — end-to-end on tinytin in 459 s, second run 2 s (2026-10-29)
- [x] M3 Page “Set up Zwift” clicked through in the UI (all steps “already done”)
- [x] M4 Sign-in: browser sign-in with notice, takeover from the clipboard, token in the keyring (ksecretd), renewal — verified on tinytin (2026-10-29)
- [ ] Clarify Breeze warnings “ProgressBar.qml: Cannot read property 'top' of null” while building pages
- [x] M5 Sensors page (bridge via D-Bus) + main window “Start Zwift” — on tinytin: start with token from the keyring, NVIDIA, window maximised via KWin, resolution kept, launcher leftovers ended (2026-10-29)
- [x] Security: token never on command lines/in logs (file + `--token=@`), signing out ends the session at Zwift
- [x] Bridge restart on install briefly disconnects sensors → restart only if Zwift is not running (0.8.0)
- [x] End of a Zwift session: bridge stops if not in autostart (verified with direct start)
- [x] M6a Debian package `tretlager` (`build-aux/build-deb.sh`), 0.2.0 installed on tinytin, bridge from the package runs (2026-10-29)
- [x] ~~M6b End-to-end Debian package~~ dropped (Debian package discontinued) → F5; fresh first installation
  in the Flatpak ran through twice on tinytin (Oct 30, 15 min)
- [x] Direct start “Zwift (Tretlager)” verified on tinytin: start after 15 s, NVIDIA, window/resolution ok, no token in the journal, Tretlager quit after the ride, bridge stopped (2026-10-29)
- [x] Only one Tretlager instance (second invocation uses the existing window; 0.3.0)
- [x] Package source on bender (Debian): `services/pacman-repo/publish-deb.sh`, `http://bender:8095/debian` (0.3.0)
- [x] Range: notice in the UI on frequent dropouts (≥ 3 in 10 min) with a remedy (0.3.0)
- [x] UI: switch “Offer on the network” (`local_only`), D-Bus `SetLocalOnly` (0.3.0)
- [x] ~~Update the bridge's GTK UI~~ dropped: GTK UI removed in 0.5.1 (my decision 2026-10-30)
- [ ] Zwift crashes with two monitors (tinytin 2026-11-01): external 1680×1050 at scale 1 left of
  the internal panel at 1.6, Zwift window maximised on the external one; the game dies 2 s into
  loading Watopia after *Ride* (log ends after the road textures, no Xid, no OOM, Zwift's crash
  handler does not work under Wine). Wine output now in `zwift-wine.log`; reproduce with
  `TRETLAGER_WINE_DEBUG=-all,err+all,+seh`, then compare with the window on the internal panel
  - Finding 2026-11-01: Zwift's picture keeps the internal panel's size (2880×1689) after the
    window ends up maximised on the external monitor (two resizes within a second); maximising
    again fixes it, then the ride ran without a crash. Cause: Tretlager maximised while Zwift was
    still loading (resizes arrive only after the world has loaded). Tretlager now waits for
    `noesisGUI->OnResize end`, moves to the remembered monitor, then maximises — confirm on
    tinytin that the picture fits and Zwift stays stable

## Languages

- [x] English UI (0.7.0, gettext, `po/en.po`)
- [x] English as the source language, German as `po/de.po` (2026-10-31)
- [ ] New strings: `po/update.sh` (on the Arch machine with gettext), add the translation to `po/de.po`;
  `tests/test_i18n.py` reports gaps

## Flatpak (plan: docs/flatpak.md)

- [x] F0 Feasibility on tinytin (Oct 30): all building blocks work (Wine from source, multiarch); open: a real ride, copy of the existing prefix
- [x] F1 Manifest and build (0.8.0): Wine from source, Python wheels pinned, metainfo, build.sh on tinytin
- [x] F2 Code (0.8.0): bridge via D-Bus activation + Quit, autostart portal, bridge version, gdbus, assistant without Prepare
- [ ] Check autostart of the bridge via the Background portal after a reboot of tinytin
- [ ] F2b Distribution-independent: system check without Debian assumptions, Avahi check, GNOME fallbacks (maximise, DPI)
- [x] F3 Switch-over on tinytin: Debian package removed, old package data (36 GB) deleted (Oct 30)
- [ ] F4 Flatpak source on bender with GPG key
- [ ] F5 Acceptance: fresh TUXEDO OS, Fedora KDE + GNOME, Arch, long ride; switch off the Debian source on bender
- [x] **Startup abort on nanhlanu (Arch, GNOME 51, Oct 31):** bundle (master ce6b144, built on tinytin) installs in 19 s but does not start: `QtCore.abi3.so: undefined symbol _ZN14QObjectPrivateC2E16QtPrivate_6_11_2, version Qt_6_PRIVATE_API`. nanhlanu has `org.kde.Platform//6.11` from Oct 31 (commit fb23e178), tinytin an older one (76fa01ac). PySide from `io.qt.PySide.BaseApp` depends on the private Qt API of the patch version → any runtime update can break Tretlager. Find a solution: rebuild against the current runtime + BaseApp, pin the runtime commit, or build PySide ourselves against the runtime; make startup errors visible (no window, no log). Fixed: built against BaseApp 6.11.3 (test build #47), notice on startup abort
- [ ] Switch BaseApp on tinytin back to Flathub stable once flathub/io.qt.PySide.BaseApp#47 is merged (`flatpak uninstall --user io.qt.PySide.BaseApp//6.11` + `flatpak install --user flathub io.qt.PySide.BaseApp//6.11`), then rebuild
- [x] Crash at sign-in in the Flatpak (nanhlanu Oct 31): `QtWebEngineProcess` not found → variables in the manifest; embedded Zwift page opens
- [x] GNOME: icons were missing (portal reports Adwaita, not in the KDE runtime) → Plasma platform theme outside Plasma (Breeze)
- [x] GNOME: take over light/dark from GNOME: `KDE_COLOR_SCHEME_PATH` + palette from Breeze(Dark).colors, portal signal for the switch (kdeglobals approaches fail: in the Flatpak the Plasma theme only reads the portal)
- [x] GNOME: font from GNOME (portal `font-name`, Adwaita Sans 12) instead of Noto Sans
- [x] nanhlanu: graphics test on the GTX 1050 after envycontrol hybrid + GL.nvidia-580-196-07 (--user) ok (Oct 31)
- [ ] nanhlanu: Zwift ride on the GTX 1050. First attempt Oct 31 16:13–16:25: Zwift on the GTX 1050 (60 FPS), finds KICKR + TICKR via mDNS immediately (16:14:09); pairing only at 16:24 (power, then heart rate; heart rate never reached the bridge). Power adapter on at 16:13, off at 16:24:09 → 20 FPS, Zwift freezes at 16:25:12 (log stops), no Xid. TLP on nanhlanu: battery = PCIE_ASPM powersave, RUNTIME_PM_ENABLE=00:01.0 (port of the GTX 1050) → suspicion as on tinytin: power source change during the ride. Repeat: on the power adapter throughout, pair controls by hand
- [ ] Fresh Zwift prefix: Zwift only pairs the selected role (Power); on tinytin, Cadence + Controllable Trainer only come from saved pairings (“Reconnected and selected”). Select by hand the first time → notice in Help/Done page; check whether the Controllable list via DIRCON shows the KICKR (my note: “resistance not found”)
- [ ] “Log of the last start”: take over pairing lines and FPS from Zwift's Log.txt (without tokens), so that findings like this one are visible without SSH
- [ ] GNOME: check light/dark switching while running on a real desktop (verified offscreen via call)
- [ ] Before every release (F4): compare the Qt version of runtime and BaseApp; after a Qt patch update of the runtime, rebuild and publish promptly, otherwise Tretlager does not start for users

## In-app notices

- [x] Add a liability notice about the sensor bridge (my decision Oct 30): Zwift may not be
  happy that a software bridge sends data to Zwift that could be
  manipulated. Therefore make it clear: use at your own risk – so nobody loses the XP and drops
  they earned with a lot of sweat (account suspension or reset cannot be ruled out).
  Complements the “Not for races” notice (Welcome, Overview, About Tretlager, Help, README,
  metainfo); tone relaxed but unambiguous.
- [x] On first start, a warning that must be accepted (my decision Oct 30), with all
  liability notices together: Tretlager is not an official Zwift app and is not supported by Zwift;
  use at your own risk (XP and drops); not for races, no guarantee for the
  values of the sensor bridge; signing in through Tretlager's own window contradicts Zwift's terms of use.
  Remember the acceptance in the state; show it again when the notice text changes (version marker).

## Security

- [ ] Zwift receives the token as a command line argument (`ZwiftApp.exe --token={…}`); it therefore appears in the
  process list and is readable by every local user (`ps`). Check whether RunFromProcess can pass the token
  differently (file/pipe) or whether Zwift only accepts it this way; otherwise mention it in the help.
  (Seen Oct 30 during the Flatpak test; never print `pgrep -fa Zwift` or similar.)

## QA audit 2026-10-30 (docs/qa-audit-2026-10-30.md)

- [x] B-01 absent sensor blocked Bluetooth for 40 s (measured, fixed)
- [x] Z-01/Z-02, L-01, L-02, B-02, B-03, U-01, U-02, S-01, I-01, I-02 fixed
- [x] B-04 keep the device for Zwift for 45 s on a short BLE dropout (verified live with a disconnected KICKR)
- [ ] B-05 test standby/resume and pulling the stick during the ride
- [ ] F-01 replace or justify `--talk-name=org.kde.KWin` (only for maximising)
- [ ] Bridge state via QtDBus signal `Changed` instead of gdbus polling; split up `Backend`
- [x] C-01 `setup.Context.run`: enforce the timeout even without output
- [x] C-02 DIRCON: limit the send buffer when Zwift is not reading
- [x] U-03 Larger start button, live values as key figures (within the HIG); still look at the highlighting under real Plasma (screen was locked)
- [ ] Metainfo: screenshots (release description since 0.9.0)

## Updates (docs/updates.md)

- [x] No snapshots; reconcile the setup before every start (Wine change → `wineboot -u` + graphics test)
- [ ] Report a new Tretlager version in the program (Flatpak portal) – deliberately open, no Flathub planned (my decision Oct 30)
- [x] Progress during the Zwift update from the Zwift manifest
- [ ] Observe the progress during a real Zwift update
- [x] Keep the previous Wine version (one) and make it selectable in Overview
- [ ] Renew a Windows component selectively (revision marker per verb, `winetricks --force`)
- [ ] Run through a real Wine switch on tinytin (build Tretlager with a different Wine version)

## Next features (2026-10-31)

- [x] **Use the Companion app instead of the bridge.** Option to switch off the sensor bridge completely
  and pair trainer and heart rate strap through the Zwift Companion app on the phone instead.
  Done 2026-11-16 in 0.12.0 (*Sensors* → *Sensors via*, state `sensors.source`). Finding on tinytin with the
  Pixel 10: no mDNS needed, Zwift under Wine dials the phone itself (`Auxiliary Controller
  attempting to connect to phone at <ip>:21588`). That alone is not enough: with Zwift's default
  `PREFER_NATIVE_BLE=1` the pairing screen never asks the phone. With 0 (set by Tretlager before the
  start, `core/zwiftprefs.py`) Zwift logs `Starting ZC scan` and lists KICKR and HRM-Pro as `BLE (ZC)`.
  The Companion app needs its Bluetooth permissions on the phone (they were missing on the Pixel).
- [ ] Companion app: a full ride with trainer and heart rate strap paired through the phone (ERG,
  gradient, heart rate); so far tested up to Zwift finding both sensors through the phone.
  - Setting in Sensors (or Overview): “Sensors via: Tretlager bridge / Companion app”
  - With Companion: never start the bridge (no D-Bus activation, no autostart, no DIRCON announcement),
    skip the Bluetooth checks in the system check, adapt start page and help (phone and PC in the same network)
  - Check whether Zwift under Wine finds the Companion app at all (network, mDNS from the prefix)
- [x] **Zwift video clips (F9 / “Video Screenshots”).** Option A (Wine patches in the Flatpak, `build-aux/flatpak/patches/wine/README.md`, 0001–0016). Done 2026-11-25: with a simulated rider on tinytin Zwift logs `SaveMovieSuccess`, the clips in `Videos/Zwift` have H.264 1230×720 and AAC 48 kHz stereo.
  - Testing Wine patches with the real Zwift without a Flatpak rebuild: install the patched tree as the “previous Wine” copy (`data/tretlager/wine-kept`, its own version string in `tretlager-wine-version`, state `wine.use_kept` on), keep the original copy aside. A new Wine updates the prefix on the first Zwift start; running `regsvr32`/`wineboot` by hand without a display hangs on an invisible dialog.
  - Ride 2026-11-24 21:45 with patches 0001–0011: recording, temporary clip and thumbnails work, saving failed because Zwift's `SaveMovieWriter` insists on an AAC audio stream (`MF_E_TOPO_CODEC_NOT_FOUND`). Dropping the audio samples gave a broken file; an AAC encoder (0012–0016) fixed it.
  - [x] Clips stuttered (about 11 of 24 frames per second, also in a 1920×1080 window, so not the readback): x264enc used B-frames, and Media Foundation samples carry no decoding timestamp. Fixed with patch 0017 (no B-frames).
  - Test ride 2026-11-25 13:20 with patches 0001-0017: clips have 360 frames in 15 s (24 fps, even spacing) and an audio track of the same length; *Move to the trash* put 4 photos and 2 clips into the trash with correct `.trashinfo`.
  - [x] The audio track of Zwift's clips was silent (-90 dB): the game sound was switched off in Zwift's own settings. Zwift takes the clip audio from its Wwise mix (`AK::SoundEngine::RegisterCaptureCallback`) and hands the sink writer 16-bit PCM, 48 kHz, stereo; with the game sound on, the clip has sound (2026-11-25 13:31, mean -42 dB). Nothing to fix in Wine. The encoder keeps every sample in tests (440 Hz tone arrives), so Zwift delivers silence under Wine; probably its capture of the game sound (loopback) gets nothing. Check what it feeds (`+mfplat` trace of the audio `WriteSample` calls, WASAPI loopback in Wine).
  - [x] Zwift's pictures and clips are hidden in the Wine prefix (`drive_c/users/<user>/Pictures/Zwift`, `Videos/Zwift`). Tretlager should put them into the XDG folders (`xdg-user-dir PICTURES` / `VIDEOS`, e.g. `~/Pictures/Zwift`, `~/Videos/Zwift`), by moving them or by linking the prefix folders there (Christoph, 2026-11-25). Many users do not want to archive them at all (Zwift already uploads photos to Zwift/Strava), so also an option to delete them after Zwift ends. Mockup with three variants (`docs/mockups/zwift-media.html`); Christoph chose A (one choice: keep, move, trash) with the trash. Built 2026-11-25 (`core/media.py`); moving is per ride, both photo versions (`_clean`) stay.
  - Released in 0.14.0 (2026-11-25).
  - [x] Freeze with clips on a GTX 1650 Ti (4 GB, Linux Mint, report by Daniel on the blog, 2026-11-28): Zwift freezes the desktop with *Video Screenshots* on, runs fine with them off. His logs of 2026-11-27 (Tretlager 0.12.0, 1080p ultra, 3.5 of 4 GB in use): in all four frozen rides the driver fails in the same second as `[VIDEO_CAPTURE] Enabling Video Capture system` (NV_ERR_NO_MEMORY in `nv_gpu_ops.c`, or Xid 31 MMU fault + Xid 154 "uvm encountered global fatal error", GPU gone until power-off). `nv_gpu_ops`/UVM is the CUDA path. The GL_INVALID_OPERATION lines are not the cause (the good ride has 2691 of them).
    - First guess, wrong: Wine's H.264 encoder picks `nvh264enc` (NVENC, rank primary + 1). Ranking it down (`GST_PLUGIN_FEATURE_RANK`) removed the NVENC session, but the ride test on tinytin on 2026-11-29 hit the same crash at the end of the first clip (10:35:40, Xid 31 at `0x1_21010000` + Xid 154, RTX 3050 Ti with 3.8 of 4 GB in use; display on the Intel GPU, so the desktop stayed usable).
    - Cause (tinytin, 2026-11-29, watcher on `/proc/*/fd` and `maps`): without clips Zwift has no CUDA. With clips, Zwift's process (`main`) loads `libcuda` + `libnvcuvid` and opens `/dev/nvidia-uvm` in the second the recording starts, and GStreamer's registry is rewritten in the same second: winegstreamer's `gst_init` rescans the stale registry in-process (no plugin scanner helper), and `nvcodec` creates a CUDA context per card to probe NVENC/NVDEC. Ranks do not stop a plugin from loading. Reproduced with `mftest.exe` (`~/build/wine-mf`) and a fresh registry: 2 UVM handles, 10 nvcodec features.
    - Fix: `CUDA_VISIBLE_DEVICES=-1` in the Wine environment (`core/setup.py`), ranks kept as a second guard for an old registry. `mftest.exe` with a fresh registry: no UVM handle, 0 nvcodec features, clip fine. x264enc on tinytin: 20 s of 1230×720 cost 4.3 s CPU (medium). The crash itself is not deterministic (second clip ride without NVENC had none), so the check is "no CUDA in Zwift's process".
  - [x] Ride test of the CUDA fix on tinytin (2026-11-29 11:18–11:23, build from `f9ef74f`, registry cache deleted beforehand for the worst case, Zwift in *Just watch*, which also starts the recording): Zwift rescanned the registry in its own process at 11:20:55, has `CUDA_VISIBLE_DEVICES=-1` in its environment, loads libcuda/libnvcuvid/libnvidia-encode but holds 0 `nvidia-uvm` handles, 0 nvcodec elements in the registry; F9 twice, both clips `SaveMovieSuccess` (H.264 1230×720, 360 frames, AAC, decode clean); 0 Xid since boot, recovery action None.
  - [x] Second CUDA path (2026-11-29, `mftest.exe` with the registry pre-scanned outside Wine, so no rescan in Wine): the Wine process still maps `libcuda` + `libnvcuvid`, from `nvidia_drv_video.so` (nvidia-vaapi-driver in the Flatpak's GL extension). The `va` plugin is loaded to read a clip back (`vah264dec`, primary + 1) and probes every VA driver. Probably the cause of the tinytin crash at the end of a clip, after `nvh264dec` was already ranked down. `CUDA_VISIBLE_DEVICES=-1` covers it (0 `nvidia-uvm` handles). A pre-scan of the registry before Zwift starts would only avoid the one-time full rescan in Zwift after a reboot or update, not CUDA; at first not built.
  - [x] Registry pre-scan built after all (2026-11-29): the full rescan in Zwift also loads the `vulkan` plugin, which opens NVIDIA's Vulkan driver in Zwift (no CUDA/UVM; Wine's `explorer.exe /desktop` maps the same driver anyway, so no new kind of access). Cheap enough to remove: `setup.refresh_gst_registry()` runs `gst-inspect-1.0 coreelements` with the Wine environment right before the launch (tinytin: 0.47 s with a deleted registry, 17 ms when current). With a current registry Wine loads 10 plugins (`coreelements`, `isomp4`, `playback`, `typefindfunctions`, `va`, `videoconvertscale`, `videofilter`, `videoparsersbad`, `deinterlace`, `x264`), no `vulkan`, no `nvcodec`. Without `gst-inspect-1.0` (Debian without `gstreamer1.0-tools`) nothing changes.
  - [x] `zwift-wine.log` flooded while recording (2026-11-29): Wine 11.20's `msvproc` and `colorcnv` logged their copy fallback for frames that are not 16-byte aligned with ERR on every frame (Zwift's clips are 1230 wide): 3,588 of 3,601 lines in a short session, about 12 MB per hour of riding, real errors buried. `err-dmo` in WINEDEBUG is no option, the channel covers the whole media stack (H.264 encoder, AAC, demuxer). Wine patch 0018 demotes the three per-frame messages to TRACE; `sws_scale` failures stay ERR. Test on tinytin (patch level 18, Just watch, two F9 clips): 13 lines, 0 `err:dmo`, both clips fine, 0 Xid.
  - [x] Two `GStreamer-CRITICAL` lines per saved clip in `zwift-wine.log`, analysed 2026-11-29 (reproduced with `srtest.exe` in `~/build/wine-mf` on tinytin: opening a clip with `MFCreateSourceReaderFromURL` is enough, writing is not). Both from unchanged upstream Wine 11.20, not from our patches: (1) `gst_caps_get_size: assertion 'GST_IS_CAPS (caps)'`: `autoplug_query_cb` (`wg_parser.c:585`) loops over the filter of a caps query that has none and answers it with EMPTY caps instead of leaving it to the default handler; (2) `gst_video_info_from_caps: assertion 'gst_caps_is_fixed (caps)'`: `pad_added_cb` keeps `gst_pad_query_caps()` (still ranges like `width=[1, 4096]`) as `codec_caps`, and `wg_format_from_caps()` then reads video info from unfixed caps. No visible effect (the next, filtered query negotiates, clips read back fine). Not patched: it would change negotiation in the parser for two harmless log lines; candidate for an upstream report (guard `if (!filter) return FALSE;` and check `gst_caps_is_fixed()` before `gst_video_info_from_caps()`).
  - [x] `GL error GL_INVALID_OPERATION` in Zwift's own `Log.txt`, looked at 2026-11-29: the first one always comes in the second Zwift enters the world, with clips on or off; on tinytin 1 per own ride, 27 to 82 in *Just watch*, on Daniel's GTX 1650 Ti (1080p ultra, many riders) about 75 per minute. Rate follows the scene, not the recording. Zwift checks `glGetError` itself; finding the failing call would need apitrace or a GL debug context under Wine on NVIDIA. The picture is fine, so not pursued.
  - [ ] Ask Daniel to test the next release with clips on at 1080p ultra on his GTX 1650 Ti.

  Background: Zwift records clips through Media Foundation
  (`IMFSinkWriter` → MP4). Under Wine 11.20 this cannot work (checked 2026-11-24 on tinytin, Zwift logs
  from 12.–16.11.): the first clip fails with `IMFSinkWriter::Finalize failed, hr=0x80004001` (E_NOTIMPL),
  the next nine with `CreateSinkWriter failed, hr=0x80070020` (sharing violation, the first file is still
  open), after 10 `WindowsFailure`s Zwift turns the feature off (`Video Capture Feature Flag: DISABLED`).
  Left behind: a 0-byte `AppData/Local/Temp/zwift_video_clip_0.mp4`. Cause in Wine `dlls/mfreadwrite/writer.c`:
  `sink_writer_Finalize` is a stub, and `sink_writer_encode_sample` never runs the encoder (“FIXME: call
  the encoder, queue its output”), so raw frames would reach the MP4 sink. Everything below exists:
  H.264 encoder MFT (`winegstreamer/video_encoder.c` → GStreamer `x264enc`/`nvh264enc`, both in the
  Flatpak), MP4 sink with `IMFFinalizableMediaSink` (`winegstreamer/media_sink.c`, `wg_muxer`).
  - Option A: Wine patch in the Flatpak manifest (we build Wine from source): run converter + encoder in
    the sink writer, drain on Finalize, then `BeginFinalize`/`EndFinalize` on the sink and shut it down.
    Check upstream merge requests first; test with Zwift's own clip and photo button.
  - Option B: Tretlager records itself (PipeWire screencast portal, NVENC/VA-API, ring buffer) and saves
    the last N seconds on F9 or the watch's *Video clip* button – independent of Wine, but a new feature.
- [ ] **MyWhoosh support.** Same workflow as for Zwift, only for MyWhoosh: system check, dependencies,
  download, installation, updates, setup in its own prefix. Start through Tretlager, with a choice
  between Zwift and MyWhoosh when both are installed.
  - Feasibility first (like FEASIBILITY.md for Zwift): does MyWhoosh run under Wine (graphics API, anti-cheat,
    sign-in), where does the Windows installer come from (Store or direct download), how are updates detected,
    does MyWhoosh accept sensors via DIRCON from the bridge (otherwise: Companion/link app only)
  - Core: separate the game-specific parts (`setup`, updates, start, sign-in) behind a common interface
    instead of copying them; Zwift becomes one implementation
  - UI: game selection in the assistant (set up one or both), start button per game or a selection on start;
    texts and liability notices no longer Zwift-only
  - Naming: app description and README mention both games

## Found while recording the 0.11 screencast (2026-11-13)

- [x] **Setup hangs after the .NET installation until the time limit (1 h).** Fixed 2026-11-13:
  `Context.run()` waits for the process (`selectors` + `poll()`) and stops collecting output
  `OUTPUT_GRACE` seconds later; tests in `tests/test_setup.py`. Verified on tinytin against real Wine
  (a command that starts the Wine services and leaves a process behind, as the hanging installer did):
  reading until end-of-file took 203 s and only stopped because of a kill, the new way takes 2.8 s. During the take the
  "Microsoft components" step stood still for 33 minutes with nothing happening; the setup only
  continued after the Wine services were killed by hand. Measured on tinytin with 0.11.5:
  - The .NET 4.8 installer finishes successfully (`DDSet_Status: Installation has completed successfully`),
    but `msiexec.exe` and its `Setup.exe` stay alive, blocked in `anon_pipe_read` (known Wine behaviour).
  - Because of that the wineserver stays up, and so do `services.exe`, `svchost.exe`, `explorer.exe`,
    `rpcss.exe`, `lsass.exe` and `plugplay.exe`. All of them inherited our output pipe as fd 2.
  - `ProgressContext.run()` (tretlager/core/setup.py) reads `for line in proc.stdout` until EOF. The pipe
    only reaches EOF once the **last** holder closes it, so the loop never ends although `winetricks`
    itself is long gone (it stood there as a zombie).
  - The watchdog thread only kills the process after `timeout`, which is 3600 s for this step.
  - Fix ideas: read with a timeout (`selectors` on the pipe plus `proc.poll()`), stop reading as soon as the
    process has exited and the pipe is empty, run `wineserver -k`/`-w` after each winetricks verb, or give
    the Wine helpers their own output (`stderr=DEVNULL` for the grandchildren is not possible, so prefer
    not to depend on EOF).
  - The same pattern can hit every `run()` call that starts Wine, not just dotnet48.

## GitHub presentation

- [ ] Social preview image with the next update: a screenshot or a designed card of the app, 1280×640 PNG (2:1), under 1 MB, keep text and key content in the centre with ~40 px margin. Keep the source in the repo (`docs/social-preview.png`). Upload by hand under *Settings* | *General* | *Social preview* (there is no API for it). GitHub shows it on topic pages (github.com/topics/…), in Explore, and as the link card on Mastodon, Bluesky and in chats.

## Watch remote (Wristpilot)
- [x] Page *Watch remote*, GATT service via BlueZ, XTest output into Wine, OpenBikeControl option (core vendored from Wristpilot)
- [x] First test with the real fēnix 7X Pro on tinytin (2026-11-24): the watch connects to the Wristpilot bridge (BlueZ, AX201) and every action arrives
- [ ] Same next to the running sensor bridge, latency, 60-minute ride
- [ ] Check that Zwift under Wine accepts XTest key presses and that KWin honours the activation request (Plasma first shows "python3 is asking to control input devices"; seen with Wine notepad on tinytin, not yet allowed)
- [ ] If XTest does not reach Zwift: fall back to uinput through the pkexec helper
- [x] Companion link (Wristpilot phase 4): relay registration with the Tretlager sign-in, game state to the watch, commands without keyboard
- [ ] Companion link in a real ride: does the relay accept the Game_Launcher token, does the game connect over plain TCP, which messages carry the turn choices (legacy buttons or IntersectionAhead), are Ride Ons forwarded

- [ ] Watch drops for a few seconds while the bridge (re)connects a sensor on the same adapter (AX201: watch gone 12 s while the HRM-Pro service discovery took 23 s, 2026-11-24). Try the sensors on the UB500 stick and the watch on the built-in adapter.

## Virtual shifting (plan: docs/virtual-shifting.md, 2026-12-07)

- [x] Research: BikeControl approach, Di2 D-Fly service `18EF` / characteristic `2AC2`
- [x] Decide: interface A, feel ratio, gear display always over Zwift (2026-12-07; mockup `docs/mockups/virtual-shifting.html`)
- [x] Bridge: Di2 as device role `shifter` (indications, press decoding), unit tests with recorded report patterns
- [x] Bridge: rewrite FTMS `0x11` grade per gear, own writes without answers to Zwift, ERG passes through
- [x] D-Bus `Shift`, `SetShifting`, state in `Changed`; KDE page/card; gear display over Zwift
- [x] Test on tinytin with KICKR + Di2 (2026-12-07): real Di2 "focus" without pairing, short/long
      presses on channels 1/2 (±1/±3), KICKR takes the rewritten grades, Zwift sees none of the bridge's own answers
- [x] Gear display: default position on the left below Zwift's power panel (top right covered the minimap)
- [ ] Feel in high gears on a real ride (speed > 0; so far only checked at standstill)
- [x] Shifting feels slow (Christoph, 2026-12-09): measured with `shift-trace.log`: bridge ≤ 10 ms, KICKR ack 170–280 ms, KICKR reaches the new resistance after about 2–3 s
- [x] Shift impulse (overdo the step for 1 s), off by default
- [x] Shift sound: derailleur sound on every shift (synthesised from a Di2 recording)
- [ ] Tretlager window restarted while Zwift runs (2026-12-09): the new instance does not know about the ride (no gear display, voice chat, keep-awake, cleanup). Each `flatpak run` has its own PID namespace, so `/proc` does not show the Zwift of the old instance (tried and reverted). Options: ask KWin for a window of class `zwiftapp.exe`, or a marker file from the launcher plus the wineserver socket
- [ ] Shift sound: test on a ride (latency, volume against Zwift's sound, headphones)
- [ ] Test the shift impulse on a ride: feel, and in `shift-trace.log` how fast the power follows; tune BOOST_FACTOR / BOOST_TIME
- [ ] Cadence from the KICKR jumps at very low torque (92 → 115–119 rpm for 7 s at 60–90 W, 2026-12-09): own cadence sensor in the bridge instead of the KICKR's estimate?
- [ ] Gear display also shows on Zwift's home screen: hide it outside a ride?
- [ ] Other button sources (keyboard, watch, Zwift Click)
- [x] Research Zwift's own virtual shifting through the bridge (docs/zwift-native-shifting.md, 2026-12-07): blocked, Zwift wants the controller over Bluetooth
- [x] Experiment (`tools/experiments/zwift-ride-dircon.py`): does Zwift under Wine list a "Zwift Ride" controller offered over DIRCON? No (old service and `FC82`, 2026-12-07); own shifting stays

## Start

- [ ] "Checking the sign-in" waits without a hint while KDE Wallet asks for its password, and the
      wallet dialog can sit behind the Tretlager window (tinytin, 2026-12-07): after a few seconds
      say "Unlock the keyring" and raise the dialog if possible

- [ ] Mouse clicks do not reach Zwift when its monitor is not at the X11 origin (tinytin,
      2026-12-10: HDMI 1680×1050 scale 1 above the panel, panel scale 2 → XWayland puts eDP at
      +276+2100; the clicks reach XWayland with correct root coordinates, Zwift ignores them;
      eDP moved to 0,0 → clicks work at once, without a restart). Keyboard is not affected.
      Wine has UseXRandR=N (setup.py) and logs "Changing DISPLAY2 display settings returned -2".
      Cause found: with UseXRandR=N Wine lists both monitors as 0,0 1680x1050; UseXRandR=Y
      crashed Zwift; a Wine virtual desktop fixes it on both monitors. Built 2026-12-10
      (docs/virtual-desktop.md); open: the checks listed there in the Flatpak (GNOME, clips,
      watch remote, one monitor)
- [ ] Zwift's window has a fixed size (min = max, here 2870×1739), so KWin cannot maximise it;
      check where Zwift takes the size from with two monitors

## Voice chat
- [x] Plan and mockup with variants (docs/mockups/voice-chat.html); decided 2026-12-08: triggers by button, wake word optional (C), countdown
- [x] whisper.cpp + Vosk wake word, model downloads, shortcut portal, Di2 and watch action, box over Zwift (docs/voice-chat.md)
- [ ] Real ride: does Zwift show the message nearby, length limit, how long whisper `base` takes on tinytin while Zwift runs
- [ ] Wake word with a headset and with the built-in microphone next to the fan: false triggers per hour, misses
- [ ] Watch app (Wristpilot): tile or button for the action "Dictate chat message" (0x82)
- [ ] Voice chat without the watch remote: Companion link on its own, without the Bluetooth service for the watch
