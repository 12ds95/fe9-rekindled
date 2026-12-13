"""Grant Disarm to newly constructed Brom units, never on refresh/load/each frame.

GFEJ01 native constructor8003ddc0 copies Person+40..4c into Unit+1bc..1c8.
Replace only the fourth load's result; native Person/Class tables stay intact.
Caller must enable only after SID97 and its scroll are fully initialized.
"""

from laguz_status_labels_lab import Code
from laguz_transform_lab import rom, branch

SITE = 0x8003DEB0
PREIMAGE = 0x8004004C


def build(flag, entry):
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
    c.e(0x280B0036)  # verified Person ID54
    c.j(0x40820000, "done")
    c.e(0x81840000)  # native PID key; construction guarantees valid Person
    for offset, value in ((0, 0x5049445F), (4, 0x43484150)):
        c.e(0x816C0000 | offset)
        c.e(0x6D6B0000 | value >> 16)
        c.e(0x280B0000 | value & 65535)  # cmplwi r11, low half
        c.j(0x40820000, "done")
    c.e(0x896C0008)
    c.e(0x280B0000)  # terminating zero, exact PID_CHAP
    c.j(0x40820000, "done")
    c.e(0x60000002)  # ori r0,r0,2 in fourth word => SID97; retain all native bits
    c.label("done")
    for w in (0x81610010, 0x7D6FF120, 0x81610008, 0x8181000C, 0x38210020, 0x4E800020):
        c.e(w)
    return c.finish(), {SITE: branch(SITE, entry, True)}
