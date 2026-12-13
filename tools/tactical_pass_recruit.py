"""Grant Pass to newly constructed Volke units, never on refresh/load/each frame.

GFEJ01 native constructor8003ddc0 copies Person+40..4c into Unit+1bc..1c8.
Replace only the first load's result; Person/Class tables are not mutated.
Sothe is deliberately excluded: native Blossom15 + Pass15 exceeds Thief20.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

SITE = 0x8003DE80
PREIMAGE = 0x80040040
ENTRY = 0x817E4C80


def build(flag, entry=ENTRY):
    assert rom.u32(SITE) == PREIMAGE
    c = Code(entry, entry + 0x180)
    for w in (
        0x9421FFE0,
        0x91610008,
        0x9181000C,
        0x7D600026,
        0x91610010,
        PREIMAGE,
        0x3D600000 | flag >> 16,
        0x616B0000 | flag & 65535,
        0x816B0000,
        0x2C0B0000,
    ):
        c.e(w)
    c.j(0x41820000, "done")
    c.e(0xA1640018)
    c.e(0x280B0025)  # verified Person ID37
    c.j(0x40820000, "done")
    c.e(0x81840000)  # native PID key; construction guarantees valid Person
    for offset, value in ((0, 0x5049445F), (4, 0x564F4B45)):
        c.e(0x816C0000 | offset)
        c.e(0x6D6B0000 | value >> 16)
        c.e(0x280B0000 | value & 65535)  # cmplwi r11, low half
        c.j(0x40820000, "done")
    c.e(0x896C0008)
    c.e(0x280B0000)  # terminating zero, exact PID_VOKE
    c.j(0x40820000, "done")
    c.e(0x64000020)  # oris r0,r0,0x20 => SID21; retain all native bits
    c.label("done")
    for w in (0x81610010, 0x7D6FF120, 0x81610008, 0x8181000C, 0x38210020, 0x4E800020):
        c.e(w)
    return c.finish(), {SITE: branch(SITE, entry, True)}
