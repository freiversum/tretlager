## Overview
<!-- icon: help-about -->

Tretlager sets up Zwift on Linux, starts it with one click and connects your trainer and heart
rate strap.

- **Zwift under Wine**: The official Zwift Windows client runs under Wine, which Tretlager brings
  along. Tretlager downloads Zwift from Zwift, verifies the signature and does not modify it.
- **Sensor bridge**: Zwift cannot use Bluetooth under Wine. The bridge connects the trainer and
  heart rate strap and offers them to Zwift as Wahoo devices; no phone is needed.
- **Or the Companion app**: Alternatively the Zwift Companion app on the phone connects the
  sensors and passes them to Zwift over the local network. Choose the route under *Sensors*.
- **Not a Zwift program**: Zwift does not support Linux. Use at your own risk.
- **XP and drops**: With the sensor bridge, Zwift may not be happy that software sends data that
  could be manipulated. Restrictions up to a suspended account cannot be ruled out. With the
  Companion app, Zwift's own app delivers the values and this note does not apply. The warnings
  from the first start are under *About Tretlager*.

## Riding
<!-- icon: media-playback-start -->

- **Starting Zwift**: From the overview or from the application menu under *Zwift (Tretlager)*.
- **Before the start**: Tretlager checks the Zwift environment against the installed version (after
  a Tretlager update, for example, against a new Wine) and installs Zwift updates through the Zwift
  launcher.
- **Tretlager updates**: Wine and everything else come with Tretlager itself, through the software
  centre or `flatpak update`. Tretlager keeps the last proven Wine version; if Zwift runs worse after
  an update, switch on *Use previous Wine version* in the overview.
- **During the ride**: Tretlager waits minimised and tidies up after Zwift closes.
- **Photos and clips**: Zwift saves them inside the Wine environment. Under *Photos and clips after
  the ride* in the overview, Tretlager moves the ride's photos and clips to your Pictures and Videos
  folders (subfolder Zwift) after Zwift closes, or puts them in the trash if the photos on Zwift or
  Strava are enough. Older files stay where they are. Clips only have sound when the game sound is
  switched on in Zwift's settings.
- **Not for races with the sensor bridge**: Tretlager does not guarantee that the sensor bridge
  passes power, cadence and heart rate to Zwift correctly. Do not use the sensor bridge for races
  or competitions with results. With the Companion app the values do not pass through Tretlager.
- **On a laptop**: Connect the power adapter before starting and keep it connected. Switching
  between AC and battery can crash the NVIDIA driver.

## Sensors
<!-- icon: network-bluetooth -->

- **Two routes**: Under *Sensors via* choose between Tretlager's sensor bridge (this computer
  connects through Bluetooth) and the Zwift Companion app (the phone connects). Use only one: a
  sensor accepts one connection at a time. The following points apply to the sensor bridge.
- **Companion app**: Phone and computer must be on the same local network, without VPN; Zwift
  on the computer connects to the phone, so the network must let the two reach each other. Open
  the app, sign in with the same Zwift account and start Zwift; once the app reports that it is
  connected, select the sensors on Zwift's pairing screen. If the list stays empty there, switch
  the filter from *Recommended* to *All*. Tretlager's
  sensor bridge stays off, and this computer needs no Bluetooth.
- **Pairing in Tretlager**: Search and add under *Sensors*. Pedal briefly beforehand; a heart
  rate strap only transmits with skin contact.
- **Pairing in Zwift**: Once under *Paired Devices*, select “Wahoo KICKR …” for power, cadence
  and resistance and “Wahoo HRM …” for heart rate. The warning icons for Bluetooth and ANT+ are
  normal.
- **Pausing**: Pause sensors that are not in use instead of removing them. Tretlager then stops
  searching for them, and the pairing is kept.
- **Bluetooth adapter**: A USB dongle on an extension cable next to the trainer helps with dead
  spots and with chips that do not get along with a sensor.

## Heart rate straps
<!-- icon: network-bluetooth -->

- **Long connection intervals**: The Wahoo TICKR and the Garmin HRM-Pro Plus switch their Bluetooth
  connection to a long interval by themselves, the TICKR to about 1 second, the HRM-Pro Plus to
  about 2 seconds. Heart rate still arrives in time, but Linux remembers the interval and starts the
  next connection with it. Reconnecting therefore takes up to two minutes (*Found, reading the
  sensor…*), and for about half a minute heart rate comes only every few seconds until the strap
  shortens the interval.
- **Garmin HRM-Pro Plus**: It ends the Bluetooth connection by itself every 7 to 15 minutes,
  also right next to the computer, and then stays silent for two to five minutes. Tretlager
  reconnects on its own, but heart rate is missing for that time. For Zwift the Wahoo TICKR is
  the better choice.
- **Not paired in the system settings**: Tretlager connects to the straps without pairing. A
  strap that is connected without anyone reading the heart rate, for example while pairing it in
  the Bluetooth settings, immediately asks for the slow interval, and when paired, Linux keeps it
  even after a restart. Remove straps paired by mistake in the Bluetooth settings.

## Virtual shifting
<!-- icon: configure-shortcuts -->

- **How it works**: The chain stays on one gear. The extra buttons of a wireless Shimano Di2
  (12-speed) shift virtual gears, and the sensor bridge changes the gradient Zwift sends to the
  trainer so it brakes as hard as the road would in that gear. Zwift does not know about it:
  speed and power in the game remain what the trainer measures.
- **Setting up the Di2**: In Shimano's E-TUBE app, assign the buttons on top of the levers to
  D-Fly channels (left channel 1, right channel 2), then disconnect E-TUBE. On the *Shifting* page
  search for the Di2 and add it; press a button first so the derailleur wakes up.
- **Real gear**: Enter the chainring and sprocket the chain stays on. The virtual gear with the
  same ratio gets Zwift's gradient unchanged; harder gears brake more, also on the flat.
- **Workouts**: In ERG mode Zwift sets the power itself. Shifting rests until Zwift drives the
  trainer with the road again.
- **Shift impulse**: Some trainers, the KICKR among them, ease into a new gradient over about two
  seconds. With *Shift impulse* on, Tretlager overdoes each shift for one second, so the new
  resistance arrives sooner.
- **Shift sound**: On every shift Tretlager plays a short derailleur sound on the active audio
  output: a harder gear sounds different from an easier one, a long press plays three shifts.
  Switch it off or set its volume on the *Shifting* page.
- **Gear display**: Zwift does not show the virtual gear. On the Plasma desktop Tretlager shows it
  over the Zwift window during the ride, on the left below Zwift's power panel. Other positions:
  *Shifting* page, *Display*.

## Voice chat
<!-- icon: audio-input-microphone -->

- **How it works**: Press the trigger, speak a sentence, pause. Tretlager recognises it on this
  computer (whisper.cpp), shows it over Zwift for three seconds and then sends it to the riders
  nearby. Pressing the trigger again or saying “stop” cancels it.
- **Triggers**: a keyboard shortcut (Meta+Space by default, also while Zwift is in front), a
  Shimano Di2 button set to *Voice chat message* on the *Shifting* page, the Wristpilot action
  *Dictate chat message*, or a wake word such as “Tretlager” (off by default).
- **Needs**: the Companion link on the *Watch remote* page (a watch is not needed for it) and the
  speech model, downloaded once on the *Voice chat* page (148 MB, the more accurate one 488 MB).
- **Privacy**: No audio leaves the computer. With the wake word on, the microphone stays open
  during the ride; until the word only this one word is recognised, nothing is stored.
- **Microphone**: A headset works far better than a built-in microphone next to the fan.

## Sign-in
<!-- icon: user-identity -->

The Zwift launcher cannot sign in on Linux at the moment. Tretlager therefore opens Zwift's
sign-in page in a window of its own. **Zwift does not allow this (terms of service, section 5);
using it is at your own risk.**

- **Password**: Only enter it on Zwift's page. Tretlager neither reads nor stores it.
- **Your own browser**: For password managers or signing in with Google or Apple. The browser
  then shows “Bad Request”; copy the address and Tretlager picks it up.
- **Session**: Stored in the keyring and renewed automatically. After a week without riding,
  signing in again is required.
- **Signing out**: Overview → *Sign in again…* → *Sign out*. This also ends the session at Zwift.

## Privacy and storage locations
<!-- icon: security-high -->

- **No usage data**: Tretlager only connects to Zwift, GitHub (winetricks) and Microsoft
  (components via winetricks), and – when the voice chat models are downloaded – Hugging Face and
  alphacephei.com. Zwift itself sends crash reports to Sentry.
- **Everything in one place**: `~/.var/app/de.linuxundich.Tretlager/` – Zwift environment and backups
  under `data/tretlager`, bridge settings under `config/tretlager`, cache under `cache/tretlager`.
- **Removing**: Uninstalling removes the program; the Zwift environment (about 9 GB) stays until the
  folder is deleted (`flatpak uninstall --delete-data de.linuxundich.Tretlager`).

## Setup
<!-- icon: configure -->

- **1. Check**: Graphics, Bluetooth, device announcement, disk space and internet. Nothing on the
  system changes, no password is needed.
- **2. Zwift**: Download and installation, about ten minutes. You can cancel at any time; the
  next start continues where it left off.
- **3.–5. Sign-in, sensors, done**: See the sections above.
- **Zwift on the NVIDIA card**: On laptops with two graphics chips Tretlager puts
  Zwift on the NVIDIA card itself (PRIME offload). If the card is switched off (envycontrol
  "integrated"), first run `sudo envycontrol -s hybrid`, reboot and run `flatpak update` (fetches the
  matching NVIDIA part for the Flatpak). Tretlager sets up graphics again on the next start.

## Troubleshooting
<!-- icon: help-hint; wide -->

- [emblem-important] **Heart rate far too high**: Moisten the electrodes, tighten the strap and
  wear only one strap. If that does not help, replace the strap's battery: a weak battery often
  gives erratic or too high readings.
- [view-refresh] **Sensor stays at “Searching for the device…”**: Pedal briefly or unclip the
  strap for a moment; the bridge searches every ten seconds. Bluetooth headphones on the same
  adapter crowd out the sensors while they play: disconnect them or connect them through a second
  adapter; Tretlager points this out.
- [data-warning] **Sensor is found but never connects**: It does not get along with the
  Bluetooth chip; Tretlager reports known cases on the sensor. Remedy: USB Bluetooth dongle.
- [network-bluetooth] **Sensor does not come back after a break**: Allow up to three minutes
  (see *Heart rate straps*). If the sensor then shows *unplug and plug in the Bluetooth adapter,
  or restart the computer*, Linux keeps a slow connection setting for it that only this clears;
  switching Bluetooth off and on does not help. If no connection comes up at all, the Bluetooth
  chip is stuck: Tretlager switches Bluetooth off and on once by itself, unless headphones or
  other devices are connected.
- [system-suspend-inhibited] **Screen dims or locks during the ride**: Switch on *Keep screen on
  during the ride* in the main window. It only applies while Zwift runs.
- [video-display] **Mouse clicks do not reach Zwift (two or more monitors)**: Leave *Zwift window*
  in the overview on *Automatic*. Then Zwift runs in its own Wine desktop that covers the whole
  monitor, and clicks arrive on every monitor. Alt+Tab switches to other programs as usual.
- [network-bluetooth] **The watch shows no connection to Zwift**: Zwift must be running. After
  Tretlager restarts, the watch finds it again by itself; if it does not, choose *Reconnect* in
  the watch app's menu.
- [network-wireless-disconnected] **Connection drops often**: Move the computer closer to the
  trainer or place a USB Bluetooth dongle on an extension cable next to the trainer.
- [network-bluetooth] **Zwift does not find the sensors**: Check under *Sensors* that the bridge
  is running and the sensors are connected; without a running Avahi (`avahi-daemon`) Zwift will not
  find them. With the Companion app: same network for phone and computer, no VPN, app open,
  signed in with the same account and allowed to use Bluetooth (Android: *Nearby devices*); then restart the app while Zwift is running.
- [battery-low] **Zwift hangs after plugging or unplugging the power adapter**: Close it with
  Alt+F4 and restart it with the power adapter connected; if that does not help, restart the
  computer.
- [video-display] **Blurry picture on Plasma**: *System Settings* → *Display* → *Legacy
  Applications (X11)* → *Apply scaling themselves*.
- [update-none] **Zwift does not start after an update**: Sidebar → *Check setup*. The backup
  taken before the update is kept.
- [view-fullscreen] **Zwift's picture sticks out over the edge of the screen**: Double-click
  Zwift's title bar twice (restore, maximise). Tretlager remembers the monitor Zwift was on and
  opens it there next time.
- [debug-run] **Reporting a problem**: *About Tretlager* → *Error reports*: switch on *Detailed
  logging*, reproduce the problem, then *Save error report…* and send the ZIP file to the
  developer. It contains system information and the logs of Tretlager, the sensor bridge, Wine and
  Zwift (Zwift's log also lists the names of nearby riders); sign-in data, passwords and e-mail
  addresses are removed. Alternatively start with *Start with detailed logging* from the
  application menu (right-click on Tretlager) or `flatpak run de.linuxundich.Tretlager --debug`.
