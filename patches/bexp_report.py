"""Expose the native chapter-clear BEXP report on a first playthrough."""

from build import branch


GATE = 0x801B6180
CREATE_REPORT = 0x801B61A8
RETURN = 0x801B61EC
HAS_CLEARED = 0x801DFDB8

OFF = dict(
    zip(
        range(GATE, CREATE_REPORT, 4),
        (
            0x3864E788,
            0x8803009E,
            0x540007FE,
            0x28000001,
            0x4182005C,
            0x3C608033,
            0x3863FFF0,
            0x48029C1D,
            0x5460063F,
            0x41820048,
        ),
    )
)

# The native award and total writes precede this block. Test the clear flag
# first, because the inverted display option is unavailable on a first run.
# The flag getter preserves r4, the base already used by the options read.
ON = {
    GATE: 0x3864FFF0,  # addi r3,r4,-0x10
    GATE + 4: branch(GATE + 4, HAS_CLEARED, True),  # bl HasCleared
    GATE + 8: 0x2C030000,  # cmpwi r3,0
    GATE + 12: 0x41820000 | (CREATE_REPORT - GATE - 12),  # beq create
    GATE + 16: 0x3864E788,  # addi r3,r4,-0x1878
    GATE + 20: 0x8803009E,  # lbz r0,0x9e(r3)
    GATE + 24: 0x70000001,  # andi. r0,r0,1
    GATE + 28: 0x40820000 | (RETURN - GATE - 28),  # bne return
    GATE + 32: 0x60000000,
    GATE + 36: 0x60000000,
}


def verify_rom(rom):
    prerequisites = {
        GATE - 8: 0x3C808033,  # lis r4,0x8033
        GATE - 4: 0x907F001C,  # stw r3,0x1c(r31)
        HAS_CLEARED: 0xA0030010,  # lhz r0,0x10(r3)
        HAS_CLEARED + 4: 0x540307FE,  # clrlwi r3,r0,31
        HAS_CLEARED + 8: 0x4E800020,  # blr
    }
    for address, expected in (OFF | prerequisites).items():
        assert rom.u32(address) == expected, f"Unexpected BEXP report gate at {address:#x}"
