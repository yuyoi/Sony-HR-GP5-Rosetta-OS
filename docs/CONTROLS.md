# HR-GP5 controls map (firmware Ver1.03E, found 2026-10-16)

"From code" = read from the firmware, not yet confirmed by pressing the button on the unit.

## Buttons: 3 x 4 key matrix, 12 keys
- **Scanner:** `sub_0129B`. It drives latch `FD01` bits 0-2 low one row at a time and reads the 4 columns from `FD02`
  (read twice to debounce). It's called from the main loops.
- **Key state bytes:** `FDDC + k` (k = 0-11), on-chip RAM:
  - bit 0 = debounce stage, **bit 5 = held now**, **bit 7 = new press (event)**, bit 6 = released (event).
  - `key_read` `0x01225`: R4 = k -> R4 = that state byte (`BTST #5,R4` = held).
  - `sub_0123D` clears all 12 plus the dial deltas.
- **The UI dispatcher** (`0x00672`) consumes bit 7 events, see [MENU_MAP.md](MENU_MAP.md).

| k | row (FD01 bit) | button | handler on most screens |
|---|---|---|---|
| 0 | 0 | METER/TUNE | `0x00960` cycles meter / tuner (state byte `FD9E`) |
| 1 | 0 | A | per screen (slot A) |
| 2 | 0 | B | per screen |
| 3 | 0 | C | per screen |
| 4 | 1 | D | per screen |
| 5 | 1 | E | per screen |
| 6 | 1 | F | per screen |
| 7 | 1 | EDIT/PAGE | `0x0AD24` = enter EDIT; on page sets = next page |
| 8 | 2 | EXIT | `0x0705F` = back to PLAY (does nothing on PLAY) |
| 9 | 2 | SYSTEM | `0x0481F` = SYSTEM:Select |
| 10 | 2 | SAVE | `0x03198` = SAVE:Destination Select |
| 11 | 2 | BYPASS | `0x00824`: toggles RAM `0x462A0`, sends 0x8600 / 0x8601 (DSP), `FDB0` bit 3 |

The k -> button mapping comes from the handlers (SYSTEM opens "SYSTEM:Select", SAVE opens "SAVE:...", BYPASS
toggles the bypass flag, EXIT returns to the play loop, METER/TUNE cycles the meter/tuner state). The matrix rows
follow from the scanner.

## Power-on key combos (from code, `0x0022C-0x00272`)
| Hold at power on | What |
|---|---|
| **A + SYSTEM** (k1 + k9) | runs `0x0406` / `0x0479` (init?) then **factory TEST mode** at `0x05488` (ENC/PDL/SW/JOG checks, Serial Port Check, RAM test, ROM sum) |
| **BYPASS + EXIT** (k11 + k8) | runs `0x0406` / `0x0479`, then boots normally: **probably memory initialise (factory reset)**, not verified, so don't try it with patches you care about |

## Rocker and encoder (two controls, read from the MP5 1.11 scan code)
- **Rocker** (the TEST mode's "ENC"): a multi-position switch on the key matrix, row 0 (`FD01` bit 0 low), `FD02`
  bits 7-4. Sony's table at `0x134E` maps the position code to a step: centre `0xF` = 0, `0xB` / `0xE` = +1 / -1,
  `0x9` / `0xA` = +-2, `0xD` / `0x8` = +-5, all the way = +-10. The 5 ms tick writes the step to `FDE8` every 8
  ticks (`FDEA` counts down), every tick once held all the way for 100 ticks; `FDEC` counts the ticks held all the way.
- **Encoder** (the TEST mode's "JOG"): a counter on port `FD20`; each tick `FDE9` = +1 / -1 if it moved (`FDEB` =
  the last value), so one step per tick whatever the speed.
- `dial_delta` `0x006EF` returns `FDE8 + FDE9` in R4 and clears both: in Sony's screens the two do the same.
- In the dispatcher, a non-zero delta calls the screen's slot 12 handler with R4 = delta.
- **Rosetta (0.4.6)** patches `dial_delta` (`0x06EF`, the same code in both firmwares) to `dial_hook`: on a Rosetta
  pass (flag set by `ros_loop` right before the dispatcher) the rocker's step goes to the row / page logic and the
  dial is the encoder alone; Sony's screens get the sum as before. (0.4.5 took `FDE8` out before the dispatcher, but
  the dispatcher calls `0x2208` before it reads the dial, and rocker steps landing in that window still edited values.)
  The encoder edits the selected value row at once (no EDIT), else moves the selection; on number rows it
  accelerates by rate: >= 40 steps / s x2, >= 100 steps / s x4 (lists stay one entry per step). Sony's
  encoder scan is patched to add its steps into `FDE9` (it overwrote them every tick, losing steps during redraws).
  0.4.16 patches the rocker scan's write to `FDE8` (GP5 1.03 / MP5 1.02 `0x12F7`, GP5 1.10 / MP5 1.11 `0x130D`) to
  `rock_scan`: with ROSETTA up, letting go no longer writes 0 over a step that has not been read yet.
  The rocker: a flick = one row,
  held part way = rows keep moving (after 0.4 s, every 0.15 s), held all the way 0.35 s = the parent menu's next /
  previous page, again every 0.6 s. EDIT opens a submenu, EXIT leaves it. Sony's own screens are unchanged.

## Other inputs and outputs (from code)
- `FD03`: read by the DSP driver (status / handshake), see [MEMORY_MAP.md](MEMORY_MAP.md).
- `FDB2` bits 7-6 both set -> the main loop calls the BYPASS routine: probably the **bypass footswitch** (pedal jack).
- A/D: `FFE0` = battery (boot check, "Battery Low!!" below 0x71), `FFE2` = a pedal (`sub_00717`, the main loop
  reads it with hysteresis 2).
- `FD00`: control latch for the DSP host interface (also touched by the test mode).
- `FD01` bits 7-4: set from RAM `0x46299` at boot (`sub_00ED2`): LEDs or relays, not traced yet.
