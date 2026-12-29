"""Native blocking chapter-entry BEXP preview for GFEJ01.

The table describes event-12 award conditions, without executing those events.
"""

import struct

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom
from native_hud_frame import BEXP_FRAME, DRAW as NATIVE_FRAME, LOAD, RELEASE

SITE = 0x8027FAAC
PHASE_ACTION = 0x8002DB0C
FLAG = 0x800035DC
ENTRY, TICK, DRAW, LINE = 0x817E3D00, 0x817E3E00, 0x817E3E90, 0x817E4000
SCRIPT, DATA = 0x817E4090, 0x817E4100
GAME = 0x8032E788
FINAL_CHAPTER = 31  # The finale has no chapter-entry award conditions.

# Internal scenario IDs (C02 means player-facing chapter 1).
TURNS = {
    2: 4,
    3: 5,
    4: 6,
    5: 4,
    7: 9,
    8: 11,
    10: 8,
    11: 12,
    12: 7,
    13: 9,
    15: 5,
    16: 7,
    17: 8,
    18: 30,
    19: 10,
    20: 9,
    21: 10,
    22: 18,
    23: 12,
    24: 12,
    25: 7,
    26: 7,
    27: 13,
    28: 19,
    29: 19,
    30: 10,
}
EXTRAS = {
    7: (("07_escape", "x1"),),
    9: (("09_sarry", "x1 (max 6)"),),
    11: (("11_keeper", ""), ("11_escape", "x1")),
    12: (("12_def_live", "x1"),),
    14: (("14_sarry", "x1 (max 11)"),),
    16: (("16_enemy", "x1"), ("16_allenemy", "")),
    20: (("20_g_escape", "x1"),),
    23: (("23_monk_live", "x1"),),
}
NORMAL_CLEAR = frozenset(
    (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30)
)


def conditions(chapter, normal):
    rows = []
    if chapter in TURNS:
        label = 29 if chapter == 28 else chapter
        qualifier = "Total " if chapter in (18, 28, 29) else ""
        rows.append((f"{label:02}_turn", f"{qualifier}<= {TURNS[chapter]}"))
    rows.extend(EXTRAS.get(chapter, ()))
    if normal and chapter in NORMAL_CLEAR:
        rows.append(("bonus", ""))
    return rows


def build():
    assert rom.u32(SITE) == PHASE_ACTION
    assert rom.u32(0x8014A824) == 0xA8830012  # turn is game+12
    assert rom.u32(0x8002DB20) == 0x88040011  # faction is game+11
    assert rom.u32(0x801B5198) == 0x880300A6  # difficulty is game+a6
    assert rom.u32(FLAG) == 0

    words = {}
    raw = bytearray(32 * 8)
    strings = {}
    lists = {}

    def append(data):
        # GFEJ01 keeps the BI2 pointer at 0x800000f4. The loader seeds even
        # unused words, so explicitly restore the zero header in the image.
        if DATA + len(raw) < 0x817E4480 and DATA + len(raw) + len(data) > 0x817E4440:
            raw.extend(bytes(0x817E4480 - DATA - len(raw)))
        address = DATA + len(raw)
        raw.extend(data)
        return address

    def string(value):
        if value not in strings:
            strings[value] = append(value.encode('ascii') + b'\0')
        return strings[value]

    for chapter in range(1, 32):
        for normal in (False, True):
            rows = tuple(conditions(chapter, normal))
            if not rows:
                continue
            if rows not in lists:
                pairs = [(string('Ms_ach_' + key), string(suffix) if suffix else 0)
                         for key, suffix in rows]
                raw.extend(bytes(-len(raw) % 4))
                lists[rows] = append(b''.join(struct.pack('>II', *pair) for pair in pairs) + bytes(4))
            struct.pack_into('>I', raw, chapter * 8 + 4 * normal, lists[rows])
    heading, empty, dismiss = (string(s) for s in ("BEXP", "--", "A / B"))
    raw.extend(bytes(-len(raw) % 4))
    # Background corners, text layout, and native 2D depth parameters.
    layout = DATA + len(raw)
    raw.extend(
        struct.pack(">17f", 118, 111, 490, 290, 0.9, 0, 142, 364, 130, 158, 181, 204, 227, 262, 1, 30, -1)
    )
    assert 0x817E4480 <= layout and DATA + len(raw) <= 0x817E48E0
    words.update({DATA + 4 * i: w for i, (w,) in enumerate(struct.iter_unpack(">I", raw))})

    def code(start, limit):
        c = Code(start, limit)
        c.const = lambda reg, value: (
            c.e(0x3C000000 | reg << 21 | value >> 16),
            c.e(0x60000000 | reg << 21 | reg << 16 | (value & 65535)),
        )
        c.emit = lambda *seq: [c.e(w) for w in seq]
        return c

    c = code(ENTRY, TICK)
    c.const(12, FLAG)
    c.emit(0x800C0000, 0x2C000001)
    c.j(0x40820000, "native")
    c.const(12, GAME)
    c.emit(0x880C0011, 0x28000000)
    c.j(0x40820000, "native")
    c.emit(0xA00C0012, 0x28000001)
    c.j(0x40820000, "native")
    c.emit(0x880C0010, 0x28000000 | FINAL_CHAPTER)
    c.j(0x40800000, "native")  # bge: skip the finale and later scenarios
    c.emit(
        0x54051838, 0x9421FFE0, 0x7C0802A6, 0x90010024, 0x9061000C, 0x880C00A6, 0x28000000
    )  # offset = scenario * 8
    c.j(0x40820000, "rows")
    c.e(0x38A50004)  # normal difficulty has clear bonuses
    c.label("rows")
    c.const(12, DATA)
    c.emit(0x7CAC282E, 0x90A10008, 0x7C641B78)
    c.const(3, SCRIPT)
    c.call(0x8000CA70)  # suspend parent until presentation closes
    c.emit(0x28030000)
    c.j(0x41820000, "restore")
    c.emit(0x80A10008, 0x90A30030, 0x3800000F, 0x90030034)
    c.emit(0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020)
    c.label("restore")
    c.emit(0x8061000C, 0x80010024, 0x7C0803A6, 0x38210020)
    c.label("native")
    c.e(branch(c.pc, PHASE_ACTION))
    entry = c.finish()
    # Start rendering from the first display tick; launching a second child from
    # the parent while blocked is unnecessary.
    words.update(entry)

    c = code(TICK, DRAW)
    c.emit(0x9421FFF0, 0x7C0802A6, 0x90010014, 0x90610008, 0x80830034, 0x2C04000F)
    c.j(0x40820000, "delay")
    c.call(LOAD)  # returns the owning process in r4
    c.const(3, DRAW)
    c.call(0x800584C8)
    c.emit(0x80610008, 0x80830034)
    c.label("delay")
    c.emit(0x2C040000)
    c.j(0x41820000, "input")
    c.emit(0x3884FFFF, 0x90830034)
    c.j(0x48000000, "return")
    c.label("input")
    c.emit(0x808D84A0, 0x80A40004, 0x80040008, 0x7C002A78, 0x7CA50038, 0x70A00300)
    c.j(0x41820000, "return")
    c.call(RELEASE)  # release texture and resume native action on its parent
    c.e(0x80610008)
    c.call(0x8000C158)
    c.label("return")
    c.emit(0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020)
    words.update(c.finish())

    c = code(DRAW, LINE)
    c.emit(0x9421FFE0, 0x7C0802A6, 0x90010024, 0xBFA10014, 0x83A30030)
    c.emit(0x80630038, 0x2C030000)
    c.j(0x41820000, "text")
    c.const(4, BEXP_FRAME)
    c.call(NATIVE_FRAME)
    c.label("text")
    c.const(31, layout)
    c.call(0x8000A228)
    c.emit(0xC03F0040)
    c.call(0x80009BDC)  # same foreground depth step as the native BEXP report
    c.emit(0x38600000, 0x38800013)
    c.call(0x8000A144)
    c.call(0x8000A218)
    c.const(6, heading)
    c.emit(0xC03F0018, 0xC05F0020)
    c.call(LINE)
    c.emit(0x2C1D0000, 0x3BDF0024)
    c.j(0x40820000, "row")
    c.const(6, empty)
    c.emit(0xC03F0018, 0xC05E0000)
    c.call(LINE)
    c.j(0x48000000, "footer")
    c.label("row")
    c.emit(0x807D0000, 0x28030000)
    c.j(0x41820000, "footer")
    c.call(0x8000D8EC)
    c.emit(0x7C661B78, 0xC03F0018, 0xC05E0000)
    c.call(LINE)
    c.emit(0x80DD0004, 0x2C060000)
    c.j(0x41820000, "advance")
    c.emit(0xC03F001C, 0xC05E0000)
    c.call(LINE)
    c.label("advance")
    c.emit(0x3BBD0008, 0x3BDE0004)
    c.e(branch(c.pc, c.labels["row"]))
    c.label("footer")
    c.const(6, dismiss)
    c.emit(0xC03F001C, 0xC05F0034)
    c.call(LINE)
    c.emit(0xBBA10014, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020)
    words.update(c.finish())

    c = code(LINE, SCRIPT)
    c.emit(0x38600001, 0x38800001, 0x38A00000, 0xC07F0010, 0xC09F0014, 0x4CC63242)
    c.e(branch(c.pc, 0x8000F844))
    words.update(c.finish())
    words.update({SCRIPT + 4 * i: w for i, w in enumerate((0x100A, 0x201A, TICK, 0))})
    return words, {SITE: ENTRY}, {SITE: PHASE_ACTION}
