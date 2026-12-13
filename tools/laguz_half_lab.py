"""Generate half-shift stat adjustments."""

import json
from laguz_transform_lab import ROOT, rom, occupied, branch, build as active_build
from laguz_half_probe import ROWS

MARKER = 0x40000000
# Frozen verified padding; all checked against current dispatcher and active lab.
REGIONS = [
    (0x80004200, 0x800042AC),
    (0x80004300, 0x800043AC),
    (0x80005100, 0x800051AC),
    (0x80003C80, 0x80003CAC),
    (0x80003978, 0x800039A0),
    (0x8000448C, 0x800044AC),
    (0x80004F84, 0x80004FAC),
    (0x80005088, 0x800050AC),
    (0x80005020, 0x80005040),
    (0x80004198, 0x800041AC),
    (0x80004598, 0x800045AC),
    (0x80004B94, 0x80004BAC),
]


class Code:
    def __init__(self):
        self.i = 0
        self.pc = REGIONS[0][0]
        self.words = {}
        self.labels = {}
        self.fix = []

    def room(self):
        if self.pc == REGIONS[self.i][1] - 4:
            self.i += 1
            assert self.i < len(REGIONS), "Half lab padding exhausted"
            dst = REGIONS[self.i][0]
            self.words[self.pc] = branch(self.pc, dst)
            self.pc = dst

    def emit(self, w):
        self.room()
        a = self.pc
        self.words[a] = w
        self.pc += 4
        return a

    def label(self, n):
        self.room()
        self.labels[n] = self.pc

    def jump(self, op, n):
        self.fix.append((self.emit(0), op, n))

    def call(self, a):
        p = self.emit(0)
        self.words[p] = branch(p, a, True)

    def finish(self):
        for a, op, n in self.fix:
            self.words[a] = op | ((self.labels[n] - a) & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC))
        return self.words


def build():
    c = Code()
    e = c.emit
    sites = {}
    preimages = {}
    for name, a, ur, rr, offset in ROWS:
        site = a + 72
        old = rom.u32(site)
        assert old in (0x3C608033, 0x80010014, 0x881D01A6)
        c.label(name)
        sites[site] = c.labels[name]
        preimages[site] = old
        for w in (0x9421FFE0, 0x90010008, 0x7C0802A6, 0x90010024, 0x9081000C, 0x90610010):
            e(w)
        e(0x7C000378 | (ur << 21) | (3 << 16) | (ur << 11))  # mr r3,unit
        e(0x38800000 | offset)
        c.jump(0x48000001, "correction")
        e(0x7C000050 | (rr << 21) | (3 << 16) | (rr << 11))  # result -= correction
        for w in (0x80610010, 0x8081000C, 0x80010024, 0x7C0803A6, 0x80010008, 0x38210020, old):
            e(w)
        p = e(0)
        c.words[p] = branch(p, site + 4)
    c.label("correction")
    # Preserve all registers clobbered by class resolver, CR and LR; return r3 only.
    for w in (0x9421FFA0, 0x90010008, 0x7C0802A6, 0x90010064, 0x7C000026, 0x9001000C):
        e(w)
    for r in range(4, 13):
        e(0x90010000 | (r << 21) | (16 + (r - 4) * 4))
    e(0x93C10038)
    e(0x93E1003C)
    e(0x800301A0)
    e(0x74054000)
    c.jump(0x41820000, "zero")  # candidate bit30
    e(0x74050080)
    c.jump(0x40820000, "zero")  # native permanent band cache
    e(0x800301BC)
    e(0x70000200)
    c.jump(0x41820000, "zero")  # beast SID9
    e(0x7C9E2378)
    e(0x83E3018C)
    e(0x807F000C)
    e(0x28030000)
    c.jump(0x41820000, "zero")
    c.call(0x8000D330)
    e(0x28030000)
    c.jump(0x41820000, "zero")
    e(0x7C63F0AE)
    e(0x7C1FF0AE)  # lbzx human/base stat, beast stat
    e(0x7C630774)
    e(0x7C000774)
    e(0x7C630050)
    e(0x54600FFE)
    e(0x7C001A14)
    e(0x7C030E70)
    c.jump(0x48000000, "restore")
    c.label("zero")
    e(0x38600000)
    c.label("restore")
    e(0x8001000C)
    e(0x7C0FF120)
    for r in range(4, 13):
        e(0x80010000 | (r << 21) | (16 + (r - 4) * 4))
    for w in (0x83C10038, 0x83E1003C, 0x80010064, 0x7C0803A6, 0x80010008, 0x38210060, 0x4E800020):
        e(w)
    # Native form changes discard experimental half state. The menu commit may
    # reapply it only after a successful human -> beast transition at 10..19.
    for site in (0x8003B004, 0x8003B20C):
        assert rom.u32(site) == 0x901F01A0
        c.label(f"clear_{site:x}")
        sites[site] = c.labels[f"clear_{site:x}"]
        preimages[site] = 0x901F01A0
        e(0x54000080)  # rlwinm r0,r0,0,2,0: clear numeric bit30 only
        e(0x901F01A0)
        p = e(0)
        c.words[p] = branch(p, site + 4)
    c.label("commit_state")
    # Called with r3=unit, r0=pre-action gauge after native logical toggle.
    # r4/r5 and CR are volatile; caller has already saved its LR.
    e(0x9803019C)
    e(0x808301A0)
    e(0x54840080)
    e(0x80A301BC)
    e(0x70A50200)
    c.jump(0x41820000, "commit_done")
    e(0x2800000A)
    c.jump(0x41800000, "commit_done")
    e(0x28000014)
    c.jump(0x40800000, "commit_done")
    e(0x64844000)
    c.label("commit_done")
    e(0x908301A0)
    e(0x4E800020)
    words = c.finish()
    lab, _ = active_build(json.loads((ROOT / "docs/laguz-menu-layout.json").read_text()))
    used = (
        occupied()
        | {a + i for a, b in lab.items() for i in range(0, len(b), 4)}
        | set(range(0x80003E40, 0x80003ECC, 4))
    )
    for a in words:
        assert a not in used and (a & 255) < 0xAC and rom.u32(a) == 0, hex(a)
    return words, {a: branch(a, d) for a, d in sites.items()}, preimages, c.labels
