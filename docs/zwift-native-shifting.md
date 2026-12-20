# Research: Zwift's own virtual shifting through the bridge (2026-12-07)

Question: instead of rewriting the grade behind Zwift's back (docs/virtual-shifting.md), could
Tretlager let Zwift do the shifting, so Zwift shows its own gear in the HUD and no overlay is
needed?

## How Zwift's own shifting works

Two parts, both speaking Zwift's proprietary protocol (an opcode byte followed by a protobuf
message), reverse engineered by the community, not published by Zwift:

1. **Trainer**: a "Zwift Ready" trainer offers Zwift's service (`00000001-19ca-4651-86e5-fa29dcdd09d1`).
   Zwift sends it the gear ratio of the selected gear (Zwift's 24 ratios, 0.75–5.49, the same
   table Tretlager uses), the grade and rider/bike weight; the trainer computes the resistance.
2. **Shifter**: Zwift only offers virtual shifting while a Zwift Click, Play or Ride is paired.
   The Ride (unencrypted) needs a "RideOn" handshake, then sends button bitmaps (message `0x23`,
   shift up/down bits). Since January 2025 the Ride uses the 16-bit service `FC82`; Click and
   Play are encrypted. Advertising: manufacturer `0x094A`, device id 8 (Ride left), 9 (Click).

## Prior art

- **SHIFTR** (JuergenLeber/SHIFTR, fork andrewbmoss/SHIFTR with an FTMS backend, GPL-3.0): an
  ESP32 bridge that does exactly the trainer part. It connects to a BLE trainer, shows up in Zwift
  over Direct Connect speaking the Zwift protocol, and turns Zwift's gear, grade and ERG commands
  into FTMS or FE-C. The shifter is still a real Zwift Click/Play, paired **over Bluetooth**.
- **SwiftGears** (iOS, MIT), **TrainerHUD** (macOS): shift a KICKR CORE Zwift One with a Zwift
  Ride without Zwift; message layout from SHIFTR and Makinolo.
- **zwift-joypad-android** (MIT): an Android phone advertises as a "Zwift Ride" and pairs with
  Zwift as a Controls device; tested with Zwift on macOS.
- Makinolo's write-ups (Zwift Play, Zwift Ride, trainer protocol) are the common source.

## What it would mean for Tretlager

- **Trainer part: doable.** The bridge already serves DIRCON. It would add Zwift's service there,
  take the gear ratio and grade from Zwift and drive the KICKR over FTMS, like SHIFTR. The
  physics in `shifting.py` stays useful. The KICKR on tinytin does not advertise Zwift's service
  itself (only FTMS, Cycling Power and Wahoo's own services), so pass-through is not an option.
- **Shifter part: the blocker.** Zwift expects the Click/Play/Ride over Bluetooth. Under Wine,
  Zwift has no working Bluetooth (GATT notifications and writes are stubs, docs/HARDWARE.md);
  that is why the bridge exists. Whether Zwift accepts a controller over Direct Connect is not
  documented anywhere found; none of the projects above does it. Without that, Zwift never turns
  shifting on, and the trainer part alone is useless.
- **Maintenance**: proprietary and moving. The Ride changed its service UUID with a firmware
  update in January 2025, Click/Play need encryption, a Ride on firmware 1.3+ has to be unlocked
  in Zwift once a day. Every Zwift update can break it; the current FTMS grade rewrite only
  depends on the public FTMS standard.
- **Licence**: SHIFTR is GPL-3.0 (only); reading it to learn the protocol is fine, copying code
  would tie that part to GPL-3.0. Tretlager is GPL-3.0-or-later.

## Experiment on tinytin (2026-12-07): negative

A script served Zwift's controller service over DIRCON (the DIRCON code from
`tretlager/wristpilot`, the same way the watch remote offers its Sterzo steering), announced with
`avahi-publish` as "Zwift SF2" (the name a real Ride advertises) with `ble-service-uuids` set to
the service. It answered the Ride handshake ("RideOn", info request `00 08 00`) and would have sent
shift-up presses (message `0x23`) once Zwift listened.

- Variant 1, old service `00000001-19ca-4651-86e5-fa29dcdd09d1`: Zwift never connected.
- Variant 2, new service `FC82`: Zwift never connected.
- In Zwift's pairing screen, *Controls*, filter *All*: only the Sterzo of the watch remote.

Zwift found the Sterzo over the same mDNS and DIRCON path, so the announcement itself works:
Zwift does not take Zwift controllers from Direct Connect, at least not with only the service in
the TXT record. A real Ride is recognised by its BLE manufacturer data (`0x094A`), which DIRCON
cannot carry. Without a controller Zwift never turns its own shifting on.

## Result

Not possible with Zwift under Wine as of now: Zwift wants its controller over Bluetooth, and the
experiment above shows it does not take one over Direct Connect. The own grade rewrite and the
gear overlay stay. Worth another look only if Wine gets working Bluetooth GATT or Zwift starts
listing controllers from Direct Connect.

## Follow-up: trainer service only (experimental, untested)

The result above is about the controller (Ride/Click) over DIRCON. A rider whose Click already
reaches Zwift another way (the Companion phone app) hits a different problem: Zwift sees a
generic trainer and says it cannot shift. The `native` option in `ShiftingConfig` (Shifting page,
"Zwift's own shifting") addresses only that part:

- `bridge/zwiftsvc.py` describes Zwift's trainer service (`00000001-19ca-4651-86e5-fa29dcdd09d1`,
  ASYNC / SYNC_RX / SYNC_TX), the RideOn handshake, the command decoder and the riding data.
- The bridge offers it over DIRCON next to FTMS. Zwift sends gear ratio, rider and bike weight
  and the simulation values; `Shifter` turns the ratio into a gradient (same physics as the Di2
  mode) and writes it to the trainer. ERG targets are passed on. Power and cadence go back.
- The protocol was written from the protocol facts (SHIFTR notes, vshift, virtual-cog), not copied.

Not verified against real Zwift: whether Zwift accepts the service, whether the Companion then
forwards shift presses, and the grade scale (decoded as zigzag / 100; SHIFTR does not halve).
The bridge logs and traces the decoded grade so it can be compared with Zwift's HUD.

Sources (local copies were made with `werkbank web`, not kept in the repo):
- https://github.com/andrewbmoss/SHIFTR (README, VirtualShifting.md)
- https://github.com/WouterWisse/swift-gears
- https://github.com/rainyx/zwift-joypad-android
- https://www.makinolo.com/blog/2024/07/26/zwift-ride-protocol/
- https://www.makinolo.com/blog/2023/10/08/connecting-to-zwift-play-controllers/
- https://www.makinolo.com/blog/2024/10/20/zwift-trainer-protocol/ (named by SwiftGears, not read)

### Provenance and licence (2026-12-18)

The trainer-service code (`tretlager/bridge/zwiftsvc.py` and the parts of `device.py`,
`service.py`, `shifting.py`) was contributed as a patch by a user (Tommi, CRM mail 248),
written with an AI assistant from public protocol descriptions (Makinolo's write-ups, the
MIT-licensed vshift and virtual-cog projects). SHIFTR (GPL-3.0, no "only"/"or later" statement
in its sources) was read to learn the protocol. Compared with SHIFTR: no code is shared (Python
against C++), only the two fixed handshake answers (`RIDE_ON_REPLY`, `RIDE_ON_ASYNC`) are byte
for byte the same, because Zwift expects exactly these bytes. Checked on 2026-12-18 for the
constants and the module header, not line by line for `device.py` and `service.py`.

Licence: Tretlager stays GPL-3.0-or-later. GPLv3 and GPL-3.0-or-later combine into a GPLv3
work, so nothing needs to be harmonised. Should the code ever turn out to be derived from SHIFTR
after all, mark only `zwiftsvc.py` as `GPL-3.0-only` (SPDX header); nothing else changes.
The contributor confirmed by mail on 2026-12-20: the patch is contributed under
GPL-3.0-or-later, and no code was copied from SHIFTR, only the protocol was read. He
also confirmed that shifting with a Zwift Click through the Companion phone app works (a full
10-minute ride, shifting and the other Click buttons). Credit as "a user" at his request.

### Test build with logging (2026-12-20)

Tommi's ride with Click and Cog through the Companion app worked (see above). To find out what
is missing for a complete Click + Cog setup, `zwift-service.log` records everything Zwift sends to
the bridge, and `tretlager.bridge.clickprobe` shows what a Click offers over Bluetooth and what its
buttons send. Open questions it should answer: which information requests (`0x00`, `0x41`) Zwift
sends to the trainer service and whether it waits for answers; whether Zwift writes anything
when the Cog or a gear change is detected; whether the Click answers `RideOn` unencrypted
(Ride) or starts the key exchange (Click, Play) and which notifications the buttons produce.
Not tested against hardware: the tool was written from the protocol descriptions only.
