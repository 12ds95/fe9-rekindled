"""Read-only HALF/EXH labels for native detail header and map unit popup.
Build-only module for guarded loader; never install into an unreserved state.
Native ailment icons are left intact. Detail badge sits above the header, between
nameplate and page number; popup badge sits within the existing gauge strip.
"""

from laguz_transform_lab import DEMI_BAND, EQUIPPED_ACCESSORY, branch, rom
import struct

CLASSIFY = 0x817E2EF0
DETAIL = 0x817E2F88
POPUP = 0x817E34A8
DATA = 0x817E31B8
DETAIL_SITE = 0x80083420
POPUP_SITE = 0x800A5DE4
TEXT_DRAW = 0x8000F844
NUMBER_DRAW = 0x80007884  # native number primitive end; preserve its color assignment
STATE_HELPER = 0x80004E00


class Code:
    def __init__(self, base, limit):
        self.pc = base
        self.limit = limit
        self.words = {}
        self.labels = {}
        self.fix = []

    def e(self, w):
        self.words[self.pc] = w
        self.pc += 4

    def label(self, n):
        self.labels[n] = self.pc

    def j(self, w, n):
        self.fix.append((self.pc, w, n))
        self.e(0)

    def call(self, a):
        self.e(branch(self.pc, a, True))

    def finish(self):
        for a, w, n in self.fix:
            self.words[a] = w | ((self.labels[n] - a) & 0xFFFC)
        assert self.pc <= self.limit, (hex(self.pc), hex(self.limit))
        return self.words


def build():
    assert rom.u32(0x80103598) == 0x80630000 and rom.u32(0x8010359C) == 0x7C003830
    pre = {
        DETAIL_SITE: branch(DETAIL_SITE, TEXT_DRAW, True),
        POPUP_SITE: branch(POPUP_SITE, NUMBER_DRAW, True),
    }
    for a, w in pre.items():
        assert rom.u32(a) == w, hex(a)
    c = Code(CLASSIFY, DETAIL)
    e = c.e
    for w in (
        0x9421FFE0,
        0x7C0802A6,
        0x90010024,
        0x93E1001C,
        0x7C7F1B78,
        0x800301BC,
        0x70000300,
        0x2C000300,
    ):
        e(w)
    c.j(0x40820000, "none")
    c.call(STATE_HELPER)
    e(0x2C030001)
    c.j(0x40820000, "check_band")
    e(0x881F019C)
    e(0x2C000000)
    c.j(0x41820000, "exh")
    e(0x801F01A0)
    e(0x74004000)
    c.j(0x40820000, "half")
    c.label("none")
    e(0x38600000)
    c.j(0x48000000, "done")
    # The permanent-state helper groups royal forms and both bands. Only the
    # equipped Demi Band grants half-stat bonuses and gets the HALF badge.
    c.label("check_band")
    e(0x7FE3FB78)
    c.call(EQUIPPED_ACCESSORY)
    e(0x2C030000)
    c.j(0x41820000, "none")
    e(0x80630000)
    e(0xA063000E)
    e(0x2C030000 | DEMI_BAND)
    c.j(0x40820000, "none")
    c.label("half")
    e(0x3C60817E)
    e(0x606331B8)
    c.j(0x48000000, "done")
    c.label("exh")
    e(0x3C60817E)
    e(0x606331C0)
    c.label("done")
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    words = c.finish()
    for base, limit, native, unit in [
        (DETAIL, 0x817E2FF0, TEXT_DRAW, 30),
        (POPUP, 0x817E35C0, NUMBER_DRAW, 0),
    ]:
        c = Code(base, limit)
        e = c.e
        for w in (0x9421FFE0, 0x7C0802A6, 0x90010024):
            e(w)
        c.call(native)  # original arguments and render submission preserved
        e(0x7FC3F378 if unit else 0x807D0030)
        c.call(CLASSIFY)
        e(0x2C030000)
        c.j(0x41820000, "done")
        if not unit:
            # Run after native digit color/end, so its tint cannot recolor our text.
            e(0x90610008)
            c.call(0x8000A228)
            e(0x38600000)
            e(0x38800013)
            c.call(0x8000A144)
            e(0x887D0038)
            c.call(0x80009B5C)
            c.call(0x8000A218)
            e(0x80610008)
        e(0x7C661B78)
        e(0x3D80817E)
        e(0x618C31C8)
        if unit:
            # In the observed header f24=390/f31=98; follow native animation offsets.
            e(0xC00C0000)
            e(0xEC38002A)
            e(0xC00C0004)
            e(0xEC5F0028)
        else:
            e(0xC02C0008)
            e(0xC04C000C)
        e(0xC06C0010)
        e(0xC08C0014)
        for w in (0x38600001, 0x38800000, 0x38A00000, 0x4CC63182):
            e(w)
        c.call(TEXT_DRAW)
        c.label("done")
        for w in (0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
            e(w)
        new = c.finish()
        assert not set(words) & set(new)
        words.update(new)
    raw = b"HALF\0\0\0\0EXH\0\0\0\0\0" + struct.pack(">6f", 20, 76, 148, 48, 0.75, 0)
    words.update({DATA + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    return (
        words,
        {DETAIL_SITE: branch(DETAIL_SITE, DETAIL, True), POPUP_SITE: branch(POPUP_SITE, POPUP, True)},
        pre,
    )
