"""Keep active half gauge constant across turns. Battle costs are native."""

from laguz_half_lab import MARKER
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

BASE, END = 0x817D86B0, 0x817D8700
FLAG = 0x800036A8
TURN_SITE = 0x8003B2D0
DRAIN = 0
EQ, NE = 0x41820000, 0x40820000


def build():
    original = 0x7C001A14  # add r0,r0,r3 (gauge plus selected turn delta)
    assert rom.u32(TURN_SITE) == original
    c = PPC(BASE, END)
    c.e(0x3D808000)  # lis r12,0x8000
    c.lwz(12, 12, FLAG & 0xFFFF)
    c.cmp(12, 1)
    c.j(NE, "native_turn")
    c.lwz(12, 31, 0x1A0)
    c.d(29, 12, 12, MARKER >> 16)  # andis.
    c.j(EQ, "native_turn")
    c.lwz(12, 31, 0x1BC)
    c.andi(12, 12, 0x200)  # native beast-form bit
    c.j(EQ, "native_turn")
    c.li(3, -DRAIN)
    c.label("native_turn")
    c.e(original)
    c.tail(TURN_SITE + 4)
    return c.finish(), {TURN_SITE: branch(TURN_SITE, BASE)}, {TURN_SITE: original}
