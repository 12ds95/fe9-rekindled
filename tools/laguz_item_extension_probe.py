"""Build-only probe of one extra native ItemData allocation/constructor slot.

No Dolphin installer and no deployable address allocation. Entry addresses must
be supplied by instruction tests. This does NOT publish item190, change the raw
parser count, register a new key, or make saves containing190 safe in vanilla.
"""

from laguz_transform_lab import branch, rom

ALLOC_SITE = 0x800197E4
CTOR_SITE = 0x800197F0
NATIVE_COUNT = 189
STRIDE = 72
HEADER_SIZE = 16


def build(entry, count=190):
    assert entry % 4 == 0
    assert 190 <= count <= 202
    assert rom.u32(ALLOC_SITE) == 0x38630010
    assert rom.u32(CTOR_SITE) == 0x7FA7EB78
    # The parse loop must retain189 until all native raw records were consumed.
    assert rom.u32(0x800197E0) == 0x93AD8440
    assert rom.u32(0x80019D6C) == 0x800D8440
    words = {
        entry: 0x2C1D00BD,  # cmpwi r29,189
        entry + 4: 0x4082000C,  # unknown version/count -> original size
        entry + 8: 0x38630000 | (16 + (count - 189) * 72),  # addi r3,r3,16+72
        entry + 12: 0x4E800020,
        entry + 16: 0x38630010,
        entry + 20: 0x4E800020,
        entry + 24: 0x7FA7EB78,  # mr r7,r29
        entry + 28: 0x2C1D00BD,
        entry + 32: 0x40820008,
        entry + 36: 0x38E70000 | (count - 189),  # array cookie and ctor count become190
        entry + 40: 0x4E800020,
    }
    hooks = {ALLOC_SITE: branch(ALLOC_SITE, entry, True), CTOR_SITE: branch(CTOR_SITE, entry + 24, True)}
    return words, hooks
