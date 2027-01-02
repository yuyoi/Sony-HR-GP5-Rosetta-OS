<p align="center"><a href="https://yuyoi.github.io/"><img src="https://yuyoi.github.io/img/rosetta-os-banner.png" width="100%" alt="Rosetta OS, new firmware for old gear: pixel art of the Hex Girl in a dragon hoodie"></a></p>

# HR-GP5 Rosetta OS: the Sony HR-GP5 / HR-MP5 mod (custom firmware + polyphonic DSP synth)

**Sony HR-GP5 (HRGP5) and HR-MP5 (HRMP5) mod / custom OS / firmware upgrade**, tested on real hardware: a 15-voice
MIDI synth on the TMS57002 effects DSP, new menus and a Hex Girl boot. Website: https://yuyoi.github.io/Sony-HR-GP5-Rosetta-OS/

<p align="center"><img src="docs/hexgirl_boot.gif" width="684" alt="Hex girl boot animation on the HR-GP5 LCD"></p>

<p align="center"><a href="https://discord.gg/R3CQkFdRtf"><img src="https://img.shields.io/badge/Discord-join%20the%20Rosetta%20server-5865F2?logo=discord&logoColor=white" alt="Join the Discord"></a> <a href="https://www.facebook.com/profile.php?id=61598448387037"><img src="https://img.shields.io/badge/Facebook-follow%20Rosetta%20OS-0866FF?logo=facebook&logoColor=white" alt="Follow Rosetta OS on Facebook"></a></p>

A custom boot for the **Sony HR-GP5** (1994 half-rack guitar processor, same hardware as the HR-MP5). **Hex girl**,
the Rosetta mascot, slides up on the 228 x 40 LCD, blinks, smiles, then "JSW OS" and "ROSETTA" type in. After that the
stock HR-GP5 screen appears and the unit runs as normal. It's the same boot as the
[SP-808 Rosetta OS](https://github.com/yuyoi/Sp-808-rosetta-looper-OS-), now running on a Sony.

**It runs on a real HR-GP5.** One chip swap in the stock socket, no board mod.

> **Made by JunkSmithWizard (JSW) together with Claude (Anthropic's AI).** Claude did the reverse engineering
> (H8/500 disassembly, LCD and boot-flow mapping) and wrote the tools, the frame codec and the H8/500 player.
> JSW dumped the EPROM, drew Hex girl, called the shot to bring the Rosetta boot over, and burned and tested it on a
> real HR-GP5. From EPROM dump to Hex girl on the screen in under an hour.

**Legal:** this repo contains no Sony code or ROM data. You dump **your own** unit's EPROM and the tools patch it on
your PC. Don't share dumps, builds or disassembly listings: share this repo instead.

## Listen

Played live on a real unit over MIDI and recorded straight off its outputs (Rosetta 0.4.8, 15-voice RAW mode, no processing after):

- [audio/fifteen_voice_madness.mp3](audio/fifteen_voice_madness.mp3): 15-note chords and arpeggio storms, BITS 16 -> 4, RATE crush, a GLITCH wall
- [audio/filter_acid.mp3](audio/filter_acid.mp3): acid line + pads, CUTOFF and RESONANCE swept live (1251 CC moves)

## Status

| What | Status |
|---|---|
| Hex girl boot animation, then the stock boot screen | **hardware** |
| **Rosetta OS v0.1**: factory presets stripped to one INIT program (17 KB of page 0 freed), TEST mode off, SYSTEM -> B = **ROSET** screen | **hardware** |
| **DDS-DSP SAMPLER** (HR-MP5 build since 0.4.0, HR-GP5 build since 0.4.12): our own TMS57002 program replaces Sony's while the page is open. **8 voices (SMOOTH, interpolated) or 15 (RAW, nearest sample, with BITS 16 / 12 / 8 / 6 / 4, RATE crush and GLITCH)** play the DSP's delay RAM: SYNTH = one DDS oscillator (sine / saw / pulse + width) written as a 64-sample wavetable, SAMPLE = 1.5 s recorded from the input. Attack / decay / sustain / release, even / odd voices left / right with SPREAD, a stereo resonant low-pass, VOLUME, THRU for the guitar. **MIDI IN on all 16 channels**: 8-voice poly (or a CHORD per key), velocity, sustain pedal, all notes off. **MIDI remote** (`tools/keyslink.py`): CC 119 opens the page, CC 20-38 set every setting, SysEx loads TMS57002 programs and coefficients live. Panel test: PLAY, NOTE, CHORD up to an 8-note stack. All 256 DSP instructions used, packed by our own TMS57002 simulator + assembler + scheduler. Details in [docs/DSP.md](docs/DSP.md) | **works on hardware** (HR-MP5 build, 0.4.4, 2026-10-18, measured over an audio loop: silent at rest, MIDI notes in tune within 0.4 cents, 8-note polyphony, saw + CUTOFF, VOLUME / SPREAD / THRU / release; real-chip timing in DSP.md) |
| **Rosetta 0.4.16**: rocker flicks made while the screen was being redrawn could get lost. Sony's scan writes the rocker's step every 40 ms, and a 0 once it is let go, which wiped a step that had not been read yet. A step now stays until it is read | **emulator-tested** (at half CPU speed 0.4.15 lost 37 of 40 such flicks, 0.4.16 none) |
| **Rosetta 0.4.15** (CiderMassive's notes on 0.4.13: distortion when VOICES changes between 8 and 15, a small pop when CHORD changes): a program load leaves the TMS57002's data memory as it was, so the next program started on the last one's data, with a full-scale burst. A small silent program now clears that memory before every load. SYNTH voices that are already sounding keep their phase when a new chord or note takes them | **emulator-tested** |
| **Rosetta 0.4.14** (CiderMassive's hardware notes on 0.4.13): INIT, where the unit starts after a chip swap, now has every effect block off. It was a renamed Sony preset with blocks still on (HR-MP5: EQ1, EQ2 and the plate; HR-GP5: all but the distortion). BIT CRUSH: BITS 16 / 12 / 10 / 8 / 6 and RATE 1X / 2X / 4X (4 BIT, 8X and 16X are out, 10 BIT is new) | **emulator-tested** |
| **Rosetta 0.4.13: BIT CRUSH** (both builds, CiderMassive's idea): the live input through its own TMS57002 program while the page is open. BITS 16 / 12 / 8 / 6 / 4 (rounded, so a quiet input stays silent), RATE 1X-16X (each sample held), DRIVE up to 24 dB with clipping, the synth's resonant low-pass (CUTOFF 99 = off), MIX, LEVEL. Sony's TMS57002 effects are off while it runs; leaving the page brings them back. MIDI: CC 118 opens the page, CC 43-49 set BITS, RATE, DRIVE, CUTOFF, RESONANCE, MIX, LEVEL | **works on hardware** (HR-MP5 build, run in an HR-MP5 and in an HR-GP5 by CiderMassive, 2026-12-30; HR-GP5 build in an HR-GP5, same day) |
| **Rosetta 0.4.12** (DDS-DSP SAMPLER in the HR-GP5 build, Ver1.03 and Ver1.10): the same synth as in the HR-MP5 build, on the GP5's own copies of Sony's DSP routines. THRU follows each model's own output mix (GP5: 0.625 of DSP input si0; MP5: 0.5 si0 + si1). Both builds also keep Sony's blank-fill loads out of our DSP program when an effect changes while the page is open | **emulator-tested** |
| **Rosetta 0.4.11** (boot freeze after swapping a chip between an HR-GP5 and an HR-MP5, thanks CiderMassive): Sony starts on the last program used and never checks its effect numbers. The user programs stay in battery RAM when the chip changes, and the two models number their effects differently, so a program saved by the other one can hang the unit before the first screen (stock Sony code does the same). Rosetta now starts on INIT when another firmware used the RAM last, or when the last power-on never finished; user programs are kept. `--bootlog` makes a diagnostic HR-GP5 image that shows every boot step on the LCD | **works on hardware** (tester's HR-MP5 with the HR-GP5 Ver1.10-based build, 2026-12-28: it froze before, now it boots). The `--bootlog` image is emulator-tested |
| **Rosetta 0.4.10** (HR-MP5 freeze, thanks CiderMassive: DDS LOG 5): with a program whose EFFECT 1 tracks pitch and a signal playing, Sony's 5 ms tick reads the pitch from the TMS57002 and waits for it with no time limit; with our program in the DSP it never answers. Both tick reads are now skipped while the DDS-DSP page owns the DSP. Emulator: the old build does 123 such reads on the page, 0.4.10 none. ABOUT -> DDS LOG adds 7 / 8 (interrupts back on), DDS TICK = ticks after 7 | **works on hardware** (tester's HR-MP5, 2026-12-22: no more freeze) |
| **Rosetta 0.4.9** (tester notes from the Discord, thanks CiderMassive): changing VOICES keeps PLAY on and the chord comes back in the new program. **ABOUT -> DDS LOG** shows how far the last DDS-DSP page open got, kept over power-off: 1 = page open, 2-6 = program load (3 = waiting on Sony's program loader, 4 = program in, 5 = coefficients in), 10 + n = sending setting n, 40 = all settings sent, 50 = running. For the real HR-MP5 that freezes on this page or on CC 119 (HR-GP5 boards run it fine): open the page, power-cycle, read the number | **emulator-tested** |
| **Rocker and encoder split** (Rosetta 0.4.6): on Rosetta pages the encoder edits the selected value at once (accelerating on number rows), the rocker flicks one row / scrolls when held part way / changes page when held all the way. Sony's screens unchanged ([docs/CONTROLS.md](docs/CONTROLS.md)) | **0.4.5 on hardware (rocker still edited values: fixed in 0.4.6, emulator-tested)** |
| **Rosetta OS for the HR-MP5** (same source, `python tools/rosetta_build.py mp5`): presets out, Hex girl boot (player moved to page 0), ROSETTA menu, LFO on the MP5's 4 blocks (EQ1 / EFCT1 / EQ2 / EFCT2), INPUT meters. Addresses in `src/platform_mp5.asm`. Boots straight into ROSETTA (no Sony logo / PLAY screen) | **works on hardware** (2026-10-17) |
| **HR-MP5 firmware on the HR-GP5**: Sony's own HR-MP5 Ver1.11 (dual-chain, stereo / dual-mono model on the same board) runs on this unit; second input via the MP5 parts (R1001 off, R1003 + L201 linked, R201 100k, C201 22 uF, R212 0 ohm). Details in [docs/DSP.md](docs/DSP.md) | **works on hardware** |
| **Rosetta OS v0.3.5**: ROSETTA → INPUT: **raw ADC L/R meters** through the CPU's spare A/D inputs (needs a small wiring mod), and Sony's DSP meter with a SOURCE selector (see [docs/DSP.md](docs/DSP.md)) | **emulator-tested** |
| **Rosetta OS v0.3.2**: EDGE TEST removed again (v0.3.1 probe answered it on hardware: the glass is exactly 228 x 40) | **emulator-tested** |
| **Second input**: the board has the HR-MP5's (stereo model) input connectors unfitted, and the DSP already reads both ADC channels. Mod plan in [docs/DSP.md](docs/DSP.md) | **research** |
| **Rosetta OS v0.3**: **LFO** on any parameter of any block (triangle/sine/square/saw/random, rate, depth), through Sony's own DSP driver | **burned, hardware test pending** |
| **Rosetta OS v0.2**: Classic Mac page engine (folder-tab windows, 3 rows, scroll bar, edit box), ROSETTA menu: MODULATION, TEMPO (settings only so far), BOOT (Hex girl on/off, works), ABOUT. Settings kept in battery RAM | **emulator-tested** |
| Your own boot animation: any 228 x 40 GIF in, burnable ROM out | built, emulator-verified (same player) |
| Firmware map: CPU, LCD, boot flow, fonts, free space ([docs/FINDINGS.md](docs/FINDINGS.md)) | done |
| Buttons, dial, power-on combos ([docs/CONTROLS.md](docs/CONTROLS.md)) | mapped from code |
| UI engine, every screen, the settings-page engine ([docs/MENU_MAP.md](docs/MENU_MAP.md)) | mapped from code |
| Memory map: chips, ROM, RAM, I/O, programs, LCD API ([docs/MEMORY_MAP.md](docs/MEMORY_MAP.md)) | first pass |
| New menus (a ROSETTA page via the settings engine) | planned, needs page-0 ROM space |
| Animation speed | not timed on hardware yet (a guess at 50 ms per step) |
| Hidden SysEx hooks, new DSP effects (DSP = TI TMS57002) | to do |

## How it works

- **CPU:** Hitachi H8/500 family in maximum mode, firmware in one 128 KB EPROM (LE27C1001, DIP32).
- **LCD:** an Epson SED1330-class controller, 228 x 40 pixels, 6 pixels per byte. The firmware draws into a RAM copy of
  the screen and an interrupt streams it to the LCD.
- **The patch:** 6 bytes in the boot-screen routine call a 325-byte player in the EPROM's free space (about 2.6 KB
  is free at the end). Nothing else in the firmware changes.
- **The player** masks interrupts, decodes each frame into the firmware's own screen buffer, pushes it straight to
  the LCD, waits, and at the end hands the screen back to the firmware exactly as it found it. Then the stock boot
  screen draws.
- **The codec** ([tools/codec2.py](tools/codec2.py)) codes each frame as changes against the previous one: skips,
  fills, row and byte shifts (copy from ahead), XOR bytes, and replays of earlier frames. Hex girl's 45 frames go
  from 9.2 KB raw to 2.3 KB.
- **Every build is checked** before it's written: the builder runs the real player bytes in a small H8/500
  emulator and compares every frame that reaches the emulated LCD with your input.

## Quick start

1. **Dump your EPROM.** With a T48: `minipro -p "M27C1001@DIP32" -y -r dumps/hrgp5_eprom_read1.bin`.
   The tools expect firmware **Ver1.03E** (MD5 `4DB502640E1A799B2114D42262DBDFF9`) and refuse anything else.
2. `pip install pillow numpy`
3. `python tools/anim_build.py frames/rosetta_boot.gif --out build/hrgp5_rosetta.bin`
4. **Burn a new chip and keep your original EPROM.**
   - 27C010 / 27C1001: burn `build/hrgp5_rosetta.bin`.
   - **SST39SF040** (what we used): burn `build/hrgp5_rosetta_SST39SF040_x4.bin`, the same image 4 times, so the
     chip's two extra address pins don't matter in this socket: `minipro -p SST39SF040 -w build/hrgp5_rosetta_SST39SF040_x4.bin`.
5. Power off, swap the chip (notch the same way round), power on.

## Build Rosetta OS from your dump

```
python tools/rosetta_build.py gp5 --rom <your HR-GP5 dump>
python tools/rosetta_build.py mp5 --rom <your HR-MP5 dump>
```

- About a minute: it assembles, writes the 27C1001 image and the SST39SF040 x4 image to `build/`, and boots the
  result once in the emulator. Add `--test` for the full emulator suite (10-20 minutes, with progress).
- `gp5 --bootlog`: a diagnostic image. The LCD shows `BOOT nn TICK nn`; if the unit freezes, the number says where
  (list in `tools/rosetta_build.py`, `BOOTLOG`).
- **Sony versions it builds from:** HR-GP5 **Ver1.03** and **Ver1.10**, HR-MP5 **Ver1.02** and **Ver1.11** (E and J
  dumps both work: the tool checks the code, not the factory programs). Rosetta was written on GP5 1.03 / MP5 1.11; the
  other versions are ported by `tools/romport.py`, which lines a dump up with the reference one and writes every Sony
  address Rosetta uses to `tools/ports.py` (addresses only). A version that isn't listed: post the dump in the Rosetta
  Discord and it gets a port. The tool also tells you when a dump is the other model.

## Make your own boot animation

- Draw 228 x 40 frames, 1-bit (dark = pixel on). Start from `frames/TEMPLATE_blank_228x40.png`.
  Save an animated GIF (frame durations are used, in 50 ms steps) or a folder of numbered PNGs.
- `python tools/anim_build.py my_anim.gif --out build/my_boot.bin`. It writes the ROM, an x4 SST image,
  a preview GIF and the player listing.
- **Budget: about 2.3 KB after compression.** Small moving parts are cheap. Moves in whole rows, or sideways in steps
  of 6 px (one LCD byte), are nearly free. A completely new screen or a full flash costs up to 1.5 KB. The builder
  says how much is left, or how far over you are.
- `--tick` sets the speed (default `0x4B`, a guess at 50 ms per step; bigger = slower).

## Tools

| File | What |
|---|---|
| `tools/rosetta_build.py` | **builds Rosetta OS** from your dump: strip, assemble `src/rosetta.asm`, Hex girl, then an emulator tour with screenshots |
| `src/rosetta.asm` | the Rosetta OS code (page 0) |
| `tools/keyslink.py` | MIDI remote for the DDS-DSP SAMPLER: open the page, set settings, upload / poke TMS57002 programs (needs `mido`) |
| `tools/h85asm.py` | H8/500 assembler (every instruction checked against the disassembler) |
| `tools/gp5emu.py` | **HR-GP5 emulator**: boots the real firmware, renders the LCD, presses keys (`--keys SYSTEM,B --png x.png`) |
| `tools/anim_build.py` | frames in, patched ROM out (+ x4 SST image, preview, listing); all the checks above |
| `tools/codec2.py` | the frame codec (encoder, reference decoder) |
| `tools/gp5lcd.py` | LCD model; renders the stock boot screen from your dump to a PNG |
| `tools/h8500dis.py` | H8/500 disassembler (Python port of MAME's) with code tracing |
| `tools/gp5re.py` | annotated listing of your dump: follows the UI tables, names symbols, RAM and strings (keep `out/` to yourself) |
| `tools/symbols.py` | every address we've named so far |
| `tools/mklisting.py` | plain traced listing (older) |
| `tools/sp808_boot.py` | remakes `frames/rosetta_boot.gif` from the SP-808 repo's frames |
| `docs/FINDINGS.md` | boot flow, LCD, fonts, the boot patch |
| `docs/CONTROLS.md`, `docs/MENU_MAP.md`, `docs/MEMORY_MAP.md` | buttons, screens + settings engine, memory and I/O |

## Legal

Not affiliated with or endorsed by Sony. "Sony" and "HR-GP5" are trademarks of Sony Group Corporation. This repo
contains **no Sony code or data**: you build from your own EPROM dump. Hex girl art by JSW. `tools/h8500dis.py` is a
port of MAME's H8/500 disassembler (BSD-3-Clause, AJR). Burn at your own risk, and always keep your stock EPROM.

License: MIT (see `LICENSE`).

---

**Thanks for enjoying, and God bless you!** — JSW
