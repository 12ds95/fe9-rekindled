"""Frame Kurthnaga's riderless dragon in the native status preview."""

import struct

from black_dragon_map_appearance import FLAG, MODEL_OFFSET, UNIT_CAPACITY, UNIT_STRIDE
from black_dragon_recruitment import BEAST_JOB
from laguz_transform_lab import rom
from patch_ppc import PPC, branch
from tactical_pull_targets import UNITS

BASE, PREVIEW, END = 0x817BC000, 0x817BC280, 0x817BC300
MATRIX_SITE, MATRIX_COPY = 0x80083640, 0x801FC948
DRAW_SITE, DRAW_NATIVE = 0x80083754, 0x80069188
# Keep the idle wing cycle centered in the space left of the status text.
SCALE, SHIFT_X, SHIFT_Y = 0.52, -17.0, -20.0
BEQ, BNE, BGE = 0x41820000, 0x40820000, 0x40800000


def build(recruit_pid):
    c = PPC(BASE, PREVIEW)
    scale, shift_x, shift_y = (PREVIEW + offset for offset in (4, 8, 12))

    c.label("matrix")
    # r30 is the status panel's current unit. r3/r4 remain the native
    # matrix source and destination on every path.
    c.enter()
    c.mr(5, 30)
    c.jmp("recruited_beast", link=True)
    c.j(BNE, "copy")
    c.load_address(12, scale)
    c.d(48, 0, 12, 0)
    for row in (0, 16, 32):
        for axis in (0, 4, 8):
            c.d(48, 4, 3, row + axis)
            c.e(0xEC840032)  # fmuls f4,f4,f0
            c.d(52, 4, 3, row + axis)
    for axis, adjustment in ((12, shift_x), (28, shift_y)):
        c.d(48, 0, 12, adjustment - scale)
        c.d(48, 4, 3, axis)
        c.e(0xEC84002A)  # fadds f4,f4,f0
        c.d(52, 4, 3, axis)
    c.label("copy")
    c.leave(returns=False)
    c.tail(MATRIX_COPY)

    c.label("draw")
    c.enter()
    c.lwz(5, 3, 4)  # The preview model points back to the unit's embedded model.
    c.addi(5, 5, -MODEL_OFFSET)
    c.jmp("recruited_beast", link=True)
    c.j(BNE, "stock_draw")
    c.load_address(12, PREVIEW)
    c.lwz(11, 12, 0)
    c.stw(11, 1, 8)
    c.stw(3, 12, 0)
    c.call(DRAW_NATIVE)
    c.load_address(12, PREVIEW)
    c.lwz(11, 1, 8)
    c.stw(11, 12, 0)
    c.leave()
    c.label("stock_draw")
    c.leave(returns=False)
    c.tail(DRAW_NATIVE)

    c.label("recruited_beast")
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(BNE, "other")
    c.load_address(12, UNITS)
    c.sub(11, 5, 12)
    c.load_address(10, UNIT_CAPACITY * UNIT_STRIDE)
    c.cmpw(11, 10, unsigned=True)
    c.j(BGE, "other")
    c.li(10, UNIT_STRIDE)
    c.x(459, 9, 11, 10)  # divwu r9,r11,r10
    c.d(7, 9, 9, UNIT_STRIDE)
    c.cmpw(9, 11)
    c.j(BNE, "other")
    c.lwz(11, 5, 0x18C)
    c.cmp(11, 0)
    c.j(BEQ, "other")
    c.lhz(0, 11, 0x38)
    c.cmp(0, BEAST_JOB)
    c.j(BNE, "other")
    c.lwz(11, 5, 0x188)
    c.cmp(11, 0)
    c.j(BEQ, "other")
    c.lwz(11, 11, 0)
    c.load_address(12, recruit_pid)
    c.cmpw(11, 12)
    c.e(0x4E800020)
    c.label("other")
    c.li(0, 1)
    c.cmp(0, 0)
    c.e(0x4E800020)

    native_calls = ((MATRIX_SITE, MATRIX_COPY, "matrix"), (DRAW_SITE, DRAW_NATIVE, "draw"))
    hooks = {site: branch(site, c.labels[name], True) for site, _, name in native_calls}
    preimages = {site: branch(site, native, True) for site, native, _ in native_calls}
    assert all(rom.u32(site) == word for site, word in preimages.items())
    data = {
        PREVIEW + 4 * offset: word
        for offset, (word,) in enumerate(
            struct.iter_unpack(">I", struct.pack(">Ifff", 0, SCALE, SHIFT_X, SHIFT_Y))
        )
    }
    return c.finish() | data, hooks, preimages
