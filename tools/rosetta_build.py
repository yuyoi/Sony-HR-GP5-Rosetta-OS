# Build Rosetta OS from a stock Sony dump:
#   python -I tools/rosetta_build.py            -> HR-GP5 (Ver1.03E dump)  build/hrgp5_rosetta_os.bin (+ x4, listings)
#   python -I tools/rosetta_build.py mp5        -> HR-MP5 (Ver1.11 dump)   build/hrmp5_rosetta_os.bin
# Steps: strip factory presets (programs 0-99 -> one INIT program), TEST mode off, ROSETTA code into the freed
# page-0 space, SYSTEM:Select B = ROSET, Hex girl boot, then boot it in the emulator and screenshot.
# Model-specific addresses: PLATFORMS below + src/platform_<model>.asm.
import sys, os, hashlib, struct, re
sys.path.insert(0, os.path.dirname(__file__))
from h85asm import Asm
import anim_build, gp5emu
try: from ports import VARIANTS                                          # other Sony versions (tools/romport.py)
except ImportError: VARIANTS = {}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
VERSION = "0.4.16"
PRESET_LEN = 0xB0

# HR-MP5 Ver1.11 dumps differ in filler bytes (between routines, after RTS) and the factory programs: 1.11E has values
# where the 1.11J dump has FF. These offsets (no Sony data, just positions) are ignored when checking a dump.
MP5_111_FILL = [
    0x0048B, 0x005E3, 0x00EE7, 0x01221, 0x01541, 0x01AFF, 0x021DD, 0x02575, 0x03227, 0x032C7, 0x03713, 0x03A6D,
    0x03B29, 0x03CAF, 0x03D6F, 0x03DEF, 0x03ED5, 0x0410D, 0x04165, 0x041BD, 0x04A01, 0x054A5, 0x057EF, 0x0613F,
    0x0616B, 0x062FF, 0x06B19, 0x06F45, 0x071B7, 0x07279, 0x0860D, 0x08871, 0x088C1, 0x08943, 0x08DCD, 0x08EBB,
    0x08F49, 0x09171, 0x0922B, 0x09643, 0x097BB, 0x09871, 0x09A51, 0x09B7D, 0x09D9F, 0x0A277, 0x0A499, 0x0A79D,
    0x0A839, 0x0A8B9, 0x0A9F3, 0x0AE85, 0x0B359, 0x0B46D, 0x0B631, 0x0B7D3, 0x0B7D4, 0x1340F, 0x135E1, 0x14955,
    0x14A01, 0x14A65, 0x14A7B, 0x14A93, 0x14AA7, 0x14ABD, 0x14AD7, 0x14AF3, 0x14B11, 0x14B2D, 0x14B4D, 0x14B6B,
    0x14B85, 0x14B9D, 0x14BB3, 0x14BCD, 0x14BE7, 0x14D4F, 0x14D71, 0x150B1, 0x17249, 0x173A5, 0x173FD, 0x174AF,
    0x17571, 0x1757D, 0x17583, 0x17635, 0x1763B, 0x17641, 0x1764D, 0x176D5, 0x17705, 0x17745, 0x1774B, 0x17759,
    0x177E1, 0x177F9, 0x1781B, 0x1785F, 0x17865, 0x178AD, 0x1791F, 0x179D3, 0x17ACD, 0x17C47, 0x17C8B, 0x17CFF,
    0x17DC9, 0x17DDD, 0x17DFD, 0x17E11, 0x17E4D, 0x17E53, 0x17E59, 0x17E99, 0x17EAD, 0x17EB1, 0x17F35, 0x17F69,
    0x17F93, 0x1808F, 0x180EB, 0x18133, 0x18163, 0x181A5, 0x18201, 0x182F1, 0x18323, 0x1835B, 0x183BF, 0x183F7,
    0x18425, 0x1853F, 0x18563, 0x18657, 0x18699, 0x187AD, 0x1881D, 0x1899B, 0x189FF, 0x18B97, 0x18CD9, 0x18DEB,
    0x18E87, 0x1901F, 0x19083, 0x190F9, 0x19111, 0x19213, 0x1930D, 0x1933D, 0x193A1, 0x193DF, 0x19567, 0x197AD,
    0x1AB61, 0x1FFFF,
]

# Everything model-specific. GP5 = HR-GP5 Ver1.03E (EPROM GP5-E1), MP5 = HR-MP5 Ver1.11 (dump rom1_11j).
PLATFORMS = {
    "gp5": dict(
        rom_in=anim_build.ROM_IN, md5=anim_build.STOCK_MD5, ver=(0xAC88, b"Ver1.03"), fill=[],
        code_md5="57e5731eecdf414de22e10962eda5ad8",
        presets=0xB318, init_from=8,   # "Transparnt" -> INIT
        free_end=0xF7D8, rosetta_base=0xB3D0, src="platform_gp5.asm", out="hrgp5_rosetta_os.bin",
        prog_patches=[(0x1890, "a5 ac 0c b3 18 24", "5c b3 18 00 00 00"),           # prog_addr:    MOV.W #INIT,R4
                      (0x18CB, "a5 a8 0c b3 18 20", "58 b3 18 00 00 00")],          # prog_addr_dp: MOV.W #INIT,R0
        cwrite_stub="18 56 b3 11 19",                                               # JSR @0x56B3 ; PRTS
        select=(0x4840, "49 d0", 0x4842, "48 87", "48 29"), names=(0x4801, 0x4807),
        edtab=0x8044, edit_end=None,
        blocks=[(0x3C, 0x00), (0x44, 0x03), (0x4C, 0x0A), (0x5C, 0x0D), (0x78, 0x23), (0x94, 0x2B)],
        base_text="SONY 1.03E",
        play_entry=0x705F,
        anim=dict(hook=0x2558, hook_orig=bytes.fromhex("18 10 21 04 04 8d"), player=0x1F5A0, limit=0x1FFD7),
        keys=dict(stubs=[(0x1FFD7, "15 fd 10 06 04 18 56 b8 11 19"),                # KST_CW: FD10 = 4, JSR @0x56B8, PRTS
                         (0x1FFE1, "15 fd 10 06 04 18 55 ee 11 19"),                # KST_PL: program load (PLOAD stays on)
                         (0x1FFEB, "15 fd 10 06 04 18 55 db 18 56 2f 11 19")],      # KST_CL: + coefficients, release
                  gates=[(0x156B3, "gate_cw"), (0x1563A, "gate_cw2"), (0x155E9, "gate_pl"), (0x155D6, "gate_cl"),
                         (0x15593, "gate_fp"), (0x15580, "gate_fc"),
                         (0x14DA1, "gate_mr"), (0x14EDA, "gate_tn"), (0x150E0, "gate_tn2")],
                  midi=(0x1EF8, "15 ff dd 81", "midi_rx")),
        tick=dict(read=0x15158, fx=0x5D, typ=0x0A, sub=0x65), poke=(0x3E, 0x46, 0x4E, 0x5E, 0x7A, 0x96)),
    "mp5": dict(
        rom_in=os.path.join(ROOT, "dumps", "mp5_rom1_11j", "rom1_11j.bin"), md5="002beb9c2786500aa11818c98af6026b",
        ver=(0xB26C, b"Ver1.11"), fill=MP5_111_FILL,
        code_md5="a29c4ac9a2318373e2622385ff334236",
        presets=0xB7D6, init_from=0,                                                 # "Plate Hall" -> INIT
        free_end=0xFD00, rosetta_base=0xB890, src="platform_mp5.asm", out="hrmp5_rosetta_os.bin",
        prog_patches=[(0x18AE, "a5 ac 0c b7 d6 24", "5c b7 d6 00 00 00"),
                      (0x18E9, "a5 a8 0c b7 d6 20", "58 b7 d6 00 00 00")],
        cwrite_stub="18 47 55 11 19",                                               # JSR @0x4755 ; PRTS
        select=(0x485E, "49 ee", 0x4860, "48 a5", "48 47"), names=(0x481F, 0x4825),
        edtab=0x860E, edit_end=0x35,                                                 # id 0x35 = LEVEL
        blocks=[(0x38, 0x00), (0x4A, 0x02), (0x74, 0x1F), (0x86, 0x21)],             # EQ1, EFCT1, EQ2, EFCT2
        base_text="SONY MP5 1.11",
        play_entry=0x7069,
        anim=dict(hook=0x2576, hook_orig=bytes.fromhex("18 10 37 04 04 8d"), player=None, limit=0xFD00),
        keys=dict(stubs=[(0x1FFB8, "15 fd 10 06 04 18 47 5a 11 19"),                # KST_CW: FD10 = 4, JSR @0x475A, PRTS
                         (0x1FFC2, "15 fd 10 06 04 18 46 90 11 19"),                # KST_PL: program load (PLOAD stays on)
                         (0x1FFCC, "15 fd 10 06 04 18 46 7d 18 46 d1 11 19")],      # KST_CL: + coefficients, release
                  gates=[(0x14755, "gate_cw"), (0x146DC, "gate_cw2"), (0x1468B, "gate_pl"), (0x14678, "gate_cl"),
                         (0x14635, "gate_fp"), (0x14622, "gate_fc"),
                         (0x13E43, "gate_mr"), (0x13F7C, "gate_tn"), (0x14182, "gate_tn2")],
                  midi=(0x1F16, "15 ff dd 81", "midi_rx")),                          # MIDI IN interrupt: MOV.B @FFDD,R1 -> JSR
        tick=dict(read=0x141FA, fx=0x4B, typ=0x17, sub=0x53), poke=(0x3A, 0x3C, 0x4C, 0x4E, 0x76, 0x8A)),
}
KEYS_ITEM = """        .dw     l_keys
        .db     K_SUB, 0
        .dw     pg_keys, 0
        .dw     t_crush
        .db     K_SUB, 0
        .dw     pg_crush, 0
"""


KEYS_ABOUT = """        .dw     l_dlog
        .db     K_NUM, 99
        .dw     K_STEP, 0
        .dw     l_dtick
        .db     K_NUM, 99
        .dw     K_DT, 0
"""
                                                                     # DDS LOG: how far the last DDS-DSP page open got
                                                                     # (1 open, 2-6 program load, 10+n setting n, 40 all
                                                                     # sent, 50 running); kept over power-off


def root_key(k, model):
    """root-menu row keys: with the synth the root has DDS-DSP SAMPLER and BIT CRUSH as rows A and B,
    the rest two rows down (E: row 7, past the keys)"""
    if model in PLATFORMS and "keys" in PLATFORMS[model] and k in "ABCDE": return chr(ord(k) + 2)
    return k


SITES = {}                                                               # fixed patch sites moved in another Sony version


def patch(rom, addr, old, new):
    old = bytes.fromhex(old) if isinstance(old, str) else old
    new = bytes.fromhex(new) if isinstance(new, str) else new
    if addr in SITES: addr, old = SITES[addr][0], bytes.fromhex(SITES[addr][1])
    assert len(old) == len(new), hex(addr)
    assert rom[addr:addr + len(old)] == old, "patch %05X: expected %s, found %s" % (addr, old.hex(" "), rom[addr:addr + len(old)].hex(" "))
    rom[addr:addr + len(new)] = new


# BOOT LOG (--bootlog, HR-GP5 only): the calls on the power-on path, in order. Same addresses in Ver1.03 and Ver1.10.
BOOTLOG = [0x020D, 0x0210, 0x022C, 0x0237, 0x024D,                                 # 1-5 reset
           0x05EF, 0x0601, 0x0618, 0x0621, 0x0624, 0x0627, 0x062A, 0x0630,         # 6-13 main init (12 = LCD set-up)
           0x14374, 0x143C8, 0x14401, 0x14441,                                     # 14-17 DSP reset + first handshake
           0x14377, 0x1445D, 0x1437D, 0x144D5, 0x144D8, 0x144DB, 0x144E4,          # 18-24 DSP #2 (FD10 = 7)
           0x144ED, 0x144F3, 0x144F6, 0x144F9, 0x14502, 0x14380,                   # 25-29 DSP #2, 30 = TMS57002 load
           0x14389, 0x1438F, 0x14392, 0x1444A, 0x1444D, 0x14454,                   # 31-36 program / coefficients, un-mute
           0x063B, 0x063E, 0x0641, 0x0650, 0x0656, 0x0659, 0x065C]                 # 37-43 interrupts on, 38 = Hex girl
BOOTLOG_TICK = [0x050B, 0x1439D, 0x143A0, 0x143A3, 0x143A9, 0x143B2, 0x143B5, 0x143B8, 0x051D, 0x0520]   # TICK 1-10
BOOTLOG_G1 = 0x1FFF8


def bootlog_src(rom):
    rows = ["bl_tab:"]
    for sites, base in ((BOOTLOG_TICK, 0x81), (BOOTLOG, 1)):
        for i, a in enumerate(sites):
            assert rom[a] == 0x18, "bootlog: no JSR at %05X" % a
            rows.append("        .dw     0x%04X, 0x%04X, %d" % ((a + 3) & 0xFFFF, rom[a + 1] << 8 | rom[a + 2], base + i))
    assert len({(a & 0xFFFF) for a in BOOTLOG + BOOTLOG_TICK}) == len(BOOTLOG + BOOTLOG_TICK)
    return "\n        .equ BL_LCDOK, %d\n" % (BOOTLOG.index(0x062A) + 2) + \
        open(os.path.join(ROOT, "src", "bootlog.asm"), encoding="utf-8").read() + "\n".join(rows) + "\n"


def big_width(rom, text):
    w = 0
    for ch in text.encode():
        p = 0x10000 | ((rom[0x112F4 + (ch & 0x7F) * 2] << 8) | rom[0x112F5 + (ch & 0x7F) * 2])
        w += rom[p]
    return w


def edit_table_len(rom, edtab):
    n = 0
    while True:
        e = edtab + n * 8
        p = (rom[e] << 8) | rom[e + 1]
        name = rom[e + 2:e + 8]
        if not (0x7000 <= p < 0xB000 and name[-1] == 0 and all(32 <= c < 127 for c in name[:name.index(0)])): return n
        n += 1


def gen_tables(rom, pf):
    """LFO rate table (0.05-15 Hz at a 100 Hz update), sine table, block table (offset, id base, type count)"""
    import math
    n = pf["edit_end"] if pf["edit_end"] is not None else edit_table_len(rom, pf["edtab"])
    bases = [b for o, b in pf["blocks"]] + [n]
    rates = [round(0.05 * (15 / 0.05) ** (r / 99) * 65536 / 100) for r in range(100)]
    sine = [round(127 * math.sin(2 * math.pi * i / 256)) & 0xFF for i in range(256)]
    out = ["        .align 2", "rate_tab:"]
    for i in range(0, 100, 10): out.append("        .dw     " + ", ".join(str(v) for v in rates[i:i + 10]))
    out.append("sine_tab:")
    for i in range(0, 256, 16): out.append("        .db     " + ", ".join(str(v) for v in sine[i:i + 16]))
    thr = [max(1, round(255 * 10 ** (-(24 - i) * 2 / 20))) for i in range(1, 25)]   # ADC p-p thresholds, 2 dB apart
    out.append("thr_tab:")
    out.append("        .db     " + ", ".join(str(v) for v in thr))
    out.append("        .align 2")
    out.append("blk_tab:")
    for k, (o, b) in enumerate(pf["blocks"]): out.append("        .db     %d, %d, %d, 0" % (o, b, bases[k + 1] - b))
    return "\n".join(out) + "\n"


REF_PRESETS = {m: p["presets"] for m, p in PLATFORMS.items()}                # in the reference dumps (rom_in)
NAMES = {"gp5": "HR-GP5", "mp5": "HR-MP5"}


def code_md5(rom, pf):
    """md5 of the dump with the factory programs and the known filler bytes set to FF: the same for every dump of
    one Sony version (1.11E and 1.11J, a dump with or without its region byte)"""
    r = bytearray(rom)
    r[pf["presets"]:pf["free_end"]] = b"\xff" * (pf["free_end"] - pf["presets"])
    for a in pf["fill"]: r[a] = 0xFF
    return hashlib.md5(r).hexdigest()


def load_dump(model, path=None):
    """read a stock dump and check it is a Sony version Rosetta knows; returns (rom, note)"""
    pf = PLATFORMS[model]
    path = path or pf["rom_in"]
    if not os.path.exists(path):
        sys.exit("no dump at %s: dump your %s EPROM (27C1001, 128 KB) and pass it with --rom <file>" % (path, NAMES[model]))
    rom = bytearray(open(path, "rb").read())
    if len(rom) == 4 * 0x20000 and rom[:0x20000] * 4 == rom: rom = rom[:0x20000]       # an x4 SST image
    if len(rom) != 0x20000:
        sys.exit("%s is %d bytes: a %s dump is 131072 bytes (27C1001)" % (path, len(rom), NAMES[model]))
    other = "mp5" if model == "gp5" else "gp5"
    a, want = pf["ver"]
    for key, var in VARIANTS.items():
        if var["model"] != model: continue
        va, vw = var["ver"]
        if rom[va:va + len(vw)] == vw:
            if code_md5(rom, var) != var["code_md5"]:
                sys.exit("%s says %s but its code differs from the %s dump Rosetta was ported from (a bad read? read it "
                         "again and compare the two files)" % (path, vw.decode(), vw.decode()))
            return rom, "%s %s dump (ported: tools/ports.py)" % (NAMES[model], vw.decode()), var
    if rom[a:a + len(want)] != want:
        if rom[PLATFORMS[other]["ver"][0]:][:3] == b"Ver" or any(
                rom[v["ver"][0]:][:len(v["ver"][1])] == v["ver"][1] for v in VARIANTS.values() if v["model"] == other):
            sys.exit("%s looks like an %s dump: run  python tools/rosetta_build.py %s --rom %s"
                     % (path, NAMES[other], other, path))
        import re
        m = re.search(rb"Ver[0-9]\.[0-9]{2}", rom)
        known = [want.decode()] + [v["ver"][1].decode() for v in VARIANTS.values() if v["model"] == model]
        sys.exit("%s is %s %s, a Sony version Rosetta has no address table for yet (it knows %s). Send the dump to "
                 "the Rosetta Discord and it gets ported; meanwhile the image from any known version runs on every %s "
                 "(same hardware)." % (path, NAMES[model], m.group().decode() if m else "an unknown version",
                                       ", ".join(known), NAMES[model]))
    ref = pf.get("code_md5")
    if hashlib.md5(rom).hexdigest() == pf["md5"]: note = "stock %s %s dump" % (NAMES[model], want.decode())
    elif ref and code_md5(rom, pf) == ref: note = "%s %s dump (other region / factory programs: same code)" % (NAMES[model], want.decode())
    else:
        sys.exit("%s says %s but its code differs from the dump Rosetta was made on (a bad read? read it again and "
                 "compare the two files)" % (path, want.decode()))
    return rom, note, None


def build(out, model="gp5", rom_path=None, bootlog=False):
    rom, note, var = load_dump(model, rom_path)
    print("dump:", note, flush=True)
    SITES.clear()
    pf = dict(PLATFORMS[model])
    equ = {}
    if var:                                                          # another Sony version: its addresses everywhere
        pf.update({k: v for k, v in var.items() if k not in ("equ", "sites")})
        SITES.update(var["sites"]); equ = var["equ"]
        PLATFORMS[model] = pf                                        # (the emulator tests read PLATFORMS too)
    presets = pf["presets"]
    free0, free_end = presets + PRESET_LEN, pf["free_end"]

    # 1. presets -> one INIT program; programs 0-99 all point at it
    rec = bytearray(rom[presets + pf["init_from"] * PRESET_LEN:][:PRESET_LEN])
    rec[9:27] = b"INIT".ljust(18)
    for o, _ in pf["blocks"]: rec[o] = 0xFF                          # every effect block OFF (first byte: 00 on, FF off)
    rom[presets:presets + PRESET_LEN] = rec
    rom[free0:free_end] = b"\xff" * (free_end - free0)
    for addr, old, new in pf["prog_patches"]: patch(rom, addr, old, new)

    # 2. TEST mode (A + SYSTEM at power on) off: the second key-combo check becomes PJMP @bg_boot (step 3a0)
    mi = pf.get("main_init", 0x05E4)

    # 3. ROSETTA code in the freed page-0 space
    src = open(os.path.join(ROOT, "src", pf["src"]), encoding="utf-8").read()
    for name, val in equ.items():                                    # ported addresses
        src, n = re.subn(r"(\.equ +%s, *)0x[0-9A-Fa-f]+" % name, lambda m: m.group(1) + "0x%05X" % val, src)
        assert n == 1, name
    pf["font"] = int(re.search(r"\.equ +FONT, *0x([0-9A-Fa-f]+)", src).group(1), 16)
    ros = open(os.path.join(ROOT, "src", "rosetta.asm"), encoding="utf-8").read()
    ros = ros.replace('v_base:   .asciz "SONY 1.03E"', 'v_base:   .asciz "%s"' % pf["base_text"])
    has_keys = "keys" in pf
    ros = ros.replace(";@KEYS_ITEM\n", KEYS_ITEM if has_keys else "")
    src += "\n        .equ ROOT_N, %d\n" % (7 if has_keys else 5)
    ros = ros.replace(";@KEYS_ABOUT\n", KEYS_ABOUT if has_keys else "")
    src += "\n        .equ ABOUT_N, %d\n" % (6 if has_keys else 4)
    src += "\n" + ros
    src += "\n" + open(os.path.join(ROOT, "src", "lfo.asm"), encoding="utf-8").read()
    src += "\n" + open(os.path.join(ROOT, "src", "inputtest.asm"), encoding="utf-8").read()
    if has_keys:                                                     # DDS-DSP SAMPLER (src/keys.asm + tools/keysdsp.py)
        import keysdsp
        src += "\n" + open(os.path.join(ROOT, "src", "keys.asm"), encoding="utf-8").read()
        src += "\n" + keysdsp.gen_asm([keysdsp.build(platform=model), keysdsp.build(platform=model, raw=True),
                                      keysdsp.build_crush(model)], model)
    else:
        src += "\nkeys_apply:\nkeys_boot:\nkeys_isr:\n        RTS\nkeys_tick:\n        CLR.W   R0\n        RTS\n"
    src += "\n" + gen_tables(rom, pf)
    if bootlog: src += bootlog_src(rom)
    src += "\n        .equ FW_ID, 0x%s\n        .equ MAIN_INIT, 0x%04X\n" % (pf["code_md5"][:4], mi)
    src += open(os.path.join(ROOT, "src", "bootguard.asm"), encoding="utf-8").read()
    big_col = (38 - big_width(rom, "ROSETTA")) // 2 if model == "gp5" else 0
    a = Asm({"ROSETTA_BASE": pf["rosetta_base"], "BIG_COL": big_col})
    code = a.assemble(src)
    lo, hi = min(code), max(code)
    assert free0 <= lo and hi < free_end, "rosetta code outside the free area"
    for k, v in code.items():
        assert rom[k] == 0xFF; rom[k] = v
    bad = a.check(bytes(rom), 0)
    assert not bad, bad
    sy = a.syms

    # 3a0. power-on -> boot guard -> Sony's main init
    patch(rom, 0x0256, "54 01 18 12", bytes([0x13, 0x00, sy["bg_boot"] >> 8, sy["bg_boot"] & 0xFF]))

    # 3a. page-1 stub so page-0 Rosetta can PJSR Sony's live-coefficient routine (it ends in RTS, not PRTS)
    patch(rom, sy["CWRITE_P1"], "ff ff ff ff ff", pf["cwrite_stub"])

    # 3a1. DDS-DSP SAMPLER: page-1 stubs past the gates, Sony's TMS57002 routine entries -> gate_* (PJMP, page 0)
    if has_keys:
        for addr, code in pf["keys"]["stubs"]:
            n = len(bytes.fromhex(code))
            patch(rom, addr, b"\xff" * n, code)
        for addr, lab in pf["keys"]["gates"]:
            patch(rom, addr, "15 fd 10 06 04", bytes([0x13, 0x00, sy[lab] >> 8, sy[lab] & 0xFF, 0x00]))
        patch(rom, 0x0213, "04 04 8d", bytes([0x18, sy["keys_reset"] >> 8, sy["keys_reset"] & 0xFF]))   # reset: K_OWN = 0
        addr, old, lab = pf["keys"]["midi"]                                # every MIDI IN byte -> midi_rx (JSR + NOP)
        patch(rom, addr, old, bytes([0x18, sy[lab] >> 8, sy[lab] & 0xFF, 0x00]))

    # 3a1a. Sony's encoder scan (FD20 counter -> FDE9): add the +-1 instead of clearing and overwriting FDE9 every tick,
    #       so encoder steps during a slow main-loop pass (a redraw) are not lost (GP5 0x1348, MP5 0x135E)
    scan = bytes.fromhex("15fde913 15fd2081 15fdeb71 270f 2b08 15fde90601 10")
    at = [i for i in range(len(rom) - len(scan)) if rom[i:i + len(scan)] == scan]
    assert len(at) == 1, "encoder scan: %s" % at
    patch(rom, at[0], "15 fd e9 13", "00 00 00 00")
    patch(rom, at[0] + 0x10, "15 fd e9 06 01", "15 fd e9 08 00")      # ADD.B #1 ; NOP
    patch(rom, at[0] + 0x18, "15 fd e9 06 ff", "15 fd e9 0c 00")      # ADD.B #-1 ; NOP

    # 3a1c. Sony's rocker scan: its write to FDE8 -> rock_scan (GP5 1.03 / MP5 1.02 0x12F7, GP5 1.10 / MP5 1.11 0x130D)
    at = [i for i in range(0x1200, 0x1400) if rom[i:i + 4] == b"\x15\xfd\xe8\x91"]
    assert len(at) == 1, "rocker scan: %s" % at
    patch(rom, at[0], "15 fd e8 91", bytes([0x18, sy["rock_scan"] >> 8, sy["rock_scan"] & 0xFF, 0x00]))

    # 3a1b. dial_delta (0x06EF, same code in GP5 1.03E and MP5 1.11) -> JMP dial_hook: rocker and encoder apart on
    #       Rosetta's pages (src/rosetta.asm), the sum as before on Sony's screens
    patch(rom, 0x06EF, "04 00 8d", bytes([0x10, sy["dial_hook"] >> 8, sy["dial_hook"] & 0xFF]))

    # 3a2. CPU A/D: Sony scans AN0-AN1 (battery, pedal); scan AN0-AN3 so AN2/AN3 can be the raw L/R input meters
    patch(rom, 0x0208, "15 ff e8 06 31", "15 ff e8 06 33")         # MOV.B #0x33,@ADCSR

    # 3b. 5 ms system tick (vector 0xC0) -> lfo_isr, which then jumps on to Sony's handler
    patch(rom, 0x00C0, "00 00 04 fd", bytes([0, 0, sy["lfo_isr"] >> 8, sy["lfo_isr"] & 0xFF]))

    # 4. SYSTEM:Select: B (CLOCK) -> ROSET, C (MEMRY) -> nothing yet
    sb, sb_old, sc, sc_old, stay = pf["select"]
    patch(rom, sb, sb_old, bytes([sy["ros_entry"] >> 8, sy["ros_entry"] & 0xFF]))
    patch(rom, sc, sc_old, stay)                                     # C -> stay on SYSTEM:Select
    patch(rom, pf["names"][0], b"CLOCK", b"ROSET")
    patch(rom, pf["names"][1], b"MEMRY", b"     ")

    # 4b. No Sony screens: Sony's PLAY loop (entered by JMP from boot and from every screen's exit) -> ROSETTA,
    #     the stock boot logo is skipped right after Hex girl and its 700-unit hold is cut to 1
    patch(rom, pf["play_entry"], "04 04 8d", bytes([0x10, sy["ros_entry"] >> 8, sy["ros_entry"] & 0xFF]))
    patch(rom, 0x0653, "58 02 bc", "58 00 01")                       # MOV.W #1,R0 (hold)

    if bootlog:                                                      # diagnostic build: see src/bootlog.asm
        for a_ in BOOTLOG + BOOTLOG_TICK:
            g = sy["bl_go"] if a_ < 0x10000 else BOOTLOG_G1 & 0xFFFF
            rom[a_ + 1:a_ + 3] = bytes([g >> 8, g & 0xFF])
        patch(rom, 0x0523, "04 00 8d", bytes([0x18, sy["bl_tick0"] >> 8, sy["bl_tick0"] & 0xFF]))
        rom[pf["play_entry"] + 1:pf["play_entry"] + 3] = bytes([sy["bl_done"] >> 8, sy["bl_done"] & 0xFF])
        patch(rom, BOOTLOG_G1, b"\xff" * 7, bytes([0xBF, 0x90, 0x03, 0x00, sy["bl_disp"] >> 8, sy["bl_disp"] & 0xFF, 0x19]))

    # 5. Hex girl boot (GP5: page-1 free space; MP5: right after the Rosetta code in page 0)
    an = dict(pf["anim"])
    if bootlog: an["limit"] = min(an["limit"], BOOTLOG_G1 - 1)
    if an["player"] is None: an["player"] = (hi + 16) & ~15
    an["hook_tail"] = b"\x19\x00"                                   # RTS after the player: no stock logo
    px, durs = anim_build.load_frames(os.path.join(ROOT, "frames", "rosetta_boot.gif"))
    holds = [round(dd / 50.0) if dd else 1 for dd in durs]
    anim_build.build(px, holds, 0x4B, out, rom=rom, bootflag=True, **an)
    final = bytearray(open(out, "rb").read())
    with open(out[:-4] + "_rosetta.lst", "w", encoding="utf-8") as f:
        f.write(a.listing(bytes(final), 0) + "\n")
    with open(out[:-4] + "_syms.txt", "w", encoding="utf-8") as f:
        for k, v in sorted(sy.items(), key=lambda kv: kv[1]):
            f.write("%05X %s\n" % (v, k))
    used = hi - lo + 1
    print("rosetta v%s (%s): page-0 code %d B @%05X, page-0 free left %d B" % (VERSION, model, used, lo, free_end - hi - 1))
    return final, sy


def new_emu(img, model):
    e = gp5emu.Emu(img)
    pf = PLATFORMS[model]
    if model != "gp5":
        e.strict = [(pf["presets"] + PRESET_LEN, pf["free_end"])]   # Rosetta + boot player live in the freed presets
    else:
        e.strict = [(pf["presets"] + PRESET_LEN, pf["free_end"]), (pf["anim"]["player"] - 10, 0x20000)]
    e.font_at = pf.get("font", 0xA7C2)                               # stand-in for the LCD's own character ROM:
    if model != "gp5" or e.font_at != 0xA7C2: e.font = img           #   Sony's small font in the image itself
    else:
        g = PLATFORMS["gp5"]["rom_in"]
        if os.path.exists(g): e.font = open(g, "rb").read()
    return e


def emu_tour(img, shots, model="gp5"):
    os.makedirs(shots, exist_ok=True)
    for f in os.listdir(shots):
        if f.endswith(".png"): os.remove(os.path.join(shots, f))
    e = new_emu(img, model)
    e.run(1_500_000)
    out = []
    def snap(name):
        p = os.path.join(shots, name + ".png"); e.png(p); out.append((name, e.text().splitlines()))
    steps = [("SYSTEM", None), ("B", "01_root"), ("dial+1", "02_root_tempo"), ("dial+5", "03_root_about_scroll"),
             (root_key("D", model), "04_boot_page"), ("EDIT", "05_boot_edit"), ("dial-1", "06_boot_off"), ("EXIT", "07_boot_edit_off"),
             ("EXIT", "08_back_root"), (root_key("A", model), "09_mod"), ("rock+1", None), ("EDIT", "10_mod_rate_edit"),
             ("dial+7", "11_rate_27"), ("EXIT", None), ("rock+3", "12_mod_scrolled"), ("EXIT", None),
             *([("dial+4", None), ("EDIT", "13_about")] if root_key("E", model) == "G" else [("E", "13_about")]), ("EXIT", None), (root_key("C", model), "15_input"), ("E", "15b_input_source"), ("dial-1", "16_input_src_si0"),
             ("EXIT", None), ("EXIT", None), ("EXIT", "14_back_to_system")]
    for k, name in steps:
        if k.startswith("dial"): e.dial(int(k[4:]), 150000)
        elif k.startswith("rock"):
            for _ in range(abs(int(k[4:]))): e.rock(1 if int(k[4:]) > 0 else -1)
        else: e.press(k)
        if name: snap(name)
    ram = bytes(e.ram)
    return out, ram


def emu_boots_into_rosetta(img, model, sy):
    """power-on lands in ROSETTA (top menu), never on Sony's PLAY screen; EXIT there stays in ROSETTA"""
    e = new_emu(img, model); e.run(1_500_000)
    assert (e.ram[0x7010] << 8 | e.ram[0x7011]) == sy["pg_root"], "not in ROSETTA after boot"
    e.press("EXIT"); e.press("EXIT")
    assert (e.ram[0x7010] << 8 | e.ram[0x7011]) == sy["pg_root"], "EXIT left ROSETTA"
    return True


def emu_boot_skip(img, ram, model="gp5"):
    """second power-on with HEX GIRL = OFF in battery RAM: the animation must be skipped"""
    e = new_emu(img, model); e.ram[:] = ram
    assert ram[0x7000:0x7003] == b"RS\x00", "settings not saved: %r" % ram[0x7000:0x7003]
    e.run(400_000)
    return e.text().splitlines()[0]


def emu_input_test(img, model="gp5"):
    """INPUT page: SOURCE re-aims the DSP meter (c(05) = 0x1F / 0x27 << 24 through Sony's routine, Sony's 0x21 back on
    re-entry); ADC L / R bars follow the CPU A/D AN2 / AN3 (emulated as a swinging value / a constant)."""
    import dsplog
    e = new_emu(img, model); e.run(1_500_000)
    assert e.rom[0x020C] == 0x33, "A/D scan AN0-AN3 patch missing"
    e.dsplog = []
    for k in ("SYSTEM", "B", root_key("C", model)): e.press(k)   # ROSETTA -> INPUT
    swing = [0x40, 0xC0]                                 # AN2: p-p 0x80 -> ~19 segments; AN3 constant -> 0
    for i in range(40):
        e.adc[0xFFE4] = swing[i & 1]; e.adc[0xFFE6] = 0x80
        e.run(20_000)
    lv = (e.ram[0x7060], e.ram[0x7061])
    assert lv[0] >= 15 and lv[1] == 0, lv
    e.press("E"); e.dial(-1, 150000)                     # SOURCE -> SI0
    e.press("EXIT"); e.press("E"); e.dial(2, 150000)     # -> SI1 R
    e.press("EXIT"); e.press("EXIT"); e.press("SYSTEM"); e.press("B")   # SYSTEM:Select -> ROSET re-enters
    tms, dsp2 = dsplog.decode(e.dsplog)
    ups = [v >> 24 for a, v in tms.updates if a == 5]
    if model == "gp5":
        assert ups[0] == 0x21 and 0x1F in ups and 0x27 in ups and ups[-1] == 0x21 and \
            ups.index(0x1F) < ups.index(0x27), ["%02X" % u for u in ups]
    else:
        assert not ups, "c(05) is not known to be the meter pointer on %s: must not be written" % model
    assert not [a for a, v in tms.updates if a in (8, 9)], "c(08)/c(09) must not be touched any more"
    return lv, ups


def emu_keys_test(img, model, sy):
    """DDS-DSP SAMPLER end to end: open the page -> our program + coefficients go to the TMS57002 (Sony's writers gated),
    PLAY on -> the H8's coefficient writes, replayed into tools/tms57sim.py, play the boot sine at fs / 64; leaving the
    page -> Sony's program-change sequence reloads Sony's own TMS57002 program."""
    import dsplog, keysdsp, tms57sim, math
    im = keysdsp.build(platform=model)
    e = new_emu(img, model); e.run(1_500_000)
    e.dsplog = []
    mark = []
    skips = {sy[l]: l for l in ("gcw1", "gcx1", "gpl1", "gcl1", "gmr1")}
    hits = {}
    def tr(em, pc):
        if pc == sy["kld_done"] and not mark: mark.append(len(em.dsplog))
        if pc in skips: hits[skips[pc]] = hits.get(skips[pc], 0) + 1
    e.trace = tr
    for k in ("SYSTEM", "B", "A"): e.press(k)                        # ROSETTA -> DDS-DSP SAMPLER
    assert (e.ram[0x7010] << 8 | e.ram[0x7011]) == sy["pg_keys"], "not on the DDS-DSP SAMPLER page"
    assert e.ram[0x70A0] == 1 and mark, "K_OWN not set / program not loaded"
    tms, _ = dsplog.decode(e.dsplog[:mark[0]])
    assert tms.st0 == keysdsp.ST0 and tms.st1 == keysdsp.ST1, (hex(tms.st0 or 0), hex(tms.st1 or 0))
    assert tms.prog[:len(im.prog)] == im.prog, "program image differs"
    assert all(tms.cmem.get(i, 0) == im.cmem[i] for i in range(256)), "coefficient image differs"
    e.press("EDIT"); e.dial(1, 150000); e.press("EXIT")              # PLAY -> ON
    for i in range(40):                                              # attack -> decay switch in keys_tick, and
        if i in (5, 15, 25):                                         # Sony parameter changes (as the LFO does): gated
            for o in PLATFORMS[model]["poke"]: e.ram[0x1280 + o] ^= 0x03
        e.run(20000)
    tms2, _ = dsplog.decode(e.dsplog)
    assert tms2.loads == tms.loads, "a program load while KEYS owns the DSP"
    assert hits.get("gmr1", 0) > 0 and hits.get("gcw1", 0) + hits.get("gcx1", 0) > 0, "gates never hit: %s" % hits
    # replay into the simulator: our image, the boot sine fills the RAM, then every H8 update after the load
    after = tms2.updates[len(tms.updates):]
    import re as _re
    host = set()
    for n in set(im.cslot.values()) | set(im.cadr):
        if _re.fullmatch(r"(DL|PH|KD|KT|XM)\d|FF[12][LR]|FM[FQ][LR]|VIN[LR]|VXF[LR]|TH[01][LR]|RG[02SWP]|MREC|AMASK|PWT", n):
            host.update(im.addrs(n))
    stray = sorted(set(a for a, v in after) - host)
    assert not stray, "writes to non-parameter coefficients while KEYS owns the DSP (gate leak): %s" % stray
    t = tms57sim.TMS(); t.load(tms.st0, tms.st1, tms.prog, [tms.cmem.get(i, 0) for i in range(256)])
    for _ in range(66000): t.sample()
    for a, v in after:
        t.host_update(a, v); t.sample(); t.sample()
    y = []
    for _ in range(6000): y.append(t.sample()[0])
    y = [v - (1 << 24) if v & 0x800000 else v for v in y[2000:]]
    z = [i for i in range(1, len(y)) if y[i - 1] < 0 <= y[i]]
    f = (len(z) - 1) / ((z[-1] - z[0]) / 44100.0) if len(z) > 2 else 0
    rms = math.sqrt(sum(v * v for v in y) / len(y)) / 0x800000
    f_want = 44100 / 64 * keysdsp.synth_ratio(77)                    # NOTE 77 (F5) in SYNTH (sim units: fs 44.1 k)
    assert abs(f - f_want) < 2 and rms > 0.05, (f, f_want, rms)
    # CHORD -> 8 STACK while playing: all 8 voices, every pitch in the output
    n0 = len(tms2.updates)
    e.press("C"); e.dial(7, 150000); e.press("EXIT")                 # row C = CHORD, edit, last entry
    for _ in range(20): e.run(20000)
    tms4, _ = dsplog.decode(e.dsplog)
    for a, v in tms4.updates[n0:]:
        t.host_update(a, v); t.sample(); t.sample()
    for _ in range(4000): t.sample()
    y = [t.sample()[0] for _ in range(8192)]
    y = [v - (1 << 24) if v & 0x800000 else v for v in y]
    yr = [v for v in y]
    def tone(fr): return 2 * math.hypot(sum(v * math.cos(2 * math.pi * fr * i / 44100) for i, v in enumerate(y)),
                                        sum(v * math.sin(2 * math.pi * fr * i / 44100) for i, v in enumerate(y))) / len(y) / 0x800000
    stack = [0, 7, 12, 16, 19, 24, 28, 31]
    amps = [tone(44100 / 64 * keysdsp.synth_ratio(77 + s_)) for s_ in stack]
    assert all(a_ > 0.01 for a_ in amps), ["%.3f" % a_ for a_ in amps]
    # leave the page: K_OWN off, Sony reloads its program
    mark = len(e.dsplog)
    e.press("EXIT")
    for _ in range(100): e.run(20000)
    assert e.ram[0x70A0] == 0, "K_OWN still set"
    tms3, _ = dsplog.decode(e.dsplog)
    assert tms3.loads > tms2.loads, "Sony did not reload its TMS57002 program"
    e0 = new_emu(img, model); e0.dsplog = []; e0.run(1_500_000)
    ref, _ = dsplog.decode(e0.dsplog)
    assert tms3.prog == ref.prog, "Sony's program after KEYS differs from the boot program"
    return dict(our_updates=len(after), gated=hits, pitch=round(f, 1), rms=round(rms, 3),
                stack8=" ".join("%.3f" % a_ for a_ in amps), sony_reload_words=len(tms3.prog))


def emu_midi_test(img, model, sy):
    """MIDI IN on the DDS-DSP SAMPLER page: notes on any channel (running status, a clock byte mid-message) take voices
    and sound at their pitch (replayed into tools/tms57sim.py); note off / velocity 0 / the sustain pedal / all notes
    off let them go; a 9th key steals the oldest voice; Sony gets no MIDI while the page is open; page closed = no
    events, Sony's MIDI as before."""
    import dsplog, tms57sim, math, keysdsp
    VK, VST, MQW, SRING = 0x7A00, 0x7A40, 0x7096, 0x5A00
    e = new_emu(img, model); e.run(1_500_000)
    def send(bs, steps=250000):
        e.midi_in += bs
        e.run(len(bs) * 600 + steps)
    def ring(): return e.ram[SRING] << 8 | e.ram[SRING + 1]
    q0, r0 = e.ram[MQW], ring()
    send([0x90, 60, 100])                                            # page closed: Sony gets it, no voice later
    assert ring() != r0, "page closed: Sony ring %d -> %d" % (r0, ring())
    e.dsplog = []
    mark = []
    def tr(em, pc):
        if pc == sy["kld_done"] and not mark: mark.append(len(em.dsplog))
    e.trace = tr
    for k in ("SYSTEM", "B", "A"): e.press(k)
    assert e.ram[0x70A0] == 1 and mark, "page / program not loaded"
    e.run(300000)
    assert all(e.ram[VST + v] == 0 for v in range(8)), "a note from before the page opened plays"
    e.trace = None
    tms, _ = dsplog.decode(e.dsplog[:mark[0]])
    t = tms57sim.TMS(); t.load(tms.st0, tms.st1, tms.prog, [tms.cmem.get(i, 0) for i in range(256)])
    for _ in range(66000): t.sample()                                # the boot sine fills the wavetable
    done = [len(tms.updates)]
    def sync(n=8192):
        d, _ = dsplog.decode(e.dsplog)
        for a, v in d.updates[done[0]:]:
            t.host_update(a, v); t.sample(); t.sample()
        done[0] = len(d.updates)
        for _ in range(3000): t.sample()
        y = [t.sample()[0] for _ in range(n)]
        return [v - (1 << 24) if v & 0x800000 else v for v in y]
    def tone(y, note):
        fr = 44100 / 64 * keysdsp.synth_ratio(note)
        return 2 * math.hypot(sum(v * math.cos(2 * math.pi * fr * i / 44100) for i, v in enumerate(y)),
                              sum(v * math.sin(2 * math.pi * fr * i / 44100) for i, v in enumerate(y))) / len(y) / 0x800000
    def keys(): return {e.ram[VK + v]: e.ram[VST + v] for v in range(8) if e.ram[VK + v] != 0xFF}
    r1 = ring()
    send([0x94, 60, 100, 64, 100, 0xF8, 67, 100, 0x9F, 72, 80])     # ch 5 C4 E4 (clock mid-message) G4, ch 16 C5
    k = keys()
    assert sorted(k) == [60, 64, 67, 72] and all(s in (1, 2) for s in k.values()), k
    y = sync()
    amps = [tone(y, n) for n in (60, 64, 67, 72)]
    off = tone(y, 62)
    assert all(a > 0.01 for a in amps) and off < min(amps) / 4, (amps, off)
    send([0x84, 60, 0, 0x94, 64, 0])                                 # note off, velocity 0
    assert sorted(keys()) == [67, 72], keys()
    r1 = ring()
    send([0xB0, 64, 127, 0x80, 67, 0, 0xC0, 5])                      # pedal down: G4 held; ch 1, a program change:
    assert e.ram[VK:VK + 8].count(0xFD) == 1, list(e.ram[VK:VK + 8])
    assert ring() == r1, "Sony got MIDI while the page is open"     # Sony gets none of it
    send([0xB0, 64, 0])                                              # pedal up: G4 goes
    assert sorted(keys()) == [72], keys()
    send([0xBA, 123, 0])                                             # all notes off (ch 11)
    assert keys() == {}, keys()
    send([0x93] + sum(([48 + i, 90] for i in range(9)), []))         # 9 keys, 8 voices: the oldest (48) is stolen
    k = keys()
    assert sorted(k) == list(range(49, 57)), sorted(k)
    y = sync()
    amps2 = [tone(y, n) for n in range(49, 57)]
    assert all(a > 0.005 for a in amps2), amps2
    send([0xB0, 120, 0])
    assert keys() == {}, keys()
    return dict(chord=" ".join("%.3f" % a for a in amps), off_pitch=round(off, 4), steal8=" ".join("%.3f" % a for a in amps2))


def emu_bootown_test(img, model, sy):
    """Powered off on the DDS-DSP SAMPLER page (K_OWN left at 1 in the battery RAM): at the next power-on Sony's boot
    TMS57002 program load must not be gated (it was: the DSP ran random program memory, loud noise at boot)."""
    import dsplog
    e = new_emu(img, model); e.ram[0x70A0] = 1; e.dsplog = []
    gated = []
    skips = {sy[l] for l in ("gpl1", "gcl1")}
    e.trace = lambda em, pc: gated.append(pc) if pc in skips else None
    e.run(1_000_000)                                                 # before ros_entry
    d, _ = dsplog.decode(e.dsplog)
    assert not gated and d.loads >= 1, "boot load gated (%d hits, %d loads)" % (len(gated), d.loads)
    e0 = new_emu(img, model); e0.dsplog = []; e0.run(1_000_000)
    d0, _ = dsplog.decode(e0.dsplog)
    assert d.prog == d0.prog, "boot program differs from a clean boot"
    return dict(boot_loads=d.loads, gated=len(gated))


def emu_jog_test(img, model, sy):
    """The rocker (FDE8) and the encoder (FDE9) apart: a flick moves one row, held part way rows keep moving, held all
    the way the page flips to the parent menu's next / previous SUB page (and again while held), the encoder edits a
    value row without EDIT."""
    e = new_emu(img, model); e.run(1_500_000)
    flick = lambda d: e.rock(d, 50_000)          # ~42 ms: Sony scans the rocker every 40 ms
    page = lambda: e.ram[0x7010] << 8 | e.ram[0x7011]
    sel, edit, depth = (lambda: e.ram[0x7012]), (lambda: e.ram[0x7014]), (lambda: e.ram[0x7015])
    def items(pg):
        return [(img[pg + 8 + 8 * i], img[pg + 10 + 8 * i] << 8 | img[pg + 11 + 8 * i]) for i in range(img[pg + 4])]
    root = items(sy["pg_root"]); subs = [i for i, (k, _) in enumerate(root) if k == 0]
    assert page() == sy["pg_root"] and sel() == 0, (hex(page()), sel())
    flick(1); flick(1); assert sel() == 2, "flicks down: sel %d" % sel()
    flick(-1); assert sel() == 1, "flick up: sel %d" % sel()
    miss = []                                    # flicks at every phase against the scan and the redraws: none may get lost
    for i in range(48):
        s0 = sel(); d = 1 if i % 2 == 0 else -1
        e.run(1 + (i * 7919) % 48_000); flick(d)
        if sel() != s0 + d: miss.append(i)
    assert not miss and sel() == 1, "lost flicks: %s" % miss
    e.rock(5, hold_steps=1_400_000); scrolled = sel()
    assert scrolled >= min(len(root) - 1, 4), "part way held: sel %d" % scrolled
    for _ in range(len(root)): flick(-1)
    assert sel() == 0
    row = subs[1]
    for _ in range(row): flick(1)
    e.press("EDIT")
    assert depth() == 1 and page() == root[row][1], "EDIT did not open row %d" % row
    k, var = items(page())[0][0], None
    pg = page(); vi = next(i for i, (kk, _) in enumerate(items(pg)) if kk in (1, 2, 5))
    for _ in range(vi): flick(1)
    ptr = img[pg + 10 + 8 * vi] << 8 | img[pg + 11 + 8 * vi]
    v0 = e.ram[ptr & 0x7FFF]
    e.dial(-1 if v0 > 0 else 1, 150000)
    assert edit() == 1 and e.ram[ptr & 0x7FFF] != v0, "encoder did not edit row %d (%d -> %d)" % (vi, v0, e.ram[ptr & 0x7FFF])
    # the rocker never edits a value, not even in edit mode (0.4.5 on hw: it did)
    v1 = e.ram[ptr & 0x7FFF]
    flick(1); flick(-1)
    e.rock(5, hold_steps=600_000); e.rock(-5, hold_steps=600_000)
    assert e.ram[ptr & 0x7FFF] == v1 and edit() == 0, "the rocker edited row %d: %d -> %d" % (vi, v1, e.ram[ptr & 0x7FFF])
    # encoder acceleration on a number row: fast steps count x4, slow ones x1
    ni = next(i for i, (kk, _) in enumerate(items(pg)) if kk == 1 and img[pg + 9 + 8 * i] >= 50)
    nptr = (img[pg + 10 + 8 * ni] << 8 | img[pg + 11 + 8 * ni]) & 0x7FFF
    for _ in range(len(items(pg))): flick(-1)
    for _ in range(ni): flick(1)
    e.ram[nptr] = 10
    for _ in range(12): e.dial(1, 6000)                              # one step per tick
    e.run(150000); fast = e.ram[nptr] - 10
    base = e.ram[nptr]
    for _ in range(5): e.dial(1, 150000)
    slow = e.ram[nptr] - base
    assert fast >= 30 and slow == 5, "encoder acceleration: 12 fast steps +%d, 5 slow +%d" % (fast, slow)
    e.press("EXIT")
    nxt = subs[(subs.index(row) + 1) % len(subs)]; nxt2 = subs[(subs.index(row) + 2) % len(subs)]
    e.rock(10, hold_steps=560_000)
    assert page() == root[nxt][1] and depth() == 1 and e.ram[0x7018 + 2] == nxt, \
        "full hold down: page %04X (want %04X), parent row %d" % (page(), root[nxt][1], e.ram[0x701A])
    e.rock(-10, hold_steps=560_000)
    assert page() == root[row][1], "full hold up: back to %04X, got %04X" % (root[row][1], page())
    e.rock(10, hold_steps=1_500_000)
    assert page() == root[nxt2][1], "held on: two pages on, %04X want %04X" % (page(), root[nxt2][1])
    return dict(scrolled_to=scrolled, enc_fast12=fast, enc_slow5=slow, flipped="%04X -> %04X -> %04X" % (root[row][1], root[nxt][1], root[nxt2][1]))


def emu_raw_test(img, model, sy):
    """VOICES 15 RAW: the RAW program goes in byte-exact, PLAY plays F5, 15 MIDI notes sound at once, BITS / RATE /
    GLITCH reach the DSP (RAM write mask, read masks), VOICES 8 SMOOTH brings the 8-voice program back."""
    import dsplog, keysdsp, keyslink, tms57sim, math, re
    hq, rw = keysdsp.build(platform=model), keysdsp.build(platform=model, raw=True)
    e = new_emu(img, model); e.run(1_500_000)
    e.dsplog = []
    def send(bs, steps=400000):
        e.midi_in += list(bs); e.run(len(bs) * 600 + steps)
    send(keyslink.cc_page(True), 1_500_000)
    mark = len(e.dsplog)
    send(keyslink.cc_set("VOICES", 1), 2_000_000)
    d1, _ = dsplog.decode(e.dsplog[mark:])
    assert d1.loads == 2 and d1.prog[:len(rw.prog)] == rw.prog and all(d1.cmem.get(i, 0) == rw.cmem[i] for i in range(256)), \
        "RAW program not loaded byte-exact (%d loads)" % d1.loads
    assert e.ram[0x7AC0] == rw.nv, "K_NV %d" % e.ram[0x7AC0]
    host = set()
    for n in set(rw.cslot.values()) | set(rw.cadr):
        if re.fullmatch(r"(DL|PH|KD|KT|XM)\d+|FF[12][LR]|FM[FQ][LR]|VIN[LR]|VXF[LR]|TH[01][LR]|RG[02SWP]|MREC|AMASK|PWT|BITS", n):
            host.update(rw.addrs(n))
    stray = sorted(set(a for a, v in d1.updates) - host)
    assert not stray, "RAW: writes outside its host coefficients: %s" % stray
    # sound: replay the H8's writes into the simulator
    t = tms57sim.TMS(); t.load(d1.st0, d1.st1, d1.prog, [d1.cmem.get(i, 0) for i in range(256)])
    for _ in range(66000): t.sample()
    done = [len(d1.updates)]
    def sync(n=8192):
        d, _ = dsplog.decode(e.dsplog[mark:])
        for a, v in d.updates[done[0]:]:
            t.host_update(a, v); t.sample(); t.sample()
        done[0] = len(d.updates)
        for _ in range(3000): t.sample()
        y = [t.sample()[0] for _ in range(n)]
        return [v - (1 << 24) if v & 0x800000 else v for v in y], d
    def tone(y, f):
        return 2 * math.hypot(sum(v * math.cos(2 * math.pi * f * i / 44100) for i, v in enumerate(y)),
                              sum(v * math.sin(2 * math.pi * f * i / 44100) for i, v in enumerate(y))) / len(y) / 0x800000
    for nm, v in (("SPREAD", 0), ("PLAY", 1)): send(keyslink.cc_set(nm, v))
    y, _ = sync()
    z = [i for i in range(1, len(y)) if y[i - 1] < 0 <= y[i]]
    f = (len(z) - 1) / ((z[-1] - z[0]) / 44100.0)
    assert abs(f - 44100 / 64 * keysdsp.synth_ratio(77)) < 3, "RAW PLAY pitch %.1f" % f
    send(keyslink.cc_set("PLAY", 0), 1_000_000)
    notes = list(range(48, 48 + rw.nv))
    send(sum(([0x90, n, 100] for n in notes), []), 1_500_000)
    busy = [e.ram[0x7A40 + v] for v in range(rw.nv)]
    assert all(s_ in (1, 2) for s_ in busy), "15 notes: voice states %s" % busy
    y, _ = sync(16384)
    amps = [tone(y, 44100 / 64 * keysdsp.synth_ratio(n)) for n in notes]
    assert min(amps) > 0.004, ["%.3f" % a for a in amps]
    # BITS 8, RATE 8X, GLITCH
    lay, _ = keysdsp.kat_layout()
    n0 = done[0]
    send(keyslink.cc_set("BITS", 2)); send(keyslink.cc_set("RATE", 3))
    d2, _ = dsplog.decode(e.dsplog[mark:])
    new = d2.updates[n0:]
    assert (rw.addrs("BITS")[0], 0xFF000000) in new, "BITS 8 not sent"
    xm = set(a for v in range(rw.nv) for a in rw.addrs("XM%d" % v))
    assert any(a in xm and v == 0x0038FFFF for a, v in new), "RATE 8X: XM %s" % sorted(set(v for a, v in new if a in xm))
    n1 = len(d2.updates)
    send(keyslink.cc_set("GLITCH", 90), 1_500_000)
    d3, _ = dsplog.decode(e.dsplog[mark:])
    jumps = set(v for a, v in d3.updates[n1:] if a in xm)
    assert len(jumps) >= 3, "GLITCH: XM values %s" % sorted(jumps)
    send(sum(([0x80, n, 0] for n in notes), []), 600000)
    # back to 8 SMOOTH, with PLAY on: PLAY stays on and the chord sounds again in the new program
    send(keyslink.cc_set("PLAY", 1), 600000)
    m2 = len(e.dsplog)
    send(keyslink.cc_set("VOICES", 0), 2_000_000)
    assert e.ram[0x7A80] == 1, "VOICES turned PLAY off"
    busy = [e.ram[0x7A40 + v] for v in range(hq.nv)]
    assert any(s_ in (1, 2) for s_ in busy), "PLAY chord not back after VOICES: %s" % busy
    d4, _ = dsplog.decode(e.dsplog[m2:])
    assert d4.loads == 2 and d4.prog[:len(hq.prog)] == hq.prog and all(d4.cmem.get(i, 0) == hq.cmem[i] for i in range(256)), \
        "8 SMOOTH not back"
    assert e.ram[0x7AC0] == hq.nv
    return dict(raw_words=len(rw.lines), pitch=round(f, 1), notes15="%.3f..%.3f" % (min(amps), max(amps)),
                glitch_masks=len(jumps))


def emu_crush_test(img, model, sy):
    """BIT CRUSH from the panel: its program goes in byte-exact (Sony gated), and the H8's writes replayed into the
    simulator with a live input give the right steps, hold, drive, filter, mix and level; CC 119 / 118 swap between the
    synth and CRUSH, each with its own program; EXIT brings Sony's program back."""
    import dsplog, keysdsp, keyslink, tms57sim, math
    im, hq = keysdsp.build_crush(model), keysdsp.build(platform=model)
    e = new_emu(img, model); e.run(1_500_000)
    assert all(e.ram[0x1280 + o] == 0xFF for o, _ in PLATFORMS[model]["blocks"]), "INIT starts with an effect on"
    e.ram[sy["KX_RATE"] & 0xFFFF] = 4                                  # 16X saved by 0.4.13 -> 4X (then the default)
    e.dsplog = []
    def page(): return e.ram[0x7010] << 8 | e.ram[0x7011]
    def send(bs, steps=400000):
        e.midi_in += list(bs); e.run(len(bs) * 600 + steps)
    def loaded(mark, i, what):
        d, _ = dsplog.decode(e.dsplog[mark:])
        assert d.loads == 2 and d.prog[:len(i.prog)] == i.prog and not any(d.prog[len(i.prog):]) and \
            all(d.cmem.get(a, 0) == i.cmem[a] for a in range(256)), "%s: program not byte-exact (%d loads)" % (what, d.loads)
        return d
    mark = []
    e.trace = lambda em, pc: mark.append(len(em.dsplog)) if pc == sy["kld_done"] and not mark else None
    for k in ("SYSTEM", "B", "B"): e.press(k)
    e.run(800_000); e.trace = None
    assert page() == sy["pg_crush"] and e.ram[0x70A0] == 1 and e.ram[0x7AC6] == 2, "BIT CRUSH page did not open"
    assert e.ram[sy["KX_RATE"] & 0xFFFF] in (1, 2), "saved RATE out of the list"
    send(keyslink.cc_set("XRATE", 1))
    d = loaded(0, im, "open")
    t = tms57sim.TMS(); t.load(d.st0, d.st1, d.prog, [d.cmem.get(i, 0) for i in range(256)])
    done, host = [len(dsplog.decode(e.dsplog[:mark[0]])[0].updates)], set()      # (Sony's own writes before the load)
    first = done[0]
    for n in ("XRM", "XG", "XSC", "XHF", "XMSK") + tuple(x + c for x in ("XDRY", "XWET", "XLP", "FF1", "FF2", "FMF", "FMQ") for c in "LR"):
        host.update(im.addrs(n))
    th0, th1 = (0.5, 1.0) if model == "mp5" else (0.625, 0.0)
    def play(amp, n=3000, w=0.05):               # sine into si0 (L, R = cosine), half of it into si1
        d, _ = dsplog.decode(e.dsplog)
        stray = sorted(set(a for a, v in d.updates[first:]) - host)
        assert not stray, "stray writes: %s" % stray
        assert d.loads == 2, "a program load while CRUSH owns the DSP"
        for a, v in d.updates[done[0]:]: t.host_update(a, v); t.sample(); t.sample()
        done[0] = len(d.updates)
        q = lambda x: int(x * 0x7FFFFF) & 0xFFFFFF
        out, dry = [], []
        for i in range(n):
            a, b = amp * math.sin(i * w), amp * math.cos(i * w)
            o = t.sample((q(a), q(b), q(a / 2), q(b / 2)))
            out.append(tuple((v - (1 << 24) if v >> 23 else v) / 8388608 for v in o[:2]))
            dry.append(((th0 + th1 / 2) * a, (th0 + th1 / 2) * b))
        return out[n // 3:], dry[n // 3:]
    def runs(y): return len(y) / (1 + sum(y[i] != y[i - 1] for i in range(1, len(y))))
    def on_grid(y, bits, gain=1.0): return max(abs(v / gain * 2 ** (bits - 1) - round(v / gain * 2 ** (bits - 1))) for v in y)
    for o in PLATFORMS[model]["poke"]: e.ram[0x1280 + o] ^= 0x03      # Sony parameter changes meanwhile: gated
    e.run(200_000)
    y, x = play(0.8)
    for c in (0, 1):                                                  # defaults: 8 BIT, 2X, all wet
        s = [v[c] for v in y]
        assert on_grid(s, 8) < 0.02 and len(set(s)) > 40 and 1.9 < runs(s) < 2.6, (c, on_grid(s, 8), len(set(s)), runs(s))
        assert max(abs(a[c] - b[c]) for a, b in zip(y, x)) < 0.08, "crushed signal far from the input"
    send(keyslink.cc_set("XBITS", 2))
    y, _ = play(0.8); s = [v[0] for v in y]
    assert on_grid(s, 10) < 0.05 and on_grid(s, 8) > 0.2, "10 BIT: off the grid by %.3f" % on_grid(s, 10)
    send(keyslink.cc_set("XBITS", 4)); send(keyslink.cc_set("XRATE", 4))      # (RATE clamps to 4X)
    y, _ = play(0.8); s = [v[0] for v in y]
    steps6 = len(set(s))
    assert steps6 <= 64 and on_grid(s, 6) < 0.01 and 3.9 < runs(s) < 7, "6 BIT 4X: %d levels, runs %.1f" % (steps6, runs(s))
    y, _ = play(0.01)
    assert not any(a or b for a, b in y), "6 BIT: a quiet input is not silent"
    send(keyslink.cc_set("XDRIVE", 99))
    y, _ = play(0.03)
    got, want = max(a for a, _ in y), 16 * 0.03 * (th0 + th1 / 2) * (1 - 1 / 64)     # x 16, then the nearest 6-bit step
    assert abs(got - want) <= 1 / 64 + 0.002, "DRIVE 99 on a quiet input: %.3f, want %.3f" % (got, want)
    send(keyslink.cc_set("XDRIVE", 0)); send(keyslink.cc_set("XBITS", 0)); send(keyslink.cc_set("XRATE", 0))
    y, _ = play(0.5, w=1.0); hi = max(a for a, _ in y)
    send(keyslink.cc_set("XCUTOFF", 40))
    y, _ = play(0.5, w=1.0); lp = max(a for a, _ in y)
    y, x = play(0.5, n=6000, w=0.004); lo = max(a for a, _ in y)
    assert lp < 0.05 * hi and lo > 0.8 * max(a for a, _ in x), "CUTOFF 40: high %.4f (open %.4f), low %.3f" % (lp, hi, lo)
    send(keyslink.cc_set("XMIX", 0)); send(keyslink.cc_set("XBITS", 4))
    y, x = play(0.5)
    err = max(abs(a[c] - b[c]) for a, b in zip(y, x) for c in (0, 1))
    assert err < 0.001, "MIX 0 is not Sony's own dry mix (%.4f)" % err
    send(keyslink.cc_set("XLEVEL", 0))
    y, _ = play(0.5); assert max(abs(v) for a in y for v in a) < 1e-4, "LEVEL 0 not silent"
    for n in ("XDRIVE", "XBITS", "XRATE", "XCUTOFF", "XRESONANCE", "XMIX", "XLEVEL", "VOICES", "CUTOFF", "BITS"):
        send(keyslink.cc_set(n, 1), 100_000)
    play(0.1)                                                         # (the synth's CCs: no load, no stray writes)
    send(keyslink.cc_set("VOICES", 0), 200_000)
    m = len(e.dsplog); send(keyslink.cc_page(True), 2_000_000)
    assert page() == sy["pg_keys"] and e.ram[0x7AC6] == 0; loaded(m, hq, "CRUSH -> synth")
    m = len(e.dsplog); send(keyslink.cc_crush(True), 2_000_000)
    assert page() == sy["pg_crush"] and e.ram[0x7AC6] == 2; loaded(m, im, "synth -> CRUSH")
    m = len(e.dsplog); e.press("EXIT"); e.run(2_000_000)
    assert page() == sy["pg_keys"]; loaded(m, hq, "EXIT to the synth")
    e.press("EXIT"); e.run(1_500_000)
    assert page() == sy["pg_crush"]
    e.press("EXIT")
    for _ in range(100): e.run(20000)
    assert e.ram[0x70A0] == 0, "K_OWN still set"
    e0 = new_emu(img, model); e0.dsplog = []; e0.run(1_500_000)
    assert dsplog.decode(e.dsplog)[0].prog == dsplog.decode(e0.dsplog)[0].prog, "Sony's program is not back"
    return dict(words=len(im.lines), levels_6bit=steps6, dry_err=round(err, 6), lp="%.4f / %.4f" % (lp, hi))


def emu_link_test(img, model, sy):
    """The MIDI link (tools/keyslink.py) from the ROSETTA home screen: CC 119 opens the page, a CC sets VOLUME, SysEx
    uploads a marked program + coefficient image and loads it (byte-exact at the TMS57002), pokes one coefficient,
    goes back to the ROM image, CC 119 leaves the page."""
    import dsplog, keysdsp, keyslink
    im = keysdsp.build(platform=model)
    e = new_emu(img, model); e.run(1_500_000)
    def page(): return e.ram[0x7010] << 8 | e.ram[0x7011]
    assert page() == sy["pg_root"], "not on the home screen"
    e.dsplog = []
    def send(bs, steps=400000):
        e.midi_in += list(bs); e.run(len(bs) * 600 + steps)
    send(keyslink.cc_page(True), 1_500_000)
    assert page() == sy["pg_keys"] and e.ram[0x70A0] == 1, "CC 119 did not open the page (page %04X own %d)" % (page(), e.ram[0x70A0])
    d0, _ = dsplog.decode(e.dsplog)
    assert d0.loads >= 1 and d0.prog[:len(im.prog)] == im.prog, "page open: our program not loaded"
    n0 = len(d0.updates)
    send(keyslink.cc_set("VOLUME", 40))
    assert e.ram[0x7A80 + 16] == 40, "CC VOLUME -> K_SET %d" % e.ram[0x7A80 + 16]
    d1, _ = dsplog.decode(e.dsplog)
    vin = set(im.addrs("VINL") + im.addrs("VINR"))
    assert any(a in vin for a, v in d1.updates[n0:]), "VOLUME not sent to VIN"
    # a marked image: our program with its last cmem word changed
    cm = list(im.cmem); cm[255] = 0x13572468
    mark = len(e.dsplog)
    for m in keyslink.sx_upload(im.prog, cm): send(m, 20000)
    send(keyslink.sx_load(), 1_500_000)
    d2, _ = dsplog.decode(e.dsplog[mark:])
    assert d2.loads == 1, "link load: %d program loads" % d2.loads
    assert d2.prog[:len(im.prog)] == im.prog and d2.cmem.get(255) == 0x13572468 and \
        all(d2.cmem.get(i, 0) == cm[i] for i in range(256)), "link image differs at the TMS57002"
    mark = len(e.dsplog)
    send(keyslink.sx_coef(0x85, 0xDEADBEEF))
    d3, _ = dsplog.decode(e.dsplog[mark:])
    assert (0x85, 0xDEADBEEF) in d3.updates, "poke: %s" % d3.updates[:4]
    mark = len(e.dsplog)
    send(keyslink.sx_rom(), 1_500_000)
    d4, _ = dsplog.decode(e.dsplog[mark:])
    assert d4.loads == 2 and all(d4.cmem.get(i, 0) == im.cmem[i] for i in range(256)), "ROM image not back"
    send(keyslink.cc_page(False), 1_500_000)
    assert page() == sy["pg_root"] and e.ram[0x70A0] == 0, "CC 119 0 did not leave the page"
    return dict(upload_msgs=len(keyslink.sx_upload(im.prog, cm)), poke="ok", rom_back="ok")


def dsp_events(log):
    """The TMS57002's traffic in order: ("load", st0, st1, words, cmem) / ("upd", address, value)."""
    import dsplog
    t, ev, n, fd10, e0, pend = dsplog.Tms(), [], 0, 0, False, False
    for o, v, _ in log:
        if o == 0xFD10: fd10 = v; continue
        if fd10 != 4: continue
        if o == 0xFD00:
            t.set_mode(v)
            if t.mode == "pload": pend = True
            if t.mode == "run" and pend: ev.append(("load", t.st0, t.st1, list(t.prog), dict(t.cmem))); pend = False
            continue
        if v == 0xE0 and not e0: e0 = True; continue
        e0 = False; t.byte(~v & 0xFF)
        while n < len(t.updates): ev.append(("upd",) + t.updates[n]); n += 1
    return ev


def emu_clear_test(img, model, sy):
    """Program changes (page open, VOICES 8 <-> 15, CRUSH -> synth) with the DSP's data memory carried over in the
    simulator, full of junk before each one: the clearing program leaves it all 0 and is silent, and our program starts
    without the full-scale burst 0.4.13 had. CHORD on sounding SYNTH voices does not restart their phase."""
    import keysdsp, keyslink, tms57sim, random
    hq, z = keysdsp.build(platform=model), keysdsp.clear_prog()
    e = new_emu(img, model); e.run(1_500_000); e.dsplog = []
    def send(bs, steps=300000): e.midi_in += list(bs); e.run(len(bs) * 600 + steps)
    clr = []                                                          # ticks the clearing program runs
    lt = sy["L_TICK"] & 0xFFFF
    e.trace = lambda em, pc: clr.append(em.ram[lt]) if pc in (sy["kcl1"], sy["kcl2"]) and (not clr or clr[-1] != em.ram[lt] or pc == sy["kcl2"]) else None
    send(keyslink.cc_page(True), 1_500_000)
    e.trace = None
    assert (clr[-1] - clr[0]) & 0xFF == 3, "the clearing program ran %s ticks" % ((clr[-1] - clr[0]) & 0xFF)
    for nm, v in (("THRU", 0), ("PLAY", 1), ("CHORD", 2)): send(keyslink.cc_set(nm, v))
    n0 = len(dsp_events(e.dsplog))
    send(keyslink.cc_set("CHORD", 1)); send(keyslink.cc_set("CHORD", 2))
    ph = set(hq.addrs("PH0") + hq.addrs("PH1"))
    new = dsp_events(e.dsplog)[n0:]
    assert new and not any(x[0] == "upd" and x[1] in ph for x in new), "CHORD restarts a sounding voice's phase"
    send(keyslink.cc_set("VOICES", 1), 1_500_000); send(keyslink.cc_set("VOICES", 0), 1_500_000)
    send(keyslink.cc_crush(True), 1_500_000); send(keyslink.cc_page(True), 1_500_000)
    ev = dsp_events(e.dsplog)
    t, rnd, peaks, pk, ours = tms57sim.TMS(), random.Random(5), [], 0, False
    sg = lambda v: abs(v - (1 << 24) if v >> 23 else v) / 8388608
    for x in ev:
        if x[0] == "load":
            if ours: peaks.append(pk)
            pk, ours = 0, x[3][:len(z)] != z
            if not ours: t.dmem0 = [rnd.randrange(1 << 24) for _ in range(256)]
            t.load(*x[1:])
            for _ in range(1500 if ours else 480):                    # (10 ms at 48 kHz)
                o = t.sample((0, 0, 0, 0)); pk = max(pk, sg(o[0]), sg(o[1]))
            if not ours: assert not any(t.dmem0) and pk == 0, "clearing program: %d cells left, peak %.3f" % (sum(map(bool, t.dmem0)), pk)
        else:
            t.host_update(x[1], x[2])
            for _ in range(3): o = t.sample((0, 0, 0, 0)); pk = max(pk, sg(o[0]), sg(o[1]))
    peaks.append(pk)
    assert len(peaks) == 5, "%d loads of ours" % len(peaks)
    assert max(peaks) < 0.75, "burst after a program load: peaks %s" % ["%.2f" % p for p in peaks]
    return dict(peaks=" ".join("%.2f" % p for p in peaks))


def emu_mp5freeze_test(img, model, sy):
    """The real HR-MP5 freeze (DDS LOG 5): with EFFECT 1 = type 0x17 (pitch tracking, DSP copy 0x4137B), 0x41383 = 2 and
    a signal above the effect's level (0x462F0 / 0x462F1 vs 0x412D4),
    Sony's tick reads the TMS57002's host port (0x141FA) with no time limit; with our program there it never answers.
    On the page both tick reads must be skipped (gate_tn / gate_tn2), and the page must still come up (DDS LOG 50)."""
    e = new_emu(img, model); e.run(1_500_000)
    hits = {"read": 0, "gtn1": 0, "gtn2": 0}
    tk = PLATFORMS[model]["tick"]
    def tr(em, pc):
        if pc == tk["read"] and em.ram[0x70A0]: hits["read"] += 1
        if pc == sy["gtn1"]: hits["gtn1"] += 1
        if pc == sy["gtn2"]: hits["gtn2"] += 1
    e.trace = tr
    def fx(t, v):                                                    # his program: Sony's working copy + DSP copy
        for base in (0x1280, 0x1330): e.ram[base + tk["fx"]], e.ram[base + tk["sub"]], e.ram[base + tk["sub"] + 1] = t, v, 0
        e.ram[0x62F0] = e.ram[0x62F1] = 0xF0                         # a guitar playing: the read only runs above a level
    old = e.ram[0x1280 + tk["fx"]], e.ram[0x1280 + tk["sub"]]
    fx(tk["typ"], 2); e.run(400_000)
    for k in ("SYSTEM", "B", "A"): e.press(k)
    fx(tk["typ"], 2); e.run(600_000)
    assert e.ram[0x70A0] == 1 and (e.ram[0x7010] << 8 | e.ram[0x7011]) == sy["pg_keys"], "page did not open"
    assert hits["read"] == 0 and hits["gtn1"] > 0, "tick pitch read not gated: %s" % hits
    fx(0xFF, 2); e.run(300_000)
    assert hits["read"] == 0 and hits["gtn2"] > 0, "tick host read (0xFF) not gated: %s" % hits
    assert e.ram[0x79F0] == 50, "DDS LOG %d, want 50" % e.ram[0x79F0]
    fx(*old)
    return dict(hits, dds_log=e.ram[0x79F0], dds_tick=e.ram[0x79F1])


def emu_own_test(img, model, sy):
    """On the page: THRU follows Sony's own mix (MP5 0.5 si0 + si1, GP5 0.625 si0), and Sony switching to other factory
    programs (new effect types -> its program / coefficient / fill loads) puts nothing into our DSP program."""
    import dsplog, keysdsp, keyslink
    pf = PLATFORMS[model]
    stock = open(pf["rom_in"], "rb").read(); pre = REF_PRESETS[model]
    im = keysdsp.build(platform=model)
    e = new_emu(img, model); e.run(1_500_000)
    def send(bs, steps=400000): e.midi_in += list(bs); e.run(len(bs) * 600 + steps)
    e.dsplog = []
    send(keyslink.cc_page(True), 1_500_000)
    n0 = len(dsplog.decode(e.dsplog)[0].updates)
    send(keyslink.cc_set("THRU", 0)); send(keyslink.cc_set("THRU", 99))
    ups = dsplog.decode(e.dsplog)[0].updates[n0:]
    got = {}
    for nm in ("TH0L", "TH0R", "TH1L", "TH1R"):
        got[nm] = [v / 2147483648.0 for a, v in ups if a in im.addrs(nm)]
    want = dict(TH0=0.5, TH1=1.0) if model == "mp5" else dict(TH0=0.625, TH1=None)
    for nm, vs in got.items():
        w = want[nm[:3]]
        if w is None: assert not vs, "%s written: %s" % (nm, vs)
        else: assert vs and vs[0] == 0 and abs(vs[-1] - w) < 1e-3, (nm, vs, w)
    hits = {}
    gates = {sy[l]: l for l in ("gpl1", "gcl1", "gfp1", "gfc1")}
    def tr(em, pc):
        if pc in gates: hits[gates[pc]] = hits.get(gates[pc], 0) + 1
    e.trace = tr
    l0 = dsplog.decode(e.dsplog)[0]; n1 = len(l0.updates)
    progs = [3, 20, 41, 62, 77, 90]
    if model == "mp5":                                               # only EFFECT 1 types 10 / 21 / 28 are short there
        progs = [3, 41, 77] + [n for n in range(100) if stock[pre + n * PRESET_LEN + 0x4B] in (10, 21, 28)][:3]
    for n in progs:
        e.ram[0x1280:0x1280 + PRESET_LEN] = stock[pre + n * PRESET_LEN:pre + (n + 1) * PRESET_LEN]
        e.run(500_000)
    l1 = dsplog.decode(e.dsplog)[0]
    assert l1.loads == l0.loads and l1.prog[:len(im.prog)] == im.prog and l1.cmem == l0.cmem, "Sony loaded into our DSP program"
    assert len(l1.updates) == n1, "stray coefficient writes: %s" % l1.updates[n1:n1 + 4]
    assert all(hits.get(l, 0) for l in gates.values() if not (model == "mp5" and l == "gfp1")), \
        "a load gate was never tried: %s %s" % (hits, progs)             # (the MP5 has no program block that needs a fill)
    assert (e.ram[0x7010] << 8 | e.ram[0x7011]) == sy["pg_keys"], "page lost"
    return dict(hits, thru={k: "%.3f" % v[-1] if v else "-" for k, v in got.items()})


def emu_foreign_prog_test(img, model, sy):
    """Boot guard: a user program with the other model's effect numbers as the last-used program must not hang the
    power-on (CiderMassive: HR-GP5 build in an HR-MP5). Same firmware + clean last boot: the last program is kept."""
    pf = PLATFORMS[model]
    def go(typ, fw, on):
        e = new_emu(img, model)
        rec = bytearray(img[pf["presets"]:pf["presets"] + PRESET_LEN])
        if typ is not None:
            for a, _ in pf["blocks"]: rec[a + 1:a + 0x0C] = bytes([typ]) * 0x0B
            for a in range(0x30, 0xA8, 3): rec[a] = typ
        e.ram[0x13E0:0x13E0 + PRESET_LEN] = rec                      # user program 100
        e.ram[0x62A1] = 100; e.ram[0x79F8:0x79FB] = fw + bytes([on])
        try: e.run(1_500_000)
        except Exception: return None, e
        return (e.ram[0x7010] << 8 | e.ram[0x7011]) == sy["pg_root"], e
    me = bytes.fromhex(pf["code_md5"][:4])
    bad, _ = go(0x7E, me, 0)                                         # guard has no reason to act: this is the hang
    assert not bad, "the bad program boots without the guard: the test proves nothing"
    for name, fw, on in (("other firmware", b"\x12\x34", 0), ("last boot hung", me, 0xA5)):
        ok, e = go(0x7E, fw, on)
        assert ok and e.ram[0x62A1] == 0 and e.ram[0x79FA] == 0 and bytes(e.ram[0x79F8:0x79FA]) == me, name
    ok, e = go(None, me, 0)
    assert ok and e.ram[0x62A1] == 100, "a good last program was dropped"
    return "ok"


if __name__ == "__main__":
    import time
    args = sys.argv[1:]
    test = "--test" in args
    bootlog = "--bootlog" in args
    rom_path = None
    if "--rom" in args:
        rom_path = args[args.index("--rom") + 1]
        args = [a for a in args if a != rom_path]
    args = [a for a in args if not a.startswith("--")]
    model = args[0].lower() if args else "gp5"
    if model not in PLATFORMS: sys.exit("model is gp5 or mp5: python tools/rosetta_build.py mp5 --rom <your dump>")
    if bootlog and model != "gp5": sys.exit("--bootlog is for the gp5 build")
    t0 = time.time()
    out = os.path.join(ROOT, "build", PLATFORMS[model]["out"])
    var = load_dump(model, rom_path)[2]
    if var: out = out[:-4] + "_sony%s.bin" % var["ver"][1].decode()[3:].replace(".", "")
    if bootlog: out = out[:-4] + "_BOOTLOG.bin"
    print("Rosetta %s for the %s: assembling, about a minute ..." % (VERSION, NAMES[model]), flush=True)
    img, sy = build(out, model, rom_path, bootlog)
    print("burn files (%d s):" % (time.time() - t0), flush=True)
    print("   ", out, "  (27C1001)")
    print("   ", out[:-4] + "_SST39SF040_x4.bin", "  (SST39SF040)")
    print("x4 md5", hashlib.md5(open(out[:-4] + "_SST39SF040_x4.bin", "rb").read()).hexdigest(), flush=True)
    if not test:
        print("quick boot check in the emulator ...", flush=True)
        print("boots into ROSETTA, EXIT stays:", emu_boots_into_rosetta(bytes(img), model, sy))
        print("done. (python tools/rosetta_build.py %s --test runs the full emulator suite, 10-20 minutes)" % model)
        sys.exit(0)
    steps = 7 + (9 if "keys" in PLATFORMS[model] else 0)
    n = [0]
    def step(what):
        n[0] += 1
        print("[%d/%d, %d s] %s" % (n[0], steps, time.time() - t0, what), flush=True)
    step("emulator tour + screenshots (the slow one)")
    shots, ram = emu_tour(bytes(img), os.path.join(ROOT, "out", "shots" if model == "gp5" else "shots_" + model), model)
    for name, lines in shots:
        print("--", name)
    step("power-on"); print("power-on with HEX GIRL off, top text row after 0.27 s:", repr(emu_boot_skip(bytes(img), ram, model)))
    step("boot"); print("boots into ROSETTA, EXIT stays:", emu_boots_into_rosetta(bytes(img), model, sy))
    step("rocker / encoder"); print("rocker / encoder:", emu_jog_test(bytes(img), model, sy))
    step("foreign last program"); print("foreign last program:", emu_foreign_prog_test(bytes(img), model, sy))
    step("INPUT page"); lv, ups = emu_input_test(bytes(img), model)
    print("INPUT page: ADC L/R segments", lv, " c(05) sent:", " ".join("%02X" % u for u in ups))
    if "keys" in PLATFORMS[model]:
        step("DDS-DSP SAMPLER"); print("DDS-DSP SAMPLER:", emu_keys_test(bytes(img), model, sy))
        step("MIDI IN"); print("MIDI IN:", emu_midi_test(bytes(img), model, sy))
        step("MIDI link"); print("MIDI link:", emu_link_test(bytes(img), model, sy))
        step("15 RAW"); print("15 RAW:", emu_raw_test(bytes(img), model, sy))
        step("BIT CRUSH"); print("BIT CRUSH:", emu_crush_test(bytes(img), model, sy))
        step("program changes"); print("program changes:", emu_clear_test(bytes(img), model, sy))
        step("HR-MP5 freeze"); print("HR-MP5 freeze (tick DSP reads gated):", emu_mp5freeze_test(bytes(img), model, sy))
        step("Sony gated"); print("THRU + Sony program changes on the page:", emu_own_test(bytes(img), model, sy))
        step("boot after power-off"); print("boot after power-off on the page:", emu_bootown_test(bytes(img), model, sy))
    step("all passed")
