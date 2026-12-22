# Port Rosetta's Sony addresses from the reference dump (the version Rosetta was written on) to another Sony
# version of the same model. Both dumps are swept into instruction tokens (addresses masked), the token streams are
# aligned, and matched instructions give: an address map (ref pc -> new pc) and operand pairs (ref value -> new value)
# for RAM / ROM-data addresses. Nothing from either dump is stored; the map is cached in build/ (git-ignored).
import sys, os, re, difflib, hashlib, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from h8500dis import Dis

ADDR = re.compile(r"H'([0-9A-F]{4,5})")


def sweep(rom):
    """linear disassembly of both 64 KB pages -> [(pc, token, [operand values], len)]"""
    d, out = Dis(rom), []
    for base in (0, 0x10000):
        pc = base
        while pc < base + 0x10000:
            i = d.dec(pc)
            n = max(1, i.len)
            vals = [int(x, 16) for x in ADDR.findall(i.text)]
            tok = ADDR.sub("X", i.text) + "|" + rom[pc:pc + 1].hex()
            out.append((pc, tok, vals, n))
            pc += n
    return out


def align(ref, new):
    a, b = sweep(ref), sweep(new)
    sm = difflib.SequenceMatcher(None, [t[1] for t in a], [t[1] for t in b], autojunk=False)
    pcmap, pairs = {}, collections.defaultdict(collections.Counter)
    for blk in sm.get_matching_blocks():
        if blk.size < 3: continue                       # short matches are noise
        for k in range(blk.size):
            x, y = a[blk.a + k], b[blk.b + k]
            for o in range(x[3]): pcmap[x[0] + o] = y[0] + o
            for u, v in zip(x[2], y[2]): pairs[u][v] += 1
    return pcmap, pairs


def port(ref_path, new_path, cache_dir):
    ref, new = open(ref_path, "rb").read(), open(new_path, "rb").read()
    key = hashlib.md5(ref + new).hexdigest()[:16]
    cp = os.path.join(cache_dir, "port_%s.json" % key)
    if os.path.exists(cp):
        j = json.load(open(cp))
        return {int(k): v for k, v in j["pc"].items()}, {int(k): {int(a): c for a, c in v.items()} for k, v in j["pairs"].items()}
    print("lining your dump up with the reference version (first time only, a few minutes) ...", flush=True)
    pcmap, pairs = align(ref, new)
    os.makedirs(cache_dir, exist_ok=True)
    json.dump({"pc": pcmap, "pairs": {k: dict(v) for k, v in pairs.items()}}, open(cp, "w"))
    return pcmap, {k: dict(v) for k, v in pairs.items()}


if __name__ == "__main__" and sys.argv[1] != "--write":
    import time; t = time.time()
    pcmap, pairs = port(sys.argv[1], sys.argv[2], sys.argv[3])
    print("mapped bytes", len(pcmap), "operand values", len(pairs), "%.0f s" % (time.time() - t))
    moved = {u: max(v, key=v.get) for u, v in pairs.items() if max(v, key=v.get) != u}
    ram = {u: w for u, w in moved.items() if u >= 0x5800 and u < 0x8000 or u >= 0xFD00}
    print("moved values", len(moved), " in RAM-ish ranges", len(ram), sorted(("%04X->%04X" % kv for kv in ram.items()))[:40])


# ---------------------------------------------------------------------------------------------------------------
# make_variant: everything rosetta_build needs for another Sony version, from the reference platform + both dumps.
# Output = addresses and the few instruction bytes at patch sites (the same kind of data PLATFORMS already holds).

FIXED_SITES = [(0x0256, 4), (0x0213, 3), (0x06EF, 3), (0x0208, 5), (0x00C0, 4), (0x0653, 3), (0x0674, 3)]


class Porter:
    def __init__(s, ref, new, pcmap, pairs):
        s.ref, s.new, s.pc, s.pairs, s.log = ref, new, pcmap, pairs, []
        s.dr, s.dn = Dis(ref), Dis(new)

    def val(s, v):
        """a value used as an operand (RAM / ROM data / code address) -> its value in the new version"""
        p = s.pairs.get(v)
        if p:
            best = max(p, key=p.get)
            if p[best] * 4 < sum(p.values()) * 3: raise ValueError("operand %05X ambiguous: %s" % (v, p))
            return best
        if v in s.pc: return s.pc[v]
        raise ValueError("operand %05X not found in the new version" % v)

    def addr(s, a):
        """a code / data location -> new location (aligned bytes, else the operand pairs)"""
        if a in s.pc: return s.pc[a]
        return s.val(a)

    def tok(s, d, a):
        i = d.dec(a); return ADDR.sub("X", i.text), i

    def site(s, a, n):
        """patch site: (new address, new old-bytes); the instruction shapes must match"""
        b = s.addr(a)
        if s.ref[a:a + n] == s.new[b:b + n]: return b, s.new[b:b + n].hex(" ")
        ta, ia = s.tok(s.dr, a); tb, ib = s.tok(s.dn, b)
        if ta != tb: raise ValueError("site %05X -> %05X: %s vs %s" % (a, b, ia.text, ib.text))
        s.log.append("site %05X -> %05X  %s  |  %s" % (a, b, ia.text, ib.text))
        return b, s.new[b:b + n].hex(" ")

    def reloc(s, hexbytes, at):
        """instruction bytes Rosetta writes (assembled for the reference) -> same instructions for the new version:
        every absolute address / jump target inside them goes through the map"""
        b = bytearray(bytes.fromhex(hexbytes) if isinstance(hexbytes, str) else hexbytes)
        buf = bytearray(s.ref); buf[at:at + len(b)] = b
        d, pc, end = Dis(bytes(buf)), at, at + len(b)
        while pc < end:
            i = d.dec(pc); o = pc - at
            for m in ADDR.finditer(i.text):
                v = int(m.group(1), 16)
                if 0xFD00 <= (v & 0xFFFF) and v < 0x10000: continue        # I/O + on-chip RAM: hardware, same
                far = i.text.startswith("P")                                 # PJSR / PJMP: page byte too
                if i.target is not None and (i.target & 0xFFFF) == (v & 0xFFFF):
                    w = s.addr(i.target)
                    if not far: assert w >> 16 == i.target >> 16, "reloc %s: moved pages" % i.text
                    v = i.target
                else:
                    w = s.val(v)
                hi, lo = (v >> 8) & 0xFF, v & 0xFF
                seg = b[o:o + i.len]
                k = seg.find(bytes([hi, lo]))
                assert k >= 0, "reloc: %s" % i.text
                seg[k:k + 2] = bytes([(w >> 8) & 0xFF, w & 0xFF])
                if far:
                    assert seg[k - 1] == v >> 16; seg[k - 1] = w >> 16
                b[o:o + i.len] = seg
                if w != v: s.log.append("reloc %05X: %s  %05X -> %05X" % (pc, i.text, v, w))
            pc += i.len
        return b.hex(" ")

    def table(s, a, n):
        """a table of n 16-bit pointers in the reference -> where the same table (pointers mapped) is in the new one"""
        ws = []
        for k in range(n):
            w = s.ref[a + 2 * k] << 8 | s.ref[a + 2 * k + 1]
            try: w = s.addr(w)
            except ValueError: pass
            ws.append(w)
        pat = b"".join(bytes([w >> 8, w & 0xFF]) for w in ws)
        hits = [m.start() for m in re.finditer(re.escape(pat), s.new)]
        if len(hits) != 1: raise ValueError("table %05X: %d hits" % (a, len(hits)))
        return hits[0]

    def free(s, a, n):
        """a run of FF the reference had free -> the matching free run in the new version"""
        b = s.addr(a) if a in s.pc else None
        if b is not None and all(x == 0xFF for x in s.new[b:b + n]): return b
        if all(x == 0xFF for x in s.new[a:a + n]): return a
        raise ValueError("no free space for %05X+%d" % (a, n))


def make_variant(model, pf, equs, ref, new, cache_dir):
    import re as _re
    pcmap, pairs = align(ref, new) if cache_dir is None else port_bytes(ref, new, cache_dir)
    P = Porter(ref, new, pcmap, pairs)
    v = {}
    # version string
    m = _re.search(rb"Ver[0-9]\.[0-9]{2}", new)
    v["ver"] = (m.start(), m.group())
    # factory programs: the address is an operand of prog_addr (MOV.W #presets)
    v["presets"] = P.val(pf["presets"])
    n100 = 100 * 0xB0
    names = [new[v["presets"] + k * 0xB0 + 9:][:10] for k in (0, 1, 99)]
    assert all(all(32 <= c < 127 for c in nm) for nm in names), "presets not found: %r" % names
    end = v["presets"] + n100
    if pf["free_end"] > pf["presets"] + n100:                          # the reference also used the FF run after them
        while end < 0xFD00 and new[end] == 0xFF: end += 1
    v["free_end"] = end
    v["rosetta_base"] = (v["presets"] + 0xB0 + 15) & ~15
    v["init_from"] = pf["init_from"]
    assert new[v["presets"] + pf["init_from"] * 0xB0 + 9:][:10] == ref[pf["presets"] + pf["init_from"] * 0xB0 + 9:][:10], \
        "INIT source program differs"
    v["prog_patches"] = []
    for a, old, nw in pf["prog_patches"]:
        b, ob = P.site(a, len(bytes.fromhex(old)))
        v["prog_patches"].append((b, ob, P.reloc(nw, a)))
    v["cwrite_stub"] = P.reloc(pf["cwrite_stub"], equs["CWRITE_P1"])
    sb, sb_old, sc, sc_old, stay = pf["select"]
    nb = P.table(sb, 2); nc = nb + (sc - sb)
    v["select"] = (nb, new[nb:nb + 2].hex(" "), nc, new[nc:nc + 2].hex(" "),
                   "%02x %02x" % divmod(P.addr(int(stay.replace(" ", ""), 16)), 256))
    assert int(v["select"][1].replace(" ", ""), 16) == P.addr(int(sb_old.replace(" ", ""), 16))
    assert int(v["select"][3].replace(" ", ""), 16) == P.addr(int(sc_old.replace(" ", ""), 16))
    v["names"] = tuple(new.find(ref[a:a + 5], P.addr(a) - 64) for a in pf["names"])
    assert new[v["names"][0]:][:5] == b"CLOCK" and new[v["names"][1]:][:5] == b"MEMRY", v["names"]
    v["edtab"] = P.val(pf["edtab"])
    v["edit_end"] = pf["edit_end"]
    v["blocks"] = pf["blocks"]
    v["play_entry"] = P.site(pf["play_entry"], 3)[0]
    an = dict(pf["anim"])
    hb, hob = P.site(an["hook"], 6)
    an["hook"], an["hook_orig"] = hb, bytes.fromhex(hob)
    if an["player"] is not None:
        an["player"] = P.free(an["player"], an["limit"] - an["player"])
    v["anim"] = an
    if "link" in pf:
        b, ob = P.site(pf["link"][0], 3); v["link"] = (b, ob)
        v["test_area"] = (P.addr(pf["test_area"][0]), P.addr(pf["test_area"][1] - 1) + 1)
    sites = {}
    for a, n in FIXED_SITES:
        if model == "gp5" and a == 0x0213: continue
        b, ob = P.site(a, n)
        sites[a] = (b, ob)
    v["sites"] = sites
    v["main_init"] = P.addr(0x05E4)
    if "keys" in pf:
        k = pf["keys"]
        stubs = []
        for a, code in k["stubs"]:
            n = len(bytes.fromhex(code))
            stubs.append((P.free(a, n) if not all(x == 0xFF for x in new[a:a + n]) else a, P.reloc(code, a)))
        gates = [(P.site(a, 5)[0], lab) for a, lab in k["gates"]]
        ma, mold, mlab = k["midi"]
        mb, mob = P.site(ma, len(bytes.fromhex(mold)))
        v["keys"] = dict(stubs=stubs, gates=gates, midi=(mb, mob, mlab))
    # platform .equ values
    eq = {}
    for name, a in equs.items():
        if name in ("NBLK", "LFO_DEF_BLOCK", "HAS_MSRC", "INPUT_ROWS", "HAS_KEYS"): continue
        if name in ("CWRITE_P1", "KST_CW", "KST_PL", "KST_CL"):
            eq[name] = a if all(x == 0xFF for x in new[a:a + 5]) else P.free(a, 5); continue
        eq[name] = P.addr(a)
    if "keys" in pf:
        for (a, _), (b, _) in zip(pf["keys"]["stubs"], v["keys"]["stubs"]):
            for name in ("KST_CW", "KST_PL", "KST_CL"):
                if equs.get(name) == a: eq[name] = b
    v["equ"] = eq
    return v, P.log


def port_bytes(ref, new, cache_dir):
    key = hashlib.md5(ref + new).hexdigest()[:16]
    cp = os.path.join(cache_dir, "port_%s.json" % key)
    if os.path.exists(cp):
        j = json.load(open(cp))
        return {int(k): v for k, v in j["pc"].items()}, {int(k): {int(a): c for a, c in v.items()} for k, v in j["pairs"].items()}
    pcmap, pairs = align(ref, new)
    os.makedirs(cache_dir, exist_ok=True)
    json.dump({"pc": pcmap, "pairs": {k: dict(v) for k, v in pairs.items()}}, open(cp, "w"))
    return pcmap, {k: dict(v) for k, v in pairs.items()}


def write_ports(jobs, out_path):
    """jobs = [(model, new_dump_path)]: (re)writes tools/ports.py with one entry per Sony version"""
    import rosetta_build as rb, pprint
    lines = ["# Generated by tools/romport.py (do not edit): Rosetta's Sony addresses for the other Sony versions, found by",
             "# lining each version's dump up with the reference dump. Addresses + the few bytes at patch sites only.",
             "VARIANTS = {"]
    for model, path in jobs:
        pf = rb.PLATFORMS[model]
        equs = {n: int(x, 16) for n, x in re.findall(r"\.equ +(\w+), *0x([0-9A-Fa-f]+)",
                                                     open(os.path.join(os.path.dirname(__file__), "..", "src", pf["src"])).read())}
        new = open(path, "rb").read()
        v, log = make_variant(model, pf, equs, open(pf["rom_in"], "rb").read(), new, os.path.join(os.path.dirname(__file__), "..", "build"))
        v["md5"] = hashlib.md5(new).hexdigest()
        v["fill"] = []
        v["code_md5"] = rb.code_md5(new, v)
        verstr = v["ver"][1].decode()[3:]
        v["base_text"] = ("SONY %s" if model == "gp5" else "SONY MP5 %s") % verstr
        v["model"] = model
        lines.append("    %r: %s," % ("%s_%s" % (model, verstr.replace(".", "")), pprint.pformat(v, width=116, indent=4)))
        print("%s %s: %d sites changed" % (model, verstr, len(log)))
    lines.append("}")
    open(out_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--write":
    a = sys.argv[2:]
    write_ports([(a[i], a[i + 1]) for i in range(0, len(a), 2)], os.path.join(os.path.dirname(__file__), "ports.py"))
