# Virtual shifting with Shimano Di2 buttons (plan)

Status: built (unreleased), not yet tested with a real Di2 and trainer. Decided on 2026-12-07:
interface A (own page *Shifting*), feel 1 (ratio physics), gear display I (always in the Zwift
window). Code: `tretlager/bridge/{shifting,di2}.py`, `core/gearoverlay.py`, `kde/qml/ShiftingPage.qml`,
`kde/qml/GearOverlay.qml`.
Model: BikeControl's virtual shifting (bikecontrol.app/virtual-shifting), which sits between
trainer and app and changes the resistance itself on FTMS trainers.

## Idea

The chain stays on one real gear. A press on a Di2 button shifts a *virtual* gear; the sensor
bridge rewrites the simulation grade Zwift sends to the trainer so that it feels like that gear.
Zwift does not know about it: speed and power in the game stay what the trainer measures.
Zwift's own virtual shifting is not used; it needs a "Zwift Ready" trainer and Zwift's
proprietary protocol.

## Pieces

### 1. Di2 as a bridge device (role `shifter`)

Facts from BikeControl's source (OpenBikeControl/bikecontrol; the UUIDs are public in tag 5.0,
`lib/bluetooth/devices/shimano/shimano_di2.dart`, since then moved into a closed package):

- Service `000018ef-5348-494d-414e-4f5f424c4500` (runtime D-Fly service, "SHIMANO_BLE" in the UUID)
- Characteristic `00002ac2-5348-494d-414e-4f5f424c4500`: D-Fly channel state, **indications**,
  also readable
- No bonding needed for this path. The buttons must be assigned to D-Fly channels in Shimano
  E-TUBE (Ch1–Ch4).
- Report: byte 0 = report counter (a new link starts at `0x20`), then one byte per channel.
  High nibble per channel: `0xF_` not pressed, `0x1_` short press, `0x2_` long press,
  `0x4_` quick follow-up press (count as a short press), anything else = released.
  A short press after a long press stays "held" until released. A link's first report
  (`0x20`) already carries a press; a later first report only gives the starting state.
- BikeControl also has a "button mode" over the E-TUBE config service `000018ff-…` (passkey,
  bonding) that turns the shift paddles into buttons without E-TUBE. That code is closed;
  out of scope here.

The bridge connects the Di2 like any other device (same adapter, `connect_lock`), but does not
offer it over DIRCON and does not announce it over mDNS.

### 2. Gear state and grade rewriting in the bridge

Hook: `BridgedDevice.write()` for the FTMS Control Point (`0x2AD9`) of the trainer.

- Op code `0x11` Set Indoor Bike Simulation Parameters: wind (sint16, 0.001 m/s),
  grade (sint16, 0.01 %), Crr (uint8, 0.0001), Cw (uint8, 0.01 kg/m). Keep Zwift's last values,
  forward a copy with the rewritten grade; Zwift still gets the trainer's answer as now.
- On a shift, and when the speed changes noticeably (throttled, at most 1/s), the bridge sends
  `0x11` with the new grade itself. The trainer's indication for these writes must **not**
  reach Zwift (Zwift would see an answer to a command it never sent).
- Op code `0x05` Set Target Power (ERG, workouts): passed through unchanged, shifting rests.
- Other op codes: unchanged.

Feel, two candidates (decision open, see mockup):

1. **Ratio (physics)**: `k = ratio(gear) / ratio(reference)`. Road force
   `F(g, v) = m·9.81·(sin θ + Crr·cos θ) + Cw·(v + w)²`, θ = atan(g). The rider in the virtual
   gear at the same cadence would ride `v·k` and needs `k·F(g, v·k)` at the real wheel.
   Solve `F(g', v) = k·F(g, v·k)` for g' with v = speed from Indoor Bike Data, clamp to the
   trainer's range (about −10 … +20 %). Works on the flat and downhill. Saturates quickly in
   high gears at speed (aero term grows with k³); clamp and maybe damp.
2. **Offset**: `g' = g + (gear − reference) · step` (qdomyos-zwift style). Simple, predictable,
   no speed needed, feels too light at high speed.

Gear table default as BikeControl: 24 gears, 0.75 … 5.49, reference gear 12 = 2.40. The real
gear the chain stays on is configurable and maps to the reference gear.

Note: Zwift's "trainer difficulty" (default 50 %) has already scaled the grade before it reaches
the bridge.

### 3. D-Bus and interface

- Bridge: `Shift(i delta)`, `SetShifting(s json)` (on/off, mode, table, button mapping,
  weight), state in the `Changed` JSON (`shifting: {gear, gears, zwift_grade, trainer_grade, erg}`).
- KDE interface: page or card per the mockup; `−`/`+` buttons for testing without a Di2.
- Gear display over Zwift (decision open): a small always-on-top window over the Zwift window,
  or only in Tretlager. Optionally on the Wristpilot watch (haptic on shift).

## Risks and checks

- Which trainers accept frequent `0x11` writes without lag (KICKR: Zwift itself sends about 1/s).
- Bridge-originated control point writes interleaved with Zwift's: serialise per trainer.
- Di2 range and sleep: the derailleur sleeps after inactivity; reconnect like other sensors.
- Testing without hardware: simulated Di2 (`--sim`) and a fake FTMS trainer in `tests/`.

## Decisions

- Interface A, feel 1, gear display I (corner selectable, Plasma only: a KWin script keeps the
  window above Zwift and places it).
- Buttons: the extra hood buttons on D-Fly channels (help text); the paddles keep shifting the real
  derailleur. Channel mapping is configurable (easier, harder, nothing), hold = three gears.
- Not in the wizard; off by default.

## Open

- Test with KICKR + Di2 on tinytin: D-Fly reports of the real derailleur, trainer lag on frequent
  `0x11` writes, how the physics feels (maybe damp high gears).
- Other button sources (keyboard, watch, Zwift Click) not yet.
