"""Assemble the transformation commands."""

import struct, json, sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "patches"))
import laguz_manual
from laguz_menu_preview import ROOT, VT, OBJ, LIST, occupied, rom

SITE = 0x80028274
ORIGINAL = 0x4BFFE2CD
DEMI_BAND, EQUIPPED_ACCESSORY = 185, 0x80036F10
REGIONS = [
    (0x8000461C, 0x800046AC),
    (0x8000471C, 0x800047AC),
    (0x80004038, 0x800040AC),
    (0x80004E60, 0x80004EAC),
    (0x80003678, 0x800036AC),
    (0x80004F74, 0x80004FAC),
]


def branch(a, b, link=False):
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


class Code:
    def __init__(self, regions=None):
        self.regions = regions or REGIONS
        self.i = 0
        self.pc = self.regions[0][0]
        self.words = {}
        self.labels = {}
        self.fix = []

    def room(self):
        if self.pc == self.regions[self.i][1] - 4:
            nxt = self.regions[self.i + 1][0]
            self.words[self.pc] = branch(self.pc, nxt)
            self.i += 1
            self.pc = nxt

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

    def end(self):
        for a, op, n in self.fix:
            self.words[a] = op | ((self.labels[n] - a) & (0x3FFFFFC if op >> 26 == 18 else 0xFFFC))
        return self.words


HALF_MIN_LEVEL = 10
UNIT_LEVEL = 0x19A  # GFEJ01 native level-up: 80034558/8003456c; cap20 at80034584


def build(inv=None, half_commit=None, half_min_level=HALF_MIN_LEVEL, localized=False):
    assert 1 <= half_min_level <= 20
    if half_commit:
        assert rom.u32(0x80034558) == 0x889C019A and rom.u32(0x8003456C) == 0x981C019A
    if inv is None:
        inv = json.loads((ROOT / "docs/laguz-menu-layout.json").read_text())
    c = Code()
    e = c.emit

    def pro(save_r31=True):
        for w in (0x9421FFE0, 0x7C0802A6, 0x90010024):
            e(w)
        if save_r31:
            e(0x93E1001C)

    def epi(save_r31=True):
        if save_r31:
            e(0x83E1001C)
        for w in (0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
            e(w)

    def unit():
        e(0x3FE0802F)
        e(0x83FFD5C8)

    c.label("available")
    pro()
    unit()
    e(0x387F01BC)
    e(0x38800008)
    c.call(0x80103538)
    e(0x2C030000)
    c.jump(0x41820000, "hide")
    e(0x7FE3FB78)
    c.call(0x80004E00)
    e(0x2C030002)
    c.jump(0x41820000, "hide")
    e(0x2C030001)
    c.jump(0x41820000, "yes")
    e(0x881F019C)
    e(0x2C000014)
    c.jump(0x41820000, "yes")
    if half_commit:
        e(0x889F0000 | UNIT_LEVEL)
        e(0x2C040000 | half_min_level)
        c.jump(0x41800000, "disabled")
        e(0x2C00000A)
        c.jump(0x40800000, "yes")
    c.label("disabled")
    e(0x38600002)
    c.jump(0x48000000, "avail_end")
    c.label("hide")
    e(0x38600003)
    c.jump(0x48000000, "avail_end")
    c.label("yes")
    e(0x38600000)
    c.label("avail_end")
    epi()
    c.label("name")
    if localized:
        # Native flag test80103538 reads word0 and masks1<<index; bit9 is beast.
        # Name selection needs no permanent-item lookup: availability already hides it.
        assert rom.u32(0x80103598) == 0x80630000 and rom.u32(0x8010359C) == 0x7C003830
        e(0x3C80802F)
        e(0x8084D5C8)
        e(0x800401BC)
        e(0x70000200)
        e(0x3C608000)
        e(0x60635000)
        c.jump(0x41820000, "name_human")
        e(0x38630008)
        e(0x4E800020)
        c.label("name_human")
        if half_commit:
            e(0x8804019C)
            e(0x28000014)
            c.jump(0x40800000, "name_end")
            e(0x38630010)
        c.label("name_end")
        e(0x4E800020)
    else:
        pro()
        unit()
        e(0x7FE3FB78)
        c.call(0x80004E00)
        e(0x2C030001)
        e(0x3C608000)
        e(0x60635000)
        c.jump(0x40820000, "name_end")
        e(0x38630010)
        c.label("name_end")
        epi()
    c.label("action")
    pro(not half_commit)
    c.jump(0x48000001, "available")
    e(0x2C030000)
    c.jump(0x40820000, "action_no")
    e(0x3C80802F)
    e(0x8064D5C8)
    e(0x3CA08000)
    e(0x90655060)
    e(0x38600001)
    e(0x9864D5D0)
    e(0x38600005)
    c.jump(0x48000000, "action_end")
    c.label("action_no")
    e(0x38600000)
    c.label("action_end")
    epi(not half_commit)
    c.label("dispatch")
    e(0x88030008)
    e(0x2C000001)
    c.jump(0x40820000, "native")
    e(0x3CA08000)
    e(0x80A55060)
    e(0x2C050000)
    c.jump(0x41820000, "native")
    e(0x80030000)
    e(0x7C002800)
    c.jump(0x41820000, "custom")
    c.label("native")
    p = e(0)
    c.words[p] = branch(p, 0x80026540)
    c.label("custom")
    pro()
    e(0x3CA08000)
    e(0x38000000)
    e(0x90055060)
    e(0x3C608000)
    e(0x60635040)
    c.call(0x8000CA70)
    e(0x38600000)
    epi()
    c.label("start")
    pro()
    e(0x7C7F1B78)
    e(0x3C60802F)
    e(0x8063D5C8)
    e(0x907F0034)
    if not half_commit:
        c.call(0x80004E00)
        e(0x2C030001)
        e(0x38600014)
        c.jump(0x40820000, "target")
    # Lite: preserve remaining gauge; native toggle resets it, commit restores it.
    e(0x809F0034)
    e(0x8864019C)
    c.label("target")
    e(0x907F0030)
    e(0x7FE3FB78)
    c.call(0x80072A48)
    epi()
    c.label("commit")
    pro()
    e(0x7C7F1B78)
    c.call(0x80072A08)
    e(0x807F0034)
    e(0x801F0030)
    if half_commit:
        c.call(half_commit)
    else:
        e(0x9803019C)
    epi()
    words = c.end()
    words.update(laguz_manual.build())
    vt = [rom.u32(0x80283538 + i) for i in range(0, 84, 4)]
    for i, n in [(3, "name"), (4, "name"), (8, "available"), (11, "action")]:
        vt[i] = c.labels[n]
    objs = [int(v["object"], 16) for v in inv["entries"]]
    objs.insert(-1, OBJ)
    objs.append(0)
    blocks = {
        VT: struct.pack(">21I", *vt),
        OBJ: struct.pack(">I", VT),
        LIST: struct.pack(">31I", *objs),
        0x80005000: (
            b"".join((v.encode("shift_jis") + b"\0").ljust(8, b"\0") for v in ("化身", "解除", "半化身"))
            if localized
            else b"Transform\0".ljust(16, b"\0") + b"Revert\0".ljust(16, b"\0")
        ),
        0x80005060: bytes(4),
        0x80005040: struct.pack(">6I", 0x200F, c.labels["start"], 0x100A, 0x200F, c.labels["commit"], 0),
    }
    for a, w in words.items():
        blocks[a] = struct.pack(">I", w)
    used = occupied()
    seen = set()
    for a, data in blocks.items():
        for off in range(0, len(data), 4):
            p = a + off
            assert p not in used and p not in seen and (p & 255) < 0xAC, hex(p)
            assert rom.u32(p) == 0, hex(p)
            seen.add(p)
    assert rom.u32(SITE) == ORIGINAL
    return blocks, c.labels
