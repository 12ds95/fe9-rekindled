"""Shared holder restriction for pursuit and the older Canto-only ring path."""

from hunting_ring_items import FLYING, GROUND, PERSONAL
from patch_ppc import PPC

ENTRY = 0x817DA940
CANTO_ENTRY = ENTRY + 8
BEQ, BNE, BLT, BLE = 0x41820000, 0x40820000, 0x41800000, 0x40810000


def build():
    # Return the usable item ID, or zero. Lethe's personal ring takes priority.
    c = PPC(ENTRY, 0x817DAA00)
    c.li(10, 98)  # ordinary flying combat jobs end at Crow
    c.jmp("check_job")
    assert c.pc == CANTO_ENTRY
    c.li(10, 101)  # include Heron forms only for Canto
    c.label("check_job")
    c.lwz(4, 3, 0x18C)
    c.cmp(4, 0)
    c.j(BEQ, "no")
    c.lhz(0, 4, 0x38)
    # Transformed combat jobs only. Lion–Red Dragon/F are all ground jobs,
    # Hawk/Crow and their two royal counterparts are the flying jobs.
    c.cmp(0, 89)
    c.j(BLT, "no")
    c.li(8, GROUND)
    c.cmp(0, 96)
    c.j(BLE, "person")
    c.li(8, FLYING)
    c.cmpw(0, 10)
    c.j(BLE, "person")
    c.cmp(0, 112)
    c.j(BEQ, "person")
    c.cmp(0, 114)
    c.j(BNE, "no")
    c.label("person")
    c.lwz(5, 3, 0x188)
    c.cmp(5, 0)
    c.j(BEQ, "no")
    c.lhz(5, 5, 0x18)
    c.addi(4, 3, 0x1EC)
    c.li(6, 4)
    c.li(9, 0)
    c.label("scan")
    c.lwz(7, 4, 0)
    c.cmp(7, 0)
    c.j(BEQ, "next")
    c.lhz(0, 7, 14)
    c.cmpw(0, 8, unsigned=True)
    c.j(BNE, "personal")
    c.mr(9, 0)
    c.jmp("next")
    c.label("personal")
    c.cmp(0, PERSONAL)
    c.j(BNE, "next")
    c.cmp(5, 61)
    c.j(BEQ, "yes")
    c.label("next")
    c.addi(4, 4, 8)
    c.d(13, 6, 6, -1)
    c.j(BNE, "scan")
    c.mr(3, 9)
    c.e(0x4E800020)
    c.label("no")
    c.li(3, 0)
    c.e(0x4E800020)
    c.label("yes")
    c.mr(3, 0)
    c.e(0x4E800020)
    return c.finish()
