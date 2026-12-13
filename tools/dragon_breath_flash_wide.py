"""Fit native screen-fill effects to the baked wide projection."""

import struct

from laguz_transform_lab import rom
from patch_ppc import PPC, branch


SITE = 0x80053568
QUEUE_DRAW = 0x80007340
NATIVE = branch(SITE, QUEUE_DRAW, True)
ENTRY, DATA, END = 0x817C0C00, 0x817C0F80, 0x817C1000
FLAG = 0x800034DC
WIDE_CENTER = 0x80003C20
# The native plate is centered at X=320. The baked wide left edge is X=-102.
WIDE_HALF_WIDTH = 436.0
NATIVE_HALF_WIDTH, NATIVE_HALF_HEIGHT = 320.0, 240.0
MEDALLION = b"EID_MEDALLION_2D"
BEQ, BNE, BLT, BGE = 0x41820000, 0x40820000, 0x41800000, 0x40800000


def build(*, entry=ENTRY, data_address=DATA):
    assert rom.u32(SITE) == NATIVE
    assert rom.u32(FLAG) == 0
    c = PPC(entry, entry + DATA - ENTRY)
    c.d(15, 12, 0, FLAG >> 16)
    c.lwz(11, 12, FLAG & 0xFFFF)
    c.cmp(11, 1)
    c.j(BNE, "native")
    c.lwz(11, 12, WIDE_CENTER & 0xFFFF)
    c.d(15, 10, 0, 0x4398)  # 304.0 in the baked wide projection
    c.cmpw(11, 10)
    c.j(BNE, "native")

    c.lwz(11, 30, 0x30)
    c.lwz(11, 11, 0x2C)
    c.lbz(10, 11, 4)
    c.lwz(9, 11, 0)
    c.andi(11, 10, 3)
    c.cmp(11, 2)  # native centered screen-space effect
    c.j(BNE, "native")

    def expected(base, offset, value):
        c.lwz(11, base, offset)
        c.load_address(12, value)
        c.cmpw(11, 12)
        c.j(BNE, "native")

    expected(4, 0x1C, 0x43A00000)  # center X=320
    expected(4, 0x2C, 0x43700000)  # center Y=240
    expected(4, 0x14, 0)  # X row has no rotation or shear
    expected(4, 0x18, 0)

    # The finale's animated screen overlay includes multiple plates, particles
    # and a spinning medallion. Fit its canvas without stretching the artwork.
    c.cmp(9, 0)
    c.j(BEQ, "flat_plate")
    for offset, (value,) in enumerate(struct.iter_unpack(">I", MEDALLION)):
        c.lwz(11, 9, offset * 4)
        c.load_address(12, value)
        c.cmpw(11, 12)
        c.j(BNE, "flat_plate")
    c.lbz(11, 9, len(MEDALLION))
    c.cmp(11, 0)
    c.j(BNE, "flat_plate")
    expected(4, 0x10, 0x42C80000)  # native screen scale 100.0
    expected(4, 0x28, 0x42C80000)
    c.load_address(12, data_address)
    c.lwz(11, 12, 24)
    c.stw(11, 4, 0x10)
    c.stw(11, 4, 0x28)
    c.d(15, 11, 0, 0x4398)  # center X=304 in the baked projection
    c.stw(11, 4, 0x1C)
    c.jmp("native")

    c.label("flat_plate")
    c.lwz(10, 4, 0x48)
    c.cmp(10, 0)
    c.j(BEQ, "native")
    expected(10, 0x10, 0)  # the native GX bounds describe a flat X/Z plate
    expected(10, 0x1C, 0)

    c.load_address(12, data_address)

    def fload(register, base, offset):
        c.d(48, register, base, offset)

    def fcmp(a, b):
        c.e(0xFC000000 | a << 16 | b << 11)  # fcmpu cr0

    def fmul(target, a, b):
        c.e(0xEC000032 | target << 21 | a << 16 | b << 6)

    for axis, (lo, hi) in enumerate(((0x0C, 0x18), (0x14, 0x20)), start=1):
        fload(axis, 10, hi)
        fload(3, 10, lo)
        c.e(0xFC800050 | axis << 11)  # fneg f4,axis
        fcmp(3, 4)
        c.j(BNE, "native")

    # Include rectangular plates authored as a 4:3 fill. Gauges, small tiles,
    # and effects with asymmetric or volumetric bounds keep their geometry.
    fload(3, 12, 0)
    fload(4, 12, 4)
    fmul(3, 1, 3)
    fmul(4, 2, 4)
    fcmp(3, 4)
    c.j(BNE, "native")
    for axis, matrix_offset, native_extent in ((1, 0x10, 8), (2, 0x28, 12)):
        fload(3, 4, matrix_offset)
        fmul(3, axis, 3)
        fload(4, 12, native_extent)
        fcmp(3, 4)
        c.j(BLT, "native")
    fload(3, 4, 0x10)
    fmul(3, 1, 3)
    fload(4, 12, 16)
    fcmp(3, 4)
    c.j(BGE, "native")  # e.g. Ragnell and Alondite already cover both edges
    fload(4, 12, 20)
    c.e(0xEC840824)  # fdivs f4,f4,f1
    c.d(52, 4, 4, 0x10)
    c.label("native")
    c.tail(QUEUE_DRAW)

    constants = (
        3.0,
        4.0,
        NATIVE_HALF_WIDTH,
        NATIVE_HALF_HEIGHT,
        422.0,
        WIDE_HALF_WIDTH,
        100 * WIDE_HALF_WIDTH / NATIVE_HALF_WIDTH,
    )
    words = c.finish()
    assert data_address != DATA or DATA + 4 * len(constants) <= END
    words.update(
        {
            data_address + 4 * i: int.from_bytes(struct.pack(">f", value), "big")
            for i, value in enumerate(constants)
        }
    )
    return words, {SITE: branch(SITE, entry, True)}, {SITE: NATIVE}
